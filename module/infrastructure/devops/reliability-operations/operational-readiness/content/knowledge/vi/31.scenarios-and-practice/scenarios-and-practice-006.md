# Đánh giá chuyển hệ thống sang hạ tầng hoặc nhà cung cấp mới

Chuyển một hệ thống sang hạ tầng mới hoặc nhà cung cấp mới có thể cải thiện chi phí, hiệu năng, khả năng mở rộng, độ tin cậy hoặc mức độ phù hợp với chiến lược công nghệ. Tuy nhiên, thay đổi nền tảng cũng có thể làm thay đổi network path, identity, quyền truy cập, data residency, quota, failure domain, cơ chế backup, cách giám sát và quy trình hỗ trợ. Một workload chạy tốt trên hạ tầng cũ chưa chắc hoạt động tương đương trên nền tảng đích; một bản sao dữ liệu hoàn tất chưa chứng minh ứng dụng có thể chuyển traffic và phục hồi an toàn.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Đánh giá migration cần dùng cùng nguyên tắc: xác định tiêu chí chấp nhận, hiểu rủi ro và dependency, kiểm chứng target environment, chứng minh data integrity và recovery, chuẩn bị cutover/rollback, rồi bàn giao rõ ràng cho đội vận hành.

Bài học này trình bày cách đánh giá việc chuyển hệ thống sang hạ tầng hoặc nhà cung cấp mới theo góc nhìn readiness. Nội dung bao gồm mục tiêu và phạm vi migration, discovery hệ thống, phân tích dependency, lựa chọn chiến lược chuyển đổi, đánh giá target architecture, security/network/IAM, dữ liệu, capacity, SLI/SLO, observability, vendor support, kiểm thử và rehearsal, cutover, rollback, go/no-go, hypercare và bằng chứng cần có trong Operational Readiness Review (ORR).

## 1. Mục tiêu và nguyên tắc của migration readiness

Migration readiness là quá trình chứng minh hệ thống có thể hoạt động trên nền tảng đích, đáp ứng yêu cầu nghiệp vụ và vận hành, đồng thời có phương án kiểm soát tác động trong suốt quá trình chuyển đổi.

Một quyết định migration cần trả lời:

- Vì sao phải chuyển và kết quả mong đợi là gì?
- Những workload, dữ liệu, interface và consumer nào nằm trong phạm vi?
- Nền tảng đích có đáp ứng security, compliance, capacity và resilience không?
- Những dependency nào thay đổi hoặc có thể bị ảnh hưởng?
- Dữ liệu được đồng bộ, xác minh và chuyển quyền ghi như thế nào?
- Cutover có downtime hoặc consistency window nào?
- Điều kiện nào cho phép tiếp tục, tạm dừng hoặc rollback?
- Ai chịu trách nhiệm trong migration window và sau bàn giao?
- Bằng chứng nào chứng minh migration thành công?

### Nguyên tắc

- **Business outcome trước:** xác định lợi ích và yêu cầu nghiệp vụ cần giữ nguyên.
- **Inventory trước khi di chuyển:** không chuyển một hệ thống khi chưa hiểu workload, data flow và consumer quan trọng.
- **Tương đương có bằng chứng:** target cần được kiểm tra theo workload và failure mode thực tế.
- **Data integrity là gate:** không đánh đổi tính đúng đắn dữ liệu để giữ lịch cutover.
- **Security xuyên suốt:** identity, secret, encryption, network boundary và audit phải được kiểm chứng trên target.
- **Rollback có giới hạn rõ:** xác định thời điểm còn có thể quay lại và dữ liệu nào đã phát sinh trên hệ thống mới.
- **Operations tham gia từ sớm:** đội nhận vận hành cần được đào tạo, cấp quyền và diễn tập.
- **Quyết định theo gate:** chỉ chuyển bước khi điều kiện đã được định nghĩa và bằng chứng đạt.

### Migration không chỉ là sao chép máy chủ

Việc chuyển workload có thể làm thay đổi nhiều lớp:

- Compute, container, orchestration và runtime.
- Storage, database, backup và replication.
- Network, DNS, load balancer, firewall và private connectivity.
- IAM, workload identity, key, secret và certificate.
- Observability agent, log pipeline, metric và trace.
- CI/CD, artifact registry, deployment và rollback.
- Vendor API, managed service, quota và support.
- Data residency, retention, audit và compliance.
- On-call, incident process, maintenance và cost ownership.

Vì vậy, migration cần được xem là thay đổi dịch vụ có tác động liên miền và phải qua readiness review.

## 2. Xác định business case, scope và tiêu chí thành công

Trước khi thiết kế phương án kỹ thuật, xác định lý do chuyển và điều kiện được xem là thành công. Điều này giúp tránh một migration hoàn tất về mặt hạ tầng nhưng không đạt mục tiêu kinh doanh.

### Business drivers

Các lý do phổ biến:

- Datacenter hoặc nền tảng cũ sắp hết vòng đời.
- Cần tăng capacity, region coverage hoặc elasticity.
- Cần cải thiện availability, disaster recovery hoặc latency.
- Giảm chi phí vận hành hoặc tối ưu mô hình tính phí.
- Chuẩn hóa nền tảng, công cụ và quy trình.
- Đáp ứng yêu cầu security, compliance hoặc data residency.
- Thay nhà cung cấp do thay đổi hợp đồng, support hoặc chiến lược.
- Hợp nhất nhiều môi trường hoặc giảm phụ thuộc công nghệ.

Ghi cả lợi ích dự kiến và chi phí chuyển đổi, chi phí coexistence, egress, license, support, training và vận hành song song.

### Xác định scope

Ghi rõ:

- Service, application, component và environment.
- Database, object store, file system và message broker.
- Batch job, scheduler, webhook và integration.
- Region, account, subscription, project hoặc tenant.
- Consumer nội bộ và đối tác bên ngoài.
- Data classification và retention.
- Tooling, pipeline và operational procedure.
- Thành phần không di chuyển trong đợt này.

Out-of-scope phải có lý do, owner và tác động tới dependency. Không bỏ một thành phần khỏi scope nếu nó vẫn nằm trên critical path.

### Tiêu chí thành công

Chuyển mục tiêu thành acceptance criteria có thể đo:

