# Chọn kiểu số, kiểu cho phép giá trị thiếu và category để tránh mất dữ liệu

Chuyển một cột dữ liệu sang kiểu nhỏ hơn có thể tiết kiệm bộ nhớ, nhưng cũng có thể làm mất giá trị, thay đổi kết quả tính toán hoặc che giấu dữ liệu sai. Một số ngày thuê bị chuyển sang `float64` khi có giá trị thiếu; mã khách `"000123"` mất ba số 0 đầu khi bị coi là số; giá trị kênh bán mới `"social"` bị biến thành thiếu khi ép vào tập `category` cũ. Những lỗi như vậy có thể khiến KPI, phân khúc khách hàng và mô hình dự báo sai mà chương trình vẫn tiếp tục chạy.

Bài học thuộc chương **NumPy và pandas nâng cao** của học phần **DATA_ANALYTICS**. Học phần tập trung chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ. Mục tiêu của bài này là biết **chọn kiểu dữ liệu theo ý nghĩa nghiệp vụ**, giữ được **giá trị thiếu**, quản lý **danh mục có kiểm soát** và chứng minh rằng thao tác tối ưu bộ nhớ không làm thay đổi dữ liệu cần phân tích.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kiểu vật lý** (cách lưu), **kiểu logic** (ý nghĩa) và **hợp đồng dữ liệu** (quy tắc hợp lệ).
2. Chọn giữa số nguyên, số thực, số nguyên nullable và biểu diễn số tiền phù hợp, tránh mất độ chính xác hoặc tràn phạm vi.
3. Phân biệt `None`, `np.nan`, `pd.NA` và `NaT`; dùng các dtype nullable như `Int64`, `Float64`, `boolean`, `string`.
4. Giải thích khi nào dùng `category`, khi nào không, và vì sao chuyển sang danh mục cố định có thể biến nhãn chưa biết thành missing.
5. Viết quy trình **kiểm tra thô → phát hiện sai định dạng → chuyển kiểu → kiểm tra miền → đối soát kết quả** bằng pandas/NumPy.
6. Chọn phép tổng hợp và xuất dữ liệu sao cho mẫu số, nhóm thiếu và ý nghĩa nghiệp vụ không bị thay đổi âm thầm.

## 2. Kiểu dữ liệu là một quyết định phân tích, không chỉ là tối ưu bộ nhớ

Giả sử bảng **bookings** có các cột `booking_id`, `rental_days`, `daily_rate_vnd`, `is_repeat` và `channel`. Mỗi dòng được quy định là **một đơn thuê**.

| Cột | Ví dụ từ file CSV | Kiểu logic phù hợp | Nguy cơ khi chọn sai |
|---|---|---|---|
| `booking_id` | `"000123"` | Chuỗi định danh | Ép sang số `123` làm mất số 0 đầu và sai khóa JOIN |
| `rental_days` | `"3"`, để trống | Số nguyên nullable, có kiểm tra miền | Ép sang `int64` không nhận missing; điền 0 tự ý làm sai thời lượng |
| `daily_rate_vnd` | `"125000"` | Số tiền nguyên VND hoặc decimal chính xác | `float32` có thể làm tròn; `float64` không biểu diễn chính xác mọi số thập phân |
| `is_repeat` | `"true"`, `"false"`, `"unknown"` | Boolean nullable nếu unknown nghĩa là chưa biết | Ép unknown thành False làm lệch tỷ lệ khách quay lại |
| `channel` | `"app"`, `"web"`, `"partner"` | Category nếu tập giá trị có kiểm soát | Nhãn mới biến thành missing khi ép vào bộ category cũ |

**Ba câu hỏi phải trả lời trước khi gọi `astype()`:**

1. **Giá trị nói về điều gì?** Mã định danh nhìn giống số nhưng không phải đại lượng số học.
2. **Có thể thiếu/không biết không?** Nếu có, dùng kiểu lưu được trạng thái chưa biết; không tự đồng nhất chưa biết với 0 hoặc False.
3. **Tập giá trị hợp lệ là gì?** Một số có thể đúng kiểu nhưng sai miền; một nhãn có thể chưa được cấu hình chứ không phải thiếu trong file nguồn.

~~~mermaid
flowchart LR
    A["Dữ liệu thô"] --> B["Xác nhận ý nghĩa và phạm vi"]
    B --> C["Kiểm tra missing / định dạng"]
    C --> D["Chọn dtype phù hợp"]
    D --> E["Kiểm tra miền và nhãn chưa biết"]
    E --> F["Đối soát số dòng, giá trị, nhóm"]
    F --> G["Tổng hợp, phân khúc, dự báo"]
~~~

Bất kỳ phép chuyển kiểu nào làm thay đổi số dòng, số giá trị thiếu, mã định danh hoặc độ chính xác tài chính đều cần được giải thích và ghi nhận.

## 3. Chọn kiểu số: số nguyên, số thực và độ chính xác

### 3.1. Các kiểu số trong NumPy

| Kiểu | Đặc tính | Dùng khi nào | Rủi ro cần kiểm tra |
|---|---|---|---|
| `np.int8` | Số nguyên có dấu, từ −128 đến 127 | Biến đếm rất nhỏ, đã xác minh giới hạn | Tràn phạm vi khi giá trị vượt 127 |
| `np.int16` | Số nguyên có dấu 16-bit | Biến đếm/phân loại mã số có phạm vi nhỏ | Giới hạn vẫn có thể quá hẹp |
| `np.int32` | Số nguyên có dấu 32-bit | Các đại lượng vừa phải, cần tiết kiệm bộ nhớ | Tổng hoặc phép nhân có thể vượt giới hạn |
| `np.int64` | Số nguyên có dấu 64-bit | Số lượng và tiền nguyên trong phạm vi an toàn | Vẫn hữu hạn; không chứa missing theo kiểu NumPy thường |
| `np.uint8`, `np.uint32`, ... | Số nguyên **không dấu** | Giá trị chắc chắn không âm, cần tối ưu bộ nhớ | Không biểu diễn được số âm hoặc mã lỗi âm |
| `np.float32` | Số thực 32-bit, độ chính xác khoảng 7 chữ số thập phân có nghĩa | Ma trận lớn khi sai số chấp nhận được | Làm tròn số nguyên lớn, tổng, tỷ lệ |
| `np.float64` | Số thực 64-bit, độ chính xác khoảng 15–16 chữ số có nghĩa | Phân tích số thực, thống kê thông thường | Không chính xác tuyệt đối với nhiều phân số thập phân |

