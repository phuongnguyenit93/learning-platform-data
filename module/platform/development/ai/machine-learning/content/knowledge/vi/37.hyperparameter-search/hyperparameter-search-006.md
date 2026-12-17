# Tìm đồng thời lựa chọn tiền xử lý, đặc trưng và mô hình trong pipeline

Hiệu quả của mô hình không chỉ phụ thuộc vào thuật toán cuối cùng. Cách điền giá trị thiếu, chuẩn hóa, mã hóa biến phân loại, tạo đặc trưng và chọn tập đặc trưng đều có thể làm thay đổi kết quả. Một bộ tiền xử lý phù hợp với Logistic Regression có thể không cần thiết với Random Forest; đặc trưng tương tác có thể giúp mô hình tuyến tính nhưng làm tăng nhiễu hoặc chi phí ở mô hình khác.

Vì vậy, lựa chọn mô hình nên xem toàn bộ quy trình như một ứng viên thống nhất:

\[
\text{Dữ liệu}
\rightarrow
\text{Tiền xử lý}
\rightarrow
\text{Tạo/chọn đặc trưng}
\rightarrow
\text{Mô hình}
\rightarrow
\text{Dự đoán}.
\]

**Tìm kiếm đồng thời trong pipeline** nghĩa là đưa các lựa chọn tiền xử lý, biến đổi đặc trưng, feature selection, loại mô hình và siêu tham số của mô hình vào cùng một quy trình tìm kiếm. Mỗi cấu hình được đánh giá bằng cross-validation; mọi bước học từ dữ liệu đều được fit riêng trong training fold để tránh leakage.

Bài này trình bày cách thiết kế không gian tìm kiếm có điều kiện, triển khai bằng scikit-learn, đọc kết quả tìm kiếm và chọn quy trình cuối. Trọng tâm là cách tổ chức pipeline để so sánh công bằng nhiều cách xử lý dữ liệu và nhiều họ mô hình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phải chọn preprocessing, feature engineering, feature selection và estimator như một quy trình thống nhất.
2. Thiết kế Pipeline và ColumnTransformer cho dữ liệu số, dữ liệu phân loại và giá trị thiếu.
3. Tạo không gian tìm kiếm gồm nhiều nhánh estimator với bộ tham số riêng.
4. Tìm đồng thời chiến lược imputation, scaling, biến đổi đặc trưng và số lượng đặc trưng.
5. Dùng GridSearchCV hoặc RandomizedSearchCV để lựa chọn pipeline.
6. Tránh data leakage bằng cách đặt mọi bước học từ dữ liệu bên trong pipeline.
7. Diễn giải cross-validation scores, độ ổn định và chi phí tính toán.
8. Đánh giá mô hình cuối trên test set độc lập sau khi đã chốt quy trình.

## 1. Vì sao cần tìm kiếm đồng thời?

### 1.1. Các bước trong quy trình có tương tác với nhau

Giả sử ta dự đoán khách hàng có rời bỏ dịch vụ hay không. Dữ liệu gồm:

- Tuổi, số tháng sử dụng, số lần giao dịch: biến số.
- Khu vực, kênh đăng ký, loại gói: biến phân loại.
- Một số ô bị thiếu.

Ta có nhiều quyết định:

| Thành phần | Các lựa chọn có thể thử |
| --- | --- |
| Imputation biến số | Mean, median, constant |
| Scaling | StandardScaler, RobustScaler, không scale |
| Mã hóa categorical | One-hot, encoding khác phù hợp với loại biến |
| Feature construction | Tương tác, polynomial features, biến tỷ lệ |
| Feature selection | Không chọn, SelectKBest, SelectFromModel |
| Estimator | Logistic Regression, SVM, Random Forest, Gradient Boosting |
| Hyperparameters | C, kernel, độ sâu cây, số cây, learning rate |

Các lựa chọn không độc lập:

- Scaling thường quan trọng với Logistic Regression có regularization và SVM dựa trên khoảng cách hoặc margin.
- Tree-based models thường ít nhạy với scaling đơn điệu của từng đặc trưng.
- Polynomial features có thể giúp mô hình tuyến tính học tương tác, nhưng cũng làm tăng số chiều và nguy cơ overfitting.
- Feature selection tốt cho một estimator chưa chắc tốt cho estimator khác.
- Một chiến lược imputation có thể phù hợp với mô hình này nhưng không tối ưu cho mô hình khác.

Nếu chọn từng bước bằng những thí nghiệm tách rời, ta có thể bỏ lỡ tổ hợp tốt hoặc chọn một preprocessing chỉ hợp với estimator đã thử trước đó.

### 1.2. Tối ưu từng phần có thể bỏ lỡ tổ hợp tốt

Ví dụ, một thử nghiệm riêng cho thấy StandardScaler tốt hơn RobustScaler với Logistic Regression. Điều đó không chứng minh StandardScaler là lựa chọn tốt nhất khi dùng Random Forest hoặc khi thêm polynomial features.

Tương tự, SelectKBest có thể cải thiện mô hình tuyến tính nhưng loại bỏ một feature yếu riêng lẻ vốn cần thiết trong tương tác với feature khác. Lựa chọn feature nên được đánh giá cùng estimator và các biến đổi liên quan.

