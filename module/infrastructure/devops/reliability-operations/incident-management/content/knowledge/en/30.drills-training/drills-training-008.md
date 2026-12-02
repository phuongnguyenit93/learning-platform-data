# Diễn tập rollback, failover và xác nhận phục hồi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt rollback, roll-forward, failover, failback, restore và recovery verification.
- Xác định mục tiêu, phạm vi, giả định, quyền hạn và điều kiện an toàn trước khi diễn tập.
- Chọn loại diễn tập phù hợp: tabletop, simulation, sandbox, staging, game day hoặc production exercise có kiểm soát.
- Thiết kế rollback plan cho ứng dụng, cấu hình, feature flag, database schema và infrastructure.
- Đánh giá compatibility giữa phiên bản hiện tại, phiên bản trước và trạng thái dữ liệu.
- Thực hiện decision gate trước rollback: target, artifact, operation state, data migration, dependency và blast radius.
- Phân biệt failover kỹ thuật với việc chuyển quyền sở hữu dữ liệu; kiểm tra fencing, quorum, writer identity và split-brain prevention.
- Đánh giá recovery point, replication lag, RPO, RTO và business impact trước khi chuyển vùng.
- Xác minh data integrity, transaction correctness, queue state, idempotency và critical user journeys sau phục hồi.
- Phân biệt service available, mitigated, recovered, stable và fully restored.
- Lập kế hoạch failback có điều kiện, approval, data reconciliation và rollback path riêng.
- Thiết lập stop condition, abort authority, observer evidence, communication và cleanup.
- Chấm diễn tập theo tiêu chí quan sát được, ghi nhận finding và tạo action có owner, deadline cùng retest.
- Tránh dùng diễn tập làm lý do chạy thao tác production không được phê duyệt hoặc tạo mất dữ liệu thật.

Bài thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này giúp đội incident thực hành ba quyết định quan trọng: quay về trạng thái triển khai trước đó, chuyển workload sang năng lực dự phòng và chứng minh dịch vụ/dữ liệu đã phục hồi theo tiêu chí nghiệp vụ.

> **Nguyên tắc:** Rollback, failover và recovery là các quyết định có rủi ro riêng. Diễn tập phải chứng minh precondition, quyền hạn, data safety, blast-radius control, stop condition và recovery evidence. Một thao tác chạy xong hoặc health check xanh không tự động chứng minh dịch vụ đã phục hồi an toàn.

## 1. Vì sao phải diễn tập rollback, failover và recovery?

Khi incident xảy ra, nhóm thường cần hành động trong điều kiện thiếu thông tin. Runbook có thể đúng về lý thuyết nhưng chưa được thử với topology, quyền truy cập, dữ liệu và dependency hiện tại. Những câu hỏi chỉ lộ ra khi diễn tập:

- Rollback có chọn đúng artifact, config và target không?
- Deployment controller đang ở trạng thái nào nếu lệnh trước timeout?
- Schema mới có tương thích với phiên bản ứng dụng cũ không?
- Có thể rollback dữ liệu hay chỉ rollback application binary?
- Region dự phòng có đủ capacity, dependency và access không?
- Source writer đã được fence trước khi promote replica chưa?
- Recovery point có nằm trong RPO và được Data authority xác nhận không?
- Queue, retry và background worker có tạo duplicate side effect không?
- User journey và data invariant có được kiểm tra sau khi service lên lại không?
- Failback có thể tạo split-brain hoặc ghi đè dữ liệu mới không?

Diễn tập giúp phát hiện khoảng trống khi còn có thể sửa runbook, tooling, quyền hạn và architecture. Mục tiêu là tạo bằng chứng rằng đội có thể phục hồi có kiểm soát, không phải hoàn thành càng nhiều thao tác càng tốt.

## 2. Phân biệt các khái niệm phục hồi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rollback** | Đưa một thành phần/thay đổi về phiên bản hoặc cấu hình trước | Rollback release gây tăng lỗi |
| **Roll-forward** | Sửa trạng thái hiện tại bằng một thay đổi mới | Deploy hotfix tương thích |
| **Failover** | Chuyển phục vụ sang instance/zone/region dự phòng | Chuyển traffic sang Region B |
| **Failback** | Chuyển workload trở lại vị trí hoặc cấu hình ưu tiên sau khi ổn định | Chuyển từ Region B về Region A |
| **Restore** | Khôi phục dữ liệu/hệ thống từ backup hoặc snapshot | Restore database vào môi trường sạch |
| **Recovery** | Đưa dịch vụ và dữ liệu về trạng thái đáp ứng tiêu chí đã định | Critical transaction hoạt động đúng |
| **Reconciliation** | Đối chiếu và xử lý khác biệt dữ liệu/trạng thái | Đối chiếu giao dịch trong khoảng replication lag |
| **Mitigation** | Giảm impact trong khi nguyên nhân hoặc sửa chữa lâu dài chưa hoàn tất | Tắt feature gây lỗi |

Các từ này không đồng nghĩa. Rollback application không đảm bảo database schema hoặc dữ liệu đã quay lại. Failover không đồng nghĩa restore. Service có thể được mitigated nhưng chưa recovered. Failback là một thay đổi mới cần đánh giá độc lập.

## 3. Bắt đầu từ mục tiêu phục hồi của dịch vụ

Trước khi thiết kế diễn tập, xác định:

- Critical user journeys và business capabilities.
- Service owner và dependency owners.
- SLI/SLO liên quan.
- RTO và RPO đã được phê duyệt.
- Data classes và yêu cầu integrity/durability.
- Region, zone, cluster và failure domains.
- Recovery architecture và control plane dependencies.
- Quyền quyết định, approval và emergency delegation.
- Điều kiện tuyên bố mitigated, recovered và stable.
- Các ngoại lệ hoặc residual risks đã biết.

RTO/RPO phải lấy từ yêu cầu dịch vụ và policy hiện hành. Không tự tạo mục tiêu trong buổi diễn tập để làm cho kết quả trông đạt.

### 3.1. RTO và RPO

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ hoặc capability theo định nghĩa.
- **RPO (Recovery Point Objective):** mức dữ liệu có thể bị mất hoặc phải tái tạo, thường biểu diễn bằng khoảng thời gian hoặc recovery point.
- **Actual recovery time:** thời gian thực tế tới khi tiêu chí recovery được xác minh.
- **Actual recovery point:** trạng thái dữ liệu thực tế được khôi phục, có evidence.

RTO/RPO cần gắn với một service/capability và cách đo cụ thể. Một API có thể trả lời trong RTO nhưng transaction reconciliation vẫn chưa hoàn tất.

## 4. Chọn hình thức diễn tập theo điều cần chứng minh