Giới hạn cụ thể có thể kiểm tra bằng chính NumPy:

~~~python
import numpy as np

print(np.iinfo(np.int8))       # min=-128, max=127
print(np.iinfo(np.uint8))      # min=0, max=255
print(np.iinfo(np.int32))      # giới hạn số nguyên 32-bit
print(np.iinfo(np.int64))      # giới hạn số nguyên 64-bit

print(np.finfo(np.float32))    # thông tin độ chính xác và phạm vi
print(np.finfo(np.float64))
~~~

**Không chọn dtype chỉ vì dữ liệu hiện tại nhỏ.** Một cột số ngày thuê hôm nay có giá trị lớn nhất 30 có thể không dùng `int8` nếu nghiệp vụ dự kiến cho thuê dài hơn hoặc giá trị đầu vào có thể chưa được kiểm tra. Cần cân nhắc miền hợp lệ, giá trị tương lai và phép toán tiếp theo.

### 3.2. Hiểu mất độ chính xác khi giảm từ float64 xuống float32

`float32` không biểu diễn chính xác mọi số nguyên lớn. Ví dụ tự chứa:

~~~python
import numpy as np

so_nguyen = 16_777_217
so_float32 = np.float32(so_nguyen)

print(so_nguyen)          # 16777217
print(int(so_float32))    # 16777216
print(int(so_float32) == so_nguyen)  # False
~~~

**Một đơn vị đã mất** ngay từ lúc chuyển. Điều này đặc biệt nghiêm trọng nếu số được hiểu là **số tiền**, khóa định danh hoặc số đếm cần đối soát chính xác. Với các đại lượng đo lường thực như nhiệt độ, thời lượng dạng thực hoặc vector đặc trưng, `float32` có thể chấp nhận được khi đã kiểm tra sai số cho bài toán cụ thể.

Lưu ý khác: số thực dấu phẩy động là xấp xỉ nhị phân, nên:

~~~python
print(0.1 + 0.2 == 0.3)  # False
print(0.1 + 0.2)         # thường là 0.30000000000000004
~~~

Đừng dùng phép bằng tuyệt đối để so sánh kết quả tính số thực khi có sai số làm tròn. Với tính toán khoa học, có thể dùng `np.isclose()` kèm dung sai được xác định theo yêu cầu; với kế toán hoặc tiền tệ, **dung sai không tự thay thế quy tắc làm tròn tài chính**.

### 3.3. Số tiền: ưu tiên kiểu chính xác

Nếu doanh nghiệp giao dịch bằng VND nguyên, lưu **đồng** dưới dạng `int64` hoặc `Int64` thường dễ đối soát hơn dùng float. Với tiền có phần thập phân, có thể lưu **đơn vị nhỏ nhất** (số nguyên) hoặc dùng `decimal.Decimal` khởi tạo từ chuỗi:

~~~python
from decimal import Decimal

gia = Decimal("0.10")
phi = Decimal("0.20")
tong = gia + phi

print(tong)                          # 0.30
print(tong == Decimal("0.30"))       # True
~~~

Không khởi tạo từ `Decimal(0.1)` nếu muốn giữ đúng giá trị **0,1 theo hệ thập phân**, vì đối số float đã là xấp xỉ nhị phân. `Decimal` trong pandas thường cần xử lý qua kiểu `object` hoặc giải pháp decimal tương thích trong hệ lưu trữ; không mặc định có hiệu năng vector hóa như số NumPy.

Khi chọn số nguyên để lưu tiền:

- Kiểm tra **đơn vị**: đồng, nghìn đồng hay xu của một tiền tệ khác.
- Kiểm tra **phạm vi** không vượt giới hạn kiểu trong quá trình cộng và nhân.
- Xác định **quy tắc làm tròn** và xử lý thuế/chiết khấu.
- Không biến giá trị **thiếu tiền** thành tiền bằng 0 khi chưa có căn cứ.

### 3.4. Không downcast mù quáng

~~~python
import pandas as pd

so_luong = pd.Series([10, 120, 130], dtype="int64")

# 130 vượt giới hạn int8. Không ép xuống kiểu nhỏ mà không kiểm tra.
if (so_luong.min() >= np.iinfo(np.int8).min
        and so_luong.max() <= np.iinfo(np.int8).max):
    so_nho = so_luong.astype("int8")
else:
    so_nho = so_luong.copy()
    print("Không thể downcast an toàn sang int8")
~~~

Các API chuyển đổi khác nhau có thể phát hiện lỗi, làm tròn hoặc tạo kết quả ngoài mong đợi khi ép kiểu. **Kiểm tra min/max, khả năng chứa missing và độ chính xác** trước khi tối ưu bộ nhớ. Với số thực, cần so sánh sai số sau chuyển bằng điều kiện phù hợp với đại lượng, không chỉ nhìn `df.memory_usage()`.

## 4. Kiểu cho phép giá trị thiếu: không đồng nhất “không biết” với 0

### 4.1. Bốn biểu diễn missing thường gặp

| Biểu diễn | Thường gặp trong | Điểm cần nhớ |
|---|---|---|
| `None` | Đối tượng Python, cột object | Là giá trị Python; khi chuyển sang NumPy/pandas có thể làm thay đổi dtype |
| `np.nan` | Mảng NumPy số thực, pandas cũ | Là float NaN; mảng số nguyên NumPy thuần không thể chứa NaN |
| `pd.NA` | Các dtype nullable của pandas | Diễn đạt thiếu một cách nhất quán hơn với `Int64`, `Float64`, `boolean`, `string` |
| `pd.NaT` | Datetime/timedelta | Dấu hiệu thiếu của dữ liệu ngày/giờ |

**Missing không tự đồng nghĩa với chuỗi rỗng, số 0, False, “unknown” hay một nhãn khác.** Tất cả cần được giải thích theo data contract. Trong bài này, chuỗi `"unknown"` của biến `is_repeat` được *quy ước* là chưa biết; nhưng `"social"` trong `channel` là một **nhãn mới chưa được phê duyệt**, không phải giá trị thiếu ở nguồn.

Các phép so sánh trực tiếp với `pd.NA` có thể tạo kết quả chưa xác định:

~~~python
import pandas as pd

print(pd.NA == pd.NA)  # <NA>, không phải True
print(pd.isna(pd.NA))  # True

# Không dùng: if pd.NA: ...
# Thay vào đó dùng isna()/notna() hoặc xử lý trạng thái thiếu rõ ràng.
~~~

Để phát hiện missing, dùng `isna()`/`notna()`, không dùng `== pd.NA`.

### 4.2. Nullable integer: Int64 khác int64

