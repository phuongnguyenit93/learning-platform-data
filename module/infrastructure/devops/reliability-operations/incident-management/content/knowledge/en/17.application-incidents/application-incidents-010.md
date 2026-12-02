# Xác minh hành vi nghiệp vụ sau khi tiến trình đã chạy trở lại

Một API pod đã khởi động thành công, readiness probe trả 200, CPU và memory trở về mức bình thường. Tuy vậy, khách hàng vẫn không thể hoàn tất thanh toán. Một queue worker đã chạy lại nhưng backlog cũ chưa được xử lý; một số message bị giao lại và có nguy cơ tạo giao dịch trùng. Một trang đơn hàng tải được nhưng trạng thái vẫn là “đang xử lý” dù payment provider đã xác nhận thành công. Về mặt hạ tầng, process đã trở lại; về mặt nghiệp vụ, dịch vụ có thể vẫn đang lỗi.

**Process recovery và business recovery là hai điều kiện khác nhau.** Process recovery xác nhận runtime, container, endpoint hoặc replica đã hoạt động. Business recovery xác nhận người dùng có thể hoàn thành công việc đúng, dữ liệu và trạng thái nghiệp vụ nhất quán, side effects được xử lý đúng một lần theo semantics của hệ thống, và các tác vụ tồn đọng được giải quyết hoặc giao owner.

Bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **xác minh hành vi nghiệp vụ sau khi tiến trình đã chạy trở lại** trong API, ứng dụng web/mobile, payment, order, inventory, identity, queue worker, batch và hệ thống phân tán. Số liệu, tên dịch vụ và mốc thời gian trong ví dụ là giả định để học; production cần theo SLO, nghiệp vụ, quyền truy cập và quy trình của tổ chức.

> **Nguyên tắc recovery:** Không đóng incident chỉ vì process sống lại, Pod Ready, health endpoint xanh hoặc error rate tổng giảm. Xác minh hành trình nghiệp vụ đầu-cuối, trạng thái dữ liệu, tác động phụ, backlog, đối soát và nhóm người dùng từng bị ảnh hưởng. Mỗi điều kiện chưa xác minh phải có owner, deadline và cách kiểm tra.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt process health, service health, dependency health và business health.
2. Xây dựng recovery criteria theo user journey, business outcome, state invariants và SLO.
3. Xác minh request đồng bộ, workflow bất đồng bộ, queue, scheduled job, webhook và side effects.
4. Kiểm tra tính đúng đắn của payment, order, inventory, entitlement, authentication và dữ liệu sau sự cố.
5. Phân tích idempotency, retry, duplicate, out-of-order event, partial success và eventual consistency.
6. Thiết kế synthetic/business probes an toàn, không gây giao dịch thật hoặc tác dụng phụ ngoài ý muốn.
7. Đối soát backlog, transaction pending, DLQ, retry queue và các tác vụ bị gián đoạn.
8. Phân đoạn kết quả theo cohort, tenant, region, client version, operation và thời gian.
9. Tổ chức Incident Command, giao owner xác nhận nghiệp vụ, truyền thông và đóng incident theo DoD.
10. Chuyển phát hiện thành postmortem, corrective actions và bài diễn tập có thể kiểm chứng.

## 1. Bốn lớp sức khỏe: process chưa phải nghiệp vụ

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Process/runtime health** | Process có chạy, không crash loop, không OOM? | Process state, restart count, CPU/memory, startup logs. |
| **Service/technical health** | Endpoint, routing, dependency và giao thức có hoạt động? | Readiness, HTTP errors, latency, TLS, DB/cache connectivity. |
| **User journey health** | Người dùng có hoàn tất được thao tác từ đầu tới cuối? | Login, create order, payment confirmation, report export. |
| **Business/data health** | Kết quả đúng, không mất/trùng/sai dữ liệu hoặc quyền? | Ledger, order state, inventory reservation, reconciliation, audit. |

Một health endpoint thường được thiết kế để trả lời “process có thể phục vụ không?” hoặc “instance có nên nhận traffic không?”. Nó không thể tự xác minh một giao dịch đã ghi đúng ledger, một email đã được gửi đúng một lần, một đơn hàng đã chuyển trạng thái đúng hay một quyền vừa bị thu hồi đã có hiệu lực.

### Ví dụ: endpoint xanh nhưng nghiệp vụ lỗi

- POST /orders trả 200 nhưng order không được ghi vào authoritative store.
- Payment API trả 202 nhưng workflow không nhận được event xác nhận.
- Worker chạy nhưng consumer offset không tiến.
- Login trả 200 nhưng token có audience sai nên API tiếp theo trả 403.
- Inventory service trả dữ liệu thành công nhưng reservation bị tạo hai lần.
- Report endpoint trả file nhưng file chỉ chứa dữ liệu trước thời điểm sự cố.
- Webhook endpoint trả 2xx nhưng downstream handler không commit side effect.

**HTTP success chỉ là kết quả ở một bước giao tiếp.** Cần xác định contract của thao tác và outcome cuối cùng.

## 2. Định nghĩa business recovery trước khi kiểm tra

Recovery criteria cần được thống nhất theo loại dịch vụ và mức độ ảnh hưởng. Không thể dùng một synthetic check chung cho mọi luồng.

### Mẫu định nghĩa

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| **User/persona** | Ai đang thực hiện thao tác? Khách hàng, operator, admin hay service? |
| **Entry point** | Web, mobile, API, partner integration, batch hay internal tool? |
| **Business intent** | Người dùng muốn hoàn thành việc gì? |
| **Preconditions** | Account, entitlement, inventory, balance, role và trạng thái có đủ? |
| **Steps** | Những API/event/worker nào tham gia? |
| **Expected outcome** | Trạng thái cuối và phản hồi người dùng phải là gì? |
| **Invariants** | Điều gì không được xảy ra: duplicate charge, oversell, cross-tenant access? |
| **Evidence** | Nguồn dữ liệu/metric/audit nào chứng minh outcome? |
| **Window** | Bao lâu cần quan sát để bao phủ retry, async processing và peak traffic? |
| **Owner** | Ai xác nhận nghiệp vụ và ai xử lý tồn đọng? |

### Ví dụ recovery definition cho checkout

- Persona: người mua có account hợp lệ.
- Intent: tạo đơn và thanh toán.
- Preconditions: cart hợp lệ, giá/tồn kho được xác minh, payment method hoạt động.
- Expected outcome: order có ID, payment state đúng, order state chuyển theo state machine.
- Invariants: không charge hai lần; không tạo hai order từ cùng idempotency key; không trừ tồn kho quá số lượng.
- Evidence: order store, payment provider reference, ledger, inventory reservation và event consumer status.
- Owner: Checkout Business Owner + Payments/Data Owner.
- Window: đủ dài để bao phủ queue processing, webhook và reconciliation theo SLA.

Không dùng tài khoản thật để tạo giao dịch thử nếu chưa có cơ chế test/sandbox và approval. Nếu synthetic transaction có side effect, cần idempotency, cleanup/void/refund procedure và owner.

## 3. Recovery Definition of Done (DoD)

Một incident chỉ nên chuyển Resolved/Recovered khi các điều kiện phù hợp đã đạt hoặc phần chưa đạt được ghi rõ với owner theo policy.

### DoD mẫu

