# Hướng dẫn người nhận thực hiện thao tác và xử lý tình huống điển hình

Bàn giao một dịch vụ không hoàn tất khi người nhận đã được gửi link kiến trúc, runbook và dashboard. Người nhận cần biết dịch vụ làm gì, thành phần nào quan trọng, kiểm tra sức khỏe ở đâu, thao tác nào được phép, kết quả đúng trông như thế nào và khi nào phải dừng để gọi hỗ trợ. Nếu kiến thức chỉ nằm trong đầu người bàn giao, ca trực tiếp theo sẽ phải tự suy đoán trong lúc có áp lực.

**Hướng dẫn người nhận thực hiện thao tác và xử lý tình huống điển hình** là tài liệu thực hành giúp đội tiếp nhận có thể vận hành dịch vụ theo quy trình đã được xác minh. Hướng dẫn phải kết nối service context, quyền truy cập, dashboard, alert, runbook, thao tác thường nhật, tình huống sự cố và đường escalation. Mỗi thao tác cần nêu mục đích, precondition, quyền cần thiết, bước thực hiện, expected result, cách xác minh, rollback hoặc stop condition.

Trong module DevOps Reliability Operations, hoạt động này là một phần của handover và operational readiness. Mục tiêu là chuyển giao năng lực vận hành cho đội nhận dịch vụ, để họ có thể kiểm tra, xử lý các tình huống thường gặp, duy trì SLI/SLO và phối hợp incident response. Operational Readiness Review (ORR) cần có bằng chứng rằng người nhận đã truy cập được công cụ, hiểu phạm vi trách nhiệm, thực hành các thao tác quan trọng và biết cách escalation khi tình huống vượt quyền hoặc vượt khả năng xử lý.

## 1. Xác định người nhận và phạm vi bàn giao

Trước khi hướng dẫn thao tác, cần xác định ai sẽ tiếp nhận và họ chịu trách nhiệm đến đâu. Một service có thể có nhiều nhóm tham gia: application team, platform, database, network, security, vendor support và business operations.

### Nhóm người nhận

- **Primary operations/on-call:** nhận alert, triage, điều phối xử lý ban đầu và cập nhật incident.
- **Secondary/on-call escalation:** hỗ trợ khi primary không phản hồi hoặc sự cố vượt chuyên môn.
- **Service owner:** chịu trách nhiệm về service health, SLO, backlog và quyết định kỹ thuật.
- **Application engineer:** điều tra code, deployment, feature flag và application behavior.
- **Platform/SRE:** hỗ trợ cluster, runtime, capacity, observability và deployment platform.
- **Database/data owner:** hỗ trợ database health, migration, consistency, backup và restore.
- **Security/network:** hỗ trợ identity, access, firewall, certificate, egress và security incident.
- **Business/product contact:** xác nhận customer impact, ưu tiên chức năng và thông điệp nghiệp vụ.
- **Vendor/dependency contact:** hỗ trợ hệ thống ngoài, SLA và escalation theo hợp đồng.

Không mặc định mọi người nhận đều có quyền thực hiện mọi thao tác. Tài liệu cần tách rõ ai có thể quan sát, ai được thao tác, ai phê duyệt và ai chịu trách nhiệm chấp nhận rủi ro.

### Xác định phạm vi bàn giao

Ghi rõ:
- Service và business capability được bàn giao.
- Environment và region trong phạm vi.
- Các thành phần do đội nhận quản lý.
- Các thành phần do platform hoặc vendor quản lý.
- Support hours và on-call coverage.
- SLO và mức độ criticality.
- Các thao tác được phép theo role.
- Những thao tác cần approval hoặc specialist.
- Những hoạt động nằm ngoài phạm vi hỗ trợ.
- Ngày bắt đầu trách nhiệm và thời gian hypercare.

### RACI tham khảo

| Hoạt động | Operations | Service owner | Platform/SRE | Specialist |
|---|---|---|---|---|
| Kiểm tra dashboard và alert | R | A | C | I |
| Triage incident ban đầu | R | A | C | C |
| Restart workload theo runbook | R nếu được cấp quyền | A | C | I |
| Thay đổi capacity/architecture | C | A | R | C |
| Database failover/restore | I hoặc R theo policy | A | C | R |
| Security containment | C | A | C | R |
| Go/no-go recovery decision | C | A | C | C |
| Chấp nhận residual risk | I | R/C | C | A theo authority |

RACI phải được điều chỉnh theo tổ chức. Một chữ R hoặc A không thay thế danh sách contact, quyền thực tế và quy trình phê duyệt.

## 2. Chuẩn bị handover package

Người nhận cần một bộ thông tin đủ để tìm đúng tài liệu và thực hiện thao tác. Không nên buộc họ tự tìm trong nhiều kho không có index.

### Thành phần tối thiểu

| Thành phần | Nội dung người nhận cần |
|---|---|
| Service profile | Mục đích, owner, criticality, customer journey |
| Architecture | Sơ đồ runtime, data flow, trust boundary và failure domain |
| Dependency map | Dependency, owner, endpoint và cách kiểm tra |
| SLI/SLO | Indicator, target, window, error budget và dashboard |
| Alert catalog | Alert meaning, severity, route, threshold và action |
| Runbook | Precondition, bước thao tác, expected result, rollback và escalation |
| Access guide | Role, request process, JIT/break-glass và revoke |
| Deployment guide | Release, canary, rollback và change window |
| Data operations | Backup, restore, migration, queue và reconciliation |
| Capacity guide | Limits, quota, scaling, saturation và degraded mode |
| Incident guide | Severity, incident commander, communication và handover |
| Vendor contacts | Support tier, contract reference và escalation |
| Known risks | Open issues, exceptions, workarounds và expiry |
| Evidence index | Test, restore, failover, access và handover records |

