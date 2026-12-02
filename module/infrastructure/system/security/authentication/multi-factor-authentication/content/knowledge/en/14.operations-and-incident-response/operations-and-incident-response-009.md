# Giám sát đồng hồ, hàng đợi thông báo và phụ thuộc nhà mạng

Một người dùng yêu cầu mã xác thực MFA qua SMS. Ứng dụng báo “đã gửi”, nhưng điện thoại chưa nhận được mã. Người dùng bấm gửi lại; hai tin nhắn đến cùng lúc, mã đầu đã hết hạn và mã sau bị chặn vì rate limit. Trong khi đó, dashboard của đội vận hành vẫn xanh vì API của SMS provider trả HTTP 202. Vài phút sau, queue backlog tăng, một tuyến nhà mạng ở một quốc gia bị chậm và tỷ lệ đăng nhập thành công giảm mạnh.

Đây là ví dụ cho thấy vận hành MFA không dừng ở việc gọi API gửi SMS. Hệ thống phải theo dõi toàn bộ hành trình từ lúc tạo challenge, đưa thông báo vào queue, gửi tới aggregator/provider, chuyển qua carrier, nhận delivery receipt, tới khi người dùng nhập mã và server xác minh. Mỗi mốc có một ý nghĩa khác nhau. Nếu gộp tất cả thành một trạng thái “sent”, tổ chức sẽ khó xác định chậm trễ nằm ở ứng dụng, queue, provider, nhà mạng hay thiết bị người dùng.

Bài học tập trung vào ba vùng vận hành liên quan chặt chẽ:

- **Đồng hồ (clocks):** đo thời gian ở từng giai đoạn và biết clock nào đang tiêu hao thời hạn của challenge.
- **Hàng đợi thông báo (notification queues):** theo dõi backlog, queue age, retries, dead-letter và khả năng ưu tiên thông báo xác thực.
- **Phụ thuộc nhà mạng (telecom dependencies):** quan sát SMS gateway, aggregator, carrier routes, roaming, sender identity và delivery receipts.

Các nguyên tắc MFA/security trong bài là nguyên tắc bảo mật chung, áp dụng độc lập với ngôn ngữ lập trình, framework hoặc runtime. Các lệnh và metric minh họa là mẫu khái niệm; cần ánh xạ vào nền tảng và policy thực tế.

Bài học thuộc chương **Vận hành và ứng phó sự cố** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**. Module giúp hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan.

**Sau bài học, bạn có thể:**

- Mô hình hóa vòng đời một MFA notification từ challenge tới verification.
- Phân biệt accepted, queued, submitted, delivered và verified.
- Đo queue age, delivery latency, end-to-end authentication time và OTP expiry.
- Thiết kế retry, idempotency, dead-letter và provider failover có kiểm soát.
- Theo dõi nhà mạng, aggregator, route, quốc gia và loại thiết bị.
- Bảo vệ OTP khỏi replay, brute force, SMS pumping và rò rỉ dữ liệu.
- Xây dựng dashboard, alert và runbook ứng phó sự cố delivery.

## 1. Phạm vi vận hành của MFA notification

MFA có nhiều phương thức: TOTP, push notification, hardware security key, passkey, email OTP và SMS OTP. Bài này tập trung vào **hàng đợi và phụ thuộc viễn thông**, thường gặp nhất với SMS OTP và một số push/SMS notification flows.

### 1.1. MFA authentication và notification delivery là hai luồng khác nhau

Notification delivery vận chuyển một thông báo/challenge tới thiết bị. Authentication verification xác nhận người dùng đã chứng minh yếu tố được yêu cầu. Hai luồng có liên quan nhưng không đồng nhất:

- SMS provider nhận request không chứng minh SMS đã tới thiết bị.
- Delivery receipt không chứng minh đúng người dùng đã đọc tin.
- Người dùng nhập đúng OTP không tự chứng minh SIM/device chưa bị chiếm đoạt.
- API gửi SMS thành công không chứng minh MFA authentication thành công.

### 1.2. Những thành phần cần vận hành

| Thành phần | Vai trò | Failure mode thường gặp |
|---|---|---|
| Authentication service | Tạo challenge, kiểm tra factor và policy. | Challenge state lỗi, verification timeout. |
| Notification service | Tạo và điều phối message. | Request mất, duplicate, mapping sai. |
| Message broker/queue | Giữ và phân phối công việc gửi. | Backlog, partition hot spot, consumer lag. |
| SMS gateway/aggregator | Nhận API request và định tuyến. | API timeout, quota, throttling. |
| Carrier/SMSC | Chuyển SMS qua mạng di động. | Delay, reject, route outage. |
| Handset/SIM | Nhận tin nhắn. | Roaming, coverage, SIM change, device filtering. |
| Delivery receipt processor | Nhận DLR/status callback. | Callback trễ, mất, duplicate hoặc sai mapping. |
| OTP verifier | Kiểm tra challenge, expiry và attempt limits. | Replay, clock error, race condition. |

### 1.3. End-to-end outcome

Kết quả cần quan sát không chỉ là “SMS được gửi”, mà là:

- Challenge được tạo hợp lệ.
- Notification được xử lý trong thời gian cho phép.
- Người dùng có thể nhận và nhập challenge trong validity window.
- Server xác minh đúng challenge, đúng session và đúng policy.
- Challenge chỉ được sử dụng theo semantics một lần.
- Các trạng thái lỗi/timeout được xử lý an toàn.

## 2. Vòng đời message và các trạng thái

Một message có thể đi qua nhiều trạng thái. Tên cụ thể phụ thuộc provider, nhưng hệ thống nên có một state model nội bộ ổn định.

~~~mermaid
flowchart LR
    A["Challenge created"] --> B["Queued"]
    B --> C["Dispatched"]
    C --> D["Provider accepted"]
    D --> E["Carrier processing"]
    E --> F["Delivery receipt"]
    F --> G["User submits code"]
    G --> H["Verified / rejected / expired"]
    C --> X["Retry / route failover"]
    X --> C
    B --> Q["Expired before dispatch"]
    D --> U["Delivery unknown"]
    E --> U
~~~

### 2.1. Trạng thái cần phân biệt

| State | Ý nghĩa | Có thể kết luận gì? |
|---|---|---|
| created | Challenge/message được tạo. | Chưa chắc đã vào queue. |
| queued | Message được broker nhận. | Đang chờ consumer. |
| dispatched | Consumer bắt đầu xử lý. | Chưa chắc provider nhận request. |
| provider_accepted | Provider chấp nhận request/API. | Chưa chứng minh carrier đã giao. |
| carrier_submitted | Provider báo đã chuyển sang carrier/SMSC. | Chưa chứng minh handset nhận. |
| delivered | Có delivery receipt theo semantics của route/provider. | Không chứng minh người dùng đọc hoặc xác thực. |
| delivery_failed | Có trạng thái lỗi cuối. | Cần phân loại retryable/permanent. |
| delivery_unknown | Không đủ evidence về kết quả. | Không được tự coi là failed hay delivered. |
| verified | Challenge được xác minh thành công. | MFA flow đạt factor check theo policy. |
| expired | Challenge hết hiệu lực. | Không được chấp nhận sau expiry. |

### 2.2. Provider status không phải internal truth

Provider có thể dùng các status như accepted, queued, sent, delivered, undelivered hoặc unknown. Hệ thống nội bộ cần map chúng theo contract và giữ raw provider status để điều tra. Không nên gộp accepted và delivered.

### 2.3. Trạng thái terminal và non-terminal

- Non-terminal: created, queued, dispatched, provider accepted, carrier processing, unknown đang chờ reconciliation.
- Terminal delivery: delivered, permanently failed, expired before delivery theo policy.
- Terminal authentication: verified, rejected, expired, revoked.

Một notification có thể delivered nhưng authentication challenge vẫn chưa verified. Hai state machine nên liên kết qua challenge/message ID thay vì dùng chung một status field.

### 2.4. Duplicate callbacks

Provider có thể gửi callback lặp hoặc out-of-order. Event processor cần idempotency theo provider event ID/message ID và không cho một callback cũ ghi đè trạng thái mới hơn.

## 3. Các clock phải được đo riêng

Không có một “SMS delivery time” duy nhất đủ cho vận hành. Ghi timestamps theo event và tính duration theo mục tiêu.

| Clock | Start | Stop | Ý nghĩa |
|---|---|---|---|
| Challenge creation time | Challenge request | Challenge persisted | Thời gian tạo state. |
| Queue wait time | Enqueued | Consumer starts | Độ trễ chờ worker. |
| Dispatch time | Consumer starts | Provider request sent | Thời gian xử lý nội bộ. |
| Provider acceptance time | Provider request sent | Provider accepted/rejected | Độ trễ API/provider. |
| Carrier delivery latency | Carrier submitted | Delivery receipt | Thời gian chuyển qua mạng (theo receipt). |
| Notification end-to-end | Challenge created | Delivery receipt hoặc user submit | Cần ghi rõ stop event. |
| User completion time | Challenge presented/requested | Verified | Trải nghiệm hoàn tất MFA. |
| Queue age | Message enqueued | Now hoặc dequeue | Tuổi message đang chờ. |

### 3.1. Không nhầm latency với elapsed user journey

