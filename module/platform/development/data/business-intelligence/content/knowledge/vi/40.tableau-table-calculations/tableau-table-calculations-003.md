# Kiểm tra addressing và partitioning trên ma trận tháng theo khu vực

## Mục tiêu bài học

Table Calculation trong Tableau thực hiện phép tính trên các mark đã được tạo trong view. Kết quả phụ thuộc vào hai quyết định quan trọng: **addressing** xác định chiều hoặc tập mark mà phép tính di chuyển qua; **partitioning** xác định nhóm mark độc lập nơi phép tính bắt đầu lại.

Nếu ma trận có khu vực trên hàng và tháng trên cột, cùng một measure có thể trả lời hai câu hỏi khác nhau:

- Doanh số thay đổi thế nào qua các tháng trong từng khu vực?
- Khu vực nào đứng thứ mấy trong từng tháng?

Câu hỏi thứ nhất cần tính dọc theo các tháng và bắt đầu lại ở từng khu vực. Câu hỏi thứ hai cần tính qua các khu vực và bắt đầu lại ở từng tháng. Nếu chọn sai addressing hoặc partitioning, kết quả có thể chạy qua cả ma trận, so sánh nhầm các khu vực hoặc không reset ở đúng ranh giới.

Bài học này hướng dẫn **kiểm tra addressing và partitioning trên ma trận tháng theo khu vực**. Bạn sẽ xây dựng ma trận doanh số, tạo table calculation bằng LOOKUP, RUNNING_SUM và RANK, cấu hình Specific Dimensions, kiểm tra thứ tự thời gian, xử lý filter và đối soát kết quả.

Sau bài học, bạn có thể:

- Giải thích table calculation được tính trên các mark trong view.
- Phân biệt addressing và partitioning.
- Đọc cấu hình Compute Using và Specific Dimensions.
- Tính thay đổi doanh số tháng trước trong từng khu vực.
- Tính running total theo tháng và reset tại mỗi khu vực.
- Xếp hạng khu vực riêng trong từng tháng.
- Dùng LOOKUP, RUNNING_SUM và RANK đúng hướng.
- Kiểm tra thứ tự tháng, năm và các dimension trong view.
- Nhận biết ảnh hưởng của filter, mark bị thiếu, NULL và date densification.
- Kiểm tra kết quả bằng một ma trận nhỏ có thể tính độc lập.

Bài thuộc chương **Table Calculation trong Tableau** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng MonthlySales có một dòng cho mỗi cặp Region × Month. Sales là doanh số theo triệu VND. Dữ liệu gồm ba khu vực North, South, Central trong bốn tháng đầu năm 2026. Mỗi cặp khu vực-tháng đều có dữ liệu; ví dụ này không có dòng bị thiếu để phép tính có thể đối chiếu rõ ràng.

## 1. Table Calculation hoạt động trên view như thế nào?

### 1.1. Từ dữ liệu nguồn đến mark

Table Calculation được tính sau khi Tableau đã truy vấn và tổng hợp dữ liệu cho view. Tableau tạo các mark từ những dimension và measure đang được sử dụng, sau đó table calculation có thể tham chiếu các mark đó theo thứ tự được cấu hình.

Ví dụ:

- Region đặt trên Rows.
- Month đặt trên Columns.
- SUM(Sales) đặt trên Text.

Mỗi ô của ma trận là một mark cho một cặp Region × Month. Table calculation chạy trên các mark này chứ không trực tiếp lặp qua mọi dòng giao dịch gốc.

Điều đó có nghĩa là thay đổi dimension trong view có thể làm thay đổi tập mark và kết quả table calculation, ngay cả khi dữ liệu nguồn không đổi.

### 1.2. Addressing

Addressing xác định chiều mà table calculation di chuyển qua các mark để thực hiện phép tính.

Ví dụ:

- Address theo Month: đi qua các tháng trong cùng một hàng khu vực.
- Address theo Region: đi qua các khu vực trong cùng một cột tháng.
- Address theo cả Month và Region: có thể đi qua nhiều chiều; thứ tự duyệt trở nên quan trọng.

Addressing trả lời câu hỏi: **phép tính cần nhìn qua những dimension nào và theo thứ tự nào?**

### 1.3. Partitioning

