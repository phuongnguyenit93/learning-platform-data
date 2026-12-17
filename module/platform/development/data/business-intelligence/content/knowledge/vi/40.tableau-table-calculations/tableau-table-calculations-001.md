# Phân biệt phép tính trên bảng hiển thị với phép tổng hợp tại nguồn

> **Chương:** Table Calculation trong Tableau  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phép tổng hợp measure tại nguồn dữ liệu với Table Calculation trên kết quả hiển thị.
- Giải thích thứ tự truy vấn, tổng hợp dữ liệu và tính toán trên các mark trong Tableau.
- Hiểu vì sao Table Calculation phụ thuộc vào dimensions, thứ tự sắp xếp và cấu hình view.
- Phân biệt row-level calculation, aggregate calculation và table calculation.
- Xác định addressing và partitioning trong một table calculation.
- Dùng `RUNNING_SUM`, `WINDOW_SUM`, `LOOKUP`, `RANK` và phép tính phần trăm tổng.
- Nhận diện tác động của dimension filter, measure filter và table calculation filter.
- Chọn đúng lớp tính toán theo grain, hiệu năng và mục tiêu phân tích.
- Đối soát kết quả với dữ liệu nguồn bằng ví dụ có số liệu cụ thể.
- Khắc phục các lỗi thường gặp khi Table Calculation cho kết quả khác mong đợi.

## 2. Bài toán: tổng doanh thu và doanh thu lũy kế là hai phép tính khác nhau

Một doanh nghiệp có dữ liệu bán hàng theo tháng và cửa hàng:

| Tháng | Cửa hàng | Doanh thu (triệu VND) |
|---|---|---:|
| 01/2025 | Hà Nội | 100 |
| 01/2025 | Đà Nẵng | 200 |
| 02/2025 | Hà Nội | 150 |
| 02/2025 | Đà Nẵng | 50 |
| 03/2025 | Hà Nội | 80 |
| 03/2025 | Đà Nẵng | 120 |

Khi tổng hợp dữ liệu theo Tháng và Cửa hàng, Tableau trả về sáu mark. Measure `SUM([Sales])` là doanh thu của từng tháng tại từng cửa hàng.

Nếu cần doanh thu lũy kế theo tháng cho từng cửa hàng, ta phải tính thêm trên chuỗi các mark:

- Hà Nội: 100 → 250 → 330.
- Đà Nẵng: 200 → 250 → 370.

Phép cộng doanh thu theo nhóm là phép tổng hợp. Phép cộng dồn qua các tháng là Table Calculation.

Hai phép tính có thể xuất hiện trong cùng một view, nhưng chúng hoạt động ở hai giai đoạn khác nhau.

## 3. Các lớp tính toán trong Tableau

Để không nhầm lẫn, cần phân biệt ba lớp tính toán thường gặp.

| Lớp tính toán | Đầu vào | Thời điểm và phạm vi |
|---|---|---|
| Row-level calculation | Từng dòng dữ liệu nguồn | Tính giá trị cho mỗi record |
| Aggregate calculation | Các giá trị trong nhóm theo dimensions của truy vấn/view | Tổng hợp thành measure tại grain được truy vấn |
| Table Calculation | Các mark đã được tổng hợp và hiển thị trong view | Tính tiếp qua các mark theo addressing và partitioning |

### 3.1. Row-level calculation

Ví dụ tính doanh thu thuần cho từng dòng giao dịch:

~~~tableau
[Net Sales Row] =
[Sales Amount] - [Discount Amount]
~~~

Mỗi dòng nguồn được tính riêng. Nếu nguồn có một triệu dòng, biểu thức được áp dụng ở grain dòng trước khi measure được tổng hợp.

Row-level calculation phù hợp với logic thuộc về từng giao dịch, ví dụ:

- Doanh thu sau chiết khấu.
- Số lượng nhân đơn giá.
- Phân loại đơn hàng theo điều kiện của từng dòng.
- Chuẩn hóa một giá trị trong record.

### 3.2. Aggregate calculation

Ví dụ tổng doanh thu:

~~~tableau
[Total Sales] =
SUM([Sales Amount])
~~~

Khi view có Month và Store, Tableau tổng hợp Sales Amount theo từng tổ hợp Month–Store. Kết quả là một giá trị cho mỗi mark ở grain của view.

Các phép tổng hợp phổ biến:

- `SUM`: tổng.
- `AVG`: trung bình.
- `MIN`, `MAX`: nhỏ nhất, lớn nhất.
- `COUNT`: đếm giá trị không null.
- `COUNTD`: đếm giá trị duy nhất.

Aggregate calculation không tự cộng dồn qua các mark. Nó tính kết quả tổng hợp trong nhóm mà truy vấn đang tạo.

### 3.3. Table Calculation

Ví dụ doanh thu lũy kế:

~~~tableau
[Running Sales] =
RUNNING_SUM(SUM([Sales Amount]))
~~~

`SUM([Sales Amount])` tạo doanh thu ở grain của view. `RUNNING_SUM` tiếp tục cộng các giá trị đã tổng hợp qua chuỗi mark theo hướng được cấu hình.

Một table calculation thường:

- Được tính sau khi Tableau đã nhận kết quả truy vấn và tạo tập mark cho view.
- Dùng các mark trong partition hiện tại làm đầu vào.
- Phụ thuộc thứ tự sắp xếp và chiều addressing.
- Có thể thay đổi khi thêm/bớt dimension hoặc đổi cách phân vùng.

