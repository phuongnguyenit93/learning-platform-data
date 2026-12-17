# Tính lũy kế theo tháng và bắt đầu lại khi đổi năm

## 1. Bài toán lũy kế theo tháng

Trong báo cáo bán hàng, người quản lý thường muốn biết doanh thu cộng dồn từ đầu năm đến từng tháng. Tháng 1 hiển thị doanh thu tháng 1; tháng 2 hiển thị tháng 1 cộng tháng 2; tháng 3 hiển thị tổng ba tháng đầu năm. Khi chuyển sang năm mới, phép cộng dồn phải bắt đầu lại từ tháng 1.

Đây là **running total** (tổng lũy kế), một dạng table calculation trong Tableau. Kết quả được tính trên các mark đang có trong visualization, theo thứ tự và phạm vi mà người thiết kế cấu hình.

Ví dụ:

| Năm | Tháng | Doanh thu tháng | Doanh thu lũy kế |
|---|---|---:|---:|
| 2025 | Jan | 100 | 100 |
| 2025 | Feb | 120 | 220 |
| 2025 | Mar | 80 | 300 |
| 2025 | Apr | 150 | 450 |
| 2026 | Jan | 90 | 90 |
| 2026 | Feb | 110 | 200 |
| 2026 | Mar | 130 | 330 |
| 2026 | Apr | 70 | 400 |

Nếu phép tính không được chia theo năm, tháng 1/2026 sẽ tiếp tục cộng vào tổng của năm 2025 và cho ra 540 thay vì bắt đầu lại ở 90. Vì vậy, công thức `RUNNING_SUM` mới chỉ là một nửa lời giải. Nửa còn lại là cấu hình **addressing** và **partitioning** đúng với cấu trúc view.

Bài này hướng dẫn tạo running total theo tháng, bắt đầu lại khi đổi năm, xử lý nhiều vùng trên cùng view, kiểm tra thứ tự tháng, hiểu tác động của filter và xử lý các tháng không có dữ liệu. Ví dụ dùng dữ liệu hai năm để người học có thể tự đối soát từng bước.

Đây là bài thuộc chương **Table Calculation trong Tableau** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Giải thích running total và cách `RUNNING_SUM` hoạt động.
2. Phân biệt addressing và partitioning trong table calculation.
3. Cấu hình Compute Using để chạy theo tháng và phân vùng theo năm.
4. Làm cho phép lũy kế bắt đầu lại khi năm thay đổi.
5. Duy trì phép lũy kế độc lập cho từng vùng hoặc nhóm sản phẩm.
6. Sử dụng Specific Dimensions và hiểu khi nào cần Restarting every.
7. Kiểm tra thứ tự thời gian, tháng thiếu và tác động của filter.
8. Đối chiếu tổng tháng, tổng lũy kế và kết quả cuối năm.

## 2. Hiểu cách table calculation nhìn visualization

Table calculation không chạy trực tiếp trên toàn bộ bảng dữ liệu nguồn như một phép tổng hợp thông thường. Tableau tạo một bảng ảo từ các dimension đang có trong view, sau đó tính trên các mark của bảng ảo đó.

Hai khái niệm quyết định kết quả:

- **Addressing (chiều tính):** dimension mà phép tính di chuyển qua. Với running total theo tháng, Month là addressing field.
- **Partitioning (phân vùng):** dimension chia dữ liệu thành các nhóm độc lập. Phép tính bắt đầu lại trong mỗi partition. Với bài này, Year là partition; nếu có Region, mỗi Region cũng là một partition riêng.

Ví dụ view có Year, Month và Region:

| Dimension | Vai trò | Ý nghĩa |
|---|---|---|
| Month | Addressing | Đi từ Jan đến Feb, Mar, Apr |
| Year | Partitioning | Mỗi năm bắt đầu một chuỗi lũy kế mới |
| Region | Partitioning | Mỗi vùng có chuỗi lũy kế riêng |

Table calculation sẽ tính theo từng nhóm Year × Region, đi lần lượt qua các tháng trong nhóm.

### 2.1. Minh họa cấu trúc partition

```text
Partition: Year 2025 × Region East
Jan 100 -> Feb 220 -> Mar 300 -> Apr 450

Partition: Year 2025 × Region West
Jan  60 -> Feb 130 -> Mar 220 -> Apr 270

Partition: Year 2026 × Region East
Jan  90 -> Feb 200 -> Mar 330 -> Apr 400

Partition: Year 2026 × Region West
Jan  80 -> Feb 120 -> Mar 220 -> Apr 280
```

