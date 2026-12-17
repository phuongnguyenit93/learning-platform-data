# So sánh trường rời rạc và liên tục khi hiển thị ngày

Trong Tableau, cùng một trường ngày có thể được hiển thị thành các tiêu đề nhóm riêng hoặc thành một trục thời gian liên tục. Chọn sai kiểu có thể làm các tháng của nhiều năm bị gộp lại, trục thời gian mất thứ tự hoặc biểu đồ không thể hiện đúng khoảng cách giữa các kỳ.

Tableau dùng hai khái niệm cần phân biệt:

- **Discrete (rời rạc):** chia dữ liệu thành các giá trị hoặc nhóm riêng, thường hiển thị thành header màu xanh dương.
- **Continuous (liên tục):** đặt giá trị lên một miền liên tục, thường hiển thị thành trục màu xanh lá.

Với trường ngày, còn có lựa chọn **Date Part** và **Date Value**. Date Part lấy một thành phần như Year, Quarter hoặc Month; Date Value giữ một giá trị ngày đã được làm tròn đến cấp thời gian tương ứng. Vì vậy, Month dưới dạng Date Part có thể gom mọi tháng Một của nhiều năm vào cùng một nhóm, trong khi Month dưới dạng Date Value giữ tháng Một năm 2025 và tháng Một năm 2026 ở hai vị trí khác nhau trên timeline.

Bài này dùng dữ liệu bán hàng qua hai năm để so sánh hai cách hiển thị, hướng dẫn đổi kiểu pill, tạo hierarchy và chọn kiểu phù hợp cho phân tích mùa vụ, xu hướng và lọc ngày.

Trong module **BUSINESS_INTELLIGENCE**, việc trình bày ngày đúng giúp người xem đọc xu hướng theo thời gian và so sánh kỳ chính xác. Lựa chọn rời rạc hay liên tục cần xuất phát từ câu hỏi phân tích, grain dữ liệu và cách người dùng cần đọc kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trường rời rạc và liên tục trong Tableau.
2. Nhận biết pill màu xanh dương và xanh lá.
3. Phân biệt Date Part với Date Value.
4. Giải thích vì sao Month dạng Date Part có thể gộp tháng cùng tên qua nhiều năm.
5. Chọn cách hiển thị phù hợp cho mùa vụ và xu hướng theo thời gian.
6. Tạo biểu đồ theo tháng dạng discrete header và continuous axis.
7. Dùng DATEPART, DATENAME và DATETRUNC đúng mục đích.
8. Tổ chức hierarchy Year, Quarter, Month và Exact Date.
9. Sử dụng date filter và sort đúng thứ tự.
10. Kiểm tra kiểu dữ liệu ngày, DateTime, múi giờ và ngày thiếu.
11. Đối soát tổng dữ liệu sau khi thay đổi cách hiển thị.

## 1. Hai cách tổ chức giá trị trong Tableau

### 1.1. Discrete — trường rời rạc

Discrete chia dữ liệu thành các giá trị riêng biệt. Trong worksheet, pill discrete thường có màu xanh dương và tạo header cho từng giá trị.

Ví dụ:
- Year = 2025 và Year = 2026 tạo hai header.
- Region = Miền Bắc và Region = Miền Nam tạo hai nhóm.
- Month Date Part tạo các nhóm January, February, March...

Discrete phù hợp khi người xem cần:
- So sánh các nhóm riêng.
- Xem từng năm, quý hoặc tháng như các cột/nhãn.
- Dùng giá trị như tiêu đề hàng hoặc cột trong bảng.
- Nhóm dữ liệu theo phân loại thời gian.

### 1.2. Continuous — trường liên tục

Continuous đặt giá trị trên một miền liên tục. Pill continuous thường có màu xanh lá và tạo trục, thường là trục số hoặc trục thời gian.

Ví dụ:
- Ngày từ tháng 01/2025 đến tháng 03/2026 được đặt theo trình tự thời gian.
- Các khoảng cách giữa những mốc ngày phản ánh khoảng cách thời gian.
- Người xem có thể đọc xu hướng liên tục trên một trục.

