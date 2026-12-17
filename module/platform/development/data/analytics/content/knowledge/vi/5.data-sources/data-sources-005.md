# Nhập CSV và Excel mà vẫn giữ số 0 ở đầu mã khách hàng

## Mục tiêu học tập

Trong chương **Nguồn dữ liệu** của module **DATA_ANALYTICS**, người phân tích thường nhận dữ liệu khách hàng qua CSV hoặc Excel trước khi dùng Python hay R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Một lỗi nhập liệu nhỏ có thể làm sai toàn bộ kết quả: **mã khách hàng 000124 bị biến thành 124**.

Sau bài này, bạn có thể:

1. Giải thích vì sao mã khách hàng có số 0 ở đầu phải được xem là **định danh dạng văn bản**, dù chỉ chứa chữ số.
2. Nhập CSV và Excel trong giao diện Excel, Python (**pandas**) và R (**readr/readxl**) mà không tự làm mất số 0.
3. Nhận biết khác biệt giữa **giá trị lưu trữ** và **cách ô Excel hiển thị**, cũng như giới hạn khôi phục khi dữ liệu đã bị chuyển kiểu.
4. Kiểm tra độ dài, mẫu ký tự, thiếu mã, mã trùng và khả năng nối bảng sau nhập dữ liệu.
5. Thiết kế quy tắc nhập và xuất dữ liệu có thể tái lập, phù hợp kế hoạch phân tích kinh doanh.

## 1. Vấn đề: mã khách hàng không phải số lượng

Giả sử hệ thống quản lý khách hàng cấp mã **6 ký tự số**, kể cả số 0 ở đầu:

| Mã gốc | Giá trị mong muốn sau nhập | Nếu phần mềm đoán kiểu số |
| --- | --- | --- |
| 000124 | "000124" | 124 |
| 000007 | "000007" | 7 |
| 091250 | "091250" | 91250 |
| 120000 | "120000" | 120000 |

Các mã này là **nhãn định danh**, không dùng để cộng, trừ, tính trung bình hoặc biểu thị thứ tự lớn nhỏ có ý nghĩa kinh doanh. Với quy ước mã 6 chữ số, **000124** và **124** không phải cùng một chuỗi, dù có thể cùng biểu diễn số nguyên 124.

Những hậu quả thực tế của việc mất số 0 gồm:

- **Nối bảng thất bại:** bảng đơn hàng lưu mã dạng "000124", còn bảng khách hàng được nhập thành "124", dẫn đến các bản ghi không khớp.
- **Đếm khách và phân khúc sai:** mã bị đổi làm tăng số khách “không xác định”, phân tách lịch sử một khách thành hai nhóm hoặc gom nhầm các nguồn.
- **KPI lệch:** doanh thu theo khách, tỷ lệ giữ chân hay tỷ lệ chuyển đổi có thể bị tính thiếu hoặc gán nhầm.
- **Khó kiểm toán:** tệp xuất đi có mã khác tệp nguồn, dù bản ghi về mặt hình thức vẫn giống nhau.

**Quy tắc gốc:** nếu một cột dùng để **nhận diện** thay vì tính toán, hãy định nghĩa kiểu lưu là **chuỗi/text** ngay tại điểm nhập. Các cột số tiền, số lượng, ngày và thời gian vẫn dùng kiểu dữ liệu tương ứng.

Một số hệ thống có mã **độ dài biến thiên** hoặc **chứa chữ cái**. Khi đó không được giả định mọi mã đều dài 6 ký tự hoặc chỉ chứa chữ số. Quy tắc 6 chữ số trong bài là một **hợp đồng dữ liệu giả lập để luyện tập**, không phải chuẩn chung cho mọi công ty.

## 2. Hiểu CSV và Excel lưu dữ liệu như thế nào

### 2.1. CSV chỉ là văn bản, kiểu dữ liệu do phần mềm nhập quyết định

CSV không có hệ thống kiểu cột như bảng cơ sở dữ liệu. Một tệp mã hóa UTF-8 có thể chứa:

~~~csv
customer_id,segment,spend_vnd
000124,New,150000
000007,Returning,75000
091250,New,225000
120000,Returning,0
~~~

Trong **tệp CSV gốc**, mã 000124 vẫn gồm **6 ký tự**. Tuy nhiên, khi mở trực tiếp bằng thao tác nhấp đúp vào tệp, Excel hoặc công cụ phân tích có thể **tự nhận dạng cột là số**, rồi chuyển giá trị thành 124.

