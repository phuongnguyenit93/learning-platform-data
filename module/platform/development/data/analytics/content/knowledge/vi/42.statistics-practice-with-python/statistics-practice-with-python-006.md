# Dùng pipeline scikit-learn để tách bước học biến đổi khỏi dữ liệu đánh giá

> **Chương:** Thực hành thống kê với Python  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu học tập:** hiểu sự khác biệt giữa `fit`, `transform`, `fit_transform` và `predict`; phát hiện rò rỉ dữ liệu (*data leakage*) do tính median/mean, standardization, encoding, feature selection hoặc tuning trước khi chia dữ liệu; xây `Pipeline` kết hợp `ColumnTransformer` để mọi bước có tham số học được chỉ **fit** trên training fold; thực hiện chia dữ liệu theo thời gian, cross-validation có nguyên tắc, đánh giá holdout độc lập và đưa đúng pipeline đã học vào dự đoán dữ liệu mới; tự kiểm bằng bài tập và mã Python.

## 1. Tình huống: dự đoán ticket trễ SLA ngay khi khách gửi yêu cầu

Một nhóm vận hành muốn ước lượng **xác suất một ticket hỗ trợ vi phạm SLA 48 giờ** tại thời điểm ticket vừa được tạo. Điểm dự báo có thể giúp nhóm ưu tiên kiểm tra yêu cầu khó, nhưng phải dùng **chỉ những thuộc tính sẵn có lúc tạo ticket**, chẳng hạn:

- Số ticket đang mở trước thời điểm tạo (`open_cases_at_creation`);
- Số mục công việc dự kiến trong biểu mẫu ban đầu (`items_estimated_at_creation`);
- Kênh tiếp nhận (`channel_at_creation`);
- Mức ưu tiên ghi nhận tại lúc tạo (`priority_at_creation`).

Outcome `late_sla` chỉ biết chắc **sau quá trình xử lý và chốt kết quả SLA**. Các trường như `resolved_at`, `final_duration_minutes`, `final_status` hay số lượt escalation **sau khi ticket được tạo** không được đưa vào feature ở bài toán dự đoán **ngay tại lúc tạo**, dù chúng tương quan mạnh với nhãn.

### 1.1. Câu hỏi khó nhất thường nằm trước thuật toán

Một analyst có thể viết:

```python
# ANTI-PATTERN minh họa, KHÔNG áp dụng:
# Đã học median và standard deviation từ toàn bộ dữ liệu,
# bao gồm 6 ticket tương lai dùng để đánh giá.
X_all_imputed = X_all.fillna(X_all.median(numeric_only=True))
X_all_scaled = scaler.fit_transform(X_all_imputed)
X_train, X_test = train_test_split(X_all_scaled, test_size=0.25)
```

Thậm chí code còn chưa xử lý đúng categorical columns, lỗi **nguyên tắc** đã xuất hiện: `median` và `scaler` nhìn thấy phân phối của tập sẽ làm bài kiểm tra. Kết quả test có thể được làm thuận lợi hoặc bất lợi một cách không thực tế; điều quan trọng là **test không còn độc lập với quá trình xây model**.

**Vấn đề cần giải quyết:** giữ nguyên dữ liệu thô tới thời điểm chia, rồi mọi phép biến đổi có bước **học tham số từ dữ liệu** phải nằm **bên trong estimator/pipeline** và được fit lại chỉ trên phần train của từng lần validation.

### 1.2. Kết quả mong muốn

Đến cuối bài, người học sẽ biết:

1. Khai báo tập đặc trưng chỉ chứa thông tin có trước **prediction origin**.
2. Chia train/test đúng thời gian và giữ test chưa đụng tới khi chọn model.
3. Dùng `SimpleImputer`, `StandardScaler` và `OneHotEncoder` trong `ColumnTransformer`.
4. Dùng `Pipeline` để liên kết biến đổi với `LogisticRegression`.
5. Dùng `TimeSeriesSplit` và `GridSearchCV` mà không fit preprocessing trên validation fold.
6. Giải thích một biến unseen ở test được xử lý ra sao.
7. Kiểm logic bằng median học từ train, kích thước từng fold và phép đánh giá độc lập.
8. Phân biệt chống **preprocessing leakage** với chống **target leakage**, **group leakage** và **time leakage** — pipeline giải quyết phần đầu, nhưng không tự giải quyết toàn bộ.

## 2. Từ feature engineering đến “học một phép biến đổi”

### 2.1. Ba thao tác có ý nghĩa khác nhau

| Phương thức | Mục đích | Ví dụ | Có được dùng trên test để học tham số? |
|:--|:--|:--|:--|
| `fit(X_train)` | Học trạng thái biến đổi từ train. | Median, mean, standard deviation, danh sách category. | **Không**. |
| `transform(X_new)` | Áp trạng thái **đã học** để biến đổi dữ liệu mới. | Điền median train, chuẩn hóa theo mean/std train. | **Có**, nhưng chỉ áp; không học lại. |
| `fit_transform(X_train)` | Fit rồi transform **chính tập train**. | Chuẩn hóa tập train trước fit estimator. | Chỉ cho **train hiện tại**, không cho holdout. |
| `predict(X_new)` / `predict_proba(X_new)` | Dùng pipeline đã fit để tạo dự đoán. | Xác suất ticket trễ. | **Có**, với pipeline đã fit. |

Trong `Pipeline`, khi gọi `fit(X_train,y_train)`, scikit-learn chạy lần lượt `fit_transform` trên các bước biến đổi **trong train** rồi fit estimator cuối. Khi gọi `predict_proba(X_test)`, nó chạy **transform** với tham số đã học và sau đó predict; không fit lại những transformer này.

### 2.2. Biến đổi nào cần học, biến đổi nào chỉ tính theo từng hàng?

**Biến đổi học từ dữ liệu (*learned transforms*)**:

- Median/mean/mode dùng để điền missing;
- Mean/std của `StandardScaler`, median/IQR của `RobustScaler`;
- Category vocabulary của `OneHotEncoder`;
- Ngưỡng clipping/quantile, PCA components, feature selection scores;
- Target encoding với nhãn, learned vocab/embedding, supervised binning;
- Hyperparameters và feature list được chọn dựa trên validation results.

Các bước này phải được fit **chỉ trong training split/fold**; nếu có label thì còn phải tránh nhìn `y_test`.

**Biến đổi theo từng hàng, không phụ thuộc mẫu tổng** có thể về mặt toán học áp nhất quán trước split nếu thực sự không chứa thông tin tương lai, ví dụ `sqrt(x)` trên một feature không âm, đổi VND thành nghìn VND theo hệ số cố định hoặc trích ngày trong tuần từ timestamp lúc tạo. Tuy nhiên đóng chúng vào pipeline hoặc hàm tiền xử lý chung vẫn thường có lợi cho **tái lập và phục vụ mô hình**.

**Điểm phân biệt:** đưa code vào pipeline không làm một feature tương lai trở thành hợp lệ. `final_duration_minutes` vẫn là **target leakage**, dù encoder và scaler chỉ fit train.

### 2.3. Sơ đồ luồng đúng

```mermaid
flowchart TD
    A["Dữ liệu raw, timestamp, case IDs"] --> B["Chốt feature availability và label maturity"]
    B --> C["Chia train/holdout theo thời gian hoặc group"]
    C --> D["TRAIN thô"]
    C --> E["HOLDOUT thô — chưa dùng để chọn model"]
    D --> F["TimeSeriesSplit trên TRAIN"]
    F --> G["Mỗi fold: fit imputer/encoder/scaler trên fold-train"]
    G --> H["Áp transform lên fold-validation, chấm model"]
    H --> I["Chọn cấu hình, fit pipeline lên toàn TRAIN"]
    I --> J["Áp transform/predict lên HOLDOUT đúng một lượt đánh giá"]
    E --> J
    J --> K["Báo metrics, bias, uncertainty và quyết định tiếp"]
```

**Luồng sai** là lấy mọi hàng (kể cả test), chạy `fit_transform`, feature selection hoặc SMOTE, rồi mới chia; hoặc xem test nhiều lần để chọn hyperparameters.

## 3. Hợp đồng dữ liệu và kiểm thời điểm biết thông tin

### 3.1. Grain và đối tượng dự báo

Ví dụ là **dữ liệu giả định** gồm 24 ticket `T001–T024`, mỗi ticket tạo vào một ngày khác nhau từ **01/11 đến 24/11/2026**, timezone `Asia/Ho_Chi_Minh`.

| Trường | Ý nghĩa/đơn vị | Có tại lúc tạo? |
|:--|:--|:--|
| `ticket_id` | Khóa duy nhất của case. | Có, dùng quản trị, **không làm feature ID**. |
| `opened_at` | Thời điểm tạo ticket, dùng chia thời gian và audit. | Có, nhưng trong ví dụ dùng để split, **không tự đưa timestamp số vào model**. |
| `open_cases_at_creation` | Số ticket còn mở tại lúc tạo, không đếm ticket tương lai. | Có nếu lấy snapshot as-of đúng; có thể thiếu nguồn. |
| `items_estimated_at_creation` | Số mục được báo ban đầu. | Có; có thể thiếu vì form chưa khai báo. |
| `channel_at_creation` | `web`, `email`, `phone`; ở holdout có `partner_portal`. | Có. |
| `priority_at_creation` | `P1`/`P2`/`P3` ban đầu. | Có; **không** dùng ưu tiên cập nhật sau xử lý. |
| `late_sla` | 1 nếu vi phạm SLA 48 giờ theo policy được chốt; 0 nếu đạt. | **Không**; là nhãn đánh giá/học từ các case đã đủ theo dõi. |

Một dòng dữ liệu là **một ticket**, không phải một event chuyển trạng thái. Nhiều bình luận của cùng ticket không được join trực tiếp thành nhiều dòng training nếu không có tổng hợp đúng grain.

### 3.2. Train, holdout và tính hoàn chỉnh của nhãn

- **Train:** 18 ticket tạo ngày **01–18/11/2026**.
- **Holdout:** 6 ticket tạo ngày **19–24/11/2026**.
- **Evaluation as-of:** giả định **15/12/2026 00:00 giờ Việt Nam**, toàn bộ case đã chốt SLA theo cùng policy.
- **Prediction origin:** ngay khi từng ticket được tạo. Feature phải có `available_at≤opened_at`, không chỉ `event_at≤opened_at`.
- **Outcome:** `late_sla` được quan sát sau khi ticket đã đủ thời gian/đã kết thúc; **chỉ sử dụng để huấn luyện** trên train đã đủ nhãn, và đánh giá trên holdout đã đủ nhãn.

**Lưu ý quan trọng về phân tách theo thời gian:** nếu tại lúc đào tạo mô hình vào ngày 19/11 mà ticket train mở ngày 18/11 chưa đủ 48 giờ hoặc chưa chốt, **không được tự cho rằng nhãn đã có**. Bộ số minh họa chấm retrospective as-of 15/12, nhưng mô phỏng dự báo lịch sử nghiêm ngặt phải thêm **embargo/label-available timestamps** trước mỗi forecast origin hoặc chỉ train trên các nhãn thực sự đã biết lúc đó.

### 3.3. Không làm mất tính chất của train/test

Tổng 24 ticket có:

```text
18 train (01..18/11/2026):
  late_sla=1: 9.
  late_sla=0: 9.
  open_cases_at_creation missing: T015.
  items_estimated_at_creation missing: T018.
  channel chỉ gồm web, email, phone.

6 holdout (19..24/11/2026):
  late_sla=1: 3.
  late_sla=0: 3.
  open_cases_at_creation missing: T023.
  channel=partner_portal xuất hiện ở T020/T023,
  KHÔNG xuất hiện trong train.
  open_cases_at_creation=30 ở T022,
  cao hơn phạm vi 3..13 đã quan sát trong train.
```

Trường hợp **unseen category**, **missing test** và **out-of-range numeric test** được cố ý tạo ra để kiểm cách transformer áp dụng các tham số học từ train. Không “làm sạch” chúng bằng cách lén học tham số từ holdout.

