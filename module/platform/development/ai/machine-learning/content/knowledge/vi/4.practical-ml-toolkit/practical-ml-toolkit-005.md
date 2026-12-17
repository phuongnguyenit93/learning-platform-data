# Giao diện estimator với `fit`, `predict`, `transform` và `predict_proba`

Khi xây dựng một quy trình học máy, bạn có thể đổi từ hồi quy logistic sang cây quyết định, thay cách chuẩn hóa dữ liệu hoặc gắn thêm bước xử lý giá trị thiếu. Việc này trở nên thuận tiện vì nhiều công cụ trong thư viện **scikit-learn** tuân theo một giao diện thống nhất, thường được gọi là **Estimator API**.

Trong module **AI_MACHINE_LEARNING**, người học cần chuyển mục tiêu thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Nắm rõ các phương thức `fit`, `predict`, `transform`, `predict_proba` giúp thực hiện các bước đó nhất quán, hạn chế rò rỉ dữ liệu và dùng đúng kết quả ở từng thời điểm.

Bài này tập trung vào **giao diện lập trình của scikit-learn**. Các ví dụ sử dụng dữ liệu giả lập để minh họa cách sử dụng API, không hàm ý một mô hình hay ngưỡng quyết định phù hợp với mọi ứng dụng.

## 1. Estimator là gì?

Trong scikit-learn, **estimator** là đối tượng có thể học hoặc tính toán trạng thái từ dữ liệu thông qua phương thức `fit(...)`. Tùy vai trò, estimator còn cung cấp những phương thức khác:

- **Bộ dự đoán (predictor):** sau khi học, dùng `predict(...)` để dự đoán nhãn, giá trị số hoặc một loại kết quả khác.
- **Bộ biến đổi (transformer):** sau khi học, dùng `transform(...)` để biến đổi dữ liệu đầu vào thành biểu diễn mới.
- **Bộ phân loại hỗ trợ xác suất:** dùng `predict_proba(...)` để nhận xác suất ước lượng của từng lớp. **Không phải mọi classifier đều có phương thức này.**

Ví dụ:

| Đối tượng scikit-learn | Vai trò thường gặp | Các phương thức điển hình |
| --- | --- | --- |
| `StandardScaler` | Học trung bình/độ lệch chuẩn để chuẩn hóa đặc trưng | `fit`, `transform`, `fit_transform` |
| `SimpleImputer` | Học giá trị thay thế cho dữ liệu thiếu | `fit`, `transform`, `fit_transform` |
| `PCA` | Học phép chiếu xuống không gian ít chiều | `fit`, `transform`, `fit_transform` |
| `LogisticRegression` | Học bộ phân loại từ dữ liệu có nhãn | `fit`, `predict`, `predict_proba` |
| `LinearRegression` | Học hàm dự đoán giá trị liên tục | `fit`, `predict` |
| `LinearSVC` | Phân loại với hàm quyết định tuyến tính | `fit`, `predict`, `decision_function`; thông thường không có `predict_proba` |
| `KMeans` | Phân nhóm không giám sát | `fit`, `predict`, `transform` (khoảng cách tới các tâm cụm) |

Điểm quan trọng: **estimator không đồng nghĩa với classifier**. Một đối tượng tiền xử lý như `StandardScaler` cũng là estimator, vì nó phải học tham số từ dữ liệu trước khi biến đổi dữ liệu mới.

### Vòng đời của một estimator

```text
Khởi tạo với siêu tham số
        |
        v
est = Estimator(...)
        |
        | est.fit(X_train, y_train)    (y có thể không cần với transformer)
        v
Trạng thái đã học từ dữ liệu huấn luyện
        |
        +--> est.predict(X_new)         nếu hỗ trợ dự đoán
        |
        +--> est.transform(X_new)       nếu hỗ trợ biến đổi
        |
        +--> est.predict_proba(X_new)   nếu hỗ trợ xác suất lớp
```

`fit` là thao tác học **trạng thái** từ dữ liệu; `predict`, `transform` và `predict_proba` sử dụng trạng thái đã học để làm việc với dữ liệu mới. Không được gọi các phương thức cần trạng thái học trước khi `fit`, trừ khi tài liệu của estimator cụ thể nói khác.

## 2. Chuẩn đầu vào: `X`, `y`, số hàng và số đặc trưng

Đối với nhiều estimator học máy truyền thống:

- `X` là ma trận đặc trưng có kích thước `(n_samples, n_features)`: mỗi **hàng** là một quan sát, mỗi **cột** là một đặc trưng.
- `y` là vector mục tiêu có `n_samples` phần tử cho phân loại hoặc hồi quy một đầu ra, hoặc cấu trúc phù hợp cho các tác vụ nhiều đầu ra.
- `X_train, y_train` dùng để huấn luyện; `X_test, y_test` dùng để đánh giá trên dữ liệu chưa dùng cho việc huấn luyện.
- Dữ liệu khi dự đoán phải có **số lượng, thứ tự và ý nghĩa cột** khớp với cách mô hình được huấn luyện. Những bộ biến đổi chuyên biệt có thể thay đổi số cột trên đường đi, nhưng đầu vào của toàn pipeline vẫn cần đúng schema đã thiết kế.

Ví dụ dự đoán nguy cơ ngừng học:

| Học viên | `sessions_7d` | `days_since_last_activity` | `finished_lessons_30d` | `y`: không học trong 30 ngày tới |
| --- | ---: | ---: | ---: | ---: |
| A | 5 | 1 | 9 | 0 |
| B | 0 | 20 | 1 | 1 |
| C | 3 | 4 | 6 | 0 |
| D | 1 | 12 | 2 | 1 |

Trong bảng này, `X` có ba cột đặc trưng; `y` là nhãn nhị phân. Mỗi hàng dữ liệu thực tế phải được tạo tại **một thời điểm dự đoán xác định**, và các cột đầu vào chỉ được chứa thông tin đã biết ở thời điểm đó. Nhãn `y` từ tương lai chỉ dùng để học/đánh giá khi đã quan sát đủ thời gian; không được trộn vào `X`.

Nếu dữ liệu có cả cột số, phân loại (categorical) và văn bản, chúng thường cần bộ tiền xử lý khác nhau trước khi đưa vào estimator. Với bài toán dữ liệu bảng, `ColumnTransformer` và `Pipeline` giúp đóng gói các thao tác đó thành quy trình thống nhất.

## 3. `fit`: học trạng thái từ tập huấn luyện

Cú pháp điển hình cho học có giám sát:

```python
estimator.fit(X_train, y_train)
```

Cú pháp phổ biến cho bộ tiền xử lý không cần nhãn:

```python
transformer.fit(X_train)
```

Ý nghĩa cụ thể của `fit` phụ thuộc thuật toán:

- `StandardScaler.fit(X_train)` học trung bình và phương sai theo từng cột của tập huấn luyện.
- `SimpleImputer.fit(X_train)` học các giá trị thay thế, ví dụ trung vị từng cột.
- `PCA.fit(X_train)` học các hướng chiếu dựa trên biến thiên của dữ liệu.
- `LogisticRegression.fit(X_train, y_train)` tìm tham số mô hình để phân loại.
- `KMeans.fit(X_train)` tìm các tâm cụm từ dữ liệu không có nhãn.

### Siêu tham số khác với tham số đã học

Trong scikit-learn, **siêu tham số** thường được truyền khi khởi tạo:

```python
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

scaler = StandardScaler(with_mean=True)
classifier = LogisticRegression(C=1.0, max_iter=1000)
```

Các giá trị như `with_mean`, `C`, `max_iter` xác định **cách học**; chúng không phải kết quả đã học từ dữ liệu. Sau khi gọi `fit`:

- `scaler.mean_`, `scaler.scale_` là thống kê tính từ tập dữ liệu đã `fit`.
- `classifier.coef_`, `classifier.intercept_`, `classifier.classes_` là thuộc tính học được (tùy estimator).
- Theo quy ước scikit-learn, nhiều thuộc tính được học có **dấu gạch dưới cuối tên** như `classes_`, `mean_`. Không phải mọi estimator đều có mọi thuộc tính kể trên.

Với đa số estimator tiêu chuẩn, `fit` trả về **chính đối tượng đó**, thuận tiện khi viết:

```python
fitted_classifier = classifier.fit(X_train, y_train)
```

Việc gọi `fit` thêm lần nữa thường có nghĩa là huấn luyện lại và thay thế trạng thái đã học; không được giả định nó tự động học nối tiếp từ phiên trước. Một số thuật toán có tùy chọn `warm_start` hoặc phương thức `partial_fit` để hỗ trợ cơ chế khác, nhưng đó là khả năng **riêng**, không phải cam kết chung của toàn bộ Estimator API.

## 4. `transform` và `fit_transform`: xử lý đặc trưng

`transform(X)` biến đổi **đầu vào** bằng các quy tắc/tham số đã học từ dữ liệu trước đó. Kết quả có thể giữ nguyên số cột (như chuẩn hóa), thay đổi số cột (như PCA hoặc one-hot encoding), hoặc là ma trận thưa.

