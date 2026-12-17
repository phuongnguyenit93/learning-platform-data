# Bàn giao workbook cùng bảng sai lệch và hướng dẫn xử lý khi nguồn đổi cấu trúc

Một workbook có thể chạy đúng trên máy người tạo nhưng thất bại khi bàn giao cho người khác. Đường dẫn nguồn nằm trong thư mục cá nhân, tên cột thay đổi theo tháng, một file bị thiếu trường bắt buộc, hoặc kiểu dữ liệu chuyển từ số sang text đều có thể làm refresh lỗi hay tạo ra số liệu sai. Nếu người nhận chỉ có file Excel mà không có hướng dẫn, bảng sai lệch và cách xử lý, họ khó biết nên sửa nguồn, sửa quy tắc hay dừng phát hành báo cáo.

Bàn giao một dự án bảng tính và Power Query cần chuyển giao cả sản phẩm lẫn khả năng vận hành: cấu trúc workbook, danh sách query, nguồn và hợp đồng dữ liệu, bảng ngoại lệ, kết quả đối soát, hướng dẫn refresh, quy tắc xử lý khi schema thay đổi và người chịu trách nhiệm. Mục tiêu là để người nhận có thể làm mới, phát hiện lỗi, hiểu tác động và khôi phục quy trình theo cách có kiểm soát.

Bài học thuộc chương **Dự án bảng tính và Power Query** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế gói bàn giao workbook, xây dựng schema contract, kiểm tra thay đổi cấu trúc nguồn theo từng file, phân loại lỗi dữ liệu, tạo exception register, kiểm soát refresh và đối soát, viết runbook khi nguồn đổi cột hoặc kiểu dữ liệu, đồng thời xác định tiêu chí nghiệm thu và trách nhiệm sau bàn giao.

Sau khi hoàn thành, người học có thể:

1. Thiết kế cấu trúc workbook có thể bàn giao và duy trì.
2. Mô tả nguồn, query dependency, tham số, đầu ra và chủ sở hữu dữ liệu.
3. Định nghĩa schema contract gồm cột bắt buộc, cột tùy chọn, kiểu dữ liệu và khóa.
4. Phát hiện file thiếu cột, thêm cột, đổi tên cột hoặc đổi kiểu dữ liệu.
5. Phân biệt lỗi cấp file với lỗi cấp dòng và ghi nhận vào bảng ngoại lệ.
6. Dùng Power Query để kiểm tra schema trước khi Combine, chuẩn hóa alias và giữ lại bằng chứng.
7. Đối soát số file, số dòng, số khóa, tổng số lượng và giá trị sau refresh.
8. Viết hướng dẫn xử lý schema drift, refresh, rollback và bàn giao trách nhiệm.

## 1. Mục tiêu bàn giao và tiêu chí nghiệm thu

### 1.1. Bàn giao là chuyển giao khả năng vận hành

Một gói bàn giao tốt phải giúp người nhận trả lời được:

- Workbook này phục vụ quyết định hoặc báo cáo nào?
- Ai là người dùng, người sở hữu nghiệp vụ và người hỗ trợ kỹ thuật?
- Dữ liệu đến từ đâu, cập nhật khi nào và phạm vi thời gian nào?
- Query nào đọc nguồn, query nào biến đổi và query nào tạo đầu ra?
- Refresh thành công được xác định bằng những kiểm tra nào?
- Khi có file sai cấu trúc hoặc dữ liệu không hợp lệ thì xem ở đâu?
- Thay đổi nào được tự động chấp nhận, thay đổi nào phải xin phê duyệt?
- Ai có quyền sửa mapping, công thức và quy tắc nghiệp vụ?
- Cách quay lại phiên bản workbook trước nếu bản mới gây lỗi?

Nếu người nhận chỉ biết bấm Refresh All mà không hiểu kết quả, dự án chưa được bàn giao đầy đủ.

### 1.2. Tiêu chí nghiệm thu

Gói bàn giao chỉ đạt khi:

1. Workbook mở được trong môi trường đích và các kết nối đã được cấu hình.
2. Query có tên rõ, dependency được ghi lại và không phụ thuộc đường dẫn cá nhân của tác giả.
3. Schema contract chỉ rõ trường bắt buộc, tùy chọn, alias được duyệt và kiểu dữ liệu.
4. Mỗi file nguồn được kiểm tra schema trước khi gộp.
5. File thiếu trường bắt buộc bị cách ly hoặc refresh bị chặn theo chính sách.
6. Lỗi cấp dòng được ghi vào bảng sai lệch, có khóa và thông tin truy vết.
7. Các tổng kiểm soát khớp với nguồn hoặc chênh lệch đã được giải thích.
8. Workbook hiển thị thời điểm refresh, kỳ dữ liệu và trạng thái chất lượng.
9. Có hướng dẫn refresh, xử lý lỗi, thay đổi schema và liên hệ owner.
10. Người nhận thực hiện được một lần refresh thử và xác nhận kết quả.

### 1.3. Phân biệt hoàn tất kỹ thuật và sẵn sàng sử dụng

Workbook refresh không lỗi vẫn chưa chắc sẵn sàng phát hành. Một file có thể bị loại khỏi quá trình nạp mà query tổng thể vẫn chạy; một cột có thể chuyển kiểu và bị ép thành null; hoặc dữ liệu mới có thể thiếu một khu vực.

Vì vậy, trạng thái bàn giao nên tách:

- **Refresh status:** query có chạy xong không?
- **Schema status:** file có đáp ứng hợp đồng cấu trúc không?
- **Data quality status:** dữ liệu có qua các rule bắt buộc không?
- **Reconciliation status:** tổng kiểm soát có khớp không?
- **Publication status:** dữ liệu có được phép sử dụng trong báo cáo chính thức không?

Không tự động coi Refresh Succeeded là Data Certified.

## 2. Tình huống dự án và dữ liệu mẫu

### 2.1. Bối cảnh

Một nhóm BI nhận file giao dịch bán hàng theo tháng từ hệ thống nguồn. Workbook Power Query tổng hợp các file để tạo bảng doanh số, danh sách ngoại lệ và bảng đối soát.

Hợp đồng dữ liệu ban đầu có các cột:

- OrderID: mã đơn hàng.
- OrderDate: ngày đặt hàng.
- SKU: mã sản phẩm.
- Quantity: số lượng.
- UnitPrice: giá đơn vị.
- Region: khu vực, tùy chọn.

Từ tháng sau, hệ thống nguồn đổi tên Quantity thành QtySold và bổ sung CampaignCode. Một file khác bị thiếu SKU. Trong một dòng, QtySold chứa chữ “two” thay vì số. Đây là các tình huống khác nhau và cần được xử lý khác nhau.

### 2.2. Ba file mẫu

| File | Cấu trúc | Dữ liệu | Kết quả kiểm tra mong đợi |
|---|---|---|---|
| Sales_2026-11.csv | Header theo hợp đồng ban đầu | 4 dòng hợp lệ | Accepted theo contract 1.0; nếu kiểm tra lại bằng contract 1.1 thì cảnh báo thiếu CampaignCode tùy chọn |
| Sales_2026-12.csv | Quantity đổi thành QtySold, thêm CampaignCode | 3 dòng, một dòng sai kiểu Quantity | Accepted with approved alias; một row exception |
| Sales_2027-01.csv | Thiếu cột SKU bắt buộc | Có dữ liệu nhưng không thể định danh sản phẩm | Rejected at file level |