### Tạo một điểm bắt đầu

Handover package nên có một trang entry point với:
- Tên service và owner.
- Link dashboard chính.
- Link on-call/incident channel.
- Link runbook index.
- Link deployment/change process.
- Link dependency contacts.
- Link access request.
- Danh sách thao tác nguy hiểm cần approval.
- Known issues và exceptions còn hiệu lực.
- Thời điểm tài liệu được xác minh gần nhất.

Link phải mở được bằng role của người nhận. Một link đúng nhưng người nhận không có quyền truy cập vẫn là một gap bàn giao.

### Phân biệt tài liệu chuẩn và bản tham khảo

Ghi rõ nguồn chuẩn cho từng loại:
- Service catalog là nguồn owner và criticality.
- Observability platform là nguồn metrics/alerts.
- Deployment system là nguồn release state.
- Change system là nguồn approval.
- Secret manager là nguồn credential, không copy secret vào tài liệu.
- Incident platform là nguồn incident timeline.
- Risk register là nguồn exception và risk acceptance.

Không lưu bản sao tĩnh của dữ liệu thường xuyên thay đổi nếu bản sao có thể gây nhầm lẫn với source of truth.

## 3. Định hướng service cho người nhận

Người nhận cần hiểu dịch vụ trước khi thực hiện thao tác. Bắt đầu bằng business context rồi đi đến các thành phần kỹ thuật và failure mode.

### Những điều cần giải thích

- Service phục vụ ai và hành trình nghiệp vụ nào.
- Request hoặc event đi qua những thành phần nào.
- Thành phần nào lưu dữ liệu bền vững.
- Thành phần nào có thể rebuild hoặc mất tạm thời.
- Dependency nào là critical.
- Failure domain gồm region, zone, cluster và provider nào.
- SLI/SLO nào thể hiện trải nghiệm người dùng.
- Alert nào cần page và alert nào chỉ tạo ticket.
- Chế độ degraded service được phép.
- Những thao tác có thể làm mất dữ liệu hoặc tăng blast radius.

### Sơ đồ luồng xử lý

Một sơ đồ đơn giản cần chỉ ra đường đi và điểm kiểm soát:

~~~mermaid
flowchart LR
    U["User or client"] --> E["Edge / API gateway"]
    E --> A["Application service"]
    A --> D["Database"]
    A --> Q["Queue / event broker"]
    Q --> W["Background workers"]
    A --> X["External dependencies"]
    A --> O["Logs, metrics and traces"]
    O --> N["Alerting and on-call"]
    N --> I["Incident response"]
~~~

Sơ đồ thực tế cần dùng tên thành phần và dependency đúng với service. Người nhận cần biết nơi kiểm tra từng thành phần, không chỉ nhớ hình dạng kiến trúc.

### Critical path và non-critical path

Phân biệt:
- Request đồng bộ ảnh hưởng trực tiếp đến customer journey.
- Worker bất đồng bộ có thể xử lý sau.
- Cache có thể rebuild hay không.
- Reporting có thể tạm dừng hay không.
- External dependency có fallback không.
- Data store nào là source of truth.

Thông tin này giúp người nhận tránh restart hoặc tắt một thành phần quan trọng chỉ vì dashboard hiển thị lỗi.

## 4. Kiểm tra quyền truy cập trước khi nhận ca

Một runbook không thể thực hiện nếu người nhận thiếu quyền hoặc phải tìm cách xin quyền trong lúc incident. Ngược lại, cấp quyền quá rộng làm tăng blast radius.

### Access checklist

Xác minh người nhận có quyền phù hợp với role đối với:
- Observability dashboard và alert details.
- Incident management và communication channel.
- Service catalog và dependency map.
- Deployment status và change record.
- Runtime read-only access.
- Logs/traces theo classification.
- Cloud/cluster console nếu nhiệm vụ yêu cầu.
- Database read-only tooling khi được phép.
- Vendor support portal.
- Access request/JIT workflow.
- Break-glass process và approver.

### Kiểm tra bằng danh tính thực

Không chỉ xác minh quyền của người bàn giao hoặc admin. Người nhận cần đăng nhập bằng identity thực của mình và thử mở công cụ theo role dự kiến.

Ghi:
- Identity/role đã kiểm tra.
- Resource/environment.
- Thao tác đọc được phép.
- Thao tác bị từ chối đúng policy.
- Ticket/approval reference.
- Thời điểm và người xác minh.

### JIT và break-glass

Với quyền nâng cao:
- Xác định trigger cần quyền.
- Xác định authority phê duyệt.
- Cấp scope tối thiểu.
- Dùng thời hạn ngắn.
- Ghi audit.
- Thu hồi sau thao tác.
- Xác minh không còn session/token hoặc temporary grant.

Break-glass là cơ chế khẩn cấp theo policy, không phải tài khoản dùng chung hằng ngày. Người nhận cần biết nơi bắt đầu và ai có quyền phê duyệt, không cần ghi secret vào handover document.

### Nếu thiếu quyền

1. Không mượn identity của người khác.
2. Ghi rõ resource/action bị chặn.
3. Tạo access request theo quy trình.
4. Escalate cho owner hoặc administrator.
5. Xác minh lại sau khi cấp quyền.
6. Ghi gap vào handover/ORR nếu quyền là điều kiện bắt buộc.

Nếu người nhận chưa thể thực hiện nhiệm vụ trọng yếu do thiếu quyền, cần giữ lại hỗ trợ từ đội hiện tại hoặc đánh dấu handover chưa hoàn tất.

## 5. Dạy cách đọc dashboard và xác định service health

