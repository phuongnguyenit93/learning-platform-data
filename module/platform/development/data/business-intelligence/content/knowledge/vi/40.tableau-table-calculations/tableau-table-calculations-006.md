# So sánh với dòng trước bằng LOOKUP khi kỳ thời gian bị thiếu

Trong Tableau, table calculation có thể so sánh một mark với mark đứng trước hoặc đứng sau trong kết quả của view. Hàm LOOKUP là cách phổ biến để lấy giá trị ở một vị trí tương đối, ví dụ doanh thu của tháng trước hoặc của dòng trước trong bảng.

Điểm dễ nhầm là LOOKUP dịch theo **vị trí mark trong partition**, không tự hiểu khái niệm “tháng lịch liền trước”. Nếu dữ liệu có tháng 1, tháng 2 rồi tháng 4 nhưng không có tháng 3, LOOKUP với offset -1 tại tháng 4 sẽ lấy tháng 2 khi view chỉ có các tháng có giao dịch. Muốn so sánh đúng tháng liền trước, cần bảo đảm tháng thiếu vẫn hiện diện trong miền thời gian của view và quyết định rõ tháng đó là 0 hay chưa có dữ liệu.

Bài học thuộc chương **Table Calculation trong Tableau** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn dùng LOOKUP để lấy giá trị mark trước, thiết lập addressing và partitioning, xử lý kỳ thời gian bị thiếu, tính chênh lệch và tỷ lệ thay đổi, rồi kiểm thử trên dữ liệu mẫu.

Sau khi hoàn thành, người học có thể:

1. Giải thích LOOKUP và offset âm/dương.
2. Phân biệt dòng trước đang hiển thị với kỳ lịch liền trước.
3. Cấu hình Compute Using, addressing và partitioning.
4. Tính doanh thu kỳ trước, chênh lệch tuyệt đối và phần trăm thay đổi.
5. Xử lý tháng không có giao dịch bằng lịch đầy đủ và giá trị 0 khi phù hợp.
6. Phân biệt kỳ không có giao dịch với kỳ chưa được nạp đủ dữ liệu.
7. Tránh lỗi do sắp xếp sai, filter loại mất kỳ trước hoặc partition sai.
8. Đối chiếu kết quả table calculation với dữ liệu nguồn.

## 1. LOOKUP hoạt động như thế nào?

### 1.1. Cú pháp

~~~tableau
LOOKUP(expression, [offset])
~~~

- expression là biểu thức cần lấy giá trị ở một mark khác.
- offset là số vị trí dịch chuyển trong partition hiện tại.
- offset âm lấy mark đứng trước.
- offset dương lấy mark đứng sau.
- offset bằng 0 trả về giá trị của mark hiện tại.

Ví dụ:

~~~tableau
LOOKUP(SUM([Sales]), -1)
~~~

Công thức lấy tổng Sales tại mark đứng trước mark hiện tại trong thứ tự addressing của table calculation.

~~~tableau
LOOKUP(SUM([Sales]), 1)
~~~

Công thức lấy tổng Sales tại mark kế tiếp.

Nếu không chỉ định offset, LOOKUP mặc định dùng offset 0. Trong bài này, offset -1 được dùng để minh họa so sánh với mark trước.

### 1.2. LOOKUP dịch theo mark, không dịch theo lịch

Giả sử view chỉ có các tháng có giao dịch:

| Tháng | Sales |
|---|---:|
| 01/2026 | 100 |
| 02/2026 | 120 |
| 04/2026 | 150 |
| 05/2026 | 135 |

Ở dòng 04/2026, LOOKUP(SUM([Sales]), -1) trả về 120 vì mark đứng trước là 02/2026. Tableau không tự tạo một mark tháng 03 chỉ vì tháng đó nằm giữa hai tháng đang có dữ liệu.

Kết quả này đúng nếu câu hỏi là “so với kỳ có dữ liệu gần nhất trước đó”. Kết quả không đúng nếu câu hỏi là “so với tháng lịch liền trước”.

### 1.3. Khi nào dùng LOOKUP?