Continuous phù hợp khi người xem cần:
- Theo dõi xu hướng theo thời gian.
- Thể hiện trình tự và khoảng cách giữa các mốc.
- Dùng trục thời gian có thể điều chỉnh mức hiển thị.
- Quan sát dữ liệu trong một khoảng ngày.

### 1.3. Màu pill biểu thị điều gì?

Trong Tableau, pill xanh dương thường là discrete, pill xanh lá thường là continuous.

Màu pill cho biết cách trường đang được dùng trong view. Nó không đơn giản có nghĩa:
- Xanh dương là dimension, xanh lá là measure.
- Xanh dương là text, xanh lá là number.
- Trường ngày chỉ có thể dùng một màu.

Date Value có thể được chuyển giữa continuous và discrete; Date Part thường tạo discrete header. Vì vậy, khi cần trục thời gian liên tục, hãy chọn Date Value. Một trường số cũng có thể được dùng rời rạc hoặc liên tục tùy mục đích.

### 1.4. Header và axis

| Đặc điểm | Discrete | Continuous |
|---|---|---|
| Màu pill thường gặp | Xanh dương | Xanh lá |
| Cách tổ chức | Nhóm giá trị riêng | Miền giá trị liên tục |
| Thành phần hiển thị | Header | Axis |
| Phù hợp | So sánh nhóm, bảng phân cấp | Xu hướng, trục thời gian |
| Ví dụ ngày | Năm, quý, tháng thành nhóm | Timeline ngày/tháng |

Không phải mọi biểu đồ đều cần trục liên tục. Với bảng tổng hợp doanh thu theo từng năm, discrete thường dễ đọc hơn. Với đường xu hướng doanh thu theo tháng qua nhiều năm, continuous thường thể hiện thứ tự thời gian tự nhiên hơn.

## 2. Phân biệt Date Part và Date Value

### 2.1. Date Part — thành phần của ngày

Date Part lấy riêng một thành phần từ ngày:

- Year.
- Quarter.
- Month.
- Week.
- Day.
- Weekday.
- Hour, Minute hoặc Second nếu nguồn có thời gian.

Ví dụ, Month dưới dạng Date Part lấy tháng trong năm, không giữ năm đi kèm trong chính thành phần tháng.

Với dữ liệu 2025-01-05 và 2026-01-10, cả hai đều có Month Date Part là January. Khi chỉ dùng Month Date Part, Tableau có thể gộp doanh thu của hai tháng Một thành cùng một nhóm.

Date Part hữu ích khi câu hỏi là mùa vụ:
- Tháng nào bán tốt nhất trong nhiều năm?
- Doanh thu trung bình của tháng Một so với tháng Hai?
- Ngày nào trong tuần có nhiều giao dịch?

### 2.2. Date Value — giá trị ngày theo cấp thời gian

Date Value giữ giá trị ngày được làm tròn đến cấp đã chọn. Ví dụ Month dưới dạng Date Value giữ tháng và năm trong mốc ngày tương ứng.

- Tháng 01/2025 là một mốc.
- Tháng 01/2026 là một mốc khác.

Date Value hữu ích khi cần timeline:
- Doanh thu thay đổi thế nào từ tháng này sang tháng khác?
- Tháng nào giảm so với tháng liền trước?
- Xu hướng trong nhiều năm có khoảng cách thời gian ra sao?

### 2.3. Hai lựa chọn là hai trục phân biệt

Với trường Order Date, người dùng có thể chọn:
- Month trong Date Part và hiển thị discrete.
- Month trong Date Value và hiển thị continuous.
- Month trong Date Value nhưng chuyển pill sang discrete.
- Chọn Date Part như Year hoặc Quarter khi cần header theo thành phần; chọn Date Value tương ứng nếu cần trục liên tục.