Trong một transformer thông dụng:

```python
transformer.fit(X_train)               # Chỉ học từ train
X_train_new = transformer.transform(X_train)
X_test_new = transformer.transform(X_test)  # Dùng lại trạng thái train
```

Một cách viết gọn thường có cùng mục đích:

```python
X_train_new = transformer.fit_transform(X_train)
X_test_new = transformer.transform(X_test)
```

`fit_transform` vừa học từ dữ liệu được truyền vào vừa tạo dữ liệu biến đổi. Với nhiều transformer, nó tương đương về ý nghĩa với việc `fit` rồi `transform`, nhưng có thể được cài đặt tối ưu riêng; không nên dựa vào việc mọi lớp luôn cho kết quả **giống hệt từng bit**.

**Quy tắc quan trọng:** Trên tập validation/test hoặc dữ liệu tương lai, gọi **`transform`**, không gọi `fit_transform`. Nếu `fit_transform(X_test)`, bạn đã học lại tham số từ tập kiểm tra, khiến phép đánh giá không còn phản ánh pipeline đã học trên train và có nguy cơ rò rỉ dữ liệu.

### Ví dụ tự chứa: điền giá trị thiếu bằng trung vị của train

```python
import numpy as np
from sklearn.impute import SimpleImputer

X_train = np.array([
    [1.0, 10.0],
    [3.0, np.nan],
    [5.0, 30.0],
])
X_test = np.array([
    [np.nan, 20.0],
])

imputer = SimpleImputer(strategy="median")
X_train_filled = imputer.fit_transform(X_train)
X_test_filled = imputer.transform(X_test)

print(imputer.statistics_)  # [3. 20.] - trung vị 2 cột train
print(X_test_filled)        # [[ 3. 20.]]
```

Cột thứ nhất của `X_test` thiếu giá trị, nên được thay bằng **3.0**, lấy từ trung vị của **tập huấn luyện**. Nếu điền bằng trung bình/trung vị tính từ toàn bộ dữ liệu, thông tin tập kiểm tra sẽ len vào quy trình học.

Một transformer có thể dùng nhãn `y` trong quá trình `fit` hoặc `fit_transform` tùy chức năng, nên đừng mặc định mọi phép biến đổi đều không giám sát. Ví dụ chọn đặc trưng dựa trên tương quan với nhãn phải được học **chỉ trong từng tập huấn luyện**, kể cả khi dùng cross-validation.

## 5. `predict`: trả về kết quả dự đoán

Phương thức `predict(X_new)` tạo đầu ra dự đoán cho các hàng mới theo trạng thái đã học. Ý nghĩa và kiểu đầu ra phụ thuộc vào tác vụ:

| Loại estimator | Ví dụ | Đầu ra của `predict` |
| --- | --- | --- |
| Phân loại | `LogisticRegression`, `DecisionTreeClassifier` | **Nhãn lớp** dự đoán, chẳng hạn `0`, `1` hoặc `"spam"` |
| Hồi quy | `LinearRegression`, `RandomForestRegressor` | **Giá trị số** dự đoán, chẳng hạn `12.4` |
| Phân cụm (nếu hỗ trợ) | `KMeans` | **Chỉ số cụm** được gán, chẳng hạn `0`, `1`, `2` |

Khi phân loại một đầu ra, `predict(X_test)` thường trả mảng dạng `(n_samples,) `; đầu ra nhiều mục tiêu có hình dạng khác. `predict` của classifier thường dùng quy tắc gán lớp theo điểm số/xác suất của mô hình, nhưng **không nên mặc định mọi mô hình đều dùng ngưỡng xác suất 0,5**.

Ví dụ: từ một mô hình phân loại đã huấn luyện, `predict` có thể trả về `[0, 1, 0]`, nghĩa là mô hình chọn ba nhãn. Đó không phải là mảng xác suất `[0.2, 0.8, 0.3]`; cần gọi đúng API nếu muốn biết mức độ chắc chắn theo định nghĩa của mô hình.

**Không phải mọi estimator đều có `predict`.** `StandardScaler` là transformer, còn các thuật toán phân cụm như `DBSCAN` có những trường hợp hỗ trợ `fit_predict` nhưng không cung cấp `predict` cho dữ liệu mới theo cùng cách `KMeans` làm.

## 6. `predict_proba`: xác suất dự đoán theo từng lớp

Với classifier hỗ trợ phương thức này, `predict_proba(X_new)` thường trả **ma trận xác suất ước lượng**. Trong bài toán phân loại một nhãn với `K` lớp, hình dạng là:

