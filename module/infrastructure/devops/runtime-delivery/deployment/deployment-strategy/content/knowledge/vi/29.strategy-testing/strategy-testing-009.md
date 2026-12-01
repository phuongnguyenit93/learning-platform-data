# Xác minh yêu cầu trùng lặp không tạo tác dụng phụ không mong muốn

> **Phạm vi bài học:** Kiểm thử chiến lược triển khai trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn xác minh một thao tác nghiệp vụ không bị thực hiện lặp khi request được gửi lại, client/gateway retry, worker nhận lại message hoặc nhiều phiên bản ứng dụng cùng xử lý trong Rolling Update, Blue-Green và Canary. Trọng tâm là idempotency, deduplication, concurrency, timeout không rõ kết quả, external side effect, quan sát và diễn tập lỗi.

## 1. Vì sao phải kiểm thử request trùng lặp?

Trong một hệ thống phân tán, cùng một yêu cầu có thể đến ứng dụng nhiều lần dù người dùng chỉ bấm một lần. Nguyên nhân thường gặp:

- Client timeout nhưng server đã xử lý xong; client gửi lại vì không nhận được response.
- Load Balancer, API Gateway, SDK hoặc service mesh retry request.
- Người dùng bấm nút nhiều lần hoặc mở hai tab cùng thực hiện một thao tác.
- Worker nhận lại message do ACK bị mất hoặc visibility timeout hết hạn.
- Pipeline retry một bước sau khi kết nối tới hệ thống đích bị ngắt.
- Trong rollout, request được retry và lần thử sau đi vào một phiên bản ứng dụng khác.
- Traffic replay, webhook redelivery hoặc event consumer phục hồi sau sự cố.

Nếu mỗi lần nhận request đều tạo một side effect mới, hệ thống có thể tạo hai đơn hàng, capture payment hai lần, gửi nhiều email, trừ kho nhiều lần hoặc cấp hai tài nguyên cho cùng một yêu cầu.

Ví dụ thanh toán:

~~~text
Client                  Checkout API             Payment provider
  |                          |                           |
  | POST /payments           |                           |
  | Idempotency-Key: K-123   |                           |
  |------------------------->|                           |
  |                          | Capture payment           |
  |                          |-------------------------->|
  |                          |           Success         |
  |                          |<--------------------------|
  |                     Commit result                    |
  |                          |                           |
  |          Response lost / network timeout             |
  X                          |                           |
  |                          |                           |
  | Retry same request       |                           |
  | Idempotency-Key: K-123   |                           |
  |------------------------->|                           |
  |                          | Return stored result      |
  |<-------------------------|                           |
  |                          |                           |
  |                 Only one capture                      |
~~~

Mục tiêu không phải ngăn mọi request trùng lặp xuất hiện. Mục tiêu là bảo đảm việc nhận hoặc xử lý lặp lại không tạo thêm tác dụng phụ ngoài ý muốn và caller nhận được kết quả nhất quán.

## 2. Phân biệt request trùng lặp, retry và thao tác nghiệp vụ trùng

Các khái niệm liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Duplicate request | Cùng một yêu cầu được gửi nhiều lần | Hai POST có cùng idempotency key |
| Retry | Gửi lại sau lỗi hoặc timeout | SDK gửi lại sau HTTP 503 |
| Redelivery | Message được broker giao lại | Consumer chưa ACK trước visibility timeout |
| Replay | Chủ động phát lại request/event đã lưu | Replay webhook sau incident |
| Duplicate business action | Hai request khác nhau nhưng cùng ý định nghiệp vụ | Hai tab cùng tạo một đơn hàng |
| Duplicate side effect | Một tác động bị thực hiện nhiều lần | Hai lần capture cùng payment intent |

Hai request có payload giống hệt chưa chắc là cùng một ý định. Người dùng có thể hợp lệ mua hai sản phẩm giống nhau trong hai đơn khác nhau. Ngược lại, hai request có payload khác nhau vẫn có thể là cùng một business operation nếu chúng cùng tham chiếu một checkout/payment intent.

Do đó, hệ thống cần một định danh thao tác nghiệp vụ ổn định, thay vì chỉ so sánh payload hoặc thời điểm request.

## 3. Idempotency là gì?

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng một định danh/đầu vào mà trạng thái cuối cùng tương đương với việc thực hiện một lần.

Ví dụ:

- Đặt trạng thái subscription thành ACTIVE là thao tác có thể idempotent nếu cùng target state.
- Đặt cấu hình replica count bằng 4 là thao tác desired-state có thể lặp.
- Tạo payment mới thường không idempotent nếu mỗi lần gọi đều tạo một charge.
- Cộng thêm 100 vào balance không idempotent nếu lặp hai lần.
- Ghi nhận một event theo event ID có thể idempotent nếu consumer deduplicate.

HTTP method có semantics hữu ích nhưng không thay thế idempotency nghiệp vụ:

| Method | Semantics thông dụng | Lưu ý |
| --- | --- | --- |
| GET | Safe và idempotent | Không được tạo business side effect |
| PUT | Idempotent theo semantics HTTP | Lặp lại cùng trạng thái đích không tạo thêm tác động |
| DELETE | Idempotent theo semantics HTTP | Lần sau có thể trả response khác nhưng trạng thái đích vẫn tương đương |
| POST | Không mặc định idempotent | Cần contract hoặc idempotency key cho thao tác tạo/charge |
| PATCH | Không mặc định idempotent | Phụ thuộc nội dung patch và cách áp dụng |

Một endpoint POST có thể được thiết kế idempotent ở cấp ứng dụng. Một endpoint PUT vẫn có thể gây side effect ngoài ý muốn nếu mỗi lần gọi đều gửi email hoặc phát event mới mà không deduplicate.

## 4. Idempotency key và business operation ID

Idempotency key là định danh do client hoặc hệ thống gọi tạo ra cho một thao tác logic. Mọi lần retry của cùng thao tác phải dùng lại cùng key.

Ví dụ:

~~~http
POST /v1/payments
Idempotency-Key: pay-intent-7f9a
Content-Type: application/json

{
  "order_id": "order-842",
  "amount": 125000,
  "currency": "VND"
}
~~~

Server lưu key cùng scope, payload fingerprint, trạng thái xử lý và kết quả. Khi request cùng key đến lần nữa, server trả kết quả đã lưu hoặc trạng thái đang xử lý thay vì thực hiện side effect lần nữa.

### 4.1. Key phải đại diện cho một ý định nghiệp vụ

Key cần được tạo trước lần gửi đầu tiên và giữ nguyên qua retry. Không tạo UUID mới cho mỗi attempt. Nếu mỗi lần retry dùng key mới, server sẽ xem đó là các thao tác khác nhau.

Với payment, key có thể gắn với payment intent hoặc order payment operation. Với tạo đơn, key có thể gắn với checkout submission. Với webhook, event ID từ sender thường là định danh deduplication phù hợp.

### 4.2. Phạm vi key

Không nên chỉ dùng key toàn cục mà thiếu scope. Một record thường cần kết hợp:

- Tenant/account hoặc principal.
- Operation/endpoint.
- Idempotency key.
- API/business operation version nếu semantics thay đổi có chủ đích.

Ví dụ cùng key string có thể được hai tenant dùng độc lập. Scope giúp tránh xung đột và rò rỉ kết quả giữa người dùng.

### 4.3. Không dùng request ID hoặc trace ID thay idempotency key

Request ID thường nhận diện một lần truyền tải; mỗi retry có thể có request ID mới. Trace ID cũng phục vụ observability và có thể được tạo lại theo từng attempt. Idempotency key nhận diện một business operation qua nhiều attempt.

Có thể liên kết request ID, trace ID và idempotency key trong log, nhưng không nhầm vai trò của chúng.

## 5. Quy trình xử lý idempotency phía server

Một triển khai điển hình có các bước:

1. Xác thực caller và xác định tenant/principal.
2. Parse, validate request.
3. Tính payload fingerprint theo canonical representation.
4. Atomically claim idempotency key trong scope.
5. Nếu key đã COMPLETED và payload khớp, trả kết quả đã lưu.
6. Nếu key đang IN_PROGRESS, chờ có giới hạn hoặc trả trạng thái đang xử lý.
7. Nếu key tồn tại với payload khác, từ chối theo contract.
8. Nếu key mới, thực hiện business operation và side effect theo transaction/workflow.
9. Lưu kết quả cuối cùng gắn với key.
10. Trả response có thể được replay cho các lần retry.

~~~text
Request + Idempotency-Key
          |
          v
  Authenticate / validate
          |
          v
  Compute payload fingerprint
          |
          v
  Atomic key claim / lookup
          |
      +---+------------------+
      |                      |
  New key                Existing key
      |                      |
      v                +-----+----------+
  Mark IN_PROGRESS     |                |
      |             COMPLETED        IN_PROGRESS
      v                |                |
  Execute once         v                v
      |             Replay result    Wait / 202 /
      v             if fingerprint   bounded retry
  Commit result       matches
      |
      v
  Mark COMPLETED
      |
      v
  Return response
~~~

### 5.1. Claim phải atomic

Hai request đồng thời có thể cùng kiểm tra “key chưa tồn tại” rồi cả hai cùng thực hiện side effect nếu thao tác kiểm tra và ghi không nguyên tử.

Dùng unique constraint/transaction/atomic insert hoặc cơ chế lock phù hợp. Chỉ một request được quyền chuyển key mới sang IN_PROGRESS. Request còn lại phải quan sát trạng thái đã được claim.

### 5.2. Lưu kết quả có thể replay

Kết quả cần lưu đủ để trả response nhất quán: status, business resource ID, response body hoặc reference có thể tái dựng an toàn, cùng metadata cần thiết. Không lưu dữ liệu nhạy cảm dư thừa nếu không cần.

