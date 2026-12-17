# Kiểm tra thời điểm phát sinh, thời điểm tiếp nhận và thứ tự sự kiện

> **Điểm quan trọng nhất:** Trong product analytics, **lúc người dùng làm một việc** và **lúc pipeline nhận được thông điệp mô tả việc đó** không nhất thiết trùng nhau. Một sự kiện đến collector muộn không có nghĩa hành vi xảy ra muộn; một booking confirmation được nhận trước checkout event cũng chưa chứng minh người dùng bỏ qua checkout. Phải kiểm tra **nguồn đồng hồ, identity, retry, thứ tự và cửa sổ dữ liệu** trước khi dùng event log để tính funnel, conversion, retention hoặc kết luận từ A/B test.

Bài thuộc chương **Theo dõi sự kiện sản phẩm**, module **DATA_ANALYTICS**. Hoạt động phân tích trong module chuyển câu hỏi kinh doanh thành kế hoạch dữ liệu, sử dụng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Để khuyến nghị đáng tin, pipeline phải phân biệt **thời gian của hành vi** với **thời gian sự kiện trở nên sẵn có cho hệ thống**.

**Mục tiêu học tập:** Bạn sẽ biết cách:

1. Phân biệt `occurred_at`, `received_at`, `ingested_at`, `processed_at` và `business_effective_at`.
2. Chuẩn hóa timezone/UTC, phát hiện lệch đồng hồ và timestamp mơ hồ.
3. Chẩn đoán retry trùng, late arrival, out-of-order delivery, sai thứ tự nghiệp vụ và event mất hẳn.
4. Xây logic canonical events và funnel mà không lấy thứ tự collector làm thứ tự hành vi một cách máy móc.
5. Đọc một bộ dữ liệu có **13 receipt, 12 event logic và 3 session**, gồm một retry, một đảo thứ tự nhận, một lag âm và một sự kiện trễ ba phút.
6. Giải thích **event-time windows, processing-time snapshots, watermark, allowed lateness** và vì sao KPI lịch sử có thể được cập nhật.
7. Viết Python/pandas, R và SQL đối soát; đưa kết quả vào checklist giám sát và khuyến nghị vận hành.

**Lưu ý:** Mọi số liệu, mã người dùng và giờ trong bài là **dữ liệu giả định phục vụ học tập**. Không đại diện cho hệ thống sản phẩm thực tế. Mã ví dụ không thay thế kiểm thử trên engine/timestamp contract của ứng dụng.

## 1. Một bất thường của funnel chưa chắc là bất thường hành vi

Giả sử ứng dụng cho thuê theo dõi quy trình:

```mermaid
flowchart LR
    A["screen_open"] --> B["listing_view"]
    B --> C["checkout_start"]
    C --> D["booking_confirmed"]
```

Đội sản phẩm hỏi:

> “Vì sao log báo booking đã xác nhận trước khi nhận được event bắt đầu checkout? Có phải màn hình bị bỏ qua hoặc instrumentation sai không?”

Có ít nhất bốn trật tự khác nhau cần phân biệt:

- **Thứ tự hành động xảy ra tại nguồn**: người dùng mở, xem, bắt đầu checkout; backend xác nhận booking.
- **Thứ tự thông điệp tới collector**: phụ thuộc mạng, hàng đợi và retry.
- **Thứ tự job ghi vào warehouse**: phụ thuộc batching, partition, reprocessing và scheduled loads.
- **Thứ tự nghiệp vụ có thẩm quyền**: request/response/transaction commit, khóa `checkout_id` và `booking_id`.

Chỉ khi biết **câu hỏi cần trả lời thuộc trật tự nào** mới chọn được timestamp và cách sắp xếp.

Ví dụ, đo trải nghiệm người dùng cần quan hệ hành vi; đo SLA collector cần thời gian nhận; tính số booking thật có thể cần thời gian commit từ backend ledger.

## 2. Năm loại thời điểm cần có ngữ nghĩa riêng

| Trường | Ghi khi nào? | Được dùng để làm gì? | Rủi ro |
|---|---|---|---|
| `occurred_at` / `event_time` | Nguồn phát nhận thấy hành động diễn ra | Funnel, cohort, nhóm theo ngày hành vi | Client clock sai, buffering, event bị phát sau hành động |
| `received_at` | Collector/API nhận thông điệp | Đo network/transport lag, snapshot as-of | Không nhất thiết đúng thời gian hành vi |
| `ingested_at` | Raw store/broker nhận hoặc persist | SLA ingestion, backlog, replay | Có thể được ghi lại khi re-ingest |
| `processed_at` | Job ETL/stream xử lý | Data freshness, batch delay, audit | Phụ thuộc lịch job, không phải hành vi |
| `business_effective_at` | Nghiệp vụ ghi thời gian trạng thái có hiệu lực | Ledger booking, thanh toán, trạng thái được xác nhận | Có thể khác thời gian client nhấn nút |

Một hành động xảy ra **09:00:20**, collector nhận **09:00:50**, landing lưu **09:00:53**, job xử lý **09:01:30**:

\[
\begin{aligned}
occurred\_at&=09{:}00{:}20,\\
received\_at&=09{:}00{:}50,\\
ingested\_at&=09{:}00{:}53,\\
processed\_at&=09{:}01{:}30.
\end{aligned}
\]

Theo ví dụ, độ trễ từ event tới collector bằng **30 giây**, collector tới landing **3 giây**, landing tới xử lý **37 giây**. Không được gọi toàn bộ **70 giây** là network lag: đó là thời gian event→processing.

### 2.1. Không áp dụng bất biến thời gian mù quáng

Một pipeline bình thường **kỳ vọng**:

\[
occurred\_at\le received\_at\le ingested\_at\le processed\_at.
\]

Tuy nhiên, đây **không phải định luật** nếu đồng hồ thiết bị chạy trước, hai máy chủ lệch giờ hoặc trường được định nghĩa khác. Cần **flag và điều tra** khi thấy thứ tự ngược, thay vì tự sửa dữ liệu gốc.

### 2.2. Client và server không có độ tin cậy giống nhau

`screen_open`, `listing_view`, `checkout_start` thường do SDK trên thiết bị tạo nên `occurred_at` có thể sai. `booking_confirmed` nên bắt nguồn từ backend có trạng thái commit, nhưng vẫn có thể đến collector muộn.

Muốn biết liệu booking thực sự được tạo sau checkout, nên kiểm tra **`checkout_id`, `booking_id`, trace và state transition**, không chỉ lấy hai timestamp từ các đồng hồ khác nhau rồi tuyên bố quan hệ nhân quả.

## 3. Event contract để có thể kiểm toán theo thời gian

Một schema tối thiểu:

