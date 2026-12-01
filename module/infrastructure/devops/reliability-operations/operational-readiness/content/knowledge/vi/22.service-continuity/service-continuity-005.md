# Đánh giá khả năng tiếp nhận tải và dữ liệu của môi trường dự phòng

Một môi trường dự phòng (disaster recovery environment, DR) có thể tồn tại, được bật monitoring và đồng bộ dữ liệu hằng ngày nhưng vẫn không thể tiếp nhận dịch vụ khi production gặp sự cố. Compute quota có thể không đủ, database replica có thể chậm, DNS hoặc firewall chưa cho phép traffic, secret đã hết hạn, license chỉ áp dụng cho primary, hoặc nhiều hệ thống cùng chuyển vùng làm shared dependency quá tải. Khi đó, kế hoạch DR có trên tài liệu nhưng mục tiêu khôi phục không đạt.

**Đánh giá khả năng tiếp nhận tải và dữ liệu của môi trường dự phòng** là quá trình chứng minh DR có thể chạy các workload đã xác định ở mức dịch vụ chấp nhận được, xử lý lượng dữ liệu cần thiết và duy trì tính toàn vẹn trong giới hạn RTO/RPO. Việc đánh giá phải xem xét toàn bộ đường đi: compute, network, storage, database, messaging, identity, DNS, secrets, observability, nhà cung cấp và con người vận hành.

Trong module DevOps Reliability Operations, đây là một phần của service continuity và Operational Readiness Review (ORR). Đội cần xác định tải nào phải được khôi phục, năng lực nào thực sự khả dụng trong tình huống thảm họa, dữ liệu nào có thể bị mất hoặc cần đối soát, thứ tự chuyển đổi và bằng chứng từ diễn tập. Một DR environment chỉ được xem là sẵn sàng khi năng lực và dữ liệu đã được kiểm chứng bằng phép thử đại diện, có owner và có giới hạn rõ ràng.

## 1. Xác định mục tiêu khôi phục trước khi đo capacity

Không thể đánh giá DR nếu chưa biết dịch vụ cần phục hồi ở mức nào. Mỗi service hoặc business capability có thể có yêu cầu khác nhau về thời gian gián đoạn, lượng dữ liệu có thể mất và mức chức năng tối thiểu cần duy trì.

### Các khái niệm cần thống nhất

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng ở mức đã định sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được biểu diễn bằng khoảng thời gian dữ liệu.
- **MTPD/MAO (Maximum Tolerable Period of Disruption / Maximum Acceptable Outage):** khoảng gián đoạn tối đa mà nghiệp vụ có thể chịu trước khi hậu quả vượt ngưỡng chấp nhận.
- **Recovery tier:** cấp độ phục hồi, mô tả mức đầu tư và khả năng sẵn sàng của môi trường dự phòng.
- **Minimum viable service:** tập chức năng tối thiểu cần hoạt động để nghiệp vụ tiếp tục an toàn.
- **Recovery capacity:** năng lực DR có thể cung cấp trong kịch bản đã xác định, sau khi trừ quota, contention và tài nguyên không khả dụng.
- **Failover:** chuyển workload hoặc traffic từ môi trường primary sang môi trường dự phòng.
- **Failback:** chuyển dịch vụ trở lại primary hoặc một môi trường được chỉ định sau khi đã phục hồi và đồng bộ dữ liệu.

RTO không chỉ là thời gian boot máy hoặc start pod. Nó thường bao gồm phát hiện, quyết định, quyền phê duyệt, fencing primary, khởi động hoặc scale workload, xác minh dữ liệu, chuyển traffic và kiểm tra hành trình nghiệp vụ. RPO không tự động bằng replication interval; phải đo điểm dữ liệu thực sự có thể phục hồi sau khi dừng ghi.

### Gắn mục tiêu với hành trình nghiệp vụ

Một dịch vụ có thể có nhiều lớp chức năng:

| Capability | Mức phục hồi tối thiểu | RTO/RPO cần xác định |
|---|---|---|
| Đăng nhập và xác thực | Người dùng hợp lệ truy cập được | RTO, dữ liệu identity và session cần giữ |
| Tạo đơn | Ghi nhận đơn mới và trạng thái nhất quán | RTO, RPO của order và outbox |
| Thanh toán | Không ghi nhận giao dịch sai hoặc trùng | RTO, RPO và đối soát với provider |
| Tra cứu | Đọc dữ liệu gần nhất trong giới hạn | RTO và freshness |
| Báo cáo | Có thể trì hoãn hoặc chạy lại | RTO theo batch window, RPO theo nguồn |
| Notification | Có thể xếp hàng và gửi bù | RTO, retention và duplicate handling |

Không nên gán một RTO/RPO chung cho mọi dữ liệu nếu các capability có mức criticality khác nhau. Ví dụ, mất một vài phút dữ liệu cache có thể chấp nhận được, nhưng mất transaction ledger hoặc trạng thái thanh toán có thể không.

## 2. Xác định recovery tier và chế độ DR

Recovery tier mô tả mức sẵn sàng của DR environment. Tên tier có thể khác giữa các tổ chức; cần ghi rõ trạng thái tài nguyên, thời gian kích hoạt, dữ liệu và capacity thay vì chỉ ghi “hot” hoặc “warm”.

### Các mô hình thường gặp

