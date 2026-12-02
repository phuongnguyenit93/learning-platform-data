# Audit logging

## Mục tiêu bài học

Sau bài này, bạn có thể thiết kế audit logging để ghi nhận các hành động quan trọng trên identity, dữ liệu, cấu hình và hạ tầng; phân biệt audit event với application log, debug log và metric; xác định actor, action, target, outcome và context cần lưu; bảo vệ tính toàn vẹn, khả năng truy cập và thời hạn lưu trữ của evidence; đồng thời giảm nguy cơ log injection, rò rỉ secret và mất sự kiện. Bạn cũng sẽ biết cách kiểm tra pipeline thu thập, phát hiện bất thường, điều tra sự cố và duy trì audit trail trong môi trường nhiều service/tenant.

## 1. Audit logging là gì?

**Audit logging** là việc ghi lại có cấu trúc những hành động, quyết định và thay đổi quan trọng để có thể xác định ai hoặc thành phần nào đã làm gì, trên tài nguyên nào, vào thời điểm nào, trong ngữ cảnh nào và kết quả ra sao.

Audit log hỗ trợ:

- Điều tra truy cập trái phép và thay đổi ngoài ý muốn.
- Truy vết thao tác quản trị, cấp quyền và thay đổi cấu hình.
- Xác định dữ liệu hoặc tenant có thể bị đọc, sửa, xóa hoặc export.
- Kiểm tra tuân thủ và nghĩa vụ hợp đồng.
- Phát hiện hành vi bất thường hoặc lạm dụng quyền.
- Xác nhận remediation và thay đổi đã được thực hiện đúng.
- Khôi phục timeline khi xảy ra incident.

Audit logging là một phần của security control và attack-surface management. Nếu không ghi nhận hành động nhạy cảm, tổ chức có thể không biết một entry point đã bị lạm dụng, không xác định được asset bị ảnh hưởng hoặc không chứng minh được ai đã thay đổi trust policy.

## 2. Phân biệt audit log, application log, debug log và metric

Các loại telemetry phục vụ mục đích khác nhau và có thể được lưu ở hệ thống khác nhau.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Audit log | Ghi hành động/quyết định có ý nghĩa bảo mật hoặc nghiệp vụ | User đổi role, admin export dữ liệu, service tạo key |
| Application log | Ghi trạng thái xử lý và lỗi của ứng dụng | Request timeout, validation failure, retry |
| Debug log | Chi tiết phục vụ phát triển/chẩn đoán | Stack trace, variable, SQL detail |
| Metric | Số liệu tổng hợp theo thời gian | Request rate, error count, latency |
| Trace | Quan hệ và thời gian của các span trong một request | Gateway → service → database |

Một event có thể được phản ánh ở nhiều loại telemetry, nhưng audit record cần schema và integrity phù hợp với mục đích điều tra. Không coi application log là audit trail đầy đủ nếu log không ghi actor, target, outcome và các thay đổi quan trọng.

Debug log thường chứa dữ liệu nhạy cảm và có thể bật/tắt theo môi trường. Audit log cần chính sách retention, access control và integrity riêng; không nên bị xóa cùng log tạm khi debug.

## 3. Xác định sự kiện cần audit

Không cần ghi mọi dòng code. Ưu tiên sự kiện có thể ảnh hưởng đến identity, quyền, dữ liệu, cấu hình, availability hoặc bằng chứng điều tra.

Nhóm sự kiện:

- **Authentication:** login success/failure, MFA, token issue/revoke, session creation/termination.
- **Authorization:** allow/deny cho thao tác nhạy cảm, permission change, role assignment, policy evaluation bất thường.
- **Identity lifecycle:** account create/disable/delete, group membership, service account, workload identity và key rotation.
- **Data access:** read/export/download/update/delete đối với dữ liệu nhạy cảm hoặc bulk operation.
- **Administrative action:** thay đổi cấu hình, feature flag, firewall, IAM, network, database hoặc tenant setting.
- **Security control:** bật/tắt logging, debug interface, WAF, policy, admission control hoặc detection rule.
- **Cloud/control plane:** assume role, create resource, change resource policy, KMS/secret access.
- **CI/CD và supply chain:** workflow trigger, approval, artifact publish/sign, deployment và rollback.
- **Operational recovery:** backup/restore, break-glass, failover và incident containment.
- **Tenant lifecycle:** provisioning, suspension, deletion, tenant switch và delegated support access.

