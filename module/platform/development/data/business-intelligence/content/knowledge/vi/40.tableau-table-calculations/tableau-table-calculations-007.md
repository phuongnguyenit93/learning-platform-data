# Tạo trung bình trượt và kiểm tra số mốc thực tế ở đầu cửa sổ

> **Chương:** Table Calculation trong Tableau  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Trung bình trượt (moving average) làm mượt biến động của chuỗi thời gian bằng cách lấy trung bình một số mốc gần nhất. Trong Tableau, các hàm table calculation như WINDOW_AVG tính toán trên những mark đang có trong view. Vì vậy, ở đầu chuỗi, cửa sổ ba mốc chưa đủ ba giá trị: phép tính vẫn có thể trả về trung bình của một hoặc hai mốc hiện có.

Khi dùng kết quả cho báo cáo, cần trả lời hai câu hỏi: cửa sổ hiện tại có bao nhiêu mark thực tế và có đủ số giá trị hợp lệ để công bố trung bình ba kỳ hay chưa? Bài này dựng chuỗi doanh thu theo tháng và khu vực, tính trung bình trượt ba mark, đếm số mark trong cửa sổ, rồi tạo một measure chỉ hiển thị khi cửa sổ đã đủ ba mark.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Hiểu table calculation được tính trên các mark sau khi dữ liệu đã được tổng hợp trong view.
2. Tạo trường tháng ở đúng cấp thời gian.
3. Dựng chuỗi doanh thu theo tháng bằng Rows, Columns và Marks.
4. Tạo trung bình trượt ba mark bằng WINDOW_AVG.
5. Đếm số mark hiện có trong cửa sổ bằng WINDOW_COUNT.
6. Phân biệt số mark trong cửa sổ với số giá trị measure khác null.
7. Thiết lập addressing và partitioning để tính riêng từng Region.
8. Phân biệt trung bình trượt một phần ở đầu chuỗi với trung bình chỉ công bố khi đủ ba mark.
9. Phát hiện trường hợp thiếu tháng làm cửa sổ ba mark không còn tương đương ba tháng lịch.
10. Đối chiếu kết quả Tableau với phép tính độc lập từ bảng nguồn.

## 2. Bảng nguồn và cấp độ của mỗi mark

Dùng bảng SalesByMonth với một dòng cho mỗi Region trong mỗi tháng. Cột Month là ngày đầu tháng và được lưu kiểu Date.

| Month | Region | Sales (nghìn VND) |
|---|---|---:|
| 2026-01-01 | North | 100 |
| 2026-02-01 | North | 120 |
| 2026-03-01 | North | 90 |
| 2026-04-01 | North | 150 |
| 2026-05-01 | North | 130 |
| 2026-06-01 | North | 160 |
| 2026-01-01 | South | 80 |
| 2026-02-01 | South | 100 |
| 2026-03-01 | South | 110 |
| 2026-04-01 | South | 90 |
| 2026-05-01 | South | 120 |
| 2026-06-01 | South | 140 |

**Grain của bảng:** một dòng cho một cặp Region–Month. Tổng doanh thu North = 750, South = 640 và toàn bộ nguồn = **1.390 nghìn VND**.

Khi dựng view với Month và Region, Tableau tạo một mark cho mỗi cặp Region–Month. Bảng nguồn có 12 dòng nên view cơ sở có 12 mark: sáu tháng cho North và sáu tháng cho South.

Trong dữ liệu giao dịch thật, một tháng có thể có hàng trăm hoặc hàng nghìn dòng. Khi view chỉ có Month và Region, Tableau tổng hợp các dòng đó thành một mark cho mỗi cặp Region–Month. WINDOW_AVG sau đó tính trên các mark đã tổng hợp, không chạy trực tiếp trên từng giao dịch thô.

## 3. Tính kết quả chuẩn trước khi tạo table calculation

Trước khi mở Tableau, tính trung bình trượt theo từng Region từ bảng nguồn. Cửa sổ ba mark gồm tháng hiện tại và hai mark liền trước trong cùng Region.

### 3.1. Doanh thu North

| Month | Sales | Số mark trong cửa sổ | Trung bình trượt 3 mark |
|---|---:|---:|---:|
| Jan | 100 | 1 | 100,00 |
| Feb | 120 | 2 | 110,00 |
| Mar | 90 | 3 | 103,33 |
| Apr | 150 | 3 | 120,00 |
| May | 130 | 3 | 123,33 |
| Jun | 160 | 3 | 146,67 |

