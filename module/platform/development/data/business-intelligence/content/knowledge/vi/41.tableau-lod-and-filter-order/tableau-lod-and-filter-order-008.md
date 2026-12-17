# Sửa Top N toàn quốc thành Top N trong khu vực được chọn

> **Chương:** Tableau LOD và thứ tự lọc  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao Top N có thể được tính trên toàn bộ dữ liệu trước khi filter khu vực tác động.
- Phân biệt Top N toàn quốc với Top N trong khu vực đang chọn.
- Hiểu vai trò của context filter trong thứ tự thực thi filter của Tableau.
- Cấu hình Region filter thành context để Top N được tính trên tập dữ liệu đã giới hạn.
- Thiết lập Top N theo measure, chẳng hạn doanh thu khách hàng.
- Dùng parameter để cho người xem thay đổi N.
- Nhận biết khi nào Top N theo context phù hợp và khi nào cần xếp hạng riêng trong từng khu vực.
- Dùng FIXED LOD để ổn định measure ở grain Region–Customer khi view có thêm dimensions.
- Dùng table calculation rank để tạo Top N riêng cho từng Region trong cùng một view.
- Kiểm thử trường hợp một khu vực, nhiều khu vực, đồng hạng và thay đổi filter.

## 2. Bài toán: Top 2 toàn quốc không phải Top 2 của khu vực

Một doanh nghiệp muốn có dashboard hiển thị Top 2 khách hàng theo doanh thu. Người xem có thể chọn khu vực để phân tích.

Dữ liệu doanh thu:

| Region | Customer | Sales (triệu VND) |
|---|---|---:|
| Bắc | C01 | 100 |
| Bắc | C02 | 90 |
| Bắc | C03 | 80 |
| Bắc | C04 | 70 |
| Nam | C01 | 10 |
| Nam | C02 | 20 |
| Nam | C03 | 500 |
| Nam | C04 | 600 |

Tổng doanh thu theo khách hàng trên toàn quốc:

| Customer | National Sales |
|---|---:|
| C01 | 110 |
| C02 | 110 |
| C03 | 580 |
| C04 | 670 |

Top 2 toàn quốc là C04 và C03.

Nhưng nếu người dùng chọn khu vực Bắc, Top 2 đúng của khu vực Bắc phải là:

1. C01: 100 triệu VND.
2. C02: 90 triệu VND.

Nếu dashboard chỉ lọc khu vực Bắc sau khi Top 2 toàn quốc đã được xác định, người dùng có thể thấy C03 (80) và C04 (70). Hai khách hàng này đứng đầu toàn quốc nhưng chỉ xếp hạng 3 và 4 trong khu vực Bắc.

Đây là lỗi về thứ tự thực thi filter. Cần giới hạn tập dữ liệu theo Region trước khi Tableau xác định Top N Customer.

## 3. Vì sao Top N mặc định có thể là toàn quốc?

Top N filter là một dạng dimension filter. Khi cấu hình Customer → Top → By field, Tableau xác định các thành viên Customer đứng đầu theo measure được chọn.

Nếu Region filter là dimension filter thông thường, Top N có thể được xác định trên tập dữ liệu rộng hơn vùng đang xem. Sau đó Region filter mới loại những dòng không thuộc khu vực được chọn.

Kết quả là Top N Customer vẫn phản ánh thứ hạng toàn quốc, còn view chỉ hiển thị phần giao giữa Top N toàn quốc và Region đã chọn.

### 3.1. Minh họa thứ tự

~~~mermaid
flowchart TD
    A["Dữ liệu toàn quốc"] --> B["Tính Top 2 Customer"]
    B --> C["Top 2 toàn quốc: C04, C03"]
    C --> D["Dimension filter: Region = Bắc"]
    D --> E["Còn C03 và C04"]
    E --> F["Không phải Top 2 của Bắc"]
~~~

Vấn đề không nằm ở phép SUM doanh thu. Measure có thể hoàn toàn đúng; tập ứng viên được dùng để xác định Top N mới là phần sai.

