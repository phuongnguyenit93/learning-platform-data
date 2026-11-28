# Message flow

Message flow là đường đi của thông điệp hoặc sự kiện từ thành phần phát sinh đến một hay nhiều thành phần nhận, bao gồm quá trình tạo, tuần tự hóa, truyền, định tuyến, lưu đệm, xếp hàng, xác thực, xử lý, retry, lưu trữ và xóa. Message có thể là request đồng bộ, event bất đồng bộ, command, webhook, notification, record trong stream, message trong queue hoặc dữ liệu trao đổi giữa các service.

Trong data flow và trust, message flow cho biết dữ liệu và chỉ thị nghiệp vụ vượt qua những ranh giới nào, ai có thể gửi hoặc nhận, broker nào trung chuyển, consumer nào thực thi và message được giữ lại bao lâu. Một queue nội bộ không tự động là vùng tin cậy. Nếu producer bị compromise, message có thể mang dữ liệu giả, command nguy hiểm hoặc payload độc hại đến nhiều consumer. Nếu broker hoặc consumer bị cấu hình sai, dữ liệu nhạy cảm có thể bị đọc, replay, chuyển tenant hoặc lưu lâu hơn mục đích ban đầu.

Mục tiêu là lập bản đồ producer, broker, topic/queue, routing, consumer, schema, identity, quyền, trust boundary và lifecycle của message. Cần xác định message nào được phép đi qua từng channel, ai được publish/subscribe, dữ liệu nào được chứa, cách bảo vệ integrity/confidentiality, semantics giao nhận, retry/replay, retention và bằng chứng audit. Bài học này áp dụng cho kiến trúc đồng bộ lẫn bất đồng bộ, từ API request tới event streaming.

## 1. Message flow là gì?

Message flow mô tả cách thông tin hoặc chỉ thị di chuyển giữa các thành phần trong một hệ thống. Message có thể được gửi trực tiếp tới một endpoint, được broker nhận rồi phân phối, hoặc được ghi vào stream để nhiều consumer xử lý.

Một flow cần trả lời:

- **Producer:** thành phần nào tạo message và chịu trách nhiệm về nội dung?
- **Channel:** message đi qua API, queue, topic, stream, webhook hay giao thức nào?
- **Broker/router:** thành phần nào nhận, lưu, lọc và định tuyến message?
- **Consumer:** thành phần nào đọc và thực thi message?
- **Identity:** producer và consumer chứng minh danh tính bằng cách nào?
- **Authorization:** ai được publish, consume, acknowledge, purge hoặc replay?
- **Payload/schema:** message chứa dữ liệu gì và tuân theo định dạng nào?
- **Delivery:** message được giao một lần, ít nhất một lần hay theo semantics khác?
- **Lifecycle:** message được retry, giữ lại, replay, dead-letter và xóa ra sao?
- **Trust boundary:** message đi qua vùng quản trị hoặc mức tin cậy nào?

Message flow bao gồm cả data plane và control plane. Data plane là payload thực tế; control plane gồm quyền tạo topic, thay schema, cấu hình route, consumer group, retention, connector và subscription. Người có quyền thay đổi control plane có thể chuyển hướng hoặc làm lộ dữ liệu dù không trực tiếp đọc message.

## 2. Phân biệt request, command, event và notification

Các dạng message có ý nghĩa nghiệp vụ khác nhau:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Request | Yêu cầu xử lý và thường chờ response | API call, RPC |
| Command | Chỉ thị một consumer thực hiện hành động | `CreateInvoice`, `DisableAccount` |
| Event | Thông báo điều đã xảy ra | `PaymentSettled`, `UserCreated` |
| Query | Yêu cầu đọc dữ liệu | `GetOrderStatus` |
| Notification | Thông báo cho người hoặc hệ thống | Email, SMS, push event |
| Stream record | Bản ghi trong chuỗi sự kiện liên tục | Telemetry, audit event |
| Webhook | HTTP callback được gửi khi có sự kiện | Payment provider callback |

Command có thể gây side effect; event thường mô tả sự kiện đã xảy ra. Không nên dùng event giả danh command để consumer thực hiện thao tác nhạy cảm mà không có authorization và validation. Consumer phải hiểu semantics của loại message, không suy luận hành động chỉ từ tên topic.

## 3. Thành phần trong một message flow

| Thành phần | Trách nhiệm | Câu hỏi bảo mật |
|---|---|---|
| Producer | Tạo payload và gửi message | Ai có thể giả mạo hoặc gửi dữ liệu sai? |
| Serializer | Chuyển object thành byte/string | Có xử lý an toàn schema và type không? |
| Gateway/edge | Nhận request hoặc webhook | Có xác minh sender, rate limit và validate không? |
| Broker | Lưu, route và phân phối message | ACL, encryption, retention và isolation ra sao? |
| Topic/queue | Phân loại và phân phối message | Ai publish/subscribe và ai quản lý cấu hình? |
| Consumer | Đọc và xử lý payload | Có xác minh nguồn và chống replay không? |
| Schema registry | Quản lý schema/version | Ai được đăng ký hoặc thay đổi schema? |
| Connector/bridge | Chuyển message giữa hệ thống | Credential và trust mapping thế nào? |
| DLQ/retry store | Giữ message lỗi | Payload nhạy cảm được bảo vệ và xóa ra sao? |
| Observability | Ghi log, metric và trace | Có lộ payload hoặc credential không? |

Một message có thể đi qua nhiều broker hoặc connector. Mỗi hop cần có owner, protocol, identity, authorization, encryption và retention rõ ràng.

## 4. Sơ đồ message flow và trust boundary

Ví dụ kiến trúc event-driven đơn giản:

```mermaid
flowchart LR
    P[Producer service] --> V[Validation and schema]
    V --> B[Message broker]
    B --> T[Topic / queue]
    T --> C1[Consumer A]
    T --> C2[Consumer B]
    C1 --> R1[Business resource A]
    C2 --> R2[Business resource B]
    B --> D[Dead-letter queue]
    P -. identity .-> I[Identity and policy]
    C1 -. identity .-> I
    C2 -. identity .-> I
    B --> O[Audit and observability]
```

