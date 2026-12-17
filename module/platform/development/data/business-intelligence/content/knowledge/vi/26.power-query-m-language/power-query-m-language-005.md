# Tạo cột tùy chỉnh bằng each và khai báo kiểu đầu ra

Trong Power Query, một cột tùy chỉnh thường được tính từ các trường đang có trên cùng một dòng: số lượng nhân đơn giá để ra doanh thu gộp, trừ chiết khấu để ra doanh thu thuần, hoặc chuyển ngày giao dịch thành tháng báo cáo. Ngôn ngữ M dùng hàm **Table.AddColumn** để thêm cột và từ khóa **each** để viết biểu thức áp dụng cho từng dòng. Khi khai báo thêm kiểu đầu ra, người thiết kế giúp Power Query hiểu cột mới là số nguyên, số thập phân, ngày hay văn bản.

Một biểu thức tính đúng nhưng trả về kiểu **Any** hoặc kiểu không phù hợp có thể gây lỗi ở bước tổng hợp, sắp xếp, lọc hoặc nạp vào Data Model. Ví dụ, cột tiền bị hiểu là Text sẽ không thể cộng như một cột số; cột tháng bị tạo thành chuỗi có thể sắp xếp theo chữ thay vì theo ngày. Vì vậy, tạo cột tùy chỉnh cần làm rõ cả **công thức**, **ngữ cảnh từng dòng** và **kiểu dữ liệu đầu ra**.

Bài thuộc chương **Ngôn ngữ M trong Power Query** của module **BUSINESS_INTELLIGENCE**. Module tập trung xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker. Ví dụ dưới đây dùng giao dịch giả định, đơn vị tiền là VND.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **each** và bản ghi dòng hiện tại trong biểu thức M.
2. Viết biểu thức cột tùy chỉnh trong giao diện Power Query và hiểu M code được sinh ra.
3. Dùng **Table.AddColumn** để thêm cột với biểu thức theo từng dòng.
4. Khai báo kiểu đầu ra như **Int64.Type**, **type number**, **type date**, **type text** và **type nullable number**.
5. Phân biệt kiểu dữ liệu đầu vào, kiểu đầu ra và định dạng hiển thị.
6. Xử lý giá trị null, dữ liệu không hợp lệ và lỗi tính toán mà không âm thầm biến lỗi thành số 0.
7. Dùng let/in trong biểu thức each để viết phép tính nhiều bước dễ đọc.
8. Kiểm tra kết quả cột mới bằng số dòng, giá trị mẫu, tổng và trạng thái chất lượng trước khi nạp dữ liệu.

## 1. Hiểu ngữ cảnh dòng và từ khóa each

### 1.1. each là hàm áp dụng cho từng phần tử

Trong M, **each** là cú pháp rút gọn để tạo một hàm ẩn danh. Trong nhiều hàm xử lý bảng, phần tử được truyền vào hàm là một **record đại diện cho dòng hiện tại**.

Ví dụ:

~~~powerquery
each [Quantity] * [UnitPriceVND]
~~~

Có thể viết tường minh:

~~~powerquery
(row as record) => row[Quantity] * row[UnitPriceVND]
~~~

Hai biểu thức thể hiện cùng ý nghĩa: lấy Quantity và UnitPriceVND từ record hiện tại rồi nhân chúng.

Cách viết tương đương dùng dấu gạch dưới:

~~~powerquery
each _[Quantity] * _[UnitPriceVND]
~~~

Trong biểu thức này, dấu gạch dưới **_** là tham số ẩn của hàm each. Khi hàm được Table.AddColumn gọi, tham số đó là dòng hiện tại.

### 1.2. each phụ thuộc vào hàm đang gọi

Không nên hiểu each luôn đại diện cho một dòng bảng trong mọi trường hợp. Nó đại diện cho phần tử mà hàm gọi truyền vào:

| Hàm | Phần tử được each nhận | Ví dụ |
|---|---|---|
| **Table.AddColumn** | Record của dòng hiện tại | each [Quantity] * [UnitPriceVND] |
| **Table.SelectRows** | Record của dòng hiện tại | each [Status] = "PAID" |
| **List.Transform** | Phần tử hiện tại của danh sách | each _ * 2 |
| **List.Select** | Phần tử hiện tại của danh sách | each _ > 0 |

Vì vậy, biểu thức each [Quantity] chỉ phù hợp khi phần tử là record có trường Quantity. Nếu dùng each trong List.Transform trên danh sách số, phần tử là số chứ không phải record.

### 1.3. Truy cập trường của record

Trong Table.AddColumn, có thể truy cập cột nguồn bằng:

~~~powerquery
[Quantity]
~~~

Hoặc:

~~~powerquery
_[Quantity]
~~~

Nếu muốn viết tường minh bằng tên tham số:

~~~powerquery
(row as record) => row[Quantity]
~~~

Tên trường phải khớp với tên cột sau các bước trước đó. Nếu cột được đổi tên thành Qty, biểu thức [Quantity] sẽ không còn hợp lệ.

### 1.4. Phân biệt each và dấu ngoặc nhọn

Trong M:

- **[Quantity]** truy cập trường Quantity của record.
- **{0}** truy cập phần tử đầu tiên của list theo chỉ số bắt đầu từ 0.
- **Table.AddColumn(...)** trả về một bảng.
- **each ...** tạo hàm để tính cho từng record.

Không nhầm cú pháp record với list. Ví dụ, [Quantity] là trường trong record, còn {0} là phần tử đầu tiên của list.

