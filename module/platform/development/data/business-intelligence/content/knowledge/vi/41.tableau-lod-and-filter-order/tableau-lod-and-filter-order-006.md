# Dự đoán thứ tự áp dụng bộ lọc nguồn, ngữ cảnh, chiều và số đo

Trong Tableau, một view có thể đồng thời chịu nhiều loại bộ lọc: bộ lọc nguồn dữ liệu, bộ lọc ngữ cảnh, bộ lọc chiều và bộ lọc số đo. Các bộ lọc này không chạy cùng lúc. Tableau áp dụng chúng theo một thứ tự xác định, và thứ tự đó ảnh hưởng trực tiếp tới kết quả của FIXED, INCLUDE, EXCLUDE LOD cũng như các phép tổng hợp.

Một ví dụ thường gây nhầm lẫn: người dùng lọc Category = Furniture nhưng một FIXED LOD vẫn hiển thị tổng doanh thu của cả Furniture và Technology. Đây có thể là kết quả đúng vì FIXED được tính trước dimension filter. Nếu chuyển Category thành context filter, kết quả FIXED sẽ thay đổi.

Bài học thuộc chương **Tableau LOD và thứ tự lọc** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn dự đoán thứ tự áp dụng bộ lọc nguồn, ngữ cảnh, chiều và số đo; giải thích vị trí của FIXED, INCLUDE, EXCLUDE LOD; và kiểm chứng kết quả bằng dữ liệu mẫu.

Sau khi hoàn thành, người học có thể:

1. Nêu đúng thứ tự xử lý các bộ lọc trong Tableau.
2. Phân biệt data source filter, context filter, dimension filter và measure filter.
3. Dự đoán FIXED LOD có chịu tác động của từng loại filter hay không.
4. Giải thích vì sao INCLUDE và EXCLUDE LOD phản hồi dimension filter.
5. Chuyển một dimension filter thành context filter và dự đoán kết quả thay đổi.
6. Phân biệt filter trên dữ liệu dòng với filter trên kết quả tổng hợp.
7. Phân tích tác động của table calculation filter và filter theo nhiều worksheet.
8. Đối chiếu kết quả dự đoán với view thực tế và dữ liệu nguồn.

## 1. Thứ tự xử lý filter trong Tableau

### 1.1. Chuỗi thứ tự chính

Trong một workbook dùng extract, thứ tự tổng quát thường được mô tả như sau:

1. **Extract filters** — lọc dữ liệu khi tạo hoặc làm mới extract.
2. **Data source filters** — lọc dữ liệu ở cấp data source.
3. **Context filters** — tạo tập dữ liệu ngữ cảnh cho worksheet.
4. **FIXED LOD expressions** — tính biểu thức FIXED trên tập dữ liệu sau context filters.
5. **Dimension filters** — lọc các giá trị dimension trong worksheet.
6. **INCLUDE và EXCLUDE LOD expressions** — tính LOD theo mức chi tiết được yêu cầu, sau dimension filters.
7. **Measure filters** — lọc kết quả số đo đã tổng hợp.
8. **Table calculation filters** — lọc mark sau khi table calculation được tính.

Table calculations được tính trên các mark đã được tạo từ dữ liệu và phép tổng hợp của view. Table calculation filter được áp dụng sau phép tính đó, thường ẩn mark khỏi kết quả hiển thị mà không xóa mark khỏi tập dữ liệu đầu vào của table calculation.

Nếu dùng live connection không có extract, bước Extract filter không tồn tại. Các bước còn lại vẫn cần được xem xét theo ngữ cảnh nguồn và loại filter đang sử dụng.

### 1.2. Vị trí của bốn loại filter trong đề bài

| Loại filter | Vị trí trong thứ tự | Đối tượng bị lọc |
|---|---:|---|
| Data source filter | Trước context filter | Dữ liệu của data source dùng trong workbook |
| Context filter | Trước FIXED LOD | Tập dữ liệu ngữ cảnh của worksheet |
| Dimension filter | Sau FIXED, trước INCLUDE/EXCLUDE | Giá trị dimension và các dòng liên quan trong worksheet |
| Measure filter | Sau INCLUDE/EXCLUDE | Kết quả measure đã tổng hợp của mark |

Điểm mấu chốt: FIXED LOD nằm **sau context filter nhưng trước dimension filter**. INCLUDE và EXCLUDE LOD nằm **sau dimension filter**. Measure filter được áp dụng sau khi kết quả measure/LOD liên quan đã được tính ở mức mark.

