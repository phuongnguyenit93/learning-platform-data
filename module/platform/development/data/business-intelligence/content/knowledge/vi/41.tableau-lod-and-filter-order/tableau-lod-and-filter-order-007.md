# Kiểm tra kết quả FIXED trước và sau khi chuyển bộ lọc thành bộ lọc ngữ cảnh

## 1. Vì sao cùng một công thức FIXED lại cho kết quả khác?

Trong Tableau, FIXED Level of Detail (LOD) tính toán ở cấp độ được khai báo trong biểu thức, không phụ thuộc trực tiếp vào các dimension đang đặt trên Rows, Columns hoặc Marks. Tuy nhiên, FIXED vẫn chịu ảnh hưởng của một số bộ lọc ở những bước được thực thi trước nó.

Điểm cần nhớ:

- Extract Filter, Data Source Filter và Context Filter được áp dụng trước FIXED.
- Dimension Filter thông thường được áp dụng sau FIXED.
- Vì vậy, một dimension filter thông thường có thể lọc các mark đang hiển thị nhưng không làm thay đổi giá trị FIXED.
- Khi chuyển dimension filter đó thành Context Filter, tập dữ liệu đầu vào của FIXED thay đổi và kết quả có thể thay đổi theo.

Điều này thường gây bất ngờ khi tính:

- Tỷ trọng doanh thu của một khu vực trên tổng doanh thu.
- Doanh thu trọn đời của khách hàng.
- Số đơn của khách hàng trong kỳ.
- Top N khách hàng trong một thành phố hoặc phân khúc.
- Ngưỡng đủ điều kiện dựa trên tổng doanh thu hoặc số giao dịch.

Bài học này hướng dẫn cách kiểm tra cùng một công thức FIXED trước và sau khi dùng **Add to Context**, đọc kết quả theo đúng câu hỏi kinh doanh và tránh thay đổi định nghĩa KPI ngoài ý muốn.

Bài thuộc chương **Tableau LOD và thứ tự lọc** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vị trí của FIXED LOD trong thứ tự thực thi filter.
2. Phân biệt dimension filter thông thường với context filter.
3. Tạo công thức FIXED để tính tổng doanh thu toàn bộ dữ liệu.
4. Kiểm tra kết quả trước và sau khi chọn Add to Context.
5. Giải thích vì sao tử số và mẫu số thay đổi khác nhau.
6. Dùng FIXED theo Customer hoặc Region để phân tích ở cấp đối tượng.
7. Xử lý tình huống Top N phụ thuộc một bộ lọc nền.
8. Phân biệt FIXED với INCLUDE và EXCLUDE.
9. Đánh giá tác động hiệu năng khi dùng context filter.
10. Thiết kế test case để xác nhận kết quả LOD và filter context.

## 2. Hiểu đúng FIXED LOD

LOD là viết tắt của Level of Detail. Biểu thức LOD cho phép xác định cấp độ mà Tableau thực hiện phép tổng hợp, có thể khác cấp độ đang hiển thị trong view.

Cú pháp tổng quát:

~~~tableau
{ FIXED [Dimension 1], [Dimension 2] : AGGREGATE([Measure]) }
~~~

Ví dụ:

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Biểu thức tính tổng Sales ở cấp Region, dù view đang hiển thị Region, Category, Product hay một tổ hợp dimension khác.

FIXED có thể khai báo một hoặc nhiều dimension. Nếu không khai báo dimension sau FIXED, biểu thức tính ở cấp tổng thể của tập dữ liệu đang được đưa vào bước FIXED:

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

Biểu thức trên tạo một giá trị tổng Sales ở cấp toàn bộ dữ liệu trong phạm vi các filter đã được thực thi trước FIXED.

### 2.1. FIXED không có nghĩa là bỏ qua mọi filter

Một hiểu nhầm thường gặp là FIXED luôn tính trên toàn bộ dữ liệu nguồn bất kể filter nào.

Thực tế, FIXED bỏ qua các filter trong view được thực thi sau nó, đặc biệt là dimension filter thông thường. FIXED vẫn chịu ảnh hưởng của:

- Extract filters.
- Data source filters.
- Context filters.

Do đó, khi kết quả FIXED không đổi sau khi chọn một dimension filter, hãy kiểm tra xem filter đó đang là context hay filter thông thường.

### 2.2. FIXED không phụ thuộc dimension trong view

Giả sử view có:

- Region trên Rows.
- Category trên Columns.
- SUM(Sales) trên Text.

