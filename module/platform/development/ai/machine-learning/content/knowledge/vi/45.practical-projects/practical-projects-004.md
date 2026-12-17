# Lập pipeline phân loại dữ liệu bảng với kiểm soát leakage

## 1. Mục tiêu của dự án

Một dự án phân loại dữ liệu bảng thường bắt đầu bằng một file CSV hoặc một bảng trong kho dữ liệu, nhưng mô hình chỉ là một phần của hệ thống. Để kết quả đánh giá có ý nghĩa, nhóm cần xác định đúng nhãn, hiểu thời điểm các đặc trưng có sẵn, chia dữ liệu theo cách phản ánh môi trường triển khai, đặt tiền xử lý bên trong pipeline và giữ tập kiểm tra cuối cùng độc lập.

**Lập pipeline phân loại dữ liệu bảng với kiểm soát leakage** là xây dựng một quy trình từ dữ liệu thô đến dự đoán có thể tái lập, trong đó mọi bước học tham số hoặc lựa chọn dựa trên dữ liệu chỉ được fit trên phần huấn luyện tương ứng. Quy trình này ngăn thông tin từ validation/test lọt vào preprocessing, feature selection, tuning hoặc tạo đặc trưng.

Trong mô-đun **AI_MACHINE_LEARNING**, dự án kết hợp các kỹ năng chuyển bài toán thực tế thành bài toán phân loại, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện mô hình cổ điển, so sánh metric và phân tích khả năng khái quát hóa.

Sau dự án, bạn có thể:

- Xác định đơn vị dự đoán, target, thời điểm dự đoán và mục tiêu nghiệp vụ.
- Phân biệt feature hợp lệ với target leakage và thông tin chỉ xuất hiện trong tương lai.
- Chọn cách chia train/validation/test phù hợp với dữ liệu độc lập, dữ liệu nhóm hoặc dữ liệu thời gian.
- Xây dựng `ColumnTransformer` và `Pipeline` cho biến số và biến phân loại.
- So sánh baseline Logistic Regression và mô hình cây trên cùng thiết kế đánh giá.
- Tuning trong cross-validation mà không làm rò rỉ validation/test.
- Đánh giá bằng metric phù hợp, chọn threshold và kiểm tra theo nhóm.
- Lưu pipeline, phiên bản dữ liệu, cấu hình và kết quả để tái lập.

## 2. Bài toán thực hành: dự đoán khách hàng rời bỏ

Ta xây dựng một ví dụ phân loại nhị phân để dự đoán khách hàng có rời bỏ dịch vụ trong 30 ngày tiếp theo hay không. Đây là dữ liệu giả định về cấu trúc; tên cột và quy tắc phải được điều chỉnh theo nguồn dữ liệu thực tế.

### 2.1. Đơn vị dự đoán

- **Một hàng:** một khách hàng tại một thời điểm snapshot.
- **Prediction time:** thời điểm tạo snapshot và phát sinh dự đoán.
- **Target:** `churned_30d`, bằng 1 nếu khách hàng rời bỏ trong 30 ngày sau prediction time, bằng 0 nếu không.
- **Feature window:** thông tin đã biết tại hoặc trước prediction time, chẳng hạn hoạt động trong 30 hoặc 90 ngày trước đó.
- **Target window:** khoảng thời gian sau prediction time dùng để xác định nhãn.

Nếu một khách hàng có nhiều snapshot theo thời gian, các hàng không độc lập. Khi đó cần chia dữ liệu theo khách hàng hoặc theo thời gian tùy mục tiêu triển khai; không được mặc định random split theo hàng là phù hợp.

### 2.2. Ví dụ schema

| Trường | Vai trò | Kiểu | Có thể dùng làm feature? | Ghi chú |
| --- | --- | --- | --- | --- |
| `customer_id` | Định danh | String | Thường không | Dùng để join, group split và audit |
| `prediction_time` | Metadata thời gian | Datetime | Không trực tiếp trong ví dụ | Xác định thời điểm được phép quan sát feature |
| `tenure_months` | Feature | Numeric | Có | Thời gian sử dụng dịch vụ tại prediction time |
| `monthly_fee` | Feature | Numeric | Có | Phí hiện tại, đơn vị phải thống nhất |
| `support_tickets_90d` | Feature | Numeric | Có | Số yêu cầu hỗ trợ đã khả dụng trong 90 ngày trước đó |
| `payment_method` | Feature | Categorical | Có | Phương thức thanh toán tại prediction time |
| `contract_type` | Feature | Categorical | Có | Loại hợp đồng có hiệu lực tại prediction time |
| `churned_30d` | Target | Binary | Không | Nhãn được xác định từ target window |
| `cancellation_date` | Outcome metadata | Datetime | Không | Có thể chỉ tồn tại sau prediction time |
| `retention_offer_accepted` | Outcome metadata | Binary | Không trong ví dụ | Có thể là kết quả của quy trình sau dự đoán |

