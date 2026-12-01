# Chọn gọi API, webhook, sự kiện hoặc đối soát định kỳ theo bài toán

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) kết nối developer với service catalog, source control, CI/CD, cloud provider, Kubernetes, secret manager, registry và các hệ thống vận hành. Mỗi tích hợp cần trao đổi thông tin hoặc yêu cầu một hành động. Cách trao đổi ảnh hưởng trực tiếp đến độ trễ, độ tin cậy, khả năng phục hồi, chi phí vận hành và trải nghiệm self-service.

Không có một cơ chế tích hợp phù hợp cho mọi tình huống. Gọi API phù hợp khi caller cần phản hồi cho một yêu cầu cụ thể hoặc cần đọc dữ liệu ngay. Webhook phù hợp khi một hệ thống muốn thông báo cho hệ thống khác rằng một việc đã xảy ra. Event phù hợp khi nhiều consumer cần nhận một sự kiện nghiệp vụ hoặc trạng thái mà không phụ thuộc trực tiếp vào producer. Đối soát định kỳ (polling/reconciliation) phù hợp khi provider không phát sự kiện đáng tin cậy, khi cần phát hiện thay đổi bị bỏ lỡ hoặc khi cần kiểm tra lại trạng thái thực tế.

Một IDP thực tế thường kết hợp các cơ chế: gọi API để khởi tạo operation, nhận webhook để cập nhật nhanh, phát event nội bộ cho các consumer và chạy reconciliation để sửa trạng thái bị lệch. Quyết định đúng bắt đầu từ câu hỏi nghiệp vụ: ai cần biết điều gì, vào thời điểm nào, cần phản hồi ngay hay chỉ cần hội tụ về trạng thái đúng, và hệ thống nào có thẩm quyền cho dữ liệu đó.

## Bốn cơ chế trao đổi chính

### Gọi API trực tiếp

API request/response cho phép một thành phần gọi endpoint của thành phần khác và nhận phản hồi. Đây là lựa chọn tự nhiên khi caller cần kết quả của một thao tác hoặc truy vấn để tiếp tục một luồng tương tác.

Ví dụ trong IDP:

- Portal gọi API control plane để lấy service catalog.
- Control plane gọi source control API để tạo repository.
- Adapter gọi cloud API để tạo database hoặc bucket.
- IDP gọi CI/CD API để trigger pipeline và nhận run ID.
- Portal gọi API để lấy trạng thái operation hoặc deployment.

API thường phù hợp với:

- Đọc dữ liệu cần hiển thị ngay.
- Validate request và trả lỗi đồng bộ.
- Tạo operation và trả operation ID.
- Thao tác có thời gian phản hồi ngắn, giới hạn và dự đoán được.
- Những hành động cần caller biết provider đã chấp nhận hay từ chối.

API không đồng nghĩa thao tác phía sau đã hoàn tất. Với provisioning, build hoặc deployment, endpoint nên trả 202 Accepted cùng operation ID khi công việc chạy bất đồng bộ. Caller truy vấn trạng thái hoặc nhận callback/event sau đó. Không nên giữ HTTP connection mở trong nhiều phút chỉ để chờ một job dài.

### Webhook

Webhook là HTTP callback do hệ thống phát sự kiện gọi đến endpoint đã đăng ký. Thay vì consumer liên tục hỏi “đã có gì mới chưa?”, producer gửi thông báo khi một sự kiện xảy ra.

Ví dụ:

- Source control gửi webhook khi có push hoặc pull request.
- CI/CD gửi callback khi pipeline hoàn tất.
- Cloud provider gửi notification khi resource state thay đổi.
- Certificate service thông báo certificate sắp hết hạn hoặc renew thất bại.
- Ticketing system gửi callback khi approval được chấp thuận.

Webhook phù hợp khi:

- Producer hỗ trợ push notification.
- Consumer cần cập nhật nhanh.
- Sự kiện có thể được xác định và xử lý độc lập.
- Consumer có endpoint nhận dữ liệu ổn định, được bảo vệ và có khả năng chịu retry.

Webhook thường là một cách vận chuyển sự kiện qua HTTP, không phải một bảo đảm rằng consumer sẽ nhận đúng một lần. Producer có thể gửi lại khi timeout, consumer có thể nhận trùng, sự kiện có thể đến sai thứ tự hoặc endpoint có thể tạm thời không truy cập được. Vì vậy, webhook receiver cần xác thực, deduplicate, lưu bền vững trước khi trả success và xử lý bất đồng bộ.

### Event-driven messaging

Event là bản ghi bất biến mô tả một điều đã xảy ra, được gửi qua broker hoặc event bus đến một hay nhiều consumer. Producer không cần biết từng consumer đang chạy ở đâu; consumer đăng ký topic, stream hoặc subscription phù hợp.

Ví dụ:

- ServiceCreated được gửi đến catalog indexer, policy evaluator và onboarding notifier.
- RepositoryProvisioned được gửi đến CI configurator và service page updater.
- PipelineCompleted được gửi đến release tracker, metrics aggregator và deployment coordinator.
- SecretRotated được gửi đến các consumer cần cập nhật reference hoặc xác minh rollout.

Event-driven phù hợp khi:

- Một sự kiện có nhiều consumer độc lập.
- Producer và consumer cần giảm phụ thuộc thời gian chạy trực tiếp.
- Consumer có thể xử lý bất đồng bộ và cần retry riêng.
- Lưu trữ/stream event giúp replay, audit hoặc xây projection.
- Luồng nghiệp vụ có nhiều bước và cần tách trách nhiệm.