| Mô hình | Trạng thái môi trường dự phòng | Điểm mạnh | Rủi ro cần đánh giá |
|---|---|---|---|
| Backup and restore / cold | Tài nguyên phần lớn chưa chạy; cần provision và restore | Chi phí thấp | Thời gian restore và provision có thể vượt RTO |
| Pilot light | Thành phần cốt lõi hoặc data plane tối thiểu đã sẵn sàng | Có nền tảng để khởi động nhanh hơn cold | Phần ứng dụng, quota và network vẫn cần kích hoạt |
| Warm standby | Một phần workload chạy ở capacity thấp, dữ liệu được replicate | Có thể scale lên trong thời gian tương đối ngắn | Scale-up time, quota và data lag phải được thử |
| Hot standby | Workload và dữ liệu gần sẵn sàng, có thể chuyển traffic nhanh | RTO thấp hơn | Chi phí, đồng bộ và split-brain risk |
| Active-active | Nhiều site cùng phục vụ traffic | Có thể chịu lỗi site và phân phối tải | Consistency, conflict resolution, routing và operational complexity |

Một môi trường hot standby chưa chắc có đủ capacity nếu chỉ chạy một phần replica. Active-active cũng không tự động loại bỏ nhu cầu DR: cả hai site có thể cùng bị ảnh hưởng bởi lỗi logic, credential, control plane hoặc shared dependency.

### Ghi rõ phạm vi tier

Mỗi service cần nêu:

- Recovery tier được phê duyệt.
- Thành phần đã chạy sẵn và thành phần cần provision.
- Dữ liệu nào được replicate, snapshot hoặc restore.
- Capacity tại trạng thái bình thường và sau activation.
- Thời gian scale, restore, DNS/routing và validation.
- Dependency dùng chung với primary.
- Kịch bản mà tier không đáp ứng được.
- Owner chấp nhận residual risk.

## 3. Lập inventory workload cần chuyển sang DR

Capacity chỉ có ý nghĩa khi biết workload nào sẽ chạy. Không nên lấy toàn bộ cấu hình production rồi giả định DR phải chạy giống hệt, cũng không nên giảm replica tùy ý mà không hiểu tác động nghiệp vụ.

### Phân loại workload

- **Critical synchronous path:** API hoặc service trực tiếp phục vụ hành trình trọng yếu.
- **Data plane:** database, cache, object storage, search và message broker.
- **Asynchronous processing:** consumer, worker, scheduled task và event processor.
- **Control plane:** deployment controller, scheduler, configuration service và identity.
- **Observability:** metrics, logs, traces, alert routing và incident tooling.
- **Batch/maintenance:** backup, reconciliation, compaction, report và cleanup.
- **Support tooling:** admin console, bastion, automation và recovery scripts.

Với mỗi workload, cần ghi owner, priority, dependency, minimum replicas, CPU/memory, storage, network, connection pool, throughput, startup time, health check và điều kiện scale.

### Xác định thứ tự phục hồi

Không phải workload nào cũng khởi động đồng thời. Một thứ tự tham khảo:

1. Network, DNS, routing, identity và security controls.
2. Storage, database và key management.
3. Messaging, cache và shared platform services.
4. Critical application services.
5. Worker và consumer phục vụ giao dịch thiết yếu.
6. User ingress, API gateway và customer-facing routes.
7. Reporting, analytics và batch workload.
8. Non-critical tools và background maintenance.

Thứ tự thực tế phải theo dependency graph. Ví dụ, application không thể phục hồi nếu secret manager hoặc certificate authority chưa sẵn sàng. Cần xác định những dependency có thể được phục hồi song song và những dependency bắt buộc hoàn thành trước.

### Minimum viable service

Nếu DR không đủ capacity cho toàn bộ production peak, service owner cần xác định chế độ tối thiểu:

- Chức năng nào phải giữ.
- Chức năng nào có thể tạm tắt hoặc giảm chất lượng.
- Tenant hoặc transaction class nào được ưu tiên.
- Rate limit hoặc quota nào được áp dụng.
- Dữ liệu nào cần được ghi bền vững.
- Người dùng được thông báo thế nào.
- Điều kiện để mở lại chức năng bị hạn chế.

Degraded mode phải an toàn về nghiệp vụ và dữ liệu. Không được tắt kiểm tra quan trọng hoặc cho phép giao dịch không nhất quán chỉ để tăng throughput.

## 4. Xây dựng capacity model cho DR

DR capacity cần được tính từ nhu cầu sau failover và tài nguyên thực sự có thể cấp. Số CPU hoặc số node được khai báo trong IaC không chứng minh rằng cloud quota, subnet IP, license hoặc downstream dependency có thể đáp ứng.

### Xác định demand

Dữ liệu đầu vào nên gồm:

- Peak traffic theo giờ/ngày/mùa.
- Request rate và concurrency.
- Transaction mix và chi phí xử lý mỗi loại.
- Batch và scheduled workload.
- Message arrival rate và backlog cần drain.
- Số tenant hoặc người dùng đồng thời.
- Growth forecast trong thời gian giữa hai lần review.
- Retry amplification khi dependency lỗi.
- Cold cache và connection warm-up sau failover.

Không chỉ lấy average traffic. DR thường được kích hoạt đúng lúc có tải bất thường hoặc khi nhiều dịch vụ cần chuyển vùng cùng lúc.

### Tính capacity có thể sử dụng

Có thể mô hình hóa:

\[
C_{\text{usable}} =
\min(C_{\text{compute}}, C_{\text{network}}, C_{\text{storage}},
C_{\text{database}}, C_{\text{quota}}, C_{\text{dependency}})
\]

Trong đó mỗi thành phần được quy đổi về khả năng phục vụ workload hoặc throughput phù hợp. Capacity thực tế bị giới hạn bởi thành phần yếu nhất, không phải tổng tài nguyên danh nghĩa.

Một cách đơn giản để đánh giá headroom:

\[
H = \frac{C_{\text{usable}} - D_{\text{required}}}
{C_{\text{usable}}} \times 100\%
\]