| Nhóm dữ liệu | Trường | Điều kiện kiểm tra |
|---|---|---|
| Receipt | `receipt_id`, `ingestion_offset` | Mỗi lần nhận một giá trị duy nhất; có thứ tự xác định trong đúng stream |
| Logical event | `event_id` | Ổn định qua retry; mỗi hành động mới có ID mới |
| Identity | `user_id`, `session_id` | Có quy tắc ghép guest/login, session reset, multi-device |
| Business keys | `checkout_id`, `booking_id` | Liên hệ client events với transaction backend |
| Event semantics | `event_name`, `schema_version`, `source` | Định nghĩa phát event và phiên bản |
| Clocks | `occurred_at`, `received_at`, `ingested_at` | ISO 8601 + offset hoặc UTC; thống nhất precision |
| Sequence | `client_sequence`, `server_version` | Có phạm vi tăng dần rõ, không suy thứ tự toàn hệ thống |
| Delivery | `attempt_no`, `batch_id`, `retry_reason` | Phân biệt hành động mới với gửi lại |
| Provenance | `app_version`, `platform` | Điều tra skew/lag theo nhóm phiên bản |

Ví dụ minh họa hợp lệ:

```json
{
  "event_id": "e03",
  "receipt_id": "r03",
  "event_name": "checkout_start",
  "user_id": "u01",
  "session_id": "s01",
  "checkout_id": "checkout-01",
  "occurred_at": "2026-12-01T09:00:20+07:00",
  "received_at": "2026-12-01T09:00:50+07:00",
  "source": "client",
  "schema_version": 1
}
```

**Ba grain khác nhau:**

- **Raw receipt:** một hàng cho mỗi lần collector nhận; retry có thể lặp `event_id`.
- **Canonical event:** một hàng cho mỗi **event logic** sau xử lý trùng có kiểm soát.
- **Funnel analysis:** một hàng cho một **user/session/checkout attempt** theo định nghĩa metric, có thể tổng hợp nhiều event logic.

Số receipt **không** được coi mặc định là số hành động của user.

### 3.1. Tránh nhầm thứ tự sequence với thứ tự toàn cục

- `client_sequence=10,11,12` chỉ có nghĩa tăng trong phạm vi client/session mà SDK cam kết.
- Kafka offset tăng trong **một partition**, không chứng minh event ở hai partition khác nhau có quan hệ trước/sau.
- Hai tab hoặc hai thiết bị có thể phát sinh hành vi song song mà không có một thứ tự tuyến tính thực sự.
- Tạo `ORDER BY timestamp,event_id` sẽ cho thứ tự **ổn định về kỹ thuật**, không tự chứng minh thứ tự nghiệp vụ khi timestamp bằng nhau hoặc clock lệch.

## 4. Bộ log chính: 13 lần nhận, 12 sự kiện logic

Tất cả giờ trong bảng thuộc **01/12/2026, UTC+07:00**. Hiển thị `HH:mm:ss` để dễ đọc; khi lưu cần timestamp đầy đủ có offset.

Bốn bước funnel giả định gồm `screen_open`, `listing_view`, `checkout_start`, `booking_confirmed` với rank nghiệp vụ lần lượt 1–4.

| Receipt | Event ID | Session | Event | Source | Occurred | Received | Lag (s) |
|---|---|---|---|---|---|---|---:|
| r01 | e01 | s01 | screen_open | client | 09:00:00 | 09:00:02 | +2 |
| r02 | e02 | s01 | listing_view | client | 09:00:05 | 09:00:12 | +7 |
| r03 | **e03** | s01 | checkout_start | client | 09:00:20 | 09:00:50 | +30 |
| r04 | e04 | s01 | booking_confirmed | server | 09:00:35 | 09:00:38 | +3 |
| r05 | **e03** | s01 | checkout_start (**retry**) | client | 09:00:20 | 09:00:55 | +35 |
| r06 | e05 | s02 | screen_open | client | 09:02:00 | 09:02:01 | +1 |
| r07 | e06 | s02 | listing_view | client | 09:02:15 | 09:02:18 | +3 |
| r08 | e07 | s02 | checkout_start | client | 09:02:40 | 09:03:00 | +20 |
| r09 | e08 | s02 | booking_confirmed | server | 09:03:10 | 09:03:11 | +1 |
| r10 | e09 | s03 | screen_open | client | 09:05:00 | 09:05:01 | +1 |
| r11 | e10 | s03 | listing_view | client | 09:05:20 | 09:05:21 | +1 |
| r12 | **e11** | s03 | checkout_start | client | **09:05:50** | **09:05:47** | **−3** |
| r13 | **e12** | s03 | booking_confirmed | server | **09:06:00** | **09:09:00** | **+180** |

### 4.1. Nhận diện ba loại bất thường

**(1) Retry trùng:** `r03` và `r05` có cùng `event_id=e03`. Nếu payload nghiệp vụ nhất quán, đây là **một hành động checkout_start được nhận hai lần**. Raw giữ cả hai; canonical chỉ giữ một.

**(2) Đến sai thứ tự:** `e04` (booking confirmed) đến collector **09:00:38**, trong khi `e03` (checkout start) đến **09:00:50**. Theo `occurred_at`, checkout lúc **09:00:20** trước booking lúc **09:00:35**. Đảo thứ tự **receipt** không đồng nghĩa đảo thứ tự **hành động**.

**(3) Clock skew và late arrival:** `e11` có `received_at - occurred_at = -3` giây; `e12` có lag **180 giây**.

### 4.2. Số liệu đối soát

| Kiểm tra | Giá trị |
|---|---:|
| Raw receipts (`receipt_id`) | **13** |
| Logical events (`event_id` duy nhất) | **12** |
| Bản ghi retry cần dedup | **1** |
| Session duy nhất | **3** |
| Canonical `screen_open` | **3** |
| Canonical `listing_view` | **3** |
| Canonical `checkout_start` | **3** |
| Canonical `booking_confirmed` | **3** |
| Canonical events có lag âm | **1**: e11 |
| Canonical events có lag >60 giây | **1**: e12 |
| Session đảo rank khi sort theo receipt time | **1**: s01 |
| Session có chuỗi occurrence [1,2,3,4] theo bảng | **3**, trước khi xác minh clock/business links |

Độ trễ được tính **sau khi chuyển timestamp về cùng hệ thời gian**:

\[
lag_i=received\_at_i-occurred\_at_i.
\]

Ví dụ:

\[
lag(e03)=30s,\quad lag(e11)=-3s,\quad lag(e12)=180s.
\]

Sau dedup còn 12 lag `[-3,1,1,1,1,2,3,3,7,20,30,180]`, nên trung vị:

\[
median(lag)=\frac{2+3}{2}=\boxed{2{,}5\text{ giây}}.
\]

Median nhỏ **không** chứng minh hệ thống tốt: vẫn có một sự kiện đến trễ 180 giây và một lag âm. Trong production nên theo dõi p50/p95/p99 và phần trăm trễ vượt SLA **theo nguồn/app version**.