\[
(n_{\mathrm{samples}}, K).
\]

Hàng \(i\), cột \(j\) chứa ước lượng \(P(Y=c_j\mid X=x_i)\), với \(c_j\) là lớp ở vị trí \(j\) trong `estimator.classes_`. Mỗi hàng thường có tổng xấp xỉ **1**, sai lệch nhỏ có thể do tính toán dấu phẩy động.

Ví dụ giả định:

```text
classifier.classes_ = [0, 1]

predict_proba(X_new):
[[0.80, 0.20],
 [0.35, 0.65],
 [0.10, 0.90]]

Cột 0 => P(Y = 0 | X); cột 1 => P(Y = 1 | X).
```

**Đừng mặc định `[:, 1]` luôn là xác suất của lớp “có nguy cơ”.** Với nhãn là chuỗi hoặc cách mã hóa khác, cột thứ hai có thể là lớp khác. Hãy đọc `classes_`, tìm đúng **chỉ số của lớp đích**, rồi mới lấy xác suất.

### Xác suất lớp, điểm quyết định và hiệu chuẩn là các khái niệm khác nhau

- `predict` trả nhãn được lựa chọn.
- `predict_proba` trả xác suất lớp **theo mô hình**; mô hình phải hỗ trợ phương thức này.
- `decision_function` (nếu có) trả điểm quyết định hoặc biên (margin), **không mặc nhiên là xác suất**.
- Xác suất mô hình đưa ra **không được bảo đảm đã hiệu chuẩn tốt**. Nếu dự đoán `0,8` cho nhiều trường hợp, một mô hình được hiệu chuẩn tốt sẽ có tỷ lệ lớp dương thực tế xấp xỉ 80% trong nhóm tương ứng, xét trên dữ liệu đánh giá đại diện.

Ví dụ `LinearSVC` thường có `decision_function` nhưng không có `predict_proba`. Nếu bài toán nghiệp vụ cần xác suất đáng tin cậy, hãy chọn mô hình có khả năng trả xác suất và **đánh giá calibration**; trong tình huống phù hợp, có thể dùng phương pháp hiệu chuẩn trên dữ liệu tách biệt hoặc qua quy trình cross-validation phù hợp. Không lấy điểm của `decision_function` rồi gắn nhãn “xác suất” nếu chưa có bước hiệu chuẩn hợp lệ.

Đối với phân loại đa đầu ra, cấu trúc mà `predict_proba` trả về có thể khác ma trận 2 chiều; cần kiểm tra tài liệu và `shape` của estimator cụ thể.

## 7. Ví dụ hoàn chỉnh: `fit`, `predict`, `transform`, `predict_proba` trong một pipeline

Ta tạo một **tập dữ liệu phân loại nhị phân giả lập** nhằm thực hành API mà không cần tải CSV hay dịch vụ bên ngoài. Giả sử lớp `1` nghĩa là một sự kiện cần được chú ý; các biến đầu vào chỉ là số liệu tổng hợp từ bộ sinh dữ liệu, không có ngữ nghĩa nghiệp vụ thật.

Chương trình dưới đây minh họa:

1. Tạo `X` và `y`, tách train/test trước khi học bất cứ thống kê tiền xử lý nào.
2. Khai báo `StandardScaler` và `LogisticRegression` trong một `Pipeline`.
3. Gọi `fit` trên train; tự động học bộ chuẩn hóa rồi mô hình.
4. Dùng `predict` và `predict_proba` trên test.
5. Dùng `transform` của phần tiền xử lý để quan sát đầu ra đặc trưng; kiểm tra nhãn lớp trong `classes_`.

```python
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Dữ liệu giả lập, cùng seed cho kết quả có thể tái lập.
X, y = make_classification(
    n_samples=300,
    n_features=6,
    n_informative=4,
    n_redundant=1,
    n_repeated=0,
    n_classes=2,
    random_state=42,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,       # Giữ tỷ lệ lớp tương đối ổn định ở train/test
    random_state=42,
)

model = Pipeline([
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# 1) Học trung bình/độ lệch chuẩn và tham số classifier trên train.
model.fit(X_train, y_train)

# 2) Đưa ra nhãn dự đoán cho test.
y_pred = model.predict(X_test)

# 3) Lấy xác suất theo thứ tự lớp thực tế của mô hình.
proba = model.predict_proba(X_test)
positive_class = 1
positive_column = list(model.classes_).index(positive_class)
p_positive = proba[:, positive_column]

# 4) Xem đặc trưng đã được transform bởi các bước trước classifier.
X_test_scaled = model[:-1].transform(X_test)

print("X_train shape:", X_train.shape)       # (225, 6)
print("X_test shape:", X_test.shape)         # (75, 6)
print("Transformed shape:", X_test_scaled.shape)  # (75, 6)
print("Predicted labels shape:", y_pred.shape)    # (75,)
print("Probabilities shape:", proba.shape)        # (75, 2)
print("Class order:", model.classes_)       # Có thể kiểm tra thứ tự lớp
print("Accuracy:", accuracy_score(y_test, y_pred))
print("ROC-AUC:", roc_auc_score(y_test, p_positive))

# Ví dụ quy tắc quyết định khác dự đoán nhãn mặc định:
y_pred_at_070 = (p_positive >= 0.70).astype(int)
print("Number flagged at 0.70:", y_pred_at_070.sum())
```