## 4. Bộ số giả định đầy đủ để có thể tự dựng lại

### 4.1. Bảng 24 ticket

| Ticket | Ngày tạo 11/2026 | Open cases | Items estimated | Channel | Priority | `late_sla` |
|:--|--:|--:|--:|:--|:--|--:|
| T001 | 01 | **4** | **1** | web | P3 | 0 |
| T002 | 02 | **6** | **2** | email | P2 | 1 |
| T003 | 03 | **5** | **1** | web | P3 | 0 |
| T004 | 04 | **8** | **4** | phone | P1 | 1 |
| T005 | 05 | **7** | **2** | web | P2 | 0 |
| T006 | 06 | **9** | **3** | email | P1 | 1 |
| T007 | 07 | **3** | **1** | web | P3 | 0 |
| T008 | 08 | **4** | **2** | phone | P2 | 0 |
| T009 | 09 | **7** | **3** | email | P1 | 1 |
| T010 | 10 | **10** | **5** | web | P2 | 1 |
| T011 | 11 | **8** | **2** | phone | P3 | 0 |
| T012 | 12 | **6** | **3** | email | P2 | 1 |
| T013 | 13 | **12** | **4** | web | P1 | 0 |
| T014 | 14 | **11** | **5** | phone | P1 | 1 |
| T015 | 15 | **NA** | **1** | email | P3 | 0 |
| T016 | 16 | **9** | **4** | web | P2 | 1 |
| T017 | 17 | **13** | **6** | phone | P1 | 1 |
| T018 | 18 | **8** | **NA** | email | P3 | 0 |
| **T019** | **19** | **15** | **5** | web | P2 | 0 |
| **T020** | **20** | **2** | **1** | **partner_portal** | P1 | 1 |
| **T021** | **21** | **6** | **2** | phone | P1 | 1 |
| **T022** | **22** | **30** | **8** | email | P3 | 0 |
| **T023** | **23** | **NA** | **3** | **partner_portal** | P2 | 1 |
| **T024** | **24** | **14** | **1** | web | P2 | 0 |

**Chữ in đậm ở T019–T024 chỉ holdout**, không biểu thị nhãn tốt/xấu. Các nhãn được đặt giả định, không phải suy từ một công thức kinh doanh hoặc kết quả xử lý thật.

### 4.2. Học được gì nếu chỉ dùng train?

Với `SimpleImputer(strategy="median")` trên 18 ticket train:

```text
open_cases_at_creation:
  17 giá trị không NA.
  Sắp tăng:
  [3,4,4,5,6,6,7,7,8,8,8,9,9,10,11,12,13]
  Median train = phần tử thứ 9 = 8.

items_estimated_at_creation:
  17 giá trị không NA.
  Sắp tăng:
  [1,1,1,1,2,2,2,2,3,3,3,4,4,4,5,5,6]
  Median train = phần tử thứ 9 = 3.
```

Điền trong train:

```text
T015: open_cases = NA → 8.
T018: items_estimated = NA → 3.
```

Với holdout, **chỉ áp median đã học**:

```text
T023: open_cases = NA → 8 (median từ train).
T022: open_cases = 30 → giữ 30, KHÔNG
      thay bằng median chỉ vì ngoài phạm vi train.
T020/T023: channel=partner_portal →
      unseen trong bộ category đã học, cần policy encoder rõ.
```

`StandardScaler` sau khi train được impute có:

```text
open_cases: mean_train_after_impute = 7,666667.
            population std ≈ 2,687419.

items:      mean_train_after_impute = 2,888889.
            population std ≈ 1,486565.
```

Vì `StandardScaler` dùng độ lệch chuẩn population (`ddof=0`) cho thống kê fit thông thường, không được so nó với một phép tính tay `ddof=1` rồi coi là lỗi thư viện.

Ví dụ `open_cases=30` tại T022, nếu scale theo train:

\[
z=\frac{30-7,666667}{2,687419}\approx8,3103.
\]

Đây là **giá trị ngoại lệ về phân phối feature**, không phải lý do để fit lại scaler trên test. Sự thay đổi phân phối đầu vào cần được **monitor**, có thể thúc đẩy cải tiến mô hình trong chu kỳ tiếp theo.

## 5. Pipeline học được gì, và giữ gì từ lúc đào tạo đến suy luận?

### 5.1. Hai nhánh dữ liệu

Nhánh **numeric**:

```text
open_cases_at_creation
items_estimated_at_creation
        ↓
SimpleImputer(strategy="median")
        ↓
StandardScaler()
        ↓
Numeric matrix đã điền và chuẩn hóa
```

Nhánh **categorical**:

```text
channel_at_creation
priority_at_creation
        ↓
SimpleImputer(strategy="most_frequent")
        ↓
OneHotEncoder(handle_unknown="ignore")
        ↓
One-hot columns theo danh mục học từ TRAIN
```

`ColumnTransformer` ghép hai nhánh theo **cột nguồn đã chỉ định**, sau đó đưa vào `LogisticRegression` ở bước cuối của `Pipeline`.

### 5.2. Ý nghĩa của `handle_unknown="ignore"`

`partner_portal` **chỉ xuất hiện trên test**. Nếu `OneHotEncoder` dùng mặc định từ chối giá trị mới, `transform` có thể báo lỗi; `handle_unknown="ignore"` cho phép mã hóa một category chưa thấy thành **tất cả 0 ở phần one-hot dành cho trường đó**.

Điều này:

- Giúp pipeline **không crash** khi gặp category mới;
- **Không có nghĩa model đã học được hành vi của kênh mới**;
- Có thể đánh đồng nhiều category chưa thấy với nhau trong representation;
- Không được dùng làm lý do tự fit lại encoder với test rồi giữ nguyên model cũ.

Trong production có thể dùng **unknown/rare category policy** hoặc đóng băng vocabulary theo hợp đồng, kèm cảnh báo tỷ lệ unseen; các tham số tương thích scikit-learn nên được khóa theo phiên bản triển khai.

### 5.3. Dữ liệu không đổi, tham số học từ train khác nhau theo fold

Trong cross-validation:

- Fold 1 chỉ có **6 ticket train** → median, scaler mean, mode và category set học từ **6 ticket đó**.
- Fold 2 chỉ có **10 ticket train** → học lại từ 10 ticket.
- Fold 3 chỉ có **14 ticket train** → học lại từ 14 ticket.
- Fit cuối trên toàn bộ **18 ticket train** → median open-cases **8**, items **3** như trên.

Không được lấy median “chuẩn” của 18 train để điền cho cả fold1/fold2 khi đang chấm validation; **18 train là toàn bộ vùng development**, nhưng đối với mỗi fold, các hàng validation chính là “tương lai chưa nhìn thấy”.

### 5.4. Pipeline không tự giải quyết hết mọi dạng leakage

| Loại rò rỉ | Ví dụ | Cách chặn |
|:--|:--|:--|
| **Preprocessing leakage** | Điền median từ toàn bộ train+test trước split. | Imputer/scaler/encoder bên trong pipeline, fit trong fold. |
| **Validation leakage** | Imputer fit trên toàn bộ 18 train trước `TimeSeriesSplit`. | Để transformer trong pipeline truyền vào CV. |
| **Target leakage** | Dùng `resolved_at` để dự đoán vi phạm SLA tại lúc mở. | Feature availability contract, loại biến hậu nghiệm. |
| **Group leakage** | Các ticket cùng một khách hàng có mặt cả train và holdout, mang dấu hiệu riêng. | Group-aware split tùy target generalization. |
| **Temporal leakage** | Dùng nhãn ticket chưa hoàn tất hoặc aggregate “số ticket trễ cả ngày” ở 09:00. | Point-in-time joins, label-as-of, embargo/gap. |
| **Selection leakage** | Chọn các feature “p-value tốt nhất” bằng toàn bộ dữ liệu rồi CV. | Feature selection và tuning bên trong fold; holdout cuối untouched. |
| **Oversampling leakage** | SMOTE trên toàn bộ data rồi chia. | Resampling chỉ trong train folds qua pipeline chuyên dụng. |

**Quy tắc:** pipeline là một cơ chế rất hữu ích để cô lập **các bước học biến đổi**; người phân tích vẫn chịu trách nhiệm thiết kế đúng **thời điểm, đơn vị, phạm vi mẫu và mục tiêu sử dụng**.

## 6. Python: tạo dữ liệu 24 ticket, kiểm split và tính median thủ công

Phần code trong các mục 6–11 dùng các thư viện `pandas`, `numpy`, `scikit-learn` theo API hiện đại. **Không có file ngoài cần tải.** Mọi dữ liệu đều giả định. Đây là mã minh họa để người học tự chạy; **không thực thi mã bài học trong quy trình soạn tài liệu**.

### 6.1. Dựng toàn bộ dữ liệu thô

```python
import numpy as np
import pandas as pd

# Một tuple = một ticket theo thứ tự ngày 01..24/11/2026.
# ticket_id, open_cases, estimated_items, channel, priority, label.
records = [
    ("T001", 4,    1, "web",            "P3", 0),
    ("T002", 6,    2, "email",          "P2", 1),
    ("T003", 5,    1, "web",            "P3", 0),
    ("T004", 8,    4, "phone",          "P1", 1),
    ("T005", 7,    2, "web",            "P2", 0),
    ("T006", 9,    3, "email",          "P1", 1),
    ("T007", 3,    1, "web",            "P3", 0),
    ("T008", 4,    2, "phone",          "P2", 0),
    ("T009", 7,    3, "email",          "P1", 1),
    ("T010", 10,   5, "web",            "P2", 1),
    ("T011", 8,    2, "phone",          "P3", 0),
    ("T012", 6,    3, "email",          "P2", 1),
    ("T013", 12,   4, "web",            "P1", 0),
    ("T014", 11,   5, "phone",          "P1", 1),
    ("T015", None, 1, "email",          "P3", 0),
    ("T016", 9,    4, "web",            "P2", 1),
    ("T017", 13,   6, "phone",          "P1", 1),
    ("T018", 8, None, "email",          "P3", 0),
    ("T019", 15,   5, "web",            "P2", 0),
    ("T020", 2,    1, "partner_portal", "P1", 1),
    ("T021", 6,    2, "phone",          "P1", 1),
    ("T022", 30,   8, "email",          "P3", 0),
    ("T023", None, 3, "partner_portal", "P2", 1),
    ("T024", 14,   1, "web",            "P2", 0),
]

columns = [
    "ticket_id",
    "open_cases_at_creation",
    "items_estimated_at_creation",
    "channel_at_creation",
    "priority_at_creation",
    "late_sla",
]
data = pd.DataFrame(records, columns=columns)
data.insert(
    1,
    "opened_at",
    pd.date_range(
        "2026-11-01",
        periods=len(data),
        freq="D",
        tz="Asia/Ho_Chi_Minh",
    ),
)

assert len(data) == 24
assert data["ticket_id"].is_unique
assert data["opened_at"].is_monotonic_increasing
assert data["opened_at"].diff().dropna().eq(
    pd.Timedelta(days=1)
).all()
assert set(data["late_sla"].unique()) == {0, 1}
assert data["open_cases_at_creation"].isna().sum() == 2
assert data["items_estimated_at_creation"].isna().sum() == 1
print(data.to_string(index=False))
```

**Chỉ số `ticket_id` là khóa quản lý.** Không encode ID ticket như categorical feature vì mỗi ID gần như là duy nhất và có thể dẫn đến học ghi nhớ vô nghĩa; cũng không thêm `late_sla` vào danh sách feature vì đó là target.

### 6.2. Chia theo thời gian trước mọi phép biến đổi

