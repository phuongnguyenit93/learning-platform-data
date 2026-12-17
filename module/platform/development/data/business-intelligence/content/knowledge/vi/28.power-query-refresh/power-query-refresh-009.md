# Thử chạy lại với tệp tháng đã sửa và xác nhận dữ liệu không bị nhân đôi

> **Chương:** Làm mới truy vấn Power Query  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau khi phát hành báo cáo tháng 04, nhóm BI phát hiện một đơn hàng bị ghi sai số tiền. Bộ phận nguồn gửi lại tệp tháng đã sửa. Người vận hành thay file, bấm Refresh và thấy tổng doanh số thay đổi. Nhưng làm thế nào để biết dữ liệu đã được cập nhật đúng mà không thêm lại các giao dịch cũ?

Điểm cần phân biệt là **làm mới truy vấn** và **nạp thêm dữ liệu**. Power Query thường tính lại kết quả từ các nguồn hiện tại khi refresh. Nó không tự nối kết quả mới vào bảng kết quả cũ. Tuy nhiên, nếu thư mục nguồn vẫn chứa cả file gốc lẫn file sửa, bước Folder.Files + Table.Combine sẽ đọc cả hai và có thể đưa cùng một giao dịch vào kết quả hai lần.

Bài học này xây dựng quy trình thử chạy lại sau khi sửa file tháng, gồm hai cách quản lý nguồn: **thay thế snapshot tháng** hoặc **giữ file gốc và nạp bản correction có phiên bản**. Ta xác định grain và khóa nghiệp vụ, chọn bản ghi mới nhất bằng quy tắc rõ ràng, kiểm tra trùng khóa, đối soát KPI và chỉ xác nhận refresh thành công khi số liệu đạt điều kiện.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích refresh của Power Query khác với append dữ liệu vào nguồn như thế nào.
2. Phân biệt thay thế toàn bộ snapshot tháng và nạp tệp correction/delta.
3. Xác định grain và khóa nghiệp vụ trước khi khử trùng.
4. Kiểm tra thư mục nguồn để phát hiện file tháng cũ và file sửa cùng tồn tại.
5. Dùng Revision, PublishedAt và SourceFile để xác định bản ghi được chấp nhận.
6. Dùng Table.Group và Table.Sort để chọn phiên bản mới nhất một cách xác định.
7. Phát hiện bản ghi trùng trong cùng phiên bản và chặn xung đột.
8. Đối soát số dòng, số khóa duy nhất, trạng thái và tổng tiền trước/sau refresh.
9. Kiểm tra lần refresh thứ hai để xác nhận kết quả idempotent.
10. Hiểu các giới hạn khi dùng incremental refresh cho dữ liệu lịch sử đã được sửa.

## 2. Refresh thực sự làm gì?

Power Query lưu các bước biến đổi thành một truy vấn. Khi refresh, truy vấn được đánh giá lại từ nguồn và tạo ra kết quả theo các bước hiện tại.

Trong quy trình Folder.Files:

1. Power Query đọc danh sách file hiện có trong thư mục.
2. Mỗi file được chuyển thành bảng.
3. Table.Combine gộp các bảng từ những file đang được chọn.
4. Các bước lọc, chuẩn hóa, nhóm và tính KPI được chạy lại.
5. Kết quả được tải/cập nhật vào đích theo cấu hình load của query.

Vì vậy:

- Nếu file cũ được thay bằng file mới ở đúng vị trí nguồn và truy vấn chỉ đọc file đó, lần refresh sau sẽ tính từ nội dung mới.
- Nếu file cũ vẫn nằm trong thư mục và file sửa được thêm thành một file khác, Folder.Files có thể đọc cả hai.
- Nếu người dùng tự copy các dòng từ file sửa vào bảng nguồn rồi vẫn để query đọc cả hai bản, các giao dịch có thể bị lặp.
- Nếu có bước Append Queries, đó là phép gộp các bảng đầu vào trong chính truy vấn; nó không phải thao tác tự động nối kết quả refresh trước vào kết quả refresh sau.

**Refresh không tự chống trùng theo khóa nghiệp vụ.** Quy tắc chống trùng phải nằm trong thiết kế nguồn hoặc các bước M được kiểm soát.

### 2.1. Không dùng bảng kết quả query làm nơi nhập dữ liệu sửa

Bảng được Power Query load ra worksheet hoặc Data Model là kết quả của query. Không nhập tay dòng correction trực tiếp vào bảng kết quả đó rồi kỳ vọng dữ liệu sẽ tồn tại sau refresh. Lần refresh tiếp theo có thể thay thế nội dung được load bằng kết quả query mới.

Hãy sửa file nguồn, bảng correction riêng hoặc bảng nhập dữ liệu được quản lý; sau đó refresh để query tính lại.

## 3. Tình huống: sửa một giao dịch trong tháng 04/2026

Bảng dữ liệu có grain **một dòng cho một đơn hàng**. Khóa nghiệp vụ là OrderID.

File gốc `Sales_2026-04_v1.csv`:

~~~csv
OrderID,OrderDate,Status,Amount,Revision,PublishedAt
O-501,01/04/2026,COMPLETED,1000000,1,2026-05-01T08:00:00
O-502,02/04/2026,COMPLETED,500000,1,2026-05-01T08:00:00
O-503,03/04/2026,PENDING,300000,1,2026-05-01T08:00:00
~~~

Sau khi đối soát, bộ phận nguồn xác nhận O-502 đúng phải là 450.000 VND. File correction `Sales_2026-04_correction_v2.csv`:

~~~csv
OrderID,OrderDate,Status,Amount,Revision,PublishedAt
O-502,02/04/2026,COMPLETED,450000,2,2026-05-03T09:00:00
~~~

File correction là **delta**: chỉ chứa dòng cần sửa, không lặp lại toàn bộ tháng. Revision 2 cao hơn Revision 1 cho O-502.

Kết quả chuẩn cần có:

| OrderID | Status | Amount | Revision được chọn |
|---|---|---:|---:|
| O-501 | COMPLETED | 1.000.000 | 1 |
| O-502 | COMPLETED | 450.000 | 2 |
| O-503 | PENDING | 300.000 | 1 |

Kết quả đối soát:

- Bản ghi thô sau khi gộp hai file: **4 dòng**.
- Khóa OrderID duy nhất sau xử lý: **3**.
- COMPLETED: **2 đơn**.
- PENDING: **1 đơn**.
- Tổng Amount của mọi trạng thái: **1.750.000 VND**.
- Tổng COMPLETED đúng: **1.450.000 VND**.

Nếu cộng trực tiếp các dòng COMPLETED từ hai file mà không xử lý phiên bản, O-502 bị tính cả 500.000 và 450.000; tổng sai thành **1.950.000 VND**, cao hơn **500.000 VND**.

## 4. Xác định grain và khóa trước khi khử trùng

Không thể chọn khóa chỉ dựa vào tên cột. Trước khi dùng Table.Group hoặc Table.Distinct, hãy trả lời: **mỗi dòng trong bảng đại diện cho điều gì?**

| Grain | Khóa có thể dùng | Lưu ý |
|---|---|---|
| Một dòng cho một đơn hàng | OrderID | Phù hợp với dữ liệu mẫu bài này |
| Một dòng cho một dòng hàng | OrderID + LineID | Một OrderID có thể xuất hiện nhiều lần hợp lệ |
| Một dòng cho một lần thanh toán | PaymentID | Một đơn hàng có thể có nhiều lần thanh toán |
| Một dòng cho một sự kiện trạng thái | EventID | Không khử trùng theo OrderID vì một đơn có nhiều sự kiện |

Nếu dữ liệu có nhiều dòng hợp lệ cho cùng OrderID, không nhóm chỉ theo OrderID. Ví dụ bảng chi tiết sản phẩm cần dùng khóa OrderID + LineID. Nếu không, thao tác khử trùng có thể xóa các dòng hàng hợp lệ.

### 4.1. Phân biệt duplicate với correction

- **Duplicate:** cùng một khóa và cùng phiên bản xuất hiện nhiều lần khi hợp đồng dữ liệu chỉ cho phép một dòng.
- **Correction:** cùng khóa nghiệp vụ xuất hiện ở phiên bản khác nhau, có Revision cao hơn và được nguồn xác nhận.
- **Legitimate repeated event:** cùng OrderID nhưng là các sự kiện hoặc dòng hàng khác nhau theo grain đã xác định.

Không xem mọi lần xuất hiện lặp của OrderID là lỗi. Trước hết phải xác định grain và khóa đúng.

## 5. Chọn cách xử lý file tháng đã sửa

Có hai mô hình vận hành phổ biến. Chọn một mô hình rõ ràng cho từng nguồn.

### 5.1. Cách A — thay thế toàn bộ snapshot tháng

Dùng khi file sửa chứa **toàn bộ dữ liệu tháng**:

1. Lưu bản cũ vào thư mục archive nằm ngoài thư mục mà query theo dõi.
2. Đặt file sửa vào đúng vị trí và tên file chuẩn mà query đang đọc.
3. Kiểm tra file mới có cùng kỳ, cùng schema và đủ số dòng.
4. Refresh query.
5. Đối soát số dòng, khóa và KPI với manifest của snapshot mới.

Ví dụ:

`C:\BI\Incoming\Sales_2026-04.csv`

File cũ được thay thế bằng file mới cùng đường dẫn. Khi query đọc thư mục Incoming, chỉ có một snapshot tháng 04 đang hoạt động.

