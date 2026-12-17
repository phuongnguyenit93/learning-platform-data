# Giới hạn vùng tham chiếu, giảm tính lặp và đo lại tốc độ bảng tính

## Mục tiêu bài học

Một Google Sheets có thể chạy nhanh khi chỉ có vài trăm dòng nhưng trở nên chậm khi dữ liệu tăng lên hàng chục nghìn dòng. Nguyên nhân thường không chỉ nằm ở dung lượng dữ liệu. Công thức quét cả cột, cùng một phép tính được lặp lại ở nhiều ô, hàm dễ kích hoạt tính toán lại, vùng định dạng quá rộng và nhiều lần nạp dữ liệu bên ngoài có thể khiến bảng tính phải làm việc nhiều hơn cần thiết.

Bài học này hướng dẫn cách **giới hạn vùng tham chiếu, giảm tính lặp và đo lại tốc độ bảng tính** theo một quy trình có thể kiểm chứng. Mục tiêu là làm cho workbook dễ bảo trì, tính toán vừa đủ và giữ nguyên kết quả nghiệp vụ.

Sau bài học, bạn có thể:

- Nhận diện chi phí tính toán do tham chiếu toàn cột, vùng thừa và công thức lặp.
- Chọn phạm vi dữ liệu có giới hạn và đặt cảnh báo khi gần chạm sức chứa.
- Dùng **LET**, cột trợ giúp, **QUERY**, Pivot table và một vùng nạp dữ liệu chung để giảm phép tính trùng lặp.
- Nhận diện các hàm dễ kích hoạt tính toán lại và các nguồn dữ liệu ngoài có thể làm tăng độ trễ.
- Giới hạn phạm vi của Conditional formatting, Data validation, biểu đồ và công thức mảng.
- Thiết kế phép thử công bằng giữa các phiên bản công thức.
- Đo thời gian bằng Apps Script ở mức end-to-end, dùng nhiều lần chạy và trung vị để giảm ảnh hưởng của dao động.
- Đánh giá tốc độ cùng với tính đúng, độ đầy đủ dữ liệu và khả năng cập nhật.

Bài học thuộc chương **Google Sheets** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Các đơn hàng và giá trị VND trong bài đều là giả định. Chỉ số “Giá trị đơn đủ điều kiện” được định nghĩa là tổng amount_vnd của các dòng có status = COMPLETED. Đây là quy ước học tập, không mặc định là doanh thu được ghi nhận theo kế toán.

Các công thức Google Sheets trong bài dùng **dấu phẩy** để phân tách đối số. Tùy cài đặt khu vực của bảng tính, bạn có thể cần dùng dấu chấm phẩy; hãy giữ nguyên dấu phân tách bên trong chuỗi truy vấn QUERY và chuỗi văn bản.

## 1. Vì sao Google Sheets chậm khi dữ liệu tăng?

Một ô công thức có thể trông rất đơn giản nhưng vẫn khiến Sheets phải kiểm tra một vùng lớn. Khi công thức đó được sao chép xuống hàng trăm hoặc hàng nghìn dòng, khối lượng tính toán tăng theo số công thức và kích thước vùng được tham chiếu.

Ví dụ, báo cáo có 500 cửa hàng và mỗi cửa hàng có một công thức:

~~~gs
=SUMIF(Transactions!C:C,A2,Transactions!G:G)
~~~

Mỗi công thức tham chiếu cả cột C và G. Khi sao chép xuống 500 dòng, workbook có nhiều phép tổng hợp trên vùng rất rộng. Nếu mỗi ô còn gọi FILTER, VLOOKUP hoặc INDIRECT lặp lại, thời gian tính toán có thể tăng đáng kể.

Các nguồn chi phí thường gặp:

| Nguồn chi phí | Ví dụ | Hệ quả |
|---|---|---|
| Vùng tham chiếu quá rộng | A:A, G:G trong nhiều công thức | Mỗi phép tính phải xử lý phạm vi lớn |
| Công thức lặp | 500 SUMIF cho 500 cửa hàng | Cùng dữ liệu bị quét nhiều lần |
| Hàm dễ tính lại | NOW, TODAY, RAND, INDIRECT | Kích hoạt tính toán lại khi workbook thay đổi |
| Mảng trung gian lớn | FILTER toàn cột trong nhiều ô | Tạo và xử lý nhiều kết quả trung gian |
| Nạp dữ liệu lặp | Nhiều IMPORTRANGE cho cùng nguồn | Tăng số lần gọi và độ trễ phụ thuộc nguồn |
| Định dạng quá rộng | Conditional formatting trên toàn cột | Tăng phạm vi cần đánh giá và hiển thị |
| Biểu đồ/vùng xác thực rộng | Chart dùng cả cột khi chỉ có 500 dòng | Quản lý nhiều ô không cần thiết |

Không phải mọi công thức toàn cột đều làm bảng tính chậm trong mọi workbook. Tác động phụ thuộc số công thức, kích thước dữ liệu, mức độ phụ thuộc, loại hàm, cấu hình tính toán và tải của dịch vụ. Vì vậy cần **đo trên workbook thực tế**, không tối ưu theo cảm giác.

## 2. Bộ dữ liệu thực hành và định nghĩa KPI

Tạo một sheet tên **Transactions** với các cột:

| Cột | Trường | Kiểu | Ý nghĩa |
|---|---|---|---|
| A | order_id | Text | Mã đơn |
| B | order_date | Date | Ngày đặt hàng |
| C | region | Text | Miền |
| D | channel | Text | Kênh bán |
| E | status | Text | Trạng thái |
| F | quantity | Number | Số lượng |
| G | amount_vnd | Number | Giá trị đơn, VND |

Nhập dữ liệu mẫu tại A1:G13:

| order_id | order_date | region | channel | status | quantity | amount_vnd |
|---|---|---|---|---|---:|---:|
| O001 | 03/01/2026 | Bắc | WEB | COMPLETED | 2 | 1.200.000 |
| O002 | 05/01/2026 | Nam | STORE | COMPLETED | 1 | 800.000 |
| O003 | 11/01/2026 | Bắc | WEB | CANCELLED | 1 | 400.000 |
| O004 | 02/02/2026 | Bắc | STORE | COMPLETED | 1 | 900.000 |
| O005 | 08/02/2026 | Nam | WEB | COMPLETED | 3 | 1.500.000 |
| O006 | 15/02/2026 | Bắc | WEB | COMPLETED | 1 | 700.000 |
| O007 | 01/03/2026 | Nam | MARKETPLACE | COMPLETED | 2 | 1.100.000 |
| O008 | 10/03/2026 | Bắc | WEB | COMPLETED | 2 | 1.300.000 |
| O009 | 17/03/2026 | Nam | STORE | PENDING | 1 | 500.000 |
| O010 | 20/03/2026 | Bắc | STORE | COMPLETED | 1 | 600.000 |
| O011 | 25/03/2026 | Nam | WEB | COMPLETED | 1 | 1.000.000 |
| O012 | 29/03/2026 | Bắc | MARKETPLACE | RETURNED | 1 | 300.000 |

