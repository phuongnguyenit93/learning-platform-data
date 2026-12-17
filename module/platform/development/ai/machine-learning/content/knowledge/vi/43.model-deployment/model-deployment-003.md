
# Giữ nhất quán thứ tự cột, kiểu dữ liệu và quy tắc mã hóa

Một mô hình học máy chỉ nhận được ý nghĩa đúng khi dữ liệu đưa vào lúc dự đoán có cùng cấu trúc mà mô hình đã học. Nếu lúc huấn luyện cột đầu tiên là `age` nhưng lúc phục vụ cột đầu tiên lại là `income`, một mô hình nhận mảng số có thể vẫn trả về xác suất mà không báo lỗi — nhưng dự đoán đó đã dùng sai đặc trưng. Nếu một cột đổi từ tháng sang năm, kiểu số vẫn hợp lệ nhưng ý nghĩa đã thay đổi. Nếu một category mới được mã hóa khác với lúc huấn luyện, đầu vào cũng không còn tương thích.

Vì vậy, triển khai mô hình cần một **feature contract** (hợp đồng đặc trưng): quy định tên và thứ tự cột, kiểu dữ liệu, đơn vị, ý nghĩa giá trị, cách xử lý missing value, category và cách biến đổi. Hợp đồng này phải được áp dụng nhất quán từ dữ liệu huấn luyện đến API hoặc batch inference. Cần lưu hợp đồng cùng phiên bản pipeline và kiểm tra nó trước khi gọi mô hình.

Bài học thuộc chương **Triển khai mô hình** của module **AI_MACHINE_LEARNING**. Ta sẽ dùng ví dụ dự đoán khả năng khách hàng rời bỏ dịch vụ để tìm hiểu cách thiết kế feature contract, giữ thứ tự cột, xử lý kiểu dữ liệu và category, đóng gói preprocessing cùng estimator, kiểm tra đầu vào khi phục vụ và theo dõi sai lệch giữa huấn luyện với triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao thứ tự cột, kiểu dữ liệu và encoding phải nhất quán giữa train và inference.
2. Thiết kế feature contract có tên, thứ tự, kiểu, đơn vị, miền giá trị và chính sách missing.
3. Chuẩn hóa thứ tự cột theo schema và từ chối cột thiếu hoặc thừa ngoài hợp đồng.
4. Xử lý numeric, categorical, missing value và category chưa từng thấy.
5. Đóng gói preprocessing và estimator trong cùng một pipeline.
6. Kiểm tra đầu vào của API/batch trước khi dự đoán.
7. Quản lý schema version và thay đổi tương thích ngược.
8. Kiểm thử tính bất biến trước hoán đổi thứ tự cột và kiểm tra parity sau khi tải artifact.
9. Theo dõi schema drift, category mới và training-serving skew sau triển khai.

## 1. Feature contract là gì?

### 1.1. Hợp đồng giữa dữ liệu và mô hình

Feature contract mô tả cách một mẫu dữ liệu được biểu diễn để mô hình có thể sử dụng. Nó trả lời các câu hỏi:

- Mỗi đặc trưng có tên chính xác là gì?
- Đặc trưng có kiểu dữ liệu nào: số, phân loại, boolean hay thời gian?
- Đơn vị đo là gì?
- Giá trị nào được chấp nhận và giá trị nào bị từ chối?
- Missing value có ý nghĩa gì và được xử lý ra sao?
- Category được mã hóa như thế nào?
- Các cột phải xuất hiện theo thứ tự nào?
- Schema có phiên bản nào và tương thích với model version nào?

Một contract đơn giản cho ví dụ churn có thể là:

| Thứ tự | Tên cột | Kiểu đầu vào | Ý nghĩa/đơn vị | Quy tắc |
| ---: | --- | --- | --- | --- |
| 1 | `tenure_months` | Số nguyên/số thực | Số tháng sử dụng dịch vụ | Không âm; missing được impute theo pipeline. |
| 2 | `monthly_fee` | Số nguyên/số thực | Phí dịch vụ mỗi tháng, đơn vị tiền tệ đã thống nhất | Không âm; phải dùng cùng đơn vị ở mọi nguồn. |
| 3 | `contract_type` | Chuỗi/category | Loại hợp đồng | Category mới được ghi nhận và xử lý theo encoder đã đóng gói. |
| 4 | `region` | Chuỗi/category | Mã vùng theo danh mục nghiệp vụ | Chuẩn hóa mã theo danh mục; không tự suy diễn mã lạ. |

Tên cột và đơn vị trong bảng là một phần của ý nghĩa dữ liệu. Hai cột cùng kiểu float nhưng một cột đo phí theo tháng, cột còn lại đo phí theo năm không thể thay thế cho nhau.

### 1.2. Schema, feature schema và model input

Ba khái niệm có liên quan nhưng không hoàn toàn giống nhau:

- **Raw schema:** cấu trúc dữ liệu nhận từ nguồn hoặc API.
- **Feature schema:** các đặc trưng đã được xác định cho mô hình, gồm tên, kiểu và ý nghĩa.
- **Model input representation:** biểu diễn cuối cùng sau imputation, scaling, encoding hoặc feature selection mà estimator nhận được.

Ví dụ, raw schema có cột `contract_type` dạng chuỗi. Feature schema vẫn giữ cột đó là categorical. Sau One-Hot Encoding, model input representation có thể gồm các cột như `contract_type_monthly`, `contract_type_annual` và `contract_type_two_year`.

Nếu preprocessing được đóng gói trong pipeline, API thường nhận raw feature schema và pipeline tự tạo model input representation. Nếu preprocessing nằm ngoài mô hình, hệ thống phải version và kiểm tra cả hai schema; điều này dễ gây lệch giữa train và serving.

### 1.3. Hợp đồng phải được chia sẻ

Feature contract cần được dùng bởi:

- Quy trình tạo dữ liệu huấn luyện.
- Notebook hoặc job huấn luyện.
- Pipeline validation và test.
- Batch inference.
- API inference.
- Monitoring và logging.
- Quy trình kiểm thử và rollback.

Nếu mỗi thành phần tự định nghĩa tên cột, đơn vị và encoding, chúng có thể dần khác nhau dù vẫn chạy thành công. Hãy coi contract là một artifact có version, được review cùng model.