Trong đó \(D_{\text{required}}\) là demand cần phục vụ ở kịch bản DR. Headroom phải đủ cho burst, failover overhead và tăng trưởng. Ngưỡng chấp nhận cần được xác định theo workload, không dùng một tỷ lệ chung cho mọi service.

### Ví dụ tính toán

Giả sử Order API cần xử lý 2.400 request/s trong kịch bản DR. Một pod đã được load test ổn định ở 120 request/s với latency và error rate đạt mục tiêu. Năng lực ứng dụng tối thiểu về lý thuyết là:

\[
N_{\text{pods}} = \left\lceil \frac{2400}{120} \right\rceil = 20
\]

Nếu muốn duy trì 25% headroom, demand capacity cần được kiểm tra ở ít nhất 3.000 request/s, tương ứng 25 pod theo benchmark này. Nhưng con số 25 chỉ có ý nghĩa nếu node, CPU quota, database connections, network, ingress và dependency đều đáp ứng. Nếu DR cluster chỉ có quota cho 18 pod, ứng dụng chưa đủ capacity dù manifest cho phép 25 replica.

Benchmark phải được đo trên cấu hình gần với DR thật. Không nên lấy kết quả máy lớn hơn hoặc môi trường có cache nóng để suy ra năng lực DR.

### Tính cả contention giữa các dịch vụ

Nếu DR site dùng chung cho nhiều service, capacity cần được đánh giá ở cấp site:

\[
D_{\text{site}} = \sum_{i=1}^{n} D_i
\]

Không được giả định mọi dịch vụ sẽ failover độc lập nếu một sự cố region có thể khiến nhiều service cùng chuyển sang DR. Cần xác định:
- Dịch vụ nào cùng chịu một failure domain.
- Tải tổng hợp khi tất cả cùng chuyển.
- Thứ tự hoặc priority khi capacity thiếu.
- Resource reservation hoặc quota riêng.
- Mức overcommit được chấp nhận.
- Cơ chế admission control khi DR site gần giới hạn.

## 5. Kiểm tra compute và nền tảng chạy workload

Compute là một phần của capacity, nhưng cần xem cả quota, placement, startup và khả năng scale trong thời gian RTO.

### VM, node và container capacity

Kiểm tra:

- Số VM/node có thể cấp ngay.
- Instance type và CPU architecture.
- CPU/memory request, limit và overcommit.
- Node pool, autoscaling limit và provisioning time.
- Container registry và image pull throughput.
- Pod density và IP address capacity.
- Availability zone và failure domain.
- Runtime, kernel, driver và platform version.
- License hoặc quota theo core/instance.
- Admission policy và security agent.

### Startup và warm-up

Workload có thể cần thời gian để:

- Kéo image.
- Mount volume.
- Lấy secret và certificate.
- Khởi tạo connection pool.
- Nạp cache hoặc model.
- Chạy migration hoặc schema check.
- Đăng ký service discovery.
- Hoàn tất health check.

Cần đo thời gian từ lúc kích hoạt DR đến khi service thực sự nhận traffic thành công. Pod ở trạng thái Running chưa có nghĩa đã sẵn sàng phục vụ.

### CPU và memory

Load test cần theo dõi:

- CPU utilization và throttling.
- Memory working set và OOM.
- Garbage collection hoặc runtime pause.
- Thread pool và in-flight requests.
- Context switching và run queue.
- Queue nội bộ của ứng dụng.

Nếu DR node nhỏ hơn primary, cần kiểm chứng latency và throughput dưới tải mục tiêu. Không thể suy ra hiệu năng tuyến tính theo số core khi workload bị giới hạn bởi lock, I/O hoặc dependency.

## 6. Kiểm tra network và khả năng tiếp nhận traffic

Một DR environment có thể chạy ứng dụng nhưng không nhận được traffic do thiếu IP, route, firewall, DNS, certificate hoặc capacity ở load balancer.

### Network readiness

Kiểm tra:

- CIDR và subnet capacity.
- IP address còn khả dụng cho node, pod, endpoint và load balancer.
- Route table, peering, transit gateway hoặc private link.
- Firewall/security group và network policy.
- NAT gateway, egress bandwidth và port exhaustion.
- DNS zone, record, TTL và resolver.
- Public/private endpoint và certificate.
- WAF, API gateway, ingress controller và rate limit.
- VPN, partner connectivity và allowlist.
- Network path đến database, broker, identity và provider.

### Traffic steering

Xác định cơ chế chuyển traffic:

- DNS failover.
- Global load balancer.
- Anycast hoặc traffic manager.
- CDN origin switch.
- BGP/route advertisement.
- Manual change theo runbook.

Cần đo thời gian propagation và cache behavior. DNS TTL thấp không bảo đảm mọi client cập nhật ngay; một số resolver hoặc client có thể cache lâu hơn. Với kết nối persistent, cần biết client sẽ reconnect thế nào.

### Kiểm tra ingress và egress

Không chỉ thử truy cập trang chủ. Cần xác minh các luồng nghiệp vụ thực:

- Client → gateway → application.
- Application → database.
- Application → payment/identity provider.
- Application → broker và object storage.
- Workload → telemetry.
- Operator → management endpoint theo access policy.

Cần thử cả allow và deny để bảo đảm DR không vô tình mở rộng bề mặt mạng khi kích hoạt.

## 7. Đánh giá storage, database và khả năng phục hồi dữ liệu

Khả năng tiếp nhận dữ liệu gồm dung lượng, IOPS, throughput, latency, replication, consistency, encryption và khả năng phục hồi sau corruption.

### Storage capacity

Kiểm tra:

- Dung lượng đã dùng và growth rate.
- Free space và inode.
- IOPS, throughput và latency.
- Snapshot/backup size và restore time.
- Volume attachment limit.
- Encryption key và key access.
- Retention và lifecycle policy.
- Replication mode và lag.
- Cross-zone/region data transfer quota.

