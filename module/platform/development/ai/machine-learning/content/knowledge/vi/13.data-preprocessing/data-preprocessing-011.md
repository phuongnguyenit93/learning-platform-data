# Đóng gói tiền xử lý thành pipeline áp dụng nhất quán khi suy luận

Một mô hình học máy có thể được huấn luyện tốt nhưng dự đoán sai khi đưa vào sử dụng vì dữ liệu đầu vào đi qua **một quy trình tiền xử lý khác**. Ví dụ, khi huấn luyện, giá trị thiếu được thay bằng trung vị của tập train và biến phân loại được mã hóa theo một bộ danh mục cố định; khi suy luận, một dịch vụ khác lại tính trung vị trên từng yêu cầu hoặc tự mã hóa danh mục theo thứ tự riêng. Mô hình khi đó nhận những con số không còn cùng ý nghĩa như lúc học.

Giải pháp là đóng gói các bước biến đổi dữ liệu và mô hình thành **một pipeline có thể tái sử dụng**. Pipeline học các tham số tiền xử lý từ dữ liệu huấn luyện, áp dụng đúng những tham số đó cho validation, test và dữ liệu mới, đồng thời giữ nguyên thứ tự các bước. Trong mô-đun **AI_MACHINE_LEARNING**, đây là phần quan trọng của chuẩn bị dữ liệu và xây dựng đặc trưng trước khi huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa.

Bài học sử dụng Python, pandas và scikit-learn để xây dựng một pipeline dự đoán đơn hàng giao trễ. Các bản ghi được tạo giả lập để minh họa; chúng không phải dữ liệu vận hành thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu thô, phép biến đổi đã học và dữ liệu sau tiền xử lý.
2. Giải thích đúng vai trò của `fit`, `transform` và `fit_transform`.
3. Kết hợp xử lý thiếu, chuẩn hóa số và mã hóa biến phân loại bằng `ColumnTransformer` và `Pipeline`.
4. Ngăn rò rỉ dữ liệu bằng cách chỉ học tham số tiền xử lý từ tập train và đặt pipeline bên trong quy trình cross-validation.
5. Lưu, tải và dùng cùng một artifact cho dự đoán khi triển khai.
6. Kiểm tra schema, cột thiếu, kiểu dữ liệu, danh mục chưa từng gặp và tính nhất quán giữa train với inference.
7. Theo dõi drift và đánh giá lại pipeline khi dữ liệu thực tế thay đổi.

## 1. Tiền xử lý là một phần của mô hình

### 1.1. Dữ liệu thô và dữ liệu mô hình nhận

Giả sử hệ thống cần dự đoán đơn hàng có giao trễ hay không tại thời điểm đơn được chấp nhận. Dữ liệu thô có thể chứa:

| Cột | Kiểu | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| `distance_km` | Số thực | 12,5 | Quãng đường dự kiến |
| `basket_value` | Số thực | 450000 | Giá trị đơn hàng |
| `region` | Phân loại | `north` | Khu vực |
| `service_type` | Phân loại | `standard` | Loại dịch vụ |
| `late` | Nhãn 0/1 | 1 | Đơn có giao trễ hay không |

Mô hình Logistic Regression không thể trực tiếp dùng chuỗi `north` hoặc `standard` như một biến số có ý nghĩa. Một số giá trị số cũng có thể bị thiếu. Vì vậy, dữ liệu cần qua các phép biến đổi:

- Điền giá trị thiếu cho biến số và biến phân loại.
- Chuẩn hóa biến số nếu mô hình nhạy với thang đo.
- Mã hóa biến phân loại thành các cột số.
- Đưa ma trận kết quả vào mô hình.

Pipeline là cách định nghĩa các bước đó thành **một quy trình thống nhất**, thay vì triển khai rời rạc ở nhiều nơi.

### 1.2. Vì sao phải giữ nguyên phép biến đổi đã học?

Giả sử tập train có trung vị `distance_km` là 8 km. Khi huấn luyện, mọi giá trị thiếu được thay bằng 8. Nếu tại inference, dịch vụ tính trung vị của riêng yêu cầu mới hoặc của một batch khác, cùng một đơn hàng có thể được biến đổi thành những giá trị khác nhau tùy các đơn đi kèm.

Tương tự, nếu bộ mã hóa lúc train tạo `region_north`, `region_south`, `region_central` theo một thứ tự nhưng dịch vụ inference tự tạo vector theo thứ tự khác, mô hình có thể hiểu nhầm ý nghĩa của từng cột.

Một pipeline được fit một lần sẽ giữ lại:

- Trung vị hoặc giá trị điền thiếu đã học.
- Trung bình và độ lệch chuẩn dùng để chuẩn hóa.
- Danh mục đã thấy và ánh xạ mã hóa.
- Thứ tự các bước biến đổi.
- Mô hình đã huấn luyện sau cùng.

Khi nhận dữ liệu mới, pipeline chỉ **transform rồi predict** theo các quy tắc đã lưu.

### 1.3. Kiến trúc tổng quát

