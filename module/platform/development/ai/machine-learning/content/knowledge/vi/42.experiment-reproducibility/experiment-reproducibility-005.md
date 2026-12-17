# Đóng gói pipeline từ dữ liệu đầu vào đến dự đoán

Một mô hình học máy trong notebook chưa phải là một hệ thống dự đoán hoàn chỉnh. Khi đưa mô hình vào ứng dụng, dữ liệu có thể đến từ API, tệp CSV, hàng đợi sự kiện hoặc cơ sở dữ liệu. Dữ liệu đó cần được kiểm tra, chuyển đổi đúng cách, đưa qua các bước tiền xử lý đã học trong quá trình huấn luyện, rồi mới đến estimator để tạo dự đoán.

Nếu chỉ lưu estimator cuối cùng, nhóm triển khai có thể vô tình dùng một cách điền giá trị thiếu, mã hóa category hoặc chuẩn hóa khác với lúc huấn luyện. Kết quả là cùng một bản ghi nhưng dự đoán trong notebook và dự đoán ở production khác nhau.

**Đóng gói pipeline** là tổ chức và lưu toàn bộ quy trình từ dữ liệu đầu vào đến kết quả dự đoán thành một artifact có thể nạp lại, kiểm thử, version hóa và triển khai. Artifact cần đi cùng hợp đồng dữ liệu, metadata thực nghiệm, môi trường phụ thuộc và các kiểm tra bảo đảm hành vi nhất quán.

Trong bài này, ta sử dụng scikit-learn để minh họa cách đóng gói:

\[
\text{Dữ liệu thô}
\rightarrow
\text{Kiểm tra schema}
\rightarrow
\text{Feature engineering}
\rightarrow
\text{Preprocessing}
\rightarrow
\text{Estimator}
\rightarrow
\text{Dự đoán}.
\]

Mục tiêu là giúp người học tạo ra một gói mô hình có thể tái lập và sử dụng an toàn trong batch inference hoặc online serving.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao cần đóng gói toàn bộ pipeline thay vì chỉ lưu estimator.
2. Phân biệt bước kiểm tra dữ liệu với bước biến đổi học tham số từ dữ liệu.
3. Xây dựng Pipeline và ColumnTransformer cho dữ liệu số và phân loại.
4. Đóng gói feature engineering cùng preprocessing và model.
5. Lưu model artifact kèm manifest mô tả dữ liệu, code, metric và phiên bản môi trường.
6. Nạp artifact và tạo hàm dự đoán dùng chung cho batch hoặc online serving.
7. Kiểm thử schema, round-trip serialization và training-serving parity.
8. Version hóa, theo dõi và rollback pipeline khi triển khai.

## 1. Vì sao phải đóng gói cả pipeline?

### 1.1. Estimator chỉ là một phần của quy trình

Một mô hình phân loại có thể được huấn luyện qua các bước:

1. Điền giá trị thiếu cho biến số bằng median.
2. Điền category thiếu bằng giá trị phổ biến nhất.
3. One-hot encode biến phân loại.
4. Chuẩn hóa biến số.
5. Huấn luyện Logistic Regression.
6. Chuyển xác suất thành quyết định bằng threshold.

Nếu chỉ lưu Logistic Regression, hệ thống serving phải tự triển khai lại bốn bước đầu. Chỉ cần thứ tự cột khác, category mới hoặc median khác là kết quả có thể thay đổi.

Pipeline lưu các transformer đã fit cùng estimator. Khi gọi predict hoặc predict_proba, pipeline áp dụng đúng các phép biến đổi đã học rồi mới gọi mô hình cuối.

### 1.2. Training-serving skew

Training-serving skew là khác biệt giữa cách dữ liệu được xử lý khi huấn luyện và khi dự đoán.

Ví dụ:

- Train điền missing bằng median 42, serving điền bằng 0.
- Train one-hot encode theo thứ tự category A, B, C; serving tự tạo thứ tự B, A, C.
- Train tính chi tiêu trung bình theo tháng; serving dùng tổng chi tiêu.
- Train chuẩn hóa theo đơn vị nghìn đồng; serving gửi đơn vị đồng.
- Train dùng giá trị feature tại thời điểm dự đoán; serving lấy giá trị mới nhất sau sự kiện.

Những sai lệch này có thể làm giảm hiệu quả mà không gây exception. Vì vậy, pipeline cần chứa các phép biến đổi học từ dữ liệu và hệ thống cần có hợp đồng schema rõ ràng.

### 1.3. Artifact không chỉ là một tệp model

Một bản phát hành có thể gồm:

| Thành phần | Vai trò |
| --- | --- |
| Model artifact | Pipeline đã fit, sẵn sàng dự đoán |
| Manifest | Phiên bản, dữ liệu, metric, target và cấu hình |
| Feature schema | Tên cột, kiểu, đơn vị, quy tắc null và ràng buộc |
| Environment lock | Phiên bản Python và thư viện |
| Test suite | Kiểm tra schema, dự đoán và hành vi biên |
| Release metadata | Mã commit, thời điểm tạo, người hoặc quy trình phát hành |

