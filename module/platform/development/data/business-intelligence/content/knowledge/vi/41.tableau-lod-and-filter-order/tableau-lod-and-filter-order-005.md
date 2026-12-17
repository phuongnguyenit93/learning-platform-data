# Phân biệt FIXED LOD với table calculation khi thay đổi bố cục

## Mục tiêu bài học

Trong Tableau, FIXED Level of Detail (LOD) và table calculation đều có thể tạo tỷ lệ, tổng phụ hoặc chỉ tiêu so sánh. Tuy nhiên, hai cơ chế được tính ở những giai đoạn khác nhau và phụ thuộc vào những yếu tố khác nhau.

FIXED LOD tính một biểu thức ở grain được khai báo trong công thức, độc lập với các dimension đang hiển thị trong view. Table calculation tính trên các mark đã được tạo trong view, nên kết quả phụ thuộc vào bố cục, thứ tự, addressing và partitioning.

Khi thay đổi bố cục từ Region × Category sang Region × Category × Sub-Category, một FIXED LOD theo Region thường vẫn giữ nguyên tổng vùng. Table calculation có thể thay đổi tập mark mà nó tính qua, vì vậy tỷ lệ hoặc thứ hạng có thể thay đổi. FIXED LOD cũng chịu ảnh hưởng của thứ tự lọc và cách measure được tổng hợp trong view; không nên hiểu rằng FIXED luôn bất biến trong mọi tình huống.

Bài học này hướng dẫn **phân biệt FIXED LOD với table calculation khi thay đổi bố cục**. Bạn sẽ tạo ma trận doanh số theo khu vực và danh mục, tính tổng vùng bằng FIXED, tính tỷ trọng bằng table calculation, thử thêm/bớt dimension, thay đổi filter thường và context filter, rồi đối chiếu kết quả.

Sau bài học, bạn có thể:

- Giải thích FIXED LOD tính toán ở grain được chỉ định.
- Giải thích table calculation chạy trên các mark trong view.
- Phân biệt ảnh hưởng của bố cục view đến FIXED LOD và table calculation.
- Viết FIXED LOD theo Region và theo toàn bộ dữ liệu.
- Viết table calculation bằng WINDOW_SUM để tính tỷ trọng trong partition.
- Cấu hình addressing và partitioning khi dùng table calculation.
- Giải thích vì sao dimension filter thường không tác động đến FIXED LOD nhưng context filter có thể tác động.
- Phân biệt tổng vùng cố định với tỷ trọng trên tập mark đang hiển thị.
- Tránh cộng lặp giá trị FIXED LOD khi nó xuất hiện trên nhiều mark.
- Kiểm tra thay đổi grain, filter, subtotal và grand total.
- Chọn đúng cơ chế theo câu hỏi phân tích và kiểm chứng bằng dữ liệu mẫu.

Bài thuộc chương **Tableau LOD và thứ tự lọc** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng Orders có một dòng cho mỗi đơn hàng. Mỗi dòng có Order ID, Region, Category và Sales. Doanh số được tính bằng triệu VND. Dữ liệu có 8 đơn hàng thuộc ba khu vực và hai danh mục. Ví dụ không có đơn hàng bị trùng ID.

## 1. Hai cơ chế tính toán khác nhau

### 1.1. FIXED LOD

FIXED LOD cho phép tính một biểu thức ở cấp chi tiết được chỉ định, bất kể các dimension nào đang được đặt trong Rows, Columns hoặc Marks của view.

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Biểu thức tính tổng Sales ở cấp Region. Nếu view có Region và Category, giá trị tổng vùng vẫn được tính ở cấp Region rồi xuất hiện lặp lại trên các mark Category thuộc cùng vùng.

FIXED LOD trả lời câu hỏi: **giá trị cần được tính ở grain nào, bất kể view đang trình bày ở grain nào?**

### 1.2. Table calculation

Table calculation được tính trên các mark đã được tổng hợp và tạo trong view. Ví dụ:

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

Nếu Region là partition và Category là addressing, biểu thức tính doanh số của từng Category chia cho tổng doanh số các Category trong cùng Region.

Table calculation trả lời câu hỏi: **trên các mark đang có trong view, cần tính qua chiều nào và reset ở nhóm nào?**

