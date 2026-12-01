# Hoàn tất báo cáo triển khai, dọn phiên bản cũ và bàn giao vận hành

## 1. Mục tiêu của giai đoạn hoàn tất release

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một đợt triển khai chưa kết thúc khi lệnh deploy trả về thành công hoặc khi toàn bộ traffic đã chuyển sang phiên bản mới. Đội ngũ cần chứng minh phiên bản mới hoạt động ổn định, ghi lại bằng chứng, xác nhận các điều kiện nghiệp vụ và dữ liệu, đóng rollback window theo policy, dọn tài nguyên cũ an toàn và chuyển quyền vận hành cho đội phụ trách dịch vụ.

Giai đoạn này có bốn kết quả:

1. **Báo cáo triển khai:** ghi lại phiên bản, phạm vi, thời gian, traffic, metric, sự cố, quyết định và kết quả.
2. **Chấp nhận release:** xác nhận health, SLO, business outcome, data integrity và security gates đã đạt.
3. **Cleanup có kiểm soát:** thu hồi tài nguyên tạm và phiên bản cũ sau khi không còn phụ thuộc rollback.
4. **Bàn giao vận hành:** cung cấp dashboard, alert, runbook, owner, quyền truy cập và thông tin cần thiết cho ca trực tiếp theo.

Dọn phiên bản cũ quá sớm có thể làm mất khả năng rollback. Giữ mọi tài nguyên cũ vô thời hạn lại làm tăng chi phí, bề mặt tấn công và độ phức tạp vận hành. Người học cần xác định chính xác cái gì phải giữ, cái gì có thể thu hồi và điều kiện nào cho phép thực hiện từng hành động.

Sau bài học, người học có thể:

- Tổng hợp bằng chứng từ pipeline, Kubernetes/cloud, monitoring và business systems.
- Viết deployment report có số liệu, timeline và quyết định rõ ràng.
- Phân biệt release deployed, release accepted và rollback window closed.
- Xác nhận rollback readiness trước khi xóa tài nguyên cũ.
- Dọn ReplicaSet, image, VM, function version, route, flag và credential đúng policy.
- Giữ lại artifact, audit và dữ liệu cần cho điều tra.
- Bàn giao service ownership, on-call, dashboard, alert và runbook.
- Xác nhận quyền truy cập và escalation path.
- Đóng change/release record và cập nhật inventory theo quy trình.
- Thực hiện cleanup lab có thể tái lập và kiểm chứng.

## 2. Phân biệt các mốc hoàn tất

Không dùng một trạng thái duy nhất để biểu diễn mọi giai đoạn.

| Trạng thái | Ý nghĩa | Việc còn có thể cần làm |
|---|---|---|
| Deployed | Artifact mới đã được triển khai tới môi trường đích | Health checks, traffic validation, business checks |
| Traffic shifted | Traffic đã chuyển theo kế hoạch | Quan sát, so sánh metric, xử lý lỗi |
| Technically healthy | Pod/VM/function và dependency đáp ứng health gate | Xác minh business/data/security |
| Release accepted | Owner xác nhận các acceptance gates đạt | Giữ rollback window theo policy |
| Rollback window closed | Không còn yêu cầu rollback nhanh về phiên bản cũ | Có thể bắt đầu cleanup tài nguyên cũ |
| Cleanup complete | Tài nguyên tạm đã được thu hồi và kiểm tra | Bàn giao và lưu bằng chứng |
| Operations handed over | Đội vận hành nhận đủ quyền, thông tin và trách nhiệm | Theo dõi theo lịch vận hành thông thường |

Một release có thể deployed nhưng chưa accepted. Release có thể accepted nhưng rollback window vẫn mở. Cleanup chỉ bắt đầu khi điều kiện của từng tài nguyên đã được kiểm tra, không phải chỉ vì trạng thái release đổi thành accepted.

### 2.1. Deployment complete không đồng nghĩa service healthy

Lệnh rollout có thể hoàn tất trong khi:

- p99 latency vượt SLO.
- Một số tenant hoặc region gặp lỗi.
- Queue backlog tăng.
- Background job chưa hoàn thành.
- Data reconciliation còn mismatch.
- Alert route chưa được cấu hình.
- Hệ thống không có capacity để chịu peak traffic.

Do đó cần kết hợp trạng thái control plane với metric từ data plane và business workflow.

### 2.2. Release accepted không đồng nghĩa rollback không còn cần thiết

Một release có thể hoạt động tốt trong 30 phút nhưng vẫn chưa trải qua batch job theo giờ, payment settlement, kỳ đối soát hoặc chu kỳ nghiệp vụ dài hơn. Rollback window phải dựa trên RTO, traffic pattern, business cycle, event delay và data compatibility.

### 2.3. Cleanup complete không đồng nghĩa xóa mọi dấu vết

Artifact digest, release manifest, deployment history, audit log, incident evidence và report có thể cần được giữ theo retention policy. Cleanup nhắm tới tài nguyên không còn cần vận hành, không phải xóa bằng chứng cần cho kiểm toán hoặc điều tra.

## 3. Thu thập bằng chứng sau triển khai

### 3.1. Nguồn bằng chứng

Một báo cáo có thể tổng hợp từ:

- CI/CD pipeline: build ID, artifact digest, approval, stage result.
- Deployment controller: revision, ReplicaSet, rollout condition.
- Kubernetes/cloud control plane: Pod, VM, function, route và health state.
- Gateway/load balancer/service mesh: traffic share, upstream errors, connection resets.
- Metrics/traces/logs: latency, errors, saturation, dependency health.
- Business systems: order completion, payment success, reconciliation.
- Database: schema version, migration status, replication lag, data validation.
- Security systems: access decisions, secret rotation, policy changes.
- Incident/change management: alerts, approvals, incident timeline và owner.

Mỗi số liệu cần có nguồn, khoảng thời gian và định nghĩa. Không trộn metric từ các cửa sổ khác nhau rồi so sánh như cùng một phép đo.

### 3.2. Release identity

Gắn các bằng chứng với một release identity thống nhất:

- Release ID.
- Service name.
- Environment và region.
- Source commit.
- Build ID.
- Artifact/image digest.
- Deployment revision.
- Config version.
- Feature flag state.
- Database migration version.
- Start/end timestamps theo UTC.
- Change/approval reference.