### 1.3. Tại sao thứ tự này quan trọng?

Giả sử doanh thu North gồm Furniture = 200 và Technology = 400. Một dimension filter chỉ giữ Furniture làm doanh thu đang hiển thị còn 200.

Nếu FIXED LOD đã tính tổng Region trước dimension filter, nó vẫn trả 600. Nếu đưa Category = Furniture vào context, FIXED được tính sau context filter và chỉ còn 200.

Cùng một workbook, cùng một công thức FIXED, nhưng cách đặt filter khác nhau có thể tạo ra kết quả khác nhau. Muốn dự đoán đúng, hãy lần lượt xác định dữ liệu còn lại sau từng bước.

## 2. Bộ dữ liệu thực hành

### 2.1. Bảng Sales

Dùng bảng Sales có một dòng cho mỗi giao dịch, đơn vị tiền là nghìn VND:

| Order ID | Order Date | Region | Category | Customer | Sales |
|---|---|---|---|---|---:|
| O001 | 15/12/2025 | North | Furniture | Alice | 80 |
| O002 | 16/12/2025 | South | Technology | Eva | 120 |
| O003 | 05/01/2026 | North | Furniture | Alice | 100 |
| O004 | 12/01/2026 | North | Furniture | Bob | 100 |
| O005 | 20/01/2026 | North | Technology | Alice | 250 |
| O006 | 02/02/2026 | North | Technology | Cara | 150 |
| O007 | 08/01/2026 | South | Furniture | Dan | 200 |
| O008 | 16/01/2026 | South | Technology | Eva | 300 |
| O009 | 04/02/2026 | South | Furniture | Dan | 100 |
| O010 | 10/02/2026 | South | Technology | Eva | 250 |

Hai dòng năm 2025 được giữ trong nguồn để minh họa data source filter. Các phép tính chính của bài sử dụng dữ liệu năm 2026.

### 2.2. Tổng kiểm soát năm 2026

| Phạm vi | Furniture | Technology | Tổng |
|---|---:|---:|---:|
| North | 200 | 400 | **600** |
| South | 300 | 550 | **850** |
| **Tổng** | **500** | **950** | **1.450** |

Tổng theo khách hàng trong năm 2026:

| Customer | Sales |
|---|---:|
| Alice | 350 |
| Bob | 100 |
| Cara | 150 |
| Dan | 300 |
| Eva | 550 |
| **Tổng** | **1.450** |

Các giá trị này là mốc đối chiếu khi áp dụng các filter.

### 2.3. Tạo field năm

Có thể tạo calculated field **Order Year**:

~~~tableau
YEAR([Order Date])
~~~

Dùng Order Year để lọc năm 2026 ở cấp data source. Nếu triển khai filter trực tiếp trên Order Date, hãy chọn đúng phạm vi ngày 01/01/2026 đến 31/12/2026 và kiểm tra biên ngày.

### 2.4. Grain và giả định

- Mỗi dòng Sales đại diện cho một giao dịch.
- Sales đã ở cùng đơn vị và có thể cộng.
- Category, Region và Customer là các dimension phân tích.
- Không có dòng trùng hoặc giao dịch bị loại trong ví dụ.
- Các phép tính FIXED/INCLUDE/EXCLUDE được minh họa trên cùng một data source.

Trong mô hình thật, cần kiểm tra grain, relationship và join trước khi suy luận filter order. Nếu join làm nhân bản dòng, kết quả LOD hoặc tổng doanh thu có thể sai dù thứ tự filter được hiểu đúng.

## 3. Phân biệt bốn loại filter

### 3.1. Data source filter

Data source filter giới hạn dữ liệu ở cấp nguồn dữ liệu, trước khi worksheet xử lý các filter khác.

Ví dụ: chỉ cho phép dữ liệu năm 2026 bằng điều kiện:

~~~tableau
YEAR([Order Date]) = 2026
~~~

Trong Tableau Desktop, có thể mở Data → [Data Source] → Edit Data Source Filters, sau đó thêm filter Order Year = 2026. Tên menu có thể khác nhẹ theo phiên bản.

Kết quả:

- Hai dòng năm 2025 bị loại khỏi tập dữ liệu dùng trong workbook.
- Tổng năm 2026 còn 1.450.
- FIXED LOD không thể lấy lại doanh thu năm 2025 đã bị data source filter loại.

Data source filter có phạm vi ở cấp data source, vì vậy tác động tới các worksheet sử dụng nguồn đó. Đây là điểm khác với context filter, vốn được thiết lập riêng cho worksheet.