### 1.3. So sánh nhanh

| Tiêu chí | FIXED LOD | Table calculation |
|---|---|---|
| Thời điểm tính | Trong quá trình truy vấn dữ liệu, theo thứ tự xử lý LOD | Sau khi dữ liệu được tổng hợp thành mark trong view |
| Grain | Khai báo trong biểu thức FIXED | Tập mark và cấu hình addressing/partitioning |
| Phụ thuộc dimension trong view | Không phụ thuộc trực tiếp vào dimension hiển thị | Phụ thuộc mạnh vào bố cục view |
| Khi thêm dimension | Giá trị ở grain FIXED thường giữ nguyên | Có thể tạo thêm mark và thay đổi kết quả |
| Khi đổi thứ tự Rows/Columns | Thường không đổi giá trị LOD ở cùng grain | Có thể đổi hướng hoặc thứ tự tính |
| Dimension filter | Thường không lọc FIXED | Thường lọc mark trước khi table calculation chạy |
| Context filter | Được áp dụng trước FIXED | Là một phần dữ liệu còn lại trước khi view được tạo |
| Ví dụ điển hình | Tổng doanh số cố định theo Region | Tỷ trọng các mark đang hiển thị trong Region |

Không có cơ chế nào luôn tốt hơn. Chọn theo định nghĩa nghiệp vụ và grain cần tính.

## 2. Bộ dữ liệu thực hành

Dùng bảng Orders:

| Order ID | Region | Category | Sales (triệu VND) |
|---|---|---|---:|
| O1001 | North | Furniture | 100 |
| O1002 | North | Technology | 200 |
| O1003 | North | Furniture | 50 |
| O1004 | South | Furniture | 150 |
| O1005 | South | Technology | 250 |
| O1006 | South | Technology | 100 |
| O1007 | East | Furniture | 120 |
| O1008 | East | Technology | 180 |

### 2.1. Tổng doanh số theo khu vực

| Region | Furniture | Technology | Tổng vùng |
|---|---:|---:|---:|
| North | 150 | 200 | 350 |
| South | 150 | 350 | 500 |
| East | 120 | 180 | 300 |
| **Tổng** | **420** | **730** | **1.150** |

Tổng doanh số toàn bộ là 1.150 triệu VND.

### 2.2. Tổng doanh số theo danh mục

- Furniture: 100 + 50 + 150 + 120 = 420.
- Technology: 200 + 250 + 100 + 180 = 730.

### 2.3. Grain của nguồn

Grain của bảng là một dòng cho một đơn hàng. Trong dữ liệu mẫu, mỗi đơn chỉ thuộc một Region và một Category.

Nếu nguồn thực tế là order-line fact, một đơn có thể có nhiều dòng và nhiều Category. Khi đó cần xác định grain trước khi dùng COUNT, COUNTD hoặc LOD. Không áp dụng kết quả đếm đơn trong ví dụ này cho một bảng chi tiết mà chưa kiểm tra khóa đơn.

## 3. Tạo view cơ sở Region × Category

### 3.1. Tạo ma trận

Trong Tableau Desktop:

1. Kết nối bảng Orders.
2. Kéo Region vào Rows.
3. Kéo Category vào Columns.
4. Kéo Sales vào Text trong Marks card.
5. Xác nhận phép tổng hợp là SUM(Sales).
6. Hiển thị grand total nếu cần.
7. Định dạng Sales theo triệu VND.

View cần có ba hàng Region và hai cột Category. Mỗi ô là doanh số của một cặp Region × Category.

### 3.2. Kiểm tra số liệu trước khi thêm LOD

Đối chiếu:

- North: 150 + 200 = 350.
- South: 150 + 350 = 500.
- East: 120 + 180 = 300.
- Furniture: 150 + 150 + 120 = 420.
- Technology: 200 + 350 + 180 = 730.
- Grand Total: 1.150.

Nếu tổng không khớp, kiểm tra quan hệ, join, grain và phép tổng hợp trước khi tiếp tục.

## 4. Tạo FIXED LOD theo Region

### 4.1. Calculated field Region Sales FIXED

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Tạo calculated field tên Region Sales FIXED.

Biểu thức nhóm dữ liệu theo Region rồi tính tổng Sales. Category không có trong FIXED clause, vì vậy Category trong view không làm thay đổi grain tính tổng vùng.

