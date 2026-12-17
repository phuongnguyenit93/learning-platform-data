# Tổ chức truy vấn nguồn, truy vấn trung gian và bảng nạp cuối

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Thiết kế cấu trúc truy vấn Power Query theo các lớp **Source, Staging, Intermediate và Output**.
2. Phân biệt **Reference** và **Duplicate**, hiểu ảnh hưởng của mỗi lựa chọn tới bảo trì và làm mới.
3. Dùng Query Dependencies và nhóm truy vấn để theo dõi luồng dữ liệu.
4. Quyết định truy vấn nào chỉ tạo kết nối, truy vấn nào được nạp vào worksheet hoặc Data Model.
5. Tổ chức một quy trình biến đổi có thể tái sử dụng, dễ kiểm tra và có đầu ra phù hợp với báo cáo **BUSINESS_INTELLIGENCE**.
6. Làm mới, đối soát và xử lý lỗi khi nguồn hoặc schema thay đổi.

## 1. Vì sao cần tổ chức truy vấn theo lớp?

Một workbook BI thường bắt đầu đơn giản: kết nối một bảng Excel, đổi kiểu cột, thêm doanh thu thuần và tạo PivotTable. Khi báo cáo phát triển, cùng một nguồn có thể phục vụ nhiều đầu ra:

- Báo cáo doanh thu theo tháng và cửa hàng.
- Báo cáo doanh thu theo kênh bán.
- Danh sách giao dịch lỗi cần chủ dữ liệu xử lý.
- Bảng chi tiết đưa vào Data Model để phân tích nhiều chiều.

Nếu mỗi đầu ra tự kết nối lại nguồn và viết lại toàn bộ bước làm sạch, các truy vấn dễ lệch định nghĩa, khó sửa khi nguồn thay đổi và khó biết bảng nào đang được sử dụng. Nếu nạp mọi truy vấn trung gian vào worksheet, workbook có thể chứa nhiều bản sao không cần thiết, gây khó hiểu cho người dùng và tăng dung lượng.

Giải pháp là tổ chức truy vấn thành các lớp có trách nhiệm riêng:

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| **Source** | Kết nối và chọn nguồn dữ liệu ban đầu | Bảng SalesRaw từ Excel hoặc bảng giao dịch trong SQL |
| **Staging** | Chuẩn hóa schema, tên cột, kiểu dữ liệu và khóa | stg_Sales |
| **Intermediate** | Tạo phép tính và quy tắc nghiệp vụ có thể tái sử dụng | int_SalesLine |
| **Output** | Tập dữ liệu cuối cho một mục đích báo cáo cụ thể | out_SalesMonthly, out_SalesExceptions |

**Source và Staging mô tả dữ liệu đến từ đâu và được chuẩn hóa ra sao; Intermediate mô tả logic nghiệp vụ; Output mô tả dữ liệu cần cung cấp cho người dùng hoặc mô hình.**

## 2. Kiến trúc truy vấn đề xuất

Sơ đồ một luồng doanh thu:

~~~mermaid
flowchart TD
    A["Nguồn Excel / CSV / SQL"] --> B["src_SalesRaw"]
    B --> C["stg_Sales"]
    C --> D["int_SalesLine"]
    D --> E["out_SalesMonthly"]
    D --> F["out_SalesExceptions"]
    E --> G["Worksheet / Data Model / Dashboard"]
    F --> H["Bảng rà soát dữ liệu"]
~~~

### 2.1. Source query — truy vấn nguồn

Trách nhiệm:

- Kết nối đúng tệp, bảng, thư mục hoặc database.
- Chọn đúng object cần đọc.
- Giữ tên và giá trị gốc khi cần truy vết.
- Hạn chế biến đổi nghiệp vụ trong lớp này.
- Không tải ra worksheet nếu chỉ là đầu vào cho truy vấn khác.

Một source query tốt giúp người khác nhận ra nguồn và có thể kiểm tra đường dẫn, tên bảng hoặc đối tượng nguồn ngay tại bước đầu.

### 2.2. Staging query — truy vấn chuẩn hóa

Trách nhiệm:

- Chuẩn hóa tên cột và kiểu dữ liệu.
- Trim mã, loại ký tự điều khiển khi có quy tắc.
- Chuẩn hóa ngày, số và đơn vị.
- Giữ các cột nguồn cần thiết để đối soát.
- Kiểm tra schema và đánh dấu giá trị thiếu/lỗi.

Staging không nên chứa logic trình bày riêng cho một biểu đồ. Mục tiêu là cung cấp dữ liệu có cấu trúc ổn định cho nhiều truy vấn tiếp theo.

### 2.3. Intermediate query — truy vấn nghiệp vụ trung gian