Không chỉ ghi image tag như v2.4.0 nếu tag có thể bị ghi đè. Dùng digest hoặc artifact ID bất biến để có thể xác định chính xác nội dung đã chạy.

### 3.3. Timeline

Timeline nên bao gồm:

1. Change được phê duyệt.
2. Artifact build và scan hoàn tất.
3. Deployment bắt đầu.
4. Pod/VM/function mới khởi động.
5. Health checks đạt.
6. Traffic shift bắt đầu và từng bước hoàn tất.
7. Business validation hoàn tất.
8. Release accepted.
9. Rollback window bắt đầu/kết thúc.
10. Cleanup được phê duyệt và thực hiện.
11. Handover được xác nhận.

Nếu có pause, rollback hoặc incident, ghi thời điểm, người quyết định, lý do và kết quả.

### 3.4. Không dùng ảnh chụp dashboard làm bằng chứng duy nhất

Dashboard screenshot hữu ích nhưng cần bổ sung:

- Metric query hoặc dashboard link có thời gian.
- Sample count.
- Label/version filter.
- Alert history.
- Pipeline/deployment event.
- Log/trace reference.
- Kết quả business reconciliation.

Nếu dashboard đã thay đổi hoặc retention hết hạn, release record vẫn cần lưu những giá trị then chốt và nguồn tham chiếu có thể truy xuất.

## 4. Deployment report cần trả lời những gì?

Một báo cáo hoàn chỉnh cần giúp reviewer hoặc người trực ca trả lời:

- Đã triển khai cái gì, ở đâu và cho ai?
- Phiên bản nào đã chạy trước và sau?
- Chiến lược rollout được dùng?
- Traffic đã chuyển theo timeline nào?
- SLO và business metric thay đổi ra sao?
- Có lỗi, pause, retry, rollback hoặc exception nào không?
- Database, event, session và cache có tương thích không?
- Security/access policy có thay đổi không?
- Rollback có được diễn tập hoặc xác minh không?
- Tài nguyên cũ nào còn giữ và vì sao?
- Điều kiện nào cho phép cleanup?
- Ai chịu trách nhiệm vận hành sau bàn giao?

### 4.1. Thông tin tóm tắt

- Service và release ID.
- Environment/region.
- Release owner và operator.
- Artifact digest.
- Strategy: Recreate, Rolling Update, Blue-Green hoặc Canary.
- Planned/actual start and finish.
- Kết quả: accepted, accepted with follow-up, paused, rolled back hoặc rejected.

### 4.2. Phạm vi thay đổi

Ghi rõ:

- Application code.
- Runtime/base image.
- Configuration.
- Infrastructure/resource.
- Database schema/data migration.
- Event/API contract.
- Feature flag.
- Network/security policy.
- Secret/certificate reference.
- Dependency hoặc external integration.

Nếu release chỉ thay đổi code nhưng không thay schema, vẫn ghi rõ đã xác nhận schema không đổi hoặc không cần migration. Không để trường trống khiến người đọc phải đoán.

### 4.3. Metric và kết quả

So sánh baseline, rollout peak và post-rollout:

| Metric | Baseline | Rollout peak | Sau rollout | SLO/guardrail | Kết luận |
|---|---:|---:|---:|---:|---|
| Request rate |  |  |  |  |  |
| 5xx ratio |  |  |  |  |  |
| Timeout ratio |  |  |  |  |  |
| p95 latency |  |  |  |  |  |
| p99 latency |  |  |  |  |  |
| CPU/memory |  |  |  |  |  |
| Available capacity |  |  |  |  |  |
| DB connections |  |  |  |  |  |
| Queue age/lag |  |  |  |  |  |
| Business success |  |  |  |  |  |
| Data mismatch |  |  |  |  |  |

Số liệu phải lấy từ cùng service/version/environment và cùng đơn vị. Ghi rõ metric nào không có hoặc không áp dụng thay vì điền 0.

### 4.4. Exceptions và follow-up

Mỗi issue cần có:

- Mô tả.
- Severity/impact.
- Thời gian bắt đầu/kết thúc.
- Version/region/tenant ảnh hưởng.
- Root cause nếu đã xác định.
- Mitigation.
- Owner.
- Follow-up ticket và deadline.
- Có ảnh hưởng acceptance hay không.

Không gọi một lỗi là resolved chỉ vì alert đã tự hết. Cần xác nhận symptom không còn và action follow-up đã có owner.

## 5. Acceptance gates trước khi đóng release

### 5.1. Infrastructure gate

- Deployment/VM/function ở desired state.
- Readiness và target health đạt.
- Replica/instance capacity đủ.
- Không có restart hoặc crash bất thường.
- CPU, memory, network và storage còn headroom.
- Dependency connection ổn định.
- Autoscaler và quota hoạt động đúng.
- Route/endpoint trỏ đúng version.
- Không có probe flapping hoặc pending resource ngoài dự kiến.

### 5.2. Reliability và performance gate

- Error rate trong SLO.
- p95/p99 latency đạt.
- Timeout và connection reset không tăng bất thường.
- Throughput đáp ứng nhu cầu.
- Queue age/consumer lag nằm trong SLA.
- Không có alert critical đang mở.
- Traffic theo region/tenant/route không có regression đáng kể.
- Đã quan sát đủ sample và observation window.

### 5.3. Business gate

- Luồng nghiệp vụ critical chạy thành công.
- Tỷ lệ completion/conversion đạt baseline hoặc mục tiêu.
- Không có duplicate hoặc missing transaction.
- Payment, order, notification hoặc workflow được đối soát.
- Feature flag/variant đang ở trạng thái dự kiến.
- Support team không ghi nhận symptom chưa được giải thích.

### 5.4. Data gate

- Migration hoàn tất hoặc ở trạng thái được chấp nhận.
- Backfill có checkpoint và không còn worker ngoài dự kiến.
- Count/aggregate/checksum hoặc business reconciliation đạt.
- Replica/CDC/search index đã bắt kịp.
- Schema/API/event/session tương thích với phương án rollback.
- Không có destructive migration chưa được chấp nhận.
- Backup/PITR evidence sẵn sàng nếu thay đổi có rủi ro dữ liệu.

### 5.5. Security gate