Nếu dùng:

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Tableau tính tổng doanh thu theo Region, không tính riêng theo từng Category trong view. Giá trị Region-level có thể lặp lại trên các mark thuộc cùng Region.

Nếu dùng:

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

Tableau tính một tổng chung cho toàn bộ phạm vi dữ liệu đầu vào của FIXED.

## 3. Thứ tự thực thi filter trong Tableau

Khi xây dựng view, Tableau xử lý các loại filter theo một thứ tự xác định. Thứ tự khái quát liên quan đến LOD như sau:

1. Extract Filters.
2. Data Source Filters.
3. Context Filters.
4. FIXED LOD Expressions.
5. Dimension Filters.
6. INCLUDE và EXCLUDE LOD Expressions.
7. Measure Filters.
8. Table Calculation Filters.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Extract Filters"] --> B["Data Source Filters"]
    B --> C["Context Filters"]
    C --> D["FIXED LOD"]
    D --> E["Dimension Filters"]
    E --> F["INCLUDE / EXCLUDE LOD"]
    F --> G["Measure Filters"]
    G --> H["Table Calculation Filters"]
    H --> I["View / Marks hiển thị"]
~~~

Điểm trọng tâm của bài:

- Context Filter nằm trước FIXED.
- Dimension Filter thông thường nằm sau FIXED.
- Chuyển một dimension filter thành context filter sẽ thay đổi thứ tự của nó so với FIXED.

### 3.1. Dimension Filter thông thường

Dimension Filter thông thường giới hạn các thành viên được hiển thị trong view. Ví dụ chọn Category = Furniture sẽ chỉ giữ các mark Furniture sau bước FIXED.

Nếu FIXED đang tính tổng doanh thu toàn bộ dữ liệu, mẫu số đó vẫn bao gồm các Category khác vì FIXED đã được tính trước dimension filter.

### 3.2. Context Filter

Context Filter tạo tập dữ liệu nền cho các filter và phép tính được thực thi sau nó. FIXED sẽ tính trên tập dữ liệu đã được giới hạn bởi context.

Ví dụ chọn Category = Furniture và chuyển thành context:

- Dữ liệu Technology bị loại khỏi tập đầu vào FIXED.
- Dữ liệu Office Supplies bị loại khỏi tập đầu vào FIXED.
- FIXED tổng doanh thu toàn cục chỉ còn doanh thu Furniture.

Context filter thường được dùng khi cần một filter chạy trước filter khác hoặc trước FIXED.

### 3.3. INCLUDE và EXCLUDE nằm ở đâu?

INCLUDE và EXCLUDE được đánh giá sau dimension filters. Vì vậy chúng thường phản ứng với dimension filter thông thường theo thứ tự thực thi.

Không tự động thay FIXED bằng INCLUDE hoặc EXCLUDE chỉ để làm filter thay đổi kết quả. Ba loại LOD có ý nghĩa grain khác nhau:

- FIXED chỉ dùng các dimension khai báo trong biểu thức.
- INCLUDE bổ sung dimension vào grain của view.
- EXCLUDE loại dimension khỏi grain của view.

Chỉ thay loại LOD khi cách tính mới vẫn trả lời đúng câu hỏi nghiệp vụ.

## 4. Bộ dữ liệu mẫu để kiểm tra trước và sau Context Filter

Dùng bảng Sales có một dòng cho mỗi giao dịch:

| Order ID | Region | Category | Sales |
|---|---|---|---:|
| O001 | North | Furniture | 100 |
| O002 | North | Technology | 300 |
| O003 | North | Office Supplies | 50 |
| O004 | South | Furniture | 200 |
| O005 | South | Technology | 100 |
| O006 | South | Office Supplies | 150 |
| O007 | West | Furniture | 50 |
| O008 | West | Technology | 100 |
| O009 | West | Office Supplies | 100 |

Đơn vị Sales: triệu VND.

Tổng theo Region:

| Region | Total Sales |
|---|---:|
| North | 450 |
| South | 450 |
| West | 250 |
| **Grand Total** | **1.150** |

Tổng theo Category:

| Category | Total Sales |
|---|---:|
| Furniture | 350 |
| Technology | 500 |
| Office Supplies | 300 |
| **Grand Total** | **1.150** |

Các tổng kiểm tra:

- North = 100 + 300 + 50 = 450.
- South = 200 + 100 + 150 = 450.
- West = 50 + 100 + 100 = 250.
- Furniture = 100 + 200 + 50 = 350.
- Tổng toàn bộ = 450 + 450 + 250 = 1.150.

