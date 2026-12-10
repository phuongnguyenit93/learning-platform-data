# Xử lý múi giờ, lệch đồng hồ và dấu thời gian không đáng tin cậy

**Chương:** Tính kịp thời  
**Module:** `DATA_QUALITY`

Một thiết bị gửi sự kiện `event_at = 2026-11-01T09:15:00+07:00`, trong khi cổng tiếp nhận ghi `received_at = 2026-11-01T09:10:00+07:00`. Nếu lấy `received_at - event_at`, kết quả là **−5 phút**: dữ liệu dường như đã đến **trước khi xảy ra**. Không thể vội kết luận pipeline nhanh hơn thời gian thực hoặc tính độ trễ bằng 0. Có thể đồng hồ thiết bị chạy nhanh, thiết bị gán nhầm múi giờ, timestamp bị thay đổi hoặc hai trường đang mô tả **hai sự kiện khác nhau**.

Một ví dụ khác: chuỗi `2026-11-01 01:30:00` ở `America/New_York` có thể chỉ **hai thời điểm khác nhau** trong ngày đổi giờ mùa hè. Nếu thiếu thông tin offset, không thể xác định duy nhất thời điểm trên trục thời gian quốc tế. Trong khi đó, `Asia/Ho_Chi_Minh` có offset `+07:00` trong các ví dụ của bài và không có chuyển đổi giờ mùa hè, nhưng điều đó **không làm các timestamp từ nguồn khác tự động đáng tin**.

Đo **tính kịp thời (timeliness)** phải bắt đầu bằng việc xác định đồng hồ và mốc thời gian nào đang được đo. Một event timestamp có cú pháp hợp lệ không nhất thiết là thời gian phát sinh đúng. Trong module `DATA_QUALITY`, quy tắc SQL/Java cần phân biệt **độ trễ thực**, **độ mới của dữ liệu**, **khả năng hoàn tất đúng SLA** và **sự thiếu tin cậy của timestamp**, đồng thời vẫn kiểm soát các chiều **đầy đủ, hợp lệ, chính xác, nhất quán và duy nhất**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **event time, thời gian commit, tiếp nhận, xử lý, sẵn sàng sử dụng và thời điểm chốt đánh giá (as-of)**.
2. Chuyển đổi thời gian có offset/múi giờ sang cùng một **instant**, đồng thời nhận ra chuỗi local-time thiếu múi giờ, thời điểm DST **không tồn tại** và thời điểm DST **không duy nhất**.
3. Nhận diện **clock skew, clock drift, đồng hồ thiết bị bị chỉnh, sai độ phân giải, sai đơn vị epoch** và dấu thời gian do nguồn không đáng tin.
4. Thiết kế phép đo và mẫu số cho **ingestion/availability latency, freshness, event-to-ready latency, SLA breach và timestamp trust coverage**.
5. Viết SQL PostgreSQL và Java 17+ để phân loại dữ liệu thiếu thời gian, giờ ở tương lai, thứ tự thời gian bất hợp lý, dữ liệu trễ và sự kiện chưa đủ căn cứ đo.
6. Đề xuất cơ chế **watermark, grace period, backfill, xử lý late/out-of-order events và giám sát** mà không tự sửa timestamp làm đẹp chỉ số.

## 1. Trước khi trừ hai mốc thời gian, phải biết chúng đo gì

Một sự kiện có thể đi qua nhiều hệ thống và có nhiều timestamp:

| Mốc | Ai thường tạo? | Phản ánh điều gì? | Độ tin cậy phụ thuộc |
| --- | --- | --- | --- |
| `event_at` | Thiết bị, ứng dụng hoặc nghiệp vụ nguồn. | Thời điểm được **khai báo** là sự kiện xảy ra. | Đồng hồ nguồn, vùng giờ, ý nghĩa trường, định dạng, khả năng chỉnh sửa. |
| `source_committed_at` | Cơ sở dữ liệu/hệ thống nguồn. | Lúc thay đổi được commit theo cơ chế nguồn. | Đồng hồ DB, commit log, cách gắn timestamp. |
| `published_at` | Producer/broker hoặc middleware. | Thời điểm phát/publish message. | Đồng hồ và semantics của từng thành phần. |
| `gateway_received_at` | Cổng tiếp nhận do nền tảng kiểm soát. | Khi hệ thống **nhận** lần tiếp nhận vật lý. | Đồng hồ gateway, điểm ghi, việc có thay đổi sau đó không. |
| `persisted_at` | Lớp ingest/storage. | Khi dữ liệu được ghi bền vững. | DB clock, transaction và commit semantics. |
| `ready_at` | Pipeline/đầu ra dữ liệu. | Khi bản ghi **đã sẵn sàng** tại điểm dùng. | Định nghĩa readiness, refresh view, index/serving layer. |
| `as_of` | Bộ máy đo chất lượng. | Mốc mà trạng thái được đánh giá. | Snapshot nhất quán, clock tin cậy, định nghĩa cutoff. |
| `decision_deadline` | Nghiệp vụ hoặc SLA. | Hạn dữ liệu phải sẵn sàng để có ích. | Hợp đồng mục đích sử dụng; có thể thay theo loại dữ liệu. |

**Không thể thay thế tùy tiện giữa các mốc.** Ví dụ `event_at → gateway_received_at` đo thời gian từ **sự kiện được khai báo** đến lúc đến cổng; `gateway_received_at → ready_at` đo thời gian **xử lý sau tiếp nhận**; còn `event_at → ready_at` đo thời gian đầu cuối **chỉ khi event_at đủ tin cậy**.

### 1.1. Cùng một bản ghi có thể đạt chỉ số này nhưng trượt chỉ số khác

Ví dụ đã chuẩn hóa về cùng trục thời gian:

~~~text
event_at            09:00:00+07
gateway_received_at 09:14:00+07
ready_at            09:16:00+07
~~~

- **Event-to-gateway lag:** 14 phút.
- **Gateway-to-ready lag:** 2 phút.
- **Event-to-ready lag:** 16 phút.

Nếu SLA xử lý sau tiếp nhận là **5 phút**, pipeline xử lý **đạt**; nếu SLA dữ liệu sẵn sàng kể từ **sự kiện** là **15 phút**, dữ liệu **trễ đầu cuối**. Không ghi “timeliness PASS” không kèm tên SLA, mốc bắt đầu và điểm kết thúc.

### 1.2. Công thức đo cơ bản

Khi hai dấu thời gian là những **instant hợp lệ và có thể so**, ký hiệu:

\[
\begin{aligned}
L_{\mathrm{source\to gateway}} &= t_{\mathrm{gateway}}-t_{\mathrm{event}},\\
L_{\mathrm{gateway\to ready}} &= t_{\mathrm{ready}}-t_{\mathrm{gateway}},\\
L_{\mathrm{event\to ready}} &= t_{\mathrm{ready}}-t_{\mathrm{event}},\\
\operatorname{Age}(x,\mathrm{asOf})&=\mathrm{asOf}-t_{\mathrm{latest\ relevant\ event}}.
\end{aligned}
\]

Đơn vị cần được **công bố rõ**: giây, phút, giờ hoặc millisecond. Giá trị âm ở những phép đo đáng lẽ không âm là **tín hiệu cần điều tra**, không nên tự `GREATEST(0, lag)` rồi gọi đó là độ trễ thật. Dữ liệu **chưa sẵn sàng** cũng không có `ready_at`; phải phân loại riêng **PENDING** hoặc **SLA_BREACH**, không `COALESCE(ready_at, gateway_received_at)` để tạo một PASS giả.

## 2. Phân biệt múi giờ, offset, local time và instant

### 2.1. Bốn khái niệm khác nhau

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Instant** | `2026-11-01T02:00:00Z` | Một thời điểm trên trục UTC. |
| **Offset** | `+07:00` hoặc `-04:00` | Độ lệch của đồng hồ địa phương so với UTC ở **thời điểm cụ thể**. |
| **Time zone ID** | `Asia/Ho_Chi_Minh`, `America/New_York` | Vùng có **quy tắc offset theo lịch sử và thời gian** (tzdb). |
| **Local date-time** | `2026-11-01 09:00:00` | Giá trị năm-tháng-ngày-giờ **không nói đang ở đâu**; chưa xác định duy nhất instant. |

Ví dụ hai chuỗi:

~~~text
2026-11-01T09:00:00+07:00
2026-11-01T02:00:00Z
~~~

chỉ **cùng một instant**. Nhưng chuỗi `2026-11-01 09:00:00` thiếu thông tin vùng giờ **không thể mặc định là giờ Việt Nam** chỉ vì máy chủ đang đặt timezone `Asia/Ho_Chi_Minh`.

### 2.2. Offset không thay thế zone ID

Offset `-04:00` nói rõ độ lệch cho **một thời điểm**, nhưng không tự mô tả liệu nơi đó sẽ chuyển sang `-05:00` vào tháng sau. Khi dữ liệu nguồn phát **giờ địa phương** theo lịch vận hành, nên lưu cả:

- Chuỗi gốc `event_at_raw`.
- `source_zone_id`, ví dụ `America/New_York` nếu thực sự được nguồn cung cấp và có căn cứ.
- Offset nếu nguồn nêu, ví dụ `-04:00`.
- Instant UTC đã parse `event_at_utc`.
- Phiên bản/cách parse, `timestamp_parse_state` và metadata chất lượng đồng hồ nguồn.

Lưu **chỉ offset** có thể đủ để xác định instant cho một bản ghi, nhưng không đủ để giải thích lịch local-time dài hạn và chính sách DST của vùng.

### 2.3. DST: thời điểm trùng và thời điểm không tồn tại