## 5. Out-of-order delivery: hai thứ tự của cùng session

Session `s01` **theo thời điểm phát sinh**:

```text
09:00:00  e01  screen_open
09:00:05  e02  listing_view
09:00:20  e03  checkout_start
09:00:35  e04  booking_confirmed
```

Session `s01` **theo thời điểm collector nhận**:

```text
09:00:02  e01  screen_open
09:00:12  e02  listing_view
09:00:38  e04  booking_confirmed
09:00:50  e03  checkout_start
09:00:55  e03  checkout_start  [retry]
```

Nếu funnel yêu cầu `stage_rank` tăng 1→2→3→4 mà dữ liệu được xếp theo `received_at`, session `s01` có trình tự `1,2,4,3` sau dedup: rank giảm **một lần**.

### 5.1. Cách xác minh thứ tự đáng tin

1. Xác minh `event_id`, `session_id`, `checkout_id`, `booking_id` có join đúng không.
2. Xác minh **nguồn timestamp**: click từ client; booking commit từ server.
3. So `occurred_at` và `received_at`, tính lag và phát hiện clock skew.
4. Nếu có sequence monotonic **trong cùng phạm vi** (client/session/transaction), dùng nó kiểm chứng.
5. Với hai nguồn độc lập, ưu tiên quan hệ **request → transaction → response**, không chỉ so giờ.
6. Nếu không thể xác định order, ghi **ambiguous**, không phát sinh event giả để “sửa” funnel.

Không nên lấy `MAX(received_at)` làm thời gian xảy ra business transition, hoặc tự đổi timestamp của `checkout_start` thành thời điểm nhận booking.

### 5.2. Khi nào xảy ra *partial order*?

Hai click ở hai tab độc lập có thể không có quan hệ thứ tự có ý nghĩa, dù máy gán timestamp khác nhau vài mili-giây. Ngược lại, một `booking_confirmed` đã commit và callback client hiển thị thành công có thể có quan hệ **happens-before** theo request/response.

Cần phân biệt **thứ tự sắp xếp để hiển thị** với **thứ tự nhân quả**. Sắp xếp theo `event_id` khi timestamp bằng nhau là tie-breaker ổn định, **không** chứng minh event có ID thấp xảy ra trước.

## 6. Vì sao event đến muộn, trùng hoặc có lag âm?

| Cơ chế | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thiết bị offline, lưu queue | `occurred_at` sớm, `received_at` muộn, batch phát nhiều event | Giữ original time, đo offline/queue lag |
| HTTP timeout + retry | Nhiều `receipt_id` cùng `event_id` | Idempotency/dedup canonical, giữ raw |
| Client clock chạy trước | `lag_seconds < 0` | Flag clock quality, đối soát NTP/server |
| Timestamp không có offset | Khác giờ/ngày giữa nguồn | Parse timezone explicit, kiểm tra DST |
| Hàng đợi partition khác nhau | Event sau đến trước | So partition/offset, business links |
| Backend xử lý lại DLQ | Receipt mới rất muộn | Backfill, audit replay, tránh đếm lại |
| Epoch milliseconds bị đọc thành seconds | Thời gian xa bất thường | Kiểm tra unit và schema version |
| Source clock lệch | `processed_at < ingested_at` | Kiểm tra semantics và đồng bộ clocks |
| Timestamp tròn đến giây | Nhiều event cùng `occurred_at` | Sequence, trace, không suy order tùy ý |

**Không tự ép lag âm về 0 ở tầng raw.** Nếu muốn có metric SLA không âm, phải đặt tên riêng, ghi rõ policy và vẫn giữ `raw_lag_seconds` để điều tra.

### 6.1. Chuẩn hóa UTC nhưng không xóa ngữ cảnh địa phương

`2026-12-01T09:00:20+07:00` và `2026-12-01T02:00:20Z` chỉ cùng **một instant**. Khi tính lag, parse offset rồi so trên UTC. Khi tính KPI “hành động xảy ra ngày nào ở Việt Nam”, đổi `occurred_at` sang `Asia/Ho_Chi_Minh` trước khi lấy ngày.

Nếu toàn công ty có nhiều timezone, cần **business_timezone** theo quy định kỳ đo; không lấy timezone trình duyệt của người xem dashboard làm định nghĩa ngày thống kê.

## 7. Đến muộn làm thay đổi cùng một KPI theo snapshot

Xét cửa sổ event time **[09:00:00, 09:07:00)** ngày 01/12/2026, UTC+07.

| Booking event | Occurred | Received | Thuộc cửa sổ event time? | Có tại snapshot 09:07? |
|---|---|---|---|---|
| e04 / s01 | 09:00:35 | 09:00:38 | Có | Có |
| e08 / s02 | 09:03:10 | 09:03:11 | Có | Có |
| e12 / s03 | **09:06:00** | **09:09:00** | Có | **Không** |

Ba `screen_open` đã tới collector trước 09:07, nên trong **bộ ví dụ** có ba session entry được biết ở cả hai snapshot.

- **As of 09:07:** collector đã thấy **11 canonical events**, **2 booking_confirmed**.
- **As of 09:10:** đã thấy **12 canonical events**, **3 booking_confirmed**.

Nếu định nghĩa KPI mô tả tạm thời là “số session đã biết có booking event trong cửa sổ / 3 session vào funnel”:

\[
rate_{\mathrm{09:07}}=\frac23=\boxed{66{,}67\%},
\]

\[
rate_{\mathrm{09:10}}=\frac33=\boxed{100\%}.
\]

Đây **không phải tỷ lệ chuyển đổi chung của ứng dụng**, mà chỉ là trạng thái biết được trên ba session giả định. Một kết luận “session s03 không chuyển đổi” tại 09:07 là **chưa đủ dữ liệu**, không phải bằng chứng vĩnh viễn s03 không booking.

### 7.1. Qua nửa đêm: nhận ngày D+1 không đổi ngày hành vi D

Ví dụ độc lập:

```text
occurred_at = 2026-12-01T23:59:58+07:00
received_at = 2026-12-02T00:00:10+07:00
lag = 12 giây
```

Nếu tính “sự kiện **xảy ra** ngày 01/12”, nó thuộc **01/12**. Nếu KPI là “message **collector nhận** ngày 02/12”, nó thuộc **02/12**.

Hai định nghĩa có thể cùng hợp lệ **cho hai câu hỏi khác nhau**, nhưng không được tráo nhãn. Dashboard nên lưu/hiển thị `window_basis=event_time` và `as_of_received_at` hoặc snapshot version.

### 7.2. Đừng quên outcome maturity

Nếu KPI là booking trong **7 ngày sau assignment**, user được gán 2 ngày trước cutoff **chưa đủ cửa sổ**; đó là vấn đề maturity khác với event log tới trễ. Một KPI đúng cần đồng thời kiểm tra:

- Cửa sổ **hành vi** đã hoàn tất chưa?
- Các sự kiện thuộc cửa sổ ấy đã **đến và được xử lý đủ** chưa?

Không tự cho người chưa đủ kỳ giá trị converted=0 để lấp denominator.

## 8. Event-time windows, watermark và late-event policy

Trong streaming analytics, **watermark** biểu thị tiến độ event time theo giả định/cấu hình của hệ thống. Một công thức minh họa:

\[
W=\max(\text{event time đáng tin đã quan sát})
-\text{độ trễ dự phòng}.
\]

Nếu max event time là **10:06** và policy dự phòng **2 phút**, watermark minh họa là **10:04**. Một event `occurred_at=10:02` đến sau khi watermark đã vượt 10:04 có thể bị đánh dấu **late đối với window**, tùy engine và quy tắc cụ thể.

**Không coi công thức trên là hành vi mặc định của mọi stream engine.** Watermark có thể được xác định theo partition, nguồn, độ nhàn rỗi và cách kết hợp stream. Event time sai xa trong tương lai có thể gây watermark nhảy bất thường nếu không có kiểm soát clock.

### 8.1. Late arrival và watermark lateness khác nhau

- `received_at - occurred_at` đo **độ lệch timestamp event→collector** (phụ thuộc clocks).
- `ingested_at - received_at` đo **độ trễ collector→landing**.
- `processed_at - ingested_at` đo **độ trễ job**.
- **Watermark lateness** đo event tới khi tiến độ event time/window đã qua điểm chốt.
- **Maturity** đo thời gian cần để **outcome có cơ hội xảy ra đầy đủ**.

Lag 180 giây của `e12` vượt ngưỡng 120 giây đơn giản; việc event có bị drop **không thể quyết định chỉ từ 180 giây** mà phải xem watermark, cửa sổ và allowed lateness của hệ thống.

### 8.2. Chính sách xử lý late event

| Policy | Ưu điểm | Rủi ro |
|---|---|---|
| Drop sau cutoff | KPI nhanh, ít update | Mất hành vi thật, tạo bias nếu nhóm nào cũng trễ khác nhau |
| Grace period / allowed lateness | Thu thêm event muộn | KPI provisional lâu hơn; xử lý retraction/update |
| Late side output + batch backfill | Kiểm toán được và có thể sửa lịch sử | Chi phí và quản trị snapshot/version |
| Cập nhật window đã phát | Tính đúng event-time theo dữ liệu tới sau | Dashboard/cache/downstream phải thay số cũ, tránh cộng hai lần |
| Chốt final sau reconciliation backend | Phù hợp giao dịch quan trọng | Trễ báo cáo, cần giải thích provisional/final |

Không nên “finalize” mọi dữ liệu ngay khi job đầu tiên chạy xong nếu có late events có ý nghĩa. Nhưng cũng không thể chờ vô hạn: phải định nghĩa SLA, tỷ lệ dữ liệu mất chấp nhận được và backfill policy theo mục tiêu nghiệp vụ.

## 9. Dedup đúng: retry không phải hành động lặp

Với `e03`:

```text
r03: event_id=e03, checkout_start, received 09:00:50
r05: event_id=e03, checkout_start, received 09:00:55
```

**Nếu cùng payload logic**, chỉ một canonical `checkout_start`. Nhưng một người thật sự **thử checkout hai lần** phải có hai `event_id` khác nhau dù event_name và session giống nhau.

Policy đơn giản minh họa:

1. Giữ toàn bộ **raw receipts**, không xóa event gốc.
2. Nhóm theo `event_id` trong namespace nguồn/schema phù hợp.
3. So các bản ghi retry có cùng `event_name`, `occurred_at`, identity và payload quan trọng; ghi cờ nếu **không khớp**.
4. Giữ receipt đến sớm nhất với tie-breaker bất biến cho canonical **nếu** contract xác nhận retry không sửa nội dung.
5. Nếu có **event correction**, cần version/state transition/`supersedes_event_id` thay vì mù quáng giữ bản sớm nhất mãi.
6. Mọi metric phải công bố đang tính **raw receipts**, **unique events** hay **unique users/sessions**.

**Exactly-once effect** trong kết quả thường đạt nhờ idempotent keys và transaction semantics xuyên các tầng; không tự suy “không thể trùng” từ việc dùng message queue.

## 10. Xác minh funnel bằng clock và business keys

### 10.1. Funnel phải định nghĩa đơn vị và thời hạn

Một ordered funnel tối thiểu cần:

- **Entry:** first `screen_open` của session hay first `checkout_start`?
- **Grain:** user, session hay checkout attempt?
- **Step sequence:** bắt buộc đủ 4 bước, có cho phép lặp `listing_view` không?
- **Time bound:** 30 phút của session, 24 giờ sau checkout hoặc 7 ngày của user?
- **Linkage:** booking nào thuộc checkout nào?
- **Clock policy:** nguồn thời gian ưu tiên, tolerance khi client skew, xử lý ties.
- **Late policy:** có backfill session đã tạm coi incomplete không?

Trong bộ dữ liệu giả định, cả ba session có bốn bước theo `occurred_at`. Sau dedup, mỗi step có **3 canonical events**. Nhưng **không kết luận hệ thống thật có conversion 100%** từ ba session minh họa. Nếu `checkout_id` không cùng chuỗi, timestamp không thay thế được bằng chứng liên kết.

### 10.2. Không “sửa” bằng cách thêm event chưa từng tồn tại

Nếu backend có booking commit mà client không phát `checkout_start`, **không nên tự tạo synthetic checkout_start** trong raw tracking. Có thể xây **derived status** từ ledger cho nhu cầu nghiệp vụ, nhưng phải gắn nhãn suy diễn và ghi rõ nguồn. Nếu không, funnel trông đẹp hơn thực tế trong khi lỗi instrumentation vẫn tồn tại.

### 10.3. Cờ chất lượng nên có

```text
duplicate_event_id
negative_lag
excessive_lag
out_of_order_receipt
event_time_order_untrusted
missing_business_link
missing_step
late_after_watermark
clock_source
as_of_received_at
data_completeness = provisional | final | restated
```

Một event có thể **vừa** là late **vừa** thuộc một transaction hợp lệ. Đừng ép mọi bất thường thành nhãn duy nhất “bad event”.

## 11. Python: dựng dữ liệu và parse timezone-aware

Đoạn Python sử dụng `pandas` và `NumPy`; dữ liệu được khai báo trong mã, không đọc file. Số liệu đúng theo bảng 13 receipt.

