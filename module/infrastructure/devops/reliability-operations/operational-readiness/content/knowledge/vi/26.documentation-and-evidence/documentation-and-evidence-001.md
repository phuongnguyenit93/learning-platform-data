# Xây dựng danh sách kiểm tra theo đặc điểm và mức quan trọng của dịch vụ

Một checklist vận hành dùng chung cho mọi dịch vụ thường bỏ sót những rủi ro đặc thù. API stateless có thể cần kiểm tra rate limit, authentication và khả năng chịu tải; database stateful cần chứng minh backup, restore, replication và tính nhất quán dữ liệu; worker bất đồng bộ cần theo dõi backlog, retry và dead-letter queue. Nếu áp dụng cùng một danh sách câu hỏi cho tất cả, nhóm có thể đánh dấu nhiều mục “đạt” nhưng vẫn chưa kiểm tra đúng điều có thể làm dịch vụ thất bại.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Danh sách kiểm tra (readiness checklist) cần được xây dựng từ đặc điểm kiến trúc, dữ liệu, traffic, dependency, mức độ quan trọng và cách dịch vụ được vận hành. Checklist tốt giúp đội ngũ biết điều gì bắt buộc, điều gì chỉ áp dụng trong một số trường hợp, ai xác minh và bằng chứng nào chứng minh tiêu chí đã đạt.

Bài học này hướng dẫn cách lập service profile, phân loại criticality, chuyển đặc điểm dịch vụ thành các mục kiểm tra, xác định applicability và evidence, xây dựng checklist theo từng miền vận hành, điều chỉnh theo các kiểu dịch vụ, quản lý trạng thái và ngoại lệ, rồi duy trì checklist theo vòng đời. Kết quả được dùng làm đầu vào cho Operational Readiness Review (ORR) để quyết định triển khai và bàn giao.

## 1. Checklist là công cụ chứng minh readiness

Checklist là tập hợp các câu hỏi hoặc tiêu chí có thể xác minh nhằm bảo đảm các điều kiện quan trọng đã được xem xét. Nó giúp giảm phụ thuộc vào trí nhớ, tạo tính nhất quán giữa các nhóm và làm rõ những điểm chưa được giải quyết.

Một checklist readiness có giá trị khi:

- Mỗi mục gắn với một yêu cầu, rủi ro hoặc kiểm soát cụ thể.
- Nội dung phù hợp với đặc điểm và mức quan trọng của dịch vụ.
- Người đọc hiểu điều kiện áp dụng và thế nào là đạt.
- Mỗi mục có owner hoặc vai trò xác minh.
- Bằng chứng có thể truy xuất và đủ mới.
- Các mục không áp dụng có lý do.
- Finding và ngoại lệ được theo dõi tới khi đóng hoặc được chấp nhận đúng thẩm quyền.

### Checklist không phải danh sách công việc hình thức

Một ô được đánh dấu hoàn tất không tự chứng minh kiểm soát hoạt động. Ví dụ:

- “Có backup” chưa chứng minh dữ liệu có thể restore.
- “Có dashboard” chưa chứng minh người trực tìm được nguyên nhân.
- “Có runbook” chưa chứng minh lệnh và quyền còn đúng.
- “Có on-call” chưa chứng minh primary/secondary có thể xử lý incident.
- “Có SLA vendor” chưa chứng minh SLO end-to-end được đáp ứng.

Mỗi mục cần chỉ rõ bằng chứng cần xem, phạm vi xác minh và tiêu chí chấp nhận. Nếu chỉ có lời xác nhận mà không có record phù hợp, hãy ghi trạng thái chưa được chứng minh.

### Checklist dùng ở những thời điểm nào?

- Trước khi đưa dịch vụ hoặc capability mới vào production.
- Trước một thay đổi lớn về kiến trúc, dữ liệu hoặc dependency.
- Khi mở rộng region, tenant, traffic hoặc business criticality.
- Trong lần review định kỳ về vận hành và độ tin cậy.
- Sau incident hoặc exercise phát hiện control gap.
- Khi thay đổi owner, mô hình support hoặc nhà cung cấp.

Checklist có thể có một phần nền tảng dùng chung và các phần bổ sung theo điều kiện. Không cần tạo một bản hoàn toàn mới cho mỗi release nếu service profile không đổi.

## 2. Lập service profile trước khi tạo checklist

Service profile mô tả những đặc điểm quyết định rủi ro và yêu cầu vận hành. Đây là đầu vào để chọn mục kiểm tra, không phải một tài liệu kiến trúc dài thay thế checklist.

### Business profile

Ghi nhận:

- Dịch vụ hỗ trợ capability hoặc hành trình nghiệp vụ nào.
- Nhóm người dùng, khách hàng, tenant hoặc hệ thống phụ thuộc.
- Tác động nếu dịch vụ ngừng hoạt động hoặc trả kết quả sai.
- Thời gian hoạt động cần thiết: 24/7, giờ hành chính hay theo batch window.
- Mùa cao điểm, thời hạn nghiệp vụ và thời gian chịu gián đoạn.
- Mục tiêu availability, latency, freshness và completion.
- Nghĩa vụ hợp đồng hoặc yêu cầu kiểm soát áp dụng.

### Architecture profile

Xác định:

- Stateless hay stateful.
- Synchronous request/response hay asynchronous event processing.
- Monolith, modular service hay distributed system.
- Một region hay nhiều region.
- Active-active, active-passive hay một failure domain.
- Database, cache, broker, object storage và external API.
- Control plane và data plane dependency.
- Cách deploy, scale, rollback và migrate.

### Data profile

Ghi:

- Loại dữ liệu và mức độ nhạy cảm.
- Dữ liệu có thể tái tạo hay không.
- Nguồn dữ liệu chuẩn và nơi lưu bản sao.
- Transaction, consistency và ordering requirement.
- Retention, deletion và data residency.
- RPO/RTO và cách xác minh recovery.
- Idempotency, replay và reconciliation requirement.

### Traffic và capacity profile

- Average, peak và burst traffic.
- Request size, concurrency và connection pattern.
- Batch window, queue arrival/completion rate.
- Seasonal growth và forecast.
- Quota, rate limit và capacity của dependency.
- Headroom khi mất node, zone hoặc region.

### Operational profile

