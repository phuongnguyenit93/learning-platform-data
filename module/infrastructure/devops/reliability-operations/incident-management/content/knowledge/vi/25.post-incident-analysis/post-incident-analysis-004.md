# Tái dựng dòng thời gian từ nhiều nguồn bằng chứng

Sau một incident nghiêm trọng, các nhóm thường có nhiều mảnh thông tin: dashboard cho thấy lỗi tăng lúc 10:02, log ứng dụng ghi exception lúc 10:01:58, trace bị timeout lúc 10:02:04, deployment audit ghi release hoàn tất lúc 09:58, alert manager firing lúc 10:04 và responder nhớ đã nhận cuộc gọi khoảng 10:05. Các timestamp này có thể đều đúng, nhưng chúng được ghi ở những hệ thống khác nhau, theo đồng hồ khác nhau và mô tả các sự kiện khác nhau.

Nếu chỉ sắp xếp các dòng theo thời gian hiển thị, nhóm có thể kết luận nhầm deployment gây lỗi, bỏ qua một thay đổi cấu hình trước đó hoặc đánh giá sai lúc khách hàng bắt đầu bị ảnh hưởng. Nếu chỉ dùng incident ticket, timeline có thể thiếu những sự kiện kỹ thuật quan trọng vì ticket thường được cập nhật thủ công sau khi sự việc xảy ra. Nếu chỉ dùng log, nhóm có thể bỏ qua góc nhìn của người dùng hoặc các quyết định được đưa ra trong bridge.

**Tái dựng timeline là quá trình thu thập, chuẩn hóa, liên kết, đối chiếu và diễn giải bằng chứng để mô tả điều gì đã xảy ra, khi nào, ở đâu, ai/điều gì ghi nhận và mức độ chắc chắn ra sao.** Timeline tốt giữ được nguồn gốc dữ liệu, phân biệt fact với hypothesis, thể hiện khoảng bất định và cho phép người khác truy ngược về evidence gốc.

Bài thuộc chương **Phân tích sau sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **tái dựng dòng thời gian từ nhiều nguồn bằng chứng** để post-incident analysis có thể kiểm chứng, công bằng và hữu ích cho cải tiến hệ thống.

> **Nguyên tắc:** Giữ nguyên evidence gốc; ghi rõ nguồn, thời điểm, cách thu thập và mọi phép biến đổi. Chuẩn hóa để so sánh được nhưng không xóa timestamp ban đầu. Một sự kiện xuất hiện trước sự kiện khác không tự chứng minh nó gây ra sự kiện kia.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định câu hỏi điều tra và phạm vi timeline cần tái dựng.
2. Thu thập bằng chứng từ monitoring, logs, traces, deployment, audit, paging, incident records, ticket, support và nhân chứng.
3. Phân biệt event time, observed time, ingestion time, processing time, recorded time và report time.
4. Chuẩn hóa timezone, clock skew, precision và timestamp uncertainty mà vẫn giữ dữ liệu gốc.
5. Liên kết sự kiện bằng incident ID, request/trace ID, deployment ID, transaction ID và các khóa tương quan.
6. Đánh giá provenance, độ tin cậy, tính toàn vẹn, tính đầy đủ và giới hạn của từng nguồn.
7. Xử lý timestamp mâu thuẫn, event đến trễ, duplicate, missing data và out-of-order records.
8. Xây dựng timeline có confidence, evidence reference và phân biệt fact, inference, hypothesis.
9. Phân biệt chronology với causality, trigger, contributing factor và detection gap.
10. Viết incident narrative, decision log và postmortem timeline có thể audit.
11. Bảo vệ dữ liệu nhạy cảm và chain of custody khi evidence có yêu cầu forensic.
12. Thực hành tái dựng timeline qua case study, template và Game Day.

## 1. Timeline trả lời câu hỏi nào?

Timeline không phải danh sách mọi log line. Nó là mô hình sự kiện được chọn để trả lời các câu hỏi quan trọng của incident review.

### Câu hỏi điều tra

- Tác động bắt đầu lúc nào và có thể xác định trong khoảng nào?
- Hệ thống nào phát tín hiệu đầu tiên?
- Alert được tạo, gửi, nhận và acknowledge lúc nào?
- Thay đổi nào diễn ra trước, trong hoặc sau khi impact bắt đầu?
- Request/user journey đi qua những service nào?
- Dependency nào bắt đầu chậm hoặc lỗi?
- Ai đưa ra quyết định nào, dựa trên bằng chứng gì?
- Mitigation được thực hiện lúc nào và khi nào được xác minh hiệu quả?
- Service recovery và business recovery xảy ra lúc nào?
- Tác động có tái phát hoặc lan sang cohort khác không?
- Điều gì đã biết ở từng thời điểm, và điều gì chỉ được biết sau này?

### Chọn phạm vi

Timeline có thể bao phủ:
- một incident tổng thể;
- một service hoặc dependency;
- một user journey;
- một transaction hoặc workflow;
- một change/deployment;
- một region/tenant/cohort;
- một response episode;
- một security/forensic investigation.

Đặt scope trước khi thu thập. Nếu scope quá rộng, timeline sẽ ngập dữ liệu không liên quan; nếu quá hẹp, có thể bỏ qua dependency hoặc quyết định quan trọng.

## 2. Timeline, evidence log và narrative khác nhau thế nào?

| Artifact | Mục đích | Nội dung |
| --- | --- | --- |
| **Evidence inventory** | Liệt kê nguồn bằng chứng đã thu. | File/query/reference, owner, retention, integrity, access. |
| **Evidence log** | Theo dõi từng artifact và thao tác xử lý. | Collected at, collected by, source, checksum, location, transformations. |
| **Event timeline** | Sắp xếp các sự kiện liên quan theo thời gian. | Event time, description, source, confidence, correlation. |
| **Decision log** | Ghi quyết định và authority. | Decision, options, approver, rationale, conditions, outcome. |
| **Incident narrative** | Giải thích diễn biến dễ hiểu. | Bối cảnh, chuỗi sự kiện, impact, response, recovery. |
| **Causal analysis** | Đánh giá vì sao sự kiện xảy ra. | Mechanisms, conditions, contributing factors, evidence, uncertainty. |

Các artifact liên kết với nhau nhưng không thay thế nhau. Timeline ghi sự kiện; narrative giải thích diễn biến; causal analysis đưa ra lập luận về cơ chế và điều kiện góp phần.

## 3. Các loại nguồn bằng chứng

