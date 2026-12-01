# Đánh giá lựa chọn công suất, thời hạn sử dụng và gói dịch vụ

Một developer cần tạo môi trường staging cho service xử lý đơn hàng. Catalog đưa ra ba lựa chọn: Standard, Performance và Critical. Standard rẻ nhất nhưng có thể không đủ IOPS cho migration; Performance có nhiều CPU và database throughput hơn; Critical có multi-zone, backup retention dài và support ưu tiên. Cùng lúc, developer phải chọn thời hạn: một buổi load test, bảy ngày kiểm thử release hay môi trường staging chạy liên tục. Nếu chỉ chọn cấu hình lớn nhất để tránh rủi ro, chi phí tăng và capacity chung bị lãng phí. Nếu chọn gói rẻ nhất, test có thể kéo dài, SLO không đạt hoặc phải làm lại.

Đây là bài toán **đánh giá lựa chọn công suất, thời hạn sử dụng và gói dịch vụ**. Ba quyết định này liên quan trực tiếp tới hiệu năng, độ sẵn sàng, chi phí, khả năng dự phòng và mức hỗ trợ. Một lựa chọn đúng phải phù hợp với workload thực tế, mục tiêu dịch vụ và thời gian cần sử dụng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những golden paths. Service catalog và templates cần trình bày các profile dễ so sánh; self-service APIs cần tính estimate và kiểm tra quota/capacity; guardrails cần bảo vệ shared pools; vận hành nền tảng cần đo utilization, cost và developer experience.

Nguyên tắc cốt lõi:

> **Chọn công suất theo demand và SLO, chọn thời hạn theo vòng đời workload, chọn gói dịch vụ theo mức reliability/support/security cần thiết. So sánh các phương án trên cùng giả định và kiểm tra cả chi phí trực tiếp lẫn chi phí vận hành.**

## 1. Ba quyết định cần được đánh giá cùng nhau

Một request provisioning có ít nhất ba chiều:

1. **Công suất (capacity):** CPU, memory, GPU, storage, IOPS, throughput, replicas và headroom.
2. **Thời hạn (duration):** thời gian chạy, lịch sử dụng, TTL, renewal và retention sau khi workload kết thúc.
3. **Gói dịch vụ (service tier):** mức SLO, availability, backup, security, support, isolation và capacity guarantee.

Ví dụ cùng một workload có thể có các lựa chọn:

| Kịch bản | Công suất | Thời hạn | Gói dịch vụ |
| --- | --- | --- | --- |
| PR preview | Small, scale-to-zero | 48 giờ | Preview |
| Migration rehearsal | Large DB IOPS, compute burst | 6 giờ | Performance test |
| Staging release | Medium, multi-replica | 7 ngày | Standard |
| Production checkout | Theo peak demand và SLO | Liên tục | Critical |

Không nên coi tier là tên gọi của một cấu hình CPU/memory. Tier mô tả toàn bộ contract dịch vụ; capacity mô tả lượng tài nguyên được cấp; duration mô tả thời gian và lifecycle.

## 2. Phân biệt capacity, utilization, throughput và performance

Các chỉ số này trả lời những câu hỏi khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Capacity** | Năng lực tối đa hoặc được provision/reserve. | 4 vCPU, 8 GiB RAM. |
| **Utilization** | Mức sử dụng capacity trong một khoảng thời gian. | CPU trung bình 45%. |
| **Throughput** | Lượng công việc xử lý trong một đơn vị thời gian. | 800 requests/second. |
| **Latency** | Thời gian xử lý hoặc phản hồi. | p95 120 ms. |
| **Saturation** | Mức tài nguyên đang gần giới hạn. | CPU throttling, queue backlog. |
| **Availability** | Khả năng phục vụ theo thời gian. | 99.9% trong tháng. |
| **Headroom** | Phần capacity dành cho burst/failure/growth. | 20% capacity chưa allocate. |

CPU utilization thấp không chứng minh service có thể giảm CPU nếu latency đang bị giới hạn bởi database hoặc traffic có burst. Throughput cao không có nghĩa capacity dư nếu queue depth và p99 latency đang tăng.

## 3. Bắt đầu bằng workload profile

Trước khi chọn profile, mô tả workload:

- Request rate trung bình, peak và burst duration.
- Concurrent users/connections.
- Payload size và data volume.
- Read/write ratio.
- CPU-bound, memory-bound, IO-bound hay network-bound.
- Batch, streaming, interactive hay scheduled.
- Statefulness và persistence.
- Traffic seasonality và growth forecast.
- Failure/retry behavior.
- Latency và availability objectives.

### Các kiểu workload phổ biến