Mỗi dòng minh họa là một chuỗi độc lập. Không cộng East vào West và không nối năm 2025 sang 2026.

## 3. Dữ liệu mẫu

Giả sử nguồn có grain một dòng cho mỗi tháng và vùng:

| Year | Month | Region | Sales |
|---|---|---|---:|
| 2025 | Jan | East | 100 |
| 2025 | Feb | East | 120 |
| 2025 | Mar | East | 80 |
| 2025 | Apr | East | 150 |
| 2025 | Jan | West | 60 |
| 2025 | Feb | West | 70 |
| 2025 | Mar | West | 90 |
| 2025 | Apr | West | 50 |
| 2026 | Jan | East | 90 |
| 2026 | Feb | East | 110 |
| 2026 | Mar | East | 130 |
| 2026 | Apr | East | 70 |
| 2026 | Jan | West | 80 |
| 2026 | Feb | West | 40 |
| 2026 | Mar | West | 100 |
| 2026 | Apr | West | 60 |

Đơn vị Sales là nghìn VND giả định. Dữ liệu đã được tổng hợp ở cấp tháng-vùng; trong nguồn thực tế, Tableau có thể tổng hợp nhiều giao dịch thành `SUM(Sales)` tại mỗi mark.

### 3.1. Tổng theo tháng để đối chiếu

| Year | Month | East | West | Tổng tháng |
|---|---|---:|---:|---:|
| 2025 | Jan | 100 | 60 | 160 |
| 2025 | Feb | 120 | 70 | 190 |
| 2025 | Mar | 80 | 90 | 170 |
| 2025 | Apr | 150 | 50 | 200 |
| 2026 | Jan | 90 | 80 | 170 |
| 2026 | Feb | 110 | 40 | 150 |
| 2026 | Mar | 130 | 100 | 230 |
| 2026 | Apr | 70 | 60 | 130 |

Tổng năm:

| Year | East | West | Toàn vùng |
|---|---:|---:|---:|
| 2025 | 450 | 270 | 720 |
| 2026 | 400 | 280 | 680 |
| **Tổng hai năm** | **850** | **550** | **1.400** |

## 4. Tạo measure doanh thu tháng

Trong Tableau, kéo `Sales` vào view. Tableau mặc định tổng hợp measure thành:

```tableau
SUM([Sales])
```

Để dễ đọc, có thể tạo calculated field tên `Monthly Sales`:

```tableau
SUM([Sales])
```

Đây là aggregate expression. Nếu view có Year, Month và Region, Tableau hiển thị tổng Sales cho từng tổ hợp mark tương ứng.

Không tạo running total từ trường ngày hoặc giá trị Sales chưa tổng hợp. `RUNNING_SUM` cần một biểu thức aggregate làm đầu vào, thường là `SUM([Sales])`.

## 5. Tạo running total cơ bản

Tạo calculated field tên `Sales Running Total`:

```tableau
RUNNING_SUM(SUM([Sales]))
```

Hàm `RUNNING_SUM(expression)` trả tổng cộng dồn của expression từ mark đầu tiên trong partition đến mark hiện tại. Nó không tự biết đâu là năm tài chính hoặc năm dương lịch; cách chia partition và thứ tự addressing do cấu hình table calculation quyết định.

Nếu đặt `Sales Running Total` vào Text hoặc Rows, Tableau sẽ áp dụng table calculation lên các giá trị SUM(Sales) trong view.

### 5.1. Dùng Quick Table Calculation

Có thể tạo nhanh mà không cần gõ công thức:

1. Tạo view với `SUM(Sales)`.
2. Nhấp phải vào measure trong view hoặc Marks card.
3. Chọn **Quick Table Calculation**.
4. Chọn **Running Total**.
5. Nhấp phải vào measure một lần nữa và chọn **Edit Table Calculation** để cấu hình hướng tính.

Quick Table Calculation tạo phép tính thuận tiện, nhưng Compute Using mặc định có thể không khớp với cách bố trí view. Luôn kiểm tra lại addressing và partitioning.

## 6. Tạo view theo năm và tháng

Để nhìn thấy phép lũy kế bắt đầu lại theo năm, tạo text table:

1. Kéo `YEAR([Order Date])` hoặc trường Year vào Columns.
2. Kéo `MONTH([Order Date])` vào Columns, đặt bên phải Year.
3. Kéo `Region` vào Rows.
4. Kéo `SUM([Sales])` vào Text trên Marks card.
5. Đảm bảo Month được sắp xếp theo thứ tự thời gian Jan → Dec.
6. Thêm `Sales Running Total` vào Text hoặc đặt vào một cột measure riêng.

Nếu nguồn đã có trường Year và Month riêng, dùng hai dimension đó thay cho date parts của Order Date. Trường Month phải có khóa số 1–12 hoặc một date value để sắp xếp theo lịch.

Ví dụ bảng sau khi thêm running total cho từng vùng:

| Year | Region | Jan | Feb | Mar | Apr |
|---|---|---:|---:|---:|---:|
| 2025 | East | 100 | 220 | 300 | 450 |
| 2025 | West | 60 | 130 | 220 | 270 |
| 2026 | East | 90 | 200 | 330 | 400 |
| 2026 | West | 80 | 120 | 220 | 280 |

Các giá trị ở bảng này là lũy kế, không phải doanh thu riêng của từng tháng.

## 7. Cấu hình Compute Using bằng Specific Dimensions

Đây là bước quan trọng nhất.

1. Nhấp phải vào `Sales Running Total` trong view hoặc Marks card.
2. Chọn **Edit Table Calculation**.
3. Trong Compute Using, chọn **Specific Dimensions**.
4. Đánh dấu `Month` để Month là addressing field.
5. Bỏ đánh dấu `Year` để Year là partitioning field.
6. Bỏ đánh dấu `Region` để Region là partitioning field.
7. Kiểm tra thứ tự dimension và kết quả highlight trong view.

Với cấu hình này:

- Tableau đi từ tháng này sang tháng kế tiếp trong cùng năm.
- Khi chuyển sang năm mới, partition thay đổi nên running total bắt đầu lại.
- Mỗi Region được tính độc lập.

Không đánh dấu Year thành addressing nếu mục tiêu là chuỗi lũy kế riêng cho từng năm. Nếu Year và Month cùng là addressing mà không có điểm restart, phép tính có thể chạy xuyên qua ranh giới năm.

### 7.1. Cách đọc hộp thoại Specific Dimensions

Trong hộp thoại Edit Table Calculation, các dimension được đánh dấu là addressing; dimension không đánh dấu là partitioning.

| Cấu hình | Kết quả |
|---|---|
| Chọn Month; bỏ Year và Region | Lũy kế theo tháng, tách riêng từng năm và vùng |
| Chọn Month và Year; bỏ Region | Có thể chạy qua các năm trong mỗi vùng nếu không cấu hình điểm restart |
| Chọn Month, Year và Region | Tính trên toàn bộ các mark theo thứ tự addressing; dễ tạo chuỗi cộng dồn xuyên vùng/năm |
| Chọn Year; bỏ Month và Region | Tính theo năm, không phải theo tháng |

Hãy nhìn số thứ tự/highlight trong view để xác nhận hướng tính, không chỉ dựa vào tên `Table (Across)` hoặc `Table (Down)`.

## 8. Khi nào dùng Restarting every?

Nếu Year là partitioning field và Month là addressing field, phép tính đã bắt đầu lại khi đổi năm. Không cần thiết lập thêm Restarting every.

Tùy chọn **Restarting every** chỉ xuất hiện trong một số cấu hình **Specific Dimensions**, khi có hơn một addressing field. Nó cho phép đặt điểm ngắt theo một dimension trong chuỗi addressing.

Ví dụ view có:

- Year
- Quarter
- Month

Nếu cả Quarter và Month đều được chọn làm addressing, có thể dùng Restarting every để yêu cầu phép tính bắt đầu lại khi sang Quarter mới. Khi đó mỗi quý có một chuỗi lũy kế riêng.

Với bài toán bắt đầu lại khi đổi năm, có hai cách cấu hình:

**Cách khuyến nghị — Year là partition:**

- Addressing: Month.
- Partitioning: Year và các dimension nhóm khác như Region.
- Kết quả: chuỗi chạy theo tháng và tự bắt đầu lại trong mỗi Year × Region.

**Cách thay thế — Year nằm trong addressing và đặt điểm restart:**