- Business transaction hoàn tất và dữ liệu nhất quán.
- SLI/SLO đạt mục tiêu trong observation window.
- Latency, throughput và capacity đáp ứng workload dự kiến.
- Security control và access boundary đạt yêu cầu.
- Backup/restore và RTO/RPO được xác minh.
- Alert, dashboard, runbook và on-call hoạt động.
- Consumer và integration kết nối đúng.
- Cost, quota và support model nằm trong giới hạn đã duyệt.
- Ownership và tài liệu đã được bàn giao.

### Baseline trước migration

Thu thập số liệu trên hệ thống hiện tại:

- Traffic theo giờ/ngày/mùa vụ.
- Request rate, concurrency và payload distribution.
- Latency percentile, error rate và business completion.
- CPU, memory, storage, network và database utilization.
- Queue arrival/completion, backlog và processing age.
- Availability, incident history và maintenance window.
- Backup success, restore duration và recovery outcome.
- Vendor quota, license, egress và support response.

Baseline giúp so sánh trước/sau và phát hiện regression. Nếu số liệu cũ thiếu hoặc không tin cậy, ghi đây là evidence gap và bổ sung measurement trước khi đặt target.

## 3. Khám phá hệ thống và lập inventory

Discovery xác định chính xác thứ gì đang chạy, nó phụ thuộc vào đâu và ai chịu trách nhiệm. Inventory không đầy đủ là một trong những nguyên nhân phổ biến khiến migration bỏ sót job, credential, consumer hoặc data flow.

### Workload inventory

Với mỗi workload, ghi:

- Tên, mục đích và service owner.
- Runtime, version, operating system và architecture.
- Compute, memory, storage và network requirement.
- Scaling behavior và resource limit.
- Start/stop order và health check.
- Deployment method và artifact source.
- Configuration, secret và certificate dependency.
- Criticality tier và support hours.

### Data inventory

- Database, schema, table, index và extension.
- Object/file storage, size và object count.
- Message/topic/queue, retention và ordering.
- Cache và dữ liệu có thể tái tạo.
- Data classification, encryption và residency.
- Data owner, source of truth và consumer.
- Growth rate, retention, deletion và legal hold.
- RPO/RTO và backup scope.

### Integration inventory

- API, event, webhook và file transfer.
- DNS name, IP allowlist và certificate.
- Service account, workload identity và OAuth client.
- Vendor endpoint, quota và contract.
- Batch schedule, cron, scheduler và external trigger.
- Monitoring/exporter, log sink và notification channel.
- Identity provider, KMS/HSM, email/SMS và payment integration.

### Dependency graph

Phân loại dependency:

- Runtime dependency: cần để service khởi động hoặc xử lý request.
- Data dependency: database, broker, cache, storage.
- Identity/security dependency: IdP, KMS, secret manager, certificate authority.
- Network dependency: DNS, routing, firewall, proxy, VPN/private link.
- Operational dependency: monitoring, logging, paging, backup, CI/CD.
- Business dependency: consumer, partner, downstream workflow.
- Vendor dependency: managed service, support, license và quota.

Với mỗi dependency, ghi owner, criticality, direction, protocol, authentication, timeout, retry, data exchanged, SLA/SLO và failure behavior.

### Tìm dependency ẩn

Không chỉ dựa vào sơ đồ kiến trúc cũ. Kết hợp:

- Runtime connection/flow telemetry.
- DNS query và network flow log.
- IAM role/policy và secret reference.
- Scheduler/job inventory.
- Code/config scan.
- Database connection và replication topology.
- Consumer registry và API gateway log.
- Incident/postmortem và operator interview.

Dependency chỉ xuất hiện theo tháng, cuối quý hoặc trong DR exercise có thể không thấy trong một cửa sổ ngắn. Hỏi các owner nghiệp vụ về batch, report, reconciliation và quy trình thủ công.

### Kiểm tra inventory completeness

Mỗi thành phần cần owner xác nhận. Ghi ngày discovery, nguồn, confidence và các khoảng trống. Không đánh dấu inventory hoàn chỉnh chỉ vì mọi VM hoặc container đã được liệt kê.

## 4. Đánh giá chiến lược migration

Chọn chiến lược dựa trên mức thay đổi, rủi ro, khả năng kiểm thử, downtime và năng lực đội ngũ. Không có một chiến lược phù hợp cho mọi workload.

### Các chiến lược phổ biến

| Chiến lược | Mô tả | Điểm cần đánh giá |
|---|---|---|
| Rehost | Chuyển workload gần như nguyên trạng sang compute mới | OS/runtime compatibility, network, storage, licensing và operational tooling |
| Replatform | Thay một số thành phần nền tảng, giữ phần lớn application behavior | Managed service compatibility, configuration và failure behavior |
| Refactor | Thay đổi code/architecture để phù hợp nền tảng mới | Scope lớn, regression, rollout và ownership |
| Replace | Thay bằng sản phẩm hoặc service khác | Data migration, process change, integration và vendor exit |
| Repurchase/SaaS adoption | Chuyển chức năng sang SaaS | Identity, data residency, API, export/exit và support |
| Retain | Giữ một số workload ở nền tảng cũ | Connectivity, shared operations, lifecycle và residual dependency |
| Retire | Ngừng thành phần không còn cần | Consumer discovery, archive, retention và decommission approval |

### Big bang và phased migration

- Big bang chuyển toàn bộ trong một cửa sổ. Cần cutover rehearsal sâu, downtime được chấp nhận, rollback khả thi và dependency đồng bộ.
- Phased migration chia theo service, tenant, region hoặc capability. Cần quản lý coexistence, routing, data synchronization và compatibility giữa hai phía.

### Parallel run

Chạy song song giúp so sánh output hoặc giữ khả năng quay lại, nhưng cần kiểm soát:

- Side effect có được phát sinh hai lần không?
- Hệ thống nào là source of truth?
- Hai phía có cùng nhận write không?
- Data divergence được phát hiện và reconcile thế nào?
- Chi phí và capacity của chạy song song?
- Điều kiện kết thúc parallel run?

Không cho hai hệ thống cùng ghi một dữ liệu nghiệp vụ nếu chưa có thiết kế consistency và conflict resolution rõ.

### Chọn chiến lược bằng risk assessment

Đánh giá:

- Criticality và blast radius.
- Data volume và consistency requirement.
- Downtime tolerance.
- Khả năng đồng bộ liên tục.
- Compatibility giữa phiên bản cũ/mới.
- Reversibility sau khi có write mới.
- Vendor limitation và migration tooling.
- Năng lực team và thời gian rehearsal.

Ghi rationale, phương án bị loại và residual risk.

## 5. Đánh giá target architecture và landing zone

Target environment cần sẵn sàng trước khi di chuyển workload. Landing zone là nền tảng tài khoản, network, identity, security, logging, policy và guardrail để workload được triển khai nhất quán.

### Compute và runtime

- Runtime/OS/container version được hỗ trợ.
- CPU, memory, GPU hoặc accelerator phù hợp.
- Resource request/limit và scheduling policy.
- Autoscaling, placement và availability zone.
- Health probe, restart và graceful shutdown.
- Kernel, filesystem và runtime dependency.
- License và support lifecycle.

### Storage và database

- Storage class, IOPS, throughput và latency.
- Encryption at rest và key ownership.
- Snapshot, backup, retention và restore.
- Database version, extension, collation và feature compatibility.
- Replication, failover và consistency.
- File permission, path semantics và shared storage behavior.
- Capacity growth và quota.

### Network và connectivity

- IP plan, subnet, route và address overlap.
- DNS resolution, TTL và record ownership.
- Firewall/security group/network policy.
- Load balancer, ingress/egress và proxy.
- Private connectivity, VPN, peering hoặc dedicated link.
- TLS, certificate chain và mutual TLS.
- NAT, source IP allowlist và outbound identity.
- Latency, bandwidth, packet loss và MTU.
- Network segmentation và trust boundary.

### Identity và access

- Workforce identity và workload identity.
- Federation, SSO và role mapping.
- Least privilege và separation of duties.
- Service account và machine credential.
- Secret manager, KMS/HSM và key rotation.
- Break-glass, JIT access và audit.
- Access review và deprovisioning.

### Governance và policy

- Account/subscription/project structure.
- Resource naming và tagging.
- Policy as code và guardrail.
- Budget, quota và cost allocation.
- Audit log và retention.
- Region restriction và data residency.
- Vulnerability/patch management.
- Backup policy và disaster recovery.

### Landing zone acceptance

Không chỉ xác nhận tài nguyên đã tạo. Chạy test kết nối, identity, policy denial, logging, alert, backup và deployment. Bằng chứng cần chỉ rõ target account/project, region, version và người review.

## 6. Đánh giá tương thích ứng dụng và nền tảng

Ứng dụng có thể phụ thuộc vào behavior đặc thù của hạ tầng cũ. Kiểm tra compatibility trước khi copy workload.

### Runtime và operating system

- OS family/version và package dependency.
- Kernel feature, syscall và filesystem semantics.
- Locale, timezone và character encoding.
- Time synchronization và certificate trust store.
- Process model, signal handling và shutdown behavior.
- Runtime/library version và native extension.

### Container/orchestration

- Image architecture và base image.
- Container privilege, capability và seccomp.
- Volume mount, storage driver và permission.
- Ingress/service discovery và DNS.
- Resource request/limit, scheduling và disruption budget.
- Secret/config injection.
- Liveness/readiness/startup probe.
- Autoscaling signal và rollout behavior.

### Database compatibility

- Engine/version/extension và SQL behavior.
- Collation, timezone, precision và encoding.
- Transaction isolation và lock behavior.
- Index, query plan và execution statistics.
- Stored procedure, trigger và sequence.
- CDC/replication support.
- Backup format và restore compatibility.

### Managed service differences

Khi chuyển sang managed database, queue hoặc object storage, xác minh:

- API/feature parity và unsupported feature.
- Quota, connection cap và throttling.
- Maintenance window và automatic upgrade.
- Failover behavior và endpoint change.
- Backup ownership, retention và restore process.
- Encryption key, access policy và audit.
- Support boundary giữa provider và team.

### Compatibility matrix

Tạo ma trận giữa workload, target service, test và kết quả. Mỗi incompatibility cần owner, mitigation và quyết định: sửa trước migration, chấp nhận có điều kiện, thay thiết kế hoặc loại khỏi scope.

## 7. Security, privacy và compliance trong migration

Di chuyển dữ liệu và workload có thể tạo thêm bản sao, đường truyền và quyền tạm thời. Security phải được xem xét từ discovery đến decommission hệ thống cũ.

### Data classification và residency

- Phân loại dữ liệu và owner.
- Region/location được phép lưu trữ.
- Cross-border transfer requirement.
- Encryption in transit/at rest.
- Key management và separation.
- Retention, deletion và legal hold.
- Data masking/synthetic data cho test.
- Audit trail và access to evidence.

### IAM và credential migration

- Mapping principal/role cũ sang identity mới.
- Loại bỏ quyền rộng hoặc role không còn dùng.
- Chuyển service account sang workload identity khi phù hợp.
- Rotation secret, API key, certificate và token.
- Không copy credential cũ sang target mà không review.
- Test positive và negative authorization.
- Kiểm tra break-glass và audit event.
- Thu hồi quyền migration tạm sau khi hoàn tất.

### Network và security boundary

- Xác minh ingress/egress path.
- Cập nhật allowlist và firewall theo least privilege.
- Kiểm tra TLS/mTLS và certificate trust.
- Xác định data path giữa source và target.
- Kiểm tra private connectivity và routing.
- Bảo đảm log không lộ secret hoặc payload nhạy cảm.

### Security validation

Thực hiện threat model/change impact review, vulnerability scan, configuration assessment, access review và test các control trọng yếu. Kết quả cần gắn với target version và configuration. Không dùng chứng chỉ hoặc audit report chung của provider làm bằng chứng rằng tenant/account của tổ chức đã cấu hình đúng.

### Security gate

Các vấn đề như data residency sai, quyền đặc quyền không kiểm soát, secret lộ hoặc thiếu audit cho thao tác critical có thể là hard gate theo policy. Xác định trước ai có quyền dừng migration và trường hợp nào không được risk acceptance thông thường miễn trừ.

## 8. Lập kế hoạch di chuyển dữ liệu

Dữ liệu thường là phần khó đảo ngược nhất của migration. Kế hoạch cần bảo đảm completeness, consistency, integrity, confidentiality và khả năng phục hồi.

### Chọn phương pháp