## 2. Bộ dữ liệu thực hành

### 2.1. Bảng SalesInput

Tạo một Excel Table hoặc bảng nguồn có tên **SalesInput** với các cột:

| TxnID | OrderDate | ProductID | Quantity | UnitPriceVND | DiscountVND |
|---|---|---|---:|---:|---:|
| **T001** | 02/11/2026 | P01 | 2 | **150.000** | **10.000** |
| **T002** | 03/11/2026 | P02 | 1 | **400.000** | *(null)* |
| **T003** | 05/11/2026 | P01 | 3 | **150.000** | **30.000** |
| **T004** | 07/11/2026 | P03 | 2 | **250.000** | **50.000** |
| **T005** | 01/12/2026 | P02 | 1 | **400.000** | **0** |
| **T006** | 03/12/2026 | P03 | 2 | **250.000** | *(null)* |

Trong bộ dữ liệu này:

- Một dòng là một giao dịch.
- TxnID là mã giao dịch duy nhất.
- OrderDate là ngày thực.
- Quantity là số nguyên dương.
- UnitPriceVND và DiscountVND là số nguyên theo VND.
- DiscountVND null được quy ước là **không có chiết khấu**, tương đương 0 cho phép tính NetVND. Quy tắc này là giả định đã được xác nhận cho bài tập; trong dữ liệu thật, null có thể có nghĩa chưa biết và cần xử lý khác.

### 2.2. Các cột sẽ tạo

| Cột mới | Công thức nghiệp vụ | Kiểu đầu ra |
|---|---|---|
| **GrossVND** | Quantity × UnitPriceVND | Số nguyên 64-bit |
| **DiscountNormalizedVND** | DiscountVND null thì dùng 0 | Số nguyên 64-bit |
| **NetVND** | GrossVND − DiscountNormalizedVND | Số nguyên 64-bit |
| **OrderMonth** | Ngày đầu tháng của OrderDate | Date |
| **NetPerUnitVND** | NetVND ÷ Quantity | Number, có thể null |
| **RevenueBand** | NetVND từ 400.000 trở lên là HIGH | Text |

RevenueBand chỉ là nhãn minh họa theo ngưỡng của bài thực hành, không phải định nghĩa phân khúc doanh thu của doanh nghiệp.

### 2.3. Kết quả kỳ vọng

| TxnID | GrossVND | DiscountNormalizedVND | NetVND | OrderMonth | NetPerUnitVND |
|---|---:|---:|---:|---|---:|
| T001 | **300.000** | **10.000** | **290.000** | 2026-11-01 | **145.000** |
| T002 | **400.000** | **0** | **400.000** | 2026-11-01 | **400.000** |
| T003 | **450.000** | **30.000** | **420.000** | 2026-11-01 | **140.000** |
| T004 | **500.000** | **50.000** | **450.000** | 2026-11-01 | **225.000** |
| T005 | **400.000** | **0** | **400.000** | 2026-12-01 | **400.000** |
| T006 | **500.000** | **0** | **500.000** | 2026-12-01 | **250.000** |
| **Tổng** | **2.550.000** | **90.000** | **2.460.000** | | |

Tổng Quantity = **11**. Tổng NetVND tháng 11 = **1.560.000 VND**; tháng 12 = **900.000 VND**. Các tổng này dùng để kiểm tra công thức cột tùy chỉnh.

## 3. Khai báo kiểu dữ liệu đầu vào trước khi tính

### 3.1. Kiểu dữ liệu nguồn

Trước khi thêm cột, đặt kiểu dữ liệu rõ ràng cho các trường nguồn:

| Cột | Kiểu M đề xuất | Lý do |
|---|---|---|
| TxnID | type text | Mã định danh |
| OrderDate | type date | Lọc và nhóm theo thời gian |
| ProductID | type text | Giữ mã và số 0 đầu |
| Quantity | Int64.Type | Số lượng nguyên |
| UnitPriceVND | Int64.Type | Đơn giá VND nguyên |
| DiscountVND | Int64.Type | Chiết khấu VND nguyên; cho phép null theo dữ liệu |

Không dùng kiểu Number cho mã định danh chỉ vì mã trông giống số. Mã 0012 phải giữ số 0 đầu nếu đó là một phần của mã.

### 3.2. Thay đổi kiểu trong Power Query

Trong Power Query Editor:

1. Chọn cột TxnID và ProductID, đặt **Text**.
2. Chọn OrderDate, đặt **Date**.
3. Chọn Quantity, UnitPriceVND và DiscountVND, đặt **Whole Number** nếu dữ liệu là số nguyên.
4. Kiểm tra biểu tượng kiểu dữ liệu trên từng tiêu đề cột.
5. Mở bước Changed Type trong Applied Steps để xem M code được tạo.

Nếu dữ liệu ngày và số đến từ văn bản theo định dạng Việt Nam, dùng **Change Type → Using Locale** để chọn đúng locale. Chuyển kiểu sai có thể tạo Error; không thay mọi lỗi bằng 0 để làm sạch bảng.

### 3.3. Kiểu đầu vào và kiểu đầu ra là hai việc riêng

Khai báo kiểu đầu ra cho cột mới không tự sửa kiểu dữ liệu của các cột nguồn. Nếu UnitPriceVND đang là Text, biểu thức [Quantity] * [UnitPriceVND] có thể lỗi dù Table.AddColumn có tham số Int64.Type.

Thứ tự nên dùng:

1. Đọc dữ liệu nguồn.
2. Chuẩn hóa kiểu đầu vào.
3. Kiểm dữ liệu lỗi/null.
4. Tạo cột tùy chỉnh và khai báo kiểu đầu ra.
5. Kiểm kết quả.
6. Load vào mô hình hoặc báo cáo.

## 4. Tạo cột tùy chỉnh bằng giao diện

### 4.1. Mở Custom Column

Trong Power Query Editor:

1. Chọn query SalesInput.
2. Chọn **Add Column → Custom Column**.
3. Nhập tên cột mới, ví dụ GrossVND.
4. Nhập biểu thức:

~~~powerquery
[Quantity] * [UnitPriceVND]
~~~

5. Chọn OK.
6. Kiểm tra kết quả từng dòng và biểu tượng kiểu dữ liệu của cột mới.

Trong hộp thoại Custom Column, người dùng thường nhập **biểu thức của dòng hiện tại**. Power Query tạo bước M tương ứng với each. Ví dụ, biểu thức trên được sinh thành dạng:

~~~powerquery
Table.AddColumn(
    #"Changed Type",
    "GrossVND",
    each [Quantity] * [UnitPriceVND]
)
~~~

### 4.2. Khai báo kiểu đầu ra

Hộp thoại Custom Column giúp nhập công thức; kiểu dữ liệu có thể được đặt sau khi tạo bằng biểu tượng kiểu trên header. Để khai báo kiểu ngay trong bước M, mở **Home → Advanced Editor** hoặc thanh công thức và thêm tham số thứ tư cho Table.AddColumn:

~~~powerquery
Table.AddColumn(
    #"Changed Type",
    "GrossVND",
    each [Quantity] * [UnitPriceVND],
    Int64.Type
)
~~~

Tham số cuối **Int64.Type** là kiểu đầu ra của cột mới. Nếu bỏ qua, cột có thể được suy luận hoặc để ở kiểu Any tùy biểu thức và bước tiếp theo; khai báo rõ giúp hợp đồng kiểu dữ liệu dễ đọc hơn.

### 4.3. Đổi tên bước theo ý nghĩa

Power Query tạo tên bước như Added Custom hoặc Added Custom1. Có thể đổi thành:

- Added GrossVND.
- Added DiscountNormalizedVND.
- Added NetVND.
- Added OrderMonth.

Tên bước rõ ràng giúp đọc chuỗi biến đổi trong Applied Steps và M code. Không dùng tên chung chung như Custom1, Step2 cho quy trình có nhiều phép tính.

## 5. Cú pháp Table.AddColumn và kiểu đầu ra

### 5.1. Cấu trúc hàm

Dạng tổng quát:

~~~powerquery
Table.AddColumn(
    table,
    newColumnName,
    columnGenerator,
    optional columnType
)
~~~

| Tham số | Ý nghĩa |
|---|---|
| **table** | Bảng đầu vào |
| **newColumnName** | Tên cột mới |
| **columnGenerator** | Hàm tính giá trị cho mỗi dòng |
| **columnType** | Kiểu dữ liệu của cột mới, nếu khai báo |

Ví dụ:

~~~powerquery
Table.AddColumn(
    SalesInput,
    "GrossVND",
    each [Quantity] * [UnitPriceVND],
    Int64.Type
)
~~~

Table.AddColumn giữ các cột hiện có và thêm một cột mới. Mỗi dòng đầu ra nhận giá trị được tính từ record tương ứng của dòng đầu vào.

### 5.2. Các kiểu đầu ra thường dùng

| Kiểu M | Dùng cho | Ví dụ |
|---|---|---|
| **Int64.Type** | Số nguyên 64-bit | Quantity, tiền VND nguyên |
| **type number** | Số thập phân | Tỷ lệ, giá trị chia có phần lẻ |
| **type nullable number** | Số hoặc null | NetPerUnit khi Quantity bằng 0 |
| **type text** | Văn bản | HIGH, STANDARD, trạng thái |
| **type date** | Ngày không có giờ | OrderMonth |
| **type datetime** | Ngày và giờ | ProcessedAt |
| **Currency.Type** | Số thập phân cố định theo kiểu Currency của M | Giá trị tiền có độ chính xác cố định |

Với bộ mẫu VND nguyên, dùng Int64.Type cho GrossVND, DiscountNormalizedVND và NetVND. Với NetPerUnitVND, phép chia có thể cho kết quả thập phân nên dùng type nullable number.

Currency.Type là kiểu fixed decimal với độ chính xác cố định của Power Query; không đồng nghĩa định dạng hiển thị ký hiệu VND. Chọn kiểu theo độ chính xác nguồn và quy tắc tính toán, không chọn chỉ vì tên có chữ Currency.

### 5.3. Kiểu đầu ra không phải định dạng hiển thị

Kiểu dữ liệu quyết định cách Power Query xử lý giá trị; định dạng hiển thị quyết định người xem thấy số ra sao trong Excel hoặc Power BI.

Ví dụ:

- Int64.Type giữ 290000 là số nguyên.
- Number format có thể hiển thị 290.000 hoặc 290,000 tùy locale.
- Thêm hậu tố “VND” bằng định dạng hiển thị không làm số biến thành Text.
- Dùng Text.From([NetVND]) & " VND" sẽ tạo văn bản, không còn là measure số thuận tiện để cộng.

Hãy giữ cột tiền ở dạng số trong mô hình và định dạng đơn vị ở lớp trình bày.

### 5.4. Kiểu nullable

