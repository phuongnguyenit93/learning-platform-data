# Đối chiếu dữ liệu funnel với phản hồi hoặc nghiên cứu định tính

> **Chương:** Funnel và chuyển đổi  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Một chỗ rơi trên funnel chưa phải lý do người dùng bỏ cuộc

Một dashboard cho thấy **chỉ 48,39%** người dùng đã xem chi tiết tài sản tiếp tục bắt đầu đặt thuê. Nhóm sản phẩm có thể lập tức đề nghị đổi màu nút **“Đặt ngay”**, giảm số bước biểu mẫu, hoặc chạy khuyến mại.

Nhưng funnel mới trả lời tương đối tốt **“người dùng dừng ở giai đoạn nào?”**; nó chưa cho biết:

- Người dùng **không muốn thuê** hay **muốn nhưng không hiểu điều kiện cọc**?
- Một thao tác không được ghi nhận là **không xảy ra**, hay do lỗi event tracking?
- Người dùng đang **so sánh nhiều tài sản** và sẽ quay lại qua một thiết bị khác?
- Người dùng bấm đặt thuê nhưng **hết hàng**, giá thay đổi, hay gặp lỗi thanh toán?
- Chỉ số gộp có che một vấn đề riêng ở **mobile web** hay không?

Ngược lại, phỏng vấn một người nói “mình không hiểu chính sách hủy” cũng **không chứng minh** toàn bộ người rơi ở bước ấy gặp cùng khó khăn.

Bài học này kết hợp:

1. **Dữ liệu định lượng:** sự kiện theo trình tự, số người tới từng bước, tỷ lệ chuyển đổi, điểm rơi theo thiết bị.
2. **Bằng chứng định tính:** phỏng vấn, usability test, ghi chú hỗ trợ, phản hồi mở, quan sát hành vi.
3. **Đối chiếu/triangulation:** xem hai nguồn **ủng hộ, bổ sung, mâu thuẫn hoặc chưa đủ** đối với từng giả thuyết.
4. **Quyết định tiếp theo:** phân biệt sửa tracking, nghiên cứu thêm, cải thiện UX, hay thiết kế thử nghiệm nhân quả.

**Toàn bộ sự kiện, người dùng, thời gian, số đếm, trích dẫn và kết quả nghiên cứu trong bài đều là dữ liệu học tập giả định. Không có phỏng vấn người thật hay số liệu thực của doanh nghiệp.**

### Kết quả học tập

Sau bài, bạn có thể:

- Chốt định nghĩa một **strict sequential funnel** cùng cohort, event time và cửa sổ follow-up.
- Phân biệt **tỷ lệ bước**, **tỷ lệ tích lũy**, **drop-off theo số tuyệt đối** và **drop-off có điều kiện**.
- Dựng bảng số liệu kiểm tra được theo **mobile web/desktop web**.
- Thiết kế mẫu nghiên cứu định tính theo **điểm rơi**, không chỉ tìm người dùng thành công.
- Mã hóa chủ đề có dẫn chứng, tách **ngôn từ người dùng** khỏi **diễn giải của nhà phân tích**.
- Kết hợp hai nguồn thành **giả thuyết kiểm chứng được**, không nhầm prevalence trong mẫu phỏng vấn với tỷ lệ trên quần thể.
- Nhận diện sai lệch do tracking, selection, nonresponse, device mix, mùa vụ và thời gian chưa đủ theo dõi.
- Tái lập phép tính bằng Python/R và thiết kế truy vấn SQL đúng grain.
- Đề xuất hành động với guardrails, owner, mức độ chắc chắn và kế hoạch đo hiệu quả.

## 2. Câu hỏi kinh doanh cụ thể và đơn vị quan sát

Câu hỏi xuyên suốt:

> “Trong những người dùng bắt đầu xem kết quả tìm kiếm tài sản cho thuê đầu tháng 8/2026, họ dừng nhiều nhất ở bước nào, vì sao bước xem chi tiết → bắt đầu đặt thuê trên mobile web thấp hơn desktop, và nên ưu tiên kiểm tra nguyên nhân nào trước khi sửa sản phẩm?”

**Đơn vị phân tích chính:** một **người dùng hợp lệ** (`user_id`), được đưa vào cohort theo **lần đầu có sự kiện `search_results_viewed`** trong kỳ đăng ký funnel.

Không đếm page view, click hoặc session thô như các user riêng biệt. Một user có thể xem 12 listing, quay lại 3 lần hoặc retry một event, nhưng chỉ góp **tối đa một lần** vào mỗi bước của strict sequential funnel này.

### Phạm vi minh họa

| Thành phần | Quy tắc |
| --- | --- |
| **Cửa sổ vào cohort** | `[01/08/2026 00:00+07, 08/08/2026 00:00+07)` |
| **t0** | Thời điểm `search_results_viewed` đầu tiên của user trong cửa sổ |
| **Follow-up** | Từng user có **7×24 giờ** kể từ t0 để đi qua các bước |
| **Nguồn event** | Canonical, đã khử retry theo `event_id`, xử lý conflict/late |
| **Timezone báo cáo** | `Asia/Ho_Chi_Minh`; timestamp lưu dưới dạng offset-aware |
| **Thiết bị** | `device_group` gắn tại **entry t0**: Mobile web hoặc Desktop web |
| **Eligibility** | Người dùng thật, không bot/test; danh tính ổn định trong cửa sổ |
| **Maturity/cutoff** | `data_as_of=16/08/2026 00:00+07`, giả định nguồn hoàn chỉnh sau tối đa 24 giờ trễ |
| **KPI đầu ra** | `rental_confirmed` trong cửa sổ và sau các bước đúng thứ tự |
| **Mục tiêu** | Phân tích funnel và sinh giả thuyết; **không tự kết luận nhân quả** |

Người vào sát **07/08 23:59+07** có đủ 7 ngày tới sát **14/08 23:59+07**, rồi tối đa 24 giờ trễ tới sát **15/08 23:59+07**. Cutoff 16/08 trong ví dụ đủ cho tất cả user, **với điều kiện** pipeline và các nguồn thật sự đầy đủ như giả định.

Không lấy user vào cohort ngày 14/08 rồi tính conversion 7 ngày ngay cutoff 16/08: kết quả sẽ thiên lệch do **right censoring**.

## 3. Năm bước funnel và cách định nghĩa một người “đạt bước”

Funnel được thiết kế thành **năm mốc theo thứ tự**, không chỉ là năm số lượt event độc lập:

| Mốc | Event canonical | Ý nghĩa sản phẩm |
| --- | --- | --- |
| **S0 — Entry** | `search_results_viewed` | Đã xem danh sách kết quả |
| **S1 — Detail** | `listing_detail_viewed` | Đã xem chi tiết một tài sản |
| **S2 — Booking** | `booking_started` | Đã chủ động bắt đầu đặt thuê |
| **S3 — Payment** | `payment_submitted` | Đã gửi yêu cầu thanh toán |
| **S4 — Confirmed** | `rental_confirmed` | Đã nhận xác nhận đặt thuê hợp lệ |

### Strict sequential logic

Một user đạt S2 chỉ khi có chuỗi:

\[
t_0<t_1<t_2<t_0+7d
\]

với `S0` tại \(t_0\), `S1` tại \(t_1\) và `S2` tại \(t_2\). Tương tự, đạt S4 yêu cầu S0→S1→S2→S3→S4 **đúng thứ tự trong 7 ngày**.

Nếu nhiều event có đúng cùng timestamp và không có thứ tự tin cậy, cần **tie-breaker/sequence ID** hoặc báo anomaly; không tự cho một click S4 trước S2 rồi tính thành hợp lệ.

**Một user đạt bước sau đương nhiên được tính ở tất cả bước trước** theo định nghĩa này. Vì vậy:

\[
N_0\ge N_1\ge N_2\ge N_3\ge N_4.
\]

Đây là **funnel theo người**, không phải số đơn hay GBV. Một user có nhiều đơn vẫn chỉ một người confirmed trong KPI này.

### Không lẫn event với state nghiệp vụ

`payment_submitted` là **gửi yêu cầu**, chưa chắc thanh toán thành công. `rental_confirmed` chỉ nên được phát sau khi order state machine xác nhận hợp lệ. Nếu cần phân tích `payment_failed` hoặc `availability_rejected`, thêm các event chẩn đoán riêng, **không tự đổi tên S3/S4**.

## 4. Bộ dữ liệu định lượng xuyên suốt: 1.000 user

Dữ liệu giả định đã qua kiểm tra danh tính, trình tự event, tính đầy đủ và 7 ngày follow-up. Con số là **distinct users** đạt từng mốc, không phải số raw deliveries.

| Thiết bị tại entry | S0: Search | S1: Detail | S2: Booking | S3: Payment | S4: Confirmed |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Mobile web** | **700** | **420** | **168** | **84** | **50** |
| **Desktop web** | **300** | **200** | **132** | **96** | **76** |
| **Tổng** | **1.000** | **620** | **300** | **180** | **126** |

Kiểm tra cộng hàng:

\[
700+300=1.000;\quad 420+200=620;\quad
168+132=300;\quad 84+96=180;\quad 50+76=126.
\]

Kiểm tra funnel hợp lệ:

\[
1.000\ge620\ge300\ge180\ge126;
\]

\[
700\ge420\ge168\ge84\ge50;
\qquad
300\ge200\ge132\ge96\ge76.
\]

Tất cả tỷ lệ và biểu đồ trong bài dùng **chính bảng 1.000 user này**. Những ví dụ giả định riêng về research design không được cộng thêm vào số funnel.

**Đây là bảng aggregate**, không phải 1.000 dòng raw event thật. Các đoạn Python sẽ tạo **user flags giả định nhất quán** để đối soát; SQL minh họa cách xây flags từ event log trong production.

## 5. Ba cách đo conversion trả lời ba câu hỏi khác nhau

Gọi \(N_j\) là số user đạt mốc \(S_j\).

### 5.1. Chuyển đổi có điều kiện giữa hai bước liền nhau

\[
c_j=\frac{N_j}{N_{j-1}},\quad j=1,\dots,4.
\]

Nó trả lời: **trong những user đã tới bước trước, bao nhiêu phần trăm đi tiếp đúng thứ tự?**

### 5.2. Chuyển đổi tích lũy từ entry

\[
C_j=\frac{N_j}{N_0}.
\]

Nó trả lời: **trong toàn bộ 1.000 người bắt đầu tìm kiếm, bao nhiêu phần trăm đi tới mốc \(j\)?**

### 5.3. Drop-off theo số người và có điều kiện

\[
D_j=N_{j-1}-N_j,\qquad
d_j=\frac{D_j}{N_{j-1}}=1-c_j.
\]

- `D_j`: số user **không đạt bước kế trong cửa sổ 7 ngày**, không mặc nhiên “rời sản phẩm vĩnh viễn”.
- `d_j`: tỷ lệ không đạt bước kế **trong số đã đến bước trước**.

**Không so trực tiếp số drop 380 tại S0→S1 với tỷ lệ drop 51,61% tại S1→S2 rồi nói cả hai cùng là “nơi rơi lớn nhất”**. Một đại lượng là **số người tuyệt đối**, đại lượng kia là **tỷ lệ có điều kiện**.