### 4.2. Hiển thị giá trị LOD trong view

Đưa Region Sales FIXED vào Text hoặc Tooltip. Nếu Tableau yêu cầu aggregate, dùng phép tổng hợp phù hợp như MIN:

~~~tableau
MIN([Region Sales FIXED])
~~~

Trong mỗi mark Region × Category, các dòng nguồn thuộc cùng Region có cùng giá trị Region Sales FIXED. MIN trả lại đúng giá trị tổng vùng đó.

Kết quả:

| Region | Furniture | Technology |
|---|---:|---:|
| North | 350 | 350 |
| South | 500 | 500 |
| East | 300 | 300 |

Giá trị được lặp trên các Category mark của cùng Region. Đây là hành vi đúng của FIXED ở grain Region.

### 4.3. Vì sao không dùng SUM cho tổng vùng ở ma trận này?

Nếu cộng Region Sales FIXED qua các dòng nguồn hoặc các mark Category, giá trị tổng vùng có thể bị lặp nhiều lần.

Ví dụ North có hai Category mark, mỗi mark hiển thị 350. Cộng hai ô thành 700 là đếm lặp tổng vùng.

MIN hoặc AVG có thể dùng để hiển thị một giá trị cố định ở cấp Region × Category vì mọi dòng trong mark đều mang cùng Region Sales FIXED. Nhưng không dùng MIN/AVG một cách máy móc ở grand total hoặc view không còn Region; khi nhiều vùng cùng xuất hiện trong một mark, MIN/AVG không còn đại diện cho tổng toàn công ty.

## 5. Tạo FIXED LOD cho tổng toàn bộ

### 5.1. Calculated field All Sales FIXED

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

Không khai báo dimension sau FIXED, nên biểu thức tính tổng Sales trên toàn bộ phạm vi dữ liệu còn lại sau các bước lọc được áp dụng trước FIXED.

### 5.2. Hiển thị tổng toàn bộ

~~~tableau
MIN([All Sales FIXED])
~~~

Với dữ liệu mẫu, giá trị là 1.150 triệu VND ở mỗi mark.

### 5.3. Tỷ trọng doanh số trên toàn công ty

~~~tableau
SUM([Sales]) / MIN([All Sales FIXED])
~~~

Kết quả ở mỗi ô là doanh số của Region × Category chia cho tổng doanh số toàn công ty.

| Region | Furniture | Technology |
|---|---:|---:|
| North | 13,04% | 17,39% |
| South | 13,04% | 30,43% |
| East | 10,43% | 15,65% |

Tổng sáu ô bằng 100% nếu không có mark bị ẩn hoặc filter làm thay đổi phạm vi numerator theo cách khác.

## 6. Tạo table calculation cho tỷ trọng Category trong Region

### 6.1. Calculated field Category Share of Region TC

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

Đặt tên Category Share of Region TC.

### 6.2. Cấu hình addressing và partitioning

Với Region trên Rows và Category trên Columns:

- Addressing: Category.
- Partitioning: Region.

Trong Edit Table Calculation → Specific Dimensions:

- Đánh dấu Category.
- Bỏ chọn Region.

WINDOW_SUM tính tổng các mark Category trong partition Region. Mỗi ô chia doanh số Category cho tổng Category của vùng đó.

### 6.3. Kết quả

| Region | Furniture | Technology | Tổng |
|---|---:|---:|---:|
| North | 42,86% | 57,14% | 100% |
| South | 30,00% | 70,00% | 100% |
| East | 40,00% | 60,00% | 100% |

### 6.4. Đối chiếu với FIXED LOD

Có thể tạo tỷ trọng theo FIXED:

~~~tableau
SUM([Sales]) / MIN([Region Sales FIXED])
~~~

Ở view Region × Category, kết quả giống table calculation vì:

- Numerator là doanh số của mark Region × Category.
- Denominator là tổng doanh số ở grain Region.
- Hai biểu thức đang được xem trong cùng tập dữ liệu và không có filter làm thay đổi khác biệt về phạm vi.

Kết quả giống nhau ở view này không có nghĩa hai cơ chế tương đương. Khi đổi filter hoặc bố cục, kết quả có thể khác.