Một volume có đủ dung lượng nhưng không đủ IOPS vẫn có thể làm database hoặc application không đạt latency mục tiêu.

### Database readiness

Với mỗi database, cần ghi:

- Engine/version và topology.
- Primary/replica role.
- Replication mode và replication lag.
- Commit/ack semantics.
- Connection limit và pool configuration.
- Storage throughput và IOPS.
- Backup/PITR availability.
- Restore duration.
- Schema migration compatibility.
- Encryption key, credentials và network path.
- Read/write endpoint và failover behavior.

### Replication lag và RPO

Với asynchronous replication, DR replica có thể chưa nhận những transaction mới nhất khi primary lỗi. Cần đo replication lag theo thời gian và số transaction/LSN/offset tùy hệ thống.

Nếu RPO là 5 phút, bằng chứng phải cho thấy điểm phục hồi thực tế trong các kịch bản kiểm thử nằm trong giới hạn đó. Replication lag trung bình thấp không đủ nếu tail lag vượt RPO hoặc có khoảng mất kết nối.

Với synchronous replication, cần đánh giá trade-off về latency, quorum và khả năng ghi khi mất link giữa các site. Sync replication không loại bỏ mọi rủi ro: lỗi logic, xóa nhầm hoặc corruption có thể được replicate sang DR.

### Data acceptance gate

Trước khi cho phép DR nhận write hoặc phục vụ giao dịch, cần kiểm tra:

- Database recovery hoàn tất.
- Replication state và recovery point được xác định.
- Schema/version tương thích với ứng dụng.
- Transaction log hoặc sequence không có gap ngoài giới hạn.
- Referential integrity và business invariant.
- Row count hoặc checksum/reconciliation cho dữ liệu quan trọng.
- Outbox/inbox và message state nhất quán.
- Encryption key và secret có thể truy cập.
- Dữ liệu stale hoặc mất trong giới hạn RPO.
- Owner nghiệp vụ chấp nhận trạng thái dữ liệu.

Không chỉ kiểm tra database process “healthy”. Cần xác minh dữ liệu có thể dùng an toàn cho nghiệp vụ.

### Backup và replication bổ trợ nhau

Replication giúp DR có bản sao gần thời gian thực nhưng có thể sao chép cả thao tác xóa nhầm hoặc corruption. Backup/PITR cung cấp khả năng quay về điểm trước lỗi nếu retention và restore test đáp ứng. Cần xác định khi nào failover replica, khi nào restore backup và ai quyết định.

## 8. Kiểm tra messaging, cache và dữ liệu bất đồng bộ

Các hệ thống bất đồng bộ thường bị bỏ quên trong DR test. Application có thể nhận traffic nhưng queue/topic, consumer offset hoặc cache chưa sẵn sàng.

### Queue và event stream

Kiểm tra:

- Queue/topic có tồn tại tại DR không.
- Message replication hoặc mirror mode.
- Retention và storage capacity.
- Consumer group offset.
- Ordering và partition mapping.
- DLQ/retry queue.
- Producer/consumer credentials.
- Throughput và quota.
- Lag khi failover.
- Replay procedure và idempotency.

Nếu broker không replicate message, cần biết message nào có thể mất và nguồn nào có thể tái tạo. Không tự động replay toàn bộ event nếu consumer side effect không idempotent.

### Cache

Cache có thể được rebuild hoặc replicate. Cần xác định:

- Cache có phải source of truth không.
- Cold-start load và warm-up time.
- Hit ratio sau failover.
- Connection limit và eviction policy.
- TTL và stale data behavior.
- Cache stampede khi nhiều client cùng miss.
- Cơ chế giới hạn request đến database trong warm-up.

Nếu cache rỗng sau failover, database có thể bị quá tải dù capacity database đủ cho steady-state traffic.

### Scheduled jobs và workers

Không phải mọi job nên tự động chạy ở DR. Cần kiểm tra:
- Scheduler có thể active đồng thời ở hai site không.
- Distributed lock hoặc leader election.
- Job execution record và checkpoint được replicate không.
- Catch-up policy và missed schedule.
- Idempotency và duplicate side effect.
- Worker concurrency và backlog drain.
- Thứ tự khởi động so với database và broker.

## 9. Xác minh dependency và shared service

DR application phụ thuộc vào nhiều dịch vụ ngoài chính workload. Một dependency chỉ có ở primary hoặc có capacity giới hạn có thể khiến failover không thành công.

### Dependency inventory

Bao gồm:

- Identity provider, SSO và MFA.
- DNS, certificate authority và secret manager.
- KMS/HSM và encryption key.
- Database, cache, object storage.
- Message broker, event bus và scheduler.
- Payment, email, SMS và external API.
- API gateway, WAF, CDN và load balancer.
- Observability và incident management.
- License server và vendor control plane.
- Backup catalog và recovery tooling.

Với mỗi dependency, ghi owner, endpoint DR, authentication, quota, network route, support coverage, recovery order và fallback.

### Shared dependency và correlated failure

Một số dependency có thể nằm ngoài DR region nhưng vẫn được dùng chung. Cần xác định:
- Dependency có cùng failure domain với primary không.
- Có capacity cho toàn bộ DR workload không.
- Identity hoặc KMS có thể bị ảnh hưởng bởi region outage không.
- License hoặc vendor control plane có thể cấp quyền khi primary mất không.
- DNS/management plane có hoạt động độc lập không.
- Có dependency vòng khiến recovery không thể bắt đầu không.

Cần phát hiện circular dependency, ví dụ cần identity provider để truy cập secret manager trong khi identity provider lại cần database đang được phục hồi.