Event bus tăng khả năng mở rộng nhưng thêm các thành phần cần vận hành: broker, schema registry, consumer group, partition, retention, dead-letter queue và observability. Không nên đưa message broker vào chỉ vì muốn tách hai service; cần có nhu cầu thực sự về fan-out, buffering, replay hoặc xử lý bất đồng bộ.

### Đối soát định kỳ (polling/reconciliation)

Polling là việc consumer định kỳ gọi API hoặc truy vấn nguồn dữ liệu để xem trạng thái đã thay đổi chưa. Reconciliation là quá trình so sánh trạng thái mong muốn với trạng thái thực tế rồi xử lý sai lệch.

Ví dụ:

- IDP định kỳ truy vấn CI/CD để tìm run đã kết thúc nhưng webhook bị mất.
- Controller kiểm tra cloud resource có tồn tại đúng cấu hình catalog hay không.
- Certificate monitor kiểm tra expiry và trạng thái renew.
- Integration worker đối chiếu repository được ghi trong catalog với source control.
- Kubernetes controller liên tục quan sát desired state và actual state.

Polling phù hợp khi:

- Provider không có webhook/event.
- API có giới hạn hoặc sự kiện không đủ tin cậy.
- Cần phát hiện drift hoặc thay đổi bị bỏ lỡ.
- Độ trễ vài phút hoặc vài giờ được chấp nhận.
- Cần kiểm tra lại nguồn có thẩm quyền thay vì tin trạng thái đã cache.

Polling có thể gây tải và độ trễ nếu chu kỳ không hợp lý. Reconciliation cần idempotent, có backoff, rate limit, cursor và phạm vi kiểm tra rõ. Không nên quét toàn bộ organization mỗi vài giây khi chỉ cần theo dõi một số resource đang có operation.

## So sánh để chọn cơ chế

| Tiêu chí | API request/response | Webhook | Event bus | Polling/reconciliation |
| --- | --- | --- | --- | --- |
| Hướng khởi tạo | Caller gọi provider | Producer gọi consumer | Producer publish, consumer subscribe | Consumer chủ động hỏi nguồn |
| Tính chất | Request hoặc command/query | Notification/callback | Event bất đồng bộ | Đọc trạng thái theo chu kỳ |
| Độ trễ thường gặp | Thấp theo thời gian request | Thấp nếu endpoint sẵn sàng | Thấp đến trung bình tùy broker/consumer | Phụ thuộc chu kỳ |
| Coupling | Caller biết endpoint và contract | Producer biết callback URL/contract | Producer biết schema/topic, không cần biết consumer | Consumer phụ thuộc API/read model |
| Fan-out | Caller tự gọi nhiều nơi | Producer cần nhiều subscription/callback | Tự nhiên qua nhiều consumer | Mỗi consumer tự poll |
| Retry | Caller/provider client | Producer và receiver | Broker/consumer | Lần poll sau hoặc retry có backoff |
| Duplicate | Có thể khi client retry | Thường phải dự kiến | Có thể theo delivery semantics | Cùng trạng thái có thể được đọc nhiều lần |
| Replay | Không tự nhiên | Thường hạn chế | Có thể theo retention/offset | Đọc lại trạng thái hiện tại, không phải lịch sử đầy đủ |
| Nguồn dữ liệu | Response của provider | Payload do producer gửi | Event payload | Query nguồn có thẩm quyền |
| Phù hợp nhất | Yêu cầu cụ thể và đọc ngay | Thông báo thay đổi đến một receiver | Phát sự kiện cho nhiều consumer | Phát hiện drift và sửa sai lệch |

Các thuộc tính trong bảng là xu hướng, không phải cam kết của mọi nhà cung cấp. API có thể bất đồng bộ; webhook có thể được broker trung gian; event bus có thể cung cấp delivery semantics khác nhau; polling có thể chạy rất thường xuyên. Cần kiểm tra contract thực tế của provider.

## Bắt đầu từ yêu cầu nghiệp vụ

Trước khi chọn công nghệ, hãy trả lời:

1. **Ai khởi tạo?** Developer, IDP, provider hay một controller?
2. **Điều gì được trao đổi?** Query, command, notification, event hay trạng thái thực tế?
3. **Ai cần nhận?** Một caller, một receiver hay nhiều consumer?
4. **Khi nào cần biết?** Ngay trong UI, vài giây, vài phút hay theo lịch?
5. **Cần kết quả gì?** Provider đã nhận request, thao tác đã hoàn tất hay trạng thái đã hội tụ?
6. **Nguồn nào có thẩm quyền?** API provider, event producer, catalog hay runtime controller?
7. **Nếu mất thông điệp thì sao?** Có retry, replay, polling hoặc reconciliation không?
8. **Có thể xử lý trùng không?** Operation có idempotency key và event có event ID không?
9. **Dữ liệu nhạy cảm nào đi qua?** Token, payload, personal data, resource metadata?
10. **Ai vận hành?** Owner của endpoint, broker, adapter và consumer là ai?

Một câu hỏi quan trọng là caller cần biết “đã nhận lệnh” hay “đã hoàn thành”. API có thể trả lời điều đầu tiên nhanh chóng; webhook/event thường thông báo điều thứ hai; reconciliation xác minh kết quả cuối cùng. Nếu trộn các trạng thái này, portal có thể báo provision thành công ngay khi provider chỉ mới nhận request.

## Ma trận quyết định theo tình huống IDP