## 5. Tạo công thức FIXED tổng doanh thu

Trong Tableau Desktop, tạo calculated field có tên **All Sales - FIXED**.

Công thức:

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

Field này tính tổng Sales ở cấp toàn bộ dữ liệu sau các filter được thực thi trước FIXED.

Tiếp theo, tạo calculated field có tên **Sales Share of All Data**:

~~~tableau
SUM([Sales]) / ATTR([All Sales - FIXED])
~~~

Định dạng field thành Percentage với hai chữ số thập phân.

Dùng ATTR để lấy giá trị FIXED đang lặp lại trong các mark của view. Với công thức FIXED tổng thể, giá trị này phải nhất quán giữa các mark trong cùng phạm vi tính.

### 5.1. Tạo view kiểm tra

1. Mở worksheet mới.
2. Kéo Region vào Rows.
3. Kéo Sales vào Text trên Marks, giữ phép tổng hợp SUM.
4. Kéo Sales Share of All Data vào Text hoặc Tooltip.
5. Hiển thị SUM(Sales) và Sales Share để đối chiếu.
6. Chưa thêm filter Category.

Kết quả ban đầu:

| Region | SUM(Sales) | All Sales - FIXED | Sales Share |
|---|---:|---:|---:|
| North | 450 | 1.150 | 39,13% |
| South | 450 | 1.150 | 39,13% |
| West | 250 | 1.150 | 21,74% |
| **Total** | **1.150** | | **100,00%** |

Khi chưa có filter Category, tử số theo từng Region và mẫu số tổng thể đều sử dụng toàn bộ dữ liệu.

## 6. Thêm Category Filter thông thường

Bây giờ muốn xem riêng Furniture:

1. Kéo Category vào Filters.
2. Chọn Furniture.
3. Giữ Category là dimension filter thông thường.
4. Không chọn Add to Context.
5. Quan sát SUM(Sales), All Sales - FIXED và Sales Share.

Kết quả:

| Region | SUM(Sales) sau filter | All Sales - FIXED | Sales Share |
|---|---:|---:|---:|
| North | 100 | 1.150 | 8,70% |
| South | 200 | 1.150 | 17,39% |
| West | 50 | 1.150 | 4,35% |
| **Total Furniture** | **350** | | **30,43%** |

Điều gì đã xảy ra?

- Category filter loại Technology và Office Supplies khỏi các mark trong view.
- SUM(Sales) chỉ còn doanh thu Furniture.
- FIXED được tính trước dimension filter, nên All Sales - FIXED vẫn bằng 1.150.
- Sales Share đo tỷ trọng doanh thu Furniture của từng Region trên tổng doanh thu tất cả Category.

Ví dụ North:

\[
100 / 1.150 = 8,70\%
\]

South:

\[
200 / 1.150 = 17,39\%
\]

West:

\[
50 / 1.150 = 4,35\%
\]

Tổng tỷ trọng đang hiển thị chỉ bằng 30,43%, không phải 100%. Đây không phải lỗi công thức nếu câu hỏi là: “Doanh thu Furniture ở từng vùng chiếm bao nhiêu phần trăm tổng doanh thu toàn doanh nghiệp?”

### 6.1. Vì sao mẫu số không đổi?

FIXED đã được tính trước dimension filter. Khi Category = Furniture được áp dụng sau đó, nó chỉ giới hạn những mark được hiển thị và phần SUM(Sales) ở tử số.

Mẫu số All Sales - FIXED vẫn chứa doanh thu của:

- Furniture: 350.
- Technology: 500.
- Office Supplies: 300.

Do đó:

\[
350 + 500 + 300 = 1.150
\]

## 7. Chuyển Category thành Context Filter

Bây giờ câu hỏi kinh doanh thay đổi:

“Trong nhóm Furniture, mỗi Region đóng góp bao nhiêu phần trăm doanh thu Furniture?”

Lúc này mẫu số cần là 350, không phải 1.150.

Thực hiện:

1. Giữ Category = Furniture trên Filters shelf.
2. Nhấp chuột phải vào pill Category.
3. Chọn **Add to Context**.
4. Quan sát pill Category chuyển sang màu xám và nằm ở phần trên của Filters shelf.
5. Giữ nguyên các calculated field.
6. Đọc lại kết quả.

Kết quả sau khi Category trở thành Context Filter:

| Region | SUM(Sales) | All Sales - FIXED | Sales Share |
|---|---:|---:|---:|
| North | 100 | 350 | 28,57% |
| South | 200 | 350 | 57,14% |
| West | 50 | 350 | 14,29% |
| **Total Furniture** | **350** | | **100,00%** |