Nếu biểu thức có thể trả về null, khai báo kiểu nullable phù hợp:

~~~powerquery
Table.AddColumn(
    PreviousStep,
    "NetPerUnitVND",
    each if [Quantity] = 0 then null else [NetVND] / [Quantity],
    type nullable number
)
~~~

Null có nghĩa không có giá trị xác định. Không thay null bằng 0 nếu 0 mang ý nghĩa nghiệp vụ khác với “không tính được” hoặc “chưa có dữ liệu”.

## 6. Tạo các cột tính toán bằng each

### 6.1. Cột GrossVND

GrossVND = Quantity × UnitPriceVND.

~~~powerquery
#"Added GrossVND" = Table.AddColumn(
    #"Changed Type",
    "GrossVND",
    each [Quantity] * [UnitPriceVND],
    Int64.Type
)
~~~

Với T001: 2 × 150.000 = **300.000 VND**. Với T004: 2 × 250.000 = **500.000 VND**.

### 6.2. Chuẩn hóa DiscountVND null

Theo giả định của bài, DiscountVND null được hiểu là không có chiết khấu:

~~~powerquery
#"Added DiscountNormalizedVND" = Table.AddColumn(
    #"Added GrossVND",
    "DiscountNormalizedVND",
    each if [DiscountVND] = null then 0 else [DiscountVND],
    Int64.Type
)
~~~

Kết quả:

- T001: 10.000.
- T002: 0 vì nguồn null.
- T003: 30.000.
- T004: 50.000.
- T005: 0.
- T006: 0 vì nguồn null.

Không áp dụng mặc định null = 0 cho mọi cột. Với CustomerID null, không thể tự biến thành một khách hàng có mã 0; với OrderDate null, không thể tự gán một ngày giả.

### 6.3. Cột NetVND

NetVND = GrossVND − DiscountNormalizedVND.

~~~powerquery
#"Added NetVND" = Table.AddColumn(
    #"Added DiscountNormalizedVND",
    "NetVND",
    each [GrossVND] - [DiscountNormalizedVND],
    Int64.Type
)
~~~

T001 có NetVND = 300.000 − 10.000 = **290.000 VND**. T004 có NetVND = 500.000 − 50.000 = **450.000 VND**.

### 6.4. Cột OrderMonth

Tạo ngày đầu tháng từ OrderDate:

~~~powerquery
#"Added OrderMonth" = Table.AddColumn(
    #"Added NetVND",
    "OrderMonth",
    each Date.StartOfMonth(Date.From([OrderDate])),
    type date
)
~~~

Date.From chuyển DateTime về Date nếu đầu vào có giờ; Date.StartOfMonth trả về ngày đầu tháng. Khai báo type date để cột này là ngày, không phải chuỗi "2026-11".

Nếu OrderDate có thể null, cần xử lý trước:

~~~powerquery
each if [OrderDate] = null then null
else Date.StartOfMonth(Date.From([OrderDate]))
~~~

Khi đó kiểu đầu ra phù hợp là **type nullable date**.

### 6.5. Cột NetPerUnitVND

NetPerUnitVND = NetVND ÷ Quantity. Quantity bằng 0 thì không thể chia:

~~~powerquery
#"Added NetPerUnitVND" = Table.AddColumn(
    #"Added OrderMonth",
    "NetPerUnitVND",
    each
        if [Quantity] = null or [Quantity] = 0 or [NetVND] = null then null
        else Number.From([NetVND]) / Number.From([Quantity]),
    type nullable number
)
~~~

Cột này dùng type nullable number vì:

- Phép chia có thể tạo số thập phân.
- Quantity null hoặc 0 thì kết quả null.
- Không biến trường hợp không xác định thành 0.

Với T003: 420.000 ÷ 3 = **140.000 VND/đơn vị**.

### 6.6. Cột RevenueBand

Tạo nhãn theo ngưỡng minh họa 400.000 VND:

~~~powerquery
#"Added RevenueBand" = Table.AddColumn(
    #"Added NetPerUnitVND",
    "RevenueBand",
    each if [NetVND] = null then "UNKNOWN"
         else if [NetVND] >= 400000 then "HIGH"
         else "STANDARD",
    type text
)
~~~

Ngưỡng này chỉ là quy tắc minh họa. Nếu ngưỡng thay đổi theo kỳ hoặc nhóm sản phẩm, nên lưu thành tham số hoặc bảng cấu hình thay vì lặp số cố định trong nhiều query.

## 7. M code hoàn chỉnh cho bộ dữ liệu

### 7.1. Tạo query từ Excel Table

Trong Excel, nếu dữ liệu nguồn là Table tên SalesInput, có thể dùng:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesInput"]}[Content],
    #"Changed Type" = Table.TransformColumnTypes(
        Source,
        {
            {"TxnID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"Quantity", Int64.Type},
            {"UnitPriceVND", Int64.Type},
            {"DiscountVND", Int64.Type}
        },
        "vi-VN"
    ),
    #"Added GrossVND" = Table.AddColumn(
        #"Changed Type",
        "GrossVND",
        each [Quantity] * [UnitPriceVND],
        Int64.Type
    ),
    #"Added DiscountNormalizedVND" = Table.AddColumn(
        #"Added GrossVND",
        "DiscountNormalizedVND",
        each if [DiscountVND] = null then 0 else [DiscountVND],
        Int64.Type
    ),
    #"Added NetVND" = Table.AddColumn(
        #"Added DiscountNormalizedVND",
        "NetVND",
        each [GrossVND] - [DiscountNormalizedVND],
        Int64.Type
    ),
    #"Added OrderMonth" = Table.AddColumn(
        #"Added NetVND",
        "OrderMonth",
        each Date.StartOfMonth(Date.From([OrderDate])),
        type date
    ),
    #"Added NetPerUnitVND" = Table.AddColumn(
        #"Added OrderMonth",
        "NetPerUnitVND",
        each
            if [Quantity] = null or [Quantity] = 0 or [NetVND] = null then null
            else Number.From([NetVND]) / Number.From([Quantity]),
        type nullable number
    ),
    #"Added RevenueBand" = Table.AddColumn(
        #"Added NetPerUnitVND",
        "RevenueBand",
        each if [NetVND] = null then "UNKNOWN"
             else if [NetVND] >= 400000 then "HIGH"
             else "STANDARD",
        type text
    )