Partitioning chia view thành các nhóm độc lập. Table calculation được tính riêng trong từng partition và thường bắt đầu lại khi chuyển sang partition tiếp theo.

Ví dụ:

- Nếu address theo Month và partition theo Region, mỗi khu vực là một partition.
- Nếu address theo Region và partition theo Month, mỗi tháng là một partition.

Partitioning trả lời câu hỏi: **khi nào phép tính phải bắt đầu lại từ đầu?**

### 1.4. Quy tắc ghi nhớ

| Khái niệm | Câu hỏi | Ví dụ trong ma trận |
|---|---|---|
| Addressing | Tính dọc theo chiều nào? | Đi qua các tháng |
| Partitioning | Reset ở nhóm nào? | Reset tại từng khu vực |

Trong hộp thoại Specific Dimensions của Tableau:

- Dimension được đánh dấu chọn là addressing dimension.
- Dimension không được đánh dấu chọn là partitioning dimension.

Đây là quy tắc cốt lõi để đọc cấu hình. Không suy luận addressing chỉ từ việc dimension nằm ở Rows hay Columns; hãy kiểm tra thiết lập Compute Using thực tế.

## 2. Bộ dữ liệu thực hành

Dùng bảng MonthlySales:

| Region | Month | Sales (triệu VND) |
|---|---|---:|
| North | 2026-01-01 | 100 |
| North | 2026-02-01 | 120 |
| North | 2026-03-01 | 90 |
| North | 2026-04-01 | 150 |
| South | 2026-01-01 | 80 |
| South | 2026-02-01 | 100 |
| South | 2026-03-01 | 110 |
| South | 2026-04-01 | 90 |
| Central | 2026-01-01 | 60 |
| Central | 2026-02-01 | 55 |
| Central | 2026-03-01 | 70 |
| Central | 2026-04-01 | 84 |

### 2.1. Tổng hợp theo tháng

| Month | North | South | Central | Total |
|---|---:|---:|---:|---:|
| Jan 2026 | 100 | 80 | 60 | 240 |
| Feb 2026 | 120 | 100 | 55 | 275 |
| Mar 2026 | 90 | 110 | 70 | 270 |
| Apr 2026 | 150 | 90 | 84 | 324 |
| **Tổng** | **460** | **380** | **269** | **1.109** |

Tổng doanh số toàn bộ là 1.109 triệu VND. Đây là số liệu đối soát cho các table calculation trong bài.

### 2.2. Tạo trường tháng đúng thứ tự thời gian

Nếu nguồn có Order Date, tạo calculated field:

~~~tableau
DATETRUNC('month', [Order Date])
~~~

Đặt tên là Order Month.

Dùng giá trị tháng có chứa cả năm, ví dụ Jan 2026, Feb 2026. Tránh dùng riêng date part Month nếu dữ liệu có nhiều năm, vì January của nhiều năm có thể bị gộp thành một nhóm.

Trong view, chọn Month date value hoặc dùng Order Month đã truncate. Sắp xếp tăng dần theo thời gian.

## 3. Tạo ma trận tháng theo khu vực

### 3.1. Xây dựng worksheet

Trong Tableau Desktop:

1. Kết nối bảng MonthlySales.
2. Kéo Region vào Rows.
3. Kéo Month vào Columns.
4. Kéo Sales vào Text trong Marks card.
5. Xác nhận phép tổng hợp là SUM(Sales).
6. Định dạng số theo triệu VND.
7. Sắp xếp Region theo tên hoặc thứ tự nghiệp vụ.
8. Sắp xếp Month tăng dần theo thời gian.

Kết quả phải có ba hàng khu vực và bốn cột tháng.

### 3.2. Kiểm tra grain của view

Mỗi ô phải đại diện cho một cặp Region × Month. Nếu nguồn có nhiều dòng giao dịch trong một cặp, SUM(Sales) tổng hợp các dòng thành một mark.

Nếu view có thêm Product, Channel hoặc Customer, số mark sẽ tăng và table calculation có thể thay đổi. Trước khi cấu hình, hãy ghi rõ grain mà mỗi ô cần đại diện.

### 3.3. Giữ dimension cần thiết trong view

Specific Dimensions chỉ có thể dùng những dimension đang tham gia view hoặc được Tableau sử dụng cho phép tính. Nếu một dimension bị bỏ khỏi view, nó có thể không còn là chiều addressing/partitioning như mong đợi.