~~~mermaid
flowchart TD
    A["Dữ liệu thô + schema"] --> B["Kiểm tra đầu vào"]
    B --> C["Pipeline tiền xử lý"]
    C --> D["Impute giá trị thiếu"]
    D --> E["Scale số / Encode phân loại"]
    E --> F["Mô hình đã huấn luyện"]
    F --> G["Dự đoán / xác suất"]
    H["Artifact đã lưu"] --> C
    H --> F
~~~

Ở đây artifact chứa pipeline đã fit, bao gồm cả bộ tiền xử lý và mô hình. Tùy kiến trúc triển khai, schema và metadata phiên bản cũng nên được lưu kèm để xác định dữ liệu nào có thể đưa vào.

## 2. Hiểu đúng fit, transform và fit_transform

Ba thao tác có ý nghĩa khác nhau:

| Phương thức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `fit(X)` | Học trạng thái/tham số từ dữ liệu X | Tính trung vị, trung bình, độ lệch chuẩn, danh mục |
| `transform(X)` | Áp dụng trạng thái đã học lên dữ liệu X | Điền thiếu theo trung vị train, scale theo thống kê train |
| `fit_transform(X)` | Học từ X rồi biến đổi chính X | Thường dùng cho tập train trong một bước tiền xử lý |

Với `StandardScaler`, `fit` học trung bình \(\mu_j\) và độ lệch chuẩn \(\sigma_j\) của cột \(j\); `transform` áp dụng:

\[
z_{ij}=\frac{x_{ij}-\mu_j}{\sigma_j}.
\]

Với `SimpleImputer(strategy="median")`, `fit` học trung vị từ train; `transform` dùng trung vị đó để thay giá trị thiếu trong bất kỳ tập nào.

**Quy tắc thực hành:**

- Train: pipeline được `fit` bằng dữ liệu train; các bước bên trong học tham số từ train.
- Validation/test: chỉ gọi `predict`, `predict_proba` hoặc `transform` bằng pipeline đã fit; không gọi `fit` lại.
- Inference: dùng chính artifact đã lưu; không học lại trung vị, scaler hoặc danh mục từ request.

`fit_transform` không phải phép thay thế cho mọi lần transform. Nếu gọi `fit_transform` trên test, ta đã học thống kê từ test và làm sai quy trình đánh giá.

## 3. Ghép các phép biến đổi bằng scikit-learn

### 3.1. Pipeline: xâu chuỗi các bước

`Pipeline` kết nối nhiều bước theo thứ tự. Mỗi bước trung gian cần hỗ trợ `fit` và `transform`; bước cuối thường là mô hình có `fit` và phương thức dự đoán.

Ví dụ cấu trúc:

~~~python
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

numeric_model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])
~~~

Pipeline trên xử lý một nhóm biến số. Khi gọi `fit`, imputer học trung vị trước; dữ liệu sau impute được đưa vào scaler để học thống kê chuẩn hóa. Khi gọi `transform`, cả hai bước dùng các tham số đã học.

### 3.2. ColumnTransformer: áp dụng phép biến đổi theo cột

Trong cùng một bảng, cột số và cột phân loại cần cách xử lý khác nhau. `ColumnTransformer` cho phép khai báo nhóm cột:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder

numeric_features = ["distance_km", "basket_value"]
categorical_features = ["region", "service_type"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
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
    remainder="drop",
)
~~~

- Biến số được điền thiếu bằng trung vị rồi chuẩn hóa.
- Biến phân loại được điền bằng giá trị phổ biến nhất rồi One-Hot Encoding.
- `handle_unknown="ignore"` cho phép xử lý danh mục chưa thấy khi fit mà không làm pipeline dừng với lỗi.
- `remainder="drop"` chỉ giữ các cột đã khai báo; nếu cần chuyển tiếp cột khác, phải quyết định rõ thay vì vô tình đưa thêm dữ liệu.

`OneHotEncoder` không tạo thứ tự lớn/nhỏ giả cho nhãn phân loại. Chẳng hạn, `north`, `south`, `central` không bị mã hóa thành 0, 1, 2 để mô hình hiểu nhầm rằng `central` lớn hơn `north`.

### 3.3. Đóng gói tiền xử lý và mô hình thành một pipeline

~~~python
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression

model_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("model", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    )),
])
~~~

Khi gọi `model_pipeline.fit(X_train, y_train)`, scikit-learn:

1. Fit bộ tiền xử lý trên `X_train`.
2. Biến đổi `X_train` bằng bộ tiền xử lý vừa học.
3. Fit Logistic Regression trên dữ liệu đã biến đổi và `y_train`.

Khi gọi `model_pipeline.predict(X_new)`, pipeline tự động transform `X_new` rồi chuyển kết quả cho mô hình. Người gọi không cần tự nhớ từng phép biến đổi.

## 4. Ví dụ hoàn chỉnh: xây dựng pipeline dự đoán đơn giao trễ

### 4.1. Tạo dữ liệu minh họa

Để ví dụ chạy độc lập, ta tạo dữ liệu tổng hợp với bốn đặc trưng và một nhãn. Trong dự án thật, thay phần tạo dữ liệu bằng bước đọc dữ liệu đã được kiểm tra schema và chất lượng.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n_rows = 400