NumPy integer thuần không giữ missing dưới dạng `np.nan`; pandas có thể tự chuyển cột số nguyên chứa missing sang `float64` khi suy luận dtype.

~~~python
import numpy as np
import pandas as pd

traditional = pd.Series([1, None, 3])
nullable = pd.Series([1, pd.NA, 3], dtype="Int64")

print(traditional.dtype)    # thường là float64 do có missing
print(nullable.dtype)       # Int64 (I hoa)
print(nullable.tolist())    # [1, <NA>, 3]

print(nullable.isna().sum())  # 1
print(nullable.sum())         # 4 (bỏ missing theo mặc định)
print(nullable.mean())        # 2.0
print(nullable.sum(min_count=3))  # <NA>, vì chỉ có 2 quan sát không thiếu
~~~

**Chữ hoa/chữ thường rất quan trọng:**

- `int64`: kiểu số nguyên NumPy thường, không chứa `pd.NA` theo cách của nullable extension dtype.
- `Int64`: kiểu số nguyên nullable của pandas, có thể chứa `pd.NA`.

Tương tự, `Float64` là kiểu nullable của pandas, khác `float64` NumPy ở cách biểu diễn và lan truyền missing. Chọn nullable dtype khi cần phân biệt **không quan sát được** và **giá trị đo bằng 0**.

### 4.3. Nullable boolean: ba trạng thái cần thiết

Biến `is_repeat` có thể nhận:

- `True`: khách được xác nhận là khách quay lại.
- `False`: được xác nhận không quay lại theo định nghĩa đã thỏa thuận.
- `pd.NA`: chưa đủ dữ kiện xác định.

~~~python
flag = pd.Series([True, False, pd.NA], dtype="boolean")

print(flag.dtype)          # boolean
print(flag.isna().sum())   # 1
print(flag.mean())         # 0.5, tính trong 2 giá trị đã biết
~~~

Tỷ lệ **0,5** là tỷ lệ `True` **trong nhóm quan sát đã biết**, không phải mặc nhiên là tỷ lệ trên cả ba người. Nếu làm báo cáo, nên ghi cả **mẫu số quan sát** và **tỷ lệ chưa biết**. Đổi NA thành False sẽ làm tỷ lệ trở thành `1/3`, tức một kết quả có ý nghĩa khác.

Các điều kiện boolean có missing nên được xử lý tường minh. Ví dụ, `flag.fillna(False)` hợp lệ về kỹ thuật nhưng chỉ phù hợp khi nghiệp vụ xác nhận **unknown được xem là False** cho quyết định đang xét.

### 4.4. Tổng hợp có thể che giấu missing

Nhiều phép tổng hợp pandas mặc định bỏ qua missing:

~~~python
values = pd.Series([pd.NA, pd.NA], dtype="Int64")

print(values.count())          # 0 giá trị không thiếu
print(values.sum())            # 0 trong thiết lập mặc định
print(values.sum(min_count=1)) # <NA>
~~~

Nếu cả một nhóm **không có dữ liệu tiền**, `sum() = 0` có thể bị hiểu sai là “thực sự không phát sinh tiền”. Với KPI tiền hoặc số lượng, cân nhắc dùng `min_count=1`, đếm số quan sát và ghi tỷ lệ thiếu để phân biệt hai trường hợp.

## 5. Category: tối ưu nhóm lặp nhưng phải bảo vệ nhãn chưa biết

`category` của pandas lưu một tập **nhãn danh mục** và các mã nội bộ đại diện cho chúng. Với những cột có nhiều dòng nhưng chỉ vài nhãn lặp lại (kênh, vùng, trạng thái hợp lệ), category có thể tiết kiệm bộ nhớ và hỗ trợ thứ tự phân loại.

| Tình huống | Nên dùng category? | Giải thích |
|---|---|---|
| `channel` có `app`, `web`, `partner` lặp nhiều lần | **Có thể nên** | Ít mức, lặp nhiều, đã có danh mục nghiệp vụ |
| Mức độ hài lòng `low`, `medium`, `high` | **Có**, có thể đặt `ordered=True` | Có thứ tự hợp lệ |
| `booking_id` gần như duy nhất mỗi dòng | **Thường không** | Cardinality cao, khó tiết kiệm bộ nhớ; mã là định danh |
| Chuỗi mô tả tự do hoặc tên sản phẩm rất đa dạng | **Cân nhắc** | Category có thể tốn overhead hoặc khó xử lý nhãn mới |
| `channel` đổi liên tục với nhãn chưa được phê duyệt | **Chỉ sau validation** | Ép thẳng có thể mất nhãn ngoài danh mục |

### 5.1. Điều gì xảy ra khi ép vào category cố định?

~~~python
import pandas as pd

channel_dtype = pd.CategoricalDtype(
    categories=["app", "web", "partner"],
    ordered=False,
)

source = pd.Series(["app", "web", "social"], dtype="string")
converted = source.astype(channel_dtype)

print(source.tolist())       # ['app', 'web', 'social']
print(converted.isna().sum())  # 1
print(converted.tolist())    # ['app', 'web', nan]
~~~

`"social"` không nằm trong tập cho phép nên kết quả ép kiểu có **missing**. Nếu không kiểm tra trước, người phân tích có thể kết luận “thiếu kênh” trong khi nguồn thực tế đã ghi một kênh mới. Đây là **mất thông tin do chuyển kiểu**.

Cách an toàn:

~~~python
allowed = {"app", "web", "partner"}
unknown_labels = source[source.notna() & ~source.isin(allowed)]

print(unknown_labels.tolist())  # ['social']

if not unknown_labels.empty:
    print("Có nhãn mới, cần xác nhận với chủ dữ liệu")
    # Chưa được phép coi toàn bộ cột category là đã hợp lệ.
~~~

Khi chủ dữ liệu xác nhận `social` là kênh hợp lệ, **cập nhật data contract/phiên bản** và danh sách categories. Nếu chính sách yêu cầu nhóm “other”, chỉ tạo “other” với quy tắc ánh xạ cụ thể và lưu được giá trị gốc để điều tra, không tự thay toàn bộ nhãn lạ bằng missing.

### 5.2. Category có thứ tự và không có thứ tự

~~~python
levels = pd.CategoricalDtype(
    categories=["low", "medium", "high"],
    ordered=True,
)

priority = pd.Series(["high", "low", "medium"], dtype="string").astype(levels)

print(priority.sort_values().tolist())  # ['low', 'medium', 'high']
print(priority.cat.codes.tolist())       # [2, 0, 1]
~~~