Ví dụ:

MA Mar = (100 + 120 + 90) / 3 = 103,33

MA Apr = (120 + 90 + 150) / 3 = 120

### 3.2. Doanh thu South

| Month | Sales | Số mark trong cửa sổ | Trung bình trượt 3 mark |
|---|---:|---:|---:|
| Jan | 80 | 1 | 80,00 |
| Feb | 100 | 2 | 90,00 |
| Mar | 110 | 3 | 96,67 |
| Apr | 90 | 3 | 100,00 |
| May | 120 | 3 | 106,67 |
| Jun | 140 | 3 | 116,67 |

### 3.3. Quy tắc ở đầu chuỗi

Trong hai tháng đầu, chưa có đủ ba mark:

- Tháng đầu: cửa sổ chỉ có mark hiện tại.
- Tháng thứ hai: cửa sổ có mark hiện tại và một mark trước đó.
- Từ tháng thứ ba: cửa sổ có đủ ba mark.

WINDOW_AVG vẫn tính trung bình trên những giá trị hiện có trong cửa sổ. Nếu báo cáo chỉ chấp nhận trung bình ba kỳ đầy đủ, cần kiểm tra số mark trước khi hiển thị kết quả.

## 4. Kết nối nguồn và chuẩn hóa trường tháng

Trong Tableau Desktop:

1. Kết nối tới file Excel hoặc nguồn dữ liệu có bảng SalesByMonth.
2. Mở Data Source và kiểm tra đủ 12 dòng.
3. Xác nhận Month có kiểu Date, Sales có kiểu Number.
4. Nếu nguồn là ngày giao dịch, tạo calculated field Sales Month:

~~~tableau
DATETRUNC('month', [Order Date])
~~~

5. Đổi tên trường thành Sales Month và dùng trường này làm trục thời gian.

DATETRUNC đưa mọi ngày trong cùng tháng về ngày đầu tháng. Điều này giúp view có một giá trị ngày đại diện cho mỗi tháng. Nếu dữ liệu có nhiều năm, không dùng riêng tên tháng January, February... làm khóa thời gian vì tháng cùng tên ở các năm khác nhau sẽ bị gộp.

## 5. Dựng view doanh thu theo tháng và Region

Tạo worksheet và đổi tên thành Monthly Sales:

1. Kéo Month hoặc Sales Month vào Columns.
2. Chọn cấp Month/Year hoặc dùng ngày tháng đã truncate ở cấp tháng.
3. Đặt trục thời gian theo thứ tự tăng dần.
4. Kéo Sales vào Rows, xác nhận aggregation là SUM(Sales).
5. Chọn mark type Line.
6. Kéo Region vào Color trên Marks card.
7. Kiểm tra có hai đường: North và South.

Kết quả doanh thu đầu vào:

| Month | North | South |
|---|---:|---:|
| Jan | 100 | 80 |
| Feb | 120 | 100 |
| Mar | 90 | 110 |
| Apr | 150 | 90 |
| May | 130 | 120 |
| Jun | 160 | 140 |

Nếu mỗi tháng có nhiều dòng giao dịch, view vẫn phải tạo một mark cho mỗi cặp Region–Month sau khi SUM(Sales). Nếu số mark nhiều hơn 12 trong fixture này, kiểm tra có trường như OrderID, Product hoặc LineID đang vô tình chia nhỏ view hay không.

## 6. Hiểu cửa sổ và hướng tính

Table calculation WINDOW_AVG có dạng:

~~~tableau
WINDOW_AVG(expression, start, end)
~~~

- expression là giá trị cần tính trung bình, thường là một measure đã aggregate như SUM([Sales]).
- start là vị trí tương đối bắt đầu so với mark hiện tại.
- end là vị trí tương đối kết thúc so với mark hiện tại.
- Số âm chỉ các mark trước đó; 0 là mark hiện tại; số dương chỉ các mark phía sau.

Với cửa sổ ba mark kết thúc tại mark hiện tại:

~~~tableau
WINDOW_AVG(SUM([Sales]), -2, 0)
~~~

Giá trị **-2** là hai mark trước đó; **0** là mark hiện tại. Tableau tính trung bình trên tối đa ba mark thuộc cửa sổ này trong partition hiện tại.