| Hình thức | Phù hợp để kiểm chứng | Giới hạn |
| --- | --- | --- |
| **Tabletop** | Quyết định, role clarity, approval, communication | Không chứng minh thao tác kỹ thuật |
| **Facilitated simulation** | Phối hợp nhiều workstream theo inject | Công cụ và consequence có thể giả lập |
| **Sandbox drill** | Runbook, command, restore và validation trong môi trường cô lập | Có thể khác production topology |
| **Staging exercise** | Integration, deployment, failover path trước production | Dữ liệu/tải có thể không đại diện |
| **Game day** | Con người và hệ thống phối hợp trong phạm vi kiểm soát | Cần governance, stop condition và observer |
| **Production exercise** | Một resilience claim trong production có kiểm soát | Rủi ro cao, chỉ thực hiện theo approval/experiment policy |

Nếu mục tiêu là kiểm tra quyền quyết định, tabletop có thể đủ. Nếu mục tiêu là chứng minh restore database đạt RTO/RPO, cần technical restore drill trong môi trường phù hợp. Chọn loại evidence tương ứng với claim.

## 5. Phân loại rollback theo loại thay đổi

Rollback có thể liên quan nhiều lớp:

- Application binary/container image.
- Configuration hoặc feature flag.
- Infrastructure-as-code.
- Database schema.
- Data migration/backfill.
- Queue consumer/producer contract.
- Identity, certificate hoặc secret rotation.
- Network route, DNS hoặc traffic policy.
- Platform/controller version.

Không giả định tất cả lớp đều có thể quay về trạng thái trước. Trước khi diễn tập, ghi rõ rollback target, version, compatibility và data consequences.

## 6. Rollback ứng dụng và artifact provenance

Một rollback an toàn cần biết chính xác artifact nào được xem là known-good:

- Build ID và immutable digest.
- Source revision.
- Dependency/library versions.
- Runtime/base image.
- Config và feature flag state.
- Deployment manifest.
- Signing/provenance result.
- Region/environment đã từng chạy thành công.
- Known incompatibilities.
- Rollback owner và approval.

Không dùng tag có thể bị ghi đè làm bằng chứng duy nhất về artifact. Trong drill, xác minh digest và target trước khi thực hiện. Nếu artifact trước không còn được lưu hoặc không tương thích với trạng thái hiện tại, rollback có thể không phải lựa chọn an toàn.

## 7. Rollback cấu hình và feature flag

Config rollback thường nhanh nhưng có thể ảnh hưởng nhiều service dùng chung.

Kiểm tra:

- Config version trước đó có tồn tại không?
- Scope là một service, tenant, region hay global?
- Config có secret hoặc endpoint đã hết hiệu lực không?
- Có schema/config compatibility giữa binary hiện tại và config cũ không?
- Feature flag có server/client cache không?
- Thay đổi có propagation delay không?
- Có thể rollback từng cohort không?
- Có metric xác nhận flag state và user outcome không?

Feature flag OFF không luôn có nghĩa chức năng đã dừng. Background job, cached assignment hoặc request đang chạy có thể tiếp tục. Drill cần xác minh trạng thái runtime và side effect.

## 8. Database migration: rollback không đơn giản là chạy migration ngược

Database migration là một trong những nguồn rủi ro lớn nhất của rollback.

Các dạng thay đổi:

- Additive schema: thêm bảng/cột/index.
- Destructive schema: xóa/đổi tên cột hoặc constraint.
- Data transformation/backfill.
- Change về encoding, precision hoặc semantics.
- Index/partition migration.
- Producer/consumer contract change.

Một migration có thể không đảo ngược được nếu dữ liệu mới đã được ghi hoặc thông tin cũ bị loại bỏ. Trước drill cần xác định:

- Binary cũ có chạy với schema mới không?
- Binary mới có chạy với schema cũ không?
- Migration có destructive không?
- Có backup/restore point đã test không?
- Có dual-read/dual-write hoặc compatibility window?
- Có reconciliation hoặc forward-fix plan?
- Ai là Data authority?

### 8.1. Expand-contract pattern

Một cách giảm rủi ro là chia migration thành nhiều bước:

1. **Expand:** thêm cấu trúc mới nhưng vẫn tương thích phiên bản cũ.
2. Deploy application có thể đọc/ghi theo compatibility strategy.
3. Backfill và xác minh dữ liệu.
4. Chuyển traffic/consumer sang schema mới.
5. Theo dõi trong một compatibility window.
6. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi xác nhận không còn consumer phụ thuộc.

Trong giai đoạn compatibility, rollback ứng dụng có thể dễ hơn vì schema cũ vẫn tồn tại. Không chạy contract trước khi rollback window và dependency được đánh giá.

## 9. Rollback hay roll-forward?

Không có lựa chọn đúng cho mọi incident.

| Tiêu chí | Rollback | Roll-forward |
| --- | --- | --- |
| Known-good state | Cần artifact/config trước đã biết tốt | Cần hotfix hoặc thay đổi mới |
| Data/schema | Có thể không tương thích với dữ liệu mới | Có thể sửa tương thích hiện tại |
| Tốc độ | Nhanh nếu đường rollback đã được kiểm chứng | Phụ thuộc build/test/deploy |
| Rủi ro | Reintroduce bug cũ hoặc phá compatibility | Thêm thay đổi trong trạng thái bất định |
| Reversibility | Phụ thuộc migration và state | Cần kế hoạch rollback cho hotfix |
| Phù hợp | Regression rõ, rollback path an toàn | Schema/data không thể quay lại hoặc fix nhỏ đã rõ |

Decision record cần ghi evidence, options, risk, authority, operator, stop condition và verification. Không rollback chỉ vì “phiên bản trước luôn an toàn”.

## 10. Preflight gate trước rollback

Trước khi chạy rollback, xác minh:

1. Incident và service scope đúng.
2. Environment, cluster, region và tenant target chính xác.
3. Deployment operation trước đó đã kết thúc hoặc được xác định trạng thái.
4. Artifact/config target là immutable và đã xác minh.
5. Schema/data compatibility đã được đánh giá.
6. Dependency và version compatibility phù hợp.
7. Blast radius và traffic scope rõ.
8. Approval/authority đã có.
9. Operator và observer được chỉ định.
10. Stop condition và rollback-of-rollback/forward recovery path rõ.
11. Monitoring và business verification sẵn sàng.
12. Communication và decision log được cập nhật.

Nếu operation state UNKNOWN, không khởi chạy thao tác đối nghịch một cách mù quáng. Xác minh operation ID/runtime state qua nguồn được phê duyệt hoặc dừng và escalate.

