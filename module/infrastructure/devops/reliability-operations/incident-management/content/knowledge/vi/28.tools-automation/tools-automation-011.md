# Kiểm thử tích hợp, lỗi truyền sự kiện và khả năng hoạt động dự phòng

02:18 UTC. Monitoring phát hiện tỷ lệ lỗi của một API quan trọng tăng cao. Alerting service tạo incident event và gửi tới automation workflow để mở incident record, gọi on-call, tạo bridge, đăng thông báo vào kênh chỉ huy và khởi tạo các task điều tra. Dashboard cho thấy alert đã được phát, nhưng incident record không xuất hiện. On-call nhận hai cuộc gọi cho cùng một incident. Một workflow retry tạo thêm bản ghi trùng; một webhook cũ vẫn gửi thông báo tới kênh đã đóng. Nhóm ứng phó phải xử lý cả sự cố dịch vụ lẫn sự cố của chuỗi công cụ tự động hóa.

Từng thành phần có thể báo trạng thái “healthy” nhưng luồng tích hợp end-to-end vẫn thất bại. Producer đã gửi event nhưng chưa chắc broker đã lưu bền vững. Broker đã nhận message nhưng consumer có thể chưa xử lý. Consumer trả HTTP 200 có thể chỉ xác nhận đã nhận request, không chứng minh action hoàn tất. Workflow có thể tạo incident nhưng thất bại khi gọi paging provider. Retry có thể giúp khôi phục một lần timeout, nhưng cũng có thể tạo duplicate action nếu hệ thống đích không hỗ trợ idempotency. Khi automation không hoạt động, người trực cần biết chức năng nào còn tin cậy, cách chuyển sang quy trình dự phòng và cách đối soát khi hệ thống phục hồi.

**Kiểm thử tích hợp phải xác nhận toàn bộ đường đi của sự kiện, hợp đồng giữa các thành phần, kết quả nghiệp vụ và hành vi khi một dependency lỗi.** Một integration test tốt không chỉ kiểm tra hai API có gọi được nhau. Nó chứng minh event không bị mất hoặc xử lý sai ngoài giới hạn chấp nhận, retry không tạo side effect lặp, quyền và dữ liệu được bảo vệ, lỗi được quan sát, và con người vẫn có thể điều phối sự cố khi automation bị suy giảm.

Bài học thuộc chương **Công cụ và tự động hóa** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào kiểm thử tích hợp, độ tin cậy của event flow và khả năng chuyển sang chế độ dự phòng khi một mắt xích của hệ thống ứng phó không hoạt động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả event flow end-to-end của công cụ incident response và xác định owner cho từng boundary.
2. Phân biệt event được tạo, gửi, nhận, xử lý và hoàn tất action.
3. Thiết kế event contract có schema, version, identity, timestamp, correlation ID và semantics rõ.
4. Đánh giá delivery semantics, duplicate, out-of-order, delay, loss và poison message.
5. Thiết kế retry, backoff, idempotency, deduplication, ordering và dead-letter handling.
6. Kiểm tra schema compatibility và thay đổi producer/consumer an toàn.
7. Dùng timeout, circuit breaker, bulkhead, backpressure và rate limiting để ngăn lỗi lan truyền.
8. Bảo vệ event pipeline bằng authentication, authorization, replay protection và data minimization.
9. Thiết lập telemetry để theo dõi event xuyên suốt nhiều service/provider.
10. Xây dựng test strategy gồm unit, contract, integration, end-to-end, resilience và recovery tests.
11. Thực hiện fault injection có kiểm soát, không gây side effect lên production ngoài phạm vi được duyệt.
12. Thiết kế fallback/manual operation khi automation hoặc integration provider bị lỗi.
13. Đối soát trạng thái, event và action sau khi hệ thống phục hồi.
14. Viết test matrix, runbook, acceptance criteria và metrics để duy trì khả năng hoạt động dự phòng.

## 2. Event-driven incident response gồm những thành phần nào?

### 2.1. Một luồng điển hình

Một chuỗi tự động hóa ứng phó có thể gồm:

1. Monitoring/alert source phát hiện symptom.
2. Alert adapter chuẩn hóa dữ liệu thành incident event.
3. Event broker hoặc integration gateway nhận và phân phối event.
4. Correlation/deduplication service xác định event thuộc incident hiện có hay cần mở incident mới.
5. Incident management system tạo hoặc cập nhật incident record.
6. Paging/on-call service liên hệ responder.
7. Collaboration integration tạo bridge hoặc thông báo vào kênh chỉ huy.
8. Workflow engine tạo task, gọi runbook automation hoặc yêu cầu approval.
9. Status/communication service cập nhật stakeholder.
10. Audit/event store ghi lại kết quả và evidence.

Mỗi bước có thể chạy trên một hệ thống, một provider hoặc một failure domain khác nhau. Kiểm thử phải xác định nơi event được tạo, nơi được xác nhận, nơi action thực sự hoàn tất và cách quan sát lỗi ở mỗi boundary.

### 2.2. Sơ đồ luồng tích hợp

~~~mermaid
flowchart LR
    A["Monitoring / Alert Source"] --> B["Event Adapter"]
    B --> C["Broker / Integration Gateway"]
    C --> D["Correlation & Deduplication"]
    D --> E["Incident Management"]
    D --> F["On-call / Paging"]
    E --> G["Collaboration / Bridge"]
    E --> H["Workflow / Task Automation"]
    H --> I["Approved Action / Human Approval"]
    E --> J["Audit & Event Store"]
    F --> J
    G --> J
    H --> J
    C --> K["Dead-letter / Quarantine"]
    K --> L["Operator Review"]
~~~

Sơ đồ là ví dụ khái niệm. Hệ thống thực tế có thể dùng webhook, queue, event bus, polling, scheduled job hoặc API đồng bộ. Dù kiến trúc nào, cần xác định được boundary, retry owner, record of truth và đường fallback.

### 2.3. Phân biệt trạng thái ở mỗi boundary

| Trạng thái | Điều đã được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- |
| CREATED | Producer tạo event | Event đã rời producer |
| PUBLISHED/SENT | Producer gửi request hoặc publish | Broker/receiver đã lưu bền vững |
| ACCEPTED | Receiver xác nhận nhận request/message | Business action đã hoàn tất |
| ENQUEUED | Message được broker ghi nhận theo semantics cấu hình | Consumer đã xử lý |
| CONSUMED | Consumer lấy message | Action thành công |
| PROCESSED | Consumer thực hiện logic và ghi kết quả | Downstream side effect đã được xác minh |
| COMPLETED/VERIFIED | Kết quả đạt acceptance criteria và được xác nhận | Mọi hệ thống phụ thuộc khác đã đồng bộ |

