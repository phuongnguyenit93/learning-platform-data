# Bàn giao hồ sơ dịch vụ, kiến trúc, quyền truy cập và công cụ

Bàn giao dịch vụ là quá trình chuyển giao có xác nhận giữa nhóm xây dựng hoặc triển khai với nhóm chịu trách nhiệm vận hành sau go-live. Người nhận cần hiểu dịch vụ làm gì, được triển khai ở đâu, phụ thuộc vào thành phần nào, ai sở hữu từng phần, cách truy cập an toàn, công cụ nào dùng để quan sát và xử lý sự cố, cũng như nơi tìm bằng chứng và runbook. Một buổi họp giới thiệu hoặc một đường link đến thư mục tài liệu chưa chứng minh rằng nhóm vận hành có thể tiếp nhận trách nhiệm.

Một handover tốt cung cấp hồ sơ đủ để người trực xác định trạng thái dịch vụ, điều tra tín hiệu, liên hệ đúng owner, thực hiện thao tác được phép và escalates khi vượt quyền. Hồ sơ phải phản ánh đúng production, có phiên bản, có owner duy trì và được kiểm tra bằng thao tác thực tế. Quyền truy cập phải được cấp theo vai trò và nhiệm vụ; công cụ phải hoạt động từ đường truy cập mà on-call sẽ dùng; kiến thức vận hành phải được chuyển giao và xác nhận.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bàn giao là phần cuối của quá trình chứng minh dịch vụ sẵn sàng vận hành. Dịch vụ cần có ownership, SLI/SLO, capacity, alerting, runbook, incident response, security, backup/restore và continuity. Operational Readiness Review (ORR) cần xem handover package, quyền truy cập, bằng chứng kiểm tra công cụ, khả năng tìm và thực hiện runbook, cùng xác nhận của bên giao và bên nhận. Trách nhiệm vận hành chỉ nên được chuyển khi phạm vi, quyền hạn, điều kiện hỗ trợ và các rủi ro còn mở đã rõ.

## 1. Mục tiêu và nguyên tắc bàn giao

Handover giúp bên nhận tiếp quản dịch vụ mà không phải suy đoán kiến trúc, tìm người sở hữu hoặc xin quyền trong lúc incident đang diễn ra. Nó cũng giúp bên giao xác nhận rằng những điều kiện đã cam kết trong thiết kế và triển khai được chuyển thành khả năng vận hành thực tế.

### 1.1. Kết quả cần đạt

Sau khi bàn giao, nhóm vận hành cần có khả năng:

- Xác định service boundary, chức năng nghiệp vụ và mức độ criticality.
- Tìm đúng tài liệu kiến trúc, dependency map, data flow và deployment topology.
- Biết owner chính, backup owner, on-call, escalation và vendor contact.
- Truy cập dashboard, logs, traces, alert, ticket và incident channel bằng danh tính được phê duyệt.
- Đọc SLI/SLO, error budget, capacity baseline và trạng thái dependency.
- Thực hiện các thao tác read-only và runbook được phân quyền.
- Biết thao tác nào cần approval, thao tác nào bị cấm và khi nào phải dừng.
- Xác minh backup, restore, failover và rollback evidence.
- Ghi nhận incident, decision, change và action theo quy trình.
- Biết rủi ro còn lại, ngoại lệ, giới hạn hỗ trợ và lịch review.

### 1.2. Các nguyên tắc

1. **Có owner:** mỗi tài liệu, công cụ, quyền và dependency quan trọng có người chịu trách nhiệm.
2. **Đúng phạm vi:** hồ sơ mô tả service, environment, region và phiên bản đang bàn giao.
3. **Có thể truy cập:** bên nhận có quyền đọc tài liệu và công cụ cần thiết trước thời điểm tiếp quản.
4. **Có thể thực hành:** các đường truy cập và thao tác quan trọng được kiểm tra, không chỉ mô tả.
5. **Có thể truy vết:** phiên bản, nguồn, ngày cập nhật, approval và evidence được liên kết.
6. **Có giới hạn rõ:** quyền hạn, support boundary, escalation và rủi ro còn mở được công bố.
7. **Có xác nhận hai chiều:** bên giao chứng minh nội dung, bên nhận xác nhận khả năng tiếp nhận.

### 1.3. Phân biệt handover với knowledge sharing

Knowledge sharing là hoạt động truyền đạt thông tin. Handover là chuyển giao trách nhiệm và khả năng vận hành có tiêu chí chấp nhận. Một buổi trình bày có thể nằm trong handover nhưng không thay thế việc kiểm tra quyền, tài liệu, công cụ, runbook và xác nhận của người nhận.

## 2. Xác định phạm vi và các bên tham gia

Trước khi chuẩn bị hồ sơ, cần xác định chính xác phần nào được bàn giao, thời điểm chuyển trách nhiệm và ai có quyền quyết định.

### 2.1. Phạm vi dịch vụ

Ghi rõ:

- Service name, service ID và business capability.
- Production environment, account, subscription, cluster, region và tenant.
- Các component do nhóm sở hữu và các component dùng chung.
- API, queue, database, storage và external integration.
- Business journey và nhóm người dùng bị ảnh hưởng.
- Service tier, criticality, SLI/SLO, RTO/RPO và support hours.
- Phần được bàn giao, phần vẫn do đội khác quản lý và phần ngoài phạm vi.
- Các thay đổi hoặc rollout đang diễn ra tại thời điểm bàn giao.

Không dùng một tên sản phẩm chung để đại diện cho nhiều service có owner hoặc SLO khác nhau. Nếu bàn giao một phần của hệ thống, phải thể hiện ranh giới trách nhiệm và điểm phối hợp.

### 2.2. Các bên tham gia