`ordered=True` chỉ phù hợp nếu các mức có **thứ tự nghiệp vụ**. Các kênh `app`, `web`, `partner` thường không có thứ tự lớn/nhỏ. Mã `cat.codes` chỉ là **mã nội bộ phụ thuộc danh sách category**, không phải đại lượng có thể đem tính trung bình hoặc dùng làm điểm rủi ro. Khi có missing, mã nội bộ có thể là **−1**; không được hiểu −1 là một bậc hợp lệ.

### 5.3. Missing, nhóm không xuất hiện và hành vi groupby

~~~python
grouped = pd.DataFrame({
    "channel": pd.Series(
        ["app", "app", "web"],
        dtype="string",
    ).astype(channel_dtype),
    "orders": [1, 1, 1],
})

print(
    grouped.groupby("channel", observed=True)["orders"].sum()
)
# Chỉ gồm các nhóm quan sát được: app=2, web=1
~~~

Tham số `observed=True` yêu cầu chỉ hiển thị các nhóm category thật sự xuất hiện. `observed=False` có thể hiển thị cả category **partner** dù không có bản ghi; với phép SUM, nhóm không quan sát có thể hiện **0**. Cần phân biệt **nhóm không phát sinh bản ghi** với **nhóm có dữ liệu bị thiếu**. Đặt `observed` tường minh giúp tránh phụ thuộc vào giá trị mặc định thay đổi theo phiên bản pandas.

Khi có missing trong cột nhóm, `groupby` thường bỏ chúng theo mặc định; có thể dùng `dropna=False` khi cần báo cáo phần thiếu và kiểm tra hành vi theo phiên bản/kiểu. Đối với dashboard, nên **báo tỷ lệ thiếu và nhãn mới chưa hợp lệ riêng**, không nhét chúng vào cùng một mục “khác” mà thiếu giải thích.

## 6. Dữ liệu thực hành: tám đơn thuê có lỗi được cài có chủ đích

Ví dụ xuyên suốt dưới đây là **dữ liệu học tập giả định**, không phải dữ liệu thực tế của bất kỳ nền tảng nào. Mỗi dòng là **một đơn thuê**, đơn giá tính bằng **VND/ngày**. Dữ liệu được đọc như chuỗi để giữ nguyên biểu diễn nguồn.

| booking_id | rental_days | daily_rate_vnd | is_repeat | channel |
|---|---:|---:|---|---|
| B001 | 3 | 125000 | true | app |
| B002 | 2 | 180000 | false | web |
| B003 | *(trống)* | 200000 | unknown | app |
| B004 | 5 | 150000 | true | partner |
| B005 | 4 | 250000 | false | app |
| B006 | 2 | **unknown** | true | web |
| B007 | 1 | 500000 | *(trống)* | **social** |
| B008 | **−1** | 100000 | false | app |

**Data contract dùng riêng trong ví dụ:**

- `booking_id` là **chuỗi định danh**, duy nhất; không chuyển sang kiểu số.
- `rental_days` là **số nguyên trong khoảng 1–30**, bắt buộc có giá trị.
- `daily_rate_vnd` là **số nguyên trong khoảng 50.000–1.000.000**, bắt buộc có giá trị. Đây chỉ là khoảng minh họa, không phải quy định giá thuê chung.
- `is_repeat` có `true`, `false`, `unknown` hoặc ô trống. Hai trường hợp sau được **quy ước là chưa biết**, lưu dưới dạng nullable boolean; không tự biến thành False.
- `channel` có các nhãn được **phê duyệt ban đầu** là `app`, `web`, `partner`. Nhãn `social` chưa được xác nhận, phải gắn cờ trước khi chuyển thành category.
- `rental_days` và `daily_rate_vnd` chỉ chấp nhận biểu diễn chữ số số nguyên và dấu âm tùy chọn. Dấu âm hợp lệ về **cú pháp số**, nhưng sai **miền nghiệp vụ** đối với số ngày.
- **Giá trị trước giảm giả định** của một đơn, nếu tất cả đầu vào đạt quy tắc, bằng `rental_days × daily_rate_vnd`. Đây **không phải doanh thu đã thu**, vì dữ liệu không có trạng thái thanh toán, giảm giá, hủy đơn hoặc hoàn tiền.

Có bốn bản ghi cần xử lý trước khi dùng cho phép tính giá trị: **B003** thiếu số ngày, **B006** sai kiểu đơn giá, **B007** có kênh ngoài hợp đồng, **B008** có số ngày âm. B003 và B007 đồng thời có `is_repeat` chưa biết; trong contract này, missing boolean **được phép** và được ghi riêng, không tự động coi là lỗi chặn.

## 7. Thực hành chuyển kiểu an toàn bằng pandas/NumPy

Đoạn mã sau tự tạo dữ liệu trong bộ nhớ nên **không cần file hay nguồn bên ngoài**. Nó cũng thực hiện một số phép kiểm tra có thể chạy lại. Nội dung dành cho môi trường Python có **pandas** và **NumPy**.

### 7.1. Nạp và giữ bản thô

~~~python
import numpy as np
import pandas as pd

raw = pd.DataFrame({
    "booking_id": [
        "B001", "B002", "B003", "B004",
        "B005", "B006", "B007", "B008",
    ],
    "rental_days": ["3", "2", "", "5", "4", "2", "1", "-1"],
    "daily_rate_vnd": [
        "125000", "180000", "200000", "150000",
        "250000", "unknown", "500000", "100000",
    ],
    "is_repeat": [
        "true", "false", "unknown", "true",
        "false", "true", "", "false",
    ],
    "channel": [
        "app", "web", "app", "partner",
        "app", "web", "social", "app",
    ],
}, dtype="string")

assert raw.shape == (8, 5)
assert raw["booking_id"].is_unique
print(raw.dtypes)
~~~

Nạp mọi trường dưới dạng `string` tại bước này giúp kiểm tra giá trị **trước** khi chuyển. Với file CSV thực tế, có thể dùng `pd.read_csv(..., dtype="string")` kết hợp cấu hình encoding, delimiter và biểu diễn missing phù hợp; dữ liệu đang dùng trong bài là DataFrame tự tạo để đảm bảo chạy độc lập.

### 7.2. Phân biệt thiếu, sai cú pháp và sai miền ở cột số

~~~python
# 1. Chuẩn hóa khoảng trắng; ô trống là missing theo hợp đồng.
days_text = raw["rental_days"].str.strip().replace("", pd.NA)
rate_text = raw["daily_rate_vnd"].str.strip().replace("", pd.NA)