| Workload | Đặc điểm | Tài nguyên thường nhạy |
| --- | --- | --- |
| API stateless | Traffic biến động, scale ngang. | CPU, network, concurrency. |
| Background worker | Queue-driven, có thể batch. | CPU, memory, queue throughput. |
| Database | State, IOPS và connection pressure. | Memory, storage, IOPS, backup. |
| Cache | Latency thấp, working set quan trọng. | Memory, network, eviction rate. |
| Data pipeline | Batch/streaming, throughput lớn. | CPU/GPU, memory, disk/network IO. |
| CI runner | Workload theo job, burst theo giờ. | CPU, memory, ephemeral storage. |
| Preview environment | Vòng đời ngắn, nhiều bản sao. | Concurrency, TTL, startup time. |
| Control plane | Ít traffic hơn nhưng cần ổn định. | Availability, memory, latency. |

Workload profile giúp tránh chọn tier chỉ theo tên service hoặc thói quen của team.

## 4. Chọn công suất theo SLO và business objective

SLO nên quyết định mức capacity và resilience cần thiết:

- Latency target: p50/p95/p99.
- Availability/error budget.
- Throughput và peak concurrency.
- Recovery time objective (RTO).
- Recovery point objective (RPO).
- Data durability và retention.
- Degradation behavior khi thiếu capacity.

Một staging environment không nhất thiết cần cùng availability như production. Một migration test có thể cần IOPS cao trong hai giờ nhưng không cần multi-zone. Một production payment service có thể cần redundancy, failover và support ngoài giờ.

### Capacity và tier phải gắn với outcome

Không nên mua thêm CPU chỉ vì p95 latency cao. Trước tiên cần xác định bottleneck nằm ở application code, database, lock contention, network, queue hay resource saturation. Tăng capacity không xử lý được mọi loại latency.

## 5. Đo demand thay vì đoán

Nguồn dữ liệu có thể dùng:

- Production metrics và traces.
- Load test có workload model đại diện.
- Historical usage theo ngày/giờ/mùa.
- Queue depth và processing rate.
- Database connections, IOPS và query latency.
- CPU throttling, memory pressure và OOM events.
- Autoscaler decisions và replica counts.
- Billing usage và resource requests.

Khi thiếu dữ liệu, dùng profile an toàn có giới hạn, ghi rõ assumptions và đặt lịch đo lại. Không biến một lần load test ngắn thành sizing chính xác cho cả năm.

## 6. Tính baseline, peak và burst

Một workload cần phân biệt:

- **Baseline demand:** mức tải thông thường.
- **Peak demand:** mức tải cao trong chu kỳ.
- **Burst demand:** đỉnh ngắn có thể vượt peak bình thường.
- **Growth reserve:** capacity dự phòng cho tăng trưởng.
- **Failure reserve:** capacity còn lại khi một node/zone/provider segment lỗi.

Một mô hình planning đơn giản:

\[
\text{Required capacity}
=\text{Peak demand}
\times(1+\text{Growth margin})
+\text{Failure reserve}
\]

Không áp dụng công thức máy móc nếu autoscaling, redundancy hoặc capacity reservation đã được tính ở phần khác. Tránh cộng headroom hai lần.

### Ví dụ

Service cần 12 vCPU ở peak, dự kiến tăng trưởng 20% và muốn giữ 3 vCPU cho failure reserve:

\[
12\times1.2+3=17.4\text{ vCPU}
\]

Có thể chọn capacity class 18 hoặc 20 vCPU tùy bước cấp phát và topology. Đây là planning estimate; cần xác minh qua load test và placement constraints.

## 7. CPU và memory sizing

### CPU

Xem:

- CPU usage theo percentile và peak window.
- Throttling time.
- Run queue và scheduler pressure.
- Per-request CPU cost.
- Replica count và concurrency.

CPU requests thường ảnh hưởng scheduling/capacity accounting; CPU limits có thể gây throttling nếu đặt quá thấp. Cần theo dõi cả request, limit và actual usage.

### Memory

Xem:

- Working set và peak resident memory.
- Heap/native memory.
- Cache size và memory growth.
- OOM kills và garbage collection.
- Memory requests/limits và eviction.

Memory không co giãn mượt như CPU. Khi vượt giới hạn, process có thể bị kill hoặc node chịu memory pressure. Chọn profile cần có margin cho peak và memory fragmentation.

## 8. Storage, IOPS và throughput

Dung lượng lưu trữ chỉ là một phần:

- Capacity GB/TB.
- IOPS.
- Throughput MB/s.
- Latency.
- Durability/replication.
- Snapshot/backup performance.
- Encryption và access policy.
- Growth rate và retention.

Một database có đủ 500 GB nhưng IOPS thấp có thể không đạt query latency. Một build cache có thể cần throughput cao nhưng không cần durability như database.

### Storage class

| Class | Đặc điểm | Use case |
| --- | --- | --- |
| Ephemeral | Vòng đời ngắn, có thể mất khi workload bị thay thế. | CI scratch, temporary cache. |
| Standard persistent | Cân bằng cost/performance. | Development/staging database. |
| High IOPS | Latency/throughput cao hơn, giá cao hơn. | OLTP, migration test. |
| Archive/cold | Chi phí lưu thấp, retrieval chậm hơn. | Retention, audit archive. |