Date Part/Date Value xác định phần thông tin ngày được dùng. Discrete/Continuous xác định cách giá trị đó được tổ chức trong view. Hai lựa chọn có liên quan nhưng không đồng nghĩa.

### 2.4. Ví dụ cùng cấp Month nhưng kết quả khác

| Order Date | Sales |
|---|---:|
| 05/01/2025 | 100.000 |
| 20/01/2025 | 50.000 |
| 10/02/2025 | 80.000 |
| 10/01/2026 | 120.000 |
| 05/02/2026 | 90.000 |
| 01/03/2026 | 110.000 |

Nếu dùng Month Date Part:
- January = 270.000.
- February = 170.000.
- March = 110.000.

Nếu dùng Month Date Value:
- January 2025 = 150.000.
- February 2025 = 80.000.
- January 2026 = 120.000.
- February 2026 = 90.000.
- March 2026 = 110.000.

Hai kết quả đều đúng, nhưng trả lời hai câu hỏi khác nhau. Một bên so sánh tháng trong năm, bên kia theo dõi từng tháng trên timeline.

## 3. Chuẩn bị dữ liệu ngày trong Tableau

### 3.1. Kiểm tra kiểu dữ liệu

Trong Data pane, xác nhận trường Order Date có kiểu dữ liệu Date hoặc Date & Time.

Nếu ngày đang được đọc thành String:
1. Kiểm tra định dạng nguồn.
2. Xác định locale và quy ước ngày/tháng.
3. Chuyển kiểu dữ liệu sang Date hoặc Date & Time.
4. Kiểm tra các giá trị không hợp lệ.
5. Đối chiếu số dòng và phạm vi ngày sau khi chuyển.

Ví dụ 03/04/2026 có thể được hiểu là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy locale. Không chuyển kiểu dữ liệu trước khi xác nhận định dạng nguồn.

### 3.2. Date và Date & Time

Date chỉ giữ ngày. Date & Time giữ thêm giờ, phút, giây.

Nếu báo cáo theo ngày:
- Cần quyết định có bỏ phần thời gian hay không.
- Có thể tạo ngày nghiệp vụ ở nguồn hoặc calculated field.
- Đảm bảo giao dịch gần nửa đêm thuộc đúng ngày theo múi giờ nghiệp vụ.

Nếu báo cáo theo giờ:
- Giữ Date & Time.
- Kiểm tra múi giờ nguồn và múi giờ hiển thị.
- Không tự giả định mọi timestamp đều ở giờ địa phương.

### 3.3. Tạo calculated field khi cần

Nếu muốn chuẩn hóa dữ liệu về đầu tháng, tạo calculated field:

~~~tableau
DATETRUNC('month', [Order Date])
~~~

Kết quả là một giá trị ngày tại đầu tháng tương ứng. Có thể đặt trường này lên Columns hoặc Rows rồi chọn Discrete/Continuous theo mục tiêu.

Nếu cần lấy số tháng:

~~~tableau
DATEPART('month', [Order Date])
~~~

Kết quả là số từ 1 đến 12. Trường này phù hợp để sắp xếp hoặc phân tích mùa vụ nhưng không tự mang năm.

Nếu cần tên tháng:

~~~tableau
DATENAME('month', [Order Date])
~~~

Kết quả là tên tháng theo ngôn ngữ/locale. Nếu dùng tên tháng làm nhãn, cần sort theo số tháng để tránh thứ tự alphabet.

### 3.4. Không nhầm DATETRUNC và DATEPART

| Hàm | Kết quả | Dùng khi |
|---|---|---|
| DATETRUNC('month', [Order Date]) | Giá trị ngày tại đầu tháng | Gom theo từng tháng có năm |
| DATEPART('month', [Order Date]) | Số tháng 1–12 | Phân tích tháng trong năm, sort |
| DATENAME('month', [Order Date]) | Tên tháng | Nhãn hiển thị |

