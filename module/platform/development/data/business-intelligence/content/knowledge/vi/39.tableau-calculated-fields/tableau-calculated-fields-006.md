# So sánh tỷ số của hai tổng với trung bình các tỷ số trên từng dòng

## 1. Hai công thức có thể cho hai kết quả khác nhau

Khi tính tỷ lệ lợi nhuận trên doanh thu, có hai cách tính thường gặp:

- Chia tổng lợi nhuận cho tổng doanh thu.
- Tính tỷ lệ lợi nhuận/doanh thu ở từng dòng rồi lấy trung bình các tỷ lệ đó.

Hai công thức nhìn gần giống nhau nhưng trả lời hai câu hỏi khác nhau. Tỷ số của hai tổng phản ánh tỷ lệ trên toàn bộ giá trị doanh thu trong phạm vi đang xem. Trung bình tỷ số từng dòng cho mỗi dòng dữ liệu một trọng số ngang nhau, bất kể doanh thu của dòng đó lớn hay nhỏ.

Trong chương **Trường tính toán Tableau** của module **BUSINESS_INTELLIGENCE**, bài này dùng ví dụ biên lợi nhuận để phân biệt hai cách tính, xây dựng calculated fields trong Tableau, giải thích ảnh hưởng của grain và filter, xử lý mẫu số bằng 0/NULL và chọn công thức phù hợp với câu hỏi kinh doanh.

Sau bài học, bạn có thể:

- Phân biệt tỷ số của hai tổng với trung bình tỷ số ở từng dòng.
- Tính đúng hai kết quả trong Tableau bằng calculated fields.
- Giải thích vì sao tỷ số của hai tổng thường là bình quân gia quyền theo doanh thu.
- Nhận biết grain của dữ liệu quyết định ý nghĩa của AVG.
- Tạo phép tính ở cấp đơn hàng khi nguồn có nhiều dòng sản phẩm trên một đơn.
- Xử lý mẫu số bằng 0, dữ liệu thiếu và giá trị âm nhất quán.
- Kiểm tra kết quả khi thay đổi Region, thời gian và các dimension trong view.

## 2. Định nghĩa hai chỉ tiêu

Giả sử mỗi dòng dữ liệu có hai trường:

- Sales: doanh thu của dòng.
- Profit: lợi nhuận của dòng.

Biên lợi nhuận trên doanh thu ở cấp dòng là:

\[
\text{Row Margin}_i = \frac{\text{Profit}_i}{\text{Sales}_i}
\]

**Tỷ số của hai tổng** trong một nhóm dữ liệu là:

\[
\text{Margin of Totals} =
\frac{\sum_i \text{Profit}_i}{\sum_i \text{Sales}_i}
\]

**Trung bình tỷ số từng dòng** là:

\[
\text{Average Row Margin} =
\frac{1}{n}\sum_{i=1}^{n}
\frac{\text{Profit}_i}{\text{Sales}_i}
\]

Trong công thức thứ hai, \(n\) là số dòng có tỷ số hợp lệ sau khi áp dụng quy tắc dữ liệu. Mỗi dòng hợp lệ được tính trọng số bằng nhau.

### 2.1. Câu hỏi kinh doanh mà mỗi công thức trả lời

| Cách tính | Câu hỏi được trả lời |
|---|---|
| SUM(Profit) / SUM(Sales) | Với tổng doanh thu trong phạm vi này, lợi nhuận chiếm bao nhiêu phần trăm? |
| AVG(Profit / Sales) | Một dòng dữ liệu điển hình có tỷ lệ lợi nhuận trung bình là bao nhiêu nếu mỗi dòng có trọng số như nhau? |

Nếu mục tiêu là báo cáo biên lợi nhuận tổng thể, tỷ số của hai tổng thường phù hợp hơn. Nếu mục tiêu là nghiên cứu mức biên trung bình của từng đơn hàng hoặc từng cửa hàng, trung bình tỷ số từng đơn/cửa hàng có thể phù hợp hơn, với điều kiện grain được xác định rõ.

