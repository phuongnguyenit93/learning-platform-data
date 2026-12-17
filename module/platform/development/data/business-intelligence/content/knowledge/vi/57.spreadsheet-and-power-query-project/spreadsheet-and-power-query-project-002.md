# Lập bảng mẫu gồm đơn nhiều dòng, thiếu mã sản phẩm và tệp tháng bị gửi lại

> **Chương:** Dự án bảng tính và Power Query  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu dự án

Trong dự án này, người học xây dựng một quy trình bảng tính và Power Query để nhận nhiều tệp bán hàng theo tháng, chuẩn hóa dữ liệu dòng đơn hàng và tạo báo cáo doanh thu có thể làm mới lặp lại.

Sau bài học, người học có thể:

- Thiết kế workbook có cấu trúc rõ ràng cho dữ liệu nguồn, danh mục tham chiếu, ngoại lệ và báo cáo.
- Phân biệt grain của đơn hàng và dòng đơn hàng để không loại nhầm các dòng hợp lệ.
- Tiếp nhận tệp tháng từ thư mục bằng Power Query.
- Nhận diện tệp gửi lại giống hệt và tệp sửa đổi thay thế phiên bản trước.
- Dùng manifest để quản lý kỳ dữ liệu, phiên bản, fingerprint, trạng thái phê duyệt và quan hệ thay thế.
- Xử lý dòng thiếu mã sản phẩm bằng bảng mapping có kiểm soát.
- Đưa dòng không ánh xạ được hoặc ánh xạ mơ hồ vào bảng ngoại lệ.
- Chuẩn hóa kiểu dữ liệu, tính doanh thu dòng và tổng hợp theo đơn/tháng.
- Đối soát số dòng, số đơn, tổng tiền và các trường hợp bị loại.
- Tạo quy trình refresh có thể kiểm tra và bàn giao cho người vận hành.

## 2. Bối cảnh nghiệp vụ và đầu ra cần xây dựng

Một doanh nghiệp bán lẻ nhận tệp Excel doanh số từ hệ thống cửa hàng vào đầu mỗi tháng. Tệp chứa các dòng sản phẩm thuộc đơn hàng. Trong thực tế có ba vấn đề:

1. Một đơn hàng có thể chứa nhiều sản phẩm, vì vậy một OrderID xuất hiện ở nhiều dòng là hợp lệ.
2. Một số dòng thiếu ProductCode nhưng vẫn có ProductName và thông tin số lượng/giá trị.
3. Nhân viên nguồn có thể gửi lại tệp của cùng kỳ. Có lần gửi lại chỉ là bản sao; có lần gửi lại là phiên bản đã sửa và phải thay thế bản cũ.

Mục tiêu là tạo bảng doanh số tháng có thể refresh mà không nhân đôi doanh thu, không xóa nhầm dòng của đơn nhiều sản phẩm và không tự bịa mã sản phẩm.

### 2.1. Đầu ra của dự án

Workbook cuối cùng có các bảng:

- File Manifest: danh sách tệp, kỳ, phiên bản, fingerprint, trạng thái và quyết định nạp.
- Product Mapping: bảng ánh xạ mô tả sản phẩm sang mã chuẩn.
- Sales Lines: dữ liệu chi tiết ở grain một dòng sản phẩm trong một đơn hàng.
- Product Exceptions: dòng thiếu hoặc không ánh xạ được mã sản phẩm.
- Duplicate Exceptions: khóa dòng bị trùng hoặc xung đột.
- Order Summary: tổng tiền theo đơn hàng.
- Monthly Sales: tổng hợp theo tháng, sản phẩm và trạng thái.
- Reconciliation: kiểm tra số dòng, số đơn, tổng tiền và chênh lệch giữa phiên bản.

### 2.2. Phạm vi bài tập

Bài tập dùng một nguồn bán hàng, một kỳ tháng 05/2026, một đơn vị tiền VND và một tệp hoàn chỉnh cho mỗi phiên bản. Khi áp dụng cho nhiều cửa hàng, nguồn hoặc vùng dữ liệu, cần bổ sung SourceSystem, Store/Region và phạm vi thay thế vào khóa manifest.

## 3. Nguyên tắc thiết kế dữ liệu: đơn hàng khác dòng đơn hàng

Đây là nguyên tắc quan trọng nhất của bài.

- **Order grain:** một dòng cho một đơn hàng.
- **Order-line grain:** một dòng cho một sản phẩm/dòng hàng trong một đơn hàng.

Nếu đơn O-501 mua hai sản phẩm, bảng nguồn có hai dòng cùng OrderID nhưng khác LineID. Hai dòng đó không phải duplicate.

### 3.1. Ví dụ

| OrderID | LineID | ProductCode | ProductName | Qty |
|---|---:|---|---|---:|
| O-501 | 1 | P-001 | Giấy A4 | 2 |
| O-501 | 2 | P-002 | Bút bi hộp | 1 |

Số đơn là 1, số dòng đơn hàng là 2. Tổng tiền đơn là tổng LineNet của hai dòng.

### 3.2. Khóa nghiệp vụ

Với nguồn bài tập này, khóa dòng là:

~~~text
SourceSystem + OrderID + LineID
~~~

Nếu hệ thống nguồn có OrderLineID ổn định thì ưu tiên dùng khóa đó. Không dùng riêng OrderID để loại trùng vì sẽ xóa các dòng sản phẩm hợp lệ trong cùng đơn.

Nếu OrderID có thể được tái sử dụng giữa cửa hàng hoặc nguồn, phải thêm StoreID/SourceSystem vào khóa.

## 4. Dữ liệu nguồn của bài tập

Tất cả số tiền trong bài tính bằng VND. Discount là số tiền giảm trên từng dòng hàng, không phải tỷ lệ phần trăm.