- Authentication/authorization hoạt động đúng.
- Không có public route ngoài phạm vi.
- Secret/certificate được cấp đúng scope.
- Quyền tạm thời đã được thu hồi hoặc có expiry.
- Image/artifact scan và provenance theo policy.
- Audit log ghi nhận promotion và policy change.
- Không có critical security finding chưa được xử lý.

### 5.6. Gate không đạt hoặc thiếu bằng chứng

| Tình huống | Trạng thái phù hợp | Hành động |
|---|---|---|
| Hard SLO/security/data gate fail | Reject/Pause/Rollback | Dừng promotion và xử lý |
| Metric stale hoặc thiếu sample | WAIT | Kéo dài quan sát, khôi phục telemetry |
| Business cycle chưa hoàn tất | ACCEPTED-PENDING hoặc WAIT theo policy | Giữ rollback window |
| Một follow-up không critical có owner | Accepted with follow-up | Ghi deadline và người chịu trách nhiệm |
| Tất cả mandatory gates đạt | Accepted | Chuyển sang rollback-window policy |

Không tự chuyển trạng thái thành accepted khi không có metric hoặc evidence.

## 6. Xác định rollback window và điều kiện đóng

### 6.1. Rollback window là gì?

Rollback window là khoảng thời gian phiên bản trước và các điều kiện phục hồi nhanh vẫn được duy trì sau khi traffic đã chuyển sang release mới.

Trong cửa sổ này có thể cần giữ:

- Old ReplicaSet/image hoặc VM launch template.
- Blue pool hoặc function version cũ.
- Route/alias có thể chuyển lại.
- Config và secret reference cũ còn hợp lệ.
- Database schema tương thích.
- Event/session/cache format mà old code có thể đọc.
- Warm capacity hoặc khả năng scale-up trong RTO.
- Runbook và người có quyền thực hiện rollback.

Artifact cũ còn tồn tại không đồng nghĩa rollback nhanh. Nếu image không còn cache, node không đủ capacity hoặc secret cũ đã bị revoke, cần tính thời gian rebuild/re-provision.

### 6.2. Chọn độ dài cửa sổ

Dựa trên:

- RTO và RPO.
- Traffic peak và business cycle.
- Background job schedule.
- Queue/event delay.
- Payment settlement hoặc reconciliation.
- Thời gian scale-up/warm-up.
- Database migration/compatibility.
- SLO và mức độ critical của service.
- Thời gian support/on-call có thể phản ứng.

Không dùng một khoảng thời gian cố định cho mọi service. Một API có traffic lớn có thể đủ sample trong vài phút; một batch workflow có thể cần theo dõi qua cả chu kỳ chạy.

### 6.3. Checklist đóng rollback window

- Candidate đã đạt reliability, performance và business gates.
- Stability window hoàn tất.
- Background job và queue không còn trạng thái chưa xác định.
- Data reconciliation đạt.
- Schema/event/session tương thích đã được xác minh.
- Không có incident liên quan release đang mở.
- Old version không còn được request/session/job sử dụng.
- RTO sau khi scale down đã được xác định.
- Artifact/config cần thiết vẫn có thể phục hồi theo policy.
- Owner chấp nhận quyết định đóng rollback window.
- Release record ghi lại evidence và timestamp.

### 6.4. Rollback nhanh hay rebuild?

| Khả năng giữ lại | Cách phục hồi | RTO tương đối |
|---|---|---|
| Old pool warm, healthy, đủ capacity | Chuyển route/alias | Ngắn nhất |
| Old pool có nhưng thiếu capacity | Scale up rồi chuyển route | Dài hơn |
| Chỉ giữ artifact/config | Provision lại, bootstrap, health check | Phụ thuộc hạ tầng |
| Artifact cũ không còn nhưng source còn | Rebuild và deploy | Dài, cần pipeline |
| Data không tương thích với old code | Forward-fix hoặc data recovery | Có thể dài và phức tạp |

Không gọi thao tác route switch là rollback hoàn chỉnh nếu backend cũ chưa đủ khả năng phục vụ.

## 7. Cleanup theo từng loại tài nguyên

Cleanup cần theo inventory và dependency graph. Với mỗi tài nguyên, ghi owner, lý do tạo, môi trường, release ID, retention, dependency và điều kiện xóa.

### 7.1. Kubernetes ReplicaSet và Pod cũ

Sau Rolling Update:

- Xác nhận tất cả Pod đang phục vụ chạy image digest mới.
- Xác nhận không còn request hoặc job cần Pod cũ.
- Xem ReplicaSet history và revision retention.
- Giữ số revision đủ cho policy rollback.
- Không xóa ReplicaSet cũ thủ công chỉ để làm sạch danh sách.
- Kiểm tra HPA, PDB, Service selector và autoscaling.
- Để Deployment controller quản lý Pod/ReplicaSet lifecycle khi có thể.

Ví dụ kiểm tra:

~~~bash
kubectl rollout status deployment/orders-api -n production
kubectl rollout history deployment/orders-api -n production
kubectl get rs -n production -l app=orders-api
kubectl get pods -n production -l app=orders-api -o wide
~~~

revisionHistoryLimit kiểm soát số ReplicaSet history được giữ cho Deployment. Thay đổi giới hạn có thể làm giảm số revision có thể rollback bằng cơ chế native. Không hạ retention trước khi rollback window đóng và policy lưu artifact đã được xác nhận.

### 7.2. Container image và artifact

- Giữ digest của release hiện tại.
- Giữ artifact cũ trong rollback/retention window.
- Xác nhận image không được workload khác sử dụng.
- Giữ SBOM, signature, provenance và scan result theo policy.
- Chỉ xóa tag/digest sau khi retention và dependency check đạt.
- Không xóa image từ registry chỉ vì Pod hiện tại đã pull xong; node mới hoặc scale-out có thể cần pull lại.
- Kiểm tra image được dùng bởi Job, CronJob, worker và môi trường DR.

Registry retention policy nên dựa trên release age, environment, compliance và rollback requirement. Tránh xóa image theo tag pattern quá rộng.

### 7.3. ConfigMap và configuration version

Trước khi xóa config cũ:

- Xác nhận không còn Deployment/Job/CronJob tham chiếu.
- Kiểm tra init container và background worker.
- Kiểm tra rollback manifest có cần config cũ không.
- Giữ config version có thể tái tạo theo policy.
- Không xóa config chỉ vì tên chứa release cũ nếu có workload khác dùng.

### 7.4. Secret và credential

Secret cũ cần xử lý theo hai chiều:

- Giữ credential cần thiết cho rollback trong cửa sổ cho phép.
- Thu hồi credential tạm, credential bị lộ hoặc không còn quyền sử dụng.

Trước khi revoke:

- Xác định workload nào còn dùng.
- Kiểm tra rotation overlap.
- Cập nhật consumer và secret reference.
- Xác minh credential mới hoạt động.
- Thu hồi credential cũ theo policy.
- Ghi audit và thời điểm thu hồi.

Không giữ secret cũ vô thời hạn chỉ vì artifact cũ còn trong registry. Nếu rollback cần credential cũ, thiết kế một credential rollback có scope và expiry rõ.

### 7.5. Service, Ingress, Gateway và route

Sau Blue-Green/Canary:

- Xác nhận traffic đã chuyển về endpoint chính.
- Xác nhận không còn preview/debug route ngoài phạm vi.
- Kiểm tra listener, target group, backend pool và DNS record.
- Giữ route rollback nếu window còn mở.
- Xóa route tạm sau khi owner xác nhận.
- Kiểm tra IPv4/IPv6 và internal route.
- Xác minh health check và certificate không bị dùng chung ngoài ý muốn.

Không xóa Blue target group hoặc old backend trước khi rollback window đóng và capacity policy được chấp nhận.

### 7.6. VM và autoscaling group

Khi dùng VM fleet hoặc instance refresh:

- Xác nhận new fleet healthy và đủ capacity.
- Giữ old launch template/AMI trong retention window.
- Kiểm tra old instances không chạy cron/job hoặc nhận queue.
- Drain connection và deregister khỏi target group trước terminate.
- Xác minh volume, snapshot, static IP và DNS ownership.
- Xóa instance chỉ khi data/state đã được chuyển hoặc lưu bền vững.
- Giữ capacity/quota cho rebuild nếu policy yêu cầu.

Không terminate old instance chỉ vì target group không còn gửi traffic. Instance có thể vẫn đang xử lý background task hoặc có local state cần chuyển.

### 7.7. Serverless version, alias và provisioned capacity

- Giữ function version cũ trong rollback window.
- Kiểm tra alias/weighted routing.
- Kiểm tra event source mapping và scheduled trigger.
- Giữ provisioned concurrency nếu RTO/cold-start objective yêu cầu.
- Giảm provisioned capacity theo kế hoạch sau khi rollback window đóng.
- Xác nhận không có client hoặc integration gọi version-qualified ARN cũ.
- Xóa version cũ theo retention, compliance và reference check.

Function version đã publish không đồng nghĩa alias còn trỏ tới nó. Ngược lại, version cũ có thể vẫn được gọi trực tiếp dù alias đã chuyển.

### 7.8. Feature flag

Flag có thể có nhiều loại:

- Release flag: thường gỡ sau khi behavior mới được chấp nhận và code path cũ được xóa.
- Experiment flag: đóng khi experiment kết thúc và kết quả được lưu.
- Operational kill switch: có thể cần giữ lâu hơn, phải có owner và test.
- Permission control: không dùng feature flag thay hệ thống authorization.

Trước khi xóa flag:

- Tìm mọi code path và service đang evaluate.
- Xác nhận default behavior.
- Xóa targeting rule cũ.
- Xóa code nhánh không còn cần.
- Chạy test sau cleanup.
- Lưu experiment/release result.
- Ghi owner và removal date.

Không xóa flag trong khi một phiên bản đang chạy vẫn cần đọc nó.

### 7.9. Database schema và migration artifacts

Database cleanup có thể gây mất dữ liệu hoặc phá rollback. Chỉ contract schema sau khi:

- Không còn writer/reader cũ.
- Old application version không còn cần schema cũ.
- Data backfill và reconciliation đạt.
- Queue/event consumer đã hỗ trợ schema mới.
- Backup/PITR và restore evidence sẵn sàng nếu cần.
- Rollback window đã đóng.
- Owner dữ liệu chấp nhận.

Không drop column/table ngay sau khi backfill. Giữ compatibility trong một release riêng rồi mới contract.

### 7.10. Queue, topic, cache và background worker

- Kiểm tra backlog và delayed message.
- Kiểm tra DLQ và poison message.
- Xác nhận consumer group/version.
- Kiểm tra event schema compatibility.
- Drain hoặc migrate worker an toàn.
- Không purge queue để làm sạch nếu chưa xác minh nghiệp vụ.
- Version hóa cache key khi format thay đổi.
- Xóa cache theo policy, tránh invalidation toàn bộ gây cache stampede.
- Giữ audit/replay data theo retention.

### 7.11. Temporary test resources

Có thể dọn:

- Preview namespace.
- Test tenant.
- Synthetic dataset.
- Temporary database/schema.
- Test queue/topic.
- Load generator.
- Temporary dashboard.
- Short-lived DNS/Ingress.
- Temporary CI credential.

Trước khi xóa, kiểm tra owner, retention, audit, dependency và có xác nhận dữ liệu không cần giữ. Không xóa snapshot hoặc log phục vụ incident investigation.

## 8. Cleanup theo chiến lược triển khai

| Strategy | Tài nguyên cũ | Điều kiện cleanup |
|---|---|---|
| Recreate | Process/instance/image/config cũ | New service healthy, data compatibility và restore path được xác nhận |
| Rolling Update | Old Pod/ReplicaSet/image | Rollback window đóng, revision/artifact retention đạt |
| Blue-Green | Old pool, target group, route | New pool ổn định, old pool không còn cần rollback |
| Canary | Candidate routing, cohort rule, temporary capacity | Promotion hoàn tất, experiment evidence lưu, flag/route cleanup được duyệt |

### 8.1. Recreate

Recreate thường dừng phiên bản cũ trước khi phiên bản mới phục vụ. Sau release, cần kiểm tra:

- Old process đã dừng.
- Không còn service manager restart old binary.
- Old package/image được giữ hoặc xóa theo retention.
- Config và credential không còn được tham chiếu.
- Local state đã được chuyển hoặc lưu.
- Rollback/rebuild path đã được ghi.