### 1.3. Mục tiêu là chọn cả quy trình

Một ứng viên trong search không chỉ là một bộ siêu tham số của estimator. Nó có thể là:

\[
\theta=
(\text{imputer},\text{scaler},\text{feature map},
\text{selector},\text{estimator},\text{hyperparameters}).
\]

Ta tìm:

\[
\theta^*=\arg\max_{\theta\in\Theta}
\widehat{Score}_{CV}(\theta),
\]

hoặc cực tiểu hóa cross-validation loss. Score phải được chọn trước theo mục tiêu nghiệp vụ, ví dụ ROC-AUC, average precision, F1, MAE hoặc RMSE.

## 2. Pipeline và ColumnTransformer

### 2.1. Pipeline là chuỗi bước có thể fit

Trong scikit-learn, Pipeline kết nối các bước biến đổi với estimator cuối:

~~~python
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("model", LogisticRegression()),
])
~~~

Khi gọi fit, từng transformer được fit trên dữ liệu đầu vào của bước đó rồi biến đổi dữ liệu cho bước kế tiếp. Khi gọi predict, pipeline áp dụng lại đúng các transformer đã fit rồi gọi estimator cuối.

Khi Pipeline nằm trong cross-validation, mỗi fold có một bản sao pipeline riêng. Imputer, scaler và các transformer khác chỉ học từ training portion của fold đó.

### 2.2. ColumnTransformer xử lý các nhóm cột khác nhau

Dữ liệu thực tế thường có cả numeric và categorical features. ColumnTransformer cho phép áp dụng pipeline riêng cho từng nhóm cột:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])
~~~

Tham số handle_unknown="ignore" giúp encoder không lỗi khi validation hoặc dữ liệu mới có category chưa xuất hiện trong training fold. Category mới sẽ được biểu diễn bằng vector all-zero trong nhóm one-hot tương ứng.

### 2.3. Vì sao preprocessing phải ở trong pipeline?

Quy trình sai:

1. Tính median của toàn bộ dữ liệu.
2. Fit scaler trên toàn bộ dữ liệu.
3. Chia cross-validation folds.
4. Đánh giá mô hình.

Validation fold đã ảnh hưởng đến median và scale trước khi đánh giá. Đây là leakage, dù không dùng nhãn validation.

Quy trình đúng:

1. Chia training và validation cho từng fold.
2. Fit imputer, encoder và scaler trên training fold.
3. Transform training và validation bằng các tham số đã fit.
4. Fit estimator trên training fold đã biến đổi.
5. Đánh giá trên validation fold.

Pipeline và ColumnTransformer giúp thực hiện quy trình này nhất quán.

### 2.4. Feature construction trong pipeline

Các biến đổi tạo đặc trưng cũng cần nằm trong pipeline nếu chúng học thông tin từ dữ liệu hoặc cần được lựa chọn:

- PolynomialFeatures tạo lũy thừa và tương tác.
- PCA giảm chiều theo cấu trúc phương sai.
- SelectKBest chọn đặc trưng theo kiểm định thống kê.
- SelectFromModel chọn feature theo một estimator.
- Custom transformer tạo tỷ lệ, khoảng cách hoặc đặc trưng miền.

Nếu custom transformer ước lượng ngưỡng, trung bình, phân vị hoặc danh sách category từ dữ liệu, nó cần tuân theo giao diện transformer và chỉ fit trên training fold.

## 3. Thiết kế không gian tìm kiếm

### 3.1. Tách các lựa chọn theo bước

Giả sử pipeline có các bước:

~~~text
preprocess -> select -> model
~~~

Ta có thể tìm kiếm:

- preprocess__num__imputer__strategy: cách điền giá trị thiếu cho biến số.
- preprocess__num__scale: loại scaler hoặc passthrough.
- preprocess__num__expand: biến đổi đặc trưng hoặc passthrough.
- select: feature selector hoặc passthrough.
- select__k: số feature giữ lại.
- model: estimator.
- model__...: siêu tham số của estimator hiện tại.

Tên tham số dùng dấu gạch dưới kép __ để đi sâu vào các bước lồng nhau.

### 3.2. Passthrough cho lựa chọn không dùng bước

Giá trị "passthrough" cho phép bỏ qua một bước trong Pipeline:

~~~python
param_grid = {
    "select": ["passthrough", SelectKBest(f_classif)],
}
~~~

Nhưng không thể luôn ghép mọi tham số vào một dictionary. Nếu select="passthrough" mà dictionary vẫn có select__k, GridSearchCV sẽ không thể gán k cho bước passthrough.

Khi các cấu hình có bộ tham số khác nhau, dùng **list các dictionary**. Mỗi dictionary mô tả một nhánh hợp lệ. Đây là cách quan trọng để tìm nhiều estimator với tham số riêng mà không tạo tổ hợp không hợp lệ.

### 3.3. Không gian tìm kiếm có điều kiện

Ví dụ:

~~~python
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