Chọn storage class theo access pattern và RPO, không chỉ theo giá mỗi GB.

## 9. Database capacity và service tiers

Database tier thường kết hợp:

- vCPU/memory.
- Storage capacity và IOPS.
- Max connections.
- Read replicas.
- HA/zone topology.
- Backup frequency và retention.
- PITR/restore capability.
- Maintenance window và support.

Một database nhỏ với connection pool không kiểm soát có thể quá tải dù CPU còn. Một DB lớn hơn không tự giải quyết query plan kém hoặc thiếu index.

### Database choice checklist

1. Xác định read/write throughput và peak concurrency.
2. Đo query latency và lock contention.
3. Ước lượng data growth và index overhead.
4. Chọn IOPS/throughput phù hợp.
5. Xác định HA, backup, RPO/RTO.
6. Kiểm tra connection limits và pooling.
7. Ước lượng retention và restore test costs.

## 10. Network và egress capacity

Network costs/performance có thể bị bỏ sót khi chọn compute profile:

- Ingress/egress throughput.
- Cross-zone/cross-region traffic.
- NAT gateway/data processing.
- Connection count và connection churn.
- Load balancer capacity.
- TLS termination overhead.
- Service mesh sidecar overhead.

Request count không đủ để dự đoán network cost nếu payload size khác nhau. Một service streaming hoặc file transfer cần profile theo bytes/throughput.

## 11. Vertical scaling và horizontal scaling

**Vertical scaling** tăng tài nguyên cho một instance/pod/database. **Horizontal scaling** tăng số replicas/instances để chia tải.

| Cách scale | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Vertical | Đơn giản, ít coordination. | Có trần instance size, có thể cần restart. |
| Horizontal | Tăng capacity linh hoạt, resilience tốt hơn nếu thiết kế đúng. | Cần statelessness, load balancing và shared state. |
| Hybrid | Kết hợp nhiều replicas và size phù hợp. | Cần sizing và autoscaling policy. |

Database có thể không scale ngang giống stateless API. Cần đánh giá read replicas, sharding, connection pools và consistency.

## 12. Autoscaling và tác động chi phí

Autoscaling có thể theo:

- CPU/memory utilization.
- Requests per second.
- Queue depth/lag.
- Custom business metrics.
- Scheduled windows.
- Predictive demand.

Autoscaling policy cần min/max replicas, scale-up/down rate, stabilization window và cooldown. Nếu scale-down quá nhanh, service có thể liên tục cold-start; nếu scale-up quá chậm, latency tăng trước khi capacity sẵn sàng.

### Cost implications

- Minimum replicas tạo baseline cost.
- Maximum replicas xác định configured exposure.
- Scale-out có thể tăng database connections và egress.
- Scale-to-zero giảm compute nhưng storage/backup vẫn tính phí.
- Aggressive autoscaling có thể tạo churn và cache warm-up costs.

Estimate phải phản ánh min/max và expected scale profile, không chỉ số replicas ban đầu.

## 13. Headroom và failure reserve

Headroom có thể dành cho:

- Traffic bursts.
- Rolling deployment và surge replicas.
- Node drain/upgrade.
- Zone failure.
- Autoscaling delay.
- Incident mitigation.
- Platform/system workloads.

Không phải toàn bộ headroom đều có thể cấp cho workload mới. Nếu capacity đã được giữ cho SLO hoặc failover, catalog phải đánh dấu reserved/safety capacity và không coi là available.

### Nhiều loại headroom

| Loại | Mục đích | Owner |
| --- | --- | --- |
| Platform safety reserve | Bảo vệ shared pool. | Platform capacity owner. |
| Service surge reserve | Deploy/scale mà không giảm SLO. | Service owner + platform. |
| Failure reserve | Tiếp tục phục vụ khi node/zone lỗi. | SRE/platform. |
| Growth reserve | Dự kiến demand tăng. | Product/engineering owner. |

## 14. Service tier là service contract

Gói dịch vụ nên mô tả một tập cam kết và capability:

- Availability/SLO.
- Support hours và response target.
- Backup/restore và RPO/RTO.
- Isolation/noisy-neighbor protection.
- Network/security controls.
- Observability và alerting.
- Maintenance windows.
- Capacity reservation/priority.
- Data retention và compliance.

Tier cần có owner, version, eligibility, pricing basis và review date. Tier không chỉ là một nhãn Bronze/Silver/Gold.

## 15. Ví dụ service tiers

