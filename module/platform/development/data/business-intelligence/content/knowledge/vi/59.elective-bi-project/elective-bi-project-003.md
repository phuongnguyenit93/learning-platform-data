# Tableau · Đối chiếu tỷ lệ đạt SLA theo nhóm bằng LOD và phép tính bảng

## 1. Mục tiêu dự án

Một đội hỗ trợ có thể tiếp nhận ticket từ nhiều nhóm: Hỗ trợ 1, Hỗ trợ 2, Kỹ thuật và Tài khoản. Quản lý muốn biết nhóm nào xử lý ticket đúng cam kết thời gian (SLA), nhóm nào cần cải thiện và khoảng cách giữa các nhóm ra sao.

Trong Tableau, có hai kỹ thuật thường được dùng để trả lời câu hỏi này:

- **LOD expression (Level of Detail):** tính chỉ số tại một mức chi tiết được chỉ định, chẳng hạn tỷ lệ đạt SLA cố định theo Nhóm, dù view có thêm dimension khác.
- **Table calculation (phép tính bảng):** tính trên các mark đã được tạo trong view, chẳng hạn xếp hạng nhóm hoặc đo khoảng cách của mỗi nhóm so với nhóm tốt nhất đang hiển thị.

Dự án này dùng cùng một tập ticket để xây tỷ lệ đạt SLA theo nhóm bằng FIXED LOD, sau đó dùng table calculation để xếp hạng và so sánh. Bài cũng chỉ rõ sự khác nhau giữa tỷ lệ toàn bộ có trọng số và trung bình đơn giản của tỷ lệ các nhóm.

Sau bài học, bạn có thể:

- Xác định tử số, mẫu số và kỳ đo của SLA attainment rate.
- Chuẩn bị dữ liệu ticket ở đúng grain.
- Tạo các calculated field dùng FIXED LOD trong Tableau.
- Hiểu ảnh hưởng của filter context đến FIXED LOD.
- Dùng RANK_DENSE và WINDOW_MAX để xếp hạng, so sánh nhóm.
- Phân biệt phép tính LOD với phép tính bảng.
- Thiết kế view và kiểm tra kết quả bằng dữ liệu mẫu.

## 2. Xác định metric contract trước khi tính

Trước khi mở Tableau, cần thống nhất định nghĩa nghiệp vụ:

| Thuộc tính | Định nghĩa trong dự án |
|---|---|
| Đối tượng | Ticket đã được giải quyết/đóng |
| Grain dữ liệu | Một dòng cho một Ticket ID cuối cùng |
| Nhóm | Nhóm chịu trách nhiệm xử lý ticket |
| SLA target | Số giờ tối đa được cam kết |
| Actual resolution hours | Số giờ SLA thực tế được tính theo chính sách |
| Đạt SLA | Actual resolution hours nhỏ hơn hoặc bằng SLA target |
| Mẫu số | Số ticket đã giải quyết trong phạm vi lọc |
| Tử số | Số ticket đã giải quyết và đạt SLA |
| Tỷ lệ đạt SLA | Tử số / mẫu số |
| Kỳ báo cáo | Theo Resolved Date |

Trong dự án mẫu, SLA target là 24 giờ cho tất cả ticket. Nếu hợp đồng SLA có thời gian tạm dừng, giờ làm việc, mức ưu tiên hoặc lịch nghỉ, trường Actual resolution hours phải được tính theo đúng chính sách đó trước khi đưa vào Tableau.

Ticket chưa giải quyết không nằm trong mẫu số của tỷ lệ đạt SLA hoàn tất. Theo dõi chúng bằng chỉ số backlog/aging riêng để không làm sai tỷ lệ của ticket đã đóng. Nếu doanh nghiệp định nghĩa SLA attainment cho cả ticket còn mở, cần một metric contract khác, ví dụ trạng thái đang trong hạn hay đã quá hạn tại thời điểm snapshot.

## 3. Dữ liệu mẫu

Tạo một file CSV hoặc Excel với các cột:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| Ticket ID | Text | Mã ticket duy nhất |
| Nhóm | Text | Nhóm chịu trách nhiệm |
| Resolved Date | Date | Ngày ticket được giải quyết |
| SLA target hours | Number | Số giờ cam kết |
| Actual resolution hours | Number | Số giờ thực tế theo SLA clock |