- Chọn Specific Dimensions.
- Đánh dấu Year và Month làm addressing.
- Trong Restarting every, chọn Year nếu tùy chọn này được cung cấp cho cấu trúc view.
- Kiểm tra chuỗi thực tế bắt đầu lại ở tháng đầu tiên của mỗi năm.

Cách thứ hai hữu ích khi cần kiểm soát thứ tự qua nhiều dimension trong một hierarchy. Tuy nhiên, nếu chỉ cần lũy kế tháng theo từng năm, partition Year thường đơn giản và dễ bảo trì hơn.

## 9. Kiểm tra kết quả theo từng vùng

Sau khi cấu hình Month là addressing, Year và Region là partition, kết quả phải là:

| Year | Region | Jan | Feb | Mar | Apr |
|---|---|---:|---:|---:|---:|
| 2025 | East | 100 | 220 | 300 | 450 |
| 2025 | West | 60 | 130 | 220 | 270 |
| 2026 | East | 90 | 200 | 330 | 400 |
| 2026 | West | 80 | 120 | 220 | 280 |

Đối chiếu thủ công:

- 2025 East: 100 → 100 + 120 = 220 → 220 + 80 = 300 → 300 + 150 = 450.
- 2025 West: 60 → 130 → 220 → 270.
- 2026 East: 90 → 200 → 330 → 400.
- 2026 West: 80 → 120 → 220 → 280.

Tổng cuối năm phải bằng tổng Sales của vùng trong năm đó:

| Year | Region | Sales cả năm | Running total tháng cuối |
|---|---|---:|---:|
| 2025 | East | 450 | 450 |
| 2025 | West | 270 | 270 |
| 2026 | East | 400 | 400 |
| 2026 | West | 280 | 280 |

Nếu số ở tháng cuối không bằng tổng năm, hãy kiểm tra partition, filter, tháng bị thiếu hoặc thứ tự tháng.

## 10. Tính lũy kế toàn công ty

Nếu bỏ Region khỏi view và chỉ còn Year, Month, phép tính sẽ có một chuỗi cho mỗi năm:

```tableau
RUNNING_SUM(SUM([Sales]))
```

Kết quả:

| Year | Month | Sales tháng | Lũy kế toàn công ty |
|---|---|---:|---:|
| 2025 | Jan | 160 | 160 |
| 2025 | Feb | 190 | 350 |
| 2025 | Mar | 170 | 520 |
| 2025 | Apr | 200 | 720 |
| 2026 | Jan | 170 | 170 |
| 2026 | Feb | 150 | 320 |
| 2026 | Mar | 230 | 550 |
| 2026 | Apr | 130 | 680 |

Year vẫn là partitioning field, Month là addressing field. Khi đổi năm, tổng bắt đầu lại từ doanh thu tháng đầu năm.

Nếu muốn lũy kế toàn bộ hai năm liên tục, cấu hình Year và Month như một chuỗi addressing theo thứ tự thời gian và không chia partition theo Year. Đó là một KPI khác; không dùng kết quả đó cho chỉ số YTD.

## 11. Phân biệt lũy kế theo năm với lũy kế liên tục

Hai công thức có cùng hàm `RUNNING_SUM`, nhưng cấu hình Compute Using khác nhau:

| Nhu cầu | Addressing | Partitioning | Hành vi |
|---|---|---|---|
| YTD, bắt đầu lại mỗi năm | Month | Year và các nhóm độc lập khác | Reset khi đổi năm |
| Lũy kế liên tục qua nhiều năm | Date/Year+Month theo thứ tự thời gian | Các nhóm độc lập khác, không có Year | Không reset ở ranh giới năm |
| Lũy kế riêng theo từng vùng và năm | Month | Region + Year | Mỗi vùng mỗi năm có chuỗi riêng |
| Lũy kế theo quý, reset mỗi quý | Month | Year + Quarter (hoặc Restarting every Quarter) | Reset khi đổi quý |

Trước khi chọn cách tính, hãy ghi rõ KPI là YTD, cumulative-to-date hay running total toàn giai đoạn.

## 12. Thứ tự tháng và dữ liệu thiếu

Running total phụ thuộc thứ tự mark. Nếu Month là tên chữ, Tableau có thể sắp xếp alphabet:

```text
Apr, Aug, Dec, Feb, Jan, ...
```

Thứ tự này làm phép cộng dồn sai.

### 12.1. Sắp xếp tháng theo số