- Offline export/import: đơn giản hơn nhưng cần downtime đủ dài.
- Snapshot/restore: phù hợp khi nền tảng và định dạng tương thích.
- Bulk copy plus delta sync: copy phần lớn trước, sau đó đồng bộ thay đổi.
- Continuous replication/CDC: giảm downtime nhưng cần quản lý lag và consistency.
- Application-level migration: chuyển qua API hoặc logic nghiệp vụ.
- Dual-write: chỉ dùng khi có thiết kế idempotency, ordering, conflict resolution và reconciliation được kiểm chứng.

### Data migration plan

Ghi:

- Dataset, source/target và owner.
- Volume, row/object count và growth.
- Schema mapping và transformation.
- Encryption và transfer path.
- Copy order và dependency.
- Throughput estimate và duration.
- Replication/CDC lag threshold.
- Validation query và checksum.
- Cutover freeze/write fencing.
- Reconciliation và exception handling.
- Retention/deletion của bản sao tạm.

### Kiểm tra tính toàn vẹn

Không chỉ so sánh tổng dung lượng. Tùy loại dữ liệu, kiểm tra:

- Record/object count.
- Checksum/hash theo partition hoặc object.
- Primary key và uniqueness.
- Referential integrity.
- Aggregate theo business dimension.
- Sample record và boundary case.
- Transaction state và sequence.
- Event ordering, duplicate và missing message.
- Timestamp/timezone và precision.

### Consistency và replication lag

Đặt ngưỡng lag có thể chấp nhận, cách đo và điều kiện dừng. Trước cutover, cần chứng minh delta đã được áp dụng tới watermark cần thiết và write path cũ đã được kiểm soát.

### Data rollback

Sau khi hệ thống mới nhận write, quay về nguồn cũ có thể làm mất dữ liệu mới hoặc tạo split-brain. Xác định:

- Thời điểm source cũ bị fence.
- Cách đồng bộ write phát sinh sau cutover.
- Hệ thống nào authoritative trong từng phase.
- Cách reconcile khi rollback.
- Thời điểm rollback không còn an toàn.

Không tuyên bố rollback data khả thi nếu chưa có phương pháp giữ hoặc chuyển ngược các write mới.

## 9. Network, DNS và traffic transition

Cutover traffic cần phối hợp ứng dụng, network, identity và consumer. Một thay đổi DNS đơn lẻ không đảm bảo mọi client chuyển ngay hoặc kết nối cũ kết thúc đúng thời điểm.

### Chuẩn bị network

- Xác minh route source-target.
- Test bandwidth, latency, packet loss và MTU.
- Xác minh firewall, allowlist và security group.
- Kiểm tra DNS resolver và cache behavior.
- Kiểm tra load balancer health và connection draining.
- Xác minh TLS certificate và trust chain.
- Đo egress cost và giới hạn kết nối.

### DNS và endpoint change

Trước khi đổi:

- Xác định record owner và TTL.
- Giảm TTL đủ sớm nếu cần và được phép.
- Kiểm tra client có cache DNS riêng không.
- Xác định connection pool và long-lived connection.
- Chuẩn bị endpoint cũ/mới và cách quan sát traffic.
- Xác định rollback DNS và thời gian propagation.

DNS rollback không lập tức chuyển mọi client về endpoint cũ. Connection đang mở, cache và resolver có thể tiếp tục dùng địa chỉ trước đó.

### Traffic shifting

Có thể dùng:

- Load balancer weight.
- API gateway routing.
- DNS weighted record.
- Service mesh traffic policy.
- Tenant/capability routing.
- Feature flag hoặc application configuration.

Chọn cách có telemetry để xác nhận traffic thực sự đi đâu. Ghi tỷ lệ và điều kiện tăng từng bước.

### Consumer và external integration

Thông báo và kiểm tra consumer:

- API client và partner.
- Webhook destination.
- Scheduled/batch job.
- Message producer/consumer.
- Reporting/export.
- Monitoring probe và support integration.

Không đóng hệ thống cũ khi vẫn còn consumer gửi request hoặc job chạy theo lịch mà chưa được chuyển.

## 10. Đánh giá capacity, performance và cost trên target

Nền tảng mới có thể có CPU nhanh hơn nhưng storage latency cao hơn, network khác hoặc quota thấp hơn. Cần đo end-to-end trên workload đại diện.

### Capacity assessment

- Peak/burst request và concurrency.
- CPU/memory/storage/network headroom.
- Database IOPS, connection và storage growth.
- Queue throughput và consumer concurrency.
- Autoscaling lag, quota và max limit.
- Capacity khi mất node/zone/region.
- Shared resource contention và noisy neighbor.
- Vendor rate limit và connection cap.

### Performance validation

Chạy:

- Baseline test để so sánh source và target.
- Load test theo average/peak profile.
- Stress test để tìm saturation point.
- Burst test để kiểm tra scaling response.
- Soak test để phát hiện leak hoặc degradation dài hạn.
- Dependency latency/failure test.
- Batch window và data processing test.

Giữ cùng workload, data shape và measurement method khi so sánh. Nếu target có topology khác, ghi khác biệt và giải thích kết quả.

### Cost và operational economics

Đánh giá:

- Compute, storage, network egress và managed service charge.
- License, support tier và premium feature.
- Backup, replication và DR cost.
- Observability ingestion/retention.
- Data transfer và migration tool.
- Coexistence/parallel run.
- Minimum commitment, reservation và exit fee.
- Cost tăng theo traffic hoặc data growth.

Định nghĩa owner, tagging, budget alert và cost review cadence. Không đánh giá cost chỉ theo giá compute đơn vị.

### Capacity gate

Target phải có headroom cho peak, failover và growth theo risk appetite. Nếu chỉ đạt trong điều kiện không có lỗi hoặc không có burst, cần ghi rõ giới hạn và quyết định scope.

## 11. SLI/SLO và observability trên hạ tầng mới

Không giả định dashboard và alert cũ tự hoạt động sau migration. Agent, exporter, label, log route, trace context và alert destination có thể thay đổi.

### SLI/SLO continuity

Đảm bảo định nghĩa vẫn phản ánh business journey:

- Availability theo transaction hoặc request phù hợp.
- Latency theo operation và dependency.
- Error rate và timeout.
- Freshness/completion cho async processing.
- Data correctness và reconciliation.
- Measurement window, denominator và exclusions.