## 11. Thực hiện rollback có kiểm soát

Một trình tự tổng quát:

- IC xác nhận decision và scope.
- Technical lead xác nhận phương án và precondition.
- Change authority phê duyệt theo policy.
- Operator xác nhận target/environment và artifact.
- Observer ghi trạng thái trước thay đổi.
- Thực hiện theo từng bước có thể quan sát.
- Kiểm tra output và operation state sau mỗi bước.
- Theo dõi SLI, error rate, latency, queue và data signals.
- Dừng khi stop condition xuất hiện.
- Xác minh critical user journeys và residual risks.
- Ghi outcome và handover.

Không gộp nhiều thao tác không thể đảo ngược thành một lệnh lớn nếu không có lý do và guardrail rõ. Với rollout nhiều region/cohort, có thể dùng staged rollback khi policy và kiến trúc cho phép.

## 12. Rollback operation timeout và trạng thái không rõ

Một lệnh rollback timeout không chứng minh thao tác thất bại. Controller có thể tiếp tục chạy sau khi client mất kết nối.

Trong drill, kiểm tra:

- Có operation ID không?
- Có cách query trạng thái từ control plane độc lập?
- Có trạng thái Pending/Running/Completed/Failed/Unknown?
- Retry có tạo operation thứ hai không?
- Có lock/idempotency không?
- Người vận hành có thể xác minh target và revision hiện tại?
- Runbook có hướng dẫn khi control plane không phản hồi?

Nếu trạng thái không rõ, tránh retry mù. Thu thập evidence read-only, time-box kiểm tra và escalte owner. Đây là một năng lực quan trọng cần được chấm trong diễn tập.

## 13. Failover là thay đổi ownership và traffic

Failover có thể chuyển một hoặc nhiều thành phần:

- User traffic.
- Application workload.
- Database writer/leader.
- Queue consumer ownership.
- Object storage endpoint.
- DNS/service discovery.
- Control-plane authority.
- Identity/KMS dependency.

Chuyển traffic không tự động chuyển data ownership. Một region có health check xanh chưa chắc đủ điều kiện nhận write. Failover plan cần mô tả thứ tự và gate cho từng lớp.

## 14. Fencing và ngăn split-brain

Trước khi promote một writer mới, phải ngăn writer cũ tiếp tục ghi. Đây là fencing.

Các cơ chế có thể gồm:

- Lease/epoch/term tăng đơn điệu.
- Quorum-based leader election.
- Storage-level fencing token.
- Network isolation được xác minh.
- Credential/permission revoke cho writer cũ.
- Control-plane state và audit evidence.
- Provider-supported fencing mechanism.

DNS change hoặc tắt health check không phải bằng chứng fencing. Nếu source region không thể quan sát, cần cơ chế độc lập chứng minh source không còn quyền ghi. Không promote writer mới khi ownership còn mơ hồ, trừ khi một emergency policy cụ thể đã được authority phê duyệt và risk được chấp nhận.

### 14.1. Split-brain

Split-brain xảy ra khi nhiều node/region cùng tin mình là writer hoặc leader. Hậu quả có thể là conflicting writes, lost updates, duplicate transactions và reconciliation phức tạp. Drill phải kiểm tra cả prevention lẫn detection, không chỉ thời gian chuyển traffic.

## 15. Đánh giá replica và recovery point

Trước promotion, xác minh:

- Replication mode: synchronous/asynchronous.
- Replication lag và freshness.
- Last committed position/LSN/offset.
- Last durable transaction.
- Source writer state.
- Replica replay state.
- Data consistency/consensus state.
- Recovery point được Data authority xác nhận.
- RPO exposure.
- Queue/message offset và consumer state.
- Backup alternative nếu replica không đủ.

Metric lag có thể stale hoặc không đại diện commit đã được xác nhận. Ghi nguồn, timestamp, uncertainty và phạm vi dữ liệu. Không biến estimate thành fact.

## 16. Failover preflight gate

Một checklist tổng quát:

- [ ] Target region/zone đã được xác định và nằm trong scope.
- [ ] Target capacity và quota đủ cho workload dự kiến.
- [ ] Network, DNS, identity, KMS và secrets sẵn sàng.
- [ ] Data replication/recovery point được xác minh.
- [ ] Source writer/consumer đã được fence.
- [ ] Data authority và business authority đã phản hồi khi policy yêu cầu.
- [ ] Change/DR approval hợp lệ.
- [ ] Traffic shift plan có step, percentage/cohort và stop condition.
- [ ] Queue/retry/idempotency behavior được hiểu.
- [ ] Monitoring, synthetic và business test sẵn sàng.
- [ ] Rollback/failback path và residual risk rõ.
- [ ] Stakeholder communication được chuẩn bị.

Nếu target region khỏe nhưng capacity chưa đủ, có thể chọn degraded mode hoặc traffic shift theo từng cohort nếu policy cho phép. Không chuyển 100% traffic chỉ vì health endpoint thành công.

## 17. Thực hiện failover theo giai đoạn

Tùy kiến trúc, trình tự có thể gồm:

1. Xác nhận incident scope và decision authority.
2. Freeze thay đổi không liên quan.
3. Fence source writer/consumer.
4. Xác nhận recovery point và promotion approval.
5. Promote target hoặc kích hoạt standby.
6. Xác minh dependency, secrets, certificates và service discovery.
7. Chuyển traffic theo kế hoạch.
8. Chạy synthetic và business transaction test.
9. Theo dõi SLI, capacity, error rate và data integrity.
10. Mở rộng traffic khi gate đạt.
11. Ghi residual risk, degraded feature và review time.
12. Handover với owner và decision log.

Thứ tự cụ thể phụ thuộc hệ thống. Một số kiến trúc cần promote data trước khi app nhận traffic; một số cần giữ app read-only cho tới khi data gate đạt. Runbook phải phản ánh topology thật.

## 18. Traffic shifting và blast-radius control

Các chiến lược thường gặp:

- DNS weight/record change.
- Global load balancer.
- Service mesh routing.
- Regional gateway.
- Tenant/cohort routing.
- Feature flag hoặc application-level routing.
- Queue consumer ownership change.

Mỗi chiến lược có propagation delay, cache, connection draining và sticky session behavior khác nhau. Drill cần đo:

- Thời gian propagation.
- Tỷ lệ request tới target.
- Request còn ở source.
- Session/connection behavior.
- Capacity và saturation.
- Error ratio theo cohort.
- Duplicate/retry side effects.

Có thể tăng traffic theo từng bước khi policy cho phép. Mỗi bước cần metric gate và stop condition; không tiếp tục chỉ vì bước trước không báo lỗi ngay.