distance = rng.gamma(shape=2.0, scale=4.0, size=n_rows)
basket_value = rng.normal(
    loc=450_000,
    scale=160_000,
    size=n_rows,
).clip(20_000, None)
region = rng.choice(
    ["north", "south", "central"],
    size=n_rows,
    p=[0.55, 0.30, 0.15],
)
service_type = rng.choice(
    ["standard", "express"],
    size=n_rows,
    p=[0.70, 0.30],
)

# Cơ chế sinh nhãn giả định, chỉ để tạo dữ liệu thực hành.
logit = (
    -2.1
    + 0.10 * distance
    + 0.75 * (region == "central")
    + 0.35 * (service_type == "standard")
    - 0.000001 * basket_value
)
late_probability = 1 / (1 + np.exp(-logit))
late = rng.binomial(1, late_probability)

df = pd.DataFrame({
    "distance_km": distance,
    "basket_value": basket_value,
    "region": region,
    "service_type": service_type,
    "late": late,
})

# Cố ý tạo một ít giá trị thiếu để minh họa imputation.
missing_numeric = rng.choice(n_rows, size=20, replace=False)
missing_region = rng.choice(n_rows, size=12, replace=False)
df.loc[missing_numeric, "distance_km"] = np.nan
df.loc[missing_region, "region"] = np.nan

print(df.head())
print(df["late"].value_counts(dropna=False))
~~~

Nhãn được sinh ngẫu nhiên theo một xác suất giả định nên số lượng lớp cụ thể phụ thuộc vào seed và cơ chế sinh. Mục đích là có dữ liệu đủ để minh họa pipeline; không dùng các kết quả mô hình trên dữ liệu này để kết luận về hiệu năng vận hành.

### 4.2. Tách đặc trưng và nhãn trước khi fit

~~~python
from sklearn.model_selection import train_test_split

target = "late"
numeric_features = ["distance_km", "basket_value"]
categorical_features = ["region", "service_type"]
feature_columns = numeric_features + categorical_features

X = df.loc[:, feature_columns].copy()
y = df[target].astype(int)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y,
)

print("Train:", X_train.shape, "Test:", X_test.shape)
print("Tỷ lệ lớp train:")
print(y_train.value_counts(normalize=True))
print("Tỷ lệ lớp test:")
print(y_test.value_counts(normalize=True))
~~~

Việc chia dữ liệu diễn ra **trước khi fit bất kỳ phép biến đổi học tham số nào**. Nếu dữ liệu thật có nhiều đơn của cùng khách hàng hoặc được ghi theo thời gian, `train_test_split` ngẫu nhiên có thể không phù hợp; cần dùng Group split hoặc Temporal split theo mục tiêu triển khai.

### 4.3. Khai báo và fit pipeline

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    [
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ],
    remainder="drop",
)

model_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    )),
])

model_pipeline.fit(X_train, y_train)
~~~

Toàn bộ tham số tiền xử lý được học **chỉ từ `X_train`**. Không gọi `preprocessor.fit(df)` trước khi chia; làm vậy sẽ để thông tin phân phối của test ảnh hưởng đến bước chuẩn hóa, điền thiếu và danh mục mã hóa.

### 4.4. Dự đoán và đánh giá trên test

~~~python
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)

y_pred = model_pipeline.predict(X_test)
y_score = model_pipeline.predict_proba(X_test)[:, 1]

print(confusion_matrix(y_test, y_pred, labels=[0, 1]))
print(classification_report(
    y_test,
    y_pred,
    labels=[0, 1],
    target_names=["Đúng giờ", "Giao trễ"],
    zero_division=0,
))
print("Balanced accuracy:", balanced_accuracy_score(y_test, y_pred))
print("Average precision:", average_precision_score(y_test, y_score))

if y_test.nunique() == 2:
    print("ROC-AUC:", roc_auc_score(y_test, y_score))
~~~

Các chỉ số chỉ mô tả **một lần chia** trên dữ liệu tổng hợp. Trong dự án thật, cần có baseline, đánh giá theo nhóm và nhiều lần chia/cross-validation phù hợp. `class_weight="balanced"` là một lựa chọn minh họa; không tự động chứng minh đây là mô hình tốt nhất.

## 5. Ngăn data leakage bằng pipeline

### 5.1. Rò rỉ từ bước tiền xử lý

Một quy trình sai thường gặp:

~~~python
# KHÔNG NÊN: fit scaler và imputer trên toàn bộ dữ liệu trước khi chia.
X_scaled = preprocessor.fit_transform(X)
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)
~~~

Lúc này, trung vị, trung bình, độ lệch chuẩn và danh mục đã được học từ cả test. Dù nhãn test không được dùng, quy trình vẫn làm lộ thông tin về phân phối của tập đánh giá vào giai đoạn huấn luyện.

Quy trình đúng là chia dữ liệu thô trước rồi fit pipeline trên train:

~~~python
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
model_pipeline.fit(X_train, y_train)
test_score = model_pipeline.predict_proba(X_test)[:, 1]
~~~

### 5.2. Cross-validation cũng phải đặt pipeline bên trong

Khi cross-validation, mỗi fold có một tập train riêng. Các bước impute, scale và encode phải **fit lại chỉ trên phần train của fold đó**:

~~~python
from sklearn.model_selection import StratifiedKFold, cross_val_score

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