### 3.2. Context filter

Context filter tạo một tập dữ liệu nền cho worksheet. Những filter được đưa vào context sẽ được áp dụng trước FIXED LOD.

Ví dụ: lọc Region = North và chọn **Add to Context**. Filter pill thường chuyển sang màu xám để cho biết đây là context filter.

Sau data source filter năm 2026 và context filter Region = North, tập dữ liệu còn:

| Category | Customer | Sales |
|---|---|---:|
| Furniture | Alice | 100 |
| Furniture | Bob | 100 |
| Technology | Alice | 250 |
| Technology | Cara | 150 |
| **Tổng** |  | **600** |

FIXED LOD tính sau khi tập dữ liệu này đã được tạo. Vì vậy FIXED theo Region cho North = 600.

Context filter thường dùng khi cần một dimension filter tác động tới FIXED LOD hoặc khi cần tạo một tập dữ liệu nền cho các filter phụ thuộc. Không nên đưa mọi filter vào context một cách máy móc; context cần được thiết kế và kiểm tra theo hiệu năng và logic của worksheet.

### 3.3. Dimension filter

Dimension filter lọc giá trị dimension trong worksheet, ví dụ Category = Furniture, Region = North hoặc Customer = Alice.

Dimension filter được áp dụng sau FIXED LOD nhưng trước INCLUDE và EXCLUDE LOD. Nó loại các dòng không thuộc dimension được chọn khỏi các phép tính tiếp theo.

Ví dụ, sau data source filter năm 2026, chọn Category = Furniture nhưng để filter này là dimension filter bình thường:

| Region | Category | Sales đang hiển thị |
|---|---|---:|
| North | Furniture | 200 |
| South | Furniture | 300 |
| **Tổng** |  | **500** |

FIXED theo Region đã tính trước dimension filter nên vẫn mang giá trị North = 600 và South = 850. INCLUDE/EXCLUDE LOD được tính sau dimension filter nên chỉ thấy các dòng Furniture còn lại.

### 3.4. Measure filter

Measure filter lọc theo giá trị số đo đã tổng hợp, chẳng hạn SUM(Sales) lớn hơn hoặc bằng 250.

Ví dụ, trong view có Region và Category, sau khi lọc Category = Furniture:

| Region | Sales |
|---|---:|
| North | 200 |
| South | 300 |

Thêm measure filter SUM(Sales) >= 250 sẽ loại mark North (200) và giữ mark South (300).

Measure filter không tương đương dimension filter. Dimension filter chọn những dòng theo giá trị dimension trước khi tính INCLUDE/EXCLUDE LOD; measure filter chọn hoặc loại mark theo kết quả tổng hợp sau đó.

## 4. Tạo các LOD field để quan sát thứ tự

### 4.1. FIXED Sales by Region

Tên field: **Fixed Sales by Region**.

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Field này tính tổng Sales theo Region, không phụ thuộc việc Region có được đặt trong view hay không. Nó chịu ảnh hưởng của extract filter, data source filter và context filter; không chịu ảnh hưởng của dimension filter thông thường ở bước sau FIXED.

Sau data source filter Order Year = 2026:

- North = 600.
- South = 850.

Nếu thêm dimension filter Category = Furniture, giá trị FIXED vẫn là North 600 và South 850.

### 4.2. INCLUDE Sales by Customer

Tên field: **Sales Including Customer**.

~~~tableau
{ INCLUDE [Customer] : SUM([Sales]) }
~~~

INCLUDE thêm Customer vào mức chi tiết tính toán so với view. Khi view có Region và Category, LOD tính doanh thu theo từng tổ hợp Region × Category × Customer. Vì INCLUDE được tính sau dimension filter, Category = Furniture sẽ giới hạn các khách hàng được tính.

Để lấy doanh thu bình quân trên mỗi khách hàng trong từng mark Region/Category, tạo field:

~~~tableau
AVG(
    { INCLUDE [Customer] : SUM([Sales]) }
)
~~~

Tên field: **Average Customer Sales in View**.

Trong view chỉ có Region và Category, khi Category = Furniture:

- North: Alice 100, Bob 100 → trung bình 100.
- South: Dan 300 → trung bình 300.

Nếu không có dimension filter Category, average customer sales theo Region là:

- North: (Alice 350 + Bob 100 + Cara 150) / 3 = 200.
- South: (Dan 300 + Eva 550) / 2 = 425.

Các kết quả này cho thấy INCLUDE phản hồi dimension filter vì nó được tính sau filter đó.

### 4.3. EXCLUDE Category