| Vai trò | Trách nhiệm trong handover |
|---|---|
| Service Owner | Chịu trách nhiệm tổng thể về dịch vụ, SLO, risk và quyết định readiness |
| Delivery/Engineering Owner | Cung cấp kiến trúc, release details, known issues và technical context |
| Operations/SRE Owner | Tiếp nhận quy trình vận hành, alert, runbook và escalation |
| Security/IAM | Xác nhận access model, role, privileged access và audit |
| Platform/Infrastructure Owner | Bàn giao cluster, network, DNS, storage, secrets và tooling dùng chung |
| Data Owner/DBA | Bàn giao schema, data lifecycle, backup/restore và consistency |
| Vendor/Integration Owner | Cung cấp dependency details, support path, contract và giới hạn |
| Incident Manager/Operations Lead | Xác nhận incident process, severity, communication và on-call |
| Handover Coordinator | Quản lý checklist, lịch, finding và sign-off |
| Receiving Team Lead | Xác nhận năng lực, quyền và khả năng nhận trách nhiệm |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng cần ghi rõ người quyết định và người thực hiện. Không để một mục critical chỉ có một cá nhân biết nhưng không có backup.

### 2.3. RACI cho trách nhiệm sau bàn giao

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người được tham vấn (Consulted) và người được thông báo (Informed).

| Hoạt động | Service Owner | Engineering | Operations | Security/IAM | Platform/Data |
|---|---|---|---|---|---|
| SLO và service tier | A | C | R | I | C |
| Kiến trúc và dependency map | A | R | C | C | C |
| Alert và dashboard | A | C | R | I | C |
| Runbook và incident response | A | C | R | C | C |
| Access và privileged role | A | I | R | R | C |
| Backup/restore | A | C | R | C | R |
| Vendor escalation | A | C | R | C | C |
| Handover acceptance | A | R | R | C | C |

Đây là mẫu tham khảo. Điều chỉnh theo cơ cấu tổ chức và policy thực tế; mỗi hoạt động cần một Accountable rõ ràng.

## 3. Chuẩn bị handover package

Handover package là bộ hồ sơ được lập chỉ mục để bên nhận có thể tìm đúng thông tin khi cần. Nó nên có cấu trúc nhất quán, đường dẫn ổn định và owner cho từng phần.

### 3.1. Danh mục hồ sơ

| Nhóm hồ sơ | Nội dung tối thiểu | Dùng khi |
|---|---|---|
| Service overview | Mục đích, business journey, criticality, owner, support model | Hiểu dịch vụ và phạm vi |
| Architecture | Context, component, deployment, network, data flow | Điều tra dependency và thay đổi |
| Dependency inventory | Internal/external dependency, owner, SLA, failure mode | Escalation và continuity |
| SLI/SLO | Indicator, objective, window, error budget, dashboard | Đánh giá user impact và reliability |
| Capacity/performance | Baseline, quota, limits, scaling và forecast | Xử lý tải cao và capacity issue |
| Observability | Dashboard, alert, log/trace query, synthetic check | Detection và triage |
| Runbook | Điều kiện, bước thực hiện, expected result, stop/rollback | Xử lý tác vụ thường ngày và incident |
| Incident process | Severity, roles, channel, escalation, communication | Điều phối sự cố |
| Security/access | Role, access request, MFA, break-glass, audit | Truy cập an toàn |
| Data protection | Backup, restore, retention, RPO/RTO, reconciliation | Recovery và bảo vệ dữ liệu |
| Release/change | Deployment, rollback, feature flag, change window | Quản lý thay đổi |
| Vendor/support | Contract reference, support plan, contact, case process | Escalation bên ngoài |
| Risk/exception | Residual risk, waiver, owner, expiry, guardrail | Quyết định và theo dõi rủi ro |
| Known issues | Defect, workaround, impact, fix owner, target date | Tránh lặp điều tra |
| Handover record | Checklist, training, access test, finding, sign-off | Xác nhận tiếp nhận |

### 3.2. Service overview

Tài liệu tổng quan nên trả lời:

- Dịch vụ giải quyết vấn đề nghiệp vụ nào?
- Ai sử dụng và journey nào quan trọng nhất?
- Service tier và giờ hỗ trợ là gì?
- SLI/SLO và RTO/RPO nào áp dụng?
- Owner chính và backup là ai?
- Có những dependency critical nào?
- Dashboard, runbook và incident channel ở đâu?
- Các giới hạn và known issues nào cần biết ngay?

Phần này nên ngắn gọn, có link đến tài liệu chi tiết thay vì sao chép toàn bộ kiến trúc vào một trang.

### 3.3. Kiến trúc và dependency documentation

Hồ sơ kiến trúc cần có:

- System context và boundary.
- Component diagram và trách nhiệm từng component.
- Deployment topology, region, zone và network path.
- Data flow, data classification và storage.
- API/event contract và version.
- Identity, trust boundary, secrets và certificate path.
- Internal/external dependency và failure domain.
- High availability, failover và recovery design.
- Điểm giới hạn capacity hoặc single point of failure.

Mỗi sơ đồ phải có ngày cập nhật, version, owner và phạm vi. Sơ đồ kiến trúc không được cập nhật sau thay đổi production có thể khiến người trực chẩn đoán sai trong incident.

### 3.4. Deployment và configuration record

Ghi:

- Artifact repository, immutable digest và release version.
- Source commit/build provenance.
- Configuration source và version.
- Feature flags và targeting.
- Environment-specific endpoint.
- Secret reference, không ghi secret plaintext.
- Deployment strategy, canary/rollout và rollback.
- Migration và compatibility notes.
- Change approval và release history.

Bên nhận cần biết cách xác định phiên bản đang chạy và cách so sánh trạng thái thực tế với release record.

### 3.5. SLI/SLO và capacity record

Ghi rõ:

- SLI definition, measurement source và aggregation window.
- SLO target và user journey được bao phủ.
- Error budget policy và cách xem burn rate.
- Dashboard link và alert threshold.
- Capacity baseline, peak profile, quota và scaling limit.
- Known bottleneck và dependency constraint.
- Forecast, growth assumption và trigger mở rộng.

Không chỉ ghi số SLO. Bên nhận cần biết metric được đo từ đâu, giới hạn của nó và hành động nào được mong đợi khi SLO bị đe dọa.

## 4. Bàn giao hồ sơ kiến trúc và dependency

Kiến trúc phải hỗ trợ vận hành và điều tra, không chỉ phục vụ người thiết kế.

### 4.1. Các góc nhìn cần có

