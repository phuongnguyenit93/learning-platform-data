# Giám sát chính công cụ điều phối và chuẩn bị phương án thủ công

> **Chương:** Công cụ và tự động hóa  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Bảo đảm tổ chức vẫn phát hiện, điều phối và ghi nhận incident khi chính nền tảng alerting, paging, chat-ops hoặc incident orchestration bị suy giảm. Bài thực hành xây dựng giám sát end-to-end cho đường đi của alert, phân biệt lỗi công cụ với lỗi dịch vụ, thiết kế fallback thủ công có kiểm soát và diễn tập chuyển đổi trở lại tự động.

Bài thực hành sử dụng Northstar Tickets giả định. Các tên hệ thống, role, ngưỡng và số liệu là dữ liệu đào tạo. Không dùng contact cá nhân, token hoặc tài khoản riêng trong tài liệu. Fallback phải theo policy, access control, authority matrix và audit requirements của tổ chức.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Vẽ dependency map cho alerting, paging và incident orchestration.
2. Giám sát toàn bộ đường đi từ alert firing tới responder engaged, không chỉ trạng thái một service.
3. Xây health checks cho API, webhook, queue, notification delivery, ACK, identity, secrets, DNS và vendor dependency.
4. Phân biệt lỗi của nền tảng điều phối với lỗi của service được giám sát.
5. Phát hiện silent failure, queue backlog, dead-letter, rate limit, auth expiry và duplicate notification.
6. Thiết kế monitor độc lập để phát hiện khi hệ thống monitoring chính bị hỏng.
7. Xác định điều kiện kích hoạt manual fallback theo severity, thời gian và độ tin cậy.
8. Tổ chức call tree thủ công theo role và schedule đã được phê duyệt.
9. Giữ nguyên approval, least privilege, dual control và audit khi chuyển sang manual mode.
10. Đồng bộ incident ID, severity, owner, timeline, decisions và status qua kênh dự phòng.
11. Khôi phục tự động hóa an toàn, đối soát sự kiện và tránh page trùng.
12. Diễn tập các tình huống công cụ lỗi đồng thời với service incident.

## 2. Kịch bản Northstar Tickets

Northstar Tickets dùng các thành phần sau để điều phối incident:

- Monitoring phát hiện SLI/SLO breach và tạo alert.
- Alert router nhóm và gửi alert theo service, severity và domain.
- Paging platform resolve schedule, gửi page và ghi nhận ACK.
- Chat-ops bot tạo incident channel, đăng summary và cập nhật status.
- Incident management system giữ record, timeline, decision và action.
- Webhook/API kết nối các hệ thống với nhau.
- Identity provider và secrets manager cấp quyền cho integration.
- Queue/broker xử lý event khi downstream chậm.
- Vendor notification provider gửi SMS/voice/push theo hợp đồng.

Trong một SEV-2 checkout incident, checkout SLI giảm nhưng responder không nhận page. Alert router cho biết notification đã gửi; paging dashboard không có delivery confirmation. Chat-ops bot cũng không tạo được incident channel. Nhóm chưa biết service đang lỗi nặng hơn hay chỉ đường điều phối bị lỗi.

Bài tập yêu cầu thiết kế hai khả năng ứng phó đồng thời:

1. Xác minh service impact bằng telemetry độc lập.
2. Duy trì incident response qua fallback đã được phê duyệt nếu automation không đáng tin cậy.

## 3. Phân biệt orchestration tooling incident và service incident

| Tình huống | Phân loại ban đầu | Hành động |
| --- | --- | --- |
| Paging API lỗi, service SLI bình thường | Tooling incident | Gọi owner của paging/orchestration; kiểm tra coverage |
| Service SLI breach, page delivery thành công | Service incident | Incident response theo severity |
| Service SLI breach và paging không hoạt động | Service incident + tooling incident | Kích hoạt manual fallback; điều phối hai workstream |
| Chat-ops bot lỗi nhưng paging và record hoạt động | Integration/tooling degradation | Dùng record/chat thủ công theo policy |
| Alert không firing do monitoring pipeline lỗi | Observability incident; service impact chưa rõ | Dùng independent synthetic/telemetry source |
| Người trực không ACK nhưng page đã delivered | Responder coverage/escalation issue | Gọi secondary theo no-ACK policy; không kết luận paging lỗi |
| ACK được ghi nhưng responder không engaged | Handoff/engagement gap | Xác nhận owner, action và next update |

Một hệ thống điều phối khỏe không chứng minh service khỏe. Một service không có alert cũng không chứng minh monitoring khỏe. Cần kiểm tra độc lập cả hai.

## 4. Kiến trúc đường đi của alert

```mermaid
flowchart LR
    A[Service telemetry] --> B[Alert evaluation]
    B --> C[Alert router]
    C --> D[Paging API]
    D --> E[Schedule resolution]
    E --> F[Push / SMS / Voice]
    F --> G[Responder ACK]
    G --> H[Engaged responder]
    C --> I[Chat-ops webhook]
    I --> J[Incident channel]
    I --> K[Incident record API]
    K --> L[Timeline / decisions / actions]
    M[Independent canary] --> N[Tool health monitor]
    D --> N
    I --> N
    K --> N
```

Đường đi cần được đo theo từng transition. Chỉ theo dõi trạng thái API 200 không đủ: API có thể nhận request nhưng không deliver page; webhook có thể trả 2xx nhưng downstream bot không tạo channel; page có thể delivered nhưng không có ACK hoặc engagement.