Không dùng một HTTP 200 hoặc trạng thái “green” để khẳng định toàn bộ incident workflow thành công. Event pipeline phải ghi nhận các trạng thái theo boundary và có cách đối chiếu.

## 3. Xác định event contract và ownership

### 3.1. Hợp đồng sự kiện tối thiểu

Một event contract cần xác định:

- Event type/name và mục đích.
- Schema và version.
- Event ID duy nhất.
- Source/producer và owner.
- Subject/entity liên quan.
- Incident/service/environment scope.
- Event time và received/processed time.
- Correlation ID và causation/parent reference.
- Severity/priority theo taxonomy thống nhất.
- Payload fields, units, allowed values và optionality.
- Data classification và retention.
- Delivery/ordering expectations.
- Retry, deduplication và idempotency key.
- Authentication/authorization requirements.
- Consumer ownership và compatibility policy.

Không đưa password, API token, session secret hoặc dữ liệu cá nhân không cần thiết vào payload. Khi cần tham chiếu dữ liệu nhạy cảm, dùng reference được bảo vệ với access policy phù hợp.

### 3.2. Event envelope mẫu

~~~json
{
  "event_id": "evt-example-000184",
  "event_type": "incident.alert.triggered",
  "schema_version": "2.1",
  "source": "monitoring-adapter",
  "subject": "service.checkout",
  "occurred_at": "2026-12-01T02:18:00Z",
  "published_at": "2026-12-01T02:18:02Z",
  "correlation_id": "corr-example-incident-17",
  "causation_id": "alert-example-091",
  "environment": "production",
  "service": "checkout",
  "severity": "major",
  "deduplication_key": "checkout:region-a:api-error-rate",
  "data_classification": "internal",
  "payload": {
    "signal": "http_5xx_rate",
    "value": 0.14,
    "unit": "ratio",
    "window_seconds": 300,
    "region": "region-a"
  }
}
~~~

Các ID và dữ liệu là giả định. Contract thật cần quy định format, nguồn cấp ID, clock assumptions, unit, precision, allowed values và xử lý trường không hợp lệ.

### 3.3. Event time và processing time

Phân biệt:
- **Occurred/event time:** thời điểm sự kiện xảy ra ở nguồn.
- **Published time:** thời điểm producer phát đi.
- **Received time:** thời điểm receiver/broker nhận.
- **Processed time:** thời điểm consumer xử lý.
- **Completed time:** thời điểm action hoặc workflow đạt trạng thái hoàn tất.

Nếu chỉ lưu một timestamp, nhóm khó xác định event bị trễ ở producer, network, broker, consumer hay downstream. Đồng bộ thời gian cần đủ tốt cho mục đích điều tra; lưu timezone hoặc dùng UTC nhất quán.

### 3.4. Ownership theo boundary

| Thành phần | Owner cần xác định | Trách nhiệm |
| --- | --- | --- |
| Event producer | Service/monitoring owner | Schema, event ID, publish result, local retry |
| Adapter/gateway | Integration owner | Validation, mapping, auth, throttling |
| Broker/transport | Platform owner/provider | Durability, partitioning, retention, delivery |
| Consumer | Workflow/service owner | Idempotency, processing, ACK, error handling |
| Incident system | Incident tooling owner | Correlation, state transition, audit |
| Paging/collaboration provider | Tool/vendor owner | Contact path, delivery status, fallback |
| Event/audit store | Data/platform owner | Retention, integrity, access and queryability |
| Incident Commander | Incident authority | Operational decision, fallback and priorities |

Một event có thể đi qua nhiều owner. Cần chỉ rõ ai chịu trách nhiệm khi publish thành công nhưng consumer không tạo action.

## 4. Delivery semantics: không nhầm gửi thành xử lý đúng

### 4.1. Các kiểu delivery phổ biến

- **At-most-once:** message có thể bị mất nhưng không được giao lặp theo thiết kế. Phù hợp một số tín hiệu có thể tái tạo, không phù hợp nếu mất event làm bỏ sót action quan trọng.
- **At-least-once:** message được retry cho tới khi đạt điều kiện ACK, vì vậy consumer có thể nhận nhiều lần. Cần idempotency/deduplication.
- **Effectively-once:** hệ thống kết hợp delivery, idempotency, transaction boundary và deduplication để tạo hiệu quả nghiệp vụ như xử lý một lần trong phạm vi được định nghĩa.
- **Exactly-once:** một số broker có bảo đảm trong phạm vi hẹp, nhưng không nên giả định một side effect xuyên nhiều hệ thống SaaS/API/database được thực hiện đúng một lần nếu không có protocol và semantics chứng minh.

Thiết kế thực tế thường dựa trên at-least-once delivery cùng consumer idempotency. Nêu rõ boundary mà guarantee áp dụng; đừng dùng “exactly once” như một khẩu hiệu.

### 4.2. ACK ở đâu?

Một receiver có thể ACK khi:
- Request đã được xác thực.
- Payload đã được validate.
- Message đã được ghi vào durable queue.
- Consumer đã hoàn thành transaction.
- Downstream action đã hoàn tất.

Đây là các điểm khác nhau. Contract cần quy định ACK có nghĩa gì và khi nào producer được phép dừng retry. Nếu ACK trước khi message được lưu bền vững, crash có thể làm mất event. Nếu ACK sau side effect nhưng trước khi lưu deduplication record, retry có thể tạo action trùng.

### 4.3. Kiểm thử boundary

Với từng integration:
1. Gửi event hợp lệ và xác nhận event ID được tạo.
2. Xác nhận publish result và broker receipt theo semantics.
3. Xác nhận consumer nhận đúng payload/version.
4. Xác nhận processing state và output.
5. Xác nhận downstream side effect đúng một lần về mặt nghiệp vụ.
6. Gửi lại cùng event và kiểm tra duplicate behavior.
7. Làm gián đoạn consumer ở các thời điểm trước/sau ACK.
8. Kiểm tra restart/replay có thể khôi phục mà không làm sai state.

## 5. Duplicate, idempotency và deduplication

### 5.1. Vì sao duplicate xảy ra?

- Producer timeout sau khi receiver đã nhận event nhưng trước khi nhận ACK.
- Broker giao lại message sau consumer crash.
- Consumer xử lý xong nhưng chết trước khi commit offset/ACK.
- Workflow retry khi API đích đã thực hiện side effect.
- Alert source phát nhiều event cùng symptom.
- Người trực bấm nút retry hoặc mở lại workflow.
- Webhook provider gửi lại notification khi không nhận response đúng hạn.

### 5.2. Idempotency

Một operation idempotent có thể được gọi nhiều lần với cùng identity mà không tạo thêm side effect ngoài kết quả đã định. Ví dụ, “ensure incident record exists for deduplication key K” có thể an toàn hơn “create a new incident record” nếu operation đầu có upsert và uniqueness constraint rõ.