Mẫu số đã thay đổi:

- Trước Context: 1.150.
- Sau Context: 350.

Tử số của từng Region vẫn giữ nguyên vì Category = Furniture trong cả hai trường hợp.

Tỷ trọng mới:

\[
North = 100 / 350 = 28,57\%
\]

\[
South = 200 / 350 = 57,14\%
\]

\[
West = 50 / 350 = 14,29\%
\]

Tổng tỷ trọng:

\[
28,57\% + 57,14\% + 14,29\% = 100\%
\]

### 7.1. Điều gì đã thay đổi trong pipeline?

Trước khi chuyển thành Context:

~~~text
Tất cả dữ liệu
    ↓
FIXED tổng Sales = 1.150
    ↓
Category dimension filter = Furniture
    ↓
View chỉ còn Furniture
    ↓
Tỷ trọng dùng mẫu số 1.150
~~~

Sau khi chuyển thành Context:

~~~text
Tất cả dữ liệu
    ↓
Category Context Filter = Furniture
    ↓
FIXED tổng Sales = 350
    ↓
View chỉ còn Furniture
    ↓
Tỷ trọng dùng mẫu số 350
~~~

Công thức FIXED không đổi. Tập dữ liệu đầu vào tại thời điểm FIXED được đánh giá đã thay đổi.

## 8. So sánh trực tiếp hai kết quả

| Region | Doanh thu Furniture | Tỷ trọng trước Context | Tỷ trọng sau Context |
|---|---:|---:|---:|
| North | 100 | 8,70% | 28,57% |
| South | 200 | 17,39% | 57,14% |
| West | 50 | 4,35% | 14,29% |
| **Tổng** | **350** | **30,43%** | **100,00%** |

Hai kết quả đều có thể đúng. Chúng trả lời hai câu hỏi khác nhau:

- **Trước Context:** Doanh thu Furniture của từng Region chiếm bao nhiêu phần trăm tổng doanh thu toàn bộ Category?
- **Sau Context:** Doanh thu Furniture của từng Region chiếm bao nhiêu phần trăm tổng doanh thu Furniture?

Không nên mặc định tỷ trọng phải cộng thành 100% sau mọi filter. Mẫu số phải phù hợp với phạm vi mà KPI muốn so sánh.

## 9. Khôi phục trạng thái filter ban đầu

Để quay lại phép tính ban đầu:

1. Nhấp chuột phải vào pill Category màu xám trên Filters shelf.
2. Chọn **Remove from Context**.
3. Category trở thành dimension filter thông thường.
4. Quan sát All Sales - FIXED quay lại 1.150.
5. Xác minh Sales Share quay lại 8,70%, 17,39% và 4,35%.

Không cần xóa calculated field hoặc tạo công thức mới. Chỉ thay đổi loại filter và kiểm tra lại kết quả.

Nếu đã chỉnh nhiều filter, hãy ghi lại trạng thái trước khi thử nghiệm để có thể khôi phục đúng cấu hình.

## 10. FIXED theo Region thay vì tổng toàn bộ dữ liệu

Không phải lúc nào mẫu số cũng là tổng toàn doanh nghiệp.

Tạo calculated field **Sales by Region - FIXED**:

~~~tableau
{ FIXED [Region] : SUM([Sales]) }
~~~

Field này tính tổng Sales theo từng Region. Nếu view có thêm Category, giá trị Region-level có thể được lặp lại trên từng Category của Region đó.

Tạo field **Category Share within Region**:

~~~tableau
SUM([Sales]) / ATTR([Sales by Region - FIXED])
~~~

Với dữ liệu mẫu, nếu xem từng Category theo Region và chưa filter Category, tỷ trọng trong từng Region như sau:

| Region | Category | Sales | Sales by Region - FIXED | Share |
|---|---|---:|---:|---:|
| North | Furniture | 100 | 450 | 22,22% |
| North | Technology | 300 | 450 | 66,67% |
| North | Office Supplies | 50 | 450 | 11,11% |
| South | Furniture | 200 | 450 | 44,44% |
| South | Technology | 100 | 450 | 22,22% |
| South | Office Supplies | 150 | 450 | 33,33% |
| West | Furniture | 50 | 250 | 20,00% |
| West | Technology | 100 | 250 | 40,00% |
| West | Office Supplies | 100 | 250 | 40,00% |

Nếu Category = Furniture là dimension filter thông thường:

- SUM(Sales) chỉ còn Furniture.
- Sales by Region - FIXED vẫn tính toàn bộ Category trong từng Region.
- Tỷ trọng Furniture trên tổng của Region không đổi về định nghĩa.

Nếu Category = Furniture là Context Filter:

- FIXED theo Region chỉ còn dữ liệu Furniture.
- Sales by Region - FIXED trở thành 100 ở North, 200 ở South và 50 ở West.
- Category Share within Region của Furniture trở thành 100% ở từng Region vì mỗi Region chỉ còn một Category trong tập context.

Đây là ví dụ cho thấy context filter có thể tác động cả FIXED tổng thể lẫn FIXED khai báo dimension.

## 11. Kiểm tra FIXED theo khách hàng và bộ lọc ngày

Một tình huống khác thường gặp là doanh thu trọn đời của khách hàng.

Giả sử bảng Sales có:

| Customer | Month | Sales |
|---|---|---:|
| C001 | Jan | 100 |
| C001 | Feb | 200 |
| C002 | Jan | 150 |
| C002 | Feb | 50 |
| C003 | Jan | 80 |
| C003 | Feb | 120 |

Tạo calculated field **Customer Lifetime Sales - FIXED**:

~~~tableau
{ FIXED [Customer] : SUM([Sales]) }
~~~

Kết quả lifetime:

| Customer | Lifetime Sales |
|---|---:|
| C001 | 300 |
| C002 | 200 |
| C003 | 200 |

### 11.1. Date Filter thông thường

Đưa Month hoặc Order Date vào Filters và chọn Jan, nhưng giữ filter là dimension filter thông thường.

View chỉ hiển thị dữ liệu tháng Jan. Tuy nhiên FIXED vẫn tính trước dimension filter:

| Customer | Sales trong Jan | Customer Lifetime Sales - FIXED |
|---|---:|---:|
| C001 | 100 | 300 |
| C002 | 150 | 200 |
| C003 | 80 | 200 |

Kết quả 300, 200 và 200 vẫn phản ánh cả Jan và Feb.

Đây là hành vi phù hợp nếu câu hỏi là: “Những khách hàng có giao dịch trong tháng Jan có doanh thu trọn đời bao nhiêu?”

### 11.2. Date Filter chuyển thành Context

Nhấp chuột phải vào filter Month/Order Date và chọn Add to Context.

FIXED được tính sau context date filter, nên chỉ dùng các dòng Jan:

| Customer | Sales trong Jan | Customer Sales trong Jan - FIXED |
|---|---:|---:|
| C001 | 100 | 100 |
| C002 | 150 | 150 |
| C003 | 80 | 80 |

Kết quả trả lời câu hỏi khác: “Doanh thu của mỗi khách hàng trong tháng Jan là bao nhiêu?”

### 11.3. Chọn cách tính theo định nghĩa KPI

| Câu hỏi | Date Filter | Ý nghĩa FIXED |
|---|---|---|
| Doanh thu trọn đời của khách hàng có giao dịch trong tháng Jan | Dimension Filter | Toàn bộ lịch sử của khách hàng. |
| Doanh thu khách hàng trong riêng tháng Jan | Context Filter | Chỉ dữ liệu tháng Jan. |
| Số khách hàng đạt ngưỡng doanh thu trong toàn bộ lịch sử | Dimension Filter nếu muốn giữ lifetime | Điều kiện dựa trên tổng lịch sử. |
| Số khách hàng đạt ngưỡng trong kỳ đang chọn | Context Filter nếu kỳ phải giới hạn FIXED | Điều kiện dựa trên dữ liệu trong kỳ. |

Không đổi date filter thành context chỉ vì muốn các số trên màn hình đồng nhất. Trước hết phải xác định chỉ số là lifetime, year-to-date, selected period hay rolling period.

## 12. Context Filter và bài toán Top N

Context Filter còn hữu ích khi một filter cần chạy trước một dimension filter khác.

Ví dụ câu hỏi:

“Top 10 khách hàng có doanh thu cao nhất tại New York City là ai?”

Nếu tạo:

- City filter = New York City.
- Customer Top 10 filter theo Sales.

Hai filter đều thuộc nhóm dimension filter. Nếu muốn Top 10 được tính trong phạm vi New York City, hãy chuyển City thành Context Filter.

Quy trình:

1. Đưa City vào Filters và chọn New York City.
2. Nhấp chuột phải City và chọn Add to Context.
3. Đưa Customer Name vào Filters.
4. Chọn tab Top.
5. Chọn Top 10 by SUM(Sales).
6. Kiểm tra danh sách khách hàng.