| Câu hỏi | Dùng LOOKUP(-1)? | Điều kiện |
|---|---|---|
| So với dòng trước trong bảng đã sắp xếp | Có | Xác định đúng thứ tự dòng |
| So với tháng có dữ liệu gần nhất trước đó | Có | Chấp nhận bỏ qua tháng không có mark |
| So với tháng lịch liền trước | Có, nhưng cần lịch đầy đủ | Mark của tháng thiếu phải hiện diện |
| So với cùng tháng năm trước | Không nên dùng offset -1 | Dùng date logic/LOD phù hợp hoặc LOOKUP với offset tương ứng khi miền thời gian đầy đủ |
| So với khu vực khác | Không trực tiếp | Cần thiết kế partition/addressing hoặc phép so sánh riêng |

Trước khi viết công thức, hãy chốt rõ “trước” là trước theo thứ tự hiển thị hay trước theo lịch.

## 2. Bộ dữ liệu thực hành

### 2.1. Dữ liệu theo tháng có kỳ bị thiếu

Dùng bảng MonthlySales giả định, đơn vị triệu VND:

| MonthStart | Sales |
|---|---:|
| 01/01/2026 | 100 |
| 01/02/2026 | 120 |
| 01/04/2026 | 150 |
| 01/05/2026 | 135 |

Tháng 03/2026 không có dòng trong nguồn. Trong bài tập ban đầu, giả định tháng 3 đã hoàn tất đối soát và thực sự không phát sinh doanh thu. Vì vậy, nếu cần so sánh tháng lịch liền trước, có thể biểu diễn doanh thu tháng 3 là 0.

Tổng doanh thu của bốn tháng có dữ liệu là 505 triệu VND. Tháng 3 không có dòng nguồn nên tổng cộng từ bảng chi tiết vẫn là 505 triệu VND.

### 2.2. Bảng lịch đầy đủ

Để so sánh theo tháng lịch, tạo một bảng DimMonth liên tục:

| MonthStart | MonthLabel |
|---|---|
| 01/01/2026 | Jan 2026 |
| 01/02/2026 | Feb 2026 |
| 01/03/2026 | Mar 2026 |
| 01/04/2026 | Apr 2026 |
| 01/05/2026 | May 2026 |

Bảng lịch có đủ năm tháng, kể cả March. Tạo relationship trong logical layer hoặc join phù hợp giữa DimMonth[MonthStart] và MonthlySales[MonthStart]. Đảm bảo mỗi MonthStart chỉ xuất hiện một lần trong DimMonth.

Nếu dùng join vật lý, DimMonth phải có đúng một dòng cho mỗi tháng và MonthlySales phải được tổng hợp ở grain tháng trước khi join để tránh nhân bản doanh thu. Với Tableau relationships, xác nhận cardinality và referential integrity phù hợp.

### 2.3. Hai cách hiểu về tháng 3

- **Không có giao dịch, dữ liệu tháng đã hoàn tất:** tháng 3 là 0. Có thể dùng ZN(SUM([Sales])) trên mark tháng 3 đã được tạo bởi lịch đầy đủ.
- **Chưa nạp hoặc chưa xác nhận dữ liệu tháng:** tháng 3 là unknown/blank. Không được chuyển thành 0 vì điều đó biến thiếu dữ liệu thành kết luận không có doanh thu.

Sự phân biệt này rất quan trọng trong báo cáo kinh doanh. Hãy xác nhận coverage hoặc trạng thái đóng kỳ trước khi dùng ZN để thay NULL bằng 0.

## 3. Tạo các calculated field cần thiết

### 3.1. Month Start

Nếu nguồn có ngày giao dịch ở cấp ngày, tạo calculated field:

~~~tableau
DATETRUNC('month', [Order Date])
~~~

Đặt tên field là Month Start. Dùng Month Start làm dimension thời gian để sắp xếp theo thứ tự lịch. Tránh dùng Month Name đơn lẻ vì Jan, Feb, Mar có thể bị sắp xếp theo chữ cái hoặc trộn giữa nhiều năm.

### 3.2. Monthly Sales

Tên field: Monthly Sales.

~~~tableau
SUM([Sales])
~~~

Nếu dữ liệu nguồn đã có một dòng mỗi tháng, SUM vẫn là aggregate phù hợp cho view theo tháng. Nếu nguồn có nhiều dòng giao dịch trong tháng, SUM cộng các dòng trong tháng.

### 3.3. Previous Visible Period Sales

Tên field: Previous Visible Period Sales.