Ở `America/New_York` trong năm **2026**:

| Local time tại New York | Diễn giải |
| --- | --- |
| `2026-11-01 01:30:00` không có offset | **Mơ hồ**: giờ 01:30 xảy ra hai lần khi kết thúc DST. |
| `2026-11-01T01:30:00-04:00` | Xác định instant `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00` | Xác định instant `2026-11-01T06:30:00Z` — sau trường hợp trước 1 giờ. |
| `2026-03-08 02:30:00` không có offset | **Không tồn tại** trong giờ địa phương tại vùng này khi chuyển sang DST. |

Nếu chỉ có `2026-11-01 01:30:00`, không nên tự chọn offset đầu tiên để “cho qua”. Phải yêu cầu nguồn cung cấp offset/instant, hoặc có một **chính sách giải mơ hồ được phê duyệt** và lưu cờ/phiên bản quyết định. Với khoảng giờ **không tồn tại**, không tự đẩy giờ lên 03:30 trừ khi hợp đồng nguồn cho phép.

Các quy tắc DST dựa trên **cơ sở dữ liệu múi giờ (tzdb)** có thể thay đổi theo quyết định chính quyền. Với dữ liệu lịch sử hoặc lịch tương lai, lưu phiên bản runtime/tzdb khi cần tái lập chính xác cách diễn giải. **Không dùng offset hiện tại** của một zone để suy offset cho mọi ngày quá khứ.

### 2.4. Giờ Việt Nam không có DST không giải quyết mọi nguồn

Giờ địa phương `Asia/Ho_Chi_Minh` trong ví dụ năm 2026 là UTC+07:00, không có chuyển DST. Tuy nhiên nguồn có thể gửi log theo UTC, thiết bị được cấu hình sai vùng, doanh nghiệp vận hành ở nhiều quốc gia hoặc một timestamp thiếu offset đã bị ETL suy theo múi giờ **máy chủ**.

Nên chuẩn hóa **instant** về UTC để tính toán, đồng thời giữ **zone ID** nếu báo cáo nghiệp vụ cần hiển thị giờ địa phương và biên ngày theo vùng.

## 3. Các lỗi timestamp thường gặp trong pipeline

| Lỗi | Ví dụ | Nguy cơ | Kiểm soát |
| --- | --- | --- | --- |
| **Thiếu offset/zone** | `2026-11-01 09:00:00` | Không xác định được instant. | Yêu cầu hợp đồng zone hoặc cờ `UNKNOWN_ZONE`; không tự đo E2E. |
| **Nhầm UTC với giờ địa phương** | Gán `Z` cho chuỗi thực là giờ Việt Nam. | Lệch hệ thống **7 giờ**. | So metadata nguồn, gửi mẫu kiểm thử xuyên zone. |
| **Đổi offset sai thời điểm DST** | Lấy `-04:00` quanh lúc zone đã sang `-05:00`. | Sai instant 1 giờ. | Dùng zone rules theo ngày; xác thực offset với zone. |
| **Local time DST mơ hồ/không tồn tại** | New York `01:30` mùa thu hoặc `02:30` mùa xuân. | Có hai hoặc không có instant phù hợp. | Parser/zone rules trả trạng thái riêng; không âm thầm chọn. |
| **Epoch giây bị hiểu là millisecond** | `1760000000` gắn vào API đòi epoch ms. | Ngày rơi về năm không hợp lý. | Khai báo đơn vị `seconds/millis/micros` trong schema; test. |
| **Độ chính xác thấp** | Timestamp chỉ đến giây, bỏ millisecond. | Không đo được độ trễ dưới một giây đáng tin. | Lưu resolution và precision; chọn SLA phù hợp. |
| **Đồng hồ chạy nhanh/chậm** | Sensor nhanh hơn gateway 4 phút. | Sinh lag âm hoặc dương giả. | Theo dõi offset/clock sync, cờ `CLOCK_SKEW_SUSPECT`. |
| **Đồng hồ bị chỉnh thủ công** | Thiết bị chuyển về ngày hôm trước. | Dữ liệu trông rất cũ dù mới xảy ra. | Mốc nhận do gateway xác nhận, clock-health telemetry. |
| **Clock drift theo thời gian** | Sau nhiều ngày không đồng bộ, offset tăng dần. | Lag bị lệch ngày càng lớn. | Quan sát offset theo thiết bị và cảnh báo xu hướng. |
| **Timestamp bị chỉnh sau ingest** | ETL ghi đè `event_at` thành thời điểm xử lý. | Mất dấu thời gian nguồn, che độ trễ thật. | Giữ raw, lưu field parse/canonical riêng, audit biến đổi. |
| **Khác định nghĩa mốc** | `completed_at` là kết thúc tác vụ, không phải thời gian xảy ra nghiệp vụ. | Trừ hai mốc không tương ứng. | Data contract cho ý nghĩa mỗi cột. |
| **Giờ ở tương lai là hợp lệ nghiệp vụ** | `scheduled_for` là thời gian giao hàng dự kiến. | Rule “event time > now” báo lỗi giả. | Phân biệt `scheduled_at` với `occurred_at` trước khi kiểm. |

Không nên chặn toàn bộ dữ liệu vì một timestamp bị nghi lệch. Hành động phải dựa trên **mức rủi ro điểm dùng**: giao dịch tiền, báo cáo vận hành, cảm biến cảnh báo an toàn hoặc báo cáo tổng hợp có thể cần chính sách khác nhau.

## 4. Lệch đồng hồ và độ đáng tin của mốc nguồn

### 4.1. Clock skew khác network latency

Giả sử sự kiện xảy ra tại thời điểm thực \(t\), đồng hồ nguồn lệch \(\delta_s\) và đồng hồ gateway lệch \(\delta_g\). Nếu mất \(d\ge0\) để sự kiện đến gateway, hai timestamp ghi nhận có thể là:

\[
t_{\mathrm{source\ stamp}}=t+\delta_s,
\qquad
t_{\mathrm{gateway\ stamp}}=t+d+\delta_g.
\]

Chênh lệch quan sát được:

\[
t_{\mathrm{gateway\ stamp}}-t_{\mathrm{source\ stamp}}
=d+\delta_g-\delta_s.
\]

Vì vậy **lag đo được không chỉ bằng network/processing delay**; nó còn có sai lệch đồng hồ. Nếu nguồn chạy **nhanh hơn gateway** quá mức độ trễ truyền, lag có thể **âm**. Nếu nguồn chạy **chậm**, lag trông lớn hơn thực tế.

NTP/PTP, đồng hồ máy chủ được quản trị và thông tin offset giúp cải thiện độ tin cậy, nhưng **không bảo đảm timestamp nghiệp vụ đúng** nếu ứng dụng gắn nhầm thời điểm, thiết bị bị chỉnh hoặc dữ liệu được phát lại từ cache.

### 4.2. Clock offset, clock drift và thứ tự sự kiện

- **Clock offset:** chênh lệch giữa đồng hồ nguồn và thời gian tham chiếu tại một lúc.
- **Clock drift:** tốc độ/chênh lệch thay đổi theo thời gian; một lần hiệu chỉnh không chứng minh đồng hồ sẽ luôn chính xác.
- **Clock step:** đồng hồ đột ngột nhảy lên/xuống sau chỉnh tay hoặc đồng bộ.
- **Clock monotonic:** loại đồng hồ dùng để đo khoảng thời gian đã trôi qua trong **một tiến trình/miền phù hợp**, không phải timestamp lịch.

Để đo thời gian xử lý **trong một tiến trình Java**, `System.nanoTime()` (hoặc đồng hồ monotonic tương ứng) phù hợp hơn `LocalDateTime.now()`, vì thời gian lịch có thể bị điều chỉnh. **Không** trừ hai giá trị `nanoTime()` từ hai máy hoặc hai quá trình độc lập để xác định network lag; chúng không có chung gốc đo được bảo đảm.

### 4.3. Phân cấp độ tin cậy của timestamp

Một mô hình kiểm soát có thể dùng:

| `event_time_trust` | Điều kiện minh họa | Có đo SLA từ event time không? |
| --- | --- | --- |
| `VERIFIED` | Cú pháp/zone xác định instant, nguồn và mốc gắn thời gian được xác thực, đồng hồ thuộc ngưỡng sai lệch cho phép, ý nghĩa field đúng hợp đồng. | **Có**, với sai số/độ phân giải đã công bố. |
| `PARSED_UNVERIFIED` | Parse ra instant nhưng không có bằng chứng đồng hồ thiết bị đúng. | **Không kết luận chắc chắn** event-to-ready SLA; vẫn đo gateway-to-ready. |
| `AMBIGUOUS_LOCAL_TIME` | Giờ địa phương thuộc DST overlap, thiếu offset. | Không; yêu cầu bổ sung thông tin hoặc quy tắc giải mơ hồ có phê duyệt. |
| `NONEXISTENT_LOCAL_TIME` | Giờ địa phương nằm trong DST gap. | Không; điều tra nguồn. |
| `UNKNOWN_ZONE` | Chuỗi local time nhưng không biết zone. | Không; không tự giả sử zone máy chủ. |
| `INVALID_FORMAT` | Chuỗi timestamp sai cú pháp hoặc sai đơn vị. | Không; chuyển rule validity/parse. |
| `CLOCK_SKEW_SUSPECT` | Instant nguồn tương lai bất hợp lý hoặc mâu thuẫn telemetry đồng hồ. | Tạm **không tin** lag E2E; kiểm tra nguồn và điều kiện áp dụng. |