Việc thêm dấu ngoặc kép trong CSV như **"000124"** chỉ xác định ranh giới trường theo cú pháp CSV; **không bảo đảm** mọi phần mềm sẽ giữ kiểu văn bản khi nhập. Dữ liệu cần được nhập với **kiểu cột khai báo tường minh**.

### 2.2. Excel có cả giá trị ô lẫn định dạng hiển thị

Với tệp XLSX, cần phân biệt:

| Trạng thái ô Excel | Giá trị thực bên trong | Thứ người dùng nhìn thấy | Đọc bằng công cụ dữ liệu |
| --- | --- | --- | --- |
| Ô có kiểu **Text** | Chuỗi "000124" | 000124 | Có thể giữ nguyên 6 ký tự |
| Ô kiểu **Number**, định dạng General | Số 124 | 124 | Nhận số 124 |
| Ô kiểu **Number**, định dạng tùy chỉnh 000000 | Số 124 | 000124 | Thường nhận **124**, không nhận mã gốc |
| Ô kiểu Text nhưng dữ liệu đã bị mất số 0 trước đó | Chuỗi "124" | 124 | Vẫn chỉ còn 3 ký tự |

Vì thế, thấy **000124** trên màn hình Excel chưa đủ để khẳng định tệp đang lưu chuỗi **"000124"**. Ô số với định dạng hiển thị **000000** có thể cho ra cùng hình ảnh nhưng giá trị thật chỉ là **124**.

**Đổi định dạng thành Text sau khi Excel đã chuyển 000124 thành 124 không khôi phục được thông tin đã mất.** Cần quay lại nguồn còn giữ đủ ký tự hoặc dựa trên một quy tắc tạo mã đã được xác nhận.

Lưu ý thêm: Excel chỉ bảo đảm khoảng **15 chữ số có nghĩa** khi một dãy số được lưu theo kiểu số. Với những mã dài hơn giới hạn này, chuyển sang Number có thể làm thay đổi **cả chữ số ở cuối**, không chỉ mất số 0 ở đầu. Định dạng hiển thị hoặc chuyển về Text về sau không phục hồi được chữ số gốc.

## 3. Chọn cách nhập CSV an toàn trong Excel

### 3.1. Dùng chức năng nhập dữ liệu và đặt kiểu Text trước khi nạp

Quy trình thường dùng trong Excel hỗ trợ **Power Query**:

1. Mở **một sổ làm việc Excel**, sau đó vào **Data → From Text/CSV** hoặc mục nhập văn bản tương đương của phiên bản đang sử dụng.
2. Chọn tệp CSV. Kiểm tra **mã hóa (UTF-8)**, dấu phân cách và bản xem trước. Một số hệ thống dùng dấu phẩy, một số dùng dấu chấm phẩy.
3. Chọn **Transform Data** để vào Power Query trước khi nạp dữ liệu xuống trang tính.
4. Kiểm tra các bước tự động trong **Applied Steps**. Nếu có bước **Changed Type** đã ép cột customer_id thành số, hãy bỏ hoặc chỉnh bước đó dựa trên dữ liệu thô trước khi việc chuyển kiểu làm mất số 0.
5. Đặt kiểu dữ liệu của **customer_id** thành **Text**, rồi kiểm tra bản xem trước vẫn có đủ "000124", "000007".
6. Dùng **Close & Load** để nạp dữ liệu. Kiểm tra lại một số mã đầu và cuối bảng sau nhập.

Tên nút và giao diện có thể khác theo phiên bản Excel. Nguyên tắc không đổi là **ngăn chuyển cột mã sang Number trước khi dữ liệu được nạp**.

Nếu dùng trình nhập văn bản truyền thống, ở bước chọn kiểu cho cột hãy chọn **Text** thay vì **General** đối với customer_id.

### 3.2. Khi phải nhập hoặc dán dữ liệu thủ công

- Định dạng **toàn bộ cột mã** là **Text trước khi** nhập hoặc dán. Sau đó thử một vài mã như "000007" để xác nhận.
- Có thể nhập một mã đơn lẻ với dấu nháy đơn ở đầu, ví dụ **'000124**; Excel thường hiểu đó là giá trị text và hiển thị **000124**. Cách này phù hợp sửa ít ô, không phải quy trình nhập hàng chục nghìn khách.
- Không dựa vào định dạng tùy chỉnh **000000** để khẳng định đã khôi phục mã: đó có thể chỉ là thay đổi **màn hình hiển thị**.
- Sau khi kiểm tra, lưu dưới dạng **XLSX** nếu cần duy trì kiểu ô và công thức; nếu xuất ra CSV, phải kiểm tra lại dữ liệu đầu ra dưới dạng văn bản.