| Thuộc tính | Sandbox | Standard | Critical |
| --- | --- | --- | --- |
| Mục đích | Dev/preview | Staging/production thông thường | Workload quan trọng |
| Availability target | Best effort | SLO theo service | SLO cao, redundancy |
| Isolation | Shared pool | Guarded shared/dedicated option | Strong isolation/reserved |
| Backup | Theo nhu cầu, có giới hạn | Scheduled backup | Backup/restore policy nghiêm ngặt |
| Support | Business hours/community | Standard support | Priority/on-call |
| Capacity | Best effort | Profile quota | Reservation/priority theo contract |
| Cost | Thấp | Trung bình | Cao hơn |

Đây là mô hình minh họa. Availability percentages, support response times và backup retention phải được định nghĩa trong service contract thật, không tự suy ra từ tên tier.

## 16. Tier không thay thế workload sizing

Một service có thể dùng Critical tier nhưng vẫn chọn CPU/memory quá nhỏ. Tier giúp bảo đảm resilience/support contract; capacity profile quyết định workload có đủ tài nguyên hay không.

Ngược lại, một workload có thể cần GPU rất lớn cho một batch job nhưng không cần Critical availability. Chi phí cao không đồng nghĩa service critical.

Khi chọn, đánh giá hai câu hỏi riêng:

1. **Workload cần bao nhiêu tài nguyên để đạt performance objective?**
2. **Business cần platform cung cấp mức reliability/support/security nào?**

## 17. Compute capacity classes

Catalog có thể chuẩn hóa:

| Class | Ví dụ | Phù hợp |
| --- | --- | --- |
| General purpose | CPU/RAM cân bằng | API, worker phổ thông |
| Compute optimized | Nhiều CPU tương đối | Compression, compile, CPU batch |
| Memory optimized | RAM lớn | Cache, analytics, memory-heavy jobs |
| GPU/accelerated | GPU/accelerator cụ thể | ML inference/training, specialized compute |
| Burstable | Có baseline và burst credits | Dev/test, workload thấp không liên tục |
| Dedicated | Capacity isolation | Workload cần predictable performance |

Profile cần mô tả giới hạn và availability theo region. Không giả định mọi class đều có ở mọi zone.

## 18. On-demand, reserved và preemptible capacity

| Mô hình | Cách dùng | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| On-demand | Cấp khi cần, trả theo usage. | Linh hoạt. | Đơn giá có thể cao, capacity có thể thiếu. |
| Reserved/committed | Cam kết capacity/usage theo kỳ. | Giá/availability có thể tốt hơn. | Có commitment và utilization risk. |
| Preemptible/spot | Dùng capacity dư có thể bị thu hồi. | Chi phí thấp hơn. | Workload phải chịu interruption/retry. |
| Scheduled | Đặt trước time window. | Phù hợp batch/load test. | Cần booking và release đúng hạn. |
| Dedicated | Capacity tách riêng. | Predictability/isolation. | Chi phí cao và có thể utilization thấp. |

Chọn theo khả năng chịu interruption, demand predictability, criticality và duration. Không đặt stateful production database lên preemptible tier nếu không có thiết kế phục hồi phù hợp.

## 19. Thời hạn sử dụng: ephemeral, temporary và long-lived

Phân loại duration:

- **Ephemeral:** vài phút/giờ, tự xóa sau job.
- **Temporary:** một vài ngày, có TTL và renewal.
- **Scheduled:** chạy trong các time windows.
- **Long-lived:** tồn tại liên tục, cần lifecycle/owner review.
- **Retained:** workload kết thúc nhưng data/artifact phải giữ.

Thời hạn phải bao gồm cả runtime và phần giữ lại sau runtime. Một environment có thể bị xóa nhưng database snapshot, object artifacts hoặc log archive vẫn tiếp tục tính phí.

## 20. Chọn duration theo mục đích

| Mục đích | Duration model | Lifecycle control |
| --- | --- | --- |
| CI job | Job duration | Cleanup khi job kết thúc |
| PR preview | TTL gắn PR state | Renew khi PR còn mở |
| Integration test | Test window | Cleanup sau test |
| Load test | Booking window | Reserve trước, release sau |
| Staging release | Release calendar | Owner review/renew |
| Production | Continuous | Capacity review và change process |
| Backup/archive | Retention period | Lifecycle policy và legal hold |

Không dùng một TTL cho mọi environment. Duration phải phù hợp với lifecycle thực tế và data retention obligations.

## 21. Chi phí theo duration và lifecycle

Estimate cần tính:

- Provisioning/startup time.
- Runtime hours.
- Scale profile theo từng thời điểm.
- Idle/sleep periods.
- Storage/backup/snapshot retention.
- Network/IP/load balancer costs.
- Cleanup/termination timing.
- Shared platform allocations.

### Ví dụ

Một test environment dùng profile 0.20 USD/giờ trong 8 giờ, sau đó giữ snapshot 0.02 USD/giờ trong 72 giờ:

\[
\text{Total}=8\times0.20+72\times0.02=3.04\text{ USD}
\]

