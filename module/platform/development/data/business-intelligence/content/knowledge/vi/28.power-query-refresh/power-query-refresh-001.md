# Chọn Reference hoặc Duplicate theo mức độ dùng chung của các bước biến đổi

Trong **Business Intelligence (BI)**, một bộ dữ liệu thường cần phục vụ nhiều đầu ra: bảng fact cho mô hình, danh sách ngoại lệ cho vận hành, bảng tổng hợp cho dashboard và file xuất theo mẫu của phòng kế toán. Các đầu ra này có thể dùng chung phần làm sạch dữ liệu nhưng áp dụng bộ lọc, phép tính hoặc cấu trúc cột khác nhau.

Trong Power Query, hai cách phổ biến để tạo query mới từ một query đã có là **Reference** và **Duplicate**. Cả hai đều giúp tái sử dụng một quy trình biến đổi, nhưng cách chúng liên kết với query ban đầu khác nhau:

- **Reference** tạo query mới dựa trên kết quả của query hiện có. Các bước mới tiếp tục từ đầu ra của query được tham chiếu.
- **Duplicate** sao chép các bước M hiện tại thành một query độc lập. Các chỉnh sửa sau này ở query gốc không tự động chuyển sang query bản sao.

Chọn đúng cách giúp nhóm BI duy trì một bộ quy tắc làm sạch thống nhất, đồng thời cho phép các đầu ra có quy trình riêng khi thực sự cần. Bài học thuộc chương **Làm mới truy vấn Power Query** của module `BUSINESS_INTELLIGENCE`, tập trung vào việc chọn Reference hoặc Duplicate theo mức độ dùng chung của các bước biến đổi.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau về quan hệ phụ thuộc giữa Reference và Duplicate.
- Chọn Reference khi nhiều đầu ra cần dùng chung quy tắc biến đổi.
- Chọn Duplicate khi cần một nhánh độc lập có thể thay đổi riêng.
- Tạo query staging, query fact, query ngoại lệ và query tổng hợp từ một nguồn.
- Đọc mã M được tạo bởi Reference và hiểu cách Duplicate sao chép các bước.
- Đánh giá tác động đến bảo trì, refresh, query folding và dung lượng workbook.
- Tránh nhầm Duplicate với bản chụp dữ liệu cố định (snapshot).

## 1. Reference và Duplicate hoạt động như thế nào?

### 1.1. Reference: query mới phụ thuộc vào kết quả query gốc

Khi tạo **Reference**, Power Query tạo một query mới có bước đầu tiên lấy kết quả từ query được chọn. Trong M, cấu trúc thường có dạng:

```powerquery
let
    Source = #"stg_Sales",
    #"Filtered Rows" =
        Table.SelectRows(
            Source,
            each [Status] = "PAID"
        )
in
    #"Filtered Rows"
```

Ở đây, `Source` không đọc trực tiếp file hoặc bảng gốc bằng một connector mới; nó tham chiếu kết quả query `stg_Sales`. Các bước sau lọc dữ liệu `PAID` từ kết quả đó.

Nếu quy tắc làm sạch trong `stg_Sales` thay đổi, query Reference sẽ nhận đầu ra mới của `stg_Sales` khi được đánh giá hoặc làm mới. Đây là lợi ích chính của Reference: các quy tắc dùng chung có một nơi quản lý.

### 1.2. Duplicate: sao chép định nghĩa query tại thời điểm tạo

Khi chọn **Duplicate**, Power Query sao chép các bước M hiện có của query thành một query mới. Query mới có thể tiếp tục được chỉnh sửa độc lập.

Ví dụ, nếu query gốc có các bước:

1. Đọc Excel Table `SalesRaw`.
2. Đổi kiểu dữ liệu.
3. Chuẩn hóa cột `Region` và `Status`.

Duplicate tạo một query mới chứa bản sao các bước đó. Sau này, nếu bạn thêm bước chuẩn hóa vào query gốc, query Duplicate không tự nhận bước mới.