**Lưu ý:** Folder.Files đọc cả thư mục con. Nếu đặt file cũ trong `C:\BI\Incoming\Archive\`, query có thể vẫn đọc file đó. Hãy đặt archive ngoài root được theo dõi hoặc thêm điều kiện loại trừ thư mục archive một cách rõ ràng.

### 5.2. Cách B — giữ file gốc và thêm delta correction

Dùng khi file sửa chỉ chứa các giao dịch thay đổi:

1. Giữ file gốc làm lịch sử.
2. Đặt file correction vào thư mục đầu vào.
3. Mỗi dòng correction phải có khóa nghiệp vụ và Revision cao hơn bản đang có.
4. Gộp các file thành bảng ứng viên.
5. Kiểm tra trùng OrderID + Revision.
6. Chọn phiên bản mới nhất cho từng khóa.
7. Đối soát số khóa duy nhất và KPI sau khi chọn.

Đây là mô hình được dùng trong ví dụ M ở các mục sau.

### 5.3. Không trộn hai mô hình một cách vô ý

Nếu file correction là toàn bộ snapshot nhưng query coi nó là delta, hoặc ngược lại, kết quả có thể bị thiếu hay lặp dữ liệu.

Hợp đồng nguồn cần nói rõ:

- File là full snapshot hay delta?
- Revision được đánh số theo file hay theo từng khóa?
- Một khóa có thể xuất hiện bao nhiêu lần trong cùng Revision?
- Correction thay thế bản cũ hay là một sự kiện bổ sung?
- Khi hai phiên bản có cùng Revision nhưng nội dung khác nhau thì xử lý thế nào?

Nếu nguồn không cung cấp thông tin phiên bản hoặc không xác định được loại file, không tự đoán bản nào đúng. Giữ trạng thái BLOCKED và yêu cầu chủ nguồn xác nhận.

## 6. Chuẩn hóa thư mục và quy ước file

Ví dụ cấu trúc:

~~~text
C:\BI\
  Incoming\
    Sales_2026-04_v1.csv
    Sales_2026-04_correction_v2.csv
  Archive\
    Sales_2026-03_final.csv
~~~

Query chỉ đọc Incoming. Archive nằm ngoài thư mục được theo dõi.

Tên file nên thể hiện:

- Dataset hoặc nguồn: Sales.
- Kỳ nghiệp vụ: 2026-04.
- Vai trò/version: v1, correction_v2 hoặc final_v3.

Không dùng tên chung như `new.csv`, `fixed-final2.csv` hoặc `latest.csv` nếu không có manifest xác định phiên bản. Tên file là metadata hữu ích nhưng không thay thế Revision và khóa nghiệp vụ trong dữ liệu.

## 7. Hàm đọc một file và giữ metadata phiên bản

Tạo Blank Query tên `fnReadSalesFile`:

~~~powerquery
(fileContent as binary, fileName as text, fileFolder as text) as table =>
let
    CsvRows =
        Csv.Document(
            fileContent,
            [
                Delimiter = ",",
                Encoding = 65001,
                QuoteStyle = QuoteStyle.Csv
            ]
        ),

    Promoted =
        Table.PromoteHeaders(
            CsvRows,
            [PromoteAllScalars = true, Culture = "en-US"]
        ),

    RequiredColumns =
        {
            "OrderID",
            "OrderDate",
            "Status",
            "Amount",
            "Revision",
            "PublishedAt"
        },

    MissingColumns =
        List.Difference(
            RequiredColumns,
            Table.ColumnNames(Promoted)
        ),

    Checked =
        if List.IsEmpty(MissingColumns) then
            Promoted
        else
            error Error.Record(
                "Schema.Error",
                "Tệp tháng thiếu cột bắt buộc.",
                [
                    File = fileName,
                    MissingColumns = MissingColumns
                ]
            ),

    Typed =
        Table.TransformColumns(
            Checked,
            {
                {
                    "OrderID",
                    each if _ = null then null else Text.Trim(Text.From(_)),
                    type nullable text
                },
                {
                    "OrderDate",
                    each
                        if _ = null then
                            null
                        else
                            Date.FromText(
                                Text.From(_),
                                [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                            ),
                    type nullable date
                },
                {
                    "Status",
                    each
                        if _ = null then
                            null
                        else
                            Text.Upper(Text.Trim(Text.From(_))),
                    type nullable text
                },
                {
                    "Amount",
                    each
                        if _ = null then
                            null
                        else
                            Number.FromText(Text.Trim(Text.From(_)), "en-US"),
                    type nullable number
                },
                {
                    "Revision",
                    each Int64.From(Number.FromText(Text.From(_), "en-US")),
                    Int64.Type
                },
                {
                    "PublishedAt",
                    each
                        DateTime.FromText(
                            Text.From(_),
                            [
                                Format = "yyyy-MM-dd'T'HH:mm:ss",
                                Culture = "en-US"
                            ]
                        ),
                    type datetime
                }
            },
            null,
            MissingField.Error
        ),

    WithSourceFile =
        Table.AddColumn(
            Typed,
            "SourceFile",
            each fileName,
            type text
        ),

    WithSourcePath =
        Table.AddColumn(
            WithSourceFile,
            "SourcePath",
            each fileFolder & fileName,
            type text
        )
in
    WithSourcePath
~~~

Hàm giữ Revision, PublishedAt, SourceFile và SourcePath cùng dữ liệu giao dịch. Khi cần giải thích vì sao một phiên bản được chọn, người vận hành có thể lần lại file nguồn và thời điểm publish.

Hàm yêu cầu schema có đủ sáu trường. Nếu file sửa thiếu Revision hoặc PublishedAt, query báo lỗi schema thay vì tự gán một phiên bản không có bằng chứng.

## 8. Đọc thư mục và gộp các file tháng

Tạo query `Sales_Candidates`:

~~~powerquery
let
    FolderPath = "C:\BI\Incoming",
    Source = Folder.Files(FolderPath),

    MonthlyCsvFiles =
        Table.SelectRows(
            Source,
            each
                Text.Lower([Extension]) = ".csv"
                and Text.StartsWith([Name], "Sales_2026-04")
                and not Text.StartsWith([Name], "~$")
        ),

    WithRows =
        Table.AddColumn(
            MonthlyCsvFiles,
            "Rows",
            each
                fnReadSalesFile(
                    [Content],
                    [Name],
                    [Folder Path]
                ),
            type table
        ),

    Combined =
        if Table.RowCount(MonthlyCsvFiles) = 0 then
            error Error.Record(
                "Source.Error",
                "Không tìm thấy file tháng 04/2026.",
                FolderPath
            )
        else
            Table.Combine(WithRows[Rows])
in
    Combined
~~~

Kết quả có bốn dòng khi Incoming chứa file gốc ba dòng và correction một dòng. Mỗi dòng giữ SourceFile để biết dữ liệu đến từ file nào.

### 8.1. Kiểm tra danh sách file trước khi refresh

Trước khi chạy, xem danh sách file mà query chọn:

| Tên file | Số dòng | Vai trò |
|---|---:|---|
| Sales_2026-04_v1.csv | 3 | Snapshot gốc |
| Sales_2026-04_correction_v2.csv | 1 | Delta correction |
| **Tổng ứng viên** | **4** | Trước khi chọn phiên bản |

Nếu thấy thêm một file backup hoặc file tạm không thuộc hợp đồng, dừng và điều chỉnh filter. Không dựa vào việc file “trông có vẻ cũ” để bỏ qua nó.

## 9. Kiểm tra khóa và phiên bản trước khi chọn bản mới nhất

Trước khi nhóm dữ liệu, cần kiểm tra:

- OrderID không null và không rỗng.
- Revision là số nguyên dương.
- PublishedAt có giá trị.
- Một OrderID không xuất hiện nhiều hơn một lần trong cùng Revision.

Nếu cùng một khóa và Revision xuất hiện hai lần, không tự chọn một dòng. Có thể file bị đọc lặp, nguồn xuất trùng hoặc hai bản sửa xung đột.

### 9.1. Kiểm tra dữ liệu thiếu metadata

~~~powerquery
let
    Source = Sales_Candidates,

    InvalidRows =
        Table.SelectRows(
            Source,
            each
                if [OrderID] = null then
                    true
                else if Text.Trim([OrderID]) = "" then
                    true
                else if [Revision] = null then
                    true
                else if [Revision] < 1 then
                    true
                else
                    [PublishedAt] = null
        ),

    Checked =
        if Table.RowCount(InvalidRows) > 0 then
            error Error.Record(
                "Version.Error",
                "Có dòng thiếu khóa hoặc metadata phiên bản.",
                Table.ToRecords(Table.FirstN(InvalidRows, 20))
            )
        else
            Source
in
    Checked
~~~

Đặt tên query kết quả là `Sales_Checked`. Nếu có dòng thiếu metadata, lỗi hiển thị một tập ví dụ tối đa 20 dòng để điều tra. Không tự gán Revision = 1 hoặc dùng thời gian refresh hiện tại làm PublishedAt thay cho metadata nguồn.

### 9.2. Phát hiện lặp khóa trong cùng phiên bản

~~~powerquery
let
    Source = Sales_Checked,
    VersionCounts =
        Table.Group(
            Source,
            {"OrderID", "Revision"},
            {
                {
                    "RowsInVersion",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        ),

    DuplicateVersions =
        Table.SelectRows(
            VersionCounts,
            each [RowsInVersion] > 1
        ),

    CheckedVersions =
        if Table.RowCount(DuplicateVersions) > 0 then
            error Error.Record(
                "DuplicateVersion.Error",
                "Một OrderID xuất hiện nhiều lần trong cùng Revision.",
                Table.ToRecords(DuplicateVersions)
            )
        else
            Source
in
    CheckedVersions
~~~

Đặt tên query kết quả là `Sales_UniqueVersions`. Ví dụ này yêu cầu một dòng cho mỗi OrderID + Revision. Nếu dữ liệu ở grain dòng hàng, hãy thay khóa nhóm bằng OrderID + LineID + Revision.

## 10. Chọn phiên bản mới nhất theo khóa

Khi metadata đã hợp lệ và không có khóa phiên bản trùng, nhóm theo OrderID và chọn dòng có Revision cao nhất:

~~~powerquery
let
    Source = Sales_UniqueVersions,

    Grouped =
        Table.Group(
            Source,
            {"OrderID"},
            {
                {
                    "Winner",
                    each
                        let
                            Sorted =
                                Table.Sort(
                                    _,
                                    {{"Revision", Order.Descending}}
                                )
                        in
                            Sorted{0},
                    type record
                }
            }
        ),

    LatestPerOrder =
        Table.ExpandRecordColumn(
            Grouped,
            "Winner",
            {
                "OrderDate",
                "Status",
                "Amount",
                "Revision",
                "PublishedAt",
                "SourceFile",
                "SourcePath"
            },
            {
                "OrderDate",
                "Status",
                "Amount",
                "Revision",
                "PublishedAt",
                "SourceFile",
                "SourcePath"
            }
        )
in
    LatestPerOrder
~~~

Đặt tên query là `Sales_LatestPerOrder`.

Vì query trước đó đã chặn trùng OrderID + Revision, mỗi OrderID có tối đa một dòng cho mỗi Revision. Do đó Revision giảm dần xác định duy nhất bản được chọn. PublishedAt được giữ làm metadata kiểm toán; nó không được dùng để tự ý phân xử hai dòng cùng Revision vì tình huống đó đã bị chặn ở bước trước.

### 10.1. Vì sao không chỉ dùng Table.Distinct?

Ví dụ:

~~~powerquery
Table.Distinct(Sales_Candidates, {"OrderID"})
~~~

không thể diễn đạt quy tắc “chọn phiên bản mới nhất”. Table.Distinct chỉ loại bản ghi trùng theo khóa được nêu; không nên giả định dòng nào sẽ được giữ lại khi có nhiều dòng cùng khóa, nhất là khi query folding hoặc tối ưu hóa có thể thay đổi thứ tự đánh giá.

Nếu muốn chọn bản mới nhất, hãy sắp xếp theo Revision và PublishedAt, kiểm tra trùng trong cùng phiên bản rồi chọn winner rõ ràng như mục 10. Không dùng Table.Distinct làm thay thế cho quy tắc nghiệp vụ.

## 11. Kiểm tra kết quả sau khi chọn phiên bản

Với ví dụ tháng 04:

| OrderID | Amount ở v1 | Amount ở v2 | Winner |
|---|---:|---:|---:|
| O-501 | 1.000.000 | — | 1.000.000 |
| O-502 | 500.000 | 450.000 | **450.000** |
| O-503 | 300.000 | — | 300.000 |

Sau khi chọn winner:

| Chỉ số | Kết quả |
|---|---:|
| Số dòng ứng viên | 4 |
| Số OrderID duy nhất | 3 |
| Số dòng sau chọn phiên bản | 3 |
| COMPLETED | 2 |
| PENDING | 1 |
| Tổng Amount mọi trạng thái | 1.750.000 VND |
| Tổng COMPLETED | **1.450.000 VND** |

Tạo query kiểm tra:

~~~powerquery
let
    Source = Sales_LatestPerOrder,
    RowCount = Table.RowCount(Source),
    UniqueOrderCount =
        List.Count(List.Distinct(Source[OrderID])),
    Completed =
        Table.SelectRows(
            Source,
            each [Status] = "COMPLETED"
        ),
    CompletedCount = Table.RowCount(Completed),
    CompletedAmount =
        if CompletedCount = 0 then
            0
        else
            List.Sum(Completed[Amount]),
    Result =
        #table(
            type table [
                RowCount = Int64.Type,
                UniqueOrderCount = Int64.Type,
                CompletedCount = Int64.Type,
                CompletedAmount = number
            ],
            {
                {
                    RowCount,
                    UniqueOrderCount,
                    CompletedCount,
                    CompletedAmount
                }
            }
        )
in
    Result
~~~

Kết quả phải là 3 dòng, 3 khóa duy nhất, 2 đơn COMPLETED và tổng 1.450.000 VND.

### 11.1. Cổng chất lượng dữ liệu

Trước khi công bố:

- Không còn khóa thiếu.
- Không còn trùng OrderID + Revision.
- Số OrderID duy nhất bằng số dòng sau khi chọn winner.
- Revision được chọn đúng theo metadata.
- Tổng và số dòng khớp manifest hoặc kết quả đối soát đã duyệt.

Nếu một điều kiện không đạt, đặt trạng thái BLOCKED. Không chỉ nhìn tổng tiền: hai giao dịch sai có thể bù trừ và làm tổng tình cờ khớp.

## 12. Trường hợp file sửa là toàn bộ snapshot tháng

Nếu file v2 chứa cả ba đơn, dữ liệu có thể như sau:

~~~csv
OrderID,OrderDate,Status,Amount,Revision,PublishedAt
O-501,01/04/2026,COMPLETED,1000000,2,2026-05-03T09:00:00
O-502,02/04/2026,COMPLETED,450000,2,2026-05-03T09:00:00
O-503,03/04/2026,PENDING,300000,2,2026-05-03T09:00:00
~~~

Nếu cả v1 và v2 cùng được giữ trong Incoming, số dòng ứng viên là 6. Vì v2 là **toàn bộ snapshot**, quy tắc đúng là chọn revision snapshot mới nhất cho cả tháng:

Chỉ dùng cách này khi mọi file được đưa vào Source đều là full snapshot cùng kỳ và Revision là số phiên bản của snapshot. Không trộn file delta correction vào danh sách snapshot; hai loại nguồn cần query hoặc quy tắc hợp nhất riêng.

~~~powerquery
let
    Source = Sales_Candidates,
    LatestSnapshotRevision = List.Max(Source[Revision]),
    LatestSnapshot =
        Table.SelectRows(
            Source,
            each [Revision] = LatestSnapshotRevision
        ),
    KeyCounts =
        Table.Group(
            LatestSnapshot,
            {"OrderID"},
            {
                {
                    "RowsPerOrder",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        ),
    DuplicateKeys =
        Table.SelectRows(
            KeyCounts,
            each [RowsPerOrder] > 1
        ),
    CheckedSnapshot =
        if Table.RowCount(DuplicateKeys) > 0 then
            error Error.Record(
                "SnapshotDuplicate.Error",
                "Snapshot mới nhất có OrderID trùng.",
                Table.ToRecords(DuplicateKeys)
            )
        else
            LatestSnapshot
in
    CheckedSnapshot
~~~

Trong ví dụ, v2 có đủ cả ba OrderID và Revision 2 trên mọi dòng; kết quả là 3 dòng, tổng COMPLETED 1.450.000 VND. Không dùng quy tắc latest-per-key của delta nếu full snapshot có thể bỏ hẳn một khóa: khi đó khóa vắng mặt trong v2 sẽ bị giữ lại từ v1. Với full snapshot, chọn toàn bộ revision mới nhất như trên hoặc thay file cũ bằng file mới.

Nếu dùng mô hình thay thế snapshot, file v1 được chuyển ra khỏi Incoming và v2 được đặt thành file đang hoạt động. Khi đó query chỉ đọc 3 dòng của v2. Cả hai cách đều có thể cho kết quả đúng, miễn là hợp đồng nguồn và quy tắc chọn phiên bản nhất quán.

Không vừa thay file trong folder, vừa thêm một bản correction khác cho cùng giao dịch mà không cập nhật Revision. Một lần sửa phải có một bản ghi phiên bản được xác định.

### 12.1. Nếu correction xóa một giao dịch

Quy tắc latest-per-key ở mục 10 giả định correction là **upsert**: bản mới thay thế nội dung cũ của khóa đó. Nếu nguồn cần xóa một giao dịch, delta phải gửi một dòng tombstone có cùng khóa, Revision cao hơn và trường hành động như `RecordAction = "DELETE"`. Sau khi chọn winner, lọc các tombstone ra khỏi bảng hoạt động:

~~~powerquery
let
    Source = Sales_LatestPerOrder,
    ActiveRows =
        Table.SelectRows(
            Source,
            each [RecordAction] <> "DELETE"
        )
in
    ActiveRows
~~~

Muốn dùng đoạn này, phải bổ sung RecordAction vào schema bắt buộc của hàm đọc file và danh sách cột được mở rộng. Nếu nguồn không có tombstone hoặc quy tắc xóa được phê duyệt, không suy luận rằng một khóa biến mất khỏi file delta có nghĩa là giao dịch bị xóa.

### 12.2. Quy tắc phiên bản phải có chủ sở hữu

Revision cần tăng đơn điệu theo từng khóa trong mô hình delta, hoặc theo từng snapshot tháng trong mô hình full snapshot. PublishedAt phải do hệ thống nguồn ghi nhận và dùng một quy ước múi giờ thống nhất. Không dùng thời điểm file được copy vào thư mục hoặc thời điểm query refresh làm phiên bản nghiệp vụ.

Ví dụ M ở mục 7 đọc PublishedAt thành kiểu datetime không kèm timezone và giả định timestamp trong file đã là giờ địa phương thống nhất. Nếu nguồn xuất UTC hoặc nhiều múi giờ, hãy lưu offset/timezone trong schema và chuyển thành datetimezone trước khi so sánh hoặc hiển thị; không bỏ timezone rồi coi hai thời điểm là tương đương.

Nếu Revision bị reset, hai hệ thống cấp số khác nhau hoặc file correction không xác định được thứ tự, cần manifest phiên bản do chủ nguồn quản lý. Không tự chọn bản có timestamp mới nhất của file hệ thống nếu đó không phải quy tắc được duyệt.

## 13. Chạy refresh lại trong Excel và Power BI

### 13.1. Excel

1. Lưu file nguồn đã sửa vào đúng thư mục được query theo dõi.
2. Mở workbook báo cáo.
3. Chọn Data → Queries & Connections để kiểm tra query và trạng thái nguồn.
4. Chọn Data → Refresh All.
5. Chờ các query phụ thuộc hoàn tất; nếu bật background refresh, không đọc kết quả khi refresh vẫn đang chạy.
6. Kiểm tra bảng Sales_Candidates, Sales_LatestPerOrder và bảng kiểm soát.
7. Lưu workbook sau khi đối soát đạt.

Không sửa trực tiếp bảng kết quả query để “thêm” correction. Hãy sửa file nguồn hoặc bảng correction rồi refresh.

### 13.2. Power BI Desktop

1. Đặt file sửa vào thư mục nguồn có thể truy cập.
2. Mở PBIX đúng phiên bản.
3. Chọn Home → Refresh.
4. Kiểm tra trạng thái refresh và các query lỗi trong Power Query Editor.
5. Kiểm tra số dòng, khóa và KPI trong model/report.
6. Chỉ publish phiên bản đã qua kiểm tra.

### 13.3. Power BI Service

Nếu semantic model đọc file từ thư mục nội bộ, gateway và thông tin đăng nhập phải cho phép dịch vụ truy cập đúng vị trí nguồn. Sau khi cập nhật file:

1. Xác nhận gateway online và credentials còn hợp lệ.
2. Chạy refresh semantic model theo quy trình.
3. Xem refresh history để xác nhận lần chạy hoàn tất.
4. Kiểm tra số liệu trong báo cáo đã publish.

Một refresh báo Completed chỉ chứng minh truy vấn chạy xong; nó không chứng minh khóa không trùng hoặc KPI đúng. Cần các kiểm tra chất lượng sau refresh.

## 14. Kiểm tra lần refresh thứ hai: idempotency

Sau khi lần refresh đầu đạt:

1. Không thay đổi file nguồn.
2. Chạy Refresh All/Refresh lần thứ hai.
3. Ghi lại số dòng, số khóa duy nhất và tổng COMPLETED.
4. So sánh với kết quả lần đầu.

Kết quả phải giữ nguyên:

| Chỉ số | Lần 1 | Lần 2 |
|---|---:|---:|
| Dòng ứng viên | 4 | 4 |
| Dòng sau chọn phiên bản | 3 | 3 |
| OrderID duy nhất | 3 | 3 |
| COMPLETED | 2 | 2 |
| Tổng COMPLETED | 1.450.000 | 1.450.000 |

Nếu lần hai tăng thành 7 dòng hoặc tổng tăng lên 1.900.000 VND, có thể quy trình đã nối kết quả vào nguồn, thêm file duplicate hoặc có bước append thủ công. Truy ngược danh sách file và các bước M để tìm nguyên nhân.

## 15. Phát hiện khóa trùng sau khi xử lý

Ngay cả khi đã chọn phiên bản, vẫn nên có một query kiểm tra:

~~~powerquery
let
    Source = Sales_LatestPerOrder,
    Counts =
        Table.Group(
            Source,
            {"OrderID"},
            {
                {
                    "RowCount",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        ),
    Duplicates =
        Table.SelectRows(
            Counts,
            each [RowCount] > 1
        )
in
    Duplicates
~~~

Kết quả phải là bảng rỗng. Nếu có dòng, kiểm tra grain và logic chọn phiên bản trước khi công bố. Đừng xóa các dòng trùng mà chưa hiểu nguyên nhân.

## 16. Incremental refresh và sửa dữ liệu lịch sử

Trong Power BI, incremental refresh giúp chỉ làm mới các phân vùng thuộc khoảng thời gian được cấu hình. Điều này giảm lượng dữ liệu phải xử lý khi bảng lớn.

Tuy nhiên, nếu tháng 04 đã nằm ngoài khoảng thời gian được refresh và nguồn gửi correction cho tháng đó vào tháng 06, một lần incremental refresh thông thường có thể không làm mới phân vùng tháng 04.

Trước khi chạy lại:

- Xác định ngày giao dịch thuộc phân vùng nào.
- Kiểm tra refresh policy đang giữ lại và làm mới bao nhiêu kỳ.
- Xác nhận correction nằm trong khoảng refresh được cấu hình.
- Nếu correction thuộc phân vùng cũ, thực hiện full refresh hoặc quy trình refresh lại phân vùng lịch sử theo khả năng của nền tảng.
- Đối soát sau khi phân vùng được xử lý.

Không giả định rằng mọi lần bấm Refresh đều nạp lại toàn bộ lịch sử. Với Excel Power Query thông thường, refresh query đánh giá nguồn theo cấu hình query; khái niệm partition policy là vấn đề riêng của incremental refresh trong Power BI.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tổng tăng sau khi thêm file sửa | Cả file gốc và file correction cùng được Table.Combine | Dùng revision-aware selection hoặc thay thế snapshot |
| Lần refresh thứ hai lại tăng số dòng | Có bước append vào nguồn hoặc output query bị dùng làm input | Tách nguồn khỏi bảng kết quả; kiểm tra folder filter |
| O-502 vẫn lấy 500.000 | Không có Revision hoặc quy tắc winner sai | Bổ sung version metadata và kiểm tra bản ghi được chọn |
| O-502 bị lặp hai dòng sau Group | Nhóm sai grain hoặc expand lại bảng lồng không đúng | Xác định khóa và kiểm tra OrderID + Revision |
| Bản sửa cùng Revision được chọn tùy ý | Không chặn duplicate version key | Báo lỗi khi OrderID + Revision có hơn một dòng |
| File archive vẫn bị đọc | Archive nằm trong root Folder.Files theo dõi | Chuyển archive ra ngoài root hoặc filter Folder Path |
| Refresh báo lỗi schema | File mới thiếu cột bắt buộc hoặc tên cột đổi | Kiểm tra hợp đồng schema trước khi load |
| Refresh thành công nhưng KPI sai | Chỉ kiểm tra trạng thái refresh, không đối soát nghiệp vụ | Kiểm tra khóa, số dòng, status, revision và tổng |
| Correction tháng cũ không xuất hiện | Incremental refresh không xử lý partition lịch sử đó | Kiểm tra policy và refresh partition/full refresh |
| Dùng Table.Distinct giữ bản cũ | Không có quy tắc chọn winner rõ ràng | Sort theo Revision, group theo khóa và lấy bản mới nhất |
| Một OrderID có nhiều dòng hợp lệ | Grain thực tế là order line/event | Dùng khóa ghép đúng grain, không khử trùng theo OrderID |

## 18. Tiêu chí chấp nhận có thể kiểm thử

Dùng dữ liệu tháng 04/2026 ở mục 3 và truy vấn ở mục 7–15:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Đọc file gốc v1 | Có 3 dòng, 3 OrderID |
| **AC-02** | Đọc file correction delta v2 | Có 1 dòng O-502, Revision 2 |
| **AC-03** | Gộp hai file | Có 4 dòng ứng viên |
| **AC-04** | Chọn bản mới nhất theo OrderID | Còn 3 dòng |
| **AC-05** | Kiểm tra O-502 | Amount = 450.000, Revision = 2 |
| **AC-06** | Kiểm tra O-501 và O-503 | Giữ bản Revision 1 vì không có correction mới |
| **AC-07** | Đếm khóa sau chọn winner | 3 dòng, 3 OrderID duy nhất |
| **AC-08** | Tính COMPLETED | 2 đơn, tổng 1.450.000 VND |
| **AC-09** | Tính tổng mọi trạng thái | 1.750.000 VND |
| **AC-10** | Cộng trực tiếp hai file không xử lý version | Phát hiện tổng COMPLETED sai 1.950.000 VND |
| **AC-11** | Có hai dòng O-502 cùng Revision 2 | Query báo DuplicateVersion.Error |
| **AC-12** | Thiếu Revision hoặc PublishedAt | Query báo lỗi metadata, không tự gán phiên bản |
| **AC-13** | Có file archive trong thư mục được quét | File bị loại theo filter hoặc chuyển archive ra ngoài root |
| **AC-14** | Thay snapshot tháng bằng file mới cùng tên | Refresh cho 3 dòng và tổng COMPLETED 1.450.000 VND |
| **AC-15** | Refresh lại lần hai không đổi nguồn | Kết quả giữ nguyên 3 dòng và 1.450.000 VND |
| **AC-16** | Một OrderID có nhiều dòng hàng hợp lệ | Kiểm tra grain và dùng khóa ghép thay vì xóa theo OrderID |
| **AC-17** | Correction thuộc partition cũ ngoài incremental refresh window | Phải có kế hoạch refresh partition/full refresh; không công bố khi chưa cập nhật |
| **AC-18** | Kiểm tra sau refresh | Chỉ READY khi khóa, số dòng, revision và KPI đều đạt |
| **AC-19** | Delta cần xóa một giao dịch | Nguồn gửi tombstone có Revision mới; sau khi chọn winner, dòng DELETE bị loại khỏi bảng hoạt động |
| **AC-20** | Full snapshot mới không còn một khóa đã có trong v1 | Chọn toàn bộ snapshot mới nhất hoặc thay thế file; không giữ lại khóa đã biến mất từ v1 |

Với mỗi AC, lưu snapshot nguồn, danh sách file được query đọc, số dòng trước/sau, OrderID, Revision được chọn, tổng kỳ vọng, tổng thực tế và PASS/FAIL. AC-11, AC-12, AC-17 và AC-20 là ca kiểm thử lỗi/ngoại lệ; PASS nghĩa là hệ thống phát hiện và xử lý đúng, không phải bỏ qua lỗi.

## 19. Bài tập độc lập: sửa một phiếu dịch vụ

**Bộ dữ liệu riêng**, không cộng với Sales tháng 04. Nhóm BI nhận file gốc và file correction:

**Service_2026-06_v1.csv**

~~~csv
TicketID,ServiceDate,Status,Fee,Revision,PublishedAt
T-701,01/06/2026,COMPLETED,600000,1,2026-07-01T08:00:00
T-702,02/06/2026,COMPLETED,350000,1,2026-07-01T08:00:00
T-703,03/06/2026,PENDING,200000,1,2026-07-01T08:00:00
~~~

**Service_2026-06_correction_v2.csv**

~~~csv
TicketID,ServiceDate,Status,Fee,Revision,PublishedAt
T-702,02/06/2026,COMPLETED,320000,2,2026-07-03T10:00:00
~~~

**Yêu cầu:**

1. Xác định grain và khóa nghiệp vụ.
2. Gộp hai file và đếm số dòng ứng viên.
3. Chọn bản mới nhất theo TicketID và Revision.
4. Tính số phiếu COMPLETED và tổng Fee sau chọn phiên bản.
5. Tính kết quả sai nếu cộng trực tiếp cả hai file.
6. Chạy refresh lần hai và xác nhận kết quả không thay đổi.
7. Nêu điều kiện để trạng thái báo cáo là READY.

### 19.1. Gợi ý tự đối chiếu

| TicketID | Fee được chọn | Revision |
|---|---:|---:|
| T-701 | 600.000 | 1 |
| T-702 | 320.000 | 2 |
| T-703 | 200.000 | 1 |

Kết quả:

- Dòng ứng viên: **4**.
- Dòng sau chọn phiên bản: **3**.
- TicketID duy nhất: **3**.
- COMPLETED: **2**.
- Tổng Fee mọi trạng thái: **1.120.000 VND**.
- Tổng Fee COMPLETED: **920.000 VND**.
- Nếu cộng trực tiếp hai file, tổng COMPLETED sai là **1.270.000 VND**, cao hơn 350.000 VND.
- Refresh lần hai không đổi nguồn vẫn phải cho 3 dòng và 920.000 VND.

## 20. Checklist trước khi xác nhận refresh thành công

- [ ] Đã xác định đúng grain và khóa nghiệp vụ?
- [ ] Đã xác định file sửa là full snapshot hay correction delta?
- [ ] Nếu thay snapshot, file cũ đã ra khỏi thư mục query theo dõi?
- [ ] Nếu dùng delta, mỗi dòng có Revision và PublishedAt đáng tin cậy?
- [ ] Folder.Files chỉ chọn đúng file tháng, không lấy file tạm hoặc archive ngoài ý muốn?
- [ ] Schema bắt buộc của file mới đã được kiểm tra?
- [ ] Có SourceFile/SourcePath để truy vết bản ghi?
- [ ] Đã kiểm tra khóa trống và duplicate OrderID + Revision?
- [ ] Không dùng Table.Distinct để chọn bản mới nhất một cách ngầm định?
- [ ] Bản winner được chọn bằng quy tắc Revision rõ ràng?
- [ ] Số dòng sau xử lý bằng số khóa duy nhất theo grain?
- [ ] Số dòng, status, tổng tiền và revision được đối soát?
- [ ] Đã chạy refresh lần hai và xác nhận kết quả không tăng?
- [ ] Nếu dùng incremental refresh, correction lịch sử nằm trong partition được làm mới?
- [ ] Đã kiểm tra refresh history/refresh status và các query lỗi?
- [ ] Không nhập tay dữ liệu vào bảng kết quả query?
- [ ] Có snapshot/manifest và log đủ để tái lập quyết định chọn phiên bản?
- [ ] Chỉ chuyển READY sau khi mọi kiểm tra bắt buộc đạt?

**Ghi nhớ:** Refresh tính lại kết quả từ nguồn hiện tại; dữ liệu bị nhân đôi thường xuất hiện khi cả bản gốc và bản sửa cùng được đọc mà không có quy tắc phiên bản. Hãy chọn rõ **thay thế snapshot** hoặc **nạp correction delta**, xác định khóa theo grain, chặn trùng khóa trong cùng Revision và chọn bản mới nhất bằng quy tắc có thể kiểm toán. Chạy refresh lần hai để xác nhận kết quả ổn định; nếu còn chênh lệch chưa giải thích, giữ BLOCKED.

**Tài liệu tham khảo chính thức:**

- [Folder.Files — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/folder-files)
- [Table.Combine — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-combine)
- [Table.Group — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-group)
- [Table.Sort — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-sort)
- [Table.Distinct — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-distinct)
- [Refresh data in Power BI — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data)
- [Configure incremental refresh — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-configure)
- [Refresh data in Excel — Microsoft Support](https://support.microsoft.com/en-us/office/refresh-an-external-data-connection-in-excel-1524175f-777a-48fc-8fc7-c8514b984440)
