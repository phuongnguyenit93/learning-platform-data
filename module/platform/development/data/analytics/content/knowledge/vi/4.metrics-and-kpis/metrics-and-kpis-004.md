# Phân biệt tổng, trung bình, tỷ lệ, tốc độ và chỉ số trên mỗi đơn vị

## Mục tiêu học tập

Trong chương **Chỉ số và KPI** của module **DATA_ANALYTICS**, người phân tích cần xác định đúng đại lượng trước khi dùng SQL, bảng tính, Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **tổng**, **trung bình**, **tỷ lệ**, **tốc độ** và **chỉ số trên mỗi đơn vị** bằng công thức, đơn vị đo và mẫu số.
2. Chọn phép đo phù hợp với mục tiêu kinh doanh, đồng thời biết lúc nào các loại chỉ số có thể giao nhau.
3. Tính và gộp KPI đúng cách, nhất là khi các nhóm có kích thước, thời gian quan sát hoặc mức tiếp xúc khác nhau.
4. Phát hiện đếm trùng, sai mẫu số, lấy trung bình tỷ lệ không có trọng số và nhầm lẫn giữa phần trăm với điểm phần trăm.
5. Chuyển định nghĩa chỉ số thành truy vấn SQL, phép tính Python/R và một kế hoạch phân tích có thể kiểm chứng.

## 1. Năm câu hỏi, năm kiểu đại lượng

Trên một nền tảng đặt chỗ cho thuê, hãy xét năm yêu cầu:

- **Tổng:** “Trong kỳ có bao nhiêu booking hoàn tất và tổng giá trị đặt chỗ hoàn tất là bao nhiêu?”
- **Trung bình:** “Giá trị trung bình của mỗi booking hoàn tất là bao nhiêu?”
- **Tỷ lệ:** “Trong các booking đã có kết cục, bao nhiêu phần trăm bị hủy?”
- **Tốc độ:** “Dịch vụ hoàn tất bao nhiêu booking trong một giờ?”
- **Trên mỗi đơn vị:** “Có bao nhiêu phiếu hỗ trợ trên 1.000 booking hoàn tất?”

Các câu hỏi có thể xuất phát từ cùng hệ thống dữ liệu, nhưng chúng đòi hỏi **những đại lượng khác nhau**. Chỉ đổi mẫu số cũng có thể thay đổi điều đang được đo.

**Metric** là phép đo được định nghĩa rõ. **KPI** (*Key Performance Indicator*) là metric được chọn để theo dõi mục tiêu và quyết định quan trọng, thường có mốc so sánh, người chịu trách nhiệm và chu kỳ đánh giá. Ví dụ, lượt nhấp nút đặt chỗ là một metric tương tác; nếu mục tiêu là tăng giao dịch thành công, KPI có thể phù hợp hơn là tỷ lệ người dùng hoàn tất ít nhất một booking.

### So sánh nhanh

| Họ chỉ số | Công thức điển hình | Đơn vị | Câu hỏi cần nhớ |
| --- | --- | --- | --- |
| **Tổng (total)** | \(T=\sum_{i=1}^{n}x_i\) | Booking, VND, phiếu | Quy mô hoặc khối lượng là bao nhiêu? |
| **Trung bình (mean)** | \(\bar x=\frac{\sum_i x_i}{n}\) | VND/booking, phút/case | Một đơn vị quan sát có giá trị bình quân bao nhiêu? |
| **Tỷ lệ (proportion)** | \(p=\frac{k}{N}\), tử số là tập con của mẫu số | %, hoặc số từ 0 đến 1 | Trong tập đủ điều kiện, phần nào thỏa điều kiện? |
| **Tốc độ (rate per time)** | \(r=\frac{\text{số sự kiện}}{\text{thời gian quan sát}}\) | Booking/giờ, yêu cầu/phút | Sự kiện phát sinh nhanh tới mức nào? |
| **Trên mỗi đơn vị (per-unit metric)** | \(q=\frac{\text{tổng kết quả}}{\text{số đơn vị chuẩn hóa}}\times c\) | Phiếu/1.000 booking, VND/người | Mức kết quả sau chuẩn hóa theo một đơn vị là bao nhiêu? |

Trong công thức trên, \(c\) là hệ số hiển thị như 1 hoặc 1.000.

**Các loại chỉ số không hoàn toàn loại trừ nhau.** Giá trị booking trung bình cũng là VND trên mỗi booking. Số booking/giờ vừa là tốc độ, vừa là số sự kiện trên mỗi đơn vị thời gian. Tuy nhiên, số phiếu/booking không phải là **tỷ lệ booking có phiếu** vì một booking có thể phát sinh nhiều phiếu.