Nếu lần đầu tạo order thành công nhưng response mất, retry phải nhận cùng order ID thay vì tạo order mới.

### 5.3. Payload fingerprint

Cùng key nhưng payload khác cần được xử lý rõ ràng. Ví dụ key K-123 lần đầu dùng amount 125000, lần sau dùng amount 150000. Server không nên âm thầm trả kết quả cũ hoặc thực hiện charge mới.

Thông thường trả conflict/error theo API contract, ghi audit và không thực hiện side effect. Canonicalization phải ổn định: thứ tự field JSON, default, đơn vị và kiểu dữ liệu không nên làm cùng request bị hiểu thành hai fingerprint khác nhau.

## 6. Trạng thái IN_PROGRESS, COMPLETED và UNKNOWN

Không phải mọi request đều kết thúc ngay. Cần mô hình trạng thái rõ:

| Trạng thái | Ý nghĩa | Hành vi khi nhận duplicate |
| --- | --- | --- |
| NEW | Chưa có operation record | Claim và xử lý |
| IN_PROGRESS | Một attempt đang sở hữu operation | Chờ có giới hạn hoặc trả trạng thái |
| COMPLETED | Side effect và kết quả đã được ghi nhận | Replay kết quả |
| FAILED_FINAL | Lỗi vĩnh viễn đã được xác định | Trả kết quả lỗi đã lưu theo contract |
| RETRYABLE | Có thể thử lại an toàn | Retry theo cùng operation/key sau reconcile |
| UNKNOWN | Không biết hệ thống ngoài đã thực hiện hay chưa | Reconcile trước khi gọi lại |
| EXPIRED | Hết thời gian lưu dedupe record | Chỉ xử lý lại theo policy và business identity |

### 6.1. Không giải phóng key ngay khi timeout

Nếu server timeout khi gọi payment provider, không được xóa key và cho request retry thực hiện charge mới. Provider có thể đã capture thành công nhưng response bị mất.

Giữ trạng thái UNKNOWN, query provider bằng operation/provider reference hoặc retry với cùng idempotency key nếu provider hỗ trợ.

### 6.2. Lease và worker crash

Nếu worker giữ key IN_PROGRESS rồi crash, record có thể bị kẹt. Dùng lease/heartbeat hoặc recovery policy:

- Có owner/attempt ID.
- Có thời điểm bắt đầu và lease expiry.
- Chỉ owner hợp lệ được finalize.
- Recovery worker kiểm tra side effect trước khi reclaim.
- Không xem lease hết hạn là bằng chứng side effect chưa xảy ra.

### 6.3. Kết quả lỗi cũng cần semantics

Nếu request đầu thất bại do validation, có thể lưu lỗi cuối cùng và replay. Nếu thất bại do dependency transient trước khi có side effect, có thể cho retry theo policy. Phân biệt permanent failure, retryable failure và unknown outcome.

## 7. Chống race condition khi hai request đến cùng lúc

Kiểm thử tuần tự chưa đủ. Lỗi duplicate thường xuất hiện khi hai request cùng đọc trạng thái key gần như đồng thời.

Ví dụ triển khai sai:

~~~text
Request A: SELECT key -> not found
Request B: SELECT key -> not found
Request A: create payment
Request B: create payment
Request A: INSERT key
Request B: INSERT key fails (too late)
~~~

Unique constraint có thể chặn record trùng nhưng không tự thu hồi payment đã tạo bởi request B.

Thiết kế an toàn cần claim key trước side effect:

~~~text
Request A: atomic INSERT key -> IN_PROGRESS (success)
Request B: atomic INSERT key -> conflict
Request A: execute business operation once
Request B: read IN_PROGRESS / wait
Request A: commit result -> COMPLETED
Request B: replay same result
~~~

### 7.1. Test concurrency

- Gửi nhiều request cùng key đồng thời.
- Dùng barrier để tăng khả năng race.
- Gửi cùng payload và cùng tenant.
- Kiểm tra chỉ một business resource được tạo.
- Kiểm tra side effect count đúng một.
- Kiểm tra các response có cùng resource/result semantics.
- Lặp lại với process restart hoặc database failover.

### 7.2. Atomicity giữa record và business write

Nếu idempotency record và business state nằm cùng database, có thể dùng transaction phù hợp để commit đồng thời. Nếu side effect ở hệ thống ngoài, cần workflow/outbox/provider idempotency; không thể giả định một database transaction bao trùm payment gateway, email và message broker.

## 8. External side effect: payment, email, webhook và provisioning

Một thao tác có thể tạo nhiều side effect khác nhau:

- Insert order vào database.
- Capture payment ở provider.
- Publish OrderCreated event.
- Gửi email xác nhận.
- Reserve inventory.
- Gọi partner webhook.
- Tạo cloud resource.

