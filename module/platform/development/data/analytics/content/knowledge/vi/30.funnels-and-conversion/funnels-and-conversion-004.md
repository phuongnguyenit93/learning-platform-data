# Thiết lập thứ tự sự kiện, cửa sổ chuyển đổi và quy tắc đếm

Một dashboard báo **9 trong 12 khách có đủ bốn sự kiện** “xem kết quả tìm kiếm”, “xem tin”, “bắt đầu thanh toán”, “booking confirmed”. Vậy tỷ lệ hoàn tất funnel có phải **75%**? Chưa chắc. Một khách có thể mở thanh toán **trước** khi xem tin; booking có thể xảy ra **hơn một ngày sau**; một booking có thể thuộc **hành trình khác**; hoặc event `booking_confirmed` bị gửi lại hai lần.

Để tính funnel có thể tin cậy, cần xác định **thứ tự**, **cửa sổ chuyển đổi**, **mẫu số**, **đơn vị đếm** và **cách nối các event thuộc cùng hành trình** trước khi đọc số liệu. Chỉ viết `COUNT(DISTINCT user_id)` cho từng tên sự kiện không bảo đảm người đó đi qua các bước **theo đúng thứ tự**.

Bài này thuộc chương **Funnel và chuyển đổi** của module **DATA_ANALYTICS**. Người học sẽ chuyển câu hỏi kinh doanh thành hợp đồng đo lường, dùng Python/pandas để tạo và kiểm tra funnel có thứ tự, phân tích độ nhạy với cửa sổ thời gian và nhận diện các rủi ro dữ liệu. Mục đích là đưa ra khuyến nghị có căn cứ về điểm rơi chuyển đổi, **không biến tỷ lệ quan sát thành kết luận nhân quả**.

**Mọi người dùng, tin cho thuê, hành trình, booking và timestamp trong bài là dữ liệu giả định để học phương pháp**, không phải dữ liệu doanh nghiệp. Mã Python để thực hành; lượt biên soạn Markdown này **không chạy Python hoặc Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển mục tiêu sản phẩm thành **funnel có các bước, đơn vị phân tích và cohort entry rõ ràng**.
2. Phân biệt **unordered event coverage** với **strictly ordered funnel**.
3. Chọn mốc bắt đầu cửa sổ chuyển đổi và phân biệt **cửa sổ tính từ bước đầu** với **cửa sổ giữa từng cặp bước**.
4. Định nghĩa ranh giới thời gian: **event sau phải có timestamp lớn hơn event trước**, bước cuối **không muộn hơn 24 giờ** sau bước đầu.
5. Hiểu vai trò của **event time**, **ingestion time**, timezone, độ chính xác timestamp và quy tắc giải quyết hai event cùng thời điểm.
6. Chọn rõ **user-level**, **session-level** hoặc **attempt/journey-level funnel**, tránh trộn mẫu số.
7. Đếm **một khách tối đa một lần mỗi bước** trong một funnel được neo ở hành trình đầu, bất kể có retry, nhiều view hay nhiều booking.
8. Kiểm tra **booking đúng journey/checkout**, không gán booking thuộc hành trình khác chỉ vì cùng user.
9. Tính và giải thích **step conversion**, **cumulative conversion**, **drop-off tuyệt đối** và **end-to-end conversion**.
10. Phân tích **cross-device identity** mà không tự nối anonymous ID bằng suy đoán.
11. Nhận diện sai lệch do **chưa đủ cửa sổ theo dõi**, log đến muộn, event bị mất, timestamp lệch và event taxonomy thay đổi.
12. Chạy sensitivity với các cửa sổ **60 phút, 90 phút, 24 giờ và 48 giờ**.
13. Phân biệt **funnel phân tích hành vi** với **primary ITT metric** của một A/B test randomize theo người dùng.
14. Đọc giới hạn của một funnel có 12 khách, cân nhắc khoảng bất định và kiểm thử tracking.
15. Viết một báo cáo gắn kết phát hiện, nguyên nhân có thể, QA và bước phân tích/thiết kế thử nghiệm tiếp theo.

## 2. Câu hỏi kinh doanh và bốn bước cần theo dõi

**Câu hỏi minh họa:** “Trong các khách mở kết quả tìm kiếm chỗ ở, có bao nhiêu khách xem tin, bắt đầu checkout và có booking confirmed hợp lệ trong **24 giờ**, theo đúng thứ tự của **cùng một hành trình**?”

### 2.1. Funnel được chốt

| Bước | Event contract | Ý nghĩa | Điều kiện tính |
| --- | --- | --- | --- |
| **S1 — Vào funnel** | `search_results_viewed` | Người dùng thực sự xem được trang kết quả tìm kiếm | Anchor **đầu tiên** của user trong cohort |
| **S2 — Quan tâm một tin** | `listing_viewed` | Người dùng xem chi tiết tin | Xảy ra **sau S1** |
| **S3 — Bắt đầu đặt** | `checkout_started` | Người dùng mở luồng checkout | Xảy ra **sau S2** |
| **S4 — Hoàn tất** | `booking_confirmed` | Backend xác nhận booking hợp lệ | Xảy ra **sau S3**, trong cửa sổ và **cùng journey** |

**Đơn vị của báo cáo chính:** `user_id` đã được xác thực. Một user đi vào cohort ở **lần đầu phát sinh S1** trong kỳ tuyển. Event S2–S4 phải thuộc **cùng `journey_id` với S1**, theo mapping nghiệp vụ đã xác minh.

Cohort ví dụ có **12 người dùng**, tất cả có S1 tại **01/11/2026 09:00:00 UTC** để đơn giản hóa so sánh. Đây là lựa chọn dựng dữ liệu phục vụ phép tính tay, **không phải một mẫu ngẫu nhiên thực**.

### 2.2. Hợp đồng đơn vị, identity và thời gian

| Trường/quy tắc | Giá trị bài học | Vì sao quan trọng |
| --- | --- | --- |
| **Grain raw** | Một bản ghi event được nhận; có thể có retry | Không lấy raw rows làm số hoạt động duy nhất |
| **Grain canonical events** | Một **event logic** duy nhất theo `event_id` | Idempotent deduplication |
| **Grain funnel cohort** | Một hàng **user** được neo ở S1 đầu tiên | Mẫu số ban đầu rõ |
| **Identity** | Verified `user_id` | Cho phép nối Web–App nếu cùng account |
| **Journey** | `journey_id` đáng tin, liên kết được backend booking | Tránh nối nhầm hai ý định đặt |
| **Order** | `event_at_utc` **tăng nghiêm ngặt** qua các bước | Event cùng timestamp không tự đủ thứ tự |
| **Cửa sổ chính** | S4 không muộn hơn **24 giờ từ S1** | Một mốc neo nhất quán |
| **Biên cửa sổ** | Chấp nhận `t_S4 <= t_S1 + 24h`; không chấp nhận +24h01m | Không mơ hồ điều kiện biên |
| **Thời điểm event** | Event time (UTC), từ nguồn đã xác minh | Ingestion time có thể trễ/đảo thứ tự |
| **Bước lặp** | Chọn event hợp lệ **sớm nhất sau bước đã khớp** | Một bước không bị đếm nhiều lần |
| **Gặp event không thuộc funnel** | Bỏ qua về mặt tiến độ, không tự hủy funnel | `payment_failed` có thể là diagnostic |
| **Maturity** | Chỉ kết luận S4 sau khi cohort có **đủ 24 giờ event-time** và dữ liệu đủ watermark | Khách mới chưa có đủ cơ hội |
| **Nhóm chưa hoàn tất** | Giữ trong cohort ở bước sâu nhất họ đã đạt | Không lọc chỉ người booking |
| **Phiên sử dụng** | **Không** phải khóa funnel chính của bài | Một journey có thể đi qua nhiều phiên |

**Quy ước nghiêm ngặt:** nếu S1 và S2 có cùng timestamp, **S2 không được coi là sau S1** trong phép đếm chính. Nếu hệ thống có `sequence_number` hoặc causal parent event ID đáng tin, nhóm có thể chốt quy tắc xử lý tie khác. Không suy thứ tự chỉ từ tên event hay thứ tự row trong kho dữ liệu.

### 2.3. Tại sao chọn S1 là “vào funnel”?

Funnel ở bài là **search-to-booking funnel**. Những người tạo account nhưng chưa mở kết quả tìm kiếm **không thuộc mẫu số S1**. Nếu business muốn conversion từ **eligible users → booking**, cần một funnel khác có bước đầu `eligible/assigned`.

Đặc biệt trong A/B test, treatment có thể làm thay đổi khả năng phát sinh S1. Nếu chỉ lấy user đã S1 rồi so treatment/control, ta có thể **điều kiện hóa trên một hành vi hậu randomization**, làm sai câu hỏi ITT ban đầu.

## 3. Khác nhau giữa “có đủ event” và “đi đúng funnel”

### 3.1. Unordered coverage

Một cách làm thường gặp:

~~~sql
-- Mã minh họa ý tưởng, không phải truy vấn production.
SELECT user_id
FROM canonical_events
WHERE event_name IN (
  'search_results_viewed',
  'listing_viewed',
  'checkout_started',
  'booking_confirmed'
)
GROUP BY user_id
HAVING COUNT(DISTINCT event_name) = 4;
~~~

Truy vấn này trả lời: “User **từng có** đủ bốn loại event trong tập dữ liệu được đưa vào.”

Nó **không** bảo đảm:

- `listing_viewed` xảy ra sau `search_results_viewed`;
- `checkout_started` xảy ra sau `listing_viewed`;
- booking được confirmed **trong 24 giờ**;
- booking thuộc **cùng journey** với luồng tìm kiếm;
- mỗi event có nguồn timestamp, identity và business status đúng.

Trong ví dụ bài, **9/12 user = 75%** có đủ bốn tên event khi bỏ qua các ràng buộc này, nhưng số **hoàn tất đúng funnel** chỉ có **5/12 = 41,67%**.

### 3.2. Ordered funnel có anchor

Với user \(u\), gọi \(t_{u,1}\) là **S1 đầu tiên** và lần lượt tìm các event hợp lệ:

\[
\boxed{
t_{u,1}<t_{u,2}<t_{u,3}<t_{u,4}
\le t_{u,1}+24\text{ giờ}.
}
\]

