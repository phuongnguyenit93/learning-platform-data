# Khử trùng lặp theo quy tắc ưu tiên khi tệp tháng được gửi lại

Cuối tháng, một chi nhánh gửi tệp doanh số tháng 11. Ngày hôm sau, chi nhánh gửi lại tệp cùng kỳ vì đã sửa một số giao dịch. Nếu Power Query chỉ lấy mọi tệp trong thư mục rồi Append, các giao dịch xuất hiện ở cả hai lần gửi sẽ được cộng hai lần. Nếu dùng Remove Duplicates mà không xác định bản nào được ưu tiên, báo cáo có thể giữ nhầm giá trị cũ hoặc loại mất bản điều chỉnh hợp lệ.

Trong chương **Power Query nâng cao** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn xây dựng quy tắc chọn bản ghi có ưu tiên rõ ràng khi tệp tháng được gửi lại. Trước hết phải xác định tệp là **snapshot thay thế toàn bộ** hay **bản trích xuất chồng lấp/tăng dần**. Với snapshot, chọn một phiên bản tệp cho mỗi kỳ trước khi nạp. Với các bản ghi chồng lấp, dùng khóa nghiệp vụ và thứ tự ưu tiên để chọn bản ghi thắng, đồng thời lưu các bản bị thay thế và xung đột để kiểm toán.

> **Nguyên tắc:** Khử trùng lặp không chỉ là xóa các dòng giống nhau. Đây là quyết định dữ liệu: xác định hai dòng có đại diện cùng một sự kiện không, phiên bản nào có thẩm quyền, và khi nào phải dừng để con người xử lý xung đột.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt tệp tháng dạng snapshot với tệp dạng delta/overlapping extract.
2. Xác định khóa nghiệp vụ ở đúng độ hạt, có thể gồm kỳ, chi nhánh và mã giao dịch.
3. Thiết kế thứ tự ưu tiên dựa trên trạng thái phê duyệt, phiên bản, thời điểm xuất và thời điểm tiếp nhận.
4. Phân biệt thời điểm xuất dữ liệu với thời điểm tệp được sao chép hoặc sửa trên filesystem.
5. Dùng Power Query M để gắn metadata nguồn, Append các bản ghi và xếp hạng trong từng nhóm khóa.
6. Chọn một bản ghi thắng theo quy tắc xác định, không dựa vào thứ tự dòng tình cờ.
7. Phát hiện trường hợp cùng mức ưu tiên nhưng payload khác nhau và đưa vào danh sách xung đột.
8. Lưu bản ghi thắng, bản bị thay thế và bản không đủ khóa để đối soát.
9. Kiểm tra số dòng, tổng tiền và lịch sử phiên bản sau khi refresh.

## 2. Trước khi khử trùng lặp: tệp gửi lại thuộc loại nào?

Đây là quyết định quan trọng nhất. Hai tệp cùng tháng có thể có ý nghĩa nghiệp vụ rất khác nhau.

### 2.1. Snapshot — phiên bản mới thay thế toàn bộ phiên bản cũ

Snapshot là ảnh chụp đầy đủ của một kỳ tại một thời điểm. Khi chi nhánh gửi lại snapshot tháng 11 phiên bản 2, tệp mới đại diện cho **toàn bộ trạng thái đúng của tháng 11**. Một giao dịch có trong phiên bản 1 nhưng không còn trong phiên bản 2 có thể đã bị hủy hoặc điều chỉnh và phải biến mất khỏi kết quả kỳ.

Với snapshot:

1. Chọn đúng một tệp được phê duyệt cho mỗi PeriodKey.
2. Chỉ nạp nội dung của tệp thắng.
3. Không Append các snapshot cũ của cùng kỳ rồi khử trùng lặp theo TransactionID, vì cách đó có thể giữ lại giao dịch đã bị xóa khỏi snapshot mới.

### 2.2. Delta hoặc overlapping extract — các tệp có phần dữ liệu giao nhau

Một số nguồn gửi các lô dữ liệu tăng dần, hoặc gửi lại một phần giao dịch để sửa các bản ghi đã có. Các tệp không nhất thiết chứa toàn bộ tháng.

Với delta/overlapping extract:

1. Append các bản ghi từ những tệp được phép tiếp nhận.
2. Xác định khóa nghiệp vụ của một sự kiện.
3. Xếp hạng các bản ghi cùng khóa theo quy tắc ưu tiên.
4. Chọn bản thắng và giữ các bản còn lại trong audit.
5. Nếu có bản ghi xóa/hủy, nguồn phải gửi tombstone hoặc trạng thái hủy rõ ràng; không thể suy ra giao dịch đã bị xóa chỉ vì nó vắng mặt trong một delta.

### 2.3. Bảng quyết định

| Đặc điểm nguồn | Cách xử lý |
|---|---|
| Mỗi tệp là toàn bộ dữ liệu của tháng; bản mới thay thế bản cũ | Chọn một snapshot được phê duyệt cho mỗi tháng trước khi nạp. |
| Mỗi tệp là một lô tăng dần; các lô có thể lặp một giao dịch | Append rồi khử trùng lặp theo khóa nghiệp vụ và ưu tiên bản ghi. |
| Bản mới chỉ chứa các giao dịch sửa đổi | Append lịch sử và chọn phiên bản mới nhất theo khóa; cần quy tắc xử lý tombstone. |
| Không biết tệp là snapshot hay delta | Dừng thiết kế dedup và xác nhận hợp đồng dữ liệu với chủ nguồn. |

**Không dùng một thuật toán row-level dedup để thay thế việc chọn snapshot.** Bài học sẽ trình bày cả hai cách, trong đó phần xếp hạng bản ghi áp dụng khi nguồn có semantics chồng lấp/tăng dần.

## 3. Bộ dữ liệu thực hành và khóa nghiệp vụ

Giả sử một hệ thống bán hàng nhận dữ liệu từ hai chi nhánh. Mỗi dòng đại diện cho **một giao dịch bán hàng**. Mỗi file có Excel Table tên **tblSales** với các cột BranchID, TransactionID, TransactionDate, NetSalesVND và Status.

### 3.1. Metadata của hai lần gửi

Metadata được quản lý trong Excel Table tên **tblFileManifest**. Mỗi dòng mô tả một lần nhận tệp:

| FileName | PeriodKey | VersionNo | ExportedAt | ReceivedAt | IsApproved |
|---|---|---:|---|---|---|
| Sales_2026-11_v1.xlsx | 2026-11 | 1 | 01/12/2026 08:00 | 01/12/2026 08:10 | TRUE |
| Sales_2026-11_v2.xlsx | 2026-11 | 2 | 02/12/2026 10:00 | 02/12/2026 10:05 | TRUE |

Quy ước:

- **PeriodKey:** kỳ dữ liệu mà tệp mô tả, không phải ngày nhận tệp.
- **VersionNo:** phiên bản do nguồn cấp hoặc người quản lý dữ liệu xác nhận.
- **ExportedAt:** thời điểm hệ thống nguồn tạo bản trích xuất.
- **ReceivedAt:** thời điểm quy trình tiếp nhận ghi nhận tệp.
- **IsApproved:** chỉ TRUE khi bản gửi đã được chấp nhận theo quy trình kiểm soát.

VersionNo và trạng thái phê duyệt nên đến từ manifest/hệ thống điều phối có thẩm quyền. Không suy luận phiên bản chỉ từ tên file nếu nguồn có thể đổi tên tùy ý.

### 3.2. Nội dung Sales_2026-11_v1.xlsx

| BranchID | TransactionID | TransactionDate | NetSalesVND | Status |
|---|---|---|---:|---|
| HCM | TX001 | 01/11/2026 | 1.000.000 | COMPLETED |
| HCM | TX002 | 02/11/2026 | 500.000 | COMPLETED |
| HCM | TX003 | 03/11/2026 | 800.000 | COMPLETED |
| DANANG | TX004 | 04/11/2026 | 700.000 | COMPLETED |
| **Tổng** | | | **3.000.000** | |

### 3.3. Nội dung Sales_2026-11_v2.xlsx

| BranchID | TransactionID | TransactionDate | NetSalesVND | Status |
|---|---|---|---:|---|
| HCM | TX001 | 01/11/2026 | 1.000.000 | COMPLETED |
| HCM | TX002 | 02/11/2026 | 550.000 | COMPLETED |
| DANANG | TX004 | 04/11/2026 | 700.000 | COMPLETED |
| HCM | TX005 | 05/11/2026 | 300.000 | COMPLETED |
| **Tổng** | | | **2.550.000** | |

TX002 được điều chỉnh từ 500.000 lên 550.000 VND. TX005 là giao dịch mới. TX003 không xuất hiện trong v2.

### 3.4. Khóa nghiệp vụ

Trong phạm vi bài tập, khóa nhận diện một giao dịch là:

**PeriodKey + BranchID + TransactionID**

Lý do:

- TransactionID có thể chỉ duy nhất trong một chi nhánh.
- Một số hệ thống đánh lại mã giao dịch theo kỳ.
- PeriodKey và BranchID giúp tránh gộp nhầm các mã trùng ở phạm vi khác.

Nếu nguồn đảm bảo TransactionID duy nhất toàn hệ thống và xuyên kỳ, có thể dùng TransactionID một mình. Khóa phải theo hợp đồng nguồn, không tự chọn theo cột có vẻ ít trùng nhất.

### 3.5. Số liệu khi Append

Nếu Append hai tệp, có 8 dòng:

| Nguồn | Số dòng | Tổng NetSalesVND |
|---|---:|---:|
| v1 | 4 | 3.000.000 |
| v2 | 4 | 2.550.000 |
| **Sau Append** | **8** | **5.550.000** |

Tổng 5.550.000 VND không phải doanh số đúng: TX001 và TX004 bị lặp, TX002 xuất hiện ở hai phiên bản với số tiền khác nhau.

## 4. Thiết kế quy tắc ưu tiên

Một quy tắc ưu tiên tốt phải trả lời được: **bản ghi nào có thẩm quyền cao hơn, và khi không phân định được thì hệ thống làm gì?**

### 4.1. Thứ tự ưu tiên đề xuất

Đối với các bản ghi đã qua kiểm tra và có cùng khóa nghiệp vụ:

1. Chỉ xét tệp đã được phê duyệt (**IsApproved = TRUE**).
2. **VersionNo giảm dần:** phiên bản lớn hơn được ưu tiên.
3. **ExportedAt giảm dần:** nếu cùng VersionNo, bản xuất sau được ưu tiên.
4. **ReceivedAt giảm dần:** nếu hai trường trên vẫn bằng nhau, ưu tiên bản được hệ thống tiếp nhận sau.
5. **SourceFile tăng dần và SourceRowNo tăng dần:** chỉ làm tie-break kỹ thuật để kết quả lặp lại được khi các trường ưu tiên nghiệp vụ bằng nhau và payload tương đương.

Các trường 1–4 là quy tắc nghiệp vụ. Trường 5 không chứng minh bản ghi đúng hơn; nó chỉ giúp chọn nhất quán khi các bản ghi có cùng nội dung và cùng mức ưu tiên. Nếu cùng mức ưu tiên nhưng payload khác nhau, cần đánh dấu **CONFLICT** để xử lý.

### 4.2. Không dùng Date modified làm nguồn ưu tiên chính

Date modified của filesystem có thể thay đổi khi tệp được sao chép, tải xuống, giải nén hoặc đồng bộ qua cloud. Nó phản ánh metadata của tệp trên nơi lưu trữ, không nhất thiết là thời điểm nguồn nghiệp vụ xuất dữ liệu.

Ưu tiên dùng:

- VersionNo được nguồn cấp.
- ExportedAt do hệ thống xuất dữ liệu ghi.
- ReceivedAt do hệ thống tiếp nhận ghi.

Date modified có thể lưu để điều tra, nhưng không thay thế các trường trên nếu chưa có thỏa thuận dữ liệu.

### 4.3. Quy tắc phải có thứ tự xác định

Không chỉ viết “lấy bản mới nhất”. Cần ghi rõ:

- Mới nhất theo VersionNo hay ExportedAt?
- Chỉ tệp được phê duyệt mới được xét hay mọi tệp đều được xét?
- Nếu cùng VersionNo và ExportedAt, dùng ReceivedAt hay đưa vào review?
- Nếu cùng mức ưu tiên nhưng số tiền khác, chọn bản nào?
- Bản ghi không có khóa có bị xóa không, hay đưa vào quarantine?