Dữ liệu mẫu gồm 20 ticket:

| Ticket ID | Nhóm | Resolved Date | SLA target hours | Actual resolution hours |
|---|---|---|---:|---:|
| A001 | Hỗ trợ 1 | 01/11/2026 | 24 | 5 |
| A002 | Hỗ trợ 1 | 02/11/2026 | 24 | 12 |
| A003 | Hỗ trợ 1 | 03/11/2026 | 24 | 20 |
| A004 | Hỗ trợ 1 | 04/11/2026 | 24 | 30 |
| B001 | Hỗ trợ 2 | 05/11/2026 | 24 | 4 |
| B002 | Hỗ trợ 2 | 06/11/2026 | 24 | 18 |
| B003 | Hỗ trợ 2 | 07/11/2026 | 24 | 28 |
| B004 | Hỗ trợ 2 | 08/11/2026 | 24 | 32 |
| C001 | Kỹ thuật | 09/11/2026 | 24 | 10 |
| C002 | Kỹ thuật | 10/11/2026 | 24 | 26 |
| C003 | Kỹ thuật | 11/11/2026 | 24 | 31 |
| C004 | Kỹ thuật | 12/11/2026 | 24 | 40 |
| D001 | Tài khoản | 13/11/2026 | 24 | 5 |
| D002 | Tài khoản | 14/11/2026 | 24 | 10 |
| D003 | Tài khoản | 15/11/2026 | 24 | 12 |
| D004 | Tài khoản | 16/11/2026 | 24 | 18 |
| D005 | Tài khoản | 17/11/2026 | 24 | 20 |
| D006 | Tài khoản | 18/11/2026 | 24 | 22 |
| D007 | Tài khoản | 19/11/2026 | 24 | 27 |
| D008 | Tài khoản | 20/11/2026 | 24 | 35 |

Mỗi Ticket ID chỉ xuất hiện một lần và đều đã được giải quyết. Đây là giả định quan trọng để mẫu số và tử số không bị nhân bản. Nếu nguồn thực tế có nhiều dòng trạng thái cho cùng ticket, hãy tạo một bản ghi ticket cuối cùng hoặc một view ticket-level trước khi tính.

## 4. Kết nối dữ liệu trong Tableau

1. Mở Tableau Desktop.
2. Trong **Connect**, chọn Microsoft Excel hoặc Text File tùy định dạng dữ liệu.
3. Chọn file dữ liệu mẫu.
4. Kiểm tra Tableau nhận đúng kiểu dữ liệu:
   - Ticket ID và Nhóm là String.
   - Resolved Date là Date.
   - SLA target hours và Actual resolution hours là Number.
5. Vào worksheet và đổi tên data source hoặc sheet thành **Tickets**.

Nếu Resolved Date đang được nhận dạng là String, chuyển kiểu sang Date. Không để ngày ở dạng text vì filter thời gian, sort và date calculation có thể cho kết quả sai.

## 5. Tạo calculated field ở cấp dòng

### 5.1. Trường Đạt SLA

Chọn **Analysis → Create Calculated Field** và đặt tên **Đạt SLA**:

~~~tableau
[Actual resolution hours] <= [SLA target hours]
~~~

Kết quả là Boolean:

- True: ticket đạt SLA.
- False: ticket không đạt SLA.

Trong dữ liệu mẫu, ticket có thời gian xử lý đúng 24 giờ vẫn được tính là đạt vì định nghĩa dùng dấu nhỏ hơn hoặc bằng.

### 5.2. Trường Số ticket đạt SLA

Tạo field **Ticket đạt SLA**:

~~~tableau
IF [Đạt SLA] THEN [Ticket ID] END
~~~

Field này trả về Ticket ID nếu đạt SLA và NULL nếu không đạt. Dùng COUNTD ở các bước sau để đếm ticket duy nhất.

## 6. Tạo FIXED LOD cho từng nhóm

FIXED LOD cho phép yêu cầu Tableau tính ở một mức dimension cụ thể, độc lập với dimension đang đặt trong view.