Nếu cần phân tích theo Region và Month, hãy giữ hai dimension này trong view hoặc dùng cấu trúc phù hợp để Tableau tạo đúng các mark.

## 4. Cấu hình Specific Dimensions

### 4.1. Mở Edit Table Calculation

Sau khi tạo một table calculation:

1. Nhấp phải vào pill của measure hoặc table calculation trong view.
2. Chọn Edit Table Calculation.
3. Chọn Specific Dimensions nếu muốn chỉ rõ addressing và partitioning.
4. Đánh dấu các dimension dùng làm addressing.
5. Để trống các dimension dùng làm partitioning.
6. Kiểm tra thứ tự dimension nếu có nhiều chiều addressing.

Tên và vị trí menu có thể khác nhẹ theo phiên bản Tableau, nhưng nguyên tắc chọn dimension vẫn giống nhau.

### 4.2. Ví dụ ma trận có Region trên Rows, Month trên Columns

| Mục tiêu | Chọn addressing | Để partition |
|---|---|---|
| Thay đổi tháng trước trong từng khu vực | Month | Region |
| Running total theo tháng trong từng khu vực | Month | Region |
| Xếp hạng khu vực trong từng tháng | Region | Month |
| Tỷ trọng khu vực trong tổng từng tháng | Region | Month |

### 4.3. Vì sao không chỉ dựa vào Table Across hoặc Table Down?

Table Across, Table Down, Pane Across và Pane Down là các cách chọn nhanh theo bố cục view. Chúng tiện khi cấu trúc đơn giản, nhưng có thể khó đọc khi view có nhiều dimension, pane hoặc hierarchy.

Specific Dimensions giúp chỉ rõ dimension nào được address và dimension nào tạo partition. Khi cần kiểm soát chính xác, hãy dùng Specific Dimensions rồi kiểm tra kết quả ở từng ô.

## 5. Tính thay đổi doanh số so với tháng trước

### 5.1. Định nghĩa nghiệp vụ

Thay đổi doanh số so với tháng trước:

\[
MoM\ Change = Sales_{current\ month} - Sales_{previous\ month}
\]

Ví dụ North:

- Jan: chưa có tháng trước trong view.
- Feb: 120 - 100 = +20.
- Mar: 90 - 120 = -30.
- Apr: 150 - 90 = +60.

### 5.2. Tạo calculated field

Tạo calculated field tên MoM Sales Change:

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

LOOKUP lấy giá trị từ mark trước đó theo thứ tự addressing. Offset -1 có nghĩa là mark đứng trước một vị trí trong chiều đang được duyệt.

### 5.3. Cấu hình addressing và partitioning

Với ma trận Region trên Rows và Month trên Columns:

- Mở Edit Table Calculation.
- Chọn Specific Dimensions.
- Đánh dấu Month.
- Bỏ chọn Region.

Kết quả: Tableau di chuyển qua các tháng và bắt đầu lại ở từng khu vực.

### 5.4. Kết quả mong đợi

| Region | Jan 2026 | Feb 2026 | Mar 2026 | Apr 2026 |
|---|---:|---:|---:|---:|
| North | NULL | +20 | -30 | +60 |
| South | NULL | +20 | +10 | -20 |
| Central | NULL | -5 | +15 | +14 |

Ô đầu tiên của mỗi khu vực là NULL vì không có mark tháng trước trong partition.

### 5.5. Lỗi nếu chọn sai dimension

Nếu chọn Region làm addressing và Month làm partitioning, LOOKUP -1 sẽ tìm mark khu vực trước trong cùng tháng. Khi đó kết quả không còn là thay đổi tháng trước của một khu vực mà trở thành chênh lệch giữa các khu vực.

Đây là lỗi phổ biến: công thức đúng nhưng Compute Using sai.

## 6. Tính phần trăm thay đổi tháng trước

### 6.1. Định nghĩa

\[
MoM\% = \frac{Sales_{current} - Sales_{previous}}{Sales_{previous}}
\]

### 6.2. Calculated field có kiểm tra NULL và mẫu số 0

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales]), -1))
    OR LOOKUP(SUM([Sales]), -1) = 0
THEN
    NULL
ELSE
    SUM([Sales]) / LOOKUP(SUM([Sales]), -1) - 1