DATETRUNC trả về giá trị ngày đã cắt đến cấp chỉ định. DATEPART trả về một phần số của ngày. DATENAME trả về tên phần ngày. Chọn hàm theo ý nghĩa cần giữ, không chỉ theo cách muốn nhãn xuất hiện.

## 4. Tạo biểu đồ tháng dạng Discrete

### 4.1. Mục tiêu

Dùng biểu đồ cột để so sánh doanh thu theo tháng trong năm, gộp các năm lại với nhau.

Câu hỏi:
- Tháng nào thường có doanh thu cao nhất qua nhiều năm?
- Tháng nào có doanh thu cao nhất khi tổng hợp nhiều năm?
- Mùa vụ theo tháng có lặp lại không?

### 4.2. Các bước tạo view

1. Mở một worksheet mới.
2. Kéo Order Date vào Columns.
3. Mở menu của pill Order Date.
4. Trong phần Date Part, chọn Month.
5. Xác nhận pill đang là discrete (xanh dương).
6. Kéo Sales vào Rows.
7. Chọn Bar mark hoặc biểu đồ cột phù hợp.
8. Định dạng nhãn tháng và số doanh thu.

Kết quả sẽ có các nhóm tháng January đến December. Tất cả tháng Một từ các năm trong dữ liệu có thể được tổng hợp vào một nhóm January.

### 4.3. Kiểm tra ngữ nghĩa

Trước khi dùng view này, xác nhận người xem muốn phân tích mùa vụ. Nếu cần so sánh January 2025 với January 2026, Month Date Part đơn lẻ không đủ vì nó gom hai năm.

Có thể thêm Year vào Color hoặc Detail để tách chuỗi theo năm, hoặc dùng Year và Month làm hai cấp discrete.

### 4.4. Sắp xếp tháng

Month name có thể bị sắp xếp alphabet. Chọn sort theo tháng theo thứ tự lịch, hoặc dùng Month Number làm sort field.

Không dùng chuỗi tên tháng để sắp xếp nếu Tableau không nhận ra thứ tự thời gian. Kiểm tra January, February, March... thay vì April, August, December...

## 5. Tạo biểu đồ tháng dạng Continuous

### 5.1. Mục tiêu

Dùng biểu đồ đường để theo dõi doanh thu từng tháng theo trình tự thời gian qua nhiều năm.

Câu hỏi:
- Doanh thu tăng hay giảm qua các tháng?
- Thời điểm nào có bước nhảy?
- Khoảng thời gian giữa các điểm dữ liệu được thể hiện ra sao?

### 5.2. Các bước tạo view

1. Mở worksheet mới.
2. Kéo Order Date vào Columns.
3. Mở menu pill ngày.
4. Trong phần Date Value, chọn Month.
5. Xác nhận pill đang continuous (xanh lá).
6. Kéo Sales vào Rows.
7. Chọn Line mark.
8. Kiểm tra trục thời gian hiển thị đúng năm và tháng.

Nếu dùng Month Date Value, January 2025 và January 2026 là hai mốc khác nhau trên timeline. Không bị gộp chỉ vì cùng tên tháng.

### 5.3. Đọc trục liên tục

Trục thời gian thể hiện thứ tự và khoảng cách giữa các thời điểm. Tùy kích thước view, Tableau có thể tự chọn nhãn tick phù hợp như năm, quý hoặc tháng.

Việc nhãn trục chỉ hiện một số mốc không có nghĩa các mốc dữ liệu khác đã bị xóa. Hãy xem mark và tooltip để xác nhận dữ liệu đang được vẽ.

### 5.4. Khi nào nên dùng discrete thay cho continuous?

Dùng discrete khi:
- Muốn mỗi tháng là một header riêng.
- Cần bảng cột theo Year và Month.
- Cần so sánh các nhóm mà không nhấn mạnh khoảng cách thời gian.
- Muốn xây cấu trúc phân cấp trong crosstab.

Dùng continuous khi:
- Muốn đọc xu hướng theo timeline.
- Cần thể hiện khoảng cách giữa các mốc.
- Muốn trục thời gian có thể điều chỉnh mức tick.
- Dữ liệu có nhiều năm và tháng.