## 3. Bộ dữ liệu thực hành

Dùng dữ liệu minh họa gồm bốn đơn hàng. Mỗi dòng là một đơn hàng đã tổng hợp:

| Order ID | Region | Sales (VND) | Profit (VND) |
|---|---|---:|---:|
| O001 | North | 1.000.000 | 200.000 |
| O002 | North | 100.000 | 50.000 |
| O003 | South | 900.000 | 90.000 |
| O004 | South | 200.000 | 40.000 |
| **Tổng** | | **2.200.000** | **380.000** |

Tất cả số liệu trong bài là dữ liệu giả định để học cách xây dựng phép tính. Sales của từng đơn đều lớn hơn 0 và Profit không bị thiếu.

### 3.1. Tỷ lệ trên từng đơn

| Order ID | Sales | Profit | Profit / Sales |
|---|---:|---:|---:|
| O001 | 1.000.000 | 200.000 | 20% |
| O002 | 100.000 | 50.000 | 50% |
| O003 | 900.000 | 90.000 | 10% |
| O004 | 200.000 | 40.000 | 20% |

Trung bình tỷ lệ từng đơn:

\[
\frac{20\%+50\%+10\%+20\%}{4}=25\%
\]

Tỷ số của hai tổng:

\[
\frac{380.000}{2.200.000}=17,2727\%\approx17,27\%
\]

Hai kết quả khác nhau 7,73 điểm phần trăm. Sự khác biệt xuất hiện vì đơn O002 có doanh thu nhỏ nhưng tỷ lệ 50%, trong khi đơn O001 có doanh thu lớn hơn nhiều và tỷ lệ 20%. AVG cho mỗi đơn một trọng số bằng nhau; tỷ số của hai tổng cho đơn có doanh thu lớn ảnh hưởng nhiều hơn.

## 4. Tạo calculated fields trong Tableau

Kết nối dữ liệu có các trường Order ID, Region, Sales và Profit. Mở worksheet, trong Data pane chọn **Create Calculated Field**.

### 4.1. Tỷ số của hai tổng

Tạo calculated field tên **Margin - Ratio of Totals**:

~~~tableau
IF SUM([Sales]) = 0 THEN
    NULL
ELSE
    SUM([Profit]) / SUM([Sales])
END
~~~

Cả tử số và mẫu số đều được tổng hợp ở cấp độ mark hiện tại của view. Khi không có doanh thu hoặc tổng doanh thu bằng 0, phép tính trả NULL vì tỷ lệ không xác định.

### 4.2. Tỷ số ở từng dòng

Tạo calculated field tên **Margin - Row Ratio**:

~~~tableau
IF ISNULL([Sales])
    OR ISNULL([Profit])
    OR [Sales] = 0
THEN
    NULL
ELSE
    [Profit] / [Sales]
END
~~~

Đây là phép tính ở cấp dòng dữ liệu. Mỗi dòng có Sales và Profit hợp lệ sẽ trả về tỷ lệ riêng.

### 4.3. Trung bình các tỷ số từng dòng

Tạo calculated field tên **Margin - Average Row Ratio**:

~~~tableau
AVG([Margin - Row Ratio])
~~~

AVG lấy trung bình các tỷ số hợp lệ trong phạm vi mark hiện tại. Tableau bỏ qua giá trị NULL trong phép AVG. Vì vậy, phải xác định trước những dòng nào được coi là hợp lệ và bảo đảm quy tắc đó phù hợp nghiệp vụ.

Khi kéo Margin - Row Ratio vào view, kiểm tra aggregation đang là AVG. Nếu Tableau tự đặt SUM, hãy đổi aggregation; cộng các tỷ lệ phần trăm của nhiều dòng thường không trả lời câu hỏi trung bình tỷ lệ.

### 4.4. Chênh lệch giữa hai cách tính