cv_scores = cross_val_score(
    model_pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring="average_precision",
)
print("AP từng fold:", cv_scores)
print("AP trung bình:", cv_scores.mean())
~~~

Nếu tiền xử lý được fit trước cross-validation, các fold validation đã ảnh hưởng đến thống kê tiền xử lý. Đưa **toàn bộ pipeline** vào `cross_val_score` giúp từng fold tự fit đúng phạm vi.

### 5.3. Các dạng leakage khác

Pipeline không tự ngăn mọi rò rỉ. Cần xem:

- **Target leakage:** đặc trưng có thông tin chỉ xuất hiện sau khi biết kết quả, ví dụ `actual_delivery_time` dùng để dự đoán giao trễ tại thời điểm nhận đơn.
- **Temporal leakage:** dùng bản ghi tương lai hoặc thống kê được tính từ toàn bộ giai đoạn khi dự đoán ở quá khứ.
- **Entity leakage:** cùng khách hàng, thiết bị, chuyến giao hoặc nhóm phụ thuộc xuất hiện ở cả train và test khi mục tiêu là thực thể mới.
- **Label leakage qua tổng hợp:** một đặc trưng nhóm được tính bằng nhãn của các mẫu thuộc validation/test.
- **Resampling leakage:** SMOTE hoặc oversampling trước khi chia train/test, khiến mẫu gốc và mẫu tổng hợp liên quan rơi vào hai tập.

Pipeline giúp đóng gói phép biến đổi, nhưng **không thay thế thiết kế dữ liệu và cách chia tập phù hợp**.

## 6. Dùng cùng pipeline khi suy luận

### 6.1. Lưu artifact đã fit

Sau khi chọn mô hình bằng train/validation và hoàn tất đánh giá, có thể lưu pipeline:

~~~python
import joblib

artifact_path = "late_delivery_pipeline.joblib"
joblib.dump(model_pipeline, artifact_path)
~~~

Artifact chứa cả `preprocess` và `classifier`, bao gồm các tham số đã học. Khi triển khai, tải **đúng artifact của phiên bản mô hình**:

~~~python
loaded_pipeline = joblib.load("late_delivery_pipeline.joblib")
~~~

Chỉ tải file artifact từ nguồn đáng tin cậy: `joblib` dựa trên cơ chế serialization của Python và việc nạp một file không đáng tin có thể thực thi mã ngoài ý muốn. Môi trường chạy nên giữ phiên bản Python và các thư viện tương thích với môi trường đã tạo artifact.

### 6.2. Xây dựng dữ liệu mới theo schema đã công bố

Ví dụ một request mới:

~~~python
new_orders = pd.DataFrame([
    {
        "distance_km": 9.5,
        "basket_value": 380_000,
        "region": "north",
        "service_type": "express",
    },
    {
        "distance_km": np.nan,
        "basket_value": 620_000,
        "region": "island",
        "service_type": "same_day",
    },
])
~~~

Hàng thứ hai có giá trị số bị thiếu và hai danh mục chưa từng xuất hiện trong ví dụ train. Pipeline có thể xử lý giá trị thiếu bằng imputer; `OneHotEncoder(handle_unknown="ignore")` không phát sinh lỗi khi gặp danh mục mới.

### 6.3. Kiểm tra schema trước khi gọi predict

~~~python
def validate_raw_features(raw, numeric_columns, categorical_columns):
    required = numeric_columns + categorical_columns
    missing = set(required) - set(raw.columns)
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc: {sorted(missing)}")

    result = raw.loc[:, required].copy()
    for column in numeric_columns:
        # NaN được giữ để imputer xử lý; chuỗi không chuyển được thành số sẽ báo lỗi.
        result[column] = pd.to_numeric(result[column], errors="raise")
    return result


X_new = validate_raw_features(
    new_orders,
    numeric_features,
    categorical_features,
)
late_probability = loaded_pipeline.predict_proba(X_new)[:, 1]
prediction = loaded_pipeline.predict(X_new)

result = new_orders.copy()
result["late_probability"] = late_probability
result["late_prediction"] = prediction
print(result)
~~~

Chọn cột theo tên giúp bảo đảm đầu vào có cùng tập và thứ tự đặc trưng như hợp đồng đã công bố. `ColumnTransformer` cũng chọn cột theo tên, nhưng bước kiểm tra rõ ràng giúp phát hiện sớm request thiếu cột. Cột thừa được loại khỏi `X_new`; nếu hệ thống cần từ chối cột thừa để phát hiện sai schema, hãy thêm kiểm tra riêng.

### 6.4. Danh mục chưa từng thấy được xử lý ra sao?

Với `handle_unknown="ignore"`, một giá trị như `island` không có trong từ vựng mà encoder học được sẽ được mã hóa thành **vector toàn số 0 cho phần one-hot của cột đó**. Điều này giúp inference tiếp tục, nhưng không có nghĩa mô hình đã học được ý nghĩa của vùng mới.

Hãy theo dõi:

- Tỷ lệ danh mục chưa từng thấy theo từng cột.
- Tần suất giá trị thiếu và kiểu dữ liệu bất thường.
- Tỷ lệ request bị từ chối vì schema sai.
- Phân bố đặc trưng so với dữ liệu train.
- Hiệu năng khi nhãn thực tế của request đã đủ trưởng thành.