## 2. Dữ liệu minh họa thống nhất

Giả sử công ty có dữ liệu **giả lập** từ hai nhóm người dùng không chồng lấn: **Web** và **App**. Mỗi người được gán một kênh đầu vào. Mỗi booking có một định danh duy nhất; kỳ tuyển chọn và cửa sổ theo dõi được xác định thống nhất, dữ liệu đã đủ thời gian ghi nhận trạng thái đến ngày chốt.

- **Người đủ điều kiện**: người dùng đi vào luồng đặt chỗ theo quy tắc đã thống nhất.
- **Người chuyển đổi**: người đủ điều kiện đã có ít nhất một booking hoàn tất trong cửa sổ theo dõi.
- **Booking hoàn tất** và **booking hủy** là hai kết cục loại trừ nhau; booking còn chờ không được tính vào mẫu số tỷ lệ hủy ở ví dụ này.
- **GMV hoàn tất** là tổng giá trị những booking hoàn tất, đơn vị VND. GMV chưa chắc là doanh thu thuần.
- **Phiếu hỗ trợ** là phiếu liên quan tới các booking hoàn tất trong tập đang xét; một booking có thể phát sinh nhiều phiếu.

| Kênh | Người đủ điều kiện | Người chuyển đổi | Booking hoàn tất | Booking hủy | GMV hoàn tất (VND) | Phiếu hỗ trợ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Web | 1.000 | 120 | 150 | 50 | 30.000.000 | 18 |
| App | 2.000 | 220 | 300 | 30 | 75.000.000 | 42 |
| **Toàn hệ thống** | **3.000** | **340** | **450** | **80** | **105.000.000** | **60** |

Dữ liệu đã được tổng hợp theo đúng đơn vị trước khi đưa vào bảng. Phép cộng người dùng ở hàng cuối **chỉ hợp lệ vì Web và App là hai nhóm rời nhau**. Nếu cùng một người xuất hiện trong cả hai, phải xây quy tắc gán kênh hoặc tính người duy nhất trên toàn tập gốc.

## 3. Tổng: đo quy mô tuyệt đối

Với những giá trị \(x_i\) hợp lệ, tổng là:

\[
T=\sum_{i=1}^{n}x_i.
\]

Từ bảng:

- **Số booking hoàn tất**: \(150+300=450\) booking.
- **Tổng GMV hoàn tất**: \(30.000.000+75.000.000=105.000.000\) VND.
- **Tổng phiếu hỗ trợ**: \(18+42=60\) phiếu.

Tổng hữu ích khi đánh giá lượng công việc, quy mô giao dịch hoặc mức đóng góp tuyệt đối của một kênh. Nhưng tổng có thể tăng đơn giản vì thêm khách hàng hoặc thời gian quan sát dài hơn; nó không tự trả lời “hiệu quả có cải thiện không?”.

### Khi nào cộng các tổng là sai?

Được cộng: số booking không trùng từ hai kênh rời nhau, giá trị giao dịch không trùng, lượng yêu cầu từ các khung thời gian không giao nhau.

Không cộng máy móc:

- **Người dùng duy nhất** qua nhiều ngày hoặc nhiều thiết bị: một người có thể bị đếm nhiều lần.
- **Số tài khoản đang hoạt động tại cuối tháng** qua các tháng: đây là đại lượng trạng thái tại một thời điểm, không phải dòng phát sinh.
- **Số booking đang chờ** tại nhiều mốc giờ: có thể vẫn là cùng một booking.

Một phân biệt hữu ích là **flow** (phát sinh trong một khoảng thời gian, như booking tạo mới mỗi ngày) và **stock** (tồn tại tại một thời điểm, như booking đang chờ lúc 9 giờ). Lấy tổng stock qua ngày thường không có ý nghĩa “số booking duy nhất”.

Trong SQL, số người duy nhất trên toàn tập cần dựa trên **COUNT(DISTINCT user_id)** hoặc tập người đã chuẩn hóa. Cộng hai kết quả COUNT DISTINCT theo kênh chỉ đúng nếu hai nhóm thực sự không giao nhau.

## 4. Trung bình: mức bình quân trên một quan sát

Trung bình cộng trên \(n\) quan sát:

\[
\bar{x}=\frac{x_1+\cdots+x_n}{n}.
\]

Ví dụ, giá trị booking hoàn tất trung bình, hay **AOV** theo cách định nghĩa của tình huống:

\[
\mathrm{AOV}=
\frac{\text{GMV hoàn tất}}{\text{số booking hoàn tất}}.
\]