1. **Runtime:** process/instances ổn định, không crash loop hoặc resource saturation bất thường.
2. **Routing:** traffic được gửi tới đúng replicas/regions; capacity đủ.
3. **Technical SLO:** error rate, latency, throughput và dependency health đạt ngưỡng.
4. **User journey:** các hành trình trọng yếu hoàn tất thành công trên cohort bị ảnh hưởng.
5. **Data integrity:** state transitions, ledger, inventory, permissions và records đúng.
6. **Async completion:** queue lag, retry, DLQ, scheduled jobs và webhook delivery được kiểm tra.
7. **Side effects:** không có duplicate/missing/late effects chưa được xử lý.
8. **Coverage:** client, tenant, region, role và version liên quan đã được kiểm tra.
9. **Communication:** stakeholder nhận được trạng thái đã xác minh và các hạn chế còn lại.
10. **Ownership:** mọi backlog, reconciliation, follow-up và unknowns có owner/deadline.

### Không phải mọi mục đều cần chờ hoàn tất mới được giảm cấp

Incident có thể chuyển sang Monitoring hoặc Resolved theo policy khi dịch vụ đã đáp ứng tiêu chí phục vụ, trong khi một số reconciliation dài hạn tiếp tục dưới task/incident follow-up có owner. Điều quan trọng là không che giấu tồn đọng hoặc tuyên bố nghiệp vụ đã hoàn tất khi chưa có bằng chứng.

## 4. Xác minh theo user journey đầu-cuối

Một user journey có thể đi qua nhiều service và hệ thống bên ngoài. Kiểm tra từng endpoint riêng lẻ không đủ.

~~~mermaid
flowchart LR
    A["User action"] --> B["API / Gateway"]
    B --> C["Application service"]
    C --> D["Authoritative write"]
    D --> E["Event / Queue"]
    E --> F["Worker / Downstream"]
    F --> G["Business state update"]
    G --> H["User-visible confirmation"]
    H --> I["Reconciliation / Audit"]
~~~

### Các điểm kiểm tra

- Request được xác thực và authorize đúng.
- Business validation chấp nhận input hợp lệ.
- Write commit thành công ở nguồn dữ liệu chuẩn.
- Event/outbox được tạo đúng nếu workflow async.
- Consumer nhận và xử lý event.
- Downstream side effect được xác nhận.
- State machine chuyển đúng trạng thái.
- Người dùng nhìn thấy kết quả cuối theo contract.
- Audit/reconciliation có thể đối chiếu cùng business identifier.

### Chọn journey trọng yếu

Ưu tiên luồng có tác động lớn nếu lỗi: login, checkout/payment, order creation, inventory reservation, data export, admin permission, subscription renewal, webhook và scheduled settlement. Một service có nhiều tính năng không cần chạy mọi journey trong mỗi checkpoint; chọn các journey gắn trực tiếp với incident và SLO.

## 5. State machine và invariants nghiệp vụ

Sau recovery, không chỉ kiểm tra record tồn tại. Kiểm tra nó đang ở **trạng thái hợp lệ** và các chuyển trạng thái tuân thủ quy tắc.

### Ví dụ state machine đơn hàng

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> PaymentPending
    PaymentPending --> Paid
    PaymentPending --> PaymentFailed
    Paid --> FulfillmentPending
    FulfillmentPending --> Shipped
    Shipped --> Delivered
    PaymentFailed --> Cancelled
    Created --> Cancelled
    Delivered --> [*]
~~~

State machine thực tế có thể phức tạp hơn và có các trạng thái refund, partial fulfillment, dispute hoặc manual review. Sơ đồ chỉ minh họa.

### Invariants mẫu

| Domain | Invariant cần kiểm tra |
| --- | --- |
| Payment | Một business payment intent không bị charge hai lần ngoài contract. |
| Order | Order không chuyển sang fulfilled trước khi điều kiện payment/fulfillment đạt. |
| Inventory | Reservation không vượt available quantity theo quy tắc concurrency. |
| Account | Quyền bị revoke không tiếp tục cho phép thao tác được bảo vệ. |
| Subscription | Một kỳ billing không bị ghi nhận nhiều lần ngoài chính sách retry. |
| Messaging | Event được xử lý theo idempotency/deduplication contract. |
| Multi-tenant | Record và response không vượt tenant boundary. |
| Reporting | Snapshot/version và thời điểm dữ liệu được thể hiện đúng. |

### Kiểm tra transition, không chỉ status cuối

Một order ở trạng thái Paid có thể trông đúng, nhưng audit cho thấy hai lần charge và một lần refund tự động. Một inventory count cuối cùng đúng nhưng reservation từng âm rồi được sửa thủ công. Cần xem transition history, event IDs, transaction references và audit trail để hiểu side effects đã xảy ra.

## 6. Đồng bộ và bất đồng bộ: hai kiểu xác minh khác nhau

| Luồng | Ví dụ | Recovery check |
| --- | --- | --- |
| **Synchronous** | API cập nhật profile, đọc order. | Request response, commit, read-after-write, business validation. |
| **Asynchronous** | Queue worker xử lý payment event. | Publish, consume, ack, retry, state transition, backlog. |
| **Scheduled** | Daily settlement, expiry job. | Schedule, last successful run, next run, missed windows, idempotency. |
| **Webhook** | Payment provider callback. | Delivery attempts, signature validation, dedupe, final state. |
| **Stream** | CDC, event projection, analytics. | Offset, lag, checkpoint, projection consistency, replay. |
| **Batch/file** | Export/import, reconciliation. | Input/output counts, partial files, checkpoint, duplicate rows. |

### Đồng bộ có thể thành công trong khi bất đồng bộ vẫn lỗi

API trả 202 Accepted chỉ chứng minh request được chấp nhận theo contract; worker có thể chưa xử lý. Nếu incident làm worker dừng, queue backlog có thể tăng dù API đã trả response bình thường. Recovery cần xác minh cả enqueue và eventual completion.

### Bất đồng bộ có thể hoàn tất sau khi người dùng đã nhận timeout

Một request timeout không có nghĩa side effect chưa xảy ra. Payment provider có thể đã charge, nhưng callback chưa về. Khi user retry, hệ thống có thể tạo duplicate nếu không dùng idempotency key và trạng thái transaction được kiểm tra.

## 7. Idempotency, retry và duplicate side effects

Idempotency giúp cùng một logical operation được gửi lại mà không tạo thêm side effect ngoài contract. Nó đặc biệt quan trọng sau crash, timeout, worker restart và network partition.

### Câu hỏi xác minh

- Có idempotency key cho operation không?
- Key scope theo user, tenant, endpoint hoặc business transaction?
- Key có TTL/retention dài đủ cho retry window?
- Provider và application có cùng idempotency semantics?
- Retry có thể chạy đồng thời trên nhiều worker?
- Request timeout có thể xảy ra sau khi downstream đã commit?
- Duplicate detection/audit có tìm được cùng business intent?
- Có quy trình xử lý key collision hoặc key reused với payload khác?

### Retry policy

Retry nên có:
- giới hạn số lần và tổng thời gian;
- exponential backoff và jitter;
- phân loại retryable/non-retryable errors;
- deadline/cancellation;
- idempotency hoặc deduplication;
- dead-letter/quarantine cho message không thể xử lý;
- observability về attempts và final outcome.