Tất cả event phải thuộc **cùng user và journey đã chốt**. Quy tắc phép so sánh ở mỗi bước:

\[
t_{u,j}
=\min\left\{t:
\begin{array}{l}
\text{event}(u,\text{journey})=S_j,\\
t>t_{u,j-1},\\
t\le t_{u,1}+24\text{ giờ}
\end{array}\right\}.
\]

Nếu tập hợp rỗng ở một bước, user **dừng tại bước trước**, không được “nhảy cóc” để lấy S4. Một user có nhiều lượt xem tin sau S1 vẫn chỉ đạt S2 **một lần** trong funnel user-level đã neo.

### 3.3. Thứ tự, cửa sổ và journey là ba điều kiện độc lập

Một người có đủ event, thậm chí event theo đúng thứ tự, vẫn có thể **không** hoàn tất funnel nếu booking xảy ra quá cửa sổ. Tương tự, event trong 24 giờ nhưng booking thuộc journey khác **không phải S4 của hành trình được neo**.

Vì vậy quy tắc đếm phải là **hội của các điều kiện**, không chỉ chọn một điều kiện thuận lợi rồi gọi là funnel conversion.

## 4. Dữ liệu giả định: 12 khách và những trường hợp dễ nhầm

Các user u01–u12 cùng có S1 lúc **01/11/2026 09:00 UTC**; bên dưới là thời gian của các event **tính bằng phút từ S1**. Ký hiệu: `S` = search results, `L` = listing, `C` = checkout, `B` = booking confirmed. Trừ khi ghi khác, mọi event của một user thuộc cùng journey.

| User | Chuỗi event minh họa | Điểm cần quan sát | Bước sâu nhất hợp lệ |
| --- | --- | --- | --- |
| **u01** | S0 → L3 → C10 → B25 | Đúng thứ tự, cùng journey, trong 24h | **S4** |
| **u02** | S0 → L5 → C15 → B65 | Qua 60 phút nhưng trong 24h | **S4** |
| **u03** | S0 → **C4** → L6 → B8 | Checkout **trước** listing; không có checkout sau L | **S2** |
| **u04** | S0 → L2 → C8 → **B1441** | Booking **24 giờ 1 phút** sau S1 | **S3** |
| **u05** | **S0 và L0** → C2 → B5 | S1/S2 cùng timestamp, không có proof thứ tự | **S1** |
| **u06** | S0 → L2 → L4 → C5 → B8 → B12 | Lặp view và có hai booking; **đếm user một lần** | **S4** |
| **u07** | S0 → L10 | Không có checkout | **S2** |
| **u08** | S0 | Không có listing | **S1** |
| **u09** | S0 trên Web → L3, C10, B15 trên App | **Đổi thiết bị, cùng verified user** | **S4** |
| **u10** | S0 → L2 → C4 → B25 | Booking đúng event time nhưng **đến warehouse muộn** | **S4** khi dữ liệu đủ |
| **u11** | S0 → L2 → C4 → `payment_failed`8 | Lỗi thanh toán không phải booking confirmed | **S3** |
| **u12** | S0 → L2 → C5 → **B8 ở journey khác** | Không được gắn booking khác journey vào S4 | **S3** |

**Các số 0, 3, 10, 25... là phút kể từ S1**, không phải thứ tự row đến pipeline. Cửa sổ 24h là **1.440 phút**. Đối với u04, `1441 > 1440`, nên booking nằm ngoài cửa sổ dù chỉ hơn một phút.

Dữ liệu raw có **46 hàng**, gồm **45 event logic** và **một bản retry** có trùng `event_id`. Sau chống trùng còn **45 event hợp lệ**, trong đó có **10 sự kiện `booking_confirmed`**, nhưng **chỉ năm user hoàn tất funnel theo contract**.

## 5. Đếm bằng tay: 12 → 10 → 8 → 5

### 5.1. S1 có 12 khách

Tất cả 12 user đều có `search_results_viewed` đầu tiên và được đưa vào cohort.

\[
N_1=\boxed{12}.
\]

Đó là **12 user**, không phải 12 phiên, 12 booking hay 12 lần mở ứng dụng.

### 5.2. S2 còn 10 khách

Có event `listing_viewed` **sau** S1, cùng journey, trong 24h:

\[
\{u01,u02,u03,u04,u06,u07,u09,u10,u11,u12\}.
\]

u05 có L cùng timestamp với S; u08 không có L.

\[
N_2=\boxed{10},\qquad
\text{S1→S2}=\frac{10}{12}=\boxed{83{,}33\%}.
\]

### 5.3. S3 còn 8 khách

Trong 10 user đã đạt S2, hai người không có checkout **sau** listing:

- u03: checkout ở phút 4 nhưng listing ở phút 6;
- u07: chưa có checkout.

Nhóm tới S3:

\[
\{u01,u02,u04,u06,u09,u10,u11,u12\}.
\]

\[
N_3=\boxed{8},\qquad
\text{S2→S3}=\frac{8}{10}=\boxed{80{,}00\%}.
\]

**Không** lấy 10 checkout event chia 10 listing user: thứ nhất event và user khác grain, thứ hai checkout trước listing vẫn có thể được đếm sai.

### 5.4. S4 còn 5 khách

Trong tám user đạt S3:

- u04 booking quá 24h từ S1;
- u11 không có booking confirmed;
- u12 có booking confirmed nhưng thuộc journey khác.

Nhóm hoàn tất:

\[
\{u01,u02,u06,u09,u10\}.
\]

\[
N_4=\boxed{5},\qquad
\text{S3→S4}=\frac{5}{8}=\boxed{62{,}50\%}.
\]

**End-to-end conversion:**

\[
\boxed{
\text{S1→S4}=\frac{5}{12}=41{,}67\%.
}
\]

### 5.5. Tóm tắt funnel

| Bước | User đến bước | % so bước trước | % tích lũy so S1 | Rời trước bước kế tiếp |
| --- | ---: | ---: | ---: | ---: |
| **S1 — Search** | **12** | — | **100%** | **2** |
| **S2 — Listing** | **10** | **83,33%** | **83,33%** | **2** |
| **S3 — Checkout** | **8** | **80,00%** | **66,67%** | **3** |
| **S4 — Confirmed** | **5** | **62,50%** | **41,67%** | — |

**Drop-off** là số user có bước hiện tại nhưng không đạt bước kế tiếp theo contract. Với mẫu rất nhỏ, **ba người không đạt S4** chưa đủ chứng minh checkout có lỗi nghiêm trọng; cần xem error event, nguyên nhân thanh toán, mẫu số lớn hơn và bất định.

### 5.6. Kiểm tra tỷ lệ chuỗi nhân

Vì các nhóm hoàn tất là tập con lồng nhau:

\[
\frac{N_4}{N_1}
=\frac{N_2}{N_1}
\times\frac{N_3}{N_2}
\times\frac{N_4}{N_3}.
\]

Với dữ liệu:

\[
\frac{10}{12}\times\frac{8}{10}\times\frac{5}{8}
=\boxed{\frac{5}{12}}.
\]

Nếu dashboard nhân ra tỷ lệ khác hẳn **overall** khi các bước cùng cohort và cùng quy tắc, phải kiểm tra mẫu số, cửa sổ và việc trộn đơn vị.

## 6. Cửa sổ chuyển đổi: ba cách thường bị nhầm

### 6.1. Cửa sổ từ bước đầu — lựa chọn chính của bài

Funnel chính chấp nhận một user đến S4 nếu:

\[
0<t_{4}-t_{1}\le24\text{ giờ}
\]

và đã đi qua S2, S3 đúng thứ tự/cùng journey.

- u02: B65 phút → **hợp lệ**.
- u04: B1441 phút → **không hợp lệ**.
- Event đúng **1440 phút** được tính nếu các bước trước hợp lệ và timestamp source đáng tin.

Cần chốt rõ **tính bằng 24 giờ rolling**, không phải “trước 23:59 cùng ngày lịch”. Một khách bắt đầu lúc 23:50 vẫn có tới 23:50 ngày kế theo rolling 24h.

### 6.2. Cửa sổ giữa từng cặp bước

Một hợp đồng khác là:

\[
0<t_{j}-t_{j-1}\le W_j
\]

cho mỗi cặp bước. Nếu mỗi khoảng cho phép 24h, tổng S1→S4 có thể lên tới **72h** cho bốn bước. Điều đó **khác** hợp đồng “S4 trong 24h từ S1”.

Một số sản phẩm cần cửa sổ khác nhau:

- Search→Listing: trong 30 phút;
- Listing→Checkout: trong 2 giờ;
- Checkout→Booking: trong 24 giờ.

**Phải viết rõ cả ba \(W_j\)** và kết luận conversion theo policy nào. Không dùng một nút “conversion window = 24h” mà không biết công cụ tính từ step nào.

### 6.3. Cửa sổ theo phiên sử dụng

Nếu chỉ cho phép các event trong **cùng session**, chuyển Web→App hoặc gián đoạn ≥30 phút có thể tách một journey hợp lệ thành nhiều phiên. Với user u09, account verified cho phép nối cross-device trong funnel user-level; **session-scoped funnel** có thể loại u09 khỏi cohort hoặc tách hành trình.

Sessionized conversion có thể hữu ích cho mục đích UX theo phiên, nhưng **khác** câu hỏi “bao nhiêu người đã booking trong 24 giờ từ khi tìm kiếm”.

### 6.4. Sensitivity theo cửa sổ

Giữ nguyên strict order, unit user, cùng journey và data completeness:

| Cửa sổ từ S1 đến S4 | User hoàn tất | End-to-end conversion | Thay đổi so 24h |
| --- | ---: | ---: | --- |
| **60 phút** | **4** | **33,33%** | u02 B65 không đủ |
| **90 phút** | **5** | **41,67%** | u02 được tính |
| **24 giờ** | **5** | **41,67%** | Không thêm user so 90 phút |
| **48 giờ** | **6** | **50,00%** | u04 B1441 được tính |

Lưu ý nếu tăng cửa sổ từ 24h sang 48h, **maturity** cần theo dõi đủ 48h. Cửa sổ dài hơn không luôn tốt hơn: booking sau hai ngày có thể gắn với **lần tìm kiếm khác**. `journey_id`/checkout attribution càng quan trọng khi cửa sổ kéo dài.

## 7. Đơn vị đếm: user, session, attempt và booking