## 2. Giữ đúng tên và thứ tự cột

### 2.1. Vì sao thứ tự cột có thể làm hỏng dự đoán?

Nhiều estimator học từ ma trận số \(X\), trong đó cột \(j\) luôn đại diện cho đặc trưng \(j\) trong lúc fit. Khi inference, estimator không thể tự biết cột đã bị đổi ý nghĩa nếu chỉ nhận một mảng NumPy.

Giả sử mô hình được huấn luyện với:

\[
X_{\text{train}}=[\text{tenure\_months},\text{monthly\_fee}].
\]

Nhưng serving gửi:

\[
X_{\text{serve}}=[\text{monthly\_fee},\text{tenure\_months}].
\]

Hai ma trận có cùng số cột và cùng kiểu số, nên có thể không phát sinh exception. Tuy nhiên, hệ số hoặc cây quyết định sẽ áp dụng lên sai đặc trưng. Đây là lỗi nguy hiểm vì đầu ra có vẻ hợp lệ nhưng ý nghĩa không còn đúng.

### 2.2. Dùng tên cột làm nguồn chuẩn

Với dữ liệu bảng, nên giữ dữ liệu ở dạng DataFrame càng lâu càng tốt và xác định một danh sách thứ tự chuẩn:

~~~python
FEATURE_ORDER = [
    "tenure_months",
    "monthly_fee",
    "contract_type",
    "region",
]
~~~

Trước khi dự đoán, kiểm tra cột thiếu, cột thừa và cột trùng tên; sau đó sắp xếp theo `FEATURE_ORDER`. Không chỉ gọi `reindex` một cách mù quáng vì thao tác đó có thể tạo cột thiếu với giá trị NaN và bỏ qua cột ngoài hợp đồng.

~~~python
def order_feature_columns(frame):
    if not frame.columns.is_unique:
        raise ValueError("Duplicate feature column names")

    missing = sorted(set(FEATURE_ORDER) - set(frame.columns))
    unexpected = sorted(set(frame.columns) - set(FEATURE_ORDER))

    if missing:
        raise ValueError(f"Missing required features: {missing}")
    if unexpected:
        raise ValueError(f"Unexpected features: {unexpected}")

    return frame.loc[:, FEATURE_ORDER].copy()
~~~

Hàm trên kiểm tra schema trước khi sắp xếp. Khi contract cho phép metadata phụ như request ID hoặc timestamp nhận request, hãy tách metadata khỏi feature payload ở tầng API; không âm thầm trộn chúng vào ma trận đầu vào.

### 2.3. DataFrame và NumPy array

DataFrame giữ tên cột nên có thể kiểm tra và sắp xếp theo tên. NumPy array chỉ giữ vị trí; sau khi chuyển sang array, tên cột không còn đi kèm.

Với array, thứ tự cột phải được bảo đảm bằng contract ở mọi bước và cần kiểm tra shape. Nếu có thể, truyền DataFrame có tên cột vào pipeline. Với mô hình hoặc runtime chỉ nhận array, hãy tạo array sau khi đã validate và sắp xếp theo danh sách chuẩn.

### 2.4. Không dùng thứ tự ngẫu nhiên từ nguồn

Không lấy thứ tự cột từ:

- Thứ tự key của một payload không được contract hóa.
- Kết quả `SELECT *` khi schema bảng có thể thay đổi.
- Thứ tự cột do thao tác join hoặc concat không được kiểm tra.
- Danh sách cột được tạo từ set hoặc cấu trúc không bảo đảm thứ tự.

Luôn xác định danh sách cột một cách tường minh, lưu version và kiểm tra ở cả train lẫn serving.

## 3. Kiểu dữ liệu, đơn vị và ý nghĩa giá trị

### 3.1. Kiểu dữ liệu không chỉ là chi tiết kỹ thuật

Một cột có thể bị đổi từ:

- Integer sang float do xuất hiện missing value.
- Numeric sang string do dữ liệu có dấu phân cách hoặc ký hiệu tiền tệ.
- Boolean sang integer 0/1.
- Timestamp local sang UTC.
- Category sang mã số ordinal.

Một số chuyển đổi có thể hợp lệ nếu được quy định trong contract; một số chuyển đổi làm thay đổi ý nghĩa dữ liệu. Không tự động ép kiểu để “làm cho pipeline chạy” mà không kiểm tra quy tắc.

### 3.2. Đơn vị đo phải nhất quán

Ví dụ, `monthly_fee` có thể được gửi theo VND, nghìn VND hoặc USD. Tất cả đều có thể là số dương, nhưng mô hình đã học trên một đơn vị cụ thể.

Contract nên ghi:

- Đơn vị chuẩn.
- Nguồn chuyển đổi và tỷ giá/thời điểm nếu có.
- Quy tắc làm tròn.
- Miền giá trị hợp lệ.
- Cách xử lý giá trị ngoài miền.

Nếu thay đơn vị hoặc định nghĩa một feature, cần tạo schema version mới và đánh giá lại mô hình.

### 3.3. Thời gian và múi giờ

Với feature thời gian, cần quy định:

- Định dạng đầu vào.
- Múi giờ chuẩn, thường chuẩn hóa về UTC.
- Cách xử lý timestamp không có timezone.
- Mốc thời gian tham chiếu và cách tính tuổi dữ liệu.
- Quy tắc tránh dùng dữ liệu tương lai so với thời điểm dự đoán.

Ví dụ, `last_payment_days_ago` phải được tính theo cùng timezone và cùng timestamp cutoff trong train và serving. Nếu batch job tính theo UTC nhưng API dùng giờ địa phương, giá trị có thể lệch quanh ranh giới ngày.

### 3.4. Miền giá trị và kiểm tra bất thường

Kiểm tra kiểu dữ liệu chưa đủ. `tenure_months=-12` vẫn có thể là số hợp lệ về mặt dtype nhưng sai về nghiệp vụ. Có thể định nghĩa:

| Feature | Điều kiện hợp lệ | Hành động khi vi phạm |
| --- | --- | --- |
| `tenure_months` | Giá trị từ 0 trở lên | Từ chối hoặc đưa vào luồng kiểm tra dữ liệu. |
| `monthly_fee` | Giá trị hữu hạn, không âm, đúng đơn vị | Từ chối giá trị âm/inf; kiểm tra giá trị cực lớn. |
| `contract_type` | Thuộc danh mục hoặc được ghi nhận là category mới | Theo chính sách unknown category. |
| `region` | Mã vùng hợp lệ theo danh mục | Từ chối mã sai định dạng; log mã mới hợp lệ. |