| Kênh | Công thức | AOV |
| --- | --- | ---: |
| Web | \(30.000.000/150\) | 200.000 VND/booking |
| App | \(75.000.000/300\) | 250.000 VND/booking |
| Toàn hệ thống | \(105.000.000/450\) | khoảng **233.333,33 VND/booking** |

Một lỗi thường gặp là lấy trung bình đơn giản của AOV theo kênh:

\[
(200.000+250.000)/2=225.000.
\]

Con số **225.000 VND** không phải AOV toàn hệ thống, bởi Web có 150 booking trong khi App có 300. Trung bình gộp phải cân theo số quan sát:

\[
\bar{x}_{\mathrm{gộp}}
=\frac{n_W\bar{x}_W+n_A\bar{x}_A}{n_W+n_A}
=\frac{150\times200.000+300\times250.000}{450}
\approx233.333,33.
\]

### Đổi đơn vị phân tích là đổi câu hỏi

- **GMV/booking hoàn tất**: \(105.000.000/450\approx233.333,33\) VND/booking.
- **GMV/người chuyển đổi**: \(105.000.000/340\approx308.823,53\) VND/người chuyển đổi.
- **GMV/người đủ điều kiện**: \(105.000.000/3.000=35.000\) VND/người đủ điều kiện.

Cả ba đều là phép chia hợp lệ khi số liệu cùng quần thể và thời gian, nhưng có **mẫu số và ý nghĩa khác nhau**. Đừng dùng tên gọi “giá trị khách hàng trung bình” khi chưa nêu mẫu số là mọi người dùng, người chuyển đổi hay khách đã mua.

Trung bình có thể bị kéo lên bởi vài booking giá trị rất lớn. Khi mục tiêu là trải nghiệm “điển hình”, cân nhắc báo cáo thêm **trung vị**, **phân vị 90%** hoặc phân phối. Nếu một số bản ghi giá trị bị thiếu, phép AVG trong SQL thường loại giá trị NULL khỏi mẫu số; không tự thay NULL bằng 0 khi chưa xác định dữ liệu thiếu có nghĩa là gì.

## 5. Tỷ lệ: số đơn vị thỏa điều kiện trên số đơn vị đủ điều kiện

Tỷ lệ của một đặc điểm:

\[
p=\frac{k}{N},
\]

trong đó \(k\) là **số đơn vị thuộc tập đủ điều kiện \(N\)** và thỏa điều kiện quan tâm. Vì tử số là tập con của mẫu số, \(0\le p\le1\), hoặc \(0\%\) đến \(100\%\).

### Tỷ lệ chuyển đổi của người dùng

Định nghĩa:

\[
\mathrm{ConversionRate}=
\frac{\text{số người đủ điều kiện hoàn tất ít nhất một booking}}
{\text{số người đủ điều kiện}}.
\]

Kết quả:

- Web: \(120/1.000=12\%\).
- App: \(220/2.000=11\%\).
- Toàn hệ thống: \(340/3.000\approx11,33\%\).

Ở cả tử số và mẫu số, **đơn vị là người dùng**, không phải lượt truy cập hay số booking. Nếu tính số booking hoàn tất chia số người đủ điều kiện thì kết quả có thể lớn hơn 100%; phép đo đó không phải tỷ lệ người dùng chuyển đổi.

### Tỷ lệ hủy trên những booking đã có kết cục

Trong ví dụ này:

\[
\mathrm{CancellationRate}=
\frac{\text{booking hủy}}
{\text{booking hủy}+\text{booking hoàn tất}}.
\]

- Web: \(50/(50+150)=25\%\).
- App: \(30/(30+300)\approx9,09\%\).
- Toàn hệ thống: \(80/(80+450)\approx15,09\%\).

Chỉ số này **khác** “booking hủy / tất cả booking tạo mới”, bởi booking chưa có kết cục không nằm trong mẫu số. Hai định nghĩa cần hai tên hoặc chú giải khác nhau. Những booking mới có thời gian theo dõi ngắn có thể làm so sánh giữa các tháng sai lệch; nên xác định cửa sổ theo dõi và ngày chốt trước khi kết luận.

### Tỷ lệ chung phải được tính lại từ hai số đếm

Trung bình đơn giản tỷ lệ chuyển đổi Web và App là:

\[
(12\%+11\%)/2=11,5\%,
\]

nhưng tỷ lệ toàn hệ thống đúng là **11,33%**. Trung bình tỷ lệ hủy hai kênh khoảng **17,05%**, nhưng tỷ lệ hủy đúng khi gộp là **15,09%**.

Công thức chuẩn:

\[
p_{\mathrm{gộp}}
=\frac{\sum_g k_g}{\sum_g N_g}
=\frac{\sum_g N_gp_g}{\sum_g N_g}.
\]

Vì vậy trong bảng tổng hợp hãy **giữ tử số và mẫu số**, không chỉ lưu cột phần trăm. Muốn gộp tỷ lệ theo kênh, vùng hoặc kỳ, phải bảo đảm các tập không trùng và quy tắc đo giống nhau.

### Điểm phần trăm khác phần trăm tăng tương đối

Nếu tỷ lệ chuyển đổi tăng từ **10% lên 12%**:

- **Chênh lệch tuyệt đối**: \(12\%-10\%=+2\) **điểm phần trăm**.
- **Mức tăng tương đối**: \((12\%-10\%)/10\%=+20\%\).

Viết “tăng 2%” là mơ hồ. Hãy ghi **+2 điểm phần trăm**, có thể bổ sung **+20% so với mức ban đầu**. Nếu tỷ lệ ban đầu bằng 0, phép tính tăng trưởng tương đối không xác định.

## 6. Tốc độ: sự kiện trên thời gian

Trong một khoảng quan sát \(\Delta t\):

\[
r=\frac{\text{số sự kiện}}{\Delta t}.
\]

**Ví dụ độc lập** với bảng Web/App: Một dịch vụ hoàn tất **96 booking trong 8 giờ lịch** được ghi nhận đầy đủ.

\[
r=\frac{96}{8}=12\ \text{booking/giờ}.
\]

Tốc độ có đơn vị **booking/giờ**, không phải phần trăm; giá trị lớn hơn 1 là hoàn toàn bình thường.

### Mẫu số thời gian phải phù hợp mục đích

Giả sử trong 8 giờ lịch, hệ thống tạm ngừng 3 giờ:

- **Thông lượng trung bình trên toàn ca**: \(96/8=12\) booking/giờ lịch.
- **Thông lượng trong giờ hoạt động**: \(96/5=19,2\) booking/giờ hoạt động.

Cả hai có thể đúng nhưng phục vụ hai quyết định khác nhau. Nếu muốn đánh giá trải nghiệm người dùng cả ca, không tự bỏ giờ ngừng dịch vụ khỏi phép tính.

Với các khoảng **không chồng lấn**, tốc độ chung là:

\[
r_{\mathrm{gộp}}
=\frac{\sum_j N_j}{\sum_j\Delta t_j}.
\]

Nếu Web và App hoạt động **song song trong cùng một giờ**, không được cộng “1 giờ Web + 1 giờ App” thành 2 **giờ lịch** để tính thông lượng toàn nền tảng. Chỉ cộng thời gian kiểu này nếu mẫu số chủ ý là **kênh-giờ**, **máy-giờ**, **nhân công-giờ** hoặc tổng thời gian phơi nhiễm tương tự.

### Phân biệt với tốc độ tăng trưởng

Trong ngôn ngữ kinh doanh, “tốc độ tăng trưởng” thường là **thay đổi tương đối giữa hai kỳ**:

\[
g=\frac{X_{\mathrm{sau}}-X_{\mathrm{trước}}}
{X_{\mathrm{trước}}}\times100\%.
\]

Nếu booking hoàn tất tăng từ **400 trong tháng trước** lên **450 trong tháng sau**, mức tăng tuyệt đối là **50 booking**, còn tăng trưởng tháng qua tháng là \(50/400=12,5\%\).

**12,5%/tháng theo nghĩa thay đổi tương đối qua kỳ** không cùng đơn vị với **12 booking/giờ** theo nghĩa thông lượng. Khi so sánh tháng 28, 30 và 31 ngày, cần cân nhắc chuẩn hóa theo **booking/ngày**, giờ hoạt động hoặc yếu tố mùa vụ; tăng tổng chỉ vì kỳ dài hơn không chứng minh năng suất tăng.

## 7. Chỉ số trên mỗi đơn vị: chuẩn hóa theo đối tượng có ý nghĩa

Một chỉ số trên mỗi đơn vị có dạng:

\[
q=\frac{\text{tổng kết quả}}
{\text{tổng đơn vị chuẩn hóa}}\times c,
\]

với \(c\) là hệ số hiển thị 1, 100, 1.000, v.v.