END
~~~

Đặt tên MoM Sales Change % và định dạng Percentage.

### 6.3. Kết quả minh họa

| Region | Feb 2026 | Mar 2026 | Apr 2026 |
|---|---:|---:|---:|
| North | 20,0% | -25,0% | 66,7% |
| South | 25,0% | 10,0% | -18,2% |
| Central | -8,3% | 27,3% | 20,0% |

Không hiển thị 0% cho tháng đầu nếu không có tháng trước. NULL thể hiện không có cơ sở so sánh trong partition.

## 7. Tính running total theo tháng trong từng khu vực

### 7.1. Định nghĩa

Running total cộng dồn doanh số từ tháng đầu tiên đến tháng hiện tại trong cùng một khu vực.

\[
RunningTotal_t = \sum_{i=1}^{t} Sales_i
\]

### 7.2. Calculated field

~~~tableau
RUNNING_SUM(SUM([Sales]))
~~~

Đặt tên Running Sales.

### 7.3. Cấu hình

- Addressing: Month.
- Partitioning: Region.
- Sắp xếp Month tăng dần.

Vì Region là partition, phép cộng bắt đầu lại từ tháng đầu của từng khu vực.

### 7.4. Kết quả mong đợi

| Region | Jan 2026 | Feb 2026 | Mar 2026 | Apr 2026 |
|---|---:|---:|---:|---:|
| North | 100 | 220 | 310 | 460 |
| South | 80 | 180 | 290 | 380 |
| Central | 60 | 115 | 185 | 269 |

Tổng cuối tháng 4 của ba khu vực phải bằng tổng doanh số của dữ liệu: 460 + 380 + 269 = 1.109 triệu VND.

### 7.5. Sai lầm thường gặp

Nếu Region được chọn làm addressing, running total có thể cộng qua các khu vực trong cùng tháng. Nếu Month và Region cùng được chọn, phép tính có thể đi qua nhiều mark theo thứ tự duyệt và không reset theo từng khu vực như yêu cầu.

Hãy xác nhận đúng một chiều addressing là Month cho bài toán này.

## 8. Xếp hạng khu vực trong từng tháng

### 8.1. Định nghĩa

Xếp hạng doanh số khu vực trong từng tháng:

- Hạng 1 là khu vực có doanh số cao nhất tháng.
- Hạng 2 là khu vực có doanh số đứng thứ hai.
- Hạng 3 là khu vực có doanh số thấp nhất.

### 8.2. Calculated field

~~~tableau
RANK(SUM([Sales]), 'desc')
~~~

Đặt tên Region Sales Rank by Month.

### 8.3. Cấu hình addressing và partitioning

Trong Specific Dimensions:

- Đánh dấu Region làm addressing.
- Bỏ chọn Month để Month là partitioning.

Tableau sẽ xếp hạng các khu vực trong từng tháng và bắt đầu lại ở tháng kế tiếp.

### 8.4. Kết quả mong đợi

| Region | Jan 2026 | Feb 2026 | Mar 2026 | Apr 2026 |
|---|---:|---:|---:|---:|
| North | 1 | 1 | 2 | 1 |
| South | 2 | 2 | 1 | 2 |
| Central | 3 | 3 | 3 | 3 |

Ví dụ tháng 3:

- South: 110 → hạng 1.
- North: 90 → hạng 2.
- Central: 70 → hạng 3.

### 8.5. Xử lý trường hợp đồng hạng

RANK có thể tạo hạng trùng khi hai khu vực có cùng doanh số. Các hàm xếp hạng khác nhau có cách xử lý tie khác nhau:

- RANK: các giá trị bằng nhau cùng hạng và có thể bỏ qua số hạng kế tiếp.
- RANK_DENSE: các giá trị bằng nhau cùng hạng nhưng không bỏ qua số hạng tiếp theo.
- RANK_UNIQUE: gán thứ hạng duy nhất theo thứ tự mark, kể cả khi giá trị bằng nhau.

Chọn hàm theo quy tắc báo cáo. Nếu dùng RANK_UNIQUE, cần có thứ tự phụ ổn định để kết quả không gây bất ngờ khi sort thay đổi.

### 8.6. Tính tỷ trọng khu vực trong tổng doanh số tháng