in
    #"Added RevenueBand"
~~~

Trong Power BI Desktop, thay bước Source bằng connector thực tế như Excel.Workbook, Csv.Document hoặc Sql.Database; các bước Table.AddColumn phía sau có thể giữ nếu schema đầu vào tương ứng.

### 7.2. Đọc chuỗi bước let/in

Trong M:

- **let** bắt đầu danh sách bước và biến.
- Mỗi bước có tên và biểu thức được gán bằng dấu bằng.
- Dấu phẩy phân cách các bước.
- **in** chỉ định biểu thức cuối cùng trả kết quả.
- Bước sau tham chiếu tên bước trước, nên thứ tự phụ thuộc rất quan trọng.

Ví dụ, Added NetVND dùng Added DiscountNormalizedVND. Nếu đổi thứ tự và gọi một bước chưa tồn tại, query sẽ lỗi.

Tên bước có khoảng trắng thường được đặt trong dạng **#"... "**, ví dụ #"Added GrossVND". Đây là cú pháp định danh bước của M, không phải tên cột.

### 7.3. Mỗi bước trả về một bảng mới

Table.AddColumn không sửa tại chỗ bảng trước. Nó trả về một bảng có thêm cột. Các bước let giữ kết quả từng bước bằng tên riêng; query cuối cùng trả về bảng ở biểu thức sau in.

Điều này giúp:

- Xem lại kết quả trung gian trong Applied Steps.
- Xác định bước gây lỗi.
- So sánh số dòng trước và sau phép tính.
- Giữ logic có thể đọc và bảo trì.

## 8. Dùng let/in bên trong each

### 8.1. Khi biểu thức có nhiều bước

Khi một phép tính cần chuẩn hóa nhiều trường, có thể viết let/in bên trong each:

~~~powerquery
Table.AddColumn(
    PreviousStep,
    "NetVND",
    each
        let
            gross = [Quantity] * [UnitPriceVND],
            discount = if [DiscountVND] = null then 0 else [DiscountVND],
            net = gross - discount
        in
            net,
    Int64.Type
)
~~~

Mỗi dòng có các biến cục bộ gross, discount và net. Biểu thức sau in trả về net cho dòng đó.

### 8.2. Dùng tên biến rõ nghĩa

Tên biến nên diễn tả ý nghĩa:

- gross.
- normalizedDiscount.
- netAmount.
- orderMonth.

Tránh tên a, b, x trong biểu thức dài. Tên biến dễ đọc giúp người kiểm tra nhận ra thứ tự tính và phát hiện sai công thức.

### 8.3. each lồng nhau và phạm vi tham số

Nếu dùng each lồng nhau, dấu gạch dưới có thể gây nhầm vì mỗi hàm có tham số riêng. Ví dụ trong List.Transform lồng trong Table.AddColumn, _ ở hàm trong là phần tử danh sách, không phải record của dòng bên ngoài.

Khi logic phức tạp, khai báo tham số tường minh:

~~~powerquery
(row as record) =>
    let
        quantity = row[Quantity],
        price = row[UnitPriceVND]
    in
        quantity * price
~~~

Cách này dài hơn nhưng giúp phân biệt rõ record dòng và phần tử của danh sách.

## 9. Xử lý null, lỗi và dữ liệu không hợp lệ

### 9.1. Null không đồng nghĩa 0

Null thể hiện thiếu hoặc không xác định. Zero là một giá trị số thực.

| Trường hợp | Ý nghĩa có thể có | Cách xử lý |
|---|---|---|
| DiscountVND null | Theo quy tắc bài này: không chiết khấu | Chuẩn hóa thành 0 |
| Quantity null | Không biết số lượng | Giữ null hoặc đưa vào hàng lỗi |
| UnitPriceVND null | Không biết đơn giá | Không tính GrossVND |
| OrderDate null | Không xác định kỳ | Không tự gán tháng |
| NetPerUnit khi Quantity = 0 | Không thể chia | Trả null và ghi trạng thái |

Chỉ thay null bằng 0 khi chủ dữ liệu xác nhận đó là quy tắc nghiệp vụ. Không dùng Replace Errors With 0 để làm bảng có vẻ sạch.

### 9.2. Dùng try ... otherwise có kiểm soát

Nếu nguồn có thể chứa chuỗi trong cột số, có thể dùng try để tránh toàn query dừng ngay tại phép tính:

~~~powerquery
Table.AddColumn(
    PreviousStep,
    "GrossVND",
    each try Int64.From([Quantity]) * Int64.From([UnitPriceVND]) otherwise null,
    type nullable number
)
~~~