```python
import pandas as pd
import numpy as np

rows = [
    ("r01","e01","u01","s01","screen_open","client",
     "09:00:00","09:00:02"),
    ("r02","e02","u01","s01","listing_view","client",
     "09:00:05","09:00:12"),
    ("r03","e03","u01","s01","checkout_start","client",
     "09:00:20","09:00:50"),
    ("r04","e04","u01","s01","booking_confirmed","server",
     "09:00:35","09:00:38"),
    ("r05","e03","u01","s01","checkout_start","client",
     "09:00:20","09:00:55"),
    ("r06","e05","u02","s02","screen_open","client",
     "09:02:00","09:02:01"),
    ("r07","e06","u02","s02","listing_view","client",
     "09:02:15","09:02:18"),
    ("r08","e07","u02","s02","checkout_start","client",
     "09:02:40","09:03:00"),
    ("r09","e08","u02","s02","booking_confirmed","server",
     "09:03:10","09:03:11"),
    ("r10","e09","u03","s03","screen_open","client",
     "09:05:00","09:05:01"),
    ("r11","e10","u03","s03","listing_view","client",
     "09:05:20","09:05:21"),
    ("r12","e11","u03","s03","checkout_start","client",
     "09:05:50","09:05:47"),
    ("r13","e12","u03","s03","booking_confirmed","server",
     "09:06:00","09:09:00"),
]
columns = [
    "receipt_id","event_id","user_id","session_id",
    "event_name","source","occurred_clock","received_clock"
]
raw = pd.DataFrame(rows, columns=columns)

# Parse timestamp có offset. UTC bảo đảm trừ hai instant đúng.
for timestamp_col, clock_col in [
    ("occurred_at", "occurred_clock"),
    ("received_at", "received_clock"),
]:
    raw[timestamp_col] = pd.to_datetime(
        "2026-12-01T" + raw[clock_col] + "+07:00",
        utc=True, errors="raise"
    )

assert len(raw) == 13
assert raw["receipt_id"].is_unique
assert raw["event_id"].nunique() == 12
assert raw["session_id"].nunique() == 3
assert raw["occurred_at"].notna().all()
assert raw["received_at"].notna().all()
print("Receipts:", len(raw),
      "Events:", raw["event_id"].nunique())
```

**Vì sao `utc=True`?** Chuỗi có offset +07; pandas chuyển về instant UTC trước khi tính hiệu. Không loại bỏ offset rồi gắn UTC giả, vì điều đó sẽ gây sai lệch 7 giờ.

### 11.1. Xác nhận retry trước khi tính metrics

```python
retries = raw.loc[
    raw.duplicated("event_id", keep="first")
]
assert len(retries) == 1
assert retries.iloc[0]["receipt_id"] == "r05"

# Nếu payload retry không nhất quán, cần điều tra/versioning.
canonical = (
    raw.sort_values(["received_at", "receipt_id"])
       .drop_duplicates("event_id", keep="first")
       .copy()
)
assert len(canonical) == 12
assert canonical["event_id"].is_unique
```

Đoạn này chọn **receipt sớm nhất** theo event_id — là contract minh họa, không phải quy tắc chung cho mọi correction event.

## 12. Python: lag, thứ tự và snapshot as-of

### 12.1. Lag sau dedup

```python
canonical["lag_seconds"] = (
    canonical["received_at"] - canonical["occurred_at"]
).dt.total_seconds()
canonical["negative_lag"] = canonical["lag_seconds"] < 0
canonical["over_60s"] = canonical["lag_seconds"] > 60

by_id = canonical.set_index("event_id")["lag_seconds"]
assert np.isclose(by_id.loc["e03"], 30)
assert np.isclose(by_id.loc["e11"], -3)
assert np.isclose(by_id.loc["e12"], 180)
assert int(canonical["negative_lag"].sum()) == 1
assert int(canonical["over_60s"].sum()) == 1
assert np.isclose(canonical["lag_seconds"].median(), 2.5)

print("Median lag:", canonical["lag_seconds"].median())
print("Negative lag IDs:",
      canonical.loc[canonical["negative_lag"], "event_id"].tolist())
```

### 12.2. Phát hiện receipt-order inversion

```python
rank = {
    "screen_open": 1,
    "listing_view": 2,
    "checkout_start": 3,
    "booking_confirmed": 4,
}
canonical["stage_rank"] = canonical["event_name"].map(rank)
assert canonical["stage_rank"].notna().all()

by_receipt = canonical.sort_values(
    ["session_id", "received_at", "receipt_id"]
)
inversions = {
    session: int(np.sum(
        np.diff(part["stage_rank"].to_numpy()) < 0
    ))
    for session, part in by_receipt.groupby("session_id")
}
assert inversions == {"s01": 1, "s02": 0, "s03": 0}

by_occurred = canonical.sort_values(
    ["session_id", "occurred_at", "event_id"]
)
for session, part in by_occurred.groupby("session_id"):
    assert part["stage_rank"].tolist() == [1, 2, 3, 4]

print("Receipt-order inversions:", inversions)
```

**Lưu ý:** `stage_rank` không phải network sequence. Nó là thứ tự **flow lý tưởng đã giả định**. Với flow có bước lặp, nhánh tùy chọn hoặc song song, chỉ số inversion cần sửa theo state machine/contract của sản phẩm.

### 12.3. KPI as-of hai thời điểm

```python
early_cutoff = pd.Timestamp(
    "2026-12-01T09:07:00+07:00"
).tz_convert("UTC")
late_cutoff = pd.Timestamp(
    "2026-12-01T09:10:00+07:00"
).tz_convert("UTC")

def snapshot(cutoff):
    # Chỉ dùng thông điệp collector đã NHẬN tại cutoff.
    seen = raw.loc[raw["received_at"] <= cutoff]
    seen = (
        seen.sort_values(["received_at", "receipt_id"])
            .drop_duplicates("event_id", keep="first")
    )
    sessions = seen.loc[
        seen["event_name"] == "screen_open",
        "session_id"
    ].nunique()
    confirmed = seen.loc[
        seen["event_name"] == "booking_confirmed",
        "session_id"
    ].nunique()
    return len(seen), int(sessions), int(confirmed)

early = snapshot(early_cutoff)
late = snapshot(late_cutoff)

assert early == (11, 3, 2)
assert late == (12, 3, 3)

print("As of 09:07:", early, "ratio:", early[2] / early[1])
print("As of 09:10:", late, "ratio:", late[2] / late[1])
```

Tạo snapshot từ **raw đã biết tại cutoff**, rồi mới dedup; nếu ngược lại chọn một receipt đến tương lai để đại diện cho event, kết quả mô phỏng “lúc đó hệ thống biết gì” có thể sai.

## 13. R: phép đối soát tương tự trên cùng bộ số

R base có thể parse giờ địa phương trong ví dụ, sau đó dùng `difftime()` để tính lag theo instant. Khi dùng với log đa quốc gia/offset biến đổi, phải dùng parser ISO8601 thích hợp đã được kiểm tra.