Một table calculation khác có cùng hướng addressing/partitioning là tỷ trọng doanh số khu vực trong tổng của tháng:

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

Đặt tên Region Share of Month và định dạng Percentage. Cấu hình:

- Addressing: Region.
- Partitioning: Month.

WINDOW_SUM mặc định cộng toàn bộ cửa sổ trong partition hiện tại. Vì Month là partition, mẫu số là tổng doanh số của tháng đang xét; vì Region là addressing, mỗi mark lấy doanh số khu vực chia cho tổng tháng.

| Region | Jan 2026 | Feb 2026 | Mar 2026 | Apr 2026 |
|---|---:|---:|---:|---:|
| North | 41,7% | 43,6% | 33,3% | 46,3% |
| South | 33,3% | 36,4% | 40,7% | 27,8% |
| Central | 25,0% | 20,0% | 25,9% | 25,9% |
| **Tổng** | **100,0%** | **100,0%** | **100,0%** | **100,0%** |

Nếu chọn Month làm addressing và Region làm partitioning, mẫu số sẽ là tổng các tháng của từng khu vực. Đó là tỷ trọng tháng trong tổng năm/khoảng chọn của từng khu vực, trả lời một câu hỏi khác.

## 9. Dùng WINDOW_SUM để kiểm tra tổng trong cửa sổ

### 9.1. Tổng ba tháng gần nhất

Có thể dùng WINDOW_SUM để cộng giá trị trong một cửa sổ mark tương đối:

~~~tableau
WINDOW_SUM(SUM([Sales]), -2, 0)
~~~

Biểu thức lấy tổng từ hai mark trước đến mark hiện tại theo chiều addressing.

Với North:

- Jan: 100.
- Feb: 100 + 120 = 220.
- Mar: 100 + 120 + 90 = 310.
- Apr: 120 + 90 + 150 = 360.

Cửa sổ ở đầu partition chỉ cộng những mark có sẵn trong phạm vi.

### 9.2. Cấu hình

- Addressing: Month.
- Partitioning: Region.
- Month tăng dần.

Nếu chọn sai chiều, cửa sổ sẽ cộng qua các khu vực thay vì các tháng trong cùng khu vực.

### 9.3. Phân biệt RUNNING_SUM và WINDOW_SUM

| Hàm | Ý nghĩa |
|---|---|
| RUNNING_SUM | Cộng dồn từ đầu partition đến mark hiện tại |
| WINDOW_SUM | Cộng trong khoảng mark được chỉ định |
| LOOKUP | Lấy giá trị ở mark tương đối trước/sau |
| RANK | Xếp hạng giá trị trong partition |

RUNNING_SUM phù hợp cho lũy kế từ đầu kỳ. WINDOW_SUM phù hợp cho cửa sổ trượt hoặc tổng một đoạn xác định.

## 10. Thứ tự dimension và hướng duyệt

### 10.1. Khi chỉ có một addressing dimension

Trong bài toán Month-over-Month, chỉ Month là addressing nên thứ tự duyệt đơn giản: Jan, Feb, Mar, Apr.

### 10.2. Khi có nhiều addressing dimension

Nếu view có Year, Quarter, Month hoặc Region, Product, việc chọn nhiều addressing dimensions khiến thứ tự duyệt mark trở nên quan trọng.

Cần xác định:

- Dimension nào là chiều chính.
- Dimension nào nằm bên trong chiều chính.
- Khi nào phép tính restart.
- Sort order của từng dimension.
- Cấu trúc pane và hierarchy.

Trong hộp thoại Specific Dimensions, kiểm tra thứ tự dimension và các tùy chọn restart/level nếu cấu trúc view cần đến. Không chọn tất cả dimension theo thói quen.

### 10.3. Ví dụ có Year và Month

Nếu dùng date part Month riêng lẻ, tháng January của nhiều năm có thể bị gộp. Dùng tháng-năm hoặc một date value đã truncate theo tháng để giữ chuỗi thời gian liên tục.

Nếu dùng Year và Month thành hai dimension riêng, xác định rõ table calculation cần đi xuyên qua ranh giới năm hay reset tại mỗi năm. Kết quả cần khớp định nghĩa KPI.

## 11. Ảnh hưởng của filter và mark bị thiếu

### 11.1. Dimension filter có thể thay đổi tập mark