| Tình huống | Cơ chế khởi đầu | Cơ chế bổ trợ | Lý do |
| --- | --- | --- | --- |
| Developer tìm service trong catalog | API query | Cache/invalidation event | Cần phản hồi nhanh, dữ liệu đọc có thể cache |
| Tạo repository mới | API command | Webhook/event khi repository sẵn sàng; reconcile | Caller cần operation ID, provisioning có thể lâu |
| Source control báo pull request | Webhook | Polling/reconcile run status | Producer chủ động báo thay đổi |
| Trigger CI pipeline | API command | Webhook kết quả và polling dự phòng | Cần xác nhận lệnh được nhận, sau đó theo dõi bất đồng bộ |
| Nhiều consumer cần biết service mới | Event bus | Replay/reconciliation | Fan-out và consumer độc lập |
| Cloud resource thay đổi ngoài IDP | Webhook/event nếu có | Periodic reconciliation | Phát hiện drift và cập nhật catalog |
| Certificate sắp hết hạn | Scheduled poll hoặc provider event | Event nội bộ cho owner/renewal workflow | Cần phát hiện theo thời gian và xử lý theo owner |
| Đồng bộ trạng thái deployment | Webhook/event | Query controller để xác minh | Event cập nhật nhanh, controller giữ actual state |
| Provider không có callback | Polling | Backoff và cursor | Chỉ còn API đọc trạng thái |
| Phát hiện resource mồ côi | Reconciliation scan | Event khi resource được tạo/xóa | Cần đối chiếu inventory và ownership |

Đừng chọn event bus chỉ vì một workflow có nhiều bước. Nếu một operation chỉ cần IDP gọi một API rồi chờ kết quả, API + webhook có thể đơn giản hơn. Ngược lại, nếu nhiều consumer cần cùng một sự kiện và mỗi consumer có nhịp xử lý riêng, event bus giúp tránh việc producer phải gọi từng hệ thống.

## Kết hợp API, webhook, event và reconciliation

Một kiến trúc đáng tin cậy thường dùng nhiều cơ chế cho những mục đích khác nhau:

~~~mermaid
flowchart LR
    D[Developer] -->|API request| I[IDP Control Plane]
    I -->|API command| P[Provider / CI / Cloud]
    P -->|Webhook callback| W[Webhook Receiver]
    W -->|Persist verified event| E[Internal Event Bus]
    E --> C[Consumers]
    C --> S[Service Catalog / Operation Store]
    R[Reconciliation Worker] -->|Read current state| P
    R -->|Repair drift / missing event| S
    S --> I
    I --> D
~~~

Ví dụ, khi developer tạo database:

1. Portal gọi API IDP.
2. IDP xác thực caller, kiểm tra policy và tạo operation.
3. Adapter gọi cloud API; provider trả resource operation ID hoặc accepted response.
4. IDP trả 202 Accepted và operation ID cho portal.
5. Provider gửi webhook khi database sẵn sàng.
6. Webhook receiver xác thực chữ ký, lưu event và trả 2xx.
7. Event bus phát DatabaseProvisioned cho catalog updater và secret configurator.
8. Reconciliation worker định kỳ đọc provider state để phát hiện event bị mất hoặc resource drift.
9. Portal hiển thị trạng thái READY sau khi trạng thái nguồn được xác minh.

API khởi tạo command; webhook giúp giảm độ trễ; event bus tách consumer; reconciliation bảo đảm hội tụ. Mỗi cơ chế có trách nhiệm riêng.

## Thiết kế API cho command và query

API cần phân biệt thao tác đọc với yêu cầu thay đổi trạng thái. Query nên trả dữ liệu hiện tại hoặc snapshot có timestamp. Command nên xác định rõ request, phạm vi và kết quả tiếp nhận.

### API đồng bộ cho thao tác ngắn

Ví dụ query:

~~~http
GET /api/services/svc-7f31/environments/staging
Authorization: Bearer <access-token>
~~~

Response:

~~~json
{
  "serviceId": "svc-7f31",
  "environment": "staging",
  "status": "READY",
  "observedAt": "2026-12-01T04:30:00Z"
}
~~~

Response nên có timestamp hoặc version để client biết dữ liệu mới đến đâu. Nếu lấy từ cache, cần thể hiện freshness hoặc ETag.

### API bất đồng bộ cho operation dài

Ví dụ tạo resource:

~~~http
POST /api/services/svc-7f31/resources
Authorization: Bearer <access-token>
Idempotency-Key: req-82d1
Content-Type: application/json
~~~

~~~json
{
  "type": "database",
  "environment": "staging",
  "profile": "standard-postgres"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/op-82d1
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-82d1",
  "status": "ACCEPTED",
  "statusUrl": "/api/operations/op-82d1"
}
~~~

202 Accepted chỉ xác nhận IDP đã tiếp nhận request. Nó không khẳng định provider đã tạo resource. Client có thể GET status URL hoặc nhận notification qua cơ chế khác.

### API cần contract rõ

- Versioning và compatibility policy.
- Authentication và authorization theo action/resource.
- Input schema, validation và error code.
- Idempotency cho command có side effect.
- Timeout, rate limit và retry guidance.
- Pagination/filter cho query.
- Correlation ID và operation ID.
- ETag/version hoặc observedAt cho dữ liệu có thể thay đổi.
- Quy tắc deprecation và migration.

Không nên trả raw provider error, secret hoặc stack trace trong API response. Dùng error code ổn định, correlation ID và thông tin an toàn để developer xử lý.

## Thiết kế webhook receiver đáng tin cậy

Webhook là endpoint nhận dữ liệu từ một producer bên ngoài. Receiver phải coi payload là input chưa được tin cậy cho đến khi xác thực và kiểm tra.

Một receiver nên:

1. Xác minh TLS và nguồn gửi.
2. Kiểm tra signature hoặc cơ chế xác thực tương đương.
3. Kiểm tra timestamp, event ID và replay window.
4. Validate schema, provider, tenant/project và resource mapping.
5. Deduplicate event.
6. Lưu event bền vững hoặc ghi vào durable queue.
7. Trả 2xx sau khi đã nhận trách nhiệm xử lý.
8. Xử lý logic nghiệp vụ bất đồng bộ.
9. Ghi metric cho delivery, invalid signature, duplicate và processing lag.

Không nên trả 2xx trước khi lưu event nếu hệ thống không có durable queue. Nếu process crash sau khi trả success nhưng trước khi lưu, producer sẽ không gửi lại và sự kiện bị mất.

Ví dụ payload:

~~~json
{
  "eventId": "evt-0192",
  "eventType": "pipeline.completed",
  "occurredAt": "2026-12-01T04:31:00Z",
  "provider": "ci-primary",
  "projectId": "project-42",
  "runId": "ci-run-991",
  "serviceId": "svc-7f31",
  "status": "SUCCEEDED"
}
~~~

Payload trên là minh họa. Signature thường được tính trên raw request body cùng timestamp hoặc metadata theo contract của provider. Không parse rồi serialize lại payload trước khi kiểm tra signature nếu điều đó làm thay đổi byte sequence được ký.

### Xác thực webhook

Các biện pháp thường gặp:

- HMAC signature với shared secret được lưu trong secret manager.
- Asymmetric signature và public key được xác minh.
- Mutual TLS khi hai bên quản lý certificate phù hợp.
- OAuth client credentials hoặc token có audience/scope giới hạn.
- IP allowlist như một lớp bổ sung, không phải bằng chứng duy nhất.

Webhook secret cần có rotation và key ID để hỗ trợ giai đoạn overlap. So sánh signature theo constant-time khi dùng HMAC. Giới hạn body size, request rate và thời gian xử lý để giảm nguy cơ DoS.

### Xử lý duplicate và sai thứ tự

Producer có thể retry cùng event nhiều lần. Receiver cần lưu event ID hoặc idempotency key với unique constraint. Nếu event trùng, trả success sau khi xác định event đã được tiếp nhận.

Sự kiện có thể đến sai thứ tự. Ví dụ PipelineCompleted đến trước PipelineStarted do retry hoặc đường truyền khác nhau. Consumer không nên ghi đè state mới bằng event cũ. Có thể dùng sequence/version của producer, event time kết hợp quy tắc transition hoặc query lại nguồn có thẩm quyền.

Không dùng timestamp đơn lẻ để sắp thứ tự nếu clock có thể lệch. Nếu provider có monotonic sequence hoặc run revision, ưu tiên trường đó.

## Thiết kế event và event bus

Event mô tả sự kiện đã xảy ra, không phải yêu cầu consumer thực hiện điều gì. DatabaseProvisioned là event; CreateDatabase là command. Đặt tên và semantics rõ giúp consumer hiểu event là fact, không phải một instruction có thể chạy lại tùy ý.

### Envelope event

Một event envelope có thể chứa:

~~~json
{
  "id": "evt-0192",
  "type": "platform.database.provisioned",
  "specVersion": "1.0",
  "source": "idp/cloud-provisioner",
  "subject": "services/svc-7f31/resources/db-01",
  "time": "2026-12-01T04:31:00Z",
  "correlationId": "op-82d1",
  "tenantId": "tenant-commerce",
  "data": {
    "serviceId": "svc-7f31",
    "environmentId": "env-staging",
    "resourceId": "db-01",
    "providerState": "AVAILABLE"
  }
}
~~~

Envelope trên chỉ là mẫu. Cần tránh đưa secret value, private key hoặc payload nhạy cảm vào event. Dùng resource reference hoặc secret reference có quyền truy cập thay vì nội dung bí mật.

### Topic, partition và consumer group

Topic nên được chia theo domain hoặc capability, không tạo topic tùy tiện cho từng service nếu số lượng service rất lớn. Partition key cần cân bằng tải và giữ ordering trong phạm vi cần thiết. Ví dụ serviceId có thể giữ thứ tự event của cùng một service trong một partition, nhưng một service quá lớn có thể tạo hot partition.

Consumer group cho phép nhiều instance của cùng một consumer chia tải. Hai consumer group khác nhau có thể nhận cùng event độc lập. Điều này phù hợp khi catalog updater và notification service đều cần xử lý ServiceCreated.

### At-least-once và idempotent consumer

Nhiều hệ thống messaging ưu tiên at-least-once delivery: event sẽ được gửi lại khi chưa xác nhận xử lý. Điều này tránh mất dữ liệu nhưng cho phép duplicate. Consumer cần idempotent:

- Lưu event ID đã xử lý hoặc dùng unique key.
- Upsert projection thay vì insert mù.
- Áp dụng transition chỉ khi version mới hơn.
- Dùng idempotency key cho side effect gọi provider.
- Ghi inbox record cùng transaction với cập nhật business state khi có thể.

Exactly-once thường chỉ áp dụng trong một phạm vi kỹ thuật cụ thể của broker/transaction và không tự bảo đảm side effect bên ngoài xảy ra đúng một lần. Khi consumer gọi cloud API, email hoặc CI/CD, vẫn cần idempotency và reconciliation.

### Transactional outbox và inbox

Nếu IDP cập nhật database rồi publish event, có thể xảy ra lỗi giữa hai thao tác: database commit thành công nhưng publish thất bại, hoặc event được gửi trước khi transaction rollback. Transactional outbox giải quyết bằng cách ghi business state và outbox record trong cùng database transaction; một publisher riêng gửi record ra broker và đánh dấu đã publish.

