# Đo tác động của cột có nhiều giá trị khác nhau tới kích thước mô hình

## 1. Vì sao cần quan tâm đến cardinality?

Một mô hình Power BI có thể chứa hàng triệu dòng nhưng vẫn nén tốt nếu nhiều dòng lặp lại một số ít giá trị. Ngược lại, chỉ một vài cột có gần như mỗi dòng một giá trị riêng cũng có thể làm mô hình phình lớn. Số lượng giá trị phân biệt trong một cột được gọi là **cardinality**.

Ví dụ, trong bảng bán hàng một triệu dòng, RegionKey chỉ có 5 giá trị, ChannelKey có 4 giá trị, ProductKey có 1.200 giá trị, CustomerKey có 80.000 giá trị, OrderID có 600.000 giá trị và SalesLineID có một triệu giá trị khác nhau. Các cột cuối có cardinality cao hơn đáng kể.

Trong bộ máy lưu trữ cột VertiPaq của Power BI Import mode, cardinality thường ảnh hưởng đến kích thước dictionary và dữ liệu mã hóa của cột. Tuy nhiên, cardinality không phải yếu tố duy nhất quyết định dung lượng. Kiểu dữ liệu, độ dài chuỗi, phân bố giá trị, thứ tự dữ liệu, encoding và cấu trúc segment cũng ảnh hưởng đến kết quả nén.

Trong chương **Hiệu năng Power BI** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn đo cardinality, đọc chỉ số lưu trữ của VertiPaq, nhận diện cột có chi phí cao và tối ưu có kiểm soát. Mục tiêu là giảm dung lượng mô hình mà vẫn giữ đúng grain, quan hệ, KPI và khả năng truy vết của báo cáo.

Sau bài học, bạn có thể:

- Tính và diễn giải cardinality cùng tỷ lệ cardinality trên số dòng.
- Giải thích dictionary encoding và vì sao cột gần như duy nhất có thể tốn bộ nhớ.
- Phân biệt cardinality của cột với cardinality của relationship.
- Dùng VertiPaq Analyzer để tìm cột chiếm nhiều dung lượng.
- Nhận diện GUID, ID dòng, timestamp chi tiết và text tự do cần xem xét.
- Chọn cách giảm dung lượng phù hợp mà không làm sai số liệu hoặc mất chức năng.
- Đo trước/sau tối ưu và kiểm tra lại kết quả nghiệp vụ.

## 2. Cardinality là gì?

Cardinality của một cột là số lượng giá trị khác nhau trong cột đó. Ví dụ:

| Giá trị trong cột Channel | Số dòng | Cardinality |
|---|---:|---:|
| Online | 400.000 | |
| Store | 350.000 | |
| Partner | 200.000 | |
| Wholesale | 50.000 | **4** |

Mặc dù cột Channel có một triệu dòng, nó chỉ có bốn giá trị phân biệt. Một cột SalesLineID có một triệu mã khác nhau trong một triệu dòng có cardinality bằng một triệu.

### 2.1. Tỷ lệ cardinality

Để so sánh các cột có số dòng khác nhau, có thể dùng tỷ lệ:

\[
\text{Cardinality Ratio} =
\frac{\text{Số giá trị phân biệt}}{\text{Số dòng}}
\]

Ví dụ:

- RegionKey: 5 / 1.000.000 = 0,0005%.
- CustomerKey: 80.000 / 1.000.000 = 8%.
- OrderID: 600.000 / 1.000.000 = 60%.
- SalesLineID: 1.000.000 / 1.000.000 = 100%.

Tỷ lệ gần 100% cho thấy hầu như mỗi dòng mang một giá trị riêng. Đây là dấu hiệu nên điều tra, nhưng không tự động chứng minh cột phải bị xóa. Một khóa duy nhất có thể cần thiết cho drill-through, kiểm toán hoặc nhận diện giao dịch.

### 2.2. Cardinality của cột khác cardinality của relationship

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Cardinality của cột | Số giá trị phân biệt trong một cột | FactSales[CustomerKey] có 80.000 giá trị |
| Cardinality của relationship | Kiểu quan hệ giữa hai bảng | DimCustomer 1 → * FactSales |

Relationship One-to-many mô tả tính duy nhất của khóa ở hai phía và hướng ghép dữ liệu. Nó không nói rằng cột khóa ở fact có ít giá trị phân biệt. FactSales có thể có một triệu dòng và 80.000 CustomerKey lặp lại, trong khi DimCustomer có 80.000 CustomerKey duy nhất.

## 3. Bộ dữ liệu thực hành