~~~tableau
LOOKUP(SUM([Sales]), -1)
~~~

Field này lấy Sales của mark trước trong partition hiện tại. Khi tháng 3 không có mark, April sẽ lấy February làm kỳ trước đang hiển thị.

### 3.4. Change vs Previous Visible Period

Tên field: Change vs Previous Visible Period.

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

Công thức tính chênh lệch tuyệt đối giữa mark hiện tại và mark trước đang hiển thị.

### 3.5. Change % vs Previous Visible Period

Tên field: Change % vs Previous Visible Period.

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales]), -1))
    OR LOOKUP(SUM([Sales]), -1) = 0
THEN
    NULL
ELSE
    (
        SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
    )
    / LOOKUP(SUM([Sales]), -1)
END
~~~

Nếu mark trước không có giá trị hoặc bằng 0, tỷ lệ thay đổi không xác định theo công thức này và trả NULL. Định dạng field thành Percentage.

Với doanh thu âm do hoàn hàng hoặc điều chỉnh, cần thống nhất cách diễn giải mẫu số âm trước khi dùng phần trăm thay đổi. Ví dụ trong bài giả định Sales không âm.

### 3.6. Previous Calendar Month Sales

Khi view có đủ các tháng liên tục và tháng không có giao dịch được biểu diễn bằng 0, tạo field:

~~~tableau
LOOKUP(ZN(SUM([Sales])), -1)
~~~

Tên field: Previous Calendar Month Sales.

ZN chuyển NULL thành 0 tại mark hiện tại hoặc mark trước. Chỉ dùng cách này khi NULL thực sự có nghĩa là không phát sinh giao dịch trong một kỳ đã được xác nhận đầy đủ. Nếu tháng chưa được nạp hoặc nguồn đang lỗi, giữ NULL và hiển thị trạng thái chưa đủ dữ liệu.

### 3.7. Change vs Previous Calendar Month

Tên field: Change vs Previous Calendar Month.

~~~tableau
ZN(SUM([Sales]))
    - LOOKUP(ZN(SUM([Sales])), -1)
~~~

Với lịch liên tục, công thức lấy giá trị tháng hiện tại trừ giá trị tháng lịch liền trước. Nếu March là 0 đã xác nhận, April được so với March = 0.

### 3.8. Change % vs Previous Calendar Month

Tên field: Change % vs Previous Calendar Month.

~~~tableau
IF ISNULL(LOOKUP(ZN(SUM([Sales])), -1))
    OR LOOKUP(ZN(SUM([Sales])), -1) = 0
THEN
    NULL
ELSE
    (
        ZN(SUM([Sales]))
            - LOOKUP(ZN(SUM([Sales])), -1)
    )
    / LOOKUP(ZN(SUM([Sales])), -1)
END
~~~

Khi tháng trước bằng 0, phần trăm thay đổi trả NULL. Ví dụ April tăng từ 0 lên 150 triệu: chênh lệch tuyệt đối là +150 triệu, nhưng phần trăm tăng trưởng không xác định vì không có mẫu số dương khác 0.

## 4. Kết quả khi view chỉ chứa các tháng có dữ liệu

### 4.1. Cấu hình worksheet

1. Kéo Month Start vào Columns.
2. Chọn kiểu hiển thị theo Month/Year hoặc dùng Month Start liên tục.
3. Kéo Monthly Sales vào Rows.
4. Sắp xếp Month Start tăng dần.
5. Kéo Previous Visible Period Sales vào Tooltip hoặc Text.
6. Thêm Change vs Previous Visible Period và Change % vs Previous Visible Period để kiểm tra.

Không thêm DimMonth scaffold vào view ở trường hợp này. Chỉ các tháng có dữ liệu sẽ tạo mark.

### 4.2. Kết quả mong đợi

| Tháng | Sales | Previous Visible Period Sales | Change | Change % |
|---|---:|---:|---:|---:|
| Jan | 100 | NULL | NULL | NULL |
| Feb | 120 | 100 | +20 | +20,00% |
| Apr | 150 | 120 | +30 | +25,00% |
| May | 135 | 150 | -15 | -10,00% |

Ở April, LOOKUP lấy February vì đó là mark trước trong view. Đây là phép so sánh với kỳ có dữ liệu gần nhất, không phải so với March.

### 4.3. Khi nào kết quả này có ích?