## 5. Lập dependency map của công cụ điều phối

| Thành phần | Phụ thuộc | Failure mode cần theo dõi |
| --- | --- | --- |
| Alert evaluation | Metrics/logs, rule engine, scheduler, storage | Rule không chạy, dữ liệu thiếu, evaluation trễ |
| Alert router | Config, labels, routing tree, network | Route miss, duplicate route, config reload fail |
| Paging API | Identity, rate limit, vendor API | 401/403, 429, 5xx, latency, timeout |
| Schedule resolver | On-call calendar, timezone, directory | Không có primary, schedule stale, timezone gap |
| Notification provider | SMS/voice/push gateway, carrier | Delivery delay, bounce, provider outage |
| ACK service | Mobile/web client, auth, event store | ACK không được ghi hoặc ghi trùng |
| Chat-ops | Webhook, bot token, chat API, channel permission | Bot offline, token expired, channel creation denied |
| Incident record | API, database, object storage, identity | Không tạo được record, update conflict, read-only mode |
| Queue/broker | Storage, consumer, retention, network | Backlog, partition lag, dead-letter growth |
| Identity/secrets | IdP, secret store, certificate rotation | Token expiry, permission drift, certificate expiry |
| DNS/network/time | DNS resolver, routes, NTP/clock | Name resolution, connectivity, clock skew |
| External vendor | Vendor control plane/status/API | Outage, quota, contract support gap |

Map cần có cả technical dependency và operational dependency. Ví dụ, incident record có thể hoạt động nhưng identity provider lỗi khiến responder không đăng nhập được; đây là access failure dù API backend vẫn khỏe.

## 6. Xác định service level cho chính công cụ điều phối

Không nhất thiết mọi thành phần tooling có cùng SLO. Xác định mục tiêu theo vai trò của nó trong response.

| Capability | Điều cần đo | Mục tiêu cần tổ chức phê duyệt |
| --- | --- | --- |
| Alert evaluation | Tỷ lệ rule evaluation thành công và độ trễ | Không bỏ lỡ critical signal |
| Alert routing | Tỷ lệ alert được route đúng receiver | Không có critical alert bị drop |
| Page delivery | Tỷ lệ notification được provider xác nhận | Delivery trong response objective |
| Schedule resolution | Tỷ lệ resolve được primary/backup hợp lệ | Không có coverage gap |
| ACK ingestion | Thời gian từ responder ACK tới event được ghi | ACK không bị mất hoặc trễ |
| Incident creation | Thời gian từ trigger tới record/channel sẵn sàng | Responder có nơi phối hợp |
| Record update | Tỷ lệ update thành công và conflict | Timeline/decision không bị mất |
| End-to-end canary | Từ synthetic alert tới test ACK và record entry | Kiểm tra toàn pipeline |

Các mục tiêu và ngưỡng phải lấy từ incident response policy và risk assessment. Không dùng một con số chung cho mọi tổ chức hoặc mọi severity.

## 7. Monitor end-to-end thay vì chỉ monitor từng API

Một canary tốt kiểm tra một transaction tổng hợp xuyên suốt:

1. Tạo synthetic alert có nhãn test và correlation ID.
2. Gửi vào test route riêng.
3. Xác minh alert router nhận và route đúng.
4. Xác minh paging sandbox/test receiver nhận notification.
5. ACK bằng test responder identity được phê duyệt.
6. Xác minh ACK event được ghi.
7. Xác minh chat-ops tạo test thread/channel hoặc post thành công.
8. Xác minh incident record test được tạo/cập nhật.
9. Đối chiếu correlation ID xuyên suốt các thành phần.
10. Xóa/đóng test artifact theo retention policy, không xóa audit event.

Canary không được page nhân viên thật, tạo incident giả trên production queue hoặc kích hoạt remediation. Dùng sandbox, test schedule và test receiver riêng.

### 7.1. Canary health result

| Kết quả | Ý nghĩa |
| --- | --- |
| All stages pass | End-to-end path hoạt động tại thời điểm test |
| Alert routed, page not delivered | Paging/provider/schedule branch lỗi |
| Page delivered, ACK missing | Test receiver/client/ACK ingestion cần kiểm tra |
| ACK stored, chat post fails | Chat-ops integration degradation |
| Chat post succeeds, record update fails | Incident record API/permission/storage issue |
| Canary itself cannot start | Independent monitor/canary runner failure |
| Result stale | Không thể khẳng định pipeline hiện tại khỏe |

Một canary pass không chứng minh mọi route, severity, timezone hoặc vendor path đều hoạt động. Cần test coverage theo route class và schedule boundary.

## 8. Các tín hiệu sức khỏe cần thu thập