Không phải mọi hệ thống đều cần tách các thành phần thành nhiều tệp. Điều quan trọng là thông tin cần thiết để nạp, kiểm tra và vận hành artifact phải được lưu cùng phiên bản.

### 1.4. Pipeline tái lập là gì?

Một pipeline có thể tái lập khi nhóm có thể xác định:

- Dữ liệu và nhãn nào đã được dùng.
- Mã nguồn và cấu hình nào tạo ra artifact.
- Thư viện và phiên bản nào đã chạy.
- Các bước biến đổi và tham số đã fit.
- Metric và tập đánh giá nào đã được báo cáo.
- Cách nạp artifact và tạo dự đoán.

Tái lập không nhất thiết có nghĩa mọi phần cứng đều tạo ra từng bit giống hệt nhau. Một số phép toán song song hoặc GPU có thể không xác định hoàn toàn. Cần phân biệt tái lập quy trình, tái lập kết quả trong sai số cho phép và bitwise reproducibility.

## 2. Ranh giới giữa kiểm tra dữ liệu và preprocessing

### 2.1. Kiểm tra schema trước pipeline

Schema validation kiểm tra dữ liệu có đúng hợp đồng đầu vào hay không:

- Có đủ cột bắt buộc không?
- Có cột thừa không?
- Kiểu dữ liệu có đúng không?
- Đơn vị đo có đúng không?
- Giá trị có nằm trong miền hợp lệ không?
- Thời điểm feature có trước prediction time không?

Các kiểm tra này không nên học median, mean hoặc danh sách category từ toàn bộ tập dữ liệu. Chúng xác nhận dữ liệu có phù hợp để đưa vào pipeline hay không.

### 2.2. Preprocessing bên trong pipeline

Các bước học tham số từ dữ liệu phải được fit trên training data:

- SimpleImputer học giá trị điền.
- StandardScaler học mean và standard deviation.
- OneHotEncoder học danh sách category.
- PCA học các thành phần chính.
- Feature selector học điểm hoặc hệ số để chọn biến.
- Target encoder học thống kê target theo category.

Đặt các bước này trong Pipeline hoặc ColumnTransformer để mỗi fold chỉ fit trên phần training của fold đó. Đây là cách tránh validation hoặc test ảnh hưởng đến preprocessing.

### 2.3. Feature engineering xác định và feature engineering có học

Có thể phân biệt:

- **Biến đổi xác định:** phép tính được định nghĩa sẵn, ví dụ chi tiêu chia số đơn hàng, chuyển đơn vị hoặc tách ngày thành thứ trong tuần.
- **Biến đổi học từ dữ liệu:** ước lượng mean, ngưỡng, vocabulary, category mapping, PCA hoặc target statistics.

Cả hai có thể nằm trong pipeline để đảm bảo thứ tự và cách thực hiện nhất quán. Với biến đổi học từ dữ liệu, fit phải chỉ nhìn training fold. Với biến đổi xác định, cần bảo đảm chỉ dùng thông tin hợp lệ tại thời điểm dự đoán.

### 2.4. Hợp đồng dữ liệu đầu vào

Một hợp đồng schema nên mô tả tối thiểu:

| Thuộc tính | Ví dụ |
| --- | --- |
| Tên cột | age, monthly_spend, region |
| Kiểu dữ liệu | float, integer, string |
| Đơn vị | tuổi tính theo năm, chi tiêu tính theo nghìn đồng |
| Null policy | cho phép thiếu hay bắt buộc có |
| Miền hợp lệ | age không âm, order_count không âm |
| Category policy | category đã biết và cách xử lý category mới |
| Availability | feature phải có trước thời điểm dự đoán |
| Schema version | phiên bản hợp đồng dữ liệu |

Không nên âm thầm sửa dữ liệu không hợp lệ theo cách không được ghi lại. Có thể từ chối bản ghi, đưa vào quarantine hoặc áp dụng quy tắc đã định nghĩa trước.

## 3. Xây dựng pipeline bằng scikit-learn

### 3.1. Cấu trúc tổng thể

Một pipeline có thể gồm:

~~~text
Raw DataFrame
    |
    v
Feature Engineering
    |
    v
ColumnTransformer
    |-----------------------|
    v                       v
Numeric Pipeline       Categorical Pipeline
    |                       |
    v                       v
Imputation               Imputation
Scaling                  One-Hot Encoding
    |                       |
    |-----------|-----------|
                v
             Estimator
                |
                v
        predict / predict_proba
~~~

Pipeline điều phối thứ tự các bước. ColumnTransformer áp dụng những chuỗi biến đổi khác nhau cho từng nhóm cột.

### 3.2. Ví dụ dữ liệu

Giả sử hệ thống dự đoán khách hàng có rời bỏ dịch vụ hay không. Dữ liệu đầu vào gồm:

- age: tuổi.
- tenure_months: số tháng sử dụng.
- monthly_spend: chi tiêu tháng.
- order_count: số đơn hàng.
- region: khu vực.
- plan_type: loại gói.