Tên field: **Sales Excluding Category**.

~~~tableau
{ EXCLUDE [Category] : SUM([Sales]) }
~~~

EXCLUDE loại Category khỏi mức chi tiết của view khi tính LOD. Nếu view có Region và Category, field này trả tổng theo Region và có thể lặp lại trên từng Category trong Region.

Khi không lọc Category:

- North: 600 trên các mark Furniture và Technology.
- South: 850 trên các mark Furniture và Technology.

Nếu dimension filter Category = Furniture được áp dụng trước EXCLUDE, LOD chỉ còn dữ liệu Furniture:

- North: 200.
- South: 300.

EXCLUDE không tự khôi phục các dòng Technology đã bị dimension filter loại khỏi tập dữ liệu của bước tính.

### 4.4. Measure dùng để lọc

Không bắt buộc phải tạo calculated field riêng cho measure filter. Có thể kéo SUM(Sales) vào Filters, chọn kiểu lọc số và nhập ngưỡng.

Nếu muốn tái sử dụng ngưỡng trong công thức, tạo parameter hoặc calculated field phù hợp. Tuy nhiên, filter trên SUM(Sales) vẫn là measure filter và được đánh giá trên giá trị tổng hợp của mark.

## 5. Dự đoán từng bước với dimension filter bình thường

### 5.1. Kịch bản

Thiết lập worksheet:

1. Data source filter: Order Year = 2026.
2. Context filter: chưa đặt.
3. Dimension filter: Category = Furniture.
4. View: Region trên Rows.
5. Measures: SUM(Sales), Fixed Sales by Region, Average Customer Sales in View.
6. Chưa thêm measure filter.

### 5.2. Lần theo thứ tự

**Bước 1 — Data source filter**

Hai dòng năm 2025 bị loại. Tập dữ liệu còn 8 dòng năm 2026, tổng 1.450.

**Bước 2 — Context filter**

Không có context filter, tập dữ liệu giữ nguyên.

**Bước 3 — FIXED LOD**

Fixed Sales by Region được tính trên dữ liệu năm 2026:

- North = 600.
- South = 850.

**Bước 4 — Dimension filter**

Category = Furniture loại các dòng Technology:

- North còn 200.
- South còn 300.

**Bước 5 — INCLUDE/EXCLUDE LOD**

INCLUDE Customer chỉ tính khách hàng trong Furniture:

- North: trung bình 100.
- South: trung bình 300.

EXCLUDE Category tính tổng theo Region trên tập Furniture còn lại:

- North = 200.
- South = 300.

**Bước 6 — Measure filter**

Chưa có measure filter nên cả North và South đều được hiển thị.

### 5.3. Kết quả mong đợi

| Region | SUM(Sales) sau dimension filter | FIXED Sales by Region | Average Customer Sales in View | EXCLUDE Category |
|---|---:|---:|---:|---:|
| North | 200 | **600** | 100 | 200 |
| South | 300 | **850** | 300 | 300 |
| **Tổng Sales** | **500** |  |  |  |

Điểm cần giải thích: FIXED giữ tổng Region trước dimension filter; INCLUDE và EXCLUDE dùng tập dòng sau dimension filter. Tổng của cột FIXED không nên cộng theo các mark vì cùng một giá trị Region có thể lặp trên nhiều Category.

## 6. Dự đoán khi đưa Category vào context

### 6.1. Chuyển dimension filter thành context filter

Giữ data source filter Order Year = 2026. Trong worksheet:

1. Nhấp phải filter Category = Furniture.
2. Chọn **Add to Context**.
3. Kiểm tra pill Category chuyển sang màu xám.
4. Giữ view Region trên Rows.
5. Quan sát lại Fixed Sales by Region.

### 6.2. Thứ tự tính mới

Category = Furniture được áp dụng ở bước context, trước FIXED LOD. Tập dữ liệu cho FIXED giờ chỉ có các dòng Furniture:

- North = 200.
- South = 300.

FIXED không còn nhìn thấy Technology vì các dòng đó đã bị context filter loại trước khi FIXED chạy.

### 6.3. So sánh hai cách đặt filter

| Cách đặt Category = Furniture | North FIXED | South FIXED | Lý do |
|---|---:|---:|---|
| Dimension filter bình thường | 600 | 850 | FIXED tính trước dimension filter |
| Context filter | 200 | 300 | Context filter chạy trước FIXED |

Công thức FIXED không đổi. Chỉ vị trí filter thay đổi, vì vậy kết quả FIXED thay đổi.