param_grid = [
    {
        "select": ["passthrough"],
        "model": [LogisticRegression(max_iter=3000)],
        "model__C": [0.1, 1.0, 10.0],
    },
    {
        "select": [SelectKBest(f_classif)],
        "select__k": [5, 10, "all"],
        "model": [LogisticRegression(max_iter=3000)],
        "model__C": [0.1, 1.0, 10.0],
    },
    {
        "select": ["passthrough"],
        "model": [RandomForestClassifier(random_state=42)],
        "model__n_estimators": [200, 400],
        "model__max_features": ["sqrt", 0.5],
    },
]
~~~

Mỗi nhánh chỉ chứa tham số hợp lệ cho estimator và selector của nhánh đó. Có thể thêm một nhánh Random Forest với SelectKBest nếu muốn đánh giá lựa chọn feature selection cho họ mô hình này.

### 3.4. Chọn phạm vi tham số hợp lý

Không gian tìm kiếm nên phản ánh kiến thức về bài toán:

- C của Logistic Regression quá nhỏ có thể regularize mạnh; quá lớn có thể giảm regularization.
- Số feature giữ lại không nên vượt số feature được tạo ra trong một nhánh.
- Độ sâu cây và số mẫu tối thiểu ở lá nên phù hợp kích thước dữ liệu.
- Polynomial degree cao làm số feature tăng rất nhanh.
- Learning rate nhỏ thường cần nhiều boosting iterations hơn.

Tìm kiếm một phạm vi quá rộng làm tăng chi phí và cơ hội chọn được cấu hình tốt chỉ do may mắn của validation.

### 3.5. Tránh tổ hợp không hợp lệ

Ví dụ:

- select="passthrough" nhưng vẫn truyền select__k.
- Dùng PCA trên ma trận sparse mà estimator hoặc PCA không hỗ trợ.
- Chọn k lớn hơn số feature sau preprocessing.
- Dùng tham số C cho Random Forest.
- Dùng tham số max_depth cho Logistic Regression.

Dùng list các dictionary để tách nhánh; kiểm tra số feature sau biến đổi; và giới hạn search space theo estimator.

## 4. Chọn đồng thời preprocessing, feature và estimator

### 4.1. Ví dụ bài toán

Ta xây dựng một bài toán phân loại khách hàng giả lập. Dữ liệu có:

- Tám biến số đại diện cho hành vi và thuộc tính khách hàng.
- Hai biến categorical: khu vực và kênh đăng ký.
- Một số giá trị số bị thiếu.
- Nhãn nhị phân biểu diễn kết quả.

Ta sẽ tìm đồng thời:

1. Mean hoặc median imputation cho biến số.
2. Standard scaling hoặc không scaling.
3. Polynomial features bậc hai hoặc không mở rộng.
4. Không chọn feature hoặc SelectKBest.
5. Logistic Regression hoặc Random Forest.
6. Siêu tham số tương ứng với từng estimator.

Đây là dữ liệu minh họa để trình bày quy trình. Trong bài toán thật, feature và nhãn phải được định nghĩa theo thời điểm có thể biết trong production.

### 4.2. Tạo dữ liệu và giữ test riêng

~~~python
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X_num, y = make_classification(
    n_samples=1200,
    n_features=8,
    n_informative=5,
    n_redundant=2,
    weights=[0.7, 0.3],
    random_state=42,
)

rng = np.random.default_rng(42)
numeric_features = [f"x{i}" for i in range(8)]
categorical_features = ["region", "channel"]

X = pd.DataFrame(X_num, columns=numeric_features)
X["region"] = rng.choice(
    ["north", "central", "south"],
    size=len(X),
)
X["channel"] = rng.choice(
    ["web", "store", "mobile"],
    size=len(X),
)

missing_rows = rng.choice(len(X), size=40, replace=False)
X.loc[missing_rows, "x0"] = np.nan

X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=42,
)
~~~

Test được giữ riêng trước khi tìm kiếm. Không dùng test để chọn preprocessing, feature set, estimator hoặc siêu tham số.

### 4.3. Xây dựng ColumnTransformer và Pipeline

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    StandardScaler,
    OneHotEncoder,
    PolynomialFeatures,
)
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("expand", "passthrough"),
    ("scale", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("num", numeric_pipeline, numeric_features),
        ("cat", categorical_pipeline, categorical_features),
    ],
    # Chỉ dùng dense cho ví dụ nhỏ để SelectKBest minh họa đơn giản.
    sparse_threshold=0.0,
)

pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("select", "passthrough"),
    ("model", LogisticRegression(max_iter=3000)),
])
~~~

Numeric pipeline cho phép tìm kiếm cách imputation, feature expansion và scaling. Categorical pipeline điền category thiếu rồi one-hot encode. Bước select có thể bị bỏ qua hoặc thay bằng SelectKBest. Bước model có thể được thay bằng estimator khác trong từng nhánh search.

Đặt sparse_threshold=0.0 buộc ColumnTransformer tạo ma trận dense trong ví dụ nhỏ này. Với dữ liệu categorical có cardinality cao, dense matrix có thể tốn bộ nhớ lớn; khi đó nên giữ biểu diễn sparse và chọn các transformer tương thích với sparse input.

### 4.4. Khai báo các nhánh tìm kiếm

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