## 6. Kết quả tổng funnel: hai “điểm rơi lớn nhất” tùy thước đo

| Chặng | Đầu chặng | Cuối chặng | Conversion bước | Drop tuyệt đối | Drop có điều kiện |
| --- | ---: | ---: | ---: | ---: | ---: |
| **S0→S1: Search→Detail** | 1.000 | 620 | **62,00%** | **380** | **38,00%** |
| **S1→S2: Detail→Booking** | 620 | 300 | **48,39%** | **320** | **51,61%** |
| **S2→S3: Booking→Payment** | 300 | 180 | **60,00%** | **120** | **40,00%** |
| **S3→S4: Payment→Confirmed** | 180 | 126 | **70,00%** | **54** | **30,00%** |

Tỷ lệ tích lũy:

| Mốc | S0 | S1 | S2 | S3 | S4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Users** | 1.000 | 620 | 300 | 180 | 126 |
| **% từ entry** | 100% | 62% | 30% | 18% | **12,60%** |

Hai kết luận đều đúng:

1. **S0→S1** có số user không đi tiếp lớn nhất: **380**.
2. **S1→S2** có tỷ lệ drop có điều kiện cao nhất: **51,61%**.

Nhưng không phải mọi người xem danh sách đều có ý định đặt thuê. Việc họ **không vào chi tiết** có thể là hành vi tìm hiểu thông thường, thiếu kết quả phù hợp, hết hàng, giá không hấp dẫn, hoặc sự kiện `listing_detail_viewed` bị thiếu.

Đừng quyết định tối ưu trước khi hiểu **kỳ vọng hành vi**, độ tin cậy tracking và giá trị sản phẩm của từng chặng.

## 7. Theo thiết bị: mobile yếu rõ nhất ở chặng nào?

| Chặng | Mobile web | Desktop web | Chênh mobile − desktop |
| --- | ---: | ---: | ---: |
| S0→S1 | 420/700 = **60,00%** | 200/300 = **66,67%** | **−6,67 pp** |
| **S1→S2** | **168/420 = 40,00%** | **132/200 = 66,00%** | **−26,00 pp** |
| S2→S3 | 84/168 = **50,00%** | 96/132 = **72,73%** | **−22,73 pp** |
| S3→S4 | 50/84 ≈ **59,52%** | 76/96 ≈ **79,17%** | **−19,64 pp** |
| **S0→S4** | **50/700 ≈ 7,14%** | **76/300 ≈ 25,33%** | **−18,19 pp** |

Điểm ưu tiên khảo sát hợp lý trong ví dụ là **S1→S2 trên mobile**, vì:

- Có **420 mobile users** đã xem chi tiết.
- Chỉ **168** bắt đầu booking, drop **252/420 = 60%**.
- Desktop cùng chặng đạt **66%** (cao hơn mobile **26 pp**).

**Nhưng sự khác biệt chưa chứng minh lỗi giao diện mobile.** Người dùng ở hai nhóm có thể khác về nhu cầu, kênh thu hút, vị trí, độ tuổi thiết bị, kết nối mạng, loại tài sản hoặc độ sẵn có hàng. Đây là **tín hiệu cần kiểm tra**, không phải causal lift có thể thu được bằng một thay đổi nút.

### Điểm rơi sau booking cũng đáng theo dõi

Mobile chỉ có **84/168 = 50%** tiếp tục gửi thanh toán, thấp hơn desktop **96/132 ≈72,73%**. Khi phỏng vấn, cần dành mẫu cho người **đã bắt đầu booking nhưng chưa gửi thanh toán**, thay vì chỉ hỏi người rơi ở trang chi tiết.

## 8. Lỗi mẫu số và lỗi “tỷ lệ rơi” có thể đổi cả câu chuyện

Với chặng S1→S2:

- **Conversion bước** = \(300/620 \approx48,39\%\).
- **Drop có điều kiện** = \(320/620 \approx51,61\%\).
- **Tỷ lệ booking từ entry** = \(300/1.000=30\%\).
- **Drop tuyệt đối** = \(620-300=320\) user.

Đừng viết “70% người vào trang chi tiết rời bỏ” chỉ vì booking-to-entry = 30%; 70% đó dùng **mẫu số S0**, không phải S1.

Tương tự, việc một user tạo **5 `listing_detail_viewed` events** trước booking không làm conversion **số user** tăng 5 lần. Nếu cần nghiên cứu mức độ duyệt listing, hãy đo riêng **số listing/user**, **unique listing/user**, **số lần quay lại**, nhưng không tự thay grain của funnel.

## 9. Định tính giúp tìm *cơ chế có thể xảy ra*, không tự đo tần suất trên quần thể

Dữ liệu funnel thường không cho biết:

- Người dùng hiểu “tiền cọc” là khoản hoàn lại hay phí cộng?
- Chính sách hủy hiển thị ở đâu, dễ tìm và dễ đọc không?
- Người dùng không bấm booking vì chưa rõ khu vực giao nhận hay vì hết lịch?
- Lỗi payment redirect có thật xảy ra hay chỉ là ghi thiếu event?
- Trong một buổi thao tác, họ dừng lại để hỏi người thân hay không có nhu cầu thuê thật?

Các phương pháp định tính bổ sung:

| Phương pháp | Hữu ích nhất để tìm hiểu | Điểm cần cảnh giác |
| --- | --- | --- |
| **Phỏng vấn bán cấu trúc** | Kỳ vọng, ngôn ngữ, quyết định, cảm nhận rủi ro | Trí nhớ sai, diễn giải sau sự kiện |
| **Usability test quan sát thao tác** | Không tìm thấy CTA, nhầm phí, lỗi tương tác | Môi trường thử có thể khác sử dụng tự nhiên |
| **Think-aloud có điều tiết** | Người dùng nghĩ gì tại bước khó | Có thể làm họ thao tác khác bình thường |
| **Ticket hỗ trợ/chất lượng cuộc gọi** | Chủ đề lỗi và từ ngữ người dùng thật dùng | Chỉ gồm người chủ động liên hệ |
| **Câu trả lời mở sau hành trình** | Tín hiệu rộng để gợi ý chủ đề | Self-selection, gợi ý trong câu hỏi |
| **Session replay được phép** | Vị trí dừng, lỗi hiển thị, tương tác lặp | Không giải thích chắc động cơ; cần bảo vệ riêng tư |

**Không dùng tần suất mã định tính trên mẫu tuyển chọn có chủ đích để ước lượng tỷ lệ người dùng toàn bộ sản phẩm.** Một phỏng vấn hữu ích vì **độ sâu cơ chế**, không thay thế khảo sát xác suất/định lượng khi cần prevalence.

## 10. Thiết kế nghiên cứu: chọn người theo đúng chặng rơi, không chỉ hỏi người phàn nàn

Giả sử nhóm nghiên cứu tiến hành **16 buổi phỏng vấn có điều tiết**, mỗi buổi 25–35 phút, được chọn **có chủ đích** từ cùng cohort 1.000 user sau khi cửa sổ 7 ngày đã trưởng thành.

| Nhóm tuyển chọn | Tiêu chí đúng funnel | Số người | Mục đích |
| --- | --- | ---: | --- |
| **M1** | Mobile, đã S1, **không S2** | **6** | Vì sao không bắt đầu đặt thuê |
| **M2** | Mobile, đã S2, **không S3** | **4** | Vướng ở biểu mẫu/chi phí/đi tới payment |
| **D1** | Desktop, đã S1, **không S2** | **3** | So điểm rơi cùng chặng ở thiết bị khác |
| **D2** | Desktop, đã S4 | **3** | Tìm những điều giúp hành trình thành công |
| **Tổng** | **4 ô tuyển mẫu không chồng** | **16** | Bao phủ nhiều trạng thái |

M1 được tuyển từ **252 mobile user** rơi S1→S2; M2 từ **84 mobile user** rơi S2→S3; D1 từ **68 desktop user** rơi S1→S2; D2 từ **76 desktop confirmed users**. Mẫu này **khả thi theo số đếm funnel**, nhưng không phải mẫu ngẫu nhiên đại diện.

### Nguyên tắc tuyển mẫu và đạo đức

1. Dùng tiêu chí hành vi đã chốt, xác minh **đúng user và chặng dừng**, không suy từ một event thiếu mà chưa kiểm QA.
2. Mời cả người gặp khó và **người hoàn tất**, tránh chỉ thu thập lời phàn nàn.
3. Cân đối thêm kênh acquisition, thiết bị, loại tài sản, độ dài hành trình khi đủ khả năng — không mặc định 16 người bao phủ hết các nhóm.
4. Xin **đồng ý tham gia**, giải thích mục đích, ghi âm/chia sẻ màn hình nếu có consent rõ; có quyền rút lui.
5. Không yêu cầu mật khẩu, số thẻ, mã OTP hoặc thông tin nhạy cảm trong buổi thử.
6. Ghi nhận **ai từ chối/không phản hồi**; response bias có thể làm mẫu khác quần thể.
7. Không khẳng định **“đã bão hòa chủ đề”** chỉ vì phỏng vấn đủ 16 người; saturation phụ thuộc phạm vi, mức đa dạng và chất lượng mã hóa.

Mẫu định tính giúp khám phá *vì sao có thể xảy ra*, chứ không dùng \(6/252\) để nói “chỉ 2,38% người gặp vấn đề”.

## 11. Kịch bản hỏi trung lập: từ hành vi tới diễn giải, không dẫn dắt

Một kịch bản ngắn cho nhóm **S1 nhưng không S2**:

- “Hãy kể lại lần gần nhất bạn tìm tài sản thuê, từ lúc thấy kết quả đến khi dừng.”
- “Bạn kỳ vọng thông tin gì trước khi bấm bắt đầu đặt?”
- “Bạn hiểu giá, tiền cọc, phí bổ sung và hoàn/hủy ở trang chi tiết như thế nào?”
- “Có bước nào khiến bạn không chắc nên tiếp tục không? Bạn đã làm gì tiếp theo?”
- “Bạn có tìm kiếm giải pháp ở nơi khác hoặc quay lại sau không?”
- “Nếu được thay một điều ở màn hình đó, bạn muốn thay điều gì?”

Với nhóm **S2 nhưng không S3**:

- “Bạn mong sẽ thấy gì sau khi bấm bắt đầu đặt?”
- “Ở bước nào bạn chưa chắc chắn hoặc phải quay lại? Bạn có thể mô tả điều đã thấy?”
- “Bạn có nhận ra thay đổi giá hoặc điều kiện nào không?”
- “Điều gì khiến bạn quyết định không gửi thanh toán lúc ấy?”

Với người **S4 confirmed**:

- “Thông tin nào giúp bạn yên tâm hoàn tất?”
- “Có khó khăn nào bạn đã vượt qua mà chúng tôi không nhận thấy trong dữ liệu event?”

### Tránh câu hỏi gợi ý đáp án

Không nên hỏi “Có phải bạn bỏ cuộc vì tiền cọc quá cao không?” ngay đầu buổi. Câu này **gợi sẵn nguyên nhân**. Trước tiên hỏi mở, quan sát nhiệm vụ thật, sau đó mới kiểm chứng giả thuyết cụ thể.