**Cách đọc đoạn mã:**

- `model.fit` lần lượt gọi bước `scale` để học và biến đổi train, rồi `classifier` để học từ đặc trưng đã chuẩn hóa và nhãn train.
- `model.predict(X_test)` tự động chuẩn hóa `X_test` bằng **tham số học từ train**, rồi trả nhãn. Người dùng không cần gọi `StandardScaler.transform` trước.
- `model.predict_proba(X_test)` dùng cùng đường tiền xử lý, rồi lấy xác suất các lớp.
- `model[:-1].transform(X_test)` lấy **phần pipeline gồm các bước trước classifier**, vì toàn pipeline kết thúc bằng `LogisticRegression` nên không có phương thức `transform` cho đầu ra phân loại.
- `y_pred_at_070` là quy tắc hành động thử nghiệm dựa trên xác suất lớp `1`, **không phải** kết quả `predict` mặc định. Ngưỡng `0,70` chỉ mang tính minh họa, chưa tối ưu theo chi phí.
- `accuracy_score` và `roc_auc_score` là các thước đo dự đoán, không chứng minh hệ thống tạo lợi ích vận hành thực tế; khi lớp dương hiếm hoặc chi phí sai sót không cân bằng, cần thêm precision, recall, PR-AUC, calibration và các chỉ số phù hợp khác.

Trong bối cảnh triển khai thật, cần có một tập kiểm tra ngoài mẫu được thiết kế theo thời gian hoặc theo người dùng/đơn vị quan sát phù hợp. Bộ dữ liệu sinh ngẫu nhiên trên đây chỉ phục vụ minh họa API.

### Kích thước và kiểu kết quả: kiểm tra bằng `shape`

| Biểu thức | Kiểu ý nghĩa | Kích thước trong ví dụ |
| --- | --- | --- |
| `X_train` | Đặc trưng dùng để học | `(225, 6)` |
| `X_test` | Đặc trưng chưa huấn luyện | `(75, 6)` |
| `model[:-1].transform(X_test)` | Đặc trưng test đã chuẩn hóa | `(75, 6)` |
| `model.predict(X_test)` | Nhãn dự đoán | `(75,)` |
| `model.predict_proba(X_test)` | Xác suất hai lớp | `(75, 2)` |

Nếu thay `StandardScaler` bằng `PCA(n_components=2)`, số cột sau `transform` có thể giảm xuống 2. Nếu thay `LogisticRegression` bằng estimator không có `predict_proba`, gọi `model.predict_proba` sẽ không khả dụng.

## 8. `Pipeline` giải quyết vấn đề gì?

Một pipeline trong scikit-learn kết nối các bước xử lý theo thứ tự. Các bước trung gian phải có khả năng **biến đổi** dữ liệu; bước cuối có thể là classifier, regressor hoặc transformer tùy mục đích.

```text
X_train -- fit/transform --> [điền thiếu] --> [chuẩn hóa] -- fit --> [mô hình]

X_test  -- transform ----> [điền thiếu] --> [chuẩn hóa] -- predict/proba --> kết quả
             (chỉ dùng tham số đã học từ train)
```

Tại sao cần đóng gói?

- **Giảm lỗi triển khai:** tránh quên một bước hoặc áp dụng hai lần chuẩn hóa khi dự đoán.
- **Ngăn rò rỉ khi đánh giá chéo:** khi `Pipeline` được đưa cho công cụ cross-validation, bộ tiền xử lý sẽ được `fit` **trong từng tập train của fold**, không phải trên toàn bộ dữ liệu trước khi chia fold.
- **Dễ thay mô hình:** có thể so sánh các classifier mà giữ nguyên quá trình xử lý dữ liệu đầu vào.
- **Dễ vận hành:** một đối tượng chứa cả bước chuẩn bị đặc trưng và mô hình. Khi lưu mô hình để dùng lại, cần quản lý phiên bản mã, thư viện và schema dữ liệu; chỉ tải hiện vật từ nguồn đáng tin cậy.

