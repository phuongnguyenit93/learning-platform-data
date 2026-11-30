# Rightsizing ECS, database và node pool ACK

## 1. Bối cảnh và mục tiêu học tập

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản và phân quyền RAM, mạng VPC, ECS, OSS, RDS/PolarDB đến container, ACK, serverless, sự kiện, bảo mật, giám sát và quản lý chi phí. Ở chương **Quản lý chi phí**, một kỹ năng quan trọng là **rightsizing**: chọn quy mô và loại tài nguyên vừa đủ đáp ứng nhu cầu **đang có và dự kiến**, thay vì mặc định mua lớn nhất hoặc giảm giá bằng cách thu nhỏ mọi thứ.

Xét hệ thống `orders-api` viết bằng Java/Spring Boot, được triển khai trên **Container Service for Kubernetes (ACK)**. Phía trước là ALB, trạng thái đơn hàng nằm trong ApsaraDB RDS/PolarDB, ảnh và hóa đơn trong OSS, sự kiện bất đồng bộ qua ApsaraMQ. Hệ thống đang trả hóa đơn cho:

- Một số máy **Elastic Compute Service (ECS)** chạy batch worker, bastion và dịch vụ phụ trợ.
- Một instance **RDS MySQL** hoặc cluster **PolarDB MySQL** được cấp nhiều CPU/RAM hơn mức dùng thường ngày.
- Các ECS worker trong **ACK node pools**, có thể đang thừa CPU/memory nhưng vẫn không dễ thu nhỏ nếu Pods khai báo requests quá lớn.
- EBS/ESSD, OSS, mạng, ALB, log/metrics và các khoản dịch vụ đi kèm, không tự giảm khi đổi vCPU.

Ví dụ: mức dùng CPU của database chỉ 12%, một ECS batch chỉ xử lý vào ban đêm, còn các node ACK trung bình 20% CPU. **Có thể tiết kiệm, nhưng chưa thể kết luận ngay là nên giảm CPU còn một nửa.** Database có thể bão hòa IOPS hoặc bộ nhớ cache, Pod có thể dùng 75% RAM vào giờ cao điểm, hoặc cluster cần sẵn công suất cho sự cố một availability zone. Một kế hoạch rightsizing đúng phải chứng minh cả **chi phí** và **SLO** sau thay đổi.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **rightsizing**, **autoscaling**, **resource cleanup**, **purchase optimization** và **re-architecture**.
2. Xây đường cơ sở về **cost + usage + performance + SLO** theo service, environment, region và loại tài nguyên.
3. Đọc **Alibaba Cloud Cost Analysis, cost allocation tags, CloudMonitor, ARMS, DAS** và **ACK Cost Insights** một cách phù hợp.
4. Đề xuất kích cỡ ECS dựa trên CPU, RAM, network, disk, burst, instance family và tính sẵn có trong zone.
5. Đánh giá quyền giảm/tăng cấu hình RDS/PolarDB từ **CPU/RAM, SQL, DB connections, memory cache, IOPS/storage, backup và HA**.
6. Phân tích ACK theo **Pods requests/limits → schedulable capacity → node pool → HPA/VPA/node scaling**, tránh hiểu sai utilization.
7. Lập kế hoạch change/canary/drain/restart/rollback có kiểm tra **PDB, topology, quota, local data** và ứng dụng.
8. Ước lượng chi phí tiết kiệm **ròng** từ bảng giá và hóa đơn hiện hành, không nhầm giá niêm yết với số tiền thực trả.
9. Theo dõi sau thay đổi: độ trễ p95/p99, lỗi, capacity headroom, saturation, chi phí/đơn hàng và các dấu hiệu cần rollback.
10. Thực hành rightsizing trên môi trường thử nghiệm mà không làm gián đoạn sản xuất.

**Lưu ý:** tên console, điều kiện resize, bản chất billing, edition/region và chiết khấu Alibaba Cloud có thể thay đổi. Các thông số USD, QPS, phần trăm, thời gian trong bài là **số giả định để tính toán**, không phải giá thực, khuyến nghị mặc định hoặc cam kết SLA của Alibaba Cloud.

## 2. Rightsizing là một bài toán tối ưu có ràng buộc

Rightsizing không đơn thuần là “CPU thấp → giảm vCPU”. Đặt:

```text
Mục tiêu: tối thiểu Total Cost of Ownership (TCO) / business outcome
Ràng buộc:
  - Availability, latency, correctness và các SLO nghiệp vụ
  - Nhu cầu giờ cao điểm + tăng trưởng + an toàn khi lỗi zone/node
  - RPO/RTO, HA, phục hồi, security/compliance
  - Throughput CPU, RAM, disk IOPS, storage bandwidth, network PPS/BPS
  - Khả năng scale và nguồn cung instance type tại region/zone
  - Điều kiện billing, cam kết Savings Plans/Reserved Instances/Subscription
```

### 2.1. Năm hành động khác nhau

| Hành động | Thay đổi gì? | Ví dụ | Điều kiện cần kiểm tra |
| --- | --- | --- | --- |
| **Right-size** | Loại/kích cỡ tài nguyên | `ecs.c7.4xlarge` → cấu hình nhỏ hơn nếu phù hợp; RDS 8 vCPU → 4 vCPU | Peak CPU/RAM/IOPS, hỗ trợ đổi cấu hình và downtime. |
| **Autoscale** | Số lượng tài nguyên theo tải | ACK HPA tăng/giảm Pods, node autoscaling | Requests/limits, startup time, PDB, min nodes và ổn định. |
| **Schedule** | Thời gian chạy | ECS build/test chạy 10 giờ/ngày thay 24/7 | Các khoản phí vẫn tồn tại khi stop; thời gian khởi động và job deadlines. |
| **Clean up** | Loại tài nguyên không dùng | Release idle EIP, EBS disk/old snapshot/ALB test | Dependency inventory, backup/retention, approval. |
| **Purchase optimization** | Cách tính tiền | Savings Plans, Reserved Instances, subscription/spot | Baseline usage, commitment, eligibility, coverage và refund. |

**Quy tắc:** thực hiện rightsizing kỹ thuật **trước** khi khóa thêm các cam kết mua theo kích cỡ cũ. Nếu đã mua Savings Plan/RI/subscription, phải xem tác động tới **coverage/utilization và khoản cam kết chưa dùng**; giảm ECS pay-as-you-go có thể không giảm ngay chi phí thanh toán nếu còn hourly commitment.

### 2.2. Chỉ số đo thành công

Không chỉ đo số USD được giảm trên trang giá. Đánh giá đồng thời:

- **SLO:** success rate, p95/p99 latency, error budget, khả năng xử lý peak.
- **Capacity:** CPU/RAM peak, disk IOPS/throughput, DB connection/lock, node allocatable và Pod scheduling failures.
- **Cost:** hóa đơn ròng sau discount/commitment, phí quản lý, storage/network, phí migration.
- **Unit economics:** chi phí trên 1.000 API requests hợp lệ, trên đơn hàng hoàn tất, hoặc trên GB/transaction.
- **Độ tin cậy:** số incident, rollback, restart/OOM, autoscale lag, RTO/RPO và khả năng chịu lỗi một zone.

Một thay đổi “tiết kiệm 25% ECS” nhưng làm tỷ lệ giao dịch thất bại tăng 2 điểm phần trăm có thể tạo **tổn thất kinh doanh** lớn hơn khoản phí tiết kiệm. Không quyết định chỉ dựa trên utilization bình quân của một ngày.

## 3. Dữ liệu cần thu thập trước khi đề xuất

### 3.1. Các nguồn dữ liệu trên Alibaba Cloud

| Nguồn | Dữ liệu chủ yếu | Dùng để | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Expenses and Costs → Cost Analysis** | Cost trend theo account/product/region/instance/tag, forecast | Đo spend và cost drivers, so trước/sau | Dữ liệu hóa đơn có **độ trễ**; không phải đồng hồ chi phí realtime. |
| **Cost Allocation Tags / resource groups** | Tags như `service`, `env`, `owner`, `cost-center` | Gán chi phí cho đúng đội/service | Cần kích hoạt cost tags, tags không áp cho mọi loại phí. |
| **ECS CloudMonitor** | CPU, network, disk và các host metrics tùy agent | Kiểm tra ECS under-/over-utilization | CPU thấp không đồng nghĩa RAM hay IOPS còn dư. |
| **ECS console / instance family specs** | vCPU, RAM, ENI, network PPS/BPS, EBS bandwidth/IOPS, zone inventory | Chọn target instance type hợp workload | Instance family mới có trade-off khác, không chỉ số vCPU. |
| **RDS/PolarDB monitoring + DAS** | CPU, memory, sessions, active connections, slow SQL, locks, IOPS/latency, storage | Xác định database CPU/memory/storage bottleneck | Thấp CPU vẫn có thể nghẽn lock, log IO, buffer pool, connection count. |
| **ACK Managed Prometheus / ARMS / Grafana** | Pod/container resource usage, requests, node allocatable, HPA, 5xx/p99 | Xem performance và scheduling | Phải lọc đúng namespace, owner và time window, tránh series thiếu. |
| **ACK Cost Insights** | Ước lượng/phân bổ chi phí theo cluster, namespace, node pool, workload | Tìm nhóm thừa resource requests hoặc idle nodes | Mô hình phân bổ/ước lượng **không luôn trùng hóa đơn thực tế**. |
| **ActionTrail / GitOps / CI** | History thay đổi loại instance, node pool config, scaling | Attribution khi chi phí đột biến | Không thay số liệu billing; bảo vệ audit logs. |

**Chi tiết mới của Cost Analysis năm 2026:** tài liệu chính thức nêu dữ liệu từ hóa đơn hoàn tất có thể cập nhật chậm hơn **một ngày**, phần chi phí tháng hiện tại xuất hiện khoảng **48 giờ sau khi chi tiết hóa đơn được tạo**, và chi phí chưa quyết toán có thể chưa phản ánh. Vì vậy, với một thay đổi vừa chạy hôm nay, đừng tuyên bố tiết kiệm chính thức chỉ vì đồ thị Cost Analysis chưa hiện phí. Đối chiếu [Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/).

### 3.2. Phân bổ chi phí bằng tags

Mẫu tag:

```yaml
costAllocation:
  service: orders-api
  environment: production
  team: orders-platform
  cost-center: commerce
  owner: sre-orders
  criticality: tier-1
```

Đây là **mẫu phân loại**, không phải một manifest để áp trực tiếp lên ECS/RDS/ACK. Áp các tag thực trên resources theo schema của từng Alibaba Cloud API/console; kích hoạt chúng thành **cost allocation tags** trong Expenses and Costs nếu dịch vụ hỗ trợ. Giá trị tags phải nhất quán, tránh thông tin bí mật/PII. Một resource dùng chung có thể cần **shared-cost allocation rule** (phân bổ theo tỷ lệ CPU/RAM requests, QPS hoặc bộ phận), không ép tất cả cost lên một đội.

Theo tài liệu Resource Management, tag mới có thể mất **tới khoảng 24 giờ** để xuất hiện trong Cost Analysis; có thể cần thời gian lâu hơn để phân bổ đầy đủ với billing data. [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label), [Resource tags for cost](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs).

### 3.3. Cửa sổ đo và mẫu tải

Nên thu thập đủ một **chu kỳ kinh doanh đầy đủ**: ngày thường, cuối tuần, cuối tháng, ngày khuyến mại, batch night, release lớn, reconciliation/backup. 7 ngày dữ liệu có thể quá ít nếu traffic cao nhất chỉ đến một lần/tháng. Chia ít nhất:

1. **Normal baseline:** p50/p95 CPU, memory working set, IOPS, QPS và p95 latency.
2. **Peak/seasonal:** giờ peak, ngày peak, burst 1–5 phút, chạy báo cáo, backup hoặc marketing campaign.
3. **Failure/maintenance:** một Pod/node/zone bị mất, DB failover, rolling deploy hoặc schema migration.
4. **Growth:** dự báo traffic và tăng trưởng dữ liệu trong 1–3 tháng hoặc theo horizon mua.
5. **Instrument quality:** missing metrics, time-zone UTC, gaps, sampling, canary vs toàn fleet.

Đừng dùng “CPU average 15%” để chọn giảm từ 16 vCPU xuống 2 vCPU nếu p99 CPU có lúc 85%, RAM 85% hoặc SQL latency tăng mạnh trong 5 phút peak.

## 4. Guardrails: đặt ranh giới trước khi cắt chi phí

### 4.1. SLO phải được phê duyệt

Ví dụ API `POST /api/orders`:

| SLI | Mục tiêu minh họa | Khi rightsizing cần giám sát |
| --- | --- | --- |
| Availability | ≥99,9% requests hợp lệ thành công trong 30 ngày | 5xx/timeout, business failures, error budget burn. |
| Latency | ≥99% requests hợp lệ hoàn tất ≤800 ms | p95/p99 và % requests dưới 800 ms. |
| Throughput | Đáp ứng **140 QPS peak** có burst 200 QPS | Queue lag, ALB target health, database throughput. |
| Consistency | Không duplicate orders hoặc mất outbox event khi retry | DB unique keys, idempotency, MQ DLQ/replay. |
| Resilience | Mất một node vẫn giữ tối thiểu hai API Pods Ready | PDB/topology spread, node pool headroom. |
| Recovery | RPO/RTO theo business/data owners | Backup/restore và failover rehearsal. |

**Đây không phải SLO mặc định của Alibaba Cloud.** Tổ chức phải định nghĩa những request nào thuộc denominator và cách tính lỗi; một response HTTP 200 nhưng đơn không xử lý xong có thể vẫn là **business failure**.

### 4.2. Ngưỡng an toàn không chỉ là CPU

Gợi ý các điều kiện **không nên tiếp tục downgrade**:

- CPU vCPU peak hoặc **throttling** sau thử nghiệm sát trần, p99 request latency tăng.
- Memory `working_set`/RSS vượt ngưỡng an toàn, GC pause dài, xuất hiện OOMKilled/swap.
- RDS `max_connections` hoặc Hikari `pending`/auth failures tăng khi scale API.
- Disk IOPS/BPS/latency chạm giới hạn của **target instance**, kể cả CPU còn trống.
- Node `allocatable` không đủ chứa desired Pods khi mất một node/zone.
- HPA max replicas không còn headroom; pending Pods hoặc node scale-out vượt business tolerance.
- Backup window/compaction/ETL làm ứng dụng chậm ngoài giờ được đo.
- Savings Plan/RI/subscription cam kết không còn hiệu quả sau thay đổi.

Các ngưỡng phần trăm cụ thể phải lấy từ **load test, ứng dụng và product limits**. Một quy tắc “dưới 30% CPU thì cắt 50%” không đúng chung cho mọi dịch vụ.

## 5. Chọn cấu hình ECS: không chỉ nhìn vCPU và RAM

**ECS instance type** là tổ hợp cố định của vCPU và memory; không thể giảm riêng vCPU mà giữ nguyên RAM trong cùng một thay đổi instance type. Ngoài vCPU/RAM, instance family quy định khả năng I/O, network, burst, CPU platform và đặc tính local disks/GPU.

### 5.1. Những metric có giá trị quyết định

| Tín hiệu | Nguồn | Cách diễn giải |
| --- | --- | --- |
| vCPU utilization p50/p95/p99 | CloudMonitor/ECS agent | Thấp liên tục có thể thừa CPU, nhưng phải xem thời gian peak và throughput. |
| Load average / runnable threads | OS/agent/APM | CPU saturation có thể tăng trước khi average CPU trông quá cao. |
| Memory used/available, page faults, swap, OOM | OS/CloudMonitor agent | Nếu chuyển từ RAM 32 GiB → 8 GiB, app có cache/heap/OS page cache phù hợp không? |
| Disk read/write IOPS và throughput | CloudMonitor/EBS metrics | Instance type nhỏ hơn có thể giảm **EBS performance ceiling**. |
| Storage latency/queue depth | EBS/OS metrics | Disk queue tăng gây latency dù CPU chỉ 10%. |
| Network bandwidth, packets/s, connection count | ECS/ALB/OS metrics | Không chuyển network-heavy API sang instance family với ENI/PPS thấp. |
| CPU credits (burstable) | Instance metrics khi dùng t-family | Credits hết có thể làm hiệu năng tụt dù CPU trung bình nhiều giờ thấp. |
| Billing method, renewal/discount | Expenses and Costs | Subscription/RI/SP có thể thay chi phí thực nhận sau resize. |
| Instance family/zone inventory | ECS instance type availability | Target type phải còn quota và hàng ở zone, OS/architecture tương thích. |

Ví dụ:

- Một batch compute CPU-bound chạy 2 giờ/ngày có thể phù hợp **schedule + pay-as-you-go** hơn việc giữ instance liên tục dù đã downsize.
- Redis cache tự quản trên ECS có thể phụ thuộc **RAM**; giảm từ 16 xuống 8 GiB chỉ vì CPU thấp sẽ gây OOM/evictions.
- Java worker có `-Xmx12g` và peak heap 9 GiB không thể đưa vào 8 GiB máy rồi kỳ vọng chạy ổn; phải tính **JVM heap + metaspace + native memory + direct buffers + OS + agent**.
- API có nhiều kết nối ngắn cần xem **PPS, ENI, connection tracking**, không chỉ throughput Mbps.
- Tải burst ngắn nhưng quan trọng có thể không phù hợp burstable family nếu credits không ổn định.

### 5.2. Cách chấm điểm các ứng viên

Không xếp hạng ứng viên chỉ theo giá:

| Candidate | CPU/RAM | I/O/network phù hợp | Độ rủi ro | Quyết định |
| --- | --- | --- | --- | --- |
| Giữ current | Dư CPU nhưng còn dư RAM | Đạt | Thấp về kỹ thuật, cao về lãng phí | Baseline/control. |
| General-purpose nhỏ hơn | Dư peak CPU, RAM đạt, I/O đáp ứng | Đạt nếu kiểm chứng | Cần restart/change window | **Test/canary** trước khi chọn. |
| Compute-optimized | Dư CPU, thiếu RAM cho JVM/cache | Không đạt RAM | OOM/GC | Loại. |
| Memory-optimized | RAM tốt, giá/CPU có thể cao | Hợp cache-heavy | Chi phí có thể tăng | Chỉ chọn nếu memory-bound. |
| Burstable | Average thấp, peak dài có thể cạn credit | Chưa chắc | Throttling/credit | Chỉ dùng khi profile có đủ credits. |
| Spot | Rẻ hơn nhưng có thể bị thu hồi | Hợp batch/stateless tolerant | Capacity interruption | Không tự dùng cho database stateful. |

**Một instance type nhỏ hơn có thể có giá thấp hơn nhưng tổng chi phí cao hơn** nếu phải tăng số replicas, mua thêm network/Disk performance, hoặc tạo lỗi khiến retry/timeout tăng.

## 6. Quy trình rightsizing ECS an toàn

### 6.1. Điều kiện trước khi đổi

1. Ghi resource/instance ID, region, zone, billing method, family, CPU/RAM, attached disks, ENI, EIP, security groups, RAM role và owner.
2. Thu thập ít nhất một chu kỳ tải, SLO, peak CPU/RAM/IOPS/PPS và tải maintenance. Tạo **before baseline**.
3. Xác minh target type có hỗ trợ đổi từ type hiện tại, đủ stock/quota và tương thích OS, architecture, drivers, ENI, disk/NVMe naming.
4. Xác minh hệ thống có replica/HA, backup/snapshot, khả năng restart services và không giữ trạng thái duy nhất trong RAM/local disk.
5. Ước lượng chênh lệch giá thực **theo billing method** và các commitment/discount đang có.
6. Tạo change ticket, maintenance window, approval, rollback trigger và người trực.

Tài liệu ECS 2026 xác nhận instance type change có thể gây **ngắt dịch vụ**; với các family/generation khác nhau có thể thay đổi device names cho NVMe. [ECS configuration changes](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes).

### 6.2. Subscription ECS khác pay-as-you-go

| Tình huống | Tác động/luồng chung | Billing |
| --- | --- | --- |
| **Pay-as-you-go** | Với instance `Running`, dừng máy rồi đổi type và start lại; `ModifyInstanceSpec` yêu cầu `Stopped` để đổi instance type | Từ khi cấu hình mới có hiệu lực tính theo loại mới; không nhầm stop với release. |
| **Subscription** | Có thể lên lịch thay đổi/restart theo workflow console; type mới cần **restart/start** để có hiệu lực | Upgrade trả chênh lệch kỳ còn lại; downgrade có quy tắc refund/quota/discount riêng. |
| **Subscription downgrade at renewal** | Cấu hình giảm có thể chỉ hiệu lực kỳ mới, cần làm theo thời hạn restart | Không mặc định tiết kiệm trên kỳ cũ. |
| **Spot** | Thay type khác/không hỗ trợ giống pay-as-you-go thường, tùy product rules | Có reclaim và giá động; thiết kế thay mới capacity thay vì resize thủ công. |

Với pay-as-you-go, tài liệu **Change the instance type of a pay-as-you-go ECS instance** hướng dẫn dùng **Standard Mode** khi stop. **Economical Mode** có thể thu hồi vCPU/RAM khiến máy khó start lại do không đủ inventory; không dùng mặc định trong maintenance resize. [ECS PAYG change](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance).

### 6.3. Lưu ý dữ liệu và rollback

- **Snapshot** dữ liệu phù hợp trước thay đổi nhưng không thay thế consistency/transaction quiescing; stateful application phải có backup ứng dụng hoặc checkpoint.
- **Scale-in CPU/RAM khác scale-in disk**. Disk không nhất thiết hỗ trợ giảm dung lượng và nếu hỗ trợ thì có điều kiện nghiêm ngặt; không coi mọi disk resize đều đảo ngược được.
- **Instance type change không tự đổi OS/app data**, nhưng khởi động lại có thể làm mất dữ liệu chỉ còn trong RAM, jobs dở dang và kết nối. Nếu ENI/network/storage characteristics khác, workload vẫn có thể lỗi.
- Rollback là **đổi ngược instance type**, có thể cần dừng/restart thêm, bị giới hạn stock/quota/billing. Không coi “rollback trong 30 giây” là chắc chắn.
- Nếu ECS là **ACK worker node**, không thao tác như một ECS độc lập đang phục vụ production. Dùng quy trình **ACK cordon/drain/node pool** ở mục 12.

### 6.4. Canaries và kiểm chứng

Với nhóm ECS đồng nhất có ALB hoặc job scheduler, thay **một** instance/test replica trước:

1. Rút khỏi traffic/drain hoặc chuyển job khỏi máy mục tiêu.
2. Snapshot/backup theo runbook, resize trong maintenance window.
3. Kiểm tra OS boot, NIC/storage paths, Java heap, service health và hệ thống giám sát.
4. Thêm lại canary, đo p95/p99, 5xx, CPU/RAM/IOPS/PPS trong một chu kỳ peak nhỏ có kiểm soát.
5. Chỉ mở rộng rollout khi pass và đường rollback thực tế còn khả dụng.

**Không dùng reboot OS bằng `reboot` để đảm bảo mọi instance type change có hiệu lực**: ECS hướng dẫn dùng restart/console/API phù hợp để tải cấu hình compute mới. [ECS restart](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances).

## 7. Rightsizing database khác rightsizing máy ảo