### 3.2. So sánh hai câu hỏi

| Câu hỏi | Phạm vi xếp hạng | Kết quả ở Region Bắc |
|---|---|---|
| Top 2 toàn quốc, sau đó xem riêng Bắc | Tất cả Region | C03 và C04 |
| Top 2 trong Region Bắc | Chỉ Region Bắc | C01 và C02 |

Trước khi cấu hình, cần xác nhận dashboard đang trả lời câu hỏi nào. Không phải mọi báo cáo đều cần thay Top N toàn quốc bằng Top N theo vùng.

## 4. Giải pháp chính: đưa Region filter vào Context

Context filter được thực hiện trước Top N filter. Khi Region được đưa vào context, Tableau giới hạn tập dữ liệu còn lại theo Region trước khi tính Top N Customer.

Với Region = Bắc:

- Context filter giữ các dòng của Bắc.
- Top N filter xếp hạng Customer trên doanh thu trong Bắc.
- Top 2 trả về C01 và C02.

### 4.1. Các bước cấu hình trong Tableau Desktop

1. Mở worksheet đang hiển thị Top N Customer.
2. Kéo `Region` vào Filters.
3. Chọn cách lọc Region, ví dụ chọn một khu vực tại một thời điểm.
4. Nhấp phải filter pill `Region` trên Filters shelf.
5. Chọn **Add to Context**.
6. Xác nhận filter pill chuyển sang màu xám, cho biết đây là context filter.
7. Mở filter của `Customer`.
8. Chuyển sang tab **Top**.
9. Chọn **By field**.
10. Chọn **Top 2** theo `SUM(Sales)`.
11. Nhấn OK và kiểm tra kết quả.
12. Thử lần lượt Region Bắc và Region Nam.

Điểm quyết định là Region filter phải thực sự nằm trong Context của worksheet đang áp dụng Top N. Chỉ hiển thị Region filter trên dashboard là chưa đủ.

### 4.2. Cấu hình Top N theo measure

Trong tab Top của Customer filter:

- Chọn Top.
- Nhập N cần lấy, ví dụ 2.
- Chọn By field.
- Chọn phép tổng hợp SUM.
- Chọn measure Sales.

Kết quả được xếp hạng theo tổng Sales của từng Customer trong tập dữ liệu mà Top N filter nhìn thấy sau các context filter.

Không dùng một trường Sales ở cấp dòng mà chưa xác định phép tổng hợp. Với dữ liệu giao dịch, thông thường cần SUM(Sales), không phải một giá trị dòng đơn lẻ.

### 4.3. Kiểm tra kết quả sau khi thêm Context

Với Region Bắc:

| Customer | Sales trong Bắc | Rank theo vùng |
|---|---:|---:|
| C01 | 100 | 1 |
| C02 | 90 | 2 |
| C03 | 80 | 3 |
| C04 | 70 | 4 |

Top 2 trả về C01 và C02.

Với Region Nam:

| Customer | Sales trong Nam | Rank theo vùng |
|---|---:|---:|
| C04 | 600 | 1 |
| C03 | 500 | 2 |
| C02 | 20 | 3 |
| C01 | 10 | 4 |

Top 2 trả về C04 và C03.

### 4.4. Xác nhận bằng màu của filter pill

Trong Tableau, context filter thường hiển thị màu xám trên Filters shelf. Filter pill màu xanh dương hoặc xanh lá thông thường chưa đủ để chứng minh nó đã được đưa vào context.

Khi kiểm thử, mở đúng worksheet và xác nhận Region là context filter tại chính worksheet đó. Context filter có phạm vi worksheet; không giả định việc cấu hình trên một sheet tự động áp dụng cho mọi sheet dùng cùng data source.

## 5. Thứ tự thực thi liên quan đến Top N

Để hiểu vì sao cách trên hiệu quả, hãy xem các bước liên quan trong thứ tự thực thi Tableau:

1. Extract filter.
2. Data source filter.
3. Context filter.
4. FIXED LOD expression.
5. Dimension filter, trong đó có các filter thành viên và Top N.
6. INCLUDE và EXCLUDE LOD expression.
7. Measure filter.
8. Table calculation filter.

Context filter chạy trước Top N. Vì vậy, Region được thêm vào context sẽ giới hạn tập Customer trước khi Top N được xác định.

### 5.1. Region là dimension filter thông thường

~~~mermaid
flowchart TD
    A["Dữ liệu toàn quốc"] --> B["Top N Customer"]
    B --> C["Region filter thông thường"]
    C --> D["Chỉ còn các Customer thuộc Region"]
~~~

Top N được xác định trên phạm vi rộng hơn, sau đó Region filter mới giới hạn kết quả hiển thị.

### 5.2. Region là context filter

~~~mermaid
flowchart TD
    A["Dữ liệu toàn quốc"] --> B["Context: Region = Bắc"]
    B --> C["Dữ liệu chỉ còn Region Bắc"]
    C --> D["Top N Customer trong Bắc"]
    D --> E["C01 và C02"]
~~~

Top N được tính trên tập dữ liệu đã chọn. Đây là thứ tự cần có khi người dùng muốn Top N trong một khu vực.

### 5.3. Context filter ảnh hưởng FIXED LOD

FIXED LOD được tính sau extract, data source và context filter nhưng trước dimension filter thông thường.

Ví dụ:

~~~tableau
{ FIXED [Region], [Customer] : SUM([Sales]) }
~~~

Biểu thức tính doanh thu tại grain Region–Customer. Nếu Region được đưa vào context, FIXED chỉ nhìn thấy dữ liệu thuộc Region đang chọn.

Nếu Region chỉ là dimension filter thông thường, FIXED được tính trước filter đó. Khi dùng LOD làm điểm số cho Top N, cần xác định rõ filter nào được phép tác động đến biểu thức.

Đặt biểu thức vào calculated field có tên Sales by Region Customer:

~~~tableau
[Sales by Region Customer] =
{ FIXED [Region], [Customer] : SUM([Sales]) }
~~~

Nếu view có thêm Product hoặc Order, giá trị này có thể lặp trên nhiều mark của cùng một Region–Customer. Khi dùng làm điểm số xếp hạng, chọn một phép tổng hợp giữ nguyên giá trị ở grain đó, ví dụ MIN([Sales by Region Customer]), thay vì SUM làm cộng lặp.

Trong tab Top của Customer, có thể chọn By field và dùng MIN của Sales by Region Customer làm measure xếp hạng. Giữ Region filter trong Context để FIXED chỉ tính dữ liệu của khu vực được chọn. Nếu view không có dimension chi tiết bổ sung, SUM(Sales) thường đơn giản hơn và không cần LOD này.

### 5.4. Không cần FIXED cho mọi Top N

Nếu worksheet chỉ có Customer và SUM(Sales), Top N filter kết hợp Region context thường đã đủ.

Chỉ thêm FIXED khi cần ổn định measure ở grain Region–Customer dù view có thêm Product, Order hoặc dimension khác. Không thêm LOD chỉ để thay thế thao tác Add to Context.

## 6. Dùng parameter để người xem thay đổi N

Nếu người dùng cần chuyển giữa Top 5, Top 10 hoặc Top 20, có thể dùng parameter thay cho việc sửa filter thủ công.

### 6.1. Tạo parameter

Tạo parameter `p.TopN`:

| Thuộc tính | Giá trị gợi ý |
|---|---|
| Name | p.TopN |
| Data type | Integer |
| Current value | 2 |
| Allowable values | Range hoặc List |
| Minimum | 1 |
| Maximum | 20 |
| Step size | 1 |

Hiển thị parameter control trên worksheet hoặc dashboard để người dùng chọn N.

Trong cấu hình Top tab của Customer, chọn parameter nếu phiên bản Tableau đang dùng hỗ trợ parameter cho số lượng Top N. Nếu giao diện không cho chọn parameter trực tiếp, dùng table calculation rank ở phần sau để so sánh với p.TopN.