Idempotency key cần:
- Ổn định qua retry cho cùng một business operation.
- Khác nhau giữa các operation thực sự khác nhau.
- Có scope rõ: event, incident, action hoặc transaction.
- Có retention dài hơn cửa sổ retry/replay.
- Không chứa PII/secret nếu không cần.
- Được lưu bền vững cùng trạng thái side effect.

Không dùng event ID mới được tạo lại ở mỗi retry nếu mục tiêu là nhận diện cùng một event.

### 5.3. Deduplication không phải chỉ so sánh payload

Hai event có payload giống nhau có thể là hai sự kiện hợp lệ khác nhau. Hai event có payload khác nhau có thể cùng mô tả một incident. Deduplication key phải phản ánh business identity và correlation rule, chẳng hạn service + symptom + scope + time window, nhưng phải tránh gộp hai incident độc lập.

### 5.4. Mẫu consumer logic

~~~text
on_event(event):
    validate_schema(event)
    validate_source_and_scope(event)

    key = event.idempotency_key

    begin_transaction()

    if processed_event_exists(key):
        record_duplicate_delivery(event.event_id, key)
        commit()
        acknowledge_message()
        return

    reserve_processing_key(key)

    result = apply_business_operation(event)

    persist_result_and_processed_key(key, result)
    commit()

    acknowledge_message()
~~~

Đây là pseudocode minh họa. Nếu side effect nằm ngoài transaction boundary, cần outbox/inbox pattern, downstream idempotency key hoặc reconciliation. Không ACK trước khi state cần thiết được ghi bền vững theo contract.

## 6. Retry, timeout và backoff

### 6.1. Retry khi nào?

Retry phù hợp với lỗi tạm thời như:
- Network timeout.
- HTTP 429/rate limit với retry guidance.
- Provider 5xx có thể hồi phục.
- Broker/consumer tạm unavailable.
- Lock contention có giới hạn.

Retry thường không giúp với:
- Payload/schema invalid.
- Authentication/authorization denied.
- Business rule rejected.
- Resource không tồn tại do config sai.
- Poison message lặp lại cùng lỗi.
- Side effect đã hoàn tất nhưng ACK bị mất nếu operation không idempotent.

Phân loại lỗi trước khi retry. Retry mọi lỗi sẽ tăng tải và che giấu lỗi cấu hình.

### 6.2. Exponential backoff và jitter

Một chiến lược retry có thể tăng dần khoảng chờ và thêm jitter để nhiều client không đồng loạt gọi lại sau outage. Ví dụ minh họa: 1s, 2s, 4s, 8s với random jitter, giới hạn tổng thời gian và số lần thử. Giá trị thật phải dựa vào provider guidance, SLO và mức độ quan trọng của event.

Cần có:
- Maximum attempts.
- Maximum elapsed time.
- Retryable/non-retryable classification.
- Jitter.
- Respect Retry-After nếu provider hỗ trợ.
- Retry budget để tránh amplification.
- Circuit breaker khi dependency liên tục lỗi.
- Queue/parking path cho event hết retry.

### 6.3. Timeout phải có giới hạn

Timeout quá dài giữ worker và connection; timeout quá ngắn tạo retry dù downstream đang xử lý. Đặt timeout theo latency distribution, operation type và provider contract. Phân biệt connect timeout, request timeout, processing timeout và end-to-end deadline.

### 6.4. Retry amplification

Nếu producer retry 5 lần, gateway retry 5 lần và consumer retry 5 lần, một event có thể tạo hàng trăm request. Chọn một lớp sở hữu retry cho mỗi boundary; giới hạn attempts và elapsed time; theo dõi retry rate; tránh retry đồng thời ở mọi lớp.

## 7. Ordering, late events và event time

### 7.1. Khi thứ tự có ý nghĩa

Một incident workflow có thể nhận:
- Alert fired.
- Severity escalated.
- Incident acknowledged.
- Mitigation started.
- Recovery detected.
- Incident resolved.

Nếu recovery event tới trước alert fired do network delay hoặc retry, state machine có thể chuyển sai. Cần xác định event nào có thể đến out-of-order và state transition nào được phép.

### 7.2. Ordering scope

Ordering có thể được bảo đảm:
- Toàn hệ thống.
- Theo partition/key.
- Theo entity/incident.
- Không được bảo đảm.

Ordering toàn hệ thống thường tốn kém và không cần thiết. Với incident state, partition theo incident ID hoặc aggregate key có thể phù hợp, nhưng cần tránh hot partition.

### 7.3. Late/out-of-order handling

- Dùng event time cùng sequence/version nếu producer có thể cung cấp.
- Không chỉ dựa vào wall-clock timestamp để quyết định thứ tự tuyệt đối.
- Kiểm tra state transition hợp lệ.
- Bỏ qua hoặc quarantine event cũ theo policy, nhưng vẫn ghi audit.
- Không để event late ghi đè state mới hơn.
- Có reconciliation để sửa state khi event đến trễ.
- Phân biệt event duplicate với event stale.

### 7.4. State machine mẫu

~~~mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> Acknowledged
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Monitoring
    Monitoring --> Resolved
    Monitoring --> Mitigating: Regression
    Resolved --> Reopened: New verified impact
    Reopened --> Investigating
~~~

Chỉ cho phép các transition hợp lệ theo policy. Một event không hợp lệ không nên âm thầm thay đổi incident state.

## 8. Schema evolution và tương thích producer/consumer

### 8.1. Các dạng thay đổi

- Thêm field optional.
- Thêm field required.
- Đổi tên hoặc xóa field.
- Đổi type/unit/enum.
- Đổi semantics dù schema không đổi.
- Thay đổi default hoặc cách diễn giải null.
- Đổi event type/version.
- Thay đổi ordering hoặc delivery guarantee.

Thêm field optional thường dễ tương thích hơn đổi type hoặc xóa field, nhưng vẫn cần kiểm tra serializer, validator và consumer có strict schema không.

### 8.2. Compatibility

- **Backward compatible:** consumer cũ vẫn đọc được event mới.
- **Forward compatible:** consumer mới đọc được event cũ.
- **Full compatible:** cả hai chiều theo phạm vi schema policy.
- **Breaking change:** consumer/producer cần migration phối hợp.

Không giả định mọi JSON parser bỏ qua field lạ. Một số consumer strict validation có thể từ chối event có field mới.

### 8.3. Quy trình thay đổi schema

1. Đề xuất thay đổi và owner.
2. Tăng schema version hoặc áp dụng compatibility rule.
3. Chạy schema validation và contract tests.
4. Test producer mới với consumer cũ.
5. Test consumer mới với event cũ.
6. Deploy consumer tương thích trước nếu chiến lược yêu cầu.
7. Chuyển producer theo staged rollout.
8. Theo dõi reject/unknown-field/processing failure.
9. Chỉ loại field/version cũ khi không còn consumer phụ thuộc.
10. Có rollback/compatibility plan và communication.