**Quy ước dữ liệu:**

- Một dòng đại diện cho một đơn hàng; order_id duy nhất.
- order_date là ngày Excel/Sheets thật, không phải chuỗi ngày.
- amount_vnd là Number, đơn vị VND.
- Chỉ **COMPLETED** được tính vào giá trị đơn đủ điều kiện và số đơn đủ điều kiện.
- CANCELLED, PENDING và RETURNED vẫn nằm trong nguồn nhưng bị loại khỏi hai KPI trên.
- Ví dụ có dữ liệu đầy đủ trong kỳ 01/01/2026–31/03/2026.

### 2.1. Bộ số chuẩn

~~~text
Tổng số dòng = 12
COMPLETED = 9 đơn
CANCELLED = 1 đơn
PENDING = 1 đơn
RETURNED = 1 đơn

Tổng tiền mọi trạng thái = 10.300.000 VND
Giá trị đơn COMPLETED = 9.100.000 VND
Số đơn COMPLETED = 9
Tổng quantity của đơn COMPLETED = 14
~~~

Theo tháng:

| Tháng | Số đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| 01/2026 | 2 | 2.000.000 |
| 02/2026 | 3 | 3.100.000 |
| 03/2026 | 4 | 4.000.000 |
| **Tổng** | **9** | **9.100.000** |

Theo miền:

| Miền | Số đơn | Giá trị COMPLETED (VND) |
|---|---:|---:|
| Bắc | 5 | 4.700.000 |
| Nam | 4 | 4.400.000 |
| **Tổng** | **9** | **9.100.000** |

Theo kênh:

| Kênh | Số đơn | Giá trị COMPLETED (VND) |
|---|---:|---:|
| WEB | 5 | 5.700.000 |
| STORE | 3 | 2.300.000 |
| MARKETPLACE | 1 | 1.100.000 |
| **Tổng** | **9** | **9.100.000** |

Các số này là **đáp án đối soát**. Khi thay công thức hoặc giới hạn vùng, kết quả phải giữ nguyên.

## 3. Giới hạn vùng tham chiếu thay vì quét toàn cột

### 3.1. Công thức toàn cột

Giả sử trang Report có ngày đầu tháng ở A2. Công thức tổng hợp tháng 01:

~~~gs
=SUMIFS(
  Transactions!G:G,
  Transactions!E:E,"COMPLETED",
  Transactions!B:B,">="&A2,
  Transactions!B:B,"<"&EDATE(A2,1)
)
~~~

Công thức dễ viết và tự bao gồm các hàng được thêm mới. Nhưng mỗi tiêu chí tham chiếu cả cột, có thể chứa hơn một triệu hàng trong Google Sheets. Nếu công thức này xuất hiện ở nhiều tháng, nhiều cửa hàng và nhiều kênh, phạm vi cần xử lý tăng nhanh.

### 3.2. Giới hạn theo số hàng có kế hoạch

Nếu dự kiến tối đa 50.000 giao dịch, có thể dùng vùng từ hàng 2 đến hàng 50.001:

~~~gs
=SUMIFS(
  Transactions!$G$2:$G$50001,
  Transactions!$E$2:$E$50001,"COMPLETED",
  Transactions!$B$2:$B$50001,">="&$A2,
  Transactions!$B$2:$B$50001,"<"&EDATE($A2,1)
)
~~~

Các vùng sum_range và criteria_range có cùng kích thước. Trong ví dụ nhỏ chỉ có dữ liệu đến hàng 13; công thức thử nghiệm có thể dùng **$G$2:$G$13**, **$E$2:$E$13** và **$B$2:$B$13**. Khi đo hiệu năng với dữ liệu lớn, hãy dùng cùng một tập 50.000 dòng cho cả hai phương án.

### 3.3. Đếm số đơn theo cùng khoảng

~~~gs
=COUNTIFS(
  Transactions!$E$2:$E$50001,"COMPLETED",
  Transactions!$B$2:$B$50001,">="&$A2,
  Transactions!$B$2:$B$50001,"<"&EDATE($A2,1)
)
~~~

Dùng khoảng thời gian **đầu kỳ bao gồm, đầu kỳ sau loại trừ**. Ví dụ A2 là 01/01/2026 thì điều kiện lọc từ 01/01/2026 đến trước 01/02/2026.

Không dùng điều kiện nhỏ hơn hoặc bằng EOMONTH(A2,0) nếu cột ngày có thể chứa timestamp với giờ; điều kiện nhỏ hơn đầu tháng tiếp theo bao gồm mọi thời điểm trong ngày cuối tháng.

### 3.4. Giới hạn vùng phải đi kèm kiểm soát sức chứa

Tham chiếu cố định đến hàng 50.001 giúp giảm phạm vi tính toán, nhưng dữ liệu mới ở hàng 50.002 sẽ không được tính. Đây là rủi ro **bỏ sót dữ liệu** nếu không giám sát.

Tạo một vùng **Controls**:

| Ô | Ý nghĩa | Giá trị ví dụ |
|---|---|---:|
| B2 | Sức chứa tối đa của vùng | 50.000 |
| B3 | Ngưỡng cảnh báo | 45.000 |
| B4 | Số order_id hiện có | Công thức |
| B5 | Trạng thái sức chứa | Công thức |

Tại B4:

~~~gs
=COUNTIF(Transactions!$A$2:$A$50001,"<>")
~~~

Giả định order_id bắt buộc có giá trị và vùng nguồn không có công thức giả tạo chuỗi rỗng. Nếu nguồn có dòng trống xen kẽ, số lượng ID không cho biết vị trí dòng cuối; hãy dùng watermark/last-row do quy trình nạp dữ liệu cung cấp hoặc kiểm tra vùng cuối riêng.

Tại B5:

~~~gs
=IF(B4>=B3,"NEAR_CAPACITY","OK")
~~~

Có thể bổ sung kiểm tra ô cuối của vùng dự phòng để phát hiện dữ liệu tràn sức chứa. Khi gần ngưỡng, tăng giới hạn theo kế hoạch, cập nhật **tất cả công thức và vùng phụ thuộc**, rồi chạy lại đối soát.

**Không dùng một giới hạn nhỏ chỉ để bảng tính nhanh hơn nếu nó làm mất dữ liệu.** Tốc độ chỉ có ý nghĩa khi phạm vi dữ liệu vẫn đầy đủ.

### 3.5. Khi nào nên dùng vùng mở rộng?

Một vùng như Transactions!G2:G dễ bảo trì vì tự bao gồm hàng mới, nhưng vẫn kéo dài đến cuối cột. Nếu quy mô ổn định, vùng có giới hạn là lựa chọn dễ kiểm soát. Nếu dữ liệu tăng liên tục, hãy cân nhắc:

- Tạo bảng nạp dữ liệu có watermark/last-row được cập nhật cùng lúc.
- Dùng một query tổng hợp ở lớp trung gian thay vì nhiều công thức quét nguồn.
- Dùng Pivot table hoặc QUERY trên một vùng dữ liệu được quản lý.
- Chuyển dữ liệu lớn và quy trình refresh nặng sang nền tảng dữ liệu phù hợp.