| Nguồn | Bằng chứng thường cung cấp | Giới hạn cần biết |
| --- | --- | --- |
| **Metrics/monitoring** | Error rate, latency, saturation, availability, SLO burn. | Sampling, aggregation window, scrape delay, labels. |
| **Logs** | Exceptions, request outcomes, application state, audit messages. | Clock skew, sampling, retention, parsing, missing context. |
| **Distributed traces** | Request path, span timing, dependency latency, trace IDs. | Sampling, missing spans, clock alignment, partial traces. |
| **Deployment/change system** | Build, rollout, config/feature flag, approval, rollback. | Planned time khác execution time; control plane có thể trễ. |
| **Infrastructure/orchestrator events** | Pod/node/VM lifecycle, scheduling, restart, scaling. | Event retention, event aggregation, controller semantics. |
| **Database/ledger** | Commit, transaction state, locks, replication, audit. | Source of truth, timezone, transaction commit vs request time. |
| **Queue/stream platform** | Publish, delivery, consume, ack, offset, lag. | Broker timestamp khác event occurrence; replay/duplicate. |
| **Alert/on-call platform** | Firing, route, delivery, acknowledgement, escalation. | Provider accepted không nhất thiết là device received. |
| **Incident system** | Declare, role assignment, decisions, mitigation, resolve. | Manual entry có thể muộn so với sự kiện thực. |
| **Chat/bridge/meeting notes** | Handoff, hypothesis, decision, status, human context. | Message time không chứng minh action đã hoàn tất. |
| **Support/customer reports** | User-visible symptoms, affected cohort, reported onset. | Onset thường ước lượng; report có thể duplicate. |
| **External provider status** | Outage notice, API status, support response. | Provider timestamp/description có thể coarse hoặc cập nhật sau. |
| **Operator terminal/audit** | Command, actor, target, exit/result, change record. | Command chạy không chứng minh outcome mong muốn. |
| **Business records** | Order, payment, inventory, entitlement, workflow outcome. | Eventual consistency, correction, reconciliation. |

Không có một nguồn duy nhất đúng cho mọi event. Chọn nguồn theo semantics của câu hỏi: deployment audit cho rollout thực tế; ledger cho trạng thái tài chính; alert manager cho alert firing; incident system cho declaration; user transaction evidence cho impact.

## 4. Xác định event taxonomy trước khi ghép timeline

Dùng event types có tên và semantics ổn định.

| Event type | Mô tả | Ví dụ |
| --- | --- | --- |
| impact_started | User/service bắt đầu chịu tác động. | Transaction đầu tiên fail theo SLI. |
| signal_observed | Monitor nhìn thấy tín hiệu. | Error ratio vượt threshold trong sample. |
| alert_fired | Rule phát cảnh báo. | Alert lifecycle chuyển sang firing. |
| notification_delivered | Notification được gửi thành công theo receipt semantics. | Paging provider ghi delivered. |
| acknowledged | Responder acknowledge alert. | On-call ack event. |
| incident_declared | Incident được khai báo chính thức. | Incident record opened. |
| change_executed | Thay đổi được thực hiện. | Rollout/rollback/config update. |
| mitigation_applied | Biện pháp giảm tác động được triển khai. | Traffic chuyển region. |
| mitigation_verified | Tác động giảm theo tiêu chí. | SLI/synthetic pass qua window. |
| service_recovered | Service đạt recovery criteria kỹ thuật. | Error rate và latency đạt target. |
| business_recovered | Hành trình/trạng thái nghiệp vụ được xác minh. | Payment/order reconciliation pass. |
| impact_recurred | Tác động tái diễn. | Error spike trở lại ở region B. |

Event taxonomy phải hỗ trợ event types đặc thù domain, nhưng không đặt tên khác nhau cho cùng một semantics ở các service mà không có mapping.

## 5. Phân biệt các loại timestamp

Một record có thể chứa nhiều timestamp. Đừng giả định field tên timestamp luôn có nghĩa giống nhau.

| Timestamp | Ý nghĩa |
| --- | --- |
| **Occurred/event time** | Khi sự kiện xảy ra tại source. |
| **Observed time** | Khi agent/monitor quan sát được sự kiện. |
| **Ingestion/received time** | Khi pipeline nhận dữ liệu. |
| **Processing time** | Khi pipeline xử lý/đưa vào index. |
| **Recorded time** | Khi người/hệ thống ghi event vào incident/ticket. |
| **Delivery time** | Khi notification tới endpoint/channel theo receipt. |
| **Acknowledgement time** | Khi responder acknowledge. |
| **Report time** | Khi dashboard/report tổng hợp hoặc publish. |

### Ví dụ

Exception xảy ra lúc 10:01:58 theo app clock, collector nhận lúc 10:02:07, index hoàn tất lúc 10:02:10 và scribe ghi vào incident timeline lúc 10:09. Nếu dùng recorded time làm event time, timeline sẽ làm exception trông như xảy ra sau alert hoặc sau mitigation.

### Quy tắc

- Lưu raw timestamp và field name gốc.
- Lưu normalized UTC timestamp riêng.
- Giữ ingestion/processing timestamp để đo pipeline delay.
- Ghi source clock và timezone/offset.
- Không thay thế event time bằng record time khi source cung cấp event time đáng tin.
- Nếu timestamp là manual estimate, gắn nhãn estimated.

## 6. Chuẩn hóa timezone và định dạng thời gian

### Quy ước lưu trữ

- Dùng UTC cho timestamp chuẩn khi có thể.
- Lưu offset/timezone gốc nếu source cung cấp.
- Hiển thị theo timezone thống nhất của incident record hoặc audience.
- Dùng định dạng ISO 8601 có offset.
- Ghi precision thực tế (seconds, milliseconds, microseconds).
- Không trộn local time không offset với UTC.

### Ví dụ

~~~text
Raw source: 2026-12-01 10:02:11 +07:00
Normalized: 2026-12-01T03:02:11Z
Display ICT: 2026-12-01 10:02:11 ICT
~~~

Đây là cùng một thời điểm. Timeline cần ghi rõ timezone hiển thị để tránh lệch bảy giờ khi ghép dữ liệu từ hệ thống quốc tế.

### Daylight saving time

Nếu nguồn nằm ở vùng có daylight saving time, lưu timestamp có offset cụ thể hoặc UTC; không chỉ ghi tên giờ địa phương. Khi chuyển đổi, dùng timezone database đáng tin và giữ raw value để có thể tái dựng.

## 7. Clock skew, drift và độ chính xác

Các máy có thể không đồng bộ hoàn toàn. Node A nhanh 35 giây, database chậm 12 giây, collector đúng gần UTC. Log sort theo timestamp thô có thể làm một response xuất hiện trước request.

### Phân biệt

- **Precision:** độ chi tiết của giá trị timestamp.
- **Accuracy:** timestamp gần thời điểm thật đến mức nào.
- **Resolution:** bước thời gian nhỏ nhất mà source có thể ghi.
- **Clock offset:** độ lệch giữa clock source và reference.
- **Clock drift:** độ lệch thay đổi theo thời gian.
- **Uncertainty:** khoảng sai số có thể có.