Cách tính theo mark trước đang hiển thị hữu ích khi người dùng quan tâm kỳ báo cáo có dữ liệu gần nhất, ví dụ:

- So sánh lần phát hành báo cáo gần nhất với lần trước.
- So sánh những kỳ có số liệu thực tế.
- Xem bước trước trong một chuỗi sự kiện.
- So sánh thứ hạng giữa các mark đang được hiển thị.

Trong tiêu đề và tooltip, nên ghi “So với kỳ trước đang hiển thị” hoặc “So với kỳ có dữ liệu gần nhất”. Không đặt nhãn “So với tháng trước” nếu tháng bị thiếu có thể bị bỏ qua.

## 5. Kết quả khi view có đủ các tháng lịch

### 5.1. Hiển thị tháng không có dòng nguồn

Dùng DimMonth làm miền thời gian:

1. Kết nối DimMonth với MonthlySales theo MonthStart.
2. Kéo DimMonth[MonthStart] vào Columns.
3. Kéo SUM([Sales]) vào Rows.
4. Bật Show Missing Values nếu loại date field và cấu hình view hỗ trợ.
5. Nếu Show Missing Values không tạo đủ kỳ hoặc cần lịch ổn định, dùng DimMonth scaffold có đủ tháng.
6. Kiểm tra March có mark trong view.
7. Chỉ chuyển NULL thành 0 khi đã xác nhận tháng đó hoàn tất và không phát sinh giao dịch.

Một calendar scaffold tường minh thường dễ kiểm soát hơn khi dữ liệu có nhiều tháng trống hoặc cần bảo đảm tất cả tháng đều hiện diện.

### 5.2. Đặt giá trị 0 cho tháng đã xác nhận không có giao dịch

Trong ví dụ, March đã được xác nhận là kỳ hoàn tất và không có doanh thu. Dùng ZN(SUM([Sales])) để biểu diễn giá trị tháng đó là 0 trong phép tính table calculation.

Nếu March không có dữ liệu vì chưa nạp xong, không dùng ZN để che giấu vấn đề. Có thể trả NULL và thêm một trường trạng thái coverage riêng để người xem biết tháng chưa được xác nhận.

### 5.3. Kết quả mong đợi theo tháng lịch

| Tháng | Sales dùng trong tính toán | Previous Calendar Month Sales | Change | Change % |
|---|---:|---:|---:|---:|
| Jan | 100 | NULL | NULL | NULL |
| Feb | 120 | 100 | +20 | +20,00% |
| Mar | 0 | 120 | -120 | -100,00% |
| Apr | 150 | 0 | +150 | NULL |
| May | 135 | 150 | -15 | -10,00% |

Điểm khác biệt quan trọng là April so với March = 0, thay vì February = 120. Cả hai kết quả đều có thể đúng, tùy câu hỏi nghiệp vụ.

## 6. Cấu hình addressing và partitioning

### 6.1. Addressing là gì?

Addressing xác định chiều mà table calculation di chuyển qua các mark. Nếu Month Start là chiều thời gian cần so sánh, Month Start phải là addressing dimension.

Khi Month Start nằm trên Columns, LOOKUP thường được tính theo chiều ngang. Khi Month Start nằm trên Rows, hướng tính có thể là theo chiều dọc. Không dựa vào vị trí hiển thị một cách máy móc; hãy mở Edit Table Calculation để xác nhận.

### 6.2. Partitioning là gì?

Partitioning chia view thành các nhóm tính toán độc lập. Table calculation không đi từ partition này sang partition khác.

Ví dụ view có Region và Month:

- Month là addressing: LOOKUP đi qua các tháng.
- Region là partitioning: mỗi khu vực có chuỗi so sánh riêng.

Vì vậy tháng trước của North không được lấy từ mark cuối cùng của South.

### 6.3. Cấu hình Specific Dimensions

1. Nhấp phải vào pill của calculated field đang dùng LOOKUP.
2. Chọn **Edit Table Calculation**.
3. Chọn **Specific Dimensions**.
4. Đánh dấu Month Start là addressing dimension.
5. Để Region và Product không được đánh dấu nếu chúng cần làm partition.
6. Kiểm tra thứ tự Month Start tăng dần.
7. Xem lại Restarting every nếu có nhiều chiều addressing.