Có thể tạo thêm calculated field:

~~~tableau
[Margin - Average Row Ratio]
-
[Margin - Ratio of Totals]
~~~

Định dạng cả ba trường tỷ lệ là Percentage với hai chữ số thập phân. Chênh lệch nên được hiển thị dưới dạng điểm phần trăm; không gọi 7,73 điểm phần trăm là tăng trưởng 7,73%.

## 5. Đặt hai phép tính cạnh nhau trong worksheet

Để so sánh:

1. Kéo Region vào Rows.
2. Kéo Margin - Ratio of Totals vào Text.
3. Kéo Margin - Average Row Ratio vào Text cạnh trường thứ nhất, hoặc tạo Measure Names/Measure Values để trình bày thành hai cột.
4. Thêm SUM(Sales) và SUM(Profit) làm cột kiểm tra.
5. Định dạng hai tỷ lệ thành Percentage.

Kết quả mong đợi:

| Region | SUM(Sales) | SUM(Profit) | Ratio of Totals | Average Row Ratio |
|---|---:|---:|---:|---:|
| North | 1.100.000 | 250.000 | 22,73% | 35,00% |
| South | 1.100.000 | 130.000 | 11,82% | 15,00% |
| **Tổng** | **2.200.000** | **380.000** | **17,27%** | **25,00%** |

Tổng North được tính từ (200.000 + 50.000) / (1.000.000 + 100.000) = 22,73%. Trung bình tỷ lệ của hai đơn North là (20% + 50%) / 2 = 35%.

Tổng South được tính từ (90.000 + 40.000) / (900.000 + 200.000) = 11,82%. Trung bình tỷ lệ của hai đơn South là (10% + 20%) / 2 = 15%.

## 6. Vì sao tỷ số của hai tổng là bình quân gia quyền?

Với mỗi dòng có Sales khác 0:

\[
\frac{\sum_i Profit_i}{\sum_i Sales_i}
=
\frac{\sum_i
\left(Sales_i\times\frac{Profit_i}{Sales_i}\right)}
{\sum_i Sales_i}
\]

Khi Sales của các dòng đều dương, tỷ số của hai tổng chính là trung bình gia quyền của các tỷ số từng dòng, trong đó trọng số của mỗi dòng là tỷ trọng doanh thu của dòng đó trong tổng doanh thu.

Với bộ dữ liệu mẫu:

| Đơn hàng | Margin | Tỷ trọng Sales | Đóng góp vào margin gia quyền |
|---|---:|---:|---:|
| O001 | 20% | 45,45% | 9,09 điểm % |
| O002 | 50% | 4,55% | 2,27 điểm % |
| O003 | 10% | 40,91% | 4,09 điểm % |
| O004 | 20% | 9,09% | 1,82 điểm % |
| **Tổng** | | **100%** | **17,27%** |

Đơn O001 có gần một nửa doanh thu nên đóng góp lớn hơn O002, dù tỷ lệ O002 cao hơn. Đây là lý do tỷ số của hai tổng không bằng trung bình cộng đơn giản của các tỷ lệ.

Lưu ý: diễn giải bình quân gia quyền theo trọng số Sales dễ hiểu nhất khi các mẫu số đều dương. Nếu Sales có cả giá trị dương và âm, trọng số có thể âm và tổng mẫu số có thể gần 0; khi đó tỷ số vẫn có thể tính được về mặt đại số nhưng không còn là trung bình gia quyền thông thường nằm giữa các tỷ lệ thành phần.

## 7. Chọn công thức theo mục tiêu báo cáo