Nếu chỉ tính runtime, estimate sẽ là 1.60 USD và bỏ sót 1.44 USD retention cost. Số liệu chỉ minh họa; provider billing increments và snapshot pricing cần được xác minh.

## 22. Break-even giữa on-demand và commitment

Một commitment có thể có đơn giá thấp hơn nhưng yêu cầu thời hạn hoặc minimum usage.

Giả sử:

- On-demand: 0.12 USD/giờ.
- Committed equivalent: 0.08 USD/giờ.
- Commitment term: 1.000 giờ.
- Commitment total: 80 USD.

Chi phí on-demand cho 1.000 giờ là 120 USD; commitment là 80 USD nếu sử dụng đủ. Nhưng nếu chỉ dùng 400 giờ:

- On-demand: 48 USD.
- Commitment: vẫn 80 USD.

Break-even usage:

\[
\text{Break-even hours}
=\frac{\text{Commitment cost}}{\text{On-demand rate}}
=\frac{80}{0.12}\approx667\text{ giờ}
\]

Giả định trên bỏ qua discount stacking, tax, flexibility và commitment sharing. Chỉ nên commit khi demand đủ dự đoán và có policy quản lý unused commitment.

## 23. Duration và service tier ảnh hưởng lẫn nhau

Một tier có thể yêu cầu:

- Minimum replica count.
- Reserved capacity.
- Backup schedule.
- Monitoring/retention dài hơn.
- Support coverage.
- Maintenance windows.

Vì vậy cost theo giờ có thể khác nhau theo tier, và cost theo thời hạn có thể có minimum charges hoặc commitment discount.

Ví dụ Critical database có monthly minimum và backup retention 35 ngày. Tạo nó trong một buổi test vẫn có thể phát sinh phí tối thiểu và retention tail. Estimate phải tính theo contract, không nhân đơn giá giờ đơn giản.

## 24. So sánh phương án trên cùng một giả định

Khi so sánh profiles, cố định:

- Workload/request volume.
- Duration và schedule.
- Region/zone.
- Cost basis/currency.
- SLO/performance target.
- Data/backup retention.
- Shared cost allocation.
- Autoscaling assumptions.

### Decision matrix

| Tiêu chí | Option A | Option B | Option C |
| --- | --- | --- | --- |
| Capacity | Small | Medium | Large |
| Tier | Sandbox | Standard | Critical |
| Duration | 72 giờ | 7 ngày | 30 ngày |
| Estimate | Thấp | Trung bình | Cao |
| Availability | Best effort | Standard SLO | Redundant |
| Headroom | Thấp | Vừa | Cao/reserved |
| Phù hợp | Preview | Staging | Critical workload |

Không chọn phương án rẻ nhất nếu nó không đáp ứng objective; cũng không chọn phương án đắt nhất nếu phần cam kết bổ sung không cần thiết.

## 25. Tổng chi phí sở hữu (TCO) và chi phí ẩn

TCO có thể bao gồm:

- Compute/storage/network direct cost.
- Shared platform allocations.
- Backup/retention/egress.
- Support/license charges.
- Idle capacity và reserved commitments.
- Operational toil và incident recovery.
- Test reruns do thiếu performance.
- Developer waiting time và manual provisioning.

Một profile rẻ hơn có thể tạo tổng cost cao hơn nếu test chậm gấp ba hoặc gây nhiều incident. Khi so sánh, cần phân biệt cloud spend trực tiếp với engineering/operational costs và tránh quy đổi thời gian con người thành tiền nếu chưa có phương pháp được thống nhất.

## 26. Service catalog cần trình bày lựa chọn thế nào?

Mỗi offering nên có:

- Use cases và workload fit.
- Capacity profiles và min/max.
- Tier contract/SLO/support.
- Region/zone availability.
- Duration/TTL/renewal.
- Backup/retention/data handling.
- Cost estimate theo thời hạn đã chọn.
- Quota/capacity availability.
- Assumptions/exclusions và freshness.
- Owner, documentation và exception route.

### So sánh theo nhu cầu, không chỉ theo SKU

Developer nên chọn "preview", "staging" hoặc "performance test" trước; IDP đề xuất profile phù hợp. Advanced users có thể điều chỉnh cấu hình trong guardrails. Catalog phải giải thích vì sao option được khuyến nghị.

## 27. Ví dụ resource profile

~~~yaml
profile:
  id: staging-standard
  version: 3
  environmentClass: staging
  workloadFit:
    - integration-testing
    - release-validation
  compute:
    cpuRequest: 2
    memoryGiB: 4
    minReplicas: 2
    maxReplicas: 4
  database:
    tier: standard
    storageGiB: 100
    backupRetentionDays: 7
  serviceTier: standard
  duration:
    defaultHours: 168
    maxHours: 720
    renewal: owner-approval
  capacityClass: general-purpose
  costEstimateRequired: true
~~~