Không nên chọn feature chỉ vì cột có tương quan mạnh với target. `cancellation_date` hoặc `retention_offer_accepted` có thể gần như tiết lộ nhãn nhưng chỉ xuất hiện sau quyết định. Đưa chúng vào train sẽ tạo metric đẹp giả tạo và mô hình không thể sử dụng đúng lúc trong production.

## 3. Xác định mục tiêu và metric trước khi lập pipeline

Trước khi viết code, hãy trả lời:

1. Mô hình dự đoán điều gì và ở thời điểm nào?
2. Dự đoán được dùng để hỗ trợ quyết định nào?
3. False positive và false negative gây chi phí gì?
4. Tỷ lệ lớp dương trong môi trường triển khai là bao nhiêu?
5. Cần tối ưu chất lượng xếp hạng, quyết định tại threshold hay xác suất?

Với bài toán churn, bỏ sót khách hàng sắp rời bỏ có thể làm mất doanh thu; cảnh báo nhầm có thể khiến doanh nghiệp tốn chi phí ưu đãi không cần thiết. Không có metric duy nhất phù hợp trong mọi tình huống.

| Mục tiêu | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Xếp hạng khách hàng có nguy cơ | Average Precision / PR AUC, ROC AUC | Mô hình có đưa nhóm dương lên đầu danh sách không? |
| Chọn nhóm cần liên hệ | Precision, Recall, F1, Precision@k, Recall@k | Với năng lực liên hệ giới hạn, tìm được bao nhiêu khách hàng thực sự rời bỏ? |
| Dùng xác suất để tính ngân sách | Brier score, log loss, calibration curve | Xác suất có phản ánh tần suất thực tế không? |
| Kiểm soát chi phí | Expected cost hoặc expected utility | Chi phí FP/FN và chi phí can thiệp là bao nhiêu? |

Với dữ liệu mất cân bằng, accuracy có thể gây hiểu nhầm. Nếu chỉ 5% khách hàng rời bỏ, mô hình luôn dự đoán lớp 0 vẫn đạt 95% accuracy nhưng không tìm được khách hàng nào cần ưu tiên.

## 4. Nhận diện data leakage trước khi chia dữ liệu

Data leakage xảy ra khi thông tin không được phép có trong quá trình dự đoán ảnh hưởng đến huấn luyện hoặc đánh giá. Leakage làm kết quả offline lạc quan và không phản ánh hiệu năng khi triển khai.

### 4.1. Target leakage

Feature chứa trực tiếp hoặc gián tiếp kết quả cần dự đoán. Ví dụ:

- `cancellation_date` khi dự đoán churn trước ngày hủy.
- `account_closed_reason` được ghi sau khi khách hàng rời bỏ.
- `retention_offer_accepted` chỉ được tạo sau khi nhân viên đã liên hệ.

### 4.2. Temporal leakage

Feature được tạo từ sự kiện sau prediction time. Ví dụ, dùng tổng số yêu cầu hỗ trợ trong cả tháng để dự đoán churn ở đầu tháng, dù một phần yêu cầu chỉ phát sinh sau thời điểm dự đoán.

### 4.3. Aggregation leakage

Feature tổng hợp theo khách hàng được tính trên toàn bộ lịch sử, bao gồm giao dịch tương lai. Ví dụ `avg_monthly_usage` được tính bằng cả các tháng sau snapshot.

### 4.4. Preprocessing leakage

Các bước như imputation, scaling, encoding, feature selection hoặc PCA được fit trên toàn bộ dữ liệu trước khi chia fold. Validation/test đã góp phần xác định tham số biến đổi.

### 4.5. Duplicate và entity leakage

Các bản ghi trùng hoặc nhiều snapshot của cùng khách hàng xuất hiện ở cả train và test. Nếu mục tiêu là dự đoán cho khách hàng mới, việc này có thể làm mô hình ghi nhớ đặc điểm riêng của khách hàng thay vì học quy luật tổng quát.

### 4.6. Selection và tuning leakage

Thử nhiều cấu hình trên test rồi chọn cấu hình tốt nhất cũng là một dạng rò rỉ thông tin đánh giá. Test không còn độc lập sau khi kết quả của nó đã ảnh hưởng quyết định.

## 5. Chọn cách chia train, validation và test

Split phải phản ánh câu hỏi khái quát hóa.

### 5.1. Random stratified split

Phù hợp khi các hàng gần độc lập, không có cấu trúc nhóm hoặc thời gian quan trọng, và muốn giữ tỷ lệ lớp tương tự giữa các tập.

`stratify=y` giúp tỷ lệ lớp trong các tập gần với tỷ lệ tổng thể. Nó không giải quyết leakage theo khách hàng hoặc thời gian.

### 5.2. Group split

Nếu một khách hàng có nhiều hàng, cần cân nhắc `GroupShuffleSplit` hoặc `StratifiedGroupKFold` để các hàng cùng khách hàng không nằm ở cả train và test. Chọn cách chia dựa trên mục tiêu:

- Dự đoán snapshot tương lai của khách hàng đã biết: có thể cần time split theo khách hàng.
- Dự đoán cho khách hàng hoàn toàn mới: giữ toàn bộ khách hàng ở một phía của split.

### 5.3. Time-based split

Nếu triển khai trên dữ liệu tương lai, nên dùng thời gian:

- Train: giai đoạn cũ.
- Validation: giai đoạn sau train.
- Test: giai đoạn mới nhất, chưa dùng để lựa chọn.

Với target window 30 ngày và nhãn được xác nhận trễ, cần bảo đảm các nhãn trong train đã trưởng thành trước cutoff. Có thể cần gap hoặc embargo để tránh cửa sổ feature/target chồng lấn và thông tin đến muộn.

### 5.4. Ví dụ split cho dữ liệu độc lập

Ví dụ code trong bài dùng random stratified split với giả định mỗi hàng là một đơn vị độc lập. Chia 60% train, 20% validation và 20% test. Nếu giả định này không đúng, phải thay bằng group/time split.

```python
from sklearn.model_selection import train_test_split

X_train_valid, X_test, y_train_valid, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

X_train, X_valid, y_train, y_valid = train_test_split(
    X_train_valid,
    y_train_valid,
    test_size=0.25,
    random_state=43,
    stratify=y_train_valid,
)
```

Tập test được tách ngay từ đầu và chỉ dùng một lần sau khi lựa chọn mô hình, threshold và các quyết định khác đã khóa.

## 6. Kiểm tra dữ liệu và xác định feature hợp lệ

Trước khi fit, tạo data contract cho mỗi cột:

- Ý nghĩa, kiểu dữ liệu và đơn vị.
- Bắt buộc hay tùy chọn.
- Miền giá trị và danh mục hợp lệ.
- Quy tắc missing và unknown.
- Nguồn và thời điểm khả dụng.
- Vai trò: feature, target, ID hoặc metadata.

### 6.1. Kiểm tra target

- Target chỉ có các nhãn hợp lệ.
- Không có target missing trong các hàng dùng để huấn luyện có giám sát.
- Định nghĩa positive class rõ ràng.
- Target được xác định bằng sự kiện trong đúng target window.
- Không dùng thông tin được tạo sau prediction time làm feature.

### 6.2. Kiểm tra duplicate

Không xóa duplicate một cách máy móc. Cần phân biệt:

- Cùng ID xuất hiện do retry hoặc lỗi ingestion.
- Nhiều snapshot hợp lệ của cùng khách hàng.
- Hai khách hàng khác nhau có giá trị feature giống nhau.
- Một sự kiện xuất hiện nhiều lần do join sai.

Nếu join bảng khách hàng với bảng giao dịch, kiểm tra cardinality của join. Một join one-to-many có thể nhân bản hàng và làm thay đổi trọng số quan sát.

### 6.3. Kiểm tra thời điểm feature

Với mỗi snapshot tại thời điểm \(t\), feature chỉ được dùng nếu đã khả dụng tại \(t\). Nếu nguồn dữ liệu đến trễ, cần kiểm tra `available_at`, không chỉ `event_time`.

Đối với feature tổng hợp, mọi bản ghi đóng góp phải nằm trong feature window và đã khả dụng trước prediction time. Nên tạo feature bằng truy vấn point-in-time correct hoặc feature store có hỗ trợ as-of join.

## 7. Xây dựng preprocessing bằng ColumnTransformer

Dữ liệu bảng thường có cả biến số và biến phân loại. Mỗi nhóm cần phép biến đổi khác nhau.

### 7.1. Numeric features

Một pipeline số có thể gồm:

1. Imputation bằng median hoặc chiến lược phù hợp.
2. Thêm missing indicator nếu bản thân việc thiếu có ý nghĩa.
3. Scaling với estimator nhạy thang đo.

Median imputer phải được fit trên train fold. Không tính median từ toàn bộ dữ liệu trước cross-validation.

### 7.2. Categorical features

Một pipeline phân loại có thể gồm:

1. Chuẩn hóa giá trị theo quy tắc nguồn đã xác nhận.
2. Imputation cho category missing.
3. One-hot encoding.
4. Chính sách cho category chưa từng xuất hiện.

`OneHotEncoder(handle_unknown="ignore")` tránh lỗi kỹ thuật khi gặp category mới bằng cách mã hóa thành vector không kích hoạt cột category đã biết. Nó không chứng minh mô hình hiểu category mới. Cần theo dõi unknown rate và cân nhắc fallback/review nếu category mới nằm ngoài phạm vi đánh giá.

### 7.3. Vì sao dùng ColumnTransformer?

`ColumnTransformer` áp dụng các pipeline khác nhau cho các nhóm cột và ghép kết quả. Khi đặt nó trong `Pipeline`, toàn bộ preprocessing được fit riêng trong mỗi training fold.

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "tenure_months",
    "monthly_fee",
    "support_tickets_90d",
]