| Góc nhìn | Nội dung | Câu hỏi vận hành |
|---|---|---|
| Context | User, actor, external system và boundary | Ai/điều gì tương tác với service? |
| Component | API, worker, database, queue, cache | Thành phần nào có thể gây lỗi? |
| Deployment | Cluster, node, region, zone, ingress | Service chạy ở đâu và failover thế nào? |
| Network | DNS, route, firewall, proxy, egress | On-call có thể kết nối dependency không? |
| Data flow | Producer, consumer, storage, retention | Dữ liệu đi đâu và có thể mất/trùng ở đâu? |
| Identity | User/workload identity, trust và authorization | Ai có thể truy cập thành phần nào? |
| Resilience | Replication, retry, timeout, circuit breaker | Khi dependency lỗi thì service phản ứng ra sao? |
| Operations | Monitoring, paging, backup, deployment | Đội dùng công cụ nào để vận hành? |

### 4.2. Dependency register

Mỗi dependency nên có:

- Tên và chức năng.
- Internal owner hoặc vendor contact.
- Endpoint/resource identifier.
- Environment/region/tenant.
- Criticality và business journey bị ảnh hưởng.
- SLA/SLO, quota và support hours.
- Timeout/retry/fallback behavior.
- Failure mode và dấu hiệu phát hiện.
- Escalation path.
- Evidence kiểm thử gần nhất.

### 4.3. Failure mode và degraded behavior

Với dependency quan trọng, ghi:

- Điều gì xảy ra khi timeout, reject hoặc trả dữ liệu stale?
- Service có retry, queue, cache hoặc fallback không?
- Có thể chuyển sang degraded mode không?
- Dữ liệu có thể ở trạng thái không xác định không?
- Ai quyết định failover hoặc disable feature?
- Cách xác minh phục hồi và reconcile?

Bên nhận phải biết hành vi dự kiến khi dependency lỗi để tránh thao tác làm sự cố nặng hơn, chẳng hạn retry vô hạn hoặc failover khi chưa kiểm tra data consistency.

## 5. Bàn giao quyền truy cập và danh tính

Không thể tiếp nhận dịch vụ nếu người vận hành không có quyền cần thiết. Tuy nhiên, cấp quyền quá rộng hoặc dùng tài khoản chung tạo rủi ro bảo mật và khó truy vết.

### 5.1. Phân loại access

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Documentation access | Đọc hồ sơ và runbook | Wiki, repository, architecture portal |
| Observability access | Xem metrics, logs, traces, alert | Dashboard, log search, tracing UI |
| Operational read access | Kiểm tra trạng thái hệ thống | Cloud console read-only, Kubernetes get |
| Change/deploy access | Thực hiện release được phê duyệt | CI/CD approval, deployment role |
| Data access | Điều tra dữ liệu theo nhiệm vụ | Read-only query, masked data access |
| Privileged access | Thao tác đặc quyền có kiểm soát | PAM, JIT role, break-glass |
| Vendor access | Làm việc với support portal | Named user, support case role |

### 5.2. Access matrix

Lập ma trận theo vai trò và tài nguyên:

| Vai trò | Dashboard/log | Production read | Deploy/change | Data query | Privileged |
|---|---|---|---|---|---|
| On-call primary | Có | Có theo scope | Theo approval | Giới hạn | JIT khi cần |
| On-call secondary | Có | Có theo scope | Theo approval | Giới hạn | Theo escalation |
| Service Owner | Có | Theo nhiệm vụ | Phê duyệt/giám sát | Theo policy | Không mặc định |
| Developer | Theo service | Theo policy | Qua pipeline | Non-production mặc định | Không mặc định |
| DBA/Data Ops | Theo database | Theo scope | Migration role | Có theo nhiệm vụ | JIT/approval |
| Security/IAM | Audit/security view | Theo nhiệm vụ | Không mặc định | Không mặc định | Theo policy |

Ma trận này chỉ là ví dụ. Quyền thật phải theo least privilege, separation of duties và policy của tổ chức.

### 5.3. Quy trình cấp quyền

1. Xác định nhiệm vụ và resource cần truy cập.
2. Chọn role có sẵn phù hợp, không tạo quyền tùy tiện.
3. Ghi request, owner, approver và thời hạn.
4. Cấp qua hệ thống IAM/PAM có audit.
5. Xác minh positive access cho hành động cần thiết.
6. Xác minh negative access cho hành động ngoài scope.
7. Kiểm tra MFA, session, device và network requirements.
8. Ghi ngày review và quy trình thu hồi.

Không gửi mật khẩu, token hoặc private key qua email/chat. Dùng identity cá nhân hoặc workload identity được quản lý; tránh tài khoản dùng chung.

### 5.4. Kiểm tra quyền thực tế

Đọc policy chưa đủ. Bên nhận cần thử từ đúng account, network và tool sẽ dùng trong vận hành.

Ví dụ với Kubernetes, các lệnh read-only:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=<SERVICE_NAMESPACE>
kubectl get deployments --namespace=<SERVICE_NAMESPACE>
kubectl auth can-i delete secrets --namespace=<SERVICE_NAMESPACE>
~~~

Kết quả cần phù hợp với access matrix: đọc deployment được phép; xóa secret có thể phải bị từ chối. Xác nhận context và namespace trước khi chạy. Không thử thao tác phá hủy để kiểm tra quyền.

### 5.5. Break-glass và privileged access

Hồ sơ cần chỉ rõ:

- Điều kiện sử dụng emergency access.
- Ai được kích hoạt và ai phê duyệt.
- Kho credential/PAM được bảo vệ ở đâu.
- MFA hoặc kiểm soát thay thế.
- Scope và thời hạn quyền.
- Audit, alert và post-use review.
- Cách revoke/rotate sau khi dùng.

Break-glass phải được thử theo policy và không trở thành đường truy cập thường ngày.

### 5.6. Thu hồi quyền của nhóm bàn giao

Sau khi chuyển trách nhiệm:

- Xác định quyền tạm thời của delivery team.
- Giữ quyền cần thiết cho support window đã thỏa thuận.
- Thu hồi quyền không còn cần.
- Chuyển ownership của service account và secret theo quy trình.
- Kiểm tra token/session còn hiệu lực.
- Xác nhận audit và access review.

Không xóa quyền của bên giao quá sớm nếu họ còn trách nhiệm hỗ trợ cutover; cũng không để quyền đặc quyền tồn tại vô thời hạn.

## 6. Bàn giao công cụ vận hành

Bên nhận cần truy cập và sử dụng được các công cụ cần thiết từ đúng đường mạng và identity.

### 6.1. Công cụ cần liệt kê

| Công cụ | Mục đích | Điều cần bàn giao |
|---|---|---|
| Monitoring/dashboard | Xem health, SLI/SLO và capacity | Link, folder, query, owner, access role |
| Logs/tracing | Điều tra request và dependency | Index, retention, correlation ID, query mẫu |
| Alerting/paging | Phát hiện và gọi on-call | Alert route, schedule, escalation, test result |
| Incident management | Điều phối và ghi timeline | Severity, channel, template, role |
| Ticketing/change | Theo dõi action và approval | Queue, project, workflow, owner |
| CI/CD | Deploy, pause, rollback | Pipeline, environment permission, approval |
| Artifact registry | Lấy image/package | Repository, digest, pull identity |
| Cloud/platform console | Quản lý resource | Account, project, cluster, region và role |
| Kubernetes/CLI | Kiểm tra workload | Context, namespace, command reference |
| Secrets/KMS/PKI | Quản lý credential và certificate | Secret reference, access process, rotation owner |
| Backup/restore | Bảo vệ và khôi phục dữ liệu | Catalog, restore runbook, evidence |
| DNS/network tooling | Kiểm tra resolution và connectivity | Zone/resolver, query path, escalation |
| Vendor portal | Mở case và theo dõi outage | Named account, support plan, case template |

### 6.2. Tool access verification

Với mỗi công cụ, kiểm tra:

- Bên nhận đăng nhập được bằng danh tính cá nhân.
- Có thể mở đúng service/environment.
- Có quyền đọc hoặc thực hiện thao tác theo vai trò.
- Dashboard/query có dữ liệu mới và đúng label.
- Alert test đến đúng người nhận.
- Ticket/change có thể tạo và gán owner.
- Pipeline hiển thị đúng release và deployment target.
- Tool không phụ thuộc một đường identity/network đang không được dự phòng.
- Có hướng dẫn khi công cụ chính không khả dụng.

### 6.3. Kiểm tra đường truy cập thực tế

Không chỉ thử từ máy của người bàn giao. On-call của bên nhận cần xác minh:

- Device posture và VPN/secure access.
- DNS resolution từ network được dùng.
- TLS certificate và trust chain.
- SSO/MFA và role mapping.
- Bastion hoặc private endpoint nếu cần.
- API/CLI authentication và context.
- Audit record sau thao tác.

Nếu công cụ chỉ hoạt động khi người bàn giao dùng tài khoản cá nhân, handover chưa đạt.

### 6.4. Tool ownership và license

Ghi:

- Tool owner và administrator.
- Subscription/license và quota.
- Renewal date và billing owner.
- Support contact.
- Retention/export policy.
- Integration token/secret owner.
- Cách thêm/xóa người dùng.
- Quy trình khi vendor hoặc platform ngừng hoạt động.

Không chuyển quyền sở hữu bằng cách chia sẻ mật khẩu admin. Dùng chức năng organization/team ownership và named administrator.

## 7. Bàn giao observability và cảnh báo

Nhóm nhận phải biết cách phát hiện sự cố và phân biệt service impact với lỗi telemetry.

### 7.1. Dashboard handover

Với mỗi dashboard, ghi:

- Tên và mục đích.
- Link và owner.
- Service/environment/region filter.
- SLI và metric chính.
- Data source và refresh interval.
- Query/aggregation có ý nghĩa gì.
- Giới hạn sampling hoặc retention.
- Hướng dẫn đọc và điều tra tín hiệu bất thường.

Dashboard cần được mở thử bằng tài khoản của bên nhận. Một link tồn tại nhưng không có quyền hoặc không có dữ liệu là một handover gap.

### 7.2. Alert inventory

Mỗi alert cần có:

- Alert ID/name và severity.
- Condition, threshold, evaluation window.
- Service/region/tenant label.
- User impact hoặc risk được phát hiện.
- Route và on-call receiver.
- Runbook link.
- Escalation path.
- Silence/suppression policy.
- Last test và owner.

### 7.3. Kiểm tra end-to-end alert

Một alert test cần chứng minh:

1. Signal hoặc synthetic event được tạo trong môi trường kiểm soát.
2. Rule được đánh giá đúng.
3. Notification đi qua đúng route.
4. Đúng người trực nhận được.
5. Acknowledgement được ghi.
6. Escalation hoạt động nếu không acknowledge.
7. Alert được resolve/close đúng cách.

Không chỉ kiểm tra alert rule tồn tại hoặc email được gửi. Cần xác nhận người nhận và quy trình phản hồi.

### 7.4. SLI/SLO và error budget

Bàn giao cần giải thích:

- SLI được tính thế nào và lấy từ nguồn nào.
- SLO target, window và exclusion.
- Error budget còn lại và burn rate.
- Alert nào báo nguy cơ SLO breach.
- Ai có quyền quyết định freeze hoặc giảm rollout.
- Khi nào cần incident review hoặc reliability action.

Bên nhận phải biết nơi xem trạng thái SLO và hành động cần thực hiện khi burn rate vượt ngưỡng.

## 8. Bàn giao runbook và quy trình vận hành

Runbook cần đủ rõ để người nhận thực hiện trong điều kiện áp lực, nhưng cũng phải nêu rõ giới hạn quyền và điểm cần escalation.

### 8.1. Nội dung tối thiểu của runbook

- Mục tiêu và phạm vi.
- Trigger/precondition.
- Mức độ rủi ro và permission cần thiết.
- Công cụ/endpoint/context.
- Các bước thao tác và expected result.
- Stop condition và rollback/recovery.
- Cách xác minh sau thao tác.
- Owner/escalation.
- Evidence cần ghi.
- Ngày review và phiên bản.