### 6.1. Tổng ticket theo nhóm

Tạo calculated field **Tổng ticket theo nhóm - LOD**:

~~~tableau
{ FIXED [Nhóm] : COUNTD([Ticket ID]) }
~~~

Kết quả được cố định ở grain Nhóm. Nếu view có thêm Resolved Date, Priority hoặc một dimension khác, giá trị tổng ticket theo nhóm vẫn giữ ở mức nhóm, trừ khi filter được áp dụng trước FIXED theo quy tắc filter order.

### 6.2. Ticket đạt SLA theo nhóm

Tạo field **Ticket đạt SLA theo nhóm - LOD**:

~~~tableau
{ FIXED [Nhóm] : COUNTD([Ticket đạt SLA]) }
~~~

Mỗi nhóm nhận được số Ticket ID đạt SLA duy nhất.

### 6.3. Tỷ lệ đạt SLA theo nhóm

Tạo field **Tỷ lệ đạt SLA theo nhóm - LOD**:

~~~tableau
IF [Tổng ticket theo nhóm - LOD] = 0 THEN
    NULL
ELSE
    [Ticket đạt SLA theo nhóm - LOD]
    / [Tổng ticket theo nhóm - LOD]
END
~~~

Định dạng field thành Percentage, chọn số chữ số thập phân phù hợp, ví dụ 1 chữ số.

Các field FIXED LOD được tính tại grain Nhóm và giá trị tỷ lệ được lặp lại trên các record thuộc nhóm đó. Khi đưa vào view có phép tổng hợp, dùng MIN hoặc ATTR để lấy giá trị nhóm; không dùng SUM trên tỷ lệ lặp lại vì sẽ cộng tỷ lệ nhiều lần.

## 7. Tính tỷ lệ SLA toàn bộ để làm mốc đối chiếu

Không lấy trung bình đơn giản các tỷ lệ nhóm rồi gọi đó là tỷ lệ toàn bộ nếu số ticket giữa các nhóm khác nhau. Tỷ lệ toàn bộ cần tính từ tổng số ticket đạt SLA chia tổng số ticket trong phạm vi:

### 7.1. Tổng ticket toàn bộ

~~~tableau
{ FIXED : COUNTD([Ticket ID]) }
~~~

Đặt tên **Tổng ticket toàn bộ - LOD**.

### 7.2. Ticket đạt SLA toàn bộ

~~~tableau
{ FIXED : COUNTD([Ticket đạt SLA]) }
~~~

Đặt tên **Ticket đạt SLA toàn bộ - LOD**.

### 7.3. Tỷ lệ SLA toàn bộ

~~~tableau
IF [Tổng ticket toàn bộ - LOD] = 0 THEN
    NULL
ELSE
    [Ticket đạt SLA toàn bộ - LOD]
    / [Tổng ticket toàn bộ - LOD]
END
~~~

Đặt tên **Tỷ lệ SLA toàn bộ - LOD** và định dạng Percentage.

### 7.4. Chênh lệch với tỷ lệ toàn bộ

Tạo field **Chênh lệch với toàn bộ**:

~~~tableau
MIN([Tỷ lệ đạt SLA theo nhóm - LOD])
- MIN([Tỷ lệ SLA toàn bộ - LOD])
~~~

Đây là chênh lệch theo điểm phần trăm khi định dạng Percentage. Giá trị +0,15 tương đương cao hơn 15 điểm phần trăm, không phải cao hơn 15% theo nghĩa tăng tương đối.

## 8. Hiểu filter order của FIXED LOD

Đây là phần dễ làm sai nhất khi đưa LOD vào dashboard.

FIXED LOD được tính sau extract filter, data source filter và context filter, nhưng trước dimension filter thông thường, measure filter và table calculation filter.

Điều đó có nghĩa:

- Nếu đặt Resolved Date thành dimension filter thông thường, FIXED LOD có thể vẫn tính trên toàn bộ dữ liệu trước khi filter ngày tác động đến view.
- Nếu muốn tỷ lệ LOD chỉ tính các ticket trong kỳ đang chọn, nhấp phải filter Resolved Date và chọn **Add to Context**.
- Context filter được hiển thị màu xám trong shelf và được áp dụng trước FIXED LOD.
- Nếu filter Nhóm chỉ dùng để ẩn một nhóm trên view, FIXED LOD vẫn có thể giữ kết quả đã tính cho nhóm đó; nếu cần thay đổi population được tính, phải xác định filter có thuộc context hay không.