Một message có thể mất 2 giây ở provider nhưng đã nằm trong queue 25 giây. Provider latency tốt không có nghĩa người dùng nhận mã nhanh.

### 3.2. Delivery receipt là một milestone, không phải end-to-end success

Carrier có thể trả DLR là delivered, nhưng người dùng vẫn chưa nhập mã. Có thể thiết bị bị tắt, SMS bị lọc, người dùng không nhìn thấy hoặc challenge không còn phù hợp với session.

### 3.3. Ghi cả event time và ingestion time

Callback có thể tới hệ thống trễ. Nên lưu:

- event_at: thời điểm provider/carrier cho biết sự kiện xảy ra.
- received_at: thời điểm callback được hệ thống nhận.
- processed_at: thời điểm event processor cập nhật state.

Chênh lệch giữa các mốc giúp phân biệt carrier delay với callback ingestion delay.

### 3.4. Clock phải có source và confidence

Ghi rõ timestamp do authentication service, broker, provider hay callback tạo. Nếu provider không cung cấp event time đáng tin cậy, không giả định received_at là thời điểm handset nhận tin.

## 4. OTP validity và clock semantics

OTP có thời hạn sử dụng. Queue delay trực tiếp làm giảm thời gian còn lại để người dùng nhập mã.

### 4.1. Expiry bắt đầu từ thời điểm nào?

Một policy phổ biến là challenge có issued_at và expires_at được xác định tại server khi challenge được tạo. Việc gửi lại thông báo không tự động kéo dài validity của challenge cũ.

Các semantics cần được ghi rõ:

- Challenge được tạo lúc nào?
- Expiry được tính từ issuance hay một event khác?
- Message bị queue delay thì còn bao nhiêu validity?
- Resend có tạo challenge mới không?
- Challenge cũ có bị revoke không?
- Có cho phép grace period không và vì sao?

### 4.2. Không kéo dài OTP vô hạn vì SMS chậm

Nếu message nằm trong queue quá lâu, gửi OTP đã gần hết hạn có thể khiến người dùng nhận mã không dùng được. Nhưng tự động kéo dài expiry để “bù” carrier delay có thể mở rộng cửa sổ tấn công. Cần policy rõ: loại bỏ message quá cũ, tạo challenge mới khi người dùng yêu cầu hợp lệ, áp dụng rate limit và revoke challenge cũ theo semantics đã định.

### 4.3. Kiểm tra freshness trước dispatch

Trước khi gửi, consumer nên kiểm tra:

- Challenge còn active?
- Session vẫn hợp lệ?
- Message có đúng recipient/channel?
- Thời gian còn lại có vượt minimum delivery budget?
- Challenge đã bị supersede/revoke chưa?

Nếu không đạt, không gửi một mã đã hết hạn hoặc không còn gắn với session hợp lệ.

### 4.4. Clock authority

Expiry và verification nên dựa trên server-side trusted time, đồng bộ clock và quy tắc nhất quán. Không tin timestamp từ client để kéo dài validity. Nếu dùng distributed services, kiểm soát clock skew và so sánh thời gian theo UTC.

### 4.5. One-time use và concurrent verification

Challenge phải được consume atomically theo policy. Hai request xác minh đồng thời không được cùng thành công với một OTP nếu semantics yêu cầu single use. Ghi trạng thái consumed/revoked và xử lý race condition ở server.

## 5. Notification queue: kiến trúc và trách nhiệm

Queue hấp thụ burst traffic và tách authentication request khỏi delivery provider. Nhưng queue cũng tạo thêm latency và failure modes.

### 5.1. Các thành phần

- Producer tạo notification job từ challenge event.
- Broker lưu job bền vững theo durability policy.
- Consumer lấy job và kiểm tra freshness/authorization.
- Provider adapter gửi request theo route.
- Callback processor nhận delivery events.
- Reconciliation worker xử lý status chưa rõ.
- Dead-letter queue giữ job không thể xử lý theo retry policy.

### 5.2. Queue message tối thiểu

Một message có thể mang:

- Opaque message ID.
- Challenge reference (không chứa OTP plaintext nếu không cần).
- Recipient reference/token đã được bảo vệ.
- Channel và route policy.
- Created/enqueued/expiry timestamps.
- Priority class.
- Idempotency key.
- Attempt count và retry metadata.
- Correlation/trace ID.

Không đưa OTP plaintext, secret hoặc full phone number vào broker metadata/log nếu thiết kế có thể tránh.

### 5.3. Queue durability và delivery semantics

Chọn at-least-once, at-most-once hoặc effectively-once semantics theo broker và application design. Trong thực tế, provider call có thể thành công nhưng consumer timeout trước khi ghi nhận. Vì vậy cần idempotency và reconciliation; không giả định exactly-once end-to-end.

### 5.4. Queue isolation

Tách queue theo channel, tenant, region hoặc priority khi cần để một traffic burst không chiếm hết worker capacity của các luồng khác. Tránh một tenant hoặc một country route tạo hot partition ảnh hưởng toàn hệ thống.

## 6. Giám sát queue age, backlog và consumer lag

Queue depth là một tín hiệu nhưng không đủ. 100.000 message mới có thể ít khẩn cấp hơn 500 message đã chờ quá lâu trong một luồng OTP có TTL ngắn.

### 6.1. Các metric cốt lõi

| Metric | Câu hỏi |
|---|---|
| Queue depth | Có bao nhiêu message đang chờ? |
| Oldest message age | Message cũ nhất đã chờ bao lâu? |
| Enqueue rate | Tốc độ message mới vào queue? |
| Dequeue/processing rate | Consumer xử lý bao nhiêu message? |
| Consumer lag | Worker chậm hơn producer bao nhiêu? |
| In-flight count | Bao nhiêu message đang được xử lý? |
| Expired-before-dispatch | Bao nhiêu challenge hết hạn trước khi gửi? |
| Retry rate | Bao nhiêu message cần retry? |
| DLQ depth/age | Bao nhiêu message đã bị cách ly và nằm bao lâu? |

### 6.2. Queue age thường gần với user pain hơn depth

Theo dõi percentile của queue wait (p50/p95/p99) và oldest age. Alert khi age tiến gần phần validity budget còn lại, không đợi queue depth vượt một con số tùy ý.

### 6.3. Backlog growth

Nếu enqueue rate lớn hơn sustainable processing rate trong thời gian dài, backlog sẽ tăng. Scaling consumer chỉ hữu ích khi provider quota, carrier capacity và downstream rate limit còn headroom.

### 6.4. Consumer health

Theo dõi:

- Active/healthy consumer count.
- Processing duration.
- Poll/lease/heartbeat failures.
- Partition assignment/rebalance.
- Worker saturation.
- Provider throttling.
- Callback processing lag.

### 6.5. Queue age theo cohort

Segment theo region, country, carrier route, channel và priority. Global average có thể che một tuyến nhà mạng bị chậm nghiêm trọng.

## 7. Priority, fairness và isolation

MFA notifications có thể phục vụ login, transaction step-up, account recovery hoặc administrative actions. Không phải mọi message đều có urgency và risk giống nhau.

### 7.1. Priority classes

Một mô hình có thể phân biệt:

- Authentication challenge tương tác đang chờ user.
- Security-critical step-up theo policy.
- Non-urgent notification.
- Reconciliation/status lookup.
- Bulk/marketing messages (nếu cùng platform, nên tách riêng).

Không để bulk traffic chiếm worker/route capacity của authentication messages.

### 7.2. Fairness

Dùng quotas/weighted fair scheduling để một tenant, sender hoặc country không monopolize capacity. Theo dõi starvation ở priority thấp và không làm giảm SLA của luồng critical.

### 7.3. Per-recipient throttling

Giới hạn tốc độ gửi theo recipient/account/device/session để chống SMS bombing và toll fraud. Giới hạn phải kết hợp với fraud/risk signals, không chỉ IP.

### 7.4. Priority không vượt security policy

Một challenge high priority vẫn phải qua authorization, rate limits, destination validation và expiry checks.

## 8. Retry, backoff và idempotency

Retry giúp xử lý lỗi tạm thời nhưng có thể khuếch đại tải hoặc gửi duplicate SMS nếu thiết kế sai.

### 8.1. Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Transient | Timeout, connection reset, 5xx, temporary throttling | Retry có backoff/jitter nếu còn validity và budget. |
| Permanent | Invalid destination, unsupported route, policy reject | Không retry vô hạn; surface lỗi và xử lý theo policy. |
| Ambiguous | Provider timeout sau khi request có thể đã accepted | Reconcile theo idempotency/provider reference trước retry. |
| Expired/stale | Challenge hết hạn hoặc session revoked | Drop/cancel; không gửi mã cũ. |

### 8.2. Exponential backoff và jitter

Retry delay có thể tăng theo exponential backoff và thêm jitter để nhiều worker không retry cùng lúc. Đặt:

- Maximum attempts.
- Maximum elapsed retry time.
- Per-provider/per-route concurrency.
- Per-recipient send limits.
- Challenge expiry cutoff.

### 8.3. Idempotency

Dùng idempotency key ổn định cho một delivery intent. Nếu consumer xử lý lại message sau crash, hệ thống có thể nhận biết request đã được gửi/accepted và tránh tạo send mới không cần thiết.

### 8.4. Timeout không chứng minh provider chưa gửi