### 7.1. User-level funnel

Một user chỉ được vào **một lần** ở S1 đầu tiên trong cohort, các bước sau là cờ 0/1, nên:

\[
0\le N_4\le N_3\le N_2\le N_1.
\]

Ưu điểm: mẫu số trực quan cho “bao nhiêu user đi qua funnel”. Hạn chế: nếu khách thử nhiều hành trình, việc chỉ neo vào journey đầu tiên có thể **bỏ qua booking ở journey thứ hai**. Đây là **chính sách estimand**, không nhất thiết là data loss.

### 7.2. Attempt/journey-level funnel

Mỗi `journey_id` có thể là một lần thử; một user có thể có nhiều journeys. Mẫu số là **số hành trình đủ điều kiện**, không phải user. Hữu ích cho vấn đề “bao nhiêu checkout attempts thành công”.

Cần phân biệt:

- journey bắt đầu khi nào, có event thật hay suy từ ID;
- mỗi booking được quy về journey nào;
- một booking có bị gắn đồng thời vào hai attempts không;
- retry và resumed checkout là cùng attempt hay attempt mới;
- người dùng có nhiều journeys tương quan, không thể xem mọi journey như các quan sát độc lập khi làm suy luận thống kê.

### 7.3. Session-level funnel

Mẫu số là phiên theo session contract. Khi user đổi thiết bị hoặc quay lại sau bất hoạt, session có thể tách; tên metric phải nêu session scope/timeout/version.

Không thay “per user conversion” bằng “per session conversion” mà vẫn ghi chung nhãn **“conversion rate”**.

### 7.4. Event-level counting và retry

Trong ví dụ, u06 có:

- hai `listing_viewed`;
- hai `booking_confirmed` khác `booking_id`;
- một log retry của `listing_viewed` với **cùng event_id**.

Đối với **user-level funnel**, u06 vẫn đóng góp:

\[
1\text{ user S1},\quad1\text{ user S2},
\quad1\text{ user S3},\quad1\text{ user S4}.
\]

Nếu KPI cần **số booking**, phải xử lý `booking_id` (mỗi booking logic một lần); nếu KPI cần **số phiên**, phải xử lý `session_id`. Cùng bảng raw không có nghĩa cùng mẫu số.

## 8. Thứ tự sự kiện: event time, duplicate, ties và data lateness

### 8.1. Event time khác thời điểm nhận log

| Trường | Nghĩa | Vai trò |
| --- | --- | --- |
| `event_at_utc` | Khi hành vi/trạng thái business xảy ra | Tính thứ tự và cửa sổ |
| `received_at_utc` | Khi pipeline nhận event | Kiểm tra lateness và snapshot |
| `processed_at_utc` | Khi job xử lý/biến đổi | Audit/rebuild, không tự thay event time |
| `event_id` | ID sự kiện logic | Dedupe retry |
| `booking_id` | ID booking nghiệp vụ | Dedupe cùng booking, xử lý status |
| `checkout_attempt_id` | ID luồng thanh toán nếu có | Nối checkout với booking |
| `journey_id` | ID hành trình đã định nghĩa rõ | Nối các bước trong cùng journey |

Một event u10 xảy ra lúc **01/11 09:25 UTC** nhưng được warehouse nhận **04/11 09:25 UTC**. Ở snapshot chạy ngày 03/11, event này chưa có dù user đã booking trong 24h. Nếu gán `event=0` rồi kết luận “chưa chuyển đổi” mà không công bố data completeness, dashboard sẽ **thấp hơn thực tế**.

### 8.2. Dedupe phải đứng trước funnel

Một event được gửi lại do mạng lỗi không phải một hành vi mới. Dedupe theo `event_id` nếu cùng ID đại diện một event logic; kiểm tra những bản cùng ID có payload xung đột.

Tại booking backend, **một booking có thể phát sinh nhiều event ID** cho các cập nhật trạng thái. Khi cần đếm booking logic, dùng `booking_id` và quy tắc trạng thái nghiệp vụ; **không chỉ dedupe event_id**.

### 8.3. Sự kiện cùng timestamp và tie-break

u05 có S0 và L0:

- Nếu contract dùng **strict event time** \(t_L>t_S\), u05 chỉ tới **S1**.
- Nếu backend có sequence number/causal parent chứng minh L xảy ra sau S ở cùng timestamp được làm tròn, có thể xây rule khác.
- Nếu chỉ biết hai event cùng giây từ client clock, không có bằng chứng để tạo thứ tự bằng cách sort `event_name` hoặc `event_id`.

**Sort ổn định** giúp kết quả deterministic nhưng **không tự cung cấp thứ tự nhân quả** khi timestamp bằng nhau. Hợp đồng phải xử lý granularity của timestamp/sequence.

### 8.4. Event đảo thứ tự lúc ingestion

u03 có checkout ở phút 4, listing ở phút 6. Không thể “sửa” bằng cách reorder dựa vào tên bước. Nếu timeline đáng tin, đây là hành vi **không đúng funnel đã định** hoặc event instrumentation có vấn đề cần kiểm tra.

Khi log có received time đảo thứ tự, sắp theo event time đã xác minh; **không tự hoán đổi event time** để làm funnel đẹp hơn.

### 8.5. Late event, watermark và snapshot

Cho horizon 24h:

- một user vào cohort ở t₀ chỉ **mature** về mặt event-time khi snapshot đã vượt ít nhất t₀+24h;
- nhưng event nằm trong cửa sổ có thể **đến warehouse muộn**;
- do vậy cần thêm chính sách **allowed lateness/watermark**, bảo đảm dữ liệu tương đối hoàn chỉnh trước khi “finalize” funnel.

Nếu late event mới đến làm thay đổi stage count từ 4/12 lên 5/12, **không kết luận sản phẩm tốt lên**; đó là **correction của dữ liệu lịch sử**.

## 9. Cùng user nhưng khác journey hoặc đổi thiết bị

### 9.1. Đổi Web→App

u09 bắt đầu S1 trên Web, sau đó L/C/B trên App, tất cả có cùng **verified user_id** và journey.

- Với **user-level ordered funnel** của bài: u09 **hoàn tất S4**.
- Nếu bắt buộc cùng device với S1: u09 **không đạt S2** trên device Web, dù vẫn hoàn tất booking trên App.

Không mô tả hai kết quả này là lỗi của nhau khi metric khác nhau. Tên funnel và chú thích phải nói rõ cross-device policy.

### 9.2. Booking khác journey

u12 có S/L/C thuộc `journey-u12`, nhưng booking thuộc `journey-u12-other`. Nếu chỉ lọc cùng user rồi lấy booking đầu tiên sau checkout, u12 có thể bị **gán nhầm hoàn tất**.

Để nối chính xác nên ưu tiên:

1. `booking_id` được backend liên kết với `checkout_attempt_id`;
2. `checkout_attempt_id` liên kết với `journey_id` hoặc `listing_id`;
3. user identity được xác thực;
4. cửa sổ thời gian hợp lý.

**Không** dùng thời gian gần nhau để khẳng định booking khác hành trình là hiệu quả của bước checkout đang nghiên cứu nếu không có liên kết nghiệp vụ.

### 9.3. Người chưa đăng nhập

Nếu S1 có `anonymous_id` nhưng S4 có `user_id`, muốn nối cần identity policy đã được phép và mapping deterministic. Không tự nối dựa vào fingerprint/IP. Trong bài, tất cả 12 user có verified user ID, để tập trung vào quy tắc funnel; production phải thiết kế riêng anonymous→login.

### 9.4. Một user mở nhiều hành trình song song

Cùng user có thể so sánh hai tin và bắt đầu hai checkout attempts. Một pipeline chỉ sắp event theo user rồi ghép S1 của journey A với L của B, C của A và booking của B sẽ **tạo “hành trình ảo”**. Khi metric cần hành trình cụ thể, xác định và audit `journey_id` hoặc khóa liên kết tương ứng.

## 10. Cách tính step conversion và drop-off

Với \(N_j\) là số user đạt tới bước \(j\) theo một funnel lồng nhau:

**Step conversion:**

\[
\boxed{
CR_{j\to j+1}=\frac{N_{j+1}}{N_j}
}
\quad(N_j>0).
\]

**Cumulative conversion:**

\[
\boxed{
CR_{1\to j}=\frac{N_j}{N_1}
}.
\]

**Drop-off số user:**

\[
\boxed{
D_{j\to j+1}=N_j-N_{j+1}.
}
\]

**Step drop-off rate:**

\[
1-CR_{j\to j+1}.
\]

Trong ví dụ:

- S1→S2: CR=83,33%, drop-off=16,67% (2 user).
- S2→S3: CR=80,00%, drop-off=20,00% (2 user).
- S3→S4: CR=62,50%, drop-off=37,50% (3 user).
- S1→S4: end-to-end CR=41,67% (5 user).

**Không cộng phần trăm drop-off của các bước** để suy overall: mỗi tỷ lệ có mẫu số riêng. Cũng không báo “mất 37,5% khách hàng” mà bỏ chữ “trong số **tám khách đã đạt S3**”.

### 10.1. Thống kê suy luận và giới hạn

Với **5/12** người hoàn tất, tỷ lệ mẫu **41,67%** có độ bất định lớn. Một **Wilson interval 95% xấp xỉ** cho tỷ lệ trong mẫu nhị thức độc lập là khoảng **[19,3%; 68,1%]**. Ví dụ này **không được coi như dự báo chính xác** cho traffic thật, vì 12 khách được dựng sẵn và các giả định độc lập/phân phối chưa được chứng minh.

Một thay đổi 1–2 user có thể làm phần trăm tăng rất lớn. Đừng chọn một bước “đáng ưu tiên nhất” chỉ từ tỷ lệ thấp trong mẫu nhỏ mà chưa kiểm tra event coverage, volume thật và định lượng tác động của cải thiện UX.

### 10.2. So funnel theo A/B test

Nếu randomize theo user, primary ITT thường nên giữ **mọi eligible assigned user** trong mẫu số và tính booking outcome ở một cửa sổ đã chốt. Funnel từ S1 là **phân tích hành trình bổ sung**, bởi chính treatment có thể ảnh hưởng khả năng đạt S1/S2/S3.