## 7. Thử thay đổi bố cục view

### 7.1. Thêm Sub-Category

Giả sử nguồn có thêm Sub-Category và mỗi Category có nhiều nhóm con. Khi kéo Sub-Category vào Rows hoặc Columns:

- FIXED Region Sales vẫn được tính ở grain Region.
- Mỗi Sub-Category mark trong cùng Region có thể lặp lại tổng Region.
- Table calculation sẽ chạy trên tập mark mới.
- Nếu addressing vẫn theo Category nhưng Sub-Category cũng tạo mark, cần xác định rõ phép tính có đi qua Sub-Category hay không.

Nếu muốn tỷ trọng Sub-Category trong Region, cấu hình addressing theo Sub-Category và partition theo Region (có thể cần giữ Category trong thứ tự duyệt nếu có hierarchy). Kiểm tra kết quả theo đúng grain của mark.

### 7.2. Thêm Product vào view

Khi thêm Product:

- FIXED Region vẫn không tính lại theo Product.
- Giá trị Region Sales FIXED lặp trên nhiều mark Product.
- Table calculation có thêm mark và có thể tính tỷ trọng theo Product, theo Category hoặc qua toàn bộ các mark tùy Specific Dimensions.

Không để table calculation tự chọn hướng theo bố cục mà không kiểm tra.

### 7.3. Bỏ Category khỏi view

Nếu chỉ còn Region trên Rows:

- FIXED Region Sales vẫn là 350, 500 và 300.
- Table calculation tỷ trọng Category không còn các mark Category để tính qua.
- Table calculation có thể không còn ý nghĩa hoặc cần được cấu hình lại theo dimension còn lại.

Điểm quan trọng: FIXED giữ grain khai báo; table calculation phụ thuộc vào mark có trong view.

### 7.4. Bỏ Region khỏi view

Nếu chỉ còn Category, mỗi mark Category chứa dữ liệu của nhiều Region.

Region Sales FIXED vẫn có giá trị ở cấp từng dòng nguồn, nhưng MIN(Region Sales FIXED) tại mark Category sẽ lấy giá trị nhỏ nhất trong các vùng có dữ liệu thuộc Category đó. Nó không phải tổng vùng và cũng không phải tổng toàn công ty.

Trong trường hợp cần tỷ trọng Category trên tổng công ty, dùng All Sales FIXED:

~~~tableau
SUM([Sales]) / MIN([All Sales FIXED])
~~~

Bố cục view có thể thay đổi cách tổng hợp một LOD field ở mark, dù bản thân biểu thức FIXED không đổi. Luôn phân biệt **grain tính của LOD** với **aggregation dùng để hiển thị LOD trong view**.

## 8. Thay đổi filter: Dimension filter và Context filter

### 8.1. Thứ tự xử lý có liên quan đến FIXED

Một dạng đơn giản hóa của Tableau order of operations:

1. Extract filters.
2. Data source filters.
3. Context filters.
4. FIXED LOD expressions.
5. Dimension filters.
6. INCLUDE/EXCLUDE LOD expressions.
7. Measure filters.
8. Table calculations.
9. Table calculation filters.

Thứ tự có thể có thêm các bước khác tùy loại nguồn và tính năng, nhưng điểm cần nhớ ở bài này là FIXED được tính sau context filters và trước dimension filters thông thường; table calculation chạy trên các mark sau khi view đã được tạo.

### 8.2. Lọc Category = Furniture bằng dimension filter thường

Thêm filter Category và chỉ giữ Furniture. Với dữ liệu mẫu:

| Region | Furniture Sales | Region Sales FIXED |
|---|---:|---:|
| North | 150 | 350 |
| South | 150 | 500 |
| East | 120 | 300 |

Dimension filter thường loại Technology khỏi view sau khi FIXED đã được tính. Vì vậy Region Sales FIXED vẫn bao gồm cả Furniture và Technology.

Tỷ trọng FIXED:

- North: 150 / 350 = 42,86%.
- South: 150 / 500 = 30,00%.
- East: 120 / 300 = 40,00%.

Đây là tỷ trọng Furniture trong tổng doanh số toàn danh mục của từng vùng.

### 8.3. Table calculation sau dimension filter