Inbox giúp consumer lưu event ID và xử lý event trong cùng transaction với thay đổi trạng thái cục bộ. Nếu event được gửi lại, unique constraint ngăn side effect lặp.

~~~mermaid
flowchart LR
    A[API / Operation handler] --> T[(Database transaction)]
    T --> S[Business state]
    T --> O[Outbox record]
    O --> P[Outbox publisher]
    P --> B[Event broker]
    B --> C[Consumer]
    C --> I[Inbox / dedup store]
    I --> U[Consumer state update]
~~~

Outbox không làm cho provider API trở thành transactional. Nó chỉ bảo đảm thay đổi cục bộ và ý định publish được lưu cùng nhau. Consumer vẫn cần retry, idempotency và xử lý poison message.

## Đối soát định kỳ và reconciliation loop

Polling đơn giản hỏi provider theo chu kỳ. Reconciliation có thêm mục tiêu hội tụ: so sánh desired state và actual state, sau đó thực hiện hành động để đưa hệ thống về trạng thái mong muốn.

Trong IDP:

- Desired state có thể nằm trong service catalog hoặc resource specification.
- Actual state đến từ cloud provider, Kubernetes, CI/CD hoặc registry.
- Reconciler đọc hai phía, tính diff và quyết định hành động.
- Sau mutation, reconciler đọc lại actual state để xác nhận kết quả.

~~~mermaid
flowchart TD
    A[Load desired state] --> B[Read actual state]
    B --> C{States match?}
    C -->|Yes| D[Record observed version]
    C -->|No| E[Evaluate policy and ownership]
    E --> F{Action allowed?}
    F -->|No| G[Report drift / require approval]
    F -->|Yes| H[Apply bounded correction]
    H --> B
    D --> I[Wait until next trigger or interval]
    G --> I
    I --> A
~~~

Reconciler cần:

- Idempotent action.
- Scope rõ theo service, environment và resource owner.
- Backoff có jitter khi provider lỗi.
- Rate limit và concurrency limit.
- Checkpoint/cursor để xử lý tập dữ liệu lớn.
- Ngưỡng drift và policy cho auto-remediation.
- Audit cho mọi mutation.
- Timeout và giới hạn số lần sửa liên tục.
- Cách xử lý resource không còn owner hoặc có lifecycle deleting.

Không tự động xóa resource chỉ vì nó không xuất hiện trong catalog. Có thể catalog chưa đồng bộ, provider API bị giới hạn hoặc resource được dùng chung. Cleanup cần xác minh ownership, dependency, retention và approval theo policy.

### Chu kỳ polling và adaptive backoff

Chu kỳ polling cần dựa trên:

- Độ trễ tối đa nghiệp vụ chấp nhận.
- Rate limit của provider.
- Số lượng resource/run đang theo dõi.
- Mức độ thay đổi dự kiến.
- Chi phí query và dữ liệu trả về.
- Trạng thái operation.

Có thể poll nhanh trong thời gian đầu sau khi trigger, rồi giãn dần:

| Tuổi operation | Chu kỳ ví dụ | Mục đích |
| --- | --- | --- |
| 0-30 giây | 3-5 giây | Phát hiện provider nhận và bắt đầu xử lý |
| 30 giây-5 phút | 10-20 giây | Theo dõi tiến trình thông thường |
| 5-30 phút | 30-60 giây | Giảm tải khi công việc kéo dài |
| Sau timeout kỳ vọng | 2-5 phút hoặc theo policy | Chờ hoàn tất, mở cảnh báo khi quá hạn |

Đây là lịch minh họa, phải điều chỉnh theo API limit và SLA. Nếu provider hỗ trợ Retry-After, cursor hoặc long polling, hãy tôn trọng contract đó. Dùng jitter để tránh mọi worker cùng poll vào một thời điểm.

### Polling gia tăng và đồng bộ có checkpoint

Khi provider hỗ trợ cursor, change token hoặc bộ lọc updated-since, hãy dùng chúng để chỉ lấy thay đổi kể từ lần đồng bộ trước. Mỗi lần chạy cần lưu checkpoint sau khi đã xử lý bền vững toàn bộ trang dữ liệu tương ứng; không cập nhật checkpoint trước khi commit kết quả, nếu không một lỗi giữa chừng có thể làm bỏ qua thay đổi.

Một số nguyên tắc:

- Dùng pagination cursor hoặc continuation token do provider cấp; không tự suy ra cursor từ số trang nếu provider không bảo đảm thứ tự ổn định.
- Nếu dùng updated-since, giữ một khoảng overlap nhỏ để bao phủ clock skew và dữ liệu cập nhật trễ; deduplicate theo resource ID và version.
- Lưu checkpoint cùng transaction với projection đã cập nhật khi có thể.
- Xử lý tombstone hoặc deletion event để nhận biết resource đã bị xóa; danh sách hiện tại không phải lúc nào cũng cho biết vì sao một item biến mất.
- Định kỳ chạy full reconciliation để kiểm tra checkpoint, pagination hoặc event stream không bỏ sót thay đổi lâu ngày.
- Dùng ETag/If-None-Match hoặc conditional request khi provider hỗ trợ để giảm payload và tải query.
- Khi cursor hết hạn hoặc provider báo invalid token, chạy resync có kiểm soát, không tiếp tục từ checkpoint không còn hợp lệ.