- Service owner và dependency owner.
- On-call coverage, primary/secondary và escalation.
- SLI/SLO, dashboard và alert.
- Runbook, support channel và incident workflow.
- Routine maintenance và lifecycle.
- Release frequency, change window và rollback.
- Kỹ năng cần có và mức độ phụ thuộc vào chuyên gia.

### Security và compliance profile

- Public internet, partner network hay internal-only exposure.
- Authentication, authorization và privileged access.
- Secret, key, certificate và encryption.
- Audit logging và khả năng truy vết thay đổi.
- Threat model, security boundary và data classification.
- Control hoặc nghĩa vụ compliance có liên quan.

Service profile cần có owner và ngày cập nhật. Nếu profile không phản ánh kiến trúc hoặc workload hiện tại, checklist tạo ra từ profile đó cũng có thể sai.

## 3. Phân loại mức độ quan trọng của dịch vụ

Criticality thể hiện hậu quả khi dịch vụ hoặc chức năng không đáp ứng nhu cầu. Nó giúp xác định độ sâu kiểm tra, mức bằng chứng, tần suất review và thẩm quyền chấp nhận rủi ro.

### Các yếu tố đánh giá

- Business impact: giao dịch, doanh thu, hoạt động nội bộ hoặc nghĩa vụ thời hạn.
- Availability need: dịch vụ cần hoạt động liên tục hay có thể trì hoãn.
- Data impact: mất, sai, lộ hoặc không nhất quán dữ liệu.
- Security impact: quyền, danh tính, bí mật và bề mặt tấn công.
- Blast radius: số lượng service, tenant, region hoặc người dùng bị ảnh hưởng.
- Dependency centrality: số luồng critical phụ thuộc vào dịch vụ.
- Recoverability: thời gian và độ khó khôi phục.
- Substitutability: có dịch vụ hoặc quy trình thay thế không.
- Regulatory/contractual exposure: nghĩa vụ cần đáp ứng.
- Detectability: khả năng phát hiện lỗi trước khi hậu quả lan rộng.

### Tier tham khảo

| Tier | Đặc điểm | Kỳ vọng kiểm chứng |
|---|---|---|
| Tier 0 - Mission critical | Mất dịch vụ hoặc dữ liệu có thể gây tác động nghiêm trọng, lan rộng hoặc không thể đảo ngược | Bằng chứng sâu, recovery/failover exercise, owner và backup rõ, gate nghiêm ngặt |
| Tier 1 - High | Hỗ trợ nghiệp vụ quan trọng, downtime hoặc degradation gây ảnh hưởng đáng kể | SLI/SLO, alert, runbook, capacity và recovery được kiểm chứng |
| Tier 2 - Standard | Có thể chịu gián đoạn giới hạn hoặc có workaround phù hợp | Kiểm soát vận hành cơ bản và phương án phục hồi đã xác định |
| Tier 3 - Supporting | Tác động thấp, có thể trì hoãn hoặc tái tạo | Checklist gọn, owner và monitoring phù hợp |

Tên tier và ngưỡng phải theo policy của tổ chức. Không mặc định mọi module dùng cùng taxonomy hoặc cùng thời gian RTO.

### Không chỉ dùng một điểm số

Có thể dùng ma trận likelihood/impact hoặc score để sắp xếp, nhưng không nên để một điểm trung bình che giấu rủi ro mất dữ liệu hoặc bảo mật nghiêm trọng. Một service ít traffic vẫn có thể là Tier 0 nếu nó kiểm soát identity, key hoặc giao dịch tài chính.

### Criticality theo chức năng

Một service có thể có các capability với mức quan trọng khác nhau. Ví dụ:

- API tạo giao dịch: critical.
- Chức năng xuất báo cáo: standard.
- Analytics enrichment: supporting.

Khi đó checklist nên phân loại theo business journey hoặc capability, đồng thời giữ đánh giá tổng thể của service. Điều này giúp chọn degraded mode và thứ tự ưu tiên khi dependency lỗi.

### Rà soát tier

Đánh giá lại khi:

- Dịch vụ nhận thêm khách hàng hoặc workload critical.
- Dữ liệu mới có mức nhạy cảm cao hơn.
- Dịch vụ trở thành dependency của nhiều hệ thống.
- RTO/RPO hoặc SLO thay đổi.
- Kiến trúc chuyển sang multi-region hoặc thay đổi failure domain.
- Quy trình nghiệp vụ hoặc nghĩa vụ hợp đồng thay đổi.

Không giữ tier cũ chỉ vì dịch vụ đã được xếp hạng từ lúc khởi tạo.

## 4. Chuyển service profile thành các mục checklist

Mỗi đặc điểm trong profile cần dẫn tới câu hỏi kiểm chứng phù hợp. Cách làm này giúp tránh checklist chung chung và tránh bỏ sót điều kiện đặc thù.

### Mapping đặc điểm và câu hỏi

| Đặc điểm dịch vụ | Rủi ro cần xem xét | Mục kiểm tra có thể sinh ra |
|---|---|---|
| Public-facing API | Abuse, auth bypass, traffic spike | Rate limit, auth, WAF, SLO và alert được kiểm tra |
| Stateful database | Mất hoặc sai dữ liệu | Backup restore, consistency, RPO/RTO và access review |
| Async worker | Backlog, duplicate, retry storm | Oldest message age, DLQ, idempotency và replay procedure |
| Multi-region | Common-mode failure, failover không hoạt động | Failure-domain map, replication, failover/failback exercise |
| External vendor | Quota, outage, support chậm | SLA mapping, quota headroom, synthetic check và escalation |
| Sensitive data | Rò rỉ hoặc truy cập trái phép | Classification, encryption, retention, audit và deletion |
| High release frequency | Regression và rollback gap | Progressive delivery, automated gate và rollback rehearsal |
| Batch workload | Missed deadline và xử lý trùng | Batch window, restartability, checkpoint và reconciliation |
| Internal shared service | Blast radius rộng | Consumer inventory, capacity, change communication và support |

### Dùng điều kiện áp dụng

Mỗi mục có thể được đánh dấu:

- Always: áp dụng cho mọi service trong phạm vi.
- Conditional: chỉ áp dụng khi profile có đặc điểm tương ứng.
- Tier-based: yêu cầu khác nhau theo criticality.
- Event-triggered: cần kiểm tra sau một thay đổi hoặc sự kiện.
- Not applicable: không áp dụng và phải có lý do.