### 6.4. Khi nào nên đưa filter vào context?

Dùng context khi:

- Một dimension filter cần tác động tới FIXED LOD.
- Có filter phụ thuộc cần giới hạn miền giá trị dựa trên một filter nền.
- Cần xác định một tập dữ liệu con rõ ràng cho worksheet.

Không dùng context chỉ vì muốn “làm mọi thứ nhanh hơn”. Tableau có thể phải tạo và duy trì context table; nhiều context filter hoặc context thay đổi thường xuyên có thể làm workbook chậm hơn. Đo hiệu năng trước khi biến một filter thành context vì lý do tốc độ.

## 7. Dự đoán measure filter sau LOD

### 7.1. Kịch bản hai Region

Dùng:

- Data source filter: Order Year = 2026.
- Dimension filter: Category = Furniture.
- Không đưa Category vào context.
- View: Region trên Rows.
- Measure filter: SUM(Sales) >= 250.

Trước measure filter:

| Region | SUM(Sales) | FIXED Sales by Region | Average Customer Sales in View |
|---|---:|---:|---:|
| North | 200 | 600 | 100 |
| South | 300 | 850 | 300 |

### 7.2. Áp dụng measure filter

Measure filter kiểm tra SUM(Sales) của từng mark sau khi dimension filter và các LOD liên quan đã được xử lý:

- North: 200 < 250 → bị loại.
- South: 300 >= 250 → được giữ.

Kết quả hiển thị chỉ còn South:

| Region | SUM(Sales) | FIXED Sales by Region | Average Customer Sales in View |
|---|---:|---:|---:|
| South | 300 | **850** | 300 |

FIXED của South vẫn là 850, dù mark hiển thị chỉ có Furniture = 300. Measure filter loại mark North khỏi view; nó không quay lại tính FIXED trên tập dữ liệu mới.

### 7.3. Phân biệt dimension filter và measure filter

| Đặc điểm | Dimension filter | Measure filter |
|---|---|---|
| Lọc theo | Giá trị dimension | Kết quả measure |
| Thời điểm | Trước INCLUDE/EXCLUDE | Sau INCLUDE/EXCLUDE |
| Ví dụ | Category = Furniture | SUM(Sales) >= 250 |
| Tác động tới FIXED | Không trực tiếp, vì FIXED chạy trước | Không, vì FIXED đã tính trước |
| Tác động tới mark | Loại các dòng/nhóm theo dimension | Loại mark theo kết quả tổng hợp |

Khi cần một LOD phản hồi theo dimension filter, hãy kiểm tra context filter hoặc loại LOD đang dùng. Không thay dimension filter bằng measure filter chỉ để thay đổi kết quả hiển thị.

## 8. Các filter khác và phạm vi ảnh hưởng

### 8.1. Extract filter

Extract filter giới hạn dòng được lưu vào extract. Vì nó ở trước data source filter và các filter worksheet, FIXED không thể truy cập dòng đã bị loại khỏi extract.

Nếu workbook dùng live connection, bước này không áp dụng.

### 8.2. Table calculation filter

Table calculation filter chạy sau table calculation. Nó thường ẩn mark khỏi view nhưng không loại mark khỏi dữ liệu mà table calculation đã dùng để tính.

Ví dụ, tính phần trăm trên tổng:

~~~tableau
SUM([Sales]) / TOTAL(SUM([Sales]))
~~~

Nếu dùng table calculation filter để chỉ hiển thị Top 1 Region sau khi tỷ lệ đã được tính, tỷ lệ vẫn có thể dựa trên toàn bộ các Region trong partition. Nếu dùng dimension filter để loại Region trước, mẫu số có thể thay đổi.

Vì vậy, khi cần Top N, phần trăm trên tổng hoặc running total, hãy phân biệt dimension filter với table calculation filter.

### 8.3. Phạm vi filter theo worksheet và data source

| Filter | Phạm vi điển hình |
|---|---|
| Data source filter | Tất cả worksheet dùng data source đó |
| Context filter | Worksheet nơi filter được thêm vào context |
| Dimension filter | Worksheet, trừ khi được áp dụng qua dashboard/filter scope rộng hơn |
| Measure filter | Worksheet hoặc phạm vi filter được cấu hình |
| Table calculation filter | Sau table calculation trong view cụ thể |

Một dashboard có nhiều worksheet có thể áp dụng cùng một dimension filter cho các sheet được chọn. Tuy nhiên, việc chia sẻ filter không làm thay đổi vị trí xử lý của loại filter đó trong order of operations.