**Tránh:** nhấp đúp CSV để Excel tự mở rồi chỉ nhìn bằng mắt xem đã đúng chưa. Cách này có thể tự chuyển chuỗi số thành số hoặc hiển thị mã dài theo dạng khoa học.

### 3.3. Một thử nghiệm nhanh để phát hiện lỗi

Trước khi nhập bộ dữ liệu thật, tạo một CSV nhỏ có ít nhất các mã:

~~~text
000001
000007
091250
120000
~~~

Nếu bản nhập có số ký tự lần lượt là **6, 6, 6, 6** thì qua được kiểm tra mẫu này. Nếu hiển thị **1**, **7**, **91250**, **120000**, quy trình nhập vẫn đang chuyển kiểu không mong muốn.

Dùng hàm độ dài chuỗi như **LEN** trong Excel trên cột text để kiểm tra; giá trị hiển thị đủ 6 ký tự do **custom number format** chưa chứng minh rằng độ dài chuỗi thực sự là 6.

## 4. Nhập CSV bằng Python và pandas

### 4.1. Khai báo kiểu mã là chuỗi ngay khi đọc

Với tệp CSV ví dụ ở mục 2, có thể dùng:

~~~python
import pandas as pd

df = pd.read_csv(
    "customers.csv",
    encoding="utf-8-sig",
    dtype={"customer_id": "string"},
    keep_default_na=False,
)

print(df[["customer_id", "segment", "spend_vnd"]])
print(df["customer_id"].tolist())
print(df.dtypes)
~~~

Kết quả mong muốn của cột customer_id:

~~~text
['000124', '000007', '091250', '120000']
~~~

Giải thích các tham số:

- **dtype={"customer_id": "string"}** yêu cầu pandas giữ cột mã dưới dạng chuỗi thay vì suy luận nó là số nguyên.
- **encoding="utf-8-sig"** đọc được cả CSV UTF-8 thông thường và CSV UTF-8 có dấu BOM ở đầu, vốn có thể xuất hiện từ Excel.
- **keep_default_na=False** ngăn pandas tự biến một số chuỗi như "NA" hoặc ô rỗng thành giá trị thiếu theo danh sách mặc định. **Đổi lại, dữ liệu rỗng không còn tự thành NaN**; bạn phải có bước kiểm tra mã trống riêng.
- Các cột định lượng như spend_vnd có thể được phân tích dưới dạng số theo quy tắc nguồn; không nên ép **mọi cột** thành chuỗi nếu mục tiêu là tính tổng hoặc trung bình số tiền.

Nếu chỉ muốn tránh tự suy luận mã và vẫn để các ô rỗng thành giá trị thiếu, có thể dùng **dtype={"customer_id": "string"}** với chính sách NA mặc định, nhưng phải biết rằng một mã hợp lệ bằng chuỗi "NA" có thể bị coi là thiếu nếu không điều chỉnh tham số. **Chính sách giá trị thiếu là một phần hợp đồng dữ liệu**, không phải lựa chọn tùy ý.

Nếu tệp dùng **dấu chấm phẩy** thay vì dấu phẩy, cần thêm **sep=";"**. Dấu thập phân và cách ghi số tiền cũng cần xác nhận theo nguồn.

### 4.2. Kiểm tra dữ liệu ngay sau nhập

Giả sử **bảng khách hàng master có đúng một dòng/mã** và mã chuẩn gồm **chính xác 6 chữ số ASCII**:

~~~python
import pandas as pd

df = pd.read_csv(
    "customers.csv",
    encoding="utf-8-sig",
    dtype={"customer_id": "string"},
    keep_default_na=False,
)

ids = df["customer_id"]

# Mỗi mã phải là đúng sáu chữ số, kể cả các số 0 ở đầu.
valid = ids.str.fullmatch(r"[0-9]{6}").fillna(False)
invalid_rows = df.loc[~valid]

if not invalid_rows.empty:
    raise ValueError(
        f"Có {len(invalid_rows)} dòng có mã trống hoặc không đúng 6 chữ số"
    )

# Điều kiện duy nhất chỉ áp dụng vì đây là bảng master, mỗi khách một dòng.
if ids.duplicated().any():
    raise ValueError("Bảng master chứa mã khách hàng trùng")

expected = ["000124", "000007", "091250", "120000"]
assert ids.tolist() == expected

print("Kiểm tra định dạng và ví dụ mã: PASS")
~~~