Không retry mù các thao tác không idempotent như charge, transfer, create booking hoặc send notification. Trước retry cần xác định trạng thái side effect theo provider/business reference.

## 8. Payment: kiểm tra transaction state và đối soát

Payment là ví dụ điển hình vì một thao tác có thể đi qua app, gateway, provider, webhook, ledger và order service.

### Các trạng thái có thể gặp

- Created/initiated;
- Pending/processing;
- Authorized;
- Captured/settled;
- Failed/declined;
- Reversed/voided;
- Refunded/partially refunded;
- Unknown/indeterminate.

Tên trạng thái phụ thuộc provider. Không tự map mọi timeout thành Failed.

### Recovery checks

1. Lấy danh sách payment intents trong time window/cohort bị ảnh hưởng theo quy trình được phép.
2. So application state với provider transaction reference.
3. Xác minh amount, currency, merchant, idempotency key và trạng thái.
4. Tìm request timeout nhưng provider đã commit.
5. Kiểm tra webhook delivery, signature validation, retry và dedupe.
6. Đối chiếu ledger entries và order state.
7. Xử lý pending/unknown qua Payments Owner; không tự charge lại.
8. Xác minh refund/void/reversal có audit và trạng thái cuối.

### Bảng reconciliation minh họa

| Business intent | App state | Provider state | Ledger | Hướng xử lý |
| --- | --- | --- | --- | --- |
| P-101 | Paid | Captured | One debit | Đúng, xác nhận. |
| P-102 | Pending | Captured | No debit | Cần kiểm tra webhook/ledger posting. |
| P-103 | Failed | Captured | One debit | Mismatch; không retry charge, chuyển Payments Owner. |
| P-104 | Paid | Captured twice | Two debits | Duplicate side effect; quy trình reversal/refund. |
| P-105 | Pending | Unknown | No entry | Query provider theo reference trước khi quyết định retry. |

Không dùng bảng giả định để kết luận dữ liệu production. Đây là mẫu so sánh các nguồn sự thật và quyết định cần owner.

## 9. Order và inventory: tránh oversell, orphan reservation

Sau khi process trở lại, order service có thể chạy nhưng inventory reservation hoặc fulfillment workflow vẫn ở trạng thái dở dang.

### Kiểm tra order

- Order IDs được tạo trong incident window.
- Order state và transition history.
- Payment linkage và provider references.
- Customer confirmation/notification.
- Cancellation, partial fulfillment và refund.
- Các order tạo từ retry có trùng logical intent không.

### Kiểm tra inventory

- Available/on-hand/reserved quantities theo mô hình dữ liệu.
- Reservation lease và expiry.
- Release reservation cho order thất bại/cancelled.
- Duplicate reservation hoặc reservation không gắn order.
- Event lag giữa inventory, order và warehouse.
- Reconciliation giữa source of truth và read model.

### Invariant ví dụ

Tổng reserved quantity không vượt quá lượng có thể phân bổ theo quy tắc của domain; một reservation chỉ được consume/release theo state transition hợp lệ. Không chỉnh số tồn trực tiếp để làm dashboard đẹp; Inventory/Data Owner phải xác định nguồn chuẩn và quy trình repair.

## 10. Authentication, authorization và subscription

Process có thể chạy lại nhưng user vẫn không thể hoàn tất hành trình do token, permission cache hoặc entitlement chưa phục hồi.

### Kiểm tra authentication

- Login/token issuance thành công với test identity được phép.
- Access token có đúng issuer, audience, scope và expiry.
- Refresh flow hoạt động qua vòng đời đại diện.
- Session/cookie và logout semantics.
- MFA/identity provider callback nếu có.
- Background service identity riêng với user session.

### Kiểm tra authorization

- Positive test: role được phép thực hiện đúng hành động.
- Negative test: role không được phép vẫn bị từ chối.
- Revoke test: quyền vừa thu hồi không tiếp tục có hiệu lực ngoài policy.
- Tenant isolation: user không đọc/ghi tenant khác.
- Audit ghi nhận actor, resource và decision.

### Subscription/entitlement

- Plan state và billing period.
- Grace period/suspension/reactivation.
- Feature access theo entitlement.
- Cache/read model cập nhật sau payment/renewal.
- Scheduled renewal và retry.
- Không cấp quyền rộng để làm request pass; Business/IAM Owner xác nhận policy.

## 11. Queue, event và worker: backlog đã xử lý đúng chưa?

Worker Ready không đồng nghĩa queue đã phục hồi. Backlog có thể còn, consumer lag có thể tăng hoặc message có thể bị dead-letter.

### Recovery metrics

| Metric | Câu hỏi |
| --- | --- |
| Queue depth/backlog | Bao nhiêu message đang chờ? |
| Oldest message age | Message cũ nhất đã chờ bao lâu? |
| Consumer lag/offset | Consumer có tiến đều? |
| Ack/nack rate | Message được hoàn tất hay liên tục bị retry? |
| Retry count | Có poison message hoặc dependency failure? |
| DLQ depth | Có message bị bỏ sang dead-letter? |
| Processing throughput | Tốc độ xử lý có vượt tốc độ message mới? |
| Duplicate/dedup count | Có xử lý lặp? |
| End-to-end completion time | Từ publish đến business state cuối mất bao lâu? |

### Xác minh từng message class

Không chỉ xem tổng backlog. Phân đoạn theo topic, partition, event type, tenant class, schema version, priority và age. Một queue có thể rỗng vì message đã bị drop hoặc dead-letter; cần xem tổng accepted = processed + pending + intentionally rejected theo semantics của hệ thống.

### Replay và redrive

Trước replay:
- xác định message đã tạo side effect chưa;
- kiểm tra idempotency/dedup;
- xác định offset/partition/time window;
- ước lượng downstream capacity;
- chọn batch/rate có thể dừng;
- ghi audit và owner;
- theo dõi duplicate, DLQ và final state.

Không reset offset hoặc purge queue để giảm số backlog nếu chưa có Data/Business Owner phê duyệt.

## 12. Webhook và tích hợp đối tác

Một hệ thống có thể khôi phục API nhưng webhook từ provider vẫn pending hoặc bị retry. Hoặc webhook được gửi nhiều lần và handler xử lý trùng.

### Kiểm tra

- Provider delivery status và retry schedule;
- signature/timestamp validation;
- event ID và deduplication store;
- endpoint response code và latency;
- webhook consumer backlog;
- ordering guarantees của provider;
- callback state so với transaction/order source of truth;
- các event không thể retry hoặc đã hết retention.

### Tránh xử lý sai thứ tự

Nếu event PaymentCaptured tới trước PaymentAuthorized do retry/ordering, consumer phải tuân theo state machine và provider semantics. Không giả định arrival order luôn là business order. Dùng event version, sequence hoặc authoritative query khi cần.

## 13. Batch, scheduled jobs và báo cáo

Process có thể chạy lại nhưng job schedule đã bỏ lỡ một cửa sổ hoặc checkpoint bị ghi sai.

### Recovery checklist cho batch

- Job run ID, schedule window và owner.
- Input count/checksum và nguồn dữ liệu.
- Output count, partial file và finalization marker.
- Checkpoint/offset/last successful watermark.
- Retry attempts và duplicate processing.
- Downstream import/ack.
- Reconciliation giữa input, processed, skipped, failed.
- Backfill window và capacity.