### 4.1. Nội dung tệp phiên bản 1

Tệp Sales_2026-05_v1.xlsx chứa bảng SalesLines:

| OrderID | LineID | OrderDate | ProductCode | ProductName | Qty | UnitPrice | Discount | Status |
|---|---:|---|---|---|---:|---:|---:|---|
| O-501 | 1 | 2026-05-03 | P-001 | Giấy A4 | 2 | 120.000 | 0 | Completed |
| O-501 | 2 | 2026-05-03 | P-002 | Bút bi hộp | 1 | 80.000 | 5.000 | Completed |
| O-502 | 1 | 2026-05-05 | *(trống)* | Chuột không dây M20 | 1 | 250.000 | 0 | Completed |
| O-503 | 1 | 2026-05-08 | P-001 | Giấy A4 | 1 | 120.000 | 0 | Completed |

Tệp có 4 dòng và 3 đơn hàng. O-501 có hai dòng sản phẩm hợp lệ. O-502 thiếu ProductCode nhưng có mô tả sản phẩm.

### 4.2. Các lần nhận tệp

| FileName | ReceivedAt | Revision | Fingerprint | Source note |
|---|---|---:|---|---|
| Sales_2026-05_v1.xlsx | 2026-06-02 09:00 | 1 | HASH-A | Bản tháng đầu tiên |
| Sales_2026-05_v1_resend.xlsx | 2026-06-03 10:00 | 1 | HASH-A | Gửi lại do thao tác upload |
| Sales_2026-05_v2.xlsx | 2026-06-04 11:00 | 2 | HASH-B | Sửa số lượng dòng O-503, thay thế toàn bộ v1 |

Fingerprint là mã nhận diện nội dung tệp do quy trình tiếp nhận cung cấp hoặc tính bằng cơ chế được tổ chức phê duyệt. Trong bài tập, HASH-A và HASH-B là giá trị minh họa.

Tệp v1_resend có fingerprint giống hệt v1 nên là bản gửi lại trùng nội dung. Tệp v2 có fingerprint khác và có xác nhận thay thế toàn bộ v1.

### 4.3. Nội dung tệp phiên bản 2

Sales_2026-05_v2.xlsx là bản đầy đủ của tháng, có cùng bốn dòng như v1, ngoại trừ O-503 LineID 1 đã sửa Qty từ 1 thành 2.

| OrderID | LineID | ProductCode | ProductName | Qty | UnitPrice | Discount |
|---|---:|---|---|---:|---:|---:|
| O-501 | 1 | P-001 | Giấy A4 | 2 | 120.000 | 0 |
| O-501 | 2 | P-002 | Bút bi hộp | 1 | 80.000 | 5.000 |
| O-502 | 1 | *(trống)* | Chuột không dây M20 | 1 | 250.000 | 0 |
| O-503 | 1 | P-001 | Giấy A4 | 2 | 120.000 | 0 |

Trong tình huống này, v2 là full replacement: phải dùng toàn bộ v2 thay cho v1. Không cộng v1 và v2 với nhau.

## 5. Quản lý tệp bằng File Manifest

Không nên chỉ dùng tên tệp hoặc ngày sửa đổi để quyết định nạp. Cần một bảng manifest để ghi nhận quyết định nghiệp vụ về từng lần nhận.

### 5.1. Cấu trúc bảng tblFileManifest

| Trường | Ý nghĩa |
|---|---|
| FileName | Tên tệp trong thư mục tiếp nhận |
| FileId | Định danh lần nhận |
| SourceSystem | Hệ thống gửi |
| Period | Kỳ dữ liệu |
| Scope | Phạm vi dữ liệu, ví dụ toàn quốc hoặc một cửa hàng |
| Revision | Phiên bản do nguồn cung cấp |
| ContentFingerprint | Fingerprint của nội dung |
| ReceivedAt | Thời điểm nhận |
| LoadStatus | ACCEPTED, DUPLICATE, SUPERSEDED, REJECTED hoặc HOLD |
| Approved | Đã được người có thẩm quyền duyệt nạp hay chưa |
| SupersedesFileId | FileId bị phiên bản này thay thế |
| Reason | Lý do gửi lại, sửa đổi hoặc từ chối |
| ApprovedBy | Người xác nhận quyết định |
| ApprovedAt | Thời điểm phê duyệt |

### 5.2. Manifest minh họa cho bài tập

| FileName | Revision | Fingerprint | LoadStatus | Approved | Supersedes |
|---|---:|---|---|---|---|
| Sales_2026-05_v1.xlsx | 1 | HASH-A | SUPERSEDED | No | — |
| Sales_2026-05_v1_resend.xlsx | 1 | HASH-A | DUPLICATE | No | — |
| Sales_2026-05_v2.xlsx | 2 | HASH-B | ACCEPTED | Yes | v1 |

Chỉ dòng ACCEPTED và Approved = Yes được đưa vào query dữ liệu. Hai tệp còn lại vẫn được giữ trong thư mục lưu trữ và manifest để audit, nhưng không được cộng vào dữ liệu báo cáo.

### 5.3. Hai trường hợp gửi lại phải xử lý khác nhau

**Trường hợp A — gửi lại đúng nội dung**

- Fingerprint giống lần nhận trước.
- Không nạp lại.
- Đánh dấu DUPLICATE và lưu lần nhận.
- Không xóa lịch sử manifest.

**Trường hợp B — gửi lại bản sửa đổi**

- Fingerprint khác.
- Phải có revision hoặc xác nhận sửa đổi.
- Xác định bản mới là full replacement hay delta.
- Có người phê duyệt và lý do.
- Nếu full replacement, đánh dấu bản cũ SUPERSEDED và chỉ nạp bản mới.
- Nếu delta, phải có quy tắc upsert theo khóa dòng và xử lý bản ghi bị xóa/hủy.