Giả sử mô hình Import có bảng FactSales gồm một triệu dòng, grain là một dòng sản phẩm trong một đơn hàng. Bảng có các cột sau:

| Cột | Kiểu dữ liệu | Số dòng | Cardinality giả định | Cardinality ratio |
|---|---|---:|---:|---:|
| RegionKey | Whole number | 1.000.000 | 5 | 0,0005% |
| ChannelKey | Whole number | 1.000.000 | 4 | 0,0004% |
| DateKey | Whole number | 1.000.000 | 365 | 0,0365% |
| ProductKey | Whole number | 1.000.000 | 1.200 | 0,12% |
| CustomerKey | Whole number | 1.000.000 | 80.000 | 8% |
| OrderID | Whole number | 1.000.000 | 600.000 | 60% |
| SalesLineID | Whole number | 1.000.000 | 1.000.000 | 100% |
| EventTimestamp | DateTime | 1.000.000 | 950.000 | 95% |
| CustomerComment | Text | 1.000.000 | 250.000 | 25% |

Các số cardinality ở trên là giả định để học cách phân tích. Khi làm việc với dữ liệu thật, phải đo trên đúng bản dữ liệu đã nạp vào model, vì lọc, chuẩn hóa, loại trùng và quy tắc làm sạch có thể thay đổi số lượng giá trị phân biệt.

### 3.1. Đọc bảng ban đầu

RegionKey, ChannelKey và DateKey có ít giá trị phân biệt so với số dòng. Các cột này thường có khả năng nén tốt vì nhiều dòng dùng lại cùng khóa.

OrderID và SalesLineID có cardinality cao. SalesLineID gần như duy nhất trên từng dòng. Nếu không dùng mã này cho quan hệ, drill-through, kiểm toán hoặc nghiệp vụ khác, cần đánh giá việc giữ nó trong mô hình phân tích.

EventTimestamp và CustomerComment cũng đáng xem xét. Timestamp có thể khác nhau chỉ vì giây hoặc mili giây; comment có thể là chuỗi tự do dài và ít lặp. Dictionary của text tự do có thể tốn đáng kể dung lượng dù cardinality thấp hơn SalesLineID.

## 4. VertiPaq lưu trữ cột như thế nào?

Trong Import mode, Power BI dùng VertiPaq để lưu dữ liệu theo cột trong bộ nhớ. Thay vì lưu từng hàng đầy đủ như một bảng dạng row-store, engine tổ chức và nén dữ liệu theo từng cột, chia dữ liệu thành các segment.

Với một cột có nhiều giá trị lặp, engine có thể lưu các giá trị duy nhất trong dictionary rồi lưu mã đại diện cho từng dòng. Cách biểu diễn này thường được gọi là dictionary encoding. Một số cột có thể dùng value encoding hoặc cách mã hóa khác tùy kiểu dữ liệu và đặc điểm dữ liệu.

### 4.1. Dictionary và mã đại diện

Ví dụ cột Channel có một triệu dòng nhưng chỉ bốn giá trị:

| Dictionary ID | Giá trị |
|---:|---|
| 0 | Online |
| 1 | Store |
| 2 | Partner |
| 3 | Wholesale |

Các dòng fact lưu mã tương ứng thay vì lặp lại toàn bộ chuỗi dài một triệu lần. Dictionary chỉ cần giữ bốn giá trị duy nhất, còn phần dữ liệu cột dùng mã đại diện và cấu trúc nén phù hợp.

Với CustomerComment có 250.000 chuỗi khác nhau, dictionary phải giữ nhiều giá trị hơn và có thể phải lưu nhiều ký tự hơn. Với SalesLineID có một triệu giá trị khác nhau, phần mã hóa phải phân biệt gần như từng dòng.

### 4.2. Số bit lý thuyết để phân biệt giá trị

Một cách hình dung đơn giản là số bit tối thiểu để biểu diễn một mã trong dictionary:

\[
\text{Bits per ID} \approx
\lceil \log_2(\text{Cardinality}) \rceil
\]

| Cardinality | Số bit lý thuyết cho một mã |
|---:|---:|
| 4 | 2 |
| 5 | 3 |
| 365 | 9 |
| 1.200 | 11 |
| 80.000 | 17 |
| 250.000 | 18 |
| 600.000 | 20 |
| 950.000 | 20 |
| 1.000.000 | 20 |

Đây chỉ là cách minh họa số bit cần để phân biệt mã, **không phải công thức tính dung lượng VertiPaq thực tế**. Engine có encoding, segment, dictionary, metadata và thuật toán nén riêng. Không lấy số bit trong bảng nhân số dòng rồi coi đó là kích thước bộ nhớ dự kiến.