```python
numeric_cols = [
    "open_cases_at_creation",
    "items_estimated_at_creation",
]
categorical_cols = [
    "channel_at_creation",
    "priority_at_creation",
]
feature_cols = numeric_cols + categorical_cols
target_col = "late_sla"

# Demo split: 18 ngày đầu development/train; 6 ngày sau test.
train_raw = data.iloc[:18].copy()
test_raw = data.iloc[18:].copy()
assert len(train_raw) == 18 and len(test_raw) == 6
assert train_raw["opened_at"].max() < test_raw["opened_at"].min()
assert train_raw["ticket_id"].is_unique
assert test_raw["ticket_id"].is_unique
assert set(train_raw["ticket_id"]).isdisjoint(
    set(test_raw["ticket_id"])
)

X_train = train_raw[feature_cols].copy()
y_train = train_raw[target_col].copy()
X_test = test_raw[feature_cols].copy()
y_test = test_raw[target_col].copy()

assert int(y_train.sum()) == 9
assert int(y_test.sum()) == 3
assert X_train["channel_at_creation"].isin(
    ["web", "email", "phone"]
).all()
assert "partner_portal" not in set(
    X_train["channel_at_creation"]
)
assert "partner_portal" in set(
    X_test["channel_at_creation"]
)
assert X_train[numeric_cols].isna().sum().tolist() == [1, 1]
assert X_test[numeric_cols].isna().sum().tolist() == [1, 0]
```

**Đánh giá có tính thời gian:** ngày 19–24/11 không tham gia học median, scaler, encoder, hệ số logistic hoặc chọn hyperparameters. Trong trường hợp dự báo các nhóm khách hàng chưa từng gặp, có thể thay đổi split theo group; xem mục 12.

### 6.3. Kiểm median từ train mà không fit trên test

```python
assert X_train["open_cases_at_creation"].median() == 8
assert X_train["items_estimated_at_creation"].median() == 3

train_open_filled = X_train["open_cases_at_creation"].fillna(8)
train_items_filled = X_train["items_estimated_at_creation"].fillna(3)

assert np.isclose(train_open_filled.mean(), 7 + 2/3)
assert np.isclose(train_items_filled.mean(), 26/9)
assert np.isclose(
    train_open_filled.std(ddof=0), np.sqrt(65/9)
)
assert np.isclose(
    train_items_filled.std(ddof=0),
    np.sqrt(179/81)
)
```

Các assert này giúp **kiểm số học**, nhưng **không được sử dụng hai Series đã fill để huấn luyện ngoài pipeline**. Mục đích là xác minh những thống kê mà một pipeline fit trên 18 train phải học được; trong cross-validation, median mỗi fold **có thể khác**.

## 7. Xây `ColumnTransformer` và `Pipeline` đúng cách

### 7.1. Khai báo từng nhánh và classifier

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

num_steps = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

cat_steps = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(
    transformers=[
        ("num", num_steps, numeric_cols),
        ("cat", cat_steps, categorical_cols),
    ],
    remainder="drop",
)

pipeline = Pipeline(steps=[
    ("preprocessor", preprocessor),
    ("classifier", LogisticRegression(
        max_iter=1000,
        random_state=19,
    )),
])

# Chưa gọi .fit ở bước khai báo. Constructor không học dữ liệu.
print(pipeline)
```

`ColumnTransformer` sẽ học và biến đổi **đúng các cột nguồn**, không dựa trên thứ tự ngẫu nhiên do merge hoặc mảng `numpy` sau một bước khác tạo ra. `remainder="drop"` giúp tránh vô tình đưa `ticket_id`, `late_sla` hoặc feature mới chưa kiểm **vào model** khi schema mở rộng.

**Phiên bản scikit-learn:** một số API thay đổi giữa các bản phát hành (ví dụ tham số xử lý sparse của `OneHotEncoder`). Trong ví dụ ta **không cấu hình `sparse_output`**, dùng giá trị mặc định và để `LogisticRegression` nhận đầu ra phù hợp từ `ColumnTransformer`. Khóa thư viện thực tế bằng manifest khi tái chạy/deploy.

### 7.2. Chỉ fit trên train; holdout chỉ transform/predict

```python
# Chỉ fit sau khi đã quyết định cách chấm CV/tuning.
# Đoạn này minh họa fit một cấu hình đã cố định.
pipeline.fit(X_train, y_train)

# Gọi predict/predict_proba sẽ tự chạy transform
# với median, scaler và category vocabulary đã học.
test_probability = pipeline.predict_proba(X_test)[:, 1]
test_label_at_05 = (
    test_probability >= 0.5
).astype(int)

assert test_probability.shape == (6,)
assert np.isfinite(test_probability).all()
assert np.all(
    (test_probability >= 0) & (test_probability <= 1)
)
assert test_label_at_05.shape == (6,)
assert set(np.unique(test_label_at_05)).issubset({0, 1})

# KHÔNG:
# preprocessor.fit_transform(X_test)
# num_steps.fit(X_test[numeric_cols])
# cat_steps.fit(X_test[categorical_cols])
# pipeline.fit(X_test, y_test)
```

Trong quy trình nghiêm ngặt, đoạn `fit` ở đây chỉ nên chạy **sau khi chọn cấu hình bằng CV trên train**, và tập holdout chỉ được chấm **một lần** trong vòng lựa chọn cuối. Ví dụ `LogisticRegression` cố định này là một lựa chọn trước đánh giá; không chọn lại model dựa trên test probability rồi tuyên bố hiệu quả out-of-sample.

### 7.3. Thanh tra tham số đã học: bằng chứng chống leakage

```python
fitted_pre = pipeline.named_steps["preprocessor"]
fitted_num = fitted_pre.named_transformers_["num"]
fitted_cat = fitted_pre.named_transformers_["cat"]

learned_medians = fitted_num.named_steps[
    "imputer"
].statistics_
assert np.allclose(learned_medians, [8.0, 3.0])

learned_means = fitted_num.named_steps["scaler"].mean_
learned_scales = fitted_num.named_steps["scaler"].scale_
assert np.allclose(
    learned_means,
    [23/3, 26/9],
    atol=1e-12,
)
assert np.allclose(
    learned_scales,
    [np.sqrt(65/9), np.sqrt(179/81)],
    atol=1e-12,
)

encoder = fitted_cat.named_steps["encoder"]
seen_channels = set(encoder.categories_[0])
assert seen_channels == {"web", "email", "phone"}
assert "partner_portal" not in seen_channels

# T020 và T023 thuộc holdout, cả hai có unseen channel.
test_cat_matrix = fitted_cat.transform(
    X_test[categorical_cols]
)
dense_cat = (
    test_cat_matrix.toarray()
    if hasattr(test_cat_matrix, "toarray")
    else np.asarray(test_cat_matrix)
)
n_channel_columns = len(encoder.categories_[0])
assert np.all(dense_cat[1, :n_channel_columns] == 0)
assert np.all(dense_cat[4, :n_channel_columns] == 0)

# T023 missing open_cases: scaler áp giá trị impute=8.
test_num_matrix = fitted_num.transform(X_test[numeric_cols])
assert np.isclose(
    test_num_matrix[4, 0],
    (8 - 23/3) / np.sqrt(65/9),
    atol=1e-12,
)

# T022 out-of-range open_cases=30 vẫn được transform,
# không tự cập nhật mean/std từ holdout.
assert np.isclose(
    test_num_matrix[3, 0],
    (30 - 23/3) / np.sqrt(65/9),
    atol=1e-12,
)
```

**Giải thích:** những giá trị `statistics_`, `mean_`, `scale_` và `categories_` là **trạng thái đã học trên train**. `T020/T023` không thêm `partner_portal` vào vocabulary; `T022` không kéo mean/std của train về phía 30.

### 7.4. Một phép kiểm bất biến quan trọng

Nếu cùng một pipeline đã fit dự đoán một ticket hai lần với dữ liệu **giống hệt** và model version không đổi, kết quả phải giống nhau (trong điều kiện inference deterministic). Trái lại, nếu ta gọi `fit` lại trên từng batch test, hai ticket giống nhau có thể nhận representation khác do thành phần batch — đó là dấu hiệu phục vụ mô hình sai quy tắc.

```python
ticket_example = X_test.iloc[[1]].copy()
p1 = pipeline.predict_proba(ticket_example)[:, 1]
p2 = pipeline.predict_proba(ticket_example)[:, 1]
assert np.allclose(p1, p2, atol=1e-12)
```

## 8. Cross-validation đúng cách: mọi fold phải tự fit biến đổi

### 8.1. Vì sao `fit_transform(X_train)` trước CV vẫn chưa đúng?

Một sai lầm khó phát hiện:

```python
# ANTI-PATTERN, KHÔNG CHẠY CHO CV THẬT:
# Imputer/scaler/encoder đã fit trên cả 18 train.
X_train_transformed_all = preprocessor.fit_transform(X_train)
# Sau đó CV classifier trên X_train_transformed_all
# => mỗi validation fold đã ảnh hưởng tham số biến đổi.
```

Đúng là **holdout 6 ticket vẫn chưa được nhìn thấy**, nhưng khi đánh giá validation theo `TimeSeriesSplit`, từng validation fold phải được đóng vai **dữ liệu mới**. Học thống kê biến đổi từ toàn bộ 18 train trước CV làm quá trình validation nhận thông tin của các ngày **sau thời điểm fold-train**.

### 8.2. `TimeSeriesSplit` với ba fold trên 18 ticket train

`TimeSeriesSplit` giữ thứ tự index đầu vào; yêu cầu dữ liệu được **sort theo thời gian trước**. Với `n_splits=3,test_size=4` trên 18 training rows:

| Fold | Vùng fit transformer + classifier | Vùng chỉ transform + chấm | Số hàng fit/val |
|:--|:--|:--|--:|
| **1** | T001–T006 (01–06/11) | T007–T010 (07–10/11) | **6 / 4** |
| **2** | T001–T010 (01–10/11) | T011–T014 (11–14/11) | **10 / 4** |
| **3** | T001–T014 (01–14/11) | T015–T018 (15–18/11) | **14 / 4** |

Các fold validation trong bộ giả định đều có **hai lớp 0 và 1**, nên có thể minh họa ROC-AUC. **Chúng rất nhỏ**, không thể xem CV score là ước lượng chắc chắn cho deployment.

Có thể kiểm bằng tay **median mà imputer cần học trong từng fold**:

| Vùng fit được phép nhìn thấy | Median `open_cases` | Median `items_estimated` |
|:--|--:|--:|
| Fold 1 — T001–T006, **6 hàng** | **6,5** | **2** |
| Fold 2 — T001–T010, **10 hàng** | **6,5** | **2** |
| Fold 3 — T001–T014, **14 hàng** | **7** | **2,5** |
| Fit cuối trên T001–T018, **18 hàng** | **8** | **3** |

Đây là bằng chứng cụ thể: **điền median=8/3 cho fold1 không tương đương với pipeline được fit đúng trên 6 hàng**. Trong fold3, validation chứa T015 thiếu backlog, nên phải điền **median=7 của 14 fold-train**, chứ không phải 8 học từ cả 18 training rows. Việc giữ preprocessing bên trong `Pipeline` để thư viện clone/refit là một phần của **đánh giá thống kê**, không chỉ là cách tổ chức code.

### 8.3. Code CV: truyền `Pipeline` nguyên khối vào hàm đánh giá

```python
from sklearn.model_selection import TimeSeriesSplit, cross_validate

cv = TimeSeriesSplit(n_splits=3, test_size=4)
fold_sizes = []
for train_idx, val_idx in cv.split(X_train):
    assert train_idx.max() < val_idx.min()
    assert set(y_train.iloc[train_idx].unique()) == {0, 1}
    assert set(y_train.iloc[val_idx].unique()) == {0, 1}
    fold_sizes.append((len(train_idx), len(val_idx)))
assert fold_sizes == [(6, 4), (10, 4), (14, 4)]

# CV sẽ clone pipeline cho từng fold:
# mỗi fold tự FIT median/mode/scale/categories/classifier.
cv_result = cross_validate(
    pipeline,
    X_train,
    y_train,
    cv=cv,
    scoring={
        "roc_auc": "roc_auc",
        "neg_brier": "neg_brier_score",
    },
    return_train_score=False,
    error_score="raise",
    n_jobs=1,
)
assert len(cv_result["test_roc_auc"]) == 3
assert len(cv_result["test_neg_brier"]) == 3
assert np.isfinite(cv_result["test_roc_auc"]).all()
assert np.isfinite(cv_result["test_neg_brier"]).all()