**Điểm quan trọng:** Duplicate sao chép các bước truy vấn, không đóng băng dữ liệu tại thời điểm sao chép. Nếu cả hai query vẫn đọc cùng Excel Table hoặc cùng nguồn bên ngoài, khi refresh chúng vẫn có thể đọc dữ liệu nguồn mới. Duplicate không phải snapshot và không tạo một bản sao dữ liệu bất biến.

## 2. So sánh nhanh

| Tiêu chí | Reference | Duplicate |
|---|---|---|
| Cách tạo | Query mới lấy đầu ra query hiện có làm nguồn. | Sao chép các bước M hiện tại sang query mới. |
| Quan hệ phụ thuộc | Có phụ thuộc vào query được tham chiếu. | Không phụ thuộc vào các bước của query gốc sau khi sao chép. |
| Khi sửa query gốc | Thay đổi đầu ra của query gốc có thể ảnh hưởng query Reference. | Không tự cập nhật các bước đã sao chép. |
| Khi nguồn dữ liệu thay đổi | Query được đánh giá lại theo chuỗi phụ thuộc và cấu hình refresh. | Query Duplicate cũng đọc nguồn mới nếu các bước của nó vẫn kết nối tới nguồn đó. |
| Dùng chung quy tắc làm sạch | Phù hợp; sửa quy tắc ở một nơi. | Dễ tạo nhiều bản quy tắc cần bảo trì riêng. |
| Tạo nhánh độc lập | Có thể thêm bước riêng sau bước Reference. | Phù hợp khi muốn sao chép quy trình hiện tại rồi phát triển độc lập. |
| Snapshot dữ liệu | Không. | Cũng không. |

Không có lựa chọn nào luôn tốt hơn. Quyết định phụ thuộc việc các nhánh có cần tiếp tục dùng chung quy tắc biến đổi trong tương lai hay không.

## 3. Tình huống BI: một nguồn bán hàng, nhiều đầu ra

Toàn bộ tên bảng, dữ liệu và số liệu dưới đây là **giả định để học**. Đơn vị `NetSales` là **triệu VND**.

Nhóm BI nhận dữ liệu giao dịch từ Excel Table `SalesRaw`:

| OrderID | OrderDate | Region | Status | NetSales |
|---|---|---|---|---:|
| ORD-101 | 2026-09-01 | North | PAID | 120 |
| ORD-102 | 2026-09-02 | South | PAID | 180 |
| ORD-103 | 2026-09-03 | North | PAID | 90 |
| ORD-104 | 2026-09-04 | South | CANCELLED | 40 |
| ORD-105 | 2026-09-05 | North | REFUNDED | 30 |
| ORD-106 | 2026-09-06 | South | PAID | 110 |

Các đầu ra cần có:

- `fact_Sales`: chỉ gồm đơn `PAID` để tính KPI doanh số đã thanh toán.
- `audit_Exceptions`: các đơn có trạng thái khác `PAID` để vận hành kiểm tra.
- `summary_Region`: tổng doanh số `PAID` theo khu vực.
- `export_Legacy`: file xuất theo tên cột của hệ thống kế toán cũ, có thể có quy tắc riêng.

Các kết quả kiểm soát:

- Số giao dịch nguồn: **6**.
- Số đơn `PAID`: **4**.
- `fact_Sales` có tổng doanh số: **500 triệu VND**.
- `audit_Exceptions` có 2 dòng, tổng **70 triệu VND**.
- North `PAID`: **210 triệu VND**.
- South `PAID`: **290 triệu VND**.
- Tổng tất cả trạng thái: **570 triệu VND**.

Tổng 570 triệu VND bao gồm 70 triệu của `CANCELLED` và `REFUNDED`; KPI `PAID` là 500 triệu VND. Giữ các trạng thái trong query staging giúp tạo đầu ra fact và bảng ngoại lệ từ cùng một nguồn.

## 4. Xây query nền dùng chung

Tạo Excel Table tên `SalesRaw` từ dữ liệu mẫu. Trong Excel, chọn **Data → From Table/Range** để mở Power Query Editor. Đổi tên query thành `stg_Sales`.

Query staging nên làm những bước chung mà mọi đầu ra đều cần:

- Đọc nguồn.
- Đặt kiểu dữ liệu đúng.
- Chuẩn hóa khoảng trắng và chữ hoa/chữ thường của trường phân loại.
- Giữ lại trạng thái và các trường cần thiết cho các nhánh phía sau.

Ví dụ mã M cho `stg_Sales`:

```powerquery
let
    Source =
        Excel.CurrentWorkbook(){[Name = "SalesRaw"]}[Content],

    #"Changed Type" =
        Table.TransformColumnTypes(
            Source,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"Region", type text},
                {"Status", type text},
                {"NetSales", type number}
            },
            "en-US"
        ),

    #"Normalized Text" =
        Table.TransformColumns(
            #"Changed Type",
            {
                {
                    "Region",
                    each if _ = null then null else Text.Trim(_),
                    type nullable text
                },
                {
                    "Status",
                    each
                        if _ = null then null
                        else Text.Upper(Text.Trim(_)),
                    type nullable text
                }
            }
        )
in
    #"Normalized Text"
```

Trong ví dụ này, `stg_Sales` không lọc trạng thái `PAID`, vì các query đầu ra cần dùng trạng thái để chia dữ liệu. Cũng không tổng hợp dữ liệu ở staging: mỗi dòng vẫn đại diện cho một giao dịch.

### 4.1. Nên nạp staging ở đâu?

Nếu `stg_Sales` chỉ làm nguồn cho các query khác, chọn **Only Create Connection** (chỉ tạo kết nối), không cần nạp kết quả thành bảng worksheet. Điều này giúp tránh thêm một bảng hiển thị không cần thiết.

Trong Power Query Editor, chọn **Home → Close & Load ▼ → Close & Load To...**, sau đó chọn **Only Create Connection**. Query vẫn xuất hiện trong **Queries & Connections** và có thể được Reference.

Nếu cần kiểm tra dữ liệu staging trực tiếp, có thể nạp thành Table trong giai đoạn phát triển rồi thay đổi đích nạp khi quy trình ổn định. Việc không nạp ra sheet không phải biện pháp bảo mật dữ liệu.

## 5. Dùng Reference cho các đầu ra chia sẻ quy tắc

Trong Power Query Editor, nhấp phải `stg_Sales` ở danh sách Queries rồi chọn **Reference**. Đổi tên query mới thành `fact_Sales`.

### 5.1. Tạo fact_Sales

`fact_Sales` chỉ cần các đơn đã thanh toán:

```powerquery
let
    Source = stg_Sales,
    #"Filtered Paid Orders" =
        Table.SelectRows(
            Source,
            each [Status] = "PAID"
        )
in
    #"Filtered Paid Orders"
```

Query này dùng lại tất cả bước làm sạch của `stg_Sales`. Nếu sau này nhóm BI sửa quy tắc chuẩn hóa `Region` hoặc cách chuyển kiểu ngày trong staging, `fact_Sales` sẽ nhận đầu ra đã cập nhật khi refresh.

### 5.2. Tạo audit_Exceptions

Nhấp phải `stg_Sales` → **Reference**, đổi tên thành `audit_Exceptions`:

```powerquery
let
    Source = stg_Sales,
    #"Filtered Exceptions" =
        Table.SelectRows(
            Source,
            each [Status] <> null and [Status] <> "PAID"
        )
in
    #"Filtered Exceptions"
```

Query này dùng chung quy tắc làm sạch và lấy các đơn có trạng thái khác `PAID`. Nếu muốn đưa cả đơn thiếu trạng thái vào bảng kiểm tra, có thể tạo điều kiện riêng:

```powerquery
each [Status] = null or [Status] <> "PAID"
```

Quy tắc nào được chọn phụ thuộc định nghĩa ngoại lệ của nhóm BI. Không để các giá trị null biến mất âm thầm khỏi báo cáo chất lượng dữ liệu.

### 5.3. Tạo summary_Region từ fact_Sales

Nhấp phải `fact_Sales` → **Reference**, đổi tên thành `summary_Region`. Nhóm doanh số theo khu vực:

```powerquery
let
    Source = fact_Sales,
    #"Grouped by Region" =
        Table.Group(
            Source,
            {"Region"},
            {
                {
                    "PaidSales",
                    each List.Sum([NetSales]),
                    type number
                },
                {
                    "OrderCount",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        )
in
    #"Grouped by Region"
```

Kết quả:

| Region | OrderCount | PaidSales (triệu VND) |
|---|---:|---:|
| North | 2 | **210** |
| South | 2 | **290** |
| **Tổng** | **4** | **500** |

`summary_Region` tham chiếu `fact_Sales`, nên nó cũng kế thừa bộ lọc `PAID` và mọi bước làm sạch ở `stg_Sales`. Nhóm BI không cần viết lại các điều kiện này.

## 6. Khi nào nên dùng Duplicate?

Giả sử bộ phận kế toán yêu cầu file xuất có:

- Tên cột `DocumentNo` thay cho `OrderID`.
- Tên cột `PostingDate` thay cho `OrderDate`.
- Tên cột `CostArea` thay cho `Region`.
- Tên cột `AmountLocal` thay cho `NetSales`.

Định dạng này phục vụ một quy trình tích hợp riêng. Nhóm BI muốn tạo một nhánh có thể thay đổi độc lập với staging chuẩn.

Nhấp phải `stg_Sales` → **Duplicate**, đổi tên query thành `export_Legacy`. Query mới có bản sao các bước M hiện tại của `stg_Sales`; thêm các bước riêng để chọn và đổi tên cột:

```powerquery
let
    Source =
        Excel.CurrentWorkbook(){[Name = "SalesRaw"]}[Content],

    #"Changed Type" =
        Table.TransformColumnTypes(
            Source,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"Region", type text},
                {"Status", type text},
                {"NetSales", type number}
            },
            "en-US"
        ),

    #"Normalized Text" =
        Table.TransformColumns(
            #"Changed Type",
            {
                {
                    "Region",
                    each if _ = null then null else Text.Trim(_),
                    type nullable text
                },
                {
                    "Status",
                    each
                        if _ = null then null
                        else Text.Upper(Text.Trim(_)),
                    type nullable text
                }
            }
        ),

    #"Selected Legacy Columns" =
        Table.SelectColumns(
            #"Normalized Text",
            {"OrderID", "OrderDate", "Region", "NetSales"}
        ),

    #"Renamed Legacy Columns" =
        Table.RenameColumns(
            #"Selected Legacy Columns",
            {
                {"OrderID", "DocumentNo"},
                {"OrderDate", "PostingDate"},
                {"Region", "CostArea"},
                {"NetSales", "AmountLocal"}
            }
        )
in
    #"Renamed Legacy Columns"
```

Đây là ví dụ mô tả query sau khi Duplicate và thêm hai bước xuất riêng. Khi tạo bằng giao diện, Power Query sẽ sao chép các bước hiện tại của `stg_Sales`; tên bước có thể khác theo query thực tế. Mục đích là cho thấy `export_Legacy` giữ một bản định nghĩa độc lập rồi thêm quy tắc riêng.

### 6.1. Điều gì xảy ra khi staging thay đổi?

Giả sử sau này `stg_Sales` được bổ sung quy tắc chuẩn hóa `Region` bằng cách chuyển tất cả giá trị thành chữ hoa:

- `fact_Sales`, `audit_Exceptions` và `summary_Region` được Reference từ staging sẽ nhận đầu ra đã chuẩn hóa theo quy tắc mới.
- `export_Legacy` là Duplicate nên không tự nhận bước mới. Nếu nhánh xuất cũ cũng cần quy tắc này, người bảo trì phải cập nhật riêng `export_Legacy`.

Tuy vậy, khi `SalesRaw` có thêm giao dịch, cả `stg_Sales` và `export_Legacy` đều có thể đọc giao dịch mới ở lần refresh tiếp theo, vì cả hai vẫn chứa các bước đọc cùng nguồn. Duplicate tách **logic biến đổi**, không tách dữ liệu nguồn thành một snapshot.