Nếu nhóm `island` thực sự xuất hiện trong vận hành, cần quyết định đó là danh mục hợp lệ, lỗi nhập liệu hay một phân khúc mới cần dữ liệu và huấn luyện bổ sung.

## 7. Bảo đảm tính nhất quán giữa train và inference

### 7.1. Hợp đồng dữ liệu (data contract)

Pipeline nên đi cùng một hợp đồng mô tả:

| Trường | Nội dung cần quy định |
| --- | --- |
| Tên cột | Tên chuẩn, phân biệt chữ hoa/thường nếu hệ thống có quy ước |
| Kiểu dữ liệu | Số, chuỗi, ngày giờ, boolean |
| Đơn vị | Km, đồng, phút, phần trăm |
| Miền giá trị | Giới hạn hợp lệ hoặc quy tắc kiểm tra |
| Giá trị thiếu | Có được phép không, biểu diễn bằng gì, xử lý ra sao |
| Danh mục | Các giá trị hợp lệ, quy tắc với danh mục mới |
| Thời điểm có sẵn | Cột có tồn tại tại thời điểm dự đoán không |
| Phiên bản | Phiên bản schema, dữ liệu và pipeline tương ứng |

Không nên âm thầm đổi `distance_km` từ km sang mét ở inference. Pipeline có thể vẫn chạy nhưng kết quả scale sẽ sai vì đơn vị không còn khớp với dữ liệu huấn luyện.

### 7.2. Kiểm tra đầu vào và đầu ra

Một số kiểm tra cần có trước khi triển khai:

- Tập cột bắt buộc có đủ và đúng tên.
- Kiểu số không chứa chuỗi không chuyển đổi được.
- Giá trị số nằm trong miền hợp lệ hoặc được đánh dấu để xem xét.
- Tỷ lệ thiếu không vượt ngưỡng vận hành đã quy định.
- Danh mục mới được ghi nhận và có chính sách xử lý.
- Đầu ra xác suất nằm trong [0, 1], nhãn dự đoán thuộc tập lớp đã định nghĩa.
- Cùng một input và cùng artifact phải cho kết quả lặp lại trong giới hạn sai số số học của môi trường.

Không nên tự động cắt (clip) mọi giá trị ngoài miền về biên gần nhất nếu chưa có căn cứ nghiệp vụ; việc đó có thể che giấu lỗi đơn vị hoặc dữ liệu bất thường.

### 7.3. Kiểm tra parity giữa offline và online

**Parity** nghĩa là cùng một bản ghi đầu vào được biến đổi giống nhau ở môi trường huấn luyện/đánh giá và môi trường suy luận. Một bài kiểm tra đơn giản:

~~~python
offline_prediction = model_pipeline.predict_proba(X_test.iloc[:5])[:, 1]
online_prediction = loaded_pipeline.predict_proba(
    validate_raw_features(
        X_test.iloc[:5],
        numeric_features,
        categorical_features,
    )
)[:, 1]

assert np.allclose(
    offline_prediction,
    online_prediction,
    rtol=1e-7,
    atol=1e-9,
)
~~~

Kiểm tra này xác nhận **cùng artifact và cùng dữ liệu** cho kết quả gần bằng nhau trong cùng môi trường. Nó không thay thế kiểm tra tích hợp API, dữ liệu thực, độ trễ, tải đồng thời hoặc tương thích phiên bản ở môi trường triển khai.

### 7.4. Lưu metadata cùng artifact

~~~python
metadata = {
    "model_name": "late_delivery_logistic",
    "model_version": "1.0.0",
    "target": "late",
    "feature_columns": feature_columns,
    "numeric_features": numeric_features,
    "categorical_features": categorical_features,
    "positive_label": 1,
    "training_data_period": "2025-01 to 2025-06",
    "preprocessing": {
        "numeric_imputation": "median",
        "numeric_scaling": "standard",
        "categorical_imputation": "most_frequent",
        "categorical_encoding": "one_hot_unknown_ignore",
    },
}

import json

with open("late_delivery_metadata.json", "w", encoding="utf-8") as file:
    json.dump(metadata, file, ensure_ascii=False, indent=2)
~~~

Các trường thời gian ở đây là **giá trị minh họa**; khi triển khai phải thay bằng khoảng dữ liệu thật. Metadata giúp truy vết, nhưng không thay thế artifact và không nên được dùng để tái tạo tham số tiền xử lý bằng cách tính lại từ dữ liệu mới. File JSON metadata được lưu cạnh artifact minh họa ở mục 6.1, rồi được cập nhật theo pipeline đã chọn ở mục 8.2.

## 8. Tái sử dụng pipeline trong lựa chọn mô hình

### 8.1. Tìm tham số mà không rò rỉ

Vì pipeline là một estimator của scikit-learn, có thể dùng cùng nó trong tìm kiếm siêu tham số:

~~~python
from sklearn.model_selection import GridSearchCV, StratifiedKFold

param_grid = {
    "classifier__C": [0.1, 1.0, 10.0],
}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

# Tách validation từ phần train; giữ X_test cho đánh giá cuối cùng.
X_fit, X_valid, y_fit, y_valid = train_test_split(
    X_train,
    y_train,
    test_size=0.20,
    random_state=17,
    stratify=y_train,
)