Chọn event theo risk assessment, data classification và nghĩa vụ áp dụng. Một hệ thống có thể cần audit mọi lần đọc hồ sơ y tế, trong khi ứng dụng khác chỉ cần audit bulk export và thao tác quản trị.

## 4. Audit event schema

Một event cần đủ ngữ cảnh để tái dựng hành động mà không lưu quá nhiều dữ liệu.

| Field | Ý nghĩa |
|---|---|
| `event_id` | Định danh duy nhất để deduplicate và tham chiếu |
| `event_type` | Tên sự kiện có version và namespace |
| `occurred_at` | Thời điểm hành động xảy ra |
| `recorded_at` | Thời điểm collector ghi nhận event |
| `actor` | User, service identity hoặc workload đã xác minh |
| `actor_type` | Human, service, system hoặc delegated actor |
| `tenant_id` | Tenant context đã xác minh nếu có |
| `action` | Operation được thực hiện hoặc yêu cầu |
| `target` | Resource type và ID theo policy |
| `outcome` | Success, denied, failed hoặc partial |
| `reason_code` | Lý do/decision code đã chuẩn hóa |
| `source` | Service, host, IP/proxy context hoặc client app phù hợp |
| `auth_context` | Authentication method, MFA/session/token reference đã redact |
| `request_id` | Correlation/request ID |
| `trace_id` | Distributed trace reference nếu có |
| `change_reference` | Ticket, approval, deployment hoặc incident ID |
| `before/after` | Diff tối thiểu cho thay đổi được phép audit |
| `schema_version` | Phiên bản event schema |

Không phải mọi field đều phù hợp cho mọi event. Ví dụ, event authentication failure có thể không có target resource; event batch export có thể cần số lượng record và export job ID thay vì liệt kê mọi record.

### 4.1. Actor và delegated identity

Khi một service thực hiện hành động thay user, ghi cả service identity và end-user/delegated identity nếu có. Nếu chỉ ghi service account, điều tra viên có thể không biết ai đã yêu cầu thao tác. Nếu chỉ ghi user, có thể bỏ sót service trung gian đã thực thi.

### 4.2. Outcome

Ghi rõ success, denied, failed hoặc partial. Một request có HTTP 200 nhưng một số item trong batch bị từ chối cần biểu diễn kết quả partial và số lượng phù hợp. Không ghi success chỉ vì request đã vào handler.

### 4.3. Before/after data

Với thay đổi role, policy hoặc cấu hình, diff có thể cần thiết để điều tra. Chỉ ghi field cần thiết, redact secret/PII và tránh copy toàn bộ object. Với dữ liệu lớn, lưu reference đến versioned change record có quyền truy cập riêng.

## 5. Thời gian, thứ tự và correlation

Audit trail cần timeline đáng tin cậy khi sự kiện đi qua nhiều service, queue và region.

Kiểm soát:

- Đồng bộ clock bằng nguồn thời gian được quản lý.
- Lưu timestamp UTC với độ chính xác phù hợp.
- Phân biệt `occurred_at` và `recorded_at` để nhận diện event trễ.
- Dùng event ID duy nhất và sequence/version khi cần thứ tự theo aggregate.
- Truyền correlation ID/trace ID qua service boundary.
- Không tin timestamp do client tự gửi làm thời điểm có thẩm quyền.
- Ghi source service và region để phân biệt đồng hồ/collector.
- Theo dõi clock skew và event ordering bất thường.

Distributed system không luôn có một thứ tự toàn cục tuyệt đối. Khi cần chứng minh thứ tự, dùng sequence, transaction ID hoặc event version từ nguồn có thẩm quyền; không chỉ sort theo timestamp khi clock skew đáng kể.

## 6. Audit authentication và session

Các sự kiện quan trọng:

- Login success/failure và reason code.
- MFA enrollment, challenge, success/failure và recovery.
- Password reset hoặc credential change.
- Token issue, refresh, revoke và invalid audience/issuer.
- Session create, rotate, expire, logout và forced termination.
- Account lock, disable, recovery và suspicious login.
- API key/service credential create, rotate, revoke và use bất thường.

Không log password, bearer token, refresh token, session cookie, private key hoặc full Authorization header. Dùng credential ID/fingerprint hoặc reference đã redact để liên kết sự kiện.

## 7. Audit authorization và data access

Ghi nhận decision cho thao tác nhạy cảm và các truy cập có rủi ro cao.

Thông tin hữu ích:

- Principal đã xác minh và tenant context.
- Action, resource type/ID và permission/scope được áp dụng.
- Decision allow/deny và policy version/reason code.
- Bulk read/export count hoặc job reference.
- Object ownership/tenant check result theo mức cần thiết.
- Delegation/support case nếu có.
- Request/correlation ID.

Không nhất thiết audit mọi lần đọc metadata ít nhạy cảm nếu volume quá lớn; có thể dùng sampling hoặc aggregate cho mục đích vận hành, nhưng không sampling các event bắt buộc theo policy/compliance. Quyết định sampling cần được security/data owner phê duyệt và ghi rõ coverage.

### 7.1. Denied action

Denied action có giá trị phát hiện probing, privilege abuse và policy drift. Ghi actor, target reference, reason code và rate/volume phù hợp. Không ghi raw input chứa password/token hoặc payload nhạy cảm.

### 7.2. Batch và partial success

Với batch, ghi batch ID, principal, tenant, operation, total/accepted/denied/failed count và references cần thiết. Tránh ghi hàng nghìn ID vào một event nếu có thể lưu manifest có kiểm soát. Mỗi item nhạy cảm cần traceable khi yêu cầu nghiệp vụ/compliance đòi hỏi.

## 8. Audit privileged và administrative action

Các hành động sau cần audit có mức ưu tiên cao:

- Role/permission assignment và removal.
- IAM policy, trust relationship và service account change.
- Firewall, security group, route, ingress và DNS change.
- Secret/key create, read, rotate, disable và delete.
- Debug interface, audit logging hoặc security control enable/disable.
- Tenant configuration, data export và support impersonation.
- Production deployment, rollback và artifact promotion.
- Backup deletion, restore và recovery configuration.
- Break-glass access và emergency override.

Ghi actor, target, action, before/after summary, approval/ticket, outcome và source. Với thao tác đặc quyền, audit record nên được chuyển tới hệ thống mà actor không thể tự sửa/xóa bằng cùng credential.

## 9. Integrity và tamper resistance

Audit log chỉ hữu ích khi có thể tin rằng event không bị sửa hoặc xóa mà không bị phát hiện.

Biện pháp:

- Gửi log gần thời gian thực tới collector trung tâm qua kênh xác thực.
- Tách quyền ghi log khỏi quyền đọc, quản trị và xóa.
- Dùng immutable/WORM storage hoặc retention lock khi phù hợp.
- Mã hóa dữ liệu khi truyền và lưu trữ.
- Dùng hash chain, signed batch hoặc integrity manifest nếu cần phát hiện sửa đổi.
- Lưu key ký tách biệt khỏi workload phát event.
- Audit thao tác thay đổi retention, bucket policy, collector và alert rule.
- Replicate log sang security account/project có quyền riêng.
- Theo dõi gap, sequence break, event drop và collector lag.

Hash chain hoặc chữ ký không tự bảo đảm log đầy đủ. Nếu producer bị compromise trước khi tạo event, event có thể bị bỏ qua hoặc giả mạo. Cần bảo vệ source, collector, key và pipeline; đối chiếu audit với control-plane logs độc lập khi có thể.

## 10. Centralization và pipeline

Một pipeline thường gồm source → local buffer/agent → transport → collector → normalize/enrich → storage → SIEM/alerting.

Thiết kế cần xem xét:

- Durable buffer khi collector tạm thời không khả dụng.
- Retry có giới hạn và backpressure.
- Event ID để deduplicate.
- Schema validation và version compatibility.
- Dead-letter queue cho event lỗi.
- Encryption/TLS và workload identity.
- Tenant/source tagging từ nguồn có thẩm quyền.
- Monitoring drop rate, lag, queue depth và storage capacity.
- Access control và retention ở từng tier.

Không để log pipeline gây deadlock toàn bộ application khi collector lỗi. Với event audit quan trọng, dùng durable local queue/outbox hoặc cơ chế đồng bộ phù hợp; nếu không thể ghi audit bắt buộc, xác định rõ hành động nào phải fail closed hoặc chuyển trạng thái pending.

## 11. Audit event reliability

Mất event có thể tạo blind spot trong điều tra. Cần kiểm soát:

- Đảm bảo event được tạo sau khi xác định outcome thực tế.
- Dùng transactional outbox khi business transaction và audit event cần nhất quán.
- Với transaction rollback, ghi nhận denied/failed event qua kênh không bị rollback cùng business data nếu policy yêu cầu.
- Xử lý duplicate delivery bằng event ID.
- Theo dõi sequence gap và event loss.
- Kiểm tra log source/agent bị tắt hoặc cấu hình sai.
- Kiểm thử collector outage và storage full.
- Ghi `recorded_at` để phân biệt late arrival với missing event.

Không tuyên bố audit trail đầy đủ chỉ vì log agent đang chạy. Cần đo source coverage, delivery success và integrity.

## 12. Privacy và data minimization trong log

Audit log có thể chứa thông tin cá nhân và dữ liệu nhạy cảm. Ghi quá nhiều có thể biến hệ thống log thành một kho dữ liệu rủi ro cao.

Nguyên tắc:

- Ghi metadata cần cho accountability, không copy toàn bộ request/response.
- Redact password, token, cookie, API key, private key và secret.
- Mask/pseudonymize PII khi raw value không cần thiết.
- Không log file content, payment data hoặc health data trừ khi có mục đích/approval cụ thể.
- Hạn chế field có cardinality cao và payload size.
- Áp dụng access control theo role và purpose.
- Có retention, deletion, legal hold và data residency policy.
- Kiểm tra log sink/third-party APM có được phép nhận loại dữ liệu đó không.

Redaction nên xảy ra ở source hoặc trước khi dữ liệu rời trust boundary. Không dựa hoàn toàn vào dashboard filter vì raw secret vẫn có thể tồn tại trong storage, backup hoặc export.

## 13. Log injection và input normalization

Giá trị do user/partner gửi có thể chứa newline, delimiter, control character hoặc chuỗi giống log field. Nếu nối trực tiếp vào log text, attacker có thể tạo dòng giả hoặc làm sai lệch điều tra.

Kiểm soát:

- Dùng structured logging với serializer chuẩn.
- Escape control character và normalize field theo schema.
- Giới hạn độ dài và kích thước field.
- Không dùng user input làm event type, severity hoặc trusted identity.
- Tách `actor_id` đã xác minh khỏi `claimed_user_id` trong payload.
- Không render HTML/terminal control sequence trực tiếp trong viewer.
- Giữ raw evidence riêng nếu cần, với access control và content type rõ.

Không loại bỏ mọi ký tự đặc biệt một cách tùy tiện nếu chúng cần cho forensic. Giữ dữ liệu an toàn theo encoding và schema, đồng thời bảo toàn evidence trong kho phù hợp.

## 14. Retention, access và lifecycle

Retention phụ thuộc loại sự kiện, yêu cầu pháp lý/hợp đồng, thời gian điều tra và chi phí.

Thiết kế:

- Phân loại audit stream theo sensitivity và purpose.
- Định nghĩa retention period theo policy được phê duyệt.
- Tách hot searchable storage và immutable archive nếu cần.
- Kiểm soát read/search/export/delete/restore permission.
- Dùng approval cho bulk export và retention change.
- Hỗ trợ legal hold và incident preservation.
- Xóa theo lifecycle khi hết hạn, kể cả replica/backup theo policy.
- Audit mọi truy cập và thay đổi đối với chính audit log.

Không giữ mọi log vô thời hạn “để phòng khi cần”. Retention quá dài tăng privacy risk, cost và blast radius khi log store bị xâm nhập.