### 6.2. Kiểm thử parameter

- p.TopN = 1: chỉ một khách hàng đứng đầu trong Region.
- p.TopN = 2: hai khách hàng đứng đầu.
- p.TopN = 5: hiển thị tối đa năm khách hàng hoặc tất cả nếu Region có ít hơn năm.
- p.TopN = 0 hoặc giá trị âm: không cho phép theo thiết kế parameter.

Parameter chỉ cung cấp giá trị điều khiển N; nó không tự lọc Region. Region vẫn cần được áp dụng đúng thứ tự.

## 7. Khi cần Top N riêng cho từng Region cùng lúc

Context filter phù hợp khi người dùng chọn một Region hoặc một tập Region và muốn Top N trên toàn bộ tập đã chọn. Nếu người dùng muốn hiển thị Top N của từng Region đồng thời, chỉ dùng một Top N dimension filter thường không diễn đạt được yêu cầu “N khách hàng cho mỗi vùng”.

Khi đó có thể dùng table calculation rank, partition theo Region.

### 7.1. Tạo rank theo Customer

Tạo calculated field:

~~~tableau
[Customer Rank within Region] =
RANK_DENSE(SUM([Sales]), 'desc')
~~~

Đặt Region và Customer vào view, cùng SUM(Sales). Mở Edit Table Calculation:

- Chọn Specific Dimensions.
- Chọn Customer làm addressing.
- Để Region không được chọn, để Region tạo partition.
- Xác nhận rank bắt đầu lại từ 1 trong từng Region.

### 7.2. Lọc theo parameter

Tạo calculated field:

~~~tableau
[Keep Top N per Region] =
[Customer Rank within Region] <= [p.TopN]
~~~

Kéo trường này vào Filters và giữ TRUE. Đây là table calculation filter: rank được tính trên các mark của từng partition trước khi các mark ngoài Top N bị ẩn.

Với dữ liệu mẫu và p.TopN = 2:

| Region | Customer được giữ | Sales |
|---|---|---:|
| Bắc | C01, C02 | 100, 90 |
| Nam | C04, C03 | 600, 500 |

Nếu chỉ chọn Region Bắc bằng dimension filter, table calculation sẽ xếp hạng các khách hàng còn lại của Bắc. Nếu chọn cả hai Region, partitioning bảo đảm mỗi vùng có Top 2 riêng.

### 7.3. Quy tắc đồng hạng

`RANK_DENSE` có thể trả về nhiều hơn N khách hàng nếu có đồng hạng tại ngưỡng Top N. Ví dụ hạng 2 có hai khách hàng bằng doanh thu, cả hai có thể được giữ.

Nếu yêu cầu chính xác không quá N dòng:

- Xác định quy tắc phá hòa, chẳng hạn doanh thu giảm dần rồi Customer ID tăng dần.
- Có thể dùng `RANK_UNIQUE` với thứ tự phụ ổn định.
- Ghi rõ quy tắc này trong định nghĩa báo cáo.

Không tự ý loại một khách hàng đồng hạng nếu nghiệp vụ yêu cầu giữ tất cả trường hợp bằng điểm.

## 8. Dashboard: bảo đảm filter được áp dụng đúng worksheet

Khi đưa worksheet lên dashboard, kiểm tra Region filter thực sự điều khiển worksheet Top N.

### 8.1. Hiển thị Region filter

1. Chọn worksheet Top N.
2. Hiển thị Region filter card.
3. Đặt filter card ở vị trí dễ thấy.
4. Đảm bảo filter được thêm vào Context trong worksheet.
5. Kiểm tra dashboard khi người dùng đổi Region.

Nếu Region filter được dùng trên nhiều worksheet, cấu hình Apply to Worksheets theo phạm vi mong muốn. Sau đó kiểm tra từng worksheet cần Top N theo vùng; context filter có thể phải được cấu hình riêng ở từng worksheet.