## 10. Tính toán khả năng phục vụ khi nhiều dịch vụ failover

DR site thường được chia sẻ. Một service có thể đủ capacity khi test riêng nhưng thiếu capacity khi các service khác cùng chuyển.

### Capacity reservation

Có thể phân bổ theo:

- Dedicated capacity cho dịch vụ critical.
- Reserved quota hoặc node pool.
- Priority class và resource quota.
- Admission control theo business criticality.
- Giới hạn workload non-critical.
- Kịch bản giảm tải hoặc tạm dừng batch.
- Thỏa thuận capacity với cloud/provider.

Không nên chỉ dựa vào autoscaling nếu provider quota không cho phép scale vượt giới hạn hoặc autoscaler/control plane phụ thuộc vào site đang gặp sự cố.

### Workload prioritization

Khi capacity có hạn, xác định trước thứ tự:

1. Control và security services cần để vận hành DR.
2. Data services và transaction path trọng yếu.
3. User-facing critical APIs.
4. Messaging/worker phục vụ giao dịch quan trọng.
5. Supporting services.
6. Batch, analytics và non-critical workload.

Priority cần được business owner phê duyệt. Không tự động bỏ các worker hoặc batch nếu chúng là điều kiện để bảo đảm tính đúng đắn của giao dịch.

### Load shedding và degraded mode

Có thể tạm:
- Giới hạn request theo tenant hoặc chức năng.
- Tắt chức năng không thiết yếu qua feature flag.
- Hoãn báo cáo và batch.
- Giảm độ phân giải hoặc tần suất dữ liệu không trọng yếu.
- Tạm ngừng một số consumer có thể chạy bù sau.
- Bật read-only mode nếu write path chưa an toàn.

Mọi degraded mode cần có điều kiện kích hoạt, owner, thông báo, metric theo dõi và tiêu chí thoát. Không được giảm kiểm soát bảo mật, authorization hoặc data integrity để tăng capacity.

## 11. Đánh giá khả năng phục hồi dữ liệu và tính nhất quán

DR phải trả lời được dữ liệu nào có sẵn, dữ liệu nào có thể mất, dữ liệu nào cần đối soát và lúc nào có thể mở write.

### Data classification theo mức quan trọng

| Nhóm dữ liệu | Yêu cầu cần xác định |
|---|---|
| Transaction/ledger | RPO, consistency, reconciliation và duplicate prevention |
| Customer/account | RPO, privacy, access và referential integrity |
| Configuration | Version, source of truth và cách khôi phục |
| Session/cache | Có thể mất hay cần replicate; TTL và reauthentication |
| Event/message | Retention, offset, replay và idempotency |
| Analytics/report | Có thể rebuild từ source nào và trong bao lâu |
| Audit/security logs | Retention, integrity, access và khả năng truy cập độc lập |

### Recovery point và data freshness

Cần ghi timestamp hoặc sequence của recovery point. Không chỉ nói “replication healthy”. Với mỗi data set, xác định:
- Last durable write tại primary.
- Last replicated/committed point tại DR.
- Lag và thời điểm đo.
- Khoảng dữ liệu có thể mất.
- Transaction hoặc event đang in-flight.
- Phương án reconcile sau khi phục hồi.

### Tránh split-brain

Split-brain xảy ra khi primary và DR cùng nhận write mà không có cơ chế phân định quyền ghi. Hậu quả có thể là conflict, duplicate hoặc mất dữ liệu.

Trước khi promote DR:
- Fencing hoặc cô lập primary theo quy trình.
- Xác nhận primary không còn nhận write.
- Kiểm tra quorum/lease/epoch nếu nền tảng hỗ trợ.
- Chỉ định writer endpoint duy nhất.
- Xác minh routing và credentials.
- Ghi nhận thời điểm chuyển writer.
- Kiểm thử client reconnect và stale DNS cache.

Không mở write ở DR chỉ vì primary không phản hồi. Cần xác định primary đã được fencing hoặc quyết định failover đã được authority chấp thuận.

### Đối soát sau failover

Sau khi service hoạt động, có thể cần:
- So sánh transaction IDs/sequence.
- Đối chiếu payment provider hoặc external ledger.
- Kiểm tra outbox/inbox.
- Phát hiện duplicate event.
- Rebuild materialized view hoặc cache.
- Kiểm tra referential integrity.
- Ghi nhận dữ liệu bị mất trong RPO.
- Thông báo business owner và xử lý giao dịch chưa xác định.

## 12. Kiểm thử tải trên DR environment

Không thể chứng minh capacity bằng cấu hình hoặc phép tính lý thuyết đơn thuần. Cần load test trong môi trường đại diện, có workload mix, data size và dependency gần với production.

### Các profile tải

- **Steady state:** tải bình thường sau failover.
- **Peak:** peak traffic dự kiến trong business window.
- **Burst:** traffic tăng nhanh khi client reconnect hoặc retry.
- **Backlog drain:** vừa phục vụ request mới vừa xử lý backlog.
- **Cold start:** cache rỗng, connection pool chưa warm và image vừa được kéo.
- **Dependency degradation:** một dependency chậm hoặc giới hạn throughput.
- **Multi-service failover:** nhiều service cùng chuyển vào DR.
- **Growth scenario:** demand dự báo đến lần capacity review tiếp theo.

### Kiểm tra workload mix

Request rate tổng thể có thể che giấu loại giao dịch nặng. Test cần mô phỏng tỷ lệ:
- Read/write.
- Transaction và query phức tạp.
- Payload size.
- Tenant distribution.
- API và background jobs.
- Cache hit/miss.
- Message arrival và consumer processing.