Nếu API timeout sau khi provider đã nhận request, retry có thể tạo hai SMS. Cần query provider status hoặc dùng idempotency key/reference theo khả năng provider. Nếu không thể xác định, ghi delivery_unknown và áp dụng policy bảo vệ người dùng.

### 8.5. Retry budget

Retry budget giới hạn tổng áp lực retry trên dependency. Khi provider đang degraded, giảm retries, queue hoặc circuit breaker có thể bảo vệ hệ thống tốt hơn việc tăng concurrency.

## 9. Dead-letter queue và message reconciliation

DLQ giúp cô lập message không thể xử lý sau retry policy. DLQ không phải nơi message được quên đi.

### 9.1. Khi nào đưa vào DLQ?

- Permanent failure.
- Retry budget exhausted.
- Payload/schema invalid.
- Route không hỗ trợ.
- Message hết hạn.
- Manual quarantine theo security/incident policy.

### 9.2. DLQ metadata

Ghi message ID, challenge reference, reason code, attempts, first/last failure time, provider route, correlation ID và expiry. Tránh lưu OTP plaintext và PII thô.

### 9.3. Re-drive an toàn

Trước khi replay:

- Xác nhận challenge còn active và đúng session.
- Xác định message có duplicate side effect không.
- Kiểm tra provider/route đã khỏe.
- Áp dụng rate/concurrency limit.
- Có approval nếu replay có thể gửi lại thông báo hoặc gây user confusion.
- Ghi execution ID và kết quả.

### 9.4. Không replay OTP đã hết hạn

DLQ re-drive không được kéo dài OTP lifetime. Nếu challenge đã hết hạn, hủy message và để user bắt đầu challenge mới theo policy.

### 9.5. Reconciliation cho delivery unknown

Dùng provider message reference, callback event hoặc status lookup để xác định outcome. Nếu không thể xác định, giữ unknown và tránh retry mù; quyết định tiếp theo theo challenge validity, duplicate risk và UX policy.

## 10. Phụ thuộc SMS gateway, aggregator và nhà mạng

SMS thường đi qua nhiều tổ chức và mạng trung gian. Đường đi có thể gồm ứng dụng, SMS gateway, một hoặc nhiều aggregator, SMSC/carrier và thiết bị nhận. Một API endpoint khỏe không có nghĩa mọi route đều khỏe.

### 10.1. Dependency chain

~~~mermaid
flowchart LR
    A["MFA service"] --> B["Notification queue"]
    B --> C["SMS gateway"]
    C --> D["Aggregator / route partner"]
    D --> E["Originating carrier / SMSC"]
    E --> F["Interconnect / roaming"]
    F --> G["Destination carrier / SMSC"]
    G --> H["Handset / SIM"]
    H -. "Delivery receipt path" .-> G
    G -.-> E
    E -.-> D
    D -.-> C
    C -.-> A
~~~

### 10.2. Các dependency cần inventory

- Provider account/API endpoint.
- Aggregator và route partner.
- Originating/destination carrier.
- Country/region.
- Sender ID/short code/long code.
- Template/content registration nếu áp dụng.
- Throughput/quota.
- Delivery receipt callback endpoint.
- Status lookup API.
- Support/escalation contact và contract.

### 10.3. Không chỉ theo dõi provider tổng thể

Provider có thể phục vụ nhiều quốc gia/carriers. Một route có thể degraded trong khi route khác bình thường. Dashboard nên có dimensions đủ để định vị route mà không tạo cardinality quá lớn.

### 10.4. Country và carrier mapping

Number portability, roaming và routing changes có thể làm prefix-based assumptions sai. Dùng routing information từ provider/telecom partner theo contract; không tự kết luận carrier chỉ từ một prefix nếu dữ liệu đó không còn authoritative.

### 10.5. Dependency ownership

Mỗi provider/route cần owner nội bộ, contact escalation, quota, contract/SLA, maintenance notice path, fallback route và review cadence.

## 11. Carrier latency và delivery receipt semantics

Delivery receipt (DLR) là dữ liệu hữu ích nhưng có giới hạn. Semantics có thể khác nhau giữa carrier, aggregator, country và route.

### 11.1. Phân biệt các mốc

- Provider API accepted.
- Message submitted to carrier/SMSC.
- Carrier reports delivered.
- Device/network delivery status received by provider.
- Callback delivered to application.
- User enters OTP.
- OTP verified.

Không dùng các trạng thái này thay thế lẫn nhau.

### 11.2. DLR có thể trễ hoặc thiếu

Một route có thể không cung cấp DLR đầy đủ, hoặc callback tới muộn. Vì vậy:

- Đo callback lag riêng.
- Giữ delivery state unknown khi thiếu evidence.
- Theo dõi DLR coverage theo route.
- Không suy diễn “không có callback” là “không giao”.
- Không suy diễn delivered là user saw/read.

### 11.3. Callback authentication

Webhook/callback từ provider phải được xác thực theo cơ chế được hỗ trợ (signature, mTLS, secret rotation hoặc cơ chế tương đương). Validate timestamp/replay window, provider message reference và event schema. Callback giả có thể làm sai trạng thái delivery và che giấu incident.

### 11.4. Out-of-order callbacks

Một callback sent đến sau callback delivered không được làm state quay ngược. Lưu immutable event history và áp dụng transition rules theo provider semantics.

### 11.5. Status lookup và reconciliation

Khi delivery state unknown:

- Query provider status theo message reference nếu khả dụng.
- Kiểm tra callback ingestion lag.
- Đối chiếu send request/audit event.
- Giữ một outcome unknown nếu không có bằng chứng đủ.
- Không gửi lại OTP đã hết hạn chỉ để ép status thành delivered.

## 12. Provider routing và failover

Failover có thể cải thiện delivery khi một route/provider lỗi, nhưng cũng có thể tạo duplicate SMS, sender identity mismatch, chi phí tăng hoặc vi phạm routing policy.

### 12.1. Điều kiện cân nhắc failover

- Provider/route health vượt threshold.
- Impact trên cohort đủ lớn hoặc route critical bị gián đoạn.
- Fallback đã được kiểm thử và phê duyệt.
- Destination/country/sender ID được hỗ trợ.
- Quota/capacity của fallback còn đủ.
- Duplicate/ambiguous submissions được xử lý.
- Security/rate limits vẫn áp dụng.

### 12.2. Không failover chỉ vì một timeout

Timeout đơn lẻ có thể là transient hoặc provider đã nhận request nhưng response bị mất. Kiểm tra idempotency/status trước khi gửi qua route khác.

### 12.3. Route selection

Route policy có thể xét:

- Country/destination network.
- Provider health và delivery latency.
- Sender ID support/registration.
- Cost và quota.
- Regulatory/compliance restrictions.
- Data residency/security constraints.
- Failover capacity.

### 12.4. Controlled failover

Thực hiện theo từng cohort hoặc percentage:

1. Xác minh provider/route failure.
2. Chọn destination cohort cho phép fallback.
3. Kiểm tra sender identity và template.
4. Bật fallback ở mức nhỏ.
5. Quan sát acceptance, DLR coverage, delivery latency, duplicate và authentication completion.
6. Mở rộng theo checkpoint.
7. Roll back route khi primary ổn định theo policy.

### 12.5. Tránh split-brain routing

Hai provider cùng gửi một challenge có thể khiến người dùng nhận nhiều mã. Dùng một logical delivery intent, idempotency key và route ownership state. Khi failover, biết provider nào đã accepted request; nếu trạng thái ambiguous, thực hiện reconciliation trước khi duplicate send.

### 12.6. Failback

Không tự động chuyển lại primary chỉ vì một health check xanh. Yêu cầu sustained health, quota/route validation, controlled traffic shift và owner approval nếu policy yêu cầu.

## 13. Telecom-specific failure modes

### 13.1. Carrier outage hoặc congestion

Dấu hiệu:

- Provider accepted bình thường nhưng carrier DLR chậm.
- Delivery latency tăng theo country/carrier.
- Route-specific failure codes tăng.
- Authentication completion giảm ở cohort tương ứng.

### 13.2. Roaming

Người dùng roaming có thể nhận SMS qua interconnect khác với mạng home. Một route có thể giao tốt cho subscriber nội địa nhưng chậm khi roaming.

### 13.3. Number portability

Số điện thoại có thể chuyển nhà mạng nhưng vẫn giữ số. Routing dựa vào prefix cũ có thể sai. Theo dõi portability-related rejects/latency nếu provider cung cấp dữ liệu.

### 13.4. Sender ID filtering/registration

Sender ID có thể bị chặn, thay đổi hoặc yêu cầu đăng ký theo quốc gia/carrier. Một template hợp lệ ở route này không đảm bảo hợp lệ ở route khác.

### 13.5. Content/template filtering

URL, từ khóa, brand identity hoặc template không khớp có thể ảnh hưởng delivery/filtering. Dùng template đã được phê duyệt, kiểm soát thay đổi và không đưa nội dung nhạy cảm không cần thiết vào SMS.

### 13.6. Quota và throttling

Provider có thể áp throughput theo account, sender, destination hoặc route. Theo dõi rate limit headers/status và tránh retry dồn dập khi đã bị throttled.

### 13.7. Callback endpoint failure