| Nhóm tín hiệu | Metric/event | Ý nghĩa |
| --- | --- | --- |
| Availability | API success ratio, health check result | Endpoint có phản hồi |
| Latency | p50/p95/p99, queue wait, provider response time | Thời gian xử lý |
| Delivery | Accepted, delivered, bounced, failed | Notification đã tới đâu |
| ACK | ACK rate, ACK ingestion latency, duplicate ACK | Responder có xác nhận |
| Engagement | Time-to-engage, owner assignment, first action | Có người thực sự tiếp quản |
| Routing | Route match, no receiver, fallback receiver | Alert có tới đúng nhóm |
| Queue | Depth, oldest age, consumer lag, dead-letter count | Event có bị nghẽn |
| Integration | Webhook attempts, retries, 4xx/5xx, timeout | Kết nối giữa công cụ |
| Auth | 401/403, token expiry, cert expiry, permission drift | Quyền truy cập |
| Capacity | Rate limit, quota, worker saturation, concurrency | Có bị giới hạn tải |
| Data integrity | Missing event, duplicate event, sequence gap | Audit/timeline có đủ |
| Dependency | DNS, network, IdP, secrets, vendor status | Nền tảng phụ thuộc có khỏe |

Không đưa incident ID, user ID, email, phone number hoặc raw payload có cardinality cao vào metric labels. Dùng correlation ID trong log/tracing có kiểm soát và retention phù hợp.

## 9. Dashboard cho orchestration health

Một dashboard nên có các vùng:

- **End-to-end canary:** last success, stage latency, correlation ID.
- **Alert pipeline:** evaluated, firing, routed, dropped, suppressed và unmatched.
- **Paging:** delivery ratio, provider latency, route/schedule resolution, no-ACK escalation.
- **ACK/engagement:** ACK ingestion delay, time-to-engage, orphan incidents.
- **Chat-ops:** webhook success, bot health, channel creation/post errors.
- **Incident record:** create/update success, API latency, conflict/error count.
- **Queue:** depth, oldest message age, consumer lag, dead-letter rate.
- **Auth/dependencies:** token/cert expiry, IdP errors, DNS, vendor status.
- **Audit:** missing sequence, duplicate event, clock skew.
- **Fallback status:** manual mode active, owner, start time, next review.

Dashboard phải thể hiện freshness. Một panel không có dữ liệu mới cần báo stale/unknown, không để đường biểu đồ đứng yên tạo cảm giác hệ thống bình thường.

## 10. Theo dõi từng trạng thái trong alert lifecycle

Dùng state model nhất quán:

| State | Ý nghĩa | Evidence |
| --- | --- | --- |
| Created | Alert event được tạo | Event ID và timestamp |
| Evaluated | Rule engine đánh giá condition | Evaluation result |
| Routed | Router chọn receiver | Route ID/receiver |
| Accepted | Paging API nhận request | API response/reference |
| Delivered | Provider xác nhận gửi tới endpoint | Delivery receipt |
| ACKed | Responder xác nhận | ACK event/actor role |
| Engaged | Responder bắt đầu triage và cập nhật | Incident note/first action |
| Owned | Có owner chịu trách nhiệm | Owner field/handoff |
| Resolved | Condition được xử lý và xác minh | Recovery evidence |

Các state không thể thay thế cho nhau. API accepted không có nghĩa notification delivered; delivered không có nghĩa ACK; ACK không có nghĩa engaged; alert resolved không có nghĩa incident closed.

### 10.1. Các latency cần đo

- Evaluation latency: event condition tới rule evaluation.
- Routing latency: evaluated tới route decision.
- Delivery latency: accepted tới provider delivery receipt.
- ACK latency: delivered tới ACK.
- Engagement latency: ACK tới first verified action/update.
- Incident record latency: declare tới record sẵn sàng.
- End-to-end latency: canary start tới test responder engaged.

Đo cả percentile và phân bố theo severity/route. Average có thể che các trường hợp critical bị trễ rất lâu.

## 11. Giám sát queue và event integrity

Queue là nơi alert/event có thể bị giữ lại khi downstream chậm. Theo dõi:

- Queue depth và oldest message age.
- Consumer lag và processing throughput.
- Retry count và retry age.
- Dead-letter queue (DLQ) depth.
- Duplicate event rate.
- Missing sequence/correlation IDs.
- Poison message và schema validation failures.
- Backpressure, partition imbalance và quota.

### 11.1. Decision table cho queue

| Kết quả | Nhánh xử lý |
| --- | --- |
| Queue thấp, consumer lag bình thường | Theo dõi và tiếp tục |
| Queue tăng, consumer còn hoạt động | Kiểm tra throughput, downstream latency và backpressure |
| Oldest message vượt response objective | Escalate queue owner; đánh giá alert delivery impact |
| DLQ tăng đột biến | Kiểm tra schema/poison event; giữ mẫu evidence |
| Duplicate events tăng | Kiểm tra retry/idempotency; tránh tạo page/incident trùng |
| Queue không có dữ liệu nhưng producer đang phát event | Kiểm tra pipeline, partition, consumer và telemetry |
| Metrics stale | Giữ UNKNOWN; dùng broker/consumer source độc lập |

Không xóa DLQ hoặc purge queue để làm dashboard xanh khi chưa có approval, retention check và kế hoạch replay/reconciliation.

## 12. Giám sát webhook và API integration

Webhook/API có thể trả lỗi ở nhiều lớp:

- DNS resolution.
- TLS/certificate.
- Authentication/authorization.
- Rate limiting/quota.
- Request schema.
- Endpoint timeout.
- Downstream processing.
- Response acknowledgment.
- Retry exhaustion.

Ghi correlation ID và idempotency key cho mỗi event. Retry phải có exponential backoff, jitter, retry budget và dead-letter policy. Không retry vô hạn vì có thể tạo storm hoặc duplicate side effect.

### 12.1. Integration test matrix