Khi lập sơ đồ thực tế, đánh dấu trust boundary giữa producer và broker, broker và consumer, tenant, network zone, cloud account, region, tổ chức hoặc nhà cung cấp. Ghi cả đường đi phụ như retry queue, DLQ, replay tool, backup, archive, connector và data lake.

Không chỉ vẽ đường message thành công. Các đường lỗi và vận hành thường lưu payload lâu hơn hoặc cho phép nhiều operator truy cập hơn đường chính.

## 5. Đồng bộ và bất đồng bộ

**Đồng bộ (synchronous)** thường giữ request/response trong cùng một phiên tương tác. Caller chờ kết quả hoặc timeout. Ví dụ HTTP API, RPC và database request.

**Bất đồng bộ (asynchronous)** tách thời điểm producer gửi khỏi thời điểm consumer xử lý. Broker có thể lưu message và phân phối khi consumer sẵn sàng. Ví dụ queue, pub/sub, event stream và webhook có retry.

| Đặc điểm | Đồng bộ | Bất đồng bộ |
|---|---|---|
| Thời điểm phản hồi | Thường trong cùng request | Có thể sau đó |
| Coupling | Caller phụ thuộc availability của callee | Producer tách khỏi consumer hơn |
| Lưu trữ trung gian | Thường không bắt buộc | Thường có queue/stream |
| Retry | Caller hoặc proxy retry | Broker/producer/consumer retry |
| Duplicate | Có thể do retry request | Thường gặp với redelivery |
| Quan sát | Request trace | Correlation xuyên nhiều service |
| Rủi ro riêng | Timeout, request smuggling, trust proxy | Replay, poison message, retention, DLQ |

Đồng bộ không đồng nghĩa an toàn hơn và bất đồng bộ không đồng nghĩa đáng tin cậy hơn. Chọn theo semantics nghiệp vụ, khả năng chịu lỗi và yêu cầu bảo mật.

## 6. Producer identity và message origin

Consumer cần biết message đến từ producer nào hoặc ít nhất từ trust domain nào. Broker authentication chỉ xác nhận principal kết nối; nó không tự chứng minh mọi trường trong payload là đúng.

Kiểm soát:

- Dùng identity riêng cho producer hoặc nhóm producer có cùng trust boundary.
- Xác thực producer bằng workload identity, certificate, SASL hoặc cơ chế phù hợp.
- Giới hạn quyền publish vào topic/queue cụ thể.
- Không cho producer tự đặt trường `trusted=true` hoặc `approvedBy` để thay thế bằng chứng server-side.
- Ghi producer principal và channel vào audit metadata.
- Xác minh webhook sender bằng signature hoặc cơ chế xác thực được nhà cung cấp công bố.
- Tách identity publish event khỏi identity quản trị broker.

Nếu broker cho phép nhiều producer cùng publish một topic, consumer không nên tin payload chỉ dựa trên tên topic. Cần xác định mức tin cậy của từng producer và validate dữ liệu theo nguồn.

## 7. Consumer identity và subscription authorization

Consumer cần identity riêng để broker và resource server có thể giới hạn quyền. Một consumer chỉ cần đọc một topic không nên có quyền đọc toàn bộ cluster hoặc quản trị ACL.

Rà soát:

- Consumer có principal riêng hay dùng chung credential?
- Có thể subscribe topic nào?
- Có quyền read, acknowledge, commit offset, purge hay replay?
- Consumer group có bị principal khác chiếm hoặc sửa không?
- Consumer có quyền tạo topic hoặc thay retention không?
- Có thể truy cập DLQ hoặc archive ngoài nhu cầu không?
- Khi consumer bị decommission, subscription và credential có được thu hồi không?

Tách quyền publish, consume, manage topology và administer broker. Một producer thường không cần quyền consume message của chính nó; consumer thường không cần quyền tạo user hoặc thay đổi policy.

## 8. Broker, topic, queue và stream

Broker trung chuyển và quản lý message. Queue thường phân phối message tới một consumer hoặc worker trong nhóm; pub/sub topic có thể fan-out tới nhiều subscription; stream lưu record theo thứ tự partition và cho phép consumer đọc lại trong retention window. Semantics cụ thể phụ thuộc nền tảng.

Rà soát:

- Topic/queue có owner và purpose không?
- Naming có thể hiện environment, domain và classification không?
- Có phân tách dev/test/prod và tenant không?
- ACL có ở mức cluster, namespace, topic, subscription hay consumer group?
- Retention, compaction, TTL và max message size ra sao?
- Ai có thể tạo, xóa, đổi partition, route hoặc binding?
- Replication và cross-region mirroring có mở rộng trust không?

Không coi broker nội bộ là trusted zone mặc định. Broker là tài sản có quyền đọc, giữ, sao chép và phân phối nhiều loại dữ liệu.

## 9. Topic và queue naming, ownership

Tên channel nên hỗ trợ phân loại, quản lý owner và policy mà không tiết lộ thông tin nhạy cảm không cần thiết.

Một quy ước có thể gồm:

```text
<organization>.<domain>.<environment>.<event-or-command>
```

Ví dụ minh họa:

- `commerce.orders.prod.order-created`
- `finance.billing.staging.invoice-requested`
- `platform.identity.prod.account-disabled`

Mỗi channel cần owner, purpose, data classification, producer list, consumer list, schema, retention và support contact. Tránh tên mơ hồ như `events`, `misc`, `temp` hoặc `all-services`, vì khó xác định phạm vi quyền và tác động khi incident.

## 10. Message schema và contract

Schema định nghĩa cấu trúc, kiểu dữ liệu, trường bắt buộc, constraint và semantics của message. Contract giữa producer và consumer cần quy định cách thay đổi schema mà không làm consumer cũ xử lý sai.

Kiểm soát:

- Dùng schema có version và owner.
- Validate message tại producer và consumer.
- Xác định required/optional field, enum và giới hạn kích thước.
- Không cho field không rõ nguồn trở thành authorization decision.
- Duy trì compatibility policy có kiểm soát.
- Review thay đổi field nhạy cảm và field điều khiển routing.
- Chặn schema độc hại hoặc quá sâu gây tiêu thụ tài nguyên.
- Lưu schema registry audit và phân quyền write/read riêng.

Schema validation giúp kiểm tra cấu trúc, không chứng minh nội dung đúng về nghiệp vụ. Consumer vẫn phải xác minh ownership, tenant, state transition và quyền của producer.

## 11. Serialization và deserialization safety

Message thường được serialize thành JSON, Avro, Protobuf, XML, CBOR hoặc định dạng nhị phân khác. Consumer phải xử lý dữ liệu nhận được như input không đáng tin cho đến khi xác minh nguồn và semantics.

Nguyên tắc:

- Ưu tiên định dạng có schema và parser được duy trì.
- Giới hạn payload size, nesting depth, collection length và decompression ratio.
- Tránh deserialization có thể khởi tạo class tùy ý hoặc thực thi gadget chain.
- Không bật polymorphic typing rộng với dữ liệu từ producer không tin cậy.
- Xử lý encoding, Unicode, null và duplicate field nhất quán.
- Từ chối type/version không hỗ trợ theo policy.
- Kiểm tra parser trước dữ liệu malformed hoặc truncated.
- Không dùng message làm lệnh shell, SQL hoặc template mà không xử lý an toàn.

JSON cũng có thể gây rủi ro qua parser khác biệt, payload quá lớn, số lớn, duplicate key hoặc kiểu dữ liệu bất ngờ. Mọi consumer phải có giới hạn và validation độc lập.

## 12. Message envelope và metadata

Envelope là lớp metadata bao quanh payload. Nó có thể chứa:

- `message_id`: định danh duy nhất của message.
- `correlation_id`: liên kết request hoặc workflow.
- `causation_id`: message hoặc action gây ra message hiện tại.
- `producer_id`: producer hoặc service identity.
- `tenant_id`: tenant boundary đã được xác minh.
- `schema_version`: phiên bản contract.
- `created_at` và `expires_at`: thời gian tạo và hết hạn.
- `trace_id`: liên kết observability.
- `content_type`: định dạng payload.
- `delivery_attempt`: số lần thử, nếu broker cung cấp đáng tin cậy.

Không tin metadata do producer tự khai báo nếu nó ảnh hưởng authorization hoặc tenant isolation. Broker có thể bổ sung metadata được xác thực; consumer cần phân biệt trusted transport metadata với payload field.

## 13. Authentication và authorization tại broker

Broker cần xác thực producer, consumer và operator. Authorization phải giới hạn thao tác theo channel và resource.

Thực hành:

- Bật authentication; tắt anonymous access trên môi trường nhạy cảm.
- Dùng TLS/mTLS hoặc SASL mechanism phù hợp.
- Cấp ACL theo principal và topic/queue cụ thể.
- Tách quyền publish, consume, create, alter, delete và admin.
- Hạn chế wildcard ACL và superuser.
- Bảo vệ credential broker trong secret manager.
- Audit ACL, user, role, listener và network policy changes.
- Kiểm tra authorization ở mọi listener/protocol.

Một listener nội bộ không nên được miễn xác thực chỉ vì nó nằm trong private network. Network segmentation là lớp bổ sung, không thay thế identity và ACL.

## 14. Producer-to-broker và broker-to-consumer encryption

TLS bảo vệ message trên network hop nhưng không tự mã hóa dữ liệu khi broker lưu trữ hoặc khi consumer xử lý. Cần xác định encryption in transit, at rest và end-to-end.

Rà soát:

- Producer xác minh certificate/hostname của broker không?
- Consumer xác minh broker không?
- Mọi listener, replication link và connector có TLS không?
- Broker storage, disk, backup và archive có encryption at rest không?
- Key có tách theo tenant hoặc classification không?
- Có end-to-end payload encryption khi broker không được phép đọc nội dung không?
- Key rotation có tương thích với message còn retention không?

Nếu dùng end-to-end encryption, broker vẫn cần metadata để route; tránh đưa dữ liệu nhạy cảm vào header hoặc topic name. Quản lý key decryption ở consumer theo least privilege.

## 15. Payload integrity, signature và authenticity

TLS bảo vệ một kết nối nhưng không luôn bảo đảm message giữ nguyên nguồn gốc qua nhiều broker, archive hoặc connector. Với message cần xác minh xuyên nhiều trust boundary, có thể dùng message signature hoặc MAC.

Thiết kế:

- Xác định canonical representation trước khi ký.
- Ký payload cùng các metadata quan trọng như message ID, tenant, schema version, expiry và audience.
- Gắn key ID và quản lý key rotation.
- Xác minh signature ở consumer trước khi side effect.
- Chống replay bằng message ID, timestamp, nonce hoặc state store.
- Giới hạn thuật toán và key source theo policy.
- Không ký metadata có thể bị sửa sau ký mà không phát hiện.

Signature chứng minh message được tạo bởi holder của key theo quy trình ký; nó không chứng minh nội dung đúng về nghiệp vụ hoặc principal có quyền thực hiện hành động. Consumer vẫn phải authorization.

## 16. Message confidentiality và data minimization

Message có thể chứa PII, dữ liệu tài chính, thông tin xác thực, dữ liệu sức khỏe, business secret hoặc nội dung nội bộ. Mỗi channel cần classification và mục đích xử lý.

Kiểm soát:

- Chỉ đưa trường cần thiết vào payload.
- Dùng reference thay vì nhúng secret hoặc file nhạy cảm khi phù hợp.
- Mask/tokenize dữ liệu khi consumer không cần giá trị gốc.
- Phân loại topic/queue và đặt retention theo purpose.
- Mã hóa payload khi broker/operator không cần đọc nội dung.
- Hạn chế consumer có quyền đọc toàn bộ payload.
- Không sao chép dữ liệu production sang môi trường thấp hơn.
- Xử lý data subject deletion và legal retention theo policy.