Nếu các câu hỏi này chưa được chủ nguồn và chủ KPI xác nhận, không nên tự suy diễn quy tắc.

## 5. Chọn tệp thắng khi nguồn là snapshot

Nếu mỗi tệp chứa **toàn bộ tháng**, chỉ chọn một file cho mỗi PeriodKey. Với manifest ở mục 3, v2 là snapshot được phê duyệt mới nhất.

### 5.1. M code chọn snapshot được phê duyệt

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){
        [Name="tblFileManifest"]
    }[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"FileName", type text},
            {"PeriodKey", type text},
            {"VersionNo", Int64.Type},
            {"ExportedAt", type datetime},
            {"ReceivedAt", type datetime},
            {"IsApproved", type logical}
        }
    ),

    Approved = Table.SelectRows(
        Typed,
        each [IsApproved] = true
    ),

    InvalidMetadata = Table.SelectRows(
        Approved,
        each
            [FileName] = null or [FileName] = ""
            or [PeriodKey] = null or [PeriodKey] = ""
            or [VersionNo] = null
            or [ExportedAt] = null
            or [ReceivedAt] = null
    ),

    CheckedApproved =
        if Table.RowCount(InvalidMetadata) > 0 then
            error Error.Record(
                "Manifest.InvalidMetadata",
                "File được phê duyệt thiếu trường ưu tiên bắt buộc.",
                [FileNames = InvalidMetadata[FileName]]
            )
        else
            Approved,

    GroupedByPeriod = Table.Group(
        CheckedApproved,
        {"PeriodKey"},
        {
            {
                "TopCandidates",
                (PeriodFiles as table) as table =>
                    let
                        SortedFiles = Table.Sort(
                            PeriodFiles,
                            {
                                {"VersionNo", Order.Descending},
                                {"ExportedAt", Order.Descending},
                                {"ReceivedAt", Order.Descending}
                            }
                        ),
                        TopFile = SortedFiles{0}
                    in
                        Table.SelectRows(
                            SortedFiles,
                            each
                                [VersionNo] = TopFile[VersionNo]
                                and [ExportedAt] = TopFile[ExportedAt]
                                and [ReceivedAt] = TopFile[ReceivedAt]
                        ),
                type table
            }
        }
    ),

    TopCandidates =
        if Table.RowCount(GroupedByPeriod) = 0 then
            Table.FirstN(CheckedApproved, 0)
        else
            Table.Combine(GroupedByPeriod[TopCandidates]),

    CandidateCounts = Table.Group(
        TopCandidates,
        {"PeriodKey"},
        {{"CandidateCount", each Table.RowCount(_), Int64.Type}}
    ),

    AmbiguousPeriods = Table.SelectRows(
        CandidateCounts,
        each [CandidateCount] > 1
    ),

    SelectedSnapshots =
        if Table.RowCount(AmbiguousPeriods) > 0 then
            error Error.Record(
                "Manifest.AmbiguousSnapshot",
                "Một kỳ có nhiều file cùng mức ưu tiên cao nhất.",
                [Periods = AmbiguousPeriods[PeriodKey]]
            )
        else
            TopCandidates
in
    SelectedSnapshots
~~~

Đặt tên query là **qSelectedMonthlySnapshots**. Kết quả chỉ có một file cho mỗi kỳ. Nếu hai file có cùng VersionNo, ExportedAt và ReceivedAt cao nhất, query dừng với lỗi AmbiguousSnapshot thay vì tự chọn theo tên file. Sau đó nối danh sách này với Folder.Files và chỉ đọc nội dung của các file được chọn.

### 5.2. Kết quả của ví dụ snapshot

Nếu v2 là snapshot đầy đủ thay thế v1:

- Chọn Sales_2026-11_v2.xlsx.
- TX003 không có trong v2 nên không xuất hiện trong kết quả tháng.
- TX001, TX002, TX004 và TX005 được nạp từ v2.
- Tổng tháng là **2.550.000 VND**.

Nếu Append cả v1 và v2 rồi khử trùng lặp theo khóa, TX003 từ v1 vẫn còn vì không có bản ghi TX003 mới để thay thế. Kết quả sẽ thành 3.350.000 VND, cao hơn snapshot đúng 800.000 VND.

**Đây là lý do phải xác định semantics của tệp trước khi viết dedup.** Với snapshot, chọn file ở cấp kỳ; không dùng row-level dedup để đoán những dòng nào đã bị xóa khỏi phiên bản mới.

## 6. Nạp các bản ghi chồng lấp để khử trùng lặp theo khóa

Phần còn lại giả định v1 và v2 là **các bản trích xuất chồng lấp hoặc delta**: v2 có thể sửa các giao dịch đã xuất hiện trước, thêm giao dịch mới, nhưng sự vắng mặt của một giao dịch trong v2 không mang ý nghĩa xóa. Vì vậy TX003 từ v1 vẫn hợp lệ nếu không có bản ghi điều chỉnh/hủy tương ứng.

### 6.1. Chuẩn bị manifest và thư mục

Tạo Excel Table **tblFileManifest** với các cột:

- FileName
- PeriodKey
- VersionNo
- ExportedAt
- ReceivedAt
- IsApproved

Đặt hai tệp trong một thư mục đầu vào, ví dụ C:\BI\MonthlyIncoming. Trong ví dụ, FileName là duy nhất trong thư mục này. Nếu có thư mục con chứa file trùng tên, hãy dùng full path làm khóa nối giữa manifest và Folder.Files.

### 6.2. Query qAppendedRows

Query sau lấy metadata đã phê duyệt, ghép với file binary, đọc Excel Table tblSales, thêm số dòng nguồn và metadata phiên bản rồi Append:

~~~powerquery
let
    ManifestSource = Excel.CurrentWorkbook(){
        [Name="tblFileManifest"]
    }[Content],

    ManifestTyped = Table.TransformColumnTypes(
        ManifestSource,
        {
            {"FileName", type text},
            {"PeriodKey", type text},
            {"VersionNo", Int64.Type},
            {"ExportedAt", type datetime},
            {"ReceivedAt", type datetime},
            {"IsApproved", type logical}
        }
    ),

    ApprovedRows = Table.SelectRows(
        ManifestTyped,
        each [IsApproved] = true
    ),

    InvalidManifestRows = Table.SelectRows(
        ApprovedRows,
        each
            [FileName] = null or [FileName] = ""
            or [PeriodKey] = null or [PeriodKey] = ""
            or [VersionNo] = null
            or [ExportedAt] = null
            or [ReceivedAt] = null
    ),

    ApprovedManifest =
        if Table.RowCount(InvalidManifestRows) > 0 then
            error Error.Record(
                "Manifest.InvalidMetadata",
                "File được phê duyệt thiếu metadata bắt buộc.",
                [FileNames = InvalidManifestRows[FileName]]
            )
        else
            ApprovedRows,

    FolderSource = Folder.Files("C:\BI\MonthlyIncoming"),

    FileIndex = Table.SelectColumns(
        FolderSource,
        {"Name", "Content"}
    ),

    JoinedFiles = Table.NestedJoin(
        ApprovedManifest,
        {"FileName"},
        FileIndex,
        {"Name"},
        "FileMatch",
        JoinKind.LeftOuter
    ),

    MissingOrAmbiguousFiles = Table.SelectRows(
        JoinedFiles,
        each Table.RowCount([FileMatch]) <> 1
    ),

    CheckedFiles =
        if Table.RowCount(MissingOrAmbiguousFiles) > 0 then
            error Error.Record(
                "Manifest.FileMatch",
                "Có file trong manifest không khớp đúng một tệp trong thư mục.",
                [
                    FileNames = MissingOrAmbiguousFiles[FileName]
                ]
            )
        else
            JoinedFiles,

    ExpandedFiles = Table.ExpandTableColumn(
        CheckedFiles,
        "FileMatch",
        {"Content"},
        {"Content"}
    ),

    AddedRows = Table.AddColumn(
        ExpandedFiles,
        "Rows",
        (FileRow as record) as table =>
            let
                Workbook = Excel.Workbook(
                    FileRow[Content],
                    null,
                    true
                ),

                SourceTable = Workbook{
                    [Item="tblSales", Kind="Table"]
                }[Data],

                RequiredColumns = {
                    "BranchID",
                    "TransactionID",
                    "TransactionDate",
                    "NetSalesVND",
                    "Status"
                },

                MissingColumns = List.Difference(
                    RequiredColumns,
                    Table.ColumnNames(SourceTable)
                ),

                CheckedSource =
                    if List.Count(MissingColumns) > 0 then
                        error Error.Record(
                            "Schema.MissingColumns",
                            "Tệp thiếu cột giao dịch bắt buộc.",
                            [
                                FileName = FileRow[FileName],
                                MissingColumns = MissingColumns
                            ]
                        )
                    else
                        Table.TransformColumnTypes(
                            Table.SelectColumns(
                                SourceTable,
                                RequiredColumns
                            ),
                            {
                                {"BranchID", type text},
                                {"TransactionID", type text},
                                {"TransactionDate", type date},
                                {"NetSalesVND", Currency.Type},
                                {"Status", type text}
                            },
                            "vi-VN"
                        ),

                IndexedRows = Table.AddIndexColumn(
                    CheckedSource,
                    "SourceRowNo",
                    1,
                    1,
                    Int64.Type
                ),

                AddPeriod = Table.AddColumn(
                    IndexedRows,
                    "PeriodKey",
                    each FileRow[PeriodKey],
                    type text
                ),

                AddVersion = Table.AddColumn(
                    AddPeriod,
                    "VersionNo",
                    each FileRow[VersionNo],
                    Int64.Type
                ),

                AddExportedAt = Table.AddColumn(
                    AddVersion,
                    "ExportedAt",
                    each FileRow[ExportedAt],
                    type datetime
                ),

                AddReceivedAt = Table.AddColumn(
                    AddExportedAt,
                    "ReceivedAt",
                    each FileRow[ReceivedAt],
                    type datetime
                ),

                AddSourceFile = Table.AddColumn(
                    AddReceivedAt,
                    "SourceFile",
                    each FileRow[FileName],
                    type text
                )
            in
                AddSourceFile,
        type table
    ),

    Appended =
        if Table.RowCount(AddedRows) = 0 then
            error Error.Record(
                "Manifest.NoApprovedFiles",
                "Không có file được phê duyệt để nạp.",
                null
            )
        else
            Table.Combine(AddedRows[Rows])
in
    Appended
~~~

Đặt tên query **qAppendedRows**. Query này tạo một bảng chung có dữ liệu giao dịch và các trường ưu tiên. SourceRowNo giúp truy lại vị trí dòng trong từng tệp.

### 6.3. Kiểm tra khóa trước khi xếp hạng

Khóa mẫu gồm PeriodKey, BranchID và TransactionID. Các dòng thiếu một phần khóa không được đưa vào nhóm dedup vì có thể bị gộp nhầm:

~~~powerquery
let
    Source = qAppendedRows,

    InvalidKeys = Table.SelectRows(
        Source,
        each
            (if [PeriodKey] = null then true else Text.Trim([PeriodKey]) = "")
            or (if [BranchID] = null then true else Text.Trim([BranchID]) = "")
            or (if [TransactionID] = null then true else Text.Trim([TransactionID]) = "")
    )
in
    InvalidKeys
~~~

Đặt tên **qInvalidKeys** và giữ riêng để xử lý. Query dùng cho dedup chỉ nhận dòng có khóa đầy đủ. Không thay khóa rỗng bằng chuỗi UNKNOWN: tất cả dòng thiếu khóa khi đó sẽ bị gom vào cùng một nhóm giả.

### 6.4. Chuẩn hóa khóa trước khi Group By

Khoảng trắng thừa có thể khiến cùng một khóa bị hiểu thành hai giá trị khác nhau, ví dụ HCM và HCM␠. Tạo query **qNormalizedRows**:

~~~powerquery
let
    Source = qAppendedRows,
    NormalizedKeys = Table.TransformColumns(
        Source,
        {
            {
                "PeriodKey",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            },
            {
                "BranchID",
                each if _ = null then null else Text.Upper(Text.Trim(_)),
                type nullable text
            },
            {
                "TransactionID",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    )
in
    NormalizedKeys
~~~

Trong ví dụ, mã chi nhánh không phân biệt hoa/thường nên được chuẩn hóa chữ hoa. TransactionID chỉ được trim; không tự đổi hoa/thường nếu hợp đồng nguồn coi mã này phân biệt chữ hoa/thường. Dùng qNormalizedRows làm nguồn cho qPriorityConflicts và qDedupAudit; vẫn giữ qInvalidKeys từ qAppendedRows để kiểm tra các khóa thiếu hoặc chỉ có khoảng trắng.

## 7. Xếp hạng bản ghi và chọn bản thắng

### 7.1. Thứ tự sắp xếp trong mỗi nhóm khóa

Trong ví dụ delta/overlapping:

| Thứ tự | Trường | Hướng | Ý nghĩa |
|---:|---|---|---|
| 1 | VersionNo | Giảm dần | Phiên bản lớn hơn thắng. |
| 2 | ExportedAt | Giảm dần | Nếu cùng version, bản xuất sau thắng. |
| 3 | ReceivedAt | Giảm dần | Nếu vẫn bằng nhau, bản nhận sau thắng. |
| 4 | SourceFile | Tăng dần | Tie-break kỹ thuật có thể lặp lại. |
| 5 | SourceRowNo | Tăng dần | Phân biệt dòng trong cùng tệp. |

Các trường 4–5 chỉ được dùng để chọn ổn định giữa những bản có cùng ưu tiên nghiệp vụ và payload tương đương. Nếu cùng VersionNo, ExportedAt và ReceivedAt nhưng các trường nghiệp vụ như NetSalesVND hoặc Status khác nhau, phải tạo xung đột thay vì tự chọn theo tên file.

### 7.2. Tìm các bản ghi cùng mức ưu tiên cao nhất có payload mâu thuẫn

Query **qPriorityConflicts** tìm những khóa có nhiều payload khác nhau ở cùng mức ưu tiên nghiệp vụ cao nhất:

~~~powerquery
let
    Source = qNormalizedRows,

    ValidKeys = Table.SelectRows(
        Source,
        each
            [PeriodKey] <> null and Text.Trim([PeriodKey]) <> ""
            and [BranchID] <> null and Text.Trim([BranchID]) <> ""
            and [TransactionID] <> null and Text.Trim([TransactionID]) <> ""
    ),

    TopCandidatesByKey = Table.Group(
        ValidKeys,
        {"PeriodKey", "BranchID", "TransactionID"},
        {
            {
                "TopCandidates",
                (Candidates as table) as table =>
                    let
                        PrimarySort = Table.Sort(
                            Candidates,
                            {
                                {"VersionNo", Order.Descending},
                                {"ExportedAt", Order.Descending},
                                {"ReceivedAt", Order.Descending}
                            }
                        ),

                        TopRow = PrimarySort{0},

                        SameTopPriority = Table.SelectRows(
                            PrimarySort,
                            each
                                [VersionNo] = TopRow[VersionNo]
                                and [ExportedAt] = TopRow[ExportedAt]
                                and [ReceivedAt] = TopRow[ReceivedAt]
                        )
                    in
                        SameTopPriority,
                type table
            }
        }
    ),

    TopCandidates =
        if Table.RowCount(TopCandidatesByKey) = 0 then
            Table.FirstN(ValidKeys, 0)
        else
            Table.Combine(TopCandidatesByKey[TopCandidates]),

    ConflictCheck = Table.Group(
        TopCandidates,
        {"PeriodKey", "BranchID", "TransactionID"},
        {
            {
                "PayloadVariants",
                each
                    Table.RowCount(
                        Table.Distinct(
                            Table.SelectColumns(
                                _,
                                {
                                    "TransactionDate",
                                    "NetSalesVND",
                                    "Status"
                                }
                            )
                        )
                    ),
                Int64.Type
            },
            {
                "TopCandidateCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    ),

    Conflicts = Table.SelectRows(
        ConflictCheck,
        each [PayloadVariants] > 1
    )
in
    Conflicts
~~~

Đặt tên **qPriorityConflicts**. Một khóa xuất hiện nhiều lần ở mức ưu tiên cao nhất nhưng có nhiều bộ TransactionDate/NetSalesVND/Status khác nhau được đánh dấu conflict. Các bản ghi này cần được chủ dữ liệu xác nhận; không để tie-break kỹ thuật quyết định số tiền.

### 7.3. Tạo bảng xếp hạng và audit

Query **qDedupAudit** gắn PriorityRank cho mọi dòng cùng khóa. Nó đánh dấu cả nhóm có xung đột ưu tiên cao nhất để không có dòng nào trong nhóm được tự động chọn:

~~~powerquery
let
    Source = qNormalizedRows,

    ValidKeys = Table.SelectRows(
        Source,
        each
            [PeriodKey] <> null and Text.Trim([PeriodKey]) <> ""
            and [BranchID] <> null and Text.Trim([BranchID]) <> ""
            and [TransactionID] <> null and Text.Trim([TransactionID]) <> ""
    ),

    GroupedAndRanked = Table.Group(
        ValidKeys,
        {"PeriodKey", "BranchID", "TransactionID"},
        {
            {
                "RankedRows",
                (Candidates as table) as table =>
                    Table.AddIndexColumn(
                        Table.Sort(
                            Candidates,
                            {
                                {"VersionNo", Order.Descending},
                                {"ExportedAt", Order.Descending},
                                {"ReceivedAt", Order.Descending},
                                {"SourceFile", Order.Ascending},
                                {"SourceRowNo", Order.Ascending}
                            }
                        ),
                        "PriorityRank",
                        1,
                        1,
                        Int64.Type
                    ),
                type table
            }
        }
    ),

    RankedRows =
        if Table.RowCount(GroupedAndRanked) = 0 then
            Table.FirstN(ValidKeys, 0)
        else
            Table.Combine(GroupedAndRanked[RankedRows]),

    ConflictKeys = Table.SelectColumns(
        qPriorityConflicts,
        {"PeriodKey", "BranchID", "TransactionID"}
    ),

    MarkedConflicts = Table.NestedJoin(
        RankedRows,
        {"PeriodKey", "BranchID", "TransactionID"},
        ConflictKeys,
        {"PeriodKey", "BranchID", "TransactionID"},
        "ConflictMatch",
        JoinKind.LeftOuter
    ),

    AddedDecision = Table.AddColumn(
        MarkedConflicts,
        "DedupDecision",
        each
            if Table.RowCount([ConflictMatch]) > 0 then
                "CONFLICT"
            else if [PriorityRank] = 1 then
                "WINNER"
            else
                "SUPERSEDED",
        type text
    ),

    Output = Table.RemoveColumns(
        AddedDecision,
        {"ConflictMatch"}
    )
in
    Output
~~~

Đặt tên **qDedupAudit**. Ý nghĩa:

- **WINNER:** bản ghi đứng đầu theo thứ tự ưu tiên và không có xung đột ở mức ưu tiên cao nhất.
- **SUPERSEDED:** bản cũ hơn, bị thay thế bởi một bản có ưu tiên cao hơn.
- **CONFLICT:** khóa có các payload khác nhau ở cùng mức ưu tiên cao nhất; toàn bộ nhóm được giữ để xử lý.

### 7.4. Tạo bảng kết quả và bảng bản ghi bị loại

Query **qDedupWinners** chỉ giữ bản ghi thắng:

~~~powerquery
let
    Source = qDedupAudit,
    Winners = Table.SelectRows(
        Source,
        each [DedupDecision] = "WINNER"
    ),
    Output = Table.RemoveColumns(
        Winners,
        {"PriorityRank", "DedupDecision"}
    )
in
    Output
~~~

Query **qDedupLosersAndConflicts** giữ các bản ghi cần kiểm tra:

~~~powerquery
let
    Source = qDedupAudit,
    ReviewRows = Table.SelectRows(
        Source,
        each [DedupDecision] <> "WINNER"
    )
in
    ReviewRows
~~~

Không xóa qDedupLosersAndConflicts sau khi tạo kết quả. Đây là bằng chứng cho biết giao dịch nào bị thay thế và giao dịch nào chưa thể tự động quyết định.

## 8. Kết quả thực hành với tệp chồng lấp

Giả sử hai tệp v1 và v2 là các bản trích xuất chồng lấp. Cả hai đều được phê duyệt; v2 có VersionNo = 2 và ExportedAt/ReceivedAt mới hơn.

### 8.1. Kết quả theo từng khóa

| PeriodKey | BranchID | TransactionID | v1 | v2 | Bản thắng |
|---|---|---|---:|---:|---|
| 2026-11 | HCM | TX001 | 1.000.000 | 1.000.000 | v2 |
| 2026-11 | HCM | TX002 | 500.000 | 550.000 | v2 |
| 2026-11 | HCM | TX003 | 800.000 | Không có | v1 |
| 2026-11 | DANANG | TX004 | 700.000 | 700.000 | v2 |
| 2026-11 | HCM | TX005 | Không có | 300.000 | v2 |

TX001 và TX004 có payload giống nhau ở hai file; chọn v2 theo phiên bản cao hơn. TX002 có giá trị điều chỉnh nên v2 thắng. TX003 chỉ xuất hiện ở v1 nên vẫn được giữ trong kịch bản delta/overlapping. TX005 là bản ghi mới.

### 8.2. Tổng tiền sau dedup

| Chỉ số | Giá trị |
|---|---:|
| Số dòng sau Append | 8 |
| Số khóa giao dịch hợp lệ | 5 |
| Số bản ghi thắng | 5 |
| Số bản ghi bị thay thế | 3 |
| Tổng tiền sau Append | 5.550.000 VND |
| Tổng tiền sau dedup | **3.350.000 VND** |

Tính tổng bản thắng:

~~~text
1.000.000 + 550.000 + 800.000 + 700.000 + 300.000
= 3.350.000 VND
~~~

Các bản bị thay thế là TX001 v1, TX002 v1 và TX004 v1. TX003 v1 không bị thay thế vì không có bản cùng khóa ở v2 trong kịch bản delta.

### 8.3. Nếu cùng dữ liệu lại là snapshot

Nếu v2 là snapshot toàn tháng và TX003 vắng mặt nghĩa là giao dịch đã bị loại khỏi kỳ:

- Chọn file v2 ở cấp PeriodKey.
- Chỉ còn TX001, TX002, TX004, TX005.
- Tổng tiền đúng là **2.550.000 VND**.
- Không giữ TX003 từ v1.

Vì vậy, kết quả 3.350.000 VND chỉ đúng với semantics overlapping/delta đã nêu. Không thể lấy con số này áp dụng cho snapshot.

## 9. Kiểm soát các trường hợp xung đột và dữ liệu bất thường

### 9.1. Cùng khóa, cùng ưu tiên, payload giống nhau

Nếu hai dòng có cùng PeriodKey, BranchID, TransactionID, VersionNo, ExportedAt và ReceivedAt, đồng thời TransactionDate, NetSalesVND, Status giống nhau:

- Chúng có thể là cùng một lần gửi bị sao chép.
- qPriorityConflicts không đánh dấu xung đột vì chỉ có một payload variant.
- SourceFile và SourceRowNo làm tie-break kỹ thuật để chọn một dòng ổn định.
- Dòng còn lại được đánh dấu SUPERSEDED trong audit.

### 9.2. Cùng khóa, cùng ưu tiên, payload khác nhau

Ví dụ cùng VersionNo = 2 và cùng ExportedAt/ReceivedAt nhưng một dòng có NetSalesVND = 550.000, dòng kia = 560.000:

- Không có cơ sở để kết luận dòng nào đúng hơn.
- qPriorityConflicts ghi nhận khóa và số payload khác nhau.
- qDedupAudit đánh dấu toàn bộ nhóm CONFLICT.
- qDedupWinners không tự chọn bản ghi cho khóa đó.
- Chủ dữ liệu phải xác nhận bản sửa hợp lệ hoặc phát hành phiên bản mới có metadata rõ ràng.

### 9.3. Khóa null hoặc rỗng

Không thể xác định hai dòng thiếu TransactionID có phải cùng giao dịch hay không. Đưa chúng vào qInvalidKeys hoặc một query quarantine. Không nhóm tất cả khóa rỗng thành một bản ghi.

### 9.4. Giao dịch bị hủy hoặc xóa khỏi nguồn

Trong delta feed, sự vắng mặt của một giao dịch không đồng nghĩa giao dịch đã bị xóa. Nếu nguồn hỗ trợ hủy, cần có bản ghi tombstone hoặc Status = CANCELLED/VOIDED với cùng khóa và phiên bản ưu tiên cao hơn. Quy tắc nghiệp vụ sau đó xác định có giữ dòng hủy trong audit hay loại khỏi metric doanh số.

### 9.5. Một file được gửi lại nhưng VersionNo không tăng

Nếu nguồn gửi lại nội dung điều chỉnh nhưng không tăng VersionNo, quy tắc ưu tiên có thể dựa vào ExportedAt/ReceivedAt. Tuy nhiên, đây là tín hiệu chất lượng metadata. Nên yêu cầu nguồn cấp version mới hoặc có cờ correction rõ ràng, tránh phụ thuộc thời gian tiếp nhận khi có thể có độ trễ truyền tệp.

### 9.6. Hai file có cùng tên

Folder.Files có thể tìm thấy các tệp cùng Name ở các thư mục con. Nếu manifest chỉ ghép bằng FileName, một dòng manifest có thể khớp nhiều tệp. M code ở mục 6 kiểm tra số kết quả phải bằng một và dừng nếu không. Với cấu trúc nhiều thư mục, dùng full path hoặc FileID ổn định làm khóa ghép.

## 10. Lưu ý về Table.Distinct, Sort và Table.Buffer

### 10.1. Remove Duplicates không có nghĩa là giữ bản mới nhất

Table.Distinct hoặc thao tác Remove Duplicates loại các dòng trùng theo cột được chọn. Không nên giả định nó luôn giữ bản đầu tiên sau một Table.Sort: query optimizer và query folding có thể làm thứ tự đánh giá khác với điều người viết mong đợi.

### 10.2. Không dùng Table.Distinct làm bộ chọn ưu tiên duy nhất

Để chọn bản ghi theo nhiều trường ưu tiên, bài học dùng:

- Table.Group để tạo nhóm theo khóa nghiệp vụ.
- Table.Sort bên trong từng nhóm.
- Table.AddIndexColumn để gắn PriorityRank.
- Bảng audit để phân biệt WINNER, SUPERSEDED và CONFLICT.

Cách này thể hiện rõ logic chọn bản thắng và cho phép giữ lại các bản không thắng.

### 10.3. Table.Buffer không thay thế quy tắc nghiệp vụ

Table.Buffer có thể buộc dữ liệu được đọc vào bộ nhớ và trong một số trường hợp giúp ổn định thứ tự của các thao tác tiếp theo. Nhưng:

- Nó không xác định phiên bản nào có thẩm quyền.
- Nó không xử lý xung đột payload.
- Nó không tạo khóa duy nhất ở nguồn.
- Nó có thể tăng bộ nhớ và làm mất query folding ở các bước sau.

Không thêm Table.Buffer chỉ để che một quy tắc sort thiếu trường hoặc một khóa nghiệp vụ chưa rõ.

### 10.4. Bảo đảm thứ tự ưu tiên đầy đủ

Nếu VersionNo, ExportedAt và ReceivedAt đều bằng nhau, SourceFile và SourceRowNo giúp lựa chọn có thể lặp lại. Nhưng hai trường này không phải bằng chứng về độ đúng. Hãy kiểm tra payload trước; nếu khác nhau, đánh dấu conflict. Nếu giống nhau, chọn một bản theo tie-break kỹ thuật và lưu bản còn lại trong audit.

## 11. Hiệu năng và vận hành

### 11.1. Lọc file trước khi đọc binary

Chỉ nạp file có trong manifest và đã được phê duyệt. Lọc file tạm, extension không hợp lệ và kỳ cần xử lý trước khi gọi Excel.Workbook. Điều này giảm số workbook phải đọc.

### 11.2. Không Append toàn bộ lịch sử mỗi lần nếu không cần

Nếu chỉ refresh một kỳ vừa cập nhật, có thể giới hạn manifest vào PeriodKey liên quan. Với kho dữ liệu lớn, cân nhắc lưu kết quả đã chốt theo kỳ và chỉ tái xử lý kỳ có phiên bản mới.

### 11.3. Duy trì audit

Nên lưu hoặc xuất các trường:

- PeriodKey, BranchID, TransactionID.
- VersionNo, ExportedAt, ReceivedAt.
- SourceFile, SourceRowNo.
- PriorityRank, DedupDecision.
- Payload gốc và payload được chọn.

Audit giúp trả lời giao dịch nào đã bị thay thế, bản nào thắng và lý do.

### 11.4. Refresh cần có trạng thái kiểm soát

Không công bố báo cáo nếu:

- Có file được phê duyệt nhưng không tìm thấy trong thư mục.
- Có nhiều file khớp một dòng manifest.
- Có xung đột ưu tiên cao nhất chưa xử lý.
- Có dòng thiếu khóa nghiệp vụ.
- Tổng tiền hoặc số giao dịch sau dedup không đối soát được.

Có thể đưa trạng thái refresh thành READY, REVIEW hoặc FAILED theo số lượng ngoại lệ và quy tắc vận hành.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Append mọi snapshot rồi row-level dedup | Giữ lại dòng cũ đã bị xóa khỏi snapshot mới. | Chọn một snapshot theo PeriodKey trước khi nạp. |
| Không phân biệt snapshot và delta | Kết quả thiếu hoặc thừa giao dịch. | Xác nhận semantics với chủ nguồn. |
| Dùng Remove Duplicates không có sort/rank | Có thể giữ nhầm phiên bản. | Xếp hạng theo quy tắc ưu tiên rõ ràng. |
| Dùng ngày sửa file làm ưu tiên chính | Bản sao file có thể được coi là mới nhất. | Dùng VersionNo/ExportedAt/ReceivedAt có thẩm quyền. |
| Khóa chỉ là TransactionID dù mã lặp theo chi nhánh | Gộp nhầm giao dịch khác nhau. | Dùng khóa ghép đúng phạm vi. |
| Chọn bản mới nhất nhưng bỏ qua IsApproved | Bản chưa phê duyệt có thể thắng. | Lọc trạng thái phê duyệt trước. |
| Cùng mức ưu tiên nhưng payload khác vẫn tự chọn | Báo cáo sai mà không có cảnh báo. | Tạo qPriorityConflicts và dừng nhóm xung đột. |
| Xóa bản bị thay thế | Mất khả năng giải trình. | Giữ qDedupAudit hoặc bảng lịch sử. |
| Xem dòng vắng mặt là giao dịch đã hủy | Có thể giữ/xóa sai doanh số. | Dùng tombstone hoặc trạng thái hủy từ nguồn. |
| Khóa rỗng được nhóm chung | Nhiều giao dịch không rõ ID bị gộp. | Cách ly qInvalidKeys. |
| Không kiểm tra file manifest khớp đúng một tệp | Có thể nạp nhầm hoặc nạp nhiều file. | Kiểm tra match count và dùng full path khi cần. |

## 13. Bài thực hành có đáp án

Một nhóm BI nhận hai file tháng 11 như mục 3. Cả hai file được đánh dấu IsApproved = TRUE. VersionNo lần lượt là 1 và 2; ExportedAt và ReceivedAt của v2 mới hơn. Khóa nghiệp vụ là PeriodKey + BranchID + TransactionID.

**Giả định của bài tập chính:** Hai tệp là overlapping extracts. Sự vắng mặt của TX003 trong v2 không có nghĩa giao dịch bị xóa; nguồn không gửi tombstone cho TX003. Các trường tiền tệ là VND.

### Yêu cầu

1. Giải thích vì sao Append v1 và v2 tạo ra 8 dòng nhưng tổng tiền 5.550.000 VND không phải kết quả đúng.
2. Nêu thứ tự ưu tiên giữa IsApproved, VersionNo, ExportedAt và ReceivedAt.
3. Xác định khóa nghiệp vụ và giải thích vì sao cần BranchID và PeriodKey trong ví dụ.
4. Xác định bản thắng cho TX001, TX002, TX003, TX004 và TX005.
5. Tính số dòng và tổng tiền sau dedup.
6. Nếu cùng khóa, cùng VersionNo, ExportedAt, ReceivedAt nhưng NetSalesVND khác nhau, hệ thống nên làm gì?
7. Nếu hai tệp là snapshot toàn tháng và TX003 bị bỏ khỏi v2, chọn phương pháp nào và tổng tiền đúng là bao nhiêu?
8. Vì sao không nên dùng Date modified hoặc Remove Duplicates đơn lẻ để quyết định bản thắng?

### Đáp án tự đối chiếu

**1. Append:** Hai file có 4 dòng mỗi file nên Append tạo 8 dòng. TX001, TX002 và TX004 xuất hiện ở cả hai phiên bản; tổng cộng hai lần gửi thành 5.550.000 VND, trong đó một phần tiền là bản lặp hoặc bản cũ.

**2. Thứ tự ưu tiên:** Chỉ xét IsApproved = TRUE; sau đó VersionNo giảm dần, ExportedAt giảm dần, ReceivedAt giảm dần. SourceFile và SourceRowNo chỉ làm tie-break kỹ thuật khi payload ở cùng mức ưu tiên nghiệp vụ tương đương.

**3. Khóa:** PeriodKey + BranchID + TransactionID. BranchID phân biệt mã giao dịch giữa chi nhánh; PeriodKey bảo vệ trường hợp nguồn đánh lại mã theo kỳ.

**4. Bản thắng:**

- TX001: v2, giá trị 1.000.000 VND.
- TX002: v2, giá trị điều chỉnh 550.000 VND.
- TX003: v1, giá trị 800.000 VND vì không có bản cùng khóa ở v2 và bài tập là delta/overlapping.
- TX004: v2, giá trị 700.000 VND.
- TX005: v2, giá trị mới 300.000 VND.

**5. Kết quả:** 5 dòng, tổng **3.350.000 VND**.

**6. Cùng ưu tiên nhưng khác payload:** Đánh dấu CONFLICT, không tự chọn theo tên file hoặc thứ tự dòng. Chuyển chủ dữ liệu xác nhận và yêu cầu phát hành phiên bản rõ ràng.

**7. Nếu là snapshot:** Chọn file v2 ở cấp PeriodKey và chỉ nạp bốn dòng trong v2. TX003 không còn trong kết quả. Tổng đúng là **2.550.000 VND**.

**8. Date modified và Remove Duplicates:** Date modified có thể thay đổi do sao chép/đồng bộ, không phản ánh phiên bản nghiệp vụ. Remove Duplicates không tự hiểu thứ tự ưu tiên và không bảo đảm giữ đúng dòng cần chọn.

## 14. Checklist trước khi công bố dữ liệu đã khử trùng lặp

- [ ] Đã xác định file là snapshot, delta hay overlapping extract.
- [ ] Nếu là snapshot, đã chọn một file được phê duyệt cho mỗi PeriodKey trước khi nạp.
- [ ] Nếu là delta/overlapping, đã xác định khóa nghiệp vụ đúng độ hạt.
- [ ] Khóa ghép bao gồm đủ PeriodKey, BranchID hoặc phạm vi nguồn khi cần.
- [ ] IsApproved được lọc trước khi xếp hạng.
- [ ] VersionNo, ExportedAt và ReceivedAt có định nghĩa và nguồn đáng tin cậy.
- [ ] Không dùng Date modified làm ưu tiên chính nếu chưa có thỏa thuận.
- [ ] Các trường sort có thứ tự rõ ràng và tie-break kỹ thuật xác định.
- [ ] Payload cùng mức ưu tiên cao nhất được kiểm tra xung đột.
- [ ] Dòng thiếu khóa được đưa vào quarantine, không nhóm chung.
- [ ] Bản thắng, bản bị thay thế và bản conflict đều có audit.
- [ ] Quy tắc tombstone/trạng thái hủy được xác định cho delta feed.
- [ ] Số dòng trước/sau Append và dedup được đối chiếu.
- [ ] Tổng tiền được tính lại từ bản thắng và đối soát với nguồn có thẩm quyền.
- [ ] File trong manifest khớp đúng một file thực tế.
- [ ] Xung đột hoặc file thiếu chưa xử lý khiến refresh ở trạng thái REVIEW/FAILED.
- [ ] Kết quả snapshot không bị trộn với bản ghi cũ của cùng kỳ.

**Kết luận:** Khử trùng lặp khi tệp tháng được gửi lại cần bắt đầu bằng việc xác định semantics của tệp. Snapshot phải được chọn ở cấp kỳ; delta hoặc bản trích xuất chồng lấp mới được Append rồi xếp hạng theo khóa nghiệp vụ. Quy tắc ưu tiên cần dựa trên phê duyệt, phiên bản và thời điểm nguồn; các bản có cùng ưu tiên nhưng payload khác nhau phải được đưa vào xử lý xung đột. Giữ audit và đối soát số dòng/tổng tiền giúp báo cáo có thể giải trình mỗi lần refresh.