Nếu không biết tệp mới là bản thay thế hay chỉ chứa phần thay đổi, chuyển sang HOLD và yêu cầu xác nhận. Không tự chọn tệp mới nhất theo timestamp rồi nạp.

## 6. Cấu trúc workbook

Nên tổ chức workbook thành các vùng có mục đích rõ ràng:

| Sheet/Table | Vai trò | Quy tắc |
|---|---|---|
| README_Control | Hướng dẫn refresh, owner, kỳ và trạng thái | Không chứa logic tính lặp |
| tblFileManifest | Quyết định tệp được nạp | Có owner và approval |
| tblProductMap | Ánh xạ sản phẩm chuẩn | ProductCode duy nhất theo quy tắc |
| qSales_Staging | Dữ liệu sau khi đọc file | Có thể để connection only |
| qProductExceptions | Dòng chưa ánh xạ | Không tự sửa âm thầm |
| qDuplicateExceptions | Khóa dòng trùng/xung đột | Có lý do và file nguồn |
| Fact_SalesLine | Dữ liệu chi tiết chuẩn hóa | Một dòng mỗi order line |
| Fact_OrderSummary | Tổng hợp theo đơn | Một dòng mỗi order |
| Report_Monthly | Báo cáo tháng | Dùng dữ liệu đã kiểm tra |
| Reconciliation | Đối soát nguồn và đầu ra | Có PASS/FAIL và tolerance |

Không nhập dữ liệu nguồn trực tiếp vào sheet báo cáo. Dùng Power Query làm staging và transformation, sau đó nạp các bảng cần thiết vào Data Model hoặc worksheet.

## 7. Bảng Product Mapping và xử lý mã thiếu

Dòng O-502 thiếu ProductCode. Không được tự tạo mã dựa trên suy đoán. Hãy dùng danh mục sản phẩm được xác nhận.

### 7.1. Bảng tblProductMap

| ProductCode | SourceProductName | ProductNameKey | Active |
|---|---|---|---|
| P-001 | Giấy A4 | GIẤY A4 | Yes |
| P-002 | Bút bi hộp | BÚT BI HỘP | Yes |
| P-003 | Chuột không dây M20 | CHUỘT KHÔNG DÂY M20 | Yes |

Trong bài tập, chủ danh mục đã xác nhận Chuột không dây M20 tương ứng P-003.

### 7.2. Chuẩn hóa tên trước khi mapping

Có thể chuẩn hóa khoảng trắng, ký tự điều khiển và chữ hoa/thường để tăng khả năng khớp:

~~~text
ProductNameKey
  = UPPER(TRIM(CLEAN(ProductName)))
~~~

Không bỏ các ký tự có ý nghĩa như dung lượng, model hoặc quy cách sản phẩm nếu chúng giúp phân biệt hai mã.

### 7.3. Quy tắc mapping

- Nếu ProductCode nguồn có giá trị và tồn tại trong Product Master: giữ mã đó.
- Nếu ProductCode trống và ProductNameKey khớp đúng một mã đang hiệu lực: gán mã theo mapping đã duyệt.
- Nếu không có kết quả: đưa vào UNMAPPED exception.
- Nếu có nhiều kết quả: đưa vào AMBIGUOUS exception.
- Nếu mã nguồn có giá trị nhưng không tồn tại trong Product Master: đưa vào INVALID_PRODUCT_CODE.
- Nếu mapping hết hiệu lực tại OrderDate: không dùng mapping đó cho giao dịch cũ.

Bảng mapping cần có owner, ngày hiệu lực, ngày hết hiệu lực và bằng chứng phê duyệt nếu tên sản phẩm có thể thay đổi theo thời gian.

### 7.4. Bảng ngoại lệ

Bảng qProductExceptions nên lưu:

- Source file và source row.
- OrderID, LineID.
- ProductCode nguồn.
- ProductName nguồn.
- ProductNameKey.
- Số candidate mapping.
- ExceptionType.
- Người xử lý, thời điểm và trạng thái xử lý.

Không loại bỏ dòng lỗi khỏi mọi dấu vết. Dòng ngoại lệ phải được giữ để đối soát và sửa có kiểm soát.

## 8. Chuẩn hóa kiểu dữ liệu và quy tắc tính tiền

Trước khi tính doanh thu, chuẩn hóa các cột.

| Cột | Kiểu dữ liệu | Kiểm tra |
|---|---|---|
| OrderID | Text | Không rỗng |
| LineID | Whole Number | Không rỗng, hợp lệ |
| OrderDate | Date | Trong kỳ hợp lệ |
| ProductCode | Text | Có mã chuẩn hoặc exception |
| ProductName | Text | Trim và clean |
| Qty | Whole Number/Decimal theo nghiệp vụ | Lớn hơn 0 nếu không có dòng trả |
| UnitPrice | Decimal/Currency | Không âm nếu quy tắc không cho phép |
| Discount | Decimal/Currency | Không âm và không vượt gross nếu policy yêu cầu |
| Status | Text/category | Nằm trong danh mục chuẩn |

### 8.1. Công thức doanh thu dòng

~~~text
GrossLineAmount = Qty * UnitPrice

NetLineAmount = GrossLineAmount - Discount
~~~

Trong bài tập, không có thuế và phí vận chuyển. Nếu hệ thống thực tế có thuế, phí, chiết khấu cấp đơn hoặc hàng trả, phải bổ sung quy tắc phân bổ và không tự trừ hai lần.

### 8.2. Công thức Excel

Trong Excel Table tên tblSalesLines:

~~~excel
=[@Qty]*[@UnitPrice]-[@Discount]
~~~