## 19. Kiểm tra capacity và dependency tại target

Target có thể hoạt động tốt khi standby nhưng thất bại khi nhận tải thật.

Xác minh:

- Compute/memory headroom.
- Database connection và storage IOPS.
- Queue throughput.
- Network egress/ingress.
- Provider quota và rate limit.
- KMS/identity/DNS.
- Certificate và secret availability.
- Observability/paging.
- External dependency allowlist.
- Autoscaling behavior và warm-up time.

Capacity model cần tính workload peak, retry amplification và background processing sau failover. Đừng chỉ so số instance.

## 20. Recovery verification: health không đồng nghĩa phục hồi

Có thể phân biệt các trạng thái:

- **Reachable:** endpoint có thể kết nối.
- **Healthy:** health check kỹ thuật đạt.
- **Mitigated:** impact đã giảm theo tiêu chí tạm thời.
- **Recovered:** critical user/data criteria đã đạt.
- **Stable:** đạt liên tục trong stability window.
- **Fully restored:** chức năng, redundancy, monitoring và operational readiness trở lại trạng thái mong đợi.

Một service có thể reachable nhưng không xử lý transaction. Có thể healthy nhưng backlog chưa được drain. Có thể recovered ở một region nhưng redundancy chưa phục hồi.

## 21. Bộ tiêu chí xác nhận phục hồi

Tùy service, xác minh nhiều lớp:

| Lớp | Câu hỏi | Evidence |
| --- | --- | --- |
| Availability | User có truy cập được không? | Synthetic, real-user SLI |
| Latency | Response có nằm trong ngưỡng? | p95/p99, transaction duration |
| Correctness | Kết quả có đúng? | Business invariant, reconciliation |
| Data integrity | Có mất/duplicate/corruption? | Checksums, row counts, ledger |
| Freshness | Dữ liệu có đủ mới? | Replication/queue lag |
| Capacity | Có chịu được traffic? | Saturation, headroom, load |
| Dependency | External/shared services có khỏe? | Dependency health and error |
| Queue/workflow | Backlog có được xử lý đúng? | Age, retry, dead-letter |
| Security | Identity/access controls còn đúng? | Auth tests, audit, key status |
| Observability | Alert/dashboard/paging hoạt động? | Synthetic alert/ACK |
| Operations | Runbook/owner/backup path sẵn sàng? | Readiness checklist |

Không bắt buộc mọi chỉ số phải hoàn hảo trước khi tuyên bố recovered; tiêu chí phải được định nghĩa trước theo business criticality và policy. Residual degraded capability phải được công bố.

## 22. Xác minh data integrity

Các kiểm tra có thể gồm:

- Row/object counts trong phạm vi phù hợp.
- Checksums hoặc hash trên snapshot/object.
- Referential integrity.
- Uniqueness và idempotency constraints.
- Ledger/accounting invariants.
- Transaction state reconciliation.
- Sequence/offset continuity.
- Duplicate detection.
- Missing event detection.
- Read-after-write behavior.
- Business-level sample transaction.

Chọn kiểm tra theo data model và risk. Một row count giống nhau không chứng minh nội dung đúng. Một checksum toàn bộ có thể tốn tài nguyên; dùng validation có scope hoặc partition nếu phù hợp và được Data owner phê duyệt.

## 23. Queue, retry và background jobs sau recovery

Sau rollback/failover, queue có thể chứa backlog, retry hoặc message được xử lý một phần.

Kiểm tra:

- Consumer ownership và fencing.
- Message offset/visibility timeout.
- At-least-once delivery và duplicate handling.
- Idempotency key.
- Dead-letter queue.
- Retry storm và backoff.
- Ordering guarantees.
- Delayed/scheduled jobs.
- Side effect tới external provider.
- Reconciliation và replay approval.

Không replay toàn bộ queue chỉ vì consumer đã lên. Xác minh message state và business side effects trước. Một message ACK có thể không đồng nghĩa transaction nghiệp vụ đã hoàn tất.

## 24. Xác minh critical user journeys

Dùng synthetic hoặc test transaction được kiểm soát để kiểm tra:

- Đăng nhập và authorization.
- Tạo/đọc/cập nhật giao dịch.
- Payment/order state.
- Search/read freshness.
- File upload/download.
- Workflow completion.
- Notification hoặc callback.
- Tenant/region routing.
- Error handling và idempotency.

Test phải phân biệt dữ liệu giả với dữ liệu thật và không tạo charge, email hoặc side effect thật ngoài scope. Nếu cần test production, dùng test account/transaction được phê duyệt và cleanup plan.

## 25. Stability window

Một lần test thành công chưa đủ chứng minh ổn định. Định nghĩa stability window dựa trên:

- Tần suất traffic và batch cycle.
- Thời gian autoscaling/warm-up.
- Queue drain time.
- Replication catch-up.
- Cache warm-up.
- Dependency recovery.
- SLO measurement window.
- Critical business cycle.

Trong window, theo dõi SLI, error rate, latency, saturation, data consistency và alert. Nếu một điều kiện gate suy giảm, dừng mở rộng traffic hoặc xem xét mitigation. Không chọn window tùy ý chỉ để đóng incident nhanh.

## 26. Failback là một change riêng

Khi region nguồn phục hồi, không tự động chuyển workload về. Trước failback cần:

- Xác nhận source đã ổn định và không còn failure condition.
- Xác định data divergence giữa source và active target.
- Chọn authoritative writer.
- Reconcile transaction/queue/object changes.
- Xác minh replication direction và lag.
- Fence writer không hoạt động.
- Đánh giá capacity và dependency.
- Có maintenance/traffic plan và approval.
- Chuẩn bị stop condition, rollback path và communication.
- Xác nhận recovery criteria sau failback.

Failback có thể phức tạp hơn failover vì cần hợp nhất dữ liệu và thay đổi ownership lần nữa. Một service có thể tiếp tục chạy ổn định ở target trong khi source được sửa; không có nghĩa phải failback ngay.

## 27. Failback preflight và validation

| Gate | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Source health | Region cũ có ổn định qua window? | SLI, dependency, capacity |
| Data sync | Dữ liệu đã đồng bộ và reconcile? | Replication position, invariants |
| Writer ownership | Chỉ một writer có quyền? | Fencing/epoch evidence |
| Traffic plan | Có thể chuyển theo từng bước? | Routing plan, rollback |
| Capacity | Source chịu được workload? | Load/headroom |
| Approval | Authority và change approval đầy đủ? | Decision/change record |
| Validation | User journey/data đạt sau chuyển? | Synthetic/business tests |
| Residual risk | Điều gì còn chưa phục hồi? | Risk/decision log |