Timestamp có sáu chữ số thập phân không chứng minh clock chính xác tới microsecond.

### Cách kiểm tra

- NTP/chrony status và sync history;
- host/VM/container clock source;
- provider timestamp semantics;
- database commit time;
- trace context và span timing;
- broker sequence/offset;
- known clock correction events.

Không tự cộng/trừ một offset suy đoán cho toàn bộ incident nếu chưa xác định offset theo host và khoảng thời gian. Ghi uncertainty và dùng các mốc độc lập để đối chiếu.

## 8. Liên kết sự kiện bằng correlation identifiers

Timestamp gần nhau chưa đủ để khẳng định hai record thuộc cùng một request hoặc incident.

### Identifier hữu ích

- incident ID;
- alert fingerprint/alert ID;
- trace ID/span ID;
- request ID/correlation ID;
- transaction/business intent ID;
- order/payment/provider reference;
- deployment/change ID;
- pod/container/host/node identity;
- queue topic/partition/offset/message ID;
- tenant/region/service/operation;
- actor/user/service identity trong audit.

### Quy tắc correlation

- Ưu tiên stable IDs được truyền xuyên suốt workflow.
- Giữ ID gốc của từng hệ thống.
- Ghi mapping giữa external ID và internal ID.
- Không dùng raw PII làm correlation key nếu có tokenized/pseudonymous ID phù hợp.
- Nếu correlation chỉ dựa trên thời gian/service/cohort, ghi rõ đó là inferred linkage.
- Không ghép hai event chỉ vì cùng message text.

### Ví dụ

Request req-83 có trace tr-21, gọi checkout-api → payment-adapter → provider. Log ứng dụng và trace có thể nối bằng trace ID; payment provider có reference riêng pay-992; business ledger có transaction ID txn-54. Bảng mapping giúp đi từ request tới payment outcome mà không cần lộ thông tin khách hàng.

## 9. Provenance: biết bằng chứng đến từ đâu

Provenance trả lời: ai tạo evidence, hệ thống nào ghi, thu thập khi nào, bằng cách nào, có biến đổi gì và hiện lưu ở đâu?

### Metadata tối thiểu

| Field | Ý nghĩa |
| --- | --- |
| evidence_id | ID duy nhất của artifact/event. |
| source_system | Hệ thống phát sinh dữ liệu. |
| source_record_id | ID gốc trong hệ thống. |
| collected_at | Thời điểm thu thập. |
| collected_by | Người/service thu thập. |
| event_time_raw | Timestamp gốc. |
| event_time_utc | Timestamp chuẩn hóa. |
| ingested_at | Thời điểm pipeline nhận. |
| correlation_ids | IDs liên kết. |
| integrity_ref | Checksum/hash hoặc audit reference nếu phù hợp. |
| location/access | Vị trí lưu và quyền truy cập. |
| transformations | Parsing, redaction, timezone conversion, filtering. |
| quality/confidence | Verified, corroborated, estimated, disputed. |

Provenance giúp reviewer biết timeline có thể tái tạo từ evidence gốc hay chỉ dựa trên bản tóm tắt đã chỉnh sửa.

## 10. Bảo toàn evidence và chain of custody

Không phải incident nào cũng cần forensic chain of custody nghiêm ngặt. Tuy nhiên, khi có nghi vấn security, data exposure, fraud, legal hold hoặc yêu cầu audit, việc thu thập và xử lý evidence cần theo quy trình chuyên trách.

### Thực hành an toàn

- Ghi người thu thập, thời điểm, công cụ và lý do.
- Giữ bản gốc ở nơi có quyền hạn chế.
- Tạo working copy cho phân tích; không chỉnh sửa bản gốc.
- Tạo checksum/hash theo policy và lưu kết quả.
- Ghi mọi lần truy cập, sao chép, chuyển vị trí hoặc redaction.
- Đồng bộ clock và ghi uncertainty.
- Bảo vệ credentials, PII, payment data và secrets.
- Chuyển Security/Legal/Privacy Owner khi evidence có yêu cầu forensic.
- Không reboot/kill process hoặc xóa dữ liệu volatile trước khi đánh giá nhu cầu bảo toàn evidence, trừ khi containment khẩn được quyết định theo policy.

### Khi evidence nhạy cảm

Timeline executive có thể chỉ giữ reference tới artifact restricted. Không copy raw memory dump, customer records, token hoặc exploit details vào postmortem phổ biến rộng.

## 11. Đánh giá độ tin cậy của nguồn

Không có nguồn nào luôn chính xác. Độ tin cậy phụ thuộc event semantics, instrumentation, retention, clock, integrity và cách thu thập.

| Nguồn | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| Automated audit event | Có actor, action, timestamp và ID. | Clock/source semantics có thể lệch; retention. |
| Metrics backend | Trend và aggregation nhất quán. | Sampling/window, labels, missing series. |
| Application logs | Context và error details. | Sampling, clock, buffer, duplicate. |
| Trace | Liên kết request/dependency. | Partial trace, sampling, clock across hosts. |
| Database commit/audit | Trạng thái đã commit. | Transaction semantics, replication delay. |
| Incident timeline | Quyết định/role/status. | Manual entry có thể muộn hoặc thiếu. |
| Chat message | Context và trao đổi tức thời. | Message không chứng minh action/decision hoàn tất. |
| Human recollection | Giải thích context không có trong telemetry. | Memory, estimate, hindsight bias. |
| Customer report | User-visible impact. | Report time khác onset; cohort selection bias. |

### Confidence labels

- **Verified:** event được ghi bởi source có semantics rõ và audit được.
- **Corroborated:** nhiều nguồn độc lập hỗ trợ cùng sự kiện/khoảng thời gian.
- **Estimated:** có phương pháp ước lượng nhưng chưa có timestamp chính xác.
- **Inferred:** suy ra từ chuỗi evidence; cần nêu logic.
- **Disputed:** nguồn mâu thuẫn chưa giải quyết.
- **Unknown:** chưa đủ bằng chứng.

Không tạo một con số confidence phần trăm nếu không có mô hình đánh giá được định nghĩa. Nhãn và lý do thường minh bạch hơn.

## 12. Thu thập evidence theo thứ tự ưu tiên

Một số evidence có retention ngắn hoặc dễ mất khi process/container thay thế.

### Ưu tiên thu thập