param_grid = [
    # Logistic Regression, không feature selection.
    {
        "preprocess__num__imputer__strategy": ["mean", "median"],
        "preprocess__num__expand": [
            "passthrough",
            PolynomialFeatures(degree=2, include_bias=False),
        ],
        "preprocess__num__scale": [
            StandardScaler(),
            "passthrough",
        ],
        "select": ["passthrough"],
        "model": [LogisticRegression(max_iter=3000)],
        "model__C": [0.1, 1.0, 10.0],
    },
    # Logistic Regression, có feature selection.
    {
        "preprocess__num__imputer__strategy": ["mean", "median"],
        "preprocess__num__expand": [
            "passthrough",
            PolynomialFeatures(degree=2, include_bias=False),
        ],
        "preprocess__num__scale": [
            StandardScaler(),
            "passthrough",
        ],
        "select": [SelectKBest(score_func=f_classif)],
        "select__k": [5, 10, "all"],
        "model": [LogisticRegression(max_iter=3000)],
        "model__C": [0.1, 1.0, 10.0],
    },
    # Random Forest, không feature selection.
    {
        "preprocess__num__imputer__strategy": ["median"],
        "preprocess__num__expand": ["passthrough"],
        "preprocess__num__scale": ["passthrough"],
        "select": ["passthrough"],
        "model": [RandomForestClassifier(random_state=42)],
        "model__n_estimators": [200, 400],
        "model__max_features": ["sqrt", 0.5],
        "model__min_samples_leaf": [1, 3],
    },
    # Random Forest, có feature selection.
    {
        "preprocess__num__imputer__strategy": ["median"],
        "preprocess__num__expand": ["passthrough"],
        "preprocess__num__scale": ["passthrough"],
        "select": [SelectKBest(score_func=f_classif)],
        "select__k": [5, 10, "all"],
        "model": [RandomForestClassifier(random_state=42)],
        "model__n_estimators": [200, 400],
        "model__max_features": ["sqrt", 0.5],
        "model__min_samples_leaf": [1, 3],
    },
]
~~~

Các nhánh trên cho phép lựa chọn đồng thời preprocessing, feature construction, feature selection, estimator và hyperparameters. Không phải mọi tổ hợp đều được thử: ví dụ polynomial expansion được xét với Logistic Regression, còn Random Forest dùng đặc trưng số gốc trong search space minh họa.

Việc giới hạn search space theo kiến thức mô hình giúp tránh các cấu hình không có ý nghĩa hoặc quá tốn kém.

### 4.5. Chạy cross-validation search

~~~python
inner_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
    return_train_score=True,
)

search.fit(X_dev, y_dev)

print("Best CV AUC:", search.best_score_)
print("Best parameters:", search.best_params_)
best_pipeline = search.best_estimator_
~~~

GridSearchCV clone pipeline cho mỗi cấu hình và mỗi fold. Mỗi lần fit sẽ học imputer, encoder, scaler, feature selector và estimator chỉ từ training fold tương ứng.

refit=True khiến GridSearchCV fit lại cấu hình tốt nhất trên toàn bộ X_dev và y_dev sau khi hoàn thành CV. best_estimator_ là pipeline đã refit, sẵn sàng dự đoán test hoặc dữ liệu mới.

### 4.6. Đánh giá test sau khi đã chốt

~~~python
from sklearn.metrics import (
    roc_auc_score,
    classification_report,
    confusion_matrix,
)

test_probability = best_pipeline.predict_proba(X_test)[:, 1]
test_auc = roc_auc_score(y_test, test_probability)
test_prediction = best_pipeline.predict(X_test)

print("Independent test AUC:", test_auc)
print(confusion_matrix(y_test, test_prediction))
print(classification_report(y_test, test_prediction))
~~~

Test chỉ được dùng sau khi đã chốt toàn bộ pipeline và search space. Nếu tiếp tục điều chỉnh dựa trên test results, test đã tham gia model selection; cần một tập đánh giá mới hoặc một thiết kế đánh giá độc lập khác.

## 5. Đọc kết quả tìm kiếm

### 5.1. Xem các cấu hình đứng đầu

~~~python
import pandas as pd

results = pd.DataFrame(search.cv_results_)
top_results = results.sort_values(
    "rank_test_score"
).loc[
    :,
    [
        "rank_test_score",
        "mean_test_score",
        "std_test_score",
        "mean_train_score",
        "params",
    ],
].head(10)

print(top_results.to_string(index=False))
~~~

Các cột quan trọng:

- mean_test_score: trung bình validation score qua các fold.
- std_test_score: độ biến động score giữa các fold.
- mean_train_score: train score nếu bật return_train_score.
- rank_test_score: thứ hạng theo scorer.
- params: toàn bộ lựa chọn preprocessing, feature và model của cấu hình.

Trong GridSearchCV, tên test_score ở cv_results_ là score trên validation fold của cross-validation, không phải independent test set mà ta giữ riêng.

### 5.2. Mean score cao chưa chắc là lựa chọn tốt nhất

Hai cấu hình có thể có mean CV score gần nhau nhưng độ biến động khác nhau:

| Cấu hình | Mean CV AUC | Std CV AUC |
| --- | ---: | ---: |
| A | 0,884 | 0,012 |
| B | 0,887 | 0,041 |