Đối với file tháng 12, alias QtySold chỉ được dùng sau khi Data Owner xác nhận đây là tên mới của Quantity và ngữ nghĩa, đơn vị không đổi.

### 2.3. Dữ liệu minh họa

File Sales_2026-11.csv:

| OrderID | OrderDate | SKU | Quantity | UnitPrice | Region |
|---|---|---|---:|---:|---|
| A1001 | 2026-11-02 | SKU-A | 2 | 100000 | South |
| A1002 | 2026-11-02 | SKU-B | 1 | 150000 | South |
| A1003 | 2026-11-03 | SKU-X | 3 | 50000 | North |
| A1004 | 2026-11-03 | SKU-A | 1 | 100000 | North |

File Sales_2026-12.csv:

| OrderID | OrderDate | SKU | QtySold | UnitPrice | Region | CampaignCode |
|---|---|---|---:|---:|---|---|
| A2001 | 2026-12-01 | SKU-B | 2 | 150000 | South | DEC |
| A2002 | 2026-12-01 | SKU-C | 1 | 80000 | North | DEC |
| A2003 | 2026-12-02 | SKU-D | two | 55000 | Central | DEC |

File Sales_2027-01.csv có các cột OrderID, OrderDate, Quantity, UnitPrice và Region, nhưng không có SKU. Không được đoán SKU từ mô tả hoặc loại file này vào báo cáo mà không có quy tắc được duyệt.

### 2.4. Kết quả kỳ vọng khi xử lý

Trong hai file đáp ứng schema sau khi áp dụng alias:

- Số dòng nguồn: 7.
- Số dòng được chấp nhận: 6.
- Số dòng ngoại lệ kiểu dữ liệu: 1.
- Tổng Quantity của 6 dòng được chấp nhận: 10.
- Tổng giá trị tham chiếu của 6 dòng: 980.000 VND.
- File tháng 1 bị chặn ở cấp file do thiếu SKU bắt buộc.

Tổng trên chỉ tính các dòng được chấp nhận. Dòng A2003 phải được ghi vào exception table, không tự đổi Quantity thành 0. File tháng 1 không được cộng vào số dòng dữ liệu hợp lệ.

## 3. Thiết kế cấu trúc workbook bàn giao

### 3.1. Các sheet nên có

| Sheet | Nội dung | Người dùng chính |
|---|---|---|
| 00_StartHere | Mục đích, hướng dẫn nhanh, owner và trạng thái | Tất cả người nhận |
| 01_Parameters | Tham số thư mục nguồn, kỳ báo cáo và culture | Workbook maintainer |
| 02_RefreshStatus | Lần refresh gần nhất, file được đọc, trạng thái | BI Operations |
| 03_SalesClean | Dữ liệu giao dịch đã chuẩn hóa và kiểm tra | Analyst/Business user |
| 04_Exceptions | Bảng sai lệch cấp file và cấp dòng | Data Steward/Owner |
| 05_SchemaAudit | Header thực tế, cột thiếu/thừa, alias và schema status | Data/BI team |
| 06_Reconciliation | Tổng kiểm soát trước/sau và chênh lệch | Analyst/Finance |
| 07_DataDictionary | Định nghĩa cột, kiểu, đơn vị, nguồn và rule | Tất cả người nhận |
| 08_ChangeLog | Lịch sử thay đổi query, mapping và phiên bản workbook | Maintainer |

Không bắt buộc mỗi sheet phải là một bảng hiển thị cho người dùng cuối. Query staging có thể để Connection Only; chỉ load các bảng cần xem hoặc cần dùng trong Data Model.

### 3.2. Quy tắc đặt tên query

Dùng tiền tố thể hiện vai trò:

| Tiền tố | Vai trò | Ví dụ |
|---|---|---|
| p | Parameter | pSourceFolder, pCulture |
| stg | Staging/source | stgFiles, stgSalesRaw |
| fn | Function | fnInspectSchema, fnTransformSales |
| audit | Kiểm tra | auditSchema, auditDuplicates |
| clean | Dữ liệu đã chuẩn hóa | cleanSales |
| exc | Ngoại lệ | excFileSchema, excSalesRows |
| rec | Đối soát | recSalesTotals |
| out | Đầu ra | outSalesClean, outExceptions |

Tên query nên phản ánh mục đích, không dùng tên mặc định như Query1 hoặc Table3 trong workbook bàn giao.

### 3.3. Luồng dependency

~~~mermaid
flowchart TD
    Files["Folder nguồn"] --> Inventory["stgFiles"]
    Inventory --> Inspect["fnInspectSchema"]
    Inspect --> SchemaAudit["auditSchema"]
    SchemaAudit --> Gate{"Schema hợp lệ?"}
    Gate -->|Không| FileExceptions["excFileSchema"]
    Gate -->|Có| Transform["fnTransformSales"]
    Transform --> RowAudit["Kiểm tra kiểu và business rules"]
    RowAudit --> Clean["outSalesClean"]
    RowAudit --> RowExceptions["excSalesRows"]
    Clean --> Reconciliation["recSalesTotals"]
    FileExceptions --> Handover["Bảng bàn giao"]
    RowExceptions --> Handover
    SchemaAudit --> Handover
    Reconciliation --> Handover
    Clean --> Handover
~~~

Luồng này tách lỗi cấu trúc file khỏi lỗi dữ liệu từng dòng. File sai schema không được âm thầm đi tiếp vào bước Combine.

### 3.4. Cấu hình tải dữ liệu

Một cấu hình thường dùng:

- Query đọc file và staging: Connection Only.
- Query schema audit: load vào sheet SchemaAudit.
- Query exceptions: load vào sheet Exceptions.
- Query clean fact: load vào sheet SalesClean hoặc Data Model.
- Query reconciliation: load vào sheet Reconciliation.
- Function và parameter: không load ra worksheet.

Chỉ load dữ liệu cần thiết để giảm kích thước workbook và tránh người dùng sửa nhầm vùng staging. Bảo vệ sheet không thay thế phân quyền dữ liệu hoặc bảo mật file.

## 4. Viết schema contract cho nguồn

### 4.1. Schema contract là gì?

Schema contract mô tả cấu trúc tối thiểu mà quy trình BI kỳ vọng từ nguồn. Contract giúp phân biệt thay đổi có thể chấp nhận với thay đổi cần dừng để xác minh.

Một contract nên có:

- Tên nguồn và định dạng file.
- Quy tắc tên file và thư mục.
- Encoding, delimiter, quote character và culture.
- Header bắt buộc và tùy chọn.
- Alias được phê duyệt.
- Kiểu dữ liệu và format.
- Khóa và grain.
- Đơn vị đo và currency.
- Quy tắc null và giá trị hợp lệ.
- Quy tắc xử lý cột mới.
- Owner phê duyệt thay đổi.
- Version và ngày hiệu lực của contract.

### 4.2. Bảng schema contract mẫu

| Cột chuẩn | Bắt buộc? | Kiểu | Rule | Alias được duyệt |
|---|---|---|---|---|
| OrderID | Có | Text | Không null; định danh đơn hàng. Nếu một đơn có nhiều dòng, dùng OrderLineID hoặc OrderID + LineNumber làm khóa dòng | Không |
| OrderDate | Có | Date | Ngày hợp lệ theo format thống nhất | Không |
| SKU | Có | Text | Không null; giữ số 0 đầu | Không |
| Quantity | Có | Decimal/Whole number | Lớn hơn 0 theo nghiệp vụ | QtySold |
| UnitPrice | Có | Decimal/Currency | Không âm; currency được xác định | Không |
| Region | Không | Text | Có thể null nếu nghiệp vụ cho phép | SalesRegion |
| CampaignCode | Không | Text | Trường bổ sung; chưa dùng trong KPI nếu chưa được duyệt | Không |