1. Incident timeline, alert history và decision/communication log.
2. Monitoring snapshots, SLI windows, metrics và dashboard query references.
3. Logs hiện có, including previous container logs nếu có.
4. Traces và request/business correlation IDs.
5. Deployment, config, feature flag và change audit.
6. Orchestrator/node events và infrastructure audit.
7. Queue offsets, message IDs, retry/DLQ và consumer state.
8. Database/ledger/audit records theo quyền.
9. Customer/support reports và provider status history.
10. Process/host volatile evidence khi có câu hỏi cụ thể và được phép.
11. Operator commands, approvals, terminal/audit records.
12. Reconciliation và recovery verification evidence.

Thứ tự có thể thay đổi theo incident. Nếu nghi security compromise, Security Incident Lead quyết định evidence priority và containment. Nếu nghi data corruption, Data/DB Owner ưu tiên snapshot/audit/transaction state.

### Ghi lại khoảng trống

Nếu log đã hết retention, trace không được sample hoặc event bị mất, ghi rõ:
- nguồn thiếu;
- khoảng thời gian thiếu;
- lý do nếu biết;
- tác động tới kết luận;
- cách cải thiện observability/retention.

Không bịa timestamp để lấp gap.

## 13. Dựng timeline từ raw events

### Quy trình thực hành

1. Chọn incident ID và scope.
2. Viết câu hỏi cần trả lời.
3. Liệt kê event types liên quan.
4. Xác định nguồn authoritative/corroborating cho mỗi type.
5. Thu raw records và metadata provenance.
6. Chuẩn hóa timezone và lưu raw timestamp.
7. Kiểm tra clock skew/uncertainty.
8. Nối record bằng correlation IDs.
9. Deduplicate event theo ID/semantics, giữ audit.
10. Sắp xếp theo normalized event time, không phải ingestion time.
11. Gắn confidence/quality flag.
12. Đánh dấu gaps, contradictions và intervals.
13. Tạo timeline dễ đọc, link về evidence.
14. Review độc lập với owner nguồn và incident participants.
15. Chốt narrative/causal hypotheses riêng khỏi timeline facts.

### Mermaid: evidence-to-timeline workflow

~~~mermaid
flowchart TD
    A["Define incident questions and scope"] --> B["Collect raw evidence"]
    B --> C["Record provenance and integrity"]
    C --> D["Normalize timestamps and clocks"]
    D --> E["Correlate IDs and deduplicate"]
    E --> F["Build event timeline"]
    F --> G["Mark confidence, gaps and conflicts"]
    G --> H["Cross-check with source owners"]
    H --> I["Publish timeline with evidence links"]
    I --> J["Separate chronology from causal analysis"]
~~~

## 14. Xử lý timestamp mâu thuẫn

Ví dụ:
- deployment audit nói rollout hoàn tất 09:58;
- orchestrator event ghi Pod mới Ready 10:00;
- application log ghi version mới từ 09:59:40;
- release tool ghi deploy finished 09:57 do clock nhanh 2 phút.

Không chọn timestamp “có vẻ hợp lý” mà không giải thích.

### Quy trình giải quyết

1. Xác nhận mỗi timestamp đang mô tả event gì: command started, controller accepted, rollout complete hay process loaded version.
2. Kiểm tra raw timezone/offset và clock source.
3. Xác định planned time hay actual event time.
4. So audit IDs, rollout revision, pod UID, image digest và application version.
5. Tìm corroborating event độc lập.
6. Tính interval nếu offset không xác định chính xác.
7. Gắn disputed/estimated cho tới khi có bằng chứng.
8. Ghi quyết định chọn timestamp nào cho metric và tại sao.

### Ví dụ bảng conflict

| Event | Source A | Source B | Cách xử lý |
| --- | --- | --- | --- |
| Rollout started | CI 09:55 | Cluster audit 09:57 | Phân biệt pipeline start và cluster apply. |
| New Pod Ready | Controller 10:00 | App log 09:59:40 | Kiểm tra clock offset và container startup. |
| Alert delivered | Paging API accepted 10:04 | SMS receipt 10:05 | Dùng accepted và delivered làm hai event. |
| Mitigation effective | Command 10:15 | SLI stable 10:19 | Applied vs verified. |

## 15. Event đến trễ, duplicate và out-of-order

### Late-arriving events

Event có thể đến pipeline muộn do buffer, retry hoặc network partition. Lưu cả:
- occurred_at;
- observed_at;
- ingested_at;
- processed_at.

Sắp xếp chronology theo event semantics/time đã chuẩn hóa; dùng ingestion delay như thông tin riêng.

### Duplicate events

Một alert webhook có thể được gửi nhiều lần. Deduplicate theo stable event ID hoặc fingerprint có semantics rõ. Giữ số lần gửi/attempt để phân tích reliability.

### Out-of-order events

Mitigation verified có thể được ingest trước mitigation applied do pipeline delay. Không đảo quan hệ nhân quả theo thứ tự record đến. Dùng event time và causal reference; nếu chưa rõ, gắn uncertainty.

### Corrections

Khi sửa timestamp hoặc event description:
- giữ old value;
- ghi new value;
- ghi reason/source;
- ghi actor/approver;
- ghi changed_at;
- version timeline/report.

Không âm thầm sửa history.

## 16. Tái dựng từ metrics và SLI windows

Metrics thường được aggregate theo scrape interval hoặc time window. Timestamp trên dashboard có thể là bucket boundary, sample time hoặc query evaluation time.

### Cần biết

- scrape/poll interval;
- evaluation interval;
- range window;
- aggregation function;
- step/resolution;
- timezone của dashboard;
- downsampling/retention tier;
- counter reset behavior;
- missing sample/no-data semantics;
- labels và cohort filters.

### Ví dụ

Dashboard hiển thị error ratio tăng ở bucket 10:05–10:10. Điều đó không chứng minh impact bắt đầu đúng 10:05. Có thể request đầu tiên fail lúc 10:02 và aggregation chỉ thể hiện ở bucket tiếp theo. Nếu cần onset chính xác hơn, dùng raw transaction/log evidence hoặc probe bounds.

## 17. Tái dựng từ logs và traces

### Logs

Kiểm tra:
- raw event timestamp;
- logger/host/container identity;
- request/trace/correlation ID;
- severity và event type;
- sampling/drop policy;
- multiline parsing;
- buffer/ship delay;
- previous container logs;
- retention.

Một log exception không tự chứng minh user-visible failure; request có thể retry thành công hoặc exception được xử lý.

### Traces

Kiểm tra:
- trace ID/span ID/parent span;
- service name/version;
- span start/end;
- status/error;
- sampling decision;
- missing child spans;
- cross-host clock assumptions;
- async messaging links.

Một trace bị incomplete không chứng minh dependency chưa chạy. Có thể span bị sampling/drop hoặc async context không được propagate.

### Ghép log và trace

Dùng trace ID và request ID. Nếu không có, ghép theo service/operation/time window chỉ là inference; ghi confidence và tránh khẳng định một log thuộc request cụ thể.