| Mục tiêu | Công thức nên cân nhắc | Vì sao |
|---|---|---|
| Biên lợi nhuận tổng thể của công ty | SUM(Profit) / SUM(Sales) | Doanh thu lớn có trọng số lớn hơn |
| Biên lợi nhuận tổng thể của một vùng | SUM(Profit) / SUM(Sales) theo Region | Tính trên tổng doanh thu và lợi nhuận của vùng |
| Biên lợi nhuận trung bình của một đơn hàng | AVG(Order Margin) | Mỗi đơn hàng có trọng số ngang nhau |
| Biên lợi nhuận trung bình của một cửa hàng | AVG(Store Margin) | Mỗi cửa hàng có trọng số ngang nhau |
| Tỷ lệ chuyển đổi trung bình mỗi chiến dịch | AVG(Conversion Rate per Campaign) | Mỗi chiến dịch có thể được coi trọng ngang nhau |
| Tỷ lệ chuyển đổi toàn bộ khách truy cập | SUM(Conversions) / SUM(Visitors) | Mỗi lượt truy cập đóng góp vào mẫu số chung |

Không có công thức nào luôn đúng cho mọi KPI. Câu hỏi quyết định là: **đơn vị nào cần có trọng số ngang nhau?** Nếu câu trả lời là doanh thu, lượt truy cập hoặc số lượng, tỷ số tổng thường phù hợp. Nếu câu trả lời là mỗi đơn hàng, cửa hàng hoặc chiến dịch, trung bình ở đúng cấp đó có thể phù hợp.

### 7.1. Tránh gọi mọi AVG là trung bình khách hàng/đơn hàng

AVG([Profit] / [Sales]) chỉ là trung bình tỷ lệ trên từng **dòng nguồn**. Nếu nguồn có một dòng cho mỗi sản phẩm trong đơn hàng, đây là trung bình biên lợi nhuận dòng sản phẩm, không phải trung bình biên lợi nhuận đơn hàng.

Tên chỉ tiêu phải thể hiện đúng grain: Average Line Margin, Average Order Margin hoặc Average Store Margin. Không dùng nhãn chung “Average Margin” nếu người xem không biết đơn vị được lấy trung bình.

## 8. Grain của dữ liệu quyết định ý nghĩa của AVG

Đây là lỗi thường gặp khi dữ liệu fact có nhiều dòng cho một đối tượng nghiệp vụ. Giả sử một đơn hàng có ba dòng sản phẩm. Nếu tính AVG([Profit]/[Sales]) trên fact, đơn hàng có ba dòng sẽ được tính ba lần. Đơn hàng chỉ có một dòng sẽ được tính một lần.

Vì vậy:

- Một dòng nguồn = một đơn hàng: AVG tỷ lệ dòng có thể là Average Order Margin.
- Một dòng nguồn = một dòng sản phẩm: AVG tỷ lệ dòng là Average Line Margin.
- Một dòng nguồn = một ngày của cửa hàng: AVG tỷ lệ dòng là Average Store-Day Margin.

Muốn lấy trung bình mỗi đơn hàng từ fact ở grain dòng sản phẩm, phải tính tổng Sales và Profit theo Order ID trước, rồi mới tính tỷ lệ đơn hàng.

### 8.1. Tính tỷ lệ ở cấp đơn hàng bằng FIXED LOD

Tạo hai calculated fields:

~~~tableau
Order Sales =
{ FIXED [Order ID] : SUM([Sales]) }
~~~

~~~tableau
Order Profit =
{ FIXED [Order ID] : SUM([Profit]) }
~~~

Order ID trong FIXED phải là khóa duy nhất của đơn hàng trên toàn bộ tập dữ liệu. Nếu mã đơn được tái sử dụng giữa công ty, hệ thống nguồn hoặc năm, hãy dùng khóa ghép đầy đủ (ví dụ SourceSystem + CompanyKey + Order ID) để không gộp nhầm hai đơn khác nhau.

Sau đó tạo:

~~~tableau
Order Margin =
IF ISNULL([Order Sales]) OR [Order Sales] = 0 THEN
    NULL
ELSE
    [Order Profit] / [Order Sales]
END
~~~