Khi làm việc với tệp thật, không dùng danh sách **expected** cố định như một chuẩn chung. Hãy thay bằng các **mã mẫu được nguồn cung cấp**, số dòng, quy tắc mẫu ký tự và những kiểm tra phù hợp với hợp đồng dữ liệu.

Cũng không được mặc định mã trùng là lỗi ở mọi bảng. Trong bảng **giao dịch**, một khách có thể có **nhiều booking** và customer_id trùng là bình thường. Kiểm tra duy nhất chỉ hợp lý với bảng master hoặc khóa được cam kết là duy nhất.

Không tự động sử dụng **str.strip()**, chuyển chữ hoa hoặc bỏ dấu phân cách nếu quy tắc kinh doanh chưa cho phép. Việc chuẩn hóa bất cẩn có thể làm hai mã vốn khác nhau bị gộp thành một. Nếu quy tắc cho phép loại khoảng trắng thừa, hãy lưu số dòng và số mã bị sửa để đối chiếu.

## 5. Nhập XLSX bằng Python: phải xem giá trị ô thực sự

Nếu Excel đã lưu mã là **Text**, dùng pandas:

~~~python
import pandas as pd

df = pd.read_excel(
    "customers.xlsx",
    sheet_name="Customers",
    dtype={"customer_id": "string"},
    engine="openpyxl",
    keep_default_na=False,
)

print(df["customer_id"].tolist())
~~~

Lệnh đặt kiểu chuỗi giúp pandas không xử lý mã như số **khi dữ liệu nguồn thực sự còn chuỗi**. Tuy nhiên, nếu ô XLSX **đã lưu số 124** và chỉ dùng định dạng hiển thị **000000**, pandas nhận giá trị số nguồn, rồi chuyển thành chuỗi **"124"**. Tham số dtype **không thể tự biết đã từng có hai số 0**.

Để kiểm tra giá trị và kiểu ô đang có trong XLSX, dùng **openpyxl**:

~~~python
from openpyxl import load_workbook

workbook = load_workbook("customers.xlsx", data_only=True)
sheet = workbook["Customers"]

# Giả sử dòng 1 là header và cột A chứa customer_id.
for row_number in range(2, min(sheet.max_row, 6) + 1):
    cell = sheet.cell(row=row_number, column=1)
    print(
        "row=", row_number,
        "value=", repr(cell.value),
        "data_type=", cell.data_type,
        "number_format=", cell.number_format,
    )
~~~

Ví dụ phân biệt:

- **value='000124', data_type='s'** hoặc loại chuỗi tương ứng: mã được lưu như text.
- **value=124, data_type='n', number_format='000000'**: ô đang lưu **số 124**, dù Excel hiển thị **000124**.
- **value=124, data_type='n', number_format='General'**: thông tin số 0 ban đầu không còn trong giá trị ô.

**Nếu nguồn lưu số**, đừng âm thầm “khôi phục” bằng cách thêm số 0 khi chưa xác nhận hợp đồng mã. Một chuỗi số độ dài biến thiên có thể cần giữ nguyên "124"; tự thêm thành "000124" sẽ tạo mã mới sai. Khi nghiệp vụ xác nhận **mọi mã đều có đúng 6 chữ số** và chỉ số 0 đầu bị mất, có thể xây bước tạo lại mã theo quy tắc được phê duyệt rồi đối soát với hệ thống gốc. Với mã dài bị mất độ chính xác do giới hạn số của Excel, thêm số 0 không phục hồi các chữ số đã sai.

### Xuất sang XLSX an toàn

Nếu chuẩn bị một bảng Excel mới để chia sẻ, hãy ghi mã dưới dạng **chuỗi** và đặt cột ở định dạng Text. Ví dụ đơn giản:

~~~python
from openpyxl import Workbook

wb = Workbook()
ws = wb.active
ws.title = "Customers"
ws.append(["customer_id", "segment", "spend_vnd"])

rows = [
    ("000124", "New", 150000),
    ("000007", "Returning", 75000),
    ("091250", "New", 225000),
    ("120000", "Returning", 0),
]

for customer_id, segment, spend_vnd in rows:
    ws.append([customer_id, segment, spend_vnd])

for cell in ws["A"]:
    cell.number_format = "@"  # Định dạng Text
    if cell.row > 1:
        assert isinstance(cell.value, str)

wb.save("customers_safe.xlsx")
~~~

**number_format = "@"** chỉ hỗ trợ định dạng; điều bảo vệ giá trị thực ở đây là **đã truyền customer_id dưới dạng chuỗi ngay khi ghi ô**. Hãy đọc lại tệp đầu ra nếu nó sẽ trở thành nguồn cho hệ thống khác.