Ví dụ, kiểm tra multi-region failover chỉ áp dụng khi service thực sự triển khai nhiều region hoặc có yêu cầu failover liên vùng. Với service một region, cần kiểm tra phương án phục hồi phù hợp thay vì đánh dấu mục multi-region là pass.

### Tránh điều kiện mơ hồ

Không viết “nếu cần” mà không nêu ai quyết định và dựa trên dữ liệu nào. Hãy mô tả điều kiện:

- Nếu service lưu dữ liệu không thể tái tạo, yêu cầu restore test.
- Nếu service nhận request từ internet, yêu cầu kiểm tra authentication, rate limiting và abuse protection.
- Nếu dependency nằm trên critical path, yêu cầu mapping SLA/SLO và failure handling.
- Nếu service Tier 0 hoặc Tier 1, yêu cầu recovery evidence theo policy.

## 5. Thiết kế cấu trúc của một checklist item

Một checklist item tốt có thể được xác minh độc lập và truy vết tới rủi ro hoặc yêu cầu.

### Các trường nên có

- Item ID ổn định.
- Domain hoặc nhóm kiểm soát.
- Câu hỏi/tiêu chí cụ thể.
- Risk/requirement liên quan.
- Applicability rule.
- Criticality/tier áp dụng.
- Expected state hoặc acceptance criteria.
- Evidence type và evidence reference.
- Owner chịu trách nhiệm.
- Reviewer/approver nếu cần.
- Verification method.
- Frequency hoặc trigger.
- Status, finding và due date.

### Ví dụ một item hoàn chỉnh

| Trường | Giá trị minh họa |
|---|---|
| Item ID | REC-DB-01 |
| Domain | Backup and recovery |
| Câu hỏi | Có thể restore dữ liệu production-equivalent trong mục tiêu RTO/RPO đã duyệt không? |
| Applicability | Service có dữ liệu stateful không thể tái tạo |
| Tier | Tier 0/Tier 1 |
| Acceptance | Restore exercise đạt RTO/RPO và data validation pass |
| Evidence | Restore report, timestamp và reconciliation result |
| Owner | Data/service owner |
| Reviewer | Recovery/platform reviewer |
| Trigger | Trước production và sau thay đổi lớn về database/backup |

### Viết câu hỏi có thể trả lời bằng bằng chứng

Thay vì “Backup đã sẵn sàng chưa?”, hỏi:

- Backup có bao phủ đúng dataset và retention không?
- Job có cảnh báo khi thất bại không?
- Restore có được thực hiện trong môi trường phù hợp không?
- Dữ liệu sau restore có được xác minh không?
- RTO/RPO thực tế có đạt mục tiêu đã phê duyệt không?

Một câu hỏi có thể tách thành nhiều item nếu mỗi phần có owner, evidence hoặc tiêu chí khác nhau. Tránh gom nhiều kiểm soát vào một checkbox khiến một phần chưa đạt bị che khuất.

## 6. Các miền kiểm tra nền tảng

Mọi service production cần một bộ kiểm soát nền tảng, sau đó bổ sung mục theo profile và criticality.

### Ownership và service boundary

- [ ] Service owner và nhóm chịu trách nhiệm được xác định.
- [ ] Phạm vi service, capability và consumer được ghi rõ.
- [ ] Dependency critical có owner và contact.
- [ ] Primary/secondary on-call và escalation path được công bố.
- [ ] Quyền production và backup owner phù hợp với vai trò.
- [ ] Ranh giới trách nhiệm giữa service, platform và vendor được ghi rõ.

### SLI/SLO và business outcome

- [ ] Hành trình nghiệp vụ critical có SLI phù hợp.
- [ ] SLO có target, measurement window và owner.
- [ ] Error budget hoặc cách xử lý khi SLO suy giảm được xác định.
- [ ] Latency, error, availability và freshness được đo theo nhu cầu.
- [ ] Mục tiêu có thể truy xuất tới dashboard hoặc report.

### Architecture và dependency

- [ ] Architecture/dependency map phản ánh triển khai hiện tại.
- [ ] Critical path và failure domain được xác định.
- [ ] Timeout, retry, circuit breaker và fallback có thiết kế phù hợp.
- [ ] Contract/schema compatibility được kiểm soát.
- [ ] Vendor SLA, quota và support được đối chiếu khi có dependency bên ngoài.

### Capacity và performance

- [ ] Average, peak, burst và growth forecast được ghi nhận.
- [ ] Headroom và quota phù hợp với workload.
- [ ] Performance test bao phủ hành trình critical.
- [ ] Saturation, queue và dependency bottleneck có metric.
- [ ] Kịch bản tăng tải hoặc mất một phần capacity được xem xét.

### Observability và alerting

- [ ] Dashboard có owner và chỉ số cần cho triage.
- [ ] Alert gắn với tác động hoặc hành động cụ thể.
- [ ] Routing tới đúng primary/secondary.
- [ ] Alert có runbook link và severity.
- [ ] Log/metric/trace có thể liên kết theo request hoặc correlation ID.
- [ ] Health của telemetry pipeline được theo dõi.

### Incident response và support

- [ ] Incident declaration, commander và escalation được định nghĩa.
- [ ] Runbook xử lý failure mode quan trọng có sẵn.
- [ ] On-call đã walkthrough hoặc exercise phù hợp.
- [ ] Handoff và communication template có thể truy cập.
- [ ] Vendor/support contact được xác minh nếu áp dụng.
- [ ] PIR và corrective action workflow có owner.

### Security và audit

- [ ] Authentication/authorization theo least privilege.
- [ ] Secret/key/certificate có owner, rotation và expiry monitoring.
- [ ] Data classification, encryption và retention được xác định.
- [ ] Audit log bao phủ thao tác critical.
- [ ] Production access, break-glass và review quyền có bằng chứng.
- [ ] Security incident path và notification được xác định.

### Data protection và recovery

- [ ] Backup scope, frequency và retention đáp ứng yêu cầu.
- [ ] Restore có thể thực hiện và được kiểm chứng.
- [ ] RTO/RPO được phê duyệt và đo bằng exercise.
- [ ] Replication, consistency và reconciliation được xem xét.
- [ ] Rollback/failover/failback có điều kiện và owner.

### Release và change

- [ ] Artifact/configuration có version và traceability.
- [ ] Change approval và maintenance window phù hợp.
- [ ] Migration tương thích hoặc có recovery strategy.
- [ ] Progressive rollout/canary có guardrail khi phù hợp.
- [ ] Rollback trigger và người có quyền quyết định rõ.
- [ ] Post-deployment validation được xác định.