Table Calculation không phải phép tổng hợp raw rows tại database.

## 4. Phép tổng hợp tại nguồn dữ liệu hoạt động thế nào?

Khi Tableau làm việc với nguồn dữ liệu, nó thường gửi truy vấn có các phép tổng hợp đến hệ thống nguồn đối với live connection, hoặc thực thi truy vấn trên Tableau Hyper khi dùng extract. Nguồn thực thi cụ thể phụ thuộc kiểu kết nối và khả năng của connector.

Ví dụ truy vấn SQL tương đương để tổng hợp doanh thu theo tháng và cửa hàng:

~~~sql
SELECT
    MonthStart,
    StoreName,
    SUM(SalesAmount) AS TotalSales
FROM FactSales
GROUP BY
    MonthStart,
    StoreName;
~~~

Kết quả là một dòng cho mỗi cặp MonthStart–StoreName. Đây là phép tổng hợp tại grain truy vấn.

### 4.1. Grain của kết quả phụ thuộc dimensions trong truy vấn

Nếu truy vấn nhóm theo MonthStart và StoreName, kết quả có sáu dòng theo dữ liệu mẫu.

Nếu bỏ StoreName khỏi truy vấn và chỉ nhóm theo MonthStart, kết quả là:

| Tháng | Tổng doanh thu |
|---|---:|
| 01/2025 | 300 |
| 02/2025 | 200 |
| 03/2025 | 200 |

Số dòng và mức chi tiết giảm từ sáu xuống ba. Khi StoreName không còn trong kết quả, không thể suy ra chính xác doanh thu của từng cửa hàng từ ba tổng tháng này.

Đây là lý do phải xác định grain trước khi tổng hợp hoặc tạo bảng aggregate ở nguồn.

### 4.2. Aggregate Measures trong Tableau

Theo mặc định, Tableau tổng hợp measure trong view theo dimensions được sử dụng. Menu **Analysis → Aggregate Measures** điều khiển việc measure được tổng hợp hay hiển thị ở mức dòng khi có thể disaggregate.

Cần phân biệt:

- `SUM([Sales])` là aggregate calculation.
- `RUNNING_SUM(SUM([Sales]))` là table calculation áp dụng trên kết quả tổng hợp.
- Bỏ chọn Aggregate Measures có thể làm Tableau hiển thị dữ liệu ở cấp record; điều đó không biến phép tính thành table calculation.

Aggregate Measures và Table Calculation là hai khái niệm khác nhau.

### 4.3. Tổng hợp tại nguồn không nhất thiết là bảng aggregate lưu sẵn

Cụm từ “tổng hợp tại nguồn” có thể chỉ truy vấn GROUP BY được gửi đến database trong một lần chạy. Nó không nhất thiết có nghĩa doanh nghiệp đã tạo bảng tổng hợp vật lý hoặc materialized view từ trước.

Cần phân biệt:

- **Query-time aggregation:** database thực hiện SUM/GROUP BY khi Tableau truy vấn.
- **Pre-aggregated table:** bảng tổng hợp đã được tạo và lưu trước ở tầng ETL/database.
- **Extract aggregation:** dữ liệu được lưu trong extract ở grain đã chọn hoặc được truy vấn/tổng hợp trên Hyper.

Cả ba đều có thể giảm lượng dữ liệu cần xử lý ở view, nhưng có mức linh hoạt và cách cập nhật khác nhau.

## 5. Table Calculation hoạt động sau khi view tạo các mark

Một view Tableau được tạo từ dimensions, measures, filters và các thiết lập trình bày. Các trường này quyết định những mark nào tồn tại trong view.

Table Calculation sử dụng tập mark đó làm đầu vào. Vì vậy, cùng một công thức có thể trả kết quả khác khi view thay đổi.

### 5.1. Ví dụ theo tháng và cửa hàng

Sau khi tổng hợp tại grain Month–Store, kết quả nguồn là:

| Tháng | Cửa hàng | SUM(Sales) |
|---|---|---:|
| 01/2025 | Hà Nội | 100 |
| 02/2025 | Hà Nội | 150 |
| 03/2025 | Hà Nội | 80 |
| 01/2025 | Đà Nẵng | 200 |
| 02/2025 | Đà Nẵng | 50 |
| 03/2025 | Đà Nẵng | 120 |

Nếu đặt Month trên Columns, Store trên Color và dùng:

~~~tableau
RUNNING_SUM(SUM([Sales Amount]))
~~~

Khi cấu hình tính dọc theo Month và phân vùng theo Store, kết quả là:

| Tháng | Hà Nội: Running Sales | Đà Nẵng: Running Sales |
|---|---:|---:|
| 01/2025 | 100 | 200 |
| 02/2025 | 250 | 250 |
| 03/2025 | 330 | 370 |

Table Calculation cộng các tổng tháng theo từng cửa hàng. Nó không đọc lại từng giao dịch nguồn để cộng từ đầu.

### 5.2. Thay đổi view có thể thay đổi kết quả

Nếu thêm Region vào Rows, đổi Month từ Columns sang Detail, hoặc thay Store bằng Category, cấu trúc mark thay đổi. Table Calculation có thể cần được cấu hình lại.

Một phép tính lũy kế không có ý nghĩa độc lập với view: cần biết nó chạy qua mark nào và reset tại đâu.

## 6. Addressing và partitioning

Đây là hai khái niệm cốt lõi để hiểu Table Calculation.