B có mean cao hơn một chút nhưng biến động lớn hơn. Cần xem:

- Chênh lệch có đáng kể so với độ biến động không?
- Cấu hình nào ổn định hơn trên các fold?
- Chi phí suy luận và bảo trì có khác nhau không?
- Có nhóm hoặc miền dữ liệu nào bị giảm hiệu quả không?

Không tự động chọn cấu hình có standard deviation thấp nhất; đó là một yếu tố bổ sung để ra quyết định.

### 5.3. Kiểm tra train–validation gap

Nếu mean_train_score cao hơn nhiều so với mean_test_score, pipeline có thể đang overfit. Một số nguyên nhân:

- Feature expansion tạo quá nhiều chiều.
- Feature selection không ổn định.
- Regularization quá yếu.
- Cây quá sâu hoặc leaf quá nhỏ.
- Dữ liệu train ít hoặc nhiễu.

Train score và CV score phải dùng cùng scorer để so sánh có ý nghĩa. Với một số scorer, chiều tối ưu là càng thấp càng tốt; cần đọc đúng dấu của score.

### 5.4. Kiểm tra lựa chọn feature

Nếu selector được chọn ở nhiều fold với số feature hoặc feature set khác nhau, điều đó có thể phản ánh tính không ổn định của dữ liệu hoặc các đặc trưng tương quan.

Có thể kiểm tra:

- Tần suất một feature được giữ lại.
- Sự thay đổi của feature set qua fold.
- Hiệu quả khi bỏ một nhóm feature.
- Khả năng diễn giải và tính sẵn có của feature trong production.

Không chọn feature cuối chỉ vì nó xuất hiện trong một cấu hình tốt nhất duy nhất; cần xem độ ổn định và ý nghĩa miền.

## 6. Grid Search, Randomized Search và các chiến lược khác

### 6.1. GridSearchCV

GridSearchCV thử mọi tổ hợp trong không gian liệt kê.

Ưu điểm:

- Dễ hiểu và tái lập.
- Bao phủ đầy đủ một grid nhỏ.
- Phù hợp khi có ít tham số và miền tìm kiếm hẹp.

Hạn chế:

- Số tổ hợp tăng theo tích số lựa chọn của từng tham số.
- Nhiều điểm trong grid có thể không cần thiết.
- Tốn thời gian khi so sánh nhiều họ mô hình.

Nếu có \(p\) tham số với số giá trị lần lượt là \(n_1,\ldots,n_p\), số cấu hình trong một grid đầy đủ là:

\[
N_{grid}=\prod_{j=1}^{p}n_j.
\]

Với \(K\) fold, số lượt fit xấp xỉ \(K\cdot N_{grid}\), chưa tính refit cuối và các nhánh khác.

### 6.2. RandomizedSearchCV

RandomizedSearchCV lấy mẫu một số cấu hình từ các phân phối hoặc danh sách giá trị:

~~~python
from sklearn.model_selection import RandomizedSearchCV
from scipy.stats import loguniform

random_search = RandomizedSearchCV(
    estimator=pipeline,
    param_distributions={
        "preprocess__num__imputer__strategy": ["mean", "median"],
        "preprocess__num__scale": [
            StandardScaler(),
            "passthrough",
        ],
        "select": ["passthrough"],
        "model": [LogisticRegression(max_iter=3000)],
        "model__C": loguniform(1e-3, 1e2),
    },
    n_iter=30,
    scoring="roc_auc",
    cv=inner_cv,
    random_state=42,
    n_jobs=-1,
    refit=True,
)

random_search.fit(X_dev, y_dev)
~~~

RandomizedSearchCV phù hợp khi không gian lớn và cần giới hạn ngân sách tìm kiếm. Phân phối log-uniform hữu ích với tham số dương trải qua nhiều bậc độ lớn như C.

### 6.3. Halving search

Successive halving bắt đầu với nhiều cấu hình và phân bổ ít tài nguyên cho mỗi cấu hình. Sau mỗi vòng, loại cấu hình yếu và tăng tài nguyên cho cấu hình còn lại.

Trong scikit-learn có HalvingGridSearchCV và HalvingRandomSearchCV ở experimental API trong các phiên bản cần bật import tương ứng. Cần kiểm tra phiên bản thư viện và ý nghĩa resource trước khi dùng.

### 6.4. Bayesian optimization

Bayesian optimization xây dựng một mô hình surrogate để ước lượng quan hệ giữa siêu tham số và score, sau đó chọn điểm thử tiếp theo theo acquisition function.

Nó có thể tiết kiệm số lần đánh giá khi mỗi lần fit đắt đỏ, nhưng cần thêm thư viện hoặc hạ tầng, xử lý được không gian tham số có điều kiện và kiểm soát noise của CV score.

### 6.5. Chọn chiến lược theo ngân sách

| Điều kiện | Chiến lược phù hợp |
| --- | --- |
| Không gian nhỏ, ít tham số | GridSearchCV |
| Không gian rộng, tham số có nhiều bậc độ lớn | RandomizedSearchCV |
| Fit đắt, có thể cấp tài nguyên tăng dần | Successive halving |
| Mỗi lần đánh giá rất tốn kém, cần tìm kiếm thích nghi | Bayesian optimization |