Công thức có thể cần dấu chấm phẩy thay dấu phẩy tùy thiết lập vùng. Với structured reference, tên cột phải khớp bảng thực tế.

### 8.3. Kiểm tra giá trị bất thường

- Qty null hoặc bằng 0.
- UnitPrice null hoặc âm.
- Discount âm hoặc lớn hơn GrossLineAmount.
- NetLineAmount âm ngoài các nghiệp vụ được phép.
- OrderDate nằm ngoài Period trong manifest.
- Status không nằm trong danh mục.
- ProductCode không tồn tại trong Product Master.

Không tự đổi giá trị bất thường thành 0 để làm cho tổng báo cáo chạy được.

## 9. Nhập tệp từ thư mục bằng Power Query

### 9.1. Chuẩn bị thư mục

Tạo một thư mục đầu vào riêng, ví dụ:

~~~text
SalesInput/
  2026/
    05/
      Sales_2026-05_v1.xlsx
      Sales_2026-05_v1_resend.xlsx
      Sales_2026-05_v2.xlsx
~~~

Không để workbook đầu ra trong thư mục nguồn nếu query dùng Folder.Files đệ quy, vì file kết quả có thể bị đọc lại như một file nguồn. Có thể tách thư mục Archive, Incoming và Output.

### 9.2. Chuẩn hóa cấu trúc tệp

Mỗi workbook nguồn phải có Excel Table tên SalesLines với cùng schema. Nếu tên bảng/cột khác nhau giữa các phiên bản, tạo bước schema mapping riêng và kiểm tra cột bắt buộc trước khi combine.

Không dựa vào vị trí cột vì người gửi có thể đổi thứ tự cột. Nên chọn theo tên cột và kiểm tra sự tồn tại của các cột bắt buộc.

### 9.3. Các bước Power Query

1. Dùng From Folder để đọc danh sách file.
2. Lọc extension .xlsx và bỏ file tạm bắt đầu bằng ~$.
3. Đọc tblFileManifest từ workbook điều khiển.
4. Chỉ giữ file LoadStatus = ACCEPTED và Approved = true.
5. Join danh sách file trong folder với manifest theo FileName.
6. Đọc bảng SalesLines trong từng workbook.
7. Expand các cột dữ liệu và giữ metadata FileId, Period, Revision.
8. Chuẩn hóa kiểu dữ liệu.
9. Thêm LineNet.
10. Ánh xạ ProductCode.
11. Tách dòng hợp lệ và ngoại lệ.
12. Kiểm tra khóa dòng và đối soát.

### 9.4. M code minh họa để lấy đúng tệp đã duyệt

Giả sử đã tạo parameter pFolder và Excel Table tblFileManifest với các cột FileName, Period, Revision, FileId, LoadStatus và Approved. Mỗi workbook nguồn có Excel Table tên SalesLines.

~~~powerquery
let
    FolderSource = Folder.Files(pFolder),

    ExcelFiles = Table.SelectRows(
        FolderSource,
        each Text.Lower([Extension]) = ".xlsx"
            and not Text.StartsWith([Name], "~$")
    ),

    ManifestSource = Excel.CurrentWorkbook(){
        [Name = "tblFileManifest"]
    }[Content],

    ApprovedManifest = Table.SelectRows(
        ManifestSource,
        each [LoadStatus] = "ACCEPTED"
            and [Approved] = true
    ),

    MatchedFiles = Table.NestedJoin(
        ExcelFiles,
        {"Name"},
        ApprovedManifest,
        {"FileName"},
        "Manifest",
        JoinKind.Inner
    ),

    WithManifest = Table.ExpandTableColumn(
        MatchedFiles,
        "Manifest",
        {"Period", "Revision", "FileId"},
        {"Period", "Revision", "FileId"}
    ),

    WithRows = Table.AddColumn(
        WithManifest,
        "Rows",
        each
            let
                WorkbookData = Excel.Workbook([Content], true),
                SalesLines = WorkbookData{
                    [Item = "SalesLines", Kind = "Table"]
                }[Data]
            in
                SalesLines
    ),

    ExpandedRows = Table.ExpandTableColumn(
        WithRows,
        "Rows",
        {
            "OrderID", "LineID", "OrderDate",
            "ProductCode", "ProductName", "Qty",
            "UnitPrice", "Discount", "Status"
        },
        {
            "OrderID", "LineID", "OrderDate",
            "ProductCode", "ProductName", "Qty",
            "UnitPrice", "Discount", "Status"
        }
    ),

    Typed = Table.TransformColumnTypes(
        ExpandedRows,
        {
            {"OrderID", type text},
            {"LineID", Int64.Type},
            {"OrderDate", type date},
            {"ProductCode", type text},
            {"ProductName", type text},
            {"Qty", Int64.Type},
            {"UnitPrice", Currency.Type},
            {"Discount", Currency.Type},
            {"Status", type text},
            {"Revision", Int64.Type}
        }
    ),

    AddLineNet = Table.AddColumn(
        Typed,
        "LineNet",
        each [Qty] * [UnitPrice] - [Discount],
        Currency.Type
    )
in
    AddLineNet
~~~

M code trên minh họa luồng đọc các file đã được manifest duyệt và giả định mỗi file đã qua bước preflight xác nhận có đúng một Excel Table tên SalesLines với đủ cột bắt buộc. Hãy chạy schema preflight riêng trước khi combine; file thiếu bảng, thiếu cột hoặc có nhiều bảng cùng tên cần vào file exception để người phụ trách xử lý. Tên parameter, tên Excel Table, kiểu cột và cách quản lý đường dẫn phải khớp workbook triển khai. Nên đặt Incoming tách khỏi Archive/Output để Folder.Files không quét lại bản lưu trữ. Manifest cần được kiểm duyệt trước; query không tự quyết định bản nào đúng chỉ dựa trên thời gian nhận.