categorical_features = [
    "payment_method",
    "contract_type",
]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])
```

Danh sách cột phải được kiểm tra với schema thực tế. Nếu có feature datetime hoặc text, cần xây dựng transformer riêng và bảo đảm phép biến đổi không dùng thông tin tương lai.

## 8. Xây dựng baseline trước khi tuning

Baseline tạo mốc so sánh và giúp phát hiện lỗi dữ liệu. Có thể bắt đầu bằng:

- DummyClassifier để biết mức dự đoán ngây thơ.
- Logistic Regression để có baseline tuyến tính, dễ kiểm tra.
- Một mô hình cây như Random Forest để khảo sát quan hệ phi tuyến.

Không nên tuning quá sớm khi chưa xác nhận split, target, feature availability và preprocessing.

### 8.1. Logistic Regression

Logistic Regression phù hợp làm baseline cho phân loại nhị phân, có thể dùng regularization và cung cấp xác suất. Mô hình thường nhạy với scaling khi có regularization.

### 8.2. Random Forest

Random Forest kết hợp nhiều cây quyết định và có thể học quan hệ phi tuyến. Mô hình thường ít nhạy với scaling hơn, nhưng vẫn cần preprocessing cho missing/categorical theo pipeline phù hợp.

### 8.3. Dummy baseline

DummyClassifier tạo mốc tối thiểu. Nếu mô hình phức tạp không cải thiện đáng kể so với dummy, cần kiểm tra chất lượng feature, định nghĩa target, leakage và độ khó thực tế của bài toán.

## 9. Tuning trong cross-validation

Cross-validation được dùng trên training set để so sánh cấu hình. Mỗi fold phải tự fit imputer, scaler, encoder và estimator chỉ trên phần train của fold.

Ví dụ GridSearchCV cho Logistic Regression:

```python
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline

pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("model", LogisticRegression(max_iter=3000)),
])

param_grid = {
    "model__C": [0.01, 0.1, 1.0, 10.0],
    "model__class_weight": [None, "balanced"],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    refit=True,
    error_score="raise",
)

search.fit(X_train, y_train)
print("Best parameters:", search.best_params_)
print("Best CV average precision:", search.best_score_)
best_model = search.best_estimator_
```

`class_weight="balanced"` có thể giúp mô hình chú ý hơn đến lớp hiếm, nhưng xác suất đầu ra có thể không còn calibration theo prevalence tự nhiên. Cần đánh giá calibration nếu dùng `predict_proba` như xác suất rủi ro.

`best_score_` là kết quả dùng để lựa chọn cấu hình trong CV, không phải ước lượng cuối hoàn toàn độc lập sau khi đã thử nhiều cấu hình. Cần validation hoặc test chưa dùng để lựa chọn để đánh giá cuối.

## 10. So sánh nhiều họ mô hình

Để so sánh Logistic Regression và Random Forest, giữ nguyên split, preprocessing policy, metric và ngân sách tuning. Có thể chạy GridSearchCV riêng cho từng estimator, sau đó so sánh trên cùng validation.

Ví dụ cấu hình Random Forest:

```python
from sklearn.ensemble import RandomForestClassifier

rf_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("model", RandomForestClassifier(random_state=42, n_jobs=1)),
])

rf_param_grid = {
    "model__n_estimators": [200, 400],
    "model__max_depth": [None, 8, 16],
    "model__min_samples_leaf": [1, 3, 8],
}

rf_search = GridSearchCV(
    estimator=rf_pipeline,
    param_grid=rf_param_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
    refit=True,
    error_score="raise",
)

rf_search.fit(X_train, y_train)
```

Sau tuning, dùng `X_valid` để so sánh candidate theo metric chính và guardrail. Không chọn mô hình bằng test.

## 11. Đánh giá trên validation

Với phân loại mất cân bằng, Average Precision hoặc PR AUC thường giúp quan sát chất lượng xếp hạng lớp dương. ROC AUC vẫn có ích nhưng có thể trông tốt ngay cả khi precision thấp ở prevalence rất nhỏ.

```python
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
)

validation_probability = best_model.predict_proba(X_valid)[:, 1]

print("Validation AP:", average_precision_score(y_valid, validation_probability))
print("Validation ROC AUC:", roc_auc_score(y_valid, validation_probability))
```

Khi chọn mô hình, ngoài metric chính cần xem:

- Metric trên nhóm quan trọng.
- Độ ổn định qua fold.
- Khoảng cách train-validation.
- Calibration nếu cần xác suất.
- Latency, bộ nhớ và chi phí vận hành.

## 12. Chọn threshold theo mục tiêu

Mặc định `predict()` thường dùng threshold 0,5 cho classifier xác suất. Threshold này không nhất thiết phù hợp với prevalence hoặc chi phí nghiệp vụ.

Nếu mục tiêu là tối đa F1, có thể tìm threshold trên validation:

```python
import numpy as np
from sklearn.metrics import precision_recall_curve