Ta tạo thêm đặc trưng spend_per_order bằng chi tiêu tháng chia số đơn hàng. Nếu order_count bằng 0 hoặc bị thiếu, đặc trưng này sẽ là missing và được xử lý bởi imputer.

### 3.3. Custom transformer cho feature engineering

Một transformer tự viết cần tuân theo giao diện scikit-learn và có thể được clone, fit, transform. Trong ví dụ, phép tính đặc trưng là xác định, không ước lượng thống kê từ dữ liệu.

~~~python
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class AddDerivedFeatures(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("Expected a pandas DataFrame")

        required = {"monthly_spend", "order_count"}
        missing = required - set(X.columns)
        if missing:
            raise ValueError(
                f"Missing columns: {sorted(missing)}"
            )

        self.feature_names_in_ = np.asarray(
            X.columns, dtype=object
        )
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("Expected a pandas DataFrame")

        missing = set(self.feature_names_in_) - set(X.columns)
        if missing:
            raise ValueError(
                f"Missing columns: {sorted(missing)}"
            )

        result = X.loc[:, self.feature_names_in_].copy()
        denominator = result["order_count"].replace(0, np.nan)
        result["spend_per_order"] = (
            result["monthly_spend"] / denominator
        )
        return result

    def get_feature_names_out(self, input_features=None):
        if input_features is None:
            input_features = self.feature_names_in_
        return np.asarray(
            list(input_features) + ["spend_per_order"],
            dtype=object,
        )
~~~

Trong dự án thật, đặt class này trong một module Python có đường dẫn import ổn định, ví dụ package features. Không chỉ định nghĩa class trong một notebook tạm thời rồi lưu artifact, vì khi nạp lại ở môi trường khác, Python có thể không tìm thấy class đã được serialize.

### 3.4. Numeric và categorical preprocessing

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "age",
    "tenure_months",
    "monthly_spend",
    "order_count",
    "spend_per_order",
]

categorical_features = [
    "region",
    "plan_type",
]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("num", numeric_pipeline, numeric_features),
        ("cat", categorical_pipeline, categorical_features),
    ],
)
~~~

OneHotEncoder với handle_unknown="ignore" tránh lỗi khi serving gặp category chưa xuất hiện trong training data. Category mới sẽ không có cột one-hot tương ứng trong bộ đã fit. Hệ thống vẫn cần theo dõi tần suất category mới vì category mới tăng mạnh có thể là dấu hiệu drift.

### 3.5. Ghép feature engineering, preprocessing và estimator

~~~python
from sklearn.linear_model import LogisticRegression

model_pipeline = Pipeline([
    ("features", AddDerivedFeatures()),
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])
~~~

Khi gọi fit, pipeline thực hiện lần lượt:

1. Fit và transform feature engineering.
2. Fit imputer, scaler và encoder trong ColumnTransformer.
3. Fit Logistic Regression trên ma trận đã biến đổi.

Khi gọi predict_proba, pipeline sử dụng lại đúng các tham số đã fit. Không tính lại median hoặc danh sách category từ batch inference.

### 3.6. Tìm siêu tham số bên trong pipeline

Tên tham số lồng nhau dùng dấu gạch dưới kép. Ví dụ:

- classifier__C: regularization strength của Logistic Regression.
- preprocess__num__imputer__strategy: chiến lược imputation cho numeric features.

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

inner_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=model_pipeline,
    param_grid={
        "classifier__C": [0.1, 1.0, 10.0],
        "preprocess__num__imputer__strategy": [
            "mean",
            "median",
        ],
    },
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

# validate_input is the shared schema contract defined in the
# serving section below and imported from the project package.
X_dev = validate_input(X_dev)
X_test = validate_input(X_test)

search.fit(X_dev, y_dev)
selected_pipeline = search.best_estimator_
~~~

Mọi bước học từ dữ liệu đều nằm trong pipeline, nên GridSearchCV fit preprocessing riêng trên training fold. Với dữ liệu có nhóm hoặc thời gian, thay StratifiedKFold bằng splitter phù hợp với đơn vị độc lập và mục tiêu triển khai.

## 4. Huấn luyện và đánh giá trước khi đóng gói

### 4.1. Giữ test độc lập

Trước khi tìm kiếm, chia dữ liệu thành development set và test set theo mục tiêu đánh giá. Dùng development set cho preprocessing fit, CV, lựa chọn siêu tham số và quyết định threshold. Chỉ dùng test sau khi quy trình đã được chốt.

Với dữ liệu có nhóm, chia theo group nếu cần tổng quát hóa sang group mới. Với dự báo tương lai, dùng time-based split. Một pipeline đúng không thể bù cho một cách chia dữ liệu sai.

### 4.2. Đánh giá pipeline đã chọn

~~~python
from sklearn.metrics import (
    roc_auc_score,
    classification_report,
    confusion_matrix,
)

test_probability = selected_pipeline.predict_proba(X_test)[:, 1]
test_auc = roc_auc_score(y_test, test_probability)