Cần phân biệt **khả năng nhớ lại** sau nhiều ngày với hành vi đã quan sát; ghi timestamp của màn hình/nhiệm vụ và gắn tình huống vào bước funnel tương ứng.

## 12. Từ ghi chú phỏng vấn đến codebook có thể kiểm toán

Nhà nghiên cứu cần ghi lại:

- **Participant ID ẩn danh** (P01…P16) và ô tuyển mẫu M1/M2/D1/D2.
- **Nhiệm vụ** người dùng thực hiện hoặc đã thực hiện; mốc journey được hỏi.
- **Trích lời nguyên văn hoặc hành vi quan sát**, có timestamp trong transcript/video nếu được phép.
- **Mã chủ đề** theo định nghĩa đã thống nhất; mỗi người có thể có **nhiều mã**.
- **Đánh giá chắc chắn của coder**, trường hợp không khớp, ghi chú mâu thuẫn và thay đổi codebook.
- **Diễn giải của nhóm nghiên cứu** nằm tách khỏi lời người tham gia.

Ví dụ codebook minh họa:

| Mã | Khi nào gắn | Khi nào **không** gắn |
| --- | --- | --- |
| `DEPOSIT_UNCLEAR` | Người dùng không hiểu số tiền cọc, hoàn trả hoặc thời điểm giữ cọc | Chỉ nhắc từ “cọc” mà hiểu đúng |
| `CANCEL_UNCLEAR` | Không tìm thấy hoặc hiểu sai điều kiện hoàn/hủy | Có đọc điều kiện nhưng chấp nhận chúng |
| `PICKUP_UNCLEAR` | Không rõ địa điểm, vận chuyển hoặc cách nhận/trả | Chỉ nói địa điểm xa nhưng thông tin đã rõ |
| `FEE_SURPRISE` | Mức tổng tiền ở booking khác điều người dùng kỳ vọng từ detail | Chỉ phản hồi giá cao nhưng từ đầu đã minh bạch |
| `PAYMENT_NAV_PROBLEM` | Bị mắc kẹt ở điều hướng trước khi gửi yêu cầu thanh toán | Chủ động không muốn thanh toán mà không có lỗi |
| `AVAILABILITY_RECHECK` | Phải xác minh lại ngày/giờ, tình trạng còn trống sau khi vào booking | Chỉ thay đổi kế hoạch cá nhân |
| `CLARITY_HELPFUL` | Người dùng nêu thông tin rõ ràng giúp họ tự tin đi tiếp | Người nghiên cứu tự suy rằng UI có vẻ rõ |

**Chủ đề và mã có thể cùng xuất hiện**. Không làm bảng mã “tổng số người nêu lý do” như một phép phân hoạch bắt buộc phải cộng bằng 16.

### Ví dụ trích dẫn giả định, không phải lời phỏng vấn thực

> **P03 — M1, mobile, S1 nhưng chưa S2:** “Mình thấy tiền thuê theo ngày rồi, nhưng không rõ khoản cọc sẽ được giữ đến lúc nào.”

> **P07 — M2, mobile, S2 nhưng chưa S3:** “Mình vào bước đặt mới thấy một khoản phí khác, nên quay lại kiểm tra.”

> **P10 — M2, mobile, S2 nhưng chưa S3:** “Bấm tiếp tục thì trang thanh toán tải lại, mình không biết yêu cầu đã được gửi chưa.”

> **P15 — D2, desktop confirmed:** “Phần điều kiện hoàn/hủy nằm ngay gần giá nên mình dễ so sánh rồi mới đặt.”

**Những câu trên được tác giả tự tạo để dạy cách mã hóa.** Chúng không chứng minh người dùng thực đã nói như vậy; một báo cáo thực phải dùng transcript đã có consent và dẫn nguồn phù hợp với chính sách riêng tư.

## 13. Bảng mã chủ đề theo bốn nhóm nghiên cứu

Giả sử kết quả mã hóa từ **16 tình huống mô phỏng** như sau:

| Chủ đề mã hóa | M1: mobile S1¬S2 (n=6) | M2: mobile S2¬S3 (n=4) | D1: desktop S1¬S2 (n=3) | D2: desktop S4 (n=3) |
| --- | ---: | ---: | ---: | ---: |
| `DEPOSIT_UNCLEAR` | **4** | 0 | **1** | **1** |
| `CANCEL_UNCLEAR` | **3** | 0 | **1** | 0 |
| `PICKUP_UNCLEAR` | **2** | 0 | 0 | 0 |
| `FEE_SURPRISE` | 0 | **3** | 0 | 0 |
| `PAYMENT_NAV_PROBLEM` | 0 | **2** | 0 | 0 |
| `AVAILABILITY_RECHECK` | 0 | **2** | 0 | 0 |
| `CLARITY_HELPFUL` | 0 | 0 | 0 | **2** |

Một người có thể đồng thời mang `DEPOSIT_UNCLEAR` và `CANCEL_UNCLEAR`. Vì vậy tổng các ô **không bằng 16** và **không được** chuẩn hóa mọi cột thành một phân phối 100%.

### Những kết luận định tính được phép đưa ra

- Trong **6 người M1 được tuyển có chủ đích**, **4** người nêu khó khăn về tiền cọc; đây là một **chủ đề nổi bật trong mẫu**, không là “66,7% mobile users bỏ booking vì cọc”.
- Trong **4 người M2**, có **3** người nhắc phí bổ sung và **2** người gặp vấn đề điều hướng; cả hai là **cơ chế đáng kiểm tra** ở bước S2→S3.
- Trong **3 người desktop confirmed**, **2** người nêu sự rõ ràng là hữu ích; đó là **gợi ý thiết kế**, không chứng minh việc hiển thị điều kiện rõ tạo ra conversion cao hơn.
- Một người desktop confirmed vẫn có thể nêu câu hỏi về cọc (**1/3** trong ví dụ). Nghiên cứu không nên cố kể câu chuyện rằng người thành công **không bao giờ** gặp băn khoăn.

### Những kết luận bị cấm

- “4/6 người M1 nói về cọc, suy ra 4/6×252≈168 mobile users thực rơi vì cọc.”
- “2/4 M2 gặp redirect lỗi, suy ra 50% người rơi bước này là lỗi hệ thống.”
- “Có 2 desktop confirmed thích sự rõ ràng, nên thay một dòng chữ chắc tăng 26 pp conversion.”

Mẫu cố ý chọn **người rơi nhiều hơn** và có **tỷ lệ phản hồi không xác định**; nó không phù hợp để suy prevalence bằng phép nhân mẫu lên quần thể.

## 14. Kết hợp hai nguồn: “joint display” để không kể chuyện một chiều

Một **joint display** là bảng đặt **quan sát funnel**, **chủ đề định tính**, **cách giải thích khác**, và **bước kiểm chứng** cạnh nhau.

| Giả thuyết | Tín hiệu định lượng | Tín hiệu định tính giả định | Điều chưa biết / cách bác bỏ |
| --- | --- | --- | --- |
| **H1 — Thông tin cọc/hủy chưa rõ tại detail làm một số mobile users ngần ngại** | Mobile S1→S2 **40%**, desktop **66%** | M1: `DEPOSIT_UNCLEAR` **4/6**, `CANCEL_UNCLEAR` **3/6**; D1 cũng có phản hồi tương tự | Nếu usability test cho thấy người dùng đọc hiểu đúng nhưng vẫn không muốn thuê, giả thuyết về *không rõ* sẽ yếu đi |
| **H2 — Phí cuối/giá niêm yết thiếu đồng bộ ở booking** | Mobile S2→S3 **50%**, desktop **72,73%** | M2: `FEE_SURPRISE` **3/4** | Kiểm tra log server của báo giá, price breakdown và thay đổi giá; có thể chỉ là người dùng nhạy giá dù đã hiển thị đủ |
| **H3 — Điều hướng payment mobile có lỗi** | S2→S3 ở mobile thấp | M2: `PAYMENT_NAV_PROBLEM` **2/4** | Replay được phép, frontend error monitoring, checkout response; event `payment_submitted` thiếu cũng có thể tạo drop ảo |
| **H4 — Vấn đề chủ yếu là tracking mobile, không phải hành vi** | Chênh S1→S2 **−26 pp**, nhiều bước sau cũng thấp | Phỏng vấn chưa trực tiếp phân biệt | Đối chiếu server order state, client SDK versions, event retry/delay, tỷ lệ missing theo OS |
| **H5 — Khác biệt có thể do intent/cơ cấu user và nguồn cung** | So device gộp chưa điều chỉnh channel/region/listing | Người dùng có nhắc điều kiện nhận/trả và lịch tài sản | Phân tầng acquisition, thiết bị, nguồn cung, thời gian; kiểm tra xem chênh còn trong nhóm tương đương |
| **H6 — Cải thiện hiển thị điều kiện sẽ tăng confirmed** | Funnel hiện tại **chỉ cho cơ hội tiềm năng**, chưa có effect của thay đổi | Chủ đề clarity xuất hiện ở cả dropoff và successful cases | Cần A/B đúng cohort và ITT; không tự coi H1 chứng minh H6 |

Bảng có thể nhận nhãn bằng chứng **hỗ trợ**, **bổ sung**, **mâu thuẫn**, **chưa quan sát**, thay vì “đã xác nhận/đã bác bỏ” khi dữ liệu còn mỏng.

**H1–H6 là giả thuyết**, không phải kết luận. H1 và H2 có tín hiệu ở cả hai nguồn, nhưng vẫn có nhiều cách giải thích không mang tính nhân quả.

## 15. Quy trình triangulation theo sáu bước

1. **Viết câu hỏi định lượng trước:** điểm rơi nào, mẫu số bao nhiêu, trong kênh/thiết bị nào, sau tối đa bao lâu?
2. **Kiểm QA tracking:** xác nhận event là hành vi có thật, dedup đúng, các cửa sổ đã mature; làm trước khi tuyển mẫu từ dữ liệu.
3. **Lấy mẫu định tính có chủ đích theo chặng**, bao gồm cả người hoàn tất để có contrast; ghi rõ n từng ô.
4. **Mã hóa từ hành vi/lời nói**, giữ câu hỏi mở, lưu nguồn và trường hợp phản ví dụ; nhóm nghiên cứu thống nhất codebook.
5. **Đặt hai nguồn cạnh nhau** theo đúng stage và device. Chủ đề không thể gắn vào một bước phải được ghi nhận là “không gán chắc” thay vì ép về một chặng.
6. **Chọn kiểm chứng tiếp theo**: audit log, usability test, khảo sát định lượng có thiết kế mẫu hoặc A/B test, tùy mức độ chắc chắn và tác động quyết định.

**Không chỉ tìm trích dẫn xác nhận phân tích sẵn có.** Một số người bỏ booking vì đơn giản là chưa muốn thuê; kết quả ấy cũng có giá trị vì giúp tránh sửa UI dựa trên một nguyên nhân giả.

### Quy tắc “convergent/divergent/silent”