- **Addressing:** chiều mà phép tính di chuyển qua các mark.
- **Partitioning:** nhóm mark được tính độc lập; khi sang partition khác, phép tính được bắt đầu lại.

Ví dụ view có Month trên Columns và Store trên Color:

- Addressing = Month: chạy từ tháng 1 đến tháng 3.
- Partitioning = Store: mỗi cửa hàng có chuỗi lũy kế riêng.

### 6.1. Minh họa

~~~mermaid
flowchart TB
    subgraph HN["Partition: Hà Nội"]
      H1["Tháng 1: 100"] --> H2["Tháng 2: 250"] --> H3["Tháng 3: 330"]
    end
    subgraph DN["Partition: Đà Nẵng"]
      D1["Tháng 1: 200"] --> D2["Tháng 2: 250"] --> D3["Tháng 3: 370"]
    end
~~~

Khi Store nằm trong partition, tổng lũy kế của Hà Nội không cộng sang Đà Nẵng.

Nếu bỏ partition theo Store và tính trên toàn bộ mark theo một thứ tự, kết quả có thể trở thành một chuỗi lũy kế chung thay vì hai chuỗi riêng.

### 6.2. Các lựa chọn Compute Using

Tableau cho phép chọn cách tính nhanh qua **Compute Using**:

- Table (Across): chạy theo chiều ngang qua các cột.
- Table (Down): chạy theo chiều dọc qua các hàng.
- Table (Across then Down): chạy ngang trước, sau đó chuyển xuống.
- Table (Down then Across): chạy dọc trước, sau đó chuyển ngang.
- Pane (Across/Down): tính trong từng pane.
- Cell: tính trong từng cell.
- Specific Dimensions: chỉ định rõ dimension dùng để addressing; các dimension còn lại tạo partition.

Tên tùy chọn có thể khác nhẹ theo cấu trúc view hoặc phiên bản Tableau.

### 6.3. Specific Dimensions

Specific Dimensions hữu ích khi view có nhiều dimension. Người dùng có thể đánh dấu trường nào là addressing, còn các trường không được đánh dấu sẽ xác định partition.

Ví dụ:

- Month: được chọn làm addressing.
- Store: không chọn, do đó là partition.
- Category: không chọn, do đó mỗi category có partition riêng nếu hiện diện trong view.

Hãy kiểm tra kết quả sau khi đổi một dimension từ addressing sang partitioning. Nếu Running Sum reset ở từng dòng hoặc cộng xuyên qua nhiều nhóm ngoài ý muốn, cấu hình addressing/partitioning có thể chưa đúng.


## 7. Các Table Calculation thường dùng

Các hàm table calculation nhận kết quả đã tổng hợp trong view và tính qua một dãy mark. Trước khi dùng hàm, cần quyết định chiều tính và nhóm reset.

### 7.1. Running total — tổng lũy kế

~~~tableau
RUNNING_SUM(SUM([Sales Amount]))
~~~

Nếu addressing theo Month và partition theo Store, kết quả là tổng doanh thu từ tháng đầu tiên trong partition đến tháng hiện tại.

Ví dụ với Hà Nội:

| Tháng | Sales | Running Sum |
|---|---:|---:|
| 01/2025 | 100 | 100 |
| 02/2025 | 150 | 250 |
| 03/2025 | 80 | 330 |

Running Sum không tự biết “tháng” là trục thời gian. Nếu Compute Using chọn sai dimension hoặc sort sai thứ tự, kết quả có thể cộng theo cửa hàng, danh mục hoặc thứ tự alphabet.

### 7.2. Window sum — tổng trong cửa sổ

~~~tableau
WINDOW_SUM(SUM([Sales Amount]), -2, 0)
~~~

Công thức cộng measure từ hai mark trước đến mark hiện tại trong addressing. Nếu mỗi mark là một tháng, đây là tổng cửa sổ ba tháng kết thúc tại tháng hiện tại.

Ví dụ Hà Nội:

| Tháng | Sales | Window Sum (-2, 0) |
|---|---:|---:|
| 01/2025 | 100 | 100 |
| 02/2025 | 150 | 250 |
| 03/2025 | 80 | 330 |

Ở các mark đầu tiên, cửa sổ chỉ gồm những mark đang tồn tại; tháng 1 không có hai tháng trước trong partition.

### 7.3. Moving average — trung bình trượt

~~~tableau
WINDOW_AVG(SUM([Sales Amount]), -2, 0)
~~~

Công thức tính trung bình của tối đa ba mark gần nhất, tính cả mark hiện tại. Nó hữu ích để làm mượt biến động ngắn hạn.

Nếu yêu cầu bắt buộc đủ ba tháng mới hiển thị giá trị, có thể kiểm tra số mark trong cửa sổ:

~~~tableau
IF FIRST() <= -2 THEN
    WINDOW_AVG(SUM([Sales Amount]), -2, 0)
END
~~~

Điều kiện phụ thuộc hướng addressing và vị trí mark đầu tiên trong partition. Hãy kiểm tra trên view thật; nếu hướng tính ngược lại, điều kiện FIRST() cần được điều chỉnh.

### 7.4. Lookup — lấy giá trị ở mark khác

~~~tableau
LOOKUP(SUM([Sales Amount]), -1)
~~~

LOOKUP lấy giá trị của biểu thức tại một độ lệch so với mark hiện tại:

- -1: mark liền trước.
- 0: mark hiện tại.
- 1: mark tiếp theo.

Có thể dùng để lấy doanh thu mark trước:

~~~tableau
[Previous Mark Sales] =
LOOKUP(SUM([Sales Amount]), -1)
~~~

Đây là mark trước trong addressing, không mặc định là tháng lịch trước. Nếu tháng 02 không có mark trong view, mark trước của tháng 03 có thể là tháng 01. Muốn so sánh kỳ lịch chính xác, cần bảo đảm view có đủ tháng hoặc dùng một cách tính phù hợp với lịch.

### 7.5. Tăng trưởng so với mark trước

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales Amount]), -1)) THEN
    NULL
ELSE
    SUM([Sales Amount])
    / LOOKUP(SUM([Sales Amount]), -1) - 1
END
~~~

Định dạng kết quả dưới dạng phần trăm. Công thức trả NULL ở mark đầu tiên vì không có giá trị trước đó.

Nếu giá trị kỳ trước bằng 0, cần bổ sung điều kiện xử lý mẫu số bằng 0 theo định nghĩa KPI, thay vì để phép chia tạo kết quả không mong muốn.

### 7.6. Percent of total — tỷ trọng trong tổng

~~~tableau
SUM([Sales Amount])
/
WINDOW_SUM(SUM([Sales Amount]))
~~~

Nếu addressing chạy qua tất cả cửa hàng trong một tháng, công thức cho biết tỷ trọng doanh thu của từng cửa hàng trong tổng doanh thu tháng đó.

Nếu partition theo Store và chỉ addressing theo Month, mẫu số sẽ chỉ nằm trong chuỗi của từng cửa hàng. Khi đó kết quả không phải tỷ trọng cửa hàng trong tổng công ty.

Muốn tỷ trọng đúng, phải xác định mẫu số bao gồm những mark nào và cấu hình partition phù hợp.

### 7.7. Rank — xếp hạng

~~~tableau
RANK(SUM([Sales Amount]), 'desc')
~~~

RANK xếp hạng các mark trong partition theo measure. Với 'desc', giá trị lớn hơn nhận thứ hạng cao hơn.

Các hàm liên quan:

- RANK: có thể để lại khoảng trống thứ hạng khi đồng hạng.
- RANK_DENSE: thứ hạng tiếp theo không bỏ số.
- RANK_UNIQUE: gán thứ hạng duy nhất theo thứ tự xử lý khi có giá trị bằng nhau.

Ví dụ doanh thu ba cửa hàng là 300, 200, 200. RANK có thể cho 1, 2, 2 và hạng tiếp theo là 4; RANK_DENSE cho 1, 2, 2 và hạng tiếp theo là 3. Kiểm tra đúng hàm theo quy tắc xếp hạng nghiệp vụ.

## 8. Cách cấu hình Compute Using trong worksheet

### 8.1. Dùng menu nhanh

1. Kéo Month vào Columns.
2. Kéo Store vào Color hoặc Rows.
3. Kéo SUM(Sales Amount) vào Rows hoặc Text.
4. Thêm Running Total từ Quick Table Calculation hoặc tạo calculated field.
5. Mở menu của pill table calculation.
6. Chọn **Edit Table Calculation** hoặc **Compute Using**.
7. Chọn Table (Across), Table (Down), Pane hoặc Specific Dimensions theo cấu trúc view.
8. Quan sát kết quả và xác nhận partition reset ở đúng nhóm.

Quick Table Calculation là cách áp dụng mẫu tính toán dựng sẵn. Có thể mở Edit Table Calculation để kiểm tra hoặc thay đổi cấu hình.

### 8.2. Dùng Specific Dimensions

Giả sử view có:

- Month trên Columns.
- Store trên Color.
- Category trên Rows.

Nếu muốn Running Sum theo Month riêng cho từng Store và Category:

- Chọn Month làm addressing.
- Để Store và Category không được chọn, chúng tạo partition.
- Kiểm tra mỗi cặp Store–Category bắt đầu lại từ tháng đầu tiên.

Nếu chọn cả Month và Store làm addressing, phép tính có thể đi qua cả hai dimension theo thứ tự hiển thị. Đó là kết quả khác với việc mỗi cửa hàng có một chuỗi riêng.

### 8.3. Thứ tự sắp xếp là một phần của phép tính

Running Sum và LOOKUP phụ thuộc thứ tự mark. Hãy sắp xếp Month theo ngày hoặc khóa tháng, không sắp xếp theo tên tháng alphabet.

Ví dụ thứ tự alphabet có thể là April, August, December, February, January, ...; Running Sum khi đó không còn mang ý nghĩa lũy kế theo thời gian.

Dùng một trường ngày hoặc MonthStart để sắp xếp. Nếu nhãn tháng là text, hãy cấu hình sort theo trường ngày tương ứng.

### 8.4. Missing values và tháng không có giao dịch

Nếu tháng không có dòng fact và view không tạo mark cho tháng đó, table calculation chỉ thấy các mark còn lại. LOOKUP(-1) có thể nhảy sang tháng trước gần nhất có mark; moving average có thể tính trên ba mark hiện diện thay vì ba tháng lịch liên tiếp.

Để phân tích theo lịch:

- Dùng date dimension hoặc scaffold có đủ tháng.
- Bật Show Missing Values khi phù hợp với loại date và view.
- Quyết định tháng không phát sinh nên hiển thị 0 hay NULL.
- Chỉ thay NULL thành 0 khi biết dữ liệu của tháng đã nạp hoàn tất.
- Kiểm tra mark có tồn tại trước khi diễn giải offset là tháng lịch.