Context City được áp dụng trước Top N, vì vậy Top 10 được xác định trong tập dữ liệu New York City.

Nếu không chuyển City thành context, Top N có thể được xác định trên tập khách hàng rộng hơn, rồi City filter mới giới hạn các mark hiển thị. Kết quả có thể ít hơn 10 khách hàng hoặc không phải Top 10 trong thành phố.

## 13. So sánh FIXED với INCLUDE và EXCLUDE khi filter thay đổi

FIXED, INCLUDE và EXCLUDE có cách xác định grain khác nhau và vị trí thực thi khác nhau.

| Loại LOD | Cách xác định grain | So với Dimension Filter |
|---|---|---|
| FIXED | Grain được khai báo trong biểu thức, độc lập với dimension trong view. | FIXED chạy trước dimension filter. |
| INCLUDE | Bổ sung dimension vào grain hiện có của view. | INCLUDE chạy sau dimension filter. |
| EXCLUDE | Loại dimension khỏi grain hiện có của view. | EXCLUDE chạy sau dimension filter. |

Ví dụ:

~~~tableau
{ FIXED [Customer] : SUM([Sales]) }
~~~

Tổng doanh thu theo Customer, không phụ thuộc dimension khác trong view.

~~~tableau
{ INCLUDE [Customer] : SUM([Sales]) }
~~~

Bổ sung Customer vào grain của view trước khi tổng hợp lại ở cấp hiển thị.

~~~tableau
{ EXCLUDE [Category] : SUM([Sales]) }
~~~

Tính tổng sau khi loại Category khỏi grain của view.

INCLUDE và EXCLUDE thường chịu ảnh hưởng của dimension filter thông thường vì được đánh giá sau bước dimension filter. Tuy nhiên, không thay thế máy móc một FIXED bằng INCLUDE hoặc EXCLUDE: kết quả có thể khác do grain và cách tổng hợp.

## 14. Khi nào nên dùng Context Filter?

Context Filter có thể phù hợp khi:

- Cần FIXED LOD tính trên tập dữ liệu đã được giới hạn.
- Cần một filter nền chạy trước Top N hoặc filter phụ thuộc khác.
- Muốn giới hạn một tập dữ liệu lớn trước khi áp dụng các filter tiếp theo.
- Câu hỏi nghiệp vụ yêu cầu mẫu số hoặc population chỉ gồm nhóm đang chọn.

Không nên chuyển mọi filter thành context. Context cần được dùng có chủ đích.

### 14.1. Context Filter có thể ảnh hưởng hiệu năng

Tableau xây dựng context để các filter còn lại hoạt động trên tập dữ liệu đã được giới hạn. Một context filter có tính chọn lọc tốt có thể giảm số dòng cần xử lý ở các bước sau.

Tuy nhiên:

- Context filter có thể cần tính toán lại khi thay đổi.
- Nhiều context filter có thể làm tăng chi phí xử lý.
- Một filter giữ lại gần như toàn bộ dữ liệu có thể không mang lại lợi ích.
- Tập dữ liệu lớn, cardinality cao và nguồn dữ liệu khác nhau có thể cho kết quả hiệu năng khác nhau.

Thực hành tốt:

- Ưu tiên một context filter có khả năng giảm dữ liệu đáng kể.
- Chỉ thêm context khi cần cho logic hoặc hiệu năng đã được đo.
- Kiểm tra thời gian mở view và thời gian phản hồi trước/sau.
- Dùng Performance Recording hoặc công cụ phù hợp để xác định nút thắt.
- Không đánh giá hiệu năng chỉ bằng một lần mở workbook.

### 14.2. Context Filter được áp dụng ở cấp worksheet

Context được tạo cho view/worksheet đang cấu hình. Nếu dashboard có nhiều worksheet và cùng một filter điều khiển nhiều sheet, hãy kiểm tra từng worksheet:

- Filter có được áp dụng lên sheet đó không?
- Filter pill trên sheet đó có được chuyển thành context không?
- FIXED trên sheet có nhận đúng tập dữ liệu đầu vào không?

Không giả định việc Add to Context trên một worksheet tự động biến filter tương ứng thành context ở tất cả worksheet khác trong dashboard.

## 15. Quy trình kiểm tra trước và sau khi Add to Context

Dùng quy trình này khi kết quả FIXED không như mong đợi.