Đây là cửa sổ theo **số mark**, không tự động có nghĩa là ba tháng lịch. Nếu tháng bị thiếu khỏi view, hai mark trước đó có thể cách tháng hiện tại nhiều hơn hai tháng. Cần xử lý riêng lịch thiếu ở mục 13.

## 7. Tạo calculated field trung bình trượt

Chọn Analysis → Create Calculated Field và đặt tên Moving Average 3 Marks.

Nhập:

~~~tableau
WINDOW_AVG(SUM([Sales]), -2, 0)
~~~

Đưa Moving Average 3 Marks vào Rows để tạo worksheet riêng, hoặc thay SUM(Sales) bằng trường này trong một sheet khác. Chọn mark type Line và giữ Region trên Color.

Kết quả ở đầu chuỗi:

- North: Jan = 100; Feb = 110; Mar = 103,33.
- South: Jan = 80; Feb = 90; Mar = 96,67.

Lưu ý: đây là trung bình trượt có dùng phần dữ liệu hiện có ở đầu chuỗi. Tháng Jan được tính bằng một giá trị; tháng Feb được tính bằng hai giá trị. Không gọi hai kết quả đầu này là trung bình đủ ba tháng.

## 8. Đếm số mark thực tế trong cửa sổ

Tạo calculated field Marks in 3-Mark Window:

~~~tableau
WINDOW_COUNT(1, -2, 0)
~~~

WINDOW_COUNT đếm số giá trị khác null của biểu thức trong cửa sổ. Biểu thức hằng số 1 có mặt ở mỗi mark, nên kết quả thể hiện số mark đang tồn tại trong cửa sổ table calculation.

Với fixture hiện tại, kết quả ở mỗi Region:

| Month | Marks in 3-Mark Window |
|---|---:|
| Jan | 1 |
| Feb | 2 |
| Mar | 3 |
| Apr | 3 |
| May | 3 |
| Jun | 3 |

Đưa Region vào Rows, Month vào Columns và Marks in 3-Mark Window vào Text trên Marks card để xem số mark theo từng kỳ. Bảng phải hiển thị cùng chuỗi 1, 2, 3, 3, 3, 3 cho cả North và South.

### 8.1. Số mark khác số giá trị Sales hợp lệ

Nếu một mark có tồn tại nhưng SUM(Sales) trả null, WINDOW_COUNT(1, -2, 0) vẫn đếm mark đó. Nếu muốn đếm số giá trị doanh thu khác null, tạo thêm:

~~~tableau
Sales Values in 3-Mark Window =
WINDOW_COUNT(SUM([Sales]), -2, 0)
~~~

Hai phép đếm trả lời hai câu hỏi khác nhau:

- WINDOW_COUNT(1, -2, 0): có bao nhiêu mark đang tồn tại trong cửa sổ?
- WINDOW_COUNT(SUM([Sales]), -2, 0): có bao nhiêu mark có giá trị Sales khác null?

Với dữ liệu mẫu không có Sales null, hai phép đếm giống nhau. Trong dữ liệu thực, chúng có thể khác nhau. Hãy chọn đúng điều kiện nghiệp vụ trước khi quyết định có đủ dữ liệu để hiển thị trung bình hay không.

## 9. Chỉ hiển thị trung bình khi đủ ba mark

Nếu báo cáo yêu cầu cửa sổ đầy đủ ba mark, tạo calculated field Moving Average Full 3 Marks:

~~~tableau
IF WINDOW_COUNT(1, -2, 0) = 3 THEN
    WINDOW_AVG(SUM([Sales]), -2, 0)
END
~~~

Kết quả:

| Month | Moving Average 3 Marks | Moving Average Full 3 Marks |
|---|---:|---:|
| Jan | 100,00 | Null |
| Feb | 110,00 | Null |
| Mar | 103,33 | 103,33 |
| Apr | 120,00 | 120,00 |
| May | 123,33 | 123,33 |
| Jun | 146,67 | 146,67 |

Nếu muốn yêu cầu ba giá trị Sales không null, thay điều kiện đếm mark bằng:

~~~tableau
IF WINDOW_COUNT(SUM([Sales]), -2, 0) = 3 THEN
    WINDOW_AVG(SUM([Sales]), -2, 0)
END
~~~