Nếu thay đổi instrumentation, chạy song song hoặc so sánh metric trước/sau để phát hiện sai lệch do cách đo.

### Monitoring coverage

- Host/container/platform health.
- Application metric và business metric.
- Database, broker, storage và network.
- Vendor status/quota/throttling.
- Backup/replication/restore.
- IAM, certificate và secret expiry.
- Deployment, config drift và audit event.
- Telemetry pipeline health.

### Alert readiness

- Alert rule được chuyển và kiểm thử.
- Severity, owner và routing đúng.
- Primary/secondary on-call nhận page.
- Runbook link đúng target environment.
- Threshold phù hợp với metric mới.
- Missing telemetry và silent failure được phát hiện.
- Noise và false negative được review.

### Dashboard so sánh source-target

Trong giai đoạn coexistence, dashboard nên cho thấy:

- Traffic phân bổ giữa hai nền tảng.
- Error/latency theo source và target.
- Data replication lag.
- Business transaction completion.
- Capacity/quota và cost.
- Incident/alert theo environment.

Dashboard phải tránh trộn metric hai phía nếu cách tính hoặc label khác nhau.

## 12. Backup, restore, disaster recovery và resilience

Provider mới có thể cung cấp dịch vụ backup managed, nhưng trách nhiệm cấu hình, retention, key, restore và kiểm chứng có thể vẫn thuộc khách hàng.

### Xác định shared responsibility

Ghi rõ provider chịu trách nhiệm phần nào và customer chịu trách nhiệm phần nào:

- Physical infrastructure và underlying availability.
- Managed control plane.
- Application/data backup.
- Encryption key và access.
- Configuration backup.
- Restore execution và data validation.
- Region failover và business continuity.
- Audit và incident notification.

Không suy ra backup/DR đã sẵn sàng chỉ vì dịch vụ đích có nút snapshot.

### Recovery acceptance

Kiểm chứng:

- Backup coverage và schedule.
- Retention/immutability.
- Restore permissions và key availability.
- Restore duration và data integrity.
- RTO/RPO theo mục tiêu đã duyệt.
- Replication lag và failover behavior.
- Failback và reconciliation.
- Recovery runbook, owner và escalation.

### Failure-domain review

Xác định dependency chung giữa compute, storage, identity, DNS, KMS, control plane và network. Hai region có thể vẫn phụ thuộc cùng identity provider hoặc key service, tạo common-mode failure.

### Exercise

Thực hiện restore/failover rehearsal trên môi trường phù hợp, có approval và blast-radius control. Lưu thời gian, trạng thái, data validation, lỗi và action. Một provider SLA không thay thế exercise của workload cụ thể.

## 13. Đánh giá vendor và mô hình hỗ trợ

Chuyển provider làm thay đổi cả hợp đồng và cách nhận hỗ trợ. Đội vận hành cần biết khi nào liên hệ provider, thông tin nào phải cung cấp và giới hạn hỗ trợ là gì.

### Vendor due diligence

- Service availability và SLA.
- Support tier, coverage hours và response target.
- Severity definition và escalation.
- Maintenance notice và deprecation policy.
- Quota, rate limit và capacity request.
- Data location, processing và subprocessor.
- Security certification và audit report.
- Incident notification và communication.
- Backup/DR commitment và limitation.
- Contract term, renewal, exit và data export.

### Support readiness

- Tạo support account và xác minh quyền.
- Xác định authorized contact.
- Kiểm tra quy trình mở case và severity escalation.
- Xác minh provider status page và notification.
- Lập danh sách thông tin cần gửi khi incident.
- Xác định trách nhiệm giữa service team, platform team và vendor.

### Exit strategy

Ngay cả khi đang chuyển sang provider mới, cần hiểu khả năng rời provider đó trong tương lai:

- Data export format và throughput.
- Proprietary API/feature dependency.
- Contract lock-in và exit fee.
- Key ownership và data deletion.
- Migration tooling và portability.
- Support trong giai đoạn exit.

Không đánh giá migration thành công nếu tổ chức mất khả năng truy cập hoặc xuất dữ liệu cần thiết.

## 14. Kiểm thử và rehearsal trước cutover

Rehearsal giúp xác minh kế hoạch trên một trình tự có thể lặp lại và đo thời gian thực tế. Một runbook chỉ được review trên giấy chưa chứng minh operator có thể thực hiện trong migration window.

### Test strategy

- Component compatibility test.
- Integration/contract test.
- Data migration and reconciliation test.
- Performance/capacity test.
- Security/access test.
- Network/DNS/connectivity test.
- Backup/restore/failover test.
- Monitoring/alert/paging test.
- Cutover and rollback rehearsal.
- Business acceptance/UAT.

### Rehearsal có kiểm soát

Chuẩn bị:

- Môi trường và dataset đại diện.
- Version/config giống target.
- Người thực hiện, reviewer và decision authority.
- Start/stop condition.
- Timing và dependency.
- Evidence capture.
- Cleanup và reset.

Ghi thời gian từng bước, chỗ cần thao tác thủ công, quyền thiếu, lỗi script, dữ liệu lệch và thời gian xác minh sau cutover.

### Diễn tập failure

Tùy rủi ro, kiểm tra:

- Transfer bị gián đoạn.
- Replication lag vượt ngưỡng.
- Target không đủ capacity.
- DNS chưa cập nhật hết.
- Credential/certificate lỗi.
- Vendor throttling hoặc service degradation.
- Data validation fail.
- Rollback không hoàn tất.

Không thực hiện fault injection trên production hoặc hệ thống dùng chung nếu chưa có approval và kiểm soát blast radius.

### Entry criteria cho cutover

- Inventory và dependency được xác nhận.
- Target environment và security gate đạt.
- Data migration rehearsal thành công.
- Business journey và integration test pass.
- Capacity/performance đạt mục tiêu.
- Monitoring, alert và on-call hoạt động.
- Restore/rollback plan được review và rehearsal phù hợp.
- Vendor/support và owner sẵn sàng.
- Open risk được xử lý hoặc chấp nhận hợp lệ.

## 15. Lập cutover plan

Cutover plan là trình tự chuyển traffic, data authority và trách nhiệm từ source sang target. Kế hoạch cần có người chỉ huy, checkpoint, stop condition và bằng chứng cho từng bước.

### Cutover roles