## 6. Nhập CSV và Excel bằng R

### 6.1. CSV: khai báo cột mã là character trong readr

Với tệp CSV giả lập ở mục 2:

~~~r
library(readr)

customers <- read_csv(
  "customers.csv",
  col_types = cols(
    customer_id = col_character(),
    segment = col_character(),
    spend_vnd = col_double()
  ),
  locale = locale(encoding = "UTF-8"),
  na = character()
)

print(customers$customer_id)
str(customers)
~~~

Kết quả mong muốn: **"000124"**, **"000007"**, **"091250"**, **"120000"** ở dạng character.

- **col_character()** ngăn việc đọc chuỗi số thành số thực hoặc số nguyên.
- **col_double()** phù hợp với cột số tiền không có ký hiệu tiền tệ trong ví dụ.
- **na = character()** không tự coi các chuỗi mặc định như "NA" hoặc chuỗi rỗng là missing; phải tự kiểm tra mã rỗng.
- Nếu dấu phân cách là **;**, có thể dùng **read_delim(..., delim = ";")** hoặc cấu hình thích hợp.

Kiểm tra mã trong R:

~~~r
ids <- customers$customer_id

# Quy tắc ví dụ: đúng sáu chữ số ASCII.
valid <- !is.na(ids) & grepl("^[0-9]{6}$", ids)

if (any(!valid)) {
  stop("Có mã khách hàng rỗng hoặc sai định dạng")
}

# Chỉ kiểm tra duy nhất đối với bảng master một dòng/khách.
if (anyDuplicated(ids) > 0) {
  stop("Bảng master có mã khách hàng trùng")
}

stopifnot(
  identical(ids, c("000124", "000007", "091250", "120000"))
)
~~~

### 6.2. XLSX: cột customer_id phải được đọc dưới dạng text

Nếu file XLSX có đúng ba cột theo thứ tự **customer_id**, **segment**, **spend_vnd**:

~~~r
library(readxl)

customers <- read_excel(
  "customers.xlsx",
  sheet = "Customers",
  col_types = c("text", "text", "numeric")
)

print(customers$customer_id)
~~~

Với **readxl**, vector **col_types** nêu kiểu **theo vị trí các cột** đã được đọc. Nếu tệp có thêm hoặc đổi thứ tự cột, phải cập nhật cấu hình.

Một lần nữa, **col_types = "text" không thể khôi phục số 0** khi ô Excel thực chất đã lưu một con số. Cần kiểm tra dữ liệu nguồn hoặc yêu cầu nhà cung cấp xuất lại mã thành text.

### 6.3. Khi nào nên dùng string ở tất cả bước nối bảng?

Trong pipeline phân tích bằng R, giữ mã ở dạng **character** không chỉ ở bước đọc tệp, mà còn khi:

- làm sạch và chọn cột;
- nối bảng khách hàng với bảng giao dịch;
- lưu dữ liệu trung gian;
- xuất sang CSV, XLSX hoặc cơ sở dữ liệu.

Tương tự ở pandas, cột khách hàng trong cả hai bảng phải có cùng **kiểu chuỗi và cùng quy tắc biểu diễn**. Một bảng chứa "000124" còn bảng kia chứa "124" sẽ không nối được bằng phép so sánh chuỗi thông thường; đừng sửa bằng cách chuyển cả hai sang số vì có thể gộp nhầm các mã khác nhau.

## 7. Khi nhập nhiều nguồn: từ dữ liệu thô đến phân tích đáng tin cậy

Bài toán kinh doanh giả lập: “Khách hàng mới có giá trị booking trung bình khác khách quay lại không?”

Luồng dữ liệu có thể gồm:

1. **Danh mục khách hàng:** customers.csv chứa customer_id, segment.
2. **Bảng booking:** bookings.xlsx chứa booking_id, customer_id, booking_value_vnd, trạng thái và thời gian.
3. **Lấy dữ liệu từ từng nguồn:** ép customer_id sang text ngay khi nhập và kiểm tra quy tắc định dạng, thiếu mã, trùng khóa của từng bảng.
4. **Đối chiếu khóa giữa các nguồn:** kiểm tra số booking không ghép được với khách; đánh giá nguyên nhân trước khi loại bản ghi.
5. **Tính chỉ số kinh doanh:** chỉ sau khi nối bảng đạt điều kiện, tính số khách, booking, GMV và giá trị trung bình theo phân khúc.

Nếu mất số 0 ở bảng booking, nhiều booking có thể không khớp khách hàng dù booking vẫn có số tiền hợp lệ. Kết quả “giá trị booking trung bình nhóm New” có thể bị lệch vì chỉ phản ánh những booking ghép khóa thành công.