Nếu có Month Name và Month Number:

1. Chọn dimension Month Name trong Data pane.
2. Mở Default Properties > Sort hoặc dùng Sort trong view.
3. Chọn Sort by Field.
4. Chọn Month Number và Ascending.

Nếu dùng date field, chọn date part Month thay vì chuỗi tên tháng và xác minh trục hiển thị theo Jan–Dec. Khi có nhiều năm, dùng cả Year và Month để định danh tháng; chỉ dùng tên Jan/Feb có thể gộp tháng của nhiều năm nếu Year không có trong view hoặc partition.

### 12.2. Tháng không có giao dịch

Table calculation chỉ tính trên các mark có trong view. Nếu tháng 2 không có dòng dữ liệu, chuỗi có thể chuyển thẳng từ Jan sang Mar và không tạo một mark February bằng 0.

Tùy mục tiêu:

- Nếu không có giao dịch đồng nghĩa không phát sinh doanh thu, hãy dùng date scaffold/calendar dimension hoặc cấu hình hiển thị tháng thiếu để có mark cho từng tháng.
- Nếu BLANK có nghĩa là dữ liệu chưa được tải, không tự thay bằng 0 vì điều đó che giấu vấn đề dữ liệu.
- Nếu muốn đường biểu đồ liên tục nhưng dữ liệu thiếu là khoảng trống, giữ null và giải thích quy ước.

Khi dùng Show Missing Values hoặc date scaffold, kiểm tra lại view có tạo đủ mark và running total có tính trên các tháng được bổ sung hay không.

## 13. Filter ảnh hưởng đến running total

Table calculation được tính trên các mark còn lại sau những bước lọc xảy ra trước nó. Vì vậy, lọc bỏ tháng đầu năm có thể làm chuỗi lũy kế bắt đầu từ tháng còn lại đầu tiên, thay vì giữ tổng từ tháng 1.

Ví dụ:

- Dữ liệu gốc: Jan 100, Feb 120, Mar 80.
- Running total đầy đủ: Jan 100, Feb 220, Mar 300.
- Nếu filter loại Jan trước table calculation, view chỉ còn Feb và Mar; running total có thể thành Feb 120, Mar 200.

Nếu muốn ẩn tháng Jan khỏi màn hình nhưng vẫn giữ nó trong phép tính, hãy cân nhắc **Hide** mark thay vì filter dimension loại bỏ dữ liệu khỏi view. Kiểm tra hành vi cụ thể với cấu trúc view và filter đang dùng.

Các filter context khác cũng cần được ghi rõ:

- Data source/extract filters giới hạn dữ liệu trước khi view được tính.
- Dimension filters thường loại mark trước table calculation.
- Table calculation filters được áp dụng sau khi table calculation đã được tính và có thể ẩn kết quả hiển thị mà không thay đổi các giá trị đã tính trong partition.

Không giả định mọi loại filter có tác động giống nhau. Khi báo cáo có YTD, hãy kiểm tra xem người dùng lọc tháng hay chỉ ẩn tháng trên view.

## 14. Table calculation với biểu đồ đường

Để vẽ đường doanh thu lũy kế:

1. Kéo Month(Order Date) vào Columns.
2. Kéo `Sales Running Total` vào Rows.
3. Chọn Line trong Marks.
4. Kéo Year(Order Date) vào Color để tạo đường riêng cho từng năm.
5. Nếu cần, kéo Region vào Rows hoặc Color để phân biệt vùng.
6. Mở Edit Table Calculation và chọn Specific Dimensions.
7. Chọn Month làm addressing; để Year và Region là partitioning.
8. Xác minh mỗi đường bắt đầu từ tháng đầu năm với giá trị đúng.

Nếu đặt Year lên Color, Year vẫn là dimension trong level of detail của view và có thể được dùng làm partitioning field trong Specific Dimensions. Không được bỏ Year khỏi cấu hình chỉ vì nó không nằm trên Rows/Columns.

### 14.1. Chú ý trục tháng liên tục

Nếu dùng Month(Order Date) dạng date value liên tục, trục có thể hiển thị tháng theo timeline. Nếu dùng Month date part dạng discrete, các tháng Jan–Dec được nhóm theo tên tháng. Hai cách tạo cấu trúc view khác nhau; hãy mở Edit Table Calculation để xác nhận dimension nào đang được dùng làm addressing và partitioning.