- **Convergent:** funnel rơi ở S1→S2 mobile và nhiều người M1 gặp khó hiểu cọc → hai nguồn **phù hợp với** H1.
- **Divergent:** funnel rơi nhưng người dùng trong usability test đọc hiểu mọi điều kiện và không gặp lỗi → H1 cần xem lại, có thể thiếu hàng hoặc ý định thấp.
- **Silent:** funnel không có event lỗi payment, nhưng phỏng vấn có người gặp màn hình đứng → tracking hiện tại không đo nguyên nhân; bổ sung telemetry.
- **Contradictory:** log cho thấy thanh toán thành công ở server nhưng client không có `payment_submitted` → đừng gọi người dùng thất bại trước khi sửa đo lường.

## 16. Quan sát đối chứng và negative cases: phần phải có trong nghiên cứu định tính

Không chỉ lưu ví dụ người dùng bỏ cuộc vì cọc. Cần chủ động tìm:

- **Người S1 nhưng chưa S2** đã hiểu đầy đủ cọc/hủy, nhưng vẫn không đặt vì chỉ muốn so sánh thị trường.
- **Người S4** cũng thấy thông tin cọc chưa rõ nhưng vẫn hoàn tất vì nhu cầu cấp bách.
- **Người mobile hoàn tất nhanh** trên cùng phiên bản UI, để kiểm tra điều kiện nào giúp họ không gặp cản trở.
- **Người desktop bỏ cuộc** dù màn hình rộng, nhằm xem vấn đề có thật là “mobile-only” không.
- **Người không thấy lỗi** ở usability test nhưng có log lỗi frontend, để nhận biết lỗi hiếm/gián đoạn.

Khi có trường hợp trái giả thuyết, báo mức độ tin cậy điều chỉnh và câu hỏi tiếp theo. Một phát hiện định tính tốt **có thể thu hẹp hoặc bác bỏ** giả thuyết ban đầu; không phải lúc nào cũng “tìm đúng câu quote”.

## 17. Khi lời kể và log mâu thuẫn, điều tra thứ tự nào?

Giả sử P10 nói “đã gửi thanh toán” nhưng bảng funnel xếp họ vào **S2 mà không có S3**. Có thể xảy ra:

1. **Người dùng nhớ sai** hoặc nhầm với một lần đặt khác.
2. Có click nút nhưng request thất bại trước khi server ghi nhận `payment_submitted`.
3. Event được gửi qua SDK nhưng **mất mạng**, không tới pipeline trước cutoff.
4. Có thao tác trên thiết bị khác chưa được **identity stitching**.
5. `payment_submitted` phát trong order service nhưng analytics event chỉ được ghi khi UI callback hoàn tất.
6. Event đến sau watermark hoặc payload bị quarantine do trùng ID/xung đột.
7. Đường đi sản phẩm có **nhánh hợp lệ** chưa được mô hình trong strict sequential funnel.

Quy trình:

- Xác nhận consent và user/session/order ID đã được liên kết đúng; không chia sẻ PII trong nhóm rộng.
- Đối chiếu **server order/payment state** và telemetry lỗi với các timestamp trong thời điểm user kể.
- Kiểm **event-time, ingestion-time, data-as-of, SDK version và event_id**.
- Xem có **funnel alternate path** không, ví dụ thanh toán ngoại tuyến hoặc đặt sau gọi điện.
- Nếu log sai, **sửa nguồn đo trước khi đổi UI**; ghi KPI restatement và tác động tới số funnel.

Không tự kết luận “người dùng sai” khi transcript và log không khớp, cũng không mặc định “log sai” chỉ vì người dùng khẳng định đã bấm.

## 18. Hệ thống đo nào còn thiếu để kiểm chứng nguyên nhân?

Bảng funnel chỉ có mốc S0–S4. Để phân biệt “không hiểu cọc” với “không muốn thuê”, có thể đề nghị **một số telemetry chẩn đoán mới**, đi kèm nguyên tắc tối thiểu hóa dữ liệu.

| Chặng | Telemetry đề xuất | Cách dùng đúng | Rủi ro diễn giải |
| --- | --- | --- | --- |
| S1→S2 | `deposit_terms_displayed`, `cancel_terms_displayed` | Biết UI **có hiển thị** thông tin ở viewport hay không | Displayed ≠ đã đọc/hiểu |
| S1→S2 | `booking_cta_clicked` | Phân biệt không thấy CTA với click rồi hỏng | Click ≠ booking_started nếu API thất bại |
| S1→S2 | `availability_checked`, status trả về | Kiểm tra còn lịch/điều kiện | Phải gắn listing/time và server truth |
| S2→S3 | `quote_requested`, `quote_total_vnd`, `price_delta_vnd` | So tổng tiền trước/sau booking | Không gửi dữ liệu nhạy cảm hoặc nhầm đơn vị |
| S2→S3 | `checkout_error_shown` và error class | Đo lỗi đi tới payment | Không tự log số thẻ/token |
| S3→S4 | Server payment attempt/result + order state | Tách submit khỏi confirmed | Payment success không luôn là order confirmed |

Thêm event có thể giúp kiểm chứng nhưng cũng tạo **thêm khả năng logging lỗi**; cần event contract, source of truth, event ID ổn định, dashboard QA và privacy review.

**Không bắt người dùng xác nhận điều kiện chỉ để tăng số lần click**. Nếu mục tiêu là hiểu cọc/hủy rõ hơn, kết quả cần đo được ở **khả năng hiểu, lỗi, support và conversion cuối**, không chỉ số lượt mở tooltip.

## 19. Tính “cơ hội” từ funnel: một kịch bản, không phải dự báo nhân quả

Giả sử H1 được kiểm chứng đủ để thiết kế một thử nghiệm giúp mobile S1→S2 cải thiện từ **40% lên 45%**, tức **+5 pp tuyệt đối**. Nếu **420 mobile users** đã tới S1 và **giả sử** các chuyển đổi phía sau giữ nguyên:

\[
\Delta N_{S2}=420(0,45-0,40)=\boxed{21\ \text{users kỳ vọng}}.
\]

Tỷ lệ S2→S4 hiện tại trên mobile:

\[
\frac{84}{168}\times\frac{50}{84}
=\frac{50}{168}\approx29,76\%.
\]

Số confirmed **kỳ vọng tăng**:

\[
\Delta N_{S4}
=21\times\frac{50}{168}
=\boxed{6,25\ \text{users kỳ vọng}}.
\]

Đây là **giá trị kỳ vọng trong mô hình nhạy cảm**, nên có thể là số thập phân; không có “0,25 người thật”. Nếu không có tác động lan sang desktop hay các chặng khác, tổng 126 confirmed hiện tại có **kịch bản kỳ vọng 132,25**, **không** phải số confirmed thực tế hoặc cam kết đạt được.

| Giả định tăng mobile S1→S2 | Số user S2 kỳ vọng thêm | S4 kỳ vọng thêm nếu downstream giữ như cũ |
| --- | ---: | ---: |
| **+1 pp** | 420×0,01 = **4,2** | **1,25** |
| **+5 pp** | 420×0,05 = **21,0** | **6,25** |
| **+10 pp** | 420×0,10 = **42,0** | **12,50** |

**Các giả định có thể sai:** user mới đi tiếp có intent thấp hơn user cũ, tỷ lệ thanh toán của họ có thể thấp hơn; phí/hàng tồn và thời gian thao tác cũng có thể đổi; can thiệp hiển thị cọc có thể **giảm booking khởi tạo thiếu thông tin nhưng tăng quality**. Chỉ một thí nghiệm/thiết kế nhận dạng phù hợp mới đánh giá tác động thực.

Không dùng tỷ lệ 4/6 phỏng vấn để nhân với 420 như thể đó là xác suất chuyển đổi có thể cải thiện. **Mẫu nghiên cứu định tính không cung cấp uplift**.

## 20. Ưu tiên vấn đề bằng bằng chứng, không bằng độ hấp dẫn của câu quote

Một bảng quyết định có thể gắn các cột:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Quy mô định lượng** | Bao nhiêu user chịu ảnh hưởng ở bước này? Tỷ lệ drop và khối lượng user? |
| **Độ tin cậy đo lường** | Có QA event, tính đủ follow-up, identity và server reconciliation không? |
| **Mức lặp chủ đề định tính** | Nhiều người trong mẫu tuyển có nhắc không? Có negative cases? |
| **Cơ chế tác động** | Có bước UI/logic rõ để kiểm chứng hay chỉ là cảm giác chung? |
| **Rủi ro/chi phí** | Phí, điều khoản, UX, kỹ thuật, quyền riêng tư hoặc hậu quả pháp lý? |
| **Khả năng thử nghiệm** | Có đủ traffic và thiết kế để nhận diện hiệu ứng lên confirmed? |
| **Guardrails** | Tăng số bấm có làm tăng booking bị hủy, support hoặc đơn kém chất lượng? |

Ví dụ một thứ tự xử lý **có điều kiện**:

1. **Audit tracking/payment errors** trước nếu H3/H4 còn khả năng gây số drop ảo.
2. **Chạy usability test có nhiệm vụ và thêm ghi nhận hiển thị điều khoản** để phân biệt không hiểu cọc với không muốn đặt.
3. **Thiết kế A/B về minh bạch tổng tiền/điều kiện** nếu cơ chế đã đủ rõ, không chỉ đổi màu CTA.
4. Đo **confirmed orders/user**, đơn hủy, khiếu nại và chất lượng hỗ trợ, không chỉ `booking_started`.
5. Chỉ mở rộng khi CI/effect và guardrails đáp ứng ngưỡng thực tế được chốt trước.

Thứ tự này không mang nghĩa H1 là nguyên nhân đã được xác nhận; nó là **ưu tiên thu thập bằng chứng tiếp theo**.
## 21. Trước khi tin funnel: QA event, identity và cửa sổ

Một sự kiện thiếu thường trông giống người dùng bỏ cuộc. Cần kiểm tra:

| Nhóm QA | Phép thử | Vì sao liên quan |
| --- | --- | --- |
| **Event taxonomy** | Tên S0…S4, phiên bản SDK, thời điểm đổi tracking | Nếu đổi event_name giữa kỳ, tỷ lệ drop giả |
| **Identity** | User ID ổn định khi đăng nhập/chuyển thiết bị | Không nhân một người thành nhiều |
| **Dedup** | Mỗi logical event theo `event_id`/producer namespace | Retry có thể nhân stage |
| **Payload conflict** | Cùng ID khác user/event_name/time | Không âm thầm giữ một phiên bản |
| **Event time** | Chuẩn UTC, cutoff cohort theo UTC+7 | Không gắn nhầm kỳ |
| **Sequence** | S1 sau S0, S2 sau S1, … | Không xem tập hợp unordered events là strict funnel |
| **Maturity** | 7 ngày theo dõi mỗi user + nguồn hoàn chỉnh | Không gán chưa kịp tới S4 là rơi |
| **Server reconciliation** | `rental_confirmed` so với order service state | Client callback có thể mất |
| **Device attribution** | Device tại entry, không đổi theo event sau | Tránh chọn group bằng outcome |
| **Eligibility** | Bot, test, identity duplicates, phạm vi thị trường | Mẫu số có thể sai |
| **Path alternatives** | Đặt qua điện thoại/offline, save-and-return | Một user không theo path chuẩn chưa chắc thất bại |
| **Join grain** | Nhiều listing/order/user/session | Many-to-many có thể nhân người |