### 8.1. Chọn đúng hành vi theo nghiệp vụ

| Nhu cầu | Cách xử lý |
|---|---|
| Tỷ lệ theo từng nhóm trong kỳ được chọn | Đưa Resolved Date filter vào Context |
| So sánh nhóm trong toàn bộ lịch sử dù view chỉ hiển thị một tháng | Giữ date filter ở dạng thông thường hoặc không lọc ngày trong LOD |
| Chỉ hiển thị một số nhóm nhưng baseline vẫn là toàn bộ population | Dùng dimension filter thông thường và hiểu FIXED vẫn giữ baseline |
| Muốn baseline chỉ gồm các nhóm được chọn | Đưa filter Nhóm vào Context hoặc thiết kế population riêng |

Không đưa mọi filter vào Context một cách máy móc. Context filter thay đổi tập dữ liệu đầu vào của FIXED LOD và có thể ảnh hưởng hiệu năng. Chỉ đưa vào Context các filter phải làm thay đổi mẫu số/tử số theo định nghĩa nghiệp vụ.

## 9. Tạo view tỷ lệ đạt SLA theo nhóm

Trong một worksheet mới:

1. Kéo Nhóm vào Rows.
2. Kéo Tỷ lệ đạt SLA theo nhóm - LOD vào Columns.
3. Trong pill của field, chọn **Measure → Minimum** để dùng MIN trên giá trị LOD lặp theo record.
4. Chọn Marks là Bar.
5. Kéo cùng measure vào Label.
6. Định dạng trục và nhãn thành Percentage.
7. Sắp xếp giảm dần theo tỷ lệ đạt SLA.

Kết quả dự kiến:

| Nhóm | Ticket đạt SLA | Tổng ticket | Tỷ lệ đạt SLA |
|---|---:|---:|---:|
| Hỗ trợ 1 | 3 | 4 | 75% |
| Hỗ trợ 2 | 2 | 4 | 50% |
| Kỹ thuật | 1 | 4 | 25% |
| Tài khoản | 6 | 8 | 75% |
| **Tổng** | **12** | **20** | **60%** |

Tỷ lệ toàn bộ là 12/20 = 60%. Trung bình không trọng số của bốn tỷ lệ nhóm là (75% + 50% + 25% + 75%) / 4 = 56,25%. Hai kết quả khác nhau vì nhóm Tài khoản có 8 ticket, nhiều hơn các nhóm còn lại. Dùng đúng tỷ lệ toàn bộ theo tổng ticket để báo cáo KPI toàn tổ chức.

## 10. Dùng table calculation để xếp hạng

LOD đã tính tỷ lệ tại grain Nhóm. Table calculation sẽ chạy sau khi Tableau tạo các mark trong view và dùng các mark đó để so sánh.

Tạo calculated field **Xếp hạng SLA**:

~~~tableau
RANK_DENSE(
    MIN([Tỷ lệ đạt SLA theo nhóm - LOD]),
    'desc'
)
~~~

Ý nghĩa:

- Nhóm có tỷ lệ cao nhất nhận hạng 1.
- Các nhóm có cùng tỷ lệ nhận cùng hạng.
- RANK_DENSE không bỏ số hạng sau khi có đồng hạng.

Trong worksheet:

1. Kéo Xếp hạng SLA vào Label hoặc Text.
2. Nhấp phải pill table calculation và chọn **Edit Table Calculation**.
3. Chọn **Specific Dimensions**.
4. Đánh dấu Nhóm làm addressing dimension.
5. Nếu có dimension khác trong view, kiểm tra chúng đang tạo partition theo đúng ý muốn.

Với view chỉ có một mark cho mỗi Nhóm, phép tính cần chạy xuyên qua các nhóm đang hiển thị trong pane.

## 11. Dùng table calculation để đo khoảng cách với nhóm tốt nhất