```r
raw <- data.frame(
  receipt_id = sprintf("r%02d", 1:13),
  event_id = c(
    "e01","e02","e03","e04","e03","e05","e06",
    "e07","e08","e09","e10","e11","e12"
  ),
  session_id = c(rep("s01", 5), rep("s02", 4), rep("s03", 4)),
  event_name = c(
    "screen_open","listing_view","checkout_start",
    "booking_confirmed","checkout_start",
    "screen_open","listing_view","checkout_start",
    "booking_confirmed","screen_open","listing_view",
    "checkout_start","booking_confirmed"
  ),
  occurred_clock = c(
    "09:00:00","09:00:05","09:00:20","09:00:35","09:00:20",
    "09:02:00","09:02:15","09:02:40","09:03:10",
    "09:05:00","09:05:20","09:05:50","09:06:00"
  ),
  received_clock = c(
    "09:00:02","09:00:12","09:00:50","09:00:38","09:00:55",
    "09:02:01","09:02:18","09:03:00","09:03:11",
    "09:05:01","09:05:21","09:05:47","09:09:00"
  ),
  stringsAsFactors = FALSE
)

parse_time <- function(clock) {
  as.POSIXct(
    paste("2026-12-01", clock),
    format = "%Y-%m-%d %H:%M:%S",
    tz = "Asia/Ho_Chi_Minh"
  )
}
raw$occurred_at <- parse_time(raw$occurred_clock)
raw$received_at <- parse_time(raw$received_clock)

stopifnot(
  nrow(raw) == 13L,
  !anyDuplicated(raw$receipt_id),
  length(unique(raw$event_id)) == 12L,
  length(unique(raw$session_id)) == 3L,
  all(!is.na(raw$received_at)),
  all(!is.na(raw$occurred_at))
)

# Canonical = receipt sớm nhất per event_id.
canonical <- raw[order(raw$received_at, raw$receipt_id), ]
canonical <- canonical[
  !duplicated(canonical$event_id), , drop = FALSE
]
canonical$lag_seconds <- as.numeric(difftime(
  canonical$received_at, canonical$occurred_at, units = "secs"
))

stopifnot(
  nrow(canonical) == 12L,
  sum(canonical$lag_seconds < 0) == 1L,
  sum(canonical$lag_seconds > 60) == 1L,
  isTRUE(all.equal(median(canonical$lag_seconds), 2.5)),
  canonical$lag_seconds[canonical$event_id == "e11"] == -3,
  canonical$lag_seconds[canonical$event_id == "e12"] == 180
)

stage <- c(
  screen_open = 1L, listing_view = 2L,
  checkout_start = 3L, booking_confirmed = 4L
)
canonical$rank <- unname(stage[canonical$event_name])
ordered <- canonical[order(
  canonical$session_id, canonical$received_at,
  canonical$receipt_id
), ]
pieces <- split(ordered, ordered$session_id)
inv <- vapply(
  pieces, function(x) sum(diff(x$rank) < 0), integer(1)
)
stopifnot(
  identical(as.integer(inv[c("s01","s02","s03")]),
            c(1L, 0L, 0L))
)

snapshot <- function(clock) {
  cutoff <- as.POSIXct(
    paste("2026-12-01", clock),
    format = "%Y-%m-%d %H:%M:%S",
    tz = "Asia/Ho_Chi_Minh"
  )
  part <- raw[raw$received_at <= cutoff, ]
  part <- part[order(part$received_at, part$receipt_id), ]
  part <- part[!duplicated(part$event_id), ]
  c(
    events = nrow(part),
    entries = length(unique(
      part$session_id[part$event_name == "screen_open"]
    )),
    confirmed = length(unique(
      part$session_id[part$event_name == "booking_confirmed"]
    ))
  )
}
early <- snapshot("09:07:00")
late <- snapshot("09:10:00")
stopifnot(
  identical(unname(as.integer(early)), c(11L,3L,2L)),
  identical(unname(as.integer(late)), c(12L,3L,3L))
)

print(inv)
print(early)
print(late)
```

**Cách đọc:** Đây là **kiểm tra dữ liệu dựng**, không phải kiểm định giả thuyết thống kê hoặc xác nhận chất lượng một pipeline thật. Với schema khác phải xác định lại source/tz và grain trước khi dùng mã.

## 14. SQL: ba truy vấn đối soát khái niệm

Cú pháp `TIMESTAMPDIFF`, `EXTRACT(EPOCH FROM ...)` và kiểu timestamp khác nhau giữa PostgreSQL, BigQuery, Snowflake và các engine khác. Các khung dưới giả định cột timestamp đã **typed và chuẩn hóa**, không cố gắn một hàm tính giây dùng được cho mọi dialect.

### 14.1. Canonical event và retry count

```sql
WITH ranked AS (
  SELECT
    r.*,
    ROW_NUMBER() OVER (
      PARTITION BY event_id
      ORDER BY received_at, ingestion_record_id
    ) AS rn
  FROM raw_product_events AS r
)
SELECT
  COUNT(*) AS raw_receipts,
  COUNT(DISTINCT event_id) AS distinct_events,
  SUM(CASE WHEN rn > 1 THEN 1 ELSE 0 END) AS retry_records
FROM ranked;
```

Kết quả minh họa: **13 receipts, 12 unique events, 1 retry**. `ingestion_record_id` phải là ID receipt ổn định và không null. Nếu payload cùng event_id khác nội dung, cần **phân loại correction/conflict**, không lặng lẽ lấy bản đầu.

### 14.2. Inversion theo receipt, sau dedup

```sql
WITH ordered_events AS (
  SELECT
    session_id, event_id, received_at,
    CASE event_name
      WHEN 'screen_open' THEN 1
      WHEN 'listing_view' THEN 2
      WHEN 'checkout_start' THEN 3
      WHEN 'booking_confirmed' THEN 4
    END AS rank_in_flow
  FROM canonical_product_events
),
sequenced AS (
  SELECT
    *,
    LAG(rank_in_flow) OVER (
      PARTITION BY session_id
      ORDER BY received_at, event_id
    ) AS previous_rank
  FROM ordered_events
)
SELECT
  session_id,
  SUM(CASE WHEN rank_in_flow < previous_rank
           THEN 1 ELSE 0 END) AS receipt_inversions
FROM sequenced
GROUP BY session_id;
```

Kỳ vọng: **s01=1, s02=0, s03=0**. Đây là kiểm tra theo flow **không có bước lặp**; mô hình funnel thực phải cho phép nhánh/hành vi lặp hợp lệ.

### 14.3. As-of snapshots và ngày nghiệp vụ

Một pipeline đúng cần cho phép tái tạo:

```text
event_time_window = [2026-12-01 09:00:00+07,
                     2026-12-01 09:07:00+07)
as_of_received_at = 2026-12-01 09:07:00+07
canonical_event_key = event_id
grain = session_id
```