### 8.4. Filter và LOD trong mô hình có nhiều bảng

Khi dùng relationships hoặc logical tables, Tableau có thể tạo truy vấn theo từng bảng logic và kết hợp kết quả theo ngữ cảnh. LOD có thể bị ảnh hưởng bởi grain và khóa của từng logical table.

Trước khi dự đoán số liệu:

- Kiểm tra dimension dùng trong LOD thuộc bảng logic nào.
- Xác nhận relationship keys và cardinality.
- Kiểm tra có fan-out hoặc nhân bản dòng không.
- So sánh FIXED/INCLUDE/EXCLUDE với một view kiểm tra ở grain đơn giản.
- Không suy ra filter order là đủ để chứng minh số liệu đúng nếu mô hình join/relationship sai.

## 9. Quy trình dự đoán filter order cho một worksheet

Khi nhận một worksheet có nhiều filter và LOD, thực hiện theo trình tự:

1. Ghi rõ nguồn là extract hay live.
2. Liệt kê extract filter và data source filter.
3. Liệt kê filter nào được Add to Context.
4. Tính các FIXED LOD trên tập dữ liệu sau context.
5. Áp dụng dimension filters và xác định các dòng/mark còn lại.
6. Tính INCLUDE/EXCLUDE LOD trên tập đã qua dimension filter.
7. Áp dụng measure filters lên kết quả tổng hợp.
8. Tính table calculations nếu view có dùng.
9. Áp dụng table calculation filters để ẩn mark nếu có.
10. Đối chiếu kết quả với dữ liệu nguồn và một worksheet đơn giản.

### Bảng dự đoán nhanh

| Câu hỏi | Cách suy luận |
|---|---|
| Data source filter có ảnh hưởng FIXED không? | Có, vì chạy trước FIXED |
| Context filter có ảnh hưởng FIXED không? | Có, vì chạy trước FIXED |
| Dimension filter thường có ảnh hưởng FIXED không? | Không trực tiếp, vì FIXED chạy sau |
| INCLUDE có phản hồi dimension filter không? | Có, vì chạy sau dimension filter |
| EXCLUDE có phản hồi dimension filter không? | Có, vì chạy sau dimension filter |
| Measure filter có thay đổi FIXED đã tính không? | Không, nó lọc mark sau đó |
| Table calculation filter có thay đổi mẫu số đã tính không? | Thường không; nó ẩn mark sau table calculation |

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| FIXED không đổi khi chọn Category | Category là dimension filter bình thường | Đây là hành vi dự kiến; Add to Context nếu FIXED cần chịu filter |
| FIXED đổi khi đưa filter vào context | Context chạy trước FIXED | Kiểm tra xem đó có đúng định nghĩa KPI không |
| INCLUDE vẫn phản hồi Category filter | INCLUDE chạy sau dimension filter | Đây là hành vi dự kiến |
| EXCLUDE trả tổng chỉ của Category đang lọc | Dimension filter đã loại các Category khác trước EXCLUDE | Xác nhận cần tổng toàn danh mục hay tổng trong tập đã lọc |
| FIXED không thấy năm đã bị loại | Data source/extract filter chạy trước FIXED | Kiểm tra filter cấp nguồn và extract |
| Measure filter làm mất một Region | SUM(Sales) của Region không đạt ngưỡng | Kiểm tra giá trị aggregate và ngưỡng |
| Measure filter không làm FIXED thay đổi | FIXED đã tính trước measure filter | Đây là hành vi dự kiến |
| Context filter khiến workbook chậm | Context table tốn chi phí hoặc thay đổi thường xuyên | Giảm số context filter và đo lại |
| Một worksheet có kết quả khác worksheet khác | Context filter, data source hoặc filter scope khác nhau | So sánh filter từng worksheet và data source |
| Tổng LOD bị nhân lên | LOD lặp ở nhiều mark hoặc join fan-out | Kiểm tra grain; không cộng các giá trị LOD bị lặp |
| Top N thay đổi sau khi lọc | Dùng dimension filter thay vì table calculation filter hoặc ngược lại | Xác định Top N trước hay sau dimension filter |
| Kết quả LOD sai ở logical tables | Relationship grain/cardinality không đúng giả định | Kiểm tra keys, relationship và view kiểm tra đơn giản |

### 10.1. Câu hỏi chẩn đoán

Khi kết quả không như dự đoán, hãy hỏi:

- Filter nào đã loại dòng dữ liệu trước khi LOD chạy?
- Filter nào chỉ loại mark sau khi measure đã tổng hợp?
- FIXED có cần chịu filter này không?
- Filter có đang ở context hay chỉ là dimension filter?
- View có chứa các dimension làm lặp giá trị LOD không?
- Measure filter đang dùng SUM, AVG hay một aggregate khác?
- Filter có áp dụng trên tất cả worksheet hay chỉ một worksheet?

## 11. Checklist nghiệm thu

### 11.1. Thứ tự và phạm vi

- [ ] Đã xác định extract/live connection.
- [ ] Đã liệt kê data source filters.
- [ ] Đã xác định context filters.
- [ ] Đã phân biệt dimension filter và measure filter.
- [ ] Đã hiểu filter scope trên từng worksheet.

### 11.2. LOD và measure

- [ ] FIXED được dự đoán sau source/context và trước dimension filters.
- [ ] INCLUDE/EXCLUDE được dự đoán sau dimension filters.
- [ ] Measure filter được áp dụng trên kết quả tổng hợp.
- [ ] Các measure LOD bị lặp trên nhiều mark không bị cộng sai.
- [ ] Table calculation filter không bị nhầm với dimension filter.

### 11.3. Kiểm thử

- [ ] Đã so sánh dimension filter bình thường với context filter.
- [ ] Đã kiểm tra ít nhất một FIXED, một INCLUDE và một EXCLUDE.
- [ ] Đã kiểm tra measure filter với ngưỡng cụ thể.
- [ ] Đã đối chiếu tổng và phân bổ theo dimension.
- [ ] Đã thử filter trên dashboard có nhiều worksheet.
- [ ] Đã kiểm tra relationship/join và grain nguồn.

## 12. Bài tập thực hành

Dùng bảng Sales ở mục 2. Đơn vị Sales là nghìn VND. Trừ khi đề bài nói rõ, giả định data source filter Order Year = 2026. Các bài tập độc lập, không cộng dồn trạng thái filter từ bài trước.

### Bài 1 — Sắp xếp filter

Xếp các bước sau theo thứ tự xử lý của Tableau:

- Measure filter.
- Context filter.
- Data source filter.
- Dimension filter.
- FIXED LOD.
- INCLUDE/EXCLUDE LOD.

Nêu vị trí của Extract filter và Table calculation filter nếu workbook có dùng.

### Bài 2 — FIXED và dimension filter

Tạo:

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Áp dụng Category = Furniture như dimension filter bình thường.

1. SUM(Sales) của North và South là bao nhiêu?
2. FIXED Sales by Region của North và South là bao nhiêu?
3. Vì sao hai cột kết quả khác nhau?

### Bài 3 — Chuyển Category vào context

Giữ data source filter năm 2026. Chuyển Category = Furniture thành context filter.

1. FIXED Sales by Region của North là bao nhiêu?
2. FIXED Sales by Region của South là bao nhiêu?
3. Giải thích vì sao kết quả thay đổi so với Bài 2.

### Bài 4 — INCLUDE LOD

Tạo:

~~~tableau
AVG(
    { INCLUDE [Customer] : SUM([Sales]) }
)
~~~

Trong view theo Region, áp dụng Category = Furniture như dimension filter.

1. Tính Average Customer Sales in View của North.
2. Tính của South.
3. Nếu bỏ dimension filter Category, kết quả theo Region là bao nhiêu?

### Bài 5 — EXCLUDE LOD

Tạo:

~~~tableau
{ EXCLUDE [Category] : SUM([Sales]) }
~~~

Trong view có Region và Category:

1. Kết quả khi không lọc Category là bao nhiêu cho mỗi Region?
2. Kết quả khi Category = Furniture là dimension filter?
3. Vì sao EXCLUDE không khôi phục Technology?

### Bài 6 — Measure filter

Áp dụng data source filter năm 2026, dimension filter Category = Furniture và measure filter SUM(Sales) >= 250.

1. Region nào còn hiển thị?
2. FIXED Sales by Region của Region đó là bao nhiêu?
3. Vì sao North bị loại?
4. Measure filter có tính lại FIXED sau khi loại North không?

### Bài 7 — Phân loại tác động

Đánh dấu filter nào ảnh hưởng tới từng phép tính:

| Filter | FIXED | INCLUDE/EXCLUDE | Mark hiển thị |
|---|---|---|---|
| Data source filter | ? | ? | ? |
| Context filter | ? | ? | ? |
| Dimension filter | ? | ? | ? |
| Measure filter | ? | ? | ? |

Giải thích mỗi lựa chọn dựa trên thứ tự xử lý.