Không dùng table calculation để bù cho một lịch bị thiếu tháng mà chưa xác định chính sách dữ liệu.

## 9. Filter và thứ tự thực hiện ảnh hưởng đến Table Calculation

Table Calculation chạy trên các mark còn lại sau những giai đoạn truy vấn và lọc trước nó. Vì vậy, hai loại filter có thể làm thay đổi kết quả theo cách khác nhau.

### 9.1. Dimension filter

Dimension filter loại các giá trị dimension khỏi tập dữ liệu được truy vấn trước khi table calculation được tính.

Ví dụ, lọc bỏ tháng 01/2025:

- Mark tháng 1 không còn trong view.
- Running Sum bắt đầu từ tháng 2.
- Hà Nội có thể hiển thị 150 rồi 230, thay vì 100, 250, 330.

Nếu cần lũy kế từ đầu năm dù người dùng chỉ muốn xem một phần thời gian, cần cân nhắc context, filter design hoặc một phép tính khác để giữ phạm vi tính toán cần thiết.

### 9.2. Measure filter

Measure filter lọc các mark theo giá trị measure ở giai đoạn trước table calculation. Nó có thể làm thay đổi tập mark đầu vào và do đó thay đổi kết quả Table Calculation.

Ví dụ, lọc chỉ các tháng có SUM(Sales) lớn hơn 100 có thể loại tháng 01 của Hà Nội trước khi Running Sum chạy. Kết quả lũy kế khi đó chỉ dùng những tháng còn lại.

### 9.3. Table calculation filter

Table calculation filter lọc kết quả table calculation sau khi phép tính đã được thực hiện. Các mark bị ẩn có thể vẫn tham gia vào phép tính trước khi bị loại khỏi hiển thị.

Ví dụ:

~~~tableau
RANK(SUM([Sales Amount]), 'desc')
~~~

Nếu lọc table calculation để chỉ giữ Rank <= 3, Tableau có thể tính thứ hạng trên toàn bộ tập mark trong partition rồi chỉ hiển thị ba mark đứng đầu. Tổng hoặc thứ hạng của các mark còn lại vẫn có thể ảnh hưởng đến phép tính trước khi chúng bị ẩn.

Đây là cách thường dùng cho Top N dựa trên table calculation khi cần tính trên toàn bộ partition.

### 9.4. Bảng so sánh

| Loại filter | Thời điểm | Ảnh hưởng đến Table Calculation |
|---|---|---|
| Extract/Data source filter | Trước truy vấn view | Loại dữ liệu khỏi đầu vào |
| Context filter | Trước dimension filter thông thường | Thu hẹp tập dữ liệu dùng cho truy vấn |
| Dimension filter | Trước table calculation | Loại dimension/mark khỏi tập tính |
| Measure filter | Trước table calculation | Loại mark theo measure |
| Table calculation filter | Sau table calculation | Ẩn mark sau khi tính; các mark có thể vẫn tham gia tính toán |

Thứ tự chi tiết còn có các giai đoạn LOD như FIXED, INCLUDE và EXCLUDE. Bài này tập trung vào sự khác biệt giữa filter trước Table Calculation và filter trên chính kết quả Table Calculation.


## 10. Phân biệt Table Calculation, aggregate calculation và LOD expression

Ba cơ chế đều có thể tạo chỉ số tổng hợp nhưng có phạm vi và thời điểm khác nhau.

| Cơ chế | Cấp tính toán | Phụ thuộc view? | Ví dụ |
|---|---|---|---|
| Aggregate calculation | Nhóm dữ liệu theo dimensions của truy vấn | Có, vì dimensions trong view xác định grain truy vấn | SUM(Sales) |
| Table Calculation | Các mark trong view | Có, phụ thuộc addressing, partitioning và sort | RUNNING_SUM(SUM(Sales)) |
| LOD expression | Grain được chỉ định trong biểu thức FIXED/INCLUDE/EXCLUDE | Không hoàn toàn; tùy loại LOD và filter order | {FIXED [Store] : SUM([Sales])} |

### 10.1. Aggregate calculation trả kết quả ở grain của view

~~~tableau
SUM([Sales Amount])
~~~

Nếu view có Month và Store, kết quả được tính ở grain Month–Store. Khi bỏ Store, Tableau truy vấn lại ở grain Month và cộng doanh thu của các cửa hàng trong tháng.

### 10.2. Table Calculation chạy qua kết quả đã tổng hợp

~~~tableau
RUNNING_SUM(SUM([Sales Amount]))
~~~

Công thức dùng các giá trị SUM đã được tạo cho các mark. Nếu thay đổi dimensions, addressing hoặc partitioning, chuỗi đầu vào thay đổi và kết quả lũy kế có thể thay đổi.

### 10.3. LOD expression chỉ định grain riêng

Ví dụ tổng doanh thu theo cửa hàng, bất kể view đang hiển thị thêm dimension nào:

~~~tableau
{ FIXED [Store] : SUM([Sales Amount]) }
~~~

FIXED tính ở grain Store. INCLUDE và EXCLUDE có quy tắc khác về cách bổ sung hoặc loại dimension khỏi mức chi tiết của view.

LOD không phải Table Calculation. Nó không di chuyển qua các mark theo thứ tự hiển thị. LOD cũng có vị trí riêng trong thứ tự thực thi filter của Tableau.

### 10.4. Chọn đúng cơ chế