### Một pipeline với cả điền thiếu và chuẩn hóa

```python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

model = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X_train, y_train và X_test phải được chuẩn bị ở bước trước đó.
model.fit(X_train, y_train)
y_pred = model.predict(X_test)
```

Đoạn trên minh họa cách thay pipeline khi dữ liệu thực tế có `NaN` ở các cột số. Với cột hạng mục hoặc văn bản, cần bộ biến đổi thích hợp như one-hot encoding hoặc vectorizer; không đưa chuỗi tùy ý trực tiếp vào `StandardScaler` rồi kỳ vọng nó hiểu ý nghĩa.

**Không fit bộ tiền xử lý trên toàn bộ dữ liệu trước cross-validation.** Ví dụ sai:

```python
# SAI nếu mục đích là cross-validation trung thực:
# X_all_scaled = StandardScaler().fit_transform(X_all)
# scores = cross_val_score(LogisticRegression(), X_all_scaled, y_all, cv=5)
#
# ĐÚNG về nguyên tắc:
# scores = cross_val_score(
#     Pipeline([("scale", StandardScaler()),
#               ("classifier", LogisticRegression(max_iter=1000))]),
#     X_all, y_all, cv=5
# )
```

Trong ví dụ trên, `cross_val_score` chỉ có trong đoạn minh họa dưới dạng chú thích; nếu chuyển thành mã chạy thực tế, cần import từ `sklearn.model_selection`. Ngoài xử lý leakage, cách chia fold còn phải phù hợp với cấu trúc dữ liệu (thời gian, nhóm người học, thiết bị, khách hàng...) và không mặc nhiên dùng `cv=5` ngẫu nhiên cho chuỗi thời gian.

## 9. Giao diện giống nhau, kết quả và điều kiện sử dụng khác nhau

Sự thống nhất về phương thức không có nghĩa các mô hình có cùng hành vi, yêu cầu hoặc đảm bảo thống kê.

| Thắc mắc | Cách hiểu đúng |
| --- | --- |
| `fit` luôn cần `y`? | Không. Transformer và thuật toán không giám sát thường gọi `fit(X)`. |
| Mọi estimator đều có `transform`? | Không. Nhiều predictor chỉ có `predict`. |
| Mọi classifier đều có `predict_proba`? | Không. Tùy thuật toán/cấu hình. |
| `predict_proba` luôn biểu thị xác suất đáng tin? | Không. Cần đánh giá hiệu chuẩn và kiểm tra thay đổi phân phối dữ liệu. |
| `predict` luôn là nhãn phân loại? | Không. Hồi quy trả giá trị số; phân cụm có thể trả mã cụm. |
| `fit_transform` có dùng trên test không? | Thông thường không; dùng `transform` sau khi đã `fit` trên train. |
| Pipeline nào cũng có `transform`? | Không. Phụ thuộc bước cuối có hỗ trợ `transform` hay không. |
| Thay đổi siêu tham số sau `fit` có cập nhật mô hình ngay? | Không nên giả định vậy; cần `fit` lại trước khi dùng kết quả mới. |
| Có thể dùng cùng đối tượng estimator ở nhiều lần `fit` độc lập? | Có thể tạo hoặc clone estimator để tách các lần huấn luyện, tránh dùng nhầm trạng thái cũ. |
| `score` có giống nhau trên mọi mô hình? | Không. Metric mặc định khác nhau theo estimator; nên chọn hàm đánh giá rõ nghĩa cho bài toán. |

### Phát hiện khả năng hỗ trợ và tình trạng đã huấn luyện

Có thể kiểm tra trước khi dùng xác suất:

```python
if hasattr(model, "predict_proba"):
    probabilities = model.predict_proba(X_test)
else:
    print("Estimator hiện tại không hỗ trợ predict_proba.")
```

Tuy nhiên, `hasattr` chỉ cho biết phương thức có khả dụng trên đối tượng hiện tại; nó **không xác nhận mô hình đã được fit**. Gọi `predict` hoặc `predict_proba` trước `fit` thông thường có thể dẫn tới `NotFittedError` (hoặc lỗi tương ứng của estimator).

Nếu kiểm tra trạng thái học của estimator scikit-learn trong chương trình có yêu cầu cụ thể, có thể dùng `sklearn.utils.validation.check_is_fitted` cho các estimator có hỗ trợ quy ước trạng thái này; phương thức đó kiểm tra điều kiện đã fit chứ không thay cho đánh giá chất lượng mô hình.

