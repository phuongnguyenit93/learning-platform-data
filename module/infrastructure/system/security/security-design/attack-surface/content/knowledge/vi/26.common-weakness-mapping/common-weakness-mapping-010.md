# Logging failure: nhận diện và xử lý khi hệ thống ghi log không đáng tin cậy

**Logging failure** là tình trạng hệ thống không tạo, không chuyển, không lưu hoặc không bảo vệ được log theo yêu cầu. Lỗi có thể khiến sự kiện bảo mật không được ghi nhận, log bị mất hoặc sai thứ tự, dữ liệu bị cắt, collector ngừng nhận, quyền ghi bị từ chối, ổ đĩa đầy, pipeline bị quá tải hoặc log bị sửa/xóa mà không phát hiện.

Logging failure làm giảm khả năng phát hiện, điều tra và chứng minh một hành động đã xảy ra. Khi một tài khoản bị chiếm, nếu hệ thống không ghi actor, resource, action, decision và thời điểm, đội ứng phó có thể không xác định được phạm vi truy cập. Nếu audit log bị xóa hoặc pipeline im lặng khi lỗi, attacker có thể duy trì hoạt động mà không để lại bằng chứng đủ dùng.

Logging cũng có thể tạo attack surface mới. Log có thể chứa token, thông tin cá nhân, dữ liệu nghiệp vụ, đường dẫn nội bộ hoặc stack trace; hệ thống log có thể bị lợi dụng để injection, làm cạn dung lượng, chiếm quyền truy cập hoặc gây gián đoạn. Vì vậy, logging phải được thiết kế như một control có yêu cầu về availability, integrity, confidentiality, retention, monitoring và failure handling.

Mục tiêu không phải ghi mọi thứ. Mục tiêu là bảo đảm sự kiện quan trọng được ghi đúng, chuyển đến nơi lưu trữ có kiểm soát, có thể truy xuất khi cần, và hệ thống phát hiện được khi pipeline không còn đáng tin cậy.

## Logging nằm ở đâu trong kiến trúc?

Log thường được tạo tại browser, API gateway, application service, worker, database, cloud control plane, identity provider, network device và third-party integration. Log sau đó được agent hoặc collector chuyển đến pipeline xử lý, chuẩn hóa, lọc, lưu trữ và đưa vào SIEM/alerting.

~~~mermaid
flowchart LR
    APP[Application / service] --> SRC[Local logger / audit emitter]
    DB[Database / control plane] --> SRC
    IDP[Identity provider] --> COL[Collector / agent]
    SRC --> COL
    COL --> PIPE[Log pipeline]
    PIPE --> NORM[Parse / redact / enrich]
    NORM --> STORE[(Protected log store)]
    STORE --> SIEM[SIEM / detection]
    SIEM --> ALERT[Alert / incident workflow]
    COL -.-> HEALTH[Pipeline health / drop metrics]
    PIPE -.-> HEALTH
    STORE -.-> HEALTH
    HEALTH --> ALERT
~~~

Sơ đồ mô tả đường đi khái quát. Một số nền tảng gửi audit event trực tiếp đến dịch vụ lưu trữ; một số ghi vào local spool trước khi forward. Cần xác định điểm nào có thể làm mất log, điểm nào có quyền sửa/xóa và nơi phát hiện pipeline failure.

## Các loại log cần phân biệt

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Application log | Theo dõi hoạt động và lỗi ứng dụng | Request failed, validation error |
| Security event | Phát hiện hành vi hoặc trạng thái bảo mật | Login failure, policy deny, privilege change |
| Audit log | Ghi nhận hành động có ý nghĩa kiểm toán | Ai đọc/xóa/export resource nào |
| Infrastructure log | Theo dõi hạ tầng và control plane | IAM update, firewall change, instance event |
| Network telemetry | Ghi nhận kết nối và luồng mạng | DNS, proxy, firewall, flow log |
| Database audit | Theo dõi truy cập và thay đổi dữ liệu | Principal, statement, transaction |
| Diagnostic/trace | Hỗ trợ debug và truy vết phân tán | Trace/span, stack trace, profiling |

Các loại này có thể dùng chung pipeline nhưng không nên có cùng policy về retention, access, detail và failure behavior. Audit log quan trọng có thể cần durability và integrity mạnh hơn debug log. Trace có thể được sampling; audit event bắt buộc không nên bị sampling tùy tiện.