### QA định lượng tối thiểu

\[
0\le N_4\le N_3\le N_2\le N_1\le N_0,\quad
\sum_{\mathrm{device}}N_j=N_j^{\mathrm{total}}\ \forall j.
\]

Nếu có `N_3>N_2`, trước khi tính tỷ lệ >100% phải xem:

- Đếm event thay cho user?
- `payment_submitted` không cần `booking_started` ở một nhánh mới?
- Event đến muộn hoặc thiếu?
- Nhiều định danh thiết bị cho cùng người?
- Không bắt buộc thứ tự thời gian?

**Không sửa bằng cách cắt tỷ lệ về 100%.** Sửa contract hoặc xây funnel phù hợp với hành trình thực.

### “Không thấy event” khác “user không làm”

Chỉ có thể coi không có sự kiện thành **không đạt bước trong 7 ngày** khi có bằng chứng logging đầy đủ tương ứng. Nếu backlog queue hoặc client version mất `booking_started`, funnel có thể rơi ảo. Nên báo cùng **tracking coverage**, **server orders**, **retry/conflict rate** và **event lateness**.

## 22. Python/pandas: dựng 1.000 user flags từ đúng bảng tổng

Để người học tái lập phép toán mà không cần nguồn bên ngoài, đoạn sau xây 1.000 user giả định từ các tổng đã cho. Việc chọn các user đầu tiên của từng nhóm để đặt cờ S1–S4 chỉ nhằm bảo đảm tập con nested và **không mô phỏng phân phối hành vi thực**.

~~~python
import numpy as np
import pandas as pd

counts = {
    "Mobile web": [700, 420, 168, 84, 50],
    "Desktop web": [300, 200, 132, 96, 76],
}
stages = ["S0", "S1", "S2", "S3", "S4"]

records = []
for device, ns in counts.items():
    assert len(ns) == len(stages)
    assert all(a >= b for a, b in zip(ns, ns[1:]))
    prefix = "M" if device == "Mobile web" else "D"

    for i in range(ns[0]):
        records.append({
            "user_id": f"{prefix}{i+1:04d}",
            "device_group": device,
            **{stage: int(i < n) for stage, n in zip(stages, ns)},
        })

users = pd.DataFrame(records)
assert len(users) == 1_000
assert users["user_id"].is_unique
assert users["S0"].eq(1).all()
assert all(
    users[a].ge(users[b]).all()
    for a, b in zip(stages, stages[1:])
)

by_device = (
    users.groupby("device_group")[stages]
         .sum()
         .reindex(["Mobile web", "Desktop web"])
)
all_users = users[stages].sum()

expected = np.array([
    [700, 420, 168, 84, 50],
    [300, 200, 132, 96, 76],
], dtype=int)
assert np.array_equal(by_device.to_numpy(), expected)
assert all_users.tolist() == [1000, 620, 300, 180, 126]

print(by_device)
print("ALL:", all_users.to_dict())
~~~

**Điều đoạn mã chưa làm:** không tạo timestamp `event_at`, không khử raw retry, không chứng minh dữ liệu sản phẩm thật đạt trình tự. Nó chỉ là **một ví dụ dữ liệu cờ stage tổng hợp**, dùng để học cách tính và kiểm tra tỷ lệ. Trong hệ thống thật, stage flags phải đến từ raw event qua logic ở mục 3/21 và truy vấn mục 26.

## 23. Python: lập bảng step conversion và chênh thiết bị

~~~python
def funnel_metrics(stage_counts):
    values = [int(stage_counts[s]) for s in stages]
    assert values[0] > 0
    assert all(x >= y for x, y in zip(values, values[1:]))

    rows = []
    for j in range(1, len(stages)):
        prev_n, curr_n = values[j - 1], values[j]
        rows.append({
            "from_to": f"{stages[j-1]}->{stages[j]}",
            "start_n": prev_n,
            "end_n": curr_n,
            "conversion_rate": curr_n / prev_n if prev_n else np.nan,
            "drop_n": prev_n - curr_n,
            "drop_rate": 1 - curr_n / prev_n if prev_n else np.nan,
            "cumulative_rate": curr_n / values[0],
        })
    return pd.DataFrame(rows)

overall = funnel_metrics(all_users)
mobile = funnel_metrics(by_device.loc["Mobile web"])
desktop = funnel_metrics(by_device.loc["Desktop web"])

assert overall["start_n"].tolist() == [1000, 620, 300, 180]
assert overall["end_n"].tolist() == [620, 300, 180, 126]
assert overall["drop_n"].tolist() == [380, 320, 120, 54]
assert np.allclose(
    overall["conversion_rate"],
    [0.62, 300/620, 0.6, 0.7]
)
assert np.isclose(overall.iloc[1]["drop_rate"], 320/620)
assert np.isclose(overall.iloc[-1]["cumulative_rate"], .126)

mobile_s1_to_s2 = mobile.iloc[1]["conversion_rate"]
desktop_s1_to_s2 = desktop.iloc[1]["conversion_rate"]
gap_pp = 100 * (mobile_s1_to_s2 - desktop_s1_to_s2)

assert np.isclose(mobile_s1_to_s2, .40)
assert np.isclose(desktop_s1_to_s2, .66)
assert np.isclose(gap_pp, -26.0)

print("OVERALL:")
print(overall)
print("MOBILE:")
print(mobile)
print("DESKTOP:")
print(desktop)
print("Gap mobile - desktop at S1->S2 (pp):", gap_pp)
~~~

### Lưu ý khi không có người ở bước trước

Nếu một nhóm có \(N_{j-1}=0\), tỷ lệ \(N_j/N_{j-1}\) là **không xác định**, không phải 0%. Trong code `np.nan` biểu thị điều ấy. Không vẽ cột 0% rồi tuyên bố nhóm đó không chuyển đổi, vì **không ai có cơ hội đạt bước**.

## 24. Python: đối soát độ nhạy, không gọi là treatment effect

~~~python
mobile_detail_n = int(by_device.loc["Mobile web", "S1"])
mobile_booking_n = int(by_device.loc["Mobile web", "S2"])
mobile_confirmed_n = int(by_device.loc["Mobile web", "S4"])

old_rate = mobile_booking_n / mobile_detail_n
downstream_rate = mobile_confirmed_n / mobile_booking_n

assert old_rate == .40
assert np.isclose(downstream_rate, 50/168)

scenarios = []
for delta_pp in [1, 5, 10]:
    additional_booking_expected = mobile_detail_n * delta_pp / 100
    additional_confirmed_expected = (
        additional_booking_expected * downstream_rate
    )
    scenarios.append({
        "hypothetical_uplift_pp": delta_pp,
        "additional_booking_expected": additional_booking_expected,
        "additional_confirmed_expected": additional_confirmed_expected,
    })

s = pd.DataFrame(scenarios)
assert np.allclose(s["additional_confirmed_expected"], [1.25, 6.25, 12.5])
print(s)
~~~

**Không suy rằng một người có chủ đề `DEPOSIT_UNCLEAR` nhất định sẽ chuyển đổi khi đổi câu chữ.** Đây là sensitivity scenario giữ downstream cố định, không phải dự báo hiệu quả hoặc power calculation cho A/B.

## 25. Python: lưu mã định tính mà không biến thành thống kê tổng thể

Tập dữ liệu code count cũng là **giả định**, chỉ 16 trường hợp được tuyển có chủ đích. Có thể dùng để lập **joint display**, nhưng không để nhân tỷ lệ lên 1.000 user.

~~~python
qual = pd.DataFrame([
    # group, n, deposit, cancel, pickup, fee, payment_nav, availability, clarity
    ("M1", 6, 4, 3, 2, 0, 0, 0, 0),
    ("M2", 4, 0, 0, 0, 3, 2, 2, 0),
    ("D1", 3, 1, 1, 0, 0, 0, 0, 0),
    ("D2", 3, 1, 0, 0, 0, 0, 0, 2),
], columns=[
    "sample_group", "interview_n", "deposit_unclear",
    "cancel_unclear", "pickup_unclear", "fee_surprise",
    "payment_nav_problem", "availability_recheck",
    "clarity_helpful"
])

assert qual["interview_n"].sum() == 16
assert qual["sample_group"].is_unique
assert (qual.iloc[:, 2:].ge(0)).all().all()
for code in qual.columns[2:]:
    assert (qual[code] <= qual["interview_n"]).all()

print(qual.set_index("sample_group"))

# Tuyệt đối KHÔNG:
# population_deposit_dropoff = (4 / 6) * 252
#
# Vì M1 là mẫu tuyển chọn có chủ đích và các mã có thể chồng nhau.
~~~

Trong production research, bảng đếm chủ đề nên được xây từ **một dòng/participant-code** có nguồn ghi chú/transcript và audit, không viết trực tiếp từ “trí nhớ nhóm”.

## 26. SQL: xây strict sequential funnel từ canonical events

Giả sử hệ thống có:

- `canonical_event_snapshots(snapshot_id, event_id, user_id, event_name, event_at, device_group)`: logical events hợp lệ được xây **theo đúng as-of** từ raw; một ID/snapshot, không có payload conflict.
- `eligible_user_dim(user_id, is_test, is_bot)`: điều kiện eligible. Mỗi user một dòng trong phiên bản snapshot tương ứng.

Truy vấn PostgreSQL dưới đây là **minh họa khái niệm**, dùng `snapshot_id` để cố định dữ liệu ở cutoff 16/08; không khẳng định hai bảng tồn tại trong hệ thống thật.