SMS có thể đã được giao nhưng callback endpoint lỗi, certificate hết hạn hoặc webhook queue backlog. Phân biệt delivery outage với status-observability outage.

## 14. Tách SMS dependency khỏi các MFA factor khác

Không phải mọi MFA đều phụ thuộc carrier. Phân loại đúng giúp response không nhầm một SMS outage với toàn bộ MFA outage.

| Factor/channel | Dependency chính | Clock/health cần theo dõi |
|---|---|---|
| SMS OTP | Gateway, aggregator, carrier, handset | Queue age, delivery latency, DLR, user completion. |
| Voice OTP | Voice provider, PSTN/mobile network | Call setup, answer rate, audio completion. |
| Push notification | Push service, device token, app delivery | Provider acceptance, push receipt/app acknowledgement, user approval. |
| TOTP | Authenticator app và server verifier | Time step/skew, verification success, replay/attempt controls. |
| Hardware security key | Client/browser/OS, authenticator, relying party | Ceremony completion, attestation/policy errors, verification. |
| Passkey | Client platform, authenticator, relying party | WebAuthn ceremony, challenge validation, origin/RP ID checks. |

### 14.1. Factor independence

Một fallback không nên phụ thuộc cùng failure domain với factor đang lỗi. Nếu SMS provider lỗi, fallback sang một SMS aggregator khác có thể vẫn dùng chung carrier route. Push có thể cũng phụ thuộc cùng thiết bị/network. Đánh giá independence theo threat model và dependency graph.

### 14.2. Fallback không được làm yếu MFA

Không tự động hạ từ MFA xuống password-only chỉ vì SMS chậm. Alternative factor phải được enroll/authorize và tuân thủ risk policy. Recovery flow cần kiểm tra danh tính riêng, audit và anti-abuse controls.

### 14.3. Availability và assurance

Tăng availability không được đánh đổi bằng việc chấp nhận factor yếu hơn mà không có risk decision. Theo dõi factor-specific success và assurance/policy compliance riêng.

## 15. Bảo vệ OTP trong queue và notification pipeline

Queue và provider adapter mở rộng bề mặt xử lý dữ liệu xác thực. Mọi thành phần trung gian đều cần được xem xét như một phần của security boundary.

### 15.1. Không log OTP plaintext

- Không ghi OTP vào application logs, traces, metrics labels hoặc incident chat.
- Không đưa OTP vào DLQ payload có thể được nhiều operator đọc.
- Không lưu OTP trong analytics/event stream.
- Mask hoặc tokenize recipient identifiers.
- Giới hạn quyền truy cập message payload và retention.

### 15.2. Bảo vệ OTP nếu phải lưu tạm

Thiết kế nên hạn chế tối đa nơi lưu OTP. Nếu verifier cần giữ material để so sánh, dùng cơ chế bảo vệ phù hợp với entropy và threat model; OTP ngắn có thể bị brute force offline nếu chỉ hash không có thiết kế chống dò phù hợp. Hạn chế access, thời gian lưu và exposure. Không coi hash đơn giản của OTP là đủ bảo vệ.

### 15.3. Không gửi lại challenge đã revoke

Consumer phải kiểm tra challenge state tại thời điểm dispatch. Một job đã enqueue trước đó có thể stale vì user đã resend, logout, đổi factor hoặc session bị revoke.

### 15.4. Binding challenge

Challenge phải gắn với:

- User/account reference.
- Authentication session/transaction.
- Factor/channel.
- Issuance/expiry.
- Attempt budget.
- Intended purpose (login, step-up, recovery).

Không cho một OTP của session hoặc purpose này xác minh session/purpose khác.

### 15.5. Atomic consume và replay prevention

Khi OTP hợp lệ:

- So sánh trong server-side verification path.
- Kiểm tra challenge chưa expired/revoked/consumed.
- Kiểm tra attempt budget.
- Consume atomically.
- Ghi audit event không chứa OTP.
- Chặn replay/concurrent duplicate verification theo policy.

## 16. Rate limiting và abuse protection

SMS OTP có chi phí theo message và có thể bị lạm dụng để gửi hàng loạt, gây khó chịu, tăng chi phí hoặc hỗ trợ enumeration.

### 16.1. Các chiều rate limit

- Per account/user.
- Per phone number/recipient.
- Per IP/network/device risk signal.
- Per session/challenge.
- Per country/prefix group (thận trọng với false positives).
- Per provider/sender/route.
- Global budget theo thời gian.

Không dựa vào một dimension duy nhất vì attacker có thể phân tán request qua nhiều IP hoặc target nhiều số.

### 16.2. SMS pumping và toll fraud

Theo dõi bất thường như:

- Tăng đột biến request theo quốc gia hoặc prefix.
- Nhiều số đích ít liên quan tới user base.
- Delivery cost tăng mà authentication completion không tăng.
- Resend nhiều lần cho một account/session.
- Traffic tập trung vào route có giá cao.
- Provider billing/traffic anomaly.

### 16.3. Enumeration resistance

Thông báo với người dùng nên tránh tiết lộ một số điện thoại có đăng ký hay không nếu threat model yêu cầu chống account enumeration. Response time/error wording cũng không nên tạo side channel rõ ràng.

### 16.4. SIM swap và number reassignment

SMS OTP dựa trên khả năng nhận tin ở số điện thoại tại thời điểm đó. SIM swap, port-out fraud hoặc số được cấp lại có thể chuyển quyền nhận tin sang người khác. Với hành động rủi ro cao, cân nhắc step-up bằng factor mạnh hơn, device binding, risk signals hoặc out-of-band recovery policy phù hợp.

### 16.5. Không dùng delivery success làm fraud signal duy nhất

Một SMS được giao không chứng minh người nhận là chủ tài khoản hợp lệ. Kết hợp account/device/session risk, behavioral signals và policy.

## 17. Privacy, retention và access control

Phone number và authentication metadata có thể là dữ liệu cá nhân hoặc nhạy cảm theo policy và luật áp dụng.

### 17.1. Data minimization

- Chỉ giữ recipient identifier cần cho delivery/incident.
- Dùng masked phone number trong dashboard.
- Dùng stable pseudonymous reference để phân tích.
- Không đưa phone number/OTP vào metric labels.
- Không copy payload vào support ticket hoặc chat rộng.

### 17.2. Retention

Định nghĩa retention riêng cho:

- Challenge state.
- Notification payload.
- Provider request/response metadata.
- Delivery receipts.
- Audit/security events.
- Aggregated operational metrics.

Retention phải cân bằng điều tra, fraud detection, legal obligations và data minimization.

### 17.3. Role-based access

Operator vận hành queue không mặc nhiên cần xem OTP hoặc full phone number. Provider support không cần access toàn bộ user profile. Dùng least privilege và audit mọi privileged access.

### 17.4. Incident evidence

Trong incident, dùng message ID, route, country, timestamps, provider status và masked recipient reference. Nếu cần raw personal data để điều tra, chỉ truy cập qua quy trình có thẩm quyền và ghi audit.

## 18. Observability: metrics, logs, traces và events

Observability nên trả lời ba câu hỏi: **message đang ở đâu, vì sao chậm/lỗi, và user authentication có hoàn tất không?**

### 18.1. Metrics

Theo dõi tối thiểu:

- Challenge creation rate.
- Notification enqueue/dequeue rate.
- Queue depth và oldest age.
- Consumer processing duration/lag.
- Provider API latency/error/timeout/throttle.
- Carrier delivery latency và DLR coverage.
- Expired-before-dispatch count.
- Delivery unknown count/age.
- OTP verification success/failure/expiry.
- Resend rate và challenge attempts.
- MFA completion rate theo factor/channel.
- Cost per successful authentication hoặc cost anomaly.

### 18.2. Logs

Log event có correlation ID và state transition. Tránh log OTP, secret, full phone number, full SMS body và raw authentication token.

### 18.3. Distributed traces

Trace một request từ authentication service qua notification service, broker, provider adapter và callback processor. Không đặt OTP/PII trong span attributes. Có thể dùng opaque IDs và sanitized dimensions.

### 18.4. Event history

Giữ các event transition bất biến hoặc có audit history:

- Challenge created/revoked/expired/consumed.
- Notification enqueued/dispatched.
- Provider accepted/rejected.
- DLR received/processed.
- Retry/failover/aborted.
- Verification succeeded/failed.

### 18.5. Correlation

Liên kết bằng opaque challenge/message/trace IDs. Một challenge có thể tạo nhiều delivery attempts; cần phân biệt logical challenge, logical notification và provider attempt.

## 19. Metrics và định nghĩa SLI/SLO

Đặt tên metric theo event và outcome. Tránh dùng một chỉ số “SMS success” bao phủ toàn bộ flow.

| Metric | Định nghĩa | Dùng để |
|---|---|---|
| Queue wait latency | Enqueue → consumer start | Đo độ trễ nội bộ. |
| Provider API latency | Request sent → response received | Đo gateway/provider API. |
| Carrier delivery latency | Carrier submit → DLR event time | Đo route theo semantics DLR. |
| Callback ingestion lag | DLR event time → callback processed | Đo pipeline receipt. |
| Delivery acceptance rate | Provider accepted / valid send attempts | Đo acceptance, không phải delivery. |
| DLR delivery rate | Delivered receipts / eligible receipts | Đo route có DLR comparable. |
| Delivery unknown rate | Unknown outcomes / send attempts | Đo observability/ambiguity. |
| OTP expiry-before-dispatch | Expired before provider submit / challenges | Phát hiện queue delay ăn hết TTL. |
| MFA completion rate | Verified sessions / eligible MFA attempts | Đo end-to-end outcome. |
| Resend rate | Resend requests / eligible sessions | Phát hiện delivery/UX issue hoặc abuse. |
| Verification failure rate | Failed code checks / verification attempts | Theo dõi lỗi và abuse. |
| Queue saturation | Queue age/depth so với capacity budget | Cảnh báo backlog. |