Không có một kích thước vùng tối ưu cho mọi file. Chọn dựa trên lượng dữ liệu thực tế, tần suất cập nhật và kết quả benchmark.

## 4. Giảm công thức lặp bằng một phép tổng hợp dùng chung

### 4.1. Vấn đề: một công thức cho từng cửa hàng

Giả sử báo cáo cần tính cho 300 giá trị phân nhóm ở Report!A2:A301. Trong bộ dữ liệu minh họa, A2 là tên miền và cột C của Transactions là region; với báo cáo cửa hàng, hãy thay cột tiêu chí bằng store_id tương ứng trong nguồn thực tế. Công thức tại B2:

~~~gs
=SUMIFS(
  Transactions!$G$2:$G$50001,
  Transactions!$E$2:$E$50001,"COMPLETED",
  Transactions!$C$2:$C$50001,A2
)
~~~

Sao chép xuống 300 hàng. Cách này dễ hiểu, nhưng mỗi cửa hàng lại thực hiện một phép tổng hợp trên cùng bảng nguồn.

Với 10 cửa hàng, chi phí có thể chấp nhận. Với hàng trăm hoặc hàng nghìn nhóm và nhiều thước đo, nên cân nhắc tổng hợp một lần.

### 4.2. QUERY tổng hợp theo miền

~~~gs
=QUERY(
  Transactions!A1:G50001,
  "select C, sum(G) where E = 'COMPLETED' group by C label C 'region', sum(G) 'completed_amount'",
  1
)
~~~

Công thức tạo một dòng cho mỗi region ở cột C (trong ví dụ là miền) và tổng giá trị đơn COMPLETED.

### 4.3. QUERY tổng hợp theo miền và kênh

Với cấu trúc A:G ở trên:

~~~gs
=QUERY(
  Transactions!A1:G50001,
  "select C, D, sum(G) where E = 'COMPLETED' group by C, D order by C, D label sum(G) 'completed_amount'",
  1
)
~~~

Kết quả là một bảng miền × kênh. Các nhóm không có giao dịch hợp lệ sẽ không xuất hiện trong QUERY. Nếu báo cáo cần đủ mọi tổ hợp, hãy nối kết quả với danh mục chiều hoặc lịch nhóm đầy đủ và xử lý số 0 theo trạng thái completeness.

### 4.4. Tổng hợp theo tháng bằng cột month_start

Tạo cột H có tiêu đề **month_start**. Tại H2:

~~~gs
=ARRAYFORMULA(
  IF(
    B2:B50001="",
    "",
    DATE(YEAR(B2:B50001),MONTH(B2:B50001),1)
  )
)
~~~

Cột H tạo ngày đầu tháng cho từng giao dịch. Nếu dữ liệu ngày là Text hoặc có timestamp theo múi giờ chưa chuẩn hóa, cần xử lý trước khi dùng YEAR/MONTH.

Đặt công thức một lần tại H2 và giữ vùng H3:H50001 trống để kết quả mảng tràn xuống. Nếu có dữ liệu khác chặn vùng kết quả, Sheets có thể báo lỗi mở rộng mảng.

Tại một vùng báo cáo trống:

~~~gs
=QUERY(
  Transactions!A1:H50001,
  "select H, sum(G), count(A) where E = 'COMPLETED' group by H order by H label H 'month_start', sum(G) 'completed_amount', count(A) 'completed_orders'",
  1
)
~~~

Với dữ liệu mẫu, kết quả:

| month_start | completed_amount | completed_orders |
|---|---:|---:|
| 01/01/2026 | 2.000.000 | 2 |
| 01/02/2026 | 3.100.000 | 3 |
| 01/03/2026 | 4.000.000 | 4 |

**QUERY chỉ trả những tháng có giao dịch COMPLETED.** Nếu cần hiển thị tháng 0, hãy tạo calendar đầy đủ rồi tra kết quả tổng hợp vào calendar; không kết luận tháng bị thiếu là 0 nếu nguồn chưa tải đủ.

### 4.5. Khi nào dùng SUMIFS, khi nào dùng QUERY/Pivot table?

| Nhu cầu | Cách phù hợp |
|---|---|
| Một vài KPI với số điều kiện rõ | SUMIFS / COUNTIFS |
| Một bảng theo tháng, miền, kênh có nhiều nhóm | QUERY hoặc Pivot table |
| Nhiều ô cần dùng cùng một kết quả tổng hợp | Tạo một bảng summary dùng chung |
| Cần giữ đủ nhóm kể cả nhóm 0 | Calendar/danh mục chiều + tra cứu summary |
| Dữ liệu lớn, quy trình nạp và biến đổi phức tạp | Power Query, Data Model hoặc kho BI phù hợp |

Không thay mọi SUMIFS bằng QUERY theo phong trào. Hãy giữ công thức đơn giản khi số lượng KPI ít và đo xem việc tổng hợp chung có cải thiện tốc độ, khả năng đọc và bảo trì hay không.

## 5. Dùng LET để tránh lặp biểu thức trong cùng công thức

**LET** cho phép đặt tên các giá trị trung gian và dùng lại chúng trong phần biểu thức cuối. Nó giúp công thức rõ hơn, và tránh tính lại một biểu thức lặp lại bên trong cùng công thức.

Ví dụ, công thức tính giá trị COMPLETED theo tháng:

~~~gs
=LET(
  dates,Transactions!$B$2:$B$50001,
  statuses,Transactions!$E$2:$E$50001,
  amounts,Transactions!$G$2:$G$50001,
  month_start,$A2,
  SUMIFS(
    amounts,
    statuses,"COMPLETED",
    dates,">="&month_start,
    dates,"<"&EDATE(month_start,1)
  )
)
~~~

Tên trong LET giúp người đọc biết rõ mỗi vùng đại diện cho điều gì. Nếu cùng một biểu thức phức tạp được gọi nhiều lần trong một công thức, gán nó vào một tên trung gian có thể giảm việc tính lặp.

**Giới hạn:** LET không tự chia sẻ kết quả cho các ô công thức khác. Nếu 300 ô cùng gọi một SUMIFS, mỗi ô vẫn là một công thức riêng. Để nhiều ô cùng dùng một kết quả, hãy tạo bảng tổng hợp chung, vùng helper hoặc Pivot table.

## 6. Giảm lặp bằng cột trợ giúp có kiểm soát

### 6.1. Khi nào nên tạo helper column?

Nếu nhiều báo cáo đều cần cùng một quy tắc, ví dụ ngày đầu tháng hoặc trạng thái đủ điều kiện, có thể tạo cột trợ giúp:

- month_start: ngày đầu tháng của order_date.
- is_completed: TRUE nếu status = COMPLETED.
- normalized_region: mã miền sau khi chuẩn hóa theo quy tắc đã duyệt.

Một cột trợ giúp được tính một lần rồi dùng lại có thể giúp các công thức phía sau đơn giản hơn.

### 6.2. Cột is_completed

Tại I1 đặt **is_completed**; I2:

~~~gs
=ARRAYFORMULA(IF(A2:A50001="","",E2:E50001="COMPLETED"))
~~~

Giữ vùng I3:I50001 trống cho kết quả mảng. Không sao chép cùng công thức xuống từng hàng khi đã dùng ARRAYFORMULA ở I2.

Sau đó đếm đơn:

~~~gs
=COUNTIF(Transactions!$I$2:$I$50001,TRUE)
~~~

Hoặc tổng giá trị:

~~~gs
=SUMIF(Transactions!$I$2:$I$50001,TRUE,Transactions!$G$2:$G$50001)
~~~

### 6.3. Helper column không miễn phí

ARRAYFORMULA vẫn phải xử lý toàn bộ vùng đã khai báo. Nếu tạo 20 cột trợ giúp không dùng tới, workbook có thể chậm hơn. Chỉ tạo cột khi:

- Quy tắc được dùng nhiều lần.
- Kết quả có thể tái sử dụng.
- Người bảo trì hiểu ý nghĩa.
- Vùng được giới hạn phù hợp.
- Có kiểm tra đầu ra sau khi thay đổi logic.

Không nhân bản cùng một phép tính ở nhiều sheet dưới tên cột khác nhau.

## 7. Kiểm soát các hàm dễ kích hoạt tính toán lại

### 7.1. Hàm thời gian và ngẫu nhiên

Các hàm như:

- NOW()
- TODAY()
- RAND()
- RANDBETWEEN()

có thể thay đổi theo lần tính toán lại hoặc theo thời gian. Nếu đặt chúng trong nhiều hàng hoặc nhiều công thức phụ thuộc, một thay đổi nhỏ có thể làm nhiều kết quả cập nhật.

Ví dụ, không cần thiết phải dùng TODAY() ở hàng nghìn ô nếu tất cả chỉ cần cùng một ngày chốt. Có thể đặt một ô **ReportDate** duy nhất ở Controls rồi tham chiếu tới ô đó. Khi kỳ báo cáo đã chốt, lưu ngày chốt cố định theo quy trình thay vì để nó tự đổi khi mở file.

### 7.2. Hàm tham chiếu gián tiếp

**INDIRECT** và **OFFSET** có thể khiến tính toán khó tối ưu hơn trong nhiều workbook, đặc biệt khi được dùng lặp lại hoặc tham chiếu vùng rộng.

Ví dụ:

~~~gs
=SUM(INDIRECT("Transactions!G2:G50001"))
~~~

Nếu tên sheet hoặc địa chỉ không cần thay đổi động, dùng tham chiếu trực tiếp:

~~~gs
=SUM(Transactions!G2:G50001)
~~~

Tham chiếu trực tiếp dễ kiểm tra và thường ít phức tạp hơn. Nếu thật sự cần chọn sheet/range theo tham số, hãy giới hạn nơi sử dụng và benchmark trước.

### 7.3. Không dùng hàm volatile để thay một tham chiếu cố định

Ví dụ tạo số thứ tự bằng RAND hoặc OFFSET khi có thể dùng SEQUENCE hoặc một cột mã cố định sẽ tạo thêm biến động không cần thiết. Hãy chọn hàm theo mục tiêu nghiệp vụ, không chỉ vì công thức ngắn hơn.

### 7.4. Cài đặt Calculation

Trong **File → Settings → Calculation**, Google Sheets có các tùy chọn tần suất tính toán lại cho một số hàm phụ thuộc thời gian hoặc ngẫu nhiên. Chỉ thay đổi khi hiểu ảnh hưởng tới độ mới của báo cáo.

Đặt khoảng tính toán lại dài hơn có thể làm bảng tính trông nhanh hơn nhưng cũng có thể khiến số liệu hiển thị **cũ hơn**. Không dùng thiết lập này để che công thức kém hiệu quả trong báo cáo cần cập nhật kịp thời.

## 8. Giảm số lần nạp dữ liệu bên ngoài

### 8.1. Tránh nhiều IMPORTRANGE cùng lấy một nguồn

Một workbook có thể chứa nhiều công thức như:

~~~gs
=IMPORTRANGE("spreadsheet_url","Raw!A:G")
~~~

được lặp ở nhiều sheet hoặc nhiều vùng. Mỗi lần gọi có thể tạo thêm yêu cầu nạp và phụ thuộc vào workbook nguồn, quyền truy cập và trạng thái dịch vụ.

Cách tổ chức dễ kiểm soát:

1. Tạo một sheet **Imported_Raw**.
2. Đặt một công thức IMPORTRANGE ở một vùng cố định.
3. Dùng các sheet khác tham chiếu tới vùng đã nạp.
4. Giữ rõ trạng thái cập nhật và thông báo lỗi nguồn.
5. Không lặp lại IMPORTRANGE cho cùng dữ liệu ở từng KPI.

Ví dụ:

~~~gs
=IMPORTRANGE(Controls!B2,"Transactions!A:G")
~~~

Sau khi cho phép kết nối lần đầu, dùng Imported_Raw làm nguồn cho các công thức nội bộ. Cần kiểm tra quyền truy cập và tình trạng nguồn; không coi vùng trống do lỗi kết nối là dữ liệu 0.

### 8.2. Không đặt IMPORTRANGE trong mỗi ô tra cứu

Mẫu kém hiệu quả:

~~~gs
=VLOOKUP(A2,IMPORTRANGE(url,"Stores!A:B"),2,FALSE)
~~~

nếu được sao chép xuống hàng trăm dòng. Cùng một nguồn được yêu cầu lặp lại nhiều lần.

Nên nạp danh mục một lần vào sheet staging, sau đó tra cứu từ vùng nội bộ:

~~~gs
=VLOOKUP(A2,Imported_Stores!$A$2:$B$5000,2,FALSE)
~~~

Hoặc dùng XLOOKUP nếu phù hợp với workbook. Vẫn phải xử lý mã không tìm thấy và khóa trùng.

### 8.3. QUERY không thay thế kiểm tra chất lượng nguồn

QUERY có thể bỏ qua một số giá trị không cùng kiểu dữ liệu trong một cột hoặc suy luận kiểu theo dữ liệu. Trước khi tổng hợp, chuẩn hóa ngày, tiền và mã. Không cho rằng kết quả QUERY hợp lệ chỉ vì công thức không báo lỗi.

## 9. Giới hạn phạm vi của định dạng, xác thực và biểu đồ

Tính toán không chỉ đến từ công thức. Các vùng hiển thị và quy tắc định dạng cũng có thể làm workbook nặng hơn.

### 9.1. Conditional formatting

Không cần áp quy tắc cho cả cột A:Z nếu chỉ có dữ liệu từ hàng 2 đến 50.001.

Ưu tiên phạm vi:

~~~text
Transactions!A2:G50001
~~~

Tránh tạo hàng chục quy tắc chồng lên cùng vùng nếu một vài quy tắc đơn giản đủ để nhận diện lỗi. Công thức tùy chỉnh trong conditional formatting cũng nên tham chiếu có giới hạn và có điểm bắt đầu đúng.

### 9.2. Data validation

