# Thêm tệp tháng mới và chứng minh lần cập nhật thứ hai không nhân số liệu

## 1. Mục tiêu của dự án

Khi báo cáo được cập nhật hằng tháng, người lập thường nhận thêm một tệp dữ liệu mới từ hệ thống bán hàng. Nếu mỗi tháng phải mở file cũ, sao chép dữ liệu mới vào cuối bảng rồi ghép thủ công, quy trình dễ phát sinh thiếu dòng, dán trùng hoặc dùng nhầm phiên bản.

Power Query có thể đọc tất cả tệp tháng trong một thư mục, áp dụng cùng quy tắc làm sạch và hợp nhất thành một bảng kết quả. Khi thêm tệp tháng mới, người dùng chỉ cần đặt file đúng thư mục và Refresh. Mỗi lần Refresh phải tạo ra cùng một kết quả từ cùng một tập file đầu vào.

Trong **BUSINESS_INTELLIGENCE**, hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Dự án bảng tính và Power Query**, tập trung thêm tệp tháng mới và chứng minh lần cập nhật thứ hai không nhân số liệu.

Sau bài học, người học có thể:

1. Chuẩn hóa cấu trúc và quy tắc đặt tên cho các file dữ liệu theo tháng.
2. Dùng Power Query Folder connector để đọc nhiều file cùng schema.
3. Kết hợp các file tháng thành một bảng giao dịch duy nhất.
4. Giữ lại tên file nguồn để truy vết dữ liệu.
5. Thêm tháng mới mà không phải sửa thủ công truy vấn.
6. Phân biệt Refresh có thể lặp lại với thao tác append thủ công gây trùng.
7. Kiểm tra số dòng, khóa duy nhất, số file và tổng doanh thu.
8. Chứng minh lần Refresh thứ hai không làm tăng số dòng hoặc tổng tiền.

## 2. Thiết kế quy trình cập nhật

### 2.1. Cấu trúc thư mục

Ví dụ tổ chức thư mục:

`C:\BI\SalesProject\
    Input\
        Sales_2026-01.csv
        Sales_2026-02.csv
        Sales_2026-03.csv
    Workbook\
        Sales_Report.xlsx
    Archive\
        (các bản lưu theo chính sách)`

Quy tắc quan trọng:

- Chỉ các file nguồn được phép nằm trong thư mục Input.
- Workbook kết quả và file export phải nằm ngoài Input.
- Tên file theo mẫu cố định, ví dụ `Sales_YYYY-MM.csv`.
- Không để bản sao như `Sales_2026-02_copy.csv` hoặc `Sales_2026-02_final2.csv` trong Input.
- Không lưu file tạm, file lock Excel hoặc file tổng hợp đầu ra trong thư mục nguồn.

Power Query Folder.Files có thể đọc cả thư mục con. Nếu chỉ muốn lấy file ở thư mục gốc, hãy lọc Folder Path đúng thư mục Input. Nếu muốn đọc thư mục con theo năm, cần thiết kế quy tắc phân vùng rõ ràng để không đọc cùng một file từ hai đường dẫn.

### 2.2. Luồng dữ liệu

```mermaid
flowchart TD
    A[Monthly source files] --> B[Input folder]
    B --> C[Power Query Folder connector]
    C --> D[Filter and validate files]
    D --> E[Parse and transform each file]
    E --> F[Append all monthly tables]
    F --> G[Combined Sales table]
    G --> H[Control totals and duplicate checks]
    H --> I[PivotTable / Dashboard]
```

Mỗi lần Refresh, truy vấn đọc lại tập file đầu vào hiện có, áp dụng phép biến đổi và nạp lại kết quả vào bảng đích. Trong quy trình chuẩn, nó không lấy bảng kết quả của lần Refresh trước rồi cộng thêm lần nữa.

## 3. Quy ước schema cho các file tháng

### 3.1. Cấu trúc cột

Tất cả file tháng cần có cùng tên cột và ý nghĩa:

| Cột | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| OrderID | Text | Mã giao dịch duy nhất trong bài tập |
| OrderDate | Date/Time | Thời điểm giao dịch |
| Channel | Text | Kênh bán |
| Region | Text | Vùng |
| NetRevenue | Whole Number | Doanh thu thuần, đơn vị VND |

Grain của bộ dữ liệu là **một dòng cho một giao dịch/đơn hàng**. Vì vậy OrderID phải duy nhất trong toàn bộ tập file. Nếu hệ thống thật có nhiều dòng sản phẩm trên một đơn, cần dùng khóa ở grain dòng hàng như OrderID + LineID; không được xem OrderID lặp là lỗi khi đó là thiết kế dữ liệu hợp lệ.

### 3.2. Quy tắc dữ liệu

- Không đổi tên cột giữa các tháng.
- Không thay đổi đơn vị tiền hoặc ý nghĩa NetRevenue mà không có version contract.
- OrderDate phải là ngày giờ hợp lệ, theo timezone đã thống nhất.
- NetRevenue phải là số, không chứa ký hiệu tiền tệ trong giá trị CSV.
- Channel và Region dùng danh mục nhất quán.
- File chỉ chứa một hàng tiêu đề và dữ liệu; không chèn subtotal hoặc ghi chú cuối file.
- Encoding và delimiter phải thống nhất; ví dụ UTF-8 và dấu phẩy.

Nếu nguồn đổi schema, hãy xử lý như một thay đổi dữ liệu có kiểm soát. Không âm thầm đổi tên cột trong một file để truy vấn “chạy được” vì có thể che giấu khác biệt ý nghĩa.

## 4. Bộ dữ liệu thực hành

### 4.1. File tháng 01

Tên file: `Sales_2026-01.csv`

```csv
OrderID,OrderDate,Channel,Region,NetRevenue
S001,2026-01-03 09:15,Online,North,1200000
S002,2026-01-15 14:30,Retail,South,850000
S003,2026-01-31 23:45,Online,South,1450000
S004,2026-01-20 10:00,Retail,North,500000
```

Số dòng dữ liệu: 4. Tổng NetRevenue: **4.000.000 VND**.

### 4.2. File tháng 02 được thêm sau

Tên file: `Sales_2026-02.csv`

```csv
OrderID,OrderDate,Channel,Region,NetRevenue
S005,2026-02-01 00:10,Retail,North,980000
S006,2026-02-12 11:00,Online,North,1600000
S007,2026-02-28 18:20,Retail,South,1100000
```

Số dòng dữ liệu: 3. Tổng NetRevenue: **3.680.000 VND**.

### 4.3. File tháng 03 dùng để mở rộng sau khi kiểm tra

Tên file: `Sales_2026-03.csv`

```csv
OrderID,OrderDate,Channel,Region,NetRevenue
S008,2026-03-01 08:30,Online,North,1750000
S009,2026-03-31 23:59,Retail,South,1050000
```

Số dòng dữ liệu: 2. Tổng NetRevenue: **2.800.000 VND**.

### 4.4. Kết quả tổng hợp kỳ vọng

| Tháng | Số dòng | NetRevenue |
| --- | ---: | ---: |
| 01/2026 | 4 | 4.000.000 |
| 02/2026 | 3 | 3.680.000 |
| 03/2026 | 2 | 2.800.000 |
| **Tổng** | **9** | **10.480.000** |

Các file là những phần dữ liệu tháng độc lập, không lặp OrderID. Số tiền trong file là số nguyên VND.

## 5. Chuẩn bị workbook và thư mục nguồn

1. Tạo thư mục Input và Workbook theo cấu trúc ở phần 2.
2. Đặt file tháng 01 vào Input.
3. Lưu workbook Excel ở Workbook, không lưu trong Input.
4. Mở Excel và chọn Data → Get Data → From File → From Folder.
5. Chọn đúng thư mục Input.
6. Trong cửa sổ preview, kiểm tra danh sách file và tên file.
7. Chọn Combine & Transform Data để mở Power Query Editor.