Tạo field **Khoảng cách đến nhóm tốt nhất**:

~~~tableau
MIN([Tỷ lệ đạt SLA theo nhóm - LOD])
- WINDOW_MAX(
    MIN([Tỷ lệ đạt SLA theo nhóm - LOD])
)
~~~

WINDOW_MAX tìm tỷ lệ cao nhất trong cửa sổ mark hiện tại. Kết quả:

- Nhóm tốt nhất có khoảng cách 0 điểm phần trăm.
- Nhóm thấp hơn có giá trị âm.
- Nếu có nhiều nhóm đồng hạng cao nhất, tất cả nhóm đó có giá trị 0.

Kết quả dự kiến:

| Nhóm | Tỷ lệ SLA | Hạng | Khoảng cách đến tốt nhất |
|---|---:|---:|---:|
| Hỗ trợ 1 | 75% | 1 | 0 điểm % |
| Tài khoản | 75% | 1 | 0 điểm % |
| Hỗ trợ 2 | 50% | 2 | -25 điểm % |
| Kỹ thuật | 25% | 3 | -50 điểm % |

Định dạng field thành Percentage và ghi rõ đây là điểm phần trăm. Table calculation được tính trên các nhóm đang có trong partition; nếu filter ẩn nhóm tốt nhất, mốc so sánh cũng thay đổi theo nhóm còn hiển thị.

## 12. Phân biệt LOD và table calculation

| Tiêu chí | LOD expression | Table calculation |
|---|---|---|
| Thời điểm tính | Trong quá trình truy vấn dữ liệu, theo filter order của Tableau | Sau khi view đã tổng hợp thành các mark |
| Mức chi tiết | Chỉ định bằng FIXED/INCLUDE/EXCLUDE | Phụ thuộc addressing và partitioning |
| Phạm vi | Có thể độc lập với dimension trong view | Chỉ nhìn các mark trong partition hiện tại |
| Ví dụ trong dự án | Tỷ lệ đạt SLA cố định theo Nhóm | Xếp hạng nhóm, khoảng cách đến nhóm tốt nhất |
| Ảnh hưởng filter | FIXED có quy tắc context filter riêng | Thường chạy trên kết quả đã lọc trong view |

### 12.1. Ba loại LOD

- **FIXED:** tính theo dimension được nêu, không phụ thuộc dimension khác trong view.
- **INCLUDE:** bổ sung dimension vào mức chi tiết hiện có của view rồi mới tổng hợp.
- **EXCLUDE:** bỏ dimension khỏi mức chi tiết của view trước khi tổng hợp.

Trong dự án này, FIXED phù hợp vì cần tỷ lệ ổn định tại grain Nhóm. INCLUDE/EXCLUDE hữu ích khi muốn thay đổi mức chi tiết tương đối với view, chẳng hạn tính trung bình ticket-level theo nhóm hoặc hiển thị kết quả tổng hợp bỏ qua một dimension.

### 12.2. Addressing và partitioning

- **Addressing:** dimension mà table calculation đi qua để tính toán.
- **Partitioning:** dimension chia dữ liệu thành các nhóm tính riêng.

Nếu view có Nhóm và Tháng:

- Muốn xếp hạng các nhóm riêng trong từng tháng: partition theo Tháng, addressing theo Nhóm.
- Muốn xếp hạng tất cả mark theo chuỗi Nhóm-Tháng: cần chọn addressing phù hợp với thứ tự mark và mục tiêu phân tích.

Luôn mở **Edit Table Calculation** và xác nhận hướng tính bằng cách kiểm tra một vài mark. Không mặc định Tableau sẽ chọn đúng Compute Using chỉ vì field được đặt trong view.

## 13. Xây dashboard đối chiếu SLA

Tạo dashboard **SLA by Team** với các thành phần:

1. Bar chart tỷ lệ đạt SLA theo Nhóm.
2. Label hiển thị số ticket đạt SLA và tổng ticket.
3. Rank dùng RANK_DENSE.
4. Khoảng cách đến nhóm tốt nhất dùng WINDOW_MAX.
5. KPI tổng thể hiển thị tỷ lệ SLA toàn bộ (12/20 = 60%).
6. Filter Resolved Date để chọn kỳ báo cáo.
7. Tooltip ghi số ticket, tỷ lệ, thời gian xử lý và định nghĩa SLA.