Biểu thức này trả null nếu chuyển đổi hoặc phép nhân lỗi. Tuy nhiên, nếu chỉ làm vậy, người kiểm tra khó biết null là dữ liệu thiếu hay lỗi chuyển kiểu. Vì vậy nên thêm cột trạng thái chẩn đoán.

### 9.3. Tạo cột CalculationStatus

~~~powerquery
Table.AddColumn(
    PreviousStep,
    "CalculationStatus",
    each
        let
            quantityResult = try Int64.From([Quantity]),
            priceResult = try Int64.From([UnitPriceVND])
        in
            if quantityResult[HasError] or priceResult[HasError] then "INVALID_INPUT"
            else if quantityResult[Value] = null or priceResult[Value] = null then "MISSING_INPUT"
            else if quantityResult[Value] <= 0 then "NON_POSITIVE_QUANTITY"
            else if priceResult[Value] < 0 then "NEGATIVE_UNIT_PRICE"
            else "OK",
    type text
)
~~~

Kết quả:

- **MISSING_INPUT:** thiếu Quantity hoặc UnitPriceVND.
- **INVALID_INPUT:** giá trị không chuyển được thành số hoặc phép tính lỗi.
- **NON_POSITIVE_QUANTITY:** số lượng bằng 0 hoặc âm.
- **NEGATIVE_UNIT_PRICE:** đơn giá âm, cần xác minh nguồn hoặc quy tắc điều chỉnh.
- **OK:** đầu vào đáp ứng điều kiện cơ bản.

Trong triển khai thực tế, có thể mở rộng kiểm tra UnitPriceVND âm, DiscountVND âm hoặc DiscountNormalizedVND lớn hơn GrossVND.

### 9.4. Không để try che lỗi nghiệp vụ

try ... otherwise null hữu ích để query tiếp tục chạy, nhưng không phải cách sửa dữ liệu. Cần:

1. Giữ giá trị nguồn để truy vết.
2. Ghi cột CalculationStatus hoặc ErrorReason.
3. Tách các dòng lỗi thành query ngoại lệ.
4. Đếm số lỗi và báo cho người sở hữu nguồn.
5. Chỉ đưa dòng hợp lệ vào chỉ số khi quy tắc nghiệp vụ cho phép.

Nếu báo cáo doanh thu bỏ các dòng lỗi, phải công bố số dòng bị loại và giá trị liên quan nếu có thể xác định. Không âm thầm bỏ doanh thu.

## 10. Kiểm tra kiểu đầu ra và kết quả tính toán

### 10.1. Kiểm biểu tượng kiểu trên header

Trong Power Query Editor, biểu tượng trước tên cột cho biết kiểu dữ liệu. Kiểm:

- GrossVND: Whole Number.
- DiscountNormalizedVND: Whole Number.
- NetVND: Whole Number.
- OrderMonth: Date.
- NetPerUnitVND: Decimal Number.
- RevenueBand: Text.

Nếu cột tiền hiển thị ABC, nó đang là Text. Nếu hiển thị ABC 123, có thể là Any. Cần kiểm và đặt kiểu phù hợp trước khi load.

### 10.2. Kiểm số dòng trước và sau AddColumn

Thêm cột tính toán không nên làm thay đổi số dòng. Nếu nguồn có 6 dòng thì sau GrossVND, NetVND và OrderMonth vẫn phải có 6 dòng.

Nếu số dòng thay đổi, hãy kiểm bước khác như Filtered Rows, Removed Errors, Grouped Rows hoặc Merge; Table.AddColumn bản thân chỉ bổ sung cột.

### 10.3. Kiểm tổng độc lập

| Chỉ tiêu | Kết quả kỳ vọng |
|---|---:|
| Số dòng | **6** |
| Tổng Quantity | **11** |
| Tổng GrossVND | **2.550.000 VND** |
| Tổng DiscountNormalizedVND | **90.000 VND** |
| Tổng NetVND | **2.460.000 VND** |
| NetVND tháng 11 | **1.560.000 VND** |
| NetVND tháng 12 | **900.000 VND** |

Đối chiếu:

\[
GrossVND - DiscountNormalizedVND = NetVND
\]

\[
2.550.000 - 90.000 = 2.460.000
\]

Nếu tổng không khớp, kiểm từng dòng, đặc biệt là null, kiểu dữ liệu và bước chuẩn hóa chiết khấu.

### 10.4. Kiểm phân loại RevenueBand

Với ngưỡng 400.000 VND:

| TxnID | NetVND | RevenueBand |
|---|---:|---|
| T001 | 290.000 | STANDARD |
| T002 | 400.000 | HIGH |
| T003 | 420.000 | HIGH |
| T004 | 450.000 | HIGH |
| T005 | 400.000 | HIGH |
| T006 | 500.000 | HIGH |

Có **5 HIGH** và **1 STANDARD**. Kiểm điều kiện biên bằng một dòng đúng 400.000 để xác nhận toán tử >= được dùng đúng; nếu dùng >, T002 và T005 sẽ bị phân loại khác.

## 11. Mở rộng: tham số hóa và tái sử dụng hàm

### 11.1. Dùng bảng tham số thay cho số cố định

Nếu ngưỡng RevenueBand thay đổi theo báo cáo, có thể tạo query Parameters hoặc bảng cấu hình. Ví dụ ngưỡng HighRevenueThreshold = 400000.

Khi dùng tham số, biểu thức cột:

~~~powerquery
each if [NetVND] >= HighRevenueThreshold then "HIGH" else "STANDARD"
~~~