| Test | Inject | Kết quả mong đợi |
| --- | --- | --- |
| API timeout | Test endpoint delay | Retry bounded; event không mất |
| HTTP 401 | Test token invalid | Alert auth failure; không retry vô hạn |
| HTTP 403 | Test permission denied | Escalate access owner; giữ audit |
| HTTP 429 | Test rate limit | Backoff theo policy và theo dõi backlog |
| HTTP 5xx | Test downstream unavailable | Queue giữ event và replay có kiểm soát |
| Invalid schema | Test payload thiếu field | DLQ, schema alert, không drop im lặng |
| Duplicate delivery | Gửi cùng test event hai lần | Consumer idempotent, một logical incident |
| Out-of-order event | Đảo thứ tự test events | Timeline giữ source timestamp và sequence |

Chạy test trên sandbox/staging đã được phê duyệt. Không cố tình làm hỏng integration production.

## 13. Theo dõi identity, secrets và certificate

Các lỗi identity thường làm integration dừng đột ngột:

- OAuth client secret hết hạn.
- Token audience/scope sai.
- Service account bị disable.
- RBAC permission drift.
- Certificate sắp hết hạn hoặc chain không hợp lệ.
- Secret rotation không đồng bộ giữa producer và consumer.
- IdP outage hoặc SSO unavailable.

Theo dõi expiry trước khi tới ngưỡng policy, kiểm tra quyền bằng synthetic identity không có quyền production rộng, và cảnh báo khi rotation job thất bại. Không ghi secret/token vào log hoặc incident record.

### 13.1. Auth branch

- 401: xác minh token issuance, expiry, audience và clock; gọi identity owner.
- 403: xác minh RBAC/scope và change history; không cấp quyền rộng để “thử”.
- Certificate error: kiểm tra chain, expiry và rotation status; dùng certificate đã duyệt.
- IdP unavailable: kích hoạt break-glass theo policy nếu cần; ghi approval/audit.
- Secret mismatch: dừng rotation rollout và gọi secret owner; không paste secret vào chat.

## 14. Monitor the monitor: giám sát độc lập

Nếu hệ thống monitoring chính bị lỗi, nó có thể không cảnh báo được chính lỗi của mình. Dùng independent observer ở failure domain khác:

- Canary runner độc lập với alert router.
- Synthetic transaction gửi tới test receiver riêng.
- External uptime check cho public control-plane endpoint nếu được phép.
- Audit log/heartbeat được scrape bởi monitoring thứ hai.
- Scheduled test page tới sandbox receiver.
- Queue age được đo từ broker hoặc consumer độc lập.
- Watchdog kiểm tra last successful canary và alert khi quá hạn.

Independent observer cần tránh dùng cùng DNS, IdP, network path, secrets store hoặc cloud region với hệ thống chính nếu các dependency đó là failure mode cần phát hiện. Nếu mọi monitor cùng phụ thuộc một control plane, chúng có thể cùng im lặng.

### 14.1. Phân loại độc lập

| Mức | Mô tả | Ví dụ |
| --- | --- | --- |
| Same process | Health endpoint trong chính service | Có thể không phát hiện worker deadlock |
| Same cluster | Monitor ở pod/namespace khác cùng cluster | Không phát hiện cluster/network outage |
| Separate failure domain | Monitor ở account/region/network riêng | Có thể phát hiện control-plane hoặc cluster outage |
| Human/manual | Test call tree hoặc verification thủ công | Dùng khi automation không đáng tin |

Không cần tạo một hệ thống monitor phức tạp bằng production stack thứ hai nếu rủi ro thấp. Chọn mức độc lập theo criticality và blast radius.

## 15. Cảnh báo khi chính alerting path bị lỗi

Các trigger có thể bao gồm:

- Không có canary success trong freshness window.
- Critical alert firing nhưng không có route/delivery receipt.
- Delivery latency vượt response objective.
- Không resolve được primary/secondary schedule.
- ACK event không được ghi sau khi test receiver xác nhận.
- Incident record create/update failure tăng.
- Webhook retry/DLQ vượt threshold.
- Token/certificate sắp hết hạn hoặc auth error tăng.
- Queue oldest age tăng.
- Event sequence gap hoặc duplicate tăng.

Mỗi trigger phải có owner và escalation riêng. Alert về paging platform không được route duy nhất qua paging platform đó. Dùng kênh giám sát/fallback độc lập đã được phê duyệt.

## 16. Phân tích failure mode và decision tree

```mermaid
flowchart TD
    A[Independent canary or pipeline alert] --> B{Canary valid and fresh?}
    B -- No --> C[Check canary runner/source]
    B -- Yes --> D{Alert evaluation/routing passed?}
    D -- No --> E[Alert pipeline tooling incident]
    D -- Yes --> F{Page delivered?}
    F -- No --> G[Paging/provider/schedule branch]
    F -- Yes --> H{ACK recorded?}
    H -- No --> I[No-ACK responder escalation]
    H -- Yes --> J{Responder engaged?}
    J -- No --> K[Ownership/handoff escalation]
    J -- Yes --> L{Chat and incident record updated?}
    L -- No --> M[Integration/record fallback]
    L -- Yes --> N[Automation path operational]
    E --> O[Assess manual fallback trigger]
    G --> O
    I --> O
    K --> O
    M --> O
    C --> P[Keep tooling state unknown]
```