| Chỉ số | Phép tính từ dữ liệu minh họa | Kết quả |
| --- | --- | --- |
| Booking hoàn tất trên người chuyển đổi | \(450/340\) | khoảng **1,32 booking/người chuyển đổi** |
| GMV hoàn tất trên người đủ điều kiện | \(105.000.000/3.000\) | **35.000 VND/người** |
| Phiếu hỗ trợ trên 1.000 booking hoàn tất | \(60/450\times1.000\) | **133,33 phiếu/1.000 booking** |
| Phiếu hỗ trợ Web trên 1.000 booking | \(18/150\times1.000\) | **120 phiếu/1.000 booking** |
| Phiếu hỗ trợ App trên 1.000 booking | \(42/300\times1.000\) | **140 phiếu/1.000 booking** |

Một booking có thể phát sinh nhiều phiếu hỗ trợ. Vì vậy **phiếu/booking** không bắt buộc nằm trong khoảng 0 đến 1. Trái lại, **tỷ lệ booking có ít nhất một phiếu** phải lấy **số booking duy nhất có phiếu / tổng booking**, và nằm trong 0–100%.

Chỉ số chuẩn hóa giúp so sánh những nhóm khác nhau về quy mô: lỗi/triệu yêu cầu, chi phí/booking, số yêu cầu xử lý/nhân viên, GMV/người dùng. Nhưng chọn mẫu số là một quyết định về **ý nghĩa nghiệp vụ**. Nếu bỏ booking hủy khỏi mẫu số phiếu hỗ trợ, phép đo có thể không đại diện cho toàn bộ trải nghiệm hỗ trợ. Cần mô tả rõ tập phiếu và tập booking tương ứng.

**Lưu ý:** AOV = GMV / số booking là **trung bình** và cũng là **VND trên một booking**. Tốc độ booking/giờ cũng là **chỉ số trên một đơn vị thời gian**. Không cần ép mỗi metric thuộc đúng một loại, nhưng cần ghi đúng đơn vị và phạm vi.

## 8. Tính chỉ số bằng SQL, Python hoặc R

Dù công cụ khác nhau, các công thức phải dùng **cùng một bản đặc tả**. SQL nên lấy dữ liệu ở đúng cấp quan sát: một người cho tỷ lệ chuyển đổi, một booking cho tổng GMV, một phiếu cho số phiếu. Nếu nối một booking với nhiều dòng phiếu rồi cộng trực tiếp GMV, booking sẽ bị **nhân bản**.

### 8.1. PostgreSQL: tổng hợp từ các hàng đã kiểm tra

Trong ví dụ sau, **VALUES chỉ chứa dữ liệu giả lập phần 2**, đã được xác nhận loại trùng và đủ thời gian theo dõi. Với dữ liệu thật, số đếm này phải được xây từ các bảng nguồn theo các điều kiện nghiệp vụ đã thống nhất.

~~~sql
WITH by_channel AS (
    SELECT *
    FROM (VALUES
        ('Web', 1000, 120, 150, 50, 30000000::numeric, 18),
        ('App', 2000, 220, 300, 30, 75000000::numeric, 42)
    ) AS x(
        channel, eligible_users, converted_users,
        completed_bookings, cancelled_bookings,
        completed_gmv_vnd, support_tickets
    )
), report_rows AS (
    SELECT * FROM by_channel
    UNION ALL
    SELECT
        'Toan bo',
        SUM(eligible_users),
        SUM(converted_users),
        SUM(completed_bookings),
        SUM(cancelled_bookings),
        SUM(completed_gmv_vnd),
        SUM(support_tickets)
    FROM by_channel
)
SELECT
    channel,
    completed_bookings,
    completed_gmv_vnd,
    ROUND(
        completed_gmv_vnd / NULLIF(completed_bookings, 0), 2
    ) AS avg_gmv_per_completed_booking_vnd,
    ROUND(
        converted_users::numeric / NULLIF(eligible_users, 0), 4
    ) AS conversion_rate,
    ROUND(
        cancelled_bookings::numeric
        / NULLIF(cancelled_bookings + completed_bookings, 0), 4
    ) AS cancellation_rate,
    ROUND(
        1000.0 * support_tickets / NULLIF(completed_bookings, 0), 2
    ) AS tickets_per_1000_completed
FROM report_rows
ORDER BY CASE WHEN channel = 'Toan bo' THEN 1 ELSE 0 END, channel;
~~~

Tỷ lệ SQL được xuất dưới dạng thập phân: **0,1133** tương ứng **11,33%**. Khi đưa sang bảng tính, chọn định dạng Percentage đúng một lần; nếu đã nhân 100 rồi lại định dạng Percentage thì kết quả bị tăng sai 100 lần.

**NULLIF** ngăn chia cho 0. Kết quả không xác định do mẫu số bằng 0 nên để **NULL/N/A**, không tự thay bằng 0%. Ví dụ dùng cú pháp PostgreSQL; cách ép kiểu và làm tròn có thể khác ở hệ quản trị khác.