Dù dùng chiến lược nào, validation score vẫn có thể bị overfit nếu thử quá nhiều phương án và không giữ đánh giá độc lập.

## 7. Các quyết định tiền xử lý và đặc trưng cần cân nhắc

### 7.1. Imputation

Mean và median thường phù hợp cho biến số liên tục trong các tình huống đơn giản. Median ít nhạy với outlier hơn mean. Constant imputation có thể hữu ích khi missingness mang thông tin hoặc cần một giá trị mặc định có ý nghĩa.

Có thể thêm missingness indicator nếu việc thiếu dữ liệu có ý nghĩa:

~~~python
from sklearn.impute import SimpleImputer

SimpleImputer(
    strategy="median",
    add_indicator=True,
)
~~~

Tuy nhiên, missing indicator cũng có thể học quy trình thu thập riêng của train và không ổn định khi triển khai. Cần đánh giá trên dữ liệu có cơ chế thiếu tương tự production.

### 7.2. Scaling

- StandardScaler chuẩn hóa theo mean và standard deviation.
- RobustScaler dùng median và quantile range, ít nhạy với outlier hơn.
- MinMaxScaler đưa giá trị vào khoảng xác định dựa trên train range.
- Không scale có thể phù hợp với tree-based models hoặc feature đã có đơn vị tương thích.

Scaling được fit trong từng fold. Với dữ liệu mới vượt train range, MinMaxScaler có thể tạo giá trị ngoài khoảng [0, 1] nếu không clip; đây không tự động là lỗi, nhưng cần hiểu hành vi đó.

### 7.3. Encoding categorical

OneHotEncoder thường phù hợp cho categorical nominal vì không áp đặt thứ tự giả giữa các category. OrdinalEncoder có thể phù hợp khi category thật sự có thứ tự hoặc estimator xử lý category theo cách thích hợp.

Không dùng mã số 0, 1, 2 cho các category nominal rồi mặc định khoảng cách giữa chúng có ý nghĩa. Với category mới, cần định nghĩa hành vi rõ ràng, chẳng hạn handle_unknown="ignore".

### 7.4. Feature construction

PolynomialFeatures tạo lũy thừa và tương tác giữa biến số. Nó hữu ích khi mô hình cơ sở không tự học tương tác, nhưng số feature tăng nhanh:

\[
N_{features}\approx {p+d\choose d}
\]

với \(p\) đặc trưng đầu vào và bậc đa thức tối đa \(d\), nếu tính cả các hạng tử đến bậc \(d\) theo quy ước đầy đủ. Cần cân nhắc memory, overfitting và khả năng diễn giải.

Các feature theo domain như tỷ lệ, mật độ, độ trễ hoặc khoảng cách có thể hữu ích hơn việc sinh mọi tương tác. Chúng vẫn phải được tạo bằng thông tin có sẵn tại thời điểm dự đoán.

### 7.5. Feature selection

SelectKBest xếp hạng feature theo một score riêng lẻ. Nó đơn giản nhưng có thể bỏ sót tương tác hoặc giữ các feature tương quan dư thừa.

SelectFromModel chọn feature theo hệ số hoặc importance của một estimator. RFE loại feature lặp lại dựa trên estimator. Các phương pháp này tốn thêm thời gian và cũng phải fit bên trong CV.

Feature selection không luôn cải thiện hiệu quả. Với mô hình regularized hoặc tree ensemble, lựa chọn feature có thể không đem lại lợi ích đủ lớn để bù độ phức tạp.

## 8. Tránh leakage khi tìm kiếm nhiều thành phần

### 8.1. Không fit preprocessing trước CV

Không chạy fit_transform trên toàn bộ dữ liệu rồi đưa kết quả vào GridSearchCV. Dù sau đó estimator được cross-validate, scaler hoặc selector đã nhìn thấy validation folds.

### 8.2. Không chọn feature trước CV bằng toàn bộ nhãn

Nếu dùng correlation với target, ANOVA, mutual information hoặc model importance để chọn feature trước khi chia fold, validation labels đã tham gia lựa chọn.

Đưa selector vào Pipeline để nó fit lại trong mỗi training fold.

### 8.3. Resampling chỉ trên training fold

Với class imbalance, không áp dụng SMOTE hoặc oversampling trước khi cross-validation. Đặt sampler trong imbalanced-learn Pipeline để resampling chỉ xảy ra khi fit từng training fold.

### 8.4. Chọn threshold và calibration bên trong quy trình

Nếu threshold hoặc calibration ảnh hưởng đến quyết định cuối, chúng cũng là một phần của model selection. Không điều chỉnh chúng bằng test set.

### 8.5. Giữ đúng cấu trúc dữ liệu

Pipeline không sửa được split sai:

- Grouped data cần group-aware splitter.
- Time series cần split theo thứ tự thời gian.
- Nhiều cửa sổ chồng lấn cần gap/purge nếu có thông tin chia sẻ.
- Candidate hoặc query trong ranking cần giữ đúng đơn vị đánh giá.