Nếu workbook được chia sẻ cho nhiều người hoặc chuyển máy, nên đưa đường dẫn thư mục vào một parameter để có thể thay đổi theo môi trường. Không hard-code một đường dẫn cá nhân rồi kỳ vọng workbook chạy được trên mọi máy.

## 6. Kết hợp file bằng Power Query

### 6.1. Dùng Combine Files

Trong Power Query:

1. Kiểm tra chỉ có các file nguồn đúng mẫu tên trong danh sách.
2. Chọn Combine → Combine & Transform Data.
3. Chọn delimiter và encoding phù hợp với CSV.
4. Xác nhận hàng đầu tiên là header.
5. Power Query tạo truy vấn mẫu và hàm chuyển đổi file.
6. Kiểm tra các cột đã mở rộng đúng tên và thứ tự.
7. Giữ cột Source.Name hoặc đổi tên thành SourceFile.

Giữ SourceFile giúp biết một dòng đến từ file tháng nào. Đây là thông tin hữu ích khi điều tra file bị thiếu hoặc có số liệu bất thường.

### 6.2. Chuẩn hóa kiểu dữ liệu

Trong Power Query Editor:

- OrderID → Text.
- OrderDate → Date/Time.
- Channel → Text.
- Region → Text.
- NetRevenue → Whole Number.

Chọn đúng locale khi parse ngày hoặc số nếu file có định dạng theo vùng. CSV mẫu dùng ngày ISO và số nguyên không có dấu phân cách hàng nghìn để giảm mơ hồ.

### 6.3. Kiểm tra schema

Xác nhận:

- Mọi file có đủ năm cột bắt buộc.
- Không có cột bắt buộc bị đổi tên.
- Không có cột cùng tên nhưng khác ý nghĩa.
- Không có dòng header lặp lại ở giữa dữ liệu.
- Không có dòng tổng hoặc dòng ghi chú bị nhập như giao dịch.

Nếu một file tháng thiếu cột hoặc sai kiểu, nên để query báo lỗi hoặc đưa file vào quy trình quarantine/exception. Không âm thầm bỏ file lỗi và vẫn phát hành báo cáo như thể dữ liệu đầy đủ.

## 7. Ví dụ truy vấn M đọc thư mục

Giao diện Combine Files thường tạo ra một số truy vấn phụ như Sample File và Transform File. Có thể dùng giao diện này để tạo truy vấn, hoặc tham khảo mẫu M rút gọn sau. Hãy tạo parameter dạng text tên `pFolder` chứa đường dẫn thư mục Input của máy đang chạy, có dấu gạch chéo ngược ở cuối, ví dụ `C:\BI\SalesProject\Input\`. Điều này giúp so sánh chính xác với giá trị Folder Path do Folder.Files trả về.

```powerquery
let
    Source = Folder.Files(pFolder),
    KeepInputCsv = Table.SelectRows(
        Source,
        each
            [Folder Path] = pFolder
            and Text.Lower([Extension]) = ".csv"
            and Text.StartsWith([Name], "Sales_", Comparer.OrdinalIgnoreCase)
            and Record.FieldOrDefault([Attributes], "Hidden", false) <> true
    ),
    KeepFileInfo = Table.RenameColumns(
        Table.SelectColumns(KeepInputCsv, {"Name", "Content"}),
        {{"Name", "SourceFile"}}
    ),
    ParseEachFile = Table.AddColumn(
        KeepFileInfo,
        "Data",
        each
            let
                Raw = Csv.Document(
                    [Content],
                    [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
                ),
                Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars = true]),
                Typed = Table.TransformColumnTypes(
                    Headers,
                    {
                        {"OrderID", type text},
                        {"OrderDate", type datetime},
                        {"Channel", type text},
                        {"Region", type text},
                        {"NetRevenue", Int64.Type}
                    },
                    "en-US"
                )
            in
                Typed
    ),
    ExpandData = Table.ExpandTableColumn(
        ParseEachFile,
        "Data",
        {"OrderID", "OrderDate", "Channel", "Region", "NetRevenue"},
        {"OrderID", "OrderDate", "Channel", "Region", "NetRevenue"}
    ),
    Result = Table.SelectColumns(
        ExpandData,
        {"SourceFile", "OrderID", "OrderDate", "Channel", "Region", "NetRevenue"}
    )