Checkpoint là trạng thái vận hành quan trọng. Cần lưu provider, tenant/project, scope filter, cursor, thời điểm đồng bộ thành công và schema version; bảo vệ dữ liệu này khỏi sửa đổi tùy ý. Khi thay đổi filter hoặc mapping, có thể cần tạo checkpoint mới và chạy backfill có giới hạn.

## Nguồn có thẩm quyền và trạng thái tổng hợp

Một integration có thể lấy cùng một trạng thái từ nhiều nơi: webhook, event bus, cache, API query và catalog. Cần xác định system of record cho từng loại dữ liệu.

| Dữ liệu | Nguồn có thẩm quyền gợi ý | Vai trò của IDP |
| --- | --- | --- |
| Service owner/lifecycle | Service catalog và identity directory được chỉ định | Lưu mapping, hiển thị và kiểm tra quyền |
| Repository state | Source control provider | Hiển thị, liên kết và đồng bộ |
| Pipeline run/job | CI/CD provider | Trigger, nhận event, query và tổng hợp |
| Artifact digest | Artifact registry/build provenance | Liên kết với service và release |
| Cloud resource state | Cloud provider API | Cache/observe và reconcile |
| Kubernetes workload state | Kubernetes API/controller | Hiển thị desired/actual và rollout |
| Certificate validity | Certificate authority/secret manager hoặc certificate controller | Theo dõi expiry và trạng thái rotation |
| Approval decision | Approval/change system được tổ chức chỉ định | Điều phối và lưu reference |

Webhook/event là thông báo về thay đổi, có thể đến trễ hoặc bị mất. Nếu cần kết luận trạng thái hiện tại, query lại nguồn có thẩm quyền. IDP có thể lưu projection để truy vấn nhanh, nhưng phải giữ timestamp/version và cách làm mới projection.

Không để một event cũ ghi đè state mới hơn. Dùng version, sequence hoặc resource generation nếu provider hỗ trợ. Nếu không có version, áp dụng state transition hợp lệ và query provider khi có xung đột.

## Độ tin cậy: timeout, retry, circuit breaker và backpressure

Mỗi cơ chế đều cần xử lý lỗi:

### Timeout

Đặt timeout kết nối, timeout đọc và deadline tổng thể. Timeout không có nghĩa provider chưa thực hiện hành động. Nếu request mutation timeout, cần query operation/resource bằng idempotency key hoặc correlation ID trước khi gửi lại.

### Retry

Retry lỗi tạm thời như timeout, 429 hoặc 5xx theo policy; không retry mù lỗi validation, authorization hoặc schema. Dùng exponential backoff với jitter và giới hạn số lần. Tôn trọng Retry-After.

### Circuit breaker

Khi provider lỗi liên tục, circuit breaker tạm ngừng gọi để tránh khuếch đại sự cố. Operation có thể chờ hoặc báo degraded. Khi thử lại, dùng half-open probe giới hạn.

### Backpressure

Nếu consumer chậm, queue sẽ tăng. Cần giới hạn concurrency, pause/resume consumption, scale consumer có kiểm soát và theo dõi queue age. Không nhận vô hạn webhook/event rồi giữ trong memory.

### Dead-letter queue

Message không thể xử lý sau số lần retry quy định có thể chuyển vào dead-letter queue (DLQ). DLQ cần owner, retention, cảnh báo và quy trình replay. Không replay hàng loạt trước khi sửa nguyên nhân; consumer phải idempotent.

### Timeout và retry không tạo side effect trùng

Với command có side effect, dùng idempotency key ổn định theo request logic. Nếu client retry cùng request do mất response, server trả operation cũ. Nếu developer chủ động chạy lại sau khi operation kết thúc, đó là command mới và dùng key mới.

## Bảo mật và quản trị tích hợp

API, webhook, event bus và polling đều cần identity và authorization phù hợp.

- API: OAuth/OIDC, workload identity, mTLS hoặc credential broker; scope theo action và resource.
- Webhook: signature, timestamp, replay protection, key rotation và body-size limit.
- Event bus: ACL theo topic/consumer group, encryption, tenant isolation và schema validation.
- Polling: read-only credential nếu chỉ query; giới hạn project/account và rate.
- Mọi cơ chế: không log token, private key hoặc secret payload.
- Ghi actor, adapter, operation, resource, provider request ID và policy decision vào audit.
- Kiểm tra quyền trước mutation và trước khi xử lý event có thể kích hoạt side effect.

Không tin serviceId, tenantId hoặc environment chỉ vì các trường đó xuất hiện trong webhook/event. Xác minh resource mapping với catalog hoặc provider. Event không được phép tự nâng quyền consumer.

### Schema và contract evolution

API và event schema cần versioning có kế hoạch:

- Thêm field optional theo cách tương thích ngược.
- Không đổi nghĩa field đang tồn tại mà không tăng version hoặc migration.
- Consumer bỏ qua field không biết khi contract cho phép.
- Producer không xóa field cũ trước khi consumer migration hoàn tất.
- Có schema registry/contract test khi số consumer tăng.
- Đặt deprecation window và owner cho schema.
- Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào payload.

Event nên có eventId, type, source, time, specVersion, correlationId và resource subject phù hợp. API nên có version, idempotency và error model ổn định.

## Chọn push hay pull khi provider có cả hai

Một số provider hỗ trợ cả webhook và API query. Khi đó:

- Dùng webhook để biết thay đổi nhanh.
- Dùng API query để xác minh trạng thái hoặc làm mới chi tiết.
- Dùng polling/reconciliation với tần suất thấp để phát hiện event bị bỏ lỡ.
- Dùng event bus nội bộ để phân phối cho nhiều consumer.