Table calculation chạy trên dữ liệu đã được lọc và tổng hợp cho view. Nếu filter loại bỏ tháng trước, LOOKUP -1 có thể lấy tháng liền trước còn lại trong view chứ không nhất thiết là tháng lịch ngay trước đó.

Ví dụ chỉ giữ February và April. LOOKUP -1 tại April có thể nhìn thấy February là mark trước trong partition, dù March là tháng lịch liền trước.

### 11.2. Table calculation filter

Table calculation filter được áp dụng sau khi table calculation đã được tính trong quy trình xử lý Tableau. Vì vậy, ẩn một mark bằng table calculation filter có thể khác với việc loại dữ liệu bằng dimension filter trước khi phép tính chạy.

Khi cần giữ lịch sử để tính nhưng chỉ muốn hiển thị một phần, hãy hiểu rõ loại filter đang dùng và kiểm tra kết quả.

### 11.3. Mark không có dữ liệu

Nếu một khu vực không có doanh số trong một tháng, view có thể không có mark cho cặp Region × Month đó. LOOKUP -1 có thể chuyển đến mark trước đang tồn tại, không nhất thiết là tháng lịch liền trước.

Có thể cần date scaffold, calendar dimension hoặc Show Missing Values/date densification phù hợp để tạo đủ các tháng. Việc tạo mark rỗng và cách xử lý NULL phải được kiểm thử theo nguồn dữ liệu và cấu trúc view.

### 11.4. Không thay NULL bằng zero một cách tự động

Không có dòng dữ liệu có thể có nghĩa là không phát sinh giao dịch, dữ liệu chưa được nạp hoặc nguồn bị thiếu. Zero và NULL có ý nghĩa khác nhau.

Chỉ thay NULL bằng 0 khi nghiệp vụ xác nhận tháng không có giao dịch phải được hiểu là doanh số bằng 0. Nếu dữ liệu chưa nạp, thay bằng 0 có thể tạo ra mức giảm giả.

## 12. Kiểm tra addressing và partitioning có đúng không

### 12.1. Kiểm tra từng partition

Với MoM:

- North phải có Jan = NULL, Feb = +20, Mar = -30, Apr = +60.
- South phải có Jan = NULL, Feb = +20, Mar = +10, Apr = -20.
- Central phải có Jan = NULL, Feb = -5, Mar = +15, Apr = +14.

Nếu giá trị February của South so sánh với North January, addressing hoặc partitioning đang sai.

### 12.2. Kiểm tra reset

Với Running Sales:

- North bắt đầu từ 100.
- South bắt đầu từ 80.
- Central bắt đầu từ 60.

Nếu South bắt đầu bằng 180, phép tính có thể chưa reset giữa các khu vực hoặc đang address qua Region.

### 12.3. Kiểm tra rank

Với Region Sales Rank by Month:

- Mỗi cột tháng phải có hạng riêng từ 1 đến 3.
- Hạng 1 của March phải là South.
- Hạng 1 của các tháng còn lại là North.

Nếu toàn bộ ma trận chỉ có một nhóm hạng duy nhất, Month có thể đang bị chọn làm addressing thay vì partitioning.

### 12.4. Tạo view kiểm tra song song

Có thể đặt Sales, MoM Sales Change, Running Sales và Region Sales Rank by Month trong các bảng riêng hoặc trong Measure Names/Measure Values để kiểm tra cùng một cấu trúc. Giữ cấu hình table calculation riêng cho từng measure và ghi chú rõ.

## 13. Lỗi thường gặp và cách khắc phục

### 13.1. Công thức đúng nhưng kết quả sai

Nguyên nhân thường là Compute Using chọn sai. Mở Edit Table Calculation và kiểm tra Specific Dimensions.

### 13.2. Quên partition theo Region

MoM và Running Sales phải reset ở từng khu vực. Nếu không, phép tính có thể đi từ tháng cuối của khu vực này sang mark đầu của khu vực khác.

### 13.3. Quên partition theo Month khi xếp hạng

Rank khu vực phải bắt đầu lại cho mỗi tháng. Nếu không partition theo Month, thứ hạng có thể được tính trên toàn bộ ma trận.

### 13.4. Sắp xếp tháng theo alphabet

Nếu month label là chuỗi Jan, Feb, Mar, Apr, sort alphabet có thể tạo thứ tự không đúng. Dùng date value và sort tăng dần theo thời gian.