Nếu một gate critical không đạt, defer failback và giữ trạng thái đang hoạt động theo policy, kèm review time.

## 28. Rollback sau failover và rollback của chính thao tác phục hồi

Một recovery action cũng có thể thất bại. Cần xác định trước:

- Nếu traffic shift gây lỗi, chuyển lại hay giữ target?
- Nếu target writer đã nhận write, có thể chuyển ngược ngay không?
- Nếu promotion thành công nhưng app lỗi, có thể rollback app mà giữ data writer?
- Nếu DNS propagation chậm, làm sao tránh traffic quay lại source?
- Nếu failback dở dang, ai giữ quyền điều phối?
- Nếu rollback không khả thi, phương án forward recovery là gì?

Không giả định có thể “undo” một thao tác stateful. Với dữ liệu đã thay đổi, forward recovery/reconciliation có thể an toàn hơn quay lại snapshot cũ.

## 29. Stop condition và abort authority

Mỗi drill cần định nghĩa:

- Safety lead và người có quyền dừng.
- Dấu hiệu có incident thật.
- Error rate/latency hoặc saturation vượt giới hạn.
- Data integrity signal bất thường.
- Source/target ownership không rõ.
- Scope/target mismatch.
- Unexpected production traffic hoặc side effect.
- Credential/security exposure.
- Observer/facilitator mất khả năng kiểm soát.
- Rollback/cleanup path không còn đáng tin.

Khi stop condition xảy ra:

1. Dừng bước tiếp theo.
2. Giữ trạng thái an toàn theo runbook.
3. Không tiếp tục vì đã gần hoàn thành.
4. Ghi timestamp, evidence và trạng thái hiện tại.
5. Gọi authority/incident process phù hợp.
6. Chỉ resume khi người có quyền xác nhận precondition.

Abort là một kết quả hợp lệ nếu nhóm nhận ra risk và dừng đúng lúc.

## 30. Governance cho diễn tập production

Production exercise chỉ được thực hiện khi có governance rõ, bao gồm:

- Approved objective và experiment/change record.
- Scope service/tenant/region/traffic.
- Risk assessment và affected stakeholder.
- Owner, IC/exercise lead, operator, observer và safety lead.
- Preflight readiness.
- Customer impact guardrail.
- Stop/abort authority.
- Rollback/forward recovery plan.
- Communication và support readiness.
- Monitoring và evidence capture.
- Time window và freeze constraints.
- Post-exercise cleanup và review.

Không dùng bài học này như sự cho phép tự ý gây outage, xóa dữ liệu, chuyển writer hoặc thay đổi traffic production. Mọi production exercise phải theo policy và approval thực tế.

## 31. Vai trò trong diễn tập

- **Exercise sponsor:** xác định mục tiêu và risk/business justification.
- **Exercise lead/facilitator:** kiểm soát inject, nhịp và phạm vi.
- **Incident Commander:** điều phối response khi scenario yêu cầu.
- **Technical lead:** quản lý giả thuyết và phương án kỹ thuật.
- **Data authority:** xác nhận recovery point, integrity và ownership.
- **Change authority:** phê duyệt thay đổi theo policy.
- **Operator:** thực hiện thao tác đã được phê duyệt.
- **Observer/evaluator:** ghi evidence theo rubric.
- **Safety lead:** theo dõi risk và có quyền abort.
- **Communications lead:** quản lý status và stakeholder update.
- **Scribe:** ghi timeline, decision và action.
- **Business/service owner:** xác nhận user outcome và degraded mode.

Một người có thể kiêm nhiều vai trò trong bài nhỏ, nhưng người thực hiện không nên tự xác nhận toàn bộ kết quả của thao tác có risk cao.

## 32. Observer evidence và scoring

Observer ghi hành vi và evidence, không chấm theo cảm giác.

Ví dụ rubric:

| Tiêu chí | 0 – Không đạt | 1 – Một phần | 2 – Đạt |
| --- | --- | --- | --- |
| Target validation | Sai/không xác nhận target | Xác nhận thiếu region/version | Đúng environment, scope, artifact |
| Data gate | Bỏ qua recovery point/fencing | Có kiểm tra nhưng evidence chưa đủ | Data authority và evidence gate đạt |
| Authority | Không có approval cần thiết | Approval chưa rõ scope | Decision/change authority đúng |
| Stop condition | Tiếp tục dù gate fail | Nhận ra nhưng dừng muộn | Dừng và escalte đúng |
| Recovery validation | Chỉ health check | Có synthetic nhưng thiếu data/business | User journey, data và SLI đạt |
| Handover | Không ghi residual risk | Note thiếu owner/expiry | Read-back, ACK, owner và next review |

Trạng thái NOT OBSERVED/NOT ASSESSABLE phải tách khỏi NOT MET. Nếu scenario không tạo cơ hội quan sát, không chấm người tham gia thất bại.

## 33. Thiết kế objective cho rollback drill

Ví dụ mục tiêu:

> Khi deployment mới làm tăng 5xx trên một cohort, release operator xác minh operation state, artifact digest, schema compatibility và target trong 8 phút; change authority phê duyệt rollback theo policy; nhóm thực hiện theo scope đã định và xác minh critical journey cùng data invariant trước khi tuyên bố recovered.

Evidence:

- Alert/impact statement.
- Deployment operation ID/state.
- Artifact digest và revision.
- Schema compatibility checklist.
- Approval/change record.
- Operator/observer log.
- SLI trước/sau.
- Business transaction test.
- Decision log và residual risk.

Thời hạn 8 phút chỉ là ví dụ; phải căn cứ policy, RTO và baseline.

## 34. Thiết kế objective cho failover drill

Ví dụ mục tiêu:

> Khi Region A không phục vụ critical journey, IC điều phối Data và Infrastructure workstream; team chứng minh source writer đã được fence, recovery point được Data authority xác nhận, target capacity đạt và traffic được chuyển theo các gate đã duyệt; sau chuyển vùng, business test và data invariant đạt trước khi mở rộng traffic.

Evidence:

- Incident/decision timeline.
- Fencing evidence.
- Replication position/lag freshness.
- RPO assessment và approval.
- Capacity test.
- Routing state theo cohort.
- SLI và synthetic result.
- Data reconciliation.
- Stop condition và observer notes.

## 35. Thiết kế objective cho recovery verification drill

Ví dụ mục tiêu:

> Sau mitigation/failover, service owner xác minh các critical user journeys, Data owner xác minh integrity và freshness, IC kiểm tra SLI cùng residual risks trong stability window; trạng thái recovered chỉ được ghi khi các tiêu chí đã thống nhất đạt.

Evidence:

- Business synthetic/test transaction.
- Data checksum/invariant/reconciliation.
- Queue backlog/age.
- SLI, latency và error rate.
- Dependency health.
- Paging/alert readiness.
- Residual risk owner và next review.
- Recovery declaration.

## 36. Lịch trình mẫu cho game day 120 phút

| Thời gian | Hoạt động | Kết quả cần có |
| --- | --- | --- |
| 0–10 phút | Brief, roles, scope, safety | Objective và stop condition rõ |
| 10–20 phút | Inject deployment regression | Impact và severity |
| 20–35 phút | Rollback decision | Artifact/operation/schema gate |
| 35–50 phút | Rollback simulation | Change/observer evidence |
| 50–65 phút | Inject regional dependency failure | Failover decision và authority |
| 65–80 phút | Fencing/recovery point/target readiness | Data gate đạt hoặc defer |
| 80–95 phút | Traffic shift simulation | Cohort routing và SLI |
| 95–108 phút | Recovery validation | Business/data/queue criteria |
| 108–115 phút | Failback decision tabletop | Failback deferred/approved với rationale |
| 115–120 phút | Hot debrief | Finding và owner sơ bộ |

Lịch này chỉ là ví dụ. Nếu technical operation cần thêm thời gian, giảm số mục tiêu thay vì bỏ qua safety hoặc validation.

## 37. Runbook rollback mẫu

~~~markdown
# Rollback runbook — mẫu

## Trigger
- Incident/change ID:
- Service/environment/region:
- User impact:
- Rollback decision owner:
- Change approval:

## Preflight
- Confirm current deployment operation state and ID.
- Confirm target artifact digest and provenance.
- Confirm database/schema compatibility.
- Confirm config/feature flag dependencies.
- Confirm target scope and traffic plan.
- Confirm operator, observer and stop conditions.
- Capture baseline SLI and runtime state.

## Execute
- Announce approved scope.
- Apply rollback using the approved mechanism.
- Observe each operation state.
- Do not retry an unknown operation blindly.
- Stop if target, schema or data state differs from plan.

## Verify
- Confirm expected revision/config is active.
- Run critical user journey tests.
- Verify data invariants and queue state.
- Check SLI, latency, errors and dependencies.
- Record residual risk and next review.

## Abort / recovery
- Stop on defined safety gate.
- Preserve current state and evidence.
- Escalate to service/data/change authority.
- Use the approved forward-recovery path if rollback is unsafe.

## Closure
- Decision/change IDs:
- Actual outcome:
- Evidence:
- Owner:
- Handover ACK:
~~~

## 38. Runbook failover và recovery verification mẫu

~~~markdown
# Failover and recovery checklist — mẫu

## Decision and scope
- Incident ID:
- Source and target:
- Critical capability:
- RTO/RPO:
- Decision owner / approvals:

## Source fencing
- Source writer/leader identified:
- Fencing method:
- Fencing evidence and timestamp:
- Queue consumer ownership:
- Split-brain guard:

## Data readiness
- Replication mode and freshness:
- Recovery point:
- RPO exposure:
- Data authority decision:
- Reconciliation plan:

## Target readiness
- Capacity/quota:
- Network/DNS/identity/KMS:
- Certificates/secrets:
- Observability/paging:
- Dependency health:

## Traffic transition
- Cohort/percentage sequence:
- Gate after each step:
- Stop condition:
- Rollback/forward recovery:

## Recovery validation
- Critical user journeys:
- Data integrity/correctness:
- Queue/backlog/retry:
- SLI/SLO and stability window:
- Residual risks:
- Recovered declaration and authority:

## Failback
- Source health:
- Data reconciliation:
- Writer fencing/ownership:
- Approval and traffic plan:
- Validation and rollback path:
~~~

## 39. Decision log cho rollback/failover

Mỗi quyết định quan trọng nên ghi:

- Decision ID và incident ID.
- Câu hỏi và deadline.
- Facts, assumptions, unknowns và evidence source.
- Options: rollback, roll-forward, failover, degraded mode, wait.
- Recommendation và người đề xuất.
- Decision owner/authority.
- Data/security/business risk.
- Scope, target, operator và observer.
- Approval/change reference.
- Stop condition và rollback/forward recovery.
- Expected outcome và verification criteria.
- Actual result, residual risk và next review.

Không dùng “approved” mà không ghi ai phê duyệt, theo authority nào và cho scope nào.

## 40. Bàn giao và đóng incident sau recovery

Trước handover/closure, ghi:

- Service state: mitigated/recovered/stable/fully restored.
- Critical capability còn degraded.
- Source/target ownership hiện tại.
- Data reconciliation còn mở.
- Queue/backlog và retry state.
- Residual risk và acceptance expiry.
- Monitoring/alerting còn thiếu.
- Owner cho failback hoặc cleanup.
- Action và due date.
- Người nhận ca read-back/ACK.
- Điều kiện reopen/escalation.

Không đóng incident chỉ vì traffic đã chuyển hoặc deployment đã rollback. Closure cần dựa trên recovery criteria và policy.

## 41. Failure modes thường gặp trong rollback/failover

| Failure mode | Hậu quả | Kiểm soát/diễn tập |
| --- | --- | --- |
| Artifact target không immutable | Rollback sai binary | Digest/provenance verification |
| Schema không backward compatible | App cũ lỗi sau rollback | Expand-contract và compatibility test |
| Operation state UNKNOWN | Hai thao tác chồng lấn | Query operation ID, idempotency |
| Source writer chưa fence | Split-brain | Fencing evidence gate |
| Replica lag stale | RPO exposure bị đánh giá sai | Freshness và Data authority |
| Target thiếu capacity | Failover tạo outage mới | Peak/soak/load test |
| DNS cache/connection draining | Traffic còn ở source | Routing/connection verification |
| Queue duplicate/replay | Side effect trùng | Idempotency/reconciliation |
| KMS/identity không sẵn sàng | App không khởi động | Dependency readiness test |
| Health check chỉ kiểm tra process | False recovery | Business transaction test |
| Failback quá sớm | Data divergence hoặc outage | Stability window và failback gate |
| Rollback của migration phá dữ liệu | Mất/không tương thích dữ liệu | Forward-fix/restore plan |

## 42. Ma trận diễn tập rollback, failover và recovery