## Logging failure xảy ra như thế nào?

### Không tạo được log

- Logger không được khởi tạo hoặc cấu hình sai.
- Exception bị nuốt và không tạo event.
- Code path nhạy cảm không gọi audit emitter.
- Logging level hoặc filter loại bỏ sự kiện quan trọng.
- Structured field không được serialize.
- Async task kết thúc trước khi event được flush.

### Không chuyển được log

- Agent/collector dừng hoặc mất heartbeat.
- Network, DNS, proxy hoặc TLS lỗi.
- Credential của collector hết hạn hoặc bị thu hồi.
- Queue, buffer hoặc broker đầy.
- Pipeline bị rate limit hoặc backpressure.
- Schema không tương thích khiến event bị drop.

### Không lưu được log

- Disk/object store hết dung lượng hoặc quota.
- Retention/lifecycle policy xóa sớm.
- IAM hoặc ACL từ chối quyền ghi.
- Partition/index bị lỗi.
- KMS/key service không khả dụng.
- Storage replication hoặc immutable retention không hoạt động.

### Log sai, thiếu hoặc không thể tin cậy

- Clock skew làm sai timeline.
- Event bị trùng, đảo thứ tự hoặc thiếu correlation ID.
- Sampling/drop không được khai báo.
- Log injection làm sai cấu trúc hoặc giả mạo event.
- Attacker hoặc operator sửa/xóa log.
- Redaction quá mức làm mất actor/resource/action cần thiết.
- Parser thay đổi schema nhưng không version hóa.
- Log ghi dữ liệu nhạy cảm không cần thiết.

## Vì sao logging failure là vấn đề bảo mật?

### Mất khả năng phát hiện

Nếu login failure, privilege change, export, access deny hoặc egress event không được ghi, detection rule không có dữ liệu để cảnh báo. Hệ thống có thể vẫn hoạt động nhưng khả năng quan sát bị suy giảm.

### Mất khả năng điều tra

Thiếu actor, resource, timestamp, correlation hoặc result khiến đội ứng phó không thể dựng lại chuỗi sự kiện. Không biết log bị thiếu trong thời gian nào cũng làm giảm độ tin cậy của kết luận.

### Che giấu hành vi trái phép

Attacker có thể tìm cách làm đầy log, tắt agent, sửa cấu hình logging, xóa event hoặc tạo lượng lớn event vô nghĩa để sự kiện quan trọng bị chìm.

### Tạo thêm rò rỉ dữ liệu

Log chứa access token, session cookie, password, private key, request body hoặc thông tin cá nhân có thể trở thành nguồn rò rỉ thứ cấp. Log store thường được nhiều nhóm truy cập hơn database nghiệp vụ.

### Làm suy giảm availability

Nếu ứng dụng chặn mọi request khi collector mất kết nối, một lỗi logging có thể gây outage. Nếu ứng dụng bỏ qua mọi lỗi, audit quan trọng có thể biến mất. Failure policy phải phân biệt loại event và mức rủi ro.

## Event nào cần được ghi đáng tin cậy?

Xác định event theo mục tiêu điều tra và yêu cầu nghiệp vụ:

- Authentication success/failure, MFA và session lifecycle.
- Authorization allow/deny cho action nhạy cảm.
- Privilege, role, group và trust policy change.
- Create/read/update/delete/export dữ liệu quan trọng.
- Secret/key access, rotation, revoke và policy change.
- Admin action, break-glass và approval.
- Network egress hoặc destination nhạy cảm.
- CI/CD workflow, artifact publish và deployment.
- Logging configuration, collector health và retention change.
- Backup, restore, deletion và data sharing.

Không phải mọi request đọc một trang công khai đều cần audit bền vững. Cần xác định event quan trọng theo data class, action, threat model, regulation và khả năng điều tra.

## Thiết kế security event đủ dùng

Một event cần cho biết ai làm gì, trên tài nguyên nào, khi nào, trong ngữ cảnh nào và kết quả ra sao.