### Documentation và evidence

- [ ] Runbook/SOP có owner, version và ngày kiểm chứng.
- [ ] Service catalog và dependency reference cập nhật.
- [ ] Evidence có source, timestamp, scope và quyền truy cập.
- [ ] Finding và exception có owner, due date và review date.
- [ ] Tài liệu lỗi thời được đánh dấu và dẫn tới bản hiện hành.

## 7. Bổ sung mục theo kiểu dịch vụ

Checklist nền tảng không thay thế các mục riêng theo kiến trúc. Dưới đây là những câu hỏi cần cân nhắc theo từng kiểu service.

### Stateless API/service

- [ ] Request validation và error mapping được kiểm tra.
- [ ] Authentication, authorization và rate limit phù hợp exposure.
- [ ] Timeout/cancellation và retry không vượt end-to-end deadline.
- [ ] Autoscaling có metric, giới hạn và behavior khi scale chậm.
- [ ] Readiness/liveness probe phản ánh trạng thái đúng.
- [ ] Deployment có canary/rollback hoặc phương án phục hồi.
- [ ] API compatibility và deprecation được quản lý.

### Stateful service/database

- [ ] Data ownership và source of truth được xác định.
- [ ] Backup bao phủ dữ liệu, metadata và cấu hình cần phục hồi.
- [ ] Restore test có data integrity check.
- [ ] Replication lag và failover behavior được quan sát.
- [ ] Migration có compatibility/rollback hoặc roll-forward plan.
- [ ] Encryption, key ownership và access review được kiểm tra.
- [ ] RPO/RTO thực tế được so sánh với mục tiêu.

### Asynchronous worker/message consumer

- [ ] Arrival rate, completion rate, backlog và oldest age được đo.
- [ ] Consumer lag và partition/concurrency capacity được theo dõi.
- [ ] Retry có backoff, jitter, limit và poison-message handling.
- [ ] Idempotency và duplicate handling được kiểm chứng.
- [ ] DLQ có owner, alert và quy trình replay.
- [ ] Backpressure và behavior khi dependency chậm được test.
- [ ] Message ordering, retention và replay window được hiểu rõ.

### Batch/data processing

- [ ] Batch window và business deadline được ghi rõ.
- [ ] Checkpoint, restart và partial completion có behavior xác định.
- [ ] Re-run không tạo duplicate hoặc sai dữ liệu.
- [ ] Input completeness và output reconciliation được kiểm tra.
- [ ] Data volume growth và processing capacity được dự báo.
- [ ] Lỗi một phần có thể retry hoặc resume an toàn.
- [ ] Người chịu trách nhiệm xác nhận kết quả nghiệp vụ.

### Multi-region/distributed service

- [ ] Region/failure domain và dependency chung được lập bản đồ.
- [ ] Replication consistency và lag được đo.
- [ ] Failover/failback đã được diễn tập.
- [ ] Capacity ở region còn lại đủ cho workload dự kiến.
- [ ] DNS/traffic routing và health decision được kiểm chứng.
- [ ] Split-brain, duplicate processing và data conflict được xem xét.
- [ ] Recovery khi mất control plane hoặc identity path có phương án.

### Public-facing service

- [ ] Threat model và attack surface được review.
- [ ] WAF, DDoS/rate limiting và abuse controls phù hợp.
- [ ] TLS/certificate và security headers được kiểm tra.
- [ ] Authentication, session và access logging được xác minh.
- [ ] Privacy/data handling và incident communication được chuẩn bị.
- [ ] Synthetic checks đại diện cho hành trình người dùng.

### Integration với SaaS/vendor

- [ ] SLA được đối chiếu với SLO end-to-end.
- [ ] Quota, rate limit, burst và support entitlement được xác nhận.
- [ ] Vendor status và synthetic monitoring có owner.
- [ ] Credential/certificate rotation được kiểm tra.
- [ ] Vendor outage, timeout và throttling có degraded mode.
- [ ] Data export, reconciliation và exit/migration path được xem xét.

Chỉ đưa các mục phù hợp vào checklist instance. Mục theo kiểu service khác có thể nằm trong thư viện dùng chung nhưng phải được đánh dấu không áp dụng với rationale, thay vì để người thực hiện tự đoán.

## 8. Điều chỉnh độ sâu theo criticality

Tier quyết định mức bằng chứng, mức độc lập của reviewer, tần suất và loại exercise cần thiết.

| Miền kiểm soát | Tier 0 | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|---|
| Ownership/on-call | Primary, secondary, escalation và backup đã thực hành | Owner/on-call rõ, backup phù hợp | Owner và support path | Owner hoặc support contact |
| SLI/SLO | SLI theo critical journey, error budget và review | SLI/SLO cho chức năng quan trọng | Metric health cơ bản | Metric phù hợp nhu cầu |
| Recovery | Restore/DR/failover exercise theo policy | Restore và recovery test | Backup/recovery plan được xác minh | Phương án tái tạo/khôi phục phù hợp |
| Resilience | Failure scenario và blast radius test | Dependency failure test | Timeout/fallback cơ bản | Rủi ro chính được xác định |
| Security | Review sâu, audit và access evidence | Access/security control được kiểm tra | Baseline security | Baseline theo exposure |
| Change/release | Gate, progressive rollout và rollback exercise | Change/rollback evidence | Change procedure | Quy trình phù hợp rủi ro |
| Evidence review | Reviewer độc lập và evidence chi tiết | Review theo domain | Owner/reviewer xác nhận | Evidence cơ bản có thể truy xuất |

Bảng này là khung tham khảo, không thay thế policy. Security, privacy hoặc data-protection requirement có thể bắt buộc ở mọi tier tùy exposure và loại dữ liệu.

### Must-have và conditional

- **Must-have:** luôn phải đạt cho service hoặc tier được chỉ định.
- **Conditional:** chỉ áp dụng khi điều kiện profile đúng.
- **Recommended:** cải thiện readiness nhưng không phải gate mặc định.
- **Exception-controlled:** có thể không đạt chỉ khi risk acceptance được phê duyệt.

Gắn nhãn rõ để tránh nhầm một mục khuyến nghị với gate bắt buộc hoặc ngược lại.

## 9. Đánh giá applicability và xử lý Not Applicable