Với Category Share of Region TC, sau khi chỉ còn Furniture, mỗi partition Region chỉ còn một mark Category.

WINDOW_SUM trong mỗi partition bằng chính doanh số Furniture đang hiển thị. Vì vậy:

- North: 150 / 150 = 100%.
- South: 150 / 150 = 100%.
- East: 120 / 120 = 100%.

Table calculation trả lời câu hỏi “Furniture chiếm bao nhiêu phần trăm trong tập Category đang hiển thị của vùng?”. Vì chỉ có một Category hiển thị, kết quả là 100%.

### 8.4. Chuyển Category filter thành Context filter

Nhấp phải filter Category và chọn Add to Context. Context filter được áp dụng trước FIXED LOD.

Khi chỉ giữ Furniture trong context:

- Region Sales FIXED được tính lại chỉ trên Furniture.
- North = 150.
- South = 150.
- East = 120.
- Tỷ trọng Furniture theo FIXED trở thành 100% ở cả ba vùng.

Như vậy cùng một filter Category có thể tạo kết quả khác nhau tùy nó là dimension filter thường hay context filter.

### 8.5. Bảng so sánh

| Kịch bản | Region Sales FIXED | FIXED share | Table calc share |
|---|---|---|---|
| Không filter Category | Tổng mọi Category trong Region | Tỷ trọng Category trên tổng vùng | Tỷ trọng Category trong partition đang hiển thị |
| Dimension filter = Furniture | Vẫn gồm mọi Category | Furniture / tổng vùng | 100% trong mỗi Region |
| Context filter = Furniture | Chỉ gồm Furniture | 100% | 100% |

Đây là một trong những lý do quan trọng nhất để hiểu thứ tự lọc trước khi chọn LOD hay table calculation.

## 9. So sánh khi thay đổi bố cục và filter

### 9.1. Bảng quyết định

| Thay đổi | FIXED theo Region | Table calculation |
|---|---|---|
| Thêm Category vào view | Tổng vùng vẫn ở grain Region | Tập mark thay đổi |
| Thêm Sub-Category | Tổng vùng không đổi nếu filter/order không đổi | Có thể tính trên các mark chi tiết hơn |
| Bỏ Region khỏi view | LOD vẫn được tính theo Region ở cấp dữ liệu, nhưng aggregation hiển thị có thể không còn đúng nghĩa tổng vùng | Partition theo Region có thể mất hoặc phải cấu hình lại |
| Đổi Category từ Columns sang Rows | Giá trị LOD không đổi | Addressing có thể thay đổi theo cấu hình Compute Using |
| Dimension filter Category | FIXED thường không bị ảnh hưởng | Mark bị lọc trước khi table calculation chạy |
| Context filter Category | FIXED bị ảnh hưởng | Tập mark cũng bị giới hạn |
| Đổi sort order | Giá trị FIXED không đổi | Các phép tính phụ thuộc thứ tự như LOOKUP có thể đổi |

### 9.2. Không đồng nhất “FIXED không đổi” với “kết quả view không đổi”

FIXED LOD giữ grain trong biểu thức. Nhưng kết quả được hiển thị còn phụ thuộc vào:

- Các dòng dữ liệu còn lại sau filter trước FIXED.
- Aggregation dùng cho LOD field.
- Dimension nào tạo mark.
- Có bao nhiêu giá trị FIXED cùng xuất hiện trong một mark.
- Subtotal và grand total.

Ví dụ bỏ Region khỏi view rồi dùng MIN(Region Sales FIXED) không trả về tổng công ty. Đây là lỗi aggregation, không phải lỗi FIXED.

### 9.3. Không đồng nhất “table calculation thay đổi” với “công thức sai”

Table calculation được thiết kế để chạy trên mark trong view. Khi thêm/bớt dimension, tập mark thay đổi; kết quả có thể đổi đúng theo định nghĩa mới.

Nếu nghiệp vụ muốn tỷ trọng trên tổng vùng bất kể Sub-Category có được hiển thị hay không, FIXED theo Region thường phù hợp hơn. Nếu nghiệp vụ muốn tỷ trọng trên tập mark hiện đang được trình bày, table calculation phù hợp hơn.

## 10. INCLUDE và EXCLUDE nằm ở đâu?