Người nhận cần hiểu dashboard thể hiện điều gì, dữ liệu mới đến đâu và khi nào một tín hiệu cần hành động.

### Dashboard cần đi từ tổng quan đến nguyên nhân

1. Service overview: availability, traffic, errors và latency.
2. SLO view: compliance, burn rate và error budget.
3. Dependency health: database, cache, broker và external API.
4. Saturation: CPU, memory, storage, connection và queue.
5. Deployment/change overlay: thay đổi gần thời điểm sự cố.
6. Business signals: transaction success, checkout completion hoặc workflow state.

### Kiểm tra freshness và scope

Khi đọc dashboard:
- Chọn đúng service/environment/region.
- Kiểm tra time range và timezone.
- Xác nhận data-through timestamp.
- Xem sampling hoặc aggregation.
- So sánh với baseline cùng khung giờ.
- Xác định metric là per-instance hay aggregate.
- Kiểm tra missing data có nghĩa là no traffic hay telemetry failure.

Dashboard xanh không chứng minh mọi hành trình nghiệp vụ hoạt động. Cần kết hợp synthetic check hoặc business-level metric.

### Health check thực hành

Người nhận nên thực hành:
- Mở service overview.
- Chọn time range gần nhất và một khoảng so sánh.
- Kiểm tra request rate, error rate và p95/p99 latency.
- Kiểm tra SLO burn rate.
- Xem dependency panel.
- Đối chiếu deployment gần nhất.
- Chạy synthetic journey nếu có quyền.
- Ghi kết quả và giải thích một tín hiệu bất thường mẫu.

Expected result là người nhận chỉ ra được service đang healthy, degraded hay unknown, và nêu được bằng chứng hỗ trợ nhận định.

## 6. Hướng dẫn xử lý alert

Alert là tín hiệu cần được phân loại và xác minh. Không phải alert nào cũng yêu cầu restart hoặc page toàn bộ đội.

### Quy trình đọc alert

1. Xác định service, environment và severity.
2. Đọc description, threshold và thời gian bắt đầu.
3. Mở dashboard/runbook liên quan.
4. Kiểm tra alert có duplicate hoặc đã được acknowledge không.
5. Xem các alert tương quan.
6. Đánh giá customer/business impact.
7. Xác định owner và người cần tham gia.
8. Ghi nhận triage decision.
9. Thực hiện bước được phép hoặc mở incident/escalate.

### Phân biệt symptom và cause

Ví dụ, alert CPU cao có thể là:
- Traffic tăng hợp lệ.
- Retry storm.
- Memory pressure dẫn đến GC.
- Query database chậm làm thread giữ lâu.
- Autoscaler không scale được.
- Workload bị lặp hoặc stuck.

Không kết luận root cause từ tên alert. Dùng metric tương quan và change timeline.

### Acknowledge và ownership

Khi nhận alert:
- Acknowledge theo incident/alert policy.
- Ghi người nhận và timestamp.
- Nêu action đang thực hiện.
- Chuyển owner rõ ràng nếu cần specialist.
- Không để alert bị acknowledge mà không có người theo dõi.
- Nếu chưa xử lý được, escalate theo route và ghi lại thời điểm.

Acknowledge không đồng nghĩa issue đã được giải quyết.

## 7. Quy trình triage incident ban đầu

Người nhận cần biết cách biến một alert hoặc báo cáo người dùng thành một incident có scope và người điều phối.

### Các bước triage

1. Xác nhận tín hiệu: alert, synthetic check, ticket hoặc báo cáo người dùng.
2. Xác định service, environment, region và thời điểm bắt đầu.
3. Đánh giá impact: số người dùng, chức năng, tenant và dữ liệu.
4. Xác định severity theo rubric.
5. Mở incident và chỉ định incident commander khi cần.
6. Ghi timeline và evidence ban đầu.
7. Kiểm tra deployment/change gần nhất.
8. Kiểm tra dependency và shared failure.
9. Chọn mitigation an toàn theo runbook.
10. Gửi update theo cadence.
11. Escalate khi vượt quyền hoặc chuyên môn.
12. Xác nhận recovery bằng SLI và business validation.

### Không làm trong giai đoạn đầu

- Không restart hàng loạt khi chưa biết blast radius.
- Không xóa dữ liệu, queue hoặc snapshot để làm dashboard xanh.
- Không đổi nhiều biến cùng lúc khiến mất khả năng xác định nguyên nhân.
- Không tắt alert để tránh noise.
- Không đưa secret hoặc customer payload vào kênh rộng.
- Không hứa thời gian phục hồi nếu chưa có cơ sở.
- Không thay đổi production ngoài quyền hoặc change policy.

### Khi nào cần nâng severity

- Customer impact lan rộng hoặc tăng nhanh.
- Data integrity hoặc security có nguy cơ.
- SLO burn rate tăng nhanh.
- Critical dependency mất khả năng phục vụ.
- Mitigation ban đầu không hiệu quả.
- RTO/RPO có nguy cơ không đạt.
- Incident cần nhiều team hoặc vendor phối hợp.

## 8. Thực hiện các thao tác vận hành thường nhật

Các thao tác thường nhật cần được dạy bằng thực hành có giám sát. Mỗi thao tác phải dựa trên runbook đã được owner phê duyệt.

### Health check đầu ca

- Mở dashboard service.
- Kiểm tra SLO/error budget.
- Xem alert đang firing hoặc unresolved.
- Kiểm tra dependency health.
- Xem deployment/change gần nhất.
- Kiểm tra queue age/backlog.
- Kiểm tra backup/replication signal nếu thuộc trách nhiệm.
- Đọc handover từ ca trước.
- Xác nhận known issue và maintenance window.