### 19.1. Denominator phải rõ

DLR delivery rate chỉ nên tính trên population có DLR semantics tương đương. Nếu một carrier không cung cấp receipt đầy đủ, không coi thiếu receipt là failed delivery và không so sánh route một cách mù quáng.

### 19.2. Phân đoạn

Phân đoạn theo country, route/provider, carrier nếu authoritative, channel, priority, app version và factor. Giới hạn cardinality; không dùng user ID hoặc phone number làm label.

### 19.3. SLO theo user outcome

Có thể định nghĩa SLO cho:

- Tỷ lệ MFA challenge được hoàn tất trong một time budget.
- Tỷ lệ notification được provider accept trong một budget.
- Queue wait p95/p99.
- Expired-before-dispatch dưới threshold.

Provider acceptance SLO không thay thế MFA completion SLO. SLO cần phản ánh trải nghiệm và risk policy.

### 19.4. Error budget

Theo dõi burn rate của MFA completion và delivery latency theo cohort. Khi budget burn cao, giảm rollout/risk traffic, bật fallback đã phê duyệt hoặc chuyển hướng hỗ trợ theo policy.

## 20. Alerting: từ symptom tới actionable signal

Alert phải chỉ ra nơi cần điều tra và action tiếp theo. Tránh alert chỉ dựa trên queue depth mà không có context.

### 20.1. Queue alerts

- Oldest message age tiến gần remaining OTP validity budget.
- Queue wait p95/p99 tăng liên tục.
- Enqueue rate vượt processing rate.
- Consumer count giảm hoặc heartbeat lỗi.
- Expired-before-dispatch tăng.
- DLQ depth/age vượt threshold.

### 20.2. Provider/carrier alerts

- Provider API timeout/5xx/throttle tăng.
- Carrier delivery latency tăng theo route/country.
- DLR coverage giảm bất thường.
- Delivery unknown tăng.
- Sender/route rejection tăng.
- Provider quota/cost anomaly.

### 20.3. Authentication outcome alerts

- MFA completion giảm theo factor/channel.
- OTP expiry rate tăng.
- Resend rate tăng nhưng completion không tăng.
- Verification failure/brute-force signals tăng.
- Login/step-up failure tăng ở cohort.

### 20.4. Alert correlation

Ví dụ: queue age tăng + provider throttling tăng + MFA completion giảm có thể là một incident liên quan. Correlate để giảm alert noise nhưng không che một route-specific failure.

### 20.5. No-data không phải healthy

Nếu DLR hoặc callback metrics mất, hiển thị telemetry gap và alert pipeline health. Không coi series vắng mặt là delivery success.

## 21. Dashboard vận hành

Một dashboard hiệu quả nên dẫn từ end-to-end outcome tới từng dependency.

### 21.1. Executive/service view

- MFA completion rate.
- Delivery latency p50/p95/p99.
- Queue oldest age.
- Expired-before-dispatch.
- Affected countries/routes.
- Provider status and fallback state.
- Authentication failures and customer impact.

### 21.2. Queue view

- Depth/oldest age by queue and priority.
- Enqueue/dequeue rate.
- Consumer health/lag.
- In-flight/retry/DLQ.
- Expired/stale jobs.

### 21.3. Telecom view

- Provider acceptance/latency.
- Route/carrier DLR rate and latency.
- DLR coverage.
- Callback ingestion lag.
- Country/sender ID rejections.
- Quota/throttle and cost.

### 21.4. Security view

- Resend bursts.
- Per-recipient/account throttling.
- OTP verification attempts/failures.
- SMS pumping signals.
- Unusual destination countries.
- Privileged access and config changes.

### 21.5. Annotate changes

Đánh dấu provider/route changes, sender ID changes, template changes, quota updates, retry policy changes, deploys và incidents. Nếu không, correlation có thể bị hiểu sai.

## 22. PromQL minh họa cho queue và delivery clocks

Tên metric dưới đây là ví dụ. Cần instrument histogram/counter/gauge theo semantics đã thống nhất và giữ labels có cardinality kiểm soát.

### 22.1. Queue wait p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, channel, priority) (
    rate(mfa_notification_queue_wait_seconds_bucket[5m])
  )
)
~~~

Đo thời gian từ enqueue tới consumer start. Nếu queue wait tăng, kiểm tra producer rate, consumer capacity, partitioning và downstream throttling.

### 22.2. Oldest message age

~~~promql
max by (queue, region, priority) (
  mfa_notification_oldest_message_age_seconds
)
~~~

Oldest age nên được so sánh với challenge validity budget còn lại, không chỉ một threshold cố định cho mọi channel.

### 22.3. Provider API error ratio

~~~promql
sum by (provider, route) (
  rate(mfa_provider_requests_total{result="error"}[5m])
)
/
clamp_min(
  sum by (provider, route) (
    rate(mfa_provider_requests_total[5m])
  ),
  1
)
~~~

Phân biệt timeout, 4xx/permanent reject, 5xx và throttling bằng reason labels đã chuẩn hóa. Không đưa recipient identifiers vào labels.

### 22.4. Expired before dispatch

~~~promql
sum by (channel, region) (
  increase(mfa_challenges_expired_before_dispatch_total[15m])
)
~~~

Đây là tín hiệu trực tiếp cho thấy queue/dispatch delay có thể làm challenge không còn dùng được.

### 22.5. MFA completion rate

~~~promql
sum by (factor, region) (
  increase(mfa_authentication_attempts_total{result="verified"}[15m])
)
/
clamp_min(
  sum by (factor, region) (
    increase(mfa_authentication_attempts_total[15m])
  ),
  1
)
~~~

Denominator phải phản ánh eligible authentication attempts. Nếu retries/resends tạo nhiều events cho cùng một session, cần deduplicate theo logical attempt ở instrumentation.

### 22.6. Callback ingestion lag p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, provider, route) (
    rate(mfa_delivery_callback_ingestion_lag_seconds_bucket[10m])
  )
)
~~~

Lag này đo event timestamp tới callback processing. Chỉ có ý nghĩa nếu provider event time được tin cậy và clock skew được kiểm soát.

### 22.7. Alert về retry amplification

~~~promql
sum by (provider, route) (
  rate(mfa_notification_attempts_total{attempt_type="retry"}[5m])
)
/
clamp_min(
  sum by (provider, route) (
    rate(mfa_notification_attempts_total{attempt_type="initial"}[5m])
  ),
  1
)
~~~

Tỷ lệ retry tăng cần được xem cùng provider health, queue age và user completion. Không tự động scale consumer khi dependency đã throttling.

## 23. SQL mẫu phân tích notification lifecycle

Schema minh họa gồm notification_jobs và notification_events. Production schema cần status/quality flags, access controls và retention phù hợp.

### 23.1. Queue wait và dispatch age

~~~sql
SELECT
    job_id,
    channel,
    region,
    EXTRACT(EPOCH FROM (consumer_started_at - enqueued_at))
        AS queue_wait_seconds,
    EXTRACT(EPOCH FROM (provider_submitted_at - consumer_started_at))
        AS dispatch_seconds
FROM notification_jobs
WHERE enqueued_at >= :window_start
  AND enqueued_at < :window_end
  AND consumer_started_at IS NOT NULL;
~~~

### 23.2. Expired before provider submission

~~~sql
SELECT
    channel,
    region,
    COUNT(*) AS expired_count
FROM notification_jobs
WHERE expires_at <= COALESCE(provider_submitted_at, CURRENT_TIMESTAMP)
  AND provider_submitted_at IS NULL
  AND enqueued_at >= :window_start
  AND enqueued_at < :window_end
GROUP BY channel, region;
~~~

Query thực tế cần phân biệt expired challenge với job bị cancel/revoke và dùng event history để không kết luận sai khi timestamp đến muộn.

### 23.3. Delivery status theo route

~~~sql
SELECT
    provider,
    route,
    status,
    COUNT(*) AS message_count
FROM notification_jobs
WHERE provider_submitted_at >= :window_start
  AND provider_submitted_at < :window_end
GROUP BY provider, route, status
ORDER BY provider, route, status;
~~~

Chỉ tính delivery rate trên routes có DLR semantics và coverage đủ; status unknown phải được báo riêng.

### 23.4. Callback ingestion lag

~~~sql
SELECT
    provider,
    route,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (processed_at - event_at))
    ) AS p95_callback_lag_seconds
FROM notification_events
WHERE event_type = 'delivery_receipt'
  AND event_at >= :window_start
  AND event_at < :window_end
  AND processed_at >= event_at
GROUP BY provider, route;
~~~

### 23.5. MFA completion theo factor