Bài tập trung vào FIXED và table calculation, nhưng cần biết Tableau còn có INCLUDE và EXCLUDE LOD.

- FIXED chỉ định chính xác dimension để tính, độc lập với dimension trong view.
- INCLUDE bổ sung dimension chi tiết vào grain tính so với view.
- EXCLUDE loại một hoặc nhiều dimension khỏi grain của view.

INCLUDE và EXCLUDE được xử lý sau dimension filters thông thường, khác với FIXED. Chúng có thể phù hợp khi cần tính ở grain chi tiết hơn hoặc tổng hợp hơn so với view.

Không thay thế FIXED bằng INCLUDE/EXCLUDE chỉ vì cú pháp trông gần giống. Hãy xác định grain và thứ tự filter cần thiết.

## 11. Kiểm tra subtotal và grand total

### 11.1. LOD field bị lặp trong subtotal

Ở Region × Category, Region Sales FIXED lặp trên các Category. Khi subtotal theo Region, nếu dùng SUM trên giá trị LOD ở cấp dòng nguồn, có thể bị nhân lên theo số dòng hoặc số Category.

Dùng MIN hoặc AVG chỉ khi tất cả dòng trong phạm vi subtotal thực sự có cùng giá trị FIXED. Kiểm tra mỗi Region có một giá trị duy nhất trước khi dùng cách này.

### 11.2. Grand total có nhiều Region

Tại grand total, nhiều giá trị Region Sales FIXED cùng tồn tại. MIN sẽ trả về tổng vùng nhỏ nhất, không phải tổng toàn công ty. AVG trả về trung bình các giá trị vùng theo cách trọng số phụ thuộc số dòng, không nhất thiết là trung bình vùng.

Nếu cần tổng doanh số toàn công ty, dùng measure phù hợp như SUM(Sales) hoặc All Sales FIXED theo định nghĩa và filter order cần thiết.

### 11.3. Table calculation và grand total

Grand total của table calculation có thể được tính trên các mark hoặc theo cơ chế tổng hợp riêng của visual. Không mặc định grand total bằng tổng các tỷ lệ hiển thị.

Kiểm tra xem total cần là:

- Tỷ lệ của tổng doanh số.
- Trung bình tỷ lệ các vùng.
- Tổng các giá trị phần trăm.
- Tỷ lệ trên các mark đang hiển thị.

Đây là các câu hỏi nghiệp vụ khác nhau và cần công thức khác nhau.

## 12. Chọn FIXED hay table calculation theo câu hỏi

### 12.1. Chọn FIXED khi cần grain ổn định

Ví dụ:

- Tổng doanh số mỗi Region, dù view có thêm Category hoặc Product.
- Ngày mua đầu tiên của mỗi Customer.
- Doanh thu trọn đời ở cấp Customer.
- Số đơn đầu tiên theo khách hàng.
- Tỷ trọng một nhóm trong tổng cố định của vùng, không phụ thuộc dimension hiển thị.

FIXED phù hợp khi grain nghiệp vụ phải ổn định khi người thiết kế thay đổi bố cục.

### 12.2. Chọn table calculation khi cần tính trên view

Ví dụ:

- Running total theo tháng trong từng Region.
- Rank Category trong từng Region.
- Percent of total trong các mark đang hiển thị.
- Chênh lệch so với mark trước.
- Moving average trên các tháng đang được trình bày.

Table calculation phù hợp khi câu hỏi phụ thuộc thứ tự, cửa sổ hoặc tập mark trong view.

### 12.3. Câu hỏi quyết định

Trước khi viết công thức, hãy hỏi:

1. Grain cần tính có cố định theo nghiệp vụ không?
2. Kết quả có phải thay đổi khi thêm/bớt dimension trong view không?
3. Dimension filter có được phép thay đổi mẫu số không?
4. Cần tính trên toàn bộ dữ liệu, dữ liệu đã lọc hay chỉ các mark đang hiển thị?
5. Phép tính có cần thứ tự, mark trước/sau hoặc cửa sổ không?

Nếu câu trả lời liên quan đến grain cố định, cân nhắc FIXED. Nếu liên quan đến thứ tự hoặc mark đang hiển thị, cân nhắc table calculation.

## 13. Quy trình kiểm thử khi thay đổi bố cục