Nếu danh sách cửa hàng chỉ có 200 mã, vùng dropdown nên trỏ tới danh sách danh mục đã quản lý. Không cần áp quy tắc phức tạp lên hàng triệu ô khi chỉ người dùng nhập liệu ở một vùng cụ thể.

### 9.3. Biểu đồ

- Chỉ đưa vào biểu đồ vùng đã tổng hợp, không quét toàn bộ cột nguồn nếu không cần.
- Tránh tạo nhiều biểu đồ cùng tính một phép tổng hợp khác nhau.
- Dùng bảng Summary dùng chung cho nhiều chart.
- Giảm số chuỗi và số điểm không cần thiết.
- Kiểm tra chart sau khi thay đổi phạm vi dữ liệu để không bỏ sót hàng mới.

### 9.4. Không xóa kiểm soát chỉ để tăng tốc

Conditional formatting dùng để cảnh báo dữ liệu bất thường có thể là kiểm soát quan trọng. Trước khi bỏ hoặc giới hạn quy tắc, xác nhận rằng người vận hành vẫn phát hiện được lỗi qua một cách khác. Tối ưu phải giữ được **khả năng phát hiện và truy vết**.

## 10. Tối ưu công thức mảng và vùng trung gian

### 10.1. Giới hạn ARRAYFORMULA

Ví dụ:

~~~gs
=ARRAYFORMULA(IF(A2:A="","",B2:B*C2:C))
~~~

có thể tính cho toàn cột. Nếu chỉ cần tối đa 50.000 dòng, dùng:

~~~gs
=ARRAYFORMULA(IF(A2:A50001="","",B2:B50001*C2:C50001))
~~~

Cách thứ hai giới hạn số ô xử lý, nhưng cần cơ chế cảnh báo khi dữ liệu vượt giới hạn.

### 10.2. Tránh FILTER toàn cột trong nhiều ô

Nếu 100 ô đều gọi FILTER trên A:A hoặc G:G với các điều kiện khác nhau, workbook có thể phải tạo nhiều mảng trung gian lớn. Cân nhắc:

- Tạo một bảng lọc dùng chung nếu nhiều phép tính cần cùng tập con.
- Dùng QUERY để tổng hợp theo nhóm.
- Dùng Pivot table cho phân tích tương tác.
- Giới hạn vùng dữ liệu theo sức chứa.
- Dùng helper column cho điều kiện dùng lặp lại.

### 10.3. Một công thức mảng lớn không luôn nhanh hơn nhiều công thức nhỏ

ARRAYFORMULA, MAP, BYROW và QUERY có thể giảm số ô chứa công thức hoặc giảm lặp logic, nhưng vẫn phải xử lý dữ liệu. Nếu một công thức mảng tạo ra nhiều mảng trung gian trên 500.000 dòng, nó vẫn có thể chậm.

So sánh các phương án trên cùng dữ liệu và kết quả. Chọn phương án **dễ hiểu, đúng và đủ nhanh**, không chỉ phương án có ít công thức nhất.

## 11. Tạo vùng tổng hợp dùng chung cho báo cáo

Một thiết kế tốt là tách dữ liệu thô, vùng tính và trang trình bày:

~~~text
Transactions
  Dữ liệu nguồn đã nạp, có giới hạn và kiểm tra

Controls
  Ngày chốt, số dòng, giới hạn, trạng thái refresh

Summary
  QUERY / Pivot table / các measure tổng hợp

Report
  KPI, biểu đồ, bộ lọc và chú giải

Exceptions
  Khóa thiếu, trạng thái lạ, dữ liệu sai kiểu
~~~

### 11.1. Ví dụ công thức summary theo miền

Đặt công thức ở Summary!A1:

~~~gs
=QUERY(
  Transactions!A1:G50001,
  "select C, sum(G), count(A) where E = 'COMPLETED' group by C label C 'region', sum(G) 'completed_amount', count(A) 'completed_orders'",
  1
)
~~~

Bảng kết quả có hai miền Bắc/Nam với tổng lần lượt **4.700.000/4.400.000 VND** và **5/4 đơn**.

### 11.2. Báo cáo lấy từ Summary

Các thẻ KPI hoặc chart nên dùng bảng Summary nếu cùng một logic phân nhóm được dùng nhiều nơi. Tránh để mỗi biểu đồ tính lại một QUERY/SUMIFS độc lập trên dữ liệu thô.

Nếu cần bộ lọc động, có thể dùng Pivot table/Slicer hoặc một số công thức trên vùng Summary nhỏ. Giữ rõ nơi chứa **định nghĩa KPI chính thức** để các báo cáo không vô tình tính khác nhau.

### 11.3. Bảng tổng hợp phải có mốc cập nhật

Nếu Summary được tạo từ nguồn ngoài hoặc công thức import, hiển thị:

- Thời điểm nguồn cập nhật.
- Thời điểm refresh gần nhất.
- Kỳ đã chốt tới ngày nào.
- Trạng thái tải dữ liệu.
- Phiên bản quy tắc KPI.

Tốc độ tốt nhưng dữ liệu cũ không phải một cải tiến có ích cho người ra quyết định.

## 12. Đo tốc độ bảng tính bằng phép thử có kiểm soát

Không nên chỉ nói “file có vẻ nhanh hơn”. Cần một phép thử có thể lặp lại.

### 12.1. Xác định điều cần đo

Một phép thử nên nêu rõ:

- Kích thước dữ liệu: ví dụ 5.000, 20.000 và 50.000 dòng.
- Công thức/thiết kế đang so sánh.
- Kết quả kỳ vọng.
- Điều kiện chạy: cùng workbook, cùng dữ liệu, cùng số KPI.
- Số lần chạy.
- Cách tổng hợp thời gian.

Có thể so sánh:

| Phương án | Thiết kế |
|---|---|
| A | SUMIFS tham chiếu toàn cột |
| B | SUMIFS tham chiếu 50.000 dòng |
| C | QUERY tổng hợp một lần theo nhóm |
| D | Summary dùng chung cho nhiều KPI/chart |

### 12.2. Dùng cùng dữ liệu và kiểm tra kết quả trước

Trước khi đo tốc độ, xác nhận mọi phương án trả về cùng số liệu. Với bộ mẫu, tổng COMPLETED phải là **9.100.000 VND**, 9 đơn.

Nếu phương án B nhanh hơn vì chỉ đọc 40.000 trong khi phương án A đọc 50.000 dòng, đó không phải phép so sánh công bằng. Nếu phương án C nhanh hơn nhưng bỏ các nhóm 0 cần hiển thị, nó chưa đáp ứng cùng yêu cầu báo cáo.

### 12.3. Thử theo các kích thước dữ liệu

Có thể tạo ba bản sao của cùng một tập dữ liệu để đo:

- 5.000 dòng.
- 20.000 dòng.
- 50.000 dòng.

Không dùng các bản ghi nhân bản để suy ra kết quả nghiệp vụ thực; chúng chỉ phục vụ benchmark hiệu năng. Khi kiểm tra tính đúng, dùng dữ liệu chuẩn và kết quả đối soát riêng.