## 6. Kết hợp Year và Month

### 6.1. Year discrete + Month discrete

Đặt:
- YEAR(Order Date) dạng Date Part, discrete.
- MONTH(Order Date) dạng Date Part, discrete.

Kéo Year vào Columns trước, Month sau. Tableau tạo các tháng lồng dưới từng năm.

Cấu trúc này hữu ích cho:
- Bảng doanh thu từng tháng theo từng năm.
- So sánh tháng cùng tên giữa các năm.
- Crosstab có header năm và tháng.

### 6.2. Year discrete + Month continuous

Có thể dùng Year discrete để tạo nhóm năm và Month continuous để thể hiện trục tháng trong mỗi nhóm nếu thiết kế view phù hợp. Tuy nhiên, cần kiểm tra cách Tableau tạo pane và trục trong worksheet cụ thể.

Không trộn nhiều kiểu chỉ để tạo hình thức. Xác định trước người xem cần nhóm năm, timeline toàn cục hay bảng phân cấp.

### 6.3. Dùng Exact Date

Exact Date giữ ngày chính xác ở cấp ngày (hoặc thời điểm nếu trường có Date & Time).

Dùng Exact Date khi:
- Cần xem từng ngày giao dịch.
- Cần kiểm tra một ngày cụ thể.
- Cần trục ngày có độ chi tiết cao.

Nếu dùng Exact Date trên dữ liệu nhiều năm, số điểm có thể rất lớn. Cân nhắc lọc khoảng thời gian hoặc drill từ Year/Month xuống Exact Date.

### 6.4. Tạo hierarchy

Có thể tổ chức các cấp:
- Year.
- Quarter.
- Month.
- Day hoặc Exact Date.

Hierarchy cho phép người dùng chuyển từ tổng quan xuống chi tiết. Kiểm tra thứ tự cấp và cách pill được đặt trên Rows/Columns để tránh hiển thị lặp hoặc quá nhiều header.

## 7. Date Filter và ảnh hưởng của kiểu ngày

### 7.1. Filter theo discrete date part

Khi dùng Year hoặc Month Date Part, filter có thể hiển thị danh sách các giá trị rời rạc như 2025, 2026 hoặc January, February.

Phù hợp khi người dùng chọn:
- Một năm.
- Một hoặc nhiều tháng cụ thể.
- Các quý cần so sánh.

Nếu chỉ filter Month Date Part = January, phạm vi có thể bao gồm tháng Một của mọi năm. Thêm Year nếu cần giới hạn một năm.

### 7.2. Filter theo continuous date value

Khi dùng ngày liên tục, filter có thể cung cấp khoảng ngày hoặc range slider tùy loại filter và cấu hình.

Phù hợp khi người dùng cần:
- Chọn từ ngày đến ngày.
- Chọn một cửa sổ thời gian.
- Xem xu hướng trong một khoảng liên tục.

Kiểm tra giá trị đầu và cuối của range, đặc biệt khi trường là Date & Time.

### 7.3. Relative date filter

Relative date filter hỗ trợ các lựa chọn như:
- This month.
- Last month.
- Last 30 days.
- This year.

Các lựa chọn cụ thể phụ thuộc loại trường ngày và giao diện Tableau. Hãy xác định ngày tham chiếu và múi giờ khi báo cáo được dùng ở nhiều khu vực.

### 7.4. Filter và cấp hiển thị là hai quyết định riêng

Một worksheet có thể dùng Month Date Part làm header nhưng filter theo Exact Date range. Ngược lại, có thể dùng continuous Month Date Value trên trục và thêm discrete Year filter.

Không suy ra kiểu filter chỉ từ màu pill trên Columns. Kiểm tra riêng filter shelf và cách filter được cấu hình.

## 8. Ngày thiếu và khoảng trống trên timeline

### 8.1. Khi không có giao dịch ở một tháng