Ví dụ minh họa. Profile version phải gắn với pricing snapshot, policy và contract. Không thay đổi profile đang chạy mà không có migration/reconciliation plan.

## 28. Estimate API cho capacity-duration-tier scenarios

Một estimate request cần mô tả đủ ba chiều:

~~~json
{
  "serviceId": "orders-api",
  "environmentClass": "staging",
  "profileId": "staging-standard",
  "profileVersion": 3,
  "capacity": {
    "cpu": 2,
    "memoryGiB": 4,
    "minReplicas": 2,
    "maxReplicas": 4
  },
  "duration": {
    "expectedHours": 168,
    "retentionDays": 7
  },
  "serviceTier": "standard",
  "region": "region-a"
}
~~~

Response nên có:

- Estimated cost range và cost basis.
- Cost breakdown theo compute/database/storage/network/shared.
- Tier premiums/commitment effects.
- Expected runtime và retention costs.
- Quota consumption.
- Capacity availability và freshness.
- SLO/support contract summary.
- Estimate expiry và profile/rule versions.

Estimate là đầu vào cho quyết định, không phải bảo đảm giá hoặc capacity nếu chưa có reservation.

## 29. Guardrails cho profile, duration và tier

IDP có thể áp dụng:

- Maximum CPU/memory/storage theo environment class.
- Maximum replicas và autoscaling bounds.
- TTL mặc định và maximum lifetime.
- Backup retention theo data classification.
- Tier eligibility theo service criticality.
- Approval cho dedicated/GPU/high-IOPS capacity.
- Booking cho load tests và reserved pools.
- Cost thresholds theo duration.
- Quota theo team/service.

Guardrail nên có reason code và remediation path. Nếu developer cần profile lớn hơn, họ cần biết cần giảm demand, đổi region, đặt lịch hay xin approval.

## 30. Capacity admission và reservation

Khi submit, backend phải revalidate:

1. Actor/team/service ownership.
2. Profile version và eligibility.
3. Quota theo mọi dimensions.
4. Capacity theo region/zone/resource class.
5. Tier contract và SLO requirements.
6. Duration/TTL/retention limits.
7. Budget/estimate threshold.
8. Pending reservations và concurrent requests.
9. Approval/exception.

Nếu capacity khan hiếm, tạo reservation nguyên tử với owner, request ID, amount, region, start/end và expiry. Không coi UI state Available là một guarantee.

## 31. Thay đổi nhu cầu trong thời gian chạy

Workload có thể tăng hoặc giảm:

- Traffic tăng đột biến.
- Data volume tăng.
- Release cần nhiều replicas.
- Test kết thúc sớm.
- Service chuyển từ staging sang production.
- Tier không còn đáp ứng SLO.

IDP nên hỗ trợ:

- Resize/upsize/downsize có preflight.
- Scale policy change.
- Extend/shorten duration.
- Change service tier có migration/approval.
- Re-estimate và hiển thị delta cost.
- Rollback hoặc maintenance window khi cần.

Mỗi change cần ghi actor, old/new profile, reason, effective time và cost delta. Không thay tier âm thầm vì có thể thay đổi contract và billing.

## 32. Rightsizing bằng feedback loop

Sau khi workload chạy, so sánh:

- Requested vs actual CPU/memory.
- Peak vs average utilization.
- Throttling/OOM/eviction.
- p95/p99 latency và throughput.
- Autoscaler events.
- Storage growth/IOPS.
- Cost per request/job/environment-hour.

Gợi ý rightsizing nên dựa trên percentile và observation window đủ dài. Không giảm memory chỉ vì average thấp nếu peak có OOM risk. Không tăng replicas nếu bottleneck là database connection pool.

### Feedback loop

~~~mermaid
flowchart LR
    CHOOSE["Choose profile, tier and duration"]
    EST["Estimate cost and capacity"]
    ADMIT["Policy, quota and capacity admission"]
    RUN["Run workload"]
    OBS["Observe performance and spend"]
    COMPARE["Compare actual with SLO and estimate"]
    TUNE["Right-size or change duration/tier"]
    CHOOSE --> EST --> ADMIT --> RUN --> OBS --> COMPARE --> TUNE
    TUNE -. "new profile decision" .-> CHOOSE
~~~

## 33. Các metrics để đánh giá lựa chọn

| Nhóm | Metric | Dùng để |
| --- | --- | --- |
| Capacity fit | Requested/actual ratio | Tìm over-request và under-provision. |
| Performance | p95/p99 latency, throughput | Kiểm tra objective. |
| Saturation | CPU throttling, memory pressure, queue depth | Phát hiện bottleneck. |
| Availability | SLO attainment/error budget | Kiểm tra tier contract. |
| Efficiency | Cost per request/job | So sánh cost-performance. |
| Duration | Active hours/TTL utilization | Phát hiện lease quá dài. |
| Retention | Cost after workload termination | Thấy lifecycle tail. |
| Reservation | Reserved vs used capacity | Đánh giá commitment/booking. |
| Tier fit | Incidents/support/backup outcomes | Xem tier có phù hợp. |
| DX | Time to choose/provision, change success | Đo độ dễ sử dụng. |