Nếu một cột là bắt buộc, không thể mặc định tạo null khi thiếu. Nếu cột tùy chọn không có, có thể tạo cột null nhưng phải ghi lại việc thiếu cột trong SchemaAudit.

### 4.3. Version hóa contract

Ví dụ:

| Version | Ngày hiệu lực | Thay đổi | Phê duyệt |
|---|---|---|---|
| 1.0 | 2026-11-01 | Header ban đầu | Sales Data Owner |
| 1.1 | 2026-12-01 | QtySold được công nhận là alias của Quantity; CampaignCode là optional | Sales Data Owner + BI Owner |
| 1.2 | Chưa hiệu lực | Chưa có | Chưa phê duyệt |

Không cập nhật contract chỉ vì thấy một file mới có cột khác tên. Phải xác nhận ngữ nghĩa, đơn vị, grain và logic có giữ nguyên hay không.

### 4.4. Phân biệt schema drift và data drift

- **Schema drift:** cấu trúc thay đổi, ví dụ cột bị đổi tên hoặc kiểu dữ liệu.
- **Data drift:** phân bố hoặc giá trị dữ liệu thay đổi, ví dụ tỷ lệ null tăng, số lượng trung bình tăng đột biến.
- **Business rule drift:** ý nghĩa nghiệp vụ thay đổi, ví dụ Quantity chuyển từ số đơn vị sang số thùng.

Một file có thể giữ nguyên header nhưng ngữ nghĩa Quantity đã đổi. Schema audit đơn thuần không phát hiện được; cần owner và kiểm tra dữ liệu nghiệp vụ.

## 5. Phân loại thay đổi cấu trúc nguồn

### 5.1. Cột mới được thêm

Ví dụ nguồn bổ sung CampaignCode.

Cách xử lý:

1. Ghi nhận cột mới trong SchemaAudit.
2. Xác nhận cột có ý nghĩa nghiệp vụ và mức nhạy cảm không.
3. Nếu chưa sử dụng, có thể bỏ qua trong fact clean nhưng vẫn ghi nhận schema drift.
4. Nếu cần dùng, cập nhật contract, data dictionary, test và workbook version.
5. Không tự động đưa cột mới vào báo cáo chỉ vì nó xuất hiện.

### 5.2. Cột tùy chọn bị thiếu

Nếu Region là optional và nguồn tháng này không gửi:

- Tạo cột Region với null theo contract.
- Ghi cảnh báo MISSING_OPTIONAL_COLUMN.
- Đánh giá báo cáo phân tích theo Region có bị ảnh hưởng không.
- Chỉ cho phép publish nếu tác động đã được chấp nhận.

Nếu Region trở thành bắt buộc cho báo cáo phân vùng, phải nâng contract và chặn file thiếu Region.

### 5.3. Cột bắt buộc bị thiếu

Nếu SKU không tồn tại:

- Chặn file tại schema gate.
- Ghi file-level exception.
- Không Combine file vào fact clean.
- Thông báo Data Owner.
- Chờ nguồn gửi lại hoặc owner phê duyệt phương án sửa.
- Ghi lại file và schema version sau khi khôi phục.

Không tạo SKU null rồi tiếp tục tính tổng doanh thu như thể dữ liệu hợp lệ.

### 5.4. Cột bị đổi tên

Nếu Quantity được đổi thành QtySold:

- Xác nhận đây là đổi tên kỹ thuật hay thay đổi ngữ nghĩa.
- Xác nhận đơn vị, grain và quy tắc null.
- Thêm alias vào mapping có version.
- Kiểm tra trường hợp file có cả Quantity và QtySold.
- Nếu cả hai cùng tồn tại, chặn hoặc yêu cầu rule hợp nhất được duyệt.
- Ghi alias được dùng trong SchemaAudit.

Không dùng fuzzy matching hoặc tự đoán tên cột để ánh xạ trường bắt buộc.

### 5.5. Kiểu dữ liệu thay đổi

Ví dụ Quantity từ số nguyên thành text hoặc UnitPrice dùng dấu phẩy thập phân.

Cách xử lý:

- Xác định format và culture của nguồn.
- Parse theo quy tắc tường minh.
- Giữ giá trị thô để truy vết.
- Dòng parse thất bại vào row-level exception.
- Không thay lỗi parse bằng 0.
- Nếu thay đổi ảnh hưởng toàn bộ file, cân nhắc chặn file thay vì xử lý từng dòng.

### 5.6. Thay đổi định dạng file

Các thay đổi như delimiter, encoding, tên sheet, dòng tiêu đề hoặc cấu trúc thư mục có thể làm query lỗi trước khi tới bước schema check.

Contract cần ghi rõ:

- CSV hay XLSX.
- Delimiter và quote style.
- Encoding.
- Header nằm ở dòng nào.
- Có bao nhiêu sheet và sheet nào được đọc.
- Quy tắc tên file.
- Cách xử lý file tạm, file ẩn và file archive.

Không để Folder.Files đọc cả file tạm, file backup hoặc file không thuộc kỳ báo cáo.

## 6. Kiểm tra từng file trước khi Combine

### 6.1. Vì sao không nên Combine trước rồi mới kiểm tra?

Table.Combine có thể tạo hợp nhất các cột từ nhiều bảng. Nếu một file thiếu SKU nhưng file khác có SKU, bảng kết quả cuối vẫn có cột SKU; các dòng từ file thiếu cột có thể nhận null. Khi chỉ kiểm tra schema sau Combine, người dùng có thể không biết file nào đã thiếu trường bắt buộc.

Vì vậy:

1. Liệt kê file nguồn.
2. Đọc header từng file.
3. So sánh từng file với contract.
4. Phân loại file accepted hoặc rejected.
5. Chỉ transform và Combine các file accepted.
6. Giữ riêng audit và exception của file rejected.

### 6.2. Hàm kiểm tra schema trong Power Query

Ví dụ dưới đây minh họa cho CSV UTF-8, dấu phẩy phân cách và một alias đã được phê duyệt. Cần thay các tham số cho phù hợp nguồn thực tế.