| Trường | Mục đích |
|---|---|
| Event ID | Định danh duy nhất, hỗ trợ deduplication |
| Event type | Loại sự kiện và schema version |
| Event time | Thời điểm nguồn phát ghi nhận |
| Ingestion time | Thời điểm pipeline nhận event |
| Actor | User/service principal đã xác minh |
| Action | Operation được thực hiện |
| Resource | Resource reference và tenant scope |
| Decision/result | Allow, deny, success, failure hoặc partial |
| Reason code | Mã lý do an toàn cho điều tra |
| Source | Service, host, workload và environment |
| Request/correlation ID | Liên kết request và downstream activity |
| Policy version | Policy/role version tại thời điểm quyết định |
| Change reference | Ticket, approval hoặc deployment reference |
| Integrity metadata | Sequence, signature hoặc storage reference khi cần |

Không ghi secret, password, access token, session cookie, private key hoặc toàn bộ payload chỉ để có thêm context. Dùng reference, pseudonymization hoặc field đã redacted. Event schema cần version hóa để consumer nhận biết thay đổi.

### Event mẫu

~~~json
{
  "event_id": "evt-8f3c21",
  "event_type": "authorization.decision",
  "schema_version": "2",
  "event_time": "2026-11-28T14:30:00.120Z",
  "ingestion_time": "2026-11-28T14:30:00.480Z",
  "actor_ref": "service-ref-42",
  "action": "document.export",
  "resource_ref": "document-set-ref-19",
  "tenant_ref": "tenant-ref-07",
  "decision": "deny",
  "reason_code": "SCOPE_MISMATCH",
  "source_service": "document-api",
  "environment": "production",
  "request_id": "req-71a2",
  "correlation_id": "job-9914",
  "policy_version": "document-export-v4"
}
~~~

Đây là metadata minh họa. Reference cần được bảo vệ để không thể suy ra danh tính hoặc tenant ngoài quyền. Event time và ingestion time được lưu riêng để hỗ trợ phân tích độ trễ và clock skew.

## Integrity và authenticity của log

Log có thể bị sửa bởi attacker đã chiếm host hoặc bởi operator có quyền quản trị quá rộng. Cần bảo vệ cả nguồn phát, pipeline và nơi lưu trữ.

Biện pháp:

- Tách quyền tạo log, quản trị pipeline, đọc log và xóa/retention.
- Dùng append-only hoặc immutable storage cho audit quan trọng.
- Gửi log ra khỏi workload để attacker không dễ xóa bản sao tập trung.
- Bảo vệ collector identity và transport bằng TLS/mTLS phù hợp.
- Ghi audit cho thao tác thay đổi logging config và retention.
- Dùng sequence number, checksum, signature hoặc signed manifest khi cần phát hiện sửa đổi.
- Bảo vệ key ký log trong KMS/HSM hoặc dịch vụ riêng.
- Giới hạn ai có thể tắt agent, đổi destination hoặc giảm retention.
- Kiểm thử restore và khả năng truy xuất log đã lưu.

Checksum đơn lẻ không xác minh nguồn phát nếu attacker có thể thay cả log và checksum. Cần trust anchor, signature hoặc immutable store phù hợp.

## Failure policy: fail-open hay fail-closed?

Khi log pipeline lỗi, ứng dụng cần quyết định có tiếp tục thao tác hay không. Không có một lựa chọn đúng cho mọi event.

### Fail-open có kiểm soát

Ứng dụng tiếp tục xử lý nghiệp vụ khi log không chuyển được ngay, đồng thời lưu event trong buffer/spool bền vững và phát cảnh báo. Phù hợp với telemetry vận hành hoặc event có thể gửi bù trong thời gian giới hạn.

Điều kiện:

- Có buffer/spool giới hạn và được bảo vệ.
- Có retry/backoff và theo dõi drop count.
- Có cảnh báo collector/pipeline failure.
- Có quota và backpressure để tránh làm cạn tài nguyên.
- Có quy trình reconcile event sau khi pipeline phục hồi.

### Fail-closed có chọn lọc

Một số hành động nhạy cảm có thể phải dừng nếu không thể tạo audit record bắt buộc. Ví dụ, cấp quyền admin, thay đổi trust policy hoặc export dữ liệu có thể yêu cầu audit/approval bền vững trước khi commit.

Điều kiện:

- Quy định rõ event/action nào bắt buộc phải audit.
- Không chặn toàn bộ ứng dụng vì một lỗi log không liên quan.
- Có break-glass process được kiểm soát và ghi nhận riêng.
- Có thông báo, owner và quy trình phục hồi.
- Tránh deadlock khi audit sink phụ thuộc chính dịch vụ đang bị lỗi.