### 7.1. Ví dụ Python: phát hiện khóa không khớp trước khi tính KPI

Giả sử hai tệp đã được chuẩn hóa và đều dùng customer_id dạng chuỗi:

~~~python
import pandas as pd

customers = pd.read_csv(
    "customers.csv",
    dtype={"customer_id": "string"},
    keep_default_na=False,
    encoding="utf-8-sig",
)
bookings = pd.read_excel(
    "bookings.xlsx",
    dtype={"customer_id": "string"},
    engine="openpyxl",
    keep_default_na=False,
)

# Kiểm tra tiền đề của phép nối: một mã cho một khách trong master.
if customers["customer_id"].duplicated().any():
    raise ValueError("Khóa customer_id trong master không duy nhất")

joined = bookings.merge(
    customers[["customer_id", "segment"]],
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)

unmatched = joined.loc[
    joined["_merge"] == "left_only",
    ["booking_id", "customer_id"],
]

print(f"Booking chưa ghép khách: {len(unmatched)}")
print(unmatched.head())

if not unmatched.empty:
    raise ValueError(
        "Cần kiểm tra khóa chưa khớp trước khi tính KPI theo phân khúc"
    )
~~~

**validate="many_to_one"** kiểm tra các booking được phép trùng customer_id, còn bảng khách hàng phải có một dòng/mã. **indicator=True** giúp phát hiện booking không có khách tương ứng. Tùy mục đích, sau khi kiểm tra có thể cần quy định riêng cho khách đã xóa, khách chưa đồng bộ hoặc booking ẩn danh; không được luôn mặc định lỗi là do số 0.

Trong báo cáo, số lượng và tỷ lệ khóa không khớp là **chỉ số chất lượng dữ liệu**. Có thể theo dõi theo nguồn nhập, ngày dữ liệu và phiên bản tệp để xác định điểm phát sinh lỗi.

### 7.2. SQL: khai báo kiểu cột tại tầng nhận dữ liệu

Trong cơ sở dữ liệu, trường customer_id nên dùng kiểu **VARCHAR/TEXT** hoặc một kiểu chuỗi thích hợp với hợp đồng mã:

~~~sql
CREATE TABLE customer_staging (
    customer_id VARCHAR(32) NOT NULL,
    segment VARCHAR(50),
    spend_vnd NUMERIC(18, 2)
);
~~~

Đây là mẫu **minh họa schema staging**, không phải lệnh cần chạy trong môi trường thực tế. Kiểu chuỗi phải được thống nhất **trước** khi tải dữ liệu. Không dùng INT/BIGINT cho customer_id chỉ vì tất cả ký tự hiện tại là chữ số.

Sau khi tải, kiểm tra quy tắc độ dài nếu bài toán có mã cố định 6 chữ số, mã trống và khả năng trùng ở cấp dữ liệu thích hợp. Các hệ SQL có biểu thức chính quy và cách nhập CSV khác nhau; triển khai kiểm tra dựa trên hệ quản trị thực tế.

## 8. Có thể khôi phục số 0 đã mất không?

Cần phân biệt **hai tình huống**.

### Tình huống A: nguồn gốc vẫn chứa ký tự đầy đủ

Ví dụ CSV gốc còn **000124**, chỉ phiên bản mở trong Excel hoặc bảng pandas/R nhập sai thành **124**.

**Cách xử lý:** đọc lại **tệp gốc chưa bị biến đổi**, khai báo kiểu text trước khi chuyển dữ liệu. Đây là đường khôi phục đáng tin cậy nhất. Không ghi đè nguồn gốc bằng tệp đã bị sửa.

### Tình huống B: tệp nguồn đang sử dụng chỉ còn lưu số 124

Cách xử lý phụ thuộc vào hợp đồng mã:

- Nếu hệ thống phát hành xác nhận mã **luôn đúng 6 chữ số ASCII**, không bao giờ có hai mã khác nhau chỉ vì số 0 ở đầu và dữ liệu chưa bị mất độ chính xác, có thể **tái tạo theo quy tắc độ rộng cố định** rồi **đối chiếu với nguồn có thẩm quyền**.
- Nếu mã **có độ dài biến thiên**, mã chứa chữ cái, có ngoại lệ hoặc nguồn không xác nhận quy tắc, **không thể suy ra chắc chắn** từ 124 rằng mã gốc là 124, 0124 hay 000124.
- Nếu Excel từng lưu mã dài dưới dạng Number và **làm tròn/mất chữ số**, không thể phục hồi thông tin gốc chỉ bằng cách thêm số 0.