Expected result: người nhận có thể báo cáo trạng thái service, alert đang mở, thay đổi gần nhất và các việc cần theo dõi.

### Kiểm tra queue và worker

- Xem queue depth, oldest message age và consumer lag.
- So sánh arrival rate với processing rate.
- Kiểm tra retry/DLQ.
- Xác định worker health và concurrency.
- Kiểm tra downstream dependency.
- Xác minh idempotency/replay policy trước khi replay.
- Escalate nếu backlog tăng kéo dài hoặc có poison message.

Không purge queue hoặc replay toàn bộ DLQ nếu chưa có owner và quy trình xác minh side effect.

### Kiểm tra backup status

- Xem backup job gần nhất.
- Xác nhận artifact ID và retention.
- Kiểm tra replication/backup lag.
- Xem alert của backup pipeline.
- Xác nhận restore test gần nhất còn hiệu lực.
- Escalate khi backup stale hoặc integrity chưa rõ.

Backup job thành công không chứng minh restore thành công. Restore chỉ được thực hiện theo runbook, change/approval và data owner.

### Kiểm tra certificate và secret expiry

- Xem inventory/expiry dashboard.
- Xác định owner và consumer.
- Kiểm tra rotation plan.
- Xác minh certificate chain hoặc secret reference.
- Theo dõi cảnh báo trước hạn.
- Không copy secret vào ticket hoặc chat.
- Thực hiện rotation theo change/runbook đã phê duyệt.

### Kiểm tra capacity

- Xem CPU/memory saturation.
- Xem node/pod/instance count.
- Kiểm tra quota và autoscaling ceiling.
- Xem storage growth, IOPS và database connections.
- Kiểm tra network egress và rate limit.
- Đối chiếu traffic với forecast.
- Ghi capacity risk và escalation nếu headroom thấp.

## 9. Thực hiện deployment và rollback theo quyền

Deployment là thao tác có blast radius. Người nhận cần biết vai trò của mình trong change process.

### Trước deployment

- Xác nhận change được phê duyệt.
- Xác nhận artifact/version/digest.
- Kiểm tra preflight gate.
- Kiểm tra config và secret reference.
- Xác nhận backup/rollback plan nếu cần.
- Kiểm tra SLO và current incident state.
- Xác định canary/rollout strategy.
- Xác nhận người giám sát và decision authority.

### Trong deployment

- Theo dõi rollout status.
- Xem readiness/liveness và error rate.
- Theo dõi latency, saturation và dependency.
- Kiểm tra synthetic/business journey.
- Dừng rollout nếu guardrail fail.
- Ghi thời điểm và revision.

### Rollback

Rollback chỉ thực hiện theo điều kiện và quyền đã định:
1. Xác nhận rollback trigger.
2. Thông báo incident/change owner.
3. Kiểm tra rollback target và compatibility.
4. Thực hiện theo runbook.
5. Theo dõi rollout.
6. Xác minh SLI/SLO và business behavior.
7. Ghi result và follow-up.

Không rollback schema hoặc data migration một cách máy móc. Có migration cần forward-fix hoặc expand-and-contract sequence.

## 10. Xử lý tình huống: latency tăng hoặc error rate cao

### Dấu hiệu

- p95/p99 latency vượt mục tiêu.
- HTTP 5xx hoặc business failure tăng.
- Request timeout.
- Queue age tăng.
- SLO burn rate tăng.

### Cách kiểm tra

1. Xác định bắt đầu từ thời điểm nào.
2. Phân vùng theo endpoint, region, tenant hoặc version.
3. So sánh traffic và error rate.
4. Kiểm tra dependency latency.
5. Kiểm tra database connection, lock và slow query.
6. Kiểm tra CPU, memory, GC và thread pool.
7. Xem deployment/config change.
8. Kiểm tra retry amplification.

### Hành động có thể xem xét

- Dừng rollout nếu trùng release.
- Giới hạn traffic hoặc bật admission control theo policy.
- Tắt feature không thiết yếu nếu có flag đã được phê duyệt.
- Giảm retry hoặc isolate dependency theo runbook.
- Scale trong giới hạn quota và capacity đã xác minh.
- Escalate database/platform specialist nếu bottleneck nằm ngoài quyền.

### Xác minh recovery

- Latency và error rate trở lại mục tiêu.
- SLO burn rate giảm.
- Business synthetic test pass.
- Queue age không tiếp tục tăng.
- Không xuất hiện data integrity issue.
- Theo dõi đủ thời gian để chắc chắn lỗi không tái phát.

## 11. Xử lý tình huống: dependency không phản hồi

Dependency có thể là database, identity provider, payment service, message broker hoặc vendor API.

### Triage

- Xác định dependency và service nào bị ảnh hưởng.
- Kiểm tra health/status từ nguồn độc lập nếu có.
- Phân biệt DNS, network, TLS, authentication, quota và application error.
- Kiểm tra timeout/retry/circuit breaker.
- Xem service có fallback hoặc degraded mode không.
- Xác định data consistency và in-flight request risk.

### Hành động

- Dùng fallback đã được thiết kế và phê duyệt.
- Giới hạn retry để tránh khuếch đại tải.
- Chuyển chức năng sang read-only hoặc queue nếu an toàn.
- Mở incident và gọi dependency owner/vendor.
- Cập nhật business owner về chức năng bị ảnh hưởng.
- Không thay endpoint hoặc bỏ TLS verification để “thử nhanh”.

### Recovery check

- Dependency health được xác nhận.
- Connection pool và queue/backlog ổn định.
- Retry không tạo duplicate.
- Data reconciliation hoàn tất nếu cần.
- Customer journey quan trọng pass.