### 4.3. Vì sao cardinality cao thường làm nén khó hơn?

Khi số giá trị phân biệt tăng:

- Dictionary có thể chứa nhiều mục hơn.
- Mã đại diện có thể cần nhiều bit hơn.
- Cơ hội tận dụng việc lặp lại cùng một giá trị có thể giảm.
- Nếu giá trị là text dài, dictionary còn phải giữ nhiều ký tự.

Tuy vậy, hai cột có cùng cardinality vẫn có thể có kích thước khác nhau. Một cột số nguyên có 250.000 giá trị khác nhau thường có đặc điểm lưu trữ khác cột text tự do 250.000 chuỗi dài. Thứ tự dữ liệu và phân bố theo segment cũng ảnh hưởng đến khả năng nén.

## 5. Cardinality không phải là toàn bộ câu chuyện

Không nên dùng một ngưỡng cardinality cố định để quyết định xóa cột. Hãy xem ít nhất các yếu tố sau:

| Yếu tố | Tác động cần xem xét |
|---|---|
| Số giá trị phân biệt | Ảnh hưởng dictionary và mã hóa |
| Kiểu dữ liệu | Whole number, decimal, DateTime, text có đặc điểm lưu trữ khác nhau |
| Độ dài giá trị | Chuỗi dài có thể làm dictionary lớn |
| Phân bố và thứ tự | Giá trị lặp và phân cụm có thể giúp nén |
| Số dòng | Cùng cardinality nhưng số dòng khác nhau có thể cho kích thước khác |
| Encoding | Engine lựa chọn cách mã hóa dựa trên dữ liệu |
| Số cột | Nhiều cột ít dùng vẫn cộng dồn kích thước |
| Segment | Phân chia dữ liệu ảnh hưởng cấu trúc nén |

Một cột có cardinality 250.000 không nhất thiết lớn hơn cột có cardinality 100.000 nếu cột đầu là số nguyên ngắn còn cột sau là chuỗi dài. Vì thế, cardinality dùng để **sàng lọc cột cần điều tra**; số đo dictionary/data size trong VertiPaq mới giúp quyết định ưu tiên tối ưu.

## 6. Đo cardinality từ dữ liệu nguồn

Trước khi mở Power BI, có thể profiling ở nguồn để hiểu phân bố dữ liệu. Ví dụ SQL minh họa:

~~~sql
SELECT
    COUNT(*) AS RowCount,
    COUNT(DISTINCT RegionKey) AS RegionCardinality,
    COUNT(DISTINCT CustomerKey) AS CustomerCardinality,
    COUNT(DISTINCT OrderID) AS OrderCardinality,
    COUNT(DISTINCT SalesLineID) AS SalesLineCardinality,
    COUNT(DISTINCT EventTimestamp) AS TimestampCardinality
FROM dbo.FactSales;
~~~

COUNT(DISTINCT ...) thường bỏ qua NULL trong SQL Server. Cần thống nhất cách xử lý NULL/BLANK khi so sánh kết quả với DAX và VertiPaq Analyzer. Cú pháp có thể cần điều chỉnh theo hệ quản trị cơ sở dữ liệu.

Trong Power Query Editor, Column profile/Column distribution có thể hỗ trợ xem số giá trị phân biệt nhanh. Kiểm tra chế độ profiling đang áp dụng cho **toàn bộ tập dữ liệu** hay chỉ 1.000 dòng đầu; mẫu 1.000 dòng có thể bỏ sót giá trị hiếm và không đại diện cho cardinality của cả bảng.

### 6.1. Measure kiểm tra trong Power BI

Có thể tạo measure để đối soát số dòng và distinct count theo filter context:

~~~dax
Fact Sales Rows =
COUNTROWS ( FactSales )

Distinct Customers =
DISTINCTCOUNT ( FactSales[CustomerKey] )

Distinct Orders =
DISTINCTCOUNT ( FactSales[OrderID] )

Distinct Sales Lines =
DISTINCTCOUNT ( FactSales[SalesLineID] )
~~~

Các measure này giúp xem số lượng trong ngữ cảnh báo cáo hiện tại. Chúng không phải phép đo dung lượng bộ nhớ và có thể thay đổi khi slicer/filter thay đổi. DAX DISTINCTCOUNT cũng tính BLANK như một giá trị phân biệt; nếu cần bỏ BLANK, xác định rõ quy tắc và dùng hàm/điều kiện phù hợp.

## 7. Đo kích thước thực tế bằng VertiPaq Analyzer