Không gửi password, access token hoặc private key trong event thông thường. Nếu consumer cần quyền truy cập, nên dùng workload identity hoặc credential flow riêng.

## 17. Tenant isolation và routing

Trong hệ thống multi-tenant, message phải giữ đúng tenant boundary từ producer đến consumer. Một lỗi route, filter hoặc consumer group có thể khiến dữ liệu tenant này đến tenant khác.

Rà soát:

- Tenant identity lấy từ nguồn server-side đáng tin hay từ client input?
- Tenant ID có được gắn vào trusted envelope không?
- ACL có phân tách topic/subscription theo tenant không?
- Consumer có kiểm tra tenant ownership trước side effect không?
- Partition key hoặc routing key có thể bị giả mạo không?
- DLQ, replay tool và archive có giữ tenant isolation không?
- Cross-tenant fan-out có được phê duyệt và audit không?

Không chỉ dựa vào tên topic chứa tenant ID. Kiểm tra cả authorization của broker, trusted metadata và logic consumer.

## 18. Routing key, partition key và message ordering

Routing key xác định queue/subscription hoặc route đích; partition key có thể quyết định message nằm ở partition nào. Những trường này ảnh hưởng phân phối, thứ tự và khả năng cô lập tải.

Rủi ro:

- Attacker chọn key để dồn tải vào một partition.
- Key không ổn định làm message cùng entity bị xử lý song song.
- Key chứa PII hoặc tenant secret bị lộ trong metadata.
- Routing rule sai gửi message tới consumer không dự kiến.
- Thay partition làm thay đổi ordering assumptions.

Chọn key theo entity hoặc aggregate cần bảo toàn thứ tự, nhưng không dùng dữ liệu nhạy cảm làm key trực tiếp. Validate key, giới hạn cardinality khi cần và review quyền thay đổi binding/routing rule.

## 19. Delivery semantics: at-most-once, at-least-once và effectively-once

Các broker thường cung cấp delivery semantics khác nhau:

- **At-most-once:** message có thể mất nhưng không được giao lại theo cơ chế đó.
- **At-least-once:** message được giao lại cho đến khi được xác nhận, nên duplicate có thể xảy ra.
- **Exactly-once hoặc transactional semantics:** nền tảng có thể bảo đảm một số thao tác trong phạm vi transaction cụ thể; điều này không tự động bao phủ side effect ngoài broker.
- **Effectively-once:** ứng dụng thiết kế idempotency/deduplication để kết quả nghiệp vụ tương đương xử lý một lần.

Không hiểu “exactly once” như cam kết toàn hệ thống. Nếu consumer gọi payment API, gửi email hoặc cập nhật database ngoài transaction của broker, side effect vẫn có thể lặp sau crash.

Thiết kế cần xác định rõ nơi message được acknowledge/commit và side effect được ghi nhận. Với tác vụ tài chính hoặc thay đổi trạng thái quan trọng, cần idempotency key và transaction boundary phù hợp.

## 20. Ordering, concurrency và partition

Message broker có thể bảo toàn thứ tự trong một queue hoặc partition nhưng không nhất thiết bảo toàn thứ tự toàn topic, giữa nhiều partition hoặc giữa nhiều consumer.

Rà soát:

- Thứ tự cần bảo toàn theo entity nào?
- Producer có gửi sequence/version không?
- Consumer có xử lý song song cùng aggregate không?
- Có thể nhận event cũ sau event mới không?
- Partition rebalance có làm xử lý lại message không?
- Consumer có kiểm tra version/state transition trước khi ghi không?

Nếu thứ tự nghiệp vụ quan trọng, dùng partition key ổn định, sequence number hoặc optimistic concurrency. Không giả định timestamp là thứ tự tuyệt đối vì clock skew và network delay.

## 21. Acknowledgement, offset và commit

Acknowledgement hoặc offset commit cho broker biết message đã được xử lý đến đâu. Commit quá sớm có thể làm mất message khi consumer crash; commit quá muộn có thể gây redelivery và duplicate.

Thiết kế:

- Chỉ acknowledge sau khi side effect đã được ghi nhận theo transaction model.
- Hiểu auto-ack/auto-commit semantics của client library.
- Xử lý crash giữa side effect và ack.
- Dùng transaction hoặc inbox/dedup store khi cần.
- Hạn chế quyền consumer group/offset administration.
- Audit thao tác reset offset, seek, purge và replay.

Offset reset có thể khiến message cũ được xử lý lại trên diện rộng. Quyền này nên giới hạn cho operator có approval và có kế hoạch đánh giá side effect.

## 22. Retry, backoff và retry storm

Retry giúp khôi phục lỗi tạm thời nhưng có thể khuếch đại tải hoặc lặp side effect nếu không có giới hạn.

Nguyên tắc:

- Phân loại lỗi transient và permanent.
- Dùng exponential backoff và jitter.
- Giới hạn số lần thử, thời gian và tổng retry budget.
- Không retry vô hạn message sai schema hoặc authorization.
- Tránh retry đồng thời ở producer, broker, consumer và downstream mà không có budget chung.
- Giữ correlation ID và attempt count đáng tin cậy.
- Có alert cho retry rate, backlog và oldest message age.

Retry storm có thể làm broker hoặc downstream mất khả năng phục vụ. Khi dependency lỗi, circuit breaker và pause/resume có kiểm soát thường tốt hơn retry liên tục.

## 23. Dead-letter queue và poison message

Dead-letter queue (DLQ) giữ message không thể xử lý sau số lần retry hoặc do lỗi không thể phục hồi. Poison message là message luôn làm consumer thất bại, ví dụ payload malformed, schema không hỗ trợ hoặc dữ liệu gây exception.

Kiểm soát:

- DLQ có ACL, encryption và retention riêng.
- Chỉ operator/consumer được phê duyệt mới đọc payload DLQ.
- Ghi lý do dead-letter và metadata, không log toàn payload nhạy cảm.
- Phân loại lỗi để tránh đưa mọi lỗi authorization vào retry.
- Có quy trình inspect, sửa, replay hoặc purge.
- Giới hạn message size và số lượng DLQ.
- Theo dõi backlog, age và tỷ lệ poison message.

DLQ thường tồn tại lâu hơn queue chính và dễ bị quên trong data inventory. Không replay toàn bộ DLQ vào production mà không kiểm tra schema, tenant, side effect và message age.

## 24. Idempotency và duplicate handling

Idempotency bảo đảm xử lý cùng một message nhiều lần tạo ra kết quả nghiệp vụ tương đương một lần. Đây là lớp quan trọng khi dùng at-least-once delivery hoặc có retry/replay.

Thực hành:

- Producer tạo message ID ổn định cho cùng một logical operation.
- Consumer lưu idempotency key trong durable store.
- Unique constraint hoặc transaction bảo vệ deduplication.
- Gắn key với tenant, operation và resource để tránh collision.
- Đặt retention của dedup record đủ dài so với retry/replay window.
- Không dùng timestamp đơn lẻ làm idempotency key.
- Phân biệt duplicate hợp lệ với message khác nội dung nhưng cùng ID.

Nếu message ID được tái sử dụng với payload khác, consumer cần phát hiện conflict thay vì coi đó là duplicate an toàn.

## 25. Replay, redrive và backfill

Replay đưa message cũ qua consumer một lần nữa; redrive chuyển message từ DLQ/retry store về luồng xử lý; backfill phát lại dữ liệu lịch sử để dựng lại projection hoặc khôi phục.

Rủi ro:

- Side effect bị thực hiện lặp.
- Message cũ chạy theo schema hoặc business rule mới.
- Tenant hoặc consumer hiện tại không còn được phép xử lý payload cũ.
- Replay làm quá tải downstream.
- Operator có thể đọc hoặc xuất dữ liệu lịch sử.
- Message đã bị xóa theo policy nhưng vẫn tồn tại trong archive.

Kiểm soát:

- Replay cần owner, reason, scope, time range và approval.
- Dùng dry-run hoặc target sandbox khi phù hợp.
- Giới hạn rate và partition.
- Xác định consumer version và schema compatibility.
- Bảo vệ idempotency và dedup state.
- Audit người khởi tạo, số message và kết quả.
- Có stop/rollback procedure.

Replay là quyền nhạy cảm. Không cấp quyền reset offset hoặc redrive DLQ cho mọi consumer.

## 26. Message expiry, retention và deletion

Message có thể tồn tại trong queue, stream, retry topic, DLQ, replication, backup và archive. Retention cần phù hợp với purpose, recovery và nghĩa vụ lưu trữ.

Rà soát:

- TTL hoặc retention được đặt ở đâu?
- Message đã hết hạn có bị consumer vẫn đọc không?
- Compaction giữ bản ghi cuối cùng hay xóa theo key?
- DLQ và retry topic có retention riêng không?
- Backup/replica/archive xóa theo policy nào?
- Có legal hold hoặc deletion requirement không?
- Ai có quyền purge và bằng chứng purge được lưu ở đâu?

Không giả định TTL trên topic chính xóa mọi bản sao. Cần lập bản đồ các copy và xác minh hành vi của broker/backup.

## 27. Webhook và inbound message qua HTTP

Webhook là message được gửi qua HTTP khi provider phát sinh event. Endpoint webhook thường public hoặc được expose qua gateway, do đó phải coi payload là input không tin cậy ngay cả khi đến từ đối tác.

Kiểm soát:

- Xác minh signature/HMAC theo tài liệu provider.
- Kiểm tra timestamp và cửa sổ chống replay.
- Dùng constant-time comparison cho MAC khi phù hợp.
- Giới hạn body size, method, content type và request rate.
- Xác minh event ID và deduplicate.
- Trả response nhanh rồi xử lý bất đồng bộ khi cần.
- Không tin IP allowlist là biện pháp xác thực duy nhất.
- Không fetch URL hoặc callback target do payload chỉ định nếu chưa có SSRF control.
- Không log secret signing key hoặc full payload nhạy cảm.

Nếu provider dùng asymmetric signature, xác minh key ID và key rotation theo trust metadata được phê duyệt. Không tải public key từ URL tùy ý trong payload.

## 28. SSRF và callback destination

Một số message chứa URL để consumer fetch file, callback hoặc webhook tiếp theo. Nếu consumer tự động truy cập URL, message có thể trở thành SSRF vector.

Biện pháp:

- Ưu tiên allowlist host/domain và scheme.
- Chặn loopback, private, link-local và metadata endpoint theo network policy.
- Resolve DNS và kiểm tra lại địa chỉ sau redirect.
- Hạn chế redirect, port và protocol.
- Không gửi credential nội bộ tới destination do message điều khiển.
- Dùng egress proxy/policy và giới hạn response size/time.
- Tách fetch worker khỏi service có quyền truy cập control plane.
- Ghi audit destination đã chuẩn hóa và quyết định policy.

Không dựa vào regex URL đơn giản. Cần xử lý DNS rebinding, IPv6, redirect, alternate encoding và thay đổi DNS giữa validation với kết nối.

## 29. Message filtering, routing rule và content-based routing

Broker hoặc integration layer có thể route message dựa trên header, key, attribute hoặc payload field. Routing rule là control plane nhạy cảm vì có thể chuyển dữ liệu sang consumer khác.

Rà soát:

- Ai được tạo/sửa binding, subscription filter và routing key?
- Field nào được dùng để route?
- Producer có thể điều khiển field đó không?
- Có thể bypass filter bằng casing, encoding hoặc type mismatch không?
- Rule có phân tách tenant và environment không?
- Default route xử lý message không khớp thế nào?
- Thay đổi rule có audit và rollback không?

Không dùng field do client tự gửi để quyết định tenant hoặc data classification nếu chưa xác minh. Routing chỉ phân phối message; consumer vẫn cần authorization và validation.