1. Ghi lại câu hỏi nghiệp vụ và định nghĩa mẫu số.
2. Xác định dimension nào đang nằm trên Filters shelf.
3. Kiểm tra filter đó là dimension thông thường hay context.
4. Tạo một FIXED field đơn giản để kiểm tra giá trị nền.
5. Hiển thị tử số, mẫu số và tỷ lệ trong cùng view.
6. Ghi lại kết quả khi filter là dimension filter thông thường.
7. Chọn Add to Context.
8. Ghi lại kết quả sau khi chuyển.
9. So sánh xem thành phần nào thay đổi: tử số, mẫu số hay cả hai.
10. Đối chiếu với dữ liệu gốc hoặc phép tính độc lập.
11. Chọn lại Remove from Context để kiểm tra khả năng khôi phục.
12. Thử các giá trị filter khác và kiểm tra các worksheet liên quan.

### 15.1. Bảng ghi nhận test

| Trạng thái | Category | Context? | FIXED denominator | Expected |
|---|---|---|---:|---|
| A | All | Không có filter | 1.150 | Tổng toàn bộ dữ liệu. |
| B | Furniture | No | 1.150 | FIXED bỏ qua dimension filter. |
| C | Furniture | Yes | 350 | FIXED chỉ tính Furniture. |
| D | All | Remove from Context | 1.150 | Trở lại trạng thái ban đầu. |

Ghi lại phiên bản workbook, worksheet, filter selection và thời điểm kiểm tra nếu đây là báo cáo sản xuất.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra hoặc sửa |
|---|---|---|
| FIXED không đổi khi chọn Category | Category là dimension filter thông thường. | Add to Context nếu KPI cần giới hạn FIXED. |
| Tỷ trọng không cộng thành 100% | Mẫu số vẫn là tổng toàn bộ dữ liệu. | Xác định KPI cần mẫu số toàn cục hay mẫu số sau filter. |
| FIXED thay đổi sau khi thêm filter | Filter được đưa vào context hoặc thuộc loại chạy trước FIXED. | Kiểm tra Extract, Data Source và Context Filters. |
| FIXED theo khách hàng vẫn tính toàn bộ lịch sử | Date filter chạy sau FIXED. | Add date filter to Context nếu KPI là selected period. |
| Top 10 trong thành phố trả về ít hơn 10 dòng | City và Top N đang ở cùng bước dimension filter. | Chuyển City thành context để Top N phụ thuộc City. |
| Dashboard sheet này đổi kết quả, sheet khác không đổi | Context chỉ được cấu hình ở một worksheet. | Kiểm tra filter và context trên từng sheet. |
| Thời gian tải tăng sau khi thêm context | Context phải tính lại hoặc không giảm dữ liệu đủ nhiều. | Đo hiệu năng, giảm số context và tối ưu nguồn/model. |
| Thay FIXED bằng INCLUDE làm kết quả đổi | Hai loại LOD có grain và thứ tự thực thi khác nhau. | Viết lại câu hỏi và kiểm tra grain trước khi đổi. |
| Mẫu số thành NULL hoặc ATTR hiển thị dấu * | FIXED không trả một giá trị duy nhất trong phạm vi mark như dự kiến. | Kiểm tra dimension khai báo và mức chi tiết của view. |
| Tổng tỷ lệ sai khi xem Grand Total | Đang cộng hoặc tổng hợp tỷ lệ không đúng định nghĩa. | Tính lại numerator và denominator ở cấp tổng. |

## 17. Bài tập độc lập: kiểm tra tỷ trọng doanh thu sau Context Filter

Dùng bảng Sales sau:

| Order ID | Region | Category | Sales |
|---|---|---|---:|
| O001 | North | Furniture | 100 |
| O002 | North | Technology | 300 |
| O003 | North | Office Supplies | 50 |
| O004 | South | Furniture | 200 |
| O005 | South | Technology | 100 |
| O006 | South | Office Supplies | 150 |
| O007 | West | Furniture | 50 |
| O008 | West | Technology | 100 |
| O009 | West | Office Supplies | 100 |

Đơn vị Sales: triệu VND.

### 17.1. Yêu cầu

1. Tạo FIXED LOD tính tổng Sales toàn bộ dữ liệu.
2. Tạo measure Sales Share of All Data.
3. Tạo view theo Region.
4. Thêm Category = Furniture dưới dạng dimension filter thông thường.
5. Ghi lại mẫu số FIXED và tỷ trọng từng Region.
6. Chuyển Category thành Context Filter.
7. Ghi lại mẫu số và tỷ trọng mới.
8. Giải thích tại sao tử số không đổi nhưng mẫu số thay đổi.
9. Khôi phục filter bằng Remove from Context.
10. Nêu trường hợp kinh doanh phù hợp với từng kết quả.