### 8.2. Filter action từ bản đồ hoặc biểu đồ vùng

Nếu dashboard dùng một bản đồ để chọn Region và một worksheet khác để hiển thị Top N:

- Xác nhận filter action truyền đúng Region sang target worksheet.
- Kiểm tra cách filter action tương tác với context và Top N trên target.
- Thử từng Region và xóa lựa chọn.
- Nếu filter action không tạo context filter theo cách cần thiết, dùng Region filter card trên target worksheet hoặc một thiết kế điều khiển được kiểm chứng.

Không mặc định rằng mọi dashboard action đều tự trở thành context filter.

### 8.3. Trạng thái không có dữ liệu

Nếu khu vực được chọn không có giao dịch:

- Hiển thị thông báo “Không có dữ liệu phù hợp” hoặc trạng thái rỗng.
- Không tự hiển thị Top N toàn quốc như phương án thay thế nếu chưa được nghiệp vụ chấp thuận.
- Kiểm tra null, mã Region và trạng thái nạp dữ liệu.
- Đảm bảo người dùng có thể xóa filter để quay về toàn quốc.

## 9. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Chọn Region Bắc nhưng vẫn thấy C03/C04 | Top N được tính toàn quốc trước Region filter | Đưa Region filter vào Context |
| Region filter có trên dashboard nhưng Top N không đổi đúng | Filter chưa được áp dụng cho target worksheet hoặc chưa là context | Kiểm tra filter pill trên đúng worksheet |
| Top N đổi khi thêm Product vào view | Grain mark thay đổi, measure bị phân mảnh | Dùng LOD ở grain Region–Customer hoặc bỏ dimension không cần thiết |
| Top N không đổi khi chọn parameter | Top filter chưa dùng parameter hoặc parameter không được áp dụng | Kiểm tra cấu hình Top tab hoặc dùng rank calculation |
| Top N per Region chỉ trả Top N toàn quốc | Không có partition theo Region | Dùng RANK và cấu hình Region làm partition |
| Kết quả có hơn N khách hàng | Có đồng hạng tại ngưỡng hoặc dùng RANK_DENSE | Xác định chính sách tie hoặc dùng rank unique với thứ tự phụ |
| Region filter chọn nhiều vùng nhưng Top N bị gộp | Context filter tạo tập ứng viên gồm tất cả vùng đã chọn | Dùng table calculation rank partition theo Region nếu cần Top N từng vùng |
| Một worksheet đúng, worksheet khác sai | Context filter có phạm vi worksheet | Cấu hình và kiểm thử riêng từng worksheet |
| FIXED vẫn tính doanh thu toàn quốc | Region filter là dimension filter thông thường | Thêm Region vào Context nếu FIXED cần giới hạn theo vùng |
| Tổng doanh thu Top N khác tổng Region | Top N chỉ giữ một tập khách hàng con | Phân biệt tổng Top N với tổng toàn Region |
| Không có khách hàng sau filter | Không có giao dịch, sai mã vùng hoặc filter chồng lấp | Kiểm tra dữ liệu và trạng thái filter |
| Dashboard action không thay đổi Top N | Action không truyền filter đúng hoặc target không nhận context | Kiểm tra target sheet và cách áp dụng filter |

### 9.1. Quy trình khoanh vùng

1. Tắt tạm Top N filter và kiểm tra tổng Sales theo Region.
2. Chỉ bật Region filter, xác nhận các khách hàng và doanh thu của vùng.
3. Thêm Region vào Context.
4. Bật lại Top N Customer.
5. Đối chiếu Top N bằng cách sắp xếp Sales giảm dần trong vùng.
6. Thêm lại parameter hoặc các filter khác từng bước.
7. Kiểm tra worksheet trên dashboard, không chỉ worksheet độc lập.
8. Nếu cần Top N mỗi vùng, kiểm tra addressing và partitioning của rank.

Thay đổi từng yếu tố một để biết filter hoặc cấu hình nào tạo ra khác biệt.