## 30. Schema evolution và backward compatibility

Producer và consumer có thể được deploy ở thời điểm khác nhau. Schema evolution phải tránh làm consumer cũ hiểu sai dữ liệu hoặc xử lý quyền ngoài dự kiến.

Nguyên tắc:

- Dùng version rõ ràng và compatibility mode được chọn.
- Thêm field optional với default có semantics an toàn.
- Không đổi ý nghĩa field cũ mà giữ nguyên tên.
- Không tái sử dụng enum value đã bị loại bỏ cho nghĩa khác.
- Review thay đổi tenant, owner, routing, amount và authorization-related fields.
- Hỗ trợ giai đoạn dual-read/dual-write khi cần.
- Kiểm thử consumer cũ/mới với schema mới.
- Có kế hoạch migrate và ngừng version cũ.

Backward compatible về cấu trúc không đồng nghĩa tương thích về nghiệp vụ. Thay đổi ý nghĩa `approved`, `account_id` hoặc `status` có thể làm consumer thực hiện action sai dù parser vẫn thành công.

## 31. Transactional outbox và inbox pattern

Transactional outbox giúp ứng dụng ghi thay đổi database và bản ghi cần publish trong cùng transaction. Một relay sau đó gửi outbox record tới broker. Pattern này giảm rủi ro database commit thành công nhưng publish event thất bại.

Inbox/dedup pattern giúp consumer ghi nhận message ID đã xử lý trong transaction với side effect phù hợp, giảm duplicate khi broker redeliver.

Rà soát:

- Outbox table có chứa payload nhạy cảm không?
- Ai có quyền đọc, sửa hoặc xóa outbox/inbox?
- Relay identity có quyền publish topic nào?
- Có thể publish record nhiều lần sau crash không?
- Consumer side effect và dedup record có cùng transaction boundary không?
- Cleanup job có giữ retention phù hợp không?
- Reconciliation phát hiện record bị kẹt hoặc bỏ sót thế nào?

Outbox không tự bảo đảm exactly-once end-to-end; relay vẫn có thể publish lặp. Consumer cần idempotency và audit.

## 32. Broker administration, connector và replication

Broker admin, connector và replication service có quyền tác động tới nhiều channel. Chúng thường là principal có blast radius lớn.

Kiểm soát:

- Tách admin identity khỏi producer/consumer identity.
- Hạn chế quyền tạo/xóa topic, thay ACL, retention và schema.
- Connector chỉ đọc source và ghi destination cần thiết.
- Replication trust giới hạn cluster, topic và direction.
- Bảo vệ connector secret và private key.
- Audit config, plugin, transform và routing change.
- Review plugin/extension như software supply chain component.
- Hạn chế shell/debug access trên broker node.

Một connector có thể copy dữ liệu qua trust domain mới mà không có request trực tiếp từ consumer. Ghi rõ data owner, destination owner, encryption và retention ở cả hai đầu.

## 33. Observability, correlation và audit

Message flow phân tán qua nhiều process và thời điểm. Cần correlation để nối producer, broker, consumer, retry và side effect.

Nên ghi:

- Message ID, correlation ID và causation ID.
- Producer/consumer principal và channel.
- Topic/queue, partition/offset hoặc delivery reference.
- Schema version và content type.
- Created/received/processed timestamp.
- Attempt count, ack/commit result và DLQ reason.
- Authorization decision và resource outcome.
- Replay/redrive actor, scope và approval reference.
- Processing latency, backlog, oldest message age và error rate.

Không log toàn payload hoặc credential mặc định. Nếu cần debug payload, dùng canary/synthetic data, redaction, access approval và retention ngắn. Audit cần chống sửa/xóa bởi principal được ghi nhận.

## 34. Message flow inventory

Inventory phải liên kết producer, channel, broker, consumer, data classification, schema, identity, quyền và lifecycle.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Flow ID | ID, domain, purpose, owner | Nhận diện flow |
| Producer | Service, identity, environment | Nguồn phát |
| Channel | Broker, protocol, topic/queue | Đường truyền |
| Consumer | Service/group, identity, environment | Nơi nhận |
| Payload | Schema/version, content type, classification | Dữ liệu truyền |
| Trust | Boundary, tenant, region, external party | Phạm vi tin cậy |
| Security | AuthN, ACL, TLS, signature, encryption | Bảo vệ flow |
| Delivery | Semantics, ordering, ack/offset, idempotency | Hành vi giao nhận |
| Failure | Retry, DLQ, poison handling, replay | Luồng lỗi |
| Lifecycle | Retention, TTL, archive, deletion | Vòng đời |
| Governance | Change owner, approval, exception | Kiểm soát |
| Monitoring | Metrics, audit, alert, correlation | Quan sát |
| Evidence | Last verified, test, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
message_flow_id: orders-order-created
purpose: notify-downstream-order-processing
producer:
  service: orders-api
  identity: orders-api-workload
  environment: production
channel:
  broker: approved-event-platform
  topic: commerce.orders.prod.order-created
  protocol: tls-protected
consumers:
  - service: fulfillment-worker
    identity: fulfillment-workload
    permission: consume
  - service: analytics-ingest
    identity: analytics-workload
    permission: consume-minimized-event
payload:
  schema: order-created
  version: 3
  classification: internal-business-data
security:
  producer_authentication: workload_identity
  topic_acl: explicit_principals
  tenant_validation: required
  sensitive_fields: minimized
delivery:
  semantics: at_least_once
  idempotency: message_id_and_order_id
  retry_limit: bounded
  dead_letter: protected-dlq
lifecycle:
  retention: approved-policy
  replay: approval-required
governance:
  owner: commerce-platform
  review_date: recorded-in-evidence