### 9.5. Lưu ý khi combine

- Nếu thiếu bảng SalesLines trong một file, đưa file vào exception thay vì làm refresh thất bại không có thông tin.
- Nếu schema thay đổi, ghi rõ cột thiếu/thừa và revision.
- Không tự thêm cột thiếu với giá trị 0 nếu 0 không có nghĩa nghiệp vụ.
- Giữ SourceFile, FileId, Period và Revision trong staging để truy vết.
- Đặt query staging ở chế độ connection only nếu không cần hiển thị trực tiếp.

## 10. Xử lý tệp gửi lại và phiên bản thay thế

Đây là phần kiểm soát giúp tránh cộng trùng doanh thu.

### 10.1. Exact duplicate

Nếu hai file có cùng fingerprint, nội dung được xem là giống hệt theo cơ chế fingerprint đã chọn. Chỉ một lần nhận được chấp nhận. Lần gửi lại được ghi DUPLICATE và không đưa vào combine.

Nếu không có fingerprint đáng tin cậy, cần so sánh theo quy trình kiểm soát được phê duyệt hoặc yêu cầu nguồn xác nhận. Không chỉ dựa vào tên tệp.

### 10.2. Corrected replacement

Nếu v2 là bản đầy đủ thay thế v1:

- Xác minh kỳ, scope và schema.
- Kiểm tra revision mới hơn.
- Có lý do sửa đổi và người phê duyệt.
- Đánh dấu v1 SUPERSEDED.
- Đánh dấu v2 ACCEPTED.
- Chỉ nạp v2 vào dữ liệu kỳ đó.
- Lưu v1 và lịch sử manifest để audit.

### 10.3. Delta file

Nếu tệp gửi lại chỉ chứa các dòng thay đổi, không thể thay thế toàn bộ v1 bằng delta. Cần xác định:

- Khóa upsert của dòng.
- Quy tắc insert/update/delete.
- Cách xử lý dòng bị hủy hoặc xóa.
- Thứ tự revision.
- Cách chống áp dụng cùng delta nhiều lần.

Nếu không có change type hoặc deletion marker, không đủ thông tin để suy ra dòng nào phải bị xóa.

### 10.4. Không dùng “latest file wins” một cách mù quáng

Timestamp mới nhất không chứng minh nội dung đã được duyệt. Một file upload lại do lỗi có thể mới hơn nhưng là bản cũ. Quyết định nạp phải dựa trên manifest, revision, fingerprint, scope và approval.

## 11. Mapping sản phẩm trong Power Query

### 11.1. Chuẩn hóa key

Tạo ProductNameKey cho bảng nguồn và bảng mapping bằng cùng một quy tắc:

~~~powerquery
Text.Upper(
    Text.Trim(
        Text.Clean([ProductName])
    )
)
~~~

Nếu dữ liệu có dấu cách kép, ký tự không in được hoặc biến thể viết tắt, có thể cần bảng alias do Product Owner quản lý. Không dùng fuzzy match để tự động gán mã cho giao dịch tài chính nếu chưa có ngưỡng và quy trình phê duyệt.

### 11.2. Merge và kiểm tra số kết quả

- Merge SalesLines với ProductMap theo ProductNameKey.
- Đếm số candidate cho mỗi dòng.
- Nếu ProductCode nguồn hợp lệ, kiểm tra mã trong Product Master.
- Nếu nguồn thiếu mã và có đúng một candidate đang hiệu lực, gán mã chuẩn.
- Nếu không có candidate, gắn UNMAPPED.
- Nếu nhiều candidate, gắn AMBIGUOUS.

### 11.3. Tách query hợp lệ và ngoại lệ

Tạo hai query tham chiếu từ bước mapping:

- SalesLines_Valid: dòng có mã sản phẩm chuẩn và qua các kiểm tra bắt buộc.
- ProductExceptions: dòng chưa xác định được mã hoặc có lỗi mapping.

Không xóa dòng ngoại lệ khỏi staging. Khi Product Owner bổ sung mapping, refresh lại để dòng được giải quyết và ghi nhận thay đổi.

## 12. Kiểm tra duplicate ở cấp dòng

Sau khi đã chọn đúng file, vẫn cần kiểm tra trùng khóa nghiệp vụ trong dữ liệu.

### 12.1. Khóa dòng

~~~text
SourceSystem + OrderID + LineID
~~~

Đếm số dòng theo khóa. Nếu count > 1, đưa vào duplicate exception và điều tra.

### 12.2. Phân biệt duplicate và nhiều dòng hợp lệ

| Dữ liệu | Kết luận |
|---|---|
| O-501, Line 1, P-001 | Dòng hợp lệ |
| O-501, Line 2, P-002 | Dòng hợp lệ khác |
| O-501, Line 1, P-001 lặp lại cùng file | Nghi duplicate |
| O-501, Line 1, P-001 xuất hiện ở v1 và v2 full replacement | Chỉ lấy dòng từ revision được chấp nhận |
| O-501, Line 1 có giá trị khác trong hai file nhưng chưa có approval | Xung đột cần HOLD |

Không dùng Remove Duplicates trên OrderID. Nếu có duplicate theo khóa dòng, cần giữ record nguồn, xác định bản đúng và ghi lý do loại.

### 12.3. Công thức kiểm tra trong Excel

Trong tblSalesLines, có thể dùng:

~~~excel
=COUNTIFS(tblSalesLines[OrderID],[@OrderID],tblSalesLines[LineID],[@LineID])
~~~

Nếu kết quả lớn hơn 1, kiểm tra thêm SourceSystem và phạm vi revision trước khi kết luận duplicate. Công thức này chỉ là cảnh báo ban đầu nếu dữ liệu đang chứa nhiều file/revision.