**Parse thành công không đồng nghĩa VERIFIED.** Dữ liệu người dùng có thể tự điền `2026-11-01T09:00:00+07:00` đúng cú pháp nhưng sai sự thật. Nên lưu riêng `parse_state`, `clock_trust_state` và `rule_version`, thay vì một Boolean `timestamp_valid`.

### 4.4. Đánh dấu lag âm và ngưỡng skew

Ví dụ chính sách **minh họa** cho sự kiện đã xảy ra:

- Nguồn khai báo `event_at` ở tương lai **không quá 2 phút** so với gateway: `NEAR_FUTURE_SKEW`, **chưa đủ tin** để xác nhận event-to-ready lag chuẩn.
- `event_at > gateway_received_at + 2 phút`: `FUTURE_CLOCK_SUSPECT`, cần điều tra clock hoặc semantics.
- `event_at ≤ gateway_received_at` và `event_time_trust=VERIFIED`: có thể đánh giá thời gian event-to-ready.

**2 phút là ngưỡng đào tạo**, không phải một chuẩn chung. Với dữ liệu cảm biến cần phát hiện sự kiện dưới giây, dung sai này có thể quá rộng; với thiết bị IoT ngoại tuyến, dữ liệu có thể đến sau nhiều giờ mà timestamp nguồn vẫn đúng. Không tự sửa `event_at = gateway_received_at` để làm lag bằng 0.

### 4.5. Hiệu chỉnh timestamp phải có bằng chứng

Nếu đo được offset đồng hồ từ một nguồn đồng bộ đáng tin cậy, hệ thống có thể tạo một giá trị `event_at_corrected` theo **quy tắc có version**, nhưng phải giữ:

- `event_at_raw` và instant gốc sau parse.
- Ước lượng offset, mức bất định, nguồn đo offset và thời điểm đo.
- Thuật toán correction, phiên bản, phạm vi thiết bị, cửa sổ hiệu lực.
- Kết quả **trước** và **sau** correction; tỷ lệ cần hiệu chỉnh.

Không sử dụng một phép trừ offset cố định cho **mọi** dữ liệu thiết bị nếu có clock drift. Nếu độ bất định của correction lớn hơn SLA nghiệp vụ, không thể tuyên bố timestamp đã đáng tin chỉ vì có một giá trị “đã sửa”.

## 5. Thiết kế quy tắc timeliness bằng nhiều trạng thái

Giả sử nhóm dữ liệu đơn hàng có các SLA **minh họa**:

- **Gateway-to-ready SLA:** dữ liệu phải sẵn sàng trong **5 phút** từ `gateway_received_at`.
- **Event-to-ready SLA:** dữ liệu phải sẵn sàng trong **15 phút** từ `event_at`, **chỉ đo khi event time VERIFIED và không mâu thuẫn thứ tự thời gian**.
- **Skew review threshold:** event time ở tương lai so với gateway trong **(0,2 phút]** được ghi `NEAR_FUTURE_SKEW`; trên 2 phút ghi `FUTURE_CLOCK_SUSPECT`.
- **Đánh giá tại một `as_of` cố định:** chưa biết giá trị `ready_at` tại `as_of` thì không mượn thông tin ở tương lai của snapshot.

### 5.1. Trạng thái cho pipeline sau tiếp nhận

| Kết quả `availability_state` | Ý nghĩa |
| --- | --- |
| `READY_ON_TIME` | Đã sẵn sàng tại `as_of`, `0 ≤ ready_at − gateway_received_at ≤ 5 phút`. |
| `READY_LATE` | Đã sẵn sàng nhưng vượt 5 phút. |
| `PENDING_READY` | Chưa sẵn sàng tại `as_of`, **chưa** hết hạn 5 phút. |
| `READY_SLA_BREACH` | Chưa sẵn sàng tại `as_of` và **đã** hết hạn. |
| `CLOCK_ORDER_SUSPECT` | `ready_at < gateway_received_at` dù hai mốc được định nghĩa cùng quy trình; cần xác minh clock/semantics. |
| `CHECK_ERROR` | Không lấy được trạng thái/snapshot; chưa thể chứng minh có sẵn hay trễ. |

### 5.2. Trạng thái riêng cho thời gian sự kiện

| Kết quả `event_state` | Ý nghĩa |
| --- | --- |
| `EVENT_TO_READY_ON_TIME` | Event timestamp đã VERIFIED, không lệch tương lai, ready có mặt và E2E lag không quá 15 phút. |
| `EVENT_TO_READY_LATE` | Đủ điều kiện so, nhưng E2E lag lớn hơn 15 phút. |
| `EVENT_TIME_UNTRUSTED` | Thiếu/không xác minh được instant, vùng giờ hoặc đồng hồ nguồn. |
| `NEAR_FUTURE_SKEW` | Event time mới chỉ **hơi ở tương lai** so với gateway; cần xét skew, chưa tính vào E2E PASS. |
| `FUTURE_CLOCK_SUSPECT` | Event time vượt ngưỡng tương lai đã công bố. |
| `NOT_READY_FOR_E2E` | Chưa có dữ liệu ready tại `as_of`; không tự gán E2E lag bằng 0. |
| `INVALID_READY_ORDER` | Ready time có thứ tự bất hợp lý so với gateway, cần xác minh. |

Một sự kiện có thể **READY_ON_TIME** ở chiều pipeline sau tiếp nhận nhưng **EVENT_TIME_UNTRUSTED** về mốc nguồn. Đó không phải mâu thuẫn: chúng là **hai phép đo khác nhau**.

### 5.3. Ngưỡng so sánh ở ranh giới

Nếu hợp đồng dùng dấu `≤`:

- Sẵn sàng đúng **5 phút** sau gateway → `READY_ON_TIME`.
- Chưa sẵn sàng và `as_of = gateway_received_at + 5 phút` → `READY_SLA_BREACH`.
- E2E lag đúng **15 phút** → `EVENT_TO_READY_ON_TIME`.
- Event time đúng **gateway + 2 phút** → `NEAR_FUTURE_SKEW`; lớn hơn 2 phút mới `FUTURE_CLOCK_SUSPECT`.

Không đổi dấu `≤` thành `<` hoặc ngược lại vì thói quen SQL; đó là **thay đổi chính sách ở ranh giới** và cần được kiểm thử.

## 6. Bảng ví dụ: khác nguyên nhân, khác hành động

Giả sử cùng ngày 01/11/2026, mọi giờ bên dưới đều theo `+07:00`, event time ở E1–E5 đã parse; chỉ E1–E3 có đồng hồ nguồn và semantics được xác minh. Hợp đồng dùng 5 phút sau gateway, 15 phút đầu cuối, ngưỡng xem xét skew 2 phút.

| ID | `event_at` | Gateway | Ready | Pipeline sau gateway | Kết luận event-to-ready |
| --- | --- | --- | --- | --- | --- |
| E1 | 09:00 | 09:03 | 09:04 | **READY_ON_TIME**, 1 phút | **ON_TIME**, 4 phút. |
| E2 | 09:00 | 09:14 | 09:16 | **READY_ON_TIME**, 2 phút | **LATE**, 16 phút. |
| E3 | 09:00 | 09:01 | 09:08 | **READY_LATE**, 7 phút | **ON_TIME**, 8 phút. |
| E4 | 09:11 | 09:10 | 09:12 | **READY_ON_TIME**, 2 phút | **NEAR_FUTURE_SKEW**; không khẳng định E2E. |
| E5 | 09:20 | 09:10 | 09:12 | **READY_ON_TIME**, 2 phút | **FUTURE_CLOCK_SUSPECT**; không khẳng định E2E. |
| E6 | Chuỗi không parse được | 09:10 | 09:11 | **READY_ON_TIME**, 1 phút | **EVENT_TIME_UNTRUSTED**. |
| E7 | 09:00 | 09:01 | Chưa có | Tại `as_of=09:04` → **PENDING_READY**; tại `as_of=09:10` → **READY_SLA_BREACH** | **NOT_READY_FOR_E2E**. |
| E8 | 09:00 | 09:10 | 09:09 | **CLOCK_ORDER_SUSPECT** | **INVALID_READY_ORDER**; không tính lag. |

Với E1–E6, tỷ lệ **pipeline ready trong 5 phút** trên sáu bản ghi đã sẵn sàng và có thứ tự hợp lệ là **5/6 ≈ 83,33%** (chỉ E3 quá 5 phút). Đối với **E2E theo event time đã đủ tin cậy**, chỉ có E1, E2, E3 đủ điều kiện; **2/3 ≈ 66,67%** đạt 15 phút. Hai tỷ lệ không được gộp hoặc công bố thiếu mẫu số.

**E4 và E5 phải được giám sát clock skew**, ngay cả khi gateway-to-ready rất nhanh. Nếu dùng `GREATEST(0, ready_at-event_at)` rồi tính E2E, lỗi đồng hồ có thể bị che thành độ trễ thấp.

### Tại sao E7 không được kết luận quá hạn quá sớm?

Tại `as_of=09:04`, E7 vừa mới đến gateway được 3 phút, chưa hết hạn 5 phút. Nếu số liệu được xem lúc này mà tính mọi `ready_at IS NULL` là FAIL, báo cáo sẽ phạt nhầm các bản ghi còn trong thời gian cho phép.

Nhưng nếu sau 09:06 chưa thấy ready, không được **loại E7 khỏi mẫu số** mãi chỉ vì chưa có timestamp ready. Cần cho bản ghi đi vào nhóm **READY_SLA_BREACH**, sau đó đo riêng thời gian phục hồi.

## 7. PostgreSQL: thời điểm tuyệt đối và cú pháp múi giờ

PostgreSQL phân biệt:

- `TIMESTAMP WITHOUT TIME ZONE` (thường viết `TIMESTAMP`): ngày-giờ **không có thông tin zone/offset**.
- `TIMESTAMP WITH TIME ZONE` (thường viết `TIMESTAMPTZ`): biểu diễn một **instant**; khi hiển thị sẽ quy đổi theo timezone của session. PostgreSQL **không giữ nguyên zone ID và offset nguyên bản** chỉ từ cột `TIMESTAMPTZ`.

Để lưu cả bằng chứng nguồn, nên có **raw string, zone ID/offset và instant đã chuẩn hóa** ở các cột riêng.

### 7.1. Minh họa chuyển instant sang giờ Việt Nam

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 02:00:00+00'
        AS instant_utc,
    TIMESTAMPTZ '2026-11-01 02:00:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_time_vietnam;
~~~

Kết quả local tương ứng là **`2026-11-01 09:00:00`** ở Việt Nam. Biểu thức `timestamptz AT TIME ZONE zone` cho một **timestamp không có zone** hiển thị theo vùng đã chọn; giá trị local này không nên tự dùng như instant.

### 7.2. Chiều ngược lại của `AT TIME ZONE`

~~~sql
SELECT
    TIMESTAMP '2026-11-01 09:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS assumed_instant;
~~~

Ở đây `timestamp without time zone AT TIME ZONE zone` **giải thích** ngày-giờ địa phương theo quy tắc zone và tạo `timestamptz`. Chỉ dùng khi **hợp đồng nguồn xác nhận** rằng chuỗi local thực sự ở `Asia/Ho_Chi_Minh`.

**Không dùng cách này một cách mù quáng cho giờ DST mơ hồ**: PostgreSQL có thể chọn một cách giải thích theo quy tắc của engine, nhưng phép chọn mặc định không chứng minh dữ liệu nguồn mang ý nghĩa đó. Nếu zone có chuyển DST, nên phân tích sự mơ hồ/không tồn tại bằng code/zone rules hoặc metadata nguồn **trước khi lưu instant**.

### 7.3. Nên lưu `event_at_raw` và trạng thái parse

~~~text
raw_pipeline_events(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    event_id TEXT,
    event_at_raw TEXT,               -- giữ nguyên chuỗi nguồn
    source_zone_id TEXT,             -- nếu nguồn có cung cấp/được xác thực
    event_at_utc TIMESTAMPTZ,       -- chỉ ghi khi parse ra instant
    event_time_trust TEXT,          -- VERIFIED / PARSED_UNVERIFIED / ...
    gateway_received_at TIMESTAMPTZ NOT NULL,
    ready_at TIMESTAMPTZ
)
~~~

Giả định **gateway_received_at** được đóng dấu bởi cổng tiếp nhận do nền tảng kiểm soát; **ready_at** do hệ thống phục vụ dữ liệu tạo ở cùng miền đồng hồ đủ đồng bộ để so sánh trong SLA 5 phút. Nếu chúng là timestamp từ hai máy bị lệch đồng hồ đáng kể, phải xác minh clock health hoặc dùng cách đo độ trễ có căn cứ tương ứng; không tự coi chênh lệch là thời gian xử lý chính xác.

## 8. SQL: phân loại độ trễ khi event timestamp chưa chắc đáng tin

Đo trên **lần tiếp nhận vật lý**, không ngầm xem mỗi dòng là một sự kiện logic. Nếu cần SLA **một sự kiện nghiệp vụ**, phải xác định và xử lý retry theo `(tenant_id, producer_id, event_id)` hoặc khóa được hợp đồng xác nhận, cùng quy tắc first-seen/ready phù hợp. Dữ liệu trong ví dụ đã có `event_at_utc` được parse bởi một thành phần được kiểm soát và `event_time_trust='VERIFIED'` chỉ khi đủ bằng chứng tin cậy.

**Phạm vi đo:** các lần nhận trong cửa sổ `[2026-11-01 00:00, 2026-11-02 00:00)` theo UTC+07. **As-of:** `2026-11-02 06:00+07`. Thời điểm ready **sau as-of** không được dùng để sửa ngược trạng thái tính đến as-of.

### 8.1. Hai trạng thái độc lập: pipeline availability và event-to-ready

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of,
        INTERVAL '5 minutes' AS ready_sla,
        INTERVAL '15 minutes' AS event_sla,
        INTERVAL '2 minutes' AS max_future_skew
),
scoped AS (
    SELECT
        e.ingest_id,
        e.tenant_id,
        e.producer_id,
        e.event_id,
        e.event_at_raw,
        e.event_at_utc,
        e.event_time_trust,
        e.gateway_received_at,
        CASE
            WHEN e.ready_at <= p.as_of THEN e.ready_at
            ELSE NULL
        END AS ready_asof,
        p.as_of, p.ready_sla, p.event_sla, p.max_future_skew
    FROM raw_pipeline_events AS e
    CROSS JOIN params AS p
    WHERE e.gateway_received_at >=
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND e.gateway_received_at <
          TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
evaluated AS (
    SELECT
        s.*,
        CASE
            WHEN ready_asof IS NOT NULL
             AND ready_asof < gateway_received_at
                THEN 'CLOCK_ORDER_SUSPECT'
            WHEN ready_asof IS NOT NULL
             AND ready_asof <= gateway_received_at + ready_sla
                THEN 'READY_ON_TIME'
            WHEN ready_asof IS NOT NULL
                THEN 'READY_LATE'
            WHEN as_of >= gateway_received_at + ready_sla
                THEN 'READY_SLA_BREACH'
            ELSE 'PENDING_READY'
        END AS availability_state,
        CASE
            WHEN event_time_trust IS DISTINCT FROM 'VERIFIED'
              OR event_at_utc IS NULL
                THEN 'EVENT_TIME_UNTRUSTED'
            WHEN event_at_utc > gateway_received_at + max_future_skew
                THEN 'FUTURE_CLOCK_SUSPECT'
            WHEN event_at_utc > gateway_received_at
                THEN 'NEAR_FUTURE_SKEW'
            WHEN ready_asof IS NULL
                THEN 'NOT_READY_FOR_E2E'
            WHEN ready_asof < gateway_received_at
                THEN 'INVALID_READY_ORDER'
            WHEN ready_asof <= event_at_utc + event_sla
                THEN 'EVENT_TO_READY_ON_TIME'
            ELSE 'EVENT_TO_READY_LATE'
        END AS event_state
    FROM scoped AS s
)
SELECT
    ingest_id,
    COALESCE(NULLIF(BTRIM(producer_id), ''),
             '__MISSING_PRODUCER__') AS producer_group,
    availability_state,
    event_state,
    CASE WHEN availability_state IN (
             'READY_ON_TIME', 'READY_LATE'
         )
         THEN EXTRACT(
             EPOCH FROM (ready_asof - gateway_received_at)
         )
         ELSE NULL
    END AS gateway_to_ready_seconds,
    CASE WHEN event_state IN (
             'EVENT_TO_READY_ON_TIME', 'EVENT_TO_READY_LATE'
         )
         THEN EXTRACT(
             EPOCH FROM (ready_asof - event_at_utc)
         )
         ELSE NULL
    END AS verified_event_to_ready_seconds
FROM evaluated
ORDER BY producer_group, ingest_id;
~~~

**Cách đọc truy vấn:**

1. `ready_asof` không nhận thời điểm sẵn sàng **sau** as-of; bản ghi đó vẫn bị xem là chưa sẵn sàng **tại mốc kiểm tra**.
2. `availability_state` phụ thuộc gateway và ready, **không tự phụ thuộc event_at**. Nó trả `READY_SLA_BREACH` cho dòng đã hết hạn mà vẫn chưa ready, tránh mẫu số đẹp giả.
3. `event_state` chỉ đánh giá E2E khi nguồn đã **VERIFIED**, timestamp không ở tương lai so với gateway và ready có thứ tự hợp lệ.
4. `event_at_utc` parse thành công nhưng `event_time_trust='PARSED_UNVERIFIED'` **không** được vào mẫu số E2E. Nếu nguồn không đáng tin, đừng công bố lag như thể là sự thật.
5. Các dòng `NEAR_FUTURE_SKEW` hoặc `FUTURE_CLOCK_SUSPECT` vẫn có thể `READY_ON_TIME` theo mốc gateway; giữ cả hai kết quả.
6. `gateway_to_ready_seconds` và `verified_event_to_ready_seconds` có `NULL` nếu **chưa đủ điều kiện đo**, không phải 0 giây.
7. `received_at` và `ready_at` được giả định có độ tin cậy đủ cho SLA. Nếu không, tầng quản trị thời gian phải trả trạng thái `CHECK_ERROR` hoặc `UNTRUSTED_PIPELINE_CLOCK` trước khi đánh giá.

### 8.2. Tính tỷ lệ mà không bỏ quên sự kiện chưa hết hạn

Giữ nguyên các CTE `params`, `scoped` và `evaluated` ở trên rồi thay `SELECT` cuối bằng:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(producer_id), ''),
             '__MISSING_PRODUCER__') AS producer_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_ON_TIME'
    ) AS ready_on_time,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_LATE'
    ) AS ready_late,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_SLA_BREACH'
    ) AS ready_breach_not_yet_available,
    COUNT(*) FILTER (
        WHERE availability_state = 'PENDING_READY'
    ) AS pending_not_yet_due,
    COUNT(*) FILTER (
        WHERE availability_state = 'CLOCK_ORDER_SUSPECT'
    ) AS invalid_ready_order,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE availability_state = 'READY_ON_TIME'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE availability_state IN (
                    'READY_ON_TIME',
                    'READY_LATE',
                    'READY_SLA_BREACH'
                )
            ), 0
        ), 2
    ) AS ready_sla_pass_pct_on_decided,
    COUNT(*) FILTER (
        WHERE event_state IN (
            'EVENT_TO_READY_ON_TIME', 'EVENT_TO_READY_LATE'
        )
    ) AS verified_e2e_comparable,
    COUNT(*) FILTER (
        WHERE event_state = 'EVENT_TO_READY_ON_TIME'
    ) AS verified_e2e_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE event_state = 'EVENT_TO_READY_ON_TIME'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE event_state IN (
                    'EVENT_TO_READY_ON_TIME',
                    'EVENT_TO_READY_LATE'
                )
            ), 0
        ), 2
    ) AS verified_e2e_on_time_pct,
    COUNT(*) FILTER (
        WHERE event_state IN (
            'NEAR_FUTURE_SKEW', 'FUTURE_CLOCK_SUSPECT'
        )
    ) AS clock_skew_suspect_count,
    COUNT(*) FILTER (
        WHERE event_state = 'EVENT_TIME_UNTRUSTED'
    ) AS untrusted_event_time_count
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(producer_id), ''),
                  '__MISSING_PRODUCER__')