~~~powerquery
(FileContent as binary, FileName as text) as record =>
let
    Raw = Csv.Document(
        FileContent,
        [
            Delimiter = ",",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    Promoted = Table.PromoteHeaders(
        Raw,
        [PromoteAllScalars = true]
    ),
    ActualColumns = Table.ColumnNames(Promoted),
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "SKU",
        "Quantity",
        "UnitPrice"
    },
    OptionalColumns = {
        "Region",
        "CampaignCode"
    },
    AliasPairs = {
        {"QtySold", "Quantity"},
        {"SalesRegion", "Region"}
    },
    MissingBeforeAlias = List.Difference(
        RequiredColumns,
        ActualColumns
    ),
    ResolvableAliases = List.Select(
        AliasPairs,
        each
            List.Contains(ActualColumns, _{0})
            and not List.Contains(ActualColumns, _{1})
    ),
    AliasTargets = List.Transform(
        ResolvableAliases,
        each _{1}
    ),
    MissingRequired = List.Difference(
        MissingBeforeAlias,
        AliasTargets
    ),
    MissingOptionalBeforeAlias = List.Difference(
        OptionalColumns,
        ActualColumns
    ),
    MissingOptional = List.Difference(
        MissingOptionalBeforeAlias,
        AliasTargets
    ),
    AliasConflicts = List.Select(
        AliasPairs,
        each
            List.Contains(ActualColumns, _{0})
            and List.Contains(ActualColumns, _{1})
    ),
    ExpectedColumns = List.Combine({
        RequiredColumns,
        OptionalColumns
    }),
    UnexpectedColumns = List.Difference(
        ActualColumns,
        List.Combine({
            ExpectedColumns,
            List.Transform(ResolvableAliases, each _{0})
        })
    ),
    SchemaStatus =
        if List.Count(MissingRequired) > 0
            or List.Count(AliasConflicts) > 0
        then "BLOCKED"
        else if List.Count(MissingOptional) > 0
            or List.Count(UnexpectedColumns) > 0
            or List.Count(ResolvableAliases) > 0
        then "ACCEPTED_WITH_DRIFT"
        else "ACCEPTED"
in
    [
        FileName = FileName,
        ActualColumns = ActualColumns,
        MissingRequired = MissingRequired,
        MissingOptional = MissingOptional,
        UnexpectedColumns = UnexpectedColumns,
        AliasesUsed = ResolvableAliases,
        AliasConflicts = AliasConflicts,
        SchemaStatus = SchemaStatus,
        ErrorMessage = null
    ]
~~~

Hàm trả về record audit cho từng file. Trong môi trường thực tế, nên bổ sung contract version, file modified time, file size, delimiter, encoding và người phê duyệt alias.

### 6.3. Tạo bảng SchemaAudit từ danh sách file

Sau khi có function fnInspectSchema:

~~~powerquery
let
    Source = Folder.Files(pSourceFolder),
    CsvFiles = Table.SelectRows(
        Source,
        each
            Text.Lower([Extension]) = ".csv"
            and not Text.StartsWith([Name], "~$")
            and [Attributes]?[Hidden]? <> true
    ),
    WithAuditTry = Table.AddColumn(
        CsvFiles,
        "AuditTry",
        each try fnInspectSchema([Content], [Name])
    ),
    WithAudit = Table.AddColumn(
        WithAuditTry,
        "Audit",
        each
            if [AuditTry][HasError] then
                [
                    ActualColumns = {},
                    MissingRequired = {},
                    MissingOptional = {},
                    UnexpectedColumns = {},
                    AliasesUsed = {},
                    AliasConflicts = {},
                    SchemaStatus = "BLOCKED",
                    ErrorMessage = [AuditTry][Error][Message]
                ]
            else
                [AuditTry][Value]
    ),
    ExpandedAudit = Table.ExpandRecordColumn(
        WithAudit,
        "Audit",
        {
            "ActualColumns",
            "MissingRequired",
            "MissingOptional",
            "UnexpectedColumns",
            "AliasesUsed",
            "AliasConflicts",
            "SchemaStatus",
            "ErrorMessage"
        }
    ),
    Result = Table.RemoveColumns(
        ExpandedAudit,
        {"AuditTry", "Content", "Attributes"}
    )
in
    Result
~~~

Query này là minh họa. Cần kiểm tra cách Folder.Files trả về metadata trong môi trường cụ thể và giới hạn thư mục con nếu nguồn có nhiều cấp. Không đưa file archive hoặc output workbook vào chính thư mục nguồn.

### 6.4. Cổng chặn file không hợp lệ

Dựa trên SchemaAudit, tạo hai tập:

- AcceptedFiles: SchemaStatus là ACCEPTED hoặc ACCEPTED_WITH_DRIFT đã được cho phép.
- RejectedFiles: SchemaStatus là BLOCKED hoặc có drift chưa được phê duyệt.

Không coi ACCEPTED_WITH_DRIFT là tự động được phát hành. Cần kiểm tra loại drift: cột mới có thể bỏ qua theo policy; alias chỉ được chấp nhận nếu đã được duyệt.

## 7. Chuẩn hóa alias và tạo bảng staging

### 7.1. Áp dụng alias đã phê duyệt

Với file tháng 12, QtySold được đổi về Quantity trước khi chuẩn hóa kiểu.

~~~powerquery
let
    Source = PromotedHeaders,
    ActualColumns = Table.ColumnNames(Source),
    AliasPairs = {
        {"QtySold", "Quantity"},
        {"SalesRegion", "Region"}
    },
    AliasConflicts = List.Select(
        AliasPairs,
        each
            List.Contains(ActualColumns, _{0})
            and List.Contains(ActualColumns, _{1})
    ),
    Checked =
        if List.Count(AliasConflicts) > 0 then
            error "Both alias and canonical columns are present"
        else
            Source,
    Renamed = Table.RenameColumns(
        Checked,
        AliasPairs,
        MissingField.Ignore
    ),
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "SKU",
        "Quantity",
        "UnitPrice"
    },
    MissingRequired = List.Difference(
        RequiredColumns,
        Table.ColumnNames(Renamed)
    ),
    Validated =
        if List.Count(MissingRequired) > 0 then
            error "Required source columns are missing"
        else
            Renamed,
    Selected = Table.SelectColumns(
        Validated,
        {
            "OrderID",
            "OrderDate",
            "SKU",
            "Quantity",
            "UnitPrice",
            "Region",
            "CampaignCode"
        },
        MissingField.UseNull
    )
in
    Selected
~~~

Nếu cả QtySold và Quantity cùng có mặt, query dừng. Không tự chọn một cột hoặc cộng hai cột nếu chưa có quy tắc nghiệp vụ.

### 7.2. Ghi nhận alias đã sử dụng

SchemaAudit cần lưu:

- FileName.
- SourceColumn.
- CanonicalColumn.
- MappingVersion.
- ApprovalReference hoặc người phê duyệt.
- EffectiveDate.
- SchemaStatus.

Điều này giúp người nhận hiểu tại sao một file có header khác vẫn được chấp nhận.

### 7.3. Không tự động nhận mọi cột mới

Có thể giữ cột mới trong raw/staging để phục vụ điều tra, nhưng không đưa tự động vào fact clean hoặc KPI. Trường mới có thể chứa thông tin nhạy cảm hoặc làm thay đổi ý nghĩa của báo cáo.

## 8. Chuẩn hóa kiểu dữ liệu và tạo row-level exceptions

### 8.1. Giữ giá trị gốc

Trước khi ép kiểu, nên đổi tên trường nguồn thành các cột raw, ví dụ:

- QuantityRaw.
- UnitPriceRaw.
- OrderDateRaw.

Sau khi parse thành công mới tạo Quantity, UnitPrice và OrderDate chuẩn. Nhờ vậy, người xử lý có thể xem giá trị gốc khi parse lỗi.

Sau bước alias, đổi tên cột chuẩn Quantity thành QuantityRaw trước khi parse. Có thể làm tương tự với UnitPriceRaw và OrderDateRaw. Thêm SourceRowNumber ngay sau PromoteHeaders, trước khi lọc hoặc sắp xếp, để giữ vị trí dòng nguồn khi tạo exception.

Mẫu staging tối thiểu:

~~~powerquery
let
    WithSourceRowNumber = Table.AddIndexColumn(
        PromotedHeaders,
        "SourceRowNumber",
        1,
        1,
        Int64.Type
    ),
    WithSourceFile = Table.AddColumn(
        WithSourceRowNumber,
        "SourceFile",
        each pCurrentFileName,
        type text
    ),
    RawFields = Table.RenameColumns(
        WithSourceFile,
        {
            {"Quantity", "QuantityRaw"},
            {"UnitPrice", "UnitPriceRaw"},
            {"OrderDate", "OrderDateRaw"}
        },
        MissingField.Ignore
    )