Trong Specific Dimensions, dimension được đánh dấu thường là addressing; dimension không đánh dấu được dùng để phân vùng. Xác nhận lại cấu hình trên view thực tế, nhất là khi có nhiều dimensions trên Detail, Color, Rows hoặc Columns.

### 6.4. Ví dụ theo Region

Giả sử có doanh thu:

| Region | Jan | Feb | Mar | Apr |
|---|---:|---:|---:|---:|
| North | 50 | 60 | 0 | 80 |
| South | 50 | 60 | 0 | 70 |

Với Month là addressing và Region là partitioning:

- North April so với North March: 80 - 0 = +80.
- South April so với South March: 70 - 0 = +70.

Nếu partition sai, LOOKUP có thể lấy mark từ Region khác, tạo ra chênh lệch không có ý nghĩa.

## 7. Sắp xếp, lọc và miền dữ liệu

### 7.1. Sắp xếp theo ngày thật

LOOKUP dùng thứ tự mark. Nếu Month Name được sắp xếp theo chữ cái, offset -1 sẽ lấy tháng đứng trước theo alphabet chứ không theo lịch.

Khuyến nghị:

- Dùng Month Start là Date.
- Sắp xếp tăng dần theo Month Start.
- Nếu cần nhãn Jan, Feb, Mar, dùng Month Label để hiển thị nhưng vẫn sắp theo Month Start.
- Khi có nhiều năm, dùng Year-Month hoặc Month Start, không dùng tên tháng đơn lẻ.

### 7.2. Filter có thể làm mất kỳ trước

Dimension filter thường loại mark khỏi view trước khi table calculation được tính. Nếu người dùng lọc chỉ April và May, LOOKUP ở April không còn February hoặc March trong partition, nên kết quả previous period có thể NULL.

Nếu cần hiển thị một khoảng thời gian nhưng vẫn tính so sánh với kỳ trước:

- Giữ ít nhất một mark trước kỳ đầu tiên trong miền dữ liệu dùng để tính.
- Dùng table calculation filter hoặc thiết kế view để ẩn mark phụ sau khi phép tính đã chạy, khi phù hợp.
- Hoặc dùng date scaffold và một cửa sổ ngày bao gồm kỳ so sánh.
- Kiểm thử lại với mọi lựa chọn filter của dashboard.

Không giả định LOOKUP có thể truy cập một mark đã bị dimension filter loại khỏi truy vấn.

### 7.3. Tháng tương lai và dữ liệu chưa hoàn tất

Nếu DimMonth có cả tháng tương lai, các tháng sau watermark có thể hiện NULL. Không dùng ZN trên toàn bộ lịch nếu các tháng này chưa được xác nhận đầy đủ.

Nên phân biệt:

- Tháng đã hoàn tất và không có giao dịch: 0.
- Tháng đã hoàn tất và có giao dịch: giá trị thực.
- Tháng chưa hoàn tất hoặc chưa nạp: NULL/unknown.
- Tháng không thuộc phạm vi báo cáo: không hiển thị theo yêu cầu.

Table calculation chỉ xử lý các mark được cung cấp cho view; nó không thể tự xác nhận trạng thái nạp dữ liệu của nguồn.

## 8. Chênh lệch tuyệt đối và tỷ lệ thay đổi

### 8.1. Chênh lệch tuyệt đối

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

Đây là phép trừ giá trị hiện tại và giá trị mark trước. Với view thưa, nhãn phải nói rõ đó là kỳ trước đang hiển thị.

### 8.2. Phần trăm thay đổi

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales]), -1))
    OR LOOKUP(SUM([Sales]), -1) = 0
THEN
    NULL
ELSE
    (
        SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
    )
    / LOOKUP(SUM([Sales]), -1)
END
~~~

Công thức tránh chia cho 0 và giữ NULL cho mark đầu tiên không có kỳ trước. Nếu kỳ trước âm, phần trăm có thể khó diễn giải; cần thống nhất chính sách cho doanh thu thuần âm, hoàn hàng hoặc điều chỉnh.

### 8.3. Dùng ZN khi kỳ trước đã xác nhận bằng 0

~~~tableau
IF ISNULL(LOOKUP(ZN(SUM([Sales])), -1))
    OR LOOKUP(ZN(SUM([Sales])), -1) = 0