- Cần tổng doanh thu theo dimension đang phân tích: dùng aggregate calculation.
- Cần lũy kế, trung bình trượt, rank, tỷ trọng trong tập mark: dùng Table Calculation.
- Cần tính ở grain cố định hoặc grain khác với view: cân nhắc LOD.
- Cần bảng tổng hợp được lưu và tái sử dụng ở nhiều hệ thống: cân nhắc pre-aggregation ở ETL/database.

Không dùng Table Calculation để thay thế mọi phép tính. Nếu KPI là tổng doanh thu theo cửa hàng, SUM theo grain phù hợp thường đơn giản và dễ đối soát hơn một phép table calculation.

## 11. Chọn lớp tính toán theo yêu cầu kinh doanh

| Câu hỏi kinh doanh | Cách tính thường phù hợp | Lý do |
|---|---|---|
| Doanh thu theo tháng | SUM tại grain Month | Tổng hợp theo kỳ |
| Doanh thu lũy kế từng tháng | RUNNING_SUM(SUM(Sales)) | Cộng qua các mark theo thời gian |
| Trung bình ba tháng gần nhất | WINDOW_AVG | Cửa sổ trượt qua mark |
| Doanh thu tháng trước | LOOKUP hoặc logic kỳ có đủ date | Lấy mark trước trong addressing |
| Tỷ trọng cửa hàng trong tháng | SUM(Sales) / WINDOW_SUM(SUM(Sales)) | So sánh với tổng các cửa hàng cùng tháng |
| Xếp hạng cửa hàng trong vùng | RANK trong partition Region | Xếp hạng độc lập theo vùng |
| Tổng doanh thu cửa hàng không đổi khi thêm Product vào view | FIXED LOD | Cố định grain Store |
| Tổng doanh thu theo năm được lưu sẵn trong warehouse | Pre-aggregated table | Dùng lại ở nhiều báo cáo và hệ thống |

### 11.1. Bảng tổng hợp nguồn không thay thế table calculation

Nếu nguồn chỉ có doanh thu theo tháng, Table Calculation vẫn có thể tính Running Sum theo tháng. Nhưng nếu người dùng cần phân tích thêm theo sản phẩm mà bảng aggregate đã bỏ ProductKey, không thể phục hồi doanh thu theo sản phẩm từ tổng tháng.

Vì vậy, khi tạo bảng aggregate ở nguồn, phải giữ các dimension cần thiết cho các câu hỏi phân tích dự kiến. Grain quá thô làm mất thông tin; grain quá chi tiết có thể làm bảng lớn và tăng chi phí truy vấn.

### 11.2. Không đưa table calculation vào tầng dữ liệu nguồn theo cách máy móc

Một phép Running Sum trên view có thể reset theo cửa hàng, vùng hoặc sản phẩm tùy partition. Nếu tính lũy kế cố định ở ETL mà không biết cách người dùng cần phân tích, kết quả có thể không hỗ trợ các cách phân vùng khác.

Ngược lại, nếu KPI lũy kế là chỉ số chuẩn, dùng ở nhiều hệ thống với cùng một định nghĩa, có thể tính ở tầng warehouse hoặc semantic layer. Khi đó cần xác định rõ kỳ bắt đầu, reset, ngày thiếu và phạm vi lọc.

## 12. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Running Sum cộng xuyên qua cửa hàng | Store chưa được partition | Chọn Month làm addressing và Store làm partition |
| Running Sum reset mỗi tháng | Month bị đặt thành partition thay vì addressing | Sửa Compute Using/Specific Dimensions |
| Lũy kế đi sai thứ tự | Month đang sort theo tên text hoặc sort sai | Sort theo ngày hoặc MonthStart |
| LOOKUP(-1) lấy tháng không liền kề | Tháng thiếu mark trong view | Bổ sung calendar scaffold hoặc xử lý missing month |
| Moving average dùng ít hơn ba tháng | Các mark đầu partition chưa có đủ cửa sổ | Quy định có cho phép cửa sổ một/hai mark hay không |
| Percent of total ra 100% ở từng cửa hàng | Partition theo Store khiến mẫu số chỉ có một cửa hàng | Đặt addressing/partition để mẫu số bao gồm các cửa hàng cần so sánh |
| Rank thay đổi khi thêm dimension | Tập mark hoặc partition thay đổi | Xác định lại grain xếp hạng |
| Top 3 nhưng tổng phần còn lại vẫn ảnh hưởng | Đang dùng table calculation filter | Đây là hành vi sau khi tính; kiểm tra đúng mục tiêu Top N |
| Lũy kế bắt đầu từ tháng 2 sau khi lọc tháng 1 | Dimension filter loại tháng 1 trước table calculation | Giữ đủ kỳ tính hoặc thay đổi thiết kế filter |
| Tổng từ database khác tổng trong view | Grain truy vấn, filter hoặc aggregate khác nhau | Đối soát cùng dimensions và cùng điều kiện lọc |
| Table Calculation trả NULL | Mark đầu partition, không đủ dữ liệu cửa sổ hoặc offset không tồn tại | Kiểm tra FIRST/LAST/LOOKUP và partition |
| View chậm sau khi thêm nhiều table calc | Nhiều cửa sổ/partition và mark lớn | Giảm số mark, tối ưu view và chỉ giữ phép tính cần thiết |

### 12.1. Quy trình khoanh vùng