## 12. Xử lý tình huống: queue backlog hoặc worker bị kẹt

### Dấu hiệu

- Queue depth tăng liên tục.
- Oldest message age vượt ngưỡng.
- Consumer lag tăng.
- DLQ tăng.
- Worker restart hoặc không xử lý được message.

### Cách điều tra

- So sánh message arrival và processing rate.
- Kiểm tra worker replicas, CPU/memory và thread pool.
- Xem error/retry theo message type.
- Kiểm tra poison message.
- Kiểm tra dependency chậm.
- Xem deployment hoặc schema change.
- Kiểm tra consumer group offset và partition assignment.

### Hành động an toàn

- Tạm giảm producer rate nếu policy cho phép.
- Isolate poison message theo quy trình.
- Scale consumer khi downstream đủ capacity.
- Điều chỉnh concurrency trong giới hạn đã thử tải.
- Giữ nguyên message cần điều tra.
- Chỉ replay DLQ sau khi xác nhận idempotency và owner phê duyệt.

### Xác minh

- Processing rate vượt arrival rate đủ lâu để drain backlog.
- Oldest message age giảm.
- DLQ không tăng bất thường.
- Side effect không bị duplicate.
- Business state được đối soát.

## 13. Xử lý tình huống: database chậm hoặc hết connection

### Dấu hiệu

- Connection pool cạn.
- Query latency hoặc lock wait tăng.
- Replication lag tăng.
- CPU/IOPS/storage saturation.
- Application timeout hoặc retry tăng.

### Triage

- Kiểm tra database health và connection count.
- Xác định query hoặc workload tạo tải.
- Kiểm tra transaction dài và lock contention.
- Đối chiếu deployment và schema migration.
- Kiểm tra connection leak.
- Kiểm tra storage/IOPS và replication state.
- Xác định ảnh hưởng tới write path và data integrity.

### Hành động

- Dừng migration hoặc rollout nếu có liên quan và được phép.
- Giới hạn concurrency hoặc traffic theo runbook.
- Dừng job không thiết yếu nếu owner phê duyệt.
- Escalate DBA/data owner.
- Không kill session hoặc promote replica tùy tiện.
- Không tăng connection pool vượt giới hạn database.

### Xác minh

- Connection usage có headroom.
- Query latency và lock wait giảm.
- Replication lag nằm trong giới hạn.
- Transaction integrity được xác nhận.
- Application error rate và latency phục hồi.

## 14. Xử lý tình huống: capacity gần cạn hoặc autoscaling không hoạt động

### Dấu hiệu

- CPU/memory saturation.
- Pending pod hoặc instance provisioning fail.
- Autoscaler đạt max replicas.
- Quota hoặc subnet IP cạn.
- Queue age tăng.
- Latency và error rate tăng.

### Triage

- Xác định resource dimension đang giới hạn.
- Kiểm tra autoscaler desired/current/max.
- Xác minh quota, node pool và IP capacity.
- Xem workload demand và request mix.
- Kiểm tra scheduling constraint/affinity.
- Kiểm tra provider capacity hoặc control plane.

### Hành động

- Áp dụng admission control hoặc traffic cap đã phê duyệt.
- Tạm hoãn workload non-critical.
- Scale theo quota và capacity đã xác minh.
- Escalate platform/cloud owner để xử lý quota.
- Không tăng replica vô hạn nếu downstream đã bão hòa.
- Không tắt security control để tạo tài nguyên nhanh.

### Xác minh

- Pending workload được giải quyết.
- Saturation giảm.
- Latency/error đạt mục tiêu.
- Downstream còn headroom.
- Capacity đủ cho failure/zone scenario theo yêu cầu.

## 15. Xử lý tình huống: backup, replication hoặc restore không đạt

### Dấu hiệu

- Backup job failed hoặc stale.
- Artifact không tồn tại hoặc integrity fail.
- Replication lag vượt RPO.
- Restore test không hoàn tất.
- Recovery point không xác định.
- Database replica không healthy.

### Triage

- Xác định data set và business criticality.
- Kiểm tra lần backup/replication cuối cùng.
- Xác định recovery point và RPO budget.
- Kiểm tra storage, credentials, KMS và network.
- Xem thay đổi retention hoặc engine.
- Xác định có incident hoặc corruption không.

### Hành động

- Mở incident/data protection escalation nếu RPO bị đe dọa.
- Bảo vệ backup artifact và audit evidence.
- Gọi data owner/DBA/continuity lead.
- Không overwrite backup tốt bằng artifact lỗi.
- Không chạy restore lên production khi chưa có approval.
- Thực hiện restore test trong môi trường được phép.

### Xác minh

- Artifact đọc được và integrity pass.
- Recovery point được xác định.
- Restore đạt RTO/RPO.
- Application và business reconciliation pass.
- Owner chấp nhận kết quả.

## 16. Xử lý tình huống: cảnh báo bảo mật hoặc truy cập bất thường

### Dấu hiệu

- Login hoặc token use bất thường.
- Privileged action ngoài change window.
- Egress đến destination chưa phê duyệt.
- Secret/certificate bị lộ hoặc nghi compromise.
- Policy deny tăng bất thường.
- Deployment artifact không hợp lệ.
- Audit event cho thấy truy cập ngoài scope.

### Hành động ban đầu

1. Mở security incident theo policy.
2. Ghi nhận alert ID, actor, resource và timestamp.
3. Bảo toàn audit evidence.
4. Escalate security/on-call authority.
5. Cô lập workload hoặc revoke credential theo runbook và quyền được cấp.
6. Hạn chế chia sẻ chi tiết trong kênh rộng.
7. Không xóa log hoặc artifact evidence.
8. Phối hợp privacy/legal khi dữ liệu có thể bị ảnh hưởng.