Ngưỡng nghiệp vụ cần được xác định từ miền dữ liệu, không đặt tùy tiện chỉ để loại bỏ các quan sát hiếm.

## 4. Quy tắc mã hóa biến phân loại

### 4.1. One-Hot Encoding

One-Hot Encoding tạo một cột nhị phân cho từng category được học. Ví dụ, `contract_type` có ba category trong tập train:

| contract_type | monthly | annual | two_year |
| --- | ---: | ---: | ---: |
| monthly | 1 | 0 | 0 |
| annual | 0 | 1 | 0 |
| two_year | 0 | 0 | 1 |

Encoder phải được fit trên training data và được lưu cùng model pipeline. Khi inference, dùng chính encoder đã fit; không fit encoder mới trên batch serving vì số lượng category và thứ tự cột one-hot có thể khác.

### 4.2. Category chưa từng xuất hiện

Một category mới có thể xuất hiện sau triển khai, ví dụ loại hợp đồng `flexible`. Cần có chính sách rõ:

- Reject: từ chối request nếu category ngoài danh mục.
- Map to explicit unknown: chuyển về một category `__UNKNOWN__` đã được chuẩn bị và huấn luyện từ trước.
- Ignore unknown: dùng `OneHotEncoder(handle_unknown="ignore")`; các cột one-hot đã học đều bằng 0 cho category lạ ở feature đó, đồng thời phải log/monitor tỷ lệ unknown.
- Update schema/model: bổ sung category, huấn luyện hoặc kiểm định lại và phát hành version mới.

`handle_unknown="ignore"` tránh lỗi runtime nhưng không có nghĩa mô hình đã học ý nghĩa category mới. Vector toàn số 0 có thể không đại diện cho một nhóm nghiệp vụ hợp lệ; phải xem đó là fallback kỹ thuật và theo dõi.

### 4.3. Không mã hóa category bằng số tùy tiện

Nếu gán `monthly=0`, `annual=1`, `two_year=2`, mô hình có thể hiểu rằng các category có thứ tự và khoảng cách số học. Điều này không đúng nếu loại hợp đồng chỉ là nhãn danh nghĩa.

Ordinal Encoding chỉ phù hợp khi có thứ tự thực sự và thứ tự đó được định nghĩa rõ, ví dụ mức độ `low < medium < high`. Với category danh nghĩa, dùng One-Hot Encoding hoặc phương pháp phù hợp khác.

### 4.4. Chuẩn hóa category

Các giá trị `"North"`, `"north"` và `" NORTH "` có thể là cùng một category về nghiệp vụ nhưng khác chuỗi. Contract phải quy định:

- Quy tắc trim khoảng trắng.
- Quy tắc chữ hoa/chữ thường.
- Unicode normalization nếu dữ liệu đa ngôn ngữ.
- Alias và mapping mã cũ sang mã chuẩn.
- Giá trị rỗng có phải missing hay category hợp lệ.

Áp dụng cùng một bước chuẩn hóa ở train và serving. Không tạo mapping riêng trong API mà không version cùng pipeline.

## 5. Missing value và giá trị không hợp lệ

### 5.1. Missing không đồng nghĩa với zero

Các giá trị sau có ý nghĩa khác nhau:

- `0`: giá trị đo được bằng không.
- `NaN`/null: không có dữ liệu.
- `-1`: có thể là giá trị thật hoặc mã sentinel do nguồn quy định.
- Chuỗi rỗng: có thể là missing hoặc một category.

Không tự động thay tất cả missing bằng 0. Contract phải nói rõ missing representation và chính sách xử lý cho từng feature.

### 5.2. Imputation phải học từ training data

Với numeric feature, có thể dùng median imputation; với categorical feature, có thể dùng most-frequent hoặc một category missing riêng. Tham số imputer phải được fit trên training partition rồi lưu trong pipeline.

Không tính median từ toàn bộ dataset gồm cả validation/test trước khi đánh giá. Trong triển khai, không tính lại median từ từng request hoặc batch nhỏ; hãy dùng giá trị đã fit và đóng gói cùng model version.

### 5.3. Phân biệt missing, unknown và invalid

Ba trạng thái này cần xử lý riêng:

- Missing: trường được phép vắng hoặc có giá trị null.
- Unknown: giá trị có kiểu hợp lệ nhưng chưa nằm trong danh mục đã học.
- Invalid: sai kiểu, sai định dạng hoặc vi phạm ràng buộc miền.

Ví dụ, `region=null` có thể được impute theo chính sách; `region="central-new"` có thể là category mới hợp lệ nhưng cần monitor; `region=12345` có thể sai kiểu và phải reject.

### 5.4. Inf, NaN và numeric string

Numeric string như `"120.5"` không tự động tương đương float `120.5`. Có thể parse chuỗi ở lớp ingestion nếu contract cho phép định dạng đó, nhưng cần quy định decimal separator, thousand separator và locale. Nếu API contract yêu cầu JSON number, hãy từ chối string để phát hiện lỗi upstream.

Giá trị `+inf` và `-inf` thường không hợp lệ cho feature numeric; kiểm tra riêng thay vì chỉ dựa vào dtype. Missing `NaN` chỉ được chấp nhận nếu pipeline có chính sách imputation tương ứng.

## 6. Dùng cùng preprocessing trong train và inference

### 6.1. Đóng gói preprocessing cùng estimator

Một cách an toàn là đặt imputer, scaler, encoder và estimator trong cùng một `Pipeline`. Khi fit, các bước preprocessing học tham số từ dữ liệu train. Khi gọi predict, chính các bước đã fit được áp dụng theo đúng thứ tự.

Với dữ liệu hỗn hợp:

\[
\text{Raw features}
\rightarrow \text{Imputation}
\rightarrow \text{Scaling/Encoding}
\rightarrow \text{Estimator}.
\]

`ColumnTransformer` cho phép chọn nhóm cột theo tên và áp dụng pipeline riêng cho numeric và categorical. Điều này giảm nguy cơ tự xử lý cột khác nhau giữa notebook huấn luyện và API serving.