### Ma trận quyết định gợi ý

| Loại event/action | Khi log sink lỗi | Cách xử lý |
|---|---|---|
| Debug/diagnostic | Thường fail-open | Drop có kiểm soát hoặc buffer ngắn hạn |
| Operational metrics | Fail-open có cảnh báo | Buffer, aggregate và theo dõi loss |
| Login/security telemetry | Không âm thầm bỏ qua | Buffer bền vững, cảnh báo và giới hạn |
| Privilege/trust policy change | Có thể fail-closed | Yêu cầu audit bền vững hoặc approval |
| Bulk export dữ liệu nhạy cảm | Có thể fail-closed | Không commit trước khi audit bắt buộc được ghi |
| Routine business event | Theo yêu cầu nghiệp vụ | Outbox/retry để không mất event |

Fail-closed không có nghĩa chờ vô hạn. Cần timeout, circuit breaker, bounded retry và quy trình phục hồi. Fail-open cũng không có nghĩa bỏ qua hoàn toàn; phải ghi nhận gap và tạo alert.

## Buffer, queue và retry an toàn

Nếu collector tạm thời không khả dụng, ứng dụng có thể dùng local spool hoặc transactional outbox để giữ event.

### Local spool

- Dùng dung lượng giới hạn và quota riêng.
- Mã hóa dữ liệu lưu tạm.
- Phân quyền file và thư mục chặt.
- Ghi sequence/event ID để phát hiện gap.
- Retry theo exponential backoff có jitter.
- Xóa bản tạm sau khi xác nhận gửi thành công theo policy.
- Alert khi spool gần đầy hoặc event quá hạn.

### Transactional outbox

Với business event gắn với thay đổi database, ghi event vào outbox cùng transaction nghiệp vụ. Worker đọc outbox và chuyển event đến log/event pipeline. Cách này giảm tình trạng database commit nhưng audit event bị mất do process crash.

Outbox cần:

- Idempotency và deduplication.
- Retry có giới hạn và dead-letter handling.
- Monitoring backlog và age.
- Quyền truy cập tách biệt.
- Retention và cleanup sau khi xác nhận.
- Reconciliation khi event bị lỗi schema hoặc destination.

Không dùng một queue chung không giới hạn cho mọi loại log. Security audit quan trọng có thể cần storage, priority và retention riêng.

## Backpressure, log flood và denial of service

Attacker có thể gửi request tạo nhiều log, khiến collector, disk, queue hoặc SIEM quá tải. Logging failure có thể bị gây ra có chủ ý.

Kiểm soát:

- Rate limit theo actor, tenant, endpoint và event type.
- Giới hạn request/body size và log field length.
- Aggregate hoặc sample event có tần suất cao nhưng không sample audit bắt buộc.
- Deduplicate event lặp.
- Bảo vệ parser khỏi payload quá lớn hoặc cấu trúc lồng sâu.
- Dùng quota và priority cho security/audit event.
- Giới hạn queue backlog và dead-letter volume.
- Theo dõi log bytes, event rate, drop rate và ingestion latency.
- Alert khi log volume tăng/giảm bất thường.

Không để một tenant hoặc endpoint làm cạn quota log của toàn hệ thống. Cần isolation hoặc fair-use policy giữa workload.

## Log injection và dữ liệu không tin cậy

Nếu ứng dụng ghi trực tiếp chuỗi do user kiểm soát, attacker có thể tạo dòng log giả, phá cấu trúc JSON, chèn newline hoặc làm sai parser.

Biện pháp:

- Dùng structured logging và serializer chuẩn.
- Encode/sanitize ký tự điều khiển theo format.
- Giới hạn độ dài và số lượng field.
- Không nối chuỗi raw vào log line.
- Phân biệt user input với field do hệ thống tạo.
- Không tin timestamp, actor hoặc severity do client gửi.
- Validate schema tại collector.
- Giữ nguyên raw evidence trong storage an toàn nếu cần điều tra, đồng thời tạo view đã chuẩn hóa.

Không ghi toàn bộ payload để dễ debug. Nếu cần một mẫu, dùng dữ liệu tổng hợp hoặc bản redacted có approval và retention giới hạn.

## Confidentiality và access control cho log

Log có thể chứa dữ liệu nhạy cảm hơn dự kiến. Cần áp dụng:

- Redaction token, cookie, password, secret và key.
- Pseudonymization actor/customer reference khi phù hợp.
- Field-level access control theo nhóm người dùng.
- Tách audit security khỏi debug log.
- Encryption in transit và at rest.
- Retention theo loại log và yêu cầu pháp lý.
- Legal hold có owner và audit.
- Kiểm soát export/download và external sharing.
- Quy trình xóa bản sao và backup theo policy.

Không cho mọi developer đọc toàn bộ audit production chỉ vì họ có quyền xem application log. Quyền truy cập log cần theo purpose và data classification.

## Timestamp, ordering và correlation

Điều tra cần biết sự kiện xảy ra lúc nào và liên quan với request/job nào.

Nguyên tắc:

- Dùng UTC hoặc timezone rõ ràng.
- Đồng bộ clock bằng nguồn thời gian được quản lý.
- Lưu event time và ingestion time riêng.
- Ghi trace/request/correlation/job/transaction ID.
- Ghi attempt/retry number và sequence khi cần.
- Không kết luận thứ tự nhân quả chỉ dựa trên ingestion time.
- Đo clock skew và collector lag.
- Giữ schema version để parser hiểu đúng event.

Một event đến muộn không nhất thiết xảy ra muộn. Queue buffering, retry và collector outage có thể làm ingestion time cách xa event time.

## Giám sát sức khỏe logging pipeline

Logging pipeline cần telemetry độc lập để phát hiện khi chính nó ngừng hoạt động.

Các tín hiệu:

- Collector heartbeat và agent version.
- Event produced count so với event received count.
- Queue backlog, oldest event age và retry count.
- Dropped/invalid event count.
- Ingestion latency và storage write error.
- Disk/spool utilization.
- KMS/key access failure.
- Schema rejection và parser error.
- Log source coverage theo service/environment.
- Audit gap và sequence discontinuity.

Nếu chỉ dựa vào log của chính pipeline để báo pipeline failure, khi pipeline chết có thể không còn nơi ghi alert. Dùng health signal hoặc monitoring path độc lập.

## Phát hiện logging failure và hành vi can thiệp

Alert nên bao gồm:

- Security event source đột ngột im lặng.
- Collector heartbeat mất.
- Audit event count giảm mạnh so với baseline.
- Logging level/config bị thay đổi.
- Agent bị dừng hoặc uninstall.
- Log retention bị rút ngắn.
- Audit storage permission hoặc KMS policy bị thay.
- Queue backlog tăng và không được xử lý.
- Spool gần đầy hoặc drop count tăng.
- Có khoảng trống sequence hoặc event ID.
- Một principal vừa thay đổi logging vừa thực hiện action nhạy cảm.

Một nguồn im lặng có thể do workload không hoạt động. Cần so sánh với request count, deployment, service health và expected event rate trước khi kết luận có can thiệp.

## Ví dụ: audit log bị mất khi cấp quyền admin

Một ứng dụng quản trị cho phép cấp role admin. Khi audit collector mất kết nối, code hiện tại vẫn cập nhật role nhưng log event không được ghi và lỗi bị bỏ qua.

Rủi ro:

- Không biết ai đã cấp role và cho ai.
- Không có policy version hoặc approval reference.
- Không xác định được thời gian quyền admin bắt đầu có hiệu lực.
- Attacker có thể lợi dụng outage để thực hiện privilege escalation khó truy vết.

Thiết kế khắc phục:

1. Xác định role grant là security-critical action và yêu cầu audit durable.
2. Kiểm tra approval và separation of duties trước khi commit.
3. Ghi business change và audit event qua transaction/outbox hoặc cơ chế bền vững tương đương.
4. Nếu không thể bảo đảm audit bắt buộc, từ chối action theo fail-closed policy.
5. Có break-glass path riêng với approver, expiry và audit sink độc lập.
6. Alert khi collector/outbox backlog hoặc audit storage lỗi.
7. Sau khi phục hồi, reconcile các event pending và xác minh role state.

### Event cần có

- Actor và target principal.
- Role/permission được cấp.
- Scope/tenant/resource.
- Approval và purpose reference.
- Policy version và decision.
- Request/change ID và thời điểm.
- Result và expiry của grant.

Không ghi credential hoặc token. Nếu cần điều tra, dùng identity reference và audit store có access control.