ORDER BY observed_receipts DESC;
~~~

**Mẫu số được giải thích rõ:**

- `ready_sla_pass_pct_on_decided` chỉ tính nhóm đã có kết luận đạt/trễ/quá hạn; **PENDING_READY** chưa đến hạn không được coi là FAIL hoặc PASS. Nhóm `CLOCK_ORDER_SUSPECT` được báo riêng vì không thể xác thực phép đo.
- `verified_e2e_on_time_pct` chỉ tính những dòng có event time **đã xác minh và E2E có thể so**. Nó **không** trả lời “bao nhiêu phần trăm sự kiện toàn hệ thống có dấu thời gian đúng”; muốn biết cần báo `verified_e2e_comparable`/số phải kiểm tra và các trạng thái bị loại.
- `ready_breach_not_yet_available` phải có mặt trong mẫu số SLA đã có kết luận; bỏ nó ra sẽ làm tỷ lệ tăng giả.
- Nếu mẫu số bằng 0, `NULLIF` trả **NULL** cho tỷ lệ không xác định, **không** phải 100%.
- Kết quả ở đây tính trên **lần nhận vật lý**. Nếu broker redeliver một sự kiện nhiều lần, chỉ số có thể bị thiên lệch; đo theo sự kiện logic cần chọn đúng khóa và quy tắc liệu lấy **first received** hay **last received** theo SLA.

### 8.3. SQL phát hiện clock skew và lag âm để điều tra

Một báo cáo profiling cần giữ **giá trị có dấu** trước khi quyết định xử lý:

~~~sql
SELECT
    tenant_id, producer_id, event_id, ingest_id,
    event_at_raw,
    event_at_utc,
    gateway_received_at,
    EXTRACT(
        EPOCH FROM (gateway_received_at - event_at_utc)
    ) AS signed_source_to_gateway_seconds
FROM raw_pipeline_events
WHERE gateway_received_at >=
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND gateway_received_at <
      TIMESTAMPTZ '2026-11-02 00:00:00+07'
  AND event_at_utc IS NOT NULL
  AND event_at_utc > gateway_received_at
ORDER BY signed_source_to_gateway_seconds ASC, ingest_id;
~~~

Truy vấn tìm những trường hợp event timestamp **lớn hơn gateway**. Kết quả là tín hiệu kiểm tra đồng hồ và semantics; **không** tự kết luận đồng hồ thiết bị hỏng nếu trường thực ra mô tả **thời gian dự kiến** thay vì sự kiện đã xảy ra.

**Không** dùng `ABS(gateway_received_at - event_at_utc)` để đo latency: trị tuyệt đối sẽ biến lag âm bất thường thành một lag dương trông bình thường.

## 9. Java 17+: parse thời gian có zone mà không che lỗi DST

Java `java.time` hỗ trợ phân biệt:

- `Instant`: một thời điểm tuyệt đối.
- `OffsetDateTime`: local date-time đi kèm offset, chuyển được sang instant.
- `LocalDateTime`: không có zone/offset; chưa xác định được instant.
- `ZoneId` và `ZoneRules`: quy tắc múi giờ, có thể phát hiện giờ DST mơ hồ hoặc không tồn tại.
- `Duration`: khoảng thời gian giữa các instant đã xác thực.

### 9.1. Bộ parser giữ trạng thái lỗi

Ví dụ Java sau ưu tiên timestamp có **offset tường minh**. Nếu chỉ có local-time và zone ID, chỉ chấp nhận khi tại local-time đó tồn tại **đúng một** offset hợp lệ. Trong giờ DST bị lặp, phải yêu cầu nguồn bổ sung offset thay vì chọn mặc định.

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.List;

enum ParseState {
    OK,
    MISSING_TIME,
    INVALID_FORMAT,
    UNKNOWN_ZONE,
    OFFSET_ZONE_CONFLICT,
    AMBIGUOUS_LOCAL_TIME,
    NONEXISTENT_LOCAL_TIME
}

record ParsedEventTime(
        ParseState state, Instant instant, String reasonCode) {}

final class EventTimestampParser {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static ParsedEventTime parse(String raw, String zoneIdText) {
        if (blank(raw)) {
            return new ParsedEventTime(
                    ParseState.MISSING_TIME, null, "RAW_TIME_MISSING");
        }

        ZoneId zone = null;
        if (!blank(zoneIdText)) {
            try {
                zone = ZoneId.of(zoneIdText);
            } catch (java.time.DateTimeException ex) {
                return new ParsedEventTime(
                        ParseState.UNKNOWN_ZONE, null, "ZONE_ID_INVALID");
            }
        }

        // Dạng có offset, ví dụ 2026-11-01T01:30:00-04:00
        try {
            OffsetDateTime withOffset = OffsetDateTime.parse(
                    raw, DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            if (zone != null) {
                List<ZoneOffset> allowed = zone.getRules()
                        .getValidOffsets(withOffset.toLocalDateTime());
                if (!allowed.contains(withOffset.getOffset())) {
                    return new ParsedEventTime(
                            ParseState.OFFSET_ZONE_CONFLICT,
                            null, "OFFSET_NOT_VALID_FOR_ZONE_AT_LOCAL_TIME");
                }
            }
            return new ParsedEventTime(
                    ParseState.OK, withOffset.toInstant(), "EXPLICIT_OFFSET");
        } catch (DateTimeParseException ignored) {
            // Thử dạng local-time; nếu dạng này cũng lỗi thì INVALID_FORMAT.
        }

        LocalDateTime local;
        try {
            local = LocalDateTime.parse(
                    raw, DateTimeFormatter.ISO_LOCAL_DATE_TIME);
        } catch (DateTimeParseException ex) {
            return new ParsedEventTime(
                    ParseState.INVALID_FORMAT, null, "NOT_ISO_DATE_TIME");
        }

        if (zone == null) {
            return new ParsedEventTime(
                    ParseState.UNKNOWN_ZONE, null, "LOCAL_TIME_WITHOUT_ZONE");
        }
        List<ZoneOffset> offsets = zone.getRules()
                .getValidOffsets(local);
        if (offsets.isEmpty()) {
            return new ParsedEventTime(
                    ParseState.NONEXISTENT_LOCAL_TIME, null, "DST_GAP");
        }
        if (offsets.size() > 1) {
            return new ParsedEventTime(
                    ParseState.AMBIGUOUS_LOCAL_TIME, null, "DST_OVERLAP");
        }
        return new ParsedEventTime(
                ParseState.OK, local.toInstant(offsets.get(0)),
                "UNIQUE_LOCAL_TIME_IN_ZONE");
    }
}
~~~

**Ví dụ kết quả dự kiến:**

| Đầu vào | Zone ID nếu có | Kết quả |
| --- | --- | --- |
| `2026-11-01T09:00:00+07:00` | `Asia/Ho_Chi_Minh` | `OK` → `2026-11-01T02:00:00Z`. |
| `2026-11-01T01:30:00-04:00` | `America/New_York` | `OK` → `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00` | `America/New_York` | `OK` → `2026-11-01T06:30:00Z`. |
| `2026-11-01T01:30:00` | `America/New_York` | `AMBIGUOUS_LOCAL_TIME`. |
| `2026-03-08T02:30:00` | `America/New_York` | `NONEXISTENT_LOCAL_TIME`. |
| `2026-11-01T09:00:00` | Không có | `UNKNOWN_ZONE`. |
| `2026-11-01T09:00:00+00:00` | `Asia/Ho_Chi_Minh` | `OFFSET_ZONE_CONFLICT`. |

**Giới hạn:** `ParseState.OK` chỉ chứng minh **có thể xác định instant theo định dạng/zone đã cung cấp**. Nó không xác minh đồng hồ nguồn chạy đúng, không xác minh field mang nghĩa “đã xảy ra”, và không phát hiện người gửi cố tình nhập giờ sai. Việc chấp nhận zone ID/offset phải dựa trên hợp đồng nguồn và dữ liệu có thẩm quyền, **không** dựa vào một chuỗi không đáng tin do người gửi tự khai rồi coi là đã verified.

### 9.2. Java: đo hai SLA nhưng giữ trạng thái clock skew

Hàm sau nhận **Instant đã parse** và một cờ `trustedEventClock` được xác định **bên ngoài** dựa trên thông tin đồng hồ/nguồn. Nó không suy cờ đó từ việc parse thành công.

~~~java
import java.time.Duration;
import java.time.Instant;

enum AvailabilityState {
    READY_ON_TIME,
    READY_LATE,
    PENDING_READY,
    READY_SLA_BREACH,
    CLOCK_ORDER_SUSPECT
}

enum EventLagState {
    EVENT_TO_READY_ON_TIME,
    EVENT_TO_READY_LATE,
    EVENT_TIME_UNTRUSTED,
    NEAR_FUTURE_SKEW,
    FUTURE_CLOCK_SUSPECT,
    NOT_READY_FOR_E2E,
    INVALID_READY_ORDER
}

record TimeAssessment(
        AvailabilityState availability,
        EventLagState eventLag,
        Duration gatewayToReady,
        Duration eventToReady) {}

final class TimelinessRule {
    private static final Duration READY_SLA =
            Duration.ofMinutes(5);
    private static final Duration EVENT_SLA =
            Duration.ofMinutes(15);
    private static final Duration MAX_FUTURE_SKEW =
            Duration.ofMinutes(2);