THEN
    NULL
ELSE
    (
        ZN(SUM([Sales]))
            - LOOKUP(ZN(SUM([Sales])), -1)
    )
    / LOOKUP(ZN(SUM([Sales])), -1)
END
~~~

Công thức này phù hợp khi miền thời gian đã được scaffold và NULL trong mark có nghĩa là không có giao dịch trong một kỳ hoàn tất. Nó vẫn trả NULL khi kỳ trước bằng 0 vì phần trăm tăng từ 0 không xác định.

### 8.4. Đặt tên field để tránh hiểu nhầm

Tên gợi ý:

- Previous Visible Period Sales.
- Change vs Previous Visible Period.
- Previous Calendar Month Sales.
- Change vs Previous Calendar Month.
- Change % vs Previous Calendar Month.

Tránh tên chung như Previous Sales nếu báo cáo có cả kỳ thưa và kỳ lịch đầy đủ. Tên measure nên thể hiện chính xác quy tắc chọn kỳ trước.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| April so với February | March không có mark trong view | Thêm March bằng date scaffold nếu cần so tháng lịch |
| LOOKUP trả NULL ở April | Mark trước bị filter loại hoặc partition không có mark trước | Mở rộng miền ngày và kiểm tra filter |
| Kết quả so sánh nhảy giữa Region | Region không được đặt làm partition | Cấu hình Specific Dimensions |
| Tháng trước bị lấy sai | Month Label sắp xếp theo chữ cái | Sắp xếp theo Month Start tăng dần |
| Tỷ lệ thay đổi lỗi chia 0 | Giá trị kỳ trước bằng 0 | Dùng IF kiểm tra 0 trước khi chia |
| Tháng không giao dịch hiển thị NULL | Không có mark hoặc SUM trả NULL | Dùng scaffold và ZN nếu tháng đã hoàn tất |
| Tháng chưa nạp bị hiển thị 0 | Dùng ZN cho mọi NULL | Kiểm tra coverage; giữ NULL cho kỳ chưa xác nhận |
| Chỉ xem một tháng thì LOOKUP trống | Filter loại mark trước khi table calculation chạy | Giữ kỳ trước trong miền tính hoặc dùng table calc filter |
| Kết quả thay đổi khi thêm Dimension | Partition/addressing hoặc mark grain thay đổi | Cấu hình lại Specific Dimensions và kiểm tra mark |
| Tổng chạy/LOOKUP sai khi đổi Rows/Columns | Hướng addressing thay đổi | Xem lại Compute Using |
| Tháng thiếu vẫn không xuất hiện | Show Missing Values không tạo đủ miền dữ liệu | Dùng DimMonth scaffold tường minh |
| Nhiều năm bị trộn cùng tên tháng | Chỉ dùng Month Name | Dùng Year-Month hoặc Month Start |

### 9.1. Trình tự chẩn đoán

1. Xác nhận view có mark của kỳ cần so sánh.
2. Kiểm tra Month Start đã sắp xếp tăng dần.
3. Kiểm tra LOOKUP đang address theo Month Start.
4. Kiểm tra Region/Product đang partition đúng.
5. Kiểm tra filter có loại mark trước đó hay không.
6. Xác nhận NULL có nghĩa là không giao dịch hay chưa có dữ liệu.
7. Đối chiếu một kỳ cụ thể bằng phép tính độc lập.

## 10. Quy trình kiểm thử LOOKUP

1. Tạo worksheet chỉ có Month Start và SUM(Sales).
2. Kiểm tra thứ tự tháng.
3. Thêm LOOKUP(SUM(Sales), -1).
4. Ghi kết quả ở view thưa, xác nhận April lấy February.
5. Thêm DimMonth scaffold và bảo đảm March xuất hiện.
6. Nếu March đã hoàn tất và không có giao dịch, chuyển giá trị thành 0 bằng ZN.
7. Kiểm tra April lấy March = 0.
8. Thêm Region để xác nhận partition.
9. Thử lọc chỉ April/May và quan sát tác động của filter lên mark trước.
10. Đối chiếu change và change % với phép tính thủ công.
11. Kiểm tra tháng đầu partition và tháng có previous value bằng 0 phải trả NULL cho tỷ lệ.

### Mẫu kiểm tra