Deduplicate request ở API layer chưa chắc deduplicate được từng side effect. Cần định danh và idempotency ở mỗi boundary.

| Side effect | Cách bảo vệ |
| --- | --- |
| Database row | Unique business key/transaction |
| Payment capture | Provider idempotency key và reconciliation |
| Event publish | Transactional outbox + event ID |
| Event consume | Inbox/dedup store theo event ID |
| Email/notification | Notification operation ID và provider support nếu có |
| Inventory reservation | Reservation ID và state transition có điều kiện |
| Webhook | Delivery ID, receiver deduplication và retry contract |
| Cloud resource | Stable resource name/operation ID và desired-state reconcile |

### 8.1. Transactional outbox

Nếu order commit thành công nhưng publish event thất bại, retry có thể publish event hai lần nếu không có outbox identity. Transactional outbox ghi business update và event record trong cùng transaction; publisher có thể gửi lại nhưng event ID giữ nguyên để consumer deduplicate.

### 8.2. Inbox/dedup ở consumer

Consumer ghi nhận event ID đã xử lý. Việc claim event ID và cập nhật business state nên nằm trong cùng transaction khi cùng database. Nếu ACK bị mất, redelivery sẽ thấy event đã hoàn tất và không lặp side effect.

### 8.3. Không hứa exactly-once một cách chung chung

Trong hệ thống phân tán, message có thể được giao at-least-once và response có thể mất. Thay vì tuyên bố toàn hệ thống exactly-once, thiết kế mỗi boundary có idempotency, deduplication, transactional state và reconciliation. Có thể đạt một side effect hiệu dụng một lần trong phạm vi được định nghĩa, nhưng phải nêu rõ boundary và failure assumptions.

## 9. Duplicate request trong Rolling Update, Blue-Green và Canary

Triển khai nhiều phiên bản làm tăng khả năng một business operation đi qua nhiều instance/version.

### 9.1. Rolling Update

Request đầu có thể đến Pod v1, retry sau đó đến Pod v2. Nếu mỗi version có dedup store riêng hoặc cách tạo key khác nhau, request retry có thể tạo side effect lần hai.

Cần:

- Dùng chung idempotency store hoặc store có consistency phù hợp.
- Giữ key scope/format ổn định giữa v1 và v2.
- Tương thích schema của idempotency record.
- Kiểm tra v1 và v2 hiểu trạng thái IN_PROGRESS/COMPLETED giống nhau.
- Không retire record cũ trong khi retry window còn hiệu lực.

### 9.2. Blue-Green

Blue và Green có thể cùng nhận traffic trong giai đoạn cutover/drain. Nếu retry chuyển từ Green về Blue, hai pool phải nhận diện cùng business operation. Không dùng version làm một phần key nếu điều đó khiến cùng thao tác thành hai key khác nhau.

Nếu hai môi trường dùng database/dedup store riêng, cần cơ chế đồng bộ hoặc routing affinity đã được chứng minh. Không giả định chuyển traffic sẽ mang theo idempotency state.

### 9.3. Canary

Một request đầu đến candidate, retry có thể đến stable hoặc ngược lại. Candidate không được tự tạo namespace dedupe tách biệt làm mất khả năng nhận diện operation đã xử lý bởi stable.

Phân đoạn metric theo version để tìm lỗi, nhưng giữ idempotency identity ở cấp business operation xuyên version.

### 9.4. Rollback và mixed-version

Rollback code không xóa idempotency records hoặc event đã tạo. Version cũ phải đọc được record do version mới ghi. Nếu schema record thay đổi, dùng expand–migrate–contract và kiểm thử compatibility trước rollout.

## 10. Idempotency key, retention và TTL

Deduplication chỉ hiệu quả trong thời gian record còn được giữ. TTL phải dài hơn cửa sổ retry/replay thực tế.

Xét:

- Client retry policy.
- API Gateway/SDK retry window.
- Queue retention và redelivery delay.
- Webhook sender retry schedule.
- Job retry và manual replay window.
- Thời gian incident phát hiện và khôi phục.
- Độ trễ batch/consumer.
- Quy định nghiệp vụ/audit.

Nếu payment key hết hạn sau 24 giờ nhưng webhook có thể redeliver sau 72 giờ, duplicate charge có thể xảy ra nếu provider không còn nhận ra key cũ.

### 10.1. TTL không nên ngắn hơn retry window

Đặt retention theo loại operation. Payment/order có thể cần lâu hơn cache invalidation hoặc thao tác không tạo side effect. Với business identity vĩnh viễn, unique constraint trên business resource có thể bổ sung bảo vệ sau khi idempotency cache hết TTL.

### 10.2. Dọn record an toàn

Cleanup job cần:

- Chỉ xóa record hết hạn theo policy.
- Không xóa IN_PROGRESS hoặc UNKNOWN chưa reconcile.
- Giữ audit reference cần thiết.
- Tránh xóa record đang được retry.
- Có batch size và rate limit.
- Có metric số record bị xóa và lỗi cleanup.