Not Applicable (N/A) là kết luận có căn cứ rằng mục kiểm tra không thuộc phạm vi dịch vụ. Nó không phải cách bỏ qua mục khó hoặc chưa có evidence.

### Điều kiện để đánh dấu N/A

- Điều kiện kích hoạt của item không tồn tại trong service profile.
- Không có dependency hoặc capability tương ứng.
- Ranh giới trách nhiệm đã xác nhận không thuộc service.
- Có lý do kỹ thuật/nghiệp vụ có thể kiểm tra.
- Owner hoặc reviewer xác nhận theo policy.

### Ví dụ

- Multi-region failover: N/A nếu service chỉ triển khai một region và recovery strategy được đánh giá theo mô hình đó; không được dùng N/A để bỏ qua recovery plan.
- DLQ: N/A nếu service không xử lý message queue; nếu có queue nhưng không dùng DLQ, cần đánh giá cách xử lý message lỗi thay thế.
- Public WAF: N/A nếu service không public-facing và không có ingress exposure tương đương; vẫn phải kiểm tra access boundary nội bộ.
- Data restore: không N/A chỉ vì dữ liệu được lưu ở managed database; vẫn cần hiểu trách nhiệm restore và tính nhất quán.

### N/A record

Ghi:

- Item ID.
- Lý do không áp dụng.
- Service profile field làm căn cứ.
- Người xác nhận.
- Ngày xác nhận.
- Điều kiện khiến item trở thành applicable trong tương lai.

Nếu kiến trúc thay đổi làm điều kiện xuất hiện, item phải được kích hoạt trong lần review tiếp theo.

## 10. Định nghĩa trạng thái và quy tắc pass/fail

Trạng thái phải phân biệt việc đã làm, kết quả kiểm chứng và quyết định chấp nhận rủi ro.

| Trạng thái | Ý nghĩa |
|---|---|
| Not Started | Chưa thực hiện |
| In Progress | Đang thu thập hoặc xác minh |
| Pass | Tiêu chí đạt và có evidence phù hợp |
| Fail | Tiêu chí không đạt |
| Blocked | Không thể xác minh do prerequisite/dependency |
| Inconclusive | Evidence hoặc kết quả chưa đủ rõ |
| N/A | Không áp dụng, có rationale và người xác nhận |
| Accepted Risk | Chưa đạt nhưng được chấp nhận theo thẩm quyền, có mitigation và expiry |

### Quy tắc Pass

Chỉ dùng Pass khi:

- Đúng service, environment và version.
- Điều kiện test hoặc review được ghi rõ.
- Kết quả đáp ứng acceptance criteria.
- Evidence có thể truy xuất và đủ mới.
- Owner/reviewer cần thiết đã xác nhận.

### Blocked không phải Pass

Nếu vendor sandbox không sẵn sàng hoặc thiếu quyền để test recovery, mục đó là Blocked. Cần ghi rủi ro, phương án thay thế, owner và ngày xử lý. Không chuyển sang Pass chỉ vì không quan sát thấy lỗi.

### Accepted Risk không phải Pass

Giữ riêng kết quả kiểm chứng và quyết định kinh doanh. Một mục Fail được chấp nhận có điều kiện vẫn phải thể hiện residual risk, người phê duyệt, mitigation và ngày hết hạn.

### Checklist gate

Một số item là release gate:

- Critical business journey không hoạt động.
- Data integrity hoặc recovery gate không đạt.
- Security control bắt buộc thiếu.
- Không có owner/on-call cho dịch vụ critical.
- Alert hoặc incident response không thể phát hiện/xử lý failure quan trọng.
- Capacity hoặc dependency không đáp ứng workload mục tiêu.

Gate cần được định nghĩa trước khi review. Không tạo gate mới hoặc thay đổi tiêu chí sau khi đã thấy kết quả chỉ để làm quyết định thuận lợi hơn.

## 11. Xác định evidence cho từng mục

Evidence cần chứng minh đúng điều được hỏi. Chọn nguồn phù hợp với loại kiểm soát và mức criticality.

### Loại evidence

- Configuration/IaC: trạng thái cấu hình, policy, role và resource.
- Test report: functional, integration, load, resilience và security test.
- Exercise record: restore, failover, rollback, on-call và runbook walkthrough.
- Telemetry: SLI/SLO, dashboard, alert, log, trace và capacity trend.
- Operational record: lịch trực, ownership, change, maintenance và incident.
- Contract/vendor evidence: SLA, quota, support plan và maintenance terms.
- Approval/attestation: sign-off, risk acceptance và exception.
- Inventory/document: architecture, dependency, runbook, service catalog và data classification.

### Metadata của evidence

Mỗi evidence reference nên ghi:

- Evidence ID hoặc link ổn định.
- Item/criterion được hỗ trợ.
- Nguồn tạo và thời điểm.
- Service, environment, region và version.
- Người tạo và reviewer.
- Phạm vi, phương pháp và kết quả.
- Classification, quyền truy cập và retention.
- Hạn hiệu lực hoặc ngày cần kiểm tra lại.

### Đánh giá độ tin cậy

Hỏi:

- Evidence có đến từ nguồn có thẩm quyền không?
- Có đúng service/version đang đánh giá không?
- Có timestamp và scope không?
- Có thể lặp lại hoặc kiểm tra độc lập không?
- Có bị thay đổi ngoài kiểm soát không?
- Có còn hiệu lực sau thay đổi gần đây không?

Một screenshot dashboard không có khoảng thời gian, filter hoặc service identity có thể không đủ. Ưu tiên report và record có metadata, giữ link tới nguồn gốc.

### Evidence nhạy cảm

Không đưa secret, token, dữ liệu cá nhân hoặc raw production payload vào checklist dùng chung. Dùng reference tới kho evidence có kiểm soát truy cập, che dữ liệu và tuân thủ retention. Người review cần có quyền xem đủ để xác minh.

## 12. Phân công owner và reviewer cho checklist

Checklist không có owner dễ trở thành tài liệu không ai cập nhật. Mỗi miền cần có người chịu trách nhiệm và đường escalation khi mục chưa đạt.

### Vai trò

- Checklist coordinator: quản lý cấu trúc, phiên bản và tiến độ.
- Service owner: xác nhận profile, scope và readiness tổng thể.
- Domain owner: chịu trách nhiệm các mục thuộc database, security, platform, network hoặc data.
- Executor: thu thập evidence hoặc thực hiện kiểm tra.
- Reviewer: xác minh kết quả và tính phù hợp của evidence.
- Approver: chấp nhận exception hoặc residual risk theo thẩm quyền.
- ORR chair/go-no-go authority: sử dụng kết quả để ra quyết định.