## 15. Các biến thể hữu ích

### 15.1. Lũy kế trung bình

Nếu cần trung bình cộng dồn thay vì tổng:

```tableau
RUNNING_AVG(SUM([Sales]))
```

Kết quả là trung bình của các giá trị SUM(Sales) từ mark đầu tiên trong partition đến mark hiện tại. Cấu hình addressing/partitioning vẫn phải giống YTD theo tháng.

### 15.2. Lũy kế lớn nhất

Nếu cần giá trị Sales tháng cao nhất tính đến thời điểm hiện tại:

```tableau
RUNNING_MAX(SUM([Sales]))
```

Hàm này trả giá trị lớn nhất trong partition từ mark đầu đến mark hiện tại, không phải tổng lũy kế.

### 15.3. Tỷ trọng lũy kế trong năm

Có thể chia running total cho tổng Sales của cả partition:

```tableau
RUNNING_SUM(SUM([Sales]))
/
WINDOW_SUM(SUM([Sales]))
```

Với cấu hình cùng partition theo Year và Region, tỷ trọng lũy kế cho biết đã đạt bao nhiêu phần trăm doanh thu cả năm tính đến tháng hiện tại. Đảm bảo WINDOW_SUM dùng đúng partition và không bị giới hạn cửa sổ ngoài ý muốn.

Nếu cần mẫu số luôn là tổng cả năm ngay cả khi một số tháng bị ẩn khỏi view, phải xem lại filter order và cách tạo tập tháng. Không mặc định WINDOW_SUM luôn lấy được các mark đã bị dimension filter loại bỏ.

## 16. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Lũy kế không reset ở tháng 1 năm mới | Year đang là addressing thay vì partitioning | Để Year không đánh dấu trong Specific Dimensions |
| Lũy kế reset mỗi vùng nhưng không reset theo năm | Year và Region chưa được phân vùng đúng | Kiểm tra cả hai partitioning fields |
| Tất cả vùng cộng dồn vào nhau | Region đang là addressing hoặc không được đưa vào view level of detail | Đưa Region vào view và đặt thành partitioning |
| Tháng chạy theo alphabet | Month là text hoặc sort sai | Sort theo Month Number/date |
| Tổng tháng cuối năm không bằng tổng năm | Thiếu mark, filter loại tháng, partition sai hoặc dữ liệu chưa đủ | Kiểm tra mark, filter, sort và nguồn |
| Tháng đầu tiên hiển thị có running total bằng doanh thu tháng đó dù đang xem giữa năm | Các tháng trước bị filter khỏi view | Dùng filter/hide phù hợp hoặc đưa đủ tháng vào partition |
| View có tháng không dữ liệu bị nhảy qua | Không có mark cho tháng thiếu | Dùng date scaffold hoặc Show Missing Values nếu phù hợp |
| Restarting every không xuất hiện | Chỉ có một addressing field hoặc Compute Using không phải Specific Dimensions | Chọn nhiều addressing dimensions khi thật sự cần điểm restart |
| Running total tính ngang thay vì dọc | Compute Using tự chọn sai hướng | Dùng Specific Dimensions để xác định hướng |
| Thêm Category làm kết quả thay đổi | Category thay đổi level of detail và partition/addressing | Xác định Category là nhóm độc lập hay chiều cần cộng qua |

## 17. Bài thực hành độc lập: tạo YTD theo tháng và vùng

**Tình huống giả định riêng:** nhóm BI xây dựng worksheet doanh thu lũy kế cho hai năm 2025 và 2026. Dữ liệu có một dòng cho mỗi tháng-vùng. Người dùng muốn so sánh East và West; mỗi vùng có running total riêng và phải bắt đầu lại ở tháng 1 của từng năm.

### 17.1. Dữ liệu

| Year | Month | Region | Sales |
|---|---|---|---:|
| 2025 | Jan | East | 100 |
| 2025 | Feb | East | 120 |
| 2025 | Mar | East | 80 |
| 2025 | Apr | East | 150 |
| 2025 | Jan | West | 60 |
| 2025 | Feb | West | 70 |
| 2025 | Mar | West | 90 |
| 2025 | Apr | West | 50 |
| 2026 | Jan | East | 90 |
| 2026 | Feb | East | 110 |
| 2026 | Mar | East | 130 |
| 2026 | Apr | East | 70 |
| 2026 | Jan | West | 80 |
| 2026 | Feb | West | 40 |
| 2026 | Mar | West | 100 |
| 2026 | Apr | West | 60 |