## 18. Tái dựng từ deployment và configuration changes

Một change gần incident thường được xem xét, nhưng temporal proximity không đủ chứng minh causality.

### Thu thập

- commit/build/artifact digest;
- pipeline start/completion;
- approval;
- change request ID;
- deployment target/environment/region;
- rollout revision;
- Pod/VM/container version;
- config/secret/feature flag version;
- rollback start/completion;
- operator/audit actor;
- canary metrics and verification.

### Phân biệt mốc

- CI job started;
- artifact built;
- approval granted;
- deployment requested;
- controller accepted;
- workload updated;
- new process started;
- traffic shifted;
- change verified.

Một deployment có thể “complete” trong CI nhưng traffic chưa chuyển. Timeline nên dùng event phản ánh thay đổi thực sự tại runtime.

## 19. Tái dựng từ database, queue và business evidence

### Database

Phân biệt:
- request received;
- transaction started;
- commit/rollback;
- replication applied;
- read model updated;
- audit record written.

Database query time không nhất thiết là transaction commit time. Dùng transaction/audit IDs và source of truth.

### Queue/stream

Phân biệt:
- event produced;
- broker accepted;
- delivered to consumer;
- processing started;
- side effect committed;
- message acked;
- retry/DLQ;
- offset/checkpoint advanced.

Consumer ack không nhất thiết chứng minh business side effect hoàn tất nếu application semantics khác.

### Business systems

Order, payment, inventory, identity và ledger có thể có eventual consistency. Dùng business IDs và transition history để tái dựng outcome; không chỉ dùng API response timestamp.

## 20. Tái dựng từ chat, bridge và lời kể nhân chứng

Human communication chứa context quan trọng:
- ai phát hiện;
- ai nhận ownership;
- giả thuyết nào được đưa ra;
- decision nào được thông qua;
- vì sao một phương án bị loại;
- handoff và escalation;
- thông tin chưa có trong telemetry.

### Giới hạn

- thời điểm gửi message khác thời điểm hành động;
- message edit/delete có thể thay đổi nội dung;
- người tham gia có thể nhớ sai thứ tự;
- “đã deploy” có thể nghĩa là bắt đầu, hoàn tất hoặc chỉ yêu cầu;
- câu nói giả thuyết có thể bị trích lại như kết luận.

### Cách ghi

- giữ timestamp và link/reference tới message/meeting note;
- ghi speaker/role;
- phân biệt quote, paraphrase và recollection;
- hỏi lại để xác định event semantics;
- gắn confidence;
- không đưa nội dung privileged/nhạy cảm vào audience rộng.

Lời kể là evidence có giá trị nhưng nên được corroborate khi có thể.

## 21. Chronology không phải causality

Đây là một sai lầm phổ biến trong post-incident analysis.

Nếu deploy xảy ra trước incident, điều đó chỉ cho biết thứ tự. Để lập luận deploy góp phần gây incident, cần cơ chế hợp lý và evidence liên kết.

### Phân biệt

- **Temporal precedence:** A xảy ra trước B.
- **Correlation:** A và B thay đổi cùng nhau hoặc xuất hiện liên quan.
- **Trigger:** sự kiện kích hoạt failure mode trong điều kiện cụ thể.
- **Contributing factor:** điều kiện làm xác suất/tác động tăng.
- **Root cause/causal mechanism:** cơ chế giải thích cách failure xảy ra; một incident có thể có nhiều điều kiện.
- **Coincidence:** sự kiện gần nhau nhưng không có liên hệ được chứng minh.

### Câu hỏi kiểm tra giả thuyết

1. Có cơ chế kỹ thuật/nghiệp vụ nào nối A với B?
2. Evidence nào xác nhận cơ chế đó?
3. Có service/region/cohort không chịu change nhưng vẫn lỗi?
4. Có change khác cùng thời điểm?
5. Khi rollback/mitigation, symptom có thay đổi theo dự đoán?
6. Có alternative hypothesis phù hợp evidence hơn?
7. Timeline có khoảng trống khiến ta bỏ sót sự kiện?
8. Điều gì sẽ bác bỏ giả thuyết hiện tại?

Không dùng “xảy ra sau deploy” thay cho causal analysis.

## 22. Từ timeline tới causal graph

Timeline thể hiện thứ tự; causal graph thể hiện các quan hệ giả định hoặc được hỗ trợ bởi evidence.

~~~mermaid
flowchart TD
    A["Connection pool limit changed"] --> B["Pool saturation"]
    C["Traffic burst"] --> B
    B --> D["Request queue grows"]
    D --> E["Checkout latency rises"]
    E --> F["Timeouts and user impact"]
    G["Alert pending window"] --> H["Detection later"]
    F --> H
~~~

Sơ đồ minh họa nhiều điều kiện có thể cùng góp phần. Mỗi mũi tên cần evidence hoặc phải được đánh dấu hypothesis. Không biến causal graph thành sự thật chỉ vì nó dễ nhìn.

### Evidence mapping

| Hypothesis/edge | Evidence hỗ trợ | Evidence phản bác/thiếu | Confidence |
| --- | --- | --- | --- |
| Pool saturation → queue growth | Pool utilization và wait time tăng trước latency. | Một region không có metric pool. | Corroborated, coverage gap. |
| Queue growth → timeout | Trace spans và request timeout cùng tăng. | Một số trace sampled out. | Supported. |
| Deploy → pool limit changed | Config audit và revision ID. | Cần xác nhận config loaded ở mọi replica. | Inferred/partial. |

## 23. Xử lý khoảng trống và mức độ bất định

Không phải mọi sự kiện đều có timestamp chính xác.

### Dạng uncertainty

- interval: xảy ra giữa last-known-good và first-known-bad;
- approximate: người dùng/responder ước lượng;
- clock uncertainty: source clock lệch trong một khoảng;
- missing: không có event;
- disputed: hai nguồn mâu thuẫn;
- partial: chỉ có một phần workflow/trace;
- inferred: suy từ chuỗi event khác.

### Timeline nên thể hiện

- 10:00:00–10:01:00: impact onset interval;
- khoảng 10:05: responder recollection, approximate;
- 10:02:11Z ± 20s: clock uncertainty;
- unknown: event chưa xác định;
- disputed: sources disagree.

Không biến interval thành điểm timestamp chính xác để làm phép tính dễ hơn mà không ghi rõ phương pháp.

## 24. Evidence matrix và confidence

### Evidence matrix mẫu