~~~sql
SELECT
    factor,
    region,
    COUNT(*) FILTER (WHERE result = 'verified') AS verified_count,
    COUNT(*) AS eligible_attempts,
    COUNT(*) FILTER (WHERE result = 'verified')::numeric
        / NULLIF(COUNT(*), 0) AS completion_rate
FROM mfa_authentication_attempts
WHERE started_at >= :window_start
  AND started_at < :window_end
  AND eligible = TRUE
GROUP BY factor, region;
~~~

Không đưa raw phone number, OTP hoặc user identifier vào kết quả tổng hợp.

## 24. Incident response khi delivery bị suy giảm

Khi MFA notification chậm hoặc thất bại, incident response phải bảo vệ khả năng đăng nhập và assurance của authentication flow.

### 24.1. Triage ban đầu

- Xác định factor/channel bị ảnh hưởng.
- Kiểm tra MFA completion và login/step-up impact.
- Xác định country/region/route/provider.
- So sánh queue age, provider latency và DLR/callback lag.
- Kiểm tra OTP expiry-before-dispatch.
- Kiểm tra resend/verification failure và abuse signals.
- Xác minh provider/telecom status nếu có.

### 24.2. Severity dựa trên user/security impact

Không phân severity chỉ theo số SMS fail. Cần xét:

- Bao nhiêu users/sessions không thể xác thực?
- Có bị khóa khỏi critical service/admin access không?
- Có factor alternative an toàn và đã enroll?
- Có dấu hiệu abuse, SIM swap, SMS pumping hoặc credential attack?
- Có ảnh hưởng transaction step-up/security control?
- Có route/country nào bị ảnh hưởng toàn diện?

### 24.3. Roles

| Vai trò | Trách nhiệm |
|---|---|
| Incident Commander | Severity, priorities, coordination, status. |
| Authentication lead | Challenge/verification state, expiry, factor behavior. |
| Messaging lead | Queue, workers, retry, DLQ và dispatch. |
| Telecom/provider liaison | Route/carrier/provider status, escalation. |
| Security/fraud lead | Abuse signals, account risk, rate limits, fallback assurance. |
| Support/comms lead | User guidance, status updates và escalation. |
| Scribe | Timeline, decisions, owners và evidence. |

Một người có thể kiêm nhiều vai trò trong incident nhỏ; major incident cần phân công rõ.

### 24.4. Workstreams song song

- **Queue:** backlog, age, consumer lag, expired jobs.
- **Provider:** API health, quota, routing, DLR.
- **Telecom:** country/carrier/roaming/route status.
- **Authentication:** challenge creation, TTL, verification, session binding.
- **Security:** abuse/fraud, enumeration, unusual destinations.
- **User impact:** login/step-up completion và support reports.

## 25. Mitigation khi queue hoặc telecom dependency lỗi

Mitigation phải giữ security properties của MFA.

### 25.1. Queue backlog

- Xác định queue/priority/region bị ảnh hưởng.
- Kiểm tra enqueue vs processing rate.
- Scale consumer chỉ khi provider/quota còn headroom.
- Hạ concurrency/retry nếu dependency throttling.
- Loại bỏ message stale/expired theo policy.
- Ưu tiên interactive authentication traffic.
- Theo dõi DLQ và unknown outcomes.

### 25.2. Provider API degradation

- Dùng circuit breaker và bounded retry.
- Kiểm tra request status/idempotency trước retry.
- Route failover theo allowlist và policy.
- Canary fallback trên cohort nhỏ.
- Theo dõi duplicate delivery và sender identity.

### 25.3. Carrier-specific outage

- Segment theo country/route/carrier.
- Tham khảo provider status và escalation.
- Dùng route khác nếu đã được kiểm thử/cho phép.
- Thông báo cohort bị ảnh hưởng.
- Cung cấp alternative factor đã enroll nếu phù hợp.

### 25.4. Callback pipeline failure

- Phân biệt SMS delivery với DLR ingestion.
- Khôi phục callback endpoint/consumer.
- Reconcile status qua provider API khi cần.
- Không resend hàng loạt chỉ vì thiếu callback.

### 25.5. OTP expiry do queue delay

- Ngăn dispatch challenge stale.
- Tạm giảm enqueue/issue rate theo policy nếu cần.
- Ưu tiên message còn đủ validity budget.
- Cho phép user tạo challenge mới theo rate limits.
- Revoke challenge cũ theo semantics.
- Không tăng expiry toàn cục để che backlog.

### 25.6. Abuse đang diễn ra

- Kích hoạt fraud/security response.
- Giới hạn recipient/country/route theo risk decision.
- Bảo vệ account recovery/admin flows.
- Phối hợp provider về traffic anomaly.
- Không tắt rate limits để cải thiện delivery.

## 26. Degraded mode và alternative factor

Nếu SMS delivery bị gián đoạn, trải nghiệm có thể cần alternative path. Alternative phải được thiết kế trước và không làm suy yếu authentication policy.

### 26.1. Các lựa chọn

- Người dùng chọn TOTP đã đăng ký.
- Push approval đã enroll trên thiết bị tin cậy.
- Hardware security key/passkey theo policy.
- Recovery code đã phát hành an toàn.
- Assisted account recovery với identity proofing phù hợp.

### 26.2. Không bật fallback ngầm

Không tự động bỏ MFA, chấp nhận password-only hoặc hạ assurance level cho toàn bộ user chỉ vì SMS provider lỗi. Nếu có emergency exception, cần explicit risk authority, scope, expiry, audit và monitoring.

### 26.3. Fallback independence

Đánh giá alternative có cùng dependency không. Push notification có thể vẫn phụ thuộc push service, app network và device. TOTP giảm phụ thuộc telecom nhưng vẫn cần user đã enroll và server verifier khỏe.

### 26.4. User guidance

Hướng dẫn người dùng:

- Chọn factor thay thế đã đăng ký nếu có.
- Không chia sẻ OTP với support hoặc nhân viên.
- Không gửi lại liên tục khi ứng dụng báo đang xử lý.
- Dùng recovery process chính thức nếu không còn access.

## 27. Runbook xử lý queue age tăng

~~~text
1. CONFIRM USER IMPACT
   Check MFA completion, login/step-up errors and affected cohorts.

2. LOCATE THE DELAY
   Compare enqueue, dequeue, provider submit, DLR and callback clocks.

3. CHECK QUEUE HEALTH
   Inspect depth, oldest age, consumer lag, in-flight, retries and DLQ.

4. CHECK CHALLENGE FRESHNESS
   Identify expired/revoked/stale jobs before dispatch.

5. CHECK DOWNSTREAM CAPACITY
   Inspect provider quota, throttling and route/carrier health.

6. PROTECT SECURITY CONTROLS
   Preserve rate limits, attempt budgets, session binding and OTP expiry.

7. APPLY BOUNDED MITIGATION
   Adjust consumers/priority/route only within approved limits.

8. RECONCILE AMBIGUOUS SENDS
   Query provider status; avoid blind duplicate sends.

9. VERIFY END-TO-END
   Check delivery, verification and MFA completion by cohort.

10. COMMUNICATE AND HAND OFF
    State affected channels/routes, fallback and next update.
~~~

### 27.1. Pre-action checks

- Đúng queue, region và priority?
- Current backlog/age được ghi nhận?
- Provider quota còn headroom?
- Challenge còn active/valid?
- Có risk duplicate send?
- Rate limits và OTP attempt limits vẫn bật?
- Có stop/rollback condition?
- Ai có authority và approval?

### 27.2. Stop conditions

- Provider throttling tăng mạnh.
- Duplicate SMS vượt threshold.
- Queue age tăng dù scale.
- OTP expiry-before-dispatch tăng.
- MFA completion tiếp tục giảm.
- Abuse/fraud signal tăng.
- Fallback route không đáp ứng sender/compliance policy.

### 27.3. Verification

Không chỉ kiểm tra queue depth giảm. Kiểm tra:

- Queue wait p95/p99.
- Delivery status/latency theo route.
- OTP expiry.
- Verification success.
- MFA completion.
- Duplicate/resend rate.
- Security/fraud indicators.

## 28. Communication khi MFA delivery incident

### 28.1. Internal update

~~~text
MFA DELIVERY INCIDENT — [UTC timestamp]

Status:
[Investigating / Mitigating / Monitoring]

Affected:
[SMS OTP / country / route / user cohort]

User impact:
[Login/step-up completion, delivery delay, expiry]

Confirmed:
- [Queue/provider/carrier facts + source]

Unknown:
- [Carrier delivery status / affected subscribers / ETA]

Actions:
- [Owner + bounded action]

Security posture:
[MFA controls preserved / approved alternative factor]

Next update:
[Time + timezone]
~~~

### 28.2. User-facing guidance

Thông báo cần nói rõ:

- Kênh MFA nào bị ảnh hưởng.
- Người dùng có thể thử alternative factor đã đăng ký nào.
- Có nên đợi hay yêu cầu mã mới theo hướng dẫn.
- Không bao giờ yêu cầu người dùng cung cấp OTP cho support.
- Khi nào có cập nhật tiếp theo.

Không cam kết SMS sẽ tới trong một thời gian nếu chưa có evidence.

### 28.3. Provider escalation

Gửi provider:

- Message references đã được phép chia sẻ.
- UTC time window.
- Destination country/route.
- Provider response codes.
- Delivery/receipt latency.
- Quota/throttle signals.
- Sample correlation IDs đã mask.