Để biết cột nào thực sự chiếm bộ nhớ, cần xem số liệu của model đã nạp. Có thể dùng DAX Studio và VertiPaq Analyzer để kiểm tra model Power BI ở chế độ Import.

Quy trình tham khảo:

1. Mở file PBIX trong Power BI Desktop để model được nạp.
2. Mở DAX Studio và kết nối tới model Power BI Desktop đang chạy.
3. Mở phần **View Metrics** hoặc công cụ **VertiPaq Analyzer** theo phiên bản đang dùng.
4. Chọn bảng FactSales và xem phân rã theo cột.
5. Sắp xếp theo **Total Size**, **Dictionary Size** hoặc **Data Size** để tìm cột chiếm nhiều dung lượng.
6. Ghi lại Row Count, Cardinality, Data Size, Dictionary Size và tỷ trọng của từng cột.
7. Lưu kết quả làm baseline trước khi chỉnh model.

Tên menu có thể thay đổi giữa các phiên bản DAX Studio; mục tiêu là xem số đo VertiPaq theo bảng và cột. Không dùng riêng kích thước file PBIX trên ổ đĩa để kết luận cột nào đang chiếm nhiều bộ nhớ.

Với bảng DirectQuery, dữ liệu fact được truy vấn từ nguồn thay vì nạp toàn bộ vào VertiPaq. Vì vậy, số đo VertiPaq không đại diện cho toàn bộ dung lượng của bảng ở nguồn; trong mô hình composite/hybrid, hãy phân biệt phần Import với phần DirectQuery khi đọc kết quả.

### 7.1. Các chỉ số cần đọc

| Chỉ số | Ý nghĩa |
|---|---|
| Cardinality | Số giá trị phân biệt của cột |
| Data Size | Dung lượng phần dữ liệu đã mã hóa |
| Dictionary Size | Dung lượng dictionary chứa giá trị duy nhất |
| Total Size | Tổng dung lượng cột theo cách công cụ báo cáo |
| Hierarchy Size | Dung lượng cấu trúc hierarchy nếu có |
| Table Size | Tổng dung lượng các cột/cấu trúc thuộc bảng |

Hãy đọc Data Size và Dictionary Size cùng nhau. Cột text có thể có dictionary lớn do giá trị dài; cột số có cardinality cao có thể có data encoding đáng kể. Một cột cardinality cao nhưng kích thước nhỏ chưa chắc là ưu tiên tối ưu đầu tiên.

### 7.2. Tính tỷ trọng dung lượng

Để xếp hạng, có thể tính:

\[
\text{Column Share} =
\frac{\text{Column Total Size}}{\text{Model Total Size}}
\times 100\%
\]

Ví dụ, nếu một cột chiếm 180 MB trong model 900 MB thì tỷ trọng là 20%. Đây là cách ưu tiên dựa trên dung lượng đo được, không phải chỉ dựa trên số giá trị phân biệt.

## 8. Đọc kết quả và chọn cột cần điều tra

Giả sử VertiPaq Analyzer trả về bảng minh họa sau cho FactSales:

| Cột | Cardinality | Dictionary Size | Data Size | Total Size |
|---|---:|---:|---:|---:|
| RegionKey | 5 | 0,1 MB | 0,4 MB | 0,5 MB |
| ChannelKey | 4 | 0,1 MB | 0,4 MB | 0,5 MB |
| DateKey | 365 | 0,1 MB | 1,2 MB | 1,3 MB |
| ProductKey | 1.200 | 0,2 MB | 1,8 MB | 2,0 MB |
| CustomerKey | 80.000 | 1,5 MB | 3,5 MB | 5,0 MB |
| OrderID | 600.000 | 12 MB | 18 MB | 30 MB |
| SalesLineID | 1.000.000 | 20 MB | 22 MB | 42 MB |
| EventTimestamp | 950.000 | 38 MB | 20 MB | 58 MB |
| CustomerComment | 250.000 | 65 MB | 8 MB | 73 MB |

Các kích thước trong bảng là **số liệu giả định để minh họa cách đọc**, không phải benchmark hoặc cam kết về VertiPaq. Trong ví dụ, CustomerComment lớn nhất vì dictionary chứa nhiều chuỗi dài; EventTimestamp và SalesLineID cũng đáng xem xét. Nếu CustomerComment không phục vụ báo cáo hoặc quy trình nghiệp vụ, đây có thể là ứng viên loại khỏi semantic model.

### 8.1. Ưu tiên theo dung lượng và chức năng

Với từng cột lớn, hỏi:

1. Cột có được dùng trong visual, slicer, filter, measure, relationship, sort hoặc RLS không?
2. Có cần giữ ở grain hiện tại để drill-through hoặc kiểm toán không?
3. Có thể thay chuỗi dài bằng khóa số nguyên mà vẫn giữ ý nghĩa không?
4. Có thể giảm độ chính xác thời gian mà không mất yêu cầu nghiệp vụ không?
5. Có thể chuyển cột sang bảng chi tiết chỉ nạp khi cần không?
6. Sau khi bỏ hoặc thay đổi, các KPI và quan hệ có còn đúng không?

Ẩn cột trong Report view không làm dữ liệu biến mất khỏi model. Nếu mục tiêu là giảm bộ nhớ, phải loại cột khỏi model hoặc thay đổi cách lưu trữ phù hợp; chỉ ẩn cột không giải phóng dictionary/data size.

## 9. Tối ưu cột có cardinality cao

### 9.1. Loại cột không sử dụng

Đây thường là bước đơn giản nhất:

- Xóa SalesLineID nếu không dùng để nhận diện dòng, truy vết, drill-through hoặc kiểm soát chất lượng.
- Loại cột log, checksum, import batch ID hoặc hash chỉ dùng ở pipeline nguồn.
- Loại bản sao của một cột khác nếu không có nhu cầu hiển thị hoặc tính toán.
- Tắt Enable load cho query staging trong Power Query nếu query chỉ là bước trung gian.

Trước khi loại, kiểm tra dependency trong measure, calculated column, relationship, sort by column, RLS và visual. Không xóa một khóa chỉ vì nó có cardinality 100%.

### 9.2. Dùng khóa số nguyên thay cho chuỗi dài

Nếu fact chứa mã khách hàng dạng text dài, cân nhắc ánh xạ sang integer surrogate key trong dimension:

| CustomerCode nguồn | CustomerKey |
|---|---:|
| CUS-VN-HCM-000001 | 101 |
| CUS-VN-HCM-000002 | 102 |
| CUS-VN-DN-000003 | 103 |

FactSales lưu CustomerKey để liên kết với DimCustomer; mã hiển thị vẫn được giữ trong dimension nếu người dùng cần tra cứu. Khóa số nguyên thường có biểu diễn gọn hơn chuỗi dài, nhưng phải bảo đảm ánh xạ ổn định và không làm mất khả năng nhận diện khách.

Không tự tạo khóa bằng cách ghép chuỗi nhiều trường trong fact nếu khóa đó không cần thiết. Chuỗi ghép có thể rất dài và cardinality gần bằng số dòng. Tạo surrogate key ở warehouse/ETL thường dễ quản trị hơn.

### 9.3. Giảm độ chính xác DateTime khi nghiệp vụ cho phép

Một cột EventTimestamp có 950.000 giá trị khác nhau trong một triệu dòng có thể chứa độ chính xác tới mili giây. Nếu báo cáo chỉ phân tích theo ngày:

- Chuyển sang kiểu Date và tạo DateKey.
- Nếu cần phân tích trong ngày, tách thêm Hour hoặc TimeBucket phù hợp.
- Giữ timestamp đầy đủ ở nguồn hoặc bảng chi tiết nếu cần kiểm toán.
- Không làm tròn thời gian nếu việc phân biệt thời điểm sự kiện có ý nghĩa nghiệp vụ.

Giảm độ chính xác thời gian có thể làm cardinality giảm mạnh, nhưng phải kiểm tra quan hệ, phân tích theo giờ và khả năng truy vết trước khi triển khai.

### 9.4. Chuẩn hóa text tự do

Text tự do như comment, địa chỉ nhập tay hoặc mô tả sự kiện có thể tạo dictionary lớn:

- Chuẩn hóa khoảng trắng, chữ hoa/thường và ký tự theo quy tắc dữ liệu.
- Dùng mã danh mục chuẩn thay cho nhiều cách viết cùng một trạng thái.
- Chuyển thuộc tính mô tả sang dimension nếu có thể tái sử dụng.
- Loại nội dung không cần phân tích khỏi semantic model.
- Đưa trường văn bản dài sang bảng chi tiết hoặc hệ thống tra cứu riêng nếu người dùng chỉ cần xem khi drill-through.

Không gộp các giá trị khác nghĩa chỉ để giảm cardinality. Chuẩn hóa phải dựa trên quy tắc nghiệp vụ được phê duyệt.

### 9.5. Dùng measure thay cho calculated column khi phù hợp