1. **Ghi grain hiện tại:** ví dụ một mark là Region × Category.
2. **Tạo baseline:** lưu SUM(Sales), Region Sales FIXED và table calculation.
3. **Ghi filter:** phân biệt dimension filter và context filter.
4. **Thay một dimension:** thêm Sub-Category hoặc Product.
5. **Kiểm tra LOD:** xác nhận FIXED vẫn ở grain đã khai báo.
6. **Kiểm tra aggregation:** bảo đảm không cộng lặp giá trị LOD.
7. **Kiểm tra table calculation:** mở Edit Table Calculation và xem Specific Dimensions.
8. **Kiểm tra partition:** xác nhận phép tính reset đúng nhóm.
9. **Thử filter thường:** quan sát FIXED và table calculation thay đổi ra sao.
10. **Thử context filter:** xác nhận FIXED được tính lại theo dữ liệu còn lại.
11. **Đối soát:** so sánh với số liệu tính tay.
12. **Tài liệu hóa:** ghi rõ công thức, grain, filter order và ý nghĩa subtotal/grand total.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Nghĩ FIXED luôn thay đổi theo dimension trong view

FIXED không tự thêm Category hoặc Sub-Category vào grain khi các dimension đó được đưa vào view. Chỉ những dimension trong FIXED clause xác định grain.

### 14.2. Nghĩ FIXED không bao giờ bị filter tác động

FIXED chịu ảnh hưởng của extract filter, data source filter và context filter. Dimension filter thông thường được áp dụng sau FIXED nên không làm thay đổi kết quả FIXED theo cùng cách.

### 14.3. Dùng SUM cho LOD value bị lặp

Nếu Region Sales FIXED lặp trên mỗi Category, SUM có thể đếm lặp. Dùng MIN/AVG khi cùng một giá trị lặp trong mark, hoặc thiết kế phép tổng hợp khác phù hợp với grain.

### 14.4. Dùng table calculation nhưng không kiểm tra Specific Dimensions

Khi thêm dimension, addressing và partitioning có thể không còn đúng ý định. Mở Edit Table Calculation để xác nhận.

### 14.5. So sánh hai công thức trên hai tập dữ liệu khác nhau

Nếu một công thức dùng dimension filter còn công thức kia dùng context filter, chúng không còn cùng phạm vi. Ghi rõ loại filter trước khi kết luận.

### 14.6. Bỏ dimension partition khỏi view

Table calculation cần các mark và dimension để xác định partition. Khi bỏ Region, table calculation theo Region có thể không còn ý nghĩa như trước.

### 14.7. Grand total bị sai do MIN hoặc AVG

MIN/AVG chỉ an toàn khi giá trị LOD lặp giống nhau trong phạm vi mark cần hiển thị. Grand total chứa nhiều Region có thể làm phép tổng hợp này trả về một kết quả không đại diện.

### 14.8. Nhầm table calculation filter với dimension filter

Table calculation filter được áp dụng sau khi table calculation đã tính. Dimension filter thường loại dữ liệu trước khi table calculation chạy. Hai loại filter có thể tạo kết quả khác nhau.

## 15. Bài tập thực hành

Dùng bảng Orders ở mục 2, với Region × Category và các giá trị doanh số đã cho.

### Bài 1 — Viết FIXED LOD

Tạo calculated field Region Sales FIXED bằng FIXED theo Region. Nêu kết quả cho North, South và East.

### Bài 2 — Viết table calculation

Tạo Category Share of Region TC bằng WINDOW_SUM. Cấu hình addressing và partitioning phù hợp. Tính tỷ trọng Furniture và Technology của South.

### Bài 3 — So sánh hai cách tính

Tạo Category Share of Region bằng SUM(Sales) chia cho MIN(Region Sales FIXED). Giải thích vì sao kết quả ban đầu giống table calculation.

### Bài 4 — Thay đổi bố cục

Thêm Sub-Category vào view. Dự đoán điều gì xảy ra với Region Sales FIXED và table calculation. Nêu addressing cần kiểm tra lại.

### Bài 5 — Dimension filter

Chỉ giữ Category = Furniture bằng dimension filter thường. Tính lại:

- Region Sales FIXED.
- FIXED share của Furniture.
- Table calculation share của Furniture.