# 2. Cú pháp số nguyên có thể có dấu âm.
days_format_ok = days_text.str.fullmatch(r"-?[0-9]+").fillna(False)
rate_format_ok = rate_text.str.fullmatch(r"-?[0-9]+").fillna(False)

# 3. Chỉ chuyển những giá trị đúng cú pháp.
days_num = pd.to_numeric(
    days_text.where(days_format_ok),
    errors="coerce",
).astype("Int64")

rate_num = pd.to_numeric(
    rate_text.where(rate_format_ok),
    errors="coerce",
).astype("Int64")

# 4. Kiểm tra miền sau khi có kiểu số.
days_domain_ok = days_num.between(1, 30).fillna(False)
rate_domain_ok = rate_num.between(
    50_000, 1_000_000
).fillna(False)

missing_days = days_text.isna()
invalid_days_format = days_text.notna() & ~days_format_ok
bad_days_domain = days_num.notna() & ~days_domain_ok

missing_rate = rate_text.isna()
invalid_rate_format = (
    rate_text.notna() & (~rate_format_ok | rate_num.isna())
)
bad_rate_domain = rate_num.notna() & ~rate_domain_ok

print("Thiếu số ngày:", int(missing_days.sum()))        # 1, B003
print("Sai định dạng giá:", int(invalid_rate_format.sum()))  # 1, B006
print("Số ngày ngoài miền:", int(bad_days_domain.sum()))    # 1, B008
~~~

**Giải thích:**

- B003 có chuỗi rỗng; nó là **missing**, không phải số 0.
- B006 có `unknown` ở giá; đây là **giá trị thô đã biết nhưng sai biểu diễn số**, không được ghi nhận là thiếu gốc.
- B008 có `-1`; nó **đúng cú pháp số nguyên** nhưng **sai miền 1–30 ngày**.
- `errors="coerce"` chỉ là công cụ đưa giá trị chuyển đổi không được về NA để phát hiện. Nó **không tự sửa được dữ liệu**. Phải giữ bản raw và cờ lỗi.

Để xử lý số tiền rất lớn hoặc biểu diễn có dấu phân cách hàng nghìn, cần thêm kiểm tra tràn số và quy tắc parsing theo nguồn. Không thay `Int64` bằng `float32` chỉ để có thể chứa missing.

### 7.3. Chuyển boolean ba trạng thái

~~~python
repeat_text = (
    raw["is_repeat"]
    .str.strip()
    .str.lower()
    .replace({"": pd.NA, "unknown": pd.NA})
)

allowed_repeat_tokens = (
    repeat_text.isna()
    | repeat_text.isin(["true", "false"])
)
bad_repeat_token = ~allowed_repeat_tokens

repeat_bool = (
    repeat_text
    .map({"true": True, "false": False})
    .astype("boolean")
)

print(repeat_bool.dtype)              # boolean
print(int(repeat_bool.isna().sum()))   # 2, B003 và B007
print(int(bad_repeat_token.sum()))     # 0
~~~

Nếu nguồn xuất hiện `"yes"` hoặc `"1"`, không nên tự suy chúng đồng nghĩa `true`. **Phải gắn cờ nhãn không được định nghĩa** hoặc bổ sung mapping được chủ dữ liệu chấp nhận. Số lượng nullable boolean chưa biết phải được trình bày khi tính tỷ lệ khách quay lại.

### 7.4. Xác minh nhãn trước khi tạo category

~~~python
allowed_channels = ["app", "web", "partner"]
channel_text = raw["channel"].str.strip().str.lower()

# Những giá trị không nằm trong tập được duyệt phải được báo riêng.
bad_channel = ~channel_text.isin(allowed_channels)

channel_dtype = pd.CategoricalDtype(
    categories=allowed_channels,
    ordered=False,
)

# Chỉ đưa nhãn đã biết vào cột category, giữ raw để truy vết.
channel_cat = (
    channel_text
    .where(~bad_channel, pd.NA)
    .astype(channel_dtype)
)

print(int(bad_channel.sum()))       # 1: B007 có channel='social'
print(channel_cat.dtype)            # category
print(channel_cat.isna().sum())     # 1 do nhãn bị cách ly
~~~

Ở đây `channel_cat` bị thiếu do chuyển đổi có kiểm soát, **khác với** việc file gốc thiếu kênh. Nhờ giữ `raw["channel"]` và `bad_channel`, người phân tích có thể báo đúng nguyên nhân: **nhãn mới chưa được chấp nhận**.

### 7.5. Tổng hợp cờ lỗi và tạo DataFrame đã định kiểu

~~~python
typed = pd.DataFrame({
    "booking_id": raw["booking_id"],
    "rental_days": days_num,
    "daily_rate_vnd": rate_num,
    "is_repeat": repeat_bool,
    "channel": channel_cat,
})

issues = pd.DataFrame({
    "booking_id": raw["booking_id"],
    "missing_days": missing_days,
    "invalid_days_format": invalid_days_format,
    "bad_days_domain": bad_days_domain,
    "missing_rate": missing_rate,
    "invalid_rate_format": invalid_rate_format,
    "bad_rate_domain": bad_rate_domain,
    "bad_repeat_token": bad_repeat_token,
    "bad_channel": bad_channel,
})

error_columns = [c for c in issues.columns if c != "booking_id"]
issues["has_error"] = issues[error_columns].any(axis=1)

print(issues.loc[issues["has_error"], "booking_id"].tolist())
# ['B003', 'B006', 'B007', 'B008']

print(typed.dtypes)
# booking_id         string
# rental_days         Int64
# daily_rate_vnd      Int64
# is_repeat         boolean
# channel          category

valid = typed.loc[~issues["has_error"]].copy()
quarantine_raw = raw.loc[issues["has_error"]].copy()

assert len(raw) == 8
assert int(issues["has_error"].sum()) == 4
assert len(valid) == 4
assert int(repeat_bool.isna().sum()) == 2
~~~

Trong các dòng **đạt những quy tắc đã khai báo**, có B001, B002, B004 và B005. Những dòng cần cách ly được **giữ ở dữ liệu raw**, không được âm thầm xóa khỏi nguồn hoặc đổi thành giá trị 0.

Bản `typed` vẫn chứa B008 với `rental_days = -1` vì chuyển kiểu nguyên chỉ xác thực **định dạng**, không sửa miền; bản ghi đó phải bị chặn khỏi phép tính bằng cờ `has_error`.