### Một item có một accountable owner

Có thể có nhiều contributor nhưng mỗi item cần một owner accountable. Ví dụ:

| Domain | Accountable owner | Evidence contributor | Reviewer |
|---|---|---|---|
| SLI/SLO | Service owner | SRE/observability | Reliability reviewer |
| Database recovery | Data owner | DBA/recovery operator | Recovery reviewer |
| IAM/security | System/security owner | IAM administrator | Security reviewer |
| Vendor dependency | Dependency owner | Procurement/vendor manager | Service owner |
| On-call/runbook | Operations owner | Primary/secondary | SRE lead |

### Chuyển giao ownership

Khi team hoặc vai trò thay đổi:

- Xác định owner mới.
- Chuyển link, context và open findings.
- Xác nhận quyền truy cập evidence.
- Cập nhật service profile và checklist.
- Ghi ngày chuyển giao.

Không chỉ thay tên trong một bảng mà bỏ qua việc bàn giao trách nhiệm và kiến thức.

## 13. Tổ chức checklist theo giai đoạn và trigger

Checklist có thể được chia thành các bộ nhỏ để người thực hiện dùng đúng lúc, trong khi vẫn tổng hợp được trạng thái readiness toàn dịch vụ.

### Pre-production checklist

Kiểm tra ownership, architecture, SLI/SLO, capacity, dependency, security, recovery, alert, runbook, on-call và release gate trước lần triển khai đầu tiên.

### Release/change checklist

Kích hoạt khi có thay đổi ảnh hưởng tới:

- Schema/data migration.
- Authentication/authorization.
- Network, DNS hoặc certificate.
- Runtime/platform version.
- Dependency/vendor API.
- Capacity, scaling hoặc topology.
- Rollback/recovery behavior.

Không cần chạy lại mọi mục cho mỗi release. Dùng change impact assessment để xác định các item cần kiểm tra lại, nhưng vẫn chạy regression/gate đã được policy yêu cầu.

### Periodic operations checklist

Theo lịch phù hợp:

- Backup/restore verification.
- Access review.
- Certificate/secret expiry.
- Capacity/quota review.
- Alert/runbook verification.
- Dependency/vendor review.
- Maintenance và lifecycle.
- On-call skill/coverage review.

### Incident follow-up checklist

Sau incident hoặc exercise:

- Cập nhật risk profile nếu phát hiện rủi ro mới.
- Kiểm tra runbook và alert có cần sửa không.
- Xác định evidence hoặc telemetry còn thiếu.
- Tạo corrective action có owner và deadline.
- Theo dõi action tới khi verification hoàn tất.

### Trigger-based review

Không chờ đến kỳ định kỳ nếu:

- Service được nâng criticality.
- Thay đổi data classification.
- Thêm dependency trên critical path.
- Mở rộng traffic, region hoặc tenant.
- Có incident lớn hoặc near miss.
- Vendor thay SLA, quota hoặc support model.
- Owner hoặc on-call model thay đổi.

## 14. Quản lý finding, exception và residual risk

Checklist phải là công cụ quản lý gap, không chỉ báo cáo tỷ lệ hoàn thành.

### Finding record

Một finding cần có:

- Finding ID và checklist item liên quan.
- Mô tả trạng thái thực tế và expected state.
- Evidence và mức độ chắc chắn.
- Impact/risk và phạm vi.
- Mitigation hiện tại.
- Owner, priority và due date.
- Acceptance criteria cho việc khắc phục.
- Reviewer và evidence đóng finding.

### Phân loại finding

- Critical: có thể ngăn go-live hoặc yêu cầu giảm thiểu ngay.
- High: cần xử lý trước khi mở rộng production hoặc theo hạn ngắn.
- Medium: có workaround và kế hoạch xử lý.
- Low: cải thiện có thể lên backlog.

Phân loại phải theo risk policy. Một thiếu sót ở audit log hoặc data recovery có thể nghiêm trọng dù không ảnh hưởng availability ngay lập tức.

### Exception và risk acceptance

Nếu không thể đáp ứng item:

1. Ghi lý do và điều kiện hiện tại.
2. Đánh giá likelihood, impact và residual risk.
3. Xác định mitigation hoặc guardrail.
4. Chỉ định người chấp nhận rủi ro đúng thẩm quyền.
5. Đặt expiry/review date.
6. Ghi điều kiện cần đóng exception.

Không để exception vĩnh viễn chỉ vì đã được chấp nhận trong một ORR trước đó. Khi hết hạn hoặc profile thay đổi, phải review lại.

## 15. Quản lý phiên bản và vòng đời checklist

Checklist là tài sản vận hành cần được duy trì cùng kiến trúc và service profile.

### Metadata checklist

Nên có:

- Checklist ID và title.
- Service/profile hoặc template áp dụng.
- Version và status.
- Criticality tier.
- Owner/coordinator.
- Reviewer/approver.
- Created/updated date.
- Last verified date và next review due.
- Source policy/standard.
- Changelog.

### Khi nào cần cập nhật?

- Service profile hoặc criticality thay đổi.
- Có incident hoặc exercise phát hiện mục thiếu.
- Control/policy hoặc SLO thay đổi.
- Thêm/bỏ dependency hoặc data flow.
- Vendor contract, quota hoặc support thay đổi.
- Runbook hoặc kiến trúc được cập nhật.
- ORR finding lặp lại cho thấy checklist chưa đủ rõ.

### Quản lý template và instance

Phân biệt:

- **Template:** bộ câu hỏi chuẩn có applicability rule và tier.
- **Service instance:** checklist đã áp dụng cho một service/version cụ thể.
- **Review instance:** một lần thực hiện checklist tại một thời điểm.

Không ghi kết quả service cụ thể trực tiếp vào template dùng chung. Mỗi lần review cần lưu instance và evidence riêng để giữ lịch sử.

### Không làm mới ngày kiểm chứng bằng sửa hình thức

Ngày updated có thể thay đổi khi sửa câu chữ; last verified date chỉ thay đổi khi nội dung và điều kiện liên quan đã được kiểm chứng. Nếu sửa acceptance criteria hoặc applicability, cần review tác động tới các instance đang mở.