### 8.4. Ví dụ contract test matrix

| Producer | Consumer | Kết quả mong đợi |
| --- | --- | --- |
| v1 | v1 | PASS |
| v2 với field optional mới | v1 strict consumer | Theo policy: PASS hoặc explicit reject được kiểm soát |
| v2 | v2 | PASS |
| v1 event cũ | v2 consumer | PASS nếu forward compatibility yêu cầu |
| Event thiếu required field | bất kỳ consumer | Reject/quarantine có lý do |
| Event có enum unknown | consumer strict | Không crash; áp dụng unknown-value policy |

## 9. Dead-letter queue và poison message

### 9.1. Khi nào đưa vào DLQ/quarantine?

- Hết retry budget.
- Schema invalid hoặc không tương thích.
- Business processing lỗi lặp lại.
- Event không thể xử lý do dependency dài hạn.
- Message có dấu hiệu malformed hoặc security concern.

DLQ không phải thùng rác. Nó là vùng cần owner, alert, retention, access control và quy trình xử lý.

### 9.2. Quy trình DLQ

1. Ghi lý do, error class, attempt count và first/last seen.
2. Bảo toàn original event/reference theo policy.
3. Alert owner của consumer hoặc event type.
4. Phân loại lỗi transient, permanent, schema, security hoặc business.
5. Sửa nguyên nhân và xác nhận consumer tương thích.
6. Chọn replay, transform có kiểm soát, suppress hoặc close theo authority.
7. Replay trong batch/partition/scope nhỏ nếu được duyệt.
8. Kiểm tra idempotency và side effect trước/sau replay.
9. Đối soát event count, state và business outcome.
10. Ghi audit record và đóng DLQ item.

### 9.3. Không replay mù

Replay có thể tạo duplicate action, gửi lại paging, mở incident trùng, phát thông báo cũ hoặc thực hiện workflow đã hết hiệu lực. Trước replay, kiểm tra:
- Event còn đúng thời hạn và context không?
- Incident đã resolved/reopened chưa?
- Side effect trước đó đã hoàn tất chưa?
- Idempotency key còn hiệu lực không?
- Consumer version hiện tại có xử lý đúng schema không?
- Có cần dry-run hoặc review thủ công?
- Ai phê duyệt và ai xác minh?

## 10. Resilience patterns cho integration

### 10.1. Timeout và circuit breaker

Circuit breaker ngừng gọi dependency sau khi vượt ngưỡng lỗi, cho dependency thời gian phục hồi và tránh request storm. Cần xác định closed/open/half-open behavior, threshold, cooldown và probe strategy. Không để circuit breaker chặn vĩnh viễn critical event mà không có fallback/alert.

### 10.2. Bulkhead

Tách worker pool, queue hoặc concurrency theo loại event/priority để một integration chậm không chiếm toàn bộ capacity. Critical paging event không nên bị backlog bởi analytics hoặc low-priority notification nếu kiến trúc có thể tách.

### 10.3. Backpressure và rate limiting

Khi consumer không theo kịp:
- Giảm tốc producer hoặc request admission.
- Giới hạn concurrency.
- Dùng queue retention phù hợp.
- Ưu tiên event critical theo policy.
- Theo dõi queue age và oldest message.
- Không tăng retry hoặc concurrency một cách mù quáng.

### 10.4. Fallback và degraded mode

Ví dụ:
- Collaboration API lỗi: dùng approved voice bridge và contact tree.
- Paging provider lỗi: dùng backup provider hoặc phone tree đã diễn tập.
- Incident API lỗi: ghi nhận trong offline incident log được bảo vệ.
- Workflow engine lỗi: IC/authorized operator thực hiện bước thủ công theo runbook.
- Event store lỗi: lưu durable buffer hoặc record tạm theo policy rồi reconcile.

Fallback phải có owner, trigger, authority, data rule và switchback condition. Không tự chuyển sang ứng dụng cá nhân hoặc kênh chưa được duyệt.

### 10.5. Retry không thay thế fallback

Retry phù hợp với lỗi tạm thời trong thời gian giới hạn. Nếu dependency outage kéo dài, cần circuit breaker, fallback hoặc manual mode. Nếu event quan trọng có deadline, cần escalation trước khi retry hết budget.

## 11. Bảo mật và quyền hạn trong event automation

### 11.1. Xác thực nguồn event

- Xác minh producer identity.
- Dùng signing/mTLS/token theo security standard.
- Kiểm tra signature, timestamp và replay window khi webhook hỗ trợ.
- Giới hạn allowed source, event type và scope.
- Rotate credential qua secret manager.
- Không log secret hoặc toàn bộ authorization header.
- Alert khi có nguồn bất thường hoặc signature invalid.

### 11.2. Authorization cho action

Không phải event hợp lệ nào cũng được phép kích hoạt mọi action. Một alert có thể tạo incident record nhưng không tự động:
- Revoke credential.
- Disable production service.
- Thực hiện database repair.
- Purge/replay queue.
- Thay đổi firewall/routing.
- Gửi thông báo công khai.
- Chấp nhận business risk.

Action có tác động cao cần policy, approval, human-in-the-loop hoặc allowlist rõ. Tách quyền publish event, quyền consume, quyền tạo record và quyền thực hiện remediation.

### 11.3. Least privilege và blast radius

- Dùng service identity riêng cho mỗi integration.
- Giới hạn scope theo service/environment/action.
- Tách read-only diagnostics khỏi write/mitigation permissions.
- Dùng short-lived credentials và rotation.
- Audit ai/what/when/why.
- Có kill switch hoặc disable integration theo authority.
- Giới hạn số service và tenant bị tác động nếu credential bị lộ.

### 11.4. Data minimization

Event nên chứa thông tin cần cho routing/correlation, không phải toàn bộ raw log. Dùng reference tới evidence store có access control. Tránh PII, payment data và secrets trong notification payload, DLQ, retry log và tracing attributes.

## 12. Observability xuyên suốt event pipeline

### 12.1. Ba lớp quan sát

- **Technical telemetry:** publish latency, broker lag, consumer throughput, error rate, retry, DLQ, connection pool, saturation.
- **Business/operational telemetry:** incident created, page delivered/ACKed, bridge opened, task assigned, action verified.
- **Traceability/audit:** event ID, correlation ID, causation ID, schema version, producer/consumer, timestamps, status transitions.

Một dashboard chỉ cho biết broker healthy không đủ để chứng minh paging đã tới người trực.