### 6.2. Ví dụ pipeline

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = ["tenure_months", "monthly_fee"]
CATEGORICAL_FEATURES = ["contract_type", "region"]
FEATURE_ORDER = NUMERIC_FEATURES + CATEGORICAL_FEATURES

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(
        handle_unknown="ignore",
        sparse_output=True,
    )),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", numeric_pipeline, NUMERIC_FEATURES),
        ("categorical", categorical_pipeline, CATEGORICAL_FEATURES),
    ],
    remainder="drop",
)

model_pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])
~~~

Ví dụ dùng `sparse_output=True` trong scikit-learn từ phiên bản 1.2 trở lên; phiên bản cũ dùng tham số `sparse`. Phải lưu phiên bản thư viện và dùng đúng environment khi tải artifact.

Một feature bắt buộc không có bất kỳ giá trị quan sát nào trong tập train cần được xử lý trước khi fit. Không để imputer tự loại cột hoặc tạo đầu vào khác số chiều ngoài dự kiến; hãy xác minh nguồn dữ liệu, bổ sung dữ liệu hoặc định nghĩa rõ cách giữ feature rỗng theo phiên bản thư viện đã khóa.

### 6.3. Fit trên dữ liệu train

Hàm `validate_and_order_features` ở mục 7.2 thực hiện cả kiểm tra cấu trúc lẫn kiểu dữ liệu. Sau khi định nghĩa hàm đó, dùng nó để chuẩn hóa dữ liệu train:

~~~python
X_train_checked = validate_and_order_features(X_train)
model_pipeline.fit(X_train_checked, y_train)
~~~

Không fit imputer, scaler hoặc encoder trên toàn bộ dữ liệu trước khi cross-validation. Trong cross-validation, đặt toàn bộ pipeline bên trong estimator được truyền cho cross-validation để mỗi fold fit preprocessing chỉ trên fold train.

### 6.4. Inference dùng đúng pipeline đã fit

Tại serving, gọi cùng hàm `validate_and_order_features` đã dùng cho dữ liệu train:

~~~python
X_request = validate_and_order_features(request_frame)
probabilities = model_pipeline.predict_proba(X_request)
~~~

Serving không gọi fit, fit_transform hoặc tạo encoder mới. Nó chỉ validate raw features, sắp xếp theo contract và gọi phương thức dự đoán của pipeline đã fit.

## 7. Kiểm tra schema và kiểu dữ liệu ở serving

### 7.1. Validate trước khi gọi model

Schema validation nên diễn ra ở ranh giới API hoặc batch job, trước khi pipeline nhận dữ liệu. Việc kiểm tra gồm:

- Tên cột và tính duy nhất của tên.
- Cột bắt buộc và cột ngoài hợp đồng.
- Kiểu dữ liệu của từng cột.
- Miền giá trị, đơn vị và giá trị vô hạn.
- Chính sách missing.
- Category mới hoặc category sai định dạng.

Không tự động chuyển một chuỗi bất kỳ sang số chỉ vì nó có thể parse được. Nếu contract cho phép parse, hãy định nghĩa rõ định dạng và thực hiện ở ingestion layer trước validation.

### 7.2. Ví dụ kiểm tra kiểu dữ liệu

~~~python
import numpy as np
import pandas as pd

NUMERIC_FEATURES = ["tenure_months", "monthly_fee"]
CATEGORICAL_FEATURES = ["contract_type", "region"]
FEATURE_ORDER = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def validate_and_order_features(frame):
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Expected a pandas DataFrame")
    if not frame.columns.is_unique:
        raise ValueError("Duplicate feature column names")

    missing = sorted(set(FEATURE_ORDER) - set(frame.columns))
    unexpected = sorted(set(frame.columns) - set(FEATURE_ORDER))
    if missing or unexpected:
        raise ValueError(
            f"Schema mismatch: missing={missing}, unexpected={unexpected}"
        )

    checked = frame.loc[:, FEATURE_ORDER].copy()

    for column in NUMERIC_FEATURES:
        if (
            not pd.api.types.is_numeric_dtype(checked[column])
            or pd.api.types.is_bool_dtype(checked[column])
        ):
            raise TypeError(f"{column} must be numeric, not boolean/string")

        checked[column] = checked[column].astype(float)
        observed = checked[column].dropna().to_numpy(dtype=float)
        if not np.isfinite(observed).all():
            raise ValueError(f"{column} contains infinity")

    for column in CATEGORICAL_FEATURES:
        checked[column] = checked[column].astype(object)
        checked[column] = checked[column].where(
            checked[column].notna(),
            np.nan,
        )
        observed = checked[column].dropna()
        if not observed.map(lambda value: isinstance(value, str)).all():
            raise TypeError(f"{column} must contain strings or null")

    return checked
~~~

Hàm kiểm tra chấp nhận missing value để pipeline impute, nhưng từ chối numeric string, boolean trong cột số, infinity và category không phải chuỗi. Các kiểm tra miền nghiệp vụ như phí âm hoặc số tháng âm nên được thêm theo contract cụ thể.

### 7.3. Theo dõi category chưa từng thấy

Sau khi fit pipeline, có thể lấy danh sách category đã học từ encoder để đếm unknown category trong batch mới:

~~~python
def count_unknown_categories(frame, fitted_pipeline):
    categorical_pipeline = (
        fitted_pipeline
        .named_steps["preprocess"]
        .named_transformers_["categorical"]
    )
    encoder = categorical_pipeline.named_steps["onehot"]
    known_by_feature = dict(
        zip(CATEGORICAL_FEATURES, encoder.categories_)
    )

    counts = {}
    for column, known_values in known_by_feature.items():
        observed = frame[column].dropna()
        counts[column] = int((~observed.isin(known_values)).sum())
    return counts
~~~

Nếu dùng `handle_unknown="ignore"`, unknown category không làm encoder báo lỗi nhưng cần được đếm và theo dõi. Nếu tỷ lệ unknown tăng, có thể nguồn dữ liệu đã đổi danh mục hoặc contract đã lỗi thời. Không tự thêm category vào encoder đã fit; hãy đánh giá và phát hành model/schema version mới.

### 7.4. Kiểm tra miền giá trị