**Quan trọng:** `valid` ở đây chỉ là “hợp lệ theo các quy tắc của ví dụ”, chưa có xác minh trạng thái thanh toán, số đơn thực sự hoàn tất hoặc độ đầy đủ của nguồn. Không gọi kết quả tính từ `valid` là doanh thu thực tế hay tổng đơn toàn hệ thống.

## 8. Tổng hợp sau chuyển kiểu mà không đánh mất mẫu số

### 8.1. Tính giá trị đơn giả định từ các dòng đạt quy tắc

~~~python
valid["gross_vnd"] = (
    valid["rental_days"] * valid["daily_rate_vnd"]
).astype("Int64")

print(
    valid[["booking_id", "channel", "gross_vnd"]]
    .to_string(index=False)
)
# B001 app       375000
# B002 web       360000
# B004 partner   750000
# B005 app      1000000

print(int(valid["gross_vnd"].sum()))  # 2485000

by_channel = (
    valid.groupby("channel", observed=True)["gross_vnd"]
    .sum(min_count=1)
)
print(by_channel)
# app        1375000
# web         360000
# partner     750000
~~~

Tổng là **2.485.000 VND giá trị trước giảm trên bốn bản ghi đủ điều kiện của ví dụ**. Không suy rộng sang tám bản ghi gốc khi bốn bản ghi đã bị cách ly. Giá trị B001 + B005 ở nhóm app là **375.000 + 1.000.000 = 1.375.000 VND**.

Đặc biệt, **không gọi đây là “doanh thu”**: dữ liệu chưa có trạng thái thanh toán hay hoàn tiền. Khi tính KPI thực tế, phải xác định mẫu số, nghiệp vụ hoàn tất và ảnh hưởng của việc loại dữ liệu lỗi.

### 8.2. Báo mẫu số khi tính tỷ lệ boolean

~~~python
repeat_observed = valid["is_repeat"].count()
repeat_true = valid["is_repeat"].sum()

print(repeat_observed)                  # 4 quan sát đã biết
print(int(repeat_true))                # 2 khách/đơn được gắn True
print(float(valid["is_repeat"].mean())) # 0.5
~~~

Ở dữ liệu minh họa, `is_repeat` là **cờ trên đơn thuê**, nên tỷ lệ tính trên `valid` là **tỷ lệ dòng đơn có cờ True trong các dòng hợp lệ**, không phải tỷ lệ **người dùng** quay lại (vì chưa có dữ liệu định danh khách đủ để khử trùng lặp).

Nếu cần tỷ lệ theo toàn bộ tám dòng, phải quyết định cách xử lý bốn dòng lỗi và hai cờ missing. Không tự thay missing bằng False hoặc đưa dòng lỗi vào phép tính mà không báo.

### 8.3. Khi nào giữ category chưa xuất hiện?

Giả sử trong một batch chỉ có app và web, còn partner là category được phê duyệt nhưng **không xuất hiện**. Một bảng báo cáo có thể muốn hiển thị partner = 0 để dễ so sánh giữa các kỳ. Khi đó dùng `observed=False` hoặc tái lập đầy đủ tập nhãn theo quy tắc dashboard.

Ngược lại, khi khám phá phân khúc, `observed=True` giúp tránh nhầm những category **không quan sát** với các nhóm có bản ghi thực. Trong cả hai trường hợp, **nhãn ngoài hợp đồng phải có cảnh báo riêng**.

## 9. Kiểm tra không mất dữ liệu trong một pipeline thật

Việc `df.astype(...)` chạy xong không chứng minh an toàn. Nên có báo cáo **trước và sau chuyển kiểu**.

| Kiểm tra | Vì sao cần? | Ví dụ cách kiểm |
|---|---|---|
| **Số dòng** | Chuyển kiểu không được làm mất dòng không được phép | `len(raw)` so với `len(typed)` |
| **Tên cột và grain** | Không đổi ý nghĩa bảng | `columns`, tính duy nhất của khóa nếu hợp đồng yêu cầu |
| **Số missing theo cột** | Giá trị mới thành NA cần có lý do | `isna().sum()` và cờ parse lỗi |
| **Nhãn chưa biết** | Category cố định có thể làm mất nhãn mới | `~source.isin(allowed)` trước `astype(category)` |
| **Min/max số nguyên** | Downcast hoặc biểu diễn không đủ phạm vi | `np.iinfo(dtype)`, min/max nguồn |
| **Sai số số thực** | Float32/float64 có thể thay độ chính xác | Độ lệch tuyệt đối/tương đối trên dữ liệu cần dùng |
| **Tổng theo cohort/nhóm** | Phép tính có thể bỏ NA hoặc thay mẫu số | Đối soát nhóm, `count()`, `sum(min_count=1)` |
| **Xuất rồi đọc lại** | CSV/Parquet hoặc công cụ khác có thể đổi dtype | Kiểm schema và giá trị trên bản round-trip |

### 9.1. Ghi rõ dữ liệu missing khác dữ liệu chuyển kiểu thất bại

Có ba tình huống không được nhập làm một:

1. **Missing ở nguồn:** ví dụ chuỗi rỗng của B003.
2. **Không parse được:** ví dụ `"unknown"` trong đơn giá của B006.
3. **Không thuộc miền cho phép:** ví dụ `-1` ngày thuê của B008 hoặc kênh `social` chưa được duyệt.

Cả ba có thể khiến bản ghi không thể dùng cho một KPI, nhưng **cách sửa và nguyên nhân** khác nhau. Nên ghi ít nhất mã dòng/khóa, trường, nguyên nhân, giá trị gốc, batch và người xử lý.

### 9.2. Không để lỗi kiểu bị che trong phép tính tổng hợp

Ví dụ, nếu chuyển `daily_rate_vnd` bằng `errors="coerce"` rồi cộng ngay, pandas có thể **bỏ qua** bản ghi không parse được. Tổng trông có vẻ hợp lệ nhưng đã thiếu giao dịch.

Với các chỉ số quan trọng:

- Chặn hoặc cách ly các dòng sai kiểu/miền theo chính sách.
- Báo **tỷ lệ dòng bị loại**, phân khúc và mức độ ảnh hưởng có thể có.
- Đếm mẫu số sau mỗi bộ lọc; giải thích vì sao nó thay đổi.
- Đối chiếu tổng với hệ thống nguồn hoặc bản xuất có thẩm quyền khi có thể.

Nếu bản ghi sai kiểu tập trung ở nhóm sản phẩm giá cao, việc loại chúng có thể tạo **thiên lệch có hệ thống**, không phải thiếu ngẫu nhiên. “Dữ liệu sạch hơn” không tự động có nghĩa “kết luận ít thiên lệch hơn”.