Giải thích vì sao ba kết quả không giống nhau.

### Bài 6 — Context filter

Chuyển Category filter thành context filter. Tính lại Region Sales FIXED và giải thích vì sao giá trị thay đổi.

### Bài 7 — Bỏ Region khỏi view

Nếu chỉ còn Category, vì sao MIN(Region Sales FIXED) không còn là tổng vùng hoặc tổng công ty? Nêu công thức phù hợp nếu cần tỷ trọng trên tổng công ty.

### Bài 8 — Grand total

Giải thích vì sao không thể cộng các giá trị Region Sales FIXED đang lặp ở Category marks để lấy tổng doanh số toàn công ty. Nêu cách đối soát đúng.

## 16. Gợi ý tự đối chiếu

### Bài 1

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Kết quả:

- North = 350.
- South = 500.
- East = 300.

### Bài 2

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

Cấu hình addressing Category, partitioning Region.

South:

- Furniture = 150 / (150 + 350) = 30%.
- Technology = 350 / (150 + 350) = 70%.

### Bài 3

~~~tableau
SUM([Sales]) / MIN([Region Sales FIXED])
~~~

Kết quả giống table calculation khi view là Region × Category, không có filter làm thay đổi phạm vi và MIN đang lấy cùng một Region total lặp trên các dòng thuộc mark đó.

### Bài 4

Region Sales FIXED vẫn được tính ở grain Region. Giá trị đó lặp trên các mark Sub-Category trong cùng vùng. Table calculation có thêm mark và phải được cấu hình addressing theo Sub-Category hoặc chiều cần phân tích; partition vẫn là Region nếu muốn reset ở từng vùng.

### Bài 5

Với dimension filter Category = Furniture:

| Region | Furniture Sales | Region Sales FIXED | FIXED share | Table calc share |
|---|---:|---:|---:|---:|
| North | 150 | 350 | 42,86% | 100% |
| South | 150 | 500 | 30,00% | 100% |
| East | 120 | 300 | 40,00% | 100% |

FIXED được tính trước dimension filter thường; table calculation chỉ thấy Furniture mark còn lại trong mỗi partition.

### Bài 6

Khi Category = Furniture là context filter, FIXED được tính trên dữ liệu đã lọc:

- North = 150.
- South = 150.
- East = 120.

FIXED share và table calculation share đều bằng 100% vì chỉ còn Furniture.

### Bài 7

Khi bỏ Region, mỗi Category mark có thể chứa nhiều Region Sales FIXED khác nhau. MIN chọn giá trị nhỏ nhất trong các vùng thuộc Category đó, không phải tổng vùng hay tổng công ty.

Nếu cần tỷ trọng trên tổng công ty:

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

~~~tableau
SUM([Sales]) / MIN([All Sales FIXED])
~~~

### Bài 8

Region Sales FIXED được lặp trên mỗi Category mark. Cộng các giá trị lặp sẽ nhân đôi hoặc nhân nhiều lần tổng vùng. Đối soát tổng công ty bằng SUM(Sales) ở view tổng phù hợp hoặc dùng All Sales FIXED theo filter order mong muốn. Kiểm tra tổng gốc là 1.150 triệu VND.

## Ghi nhớ để áp dụng

FIXED LOD tính ở grain được khai báo và không tự thay đổi grain khi thêm dimension vào view. Table calculation tính trên các mark đang hiển thị, vì vậy bố cục, addressing, partitioning, thứ tự sort và filter có thể làm kết quả thay đổi.

Tuy nhiên, FIXED vẫn chịu ảnh hưởng của các filter được áp dụng trước nó, đặc biệt là context filter; cách tổng hợp LOD field trong view cũng có thể làm kết quả hiển thị sai nếu giá trị bị lặp. Table calculation thường dùng tập mark sau dimension filter, nên tỷ trọng trên các mark còn lại có thể trở thành 100% khi chỉ còn một mark trong partition.

Trước khi phát hành, hãy xác nhận: **grain FIXED có đúng câu hỏi nghiệp vụ không? table calculation đang address và partition đúng chưa? dimension filter hay context filter đang được dùng? LOD value có bị cộng lặp không? subtotal và grand total có đúng định nghĩa không?**