## 15. Time synchronization và source identity

Audit event cần xác định chính xác nguồn tạo ra nó.

Ghi:

- Service/workload ID và environment.
- Host/container/cluster/region reference theo policy.
- Collector/source agent identity.
- Event timestamp và ingest timestamp.
- Schema version và event producer version.
- Correlation/trace/request ID.
- Clock skew hoặc source health khi có.

Không tin hostname hoặc IP do request client khai báo là source identity. Dùng workload identity, mTLS hoặc metadata từ collector được xác thực.

## 16. Audit logging trong môi trường đa tenant

Tenant context cần được xác minh và ghi nhất quán để điều tra truy cập chéo tenant.

Kiểm soát:

- Gắn canonical tenant ID từ server-side context.
- Ghi cả actor và delegated/support identity khi có.
- Không lấy tenant từ header/body chưa xác minh.
- Phân quyền người xem log theo tenant hoặc security function.
- Không cho tenant admin đọc audit của tenant khác.
- Tách platform audit và tenant audit nếu cần.
- Ghi tenant switch, membership change và cross-tenant support access.
- Kiểm tra event không bị mất tenant context khi qua queue/worker.

Với platform operator, access cross-tenant cần được audit riêng, có ticket/approval, thời hạn và hậu kiểm.

## 17. Alerting và detection use cases

Audit event là đầu vào cho detection. Một số use case:

- Nhiều login failure hoặc MFA failure trên một principal.
- Login thành công từ context bất thường sau chuỗi thất bại.
- Role/permission tăng bất ngờ hoặc tạo admin account.
- Service account truy cập resource ngoài baseline.
- Bulk read/export hoặc truy cập dữ liệu nhiều tenant.
- Secret/key read hoặc rotate ngoài change window.
- Audit logging bị disable, collector lag hoặc storage policy bị thay đổi.
- Public access hoặc firewall/IAM policy được mở rộng.
- Kubernetes exec, privileged pod hoặc cloud console session bất thường.
- CI workflow/deployment từ ref hoặc artifact không được duyệt.
- Backup bị xóa, retention giảm hoặc restore role được dùng bất thường.

Alert cần có severity, owner, threshold, suppression và runbook. Không alert mọi denied request riêng lẻ nếu volume cao; kết hợp rate, context và sequence để giảm false positive.

## 18. Audit logging và incident response

Trong incident, audit log giúp xây dựng timeline và phạm vi ảnh hưởng.

Quy trình:

1. Xác định nguồn log và coverage của service/identity/data liên quan.
2. Bảo toàn log, integrity manifest, sequence và collector metadata.
3. Chuẩn hóa timestamp và correlation ID giữa các hệ thống.
4. Xác định actor, service identity, tenant và credential đã dùng.
5. Truy vết action, target, outcome và downstream effect.
6. Đối chiếu control-plane audit, application audit và network telemetry.
7. Xác định khoảng trống log, clock skew hoặc event loss.
8. Ghi rõ điều đã xác nhận và điều chỉ là giả thuyết.
9. Giữ evidence theo incident/legal hold policy.
10. Sau incident, bổ sung event coverage và detection rule thiếu.

Không kết luận không có truy cập trái phép chỉ vì không tìm thấy event. Xác minh source coverage, pipeline health và khả năng log bị sửa hoặc bị tắt.

## 19. Audit logging cho cloud và control plane

Cloud control plane có nhiều thao tác nhạy cảm được thực hiện ngoài application.

Audit cần bao phủ:

- IAM role/policy/trust change.
- Public access và network rule change.
- Resource create/delete/modify.
- KMS key use và key policy change.
- Secret access và rotation.
- Storage bucket/object policy change.
- Kubernetes cluster/RBAC/admission change.
- Cloud console, API call và assume-role.
- Backup, restore và DR configuration.
- Logging/monitoring config change.

Gửi control-plane log đến account/project lưu trữ có quyền tách biệt. Cấu hình log phải được bảo vệ bằng policy và drift detection; không để admin của workload tự xóa bằng chứng về thay đổi của chính họ.