print("Fold AUC:", cv_result["test_roc_auc"])
print("Fold Brier:", -cv_result["test_neg_brier"])
```

**Đặc biệt:** `cross_validate` không tự sửa pipeline đã fit bên ngoài; nó **clone estimator**, fit trong từng fold rồi bỏ bản fit tạm sau đánh giá. Sau khi hoàn tất lựa chọn, cần fit **một pipeline cuối trên toàn bộ train** để phục vụ dự báo. Không tái sử dụng imputer/scaler từ “fold tốt nhất” cho toàn bộ train.

### 8.4. `gap` và tính chín của nhãn

Với outcome SLA 48 giờ, nếu ở đầu validation period có những train cases ngay sát ranh giới chưa chốt nhãn, cần:

- **Chỉ train trên nhãn available_at ≤ origin** cho từng fold (cách chính xác nhất);
- Hoặc dùng `gap`/embargo với độ dài đủ phù hợp nếu lịch và policy cho phép; đây là **xấp xỉ** theo hàng nếu dữ liệu theo ngày;
- Không để aggregate features của validation được tính từ toàn bộ kỳ tương lai.

Ví dụ:

```python
cv_gap = TimeSeriesSplit(
    n_splits=3,
    test_size=4,
    gap=2,
)
gap_sizes = [
    (len(tr), len(val), tr.max(), val.min())
    for tr, val in cv_gap.split(X_train)
]
assert gap_sizes == [
    (4, 4, 3, 6),
    (8, 4, 7, 10),
    (12, 4, 11, 14),
]
```

**Gap 2 hàng không tự chứng minh không leakage** nếu hai hàng cách nhau thời gian không đều, SLA kéo dài hơn 48 giờ hoặc label đến muộn. Cần có `label_finalized_at` và `feature_available_at` của dữ liệu thật.

## 9. Tuning bên trong train: `GridSearchCV` và quy tắc final holdout

### 9.1. Dùng tên bước để điều chỉnh tham số an toàn

`Pipeline` cho phép chỉ định tham số lồng bằng cú pháp `step__parameter`:

```python
from sklearn.model_selection import GridSearchCV
from sklearn.base import clone

# Nếu GridSearchCV là nhánh đánh giá đã chọn trước,
# KHÔNG lấy điểm holdout đã xem để chọn grid.
search = GridSearchCV(
    estimator=clone(pipeline),
    param_grid={
        "classifier__C": [0.1, 1.0, 10.0],
        "preprocessor__num__imputer__strategy": [
            "median", "mean"
        ],
    },
    cv=TimeSeriesSplit(n_splits=3, test_size=4),
    scoring="roc_auc",
    refit=True,
    n_jobs=1,
    error_score="raise",
)
search.fit(X_train, y_train)

print("Best params from TRAIN CV:", search.best_params_)
print("Best train-CV AUC:", search.best_score_)
best_pipeline = search.best_estimator_

# refit=True đã fit best_pipeline trên toàn bộ 18 train.
# Chỉ trong một đánh giá holdout chưa xem trước:
heldout_p = best_pipeline.predict_proba(X_test)[:, 1]
assert heldout_p.shape == (6,)
assert np.isfinite(heldout_p).all()
```

**Quan trọng với hai đoạn `pipeline.fit` và `search.fit` trong cùng tài liệu:** đây là **hai cách minh họa** (cấu hình cố định hoặc lựa chọn bằng train-CV). Trong thực hành, phải **chốt quy trình lựa chọn trước khi mở holdout**. Không chấm cả hai trên sáu test cases rồi chọn model có test score tốt hơn; làm vậy biến holdout thành validation và đánh giá cuối bị lạc quan.

### 9.2. Vì sao tham số imputer cũng phải được chọn trong CV?

Lựa chọn `median` hay `mean` dựa trên dữ liệu validation chính là một quyết định modeling. Nếu dùng sáu holdout cases để chọn loại imputation “tốt hơn”, ta đã **tune trên test** dù scaler/encoder vẫn được fit train.

`GridSearchCV` đưa cả hai lựa chọn vào **train-CV**:

- Với `strategy="median"`, imputer fit lại median của **fold-train**;
- Với `strategy="mean"`, imputer fit lại mean của **fold-train**;
- Fold-validation chỉ được transform, không tham gia tính median/mean;
- Sau khi chọn, `refit=True` học lại các transformer theo cấu hình thắng trên **toàn bộ 18 train**.

**Tránh hiểu sai:** tên `search.best_score_` là CV score trên training development, **không phải holdout performance**.

### 9.3. Nested cross-validation dùng khi nào?

Nếu cần ước lượng hiệu suất **của cả thủ tục lựa chọn hyperparameters** mà chưa có holdout dài hạn, dùng **nested CV**:

- Outer folds là vùng đánh giá chưa thấy, tốt nhất phù hợp thứ tự thời gian/group;
- Inner CV trên **outer train** chọn hyperparameters;
- Fit best estimator chỉ trên outer train và chấm outer validation;
- Tổng hợp outer-fold scores, sau đó mới có model cuối.

Không dùng outer validation để quyết định grid rồi vẫn công bố outer score cũ như một phép đo độc lập. Với 18 train nhỏ, nested CV có thể thiếu cả hai lớp/đủ lịch sử; cần nhiều dữ liệu hơn trước khi kỳ vọng kết luận đáng tin.

## 10. Chấm holdout đúng cách, và không nhầm metric với hiệu quả nhân quả

### 10.1. ROC-AUC, Brier và confusion matrix

`late_sla` là **nhãn nhị phân**. `predict_proba` xuất xác suất ước lượng, không phải một mức rủi ro đã chắc chắn được hiệu chuẩn. Hai metric mẫu:

- **ROC-AUC:** đánh giá thứ hạng của xác suất giữa positive/negative; cần cả hai lớp trên mẫu. **AUC=0,5** gần random ranking trong một số giả định, **AUC=1** là phân tách hoàn hảo trong mẫu.
- **Brier score:** mean `(p_i-y_i)^2`, càng nhỏ càng tốt cho probabilistic prediction; phụ thuộc calibration và khả năng phân biệt, không thay thế kiểm calibration đầy đủ.

Với ngưỡng `0,5`, confusion matrix gồm TP/FP/FN/TN. Nếu ưu tiên không bỏ sót ticket trễ, có thể chọn threshold thấp hơn **trong validation theo chi phí/recall**, nhưng không chỉnh threshold bằng holdout rồi công bố precision/recall trên chính holdout như kết quả cuối độc lập.

```python
from sklearn.metrics import (
    roc_auc_score,
    brier_score_loss,
    confusion_matrix,
    precision_score,
    recall_score,
)

# Ví dụ dùng PIPELINE CẤU HÌNH CỐ ĐỊNH đã fit trên train;
# không tự chọn lại model theo holdout.
proba = pipeline.predict_proba(X_test)[:, 1]
pred = (proba >= 0.5).astype(int)

auc_test = roc_auc_score(y_test, proba)
brier_test = brier_score_loss(y_test, proba)
cm = confusion_matrix(y_test, pred, labels=[0, 1])
tn, fp, fn, tp = cm.ravel()

assert len(proba) == len(y_test) == 6
assert np.isfinite([auc_test, brier_test]).all()
assert 0 <= auc_test <= 1
assert 0 <= brier_test <= 1
assert (tn + fp + fn + tp) == 6
assert (cm.sum(axis=0).sum()) == 6

print("Holdout AUC:", auc_test)
print("Holdout Brier:", brier_test)
print("TN,FP,FN,TP:", tn, fp, fn, tp)
print(
    "Precision:", precision_score(
        y_test, pred, zero_division=0
    ),
    "Recall:", recall_score(
        y_test, pred, zero_division=0
    ),
)
```

**Không có giá trị AUC/Brier cụ thể nào được khẳng định trước khi chạy code.** Bộ 24 ticket chỉ là dữ liệu mô phỏng để minh họa quy trình, không đủ để tuyên bố một mô hình dự đoán SLA tốt trên thực tế.

### 10.2. Hiệu chuẩn xác suất và quyết định vận hành

Nếu đầu ra là `p(late_sla=1)`, cần xem:

- **Calibration:** nhóm dự báo khoảng 0,7 có thật sự trễ khoảng 70% trong quần thể đủ lớn và tương tự không?
- **Discrimination:** AUC/PR-AUC hoặc recall ở mức capacity, theo tỷ lệ trễ và chi phí.
- **Threshold/capacity:** đội có thể ưu tiên kiểm bao nhiêu ticket mỗi ngày; recall@K có ý nghĩa không?
- **Hệ quả hành động:** ưu tiên xử lý dựa trên điểm có làm thay đổi outcome SLA? Khi triển khai, dự báo có thể ảnh hưởng cách xử lý, gây **feedback và distribution shift**.

Đánh giá dự báo chính xác **không chứng minh** một chính sách dựa trên dự báo sẽ cải thiện SLA. Muốn ước lượng tác động áp chính sách cần thiết kế quan sát/thử nghiệm và guardrails cho công bằng/chi phí, cùng theo dõi rollout.

### 10.3. Phân biệt statistical leakage với mục tiêu phân tích

Trong bài, các mô hình chỉ dùng thông tin lúc mở để **dự báo** nhãn trễ. Nếu câu hỏi kinh doanh khác là **phân tích nguyên nhân vì sao ticket trễ**, việc dùng `final_duration_minutes` trong một mô hình mô tả có thể được cho phép ở một mục tiêu khác, nhưng nó **không được phục vụ như dự báo tại creation**. Trước mọi phân tích, phải khóa mục tiêu “prediction vs explanation vs causal effect”, rồi mới chọn feature và validation contract.

## 11. Feature selection, PCA, target encoding và resampling phải sống trong đúng fold

### 11.1. Chọn feature bằng nhãn trước split là leakage rõ ràng

Giả sử có hàng trăm đặc trưng từ hành vi ban đầu và một analyst:

1. Tính hệ số tương quan giữa **tất cả 24 ticket** và `late_sla`;
2. Giữ 10 cột có tương quan lớn nhất;
3. Sau đó chia 18 train/6 test, chạy CV hoặc đánh giá;
4. Kết luận model có AUC tốt vì “feature selection khoa học”.

Quy trình này **đã dùng `y_test` để chọn feature** trước khi holdout được giữ kín. Dù estimator chỉ fit trên train, model selection đã học từ nhãn tương lai.

Đúng hơn: đặt bước lựa chọn feature sau `preprocessor` và trước classifier, rồi **fit cả pipeline trong mỗi CV fold**. Ví dụ cấu trúc:

```python
from sklearn.feature_selection import SelectKBest, f_classif