- Migration lead: điều phối tổng thể và timeline.
- Service owner: chịu trách nhiệm business outcome.
- Technical leads: application, database, network, platform và security.
- Data lead: replication, freeze, final sync và validation.
- Operations/SRE: monitoring, incident và rollback.
- Business validator: xác nhận giao dịch và nghiệp vụ.
- Vendor contact: hỗ trợ provider khi cần.
- Decision authority: quyết định continue, hold hoặc rollback.

### Cutover timeline

Chia thành các phase:

1. Readiness confirmation và go/no-go.
2. Change freeze hoặc giới hạn thay đổi.
3. Pre-cutover health check.
4. Backup/snapshot và xác nhận recovery point.
5. Đồng bộ delta cuối và kiểm tra lag.
6. Fence write path hoặc chuyển quyền ghi.
7. Chuyển endpoint/traffic theo kế hoạch.
8. Smoke test và business validation.
9. Theo dõi SLI/SLO và data consistency.
10. Quyết định mở rộng, giữ nguyên hoặc rollback.
11. Handover và bắt đầu hypercare.

### Checkpoint

Mỗi checkpoint có:

- Expected state.
- Evidence cần thu.
- Owner xác nhận.
- Time budget.
- Continue criteria.
- Stop condition.
- Decision authority.

### Communication

Thông báo trước cho customer, support, internal consumer, vendor và on-call. Chuẩn bị status update, incident channel và người phát ngôn. Ghi rõ thời gian dự kiến, tác động, hành động người dùng cần làm và kênh hỗ trợ.

## 16. Thiết kế rollback và contingency

Rollback là một phương án kỹ thuật và nghiệp vụ có điều kiện. Không chỉ ghi “đổi DNS về hệ thống cũ”.

### Rollback triggers

- Business transaction fail vượt ngưỡng.
- Data integrity hoặc reconciliation không đạt.
- SLI/SLO vượt stop threshold.
- Security/access control không hoạt động.
- Target capacity hoặc dependency không đáp ứng.
- Critical alert hoặc telemetry không hoạt động.
- Cutover vượt time budget đã duyệt.
- Một prerequisite bắt buộc không hoàn tất.

### Rollback procedure

Ghi:

- Người có quyền ra lệnh.
- Thời điểm và điều kiện kích hoạt.
- Dừng write/traffic như thế nào.
- Chuyển endpoint/routing ra sao.
- Xử lý transaction đang chạy.
- Đồng bộ hoặc reconcile dữ liệu mới.
- Khôi phục credential/config nếu cần.
- Kiểm tra health và business journey trên source.
- Thông báo stakeholder.
- Bằng chứng xác nhận rollback hoàn tất.

### Rollback boundary

Xác định thời điểm không thể quay lại an toàn, ví dụ:

- Schema mới không tương thích source.
- Target đã nhận write không thể replicate ngược.
- Consumer đã phát side effect bên ngoài.
- Source đã bị decommission hoặc license hết hiệu lực.
- DNS/client cache hoặc external integration chưa thể khôi phục nhanh.

Khi rollback không còn khả thi, cần contingency khác: forward fix, failover, restore, reconciliation hoặc degraded mode. Nêu rõ điều kiện chuyển từ rollback sang contingency.

### Rehearse rollback

Chạy thử các bước và đo thời gian. Kiểm tra quyền, endpoint, script, data reconciliation và người có thể ra quyết định. Nếu chưa thể rehearsal đầy đủ, ghi limitation và residual risk.

## 17. Handover và readiness của đội vận hành

Đội vận hành phải hiểu target platform và cách hỗ trợ workload sau khi migration. Việc này cần hoàn thành trước khi nhóm migration rút khỏi hypercare.

### Handover package

- Service profile và architecture/dependency map mới.
- Inventory source/target và owner.
- Network, identity, access và secret reference.
- Deployment/configuration procedure.
- SLI/SLO, dashboard và alert inventory.
- Runbook, incident, rollback và recovery.
- Backup/restore và DR responsibility.
- Vendor contract/support/escalation.
- Capacity/quota/cost model.
- Known issue, residual risk và open action.
- Change history và evidence repository.

### Access readiness

- Primary/secondary on-call có quyền cần thiết.
- Break-glass/JIT đã được test.
- Vendor support account và entitlement hoạt động.
- Quyền migration tạm có expiry.
- Credential cũ được thu hồi theo kế hoạch.
- Audit log có thể truy xuất.

### Knowledge transfer

Thực hiện:

- Architecture walkthrough.
- Dashboard/alert walkthrough.
- Incident scenario tabletop.
- Runbook exercise.
- Restore/rollback walkthrough.
- Shadow và reverse-shadow khi phù hợp.

Người nhận cần tự thực hiện một số tác vụ quan trọng để xác nhận năng lực, không chỉ tham dự buổi trình bày.

### Acceptance của operations

Ghi người nhận, scope, ngày hiệu lực, tài liệu, quyền, known issue và điều kiện còn mở. Nếu operations chưa thể nhận trách nhiệm vì thiếu access hoặc runbook, ghi finding và quyết định tương ứng.

## 18. Go/no-go và các gate của migration

Go/no-go phải dựa trên gate đã thống nhất trước và evidence tại thời điểm quyết định.

### Gate tham khảo

| Gate | Điều kiện cần chứng minh |
|---|---|
| Scope/discovery | Workload, consumer, data và dependency inventory được owner xác nhận |
| Target platform | Landing zone, network, identity, policy và resource sẵn sàng |
| Security/compliance | Data residency, access, encryption, audit và control bắt buộc đạt |
| Data | Copy/replication, integrity, consistency và recovery point đạt |
| Application | Compatibility, integration và business journey pass |
| Capacity/performance | Peak/burst, headroom, quota và latency đạt mục tiêu |
| Observability | Dashboard, alert, paging, log/trace và telemetry health hoạt động |
| Recovery | Backup/restore, rollback/contingency và RTO/RPO có evidence |
| Operations/vendor | Owner, on-call, runbook, support và escalation sẵn sàng |
| Change/cutover | Timeline, roles, communication, checkpoint và decision authority rõ |

### Go

Chỉ Go khi:

- Mandatory gate đạt.
- Data validation đạt.
- Không có critical defect chưa xử lý hoặc risk acceptance hợp lệ.
- Target có capacity và resilience phù hợp.
- Monitoring và incident response hoạt động.
- Cutover/rollback/contingency đã được review và rehearsal phù hợp.
- Operations và vendor support sẵn sàng.
- Evidence truy xuất được và đúng release/config.