Để tính trung bình mỗi đơn hàng theo Region, đưa Region vào Rows, Order ID vào Detail để mỗi mark tương ứng một đơn hàng, sau đó dùng table calculation:

~~~tableau
WINDOW_AVG(MIN([Order Margin]))
~~~

Đặt **Compute Using** theo Order ID và phân vùng theo Region. MIN lấy một giá trị Order Margin tại mark của đơn hàng; WINDOW_AVG tính trung bình các mark đơn hàng trong từng vùng. Kiểm tra lại cấu hình addressing/partitioning khi thêm dimension vào view.

FIXED LOD được đánh giá trước các dimension filter thông thường. Nếu bộ lọc sản phẩm hoặc thời gian phải thay đổi tổng Sales/Profit ở cấp đơn hàng, cần xem xét đưa filter đó vào Context hoặc dùng cách LOD khác phù hợp. Không giả định FIXED luôn chịu mọi filter theo cùng thứ tự với phép tính thông thường.

## 9. Ảnh hưởng của dimension và filter trong Tableau

Tableau tính aggregate theo mức chi tiết của view. Khi kéo Region, Category, Month hoặc Customer vào Rows/Columns, mỗi mark đại diện cho một nhóm dữ liệu khác nhau. Cả SUM/SUM và AVG(row ratio) đều được tính lại trong phạm vi của từng mark.

Ví dụ:

- Chỉ có Region trong view: mỗi mark là một vùng.
- Region và Category: mỗi mark là một tổ hợp vùng-category.
- Region, Category và Month: mỗi mark là một tổ hợp ba chiều.

Vì vậy, khi thêm dimension, hai tỷ lệ có thể thay đổi khác nhau. Điều này không nhất thiết là lỗi; đó là kết quả của việc thay đổi nhóm được tổng hợp.

### 9.1. Kiểm tra filter

Kiểm tra các filter chính:

- Date filter: kỳ nào được tính vào tử số và mẫu số?
- Region filter: tỷ lệ được tính cho vùng đang chọn hay toàn bộ vùng?
- Product filter: doanh thu và lợi nhuận có cùng phạm vi sản phẩm không?
- Customer filter: có đang giới hạn vào nhóm khách cụ thể?
- Data source filter: có loại bỏ một số dòng trước khi workbook tính toán không?

Nếu chỉ một trường bị lọc khác phạm vi, tỷ số có thể sai về ý nghĩa. Tử số và mẫu số phải cùng tập dòng hợp lệ, trừ khi định nghĩa KPI nói rõ cách khác.

### 9.2. So sánh ở cùng cấp độ

Khi đặt hai công thức cạnh nhau, bảo đảm:

1. Cùng data source.
2. Cùng filter context.
3. Cùng tập dòng hợp lệ.
4. Cùng dimension trong view.
5. Cùng cách xử lý NULL và mẫu số bằng 0.

Nếu không, chênh lệch có thể đến từ phạm vi dữ liệu thay vì bản chất hai phép tính.

## 10. Xử lý mẫu số bằng 0 và dữ liệu thiếu

Một tỷ lệ có mẫu số bằng 0 không được định nghĩa. Không tự động thay kết quả bằng 0%, vì 0% có nghĩa là có mẫu số hợp lệ nhưng tử số bằng 0; hai trường hợp khác nhau.

### 10.1. Quy tắc dòng hợp lệ

Trong ví dụ chính, tất cả dòng có Sales lớn hơn 0 và Profit không NULL. Với dữ liệu thực tế, cần thống nhất quy tắc:

| Sales | Profit | Xử lý gợi ý |
|---:|---:|---|
| Lớn hơn 0 | Có giá trị | Tính tỷ lệ |
| 0 | 0 | Tỷ lệ không xác định; trả NULL |
| 0 | Khác 0 | Kiểm tra chất lượng dữ liệu hoặc quy tắc điều chỉnh |
| NULL | Có/không có | Thiếu mẫu số; không tự coi là 0 |
| Có giá trị | NULL | Thiếu tử số; không tự coi là lợi nhuận 0 |
| Âm | Có giá trị | Xác nhận quy ước hoàn trả/điều chỉnh và ý nghĩa tỷ lệ |