### Báo cáo/read model

Một report API có thể trả 200 nhưng projection/index chưa bắt kịp. Xác minh:
- source watermark;
- projection lag;
- snapshot timestamp;
- record counts và sampling;
- partition/tenant/region coverage;
- data freshness label;
- job cuối cùng thành công;
- backfill completion.

Không tuyên bố báo cáo mới nhất khi nó chỉ phục vụ snapshot cũ mà không hiển thị thời điểm dữ liệu.

## 14. Data integrity và reconciliation

Reconciliation so sánh các nguồn dữ liệu hoặc các bước của workflow để tìm mismatch. Đây là cách xác minh nghiệp vụ sau incident, nhất là khi timeout, crash hoặc retry khiến trạng thái không rõ.

### Các loại đối soát

- **Record-level:** cùng business ID có state/value khác nhau?
- **Count-level:** số request accepted có khớp completed + pending + rejected?
- **Financial:** debit/credit/settlement/refund khớp?
- **Inventory:** reservation/consume/release khớp?
- **Event-level:** event đã publish/consume/ack chưa?
- **Permission-level:** policy, role và audit decision có khớp?
- **Temporal:** state transition có xảy ra đúng thứ tự/thời gian?
- **Cross-system:** application, provider, ledger, CRM, warehouse có cùng kết quả?

### Quy trình reconciliation

1. Xác định incident window và affected cohort.
2. Xác định source of truth cho từng entity.
3. Chọn identifiers và fields tối thiểu cần so sánh.
4. Lấy dữ liệu qua approved read path và access controls.
5. Phân loại match, mismatch, unknown và pending.
6. Định lượng số record và business impact.
7. Giao owner quyết định repair/replay/reversal.
8. Thực hiện change có approval, audit và idempotency.
9. Chạy đối soát lại sau repair.
10. Ghi residual risk, deadline và stakeholder communication.

### Không biến reconciliation thành bulk update tùy tiện

Nếu phát hiện 1.000 order ở trạng thái Pending, không update tất cả thành Paid chỉ vì provider dashboard có số tiền tương ứng. Cần join đúng provider reference, currency, amount, tenant, idempotency key và trạng thái; Data/Business Owner phê duyệt logic repair.

## 15. Partial success và trạng thái Unknown

Distributed workflow có thể hoàn tất một số bước nhưng thất bại ở bước khác. Đây là lý do cần trạng thái Unknown/NeedsReconciliation thay vì ép mọi thứ thành Success hoặc Failed.

| Kết quả | Ví dụ | Hành động |
| --- | --- | --- |
| **Success** | Write và downstream confirmation đều được xác minh. | Tiếp tục workflow. |
| **Failed safely** | Validation fail trước side effect. | Có thể báo lỗi/retry theo policy. |
| **Pending** | Đã enqueue, worker chưa hoàn tất. | Theo dõi completion và deadline. |
| **Unknown** | Timeout sau khi gọi provider, không rõ side effect. | Query authoritative provider/source trước retry. |
| **Partial** | Payment captured nhưng order update lỗi. | Reconcile và hoàn tất bước thiếu có kiểm soát. |
| **Compensating** | Saga đang void/refund/release reservation. | Theo dõi compensation tới terminal state. |

Không chuyển Unknown thành Failed chỉ để user có thể bấm lại. Không chuyển Partial thành Success khi downstream chưa xác nhận. Product/API contract cần diễn đạt trạng thái này rõ để người dùng không tạo duplicate.

## 16. Saga và compensating actions

Một business workflow có thể gồm nhiều transaction cục bộ: reserve inventory, charge payment, create shipment. Nếu một bước lỗi, hệ thống có thể cần compensation thay vì rollback toàn bộ distributed transaction.

### Ví dụ

~~~mermaid
flowchart TD
    A["Create order"] --> B["Reserve inventory"]
    B --> C["Capture payment"]
    C --> D["Create shipment"]
    D --> E["Order fulfilled"]
    C -. "shipment step fails" .-> F["Void/refund payment"]
    F --> G["Release inventory"]
    G --> H["Order cancelled / compensation complete"]
~~~

### Xác minh sau recovery

- Saga state và current step.
- Compensation command đã phát/chạy chưa.
- Payment void/refund status.
- Inventory release status.
- Shipment/fulfillment request có tồn tại không.
- Duplicate command và retry.
- Final state và audit.

Compensation không phải lúc nào cũng đảo ngược hoàn toàn một side effect. Email đã gửi không thể “thu hồi”; shipment đã rời kho có thể cần quy trình trả hàng; payment refund có thời gian xử lý riêng. Business Owner xác định terminal state và thông báo phù hợp.

## 17. Synthetic transaction và business probes

Synthetic check mô phỏng một hành trình hoặc một phần nghiệp vụ để phát hiện lỗi trước khi người dùng báo. Nó cần được thiết kế an toàn.

### Các cấp probe

| Cấp | Ví dụ | Tác dụng |
| --- | --- | --- |
| **Liveness** | Process còn phản hồi? | Phát hiện process dead/hung. |
| **Readiness** | Instance có nên nhận traffic? | Routing và capacity. |
| **Dependency check** | DB/cache/identity có kết nối? | Tình trạng dependency. |
| **API contract probe** | Endpoint trả schema/status đúng? | Technical behavior. |
| **Business synthetic** | Tạo test order trong sandbox, xác minh trạng thái. | User journey và business outcome. |
| **Reconciliation probe** | So transaction/event state qua các nguồn. | Data correctness. |

### Thiết kế synthetic an toàn

- Dùng sandbox/test tenant/test account hoặc dữ liệu được phê duyệt.
- Đặt marker để nhận diện test transaction.
- Dùng idempotency key riêng và ổn định.
- Tránh gửi email/SMS thật, charge tiền hoặc tạo shipment thật.
- Nếu có side effect, có cleanup/void/refund procedure và owner.
- Không dùng dữ liệu cá nhân thật không cần thiết.
- Rate thấp, timeout/deadline rõ và có circuit breaker.
- Tách synthetic traffic khỏi business metrics hoặc đánh dấu rõ.
- Kiểm tra cả positive và negative path.
- Đảm bảo probe không trở thành nguyên nhân làm dependency quá tải.

### Probe không thay thế reconciliation

Synthetic order thành công chứng minh một hành trình test có thể chạy; nó không chứng minh mọi transaction production trong incident window đều đúng. Cần kết hợp probe với cohort metrics, audit và reconciliation.

## 18. Phân đoạn recovery theo cohort

Aggregate metrics có thể che một nhóm người dùng vẫn lỗi. Sau recovery, phân đoạn theo:
- tenant/account class;
- region/zone;
- client version/platform/browser;
- role/entitlement;
- API operation/business journey;
- payment provider/identity provider;
- queue topic/partition/event version;
- time window trước, trong và sau mitigation;
- version/config/feature flag;
- customer tier hoặc SLA nếu policy cho phép.

### Bảng minh họa

| Cohort | Journey attempts | Completed | Pending | Failed | Completion rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Region A, client v8.4 | 2.000 | 1.940 | 40 | 20 | 97,0% |
| Region B, client v8.4 | 1.500 | 1.490 | 5 | 5 | 99,3% |
| Region A, client v8.3 | 800 | 792 | 4 | 4 | 99,0% |