## 13. Tổng hợp từ dòng đơn hàng lên đơn hàng

Sau khi dòng hợp lệ, tạo Order Summary theo OrderID.

### 13.1. Công thức

~~~text
OrderNetAmount = SUM(LineNet for all valid lines in the order)
~~~

Với O-501:

- Dòng 1: 2 × 120.000 − 0 = 240.000.
- Dòng 2: 1 × 80.000 − 5.000 = 75.000.
- Tổng đơn O-501 = 315.000 VND.

Không tính số đơn bằng số dòng. Dùng distinct OrderID hoặc bảng Order Summary có một dòng mỗi đơn.

### 13.2. Tổng hợp trong Excel

~~~excel
=SUMIFS(tblSalesLines[LineNet],tblSalesLines[OrderID],[@OrderID])
~~~

Trong báo cáo nhiều kỳ, cần thêm điều kiện Period và LoadStatus nếu bảng fact chứa nhiều tháng hoặc nhiều trạng thái.

### 13.3. Tổng hợp bằng Power Query

Group By theo OrderID, và thêm các trường khác như OrderDate, CustomerID hoặc StoreID nếu chúng thuộc grain đơn hàng và có giá trị nhất quán. Tính Sum của LineNet. Trước khi group, xác nhận mỗi OrderID không có nhiều giá trị header mâu thuẫn.

## 14. Tạo báo cáo doanh số tháng

Báo cáo tháng có thể gồm:

- Net Sales theo tháng.
- Số đơn hàng.
- Số dòng sản phẩm.
- Net Sales theo ProductCode/ProductName.
- Net Sales theo Store/Region.
- Số dòng thiếu mapping.
- Số dòng bị loại và lý do.
- Phiên bản tệp được sử dụng.
- Source as-of và thời điểm refresh.

### 14.1. Measure cơ bản

~~~text
Net Sales = SUM(Fact_SalesLine[LineNet])

Order Count = DISTINCTCOUNT(Fact_SalesLine[OrderID])

Sales Line Count = COUNTROWS(Fact_SalesLine)
~~~

Với Excel, có thể dùng PivotTable hoặc SUMIFS/COUNTIFS. Với Power BI, Tableau hoặc Looker, đưa logic vào semantic layer để các báo cáo dùng chung định nghĩa.

### 14.2. Phân biệt số đơn và số dòng

Một đơn có nhiều dòng sản phẩm nên Order Count không bằng Sales Line Count. Nếu O-501 có hai sản phẩm thì Order Count tăng 1, Sales Line Count tăng 2.

## 15. Đối soát và kiểm soát tổng

Đối soát là điều kiện trước khi phát hành báo cáo.

### 15.1. Kiểm tra file-level

- Số file nhận trong kỳ.
- Số file exact duplicate.
- Số file superseded.
- Số file accepted.
- Revision đang được sử dụng.
- Tổng dòng trong file accepted.
- Tệp nào bị HOLD hoặc REJECTED.

### 15.2. Kiểm tra row-level

- Số dòng đọc được.
- Số dòng hợp lệ.
- Số dòng exception.
- Số dòng duplicate.
- Số dòng bị loại có lý do.
- Khóa dòng có duy nhất không.

### 15.3. Kiểm tra amount-level

- Gross line amount.
- Discount.
- Net line amount.
- Tổng theo OrderID.
- Tổng theo ProductCode.
- Tổng theo tháng.
- Đối chiếu với control total do nguồn cung cấp nếu có.

Phương trình kiểm tra:

~~~text
Net Sales = SUM(Qty * UnitPrice) - SUM(Discount)
~~~

Công thức này áp dụng cho phạm vi dữ liệu và quy tắc bài tập. Nếu có return, tax, freight hoặc order-level discount thì phải bổ sung logic tương ứng.

### 15.4. Reconciliation status

Có thể tạo các trạng thái:

- PASS: mọi kiểm tra bắt buộc đạt.
- PASS_WITH_EXCEPTIONS: ngoại lệ đã được ghi nhận và owner chấp thuận.
- HOLD: thiếu phê duyệt, file conflict hoặc số liệu chưa xác minh.
- FAIL: sai lệch vượt tolerance hoặc lỗi dữ liệu trọng yếu.

Không phát hành bảng doanh số chính thức khi trạng thái HOLD/FAIL chưa được xử lý theo policy.

## 16. Quy trình refresh hàng tháng

1. Nhận tệp và lưu nguyên bản vào Incoming/Archive.
2. Tạo manifest record cho từng lần nhận.
3. Kiểm tra fingerprint, kỳ, scope, revision và schema.
4. Phân loại exact duplicate, replacement, delta hoặc unknown.
5. Yêu cầu approval cho replacement/delta.
6. Cập nhật LoadStatus trong manifest.
7. Refresh query đọc file ACCEPTED.
8. Kiểm tra ProductExceptions và DuplicateExceptions.
9. Đối soát số dòng, số đơn và tổng tiền.
10. Process Owner/Finance xác nhận nếu quy trình yêu cầu.
11. Publish report và ghi version/source timestamp.
12. Lưu manifest, kết quả kiểm tra và lịch sử refresh.

### 16.1. Idempotency

Refresh lặp lại cùng một trạng thái manifest phải cho cùng một kết quả. Nếu bấm Refresh All hai lần mà doanh thu tăng gấp đôi, quy trình chưa idempotent.

Tính idempotent đạt được khi:

- Chỉ nạp file được ACCEPTED.
- Duplicate upload không tạo thêm dòng.
- Replacement được chọn theo manifest.
- Khóa dòng được kiểm tra.
- Query không append kết quả cũ vào kết quả mới.
- Refresh tái tạo output từ nguồn đã duyệt hoặc thực hiện upsert có kiểm soát.