Dùng dữ liệu thử đã được kiểm soát và không sao chép dữ liệu nhạy cảm production nếu không có cơ sở, bảo vệ và phê duyệt phù hợp.

### Tiêu chí đạt

- Throughput đạt demand đã xác định.
- p95/p99 latency trong mục tiêu hoặc degraded SLO được phê duyệt.
- Error rate và business failure rate trong giới hạn.
- CPU/memory/IOPS/network còn headroom.
- Database connection và lock wait không bão hòa.
- Queue age/consumer lag không tăng mất kiểm soát.
- Autoscaling hoàn thành trong thời gian cần thiết.
- Dependency quota không bị vượt.
- Data integrity và business reconciliation đạt.
- Recovery time đo được nằm trong RTO.

### Không chỉ đo peak throughput

Cần giữ tải đủ lâu để quan sát memory leak, storage growth, connection leak, throttling và retry accumulation. Một test đạt 10 phút nhưng fail sau 2 giờ chưa chứng minh DR đủ capacity cho một outage dài.

## 13. Kiểm thử RTO, RPO và toàn bộ failover path

RTO/RPO cần được đo trong một bài diễn tập đầu-cuối, không ghép từ các con số riêng lẻ của từng thành phần.

### RTO timeline

Ghi các mốc:
- T0: sự cố bắt đầu hoặc được xác định.
- T1: detection/alert.
- T2: incident declared và quyết định DR.
- T3: primary fencing hoặc isolation.
- T4: data recovery/replica promotion.
- T5: infrastructure và application ready.
- T6: traffic chuyển sang DR.
- T7: business validation pass.
- T8: service đạt mức vận hành mục tiêu.

RTO phải được đo theo định nghĩa đã thống nhất, ví dụ từ lúc incident declared đến khi minimum viable service phục hồi. Không loại bỏ thời gian approval, DNS propagation hoặc data validation nếu chúng là phần bắt buộc của recovery.

### RPO measurement

Tạo dữ liệu kiểm thử có sequence hoặc timestamp xác định, sau đó:
- Ghi nhận điểm write cuối tại primary.
- Mô phỏng mất site hoặc mất replication link.
- Promote DR theo runbook.
- Xác định transaction/event cuối cùng có mặt.
- Đo khoảng dữ liệu mất hoặc chậm.
- Đối chiếu với RPO đã phê duyệt.

Không giả định replication lag tại thời điểm bình thường đại diện cho lag trong lúc link bị suy giảm.

### Các kịch bản cần diễn tập

- Mất toàn bộ primary region.
- Mất một availability zone.
- Mất network replication.
- Database primary failover.
- Corruption hoặc xóa nhầm dữ liệu.
- Identity/KMS/DNS dependency gián đoạn.
- DR quota thiếu hoặc provider không cấp đủ capacity.
- Nhiều service failover cùng lúc.
- Consumer backlog lớn sau khi khôi phục.
- Failback về primary sau thời gian chạy ở DR.

Test cần có scope, blast radius, điều kiện dừng, người phê duyệt, rollback và kế hoạch bảo vệ production.

## 14. Monitoring và cảnh báo cho DR readiness

DR readiness thay đổi theo thời gian. Replication lag, quota, certificate, license, image retention và dependency có thể suy giảm sau lần diễn tập gần nhất.

### Capacity signals

- Available CPU/memory và node capacity.
- Pod/VM quota và autoscaling max.
- Subnet/IP headroom.
- Storage free space, IOPS và throughput.
- Database connection limit và replica capacity.
- Load balancer, NAT và network bandwidth.
- Queue/broker throughput và storage.
- Provider quota và license availability.

### Data readiness signals

- Replication lag theo data set.
- Last successful replication.
- Backup age và restore test age.
- Recovery point timestamp.
- Backup integrity/restore validation.
- Consumer lag và offset age.
- Object replication status.
- KMS key accessibility.
- Schema/version compatibility.

### Operational signals

- DR service health và synthetic journey.
- Image/manifest availability.
- Secret/certificate expiry.
- DNS/routing configuration drift.
- Runbook và automation version.
- On-call access và break-glass readiness.
- Last successful failover exercise.
- Outstanding DR action items.

Alert cần có owner và runbook. Ví dụ, replication lag vượt RPO budget cần cảnh báo trước khi sự cố xảy ra; provider quota sắp cạn cần action trước khi failover.

## 15. Runbook failover và failback

Runbook phải chuyển các điều kiện kỹ thuật thành quyết định và hành động có thể thực hiện được. Mỗi bước cần precondition, owner, expected result, timeout, rollback và evidence.

### Failover sequence tham khảo

1. Mở incident và chỉ định incident commander.
2. Xác nhận failure scope và quyết định kích hoạt DR theo authority.
3. Thông báo các đội và stakeholder cần thiết.
4. Fence hoặc cô lập primary để tránh split-brain.
5. Kiểm tra recovery point, replication lag và RPO.
6. Xác minh network, DNS, identity, KMS, secret và certificate tại DR.
7. Khởi động data services và promote writer theo quy trình.
8. Khởi động critical workloads theo dependency order.
9. Scale capacity và áp dụng workload priority/degraded mode.
10. Chuyển traffic và kiểm tra routing.
11. Chạy synthetic và business validation.
12. Theo dõi latency, errors, saturation, queue age và data integrity.
13. Công bố trạng thái và duy trì incident monitoring.
14. Ghi nhận thời điểm, quyết định và RTO/RPO thực tế.

### Failback