Đây là lựa chọn chặt hơn: một mark có thể tồn tại nhưng không có giá trị Sales; khi đó số mark là ba nhưng số giá trị Sales hợp lệ chỉ là hai.

Không thay null bằng 0 một cách tự động. Sales null có thể mang nghĩa chưa có dữ liệu, chưa tải xong hoặc không áp dụng; Sales = 0 là một giá trị kinh doanh có ý nghĩa khác.

## 10. Thiết lập Addressing và Partitioning

Đây là bước quyết định moving average chạy đúng theo tháng và được tính riêng từng Region.

Trên worksheet Moving Average 3 Marks:

1. Nhấp phải pill Moving Average 3 Marks.
2. Chọn Edit Table Calculation.
3. Chọn Specific Dimensions.
4. Đánh dấu Sales Month/Month là dimension dùng để address (tính dọc theo chuỗi).
5. Để Region không được đánh dấu để Region trở thành partition.
6. Xác nhận tháng được sắp xếp tăng dần.

Ý nghĩa:

- **Addressing:** chiều mà table calculation di chuyển qua các mark. Ở đây là Month.
- **Partitioning:** nhóm mark mà phép tính được khởi động lại. Ở đây là từng Region.

Nếu đánh dấu cả Month và Region, phép tính có thể chạy qua ranh giới giữa hai Region tùy cấu trúc view. Nếu chỉ chọn Region làm addressing, cửa sổ sẽ đi theo Region thay vì tháng. Kiểm tra lại cấu hình sau khi thay đổi Rows, Columns, Color hoặc Detail vì các trường trong view có thể làm thay đổi cách Tableau tính table calculation.

## 11. Kiểm tra số mark ở đầu mỗi partition

Tạo worksheet Window QA:

1. Đặt Region vào Rows.
2. Đặt Month vào Columns.
3. Đặt Marks in 3-Mark Window vào Text.
4. Đặt Moving Average 3 Marks vào Tooltip hoặc Text trong một sheet kiểm tra riêng.
5. Xác nhận Compute Using vẫn address theo Month và partition theo Region.

Kết quả:

| Region | Jan | Feb | Mar | Apr | May | Jun |
|---|---:|---:|---:|---:|---:|---:|
| North | 1 | 2 | 3 | 3 | 3 | 3 |
| South | 1 | 2 | 3 | 3 | 3 | 3 |

Mỗi Region bắt đầu một partition riêng, nên số mark của tháng Jan luôn là 1 dù view có Region khác. Nếu South bắt đầu với số 2 hoặc 3, kiểm tra Region đã thực sự là partition chưa.

## 12. So sánh ba cách xử lý cửa sổ đầu chuỗi

| Cách tính | Jan | Feb | Mar trở đi | Khi nào dùng |
|---|---|---|---|---|
| WINDOW_AVG trực tiếp | Trung bình 1 mark | Trung bình 2 mark | Trung bình 3 mark | Muốn hiển thị xu hướng ngay từ đầu và chấp nhận cửa sổ chưa đầy |
| Chỉ hiện khi đủ 3 mark | Null | Null | Trung bình 3 mark | Báo cáo yêu cầu cửa sổ đầy đủ |
| Chỉ hiện khi đủ 3 giá trị Sales | Null nếu thiếu giá trị | Null nếu thiếu giá trị | Hiện khi có 3 Sales khác null | Báo cáo yêu cầu ba quan sát có giá trị |

Không có cách nào đúng cho mọi trường hợp. Chọn quy tắc theo mục đích chỉ số và ghi rõ trong tiêu đề, tooltip hoặc chú thích worksheet.

Ví dụ:

- Moving average (available marks) — trung bình trên các mark đang có.
- Moving average (full 3 marks) — chỉ hiển thị khi đủ ba mark.
- Moving average (3 valid sales) — chỉ hiển thị khi có đủ ba giá trị Sales hợp lệ.

## 13. Khi thiếu tháng: ba mark không đồng nghĩa ba tháng liên tiếp

Giả sử dữ liệu North không có mark tháng Feb. Nếu view chỉ có Jan, Mar, Apr, May..., phép tính ba mark tại Apr có thể dùng Jan, Mar và Apr. Đây là ba mark gần nhất, nhưng không phải ba tháng lịch liên tiếp.

Để moving average phản ánh đúng ba tháng lịch:

1. Tạo bảng lịch tháng liên tục cho toàn bộ giai đoạn báo cáo.
2. Đảm bảo mỗi Region có mark cho mỗi tháng cần phân tích, kể cả tháng không có giao dịch.
3. Dùng scaffold hoặc cấu trúc dữ liệu phù hợp để tạo các tổ hợp Region–Month còn thiếu.
4. Giữ Sales null khi chưa có quan sát; chỉ chuyển thành 0 nếu nghiệp vụ xác nhận tháng đó thực sự có doanh thu bằng 0.
5. Kiểm tra Marks in 3-Mark Window và Sales Values in 3-Mark Window để phân biệt mark hiện hữu với giá trị hợp lệ.

Show Missing Values có thể giúp hiển thị các kỳ thời gian bị thiếu trên trục ngày liên tục trong một số cấu trúc dữ liệu, nhưng không phải lúc nào cũng tạo đầy đủ mọi tổ hợp Region–Month. Với báo cáo cần kiểm soát chặt, date scaffold hoặc bảng tháng–khu vực đầy đủ sẽ dễ kiểm chứng hơn.

Nếu tháng Feb không có dữ liệu nhưng mark Feb đã được scaffold:

- Số mark trong cửa sổ tháng Apr có thể là 3 (Feb, Mar, Apr).
- Số giá trị Sales khác null có thể chỉ là 2 nếu Feb Sales là null.
- Điều kiện đủ ba mark sẽ cho kết quả, còn điều kiện đủ ba giá trị Sales sẽ trả null.

Điểm khác biệt này phải được quyết định theo định nghĩa KPI, không dựa vào cách Tableau tự hiển thị ô trống.

## 14. Kiểm tra hướng tính bằng một worksheet không có partition

Để xác nhận vai trò của Region, tạo một sheet kiểm tra thứ hai:

1. Đặt Month vào Columns.
2. Đặt SUM(Sales) vào Rows.
3. Không đặt Region vào Color, Rows hoặc Detail.
4. Tạo Moving Average 3 Marks và tính dọc theo Month.

Kết quả theo tổng tất cả Region:

| Month | Total Sales | Moving Average 3 Marks |
|---|---:|---:|
| Jan | 180 | 180,00 |
| Feb | 220 | 200,00 |
| Mar | 200 | 200,00 |
| Apr | 240 | 220,00 |
| May | 250 | 230,00 |
| Jun | 300 | 263,33 |

Kết quả này khác moving average riêng từng Region vì mỗi tháng đã gộp North và South trước khi tính. Nếu yêu cầu là so sánh xu hướng theo Region, phải giữ Region trên view và đặt Region làm partition.

## 15. Lỗi thường gặp khi dùng WINDOW_AVG

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Moving average chạy qua nhiều Region | Region chưa được đặt làm partition | Chọn Specific Dimensions và chỉ address theo Month |
| Kết quả ở đầu chuỗi thấp/cao bất thường | Cửa sổ đầu chuỗi có ít hơn ba mark | Hiển thị số mark và chọn chính sách partial/full window |
| Trung bình ba mark nhưng không phải ba tháng liên tiếp | Thiếu tháng trong view | Tạo date scaffold hoặc đầy đủ Region–Month |
| Số mark là 3 nhưng chỉ có 2 giá trị Sales | Một mark có Sales null | So sánh WINDOW_COUNT(1) với WINDOW_COUNT(SUM([Sales])) |
| Kết quả thay đổi sau khi thêm Product | Grain của mark đã thay đổi | Xác định lại mark cần tính và partition |
| Kết quả đảo thứ tự | Month đang sort giảm dần hoặc theo tên | Sắp xếp Month tăng dần theo ngày |
| Mỗi Region cho cùng một đường | Region không còn là dimension trên view hoặc bị aggregate gộp | Đưa Region vào Color/Rows và kiểm tra partition |
| Kết quả khác bảng Excel | Cửa sổ Excel và Tableau dùng số kỳ hoặc cách xử lý null khác nhau | Đối chiếu từng cửa sổ và số quan sát thực tế |
| Trung bình có giá trị dù thiếu một tháng | WINDOW_AVG bỏ qua giá trị null hoặc chỉ có các mark hiện hữu | Dùng điều kiện đủ ba giá trị và kiểm tra date scaffold |

## 16. Tiêu chí chấp nhận có thể kiểm thử