1. Ghi lại tổng measure trước khi thêm table calculation.
2. Xác nhận grain của view và số mark.
3. Kiểm tra dimensions được dùng cho addressing và partitioning.
4. Kiểm tra thứ tự sort.
5. Kiểm tra các tháng hoặc danh mục bị thiếu mark.
6. Tạm bỏ filter và thử lại trên dữ liệu nhỏ.
7. So sánh kết quả với bảng tổng hợp nguồn ở cùng grain.
8. Chỉ thay đổi một thiết lập mỗi lần để xác định nguyên nhân.
## 13. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ muốn xây dựng báo cáo doanh thu theo tháng và cửa hàng. Người học cần tổng hợp dữ liệu ở nguồn, sau đó dùng Table Calculation để tính lũy kế, trung bình trượt, tăng trưởng, tỷ trọng và thứ hạng.

### 13.1. Dữ liệu đầu vào

Bảng FactSales có grain một dòng cho một cửa hàng trong một tháng trong bộ dữ liệu bài tập:

| MonthStart | Store | SalesAmount (triệu VND) |
|---|---|---:|
| 2025-01-01 | Hà Nội | 100 |
| 2025-01-01 | Đà Nẵng | 200 |
| 2025-02-01 | Hà Nội | 150 |
| 2025-02-01 | Đà Nẵng | 50 |
| 2025-03-01 | Hà Nội | 80 |
| 2025-03-01 | Đà Nẵng | 120 |

### 13.2. Yêu cầu thực hành

1. Tạo measure SUM(SalesAmount) và hiển thị theo MonthStart, Store.
2. Xác nhận nguồn tổng hợp trả sáu dòng ở grain MonthStart–Store.
3. Bỏ Store khỏi view và xác nhận kết quả chỉ còn ba tổng tháng.
4. Tạo Running Sum theo MonthStart, partition theo Store.
5. Tạo Moving Average ba mark gần nhất theo từng Store.
6. Dùng LOOKUP để lấy doanh thu mark trước và tính phần trăm tăng trưởng.
7. Tính tỷ trọng doanh thu từng Store trong tổng doanh thu của mỗi tháng.
8. Xếp hạng Store theo doanh thu trong từng tháng.
9. Tạo table calculation filter chỉ hiển thị Rank = 1 và quan sát tỷ trọng của cửa hàng đứng đầu.
10. Thay bằng dimension filter chỉ giữ Hà Nội, sau đó so sánh tỷ trọng.
11. Lọc bỏ tháng 01/2025 bằng dimension filter và quan sát Running Sum.
12. Giải thích vì sao kết quả lũy kế thay đổi khi tháng 1 bị loại trước table calculation.
13. Đối chiếu các tổng và kết quả Table Calculation với bảng tính tay.

### 13.3. Kết quả tự đối chiếu

**Tổng hợp tại grain Month–Store**

| Tháng | Hà Nội | Đà Nẵng | Tổng tháng |
|---|---:|---:|---:|
| 01/2025 | 100 | 200 | 300 |
| 02/2025 | 150 | 50 | 200 |
| 03/2025 | 80 | 120 | 200 |

Tổng toàn kỳ = 700 triệu VND. Tổng Hà Nội = 330; tổng Đà Nẵng = 370.

**Running Sum theo từng Store**

| Tháng | Hà Nội | Đà Nẵng |
|---|---:|---:|
| 01/2025 | 100 | 200 |
| 02/2025 | 250 | 250 |
| 03/2025 | 330 | 370 |

**Moving Average ba mark gần nhất**

| Tháng | Hà Nội | Đà Nẵng |
|---|---:|---:|
| 01/2025 | 100 | 200 |
| 02/2025 | 125 | 125 |
| 03/2025 | 110 | 123,33 |

**Tỷ trọng từng cửa hàng trong tháng**

| Tháng | Hà Nội | Đà Nẵng |
|---|---:|---:|
| 01/2025 | 33,33% | 66,67% |
| 02/2025 | 75,00% | 25,00% |
| 03/2025 | 40,00% | 60,00% |

**Xếp hạng trong từng tháng**

- Tháng 01: Đà Nẵng hạng 1, Hà Nội hạng 2.
- Tháng 02: Hà Nội hạng 1, Đà Nẵng hạng 2.
- Tháng 03: Đà Nẵng hạng 1, Hà Nội hạng 2.

Khi dùng table calculation filter để chỉ giữ Rank = 1, tỷ trọng vẫn được tính trên cả hai cửa hàng trước khi mark còn lại bị ẩn: 66,67% ở tháng 1, 75% ở tháng 2 và 60% ở tháng 3. Nếu dùng dimension filter chỉ giữ Hà Nội trước khi tính, mẫu số chỉ còn doanh thu Hà Nội và tỷ trọng của Hà Nội trở thành 100% ở cả ba tháng. Đây là khác biệt cần giải thích trong bài tập.