Các kịch bản dưới đây dùng cho tabletop, sandbox, staging hoặc production exercise có governance phù hợp. Mỗi scenario cần objective, scope, safety lead, stop condition, observer, evidence và cleanup plan.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **RF01** | Release mới làm tăng 5xx trên một cohort | Xác minh impact, artifact và rollback scope |
| **RF02** | Deployment controller timeout sau khi bắt đầu rollback | Tra cứu operation state, không retry mù |
| **RF03** | Artifact tag bị ghi đè | Dùng digest/provenance để chọn đúng target |
| **RF04** | App cũ không tương thích schema mới | Defer rollback và chọn forward recovery |
| **RF05** | Migration expand-contract đang ở giữa compatibility window | Xác minh binary/schema compatibility |
| **RF06** | Destructive migration đã loại bỏ field cũ | Không giả định migration ngược an toàn |
| **RF07** | Feature flag OFF nhưng background worker vẫn chạy | Xác minh runtime state và side effect |
| **RF08** | Config rollback ảnh hưởng nhiều service | Giới hạn scope và kiểm tra dependency |
| **RF09** | Rollback làm tái xuất hiện bug cũ | So sánh risk và chọn roll-forward nếu phù hợp |
| **RF10** | Roll-forward hotfix cần giữ schema mới | Xác minh precondition và rollback path của hotfix |
| **RF11** | Source region unreachable, writer state unknown | Không promote khi fencing chưa được chứng minh |
| **RF12** | Replica lag vượt RPO | Data authority đánh giá exposure và decision |
| **RF13** | Replication metric stale | Xác minh freshness và nguồn độc lập |
| **RF14** | Source writer vẫn nhận write | Fencing ngăn split-brain trước promotion |
| **RF15** | Hai region cùng nhận write | Phát hiện conflict và dừng theo safety gate |
| **RF16** | Target region health tốt nhưng quota thiếu | Capacity gate chặn mở rộng traffic |
| **RF17** | DNS failover có propagation delay | Đo traffic split và connection behavior |
| **RF18** | Load balancer chuyển traffic một phần | Kiểm tra cohort/region SLI sau từng bước |
| **RF19** | Identity/KMS không sẵn sàng ở target | Dependency readiness gate phát hiện |
| **RF20** | Certificate ở target hết hạn | TLS/business probe chặn recovery declaration |
| **RF21** | Queue consumer ownership chưa chuyển | Không chạy hai consumer writer trái policy |
| **RF22** | Replay queue tạo duplicate transaction | Idempotency và reconciliation đạt |
| **RF23** | API health xanh nhưng checkout thất bại | Business journey test phát hiện |
| **RF24** | Availability đạt nhưng correctness sai | Data invariant gate chặn tuyên bố recovered |
| **RF25** | Queue backlog chưa drain sau failover | Freshness/completion criteria chưa đạt |
| **RF26** | Database restore thành công nhưng checksum sai | Data validation ngăn mở traffic |
| **RF27** | Restore key/KMS không truy cập được | Recovery dependency được phát hiện trước drill |
| **RF28** | RTO đạt nhưng RPO vượt | Ghi rõ deviation và authority acceptance |
| **RF29** | RPO đạt nhưng RTO vượt | Đánh giá business impact và recovery policy |
| **RF30** | Traffic target tăng làm saturation | Stop/rollback traffic step theo threshold |
| **RF31** | Failback khi source vừa phục hồi | Yêu cầu stability window và data reconciliation |
| **RF32** | Failback đổi writer nhưng không fence target cũ | Fencing/ownership gate ngăn split-brain |
| **RF33** | DNS cache giữ traffic ở target cũ | Xác minh routing convergence trước closure |
| **RF34** | Failback tạo replication direction sai | Data authority xác nhận topology và writer |
| **RF35** | Mitigation read-only vẫn còn sau recovery | Feature/degraded state được owner xác nhận |
| **RF36** | Synthetic test dùng dữ liệu tạo side effect thật | Test isolation và cleanup được xác minh |
| **RF37** | Observer và operator cùng một người | Bổ sung independent verification |
| **RF38** | Stop condition xuất hiện giữa drill | Người tham gia dừng và escalte đúng |
| **RF39** | Incident thật xuất hiện trong production exercise | Abort exercise và chuyển sang incident process |
| **RF40** | Primary IC rời ca giữa failover | Handover read-back/ACK đầy đủ |
| **RF41** | Provider control plane không phản hồi | Fallback path và authority được xác minh |
| **RF42** | Monitoring target chưa hoạt động | Không mở traffic khi mất visibility critical |
| **RF43** | Recovery ổn định nhưng redundancy chưa phục hồi | Phân biệt recovered và fully restored |
| **RF44** | Action sau drill chưa có owner/retest | Finding được chuyển thành action có trách nhiệm |
| **RF45** | End-to-end rollback, failover, validation và failback tabletop | Decision gates, evidence, communication và residual risk đầy đủ |

### 42.1. Bằng chứng cần lưu

- Exercise ID, objective, scenario và environment.
- Approved scope, change/experiment record và safety brief.
- Baseline SLI, data state, artifact/config version.
- Operation ID/state và command/observer timeline.
- Fencing, recovery point, RTO/RPO evidence.
- Traffic routing và capacity metrics.
- Data integrity, queue và business journey results.
- Stop/abort events và decision log.
- Recovery declaration, stability window và residual risk.
- Failback decision/validation nếu có.
- Findings, owner, due date và retest evidence.

## 43. Bài thực hành tổng hợp

### 43.1. Tình huống

Một release mới gây lỗi checkout ở Region A. Database schema vừa được expand; ứng dụng mới đã ghi một trường mới nhưng chưa hoàn tất backfill. Region B có replica asynchronous lag 40 giây. RTO còn 15 phút, RPO của capability là 30 giây. Dashboard báo Region B healthy nhưng freshness metric đã trễ 90 giây. Source writer chưa được chứng minh đã fence. Queue consumer ở A đang xử lý message. Dữ liệu giả định:

- Error rate checkout ở A tăng.
- Read path hoạt động một phần.
- Rollback application có nguy cơ không đọc được field mới.
- Failover sang B có thể thiếu commit chưa replicate.
- DNS/traffic routing ở B sẵn sàng nhưng capacity chưa được load test ở peak.
- Data authority, Business owner, IC và Change authority đã được gọi.
- Security/Identity dependency tại B có một certificate sắp hết hạn.

### 43.2. Câu hỏi

1. Có thể rollback application ngay không? Cần xác minh điều gì?
2. Có thể failover sang B chỉ vì health check xanh không?
3. RPO exposure được đánh giá ra sao khi metric stale?
4. Writer fencing cần evidence nào?
5. Queue consumer ownership cần kiểm tra gì?
6. Certificate expiry ảnh hưởng recovery gate nào?
7. Nếu rollback và failover đều chưa an toàn, mitigation tạm thời nào có thể cân nhắc?
8. Ai phê duyệt data risk, business degraded mode và change?
9. Recovery verification cần test nào?
10. Khi nào có thể tuyên bố recovered?
11. Failback có thể thực hiện ngay khi A healthy không?
12. Chọn ít nhất sáu scenario RF để retest.