## Ví dụ: log flood làm mất security event

Một endpoint public ghi toàn bộ query string và user input. Attacker gửi request có payload lớn với tần suất cao. Log volume tăng, queue backlog lớn và collector bắt đầu drop event. Trong cùng thời gian, một alert về privilege change không được chuyển đến SIEM.

Khắc phục:

- Không log raw query/body.
- Giới hạn field length và request size.
- Rate limit theo actor/IP/tenant và endpoint.
- Ưu tiên security audit event trong pipeline.
- Tách queue hoặc quota cho audit quan trọng.
- Theo dõi produced/received/drop count.
- Alert khi event rate hoặc backlog lệch baseline.
- Kiểm tra audit gap sau khi pipeline phục hồi.

## Thiết kế Logging failure inventory

| Trường | Nội dung |
|---|---|
| Log source ID | Service, host, database hoặc control plane |
| Event class | Application, security, audit, infrastructure hoặc trace |
| Required events | Event bắt buộc và mức độ ưu tiên |
| Producer | Logger, audit emitter hoặc platform source |
| Collector/pipeline | Agent, queue, parser và destination |
| Delivery model | Synchronous, async, spool hoặc outbox |
| Failure policy | Fail-open, fail-closed hoặc conditional |
| Buffer/retry | Quota, TTL, backoff và dead-letter |
| Integrity | Append-only, signature, sequence và access control |
| Privacy | Redaction, pseudonymization và classification |
| Retention | Hot, archive, legal hold và deletion |
| Health signals | Heartbeat, lag, drop, queue và storage metrics |
| Alert/owner | Detection rule và team chịu trách nhiệm |
| Recovery | Reconcile, replay, restore và evidence |
| Review | Last test, next review và change trigger |

Không ghi secret hoặc payload production vào inventory. Dùng reference đến schema, collector config và evidence store.

## Quy trình khám phá và đánh giá Logging failure

### 1. Xác định event và nguồn log quan trọng

Liệt kê security event, audit action, application log, infrastructure log và telemetry. Gắn data class, owner, retention và yêu cầu điều tra.

### 2. Truy vết đường đi của log

Theo dõi producer, local logger, agent, queue, parser, storage, SIEM và alert. Xác định mọi điểm có thể drop, buffer, sửa hoặc xóa.

### 3. Đánh giá failure mode

Kiểm tra logger init, permission, disk/quota, network, TLS, credential, queue, schema, parser, storage, KMS và retention.

### 4. Đánh giá integrity, privacy và access

Kiểm tra append-only/immutable, source identity, signing, redaction, role truy cập, export và deletion. Tìm log injection và secret leakage.

### 5. Xác định fail-open/fail-closed

Phân loại event/action theo mức bắt buộc. Xác định buffer, timeout, retry, backpressure, circuit breaker và break-glass.

### 6. Kiểm tra health monitoring

Đối chiếu event produced/received, heartbeat, lag, drop count, queue backlog, storage error và source silence. Dùng monitoring path độc lập.

### 7. Kiểm thử có phạm vi

Trong sandbox, mô phỏng collector down, disk full, queue full, credential expired, schema invalid, clock skew, log flood và access denied. Kiểm tra action nhạy cảm có tuân theo failure policy.

### 8. Ghi nhận và duy trì

Lưu source, event class, failure mode, policy, owner, evidence, gap và remediation. Review khi thêm event, collector, storage, service hoặc retention rule.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh logging không im lặng khi lỗi:

- Security-critical event được tạo với schema hợp lệ.
- Event có actor, action, resource, result và timestamp.
- Collector mất kết nối tạo health alert.
- Event quan trọng được buffer hoặc action bị từ chối theo policy.
- Retry không tạo duplicate side effect hoặc mất audit.
- Queue full/backpressure không làm cạn toàn bộ ứng dụng.
- Disk full và storage permission failure được phát hiện.
- Invalid schema được cách ly và cảnh báo.
- Log injection không thể tạo event giả hoặc phá parser.
- Token/secret và payload nhạy cảm được redacted.
- Unauthorized log read/export/delete bị audit.
- Retention, immutable storage và restore hoạt động.
- Event time và ingestion time được phân biệt.
- Sequence gap/drop count được theo dõi.
- Recovery reconcile đầy đủ event pending.
- Break-glass có approval, expiry và audit riêng.