### 12.2. Metrics cần có

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Publish success rate | Tỷ lệ producer publish thành công | Giảm đột ngột, retry tăng |
| End-to-end event latency | Từ event time tới action/ACK | Vượt incident response objective |
| Consumer lag / queue age | Khoảng cách giữa message đến và xử lý | Backlog tăng, oldest event quá cũ |
| Processing error rate | Consumer xử lý thất bại | Schema/dependency/business error |
| Duplicate delivery rate | Event được giao lại | ACK boundary hoặc consumer crash |
| DLQ rate | Event không xử lý được | Poison message hoặc incompatibility |
| Paging delivery/ACK rate | Responder được liên hệ và xác nhận | Paging provider hoặc contact issue |
| Workflow completion rate | Workflow đạt acceptance criteria | Downstream action fail |
| Fallback activation time | Thời gian chuyển manual/backup mode | Runbook/authority không rõ |
| Reconciliation gap | Chênh lệch giữa event/action/incident records | Mất hoặc nhân đôi state |

### 12.3. Correlation và trace

Giữ correlation ID xuyên producer, broker, consumer và downstream calls. Khi fan-out, có thể giữ parent/cause reference để truy ngược. Không dùng một ID thay cho identity của từng event. Tracing cần sampling phù hợp; critical error và state transition phải có record bền vững ngay cả khi trace sampling bỏ qua request.

### 12.4. Alert cho chính automation

Automation cần monitoring độc lập với chính nó. Ví dụ:
- Không có incident record sau alert critical trong thời gian mục tiêu.
- Paging event được publish nhưng không có delivery/ACK.
- Queue oldest age vượt ngưỡng.
- DLQ tăng bất thường.
- Workflow run stuck hoặc timeout.
- Event source mất heartbeat.
- Fallback chưa được ACK sau khi kích hoạt.

Không chỉ alert “automation service down”; cần alert theo outcome nghiệp vụ.

## 13. Chiến lược kiểm thử tích hợp

### 13.1. Các lớp test

| Loại test | Phạm vi | Ví dụ |
| --- | --- | --- |
| Unit | Logic cục bộ | Deduplication key, retry classification, state transition |
| Schema/contract | Producer-consumer interface | Required fields, version compatibility, enum |
| Component integration | Một service với broker/provider giả lập | Publish, ACK, timeout, auth failure |
| End-to-end | Luồng incident hoàn chỉnh | Alert → incident → page → ACK → task |
| Negative tests | Payload/permission/dependency sai | Invalid signature, missing field, 403 |
| Resilience tests | Failure và recovery | Delay, duplicate, consumer crash, broker outage |
| Security tests | Trust boundary | Replay, unauthorized source, excessive permission |
| Recovery/reconciliation | Sau outage | Backlog replay, state repair, duplicate audit |

Không thay thế test bằng một lần chạy happy path. Hệ thống incident response phải được thử cả failure path.

### 13.2. Contract tests

- Producer phát event theo schema được công bố.
- Consumer chấp nhận version trong compatibility window.
- Required field thiếu phải bị từ chối rõ ràng.
- Unknown optional field xử lý theo policy.
- Enum lạ không làm consumer crash hoặc silently map sai severity.
- Unit và timestamp semantics không thay đổi ngầm.
- Auth/signature invalid bị reject và audit.
- Event size/retention giới hạn được xử lý có kiểm soát.

### 13.3. End-to-end acceptance criteria

Một scenario có thể yêu cầu:
- Một critical alert tạo đúng một incident record trong correlation scope.
- Đúng severity và service/region được ghi.
- Đúng on-call role nhận page và có thể ACK.
- Bridge/task được tạo đúng một lần.
- Audit record có event ID, timestamps và correlation.
- Event duplicate không tạo thêm side effect.
- Consumer outage được phát hiện và fallback được kích hoạt.
- Sau recovery, event/action state được reconcile.

Đặt mục tiêu latency/ACK dựa trên response policy của tổ chức. Không lấy ví dụ trong bài làm SLA mặc định.

## 14. Fault injection và kiểm thử failure mode an toàn

### 14.1. Những lỗi cần mô phỏng

- Network timeout hoặc connection reset.
- Broker unavailable hoặc throttling.
- Consumer crash trước ACK.
- Consumer crash sau side effect nhưng trước ACK.
- Provider 429/5xx.
- Webhook signature invalid.
- Duplicate delivery.
- Out-of-order event.
- Late event.
- Poison message/schema mismatch.
- Credential hết hạn.
- DLQ storage không truy cập được.
- Event store lag.
- Paging provider không gửi được.
- Collaboration API unavailable.
- Clock skew hoặc timestamp sai.
- Quota/rate limit exceeded.

### 14.2. Quy tắc fault injection

- Chỉ thử trong environment được duyệt, có scope và owner.
- Không phá broker/provider production để kiểm thử nếu chưa có change approval và safety plan.
- Dùng synthetic event và dữ liệu giả.
- Giới hạn traffic, tenant, partition và thời gian.
- Có stop condition, rollback và observer.
- Thông báo cho đội monitoring để tránh nhầm exercise với incident thật.
- Không vô hiệu hóa auth/audit control trong test thực tế.
- Bảo đảm test không gửi page/SMS/customer notification thật ngoài phạm vi.
- Sau test, kiểm tra cleanup và event reconciliation.
- Ghi rõ failure mode chưa thể mô phỏng.

### 14.3. Consumer crash test

Một bài test quan trọng là mô phỏng crash ở hai thời điểm:
1. Trước khi side effect được commit.
2. Sau side effect nhưng trước ACK/offset commit.

Kết quả mong đợi phụ thuộc thiết kế, nhưng phải bảo đảm không mất event và không tạo duplicate business action ngoài semantics đã định. Nếu downstream action không idempotent, test cần phát hiện gap và buộc thiết kế bổ sung deduplication/reconciliation trước khi chấp nhận.

### 14.4. Replay và DLQ test

Dùng event synthetic, xác định trước event ID/key, giới hạn batch, kiểm tra state trước và sau. Không replay dữ liệu khách hàng thật chỉ để chứng minh lệnh hoạt động. Kiểm tra operator approval, audit, idempotency, ordering và cách dừng.

## 15. Test matrix mẫu

