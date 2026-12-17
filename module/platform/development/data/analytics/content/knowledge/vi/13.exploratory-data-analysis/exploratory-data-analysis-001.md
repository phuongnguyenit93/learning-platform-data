# Lập hồ sơ dữ liệu với kích thước, kiểu biến và thống kê ban đầu

Một nhà quản lý hỏi: “Dữ liệu đơn thuê tháng 11 đã đủ tốt để phân tích thời lượng thuê và so sánh hiệu quả các kênh chưa?”. Người phân tích mở notebook, thấy bảng có **12 dòng và 8 cột**, rồi lập tức tính trung bình. Kết quả là **4,64 ngày thuê**, nhưng phần lớn đơn chỉ thuê 1–4 ngày; một đơn thuê 30 ngày đang kéo trung bình lên, một số ô còn bị thiếu. Nếu không lập **hồ sơ dữ liệu (data profiling)** trước, rất dễ dùng một con số đúng về phép tính nhưng gây hiểu lầm về phân phối và phạm vi.

Bài học thuộc chương **Khám phá dữ liệu** của học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm ở đây là bước đầu của **Exploratory Data Analysis (EDA)**: mô tả dữ liệu đang có, kiểm tra kích thước và kiểu biến, tìm những điểm đáng hỏi thêm **trước khi** kiểm định hoặc xây dựng mô hình.

**Thông điệp chính:** hồ sơ dữ liệu là bản mô tả có bằng chứng về **cấu trúc, độ đầy đủ, phân phối và giới hạn** của tập dữ liệu. Nó giúp đặt câu hỏi phân tích tốt hơn, **không tự chứng minh dữ liệu đã đúng với thực tế hoặc quan hệ nhân quả**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **đơn vị bản ghi (grain)**, phạm vi thời gian, khóa và số lượng dòng/cột của một DataFrame.
2. Phân biệt **kiểu pandas (dtype)** với **loại biến thống kê**: định danh, định tính danh nghĩa, định tính có thứ tự, nhị phân, định lượng rời rạc/liên tục và biến thời gian.
3. Tạo hồ sơ cột có **dtype, số không thiếu, số thiếu, tỷ lệ thiếu, số giá trị khác nhau** bằng pandas.
4. Tính và giải thích **COUNT, MIN, MAX, MEAN, MEDIAN, STD, các phân vị Q1/Q3** mà không nhầm đơn vị hoặc mẫu số.
5. Tóm tắt biến phân loại bằng **tần suất và tỷ trọng**, nhận biết nhóm nhỏ và mã lạ.
6. Kiểm tra nhanh phân phối theo thời gian, bản ghi trùng, giá trị bất thường và quan hệ giữa missing với phân khúc.
7. Viết một **bản nhận xét EDA có khả năng hành động**: điều đã quan sát, rủi ro có thể có, điều chưa biết và bước kiểm tra tiếp theo.

## 2. Lập hồ sơ dữ liệu khác phân tích KPI hoặc làm sạch dữ liệu thế nào?

| Hoạt động | Câu hỏi chủ đạo | Ví dụ đầu ra |
|---|---|---|
| **Data profiling** | Dữ liệu có gì, ở cấp nào, kiểu gì, thiếu/trùng ở đâu, phân phối ra sao? | 12 dòng; 8 cột; 1 đơn giá thiếu; thời lượng trung vị 2 ngày |
| **Làm sạch dữ liệu** | Sửa, chuẩn hóa hoặc cách ly giá trị sai theo quy tắc nào? | Xác minh đơn 30 ngày, khôi phục đơn giá từ nguồn, loại trùng có căn cứ |
| **Phân tích KPI** | Chỉ số kinh doanh được định nghĩa và tính thế nào? | Số đơn hoàn tất, giá trị thu thực tế, tỷ lệ hoàn |
| **Kiểm định giả thuyết** | Khác biệt quan sát được có tương thích với giả thuyết hay không? | Kiểm tra thời lượng thuê theo kênh với thiết kế mẫu phù hợp |
| **Dự báo** | Dữ liệu quá khứ giúp dự đoán điều gì ở tương lai? | Dự báo nhu cầu thuê tuần tới và đánh giá sai số |

Profiling thường phát hiện **triệu chứng**, chưa chẩn đoán nguyên nhân. Nếu số đơn ngày 06/11 bằng 0 trong bảng đã nhóm ngày, đó có thể là **không phát sinh đơn** hoặc **mất dữ liệu ingest**. Phải đối soát nguồn trước khi biến nhận xét EDA thành kết luận vận hành.

### 2.1. Luồng EDA ban đầu

~~~mermaid
flowchart TD
    A["Nhận câu hỏi kinh doanh, metadata nguồn"] --> B["Xác định grain và phạm vi"]
    B --> C["Kiểm tra shape, tên cột, dtype"]
    C --> D["Đếm missing, distinct, trùng khóa"]
    D --> E["Thống kê số, nhóm phân loại, thời gian"]
    E --> F["Quan sát ngoại lệ, lệch phân phối, phân khúc"]
    F --> G["Tách sự kiện quan sát khỏi giả thuyết"]
    G --> H["Báo cáo giới hạn và đề xuất kiểm tra tiếp"]
~~~

Nên **giữ bản raw** hoặc bản trích xuất có phiên bản. Tại bước lập hồ sơ, không tự đổi mọi `NaN` thành 0, không xóa ngoại lệ và không đổi tên loại biến trước khi biết quy tắc nghiệp vụ.

## 3. Câu hỏi cần chốt trước khi chạy `describe()`

Trước khi xem bảng thống kê, hỏi:

- **Một dòng là gì?** Một đơn thuê, một dòng sản phẩm trong đơn, một trạng thái đơn hay một sự kiện?
- **Khóa của dòng?** `booking_id` có bắt buộc duy nhất trong snapshot một dòng/đơn không?
- **Phạm vi:** gồm đơn nào, kỳ nào, khu vực nào; có phải toàn bộ dữ liệu hay một mẫu nhỏ?
- **Thời điểm:** ngày tạo, ngày thanh toán hay ngày hoàn tất? Múi giờ nào?
- **Biến số:** trường nào là định danh, số lượng, số tiền, trạng thái hay cờ?
- **Missing:** ô trống nghĩa là chưa biết, không áp dụng hay 0 thực sự?
- **Chính sách nguồn:** giá trị ngày thuê bằng 30 có hợp lệ không? Đơn giá thiếu có được phép không?
- **Mục tiêu dùng dữ liệu:** mô tả xu hướng, tính KPI, phân nhóm khách, kiểm định hay dự báo?

Nếu grain của bảng là **dòng sản phẩm**, `len(df)` đếm **dòng sản phẩm**, không phải số đơn. Nếu `customer_id` lặp vì khách thuê nhiều lần, đó là hiện tượng có thể đúng nghiệp vụ, **không phải bản ghi trùng cần xóa**.

## 4. Data contract và dữ liệu mẫu xuyên suốt

Dữ liệu sau đây **hoàn toàn giả định để thực hành**, không phải số liệu vận hành thực tế. Mỗi dòng đại diện cho **một đơn thuê** ở thời điểm tạo đơn trong tháng 11/2026 theo UTC; thông tin trạng thái được ghi nhận tại **một snapshot giả định sau kỳ dữ liệu**.

| Trường | Ý nghĩa nghiệp vụ | Kiểu logic mong muốn | Lưu ý profiling |
|---|---|---|---|
| `booking_id` | Mã đơn | Chuỗi định danh, duy nhất | Không cộng hoặc lấy trung bình mã; giữ định dạng |
| `customer_id` | Mã khách gắn với đơn | Chuỗi định danh, có thể thiếu | Distinct mã không tự bằng số người thực |
| `created_at` | Thời điểm tạo đơn | Datetime UTC | Ngày kinh doanh theo Việt Nam có thể khác ngày UTC |
| `channel` | Kênh tạo đơn | Danh nghĩa: app/web/partner | Mã mới cần được xác nhận |
| `status` | Trạng thái tại snapshot | Danh nghĩa: completed/cancelled/pending | Không coi completed là thanh toán thành công nếu chưa có bằng chứng |
| `rental_days` | Thời lượng thuê theo số ngày nguyên | Số nguyên nullable | Thiếu, phân vị và ngoại lệ |
| `daily_rate_vnd` | Đơn giá minh họa, VND/ngày | Số nguyên nullable | Là giá đơn vị, không phải tổng thu hoặc doanh thu |
| `is_returning` | Cờ đánh dấu đơn của khách quay lại | Boolean nullable | True/False/unknown khác nhau |