Failback không đơn giản là đổi DNS về primary. Cần:
- Khôi phục và harden primary.
- Xác định site nào là source of truth hiện tại.
- Đồng bộ dữ liệu ngược hoặc migrate state có kiểm soát.
- Giải quyết transaction/event phát sinh tại DR.
- Xác minh replication direction và lag.
- Fencing writer cũ và chuyển writer theo một trình tự duy nhất.
- Chuyển traffic từng bước nếu phù hợp.
- Theo dõi lỗi và consistency.
- Giữ DR có thể phục hồi lại.
- Đóng incident và cập nhật inventory/runbook.

Không failback chỉ vì primary đã “online”. Cần chứng minh primary có đủ capacity và dữ liệu đồng bộ trước khi chuyển tải.

## 16. Mẫu DR capacity và data readiness record

Mẫu sau minh họa cấu trúc hồ sơ đánh giá. Giá trị phải lấy từ môi trường thực và test evidence.

~~~yaml
dr_readiness:
  service: order-api
  owner: commerce-platform
  primary_region: region-a
  recovery_region: region-b
  recovery_tier: warm-standby

  objectives:
    rto_minutes: 60
    rpo_minutes: 5
    minimum_viable_service:
      - create_order
      - read_order
      - payment_status

  workload:
    peak_requests_per_second: 2400
    target_test_requests_per_second: 3000
    minimum_replicas: 20
    tested_replicas: 25
    worker_backlog_drain_target_minutes: 30

  capacity:
    compute_quota_verified: true
    node_capacity_verified: true
    subnet_ip_headroom_verified: true
    storage_iops_verified: true
    database_connections_verified: true
    network_throughput_verified: true
    provider_quota_verified: true
    shared_site_contention_tested: true

  data:
    replication_mode: asynchronous
    measured_replication_lag_seconds: 90
    recovery_point_verified: true
    integrity_check_passed: true
    business_reconciliation_passed: true
    backup_restore_tested: true
    split_brain_fencing_tested: true

  dependencies:
    dns_ready: true
    identity_ready: true
    kms_ready: true
    secrets_ready: true
    broker_ready: true
    external_provider_ready: true
    observability_ready: true

  tests:
    peak_load_test: "evidence-reference"
    cold_start_test: "evidence-reference"
    multi_service_failover: "evidence-reference"
    failover_exercise: "evidence-reference"
    failback_exercise: "evidence-reference"

  evidence:
    last_exercise: "YYYY-MM-DD"
    measured_rto_minutes: 48
    measured_rpo_minutes: 2
    owner_approval: "approval-reference"
    open_risks: []

  review:
    status: ready
    next_review: "YYYY-MM-DD"
~~~

Số liệu trong mẫu chỉ minh họa và không phải cam kết production. Ví dụ measured replication lag 90 giây phải được so với RPO đã định; nếu RPO là 5 phút thì con số này có thể nằm trong giới hạn ở thời điểm đo, nhưng vẫn cần kiểm tra phân bố lag, outage scenario và recovery point thực tế.

## 17. Ví dụ: đánh giá DR cho Order API

Một nền tảng thương mại điện tử chạy Order API ở region-a và có warm standby tại region-b. Mục tiêu được phê duyệt là RTO 60 phút, RPO 5 phút cho order database và khả năng phục vụ tối thiểu 2.400 request/s.

### Capacity assessment

Load test cho thấy một pod xử lý ổn định 120 request/s với p95 và error rate trong mục tiêu. Để có headroom, nhóm kiểm thử ở 3.000 request/s và 25 pod. Kết quả cho thấy application còn headroom nhưng database connection pool bắt đầu chạm giới hạn khi payment status query tăng.

Đội kiểm tra database replica, tăng pool theo giới hạn database đã thử tải, đồng thời xác minh worker batch không chiếm hết connection trong failover. Họ kiểm tra quota node, IP subnet, NAT throughput và load balancer trước khi đánh dấu capacity pass.

### Data assessment

Database dùng asynchronous replication. Trong điều kiện bình thường, lag đo được khoảng 90 giây. Đội thực hiện failover exercise bằng transaction có sequence, xác định recovery point và đối chiếu order, outbox cùng payment state. Kết quả mất dữ liệu nằm trong RPO đã phê duyệt, nhưng một số payment status cần reconciliation với provider trước khi mở đầy đủ chức năng.

### Failover test

Diễn tập ghi nhận:
- Detection và incident declaration.
- Fencing primary.
- Promotion database replica.
- Scale application.
- Mở network route và chuyển traffic.
- Chạy synthetic checkout và order lookup.
- Theo dõi backlog và payment reconciliation.

Measured RTO là 48 phút, nằm trong mục tiêu 60 phút. Đội vẫn ghi nhận action item về thời gian DNS propagation và connection warm-up. Readiness chỉ được chấp nhận khi action có owner, deadline và biện pháp bù phù hợp với criticality.

### Kết luận đánh giá

DR có thể phục vụ workload đã định trong kịch bản kiểm thử, nhưng chỉ được xem là ready với điều kiện payment reconciliation hoàn tất và capacity test đa dịch vụ vẫn đạt. Service owner và business owner cần phê duyệt giới hạn degraded mode và chấp nhận residual risk.

## 18. Những sai lầm thường gặp

**Chỉ kiểm tra DR có máy chủ hoặc cluster.** Tài nguyên tồn tại không chứng minh có đủ capacity. Cần load test và quota verification.

**Dùng average traffic để tính capacity.** Failover có thể trùng peak, burst và retry. Cần kịch bản peak, burst và multi-service.

**Giả định autoscaling luôn tăng được tài nguyên.** Quota, IP, node pool hoặc provider capacity có thể chặn scale. Cần xác minh giới hạn thực.

**Chỉ test từng service riêng lẻ.** Shared database, network và platform có thể quá tải khi nhiều service cùng chuyển. Cần test contention ở cấp site.