precision, recall, thresholds = precision_recall_curve(
    y_valid,
    validation_probability,
)

f1_values = (
    2 * precision[:-1] * recall[:-1]
    / np.maximum(precision[:-1] + recall[:-1], 1e-12)
)

best_index = int(np.nanargmax(f1_values))
selected_threshold = float(thresholds[best_index])
print("Selected threshold:", selected_threshold)
print("Validation F1:", f1_values[best_index])
```

Đây chỉ là ví dụ khi F1 là mục tiêu đã chọn. Nếu nghiệp vụ có chi phí FP/FN, năng lực liên hệ tối đa hoặc yêu cầu recall tối thiểu, hãy tối ưu theo các điều kiện đó. Nếu dùng xác suất để tính expected cost, cần đánh giá calibration trên phân phối mục tiêu.

Không chọn threshold trên test. Nếu validation nhỏ và threshold nhạy, có thể tạo out-of-fold predictions trên training data hoặc giữ một tập threshold riêng để giảm overfitting.

## 13. Đánh giá cuối trên test

Sau khi đã khóa:

- Danh sách feature.
- Quy tắc preprocessing.
- Họ mô hình và siêu tham số.
- Threshold hoặc quy tắc quyết định.
- Metric chính và guardrail.

mới đánh giá một lần trên test.

```python
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    classification_report,
    confusion_matrix,
)

test_probability = best_model.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= selected_threshold).astype(int)

print("Test AP:", average_precision_score(y_test, test_probability))
print("Test ROC AUC:", roc_auc_score(y_test, test_probability))
print("Confusion matrix:")
print(confusion_matrix(y_test, test_prediction))
print(classification_report(y_test, test_prediction, zero_division=0))
```

Nếu test kết quả thấp hơn validation, đó không tự động là lỗi. Đây là thông tin về khả năng khái quát hóa. Không quay lại điều chỉnh threshold hoặc siêu tham số theo test rồi tiếp tục báo cáo test đó như kết quả độc lập.

## 14. Phân tích lỗi và hiệu năng theo nhóm

Metric tổng thể có thể che giấu nhóm hoạt động kém. Với bài toán churn, có thể xem theo loại hợp đồng, kênh hoặc nhóm thời gian nếu các trường đó hợp lệ và có đủ mẫu.

```python
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

group_report = X_test[["contract_type"]].copy()
group_report["y_true"] = y_test.to_numpy()
group_report["y_pred"] = test_prediction

rows = []
for group_name, part in group_report.groupby("contract_type", dropna=False):
    rows.append({
        "contract_type": group_name,
        "n": len(part),
        "positive_count": int(part["y_true"].sum()),
        "precision": precision_score(part["y_true"], part["y_pred"], zero_division=0),
        "recall": recall_score(part["y_true"], part["y_pred"], zero_division=0),
        "f1": f1_score(part["y_true"], part["y_pred"], zero_division=0),
    })

print(pd.DataFrame(rows).to_string(index=False))
```

Khi phân tích nhóm:

- Báo cáo số mẫu và số positive cùng metric.
- Tránh kết luận chắc chắn từ nhóm rất nhỏ.
- Kiểm tra độ bất định hoặc lặp lại trên giai đoạn khác.
- Không cộng số lỗi giữa các lát cắt chồng lấp.
- Điều tra nguyên nhân dữ liệu, nhãn, feature availability và threshold.

## 15. Calibration và xác suất

`predict_proba` là đầu ra xác suất của estimator, nhưng không bảo đảm xác suất đã calibrated. Nếu nhân viên dùng xác suất để ước lượng số khách hàng có thể rời bỏ hoặc phân bổ ngân sách, cần đánh giá Brier score, log loss và reliability diagram.

Calibration phải được fit bằng dữ liệu không dùng để fit mô hình cơ sở, thường là validation holdout hoặc dự đoán out-of-fold. Không fit calibrator trên dự đoán train in-sample rồi xem đó là đánh giá độc lập.

Nếu dùng class weighting hoặc resampling, ghi rõ prevalence train, prevalence sau sampling và prevalence mục tiêu. Xác suất có thể lệch do phân phối huấn luyện đã thay đổi. Chỉ áp dụng prior correction khi giả định label shift có cơ sở; với thay đổi phân phối đặc trưng, cần đánh giá và calibration trên dữ liệu đại diện.

## 16. Các nguồn leakage cần rà soát trước khi phát hành

| Nguồn leakage | Dấu hiệu | Cách phòng tránh |
| --- | --- | --- |
| Target leakage | Feature chứa trạng thái sau outcome | Loại feature không có tại prediction time |
| Temporal leakage | Feature lấy dữ liệu sau snapshot | Dùng as-of join và kiểm tra available time |
| Aggregation leakage | Tổng hợp toàn bộ lịch sử | Cắt cửa sổ tại prediction time |
| Preprocessing leakage | Fit scaler/imputer/encoder trên toàn dữ liệu | Đặt trong Pipeline/CV |
| Feature selection leakage | Chọn feature bằng toàn bộ nhãn | Fit selector trong từng training fold |
| Tuning leakage | Chọn cấu hình theo test | Dùng inner CV/validation, giữ test cuối |
| Duplicate leakage | Bản ghi trùng ở train và test | Xác định khóa và deduplicate theo ngữ nghĩa |
| Entity leakage | Cùng khách hàng ở nhiều split | Group split nếu mục tiêu là entity mới |
| Label maturity leakage | Nhãn chưa đủ thời gian quan sát | Dùng cutoff/embargo và chỉ lấy nhãn đã trưởng thành |

Một checklist leakage nên được chạy lại khi thêm nguồn dữ liệu, tạo feature mới hoặc thay đổi cách chia dữ liệu.

## 17. Lưu pipeline và bảo đảm tái lập

Sau khi lựa chọn mô hình, lưu toàn bộ pipeline đã fit, không chỉ estimator cuối. Pipeline cần chứa preprocessing và model để inference dùng đúng mapping, median, mean/std, category vocabulary và hệ số đã học.

Ví dụ:

```python
import joblib
import json
from pathlib import Path