**Các quy tắc trong ví dụ** chỉ để kiểm tra và học EDA:

- `booking_id` được kỳ vọng duy nhất trong snapshot này.
- `rental_days` là số nguyên dương; **không tự kết luận 30 ngày là sai**, vì có thể là hợp đồng dài hạn.
- `daily_rate_vnd` là tiền VND/ngày, không có phần thập phân trong dữ liệu minh họa.
- `is_returning = <NA>` nghĩa là chưa xác định; không tự chuyển thành `False`.
- Cờ `is_returning` là **trường do nguồn gán dựa trên lịch sử có thể dài hơn bản trích xuất**. Chẳng hạn BK-010 có `is_returning=True` dù bảng 12 đơn này không chứa giao dịch C08 trước đó; không tự tính lại hay kết luận cờ sai chỉ từ một phần lịch sử.
- `status = completed` là tình trạng hoàn tất trong bản mẫu, **không có nghĩa tự động đã thu toàn bộ tiền**.
- Không có dữ liệu về hoàn tiền, giảm giá hoặc chi phí, nên không tính doanh thu hoặc lợi nhuận thực tế từ hai cột đơn giá và thời lượng.

### 4.1. Bảng 12 đơn giả định

| booking_id | customer_id | created_at (UTC) | channel | status | rental_days | daily_rate_vnd | is_returning |
|---|---|---|---|---|---:|---:|---|
| BK-001 | C01 | 01/11 09:00 | app | completed | 2 | 100000 | False |
| BK-002 | C02 | 01/11 10:00 | web | completed | 1 | 150000 | False |
| BK-003 | C01 | 02/11 11:00 | app | cancelled | 3 | 120000 | True |
| BK-004 | C03 | 02/11 14:00 | partner | completed | 2 | 200000 | False |
| BK-005 | C04 | 03/11 08:00 | web | completed | 4 | 180000 | False |
| BK-006 | C05 | 03/11 18:00 | app | completed | 1 | 100000 | False |
| BK-007 | C02 | 04/11 08:00 | web | pending | 2 | 170000 | True |
| BK-008 | C06 | 04/11 10:00 | app | completed | 3 | 190000 | False |
| BK-009 | C07 | 05/11 09:00 | partner | completed | *(thiếu)* | 210000 | *(chưa biết)* |
| BK-010 | C08 | 07/11 09:00 | web | completed | 1 | 160000 | True |
| BK-011 | C09 | 07/11 12:00 | app | completed | 2 | *(thiếu)* | False |
| BK-012 | *(thiếu)* | 08/11 16:00 | web | completed | **30** | 250000 | False |

Các mốc ngày trong bảng đều thuộc **năm 2026, UTC**.

Nhận xét chưa cần thống kê:

- BK-009 thiếu `rental_days` và `is_returning`.
- BK-011 thiếu `daily_rate_vnd`.
- BK-012 thiếu `customer_id`, đồng thời có thời lượng **30 ngày** cần xem xét bối cảnh.
- BK-003 và BK-007 là các **đơn khác nhau** của khách C01 và C02, không phải dòng trùng chỉ vì `customer_id` đã xuất hiện.

## 5. Tạo DataFrame pandas có thể chạy độc lập

Ví dụ dùng **pandas**, không tải file và không truy cập hệ thống bên ngoài. Chỉ cần môi trường Python đã cài pandas (và có thể thêm matplotlib nếu thực hành vẽ biểu đồ ở phần sau).

~~~python
import pandas as pd

df = pd.DataFrame({
    "booking_id": pd.Series([
        "BK-001", "BK-002", "BK-003", "BK-004",
        "BK-005", "BK-006", "BK-007", "BK-008",
        "BK-009", "BK-010", "BK-011", "BK-012",
    ], dtype="string"),
    "customer_id": pd.Series([
        "C01", "C02", "C01", "C03",
        "C04", "C05", "C02", "C06",
        "C07", "C08", "C09", None,
    ], dtype="string"),
    "created_at": pd.to_datetime([
        "2026-11-01T09:00:00Z",
        "2026-11-01T10:00:00Z",
        "2026-11-02T11:00:00Z",
        "2026-11-02T14:00:00Z",
        "2026-11-03T08:00:00Z",
        "2026-11-03T18:00:00Z",
        "2026-11-04T08:00:00Z",
        "2026-11-04T10:00:00Z",
        "2026-11-05T09:00:00Z",
        "2026-11-07T09:00:00Z",
        "2026-11-07T12:00:00Z",
        "2026-11-08T16:00:00Z",
    ], utc=True),
    "channel": pd.Series([
        "app", "web", "app", "partner",
        "web", "app", "web", "app",
        "partner", "web", "app", "web",
    ], dtype="string"),
    "status": pd.Series([
        "completed", "completed", "cancelled", "completed",
        "completed", "completed", "pending", "completed",
        "completed", "completed", "completed", "completed",
    ], dtype="string"),
    "rental_days": pd.Series([
        2, 1, 3, 2, 4, 1,
        2, 3, None, 1, 2, 30,
    ], dtype="Int64"),
    "daily_rate_vnd": pd.Series([
        100000, 150000, 120000, 200000,
        180000, 100000, 170000, 190000,
        210000, 160000, None, 250000,
    ], dtype="Int64"),
    "is_returning": pd.Series([
        False, False, True, False,
        False, False, True, False,
        None, True, False, False,
    ], dtype="boolean"),
})

assert df.shape == (12, 8)
assert df["booking_id"].is_unique
assert df["rental_days"].count() == 11
assert df["customer_id"].nunique(dropna=True) == 9

print(df.head(5).to_string(index=False))
~~~

Kiểu `Int64` (I hoa) là **số nguyên nullable của pandas**, giữ được `pd.NA`, khác với `int64` NumPy truyền thống. Kiểu `boolean` giữ được True/False/NA. Cột thời gian là timestamp có múi giờ **UTC**.

**Tại sao không đổi ngay mọi cột sang category?** Một số cột như `booking_id` là khóa định danh có gần như mỗi giá trị khác nhau. Một cột danh mục như `channel` có thể thích hợp với `category` sau khi kiểm tra tập nhãn, nhưng profiling nên ghi nhận nhãn thô trước khi chuẩn hóa.

## 6. Bước đầu: xem kích thước và tên cột

### 6.1. Số dòng, số cột và ý nghĩa

~~~python
print(df.shape)         # (12, 8)
print(len(df))          # 12 dòng
print(df.shape[1])      # 8 cột
print(df.size)          # 96 ô dữ liệu = 12 * 8
print(df.columns.tolist())
~~~

| Biểu thức | Trả về | Diễn giải đúng |
|---|---|---|
| `df.shape` | `(12, 8)` | 12 hàng và 8 cột của DataFrame |
| `len(df)` / `df.shape[0]` | `12` | 12 bản ghi theo grain **một dòng/đơn** |
| `df.shape[1]` | `8` | Có 8 thuộc tính/biến |
| `df.size` | `96` | Tổng số ô theo kích thước hình chữ nhật, bao gồm cả ô thiếu |
| `df.columns.tolist()` | Danh sách tám tên cột | Cần so với hợp đồng đầu vào |

**Cảnh báo:** `df.size` không phải số giá trị có dữ liệu; nó vẫn đếm ô `NA`. Và `len(df) = 12` không phải số **khách duy nhất** vì C01 và C02 mỗi người có hai đơn, một đơn không có mã khách.

### 6.2. Kiểm tra cột thiếu/thừa và tên cột trùng

~~~python
required = [
    "booking_id", "customer_id", "created_at",
    "channel", "status", "rental_days",
    "daily_rate_vnd", "is_returning",
]