### 8.2. Rolling Update

Old ReplicaSet có thể còn trong history nhưng không còn Pod. Đó là retention metadata hữu ích cho rollback. Không cần xóa history chỉ để danh sách gọn.

Nếu cần giữ khả năng rollback nhanh, đảm bảo old image có thể pull và cluster có capacity. Nếu chỉ cần rebuild, lưu source/build provenance và chấp nhận RTO dài hơn.

### 8.3. Blue-Green

Sau cutover, Green trở thành primary; Blue giữ vai trò rollback. Khi window đóng:

- Xác minh route không còn trỏ Blue.
- Xác minh không có connection hoặc job chạy trên Blue.
- Xóa Blue pool theo từng bước.
- Dọn target group/listener/health check tạm.
- Giữ artifact/AMI/manifest theo retention.
- Kiểm tra DNS/certificate không còn reference.

### 8.4. Canary

Sau promotion:

- Đưa candidate weight tới trạng thái cuối.
- Đóng cohort hoặc experiment assignment.
- Gỡ temporary route.
- Giảm capacity tạm theo policy.
- Lưu sample, metric và experiment result.
- Gỡ release flag khi code cleanup hoàn tất.
- Giữ rollback artifact và stable capacity tới khi window đóng.

## 9. Không cleanup khi còn dependency ẩn

Một số dependency không hiển thị trên Deployment:

- CronJob gọi version-specific endpoint.
- Queue consumer cũ.
- Mobile client còn dùng API contract cũ.
- Worker đang xử lý transaction dài.
- Webhook retry tới route cũ.
- Scheduled report đọc schema cũ.
- Data export job dùng config cũ.
- DNS cache hoặc client connection pool còn giữ endpoint cũ.
- Disaster recovery environment cần artifact cũ.

Trước cleanup, rà soát dependency graph và inventory:

| Dependency | Owner | Phiên bản đang dùng | Có thể cleanup? | Bằng chứng |
|---|---|---|---|---|
| API client |  |  |  |  |
| Background worker |  |  |  |  |
| CronJob/scheduler |  |  |  |  |
| Queue consumer |  |  |  |  |
| Database schema |  |  |  |  |
| Cache/session |  |  |  |  |
| Webhook/external integration |  |  |  |  |
| DR/restore pipeline |  |  |  |  |

Nếu không biết owner hoặc consumer, chưa nên xóa resource có thể ảnh hưởng service. Gán owner và điều tra trước.

## 10. Observability và alert sau bàn giao

### 10.1. Dashboard vận hành tối thiểu

Dashboard cần cho người trực ca biết:

- Availability và request success.
- Request rate.
- Error rate theo status/route/version.
- p50/p95/p99 latency.
- CPU/memory/network/storage.
- Pod/instance health và restart.
- Database connection, query latency và replication lag.
- Queue age, consumer lag và DLQ.
- Business success/completion.
- Feature flag state nếu có.
- Release ID và deployment revision.

Dashboard nên có link tới runbook và service owner.

### 10.2. Alert có action rõ ràng

Mỗi alert cần:

- Điều kiện trigger.
- Severity.
- Impact.
- Owner/route.
- Runbook.
- Điều kiện acknowledge/resolve.
- Escalation path.
- Thời gian phản hồi theo policy.

Tránh alert chỉ nói “CPU high” mà không chỉ ra service, region, mức impact hoặc bước điều tra đầu tiên.

### 10.3. Kiểm tra alert delivery

Trước handover:

- Xác minh alert tới đúng channel/on-call.
- Test routing theo severity.
- Xác minh escalation khi không acknowledge.
- Kiểm tra silence/maintenance window.
- Kiểm tra alert không còn gắn với Pod/version đã bị dọn.
- Xác nhận alert có thể được truy cập ngoài giờ.

Không gửi test page tới nhóm người thật nếu chưa được phép theo quy trình. Dùng test route hoặc lịch diễn tập được phê duyệt.

### 10.4. Runbook phải khớp hệ thống hiện tại

Cập nhật:

- Service endpoint.
- Deployment name/namespace.
- Dashboard link.
- Log/trace query.
- Dependency list.
- Rollback command/procedure.
- Escalation contacts/roles.
- Known failure modes.
- Data recovery steps.
- Feature flag/kill switch.
- Quota và capacity limits.

Không để runbook chứa lệnh xóa resource cũ đã lỗi thời hoặc tên namespace của release trước.

## 11. Bàn giao service ownership

### 11.1. RACI và trách nhiệm

Xác định ai:

- Own service và SLO.
- Own deployment pipeline.
- Own database/schema.
- Own infrastructure/network.
- Own security/access policy.
- Nhận alert và xử lý incident.
- Approve rollback-window closure.
- Approve cleanup destructive.
- Quản lý vendor/external dependency.

Một người có thể giữ nhiều vai trò, nhưng trách nhiệm phải rõ và có backup.

### 11.2. Handover package

Gói bàn giao nên có:

1. Deployment report và release ID.
2. Architecture/service dependency map.
3. Current version và artifact digest.
4. Deployment strategy và traffic state.
5. SLO, dashboard và alert.
6. Runbook và rollback plan.
7. Database/schema/migration status.
8. Known issues và follow-up tickets.
9. Capacity/cost baseline.
10. Access/role ownership.
11. Security findings hoặc exceptions.
12. Cleanup/retention record.
13. On-call/escalation path.
14. Contact của service, platform và data owner.

### 11.3. Handover meeting

Một cuộc bàn giao tốt cần xác nhận:

- Người nhận đã truy cập dashboard.
- Người nhận hiểu service dependencies.
- Người nhận có quyền cần thiết.
- Người nhận biết cách pause/rollback.
- Người nhận biết hard guardrails.
- Known issues có owner và deadline.
- Alert route đã test.
- Data recovery path được hiểu.
- Cleanup và retention đã được ghi.
- Người bàn giao và người nhận xác nhận trách nhiệm.

Không bàn giao bằng cách chỉ gửi một link tài liệu mà không xác nhận quyền truy cập và khả năng thực hiện.

### 11.4. Quyền truy cập