### 17.2. Đáp án tự đối chiếu

FIXED field:

~~~tableau
{ FIXED : SUM([Sales]) }
~~~

Measure:

~~~tableau
SUM([Sales]) / ATTR([All Sales - FIXED])
~~~

Tổng doanh thu toàn bộ dữ liệu:

\[
450 + 450 + 250 = 1.150
\]

Doanh thu Furniture:

\[
100 + 200 + 50 = 350
\]

Khi Category = Furniture là dimension filter thông thường:

| Region | Sales | Denominator | Share |
|---|---:|---:|---:|
| North | 100 | 1.150 | 8,70% |
| South | 200 | 1.150 | 17,39% |
| West | 50 | 1.150 | 4,35% |

Khi Category = Furniture là Context Filter:

| Region | Sales | Denominator | Share |
|---|---:|---:|---:|
| North | 100 | 350 | 28,57% |
| South | 200 | 350 | 57,14% |
| West | 50 | 350 | 14,29% |

Tử số không đổi vì cả hai trạng thái đều chỉ hiển thị Furniture. Mẫu số thay đổi vì FIXED được tính sau Context Filter nhưng trước dimension filter thông thường.

- Kết quả trước Context phù hợp khi đo Furniture trên tổng doanh thu mọi ngành hàng.
- Kết quả sau Context phù hợp khi đo cơ cấu đóng góp giữa các Region trong riêng Furniture.

## 18. Checklist nghiệm thu FIXED và Context Filter

- [ ] Đã xác định câu hỏi nghiệp vụ và mẫu số mong muốn.
- [ ] Đã xác định grain của FIXED LOD.
- [ ] Đã kiểm tra dimension khai báo trong FIXED.
- [ ] Đã lập danh sách filter trên worksheet.
- [ ] Đã phân biệt context filter với dimension filter thông thường.
- [ ] Đã xác nhận thứ tự Extract, Data Source, Context và FIXED.
- [ ] Đã hiển thị tử số, mẫu số và tỷ lệ trong cùng view kiểm tra.
- [ ] Đã ghi lại kết quả trước Add to Context.
- [ ] Đã ghi lại kết quả sau Add to Context.
- [ ] Đã xác minh filter pill chuyển sang màu xám.
- [ ] Đã đối chiếu tổng dữ liệu trước và sau filter với nguồn.
- [ ] Đã kiểm tra các worksheet khác trong dashboard.
- [ ] Đã thử Remove from Context để khôi phục.
- [ ] Đã kiểm tra FIXED theo Customer hoặc Region nếu có.
- [ ] Đã kiểm tra date filter cho KPI lifetime và selected period.
- [ ] Đã kiểm tra Top N nếu có filter phụ thuộc.
- [ ] Đã tránh thay FIXED bằng INCLUDE/EXCLUDE khi chưa xác nhận grain.
- [ ] Đã đo hiệu năng trước và sau khi thêm context.
- [ ] Đã ghi rõ ý nghĩa mẫu số trong tên hoặc mô tả KPI.
- [ ] Đã lưu kết quả kiểm thử và người xác nhận.

## 19. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Tableau hiện hành khi kiểm tra thứ tự filter và LOD:

1. [Filters and Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_filters.htm) — vị trí của FIXED, INCLUDE, EXCLUDE trong thứ tự thực thi.
2. [Tableau's Order of Operations](https://help.tableau.com/current/pro/desktop/en-us/order_of_operations.htm) — toàn bộ query pipeline và ví dụ chuyển dimension filter thành context.
3. [Use Context Filters](https://help.tableau.com/current/pro/desktop/en-us/filtering_context.htm) — tạo, chỉnh sửa và tối ưu context filter.
4. [Create Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm) — cú pháp và ý nghĩa FIXED, INCLUDE, EXCLUDE.
5. [Filter Data from Your Views](https://help.tableau.com/current/pro/desktop/en-us/filtering.htm) — các loại filter và cách sử dụng trong view.

**Ghi nhớ:** FIXED được tính sau Extract, Data Source và Context Filters nhưng trước Dimension Filters thông thường. Khi chuyển một filter thành context, tập dữ liệu đầu vào của FIXED thay đổi. Hãy kiểm tra đồng thời tử số, mẫu số và câu hỏi nghiệp vụ để xác định kết quả trước và sau Add to Context có đúng định nghĩa KPI hay không.