artifact_dir = Path("artifacts/churn_v1")
artifact_dir.mkdir(parents=True, exist_ok=True)

joblib.dump(best_model, artifact_dir / "pipeline.joblib")

metadata = {
    "model_name": "customer_churn_classifier",
    "model_version": "1.0.0",
    "target": "churned_30d",
    "positive_label": 1,
    "threshold": selected_threshold,
    "primary_metric": "average_precision",
    "random_state": 42,
    "feature_columns": numeric_features + categorical_features,
    "notes": "Thay bằng dataset ID, code commit và schema version thực tế.",
}

with open(artifact_dir / "metadata.json", "w", encoding="utf-8") as file:
    json.dump(metadata, file, ensure_ascii=False, indent=2)
```

Trong môi trường thật, metadata cần thêm:

- Dataset/version và thời gian snapshot.
- Git commit hoặc mã nguồn pipeline.
- Phiên bản Python và thư viện.
- Split strategy, fold IDs và seed.
- Siêu tham số, metric và kết quả validation/test.
- Schema version và feature definitions.
- Người chịu trách nhiệm và ngày phê duyệt.

Không tải artifact pickle/joblib từ nguồn không tin cậy vì quá trình deserialize có thể thực thi mã. Cần quản lý quyền truy cập, checksum và registry phù hợp.

## 18. Kiểm thử inference sau khi lưu

Sau khi tải pipeline, kiểm tra dự đoán trên một số hàng hợp lệ và bảo đảm:

- Cùng schema và thứ tự cột.
- Output có đúng số hàng.
- Xác suất hữu hạn và nằm trong `[0, 1]`.
- Category mới tuân theo unknown policy.
- Missing được xử lý như lúc validation.
- Pipeline không phụ thuộc vào file hoặc trạng thái ngoài artifact.

Ví dụ:

```python
loaded_model = joblib.load(artifact_dir / "pipeline.joblib")
sample_probability = loaded_model.predict_proba(X_test.head(5))[:, 1]

assert len(sample_probability) == min(5, len(X_test))
assert (sample_probability >= 0).all()
assert (sample_probability <= 1).all()
assert __import__("numpy").isfinite(sample_probability).all()
```

Test inference cần chạy trong môi trường tương thích với môi trường tạo artifact. Nếu phiên bản thư viện thay đổi, cần kiểm tra tương thích và kết quả hồi quy.

## 19. Monitoring sau triển khai

Một pipeline đạt test không có nghĩa sẽ giữ chất lượng mãi mãi. Nguồn dữ liệu, hành vi khách hàng và quy trình nghiệp vụ có thể thay đổi.

Theo dõi:

- Tỷ lệ request lỗi schema, thiếu feature hoặc category mới.
- Missing rate và phân phối feature.
- Data drift và thay đổi prevalence.
- Tỷ lệ prediction dương và phân phối score.
- Metric thực tế khi nhãn đã trưởng thành.
- Calibration drift.
- Metric theo nhóm và số lượng mẫu mỗi nhóm.
- Latency, throughput, lỗi endpoint và chi phí.
- Tỷ lệ nhân viên ghi đè hoặc bỏ qua gợi ý.

Không dùng tỷ lệ dự đoán dương làm bằng chứng duy nhất về prevalence thực. Cần nhãn đã xác nhận hoặc mẫu audit đại diện. Nếu phát hiện drift, điều tra nguồn trước khi tự động retrain.

## 20. Quy trình dự án từ đầu đến cuối

```mermaid
flowchart TD
    A[Định nghĩa bài toán và prediction time] --> B[Data contract và leakage review]
    B --> C[Kiểm tra dữ liệu và nhãn]
    C --> D[Chọn split phù hợp]
    D --> E[Pipeline preprocessing]
    E --> F[Baseline và cross-validation]
    F --> G[Tuning trong training data]
    G --> H[Đánh giá validation và chọn threshold]
    H --> I[Khóa pipeline và quyết định]
    I --> J[Đánh giá test một lần]
    J --> K[Lưu artifact và metadata]
    K --> L[Kiểm thử inference và monitoring]