| Claim/event | Source | Raw reference | Time quality | Corroboration | Confidence |
| --- | --- | --- | --- | --- | --- |
| Impact began | Business transaction | Query ref Q1 | Interval 10:00–10:02 | Synthetic probe | Corroborated |
| Deploy completed | Cluster audit | Event ID E2 | UTC, verified | CI revision | Verified |
| Alert fired | Alert manager | Alert ID A3 | UTC, verified | On-call platform | Verified |
| Responder engaged | Incident bridge | Meeting ref M4 | Approximate | Incident timeline | Estimated |
| Business recovered | Ledger/reconciliation | Report R5 | UTC, verified | Business Owner | Verified |

### Claim phải truy được về evidence

Một câu trong postmortem như “database connection pool bị cạn lúc 10:02” cần link tới:
- metric/query hoặc log;
- service/instance scope;
- event time/ingestion time;
- threshold/definition;
- source owner;
- confidence.

Nếu chỉ là giả thuyết, viết “evidence hiện tại cho thấy…” hoặc “một giả thuyết đang kiểm tra là…”.

## 25. Timeline chuẩn cho incident review

### Mẫu bảng

| Time UTC | Time ICT | Event | Service/scope | Source/reference | Confidence | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 03:00:12 | 10:00:12 | First failed transaction | checkout/region A | Business event B1 | Verified | Impact evidence. |
| 03:01:00 | 10:01:00 | Error ratio observed | checkout | Metrics M1 | Verified | Bucket/window noted. |
| 03:04:00 | 10:04:00 | Alert fired | checkout | Alert A1 | Verified | Rule v3. |
| 03:05:00 | 10:05:00 | Responder acknowledged | on-call | Ack P1 | Verified | Human ack. |
| 03:08:00 | 10:08:00 | Incident declared | incident | INC-801 | Verified | IC assigned. |
| 03:18:00 | 10:18:00 | Traffic shifted | region A → B | Change C1 | Verified | Mitigation applied. |
| 03:22:00 | 10:22:00 | SLI verified | checkout | Query M2 | Corroborated | Mitigation effective. |
| 03:30:00 | 10:30:00 | Business recovery verified | checkout | Recon R1 | Verified | Pending transactions checked. |

Mốc trong ví dụ là giả định. Giữ cột UTC và ICT rõ ràng; không trộn hai timezone trong một cột timestamp.

### Timeline event record dạng YAML

~~~yaml
event_id: "EV-801-001"
incident_id: "INC-801"
event_type: "impact_started"
description: "First verified failed checkout transaction"
service: "checkout-api"
scope:
  region: "region-a"
  operation: "create-order"
time:
  raw: "2026-12-01T10:00:12+07:00"
  occurred_at_utc: "2026-12-01T03:00:12Z"
  observed_at_utc: "2026-12-01T03:00:14Z"
  ingested_at_utc: "2026-12-01T03:00:18Z"
time_quality: "verified"
source:
  system: "business-events"
  record_id: "B1"
  owner: "Checkout Data Owner"
correlation:
  request_id: "req-83"
  trace_id: "tr-21"
  transaction_id: "txn-54"
evidence_ref: "restricted://evidence/EV-801-001"
transformations:
  - "Timezone normalized to UTC; raw value retained"
confidence: "corroborated"
notes: "No customer PII copied into the timeline"
~~~

## 26. Ví dụ tái dựng một incident từ nhiều nguồn

Giả sử checkout có lỗi tăng sau một change. Các nguồn thu được:

| Nguồn | Record | Timestamp | Ý nghĩa ban đầu |
| --- | --- | --- | --- |
| Change audit | CH-44 | 09:56 | Config update được apply. |
| Cluster event | EV-1 | 09:58 | Pod template revision thay đổi. |
| App log | LG-9 | 10:00:17 | Connection pool warning. |
| Business event | TX-7 | 10:00:24 | First failed order attempt. |
| Metrics | MT-2 | 10:01 | Error ratio tăng trong bucket. |
| Alert manager | AL-5 | 10:04 | Alert firing. |
| Paging platform | PG-2 | 10:04:08 | Notification delivered. |
| Incident record | INC-801 | 10:08 | Incident declared. |
| Change audit | CH-45 | 10:18 | Rollback executed. |
| Metrics/synthetic | MT-8 | 10:22 | Technical recovery verified. |
| Ledger reconciliation | RC-1 | 10:31 | Business transactions reconciled. |

### Cách phân tích

1. Change audit và cluster event cho thấy config update đã được apply trước impact.
2. App warning xuất hiện trước business failure, nhưng cần kiểm tra có cùng pool/replica/region không.
3. Business event là bằng chứng trực tiếp cho user impact; metric bucket chỉ cho biết aggregate trend.
4. Alert firing xảy ra sau impact; notification delivery và acknowledgement là các mốc riêng.
5. Rollback executed lúc 10:18 là mitigation applied; metrics/synthetic verified lúc 10:22.
6. Business reconciliation lúc 10:31 xác nhận trạng thái giao dịch; service recovery và business recovery khác nhau.
7. Để kết luận config change gây pool saturation, cần xác nhận config thực sự được load, pool limit thay đổi và cơ chế dẫn tới warning/timeout.

### Timeline kết luận có thể ghi

- 09:56 — Config update applied (verified).
- 09:58 — New workload revision observed (verified).
- 10:00:17 — Pool warning logged (verified; scope to confirm).
- 10:00:24 — First failed order evidence (verified).
- 10:01 — Aggregate error ratio increased (verified; bucket resolution 1 minute).
- 10:04 — Alert fired (verified).
- 10:04:08 — Notification delivered (verified).
- 10:08 — Incident declared (verified).
- 10:18 — Rollback executed (verified).
- 10:22 — Technical recovery verified (corroborated).
- 10:31 — Business reconciliation verified (verified).

### Điều chưa thể kết luận

Timeline hỗ trợ giả thuyết config change có liên quan, nhưng chưa đủ một mình chứng minh causal mechanism. Cần thêm config diff, runtime-loaded value, pool utilization, request traces và đối chiếu region/replica.

## 27. Phân biệt fact, inference, hypothesis và decision

| Loại | Cách ghi | Ví dụ |
| --- | --- | --- |
| **Fact** | Điều có evidence trực tiếp. | Alert fired lúc 10:04 theo event ID A5. |
| **Inference** | Kết luận suy ra từ nhiều facts. | Pool saturation có thể đã góp phần làm timeout tăng. |
| **Hypothesis** | Giải thích đang được kiểm tra. | Config mới có thể giảm connection limit. |
| **Decision** | Lựa chọn được người có authority thông qua. | IC/approver phê duyệt rollback revision R42. |
| **Unknown** | Chưa đủ evidence. | Không xác định được impact onset chính xác. |
| **Correction** | Sửa thông tin cũ có audit. | Timestamp đã điều chỉnh sau khi xác minh clock offset. |