### 8.2. Python: kiểm tra số gộp

~~~python
rows = [
    {"channel": "Web", "eligible": 1000, "converted": 120,
     "completed": 150, "cancelled": 50,
     "gmv_vnd": 30_000_000, "tickets": 18},
    {"channel": "App", "eligible": 2000, "converted": 220,
     "completed": 300, "cancelled": 30,
     "gmv_vnd": 75_000_000, "tickets": 42},
]

fields = ("eligible", "converted", "completed",
          "cancelled", "gmv_vnd", "tickets")
total = {field: sum(row[field] for row in rows) for field in fields}

aov = total["gmv_vnd"] / total["completed"]
conversion = total["converted"] / total["eligible"]
cancellation = total["cancelled"] / (
    total["cancelled"] + total["completed"]
)
tickets_per_1000 = total["tickets"] / total["completed"] * 1000

print(f"Completed: {total['completed']}")
print(f"GMV: {total['gmv_vnd']:,} VND")
print(f"AOV: {aov:,.2f} VND/booking")
print(f"Conversion: {conversion:.2%}")
print(f"Cancellation: {cancellation:.2%}")
print(f"Tickets: {tickets_per_1000:.2f} / 1000 bookings")
~~~

Kết quả kỳ vọng: **450** booking hoàn tất; **105.000.000 VND** GMV; AOV **233.333,33 VND/booking**; chuyển đổi **11,33%**; tỷ lệ hủy **15,09%**; phiếu hỗ trợ **133,33/1.000 booking**.

### 8.3. R: cùng đại lượng, cùng mẫu số

~~~r
d <- data.frame(
  channel = c("Web", "App"),
  eligible = c(1000, 2000),
  converted = c(120, 220),
  completed = c(150, 300),
  cancelled = c(50, 30),
  gmv_vnd = c(30000000, 75000000),
  tickets = c(18, 42)
)

completed <- sum(d$completed)
converted <- sum(d$converted)
eligible <- sum(d$eligible)
cancelled <- sum(d$cancelled)

cat(sprintf("AOV: %.2f VND/booking\n",
            sum(d$gmv_vnd) / completed))
cat(sprintf("Conversion: %.2f%%\n",
            100 * converted / eligible))
cat(sprintf("Cancellation: %.2f%%\n",
            100 * cancelled / (completed + cancelled)))
cat(sprintf("Tickets/1000 bookings: %.2f\n",
            1000 * sum(d$tickets) / completed))
~~~

Nếu SQL, Python và R cho số liệu khác nhau, cần kiểm tra trước hết **định nghĩa chỉ số, cấp dữ liệu, lọc điều kiện, khử trùng, múi giờ, ngày chốt và cách xử lý giá trị thiếu**, rồi mới kiểm tra thuật toán. Không nên thay đổi mẫu số chỉ để kết quả giống mong đợi.

## 9. Vai trò của các họ chỉ số trong phân tích sâu

### Khám phá dữ liệu và phân khúc

Tổng phiếu hỗ trợ cho thấy **khối lượng vận hành**; phiếu trên 1.000 booking cho thấy mật độ vấn đề sau khi chuẩn hóa theo lượng booking; tỷ lệ booking duy nhất có phiếu cho biết phần trăm booking chịu ảnh hưởng. Cả ba đáng xem khi đánh giá Web và App.

Phân khúc có ít quan sát dễ xuất hiện tỷ lệ dao động mạnh. Phải đưa **cỡ mẫu**, phân phối và độ bất định vào báo cáo. Mối liên hệ giữa kênh với tỷ lệ cũng không chứng minh kênh **gây ra** chênh lệch: cơ cấu khách hàng, sản phẩm hoặc giá có thể khác nhau.

### Kiểm định giả thuyết và A/B test

Nếu giao diện B được thử nghiệm so với A:

- **Tổng số booking** thể hiện khối lượng nhưng bị ảnh hưởng bởi quy mô nhóm.
- **Tỷ lệ chuyển đổi người dùng** phù hợp hơn khi câu hỏi là “phân B có làm tăng xác suất chuyển đổi so với phân A không?” và đơn vị phân ngẫu nhiên là người.
- **Chênh lệch điểm phần trăm**, khoảng tin cậy và quy mô mẫu giúp đánh giá độ bất định.
- **Tốc độ lỗi mỗi nghìn yêu cầu** hoặc **phiếu hỗ trợ trên booking** có thể là chỉ số an toàn.