Luôn phân biệt lỗi của pipeline với lỗi của responder và lỗi của service. Không page toàn bộ tổ chức khi chưa xác định route; dùng escalation tree có owner và scope.

## 17. Khi nào kích hoạt manual fallback?

Manual fallback cần có trigger rõ. Ví dụ:

- SEV-1/SEV-2 đang diễn ra nhưng primary paging path không thể chứng minh delivery.
- Critical alert không có delivery receipt trong response window đã duyệt.
- Schedule resolver không trả được primary/backup.
- Incident record/chat-ops không khả dụng và nhóm không thể ghi nhận decision/action.
- Identity/provider outage làm automation mất quyền.
- Independent canary xác nhận orchestration path fail.
- Có nguy cơ silent failure và không có cách khôi phục automation trong objective.

Không kích hoạt fallback chỉ vì một dashboard có warning nếu paging, ACK và incident record vẫn hoạt động. Fallback phải tương xứng với phạm vi lỗi và được Incident Commander hoặc authority theo policy xác nhận.

### 17.1. Fallback decision table

| Điều kiện | Hành động |
| --- | --- |
| Một integration lỗi, các đường khác còn hoạt động | Dùng đường còn hoạt động; mở tooling workstream |
| Paging không deliver, service incident critical | Kích hoạt call tree thủ công qua kênh dự phòng |
| Chat-ops lỗi nhưng bridge và record hoạt động | Tạo channel/summary thủ công theo approved process |
| Incident record lỗi, chat/bridge hoạt động | Scribe dùng temporary controlled log duy nhất |
| IdP lỗi, người trực không đăng nhập được | Break-glass theo policy; ghi approval và audit |
| Tooling lỗi nhưng chưa có service impact | Tooling incident; tăng monitoring độc lập và kiểm tra coverage |
| Không xác định được người đang trực | Gọi duty manager/role-based escalation path |

## 18. Thiết kế manual fallback plan

Fallback phải là một quy trình được thiết kế và diễn tập trước, không phải improvisation trong lúc incident.

### 18.1. Thành phần bắt buộc

1. Trigger và authority kích hoạt.
2. Kênh out-of-band được phê duyệt.
3. Role-based contact directory và schedule source.
4. Primary, secondary và duty manager path.
5. Incident ID và severity convention.
6. Message template và ACK semantics.
7. Temporary incident record và Scribe owner.
8. Decision/action log và timestamp UTC.
9. Approval/dual control cho high-risk action.
10. Escalation khi người nhận không phản hồi.
11. Điều kiện dừng fallback.
12. Quy trình chuyển về automation và reconciliation.

### 18.2. Fallback flow

```mermaid
flowchart TD
    A[Automation path failure confirmed] --> B[IC or authority activates manual mode]
    B --> C[Assign manual coordinator and scribe]
    C --> D[Resolve primary role from protected directory]
    D --> E[Contact primary through approved out-of-band channel]
    E --> F{ACK within policy window?}
    F -- Yes --> G[Confirm engaged owner and next update]
    F -- No --> H[Contact secondary]
    H --> I{ACK?}
    I -- No --> J[Duty manager escalation]
    I -- Yes --> G
    G --> K[Open controlled incident record]
    K --> L[Run incident response with approval gates]
    L --> M[Automation restored and tested]
    M --> N[Reconcile events, decisions and actions]
    N --> O[IC approves return to normal mode]
```

### 18.3. Kênh fallback

Ví dụ loại kênh cần được tổ chức phê duyệt:

- Corporate voice bridge độc lập với chat-ops.
- Protected on-call directory.
- Secondary paging provider đã test.
- Approved emergency conference line.
- Restricted offline copy của runbook và role contact references.
- Controlled temporary incident log có owner.

Không dùng tài khoản chat cá nhân, nhóm consumer hoặc số điện thoại lấy từ nguồn không xác thực.

## 19. Contact directory theo role

Runbook lưu role alias, không lưu thông tin liên hệ cá nhân.

| Role reference | Dùng khi | Nguồn resolve |
| --- | --- | --- |
| service-primary-oncall | Triage service | Protected on-call schedule |
| service-secondary-oncall | Primary không ACK | Protected on-call schedule |
| incident-duty-manager | Escalation coverage | Duty rota |
| incident-commander-pool | Điều phối incident | IC schedule |
| orchestration-platform-owner | Paging/chat-ops/record failure | Platform duty directory |
| identity-duty-owner | SSO/token/RBAC issue | Identity on-call schedule |
| observability-duty-owner | Monitoring/canary failure | Observability rota |
| security-incident-lead | Security signal | Restricted security directory |
| vendor-paging-support | Notification provider failure | Approved vendor directory |

Directory cần có role ID, scope, primary/backup schedule, timezone, contact methods, authority, last verified và next review. Contact cá nhân chỉ được resolve qua hệ thống được bảo vệ và theo least privilege.

## 20. Manual communication protocol

Mỗi manual page cần có:

- Incident ID và timestamp UTC.
- Service/environment và severity.
- Impact đã xác minh và unknowns.
- Vì sao automation không đáng tin.
- Vai trò được yêu cầu nhận.
- ACK instruction và response window theo policy.
- Next action và next update.
- Temporary record/bridge reference.

Mẫu:

```text
MANUAL PAGE — INC-TRAINING-010
Time: 2026-12-01T11:45:00Z
Service: booking-api / production
Severity: SEV-2 (provisional)
Impact: checkout completion below approved threshold in region-a
Verified: alert fired; paging delivery receipt missing
Unknown: whether primary notification reached device
Requested role: booking-primary-oncall
Action: ACK through approved voice bridge and confirm engagement
Next update: 11:55 UTC
Record: temporary-incident-log/INC-TRAINING-010
```

ACK phải được xác nhận bằng phương thức đã định nghĩa. “Đã gửi tin nhắn” không phải ACK; ACK cũng không thay cho engaged owner và first action.

## 21. Temporary incident record khi hệ thống chính không hoạt động

Temporary record phải được kiểm soát như record chính:

- Một incident ID.
- Một canonical temporary file/location.
- Một Scribe/editor owner.
- Version hoặc sequence number.
- UTC timestamp và actor role.
- Facts, hypotheses, unknowns tách biệt.
- Decision IDs, authority, rationale và review trigger.
- Action IDs, owner, ETA và acceptance.
- Evidence references có access control.
- Handoff và receiver ACK.

Không lưu raw PII, secret hoặc customer payload trong bản offline. Khi hệ thống phục hồi, import theo thứ tự và giữ nguồn gốc, version, timestamps và audit trail.

### 21.1. Temporary record skeleton

```yaml
incident_id: "INC-TRAINING-010"
mode: "manual-fallback"
started_at_utc: "2026-12-01T11:45:00Z"
activated_by_role: "incident-commander"
reason: "paging delivery cannot be verified"
severity: "SEV-2-provisional"
state: "investigating"
scribe_role: "incident-scribe"
canonical_temp_record: "restricted-fallback-log/INC-TRAINING-010"
channels:
  voice_bridge_ref: "approved-emergency-bridge"
  chat_fallback_ref: "approved-backup-channel"
verified_facts:
  - "critical alert fired"
  - "paging delivery receipt is missing"
unknowns:
  - "whether primary device received the notification"
decisions: []
actions: []
next_update_at_utc: "2026-12-01T11:55:00Z"
```

## 22. Approval, least privilege và dual control trong manual mode

Manual fallback không được làm suy yếu security control.

- Dùng identity đã xác thực và role phù hợp.
- Break-glass chỉ dùng theo policy, có approver, scope, expiry và audit.
- High-risk/destructive action vẫn cần approval/dual control.
- Không chia sẻ password/token qua voice, SMS hoặc chat.
- Không ghi credential vào temporary log.
- Không cấp quyền production rộng để xử lý nhanh.
- Nếu không thể xác minh authority, dừng action và gọi duty manager.
- Ghi mọi approval, actor role, timestamp và action result.
- Thu hồi emergency access ngay khi không còn cần.
- Kiểm tra audit trail sau khi IdP/record system phục hồi.

Nếu công cụ approval không hoạt động, dùng phương án khẩn cấp đã được policy phê duyệt. Không tự tạo cơ chế phê duyệt miệng cho hành động rủi ro cao.

## 23. Chống alert storm và xử lý duplicate khi chuyển fallback

Khi automation chập chờn, một alert có thể được gửi nhiều lần qua nhiều đường. Cần:

- Giữ incident ID/correlation ID nhất quán.
- Dedupe theo fingerprint và time window đã định.
- Ghi route/source để phân biệt duplicate với incident mới.
- Chỉ một role điều phối canonical incident.
- Không tạo incident mới chỉ vì cùng alert được gửi qua kênh fallback.
- Nếu scope hoặc impact thay đổi, cập nhật incident hiện tại hoặc mở linked incident theo policy.
- Giữ event audit; không xóa duplicate event để che lỗi.
- Kiểm tra suppression không che critical alert mới.

Dedupe không được gộp hai incident độc lập chỉ vì cùng service hoặc cùng alert name. Cần kiểm tra cohort, time window, failure mode và correlation.

## 24. Khi automation được khôi phục

Không chuyển về normal mode chỉ vì API health endpoint trả 200.

Recovery gates:

1. Independent canary pass qua alert evaluation, routing, test delivery, ACK, chat-ops và record.
2. Queue backlog đã drain hoặc có kế hoạch xử lý rõ.
3. DLQ đã phân loại; replay chỉ theo approval và idempotency.
4. Schedule resolver trả đúng primary/secondary.
5. Auth/token/certificate được xác minh.
6. Incident record update không còn conflict.
7. Audit events đầy đủ, không có sequence gap chưa giải thích.
8. Test page không chạm người thật.
9. IC/platform owner xác nhận normal mode.
10. Manual coordinator thông báo chuyển mode và thời điểm.

### 24.1. Reconciliation sau outage

Đối chiếu:

- Alert events đã firing trong thời gian automation lỗi.
- Những alert đã route/deliver/ACK qua manual fallback.
- Incident IDs được tạo thủ công.
- Decision/action records.
- Duplicate và missing event.
- Schedule/ownership changes.
- Approval/break-glass events.
- Queue/DLQ items và replay status.
- Communication updates và handoff.

Giữ cả temporary record và canonical record link; không ghi đè audit trail của một bên bằng bên kia.

## 25. Manual fallback readiness checklist