Calculated column được tính và lưu theo từng dòng khi model xử lý; nó làm tăng kích thước model, đặc biệt nếu kết quả có cardinality cao. Measure được tính khi truy vấn và không lưu một kết quả riêng cho từng dòng fact.

Ví dụ, nếu chỉ cần doanh thu theo ngữ cảnh báo cáo, dùng:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )
~~~

Không tạo calculated column lặp lại tổng doanh thu theo từng dòng chỉ để hiển thị KPI. Tuy nhiên, calculated column vẫn có thể cần cho relationship, phân nhóm theo từng dòng, sort hoặc logic hàng. Measure không thể thay thế mọi calculated column.

## 10. Các lựa chọn tối ưu cần cân nhắc kỹ

### 10.1. Giữ khóa cần cho nghiệp vụ

OrderID có cardinality 600.000 nhưng có thể cần để:

- Đếm số đơn bằng DISTINCTCOUNT.
- Drill-through từ vùng hoặc khách tới đơn hàng.
- Đối soát với hệ thống ERP/CRM.
- Điều tra đơn trùng hoặc đơn bị hủy.

Nếu bỏ OrderID, một số câu hỏi nghiệp vụ không còn trả lời được. Hãy đánh giá giá trị của cột so với chi phí lưu trữ trước khi loại.

### 10.2. Tách bảng chi tiết

Nếu người dùng chỉ cần xem SalesLineID trong một số trường hợp kiểm tra, có thể cân nhắc bảng chi tiết riêng. Tuy nhiên:

- Giữ khóa liên kết và grain rõ.
- Chỉ đưa bảng chi tiết vào báo cáo nếu người dùng thực sự cần.
- Kiểm tra RLS, drill-through và hiệu năng truy vấn.
- Không làm mất khả năng đối soát khi chuyển dữ liệu sang bảng khác.

Tách bảng không đảm bảo tự động giảm tổng dung lượng nếu vẫn import nguyên dữ liệu; lợi ích có thể đến từ việc loại cột khỏi bảng chính, giảm lặp hoặc dùng chế độ lưu trữ phù hợp.

### 10.3. Aggregation và DirectQuery

Aggregation table có thể giúp truy vấn tổng hợp nhanh hơn nếu thiết kế đúng mapping và grain. DirectQuery có thể giảm lượng dữ liệu được import vào VertiPaq, nhưng chuyển một phần chi phí sang hệ thống nguồn và có trade-off về độ trễ, concurrency, khả năng biểu diễn DAX và hiệu năng.

Đây là quyết định kiến trúc, không phải thủ thuật xóa cardinality. Hãy thử với workload thực tế, kiểm tra query folding, nguồn dữ liệu, RLS và trải nghiệm người dùng.

### 10.4. Auto date/time và cột ngày

Auto date/time có thể tạo các bảng ngày ẩn cho cột ngày trong model. Khi đã có một Date table chuẩn, liên tục và dùng chung, cân nhắc tắt Auto date/time ở cấp phù hợp để tránh tạo các cấu trúc ngày ẩn không cần thiết. Kiểm tra các visual đang dựa vào hierarchy tự động trước khi tắt.

## 11. Kiểm tra kiểu dữ liệu và cấu trúc mô hình

| Kiểu/cấu trúc | Việc cần xem xét |
|---|---|
| Text ID | Có thể ánh xạ sang integer key? Có cần hiển thị mã gốc? |
| GUID | Có cần trong model hay chỉ cần ở nguồn/bảng chi tiết? |
| DateTime | Có cần tới mili giây hay chỉ cần ngày/giờ? |
| Decimal | Có cần toàn bộ độ chính xác nguồn hay có thể dùng precision phù hợp nghiệp vụ? |
| Boolean | Có thể dùng cờ true/false thay cho chuỗi nhiều nhãn? |
| Status text | Có danh mục trạng thái chuẩn và dimension nhỏ không? |
| Calculated column | Có thể tính bằng measure hoặc ở ETL không? |
| Duplicate attribute | Có đang lặp mô tả dài ở fact trong khi dimension đã có? |

Chọn kiểu dữ liệu nhỏ nhất vẫn giữ đúng ý nghĩa và độ chính xác. Không chuyển số tiền sang Whole Number nếu nguồn có phần lẻ hợp lệ; không cắt timestamp nếu cần thứ tự sự kiện chính xác.

### 11.1. Phân tích sort by column

Một cột nhãn hiển thị có thể cần cột số thứ tự để sắp xếp. Cột sort cũng chiếm dung lượng và có thể tăng cardinality. Chỉ giữ cột sort khi nó tạo ra thứ tự nghiệp vụ cần thiết; kiểm tra xem có thể dùng một dimension chuẩn hóa thay vì thêm nhiều cột thứ tự trong fact hay không.