~~~sql
WITH
bounds AS (
    SELECT
        TIMESTAMPTZ '2026-08-01 00:00:00+07' AS cohort_start,
        TIMESTAMPTZ '2026-08-08 00:00:00+07' AS cohort_end,
        '2026-08-16T00:00:00+07'::text AS snapshot_id
),
canon AS (
    SELECT e.*
    FROM canonical_event_snapshots AS e
    JOIN bounds AS b ON e.snapshot_id = b.snapshot_id
),
entry AS (
    SELECT DISTINCT ON (e.user_id)
        e.user_id,
        e.event_at AS t0,
        e.device_group
    FROM canon AS e
    JOIN eligible_user_dim AS u
      ON e.user_id = u.user_id
    CROSS JOIN bounds AS b
    WHERE e.event_name = 'search_results_viewed'
      AND e.event_at >= b.cohort_start
      AND e.event_at < b.cohort_end
      AND u.is_test = FALSE
      AND u.is_bot = FALSE
      AND e.device_group IN ('Mobile web', 'Desktop web')
    ORDER BY e.user_id, e.event_at, e.event_id
),
progress AS (
    SELECT
        x.user_id, x.device_group, x.t0,
        d.event_at AS t1,
        k.event_at AS t2,
        p.event_at AS t3,
        c.event_at AS t4
    FROM entry AS x

    LEFT JOIN LATERAL (
        SELECT e.event_at
        FROM canon AS e
        WHERE e.user_id = x.user_id
          AND e.event_name = 'listing_detail_viewed'
          AND e.event_at > x.t0
          AND e.event_at < x.t0 + INTERVAL '7 days'
        ORDER BY e.event_at, e.event_id
        LIMIT 1
    ) AS d ON TRUE

    LEFT JOIN LATERAL (
        SELECT e.event_at
        FROM canon AS e
        WHERE e.user_id = x.user_id
          AND e.event_name = 'booking_started'
          AND e.event_at > d.event_at
          AND e.event_at < x.t0 + INTERVAL '7 days'
        ORDER BY e.event_at, e.event_id
        LIMIT 1
    ) AS k ON TRUE

    LEFT JOIN LATERAL (
        SELECT e.event_at
        FROM canon AS e
        WHERE e.user_id = x.user_id
          AND e.event_name = 'payment_submitted'
          AND e.event_at > k.event_at
          AND e.event_at < x.t0 + INTERVAL '7 days'
        ORDER BY e.event_at, e.event_id
        LIMIT 1
    ) AS p ON TRUE

    LEFT JOIN LATERAL (
        SELECT e.event_at
        FROM canon AS e
        WHERE e.user_id = x.user_id
          AND e.event_name = 'rental_confirmed'
          AND e.event_at > p.event_at
          AND e.event_at < x.t0 + INTERVAL '7 days'
        ORDER BY e.event_at, e.event_id
        LIMIT 1
    ) AS c ON TRUE
)
SELECT
    CASE WHEN GROUPING(device_group) = 1
         THEN 'ALL'
         ELSE device_group END AS device_group,
    COUNT(*) AS s0_users,
    COUNT(t1) AS s1_users,
    COUNT(t2) AS s2_users,
    COUNT(t3) AS s3_users,
    COUNT(t4) AS s4_users
FROM progress
GROUP BY GROUPING SETS ((device_group), ())
ORDER BY device_group;
~~~

### Chú ý khi chuyển truy vấn minh họa thành production

1. **Nguồn canonical phải tái tạo theo as-of**, không lấy snapshot hiện tại rồi “lọc `ingested_at`” một cách mù quáng: payload conflict mới có thể thay trạng thái một ID cũ.
2. `user_id` phải là định danh đúng theo contract; user chuyển mobile→desktop cần chọn **device ở entry t0** để tránh selection theo outcome.
3. Mẫu số là **user có S0 hợp lệ**, không phải toàn user đăng ký hay toàn lượt session.
4. `LEFT JOIN LATERAL` giữ user chưa đạt bước sau; `COUNT(tN)` đếm người có timestamp bước ấy.
5. Truy vấn áp dụng **thứ tự tăng nghiêm ngặt `>`**; sự kiện cùng timestamp phải có sequence ID hoặc được QA riêng. Nếu muốn nhận tie theo thứ tự producer, cần sửa query và contract.
6. Query chỉ đòi **chuỗi event của cùng user**, **không bắt buộc cùng `listing_id`/`order_id`**. Nếu KPI cần đo một lần thuê cụ thể, phải dùng `attempt_id`, `listing_id`, `order_id` và state machine phù hợp.
7. `rental_confirmed` phải đối chiếu với **server order state**; không tin mù client callback.
8. Dữ liệu `canonical_event_snapshots` phải bao gồm late arrivals được chấp nhận, các schema version được ánh xạ đúng và được chốt ở cutoff.
9. Nếu có một path thanh toán ngoại tuyến không tạo `payment_submitted`, query strict **cố ý không** tính user đó tại S4; muốn phản ánh mọi confirmed, tạo **một KPI khác** rồi so với strict funnel để biết mức path coverage.
10. Với bảng sự kiện lớn, dùng phân vùng theo thời gian và index phù hợp; quan trọng hơn, xác minh **định nghĩa nghiệp vụ** trước khi tối ưu tốc độ query.

**Không kỳ vọng SQL chạy ra đúng bộ số 1.000 user trừ khi bảng nguồn có dữ liệu đã cho và hợp đồng nhất quán.** Code PostgreSQL mô tả quy trình tạo bảng stage ở môi trường thật; Python là bài tính minh họa từ tổng cố định.
## 27. R: đối soát các bước, mẫu số và thiết bị

Đoạn R dưới đây tự chứa và dùng **đúng bảng 1.000 user ở mục 4**, không tạo dữ liệu thật hay suy diễn từ trích dẫn phỏng vấn.

~~~r
stages <- c("S0", "S1", "S2", "S3", "S4")
funnel <- rbind(
  Mobile_web = c(700, 420, 168, 84, 50),
  Desktop_web = c(300, 200, 132, 96, 76)
)
colnames(funnel) <- stages

stopifnot(
  sum(funnel[, "S0"]) == 1000,
  identical(as.numeric(colSums(funnel)),
            c(1000, 620, 300, 180, 126)),
  all(funnel[, -1, drop = FALSE] <=
      funnel[, -ncol(funnel), drop = FALSE])
)

overall <- colSums(funnel)
step_conversion <- overall[-1] / overall[-length(overall)]
step_drop_n <- overall[-length(overall)] - overall[-1]
step_drop_rate <- 1 - step_conversion
cumulative <- overall / overall[1]

stopifnot(
  identical(as.numeric(step_drop_n), c(380, 320, 120, 54)),
  isTRUE(all.equal(
    as.numeric(step_conversion), c(.62, 300/620, .60, .70)
  )),
  isTRUE(all.equal(cumulative["S4"], .126))
)

mobile_booking <- funnel["Mobile_web", "S2"] /
                  funnel["Mobile_web", "S1"]
desktop_booking <- funnel["Desktop_web", "S2"] /
                   funnel["Desktop_web", "S1"]
gap_pp <- 100 * (mobile_booking - desktop_booking)

stopifnot(
  isTRUE(all.equal(mobile_booking, .40)),
  isTRUE(all.equal(desktop_booking, .66)),
  isTRUE(all.equal(gap_pp, -26))
)

downstream_mobile <- funnel["Mobile_web", "S4"] /
                     funnel["Mobile_web", "S2"]
uplift_pp <- c(1, 5, 10)
new_booking_expected <- 420 * uplift_pp / 100
new_confirmed_expected <- new_booking_expected * downstream_mobile

stopifnot(
  isTRUE(all.equal(as.numeric(new_confirmed_expected),
                   c(1.25, 6.25, 12.50)))
)

print(funnel)
print(data.frame(
  from_to = paste(stages[-length(stages)], stages[-1], sep = "->"),
  step_conversion = unname(step_conversion),
  drop_n = unname(step_drop_n),
  drop_rate = unname(step_drop_rate),
  cumulative = unname(cumulative[-1])
))
print(data.frame(
  assumed_uplift_pp = uplift_pp,
  additional_confirmed_expected = new_confirmed_expected
))
~~~

### Kiểm tra chéo Python và R

Cả hai phải cho:

- N = **1.000**; S1 **620**, S2 **300**, S3 **180**, S4 **126**.
- Drop counts = **380, 320, 120, 54**.
- Conversion S1→S2 = **300/620 ≈ 48,39%**.
- Mobile/desktop S1→S2 = **40% / 66%**, gap **−26 pp**.
- Confirmed từ entry = **126/1.000 = 12,60%**.
- Kịch bản mobile +5 pp S1→S2, downstream cố định → **6,25 confirmed kỳ vọng**.

Code R chỉ thực hiện kiểm số học trên bảng tổng, **không chứng minh các events hoặc kết quả phỏng vấn tồn tại**.

## 28. Thiết kế một usability test để kiểm chứng H1/H2

Các chủ đề “không hiểu cọc”, “phí bất ngờ” cần được chuyển thành **nhiệm vụ quan sát**.

### Mục tiêu

Kiểm tra liệu người dùng ở mobile web có:

1. Nhận ra khoản cọc, chính sách hoàn/hủy **trước khi bắt đầu booking** hay không.
2. Giải thích đúng **tổng tiền phải trả lúc đặt** và các khoản có thể được hoàn hay không.
3. Tìm được ngày còn trống và điều kiện nhận/trả một cách dễ dàng hay không.
4. Đi tới bước tiếp theo mà không bị mắc kẹt vì kỹ thuật hay hiểu sai giá.

### Một phiên kiểm thử minh họa

- **Tình huống:** “Bạn muốn thuê một thiết bị trong hai ngày tới, hãy tìm một tài sản phù hợp và cho biết tổng tiền/cọc/điều kiện hủy trước khi quyết định có đặt không.”
- **Thiết bị:** mobile web phù hợp thiết bị của đối tượng thử; có thể bổ sung desktop để đối chiếu.
- **Hành vi quan sát:** vị trí dừng, thao tác mở điều khoản, số lần quay lại trang giá, cách giải thích tổng tiền, lỗi điều hướng.
- **Bước hỏi sau nhiệm vụ:** “Bạn tin rằng sẽ bị trừ bao nhiêu tiền ngay lúc này? Khoản nào được hoàn? Bạn tìm thông tin ở đâu?”
- **Đầu ra:** số người **giải thích đúng** theo rubric, lỗi UI có thể tái hiện, quote gốc có consent, negative cases.
- **Giới hạn:** hiệu suất làm nhiệm vụ trong nghiên cứu có điều tiết không nhất thiết bằng hành vi tự nhiên. Không gọi kết quả này là uplift booking.

### Rubric hiểu điều khoản

Có thể chấm **đúng/sai theo nội dung**, không chỉ hỏi người dùng “có hiểu không?”:

| Tiêu chí | Ví dụ đạt | Ví dụ chưa đạt |
| --- | --- | --- |
| Tiền thuê | Phân biệt tiền thuê cơ bản với tổng tiền | Gọi giá theo ngày là tổng cuối |
| Tiền cọc | Hiểu thời điểm giữ, điều kiện hoàn cọc | Tưởng tiền cọc luôn là phí mất |
| Hoàn/hủy | Chỉ ra hạn/điều kiện hoàn tiền | Nhầm hủy miễn phí mọi lúc |
| Tổng tiền | Nêu khoản thanh toán dự kiến theo màn hình | Bất ngờ vì phí được thêm ở bước sau |
| Nhận/trả | Chỉ ra địa điểm/điều kiện giao nhận | Không biết phải đến đâu nhận tài sản |

Mức đúng/sai cần chốt **trước khi phân tích**; không sửa rubric sau khi biết người nào dùng phiên bản UX nào.

## 29. A/B test: kiểm tra được tác động của thay đổi, không chỉ đồng biến

Giả sử nghiên cứu và QA củng cố H1: người dùng mobile không thấy rõ tiền cọc/hủy ở trang chi tiết. Nhóm đề xuất **B: hiển thị bảng giá cuối, tiền cọc và điều kiện hủy ngay tại trang detail**, so với **A: giao diện hiện tại**.

### Protocol giả định