missing_columns = sorted(set(required) - set(df.columns))
unexpected_columns = sorted(set(df.columns) - set(required))
duplicated_columns = df.columns[df.columns.duplicated()].tolist()

print("Cột thiếu:", missing_columns)       # []
print("Cột thừa:", unexpected_columns)    # []
print("Tên cột trùng:", duplicated_columns)  # []

assert not missing_columns
assert not duplicated_columns
~~~

Thêm cột không phải luôn là lỗi: một số hợp đồng cho phép mở rộng. Tuy nhiên, **không nên tự đưa cột chưa được xác nhận vào KPI**. Khi đọc CSV, một số trình đọc có thể tự đổi tên header bị trùng trước khi DataFrame được tạo; muốn kiểm tra header nguồn nguyên thủy cần quy trình ingest riêng.

### 6.3. Xem mẫu dữ liệu không thay cho profiling

~~~python
print(df.head(3))       # các dòng đầu
print(df.tail(3))       # các dòng cuối
print(df.sample(3, random_state=42))
~~~

Ba lệnh giúp **quan sát định dạng**, không đủ để kết luận phân phối. Nếu chỉ xem 5 dòng đầu, ta **không thấy** BK-012 với thời lượng 30 ngày và không biết toàn bộ bảng có bao nhiêu giá trị thiếu. Hãy kết hợp lấy mẫu với thống kê toàn cột và kiểm tra ở cấp bản ghi.

## 7. Bước hai: xác định kiểu pandas và loại biến thống kê

### 7.1. Kiểm tra dtype và số giá trị không thiếu

~~~python
print(df.dtypes)
df.info()
~~~

Kết quả `df.dtypes` phải phản ánh:

| Cột | Dtype pandas | Loại biến thống kê chính |
|---|---|---|
| booking_id | `string` | Định danh / nominal key |
| customer_id | `string` | Định danh / nominal key |
| created_at | `datetime64[ns, UTC]` | Thời điểm |
| channel | `string` | Danh mục không thứ tự |
| status | `string` | Danh mục không thứ tự |
| rental_days | `Int64` | Định lượng rời rạc |
| daily_rate_vnd | `Int64` | Định lượng tiền tệ theo đơn vị VND/ngày |
| is_returning | `boolean` | Biến nhị phân, có thể chưa biết |

Các phiên bản pandas có thể hiển thị chi tiết dtype khác nhau, nhưng **ý nghĩa logic** trong bảng phải được giữ nguyên.

### 7.2. Dtype khác loại biến: một phân biệt quan trọng

| Giá trị | Dtype có thể là | Loại biến | Có hợp lý khi tính mean? |
|---|---|---|---|
| `"C01"` | string / object | Mã định danh | **Không** |
| `"web"` | string / category | Danh nghĩa | **Không** |
| `"low" / "medium" / "high"` | category có thứ tự | Thứ bậc | Không tự coi khoảng cách giữa bậc là bằng nhau |
| `30` ngày | Int64 / int64 | Định lượng rời rạc | Có, nhưng phải xem phân phối |
| `250000` VND/ngày | Int64 / decimal | Định lượng | Có, nếu cùng đơn vị và cùng phạm vi |
| `True / False / NA` | boolean | Nhị phân | Mean có thể diễn giải là tỷ lệ True **trong các giá trị đã biết** |
| Timestamp UTC | datetime | Thời điểm | Thường dùng min/max, khoảng thời gian, nhóm theo kỳ |

Một mã bưu chính `"00123"` có thể toàn chữ số nhưng vẫn là **nhãn danh mục**, không phải biến số để so trung bình. Ngược lại, `rental_days` dù được nhập dưới dạng chuỗi `"2"` trong CSV vẫn là **đại lượng định lượng** cần parse theo quy tắc.

### 7.3. Tạo từ điển dữ liệu nhỏ

Trước EDA sâu, nên ghi:

- **Tên biến và định nghĩa**: `rental_days` là thời lượng tính theo ngày hay số ngày lịch?
- **Đơn vị**: VND/ngày, VND/đơn, giờ, mét...
- **Kiểu logic và miền**: nguyên dương, tập trạng thái hợp lệ, cờ nullable.
- **Grain và quan hệ khóa**: một dòng/đơn, nhiều đơn/khách.
- **Ý nghĩa missing**: không quan sát được, không áp dụng hoặc lỗi nạp.
- **Thời gian hiệu lực**: trạng thái là hiện tại hay tại thời điểm tạo đơn?
- **Owner và phiên bản định nghĩa**: ai xác nhận khi phát hiện giá trị lạ?

DataFrame có dtype kỹ thuật đúng chưa chắc dùng được để phân tích nếu **định nghĩa nghiệp vụ chưa rõ**.

## 8. Bước ba: số thiếu, tỷ lệ thiếu và số giá trị khác nhau

### 8.1. Lập bảng profiling từng cột

~~~python
column_profile = pd.DataFrame({
    "dtype": df.dtypes.astype(str),
    "non_null": df.notna().sum(),
    "missing": df.isna().sum(),
    "missing_pct": (df.isna().mean() * 100).round(2),
    "distinct_non_null": df.nunique(dropna=True),
})

print(column_profile.to_string())
~~~

Đối với bộ dữ liệu mẫu, các kết quả chính:

| Cột | Không thiếu | Thiếu | Tỷ lệ thiếu | Giá trị khác nhau, bỏ missing |
|---|---:|---:|---:|---:|
| booking_id | 12 | 0 | 0% | 12 |
| customer_id | 11 | 1 | **8,33%** | 9 |
| created_at | 12 | 0 | 0% | 12 |
| channel | 12 | 0 | 0% | 3 |
| status | 12 | 0 | 0% | 3 |
| rental_days | 11 | 1 | **8,33%** | 5 |
| daily_rate_vnd | 11 | 1 | **8,33%** | 10 |
| is_returning | 11 | 1 | **8,33%** | 2 |

Có **4 ô thiếu** trong toàn bảng 12 × 8 = 96 ô; tổng số ô không thiếu là **92**. Nếu chỉ tính tỷ lệ ô có giá trị, kết quả là:

\[
\text{Tỷ lệ ô có dữ liệu} = \frac{92}{96}\times100\% \approx 95{,}83\%.
\]

Con số này chỉ là **một mô tả kỹ thuật không trọng số**: mỗi trường được xem có trọng số bằng nhau. Nó **không** chứng minh dữ liệu đạt chuẩn chất lượng, vì một ô thiếu `customer_id` hoặc một ô thiếu đơn giá có thể ảnh hưởng lớn hơn nhiều đến một KPI cụ thể.

### 8.2. Tỷ lệ bản ghi có ít nhất một giá trị thiếu

~~~python
missing_cell_count = int(df.isna().sum().sum())
rows_with_any_missing = df.isna().any(axis=1)

print("Số ô thiếu:", missing_cell_count)       # 4
print("Dòng có ít nhất một ô thiếu:",
      int(rows_with_any_missing.sum()))         # 3
print("Tỷ lệ dòng có thiếu:",
      f"{rows_with_any_missing.mean():.2%}")     # 25.00%

print(df.loc[rows_with_any_missing, [
    "booking_id", "customer_id",
    "rental_days", "daily_rate_vnd", "is_returning",
]])
~~~

**Có 3/12 dòng (25%) chứa ít nhất một trường thiếu:** BK-009 (thiếu hai trường), BK-011 (thiếu một trường), BK-012 (thiếu một trường).

Vì BK-009 thiếu **hai ô**, số ô thiếu là **4**, khác với số dòng thiếu là **3**. Đừng cộng tỷ lệ thiếu từng cột rồi gọi đó là tỷ lệ bản ghi có lỗi; các lỗi có thể cùng xuất hiện trên một dòng.

### 8.3. `count()`, `nunique()` và `len()` không giống nhau

~~~python
print(len(df))                                    # 12 dòng
print(df["customer_id"].count())                 # 11 mã khách không thiếu
print(df["customer_id"].nunique(dropna=True))   # 9 mã khách khác nhau
print(df["booking_id"].nunique())                # 12 mã đơn khác nhau
~~~