### Điều không nên làm

- Không tự điều tra bằng cách truy cập dữ liệu ngoài scope.
- Không gửi secret hoặc payload nhạy cảm vào chat.
- Không tự xóa resource đáng ngờ trước khi security quyết định nếu điều đó phá evidence.
- Không thông báo khách hàng hoặc cơ quan bên ngoài nếu chưa được authority giao trách nhiệm.

## 17. Hướng dẫn thay đổi cấu hình và secret

Cấu hình có thể ảnh hưởng behavior, capacity, security và data integrity. Người nhận cần biết thay đổi nào được phép và cách xác minh.

### Trước khi thay đổi

- Xác định mục đích và change reference.
- Kiểm tra owner và approver.
- Xác định environment và resource.
- Review diff và default value.
- Xác nhận secret reference, không copy secret.
- Kiểm tra compatibility và rollback.
- Xác nhận monitoring sau thay đổi.

### Sau khi thay đổi

- Xác minh runtime đã nhận cấu hình.
- Kiểm tra không có drift ngoài dự kiến.
- Chạy smoke/synthetic test.
- Kiểm tra SLI/SLO và error rate.
- Ghi config revision và timestamp.
- Thu hồi quyền JIT nếu đã dùng.

### Rotation

Với secret/certificate:
- Kiểm tra consumer và dependency.
- Dùng overlap window nếu hỗ trợ.
- Cập nhật secret theo runbook.
- Xác minh client đã dùng credential mới.
- Revoke credential cũ sau khi xác nhận.
- Kiểm tra không còn consumer dùng credential cũ.
- Lưu audit, không lưu giá trị secret.

## 18. Quy trình communication và escalation

Người nhận cần biết ai được thông báo, kênh nào dùng cho điều phối và thông tin nào phải cập nhật.

### Kênh theo mục đích

- Incident bridge: điều phối xử lý thời gian thực.
- Incident channel: timeline, action và coordination.
- Status page: thông tin customer-facing đã được duyệt.
- Ticket/change: công việc và approval có thể theo dõi.
- Vendor portal/phone: escalation theo contract.
- Out-of-band channel: phương án khi hệ thống chat/email chính không hoạt động.

### Nội dung update

Một status update nên có:
- Incident ID và severity.
- Service/region/function bị ảnh hưởng.
- Customer/business impact đã xác minh.
- Thời điểm bắt đầu và trạng thái hiện tại.
- Mitigation đang thực hiện.
- Điều gì đã biết và chưa biết.
- Next update time.
- Owner/incident commander.

Không suy đoán nguyên nhân hoặc thời gian phục hồi như sự thật. Ghi rõ điều gì đã xác minh và điều gì đang điều tra.

### Escalation triggers

Escalate khi:
- Không có quyền thực hiện bước tiếp theo.
- Runbook không khớp runtime.
- Rủi ro data/security xuất hiện.
- Customer impact lan rộng.
- Mitigation không cải thiện.
- SLO/RTO/RPO có nguy cơ không đạt.
- Vendor/dependency cần quyền hỗ trợ.
- Người nhận không thể xác định root cause trong thời gian triage policy cho phép.

Khi escalation, bàn giao context: symptom, impact, timeline, evidence, actions đã thử, result và câu hỏi cần specialist quyết định.

## 19. Shift handover giữa các ca

Bàn giao giữa các ca cần chuyển cả trạng thái kỹ thuật lẫn quyết định đang mở.

### Handover note tối thiểu

- Service/environment/region.
- Incident hoặc alert đang mở.
- Current health và SLO/error budget.
- Customer impact.
- Actions đã thực hiện và kết quả.
- Change/deployment gần nhất.
- Dependency status.
- Queue/backlog và data recovery state.
- Known issue và exception còn hiệu lực.
- Next action, owner và deadline.
- Escalation đang chờ.
- Thời điểm update tiếp theo.

### Quy trình handover

1. Ca hiện tại chuẩn bị note và dashboard links.
2. Ca tiếp theo đọc và đặt câu hỏi.
3. Cùng kiểm tra trạng thái quan trọng.
4. Xác nhận owner cho từng action.
5. Nêu rõ quyết định cần escalation.
6. Ghi thời điểm chuyển trách nhiệm.
7. Ca mới acknowledge nhận bàn giao.

Không dùng “mọi thứ ổn” làm handover note nếu vẫn còn alert, backlog hoặc exception chưa đóng.

## 20. Đào tạo bằng walkthrough và thực hành

Tài liệu đọc một mình không chứng minh người nhận có thể vận hành. Cần tổ chức walkthrough và hands-on exercise theo mức rủi ro.

### Các cấp độ thực hành

- **Explain:** người bàn giao giải thích service, dashboard và runbook.
- **Demonstrate:** người bàn giao làm mẫu một thao tác trong môi trường an toàn.
- **Guided practice:** người nhận thực hiện với người bàn giao quan sát.
- **Independent practice:** người nhận tự thực hiện kịch bản đã định.
- **Assessment:** reviewer đối chiếu kết quả với tiêu chí.
- **Follow-up:** xử lý gap và thực hành lại nếu cần.

### Bài thực hành gợi ý

| Bài tập | Người nhận cần chứng minh |
|---|---|
| Health check đầu ca | Đọc dashboard, xác định trạng thái và SLO |
| Alert triage | Xác định severity, impact, owner và runbook |
| Deployment observation | Theo dõi rollout và nhận biết rollback trigger |
| Queue backlog | Phân tích arrival/processing rate và escalation |
| Dependency degradation | Phân biệt lỗi network/auth/provider |
| Capacity pressure | Xác định saturation/quota và chọn mitigation an toàn |
| Backup status | Xác định backup freshness và khi nào cần escalation |
| Security alert | Bảo toàn evidence và gọi đúng security authority |
| Shift handover | Bàn giao trạng thái, owner và next action |