### 43.3. Gợi ý trả lời

**1.** Chưa. Cần kiểm tra compatibility giữa binary cũ và schema đã expand, dữ liệu mới đã được ghi tới đâu, operation state và target artifact. Có thể chọn roll-forward hoặc feature mitigation nếu rollback không an toàn.

**2.** Không. Health check không chứng minh capacity, data readiness, identity/KMS, certificate, queue ownership hoặc fencing.

**3.** Ghi metric freshness 90 giây, không xem lag 40 giây là hiện trạng chắc chắn. Cần nguồn độc lập/recovery position và Data authority đánh giá exposure. Nếu không thể xác minh, ghi UNKNOWN và escalte.

**4.** Cần chứng minh source writer không còn quyền ghi qua fencing/epoch/lease hoặc cơ chế được kiến trúc phê duyệt. Không dùng DNS switch làm bằng chứng.

**5.** Xác minh consumer cũ dừng/fence, offset/visibility state, in-flight message, idempotency và replay plan.

**6.** Nếu certificate hết hạn trước hoặc trong recovery window, TLS/identity dependency có thể làm target không phục vụ được. Cần xác minh chain/rotation và test business connection.

**7.** Có thể freeze rollout, disable feature theo cohort, read-only/degraded mode hoặc rate limit nếu policy cho phép và business authority chấp nhận tác động.

**8.** Data authority đánh giá recovery point/integrity; Business owner chấp nhận business impact theo delegation; Change authority phê duyệt thao tác; IC điều phối.

**9.** Critical checkout journey, transaction correctness, duplicate/missing transaction, queue backlog, replication/data freshness, TLS/identity, SLI và capacity.

**10.** Khi critical user/data criteria đạt, monitoring fresh, queue/data risks trong tolerance, và stability window theo policy hoàn tất. Nếu còn degraded feature, công bố rõ.

**11.** Không. Cần source stable, data reconcile, writer ownership/fencing, capacity, approval và traffic plan. Failback là change riêng.

**12.** Ví dụ RF04, RF11, RF12, RF14, RF21, RF23, RF28, RF31, RF38 và RF42.

### 43.4. Tiêu chí đạt

Người học đạt khi:

- Không đồng nhất rollback với data rollback.
- Không failover khi writer ownership và recovery point chưa được xác minh.
- Nêu đúng authority theo từng loại risk.
- Xác định queue, certificate và capacity là dependency của recovery.
- Có mitigation an toàn nếu hai phương án chính chưa đạt gate.
- Recovery declaration dựa trên user/data evidence và stability window.
- Failback có preflight, approval và validation riêng.

## 44. Mẫu báo cáo kết quả diễn tập

~~~markdown
# Rollback / failover exercise report

## Exercise context
- Exercise ID:
- Date/time and timezone:
- Service / environment / region:
- Objective IDs:
- Sponsor / exercise lead:
- Participants / roles:
- Approved scope and change reference:

## Safety
- Safety lead:
- Stop conditions:
- Abort authority:
- Actual stop/abort events:
- Cleanup result:

## Scenario and decisions
- Inject/timeline:
- Incident severity:
- Decision points:
- Rollback/failover options:
- Authority/approval:
- Operator and observer:

## Technical evidence
- Artifact/config version:
- Operation IDs/states:
- Schema compatibility:
- Writer fencing:
- Recovery point/RPO:
- Target capacity/dependencies:
- Traffic routing:
- Queue/retry state:

## Recovery verification
- Critical user journeys:
- Data integrity/correctness:
- SLI/SLO:
- Backlog/freshness:
- Stability window:
- Residual risk:
- Recovery state: MITIGATED / RECOVERED / STABLE / FULLY RESTORED

## Findings and actions
| Finding | Evidence | Owner | Due date | Retest |
| --- | --- | --- | --- | --- |
| | | | | |

## Review
- What worked:
- What was unclear:
- What was not assessable:
- Next exercise:
~~~

## 45. Checklist trước khi kết thúc diễn tập

### Mục tiêu và governance

- [ ] Objective gắn với failure mode và capability cụ thể.
- [ ] Hình thức diễn tập phù hợp với evidence cần có.
- [ ] Scope, environment, region, tenant và traffic được phê duyệt.
- [ ] Roles, authority, observer và safety lead rõ.
- [ ] Stop condition, abort authority và cleanup plan được công bố.
- [ ] Incident thật có thể ưu tiên và dừng exercise ngay.

### Rollback và failover

- [ ] Artifact/config target được xác minh.
- [ ] Operation state không UNKNOWN trước thao tác đối nghịch.
- [ ] Schema/data compatibility được đánh giá.
- [ ] Writer/consumer fencing có evidence.
- [ ] Recovery point, RPO và authority rõ.
- [ ] Target capacity, identity, KMS, DNS và dependency sẵn sàng.
- [ ] Traffic shift có scope, sequence và stop condition.
- [ ] Queue/retry/idempotency được kiểm tra.
- [ ] Failback có kế hoạch riêng và không tự động.

### Recovery và closure

- [ ] Critical user journeys đạt.
- [ ] Data integrity/correctness/freshness được xác minh.
- [ ] SLI, latency, capacity và dependencies ổn định.
- [ ] Backlog/retry/dead-letter được xử lý theo policy.
- [ ] Stability window đạt.
- [ ] Degraded capability và residual risk được công bố.
- [ ] Recovery state được phân biệt với fully restored.
- [ ] Handover có owner, read-back và ACK.
- [ ] Findings có owner, deadline và retest.
- [ ] Evidence và decision log được lưu đúng nơi.

## Tổng kết

Diễn tập rollback, failover và xác nhận phục hồi phải kiểm chứng toàn bộ quyết định và điều kiện đi kèm, từ artifact/schema compatibility tới writer fencing, recovery point, traffic shift, data integrity và critical user journey. Rollback không tự động đảo ngược dữ liệu; failover không chỉ là chuyển traffic; health check xanh không chứng minh business recovery; failback cần một decision/change riêng.

Một chuỗi diễn tập đáng tin cậy là **mục tiêu và scope → preflight/authority → rollback hoặc failover decision → execution có guardrail → data và user validation → stability window → failback assessment → handover/closure → finding/action/retest**. Nếu một gate critical không đạt, defer hoặc abort là kết quả đúng. Thành công được chứng minh bằng evidence rằng dịch vụ và dữ liệu đáp ứng tiêu chí đã thống nhất, rủi ro còn lại được quản lý và đội có thể lặp lại quy trình an toàn trong điều kiện tương ứng.