Không tối ưu CPU utilization bằng cách làm giảm headroom tới mức SLO không còn an toàn. Hiệu quả phải xét cost, performance, resilience và developer productivity cùng nhau.

## 34. Tình huống thực tế: chọn profile cho staging và performance test

Team checkout cần hai môi trường:

- Staging chạy liên tục trong 14 ngày để kiểm tra release.
- Performance test chạy 4 giờ vào tối thứ Sáu.

Các lựa chọn:

- Standard staging: 2 vCPU, 4 GiB, hai replicas, database standard, backup 7 ngày.
- Performance staging: 4 vCPU, 8 GiB, ba replicas, database high-IOPS, backup 7 ngày.
- Critical tier: multi-zone, reserved capacity, priority support, backup retention 35 ngày.
- Performance test có thể dùng preemptible workers nhưng database phải giữ ổn định.

Số liệu giả định:

- Standard compute + DB + shared allocation: 0.42 USD/giờ.
- Performance compute + DB + shared allocation: 0.88 USD/giờ.
- Critical tier premium: thêm 0.20 USD/giờ.
- Snapshot retention: 0.03 USD/GB/ngày.
- Staging data snapshot: 40 GB.

### Nhiệm vụ

1. Chọn tier cho staging dựa trên SLO, backup và support.
2. Chọn capacity theo workload profile và load-test evidence.
3. Tính cost runtime cho 14 ngày.
4. Tính snapshot retention cost sau khi kết thúc.
5. Đánh giá Critical tier có cần thiết không.
6. Chọn capacity model cho performance test và worker interruption tolerance.
7. Quyết định on-demand, scheduled reservation hay preemptible.
8. Đặt TTL, booking và cleanup policy.
9. So sánh cost per test run và test duration.
10. Xác định metrics để rightsizing sau release.

### Một hướng giải quyết tham khảo

Staging nên dùng Standard nếu SLO, backup và support contract đáp ứng release validation; chỉ nâng lên Critical nếu yêu cầu multi-zone, reserved capacity hoặc priority support có căn cứ. Nếu workload evidence cho thấy 2 vCPU/4 GiB đạt p95 target và không có throttling/OOM, không cần chọn Performance chỉ vì tên gói. Runtime 14 ngày ở Standard có 336 giờ, chi phí minh họa là 336 × 0.42 = 141.12 USD, chưa tính retention tail. Snapshot 40 GB giữ 7 ngày có chi phí 40 × 7 × 0.03 = 8.40 USD. Nếu giữ 35 ngày ở Critical, snapshot cost là 42 USD, cộng tier premium và runtime. Performance test 4 giờ có thể dùng scheduled reservation cho database high-IOPS và preemptible workers nếu test runner hỗ trợ retry/checkpoint; không preempt database/stateful components. Sau test, release reservation và resources, giữ report theo retention policy. So sánh throughput, p95/p99, test duration và cost per successful run.

## 35. Lộ trình đưa quyết định capacity-duration-tier vào IDP

### Giai đoạn 1 — Chuẩn hóa workload profiles

- Service/environment classes.
- Workload characteristics và SLO inputs.
- CPU/memory/storage/network capacity classes.
- Owner và profile versions.

### Giai đoạn 2 — Định nghĩa service contracts

- Tier availability/support/backup/security.
- Eligibility và region constraints.
- Capacity reservation semantics.
- Retention và lifecycle obligations.

### Giai đoạn 3 — Estimate và comparison

- Cost by capacity, duration và tier.
- Runtime/idle/retention breakdown.
- Scenario comparison với cùng assumptions.
- Quota/capacity preflight và freshness.

### Giai đoạn 4 — Admission và lifecycle

- Backend revalidation và reservations.
- TTL/booking/renewal/cleanup.
- Resize/tier changes với cost delta.
- Guardrails và exception workflow.

### Giai đoạn 5 — Feedback và rightsizing

- Actual vs estimate.
- Performance/SLO/cost metrics.
- Rightsizing recommendations.
- Review profile/tier catalog theo usage.

~~~mermaid
flowchart LR
    WORK["Workload + SLO"]
    PROFILE["Capacity profile"]
    TIER["Service tier contract"]
    TIME["Duration + retention"]
    EST["Cost/performance comparison"]
    CHECK["Quota + capacity + policy"]
    RUN["Provision and operate"]
    FEEDBACK["Actual usage + SLO + cost"]
    WORK --> PROFILE --> EST
    TIER --> EST
    TIME --> EST
    EST --> CHECK --> RUN --> FEEDBACK
    FEEDBACK -. "right-size catalog" .-> PROFILE