### 17.2. Nhiệm vụ

1. Tạo view có Year, Month và Region.
2. Hiển thị SUM(Sales) theo từng tháng.
3. Tạo `RUNNING_SUM(SUM([Sales]))`.
4. Dùng Specific Dimensions để chọn Month làm addressing.
5. Để Year và Region là partitioning fields.
6. Xác minh running total theo từng vùng và năm.
7. Thay Region bằng Color hoặc Rows và kiểm tra phép tính vẫn độc lập theo vùng.
8. Cấu hình một view khác để tính lũy kế liên tục qua hai năm, không reset ở ranh giới năm.
9. Lọc bỏ Jan và quan sát tác động tới running total.
10. Đề xuất cách giữ tháng Jan trong phép tính nhưng ẩn khỏi phần hiển thị nếu nghiệp vụ yêu cầu.

### 17.3. Gợi ý tự đối chiếu

Lũy kế đúng theo từng vùng:

| Year | Region | Jan | Feb | Mar | Apr |
|---|---|---:|---:|---:|---:|
| 2025 | East | 100 | 220 | 300 | 450 |
| 2025 | West | 60 | 130 | 220 | 270 |
| 2026 | East | 90 | 200 | 330 | 400 |
| 2026 | West | 80 | 120 | 220 | 280 |

Lũy kế toàn công ty:

| Year | Jan | Feb | Mar | Apr |
|---|---:|---:|---:|---:|
| 2025 | 160 | 350 | 520 | 720 |
| 2026 | 170 | 320 | 550 | 680 |

Nếu phép tính không reset theo năm, chuỗi toàn công ty sẽ có các giá trị 160, 350, 520, 720, 890, 1.040, 1.270, 1.400. Đây là running total liên tục qua hai năm, không phải YTD.

## 18. Checklist trước khi công bố running total

- [ ] Đã xác định KPI là YTD hay lũy kế liên tục toàn giai đoạn.
- [ ] Measure đầu vào đã được aggregate đúng, ví dụ SUM(Sales).
- [ ] Year và Month có mặt trong level of detail của view theo cấu trúc mong muốn.
- [ ] Month là addressing field.
- [ ] Year là partitioning field nếu cần reset mỗi năm.
- [ ] Region/Product là partitioning field nếu mỗi nhóm cần chuỗi riêng.
- [ ] Đã kiểm tra Specific Dimensions thay vì tin mặc định Compute Using.
- [ ] Restarting every chỉ được dùng khi cấu trúc addressing có nhiều dimension và cần điểm ngắt rõ.
- [ ] Tháng được sắp xếp theo thứ tự thời gian.
- [ ] Tháng thiếu được xử lý theo đúng ngữ nghĩa zero/blank.
- [ ] Đã kiểm tra tác động của dimension filter và table calculation filter.
- [ ] Tổng lũy kế tháng cuối bằng tổng Sales của đúng partition.
- [ ] Đã thử ở cấp toàn công ty, từng năm và từng vùng.
- [ ] Đã kiểm tra khi thêm/bỏ dimension trên Rows, Columns, Color và Detail.
- [ ] Đã kiểm tra lại kết quả sau khi thay đổi sort, filter hoặc hierarchy.

## 19. Tài liệu tham khảo

- Tableau Help: [Transform Values with Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations.htm)
- Tableau Help: [Table Calculation Types – Running Total](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_definebasic_runningtotal.htm)
- Tableau Help: [Table Calculation Functions](https://help.tableau.com/current/pro/desktop/en-us/functions_functions_tablecalculation.htm)
- Tableau Help: [Quick Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_quick.htm)
- Tableau Help: [Customize Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_custom.htm)

**Kết luận:** `RUNNING_SUM(SUM([Sales]))` tạo tổng lũy kế, nhưng Compute Using mới quyết định chuỗi chạy theo tháng và bắt đầu lại ở đâu. Để tính YTD theo tháng, đặt Month làm addressing và Year làm partitioning; thêm Region vào partition nếu cần chuỗi riêng cho từng vùng. Sắp xếp tháng theo thời gian, kiểm tra tháng thiếu và filter order, rồi đối chiếu giá trị lũy kế tháng cuối với tổng năm trước khi công bố.