### 13.5. Dùng date part Month cho nhiều năm

Date part Month có thể gộp cùng tháng giữa nhiều năm. Dùng tháng-năm hoặc DATETRUNC('month', [Order Date]).

### 13.6. Dùng COUNT thay cho COUNTD ở grain đơn hàng

Nếu một đơn có nhiều dòng, COUNT đếm dòng có Order ID; COUNTD đếm đơn phân biệt. Table calculation không tự sửa được sai lệch grain.

### 13.7. Filter làm mất tháng trước

Dimension filter có thể loại tháng khỏi tập mark trước khi table calculation chạy. Nếu cần tính đủ chuỗi thời gian, giữ các tháng cần thiết trong view hoặc dùng một cấu trúc dữ liệu phù hợp.

### 13.8. Không xử lý mark thiếu và NULL

LOOKUP có thể gặp mark trước không tồn tại hoặc giá trị NULL. Xác định rõ có cần date densification và quy tắc zero/NULL.

### 13.9. Chọn mọi dimension làm addressing

Nếu tất cả dimension đều được chọn, phép tính có thể chạy qua toàn bộ bảng theo thứ tự duyệt. Chỉ chọn chiều cần tính; để các chiều reset ở partition.

## 14. Quy trình xây dựng và nghiệm thu

1. **Xác định câu hỏi:** thay đổi theo tháng, lũy kế hay xếp hạng theo tháng.
2. **Xác định grain:** mỗi mark là Region × Month hay có thêm chiều khác.
3. **Tạo view nền:** Region trên Rows, Month trên Columns, SUM(Sales) trên Text.
4. **Chuẩn hóa thời gian:** dùng Month-Year hoặc date value để giữ thứ tự.
5. **Viết calculated field:** LOOKUP, RUNNING_SUM, RANK hoặc WINDOW_SUM.
6. **Mở Edit Table Calculation:** chọn Specific Dimensions.
7. **Chọn addressing:** chỉ chiều mà phép tính cần đi qua.
8. **Chọn partitioning:** để các chiều cần reset ở trạng thái không chọn.
9. **Kiểm tra thứ tự:** sort và thứ tự dimension.
10. **Kiểm tra filter:** dimension filter, table calculation filter và mark bị thiếu.
11. **Đối soát:** so sánh từng ô với phép tính thủ công.
12. **Tài liệu hóa:** ghi công thức, addressing, partitioning, grain và quy tắc NULL.

## 15. Bài tập thực hành

Dùng dữ liệu MonthlySales ở mục 2. Ma trận có Region trên Rows, Month trên Columns và SUM(Sales) trên Text.

### Bài 1 — Xác định addressing và partitioning

Với từng yêu cầu, xác định dimension nào là addressing và dimension nào là partitioning:

1. Thay đổi doanh số tháng trước trong từng khu vực.
2. Running total theo tháng trong từng khu vực.
3. Xếp hạng khu vực riêng trong từng tháng.
4. Tính tỷ trọng doanh số khu vực trong tổng doanh số tháng.

### Bài 2 — Tính MoM Change

Viết calculated field bằng LOOKUP để tính thay đổi doanh số so với tháng trước. Tính bốn giá trị cho North và giải thích vì sao January là NULL.

### Bài 3 — Tính MoM %

Viết calculated field có xử lý giá trị tháng trước NULL hoặc bằng 0. Tính tỷ lệ thay đổi của South trong February, March và April.

### Bài 4 — Running total

Viết calculated field RUNNING_SUM. Tính running total của Central trong bốn tháng và giải thích vì sao giá trị reset khi chuyển sang South.

### Bài 5 — Rank theo tháng

Viết calculated field RANK để xếp hạng doanh số khu vực giảm dần. Xác định thứ hạng của North, South và Central trong March.

### Bài 6 — Sai addressing

Một workbook dùng Region làm addressing và Month làm partitioning cho công thức MoM. Giải thích vì sao kết quả sai và cấu hình cần sửa.

### Bài 7 — Filter và tháng thiếu

Một filter chỉ giữ February và April. LOOKUP -1 tại April có thể trả giá trị nào? Vì sao kết quả đó không nhất thiết là doanh số March? Đề xuất cách giữ đúng ngữ nghĩa tháng liền trước.