### Bài 8 — Chẩn đoán workbook

Một workbook có data source filter năm 2026, Category = Furniture, FIXED Sales by Region và measure filter SUM(Sales) >= 250. Người dùng tạm tắt measure filter để kiểm tra cả hai Region, đưa Category vào context rồi thấy FIXED giảm từ North 600/South 850 xuống North 200/South 300. Khi bật lại measure filter, mark North sẽ bị ẩn vì doanh thu Furniture chỉ là 200.

1. Kết quả mới có phải lỗi không?
2. Bước nào trong thứ tự xử lý đã thay đổi?
3. Nếu cần FIXED luôn phản ánh tổng Region trước Category, phải cấu hình Category như thế nào?
4. Nếu cần FIXED phản ánh Category đã chọn, cách cấu hình hiện tại có phù hợp không?

## 13. Gợi ý tự đối chiếu

### Bài 1

Thứ tự chính:

1. Data source filter.
2. Context filter.
3. FIXED LOD.
4. Dimension filter.
5. INCLUDE/EXCLUDE LOD.
6. Measure filter.

Nếu có Extract filter, nó chạy trước data source filter. Table calculation filter chạy sau table calculation ở cuối chuỗi xử lý mark.

### Bài 2

Với Category = Furniture là dimension filter bình thường:

- North Sales = **200**.
- South Sales = **300**.
- FIXED North = **600**.
- FIXED South = **850**.

FIXED được tính trước dimension filter nên giữ tổng doanh thu cả Furniture và Technology trong năm 2026.

### Bài 3

Khi Category = Furniture được đưa vào context:

- North FIXED = **200**.
- South FIXED = **300**.

Context filter chạy trước FIXED, nên FIXED chỉ nhìn thấy các dòng Furniture.

### Bài 4

Với dimension filter Category = Furniture:

- North: Alice 100, Bob 100 → trung bình **100**.
- South: Dan 300 → trung bình **300**.

Không lọc Category:

- North: Alice 350, Bob 100, Cara 150 → trung bình **200**.
- South: Dan 300, Eva 550 → trung bình **425**.

INCLUDE chạy sau dimension filter nên tập khách hàng và doanh thu của họ thay đổi theo Category.

### Bài 5

Không lọc Category:

- North EXCLUDE Category = **600**.
- South EXCLUDE Category = **850**.

Lọc Category = Furniture:

- North = **200**.
- South = **300**.

Dimension filter chạy trước EXCLUDE, nên LOD chỉ tổng hợp các dòng còn lại.

### Bài 6

- North Furniture = 200, nhỏ hơn 250 nên bị loại.
- South Furniture = 300, đạt ngưỡng nên còn hiển thị.
- FIXED South vẫn = **850** vì FIXED tính trước dimension/measure filter trong kịch bản này.
- Measure filter không tính lại FIXED; nó chỉ loại mark North khỏi kết quả hiển thị.

### Bài 7

| Filter | FIXED | INCLUDE/EXCLUDE | Mark hiển thị |
|---|---|---|---|
| Data source filter | Có ảnh hưởng | Có ảnh hưởng | Có ảnh hưởng |
| Context filter | Có ảnh hưởng | Có ảnh hưởng | Có ảnh hưởng |
| Dimension filter | Không ảnh hưởng trực tiếp | Có ảnh hưởng | Có ảnh hưởng |
| Measure filter | Không ảnh hưởng trực tiếp | Không làm đổi giá trị LOD đã tính | Có ảnh hưởng |

Data source và context filters nằm trước FIXED; dimension filter nằm sau FIXED nhưng trước INCLUDE/EXCLUDE; measure filter chạy sau LOD và lọc mark theo aggregate.

### Bài 8

Đây là kết quả đúng theo thứ tự filter. Khi Category được đưa vào context, nó chuyển từ vị trí sau FIXED lên vị trí trước FIXED. Nếu muốn FIXED luôn phản ánh tổng Region trước Category, để Category là dimension filter bình thường. Nếu muốn FIXED chỉ tính trong Category được chọn, đưa Category vào context là phù hợp.

**Ghi nhớ:** Data source và context filters chạy trước FIXED; dimension filters chạy sau FIXED nhưng trước INCLUDE/EXCLUDE; measure filters lọc kết quả tổng hợp sau đó. Khi FIXED không đổi theo một dimension filter, hãy kiểm tra xem filter đó có cần được đưa vào context hay không. Dự đoán theo từng bước trên tập dữ liệu còn lại sẽ giúp giải thích kết quả Tableau chính xác hơn.