~~~

## 36. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Chọn profile lớn nhất cho an toàn.** | Chi phí và shared capacity tăng. | Sizing theo workload/SLO và headroom có chủ đích. |
| **Chọn tier chỉ theo tên.** | Không biết contract thực sự gồm gì. | So sánh SLO, backup, support, isolation và capacity. |
| **Tier = CPU/memory size.** | Nhầm reliability contract với resource quantity. | Tách service tier và capacity profile. |
| **CPU average thấp = over-provision.** | Bỏ qua peak, throttling và latency. | Dùng percentile, saturation và load tests. |
| **Không tính storage/retention tail.** | Chi phí còn lại sau khi workload dừng. | Estimate toàn lifecycle. |
| **Dùng preemptible cho stateful workload.** | Interruption gây mất dữ liệu/gián đoạn. | Chỉ dùng cho retryable workers. |
| **Commit capacity theo một tháng tốt.** | Unused commitment khi demand giảm. | Break-even và utilization forecast. |
| **Không reserve capacity cho failure.** | Overcommit và SLO degradation. | Tách safety headroom. |
| **Autoscaling không có max bounds.** | Cost runaway và quota exhaustion. | Min/max, rate limits và budget guardrails. |
| **Một TTL cho mọi environment.** | Xóa nhầm hoặc giữ resource quá lâu. | Lifecycle theo environment class. |
| **Không re-estimate khi đổi tier/profile.** | Owner không biết cost delta. | Preflight và approval theo change. |
| **So sánh options bằng giả định khác nhau.** | Kết luận cost/performance sai. | Cố định workload, duration, region và cost basis. |

## 37. Checklist đánh giá lựa chọn

### Workload và capacity

- [ ] Workload profile có baseline, peak, burst và growth assumptions.
- [ ] SLO/latency/throughput/availability được xác định.
- [ ] CPU, memory, GPU, storage, IOPS và network được đánh giá.
- [ ] Requests, limits, utilization và saturation được xem cùng nhau.
- [ ] Vertical/horizontal/autoscaling strategy có min/max và headroom.
- [ ] Failure reserve và shared capacity được tính đúng.

### Duration và tier

- [ ] Duration phù hợp purpose, schedule và lifecycle.
- [ ] TTL, renewal, booking và cleanup có owner.
- [ ] Retention, backup và snapshot tail được tính.
- [ ] Service tier mô tả SLO, support, backup, security và isolation.
- [ ] Tier eligibility và capacity guarantee được công bố.
- [ ] On-demand/reserved/preemptible được chọn theo demand và interruption tolerance.

### Cost và operation

- [ ] Options dùng cùng workload, region, duration, currency và cost basis.
- [ ] Estimate có direct/shared/retention/commitment breakdown.
- [ ] Quota, budget và capacity được preflight.
- [ ] Resize/tier changes có cost delta và audit.
- [ ] Actual vs estimate và SLO được review để rightsizing.

## 38. Ghi nhớ

- **Capacity, duration và service tier là ba quyết định liên quan nhưng khác nhau.**
- **Workload profile và SLO** là cơ sở chọn CPU, memory, storage, IOPS, network, replicas và headroom.
- **Utilization trung bình không đủ để sizing.** Cần xem peak, burst, saturation, latency và failure reserve.
- **Vertical, horizontal và autoscaling** có trade-offs về resilience, complexity và cost.
- **Service tier là contract về availability, support, backup, security, isolation và capacity priority.** Nó không phải tên khác của CPU size.
- **Duration phải theo lifecycle của workload.** Tính cả runtime, idle, snapshots, backup và retention tail.
- **On-demand, reserved, scheduled và preemptible** phù hợp với các demand patterns và interruption tolerance khác nhau.
- **Commitment cần break-even analysis và utilization forecast.**
- **So sánh options phải dùng cùng assumptions** về workload, SLO, region, duration, cost basis và retention.
- **Backend admission phải recheck quota, capacity, policy và reservation** khi submit.
- **Actual usage, performance và cost cần feedback về catalog** để rightsizing và cải thiện profiles.
- **IDP là sản phẩm nội bộ:** catalog cần giúp developer chọn đúng capacity, duration và service contract trước khi cấp tài nguyên.

**Câu hỏi tự ôn tập:** Một team cần staging chạy 14 ngày và performance test 4 giờ; các profile có CPU/memory khác nhau, database có standard/high-IOPS tiers, một gói Critical có multi-zone và retention dài, còn workers có thể chạy preemptible. Hãy thiết kế **workload sizing, SLO/tier selection, duration and retention estimate, on-demand/reserved/preemptible choice, break-even analysis, capacity admission, lifecycle controls và post-run rightsizing metrics**. Làm thế nào chứng minh lựa chọn vừa đáp ứng performance/reliability objectives vừa tránh trả tiền cho capacity và contract không cần thiết?