### 10.2. Tạo hai trường giá trị hợp lệ

Nếu chính sách KPI quy định chỉ các dòng có cả Sales và Profit, đồng thời Sales khác 0, mới được tham gia, có thể tạo:

~~~tableau
Eligible Sales =
IF NOT ISNULL([Sales])
    AND NOT ISNULL([Profit])
    AND [Sales] <> 0
THEN
    [Sales]
END
~~~

~~~tableau
Eligible Profit =
IF NOT ISNULL([Sales])
    AND NOT ISNULL([Profit])
    AND [Sales] <> 0
THEN
    [Profit]
END
~~~

Sau đó dùng hai trường này cho cả hai công thức:

~~~tableau
Margin - Ratio of Eligible Totals =
IF SUM([Eligible Sales]) = 0 THEN
    NULL
ELSE
    SUM([Eligible Profit]) / SUM([Eligible Sales])
END
~~~

~~~tableau
Margin - Average Eligible Row Ratio =
AVG(
    IF ISNULL([Eligible Sales]) THEN
        NULL
    ELSE
        [Eligible Profit] / [Eligible Sales]
    END
)
~~~

Các trường hợp bị loại phải được theo dõi bằng một chỉ tiêu chất lượng dữ liệu riêng. Nếu Sales âm là giao dịch hoàn trả hợp lệ, không loại âm chỉ vì nó âm; phải xác định chính sách cho net sales và mẫu số âm.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Hai tỷ lệ giống nhau ngoài dự kiến | Mọi dòng có mẫu số bằng nhau hoặc tỷ lệ từng dòng gần như nhau | Kiểm tra phân bố Sales và Row Margin |
| AVG tỷ lệ cao hơn nhiều | Dòng doanh thu nhỏ có tỷ lệ cao, mỗi dòng được tính trọng số ngang nhau | So sánh tỷ trọng doanh thu và xác định mục tiêu KPI |
| Tổng khác trung bình các tháng | Tỷ lệ không phải chỉ tiêu cộng được | Tính lại SUM(Profit)/SUM(Sales) ở tổng |
| Average Order Margin bị lệch | Fact có grain dòng sản phẩm nhưng đang AVG theo dòng | Tổng hợp Sales/Profit theo Order ID trước |
| Báo lỗi aggregate/non-aggregate | Trộn trường cấp dòng và trường aggregate trong cùng biểu thức | Dùng công thức SUM/SUM hoặc AVG(row expression) nhất quán |
| Kết quả thay đổi khi thêm dimension | View thay đổi mức chi tiết mark | Xác nhận grain và câu hỏi mà mỗi mark đại diện |
| Tỷ lệ trả NULL | Tổng Sales bằng 0 hoặc không có dữ liệu hợp lệ | Kiểm tra mẫu số, filter và chất lượng dữ liệu |
| Tỷ lệ quá lớn hoặc âm bất thường | Sales âm, Profit thiếu hoặc tử/mẫu khác phạm vi | Đối soát dòng hoàn trả và quy tắc dữ liệu |
| FIXED LOD không đổi theo filter | FIXED không chịu dimension filter thông thường | Kiểm tra Context filter hoặc chọn loại LOD phù hợp |

## 12. Trình bày hai chỉ tiêu trên dashboard

Nếu báo cáo cần cho người quản lý hiểu vì sao hai cách tính khác nhau, nên hiển thị cả hai nhưng đặt nhãn đầy đủ:

- **Biên lợi nhuận trên tổng doanh thu:** 17,27%.
- **Biên lợi nhuận trung bình mỗi đơn:** 25,00%.

Thêm chú giải:

- Chỉ tiêu thứ nhất được tính từ tổng lợi nhuận chia tổng doanh thu.
- Chỉ tiêu thứ hai là trung bình tỷ lệ của từng đơn hàng, mỗi đơn có trọng số ngang nhau.

Không đặt hai số cạnh nhau mà không có định nghĩa. Người xem có thể tưởng chúng là hai phiên bản của cùng một KPI và cho rằng một trong hai bị sai.

### 12.1. Biểu đồ kiểm tra phân bố

Có thể tạo histogram hoặc box plot cho Row Margin để xem phân bố tỷ lệ từng dòng. Thêm Sales vào tooltip để nhận ra dòng doanh thu rất nhỏ có thể làm tỷ lệ cao nhưng ít ảnh hưởng đến tỷ số tổng.

Ví dụ O002 có margin 50% nhưng chỉ đóng góp 4,55% doanh thu. Nó chiếm 25% số đơn trong mẫu, nên ảnh hưởng đáng kể đến trung bình đơn hàng, nhưng ảnh hưởng nhỏ hơn tới biên lợi nhuận toàn bộ doanh thu.

### 12.2. Ghi rõ grain trên tiêu đề

Nhãn nên phản ánh cấp đo:

- Average line margin — trung bình theo dòng sản phẩm.
- Average order margin — trung bình theo đơn hàng.
- Average store margin — trung bình theo cửa hàng.
- Overall margin — tỷ số tổng lợi nhuận/tổng doanh thu.

Định nghĩa nên xuất hiện trong tooltip hoặc mô tả KPI để người dùng có thể tự kiểm tra.

## 13. Ma trận kiểm thử

Dùng bốn đơn hàng trong mục 3 để kiểm tra:

| Test | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| T01 — Overall ratio | SUM(Profit) / SUM(Sales) | 380.000 / 2.200.000 = 17,27% |
| T02 — Average rows | AVG(Profit / Sales) | (20% + 50% + 10% + 20%) / 4 = 25,00% |
| T03 — North | Filter Region = North | Ratio of Totals 22,73%; Average Row Ratio 35,00% |
| T04 — South | Filter Region = South | Ratio of Totals 11,82%; Average Row Ratio 15,00% |
| T05 — Total mark | Bỏ Region khỏi view | Hai chỉ tiêu trở về 17,27% và 25,00% |
| T06 — Equal denominator | Tạo test copy có Sales bằng nhau ở mọi dòng | Hai cách tính bằng nhau nếu cùng tập dòng hợp lệ |
| T07 — Zero denominator | Thêm một dòng Sales = 0 | Row Ratio trả NULL; xác nhận chính sách loại dòng |
| T08 — Missing value | Thêm Sales hoặc Profit = NULL | Cùng một quy tắc loại/giữ cho cả hai công thức |
| T09 — Detail grain | Chuyển nguồn sang nhiều dòng sản phẩm mỗi đơn | AVG row ratio được nhận diện là line-level |
| T10 — Order grain | Tổng hợp theo Order ID trước khi AVG | Mỗi đơn chỉ có một trọng số |
| T11 — Dimension filter | Thêm Category hoặc Month | Hai chỉ tiêu tính lại trên cùng phạm vi dòng |
| T12 — Negative denominator | Thêm giao dịch hoàn trả | Kiểm tra quy ước tỷ lệ với mẫu số âm |

T06 nên tạo trên bản sao dữ liệu để không làm thay đổi fixture gốc. Ví dụ nếu mọi dòng có Sales = 100.000 và Profit lần lượt là 20.000, 50.000, 10.000, 20.000 thì cả hai cách tính đều cho 25%.

## 14. Bài tập thực hành

Dùng dữ liệu:

| Order ID | Region | Sales | Profit |
|---|---|---:|---:|
| A01 | East | 2.000.000 | 300.000 |
| A02 | East | 200.000 | 60.000 |
| A03 | West | 800.000 | 80.000 |
| A04 | West | 1.000.000 | 250.000 |