### 12.4. Chạy nhiều lần và lấy trung vị

Thời gian có thể dao động do tải trình duyệt, mạng, dịch vụ Sheets, cache và các tiến trình khác. Thực hiện:

1. Chạy một hoặc hai lượt làm nóng, không ghi vào kết quả chính.
2. Chạy ít nhất 5–7 lượt cho mỗi phương án.
3. Ghi thời gian từng lượt.
4. Dùng **trung vị (median)** để so sánh chính.
5. Ghi cả số liệu bất thường và trạng thái workbook.

Không chọn riêng lượt nhanh nhất để kết luận. Không so một lần chạy lúc file rảnh với một lần chạy lúc nhiều người đang chỉnh sửa.

## 13. Đo end-to-end bằng Apps Script (tùy chọn)

Google Sheets không cung cấp một bộ đo thời gian công thức độc lập cho mọi ô ngay trong giao diện. Có thể dùng Apps Script để đo gần đúng thời gian từ lúc ghi giá trị đầu vào, yêu cầu áp dụng thay đổi, đến khi đọc kết quả phụ thuộc.

### 13.1. Chuẩn bị sheet Benchmark

Tạo sheet **Benchmark**:

| Ô | Nội dung |
|---|---|
| B1 | Giá trị điều kiện, ví dụ Bắc/Nam |
| B2 | Công thức SUMIFS đang cần benchmark |

Ví dụ tại B2, với dữ liệu lớn ở Transactions:

~~~gs
=SUMIFS(
  Transactions!$G$2:$G$50001,
  Transactions!$E$2:$E$50001,"COMPLETED",
  Transactions!$C$2:$C$50001,$B$1
)
~~~

Đổi B1 giữa **Bắc** và **Nam** sẽ khiến kết quả phụ thuộc phải được tính lại. Xác nhận B2 trả số hợp lý trước khi chạy script. Script mẫu đọc một ô kết quả; nếu benchmark một QUERY trả về nhiều hàng, hãy tạo một ô tổng hợp đơn trong B2 hoặc sửa script để đọc cùng một vùng kết quả ở mọi lượt.

### 13.2. Script đo bảy lượt

Mở **Extensions → Apps Script**, tạo hàm:

~~~javascript
function benchmarkFormulaRecalc() {
  const ss = SpreadsheetApp.getActive();
  const sheet = ss.getSheetByName("Benchmark");
  if (!sheet) {
    throw new Error("Không tìm thấy sheet Benchmark.");
  }

  const trigger = sheet.getRange("B1");
  const output = sheet.getRange("B2");
  const samples = [];

  // Warm-up: không tính vào kết quả benchmark.
  for (let i = 0; i < 2; i++) {
    trigger.setValue(i % 2 === 0 ? "Bắc" : "Nam");
    SpreadsheetApp.flush();
    output.getValue();
  }

  // Đo bảy lượt với cùng một công thức và cùng vùng dữ liệu.
  for (let i = 0; i < 7; i++) {
    const valueToSet = i % 2 === 0 ? "Bắc" : "Nam";
    const start = Date.now();

    trigger.setValue(valueToSet);
    SpreadsheetApp.flush();
    const result = output.getValue();

    const elapsedMs = Date.now() - start;
    samples.push({
      iteration: i + 1,
      condition: valueToSet,
      result: result,
      elapsed_ms: elapsedMs
    });
  }

  const sorted = samples
    .map(item => item.elapsed_ms)
    .sort((a, b) => a - b);
  const medianMs = sorted[Math.floor(sorted.length / 2)];

  Logger.log(JSON.stringify({
    samples: samples,
    median_ms: medianMs
  }));
}
~~~

Chạy hàm trong Apps Script, cấp quyền nếu Google yêu cầu và xem kết quả trong **Execution log**.

### 13.3. Đọc kết quả đúng cách

Script đo một chuỗi thao tác end-to-end:

- Ghi giá trị điều kiện vào B1.
- Gọi SpreadsheetApp.flush() để áp dụng thay đổi đang chờ.
- Đọc kết quả B2.
- Tính thời gian đã trôi qua.

Đây **không phải phép đo thuần thời gian của bộ máy công thức**. Nó còn bao gồm chi phí gọi dịch vụ Apps Script, thực thi, đồng bộ và tải hệ thống. Dùng script để so sánh các phương án trong điều kiện tương tự, không coi số mili giây là cam kết hiệu năng của Google Sheets.

Khi so sánh A và B:

1. Chạy script với công thức A ở B2.
2. Ghi lại bảy kết quả và trung vị.
3. Thay B2 bằng công thức B tương đương.
4. Chạy lại trong cùng workbook và điều kiện.
5. Kiểm tra hai kết quả KPI giống nhau.
6. So sánh trung vị, độ phân tán và mức ổn định.

Nếu công thức không phụ thuộc B1, thay đổi B1 sẽ không kích hoạt đúng phép thử. Hãy đảm bảo ô trigger thật sự nằm trong chuỗi phụ thuộc.

## 14. Đọc kết quả benchmark và quyết định tối ưu

Ví dụ bảng kết quả minh họa (số liệu giả định, không phải kết quả đo từ workbook của bạn):

| Phương án | Median (ms) | Kết quả KPI | Đánh giá |
|---|---:|---|---|
| A: toàn cột | 1.250 | 9.100.000 | Đúng, chậm hơn |
| B: giới hạn 50.000 | 410 | 9.100.000 | Đúng, nhanh hơn |
| C: QUERY summary | 290 | 9.100.000 | Đúng, nhanh nhất trong ví dụ |

Các số thời gian chỉ minh họa cách trình bày. Tốc độ thực tế thay đổi theo kích thước dữ liệu, số công thức, tải dịch vụ và môi trường.

### 14.1. Tính phần trăm cải thiện

Nếu A có trung vị 1.250 ms và B là 410 ms:

~~~text
Cải thiện = (1.250 - 410) / 1.250 × 100%
          = 67,2%
~~~

Phải ghi rõ phương án nào là baseline, số lần chạy và công thức đang được đo.

### 14.2. Cân bằng tốc độ với khả năng bảo trì

Một công thức QUERY duy nhất có thể nhanh nhưng khó đọc nếu truy vấn rất phức tạp. Nhiều helper column có thể dễ kiểm tra nhưng làm tăng số cột tính toán. Một vùng cố định có thể nhanh nhưng cần cảnh báo sức chứa.

Chọn phương án đáp ứng:

- Kết quả nghiệp vụ chính xác.
- Đủ dữ liệu và không bỏ hàng mới.
- Tốc độ đáp ứng nhu cầu người dùng.
- Dễ đọc, dễ bàn giao.
- Có kiểm soát lỗi và mốc cập nhật.
- Không phụ thuộc vào một người hiểu công thức phức tạp.

### 14.3. Không đặt mục tiêu thời gian tùy tiện

Không có một ngưỡng “dưới 1 giây là tốt” áp dụng cho mọi workbook. Dashboard mở cho vài người dùng nội bộ có yêu cầu khác với file nhập liệu nhiều cộng tác viên. Hãy đặt SLA theo trải nghiệm và tác vụ thực tế, ví dụ thời gian mở báo cáo, thời gian đổi bộ lọc và thời gian refresh.