## 7. Sơ đồ quan hệ và luồng biến đổi

Với các query dùng chung quy tắc:

```mermaid
flowchart TD
    A[Excel Table: SalesRaw] --> B[stg_Sales]
    B -->|Reference| C[fact_Sales: PAID]
    B -->|Reference| D[audit_Exceptions: non-PAID]
    C -->|Reference| E[summary_Region]
    B -.->|Duplicate: copy steps| F[export_Legacy]
```

- Mũi tên **Reference** biểu diễn quan hệ phụ thuộc: query đầu ra dùng kết quả query phía trước.
- Mũi tên nét đứt **Duplicate** biểu diễn việc sao chép định nghĩa tại thời điểm tạo; query mới có thể đọc lại cùng nguồn nhưng không kế thừa thay đổi bước từ query gốc.

Không tạo vòng phụ thuộc. Ví dụ `stg_Sales` không được Reference ngược lại `fact_Sales` nếu `fact_Sales` đã Reference `stg_Sales`. Chuỗi phụ thuộc cần có hướng rõ ràng từ nguồn đến staging, rồi đến các query đầu ra.

## 8. Chọn Reference hay Duplicate theo mức độ dùng chung

### 8.1. Dùng Reference khi quy tắc cần thống nhất

Chọn Reference nếu:

- Nhiều đầu ra phải dùng chung bước đổi kiểu, làm sạch, chuẩn hóa khóa hoặc loại dòng lỗi.
- Khi quy tắc nguồn thay đổi, mọi nhánh cần nhận thay đổi đó.
- Bạn muốn quản lý một bộ quy tắc chung tại query staging/clean.
- Query mới chỉ thêm filter, group, select columns hoặc phép tính riêng sau phần dùng chung.

Ví dụ: `fact_Sales`, `audit_Exceptions` và `summary_Region` đều cần dùng chung cách chuẩn hóa trạng thái và khu vực. Tạo Reference từ `stg_Sales` để các nhánh không bị lệch logic.

### 8.2. Dùng Duplicate khi cần nhánh độc lập

Chọn Duplicate nếu:

- Nhánh mới cần sao chép trạng thái biến đổi hiện tại rồi phát triển quy tắc riêng.
- Một đầu ra phải giữ cách xử lý cũ trong khi query nền tiếp tục thay đổi.
- Bạn cần thử nghiệm một phương án biến đổi mà không ảnh hưởng query gốc.
- Nhánh xuất có hợp đồng cột/định dạng riêng và không nên tự động nhận mọi thay đổi của query nền.

Ví dụ: `export_Legacy` có cấu trúc cột cố định theo hệ thống kế toán cũ. Nhóm BI có thể Duplicate staging để kiểm soát riêng các bước chuyển đổi cho file xuất này.

### 8.3. Dùng Reference trước, tách nhánh ở điểm khác biệt

Nếu phần lớn quy tắc vẫn dùng chung nhưng mỗi đầu ra có một vài bước riêng, thường nên:

1. Xây query nền `stg_Sales` chứa các bước chuẩn hóa dùng chung.
2. Tạo Reference cho từng đầu ra.
3. Thêm filter, chọn cột, nhóm hoặc phép tính riêng sau bước Reference.

Không cần Duplicate toàn bộ query chỉ vì một đầu ra có thêm một bước lọc. Chỉ dùng Duplicate khi bạn thực sự muốn nhánh đó sở hữu bản sao các bước và phát triển độc lập.

## 9. Tác động đến bảo trì và refresh

| Tình huống | Reference | Duplicate |
|---|---|---|
| Sửa quy tắc chuẩn hóa dùng chung | Một lần ở query nền; các nhánh tham chiếu nhận đầu ra mới. | Cần sửa từng query bản sao nếu muốn quy tắc giống nhau. |
| Thay đổi riêng một đầu ra | Thêm bước sau Reference, không ảnh hưởng query nền. | Chỉnh trực tiếp query độc lập. |
| Đổi cấu trúc query nền | Có thể ảnh hưởng các query phụ thuộc, đặc biệt nếu xóa/đổi tên cột. | Không tự nhận thay đổi bước; nhánh vẫn có logic riêng. |
| Kiểm tra lỗi | Có thể lần theo chuỗi phụ thuộc về query nền. | Cần kiểm tra logic của từng bản sao. |
| Refresh | Query phụ thuộc được đánh giá theo cấu hình và chuỗi nguồn. | Query bản sao cũng refresh nguồn của chính nó theo cấu hình. |