    static TimeAssessment evaluate(
            Instant eventInstant,
            boolean trustedEventClock,
            Instant gatewayReceived,
            Instant readyAt,
            Instant asOf) {

        if (gatewayReceived == null || asOf == null
                || gatewayReceived.isAfter(asOf)) {
            throw new IllegalArgumentException(
                    "Missing or inconsistent trusted clock context");
        }

        // Không dùng một readyAt chỉ xuất hiện sau asOf.
        Instant readyAsOf = readyAt != null && !readyAt.isAfter(asOf)
                ? readyAt
                : null;

        AvailabilityState available;
        Duration gatewayLag = null;
        if (readyAsOf != null
                && readyAsOf.isBefore(gatewayReceived)) {
            available = AvailabilityState.CLOCK_ORDER_SUSPECT;
        } else if (readyAsOf != null) {
            gatewayLag = Duration.between(gatewayReceived, readyAsOf);
            available = gatewayLag.compareTo(READY_SLA) <= 0
                    ? AvailabilityState.READY_ON_TIME
                    : AvailabilityState.READY_LATE;
        } else {
            available = !asOf.isBefore(
                    gatewayReceived.plus(READY_SLA))
                    ? AvailabilityState.READY_SLA_BREACH
                    : AvailabilityState.PENDING_READY;
        }

        EventLagState eventState;
        Duration eventLag = null;
        if (eventInstant == null || !trustedEventClock) {
            eventState = EventLagState.EVENT_TIME_UNTRUSTED;
        } else if (eventInstant.isAfter(
                gatewayReceived.plus(MAX_FUTURE_SKEW))) {
            eventState = EventLagState.FUTURE_CLOCK_SUSPECT;
        } else if (eventInstant.isAfter(gatewayReceived)) {
            eventState = EventLagState.NEAR_FUTURE_SKEW;
        } else if (readyAsOf == null) {
            eventState = EventLagState.NOT_READY_FOR_E2E;
        } else if (readyAsOf.isBefore(gatewayReceived)) {
            eventState = EventLagState.INVALID_READY_ORDER;
        } else {
            eventLag = Duration.between(eventInstant, readyAsOf);
            eventState = eventLag.compareTo(EVENT_SLA) <= 0
                    ? EventLagState.EVENT_TO_READY_ON_TIME
                    : EventLagState.EVENT_TO_READY_LATE;
        }
        return new TimeAssessment(
                available, eventState, gatewayLag, eventLag);
    }
}
~~~

**Điểm cần ghi nhớ khi triển khai:**

- Cả `gatewayReceived`, `readyAt` và `asOf` phải là instant được tạo từ các **nguồn thời gian đủ tin cậy**; nếu nguồn pipeline clock lỗi, tầng tích hợp trả trạng thái `CHECK_ERROR` hoặc `UNTRUSTED_PIPELINE_CLOCK` thay vì gọi hàm với dữ liệu không xác minh.
- `Duration.between` không cần tự đổi về `LocalDateTime`, tránh mất offset. Chỉ đo sau khi đã xác nhận các instant có ý nghĩa phù hợp.
- `trustedEventClock` không được gán `true` chỉ vì chuỗi ISO parse thành công. Clock-health/metadata nguồn mới là căn cứ.
- Mã xem `readyAt > asOf` là **chưa sẵn sàng tại as-of**, dù hệ thống hiện đã biết một lần nạp sau mốc đó. Muốn tái lập báo cáo lịch sử, phải có **snapshot/versioned event log**; nếu field ready bị ghi đè mất lịch sử, chỉ riêng hàm này không phục hồi được dữ kiện cũ.
- Với input rất lớn hoặc timestamp ở biên kiểu dữ liệu, phải kiểm tra lỗi `Instant.plus`/parse; dùng giới hạn schema và xử lý ngoại lệ riêng, không coi lỗi thực thi là PASS.
- Mã cố định ngưỡng minh họa trong bài; trong hệ thống thật, rule ID, version, loại sự kiện, tenant và SLA phải được lấy từ cấu hình **đã phê duyệt**.

## 10. Watermark, out-of-order và late events không phải cùng một lỗi

Một pipeline xử lý theo **event time** phải phân biệt thời gian mà sự kiện thực sự/được khai báo xảy ra với **thời gian sự kiện đến hệ thống**. Dữ liệu có thể xuất hiện không theo thứ tự do mạng, batch, retry hoặc thiết bị ngoại tuyến.

### 10.1. Late event và late result

- **Late arrival:** event xảy ra trước nhưng đến gateway sau.
- **Out-of-order:** event có event time nhỏ hơn event đã được xử lý trước đó.
- **Late processing:** event đã vào hệ thống nhưng pipeline tạo output chậm.
- **Late availability:** output/feature/report sẵn sàng sau thời hạn dùng.

Một event đến muộn nhưng được xử lý trong 1 giây **không** có nghĩa đạt SLA đầu cuối 15 phút. Ngược lại, một event có timestamp nguồn không đáng tin không thể tự đánh giá late arrival từ timestamp đó, dù có thể đo độ trễ sau gateway.

### 10.2. Watermark khác đồng hồ hiện tại

**Watermark** là khái niệm tiến độ trong xử lý theo event time: nó biểu diễn **mốc độ hoàn tất kỳ vọng của dữ liệu theo chính sách/engine**, không đơn giản là `CURRENT_TIMESTAMP - 5 minutes`. Watermark phụ thuộc dữ liệu quan sát, khả năng sự kiện đến trễ, nguồn/partition và chiến lược xử lý.

Ví dụ một hệ thống chốt cửa sổ `[09:00,09:10)` sau khi watermark vượt ngưỡng đóng. Nếu sau đó một sự kiện thực sự của 09:07 đến lúc 09:20, cần chính sách:

1. **Đưa vào late-event side output/quarantine**, không ghi âm thầm vào kết quả đã chốt; hoặc
2. **Cập nhật/retract kết quả đã công bố** theo khả năng engine và hợp đồng downstream; hoặc
3. **Backfill có version**, phát hành kết quả điều chỉnh và bảo toàn audit trail.

Chọn cách nào phải theo mục đích sử dụng và hợp đồng độ trễ. Không sửa `event_at` của late event thành `09:20` để ép nó vào cửa sổ mới; đó là làm sai ý nghĩa thời gian nguồn.

### 10.3. Grace và allowed lateness có nhiều nghĩa

Không nên nhầm:

- **Grace cho replica/pipeline:** khoảng thời gian cho phép để bản ghi hiện có xuất hiện ở đích.
- **Allowed lateness cho event-time window:** thời hạn chấp nhận cập nhật một window sau khi tiến độ xử lý vượt qua một mốc.
- **Clock skew tolerance:** giới hạn nghi ngờ đồng hồ nguồn nhanh/chậm.
- **Business deadline:** thời điểm dữ liệu còn hữu ích cho quyết định.

Con số “5 phút” ở bốn khái niệm có thể **khác nhau**, có owner và mẫu số riêng. Tăng clock skew tolerance không tự cải thiện network latency; tăng allowed lateness có thể khiến báo cáo chốt chậm hơn.

### 10.4. Không giả định luôn có sự kiện đúng giờ và đủ bản ghi

Một nguồn ngừng gửi có thể cho **0 late events** vì không có event nào đến. Muốn kiểm tra completeness và freshness cần manifest/heartbeat/expected sequence:

- Bao nhiêu ID/sequence kỳ vọng trong kỳ?
- Bao nhiêu ID đã đến trước deadline?
- Có heartbeat xác nhận nguồn đang hoạt động không?
- Watermark/consumer checkpoint có tiến triển không?
- Bản ghi đến sau deadline có được xử lý và gắn nhãn late hay không?

Giám sát `NO_DATA` và `MISSING_EXPECTED_EVENTS` song song với độ trễ, tránh tạo dashboard có “100% đúng giờ” từ **tập rỗng**.

## 11. Quản lý time zone và precision ở lớp dữ liệu

### 11.1. Hợp đồng thời gian nên bắt buộc những gì?

Một hợp đồng dành cho event phát sinh có thể yêu cầu:

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| `event_at` | ISO 8601 với **offset rõ ràng** (UTC `Z` hoặc `±HH:MM`). |
| `event_time_semantics` | “Thời điểm sự kiện thực sự xảy ra”, không dùng cho lịch hẹn. |
| `source_zone_id` | Có khi cần thể hiện lịch nghiệp vụ theo vùng; xác thực với offset. |
| `event_at_raw` | Giữ nguyên để truy vết và tái parse. |
| `event_at_utc` | Instant đã chuẩn hóa sau parse thành công. |
| `timestamp_precision` | Millisecond, microsecond hoặc giây theo khả năng nguồn. |
| `clock_health` | Đồng hồ đồng bộ/độ lệch ước lượng, thời điểm kiểm tra và nguồn xác minh. |
| `gateway_received_at` | Hệ thống ingest tự gắn dấu thời gian, không lấy nguyên từ header do client tự khai. |
| `rule_version` | Phiên bản parser, SLA, xử lý DST và ngưỡng skew. |
| `as_of / snapshot_id` | Mốc và phiên bản đo để tái lập báo cáo. |

Nếu hệ thống chỉ nhận epoch integer, phải bắt buộc đơn vị `s`/`ms`/`µs` theo field/schema. Cùng một số nguyên khi hiểu là giây hoặc millisecond có thể khác nhau **1.000 lần** về thang thời gian.

### 11.2. Độ phân giải ảnh hưởng ngưỡng SLA

Nếu nguồn chỉ ghi giờ chính xác đến **giây**, không thể suy ra timestamp đó phân biệt thứ tự hai sự kiện cách nhau 100 ms. Nếu nguồn ghi một ngày mà không có giờ, không có cơ sở đo SLA 5 phút từ event time.

Các giá trị thời gian chưa đủ độ phân giải có thể dùng cho **báo cáo theo ngày** nhưng không đủ để kết luận **on-time theo giây**. Trạng thái phù hợp có thể là `INSUFFICIENT_PRECISION` hoặc một nhóm `EVENT_TIME_UNTRUSTED` theo policy, không tự mặc định ngày bắt đầu lúc 00:00 và tính lag tới giây.

### 11.3. Không thay timestamp nguồn bằng thời điểm hiện tại

Các cách “sửa” dễ làm số liệu đẹp giả:

- `COALESCE(event_at, gateway_received_at)` rồi coi dữ liệu thiếu event time có E2E lag 0.
- Nếu lag âm thì `GREATEST(0, lag)` rồi báo độ trễ trung bình thấp.
- Nếu nguồn không có zone thì `AT TIME ZONE current_setting('TimeZone')`.
- Khi event đến muộn thì ghi đè `event_at = received_at`.
- Khi `ready_at` NULL thì dùng `NOW()` để biến một bản ghi chưa sẵn sàng thành “đã xử lý”.
- Trộn timestamp `Z` với local time `+07:00` nhưng loại bỏ offset rồi so chuỗi.

Thay vào đó, **bảo toàn raw**, lưu trạng thái chưa đo được và dùng **mốc thay thế có tên rõ ràng** khi chỉ đo gateway-to-ready, không gọi đó là event-to-ready.

## 12. Giám sát pipeline và xử lý bản ghi lỗi

### 12.1. Dashboard nên có những chỉ số nào?

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| **Khả năng xác thực thời gian** | `verified_event_time_count` / số sự kiện thuộc diện đo; phân loại parse/zone/clock. | Biết có bao nhiêu sự kiện **có thể** đo E2E. |
| **Đồng hồ nguồn** | `near_future_skew_count`, `future_clock_suspect_count`, phân bố signed source-to-gateway lag. | Phát hiện đồng hồ nguồn sai hoặc thay đổi cấu hình. |
| **Xử lý sau gateway** | `gateway_to_ready_p50/p95/p99` trên bản ghi đo được, cùng số chưa sẵn sàng. | Đo hiệu suất xử lý tại vùng mình kiểm soát. |
| **SLA** | `READY_ON_TIME`, `READY_LATE`, `READY_SLA_BREACH`, `PENDING_READY`; tỷ lệ trên tập đã có kết luận. | Không bỏ mất bản ghi chưa ready quá hạn. |
| **SLA đầu cuối** | Tỷ lệ `EVENT_TO_READY_ON_TIME` trên tập có event time verified, kèm coverage. | Đánh giá timeliness từ sự kiện với căn cứ. |
| **Out-of-order/late event** | Số event đến sau watermark, số window phải cập nhật/bù. | Phát hiện chậm theo event-time semantics. |
| **Freshness/nguồn** | Heartbeat, `NO_DATA`, số sự kiện kỳ vọng và đã đến, khoảng trống sequence. | Tránh nguồn mất dữ liệu trông “không trễ”. |
| **Chất lượng hệ thống thời gian** | Clock sync alarms, offset/drift theo device, `CLOCK_ORDER_SUSPECT`. | Phân biệt lỗi timestamp và lỗi pipeline. |
| **Khôi phục** | Số bản ghi cách ly, số đã sửa, thời gian tồn đọng, kết quả sau backfill. | Biết dữ liệu có được phục hồi đúng và kịp không. |

Khi tính các phân vị p95/p99, chỉ lấy **những khoảng thời gian hợp lệ** và công bố số mẫu. Nếu chỉ tính lag của các bản ghi **đã ready**, nhóm chưa ready quá hạn không được biến mất; chúng cần chỉ số **breach backlog** riêng.

### 12.2. Phân loại nguyên nhân trước khi sửa

~~~mermaid
flowchart TD
    A[Nhận dữ liệu và giữ timestamp gốc] --> B[Kiểm tra semantics và parse]
    B --> C{Có instant/zone hợp lệ?}
    C -->|Không| D[INVALID / UNKNOWN_ZONE / DST: yêu cầu nguồn]
    C -->|Có| E[Kiểm tra bằng chứng clock nguồn]
    E --> F{Event time đáng tin?}
    F -->|Không| G[EVENT_TIME_UNTRUSTED: đo pipeline riêng]
    F -->|Có| H{Event time ở tương lai so với gateway?}
    H -->|Có| I[Phân loại clock skew và điều tra]
    H -->|Không| J[Đo event-to-ready theo SLA]
    G --> K[Đo gateway-to-ready theo SLA]
    I --> K
    J --> K
    K --> L{Ready đúng hạn?}
    L -->|Có| M[Ghi PASS đúng loại phép đo]
    L -->|Chưa đến hạn| N[PENDING_READY: giám sát lại]
    L -->|Trễ/quá hạn| O[READY_LATE / SLA_BREACH: xử lý]
    D --> P[Cách ly hoặc lưu trạng thái chưa xác minh]
    O --> Q[Kiểm tra queue/CDC/nguồn, backfill idempotent]
    Q --> R[Đối soát lại + lưu as-of/version]
    P --> R
    N --> R
~~~

Sơ đồ tóm lược: `CHECK_ERROR` (không lấy được snapshot hoặc kiểm tra thất bại) phải được tách riêng, không đi qua nhánh PASS. Khi event time không đáng tin, **chỉ** đo gateway-to-ready nếu đồng hồ và semantics của gateway/ready đã được xác thực.

### 12.3. Hành động theo loại lỗi

| Trạng thái | Hướng xử lý |
| --- | --- |
| `INVALID_FORMAT` / `UNKNOWN_ZONE` | Xác minh hợp đồng timestamp, timezone/offset từ nguồn; ghi raw và parse failure reason. |
| `AMBIGUOUS_LOCAL_TIME` / `NONEXISTENT_LOCAL_TIME` | Yêu cầu offset/instant hoặc quyết định xử lý DST có phê duyệt; không tự chọn tùy ý. |
| `CLOCK_SKEW_SUSPECT` | So clock telemetry/NTP/PTP, gateway clock, nguồn gắn thời gian, lịch chỉnh clock; kiểm tra drift. |
| `READY_LATE` | Tìm bottleneck của queue, transform, storage, serving refresh và resource contention. |
| `READY_SLA_BREACH` | Giữ backlog trong SLA denominator, cảnh báo và ưu tiên xử lý theo tác động; không đánh dấu ready giả. |
| `PENDING_READY` | Theo dõi đến deadline, không chấm PASS/FAIL sớm. |
| `LATE_EVENT_AFTER_WATERMARK` | Chính sách side output/correction/backfill versioned; không đổi event time để lọt window. |
| `CHECK_ERROR` | Retry có giới hạn, giữ trạng thái không xác minh; bảo vệ điểm dùng dữ liệu. |

### 12.4. Tái chạy và phục hồi phải tái lập được

Một kết quả timeliness nên gắn:

~~~text
run_id
rule_id / rule_version
source / tenant / event_key / ingest_id
event_at_raw / event_at_utc / parse_state / clock_trust_state
gateway_received_at / ready_at / as_of
source_zone_id / zone_rules_version (nếu có)
SLA definition / lag values / result states
evidence_ref / owner / remediation_status
~~~

Nếu dữ liệu đến muộn sau as-of, hãy giữ **kết luận tại as-of cũ** và công bố **kết quả đánh giá lại** tại as-of mới thay vì sửa đè lịch sử. Backfill cần **idempotency theo khóa sự kiện logic**, kiểm tra dữ liệu trùng và đối soát số bản ghi dự kiến. Một bản ghi được nạp thành công sau deadline có thể cải thiện **completeness**, nhưng không tự trở thành **on-time tại deadline đã qua**.

## 13. Bộ ca kiểm thử ranh giới

| Ca | Đầu vào | Điều kỳ vọng |
| --- | --- | --- |
| T01 | `2026-11-01T09:00:00+07:00` | Parse ra `2026-11-01T02:00:00Z`. |
| T02 | `2026-11-01T02:00:00Z` | Cùng instant với T01. |
| T03 | Local `2026-11-01T01:30:00`, New York | `AMBIGUOUS_LOCAL_TIME`. |
| T04 | Local `2026-03-08T02:30:00`, New York | `NONEXISTENT_LOCAL_TIME`. |
| T05 | New York `2026-11-01T01:30:00-04:00` | UTC `05:30`, khác offset `-05:00`. |
| T06 | Dùng offset `+00:00` nhưng zone `Asia/Ho_Chi_Minh` tại 09:00 | `OFFSET_ZONE_CONFLICT`. |
| T07 | Local time không có zone | `UNKNOWN_ZONE`. |
| T08 | Timestamp epoch bị hiểu nhầm `s`/`ms` | `INVALID_FORMAT/UNIT_MISMATCH` hoặc rule nguồn bác; không coi là hiện tại. |
| T09 | Event tương lai 1 phút so với gateway | `NEAR_FUTURE_SKEW` với ngưỡng minh họa 2 phút. |
| T10 | Event tương lai 10 phút | `FUTURE_CLOCK_SUSPECT`. |
| T11 | Ready đúng 5 phút sau gateway | `READY_ON_TIME`, vì dùng `≤`. |
| T12 | Chưa ready, as-of đúng 5 phút sau gateway | `READY_SLA_BREACH`. |
| T13 | Chưa ready, mới 3 phút từ gateway | `PENDING_READY`, không PASS/FAIL. |
| T14 | Ready trước gateway 1 phút | `CLOCK_ORDER_SUSPECT`, không dùng lag âm để kết luận tốt. |
| T15 | Event time parse đúng nhưng device clock chưa xác minh | `EVENT_TIME_UNTRUSTED`; vẫn có thể đo SLA sau gateway. |
| T16 | Event-to-ready đúng 15 phút, đồng hồ verified | `EVENT_TO_READY_ON_TIME` tại ranh giới. |
| T17 | Dữ liệu ready sau as-of nhưng hiện đã thấy timestamp đó | Tại as-of cũ vẫn **chưa ready**. |
| T18 | Hai sự kiện cùng event ID do retry, đến hai ngày khác nhau | Không đếm thành hai event logic khi đo SLA theo event; cần idempotency. |
| T19 | Nguồn không phát event nào nhưng SLA theo tỷ lệ “đúng giờ” | Tỷ lệ **không xác định** nếu mẫu số 0; báo `NO_DATA` theo kỳ vọng nguồn. |
| T20 | Đồng hồ điều chỉnh lùi trong khi một tác vụ đang chạy | Không đo thời gian xử lý cùng tiến trình bằng local wall-clock trừ nhau; dùng monotonic clock phù hợp. |

## 14. Bài tập thực hành

### Tình huống A: ba loại đồng hồ và hai SLA

Một luồng đơn hàng dùng **ready SLA 5 phút kể từ gateway**, **E2E SLA 15 phút kể từ event time** và **clock skew review 2 phút**. Mọi giờ dưới đây đều là instant biểu diễn ở `+07:00`:

| ID | Event | Gateway | Ready | Clock event |
| --- | --- | --- | --- | --- |
| A | 09:00 | 09:03 | 09:04 | VERIFIED |
| B | 09:00 | 09:14 | 09:16 | VERIFIED |
| C | 09:00 | 09:01 | 09:08 | VERIFIED |
| D | 09:11 | 09:10 | 09:12 | VERIFIED nhưng thời gian ở tương lai |
| E | 09:20 | 09:10 | 09:12 | VERIFIED nhưng thời gian ở tương lai |
| F | Không có instant đáng tin | 09:10 | 09:11 | PARSED_UNVERIFIED |
| G | 09:00 | 09:01 | NULL | VERIFIED |

**Câu hỏi:**

1. Tính `gateway-to-ready lag` và `event-to-ready lag` cho A, B, C. Phân loại cả hai SLA.
2. Phân loại D và E về clock skew. Có thể kết luận E2E đạt vì `ready - event` âm không?
3. F có thể đạt ready SLA sau gateway không? Có nên dùng F trong mẫu số event-to-ready không?
4. Với G, tại `as_of=09:04` và `as_of=09:10`, trạng thái availability khác nhau thế nào?
5. Trên A–F, tính tỷ lệ READY_ON_TIME của những dòng đã sẵn sàng có thứ tự thời gian hợp lệ và tỷ lệ E2E đúng giờ trên những dòng đủ căn cứ.
6. Nếu sự kiện A bị broker giao lại vào ngày hôm sau, tính SLA sự kiện logic như thế nào để không bị nhân mẫu số?

### Tình huống B: timezone/DST

Ứng dụng lưu dữ liệu lịch sử ở `America/New_York`. Một thiết bị gửi:

~~~text
X: 2026-11-01T01:30:00-04:00
Y: 2026-11-01T01:30:00-05:00
Z: 2026-11-01T01:30:00        (không có offset)
W: 2026-03-08T02:30:00        (không có offset)
~~~

**Câu hỏi:**

1. X và Y có cùng instant không? Chúng lệch nhau bao lâu?
2. Z và W có thể chuyển sang một instant đáng tin bằng cách tự dùng offset mặc định của máy không?
3. Nếu chỉ có `TIMESTAMPTZ` ở PostgreSQL, có còn lưu được **zone ID gốc** mà nguồn đã khai báo không?
4. Khi một báo cáo địa phương cần chia kỳ theo ngày New York, phải dùng trục thời gian nào để xác định ngày hiển thị, và tại sao?
5. Nếu thiết bị bị chỉnh đồng hồ nhanh 7 phút, có nên tăng SLA event-to-ready thêm 7 phút để toàn bộ dữ liệu được coi PASS không?

### Gợi ý đáp án

**Tình huống A**

1. A: gateway-to-ready **1 phút** đạt; E2E **4 phút** đạt. B: gateway-to-ready **2 phút** đạt; E2E **16 phút** trễ. C: gateway-to-ready **7 phút** trễ; E2E **8 phút** đạt.
2. D có `event_at` **nhanh hơn gateway 1 phút** → `NEAR_FUTURE_SKEW`. E nhanh **10 phút** → `FUTURE_CLOCK_SUSPECT`. Không lấy lag âm làm dấu hiệu đạt E2E; cần kiểm tra clock/source semantics và giữ hai trạng thái riêng.
3. F: `09:10 → 09:11` nên **READY_ON_TIME** theo gateway SLA. Nhưng event timestamp không verified nên F là **EVENT_TIME_UNTRUSTED**, không đưa vào mẫu số đo E2E.
4. G tại 09:04 mới chờ **3 phút** → `PENDING_READY`. Tại 09:10 đã **9 phút** chưa ready → `READY_SLA_BREACH`. Nếu ready thực tế đến sau đó, phải báo thời gian khôi phục mà không sửa kết quả lịch sử.
5. Trong A–F, chỉ C trễ ready SLA; **5/6 ≈ 83,33%** đạt. Với E2E, chỉ A/B/C đủ căn cứ và **2/3 ≈ 66,67%** đạt. Phải báo cả số liệu coverage và những dòng bị loại khỏi phép đo E2E.
6. Tùy SLA và hợp đồng sự kiện, dùng **khóa sự kiện logic** và thời điểm first valid ingress hoặc mốc nguồn đã xác minh, không tính một retry thành sự kiện mới; vẫn theo dõi số lần tiếp nhận vật lý và retry riêng.

**Tình huống B**

1. **Không.** X là `2026-11-01T05:30:00Z`; Y là `2026-11-01T06:30:00Z`. Hai instant cách nhau **1 giờ**.
2. **Không.** Z mơ hồ do DST overlap; W thuộc giờ địa phương không tồn tại do DST gap. Cần metadata offset/instant hoặc chính sách giải quyết được phê duyệt, không chọn mặc định theo máy chủ.
3. **Không từ riêng cột TIMESTAMPTZ.** Cột này lưu instant, hiển thị theo session; phải lưu `source_zone_id` và `event_at_raw` ở cột riêng nếu cần truy vết.
4. Giữ instant UTC để đối soát/sắp thứ tự, rồi chuyển sang `America/New_York` bằng quy tắc zone **của thời điểm đó** khi xác định ngày nghiệp vụ địa phương. Dùng cố định offset `-04:00` quanh cả năm có thể chia ngày sai.
5. **Không.** Phải xác minh và sửa nguồn clock; nếu có correction được chấp nhận thì lưu raw, offset/bất định, phiên bản và so lại. Tăng SLA không có căn cứ chỉ che lỗi, không làm timestamp thực sự chính xác.

## Ghi nhớ

- **Múi giờ (zone), offset, local time và instant là bốn khái niệm khác nhau.** Muốn đo độ trễ phải chuyển hai dấu thời gian **có thể tin cậy** về cùng instant; không so chuỗi giờ địa phương.
- **Parse đúng không đồng nghĩa đúng thời gian thực.** Lệch đồng hồ và sai semantics có thể tạo lag âm/dương giả; cần giữ trạng thái clock trust và nguồn đối chiếu.
- **DST** có giờ địa phương **mơ hồ hoặc không tồn tại**. Không tự chọn offset/giờ mới nếu chưa có thông tin hay chính sách được duyệt.
- Phải đo **gateway-to-ready SLA** riêng với **event-to-ready SLA**; nếu event time không đáng tin, phép đo sau gateway có thể vẫn có giá trị, nhưng E2E chưa thể kết luận.
- **PENDING_READY, READY_SLA_BREACH, READY_LATE, CLOCK_SKEW_SUSPECT, EVENT_TIME_UNTRUSTED và CHECK_ERROR** phải được tách biệt; không dùng `COALESCE` hay chặn lag âm để làm đẹp tỷ lệ.
- Thiết kế **as-of, watermark, late-event handling và backfill idempotent** để báo chính xác trạng thái tại từng thời điểm, không đánh dấu on-time hồi tố sau khi dữ liệu đến muộn.
- Trong `DATA_QUALITY`, timeliness cần đi cùng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất**, các chỉ số SQL/Java có mẫu số rõ, giám sát theo nguồn và xử lý bản ghi lỗi có bằng chứng.