| Thành phần | Quy tắc đề xuất |
| --- | --- |
| **Eligibility** | Mobile web users đạt điều kiện vào funnel; identity ổn định |
| **Randomization** | Theo `user_id` tại entry S0, cố định A/B qua mọi lần trở lại |
| **Primary KPI** | `rental_confirmed` **trong 7 ngày / toàn bộ người được phân bổ đủ điều kiện ở S0** |
| **Diagnostic KPI** | S1→S2, S2→S3, hiểu cọc/hủy, quote discrepancy |
| **Guardrails** | Hủy/hoàn tiền, liên hệ support, lỗi thanh toán, tải trang, tỷ lệ tranh chấp |
| **Follow-up** | Mọi user đủ 7 ngày + ngân sách late event; không đánh giá sớm người chưa mature |
| **Phân tích chính** | **Intention-to-treat** theo assignment tại S0, kể cả user không tới S1 |
| **Phân khúc** | Thiết bị, kênh acquisition, vùng/supply được chốt trước |
| **Quyết định** | Xem effect size, khoảng tin cậy, KPI bảo vệ và chi phí kinh doanh |

### Tại sao primary KPI không nên chỉ là S1→S2?

Randomization tại S0, còn “đã tới S1” là một hành vi **sau randomization**. Nếu UX ảnh hưởng khả năng tới S1 (trực tiếp/gián tiếp), so tỷ lệ conditional ở S1 có thể **điều kiện hóa trên biến hậu can thiệp**, dẫn đến selection bias.

Có thể báo S1→S2 như **diagnostic**, nhưng KPI chính dễ diễn giải tác động ITT hơn là **Confirmed/S0 user được phân bổ**. Nếu muốn thử riêng tại S1, có thể random hóa **ngay khi user đủ điều kiện vào S1** với thiết kế và estimand riêng, và vẫn phải bảo đảm tracking/assignment không lọc hậu nghiệm.

### Cần kiểm tra trước khi dừng thử nghiệm

- **Sample ratio mismatch (SRM)** ở A/B và theo các phân khúc được tiền đăng ký.
- Metrics bảo vệ; phản hồi định tính về hiểu cọc/hủy.
- Đủ n cho mức cải thiện **thực sự có ý nghĩa kinh doanh**, không chọn sample size vì thích +6,25 users kỳ vọng trong sensitivity.
- Quy tắc stopping/multiplicity khi nhìn nhiều bước funnel.
- Đầy đủ 7-day outcome theo user, không peeking rồi dừng khi p-value nhỏ.
- Không chỉ chọn người đã thấy bảng giá mới để tính hiệu quả; đó là **per-exposure analysis** dễ bị chọn lọc.

**Ngay cả A/B tăng confirmed không nhất thiết chứng minh “hiểu tiền cọc” là cơ chế duy nhất.** Có thể B cũng làm người dùng tin tưởng hơn, đổi nhận thức về phí hoặc điều hướng dễ hơn. Để phân tích mediation, cần thiết kế/giả định riêng.

## 30. Giá trị kinh doanh sau confirmed: “chuyển đổi” không đồng nghĩa “giá trị ròng”

Với ứng dụng cho thuê, confirmed tăng có thể vẫn không tạo thêm lợi ích nếu:

- Đơn bị hủy sau xác nhận.
- Khách tranh chấp tiền cọc/điều kiện hủy.
- Đơn thất bại lúc bàn giao tài sản.
- Chi phí hỗ trợ hoặc xử lý hoàn tiền tăng.
- Chính sách giá làm giảm contribution margin.
- Supply tài sản có giới hạn khiến user mới **chen lấn** user khác.
- Một nhóm chỉ bấm “đặt thử” vì không hiểu điều kiện, làm conversion ngắn hạn đẹp hơn nhưng chất lượng kém.

Do đó, sau `rental_confirmed` nên theo dõi **thực hiện thuê thành công**, net contribution, refund, support và trải nghiệm đối tác/khách hàng trong một cửa sổ hợp lý.

**Không dùng số confirmed × giá trị đơn trung bình từ một nhóm khác làm dự báo lợi nhuận.** Cần dữ liệu margin, điều kiện thanh toán/hủy, nguồn cung và mô hình giá trị thực.

### Khi đích là value thay vì confirmed

Có thể chọn primary `contribution_per_eligible_user` nếu có định nghĩa đáng tin và đủ thời gian theo dõi. Vẫn cần cân nhắc **nhiều user 0**, phân phối lệch và tail risk, độ bất định cấp user/cluster. Không lấy tổng GBV chỉ từ những người hoàn tất rồi gọi là giá trị kỳ vọng trên người vào S0.

## 31. Mẫu báo cáo một trang: cùng nguồn, khác vai trò bằng chứng

> **Câu hỏi:** Vì sao conversion Detail→Booking trên mobile web thấp hơn desktop, và nên làm gì tiếp?  
> **Quần thể:** 1.000 user hợp lệ có lần `search_results_viewed` đầu trong 01–07/08/2026, timezone UTC+7, đủ 7 ngày follow-up ở cutoff 16/08/2026.  
> **Funnel:** 1.000→620→300→180→126 user. S1→S2 là chặng drop **có điều kiện cao nhất**: 320/620 = **51,61%**. S0→S1 có drop **tuyệt đối cao nhất**: 380 user.  
> **Thiết bị:** Mobile 420→168 (**40%**) ở S1→S2; desktop 200→132 (**66%**), chênh **−26 pp**. Mobile S2→S3 **50%** so desktop **72,73%**.  
> **Nghiên cứu định tính:** 16 tình huống phỏng vấn giả định được tuyển theo điểm rơi, gồm 6 mobile S1¬S2, 4 mobile S2¬S3, 3 desktop S1¬S2 và 3 desktop confirmed. Các chủ đề *không rõ cọc/hủy* và *phí bất ngờ* nổi bật **trong mẫu tuyển chọn**, không là tỷ lệ phổ biến ở 1.000 user.  
> **Diễn giải:** Tín hiệu định lượng/định tính **phù hợp với** giả thuyết về minh bạch điều kiện và tổng tiền ở mobile; cũng còn các giải thích về intent, source inventory, device mix và lỗi tracking. **Chưa có bằng chứng nhân quả**.  
> **Bước tiếp:** QA canonical events/server orders và logging error; usability test có rubric; sau đó A/B hiển thị phí/điều kiện với **Confirmed/S0 theo ITT** và guardrails về hủy, support và margin.  
> **Giới hạn:** Mẫu định tính có chủ đích, số liệu giả định, chưa điều chỉnh đầy đủ confounders, scenario uplift không phải estimate can thiệp.

**Thông điệp ngắn:** “Funnel chỉ nơi cần tìm hiểu; phỏng vấn gợi ra lý do có thể xảy ra; đối soát tracking và thử nghiệm mới giúp quyết định thay đổi nào thực sự có ích.”

## 32. Lỗi diễn giải và thực hành sai thường gặp

| Phát biểu/thao tác sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| “380 người rơi nên lỗi lớn nhất chắc ở Search” | Không đi tiếp có thể là khám phá bình thường | Xem intent, số lượng và conditional rate |
| “320/1.000 = 32% drop Detail→Booking” | Mẫu số sai cho step drop | **320/620 = 51,61%** |
| “S2→S3 có 180 nên tỷ lệ 18%” | 18% là cumulative, step là **60%** | Ghi đúng loại tỷ lệ |
| “Mobile −26 pp là do UI mobile xấu” | Có thể khác người dùng/nguồn cung/tracking | Phân tầng, nghiên cứu, thử nghiệm |
| “Phỏng vấn 4/6 gặp cọc nên 2/3 toàn bộ mobile rơi vì cọc” | Mẫu nghiên cứu phi xác suất | Xem chủ đề, không suy prevalence |
| “Chỉ phỏng vấn người gửi ticket” | Selection bias về người phản hồi | Tuyển theo stage và contrast successful cases |
| “Có một quote hay nên đủ để roadmap” | Anecdote ≠ hiệu ứng | Triangulation, negative cases và thử nghiệm |
| “Người dùng sai vì log không có payment” | SDK/server có thể mất event | Reconcile server/canonical + transcript |
| “Chỉ giữ người đã booking để tính S0→S4” | Điều kiện hóa hậu outcome | Giữ toàn bộ entry cohort |
| “Event lượt xem tăng = thêm user S1” | Event-level khác user-level | Distinct user theo strict sequence |
| “Nhóm S1 có 0 người, conversion bước là 0%” | Mẫu số 0 không xác định | Hiển thị N/A và n |
| “Các event có tồn tại là đủ, không cần thứ tự” | Unordered funnel khác sequential funnel | Chốt event order |
| “Không thấy event = bỏ cuộc” | Missing log/late/censoring | QA completeness trước |
| “A/B tăng booking_start nghĩa net value tăng” | Chưa xét confirmed/cancellation/cost | Primary và guardrails phù hợp |
| “S4 tăng vì A/B nên H1 là cơ chế chắc chắn” | Causal effect của treatment khác mediation | Kiểm tra hiểu biết và mediation riêng |
| “6,25 người thêm là dự báo chắc” | Chỉ là kỳ vọng từ giả định downstream cố định | Ghi sensitivity, không cam kết |
| “Dùng session làm mẫu số ở panel mobile và user ở desktop” | Không so được grain | Cùng user unit/cohort |
| “Dùng device ở bước cuối để phân khúc” | Device thay đổi sau entry là biến hậu tiến trình | Gắn device tại S0, theo contract |
| “Thay thứ tự bin phỏng vấn để xác nhận câu chuyện” | Cherry-picking | Chốt codebook, lưu dissent/negative cases |
| “Quên consent khi replay/ghi hình” | Rủi ro riêng tư và pháp lý | Quy trình nghiên cứu có quyền riêng tư |
## 33. Bài tập thực hành — đối chiếu funnel với nghiên cứu định tính

**Chỉ dùng số liệu định lượng 1.000 user ở mục 4 và mẫu định tính 16 tình huống ở mục 10/13.** Không coi 16 người là nhóm bổ sung ngoài 1.000 user; không tính prevalence toàn quần thể từ tỷ lệ mẫu phỏng vấn.

### Phần A — đọc và đối soát funnel

1. Nêu **grain** của funnel chính, cách vào cohort, mốc `t0`, timezone và cửa sổ theo dõi.
2. Viết tên và điều kiện của năm mốc S0–S4.
3. Vì sao `search_results_viewed` 10 lần từ một user không làm S0 tăng 10?
4. Tính S0→S1 step conversion, step drop count và step drop rate.
5. Tính S1→S2 step conversion, step drop count và step drop rate.
6. Tính S2→S3 và S3→S4 step conversions.
7. Tính S0→S4 cumulative conversion.
8. Chặng nào có **drop count lớn nhất**? Chặng nào có **drop rate có điều kiện lớn nhất**? Giải thích vì sao câu trả lời khác nhau.
9. Tính mobile S1→S2 và desktop S1→S2, ghi chênh theo **điểm phần trăm**.
10. Tính mobile S2→S3 và desktop S2→S3.
11. Tính S0→S4 của mobile và desktop; đây là **user conversion**, có phải GBV hay lợi nhuận không?
12. Một user có `rental_confirmed` nhưng không có `payment_submitted`. Trong strict funnel hiện tại, họ đạt S4 chưa? Cần kiểm tra những nguồn nào?
13. Nếu \(N_{S2}=0\) trong một phân khúc, S2→S3 nên hiển thị 0% hay N/A? Tại sao?
14. Nếu cohort chưa đủ 7 ngày follow-up hoặc pipeline còn backlog, có thể xem missing event là non-conversion vĩnh viễn không?