## 10. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ muốn xây dựng dashboard Top 2 khách hàng theo doanh thu. Người dùng có thể chọn Region Bắc hoặc Nam.

### 10.1. Dữ liệu đầu vào

| Region | Customer | Sales (triệu VND) |
|---|---|---:|
| Bắc | C01 | 100 |
| Bắc | C02 | 90 |
| Bắc | C03 | 80 |
| Bắc | C04 | 70 |
| Nam | C01 | 10 |
| Nam | C02 | 20 |
| Nam | C03 | 500 |
| Nam | C04 | 600 |

### 10.2. Yêu cầu

1. Tạo worksheet hiển thị Sales theo Customer.
2. Tạo Top 2 Customer theo SUM(Sales) toàn quốc.
3. Thêm Region filter thông thường và chọn Bắc.
4. Ghi lại kết quả đang hiển thị.
5. Chuyển Region filter thành context và ghi lại kết quả.
6. Lặp lại với Region Nam.
7. Tạo parameter p.TopN và kiểm tra Top 1, Top 2, Top 3.
8. Tạo rank table calculation để hiển thị Top 2 riêng cho mỗi Region cùng lúc.
9. Thử dữ liệu có đồng hạng tại ngưỡng Top N và ghi rõ quy tắc.
10. Đối chiếu kết quả với bảng tính tay.

### 10.3. Kết quả tự đối chiếu

Tổng doanh thu toàn quốc theo Customer:

| Customer | Sales |
|---|---:|
| C01 | 110 |
| C02 | 110 |
| C03 | 580 |
| C04 | 670 |

Top 2 toàn quốc: C04 và C03.

Nếu chọn Region Bắc bằng dimension filter thông thường sau khi Top N toàn quốc đã xác định, kết quả có thể còn:

| Customer | Sales trong Bắc |
|---|---:|
| C03 | 80 |
| C04 | 70 |

Sau khi chuyển Region Bắc thành context filter, Top 2 đúng trong Bắc là:

| Customer | Sales trong Bắc |
|---|---:|
| C01 | 100 |
| C02 | 90 |

Với Region Nam, Top 2 là C04 = 600 và C03 = 500.

Nếu hiển thị Top 2 riêng cho từng vùng đồng thời bằng table calculation rank, kết quả phải là:

- Bắc: C01, C02.
- Nam: C04, C03.

## 11. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Top 2 Customer không có Region filter | C04 và C03 toàn quốc |
| **AC-02** | Region Bắc là dimension filter thông thường | Nhận diện Top N toàn quốc còn lại trong Bắc |
| **AC-03** | Region Bắc được Add to Context | Top 2 là C01 và C02 |
| **AC-04** | Region Nam được Add to Context | Top 2 là C04 và C03 |
| **AC-05** | Region filter pill hiển thị màu context | Xác nhận filter nằm trong Context |
| **AC-06** | Region filter chưa vào Context | Phát hiện Top N vẫn dùng tập ứng viên rộng |
| **AC-07** | Top tab dùng By field | Xếp hạng theo đúng SUM(Sales) |
| **AC-08** | Thay Top 2 thành Top 1 | Chỉ còn khách hàng đứng đầu theo vùng |
| **AC-09** | Thay Top 2 thành Top 3 | Ba khách hàng đứng đầu theo vùng |
| **AC-10** | Parameter p.TopN thay đổi | Số lượng Top N thay đổi theo parameter |
| **AC-11** | Chọn nhiều Region trong context | Top N được tính trên tập các Region đã chọn, không mặc định từng vùng riêng |
| **AC-12** | Top N riêng từng Region bằng RANK | Mỗi Region có partition riêng |
| **AC-13** | Compute Using Customer | Rank chạy qua Customer |
| **AC-14** | Region không được chọn trong Specific Dimensions | Region tạo partition |
| **AC-15** | Thêm Product vào view | Kiểm tra rank có bị chia nhỏ theo Product không |
| **AC-16** | Đồng hạng ở vị trí N | Kết quả tuân thủ chính sách tie |
| **AC-17** | Dùng RANK_DENSE | Có thể trả hơn N dòng khi đồng hạng |
| **AC-18** | Dùng RANK_UNIQUE | Thứ hạng duy nhất theo thứ tự phụ ổn định |
| **AC-19** | FIXED Region–Customer có Region context | Giá trị LOD chỉ phản ánh dữ liệu trong vùng đã chọn |
| **AC-20** | FIXED Region–Customer không có Region context | Giá trị LOD được tính trên dữ liệu trước dimension filter |
| **AC-21** | Dashboard filter card điều khiển target worksheet | Top N cập nhật đúng khi chọn Region |
| **AC-22** | Dashboard filter action | Xác nhận target nhận đúng Region và hành vi context |
| **AC-23** | Xóa lựa chọn Region | Dashboard quay về phạm vi mặc định |
| **AC-24** | Region không có giao dịch | Hiển thị trạng thái rỗng, không tự chuyển sang Top N toàn quốc |
| **AC-25** | Hai worksheet dùng cùng data source | Context filter được kiểm tra độc lập theo từng sheet |
| **AC-26** | Đối soát Top N Region Bắc | C01 100; C02 90 |
| **AC-27** | Đối soát Top N Region Nam | C04 600; C03 500 |
| **AC-28** | Đối soát Top 2 toàn quốc | C04 670; C03 580 |