### 9.3. Bộ nhớ là tiêu chí phụ, tính đúng là điều kiện chính

~~~python
print(raw.memory_usage(deep=True).sum())
print(typed.memory_usage(deep=True).sum())
~~~

Kết quả phụ thuộc vào số lượng dòng, độ dài chuỗi, phiên bản pandas và cách lưu. `category` thường hữu ích khi ít nhãn lặp nhiều lần; trên bảng chỉ có tám dòng hoặc cột gần như toàn giá trị duy nhất, mức tiết kiệm có thể rất nhỏ, thậm chí không có.

Không quyết định dùng `category` hoặc `float32` chỉ vì một bản thử có số byte thấp hơn. Phải bảo đảm **giá trị chính xác, missing đúng nghĩa và tương thích với các phép toán tiếp theo**.

### 9.4. Xuất dữ liệu có thể làm thay đổi kiểu khi đọc lại

CSV là định dạng văn bản, thường **không bảo toàn metadata dtype** như `Int64`, `boolean` hay category. Khi đọc lại, pandas có thể suy luận khác. Parquet thường bảo toàn metadata kiểu tốt hơn, nhưng khả năng giữ đầy đủ category và nullable extension dtype còn phụ thuộc engine và môi trường đọc.

Với pipeline nhiều công cụ, nên lưu **schema/data contract** bên cạnh file, chạy kiểm tra sau khi đọc lại và đối soát một tập bản ghi đại diện. Đặc biệt chú ý dấu thời gian có múi giờ, mã có số 0 đầu, tiền có phần thập phân và các giá trị missing.

## 10. Vận dụng vào phân khúc, kiểm định và dự báo

### 10.1. Phân khúc khách hàng

Nếu `channel` bị ép nhầm để `social` trở thành NA, phân tích hiệu quả theo kênh có thể bỏ mất đúng nhóm đang tăng trưởng. Nếu phân khúc theo `is_repeat` và tự đổi unknown thành False, tỷ lệ khách quay lại có thể bị đánh giá thấp.

Khi làm phân khúc, hãy lưu **cỡ mẫu từng nhóm**, tỷ lệ missing, nhãn ngoài danh mục và sự thay đổi bộ nhãn giữa các kỳ. Category cho phép nhóm hiệu quả, **không chứng minh phân khúc đã đúng nghiệp vụ**.

### 10.2. Kiểm định giả thuyết

Giả sử muốn kiểm tra đơn từ app có thời lượng thuê khác đơn từ web không. Nếu ép `rental_days` về float rồi tự thay missing bằng 0, phân phối thời lượng thay đổi; nếu loại những giá trị lỗi không ngẫu nhiên theo kênh, kết quả kiểm định cũng có thể lệch.

Phải phân biệt **thiếu dữ liệu** với giá trị 0 thực, xác nhận điều kiện của phép kiểm định và báo số quan sát đã dùng. Đối với nhóm có dữ liệu lỗi, nên có phân tích độ nhạy hoặc yêu cầu bổ sung dữ liệu trước khi kết luận.

### 10.3. Dự báo và machine learning

Một số mô hình yêu cầu đầu vào số, nhưng **mã category** không phải đại lượng có thứ tự. Đừng truyền thẳng `cat.codes` của channel cho mô hình tuyến tính như thể partner lớn hơn web. Có thể dùng one-hot encoding, ordinal encoding **khi có thứ tự thật**, hoặc cách mã hóa khác tùy thuật toán và thiết kế đánh giá.

Dữ liệu train và dữ liệu dùng để dự báo về sau phải có cách xử lý **nhãn mới** và **missing** nhất quán. Nếu category mới chỉ xuất hiện ở thời điểm dự báo, pipeline cần chính sách explicit cho nhãn chưa biết, thay vì âm thầm biến thành NaN rồi làm hỏng mô hình hoặc suy ra kết quả sai. Học biến đổi/encoder trên **tập huấn luyện**, không dùng thông tin từ tập đánh giá để quyết định quy tắc dự báo.

### 10.4. Chất lượng dữ liệu và tính nhân quả

Chọn đúng kiểu giúp tính toán và kiểm tra tốt hơn, nhưng không tự bảo đảm suy luận nhân quả. Ví dụ, tỷ lệ thuê ở app cao hơn web có thể do người dùng hai kênh khác nhau; `category` chính xác không loại bỏ yếu tố gây nhiễu. Cần phương pháp phù hợp với câu hỏi: mô tả, dự báo hoặc đánh giá tác động của can thiệp.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng hơn |
|---|---|---|
| Chuyển mã `"000123"` thành `123` | Mất định danh, JOIN sai | Đọc và giữ mã dưới dạng string |
| Ép số tiền từ int64 sang float32 để tiết kiệm bộ nhớ | Có thể làm tròn số tiền lớn | Dùng số nguyên đơn vị tiền hoặc decimal chính xác |
| Dùng `int64` NumPy cho số nguyên có missing | Không lưu được NA trực tiếp theo kiểu nullable | Dùng pandas `Int64`, kiểm tra nguồn missing |
| Dùng `fillna(0)` cho toàn cột | Trộn “không biết” với giá trị 0 | Chỉ điền 0 khi có quy tắc nghiệp vụ và lý do |
| Dùng `astype(bool)` với chuỗi `"false"` | Chuỗi không rỗng có thể bị diễn giải như True | Parse token rõ ràng, dùng `boolean` nullable |
| Ép nhãn mới vào category cố định | Nhãn mới trở thành missing, mất bằng chứng | So tập nhãn trước khi ép, lưu raw và cờ nhãn mới |
| Dùng category cho ID có gần như toàn giá trị khác nhau | Có thể tốn bộ nhớ, không ích lợi | Giữ string, đánh giá cardinality |
| Dùng `cat.codes` như điểm số | Áp thứ tự giả lên nhóm danh mục | Chọn cách mã hóa phù hợp với mô hình |
| Thấy `pd.to_numeric(errors="coerce")` chạy xong là coi sạch | Sai kiểu bị đổi thành missing và bị bỏ qua | Đếm lỗi parse, cách ly, sửa nguồn |
| Tính sum toàn missing mà coi 0 là số liệu thực | Hiểu nhầm “chưa có dữ liệu” thành “không phát sinh” | Xem count, dùng `min_count=1` khi phù hợp |
| So sánh tỷ lệ mà không báo số quan sát | Mẫu số thay đổi theo missing | Nêu số hợp lệ, số thiếu và quy tắc loại |
| Chỉ kiểm tra dtype sau khi xuất CSV | CSV có thể tự suy luận lại kiểu | Kèm schema, kiểm tra khi đọc lại |