## 14. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tổng hợp nguồn theo Month–Store | Sáu dòng cho dữ liệu mẫu |
| **AC-02** | Bỏ Store khỏi grain truy vấn | Ba dòng tổng tháng |
| **AC-03** | Tổng doanh thu toàn kỳ | 700 triệu VND |
| **AC-04** | Tổng doanh thu Hà Nội | 330 triệu VND |
| **AC-05** | Tổng doanh thu Đà Nẵng | 370 triệu VND |
| **AC-06** | Row-level calculation | Tính riêng từng record trước khi tổng hợp |
| **AC-07** | Aggregate calculation SUM | Tổng theo dimensions trong view |
| **AC-08** | Running Sum theo Month | Hà Nội 100, 250, 330 |
| **AC-09** | Running Sum theo Month | Đà Nẵng 200, 250, 370 |
| **AC-10** | Partition theo Store | Lũy kế reset độc lập cho từng cửa hàng |
| **AC-11** | Addressing theo Month | Lũy kế đi đúng thứ tự thời gian |
| **AC-12** | Sort Month theo text | Phát hiện thứ tự không phải lịch |
| **AC-13** | Moving Average ba mark | Hà Nội 100, 125, 110 |
| **AC-14** | Moving Average ba mark | Đà Nẵng 200, 125, 123,33 |
| **AC-15** | LOOKUP offset -1 | Lấy mark trước trong partition |
| **AC-16** | Mark đầu partition | Giá trị trước đó là NULL |
| **AC-17** | Tăng trưởng so với mark trước | Xử lý NULL và mẫu số bằng 0 |
| **AC-18** | Percent of total theo tháng | Mỗi tháng cộng tỷ trọng hai cửa hàng thành 100% |
| **AC-19** | Rank theo tháng | Xếp hạng reset theo từng tháng |
| **AC-20** | Có giá trị đồng hạng | RANK và RANK_DENSE theo quy tắc đã chọn |
| **AC-21** | Dimension filter loại tháng 1 | Running Sum bắt đầu từ tháng 2 |
| **AC-22** | Table calculation filter giữ Rank = 1 | Tính rank trên partition trước khi ẩn mark còn lại |
| **AC-23** | Dimension filter chỉ giữ Hà Nội | Tỷ trọng Hà Nội trở thành 100% trong từng tháng |
| **AC-24** | Thêm Category vào view | Đánh giá lại addressing và partitioning |
| **AC-25** | Tháng thiếu mark | LOOKUP và moving average không mặc định hiểu offset là tháng lịch |
| **AC-26** | LOD FIXED theo Store | Kết quả ở grain Store, không phải table calculation |
| **AC-27** | Thay đổi dimensions trong view | Đối soát lại grain và kết quả aggregate |
| **AC-28** | Live và extract | Tổng hợp nguồn và kết quả view nhất quán |
| **AC-29** | Table Calculation trên nhiều mark | Thời gian phản hồi đạt yêu cầu |
| **AC-30** | So sánh với bảng tính tay | Các tổng, lũy kế, tỷ trọng và rank khớp kết quả kỳ vọng |

Mỗi ca kiểm thử nên lưu workbook/data source version, dimensions trong view, filter đang bật, addressing, partitioning, sort order, kết quả mong đợi, kết quả thực tế và PASS/FAIL. Với lỗi table calculation, ảnh chụp cấu hình Edit Table Calculation là bằng chứng hữu ích.

## 15. Checklist trước khi phát hành và ghi nhớ

### 15.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Source grain** | Đã xác định grain và dimensions của truy vấn tổng hợp |
| **Row-level logic** | Công thức theo dòng không bị nhầm với phép tổng hợp |
| **Aggregate measure** | SUM/AVG/COUNTD được tính ở grain đúng |
| **Table Calculation** | Chỉ dùng khi cần tính qua các mark trong view |
| **Addressing** | Chiều tính được xác định rõ |
| **Partitioning** | Nhóm reset được xác định rõ |
| **Compute Using** | Đã kiểm tra Table/Pane/Cell/Specific Dimensions |
| **Sort order** | Thứ tự mark phù hợp thời gian hoặc thứ hạng |
| **Window** | Kích thước cửa sổ và cách xử lý mark đầu đã được định nghĩa |
| **LOOKUP** | Offset được hiểu là mark trước/sau, không mặc định là kỳ lịch |
| **Percent of total** | Mẫu số chứa đúng các mark cần so sánh |
| **Rank** | Quy tắc xử lý đồng hạng được chọn |
| **Filters** | Đã phân biệt dimension/measure filter và table calculation filter |
| **Missing marks** | Có chính sách cho tháng/danh mục không có dữ liệu |
| **LOD** | Không nhầm LOD expression với Table Calculation |
| **Reconciliation** | Tổng measure và kết quả table calculation khớp nguồn |
| **Performance** | View có số mark và thời gian tính phù hợp |
| **Approval** | Chủ KPI xác nhận định nghĩa và phạm vi phép tính |

### 15.2. Ghi nhớ

Phép tổng hợp tại nguồn hoặc trong truy vấn Tableau tạo measure ở grain được xác định bởi dimensions. Table Calculation tiếp tục tính trên các mark đã tổng hợp trong view, vì vậy phụ thuộc addressing, partitioning, sort order và các filter đã tác động đến tập mark.

SUM là phép tổng hợp; RUNNING_SUM(SUM(Sales)) là table calculation. WINDOW_SUM và WINDOW_AVG tính trên cửa sổ mark; LOOKUP tham chiếu mark trước/sau; RANK xếp hạng trong partition. Table calculation filter có thể ẩn mark sau khi tính, trong khi dimension và measure filter làm thay đổi tập đầu vào trước phép tính.

Hãy chọn aggregate calculation cho KPI tổng hợp, Table Calculation cho phép tính qua các mark, LOD cho grain được chỉ định và pre-aggregation khi cần dữ liệu tổng hợp được lưu, tái sử dụng. Luôn đối soát ở cùng grain và kiểm thử khi view hoặc filter thay đổi.

**Chỉ phát hành Table Calculation khi người thiết kế giải thích được phép tính chạy qua mark nào, reset ở đâu và những filter nào đã thay đổi tập đầu vào.**