### 8.2. Phân loại runbook

| Loại | Ví dụ | Người thực hiện |
|---|---|---|
| Read-only diagnostic | Kiểm tra health, logs, queue age | On-call theo quyền đọc |
| Routine operation | Restart một worker theo điều kiện | Operations được phân quyền |
| Change procedure | Scale, rollout, config update | Người được phê duyệt |
| Incident response | Declare severity, mitigate, communicate | Incident roles |
| Recovery | Restore, failover, replay, reconciliation | Owner chuyên môn và approver |
| Security response | Revoke credential, isolate resource | Security/Incident Commander theo policy |

### 8.3. Kiểm tra runbook bằng walkthrough

Bên nhận nên thực hiện:

- Tìm runbook từ alert hoặc service index.
- Xác định precondition và đúng environment.
- Mô tả thao tác, expected result và stop condition.
- Thực hiện bước read-only nếu được phép.
- Xác định khi nào cần approval/escalation.
- Ghi nhận thiếu sót và câu hỏi.

Với thao tác có rủi ro, dùng tabletop hoặc môi trường test. Không cần thực hiện một hành động destructive trên production chỉ để chứng minh người nhận đã đọc runbook.

### 8.4. Known issues và workaround

Mỗi known issue cần có:

- Mô tả và điều kiện tái hiện.
- Impact và nhóm người dùng bị ảnh hưởng.
- Cách phát hiện.
- Workaround được phê duyệt.
- Giới hạn/rủi ro của workaround.
- Owner sửa lỗi và target date.
- Trigger cần escalates.

Không bàn giao một workaround mà không nêu tác động phụ hoặc điều kiện dừng.

## 9. Knowledge transfer và xác nhận năng lực

Knowledge transfer cần được thiết kế theo vai trò và công việc mà bên nhận sẽ thực hiện.

### 9.1. Các hình thức

- Service walkthrough: kiến trúc, journey và dependency.
- Tool walkthrough: dashboard, log, alert, ticket và deployment.
- Runbook walkthrough: triage, routine operation và recovery.
- Shadowing: bên nhận theo dõi bên giao xử lý một tác vụ thật hoặc mô phỏng.
- Reverse shadowing: bên nhận thực hiện, bên giao quan sát và hỗ trợ.
- Tabletop: thực hành quyết định incident mà không tác động hệ thống.
- Game day: kiểm tra kỹ năng và hệ thống trong phạm vi an toàn.

### 9.2. Reverse shadowing

Reverse shadowing là bằng chứng hữu ích vì người nhận phải tự tìm tài liệu và thao tác:

1. Bên giao đưa ra một tình huống hoặc yêu cầu vận hành.
2. Bên nhận tìm service overview và runbook.
3. Bên nhận mở đúng dashboard/tool bằng tài khoản của mình.
4. Bên nhận xác định impact, owner và hành động phù hợp.
5. Bên nhận thực hiện bước an toàn hoặc mô phỏng.
6. Bên nhận ghi evidence và escalation.
7. Bên giao đánh giá khoảng trống, không làm thay trừ khi có rủi ro.

### 9.3. Tiêu chí hoàn tất knowledge transfer

- Người nhận giải thích được service boundary và dependency chính.
- Tìm được SLI/SLO và dashboard.
- Nhận biết alert quan trọng và escalation path.
- Truy cập được công cụ bằng danh tính của mình.
- Biết thao tác read-only và giới hạn quyền.
- Tìm và diễn giải runbook.
- Biết quy trình incident command và communication.
- Biết nơi xem backup/restore và rollback evidence.
- Biết risk/exception còn mở và người phê duyệt.

Không đánh giá năng lực chỉ bằng việc tham dự buổi họp hoặc ký tên. Cần bằng chứng thực hành phù hợp với vai trò.

## 10. Quy trình bàn giao theo giai đoạn

Một handover có thể chia thành chuẩn bị, xác minh, chuyển tiếp và ổn định sau tiếp nhận.

### Giai đoạn 1 — Chuẩn bị

1. Chỉ định Handover Coordinator và các owner.
2. Chốt scope, thời điểm và receiving team.
3. Tạo handover index và checklist.
4. Thu thập tài liệu, architecture, dependency và release record.
5. Kiểm tra owner, version, link và classification.
6. Liệt kê known issues, residual risks và action.

### Giai đoạn 2 — Access và tool verification

1. Xác định role cần cho từng người/nhóm.
2. Gửi access request và approval.
3. Cấp quyền theo least privilege.
4. Bên nhận đăng nhập và kiểm tra công cụ.
5. Thực hiện positive/negative permission test.
6. Kiểm tra alert, ticket, paging và incident channel.
7. Ghi kết quả và xử lý access gap.

### Giai đoạn 3 — Knowledge transfer

1. Walkthrough service và kiến trúc.
2. Giải thích SLI/SLO, capacity và dependency.
3. Walkthrough dashboard, logs, traces và alert.
4. Thực hành runbook và incident process.
5. Reverse shadowing.
6. Ghi câu hỏi, finding và action owner.

### Giai đoạn 4 — Acceptance và cutover trách nhiệm

1. Review checklist và evidence.
2. Đánh giá blocker, exception và residual risk.
3. Xác nhận on-call, support hours và escalation.
4. Xác nhận thời điểm trách nhiệm chuyển giao.
5. Bên giao và bên nhận sign-off.
6. Thu hồi hoặc điều chỉnh quyền tạm thời.

### Giai đoạn 5 — Stabilization

1. Theo dõi tăng cường trong support window đã thống nhất.
2. Xem xét alert, incident và operational question.
3. Escalate issue về đúng owner.
4. Xác nhận handover gap đã được đóng hoặc có risk acceptance.
5. Chuyển sang vận hành thường lệ khi tiêu chí ổn định đạt.

## 11. Handover acceptance và support boundary

Acceptance phải nêu rõ trách nhiệm nào đã chuyển và điều gì vẫn cần hỗ trợ.

### 11.1. Điều kiện acceptance