| ID | Failure mode | Injected condition | Expected behavior | Evidence |
| --- | --- | --- | --- | --- |
| IT-01 | Happy path | Valid event | One incident record, page, audit | Correlation ID và action records |
| IT-02 | Duplicate | Gửi cùng idempotency key hai lần | Không tạo side effect trùng | Duplicate metric và single action |
| IT-03 | Producer timeout | Receiver nhận nhưng response bị mất | Retry an toàn, event được reconcile | Publish/receive/process timestamps |
| IT-04 | Consumer crash pre-ACK | Crash trước commit | Message được giao lại | Consumer log và event state |
| IT-05 | Consumer crash post-side-effect | Crash sau action trước ACK | Dedup/reconciliation ngăn action lặp | Downstream record |
| IT-06 | Broker unavailable | Broker từ chối kết nối | Buffer/retry/fallback theo policy | Queue/publish failure |
| IT-07 | Schema mismatch | Thiếu required field | Reject/quarantine, alert owner | Validation error/DLQ |
| IT-08 | Out-of-order | Recovery event đến trước detected | State machine không lùi sai | State transition audit |
| IT-09 | Provider 429 | Rate limit | Backoff, respect Retry-After | Retry timing |
| IT-10 | Credential invalid | Signature/token không hợp lệ | Reject, audit, alert | Security log |
| IT-11 | DLQ growth | Poison events | Alert, quarantine, owner assigned | DLQ age/count |
| IT-12 | Paging failure | Provider không deliver | Backup contact/fallback | Delivery/ACK/fallback record |
| IT-13 | Collaboration outage | API không truy cập | Voice/approved manual mode | Fallback activation time |
| IT-14 | Recovery | Dependency trở lại | Drain backlog an toàn, reconcile | Counts/state comparison |

## 16. Fallback và manual operation

### 16.1. Khi nào chuyển sang manual mode?

- Integration critical không đạt response objective.
- Paging không có delivery/ACK sau escalation window.
- Incident management API không tạo/cập nhật record.
- Event broker lag hoặc unavailable vượt ngưỡng.
- Automation action không đáng tin cậy do suspected compromise.
- Duplicate/ordering behavior có thể làm sai state.
- Provider outage làm workflow không thể hoàn tất.

IC hoặc delegated authority quyết định fallback theo policy. Nếu event pipeline có thể tự kích hoạt fallback, cần guardrail để tránh tự động chuyển qua lại liên tục.

### 16.2. Manual fallback cần có

- Incident activation criteria.
- Approved contact tree/voice bridge.
- Offline hoặc alternate incident log được bảo vệ.
- Role/authority matrix.
- Manual steps thay cho automation action.
- Cách đánh dấu event/action đã xử lý thủ công.
- Source of truth tạm thời và owner.
- Cách tránh duplicate khi automation phục hồi.
- Switchback và reconciliation checklist.

### 16.3. Mẫu manual incident record

~~~text
[MANUAL FALLBACK RECORD]
Incident ID:
Automation component unavailable:
Failure mode:
Fallback activated by / authority:
Activated at UTC:
Temporary source of truth:
Manual action ID:
Event ID / correlation reference:
Action performed:
Owner:
Approval:
Result / evidence:
Duplicate-prevention marker:
Next checkpoint:
Reconciliation owner:
~~~

### 16.4. Không chạy song song manual và automated action mà không có coordination

Khi manual mode được kích hoạt, cần:
- Ghi rõ action nào đã thực hiện thủ công.
- Đặt marker hoặc state để automation không lặp action đó.
- Pause/disable workflow theo authority nếu cần.
- Khi automation phục hồi, đối chiếu event/action state trước khi resume.
- Xác nhận open actions và notify owners.
- Chỉ chuyển lại khi IC/tool owner xác nhận và có switchback plan.

## 17. Recovery, backlog drain và reconciliation

### 17.1. Dependency khỏe lại chưa có nghĩa workflow đã sạch backlog

Sau outage, có thể còn:
- Message pending.
- Retry đang chờ.
- DLQ items.
- Workflow stuck.
- Incident record thiếu update.
- Paging chưa ACK.
- Duplicate hoặc out-of-order event.
- Manual action chưa được đồng bộ.

Cần recovery plan theo từng boundary.

### 17.2. Trình tự khôi phục

1. Xác nhận provider/broker/consumer ổn định.
2. Xác nhận credential, schema và permission.
3. Kiểm tra queue age, DLQ, retry backlog và capacity.
4. Đánh giá event có còn hợp lệ theo thời gian/context.
5. Kiểm tra manual action và idempotency markers.
6. Replay/drain theo batch/priority đã được phê duyệt.
7. Theo dõi rate, error, duplicate và downstream saturation.
8. Đối chiếu event count với incident/action records.
9. Xác nhận state transitions hợp lệ và không còn task bị bỏ sót.
10. Thông báo switchback, đóng fallback và ghi residual risk.

### 17.3. Reconciliation matrix

| Nguồn | Đối chiếu với | Câu hỏi |
| --- | --- | --- |
| Alert source | Published events | Alert nào chưa phát hoặc phát trùng? |
| Broker | Consumer processed store | Event nào pending, duplicate hoặc DLQ? |
| Consumer | Incident records | Có event processed nhưng thiếu record? |
| Incident system | Paging provider | Incident critical nào chưa có page/ACK? |
| Workflow engine | Manual action log | Action nào đã chạy thủ công và cần suppress duplicate? |
| Audit store | State transitions | Có transition sai thứ tự hoặc thiếu approver? |
| DLQ | Remediation/replay records | Event nào đã xử lý, bỏ qua hoặc cần escalation? |

### 17.4. Tiêu chí đóng fallback

- Critical event backlog đã được xử lý hoặc có disposition được duyệt.
- Không còn duplicate action chưa giải quyết.
- Incident records và paging status khớp.
- DLQ có owner và disposition.
- Manual actions đã reconcile.
- Metrics trở lại trong guardrail.
- IC/tool owner xác nhận.
- Runbook và incident timeline cập nhật.

## 18. Case study: alert được phát nhưng incident automation không hoàn tất

Tình huống giả định; ID, thời gian và số liệu chỉ dùng để thực hành.

### 18.1. Bối cảnh

02:18 UTC, monitoring phát critical alert cho service checkout. Event adapter publish thành công. Consumer nhận event, gọi Incident API để tạo record nhưng request timeout. Incident API thực tế đã tạo record trước khi response bị mất. Consumer retry và tạo record thứ hai vì request không có idempotency key ổn định. Paging workflow nhận hai incident ID và gọi on-call hai lần. Collaboration API cũng đang degraded nên bridge không được tạo.

### 18.2. Điều tra

Nhóm phát hiện:
- Publish success chỉ chứng minh producer gửi thành công.
- Consumer timeout không chứng minh Incident API chưa thực hiện side effect.
- Retry dùng request ID mới nên deduplication không nhận ra cùng operation.
- Incident API không có uniqueness constraint theo correlation key.
- Paging workflow tin mỗi incident ID là một incident độc lập.
- Không có end-to-end metric theo correlation ID.
- Manual fallback không có marker để suppress duplicate action.

### 18.3. Ứng phó