Tránh so p-value của các tỷ lệ ở mỗi bước rồi chỉ công bố bước có ý nghĩa thống kê; đó là **multiple testing và selective reporting**. Nếu nghiên cứu treatment effects lên từng bước, chốt metric/hierarchy và phương pháp suy luận theo đơn vị randomization, cùng cửa sổ dữ liệu và chính sách guardrail.

## 11. Thực hành Python: dựng 45 event logic và tính funnel có thứ tự

Các ô dưới đây dùng **pandas, NumPy**, tùy chọn **matplotlib**, **SciPy**. Chúng tạo dữ liệu giả định từ đầu, không tải file ngoài. Mỗi ô có kiểm tra để người học đối chiếu phép tính.

**Cần chạy theo thứ tự** nếu thực hành. Dữ liệu được xây dựng có chủ đích cho các case biên; mã chưa được thực thi trong lượt viết Markdown này. Các con số kỳ vọng trong assertion là một phần của đề thực hành, không phải xác nhận QA tự động đã diễn ra.

### Ô 1 — Khai báo contract, thời gian và thứ tự bước

~~~python
import numpy as np
import pandas as pd

BASE_UTC = pd.Timestamp("2026-11-01T09:00:00Z")
EARLY_SNAPSHOT_UTC = pd.Timestamp("2026-11-03T12:00:00Z")
FINAL_SNAPSHOT_UTC = pd.Timestamp("2026-11-05T00:00:00Z")

STEPS = [
    "search_results_viewed",
    "listing_viewed",
    "checkout_started",
    "booking_confirmed",
]
WINDOW_24H = pd.Timedelta(hours=24)
METRIC_VERSION = "user_first_search_24h_ordered_v1"

assert len(STEPS) == 4
assert WINDOW_24H == pd.Timedelta(minutes=1440)
assert FINAL_SNAPSHOT_UTC > EARLY_SNAPSHOT_UTC > BASE_UTC

print("Ordered funnel:", " -> ".join(STEPS))
print("Unit: verified user; first S1; same journey; event-time strict.")
~~~

Thứ tự bước là **một lựa chọn phân tích**, không phải cách “sắp xếp bảng” của pandas. Việc cố định `STEPS` giúp tránh thay thứ tự sau khi xem tỷ lệ.

### Ô 2 — Sinh bảng event với tình huống biên

~~~python
rows = []

def add_event(
    user_id, event_name, minutes_from_anchor,
    *, device_id="web", journey_id=None,
    booking_id=None, received_lag_minutes=2,
):
    eid = f"evt{len(rows)+1:03d}"
    event_at = (
        BASE_UTC
        + pd.Timedelta(minutes=minutes_from_anchor)
    )
    received_at = (
        event_at
        + pd.Timedelta(minutes=received_lag_minutes)
    )
    rows.append({
        "event_id": eid,
        "user_id": user_id,
        "journey_id": (
            journey_id
            if journey_id is not None
            else f"journey-{user_id}"
        ),
        "device_id": device_id,
        "event_name": event_name,
        "event_at_utc": event_at,
        "received_at_utc": received_at,
        "booking_id": booking_id,
    })

# u01: hoàn tất chuẩn.
add_event("u01", STEPS[0], 0)
add_event("u01", STEPS[1], 3)
add_event("u01", STEPS[2], 10)
add_event("u01", STEPS[3], 25, booking_id="b01")

# u02: booking phút 65, đúng 24h nhưng không đúng 60m.
add_event("u02", STEPS[0], 0)
add_event("u02", STEPS[1], 5)
add_event("u02", STEPS[2], 15)
add_event("u02", STEPS[3], 65, booking_id="b02")

# u03: checkout trước listing.
add_event("u03", STEPS[0], 0)
add_event("u03", STEPS[2], 4)
add_event("u03", STEPS[1], 6)
add_event("u03", STEPS[3], 8, booking_id="b03")

# u04: booking ở phút 1441, quá 24h một phút.
add_event("u04", STEPS[0], 0)
add_event("u04", STEPS[1], 2)
add_event("u04", STEPS[2], 8)
add_event("u04", STEPS[3], 1441, booking_id="b04")

# u05: search và listing cùng timestamp.
add_event("u05", STEPS[0], 0)
add_event("u05", STEPS[1], 0)
add_event("u05", STEPS[2], 2)
add_event("u05", STEPS[3], 5, booking_id="b05")

# u06: listing lặp, hai booking khác booking_id.
add_event("u06", STEPS[0], 0)
add_event("u06", STEPS[1], 2)
add_event("u06", STEPS[1], 4)
add_event("u06", STEPS[2], 5)
add_event("u06", STEPS[3], 8, booking_id="b06a")
add_event("u06", STEPS[3], 12, booking_id="b06b")

# u07 chỉ xem tin; u08 chỉ xem kết quả tìm kiếm.
add_event("u07", STEPS[0], 0)
add_event("u07", STEPS[1], 10)
add_event("u08", STEPS[0], 0)

# u09 đổi Web→App, cùng user/journey.
add_event("u09", STEPS[0], 0, device_id="web09")
add_event("u09", STEPS[1], 3, device_id="app09")
add_event("u09", STEPS[2], 10, device_id="app09")
add_event(
    "u09", STEPS[3], 15,
    device_id="app09", booking_id="b09",
)

# u10: booking event đúng giờ nhưng pipeline nhận sau 3 ngày.
add_event("u10", STEPS[0], 0)
add_event("u10", STEPS[1], 2)
add_event("u10", STEPS[2], 4)
add_event(
    "u10", STEPS[3], 25, booking_id="b10",
    received_lag_minutes=3 * 24 * 60,
)

# u11 thanh toán lỗi: không có booking confirmed.
add_event("u11", STEPS[0], 0)
add_event("u11", STEPS[1], 2)
add_event("u11", STEPS[2], 4)
add_event("u11", "payment_failed", 8)

# u12 booking khác journey với S1/L/C.
add_event("u12", STEPS[0], 0)
add_event("u12", STEPS[1], 2)
add_event("u12", STEPS[2], 5)
add_event(
    "u12", STEPS[3], 8,
    journey_id="journey-u12-other",
    booking_id="b12",
)

events = pd.DataFrame(rows)

assert len(events) == 45
assert events["event_id"].is_unique
assert events["user_id"].nunique() == 12
assert events["event_at_utc"].notna().all()
assert events["received_at_utc"].notna().all()
print(events.head(8).to_string(index=False))
~~~

Trong ví dụ, mỗi user có **verified user ID**. Trường `journey_id` của booking ở production cần được suy ra từ mối liên kết **checkout/transaction** đáng tin, không nên được tạo ngẫu nhiên rồi coi là sự thật.

### Ô 3 — Mô phỏng retry và thứ tự log đến pipeline

~~~python
# Retry của một listing event: cùng event_id và payload,
# nhưng có received_at khác.
retry = events.loc[
    events["user_id"].eq("u06")
    & events["event_name"].eq("listing_viewed")
].head(1).copy()

retry["received_at_utc"] += pd.Timedelta(minutes=15)

raw = (
    pd.concat([events, retry], ignore_index=True)
    .sample(frac=1, random_state=19)
    .reset_index(drop=True)
)

assert len(raw) == 46
assert raw["event_id"].duplicated().sum() == 1