Đây là **bốn câu hỏi khác nhau**. Chín giá trị customer_id khác nhau không tự chứng minh hệ thống có đúng chín **con người**; một người có thể có nhiều mã tài khoản, hoặc nhiều người có thể chia sẻ tài khoản tùy hệ thống. Đó là vấn đề định danh cần được xác minh.

### 8.4. Đừng chỉ xem tỷ lệ thiếu tổng thể

Missing có thể **không ngẫu nhiên**. Trong ví dụ:

- Cột `rental_days` thiếu ở BK-009 thuộc **partner**.
- Cột `daily_rate_vnd` thiếu ở BK-011 thuộc **app**.
- Cột `customer_id` thiếu ở BK-012 thuộc **web**.
- Cờ `is_returning` thiếu ở BK-009 thuộc **partner**.

~~~python
missing_by_channel = (
    df.assign(
        missing_duration=df["rental_days"].isna(),
        missing_rate=df["daily_rate_vnd"].isna(),
        missing_customer=df["customer_id"].isna(),
    )
    .groupby("channel", dropna=False, observed=True)
    .agg(
        orders=("booking_id", "size"),
        missing_duration=("missing_duration", "sum"),
        missing_rate=("missing_rate", "sum"),
        missing_customer=("missing_customer", "sum"),
    )
)

print(missing_by_channel)
~~~

Tỷ lệ thiếu `rental_days` của nhóm **partner** là **1/2 đơn = 50%**, mặc dù tỷ lệ toàn bảng chỉ **1/12 = 8,33%**. Nhưng nhóm partner chỉ có **hai quan sát**, nên kết luận về sự ổn định của quy trình partner còn rất bất định. Cần xem thêm dữ liệu kỳ khác hoặc đối soát nguồn trước khi kết luận đối tác này gây lỗi.

## 9. Bước bốn: thống kê ban đầu cho biến định lượng

### 9.1. Dùng `describe()` có chọn lọc

~~~python
numeric_cols = ["rental_days", "daily_rate_vnd"]

print(df[numeric_cols].describe())
~~~

Các chỉ số quan trọng:

| Thống kê | rental_days (ngày) | daily_rate_vnd (VND/ngày) |
|---|---:|---:|
| **count** | **11** | **11** |
| **mean** | **≈ 4,64** | **≈ 166.363,64** |
| **median (50%)** | **2** | **170.000** |
| **min** | **1** | **100.000** |
| **25% (Q1)** | **1,5** | **135.000** |
| **75% (Q3)** | **3** | **195.000** |
| **max** | **30** | **250.000** |

Kiểm tra các phân vị của đơn giá: 11 giá trị có thứ tự **100000, 100000, 120000, 150000, 160000, 170000, 180000, 190000, 200000, 210000, 250000**. Theo nội suy tuyến tính mặc định của pandas, Q1 nằm giữa 120000 và 150000 nên bằng **135000**; Q3 nằm giữa 190000 và 200000 nên bằng **195000**.

**Lưu ý:** `describe()` dùng `count` của các quan sát **không thiếu**, không tự coi missing là 0. Trung bình và phân vị cũng tính trên các quan sát khả dụng; điều này phải được báo rõ nếu missing tập trung ở nhóm đặc thù.

### 9.2. Trung bình khác trung vị thế nào?

Trong bộ dữ liệu:

\[
\text{Mean ngày thuê}
=
\frac{2+1+3+2+4+1+2+3+1+2+30}{11}
=
\frac{51}{11}
\approx 4{,}64.
\]

Trong khi **trung vị là 2 ngày**. Dữ liệu có một đơn **30 ngày**, khiến trung bình lớn hơn nhiều so với thời lượng thường thấy.

| Chỉ số | Trả lời điều gì? | Khi nào dễ bị hiểu lầm? |
|---|---|---|
| **Mean** | Bình quân số học của các giá trị không thiếu | Nhạy với ngoại lệ hoặc phân phối lệch |
| **Median** | Mốc giữa của dữ liệu có thứ tự | Không nói rõ giá trị ở đuôi phân phối |
| **Min/max** | Phạm vi quan sát được | Max có thể là hợp đồng đặc biệt hoặc lỗi |
| **Q1/Q3** | Phân vị 25% và 75% theo quy tắc nội suy | Cần chú ý kích thước mẫu và phương pháp tính |
| **Std** | Độ phân tán quanh mean | Nhạy với ngoại lệ; `Series.std()` mặc định dùng độ lệch chuẩn mẫu, `ddof=1` |

**Không xóa đơn 30 ngày chỉ vì nó làm trung bình trông khác mong đợi.** Trước tiên xác minh rằng hợp đồng 30 ngày có tồn tại và đúng phạm vi. Trong báo cáo quản lý, có thể đặt **mean và median cạnh nhau**, kèm phân vị và số quan sát.

### 9.3. Kiểm tra bằng các phép tính tường minh

~~~python
days = df["rental_days"].dropna().astype("float64")
rates = df["daily_rate_vnd"].dropna().astype("float64")

print("Số ngày quan sát:", days.count())       # 11
print("Tổng ngày quan sát:", days.sum())        # 51
print("Mean ngày:", days.mean())                # ≈ 4.63636
print("Median ngày:", days.median())            # 2.0
print("Min/max ngày:", days.min(), days.max()) # 1.0, 30.0
print("Q1/Q3 ngày:", days.quantile([.25, .75]))

print("Mean đơn giá:", rates.mean())            # ≈ 166363.64
print("Median đơn giá:", rates.median())        # 170000.0
print("Std đơn giá:", rates.std())              # Độ lệch chuẩn mẫu
~~~

Ở đây chuyển tạm `Int64` sang `float64` **sau khi bỏ missing** để minh họa thống kê. Với **số tiền rất lớn hoặc báo cáo tài chính phải chính xác tuyệt đối**, không dùng bước chuyển này làm quy trình quyết toán; hãy xử lý ở dạng số nguyên/decimal chính xác và kiểm soát sai số.

### 9.4. Giá trị bất thường theo quy tắc IQR

**IQR** (*interquartile range*) bằng \(Q3 - Q1\). Một quy tắc khám phá phổ biến gắn cờ những giá trị nằm ngoài:

\[
[Q1-1{,}5\times IQR,\;Q3+1{,}5\times IQR].
\]

Đối với `rental_days`:

- **Q1 = 1,5**, **Q3 = 3**, nên **IQR = 1,5**.
- Cận dưới là **−0,75** ngày; cận trên là **5,25** ngày.
- Đơn **30 ngày (BK-012)** được **gắn cờ** vì vượt 5,25.

~~~python
q1 = days.quantile(0.25)
q3 = days.quantile(0.75)
iqr = q3 - q1
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

outlier_days_mask = (
    df["rental_days"].lt(lower)
    | df["rental_days"].gt(upper)
).fillna(False)

print("Q1:", q1, "Q3:", q3, "IQR:", iqr)
print("Cận:", lower, upper)
print(df.loc[outlier_days_mask, [
    "booking_id", "rental_days", "status", "channel",
]])
# BK-012, 30 ngày
~~~

**Quy tắc IQR là một công cụ gắn cờ, không phải chứng nhận lỗi.** Trong dữ liệu nhỏ hoặc đa đỉnh, nhiều giá trị kinh doanh hợp lệ có thể bị coi là ngoại lệ. Nếu 30 ngày là gói thuê dài hạn hợp lệ, nên giữ bản ghi, phân tích phân nhóm và báo độ nhạy; nếu nhập sai, cần xác nhận và sửa tại nguồn.

### 9.5. Thống kê “độ nhạy” với và không với ngoại lệ

Nếu muốn cho thấy ảnh hưởng của BK-012 mà **không sửa dữ liệu nguồn**, tính hai kịch bản mô tả:

~~~python
mean_all = days.mean()
mean_without_30 = days[days.ne(30)].mean()

print(round(mean_all, 2))         # 4.64 ngày
print(round(mean_without_30, 2))  # 2.10 ngày
~~~