in
    Result
```

Lưu ý khi áp dụng:

- pFolder phải trỏ đúng thư mục Input, có dấu gạch chéo ngược ở cuối và khớp giá trị Folder Path trả về.
- Mẫu lọc chỉ lấy CSV có tên bắt đầu bằng Sales_ ở thư mục gốc.
- Nếu dùng thư mục con theo năm, cần sửa điều kiện Folder Path có chủ đích.
- Locale "en-US" ở đây dùng cho dữ liệu ngày ISO và số nguyên mẫu; đổi theo định dạng nguồn thực tế nếu cần.
- Truy vấn cố ý không bỏ qua file lỗi. Lỗi schema hoặc parse phải được điều tra trước khi phát hành.
- Đây là mẫu minh họa; truy vấn Combine Files do Excel sinh có thể có tên bước và cấu trúc khác.

## 8. Tải kết quả và tạo báo cáo

### 8.1. Load To

1. Chọn Home → Close & Load To.
2. Chọn Table.
3. Chọn New Worksheet hoặc một vùng đích riêng trong workbook.
4. Đặt tên bảng kết quả, ví dụ `tblSalesCombined`.
5. Không đặt bảng kết quả trong thư mục Input.

Nếu cần dùng cho Data Model, chọn Add this data to the Data Model theo nhu cầu báo cáo. Không tạo thêm một bản CSV kết quả vào thư mục nguồn.

### 8.2. Tạo PivotTable từ kết quả

Từ bảng `tblSalesCombined`:

- Rows: OrderDate, group theo Years và Months.
- Values: Sum of NetRevenue.
- Có thể thêm Channel và Region làm Filter hoặc Slicer.
- Hiển thị số giao dịch bằng Count of OrderID nếu grain đảm bảo một dòng mỗi đơn.

Ghi rõ kỳ dữ liệu, đơn vị VND và thời điểm refresh trên báo cáo.

## 9. Chứng minh Refresh lần thứ hai không nhân dữ liệu

### 9.1. Trạng thái ban đầu

Input chỉ có `Sales_2026-01.csv`. Nạp query lần đầu để tạo trạng thái baseline:

| Kiểm soát | Kết quả |
| --- | ---: |
| Số file nguồn | 1 |
| Số dòng | 4 |
| Số OrderID duy nhất | 4 |
| Số OrderID trùng | 0 |
| Tổng NetRevenue | 4.000.000 VND |

### 9.2. Thêm file tháng 02 và Refresh cập nhật lần 1

Chép `Sales_2026-02.csv` vào Input. Không mở bảng kết quả để dán thêm ba dòng; chỉ thêm file nguồn vào thư mục.

Chọn Data → Refresh All. Kết quả kỳ vọng:

| Kiểm soát | Trước | Sau Refresh 1 |
| --- | ---: | ---: |
| Số file nguồn | 1 | 2 |
| Số dòng | 4 | 7 |
| Số OrderID duy nhất | 4 | 7 |
| Số OrderID trùng | 0 | 0 |
| Tổng NetRevenue | 4.000.000 | 7.680.000 |

Tổng mới = 4.000.000 + 3.680.000 = **7.680.000 VND**.

### 9.3. Refresh cập nhật lần 2 khi không thay đổi file nguồn

Không thêm, xóa hoặc sửa file trong Input. Chọn Data → Refresh All lần nữa.

Kết quả phải giữ nguyên:

| Kiểm soát | Sau Refresh 1 | Sau Refresh 2 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Số file nguồn | 2 | 2 | 0 |
| Số dòng | 7 | 7 | 0 |
| Số OrderID duy nhất | 7 | 7 | 0 |
| Số OrderID trùng | 0 | 0 | 0 |
| Tổng NetRevenue | 7.680.000 | 7.680.000 | 0 |

Đây là bằng chứng rằng cùng một tập file đầu vào tạo cùng một kết quả sau nhiều lần Refresh. Nếu số dòng tăng từ 7 lên 14 hoặc tổng tiền tăng gấp đôi, hãy kiểm tra quy trình đang append kết quả cũ vào chính nó hay thư mục có chứa bản sao file nguồn.

### 9.4. Thêm tháng 03

Chép `Sales_2026-03.csv` vào Input rồi Refresh:

| Tháng | Số dòng | NetRevenue |
| --- | ---: | ---: |
| 01/2026 | 4 | 4.000.000 |
| 02/2026 | 3 | 3.680.000 |
| 03/2026 | 2 | 2.800.000 |
| **Tổng** | **9** | **10.480.000** |

Sau khi Refresh lần nữa mà không đổi file, kết quả vẫn phải là 9 dòng và 10.480.000 VND.

## 10. Kiểm soát trùng lặp và tính đầy đủ

### 10.1. Phân biệt hai loại trùng

**Trùng do nạp lặp:** cùng một file hoặc cùng tập dòng bị đưa vào kết quả hai lần do thiết kế quy trình append sai hoặc file nguồn bị sao chép.

**Trùng trong dữ liệu nghiệp vụ:** hai dòng có cùng khóa hoặc cùng nội dung do hệ thống nguồn gửi lặp, hoặc vì grain thực tế cho phép nhiều dòng cho một đối tượng. Cần kiểm tra khóa và quy tắc nghiệp vụ trước khi kết luận.

Không dùng Remove Duplicates trên toàn bộ dòng một cách máy móc. Nếu hai giao dịch hợp lệ có cùng ngày, kênh, vùng và số tiền, xóa một dòng có thể làm mất doanh thu thật.

### 10.2. Kiểm tra khóa

Với grain một dòng mỗi OrderID:

- Đếm tổng số dòng.
- Đếm số OrderID khác nhau.
- Liệt kê OrderID có Count lớn hơn 1.
- Kiểm tra nguồn file của các khóa trùng.

Nếu grain là dòng đơn hàng, khóa kiểm tra có thể là OrderID + LineID. Hãy ghi rõ khóa tự nhiên hoặc khóa thay thế trong data contract.

### 10.3. Kiểm tra file nguồn

- Đếm số file được nhận diện.
- Kiểm tra tên file và kỳ tháng.
- Kiểm tra một tháng có nhiều hơn một file chính thức không.
- Đối chiếu tháng trong tên file `Sales_YYYY-MM.csv` với tháng nhỏ nhất/lớn nhất của OrderDate trong file.
- Kiểm tra file trống, file ẩn và file tạm.
- So sánh số dòng và tổng tiền với control total do nguồn cung cấp nếu có.
- Giữ SourceFile để truy ngược bản ghi.

### 10.4. Bảng kiểm soát sau Refresh

| Kiểm soát | Mục đích |
| --- | --- |
| Source file count | Xác nhận đúng số file đầu vào |
| Row count | Phát hiện thiếu hoặc tăng bất thường số dòng |
| Distinct key count | Kiểm tra khóa ở đúng grain |
| Duplicate key count | Phát hiện khóa lặp cần điều tra |
| NetRevenue sum | Đối chiếu tổng giá trị |
| Min/Max OrderDate | Xác nhận kỳ dữ liệu |
| SourceFile distribution | Biết số dòng đến từ từng file |
| Refresh timestamp | Ghi nhận lần cập nhật gần nhất |

Không có một kiểm tra đơn lẻ nào chứng minh dữ liệu đúng hoàn toàn. Cần kết hợp kiểm tra file, schema, khóa, tổng tiền và đối soát nguồn.

## 11. Vì sao Refresh lặp lại không tự nhân số liệu?

Với truy vấn Folder connector chuẩn:

1. Folder connector liệt kê các file thỏa điều kiện.
2. Mỗi file được đọc và biến đổi theo cùng function.
3. Các bảng con được append trong bộ nhớ truy vấn.
4. Kết quả cuối được nạp lại vào vùng output của query.

Do đó, nếu danh sách file và nội dung file không đổi, kết quả cũng không đổi. Đây là tính lặp lại (repeatability/idempotent outcome) của quy trình đọc nguồn.

Điều này không có nghĩa mọi thao tác Power Query đều tự chống trùng. Những thiết kế sau có thể làm tăng dữ liệu:

- Query đọc cả file output đã xuất vào chính thư mục Input.
- Người dùng sao chép cùng một file tháng với tên khác.
- Query lấy bảng kết quả cũ làm nguồn rồi Append thêm toàn bộ dữ liệu mới.
- Có hai file chính thức cho cùng kỳ và cùng giao dịch.
- Một nguồn tháng được đưa vào cả thư mục gốc và thư mục con trong khi Folder.Files đọc đệ quy.
- Dữ liệu nguồn có bản ghi lặp nhưng không có kiểm tra khóa.

Nguyên tắc: nguồn đầu vào phải tách biệt với kết quả đầu ra; truy vấn phải đọc tập file xác định; việc xử lý khóa trùng phải dựa trên grain và quy tắc nghiệp vụ.

## 12. Quy trình cập nhật tháng có thể lặp lại

1. Nhận file từ nguồn được phê duyệt.
2. Kiểm tra tên file, kỳ, schema, encoding và delimiter.
3. Xác nhận không có bản sao của cùng kỳ trong Input.
4. Lưu file vào đúng thư mục nguồn.
5. Mở workbook báo cáo và chọn Refresh All.
6. Kiểm tra trạng thái refresh và lỗi query.
7. Kiểm tra số file, số dòng, khóa duy nhất và khóa trùng.
8. Đối chiếu tổng NetRevenue theo tháng và toàn kỳ.
9. So sánh kết quả với lần refresh trước để giải thích mọi thay đổi.
10. Kiểm tra PivotTable/dashboard và thời điểm dữ liệu.
11. Lưu log cập nhật, người thực hiện và bằng chứng.
12. Chỉ phát hành khi các kiểm soát bắt buộc đạt.

Nếu refresh lỗi giữa chừng, không tự ghép một phần kết quả mới với phần cũ. Hãy xác định query nào thất bại, sửa nguồn hoặc schema, sau đó chạy lại toàn bộ quy trình và kiểm tra lại control totals.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Thêm file nhưng số dòng không tăng | Sai thư mục, tên không khớp filter hoặc query chưa refresh | Kiểm tra Folder Path, filename filter và Refresh All |
| Refresh lần hai số dòng tăng gấp đôi | Query append vào output cũ hoặc file nguồn bị copy | Tách Input/Output, kiểm tra query dependency và danh sách file |
| Tổng tiền tăng nhưng số OrderID không tăng | Một số OrderID bị lặp hoặc grain không được hiểu đúng | Xem duplicate key và SourceFile |
| File tháng mới gây lỗi | Thiếu cột, sai tên header hoặc kiểu dữ liệu | So schema, sửa nguồn hoặc cập nhật contract có kiểm soát |
| File CSV đọc sai ký tự | Encoding không đúng | Xác định encoding nguồn và đặt đúng Encoding |
| Ngày bị đảo tháng/ngày | Locale không phù hợp | Parse theo locale hoặc chuẩn ISO, kiểm tra Min/Max |
| File tháng bị đọc hai lần | Có bản copy hoặc Folder.Files đọc cả thư mục con | Kiểm tra SourceFile, Folder Path và quy tắc đặt tên |
| Dữ liệu cũ còn trên PivotTable | Pivot Cache chưa refresh hoặc query refresh lỗi | Kiểm tra query load status rồi Refresh PivotTable |
| Một tháng thiếu dữ liệu | File trống, lỗi parse hoặc file chưa được gửi | Kiểm tra file count, row count và lịch nhận nguồn |
| Remove Duplicates làm thiếu doanh thu | Dùng sai khóa hoặc xóa bản ghi hợp lệ | Xác định grain và khóa trước khi khử trùng |

## 14. Bài thực hành: cập nhật hai lần và chứng minh không nhân đôi

**Yêu cầu:**

1. Tạo Input và Workbook folder tách biệt.
2. Đặt Sales_2026-01.csv vào Input và tạo query từ Folder.
3. Load kết quả thành bảng tblSalesCombined.
4. Ghi lại source file count, row count, distinct OrderID, duplicate OrderID và tổng NetRevenue.
5. Thêm Sales_2026-02.csv rồi Refresh lần thứ nhất.
6. Ghi lại các control totals và đối chiếu với số kỳ vọng.
7. Không thay đổi bất kỳ file nguồn nào; Refresh lần thứ hai.
8. Chứng minh số file, số dòng, số khóa duy nhất và tổng doanh thu không đổi.
9. Thêm Sales_2026-03.csv rồi Refresh; xác nhận tổng tháng và tổng kỳ.
10. Refresh thêm lần nữa để xác nhận kết quả vẫn ổn định.
11. Tạo một bản sao file tháng 02 với tên khác trong môi trường thử nghiệm; quan sát cách query đọc file và giải thích vì sao cần quy tắc kiểm soát file trùng. Xóa bản thử nghiệm khỏi Input sau khi hoàn tất.

### 14.1. Bảng ghi nhận bằng chứng

| Lần kiểm tra | File nguồn | Số dòng | OrderID duy nhất | OrderID trùng | NetRevenue |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ban đầu | 1 | 4 | 4 | 0 | 4.000.000 |
| Sau thêm Feb, Refresh 1 | 2 | 7 | 7 | 0 | 7.680.000 |
| Refresh 2, không đổi nguồn | 2 | 7 | 7 | 0 | 7.680.000 |
| Sau thêm Mar | 3 | 9 | 9 | 0 | 10.480.000 |
| Refresh tiếp, không đổi nguồn | 3 | 9 | 9 | 0 | 10.480.000 |

### 14.2. Phần tự đối chiếu

- File Jan có 4 giao dịch, tổng **4.000.000 VND**.
- File Feb có 3 giao dịch, tổng **3.680.000 VND**.
- Sau khi thêm Feb: 4 + 3 = **7 dòng**; 4.000.000 + 3.680.000 = **7.680.000 VND**.
- Refresh lần thứ hai không thay đổi nguồn: vẫn **7 dòng**, **7 OrderID duy nhất**, **0 khóa trùng**, **7.680.000 VND**.
- File Mar có 2 giao dịch, tổng **2.800.000 VND**.
- Sau khi thêm Mar: 7 + 2 = **9 dòng**; 7.680.000 + 2.800.000 = **10.480.000 VND**.
- Refresh tiếp theo không đổi nguồn: vẫn **9 dòng**, **9 OrderID duy nhất**, **0 khóa trùng**, **10.480.000 VND**.
- Nếu Refresh 2 làm tăng từ 7 lên 14 dòng, hãy kiểm tra xem query có đọc lại output hoặc có file tháng bị sao chép hay không.

**Ghi nhớ:** Với Power Query Folder connector, hãy coi thư mục nguồn là tập file đầu vào chuẩn và bảng kết quả là output được tạo lại từ tập đó. Không append thủ công output cũ vào chính nó. Sau mỗi lần Refresh, kiểm tra số file, số dòng, khóa ở đúng grain và tổng tiền; cùng một tập file phải tạo cùng một kết quả.