Dùng dữ liệu tổng hợp và môi trường sandbox. Không gây log flood, tắt collector hoặc làm đầy storage production để kiểm thử. Khi test fail-open/fail-closed, xác minh cả availability, audit integrity và alert.

## Duy trì logging theo vòng đời

Review lại khi:

- Thêm service, event source, collector hoặc destination.
- Thay schema, parser, sampling hoặc log level.
- Thay IAM, KMS, storage, retention hoặc legal hold.
- Thay queue, buffer, retry hoặc delivery model.
- Thay authentication, authorization hoặc audit policy.
- Thay network/proxy hoặc TLS configuration.
- Có log gap, incident, tampering hoặc secret leakage.
- Thay yêu cầu điều tra hoặc compliance.
- Thực hiện migration, restore hoặc disaster recovery.

Các chỉ số hữu ích:

- Tỷ lệ security-critical source có heartbeat.
- Event produced-to-ingested ratio.
- Drop rate và schema rejection rate.
- Ingestion latency và oldest backlog age.
- Số audit gap hoặc sequence discontinuity.
- Số secret/PII redaction finding.
- Tỷ lệ log source có owner và retention policy.
- Thời gian phát hiện collector failure.
- Thời gian reconcile event sau outage.
- Tỷ lệ kiểm thử failure mode pass.

Không tối ưu bằng cách giảm log level hoặc xóa event bắt buộc để giảm chi phí. Tối ưu bằng event schema tốt, redaction, filtering có policy, quota và retention phù hợp.

## Những nhầm lẫn thường gặp

- **Logging là best-effort nên lỗi có thể bỏ qua.** Một số audit/security event là control bắt buộc và cần failure policy.
- **Fail-open luôn an toàn hơn để giữ availability.** Có hành động nhạy cảm cần audit bền vững trước khi commit.
- **Fail-closed cho mọi log là an toàn.** Có thể biến collector outage thành outage toàn hệ thống.
- **Có file log local nghĩa là đã lưu an toàn.** Attacker chiếm host có thể sửa/xóa; cần forward và bảo vệ tập trung.
- **Không có alert nghĩa là không có sự kiện.** Collector có thể im lặng hoặc sampling/drop.
- **Hash log là đủ chống sửa.** Digest cần trust anchor hoặc immutable reference.
- **Log càng chi tiết càng tốt.** Payload logging có thể làm lộ secret và dữ liệu cá nhân.
- **Debug log và audit log giống nhau.** Chúng có yêu cầu khác về retention, access và durability.
- **HTTP request thành công nghĩa là audit đã được ghi.** Cần xác minh delivery và storage acknowledgement.
- **Sampling áp dụng cho mọi event.** Audit quan trọng không nên bị sampling tùy tiện.
- **Một queue không giới hạn giải quyết mọi lỗi.** Queue có thể đầy và tạo thêm failure.
- **Collector health có thể chỉ ghi vào chính collector.** Cần monitoring path độc lập.

## Tự kiểm tra

1. Logging failure gồm những loại lỗi nào?
2. Phân biệt application log, security event và audit log.
3. Vì sao logging failure ảnh hưởng detection và incident response?
4. Khi nào nên fail-open và khi nào nên fail-closed?
5. Buffer, retry, outbox và dead-letter giúp xử lý failure ra sao?
6. Làm thế nào ngăn log injection và secret leakage?
7. Những tín hiệu nào giúp phát hiện collector im lặng hoặc drop event?
8. Vì sao cần tách event time và ingestion time?
9. Làm thế nào bảo vệ integrity và access control của log?
10. Những failure mode nào cần được kiểm thử định kỳ?

## Kết luận

Logging failure có thể làm mất bằng chứng, che giấu hành vi trái phép hoặc tạo thêm rủi ro rò rỉ và denial of service. Hệ thống cần xác định event quan trọng, thiết kế schema đủ dùng, bảo vệ integrity/confidentiality, giám sát health độc lập và định nghĩa fail-open/fail-closed theo loại hành động. Buffer, retry, outbox, backpressure, redaction và immutable storage giúp duy trì độ tin cậy khi pipeline gặp sự cố. Kiểm thử collector outage, queue full, schema error, log flood và access failure giúp bảo đảm lỗi logging được phát hiện và xử lý có kiểm soát.