Kiểu đầu ra vẫn là type text. Tham số giúp đổi ngưỡng ở một nơi thay vì sửa nhiều công thức.

### 11.2. Tạo hàm M tái sử dụng

Nếu nhiều query cần tính NetVND theo cùng quy tắc, có thể tạo function:

~~~powerquery
(quantity as nullable number, unitPrice as nullable number, discount as nullable number) as nullable number =>
    if quantity = null or unitPrice = null then null
    else quantity * unitPrice - (if discount = null then 0 else discount)
~~~

Đặt tên hàm, ví dụ **fnNetAmountVND**, rồi gọi trong Table.AddColumn:

~~~powerquery
Table.AddColumn(
    PreviousStep,
    "NetVND",
    each fnNetAmountVND([Quantity], [UnitPriceVND], [DiscountVND]),
    Int64.Type
)
~~~

Nếu hàm có thể trả số thập phân hoặc null, khai báo kiểu đầu ra phù hợp với quy tắc tiền. Đừng khai báo Int64.Type nếu hàm có thể tạo giá trị fractional mà chưa có quy tắc làm tròn.

### 11.3. Khi nào không nên tạo function?

Một biểu thức đơn giản chỉ dùng một lần có thể để trực tiếp trong Table.AddColumn. Tạo function khi:

- Quy tắc được dùng ở nhiều query.
- Logic có nhiều nhánh hoặc cần kiểm thử riêng.
- Muốn có một nơi duy nhất quản lý định nghĩa.
- Cần truyền tham số rõ ràng.

Function dùng chung phải có mô tả tham số, kiểu, cách xử lý null và ví dụ. Nếu mỗi query cần một quy tắc khác nhau, không nên ép tất cả vào một hàm chung quá phức tạp.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng each nhưng không hiểu row context | Truy cập sai trường hoặc sai kiểu phần tử | Xác định hàm nhận record hay list item |
| Tên cột trong biểu thức không còn tồn tại | Expression.Error | Kiểm các bước rename/remove trước đó |
| Bỏ kiểu đầu ra | Cột có thể ở Any hoặc kiểu suy luận không ổn định | Khai báo tham số columnType hoặc TransformColumnTypes |
| Khai báo Int64 cho tỷ lệ có phần thập phân | Mất độ chính xác hoặc chuyển kiểu lỗi | Dùng type number hoặc quy tắc làm tròn rõ |
| Khai báo Text cho cột tiền | Không tổng hợp số được | Giữ tiền dạng số, chỉ định dạng ở lớp trình bày |
| UnitPriceVND là Text | Phép nhân lỗi | Chuẩn hóa đầu vào trước AddColumn |
| Dùng null = 0 cho mọi cột | Biến dữ liệu thiếu thành giá trị giả | Chỉ chuẩn hóa khi nghiệp vụ xác nhận |
| Quantity = 0 vẫn chia | Lỗi chia cho 0 | Kiểm null/0 và trả null hoặc trạng thái lỗi |
| try ... otherwise null không có cột lỗi | Dữ liệu sai bị che giấu | Tạo CalculationStatus và query ngoại lệ |
| Dùng Date.ToText cho OrderMonth rồi nhóm | Kỳ trở thành Text | Giữ type date, định dạng hiển thị sau |
| Viết let/in sai thứ tự | Bước tham chiếu biến chưa tồn tại | Đặt bước theo dependency và kiểm dấu phẩy |
| Dùng each lồng nhau với dấu _ | Tham chiếu nhầm tham số | Dùng tên tham số tường minh |
| Chuyển mã ID sang Number | Mất số 0 đầu | Dùng type text |
| Dùng Currency.Type chỉ vì là tiền | Kiểu fixed decimal có độ chính xác khác kỳ vọng | Chọn Int64, number hoặc Currency theo dữ liệu |
| Không kiểm số dòng sau AddColumn | Không phát hiện bước khác làm mất dòng | So row count trước/sau từng bước |
| Coi format là data type | Cột vẫn là Text dù nhìn giống số | Kiểm biểu tượng kiểu và M code |

## 13. Bài tập thực hành

Dùng sáu dòng T001–T006 trong mục 2. DiscountVND null được hiểu là 0 theo giả định bài tập.

**Câu 1.** Giải thích each là gì trong Table.AddColumn. Viết biểu thức each [Quantity] * [UnitPriceVND] dưới dạng hàm có tham số row tường minh.

**Câu 2.** Viết bước Table.AddColumn tạo GrossVND và khai báo kiểu đầu ra Int64.Type.

**Câu 3.** Viết biểu thức tạo DiscountNormalizedVND, trong đó null được thay bằng 0. Giải thích vì sao chỉ được làm vậy khi có quy tắc nghiệp vụ xác nhận.

**Câu 4.** Viết bước tạo NetVND từ GrossVND và DiscountNormalizedVND. Kết quả T001 và T004 là bao nhiêu?

**Câu 5.** Viết biểu thức tạo OrderMonth dưới dạng Date và khai báo type date. Vì sao không nên chuyển thành Text ngay ở bước tính?

**Câu 6.** Viết cột NetPerUnitVND có kiểm tra Quantity null hoặc 0 và kiểu đầu ra type nullable number.

**Câu 7.** Phân biệt Int64.Type, type number, type text, type date và Currency.Type. Chọn kiểu phù hợp cho sáu cột kết quả của bài.