# Threshold phải được chọn trên validation theo mục tiêu nghiệp vụ.
decision_threshold = 0.35
test_prediction = (
    test_probability >= decision_threshold
).astype(int)

print("Test ROC-AUC:", test_auc)
print(confusion_matrix(y_test, test_prediction))
print(classification_report(y_test, test_prediction))
~~~

Threshold 0,35 trong ví dụ chỉ là giá trị minh họa. Trong dự án thực, chọn threshold trên validation hoặc theo một hàm chi phí đã định nghĩa trước, không chọn bằng test labels.

### 4.3. Chốt pipeline cuối

Với refit=True, GridSearchCV đã fit best_estimator_ trên toàn bộ development data. Có thể đóng gói selected_pipeline sau khi test evaluation hoàn tất và quy trình được chốt.

Nếu sau đó huấn luyện lại trên cả development và test, artifact mới không còn là chính mô hình đã được đánh giá trên test. Khi làm vậy, cần ghi rõ lineage: test score thuộc mô hình trước đó, còn artifact mới được fit trên tập dữ liệu lớn hơn và cần quy trình đánh giá độc lập phù hợp.

## 5. Kiểm tra dữ liệu khi serving

### 5.1. Schema validation

Đầu vào serving nên được kiểm tra trước khi gọi pipeline. Ví dụ sau yêu cầu đúng các cột đã định nghĩa, sắp xếp lại theo thứ tự chuẩn và kiểm tra một số ràng buộc miền.

~~~python
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "age",
    "tenure_months",
    "monthly_spend",
    "order_count",
    "region",
    "plan_type",
]

NUMERIC_COLUMNS = [
    "age",
    "tenure_months",
    "monthly_spend",
    "order_count",
]