- Cấp quyền qua group/role, không chia sẻ tài khoản.
- Least privilege.
- Break-glass access có audit và expiry.
- Thu hồi quyền tạm của người triển khai khi không còn cần.
- Giữ quyền của on-call và service owner.
- Xác minh quyền đọc log/metric và quyền deploy/rollback tách biệt.
- Không cấp cluster-admin cho người chỉ cần xem dashboard.

## 12. Chi phí và tài nguyên sau release

### 12.1. Chi phí overlap

Trong rollout, stable và candidate có thể cùng tồn tại. Sau khi rollback window đóng, có thể giảm:

- Old VM/Pod/function capacity.
- Provisioned concurrency không còn cần.
- Duplicate load balancer/target group.
- Preview database hoặc temporary storage.
- Temporary log/trace volume.
- Test namespace và test runner.
- Unused IP, volume và snapshot theo retention.

### 12.2. Không giảm capacity dưới nhu cầu vận hành

Sau cleanup, service vẫn cần headroom cho:

- Peak traffic.
- Autoscaling delay.
- Node/zone failure.
- Batch job.
- Database connection.
- Queue burst.
- Maintenance và deployment kế tiếp.

Dọn capacity cũ không đồng nghĩa giảm capacity production xuống mức trung bình. Tính lại desired/minimum capacity theo SLO và failure scenario.

### 12.3. Ghi nhận cost before/after

| Hạng mục | Trước cleanup | Sau cleanup | Chênh lệch | Giải thích |
|---|---:|---:|---:|---|
| Compute |  |  |  |  |
| Storage |  |  |  |  |
| Network/load balancer |  |  |  |  |
| Provisioned capacity |  |  |  |  |
| Logging/monitoring |  |  |  |  |
| Temporary environment |  |  |  |  |

Không tối ưu cost bằng cách xóa log, snapshot hoặc artifact bắt buộc theo retention/compliance.

## 13. Audit, retention và release record

### 13.1. Nội dung cần lưu

- Release ID và artifact digest.
- Source commit/build provenance.
- Approval và operator.
- Deployment timeline.
- Metric snapshot/query reference.
- Rollout/promotion/rollback decision.
- Migration status và reconciliation result.
- Security scan và access policy change.
- Cleanup actions và resource IDs.
- Handover acceptance.
- Follow-up issues.

### 13.2. Retention policy

Retention phụ thuộc:

- Compliance và legal requirement.
- Incident investigation needs.
- Release rollback window.
- Artifact rebuildability.
- Audit policy.
- Data classification.
- Storage cost.

Không đặt một thời gian retention chung cho mọi loại dữ liệu. Secret, log, image, backup và release report có policy khác nhau.

### 13.3. Bằng chứng cleanup

Mỗi cleanup action cần:

- Resource ID/name.
- Environment/region.
- Owner.
- Lý do thu hồi.
- Dependency check.
- Approval/reference nếu cần.
- Thời điểm.
- Kết quả.
- Cách khôi phục nếu xóa nhầm và còn khả thi.

Các thao tác xóa không nên được thực hiện hàng loạt bằng pattern rộng nếu không có inventory và dry-run review.

## 14. Trình tự cleanup an toàn

Một quy trình có thể dùng:

1. Freeze release scope và xác nhận candidate version cuối.
2. Kiểm tra acceptance gates.
3. Đóng traffic shift/experiment theo policy.
4. Xác nhận rollback window và owner approval.
5. Kiểm tra old consumer, background job và data compatibility.
6. Lập inventory resource có thể thu hồi.
7. Thực hiện cleanup từng nhóm nhỏ.
8. Sau mỗi nhóm, xác minh service health và alert.
9. Thu hồi credential/route/flag theo thứ tự đã duyệt.
10. Xác minh registry/artifact retention.
11. Cập nhật inventory và cost.
12. Hoàn tất handover package.
13. Người nhận xác nhận quyền, dashboard và runbook.
14. Đóng release/change record.

### 14.1. Cleanup có checkpoint

Không xóa tất cả tài nguyên cũ trong một transaction vận hành lớn. Chia checkpoint để có thể dừng nếu phát hiện dependency:

- Route/traffic cleanup.
- Compute cleanup.
- Artifact/config cleanup.
- Secret/access cleanup.
- Data/schema cleanup.
- Temporary test environment cleanup.

Data/schema cleanup thường có rủi ro cao hơn và có thể cần quy trình riêng.

### 14.2. Dry run và review

Trước hành động xóa:

- Liệt kê resource chính xác.
- Xác định owner và dependency.
- Kiểm tra label/annotation release.
- Kiểm tra resource có được tham chiếu bởi workload khác không.
- Chạy dry-run nếu công cụ hỗ trợ.
- Review danh sách với owner.
- Xác nhận backup/restore nếu cần.

Không dùng wildcard delete trên namespace/shared account chỉ để dọn một release.

## 15. Mẫu Deployment Completion Report

Có thể dùng mẫu sau trong release record:

~~~markdown
# Deployment Completion Report

## Release identity
- Service:
- Release ID:
- Environment / Region:
- Strategy:
- Source commit:
- Artifact digest:
- Deployment revision:
- Operator / Owner:
- Start / End (UTC):

## Scope
- Application changes:
- Runtime / infrastructure changes:
- Configuration changes:
- Database / migration changes:
- API / event contract changes:
- Feature flags:
- Security / access changes:

## Rollout timeline
| Time (UTC) | Event | Version / Scope | Decision / Owner |
|---|---|---|---|
| | | | |

## Results
| Metric | Baseline | Rollout peak | Post-release | SLO |
|---|---:|---:|---:|---:|
| Error ratio | | | | |
| p95 / p99 latency | | | | |
| Throughput | | | | |
| Available capacity | | | | |
| DB connections | | | | |
| Queue age | | | | |
| Business success | | | | |

## Validation
- Infrastructure:
- Reliability / performance:
- Business:
- Data integrity:
- Security:
- Rollback readiness:

## Exceptions and follow-ups
| Issue | Impact | Owner | Due date | Status |
|---|---|---|---|---|

## Rollback window
- Start:
- Planned end:
- Closure evidence:
- RTO after cleanup:
- Approver:

## Cleanup
| Resource | Action | Evidence | Owner | Time |
|---|---|---|---|---|

## Operations handover
- Service owner:
- On-call route:
- Dashboard:
- Alerts:
- Runbooks:
- Dependencies:
- Known issues:
- Access verified:
- Handover accepted by:
- Acceptance time:

## Final disposition
- [ ] Accepted
- [ ] Accepted with follow-up
- [ ] Paused
- [ ] Rolled back
- [ ] Cleanup complete
- [ ] Operations handover complete
~~~

Mẫu này là cấu trúc tham khảo. Điền giá trị thật từ hệ thống release, không để placeholder khi đóng báo cáo.

## 16. Mẫu cleanup inventory

| Resource | Release/version | Owner | Dependency | Retention | Action | Evidence |
|---|---|---|---|---|---|---|
| Old ReplicaSet |  |  |  |  | Keep/expire |  |
| Old image digest |  |  |  |  | Keep/delete |  |
| Blue VM pool |  |  |  |  | Keep/terminate |  |
| Function version |  |  |  |  | Keep/delete |  |
| Preview route |  |  |  |  | Keep/remove |  |
| Feature flag |  |  |  |  | Keep/archive |  |
| Config/secret |  |  |  |  | Rotate/revoke |  |
| Old schema/column |  |  |  |  | Keep/contract |  |
| Test namespace |  |  |  |  | Keep/delete |  |
| Snapshot/log |  |  |  |  | Retain/expire |  |

Mỗi dòng cần có một quyết định và evidence. Nếu dependency hoặc owner chưa rõ, trạng thái là HOLD, không phải DELETE.

## 17. Mẫu Operations Handover Checklist

### Service and ownership

- [ ] Service owner được xác định.
- [ ] Primary/backup on-call được xác định.
- [ ] Escalation path hoạt động.
- [ ] Dependency owner và vendor contact được ghi.

### Runtime and infrastructure

- [ ] Current version/digest được ghi.
- [ ] Desired replicas/capacity được ghi.
- [ ] Autoscaling và quota được hiểu.
- [ ] Network route và endpoint được ghi.
- [ ] Database/cache/queue dependency được liệt kê.

### Observability

- [ ] Dashboard có thể truy cập.
- [ ] Alert tới đúng on-call.
- [ ] Runbook link hoạt động.
- [ ] Log/trace query có thể dùng.
- [ ] SLO và error budget được giải thích.

### Recovery

- [ ] Pause/rollback procedure được hiểu.
- [ ] Rollback window và trạng thái hiện tại được ghi.
- [ ] Data recovery/forward-fix path được ghi.
- [ ] Backup/restore evidence sẵn sàng.
- [ ] Break-glass access và audit được xác định.

### Security and access

- [ ] Role/group được cấp đúng.
- [ ] Temporary access được thu hồi.
- [ ] Secret rotation state được ghi.
- [ ] Preview/debug route đã đóng nếu không còn cần.
- [ ] Audit/retention policy được hiểu.

### Follow-up

- [ ] Known issues có owner và due date.
- [ ] Technical debt/flag cleanup có ticket.
- [ ] Capacity/cost action có owner.
- [ ] Handover được người nhận xác nhận.

## 18. Bài thực hành capstone: hoàn tất release orders-api

### Mục tiêu

Sau khi triển khai orders-api V2 bằng Rolling Update hoặc Blue-Green, người học tạo Deployment Completion Report, xác nhận acceptance gates, đóng rollback window, dọn tài nguyên cũ và bàn giao dịch vụ cho nhóm vận hành.

### Chuẩn bị

- Kubernetes cluster hoặc cloud lab được cấp.
- Stable V1 và candidate V2.
- Deployment/Service hoặc hai Blue-Green pools.
- Monitoring dashboard và alert route.
- Database thử nghiệm có schema tương thích.
- Release ID và artifact digest.
- Runbook rollback.
- Cleanup inventory.
- Service owner và người nhận bàn giao giả lập.
- Dữ liệu synthetic và workload test.

### Kịch bản A — Tổng hợp báo cáo

1. Thu thập release ID, commit và image digest.
2. Ghi strategy và deployment timeline.
3. Xuất baseline, rollout peak và post-release metric.
4. Ghi error, latency, capacity và business outcome.
5. Kiểm tra data reconciliation.
6. Liệt kê exception và follow-up.
7. Đính kèm evidence reference.
8. Đánh dấu từng acceptance gate Pass/Fail/Wait.
9. Viết kết luận và người phê duyệt.

### Kịch bản B — Quyết định rollback window

1. Xác định thời điểm candidate đạt full traffic.
2. Xác định business cycle cần quan sát.
3. Kiểm tra queue, background job và reconciliation.
4. Kiểm tra old code còn tương thích schema/event/session.
5. Xác minh old artifact và config còn khả dụng.
6. Đo hoặc ước lượng RTO nếu old pool đã scale down.
7. Đề xuất giữ hoặc đóng rollback window.
8. Ghi owner approval và timestamp.

### Kịch bản C — Cleanup inventory

1. Liệt kê old ReplicaSet/VM/function version.
2. Liệt kê image digest và config cũ.
3. Liệt kê preview route, target group và feature flag.
4. Liệt kê temporary credential và secret reference.
5. Liệt kê test namespace/database/queue.
6. Đánh dấu KEEP, DELETE, ROTATE, ARCHIVE hoặc HOLD.
7. Ghi owner, dependency, retention và evidence.
8. Review danh sách trước khi thực hiện cleanup.
9. Cleanup từng nhóm trong môi trường lab.
10. Xác minh service health sau mỗi checkpoint.

### Kịch bản D — Handover

1. Xác định service owner và on-call.
2. Chia sẻ dashboard, alert và runbook.
3. Xác minh người nhận có quyền truy cập.
4. Walkthrough một alert giả lập.
5. Walkthrough rollback hoặc forward-fix path.
6. Ghi known issues và follow-up.
7. Xác nhận temporary access đã được thu hồi.
8. Người nhận ký xác nhận handover.

### Kịch bản E — Kiểm tra sau cleanup

1. Xác nhận traffic vẫn đi tới version chính.
2. Xác nhận đủ capacity và SLO.
3. Xác nhận không còn route preview ngoài ý muốn.
4. Xác nhận credential tạm đã revoke.
5. Xác nhận artifact cần retention vẫn tồn tại.
6. Xác nhận dashboard/alert không tham chiếu resource đã xóa.
7. Xác nhận database, queue và background worker không còn consumer cũ.
8. Cập nhật release record và inventory.
9. Đóng change record theo policy.