in
    RawFields
~~~

### 8.2. Parse số lượng bằng try

~~~powerquery
let
    Source = StagingSales,
    WithQuantityTry = Table.AddColumn(
        Source,
        "QuantityTry",
        each
            if [QuantityRaw] = null then
                [HasError = false, Value = null]
            else
                try Number.FromText(
                    Text.From([QuantityRaw]),
                    pCulture
                ),
        type record
    ),
    WithQuantity = Table.AddColumn(
        WithQuantityTry,
        "Quantity",
        each
            if [QuantityTry][HasError] then
                null
            else
                [QuantityTry][Value],
        type number
    ),
    WithQuantityError = Table.AddColumn(
        WithQuantity,
        "QuantityError",
        each
            if [QuantityTry][HasError] then
                [QuantityTry][Error][Message]
            else
                null,
        type text
    ),
    WithRowStatus = Table.AddColumn(
        WithQuantityError,
        "RowStatus",
        each
            if [QuantityError] <> null then "EXCEPTION"
            else if [Quantity] = null then "EXCEPTION"
            else if [Quantity] <= 0 then "EXCEPTION"
            else "ACCEPTED",
        type text
    ),
    CleanRows = Table.SelectRows(
        WithRowStatus,
        each [RowStatus] = "ACCEPTED"
    ),
    ExceptionRows = Table.SelectRows(
        WithRowStatus,
        each [RowStatus] = "EXCEPTION"
    )
in
    [CleanRows = CleanRows, ExceptionRows = ExceptionRows]
~~~

pCulture là tham số văn hóa, ví dụ en-US hoặc vi-VN, phải khớp cách nguồn biểu diễn dấu thập phân và phân cách hàng nghìn. Không đổi culture để ép một giá trị không hợp lệ thành số.

Query trên trả về một record chứa hai bảng. Tạo hai query tham chiếu riêng để load đầu ra: query clean dùng biểu thức qParseSales[CleanRows], query exception dùng qParseSales[ExceptionRows]. qParseSales là tên query chứa đoạn M ở trên. Nếu triển khai dưới dạng function, truyền pCurrentFileName và pCulture làm tham số rõ ràng.

### 8.3. Parse ngày và currency

Ngày nên được parse theo format và culture đã định nghĩa. Ví dụ nguồn dùng ISO yyyy-MM-dd thì ghi rõ format đó. Không để Excel tự đoán giữa ngày/tháng và tháng/ngày.

UnitPrice cần:

- Kiểu số phù hợp.
- Currency rõ ràng.
- Quy tắc decimal/thousand separator.
- Kiểm tra giá âm hoặc giá bằng 0 theo nghiệp vụ.
- Không nhầm giá niêm yết với giá thực thu.

### 8.4. Phân biệt lỗi cấp file và cấp dòng

| Cấp lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| File-level | Thiếu SKU, sai delimiter, không đọc được header | Chặn file và ghi SchemaAudit/Exception |
| Row-level | Quantity là chữ, OrderDate không hợp lệ | Ghi dòng lỗi, giữ raw value và loại khỏi fact clean |
| Business-rule | Quantity âm không thuộc loại điều chỉnh được phép | Ghi exception theo RuleID |
| Reconciliation | Tổng số lượng khác control total | Đánh dấu batch cần điều tra |
| Refresh-level | Credentials hết hạn hoặc file đang bị khóa | Ghi refresh failure và hướng dẫn khôi phục |

Không biến lỗi cấp file thành hàng loạt null ở từng dòng rồi tiếp tục như bình thường.

### 8.5. Cấu trúc exception table

| Trường | Mục đích |
|---|---|
| ExceptionID | Mã duy nhất của ngoại lệ |
| DetectedAt | Thời điểm phát hiện |
| BatchID | Lần refresh hoặc batch |
| SourceFile | Tên file nguồn |
| SourceRowNumber | Số dòng nguồn nếu có |
| BusinessKey | OrderID/LineID/SKU hoặc khóa phù hợp |
| ColumnName | Cột có vấn đề |
| RawValue | Giá trị gốc |
| ErrorCode | Mã lỗi chuẩn |
| ErrorMessage | Mô tả ngắn |
| Severity | Critical/High/Medium/Low |
| ResolutionStatus | Open/Investigating/Resolved/Accepted |
| Owner | Người xử lý |
| DueDate | Hạn xử lý |
| ResolutionNote | Cách xử lý và bằng chứng |

Với lỗi schema cấp file, SourceRowNumber và BusinessKey có thể để trống; SourceFile và MissingColumns phải được ghi.

## 9. Thiết kế exception register và quy trình xử lý

### 9.1. Các nhóm mã lỗi

| ErrorCode | Mô tả | Severity gợi ý |
|---|---|---|
| FILE_NOT_READABLE | Không đọc được file | High |
| REQUIRED_COLUMN_MISSING | Thiếu cột bắt buộc | Critical |
| ALIAS_CONFLICT | Cả alias và tên chuẩn cùng xuất hiện | High |
| OPTIONAL_COLUMN_MISSING | Thiếu cột tùy chọn | Medium/Low |
| UNEXPECTED_COLUMN | Có cột mới chưa được duyệt | Medium |
| TYPE_CONVERSION_ERROR | Không chuyển được kiểu dữ liệu | Medium/High |
| MISSING_BUSINESS_KEY | Thiếu khóa dòng | High |
| DUPLICATE_BUSINESS_KEY | Khóa nghiệp vụ bị trùng | High |
| BUSINESS_RULE_FAILED | Vi phạm quy tắc nghiệp vụ | Theo rule |
| RECONCILIATION_FAILED | Tổng kiểm soát không khớp | High/Critical |
| REFRESH_FAILED | Refresh thất bại | High |

Severity phải dựa trên ảnh hưởng tới báo cáo và quyết định. Không phải mọi cột mới đều Critical; thiếu SKU trong fact giao dịch thường là lỗi chặn.

### 9.2. Trạng thái xử lý

- **Open:** mới phát hiện, chưa có người nhận.
- **Assigned:** đã giao owner.
- **Investigating:** đang xác minh nguyên nhân.
- **Awaiting Source:** chờ Data Owner hoặc hệ thống nguồn.
- **Resolved:** đã sửa và kiểm tra lại.
- **Accepted Exception:** ngoại lệ được phê duyệt có thời hạn và ghi rõ tác động.
- **Closed:** đã xác nhận bằng chứng và đóng xử lý.

Accepted Exception không đồng nghĩa xóa khỏi bảng. Giữ lịch sử để kiểm toán và xem xét khi hết thời hạn.

### 9.3. Phân vai xử lý

| Vai trò | Trách nhiệm |
|---|---|
| Workbook Owner | Chủ sở hữu workbook, phê duyệt thay đổi vận hành |
| Data Owner | Xác nhận cấu trúc, ý nghĩa và nguồn dữ liệu |
| BI Developer/Maintainer | Sửa query, mapping và test |
| Data Steward | Phân loại ngoại lệ, theo dõi chất lượng và evidence |
| Business Owner | Xác nhận tác động KPI và chấp nhận ngoại lệ nghiệp vụ |
| End User | Báo lỗi, xác nhận đầu ra sử dụng được |