### 10.3. Key reuse

Nếu caller tái sử dụng key cho một business operation mới, server có thể trả kết quả cũ. Contract phải yêu cầu key mới cho intent mới và scope key rõ ràng. Với thao tác tạo order/payment, business ID/intent ID có thể là ràng buộc bổ sung.

## 11. Kiểm thử timeout sau commit và kết quả UNKNOWN

Đây là tình huống cần có trong test suite vì nó mô phỏng lỗi phổ biến nhất:

~~~text
1. Server nhận request K-123
2. Server claim idempotency key
3. Server commit order/payment operation
4. Response bị mất trước khi client nhận
5. Client timeout
6. Client retry K-123
7. Server trả kết quả đã commit
8. Side effect count vẫn bằng 1
~~~

Cần test nhiều điểm cắt:

- Timeout trước khi claim key.
- Crash sau claim nhưng trước business transaction.
- Crash trong transaction trước commit.
- Crash ngay sau commit nhưng trước response.
- External provider thành công nhưng response mất.
- Server ghi COMPLETED thất bại sau khi provider đã thành công.
- Client nhận response nhưng mất ACK ở tầng gọi phía trên.

Mỗi điểm cắt cần có recovery rule. Không được biến UNKNOWN thành FAILED chỉ để dễ retry.

### 11.1. Reconciliation

Khi kết quả không rõ:

1. Giữ operation ID và idempotency key.
2. Query business database.
3. Query provider hoặc external system bằng reference.
4. Kiểm tra outbox/inbox và event log.
5. Đối chiếu trạng thái cuối.
6. Chỉ retry nếu chứng minh chưa thực hiện hoặc downstream đảm bảo idempotency.
7. Ghi reconciliation result và actor.

## 12. Kiểm thử duplicate ở nhiều lớp

Một bài test đầy đủ cần xác định duplicate xuất hiện ở đâu:

| Lớp | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| UI/client | Double click, retry sau timeout | Client giữ nguyên operation key |
| SDK | Retry 429/5xx/timeout | Không tạo key mới cho cùng operation |
| API Gateway/LB | Retry upstream hoặc failover | Backend dedup được |
| Application | Hai handler cùng nhận request | Atomic claim |
| Database | Concurrent insert/update | Unique constraint/transaction |
| Queue | Message redelivery | Consumer inbox/dedup |
| External provider | Timeout sau khi provider xử lý | Provider idempotency/reconcile |
| Deployment | Request retry qua version khác | Shared contract/store |
| Region failover | Retry sang region khác | Dedupe consistency/fencing |
| Manual replay | Operator replay event/request | Giữ event/operation ID gốc |

Không chỉ test bằng cách gửi hai request nối tiếp vào một Pod. Phải kiểm tra các đường đi có thể xảy ra trong production.

## 13. Thiết kế test oracle: làm sao biết side effect chỉ xảy ra một lần?

HTTP response 200 không chứng minh không có duplicate. Cần quan sát trạng thái và side effect ở nơi tạo ra chúng.

Một test oracle có thể xác minh:

- Số business resource được tạo theo operation ID.
- Số payment capture/authorization tại provider sandbox.
- Số event ID được publish.
- Số lần consumer áp dụng business transition.
- Số notification được tạo/gửi.
- Số inventory reservation.
- Số cloud resource tương ứng.
- Response replay có cùng resource ID và outcome.
- Audit log có đủ attempt nhưng chỉ một successful effect.

Ví dụ expected result:

~~~json
{
  "operation_id": "checkout-submit-842",
  "request_attempts": 4,
  "idempotency_claims": 1,
  "orders_created": 1,
  "payment_captures": 1,
  "order_created_events": 1,
  "notifications": 1,
  "final_status": "COMPLETED"
}
~~~

Attempt count có thể lớn hơn một; business effect count phải đúng theo contract. Nếu notification được thiết kế at-least-once, test phải kiểm tra dedupe ở notification provider/consumer thay vì chỉ đếm lần gọi API nội bộ.

## 14. Observability cho duplicate và idempotency

Metric và log cần giúp phân biệt retry bình thường, duplicate được deduplicate thành công và lỗi duplicate side effect.

Metric gợi ý:

| Metric | Ý nghĩa |
| --- | --- |
| idempotency_requests_total | Tổng request có idempotency contract |
| idempotency_replays_total | Số lần trả lại kết quả đã lưu |
| idempotency_in_progress_total | Request gặp operation đang xử lý |
| idempotency_payload_conflicts_total | Cùng key nhưng payload khác |
| idempotency_claim_conflicts_total | Request thua atomic claim |
| idempotency_unknown_outcomes_total | Operation chưa xác định kết quả |
| duplicate_business_effects_total | Side effect trùng được phát hiện |
| webhook_redeliveries_total | Webhook redelivery |
| message_redeliveries_total | Message redelivery |
| reconciliation_required_total | Operation cần đối soát |