Mỗi ca kiểm thử lưu workbook version, worksheet, Region filter, trạng thái context, N, measure dùng để xếp hạng, quy tắc tie, kết quả mong đợi, kết quả thực tế và PASS/FAIL.

## 12. Checklist trước khi phát hành và ghi nhớ

### 12.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business question** | Xác định Top N toàn quốc, trong tập Region chọn hay Top N từng Region |
| **Ranking measure** | Dùng đúng SUM/AVG hoặc measure được nghiệp vụ phê duyệt |
| **Region filter** | Được áp dụng trên đúng worksheet |
| **Context** | Region là context khi Top N cần tính sau khi giới hạn Region |
| **Top filter** | Chọn đúng dimension, N và measure |
| **Parameter** | Giá trị N hợp lệ và điều khiển đúng filter |
| **Multiple regions** | Hiểu Top N của tập Region chọn khác Top N từng Region |
| **Table calculation** | Addressing theo Customer, partition theo Region |
| **LOD** | Chỉ dùng FIXED khi cần ổn định grain Region–Customer |
| **Aggregation** | Không cộng lặp giá trị LOD khi view có thêm dimension |
| **Tie policy** | Có quy tắc đồng hạng rõ ràng |
| **Dashboard** | Filter card/action truyền đúng đến target worksheet |
| **Empty state** | Không có dữ liệu thì hiển thị trạng thái rỗng phù hợp |
| **Regression** | Kiểm tra lại Top N toàn quốc và từng Region |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 12.2. Ghi nhớ

Top N filter có thể được tính trên phạm vi toàn quốc trước khi dimension filter Region thông thường giới hạn dữ liệu hiển thị. Khi người dùng cần Top N trong khu vực đang chọn, hãy đưa Region filter vào Context để giới hạn tập ứng viên trước khi Top N được xác định.

Context filter là giải pháp phù hợp cho một khu vực hoặc tập khu vực được chọn. Nếu cần Top N riêng cho từng Region cùng lúc, dùng table calculation rank và partition theo Region. FIXED LOD có thể ổn định measure ở grain Region–Customer, nhưng phải hiểu rằng FIXED chạy sau context filter và trước dimension filter thông thường.

Luôn kiểm thử một vùng, nhiều vùng, đồng hạng, parameter và dashboard action. Ghi rõ báo cáo đang trả lời Top N toàn quốc, Top N trong tập được chọn hay Top N cho từng vùng.

**Chỉ phát hành Top N khi phạm vi xếp hạng trùng với câu hỏi kinh doanh mà người dùng đang cần trả lời.**