Người sửa mapping không nên tự phê duyệt thay đổi ngữ nghĩa của dữ liệu.

### 9.4. Quy trình xử lý một ngoại lệ

1. Ghi exception với BatchID và SourceFile.
2. Phân loại file-level, row-level, business-rule hay reconciliation.
3. Gán Severity và Owner.
4. Xác định tác động tới số dòng, KPI và người dùng.
5. Chọn hành động: sửa nguồn, sửa mapping được duyệt, loại dòng có ghi nhận hoặc chặn publish.
6. Chạy lại query và kiểm tra control totals.
7. Lưu ResolutionNote, người xác nhận và thời điểm.
8. Đóng ngoại lệ sau khi có bằng chứng.

## 10. Reconciliation và trạng thái refresh

### 10.1. Các lớp kiểm soát

Bảng Reconciliation nên có tối thiểu:

- Số file được phát hiện.
- Số file accepted.
- Số file rejected.
- Số dòng nguồn trong file accepted.
- Số dòng clean.
- Số dòng row exception.
- Số khóa duy nhất.
- Tổng Quantity.
- Tổng ExtendedValue hoặc amount.
- Số file và dòng chưa được xử lý.
- BatchID và thời điểm refresh.

### 10.2. Ví dụ đối soát của bộ dữ liệu mẫu

| Chỉ tiêu | Kết quả |
|---|---:|
| Files discovered | 3 |
| Files accepted after schema validation | 2 |
| Files rejected at file level | 1 |
| Rows in accepted files | 7 |
| Rows accepted into clean fact | 6 |
| Row-level exceptions | 1 |
| Accepted Quantity | 10 |
| Accepted ExtendedValue | 980.000 VND |

File tháng 1 bị thiếu SKU nên không nằm trong 7 dòng nguồn của hai file accepted. Dòng A2003 có QuantityRaw là “two” nên nằm trong exception; không nằm trong tổng Quantity và ExtendedValue của fact clean.

### 10.3. Định nghĩa trạng thái batch

Một quy tắc tham khảo:

- **PASS:** tất cả file cần thiết accepted, không có lỗi critical, đối soát đạt.
- **PASS_WITH_EXCEPTIONS:** có lỗi không chặn đã được ghi nhận, phạm vi và tác động rõ, người có thẩm quyền chấp nhận.
- **BLOCKED:** thiếu cột bắt buộc, xung đột alias, lỗi đối soát trọng yếu hoặc không xác định được phạm vi dữ liệu.
- **FAILED:** không thể hoàn thành refresh do lỗi kỹ thuật.
- **NOT_RUN:** chưa thực hiện refresh trong kỳ.

Nếu một file bắt buộc của kỳ bị rejected, không nên báo PASS chỉ vì các file khác đã nạp thành công.

### 10.4. Không che giấu file bị loại

Nếu business policy cho phép tiếp tục với các file còn lại, trạng thái phải là PASS_WITH_EXCEPTIONS hoặc PARTIAL theo định nghĩa nội bộ. Phải hiển thị số file bị loại, kỳ dữ liệu bị thiếu và người chấp nhận rủi ro.

Nếu báo cáo yêu cầu đầy đủ tất cả file theo kỳ, một file bị loại phải chặn publish.

## 11. Hướng dẫn refresh workbook

### 11.1. Trước khi refresh

Người vận hành kiểm tra:

- Đúng workbook version.
- Thư mục nguồn đúng và có quyền đọc.
- File nguồn thuộc đúng kỳ.
- Không có file tạm hoặc file backup trong thư mục input.
- File chưa bị ghi dở hoặc khóa.
- Schema contract hiện hành đã được công bố.
- Tham số kỳ, culture và đường dẫn đúng.

### 11.2. Các bước refresh

1. Mở workbook từ vị trí dùng chung đã được phê duyệt.
2. Kiểm tra Parameters và source folder.
3. Chọn Data → Refresh All.
4. Chờ toàn bộ query hoàn tất.
5. Mở SchemaAudit.
6. Kiểm tra Exceptions.
7. Mở Reconciliation và xác nhận control totals.
8. Xem RefreshStatus và kỳ dữ liệu.
9. Chỉ phát hành nếu trạng thái đạt điều kiện.
10. Lưu workbook hoặc bản snapshot theo quy tắc quản lý phiên bản.

### 11.3. Ghi nhận lần refresh

Refresh log nên có:

- BatchID.
- WorkbookVersion.
- ContractVersion.
- StartedAt và CompletedAt.
- User/ServiceAccount.
- SourceFolder.
- FilesDiscovered, AcceptedFiles, RejectedFiles.
- SourceRows, CleanRows, ExceptionRows.
- ReconciliationStatus.
- OverallStatus.
- Notes.

Không lưu mật khẩu hoặc token trong worksheet, query text hay ChangeLog. Dùng cơ chế credentials được nền tảng hỗ trợ.

### 11.4. Refresh không đồng nghĩa publish

Refresh có thể thành công nhưng dữ liệu vẫn ở trạng thái BLOCKED vì thiếu file hoặc sai lệch. Người vận hành phải xem quality status và reconciliation status trước khi gửi báo cáo.

## 12. Runbook khi nguồn đổi cấu trúc

### 12.1. Khi phát hiện schema drift

Thực hiện theo trình tự:

1. Giữ nguyên file nguồn gốc để truy vết.
2. Xem SchemaAudit để biết file, cột thiếu/thừa và alias.
3. Xác định thay đổi xuất hiện ở một file hay toàn bộ nguồn.
4. So sánh với contract version hiện hành.
5. Phân loại: thêm cột, thiếu optional, thiếu required, rename, type change hay format change.
6. Đánh giá tác động tới grain, metric và KPI.
7. Gửi Data Owner xác nhận ý nghĩa và đơn vị.
8. Nếu cần, cập nhật contract, alias map, data dictionary và version.
9. Chạy test với file mới và một số file lịch sử.
10. Đối soát số dòng, số khóa, tổng lượng và giá trị.
11. Ghi ChangeLog và người phê duyệt.
12. Chỉ đưa thay đổi vào workbook production sau khi test đạt.

### 12.2. Bảng quyết định xử lý nhanh

| Thay đổi | Hành động | Có thể tự động? |
|---|---|---|
| Thêm cột không sử dụng | Ghi audit, không đưa vào fact | Có, nếu policy cho phép |
| Thiếu cột optional | Tạo null, ghi cảnh báo | Có, nếu đã duyệt |
| Thiếu cột required | Chặn file | Không tự bỏ qua |
| Đổi tên cột có alias đã duyệt | Rename về tên chuẩn, ghi alias | Có, trong mapping version |
| Đổi tên chưa biết | Chặn và yêu cầu xác nhận | Không |
| Alias và tên chuẩn cùng tồn tại | Chặn để tránh chọn sai | Không |
| Kiểu dữ liệu sai ở một số dòng | Row exception, giữ raw | Có thể cách ly theo rule |
| Kiểu dữ liệu sai toàn file | Chặn file hoặc yêu cầu xác nhận format | Không tự ép |
| Đổi delimiter/encoding | Kiểm tra format và test file | Không tự đoán |
| Thay đổi grain hoặc ngữ nghĩa | Thiết kế lại model và metric | Không |

### 12.3. Test trước khi phát hành thay đổi

Bộ test tối thiểu:

- File đúng schema cũ.
- File có alias mới đã duyệt.
- File có thêm optional column.
- File thiếu optional column.
- File thiếu required column.
- File có cả alias và tên chuẩn.
- File có kiểu dữ liệu sai.
- File rỗng hoặc chỉ có header.
- File có duplicate business key.
- File có header trùng.
- File có delimiter hoặc encoding khác.
- File có ngày hoặc số theo culture khác.

Mỗi test cần kết quả mong đợi rõ: accepted, accepted with warning, row exception hoặc blocked.

## 13. Xử lý các sự cố thường gặp

### 13.1. Refresh báo không tìm thấy cột

- Mở SchemaAudit và xem tên file.
- So sánh ActualColumns với RequiredColumns.
- Kiểm tra alias đã được phê duyệt chưa.
- Không đổi tên cột trong query theo phỏng đoán.
- Nếu thiếu required, yêu cầu nguồn gửi lại hoặc owner phê duyệt phương án.

### 13.2. Refresh thành công nhưng số dòng giảm

- So sánh FilesDiscovered và AcceptedFiles.
- Kiểm tra file nào bị reject.
- So sánh SourceRows, CleanRows và ExceptionRows.
- Kiểm tra filter, duplicate removal và join.
- Xác định dòng mất do loại hợp lệ hay do lỗi query.

### 13.3. Nhiều giá trị null sau refresh

- Kiểm tra cột có bị đổi tên không.
- Kiểm tra kiểu dữ liệu và culture.
- Kiểm tra source file có thiếu optional column không.
- Kiểm tra phép parse và bước Replace Errors.
- Không thay null bằng 0 để làm báo cáo trông đầy đủ.

### 13.4. Tổng số liệu không khớp

- Xác định cùng kỳ, currency, đơn vị và phạm vi.
- Kiểm tra file bị thiếu hoặc lặp.
- Kiểm tra duplicate key và join cardinality.
- Kiểm tra filter và trạng thái giao dịch.
- So sánh tổng theo file, ngày, vùng và khóa nghiệp vụ.
- Ghi nhận variance và người xác nhận.

### 13.5. Workbook chạy chậm hoặc quá lớn

- Không load mọi staging query ra worksheet.
- Loại file ẩn, file tạm và archive khỏi nguồn.
- Chỉ giữ các cột cần thiết sau bước audit.
- Hạn chế các phép biến đổi lặp lại.
- Dùng query staging và function dùng chung.
- Xem xét Data Model hoặc nền tảng xử lý phù hợp khi dữ liệu vượt khả năng workbook.

## 14. Data dictionary, hướng dẫn và ChangeLog

### 14.1. Data dictionary

Mỗi cột đầu ra nên có:

| Trường | Nội dung |
|---|---|
| ColumnName | Tên cột chuẩn |
| BusinessDefinition | Ý nghĩa nghiệp vụ |
| DataType | Kiểu dữ liệu |
| Format/Unit | Định dạng hoặc đơn vị |
| SourceColumn | Cột nguồn |
| Transformation | Quy tắc biến đổi |
| NullPolicy | Cho phép null hay không |
| KeyRole | Primary/business/foreign key |
| Owner | Người xác nhận |
| Sensitivity | Mức phân loại dữ liệu |

### 14.2. README trong workbook

Sheet StartHere nên ghi:

- Tên và mục đích workbook.
- Người dùng và quyết định được hỗ trợ.
- Workbook Owner và Data Owner.
- Vị trí nguồn và quy tắc file name.
- Cách thay đổi Parameters.
- Cách Refresh All.
- Ý nghĩa từng trạng thái.
- Vị trí SchemaAudit, Exceptions và Reconciliation.
- Điều kiện được phép phát hành.
- Hướng dẫn liên hệ và escalation.
- Workbook version và ngày cập nhật.

### 14.3. ChangeLog

| Version | Date | Change | Reason | Approved by | Tested by |
|---|---|---|---|---|---|
| 1.0 | 2026-11-01 | Initial workbook and source contract | First release | BI Owner | BI Developer |
| 1.1 | 2026-12-01 | Map QtySold to Quantity; add optional CampaignCode | Source header update | Data Owner | BI Maintainer |
| 1.2 | Chưa phát hành | Chưa có | — | — | — |

Mỗi thay đổi cần nêu query, mapping hoặc rule bị ảnh hưởng. Không ghi thông tin nhạy cảm hoặc credentials vào lịch sử thay đổi.

## 15. Bảo mật và quyền sở hữu sau bàn giao

### 15.1. Nguồn và workbook

- Đặt workbook tại vị trí dùng chung được tổ chức phê duyệt.
- Dùng đường dẫn nguồn ổn định hoặc tham số do maintainer quản lý.
- Không phụ thuộc Desktop, Downloads hoặc thư mục cá nhân của tác giả.
- Phân quyền đọc/ghi theo vai trò.
- Bảo vệ dữ liệu nhạy cảm theo chính sách.
- Không nhúng password, API key hoặc token trong workbook.

### 15.2. Quyền chỉnh sửa

Phân biệt:

- Người xem báo cáo.
- Người refresh dữ liệu.
- Người sửa query và mapping.
- Người phê duyệt thay đổi schema.
- Người chấp nhận ngoại lệ nghiệp vụ.

Không cấp quyền sửa Power Query cho mọi người dùng chỉ để họ có thể refresh.

### 15.3. Chủ sở hữu sau bàn giao

Bàn giao phải ghi rõ người nhận:

- Workbook Owner.
- Technical Maintainer.
- Data Owner.
- Business Owner.
- Support contact.
- Backup owner khi người chính vắng mặt.

Nếu không có người nhận quyền sở hữu, workbook sẽ trở thành tài sản không được duy trì và dễ hỏng khi nguồn thay đổi.

## 16. Checklist nghiệm thu bàn giao

### 16.1. Workbook

- [ ] Có sheet StartHere và mục đích rõ.
- [ ] Có Parameters và hướng dẫn cấu hình.
- [ ] Query có tên nhất quán.
- [ ] Query dependency được mô tả.
- [ ] Staging không load dư thừa.
- [ ] Bảng clean, exception, schema audit và reconciliation có đầu ra.
- [ ] Không còn đường dẫn cá nhân của tác giả.
- [ ] Workbook mở được trên môi trường người nhận.

### 16.2. Schema và ngoại lệ

- [ ] Contract có required/optional columns.
- [ ] Alias được phê duyệt và version hóa.
- [ ] Kiểm tra schema theo từng file trước Combine.
- [ ] Missing required chặn file.
- [ ] Missing optional được ghi audit.
- [ ] Unexpected columns được ghi nhận.
- [ ] Type conversion errors giữ raw value.
- [ ] Exception có ErrorCode, Severity, Owner và Status.
- [ ] File-level và row-level exception được phân biệt.

### 16.3. Đối soát và vận hành

- [ ] Có số file discovered/accepted/rejected.
- [ ] Có source rows/clean rows/exception rows.
- [ ] Có distinct key và tổng quantity/value.
- [ ] Chênh lệch được giải thích và phê duyệt.
- [ ] Có BatchID và refresh timestamp.
- [ ] Có runbook xử lý schema drift.
- [ ] Có test case cho thay đổi cấu trúc.
- [ ] Có README, Data Dictionary và ChangeLog.
- [ ] Có owner và support path.
- [ ] Người nhận đã thực hiện refresh thử và ký xác nhận.

## 17. Bài tập thực hành