### Phần B — đọc nghiên cứu định tính

15. Tại sao mẫu **6 mobile S1¬S2, 4 mobile S2¬S3, 3 desktop S1¬S2, 3 desktop confirmed** giúp hiểu cơ chế hơn việc chỉ gọi 16 người từng gửi ticket?
16. Trong 6 người M1 có 4 mã `DEPOSIT_UNCLEAR`. Có được kết luận 4/6×252 mobile users rơi vì cọc không?
17. Vì sao tổng số mã định tính trong mỗi cột có thể lớn hơn số người của ô?
18. Viết một câu hỏi mở **không dẫn dắt** về điều kiện hủy/cọc.
19. Nêu một **negative case** có thể làm yếu H1.
20. Kể hai nguồn hệ thống cần xem nếu người dùng nói “đã thanh toán” nhưng funnel xếp S2¬S3.
21. Khi nào hai nguồn **convergent**, **divergent**, **silent**? Cho mỗi loại một ví dụ liên quan H1/H3/H4.

### Phần C — từ giả thuyết đến quyết định

22. Nếu mobile S1→S2 tăng giả định từ 40% lên 45%, với 420 user S1, thêm bao nhiêu booking kỳ vọng?
23. Giữ tỷ lệ downstream S2→S4 của mobile bằng \(50/168\), thêm bao nhiêu confirmed kỳ vọng? Có được gọi đây là kết quả chắc chắn không?
24. Đề xuất **primary KPI** và hai guardrails cho A/B hiển thị rõ tổng tiền/cọc ở trang detail khi random hóa tại S0.
25. Viết memo **120–180 từ** giải thích số liệu funnel, nghiên cứu định tính, mức chắc chắn, giả thuyết ưu tiên và bước kiểm chứng, không gọi phỏng vấn là bằng chứng đại diện.

## 34. Tự đối chiếu bài tập

1. Grain **unique eligible user** có `search_results_viewed` đầu trong **01–07/08/2026**, `t0` là event entry; timezone `Asia/Ho_Chi_Minh`, **7×24 giờ** follow-up; as-of minh họa **16/08 00:00+07** đủ maturity/lag giả định.
2. **S0** xem kết quả; **S1** xem detail; **S2** bắt đầu booking; **S3** gửi thanh toán; **S4** xác nhận thuê, theo chuỗi có thứ tự.
3. `COUNT(DISTINCT user_id)` theo stage sau dedup, một user tối đa một lần/mốc.
4. S0→S1: \(620/1000=62\%\), drop **380**, drop có điều kiện **38%**.
5. S1→S2: \(300/620\approx48,39\%\), drop **320**, drop có điều kiện \(320/620\approx51,61\%\).
6. S2→S3 \(180/300=60\%\); S3→S4 \(126/180=70\%\).
7. S0→S4 \(126/1000=\boxed{12,60\%}\).
8. Drop count lớn nhất **S0→S1: 380**; drop rate lớn nhất **S1→S2: 51,61%**; mẫu số/loại đo khác nhau.
9. Mobile **168/420=40%**, desktop **132/200=66%**, chênh mobile − desktop **−26 pp**.
10. Mobile **84/168=50%**, desktop **96/132≈72,73%**.
11. Mobile **50/700≈7,14%**, desktop **76/300≈25,33%**; chỉ **tỷ lệ user confirmed**, không phải GBV/margin.
12. Strict funnel **không** coi đạt S4 nếu thiếu S3 theo contract. Cần kiểm server order/payment state, event delivery, retry/late/conflict, alternate valid path; có thể phải sửa tracking hoặc công bố thêm KPI all-confirmed.
13. **N/A** vì không có user ở mẫu số \(N_{S2}\), không phải tỷ lệ thành công bằng 0.
14. **Không**; phải kiểm thời gian theo dõi và tính hoàn chỉnh của nguồn trước khi coi không thấy event là không đạt.
15. Lấy mẫu **theo điểm rơi và nhóm thành công**, tạo contrast giữa chặng/thiết bị, giảm thiên lệch chỉ nghe người chủ động phàn nàn; vẫn không thành mẫu ngẫu nhiên.
16. **Không**; 4/6 là tần suất chủ đề **trong mẫu có chủ đích**, không đo prevalence hay tác động nhân quả trong 252 người rơi.
17. Mã **không loại trừ lẫn nhau**; một người có thể gặp cả vấn đề cọc và hủy.
18. Ví dụ: “Trước khi quyết định đặt, bạn đã hiểu như thế nào về khoản cọc và điều kiện hoàn/hủy? Bạn tìm thông tin đó ở đâu?”
19. Một mobile user rơi S1→S2 **đã hiểu rõ điều kiện** nhưng không có nhu cầu thuê ngay hoặc tài sản không còn ngày mong muốn.
20. **Server payment/order state** và **client SDK/error telemetry**, đối chiếu user/session ID, timestamp và canonical event ledger as-of.
21. Convergent: mobile rơi ở S1→S2 và nhiều M1 không hiểu cọc. Divergent: usability test chứng minh điều kiện đã rõ nhưng người dùng không có intent. Silent: phỏng vấn báo lỗi payment nhưng event tracking hiện không có event ghi lỗi.
22. \(420(0,45-0,40)=\boxed{21\ \text{booking users kỳ vọng}}\).
23. \(21(50/168)=\boxed{6,25\ \text{confirmed users kỳ vọng}}\). Đây là sensitivity theo giả định giữ downstream, **không phải kết quả quan sát hay causal effect**.
24. Primary **Confirmed/S0 assigned user trong 7 ngày, ITT**; guardrails ví dụ **tỷ lệ hủy/refund**, **liên hệ hỗ trợ về điều kiện/cọc**, lỗi payment hoặc thời gian tải.
25. Bản đạt phải ghi: funnel **1000→620→300→180→126**, S1→S2 drop **51,61%** và mobile **40%** vs desktop **66%**; mẫu định tính **16 người có chủ đích** gợi ý vấn đề minh bạch cọc/phí nhưng không đại diện; có thể còn tracking, intent, supply; đề xuất audit, usability test và A/B có primary confirmed/entry cùng guardrails.

## 35. Checklist trước khi gửi kết quả mixed-methods funnel

~~~text
CÂU HỎI VÀ GRAIN
[ ] Câu hỏi là mô tả drop, khám phá nguyên nhân hay đo tác động?
[ ] Funnel theo unique user, session, order hay attempt được ghi rõ.
[ ] Cohort entry, t0, device-at-entry và 7-day follow-up nhất quán.
[ ] Thứ tự S0→S1→S2→S3→S4 và đường thay thế được xác định.
[ ] Đơn vị mỗi bước giữ nguyên, không đếm page views như users.
[ ] Chốt timezone, data_as_of, maturity và late-event policy.

CHẤT LƯỢNG ĐỊNH LƯỢNG
[ ] Canonical events đã khử retry và xử lý conflict.
[ ] Có server reconciliation cho payment/order confirmed.
[ ] N0>=N1>=N2>=N3>=N4; tổng phân khúc khớp tổng.
[ ] Có step conversion, cumulative conversion, drop count và drop rate.
[ ] Mẫu số 0 hiển thị N/A, không tùy tiện biến thành 0%.
[ ] Không lẫn mobile-at-entry với mobile-at-success.
[ ] Chênh tỷ lệ theo device không tự coi là hiệu ứng nhân quả.
[ ] Kiểm cross-device identity, nguồn cung, kênh, app version, bot/test.
[ ] Có quy tắc session/attempt/listing/order khi câu hỏi thay đổi.

NGHIÊN CỨU ĐỊNH TÍNH
[ ] Mẫu tuyển có người rơi ở nhiều chặng và người đã hoàn tất.
[ ] Báo rõ 16 trường hợp giả định theo ô tuyển, không giả là đại diện.
[ ] Có consent, quyền riêng tư và cách bảo vệ transcript/recording.
[ ] Câu hỏi trung lập, ưu tiên hành vi được quan sát hơn giả định dẫn dắt.
[ ] Codebook có định nghĩa mã và trường hợp không gắn.
[ ] Trích lời/quan sát tách khỏi suy diễn nhà nghiên cứu.
[ ] Có negative cases và các mã chủ đề có thể chồng lên nhau.
[ ] Không nhân tần suất mã trong phỏng vấn lên mẫu số funnel.

ĐỐI CHIẾU VÀ QUYẾT ĐỊNH
[ ] Joint display nối đúng stage/device giữa hai nguồn.
[ ] Có giả thuyết thay thế và dữ liệu có thể bác bỏ.
[ ] Mâu thuẫn log–lời kể được điều tra, không bỏ qua nguồn nào.
[ ] Telemetry đề xuất có hợp đồng, source of truth và privacy review.
[ ] Kịch bản uplift được ghi là sensitivity, không phải causal forecast.
[ ] Cải thiện bước trung gian không mặc định cải thiện confirmed/value.
[ ] Nếu A/B, randomization unit, ITT, primary, guardrails được chốt trước.
[ ] Không lọc sau randomization theo exposure để làm primary KPI.
[ ] Có outcome window, SRM, plan stopping, CI và thực tế business value.
[ ] Mỗi đề xuất có owner, ưu tiên, rủi ro, mốc đánh giá và hành động tiếp.
~~~

## 36. Kết luận: funnel định vị vấn đề, nghiên cứu định tính giúp giải thích

Trong bộ dữ liệu giả định **1.000 user**, funnel theo thứ tự có **620 user xem chi tiết**, **300 bắt đầu booking**, **180 gửi thanh toán** và **126 nhận xác nhận**: conversion từ entry **12,60%**. Chặng **Detail→Booking** có tỷ lệ không đi tiếp lớn nhất (**51,61%**); trên mobile web chỉ **40%** đi tiếp, so với **66%** ở desktop.

Mẫu **16 phỏng vấn giả định** được chọn theo điểm rơi cho thấy các chủ đề như cọc/hủy thiếu rõ ràng, phí bổ sung, lỗi điều hướng thanh toán và cách người dùng thành công vượt qua khó khăn. Những chủ đề ấy **bổ sung cơ chế có thể xảy ra**, nhưng **không chứng minh** bao nhiêu người trong 1.000 user gặp nguyên nhân đó, cũng không định lượng uplift của một thay đổi UX.

Một quy trình có căn cứ sẽ **kiểm chất lượng event**, đọc đúng step denominator, lấy mẫu nghiên cứu có mục đích và kiểm tra trường hợp phản ví dụ, rồi tạo **joint display** giữa số liệu và lời kể. Nếu cần thay đổi sản phẩm, hãy kiểm chứng bằng usability test/telemetry và A/B phù hợp, đo confirmed cùng kết quả kinh doanh về sau thay vì chỉ tối đa hóa một điểm click.

**Ghi nhớ:** **Funnel cho biết “ở đâu” và “bao nhiêu”; nghiên cứu định tính gợi ý “vì sao”; thiết kế kiểm chứng và thử nghiệm mới cho phép quyết định “làm gì” với mức chắc chắn phù hợp.**