**Yêu cầu:**

1. Tính tỷ lệ Profit/Sales của từng đơn.
2. Tính AVG tỷ lệ từng đơn.
3. Tính SUM(Profit)/SUM(Sales).
4. Tính riêng hai chỉ tiêu cho East và West.
5. Giải thích đơn nào có tỷ trọng doanh thu lớn nhất và ảnh hưởng tới tỷ số tổng ra sao.
6. Viết calculated field Tableau cho hai cách tính.
7. Nêu kết quả nếu thêm một đơn Sales = 0 và Profit = 0.
8. Nếu dữ liệu chuyển sang grain dòng sản phẩm, giải thích vì sao AVG tỷ lệ dòng không còn là Average Order Margin.

### Đáp án tự đối chiếu

| Đơn | Row Margin |
|---|---:|
| A01 | 15% |
| A02 | 30% |
| A03 | 10% |
| A04 | 25% |

- AVG row margin = (15% + 30% + 10% + 25%) / 4 = **20%**.
- Tổng Sales = 4.000.000; tổng Profit = 690.000.
- Ratio of Totals = 690.000 / 4.000.000 = **17,25%**.
- East: Sales 2.200.000; Profit 360.000; Ratio of Totals 16,36%; Average Row Ratio 22,50%.
- West: Sales 1.800.000; Profit 330.000; Ratio of Totals 18,33%; Average Row Ratio 17,50%.
- A01 có doanh thu lớn nhất (2.000.000, chiếm 50% tổng doanh thu), vì vậy tỷ lệ 15% của A01 ảnh hưởng lớn tới tỷ số tổng.
- Đơn có Sales = 0 và Profit = 0 có tỷ lệ không xác định; theo công thức đã nêu, Row Margin trả NULL và AVG bỏ qua dòng đó. Chính sách loại dòng phải được áp dụng nhất quán.
- Nếu nguồn có nhiều dòng sản phẩm mỗi đơn, cần tổng hợp Sales và Profit theo Order ID trước khi lấy trung bình tỷ lệ cấp đơn.

## 15. Checklist và ghi nhớ

- [ ] Đã xác định câu hỏi kinh doanh cần trả lời.
- [ ] Đã xác định grain của một dòng nguồn.
- [ ] Đã phân biệt tỷ số của hai tổng với trung bình tỷ số từng dòng.
- [ ] Đã tạo calculated field SUM(Profit)/SUM(Sales).
- [ ] Đã tạo calculated field tỷ lệ từng dòng và AVG của tỷ lệ đó.
- [ ] Đã dùng cùng filter và tập dòng hợp lệ cho hai công thức.
- [ ] Đã xử lý mẫu số 0, NULL và giá trị âm theo chính sách KPI.
- [ ] Đã kiểm tra kết quả ở tổng thể và từng dimension.
- [ ] Đã xác định AVG đang tính theo dòng, đơn hàng, cửa hàng hay cấp nào khác.
- [ ] Đã tổng hợp ở đúng grain trước khi lấy AVG nếu nguồn có nhiều dòng cho một đối tượng.
- [ ] Đã kiểm tra FIXED LOD và thứ tự áp dụng filter nếu sử dụng.
- [ ] Đã đặt nhãn và tooltip giải thích rõ trọng số của mỗi chỉ tiêu.

SUM(Profit)/SUM(Sales) đo tỷ lệ trên tổng giá trị và thường là bình quân gia quyền theo doanh thu khi mẫu số từng dòng dương. AVG(Profit/Sales) cho mỗi dòng nguồn trọng số ngang nhau. Hai kết quả khác nhau không có nghĩa một công thức sai; chúng đo hai khái niệm khác nhau. Hãy xác định grain, câu hỏi kinh doanh và quy tắc xử lý dữ liệu trước khi chọn công thức, rồi kiểm tra lại kết quả ở tổng thể, từng dimension và các trường hợp mẫu số bằng 0/NULL.