Giả sử dữ liệu có January 2025, February 2025 và January 2026 nhưng không có giao dịch từ March đến December 2025.

Trên view continuous, khoảng thời gian không có mark có thể được thể hiện như khoảng trống. Điều này giúp người xem nhận ra dữ liệu không xuất hiện trong giai đoạn đó, nhưng cần xác định đó là:
- Thực sự không có giao dịch.
- Dữ liệu chưa được nạp.
- Ngày bị lọc.
- Nguồn thiếu bản ghi.

### 8.2. Show Missing Values

Với một số trường ngày liên tục và view phù hợp, Tableau hỗ trợ Show Missing Values để hiển thị các mốc ngày thiếu trong domain.

Tính năng này giúp tạo khoảng thời gian liên tục cho phân tích, nhưng không tạo ra giao dịch thật trong nguồn. Các mark được sinh do domain completion không có nghĩa fact table đã có dòng dữ liệu.

### 8.3. Phân biệt NULL và 0

- NULL có thể biểu thị không có dữ liệu hoặc giá trị chưa xác định.
- 0 biểu thị giá trị bằng không theo định nghĩa measure.
- Không có mark có thể do thiếu ngày trong domain hoặc filter.

Không thay mọi NULL thành 0 nếu chưa xác định ý nghĩa nghiệp vụ. Nếu cần hiển thị 0 cho tháng không có giao dịch, phải thiết kế date scaffold/domain và phép tính phù hợp.

### 8.4. Đối soát tổng khi hiển thị ngày thiếu

Sau khi bật Show Missing Values hoặc thay đổi kiểu ngày:
- So sánh tổng Sales trước và sau.
- Kiểm tra số mark.
- Xác nhận tháng được bổ sung không làm nhân bản giao dịch.
- Kiểm tra table calculation hoặc window calculation nếu có.

Hiển thị thêm mốc ngày không được làm thay đổi tổng dữ liệu thực.

## 9. Lựa chọn theo câu hỏi phân tích

### 9.1. Phân tích mùa vụ

Câu hỏi: “Tháng nào trong năm có doanh thu cao nhất qua nhiều năm?”

Dùng Month Date Part discrete để gom January của tất cả các năm vào một nhóm, February vào một nhóm khác...

Nếu muốn xem mỗi năm riêng:
- Thêm Year discrete vào Color.
- Hoặc đặt Year và Month thành hai cấp header.
- Hoặc dùng một view khác theo timeline.

### 9.2. Phân tích xu hướng

Câu hỏi: “Doanh thu biến động thế nào từ tháng 01/2025 đến tháng 03/2026?”

Dùng Month Date Value continuous trên Columns và Sales trên Rows. Trục giữ thứ tự thời gian qua các năm.

### 9.3. So sánh các năm

Câu hỏi: “Tháng Một năm 2025 khác tháng Một năm 2026 thế nào?”

Có thể dùng:
- Year discrete và Month discrete.
- Month Date Part discrete với Year trên Color.
- Month Date Value continuous và filter hoặc label theo năm.

Chọn cách mà người xem dễ so sánh cùng tháng giữa các năm.

### 9.4. Kiểm tra giao dịch

Câu hỏi: “Đơn hàng phát sinh ngày nào và vào thời điểm nào?”

Dùng Exact Date hoặc Date & Time theo nhu cầu. Có thể drill từ Year xuống Month rồi xuống ngày hoặc timestamp.

Không dùng Month Date Part nếu cần phân biệt giao dịch của từng năm hoặc ngày.