Database không chỉ là một tiến trình sử dụng CPU/RAM. Kích cỡ database còn quyết định **giới hạn kết nối, tốc độ truy cập dữ liệu, cache hit rate, disk/network capacity, query plans, tốc độ checkpoint/binlog và độ ổn định khi failover**.

### 7.1. Đo performance của RDS/PolarDB theo bốn lớp

| Lớp | Metrics/quan sát | Câu hỏi trước khi giảm |
| --- | --- | --- |
| **CPU/compute** | CPU usage, active SQL threads, QPS/TPS, execution plan, slow query | CPU thấp do workload nhẹ hay do chờ lock/I/O? Peak/maintenance có đủ vCPU không? |
| **Memory/cache** | Buffer pool/cache hit, memory used/available, sort/temp tables, swap/OOM | Giảm RAM có làm tăng physical reads và query latency không? |
| **Storage/I/O** | IOPS, throughput, I/O latency, disk usage, log flush/fsync time, backup | Target spec/disk tier có đủ I/O? Storage growth và free space có headroom? |
| **Connections/locking** | Current/max connections, active sessions, Hikari pending, locks/deadlocks | Scale ACK có thể tăng số connections? Pool có chặn quá nhiều session không? |

Mức CPU 10–15% **không chứng minh** database thừa tài nguyên nếu buffer pool đang dùng gần hết RAM, nhiều query phải đọc disk khi cache bị giảm hoặc workload đang bị lock serialization. Nên dùng **Database Autonomy Service (DAS)**, RDS/PolarDB metrics và slow SQL logs để tách compute-bound, I/O-bound và query-plan bottlenecks trước khi quyết định.

### 7.2. Khác biệt giữa CPU, memory, disk size và disk performance

Ví dụ một RDS MySQL 8 vCPU/32 GiB:

- CPU p95 = 23%, peak burst 60%.
- RAM used = 28 GiB; buffer pool ≈22 GiB; cache hit rate cao.
- Disk IOPS trung bình thấp, nhưng p99 read latency tăng trong báo cáo cuối tháng.

Giảm xuống 4 vCPU/8 GiB có thể tiết kiệm compute nhưng gây **cache miss** và disk I/O, khiến p99 query latency tăng dù CPU vẫn chưa 100%. Ứng viên hợp lý hơn có thể là **4 vCPU/16 GiB** nếu instance family/edition hỗ trợ và load test đạt, hoặc giữ 32 GiB nhưng **tối ưu SQL/index/table layout** để giảm I/O trước.

Ngược lại database có CPU p95 8%, memory used 20%, connection peaks thấp có thể là ứng viên giảm cấu hình—nhưng phải xem backup, ETL, failover, batch jobs và sự kiện tăng tải. **Chỉ số DB connection count** cũng chưa đủ: 200 kết nối idle khác 200 session đang chạy truy vấn đắt đỏ.

## 8. ApsaraDB RDS MySQL: quy trình giảm/tăng cấu hình

### 8.1. Tiền kiểm và ràng buộc

Theo tài liệu ApsaraDB RDS MySQL cập nhật tháng 8/2026:

- Instance subscription hoặc pay-as-you-go (không tự áp quy trình này cho serverless) phải ở trạng thái **Running**, không có unpaid orders hoặc task thay đổi xung đột.
- Một thay đổi có thể đổi instance edition, type và storage theo **khả năng cụ thể**; phải dùng trang **Change Specifications** để xem các options.
- **Instance ID và endpoint** thường giữ nguyên sau khi scale; nếu host migration xảy ra, IP phía sau hostname có thể thay đổi. **Không pin IP RDS**; dùng endpoint và client reconnect.
- Không cần ứng dụng tự reboot RDS sau khi change, nhưng **transient connection disconnect/switchover** có thể xảy ra. Cần bảo đảm JDBC pool retry/reconnect và idempotency với writes.
- Sau khi submit, một số change orders **không hủy được**, rollback có thể phải tạo order ngược và chờ hoàn thành.

Các điều kiện scale-in storage phụ thuộc **disk type/engine/edition**; không nói “ổ RDS lúc nào cũng chỉ tăng không giảm”, nhưng cũng không dựa vào tính năng scale-in khi option không được console hỗ trợ. Kiểm tra engine cụ thể và backup trước. [RDS MySQL Change Configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance).

### 8.2. Cơ chế gắn tải và chi phí

Tính toán một target DB theo:

1. **Active workload:** peak TPS/queries, read/write ratio và thời gian backup/maintenance.
2. **Query efficiency:** top slow SQL, execution plans, indexes, overfetch, N+1 queries, lock contention. Tối ưu SQL có thể tiết kiệm lớn hơn giảm RAM.
3. **Memory budget:** buffer pool, temporary tables, connection buffers, OS/engine overhead; theo dõi cache misses.
4. **Connection ceiling:** tổng pool của Spring Boot Pods + worker + reporting, có headroom.
5. **I/O limits:** IOPS, BPS và latency của cloud disks, throughput khi restore, backup, compaction.
6. **Resilience:** HA edition, standby/secondary, failover time, RPO/RTO và backup/PITR.
7. **Pricing:** cost mới theo region/edition/type, pay-as-you-go và subscription/refund terms; không nhầm storage fee với instance compute.

**Không giảm HA edition xuống Basic Edition chỉ để “giảm số node” mà không đánh giá RTO/RPO.** RDS Basic có một node, khi restart/spec change hoặc failure có thể mất khả dụng lâu hơn. Chi phí giảm nhưng **failure model** thay đổi; cần business/security approval riêng.

### 8.3. Change plan RDS có thể nghiệm thu

| Bước | Hành động | Bằng chứng |
| --- | --- | --- |
| Preflight | Backup/restore point, available storage, replication lag, quyền, peak SQL, connection metrics | Change ticket + dashboard + backup status |
| Compare | Kiểm tra candidate type, IOPS/memory/connection limits, giá và edition | Diff cấu hình, giá thực trong console |
| Readiness | App reconnect policy, Hikari pool, transaction idempotency, timeout/retry, DBA on-call | Kết quả staging failover/drill |
| Execute | Thay **một** DB test hoặc production theo maintenance window và approval | Task ID, thời gian, người phê duyệt |
| Validate | Connections, p95/p99 SQL, deadlocks, replica lag, write correctness, API SLO | Before/after charts, smoke tests |
| Observe | Peak nhỏ + peak thực, backup job, storage capacity, billing sau độ trễ | Report 24–72 giờ và ít nhất một chu kỳ peak |
| Rollback | Nếu vi phạm guardrail, nâng/đổi type an toàn hoặc chuyển traffic về replica/cluster đã chuẩn bị theo DR plan | Runbook và approval |

Ví dụ điều kiện **rollback** (minh họa, phải điều chỉnh theo baseline):

```text
Trong 15 phút sau thay đổi:
  - API 5xx >1% trong ít nhất 5 phút, hoặc
  - p99 /api/orders tăng >30% so baseline ở traffic tương đương, hoặc
  - RDS connections >85% configured maximum, hoặc
  - Hikari pending >0 kéo dài cùng timeouts, hoặc
  - DB deadlocks / slow query p99 vi phạm SLO.
Khi trigger:
  - Dừng rollout/traffic amplification
  - Đánh giá nâng lại spec hoặc thực hiện failover/recovery theo runbook
  - Không tự rollback schema/data và không retry POST thiếu idempotency
```

**Điều kiện rủi ro thấp hơn có thể dùng cho staging, chặt hơn cho critical production.** Một lần thay đổi cấu hình thất bại không phải lý do tắt toàn bộ cảnh báo DB.

### 8.4. DAS automatic scaling không phải “bật cho mọi RDS”

Alibaba Cloud **Database Autonomy Service (DAS)** hỗ trợ **automatic performance scaling** cho những edition/instance RDS MySQL và PolarDB được liệt kê, có thể scale up và scale down khi tải biến động. Cần kiểm tra:

- Engine, edition, disk type, region, role liên quan và điều kiện hoạt động.
- Thresholds CPU/observation window, scale-in cooldown và giới hạn min/max.
- Có xảy ra switchover/transient disconnect không; ứng dụng phải tự reconnect.
- Mỗi lần scale có chi phí và ảnh hưởng stability; không bật scale phản ứng quá nhạy với burst 30 giây.
- Hạn mức tổng phí, gói mua và cảnh báo để tự động scale không tạo bất ngờ hóa đơn.