**Reference không bảo đảm nguồn chỉ được đọc đúng một lần.** Power Query có thể đánh giá lại các query phụ thuộc theo cách thực thi, connector, query folding và cấu hình refresh. Duplicate cũng có thể tạo thêm một đường truy cập nguồn. Không chọn Reference chỉ dựa trên giả định rằng nó luôn nhanh hơn; hãy đo hiệu năng với nguồn và workbook thực tế.

### 9.1. Query folding

Với nguồn hỗ trợ query folding như một số hệ quản trị cơ sở dữ liệu, Power Query có thể đẩy các bước lọc/chọn cột xuống nguồn để xử lý. Reference có thể tiếp tục chuỗi biến đổi có khả năng folding, nhưng kết quả phụ thuộc connector và các bước cụ thể.

Duplicate sao chép bước M, nhưng không tự bảo đảm folding tốt hơn hoặc kém hơn. Sau khi tạo nhánh, kiểm tra chỉ báo **View Native Query** nếu connector hỗ trợ, hoặc dùng công cụ chẩn đoán truy vấn để đánh giá. Không giả định mọi bước M đều có thể được đẩy xuống nguồn.

### 9.2. Refresh theo chuỗi phụ thuộc

Khi chọn **Data → Refresh All**, Excel làm mới các kết nối/truy vấn được cấu hình refresh. Query đầu ra có thể phụ thuộc vào query staging và nguồn dữ liệu phía trước. Cần kiểm tra:

- Query có bật refresh và có được cấu hình tải đúng đích không.
- Credential, quyền truy cập và privacy level của nguồn.
- Các query phụ thuộc có còn tham chiếu đúng tên/cột không.
- Số dòng và tổng sau refresh có khớp kiểm soát không.

Only Create Connection vẫn có thể được refresh và dùng làm nguồn cho Reference. Không nạp ra worksheet không có nghĩa query không chạy.

## 10. Những hiểu lầm cần tránh

| Hiểu lầm | Thực tế |
|---|---|
| Reference tạo một bản sao độc lập của dữ liệu. | Reference lấy kết quả từ query được tham chiếu và tạo quan hệ phụ thuộc. |
| Duplicate tạo snapshot cố định. | Duplicate sao chép bước M; query vẫn có thể đọc dữ liệu nguồn mới khi refresh. |
| Sửa query gốc sẽ tự cập nhật tất cả Duplicate. | Duplicate không tự kế thừa thay đổi bước từ query gốc. |
| Reference luôn nhanh hơn Duplicate. | Hiệu năng phụ thuộc connector, query folding, số lần đánh giá và cấu hình refresh. |
| Chỉ nên có một query trong workbook. | Một quy trình BI thường có query staging, fact, dimension, summary và audit với vai trò rõ. |
| Tạo Reference nghĩa là không thể chỉnh sửa nhánh. | Bạn có thể thêm các bước riêng sau bước nguồn Reference. |
| Duplicate luôn tạo thêm một bản dữ liệu độc lập trong workbook. | Nó tạo định nghĩa query mới; dữ liệu được nạp hay không phụ thuộc đích nạp. |
| Reference có thể tạo vòng lặp tùy ý. | Chuỗi phụ thuộc phải không có vòng tham chiếu. |

## 11. Quy ước tổ chức query trong workbook BI

Một cách tổ chức dễ bảo trì:

| Nhóm | Tiền tố gợi ý | Vai trò | Đích nạp thường dùng |
|---|---|---|---|
| Staging | `stg_` | Đọc nguồn, đổi kiểu, chuẩn hóa dùng chung. | Only Create Connection |
| Fact | `fact_` | Dữ liệu chi tiết phục vụ mô hình. | Data Model hoặc Table tùy nhu cầu |
| Dimension | `dim_` | Danh mục, lịch và thuộc tính mô tả. | Data Model hoặc Table |
| Audit | `audit_` | Ngoại lệ, khóa chưa ánh xạ, dữ liệu lỗi. | Table hoặc Only Create Connection tùy người dùng |
| Summary | `summary_` | Tổng hợp phục vụ báo cáo cụ thể. | Table, Data Model hoặc connection-only |
| Export | `export_` | Định dạng theo hợp đồng hệ thống đích. | Table hoặc file xuất theo quy trình |

Tên query nên thể hiện vai trò, không chỉ tên nguồn. Ghi chú mô tả query nếu nhóm cần biết chủ sở hữu, nguồn, hạt dữ liệu và quy tắc nghiệp vụ.

Không phải mọi workbook cần đủ tất cả nhóm. Hãy tạo query theo đầu ra thực tế, tránh tạo nhiều tầng trung gian không có người sử dụng.

## 12. Đối soát ví dụ sau khi tạo các query

Với dữ liệu ở mục 3, kiểm tra kết quả:

| Query | Số dòng | Tổng NetSales (triệu VND) |
|---|---:|---:|
| `stg_Sales` | 6 | **570** |
| `fact_Sales` | 4 | **500** |
| `audit_Exceptions` | 2 | **70** |
| `summary_Region` | 2 | **500** |
| `export_Legacy` | 6 | **570** |

Kiểm tra thêm:

- `fact_Sales` chỉ có trạng thái `PAID`.
- `audit_Exceptions` có `CANCELLED` và `REFUNDED`.
- `summary_Region` có North = **210**, South = **290**.
- `fact_Sales` và `audit_Exceptions` cộng lại bằng `stg_Sales`: 500 + 70 = 570.
- `export_Legacy` có cùng số giao dịch nguồn nếu nhánh xuất không lọc trạng thái.

Nếu `stg_Sales` được sửa quy tắc chuẩn hóa, các query Reference phải tiếp tục cho kết quả phù hợp. `export_Legacy` cần được kiểm tra riêng vì nó là Duplicate và có thể không nhận quy tắc mới.

## 13. Bài tập thực hành

Dùng bảng `SalesRaw` sáu dòng ở mục 3, đơn vị NetSales là triệu VND. Nhóm BI cần tạo `stg_Sales`, `fact_Sales`, `audit_Exceptions`, `summary_Region` và `export_Legacy`.

Tự trả lời trước khi xem đáp án:

1. Giải thích quan hệ giữa `stg_Sales` và `fact_Sales` nếu `fact_Sales` được tạo bằng Reference.
2. Nếu thêm một bước chuẩn hóa `Region` vào `stg_Sales`, query nào trong các query đầu ra sẽ nhận thay đổi tự động?
3. Nếu `export_Legacy` được tạo bằng Duplicate từ `stg_Sales`, nó có tự nhận bước chuẩn hóa mới không?
4. Nếu bảng `SalesRaw` được bổ sung giao dịch mới, Duplicate có thể đọc giao dịch đó khi refresh không? Vì sao?
5. Khi nào nên tạo Reference thay vì Duplicate cho `audit_Exceptions`?
6. Khi nào Duplicate có thể phù hợp cho `export_Legacy`?
7. Viết M cho một query Reference lọc đơn `PAID`.
8. Tính số dòng và tổng doanh số của `fact_Sales`, `audit_Exceptions` và `stg_Sales`.
9. Vì sao không thể kết luận Reference luôn nhanh hơn Duplicate?
10. Nếu cần giữ dữ liệu tháng trước bất biến để kiểm toán, Duplicate có đáp ứng yêu cầu snapshot không? Nêu cách phù hợp.

### Đáp án tự đối chiếu