| Trường hợp | Kết quả mong đợi |
|---|---|
| Sparse view, April | Previous visible period = 120 |
| Dense calendar, April | Previous calendar month = 0 |
| Dense calendar, May | Previous calendar month = 150 |
| First month, January | Previous period = NULL |
| Previous month = 0 | Change % = NULL |
| Region = North, April | Previous month lấy từ North |
| Region = South, April | Previous month lấy từ South |
| Month trước bị filter loại | LOOKUP có thể trả NULL |

## 11. Checklist nghiệm thu

### 11.1. Ngữ nghĩa thời gian

- [ ] Đã xác định so với mark trước hay tháng lịch liền trước.
- [ ] Tháng thiếu được phân loại là không giao dịch hay chưa có dữ liệu.
- [ ] Chỉ dùng ZN khi NULL có nghĩa là 0 đã được xác nhận.
- [ ] Miền ngày bao phủ đủ kỳ hiện tại và kỳ so sánh.
- [ ] Không trộn Month Name giữa nhiều năm.

### 11.2. Table calculation

- [ ] LOOKUP offset đúng (-1 cho mark trước).
- [ ] Month Start là addressing dimension.
- [ ] Region/Product là partition khi cần so sánh riêng.
- [ ] Sort theo thời gian tăng dần.
- [ ] Filter không vô tình loại kỳ trước cần dùng.
- [ ] First mark và mẫu số 0 được xử lý bằng NULL phù hợp.

### 11.3. Kết quả và dashboard

- [ ] Chênh lệch tuyệt đối khớp phép tính độc lập.
- [ ] Phần trăm thay đổi dùng đúng mẫu số.
- [ ] Tooltip/tiêu đề nói rõ kỳ so sánh.
- [ ] Khi đổi Dimension hoặc layout, table calculation vẫn đúng.
- [ ] Không hiển thị tháng chưa nạp như tháng có doanh thu bằng 0.

## 12. Bài tập thực hành

Dùng MonthlySales và DimMonth ở mục 2. Đơn vị Sales là triệu VND. Tháng 03/2026 được giả định đã hoàn tất và thực sự không có giao dịch.

### Bài 1 — Dự đoán LOOKUP trên view thưa

View chỉ chứa Jan, Feb, Apr, May:

1. Previous Visible Period Sales của February là bao nhiêu?
2. Previous Visible Period Sales của April là bao nhiêu?
3. Previous Visible Period Sales của May là bao nhiêu?
4. Vì sao April không lấy March?

### Bài 2 — Viết công thức chênh lệch

Viết calculated field cho:

1. Previous Visible Period Sales.
2. Change vs Previous Visible Period.
3. Change % vs Previous Visible Period.

Giải thích cách xử lý mark đầu tiên và trường hợp kỳ trước bằng 0.

### Bài 3 — So sánh theo tháng lịch

1. Tạo DimMonth có đủ Jan–May.
2. Đảm bảo March xuất hiện dù nguồn không có dòng.
3. Dùng ZN(SUM([Sales])) nếu March đã được xác nhận là 0.
4. Tính Previous Calendar Month Sales cho April và May.

### Bài 4 — So sánh kết quả hai view

Tính Change của April:

1. Trong view thưa.
2. Trong view có lịch đầy đủ.
3. Vì sao hai kết quả khác nhau dù doanh thu April không đổi?

### Bài 5 — Tính phần trăm thay đổi

1. Tính Change % của Feb, Apr và May trong view thưa.
2. Tính Change % của March, April và May trong view lịch đầy đủ.
3. Giải thích vì sao April có chênh lệch tuyệt đối nhưng phần trăm thay đổi không xác định khi March = 0.

### Bài 6 — Cấu hình partition

Một view có Month Start trên Columns và Region trên Color.

1. Dimension nào nên là addressing?
2. Dimension nào nên là partitioning?
3. Vì sao không để LOOKUP của North lấy giá trị cuối của South?
4. Dùng Specific Dimensions để cấu hình như thế nào?

### Bài 7 — Chẩn đoán filter

Người dùng lọc chỉ April và May, khiến Previous Visible Period Sales của April là NULL.

1. Vì sao xảy ra?
2. Dimension filter ảnh hưởng table calculation ở giai đoạn nào?
3. Nêu hai cách giữ kỳ trước trong miền tính.
4. Vì sao không nên chỉ thay NULL bằng 0 để che vấn đề?