canonical = (
    raw.sort_values(
        ["received_at_utc", "event_id"],
        kind="mergesort",
    )
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(canonical) == 45
assert canonical["event_id"].is_unique
assert canonical["user_id"].nunique() == 12

print("Raw rows (with retry):", len(raw))
print("Canonical event logic rows:", len(canonical))
~~~

Thứ tự `raw` đã bị trộn; session/funnel **không được dựa vào thứ tự dataframe hoặc received timestamp**. Dedupe theo `event_id` chỉ hợp lệ nếu các bản lặp có payload business nhất quán; nếu trùng ID nhưng khác user/journey/event time, cần quarantine.

### Ô 4 — Chạy QA event taxonomy, booking ID và payload trùng

~~~python
allowed_names = set(STEPS) | {"payment_failed"}

assert canonical["event_name"].isin(allowed_names).all()
assert canonical["event_at_utc"].le(
    canonical["received_at_utc"]
).all()
assert canonical["user_id"].notna().all()
assert canonical["journey_id"].notna().all()
assert canonical["device_id"].notna().all()

bookings = canonical.loc[
    canonical["event_name"].eq("booking_confirmed")
]
assert len(bookings) == 10
assert bookings["booking_id"].notna().all()
assert bookings["booking_id"].is_unique

# Payload business của cùng event_id phải thống nhất qua retry.
fields = [
    "user_id", "journey_id", "device_id",
    "event_name", "event_at_utc", "booking_id",
]
variants_per_event_id = (
    raw.groupby("event_id")[fields].nunique(dropna=False)
)
assert variants_per_event_id.le(1).all().all()

event_counts = canonical["event_name"].value_counts()
assert event_counts["search_results_viewed"] == 12
assert event_counts["listing_viewed"] == 12
assert event_counts["checkout_started"] == 10
assert event_counts["booking_confirmed"] == 10
assert event_counts["payment_failed"] == 1

print(event_counts)
~~~

Số **10 booking confirmed events** ở kho dữ liệu không có nghĩa 10 user đã hoàn tất funnel. Các booking của u03/u04/u05/u12 không thỏa ít nhất một quy tắc thứ tự/cửa sổ/journey. u06 có **hai booking** nhưng chỉ là một user trong funnel user-level.

### Ô 5 — Neo cohort vào S1 đầu tiên của mỗi user

~~~python
anchors = (
    canonical.loc[
        canonical["event_name"].eq(STEPS[0])
    ]
    .sort_values(
        ["user_id", "event_at_utc", "event_id"],
        kind="mergesort",
    )
    .drop_duplicates("user_id", keep="first")
    .reset_index(drop=True)
)

assert len(anchors) == 12
assert anchors["user_id"].is_unique
assert anchors["event_at_utc"].eq(BASE_UTC).all()

anchors = anchors[[
    "user_id", "journey_id", "device_id",
    "event_at_utc", "event_id",
]].copy()

print(anchors.to_string(index=False))
~~~

Dù trong dữ liệu này mỗi user chỉ có một S1, quy tắc **lấy đầu tiên** đã được viết tường minh để khi có nhiều lượt search không vô tình chọn hành trình có booking thuận lợi nhất.

### Ô 6 — Hàm ordered funnel: event time nghiêm ngặt, một journey

~~~python
def ordered_funnel(
    event_frame, anchor_frame,
    window_minutes=1440,
    require_same_journey=True,
    require_same_device=False,
):
    """
    Một dòng/user, neo tại S1 đầu tiên.
    Mỗi bước sau phải:
      - đúng tên event;
      - event_time > event_time bước trước;
      - event_time <= S1 + window;
      - cùng user và (mặc định) cùng journey.
    Khi require_same_device=True, chỉ dùng device của S1.
    """
    if window_minutes <= 0:
        raise ValueError("Cửa sổ phải dương")
    if anchor_frame["user_id"].duplicated().any():
        raise ValueError("Mỗi user chỉ được có một anchor")

    ordered = event_frame.sort_values(
        ["event_at_utc", "event_id"],
        kind="mergesort",
    )
    window = pd.Timedelta(minutes=window_minutes)
    records = []

    for anchor in anchor_frame.itertuples(index=False):
        group = ordered.loc[
            ordered["user_id"].eq(anchor.user_id)
        ]

        if require_same_journey:
            group = group.loc[
                group["journey_id"].eq(anchor.journey_id)
            ]

        if require_same_device:
            group = group.loc[
                group["device_id"].eq(anchor.device_id)
            ]

        deadline = anchor.event_at_utc + window
        previous_time = anchor.event_at_utc

        result = {
            "user_id": anchor.user_id,
            "journey_id": anchor.journey_id,
            "anchor_device_id": anchor.device_id,
            "anchor_at_utc": anchor.event_at_utc,
            STEPS[0]: True,
            f"t_{STEPS[0]}": anchor.event_at_utc,
            f"id_{STEPS[0]}": anchor.event_id,
        }

        for step in STEPS[1:]:
            result[step] = False
            valid = group.loc[
                group["event_name"].eq(step)
                & group["event_at_utc"].gt(previous_time)
                & group["event_at_utc"].le(deadline)
            ]

            if valid.empty:
                break

            chosen = valid.iloc[0]
            result[step] = True
            result[f"t_{step}"] = chosen["event_at_utc"]
            result[f"id_{step}"] = chosen["event_id"]
            previous_time = chosen["event_at_utc"]

        records.append(result)

    return (
        pd.DataFrame(records)
        .sort_values("user_id")
        .reset_index(drop=True)
        .fillna({step: False for step in STEPS})
    )
~~~

**Greedy matching** chọn event hợp lệ **sớm nhất sau event bước trước**; với điều kiện chỉ cần chuỗi tăng thời gian và deadline chung, việc chọn sớm giúp không bỏ lỡ một chuỗi hợp lệ về sau. Nếu hợp đồng thêm cửa sổ riêng từng bước, ràng buộc theo listing hay checkout state machine phức tạp, cần cân nhắc thuật toán matching phù hợp thay vì tái dùng hàm này không kiểm tra.

### Ô 7 — Tính funnel strict và đối soát 12→10→8→5

~~~python
matched_24h = ordered_funnel(
    canonical,
    anchors,
    window_minutes=1440,
    require_same_journey=True,
)

counts = pd.Series({
    step: int(matched_24h[step].sum())
    for step in STEPS
})

assert counts.tolist() == [12, 10, 8, 5]
assert counts.is_monotonic_decreasing
assert len(matched_24h) == 12
assert matched_24h["user_id"].is_unique

finished_users = sorted(
    matched_24h.loc[
        matched_24h[STEPS[-1]], "user_id"
    ].tolist()
)

assert finished_users == [
    "u01", "u02", "u06", "u09", "u10"
]

print("Stage counts:")
print(counts.to_string())
print("Completed users:", finished_users)
~~~

Một **user-level ordered funnel** bảo đảm số user ở các bước **không tăng**. Nếu N3>N2, có thể code đang dùng event count ở bước 3, bỏ điều kiện thứ tự hoặc lấy mẫu số khác nhau.

### Ô 8 — Step, cumulative, drop-off: đúng mẫu số

~~~python
stage_counts = counts.to_numpy(dtype=int)

step_conversion = np.r_[
    np.nan,
    stage_counts[1:] / stage_counts[:-1],
]
cumulative_conversion = (
    stage_counts / stage_counts[0]
)
dropoff_count = np.r_[
    stage_counts[:-1] - stage_counts[1:],
    np.nan,
]

funnel_report = pd.DataFrame({
    "step": STEPS,
    "n_users": stage_counts,
    "step_conversion": step_conversion,
    "cumulative_conversion": cumulative_conversion,
    "dropoff_before_next": dropoff_count,
})

assert np.isclose(funnel_report.loc[1, "step_conversion"], 10 / 12)
assert np.isclose(funnel_report.loc[2, "step_conversion"], 8 / 10)
assert np.isclose(funnel_report.loc[3, "step_conversion"], 5 / 8)
assert np.isclose(funnel_report.loc[3, "cumulative_conversion"], 5 / 12)
assert funnel_report["n_users"].tolist() == [12, 10, 8, 5]

product_of_step_rates = np.prod(
    funnel_report["step_conversion"].dropna()
)
assert np.isclose(product_of_step_rates, 5 / 12)

print(funnel_report.round(4).to_string(index=False))
~~~

Dòng đầu `step_conversion` là **NA** vì chưa có bước trước, không nên điền 0% (sẽ bị hiểu là thất bại hoàn toàn) hoặc 100% mà không chú thích.

### Ô 9 — Bẫy unordered: 9 người có đủ event nhưng chỉ 5 hoàn tất

~~~python
coverage = (
    canonical.loc[
        canonical["event_name"].isin(STEPS)
    ]
    .groupby(["user_id", "event_name"])
    .size()
    .unstack(fill_value=0)
    .reindex(columns=STEPS, fill_value=0)
    .gt(0)
)

coverage["has_all_4_any_order"] = (
    coverage[STEPS].all(axis=1)
)

n_ever_all_four = int(
    coverage["has_all_4_any_order"].sum()
)
n_strict_complete = int(counts.iloc[-1])

assert n_ever_all_four == 9
assert n_strict_complete == 5
assert n_ever_all_four > n_strict_complete

false_completion_users = sorted(
    set(
        coverage.index[
            coverage["has_all_4_any_order"]
        ]
    ) - set(finished_users)
)
assert false_completion_users == [
    "u03", "u04", "u05", "u12"
]

print("Has all event names, any order:", n_ever_all_four)
print("Correct 24h ordered + same journey:", n_strict_complete)
print("Extra users wrongly included:", false_completion_users)
~~~

Dữ liệu minh họa cho thấy cách “has ever seen all steps” cho tỷ lệ **75%** trong khi funnel đúng chỉ **41,67%**. Không phải bốn khách trên thật sự không bao giờ booking; họ chỉ **không hoàn tất funnel đã định nghĩa** trong cửa sổ và hành trình đang xét.

### Ô 10 — User vs raw event vs booking logic: ba phép đếm

~~~python
n_raw_rows = len(raw)
n_canonical_events = len(canonical)
n_booking_events = int(
    canonical["event_name"]
    .eq("booking_confirmed").sum()
)
n_unique_booking_ids = int(
    bookings["booking_id"].nunique()
)
n_completed_users = len(finished_users)

bookings_among_finished_users = (
    bookings.loc[
        bookings["user_id"].isin(finished_users)
    ]
)

assert n_raw_rows == 46
assert n_canonical_events == 45
assert n_booking_events == 10
assert n_unique_booking_ids == 10
assert len(bookings_among_finished_users) == 6
assert n_completed_users == 5

print({
    "raw_log_rows": n_raw_rows,
    "canonical_events": n_canonical_events,
    "booking_events": n_booking_events,
    "distinct_booking_ids": n_unique_booking_ids,
    "bookings_of_completed_users": len(
        bookings_among_finished_users
    ),
    "completed_funnel_users": n_completed_users,
})
~~~

Ngay cả **6 booking events của 5 user đã hoàn tất** cũng không nên được thay vào tử số user-level funnel. u06 có hai booking khác nhau nhưng **chỉ một user**.

### Ô 11 — Phân tích nhạy cảm theo cửa sổ 60/90/1440/2880 phút

~~~python
windows = [
    (60, "60 minutes"),
    (90, "90 minutes"),
    (1440, "24 hours"),
    (2880, "48 hours"),
]

window_results = []
for window_min, label in windows:
    result = ordered_funnel(
        canonical, anchors,
        window_minutes=window_min,
    )
    n_complete = int(result[STEPS[-1]].sum())
    window_results.append({
        "window": label,
        "window_minutes": window_min,
        "n_entrants": len(result),
        "n_completed": n_complete,
        "end_to_end_rate": n_complete / len(result),
    })

window_sensitivity = pd.DataFrame(window_results)

assert window_sensitivity["n_completed"].tolist() == [
    4, 5, 5, 6
]
np.testing.assert_allclose(
    window_sensitivity["end_to_end_rate"].to_numpy(),
    np.array([4, 5, 5, 6]) / 12,
)

print(window_sensitivity.round(4).to_string(index=False))
~~~

**Đổi cửa sổ là đổi metric**, không chỉ “nới bộ lọc” vô hại. Nếu dashboard so tuần trước 24h với tuần sau 48h mà không version, tỷ lệ có thể tăng dù không có cải tiến UX nào.

### Ô 12 — Late booking: snapshot sớm và snapshot đủ dữ liệu

~~~python
# Snapshot sớm: mọi user đã có >=24h để chuyển đổi,
# nhưng booking của u10 còn chưa tới kho dữ liệu.
snapshot_early = canonical.loc[
    canonical["received_at_utc"].le(EARLY_SNAPSHOT_UTC)
].copy()

snapshot_final = canonical.loc[
    canonical["received_at_utc"].le(FINAL_SNAPSHOT_UTC)
].copy()

assert len(snapshot_early) == 44
assert len(snapshot_final) == 45
assert anchors["event_at_utc"].add(WINDOW_24H).le(
    EARLY_SNAPSHOT_UTC
).all()

early_funnel = ordered_funnel(
    snapshot_early, anchors, window_minutes=1440
)
final_funnel = ordered_funnel(
    snapshot_final, anchors, window_minutes=1440
)

assert int(early_funnel[STEPS[-1]].sum()) == 4
assert int(final_funnel[STEPS[-1]].sum()) == 5

missing_early_ids = set(snapshot_final["event_id"]) - set(
    snapshot_early["event_id"]
)
assert len(missing_early_ids) == 1

print("Early snapshot complete:", int(
    early_funnel[STEPS[-1]].sum()
), "/12")
print("Final snapshot complete:", int(
    final_funnel[STEPS[-1]].sum()
), "/12")
~~~

Tại snapshot sớm, **cửa sổ 24h đã mature** về event time, nhưng dữ liệu **chưa complete vì u10 booking đến warehouse sau ba ngày**. Hai điều kiện “đã đủ thời gian chuyển đổi” và “pipeline đã nhận đủ sự kiện” **khác nhau**; nên chốt watermark/allowed lateness theo nguồn event và theo dõi tỷ lệ correction.

### Ô 13 — Biên thời gian và strict ordering

~~~python
anchor_time = BASE_UTC
window_end = anchor_time + WINDOW_24H

# Bước sau phải nghiêm ngặt > bước trước.
assert not (anchor_time > anchor_time)
assert (
    anchor_time + pd.Timedelta(seconds=1)
    > anchor_time
)

# Step cuối đúng 24h được tính, vượt 1 giây không tính.
assert window_end <= anchor_time + WINDOW_24H
assert not (
    window_end + pd.Timedelta(seconds=1)
    <= anchor_time + WINDOW_24H
)

u05 = matched_24h.set_index("user_id").loc["u05"]
u04 = matched_24h.set_index("user_id").loc["u04"]

assert not bool(u05["listing_viewed"])
assert bool(u04["checkout_started"])
assert not bool(u04["booking_confirmed"])

print("Timestamp ordering and 24h window boundaries: PASS")
~~~

**Cẩn trọng:** Khi timestamp chỉ có độ phân giải một giây, hai event thật sự có thể xảy ra theo thứ tự trong cùng giây nhưng bị ghi trùng time. Lựa chọn strict \(\gt\) làm phép phân tích **bảo thủ với trường hợp tie**; nếu muốn chính xác hơn, cần instrument sequence/causal relation, không đoán thứ tự.

### Ô 14 — So điều kiện cùng journey và cùng device

~~~python
# Nếu bỏ kiểm tra journey, u12 bị gán nhầm booking vào S4.
loose_journey = ordered_funnel(
    canonical, anchors,
    window_minutes=1440,
    require_same_journey=False,
)

# Nếu ép tất cả step trên device chứa S1,
# u09 đổi từ Web sang App sẽ không đạt S2.
same_device = ordered_funnel(
    canonical, anchors,
    window_minutes=1440,
    require_same_journey=True,
    require_same_device=True,
)

assert int(loose_journey[STEPS[-1]].sum()) == 6
assert bool(
    loose_journey.set_index("user_id")
    .loc["u12", STEPS[-1]]
)
assert int(same_device[STEPS[-1]].sum()) == 4
assert not bool(
    same_device.set_index("user_id")
    .loc["u09", STEPS[1]]
)

u09_devices = canonical.loc[
    canonical["user_id"].eq("u09"),
    "device_id",
].nunique()
assert u09_devices == 2

print("Strict 24h + same journey:", int(counts.iloc[-1]))
print("Ignore journey:", int(
    loose_journey[STEPS[-1]].sum()
))
print("Require same anchor device:", int(
    same_device[STEPS[-1]].sum()
))
~~~

Bảng này dùng cùng 45 event logic, nhưng thay **một quy tắc** đã tạo số người hoàn tất **5, 6 hoặc 4**. Do vậy `same_journey` và `cross_device_account` phải là **metadata của metric**, không phải cài đặt khó nhìn trong code.

### Ô 15 — Biểu đồ funnel và kiểm tra tính lồng nhau

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4))
labels = [
    "S1 Search", "S2 Listing",
    "S3 Checkout", "S4 Confirmed",
]
bars = ax.barh(labels[::-1], stage_counts[::-1])