search = GridSearchCV(
    estimator=model_pipeline,
    param_grid=param_grid,
    scoring="average_precision",
    cv=cv,
    n_jobs=-1,
)
search.fit(X_fit, y_fit)

best_pipeline = search.best_estimator_
print("Tham số tốt nhất:", search.best_params_)
print("AP trung bình CV:", search.best_score_)
~~~

Tên tham số `classifier__C` dùng cú pháp `tên_bước__tên_tham_số`. Mỗi lần cross-validation, pipeline được fit riêng trong fold; imputer, scaler và encoder học từ fold train. Không fit trước `preprocessor` trên toàn bộ dữ liệu. Validation được giữ riêng để chọn ngưỡng; sau khi chọn xong, có thể fit lại pipeline tốt nhất trên toàn bộ phần train trước khi đánh giá test cuối.

Nếu dữ liệu có nhóm phụ thuộc hoặc có trật tự thời gian, thay `StratifiedKFold` bằng chiến lược chia phù hợp (group-aware hoặc time-aware). Việc stratify theo nhãn không tự giải quyết rò rỉ theo khách hàng hoặc thời gian.

### 8.2. Ngưỡng dự đoán thuộc bước lựa chọn mô hình

`predict()` của Logistic Regression thường dùng ngưỡng mặc định 0,5. Nếu nghiệp vụ có chi phí bỏ sót và cảnh báo nhầm khác nhau, chọn ngưỡng bằng **validation**:

~~~python
# Ví dụ minh họa: giả sử bỏ sót đơn trễ tốn 5 đơn vị, cảnh báo nhầm tốn 1.
# Chọn ngưỡng trên validation, không dùng X_test/y_test ở bước này.
validation_probability = best_pipeline.predict_proba(X_valid)[:, 1]
cost_false_negative = 5
cost_false_positive = 1
candidate_thresholds = np.linspace(0.05, 0.95, 19)
threshold_costs = []
for candidate in candidate_thresholds:
    candidate_prediction = (validation_probability >= candidate).astype(int)
    false_negative = ((y_valid == 1) & (candidate_prediction == 0)).sum()
    false_positive = ((y_valid == 0) & (candidate_prediction == 1)).sum()
    total_cost = (
        cost_false_negative * false_negative
        + cost_false_positive * false_positive
    )
    threshold_costs.append((total_cost, candidate))

threshold = min(threshold_costs)[1]
validation_prediction = (validation_probability >= threshold).astype(int)

# Sau khi chốt ngưỡng, fit lại trên toàn bộ phần train (train + validation).
best_pipeline.fit(X_train, y_train)
test_probability = best_pipeline.predict_proba(X_test)[:, 1]
test_prediction = (test_probability >= threshold).astype(int)
print(confusion_matrix(y_test, test_prediction, labels=[0, 1]))
print(classification_report(
    y_test,
    test_prediction,
    labels=[0, 1],
    target_names=["Đúng giờ", "Giao trễ"],
    zero_division=0,
))
print("Test average precision:", average_precision_score(y_test, test_probability))

# Lưu artifact cuối cùng sau khi đã chọn mô hình và ngưỡng.
final_artifact_path = "late_delivery_pipeline_selected.joblib"
joblib.dump(best_pipeline, final_artifact_path)
final_pipeline = joblib.load(final_artifact_path)

# Ghi nhận ngưỡng và phiên bản của pipeline đã chọn trong metadata.
metadata["model_version"] = "1.0.1"
metadata["decision_threshold"] = float(threshold)
metadata["selection_metric"] = "average_precision"
metadata["artifact_path"] = final_artifact_path
with open("late_delivery_metadata.json", "w", encoding="utf-8") as file:
    json.dump(metadata, file, ensure_ascii=False, indent=2)
~~~

Tỷ lệ chi phí 5:1 và lưới ngưỡng ở trên chỉ là **giả định minh họa**; khi triển khai phải thay bằng chi phí nghiệp vụ đã xác minh. Không được chọn ngưỡng dựa trên test cuối rồi báo cáo kết quả trên chính test đó như một đánh giá độc lập. Nếu cần hiệu chuẩn xác suất, hãy dùng quy trình calibration phù hợp trên dữ liệu validation/cross-validation.

Trong hệ thống phục vụ dự đoán, tải `final_artifact_path` (hoặc đường dẫn phiên bản đã phát hành) và dùng `final_pipeline`. Đoạn lưu artifact ở mục 6.1 minh họa việc đóng gói baseline; đoạn này lưu **pipeline đã chọn sau validation**.

### 8.3. So sánh pipeline công bằng

Khi so sánh Logistic Regression, Decision Tree, Random Forest hoặc mô hình khác, giữ:

- Cùng định nghĩa nhãn và thời điểm dự đoán.
- Cùng quy tắc chia dữ liệu và cùng các fold.
- Cùng cách xử lý dữ liệu thô, hoặc ghi rõ vì sao phép biến đổi khác nhau.
- Cùng chỉ số chính và quy tắc chọn ngưỡng.
- Cùng điều kiện fit: không mô hình nào được nhìn thấy test qua tiền xử lý.