Không để hypothesis trong timeline trông giống fact. Nếu giả thuyết bị bác bỏ, giữ lại lịch sử và ghi trạng thái bác bỏ; điều đó giúp reviewer hiểu quá trình suy luận.

## 28. Tránh hindsight bias khi tái dựng

Sau khi biết root cause, mọi dấu hiệu cũ có thể trông hiển nhiên. Nhưng responder tại thời điểm đó không có toàn bộ thông tin hậu nghiệm.

### Cách tái dựng theo known-at-the-time

Với mỗi decision:
- thời điểm quyết định;
- người/role đưa ra;
- facts đã có lúc đó;
- hypotheses đang được cân nhắc;
- unknowns;
- lựa chọn khả thi;
- risk/guardrail;
- kết quả quan sát sau quyết định.

### Ví dụ

Không viết: “Đội đã bỏ qua cảnh báo pool saturation rõ ràng.”

Viết: “Tại 10:02, dashboard hiển thị warning ở một replica nhưng chưa có alert actionable; đội đang xử lý error spike và chưa xác định warning có cùng phạm vi. Sau khi đối chiếu trace và pool metrics, warning được xác định là dấu hiệu sớm của cùng failure mode.”

Đánh giá quyết định theo thông tin có sẵn tại thời điểm đó, không theo kết quả biết sau incident.

## 29. Privacy, access control và redaction

Timeline có thể chứa:
- customer IDs;
- email/phone;
- payment references;
- auth tokens/session IDs;
- hostnames/internal topology;
- vulnerability details;
- employee names;
- legal/security investigation context.

### Quy tắc

- Chỉ giữ identifier cần thiết; dùng pseudonymous/correlation IDs khi phù hợp.
- Không copy secret/token vào timeline.
- Link tới evidence restricted thay vì nhúng raw content.
- Phân quyền theo audience và purpose.
- Redact working copy, giữ bản gốc theo policy.
- Ghi ai thực hiện redaction và lý do.
- Tuân thủ retention/legal hold/security policy.
- Không gửi raw evidence vào postmortem công khai hoặc channel rộng.

## 30. Review timeline với source owners và incident participants

Trước khi dùng timeline làm cơ sở cho postmortem:
- Service Owner xác nhận event semantics và service scope.
- Observability Owner xác nhận query/window/sampling.
- Platform/DB/Queue Owner xác nhận audit/event timestamps.
- On-call Owner xác nhận delivery/ack semantics.
- Business/Data Owner xác nhận impact và transaction outcome.
- IC/Scribe xác nhận decision/role/incident lifecycle.
- Security/Legal review evidence nếu có yêu cầu đặc biệt.

Review không phải để buộc mọi người đồng ý với một câu chuyện. Nếu còn bất đồng, ghi disputed claim, evidence hai phía và việc cần làm để giải quyết.

## 31. Cách viết incident narrative từ timeline

Một narrative tốt mô tả:
1. bối cảnh service và change liên quan;
2. impact onset và detection;
3. phạm vi/cohort;
4. điều tra và hypotheses tại từng thời điểm;
5. mitigation và bằng chứng xác minh;
6. service/business recovery;
7. các unknowns và residual impact;
8. causal findings ở phần riêng.

### Mẫu narrative ngắn

“Lúc 09:56 ICT, config revision R42 được apply lên checkout-api. Evidence business cho thấy request create-order đầu tiên thất bại lúc 10:00:24 ICT ở region A. Error ratio aggregate tăng trong bucket 10:01; alert firing lúc 10:04 và notification tới on-call lúc 10:04:08. Incident được khai báo lúc 10:08. Nhóm phát hiện pool warning ở một số replica và kiểm tra runtime config; rollback R42 được thực hiện lúc 10:18. Technical SLI và synthetic journey ổn định trong cửa sổ xác minh lúc 10:22; reconciliation transaction hoàn tất lúc 10:31. Mối liên hệ giữa R42 và pool saturation đang được xác minh bằng config diff và runtime evidence.”

Narrative giữ facts, không khẳng định nguyên nhân khi evidence chưa đủ.

## 32. Anti-pattern khi tái dựng timeline

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ dùng incident ticket. | Bỏ lỡ event kỹ thuật và timestamp gốc. | Kết hợp nhiều source theo semantics. |
| Sort theo ingestion time. | Event đến trễ làm sai chronology. | Dùng occurred/event time và giữ ingest time riêng. |
| Ghi một timestamp mà không timezone. | Lệch giờ khi ghép nguồn. | UTC + raw offset + display zone. |
| Tin timestamp có microsecond là chính xác. | Overstate clock accuracy. | Ghi precision và uncertainty. |
| Ghép event chỉ vì gần thời gian. | Correlation sai. | Dùng stable IDs; đánh dấu inferred link. |
| Ghi deployment trước incident là root cause. | Nhầm chronology với causality. | Kiểm tra causal mechanism và alternative hypotheses. |
| Dùng chat message làm bằng chứng command hoàn tất. | Nhầm lời nói với execution. | Kiểm tra audit/command/change result. |
| Bỏ missing data. | Timeline có vẻ chắc chắn giả. | Ghi gap, coverage và impact lên kết luận. |
| Sửa raw evidence trực tiếp. | Mất provenance và auditability. | Giữ original, tạo working copy/correction log. |
| Gộp mitigation applied với verified. | Đánh giá recovery quá sớm. | Ghi riêng action và verification. |
| Đưa hypothesis thành fact. | Postmortem gây blame hoặc sai nguyên nhân. | Fact/inference/hypothesis labels. |
| Đánh giá responder bằng hindsight. | Bỏ qua thông tin có tại thời điểm quyết định. | Reconstruct known-at-the-time context. |

## 33. Bài tập thực hành

### Bài tập A — Clock skew

App log ghi lỗi lúc 10:02:30; database audit ghi commit lúc 10:02:05; trace span kết thúc lúc 10:02:12. App host nhanh 30 giây, DB clock chậm 5 giây. Bạn chuẩn hóa thế nào?

*Gợi ý:* Xác minh offset và thời điểm đo offset; lưu raw + normalized, ghi uncertainty; không chỉ sort timestamp thô. Kiểm tra transaction/request ID và semantics của commit/span.

### Bài tập B — Deployment hay impact onset?

CI báo deploy complete 09:55, cluster revision update 09:58, first failed transaction 10:01. Root cause chưa rõ. Timeline ghi gì?

*Gợi ý:* Ghi ba event riêng với source. Deployment precedes impact nhưng chưa chứng minh causality. Thu config diff/runtime-loaded value và dependency evidence.

### Bài tập C — Alert accepted vs delivered

Paging API accepted notification 10:05; SMS receipt 10:06; responder ack 10:08. Mốc nào dùng?