Nếu cần ước lượng hiệu quả của cả quy trình tìm kiếm sau nhiều lần lựa chọn, dùng nested cross-validation hoặc một test set độc lập được giữ riêng.

## 9. Đánh giá và chọn pipeline cuối

### 9.1. Chọn theo metric đã định trước

Không chọn metric sau khi xem kết quả. Ví dụ:

- ROC-AUC đo thứ tự score trên cả hai lớp.
- Average Precision hữu ích khi lớp dương hiếm.
- F1 phù hợp khi cần cân bằng precision và recall ở một threshold.
- MAE hoặc RMSE cho regression tùy chi phí sai số.

Nếu mục tiêu là chi phí nghiệp vụ, có thể định nghĩa scorer tùy chỉnh, nhưng phải cố định cách tính trước khi search.

### 9.2. Kiểm tra nhiều lát cắt dữ liệu

Ngoài mean CV score, hãy kiểm tra hiệu quả theo:

- Nhóm khách hàng hoặc khu vực.
- Lớp hiếm.
- Khoảng thời gian.
- Thiết bị hoặc nguồn dữ liệu.
- Nhóm feature có missingness cao.

Một pipeline có mean tốt nhưng thất bại trên nhóm quan trọng có thể không phù hợp production.

### 9.3. Refit và test độc lập

Với refit=True, GridSearchCV fit lại cấu hình tốt nhất trên toàn bộ development data. Sau khi search hoàn tất:

1. Ghi lại best_params_, best_score_ và các CV results cần thiết.
2. Dùng best_estimator_ làm pipeline cuối.
3. Đánh giá trên test độc lập đúng một lần.
4. Không quay lại tuning theo test score nếu muốn giữ test như đánh giá cuối.

Nếu dùng nested CV để ước lượng hiệu quả của quy trình lựa chọn, outer scores là kết quả đánh giá; inner best score không thay thế outer estimate.

### 9.4. Sau khi triển khai

Lưu toàn bộ pipeline, không chỉ estimator cuối. Pipeline chứa:

- Imputation statistics.
- Encoder categories.
- Scaling parameters.
- Feature selector và thứ tự feature.
- Estimator và siêu tham số.

Khi dự đoán dữ liệu mới, gọi trực tiếp pipeline đã fit. Theo dõi missingness, category mới, phân phối feature và metric sau khi nhãn thực tế xuất hiện.

## 10. Những lỗi thường gặp

1. **Tối ưu estimator riêng lẻ:** bỏ qua tương tác giữa preprocessing và model.
2. **Tiền xử lý trước cross-validation:** gây leakage từ validation folds.
3. **Feature selection ngoài pipeline:** nhãn validation ảnh hưởng đến tập feature.
4. **Dùng một grid cho mọi estimator:** truyền tham số không tồn tại hoặc tạo tổ hợp vô nghĩa.
5. **Passthrough nhưng vẫn truyền tham số con:** ví dụ select="passthrough" cùng select__k.
6. **Search space quá lớn:** tăng chi phí và nguy cơ chọn cấu hình may mắn.
7. **Không xem train–validation gap:** bỏ qua dấu hiệu overfitting.
8. **Chỉ xem mean score:** bỏ qua độ biến động và nhóm dữ liệu yếu.
9. **Chọn threshold trên test:** làm mất tính độc lập của test.
10. **Không giữ pipeline:** production có thể áp dụng preprocessing khác lúc train.
11. **Dùng dense one-hot cho cardinality cao:** có thể gây tốn bộ nhớ.
12. **Dùng random split sai cấu trúc:** leakage theo group hoặc thời gian vẫn xảy ra dù pipeline đúng.

## 11. Quy trình tìm kiếm tổng thể

~~~mermaid
flowchart TD
    A["Xác định target, metric và đơn vị độc lập"] --> B["Chia development và test"]
    B --> C["Xác định nhóm cột và preprocessing"]
    C --> D["Xây dựng Pipeline + ColumnTransformer"]
    D --> E["Tạo các nhánh search có điều kiện"]
    E --> F["Cross-validation trên development data"]
    F --> G["So sánh mean, std và train-validation gap"]
    G --> H["Chốt pipeline và siêu tham số"]
    H --> I["Refit trên toàn bộ development data"]
    I --> J["Đánh giá test độc lập"]
    J --> K["Lưu pipeline và theo dõi production"]
~~~

Checklist trước khi chấp nhận pipeline:

1. Tất cả bước học từ dữ liệu có nằm trong Pipeline/ColumnTransformer không?
2. Numeric và categorical features có được xử lý đúng kiểu không?
3. Missing values và category chưa thấy có quy tắc rõ ràng không?
4. Feature construction có dùng thông tin chỉ xuất hiện sau thời điểm dự đoán không?
5. Feature selection có được fit lại trong từng fold không?
6. Các nhánh param grid có tham số hợp lệ với estimator và transformer không?
7. Search space có phù hợp với số mẫu, số feature và ngân sách tính toán không?
8. Splitter có tôn trọng nhóm hoặc thứ tự thời gian không?
9. Metric đã được chọn trước và phản ánh mục tiêu chưa?
10. Có kiểm tra train–validation gap và độ ổn định giữa các fold không?
11. Test có được giữ riêng đến khi pipeline đã chốt không?
12. Đã lưu toàn bộ pipeline cùng phiên bản dữ liệu và cấu hình chưa?