Có thể thay bước `classifier` nhưng giữ nguyên `preprocess` để so sánh bộ phân loại. Tuy nhiên, một số mô hình cần cách tiền xử lý khác; cần xem xét giả định của mô hình thay vì ép mọi mô hình dùng cùng một scaler hoặc encoder nếu không phù hợp.

## 9. Những lỗi thường gặp khi đóng gói pipeline

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Fit imputer/scaler trên toàn bộ dữ liệu trước khi chia | Leakage từ test vào train | Chia trước, đưa transformer vào pipeline |
| Tự mã hóa danh mục riêng ở inference | Thứ tự cột/mã khác lúc train | Lưu encoder đã fit trong artifact |
| Fit lại scaler trên từng request | Cùng input có thể nhận biểu diễn khác theo batch | Chỉ transform bằng tham số train |
| Bỏ qua giá trị thiếu khi inference | Pipeline báo lỗi hoặc xử lý không nhất quán | Định nghĩa chính sách thiếu và dùng imputer trong pipeline |
| Không xử lý danh mục mới | Lỗi khi có giá trị ngoài vocabulary | Dùng chính sách unknown phù hợp và theo dõi tần suất |
| Đưa cột chỉ biết sau kết quả vào đặc trưng | Target leakage, metric ảo | Kiểm tra thời điểm có sẵn của từng cột |
| Lưu riêng model nhưng quên preprocessor | Dự đoán sai do thiếu phép biến đổi | Lưu toàn bộ pipeline đã fit |
| Dùng artifact với phiên bản thư viện không tương thích | Lỗi tải hoặc khác hành vi | Ghi version, khóa môi trường và kiểm tra trước phát hành |
| Nạp artifact từ nguồn không đáng tin | Rủi ro thực thi mã khi deserialize | Chỉ nạp artifact đã xác thực từ nguồn tin cậy |
| Chỉ kiểm tra accuracy | Bỏ sót lỗi lớp hiếm hoặc nhóm nhỏ | Đánh giá metric phù hợp, theo nhóm và cỡ mẫu |

## 10. Theo dõi pipeline sau triển khai

Pipeline không phải thứ đóng gói một lần rồi bỏ quên. Dữ liệu thực tế có thể đổi schema, tỷ lệ thiếu, danh mục hoặc phân phối.

### 10.1. Theo dõi đầu vào

- Tỷ lệ thiếu theo từng cột và từng nhóm.
- Giá trị ngoài miền, lỗi parse, cột thừa/cột thiếu.
- Tỷ lệ danh mục chưa từng thấy.
- Phân bố số và phân loại so với tập train.
- Thay đổi tỷ lệ nhóm và các nhóm giao nhau.

### 10.2. Theo dõi kết quả khi nhãn đã có

- Prevalence của nhãn theo thời gian.
- Confusion matrix, precision, recall, F1 và PR-AUC.
- Hiệu năng theo khu vực, loại dịch vụ và nhóm có ý nghĩa.
- Độ hiệu chuẩn của xác suất nếu hệ thống dùng xác suất cho quyết định.
- Chênh lệch giữa dự đoán và kết quả thực tế, kèm cỡ mẫu.

Không thể đánh giá recall của các đơn mới nếu nhãn giao hàng chưa hoàn tất. Cần tính đến độ trễ nhãn trước khi báo cáo hiệu năng theo thời gian.

### 10.3. Khi nào cần fit lại?

Fit lại pipeline khi có thay đổi được xác minh về dữ liệu, schema, phân phối hoặc yêu cầu mô hình và có quy trình đánh giá/phê duyệt phù hợp. Khi fit lại:

1. Tạo phiên bản dữ liệu và schema mới.
2. Chia train/validation/test theo mục tiêu triển khai.
3. Fit lại toàn bộ pipeline trên train.
4. Đánh giá trên validation và test độc lập.
5. Lưu artifact, metadata, phiên bản thư viện và kết quả đánh giá.
6. Kiểm tra parity trước khi đưa vào môi trường suy luận.

Không nên cập nhật trung vị, scaler hoặc vocabulary trực tiếp trong một request. Nếu muốn cập nhật online, đó là một thiết kế học/cập nhật khác, cần quản lý trạng thái, tính nhất quán và khả năng tái lập riêng.

## 11. Bài tập tự luyện

Hãy giải các câu sau trước khi xem phần tự đối chiếu.

### Bài 1 — Chọn đúng thao tác

Một `StandardScaler` được fit trên tập train. Với tập test:

a. Nên gọi `fit_transform`, `transform` hay `fit`?

b. Vì sao tính trung bình và độ lệch chuẩn lại từ test làm sai đánh giá?

c. Khi nhận một request inference mới, nên gọi phương thức nào trên toàn bộ pipeline?

### Bài 2 — Thiết kế pipeline

Một bảng có:

- `age`, `income`: biến số.
- `city`, `membership`: biến phân loại.
- `churn`: nhãn mục tiêu.

Hãy nêu cấu trúc `ColumnTransformer` và `Pipeline` phù hợp, gồm cách xử lý thiếu, chuẩn hóa số, One-Hot Encoding và bộ phân loại. Giải thích vì sao `churn` không được đưa vào danh sách đặc trưng.