Ví dụ thao tác có điều kiện trong Python **chỉ dành cho trường hợp đã xác nhận quy tắc 6 chữ số**:

~~~python
def restore_fixed_width_id(value: str, width: int = 6) -> str:
    if not value.isascii() or not value.isdigit():
        raise ValueError("Không phải chuỗi chữ số ASCII")
    if len(value) > width:
        raise ValueError("Mã dài hơn hợp đồng dữ liệu")
    return value.zfill(width)

assert restore_fixed_width_id("124") == "000124"
assert restore_fixed_width_id("7") == "000007"
~~~

**Không biến đoạn mã này thành bước sửa mặc định cho mọi nguồn.** Hãy ghi lại điều kiện kích hoạt, số bản ghi được sửa, số bản ghi không hợp lệ và cách đối chiếu. Với dữ liệu có tính pháp lý hoặc hệ thống đối tác, việc suy đoán mã có thể gây gán nhầm danh tính khách.

## 9. Kiểm tra chất lượng và cách xử lý lỗi phổ biến

| Dấu hiệu | Nguyên nhân có thể | Xử lý thích hợp |
| --- | --- | --- |
| 000124 thành 124 khi mở CSV | Phần mềm tự suy luận kiểu số | Nhập lại từ CSV gốc với cột Text hoặc dtype/col_character |
| Excel hiển thị 000124 nhưng pandas đọc "124" | Ô lưu Number, chỉ định dạng tùy chỉnh 000000 | Kiểm tra kiểu ô; tìm nguồn text; chỉ khôi phục theo quy tắc đã xác nhận |
| Mã dài bị hiển thị dạng khoa học, chữ số cuối sai | Excel chuyển chuỗi mã dài thành số với giới hạn độ chính xác | Yêu cầu xuất lại từ hệ thống gốc dưới dạng text |
| Mã bị thiếu hoặc cột nhận nhầm "NA" thành missing | Công cụ có danh sách chuỗi nhận dạng missing | Định nghĩa chính sách missing cho cột mã; kiểm tra mã rỗng và ký hiệu hợp lệ |
| Mã có dấu cách trước/sau | Dữ liệu nguồn chứa khoảng trắng hoặc quy tắc nhập không nhất quán | Chỉ chuẩn hóa nếu hợp đồng cho phép; theo dõi mã thay đổi |
| Nối bảng làm tăng số booking | Khóa bảng master trùng hoặc join một-nhiều | Kiểm tra grain, khóa duy nhất và kiểu nối |
| Nối bảng tạo nhiều khách “không xác định” | Mã bị đổi dạng, khác độ dài, khác tập nguồn | So sánh kiểu, độ dài và mẫu ký tự của khóa ở cả hai nguồn |
| Tỷ lệ giữ chân thay đổi bất thường sau import | Sai khóa khách hàng làm chia/gộp nhóm, mất bản ghi | So sánh số dòng, số khách duy nhất, tỷ lệ ghép khóa trước/sau import |
| Xuất ra CSV rồi mở Excel thấy lại mất số 0 | Excel tiếp tục tự nhận dạng kiểu mỗi lần mở | Dùng quy trình nhập Text khi đọc CSV; không dựa vào dấu ngoặc kép trong CSV |
| CSV bị lệch cột hoặc lỗi dấu tiếng Việt | Sai separator, mã hóa hoặc quoting | Xác định delimiter, UTF-8, cấu trúc trích dẫn; kiểm tra bản xem trước |

**Bảng kiểm trước khi bàn giao dữ liệu phân tích:**

1. Có **tệp nguồn gốc** không bị tự sửa hoặc ghi đè.
2. Có **hợp đồng dữ liệu**: tên cột, loại text, độ dài/ký tự hợp lệ, chính sách thiếu và có cho phép chuẩn hóa hay không.
3. Có kiểm tra **số dòng, số người duy nhất, phân phối độ dài mã, số mã rỗng, mã không hợp lệ** và khóa trùng ở bảng master.
4. Có một số **mã mẫu đã biết** để kiểm tra ký tự 0 đầu còn nguyên.
5. Có kiểm tra **tỷ lệ nối bảng thành công**, số khách/booking không khớp.
6. Có kiểm tra **tổng số tiền, tổng booking, phân khúc** trước và sau xử lý để phát hiện thay đổi bất thường.
7. Có ghi **nguồn, phiên bản tệp, thời điểm nhập, mã công cụ và quy tắc xử lý** để người khác chạy lại.