Khi bỏ quan sát 30 ngày, còn 10 giá trị với tổng 21 ngày, trung bình **2,10 ngày**. Đây là **phân tích độ nhạy**, không phải quyền tự loại đơn 30 ngày khỏi KPI chính thức. Người đọc cần biết phạm vi của mỗi kết quả.

## 10. Bước năm: thống kê biến phân loại và boolean

### 10.1. Tần suất theo kênh

~~~python
print(df["channel"].value_counts(dropna=False))
print(
    df["channel"].value_counts(
        normalize=True,
        dropna=False
    ).mul(100).round(2)
)
~~~

| channel | Số đơn | Tỷ trọng trên 12 đơn |
|---|---:|---:|
| **app** | 5 | **41,67%** |
| **web** | 5 | **41,67%** |
| **partner** | 2 | **16,67%** |
| **Tổng** | **12** | **100%** |

**`value_counts()` đếm số dòng thuộc từng nhãn**, không đếm khách duy nhất. Nếu một khách có hai đơn trong cùng kênh, cả hai vẫn được tính. Để tính số khách duy nhất theo kênh, phải xác minh định danh và dùng `nunique()` theo nhóm; tổng khách duy nhất các kênh có thể chồng lấn.

### 10.2. Tần suất trạng thái

~~~python
print(df["status"].value_counts(dropna=False))
~~~

Kết quả: **10 completed**, **1 cancelled**, **1 pending**.

Từ snapshot này, tỷ trọng đơn có trạng thái completed là **10/12 = 83,33%**. Nhưng **không gọi đó là tỷ lệ chuyển đổi từ lượt truy cập thành đơn**: mẫu số hiện tại chỉ có những đơn đã được tạo, không có số lượt truy cập đủ điều kiện. Hơn nữa, đơn `pending` có thể hoàn tất trong tương lai và mọi đơn không nhất thiết có cùng thời gian theo dõi.

### 10.3. Boolean có giá trị chưa biết

~~~python
print(df["is_returning"].value_counts(dropna=False))
print(df["is_returning"].mean())
~~~

Có **3 True**, **8 False**, **1 NA**. Giá trị `mean()` của boolean nullable là **3/11 ≈ 27,27% trên 11 đơn có cờ đã biết**. Nếu ép NA thành False, mẫu số chuyển thành 12 và kết quả thành 25%, phản ánh **một giả định nghiệp vụ khác**.

Cờ đang nằm ở **cấp đơn**, không phải cấp người dùng. Vì vậy không nên gọi 27,27% là **tỷ lệ khách hàng quay lại** nếu chưa loại trùng theo khách và xác định cách gán cờ ở cấp khách.

### 10.4. Bảng chéo giữa kênh và trạng thái

~~~python
counts = pd.crosstab(
    df["channel"],
    df["status"],
    dropna=False,
)

print(counts)
~~~

| channel | cancelled | completed | pending | Tổng |
|---|---:|---:|---:|---:|
| app | 1 | 4 | 0 | 5 |
| partner | 0 | 2 | 0 | 2 |
| web | 0 | 4 | 1 | 5 |
| **Tổng** | **1** | **10** | **1** | **12** |

Nhận xét mô tả có thể nói: “Trong snapshot giả định, cả hai đơn partner đã ở trạng thái completed”. **Không** kết luận kênh partner có hiệu quả vượt trội: chỉ có **n = 2**, mẫu nhỏ, có thể khác thời điểm tạo đơn hoặc nhóm khách; đây không phải thử nghiệm ngẫu nhiên hay bằng chứng nhân quả.

### 10.5. Nhãn phân loại mới và phân phối bất thường

Nếu `channel` xuất hiện `"APP"`, `"app "` hoặc `"social"`, trước hết:

1. Đếm **tập nhãn thô** và tần suất.
2. Kiểm tra với **data contract** và chủ nguồn.
3. Chỉ ánh xạ `APP/app ` thành `app` khi biết chúng tương đương.
4. Nhãn `social` mới phải được ghi nhận, không tự biến thành NA hoặc “other” một cách âm thầm.

Profiling giúp phát hiện sự thay đổi danh mục giữa các batch; bước chuẩn hóa thực sự nằm ở quy trình làm sạch có kiểm soát.

## 11. Bước sáu: kiểm tra thời gian và mức độ phủ theo ngày

### 11.1. Khoảng thời gian đang quan sát

~~~python
print(df["created_at"].min())  # 2026-11-01 09:00:00+00:00
print(df["created_at"].max())  # 2026-11-08 16:00:00+00:00
print(df["created_at"].isna().sum())  # 0
~~~

Khoảng từ **01/11 đến 08/11/2026 UTC** là **phạm vi sự kiện quan sát trong bản mẫu**, không tự chứng minh đây là một trích xuất đầy đủ của toàn bộ tháng 11. Khi mô tả dữ liệu tháng, phải ghi **thời điểm snapshot** và ngày tối đa nguồn được kỳ vọng gửi đến.

### 11.2. Số dòng đơn tạo mỗi ngày

~~~python
by_utc_day = (
    df.set_index("created_at")
    .sort_index()
    .resample("D")
    .size()
)

print(by_utc_day)
~~~

| Ngày UTC | Số bản ghi tạo đơn |
|---|---:|
| 01/11 | 2 |
| 02/11 | 2 |
| 03/11 | 2 |
| 04/11 | 2 |
| 05/11 | 1 |
| **06/11** | **0** |
| 07/11 | 2 |
| 08/11 | 1 |
| **Tổng** | **12** |

Ngày 06/11 không có dòng trong dữ liệu mẫu. **Không tự kết luận nhu cầu rơi về 0.** Có thể là ngày không phát sinh đơn, nguồn chưa nạp, bộ lọc không bao phủ hoặc lỗi ghi nhận. Phải đối soát số ngày dự kiến, watermark của pipeline và sự kiện tại nguồn.

### 11.3. Múi giờ là một phần của định nghĩa biến

Để xem ngày kinh doanh ở Việt Nam:

~~~python
local_day = (
    df["created_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.date
)

print(df.assign(local_day=local_day)[[
    "booking_id", "created_at", "local_day",
]])
~~~

BK-006 có thời điểm **03/11 18:00 UTC**, tương đương **04/11 01:00 tại Việt Nam**. Vì vậy, khi nhóm theo **ngày Việt Nam**, BK-006 thuộc **04/11**, không phải 03/11. Chuyển timezone **trước** khi nhóm kỳ; không thay nhãn ngày bằng tay.

### 11.4. Thời gian tạo đơn khác thời gian hoàn tất

Nếu phân tích hiệu quả đơn hoàn tất theo ngày, dùng `created_at` nhóm đơn có `status=completed` cho biết **ngày những đơn hiện đang completed được tạo**, không nhất thiết là **ngày chúng hoàn tất**. Muốn số đơn hoàn tất phát sinh mỗi ngày, cần **completed_at** hoặc lịch sử sự kiện đúng định nghĩa.

Đây là một ví dụ tại sao profiling phải ghi **ý nghĩa cột và trạng thái** trước khi đặt tên biểu đồ. Biểu đồ đúng về code có thể sai câu hỏi kinh doanh.

## 12. Bước bảy: kiểm tra trùng dữ liệu, khóa và tính nhất quán ban đầu

### 12.1. Trùng toàn bộ dòng khác trùng khóa

~~~python
print("Dòng giống hệt nhau:",
      int(df.duplicated().sum()))  # 0

print("Mã đơn lặp:",
      int(df["booking_id"].duplicated(keep=False).sum()))  # 0

print("Mã đơn thiếu:",
      int(df["booking_id"].isna().sum()))  # 0
~~~

Với mô hình **một dòng/đơn**, khóa `booking_id` phải không thiếu và duy nhất. Nếu bảng thực tế là **lịch sử trạng thái**, một `booking_id` có thể xuất hiện nhiều lần hợp lệ; cần khóa ghép như `(booking_id, event_id)`.

**Khách lặp không phải bản ghi lỗi:** C01 và C02 có nhiều đơn khác nhau, nên `customer_id` được phép lặp. Không dùng `df.drop_duplicates("customer_id")` để chuẩn hóa bảng đơn: thao tác đó xóa mất đơn hợp lệ và làm sai số lượng đơn.

### 12.2. Kiểm tra miền giá trị cơ bản

~~~python
allowed_channels = {"app", "web", "partner"}
allowed_statuses = {"completed", "cancelled", "pending"}

print(
    "Kênh lạ:",
    df.loc[~df["channel"].isin(allowed_channels), "channel"]
      .dropna().unique().tolist()
)  # []

print(
    "Trạng thái lạ:",
    df.loc[~df["status"].isin(allowed_statuses), "status"]
      .dropna().unique().tolist()
)  # []

invalid_days = (
    df["rental_days"].notna()
    & df["rental_days"].le(0)
).fillna(False)

invalid_rate = (
    df["daily_rate_vnd"].notna()
    & df["daily_rate_vnd"].lt(0)
).fillna(False)

print("Dòng có thời lượng không dương:",
      int(invalid_days.sum()))   # 0
print("Dòng có đơn giá âm:",
      int(invalid_rate.sum()))   # 0
~~~

Các phép kiểm tra này chỉ chứng minh **không phát hiện lỗi theo những quy tắc vừa nêu**. Chúng không xác nhận mọi giá trị đúng với hợp đồng thực tế: đơn 30 ngày có thể hợp lệ hoặc sai, đơn giá 250000 VND/ngày có thể đúng khoảng nhưng sai so với bảng giá, và thiếu mã khách có thể gây lỗi cho KPI khách hàng.

### 12.3. Không chuyển mọi “bất thường” thành lỗi

Phân biệt:

- **Lỗi theo hợp đồng:** `rental_days = -1` khi miền quy định dương.
- **Giá trị hiếm nhưng có thể hợp lệ:** `rental_days = 30` trong ví dụ.
- **Thiếu thông tin:** `daily_rate_vnd = NA` ở BK-011.
- **Không có bản ghi ngày:** 06/11 trong bản trích xuất, cần kiểm tra độ phủ.
- **Không tương thích ngữ nghĩa:** cộng `daily_rate_vnd` (đơn giá) rồi gọi là tổng doanh thu.

Quy trình đúng là **gắn cờ và điều tra**, không xóa mọi giá trị nằm ngoài IQR để “làm sạch phân phối”.

## 13. Vẽ biểu đồ ban đầu: chọn hình phù hợp với biến

Biểu đồ giúp nhìn phân phối và phát hiện nhóm bất thường, nhưng **không thay thế kiểm tra số**.

| Loại biến | Biểu đồ nên thử | Cần nhìn gì |
|---|---|---|
| Định lượng rời rạc/liên tục | Histogram, boxplot | Độ lệch, đa đỉnh, ngoại lệ, đuôi dài |
| Danh mục | Bar chart theo tần suất | Nhóm phổ biến/hiếm, giá trị lạ |
| Thời gian | Đường/điểm theo kỳ; cột theo ngày | Ngày trống, độ trễ, thay đổi theo kỳ |
| Định lượng theo danh mục | Boxplot theo nhóm, bảng Q1/Q3 và n | Khác biệt phân phối và kích thước mẫu |
| Hai biến định lượng | Scatter plot | Mối liên hệ thô, cụm/ngoại lệ, tính không tuyến tính |

### 13.1. Ví dụ vẽ histogram và boxplot

Khi có `matplotlib`, có thể chạy các đoạn sau trong môi trường Python của người học:

~~~python
import matplotlib.pyplot as plt

days_for_plot = df["rental_days"].dropna().astype("float64")

fig, ax = plt.subplots()
ax.hist(days_for_plot, bins=8)
ax.set(
    title="Phân phối thời lượng thuê (giả định)",
    xlabel="Ngày thuê",
    ylabel="Số đơn có giá trị ngày thuê",
)
plt.show()
~~~

Biểu đồ có thể cho thấy nhiều đơn 1–4 ngày và một đơn 30 ngày. Với mẫu chỉ **11 quan sát có ngày thuê**, hình dạng histogram phụ thuộc lựa chọn số bin; **không kết luận một quy luật phân phối ổn định** từ bộ dữ liệu nhỏ này.

~~~python
fig, ax = plt.subplots()
ax.boxplot(days_for_plot)
ax.set(
    title="Boxplot thời lượng thuê",
    ylabel="Ngày thuê",
)
plt.show()
~~~

Điểm được đánh dấu ngoài “râu” boxplot theo quy tắc IQR là **điểm cần xem lại**, không phải bằng chứng nhập sai.

### 13.2. Ví dụ biểu đồ tần suất theo kênh

~~~python
channel_counts = df["channel"].value_counts()

fig, ax = plt.subplots()
channel_counts.plot.bar(ax=ax)
ax.set(
    title="Số đơn tạo theo kênh (dữ liệu giả định)",
    xlabel="Kênh",
    ylabel="Số đơn",
)
plt.show()
~~~

Tên trục là **số đơn tạo**, không phải số khách hay tiền thu. Không tự đổi nhãn “số lượt mua” nếu chưa có trạng thái thanh toán phù hợp. Khi có missing trong danh mục, nên hiển thị tỷ lệ missing hoặc cột bổ sung chứ không để nó biến mất khỏi đồ thị.

### 13.3. Cách đọc biểu đồ có trách nhiệm

Bất kỳ hình EDA quan trọng nào cũng nên có:

- **Tiêu đề ghi rõ đại lượng**, đơn vị và thời kỳ.
- **Số quan sát n** và chính sách xử lý missing.
- Thời điểm chốt hoặc phiên bản dữ liệu khi số liệu có thể đến trễ.
- Giới hạn: mẫu nhỏ, dữ liệu lọc, phân khúc chồng lấn, sự kiện đang pending.
- Một câu mô tả **điều nhìn thấy**, tách biệt với **giả thuyết nguyên nhân**.

Ví dụ có thể nói: “Mẫu có đơn 30 ngày, khiến mean cao hơn median”. Không nên nói “khách hàng ngày càng thích thuê dài hạn” vì bảng này không có chuỗi so sánh đủ kỳ và không kiểm tra cơ cấu khách.

## 14. Tự động hóa hồ sơ dữ liệu cơ bản

Để tránh mỗi notebook tính theo một cách, có thể đóng gói một hàm đơn giản trả về **bảng hồ sơ cột**. Ví dụ này chỉ dùng API pandas, không tạo tệp hoặc kết nối mạng.

~~~python
def profile_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Mô tả cấu trúc và mức thiếu của mỗi cột hiện có."""
    if not frame.columns.is_unique:
        raise ValueError("Tên cột phải duy nhất trước khi profiling")

    n_rows = len(frame)

    result = pd.DataFrame(index=frame.columns)
    result["dtype"] = frame.dtypes.astype(str)
    result["non_null"] = frame.notna().sum()
    result["missing"] = frame.isna().sum()
    result["missing_pct"] = (
        frame.isna().mean().mul(100).round(2)
    )
    result["unique_non_null"] = frame.nunique(dropna=True)
    result["rows_in_dataset"] = n_rows

    return result


profile = profile_columns(df)
print(profile.to_string())
assert int(profile.loc["customer_id", "missing"]) == 1
assert int(profile.loc["booking_id", "unique_non_null"]) == 12
assert int(profile.loc["rental_days", "non_null"]) == 11
~~~

Để tạo bản báo cáo phân tích ban đầu, kết hợp hồ sơ cột với:

~~~python
numeric_summary = df[[
    "rental_days", "daily_rate_vnd"
]].describe()

channel_summary = df["channel"].value_counts(
    dropna=False
)

status_summary = df["status"].value_counts(
    dropna=False
)

quality_snapshot = {
    "rows": len(df),
    "columns": df.shape[1],
    "missing_cells": int(df.isna().sum().sum()),
    "rows_with_missing": int(df.isna().any(axis=1).sum()),
    "duplicate_booking_ids": int(
        df["booking_id"].duplicated(keep=False).sum()
    ),
    "distinct_identified_customers": int(
        df["customer_id"].nunique(dropna=True)
    ),
}

print(quality_snapshot)
~~~

**Bộ mã này tạo hồ sơ kỹ thuật sơ bộ, không phải chứng nhận dữ liệu đạt chuẩn sản xuất.** Trong pipeline thật còn cần kiểm tra phiên bản schema, chất lượng nguồn, mốc thời gian, tính tham chiếu, tính chính xác, độ phủ và ngưỡng phù hợp với KPI.

### 14.1. Khi dữ liệu rất lớn

Đối với bảng vài trăm triệu dòng, profiling toàn bộ các cột có thể tốn tài nguyên. Có thể:

1. Ưu tiên kiểm tra **schema, row count, null count** và các cột quan trọng trên toàn bộ dữ liệu khi hệ thống hỗ trợ.
2. Tính tần suất/quantile bằng công cụ thích hợp hoặc thống kê phân tán; ghi rõ **chính xác** hay **xấp xỉ**.
3. Lấy mẫu có thiết kế rõ để khám phá phân phối, nhưng không coi tỷ lệ từ mẫu là tỷ lệ chính xác của toàn nguồn.
4. Phân tầng theo thời gian, nguồn hoặc phân khúc để tránh bỏ sót nhóm nhỏ nhưng quan trọng.
5. Theo dõi biến động qua từng batch, không chỉ lập hồ sơ một lần.

**Mẫu ngẫu nhiên đơn giản** có thể bỏ sót gian lận hiếm hoặc lỗi chỉ xuất hiện ở một kênh; trong khi lấy mẫu toàn bộ ngày đầu có thể không đại diện cho tháng. Kết luận phải đi kèm **phương pháp lấy mẫu**.

## 15. Từ hồ sơ dữ liệu sang quyết định phân tích

### 15.1. Cách viết bản nhận xét EDA

Một nhận xét có ích nên tách bốn phần:

| Thành phần | Ví dụ từ bộ dữ liệu |
|---|---|
| **Quan sát** | “Có 12 dòng/8 cột; 11 dòng có ngày thuê; median 2 ngày, mean 4,64; BK-012 có 30 ngày.” |
| **Tác động có thể xảy ra** | “Mean nhạy với một đơn dài; tỷ lệ thiếu 8,33% ở ngày thuê làm thay đổi mẫu số.” |
| **Điều chưa biết** | “Đơn 30 ngày có hợp lệ? Thiếu dữ liệu là do nguồn hay nghiệp vụ? Có đủ toàn kỳ hay không?” |
| **Bước tiếp theo** | “Đối soát booking_id BK-012; xác minh các ô thiếu; kiểm tra độ phủ thời gian và định nghĩa KPI.” |

Một ghi chú EDA tốt **không thổi phồng** phát hiện mô tả thành chẩn đoán chắc chắn.

### 15.2. Khi nào có thể tiếp tục tính KPI?

Ví dụ muốn báo **số đơn tạo** và **số khách có mã** trong bản mẫu:

- **Số dòng đơn tạo:** 12 nếu đã xác nhận một dòng/một đơn và không có đơn bị thiếu do trích xuất.
- **Số mã khách duy nhất không thiếu:** 9, với **1 đơn không có customer_id**.
- **Số đơn completed tại snapshot:** 10, không phải số giao dịch thanh toán thành công.

Những chỉ số này có thể dùng như **thống kê về bản trích xuất**, kèm ngày chốt và giới hạn. Không đưa số “9 khách” lên dashboard toàn nền tảng nếu bản dữ liệu chỉ có 12 đơn giả định hoặc không bao phủ đầy đủ kỳ.

Để tính **giá trị đơn** `rental_days × daily_rate_vnd`, phải xác định quy tắc với hai dòng thiếu dữ liệu (BK-009, BK-011) và trạng thái đơn; không chỉ làm `fillna(0)` rồi cộng. Nếu còn phải tính **doanh thu thực thu**, cần nguồn giao dịch thanh toán/hoàn và quy tắc kế toán riêng.

### 15.3. EDA và suy luận thống kê là hai bước khác nhau

- **EDA mô tả** cho thấy app có 5 đơn và partner có 2 đơn; không chứng minh app “thu hút” khách tốt hơn vì không có mẫu số lượt truy cập và cách ghi kênh.
- **EDA phát hiện khác biệt** trạng thái theo kênh; chưa chứng minh lựa chọn kênh gây khác biệt. Các nhóm có thể khác nhau về thời gian quan sát, cấu trúc khách và sản phẩm.
- **EDA thấy ngoại lệ** 30 ngày; chưa chứng minh đó là hành vi bất thường, gian lận hoặc nhập sai.
- **EDA xem dữ liệu train** phải tách biệt bước đánh giá mô hình: không dùng nhãn hoặc thông tin thuộc tập test để quyết định toàn bộ quy trình tiền xử lý theo cách tạo rò rỉ dữ liệu.

Nếu câu hỏi tiếp theo là “thay đổi giao diện có tăng tỷ lệ hoàn tất đơn không?”, cần thiết kế thử nghiệm hoặc phương pháp nhân quả phù hợp. Hồ sơ dữ liệu giúp kiểm tra tiền đề nhưng **không thay thế kiểm định giả thuyết**.

## 16. Những lỗi phổ biến khi lập hồ sơ dữ liệu

| Sai lầm | Vì sao nguy hiểm | Cách phòng tránh |
|---|---|---|
| Đọc `df.shape` rồi gọi 12 là số khách | Một khách có nhiều đơn, thiếu mã khách | Xác nhận grain, `nunique(customer_id)` và tỷ lệ missing |
| Tin `df.dtypes` phản ánh đúng nghiệp vụ | ID có thể là số; tiền có thể bị đọc thành chuỗi | Có data dictionary và kiểm tra kiểu logic |
| Chỉ nhìn `head()` | Có thể bỏ sót ngoại lệ ở cuối file | `describe()`, toàn cột và mẫu ở nhiều vị trí |
| Nhầm `df.size` với số ô không thiếu | Size luôn bằng số dòng × số cột | Dùng `notna().sum()` để biết số có dữ liệu |
| Dùng `count()` thay `nunique()` để đếm khách | Count chỉ bỏ missing, không bỏ trùng | Chọn phép đếm đúng đối tượng |
| Tự điền 0 vào ngày thuê thiếu | Đổi “chưa biết” thành giá trị 0 | Giữ NA, phân loại nguyên nhân |
| Xóa đơn 30 ngày vì vượt IQR | Có thể xóa hợp đồng hợp lệ | Gắn cờ, xác minh nguồn, báo độ nhạy |
| Báo mean nhưng không báo median và n | Phân phối lệch bị che | Đưa mean, median, phân vị và số quan sát |
| Đếm category mà bỏ NA khỏi mẫu số | Tỷ trọng bị hiểu nhầm | Chọn `dropna=False` khi cần và nêu mẫu số |
| Cộng số khách distinct các kênh thành tổng | Khách có thể xuất hiện nhiều kênh | Tính distinct trên toàn tập hoặc định nghĩa nhóm độc quyền |
| Gọi `completed` là “đã thanh toán” | Trạng thái nghiệp vụ không đồng nghĩa thanh toán | Dùng đúng event/status và nguồn tiền |
| Gọi ngày không có dòng là “0 nhu cầu” | Có thể do thiếu log | Đối soát độ phủ ingest và dữ liệu nguồn |
| So tỷ trọng partner n=2 với app n=5 như kết luận chắc chắn | Mẫu nhỏ, thời gian và cơ cấu khác | Ghi n, hạn chế suy rộng, thu thập thêm dữ liệu |
| Coi tương quan hoặc chênh lệch nhóm là nhân quả | Yếu tố gây nhiễu chưa xử lý | Thiết kế phân tích/thử nghiệm thích hợp |
| Chỉ lập profile một lần | Schema và phân phối nguồn có thể trôi | Lập hồ sơ theo batch, theo dõi phiên bản và cảnh báo |

## 17. Bài tập thực hành

### Đề bài

Sử dụng **đúng bảng 12 đơn ở mục 4 và DataFrame tạo ở mục 5**, tất cả số liệu là giả định. Không cần tải dữ liệu khác.

1. Tính `df.shape`, `len(df)`, `df.size` và giải thích vì sao số dòng không bằng số khách duy nhất.
2. Phân loại `booking_id`, `channel`, `rental_days`, `daily_rate_vnd`, `created_at`, `is_returning` theo **loại biến thống kê**. Vì sao dtype không đủ để quyết định cách mô tả?
3. Có bao nhiêu **ô thiếu**, **dòng có ít nhất một ô thiếu**? Tỷ lệ dòng có missing là bao nhiêu?
4. Cột nào có missing và tỷ lệ bao nhiêu theo **mẫu số 12 dòng**?
5. `customer_id` có bao nhiêu giá trị không thiếu, bao nhiêu mã khác nhau? Điều này có đồng nghĩa biết chính xác số người mua hàng không?
6. Tính **mean, median, Q1, Q3, min, max** của `rental_days` và giải thích vì sao mean cao hơn median.
7. Theo quy tắc **1,5 × IQR**, đơn nào bị gắn cờ? Có nên xóa đơn đó ngay không?
8. Nếu chỉ tính trung bình ngày thuê trên **10 giá trị khác 30**, kết quả là bao nhiêu? Tại sao phải ghi rõ điều kiện loại?
9. Tạo bảng tần suất kênh và trạng thái. Có thể kết luận partner có kết quả tốt hơn app vì 2/2 completed không?
10. Tính tỷ lệ `is_returning=True` trên những dòng có cờ đã biết. Nếu coi NA là False, số đo thay đổi thế nào?
11. Tổng số dòng theo ngày UTC từ 01 đến 08/11 là gì? Ngày 06/11 có chắc chắn bằng 0 nhu cầu không?
12. Nếu BK-006 được tạo lúc **03/11 18:00 UTC**, ngày tạo theo giờ Việt Nam là ngày nào?
13. Nhận diện ít nhất ba rủi ro khi lấy `rental_days × daily_rate_vnd` làm “doanh thu tháng”.
14. Viết ba câu nhận xét EDA ngắn: một câu **quan sát**, một câu **giới hạn**, một câu **bước kiểm tra tiếp theo**.
15. Nếu dữ liệu sau này lên đến hàng triệu dòng, đề xuất cách profiling không quá tốn tài nguyên mà vẫn kiểm tra được các trường trọng yếu.

### Gợi ý tự đối chiếu

1. `(12, 8)`, 12 dòng và 96 ô. C01, C02 có nhiều đơn; một đơn thiếu mã khách.
2. Mã đơn là định danh; kênh là danh mục danh nghĩa; ngày thuê là định lượng rời rạc; đơn giá VND/ngày là định lượng; `created_at` là thời gian; `is_returning` là nhị phân nullable. Dtype chỉ là cách máy lưu, không tự cho ý nghĩa.
3. **4 ô thiếu**; **3 dòng** có thiếu (BK-009, BK-011, BK-012); tỷ lệ **3/12 = 25%**.
4. `customer_id`, `rental_days`, `daily_rate_vnd`, `is_returning`: mỗi cột thiếu **1/12 = 8,33%**.
5. **11 giá trị không thiếu, 9 mã khác nhau**; không chắc chắn là chín người thực nếu một người có nhiều tài khoản hoặc nguồn thiếu định danh.
6. `rental_days`: **mean 51/11 ≈ 4,64**, **median 2**, **Q1 1,5**, **Q3 3**, **min 1**, **max 30**. Giá trị 30 kéo mean lên.
7. IQR = 1,5; cận trên = **5,25**, cận dưới = **−0,75**; **BK-012** bị gắn cờ. Không xóa trước khi xác minh hợp đồng.
8. Tổng các giá trị còn lại là **21** trên **10** dòng, mean **2,10 ngày**. Đây là phân tích độ nhạy, không tự được công bố thay KPI chính thức.
9. Kênh app **5**, web **5**, partner **2**. Trạng thái completed **10**, cancelled **1**, pending **1**. Không kết luận partner tốt hơn từ nhóm n=2 và không có thiết kế so sánh.
10. **3 True, 8 False, 1 NA**; tỷ lệ trên quan sát đã biết **3/11 ≈ 27,27%**. Nếu coi NA là False thì **3/12 = 25%**, tức đổi giả định về dữ liệu chưa biết.
11. Số đơn UTC theo ngày: **2, 2, 2, 2, 1, 0, 2, 1**. Ngày 06/11 chưa chắc 0 nhu cầu; phải xem độ phủ dữ liệu.
12. **04/11/2026 tại Việt Nam** vì UTC+7.
13. Thiếu ngày thuê/đơn giá; `status` gồm cancelled/pending; đơn giá không phản ánh chiết khấu; không có dữ liệu thanh toán/hoàn; trạng thái tại snapshot khác thời điểm ghi nhận doanh thu.
14. Ví dụ: “12 đơn, median ngày thuê 2, có một đơn 30 ngày”; “mẫu nhỏ và một số trường thiếu nên mean có thể không đại diện”; “đối soát đơn 30 ngày, dữ liệu thiếu và tình trạng ingest trước khi sử dụng KPI”.
15. Kiểm schema, row count, null count trọng yếu trên toàn tập; dùng thống kê phân tán/xấp xỉ hoặc mẫu có phân tầng cho phân phối; lưu ngưỡng, nguồn, thời gian và đối soát theo batch.

## 18. Checklist trước khi chuyển từ EDA sang phân tích sâu

- [ ] Đã ghi **mục tiêu kinh doanh**, nguồn, phạm vi và thời điểm trích xuất.
- [ ] Đã xác định **mỗi dòng đại diện cho gì**, khóa duy nhất và các quan hệ với bảng khác.
- [ ] Đã xem `shape`, tên cột, số dòng, số cột và số ô dữ liệu.
- [ ] Đã đối chiếu schema với danh sách trường bắt buộc và phiên bản nguồn.
- [ ] Đã phân biệt **dtype** với **kiểu biến thống kê** và đơn vị đo.
- [ ] Đã tính **non-null, missing, tỷ lệ thiếu, distinct** theo cột và số dòng có thiếu.
- [ ] Đã kiểm tra tên mã/nhãn mới, khóa trùng và trường số không hợp lệ về miền.
- [ ] Đã mô tả biến số bằng **n, mean, median, Q1/Q3, min/max**, thêm độ lệch chuẩn khi phù hợp.
- [ ] Đã xem phân phối và ngoại lệ, **không tự xóa** giá trị hiếm.
- [ ] Đã mô tả biến phân loại bằng **tần suất và tỷ trọng**, có hiển thị missing khi cần.
- [ ] Đã xét khác biệt **cỡ mẫu và missing theo phân khúc**.
- [ ] Đã xác minh mốc thời gian, múi giờ, độ phủ và dữ liệu đến trễ.
- [ ] Đã đặt đúng tên cho KPI; không đánh đồng đơn tạo, đơn completed và giao dịch thu tiền.
- [ ] Đã ghi **điều quan sát**, **điều chưa biết** và **hành động tiếp theo** riêng biệt.
- [ ] Đã nêu giới hạn của mẫu nhỏ, thiên lệch chọn mẫu và sự khác biệt giữa mô tả/nhân quả.
- [ ] Có thể **chạy lại profiling** bằng mã và data contract cùng phiên bản, không chỉnh sửa raw âm thầm.

**Ghi nhớ:** EDA đáng tin bắt đầu từ **kích thước đúng, kiểu biến đúng và thống kê có mẫu số rõ**. `shape`, `dtypes`, `info()`, `isna()`, `nunique()`, `describe()`, `value_counts()` và biểu đồ là những công cụ mở đầu; chất lượng kết luận phụ thuộc vào việc hiểu grain, định nghĩa nghiệp vụ, giá trị thiếu, ngoại lệ và phạm vi dữ liệu. Một hồ sơ tốt không chỉ nói “dữ liệu có gì”, mà còn chỉ ra **có thể kết luận điều gì, chưa thể kết luận điều gì và cần kiểm tra gì tiếp theo**.