## 12. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Tương tác giữa preprocessing và estimator

Một nhóm chọn StandardScaler trên validation cho Logistic Regression rồi dùng cùng preprocessing đó cho Random Forest.

a. Vì sao kết luận này chưa chắc tối ưu?

b. Hãy nêu một cách tìm kiếm công bằng hơn.

c. Với Random Forest, scaling thường có vai trò gì?

### Bài 2 — Tên tham số trong Pipeline

Pipeline có các bước preprocess, select và model. Trong preprocess có transformer con tên num, bên trong có imputer.

a. Tên tham số để tìm strategy của imputer là gì?

b. Tên tham số để tìm C của Logistic Regression ở bước model là gì?

c. Vì sao dùng dấu __?

### Bài 3 — Param grid có điều kiện

Một search có hai lựa chọn: select="passthrough" hoặc select=SelectKBest(...). Nhóm đặt cả select__k=[5,10] vào cùng một dictionary.

a. Vì sao cấu hình này lỗi?

b. Nên cấu trúc param_grid thế nào?

c. Nếu một nhánh sinh ít hơn 5 feature, cần làm gì?

### Bài 4 — Leakage trong feature selection

Một nhóm chạy SelectKBest trên toàn bộ dữ liệu trước GridSearchCV, rồi cross-validate estimator trên các feature đã chọn.

a. Leakage nằm ở đâu?

b. Cách sửa bằng Pipeline?

c. Nếu chọn k bằng CV, k cần được chọn ở đâu?

### Bài 5 — Tính số lần fit

Một grid có 24 cấu hình và dùng 5-fold CV.

a. Có bao nhiêu lượt fit trong cross-validation, chưa tính refit?

b. Nếu bật refit=True, có thêm bao nhiêu lượt fit cuối?

c. Nếu mở rộng thành 200 cấu hình, điều gì thay đổi?

### Bài 6 — Chọn kết quả search

Hai pipeline có kết quả:

- Pipeline A: mean CV AUC = 0,89; std = 0,01.
- Pipeline B: mean CV AUC = 0,90; std = 0,05.

a. Pipeline nào có mean score cao hơn?

b. Vì sao không nên chỉ nhìn mean để quyết định?

c. Nêu thêm ba yếu tố cần xem trước khi triển khai.

### Gợi ý tự đối chiếu

**Bài 1.** a. Preprocessing tương tác với estimator; lựa chọn tốt cho mô hình tuyến tính không nhất thiết tốt cho cây. b. Đưa scaler và estimator vào cùng Pipeline, tạo các nhánh search riêng cho Logistic Regression và Random Forest, đánh giá bằng cùng CV protocol. c. Cây dựa trên ngưỡng chia nên thường ít nhạy với scaling đơn điệu của feature.

**Bài 2.** a. preprocess__num__imputer__strategy. b. model__C. c. Dấu __ cho phép truy cập tham số lồng trong estimator và transformer theo tên bước.

**Bài 3.** a. Khi select là passthrough, bước không có tham số k. b. Dùng list hai dictionary: một dictionary chỉ có passthrough; dictionary còn lại có SelectKBest và select__k. c. Giới hạn k không vượt số feature nhỏ nhất có thể sinh ra trong nhánh, hoặc thiết kế nhánh có số feature phù hợp.

**Bài 4.** a. Selector đã nhìn thấy toàn bộ dữ liệu và nhãn validation trước khi chia fold. b. Đưa SelectKBest thành bước trong Pipeline trước estimator. c. Chọn k bên trong CV search; mỗi fold chỉ fit selector trên training fold.

**Bài 5.** a. \(24\times5=120\) lượt fit. b. Thêm 1 lượt refit trên toàn bộ development data. c. Có \(200\times5=1000\) lượt CV fit, cộng refit; thời gian và tài nguyên tăng mạnh.

**Bài 6.** a. B có mean AUC cao hơn. b. B có biến động lớn hơn; chênh lệch mean 0,01 có thể nhỏ so với độ biến động giữa folds. c. Kiểm tra hiệu quả theo nhóm, chi phí suy luận, độ ổn định feature selection, độ phức tạp vận hành, calibration và hiệu quả trên test độc lập.

## Tổng kết

Lựa chọn preprocessing, feature construction, feature selection, estimator và hyperparameters nên được thực hiện như một quy trình thống nhất. Pipeline và ColumnTransformer giúp tổ chức các bước đó, đồng thời bảo đảm từng bước học từ dữ liệu chỉ fit trên training fold. Không gian tìm kiếm có thể dùng list các dictionary để mô tả những nhánh estimator và tham số có điều kiện hợp lệ. GridSearchCV phù hợp với grid nhỏ; RandomizedSearchCV, successive halving hoặc Bayesian optimization phù hợp với các ngân sách và không gian khác nhau. Sau khi chọn pipeline bằng cross-validation, refit trên development data và chỉ đánh giá test độc lập sau khi quy trình đã chốt. Lưu toàn bộ pipeline để production áp dụng đúng preprocessing và feature transformations như lúc huấn luyện.