Đừng vội kiểm định giả thuyết hoặc dự báo khi chất lượng khóa chưa được xác nhận. Mô hình tinh vi không sửa được việc mã khách bị biến thành một định danh khác từ lúc nhập dữ liệu.

## 10. Tự luyện tập

### Bài 1: Nhận biết lỗi

Một tệp CSV còn chứa customer_id **000452** nhưng sau khi nhấp đúp mở Excel, ô hiển thị **452**. Bạn có thể khôi phục dữ liệu nào từ đâu? Việc đổi định dạng ô sang Text có đủ không?

### Bài 2: Khai báo kiểu

Viết lệnh pandas và R để nhập một tệp CSV gồm ba cột **customer_id**, **segment**, **spend_vnd** với quy tắc mã khách hàng là chuỗi, đồng thời giữ **spend_vnd** ở dạng có thể tính tổng.

### Bài 3: Phân biệt hiển thị và lưu trữ

Ô A2 trong XLSX hiển thị **000124**. Khi kiểm tra bằng openpyxl, **value = 124**, **data_type = 'n'**, **number_format = '000000'**. Đoạn đọc XLSX với pandas **dtype={"customer_id": "string"}** có trả về chắc chắn "000124" không? Tại sao?

### Bài 4: Kiểm định hợp đồng

Bảng khách hàng master có các mã:

~~~text
000001
000017
001235
123456
12345
000017
~~~

Giả sử quy tắc là **đúng 6 chữ số** và **mỗi khách một dòng**. Hãy chỉ ra lỗi và cách kiểm tra. Nếu đây là bảng booking có thể có nhiều booking/khách thì kiểm tra nào cần thay đổi?

### Bài 5: Tác động đến KPI

Bảng master có customer_id **000124**, bảng booking được nhập sai thành **124**. Nếu dùng phép nối chuỗi để báo cáo GMV theo phân khúc, điều gì có thể xảy ra? Đề xuất ba bước kiểm tra trước khi kết luận “nhóm New có AOV thấp hơn”.

### Gợi ý tự đối chiếu

1. **Bài 1:** CSV gốc vẫn giữ **000452** nếu chưa bị ghi đè. Nhập lại bằng thao tác **From Text/CSV → Transform Data → Text** hoặc công cụ khai báo kiểu chuỗi. Đổi định dạng sau chuyển kiểu không tự tạo lại các số 0 đã mất.
2. **Bài 2:** Với pandas, dùng **read_csv(..., dtype={"customer_id": "string"})** và chính sách NA rõ ràng; cột số tiền có thể để pandas suy luận đúng hoặc khai báo kiểu số. Với R readr, dùng **col_character()** cho customer_id và **col_double()** cho spend_vnd.
3. **Bài 3:** **Không.** Ô đang lưu Number 124 nên pandas có thể nhận **"124"** sau ép thành string. Định dạng **000000** chỉ tác động cách hiển thị; cần nguồn text hoặc quy tắc khôi phục hợp lệ.
4. **Bài 4:** **12345** thiếu một ký tự theo hợp đồng; **000017** xuất hiện hai lần, vi phạm tính duy nhất của bảng master. Dùng regex độ dài 6, kiểm tra missing và duplicated. Trong bảng booking, customer_id trùng **có thể hợp lệ**; cần dùng booking_id hoặc khóa nghiệp vụ tương ứng để kiểm tra trùng.
5. **Bài 5:** Booking mang mã **124** sẽ không khớp customer_id **000124** nếu nối chuỗi, dẫn tới thiếu GMV khi phân nhóm hoặc xuất hiện nhóm không xác định. Trước khi so sánh AOV: kiểm tra kiểu/độ dài mã và mẫu mã, kiểm tra số bản ghi/GMV không ghép khóa, đối chiếu dữ liệu nguồn và mẫu số của các nhóm.

## Kết luận

Khi nhập CSV hoặc Excel, **mã khách hàng có số 0 ở đầu phải được bảo vệ như một chuỗi ký tự từ nguồn đến đầu ra**. Với CSV, hãy **khai báo kiểu Text/string/character trước khi phần mềm suy luận kiểu**; với XLSX, cần phân biệt **giá trị lưu trong ô** với **định dạng hiển thị**. Python và R có công cụ chỉ định kiểu rõ ràng, nhưng không thể tự tái tạo thông tin đã bị mất trong nguồn.

Trong DATA_ANALYTICS, kiểm tra mã khách hàng là bước nền tảng để nối bảng đúng, tính KPI đáng tin cậy và tạo các phân tích, thử nghiệm, phân khúc, dự báo cùng khuyến nghị có căn cứ.