Structured log nên ghi:

- operation ID;
- idempotency key đã được hash/tokenize theo policy;
- tenant scope không nhạy cảm;
- request attempt number;
- service version/revision;
- result state;
- downstream reference ID;
- replay/dedup decision;
- trace/correlation ID.

Không log raw secret, payment credential hoặc PII không cần thiết. Không dùng idempotency key tùy ý làm metric label nếu cardinality cao. Dùng logs/traces cho định danh chi tiết, metric dùng label có giới hạn.

### 14.1. Alert theo side effect, không chỉ theo duplicate count

Duplicate được deduplicate thành công có thể là hoạt động bình thường. Alert khi:

- Duplicate business effect > 0.
- Payload conflict tăng đột biến.
- UNKNOWN tồn đọng quá lâu.
- IN_PROGRESS vượt lease bất thường.
- Provider idempotency conflict/error tăng.
- Event consumer xử lý cùng event ID nhiều lần mà không deduplicate.
- Side effect count không khớp business operation count.

## 15. Bộ test bắt buộc trước release

| Test case | Input | Kết quả mong đợi |
| --- | --- | --- |
| Sequential duplicate | Cùng key, cùng payload, gửi hai lần | Một side effect, response replay |
| Concurrent duplicate | N request cùng key đồng thời | Một owner, một side effect |
| Same key, different payload | Cùng key nhưng amount/order khác | Conflict, không thêm side effect |
| Different keys | Hai business intent khác nhau | Hai operation độc lập |
| Timeout after commit | Server commit rồi mất response | Retry cùng key trả kết quả cũ |
| Crash after claim | Process chết khi IN_PROGRESS | Recovery không tạo side effect thứ hai |
| Provider timeout | Provider có thể đã xử lý | UNKNOWN và reconcile |
| Message redelivery | Cùng event ID giao nhiều lần | Consumer áp dụng một lần |
| Cross-version retry | Attempt đầu v1, retry v2 | Một business operation |
| Cross-region retry | Attempt ở region A, retry region B | Dedup theo consistency contract |
| TTL boundary | Retry trước/sau expiry | Hành vi đúng retention policy |
| Tenant isolation | Hai tenant dùng cùng key string | Không đọc/ghi chéo kết quả |
| Key reuse | Key cũ dùng cho intent mới | Bị từ chối hoặc theo contract rõ |
| Replay after rollback | Replay event sau khi đổi version | Không lặp side effect |
| Partial multi-effect | Order commit, notification lỗi | Resume notification, không tạo order mới |

## 16. Tích hợp kiểm thử với deployment strategy

### 16.1. Rolling Update

- Chạy duplicate test khi v1 và v2 cùng tồn tại.
- Gửi attempt đầu đến v1 và retry đến v2.
- Kiểm tra shared idempotency store và schema compatibility.
- Kiểm tra Pod drain không làm mất operation đang IN_PROGRESS.
- Chỉ tăng rollout khi duplicate side effect bằng 0.

### 16.2. Blue-Green

- Gửi request đầu vào Green, retry vào Blue sau khi route rollback.
- Kiểm tra Blue đọc được operation record do Green tạo.
- Nếu dedupe store riêng, chứng minh replication/fencing hoạt động.
- Kiểm tra event/queue consumer không bị hai pool cùng xử lý ngoài policy.
- Giữ Blue trong rollback window đủ dài để retry/replay hợp lệ.

### 16.3. Canary

- Gửi cùng operation qua stable và candidate.
- Cố ý tạo retry khiến attempt chuyển version.
- So sánh duplicate rate, side effect count và business success.
- Không promote chỉ dựa trên HTTP 2xx.
- Abort nếu phát hiện duplicate charge/order/reservation.

### 16.4. Recreate

- Dừng và khởi động lại service trong lúc có operation IN_PROGRESS.
- Kiểm tra operation record còn bền vững.
- Kiểm tra worker lease và recovery.
- Retry request sau restart bằng cùng key.
- Xác minh không tạo side effect mới.

## 17. Runbook khi phát hiện duplicate side effect

1. Dừng hoặc hạn chế đường tạo side effect nếu lỗi còn tiếp diễn.
2. Xác định operation ID, idempotency key, tenant và release version.
3. Tìm các request attempt, trace và downstream reference.
4. Kiểm tra database, outbox/inbox, queue và provider state.
5. Xác định side effect nào đã xảy ra thật.
6. Không retry bằng key mới.
7. Reconcile với hệ thống ngoài.
8. Thực hiện compensation theo nghiệp vụ nếu cần.
9. Sửa idempotency/transaction/race condition.
10. Chạy lại duplicate, concurrency và timeout tests.
11. Triển khai fix theo Canary/Blue-Green với guardrail.
12. Theo dõi duplicate side effect và đóng incident khi reconciliation hoàn tất.