- Scope và service owner đã xác định.
- Handover package đầy đủ và có thể truy cập.
- Architecture/dependency map được review.
- Access matrix và quyền thực tế được xác minh.
- Tooling, dashboard, alert và paging hoạt động.
- Runbook quan trọng được walkthrough.
- Receiving team đã thực hành theo vai trò.
- Incident/escalation và vendor support path rõ.
- Backup/restore, rollback và continuity evidence có thể tìm.
- Known issues, risk và exception có owner/expiry.
- Action còn mở có deadline và người chịu trách nhiệm.
- Thời điểm chuyển giao được hai bên xác nhận.

### 11.2. Phân loại finding

| Mức | Ý nghĩa | Cách xử lý |
|---|---|---|
| Blocker | Bên nhận không thể vận hành an toàn hoặc control bắt buộc thiếu | Không chuyển trách nhiệm đầy đủ; xử lý trước hoặc theo governance |
| High | Rủi ro lớn nhưng có thể có guardrail/temporary support | Cần authority chấp nhận, owner và expiry |
| Medium | Thiếu sót có giới hạn, có workaround rõ | Tạo action và deadline |
| Low | Cải thiện tài liệu hoặc tiện ích | Theo dõi trong backlog |

Không hạ mức finding chỉ để đạt ngày go-live. Rủi ro dữ liệu, security, quyền truy cập hoặc khả năng ứng phó cần được escalates theo policy.

### 11.3. Support boundary

Ghi:

- Support hours và timezone.
- Primary/secondary on-call.
- Escalation response expectation.
- Delivery team support window.
- Vendor support tier và contact.
- Thành phần thuộc shared platform team.
- Ai xử lý code defect, infrastructure issue và data issue.
- Quy trình khi incident vượt phạm vi nhóm nhận.

Không ghi một cam kết response time nếu chưa được thống nhất với nhóm hoặc vendor có trách nhiệm.

### 11.4. Sign-off record

Sign-off cần lưu:

- Service/release/scope được bàn giao.
- Bên giao và bên nhận.
- Ngày giờ và thời điểm trách nhiệm chuyển.
- Checklist/evidence version.
- Finding và exception.
- Risk acceptance/approver.
- Support window và escalation.
- Chữ ký hoặc approval record theo quy trình.

Sign-off không xóa trách nhiệm của owner đối với rủi ro đã chấp nhận hoặc action còn mở.

## 12. Theo dõi sau bàn giao và giai đoạn stabilization

Ngay sau chuyển giao, đội nhận cần có khoảng thời gian theo dõi tăng cường để phát hiện thiếu sót mà chỉ lộ ra trong vận hành thực tế.

### 12.1. Stabilization plan

Xác định:

- Thời gian bắt đầu/kết thúc.
- Service Owner và Operations Lead.
- Delivery/Engineering contact trong support window.
- Dashboard và alert cần theo dõi.
- SLI/SLO và guardrail.
- Lịch review trạng thái.
- Kênh incident và decision authority.
- Tiêu chí kết thúc stabilization.

### 12.2. Tín hiệu cần theo dõi

- Availability, latency, error rate và saturation.
- SLO burn rate và error budget consumption.
- Queue age, backlog, retry và dead-letter volume.
- Database connection, replication lag và storage.
- Dependency/vendor latency và error.
- Alert noise, missed page và acknowledgement time.
- Restart, crash, deployment rollback và config drift.
- Support ticket, user complaint và manual workaround.

Theo dõi cả tín hiệu kỹ thuật lẫn business journey. Process health xanh không chứng minh người dùng hoàn thành giao dịch.

### 12.3. Daily/periodic handover review

Trong stabilization, review:

- Incident và alert kể từ lần review trước.
- SLI/SLO và capacity trend.
- Các câu hỏi hoặc thao tác bên nhận chưa tự thực hiện được.
- Finding và action còn mở.
- Dependency/vendor issue.
- Access gap hoặc tool outage.
- Tình trạng support của bên giao.

Mỗi finding phải có owner, deadline và tiêu chí đóng. Không để support window kết thúc trong khi blocker chưa có quyết định.

### 12.4. Điều kiện kết thúc stabilization

- Không còn blocker handover.
- Alert và on-call hoạt động ổn định.
- SLI/SLO trong guardrail hoặc có kế hoạch xử lý được phê duyệt.
- Receiving team tự thực hiện các tác vụ vận hành chính.
- Access và ownership ổn định.
- Runbook gap quan trọng đã được sửa hoặc có exception hợp lệ.
- Risk và action có owner.
- Service Owner và Operations Lead xác nhận kết thúc.

## 13. Ví dụ: bàn giao dịch vụ checkout cho Operations

Giả sử đội Engineering vừa hoàn tất triển khai phiên bản mới của checkout và chuyển trách nhiệm vận hành cho SRE/Operations.

### 13.1. Hồ sơ được bàn giao

- Service overview và business journey checkout.
- Component/deployment diagram cho API, worker, database, queue và payment provider.
- SLI/SLO availability, latency và payment success.
- Dashboard, alert inventory và synthetic checkout.
- Runbook cho elevated error rate, payment timeout, queue backlog và rollback.
- Backup/restore evidence và migration compatibility notes.
- Access matrix cho on-call, deploy identity và database role.
- Vendor support path và escalation contact.
- Known issue về một loại giao dịch cần reconciliation.

### 13.2. Kiểm tra access và tooling

Receiving team:

- Đăng nhập dashboard bằng SSO của mình.
- Mở log/trace theo correlation ID.
- Xác nhận page test đến primary và secondary on-call.
- Kiểm tra quyền đọc trạng thái deployment.
- Xác nhận quyền deploy cần approval.
- Kiểm tra negative access đến namespace khác.
- Mở vendor support portal bằng named account.

### 13.3. Reverse shadowing

Engineering đưa một tình huống payment timeout mô phỏng. Operations tự:

1. Mở dashboard và xác định payment success rate giảm.
2. Kiểm tra dependency latency và queue age.
3. Tìm runbook và xác định severity.
4. Gọi Incident Commander và payment owner.
5. Nêu guardrail, fallback và điều kiện không retry.
6. Soạn status update theo template.
7. Ghi decision log và evidence.