1. IC xác nhận manual fallback và chỉ định một incident record làm source of truth.
2. Incident Tool Owner đối chiếu hai record và giữ audit trail.
3. Paging owner dừng page trùng theo authority và xác nhận on-call đã ACK.
4. Bridge được mở qua kênh dự phòng đã duyệt.
5. Scribe ghi event IDs, incident IDs, manual actions và next checkpoint.
6. Không xóa record trùng; áp dụng trạng thái duplicate/linked theo policy.
7. Sau khi API phục hồi, kiểm tra workflow retries và reconcile state trước resume.

### 18.4. Cải tiến

- Dùng idempotency key ổn định từ correlation/business operation.
- Tạo unique constraint hoặc atomic upsert cho incident correlation scope.
- Tách trạng thái accepted/created/completed.
- Thêm end-to-end latency và duplicate metrics.
- Test crash/timeout sau side effect nhưng trước ACK.
- Thêm manual action marker và switchback reconciliation.
- Diễn tập collaboration API unavailable cùng incident API timeout.

### 18.5. Bài học

Không được suy luận “timeout nghĩa là chưa tạo”. Retry cần idempotency; incident record cần correlation; paging cần deduplication theo incident; fallback cần source of truth và reconciliation. Chỉ kiểm tra từng service healthy sẽ bỏ sót lỗi end-to-end.

## 19. Runbook mẫu: integration event flow degraded

~~~markdown
# Incident automation integration degraded

## A. Detection
- Incident ID / severity / UTC:
- Event source:
- Producer / adapter:
- Broker / transport:
- Consumer / workflow:
- Downstream system:
- Failure mode:
- First observed / last good event:
- Correlation ID / event references:

## B. Impact
- Critical events delayed/lost/duplicated:
- Incident records affected:
- Paging delivery/ACK affected:
- Workflow actions affected:
- Customer/business impact:
- Unknowns:

## C. Containment and authority
- IC / delegated authority:
- Integration owner:
- Security owner if suspected compromise:
- Change/fallback approval:
- Stop conditions:
- Manual mode activated? At UTC:
- Temporary source of truth:

## D. Pipeline checks
- Producer publish status:
- Broker receipt/lag:
- Consumer status/error:
- Retry attempts/budget:
- DLQ count/age:
- Schema version:
- Auth/signature status:
- Downstream response and side effect:
- Duplicate/idempotency state:

## E. Recovery
- Dependency health verified:
- Credential/schema/permission verified:
- Backlog and DLQ disposition:
- Manual actions reconciled:
- Replay approval and scope:
- Duplicate/action suppression:
- End-to-end synthetic event result:
- IC/tool owner switchback approval:

## F. Closure
- Critical event coverage:
- Incident/paging/action records reconciled:
- Residual risk:
- Open actions / owners / due dates:
- Evidence references:
- Post-incident review owner:
~~~

## 20. Metrics và SLO cho integration reliability

### 20.1. Đo outcome nghiệp vụ

Một integration quan trọng nên có objective dựa trên kết quả, ví dụ:
- Tỷ lệ critical alert được chuyển thành incident record đúng scope.
- Tỷ lệ paging được delivery và ACK trong mục tiêu.
- End-to-end event latency từ source tới action.
- Tỷ lệ event duplicate tạo side effect ngoài dự kiến.
- Tỷ lệ event bị DLQ và tuổi message lớn nhất.
- Thời gian kích hoạt fallback.
- Thời gian reconcile sau recovery.
- Tỷ lệ incident action có audit trail đầy đủ.

Định nghĩa denominator, severity, business hours, exclusion và observation window. Một SLO theo API availability không thay thế SLO cho event-to-action.

### 20.2. Leading và lagging indicators

| Leading indicator | Lagging indicator |
| --- | --- |
| Queue age, retry budget, consumer lag | Missed critical page |
| Contract test pass rate | Schema-related incident |
| Synthetic event success | Incident workflow failure |
| DLQ alert and age | Event permanently unprocessed |
| Credential expiry monitoring | Auth outage |
| Fallback drill success | Response delay during real outage |
| Reconciliation gap monitoring | Duplicate or missing action discovered late |

### 20.3. Không che giấu lỗi bằng retry

Nếu retry cuối cùng thành công nhưng latency vượt response objective, integration vẫn có thể đã thất bại về mặt vận hành. Ghi cả initial failure, retry count và end-to-end delay. Retry success không xóa sự kiện lỗi đầu tiên.

## 21. Anti-patterns và cách khắc phục

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi HTTP 200 là action hoàn tất | Bỏ sót downstream failure | Tách accepted/processed/completed/verified |
| Retry mọi lỗi | Tăng tải và lặp side effect | Phân loại lỗi, retry budget, backoff |
| Tạo idempotency key mới mỗi retry | Duplicate không được phát hiện | Key ổn định theo business operation |
| Giả định exactly-once end-to-end | Mất hoặc nhân đôi side effect | At-least-once + idempotency + reconciliation |
| Chỉ monitor broker health | Không biết incident action có thành công | E2E synthetic event và outcome metrics |
| Replay toàn bộ DLQ không review | Action cũ/trùng được kích hoạt | Review, approve, scope và reconcile |
| Tăng concurrency khi backlog tăng | Downstream overload | Backpressure và capacity guardrail |
| Schema change không contract test | Consumer crash hoặc hiểu sai payload | Versioning và compatibility matrix |
| Event timestamp duy nhất | Không xác định điểm delay | Lưu occurred/published/received/processed |
| Fallback không có manual marker | Automation lặp action sau recovery | Shared source of truth và dedup |
| Dùng credential dùng chung | Blast radius lớn, khó audit | Identity riêng, least privilege |
| Log toàn bộ payload | Lộ PII/secret | Data minimization và redaction |
| Fault injection không có safety controller | Test tạo incident thật | Scope, approval, stop và cleanup |
| Không có owner cho DLQ | Event nằm vô thời hạn | Owner, alert, retention và disposition |
| Đóng incident khi queue depth bằng 0 | Message có thể bị drop hoặc sai kết quả | Đối chiếu business state và event counts |

## 22. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Timeout sau side effect

Consumer gọi Incident API. Request timeout, nhưng incident record có thể đã được tạo.

**Đáp án gợi ý:** Không retry với operation mới. Query theo correlation/idempotency key; nếu chưa có record thì retry bằng cùng key. Test duplicate path và giữ audit trail.

### Bài tập 2 — Consumer crash sau khi xử lý

Consumer thực hiện action thành công rồi crash trước ACK.

**Đáp án gợi ý:** Broker có thể giao lại. Consumer cần idempotency/deduplication hoặc downstream operation idempotent; test xác nhận không tạo side effect trùng.

### Bài tập 3 — Out-of-order recovery event

Recovery event đến trước alert fired.

**Đáp án gợi ý:** State machine phải từ chối transition không hợp lệ hoặc giữ event pending để reconcile; không cho event cũ ghi đè state mới. Ghi audit và cảnh báo nếu sequence/time không nhất quán.