Trách nhiệm:

- Tính doanh thu thuần, biên lợi nhuận hoặc chỉ tiêu đã thống nhất.
- Gắn trạng thái hợp lệ/ngoại lệ.
- Kết hợp bảng dimension khi cần và đã kiểm tra khóa.
- Giữ mức hạt rõ ràng, ví dụ một dòng cho mỗi dòng sản phẩm trong đơn.

Logic nghiệp vụ dùng chung nên nằm ở lớp này hoặc trong view/lớp dữ liệu được quản trị tại nguồn. Không tạo nhiều phiên bản công thức KPI riêng trong từng bảng Output.

### 2.4. Output query — truy vấn nạp cuối

Trách nhiệm:

- Chỉ chứa cột cần thiết cho báo cáo hoặc mô hình dữ liệu.
- Có mức hạt và tên trường rõ ràng.
- Có bộ lọc kỳ và phạm vi đúng với mục đích.
- Có thể được nạp vào worksheet, Data Model hoặc Power BI model.
- Có số kiểm soát để đối soát trước khi công bố.

Một Intermediate có thể phục vụ nhiều Output. Ví dụ int_SalesLine cung cấp cả bảng tổng hợp theo tháng và bảng giao dịch ngoại lệ.

## 3. Quy tắc đặt tên và nhóm truy vấn

Khi số lượng truy vấn tăng, tên cần thể hiện vai trò ngay trong danh sách:

| Prefix | Vai trò | Ví dụ |
|---|---|---|
| `src_` | Source | `src_SalesRaw`, `src_Stores` |
| `stg_` | Staging | `stg_Sales`, `stg_Stores` |
| `int_` | Intermediate | `int_SalesLine`, `int_CustomerActivity` |
| `out_` | Output | `out_SalesMonthly`, `out_SalesExceptions` |
| `p_` | Parameter | `pStartDate`, `pFilePath` |
| `fn_` | Function | `fnNormalizeCustomerName` |

Tên nên nhất quán trong toàn workbook. Không cần dùng prefix quá dài hoặc viết tên chỉ có người tạo hiểu.

### 3.1. Tạo Query Groups

Trong Power Query Editor, có thể tạo nhóm để sắp xếp:

- `01 Sources`
- `02 Staging`
- `03 Intermediate`
- `04 Outputs`
- `99 Parameters and Functions`

Thao tác thường dùng:

1. Trong Queries pane, nhấp phải vùng trống hoặc một truy vấn.
2. Chọn **New Group**.
3. Đặt tên nhóm theo vai trò.
4. Kéo truy vấn vào nhóm phù hợp hoặc dùng lệnh Move to Group.

Tên nhóm có số thứ tự giúp danh sách dễ quét, nhưng không quyết định thứ tự thực thi. Power Query quản lý quan hệ phụ thuộc theo biểu thức tham chiếu, không dựa vào vị trí truy vấn trong danh sách.

### 3.2. Ghi mô tả truy vấn

Với truy vấn quan trọng, thêm Description trong Query Properties nếu ứng dụng hỗ trợ. Mô tả nên nêu:

- Nguồn và chủ sở hữu.
- Mức hạt của bảng.
- Quy tắc nghiệp vụ chính.
- Các truy vấn phụ thuộc.
- Nơi nạp dữ liệu.
- Thời điểm dữ liệu và điều kiện refresh.

Ví dụ: `int_SalesLine` — một dòng cho mỗi dòng hàng; doanh thu thuần bằng số lượng nhân đơn giá trừ chiết khấu; dùng cho các báo cáo tổng hợp; không nạp trực tiếp vào worksheet.

## 4. Reference và Duplicate khác nhau thế nào?

Khi tạo truy vấn mới từ một truy vấn hiện có, Power Query cung cấp hai cách thường gặp:

| Cách tạo | Hành vi | Khi nên dùng |
|---|---|---|
| **Reference** | Tạo truy vấn mới tham chiếu kết quả của truy vấn ban đầu | Tạo nhiều nhánh Output dùng chung một lớp chuẩn hóa |
| **Duplicate** | Sao chép định nghĩa các bước hiện có thành truy vấn độc lập | Tạo một nhánh cần chỉnh sửa độc lập hoặc thử nghiệm logic khác |

### 4.1. Reference

Giả sử đã có `stg_Sales`. Nhấp phải truy vấn và chọn **Reference**. Power Query tạo truy vấn mới với biểu thức tham chiếu tới truy vấn gốc, tương đương:

~~~powerquery
let
    Source = stg_Sales
in
    Source
~~~

Sau đó có thể thêm bước riêng trong truy vấn mới:

~~~powerquery
let
    Source = stg_Sales,
    Filtered = Table.SelectRows(
        Source,
        each [OrderDate] >= #date(2026, 11, 1)
    )
in
    Filtered
~~~

Nếu logic chuẩn hóa trong stg_Sales được cập nhật, truy vấn Reference sử dụng định nghĩa mới khi được đánh giá/làm mới. Điều này giúp duy trì một nơi quản lý quy tắc chuẩn hóa.

### 4.2. Duplicate

Chọn **Duplicate** tạo một truy vấn có bản sao các bước M hiện tại. Sau đó, các bước của bản sao có thể được chỉnh sửa độc lập. Nếu sửa truy vấn gốc, bản Duplicate không tự động nhận các thay đổi đó.

Duplicate hữu ích cho:

- Thử một logic biến đổi khác mà không ảnh hưởng truy vấn hiện tại.
- Tạo nhánh thử nghiệm có chủ đích.
- Giữ một phiên bản định nghĩa độc lập trong thời gian ngắn để so sánh.

Nếu dùng Duplicate cho mọi Output, logic làm sạch có thể bị nhân bản. Sau một thời gian, các truy vấn có thể dùng kiểu dữ liệu, quy tắc null hoặc công thức KPI khác nhau.

### 4.3. Reference không đồng nghĩa với lưu vật lý một lần

Reference giúp tái sử dụng định nghĩa truy vấn và tạo quan hệ phụ thuộc rõ ràng. Nó **không bảo đảm** kết quả trung gian được vật chất hóa thành một bảng dùng chung chỉ một lần trong mọi lần refresh.

Tùy connector, query folding, bộ nhớ đệm và cách Power Query đánh giá các nhánh, cùng một nguồn hoặc bước biến đổi có thể được thực thi lại cho các Output khác nhau. Với nguồn lớn, cần đo thời gian và query thực tế; nếu phép biến đổi nặng được dùng rộng rãi, cân nhắc materialize ở data warehouse, dataflow hoặc lớp nguồn được quản trị.

## 5. Ví dụ hoàn chỉnh: từ bảng nguồn đến báo cáo doanh thu tháng

### 5.1. Dữ liệu nguồn

Giả sử workbook có Excel Table tên `SalesRaw` với các cột:

| OrderID | OrderDate | StoreID | Qty | UnitPriceVND | DiscountVND |
|---|---|---|---:|---:|---:|
| O001 | 02/11/2026 | North | 2 | 120.000 | 10.000 |
| O001 | 02/11/2026 | North | 1 | 50.000 | 0 |
| O002 | 03/11/2026 | South | 1 | 350.000 | 0 |
| O003 | 04/11/2026 | North | 3 | 80.000 | 20.000 |
| O004 | 05/11/2026 | South | 1 | 600.000 | 50.000 |

Mức hạt của nguồn là **một dòng hàng trong một đơn hàng**. Một đơn có thể có nhiều dòng, do đó số dòng không bằng số đơn.

Quy tắc:

`NetRevenueVND = Qty × UnitPriceVND − DiscountVND`

### 5.2. Source: src_SalesRaw

Tạo truy vấn nguồn đọc bảng Excel:

~~~powerquery
let
    Source =
        Excel.CurrentWorkbook(){[Name = "SalesRaw"]}[Content]
in
    Source
~~~

Đặt tên truy vấn `src_SalesRaw`. Trong lớp nguồn, giữ dữ liệu như được cung cấp; chỉ thêm các thao tác định vị nguồn cần thiết.

### 5.3. Staging: stg_Sales

Tạo truy vấn mới bằng **Reference** từ `src_SalesRaw`, đặt tên `stg_Sales`:

~~~powerquery
let
    Source = src_SalesRaw,

    SelectedColumns = Table.SelectColumns(
        Source,
        {
            "OrderID",
            "OrderDate",
            "StoreID",
            "Qty",
            "UnitPriceVND",
            "DiscountVND"
        }
    ),

    TypedColumns = Table.TransformColumnTypes(
        SelectedColumns,
        {
            {"OrderID", type text},
            {"OrderDate", type date},
            {"StoreID", type text},
            {"Qty", Int64.Type},
            {"UnitPriceVND", Int64.Type},
            {"DiscountVND", Int64.Type}
        },
        "vi-VN"
    ),

    CleanKeys = Table.TransformColumns(
        TypedColumns,
        {
            {
                "OrderID",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            },
            {
                "StoreID",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    )
in
    CleanKeys
~~~

Staging đã:

- Chỉ giữ các cột cần thiết.
- Chuyển kiểu ngày, số lượng và tiền.
- Trim khóa văn bản.
- Giữ mức hạt một dòng hàng.

Nếu nguồn thực tế có số theo locale khác, ngày dạng text hoặc giá trị lỗi, cần xử lý theo schema và locale thật; không sao chép kiểu dữ liệu mẫu một cách máy móc.

### 5.4. Intermediate: int_SalesLine

Tạo Reference từ `stg_Sales`, đặt tên `int_SalesLine`:

~~~powerquery
let
    Source = stg_Sales,

    AddedNetRevenue = Table.AddColumn(
        Source,
        "NetRevenueVND",
        each
            if [Qty] = null
                or [UnitPriceVND] = null
                or [DiscountVND] = null
            then null
            else [Qty] * [UnitPriceVND] - [DiscountVND],
        Int64.Type
    ),

    AddedRowStatus = Table.AddColumn(
        AddedNetRevenue,
        "RowStatus",
        each
            if [OrderID] = null or [OrderID] = "" then
                "MISSING_ORDER_ID"
            else if [OrderDate] = null then
                "MISSING_ORDER_DATE"
            else if [StoreID] = null or [StoreID] = "" then
                "MISSING_STORE"
            else if [NetRevenueVND] = null then
                "MISSING_AMOUNT_INPUT"
            else
                "VALID",
        type text
    )
in
    AddedRowStatus
~~~

Đây là lớp logic nghiệp vụ dùng chung. Công thức doanh thu thuần chỉ viết một lần; Output tổng hợp và Output ngoại lệ đều dùng kết quả này.

### 5.5. Output: out_SalesMonthly

Tạo Reference từ `int_SalesLine`, đặt tên `out_SalesMonthly`:

~~~powerquery
let
    Source = int_SalesLine,

    ValidRows = Table.SelectRows(
        Source,
        each [RowStatus] = "VALID"
    ),

    AddedMonth = Table.AddColumn(
        ValidRows,
        "MonthStart",
        each Date.StartOfMonth([OrderDate]),
        type date
    ),

    Grouped = Table.Group(
        AddedMonth,
        {"MonthStart", "StoreID"},
        {
            {
                "NetRevenueVND",
                each List.Sum([NetRevenueVND]),
                Int64.Type
            },
            {
                "OrderCount",
                each List.Count(List.Distinct([OrderID])),
                Int64.Type
            },
            {
                "SalesLineCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    )
in
    Grouped
~~~

Output này có một dòng cho mỗi tháng và cửa hàng. `OrderCount` đếm đơn duy nhất; `SalesLineCount` đếm dòng hàng. Hai số khác nhau vì O001 có hai dòng hàng.

### 5.6. Output: out_SalesExceptions

Tạo Reference khác từ `int_SalesLine`, đặt tên `out_SalesExceptions`:

~~~powerquery
let
    Source = int_SalesLine,
    Exceptions = Table.SelectRows(
        Source,
        each [RowStatus] <> "VALID"
    )
in
    Exceptions
~~~

Bảng ngoại lệ giữ các dòng không đủ điều kiện vào KPI. Trong triển khai thực tế, có thể thêm cột nguồn, thời điểm nạp, mã lỗi chi tiết, người xử lý và trạng thái khắc phục.

## 6. Đối soát ví dụ trước khi nạp

Tính doanh thu từng dòng:

| OrderID | Dòng | Phép tính | NetRevenueVND |
|---|---:|---|---:|
| O001 | 1 | 2 × 120.000 − 10.000 | 230.000 |
| O001 | 2 | 1 × 50.000 − 0 | 50.000 |
| O002 | 1 | 1 × 350.000 − 0 | 350.000 |
| O003 | 1 | 3 × 80.000 − 20.000 | 220.000 |
| O004 | 1 | 1 × 600.000 − 50.000 | 550.000 |
| **Tổng** | **5** | | **1.400.000 VND** |

Kết quả `out_SalesMonthly`:

| MonthStart | StoreID | NetRevenueVND | OrderCount | SalesLineCount |
|---|---|---:|---:|---:|
| 01/11/2026 | North | **500.000** | 2 | 3 |
| 01/11/2026 | South | **900.000** | 2 | 2 |
| **Tổng** | | **1.400.000** | **4** | **5** |

Kiểm soát:

- Số dòng nguồn: 5.
- Số dòng hợp lệ: 5.
- Số dòng ngoại lệ: 0.
- Tổng doanh thu ở cấp dòng: 1.400.000 VND.
- Tổng doanh thu ở cấp tháng/cửa hàng: 1.400.000 VND.
- Số đơn duy nhất: 4.

Nếu một đơn có nhiều dòng, cộng `OrderCount` giữa các nhóm chỉ đúng khi một đơn không xuất hiện ở nhiều nhóm cửa hàng/tháng. Trong mô hình thật, xác định rõ quy tắc phân bổ đơn trước khi cộng số đơn giữa các nhóm.

## 7. Query Dependencies: xem luồng phụ thuộc

Trong Power Query Editor, chọn **View → Query Dependencies** để xem sơ đồ truy vấn nào phụ thuộc vào truy vấn nào.

Với ví dụ:

- `src_SalesRaw` là nút nguồn.
- `stg_Sales` tham chiếu `src_SalesRaw`.
- `int_SalesLine` tham chiếu `stg_Sales`.
- `out_SalesMonthly` và `out_SalesExceptions` cùng tham chiếu `int_SalesLine`.

Query Dependencies giúp:

- Nhận ra truy vấn nguồn đang cấp dữ liệu cho nhiều đầu ra.
- Tìm nhánh nào bị ảnh hưởng khi đổi tên hoặc xóa một truy vấn.
- Phát hiện truy vấn không còn được sử dụng.
- Hiểu vì sao refresh một Output cần đánh giá các bước upstream.
- Giải thích luồng dữ liệu cho người kiểm tra hoặc người tiếp nhận workbook.

Sơ đồ phụ thuộc là công cụ đọc kiến trúc. Nó không phải biểu đồ lịch chạy hay cam kết rằng mỗi nút chỉ được thực thi một lần.

## 8. Enable Load, Connection Only và nơi nạp dữ liệu

Không phải truy vấn nào cũng cần tạo một bảng hiển thị cho người dùng.

### 8.1. Excel Power Query

Khi dùng **Close & Load To...**, các lựa chọn phổ biến gồm:

| Cách nạp | Kết quả | Phù hợp với |
|---|---|---|
| **Table** | Nạp kết quả ra worksheet dưới dạng Excel Table | Bảng đầu ra nhỏ cần xem hoặc dùng trực tiếp |
| **Only Create Connection** | Lưu truy vấn và kết nối, không tạo bảng kết quả trên worksheet | Source, Staging, Intermediate |
| **Add this data to the Data Model** | Đưa kết quả vào Excel Data Model | Fact/dimension cần dùng trong PivotTable hoặc mô hình dữ liệu |

Một số phiên bản cho phép kết hợp connection với việc thêm vào Data Model. Tùy chọn có thể thay đổi theo Excel, connector và nguồn.

### 8.2. Power BI Desktop

Trong Power BI Desktop, mỗi query có thuộc tính **Enable load**:

- Bật Enable load cho bảng cần đưa vào semantic model.
- Tắt Enable load cho query nguồn, staging hoặc intermediate chỉ dùng làm bước phụ trợ.
- Dùng **Close & Apply** để áp dụng các thay đổi và nạp những query được bật.

Power BI Desktop không dùng khái niệm worksheet Table giống Excel. Hãy xác định rõ đầu ra cần trở thành bảng trong semantic model hay chỉ là query phụ trợ.

### 8.3. Cấu hình đề xuất cho ví dụ

| Query | Excel | Power BI Desktop |
|---|---|---|
| `src_SalesRaw` | Only Create Connection | Disable Enable Load |
| `stg_Sales` | Only Create Connection | Disable Enable Load |
| `int_SalesLine` | Only Create Connection | Disable Enable Load |
| `out_SalesMonthly` | Load to worksheet hoặc Data Model tùy nhu cầu | Enable Load |
| `out_SalesExceptions` | Load ra worksheet riêng nếu cần rà soát | Enable Load nếu cần trang theo dõi chất lượng |

Không nạp tất cả các lớp vào worksheet chỉ để “giữ lại dữ liệu”. Nếu cần kiểm toán, có thể giữ truy vấn kết nối và bảng ngoại lệ được kiểm soát; không tạo thêm bản sao chi tiết không có người sử dụng.

### 8.4. Connection Only không có nghĩa là không refresh

Một truy vấn chỉ tạo kết nối vẫn có thể được đánh giá khi truy vấn đầu ra phụ thuộc vào nó được refresh. Tắt load chỉ quyết định **không nạp kết quả của truy vấn đó thành bảng/model output**; nó không xóa định nghĩa hoặc cắt quan hệ phụ thuộc.

Ngược lại, một truy vấn được nạp không có nghĩa mọi phụ thuộc sẽ tự cập nhật nếu người dùng đã tắt refresh hoặc cấu hình nguồn không hợp lệ. Cần phân biệt:

- Query definition: các bước M.
- Dependency: truy vấn nào dùng truy vấn nào.
- Load: kết quả có được đưa vào worksheet/model không.
- Refresh: khi nào và bằng cách nào truy vấn được đánh giá lại.

## 9. Tổ chức refresh và phụ thuộc

### 9.1. Refresh đầu ra theo dependency

Khi người dùng refresh `out_SalesMonthly`, Power Query đánh giá các biểu thức upstream cần thiết để tạo kết quả. Người dùng không cần refresh thủ công từng lớp theo thứ tự source → staging → intermediate → output.

Với workbook có nhiều Output, **Refresh All** có thể làm mới nhiều kết nối và truy vấn được cấu hình refresh. Cần kiểm tra phạm vi refresh, credentials và tùy chọn refresh của từng connection/query.

Không dùng thứ tự sắp xếp trong Queries pane làm thứ tự refresh. Quan hệ phụ thuộc mới quyết định đầu vào cần thiết.

### 9.2. Nhiều Output cùng dùng một Intermediate

Ví dụ `out_SalesMonthly` và `out_SalesExceptions` cùng tham chiếu `int_SalesLine`. Điều này giúp logic doanh thu và RowStatus nhất quán.

Tuy nhiên, tùy nguồn và cách đánh giá, cùng một bước có thể được tính lại khi tạo nhiều đầu ra. Nếu nguồn là tệp lớn hoặc phép biến đổi tốn kém, hãy đo thời gian refresh và xem truy vấn nguồn. Không giả định Reference tự tạo cache bền vững.

### 9.3. Background refresh và trạng thái dữ liệu

Excel có các thuộc tính refresh của connection, bao gồm refresh khi mở tệp hoặc background refresh ở những kết nối hỗ trợ. Tên tùy chọn tùy phiên bản và loại nguồn.

Nếu background refresh được bật, người dùng có thể tiếp tục thao tác trong khi truy vấn còn chạy. Vì vậy:

- Không đọc kết quả như thể refresh đã hoàn tất ngay sau khi bấm nút.
- Kiểm tra trạng thái refresh hoặc thời điểm hoàn tất.
- Chỉ phát hành báo cáo khi mọi query bắt buộc đã hoàn tất thành công.
- Ghi thời điểm dữ liệu nguồn được chốt và thời điểm refresh hoàn tất.

## 10. Hiệu năng và query folding

### 10.1. Đẩy thao tác phù hợp về nguồn

Với database hỗ trợ query folding, Power Query có thể chuyển một số bước lọc, chọn cột, đổi kiểu và tổng hợp thành truy vấn chạy tại nguồn.

Để hỗ trợ folding:

1. Lọc kỳ và chọn cột cần thiết sớm khi đúng logic.
2. Tránh tải toàn bộ bảng lớn rồi mới lọc trong bộ nhớ cục bộ.
3. Ưu tiên phép biến đổi mà connector có thể dịch về nguồn.
4. Kiểm tra **View Native Query** hoặc chỉ báo folding khi connector hỗ trợ.
5. Đo hiệu năng trên dữ liệu thực tế.

Không phải mọi bước M đều fold được. Custom function, chuyển đổi văn bản phức tạp, ghép nguồn khác hệ thống hoặc một số phép xử lý có thể làm folding dừng từ bước đó trở đi.

### 10.2. Không dùng Table.Buffer như một mẹo mặc định

`Table.Buffer` có thể buộc Power Query đọc bảng vào bộ nhớ tại một điểm. Nó có thể hữu ích trong một số tình huống cụ thể, nhưng cũng có thể:

- Tăng bộ nhớ sử dụng.
- Làm mất query folding ở các bước sau.
- Không cải thiện hiệu năng nếu nguồn vốn đã được cache hoặc query được tối ưu.
- Làm chậm refresh với bảng lớn.

Chỉ dùng sau khi đã đo và hiểu vấn đề; không thêm Table.Buffer vào mọi Staging hoặc Intermediate.

### 10.3. Khi nào nên chuyển logic lên nguồn?

Nếu một phép biến đổi nặng được nhiều Output dùng chung:

- Tạo view hoặc bảng tổng hợp trong database/warehouse.
- Đưa logic làm sạch và KPI chuẩn vào dataflow hoặc lớp dữ liệu quản trị.
- Dùng Power Query để lọc và định hình tập dữ liệu phù hợp với báo cáo.

Việc materialize ở nguồn có thể giúp kiểm soát hiệu năng, lịch cập nhật và định nghĩa dùng chung tốt hơn. Cần cân nhắc quyền, chi phí lưu trữ, độ trễ và trách nhiệm chủ sở hữu dữ liệu.

## 11. Quản lý lỗi và thay đổi schema

Một quy trình phân lớp giúp xác định lỗi nằm ở đâu:

| Lỗi | Lớp cần kiểm tra trước | Ví dụ |
|---|---|---|
| Không tìm thấy file hoặc mất quyền truy cập | Source | Đường dẫn thay đổi, credential hết hạn |
| Bảng nguồn đổi tên cột | Source/Staging | `UnitPrice` được đổi thành `Unit Price` |
| Ngày hoặc số chuyển kiểu thất bại | Staging | Dữ liệu locale khác hoặc chuỗi lỗi |
| Công thức doanh thu sai | Intermediate | Quên trừ DiscountVND |
| Báo cáo thiếu tháng | Output | Bộ lọc kỳ sai hoặc nhóm theo ngày thay vì tháng |
| Bảng ngoại lệ không được cập nhật | Output/Refresh | Query không được refresh hoặc load |

### 11.1. Kiểm tra schema bắt buộc

Trong staging, có thể kiểm tra các cột bắt buộc trước khi biến đổi:

~~~powerquery
let
    Source = src_SalesRaw,
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "StoreID",
        "Qty",
        "UnitPriceVND",
        "DiscountVND"
    },
    HasRequiredColumns =
        Table.HasColumns(Source, RequiredColumns),
    Result =
        if HasRequiredColumns then
            Source
        else
            error "SalesRaw is missing one or more required columns."
in
    Result
~~~

Trong dự án thực tế, có thể phát thông báo chi tiết liệt kê cột thiếu để người quản trị sửa nguồn nhanh hơn. Không tiếp tục tính KPI khi trường bắt buộc bị mất.

### 11.2. Refresh không thành công

Khi refresh thất bại:

1. Ghi lại tên query, thời điểm, thông báo lỗi và nguồn.
2. Xác định lỗi xảy ra ở Source, Staging, Intermediate hay Output.
3. Kiểm tra đường dẫn, credentials, privacy level, gateway (nếu dùng nguồn cần gateway) và quyền truy cập.
4. Kiểm tra schema, kiểu dữ liệu và giá trị mới trong nguồn.
5. Sửa đúng lớp gây lỗi rồi refresh lại các đầu ra phụ thuộc.
6. Đối soát số dòng và tổng KPI trước khi công bố.

Không xóa bước lỗi hoặc thay mọi lỗi bằng null chỉ để refresh thành công. Cần hiểu ảnh hưởng của lỗi đến số liệu và ghi lại ngoại lệ.

## 12. Quy trình triển khai trong Excel và Power BI

### 12.1. Excel

1. Tạo bảng nguồn có header ổn định, ví dụ `SalesRaw`.
2. Chọn Data → Get Data hoặc From Table/Range để tạo `src_SalesRaw`.
3. Chọn **Only Create Connection** cho source query.
4. Tạo Reference để xây dựng `stg_Sales`; tiếp tục Reference cho `int_SalesLine`.
5. Tạo các Output riêng theo mục đích báo cáo.
6. Dùng Close & Load To... để chọn worksheet Table, connection only hoặc Data Model cho từng Output.
7. Mở Query Dependencies để kiểm tra sơ đồ.
8. Refresh All và đối soát kết quả.

### 12.2. Power BI Desktop

1. Dùng Get Data để kết nối nguồn và đặt tên query theo prefix.
2. Giữ source/staging/intermediate làm query phụ trợ; tắt Enable Load cho các lớp không cần trong semantic model.
3. Tạo các Output có schema rõ ràng, bật Enable Load.
4. Dùng Query Dependencies để rà soát luồng.
5. Chọn Close & Apply.
6. Kiểm tra model, quan hệ, kiểu dữ liệu và tổng kiểm soát.
7. Publish và cấu hình credentials/gateway/refresh schedule theo môi trường triển khai nếu có.

Tên menu và vị trí thuộc tính có thể khác giữa các phiên bản. Cần kiểm tra đúng phiên bản ứng dụng đang dùng.

## 13. Checklist nghiệm thu kiến trúc truy vấn

### Cấu trúc

- [ ] Có phân lớp Source, Staging, Intermediate và Output.
- [ ] Tên truy vấn có prefix nhất quán.
- [ ] Query Groups phản ánh vai trò, không giả định nhóm quyết định thứ tự thực thi.
- [ ] Mỗi truy vấn có mô tả khi cần.
- [ ] Query Dependencies không có nhánh lỗi hoặc tham chiếu không còn tồn tại.

### Tái sử dụng

- [ ] Dùng Reference cho các nhánh cần chung logic chuẩn hóa.
- [ ] Chỉ dùng Duplicate khi có lý do duy trì logic độc lập.
- [ ] Không giả định Reference vật chất hóa hoặc cache kết quả đúng một lần.
- [ ] KPI dùng chung được định nghĩa tại một lớp có quản trị.

### Load và refresh

- [ ] Source/Staging/Intermediate không nạp ra worksheet/model nếu không có nhu cầu.
- [ ] Output được nạp đúng nơi: worksheet, Data Model hoặc semantic model.
- [ ] Đã xác định query nào cần refresh và ai chịu trách nhiệm.
- [ ] Refresh hoàn tất trước khi phát hành báo cáo.
- [ ] Có kiểm tra credentials, privacy level, gateway và quyền khi phù hợp.

### Chất lượng và hiệu năng

- [ ] Mức hạt của từng lớp được xác định.
- [ ] Schema và kiểu dữ liệu được kiểm tra.
- [ ] Có bảng ngoại lệ hoặc quy trình ghi nhận lỗi.
- [ ] Query folding được kiểm tra với nguồn lớn nếu connector hỗ trợ.
- [ ] Không thêm Table.Buffer nếu chưa có đo đạc.
- [ ] Tổng dòng, số đơn và tổng tiền được đối soát giữa Intermediate và Output.

## 14. Bài thực hành: tổ chức truy vấn báo cáo bán hàng

Một workbook có Excel Table `SalesRaw` gồm 5 dòng dữ liệu:

| OrderID | OrderDate | StoreID | Qty | UnitPriceVND | DiscountVND |
|---|---|---|---:|---:|---:|
| O001 | 02/11/2026 | North | 2 | 120.000 | 10.000 |
| O001 | 02/11/2026 | North | 1 | 50.000 | 0 |
| O002 | 03/11/2026 | South | 1 | 350.000 | 0 |
| O003 | 04/11/2026 | North | 3 | 80.000 | 20.000 |
| O004 | 05/11/2026 | South | 1 | 600.000 | 50.000 |

Mỗi dòng là một dòng hàng; O001 có hai dòng. Quy tắc doanh thu thuần là Qty × UnitPriceVND − DiscountVND. Không có dòng lỗi trong dữ liệu thực hành.

**Yêu cầu:**

1. Đề xuất tên và trách nhiệm cho bốn lớp Source, Staging, Intermediate và Output.
2. Viết truy vấn Source đọc bảng SalesRaw và chỉ tạo kết nối.
3. Dùng Reference để tạo Staging; chọn cột và chuyển kiểu phù hợp.
4. Tạo Intermediate tính NetRevenueVND và RowStatus.
5. Tạo hai Output: tổng hợp theo tháng/cửa hàng và bảng ngoại lệ.
6. Xác định query nào bật Enable Load hoặc được nạp ra worksheet/Data Model.
7. Giải thích Reference khác Duplicate và vì sao Reference không bảo đảm chỉ tính một lần.
8. Vẽ hoặc mô tả Query Dependencies.
9. Đối soát số dòng, số đơn, doanh thu từng cửa hàng và tổng doanh thu.

### Gợi ý tự đối chiếu

- `src_SalesRaw`: đọc bảng nguồn; connection only/disable load.
- `stg_Sales`: Reference nguồn; giữ cột cần thiết, chuẩn hóa kiểu; connection only/disable load.
- `int_SalesLine`: Reference staging; tính doanh thu thuần và trạng thái; connection only/disable load.
- `out_SalesMonthly`: Reference intermediate; nhóm theo tháng/cửa hàng; load vào worksheet hoặc Data Model trong Excel, Enable Load trong Power BI.
- `out_SalesExceptions`: Reference intermediate; lọc RowStatus khác VALID; nạp ra worksheet riêng hoặc model nếu cần theo dõi.
- North: 230.000 + 50.000 + 220.000 = **500.000 VND**, 2 đơn, 3 dòng hàng.
- South: 350.000 + 550.000 = **900.000 VND**, 2 đơn, 2 dòng hàng.
- Tổng: **1.400.000 VND**, 4 đơn, 5 dòng hàng.
- Query Dependencies: `src_SalesRaw → stg_Sales → int_SalesLine`; từ `int_SalesLine` rẽ sang `out_SalesMonthly` và `out_SalesExceptions`.
- Reference dùng chung định nghĩa truy vấn; Duplicate sao chép các bước thành định nghĩa độc lập. Hiệu năng và số lần thực thi phải đo theo connector và cách refresh thực tế.

## Ghi nhớ

**Một kiến trúc Power Query dễ bảo trì tách rõ nguồn, chuẩn hóa, logic nghiệp vụ và đầu ra.** Dùng Reference để tái sử dụng định nghĩa chung; dùng Duplicate khi cần một nhánh độc lập; dùng Query Dependencies để hiểu luồng; chỉ nạp các Output thật sự cần cho worksheet hoặc Data Model. Connection Only vẫn có thể được refresh như một phần của dependency. Cuối cùng, kiểm soát schema, query folding, trạng thái refresh và số liệu đối soát để các báo cáo BUSINESS_INTELLIGENCE dùng chung một định nghĩa dữ liệu đáng tin cậy.