### No-go

Ví dụ:

- Inventory thiếu dependency critical.
- Security/data residency chưa được xác nhận.
- Data mismatch hoặc replication lag vượt ngưỡng.
- Business journey hoặc integration thất bại.
- Target không đủ capacity.
- Backup/restore hoặc rollback không khả thi.
- Không có on-call/owner hoặc vendor escalation.
- Evidence thiết yếu thiếu hoặc không đúng scope.

### Conditional Go

Chỉ dùng nếu policy cho phép và rủi ro có thể giới hạn:

- Canary hoặc một nhóm tenant/region nhỏ.
- Feature/capability rủi ro cao bị disable.
- Enhanced monitoring và dedicated on-call.
- Traffic cap và quota guardrail.
- Stop/rollback trigger đo được.
- Action có owner và deadline.

Không dùng Conditional Go để bỏ qua hard gate về bảo mật, dữ liệu hoặc nghĩa vụ bắt buộc.

## 19. Hypercare và stabilization sau migration

Sau cutover, cần một khoảng thời gian hỗ trợ tăng cường để phát hiện regression, xử lý vấn đề và xác nhận target vận hành ổn định.

### Hypercare plan

Xác định:

- Thời gian và phạm vi.
- Migration team, service owner và operations lead.
- Primary/secondary on-call và vendor contact.
- Dashboard, alert và business validation.
- Review cadence và communication channel.
- Incident severity và escalation.
- Exit criteria và quyền kéo dài.

### Theo dõi

- Business transaction success và data reconciliation.
- SLI/SLO, latency, error và availability.
- CPU/memory/storage/network và quota.
- Queue backlog và downstream freshness.
- Dependency/vendor health.
- Alert volume, acknowledgement và false positive.
- Incident, manual intervention và toil.
- Backup, restore, replication và recovery.
- Cost actual so với estimate.

### Exit criteria

- SLI/SLO ổn định trong observation window đại diện.
- Không còn critical/high issue chưa kiểm soát.
- Data reconciliation hoàn tất.
- Backup/restore và recovery được xác nhận.
- Alert, runbook, on-call và vendor escalation hoạt động.
- Owner nhận trách nhiệm chính thức.
- Open action có owner, due date và risk decision.
- Tài liệu và source of truth được cập nhật.

Không kết thúc hypercare chỉ vì hết ngày dự kiến. Với batch hoặc seasonal workload, observation window cần bao phủ chu kỳ phù hợp.

## 20. Ví dụ: chuyển Order Service sang cloud provider mới

Giả sử Order Service hiện chạy trên hạ tầng private cloud, dùng relational database, message broker và payment provider. Tổ chức muốn chuyển compute, database và broker sang provider mới để mở rộng region và chuẩn hóa platform.

### Scope và discovery

- API và worker xử lý order.
- Database transaction và schema.
- Message topic/consumer của inventory và notification.
- Payment integration và webhook.
- DNS, certificate, secret và IAM.
- CI/CD, artifact registry và monitoring.
- Backup, restore và support workflow.

### Rủi ro chính

| Risk | Tác động | Kiểm chứng |
|---|---|---|
| Database migration thiếu record | Sai trạng thái đơn hàng hoặc thanh toán | Count, checksum, business reconciliation |
| Network latency tăng | p95 và timeout tăng | End-to-end load test theo region |
| Broker ordering khác | Inventory xử lý sai thứ tự | Contract, ordering và replay test |
| IAM mapping sai | Service không truy cập được hoặc quyền quá rộng | Positive/negative access test |
| Quota provider thấp | Throttling khi peak | Quota confirmation và burst test |
| Rollback không giữ write mới | Mất dữ liệu sau cutover | Reverse replication/reconciliation rehearsal |

### Phương án

1. Tạo landing zone, network, identity, logging và policy.
2. Deploy application và managed service trên target.
3. Chạy integration, performance, security và recovery test.
4. Bulk copy database rồi bật CDC/delta sync.
5. Chạy parallel validation, không dual-write nếu chưa có conflict control.
6. Rehearse freeze, final sync, write fencing và traffic shift.
7. Chuyển canary traffic, xác minh transaction và telemetry.
8. Mở rộng theo checkpoint sau khi gate đạt.
9. Giữ source trong thời gian rollback window đã duyệt.
10. Kết thúc hypercare sau khi operations nhận bàn giao.

### Quyết định minh họa

Giả sử performance test đạt nhưng data reconciliation còn lệch một nhóm order. Đây là data integrity gate, nên quyết định là No-go cho write cutover. Team cần xác định nguyên nhân, reconcile và chạy lại validation. Khi dữ liệu đạt, rollback path và on-call exercise được xác nhận, ORR mới xem xét Go.

Ví dụ cho thấy performance tốt không thể bù cho dữ liệu sai; từng gate phải đạt theo mức rủi ro và tiêu chí đã phê duyệt.

## 21. Mẫu migration readiness record

Mẫu YAML dưới đây minh họa cách lưu scope, gate, owner và evidence:

~~~yaml
migration_readiness:
  id: "MIG-ORDER-CLOUD-006"
  service: "order-service"
  source:
    platform: "private-cloud"
    region: "dc-primary"
  target:
    provider: "new-cloud-provider"
    region: "region-a"
  migration_strategy: "bulk-copy-plus-cdc"
  migration_lead: "platform-migration-owner"
  service_owner: "order-service-owner"
  scope:
    components:
      - "order-api"
      - "order-worker"
      - "order-database"
      - "message-broker"
    integrations:
      - "payment-provider"
      - "inventory-service"
gates:
  - id: "GATE-SECURITY"
    status: "pass"
    evidence_ref: "TARGET-SECURITY-REVIEW-006"
    owner: "security-owner"
  - id: "GATE-DATA"
    status: "blocked"
    evidence_ref: "ORDER-RECONCILIATION-006"
    owner: "database-owner"
    finding: "FINDING-DATA-MISMATCH-006"
  - id: "GATE-OPERATIONS"
    status: "in-progress"
    evidence_ref: null
    owner: "operations-lead"