Sau khi kiểm tra dtype, thêm các ràng buộc nghiệp vụ:

~~~python
def validate_business_ranges(frame):
    if (frame["tenure_months"].dropna() < 0).any():
        raise ValueError("tenure_months cannot be negative")
    if (frame["monthly_fee"].dropna() < 0).any():
        raise ValueError("monthly_fee cannot be negative")
~~~

Các giới hạn trên chỉ là ví dụ cho miền dữ liệu này. Với dữ liệu thực, cần xác định rõ hành vi cho giá trị ngoài miền: reject, quarantine, cảnh báo hay xử lý theo một quy tắc đã được phê duyệt. Không âm thầm clip giá trị vì clipping làm thay đổi đầu vào và có thể che giấu lỗi nguồn.

## 8. Ví dụ end-to-end: train, validate và predict

### 8.1. Huấn luyện pipeline

Đoạn mã sau ghép feature contract với preprocessing và estimator. Giả định `X_train` là DataFrame đã được tách đúng khỏi validation/test, và `y_train` là nhãn tương ứng.

~~~python
X_train_checked = validate_and_order_features(X_train)
validate_business_ranges(X_train_checked)

model_pipeline.fit(X_train_checked, y_train)
~~~

Trong cross-validation, `model_pipeline` phải được clone và fit lại trong mỗi fold. Không fit preprocessing một lần trên toàn bộ dữ liệu rồi mới chia fold, vì thống kê imputation/scaling/encoding sẽ nhìn thấy dữ liệu validation.

### 8.2. Tạo request và dự đoán

~~~python
request_payload = {
    "schema_version": "churn-features-v3",
    "features": {
        "tenure_months": 14,
        "monthly_fee": 39.9,
        "contract_type": "monthly",
        "region": "south",
    },
}

if request_payload["schema_version"] != "churn-features-v3":
    raise ValueError("Unsupported feature schema version")

request_frame = pd.DataFrame([request_payload["features"]])
X_request = validate_and_order_features(request_frame)
validate_business_ranges(X_request)

unknown_counts = count_unknown_categories(X_request, model_pipeline)
probabilities = model_pipeline.predict_proba(X_request)
positive_index = list(model_pipeline.classes_).index(1)
churn_probability = float(probabilities[0, positive_index])

print("Unknown categories:", unknown_counts)
print("Churn probability:", churn_probability)
~~~

`positive_index` được tìm từ `classes_` thay vì giả định xác suất lớp dương luôn ở cột số 1. Điều này giúp tránh nhầm khi label mapping thay đổi. Trong API thật, response nên kèm model version và schema version để truy vết.

### 8.3. Kiểm tra bất biến khi đổi thứ tự cột

Nếu hai DataFrame có cùng dữ liệu nhưng thứ tự cột khác nhau, hàm canonicalize phải đưa chúng về cùng thứ tự và dự đoán phải giống nhau:

~~~python
reordered_frame = request_frame[
    ["region", "contract_type", "monthly_fee", "tenure_months"]
]

X_a = validate_and_order_features(request_frame)
X_b = validate_and_order_features(reordered_frame)

assert list(X_a.columns) == FEATURE_ORDER
assert list(X_b.columns) == FEATURE_ORDER
assert np.allclose(
    model_pipeline.predict_proba(X_a),
    model_pipeline.predict_proba(X_b),
)
~~~

Kiểm tra này chứng minh bước canonicalize không phụ thuộc thứ tự cột request. Nó không chứng minh contract đúng về mặt nghiệp vụ; cần thêm test cho đơn vị, category và miền giá trị.

### 8.4. Lưu pipeline cùng contract metadata

~~~python
import json
import joblib
from pathlib import Path

artifact_dir = Path("artifacts/churn-model-v3")
artifact_dir.mkdir(parents=True, exist_ok=True)

joblib.dump(model_pipeline, artifact_dir / "pipeline.joblib")

contract = {
    "schema_version": "churn-features-v3",
    "model_version": "churn-model-v3",
    "feature_order": FEATURE_ORDER,
    "numeric_features": NUMERIC_FEATURES,
    "categorical_features": CATEGORICAL_FEATURES,
    "units": {
        "tenure_months": "month",
        "monthly_fee": "currency_unit_per_month",
    },
    "missing_policy": {
        "numeric": "median_imputer",
        "categorical": "most_frequent_imputer",
    },
    "unknown_category_policy": "ignore_and_monitor",
    "artifact": "pipeline.joblib",
}