## 12. Đo trước và sau khi tối ưu

Không đánh giá tối ưu chỉ bằng cảm giác file nhỏ hơn hoặc refresh nhanh hơn. Tạo baseline, thay đổi một nhóm cột, rồi đo lại trên cùng điều kiện.

### 12.1. Quy trình đo

1. Lưu bản model baseline.
2. Ghi số dòng, số cột và cardinality của các cột quan trọng.
3. Dùng VertiPaq Analyzer xuất bảng kích thước theo table/column.
4. Xếp hạng các cột theo Total Size và Dictionary Size.
5. Chọn một thay đổi có lý do, ví dụ loại cột comment không dùng hoặc thay text key bằng integer key.
6. Refresh model và đo lại cùng công cụ.
7. So sánh dung lượng model, dung lượng cột, thời gian refresh và thời gian truy vấn.
8. Chạy lại kiểm thử nghiệp vụ, quan hệ và bảo mật.

### 12.2. Bảng ghi nhận mẫu

| Chỉ số | Trước | Sau | Chênh lệch |
|---|---:|---:|---:|
| Model Total Size | 900 MB | 739 MB | -161 MB (-17,89%) |
| FactSales Total Size | 520 MB | 359 MB | -161 MB |
| CustomerComment Total Size | 73 MB | 0 MB | -73 MB |
| EventTimestamp Total Size | 58 MB | 12 MB | -46 MB |
| SalesLineID Total Size | 42 MB | 0 MB | -42 MB |

Đây là kết quả minh họa giả định cho một lần tối ưu đã được nghiệp vụ chấp thuận. Không kỳ vọng mọi model đạt cùng mức giảm. Nếu xóa SalesLineID, phải xác nhận không còn nhu cầu truy vết dòng; nếu giảm EventTimestamp, phải xác nhận phân tích ngày/giờ vẫn đúng.

### 12.3. Phân biệt kích thước model và hiệu năng truy vấn

Model nhỏ hơn thường giúp giảm bộ nhớ và có thể hỗ trợ refresh, nhưng không đảm bảo mọi truy vấn nhanh hơn. Một measure DAX phức tạp, quan hệ mơ hồ, visual có quá nhiều điểm hoặc DirectQuery nguồn chậm vẫn có thể làm báo cáo chậm.

Hãy dùng:

- VertiPaq Analyzer để đo dung lượng và cardinality theo cột.
- Performance Analyzer để xem thời gian refresh visual/truy vấn.
- DAX Studio để điều tra truy vấn DAX và server timings khi cần.
- Lịch sử refresh để đánh giá thời gian nạp và xử lý model.

Mỗi công cụ trả lời một câu hỏi khác nhau; không dùng một số đo thay thế cho tất cả.

## 13. Ma trận kiểm thử

| Test | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| T01 — Row count | So số dòng FactSales trước/sau | Grain và số dòng không đổi nếu chỉ loại cột |
| T02 — Cardinality | Đo lại RegionKey, CustomerKey, OrderID | Số distinct khớp dữ liệu nguồn |
| T03 — Column size | VertiPaq Analyzer trước/sau | Cột mục tiêu giảm hoặc bị loại đúng dự kiến |
| T04 — Net Sales | So measure doanh thu | Tổng doanh thu không đổi |
| T05 — Order Count | DISTINCTCOUNT(OrderID) | Số đơn không đổi |
| T06 — Customer Count | DISTINCTCOUNT(CustomerKey) | Số khách không đổi |
| T07 — Relationships | Kiểm tra khóa và quan hệ | Không phát sinh orphan key ngoài quy tắc |
| T08 — Date analysis | Lọc ngày/tháng/giờ theo yêu cầu | Kết quả đúng độ chi tiết nghiệp vụ |
| T09 — Drill-through | Truy vết đơn/dòng hàng | Khả năng truy vết còn hoạt động nếu được yêu cầu |
| T10 — RLS | View as role | Phạm vi dữ liệu người dùng không đổi |
| T11 — Refresh | So thời gian và lỗi refresh | Refresh thành công, thời gian được ghi nhận |
| T12 — Query performance | Performance Analyzer | Không phát sinh hồi quy nghiêm trọng ở visual chính |

## 14. Bài tập thực hành

Một model Import có bảng FactSales một triệu dòng. Cardinality giả định:

| Cột | Cardinality |
|---|---:|
| RegionKey | 5 |
| ChannelKey | 4 |
| DateKey | 365 |
| ProductKey | 1.200 |
| CustomerKey | 80.000 |
| OrderID | 600.000 |
| SalesLineID | 1.000.000 |
| EventTimestamp | 950.000 |
| CustomerComment | 250.000 |

**Yêu cầu:**

1. Tính cardinality ratio cho CustomerKey, OrderID, SalesLineID và EventTimestamp.
2. Tính số bit lý thuyết để biểu diễn dictionary ID cho RegionKey, ProductKey, CustomerKey và SalesLineID.
3. Giải thích vì sao CustomerComment có thể chiếm dung lượng lớn dù cardinality thấp hơn SalesLineID.
4. Chọn ba cột cần kiểm tra đầu tiên bằng VertiPaq Analyzer và giải thích lý do.
5. Đề xuất cách xử lý EventTimestamp nếu báo cáo chỉ phân tích theo ngày.
6. Giải thích vì sao không nên xóa OrderID chỉ vì cardinality ratio cao.
7. Nêu khác biệt giữa ẩn cột và loại cột khỏi model.
8. Thiết kế quy trình đo trước/sau tối ưu.
9. Liệt kê các KPI và chức năng phải kiểm tra sau khi thay đổi.
10. Phân biệt VertiPaq Analyzer và Performance Analyzer.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | CustomerKey 8%; OrderID 60%; SalesLineID 100%; EventTimestamp 95%. |
| 2 | RegionKey 3 bit; ProductKey 11 bit; CustomerKey 17 bit; SalesLineID 20 bit. Đây là số bit lý thuyết, không phải kích thước VertiPaq. |
| 3 | Dictionary của text phải lưu nhiều chuỗi khác nhau và độ dài ký tự; SalesLineID có cardinality cao nhưng là số nguyên ngắn. |
| 4 | CustomerComment, EventTimestamp, SalesLineID là ứng viên điều tra; quyết định cuối dựa trên Total Size/Dictionary Size và chức năng nghiệp vụ. |
| 5 | Dùng Date/DateKey nếu không cần thời gian trong ngày; giữ timestamp đầy đủ ở nguồn hoặc bảng chi tiết nếu cần truy vết. |
| 6 | OrderID có thể cần cho distinct order count, drill-through và đối soát. |
| 7 | Hide chỉ ẩn khỏi Report view; dữ liệu vẫn ở model. Remove khỏi model mới loại phần lưu trữ của cột. |
| 8 | Lưu baseline, đo VertiPaq, thay đổi có kiểm soát, refresh, đo lại cùng điều kiện, chạy regression test. |
| 9 | Net Sales, Order Count, Customer Count, relationship, date filter, drill-through, RLS và refresh. |
| 10 | VertiPaq Analyzer đo kích thước/cardinality; Performance Analyzer đo thời gian truy vấn/visual. |

## 15. Checklist và ghi nhớ

- [ ] Đã xác định đúng grain và số dòng của từng bảng.
- [ ] Đã đo cardinality và cardinality ratio của các cột đáng chú ý.
- [ ] Đã phân biệt cardinality của cột với relationship cardinality.
- [ ] Đã dùng VertiPaq Analyzer để đo Data Size, Dictionary Size và Total Size.
- [ ] Đã xem xét kiểu dữ liệu, độ dài text, phân bố và encoding thay vì chỉ nhìn distinct count.
- [ ] Đã loại cột không dùng sau khi kiểm tra dependency.
- [ ] Đã giữ khóa cần cho relationship, distinct count, drill-through và kiểm toán.
- [ ] Đã giảm độ chính xác DateTime chỉ khi nghiệp vụ cho phép.
- [ ] Đã cân nhắc integer surrogate key, dimension chuẩn hóa và bảng chi tiết.
- [ ] Đã phân biệt model size với PBIX file size và query performance.
- [ ] Đã đo trước/sau trên cùng điều kiện.
- [ ] Đã kiểm tra lại KPI, relationship, RLS, drill-through và refresh.

Cardinality cho biết một cột có bao nhiêu giá trị phân biệt và là tín hiệu quan trọng để tìm cột có khả năng khó nén. Trong VertiPaq, cardinality tác động tới dictionary và dữ liệu mã hóa, nhưng kích thước thực tế còn phụ thuộc kiểu dữ liệu, độ dài chuỗi, phân bố, encoding và segment. Hãy dùng VertiPaq Analyzer để xếp hạng cột theo dung lượng, loại hoặc biến đổi chỉ những cột không cần thiết, giữ các khóa phục vụ nghiệp vụ và đo lại cùng các kiểm thử KPI/quan hệ/RLS sau mỗi thay đổi.