### 16.2. Archive và audit

Không xóa file v1 khi v2 thay thế. Giữ bản gốc, manifest, fingerprint, lý do thay đổi, approval và kết quả đối soát theo chính sách lưu trữ. Quyền sửa manifest cần giới hạn cho người có trách nhiệm.

## 17. Ví dụ thực hành: xử lý tệp tháng 05/2026

Dùng dữ liệu ở mục 4 và Product Mapping ở mục 7.

### 17.1. Yêu cầu thực hành

1. Tạo workbook theo cấu trúc ở mục 6.
2. Tạo tblFileManifest cho ba lần nhận.
3. Xác định tệp nào là duplicate, tệp nào superseded và tệp nào accepted.
4. Nạp đúng phiên bản dữ liệu tháng 05/2026.
5. Giữ hai dòng của đơn O-501.
6. Ánh xạ dòng O-502 thiếu ProductCode theo bảng ProductMap.
7. Tính LineNet cho từng dòng.
8. Tạo Order Summary.
9. Tạo Monthly Sales theo sản phẩm.
10. Xây bảng Reconciliation và xác định trạng thái phát hành.
11. Refresh lại workbook hai lần và kiểm tra kết quả không đổi.

### 17.2. Tự đối chiếu: File Manifest

- Sales_2026-05_v1.xlsx: SUPERSEDED.
- Sales_2026-05_v1_resend.xlsx: DUPLICATE vì cùng HASH-A.
- Sales_2026-05_v2.xlsx: ACCEPTED vì revision 2 được phê duyệt thay thế toàn bộ v1.

Chỉ nạp 4 dòng từ v2. Không append v1 và v1_resend vào v2.

### 17.3. Tự đối chiếu: Product Mapping

Dòng O-502 Line 1 có ProductCode trống. ProductNameKey là CHUỘT KHÔNG DÂY M20 và có đúng một mapping đã duyệt, nên ResolvedProductCode = P-003. Dòng được giữ lại trong SalesLines_Valid.

### 17.4. Tự đối chiếu: doanh thu dòng

| OrderID | LineID | ProductCode chuẩn | Qty | UnitPrice | Discount | LineNet |
|---|---:|---|---:|---:|---:|---:|
| O-501 | 1 | P-001 | 2 | 120.000 | 0 | 240.000 |
| O-501 | 2 | P-002 | 1 | 80.000 | 5.000 | 75.000 |
| O-502 | 1 | P-003 | 1 | 250.000 | 0 | 250.000 |
| O-503 | 1 | P-001 | 2 | 120.000 | 0 | 240.000 |
| **Tổng** | **4 dòng** | | | | | **805.000** |

### 17.5. Tự đối chiếu: Order Summary

| OrderID | OrderNetAmount |
|---|---:|
| O-501 | 315.000 |
| O-502 | 250.000 |
| O-503 | 240.000 |
| **Tổng** | **805.000** |

Số đơn duy nhất = 3. Số dòng hợp lệ = 4.

### 17.6. Tự đối chiếu: Monthly Sales theo sản phẩm

| ProductCode | ProductName | Net Sales |
|---|---|---:|
| P-001 | Giấy A4 | 480.000 |
| P-002 | Bút bi hộp | 75.000 |
| P-003 | Chuột không dây M20 | 250.000 |
| **Tổng** | | **805.000** |

### 17.7. Đối chiếu phiên bản

Tổng v1 = 240.000 + 75.000 + 250.000 + 120.000 = 685.000 VND.

Tổng v2 = 240.000 + 75.000 + 250.000 + 240.000 = 805.000 VND.

Chênh lệch = 120.000 VND, do Qty của O-503 Line 1 tăng từ 1 lên 2. Đây là thay đổi có giải thích, không phải duplicate.

Nếu cộng cả v1, v1_resend và v2 thì tổng sai thành 2.175.000 VND. Nếu chỉ cộng v1 và v2 thì tổng sai thành 1.490.000 VND. Cả hai cách đều không tuân thủ quy tắc full replacement.

### 17.8. Điều kiện PASS

- File accepted duy nhất cho scope tháng 05 là v2.
- Số dòng hợp lệ là 4.
- Số OrderID distinct là 3.
- Không có duplicate theo khóa SourceSystem + OrderID + LineID.
- Không còn ProductCode unresolved trong dữ liệu phát hành.
- Tổng Net Sales là 805.000 VND.
- Tổng Order Summary khớp tổng Sales Lines.
- Refresh lần hai không làm thay đổi số dòng hoặc tổng tiền.
- Manifest, source timestamp và approval được lưu.

## 18. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| OrderID lặp bị xóa | Dùng OrderID làm khóa dòng | Dùng OrderID + LineID |
| Doanh thu tăng gấp đôi sau resend | Append mọi file trong folder | Dùng manifest và fingerprint |
| Bản v2 bị cộng cùng v1 | Không phân biệt replacement và delta | Xác nhận semantics và supersede |
| File mới nhất được nạp sai | Dựa vào modified time | Dùng revision và approval |
| ProductCode trống bị bỏ qua | Filter null trước khi mapping | Mapping trước, sau đó tách exception |
| Mã sản phẩm bị gán sai | Fuzzy match không kiểm soát | Unique approved mapping, ambiguous vào exception |
| Một đơn có tổng tiền sai | Join header và line sai grain | Tổng hợp line trước khi join |
| Discount bị trừ hai lần | Không thống nhất discount grain | Chốt line/order discount rule |
| Tổng báo cáo khác nguồn | Thiếu row, duplicate hoặc sai kiểu số | Reconcile row count và control total |
| Refresh thất bại khi thiếu sheet | Không kiểm tra schema file | Validate table/column và quarantine |
| Số đơn bằng số dòng | Dùng COUNT thay distinct order | Tạo Order Summary hoặc distinct count |
| Tệp v1 bị xóa sau khi thay thế | Không lưu audit trail | Archive theo retention policy |
| Mapping lịch sử sai | Dùng danh mục hiện tại cho mọi kỳ | Effective-date mapping |
| Refresh lần hai tăng tổng | Query append output cũ | Tái tạo output hoặc upsert idempotent |
| Tệp sai kỳ vẫn được nạp | Không so OrderDate với Period | Kiểm tra kỳ và quarantine |