## 16. Tự động hóa việc sinh và duy trì checklist

Tự động hóa có thể giảm việc sao chép và phát hiện mục bị thiếu, nhưng cần giữ quyền quyết định và trách nhiệm ở owner.

### Nguồn dữ liệu có thể dùng

- Service catalog và ownership registry.
- Architecture/dependency inventory.
- Data classification và security profile.
- Deployment platform và runtime inventory.
- SLI/SLO catalog.
- CMDB hoặc resource inventory.
- Vendor/contract register.
- Risk register và incident history.

### Quy tắc sinh checklist

- Tạo mục nền tảng cho mọi service.
- Thêm mục theo architecture pattern.
- Thêm hoặc nâng mức kiểm tra theo criticality.
- Thêm security/data controls theo exposure và classification.
- Thêm dependency/vendor controls theo critical path.
- Thêm event-triggered items khi có change/incident.
- Đánh dấu item conditional và lưu rationale khi không áp dụng.

### Kiểm soát automation

- Ghi nguồn và thời điểm dữ liệu profile.
- Có owner xác nhận dữ liệu đầu vào.
- Không tự suy diễn criticality từ tên service.
- Không tự đánh dấu Pass chỉ vì metadata tồn tại.
- Không tự đóng finding khi ticket chuyển trạng thái.
- Ghi version của template và rule sinh checklist.
- Giữ lịch sử khi rule hoặc profile thay đổi.

Automation có thể gợi ý item hoặc tạo task; owner vẫn phải xác nhận applicability, evidence và risk decision.

## 17. Ví dụ: xây dựng checklist cho Order Service

Giả sử Order Service nhận request từ internet, tạo đơn, gọi payment provider, lưu database và publish event cho inventory/notification worker. Dịch vụ chạy production 24/7, dữ liệu giao dịch cần đối soát và payment là dependency critical.

### Service profile rút gọn

| Thuộc tính | Đặc điểm |
|---|---|
| Business criticality | Cao; ảnh hưởng trực tiếp tới tạo đơn và thanh toán |
| Exposure | Public API |
| Architecture | API stateless kết hợp database stateful và async worker |
| Data | Transaction cần consistency và reconciliation |
| Dependency | Payment vendor, database, broker, inventory service |
| Traffic | Peak theo chiến dịch, có burst |
| Recovery | Cần restore dữ liệu và xử lý lại event an toàn |
| Operations | 24/7 on-call, primary/secondary |

### Checklist được sinh ra

| Item | Vì sao áp dụng | Evidence |
|---|---|---|
| Public API authentication/rate limit | API public-facing | Security test và gateway config |
| Payment SLI/timeout budget | Payment trên critical path | SLI dashboard và dependency test |
| Database backup/restore | Transaction stateful | Restore exercise và reconciliation |
| Queue oldest age/DLQ | Xử lý bất đồng bộ | Dashboard, alert simulation và DLQ runbook |
| Idempotency/replay | Có retry và event replay | Duplicate/replay test |
| Peak/burst capacity | Traffic theo chiến dịch | Load test và quota report |
| Vendor support/escalation | Payment dependency critical | Contract/support record và contact test |
| Primary/secondary on-call | Dịch vụ 24/7 | Schedule và handoff exercise |
| Rollback/migration compatibility | Release có thể thay schema | Migration/rollback rehearsal |
| Audit change traceability | Thay đổi production ảnh hưởng giao dịch | Audit event và change reference |

### Mục không áp dụng

Nếu Order Service chỉ triển khai một region, mục multi-region failover có thể N/A cho instance hiện tại, nhưng checklist vẫn cần mục backup/restore và phương án phục hồi trong failure domain hiện có. Nếu sau này mở region thứ hai, service profile thay đổi và checklist phải kích hoạt các mục replication, failover, failback và common-mode failure.

### Kết quả ORR

Giả sử functional journey pass nhưng restore exercise chưa chứng minh được RPO. Checklist phải giữ recovery item ở trạng thái Fail hoặc Inconclusive theo evidence, tạo finding và xác định quyết định go/no-go. Không để tổng tỷ lệ hoàn thành cao che khuất một gate dữ liệu critical.

## 18. Mẫu checklist template và review instance

Ví dụ YAML dưới đây minh họa cách lưu template tách biệt với kết quả của một lần review:

~~~yaml
checklist_template:
  id: "ORR-SERVICE-BASELINE"
  title: "Operational readiness baseline"
  version: "1.2.0"
  owner: "reliability-governance"
  domains:
    - id: "OWN"
      items:
        - id: "OWN-01"
          question: "Service owner và dependency owner đã được xác định chưa?"
          applicability: "always"
          tiers: ["tier-0", "tier-1", "tier-2", "tier-3"]
          evidence_type: "service-catalog"
          acceptance: "Owner và contact hiện hành có thể truy xuất"
    - id: "REC"
      items:
        - id: "REC-01"
          question: "Restore có đạt RTO/RPO đã phê duyệt không?"
          applicability: "stateful-data"
          tiers: ["tier-0", "tier-1"]
          evidence_type: "restore-exercise"
          acceptance: "Restore và data validation đạt mục tiêu"

review_instance:
  id: "ORR-ORDER-2026-12"
  service: "order-service"
  profile_version: "3.1"
  checklist_version: "1.2.0"
  criticality: "tier-1"
  reviewer: "operations-reviewer"
  reviewed_at: "2026-12-01"
  items:
    - item_id: "OWN-01"
      status: "pass"
      evidence_ref: "SERVICE-CATALOG-ORDER"
      owner: "order-service-owner"
    - item_id: "REC-01"
      status: "inconclusive"
      evidence_ref: "RESTORE-EXERCISE-ORDER-07"
      finding_id: "F-ORR-014"
~~~

Các ID, tên role và ngày là ví dụ. Trong hệ thống thực tế, evidence reference phải trỏ tới record có thể truy xuất; không dùng chuỗi minh họa làm bằng chứng đã tồn tại.

## 19. Đọc kết quả checklist và đưa ra quyết định ORR

ORR không chỉ đếm số mục Pass. Người review cần xem các gate, mức criticality, residual risk, chất lượng evidence và khả năng vận hành thực tế.

### Cách tổng hợp

- Tổng số item applicable.
- Số Pass, Fail, Blocked, Inconclusive và N/A.
- Số finding theo risk tier.
- Các gate bắt buộc chưa đạt.
- Evidence quá hạn hoặc không truy cập được.
- Exception/Accepted Risk đang có hiệu lực.
- Owner và due date của action mở.
- Thay đổi profile kể từ lần review trước.