- [ ] Có trigger và authority kích hoạt.
- [ ] Có independent evidence xác định automation failure.
- [ ] Có protected role-based directory.
- [ ] Primary/secondary/duty manager schedule được xác minh.
- [ ] Out-of-band channel đã được test.
- [ ] Message/ACK template có sẵn.
- [ ] Temporary record location có quyền phù hợp.
- [ ] Có Scribe và manual coordinator backup.
- [ ] Có approval/dual-control procedure.
- [ ] Có stop/escalation conditions.
- [ ] Có quy tắc dedupe và incident ID.
- [ ] Có recovery/reconciliation plan.
- [ ] Có retention và access revocation process.
- [ ] Đã tabletop trong kỳ review.

## 26. Bài thực hành A — Thiết kế orchestration health dashboard

Chọn một nền tảng alert/paging/incident management giả định. Xây dashboard gồm:

1. End-to-end canary success và last-success age.
2. Alert evaluation/routing success.
3. Page delivery latency và failure.
4. Schedule resolution coverage.
5. ACK ingestion và time-to-engage.
6. Chat-ops/webhook/record API health.
7. Queue depth, oldest age và DLQ.
8. Identity/token/certificate health.
9. Vendor dependency status.
10. Independent monitor state.

Với mỗi panel ghi metric, source, freshness, threshold reference, owner và action khi bất thường. Không dùng PII hoặc high-cardinality identifiers làm metric labels.

## 27. Bài thực hành B — Xây dựng manual fallback call tree

Dùng role references:

- service-primary-oncall
- service-secondary-oncall
- incident-commander-pool
- incident-duty-manager
- orchestration-platform-owner
- observability-duty-owner
- security-incident-lead

Thiết kế:

1. Trigger kích hoạt manual mode.
2. Thứ tự gọi và ACK semantics.
3. Timeout/escalation theo policy.
4. Out-of-band bridge.
5. Temporary record.
6. Approval/dual control.
7. Handoff và owner.
8. Điều kiện dừng manual mode.
9. Reconciliation sau recovery.

Không đưa tên, số điện thoại hoặc email cá nhân vào bài nộp.

## 28. Bài thực hành C — Kiểm thử end-to-end canary

Trong sandbox:

- Tạo test alert có correlation ID.
- Route tới test receiver.
- Xác nhận delivery.
- ACK bằng test identity.
- Xác nhận ACK event.
- Gửi chat-ops test message.
- Tạo/cập nhật test incident record.
- Đối chiếu latency và event sequence.
- Xác nhận test không page nhân viên thật.
- Lưu kết quả và owner của lỗi nếu có.

Test tối thiểu các trường hợp: pass, timeout, 401, 403, 429, 5xx, duplicate webhook, missing ACK, queue backlog và record API failure.

## 29. Bài thực hành D — Tabletop khi công cụ điều phối bị lỗi

### 29.1. Kịch bản

Checkout SEV-2 bắt đầu lúc 11:45 UTC. Alert evaluation phát hiện SLI breach nhưng paging provider không trả delivery receipt. Chat-ops bot không tạo channel. Incident record API trả 503. Một responder thấy alert trong dashboard nhưng chưa biết ai đang trực.

### 29.2. Injects

| Mốc | Inject | Năng lực cần thể hiện |
| --- | --- | --- |
| T+0 | Checkout SLI breach | Xác minh service impact độc lập |
| T+2 | Page delivery receipt missing | Xác định paging path failure |
| T+4 | Chat-ops webhook 5xx | Chuyển sang approved backup channel |
| T+6 | Incident record API unavailable | Chỉ định Scribe và temporary record |
| T+8 | Primary chưa ACK | Gọi secondary theo role directory |
| T+10 | IdP token refresh fail | Đánh giá break-glass policy |
| T+13 | Secondary ACK qua voice bridge | Xác nhận engaged owner |
| T+16 | DLQ tăng | Gọi orchestration platform owner |
| T+20 | Service impact tăng sang region thứ hai | Reassess severity, IC và workstream |
| T+25 | Paging API phục hồi nhưng canary chưa pass | Tiếp tục manual mode |
| T+30 | Canary pass, queue còn backlog | Reconciliation trước khi chuyển mode |
| T+40 | Audit events đã đối soát | IC/platform owner phê duyệt return to normal |

### 29.3. Đầu ra

- Orchestration tooling incident record.
- Service incident record hoặc linked incident reference.
- Manual fallback activation decision.
- Call tree/ACK timeline.
- Temporary decision/action log.
- Break-glass approval/audit reference nếu dùng.
- Queue/DLQ reconciliation plan.
- Recovery gates và return-to-normal decision.
- Action items có owner và acceptance.

## 30. Metrics đánh giá fallback và orchestration readiness

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| End-to-end canary success | Canary hoàn thành toàn pipeline / tổng lần chạy hợp lệ | Độ khỏe toàn đường đi |
| Silent failure detection time | Tool failure đến independent detection | Khả năng monitor the monitor |
| Page delivery success | Delivery receipt / page request | Chất lượng notification |
| Schedule resolution success | Route có primary/backup hợp lệ / tổng route test | Coverage |
| ACK ingestion latency | Responder ACK tới event stored | Tính toàn vẹn ACK |
| Time-to-engage | Page tới first verified responder action | Response thực tế |
| Manual fallback activation time | Trigger tới manual mode ready | Readiness dự phòng |
| Manual fallback success | Exercise đạt mục tiêu / tổng exercise | Khả năng duy trì response |
| Reconciliation completeness | Events/decisions/actions được đối soát / tổng dự kiến | Chất lượng phục hồi |
| Duplicate incident rate | Incident trùng do failover | Dedupe correctness |
| Break-glass audit completeness | Emergency access có approval/expiry/audit | Security control |
| Runbook freshness | Fallback được review/test đúng hạn | Khả năng sử dụng |