## 10. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng Month Date Part để tạo timeline nhiều năm | Tháng cùng tên bị gộp | Dùng Month Date Value continuous hoặc thêm Year |
| Nghĩ xanh dương là dimension, xanh lá là measure | Hiểu sai màu pill | Màu biểu thị discrete/continuous |
| Nhầm Date Part với Date Value | Mất thông tin năm hoặc mốc ngày | Xem nhóm lựa chọn trong menu date pill |
| Dùng tên tháng sort alphabet | Thứ tự tháng sai | Sort theo Month Number |
| Dùng chuỗi ngày thay cho Date | Filter và hierarchy hoạt động sai | Chuyển kiểu dữ liệu và kiểm locale |
| Dùng Date khi cần giờ | Mất thông tin thời điểm | Dùng Date & Time |
| Dùng Exact Date cho dữ liệu quá chi tiết | Quá nhiều mark | Lọc khoảng thời gian hoặc drill theo cấp |
| Bật Show Missing Values rồi coi đó là giao dịch | Diễn giải sai dữ liệu | Phân biệt mark được sinh và dòng fact |
| Đổi NULL thành 0 tùy tiện | Làm sai ý nghĩa KPI | Xác định rõ không có dữ liệu và giá trị 0 |
| Chỉ dùng Month mà quên Year khi so sánh năm | Gộp tháng qua các năm | Thêm Year hoặc dùng Date Value |
| Trục liên tục hiển thị ít nhãn và tưởng mất dữ liệu | Kết luận sai về mark | Kiểm tooltip và dữ liệu trả về |
| Dùng DATENAME để sort mà không có sort key | Thứ tự alphabet | Dùng DATEPART làm khóa sắp xếp |
| Không xử lý múi giờ | Giao dịch rơi sang ngày khác | Chuẩn hóa timestamp theo ngày nghiệp vụ |
| Dùng DATETRUNC rồi quên kiểm kiểu dữ liệu | Pill không như mong đợi | Xác nhận calculated field trả Date |

## 11. Tình huống thực hành: báo cáo doanh thu theo tháng

Một nhóm bán hàng cần hai góc nhìn:
1. So sánh mùa vụ theo tháng qua nhiều năm.
2. Theo dõi xu hướng doanh thu theo từng tháng liên tục.

Dữ liệu:

| Order Date | Sales |
|---|---:|
| 05/01/2025 | 100.000 |
| 20/01/2025 | 50.000 |
| 10/02/2025 | 80.000 |
| 10/01/2026 | 120.000 |
| 05/02/2026 | 90.000 |
| 01/03/2026 | 110.000 |

Tổng dữ liệu là 550.000 VND.

**View A — Mùa vụ theo tháng**

- Columns: Month Date Part, discrete.
- Rows: SUM(Sales).
- Kết quả:
  - January = 270.000.
  - February = 170.000.
  - March = 110.000.

**View B — Timeline theo tháng**

- Columns: Month Date Value, continuous.
- Rows: SUM(Sales).
- Kết quả theo mốc:
  - January 2025 = 150.000.
  - February 2025 = 80.000.
  - January 2026 = 120.000.
  - February 2026 = 90.000.
  - March 2026 = 110.000.

Hai view có tổng bằng 550.000 VND. View A gom theo tên tháng trong năm; View B giữ từng tháng cụ thể theo trình tự thời gian.

## 12. Bài tập thực hành

Dùng dữ liệu ở mục 11. Tạo hai worksheet trong Tableau: một worksheet phân tích mùa vụ, một worksheet theo dõi timeline.

**Câu 1.** Giải thích sự khác nhau giữa discrete và continuous. Nêu màu pill thường dùng cho mỗi kiểu.

**Câu 2.** Giải thích Date Part và Date Value. Vì sao đây là hai khái niệm riêng?

**Câu 3.** Nếu chỉ đặt Month Date Part lên Columns, doanh thu January được tính như thế nào?

**Câu 4.** Muốn so sánh January 2025 với January 2026, hãy chọn cách tổ chức trường ngày nào?

**Câu 5.** Tạo biểu đồ cột discrete theo Month Date Part và tính tổng cho January, February, March.

**Câu 6.** Tạo biểu đồ đường continuous theo Month Date Value. Liệt kê các mốc và doanh thu mong đợi.

**Câu 7.** Viết calculated field dùng DATETRUNC để chuẩn hóa Order Date theo tháng.