### Quyết định

- **Go:** các gate đạt, evidence đủ và residual risk trong ngưỡng được chấp nhận.
- **No-go:** gate critical fail, evidence thiết yếu thiếu hoặc không có phương án kiểm soát rủi ro.
- **Conditional go:** chỉ khi policy cho phép, phạm vi rollout được giới hạn, guardrail/rollback rõ và người có thẩm quyền chấp nhận.

Conditional go không được dùng để bỏ qua yêu cầu bắt buộc về bảo mật, dữ liệu hoặc nghĩa vụ hợp đồng. Mọi điều kiện cần có owner, thời hạn và trigger dừng/mở rộng.

### Người chịu trách nhiệm

Ghi:

- Service owner.
- Domain reviewer.
- ORR chair/go-no-go authority.
- Risk approver cho ngoại lệ.
- Ngày và phiên bản checklist được dùng.
- Quyết định cùng điều kiện và evidence tham chiếu.

## 20. Bằng chứng cần có trong Operational Readiness Review

ORR cần chứng minh checklist được xây dựng từ service profile và criticality, có tính áp dụng rõ ràng, được xác minh bằng evidence và có cơ chế quản lý gap.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Service profile | Business, architecture, data, traffic, dependency và operations |
| Criticality assessment | Tier, rationale, impact và owner phê duyệt |
| Checklist template | Item ID, domain, applicability, tier và acceptance criteria |
| Service checklist instance | Mục được chọn, trạng thái và owner |
| Evidence register | Source, timestamp, version, scope và quyền truy cập |
| N/A/exception record | Rationale, approver, mitigation và expiry |
| Finding/action register | Risk, owner, priority, due date và verification |
| Checklist version history | Template/rule thay đổi và ngày kiểm chứng |
| Review sign-off | Reviewer, ORR authority và quyết định |
| Trigger/review policy | Khi nào checklist phải được chạy lại |

### Câu hỏi ORR

- Service profile có phản ánh kiến trúc, dữ liệu, traffic và dependency hiện tại không?
- Criticality tier có rationale và được owner xác nhận không?
- Checklist có mục nền tảng và mục đặc thù theo service pattern không?
- Mỗi item có applicability, acceptance criteria và evidence type không?
- Tier cao có mức kiểm chứng và reviewer phù hợp không?
- N/A có lý do và người xác nhận không?
- Blocked/Fail/Inconclusive có finding và action không?
- Evidence có đúng service/version, đủ mới và truy xuất được không?
- Exception có approver, mitigation và expiry không?
- Checklist có được cập nhật khi profile, release hoặc incident thay đổi không?
- Go/no-go decision có xem các gate critical thay vì chỉ nhìn tỷ lệ Pass không?

## 21. Checklist xây dựng và duy trì checklist readiness

Khi tạo hoặc cập nhật checklist cho một service:

- [ ] Thu thập business, architecture, data, traffic, dependency và operational profile.
- [ ] Xác định exposure, security boundary và nghĩa vụ liên quan.
- [ ] Đánh giá criticality theo impact, recovery, data và blast radius.
- [ ] Chỉ định owner cho service profile và checklist.
- [ ] Chọn các mục nền tảng áp dụng cho mọi service.
- [ ] Thêm mục theo architecture pattern và dependency.
- [ ] Điều chỉnh độ sâu theo criticality tier.
- [ ] Gắn mỗi item với risk/requirement và acceptance criteria.
- [ ] Xác định applicability rule và điều kiện N/A.
- [ ] Chỉ rõ evidence type, source, timestamp và owner.
- [ ] Phân biệt Pass, Fail, Blocked, Inconclusive, N/A và Accepted Risk.
- [ ] Xác định gate và thẩm quyền go/no-go.
- [ ] Tạo finding/action workflow cho mục chưa đạt.
- [ ] Review checklist với service/domain owner.
- [ ] Lưu version, last verified và next review date.
- [ ] Định nghĩa trigger cập nhật sau release, incident hoặc thay đổi profile.
- [ ] Kiểm tra instance thực tế trước khi đưa checklist vào ORR.

## 22. Những sai lầm thường gặp

### Dùng một checklist giống nhau cho mọi service

Hậu quả là bỏ sót kiểm soát cho database, queue, public API hoặc multi-region. Hãy dùng baseline cộng với module theo profile và tier.

### Đánh giá criticality chỉ dựa trên số người dùng

Một hệ thống nội bộ ít người dùng vẫn có thể kiểm soát identity, key hoặc dữ liệu trọng yếu. Đánh giá theo business impact, data, dependency và recoverability.

### Checklist có câu hỏi nhưng không có tiêu chí đạt

Người thực hiện có thể diễn giải khác nhau. Viết expected state, ngưỡng và evidence type rõ ràng.

### Đánh dấu N/A để giảm số mục chưa đạt

N/A phải có applicability rationale và reviewer. Mục khó kiểm chứng cần là Blocked hoặc Inconclusive.

### Đếm checkbox thay cho xem rủi ro

Một gate critical fail không thể được bù bằng nhiều mục low-risk pass. Tổng hợp theo risk và gate.

### Chỉ kiểm tra tài liệu tồn tại

Runbook, backup policy và dashboard phải được kiểm chứng trong phạm vi phù hợp. Sự tồn tại của file không chứng minh quy trình hoạt động.

### Checklist không được cập nhật

Release, incident, vendor deprecation và thay đổi criticality có thể làm checklist lỗi thời. Dùng trigger-based review và quản lý version.

## Kết luận

Checklist readiness có chất lượng bắt đầu từ service profile và đánh giá criticality. Các đặc điểm về business, kiến trúc, dữ liệu, traffic, dependency, exposure và cách vận hành quyết định mục nào phải có, điều kiện nào kích hoạt và bằng chứng nào đủ để xác nhận.

Kết hợp baseline chung với mục theo service pattern và criticality giúp checklist vừa nhất quán vừa phản ánh rủi ro thực tế. Khi mỗi item có applicability, acceptance criteria, owner và evidence; N/A/exception được giải thích; finding được theo dõi; và template được cập nhật theo thay đổi, ORR có thể dùng checklist để đưa ra quyết định triển khai và bàn giao dựa trên bằng chứng.