**Coi replication healthy là dữ liệu an toàn.** Lag có thể vượt RPO hoặc corruption được replicate. Cần recovery point, integrity và reconciliation.

**Đồng nhất replication interval với RPO.** RPO cần đo dữ liệu thực sự có thể phục hồi trong failure scenario.

**Mở write ở DR khi primary chưa được fencing.** Có thể tạo split-brain và conflict. Cần xác nhận writer duy nhất.

**Chỉ test ứng dụng, bỏ qua dependency.** DNS, KMS, identity, certificate, broker và external provider có thể ngăn recovery.

**Không kiểm tra cold cache và backlog.** Khi failover, cache miss và retry có thể tạo tải lớn hơn steady state. Cần warm-up và drain test.

**Chỉ đo thời gian khởi động pod.** RTO gồm decision, data promotion, routing và business validation. Cần đo end-to-end.

**Không diễn tập failback.** Chuyển về primary có thể gây mất dữ liệu hoặc downtime mới. Cần kiểm thử đồng bộ ngược và writer transition.

**Không cập nhật readiness sau thay đổi.** Tăng tải, đổi schema, quota hoặc dependency có thể làm kết quả test cũ mất hiệu lực. Cần trigger review.

## 19. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận DR environment có thể tiếp nhận workload và dữ liệu theo mục tiêu đã được business/service owner phê duyệt.

Các câu hỏi cần trả lời:

- RTO, RPO, MTPD và minimum viable service đã được xác định chưa?
- Recovery tier và phạm vi workload đã rõ chưa?
- Có inventory dependency và thứ tự phục hồi không?
- Compute, node, network, IP, storage, IOPS, database và quota đã được xác minh chưa?
- Capacity đã được thử ở peak, burst, cold start và multi-service failover chưa?
- Có headroom và load shedding policy được phê duyệt không?
- Replication lag và recovery point có nằm trong RPO không?
- Integrity, schema, sequence, outbox/inbox và business reconciliation đã được kiểm tra chưa?
- Có fencing và cơ chế tránh split-brain không?
- DNS, TLS, identity, KMS, secrets, broker và external dependency đã sẵn sàng chưa?
- Queue, consumer, scheduler và backlog có thể phục hồi an toàn không?
- RTO/RPO đã được đo trong failover exercise đầu-cuối chưa?
- Failback đã được kiểm thử và có source-of-truth transition rõ không?
- Dashboard, alert, runbook và on-call access có hoạt động tại DR không?
- Residual risk, exception, owner và review date có được ghi nhận không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến DR capacity và data |
|---|---|
| **Ready** | Capacity và data recovery đạt mục tiêu qua test đại diện; dependency, failover/failback, monitoring và ownership đã xác minh |
| **Ready with actions** | Có khoảng trống không chặn minimum viable service, được bù bằng degraded mode/limit đã phê duyệt, có owner và deadline |
| **Not ready** | DR không đủ capacity cho workload thiết yếu, RPO/RTO không đạt, dữ liệu chưa xác minh hoặc không thể fencing/failover an toàn |

ORR cần lưu test report, load profile, measured RTO/RPO, recovery point, capacity/quota evidence, data reconciliation, decision log và phê duyệt residual risk. Nếu chưa có bằng chứng thực nghiệm, không nên kết luận DR đã sẵn sàng chỉ dựa trên cấu hình.

## 20. Duy trì khả năng sẵn sàng theo thời gian

DR readiness không phải trạng thái cố định. Tải, dữ liệu, dependency, quota và công nghệ đều thay đổi.

### Trigger review

- Tăng traffic hoặc tenant.
- Thay đổi workload mix hoặc transaction size.
- Thay đổi database engine, schema hoặc replication topology.
- Tăng retention hoặc data volume.
- Thay đổi RTO/RPO hoặc business criticality.
- Thêm dependency, region hoặc external provider.
- Thay đổi network, DNS, KMS hoặc identity.
- Thay đổi node type, quota, license hoặc autoscaling.
- Thay đổi scheduler, queue hoặc worker behavior.
- Sau failover, failback hoặc incident thực tế.
- Sau khi cloud/provider thay đổi service limit.

### Review cadence

Thiết lập chu kỳ theo criticality và tốc độ thay đổi. Service trọng yếu có thể cần kiểm tra capacity và replication thường xuyên hơn service ít quan trọng. Bất kỳ thay đổi nào làm tăng demand hoặc thay đổi recovery path đều cần đánh giá tác động trước khi release.

### Theo dõi action item

Mỗi gap cần:
- Mô tả và bằng chứng.
- Rủi ro nếu không xử lý.
- Owner.
- Deadline.
- Biện pháp bù.
- Điều kiện đóng.
- Người chấp nhận residual risk.
- Ngày review lại.

Không để action “tăng capacity DR” tồn tại mà không có số liệu demand, quota và test target.

## Kết luận

Đánh giá khả năng tiếp nhận tải và dữ liệu của môi trường dự phòng phải chứng minh DR có thể phục vụ workload ưu tiên trong giới hạn RTO/RPO và giữ dữ liệu đủ nhất quán để nghiệp vụ tiếp tục an toàn. Việc đánh giá bao gồm compute, network, storage, database, messaging, dependency, quota, shared-site contention, cold start, backlog và khả năng chuyển traffic.

Cấu hình hoặc replication status riêng lẻ không thay thế load test và failover exercise đầu-cuối. Đội cần đo capacity thực tế, recovery point, integrity, RTO/RPO, kiểm soát split-brain và failback; đồng thời lưu owner, runbook, monitoring và residual risk. Khi các bằng chứng này được kiểm tra và phê duyệt, ORR mới có cơ sở xác nhận môi trường dự phòng có thể tiếp nhận tải và dữ liệu khi primary gặp sự cố.