for bar, value in zip(bars, stage_counts[::-1]):
    ax.text(
        bar.get_width() + 0.1,
        bar.get_y() + bar.get_height()/2,
        f"{int(value)} users",
        va="center",
    )

ax.set(
    xlabel="Số verified users đạt bước",
    title="Strict ordered funnel: 24h, first journey, same journey",
)
ax.set_xlim(0, 13)
plt.tight_layout()
plt.show()

# QA độc lập với biểu đồ:
for earlier, later in zip(STEPS[:-1], STEPS[1:]):
    assert (
        matched_24h.loc[
            matched_24h[later], earlier
        ]
    ).all()

assert stage_counts.tolist() == [12, 10, 8, 5]
~~~

Tất cả thanh có cùng đơn vị **user**, không phải các thanh xen kẽ “number of events” và “number of users”. Funnel hình phễu không cần bị biến dạng diện tích để thuyết phục; biểu đồ thanh có nhãn count/rate thường dễ đối soát hơn.

### Ô 16 — Bảng bàn giao có thể audit

~~~python
handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "unit": "verified_user_id",
    "cohort_anchor": "first_search_results_viewed",
    "step1_users": int(counts.iloc[0]),
    "step2_users": int(counts.iloc[1]),
    "step3_users": int(counts.iloc[2]),
    "step4_users": int(counts.iloc[3]),
    "step1_to_step2": float(counts.iloc[1] / counts.iloc[0]),
    "step2_to_step3": float(counts.iloc[2] / counts.iloc[1]),
    "step3_to_step4": float(counts.iloc[3] / counts.iloc[2]),
    "overall_conversion": float(counts.iloc[3] / counts.iloc[0]),
    "window_hours": 24,
    "strict_event_order": True,
    "journey_matching_required": True,
    "cross_device_same_account": True,
    "raw_log_rows": len(raw),
    "canonical_event_rows": len(canonical),
    "late_booking_missing_early": int(
        len(snapshot_final) - len(snapshot_early)
    ),
}])

assert handoff.shape == (1, 18)
assert handoff.loc[0, "step1_users"] == 12
assert handoff.loc[0, "step4_users"] == 5
assert np.isclose(
    handoff.loc[0, "overall_conversion"], 5 / 12
)
assert handoff.loc[0, "raw_log_rows"] == 46
assert handoff.loc[0, "canonical_event_rows"] == 45

print(handoff.round(4).to_string(index=False))
~~~

**Báo cáo production phải thêm** ngày bắt đầu/kết thúc cohort, snapshot/event-time cutoff, ingestion watermark, schema version, owner, SQL/Python version, số identity/journey missing, tình trạng event logging, tỷ lệ booking unattributed và guardrails. Kết quả của dữ liệu dựng **không là kết quả kinh doanh thực**.

## 12. Đo conversion khi chưa đủ cửa sổ theo dõi

Một lỗi phổ biến: vào ngày thứ ba của chiến dịch, dashboard gom tất cả khách vừa bắt đầu tìm kiếm hai phút trước vào mẫu số “24h funnel conversion”, rồi gắn họ là **chưa confirmed**. Với cohort mới, phép đo đó sẽ thấp giả tạo.

### 12.1. Maturity rule cho complete-window rate

Với cửa sổ \(W=24\) giờ, một user đã **mature về thời gian** nếu:

\[
t_{\mathrm{anchor}}+W\le t_{\mathrm{analysis\ event\ cutoff}}.
\]

Sau đó còn cần **nguồn dữ liệu đã hoàn tất phần trễ ingestion được chấp nhận**. Khi dùng complete-window cohort, cần:

- lấy đúng user đủ W;
- giữ toàn bộ user đã đủ W trong mẫu số, kể cả không booking;
- đo booking trong **[anchor, anchor+W]** theo quy tắc đã chốt;
- lưu snapshot/version và xử lý correction khi event đến muộn.

### 12.2. Khi cần real-time monitoring

Nếu phải hiển thị cohort chưa đủ 24h:

- ghi nhãn **provisional/incomplete**;
- báo số **eligible, mature, not mature** riêng;
- không đem so thẳng 24h conversion đã mature của tuần trước với số provisional tuần này;
- có thể dùng time-to-event/survival analysis nếu muốn sử dụng quan sát chưa hoàn chỉnh, nhưng cần đúng định nghĩa event, censoring, risk set và giả định độc lập.

**Kaplan–Meier không tự sửa missing backend events.** Nếu booking đã xảy ra nhưng chưa đến kho, đó là lỗi completeness, khác với right-censoring đúng nghĩa.

### 12.3. Two clocks

Có hai đồng hồ cần theo dõi:

1. **Business/event clock:** đã qua 24 giờ kể từ S1 chưa?
2. **Data/ingestion clock:** event trong 24 giờ ấy đã về kho đủ chưa?

Chỉ khi cả hai được kiểm soát mới nên gọi KPI “finalized 24-hour conversion”. Bài giả định snapshot cuối **05/11/2026 00:00 UTC** đã có mọi event logic trong ví dụ.

## 13. Những lựa chọn mở rộng nhưng phải định nghĩa riêng

### 13.1. Flexible/ordered-with-skips funnels

Một số công cụ cho phép bỏ qua bước trung gian hoặc chấp nhận event bất kỳ ở giữa:

- **Strict consecutive:** chỉ cho phép chuỗi bước liên tiếp hoặc theo rule giới hạn event xen kẽ.
- **Ordered subsequence:** cần S1→S2→S3→S4 theo thời gian, **cho phép các event khác xen giữa**.
- **Flexible/unordered:** không yêu cầu thứ tự hoặc một phần thứ tự.

**Bài dùng ordered subsequence nghiêm ngặt theo timestamp**, không yêu cầu bốn event là bốn hàng liền nhau. `payment_failed`, `listing_viewed` lặp hay nhiều click có thể xen giữa mà không làm mất progression đã hợp lệ.

Không gọi thuật toán của bài là “strict consecutive event funnel” khi nó vẫn cho phép event xen giữa.

### 13.2. Backtracking và nhiều đường đi

Nếu user có nhiều `listing_viewed` và `checkout_started`, thuật toán greedy chọn lần hợp lệ sớm nhất ở từng bước. Với deadline chung từ anchor và không có constraint khác, cách này tìm được một chuỗi theo thứ tự nếu có.