Khi chạy lại với `as_of_received_at=09:10`, số booking có thể từ **2→3** mà **không đổi event-time window**.

Đối với SQL thực thi, hãy đưa `as_of_received_at` thành tham số, lọc raw theo thời điểm nhận rồi dedup; đừng vô tình join vào một bảng canonical đã chọn dữ liệu từ tương lai nếu mục tiêu là tái hiện lịch sử thông tin có sẵn.

## 15. Tác động lên A/B, retention và feature ML

### 15.1. A/B và cửa sổ outcome

Một thử nghiệm user-level cần `assigned_at` đáng tin. Nếu booking xảy ra trong vòng 7 ngày sau gán nhưng collector nhận muộn, booking có thể thuộc outcome theo **event/business effective time** khi đối soát. Đồng thời:

- Giữ **nhóm assignment ban đầu** (ITT), không lọc chỉ user đã click/exposed.
- Chỉ so cohort có đủ **thời gian hành vi** và đủ **độ hoàn chỉnh dữ liệu** theo kế hoạch.
- Không dùng lag khác nhau giữa treatment/control như bằng chứng treatment thay đổi conversion nếu chưa kiểm tra instrumentation.
- Giữ business ID và server outcome authoritative nếu cần đo booking commit.

### 15.2. Cohort và retention

Một event `signup` được nhận muộn có thể làm user bị gắn sai cohort nếu phân nhóm theo ngày nhận. Một `return_visit` đến muộn làm retention tuần W4 bị thiếu trong snapshot sớm. Không coi cohort chưa đủ W4 thành retention 0%.

Phải định nghĩa **event-time cohort**, timezone, maturity, watermark/backfill và version. Với phân tích theo tuần, user có thể có nhiều event nhưng cần một trạng thái active **trên mỗi user–week**.

### 15.3. Dự báo point-in-time

Giả sử mô hình dự báo lúc **10:00**. Một click phát sinh **09:59** nhưng server chỉ nhận **10:05**:

- Đối với **báo cáo hành vi hồi cứu**, click có thể thuộc kỳ trước 10:00.
- Đối với **feature sẵn có cho mô hình lúc 10:00**, click **không tồn tại trong hệ thống** tại thời điểm dự báo.

Vì vậy, feature join để tránh data leakage cần kiểm tra đồng thời:

\[
event\_time \le prediction\_time
\quad\text{và}\quad
available\_at \le prediction\_time.
\]

Không chỉ so event time rồi vô tình lấy dữ liệu hệ thống **chỉ biết trong tương lai**.

## 16. Theo dõi chất lượng và quy trình xử lý sự cố

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
|---|---|---|
| Event tới sai thứ tự | Client/server clock, queue, transaction keys | Tái dựng causal links, không sort receipt time mù quáng |
| `event_id` lặp | Retry reason, payload, attempt | Canonicalize idempotently; giữ raw |
| Lag âm | Offset, timezone, app version, server time | Flag, điều tra clock quality, không xóa timestamp |
| Lag dài / backlog | p95/p99 theo source, broker lag | Điều chỉnh retry/batching và late policy |
| Conversion bị thay sau ngày chốt | As-of, watermark, backfill | Provisional/final/restated có version |
| Thiếu booking event | Ledger vs collector, join transaction ID | Reconciliation và fix instrumentation |
| Session có thời gian tương lai | Epoch unit, client clock | Quarantine/validation trước watermark |
| Thử nghiệm đổi conversion theo phiên bản app | Lỗi tracking khác nhóm, data maturity | Điều tra và phân tích độ nhạy, không chỉ xem p-value |
| ML offline tốt bất thường | Feature availability sau prediction time | Point-in-time join và leakage audit |
| Event lặp qua nhiều thiết bị | Identity và session scope | Định nghĩa grain, không ép một thứ tự giả |

### 16.1. Bộ kiểm tra tối thiểu mỗi ngày

1. **Raw receipts và unique event IDs**; duplicate rate và consistency payload.
2. **Số user/session/checkout IDs** thiếu, trùng hoặc bị remap.
3. `lag<0`, `lag>60s`, p50/p95/p99 theo source, app version và platform.
4. Tỷ lệ `occurred_at` nằm trong tương lai xa so `received_at`; đánh dấu đơn vị epoch sai.
5. **Event-time vs receipt-time counts** theo giờ/ngày và timezone nghiệp vụ.
6. **Order inversions** sau dedup, có phân biệt client/server và steps lặp hợp lệ.
7. **Watermark-late, side output, backfill counts** và số window được restate.
8. **Ledger reconciliation** cho `booking_confirmed`, hủy/hoàn tiền và transaction IDs.
9. **Cohort maturity**, completeness theo thị trường/version và as-of cutoff.
10. KPI chính trước/sau backfill; có audit trail của lần thay số không?

### 16.2. Luồng điều tra lỗi

```mermaid
flowchart TD
    A["Funnel/metric bất thường"] --> B["Chốt KPI, grain, timezone và as-of"]
    B --> C["Đối chiếu raw receipt và canonical event"]
    C --> D{"Loại vấn đề?"}
    D -->|Retry| E["Event ID / idempotency / payload"]
    D -->|Thời gian| F["Occurred / received / clock skew / lag"]
    D -->|Thứ tự| G["Sequence scope / checkout_id / ledger"]
    E --> H["Kiểm tra event window, watermark, backfill"]
    F --> H
    G --> H
    H --> I["Tính lại metric đúng grain"]
    I --> J["Ghi rõ provisional/final và giới hạn"]
    J --> K["Khuyến nghị sửa nguồn, collector hoặc phân tích"]
```

**Quy tắc vận hành:** Event liên quan booking, tiền và quyền lợi user cần ưu tiên **nguồn giao dịch có thẩm quyền**. Không “làm đẹp biểu đồ” trước khi biết sai lệch do instrumentation hay do hành vi thật.

## 17. Bài tập tự kiểm tra

Các bài 1–8 và 11 dùng **đúng 13 receipt** mục 4. Những bài ghi “kịch bản riêng” không cộng số liệu với bộ log chính.

**Bài 1.** Phân biệt ba thời điểm `occurred_at`, `received_at`, `processed_at`. Nếu muốn đo event→collector lag, dùng hiệu nào?

**Bài 2.** Bộ log có bao nhiêu raw receipt, event logic và session? Vì sao hai số đầu khác nhau?

**Bài 3.** Tính lag của e03 trong receipt đầu, e11 và e12. Với lag âm, có được tự cho bằng zero không?

**Bài 4.** Sắp `s01` theo `received_at` và theo `occurred_at` sau dedup. Thứ tự nào khớp flow, và vì sao chưa nên suy hành vi sai từ receipt order?

**Bài 5.** Vì sao r05 không được tính là checkout thứ hai trong funnel? Trong chỉ số gì r05 vẫn hữu ích?