Completion rate là một góc nhìn, không đủ để kết luận. Cần xem mẫu số, unique users, mức độ quan trọng của workflow, pending age, side effects và control group. Không chia cohort quá nhỏ đến mức lộ danh tính hoặc tạo metric cardinality cao.

## 19. Xác minh SLO và business KPI cùng nhau

SLO technical và KPI nghiệp vụ trả lời câu hỏi khác nhau.

| Technical SLI/SLO | Business indicator |
| --- | --- |
| Availability/error rate | Tỷ lệ user hoàn tất journey |
| p95/p99 latency | Thời gian hoàn tất đơn/giao dịch |
| Request throughput | Orders/payments/subscriptions completed |
| Queue lag | Business workflows pending/overdue |
| DB/cache health | Record consistency, ledger/inventory match |
| Auth success | User được cấp đúng quyền và không vượt quyền |
| Webhook delivery | Provider event được áp dụng đúng state |
| Batch duration | Input/output counts được đối soát |

Một dịch vụ có thể đáp ứng availability SLO nhưng business completion giảm vì request trả lỗi nghiệp vụ; ngược lại, một số request technical timeout có thể vẫn hoàn tất ở downstream. Dùng cả hai góc nhìn để không tuyên bố recovery sai.

## 20. Phân loại impact và SEV sau khi process hồi

Khi process đã chạy lại, incident severity có thể cần giữ nguyên trong giai đoạn xác minh. Không hạ SEV chỉ vì technical error rate giảm nếu dữ liệu/giao dịch vẫn chưa rõ.

| Dấu hiệu | Cần đánh giá |
| --- | --- |
| Process healthy, journey vẫn fail | Business service chưa recovered. |
| Journey pass, transaction state unknown | Cần reconciliation trước khi retry/close. |
| Một tenant vẫn bị lỗi | Cohort-specific impact và hợp đồng/SLA. |
| Backlog lớn nhưng đang giảm | Recovery progress, ETA theo throughput và age. |
| Duplicate payment/data exposure | Security/Financial/Data incident escalation. |
| Synthetic pass, production cohort fail | Probe không đại diện hoặc issue theo cohort. |
| Technical SLO đạt nhưng KPI chưa phục hồi | Business impact còn tồn, có thể có độ trễ hoặc state mismatch. |

IC dựa trên ma trận SEV của tổ chức. Một nhóm nhỏ bị ảnh hưởng vẫn có thể là SEV cao nếu tác động tài chính, dữ liệu, an toàn hoặc bảo mật nghiêm trọng.

## 21. Incident Command và phân vai xác minh nghiệp vụ

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Quyết định trạng thái incident, DoD, ưu tiên, checkpoint và Comms. |
| **Technical Lead (TL)** | Tổng hợp technical recovery, dependency và evidence. |
| **Application Owner** | User journeys, API contracts, app state transitions. |
| **Business/Product Owner** | Định nghĩa expected outcome, business invariants và acceptance. |
| **Data/DB Owner** | Authoritative source, reconciliation, repair và audit. |
| **Payments/Finance Owner** | Payment provider, ledger, settlement, refund/duplicate handling. |
| **Queue/Integration Owner** | Backlog, offsets, webhook, retries, DLQ và downstream. |
| **Security/IAM Owner** | Auth, permissions, tenant isolation và access audit. |
| **SRE/Observability Owner** | SLO, cohort metrics, synthetic probes và dashboard. |
| **Operator** | Thực hiện thay đổi/replay/repair theo approval và scope. |
| **Communications Lead** | Cập nhật stakeholder, customer-facing status và next update. |
| **Scribe** | Timeline, evidence, unknowns, decisions, owners và deadlines. |

### Nguyên tắc phân vai

Technical Lead có thể xác nhận process/service health; **Business Owner xác nhận expected business outcome**; Data/Payments Owner xác nhận record/ledger; IC quyết định incident status theo DoD. Không để một người chỉ nhìn dashboard kỹ thuật tự xác nhận mọi nghiệp vụ.

## 22. Quy trình xác minh trong 30 phút đầu sau technical recovery

Mốc 30 phút là ví dụ điều phối, không thay thế thời lượng phù hợp với token TTL, queue SLA, batch schedule hoặc business contract.

1. **T0 — Ghi nhận technical recovery:** process, deployment, routing và dependency.
2. **T+3 — Chọn journey trọng yếu:** luồng gây incident và luồng phụ thuộc trực tiếp.
3. **T+5 — Kiểm tra synthetic an toàn:** test tenant/sandbox và positive/negative path.
4. **T+8 — Phân đoạn production cohort:** attempts, successes, failures, pending và unique affected.
5. **T+10 — Kiểm tra state transitions:** source of truth, transaction state, event IDs.
6. **T+12 — Kiểm tra async:** queue lag, webhook, retry, DLQ, cron và backlog.
7. **T+15 — Đối soát rủi ro cao:** payment, inventory, permissions hoặc data integrity.
8. **T+20 — Xác định tồn:** pending/unknown/partial/duplicate, owner và deadline.
9. **T+25 — Đánh giá SLO/KPI:** technical và business indicators theo cohort.
10. **T+30 — IC checkpoint:** tiếp tục Monitoring, mở rộng investigation, escalate hoặc xác nhận DoD.

Nếu nghiệp vụ cần nhiều thời gian hơn, ghi rõ lý do và cửa sổ quan sát; đừng ép mọi incident vào 30 phút.

## 23. Runbook xác minh business recovery

1. Ghi lại incident window, mitigation/restart timeline và affected cohorts.
2. Chọn user journeys trọng yếu theo business impact.
3. Xác định source of truth và expected terminal states.
4. Kiểm tra technical readiness và dependency health.
5. Chạy synthetic test an toàn với test identity/tenant.
6. Kiểm tra production journey success theo cohort và denominator.
7. Đối chiếu application state với provider/ledger/inventory/identity.
8. Kiểm tra queue, webhook, scheduled jobs, retry và DLQ.
9. Tìm pending/unknown/partial/duplicate side effects.
10. Giao Data/Business Owner xử lý mismatch theo approval.
11. Theo dõi SLO và KPI qua cửa sổ đại diện.
12. Cập nhật stakeholder: recovered, monitoring, known impact và next update.
13. Đánh giá DoD với IC và owner nghiệp vụ.
14. Đóng incident hoặc chuyển tồn đọng thành follow-up có owner/deadline.

### Mẫu decision brief

~~~text
INC-410 | 15:20 ICT | Business recovery checkpoint
Technical: app-api Ready, dependency health ổn, error rate về baseline.
Journey: login pass; create-order pass trên test tenant.
Production cohort: order completion 98,8%; pending 1,0%; failed 0,2%.
Data: 12 payment intents trong window còn UNKNOWN; provider query đang chạy.
Queue: backlog giảm, oldest age 7 phút; webhook consumer còn lag.
Invariant: duplicate charge chưa phát hiện trong sample; reconciliation toàn cohort chưa xong.
Business Owner: xác nhận checkout journey mới hoạt động.
Payments Owner: chịu trách nhiệm 12 intent UNKNOWN, không retry trước provider check.
IC: chuyển Monitoring; không tuyên bố tất cả giao dịch đã hoàn tất.
Next checkpoint: 15:40 ICT; customer update 15:45 ICT.
~~~