## 15. Các lỗi thường gặp khi tối ưu

### 15.1. Giới hạn vùng nhưng quên mở rộng

Công thức chỉ đọc đến hàng 50.001 trong khi dữ liệu đã tới 51.000 sẽ bỏ sót 999 dòng. Luôn có cảnh báo gần sức chứa và kiểm tra hàng vượt giới hạn.

### 15.2. Giảm công thức bằng cách xóa kiểm tra

Xóa conditional formatting hoặc kiểm tra khóa có thể làm workbook nhanh hơn nhưng tăng rủi ro phát hành số liệu sai. Giữ các kiểm soát quan trọng bằng một cách ít tốn tài nguyên hơn.

### 15.3. Dùng QUERY trên cột kiểu dữ liệu lẫn lộn

QUERY có thể diễn giải dữ liệu không đồng nhất theo kiểu cột và bỏ qua giá trị khác kiểu. Chuẩn hóa trước, rồi đối soát tổng và số dòng.

### 15.4. Dùng ARRAYFORMULA cho toàn bộ cột dù không cần

Một công thức mảng vẫn phải xử lý mọi hàng trong vùng. Giới hạn theo sức chứa, hoặc dùng query tổng hợp phù hợp.

### 15.5. Dùng LET nhưng vẫn lặp công thức ở nhiều ô

LET chỉ chia sẻ tên trong **một công thức**. Muốn dùng chung kết quả giữa nhiều KPI, hãy tạo Summary hoặc vùng helper.

### 15.6. Dùng IMPORTRANGE nhiều lần

Nạp cùng dữ liệu ngoài ở nhiều công thức làm tăng độ trễ và khó truy vết lỗi quyền truy cập. Nạp một lần vào Imported_Raw rồi tham chiếu nội bộ.

### 15.7. So sánh benchmark không cùng điều kiện

Khác số dòng, khác bộ lọc, khác trạng thái cache hoặc số lượng biểu đồ sẽ làm phép so sánh thiếu công bằng. Giữ nguyên điều kiện và ghi lại cách đo.

### 15.8. Chọn lượt nhanh nhất

Một lượt có thể nhanh do cache hoặc tải dịch vụ thấp. Dùng nhiều lượt, bỏ warm-up và so trung vị.

### 15.9. Tối ưu nhưng đổi định nghĩa KPI

Ví dụ công thức mới bỏ điều kiện COMPLETED hoặc đổi ngày giao dịch thành ngày nạp nguồn. Công thức nhanh hơn nhưng kết quả không còn tương đương. So sánh kết quả theo bộ test chuẩn trước khi thay thế.

### 15.10. Coi một con số tổng khớp là đủ

Hai phương án có thể cùng tổng nhưng phân nhóm khác. Kiểm tra cả tổng, số đơn, theo tháng, miền, kênh và những trường hợp biên.

## 16. Quy trình tối ưu lặp lại sau mỗi lần mở rộng dữ liệu

Một quy trình vận hành có thể gồm:

1. **Ghi baseline:** Kích thước dữ liệu, số công thức, thời gian mở/refresh/đổi bộ lọc.
2. **Xác định nút thắt:** Vùng tham chiếu, công thức lặp, hàm volatile, import ngoài, định dạng hoặc biểu đồ.
3. **Đưa ra một thay đổi:** Ví dụ chuyển toàn cột sang vùng 50.000 dòng hoặc thay 300 SUMIF bằng một QUERY.
4. **Kiểm tra tính đúng:** So với kết quả chuẩn và đối soát theo nhóm.
5. **Benchmark:** Chạy warm-up, nhiều lượt và lấy median.
6. **Kiểm tra sức chứa:** Bảo đảm không bỏ dữ liệu mới và có cảnh báo.
7. **Kiểm tra trải nghiệm:** Mở file, đổi bộ lọc, refresh và xuất báo cáo.
8. **Ghi quyết định:** Công thức cũ/mới, lợi ích, tác động, người duyệt và ngày thay đổi.
9. **Theo dõi sau triển khai:** Đo lại khi số dòng hoặc số người cộng tác tăng.

Không thay nhiều yếu tố cùng lúc nếu chưa có baseline; khi tốc độ thay đổi, sẽ khó biết nguyên nhân nào tạo ra khác biệt.

## 17. Bài tập thực hành

Dùng dữ liệu 12 đơn ở mục 2. Nếu bài yêu cầu benchmark quy mô lớn, tạo bản sao dữ liệu phục vụ thử tải riêng; không coi bản sao giao dịch là số liệu kinh doanh thật.

### Bài 1 — Nhận diện phạm vi tham chiếu

1. Vì sao Transactions!G:G có thể tốn tài nguyên hơn Transactions!$G$2:$G$50001?
2. Viết SUMIFS tính giá trị COMPLETED tháng 02/2026 bằng vùng giới hạn.
3. Nếu dữ liệu tăng đến hàng 50.200, điều gì xảy ra với công thức chỉ đọc đến 50.001?
4. Nêu một cách kiểm soát sức chứa.

### Bài 2 — Tổng hợp một lần

1. Viết QUERY tính giá trị COMPLETED theo miền.
2. Kết quả Bắc và Nam là bao nhiêu?
3. Khi nào nên dùng Pivot table thay vì nhiều SUMIFS?
4. Vì sao QUERY không tự hiển thị tháng không có giao dịch?

### Bài 3 — LET và helper column

1. Viết LET đặt tên cho dates, statuses, amounts và month_start để tính SUMIFS theo tháng.
2. LET có tự chia sẻ kết quả cho 200 ô công thức khác không?
3. Nêu một helper column có thể dùng chung.
4. Vì sao không nên tạo nhiều ARRAYFORMULA không cần thiết?

### Bài 4 — Hàm dễ tính lại và dữ liệu ngoài

1. Kể tên bốn hàm thời gian/ngẫu nhiên có thể làm workbook tính lại.
2. Vì sao nhiều IMPORTRANGE cho cùng nguồn có thể gây chậm?
3. Đề xuất cách nạp một lần rồi dùng lại.
4. Vì sao không nên đổi Calculation sang tần suất dài hơn chỉ để che chậm?

### Bài 5 — Thiết kế benchmark

Một workbook có hai phương án:
- A: 300 công thức SUMIF dùng tham chiếu toàn cột.
- B: một QUERY tạo bảng tổng hợp dùng chung.

Hãy mô tả cách đảm bảo phép so sánh công bằng, các kết quả phải đối chiếu và cách tổng hợp thời gian.

### Bài 6 — Đọc kết quả đo

Giả sử bảy lượt đo phương án A là:

~~~text
1180, 1240, 1310, 1190, 1250, 3000, 1220 ms
~~~

Bảy lượt đo phương án B là:

~~~text
430, 390, 410, 420, 405, 900, 415 ms
~~~