### Bài 3 — Phát hiện leakage

Nhóm phát triển thực hiện:

1. Fit imputer và scaler trên toàn bộ dữ liệu.
2. Biến đổi toàn bộ dữ liệu.
3. Chia train/test.
4. Huấn luyện mô hình trên train.

Hãy chỉ ra lỗi, giải thích ảnh hưởng và viết lại thứ tự thao tác đúng.

### Bài 4 — Danh mục mới ở inference

Encoder được fit với `city = north, south, central`. Một request mới có `city = island`.

a. Nếu dùng `OneHotEncoder(handle_unknown="ignore")`, điều gì xảy ra?

b. Vì sao kết quả không đồng nghĩa mô hình đã hiểu đặc điểm của `island`?

c. Cần theo dõi hoặc xử lý trường hợp này thế nào?

### Bài 5 — Đóng gói và parity

Một dịch vụ online tự chuẩn hóa dữ liệu bằng trung bình/độ lệch chuẩn tính lại từ mỗi batch, trong khi mô hình đã huấn luyện dùng `StandardScaler` fit trên train.

a. Vì sao hai luồng không nhất quán?

b. Cần lưu những thành phần nào để inference dùng đúng quy trình?

c. Đề xuất một kiểm tra parity giữa dự đoán offline và online.

### Bài 6 — Đánh giá và tái huấn luyện

Sau ba tháng, tỷ lệ danh mục `same_day` tăng mạnh, tỷ lệ thiếu `distance_km` tăng và recall lớp giao trễ giảm.

a. Đây có thể là dấu hiệu của những loại drift nào?

b. Những kiểm tra nào cần làm trước khi fit lại?

c. Vì sao không nên cập nhật scaler và encoder trực tiếp từ từng request?

### Gợi ý tự đối chiếu

**Bài 1.** a. Dùng `transform` trên test. b. Vì thống kê test đã ảnh hưởng biểu diễn dữ liệu mà mô hình được đánh giá; metric không còn phản ánh quy trình chỉ học từ train. c. Gọi `predict` hoặc `predict_proba` trên pipeline đã fit.

**Bài 2.** Tạo nhánh số gồm `SimpleImputer(strategy="median")` rồi `StandardScaler`; nhánh phân loại gồm `SimpleImputer(strategy="most_frequent")` rồi `OneHotEncoder(handle_unknown="ignore")`; ghép bằng `ColumnTransformer`; đưa vào `Pipeline` cùng bộ phân loại. `churn` là nhãn cần dự đoán, nếu đưa vào đặc trưng sẽ làm lộ đáp án.

**Bài 3.** Lỗi là fit transformer trước khi chia, khiến thống kê của test rò rỉ vào train. Cách đúng: chia dữ liệu thô trước; đặt imputer, scaler, encoder và classifier trong cùng pipeline; fit pipeline trên train; đánh giá bằng pipeline đã fit trên test.

**Bài 4.** a. Giá trị `island` không làm encoder lỗi; phần one-hot tương ứng với cột `city` trở thành vector toàn 0. b. Mô hình chưa học mẫu hay tác động của `island`; nó chỉ có thể xử lý request theo biểu diễn unknown. c. Ghi nhận tần suất unknown, xác minh giá trị có hợp lệ, thu thập dữ liệu và đánh giá lại nếu nhóm mới quan trọng.

**Bài 5.** a. Batch khác nhau tạo thống kê khác nhau, làm cùng một input có biểu diễn khác so với train. b. Lưu cả pipeline đã fit, gồm imputer, scaler, encoder và model, kèm schema/metadata và phiên bản môi trường. c. Đưa cùng một DataFrame qua pipeline offline và pipeline đã tải ở môi trường inference, so sánh xác suất bằng `numpy.allclose` trong sai số cho phép.

**Bài 6.** a. Danh mục tăng có thể là categorical/data drift; tỷ lệ thiếu tăng là data quality hoặc missingness drift; recall giảm là performance/concept drift hoặc thay đổi nhãn/vận hành. b. Xác minh schema, nguồn dữ liệu, nhãn đã trưởng thành, phân bố theo nhóm/thời gian, cách chia dữ liệu và metric; so với baseline và kiểm tra leakage. c. Cập nhật từng request làm phép biến đổi thay đổi liên tục, không tái lập và lệch với mô hình đã học; cần một phiên bản pipeline được fit, đánh giá và phát hành có kiểm soát.

## Tổng kết

Đóng gói tiền xử lý thành pipeline giúp dữ liệu đi qua **cùng một chuỗi biến đổi** khi huấn luyện, đánh giá và suy luận. `fit` học tham số từ train; `transform` áp dụng các tham số đã học; `ColumnTransformer` xử lý các nhóm cột khác nhau và `Pipeline` kết nối tiền xử lý với mô hình. Hãy chia dữ liệu trước khi fit, đưa pipeline vào cross-validation, lưu toàn bộ artifact đã fit, kiểm tra schema và danh mục mới ở inference, rồi theo dõi drift sau triển khai. Một mô hình chỉ được sử dụng nhất quán khi **hợp đồng dữ liệu, phép biến đổi, phiên bản artifact và quy trình dự đoán** cùng được quản lý.