Không yêu cầu người mới thực hiện thao tác destructive trên production chỉ để chứng minh năng lực. Có thể dùng staging, sandbox, game day hoặc controlled simulation.

### Tiêu chí đánh giá

- Thực hiện đúng thứ tự.
- Dùng đúng identity và quyền.
- Xác minh precondition.
- Nhận biết stop condition.
- Không vượt scope.
- Đọc đúng expected result.
- Ghi evidence và timeline.
- Escalate đúng lúc.
- Giao tiếp rõ ràng.
- Hoàn thành rollback/cleanup nếu bài tập yêu cầu.

## 21. Mẫu thao tác runbook cho người nhận

Một thao tác nên có format nhất quán để giảm nhầm lẫn.

~~~yaml
operational_task:
  id: OPS-HEALTHCHECK-001
  title: "Kiểm tra sức khỏe Order API đầu ca"
  owner: commerce-platform
  role_required: operations-readonly

  purpose: "Xác định service health và các vấn đề cần theo dõi"
  preconditions:
    - "Đăng nhập bằng identity cá nhân"
    - "Có quyền đọc dashboard và incident channel"
    - "Chọn đúng production environment"

  steps:
    - action: "Mở service overview dashboard"
      expected: "Dashboard hiển thị đúng service và region"
    - action: "Kiểm tra availability, latency và error rate"
      expected: "Metric có dữ liệu mới và nằm trong ngưỡng đã định"
    - action: "Kiểm tra SLO burn rate và active alerts"
      expected: "Alert và SLO status được ghi nhận"
    - action: "Kiểm tra dependency và deployment timeline"
      expected: "Dependency health và change gần nhất được xác định"

  stop_conditions:
    - "Dashboard không có dữ liệu mới"
    - "Critical alert đang firing"
    - "SLO burn rate vượt escalation threshold"

  escalation:
    owner: commerce-platform-oncall
    runbook: "service-health-triage"
    channel: "approved-incident-channel"

  evidence:
    record: "shift-healthcheck-record"
    fields:
      - "timestamp"
      - "operator"
      - "environment"
      - "dashboard-range"
      - "health-status"
      - "open-alerts"

  completion:
    expected: "Health state, alert và next action được ghi nhận"
~~~

Mẫu là cấu trúc tham khảo. Các tên dashboard, role, ngưỡng và kênh phải lấy từ hệ thống thật.

## 22. Mẫu handover record

~~~yaml
service_handover:
  service: order-api
  environment: production
  handover_date: "YYYY-MM-DD"
  service_owner: commerce-platform
  receiving_team: production-operations

  scope:
    included:
      - "First-line alert triage"
      - "Routine health checks"
      - "Approved workload restart"
      - "Incident communication"
    excluded:
      - "Database restore without data-owner approval"
      - "Security incident investigation beyond assigned role"
      - "Architecture and schema changes"

  references:
    service_profile: "service-catalog-reference"
    dashboard: "service-dashboard-reference"
    runbook_index: "runbook-index-reference"
    incident_process: "incident-policy-reference"
    dependency_map: "dependency-map-reference"
    access_request: "access-workflow-reference"

  access_validation:
    operator_identity: "receiving-operator"
    dashboard_read: passed
    incident_channel: passed
    runtime_read_only: passed
    privileged_access: "jit-only"
    validation_record: "access-test-reference"

  training:
    walkthrough_completed: true
    exercises:
      - id: health-check
        result: passed
      - id: alert-triage
        result: passed
      - id: dependency-degradation
        result: needs_follow_up
    open_training_actions:
      - owner: "receiving-team-lead"
        due: "YYYY-MM-DD"

  operations:
    primary_oncall: "rotation-reference"
    escalation_contact: "service-owner-contact"
    vendor_support: "vendor-support-reference"
    known_issues: []
    active_exceptions: []

  acceptance:
    receiving_owner: "operations-lead"
    handed_over_by: "service-team-lead"
    decision: "accepted_with_actions"
    accepted_at: "YYYY-MM-DDThh:mm:ssZ"
    review_due: "YYYY-MM-DD"
~~~

Không điền credential, token, private endpoint có quyền truy cập hoặc thông tin cá nhân không cần thiết vào handover record. Reference phải mở được theo quyền của người nhận.

## 23. Tiêu chí hoàn tất bàn giao

Bàn giao chỉ hoàn tất khi người nhận có đủ thông tin, quyền và năng lực theo phạm vi được giao.

### Readiness checklist

- [ ] Service purpose, owner và criticality được giải thích.
- [ ] Architecture và dependency map đã được walkthrough.
- [ ] SLI/SLO và dashboard đã được hướng dẫn.
- [ ] Người nhận mở được dashboard bằng identity của mình.
- [ ] Alert catalog và severity đã được giải thích.
- [ ] Người nhận biết acknowledge, triage và escalation.
- [ ] Runbook trọng yếu đã được walkthrough.
- [ ] Các thao tác thường nhật đã được thực hành.
- [ ] Stop condition và quyền hạn đã được làm rõ.
- [ ] Deployment/rollback role đã được xác định.
- [ ] Backup/restore và DR boundary đã được giải thích.
- [ ] Security/privacy escalation đã được hướng dẫn.
- [ ] Vendor và specialist contacts đã được xác minh.
- [ ] Shift handover format đã được thực hành.
- [ ] Known issues và active exceptions đã được bàn giao.
- [ ] Training gaps có owner và deadline.
- [ ] Receiving owner xác nhận nhận trách nhiệm.
- [ ] Service owner và operations lead ghi decision.