## 20. Audit logging trong CI/CD và supply chain

Ghi nhận:

- Repository, branch/ref, commit và actor.
- Workflow trigger và runner identity.
- Approval/review và bypass.
- Secret/token access theo event phù hợp, không log giá trị.
- Build artifact digest, SBOM, provenance và signer identity.
- Registry push/pull/delete và tag mutation.
- Deployment target, environment, approver và result.
- Rollback, emergency deploy và exception.

Liên kết commit → build run → artifact digest → deployment để có thể xác định phiên bản nào đang chạy khi xảy ra supply-chain incident.

## 21. Kiểm thử audit logging có kiểm soát

Kiểm thử cần xác định event, source, collector, storage, retention và quyền xem. Dùng test identity, synthetic data và staging; không tạo giao dịch thật hoặc log secret.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê service, IdP, gateway, database, cloud control plane, queue và CI/CD.
2. **Kiểm tra event coverage:** thực hiện test login, denied access, permission change và data export giả.
3. **Kiểm tra schema:** xác minh actor, action, target, outcome, tenant, timestamp và correlation ID.
4. **Kiểm tra identity:** giả lập service/delegated actor và xác minh nguồn được ghi đúng.
5. **Kiểm tra redaction:** dùng marker giả cho token/PII và xác minh không xuất hiện raw trong log.
6. **Kiểm tra integrity:** xác minh app identity không thể sửa/xóa event đã lưu.
7. **Kiểm tra delivery:** mô phỏng collector unavailable, retry, duplicate và recovery trong test.
8. **Kiểm tra ordering/time:** xác minh event timestamp, ingest time, sequence và clock skew.
9. **Kiểm tra retention/access:** xác minh role đọc/export/delete và expiry policy.
10. **Kiểm tra alert:** tạo synthetic pattern cho privilege change hoặc bulk access.
11. **Kiểm tra incident retrieval:** truy vết một test request xuyên gateway/service/worker.
12. **Retest:** xác minh event không bị mất sau deployment hoặc schema migration.

Không tắt logging production, sửa audit record thật hoặc tạo event chứa credential thật để kiểm thử. Dùng test namespace và marker vô hại.

## 22. Ghi nhận finding và ưu tiên xử lý

Một finding audit logging nên ghi event type, source, coverage gap, schema field thiếu, delivery/integrity issue, retention/access policy, evidence và owner.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Privileged action không được audit | Không truy vết thay đổi quyền/cấu hình | Thêm event ở control plane và application |
| Không ghi actor/delegated identity | Không biết ai yêu cầu thao tác | Ghi principal và on-behalf-of context |
| Log chứa token/PII | Credential/privacy exposure | Redact tại source và giảm payload |
| Application có thể xóa audit | Mất bằng chứng khi bị compromise | Tách quyền và immutable storage |
| Collector drop event | Blind spot trong timeline | Durable buffer, retry, gap monitoring |
| Timestamp không đồng bộ | Timeline sai | NTP/time service và ingest timestamp |
| Tenant context bị mất | Không xác định phạm vi cross-tenant | Propagate canonical tenant reference |
| Retention không có policy | Evidence quá ngắn hoặc privacy risk | Retention class, expiry và legal hold |
| Audit access không được log | Không biết ai đọc evidence | Audit mọi search/export/admin action |

Ưu tiên theo mức độ nhạy cảm của event, khả năng attacker xóa evidence, asset được bảo vệ và nghĩa vụ điều tra. Mất audit cho IAM change hoặc secret access thường nghiêm trọng hơn thiếu log debug của một endpoint ít rủi ro.

## 23. Ví dụ: audit trail cho thao tác cấp quyền

Một SaaS cho phép tenant admin mời user, gán role và thu hồi membership. Nền tảng cũng có support operator với quyền delegated cross-tenant.

Audit design:

- Ghi `membership.invite`, `membership.role_changed`, `membership.revoked` và `support.access_started/ended`.
- Event chứa actor đã xác minh, target user reference, tenant ID canonical, role trước/sau, outcome, approval/ticket và correlation ID.
- Không ghi invite token, password hoặc session cookie.
- Event được gửi qua durable outbox tới collector trung tâm.
- Storage audit có immutable retention; application role chỉ được append, không được delete.
- Support access yêu cầu ticket, approver, expiry và event kết thúc.
- Alert khi một actor thay đổi nhiều role admin hoặc support access ngoài giờ bất thường.
- Incident response có thể truy vết ai cấp quyền, ai phê duyệt và service nào thực hiện thay đổi.

Trong test, nhóm tạo membership giả, nâng role rồi thu hồi. Họ xác minh event có before/after role, tenant context và outcome; collector xử lý duplicate không tạo bản ghi nghiệp vụ trùng; dashboard không hiển thị raw token hoặc PII không cần thiết.

## 24. Những hiểu lầm thường gặp

- **“Application log là audit log.”** Application log có thể thiếu actor, target, outcome và integrity.
- **“Chỉ cần log login.”** Permission, data access, admin, deployment và control-plane change cũng quan trọng.
- **“Log càng nhiều càng tốt.”** Ghi quá mức tăng privacy risk và làm điều tra khó hơn.
- **“Collector đang chạy nghĩa không mất event.”** Cần đo delivery, sequence gap và source coverage.
- **“Log ở cùng server là đủ.”** Attacker có quyền host có thể xóa cả application và log.
- **“Hash log đảm bảo log đầy đủ.”** Integrity không chứng minh producer đã ghi mọi event.
- **“Timestamp từ client đủ tin cậy.”** Cần source time, ingest time và clock synchronization.
- **“Không có event nghĩa hành động không xảy ra.”** Có thể source không được instrument hoặc pipeline bị lỗi.
- **“Không cần audit người đọc log.”** Search/export audit cũng có thể tiết lộ dữ liệu nhạy cảm.
- **“Giữ log vô thời hạn là an toàn.”** Retention quá dài tăng privacy và exposure risk.
- **“Redaction ở dashboard là đủ.”** Raw secret có thể còn trong storage và backup.
- **“Sampling mọi event để giảm chi phí là được.”** Event bắt buộc phải có coverage đầy đủ theo policy.

## 25. Checklist audit logging review

- [ ] Đã xác định sự kiện cần audit theo identity, data, admin, cloud, CI/CD và incident chưa?
- [ ] Audit event phân biệt với application/debug log và metric chưa?
- [ ] Schema có event ID, actor, action, target, outcome, time, source và correlation ID không?
- [ ] Delegated/service identity và tenant context được ghi đúng không?
- [ ] Privileged action, permission change và data export có audit không?
- [ ] Before/after diff chỉ chứa field cần thiết và đã redact secret/PII chưa?
- [ ] Clock sync, event ordering, sequence và ingest time có được kiểm soát không?
- [ ] Structured logging và input normalization chống log injection chưa?
- [ ] Log được truyền qua kênh xác thực/mã hóa và có durable buffer/retry không?
- [ ] App identity không thể sửa/xóa audit record đã lưu không?
- [ ] Immutable storage/hash/signature/integrity control có phù hợp không?
- [ ] Retention, legal hold, deletion và access control có owner không?
- [ ] Mọi search/export/admin action trên audit log có được audit không?
- [ ] Alert bao phủ privilege escalation, bulk export, policy change và logging disable không?
- [ ] Pipeline drop/lag/sequence gap được giám sát không?
- [ ] Test bao phủ redaction, duplicate, outage, retrieval và schema migration chưa?
- [ ] Incident runbook có bảo toàn evidence và xác định coverage gap không?

## Kết luận

Audit logging tạo bằng chứng có thể truy vết về actor, hành động, tài nguyên, kết quả và ngữ cảnh. Thiết kế tốt cần event schema nhất quán, identity và tenant context đáng tin, timestamp/correlation phù hợp, redaction dữ liệu nhạy cảm, pipeline đáng tin cậy, storage chống sửa/xóa và retention có kiểm soát. Khi audit bao phủ cả application, identity, data, cloud, CI/CD và chính hệ thống log, tổ chức có thể phát hiện thay đổi bất thường, xác định phạm vi sự cố và chứng minh các hành động quan trọng đã được thực hiện như thế nào.