1. Tính trung vị mỗi phương án.
2. Phương án B giảm bao nhiêu phần trăm so với A?
3. Vì sao không lấy 3000 ms hoặc 900 ms làm thời gian đại diện?
4. Cần kiểm tra điều gì trước khi kết luận B tốt hơn?

### Bài 7 — Giới hạn phạm vi giao diện

Một sheet có 20 quy tắc conditional formatting trên toàn cột A:Z, 15 biểu đồ dùng cả cột và 8 công thức IMPORTRANGE trùng nguồn.

Đề xuất ba thay đổi có thể giảm công việc tính toán hoặc hiển thị nhưng vẫn giữ các kiểm soát cần thiết.

### Bài 8 — Chọn phương án cho báo cáo thật

Một dashboard có 30 KPI, 500 nhóm cửa hàng và 50.000 giao dịch. Người dùng đổi bộ lọc nhiều lần mỗi ngày.

1. Bạn sẽ giữ KPI nào dùng SUMIFS trực tiếp?
2. Phần nào nên chuyển sang Summary/QUERY/Pivot table?
3. Khi giới hạn vùng đến 100.000 dòng, cần thêm kiểm soát gì?
4. Nêu tiêu chí quyết định có nên chuyển phần xử lý sang kho BI.

## 18. Gợi ý tự đối chiếu

### Bài 1

Công thức tháng 02:

~~~gs
=SUMIFS(
  Transactions!$G$2:$G$50001,
  Transactions!$E$2:$E$50001,"COMPLETED",
  Transactions!$B$2:$B$50001,">="&DATE(2026,2,1),
  Transactions!$B$2:$B$50001,"<"&DATE(2026,3,1)
)
~~~

Kết quả **3.100.000 VND**. Dữ liệu sau hàng 50.001 bị bỏ khỏi công thức. Cần cảnh báo gần sức chứa, tăng vùng có kiểm soát hoặc dùng quy trình nạp/tổng hợp có watermark.

### Bài 2

~~~gs
=QUERY(
  Transactions!A1:G50001,
  "select C, sum(G) where E = 'COMPLETED' group by C label sum(G) 'completed_amount'",
  1
)
~~~

Bắc **4.700.000 VND**, Nam **4.400.000 VND**. Pivot table phù hợp khi người dùng cần kéo thả nhiều chiều và tương tác; QUERY phù hợp khi cần bảng tổng hợp bằng công thức. QUERY chỉ trả nhóm có giao dịch phù hợp, nên cần calendar/danh mục đầy đủ nếu muốn thấy nhóm 0.

### Bài 3

~~~gs
=LET(
  dates,Transactions!$B$2:$B$50001,
  statuses,Transactions!$E$2:$E$50001,
  amounts,Transactions!$G$2:$G$50001,
  month_start,$A2,
  SUMIFS(
    amounts,
    statuses,"COMPLETED",
    dates,">="&month_start,
    dates,"<"&EDATE(month_start,1)
  )
)
~~~

LET chỉ đặt tên trong công thức đó, không chia sẻ giữa 200 ô. Helper column month_start hoặc một Summary dùng chung có thể được nhiều báo cáo tái sử dụng. ARRAYFORMULA vẫn phải tính toàn bộ vùng đã khai báo.

### Bài 4

NOW, TODAY, RAND, RANDBETWEEN là các ví dụ hàm thời gian/ngẫu nhiên có thể thay đổi theo tính toán lại. Nhiều IMPORTRANGE lặp lại tạo thêm phụ thuộc và độ trễ; nạp một lần vào Imported_Raw rồi dùng tham chiếu nội bộ. Tần suất tính lại dài hơn có thể khiến dữ liệu thời gian/ngẫu nhiên cũ, nên chỉ đổi nếu quy trình nghiệp vụ chấp nhận.

### Bài 5

Giữ nguyên dữ liệu, phạm vi, số nhóm, KPI, điều kiện COMPLETED và kết quả. Chạy warm-up, đo ít nhất 5–7 lượt mỗi phương án, ghi kết quả từng lượt, lấy median. So sánh tổng, số đơn và phân nhóm để đảm bảo QUERY không bỏ dữ liệu hoặc đổi logic. Không lấy lượt nhanh nhất làm kết luận.

### Bài 6

Sắp xếp:

~~~text
A: 1180, 1190, 1220, 1240, 1250, 1310, 3000
Median A = 1240 ms

B: 390, 405, 410, 415, 420, 430, 900
Median B = 415 ms
~~~

~~~text
Cải thiện = (1240 - 415) / 1240 × 100%
          ≈ 66,53%
~~~

Các lượt 3000 và 900 là giá trị cao bất thường nhưng vẫn nên ghi lại và điều tra; median giảm ảnh hưởng của một số ngoại lệ. Trước khi kết luận, xác nhận kết quả KPI giống nhau, cùng dữ liệu, cùng phạm vi và cùng cách đo.

### Bài 7

- Giới hạn Conditional formatting về vùng thực tế cần kiểm soát, ví dụ A2:Z50001.
- Thay các chart đọc toàn cột bằng bảng Summary có vùng đầu ra được quản lý.
- Nạp một IMPORTRANGE vào Imported_Raw, các sheet khác tham chiếu vùng này.
- Giữ lại các quy tắc cảnh báo trọng yếu và kiểm thử rằng chúng vẫn phát hiện lỗi.

### Bài 8

Giữ SUMIFS trực tiếp cho một số KPI đơn giản hoặc bộ lọc ít dùng. Tạo Summary theo tháng/miền/kênh cho 30 KPI và 500 nhóm; dùng Pivot table/QUERY hoặc mô hình dữ liệu nếu phù hợp. Với vùng 100.000 dòng, cần cảnh báo gần ngưỡng, kiểm tra dòng vượt và mở rộng công thức/nguồn đồng bộ. Chuyển xử lý sang kho BI khi quy mô, số người dùng đồng thời, lịch sử, refresh, quyền truy cập hoặc yêu cầu SLA vượt khả năng quản lý an toàn trong một workbook.

## Ghi nhớ để áp dụng

Tối ưu Google Sheets không chỉ là rút ngắn công thức. Cần **giảm lượng dữ liệu mỗi công thức phải đọc, giảm số lần cùng một phép tính được thực hiện, hạn chế các phụ thuộc tính lại và tổ chức vùng summary dùng chung**. Mỗi thay đổi phải giữ nguyên phạm vi, định nghĩa KPI và khả năng phát hiện ngoại lệ.

Trước khi chấp nhận một phiên bản nhanh hơn, hãy xác nhận: **vùng tham chiếu có đủ dữ liệu mới không? Các công thức có trả cùng kết quả không? Nhóm không có giao dịch có được xử lý đúng không? Dữ liệu ngoài đã nạp đủ chưa? Phép đo có cùng điều kiện và nhiều lần chạy không? Các kiểm soát chất lượng có còn hoạt động không?**

Khi trả lời được những câu hỏi này, trang tính không chỉ nhanh hơn trong một lần thử mà còn có thể duy trì tốc độ, độ chính xác và khả năng truy vết khi dữ liệu kinh doanh tiếp tục tăng.