Một nhóm BI bàn giao workbook tổng hợp giao dịch bán hàng hằng tháng. Contract có các cột bắt buộc OrderID, OrderDate, SKU, Quantity và UnitPrice; Region là tùy chọn. Nguồn tháng sau đổi Quantity thành QtySold và thêm CampaignCode. Một file khác thiếu SKU; một dòng có Quantity là chữ “two”.

Dùng dữ liệu mẫu ở mục 2 để thực hiện các bài tập. Không tự giả định alias hoặc thay đổi nghiệp vụ đã được phê duyệt nếu đề bài chưa nêu.

### Bài 1 — Thiết kế cấu trúc workbook

Đề xuất các sheet và query cần có để người nhận có thể refresh, xem dữ liệu sạch, kiểm tra schema, xử lý ngoại lệ và đối soát.

### Bài 2 — Viết schema contract

Phân loại cột required/optional, kiểu dữ liệu, null policy và alias. Nêu ai phải xác nhận QtySold là alias của Quantity.

### Bài 3 — Phân loại schema drift

Với ba file mẫu, xác định file nào accepted, accepted with drift hoặc blocked. Giải thích vì sao file thiếu SKU phải bị chặn ở cấp file.

### Bài 4 — Thiết kế exception register

Tạo các trường cho file-level exception và row-level exception. Ghi ví dụ cho file thiếu SKU và dòng A2003 có QuantityRaw là “two”.

### Bài 5 — Thiết kế refresh reconciliation

Tính số file discovered, accepted, rejected; số dòng nguồn trong file accepted, clean rows, row exceptions, tổng Quantity và ExtendedValue của dữ liệu sạch.

### Bài 6 — Xử lý đổi tên cột

Viết logic hoặc mô tả các bước Power Query để đổi QtySold về Quantity chỉ khi alias đã duyệt. Nêu cách xử lý nếu cùng file có cả QtySold và Quantity.

### Bài 7 — Viết runbook schema drift

Viết ít nhất tám bước từ lúc phát hiện cột thay đổi tới lúc được phép phát hành workbook mới.

### Bài 8 — Lập biên bản bàn giao

Tạo danh sách tài sản, owner, phiên bản workbook/contract, trạng thái refresh, ngoại lệ còn mở, hướng dẫn refresh, support path và điều kiện nghiệm thu.

## 18. Gợi ý tự đối chiếu

### Bài 1

Một cấu trúc phù hợp:

- 00_StartHere.
- 01_Parameters.
- 02_RefreshStatus.
- 03_SalesClean.
- 04_Exceptions.
- 05_SchemaAudit.
- 06_Reconciliation.
- 07_DataDictionary.
- 08_ChangeLog.

Query staging và function có thể để Connection Only. Các query đầu ra cần load vào sheet hoặc Data Model tùy mục đích.

### Bài 2

| Cột | Required? | Kiểu | Alias |
|---|---|---|---|
| OrderID | Có | Text | Không |
| OrderDate | Có | Date | Không |
| SKU | Có | Text | Không |
| Quantity | Có | Number | QtySold nếu Data Owner xác nhận |
| UnitPrice | Có | Decimal/Currency | Không |
| Region | Không | Text | SalesRegion nếu được duyệt |
| CampaignCode | Không | Text | Không |

Data Owner xác nhận ý nghĩa và đơn vị của QtySold. BI Owner/Workbook Owner phê duyệt cập nhật contract và mapping.

### Bài 3

- Sales_2026-11.csv: Accepted theo contract 1.0. Nếu chạy lại theo contract 1.1, CampaignCode bị thiếu là optional-column warning; file vẫn có thể được accepted theo policy.
- Sales_2026-12.csv: Accepted with drift sau khi alias QtySold được duyệt; CampaignCode được ghi nhận là cột mới.
- Sales_2027-01.csv: Blocked vì thiếu SKU bắt buộc.

Thiếu SKU làm mất khả năng định danh sản phẩm và phân tích theo SKU. Không tạo null rồi coi file hợp lệ.

### Bài 4

File-level exception:

| Trường | Giá trị ví dụ |
|---|---|
| ErrorCode | REQUIRED_COLUMN_MISSING |
| SourceFile | Sales_2027-01.csv |
| ColumnName | SKU |
| Severity | Critical |
| ResolutionStatus | Awaiting Source |
| Owner | Sales Data Owner |

Row-level exception:

| Trường | Giá trị ví dụ |
|---|---|
| SourceFile | Sales_2026-12.csv |
| BusinessKey | A2003 |
| ColumnName | QtySold/Quantity |
| RawValue | two |
| ErrorCode | TYPE_CONVERSION_ERROR |
| Severity | High hoặc theo policy |
| ResolutionStatus | Open |
| Owner | Sales Data Steward |

### Bài 5

Hai file có schema được chấp nhận có tổng 7 dòng:

- Files discovered = 3.
- Files accepted = 2.
- Files rejected = 1.
- Rows in accepted files = 7.
- Clean rows = 6.
- Row exceptions = 1.
- Accepted Quantity = 2 + 1 + 3 + 1 + 2 + 1 = 10.
- ExtendedValue = 200.000 + 150.000 + 150.000 + 100.000 + 300.000 + 80.000 = 980.000 VND.

Dòng A2003 không có Quantity số hợp lệ nên không tính vào tổng clean. File tháng 1 không được cộng vào rows của accepted files.

### Bài 6

- Kiểm tra cột thực tế.
- Nếu chỉ có QtySold và chưa có Quantity, đổi tên QtySold thành Quantity.
- Nếu chỉ có Quantity, giữ nguyên.
- Nếu cả hai cùng tồn tại, chặn file hoặc yêu cầu quy tắc hợp nhất được phê duyệt.
- Nếu không có cả hai, chặn do thiếu required.
- Ghi AliasesUsed và MappingVersion trong SchemaAudit.

Không dùng fuzzy matching để tự chọn cột gần giống.

### Bài 7

Một runbook có thể gồm:

1. Giữ file gốc và ghi BatchID.
2. Mở SchemaAudit để xác định file/cột thay đổi.
3. Phân loại drift.
4. Xác nhận ngữ nghĩa, đơn vị và grain với Data Owner.
5. Đánh giá tác động tới KPI và downstream queries.
6. Cập nhật contract và alias map nếu được duyệt.
7. Chạy bộ test schema cũ/mới và file lịch sử.
8. Kiểm tra exceptions và reconciliation.
9. Ghi ChangeLog, người duyệt và version.
10. Phát hành workbook mới sau khi owner nghiệm thu.

### Bài 8

Biên bản cần có:

- Workbook name, version và location.
- Purpose và audience.
- Source systems, source folder và contract version.
- Query inventory và dependency.
- Last refresh, batch status và data period.
- Số file accepted/rejected.
- Exception còn mở, severity và owner.
- Reconciliation results.
- Refresh/runbook instructions.
- Data dictionary và change log.
- Workbook Owner, Technical Maintainer, Data Owner và support contact.
- Xác nhận của người nhận sau lần refresh thử.

**Ghi nhớ:** Bàn giao workbook là bàn giao một quy trình có thể vận hành và truy vết. Hãy kiểm tra từng file theo schema contract trước khi Combine, giữ giá trị thô và ghi lỗi vào exception register, đối soát tổng sau mỗi lần refresh, đồng thời quy định rõ ai được phê duyệt alias và thay đổi nghiệp vụ. Khi nguồn đổi cấu trúc, runbook phải giúp người nhận biết lúc nào có thể tiếp tục, lúc nào cần cách ly file và lúc nào phải chặn phát hành.