Một thử nghiệm có phân nhóm ngẫu nhiên đúng và định nghĩa cửa sổ quan sát nhất quán có thể hỗ trợ ước lượng tác động do **việc được phân vào** A/B. Nếu lọc bỏ người không nhìn thấy B sau phân nhóm, sẽ đổi quần thể và có thể làm mất tính hợp lệ của so sánh.

### Dự báo

Khi lập kế hoạch nhân sự, cần phân biệt mục tiêu dự báo **tổng booking/ngày** với dự báo **booking/giờ cao điểm**. Khi đánh giá chất lượng sản phẩm, có thể cần dự báo **tỷ lệ hủy** hoặc **phiếu hỗ trợ/1.000 booking**.

Đặc tả trước **đại lượng dự báo, chân trời thời gian, nguồn dữ liệu được phép biết tại thời điểm dự báo và cách đo sai số**. Chia tập kiểm tra theo thứ tự thời gian; so sánh dự báo với mô hình cơ sở. Không trộn các tuần tương lai vào tập huấn luyện hoặc tự suy ra dự báo tổng bằng nhân hai dự báo riêng mà không kiểm tra sai số và mối liên hệ giữa chúng.

## 10. Bảng kiểm chất lượng KPI

| Câu hỏi | Lỗi thường gặp | Cách phòng tránh |
| --- | --- | --- |
| Tử số và mẫu số cùng **đơn vị quan sát**? | Booking hoàn tất / lượt xem nhưng gọi là “tỷ lệ người chuyển đổi” | Chốt đơn vị người, booking, phiên hoặc yêu cầu |
| Tử số là **tập con** nếu gọi là tỷ lệ? | Gọi số phiếu/booking là phần trăm booking có phiếu | Muốn tỷ lệ phải đếm booking duy nhất có phiếu |
| Tổng có **cộng được**? | Cộng người duy nhất của các ngày thành người duy nhất của tháng | Đếm duy nhất trên toàn cửa sổ nếu có trùng |
| Có **join nhân bản** dữ liệu? | Nối booking với nhiều phiếu rồi SUM GMV | Tổng hợp ở đúng grain trước khi nối |
| Trung bình/tỷ lệ gộp có đúng **trọng số**? | Lấy trung bình đơn giản % của các kênh | Cộng đúng tử và mẫu, sau đó chia |
| Các nhóm có cùng **cửa sổ quan sát**? | So sánh booking mới chưa đủ thời gian kết cục với booking cũ | Chốt thời gian theo dõi và độ trễ cập nhật |
| Mẫu số **thời gian** là gì? | Một nhóm dùng giờ hoạt động, nhóm kia dùng giờ lịch | Định nghĩa giờ lịch, giờ máy chạy hoặc phơi nhiễm |
| Có nhầm **điểm phần trăm** với phần trăm tương đối? | 10% thành 12% được ghi “tăng 2%” | Ghi +2 điểm phần trăm, +20% tương đối |
| Mẫu số bằng 0 hoặc thiếu? | Hiển thị 0% khi không có đối tượng đủ điều kiện | Giữ NULL/N/A kèm lý do |
| Tên chỉ số đúng bản chất? | Gọi GMV là doanh thu thuần | Ghi giá trị giao dịch hoàn tất; xác định phí, hoàn tiền nếu đo doanh thu |
| Có khác biệt cơ cấu nhóm? | KPI toàn hệ thống tăng nên kết luận mọi phân khúc đều tốt hơn | Xem tỷ trọng phân khúc, cân nhắc hiệu ứng cơ cấu |

### Mẫu đặc tả chỉ số/KPI

Trước khi tạo dashboard hoặc notebook, ghi lại:

1. **Tên và mục đích kinh doanh:** ví dụ tỷ lệ chuyển đổi người dùng đủ điều kiện trong 7 ngày.
2. **Tử số, mẫu số và đơn vị đo:** người duy nhất chuyển đổi / người duy nhất đủ điều kiện; hiển thị %.
3. **Quần thể và cấp quan sát:** người được tuyển chọn vào cohort, mỗi người một dòng.
4. **Mốc thời gian:** thời điểm đủ điều kiện, cửa sổ 7 ngày, múi giờ và ngày chốt.
5. **Quy tắc ngoại lệ:** người không tương tác, booking đang chờ, dữ liệu thiếu, bản ghi trùng.
6. **Nguồn dữ liệu và người phụ trách:** bảng nguồn, truy vấn, lịch cập nhật, đối soát.
7. **Phân nhóm và độ bất định:** kênh, khu vực, nhóm A/B, cỡ mẫu, khoảng tin cậy khi cần.
8. **Ngưỡng quyết định và giới hạn:** mức tác động đáng quan tâm, chỉ số an toàn, những gì phép đo chưa chứng minh.