(artifact_dir / "feature-contract.json").write_text(
    json.dumps(contract, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
~~~

Trong hệ thống thật, thay các nhãn version minh họa bằng version được quản lý trong registry. Artifact và contract phải được phát hành cùng nhau; không cập nhật một file contract dùng chung khiến model cũ vô tình nhận schema mới.

## 9. Versioning và thay đổi feature contract

### 9.1. Schema version phải gắn với model version

Một model artifact được huấn luyện với feature schema cụ thể. Khi triển khai, cần kiểm tra model version và schema version có tương thích hay không.

Ví dụ:

| Model version | Feature schema | Trạng thái |
| --- | --- | --- |
| `churn-model-v2` | `churn-features-v2` | Cặp artifact đã phát hành trước đó. |
| `churn-model-v3` | `churn-features-v3` | Cặp artifact mới sau khi thêm quy tắc chuẩn hóa vùng. |

Không tải model v2 rồi gắn contract v3 chỉ vì hai schema có vẻ gần giống. Model cũ có thể chưa được huấn luyện với feature mới hoặc encoding mới.

### 9.2. Thay đổi nào cần version mới?

Nên tạo schema version mới khi thay đổi:

- Tên hoặc ý nghĩa feature.
- Đơn vị đo hoặc cách tính feature.
- Kiểu dữ liệu hoặc quy tắc parse.
- Thứ tự cột trong giao diện nhận array.
- Danh mục category hoặc cách mã hóa.
- Chính sách missing/unknown.
- Cách tạo timestamp, timezone hoặc cutoff.
- Quy tắc chuẩn hóa, mapping alias hoặc clipping.

Một thay đổi chỉ sửa lỗi hiển thị hoặc mô tả tài liệu mà không thay đổi dữ liệu thực tế có thể không cần đổi model; tuy nhiên phải ghi nhận theo quy trình quản lý version.

### 9.3. Thêm cột không mặc nhiên tương thích ngược

Thêm một feature mới có thể làm thay đổi số chiều đầu vào. Model đã fit không biết cách sử dụng cột đó. Nếu contract cũ cho phép bỏ qua metadata, hãy tách metadata rõ ràng; không tự động bỏ qua feature mới.

Nếu cần duy trì model cũ trong khi nguồn dữ liệu đã thêm cột, adapter theo version có thể chọn đúng tập cột cũ. Adapter đó phải được kiểm thử và version cùng model. Không sửa contract của model cũ tại chỗ.

### 9.4. Phát hành schema và model như một cặp

Một release nên chứa:

- Model artifact đã fit.
- Feature contract đúng version.
- Preprocessing/encoder đã fit.
- Dependency/environment manifest.
- Test cases và expected outputs.
- Metadata về code/data version.

Khi rollback, phải quay lại cả model artifact lẫn contract tương ứng. Chỉ rollback file model mà giữ contract mới có thể tạo ra lỗi schema khó phát hiện.

## 10. API contract cho online inference

### 10.1. Request phải mô tả rõ feature payload

API nên định nghĩa request schema có tên trường, kiểu, đơn vị và quy tắc null. Ví dụ:

~~~json
{
  "schema_version": "churn-features-v3",
  "features": {
    "tenure_months": 14,
    "monthly_fee": 39.9,
    "contract_type": "monthly",
    "region": "south"
  }
}
~~~

Tên version giúp service từ chối request được tạo theo schema cũ hoặc mới không tương thích. Nếu chỉ có một version được hỗ trợ tại endpoint, service vẫn nên kiểm tra version thay vì bỏ qua trường này.

### 10.2. Response nên truy vết được model đã dùng

~~~json
{
  "prediction": {
    "churn_probability": 0.73,
    "predicted_label": 1
  },
  "model_version": "churn-model-v3",
  "schema_version": "churn-features-v3",
  "request_id": "req-20261215-00042"
}
~~~

Giá trị trong response chỉ minh họa định dạng, không phải kết quả của một lần chạy mô hình. Model version và schema version giúp log, dashboard và người dùng hỗ trợ có thể xác định chính xác phiên bản tạo dự đoán.

### 10.3. Xử lý lỗi schema

Không nên biến mọi lỗi validation thành một dự đoán mặc định. Cần phân loại lỗi:

- Thiếu feature bắt buộc: trả lỗi request không hợp lệ.
- Cột ngoài contract: từ chối hoặc chỉ xử lý qua adapter được version hóa.
- Sai kiểu dữ liệu: trả lỗi có tên field và kiểu mong đợi.
- Giá trị ngoài miền: từ chối hoặc đưa vào luồng kiểm tra theo chính sách.
- Unknown category: reject hoặc fallback đã được phê duyệt, đồng thời log metric.
- Schema version không hỗ trợ: trả lỗi tương thích và nêu version được chấp nhận.

Không trả stack trace hoặc thông tin nội bộ của model trong response công khai. Log nội bộ cần có request ID, loại lỗi và model/schema version nhưng tránh ghi payload chứa thông tin cá nhân.

## 11. Batch inference và online inference

### 11.1. Cùng một contract, khác cách vận hành

Batch inference đọc nhiều bản ghi từ file, warehouse hoặc stream đã gom lô. Online inference nhận request riêng lẻ qua API. Cả hai phải dùng cùng feature contract và pipeline đã fit.

Các khác biệt cần quản lý:

- Batch có thể phát hiện schema drift theo partition hoặc ngày chạy.
- Online cần latency thấp và lỗi validation rõ ràng theo request.
- Batch thường có thể quarantine một số dòng lỗi và tiếp tục xử lý phần còn lại.
- Online thường trả lỗi cho request sai schema, không để một request làm hỏng worker.

Không viết hai bộ preprocessing độc lập cho batch và online. Nếu buộc phải có adapter khác nhau, chúng phải gọi cùng quy tắc contract và được kiểm thử parity.

### 11.2. Thứ tự cột trong file batch

CSV có thể đổi thứ tự cột khi được xuất từ một query hoặc công cụ khác. Batch loader phải:

1. Đọc header.
2. Kiểm tra cột thiếu, thừa và trùng.
3. Validate dtype và miền giá trị.
4. Chọn/sắp xếp theo feature order của contract.
5. Gọi pipeline đã fit.
6. Ghi kết quả cùng model/schema version.

Không giả định file CSV luôn giữ nguyên thứ tự cột như lần export trước.

### 11.3. Tính nhất quán giữa hai đường phục vụ

Chọn một tập request đại diện, đưa cùng dữ liệu qua batch và online path, rồi so sánh:

- Feature vector sau canonicalization.
- Số lượng missing và unknown category.
- Output score và label.
- Model/schema version.

Nếu khác biệt vượt dung sai, cần tìm bước xử lý riêng giữa hai đường. Đây là một cách kiểm tra training-serving parity và batch-online parity.

## 12. Kiểm thử feature contract và preprocessing

### 12.1. Các nhóm kiểm thử

| Nhóm test | Điều cần xác minh |
| --- | --- |
| Schema test | Cột thiếu/thừa/trùng và schema version được phát hiện. |
| Dtype test | Numeric, categorical, boolean, timestamp đúng kiểu quy định. |
| Domain test | Giá trị âm, vô hạn hoặc ngoài miền được xử lý đúng. |
| Missing test | Null được chấp nhận hoặc từ chối theo chính sách. |
| Encoding test | Category known/unknown tạo đầu vào đúng quy tắc. |
| Column-order test | Hoán đổi thứ tự request không đổi dự đoán sau canonicalization. |
| Serialization test | Pipeline tải lại cho kết quả giống artifact trước khi lưu. |
| Parity test | Train, batch và online dùng cùng preprocessing. |

### 12.2. Test cột thiếu, thừa và kiểu sai

~~~python
import pandas as pd
import pytest


def test_rejects_missing_feature():
    frame = pd.DataFrame([{
        "tenure_months": 14,
        "monthly_fee": 39.9,
        "contract_type": "monthly",
    }])
    with pytest.raises(ValueError, match="Schema mismatch"):
        validate_and_order_features(frame)


def test_rejects_numeric_string():
    frame = pd.DataFrame([{
        "tenure_months": "14",
        "monthly_fee": 39.9,
        "contract_type": "monthly",
        "region": "south",
    }])
    with pytest.raises(TypeError):
        validate_and_order_features(frame)
~~~

### 12.3. Test round-trip sau serialization

~~~python
import joblib
import numpy as np

joblib.dump(model_pipeline, "pipeline-test.joblib")
loaded_pipeline = joblib.load("pipeline-test.joblib")

before = model_pipeline.predict_proba(X_request)
after = loaded_pipeline.predict_proba(X_request)

assert np.allclose(before, after, rtol=1e-10, atol=1e-12)
~~~

Round-trip test cần chạy trong environment tương thích với artifact. Chỉ tải artifact từ nguồn tin cậy vì các định dạng dựa trên pickle/joblib có thể thực thi mã khi deserialize. Trong production, dùng registry và quyền truy cập artifact có kiểm soát.

## 13. Monitoring schema drift và training-serving skew

### 13.1. Schema drift

Schema drift xảy ra khi cấu trúc hoặc quy tắc dữ liệu đầu vào thay đổi, ví dụ:

- Một cột bị đổi tên hoặc biến mất.
- Numeric feature chuyển thành string.
- Category mới xuất hiện với tỷ lệ tăng nhanh.
- Đơn vị đo thay đổi.
- Missing rate tăng bất thường.
- Một trường thời gian đổi timezone hoặc định dạng.

Schema validation có thể phát hiện các thay đổi cấu trúc trước khi dự đoán. Nhưng không phải mọi drift đều là lỗi schema: phân phối giá trị có thể thay đổi trong khi dtype và tên cột vẫn đúng.

### 13.2. Theo dõi feature distribution

Ở cấp feature, có thể theo dõi:

- Tỷ lệ missing.
- Tỷ lệ unknown category.
- Min, max, mean, median và quantile cho numeric.
- Tần suất category.
- Tỷ lệ giá trị ngoài miền.
- Phân phối theo thời gian, nguồn và nhóm.

Có thể dùng PSI, KS statistic hoặc metric drift phù hợp để so sánh phân phối serving với baseline train. Các ngưỡng cảnh báo cần được hiệu chỉnh theo đặc trưng và quy mô dữ liệu; một ngưỡng duy nhất không phù hợp với mọi cột.

### 13.3. Training-serving skew

Training-serving skew xảy ra khi feature được tính hoặc biến đổi khác nhau giữa train và serving, dù schema có vẻ giống nhau. Ví dụ:

- Train tính `tenure_months` theo ngày bắt đầu hợp đồng; serving tính theo ngày tạo tài khoản.
- Train dùng median imputation đã fit; serving thay missing bằng 0.
- Train chuẩn hóa category về chữ thường; serving giữ nguyên chữ hoa.
- Train tính feature tại cutoff thời gian; serving vô tình dùng sự kiện phát sinh sau cutoff.

Để phát hiện, so sánh thống kê feature sau cùng một bước canonicalization và kiểm thử cùng input qua đường train/serving. Nếu preprocessing nằm trong pipeline, lưu và tái sử dụng pipeline đó thay vì viết lại thủ công.

### 13.4. Theo dõi chất lượng dự đoán và nhãn trễ

Khi nhãn thật đến muộn, có thể theo dõi trước:

- Tỷ lệ request validation thất bại.
- Tỷ lệ unknown category và missing.
- Phân phối score/prediction.
- Latency và lỗi service.
- Tỷ lệ request theo schema/model version.

Khi nhãn đã có, bổ sung metric hiệu năng theo thời gian và nhóm. Phân biệt feature drift với concept drift: feature distribution thay đổi không nhất thiết đồng nghĩa quan hệ feature-label đã thay đổi, và ngược lại.

Không tự động retrain chỉ vì một chỉ số drift vượt ngưỡng. Trước hết cần xác minh thay đổi nguồn dữ liệu, lỗi pipeline, thay đổi nghiệp vụ và tác động đến hiệu năng.

## 14. Phát hành, canary và rollback

### 14.1. Kiểm tra trước phát hành

Trước khi đưa model/schema version mới vào serving:

1. Xác minh model artifact và feature contract có cùng version pair.
2. Kiểm tra đầy đủ tên, thứ tự, dtype, đơn vị và category.
3. Chạy unit test, integration test và golden test.
4. So sánh output trước/sau serialization.
5. Kiểm tra latency và tài nguyên với payload đại diện.
6. Xác minh unknown category và missing policy.
7. Chuẩn bị artifact/contract của phiên bản trước để rollback.

### 14.2. Canary hoặc shadow deployment

Với canary, một tỷ lệ nhỏ traffic được gửi đến model/schema version mới; theo dõi lỗi validation, latency, phân phối feature và output trước khi tăng traffic.

Với shadow deployment, request được gửi đến phiên bản mới để đo output nhưng kết quả chưa dùng để ra quyết định. Có thể so sánh output với phiên bản hiện tại mà không thay đổi trải nghiệm người dùng.

Trong cả hai cách, phải bảo đảm payload được chuyển đổi theo đúng contract của từng model version. Không gửi cùng một mảng số theo thứ tự cột khác nhau mà không có adapter được kiểm thử.

### 14.3. Rollback phải đi theo cặp

Nếu release mới có lỗi, rollback đồng thời:

- Model artifact.
- Feature contract.
- Encoder/imputer/scaler và các preprocessing artifact.
- Adapter hoặc API schema nếu có thay đổi.

Giữ lại model/schema version cũ và log lý do rollback. Không chỉnh sửa artifact đã phát hành tại chỗ; phát hành version mới nếu cần sửa.

## 15. Lỗi thường gặp

| Lỗi | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Dựa vào vị trí cột nhưng không kiểm tra thứ tự | Mô hình nhận sai ý nghĩa feature mà vẫn có thể dự đoán. | Dùng tên cột và canonical feature order. |
| Chỉ kiểm tra số lượng cột | Hai cột bị hoán đổi vẫn có cùng shape. | Kiểm tra tên, tính duy nhất và thứ tự. |
| Tự ép numeric string thành số | Locale hoặc định dạng có thể làm sai giá trị. | Quy định parser ở ingestion và validate kiểu. |
| Đổi đơn vị nhưng giữ nguyên tên feature | Giá trị có cùng dtype nhưng khác thang đo. | Ghi đơn vị trong contract và version khi thay đổi. |
| Fit encoder riêng ở serving | Thứ tự và số cột one-hot có thể khác train. | Lưu encoder đã fit trong pipeline. |
| Gán category danh nghĩa thành số thứ tự | Mô hình có thể hiểu nhầm quan hệ thứ tự/khoảng cách. | Dùng encoding phù hợp với ý nghĩa category. |
| Bỏ qua unknown category mà không monitor | Mô hình có thể nhận vector không đại diện cho category mới. | Chọn policy, đếm unknown và đánh giá lại khi cần. |
| Thay missing bằng 0 tùy tiện | Mất phân biệt giữa zero và không có dữ liệu. | Quy định missing riêng và dùng imputer đã fit. |
| Preprocess riêng cho batch và online | Training-serving skew. | Dùng cùng pipeline và contract, kiểm thử parity. |
| Cập nhật contract dùng chung nhưng giữ model cũ | Model và schema không còn tương thích. | Phát hành model/schema version pair. |
| Im lặng bỏ cột thừa | Lỗi upstream có thể bị che giấu. | Reject hoặc xử lý qua adapter có version. |
| Rollback model mà không rollback schema | Phiên bản cũ nhận cấu trúc mới. | Rollback đồng thời model, contract và preprocessing. |

## 16. Bài tập tự luyện

### Đề bài

**Bài 1 — Feature contract.** Nêu ít nhất sáu trường thông tin nên có trong feature contract ngoài tên cột.

**Bài 2 — Hoán đổi cột.** Vì sao mô hình nhận NumPy array có thể trả dự đoán mà không báo lỗi khi hai cột đầu vào bị hoán đổi?

**Bài 3 — DataFrame.** Viết các bước kiểm tra trước khi sắp xếp một DataFrame theo canonical feature order.

**Bài 4 — Đơn vị.** Mô hình được train với monthly fee theo nghìn VND, nhưng API gửi VND. Vì sao dtype validation không phát hiện được lỗi?

**Bài 5 — Category mới.** Phân biệt reject, explicit unknown và `handle_unknown="ignore"`. Nêu một giới hạn của cách ignore.

**Bài 6 — Ordinal encoding.** Vì sao không nên gán monthly=0, annual=1, two_year=2 nếu loại hợp đồng là category danh nghĩa?

**Bài 7 — Missing.** Phân biệt zero, null và sentinel -1. Vì sao imputer cần được fit trên training data?

**Bài 8 — Pipeline.** Nêu lợi ích khi đóng gói imputer, scaler, encoder và estimator trong cùng pipeline.

**Bài 9 — Versioning.** Khi đổi đơn vị của một feature hoặc thêm category mới, cần xử lý schema/model version ra sao?

**Bài 10 — Monitoring.** Nêu bốn chỉ số có thể theo dõi để phát hiện schema drift hoặc training-serving skew.

**Bài 11 — Testing.** Thiết kế một test chứng minh việc đổi thứ tự cột trong request không làm đổi dự đoán sau canonicalization.

**Bài 12 — Rollback.** Vì sao phải rollback model artifact và feature contract như một cặp?

### Gợi ý đối chiếu

1. Kiểu dữ liệu, đơn vị, miền giá trị, missing policy, category policy, thứ tự cột, schema version, feature definition và model compatibility.
2. Array chỉ giữ vị trí và số chiều; estimator không biết tên/ý nghĩa cột, nên shape vẫn hợp lệ dù feature bị đổi chỗ.
3. Kiểm tra DataFrame type, tên cột duy nhất, cột thiếu/thừa, dtype và miền giá trị; sau đó mới chọn theo danh sách chuẩn.
4. Cả hai đều là số hợp lệ. Cần kiểm tra đơn vị và quy tắc chuyển đổi, không chỉ dtype.
5. Reject từ chối category ngoài danh mục; explicit unknown map về category đã chuẩn bị/huấn luyện; ignore tạo vector one-hot toàn 0 cho feature đó. Ignore tránh exception nhưng không dạy mô hình ý nghĩa category mới.
6. Mã số tạo ra thứ tự và khoảng cách giả giữa các nhãn danh nghĩa; dùng One-Hot Encoding hoặc encoding phù hợp khác.
7. Zero là giá trị quan sát được; null là thiếu; -1 chỉ là missing nếu contract định nghĩa như vậy. Imputer phải học từ train để không rò rỉ validation/test và để serving dùng cùng thống kê.
8. Pipeline bảo đảm preprocessing được fit và áp dụng cùng thứ tự, có thể serialize cùng estimator và giảm nguy cơ train-serving skew.
9. Tạo schema version mới, đánh giá/huấn luyện model tương ứng, phát hành cặp model-contract và giữ adapter/rollback cho version cũ.
10. Missing rate, unknown-category rate, dtype/schema validation failures, feature distribution/PSI, out-of-range rate, prediction distribution và latency.
11. Tạo hai DataFrame cùng giá trị nhưng thứ tự cột khác nhau; canonicalize cả hai; kiểm tra feature order bằng nhau và `predict_proba` gần bằng nhau.
12. Model đã fit với preprocessing và schema cụ thể. Rollback một phần có thể khiến encoder hoặc thứ tự cột không tương thích với estimator.

## Ghi nhớ

- Feature contract quy định tên, thứ tự, kiểu, đơn vị, miền giá trị, missing policy và encoding.
- Luôn validate tên cột, cột thiếu/thừa và thứ tự trước khi chuyển dữ liệu thành array.
- Không để cùng một feature mang đơn vị hoặc ý nghĩa khác nhau giữa train và serving.
- Fit imputer, scaler và encoder trên training data; lưu chúng cùng estimator trong một pipeline.
- Category mới cần policy rõ ràng; `handle_unknown="ignore"` tránh lỗi nhưng không tự dạy mô hình category mới.
- Phân biệt missing, unknown và invalid; không thay missing bằng zero nếu contract không quy định.
- Gắn model version với schema version và phát hành/rollback chúng như một cặp.
- Theo dõi schema drift, unknown categories, missing rate, feature distribution và training-serving parity.
- Kiểm thử column order, dtype, domain, serialization và batch-online parity trước khi phát hành.