## 12. Bài tập vận dụng

### Đề bài

Dùng **tám bản ghi giả định ở mục 6**, với đúng data contract đã nêu. Không cần tải thêm tệp.

1. Giải thích vì sao `booking_id` phải là string dù giá trị chỉ có chữ số trong một nguồn khác. Nêu một lỗi có thể xảy ra khi ép thành số.
2. Vì sao `rental_days` có missing nên dùng `Int64` thay vì `int64` NumPy thông thường? Giá trị missing khác 0 thế nào?
3. Với số nguyên **16.777.217**, ép thành `np.float32` rồi đổi lại int cho kết quả gì? Vì sao không nên dùng float32 để lưu tiền nguyên cần đối soát?
4. Chỉ rõ **bốn bản ghi** cần xử lý trước khi tính giá trị đơn và nguyên nhân khác nhau của chúng.
5. B003 và B007 có `is_repeat` chưa biết. Nếu tự đổi cả hai thành False, sai lầm diễn giải là gì?
6. Khi ép kênh `"social"` thành `category` có categories = [app, web, partner], điều gì xảy ra? Làm sao giữ dấu vết để người phụ trách xác nhận?
7. Chỉ tính các bản ghi **đạt tất cả kiểm tra chặn** theo ví dụ, hãy tính tổng `rental_days × daily_rate_vnd` và tổng theo kênh.
8. Câu lệnh `pd.Series([pd.NA, pd.NA], dtype="Int64").sum()` có thể cho kết quả gì? Vì sao cần cân nhắc `min_count=1`?
9. Với một cột channel có **1 triệu dòng nhưng chỉ 3 nhãn lặp lại**, category có thể có ích như thế nào? Với một triệu mã giao dịch gần như duy nhất thì sao?
10. Nêu ít nhất **ba kiểm tra đối soát** để biết việc đổi kiểu hoặc xuất–đọc lại dữ liệu không làm mất thông tin cần cho KPI.

### Gợi ý tự đối chiếu

1. Mã định danh là nhãn, không phải đại lượng để cộng trừ. Ép `"000123"` thành số sẽ mất số 0 đầu; đổi khóa làm JOIN hoặc đối soát sai.
2. `Int64` lưu được `pd.NA` bên cạnh số nguyên; `int64` NumPy thường không. Missing nghĩa là **chưa biết**, không có nghĩa 0 ngày.
3. Sau khi ép `float32`, giá trị có thể thành **16.777.216**, mất một đơn vị do giới hạn độ chính xác.
4. **B003:** thiếu số ngày; **B006:** đơn giá có chuỗi không parse được; **B007:** kênh social ngoài danh mục đã duyệt; **B008:** số ngày −1 sai miền. B003 và B007 cũng có cờ `is_repeat` chưa biết nhưng được phép theo hợp đồng.
5. Chưa biết không đồng nghĩa không quay lại. Đổi missing thành False làm thay đổi cả tử số diễn giải lẫn mẫu số của tỷ lệ.
6. `social` thành missing trong cột category cố định; phải kiểm tra nhãn **trước** `astype`, giữ giá trị raw và gắn cờ ngoài miền.
7. B001: **375.000 VND**; B002: **360.000 VND**; B004: **750.000 VND**; B005: **1.000.000 VND**. **Tổng = 2.485.000 VND**. Theo kênh: app **1.375.000**, web **360.000**, partner **750.000 VND**. Đây chỉ là **giá trị trước giảm của bốn đơn hợp lệ trong ví dụ**, không phải doanh thu thực thu.
8. Phép `sum()` mặc định có thể cho **0** dù không có quan sát không thiếu. `sum(min_count=1)` trả về **<NA>** khi không đủ ít nhất một giá trị quan sát, giúp không nhầm thiếu dữ liệu với 0.
9. Category có thể lưu mã nhóm gọn hơn khi ít nhãn lặp, thuận tiện nhóm; với ID gần như duy nhất, category thường ít ích lợi về bộ nhớ và không thể dùng mã category thay định danh.
10. Ví dụ: số dòng và khóa duy nhất; đếm missing **trước/sau** theo cột; phát hiện nhãn mới trước category; min/max và sai số số thực; tổng tiền theo nhóm; schema/dtype và giá trị sau round-trip.

## 13. Checklist khi chọn dtype cho dữ liệu phân tích

- [ ] Có **ý nghĩa nghiệp vụ, đơn vị, grain** và miền giá trị cho từng cột.
- [ ] Phân biệt **mã định danh** với đại lượng số học; không làm mất số 0 đầu.
- [ ] Kiểm tra **phạm vi số nguyên** trước khi downcast, nhân hoặc tổng hợp.
- [ ] Không dùng float32 cho tiền nguyên cần chính xác; cân nhắc integer/decimal đúng đơn vị.
- [ ] Đã chọn dtype nullable khi cần giữ **chưa biết**: `Int64`, `Float64`, `boolean`, `string`.
- [ ] Không đồng nhất `None`, `pd.NA`, chuỗi rỗng, `"unknown"` và số 0 nếu chưa có hợp đồng.
- [ ] Có cờ phân biệt **thiếu ở nguồn**, **không parse được** và **sai miền giá trị**.
- [ ] Trước khi dùng category đã kiểm tra **nhãn mới, cardinality và thứ tự nghiệp vụ**.
- [ ] Có chính sách cho nhãn chưa biết trong dữ liệu mới và khi dự báo.
- [ ] Đã đối soát **số dòng, số missing, tổng và nhóm** trước/sau chuyển kiểu.
- [ ] Phép tổng hợp có mẫu số rõ và không giấu missing; xem xét `sum(min_count=1)`.
- [ ] Có bản raw, nhật ký lỗi, người sửa nguồn và phương án làm lại phép kiểm tra.
- [ ] Khi xuất hoặc trao đổi với công cụ khác, lưu schema và kiểm thử dữ liệu sau đọc lại.

**Ghi nhớ:** chọn dtype đúng không chỉ làm chương trình chạy nhanh hơn; nó bảo vệ **ý nghĩa của dữ liệu**. Số nguyên cần đúng phạm vi, số tiền cần đúng độ chính xác, missing phải giữ được trạng thái **chưa biết**, và category phải phân biệt **nhãn mới** với **dữ liệu thật sự thiếu**. Chỉ khi kiểm tra và đối soát những điều này, ta mới có nền tảng vững để phân tích phân khúc, kiểm định giả thuyết và dự báo có căn cứ.