**Câu 8.** Nếu UnitPriceVND chứa chuỗi "150.000 VND", phép nhân có thể xảy ra điều gì? Đề xuất cách xử lý mà không âm thầm thay lỗi bằng 0.

**Câu 9.** Viết cột CalculationStatus để phân biệt MISSING_INPUT, INVALID_INPUT, NON_POSITIVE_QUANTITY và OK.

**Câu 10.** Tính tổng GrossVND, DiscountNormalizedVND, NetVND, NetVND tháng 11 và tháng 12. Các số có đối soát được không?

**Câu 11.** Trong hộp thoại Custom Column, người dùng nhập biểu thức nào để tạo GrossVND? M code sinh ra có dạng gì và khai báo kiểu đầu ra ở đâu?

**Câu 12.** Khi nào nên tạo function M tái sử dụng thay vì lặp biểu thức trong nhiều Table.AddColumn?

### Gợi ý tự đối chiếu

1. each tạo hàm ẩn danh nhận phần tử hiện tại; trong Table.AddColumn phần tử là record dòng. Dạng tường minh: (row as record) => row[Quantity] * row[UnitPriceVND].
2. Table.AddColumn(PreviousStep, "GrossVND", each [Quantity] * [UnitPriceVND], Int64.Type).
3. each if [DiscountVND] = null then 0 else [DiscountVND]. Null chỉ được coi là không chiết khấu khi định nghĩa dữ liệu xác nhận.
4. NetVND = GrossVND − DiscountNormalizedVND. T001 **290.000 VND**; T004 **450.000 VND**.
5. Date.StartOfMonth(Date.From([OrderDate])) với type date. Giữ Date giúp lọc, sắp xếp và tạo quan hệ lịch đúng.
6. each if [Quantity] = null or [Quantity] = 0 or [NetVND] = null then null else Number.From([NetVND]) / Number.From([Quantity]), type nullable number.
7. GrossVND, DiscountNormalizedVND, NetVND: Int64.Type; NetPerUnitVND: type nullable number; OrderMonth: type date; RevenueBand: type text. Currency.Type chỉ dùng khi cần fixed decimal theo độ chính xác của kiểu đó.
8. Text không nhân trực tiếp an toàn với số; chuyển kiểu có thể tạo Error. Chuẩn hóa bằng Change Type/Using Locale, dùng try để phân loại lỗi và giữ cột CalculationStatus; không thay lỗi bằng 0.
9. Dùng let để tạo quantityResult = try Int64.From([Quantity]) và priceResult = try Int64.From([UnitPriceVND]); kiểm HasError trước, sau đó kiểm Value null, số lượng không dương và đơn giá âm; trả trạng thái bằng type text.
10. Gross **2.550.000 VND**; Discount **90.000 VND**; Net **2.460.000 VND**; tháng 11 **1.560.000 VND**; tháng 12 **900.000 VND**. Gross − Discount = Net.
11. Trong hộp thoại nhập [Quantity] * [UnitPriceVND]. M code thường sinh Table.AddColumn(..., each [Quantity] * [UnitPriceVND]); thêm tham số thứ tư Int64.Type hoặc đặt kiểu ở bước TransformColumnTypes sau đó.
12. Khi logic được dùng nhiều query, có nhiều nhánh hoặc cần kiểm thử/bảo trì tập trung. Biểu thức đơn giản chỉ dùng một lần có thể để trực tiếp trong Table.AddColumn.

### Checklist nghiệm thu cột tùy chỉnh M

- [ ] Đã xác định grain và ý nghĩa từng dòng nguồn.
- [ ] Tên trường trong biểu thức khớp schema sau các bước rename/remove.
- [ ] Kiểu dữ liệu đầu vào được chuẩn hóa trước phép tính.
- [ ] each được dùng trong đúng ngữ cảnh hàm; record dòng không bị nhầm với list item.
- [ ] Table.AddColumn có tên cột mới rõ nghĩa.
- [ ] Kiểu đầu ra được khai báo phù hợp: Int64, number, nullable number, text hoặc date.
- [ ] Giá trị null được xử lý theo quy tắc nghiệp vụ, không tự mặc định thành 0.
- [ ] Phép chia có kiểm tra null và mẫu số bằng 0.
- [ ] try ... otherwise không che lỗi; có CalculationStatus hoặc query ngoại lệ.
- [ ] Đã kiểm các dòng mẫu và điều kiện biên.
- [ ] Số dòng trước/sau các bước AddColumn không thay đổi ngoài dự kiến.
- [ ] Tổng GrossVND, DiscountNormalizedVND và NetVND đối soát được.
- [ ] OrderMonth vẫn là Date để lọc và nhóm thời gian.
- [ ] RevenueBand dùng ngưỡng có định nghĩa và chủ sở hữu rõ ràng.
- [ ] M code let/in có thứ tự phụ thuộc đúng và tên bước dễ đọc.
- [ ] Cột tiền vẫn là số trong mô hình; đơn vị và format được xử lý ở lớp trình bày.
- [ ] Query được refresh thử và kiểm lỗi trước khi đưa vào báo cáo.

**Ghi nhớ:** **each** cung cấp phần tử hiện tại cho hàm; trong Table.AddColumn, đó thường là record của một dòng. **Table.AddColumn** thêm giá trị tính toán và tham số thứ tư khai báo kiểu đầu ra. Hãy chuẩn hóa kiểu đầu vào, xử lý null theo quy tắc nghiệp vụ, giữ dấu vết lỗi và đối soát số dòng/tổng trước khi nạp vào mô hình BI.