**Bài 6.** Sau dedup, mỗi bước funnel có bao nhiêu event? Nếu dùng receipt thô, bước nào bị đếm dư?

**Bài 7.** Tại 09:07 collector biết bao nhiêu canonical event và booking confirmed? Tại 09:10 thì sao?

**Bài 8.** Dựa trên 3 session entry, tính tỷ lệ confirmed as-of ở hai snapshot. Có được gọi đó là conversion rate toàn nền tảng không?

**Bài 9 — kịch bản riêng.** Một event xảy ra `2026-12-01T23:59:58+07:00`, nhận `2026-12-02T00:00:10+07:00`. Lag bao nhiêu, event thuộc ngày nào theo occurrence local?

**Bài 10 — kịch bản riêng.** So `2026-12-01T09:00:20+07:00` và `2026-12-01T02:00:50Z`: chênh lệch là bao nhiêu? Nếu bỏ offset rồi parse cả hai thành UTC sẽ xảy ra gì?

**Bài 11.** Vì sao median lag của 12 event logic là 2,5 giây mà dashboard vẫn cần theo dõi `e12=180` giây?

**Bài 12 — kịch bản riêng.** Watermark minh họa lấy max event time 10:06 trừ 2 phút. Watermark là gì? Event occurred 10:02 đến sau watermark có thể bị xử lý theo những policy nào?

**Bài 13.** Một client click và server booking commit không có chung sequence. Cần những business keys/trace nào để xác định quan hệ?

**Bài 14.** Có thể dùng offset Kafka của hai partition khác nhau để chứng minh thứ tự toàn cục không? Vì sao?

**Bài 15.** Khi nào `received_at` nên dùng để group KPI theo ngày? Khi nào phải dùng event/business time?

**Bài 16.** Nếu screenshot dashboard ngày D thay đổi sau backfill D+1, hãy nêu các metadata phải lưu để tái tạo phiên bản cũ.

**Bài 17.** Bảng SQL dedup giữ earliest receipt. Nếu cùng `event_id` có bản correction payload khác, tại sao policy này có thể sai?

**Bài 18.** Một event client có lag âm trên nhiều thiết bị sau app release. Đề xuất ít nhất ba biến để phân tích nguồn sai.

**Bài 19 — kịch bản riêng.** Click lúc 09:59 nhưng collector nhận 10:05; dự báo thực hiện 10:00. Có được dùng click như feature lúc 10:00 không?

**Bài 20.** Viết bốn câu báo cáo incident cho PM: sự kiện e04 tới trước e03, e12 trễ 180 giây, ảnh hưởng snapshot, bước kiểm tra tiếp theo.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

- **1:** Occurred là giờ nguồn ghi hành vi, received là giờ collector nhận, processed là giờ ETL/job xử lý; lag event→collector = `received_at−occurred_at` nếu clock đáng tin.
- **2:** **13 receipts, 12 logical events, 3 sessions**; e03 được gửi/nhận hai lần.
- **3:** e03 +30 giây, e11 −3 giây, e12 +180 giây. Giữ lag âm để kiểm tra clock/time semantics.
- **4:** Theo nhận `e01,e02,e04,e03`; theo phát sinh `e01,e02,e03,e04`. Khác đường truyền và queue không chứng minh thứ tự hành vi.
- **5:** Cùng event_id=e03 và payload logic; r05 giúp phân tích retry/transport SLA.
- **6:** Sau dedup: **3 screen_open, 3 listing_view, 3 checkout_start, 3 booking_confirmed**. Raw có **4 checkout_start**.
- **7:** 09:07 **11 unique events, 2 confirmed**; 09:10 **12 unique events, 3 confirmed**.
- **8:** `2/3≈66,67\%` và `3/3=100\%`; chỉ ba session giả định, không suy rộng toàn app.
- **9:** **12 giây**, thuộc **01/12** theo event time địa phương; thuộc 02/12 nếu theo ngày nhận.
- **10:** **30 giây** vì 09:00:20+07 = 02:00:20Z. Bỏ offset có thể tạo sai lệch 7 giờ.
- **11:** Median chống ảnh hưởng outlier, nhưng tail 180 giây ảnh hưởng snapshot, KPI và SLA; cần phân phối, p95/p99 và tỷ lệ quá ngưỡng.
- **12:** Watermark **10:04** theo mô hình đơn giản; event có thể drop, update/retract hoặc side output/backfill tùy cấu hình.
- **13:** `checkout_id`, `booking_id`, request/correlation/trace ID và server transition log.
- **14:** Không. Offset chỉ cho thứ tự append **trong partition**, không chứng minh thứ tự các nguồn/partition.
- **15:** Received phù hợp “messages collector nhận ngày D”; event/business time phù hợp “hành vi/giao dịch xảy ra ngày D” theo định nghĩa nghiệp vụ.
- **16:** `window_start/end`, timezone, `as_of_received_at`, snapshot/pipeline version, numerator/denominator, completeness và late policy.
- **17:** Correction có thể hợp lệ và cần version/state, không mặc định giữ bản đầu là đúng mãi.
- **18:** App version, OS/platform, device time/offset/NTP, source, received_at, SDK schema version.
- **19:** Không, vì feature **chưa sẵn có lúc 10:00**; point-in-time join phải xét cả event_time và available_at.
- **20:** Ví dụ: “e04 được nhận 09:00:38 trước e03 nhận 09:00:50, dù occurred của checkout là 09:00:20 và booking là 09:00:35. Không nên coi đây là booking bỏ qua checkout trước khi kiểm tra clock và `checkout_id`. Event e12 xảy ra 09:06 nhưng chỉ tới 09:09, nên snapshot 09:07 có 2 confirmed còn 09:10 có 3. Đề nghị dedup retry, đối soát ledger và công bố event-time window kèm trạng thái provisional/final.”

</details>

## 18. Ghi nhớ

- **Event time**, **received time** và **processing time** là các khái niệm khác nhau; đừng thay thế nhau trong KPI.
- **Thứ tự receipt không tự là thứ tự hành vi**; cần timestamp đáng tin, sequence đúng phạm vi và business linkage.
- **Retry cần dedup ở tầng event logic**, nhưng giữ raw để đo độ trễ/gửi lại; không gộp hai hành động thật chỉ vì tên giống nhau.
- **Lag âm** cần kiểm tra clock, timezone và semantics; **lag dài** cần đo tail, watermark, allowed lateness và backfill.
- Trong bộ log giả định: **13 raw → 12 canonical → 3 session**, một retry e03, một inversion s01, lag âm e11 −3 giây và event e12 đến trễ 180 giây; snapshot **09:07 có 2 confirmed**, snapshot **09:10 có 3**.
- Với funnel, retention, A/B và ML, luôn kiểm tra **grain**, **outcome maturity**, **event-time window**, **as-of availability** và **nguồn thời gian có thẩm quyền** trước khi suy luận hoặc hành động.