## 24. Approval và kiểm soát business repair

Sau technical recovery có thể cần redrive message, replay event, refund/void payment, release inventory hoặc sửa state. Đây là các hành động có side effect.

### Trước khi thực hiện

- Có source of truth và record identifiers đúng.
- Hiểu state hiện tại, transition hợp lệ và side effect đã xảy ra.
- Kiểm tra idempotency/deduplication và replay window.
- Có Data/Business/Payments Owner phê duyệt.
- Operator readback exact scope, batch size, rate và stop conditions.
- Có audit trail và kế hoạch rollback/compensation nếu có.
- Chạy dry-run/simulation trên dữ liệu test nếu khả thi.
- Đối soát sau hành động và báo cáo số record thành công/thất bại.

### Readback mẫu

~~~text
Operator: Tôi xác nhận redrive chỉ gồm event type ORDER_PAYMENT_CONFIRMED
trong time window được chỉ định, tối đa 100 events mỗi batch.
Payments Owner đã xác minh provider state; idempotency/dedupe được bật.
Tôi không reset toàn bộ topic, không replay các event UNKNOWN và không sửa
ledger trực tiếp. Sau batch đầu, tôi dừng để đối soát counts và business state.
Nếu duplicate, provider mismatch hoặc DLQ tăng, tôi dừng và báo IC.
~~~

## 25. Truyền thông sau khi process đã chạy lại

### Thông báo nội bộ

~~~text
[INC-410] 15:25 ICT — Technical service restored; business verification ongoing
Các instance của checkout-api đã hoạt động và các kiểm tra kỹ thuật chính
đang đạt ngưỡng. Đội tiếp tục xác minh trạng thái payment/order và xử lý
một nhóm giao dịch pending trong incident window. Chưa xác nhận toàn bộ
giao dịch tồn đã hoàn tất.
Cập nhật tiếp theo: 15:45 ICT.
~~~

### Thông báo khi business recovery đạt

~~~text
[INC-410] 16:10 ICT — Service recovered
Các hành trình checkout trọng yếu đã được xác minh trên nhóm người dùng
bị ảnh hưởng. Những giao dịch pending trong thời gian sự cố đã được đối soát
theo quy trình nghiệp vụ. Đội tiếp tục theo dõi các chỉ số và hoàn tất
các hành động phòng ngừa sau sự cố.
~~~

### Khi còn tồn đọng

~~~text
[INC-410] 16:10 ICT — Service operating; follow-up reconciliation ongoing
Dịch vụ hiện xử lý thành công các yêu cầu mới. Một số giao dịch trong
incident window vẫn cần xác minh trạng thái cuối với hệ thống đối tác.
Các giao dịch này đã được giao owner xử lý riêng; người dùng không cần
lặp lại thao tác khi chưa có hướng dẫn.
Cập nhật tiếp theo: 16:30 ICT.
~~~

Không dùng cụm “mọi thứ đã bình thường” khi chưa xác minh tồn đọng. Phân biệt rõ technical restored, business recovered và reconciliation ongoing.

## 26. Tình huống 1 — API chạy lại nhưng payment chưa hoàn tất

Checkout API đã Ready sau restart. Tỷ lệ 5xx về baseline, nhưng một số payment intent trong thời gian outage đang Pending. Provider có thể đã capture tiền nhưng webhook chưa được xử lý.

### Điều tra

- So app payment state với provider transaction reference.
- Kiểm tra webhook backlog, signature validation và dedupe.
- Tìm request timeout sau provider side effect.
- Đối chiếu ledger và order state.
- Xác định các intent UNKNOWN; không retry charge.

### Recovery

Payments Owner query provider theo reference và quyết định capture/void/refund/reconcile theo state. Queue Owner redrive webhook/event sau khi xác minh idempotency. Business Owner xác nhận order cuối và customer communication. Technical recovery không đủ cho tới khi pending transactions có owner và outcome.

## 27. Tình huống 2 — Worker chạy lại nhưng backlog và DLQ còn

Một consumer restart thành công, health endpoint xanh. Tuy nhiên queue depth vẫn tăng, oldest message age vượt SLA và DLQ chứa event do schema incompatibility.

### Điều tra

- Consumer lag/offset và processing throughput;
- event version/schema và consumer compatibility;
- retry rate, poison messages và DLQ reason;
- downstream capacity và rate limit;
- partition skew hoặc hot key.

### Recovery

Sửa compatibility/forward fix, redrive DLQ theo batch đã duyệt, giữ idempotency và theo dõi end-to-end completion. Không xóa DLQ để làm dashboard xanh. Xác nhận accepted messages được phân loại processed, pending hoặc intentionally rejected theo contract.

## 28. Tình huống 3 — Login hoạt động nhưng authorization vẫn sai

Identity service chạy lại và phát token thành công. Tuy nhiên một số user vẫn bị 403 vì role mapping/cache chưa cập nhật; một số khác có nguy cơ giữ quyền cũ sau revoke.

### Xác minh

- Token issuer/audience/scope và claims metadata.
- Authorization policy và role mapping.
- Permission cache invalidation/version.
- Positive/negative tests theo role.
- Revoke propagation và audit.
- Tenant isolation.

Không cấp admin cho mọi user để phục hồi nhanh. IAM/Security Owner xác nhận quyền đúng và kiểm tra cả allow lẫn deny paths.

## 29. Tình huống 4 — Inventory API trả 200 nhưng oversell đã xảy ra

Inventory service trở lại và trả available quantity bình thường. Trong outage, hai request cùng reserve một số lượng do lock/transaction timeout; dữ liệu hiển thị cuối đã được điều chỉnh nhưng một số order đã xác nhận quá số lượng.

### Xác minh

- Reservation history và transaction timestamps.
- Order/payment/warehouse records.
- Concurrency/locking/optimistic version.
- Reservation expiry/release.
- Fulfillment commitments và customer impact.
- Reconciliation giữa available, reserved và allocated.

Inventory/Business Owner quyết định backorder, cancellation, fulfillment hoặc compensation. Không sửa số lượng tổng để che oversell.

## 30. Tình huống 5 — Webhook bị giao lặp sau recovery

Provider retry webhook trong outage. Khi endpoint chạy lại, nhiều bản cùng event ID được xử lý. Handler trả 2xx nhưng downstream notification được gửi nhiều lần.

### Xác minh

- Provider event IDs và delivery attempts.
- Dedupe store/retention window.
- Handler side effects và idempotency.
- Queue downstream và notification provider.
- Ordering/version của events.

### Recovery

Ngăn side effect mới bị lặp, xử lý duplicate records theo policy, xác nhận event đã được áp dụng đúng một lần theo business contract. Notification đã gửi không thể thu hồi; Comms/Business Owner đánh giá cần thông báo hay không.

## 31. Tình huống 6 — Batch chạy lại nhưng bỏ lỡ một cửa sổ

Job scheduler và worker đã hoạt động. Tuy nhiên job 02:00 thất bại giữa chừng, job 03:00 chạy thành công nhưng checkpoint bị đẩy qua phần dữ liệu chưa xử lý.