### 13.4. Acceptance

Operations chấp nhận tiếp quản khi công cụ và quyền đã xác minh, runbook quan trọng thực hành được, support boundary rõ và finding còn lại có owner/expiry. Nếu không truy cập được paging hoặc không có quyền đọc telemetry critical, handover cần giữ blocker cho đến khi xử lý hoặc có quyết định ngoại lệ hợp lệ.

## 14. Mẫu handover index

Mẫu dưới đây có thể dùng làm trang đầu của handover package.

~~~markdown
# Service Handover — [Service Name]

## Handover details
- Service ID:
- Environment / Region:
- Release / Change ID:
- Handover date:
- Handover Coordinator:
- Sending Team:
- Receiving Team:
- Service Owner:
- Operations Lead:

## Service profile
- Business purpose:
- Criticality / Tier:
- SLI / SLO:
- RTO / RPO:
- Support hours:

## Documentation
- Service overview:
- Architecture:
- Dependency map:
- Deployment/configuration:
- Data flow:
- Capacity baseline:
- Runbooks:
- Incident process:
- Backup/restore:
- Security/access:
- Vendor/support:

## Tools and access
- Dashboard/log/tracing:
- Alerting/paging:
- Ticket/change:
- CI/CD/artifact:
- Cloud/platform:
- Secrets/KMS:
- Vendor portal:
- Access matrix:

## Risks and open actions
| ID | Finding / risk | Severity | Owner | Due date | Acceptance / guardrail |
|---|---|---|---|---|---|

## Knowledge transfer
- Walkthrough:
- Shadowing:
- Reverse shadowing:
- Evidence:

## Acceptance
- Blockers:
- Exceptions:
- Support window:
- Responsibility transfer time:
- Sending team approval:
- Receiving team approval:
~~~

## 15. Mẫu access handover matrix

~~~yaml
service: checkout
environment: production
access_handover:
  - role: operations-oncall
    resources:
      - dashboard/checkout-prod
      - logs/checkout-prod
      - traces/checkout-prod
      - kubernetes/checkout-namespace
    permissions:
      - read
      - acknowledge_alert
    approval_required:
      - restart_workload
      - scale_workload
    verification:
      positive_test: "Read deployment status"
      negative_test: "Cannot delete secret"
    owner: operations-lead
    review_due: "REPLACE_WITH_APPROVED_DATE"
  - role: release-operator
    resources:
      - pipeline/checkout-production
    permissions:
      - view
      - approve_deployment
    approval_required:
      - production_release
    owner: release-manager
~~~

Mẫu này chỉ minh họa cách biểu diễn. Quyền và resource thực tế phải lấy từ IAM/RBAC inventory và được Security/IAM review.

## 16. Quản lý hồ sơ sau bàn giao

Handover package cần được duy trì như hồ sơ sống. Nếu tài liệu không có owner hoặc không cập nhật sau thay đổi, giá trị của bàn giao sẽ giảm dần.

### 16.1. Document control

Mỗi tài liệu quan trọng cần:

- Title và document ID.
- Service và scope.
- Owner và reviewer.
- Version/change history.
- Created/updated/review date.
- Classification và access policy.
- Source of truth.
- Related claim/control/runbook.
- Next review hoặc trigger update.

### 16.2. Source of truth

Chọn một nơi có thẩm quyền cho từng loại dữ liệu:

- Architecture source/repository.
- Infrastructure-as-code repository.
- Runbook/documentation portal.
- IAM/access management system.
- Monitoring/alert platform.
- CMDB/service catalog.
- Change/incident system.

Không duy trì nhiều bản copy có thể chỉnh độc lập mà không có cơ chế đồng bộ. Nếu cần offline copy cho DR, ghi version, ngày export, checksum hoặc cách xác minh và người được phép truy cập.

### 16.3. Trigger cập nhật hồ sơ

- Release hoặc architecture change.
- Dependency/vendor/API change.
- IAM, on-call hoặc ownership change.
- SLO/RTO/RPO hoặc capacity change.
- Incident, postmortem hoặc game day finding.
- Backup/restore policy change.
- Tooling, dashboard hoặc alert route change.
- Review date hoặc evidence expiry.

### 16.4. Retention và bảo mật

Hồ sơ có thể chứa internal topology, endpoint, account identifier và operational detail. Áp dụng:

- Role-based access.
- Secret redaction.
- Data classification.
- Audit access và change.
- Retention theo policy.
- Secure disposal khi hết thời hạn.
- Controlled offline copy.

Không lưu credential plaintext trong handover index hoặc runbook.

## 17. Runbook xử lý handover gap

Khi bên nhận không thể truy cập hồ sơ, công cụ hoặc thao tác cần thiết, ghi finding và xử lý theo mức ảnh hưởng.

### Bước 1 — Xác định gap

Ghi service, tài liệu/tool/access bị thiếu, vai trò bị ảnh hưởng, môi trường và thời điểm phát hiện.

### Bước 2 — Phân loại mức độ

Xác định gap có chặn triage, incident response, recovery, security hoặc routine operation không.

### Bước 3 — Chỉ định owner

Gán owner thuộc Engineering, Operations, IAM, Platform, Data hoặc Vendor. Không để action chung chung cho “team”.

### Bước 4 — Áp dụng biện pháp tạm thời

Chỉ dùng workaround đã được phê duyệt, có scope, expiry và audit. Không chia sẻ account hoặc cấp admin toàn cục để né quy trình.

### Bước 5 — Khắc phục và kiểm tra lại

Sửa tài liệu, quyền hoặc tool integration; bên nhận thực hiện lại access/tool/runbook verification.

### Bước 6 — Đóng finding

Đính kèm evidence, reviewer và thời điểm. Chỉ đóng khi điều kiện chấp nhận đạt hoặc risk được authority chấp nhận đúng policy.

### Bước 7 — Cập nhật handover record

Liên kết finding đã đóng, action còn mở, owner và support boundary.

## 18. Bằng chứng trong Operational Readiness Review