# Mã minh họa một cấu hình KHÁC, không thay pipeline chính.
# Chiều biến sau one-hot có thể thay đổi giữa folds.
pipeline_with_selection = Pipeline(steps=[
    ("preprocessor", preprocessor),
    ("select", SelectKBest(score_func=f_classif, k=4)),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Toàn bộ preprocessor/select/classifier được clone
# và fit riêng trong từng fold.
selection_cv = cross_validate(
    pipeline_with_selection,
    X_train,
    y_train,
    cv=TimeSeriesSplit(n_splits=3, test_size=4),
    scoring="roc_auc",
    error_score="raise",
)
assert len(selection_cv["test_score"]) == 3
```

**Lưu ý thống kê:** với fold đầu chỉ có 6 ticket, `f_classif`/feature selection có thể rất không ổn định, xuất hiện cột hằng hoặc cảnh báo. Đây là mô tả luồng kỹ thuật, không bảo đảm một mô hình được chứng minh hiệu quả. Với dữ liệu thật cần số mẫu đủ, xử lý warning, tính ổn định selection và bài toán multiple testing.

### 11.2. PCA cũng là phép học từ tập huấn luyện

PCA học các trục từ covariance/variance của dữ liệu đầu vào. Nếu fit PCA trên toàn bộ train+test, PCA “biết” hướng dao động của phân phối test; đó là **unsupervised leakage**, dù không nhìn `y_test`.

Sơ đồ đúng:

```text
numeric imputation/scaling -> PCA.fit(train_fold)
                               ↓
                         PCA.transform(train_fold)
                         PCA.transform(validation_fold)
                               ↓
                           estimator.fit
```

PCA **không luôn tốt cho dữ liệu một-hot sparse**, và không nên đặt một PCA dense toàn bộ sau encoder chỉ theo thói quen. Có thể dùng `TruncatedSVD` cho sparse hoặc bỏ giảm chiều, tùy mục tiêu/model, luôn chọn số thành phần bằng train-CV.

### 11.3. Target encoding đòi hỏi kiểm chống overfit nghiêm hơn

Target encoding biến category thành thống kê của **nhãn** theo category. Nếu tính tỷ lệ `late_sla` cho category `channel` trên toàn bộ 24 ticket rồi đưa vào training, thì feature của test đã trực tiếp sử dụng **label test**.

Ngay cả khi tính trên toàn bộ train, **in-sample target encoding** cho một category hiếm cũng có thể tiết lộ nhãn của chính hàng train và gây overfit. Khi áp target encoding, cần:

- Fit mapping **chỉ từ training split**;
- Có cross-fitting/out-of-fold encoding cho training rows khi thích hợp;
- Giữ mapping riêng được fit từ train để transform validation/test;
- Xử lý category unseen và smoothing/rare categories;
- Đảm bảo trong bài toán thời gian, mapping chỉ từ các nhãn **đã biết trước forecast origin**, không gom dữ liệu tương lai;
- Đưa toàn bộ encoding/tuning vào quy trình CV phù hợp.

Trong bài nhập môn này, `OneHotEncoder` an toàn và dễ giải thích hơn target encoding cho danh mục nhỏ.

### 11.4. SMOTE/undersampling: dùng đúng loại pipeline nếu thật sự cần

Nếu lớp `late_sla=1` rất hiếm, có thể cân nhắc class weights hoặc các kỹ thuật resampling. Tuy nhiên:

```text
SAI:
  SMOTE toàn bộ 24 ticket → train/test split.
  Synthetic samples có thể chứa cấu trúc của test,
  thậm chí rò rỉ nhãn và hàng gần như trùng.

ĐÚNG về nguyên tắc:
  Outer train -> inner training fold
  -> fit preprocessing -> resample CHỈ inner train
  -> fit estimator -> transform/evaluate untouched validation
  -> fit cấu hình cuối trên outer train
  -> evaluate untouched holdout.
```

Sampler cần cơ chế `fit_resample`; thường dùng `imblearn.pipeline.Pipeline` của thư viện **imbalanced-learn** thay cho `sklearn.pipeline.Pipeline` thuần khi chèn sampler. Với dữ liệu ngày có drift và categorical features, **SMOTE ngây thơ trên vector one-hot có thể tạo điểm giả không hợp lệ**; cân nhắc phương pháp phù hợp và kiểm chi phí/business utility. **Bộ số chính cân bằng 9/9 trong train**, nên không cần SMOTE chỉ để minh họa.

## 12. Chia theo nhóm, thời gian và kết quả chưa đủ độ chín

### 12.1. Khi một khách có nhiều ticket

Bộ số giả định có một row/ticket và không cung cấp `customer_id`. Trong hệ thống thật, một khách có thể có nhiều ticket:

```text
customer U101:
  ticket A lúc 01/11
  ticket B lúc 20/11

Nếu train có A và test có B:
  model có thể học đặc trưng riêng của U101,
  giúp điểm test tốt nếu mục tiêu dự đoán chính người đã gặp;
  nhưng gây đánh giá lạc quan nếu mục tiêu là khách hoàn toàn mới.
```

Chọn split theo **quần thể triển khai**:

- Nếu dự báo **khách mới**, dùng `GroupKFold`/`GroupShuffleSplit` theo `customer_id` hoặc một group-aware holdout phù hợp.
- Nếu dự báo **tương lai của khách đã gặp**, chia theo thời gian có thể hợp lý, nhưng phải quản lý history availability và thay đổi hành vi.
- Nếu vừa cần **khách mới** vừa cần **thời gian tương lai**, cần split **group × time**/purging phù hợp; một đối tượng có thể phải bị loại khỏi train dù nó thuộc quá khứ.

**Đừng** chọn `GroupKFold` chỉ vì tên nghe tốt: nó có thể train trên tương lai của một group khác khi mục tiêu là dự báo theo thời gian. Cần chọn theo câu hỏi triển khai.

### 12.2. Thời điểm event khác thời điểm feature có sẵn

Một ticket tạo lúc 09:00, nhưng hệ thống backlog ghi snapshot lúc 09:05:

```text
opened_at(ticket) = 09:00.
backlog_snapshot_event_at = 08:55.
backlog_record_ingested_at = 09:05.

Nếu forecast đã phát hành lúc 09:00,
  snapshot 08:55 chỉ có thể dùng nếu nó thực sự
  available_at<=09:00.
Nếu chỉ biết lúc 09:05, không dùng cho forecast 09:00.
```

Giống vậy, một aggregate `count_late_tickets_today` tính khi ngày kết thúc 23:59 **không được** dùng cho ticket phát sinh lúc 09:00 cùng ngày. Ngay cả khi `opened_at` và feature đều nằm trong cùng một ngày lịch, chúng không chắc đồng thời có sẵn.

**As-of join** phải có:

\[
t_{\text{feature available}}\le t_{\text{prediction origin}}.
\]

Cần kiểm **backfill, revision và source lag**. Pipeline chỉ fit thống kê trên dữ liệu người phân tích cung cấp; nó **không biết** giá trị nào là future-derived.

### 12.3. Nhãn trễ SLA thường có cửa sổ quan sát

Với SLA 48 giờ, ticket tạo ngày 18/11 có thể chưa được kết luận vào 19/11. Nếu fit mô hình tại thời điểm đó:

- Không được gán `late_sla=0` cho case còn mở nhưng chưa quá hạn;
- Không được học nhãn đã được backfill ngày 21/11 khi tái dựng forecast được phát hành ngày 19/11;
- Phải phân biệt **open/pending**, **final PASS**, **final BREACH**, **DATA_ISSUE**;
- Có thể dùng **label delay/embargo** hoặc chỉ tập case đã có outcome thật sự vào đúng training cutoff.

Đối với một validation fold, yêu cầu **cả** feature lẫn label training hợp lệ theo origin của fold, không chỉ nhãn có ở bảng snapshot mới nhất.

### 12.4. Bảng quyết định loại split

| Mục tiêu triển khai | Split chính | Kiểm bổ sung |
|:--|:--|:--|
| Dự báo ticket tạo **tuần tiếp theo** | Temporal holdout và `TimeSeriesSplit` | Labels matured, drift, no future aggregates. |
| Dự báo **khách hoàn toàn mới** | Group holdout theo khách | Không có cùng khách ở hai bên, stratification nếu được. |
| Nhiều sự kiện thuộc **cùng ticket** | Group theo `ticket_id` (hoặc aggregate đúng grain) | Không nhân nhiều rows/ticket. |
| Dữ liệu có overlap label windows | Purged/embargo time split | Gap đủ theo event/label availability. |
| Dữ liệu i.i.d. thực sự, không có time/group dependence | Random/stratified split phù hợp | Kiểm giả định độc lập và leakage upstream. |

**Không nhất thiết “thời gian” và “nhóm” loại trừ nhau.** Có thể cần kết hợp hoặc thiết kế benchmark riêng cho hai quần thể để trả lời hai câu hỏi.

## 13. Dùng pipeline đã fit trong phục vụ mô hình

### 13.1. Vì sao không chỉ lưu hệ số logistic?

Hệ số classifier được học trên **feature matrix sau imputation, standardization và encoding**. Nếu ở môi trường phục vụ ta:

- Điền missing bằng 0 thay vì median train;
- Scale bằng mean/std của batch hiện tại;
- Sắp thứ tự one-hot columns khác so với train;
- Thêm category mới trực tiếp thành một cột chưa có coefficient;
- Đổi cách mapping `P1/P2/P3`;

thì model có thể nhận vector sai và xác suất không còn so sánh được với lúc validation.

**Artifact dùng để dự đoán phải giữ cả pipeline**, gồm column schema và fitted transformer state, không chỉ `coef_` của classifier.

### 13.2. Mẫu dự báo một ticket mới

```python
# Pipeline đã fit từ train, không .fit() thêm ở đây.
new_ticket = pd.DataFrame([{
    "open_cases_at_creation": np.nan,
    "items_estimated_at_creation": 4,
    "channel_at_creation": "partner_portal",
    "priority_at_creation": "P2",
}])

new_ticket = new_ticket[feature_cols]
new_proba = pipeline.predict_proba(new_ticket)[:, 1]
assert len(new_proba) == 1
assert np.isfinite(new_proba).all()
assert 0 <= new_proba[0] <= 1
print("Estimated P(late SLA):", float(new_proba[0]))
```

`open_cases` missing sẽ nhận **median train 8**; `partner_portal` được encode như **unseen category** theo policy; cả hai hành vi không tạo việc học lại tham số.

### 13.3. Đóng gói pipeline và metadata

Một quy trình phục vụ nên lưu:

```text
model_artifact:
  entire fitted Pipeline(ColumnTransformer + estimator)

manifest:
  model_version, code_version, sklearn_version,
  training_period, training_cutoff,
  feature_list/order/dtypes/units,
  imputation_and_unknown_category_policy,
  target_label_policy_and_maturity,
  validation_split_protocol, metric_version,
  source_watermark, thresholds_and_owner
```

Ví dụ tùy chọn khi học viên muốn xuất artifact:

```python
# TÙY CHỌN, chỉ chạy trong môi trường đáng tin.
# Không ghi file nào trong quy trình tạo tài liệu này.
import joblib

joblib.dump(pipeline, "ticket_sla_pipeline.joblib")
loaded = joblib.load("ticket_sla_pipeline.joblib")
assert np.allclose(
    loaded.predict_proba(X_test),
    pipeline.predict_proba(X_test),
    atol=1e-12,
)
```

**Cảnh báo bảo mật:** artifact dựa trên pickle/joblib có thể thực thi mã khi load. Chỉ load artifact đến từ **nguồn đáng tin, được kiểm soát**, trong môi trường/thư viện tương thích; không nhận một file joblib từ người lạ rồi mở trực tiếp. Khi quản trị model registry, cần version/dependency pinning, ký nhận artifact, kiểm nguồn và quy trình rollback.

### 13.4. Theo dõi drift không có nghĩa fit lại trên test

Khi kênh `partner_portal` xuất hiện nhiều trong production:

- Báo **tỷ lệ unseen categories** theo tuần/version;
- Theo dõi phân phối missing, numeric out-of-range, shift của label rate và AUC/Brier theo cohort đủ trưởng thành;
- Định nghĩa trigger retrain, cửa sổ training mới và holdout tương lai riêng;
- Refit **một phiên bản pipeline mới** theo quy trình development, rồi đánh giá độc lập; không fit lại model cũ bằng từng batch request đang chấm.

**Monitoring** là quan sát dữ liệu mới; **retraining** là tạo một artifact mới có lifecycle và validation. Trộn hai việc làm mất khả năng tái lập.

## 14. Kiểm thử các bất biến quan trọng trong dự án

### 14.1. Kiểm tham số transformer không thay đổi sau `transform`

```python
before_medians = (
    pipeline.named_steps["preprocessor"]
    .named_transformers_["num"]
    .named_steps["imputer"]
    .statistics_.copy()
)
before_categories = [
    x.copy() for x in (
        pipeline.named_steps["preprocessor"]
        .named_transformers_["cat"]
        .named_steps["encoder"]
        .categories_
    )
]

_ = pipeline.predict_proba(X_test)
_ = pipeline.predict_proba(new_ticket)

after_medians = (
    pipeline.named_steps["preprocessor"]
    .named_transformers_["num"]
    .named_steps["imputer"]
    .statistics_
)
after_categories = (
    pipeline.named_steps["preprocessor"]
    .named_transformers_["cat"]
    .named_steps["encoder"]
    .categories_
)
assert np.array_equal(before_medians, after_medians)
assert all(
    np.array_equal(a, b)
    for a, b in zip(before_categories, after_categories)
)
```

Nếu `statistics_` hoặc `categories_` thay đổi sau `predict_proba`, có lỗi nghiêm trọng trong cách phục vụ mô hình hoặc custom transformer được viết khác hợp đồng.

### 14.2. Test “giá trị cực đoan trong holdout không thay đổi train”

```python
altered_test = X_test.copy()
altered_test.loc[
    altered_test.index[3],
    "open_cases_at_creation"
] = 3000  # thử một giá trị test cực lớn.

_ = pipeline.predict_proba(altered_test)
assert np.array_equal(
    before_medians,
    pipeline.named_steps["preprocessor"]
    .named_transformers_["num"]
    .named_steps["imputer"].statistics_
)
assert np.allclose(
    pipeline.named_steps["preprocessor"]
    .named_transformers_["num"]
    .named_steps["scaler"].mean_,
    [23/3, 26/9],
)
```

Giá trị dự báo ở một ticket có thể thay đổi đáng kể khi feature thay đổi từ 30 lên 3000, nhưng **trạng thái train của transformer phải giữ nguyên**.

### 14.3. Test phụ thuộc vào cột, không phụ thuộc thứ tự

```python
reshuffled = X_test[
    list(reversed(feature_cols))
].copy()
assert np.allclose(
    pipeline.predict_proba(X_test),
    pipeline.predict_proba(reshuffled),
    atol=1e-12,
)
```

`ColumnTransformer` ở đây chọn cột **bằng tên**, nên việc đổi thứ tự cột trong `DataFrame` không làm xáo feature mapping. Trái lại, nếu hệ thống phục vụ chuyển thành mảng numpy không giữ schema, nguy cơ đảo thứ tự vẫn tồn tại; cần contract/validation cho schema đầu vào.

### 14.4. Kiểm nhãn và feature availability

Trong production, trước khi fit bất kỳ pipeline nào, nên có assertion ở lớp dữ liệu:

```python
# Pattern minh họa, KHÔNG áp dụng thẳng vào 24 dòng
# vì bộ giả định không có các timestamp nguồn này.
#
# assert (
#     data["feature_available_at"]
#     <= data["opened_at"]
# ).all()
# assert (
#     train_raw["label_finalized_at"]
#     <= train_forecast_origin
# ).all()
# assert not train_raw["ticket_id"].duplicated().any()
# assert set(X_train.columns) == set(approved_feature_cols)
```

Việc thiếu trường `feature_available_at`/`label_finalized_at` trong dữ liệu demo được ghi rõ là **giả định sẵn có**; không được dùng demo làm bằng chứng những điều kiện ấy đã được kiểm ở nguồn thật.

### 14.5. Tách test tự động khỏi Content QA

Các đoạn `assert` trên giúp **học viên kiểm code/đơn vị trên dữ liệu giả định**. Chúng không thay thế kiểm chất lượng học thuật hoặc review end-to-end của chương trình. Trong lượt viết tài liệu này, worker **không chạy Python/scikit-learn, không sửa file nào ngoài Markdown và status YAML được giao**.

## 15. Anti-patterns: bảy cách làm sai dù mô hình vẫn chạy

### 15.1. Điền thiếu bằng cả tập trước khi chia

```python
# SAI: median của future holdout len vào dữ liệu train.
filled = data[numeric_cols].fillna(
    data[numeric_cols].median()
)
train_values = filled.iloc[:18]
test_values = filled.iloc[18:]
```

**Tại sao sai:** một thống kê từ 24 hàng được dùng để thay giá trị missing ở 18 hàng train. Dù trong bộ ví dụ median toàn cục tình cờ **cũng bằng 8 và 3**, việc làm này **vẫn vi phạm validation contract**. Không thể biện minh “không khác số ở mẫu này, vậy không leakage”.

**Đúng:** `SimpleImputer` nằm trong `Pipeline`; CV và final fit sẽ tự học median từ training partition hiện hành.

### 15.2. Chuẩn hóa bằng cả tập dù không nhìn nhãn

```python
# SAI: test có open_cases=30, làm mean/std của toàn bộ
# tập khác mean/std của train.
global_mean_after_impute = 8.875   # 24 ticket giả định.
train_mean_after_impute  = 23/3    # 18 train, ≈7.666667.

assert global_mean_after_impute != train_mean_after_impute
```

Sự khác nhau là bằng chứng cụ thể rằng scaler toàn cục sẽ truyền **thông tin phân phối holdout** vào representation train. Tự chuẩn hóa không dùng label vẫn có thể là leakage.

### 15.3. Dùng `fit_transform` lên test

```python
# SAI:
# transformed_test = preprocessor.fit_transform(X_test)

# ĐÚNG:
# pipeline.fit(X_train, y_train)
# predictions = pipeline.predict_proba(X_test)[:,1]
```

Nếu `fit_transform(X_test)` tự học một vocabulary khác, số lượng/thứ tự cột có thể không khớp hệ số classifier. Với `StandardScaler`, mọi batch test lại được chuẩn hóa theo chính batch của nó, khiến một ticket có thể có đầu vào khác nhau tùy những ticket đi kèm.

### 15.4. Scale toàn bộ train rồi mới làm CV

```text
X_train gồm ngày 01..18.
CV fold 1 chỉ nên biết ngày 01..06 lúc fit.

Nếu scaler.fit(X_train ngày 01..18) trước CV:
  fold1 đã nhìn mean/std của ngày 07..18,
  dù không nhìn labels của chúng.

ĐÚNG: cross_validate(Pipeline, X_train, y_train, cv=...)
      cho từng fold tự học preprocessing.
```

Đây là lỗi đặc biệt phổ biến vì người viết nghĩ “đã giữ test ngoài thì mọi phép tính trên train đều an toàn”. Trong **nội bộ CV**, validation cũng phải được cách ly.

### 15.5. Chọn feature dựa vào `y_test`

```text
Sai:
  Chạy SelectKBest(X_all,y_all) trên 24 rows;
  giữ 4 feature tốt nhất;
  split 18/6;
  báo test AUC.

Đúng:
  Đưa SelectKBest vào Pipeline;
  dùng train-CV để chọn k, loại feature;
  fit model cuối trên train;
  holdout đánh giá sau cùng.
```

**Chi tiết quan trọng:** ngay cả **chọn ngưỡng theo test ROC curve** rồi báo cùng test precision/recall là dùng test để quyết định. Threshold cũng là tham số ra quyết định cần chọn trên validation hoặc dựa trên chi phí đã chốt trước.

### 15.6. Dùng nhãn hậu nghiệm làm feature

```text
Prediction origin: 09:00, lúc ticket mở.

Feature "minutes_until_closed":
  chỉ biết khi ticket đóng.

Feature "number_of_resolutions":
  chỉ biết sau khi xử lý và có thể reopen.

Feature "final_priority":
  có thể khác initial priority do đội vận hành cập nhật.

Label "late_sla":
  chỉ biết sau khi đã quá hạn/đóng theo policy.
```

**Cho những trường ấy vào pipeline không làm chúng hợp lệ.** Cần loại chúng khỏi tập feature phục vụ lúc mở ticket, hoặc thay bằng proxy được đo/biết đúng thời điểm nếu có cơ sở.

### 15.7. Chọn model trên test nhiều lần

Một quy trình có thể hoàn toàn đúng kỹ thuật fit/transform nhưng vẫn sai thống kê nếu:

```text
Train 18 tickets -> tune A/B/C bằng CV.
Test 6 tickets -> xem điểm tất cả.
Chọn B vì điểm test cao nhất.
Đổi threshold trên test.
Đổi lại feature list rồi chấm test tiếp.
Báo điểm test tốt nhất như "unbiased generalization".
```

Đây là **adaptive overfitting to the holdout**. Nếu test đã dùng để chọn, cần một **holdout tương lai mới** hoặc một thiết kế nested/repeated evaluation hợp lệ; không chỉ “đặt lại random seed” để xóa dấu vết thông tin đã học.

### 15.8. Bảng đối chiếu nhanh

| Công đoạn | **Sai** | **Đúng** |
|:--|:--|:--|
| Missing | `median(X_all)` | `imputer.fit(X_fold_train)` |
| Scaling | `scaler.fit(X_all)` | `scaler.fit(X_fold_train_imputed)` |
| Encoding | `encoder.fit(X_all_categories)` | `encoder.fit(X_fold_train_categories)` |
| Cross-validation | Biến đổi toàn bộ train trước CV | Truyền `Pipeline` nguyên khối vào CV |
| Feature selection | Chọn theo `y_test` | Chọn bên trong train CV |
| Resampling | SMOTE trước split | Resample trong fold train, không đụng val/test |
| Split | Random giữa các events trùng case | Split theo đúng case/group/time |
| Origin | Dùng dữ liệu được ghi nhận sau giờ dự báo | Point-in-time features |
| Tuning | Lặp lại lựa chọn theo holdout | Validation trong train, holdout cuối |
| Serving | Refit imputer mỗi batch | Giữ nguyên fitted pipeline/version |

## 16. Bài tập độc lập: median, standardization và kênh chưa thấy

**Tình huống này hoàn toàn độc lập với 24 ticket T001–T024.** Không cộng nhãn/hàng của hai bộ dữ liệu. Một dịch vụ khác dự đoán ticket có khả năng trễ **SLA 24 giờ** ngay khi được tạo. Các điểm đều là dữ liệu giả định.

### 16.1. Dữ liệu và quy tắc

- **Train:** 8 ticket `E01–E08` tạo ngày **01–08/12/2026**.
- **Holdout:** 4 ticket `E09–E12` tạo ngày **09–12/12/2026**.
- **Timezone:** `Asia/Ho_Chi_Minh`; một ticket/ngày, không trùng ID, nhãn đều đã chốt theo giả định tại snapshot **15/12/2026 00:00+07**.
- **Features tại lúc mở:** `load_open` (số ticket tồn), `channel`. Target `late_sla` (0/1) chỉ có khi outcome matured.
- **Xử lý numeric:** `SimpleImputer(strategy="median")`, sau đó `StandardScaler()` (`ddof=0`).
- **Xử lý categorical:** `SimpleImputer(strategy="most_frequent")`, sau đó `OneHotEncoder(handle_unknown="ignore")`.
- **Model:** `LogisticRegression` cho label nhị phân, **không được fit từ holdout**.
- **Mã hóa kênh:** `web` và `email` xuất hiện ở train; `partner_portal` chỉ xuất hiện ở test.

### 16.2. Bảng train và test

| Ticket | Ngày 12/2026 | `load_open` | `channel` | `late_sla` | Vai trò |
|:--|--:|--:|:--|--:|:--|
| E01 | 01 | **2** | web | **0** | Train |
| E02 | 02 | **4** | email | **1** | Train |
| E03 | 03 | **NA** | web | **0** | Train |
| E04 | 04 | **6** | email | **1** | Train |
| E05 | 05 | **4** | web | **0** | Train |
| E06 | 06 | **8** | email | **1** | Train |
| E07 | 07 | **2** | web | **0** | Train |
| E08 | 08 | **4** | email | **1** | Train |
| **E09** | **09** | **100** | **partner_portal** | **1** | **Test** |
| **E10** | **10** | **1** | web | **0** | **Test** |
| **E11** | **11** | **NA** | email | **1** | **Test** |
| **E12** | **12** | **7** | **partner_portal** | **0** | **Test** |

E09 có `load_open=100`, **ngoài phạm vi train**. E11 thiếu `load_open`. `partner_portal` chưa từng xuất hiện trong train. Cả ba tình huống phải xử lý bằng **transform đã học**, không fit thêm bằng test.

### 16.3. Một tập xác suất riêng để tự chấm metric

**Chú ý:** bảng xác suất dưới đây là **dữ liệu giả định có sẵn cho bài tập chấm điểm**, **không phải kết quả `predict_proba` của LogisticRegression được học từ E01–E08**. Hai bài toán kiểm preprocessing và kiểm metric phải được phân biệt.

| Ticket test | Nhãn thật `y` | Điểm `p(late_sla=1)` giả định |
|:--|--:|--:|
| E09 | **1** | **0,80** |
| E10 | **0** | **0,70** |
| E11 | **1** | **0,40** |
| E12 | **0** | **0,10** |

Chọn ngưỡng phân loại **0,50** đã cố định trước khi nhìn nhãn. Sử dụng vector này chỉ cho các câu hỏi về confusion matrix/Brier/AUC; không gán nó cho model fit trong code.

### 16.4. Câu hỏi

1. Có bao nhiêu train/test rows, bao nhiêu nhãn 0/1 trong mỗi tập? Vì sao không random shuffle sau khi đã chọn mục tiêu đánh giá tương lai?
2. Viết danh sách `load_open` train **không NA** theo thứ tự tăng. Tính **median train** và giá trị điền cho E03/E11.
3. Sau khi điền median train, tính **mean**, **population variance** và **population standard deviation** dùng bởi `StandardScaler` cho `load_open` train.
4. Tính giá trị đã scale của E09 với `load_open=100`, làm tròn đến 3 chữ số. Ý nghĩa của giá trị đó là gì?
5. Nếu sai quy tắc và fit imputer/scaler trên **toàn bộ 12 ticket**, sau khi điền median 4, mean global là bao nhiêu? Nó có trùng mean train không?
6. Khi `OneHotEncoder` học trên **8 train**, vocabulary của `channel` gồm gì? E09/E12 có representation gì trong **block riêng của channel** với `handle_unknown="ignore"`? Có cần gọi `fit_transform` lại trên holdout không?
7. Với `TimeSeriesSplit(n_splits=2,test_size=2)` trên **8 train rows theo ngày**, nêu train/validation ticket IDs cho hai folds và vì sao **imputer phải fit lại ở mỗi fold**.
8. Nếu `load_open=100` ở E09 làm model báo xác suất rất cao, có được clip E09 về 8 hoặc fit lại scaler trên test chỉ vì không giống train không? Nên làm gì?
9. Với xác suất **giả định** ở mục 16.3, tính prediction ở threshold0,5, **TP/FP/FN/TN, accuracy, precision, recall**, **Brier score** và **ROC-AUC**.
10. Nếu thêm feature `resolved_at` vào `X` để dự đoán lúc tạo ticket, nó vi phạm gì? Nếu có cùng khách xuất hiện ở hai bên train/test, cần thay đổi đánh giá ra sao?
11. Nêu ba phép kiểm để xác minh pipeline không học từ holdout: một kiểm imputer, một kiểm encoder, một kiểm trạng thái sau prediction.
12. Viết một đoạn **4–6 câu** gửi quản lý giải thích cách tách train/holdout, xử lý kênh mới, điểm bất thường của E09, giới hạn mẫu và kế hoạch bước tiếp theo.

**Tự giải trước đáp án:** Hãy tính thống kê từ **8 train rows**, không từ 12 rows; ghi rõ `StandardScaler` dùng population variance. Với điểm xác suất cố định, kiểm từng cặp positive–negative khi tính ROC-AUC, không tự giả đó là kết quả mô hình.

## 17. Lời giải bài tập và kiểm toán từ hai cách

### 17.1. Split và train median

**Câu 1 — sample và target:**

```text
Train E01..E08:
  8 tickets.
  late_sla=0: E01,E03,E05,E07 -> 4.
  late_sla=1: E02,E04,E06,E08 -> 4.

Test E09..E12:
  4 tickets.
  late_sla=0: E10,E12 -> 2.
  late_sla=1: E09,E11 -> 2.
```

Do mục tiêu là **khả năng tổng quát sang ticket tương lai**, một split theo thời gian phản ánh tốt hơn điều kiện triển khai so với random shuffle trên toàn bộ 12 ticket. Tuy nhiên, nó vẫn chưa mô phỏng đầy đủ label availability nếu nhãn ticket train chưa chín tại các origin; giả định bài đã chốt đủ theo snapshot.

**Câu 2 — median trên train:**

```text
Train load_open = [2,4,NA,6,4,8,2,4].
Loại NA => [2,4,6,4,8,2,4].
Sắp tăng => [2,2,4,4,4,6,8].

Median là phần tử thứ 4/7 = 4.

E03 missing trong train → impute 4.
E11 missing trong test  → cũng impute 4,
                          do imputer chỉ học từ TRAIN.
```

**Không học lại median từ E09–E12**, ngay cả khi có một giá trị 100 làm thay đổi mạnh phân phối.

### 17.2. Thống kê `StandardScaler` từ train

**Câu 3.** Sau điền NA=4, vector train có đúng 8 giá trị:

\[
x=[2,4,4,6,4,8,2,4].
\]

Tổng:

\[
\sum x_i=34,\qquad
\bar x=\frac{34}{8}=\boxed{4,25}.
\]

Sai lệch bình phương:

```text
x=2 xuất hiện 2 lần:
  2 × (2−4,25)^2 = 2 × 5,0625 = 10,125.

x=4 xuất hiện 4 lần:
  4 × (4−4,25)^2 = 4 × 0,0625 = 0,25.

x=6 xuất hiện 1 lần:
  1 × (6−4,25)^2 = 3,0625.

x=8 xuất hiện 1 lần:
  1 × (8−4,25)^2 = 14,0625.

Tổng bình phương sai lệch = 27,5.
```

Phương sai theo `ddof=0`:

\[
\sigma^2_{train}
=\frac{27,5}{8}
=\boxed{3,4375}.
\]

Độ lệch chuẩn:

\[
\sigma_{train}
=\sqrt{3,4375}
\approx\boxed{1,85405}.
\]

**Không dùng `ddof=1`**, vì kiểm này đối chiếu với `StandardScaler` trên training data đã impute, không phải ước lượng phương sai mẫu cho một suy luận thống kê khác.

**Câu 4 — E09 ngoài phạm vi train:**

\[
z_{\mathrm{E09}}
=\frac{100-4,25}{1,85405}
\approx\boxed{51,644}.
\]

Giá trị z rất lớn cho thấy E09 nằm **rất xa phân phối số ticket tồn đã thấy trong train**. Nó không có nghĩa “xác suất trễ chắc chắn 51 lần” hoặc feature bị lỗi; cần kiểm nguồn, drift và tác động đến dự báo, nhưng **không fit lại scaler trên test**.

**Câu 5 — một phép fit sai trên toàn bộ 12 rows:**

Vì median toàn bộ giá trị quan sát trong ví dụ **vẫn là 4**, nếu điền cùng 4 rồi cộng cả test:

```text
Imputed train sum = 34.
Imputed test values = [100,1,4,7].
Imputed test sum = 112.

Global sum = 146, global n = 12.
Global mean = 146/12 ≈ 12,166667.

Train-only mean = 34/8 = 4,25.
```

Vậy fit scaler trên toàn bộ 12 rows **đã nhìn thấy E09=100**, làm mean đổi từ 4,25 sang 12,1667, dù **median toàn bộ tình cờ không đổi**. Đây là ví dụ vì sao “imputer có cùng median” không chứng minh không có rò rỉ.

### 17.3. Encoder, CV và không fit lại trên test

**Câu 6.** Training vocabulary của `channel` là hai giá trị:

```text
Các category từ E01..E08:
  web, email.

OneHotEncoder fitted category set:
  {email, web}.

Với E09/E12 channel=partner_portal:
  handle_unknown="ignore"
  => channel one-hot block = [0,0].
```

Các feature khác vẫn có representation riêng; `[0,0]` chỉ là **block one-hot của trường channel**, không phải toàn bộ vector model. Không gọi `fit_transform` lại trên E09–E12; category mới cần được monitoring và quyết định policy trong phiên bản model kế tiếp.

**Câu 7.** Hai fold thời gian trên **8 train**:

| Fold | Fit pipeline chỉ từ | Validation chỉ transform/chấm | Số hàng |
|:--|:--|:--|--:|
| 1 | **E01–E04** | **E05–E06** | **4 / 2** |
| 2 | **E01–E06** | **E07–E08** | **6 / 2** |

Mỗi lần validation, median/mean/std/category set được **học từ fold-train tương ứng**. Ngay cả nếu fold1, fold2 và toàn bộ 8 train tình cờ cùng median, **quy tắc fit trong fold không thể bỏ qua**. Mọi tuning theo kết quả validation đều chỉ dùng các fold này; E09–E12 không tham gia.

**Câu 8.** E09 có `load_open=100` và là out-of-distribution so với train. Không được “sửa” thành 8 hay fit scaler trên test **chỉ để có z-score nhỏ**. Đúng hơn:

- Kiểm 100 có thật là backlog tại `opened_at` hay là lỗi dữ liệu;
- Nếu sai nguồn, sửa bằng quy tắc QA có bằng chứng, không dùng nhãn test để quyết;
- Nếu thật, giữ giá trị và báo OOD/drift;
- Cân nhắc `RobustScaler`/winsorization/biến đổi khác **chỉ được học ngưỡng từ train và đánh giá bằng CV mới**, không âm thầm thay pipeline đã chấm.

### 17.4. Confusion matrix, Brier và AUC từ vector xác suất độc lập

**Câu 9.** Vector test được cấp sẵn (không phải output model fit trong bài):

```text
Ticket:     E09  E10  E11  E12
y_true:      1    0    1    0
p:          .8   .7   .4   .1

Threshold 0,50:
y_pred:      1    1    0    0

E09: True Positive.
E10: False Positive.
E11: False Negative.
E12: True Negative.
```

Confusion matrix với hàng là actual `0,1` và cột predicted `0,1`:

| | Dự đoán 0 | Dự đoán 1 |
|:--|--:|--:|
| **Actual 0** | **TN = 1** | **FP = 1** |
| **Actual 1** | **FN = 1** | **TP = 1** |

Do đó:

\[
\mathrm{Accuracy}=\frac{TP+TN}{4}
=\frac{2}{4}=\boxed{0,50}.
\]

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
=\frac{1}{2}=\boxed{0,50}.
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
=\frac{1}{2}=\boxed{0,50}.
\]

Brier score:

\[
\begin{aligned}
\mathrm{Brier}
&=\frac{(1-0,8)^2+(0-0,7)^2+(1-0,4)^2+(0-0,1)^2}{4}\\
&=\frac{0,04+0,49+0,36+0,01}{4}\\
&=\frac{0,90}{4}
=\boxed{0,225}.
\end{aligned}
\]

ROC-AUC bằng cách kiểm **mọi cặp positive–negative**:

```text
Positive scores: [0,8; 0,4].
Negative scores: [0,7; 0,1].
4 cặp:
  0,8 > 0,7 -> thắng.
  0,8 > 0,1 -> thắng.
  0,4 < 0,7 -> thua.
  0,4 > 0,1 -> thắng.

3/4 cặp positive được xếp trên negative.
ROC-AUC = 0,75 (không có ties).
```

**Đừng gọi AUC=0,75 từ bốn người/ticket là bằng chứng model được hiệu chuẩn hoặc sẵn sàng triển khai.** Brier và AUC cần nhiều quan sát độc lập phù hợp, bootstrap/CV đúng nhóm-thời gian và đánh giá drift để có kết luận đáng tin.

### 17.5. Nguồn rò rỉ và kiểm thử

**Câu 10.** `resolved_at` là biến phát sinh **sau khi ticket được xử lý**, không có lúc `opened_at`, nên đưa nó vào X là **target/time leakage**. Nếu nhiều ticket cùng khách hàng nằm train/test và mục tiêu là dự báo khách mới, cần **group-aware split** theo `customer_id`; nếu đồng thời muốn đánh giá tương lai, kết hợp điều kiện thời gian/group và label maturity thay vì một random shuffle thuần.

**Câu 11.** Ba kiểm tra có thể tự động hóa:

1. **Imputer:** sau `pipeline.fit(X_train,y_train)`, đọc `statistics_` và kiểm median `load_open=4`; sau dự báo test, assert `statistics_` **không đổi**.
2. **Encoder:** assert `categories_[0]` chỉ gồm `email/web` và **không chứa `partner_portal`**, kể cả sau `predict_proba(X_test)`.
3. **Tính bất biến state:** lưu một bản sao `scaler.mean_,scaler.scale_,encoder.categories_`; gọi `predict_proba` với batch chứa E09 cực trị; kiểm mọi state **không đổi** và kết quả cùng input/model version deterministic khi gọi lại.

**Câu 12. Kết luận mẫu:**

> “Bộ số giả định được chia theo thời gian thành **8 ticket train** và **4 ticket holdout**, không học biến đổi từ các ticket tương lai. Pipeline học `median(load_open)=4` và chuẩn hóa theo `mean=4,25`, `std≈1,854` trên train, sau đó chỉ áp các tham số này cho holdout; kênh `partner_portal` chưa từng thấy được encode theo chính sách unknown, không fit lại. E09 có `load_open=100` nên tạo z-score khoảng **51,644**, là dấu hiệu cần kiểm OOD/nguồn trước triển khai nhưng không được sửa dữ liệu test chỉ vì làm số bất thường. Với bộ xác suất giả định riêng, accuracy/precision/recall đều **0,5**, Brier **0,225** và AUC **0,75**, tuy nhiên đây không phải kết quả của pipeline và mẫu quá nhỏ để kết luận chất lượng mô hình. Cần mở rộng dữ liệu, kiểm nhãn/feature availability, đánh giá theo thời gian với pipeline nguyên khối và monitoring drift trước khi sử dụng điểm dự báo cho quyết định SLA.”

### 17.6. Mã Python độc lập để kiểm bài tập

Đoạn code này **tự tạo lại riêng E01–E12**, không dùng biến `data` hay `pipeline` của ví dụ 24 ticket. Trong đó phần dự báo xác suất `provided_p` **độc lập** với kết quả fit của `mini_pipeline`.

```python
import math
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    confusion_matrix, roc_auc_score, brier_score_loss,
    accuracy_score, precision_score, recall_score
)

exercise = pd.DataFrame({
    "ticket_id": [f"E{i:02d}" for i in range(1, 13)],
    "opened_at": pd.date_range(
        "2026-12-01", periods=12, freq="D",
        tz="Asia/Ho_Chi_Minh"
    ),
    "load_open": [2,4,None,6,4,8,2,4,100,1,None,7],
    "channel": [
        "web","email","web","email",
        "web","email","web","email",
        "partner_portal","web","email","partner_portal"
    ],
    "late_sla": [0,1,0,1,0,1,0,1,1,0,1,0],
})
mini_train = exercise.iloc[:8].copy()
mini_test = exercise.iloc[8:].copy()
features = ["load_open", "channel"]

X_tr = mini_train[features]
y_tr = mini_train["late_sla"]
X_te = mini_test[features]
y_te = mini_test["late_sla"]

assert len(X_tr) == 8 and len(X_te) == 4
assert y_tr.sum() == 4 and y_te.sum() == 2
assert X_tr["load_open"].median() == 4

mini_pre = ColumnTransformer([
    ("num", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]), ["load_open"]),
    ("cat", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]), ["channel"]),
])
mini_pipeline = Pipeline([
    ("preprocessor", mini_pre),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# CV trên 8 TRAIN; chưa dùng 4 test.
cv = TimeSeriesSplit(n_splits=2, test_size=2)
fold_sizes = [
    (len(tr), len(val))
    for tr, val in cv.split(X_tr)
]
assert fold_sizes == [(4,2),(6,2)]

mini_pipeline.fit(X_tr, y_tr)
num_fitted = mini_pipeline.named_steps[
    "preprocessor"
].named_transformers_["num"]
cat_fitted = mini_pipeline.named_steps[
    "preprocessor"
].named_transformers_["cat"]
assert math.isclose(
    num_fitted.named_steps["imputer"].statistics_[0], 4
)
assert math.isclose(
    num_fitted.named_steps["scaler"].mean_[0], 4.25
)
assert math.isclose(
    num_fitted.named_steps["scaler"].scale_[0],
    math.sqrt(3.4375),
)
assert set(cat_fitted.named_steps[
    "encoder"
].categories_[0]) == {"email", "web"}

scaled_test = num_fitted.transform(X_te[["load_open"]])
assert math.isclose(
    scaled_test[0,0],
    (100-4.25)/math.sqrt(3.4375),
    abs_tol=1e-10,
)
assert math.isclose(
    scaled_test[2,0],
    (4-4.25)/math.sqrt(3.4375),
    abs_tol=1e-10,
)
assert math.isclose(
    scaled_test[0,0], 51.64370946468434,
    abs_tol=1e-9,
)

# Test UNKNOWN channel ở E09/E12.
cat_encoding = cat_fitted.transform(X_te[["channel"]])
cat_array = (
    cat_encoding.toarray()
    if hasattr(cat_encoding, "toarray")
    else np.asarray(cat_encoding)
)
assert np.all(cat_array[[0,3],:] == 0)
assert np.all(np.isfinite(scaled_test))

# Transformer state phải bất biến sau predict.
before_mean = num_fitted.named_steps[
    "scaler"
].mean_.copy()
before_cats = cat_fitted.named_steps[
    "encoder"
].categories_[0].copy()
_ = mini_pipeline.predict_proba(X_te)
assert np.array_equal(
    num_fitted.named_steps["scaler"].mean_,
    before_mean
)
assert np.array_equal(
    cat_fitted.named_steps["encoder"].categories_[0],
    before_cats
)

# BẢNG XÁC SUẤT CHO SẴN, không phải output của mini_pipeline:
provided_p = np.array([0.8,0.7,0.4,0.1])
provided_pred = (provided_p >= 0.5).astype(int)
true_y = y_te.to_numpy()
assert true_y.tolist() == [1,0,1,0]
assert provided_pred.tolist() == [1,1,0,0]

tn,fp,fn,tp = confusion_matrix(
    true_y, provided_pred, labels=[0,1]
).ravel()
assert (tn,fp,fn,tp) == (1,1,1,1)
assert accuracy_score(true_y,provided_pred) == 0.5
assert precision_score(true_y,provided_pred) == 0.5
assert recall_score(true_y,provided_pred) == 0.5
assert math.isclose(
    brier_score_loss(true_y,provided_p), 0.225
)
assert math.isclose(
    roc_auc_score(true_y,provided_p),0.75
)

print(
    "Train fitted median/std:",
    num_fitted.named_steps["imputer"].statistics_[0],
    num_fitted.named_steps["scaler"].scale_[0],
)
print(
    "Provided-score Brier/AUC:",
    brier_score_loss(true_y,provided_p),
    roc_auc_score(true_y,provided_p)
)
```

**Quan trọng:** mọi `assert` kiểm logic/mẫu số trên dữ liệu giả định; đây không phải bằng chứng model tổng quát hóa tốt. Khi triển khai thật, **khóa train/validation/test theo mục tiêu**, đủ kỳ/nhóm và kiểm time-of-availability.

## 18. Checklist trước khi đánh giá mô hình dùng scikit-learn

- [ ] Viết **prediction origin** và nhãn target; phân biệt dự báo với giải thích hoặc nhân quả.
- [ ] Chỉ chọn feature có **available_at≤origin**, không chứa trường sau xử lý/hậu nghiệm.
- [ ] Xác định **grain case/customer/event**; không nhân dòng khi join logs.
- [ ] Đã đối soát ID, timestamp/timezone, nhãn hoàn chỉnh và đủ maturity.
- [ ] Đặt rõ split theo **thời gian, group hay random** theo tình huống triển khai; không random theo thói quen.
- [ ] Giữ holdout cuối **chưa nhìn thấy** khi chọn feature/model/hyperparameters/threshold.
- [ ] Không học missing median/mean/mode từ test.
- [ ] Không fit scaler/quantile transform/PCA trên test hoặc toàn bộ data trước split.
- [ ] Không fit encoder/vocabulary bằng category của test; có policy unseen category.
- [ ] Có `SimpleImputer` cho numeric/categorical theo đúng nghiệp vụ và chính sách missingness.
- [ ] Có `ColumnTransformer` chọn **tên cột** ổn định; bỏ target/IDs và cột ngoài schema đã duyệt.
- [ ] Gói tất cả **learned transforms** trong `Pipeline` và truyền cả pipeline cho CV.
- [ ] Trong mỗi CV fold, transformer và estimator được fit lại **chỉ trên fold-train**, validation chỉ transform/chấm.
- [ ] Với `TimeSeriesSplit`, dữ liệu sorted, kỳ đều hoặc hiểu rõ việc đếm theo hàng, kiểm label delay/gap.
- [ ] Với dữ liệu lặp khách/ticket, cân nhắc split theo **group**, hoặc group×time nếu cần.
- [ ] Nếu dùng supervised selection/target encoding, thực hiện **trong inner CV** và có cross-fitting theo mục tiêu.
- [ ] Nếu resampling imbalance, chỉ resample **train fold** bằng pipeline phù hợp; không resample validation/test.
- [ ] Lựa chọn hyperparameters bằng train-CV, ghi scoring rule và version; không chọn theo holdout.
- [ ] Có kiểm median, scaler mean/std và encoder categories được học đúng từ train.
- [ ] Test category unseen, numeric out-of-range, missing test và schema cột hoán vị.
- [ ] Kiểm `predict/predict_proba` **không làm thay đổi** `statistics_,mean_,scale_,categories_`.
- [ ] Đánh giá trên test có cả các lớp cần cho ROC-AUC; báo prevalence, n và độ bất định.
- [ ] Phân biệt ROC-AUC (ranking) với Brier/calibration (xác suất); không tự xem xác suất là đã calibrated.
- [ ] Chọn threshold theo **chi phí/capacity trên validation**, không tuning threshold trên holdout.
- [ ] Có drift monitoring cho missing/unseen/out-of-range và label-rate qua các cohort đã mature.
- [ ] Lưu **toàn bộ fitted pipeline**, feature schema, library versions, train window, data/metric snapshots và issued-at policy.
- [ ] Chỉ load artifact pickle/joblib từ **nguồn đáng tin**; kiểm provenance và tương thích runtime.
- [ ] Không báo “improved SLA” chỉ vì model có AUC tốt; tác động của quyết định dựa trên model cần đánh giá riêng.
- [ ] Không dùng ví dụ 24 hay 12 ticket giả định để đưa ra kết luận kinh doanh thực tế.
- [ ] Lưu mã/QA/assumptions để người khác tái lập, ghi rõ **chưa chạy Content QA chuyên môn** nếu đang ở giai đoạn soạn bài.

**Ghi nhớ:** `fit` là **học tham số từ tập được phép nhìn thấy**, `transform` là **áp đúng tham số đã học**, và `Pipeline` giúp giữ quy tắc đó nhất quán trong huấn luyện, cross-validation và suy luận. Với bộ 24 ticket giả định, chỉ **18 ticket train** được phép xác định median `open_cases=8`, median `items=3`, mean/std và danh mục kênh; sáu ticket tương lai, kể cả `partner_portal` chưa thấy và backlog 30, chỉ được **transform/predict**, không được cập nhật scaler hoặc encoder. Cùng nguyên tắc phải được lặp lại **ở từng fold validation**, không chỉ ở split train/holdout ngoài cùng. DATA_ANALYTICS dùng pipeline để bảo vệ **tính độc lập của phép đánh giá dự báo**, đồng thời phải kiểm song song thời điểm feature/label, group leakage, lựa chọn model và chi phí quyết định — bởi một pipeline được viết đúng vẫn có thể cho kết quả sai nếu hợp đồng dữ liệu hoặc thiết kế đánh giá đã rò rỉ thông tin.