## 19. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Folder có file xlsx hợp lệ | File xuất hiện trong inventory |
| **AC-02** | Folder có file tạm ~$ | File tạm bị loại |
| **AC-03** | File không có bảng SalesLines | Đưa vào file exception |
| **AC-04** | Manifest thiếu FileName | Không tự nạp file |
| **AC-05** | Manifest status HOLD | Không được combine |
| **AC-06** | Manifest status ACCEPTED và Approved | Được phép nạp |
| **AC-07** | Hai lần nhận cùng fingerprint | Lần gửi lại là DUPLICATE |
| **AC-08** | Revision mới full replacement | Bản cũ SUPERSEDED, chỉ nạp bản mới |
| **AC-09** | Delta file không có semantics | HOLD, không tự replace |
| **AC-10** | O-501 có hai LineID | Giữ đủ hai dòng |
| **AC-11** | OrderID trùng nhưng LineID khác | Không coi là duplicate |
| **AC-12** | OrderID và LineID trùng trong cùng scope | Tạo duplicate exception |
| **AC-13** | ProductCode trống, mapping duy nhất | Resolve theo ProductMap |
| **AC-14** | ProductName không có mapping | UNMAPPED exception |
| **AC-15** | ProductName có nhiều mapping | AMBIGUOUS exception |
| **AC-16** | ProductCode nguồn không tồn tại | INVALID_PRODUCT_CODE |
| **AC-17** | Mapping hết hiệu lực | Không dùng mapping ngoài effective date |
| **AC-18** | Qty/Price/Discount sai kiểu | Đưa vào data quality exception |
| **AC-19** | Discount lớn hơn gross | Cảnh báo theo policy |
| **AC-20** | Tính LineNet | Qty × UnitPrice − Discount đúng |
| **AC-21** | Group theo OrderID | Một dòng mỗi đơn |
| **AC-22** | Đếm đơn | Distinct OrderID = 3 |
| **AC-23** | Tổng doanh thu dòng | 805.000 VND |
| **AC-24** | Tổng doanh thu theo sản phẩm | P-001 480.000; P-002 75.000; P-003 250.000 |
| **AC-25** | So sánh v1/v2 | Chênh lệch 120.000 có giải thích |
| **AC-26** | Đối soát Order Summary | Tổng khớp Sales Lines |
| **AC-27** | Refresh lần hai | Kết quả không đổi |
| **AC-28** | Tệp sai Period | Bị quarantine hoặc HOLD |
| **AC-29** | Manifest approval | Có người và thời điểm phê duyệt |
| **AC-30** | Phát hành báo cáo | Reconciliation PASS và source version rõ |

Mỗi test cần lưu file/revision, kỳ, manifest status, số dòng, expected/actual, người thực hiện, thời điểm và bằng chứng. Không chỉ lưu kết quả PASS; các exception cần được giữ để truy vết.

## 20. Checklist bàn giao workbook

| Hạng mục | Điều kiện đạt |
|---|---|
| **Workbook structure** | Có README, Manifest, ProductMap, Exceptions và Reports |
| **Source folder** | Tách Incoming, Archive và Output |
| **Manifest** | Có file ID, period, revision, fingerprint, status và approval |
| **Replacement rule** | Phân biệt exact duplicate, full replacement và delta |
| **Data grain** | Fact_SalesLine một dòng mỗi order line |
| **Product mapping** | Có unique match, effective date và owner |
| **Exceptions** | UNMAPPED, AMBIGUOUS, duplicate và invalid values được giữ |
| **Power Query** | Combine theo schema và manifest |
| **Calculations** | LineNet và Order Summary đúng |
| **Reconciliation** | Row count, order count và amount khớp |
| **Idempotency** | Refresh lặp lại không nhân đôi |
| **Audit** | Lưu file gốc, manifest và approval |
| **Refresh operation** | Có owner, đường dẫn và hướng dẫn |
| **Report** | Có kỳ, source timestamp và version |
| **Acceptance** | Các kiểm thử trọng yếu PASS |

### Ghi nhớ

Đơn hàng và dòng đơn hàng có grain khác nhau. Một OrderID xuất hiện nhiều lần là bình thường nếu LineID khác nhau. Chỉ loại duplicate theo khóa dòng đã thống nhất, không loại theo OrderID.

Tệp tháng gửi lại phải được phân loại thành bản sao y hệt, bản thay thế hoàn chỉnh hoặc delta. Exact duplicate không được nạp lại; full replacement phải supersede bản cũ; delta cần upsert/delete semantics rõ. Nếu không xác định được, đưa vào HOLD.

Mã sản phẩm thiếu cần được xử lý qua mapping có owner, effective date và quy tắc unique match. Dòng không ánh xạ được phải đi vào exception để xác minh. Power Query cần đọc file đã được manifest duyệt, chuẩn hóa dữ liệu, giữ lineage và tạo kết quả có thể refresh lặp lại.

**Chỉ phát hành báo cáo khi đúng phiên bản tệp đã được phê duyệt, grain và mapping hợp lệ, các ngoại lệ đã được xử lý theo policy, và tổng dòng/đơn/doanh thu đã đối soát.**