```

Các giá trị chỉ minh họa. Không lưu credential hoặc payload nhạy cảm vào inventory. Với consumer nhiều tenant, ghi rõ cách tenant context được xác minh và áp dụng.

## 35. Kiểm thử message flow có phạm vi

Kiểm thử cần xác định producer, broker, topic/queue, consumer, schema, tenant và thao tác được phép. Dùng sandbox, topic thử nghiệm, synthetic payload và principal canary.

Kế hoạch nên ghi:

- Broker/cluster, tenant, topic/queue và environment trong scope.
- Producer/consumer principal và quyền dự kiến.
- Schema/version và payload classification.
- Test publish/consume, ACL, validation, retry, replay hay DLQ.
- Giới hạn số message, payload size, rate và thời gian.
- Không purge, reset offset hoặc replay production ngoài phê duyệt.
- Không gửi credential, PII thật hoặc command nguy hiểm.
- Điều kiện dừng, owner, rollback và contact.
- Audit reference và evidence không chứa payload bí mật.

Các bước xác minh an toàn:

1. Đối chiếu producer, broker, channel, consumer và owner với inventory.
2. Kiểm tra authentication và ACL publish/subscribe/manage.
3. Xác minh TLS và certificate validation trên mọi hop.
4. Gửi synthetic message đúng schema và kiểm tra consumer xử lý.
5. Gửi payload sai schema, quá lớn hoặc type không hỗ trợ trong sandbox để xác nhận bị từ chối có kiểm soát.
6. Xác minh producer không thể publish vào topic ngoài scope và consumer không thể subscribe channel khác.
7. Kiểm tra tenant isolation và routing bằng fixture của nhiều tenant thử nghiệm.
8. Kiểm tra duplicate delivery, idempotency và ordering theo semantics đã khai báo.
9. Kiểm tra retry, poison message và DLQ bằng payload canary.
10. Kiểm tra replay/redrive chỉ với approval, rate limit và audit.
11. Xác minh log/trace không chứa secret hoặc payload nhạy cảm.
12. Kiểm tra retention, expiry và deletion ở queue, DLQ và archive.
13. Sau khắc phục, lặp lại test và cập nhật flow inventory.

Không flood broker, thử phá cluster, đọc topic production ngoài scope hoặc replay command có side effect. Mọi test tạo tải hoặc thay đổi topology cần scope và maintenance approval riêng.

## 36. Ứng phó khi message flow bị compromise

Khi phát hiện producer giả mạo, message độc hại, data leak, consumer bị chiếm hoặc broker ACL bị thay đổi, cần khoanh vùng channel và các consumer đã nhận payload.

Quy trình:

1. Xác định broker, topic/queue, producer, consumer, message ID và thời gian.
2. Bảo toàn audit, ACL/config history, schema version, offset và delivery log.
3. Tạm dừng producer/consumer hoặc revoke principal bị compromise theo runbook.
4. Chặn publish/consume ngoài policy và cô lập connector/route liên quan.
5. Xác định message đã được giao tới consumer, DLQ, retry, archive hoặc replica nào.
6. Dừng replay/redrive và đánh giá side effect đã xảy ra.
7. Xác định dữ liệu nhạy cảm có bị đọc, copy hoặc chuyển tenant không.
8. Rotate broker credential/signing key và cập nhật ACL/trust khi cần.
9. Xóa hoặc quarantine payload độc hại theo retention/legal policy.
10. Khôi phục consumer từ checkpoint an toàn và dùng dedup/idempotency.
11. Xác minh downstream resource và business state.
12. Cập nhật inventory, alert, schema, policy và review.

Không chỉ xóa message khỏi queue nếu nó đã được copy sang DLQ, archive, replica hoặc consumer store. Cần xác định toàn bộ fan-out và xử lý side effect ở từng consumer.

## 37. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy payload, số consumer, quyền broker, khả năng replay, phạm vi tenant và mức độ ảnh hưởng của command.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Data sensitivity | Payload có PII, secret, financial hoặc security event không? |
| Producer trust | Producer identity có xác minh và ACL hẹp không? |
| Consumer reach | Bao nhiêu consumer và trust domain nhận message? |
| Broker privilege | Ai có quyền đọc, purge, replay hoặc đổi ACL? |
| Integrity | Message có signature/MAC hoặc trusted producer metadata không? |
| Delivery | Duplicate, ordering và ack semantics có được hiểu không? |
| Replay | Ai có thể reset offset/redrive và side effect được bảo vệ không? |
| Tenant | Tenant context có được xác minh xuyên flow không? |
| Retention | Queue, DLQ, archive và backup giữ bao lâu? |
| Evidence | Có thể truy vết message từ producer tới resource không? |

Các trường hợp thường cần ưu tiên cao:

- Topic chứa dữ liệu nhạy cảm nhưng ACL cho phép consumer rộng.
- Producer không được xác thực hoặc nhiều producer dùng chung principal.
- Consumer thực hiện command có side effect mà không kiểm tra nguồn/quyền.
- Replay/reset offset có thể kích hoạt lại payment hoặc thay đổi trạng thái.
- DLQ chứa payload nhạy cảm và không có owner/retention.
- Tenant ID lấy từ payload không đáng tin.
- Routing rule hoặc connector có thể chuyển dữ liệu sang external destination.
- Message có URL do attacker điều khiển và consumer fetch không có SSRF protection.
- Broker admin hoặc schema registry write role quá rộng.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ flow có owner, producer và consumer inventory | Đo coverage |
| Tỷ lệ topic/queue có ACL explicit | Đo access governance |
| Tỷ lệ channel bật TLS và encryption at rest theo policy | Đo channel protection |
| Số consumer ngoài owner/domain được cấp quyền | Theo dõi exposure |
| Retry, duplicate và poison message rate | Đo delivery health |
| DLQ backlog và oldest message age | Phát hiện xử lý lỗi tồn đọng |
| Số replay/redrive có approval và audit | Đo replay governance |
| Tỷ lệ message có schema validation và version | Đo contract safety |
| Thời gian phát hiện/revoke producer bị compromise | Đo containment |
| Tỷ lệ flow có retention/deletion evidence | Đo lifecycle control |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không dùng throughput hoặc queue depth đơn lẻ làm thước đo bảo mật; cần kết hợp identity, authorization, data classification và replay control.

## 38. Ví dụ thực hành: event đơn hàng qua broker

Một dịch vụ Orders phát event `OrderCreated` lên topic production. Fulfillment worker tạo yêu cầu giao hàng, Analytics consumer tổng hợp số liệu và Notification worker gửi email. Ban đầu, cả ba consumer dùng chung broker credential có quyền đọc mọi topic. Message chứa địa chỉ, số điện thoại và access token để một worker gọi dịch vụ khác. Khi consumer timeout, broker redeliver và Fulfillment tạo hai yêu cầu giao hàng.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Shared credential đọc mọi topic | Consumer compromise làm lộ nhiều domain | Identity riêng và ACL theo topic |
| Payload chứa access token | Token bị copy vào queue, DLQ và archive | Dùng workload identity ở consumer |
| PII gửi cho Analytics không cần thiết | Data exposure và retention không phù hợp | Tạo event projection tối thiểu |
| Redelivery tạo shipment trùng | Duplicate side effect | Idempotency key và transaction/inbox |
| DLQ không có owner | Payload nhạy cảm tồn tại không kiểm soát | ACL, retention và quy trình xử lý DLQ |

Nhóm tách producer/consumer identity, giới hạn quyền từng topic, bỏ access token khỏi payload và để consumer dùng workload identity. Analytics nhận event đã loại bỏ trường PII không cần thiết. Fulfillment dùng message ID/order ID làm idempotency key; DLQ được mã hóa, giới hạn người đọc và có thời hạn. Kiểm thử sandbox xác nhận consumer không thể đọc topic khác, message duplicate không tạo shipment thứ hai và replay chỉ chạy khi có approval.

Ví dụ cho thấy bảo vệ broker cần đi cùng thiết kế payload, identity, delivery semantics và side effect. Một message hợp lệ về schema vẫn có thể gây lộ dữ liệu hoặc hành động lặp nếu consumer không kiểm soát.

## 39. Sai lầm thường gặp

- **Coi network nội bộ là đủ tin cậy:** broker vẫn cần authentication và ACL.
- **Dùng chung broker credential:** khó quy trách nhiệm và tăng blast radius.
- **Chỉ bảo vệ queue chính:** bỏ sót retry, DLQ, archive, replica và backup.
- **Tin metadata do producer tự khai:** tenant hoặc authorization context có thể bị giả.
- **Chỉ validate schema:** payload đúng cấu trúc vẫn có thể sai ownership hoặc nghiệp vụ.
- **Cho consumer quyền admin:** consumer bị compromise có thể sửa topology và ACL.
- **Giả định exactly-once bao phủ side effect:** database/API/email vẫn có thể bị gọi lặp.
- **Acknowledge trước khi ghi side effect:** message có thể mất khi consumer crash.
- **Retry vô hạn:** tạo retry storm và giữ poison message.
- **Replay không kiểm soát:** command cũ có thể gây side effect mới.
- **Nhúng token/password vào message:** credential tồn tại trong retention và nhiều consumer.
- **Không giới hạn payload:** dễ gây memory exhaustion hoặc parser DoS.
- **Tin URL trong message:** consumer có thể trở thành SSRF proxy.
- **Không tách tenant ở DLQ/replay:** dữ liệu có thể vượt tenant boundary.
- **Log toàn payload:** observability trở thành kho dữ liệu nhạy cảm.
- **Bỏ quên schema registry và connector:** control plane có thể chuyển hướng dữ liệu.

## 40. Checklist quản lý message flow

- [ ] Đã lập bản đồ producer, broker, topic/queue, consumer và mọi hop.
- [ ] Mỗi flow có owner, purpose, data classification và trust boundary.
- [ ] Request, command, event và notification có semantics rõ ràng.
- [ ] Producer và consumer dùng identity riêng theo trust boundary.
- [ ] Broker authentication bật và ACL giới hạn publish/consume/manage.
- [ ] Admin, connector, schema registry và replay permission được tách riêng.
- [ ] TLS và certificate validation áp dụng trên mọi network hop cần thiết.
- [ ] Encryption at rest, backup và archive phù hợp classification.
- [ ] Schema có version, compatibility policy và validation ở consumer.
- [ ] Serialization có giới hạn size/depth và không dùng unsafe deserialization.
- [ ] Envelope metadata không được tin nếu chưa xác minh nguồn.
- [ ] Tenant isolation được enforce tại broker và consumer.
- [ ] Routing/partition key không làm lộ dữ liệu và không thể bypass policy.
- [ ] Delivery semantics, ordering, ack/offset và duplicate behavior được hiểu.
- [ ] Consumer side effect có idempotency hoặc transaction boundary phù hợp.
- [ ] Retry có backoff, jitter, limit và budget.
- [ ] DLQ có owner, ACL, encryption, retention và quy trình inspect/replay.
- [ ] Replay/redrive/reset offset cần approval, rate limit và audit.
- [ ] Message expiry, retention, deletion và mọi bản sao được inventory.
- [ ] Webhook có signature, timestamp/replay defense, size/rate limit.
- [ ] URL/callback trong message có SSRF protection và egress control.
- [ ] Outbox/inbox, connector và replication được bảo vệ và audit.
- [ ] Log/trace có correlation nhưng không chứa credential hoặc payload nhạy cảm.
- [ ] Kiểm thử dùng synthetic data trong scope và xác minh allow/deny.
- [ ] Incident response bao gồm fan-out, DLQ, archive, replay và downstream side effect.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Message flow là đường vận chuyển dữ liệu và chỉ thị giữa các thành phần, có thể mở rộng phạm vi ảnh hưởng nhanh hơn một request đơn lẻ vì một message có thể được lưu, retry, phát lại và phân phối tới nhiều consumer. Khi tổ chức kiểm soát producer/consumer identity, broker ACL, schema, payload, tenant, delivery semantics, retry, replay, retention và audit trên từng trust boundary, message chỉ đến đúng thành phần, được xử lý đúng ngữ nghĩa và có thể truy vết trong toàn bộ vòng đời.