Nhưng nếu checkout phải thuộc **đúng listing ID đã xem**, hoặc booking phải thuộc đúng checkout attempt, **đường đi có tính ràng buộc**. Cần matching theo `listing_id/checkout_attempt_id`, có thể phải thử nhiều nhánh thay vì chọn listing đầu tiên.

**Một cặp event hợp lệ về thứ tự thời gian chưa chắc thuộc cùng business flow.**

### 13.3. Multi-entry funnel và re-entry

Nếu business muốn đếm **mọi lần tìm kiếm** thay vì chỉ lần đầu của user, cần:

- định nghĩa từng attempt/entry và cách đóng attempt;
- tránh một booking được dùng làm S4 cho nhiều attempt;
- đặt attribution ưu tiên **transaction linkage**, sau đó mới tới quy tắc time;
- tính funnel theo attempt grain, hoặc giữ user-level “any attempt completed” nhưng cần mô tả lựa chọn và window.

Không được tự chuyển giữa “first-entry”, “last-entry” và “best-entry” để tăng tỷ lệ hoàn tất.

### 13.4. Funnel có các event đảo ngược/tái thử

Một khách có thể checkout thất bại, quay lại listing rồi checkout lại. **Ordered subsequence** có thể chọn một chuỗi S2→S3→S4 hợp lệ dù có lặp; nếu muốn đánh giá số lần thất bại trước thành công, cần một **state machine/attempt-level analysis** khác.

Đừng gán mọi `payment_failed` là drop-off vĩnh viễn: người dùng có thể retry thành công sau đó trong cùng cửa sổ.

### 13.5. Funnel theo nhiều nhóm

Có thể phân theo market, thiết bị, nguồn traffic, cohort week hoặc biến thể A/B. Nhưng phải đảm bảo:

- phân khúc được xác định tại thời điểm phù hợp, tránh điều kiện hóa trên outcome;
- mỗi nhóm dùng cùng metric contract, maturity và instrumentation;
- số user/attempt đủ lớn và uncertainty phù hợp;
- kiểm định nhiều nhóm nhiều metric có kế hoạch multiplicity nếu muốn kết luận khẳng định;
- khi A/B randomize theo user, xử lý đúng user-level correlation/cluster.

## 14. Lập kế hoạch instrumentation và data QA

### 14.1. Event contract tối thiểu

| Event | Nguồn đáng tin | Khóa/field tối thiểu | Rủi ro điển hình |
| --- | --- | --- | --- |
| `search_results_viewed` | Client render + kiểm soát thực sự hiển thị | user_id, event_id, journey_id, event_at, device | Event phát khi request bắt đầu nhưng trang chưa hiện |
| `listing_viewed` | Client view hoặc backend page instrumentation có quy tắc | user_id, listing_id, journey_id, event_id, event_at | Lặp khi scroll, refetch hoặc resume |
| `checkout_started` | Backend/checkout service hoặc client event được đối soát | user_id, checkout_attempt_id, listing_id, journey_id, event_at | Nhiều attempts trên một journey |
| `booking_confirmed` | Booking system/source of truth | booking_id, user_id, checkout_attempt_id, confirmed_at, status | Status chưa confirmed, retry, event đến muộn |
| `payment_failed` | Payment provider/backend | checkout_attempt_id, failure code/time | Event lỗi không có nghĩa user rời funnel vĩnh viễn |

**Không chỉ dựa vào client event “booking_success_screen_viewed”** để xác nhận booking business nếu người dùng có thể thấy màn hình success khi backend chưa settled. Cần chọn nguồn chuẩn.

### 14.2. Những đối soát trước khi tính tỷ lệ

1. `event_id` duy nhất sau dedupe; cùng ID không có payload xung đột.
2. `user_id` đủ ổn định và được phép sử dụng theo chính sách privacy.
3. `journey_id`, `checkout_attempt_id` và `booking_id` có mapping đáng tin.
4. `event_at_utc` hợp lệ, đồng nhất timezone, xử lý client clock skew.
5. Event taxonomy/version khớp thời gian chạy thí nghiệm.
6. Booking status confirmed hợp lệ, không có count trùng retry.
7. Sample cohort có đúng **một anchor/user** trong version này.
8. Không dùng `INNER JOIN` booking rồi chỉ giữ người có booking.
9. N1≥N2≥N3≥N4, và tổng drop-offs kiểm tra được.
10. Mature 24h và allowed lateness/watermark được theo dõi tách biệt.
11. Có count `unattributed_booking` / sai journey và nguyên nhân.
12. Có guardrail về payment failures, crash, latency và cancelled bookings.

### 14.3. Khi nào cần dừng việc đọc funnel để sửa tracking?

Nếu booking count từ backend tăng 20% nhưng `booking_confirmed` trong event stream giảm, cần điều tra pipeline trước khi diễn giải funnel. Nếu tỷ lệ S2→S3 đột nhiên bằng 0 trên một app version, có thể SDK mất event checkout, không phải khách đồng loạt bỏ bước.

Giữ một **data-quality dashboard riêng** với event volume, lateness, null identity, duplicate rate, funnel violations và version deployment.

## 15. Sai lầm phổ biến

| Sai lầm | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| Đếm user từng có đủ bốn event rồi gọi là completed funnel | Không có thứ tự, cửa sổ và journey | Ordered matching theo contract |
| Đếm event thay cho user | Một user có thể gửi nhiều view/booking | Chốt grain và distinct entity |
| Dùng received time làm thứ tự | Log có thể đến muộn/đảo thứ tự | Event time + watermark |
| Lấy S2 cùng timestamp S1 là “sau” | Không có proof thứ tự trong strict rule | Chốt ties, dùng sequence đáng tin nếu có |
| Booking hơn 24h một phút vẫn tính | Vượt cửa sổ chính | Biên chính xác, test +24h/+24h1m |
| Cho mỗi bước 24h nhưng mô tả toàn funnel 24h | Tổng thời gian có thể tới 72h | Ghi rõ anchor-window vs step-window |
| Bỏ `journey_id` và gán mọi booking cùng user vào funnel | Trộn nhiều hành trình | Mapping checkout/booking đáng tin |
| Không nối cross-device dù có verified account | User-level flow bị tách | Chốt account identity policy |
| Tự nối anonymous ID bằng fingerprint/IP | Sai identity và rủi ro privacy | Mapping deterministic được phép |
| Chỉ lấy user đã S4 để dựng cohort | Loại bỏ drop-off, conversion 100% giả | Neo S1 trước, LEFT JOIN steps |
| Chọn last/best search vì dễ có booking | Selection theo outcome | Chốt first-entry/multi-entry trước |
| Gộp từ các lần thử khác nhau vào cùng một path | Hành trình ảo | Journey/attempt key và state machine |
| Gắn retry vào hành vi mới | Tăng event volume giả | Dedupe event ID và business booking ID |
| Một booking dùng cho hai attempts | Double attribution | Một booking logic có một attribution theo policy |
| Đưa cohort chưa mature vào denominator 24h | Conversion thấp giả | Mature 24h hoặc survival method |
| Snapshot chưa nhận late booking mà coi final | Dữ liệu thiếu | Watermark/version/recompute |
| So phiên của một tuần với user của tuần khác | Khác mẫu số | Metric name ghi rõ unit |
| So A/B bằng funnel conditional từ bước bị treatment ảnh hưởng | Post-randomization selection | ITT ở assigned users; funnel diagnostic |
| Tỷ lệ thấp nhất luôn là điểm sửa có ROI lớn nhất | Volume, cost, guardrail và sample nhỏ bị bỏ qua | Phân tích value/QA/uncertainty |
| Coi conversion quan sát là hiệu ứng nhân quả | Không có counterfactual | Thiết kế nhận diện/experiment phù hợp |
| Đổi window để tỷ lệ đẹp nhưng giữ tên KPI | Không còn cùng metric | Version + báo sensitivity |

## 16. Bài tập thực hành

**Bài 1 — Viết contract.** Từ câu hỏi “Khách xem kết quả tìm kiếm có booking confirmed trong 24h không?”, hãy nêu cohort entry, unit, bốn bước, event time, window, journey key và cách đếm.

**Bài 2 — Đếm đúng thứ tự.** Với u03: S0, C4, L6, B8. Vì sao unordered event coverage gọi là đủ bốn bước, còn ordered funnel chỉ tới S2?

**Bài 3 — Tie timestamp.** u05 có S0, L0, C2, B5. Theo strict event time, u05 tới bước nào? Muốn thay kết luận cần loại dữ liệu nào?

**Bài 4 — Biên thời gian.** S0, L2, C8, B1440 và một phiên bản khác B1441. Với quy tắc S4≤S1+24h và mọi bước phải sau bước trước, trường hợp nào được tính S4?

**Bài 5 — Funnel counts.** Dùng 12 khách trong bảng để tính N1, N2, N3, N4 và liệt kê năm user hoàn tất.

**Bài 6 — Các tỷ lệ.** Tính S1→S2, S2→S3, S3→S4, S1→S4. Tại sao không cộng ba tỷ lệ drop-off bước để suy end-to-end?

**Bài 7 — Đơn vị đếm.** Trong raw có 46 dòng, canonical có 45 event, có 10 booking confirmed events và 5 user hoàn tất. Giải thích mỗi con số trả lời câu hỏi nào.

**Bài 8 — Retry/booking.** u06 có hai booking khác ID và một retry event listing cùng event ID. Với user funnel, u06 được tính mấy lần ở S2, S4? Nếu KPI là số booking, cần làm gì?

**Bài 9 — Journey mismatch.** u12 có S/L/C trong journey A nhưng B ở journey B. Nếu bỏ điều kiện journey, end-to-end tăng từ 5/12 lên bao nhiêu? Vì sao đó không phải cải thiện sản phẩm?

**Bài 10 — Cross-device.** u09 bắt đầu trên Web rồi tiếp tục trên App cùng user ID. Kết quả khác thế nào theo user-level vs yêu cầu cùng anchor device?

**Bài 11 — Độ nhạy cửa sổ.** Tính số user hoàn tất với 60 phút, 90 phút, 24h và 48h. Vì sao u04 thay đổi khi dùng 48h?

**Bài 12 — Late event.** Booking u10 xảy ra phút 25 của 01/11 nhưng nhận vào 04/11. Snapshot 03/11 đã đủ 24h cho toàn cohort mà funnel vẫn chỉ có 4 người hoàn tất. Cần phân biệt hai loại “chưa đủ” nào?