### Xác minh

- Job run IDs, schedule windows và watermarks.
- Input/output counts, checksums và partial files.
- Last committed checkpoint.
- Duplicate/skip detection.
- Downstream import acknowledgement.
- Backfill scope và capacity.

Không chỉ chạy lại toàn bộ batch nếu output không idempotent. Batch/Data Owner chọn replay từ checkpoint an toàn, đối soát counts và xác nhận downstream.

## 32. Tình huống 7 — Search/read model vẫn stale

Application API và database khỏe. Người dùng tạo record thành công nhưng search không thấy vì indexer consumer lag và projection checkpoint chưa tiến.

### Xác minh

- Database authoritative record.
- Outbox/event publish và consumer offset.
- Indexer lag, failed documents và schema version.
- Search index watermark và refresh semantics.
- Tenant/region partition coverage.

Recovery có thể yêu cầu redrive/backfill index. Search Owner xác nhận record xuất hiện đúng, không duplicate và query filter/permission chính xác. Không coi API write thành công là search journey đã phục hồi.

## 33. Tình huống 8 — Process Ready nhưng một tenant vẫn không dùng được

Một service multi-tenant phục hồi tổng thể. Một tenant có custom config/SSO/region affinity vẫn bị lỗi. Aggregate completion rate đạt 99,8%, nhưng tenant này chưa hoàn tất giao dịch.

### Xác minh

- Tenant cohort và contract/SLA.
- Custom integration, identity provider, entitlement và routing.
- Region/replica/config version.
- Data residency và tenant-specific feature flags.
- Customer journey và business owner confirmation.

Không hạ SEV chỉ vì cohort nhỏ nếu nghĩa vụ hoặc tác động khách hàng vẫn nghiêm trọng. Giao owner và truyền thông theo kênh được duyệt.

## 34. Incident record và business recovery decision log

~~~yaml
# Mẫu minh họa; không chứa PII hoặc dữ liệu giao dịch thật.
incident_id: "INC-2026-410"
service: "checkout-platform"
chapter: "Sự cố ứng dụng"
state: "monitoring"
timezone: "Asia/Ho_Chi_Minh"
technical_recovery_at: "2026-12-01T15:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
business_owner: "D"
payments_owner: "E"
queue_owner: "F"
data_owner: "G"
impact:
  - "Checkout API đã phục hồi về technical baseline"
  - "Một số payment intents trong incident window còn pending/unknown"
technical_checks:
  process: "healthy"
  routing: "healthy"
  dependencies: "within guardrails"
  slo: "within target window"
business_checks:
  login_journey: "pass"
  create_order_journey: "pass on test tenant"
  payment_reconciliation: "in progress"
  queue_backlog: "decreasing; oldest age monitored"
  duplicate_side_effects: "no confirmed duplicate in checked sample"
unknowns:
  - "12 payment intents cần provider confirmation"
  - "One scheduled consumer has not yet crossed its next run"
decisions:
  - id: "DEC-410-1"
    action: "Continue monitoring; do not retry unknown payment intents"
    owner: "Payments Owner"
    due: "2026-12-01T16:00:00+07:00"
  - id: "DEC-410-2"
    action: "Verify scheduled consumer at next approved checkpoint"
    owner: "Queue Owner"
    due: "2026-12-01T17:00:00+07:00"
next_checkpoint: "2026-12-01T15:40:00+07:00"
~~~

### Timeline fact / hypothesis / decision

| Giờ ICT | Loại | Nội dung | Nguồn |
| --- | --- | --- | --- |
| 15:10 | Technical fact | API replicas Ready và dependency ổn. | Platform/SRE. |
| 15:15 | Business test | Test tenant hoàn tất create-order. | Business Owner. |
| 15:20 | Data finding | 12 payment intents chưa có terminal state xác minh. | Payments Owner. |
| 15:25 | Decision | Không retry unknown intents; query provider. | IC/Payments. |
| 15:30 | Async finding | Queue lag giảm, scheduled consumer chưa chạy. | Queue Owner. |
| 15:40 | Checkpoint | Tiếp tục Monitoring, giữ owners/deadlines. | IC/Scribe. |

## 35. Recovery checklist

### Technical

- [ ] Process/container/Pod/instances ổn định, không crash loop/OOM bất thường.
- [ ] Routing, endpoints, capacity và failure domains đủ.
- [ ] Dependencies, authentication, database/cache và provider hoạt động.
- [ ] Error rate, latency, throughput và saturation đạt SLO trong cửa sổ phù hợp.
- [ ] Synthetic technical checks pass.

### Business journeys

- [ ] Chọn đúng journeys trọng yếu theo incident impact.
- [ ] Test identity/tenant được phép và test side effects an toàn.
- [ ] Positive và negative authorization paths đúng.
- [ ] State machine transition và terminal outcomes hợp lệ.
- [ ] User-visible confirmation phù hợp với authoritative state.
- [ ] Cohort bị ảnh hưởng và nhóm đối chứng được so sánh.

### Data and side effects

- [ ] Payment/order/inventory/entitlement records được đối soát khi liên quan.
- [ ] Pending/unknown/partial transactions có owner.
- [ ] Idempotency/retry/duplicate được kiểm tra.
- [ ] Queue, webhook, DLQ, cron, batch và stream backlog có trạng thái rõ.
- [ ] Không có data loss, cross-tenant access hoặc permission regression chưa xử lý.
- [ ] Repair/replay có approval và audit.

### Incident closure

- [ ] Technical recovery và business recovery được ghi riêng.
- [ ] Business/Data Owner xác nhận outcome.
- [ ] Known impact và residual work được thông báo.
- [ ] Owner/deadline/checkpoint cho tồn đọng.
- [ ] IC áp dụng DoD theo policy và ghi quyết định.
- [ ] Postmortem/action items có tiêu chí kiểm chứng.

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Đóng incident khi Pod Ready. | User journey/data có thể vẫn lỗi. | DoD nhiều lớp và business owner sign-off. |
| Chỉ chạy health endpoint. | Không kiểm tra side effects và state. | Synthetic journey + reconciliation. |
| Retry mọi request timeout. | Duplicate charge/order/notification. | Query source of truth và idempotency. |
| Ép Unknown thành Failed. | Người dùng retry và tạo side effect trùng. | Giữ trạng thái unknown, owner xác minh. |
| Xóa backlog/DLQ để dashboard xanh. | Mất message và che business work chưa xong. | Reconcile counts, redrive có kiểm soát. |
| Chỉ nhìn aggregate KPI. | Cohort/tenant nhỏ vẫn lỗi. | Segment theo journey và affected cohort. |
| Chỉ kiểm tra test tenant. | Production data/provider state còn sai. | Kết hợp synthetic và production reconciliation. |
| Coi 2xx webhook là event đã áp dụng. | Handler/downstream có thể chưa commit. | Xác minh state transition và dedupe. |
| Sửa ledger/inventory trực tiếp. | Tạo mismatch và audit gap. | Owner-approved repair, audit và recheck. |
| Dùng synthetic tạo giao dịch thật. | Gây charge, shipment hoặc notification ngoài ý muốn. | Sandbox, marker, idempotency và cleanup. |
| Hạ SEV vì error rate tổng giảm. | Financial/data/security impact vẫn còn. | Đánh giá impact và obligations theo cohort. |
| Không thông báo phần còn tồn. | Khách hàng thực hiện lại thao tác nguy hiểm. | Nêu rõ trạng thái, hướng dẫn và next update. |