Đưa Resolved Date filter vào Context nếu tỷ lệ FIXED cần thay đổi theo kỳ. Đặt tiêu đề động hoặc subtitle thể hiện kỳ đang chọn và thời điểm dữ liệu được cập nhật.

Không chỉ hiển thị tỷ lệ. Nhóm có 100% trên 2 ticket không nhất thiết có hiệu quả tốt hơn nhóm 90% trên 1.000 ticket. Luôn hiển thị mẫu số và cân nhắc thêm khoảng tin cậy hoặc quy tắc minimum sample size nếu dùng KPI để đánh giá hiệu suất chính thức.

## 14. Kiểm tra và đối soát kết quả

### 14.1. Kiểm tra số liệu theo nhóm

| Nhóm | Actual hours đạt SLA | Ticket đạt | Ticket tổng | Expected rate |
|---|---|---:|---:|---:|
| Hỗ trợ 1 | 5, 12, 20 | 3 | 4 | 75% |
| Hỗ trợ 2 | 4, 18 | 2 | 4 | 50% |
| Kỹ thuật | 10 | 1 | 4 | 25% |
| Tài khoản | 5, 10, 12, 18, 20, 22 | 6 | 8 | 75% |

### 14.2. Kiểm tra tổng thể

- Ticket đạt SLA = 3 + 2 + 1 + 6 = 12.
- Tổng ticket = 4 + 4 + 4 + 8 = 20.
- Tỷ lệ toàn bộ = 12 / 20 = 60%.
- Trung bình không trọng số các nhóm = 56,25%.
- Hai nhóm đứng đầu đồng hạng 1.
- Hỗ trợ 2 đứng hạng 2.
- Kỹ thuật đứng hạng 3.

### 14.3. Kiểm tra filter và table calculation

- Chọn toàn bộ tháng 11/2026; xác nhận mẫu số và tử số đúng.
- Đưa Resolved Date vào Context; xác nhận FIXED LOD chỉ tính kỳ đang chọn.
- Thử bỏ Context để quan sát sự khác nhau giữa LOD toàn kỳ và view đã lọc.
- Ẩn một nhóm bằng dimension filter; xác nhận WINDOW_MAX dùng tập mark còn lại.
- Thêm một dimension vào view; kiểm tra addressing và partitioning.
- Kiểm tra trường hợp một nhóm không có ticket trong kỳ; không chia cho 0.
- Kiểm tra ticket đúng bằng 24 giờ được tính là đạt.

## 15. Các tình huống dễ gây sai lệch

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Nhiều dòng cho một Ticket ID | Đếm ticket nhiều lần hoặc đếm sai kết quả cuối | Chuẩn hóa một record cuối cùng mỗi ticket hoặc dùng COUNTD đúng grain |
| Ticket chưa đóng | Mẫu số không nhất quán | Tách backlog/aging khỏi completed-ticket SLA |
| SLA target khác theo priority | Dùng chung 24 giờ làm sai kết quả | Dùng SLA target theo ticket/contract |
| SLA clock có pause | Actual hours không phản ánh chính sách | Tính thời gian SLA đã trừ pause ở upstream |
| Filter ngày không vào Context | FIXED vẫn tính cả kỳ ngoài mong muốn | Add to Context nếu date phải đổi population |
| Dùng SUM trên LOD bị lặp | Tỷ lệ bị nhân lên theo số dòng | Dùng MIN/ATTR ở grain view phù hợp |
| WINDOW_MAX có partition sai | So sánh với nhóm không đúng | Cấu hình Compute Using cụ thể |
| Nhóm có ít ticket | Tỷ lệ biến động mạnh | Hiển thị denominator và minimum sample size |
| Nhóm bị filter ẩn | Rank và best benchmark thay đổi | Ghi rõ population được so sánh |
| Tính trung bình tỷ lệ nhóm | Không bằng tỷ lệ toàn bộ khi quy mô khác nhau | Tính tổng đạt / tổng ticket |