1. `fact_Sales` lấy đầu ra của `stg_Sales` làm nguồn rồi thêm bước lọc `PAID`; đây là quan hệ phụ thuộc.
2. Các query Reference từ `stg_Sales` như `fact_Sales` và `audit_Exceptions` nhận đầu ra staging mới. `summary_Region` Reference từ `fact_Sales` cũng nhận thay đổi qua chuỗi phụ thuộc.
3. Không. Duplicate sao chép các bước tại thời điểm tạo; bước mới trong staging không tự xuất hiện ở bản sao.
4. Có thể. Nếu Duplicate vẫn có bước đọc cùng Excel Table `SalesRaw`, refresh sẽ đọc dữ liệu nguồn hiện tại. Nó không kế thừa các bước biến đổi mới của staging.
5. Khi `audit_Exceptions` phải dùng cùng quy tắc làm sạch và chuẩn hóa với dữ liệu fact để phân loại ngoại lệ nhất quán.
6. Khi file xuất có hợp đồng cột/định dạng riêng và cần phát triển độc lập với các thay đổi của query staging.
7. `let Source = stg_Sales, Paid = Table.SelectRows(Source, each [Status] = "PAID") in Paid`.
8. `stg_Sales`: **6 dòng, 570 triệu VND**; `fact_Sales`: **4 dòng, 500 triệu VND**; `audit_Exceptions`: **2 dòng, 70 triệu VND**.
9. Việc đánh giá phụ thuộc connector, folding, số lần đọc nguồn, chuỗi phụ thuộc và cấu hình refresh. Cần đo trên môi trường thật.
10. Không. Duplicate chỉ sao chép logic truy vấn, không đóng băng dữ liệu. Dùng bản xuất có phiên bản, kho snapshot hoặc lưu bản sao dữ liệu bất biến có thời điểm và kiểm soát truy cập.

## 14. Checklist trước khi chọn Reference hoặc Duplicate

| Câu hỏi | Chọn Reference khi... | Chọn Duplicate khi... |
|---|---|---|
| Quy tắc biến đổi có cần dùng chung? | Có, và mọi nhánh cần nhận thay đổi. | Không, nhánh cần giữ quy tắc độc lập. |
| Khi query nền thay đổi? | Nhánh phải cập nhật theo. | Nhánh không nên tự nhận thay đổi bước. |
| Đầu ra khác nhau ở đâu? | Khác filter, chọn cột hoặc tổng hợp sau phần chung. | Cần sao chép quy trình hiện tại rồi thay đổi sâu theo hợp đồng riêng. |
| Bảo trì? | Muốn một nơi quản lý logic dùng chung. | Có người sở hữu và quy trình bảo trì riêng cho nhánh. |
| Cần snapshot? | Không đáp ứng. | Cũng không đáp ứng; cần cơ chế lưu dữ liệu bất biến riêng. |
| Hiệu năng? | Đo số lần đánh giá và folding thực tế. | Cũng phải đo; không suy ra hiệu năng chỉ từ cách tạo query. |

Trước khi bàn giao:

- Đặt tên query theo vai trò và nguồn.
- Xác định rõ query nào là staging, fact, audit, summary hoặc export.
- Ghi lại quan hệ Reference và các nhánh Duplicate.
- Kiểm tra query Duplicate có cần cập nhật riêng khi quy tắc nền thay đổi không.
- Xác nhận refresh thành công, số dòng, trạng thái và tổng tiền.
- Đảm bảo không có vòng phụ thuộc.
- Nếu cần snapshot, thiết kế lưu trữ có phiên bản thay vì dùng Duplicate.

**Ghi nhớ:** Chọn **Reference** khi nhiều đầu ra cần chia sẻ và kế thừa cùng quy tắc biến đổi; chọn **Duplicate** khi cần sao chép định nghĩa hiện tại để tạo một nhánh độc lập. Reference duy trì quan hệ phụ thuộc với query gốc, còn Duplicate tách các bước M sau thời điểm sao chép. Cả hai vẫn có thể đọc dữ liệu nguồn mới khi refresh; Duplicate không phải snapshot. Hãy tổ chức query staging và các nhánh đầu ra rõ ràng, kiểm tra refresh và đối soát số liệu trước khi dùng trong báo cáo BI.