Không gửi OTP, password hoặc full customer data qua kênh hỗ trợ không được phê duyệt.

## 29. Post-incident review và cải tiến

Sau khi delivery phục hồi, cần xác định failure nằm ở đâu và liệu các security controls có bị ảnh hưởng.

### 29.1. Timeline cần giữ

- Challenge created.
- Enqueued/dequeued.
- Provider request/response.
- Carrier submission/receipt.
- Callback received/processed.
- OTP expiry/verification.
- User impact start/end.
- Retry/failover/config changes.
- Incident declaration/mitigation/recovery.

### 29.2. Câu hỏi review

- Queue age có cảnh báo trước khi OTP hết hạn không?
- Provider accepted có bị hiểu nhầm là delivered?
- DLR coverage có được phân đoạn theo route?
- Retry có tạo duplicate hoặc amplify provider load?
- Challenge stale có bị gửi sau resend/revoke?
- Callback pipeline có đủ health signals?
- Fallback có giữ assurance level?
- Có dấu hiệu SMS pumping/toll fraud?
- Support guidance có an toàn với pending/unknown states?

### 29.3. Corrective actions

Action có thể bao gồm:

- Thêm queue-age/TTL budget alert.
- Tách queue/priority.
- Cải thiện idempotency và status reconciliation.
- Bổ sung route/country dashboards.
- Kiểm thử failover và failback.
- Tăng callback authentication/monitoring.
- Cải thiện fraud/rate-limit controls.
- Bổ sung alternative factor enrollment.
- Cập nhật support/incident runbooks.

### 29.4. Không kết luận carrier là nguyên nhân chỉ vì DLR chậm

Kiểm tra event time, callback ingestion, provider route và handset semantics. Nếu evidence chưa đủ, ghi dependency suspected và làm rõ observability gap.

## 30. Case study: OTP đến trễ do queue backlog và carrier congestion

### 30.1. Tình huống

Trong một đợt traffic tăng, số MFA SMS requests tăng gấp nhiều lần bình thường. Consumer capacity không tăng kịp; một provider route đồng thời bị throttling. Queue oldest age tăng từ vài giây lên gần thời hạn OTP. Một nhóm users tại country X không nhận được mã kịp thời; users bấm resend nhiều lần làm backlog và cost tăng thêm.

**Signals giả định:**

| Signal | Baseline | During incident |
|---|---:|---:|
| Queue oldest age | 2 giây | 68 giây |
| Queue wait p95 | 1 giây | 42 giây |
| Provider API p95 | 450 ms | 2,8 giây |
| Provider throttling | 0,2% | 14% |
| DLR p95 | 8 giây | 55 giây |
| OTP expiry before dispatch | 0,1% | 9% |
| MFA completion | 98,5% | 83% |
| Resend rate | 3% | 19% |

Các số liệu chỉ là ví dụ để luyện phân tích; threshold thực tế phải dựa trên SLO, challenge lifetime và provider contract.

### 30.2. Triage

Nhóm xác nhận:

- Ảnh hưởng chủ yếu SMS OTP, không ảnh hưởng TOTP/passkey.
- Queue age tăng ở priority queue của SMS.
- Provider API latency/throttling tăng.
- Country X có DLR latency cao hơn các country khác.
- Callback ingestion lag vẫn ổn định, nên không phải mọi độ trễ đều nằm ở callback processor.

### 30.3. Quyết định

- IC được chỉ định và severity được đánh giá theo login/step-up impact.
- Messaging lead giảm retry concurrency và tách traffic theo priority.
- Provider liaison xác minh route congestion và quota.
- Fallback route được kiểm tra sender ID/country support trước khi canary.
- Authentication lead đảm bảo stale challenges không được dispatch.
- Security lead theo dõi resend bursts và destination anomalies.

### 30.4. Mitigation

1. Dừng retry storm bằng bounded backoff/jitter.
2. Scale consumer có kiểm soát khi provider capacity cho phép.
3. Drop/cancel expired or revoked jobs theo policy.
4. Canary một cohort nhỏ qua fallback route đã được phê duyệt.
5. Hướng dẫn users dùng factor alternative đã enroll.
6. Reconcile delivery unknown, tránh resend mù.

### 30.5. Recovery verification

Nhóm không chỉ nhìn queue depth. Họ xác nhận:

- Queue wait p95/p99 trở về budget.
- OTP expiry-before-dispatch giảm.
- Provider throttle và DLR latency cải thiện theo route.
- MFA completion phục hồi theo cohort.
- Resend rate giảm.
- Không có tăng bất thường duplicate SMS hoặc fraud signals.

### 30.6. Lessons

- Queue capacity phải được thiết kế theo burst và downstream quota.
- Provider acceptance không phải delivery confirmation.
- Queue age cần được so với OTP validity budget.
- Resend có thể khuếch đại incident.
- Failover phải được kiểm tra theo country/sender identity.
- Security controls cần giữ nguyên trong degraded mode.

## 31. Capacity planning và load testing

Queue và provider limits cần được biết trước incident, không chỉ khi backlog đã tăng.

### 31.1. Capacity model

Ước lượng:

- Peak challenge creation rate.
- Burst duration và concurrency.
- Average/percentile message processing time.
- Provider/route throughput quota.
- Carrier-specific throughput.
- Retry amplification.
- Callback volume.
- DLQ/reconciliation load.
- Headroom cho failover.

### 31.2. Queue drain estimate

Nếu backlog có B messages, sustainable processing rate là μ messages/second và enqueue rate là λ:

\[
\text{Net drain rate} = \mu - \lambda
\]

Chỉ khi μ lớn hơn λ thì backlog mới giảm. Ước lượng thời gian drain gần đúng:

\[
\text{Drain time} \approx \frac{B}{\mu - \lambda}
\]

Đây là mô hình đơn giản; cần tính retry, priority, partition imbalance, provider quota và variable processing time.

### 31.3. Load test cần đo end-to-end

- Queue wait.
- Provider acceptance/latency.
- DLR coverage/latency.
- OTP expiry.
- MFA completion.
- Retry/duplicate.
- Rate-limit behavior.
- Cost/quota.

Không chỉ benchmark broker throughput nếu bottleneck thực tế nằm ở carrier/provider.

### 31.4. Failure injection có kiểm soát

Mô phỏng:

- Provider 429/5xx/timeouts.
- Delayed/missing callbacks.
- Carrier route latency.
- Consumer crash/rebalance.
- Queue burst.
- Duplicate/out-of-order callbacks.
- Clock skew.
- DLQ growth.

Test trong sandbox/staging hoặc game day đã được phê duyệt; không tạo traffic giả tới số điện thoại thật ngoài phạm vi cho phép.

## 32. Quản lý thay đổi đối với route, template và retry policy

Một thay đổi nhỏ có thể ảnh hưởng delivery ở một quốc gia hoặc carrier cụ thể.

### 32.1. Change record

Ghi:

- Provider/route/country scope.
- Sender ID/template.
- Retry/backoff/quota settings.
- Expected delivery behavior.
- Fallback/rollback.
- Monitoring signals.
- Owner/approver.
- Start/end window.

### 32.2. Pre-deployment checks

- Provider/carrier support đã xác minh?
- Template/content registration đúng?
- Rate/quota phù hợp?
- Callback signature/endpoint hoạt động?
- Challenge TTL và queue freshness logic được kiểm thử?
- Idempotency/failover behavior được kiểm thử?
- Security/fraud controls giữ nguyên?

### 32.3. Canary và rollout

Rollout theo country/route/cohort nhỏ, kiểm tra:

- Acceptance và delivery latency.
- DLR coverage.
- OTP expiry.
- MFA completion.
- Resend/duplicate.
- Cost/throttling.

### 32.4. Rollback

Rollback phải biết route nào đang sở hữu delivery intent, tránh gửi lại cùng challenge qua primary và fallback. Xác minh active attempts trước khi chuyển route.

## 33. Những anti-pattern trong vận hành MFA notification

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Provider accepted = delivered | Đánh giá sai user outcome. | Tách provider acceptance, DLR và verification. |
| Chỉ theo queue depth | Bỏ sót message cũ gần expiry. | Queue age p95/p99 và oldest age. |
| Retry vô hạn | Retry storm, duplicate, chi phí tăng. | Backoff, jitter, max attempts và retry budget. |
| Resend cùng OTP sau khi stale | User nhận mã hết hạn. | Freshness check, revoke/supersede policy. |
| Failover ngay khi timeout | Duplicate send qua nhiều provider. | Status reconciliation và idempotency. |
| Replay DLQ không kiểm tra expiry | Gửi challenge hết hạn. | Validate state/TTL trước re-drive. |
| Scale consumer khi provider throttling | Làm downstream quá tải hơn. | Kiểm tra quota và route capacity. |
| Một queue cho mọi traffic | Bulk/tenant burst ảnh hưởng MFA. | Priority/isolation/fairness. |
| Không đo DLR coverage | So sánh route sai. | Báo coverage và unknown riêng. |
| Dùng full phone number làm metric label | Cardinality cao và lộ PII. | Mask/pseudonymize; aggregate labels. |
| Log OTP plaintext | Lộ credential. | Không log OTP; access/retention tối thiểu. |
| Fallback sang password-only | Hạ assurance không kiểm soát. | Alternative factor đã enroll hoặc exception có authority. |
| Không giám sát SMS pumping | Cost/fraud tăng. | Multi-dimensional rate limit và anomaly detection. |
| Không phân biệt callback delay | Chẩn đoán nhầm carrier outage. | Event time, received time, processed time. |
| Đóng incident khi queue depth giảm | MFA completion có thể chưa phục hồi. | Verify end-to-end outcome theo cohort. |