*Gợi ý:* Giữ provider accepted, delivered và acknowledged thành event riêng; chọn delivery semantics theo metric contract.

### Bài tập D — Trace bị thiếu

Một request timeout nhưng không có trace. Logs cho thấy request ID, database audit có transaction commit. Có thể kết luận request không tới DB không?

*Gợi ý:* Không. Trace sampling/instrumentation có thể thiếu. Dùng request ID, DB transaction/audit và logs; ghi mức confidence.

### Bài tập E — Customer report

Khách hàng nói lỗi bắt đầu “khoảng 15 phút trước” lúc 14:30. Synthetic lần cuối pass 14:18, fail 14:20. Ghi impact onset ra sao?

*Gợi ý:* Lưu report received 14:30, reported onset approximate 14:15, synthetic interval (14:18,14:20]. Không chọn một điểm duy nhất nếu chưa có evidence.

### Bài tập F — Game Day 30 phút

Phân vai IC, Scribe, App Owner, Observability, Platform, DBA, On-call và Business Owner. Người hướng dẫn đưa inject:

1. **Phút 0:** Checkout latency tăng; dashboard hiển thị bucket 10:00–10:05.
2. **Phút 4:** App logs ghi exception 10:01:50 nhưng collector ingest 10:03:20.
3. **Phút 8:** Deployment audit ghi change 09:58; CI ghi complete 09:56.
4. **Phút 12:** Alert fired 10:04; notification provider accepted 10:04:02 nhưng SMS delivered 10:05.
5. **Phút 16:** Scribe ghi incident declared 10:07 theo lời kể; incident system ghi 10:09.
6. **Phút 20:** Rollback command chạy 10:15; service SLI ổn định 10:19.
7. **Phút 24:** Business reconciliation xác nhận lúc 10:28; một tenant còn unknown.
8. **Phút 27:** Team phải dựng timeline có raw/normalized time, confidence, evidence references và gaps.
9. **Phút 30:** IC yêu cầu narrative tách fact, inference, hypothesis và decision.

Đánh giá: nhóm có giữ raw evidence, kiểm tra clock/semantics, nối IDs, xử lý mâu thuẫn và tránh kết luận causality vội vàng không?

## 34. Checklist trước khi phát hành timeline

### Scope và source

- [ ] Incident, service, region, cohort và time window rõ.
- [ ] Câu hỏi điều tra và event taxonomy được xác định.
- [ ] Nguồn authoritative/corroborating cho từng event được ghi.
- [ ] Evidence inventory có source owner và reference.
- [ ] Retention gap và missing source được ghi.

### Timestamp và correlation

- [ ] Raw timestamp được giữ.
- [ ] UTC normalization và display timezone rõ.
- [ ] Event/observed/ingestion/processing/recorded times phân biệt.
- [ ] Clock skew, precision và uncertainty được đánh giá.
- [ ] Stable IDs được dùng để liên kết event.
- [ ] Duplicate/late/out-of-order events được xử lý có audit.

### Interpretation và governance

- [ ] Fact/inference/hypothesis/decision/unknown tách riêng.
- [ ] Confidence và lý do được ghi.
- [ ] Chronology không bị diễn giải thành causality thiếu evidence.
- [ ] Contradictions được giải quyết hoặc giữ trạng thái disputed.
- [ ] Privacy/access/retention được kiểm tra.
- [ ] Source owners/IC/Business Owner review khi phù hợp.
- [ ] Mọi correction có old/new value, reason và actor.
- [ ] Timeline links về evidence gốc và có version.

## 35. Postmortem và cải tiến evidence readiness

Timeline tốt không chỉ giúp kể lại incident. Nó cho thấy observability, audit và incident process đang thiếu gì.

### Câu hỏi hậu kiểm

1. Event quan trọng nào không có timestamp đáng tin?
2. Nguồn nào thiếu retention hoặc bị sampling/drop?
3. Có clock skew hoặc timezone mismatch?
4. Correlation IDs có được truyền qua service/queue/provider?
5. Incident timeline có manual entry quá trễ?
6. Deployment audit có phản ánh runtime-loaded version?
7. Có phân biệt mitigation applied/verified và service/business recovery?
8. Có evidence volatile bị mất sau restart/Pod replacement?
9. Có duplicate/late/out-of-order events?
10. Claim nào còn disputed hoặc inferred?
11. Có privacy/forensic controls phù hợp?
12. Người review có thể tái tạo kết luận từ evidence?
13. Causal graph có mũi tên nào chưa được hỗ trợ?
14. Corrective action nào có thể kiểm chứng?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Không nối được request qua service. | Propagate trace/correlation IDs. | Distributed trace drill. |
| Event time và ingestion time bị trộn. | Chuẩn hóa event schema với timestamp fields riêng. | Inject collector backlog. |
| Clock skew làm sai thứ tự. | NTP/chrony monitoring và clock quality metadata. | Simulate clock offset. |
| Deployment audit không rõ runtime state. | Ghi revision/image/config loaded vào telemetry. | Rollout/rollback exercise. |
| Pod replacement làm mất logs. | Centralized log shipping và previous-log capture runbook. | Delete/replace Pod drill. |
| Timeline dựa vào chat recollection. | Structured decision/action events và Scribe template. | Tabletop timeline reconstruction. |
| Evidence nhạy cảm bị copy rộng. | Restricted evidence store và redacted working copy. | Security/privacy review. |
| Hypothesis thành root cause quá sớm. | Evidence-to-claim mapping và independent review. | Review postmortem sample. |
| Missing data không được ghi. | Evidence inventory và gap register. | Incident with telemetry outage. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép thử lại. Không đổ lỗi cho người ghi timeline; hãy cải thiện event schemas, clocks, retention, correlation, audit và quy trình review.

## Ghi nhớ

**Tái dựng timeline là ghép bằng chứng có provenance, không phải sắp xếp log theo timestamp rồi kể một câu chuyện.** Xác định scope và event taxonomy; thu raw evidence từ monitoring, logs, traces, change/audit, paging, incident records, business systems và nhân chứng. Giữ timestamp gốc, chuẩn hóa UTC có kiểm soát, phân biệt event/observed/ingestion/processing/recorded time và đánh giá clock skew, precision, uncertainty. Liên kết bằng stable correlation IDs; xử lý late, duplicate, out-of-order, missing và disputed records minh bạch. Gắn confidence và link evidence cho từng claim; tách fact, inference, hypothesis, decision và unknown. **Chronology không tự chứng minh causality**: cần cơ chế và evidence, đồng thời xem xét giả thuyết thay thế và thông tin đã có tại thời điểm quyết định. Bảo vệ privacy, chain of custody khi cần và giữ mọi correction có audit để postmortem có thể kiểm chứng, công bằng và dẫn tới cải tiến cụ thể.