### Trạng thái bàn giao

| Trạng thái | Điều kiện |
|---|---|
| **Accepted** | Người nhận có access, hoàn thành walkthrough và thực hành các thao tác trọng yếu, open action không chặn phạm vi nhận |
| **Accepted with actions** | Có gap giới hạn, có biện pháp hỗ trợ, owner và deadline; trách nhiệm được giới hạn rõ |
| **Not accepted** | Thiếu quyền, thiếu contact/runbook, không xử lý được tình huống trọng yếu hoặc không có người chịu trách nhiệm |

Không dùng trạng thái accepted để che giấu việc người nhận chưa thể xử lý một thao tác critical. Có thể giới hạn phạm vi tiếp nhận hoặc kéo dài hypercare.

## 24. Hypercare sau bàn giao

Sau khi chuyển trách nhiệm, cần một giai đoạn hỗ trợ tăng cường để xử lý câu hỏi và phát hiện gap trong tài liệu.

### Hypercare plan

- Thời gian bắt đầu và kết thúc.
- Service team contact.
- Receiving team contact.
- Daily/weekly review cadence.
- Incident escalation.
- Known issue watchlist.
- Training session còn lại.
- Decision authority trong giai đoạn chuyển tiếp.
- Exit criteria.

### Exit criteria

- Không còn gap bàn giao critical.
- Người nhận tự thực hiện health check và triage.
- Alert route và contact hoạt động.
- Runbook được cập nhật từ feedback.
- Open actions có owner và kế hoạch.
- Service owner và receiving owner xác nhận kết thúc hypercare.

Hypercare không nên trở thành support lâu dài không có thời hạn. Nếu cần kéo dài, phải có lý do, owner và ngày review mới.

## 25. Đưa handover vào Operational Readiness Review

ORR cần xác minh người nhận có thể thực hiện nhiệm vụ vận hành được giao.

Các câu hỏi cần trả lời:

- Receiving team và phạm vi trách nhiệm đã được xác định chưa?
- Có service profile, architecture, dependency và owner reference không?
- Handover package có một điểm bắt đầu và link truy cập được không?
- Người nhận đã thử access bằng identity của mình chưa?
- Quyền read, operate, approve và break-glass có được phân biệt không?
- Dashboard, alert catalog và SLO đã được hướng dẫn chưa?
- Runbook có precondition, expected result, stop condition và escalation không?
- Người nhận đã thực hành health check và alert triage chưa?
- Các tình huống điển hình đã được walkthrough hoặc mô phỏng chưa?
- Người nhận biết thao tác nào cần approval/specialist không?
- Vendor và dependency contacts đã được xác minh chưa?
- Shift handover và communication channel đã được thực hành chưa?
- Known issues, exceptions và training gaps có owner/deadline không?
- Có bằng chứng access test, walkthrough và exercise result không?
- Receiving owner đã xác nhận nhận trách nhiệm chưa?
- Hypercare có duration và exit criteria không?

ORR nên lưu handover record, access validation, exercise results, training gaps, contact verification và acceptance decision. Tài liệu đã gửi qua email không đủ để chứng minh người nhận đã sẵn sàng.

## 26. Những sai lầm thường gặp

**Chỉ gửi link tài liệu.** Người nhận có thể không mở được hoặc không biết bắt đầu từ đâu. Cần entry point và walkthrough.

**Bàn giao cho cả team nhưng không có accountable owner.** Khi incident xảy ra không ai nhận việc. Cần receiving owner và on-call route.

**Dùng quyền của người bàn giao để demo.** Không chứng minh người nhận có access. Cần test bằng identity thực.

**Không nói rõ thao tác nguy hiểm.** Người nhận có thể restart, replay hoặc restore vượt quyền. Cần role, approval và stop condition.

**Chỉ đọc runbook, không thực hành.** Bước thiếu hoặc quyền sai chỉ lộ ra khi thực hiện. Cần guided và independent exercise.

**Không hướng dẫn dashboard context.** Người nhận đọc sai environment hoặc time range. Cần scope, freshness và query walkthrough.

**Acknowledge alert nhưng không có owner.** Incident bị bỏ quên. Cần assignment và escalation.

**Không bàn giao known issues và exceptions.** Ca mới lặp lại điều tra hoặc dùng workaround đã hết hạn. Cần risk/exception register.

**Không kiểm tra vendor contact.** Số điện thoại hoặc support tier có thể đã thay đổi. Cần xác minh định kỳ.

**Không có hypercare exit criteria.** Hỗ trợ chuyển tiếp kéo dài vô hạn. Cần duration, owner và decision.

**Không giữ evidence bàn giao.** Không biết ai đã thực hành hoặc gap nào còn mở. Cần access/test record và acceptance decision.

## Kết luận

Hướng dẫn người nhận cần giúp họ thực hiện công việc thật: hiểu service, truy cập đúng công cụ, đọc dashboard, nhận và triage alert, thực hiện thao tác thường nhật, xử lý tình huống điển hình, giao tiếp và escalation đúng lúc. Mỗi thao tác phải có precondition, role, expected result, stop condition và cách xác minh để người nhận biết khi nào có thể tiếp tục hoặc cần gọi specialist.

Bàn giao đáng tin cậy kết hợp handover package, walkthrough, thực hành có giám sát, access validation, shift handover và acceptance decision. Khi người nhận chứng minh được năng lực trong phạm vi được giao, open gaps có owner và hypercare có exit criteria, ORR mới có cơ sở xác nhận trách nhiệm vận hành đã được chuyển giao an toàn.