## 34. Checklist vận hành hàng ngày

### Queue và clocks

- [ ] Queue oldest age và p95/p99 wait nằm trong budget?
- [ ] Enqueue/dequeue rate ổn định?
- [ ] Consumer healthy và partition distribution hợp lý?
- [ ] Expired-before-dispatch không tăng?
- [ ] Retry/DLQ/unknown outcomes có owner?

### Provider và telecom

- [ ] Provider API latency/error/throttle bình thường?
- [ ] DLR coverage và callback lag ổn định?
- [ ] Route/country/carrier anomalies được theo dõi?
- [ ] Quota/cost headroom đủ?
- [ ] Sender ID/template registration không thay đổi ngoài kế hoạch?

### Authentication và security

- [ ] MFA completion rate theo factor/cohort đạt SLO?
- [ ] OTP expiry/replay/attempt limits hoạt động?
- [ ] Resend và SMS pumping signals được giám sát?
- [ ] OTP/PII không xuất hiện trong logs/metrics?
- [ ] Alternative factors và recovery flows hoạt động theo policy?

### Incident readiness

- [ ] Provider/route owners và escalation contacts còn hiệu lực?
- [ ] Fallback đã được test?
- [ ] Runbook/stop conditions/rollback cập nhật?
- [ ] Callback credentials/certificates còn hạn?
- [ ] Dashboard và alerts có heartbeat/no-data checks?

## 35. Bài tập tự kiểm tra và đáp án

### Bài 1 — Provider accepted

SMS API trả HTTP 202. Có thể thông báo người dùng đã nhận OTP không?

**Đáp án:** Không. Chỉ biết provider đã accept request theo API contract; cần DLR/user completion evidence riêng.

### Bài 2 — Queue age

Queue depth thấp nhưng oldest message age vượt phần lớn OTP validity window. Điều này có thể nói lên điều gì?

**Đáp án:** Một số message bị starvation hoặc partition/priority stuck. Queue age và expiry budget quan trọng hơn depth đơn lẻ.

### Bài 3 — Retry timeout

Provider call timeout nhưng không rõ provider đã nhận request. Có nên gửi lại ngay qua provider thứ hai?

**Đáp án:** Không. Reconcile status/idempotency trước; nếu vẫn unknown, áp dụng policy tránh duplicate và bảo vệ challenge expiry.

### Bài 4 — DLR delayed

DLR callback tới chậm 40 giây nhưng provider event time cho thấy carrier báo delivered sau 5 giây. Độ trễ nằm ở đâu?

**Đáp án:** Có thể callback ingestion/processing delay; so sánh event_at, received_at và processed_at.

### Bài 5 — OTP gần expiry

Message đã chờ queue gần hết validity. Có nên kéo dài expiry tự động?

**Đáp án:** Không mặc định. Kiểm tra freshness, hủy message stale và yêu cầu challenge mới theo policy/rate limit; không mở rộng cửa sổ tấn công để che backlog.

### Bài 6 — Carrier outage

Provider API bình thường nhưng DLR latency tăng tại một country. Nên kiểm tra gì?

**Đáp án:** Route/carrier/SMSC, roaming/interconnect, sender ID, quota và DLR semantics theo country; không kết luận provider API khỏe nghĩa là delivery khỏe.

### Bài 7 — Callback outage

MFA completion vẫn bình thường nhưng DLR callbacks biến mất. Có phải SMS delivery outage không?

**Đáp án:** Chưa thể kết luận. Kiểm tra callback endpoint, certificate, webhook queue và provider status lookup; có thể là observability outage.

### Bài 8 — Retry amplification

Provider trả 429 nhưng consumer tăng concurrency và retry nhanh. Hậu quả?

**Đáp án:** Có thể làm throttling/backlog nặng hơn. Áp backoff/jitter, retry budget, circuit breaker và route capacity checks.

### Bài 9 — DLQ replay

DLQ có OTP challenge đã hết hạn. Có được re-drive?

**Đáp án:** Không. Hủy job stale; user cần challenge mới theo policy.

### Bài 10 — Duplicate callbacks

Callback delivered đến trước callback sent. State processor nên làm gì?

**Đáp án:** Lưu event history, áp transition ordering/idempotency; không để callback cũ ghi đè trạng thái mới.

### Bài 11 — MFA completion

Provider delivery rate 99% nhưng MFA completion chỉ 70%. Có thể kết luận carrier là nguyên nhân?

**Đáp án:** Không. Kiểm tra user behavior, expiry, UX, challenge binding, verification failures, fraud controls và factor mix.

### Bài 12 — SMS pumping

Requests tăng đột biến tới một số quốc gia, chi phí tăng nhưng verified sessions không tăng. Cần làm gì?

**Đáp án:** Kích hoạt fraud/security investigation, multi-dimensional rate limits, kiểm tra destination/route anomalies và phối hợp provider.

### Bài 13 — SIM swap

SMS được giao thành công sau khi user báo số điện thoại vừa bị chuyển SIM. Có thể coi MFA an toàn không?

**Đáp án:** Không. Delivery không chứng minh người nhận hợp lệ. Áp dụng risk policy, step-up bằng factor mạnh hơn hoặc account recovery controls.

### Bài 14 — Factor fallback

SMS route lỗi. Có nên tự động cho đăng nhập bằng password-only?

**Đáp án:** Không. Dùng alternative factor đã enroll hoặc exception có risk authority, scope, expiry và audit.

### Bài 15 — Queue scaling

Queue backlog tăng nhưng provider quota đã chạm giới hạn. Scale thêm consumer có giải quyết không?

**Đáp án:** Không nhất thiết; có thể tăng throttling. Giảm retry/concurrency, phân loại traffic, làm việc với provider và dùng fallback đã phê duyệt.

### Bài 16 — DLR coverage

Route A có DLR đầy đủ, route B chỉ trả acceptance. Có thể so sánh delivery rate bằng cùng denominator không?

**Đáp án:** Không. Semantics/coverage khác nhau; báo acceptance và delivery metrics riêng, ghi rõ unknown coverage.

### Bài 17 — Clock skew

OTP verifier dùng client timestamp để chấp nhận code đã hết hạn. Rủi ro?

**Đáp án:** Client time không authoritative và có thể bị thao túng. Dùng server-side trusted time, expiry policy và kiểm soát clock skew.

### Bài 18 — Data privacy

Operator muốn thêm full phone number vào Prometheus label để tìm lỗi theo user. Có nên không?

**Đáp án:** Không. Cardinality và privacy risk cao. Dùng masked/pseudonymous references trong access-controlled logs, aggregate metrics theo route/cohort.

### Bài 19 — Recovery verification

Queue depth giảm về 0 nhưng MFA completion vẫn thấp. Incident đã resolved chưa?

**Đáp án:** Chưa. Kiểm tra provider/carrier delivery, callback lag, expiry, verification và user outcome theo cohort.

### Bài 20 — Case tổng hợp

Queue oldest age tăng, provider throttling 14%, DLR chậm ở một country, resend rate tăng và OTP expiry-before-dispatch lên 9%. Ba ưu tiên đầu tiên?

**Đáp án:** (1) Kích hoạt incident và xác định user/factor/country impact; (2) giảm retry amplification, bảo vệ challenge freshness/rate limits và kiểm tra provider/route capacity; (3) áp fallback đã phê duyệt theo cohort, reconcile ambiguous sends và verify MFA completion. Không kéo dài OTP TTL hàng loạt hoặc hạ MFA xuống password-only.

## 36. Kết luận

Vận hành MFA notification cần quan sát toàn bộ hành trình từ challenge creation tới verification. Tách queue wait, provider API latency, carrier delivery latency, callback ingestion lag và user completion time; phân biệt provider accepted với delivery receipt và delivery receipt với authentication success.

Queue cần được quản lý bằng oldest age, backlog growth, consumer health, retry budget, DLQ và challenge freshness. Telecom dependencies cần được phân đoạn theo provider, route, country, carrier, roaming và sender identity. Failover phải có idempotency, route ownership, controlled rollout và verification để tránh duplicate SMS hoặc hạ assurance.

Security controls phải tồn tại xuyên suốt pipeline: không log OTP plaintext, bind challenge với session/purpose, enforce expiry bằng server time, consume one-time atomically, giới hạn attempts/resends, phát hiện SMS pumping và bảo vệ PII. Khi incident xảy ra, ưu tiên xác định user impact, định vị clock bị chậm, giữ nguyên MFA assurance và xác minh end-to-end completion trước khi tuyên bố phục hồi.

Các nguyên tắc này độc lập với ngôn ngữ lập trình. Chúng phụ thuộc vào threat model, protocol, identity policy, queue/provider semantics, operational ownership và evidence. Một dashboard xanh ở một tầng không thay thế bằng chứng rằng người dùng có thể xác thực an toàn và đúng hạn.