### 17.1. Đặt mục tiêu phục hồi

- **RTO:** đo thời gian từ lúc phát hiện duplicate side effect đến khi dừng được nguồn phát sinh, xác định trạng thái các operation đang UNKNOWN, đối soát với hệ thống ngoài và xác minh request mới đã an toàn. RTO không chỉ là thời gian rollback image hoặc chuyển traffic.
- **RPO:** xác định mức mất dữ liệu nghiệp vụ có thể chấp nhận. Với payment/order/event đã commit, ưu tiên bảo toàn operation ID, provider reference và audit trail; không xóa record chỉ để làm số liệu duplicate trở về 0.
- Ghi số operation cần reconciliation, thời gian xử lý, side effect đã xác nhận và compensation đã thực hiện. Chỉ đóng incident khi dữ liệu và external state đã được đối chiếu.

Compensation không xóa lịch sử hành động cũ. Refund là một giao dịch mới bù cho capture; cancellation là một trạng thái nghiệp vụ mới. Ghi audit và idempotency cho cả thao tác compensation.

## 18. Bài thực hành: kiểm chứng checkout không tạo đơn hoặc charge trùng

### Mục tiêu

- Xây dựng endpoint tạo payment/order có idempotency key.
- Kiểm thử request lặp tuần tự và đồng thời.
- Mô phỏng timeout sau commit.
- Kiểm thử message redelivery và consumer deduplication.
- Chuyển attempt qua hai version trong rollout.
- Đối soát side effect ở database và payment sandbox.

### Điều kiện lab

- Checkout API chạy trong namespace sandbox.
- Database có bảng business operation và idempotency record.
- Payment provider sandbox hoặc mock có idempotency support.
- Queue/event broker thử nghiệm.
- Stable v1 và candidate v2.
- Load/test tool có thể gửi request song song.
- Dashboard/log theo operation ID và service version.
- Không dùng payment credential hoặc dữ liệu khách hàng production.

### Thực hành A — Sequential duplicate

1. Tạo một payment intent test.
2. Gửi POST với key K-100 và payload cố định.
3. Lưu response/resource ID.
4. Gửi lại cùng key và payload.
5. Xác minh server trả cùng payment/order result.
6. Đếm provider capture và business record; cả hai phải đúng một theo contract.

### Thực hành B — Concurrent race

1. Dùng barrier để gửi 20 request đồng thời với cùng key.
2. Giữ nguyên payload và tenant.
3. Kiểm tra atomic claim chỉ cấp một owner.
4. Kiểm tra các request còn lại nhận IN_PROGRESS hoặc replay result.
5. Xác minh chỉ có một order/payment side effect.
6. Lặp lại khi database connection bị reset và khi process restart.

### Thực hành C — Timeout sau commit

1. Cho server commit order/payment trong sandbox.
2. Chặn response hoặc ngắt kết nối trước khi client nhận.
3. Client timeout và retry bằng cùng key.
4. Kiểm tra operation record là COMPLETED hoặc được reconcile thành COMPLETED.
5. Xác minh response retry tham chiếu cùng resource ID.
6. Xác minh provider capture không tăng.

### Thực hành D — Cross-version retry

1. Deploy stable v1 và candidate v2 cùng chạy.
2. Gửi request đầu vào v1.
3. Làm mất response để kích hoạt retry.
4. Route retry sang v2.
5. Xác minh hai version dùng chung key scope và dedupe contract.
6. Kiểm tra v2 đọc được record do v1 tạo và ngược lại.
7. Thực hiện rollback routing rồi replay cùng request.
8. Xác minh side effect count vẫn bằng một.

### Thực hành E — Queue redelivery

1. Publish event OrderCreated với event ID cố định.
2. Consumer xử lý side effect và commit inbox record.
3. Giả lập ACK bị mất.
4. Broker redeliver cùng event.
5. Consumer nhận diện event đã xử lý.
6. Xác minh inventory/notification không bị áp dụng lần hai.
7. Thử consumer v1/v2 xử lý cùng event schema trong rollout.

### Thực hành F — Payload conflict và TTL

1. Gửi key K-200 với amount 100000.
2. Gửi lại K-200 với amount 120000.
3. Xác minh API trả conflict theo contract và không charge thêm.
4. Gửi operation mới với key K-201; xác minh đây là intent độc lập.
5. Thử retry trước/sau TTL.
6. Xác minh cleanup không xóa UNKNOWN hoặc IN_PROGRESS chưa reconcile.

### Nhật ký lab

| Kịch bản | Attempts | Business effect mong đợi | Version path | Kết quả |
| --- | ---: | ---: | --- | --- |
| Sequential duplicate | 2 | 1 | v1 → v1 | Replay |
| Concurrent duplicate | 20 | 1 | v1 | Một owner |
| Timeout after commit | 2 | 1 | v1 → v1 | Same resource ID |
| Cross-version retry | 2+ | 1 | v1 → v2 | Shared dedupe |
| Queue redelivery | 2 | 1 | worker v1/v2 | Inbox dedupe |
| Same key, new payload | 2 | 1 hoặc 0 lần mới | v2 | Conflict |
| New key, new intent | 1 | 1 intent mới | v2 | Independent operation |