Một KPI tốt cần cho phép **hai người phân tích độc lập tạo ra cùng kết quả** từ cùng dữ liệu và cùng ngày chốt.

## 11. Bài tập thực hành và tự đối chiếu

### Đề bài

**Bài 1.** Chọn họ chỉ số thích hợp cho từng câu hỏi: (a) tổng giá trị booking hoàn tất; (b) giá trị bình quân của một booking hoàn tất; (c) phần trăm người dùng hoàn tất ít nhất một booking; (d) số yêu cầu hoàn tất mỗi phút; (e) số lỗi trên 1.000 yêu cầu.

**Bài 2.** Dùng bảng Web/App ở mục 2 để tính: tổng GMV; AOV toàn hệ thống; tỷ lệ chuyển đổi chung; tỷ lệ hủy chung; số phiếu hỗ trợ trên 1.000 booking hoàn tất. Vì sao không lấy trung bình đơn giản của hai tỷ lệ hủy?

**Bài 3.** Ca A xử lý 45 booking trong 3 giờ, ca B xử lý 30 booking trong 2 giờ; hai ca **không chồng lấn**. Tính tốc độ của mỗi ca và tốc độ gộp. Nếu hai ca thực tế chạy **đồng thời** trên hai hệ thống khác nhau, điều gì phải làm rõ trước khi gộp?

**Bài 4.** Một tỷ lệ chuyển đổi tăng từ 8% lên 10%. Tính chênh lệch **điểm phần trăm** và mức tăng **tương đối**. Nếu tổng booking tăng từ 300 lên 360 giữa hai kỳ cùng độ dài, mức tăng tuyệt đối và tăng tương đối là bao nhiêu?

**Bài 5.** Giám đốc vận hành nói “App có nhiều phiếu hỗ trợ hơn Web, vậy App chắc chắn kém chất lượng”. Hãy tính hai chỉ số liên quan và giải thích vì sao chưa đủ chứng minh quan hệ nhân quả.

### Tự đối chiếu

1. **Bài 1:** (a) tổng, đơn vị VND; (b) trung bình GMV/số booking hoàn tất, đơn vị VND/booking; (c) tỷ lệ người hoàn tất / người đủ điều kiện; (d) tốc độ yêu cầu/phút; (e) lỗi/1.000 yêu cầu. Lỗi có thể nhiều hơn số yêu cầu có ít nhất một lỗi.
2. **Bài 2:** GMV **105.000.000 VND**; AOV khoảng **233.333,33 VND/booking**; chuyển đổi **11,33%**; hủy **15,09%**; phiếu **133,33/1.000 booking**. Mẫu số hủy Web là 200, App là 330 nên các nhóm không có trọng số bằng nhau.
3. **Bài 3:** Ca A \(45/3=15\) booking/giờ, ca B \(30/2=15\) booking/giờ; gộp \(75/5=15\) booking/giờ. Nếu chạy đồng thời, cần biết mục tiêu là **booking/giờ lịch toàn hệ thống** hay **booking/máy-giờ**, cùng vùng thời gian quan sát.
4. **Bài 4:** \(10\%-8\%=+2\) điểm phần trăm; \((10\%-8\%)/8\%=25\%\) tương đối. Booking tăng **60** và tương đối **20%**.
5. **Bài 5:** App có **42 phiếu**, Web **18 phiếu**; về mật độ App có **140**, Web **120 phiếu/1.000 booking hoàn tất**. Nên xem thêm tỷ lệ **booking duy nhất có phiếu**, loại phiếu, mức nghiêm trọng và độ bất định. Sự khác biệt có thể phản ánh cơ cấu khách, sản phẩm hoặc ghi nhận dữ liệu khác nhau; chưa đủ khẳng định kênh là nguyên nhân.

## Kết luận

**Tổng** đo quy mô; **trung bình** đo giá trị bình quân; **tỷ lệ** đo phần của tập đủ điều kiện; **tốc độ** đo lượng sự kiện theo thời gian; **chỉ số trên mỗi đơn vị** chuẩn hóa kết quả theo mẫu số thích hợp. Công thức có thể giống hoặc giao nhau, nhưng ý nghĩa phụ thuộc vào **đơn vị quan sát, tập dữ liệu, tử số, mẫu số, thời gian và quy tắc xử lý dữ liệu**. Đặc tả rõ những thành phần này giúp SQL, bảng tính, Python và R cùng phục vụ một câu hỏi kinh doanh và tạo nền tảng cho kiểm định, phân khúc, dự báo và khuyến nghị có căn cứ.