### Bảng ghi kết quả

| Hạng mục | Bằng chứng | Owner | Kết quả | Follow-up |
|---|---|---|---|---|
| Deployment report |  |  |  |  |
| Infrastructure gate |  |  |  |  |
| Business/data gate |  |  |  |  |
| Rollback window |  |  |  |  |
| Old runtime cleanup |  |  |  |  |
| Artifact/config retention |  |  |  |  |
| Route/flag/secret cleanup |  |  |  |  |
| Dashboard/alert |  |  |  |  |
| Runbook/access |  |  |  |  |
| Handover acceptance |  |  |  |  |

### Câu hỏi phân tích

- Vì sao rollout complete chưa đủ để release accepted?
- Bằng chứng nào cần có trong deployment report?
- Điều gì quyết định độ dài rollback window?
- Vì sao old ReplicaSet còn tồn tại không có nghĩa old Pod đang phục vụ?
- Vì sao image digest không nên bị xóa ngay sau khi traffic chuyển?
- Những dependency ẩn nào có thể vẫn gọi version cũ?
- Khi nào có thể revoke secret cũ?
- Vì sao database contract cần tách khỏi code deployment?
- Khi nào nên giữ Blue pool warm và khi nào có thể terminate?
- Một function version cũ còn tồn tại có bảo đảm alias rollback nhanh không?
- Ai chịu trách nhiệm phê duyệt cleanup?
- Làm thế nào xác nhận người nhận bàn giao thực sự có thể xử lý alert và rollback?

### Tiêu chí hoàn thành

- Deployment report có release identity, timeline, metric và exception.
- Acceptance gates có bằng chứng và trạng thái.
- Rollback window có thời điểm, owner và closure criteria.
- Cleanup inventory xác định owner, dependency và retention.
- Không xóa tài nguyên còn được consumer hoặc rollback path sử dụng.
- Cleanup có checkpoint và post-action verification.
- Dashboard, alert và runbook hoạt động.
- Service owner/on-call/escalation được xác định.
- Quyền truy cập được kiểm tra và temporary access được thu hồi.
- Handover được người nhận xác nhận.
- Release/change record được đóng theo policy.

## 19. Rubric đánh giá capstone

| Hạng mục | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Deployment report và release identity | 15 | ID, digest, timeline, scope |
| Metric và acceptance gates | 20 | Baseline, rollout, post-release, business/data |
| Rollback window decision | 15 | RTO, compatibility, owner approval |
| Cleanup inventory và execution | 20 | Dependency, retention, evidence, verification |
| Observability và runbook | 10 | Dashboard, alert, recovery procedure |
| Operations handover | 15 | Owner, access, escalation, acceptance |
| Audit và release closure | 5 | Record và retention |
| **Tổng** | **100** |  |

### 19.1. Điều kiện không đạt bắt buộc

Dù tổng điểm cao, capstone chưa đạt nếu:

- Xóa old artifact/pool khi rollback window còn mở mà không có phương án phục hồi được phê duyệt.
- Xóa hoặc contract dữ liệu khi consumer cũ còn hoạt động.
- Không có deployment report hoặc không xác định release identity.
- Không có người chịu trách nhiệm on-call.
- Temporary credential/public preview route còn mở ngoài policy.
- Không kiểm tra service health sau cleanup.
- Đánh dấu accepted khi mandatory gate fail hoặc thiếu bằng chứng.

### 19.2. Mức đánh giá

- 90–100: Có thể điều phối release closure và handover độc lập.
- 75–89: Đạt, còn một số follow-up không critical.
- 60–74: Cần bổ sung evidence hoặc cải thiện cleanup/handover.
- Dưới 60: Chưa chứng minh được khả năng đóng release an toàn.

## 20. Runbook hoàn tất release

### Trước khi cleanup

1. Xác nhận release ID và current artifact.
2. Kiểm tra deployment/traffic state.
3. Kiểm tra acceptance gates.
4. Xác nhận rollback window.
5. Kiểm tra data/API/event/session compatibility.
6. Liệt kê resource và dependency.
7. Xác nhận owner và retention.
8. Review cleanup plan.

### Trong cleanup

1. Dọn từng resource theo inventory.
2. Giữ artifact cần rollback/retention.
3. Drain và terminate compute cũ đúng trình tự.
4. Thu hồi route, flag và credential theo policy.
5. Chỉ contract schema sau approval riêng.
6. Kiểm tra service health sau từng checkpoint.
7. Ghi resource ID, timestamp và kết quả.

### Trong handover

1. Chuyển dashboard/alert/runbook.
2. Xác minh quyền truy cập người nhận.
3. Walkthrough incident và rollback.
4. Ghi known issues và owner.
5. Thu hồi quyền tạm của release operator nếu không còn cần.
6. Nhận xác nhận từ service owner/on-call.

### Sau handover

1. Xác minh alert routing.
2. Kiểm tra SLO trong observation window.
3. Cập nhật service inventory và cost.
4. Lưu report/evidence theo retention.
5. Đóng release/change record.
6. Theo dõi follow-up tới khi hoàn tất.

## 21. Tự đánh giá

Người học hoàn thành bài khi có thể chứng minh release mới đã được chấp nhận bằng evidence, rollback window được đóng theo policy, tài nguyên cũ được dọn dựa trên dependency/retention, và nhóm vận hành nhận đủ thông tin cùng quyền để chịu trách nhiệm.

**Sai lầm cần tránh:** coi deploy success là release acceptance; xóa image/ReplicaSet/Blue pool ngay khi traffic chuyển; thu hồi credential trước khi xác minh consumer; drop schema ngay sau backfill; dọn queue hoặc cache mà không hiểu side effect; đóng alert cùng lúc với cleanup; bàn giao dashboard mà người nhận không có quyền; và đóng change record khi follow-up chưa có owner.

Kết quả cuối cùng là một release có thể kiểm toán và vận hành: báo cáo chỉ ra điều gì đã xảy ra, acceptance gates có bằng chứng, rollback window được đóng có chủ đích, cleanup không phá dependency, và service owner có đủ dashboard, alert, runbook, access cùng escalation path để tiếp tục chịu trách nhiệm.