### Bài 8 — Chọn cách diễn giải

Một báo cáo tháng có March trống. Nguồn dữ liệu xác nhận batch March đã hoàn tất nhưng không có giao dịch.

1. Nên biểu diễn March là 0 hay NULL?
2. Nên dùng view thưa hay scaffold đầy đủ nếu mục tiêu là so với tháng lịch liền trước?
3. Nếu March chưa được nạp đầy đủ, cần thay đổi cách xử lý thế nào?
4. Đề xuất nhãn tooltip để người xem hiểu kỳ so sánh.

## 13. Gợi ý tự đối chiếu

### Bài 1

- February previous visible = **100**.
- April previous visible = **120**.
- May previous visible = **150**.
- April lấy February vì March không có mark trong view thưa.

### Bài 2

Previous Visible Period Sales:

~~~tableau
LOOKUP(SUM([Sales]), -1)
~~~

Change:

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

Change %:

~~~tableau
IF ISNULL(LOOKUP(SUM([Sales]), -1))
    OR LOOKUP(SUM([Sales]), -1) = 0
THEN
    NULL
ELSE
    (
        SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
    )
    / LOOKUP(SUM([Sales]), -1)
END
~~~

Mark đầu tiên không có mark trước nên trả NULL. Nếu kỳ trước bằng 0, tỷ lệ thay đổi không xác định và trả NULL.

### Bài 3

DimMonth phải có Jan, Feb, Mar, Apr, May. Với March đã hoàn tất và không có giao dịch, ZN(SUM([Sales])) trả 0 trên mark March.

- April previous calendar month = **0**.
- May previous calendar month = **150**.

### Bài 4

- View thưa: April change = 150 - 120 = **+30**.
- View lịch đầy đủ: April change = 150 - 0 = **+150**.
- Hai phép tính khác nhau vì view thưa so với kỳ có dữ liệu gần nhất, còn view đầy đủ so với tháng lịch liền trước.

### Bài 5

View thưa:

- February: (120 - 100) / 100 = **+20,00%**.
- April: (150 - 120) / 120 = **+25,00%**.
- May: (135 - 150) / 150 = **-10,00%**.

View lịch đầy đủ:

- March: (0 - 120) / 120 = **-100,00%**.
- April: mẫu số March = 0 nên **NULL/không xác định**.
- May: (135 - 150) / 150 = **-10,00%**.

### Bài 6

- Month Start là addressing dimension.
- Region là partitioning dimension.
- Mỗi Region cần một chuỗi thời gian độc lập.
- Trong Edit Table Calculation → Specific Dimensions, đánh dấu Month Start; để Region không đánh dấu để nó làm partition.

### Bài 7

- April bị NULL vì dimension filter chỉ giữ April và May, loại February khỏi tập mark trước khi LOOKUP tính.
- Dimension filter loại dữ liệu trước table calculation.
- Có thể mở rộng miền ngày để bao gồm March/February cần thiết; hoặc dùng table calculation filter/thiết kế view để ẩn mark phụ sau khi tính.
- Chuyển NULL thành 0 sẽ đánh đồng “không có mark trước” với “kỳ trước đã xác nhận không có giao dịch”.

### Bài 8

- March nên là **0** vì nguồn xác nhận kỳ đã hoàn tất và thực sự không có giao dịch.
- Dùng DimMonth scaffold để giữ March trong view.
- Nếu March chưa nạp đủ, giữ NULL/unknown và hiển thị trạng thái coverage; không dùng ZN để chuyển thành 0.
- Tooltip có thể ghi “So với tháng lịch liền trước (03/2026; doanh thu đã xác nhận = 0)” hoặc “Kỳ trước chưa có dữ liệu xác nhận” tùy trạng thái.

**Ghi nhớ:** LOOKUP(-1) lấy mark trước trong partition, không tự lùi một tháng lịch. Khi thiếu kỳ, hãy quyết định đang so với kỳ có dữ liệu gần nhất hay kỳ lịch liền trước. Muốn so theo lịch, giữ đủ các tháng bằng date scaffold, chỉ chuyển NULL thành 0 khi đã xác nhận kỳ hoàn tất không có giao dịch, rồi kiểm tra addressing, partitioning, sort và filter trước khi phát hành.