Dùng bảng SalesByMonth ở mục 2:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kết nối bảng SalesByMonth | Đọc đủ 12 dòng |
| **AC-02** | Xác định grain | Một dòng cho mỗi Region–Month |
| **AC-03** | Tổng North | 750 nghìn VND |
| **AC-04** | Tổng South | 640 nghìn VND |
| **AC-05** | Tổng toàn nguồn | 1.390 nghìn VND |
| **AC-06** | Dựng view Month × Region | Có 12 mark |
| **AC-07** | Tạo WINDOW_AVG(SUM(Sales), -2, 0) | Tính trung bình ba mark hiện tại và trước đó |
| **AC-08** | North Jan | Moving average = 100; số mark = 1 |
| **AC-09** | North Feb | Moving average = 110; số mark = 2 |
| **AC-10** | North Mar | Moving average = 103,33; số mark = 3 |
| **AC-11** | North Apr | Moving average = 120; số mark = 3 |
| **AC-12** | South Jan | Moving average = 80; số mark = 1 |
| **AC-13** | South Feb | Moving average = 90; số mark = 2 |
| **AC-14** | South Mar | Moving average = 96,67; số mark = 3 |
| **AC-15** | Compute Using theo Month, partition Region | Cửa sổ khởi động lại riêng cho mỗi Region |
| **AC-16** | Full 3-Mark Average | Jan và Feb là Null; từ Mar có giá trị |
| **AC-17** | WINDOW_COUNT(1, -2, 0) | Mỗi Region có chuỗi 1, 2, 3, 3, 3, 3 |
| **AC-18** | WINDOW_COUNT(SUM(Sales), -2, 0) với nguồn mẫu | Giống số mark vì không có Sales null |
| **AC-19** | Gộp Region và tính theo tổng tháng | Jan 180; Feb 220; Mar 200; Apr 240; May 250; Jun 300 |
| **AC-20** | Moving average toàn bộ Region | Jan 180; Feb 200; Mar 200; Apr 220; May 230; Jun 263,33 |

## 17. Checklist trước khi công bố moving average

- [ ] Đã xác định grain của bảng nguồn và grain của mark?
- [ ] Trường thời gian là Date và được chuẩn hóa về tháng?
- [ ] Các tháng được sắp xếp tăng dần?
- [ ] Đã xác nhận measure dùng SUM(Sales) hay aggregation khác theo định nghĩa?
- [ ] Đã xác định cửa sổ gồm bao nhiêu mark?
- [ ] Đã xác định mark hiện tại có được tính trong cửa sổ không?
- [ ] Đã đặt đúng addressing theo Month?
- [ ] Đã đặt đúng partition theo Region?
- [ ] Đã hiển thị số mark thực tế trong cửa sổ?
- [ ] Đã phân biệt số mark với số giá trị Sales khác null?
- [ ] Đã quyết định có cho phép trung bình một phần ở đầu chuỗi không?
- [ ] Nếu yêu cầu đủ ba tháng lịch, đã xử lý tháng thiếu bằng scaffold phù hợp?
- [ ] Đã kiểm tra kết quả ở từng Region và toàn bộ dữ liệu?
- [ ] Đã đối chiếu ít nhất các cửa sổ đầu, giữa và cuối với bảng nguồn?
- [ ] Đã ghi rõ quy tắc partial window/full window trong chú thích?

**Ghi nhớ:** WINDOW_AVG tính trên các mark của view. Với cửa sổ ba mark, đầu chuỗi thường có lần lượt một, hai rồi ba mark; Tableau vẫn có thể trả trung bình trên phần dữ liệu hiện có. Dùng WINDOW_COUNT để biết cửa sổ đang có bao nhiêu mark, chọn điều kiện đủ ba mark hoặc đủ ba giá trị hợp lệ theo định nghĩa chỉ số, và tạo lịch tháng đầy đủ nếu ba mark phải tương ứng ba tháng lịch liên tiếp.

**Tài liệu tham khảo chính thức:**

- [Table Calculation Functions — Tableau](https://help.tableau.com/current/pro/desktop/en-us/functions_functions_tablecalculation.htm)
- [Table Calculations — Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations.htm)
- [Compute Using — Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_computeusing.htm)
- [Show Missing Values and Show Empty Rows/Columns — Tableau](https://help.tableau.com/current/pro/desktop/en-us/missing_values.htm)