def validate_input(raw: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(raw, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame")

    missing = set(REQUIRED_COLUMNS) - set(raw.columns)
    unexpected = set(raw.columns) - set(REQUIRED_COLUMNS)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )
    if unexpected:
        raise ValueError(
            f"Unexpected columns: {sorted(unexpected)}"
        )

    X = raw.loc[:, REQUIRED_COLUMNS].copy()

    for column in NUMERIC_COLUMNS:
        X[column] = pd.to_numeric(X[column], errors="raise")

    if np.isinf(X[NUMERIC_COLUMNS].to_numpy(dtype=float)).any():
        raise ValueError("Numeric features must not contain infinity")

    for column in ["region", "plan_type"]:
        X[column] = X[column].astype("string")
        X[column] = X[column].astype(object).where(
            X[column].notna(), np.nan
        )

    if (X["age"].dropna() < 0).any():
        raise ValueError("age must be non-negative")
    if (X["order_count"].dropna() < 0).any():
        raise ValueError("order_count must be non-negative")
    if (X["monthly_spend"].dropna() < 0).any():
        raise ValueError("monthly_spend must be non-negative")

    return X
~~~

Quy tắc từ chối cột thừa là một lựa chọn strict schema. Một API khác có thể cho phép cột mở rộng nhưng phải ghi rõ cách xử lý. Không tự động bỏ cột hoặc ép kiểu không có kiểm soát vì có thể che giấu thay đổi upstream.

### 5.2. Kiểm tra miền giá trị và tính sẵn có

Ngoài kiểu dữ liệu, cần kiểm tra:

- Đơn vị có đúng không.
- Timestamp có đúng timezone không.
- Giá trị có nằm trong miền hợp lệ không.
- Missingness có tăng bất thường không.
- Category mới có xuất hiện không.
- Feature có thực sự có sẵn tại prediction time không.

Một cột numeric hợp lệ về kiểu vẫn có thể sai đơn vị, ví dụ gửi đồng trong khi model được huấn luyện với nghìn đồng. Đây là lỗi schema ngữ nghĩa và cần được kiểm tra ở lớp hợp đồng dữ liệu.

## 6. Lưu model artifact và manifest

### 6.1. Model bundle

Có thể lưu pipeline cùng threshold và metadata trong một bundle:

~~~python
import joblib
import platform
import sklearn
from pathlib import Path

bundle = {
    "pipeline": selected_pipeline,
    "decision_threshold": float(decision_threshold),
    "metadata": {
        "model_name": "customer_churn_classifier",
        "model_version": "1.0.0",
        "target_definition": "churn within 30 days after prediction time",
        "feature_schema_version": "1",
        "data_version": "customer_snapshot_2026_01",
        "git_commit": "4a92c1d7e6b8f3a1c5d9e2f7a4b6c8d0e1f3a5b7",
        "python_version": platform.python_version(),
        "sklearn_version": sklearn.__version__,
        "best_cv_roc_auc": float(search.best_score_),
        "test_roc_auc": float(test_auc),
        "decision_threshold": float(decision_threshold),
    },
}

artifact_path = Path("model_bundle.joblib")
joblib.dump(bundle, artifact_path)
~~~

Giá trị `git_commit` bên dưới là mã 40-hex tổng hợp chỉ dùng cho ví dụ giảng dạy; bản build thực tế phải lấy chính xác revision nguồn từ `git rev-parse HEAD`, ghi nhận `worktree_clean` là `true` khi `git status --porcelain` không trả về dòng nào và `false` khi có thay đổi, đồng thời không được phát hành ID minh họa này như một commit thực tế.

### 6.2. Manifest riêng

Manifest là tài liệu máy đọc được để tìm hiểu artifact mà không cần nạp object đã serialize:

~~~python
import json
from pathlib import Path

manifest = {
    "model_name": bundle["metadata"]["model_name"],
    "model_version": bundle["metadata"]["model_version"],
    "artifact_file": artifact_path.name,
    "target_definition": bundle["metadata"]["target_definition"],
    "feature_schema_version": bundle["metadata"]["feature_schema_version"],
    "data_version": bundle["metadata"]["data_version"],
    "git_commit": bundle["metadata"]["git_commit"],
    "python_version": bundle["metadata"]["python_version"],
    "sklearn_version": bundle["metadata"]["sklearn_version"],
    "best_cv_roc_auc": bundle["metadata"]["best_cv_roc_auc"],
    "test_roc_auc": bundle["metadata"]["test_roc_auc"],
    "decision_threshold": bundle["decision_threshold"],
}

Path("manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
~~~

Feature schema cũng nên được lưu thành tệp riêng để upstream và serving có thể kiểm tra hợp đồng mà không phải nạp model:

~~~python
feature_schema = {
    "schema_version": "1",
    "required_columns": REQUIRED_COLUMNS,
    "numeric_columns": NUMERIC_COLUMNS,
    "categorical_columns": ["region", "plan_type"],
    "units": {
        "age": "years",
        "tenure_months": "months",
        "monthly_spend": "thousand_vnd",
        "order_count": "count",
    },
    "null_policy": {
        "numeric": "impute_with_fitted_median",
        "categorical": "impute_with_fitted_most_frequent",
    },
    "constraints": {
        "age": ">= 0",
        "monthly_spend": ">= 0",
        "order_count": ">= 0",
    },
}

Path("feature_schema.json").write_text(
    json.dumps(feature_schema, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
~~~

Có thể bổ sung SHA-256 của artifact, mã dữ liệu, mã cấu hình, thời điểm tạo UTC, metric theo subgroup và đường dẫn đến environment lock. Manifest không nên chứa dữ liệu cá nhân hoặc bí mật.

### 6.3. Cấu trúc thư mục phát hành

~~~text
model-release/
    model_bundle.joblib
    manifest.json
    feature_schema.json
    requirements.lock
    tests/
        test_schema.py
        test_roundtrip.py
        test_predictions.py
~~~

Mỗi release nên bất biến sau khi được phát hành. Nếu thay model, feature schema, threshold hoặc preprocessing, tạo version mới để có thể so sánh và rollback.

### 6.4. Cảnh báo khi nạp artifact

Joblib dựa trên cơ chế serialization của Python. Không nạp artifact từ nguồn không đáng tin cậy: deserialization có thể thực thi mã. Chỉ nạp artifact từ registry hoặc kho lưu trữ đã được kiểm soát, xác minh checksum/chữ ký và giới hạn quyền truy cập.

Artifact Python cũng phụ thuộc phiên bản thư viện. Không giả định joblib file được tạo bởi một phiên bản scikit-learn sẽ luôn tương thích với mọi phiên bản sau này. Ghi và khóa phiên bản môi trường, rồi kiểm thử nạp lại trong đúng môi trường phát hành.

## 7. Nạp artifact và tạo hàm dự đoán

### 7.1. Nạp model bundle

~~~python
import joblib

loaded_bundle = joblib.load("model_bundle.joblib")
loaded_pipeline = loaded_bundle["pipeline"]
loaded_threshold = loaded_bundle["decision_threshold"]
~~~

Chỉ nạp artifact đã được xác thực từ nguồn tin cậy và trong môi trường tương thích với manifest.

### 7.2. Hàm dự đoán dùng chung

~~~python
import pandas as pd


def predict_batch(raw_batch, bundle):
    X = validate_input(raw_batch)
    pipeline = bundle["pipeline"]
    threshold = bundle["decision_threshold"]

    classes = list(pipeline.classes_)
    positive_index = classes.index(1)
    probability = pipeline.predict_proba(X)[:, positive_index]
    prediction = (probability >= threshold).astype(int)

    return pd.DataFrame({
        "probability_churn": probability,
        "prediction": prediction,
    }, index=raw_batch.index)
~~~

Hàm này luôn chạy schema validation trước, sau đó dùng pipeline đã fit để biến đổi và dự đoán. Threshold được lấy từ bundle để tránh dùng một giá trị khác với cấu hình đã phát hành.

### 7.3. Batch inference

Với batch inference, dữ liệu thường được đọc theo lô:

1. Đọc batch từ nguồn.
2. Kiểm tra schema và miền giá trị.
3. Gọi predict_batch.
4. Ghi dự đoán, model version và prediction timestamp.
5. Lưu trạng thái lỗi hoặc bản ghi bị từ chối để điều tra.

Batch cần có quy tắc xử lý khi một phần bản ghi không hợp lệ. Có thể tách valid rows và quarantine invalid rows, nhưng phải ghi số lượng và lý do; không âm thầm loại bỏ.

### 7.4. Online serving

Với online serving:

- API nhận một bản ghi hoặc một batch nhỏ.
- Kiểm tra schema trước khi dự đoán.
- Nạp model một lần khi service khởi động, không nạp lại ở mỗi request.
- Ghi model version, latency, prediction ID và trạng thái.
- Đặt timeout, giới hạn kích thước request và quy tắc fallback.

Không ghi raw sensitive features vào log nếu không cần thiết. Dùng ID tham chiếu và chính sách retention phù hợp.

## 8. Kiểm thử pipeline đã đóng gói

### 8.1. Schema tests

Kiểm tra:

- Đủ cột bắt buộc.
- Cột thừa hoặc thiếu được xử lý theo contract.
- Kiểu dữ liệu và đơn vị.
- Giá trị âm hoặc ngoài miền.
- Null ở từng nhóm feature.
- Category chưa thấy.
- DataFrame rỗng hoặc chỉ có một dòng.

### 8.2. Round-trip serialization

Sau khi lưu và nạp lại, dự đoán phải giữ nguyên trong sai số số học cho phép:

~~~python
import joblib
import numpy as np

sample = validate_input(X_test.iloc[:10])
before_save = selected_pipeline.predict_proba(sample)[:, 1]

joblib.dump(
    {"pipeline": selected_pipeline,
     "decision_threshold": decision_threshold},
    "roundtrip_test.joblib",
)

reloaded = joblib.load("roundtrip_test.joblib")
after_load = reloaded["pipeline"].predict_proba(sample)[:, 1]

np.testing.assert_allclose(
    before_save,
    after_load,
    rtol=1e-10,
    atol=1e-12,
)
~~~

Round-trip test xác nhận object được serialize và nạp lại có hành vi dự đoán nhất quán trong cùng môi trường.

### 8.3. Training-serving parity

Training-serving parity kiểm tra cùng một bản ghi cho kết quả tương đương khi đi qua hai đường xử lý:

- Đường offline dùng để tạo dữ liệu đánh giá.
- Đường serving dùng để nhận dữ liệu từ API hoặc batch job.

Nên lưu một tập golden records đã được kiểm tra và dự đoán kỳ vọng hoặc tolerance. Mỗi lần thay pipeline hoặc service, chạy lại để phát hiện thay đổi ngoài dự kiến.

### 8.4. Kiểm thử hành vi biên

Các trường hợp nên có:

- order_count bằng 0, khiến spend_per_order trở thành missing.
- monthly_spend bị thiếu.
- region là category chưa thấy.
- Một dòng đầu vào có cột sai kiểu.
- Cột bắt buộc bị thiếu.
- Giá trị âm vi phạm miền.
- Batch lớn và batch chỉ một mẫu.

Test không chỉ kiểm tra service có chạy mà còn phải xác nhận kết quả hoặc lỗi trả về đúng contract.

### 8.5. Integration test từ raw input đến prediction

Một integration test nên gọi đúng public function của serving:

~~~python
def test_prediction_contract(raw_valid_batch, loaded_bundle):
    result = predict_batch(raw_valid_batch, loaded_bundle)

    assert list(result.columns) == [
        "probability_churn",
        "prediction",
    ]
    assert len(result) == len(raw_valid_batch)
    assert result["probability_churn"].between(0, 1).all()
    assert result["prediction"].isin([0, 1]).all()
~~~

Fixture raw_valid_batch và loaded_bundle được tạo trong test suite. Test này xác minh contract đầu ra, không thay thế đánh giá metric trên tập dữ liệu độc lập.

## 9. Quản lý phiên bản và môi trường

### 9.1. Version hóa các thành phần

Một release nên xác định:

- Model version.
- Feature schema version.
- Data snapshot/version.
- Code commit.
- Hyperparameter configuration.
- Python version.
- Phiên bản scikit-learn, pandas, numpy và joblib.
- Threshold hoặc decision policy.

Chỉ tăng model version khi có thay đổi artifact hoặc hành vi. Nếu schema thay đổi, cần version schema riêng để hệ thống upstream và downstream phối hợp.

### 9.2. Khóa môi trường

Dùng lock file hoặc container image đã được kiểm tra. Không chỉ ghi tên thư viện mà bỏ qua phiên bản cụ thể.

Môi trường tái lập cần ghi:

- Python interpreter version.
- Phiên bản package trực tiếp và phụ thuộc gián tiếp.
- Hệ điều hành hoặc base image.
- CPU/GPU và runtime nếu ảnh hưởng kết quả.
- Biến môi trường có ảnh hưởng đến phép tính.

### 9.3. Random seeds và nondeterminism

Đặt seed cho các bước có ngẫu nhiên:

- Train/test split.
- Cross-validation splitter.
- Estimator.
- Bootstrap hoặc ensemble sampling.
- Augmentation nếu có.

Seed giúp tái lập nhiều nguồn ngẫu nhiên nhưng không bảo đảm bitwise reproducibility trong mọi thư viện và phần cứng. Ghi rõ tolerance khi so sánh kết quả.

### 9.4. Data lineage

Lưu thông tin để truy vết:

- Nguồn dữ liệu.
- Truy vấn hoặc snapshot ID.
- Thời điểm lấy dữ liệu.
- Quy tắc làm sạch.
- Định nghĩa target và prediction window.
- Quy tắc loại mẫu.
- Mã pipeline và cấu hình.

Không cần lưu dữ liệu thô vào manifest. Dùng ID, version hoặc hash phù hợp với quyền truy cập và chính sách bảo mật.

## 10. Triển khai, monitoring và rollback

### 10.1. Release bất biến

Không ghi đè artifact đang phục vụ. Tạo release version mới, chạy test, sau đó chuyển alias hoặc cấu hình serving sang version mới khi được chấp thuận.

### 10.2. Monitoring dữ liệu

Theo dõi:

- Tỷ lệ missing theo feature.
- Tần suất category mới.
- Min/max và phân phối feature.
- Đơn vị, schema và timestamp.
- Feature freshness.
- Số lượng bản ghi bị từ chối.

Một schema drift có thể làm pipeline lỗi ngay; một distribution drift có thể không làm lỗi kỹ thuật nhưng làm giảm chất lượng dự đoán.

### 10.3. Monitoring mô hình

Khi nhãn thực tế đã có, theo dõi:

- Metric tổng thể và theo nhóm.
- Calibration.
- Error rate hoặc residual.
- Selective risk nếu có abstention.
- Chênh lệch offline/online.
- Tỷ lệ fallback.

Với nhãn đến muộn, chỉ tính metric trên cohort đã đủ thời gian trưởng thành. Không xem mẫu chưa có nhãn là negative.

### 10.4. Rollback

Rollback cần khôi phục đồng bộ:

- Model artifact.
- Manifest và schema tương ứng.
- Environment hoặc image tương thích.
- Threshold và policy.
- Feature generation contract.

Chỉ đổi model file nhưng giữ schema hoặc feature code của version mới có thể làm lỗi nặng hơn. Kiểm tra rollback trong môi trường staging trước khi cần dùng.

## 11. Lỗi thường gặp khi đóng gói

1. **Chỉ lưu estimator:** bỏ mất imputer, scaler, encoder hoặc feature selector.
2. **Tính preprocessing ngoài pipeline:** tạo leakage và khó tái lập.
3. **Feature engineering chỉ nằm trong notebook:** serving không tái tạo đúng feature.
4. **Custom transformer không import được:** artifact không nạp lại ở môi trường mới.
5. **Không có schema contract:** upstream đổi tên cột hoặc đơn vị nhưng model vẫn nhận dữ liệu.
6. **Không lưu threshold:** serving dùng quyết định khác với lúc đánh giá.
7. **Không ghi data version và commit:** không truy vết được nguồn gốc artifact.
8. **Không khóa dependency:** cùng code nhưng môi trường khác tạo hành vi khác.
9. **Nạp artifact không tin cậy:** có nguy cơ thực thi mã khi deserialize.
10. **Không test round-trip:** artifact lưu được nhưng không nạp hoặc dự đoán đúng.
11. **Không test category mới và missingness:** lỗi chỉ xuất hiện khi gặp dữ liệu thật.
12. **Đánh giá test nhiều lần:** test bị dùng để lựa chọn mô hình và không còn độc lập.
13. **Rollback không đồng bộ:** model và schema không cùng phiên bản.

## 12. Quy trình đóng gói đầu-cuối

~~~mermaid
flowchart TD
    A["Xác định prediction contract và schema"] --> B["Chia dữ liệu theo mục tiêu đánh giá"]
    B --> C["Xây dựng Pipeline + ColumnTransformer"]
    C --> D["Tìm siêu tham số trên development data"]
    D --> E["Đánh giá test độc lập"]
    E --> F["Chốt pipeline và decision policy"]
    F --> G["Lưu artifact + manifest + schema"]
    G --> H["Nạp lại trong môi trường phát hành"]
    H --> I["Schema, round-trip và parity tests"]
    I --> J["Release và serving"]
    J --> K["Monitoring, versioning và rollback"]
~~~

Checklist trước khi phát hành:

1. Prediction time và target window đã được định nghĩa chưa?
2. Schema có tên cột, kiểu, đơn vị, null policy và miền hợp lệ chưa?
3. Mọi bước học từ dữ liệu có nằm trong pipeline không?
4. Custom transformer có import được từ package phát hành không?
5. Unknown category và missing values có hành vi rõ ràng không?
6. Model đã được đánh giá trên split phù hợp với mục tiêu chưa?
7. Threshold có được chọn từ validation và lưu cùng artifact không?
8. Manifest có data version, code commit và dependency versions không?
9. Artifact có được nạp lại trong đúng môi trường không?
10. Round-trip và training-serving parity tests có đạt không?
11. Logging có lưu model version và prediction timestamp không?
12. Có kế hoạch monitoring và rollback đồng bộ không?

## 13. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Chỉ lưu estimator

Một nhóm huấn luyện Logistic Regression sau khi median imputation, one-hot encoding và scaling. Khi triển khai, nhóm chỉ lưu Logistic Regression.

a. Những thông tin nào bị mất?

b. Vì sao tự viết lại preprocessing ở serving dễ tạo skew?

c. Cách đóng gói phù hợp là gì?

### Bài 2 — Custom transformer

Một custom transformer tạo feature spend_per_order. Class được định nghĩa trong notebook và artifact được lưu bằng joblib.

a. Vì sao nạp artifact ở service khác có thể thất bại?

b. Nên đặt class ở đâu?

c. Cần test nào sau khi nạp lại?

### Bài 3 — Schema contract

Model được train với monthly_spend tính bằng nghìn đồng. Serving gửi giá trị theo đồng.

a. Vì sao kiểu dữ liệu đúng vẫn chưa đủ?

b. Nên ghi điều gì trong schema?

c. Nên xử lý thế nào khi đơn vị không đúng?

### Bài 4 — Threshold và test set

Một nhóm thử nhiều threshold trên test labels rồi chọn threshold có F1 cao nhất để lưu vào artifact.

a. Vì sao test không còn độc lập?

b. Threshold nên được chọn trên tập nào?

c. Sau khi chốt threshold, test được dùng thế nào?

### Bài 5 — Round-trip

Pipeline dự đoán xác suất trước khi lưu là 0,713421. Sau khi nạp lại, xác suất là 0,713421 trong cùng môi trường.

a. Điều này xác minh điều gì?

b. Điều này chưa xác minh điều gì?

c. Nêu hai test bổ sung cần có.

### Bài 6 — Rollback

Version 2 đổi tên feature và encoder categories. Khi rollback chỉ model artifact về version 1, service vẫn dùng schema version 2.

a. Rủi ro nào có thể xảy ra?

b. Những thành phần nào cần rollback đồng bộ?

c. Làm sao kiểm tra rollback trước khi production gặp sự cố?

### Gợi ý tự đối chiếu

**Bài 1.** a. Median, category mapping, feature order, scaling parameters và thứ tự preprocessing. b. Dễ khác cách xử lý null, unknown category, đơn vị hoặc thứ tự cột. c. Đóng gói toàn bộ preprocessing và estimator trong một sklearn Pipeline, lưu artifact đã fit.

**Bài 2.** a. Python có thể không tìm thấy module/class gốc khi unpickle. b. Đặt class trong package có đường dẫn import ổn định và đưa package vào môi trường phát hành. c. Round-trip serialization, transform parity và prediction parity trên golden records.

**Bài 3.** a. Model diễn giải giá trị theo scale đã học; sai đơn vị làm phân phối đầu vào thay đổi rất lớn. b. Ghi tên cột, kiểu, đơn vị, miền hợp lệ và schema version. c. Từ chối hoặc quarantine dữ liệu sai đơn vị, không tự đoán và chuyển đổi ngầm.

**Bài 4.** a. Nhiều lựa chọn đã được thực hiện dựa trên test labels nên metric test bị optimistic. b. Chọn threshold trên validation theo mục tiêu hoặc cost function đã định nghĩa. c. Đánh giá đúng một lần sau khi đã chốt pipeline và threshold.

**Bài 5.** a. Xác minh serialization round-trip giữ hành vi dự đoán trong tolerance ở cùng môi trường. b. Chưa chứng minh model tổng quát hóa, schema hợp lệ, serving parity, calibration hoặc hiệu quả trên nhóm mới. c. Schema tests, unknown-category tests, golden-record parity, integration test và metric theo subgroup.

**Bài 6.** a. Pipeline version 1 có thể không nhận schema hoặc feature layout version 2, gây lỗi hoặc dự đoán sai. b. Model artifact, schema, feature code, threshold, manifest và environment tương thích. c. Chạy rollback drill trên staging bằng dữ liệu đại diện và kiểm tra prediction parity trước khi chuyển traffic.

## Tổng kết

Đóng gói pipeline nghĩa là lưu và vận hành toàn bộ đường đi từ dữ liệu đầu vào đến dự đoán: kiểm tra schema, feature engineering, preprocessing, estimator và decision policy. Pipeline và ColumnTransformer giữ các phép biến đổi đã fit nhất quán giữa train và serving; manifest ghi lại nguồn gốc dữ liệu, code, môi trường và metric. Một release đáng tin cần schema contract, artifact bất biến, dependency được khóa, round-trip serialization, training-serving parity và test cho các trường hợp biên. Khi triển khai, theo dõi dữ liệu, metric và version; rollback phải khôi phục model cùng schema và feature code tương thích. Đây là nền tảng để kết quả thực nghiệm có thể được tái lập và sử dụng ổn định ngoài môi trường notebook.