ORR cần xác nhận nhóm nhận có thể vận hành dịch vụ với tài liệu, quyền và công cụ được bàn giao. Review phải xem bằng chứng thực tế, không chỉ kiểm tra danh mục link.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Scope/ownership | Service catalog, owner, RACI, support boundary | Ai chịu trách nhiệm sau thời điểm bàn giao? |
| Service documentation | Overview, SLI/SLO, capacity và known issues | Bên nhận có hiểu service và user impact không? |
| Architecture | Context/component/deployment/data flow/dependency map | Có thể xác định dependency và failure domain không? |
| Access | Access matrix, approvals, positive/negative tests | Người nhận có đúng quyền và truy cập được không? |
| Tooling | Dashboard, logs, traces, paging, ticket và CI/CD test | Công cụ có hoạt động bằng identity của bên nhận không? |
| Alerting | Alert inventory, route test, acknowledgement | On-call có nhận được cảnh báo và biết hành động không? |
| Runbook | Walkthrough/reverse shadowing và test result | Bên nhận có thể thực hiện quy trình quan trọng không? |
| Incident process | Severity, role, channel, escalation exercise | Có thể điều phối và truyền thông incident không? |
| Recovery | Backup/restore, rollback, failover evidence | Có thể khôi phục trong giới hạn đã cam kết không? |
| Knowledge transfer | Attendance, exercise, competency evidence | Người nhận đã thực hành theo vai trò chưa? |
| Risks/findings | Risk register, action, owner, expiry, guardrail | Khoảng trống còn lại có được kiểm soát không? |
| Acceptance | Sign-off, support window, transfer time | Hai bên đã xác nhận trách nhiệm và giới hạn hỗ trợ chưa? |
| Stabilization | Metrics, incident review, exit criteria | Dịch vụ đã ổn định để vào vận hành thường lệ chưa? |

### Checklist handover readiness

- [ ] Scope, service tier, environment và thời điểm chuyển giao được xác định.
- [ ] Service Owner, Operations Lead, backup owner và escalation rõ ràng.
- [ ] RACI và support boundary được thống nhất.
- [ ] Service overview, architecture và dependency map có owner/version.
- [ ] SLI/SLO, capacity baseline và known issues được bàn giao.
- [ ] Runbook, incident process, backup/restore và rollback có thể truy cập.
- [ ] Access matrix phản ánh quyền cần thiết theo vai trò.
- [ ] Bên nhận đăng nhập bằng identity của mình và kiểm tra quyền thực tế.
- [ ] Positive/negative authorization tests phù hợp đã đạt.
- [ ] Dashboard, logs, traces, paging và ticketing được kiểm tra.
- [ ] Alert test đến đúng on-call và escalation hoạt động.
- [ ] Vendor/support contact và dependency owner được xác nhận.
- [ ] Break-glass và privileged access có quy trình rõ.
- [ ] Knowledge transfer có walkthrough và reverse shadowing.
- [ ] Known issues, residual risks và open actions có owner/deadline.
- [ ] Sign-off ghi rõ acceptance, exception và transfer time.
- [ ] Stabilization plan có metrics, support window và exit criteria.
- [ ] Hồ sơ có source of truth, access control và review trigger.

Nếu bên nhận chưa thể truy cập dashboard critical, chưa có quyền cần thiết để triage, không biết escalation hoặc không thể tìm runbook recovery, handover chưa đạt điều kiện vận hành an toàn. Cần xử lý blocker hoặc chuyển thành ngoại lệ có thẩm quyền, giới hạn và thời hạn theo governance.

## 19. Những sai lầm thường gặp

- **Chỉ gửi link tài liệu:** người nhận có thể không có quyền hoặc tài liệu sai phiên bản. Kiểm tra access và source of truth.
- **Chỉ họp giới thiệu:** không chứng minh bên nhận tự vận hành được. Dùng walkthrough và reverse shadowing.
- **Không rõ thời điểm chuyển trách nhiệm:** incident có thể bị bỏ ngỏ giữa hai nhóm. Ghi transfer time và support boundary.
- **Thiếu backup owner:** một cá nhân nghỉ phép có thể làm mất khả năng hỗ trợ. Chỉ định primary và secondary.
- **Bàn giao sơ đồ cũ:** điều tra sai dependency hoặc failure domain. Gắn version và review trigger.
- **Cấp quyền quá rộng:** tạo blast radius lớn và khó audit. Dùng role theo nhiệm vụ và negative test.
- **Dùng tài khoản chung:** không truy vết actor và khó thu hồi. Dùng named identity.
- **Chỉ kiểm tra đăng nhập:** không chứng minh có quyền đúng trên resource. Test positive và negative authorization.
- **Không kiểm tra paging:** alert rule có thể tồn tại nhưng không đến on-call. Test end-to-end và acknowledgement.
- **Runbook thiếu stop condition:** người nhận có thể làm sự cố nặng hơn. Ghi expected result, abort và escalation.
- **Không công bố known issues:** đội mới lặp lại điều tra hoặc dùng workaround sai. Ghi impact và giới hạn.
- **Không có support window:** bên nhận bị bỏ lại ngay sau sign-off. Thống nhất stabilization và escalation.
- **Không thu hồi quyền tạm thời:** delivery access tồn tại quá lâu. Có kế hoạch review/revoke.
- **Đóng finding khi tạo ticket:** chưa chứng minh gap đã được khắc phục. Cần evidence và reviewer.
- **Không cập nhật hồ sơ sau go-live:** tài liệu nhanh chóng lệch thực tế. Gắn owner và change trigger.

Bàn giao hồ sơ dịch vụ, kiến trúc, quyền truy cập và công cụ giúp nhóm vận hành tiếp nhận trách nhiệm dựa trên thông tin đúng, quyền phù hợp và khả năng thực hành đã được xác minh. Khi ownership, support boundary, access, tooling, runbook và knowledge transfer đều có evidence, hai bên có thể xác định rõ điều kiện acceptance và xử lý khoảng trống trước khi chuyển sang vận hành thường lệ. ORR dựa trên những bằng chứng này giúp quyết định bàn giao production minh bạch và giảm rủi ro mất thông tin hoặc mất khả năng ứng phó sau go-live.