### `fit` không đồng nghĩa `predict` trên dữ liệu đã fit

Một lỗi hay gặp là đo độ chính xác bằng:

```python
model.fit(X_train, y_train)
y_pred_train = model.predict(X_train)
```

Đoạn này hợp lệ để **kiểm tra hành vi trên train**, nhưng điểm số tính trên `X_train` không phải bằng chứng về khả năng khái quát hóa. Để đánh giá khách quan, dùng dữ liệu validation/test phù hợp và chỉ đưa chúng vào pipeline qua `predict`, `predict_proba` hoặc `transform`, không học lại trên chúng.

## 10. Từ xác suất tới quyết định hỗ trợ trong bài toán thực tế

Giả sử ứng dụng cần **ưu tiên học viên có nguy cơ ngừng học**. Sau khi biến các bản ghi theo từng thời điểm thành đặc trưng và nhãn phù hợp:

1. `fit(X_train, y_train)` học cách dự đoán nguy cơ trên dữ liệu lịch sử.
2. `predict_proba(X_current)` trả điểm xác suất theo mô hình cho các học viên đủ điều kiện tại thời điểm hiện tại.
3. Nhóm vận hành chọn **quy tắc quyết định**: liên hệ những học viên có điểm vượt ngưỡng, hoặc chọn `K` học viên có điểm cao nhất trong giới hạn suất hỗ trợ.
4. Nhóm đánh giá kiểm tra precision/recall ở `K`, calibration, chi phí và kết quả can thiệp thực tế.

Điểm xác suất cao mô tả **nguy cơ dự đoán**, không mặc nhiên chứng minh người đó sẽ hưởng lợi khi được liên hệ. Để khẳng định hiệu quả can thiệp, cần một cách đánh giá nhân quả phù hợp, ví dụ thử nghiệm có đối chứng khi khả thi.

Hai quyết định triển khai cần được viết tách biệt:

- **Mô hình học gì?** Ví dụ \(p(x)=P(\text{không học trong 30 ngày}\mid X=x)\).
- **Tổ chức làm gì với đầu ra?** Ví dụ ưu tiên tối đa 200 học viên đủ điều kiện mỗi ngày để tư vấn.

Như vậy, API `fit`/`predict_proba` cung cấp thông tin cho quyết định; quy tắc ngưỡng, hạn mức, quyền riêng tư và hiệu quả hành động vẫn phải do hệ thống ứng dụng xác định và kiểm chứng.

## 11. Những lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi `predict` trước `fit` | Không có tham số học được; phát sinh lỗi chưa huấn luyện | Gọi `fit` và xác thực trạng thái estimator trước khi dự đoán |
| `fit_transform(X_test)` để chuẩn hóa test | Học lại thống kê từ test; sai phương pháp đánh giá | Chỉ `fit` trên train, `transform` trên test |
| Fit imputer/scaler trên toàn bộ dữ liệu rồi mới chia train/test | Rò rỉ thống kê từ tập kiểm tra vào tập học | Chia dữ liệu trước, dùng `Pipeline` khi cross-validation |
| Gọi `transform` trên `LogisticRegression` | Classifier không cung cấp phép biến đổi đầu vào dạng transformer | Dùng `predict`/`predict_proba`; lấy biến đổi từ phần preprocessing |
| Gọi `predict_proba` trên classifier không hỗ trợ | Lỗi phương thức không tồn tại | Kiểm tra API hoặc chọn cách đánh giá/estimator phù hợp |
| Đọc `proba[:, 1]` mà không kiểm tra `classes_` | Gắn nhầm xác suất cho nhãn mục tiêu | Dùng `list(model.classes_).index(target_label)` |
| Coi mọi xác suất mô hình là đã hiệu chuẩn | Quy tắc quyết định theo chi phí có thể sai | Đo calibration trên dữ liệu độc lập, hiệu chuẩn khi thích hợp |
| Thay thứ tự đặc trưng khi dự đoán | Đầu vào không còn đúng ngữ nghĩa mô hình đã học | Cố định schema, kiểm tra số cột/tên cột trước suy luận |
| So sánh accuracy huấn luyện của nhiều mô hình | Đánh giá lạc quan, dễ chọn mô hình quá khớp | Dùng cross-validation và tập test tách biệt phù hợp |
| Dùng `y_test` để chọn ngưỡng rồi báo chất lượng trên chính test | Tập test đã ảnh hưởng quyết định, đánh giá lạc quan | Chọn ngưỡng trên validation; dành test cho đánh giá cuối |
| Tin rằng classifier tốt nhất tự cho quyết định kinh doanh tốt nhất | Bỏ qua ngân sách, chi phí sai sót và hiệu quả can thiệp | Đánh giá metric nghiệp vụ và quy tắc ra quyết định riêng |

