from sklearn.linear_model import LogisticRegression
from sklearn.calibration import CalibratedClassifierCV
from sklearn.preprocessing import FunctionTransformer
from sklearn.svm import SVC
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from imblearn.ensemble import BalancedRandomForestClassifier
from pulearn import ElkanotoPuClassifier
import optuna
import pandas as pd
import numpy as np
import json

def ingest_data():
    with open('data/cip.json', 'r') as f:
        df = pd.DataFrame(json.load(f)['records'])

    unanet = pd.read_csv('data/unanet2.csv')

    unanet['ID'] = unanet['Solicitation Number'].str.extract(r'(\d+)')
    df['Lead'] = df['ID Number'].isin(unanet['ID']).astype(int)
    df = df.replace(r'^\s*$', np.nan, regex=True, inplace=True)
    df = df.replace(r"^\s*\$\s*$", np.nan, regex=True)

    return df

def objective_lr(trial):
    X = df['Project']
    y = df['Lead'].to_numpy()
    
    C = trial.suggest_categorical("C", {0.01, 0.1, 1, 10, 100})

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=67)

    text_pipeline = Pipeline([
        ('vectorizer', TfidfVectorizer(
            max_features=2000,
            min_df=5,
            max_df=0.8,
            ngram_range=(1,2))),
        ('classifier', LogisticRegression(
            C = C,
            class_weight = "balanced",
            random_state = 67))
    ])
    
    score = cross_val_score(text_pipeline, X, y, cv=cv, scoring="f1_macro", n_jobs=-1)
    f1_score = score.mean() 
    
    return f1_score

def objective_rf(trial):
    X = df['Project'] 
    y = df['Lead'].to_numpy()

    pos_weight = trial.suggest_float("pos_weight", 1, 300, log=True)
    n_estimators = trial.suggest_int("n_estimators", 200, 1000, step=100)
    max_depth = trial.suggest_int("max_depth", 3, 20)
    min_samples_leaf = trial.suggest_int("min_samples_leaf", 1, 10)
    max_features = trial.suggest_categorical("max_features", ["sqrt", "log2", 0.3, 0.5])
    
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=67)

    text_pipeline = Pipeline([
        ('vectorizer', TfidfVectorizer(
            max_features=2000,
            min_df=5,
            max_df=0.8,
            ngram_range=(1,2))),
        ('classifier', BalancedRandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            max_features=max_features,
            class_weight={0: 1, 1: pos_weight},
            random_state=42,
            n_jobs=-1))
    ])

    score = cross_val_score(text_pipeline, X, y, cv=cv, scoring="f1_macro", n_jobs=-1)
    f1_score = score.mean()

    return f1_score

def objective_pu(trial):
    X = df['Project'] 
    y = df['Lead'].to_numpy()

    C = trial.suggest_categorical("C", {0.1, 1, 10, 100, 1000})
    hold_out_ratio = trial.suggest_float("hold_out_ratio", 0.1, 0.7)    

    model = CalibratedClassifierCV(SVC(C=C), ensemble=False)

    text_pipeline = Pipeline([
        ("vectorizer", TfidfVectorizer(
            max_features=2000,
            min_df=5,
            max_df=0.8,
            ngram_range=(1,2)
        )),
        ("to_dense", FunctionTransformer(lambda x: x.toarray(), accept_sparse=True)),
        ("classifier", ElkanotoPuClassifier(
            estimator=model, 
            hold_out_ratio=hold_out_ratio
        ))
    ])

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=67)
    score = cross_val_score(text_pipeline, X, y, cv=cv, scoring="average_precision", n_jobs=-1)
    pr_auc = score.mean()   

    return pr_auc

if __name__ == "__main__":
    df = ingest_data()

    #study_lr = optuna.create_study(direction="maximize")
    #study_lr.optimize(objective_lr, n_trials=100)

    study_rf = optuna.create_study(direction="maximize")
    study_rf.optimize(objective_rf, n_trials=100)

    #study_pu = optuna.create_study(direction="maximize")
    #study_pu.optimize(objective_pu, n_trials=100)

    
    #print(f"Best Logistic Regression Score: {study_lr.best_value:.4f}")
    print(f"Best Random Forest Score: {study_rf.best_value:.4f}")
    #print(f"Best PU Learning Score: {study_pu.best_value:.4f}")