Ghi operation ID, key reference, attempt count, release version, database row, provider reference, event ID và timestamp. Không lưu credential hoặc raw payment data trong log.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Tạo idempotency key mới cho mỗi retry | Server coi mỗi attempt là thao tác mới | Tạo key một lần cho business intent |
| Dùng trace ID làm idempotency key | Retry có trace mới và bypass dedupe | Tách correlation ID và operation key |
| Chỉ kiểm tra request tuần tự | Bỏ sót race condition | Test đồng thời với barrier |
| Check-then-insert không atomic | Hai request cùng thực hiện side effect | Atomic claim, unique constraint và transaction |
| Chỉ deduplicate ở API | Worker/provider vẫn tạo side effect trùng | Idempotency tại từng boundary |
| Xóa key khi timeout | Retry tạo charge/order lần hai | Giữ UNKNOWN và reconcile |
| TTL ngắn hơn retry/replay window | Duplicate xuất hiện sau khi record hết hạn | Retention theo retry policy |
| Mỗi version có dedupe store riêng | Retry qua version bypass idempotency | Shared store hoặc consistency contract |
| Gắn version vào idempotency key | Cùng operation thành key khác khi rollout | Key ổn định xuyên version |
| Cùng key nhưng payload khác vẫn xử lý | Một intent có hai semantics | Fingerprint và conflict |
| ACK message trước khi commit business state | Mất message khi consumer crash | Commit state/inbox rồi ACK |
| Publish event không có outbox identity | Retry publish event trùng | Transactional outbox và event ID |
| Coi HTTP 200 là không có duplicate | Side effect phía sau có thể đã lặp | Test oracle tại database/provider/consumer |
| Không đối soát external provider | Không biết charge đã xảy ra chưa | Provider reference và reconciliation |
| Compensation không idempotent | Refund/cancel cũng bị lặp | Operation ID riêng cho compensation |

## 20. Tự kiểm tra kiến thức

1. Vì sao duplicate request có thể xuất hiện dù người dùng chỉ gửi một lần?
2. Phân biệt request ID, trace ID và idempotency key.
3. Vì sao POST không tự có semantics idempotent?
4. Một idempotency key cần scope theo những thông tin nào?
5. Vì sao thao tác claim key phải atomic trước side effect?
6. Khi cùng key đến với payload khác, hệ thống nên xử lý thế nào?
7. Vì sao timeout sau commit phải được xem là UNKNOWN thay vì FAILED?
8. Làm thế nào để xử lý worker crash khi operation đang IN_PROGRESS?
9. Vì sao API deduplication chưa đủ cho payment, email và event?
10. Transactional outbox và inbox giải quyết phần nào của duplicate?
11. Vì sao không nên dùng version làm một phần idempotency key?
12. TTL của dedupe record phải liên hệ với retry/replay window ra sao?
13. Làm sao kiểm chứng chỉ có một side effect khi có 20 request đồng thời?
14. Những tình huống nào cần được kiểm thử khi rollout nhiều phiên bản?
15. Vì sao không nên tuyên bố exactly-once cho toàn hệ thống phân tán?

**Gợi ý đối chiếu:** (1) timeout, retry, redelivery, double click hoặc failover; (2) request/trace nhận diện lần truyền tải, idempotency key nhận diện business operation; (3) POST thường tạo resource hoặc side effect mới mỗi lần; (4) tenant/principal, operation scope và key; (5) ngăn hai owner cùng thực hiện trước khi side effect xảy ra; (6) trả conflict và không tạo side effect mới; (7) hệ thống ngoài có thể đã commit dù response mất; (8) lease/heartbeat và reconcile trước khi reclaim; (9) mỗi external boundary có thể retry độc lập; (10) outbox bảo đảm event gắn với transaction, inbox deduplicate consumer; (11) retry qua version khác phải nhận diện cùng operation; (12) dài hơn mọi cửa sổ retry, redelivery và manual replay được hỗ trợ; (13) đếm business resource và provider side effect, không chỉ response; (14) retry v1→v2, rollback, queue redelivery, shared store và schema compatibility; (15) delivery/reply có thể lặp, cần idempotency và reconciliation theo từng boundary.

---

**Nguyên tắc vận hành:** request trùng lặp là điều bình thường trong hệ thống có retry và message redelivery. Bảo vệ side effect bằng một business operation ID ổn định, atomic idempotency claim, kết quả có thể replay và deduplication tại từng external boundary. Kiểm thử cả request đồng thời, timeout sau commit, redelivery và retry đi qua nhiều version; chỉ tuyên bố an toàn khi business side effect count đã được xác minh ở nơi thực sự tạo ra tác động.