cutover:
  window: "approved-maintenance-window"
  rollback_trigger: "business-data-validation-failed"
  rollback_authority: "migration-decision-owner"
decision:
  status: "no-go"
  authority: "release-go-no-go-authority"
  rationale: "Mandatory data gate is not yet satisfied"
  next_review_condition: "Reconciliation passes and evidence is reviewed"
~~~

Các tên provider, region, ID và trạng thái chỉ là ví dụ. Record thật phải liên kết tới test report, change record, evidence repository và owner đang có hiệu lực.

## 22. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận migration không chỉ hoàn tất về mặt kỹ thuật mà còn đáp ứng yêu cầu nghiệp vụ và vận hành trên target.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Business case và scope | Lý do, lợi ích, thành phần in-scope/out-of-scope |
| Source inventory | Workload, data, consumer, dependency và owner |
| Target architecture/landing zone | Compute, network, identity, policy và failure domain |
| Compatibility assessment | Runtime, database, broker, storage và vendor feature |
| Security/privacy review | Data residency, encryption, IAM, secret, audit và compliance |
| Data migration plan | Method, volume, lag, validation, freeze và reconciliation |
| Performance/capacity report | Peak/burst, headroom, quota và cost |
| SLI/SLO/observability | Metric continuity, dashboard, alert và paging |
| Backup/restore/DR evidence | RTO/RPO, restore, failover và failback |
| Rehearsal report | Cutover timing, operator action, failure và rollback |
| Vendor/support record | SLA, entitlement, escalation và exit condition |
| Cutover/rollback plan | Timeline, role, checkpoint, trigger và authority |
| Handover package | Runbook, owner, access, support và open risk |
| Go/no-go record | Gate status, residual risk và quyết định |
| Hypercare/exit review | Production evidence, action và operational acceptance |

### Câu hỏi ORR

- Inventory có bao phủ batch, consumer, vendor và dependency ít xuất hiện không?
- Target landing zone có được kiểm chứng bằng test thực tế không?
- Data migration có completeness, integrity và consistency evidence không?
- Có biết rollback boundary sau khi target nhận write không?
- Network, DNS, IAM và certificate đã được kiểm tra từ góc nhìn client chưa?
- Capacity và quota có đủ cho peak, burst và failover không?
- SLI/SLO có tiếp tục đo đúng business journey sau chuyển đổi không?
- Alert, dashboard, runbook và paging đã được test trên target chưa?
- Restore và recovery có đạt RTO/RPO không?
- Vendor support và shared responsibility đã được làm rõ chưa?
- Operations đã thực hành và chấp nhận ownership chưa?
- Gate, residual risk và decision authority có rõ không?

## 23. Checklist đánh giá migration readiness

Trước khi trình go/no-go:

- [ ] Business driver, scope và success criteria được phê duyệt.
- [ ] Source workload, data, integration và consumer inventory được xác nhận.
- [ ] Dependency graph và owner được cập nhật.
- [ ] Migration strategy và coexistence model có rationale.
- [ ] Target landing zone, network và identity đã sẵn sàng.
- [ ] Compatibility và unsupported feature đã được đánh giá.
- [ ] Security, privacy, residency và compliance gate đạt.
- [ ] Data migration, replication, integrity và reconciliation đã được rehearsal.
- [ ] Write authority, freeze và rollback boundary được xác định.
- [ ] Capacity, performance, quota và cost được đánh giá.
- [ ] SLI/SLO, dashboard, alert và telemetry pipeline hoạt động.
- [ ] Backup/restore, DR và failover evidence đạt mục tiêu.
- [ ] Vendor SLA, support, escalation và exit path được xác nhận.
- [ ] Cutover timeline, checkpoint, communication và decision authority rõ.
- [ ] Rollback/contingency được rehearsal và có stop trigger.
- [ ] Runbook, access, on-call và operations handover sẵn sàng.
- [ ] Open risk có owner, mitigation, due date và approval.
- [ ] Hypercare cadence và exit criteria được xác định.
- [ ] ORR evidence pack đầy đủ và truy xuất được.

## 24. Những sai lầm thường gặp

### Chỉ kiểm kê compute mà bỏ sót consumer

Batch, webhook, report, vendor callback và job định kỳ có thể không xuất hiện trong sơ đồ chính. Dùng telemetry và phỏng vấn owner để bổ sung inventory.

### Xem copy dữ liệu thành công là data migration thành công

Copy không chứng minh completeness, consistency hoặc business correctness. Cần checksum, reconciliation và validation theo nghiệp vụ.

### Cho rằng rollback chỉ là đổi DNS

Write mới, connection cũ, cache DNS và side effect có thể khiến rollback phức tạp. Xác định rollback boundary và data reconciliation.

### Chỉ dựa vào SLA của provider

SLA không chứng minh workload cụ thể đạt SLO hoặc tenant đã cấu hình đúng. Cần synthetic, load, recovery và operational exercise.

### Không kiểm tra quyền của người trực

Team migration có thể có quyền cao nhưng operations chưa được cấp. Test bằng identity của primary/secondary và thu hồi quyền tạm sau cutover.

### Kết thúc migration khi traffic đã chuyển

Handover, hypercare, data reconciliation, cost và open risk vẫn cần được xác minh. Cutover hoàn tất không đồng nghĩa readiness đã ổn định.

### Không giữ đường lui khả thi

Nếu rollback không còn an toàn, cần contingency forward-fix hoặc recovery được xác định trước. Không để điểm không thể quay lại trở thành bất ngờ trong migration window.

## Kết luận

Đánh giá chuyển hệ thống sang hạ tầng hoặc nhà cung cấp mới cần bắt đầu từ business outcome và inventory đầy đủ, sau đó kiểm chứng target architecture, security, data, network, capacity, observability, recovery và mô hình hỗ trợ. Chiến lược migration, cutover và rollback phải được chọn theo criticality, downtime tolerance, data consistency và khả năng đảo ngược.

Một migration chỉ sẵn sàng khi các gate có bằng chứng, dữ liệu được xác minh, đội vận hành có quyền và năng lực, vendor/support đã rõ, cùng kế hoạch hypercare và exit criteria. ORR sử dụng các bằng chứng đó để quyết định Go, No-go hoặc Conditional Go trong phạm vi được phê duyệt, giúp chuyển đổi nền tảng mà vẫn duy trì an toàn và khả năng phục hồi của dịch vụ.