Đây là **tính năng bổ trợ**, không thay thế quyền quyết định tối ưu SQL hay phiên bản schema. [DAS Automatic Performance Scaling](https://www.alibabacloud.com/help/en/das/user-guide/automatic-performance-scaling), [RDS Scaling FAQ](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance).

## 9. PolarDB: primary, read-only nodes, storage và Serverless

**PolarDB** là hệ database quản lý với compute nodes và shared storage theo kiến trúc/edition. Chi phí có thể gồm **primary/read-only compute**, storage, backup vượt quota, SQL Explorer và dịch vụ đi kèm; ngay cả cluster subscription, phần storage/backup/feature có thể tiếp tục ghi nhận phí theo mức dùng.

### 9.1. Những quyết định rightsizing riêng

| Câu hỏi | Tác động |
| --- | --- |
| Cluster có bao nhiêu read-only nodes? | Tốn thêm compute; nhưng loại bỏ có thể làm read queries dồn về primary. |
| Primary đang chịu write CPU/locks? | Giảm read-only node không giảm write bottleneck. |
| Read/write split có hoạt động đúng? | Một application chỉ dùng primary endpoint làm read replica dư thừa dù chi phí cao. |
| Các node có spec khác nhau? | Một số autoscaling modes áp chung spec hoặc đồng bộ read-only specs khi scale-in. |
| Serverless/elastic capacity có hỗ trợ edition/version? | Có thể tối ưu tải biến thiên nhưng cần test latency, cap và billing. |
| Storage/backup/egress chiếm bao nhiêu? | Giảm compute không tự xóa storage, snapshots, logs hoặc network charges. |

### 9.2. Manual specification change và autoscaling

PolarDB for MySQL cho phép change configuration theo product/edition: thay node specs, số nodes, storage policy hoặc bật cơ chế Serverless nếu được hỗ trợ. Trong một số mode, spec change có **planned switchover và transient disconnect**; cần theo dõi replication lag, endpoints, JDBC reconnection và hot sessions.

**Lưu ý khác biệt phiên bản năm 2026:** tài liệu [PolarDB elastic auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) mô tả một cơ chế auto scaling riêng áp dụng cho **PolarDB MySQL 5.6**; các edition/version khác có mô hình **Serverless** hoặc DAS auto scaling được hỗ trợ riêng. **Không** hiểu “PolarDB luôn tự thu nhỏ/tự mở rộng miễn phí” hoặc copy hướng dẫn 5.6 sang cluster khác. DAS auto scaling có thể có yêu cầu **Enterprise Edition / Cluster Edition**, và khi scale-in có thể thay spec cả cluster. [DAS/PolarDB auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-the-auto-scaling-feature-of-das).

Quy trình:

1. Xác minh product edition/cluster series, primary/read replicas, vCPU/RAM per node, storage mode và tính phí.
2. Tách workload **write** và **read** ở telemetry. Kiểm tra primary CPU/lock, read-only node QPS/lag/CPU.
3. Kiểm tra SQL query plans và index trước khi giảm node; nếu read-heavy nhưng one-node idle, đánh giá **routing** chứ không kết luận node vô dụng.
4. Chọn một phương án: giảm **node class**, giảm **read-only count**, chuyển sang **Serverless** hoặc tinh chỉnh **auto scaling** phù hợp version. Mỗi phương án có rủi ro khác.
5. Thử staging cùng dữ liệu đại diện, sau đó dùng maintenance/cutover plan có smoke tests và tính đúng dữ liệu.
6. Kiểm tra billing mới, không bỏ qua charges về shared storage và backups.

### 9.3. Đừng gộp storage vào compute savings

Một bảng hóa đơn minh họa:

```text
PolarDB compute (primary + replicas)   1,800 USD/tháng
Shared storage                         420 USD/tháng
Backup/storage vượt quota             120 USD/tháng
SQL Explorer/logging                    60 USD/tháng
Tổng trước                            2,400 USD/tháng

Giảm compute 25%:
  Compute mới ≈ 1,350 USD
  Các phí khác tạm giữ ≈ 600 USD
  Tổng ≈ 1,950 USD
Tiết kiệm trên tổng ≈ 450/2,400 = 18,75%, không phải 25%.
```

Đây là **giá giả lập**, không phải mức phí thực. Nếu giảm read replica tạo thêm tải trên primary và phải nâng primary sau đó, số tiền tiết kiệm có thể thấp hơn. Trước khi thực hiện, dùng bảng giá console/Cost Analysis theo đúng region/account/discounts. [PolarDB Change Configuration](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/change-configuration).

## 10. Chuẩn hóa quyền và workflow cho database rightsizing

Một change plan database cần owner/phê duyệt và sự phối hợp của:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business owner** | Xác nhận SLO, loss tolerance và maintenance window. |
| **DBA/Data owner** | Xem SQL/backup/replication, thay spec, kiểm tra tính đúng dữ liệu. |
| **Service engineer** | Kiểm tra JDBC pool, timeout/retries, transaction idempotency và smoke tests. |
| **SRE/Platform** | Thu thập telemetry, thay route khi cần, rollback và on-call. |
| **FinOps** | Xác nhận spend/rate, discount/commitments và đo savings thực. |
| **Security** | Review RAM roles/secrets và impact nếu phải thay endpoint/permission. |

Phân quyền **quan sát** cho nhiều nhóm nhưng phân quyền **ModifyDBInstanceSpec / ModifyDBNodeClass** cho role đã được phê duyệt, không dùng account root trong pipeline. Khi thử ở production, **không** đưa password DB vào change ticket; dùng KMS Secrets Manager, RAM roles/STS và audit ActionTrail.

## 11. ACK: vì sao CPU utilization thấp không đồng nghĩa node pool giảm được?

Một Pod khai báo resource `requests` để scheduler dự trữ capacity, không phải lời khẳng định Pod **đang dùng** lượng CPU/RAM đó. ACK/Kubernetes quyết định liệu một node có thể nhận thêm Pod bằng **requested resources**, không xếp chỗ dựa vào CPU usage nhất thời. Node phải dành capacity cho kubelet, OS, container runtime, CNI, DaemonSets và các thành phần hệ thống.

### 11.1. Bốn lớp tài nguyên cần phân biệt

```mermaid
flowchart TD
    A["Business demand: QPS / jobs / queue backlog"] --> B["Workload Pods: HPA / KEDA / VPA"]
    B --> C["Pod CPU/memory requests + limits"]
    C --> D["Kubernetes scheduler vs node allocatable"]
    D --> E["ACK node pool min/max + instance types"]
    E --> F["ECS node billing + disk/network cost"]
    F --> G["ACK Cost Insights + Expenses and Costs"]
    H["ARMS/Prometheus: real usage, p95/p99, OOM/throttle"] --> B
    H --> C
    H --> D
```

| Mức | Khái niệm | Ví dụ |
| --- | --- | --- |
| **Node Capacity** | vCPU/RAM vật lý/ảo do ECS instance cung cấp | ECS 8 vCPU/32 GiB. |
| **Node Allocatable** | Tài nguyên scheduler có thể dùng sau system reservation/eviction | Ít hơn 8 vCPU/32 GiB. |
| **Pod Requests** | Lượng Pod cần được đảm bảo để scheduler đặt chỗ | 4 Pods × `2 CPU` = 8 CPU requests. |
| **Pod Actual Usage** | CPU/memory thực tế dùng tại thời điểm đo | 4 Pods mỗi Pod dùng 0,3 CPU → 1,2 CPU. |
| **Pod Limits** | Trần CPU throttle/memory OOM nếu thiết lập | `cpu=3`, `memory=2Gi` mỗi Pod. |
| **Node pool Expected/Min/Max** | Số node mà ACK/manual/auto scaling duy trì | Min 3 nodes, max 10 nodes. |

Nếu Pods requests 7,5 CPU trong khi node allocatable chỉ 7,0 CPU, scheduler phải cần thêm node **dù usage thực tế chỉ 1,2 CPU**. Vì thế **right-size requests** thường là bước cần làm trước khi cố giảm số nodes.

### 11.2. Requests nhỏ quá cũng nguy hiểm

Đặt `requests.cpu: 10m` chỉ để scheduler nén 100 Pods lên một node nhưng mỗi Pod thực dùng 250m có thể khiến workload bị **CPU contention/throttle** hoặc node nóng, p99 tăng và HPA scale sai. Memory requests quá thấp có thể tạo **node memory pressure**, evictions hoặc OOM; memory limits quá thấp trực tiếp gây OOMKilled.

Phương pháp an toàn:

1. Lấy p50/p95/p99 CPU use, memory working set/RSS và workload peaks **theo container**, tách sidecar/agent.
2. Xác định JVM heap/direct/native memory, startup spikes, request concurrency và batch jobs.
3. Chọn CPU requests dựa trên throughput/SLO và khả năng chịu contention; chọn memory requests/limits theo peak có headroom.
4. Đặt resource limits với hiểu biết về throttling/evictions; không chỉ dùng một công thức requests=average.
5. Theo dõi scheduling, OOM, Pod readiness, p99/error budget và rollback khi vi phạm.
6. Với **HPA CPU utilization** dùng tỷ lệ usage/requests, nên **giảm CPU requests có thể khiến HPA tăng replicas** dù traffic không đổi; mô hình lại total node cost.

### 11.3. Vì sao cần cost insight riêng cho ACK?

Chi phí thực thường được Alibaba Cloud tính ở **ECS worker**, storage, network, CLB/ALB và dịch vụ quản lý; Pod Kubernetes không có hóa đơn cloud riêng theo từng instance. **ACK Cost Insights** ước lượng/phân bổ node cost tới **namespace, workload, node pool** bằng mô hình CPU/memory requested và những trọng số nhất định. [Enable Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-cost-insights), [Cost Estimation Models](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cost-allocation-model-overview).

Phải phân biệt:

- **Allocated cost:** phí ECS/node được phân cho các Pods theo model; tổng có thể có shared/system/unallocated residual.
- **Actual invoice:** Alibaba Cloud bill theo resource, pricing, discount, taxes/credits và usage; không trùng tuyệt đối model.
- **Opportunity cost:** phí của **unused/schedulable capacity** có thể giảm được nếu thu nhỏ thật node count/type. Giảm Pod requests mà **không loại được node** có thể chỉ tăng utilization ratio, chưa tiết kiệm tiền.

Tài liệu ACK Cost Insights tháng 10/2026 có nhiều model: **CPU requests**, **memory requests** và **weighted CPU-memory hybrid**. Chọn model phù hợp đặc tính workload, đừng mặc định tỷ lệ phân bổ theo CPU phản ánh đúng chi phí memory-heavy Pods. Một khác biệt quan trọng trong dashboard: **cluster-level cost** có tùy chọn actual billing với discount, trong khi **application/namespace cost estimates** được tính dựa trên original billing không có discount; vì vậy không cộng các chi phí ước tính Pod rồi khẳng định đó là hóa đơn ròng. [ACK Cost Insights dashboard](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis).

## 12. Đo ACK trước khi resize node pools

### 12.1. Lệnh chỉ đọc ở cluster test/prod có quyền phù hợp

```bash
# Kiểm tra cluster/namespace/context trước khi đọc:
kubectl config current-context
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -A --containers

# Khai báo requests, limits và scheduling:
kubectl -n orders get deploy orders-api -o yaml
kubectl describe node <node-name>
kubectl get pods -A --field-selector=status.phase=Pending
kubectl -n orders get hpa
kubectl -n orders get pdb

# Tìm Pods không được schedule hoặc phải retry:
kubectl -n orders get events --sort-by=.lastTimestamp
```

Các lệnh trên không sửa trạng thái nhưng có thể hiển thị **Pod environment, image references và metadata** trong `get deploy -o yaml`; không dán nguyên nội dung vào ticket công khai. `kubectl top` yêu cầu Metrics Server; nếu thiếu, không kết luận CPU sử dụng bằng 0.

### 12.2. PromQL tham khảo

Ví dụ Prometheus/cAdvisor/kube-state-metrics đã được bật ở ACK; tên metric và labels phụ thuộc exporter/version:

```promql
# CPU cores đang dùng, tổng theo container ứng dụng:
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="orders",container!="",container!="POD"
  }[5m])
)

# Memory working set theo Pod (bytes):
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="orders",container!="",container!="POD"
  }
)

# CPU requests của Pods theo namespace (cores):
sum by (namespace) (
  kube_pod_container_resource_requests{
    resource="cpu",unit="core"
  }
)

# Node allocatable CPU cores:
sum(kube_node_status_allocatable{resource="cpu",unit="core"})
```

Không dùng các query trên để tính saving cuối cùng nếu bạn chưa chắc:

- Filter series đã dừng/terminating Pods và container sidecars đúng.
- Metric có giá trị và labels theo version KSM/cAdvisor đang dùng.
- CPU requests chỉ là scheduler reservation, không phải utilization.
- Node allocatable là tổng **của cluster hoặc pool có filter phù hợp**, không dùng toàn cluster để quyết định một node pool chuyên dụng.
- Memory working set có thể chứa cache có thể reclaim; cần xem RSS/oom/evictions và application heap để đặt limits.

### 12.3. Dấu hiệu node pool còn lãng phí

| Tín hiệu | Đánh giá tiếp |
| --- | --- |
| Nodes CPU trung bình thấp | Xem **per-node** p95/p99, pods requests và scheduling constraints, không chỉ cluster average. |
| Memory allocatable còn nhiều nhưng Pods Pending | Kiểm tra CPU requests, taints/tolerations, node selectors, topology, PV affinity, GPU và maxPods/IP. |
| Một node rất nóng, phần còn lại nhàn | Topology/affinity, load imbalance, network locality và pod placement; không vội scale-down. |
| HPA giữ nhiều replicas khi traffic thấp | Kiểm tra CPU usage/requests, stabilizationWindow, custom metrics, CronHPA/KEDA và minReplicas. |
| Auto-scaler không scale-in | PDB, DaemonSets, Pods dùng local storage/hostPath, scale-down thresholds, min nodes hoặc fixed workloads. |
| Node pool type mới rẻ nhưng nodes cũ vẫn chạy | **Node pool edit chỉ áp cho new nodes**; phải có kế hoạch migrate/drain/remove cũ. |

ACK cũng cảnh báo cách node auto scaling đánh giá **allocatable/reservations** và quyết định scale phụ thuộc **scaling solution**, có sự khác biệt giữa node auto scaling truyền thống và node instant scaling. [ACK Node Autoscaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling).

## 13. Rightsizing ACK node pool: thay cấu hình khác với thay node đang chạy

**Node pool** là tập các worker nodes ECS dùng cùng cấu hình/quy tắc quản lý. Trong ACK console có thể chỉnh một số trường như **instance types, vSwitches, billing method, system disk và auto scaling settings**.

**Điểm dễ sai nhất:** tài liệu ACK về quản lý node pool nêu **sửa instance type trong cấu hình node pool thường chỉ áp dụng cho các node mới được thêm vào**, không tự đổi loại những ECS nodes đang chạy. Vì vậy, khi một nhóm sửa `ecs.g7.large` → một type rẻ hơn trong form, **bill nodes cũ không tự giảm**. Muốn nhận chi phí mới phải **thêm node mới đúng type, drain workload an toàn, loại node cũ theo quy trình**. [Manage ACK Node Pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool).

### 13.1. Hai phương án thay đổi

| Phương án | Phù hợp | Hạn chế |
| --- | --- | --- |
| **Resize từng ECS worker** | Một/vài nodes pay-as-you-go, cần giữ identity/node storage layout | Phải drain, dừng ECS, đổi instance type, start và uncordon; downtime node, rủi ro nếu pool đang autoscale. |
| **Blue/green node pool hoặc thay nodes trong pool** | Nhiều nodes, muốn chuyển instance family/zone/billing hoặc dọn cấu hình cũ | Tạm có **double capacity cost**, cần scheduler placement, PDB và dọn old nodes; node-specific custom data mất. |

Theo tài liệu **Change the instance type of a worker node** (cập nhật 2026), khi resize đơn node cần backup node data, tạm chuyển node pool scaling về Manual nếu đang autoscale, **drain trước khi đổi ECS spec**; sau khi node Ready có thể bật scheduling và auto scaling lại. Với thay loại nodes từ cùng pool, hướng dẫn là **edit pool → scale-out node mới → drain nodes cũ → verify → remove nodes cũ**. [ACK Worker Node Resize](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-the-configurations-of-a-worker-node).

### 13.2. Kế hoạch migrate node pool kiểu blue/green

```mermaid
flowchart TD
    A["Baseline: SLO + requests/limits + Cost Insights"] --> B["Chọn instance type/zone/stock + calculate target cost"]
    B --> C["Create/edit new node pool config, taints/labels policies"]
    C --> D["Scale out 1-2 candidate nodes (temporary overlap cost)"]
    D --> E["Validate Ready + CNI/CSI/DaemonSets + Pod scheduling"]
    E --> F["Cordon + drain 1 old node respecting PDB"]
    F --> G{"Pods healthy and API/DB SLO PASS?"}
    G -->|No| R["Stop migration; restore capacity/rollback"]
    G -->|Yes| H["Repeat in small batches and zones"]
    H --> I["Remove old nodes via ACK lifecycle controls"]
    I --> J["Verify actual ECS bill and capacity headroom"]
```

Các bước chi tiết:

1. **Preflight:** Pod requests/limits/HPA, PDB, topology spread, taints/tolerations, affinity, DaemonSet overhead, PV node affinity, local storage và maxPods/IP capacity.
2. **Select target:** kiểm tra type còn stock ở **từng zone**, system disk/image/OS architecture, CPU platform, ENI, ESSD bandwidth, quota ECS và min/max nodes.
3. **Provision:** tạo node pool mới hoặc edit pool như hướng dẫn; scale-out **với số lượng ít**, kiểm tra node Ready, CNI, CSI, log/monitor agents.
4. **Place canary workload:** cấu hình scheduling có kiểm soát (tolerations/node affinity hoặc rollout) cho 1–2 dịch vụ, chạy smoke/load test.
5. **Cordon/drain old node:** kiểm tra PDB và capacity mới. Drain **từng node**, quan sát Pods Ready, ALB targets và p95/p99. Không dùng force delete Pods quan trọng để ép tiết kiệm.
6. **Validate:** DB pools, MQ, session continuity và storage mounts; không kết luận pass chỉ vì `kubectl get nodes` hiện Ready.
7. **Remove old node:** thông qua ACK node pool management/lifecycle, kiểm tra ECS instance và **disks/EIPs** bị giải phóng đúng, không còn orphan resources.
8. **Observe and bill:** theo dõi 24–72 giờ và ít nhất một giờ peak, sau đó xem Cost Analysis khi billing được cập nhật.

### 13.3. Lệnh kiểm tra và drain minh họa

```bash
# Xác minh context, quyền và node workloads trước:
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <old-node>
kubectl get pods -A --field-selector spec.nodeName=<old-node> -o wide
kubectl get pdb -A

# CHỈ TRONG CHANGE WINDOW ĐÃ DUYỆT:
kubectl cordon <old-node>
kubectl drain <old-node> --ignore-daemonsets --delete-emptydir-data --timeout=10m

# Xem hiệu ứng và trạng thái Pods:
kubectl get pods -A -o wide
kubectl -n orders rollout status deployment/orders-api --timeout=5m

# Nếu dừng migration, có thể mở scheduling lại trên node còn hợp lệ:
kubectl uncordon <old-node>
```

**CẢNH BÁO:** `--delete-emptydir-data` đồng ý **xóa dữ liệu EmptyDir** khi Pod bị evict; chỉ dùng sau khi đã xác minh ứng dụng không giữ business state ở đây. Không dùng `--force` hoặc `--disable-eviction` để vượt PDB cho production trừ quy trình khẩn cấp có phê duyệt. Drain có thể bị chặn bởi PDB, stateful Pods, Pod không có controller, local storage, quota/IP exhaustion hoặc topology; **đây là safety feedback**, không phải lỗi nên bỏ qua. Các lệnh chỉ là **mẫu runbook**, không phải yêu cầu người học chạy trên production.

Đặc biệt, khi **scale-in node pool**, các ECS instances pay-as-you-go có thể bị release cùng **system/data disks gắn theo lifecycle của node**, khiến dữ liệu local bị xóa vĩnh viễn. [ACK Manual Node Pool Scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool). Dùng OSS/NAS/PVC phù hợp, backup trước, không giữ database hoặc file kinh doanh chỉ trên hostPath/node disk.

### 13.4. Tại sao scale-in không xảy ra?

| Triệu chứng | Nguyên nhân điển hình | Biện pháp |
| --- | --- | --- |
| HPA giảm Pods nhưng node count không giảm | Node pool Manual hoặc autoscaler scale-down disabled/min nodes cao | Kiểm tra scaling mode, min/max, logs của autoscaler. |
| Có node rảnh nhưng autoscaler không evict | PDB yêu cầu minAvailable, single replica hoặc local storage | Sửa khả năng HA/PDB/storage; không ép evict gây gián đoạn. |
| Pods Pending khi node khác còn CPU | CPU/memory requests quá cao, topology/taints/PV affinity, maxPods/IP | Dùng events/describe/scheduling diagnostics. |
| Nodes mới vào pool nhưng Pod không chạy | labels/taints/architecture/OS khác, CSI/CNI chưa sẵn sàng | So node config và workload selectors, daemonsets. |
| Cluster bill không giảm | Old ECS nodes chưa release, subscription còn hạn, commitments vẫn trả, cost data lag | Đối chiếu ECS instances, bill, commitment coverage sau 48h+. |
| CPU rất nhàn nhưng memory gần limit | Memory-bound service hoặc large sidecars | Right-size CPU khác memory, dùng family có ratio phù hợp. |

**Không cần đồng nhất minNodes=0 cho mọi pool**. Một hệ thống quan trọng cần sẵn node capacity để không đợi tạo ECS khi traffic burst hoặc zone lỗi; cần tính cost của idle capacity như **phí bảo đảm availability**, không mặc định “waste”.

## 14. HPA, VPA, CronHPA, KEDA và node scaling: phối hợp đúng vai trò

### 14.1. Workload scaling và node scaling có nhiệm vụ khác nhau

| Công cụ | Tăng/giảm cái gì? | Trường hợp phù hợp | Rủi ro/cần thiết |
| --- | --- | --- | --- |
| **HPA** | Số replicas Pods | HTTP QPS/CPU/metrics theo traffic | CPU target phụ thuộc requests, metric availability và stabilization. |
| **VPA** | CPU/memory requests (và limits tùy mode/policy) của Pod | Ứng dụng có profile thay đổi, cần tư vấn requests | Có thể **evict/recreate Pods** ở một số update modes, xung đột với HPA CPU. |
| **CronHPA** | Replicas theo lịch | Traffic biết trước theo giờ, ngày sự kiện | Xung đột nếu cùng điều khiển replicas với HPA; cần cơ chế tương thích. |
| **KEDA** | Replicas theo event metrics | ApsaraMQ/Kafka/RabbitMQ, backlog jobs | Event source credential/metrics, min replicas, cold start và DLQ semantics. |
| **Node auto scaling** | Số ECS worker nodes theo unschedulable Pods | Workloads tăng/giảm có thể lập kế hoạch | PDB, allocatable, stock, latency node boot, scale-down. |
| **Node instant scaling** | Provision nodes với logic nhanh/large scale | ACK clusters lớn, nhu cầu burst, multi-family/zone | Giới hạn theo phiên bản/cụm và chính sách stock. |
| **Virtual nodes / ECI** | Pod capacity không cần quản lý worker ECS truyền thống | Batch/burst không muốn over-provision nodes | Billing theo ECI, startup/performance/storage/network compatibility. |

Theo tài liệu ACK **cluster cost optimization** 2026, có thể phối hợp HPA, VPA, KEDA, CronHPA và node/instant scaling, nhưng phải theo điều kiện từng autoscaler. Không bật tất cả rồi mặc nhiên kỳ vọng chúng tự phối hợp. [ACK Cluster Cost Optimization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-cost-optimization-recommendations).

### 14.2. Ví dụ HPA tính theo CPU utilization

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Nếu Pod request `cpu=1000m` và actual usage `500m`, HPA CPU utilization đo khoảng 50%. Khi giảm request về `500m` nhưng actual vẫn 500m, utilization thành **100%**, HPA có thể scale-out để đạt target 65%. Vì thế **giảm CPU requests có thể tăng số Pods và node cost**, không tự tiết kiệm.

Tương tự, **VPA + HPA đều dựa trên CPU/memory utilization** có thể điều khiển nhau gây xung đột. Một cách hợp lý là VPA ở mode **recommendation-only** để phân tích requests, còn HPA dùng custom metric như QPS/queue length, hoặc lựa chọn một chủ cơ chế scaling theo kiến trúc.

### 14.3. KEDA cho worker bất đồng bộ

Giả sử `fulfillment-worker` xử lý ApsaraMQ jobs với tải tăng từ 0 → 20.000 messages/phút trong một chiến dịch. Có thể cân nhắc autoscaling theo **queue lag/age**, không chỉ CPU, nhưng cần:

- Tính số message một worker xử lý trong latency/ack deadline mục tiêu.
- Thiết lập `minReplicaCount` hợp lý nếu consumer warm-up hoặc SLO nhạy.
- Quản lý credentials đọc metrics và consume MQ bằng RAM role/STS/Secrets Manager.
- Dedupe/idempotent handling vì redelivery trong failover/scale-in.
- Kiểm tra node capacity: Pod scale-out nhanh nhưng node provisioning chậm có thể làm backlog tăng.
- Đánh giá ECI/virtual nodes cho peak ngắn với chi phí thực, không giả định ECI luôn rẻ hơn ECS worker.

**Autoscaling nhằm đạt SLO với ít tài nguyên nhất có thể**, không đồng nghĩa giữ mọi Pod ở 90% CPU.

## 15. Placement, bin packing và failure domains

**Bin packing** là xếp Pods vừa lên ít nodes hơn để giảm idle capacity. Nhưng “xếp kín” toàn cluster làm giảm khả năng chịu lỗi, nhất là khi một zone/node bị mất và Pods cần reschedule.

### 15.1. Các ràng buộc thường giới hạn saving

- **Topology spread / anti-affinity:** 3 API replicas nên trải trên nhiều nodes/zones, có thể tạo một lượng idle capacity cần thiết.
- **PDB:** bảo vệ voluntary disruptions khi drain; một Pod đơn lẻ có minAvailable 1 sẽ chặn eviction.
- **Dedicated pools:** workload GPU, high-memory, regulated data, spot/batch và system Pods cần tách, có thể thừa capacity vì isolation.
- **Taints/labels:** Pod selectors quá hẹp làm node rảnh không nhận được Pod khác.
- **PVC locality:** disk chỉ mount một zone/node khiến Pod khó di chuyển.
- **DaemonSet overhead:** agents/CNI/security drivers tiêu thụ CPU/RAM trên **mỗi** node; thêm nhiều nodes nhỏ có thể làm tổng overhead tăng.
- **Network Pod IP/ENI limits:** node còn CPU nhưng không còn IP slots hoặc ENI capacity.

### 15.2. Ví dụ “tiết kiệm nhưng không chịu nổi lỗi node”

Giả sử 3 replicas API, mỗi Pod request `1 CPU/2Gi`; node pool có hai nodes mỗi node allocatable 4 CPU/8Gi. Có thể đặt 3 Pods lên hai nodes và nhìn như đủ. Nhưng nếu một node mất và node còn lại đã có 2 Pods + system DaemonSets, **capacity còn lại có thể không đủ Pod thứ ba**. Cần tính **N+1 capacity** hoặc multi-zone standby, node scale-out timing và business RTO/SLO.

Đừng chọn một node pool duy nhất rẻ nhất rồi hy sinh khả năng phục hồi. Với P0/critical services, có thể giữ min node count >0 và phân phối workload theo zone, bù lại tối ưu hóa ở **batch/cron workloads** trước.

### 15.3. Tối ưu node pool theo workload class

| Pool | Ví dụ workloads | Chiến lược |
| --- | --- | --- |
| **System-critical** | CNI, observability gateways, ingress controllers | Min capacity ổn định, nodes chuẩn, tránh spot interruption. |
| **API production** | `orders-api`, payment adapter | Multi-zone, PDB, HPA và node scaling có headroom. |
| **Batch/queue** | ETL, image processing, consumers retryable | Spot/Pay-as-you-go, taints/tolerations và queue checkpointing. |
| **Memory-heavy** | JVM analytics, cache-adjacent processing | Memory-optimized family, tránh CPU-only decision. |
| **GPU/AI** | Batch inference/training | GPU sharing/multiple GPUs theo tương thích, workload isolation, đo GPU memory/utilization. |

Không giả định spot nodes phù hợp cho một **single-replica stateful database**: Spot ECS có thể bị thu hồi, cần PDB, checkpointing và idempotency. Spot giảm chi phí nhưng cũng làm tăng khả năng gián đoạn và không được Savings Plans/RI cover.

## 16. Mô hình giá: tiết kiệm thật hay chỉ thay cách nhìn hóa đơn?

### 16.1. Các hình thức mua chính

| Billing/purchase | Phù hợp | Rủi ro tài chính |
| --- | --- | --- |
| **Pay-as-you-go** | Tải không chắc chắn, thử nghiệm, thời gian chạy ngắn | Giá đơn vị có thể cao; nếu chạy 24/7 không tối ưu. |
| **Subscription** | Baseline ổn định theo kỳ và cấu hình có kế hoạch | Cam kết trước, đổi spec/refund/renewal có điều kiện; idle vẫn trả. |
| **ECS Savings Plan** | Workload ECS/ECI pay-as-you-go ổn định về spend nhưng muốn linh hoạt type/family | **Hourly commitment** dù usage thấp; không bảo đảm capacity, không cover spot. |
| **Reserved Instance (RI)** | Công suất ổn định hoặc cần zonal inventory reservation | Coverage theo matching region/family/type rules, term commitment; không cover spot. |
| **Spot/Preemptible** | Batch có thể bị thu hồi/retry, burst tolerant | Giá động, capacity interruption, workload cần checkpoint/dedupe. |
| **ECI/virtual nodes** | Burst Pods, không duy trì ECS idle nodes | Giá và billable dimensions riêng; không mặc định rẻ hơn ECS. |

Theo Alibaba Cloud, **Savings Plans** áp cho eligible **ECS/ECI pay-as-you-go** (không gồm Spot) và có cam kết sử dụng theo giờ kỳ 1 hoặc 3 năm. **Savings Plan không phải capacity reservation**; muốn đảm bảo stock cần xem **zonal RI/capacity reservation** và tài liệu sản phẩm. [ECS Savings Plans](https://www.alibabacloud.com/help/en/ecs/savings-plans), [RI FAQ](https://www.alibabacloud.com/help/en/ecs/cost-optimization-faqs).

Ưu tiên khấu trừ được tài liệu ECS nêu: **Reserved Instances và SCU**, rồi **ECS compute Savings Plans**, **General-purpose Savings Plans**, sau đó coupon theo điều kiện. Không tính hai lần cùng một khoản chi phí được hai discount cùng cover. [Savings Plan Deduction Rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules).

### 16.2. Ví dụ sao Cost Analysis có thể không giảm sau scale-in

Giả sử doanh nghiệp cam kết Savings Plan **120 USD/giờ** trên usage đủ điều kiện. Trước khi rightsizing, usage tương ứng 150 USD/giờ; sau giảm ECS còn 95 USD/giờ theo discounted rate:

```text
Trước: Eligible spend 150 USD/h; commitment 120 USD/h
Sau:   Eligible spend  95 USD/h; commitment 120 USD/h

Phần commitment vẫn phải trả theo điều khoản.
Khoảng 25 USD/h commitment có nguy cơ không được dùng hết
  nếu không có eligible workload khác hấp thụ.
```

Đây là **minh họa đơn giản hóa**, không phải cách tính trên hóa đơn cụ thể: mỗi Savings Plan có kiểu commitment, coverage, discounted rate và deduction rules riêng. Bài toán rightsizing khi đã có commitment là **tối ưu toàn account/organization**: có thể chuyển mức cover sang các workload pay-as-you-go khác, hoặc cân nhắc thời điểm SP renewal trước khi thay nhiều resources.

### 16.3. Spot là tiết kiệm có điều kiện

Spot ECS dùng spare capacity và có thể bị thu hồi; phù hợp **batch restartable, stateless jobs, CI runners tạm, MQ consumers idempotent**. Đối với node pool spot:

- Tách pool với node labels/taints, lên kế hoạch fallback sang pay-as-you-go khi spot hết hàng.
- Bảo đảm workload có retry/checkpoint, PodDisruptionBudget và exit grace phù hợp; spot vẫn có **involuntary interruptions** mà PDB không chặn hoàn toàn.
- Đo **completion cost** chứ không chỉ cost/hour: job rẻ nhưng retry quá nhiều có thể đắt hơn.
- Duy trì baseline API critical trên on-demand/subscription nếu business yêu cầu.

Chi phí spot không cover bởi Savings Plans/RI, có thể vẫn chịu phí disks/network/image tùy billing. [ECS Spot Instances](https://www.alibabacloud.com/help/en/ecs/spot-instance).

## 17. Tính toán tiết kiệm và chứng minh hiệu quả

### 17.1. Đừng tính savings từ giá niêm yết

Một estimate đáng tin phải dùng **chính loại charge hiện tại**:

```text
Baseline net monthly cost
  = Compute + DB/OSS/storage + network + logging/monitoring
    + commitments/discount effects + support/add-ons

Expected new net monthly cost
  = New compute + possibly changed storage/network/monitoring
    + unused commitments + change/migration overhead

Gross saving = Baseline comparable cost - New comparable cost
Net saving   = Gross saving - amortized migration effort/cost

Cost per 1,000 successful orders
  = Monthly service cost / Monthly successful orders × 1,000
```

Các phép tính phải chuẩn hóa **cùng số ngày, cùng region/currency và cùng workload**. Khi dùng dữ liệu tháng khác nhau, tính cả seasonality, campaign, FX/credit/tax changes và tăng trưởng order volume. Nếu tối ưu làm hỏng request, mẫu số **successful orders** có thể giảm khiến unit cost tăng.

### 17.2. Ví dụ ba hạng mục

Giả sử số USD/tháng dưới đây là **giá giả định**, không phải báo giá Alibaba Cloud:

| Tài nguyên | Cost trước | Mục tiêu | Cost sau | Saving danh nghĩa |
| --- | ---: | --- | ---: | ---: |
| ECS workers cho batch | 900 USD | Chọn type nhỏ hơn và schedule | 540 USD | 360 USD |
| RDS MySQL | 1.200 USD | 8→4 vCPU, RAM đủ, IOPS pass | 900 USD | 300 USD |
| ACK worker nodes | 2.400 USD | Node type + requests + giảm số nodes | 1.680 USD | 720 USD |
| **Tổng ba nhóm** | **4.500 USD** | | **3.120 USD** | **1.380 USD** |

Gross saving = `1.380/4.500 ≈ 30,7%` của **ba dòng chi phí**. Nếu migration phát sinh 300 USD một lần, phân bổ 6 tháng thì `50 USD/tháng`; net saving tháng trong kỳ đo ≈ **1.330 USD**. Nhưng nếu các nodes ECS/ACK đều đang nằm trong Savings Plan commitment chưa dùng hết, **cash saving thực tế có thể thấp hơn**. Nếu storage/bandwidth/ALB/OSS/MQ giữ nguyên, không được quảng cáo “toàn bộ cloud giảm 30,7%” dựa trên bảng này.

### 17.3. Cost per successful business outcome

Giả sử chi phí service `orders-api` (gồm DB/ACK/ALB/OSS/MQ liên quan) là 6.000 USD/tháng, có 1.200.000 đơn thành công:

```text
Before unit cost = 6,000 / 1,200,000 × 1,000 = 5 USD / 1,000 orders

After:
  Monthly service cost = 5,200 USD
  Successful orders    = 1,200,000
  Unit cost            ≈ 4,33 USD / 1,000 orders

Nếu sau change số đơn thành công chỉ còn 900,000:
  Unit cost = 5,200 / 900,000 × 1,000 ≈ 5,78 USD / 1,000 orders
  → Chi phí/đơn thành công TĂNG, dù hóa đơn giảm.
```

Đây là lý do **SLO và business correctness** phải nằm trong acceptance criteria của cost optimization.

### 17.4. Savings realized khác savings projected

Đo ít nhất ba trạng thái:

1. **Identified:** biết mức lãng phí tiềm năng, chưa làm gì.
2. **Implemented:** đã đổi instance type/node pool/database, metrics đạt; chưa đủ hóa đơn.
3. **Realized:** hóa đơn sau kỳ đối chiếu thể hiện savings ròng, discount/commitments được accounting ghi nhận.

Mỗi cơ hội cần **owner, baseline bill reference, prediction, change ID, SLO evidence, realized cost và trạng thái**. Không cộng nhiều đề xuất cho cùng một ECS instance để báo tiết kiệm gấp đôi.

## 18. Quy trình điều hành FinOps và cảnh báo chi phí

### 18.1. Chu kỳ vận hành

| Nhịp | Công việc | Người phụ trách |
| --- | --- | --- |
| Hằng ngày | Alert cost anomaly, lỗi autoscaling, critical resource saturation, untagged production resources | SRE/FinOps |
| Hằng tuần | Top 10 cost drivers, các nodes idle, ECS low usage, DB over-provisioned candidates | Platform/DBA/Cost owner |
| Hai tuần hoặc mỗi release | Test/canary rightsizing với rollback, ghi change evidence | Service team + SRE |
| Hằng tháng | Cost per outcome, realized savings, Savings Plan/RI coverage/utilization, budget variance | FinOps + Finance |
| Theo quý | Review SLO, growth, instance families, technology migration/DR, purchase commitments | Architecture board |

### 18.2. Dashboard tài chính và kỹ thuật đi cùng nhau

Mỗi cơ hội nên có **hai trục**:

- **Cost:** Alibaba Cloud Cost Analysis với dimensions account, service, region, instance ID, resource group, tag, billing item; ACK Cost Insights cho namespace/workload/pool.
- **Reliability:** ARMS/RDS/DAS/Prometheus với request QPS, p95/p99, 5xx, CPU/RAM/IOPS, HPA, Pending/OOMKilled, DB connection và queue lag.

Ví dụ khi cloud cost tăng 30% trong một ngày:

1. Kiểm tra là **actual billed usage, amortization, credit/discount change hay data lag**.
2. Xem resource tags/owner và change history.
3. Kiểm tra HPA/cluster autoscaler: traffic tăng thật hay requests/limits vừa sửa làm Pods tăng?
4. Kiểm tra RDS autoscaling đã mở specs nhưng chưa scale-in do threshold/cooldown.
5. Kiểm tra node pool cũ sau migration chưa release, RDS restore test hoặc EBS/OSS orphan.
6. Xác minh impact SLO trước khi dừng/giảm bất kỳ tài nguyên nào.

Không tự chạy automation xóa resource chỉ dựa vào một ngày không có CPU metrics: có thể là DR standby, compliance retention, database backup hoặc thiết bị phục vụ peak hiếm.

## 19. Một case study thực tế hóa: ba cơ hội nhưng chỉ hai cơ hội nên triển khai

### 19.1. Hiện trạng

Một hệ thống đơn hàng trên Alibaba Cloud có ba mục tiêu tối ưu:

| Đề xuất | Dữ liệu trước thay đổi | Rủi ro ẩn | Kết luận ban đầu |
| --- | --- | --- | --- |
| **A: ECS batch worker** | 8 vCPU/16 GiB, CPU p95 9%, peak 22%, RAM p99 4 GiB; chạy 2 giờ mỗi đêm | Job deadline và phí disk khi stop | **Đáng test:** schedule/power management hoặc chuyển type nhỏ. |
| **B: RDS MySQL** | 8 vCPU/32 GiB, CPU p95 18%, memory 29 GiB, SQL p99 80 ms, buffer pool lớn | Khi giảm RAM, cache miss và disk I/O tăng | **Khoan giảm:** test memory/IOPS, tối ưu SQL và index trước. |
| **C: ACK API pool** | 6 nodes, node CPU usage 20%, Pod CPU requests chiếm 72% allocatable, memory requests chiếm 63% | PDB, zone spread, HPA CPU target, CPU requests overprovisioned | **Đáng test:** sửa requests, giảm HPA max theo load và migrate pool. |

Các con số trên là **mô hình minh họa**, không phải kết quả benchmark có thật. Một quyết định tốt **không tối ưu tất cả resources cùng lúc**.

### 19.2. Kết quả thử nghiệm

**A – ECS batch:** nhóm chuyển một worker pay-as-you-go sang type có CPU/RAM thấp hơn, chạy đủ job volume và benchmark trên dữ liệu giả; job deadline đạt, CPU peak 68%, memory peak 55%, không lỗi. Nhóm có thể thử thêm **scheduled start/stop** nếu job không phải 24/7. Kiểm tra khoản phí hệ điều hành, EBS, EIP và Savings Plan không tự giảm theo giờ stop.

**B – RDS:** staging thay từ 8 vCPU/32 GiB xuống 4 vCPU/16 GiB. SQL p99 tăng từ 80 lên 210 ms, read IOPS tăng và API p99 tiến gần ngưỡng. Dù CPU vẫn dưới 60%, giảm RAM đã làm giảm hiệu quả buffer pool. Quyết định **rollback database** và mở ticket tối ưu query/index, không ghi nhận savings.

**C – ACK:** sau khi kiểm tra workload memory và HPA CPU behavior, nhóm giảm CPU requests của một số Pods nhưng không giảm memory requests quá mức; điều chỉnh autoscaling và thêm node mới loại phù hợp. Dùng PDB/topology constraints để drain từng node, đo Pod Pending và p99, dọn nodes cũ. **Cost Insights** cho thấy allocated idle cost giảm; cần xác minh hóa đơn ECS sau độ trễ trước khi ghi “realized”.

### 19.3. Bài học từ case study

- **Giảm size trên giấy** ≠ giảm invoice.
- **CPU thấp** không loại trừ **memory/I/O/database bottleneck**.
- **Requests cao** có thể khiến scheduler giữ nhiều nodes dù CPU thực thấp.
- **Thay node pool config** không tự thay những nodes cũ.
- **SLO sau change** là điều kiện cần để chấp nhận savings.
- **Chọn không triển khai** một rightsizing rủi ro cũng là kết quả chuyên môn có giá trị.

## 20. Playbook change management cho rightsizing

### 20.1. Một thay đổi tại một thời điểm

Để quy kết nguyên nhân chính xác, nên tránh đồng thời:

- Downgrade RDS, đổi node pool, giảm JVM heap và cập nhật framework trong một release.
- Scale API Pod requests và bật HPA/node autoscaling mới cùng lúc mà không có giai đoạn đo.
- Mua Savings Plan dài hạn dựa trên baseline trước khi biết target instance type.
- Tắt logs/APM nhằm giảm phí ngay trước khi benchmark, khiến mất khả năng quan sát.

Chia thành **waves**: quyền đo và tag → workload requests → ECS đơn lẻ → database canary → ACK pool migrate → purchase commitments. Mỗi wave có baseline, acceptance criteria, owner, rollback path.

### 20.2. Phiếu thay đổi mẫu

```yaml
change:
  id: CHG-2026-11-29-RS-ORDERS
  type: cost-rightsizing
  environment: staging
  service: orders-api
  region: ap-southeast-1
  resource: ack-nodepool-orders
  baseline:
    nodes: 6
    requestCpuToAllocatableRatio: 0.72
    p99ApiLatencyMs: 420
    monthlyEstimatedComputeUsd: 2400
  proposal:
    action: replace-node-pool-types-and-tune-pod-requests
    targetNodes: 4
    estimatedMonthlyComputeUsd: 1680
  preconditions:
    - baseline-and-peak-data-reviewed
    - target-instance-types-in-stock
    - backup-and-rollback-approved
    - PDB-and-topology-validated
    - cost-commitment-coverage-reviewed
  guardrails:
    api5xxRatioMax: 0.01
    p99ApiLatencyMsMax: 700
    pendingPodDurationSecondsMax: 120
    noOomKilled: true
  approvals: [service-owner, sre, finops]
  status: PROPOSED
```

Đây là **mẫu hồ sơ giả lập**, không phải schema API của ACK. Không đưa AccessKey, token, kubeconfig, DB password hoặc thông tin khách hàng vào change ticket. `targetNodes=4` chỉ được áp dụng khi load test và **N+1 headroom** xác nhận hợp lệ; đừng coi số node này là khuyến nghị mặc định.

### 20.3. Go / No-Go / Rollback matrix

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| **NO-GO trước change** | Chưa có metrics peak, chưa backup, không có capacity khi mất node, RDS restore chưa được xác minh | Không đổi production; xử lý blocker và lập lại review. |
| **GO canary** | Target type còn hàng, có SLO baseline, approval, rollback, on-call, test trong staging đạt | Đổi một replica/node trước; theo dõi. |
| **GO expand** | Canary đạt SLO/correctness, không có Pending/OOM, billing forecast hợp lý | Thực hiện từng batch, quan sát sau mỗi đợt. |
| **STOP/ROLLBACK** | p99/5xx vượt guardrail, lỗi DB auth/lock, pending Pods kéo dài, HPA thrash, MQ backlog tăng | Dừng mở rộng, khôi phục capacity/type/route theo runbook, báo incident. |
| **CLOSE implemented** | Hệ thống ổn qua cửa sổ tải, inventory/owner updated | Đợi cost data chính thức trước khi chốt realized savings. |
| **CLOSE realized** | Hóa đơn ròng sau discount/commitment giảm, unit cost không tăng và SLO vẫn đạt | Cập nhật FinOps scorecard và lesson learned. |

### 20.4. Ma trận trách nhiệm

| Hành động | Dev/Service | SRE/Platform | DBA | FinOps | Business Owner |
| --- | --- | --- | --- | --- | --- |
| Xác định SLO và traffic peak | **R** | C | C | I | **A** |
| ECS/ACK capacity benchmark | R | **A/R** | C | C | I |
| RDS/PolarDB changes | C | R | **A/R** | C | I |
| Phân tích bill, discount, commitments | C | C | C | **A/R** | I |
| Go-live và rollback quyết định | R | **A/R** | C | C | I |
| Xác nhận savings và business outcome | R | R | C | **A** | C |

Ma trận chỉ minh họa cho nhóm học tập; mỗi hoạt động cần một người có **Accountable** cụ thể theo tổ chức thực. Giảm phí không có nghĩa giao quyền thay database production cho một FinOps role không có kỹ năng/approval DBA.

## 21. Bài thực hành có kết quả đo

Tất cả lab nên chạy trong **Alibaba Cloud account/namespace test được ủy quyền**. Không dừng ECS, giảm RDS, drain node hoặc mua Savings Plan trên production khi chưa có approval và kế hoạch rollback. Kiểm tra cost/quota trước khi tạo ECS/RDS/ACK; tạo snapshot và dọn tài nguyên lab sau khi xong.

### Bài A — Cost baseline và cost allocation

1. Trong **Expenses and Costs → Cost Analysis**, lọc 30 ngày gần nhất theo `service=orders-api`, account/region, ECS, RDS, ACK-related ECS/ALB/OSS.
2. Tạo bảng cost trước thay đổi theo billing item và các tags `team`, `environment`, `cost-center`. Ghi tag nào còn thiếu.
3. Với ACK nếu đã đủ điều kiện và bật Cost Insights, xem chi phí phân bổ theo namespace/node pool/Deployment.
4. Phân biệt **actual invoice** với **allocated cost model**, ước lượng shared costs và ghi data freshness.
5. Tạo baseline dashboard kèm **p95/p99, 5xx, QPS**, đừng chỉ chụp cost chart.

**Đầu ra:** bảng chi phí đã chuẩn hóa kỳ đo, owner và danh sách tối thiểu ba cơ hội có số liệu.

### Bài B — Phân tích một ECS instance trước khi resize

1. Chọn một ECS pay-as-you-go lab chạy Java worker; kiểm tra current instance type, CPU/RAM, disk/network specs, zone, billing.
2. Tạo profile normal và peak bằng tải test; ghi p95 CPU, max RAM, disk IOPS/p99 latency, time to finish batch.
3. So sánh hai target instance types theo vCPU/RAM/I/O/network/quota và price **tại console**; ghi lý do chọn.
4. Tạo backup/snapshot nếu dữ liệu lab cần giữ, drain/stop workload và đổi instance type trong maintenance window.
5. Restart đúng workflow ECS, test chức năng, latency và deadline; ghi nếu type mới làm batch chậm.
6. Nếu target không đạt, rollback qua thao tác đổi type đã được kiểm tra; phân biệt chi phí rollback với saving dự kiến.

**Đầu ra:** decision record PASS/FAIL với benchmark trước–sau, không chỉ chứng minh ECS đã dùng instance type mới.

### Bài C — RDS MySQL: CPU thấp nhưng buffer pool cao

1. Dựng database RDS test, tạo bộ dữ liệu đủ để phân biệt cache hit và cache miss; mô phỏng read-heavy traffic.
2. Lấy metrics CloudMonitor/DAS: CPU, memory, active/max connections, IOPS, slow SQL, p95/p99 query latency.
3. So sánh target instance có cùng edition nhưng CPU/RAM thấp hơn; ghi risk về buffer pool và IO.
4. Chạy **change configuration trên RDS test** trong change window và có backup; không dùng production data.
5. Sau change, chạy workload tương đương và so SQL p99, DB connections, API 5xx, disk latency.
6. Nếu p99 xấu đi dù CPU không chạm trần, xác định nguyên nhân có phải memory/I/O thay vì phản xạ tăng Pod count.

**Đầu ra:** quyết định tiếp tục/rollback, nguyên nhân kỹ thuật, savings ròng dự kiến và giới hạn không áp dụng.

### Bài D — ACK Pods requests và Cost Insights

1. Với một Deployment test có HPA, ghi `requests/limits`, actual CPU/memory, current replicas, node allocatable và số Pods Pending.
2. Cho một worker API có CPU requests cao hơn use trong test; quan sát scheduler và Cost Insights theo Pod/namespace.
3. Giảm CPU requests **theo profile tải đã đo**, kiểm tra HPA utilization target—nó có thể scale-out.
4. Giữ nguyên memory requests nếu chưa chứng minh đủ headroom; quan sát OOM/evictions/working set.
5. Đo node pool utilization, Pod count và giá trị allocated cost; **không** ghi tiết kiệm thật nếu nodes chưa giảm.
6. Ghi nguyên tắc khi nào VPA recommendation hoặc KEDA thích hợp hơn HPA CPU.

**Đầu ra:** biểu đồ before/after request-to-usage ratio, HPA decisions, node capacity và SLO.

### Bài E — Chuyển ACK node pool và thử drain

1. Chọn một ACK node pool test có tối thiểu 2+ nodes, hoặc sử dụng mô hình không phát sinh thay đổi thật nếu không có quota.
2. Kiểm tra DaemonSet overhead, `PDB`, taints, node selectors, topology spread và PV/local storage.
3. Edit pool sang instance type mới trong lab; xác minh **node cũ vẫn giữ instance type cũ**.
4. Scale out một node mới, kiểm tra Ready và khả năng schedule canary workload.
5. Drain một node cũ trong lab, xác minh Deployment Pods đã Ready ở nodes khác và service không vượt SLO.
6. Chỉ khi an toàn mới remove old node; ghi phí node overlap và dữ liệu local có thể bị xóa.
7. Đối chiếu ECS instance IDs cũ/mới và dữ liệu Cost Insights/Cost Analysis sau billing delay.

**Đầu ra:** node pool migration log có timestamps, rollout test và backout strategy.

### Bài F — Savings Plan, subscription và spot scenario

1. Dùng bảng giá/hoá đơn giả lập hoặc console estimate, lập baseline pay-as-you-go cho 24/7 và batch 4 giờ/ngày.
2. Tính ba kịch bản: thay size PAYG, dùng Savings Plan cho baseline, dùng Spot cho batch retryable.
3. So sánh **cash cost** có cả discount coverage và commitment chưa sử dụng; không tính savings hai lần.
4. Mô phỏng traffic giảm 40%: phương án nào không còn có lợi do hourly commitment?
5. Mô phỏng Spot instance bị thu hồi: job cần checkpoint/idempotency và fallback gì, completion cost thay đổi ra sao?
6. Viết quyết định tài chính kèm reliability guardrails và thời hạn review.

**Đầu ra:** bảng scenario và recommendation, nêu giả định thay vì đưa ra mức giá chắc chắn.

### Bài G — Dashboard và game day kiểm chứng savings

1. Lập alert cho p99 latency, 5xx, OOM, Pod Pending, node unschedulable, RDS connections, disk IOPS, MQ backlog.
2. Trong môi trường test, mô phỏng peak traffic và một node bị mất sau khi rightsizing.
3. Xác minh node scaler tạo đủ capacity trong thời gian SLO, HPA không thrash, RDS không hết connections.
4. Dừng test khi guardrail bị vi phạm; thực hiện rollback theo change record.
5. Sau cửa sổ quan sát, so **cost per successful order** trước/sau với cùng traffic giả lập.
6. Viết post-change review: saving projected, implemented, realized (nếu bill có đủ), risk/owner.

**Đầu ra:** kết quả Game Day PASS/FAIL có dữ liệu và hành động khắc phục, không chỉ ảnh chụp Pods Ready.

### Checklist nghiệm thu

- [ ] Có baseline bill, resource inventory, tags/owners và dữ liệu metrics đủ chu kỳ nghiệp vụ.
- [ ] Có SLO/guardrails về p95/p99, 5xx, business correctness, failure domain và RPO/RTO.
- [ ] Không giảm ECS chỉ theo average CPU; đã xét memory, IOPS, PPS, network, credits, JVM và instance family.
- [ ] Biết ECS PAYG/subscription resize khác nhau, cần stop/restart và có rủi ro rollback/stock.
- [ ] RDS/PolarDB candidates được đánh giá SQL, buffer pool, locks, connections, storage, edition/HA và billing.
- [ ] Không nhầm DAS autoscaling với tính năng mặc định có ở mọi RDS/PolarDB.
- [ ] ACK phân biệt capacity/allocatable/requests/limits/actual use, có per-node/pool analysis.
- [ ] Hiểu node pool edit thường chỉ áp cho **new nodes**; đã thử canary/drain/migrate/remove cũ.
- [ ] Có PDB/topology/node capacity và N+1 headroom được đo dưới kịch bản lỗi.
- [ ] HPA/VPA/KEDA/node autoscaling được cấu hình không xung đột, kiểm tra Pending/OOM/throttle.
- [ ] Savings Plan/RI/Spot được đánh giá theo eligibility, commitment, utilization và outage risk.
- [ ] Khoản “tiết kiệm” chỉ được tính realized khi xuất hiện trên hóa đơn đã đối soát.
- [ ] Có change approval, rollback, on-call, audit log và post-change review.
- [ ] Bài lab dùng tài nguyên được phép và đã dọn resources tạo thêm.

## 22. Câu hỏi tự kiểm tra

1. Rightsizing khác autoscaling và resource cleanup như thế nào?
2. Vì sao một ECS có CPU average 15% vẫn có thể không phù hợp để giảm instance type?
3. Khi chọn ECS instance nhỏ hơn, ngoài vCPU/RAM cần so sánh các giới hạn gì?
4. Vì sao thay instance type pay-as-you-go ECS thường đòi stop/start, và stop mode nào cần kiểm tra?
5. Subscription ECS có thể được downgrade lập tức và được hoàn tiền đầy đủ trong mọi trường hợp không?
6. Một RDS có CPU p95 12%, RAM used 90% và IOPS tăng khi peak. Đề xuất giảm vCPU/RAM ngay có đủ chứng cứ không?
7. Giảm buffer pool của RDS/PolarDB ảnh hưởng thế nào tới disk I/O và query p99?
8. Khi RDS change specification xong mà instance ID/endpoint vẫn giống, app có cần xử lý reconnect không?
9. Vì sao không nên giảm RDS từ HA Edition xuống Basic Edition mà chỉ nhìn chênh lệch giá?
10. DAS automatic performance scaling áp dụng cho mọi engine/edition/region theo một cấu hình chung hay không?
11. Khi một PolarDB cluster có nhiều read replicas, bước nào giúp biết replica nào thực sự đang nhận read traffic?
12. Tại sao một Pod CPU usage 100m nhưng CPU requests 2 cores có thể khiến autoscaler giữ thêm ECS nodes?
13. Node capacity 8 vCPU có đồng nghĩa có đủ 8 vCPU allocatable cho Pods không?
14. Nếu giảm CPU requests từ 1000m xuống 500m mà actual usage giữ 500m, HPA target CPU 65% phản ứng ra sao?
15. Vì sao edit instance type của node pool không làm hóa đơn các nodes hiện có tự giảm?
16. Tác động của `kubectl drain --delete-emptydir-data` là gì? Vì sao phải kiểm tra data trước?
17. Một PDB minAvailable bằng số replicas có thể làm node pool scale-in thất bại như thế nào?
18. Giảm nodes để đạt utilization 90% có thể làm SLO thất bại trong một zone/node outage ra sao?
19. Savings Plan có đảm bảo stock/capacity tại một zone không? Có áp cho Spot không?
20. Vì sao một team giảm 30% cấu hình ECS nhưng hóa đơn vẫn không giảm khi còn hourly commitment?
21. ACK Cost Insights allocation khác actual invoice ở đâu?
22. Những số liệu nào chứng minh tiết kiệm là **realized** chứ không chỉ **estimated**?
23. Nếu bill giảm nhưng số đơn xử lý thành công cũng giảm, nên đánh giá chỉ số unit economics nào?
24. Khi một node pool có nhiều Nodes CPU thấp nhưng Pods Pending, cần kiểm tra những giới hạn nào ngoài CPU?
25. Vì sao tối ưu SQL/index đôi khi là bước nên làm trước khi giảm RDS specs?

## 23. Tài liệu tham khảo

Các tài liệu sau là nguồn chính thức Alibaba Cloud/Kubernetes và cần được kiểm tra lại theo **edition, region, trạng thái billing và phiên bản sản phẩm** tại thời điểm áp dụng:

1. [Alibaba Cloud Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — bảng chi phí, dimensions, độ trễ cập nhật và forecast.
2. [Alibaba Cloud Expenses and Costs — Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — kích hoạt tags cho cost analysis và allocation.
3. [Alibaba Cloud Resource Management — Use Tags to Allocate Costs](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) — resource owner và thời gian phản ánh tags.
4. [Alibaba Cloud ECS — Instance Configuration Changes](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes) — giới hạn thay đổi vCPU/RAM và runtime impact.
5. [Alibaba Cloud ECS — Change PAYG Instance Type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance) — stop/start, Standard Mode và điều kiện.
6. [Alibaba Cloud ECS — Change Subscription Instance Type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances) — upgrade/downgrade, restart, pricing và refund.
7. [Alibaba Cloud ECS — Restart an Instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — tác động restart và cấu hình hiệu lực.
8. [Alibaba Cloud ECS — ECS Limits and Quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — quota theo family/region/billing method.
9. [Alibaba Cloud RDS MySQL — Change Configurations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — type, storage, switchover và endpoint.
10. [Alibaba Cloud RDS — How to Scale](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance) — manual vs automatic scaling.
11. [Alibaba Cloud DAS — Automatic Performance Scaling](https://www.alibabacloud.com/help/en/das/user-guide/automatic-performance-scaling) — engine/edition eligibility, scale-in/out.
12. [Alibaba Cloud PolarDB — Auto Scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) — version limitation và scale-down.
13. [Alibaba Cloud PolarDB — DAS Auto Scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-the-auto-scaling-feature-of-das) — node behavior/scale-in constraints.
14. [Alibaba Cloud PolarDB — Change Configuration Pricing](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/change-configuration) — billing khi thay specs/nodes.
15. [Alibaba Cloud ACK — Cluster Cost Optimization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-cost-optimization-recommendations) — scaling, workload placement và cost hygiene.
16. [Alibaba Cloud ACK — Enable Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-cost-insights) — điều kiện bật và cost allocation.
17. [Alibaba Cloud ACK — Cost Insights Dashboards](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis) — namespace/node pool/workload estimates.
18. [Alibaba Cloud ACK — Cost Estimation Models](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cost-allocation-model-overview) — CPU/memory request allocation.
19. [Alibaba Cloud ACK — Manage Node Pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) — type edits áp trên new nodes.
20. [Alibaba Cloud ACK — Change Worker Node Instance Type](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-the-configurations-of-a-worker-node) — drain/stop/start và migrate workers.
21. [Alibaba Cloud ACK — Manual Node Pool Scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) — scale-in, release và local disk risk.
22. [Alibaba Cloud ACK — Auto Scaling Overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — workload vs node scaling options.
23. [Alibaba Cloud ACK — Node Auto Scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling) — allocatable, unschedulable Pods và scaling blockers.
24. [Alibaba Cloud ECS — Savings Plans](https://www.alibabacloud.com/help/en/ecs/savings-plans) — hourly commitment, eligibility và capacity.
25. [Alibaba Cloud ECS — Cost Optimization FAQ](https://www.alibabacloud.com/help/en/ecs/cost-optimization-faqs) — Reserved Instances, Savings Plans, coverage và discount.
26. [Alibaba Cloud ECS — Spot Instance Billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) — interruption, price và billing limitations.
27. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits, CPU throttling và memory behavior.
28. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — CPU utilization/requests và stabilization.
29. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — drain, PDB, voluntary/involuntary disruptions.