Không nên để webhook payload là nguồn duy nhất cho một quyết định quan trọng như production promotion hoặc cleanup. Hãy xác minh trạng thái và policy ở nguồn có thẩm quyền trước mutation.

Nếu provider có event stream đáng tin cậy, có thể giảm polling. Tuy nhiên, vẫn cần cơ chế resync sau outage, consumer offset mất hoặc subscription bị thay đổi. Nếu provider có webhook retry nhưng không có lịch sử replay, reconciliation càng quan trọng.

## Ví dụ end-to-end: tạo service mới từ Golden Path

Developer chọn template “Standard Container Service” trong IDP và nhập tên order-api, team team-commerce cùng environment development.

1. Portal gọi API POST /services với idempotency key.
2. Control plane xác thực developer, kiểm tra owner, naming policy và quota.
3. Operation op-82d1 được tạo và trả 202 Accepted.
4. Source control adapter gọi API tạo repository từ template.
5. Provider trả repository ID; IDP lưu mapping và phát event RepositoryRequested.
6. Source control gửi webhook khi repository sẵn sàng hoặc default branch được tạo.
7. Webhook receiver xác thực signature, deduplicate event và ghi bền vững.
8. Event bus phát RepositoryProvisioned cho CI configurator và catalog updater.
9. CI configurator gọi API tạo pipeline integration.
10. CI/CD gửi webhook khi pipeline đầu tiên hoàn tất.
11. IDP cập nhật service page; reconciler kiểm tra repository, webhook và pipeline mapping đã đúng.
12. Nếu webhook mất, polling worker query provider để tìm trạng thái mới và sửa projection.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP
    participant S as Source Control
    participant W as Webhook Receiver
    participant B as Event Bus
    participant C as CI Adapter
    participant R as Reconciler
    D->>I: Create order-api
    I->>I: Authorize + validate + create operation
    I-->>D: 202 Accepted, op-82d1
    I->>S: Create repository via API
    S-->>I: Repository request accepted
    S->>W: Repository ready webhook
    W->>W: Verify + deduplicate + persist
    W-->>S: 2xx
    W->>B: RepositoryProvisioned
    B->>C: Configure pipeline
    C->>S: Configure integration
    R->>S: Reconcile repository state
    R->>I: Repair mapping if needed
    I-->>D: Service ready with links
~~~

Ở đây API tạo request, webhook báo kết quả, event bus thông báo cho consumer độc lập và reconciler bảo đảm trạng thái cuối cùng. Portal không cần chờ một HTTP connection mở trong suốt quá trình tạo repository và cấu hình pipeline.

## Ví dụ: CI/CD và deployment

Khi developer chọn deploy staging:

- IDP gọi CI/CD API để trigger pipeline với commit SHA và parameters đã được allowlist.
- CI/CD trả run ID, status QUEUED và URL.
- IDP ghi operation-to-run mapping.
- CI/CD webhook gửi pipeline.completed.
- Receiver xác thực và publish event nội bộ.
- Release tracker cập nhật artifact digest.
- Deployment controller/GitOps tiếp tục reconcile desired state.
- IDP query controller để xác nhận rollout HEALTHY.
- Polling dự phòng sửa trạng thái nếu webhook bị mất.

CI success không đồng nghĩa deployment healthy. Mỗi trạng thái phải đến từ nguồn có thẩm quyền tương ứng. Nếu pipeline event báo success nhưng artifact registry không có digest, hoặc deployment controller báo degraded, IDP cần thể hiện các bước riêng.

## Ví dụ: certificate expiry và renewal

Certificate controller hoặc provider có thể gửi webhook khi certificate sắp hết hạn. Event bus phân phối cho service catalog, owner notification và renewal workflow. Một scheduled reconciler vẫn quét expiry theo lịch để phát hiện event bị bỏ lỡ hoặc certificate được tạo ngoài IDP.

Khi bắt đầu renewal, IDP gọi API secret/certificate manager để tạo request. Provider xử lý bất đồng bộ và gửi callback khi certificate mới sẵn sàng. Adapter cập nhật certificate reference; consumer cập nhật workload rollout và xác minh TLS handshake. Reconciler kiểm tra certificate đang được workload sử dụng, không chỉ trạng thái certificate mới đã phát hành.

Private key không được đưa vào event, webhook hoặc log. Event chỉ chứa certificate ID, version, expiry, issuer/fingerprint nếu được phép và operation reference.

## Đo chất lượng tích hợp

Đội platform cần đo cả tốc độ, độ tin cậy và khả năng hội tụ:

| Chỉ số | Ý nghĩa |
| --- | --- |
| API success/error rate | Tỷ lệ request thành công, phân loại theo provider và error code |
| API latency P50/P95/P99 | Thời gian phản hồi và thời gian tiếp nhận command |
| Async operation completion time | Thời gian từ accepted đến terminal state |
| Webhook delivery latency | Thời gian từ event occurrence đến receiver |
| Webhook verification failure | Số signature/authentication failure |
| Duplicate event rate | Tỷ lệ event bị gửi trùng |
| Event consumer lag | Độ trễ consumer so với stream/broker |
| DLQ depth and age | Số message và tuổi message chưa xử lý |
| Polling request volume | Tải query lên provider |
| Reconciliation drift count | Số resource/state không khớp desired state |
| Reconciliation convergence time | Thời gian từ drift đến khi trạng thái hội tụ |
| Missed-event recovery rate | Tỷ lệ thay đổi được phát hiện qua reconciliation |
| Idempotency conflict rate | Tỷ lệ request trùng được nhận diện đúng |
| Schema validation failure | Tỷ lệ payload không tương thích contract |