## 12. Bài tập thực hành

**Bài 1 — Phân biệt API.** Với các đối tượng `StandardScaler`, `PCA`, `LogisticRegression`, `LinearRegression`, hãy xác định phương thức nào trong `fit`, `transform`, `predict`, `predict_proba` là đặc trưng cho từng loại. Tại sao không nên gọi `predict_proba` của `LinearRegression`?

**Bài 2 — Sửa quy trình có rò rỉ dữ liệu.** Đoạn mã sau có gì sai?

```python
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

# X, y đã được tạo trước đó.
X_scaled = StandardScaler().fit_transform(X)
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42
)
```

Hãy sửa thứ tự thao tác và viết cách dùng scaler cho cả `X_train` lẫn `X_test`.

**Bài 3 — Đọc xác suất đúng lớp.** Giả sử `classifier.classes_ = ["no", "yes"]` và một hàng `predict_proba` trả `[0.65, 0.35]`. Xác suất lớp `"yes"` là bao nhiêu? Nếu nhãn `"yes"` không nằm ở cột thứ hai, bạn xác định đúng cột bằng cách nào?

**Bài 4 — Chọn phương thức.** Một mô hình được huấn luyện để dự đoán giá bán nhà. Ứng dụng cần một con số dự báo giá, nên gọi `predict` hay `predict_proba`? Vì sao?

<details>
<summary>Gợi ý và đáp án tự đối chiếu</summary>

**Bài 1:** Cả bốn là estimator và có `fit`. `StandardScaler` và `PCA` là transformer, có `transform`; `LogisticRegression` là classifier, thường có `predict`, `predict_proba`; `LinearRegression` có `predict` để trả giá trị liên tục, không có ý nghĩa lớp để cung cấp `predict_proba`.

**Bài 2:** Scaler học thống kê từ **cả tập test** trước khi chia, gây rò rỉ thông tin. Sửa:

```python
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

Khi kết hợp classifier và đánh giá chéo, nên dùng `Pipeline` để quy tắc này được duy trì trong từng fold.

**Bài 3:** Xác suất lớp `"yes"` là `0.35`. Cách tổng quát: `idx = list(classifier.classes_).index("yes")`, rồi dùng `classifier.predict_proba(X_new)[:, idx]`.

**Bài 4:** Gọi `predict(X_new)` của regressor để lấy giá trị số. `predict_proba` dùng cho mô hình phân loại hỗ trợ xác suất lớp, không phải API chung để dự báo giá trị liên tục.

</details>

## 13. Bảng kiểm trước khi áp dụng vào dự án

- [ ] Tôi đã phân biệt **estimator**, **transformer**, **predictor** và khả năng hỗ trợ xác suất.
- [ ] Tôi biết `X` chứa gì, `y` chứa gì, và schema đầu vào khi suy luận phải nhất quán với lúc huấn luyện.
- [ ] Tôi chỉ học tham số tiền xử lý và mô hình trên dữ liệu huấn luyện hợp lệ.
- [ ] Tôi dùng `fit_transform` cho train nếu phù hợp, `transform` cho validation/test.
- [ ] Tôi dùng `predict` cho nhãn hoặc giá trị số, và `predict_proba` chỉ khi classifier hỗ trợ.
- [ ] Tôi kiểm tra `classes_` trước khi lấy cột xác suất của lớp mục tiêu.
- [ ] Tôi dùng `Pipeline` để đóng gói tiền xử lý với mô hình và giảm rò rỉ dữ liệu khi đánh giá.
- [ ] Tôi kiểm tra dữ liệu ngoài mẫu, thước đo phù hợp và độ tin cậy của xác suất khi cần ra quyết định.
- [ ] Tôi tách việc **dự đoán** khỏi quy tắc **hành động** và đánh giá tác động thực tế.

**Ghi nhớ:** `fit` **học từ dữ liệu**, `transform` **biến đổi đặc trưng theo trạng thái đã học**, `predict` **đưa ra kết quả dự đoán**, còn `predict_proba` **ước lượng xác suất theo các lớp** khi classifier hỗ trợ. Nắm vững hợp đồng của từng phương thức giúp việc chuẩn bị dữ liệu, so sánh mô hình cổ điển và triển khai học máy trở nên nhất quán và có thể kiểm chứng.