### Bài tập 4 — Schema thêm enum mới

Producer thêm severity value mà consumer cũ chưa biết.

**Đáp án gợi ý:** Contract test kiểm tra unknown enum. Consumer áp dụng policy an toàn như quarantine/unknown state, không map tùy tiện thành low severity. Rollout có compatibility window.

### Bài tập 5 — Retry storm

Producer, gateway và consumer cùng retry mỗi lỗi 5 lần.

**Đáp án gợi ý:** Phân quyền retry theo boundary, đặt retry budget tổng, exponential backoff + jitter, circuit breaker và metric retry amplification.

### Bài tập 6 — DLQ tăng

Một schema mismatch khiến DLQ tăng nhanh.

**Đáp án gợi ý:** Alert owner, phân loại event/version, sửa consumer/schema compatibility, xác nhận replay safety, chạy batch nhỏ, theo dõi duplicate và reconcile.

### Bài tập 7 — Paging provider lỗi

Critical event đã vào broker nhưng paging provider không gửi page.

**Đáp án gợi ý:** Theo dõi delivery/ACK outcome, kích hoạt approved backup provider/phone tree theo trigger, ghi manual action marker và không coi publish success là responder notified.

### Bài tập 8 — Credential hết hạn

Webhook signature invalid sau khi credential rotate.

**Đáp án gợi ý:** Kiểm tra rotation sequence, consumer secret version và clock/replay window; không tắt signature validation. Khôi phục qua secret manager, test signature hợp lệ/không hợp lệ và audit.

### Bài tập 9 — Queue age giảm nhưng action mất

Sau replay, queue depth về 0 nhưng incident record thiếu một số action.

**Đáp án gợi ý:** Queue depth không chứng minh completion. Đối chiếu event source, broker, consumer processed store, incident record và manual action log; xác định missing event/action và xử lý có approval.

### Bài tập 10 — Manual và automation chạy song song

IC kích hoạt manual fallback, nhưng automation tự phục hồi và tiếp tục tạo task.

**Đáp án gợi ý:** Dùng source of truth chung, marker cho manual action, pause/guard automation theo authority, reconcile trước resume. Không để hai đường cùng thực hiện một action.

### Bài tập 11 — Duplicate alert hay hai incident?

Hai event có cùng service và symptom trong một cửa sổ ngắn.

**Đáp án gợi ý:** So sánh scope, correlation, affected entity và business context. Dedup không chỉ dựa vào payload giống nhau hoặc thời gian; cần policy cho grouping và reopen.

### Bài tập 12 — Event trễ sau khi incident resolved

Một alert cũ tới sau khi incident đã đóng.

**Đáp án gợi ý:** Kiểm tra event time, sequence, source và incident correlation. Không tự reopen nếu không có verified new impact; ghi stale event và áp dụng state transition policy.

### Diễn tập tabletop 40 phút

- **Phút 0–5:** Facilitator phát synthetic critical alert và yêu cầu xác nhận event flow.
- **Phút 5–10:** Event API timeout sau khi tạo incident record; consumer retry.
- **Phút 10–15:** Broker giao duplicate; paging provider gửi hai page.
- **Phút 15–20:** Schema version mới làm một consumer reject event.
- **Phút 20–25:** Collaboration API unavailable; IC chuyển sang manual fallback.
- **Phút 25–30:** Provider phục hồi, DLQ backlog cần xử lý.
- **Phút 30–35:** Nhóm reconcile manual actions và automation state.
- **Phút 35–40:** Debrief, findings, owners và retest plan.

Observer đánh giá:
- Nhóm có phân biệt publish/accept/process/complete?
- Có correlation và idempotency key?
- Retry có bị amplification?
- Duplicate/out-of-order có làm sai state?
- DLQ có owner và replay control?
- Security/authorization được giữ?
- Fallback có source of truth và marker?
- Recovery có reconciliation và evidence?
- Metrics có phản ánh outcome nghiệp vụ?

## 23. Checklist vận hành

**Trước khi triển khai integration**
- [ ] Event contract, schema version và owner được công bố.
- [ ] Producer/consumer compatibility được kiểm thử.
- [ ] Delivery/ACK semantics được ghi rõ.
- [ ] Idempotency, deduplication và ordering được thiết kế.
- [ ] Retry budget, timeout, backoff và DLQ có owner.
- [ ] Auth, authorization, secret rotation và data classification được kiểm tra.
- [ ] End-to-end correlation và audit được thiết lập.
- [ ] Fallback/manual procedure được phê duyệt.

**Trong incident**
- [ ] Xác định boundary nào đang lỗi.
- [ ] Kiểm tra event ID/correlation ID và timestamps.
- [ ] Phân biệt publish, accepted, processed và completed.
- [ ] Kiểm tra duplicate, lag, retry và DLQ.
- [ ] Không replay hoặc retry mù.
- [ ] Kích hoạt fallback theo authority khi đạt trigger.
- [ ] Ghi manual actions và suppress duplicate.
- [ ] Cập nhật stakeholder theo source of truth.

**Sau khi phục hồi**
- [ ] Broker/consumer/provider ổn định.
- [ ] Backlog/DLQ có disposition.
- [ ] Manual action đã reconcile.
- [ ] Event, incident, paging và task records khớp.
- [ ] End-to-end synthetic test đạt.
- [ ] Residual risk và open actions có owner.
- [ ] Postmortem và contract/runbook updates được lên kế hoạch.

## 24. Ghi nhớ

Một integration chỉ đáng tin khi event đi từ nguồn tới kết quả nghiệp vụ đúng semantics, có thể quan sát và phục hồi an toàn. Hãy xác định contract, owner và ACK boundary; phân biệt delivery với processing; dùng idempotency cho retry; xử lý duplicate, out-of-order, schema mismatch và poison message; giới hạn retry để tránh amplification; có DLQ với owner và replay control. Bảo vệ pipeline bằng least privilege, authentication, authorization và data minimization. Đo end-to-end event-to-action thay vì chỉ đo uptime của từng component.

Kiểm thử phải bao gồm happy path, negative path, failure injection và recovery/reconciliation. Fallback cần được diễn tập với manual marker và một source of truth. Khi dependency phục hồi, không bật automation trở lại một cách mù quáng; đối chiếu event, action, incident và paging records trước switchback. Một alert được publish không có nghĩa người trực đã được báo; queue rỗng không có nghĩa mọi action đã hoàn tất.

**Tự động hóa tốt giúp con người phản ứng nhanh và nhất quán. Tự động hóa đáng tin còn phải cho biết khi nào nó không còn đáng tin, dừng đúng lúc và trao lại quyền điều phối an toàn cho con người.**