```

Các bước có thể lặp lại khi phát hiện lỗi dữ liệu hoặc giả thuyết chưa đúng. Tuy nhiên, nếu đã xem kết quả test và dùng nó để thay đổi pipeline, test đó không còn là tập đánh giá độc lập; cần một tập test mới hoặc thiết kế đánh giá khác.

## 21. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chia dữ liệu sau khi fit preprocessing | Leakage từ validation/test | Split trước, fit preprocessing trong pipeline |
| Dùng feature được tạo sau prediction time | Metric offline cao giả tạo | Kiểm tra feature availability và point-in-time correctness |
| Random split khi có nhiều snapshot một khách hàng | Cùng entity xuất hiện ở nhiều tập | Dùng group/time split theo mục tiêu |
| Chọn metric chỉ theo accuracy | Bỏ sót lớp hiếm hoặc chi phí lỗi | Chọn metric theo prevalence và quyết định |
| Chọn threshold trên test | Test bị dùng cho lựa chọn | Chọn trên validation hoặc OOF predictions |
| Tuning quá nhiều trên validation nhỏ | Overfit validation | Giới hạn search, dùng nested CV hoặc validation mới |
| Dùng `handle_unknown="ignore"` như bằng chứng category mới an toàn | Mô hình có thể chưa học category đó | Theo dõi unknown và có fallback policy |
| Fit calibrator trên dự đoán train in-sample | Calibration lạc quan | Dùng holdout hoặc OOF predictions |
| Resample trước khi chia fold | Leakage và thay đổi prevalence đánh giá | Đặt sampler trong imblearn Pipeline |
| Chỉ lưu estimator, bỏ preprocessing | Inference khác train | Lưu toàn bộ pipeline đã fit |
| Không lưu split/seed/dataset version | Không tái lập được kết quả | Ghi metadata và artifact lineage |
| Retrain tự động khi thấy drift mà không điều tra | Học từ dữ liệu lỗi hoặc nhãn chưa trưởng thành | Xác minh nguyên nhân và phê duyệt dữ liệu trước retrain |

## 22. Bài tập tự luyện

### Bài 1 — Xác định leakage

Một nhóm dự đoán churn trong 30 ngày tới. Họ sử dụng các feature `monthly_fee`, `support_tickets_90d`, `cancellation_date` và `retention_offer_accepted`.

1. Feature nào có nguy cơ leakage cao?
2. Vì sao tương quan mạnh với target không đủ để quyết định giữ feature?
3. Nêu điều kiện thời gian cần thỏa với `support_tickets_90d`.
4. Đề xuất một quy trình kiểm tra feature trước khi fit.

### Bài 2 — Chọn split

Dataset có 12 tháng snapshot cho mỗi khách hàng. Mục tiêu là dự đoán churn tháng tiếp theo cho khách hàng hiện hữu trong tháng sau.

1. Vì sao random split theo hàng có thể không phù hợp?
2. Nên cân nhắc time split như thế nào?
3. Khi nào group split theo customer ID là cần thiết?
4. Vì sao phải xét độ trưởng thành của nhãn 30 ngày?

### Bài 3 — Đặt preprocessing đúng chỗ

Một notebook tính median, standard deviation và danh sách category trên toàn bộ dữ liệu trước khi chạy 5-fold cross-validation.

1. Những bước nào gây leakage?
2. Nên đặt các bước đó ở đâu?
3. Vì sao `Pipeline` kết hợp `ColumnTransformer` phù hợp?
4. Nếu dùng feature selection, cần đặt selector ở đâu?

### Bài 4 — Chọn metric và threshold

Lớp churn chiếm 4%. Mô hình có accuracy 96%, nhưng recall lớp dương bằng 0 ở threshold 0,5.

1. Vì sao accuracy không phản ánh được chất lượng hữu ích?
2. Nêu hai metric xếp hạng hoặc phân loại phù hợp hơn.
3. Threshold nên được chọn trên tập nào?
4. Nếu dùng xác suất để tính chi phí, cần kiểm tra thêm điều gì?

### Bài 5 — Đọc kết quả thí nghiệm

Hai mô hình được đánh giá trên cùng validation:

| Mô hình | Average Precision | Recall tại threshold đã chọn | Latency |
| --- | ---: | ---: | ---: |
| Logistic Regression | 0,41 | 0,72 | 4 ms |
| Random Forest | 0,44 | 0,68 | 18 ms |

1. Mô hình nào có Average Precision cao hơn?
2. Mô hình nào có recall cao hơn tại threshold đã chọn?
3. Có thể kết luận Random Forest tốt hơn toàn diện không?
4. Nêu ít nhất ba thông tin bổ sung trước khi lựa chọn triển khai.

### Đáp án tự đối chiếu

**Bài 1:** `cancellation_date` và `retention_offer_accepted` có nguy cơ leakage vì thường chỉ xuất hiện sau khi khách hàng rời bỏ hoặc sau can thiệp giữ chân. Tương quan mạnh không chứng minh feature có sẵn tại prediction time. `support_tickets_90d` phải chỉ tổng hợp ticket đã xảy ra và khả dụng trong cửa sổ 90 ngày trước hoặc tại prediction time. Cần lập feature inventory, kiểm tra nguồn, timestamp, lineage, target window và tạo thử dữ liệu as-of.

**Bài 2:** Random split có thể đưa snapshot cùng khách hàng vào cả train và validation/test, đồng thời trộn quá khứ và tương lai. Nên train trên các tháng cũ, validation trên giai đoạn kế tiếp và test trên giai đoạn mới nhất; thêm gap phù hợp nếu cửa sổ target/nhãn chồng lấp. Group split cần thiết khi mục tiêu là tổng quát hóa sang khách hàng chưa từng thấy hoặc khi không muốn entity trùng giữa các tập. Nhãn 30 ngày phải đủ thời gian quan sát và xác nhận trước khi dùng ở cutoff.

**Bài 3:** Median, standard deviation và vocabulary category được fit trên toàn bộ dữ liệu đã nhìn thấy validation. Đặt imputer, scaler và encoder trong `ColumnTransformer`, rồi đặt transformer trong `Pipeline` cùng estimator trước CV. Mỗi fold sẽ fit chúng trên training fold và chỉ transform validation fold. Feature selector cũng phải nằm trong pipeline sau preprocessing và được fit trong mỗi training fold.

**Bài 4:** Accuracy 96% có thể chỉ phản ánh dự đoán tất cả mẫu là âm vì prevalence dương chỉ 4%. Có thể dùng Average Precision/PR AUC, recall, precision, F1 hoặc balanced accuracy tùy mục tiêu. Threshold chọn trên validation hoặc OOF predictions, không chọn trên test. Nếu dùng xác suất để tính chi phí, cần đánh giá calibration trên phân phối mục tiêu và xác định đúng chi phí FP/FN.

**Bài 5:** Random Forest có AP cao hơn (0,44 so với 0,41); Logistic Regression có recall cao hơn (0,72 so với 0,68) và latency thấp hơn. Không thể kết luận Random Forest tốt hơn toàn diện vì trade-off khác nhau. Cần thêm độ bất định/paired CV, precision và tải can thiệp, calibration, metric theo nhóm, chi phí hạ tầng và latency ở tải production, stability và yêu cầu giải thích.

## 23. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Data leakage | Thông tin không hợp lệ lọt vào huấn luyện hoặc đánh giá |
| Target leakage | Feature chứa thông tin trực tiếp/gián tiếp về target |
| Temporal leakage | Dùng thông tin sau prediction time |
| Preprocessing leakage | Fit bước biến đổi trên validation/test |
| Entity leakage | Cùng entity xuất hiện ở các split trái với mục tiêu đánh giá |
| Data contract | Quy định kiểu, đơn vị, miền và ý nghĩa của feature |
| Point-in-time correctness | Feature chỉ dùng thông tin có thể biết tại thời điểm dự đoán |
| ColumnTransformer | Áp dụng preprocessing khác nhau cho các nhóm cột |
| Pipeline | Đóng gói preprocessing và estimator để fit đúng trong CV |
| Stratified split | Giữ tỷ lệ lớp gần tương đương giữa các tập |
| Group split | Giữ các hàng cùng nhóm ở cùng một phía của split |
| Time split | Đánh giá theo thứ tự thời gian để mô phỏng tương lai |
| Average Precision | Tóm tắt precision-recall theo ngưỡng, hữu ích với lớp hiếm |
| Threshold | Ngưỡng chuyển score/xác suất thành quyết định |
| Calibration | Mức phù hợp giữa xác suất dự đoán và tần suất thực tế |
| Artifact lineage | Khả năng truy vết dữ liệu, mã, pipeline và model version |

**Kết luận:** Một pipeline phân loại dữ liệu bảng đáng tin cậy bắt đầu từ định nghĩa target và prediction time, kiểm tra feature availability, chọn split phản ánh môi trường triển khai và đặt mọi bước học tham số trong pipeline. Cross-validation được dùng để lựa chọn mô hình; validation hỗ trợ chọn cấu hình và threshold; test chỉ dùng cho đánh giá cuối sau khi quyết định đã khóa. Cần báo cáo metric phù hợp với prevalence và chi phí, phân tích theo nhóm, lưu toàn bộ pipeline cùng metadata và giám sát dữ liệu sau triển khai. Kiểm soát leakage không phải một bước kiểm tra cuối mà là nguyên tắc xuyên suốt từ tạo dữ liệu đến inference.