**Bài 13 — Phân tích theo A/B.** A/B randomize theo user, treatment khiến nhiều user phát sinh `search_results_viewed` hơn. Vì sao tỷ lệ booking trong số user đã search chưa đủ để kết luận treatment tăng booking ITT?

**Bài 14 — Multiplicity và diễn giải.** Analyst so 6 funnel windows, 5 nền tảng, 10 thị trường rồi chọn nơi có tỷ lệ cao nhất. Rủi ro gì? Đề xuất kế hoạch phân tích hợp lý.

**Bài 15 — SQL/logic sai.** Một truy vấn dùng `INNER JOIN` từ cohort search đến booking confirmed rồi tính funnel. Điều gì xảy ra với user chưa booking? Nên sửa bằng grain và join nào?

**Bài 16 — Viết báo cáo.** Viết 5–7 câu gửi stakeholder: strict funnel 12→10→8→5, end-to-end 41,67%, unordered 75%, 24h anchored, một cross-device user, một late booking và rủi ro nhỏ mẫu/không nhân quả.

### Đáp án tự đối chiếu

1. **Bài 1:** Neo **S1 đầu tiên/verified user**, bốn bước S/L/C/B, strict `event_at_utc` tăng, trong **24h từ S1**, cùng `journey_id` đã xác minh, một user tối đa một lần mỗi bước; S4 là booking confirmed authoritative và mọi cohort cần mature.
2. **Bài 2:** C4 xảy ra **trước** L6, nên không có C hợp lệ sau L; ordered dừng tại S2. Unordered chỉ kiểm đủ tên event, bỏ thứ tự.
3. **Bài 3:** Chỉ **S1**. Nếu có event sequence/causal parent đáng tin hoặc độ phân giải timestamp tốt hơn chứng minh L sau S, có thể xây contract tie khác; không dùng row order làm bằng chứng.
4. **Bài 4:** B1440 **được tính** nếu toàn bộ steps strict và cùng journey; B1441 **không được tính**, vì vượt 24h một phút.
5. **Bài 5:** **12 → 10 → 8 → 5**. Hoàn tất: **u01, u02, u06, u09, u10**.
6. **Bài 6:** **83,33%; 80,00%; 62,50%; 41,67%**. Drop-off bước có denominator N1, N2, N3 khác nhau; overall bằng **tích** các step conversion nếu là funnel lồng nhau.
7. **Bài 7:** Raw 46 gồm 1 retry; canonical 45 logic events; 10 confirmed events; 5 **unique users** thỏa strict order, 24h và same journey. Không hoán đổi unit.
8. **Bài 8:** u06 đóng góp **1 user S2 và 1 user S4**. Nếu đếm booking, dùng `booking_id` và trạng thái confirmed hợp lệ, dedupe event retry/status, không đếm từ user funnel.
9. **Bài 9:** Bỏ journey làm u12 được gắn nhầm S4 → **6/12 = 50,00%**. Dữ liệu và hành vi không đổi; chỉ điều kiện attribution bị nới.
10. **Bài 10:** Theo user-level verified account, u09 hoàn tất; yêu cầu cùng device S1 sẽ làm u09 **không đạt S2**. Đó là hai định nghĩa khác nhau.
11. **Bài 11:** **60m: 4; 90m: 5; 24h: 5; 48h: 6**. u04 B1441 nằm ngoài 1440m nhưng trong 2880m.
12. **Bài 12:** (a) **Mature event-time window**: đủ 24h từ S1; (b) **data completeness/ingestion watermark**: backend event đã về kho chưa. u10 có event thật nhưng thiếu trong snapshot sớm.
13. **Bài 13:** S1 có thể là **hành vi sau randomization** do treatment ảnh hưởng; điều kiện hóa trên S1 làm thay đổi nhóm so sánh. Phân tích ITT giữ **toàn bộ eligible assigned users** và outcome window đã chốt; funnel search chỉ diagnostic.
14. **Bài 14:** Multiple testing, selection bias, winner's curse và metric/window shopping. Pre-specify primary window/segment, công bố toàn bộ phân tích, correction nếu là confirmatory, thử nghiệm xác nhận độc lập khi cần.
15. **Bài 15:** INNER JOIN loại bỏ người không booking, làm mẫu số giảm sai; có thể tạo “100% conversion” giả. Neo một hàng/user ở S1 rồi **LEFT JOIN** hoặc matching các step, giữ người chưa đạt S4.
16. **Bài 16:** Ví dụ: “Trong bộ dữ liệu giả định có 12 user vào funnel từ lần xem kết quả tìm kiếm đầu tiên, số user lần lượt đạt S1–S4 là **12, 10, 8 và 5**. Theo quy tắc event time tăng, một booking phải thuộc cùng hành trình và được confirmed trong 24h từ S1, end-to-end conversion là **5/12≈41,67%**. Nếu chỉ hỏi người từng có đủ bốn tên event, tỷ lệ thành 9/12=75%, nhưng có các trường hợp sai thứ tự, cùng timestamp, quá cửa sổ hoặc khác journey. Một user đi từ Web sang App vẫn được tính vì verified user ID cho phép nối trong cùng journey. Một booking đến pipeline muộn có thể làm snapshot sớm chỉ báo bốn người, nên cần quản lý data watermark. Với 12 khách dựng sẵn, chỉ số có độ bất định lớn và không chứng minh một thao tác UX sẽ gây cải thiện conversion.”

## 17. Checklist khi triển khai funnel production

### Trước khi viết truy vấn

- [ ] Chốt câu hỏi kinh doanh và **funnel entry event** phù hợp.
- [ ] Chốt cohort time range, **một entry/user** hay multi-entry/attempt.
- [ ] Chốt identity scope: user, session, attempt hay journey; không trộn denominator.
- [ ] Chốt thứ tự: ordered subsequence, strict consecutive hay unordered.
- [ ] Chốt việc có cho các event không thuộc funnel xuất hiện xen kẽ không.
- [ ] Chốt event time source và **tie rule** cho timestamp bằng nhau.
- [ ] Chốt window: từ S1 hay step-to-step; **bao gồm/exclude đúng biên**.
- [ ] Chốt business matching bằng journey/checkout/booking IDs, không nối theo thời gian tùy tiện.
- [ ] Chốt cross-device và anonymous→login identity policy theo quyền được phép.
- [ ] Chốt primary conversion metric, guardrails và nếu A/B thì randomization unit/ITT.

### Khi tạo bảng

- [ ] Dedupe retry theo event ID, booking logic theo booking ID/status.
- [ ] Audit payload xung đột, missing user/journey/checkout IDs.
- [ ] Sắp đúng event-time đã chuẩn hóa UTC, không dựa row order.
- [ ] Một hàng/user cho user-level cohort, first entry được version hóa.
- [ ] Giữ người không đạt S4; không dùng INNER JOIN lọc mất non-converters.
- [ ] Matching từng bước từ event trước, đúng timestamp và journey.
- [ ] N1≥N2≥N3≥N4; mỗi bước là **tập con** của bước trước.
- [ ] Step conversion và overall tính đúng denominator, đơn vị %/pp rõ.
- [ ] Có số drop-off/count và nguyên nhân instrumentation đáng nghi.
- [ ] Có kiểm tra bước lặp, booking đa lần và event đồng timestamp.

### Khi đóng snapshot

- [ ] Cửa sổ theo dõi đã mature cho cohort được gọi là finalized.
- [ ] Ingestion watermark xử lý được late confirmed events.
- [ ] Data correction/backfill có metric version và lịch sử thay đổi.
- [ ] Có báo missing/late/duplicated events, attribution coverage và trạng thái QA.
- [ ] Guardrail payment failures, crash, cancellations và UX latency được theo dõi.
- [ ] Có sensitivity 60m/90m/24h/48h nếu phù hợp câu hỏi, không window shopping.

### Khi diễn giải và bàn giao

- [ ] Báo rõ **user/attempt/session**, S1 cohort, thứ tự và window.
- [ ] Báo đầy đủ **counts, step conversion, overall conversion, drop-offs**.
- [ ] Nêu mức bất định, hạn chế mẫu nhỏ và tính đại diện của traffic.
- [ ] Tách funnel mô tả khỏi suy luận nhân quả/A/B ITT.
- [ ] Lưu event contract, SQL/Python phiên bản, thời điểm snapshot, owner và nguồn.
- [ ] Không đổi định nghĩa rồi so trước/sau như thể sản phẩm thay đổi hành vi thật.

## Ghi nhớ

- **Có đủ bốn event không đồng nghĩa đi đúng funnel.** Thứ tự, cửa sổ và matching business journey đều cần chốt.
- **Funnel chính của bài:** một verified user/entry S1 đầu tiên, bốn event theo thời gian tăng nghiêm ngặt, cùng journey, booking confirmed trong **≤24 giờ** từ S1.
- **45 event logic không phải 45 user**; retry, lặp listing và nhiều booking không làm mỗi user được tính quá một lần ở mỗi bước.
- **12 → 10 → 8 → 5** là funnel hợp lệ của ví dụ, end-to-end conversion **41,67%**; unordered coverage **9/12=75%** đánh đồng nhiều hành trình không hợp lệ.
- **Biên thời gian quan trọng:** timestamp S1=S2 không tự là thứ tự; booking ở phút 1440 hợp lệ còn phút 1441 không.
- **Cross-device** có thể nối khi cùng verified user/journey; booking **khác journey** không được gắn bừa.
- **Late event** có thể làm snapshot trước sai, dù 24h event window đã mature. Cần watermark và backfill.
- **User, session, journey/attempt, booking** là bốn đơn vị khác nhau; tên metric cần nêu mẫu số.
- **Funnel quan sát** không chứng minh cách sửa checkout sẽ tăng booking; cần dữ liệu, phân tích phân khúc và nghiên cứu nhân quả phù hợp.

Tư duy **“neo cohort đúng đơn vị → chốt thứ tự và ranh giới thời gian → nối đúng hành trình → chống trùng và kiểm tra độ chín dữ liệu → tính tỷ lệ theo mẫu số lồng nhau → so độ nhạy và guardrail → báo phát hiện với giới hạn”** giúp người làm DATA_ANALYTICS đo funnel và conversion nhất quán, thay vì biến các event rời rạc thành một hành trình chuyển đổi không có thật.