## 37. Bài tập thực hành

### Bài tập A — Process Ready nhưng payment pending

Checkout API đã Ready, 5xx về baseline. Có 20 payment intents trạng thái Pending. Bạn cần bằng chứng nào trước khi kết luận recovery?

*Gợi ý:* Provider reference/status, webhook backlog, ledger, order state, idempotency và unique business intent. Pending cần owner; không retry charge mù.

### Bài tập B — Queue backlog biến mất

Queue depth về 0 nhưng DLQ tăng mạnh. Có thể kết luận worker đã phục hồi không?

*Gợi ý:* Không. Phân loại processed, pending, rejected, DLQ; kiểm tra event type/schema, final business state và redrive.

### Bài tập C — Synthetic pass, production cohort fail

Test tenant hoàn tất journey, nhưng một tenant enterprise vẫn nhận 403. Bạn cần phân đoạn theo chiều nào?

*Gợi ý:* Tenant config, SSO issuer, role/entitlement, region, feature flag, policy revision và app version. Business/Security Owner xác nhận.

### Bài tập D — Timeout sau side effect

Client timeout khi gọi payment provider. Có nên cho client retry ngay?

*Gợi ý:* Kiểm tra provider transaction theo idempotency/business reference trước. Trạng thái unknown không phải failed.

### Bài tập E — Inventory mismatch

API trả available quantity bình thường nhưng reservation audit cho thấy hai reservation cho một order. Cần đối soát gì?

*Gợi ý:* Order, reservation ID, stock ledger, consume/release, event IDs và fulfillment. Inventory Owner quyết định repair.

### Bài tập F — Business recovery window

Access token sống 60 phút; cron settlement chạy mỗi ngày; webhook provider retry trong 24 giờ. Cửa sổ quan sát recovery cần dựa trên gì?

*Gợi ý:* Bao phủ lifecycle liên quan hoặc có owner/test thay thế được phê duyệt; không dùng checkpoint 5 phút làm bằng chứng cho mọi dependency.

### Bài tập G — Game Day 30 phút

Phân vai IC, TL, App Owner, Business Owner, Data/Payments, Queue, Security, Operator, Comms và Scribe. Người hướng dẫn đưa inject:

1. **Phút 0:** API process vừa phục hồi, Pod Ready và error rate giảm.
2. **Phút 4:** Test tenant login pass, create-order pass.
3. **Phút 8:** Production payment cohort có 15 intents Pending/Unknown.
4. **Phút 12:** Queue backlog giảm nhưng DLQ tăng.
5. **Phút 16:** Một tenant enterprise vẫn bị 403.
6. **Phút 20:** Có đề nghị retry tất cả payment intents và purge DLQ.
7. **Phút 24:** Payments Owner xác nhận một intent đã captured; Queue Owner tìm thấy duplicate webhook.
8. **Phút 27:** IC yêu cầu business decision, owners, guardrails và customer communication.
9. **Phút 30:** Nhóm phải quyết định Monitoring hay Recovered theo DoD.

Đánh giá: nhóm có phân biệt technical/business health, giữ unknown state, tránh duplicate, kiểm tra cohort, giao owner và truyền thông trung thực không?

## 38. Phòng ngừa và postmortem không đổ lỗi

### Thiết kế business observability

- Theo dõi user journey completion, không chỉ endpoint availability.
- Gắn correlation/business IDs an toàn qua các service.
- Theo dõi state transitions, event lag và terminal outcomes.
- Có metric pending/unknown/partial/duplicate.
- Theo dõi queue age, DLQ, webhook retries và scheduled run watermarks.
- Có dashboard reconciliation theo business domain.
- Segment theo cohort có giới hạn cardinality và privacy controls.

### Recovery readiness

- Mỗi service có business DoD và owner được chỉ định.
- Runbook liệt kê source of truth và business invariants.
- Synthetic test dùng sandbox/test tenant và idempotency.
- Có reconciliation query/process đã được phê duyệt.
- Replay/redrive có dry-run, batch size, rate limit và stop condition.
- Business/Payments/Data/Security Owner có escalation roster.
- Incident template phân biệt technical restored, business recovered và follow-up ongoing.

### Câu hỏi postmortem

1. Process hồi phục lúc nào và business journey hồi phục lúc nào?
2. Vì sao health checks không phát hiện lỗi nghiệp vụ?
3. Có transaction nào pending/unknown/partial/duplicate?
4. Source of truth và business invariants có được định nghĩa rõ?
5. Async queue/webhook/cron/backfill có được bao phủ?
6. Retry/idempotency/dedup có hoạt động theo contract?
7. Synthetic probe có side effect hoặc thiếu coverage?
8. Cohort/tenant/client nào còn lỗi sau aggregate recovery?
9. Ai có quyền xác nhận business recovery và DoD?
10. Tồn đọng đã có owner/deadline/customer communication?
11. Runbook có tránh replay/purge/bulk repair mù?
12. Corrective actions có phép kiểm thử lại?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Health endpoint xanh nhưng payment pending. | Payment reconciliation dashboard và DoD. | Game Day timeout sau provider capture. |
| Retry tạo duplicate order. | Idempotency key và state query trước retry. | Replay cùng logical request nhiều lần. |
| Queue depth giảm do DLQ tăng. | Alert oldest age/DLQ/final business outcome. | Inject poison message. |
| Tenant vẫn 403 sau recovery. | Cohort-based authorization synthetic tests. | Test positive/negative roles theo tenant. |
| Cron window bị bỏ lỡ. | Watermark/missed-run detection và backfill runbook. | Skip scheduled execution. |
| Business owner không tham gia closure. | RACI/DoD và escalation roster. | Tabletop closure approval. |
| Reconciliation bulk update thiếu audit. | Approved repair workflow, dry-run và audit. | Simulate partial/mismatch records. |
| Comms nói recovered quá sớm. | Template tách technical/business state. | Review incident communication exercise. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép kiểm thử lại. Không đổ lỗi cho người trực vì đã tin dashboard xanh; hãy cải thiện observability, state model, idempotency, reconciliation và quyền xác nhận recovery.

## Ghi nhớ

**Tiến trình chạy trở lại không đồng nghĩa nghiệp vụ đã phục hồi.** Xác minh theo nhiều lớp: runtime, service, user journey, data integrity và side effects. Chọn hành trình trọng yếu, xác định source of truth, state machine và invariants; kiểm tra payment/order/inventory/auth, queue/webhook/cron, pending/unknown/partial/duplicate và cohort bị ảnh hưởng. Dùng synthetic probes an toàn nhưng kết hợp với production metrics, audit và reconciliation. Không retry, replay, purge backlog hoặc sửa dữ liệu mù khi chưa xác định side effect và approval. **Business recovery chỉ đủ khi người dùng hoàn thành công việc đúng, dữ liệu/trạng thái nhất quán, backlog và giao dịch tồn có outcome hoặc owner, SLO/KPI đạt và stakeholder được cập nhật.** Postmortem không đổ lỗi chuyển bài học thành business DoD, idempotency, reconciliation, journey observability và runbook tốt hơn.