Phân đoạn theo provider, adapter, operation type, environment và tenant. Một P95 tốt có thể che giấu một consumer group bị kẹt hoặc một tenant bị rate limit. Cần theo dõi queue age, DLQ và drift để biết integration có thực sự hoàn tất công việc.

## Các lỗi thiết kế thường gặp

- **Dùng API đồng bộ cho job dài:** giữ connection quá lâu và dễ timeout.
- **Coi 202 Accepted là success cuối:** provider mới tiếp nhận request, resource có thể chưa sẵn sàng.
- **Webhook không xác thực:** payload giả có thể kích hoạt thay đổi trạng thái hoặc mutation.
- **Trả success trước khi persist event:** process crash có thể làm mất event vĩnh viễn.
- **Không deduplicate:** producer retry tạo side effect hoặc notification trùng.
- **Không xử lý sai thứ tự:** event cũ ghi đè trạng thái mới.
- **Dùng event cho mọi thao tác:** tăng độ phức tạp broker và schema khi API đơn giản đã đủ.
- **Không có reconciliation:** webhook bị mất khiến trạng thái IDP sai vô thời hạn.
- **Polling quá dày:** vượt rate limit và làm tăng tải provider.
- **Retry không idempotent:** timeout tạo resource hoặc pipeline run trùng.
- **Exactly-once assumption:** tin broker bảo đảm side effect bên ngoài chỉ chạy một lần.
- **Không có DLQ owner:** message lỗi bị bỏ quên.
- **Không có schema evolution:** producer đổi payload làm consumer ngừng xử lý.
- **Tin payload tenant/service ID:** webhook hoặc event bị dùng để truy cập chéo phạm vi.
- **Không đo convergence:** UI có thể giữ trạng thái cũ dù API và event vẫn hoạt động.

## Lộ trình triển khai

1. **Inventory integration:** liệt kê producer, consumer, API, webhook, event, polling, owner và nguồn có thẩm quyền.
2. **Phân loại tương tác:** query, command, notification, domain event hay reconciliation.
3. **Đặt yêu cầu latency và consistency:** xác định thời gian phản hồi, độ trễ cập nhật và trạng thái terminal.
4. **Chuẩn hóa contract:** API schema, webhook envelope, event schema, error code và version.
5. **Xây operation model:** operation ID, idempotency key, correlation ID và trạng thái bất đồng bộ.
6. **Bảo vệ endpoint và channel:** authentication, signature, ACL, tenant scope và secret handling.
7. **Bổ sung durable delivery:** inbox/outbox, retry, deduplication và DLQ khi cần.
8. **Xây reconciliation:** query nguồn có thẩm quyền, cursor, backoff và drift policy.
9. **Pilot theo domain:** bắt đầu với repository provisioning hoặc CI pipeline integration.
10. **Kiểm thử failure mode:** timeout sau mutation, webhook duplicate, event out-of-order, broker outage, rate limit và missed event.
11. **Đo hiệu quả:** latency, completion, consumer lag, polling volume và convergence.
12. **Mở rộng theo nhu cầu:** chỉ thêm event bus hoặc polling worker khi fan-out, replay hoặc drift detection mang lại lợi ích cụ thể.

## Checklist chọn cơ chế tích hợp

1. Tương tác là query, command, notification, event hay yêu cầu hội tụ trạng thái?
2. Caller cần phản hồi ngay hay chỉ cần operation ID?
3. Provider có API đồng bộ/bất đồng bộ và contract rõ không?
4. Provider có webhook/event đáng tin cậy, retry và signature không?
5. Có bao nhiêu consumer cần nhận cùng một sự kiện?
6. Có cần replay hoặc lưu lịch sử sự kiện không?
7. Nếu webhook/event bị mất, cách phát hiện và khôi phục là gì?
8. Polling cadence có phù hợp latency mục tiêu và rate limit không?
9. Có xác định system of record cho từng trạng thái không?
10. Command có idempotency key và consumer có deduplication không?
11. Có xử lý duplicate, out-of-order, late event và schema evolution không?
12. Có timeout, backoff, jitter, circuit breaker và backpressure không?
13. Có inbox/outbox hoặc durable queue khi cần đảm bảo giao nhận không?
14. Có DLQ, owner và quy trình replay không?
15. API/webhook/event có identity, authorization và tenant isolation phù hợp không?
16. Payload có tránh secret và dữ liệu cá nhân không cần thiết không?
17. Reconciliation có scope, audit và policy cho auto-remediation không?
18. Có metric cho latency, lag, drift, duplicate, DLQ và convergence không?

## Kết luận

Chọn gọi API, webhook, sự kiện hoặc đối soát định kỳ theo bản chất của tương tác. API phù hợp để query hoặc khởi tạo command; webhook báo thay đổi từ producer; event bus phân phối sự kiện cho nhiều consumer; polling và reconciliation phát hiện thay đổi bị bỏ lỡ, kiểm tra actual state và sửa drift. Một IDP có thể kết hợp cả bốn: API nhận request, webhook cập nhật nhanh, event bus điều phối consumer và reconciler xác minh kết quả cuối cùng.

Độ tin cậy đến từ contract rõ, system of record, xác thực nguồn gửi, idempotency, deduplication, retry có backoff, xử lý sai thứ tự, durable delivery và reconciliation. Khi chọn cơ chế dựa trên yêu cầu latency, fan-out, replay, consistency và khả năng vận hành, IDP có thể tích hợp các hệ thống khác nhau mà vẫn giữ trạng thái service và operation nhất quán, có thể truy vết và phục hồi.