**Câu 8.** Phân biệt kết quả của DATEPART('month', [Order Date]) và DATENAME('month', [Order Date]).

**Câu 9.** Nếu tên tháng bị sắp xếp alphabet, hãy sửa như thế nào?

**Câu 10.** Nêu trường hợp cần Exact Date thay vì Month.

**Câu 11.** Khi nào dùng Show Missing Values? Vì sao mark được sinh không phải giao dịch thật?

**Câu 12.** Phân biệt NULL và 0 khi hiển thị doanh thu theo ngày/tháng.

**Câu 13.** Nêu các kiểm tra cần làm khi Order Date là DateTime và nguồn lưu UTC.

### Gợi ý tự đối chiếu

1. Discrete tạo nhóm/header riêng, thường xanh dương; Continuous tạo miền liên tục và axis, thường xanh lá.
2. Date Part lấy thành phần như Month hoặc Year; Date Value giữ mốc ngày được làm tròn đến cấp đó. Sau đó có thể chọn cách hiển thị discrete hoặc continuous.
3. January = 100.000 + 50.000 + 120.000 = 270.000 VND, gộp hai năm.
4. Dùng Year discrete + Month discrete, hoặc Month Date Value continuous để giữ từng tháng theo năm.
5. January 270.000; February 170.000; March 110.000 VND.
6. January 2025 = 150.000; February 2025 = 80.000; January 2026 = 120.000; February 2026 = 90.000; March 2026 = 110.000 VND.
7. DATETRUNC('month', [Order Date]).
8. DATEPART trả số tháng 1–12; DATENAME trả tên tháng theo locale.
9. Sort tên tháng theo DATEPART('month', [Order Date]) hoặc Month Number.
10. Khi cần xem từng ngày hoặc timestamp giao dịch chính xác.
11. Dùng khi cần thể hiện khoảng ngày liên tục; mark sinh do domain completion không chứng minh có dòng fact.
12. NULL là không có/không xác định dữ liệu; 0 là giá trị bằng không theo định nghĩa KPI.
13. Xác nhận timestamp UTC, quy tắc chuyển múi giờ, ngày nghiệp vụ và thời điểm giao dịch quanh nửa đêm.

### Checklist nghiệm thu trường ngày trong Tableau

- [ ] Đã xác nhận trường ngày có kiểu Date hoặc Date & Time đúng.
- [ ] Đã xác nhận locale khi parse ngày từ chuỗi.
- [ ] Đã phân biệt discrete và continuous.
- [ ] Đã phân biệt Date Part và Date Value.
- [ ] Đã kiểm tra màu pill xanh dương/xanh lá.
- [ ] Đã xác nhận Month Date Part có thể gộp tháng cùng tên qua nhiều năm.
- [ ] Đã xác nhận Month Date Value giữ từng tháng cụ thể trên timeline.
- [ ] Đã sắp xếp tên tháng theo Month Number.
- [ ] Đã kiểm tra hierarchy Year, Quarter, Month và Exact Date.
- [ ] Đã chọn date filter phù hợp với câu hỏi phân tích.
- [ ] Đã kiểm tra DateTime và múi giờ nguồn.
- [ ] Đã phân biệt NULL, 0 và ngày không có mark.
- [ ] Đã kiểm tra Show Missing Values nếu sử dụng.
- [ ] Đã đối soát tổng trước và sau khi đổi kiểu ngày.
- [ ] Đã xác nhận biểu đồ trả lời đúng câu hỏi mùa vụ hoặc xu hướng.

**Ghi nhớ:** Discrete tạo các nhóm và header; continuous tạo trục liên tục. Với trường ngày, Date Part như Month lấy thành phần tháng và có thể gộp January của nhiều năm; Date Value như Month giữ từng tháng cụ thể trên timeline. Chọn theo câu hỏi: phân tích mùa vụ hay xu hướng theo thời gian. Luôn kiểm tra kiểu dữ liệu, sort, filter, múi giờ và tổng số liệu sau khi thay đổi.