Không đặt mục tiêu time-to-ACK thấp bằng cách chấp nhận ACK giả. Đo cả engagement và outcome.

## 31. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Monitor chỉ kiểm tra API 200 | Không phát hiện downstream delivery fail | End-to-end canary |
| Paging platform tự giám sát chính nó | Silent failure | Independent observer |
| Không có protected directory | Không tìm được người trực | Role-based schedule/directory |
| Manual fallback chỉ nằm trong đầu một người | Phụ thuộc cá nhân | Runbook, backup và tabletop |
| Fallback dùng kênh cá nhân | Rủi ro privacy/audit | Approved out-of-band channels |
| Bỏ approval khi automation lỗi | Hành động vượt quyền | Dual control/break-glass policy |
| ACK coi như engaged | Incident có thể không ai xử lý | Tách ACK và first action |
| Retry webhook vô hạn | Storm/duplicate | Bounded retry, DLQ và idempotency |
| Purge DLQ để giảm alert | Mất event/audit | Classify, approve replay và reconcile |
| Chuyển về automation ngay khi API xanh | Pipeline vẫn có thể lỗi downstream | Canary toàn chuỗi và recovery gates |
| Không đối soát manual events | Mất timeline/duplicate incident | Reconciliation theo correlation ID |
| Alert lỗi tooling route qua chính tooling đó | Không ai nhận cảnh báo | Independent escalation path |

## 32. Bài nộp và rubric

### 32.1. Artifact cần nộp

1. Dependency map orchestration platform.
2. Tool health dashboard specification.
3. End-to-end canary design và test evidence.
4. Alert lifecycle/state model.
5. Failure-mode decision tree.
6. Manual fallback policy và activation criteria.
7. Role-based contact/call tree.
8. Temporary incident record template.
9. Approval/dual-control matrix.
10. Recovery/reconciliation checklist.
11. Tabletop timeline và findings.
12. Action register có owner, due date và acceptance.

### 32.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Dependency and monitoring | 20% | Có end-to-end signals và independent observer |
| Failure diagnosis | 15% | Phân biệt tool/service/responder failure |
| Manual fallback design | 20% | Trigger, call tree, record và ACK rõ |
| Security and governance | 15% | Least privilege, approval, audit và retention |
| Recovery/reconciliation | 15% | Canary, queue, event và manual record được đối soát |
| Exercise and improvement | 15% | Tabletop có evidence, owner và acceptance |

Điều kiện bắt buộc: không page người thật trong canary test; không lưu contact cá nhân/secret trong repo; không bỏ approval; không chuyển normal mode khi end-to-end canary và reconciliation chưa đạt.

## 33. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Alert firing nhưng không có page | Route miss, schedule gap, API/provider failure | Kiểm tra state từng transition |
| Page delivered nhưng không ACK | Device/client issue hoặc responder không phản hồi | No-ACK escalation theo policy |
| ACK có nhưng không ai xử lý | ACK/engagement semantics mơ hồ | Xác nhận owner và first action |
| Chat-ops không tạo channel | Token, permission, API hoặc rate limit | Backup channel và integration owner |
| Incident record API lỗi | Storage, identity hoặc service outage | Temporary controlled record |
| Queue tăng nhưng API xanh | Consumer/downstream bị nghẽn | Kiểm tra lag, throughput và DLQ |
| Canary pass nhưng người trực không nhận page | Test route không đại diện schedule | Test route class và schedule boundary |
| Mọi monitor cùng mất dữ liệu | Shared failure domain | Independent observer khác failure domain |
| Manual fallback không resolve được primary | Directory stale hoặc schedule gap | Duty manager path và directory owner |
| Tool phục hồi nhưng record thiếu events | Manual events chưa reconcile | Đối chiếu correlation IDs và audit sequence |
| Duplicate incidents sau failover | Retry/dedupe key không nhất quán | Merge/link theo policy, giữ audit |
| Break-glass vẫn còn sau incident | Quên expiry/revocation | Thu hồi quyền và kiểm tra audit |

## 34. Ghi nhớ

Công cụ điều phối incident là một phần của năng lực ứng phó và cũng có thể trở thành nguồn lỗi. Hãy giám sát end-to-end từ alert evaluation, routing, delivery, ACK, engagement tới chat-ops và incident record; theo dõi queue, webhook, identity, secrets, schedule và vendor dependency. Dùng independent observer để phát hiện silent failure. Khi automation không đáng tin, kích hoạt manual fallback theo trigger và authority đã phê duyệt, dùng role-based directory, out-of-band channel và temporary record có audit. Manual mode vẫn phải giữ least privilege, dual control, evidence handling và ACK semantics. Khi công cụ phục hồi, chạy lại canary toàn chuỗi, drain/reconcile queue, đối soát events/decisions/actions và chỉ chuyển về normal mode sau khi IC cùng platform owner xác nhận. Mục tiêu là bảo đảm incident response tiếp tục được ngay cả khi chính công cụ điều phối gặp sự cố, đồng thời phục hồi automation mà không mất dấu vết hoặc tạo hành động trùng.