### Bài 8 — Kiểm thử

Lập checklist để nghiệm thu table calculation gồm:

- Grain của mark.
- Thứ tự tháng.
- Addressing.
- Partitioning.
- Reset.
- NULL/zero.
- Filter.
- Tổng đối soát.

## 16. Gợi ý tự đối chiếu

### Bài 1

| Yêu cầu | Addressing | Partitioning |
|---|---|---|
| MoM theo từng khu vực | Month | Region |
| Running total theo từng khu vực | Month | Region |
| Rank khu vực trong từng tháng | Region | Month |
| Tỷ trọng khu vực trong từng tháng | Region | Month |

Với tỷ trọng, có thể dùng WINDOW_SUM theo Region trong mỗi partition Month để tạo mẫu số là tổng doanh số tháng.

### Bài 2

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

North:

- January: NULL.
- February: 120 - 100 = +20.
- March: 90 - 120 = -30.
- April: 150 - 90 = +60.

Addressing Month, partitioning Region.

### Bài 3

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales]), -1))
    OR LOOKUP(SUM([Sales]), -1) = 0
THEN
    NULL
ELSE
    SUM([Sales]) / LOOKUP(SUM([Sales]), -1) - 1
END
~~~

South:

- February: (100 - 80) / 80 = 25,0%.
- March: (110 - 100) / 100 = 10,0%.
- April: (90 - 110) / 110 ≈ -18,2%.

### Bài 4

~~~tableau
RUNNING_SUM(SUM([Sales]))
~~~

Central:

- January: 60.
- February: 60 + 55 = 115.
- March: 115 + 70 = 185.
- April: 185 + 84 = 269.

Addressing Month, partitioning Region nên khi chuyển sang South, phép tính bắt đầu lại từ 80.

### Bài 5

~~~tableau
RANK(SUM([Sales]), 'desc')
~~~

March:

- South: 110 → hạng 1.
- North: 90 → hạng 2.
- Central: 70 → hạng 3.

Addressing Region, partitioning Month.

### Bài 6

Cấu hình đó khiến LOOKUP đi qua các khu vực trong cùng tháng thay vì đi qua các tháng trong cùng khu vực. Sửa thành addressing Month, partitioning Region.

### Bài 7

Nếu chỉ còn February và April trong tập mark, LOOKUP -1 tại April có thể lấy February vì đó là mark trước còn lại trong partition. Để tính tháng lịch liền trước, cần giữ March trong tập dữ liệu dùng cho phép tính, hoặc dùng calendar scaffold/logic dữ liệu đảm bảo có đủ tháng. Có thể ẩn mark sau khi tính bằng table calculation filter nếu phù hợp, nhưng phải kiểm tra thứ tự xử lý.

### Bài 8

Checklist:

- [ ] Mỗi ô đại diện đúng Region × Month.
- [ ] Month chứa cả năm và được sort tăng dần.
- [ ] Addressing đúng chiều.
- [ ] Partitioning đúng nhóm reset.
- [ ] Running total bắt đầu lại ở mỗi Region.
- [ ] Rank bắt đầu lại ở mỗi Month.
- [ ] NULL và zero được diễn giải riêng.
- [ ] Filter không vô tình loại tháng cần cho LOOKUP.
- [ ] Tổng theo Region và Month khớp dữ liệu nguồn.

## Ghi nhớ để áp dụng

Addressing là chiều table calculation di chuyển qua các mark; partitioning là nhóm độc lập nơi phép tính reset. Với ma trận Region × Month, tính MoM hoặc running total trong từng khu vực thì **address Month, partition Region**. Xếp hạng khu vực trong từng tháng thì **address Region, partition Month**.

Công thức có thể đúng nhưng kết quả vẫn sai nếu Compute Using sai, tháng bị sort sai hoặc filter loại mất mark cần thiết. Hãy kiểm tra Specific Dimensions, thứ tự thời gian, grain và reset bằng các giá trị có thể tính tay trước khi đưa table calculation vào dashboard.

Trước khi phát hành, hãy xác nhận: **mỗi mark đại diện cho grain nào? phép tính chạy qua chiều nào? reset ở đâu? tháng có giữ cả năm và đúng thứ tự không? filter có làm mất kỳ cần so sánh không? kết quả từng partition có khớp phép tính độc lập không?**