## 16. Bài tập thực hành

Dùng dữ liệu 20 ticket ở mục 3, SLA target 24 giờ.

Yêu cầu:

1. Tạo field Đạt SLA từ Actual resolution hours và SLA target hours.
2. Tạo FIXED LOD đếm ticket theo Nhóm.
3. Tạo FIXED LOD đếm ticket đạt SLA theo Nhóm.
4. Tính tỷ lệ đạt SLA theo Nhóm.
5. Tạo tỷ lệ SLA toàn bộ từ tổng ticket đạt chia tổng ticket.
6. Dựng bar chart theo Nhóm và hiển thị mẫu số.
7. Tạo table calculation xếp hạng bằng RANK_DENSE.
8. Tạo table calculation đo khoảng cách đến nhóm tốt nhất bằng WINDOW_MAX.
9. Đưa Resolved Date vào Context và chọn tháng 11/2026.
10. Thử filter một nhóm và giải thích vì sao rank/best benchmark thay đổi.
11. Giải thích tại sao tỷ lệ toàn bộ là 60% nhưng trung bình không trọng số các nhóm là 56,25%.
12. Đề xuất cách xử lý khi SLA target khác nhau theo priority.

### Đáp án tự đối chiếu

| Nhóm | Ticket đạt SLA | Ticket tổng | Tỷ lệ | Rank |
|---|---:|---:|---:|---:|
| Hỗ trợ 1 | 3 | 4 | 75% | 1 |
| Hỗ trợ 2 | 2 | 4 | 50% | 2 |
| Kỹ thuật | 1 | 4 | 25% | 3 |
| Tài khoản | 6 | 8 | 75% | 1 |
| **Toàn bộ** | **12** | **20** | **60%** | — |

Khoảng cách đến nhóm tốt nhất lần lượt là 0, -25, -50 và 0 điểm phần trăm. Tỷ lệ toàn bộ được tính theo số ticket nên có trọng số theo quy mô nhóm; trung bình 56,25% cho mỗi nhóm trọng số bằng nhau. Nếu SLA target khác theo priority, so sánh theo flag đạt SLA của từng ticket sau khi áp dụng đúng target tương ứng và cân nhắc phân tích thêm theo priority để tránh khác biệt cơ cấu ticket làm sai diễn giải.

## 17. Checklist và ghi nhớ

- [ ] Metric contract xác định rõ ticket đủ điều kiện, tử số và mẫu số.
- [ ] Dữ liệu có grain một dòng cho một ticket đã giải quyết.
- [ ] SLA target và actual hours tuân thủ cùng chính sách thời gian.
- [ ] Đã tạo field Đạt SLA ở cấp dòng.
- [ ] FIXED LOD đếm ticket và ticket đạt SLA tại grain Nhóm.
- [ ] Tỷ lệ được tính bằng tử số chia mẫu số, xử lý mẫu số bằng 0.
- [ ] Khi hiển thị LOD lặp theo record, dùng MIN/ATTR thay vì SUM.
- [ ] Đã hiểu thứ tự filter và chỉ đưa filter cần thiết vào Context.
- [ ] Table calculation có addressing/partitioning rõ ràng.
- [ ] Rank dùng RANK_DENSE và xử lý đồng hạng đúng.
- [ ] WINDOW_MAX so sánh với tập mark đang hiển thị.
- [ ] Phân biệt tỷ lệ toàn bộ có trọng số với trung bình tỷ lệ nhóm.
- [ ] Dashboard hiển thị denominator, kỳ và định nghĩa SLA.
- [ ] Đã kiểm tra filter, nhóm rỗng, ticket trùng và SLA target khác nhau.

LOD expression giúp tính tỷ lệ đạt SLA ổn định ở grain Nhóm; table calculation dùng các mark trong view để xếp hạng và so sánh với nhóm tốt nhất. Kết quả chỉ đáng tin khi metric contract, grain, filter order và Compute Using được cấu hình đúng. Luôn hiển thị số ticket làm mẫu số, phân biệt tỷ lệ toàn bộ với trung bình nhóm và đối soát bằng dữ liệu mẫu trước khi dùng KPI để đánh giá vận hành.
