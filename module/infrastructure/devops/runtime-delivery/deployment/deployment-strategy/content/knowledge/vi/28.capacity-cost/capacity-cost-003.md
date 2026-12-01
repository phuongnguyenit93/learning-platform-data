# Dự trù CPU, bộ nhớ, kết nối, IP và hạn mức tài nguyên nền tảng

## 1. Vì sao phải dự trù tài nguyên trước khi triển khai?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Mỗi chiến lược triển khai tạo ra một hình dạng tải và mức sử dụng tài nguyên khác nhau. Nếu chỉ tính capacity cho trạng thái chạy bình thường, hệ thống có thể thiếu CPU, memory, connection, IP hoặc quota đúng lúc rollout cần thêm tài nguyên nhất.

Ví dụ, một service chạy ổn định với 8 replica. Khi Rolling Update có maxSurge bằng 25%, scheduler cần chỗ cho 2 Pod bổ sung trong giai đoạn chuyển tiếp. Nếu cluster đã gần hết CPU request, Pod mới có thể Pending dù CPU usage trung bình đang thấp. Nếu Canary tạo thêm một nhóm instance, số connection pool tới database có thể tăng. Nếu Blue-Green dựng toàn bộ pool mới trước khi chuyển traffic, quota VM, subnet IP, load balancer target hoặc disk có thể bị vượt.

Capacity planning vì vậy phải tính cả tải bình thường, peak, tác vụ nền, rollout surge, rollback window, failure scenario và phần dự phòng. Một thiết kế tốt không chỉ trả lời “service cần bao nhiêu CPU?” mà còn phải trả lời “có đủ chỗ để triển khai, chuyển traffic và quay lại trạng thái an toàn không?”.

Sau bài học, bạn có thể:

- Thu thập baseline và xác định workload peak.
- Ước lượng CPU, memory và network theo tải thực tế.
- Tính tổng connection budget cho application, worker, database và proxy.
- Dự trù Pod IP, node IP, subnet, load balancer và ephemeral port.
- Hiểu Kubernetes requests, limits, allocatable và quota.
- Tính tài nguyên tăng thêm cho Recreate, Rolling Update, Blue-Green và Canary.
- Kiểm tra quota cloud theo region, account/project và loại tài nguyên.
- Xác định headroom, autoscaling threshold và điều kiện capacity gate.
- Ước lượng chi phí và thực hành một bài tính capacity cho release.

## 2. Capacity planning là gì?

Capacity planning là quá trình xác định tài nguyên cần thiết để phục vụ workload ở mức hiệu năng và độ sẵn sàng đã cam kết, trong cả trạng thái bình thường và các tình huống chuyển đổi.

Cần phân biệt ba khái niệm:

- **Demand:** nhu cầu workload cần dùng, ví dụ CPU cores, RAM, throughput, số connection hoặc địa chỉ IP.
- **Capacity:** lượng tài nguyên có thể cung cấp trong một phạm vi cụ thể, sau khi trừ overhead và các phần đã dành cho workload khác.
- **Headroom:** phần capacity còn trống để hấp thụ peak, rollout, failover hoặc tăng trưởng.

Không lấy tổng tài nguyên ghi trên dashboard cloud làm capacity khả dụng. Một node có 16 vCPU nhưng một phần dành cho OS, kubelet, system daemon và workload khác. Một subnet có nhiều địa chỉ về mặt lý thuyết nhưng có thể đã được cấp cho VM, Pod, load balancer hoặc dịch vụ khác.

### 2.1. Các phạm vi cần tính

| Phạm vi | Ví dụ tài nguyên |
| --- | --- |
| Application | CPU, memory, process/thread, file descriptor |
| Container/Pod | Requests, limits, ephemeral storage, Pod IP |
| Node/VM | vCPU, RAM, disk, NIC, conntrack |
| Cluster | Node capacity, Pod density, IP pool, scheduler capacity |
| Network | Bandwidth, packets per second, NAT, ephemeral ports |
| Data services | DB connections, IOPS, storage, replication |
| Cloud account/project | vCPU quota, VM count, IP quota, LB, disk quota |
| Region/zone | Subnet IP, zonal quota, placement capacity |
| Release | Surge replicas, duplicate environment, rollback capacity |

### 2.2. Capacity phải gắn với SLO

Tài nguyên không phải mục tiêu độc lập. Hãy bắt đầu từ yêu cầu phục vụ: request rate, latency, error rate, concurrency, batch completion time, availability và RTO. Sau đó dùng load test và production telemetry để xác định tài nguyên cần thiết.

Một service có thể tăng CPU mà vẫn không cải thiện latency nếu bottleneck nằm ở database connection pool hoặc external provider. Ngược lại, tăng replica có thể làm database quá tải vì mỗi replica mở thêm connection.

## 3. Thu thập baseline và xác định workload

Trước khi tính, cần biết hệ thống hiện đang chạy ra sao.

### 3.1. Dữ liệu cần thu thập

| Dữ liệu | Nguồn | Dùng để |
| --- | --- | --- |
| Request rate/throughput | Metrics, load balancer | Xác định tải trung bình và peak |
| p50/p95/p99 latency | APM, histogram | Xác định hiệu năng và saturation |
| CPU usage/throttling | Container/node metrics | Ước lượng CPU demand |
| Memory working set/RSS | Container/OS metrics | Ước lượng RAM thực tế |
| Replica/instance count | Orchestrator/cloud inventory | Tính capacity hiện tại |
| Connection count/pool usage | App, DB, proxy | Tính connection budget |
| Network bytes/packets | NIC, LB, flow metrics | Tính bandwidth và packet rate |
| IP usage | IPAM, subnet, CNI, cloud inventory | Dự trù địa chỉ còn trống |
| Queue depth/oldest age | Broker metrics | Tính worker capacity và backlog |
| Build/deploy duration | Pipeline, release events | Tính thời gian overlap |
| Quota usage | Cloud quota API/console | Xác minh giới hạn nền tảng |

### 3.2. Đo peak thay vì chỉ dùng trung bình

Trung bình ngày có thể che peak theo giờ, ngày trong tuần, campaign hoặc batch. Dùng các cửa sổ phù hợp với workload: 1 phút cho spike ngắn, 5 phút cho sustained load, 1 giờ cho peak theo giờ và chu kỳ dài hơn cho batch.

Phân biệt:
- Peak thường xuyên có thể dự đoán.
- Burst ngắn có thể hấp thụ bằng headroom hoặc queue.
- Growth theo tháng/quý cần forecast.
- Traffic bất thường do retry storm hoặc bot không nên mặc định coi là demand hợp lệ.

### 3.3. Chia workload theo loại

API request/response, worker, stream consumer, scheduled job và database có đặc tính khác nhau. Không cộng CPU trung bình của tất cả thành một con số rồi chia đều replica. Xác định workload nào scale độc lập, workload nào chia sẻ dependency và workload nào có thể chạy đồng thời trong rollout.

### 3.4. Dùng load test để tìm điểm bão hòa

Tăng tải theo từng bước và quan sát throughput, latency, error, CPU, memory, connection, queue lag và dependency. Điểm capacity không phải lúc CPU chạm 100%; đó là nơi SLO bắt đầu suy giảm hoặc tài nguyên quan trọng không còn headroom.

Ghi rõ cấu hình test, dữ liệu, concurrency, request mix, cache warm/cold, số replica và giới hạn dependency. Test không đại diện workload thật có thể dẫn tới sizing sai.

## 4. Phương pháp ước lượng tổng thể

Có thể đi theo trình tự:

1. Xác định peak request rate và concurrency mục tiêu.
2. Chọn SLO cho latency, error và availability.
3. Đo CPU và memory trên một replica ở nhiều mức tải.
4. Tính số replica cần cho peak và mức dự phòng.
5. Tính tổng connection, network, IP và storage.
6. Tính tài nguyên tạm thời cho từng rollout strategy.
7. Trừ overhead và tài nguyên đã được workload khác sử dụng.
8. Kiểm tra quota account/project/region và capacity thực tế của zone.
9. Ước lượng chi phí theo thời gian chạy và thời gian overlap.
10. Xác nhận bằng load test, staging rehearsal và telemetry production.

Không dùng một hệ số dự phòng cố định cho mọi loại tài nguyên. CPU, memory, IP và DB connections có bottleneck khác nhau. Một subnet có thể cạn IP trong khi CPU còn 60%; DB connection có thể hết dù memory node còn nhiều.

## 5. Dự trù CPU

CPU demand phụ thuộc request mix, thuật toán, serialization, encryption, compression, garbage collection, background jobs và mức concurrency.

### 5.1. Ước lượng từ benchmark

Đo CPU seconds tiêu thụ cho một request hoặc một đơn vị công việc. Nếu service tiêu thụ trung bình 4 millicore-seconds cho một request (tương đương 0,004 CPU-second) và peak là 2.000 request/giây, CPU demand xấp xỉ:

\[
2.000 \times 0,004 = 8\ \text{CPU cores}
\]

Đây là mức demand ước lượng ở tải đã benchmark. Cần cộng workload nền, sidecar, runtime overhead và headroom; đồng thời kiểm tra latency có đạt khi dùng số core đó hay không.

### 5.2. Tính replica

Nếu một replica được benchmark an toàn ở 1,5 core cho request mix mục tiêu và tổng demand là 8 core, số replica theo CPU là:

\[
N = \left\lceil \frac{8}{1,5} \right\rceil = 6
\]

Nếu muốn giữ 25% headroom cho peak hoặc rollout, có thể tính capacity mục tiêu:

\[
C_{target} = \frac{C_{demand}}{1-h}
\]

Với headroom h = 25%, capacity mục tiêu là 8 / 0,75 = 10,67 core. Số replica khi đó là ceil(10,67 / 1,5) = 8. Đây là cách tính minh họa; phải kiểm chứng bằng load test và quy tắc availability của service.

### 5.3. CPU request và CPU limit

Trong Kubernetes:
- CPU request ảnh hưởng scheduler khi đặt Pod lên node.
- CPU limit giới hạn thời gian CPU mà container có thể sử dụng theo quota.
- CPU usage là mức thực tế tiêu thụ.
- CPU throttling cho biết container bị giới hạn CPU đến mức nào.

Request quá thấp có thể khiến scheduler nhồi nhiều Pod lên node, gây tranh chấp. Limit quá thấp có thể làm throttling và tăng latency. Không nên đặt request bằng mức usage trung bình thấp nhất; hãy dựa trên tải mục tiêu, peak và kết quả benchmark.

### 5.4. CPU cho tác vụ nền

Tính thêm cron, batch, log processing, backup agent, security scanner và deployment hook. Những workload này có thể chạy trùng thời điểm rollout. Nếu chúng chia sẻ node hoặc database với API, cần giới hạn concurrency hoặc schedule lệch giờ.

## 6. Dự trù bộ nhớ

Memory demand gồm heap, stack, native memory, cache, buffer, runtime, shared library, sidecar và page cache. Memory peak có thể xuất hiện trong startup, cache warmup, batch hoặc garbage collection.

### 6.1. Đo working set và peak

Theo dõi RSS/working set và memory limit usage theo thời gian. Phân biệt memory thực sự cần cho process với page cache có thể reclaim. Với JVM, Node.js hoặc runtime managed, heap không phải toàn bộ memory; native buffer, thread stack và metaspace cũng cần tính.

### 6.2. Tính memory cho replica

Nếu một replica có working set ổn định 650 MiB, startup peak 850 MiB và cần thêm khoảng 15% buffer, request/limit phải được chọn theo hành vi đã kiểm thử. Không đặt limit sát mức trung bình vì startup hoặc cache warmup có thể gây OOMKilled.

Ví dụ minh họa: memory peak 850 MiB × 1,15 = 977,5 MiB. Có thể cân nhắc limit 1 GiB hoặc cao hơn tùy headroom, node size và test; con số cuối phải được xác nhận bằng load test, không làm tròn máy móc.

### 6.3. OOM và memory pressure

Theo dõi:
- Container OOMKilled và restart.
- Node memory pressure.
- Working set so với request/limit.
- Heap occupancy và GC pause.
- Cache eviction.
- Page fault và swap behavior nếu OS cho phép.
- Memory leak theo thời gian.

Một Pod có thể chạy tốt trong 10 phút nhưng tăng memory liên tục sau vài giờ. Vì vậy cần test soak và quan sát đủ dài.

### 6.4. Memory khi rollout

Rolling Update, Canary và Blue-Green có thể chạy đồng thời old/new process. Tính tổng memory theo replica đang tồn tại ở peak overlap. Đừng chỉ cộng số Pod mới; sidecar, init container peak và cache warmup cũng có thể làm tăng memory node.

## 7. Dự trù network, bandwidth và packet rate

Network capacity không chỉ là Mbps. Các giới hạn có thể nằm ở NIC bandwidth, packets per second, connection tracking, NAT, load balancer, firewall hoặc quota dịch vụ.

### 7.1. Ước lượng bandwidth

Nếu một request trung bình truyền 24 KiB dữ liệu vào/ra và peak là 1.000 request/giây, throughput payload gần đúng:

\[
24\ \text{KiB} \times 1.000 = 24.000\ \text{KiB/s} \approx 23,4\ \text{MiB/s}
\]

Cần tính riêng ingress và egress, overhead protocol, TLS, retry, replication, logging và traffic giữa service. Dùng metrics thực tế của NIC/LB để đối chiếu.

### 7.2. Packet rate và connection tracking

Nhiều request nhỏ hoặc kết nối ngắn có thể tạo packet rate cao dù bandwidth thấp. Theo dõi packet drops, conntrack table usage, NAT port allocation, retransmission và connection churn.

### 7.3. East-west traffic

Rolling Update hoặc Blue-Green có thể làm tăng traffic giữa các version, service, cache và database. Service mesh sidecar có thể thêm CPU, memory và network overhead. Tính cả traffic nội bộ và telemetry export.

### 7.4. Network policy và routing

Xác minh security group, firewall, route table, network policy, DNS và load balancer có đủ rule/target capacity. Một instance mới có thể boot thành công nhưng không phục vụ được vì chưa được phép truy cập database hoặc health checker.

## 8. Dự trù số lượng kết nối

Connection là tài nguyên có giới hạn ở nhiều lớp: application process, file descriptor, OS, NAT, load balancer, proxy, database và external provider.

### 8.1. Tính connection pool từ số replica

Nếu mỗi Pod mở pool tối đa 30 connection và service có 12 replica, application có thể mở:

\[
12 \times 30 = 360\ \text{connections}
\]

Nếu Rolling Update có thêm 3 Pod surge, peak có thể là:

\[
(12 + 3) \times 30 = 450\ \text{connections}
\]

Con số này chưa bao gồm worker, migration job, admin session, monitoring và các service khác dùng chung database.

### 8.2. Connection budget cho database

Tạo ngân sách:

\[
C_{available} = C_{max} - C_{reserved} - C_{other}
\]

Trong đó:
- Cmax là giới hạn database/proxy.
- Creserved là connection dành cho admin, failover, maintenance và hệ thống quan trọng.
- Cother là connection của workload khác.

Tổng connection tối đa của ứng dụng phải nằm trong ngân sách còn lại, có headroom. Đừng cấu hình mỗi replica một pool lớn mà không nhân với số replica tối đa khi autoscaling và rollout.

### 8.3. Connection pool không đồng nghĩa concurrency

Một pool 30 connection không có nghĩa service xử lý tối đa 30 request tổng cộng. Connection có thể được giữ ngắn, multiplex qua proxy hoặc dùng async I/O. Tuy nhiên, nếu query giữ connection lâu, concurrency cao sẽ làm pool chờ. Đo pool wait time, active/idle, timeout và query duration.

### 8.4. Connection storm

Khi scale-out hoặc rollout, nhiều Pod khởi động cùng lúc và mở pool đồng loạt. Điều này có thể tạo connection storm tới database. Dùng startup jitter, pool sizing hợp lý, connection proxy, giới hạn concurrency và rollout batch nhỏ để giảm spike.

### 8.5. Các lớp connection khác

Tính thêm:
- HTTP keep-alive và upstream pool.
- Redis/cache connection.
- Kafka/broker connection và consumer.
- gRPC channel/stream.
- WebSocket và long-lived sessions.
- External API concurrency/quota.
- File descriptor và socket limit trên OS.

## 9. Dự trù IP và subnet

IP có thể trở thành giới hạn trước CPU hoặc memory, đặc biệt khi mỗi Pod cần một địa chỉ IP riêng.

### 9.1. Các loại địa chỉ cần tính

| Loại IP | Nơi sử dụng | Ghi chú |
| --- | --- | --- |
| Node/VM private IP | Mỗi VM hoặc node | Tính cả node mới khi autoscale |
| Pod IP | Mỗi Pod trong CNI kiểu cấp IP riêng | Surge Pod làm tăng nhu cầu |
| Load balancer IP | Frontend/internal LB | Có thể có giới hạn và quota riêng |
| Public IP | NAT, bastion, gateway hoặc VM public | Có quota theo account/region |
| NAT/egress IP | Outbound traffic | Cần tính port và throughput |
| Private endpoint IP | Endpoint dịch vụ managed | Phụ thuộc thiết kế network |
| Reserved/managed IP | Hạ tầng nền tảng | Có thể bị giữ lại hoặc không dùng được |

### 9.2. Tính subnet headroom

Công thức tổng quát:

\[
IP_{needed} = IP_{nodes} + IP_{pods} + IP_{LB} + IP_{other} + IP_{headroom}
\]

Số IP khả dụng thực tế phụ thuộc provider, subnet mask, địa chỉ reserved, CNI mode, secondary range và cách dịch vụ cấp IP. Không dùng một quy tắc reserved IP chung cho mọi cloud; tra chính sách của provider và IPAM đang dùng.

### 9.3. Kubernetes Pod IP

Với CNI cấp một IP cho mỗi Pod, cần tính:
- Pod đang chạy.
- maxSurge của rollout.
- DaemonSet và system Pod.
- Job/CronJob có thể chạy trùng.
- Pod tăng thêm do HPA.
- Pod trên node mới khi cluster autoscaler scale out.
- IP dành cho node replacement hoặc failover.

Nếu CNI dùng overlay hoặc cấp IP theo node block, cách tính subnet sẽ khác. Kiểm tra mode thực tế thay vì giả định mọi Pod luôn lấy một địa chỉ từ subnet VM.

### 9.4. Ephemeral port và NAT

Nhiều outbound connection ngắn qua một NAT IP có thể cạn ephemeral port hoặc giới hạn mapping. Connection pool, keep-alive và NAT gateway scaling ảnh hưởng đến mức sử dụng. Theo dõi port allocation failure, NAT connection count, dropped packets và retry. Tăng số IP egress có thể giúp nhưng cần xét quota, allowlist đối tác và policy bảo mật.

## 10. Kubernetes requests, limits và allocatable

Để dự trù cluster, cần phân biệt capacity vật lý với allocatable và scheduler accounting.

### 10.1. Node capacity và allocatable

Node capacity là tổng tài nguyên node báo cáo. Allocatable là phần dành cho Pod sau khi trừ các phần reserve cho OS, kubelet và system component theo cấu hình node. Scheduler đặt Pod dựa trên resource requests và allocatable, không dựa đơn thuần vào CPU usage tức thời.

Ví dụ node có 8 vCPU và 32 GiB RAM, nhưng allocatable chỉ còn 7,5 CPU và 29 GiB sau reserve. Nếu DaemonSet và Pod khác đã request 5 CPU, chỉ còn khoảng 2,5 CPU request capacity cho Pod mới trên node đó.

### 10.2. Requests

Request là tài nguyên scheduler dùng để quyết định Pod có thể được đặt ở đâu. Tổng request của Pod đang được schedule trên node ảnh hưởng khả năng đặt Pod tiếp theo. Request không phải mức tiêu thụ thực tế và cũng không tự động bảo đảm ứng dụng sẽ đạt SLO.

### 10.3. Limits

CPU limit giới hạn CPU time; memory limit có thể dẫn tới OOM kill khi vượt. Limit quá thấp gây throttling hoặc restart; limit quá cao không tạo thêm capacity vật lý. Cần chọn limit dựa trên test và node density.

### 10.4. QoS class

Kubernetes phân loại Pod theo requests/limits thành Guaranteed, Burstable hoặc BestEffort. QoS ảnh hưởng hành vi eviction khi node thiếu tài nguyên. Không dùng BestEffort cho workload production quan trọng cần bảo đảm capacity.

### 10.5. Namespace quota và limit range

ResourceQuota có thể giới hạn tổng requests/limits, số Pod, PVC hoặc loại object trong namespace. LimitRange có thể áp default/min/max cho container. Một namespace còn CPU toàn cluster nhưng quota đã hết vẫn không tạo được Pod mới. Kiểm tra cả quota và scheduler capacity.

## 11. Tính capacity cho từng chiến lược triển khai

Tài nguyên triển khai phải tính theo peak overlap, không chỉ số replica steady-state.

### 11.1. Recreate

Recreate thường dừng workload cũ trước khi chạy workload mới. Peak compute có thể không cần hai nhóm chạy song song, nhưng cần capacity để tạo nhóm mới và thời gian downtime trong lúc boot/readiness.

Tính:
- Số VM/Pod mới cần tạo.
- CPU/memory startup peak.
- IP cần cho nhóm mới.
- Disk và quota instance.
- Thời gian phục hồi nếu image mới lỗi.
- Nơi giữ artifact và dữ liệu trong lúc thay máy.

Nếu yêu cầu không downtime, Recreate có thể không đáp ứng dù tiết kiệm tài nguyên overlap.

### 11.2. Rolling Update

Với desired replicas R và maxSurge S, số Pod tối đa trong giai đoạn rollout xấp xỉ:

\[
P_{peak} = R + S
\]

Nếu maxSurge là tỷ lệ p, số Pod surge được tính theo quy tắc làm tròn của Kubernetes; cần kiểm tra giá trị thực tế và trạng thái rollout. Tính requests, memory, Pod IP, connection pool và node capacity cho toàn bộ Pod peak.

maxUnavailable giảm số Pod cũ có thể unavailable, nhưng không làm biến mất nhu cầu tài nguyên cho Pod surge. Readiness, termination và scheduling có thể làm overlap kéo dài hơn dự kiến.

### 11.3. Blue-Green

Blue-Green cần hai pool có thể chạy đồng thời trước cutover. Nếu mỗi pool có R replica, peak compute có thể gần 2R replica, cộng job, sidecar và hạ tầng routing. Tính cả IP, load balancer target, disk, database connection và quota VM.

Nếu Green chỉ cần capacity nhỏ để smoke test rồi scale lên trước cutover, phải chứng minh có thể scale kịp và không tạo bottleneck khi traffic tăng. Blue cần giữ đủ capacity trong rollback window.

### 11.4. Canary

Canary thường tạo thêm một nhóm replica mới bên cạnh stable pool. Nếu Canary có C replica, peak Pod count gần R + C. Tuy nhiên, phần tài nguyên phụ thuộc workload: traffic 5% không có nghĩa chỉ cần 5% CPU nếu startup, cache warmup hoặc background job chạy trên mọi replica.

Tính riêng:
- Canary replica và sidecar.
- Connection pool tối đa của Canary.
- Cache warmup và replication traffic.
- Telemetry/analysis workload.
- Traffic weight và số request thực tế.
- Năng lực stable pool khi phải nhận lại 100% traffic.

### 11.5. So sánh nhanh

| Strategy | Compute overlap | IP/connection pressure | Chi phí tạm thời | Điểm nghẽn thường gặp |
| --- | --- | --- | --- | --- |
| Recreate | Thấp hơn nếu dừng old trước | Thấp hơn trong overlap, nhưng có thể cần cấp lại IP | Thấp hơn | Downtime, boot, readiness |
| Rolling Update | R + surge | Tăng theo Pod/VM surge | Vừa | Scheduler, quota, DB connection |
| Blue-Green | Gần hai pool | Có thể gần gấp đôi | Cao | VM quota, subnet, LB, DB capacity |
| Canary | Stable + nhóm Canary | Tăng theo Canary pool | Thấp đến vừa | Connection storm, shared dependency |

Các mức trên là xu hướng, không phải bảo đảm. Một Canary có thể dùng nhiều tài nguyên nếu cần duplicate data plane hoặc shadow traffic; một Blue-Green có thể tiết kiệm hơn nếu Green chỉ được scale theo bước.

## 12. Tính node capacity và cluster headroom

### 12.1. Capacity theo requests

Tính tổng requests của workload dự kiến, cộng rollout peak và system workload, sau đó so với tổng allocatable của node pool phù hợp. Không cộng capacity của node pool khác loại nếu workload không thể schedule lên đó do taint, affinity, architecture hoặc zone constraint.

### 12.2. Số node cần thiết

Nếu một node có allocatable 7,5 CPU và 29 GiB RAM, nhưng muốn giữ tối đa 70% allocatable cho requests để có chỗ cho burst và system variance, capacity planning có thể dùng 5,25 CPU và 20,3 GiB làm budget mục tiêu. Số node cần là giá trị lớn nhất theo CPU, memory, IP hoặc constraint khác.

\[
N_{nodes} = \max(N_{CPU}, N_{memory}, N_{IP}, N_{placement})
\]

Sau đó cộng node dự phòng theo availability requirement. Đây là mô hình planning; scheduler bin-packing, Pod anti-affinity và topology spread có thể khiến capacity thực tế cần cao hơn phép chia đơn giản.

### 12.3. Node failure và zone failure

Nếu cần chịu được mất một node, tính capacity còn lại sau khi loại node lớn nhất hoặc một node bất kỳ theo failure model. Nếu cần chịu được mất một zone, các zone còn lại phải có đủ capacity để nhận workload theo chính sách. Không coi node autoscaler sẽ luôn thêm được máy ngay lập tức: quota, subnet IP và provider capacity có thể chặn scale-out.

### 12.4. DaemonSet và system overhead

Mỗi node mới có thể chạy thêm DaemonSet như CNI, log agent, security agent, monitoring agent và storage plugin. Tính requests của chúng vào node pool. Một node mới không đóng góp toàn bộ CPU/RAM cho application.

## 13. Cloud quota và giới hạn nền tảng

Quota là giới hạn tài nguyên được provider áp dụng cho account/project, region, zone hoặc dịch vụ. Quota có thể khác với capacity vật lý đang còn trong region.

### 13.1. Nhóm quota cần kiểm tra

| Nhóm | Ví dụ giới hạn |
| --- | --- |
| Compute | Tổng vCPU theo family/region, số VM, dedicated host |
| Storage | Disk count, volume size, snapshot, IOPS/throughput |
| Network | VPC/subnet, private/public IP, NAT gateway, load balancer |
| Kubernetes/managed services | Cluster, node pool, node count, service/LB, Pod IP range |
| Database | Instance size, storage, connection, read replica |
| API/control plane | API rate, operation concurrency, resource count |
| Security | Certificate, secret, key, policy attachment |
| Observability | Log ingest, metric series, retention, trace volume |

### 13.2. Quota theo phạm vi

Một quota có thể áp theo region, zone, resource family hoặc project. Kiểm tra đúng scope của môi trường production và DR. Quota toàn account còn trống không bảo đảm quota của region hoặc family cụ thể còn đủ.

### 13.3. Quota và provider capacity là hai việc khác nhau

Quota cho phép account yêu cầu một lượng tài nguyên tối đa; provider capacity là khả năng cấp phát thực tế tại thời điểm yêu cầu. Đạt quota không đảm bảo VM type hoặc zone luôn có sẵn. Với workload quan trọng, cần xem xét nhiều instance type, zone, capacity reservation hoặc fallback plan phù hợp.

### 13.4. Yêu cầu tăng quota trước release

Nếu dự trù vượt quota, gửi yêu cầu tăng trước thời điểm release và chờ xác nhận. Không coi việc gửi ticket là quota đã được tăng. Ghi lại quota hiện tại, quota cần, phạm vi, owner và thời hạn cần hoàn tất.

### 13.5. API rate limit và control plane

Rollout lớn có thể tạo nhiều API call cùng lúc: create VM, attach disk, update load balancer, create target, attach policy hoặc sync resource. Rate limit control plane có thể làm rollout chậm hoặc timeout. Chia batch và giới hạn concurrency nếu nền tảng có throttling.

## 14. Storage và ephemeral disk

Dù trọng tâm bài là CPU, memory, connection và IP, storage có thể chặn rollout nếu image hoặc workload cần disk lớn.

Tính:
- OS/root disk cho mỗi VM.
- Ephemeral storage cho container writable layer, log và temporary file.
- Persistent volume/PVC và storage class quota.
- IOPS, throughput và latency.
- Snapshot/image build storage.
- Dung lượng log trong giai đoạn debug hoặc rollout.
- Capacity cho database migration, backup và cache warmup.

Rolling hoặc Blue-Green có thể tạm thời nhân đôi disk/volume. Nếu mỗi VM có disk 100 GiB và Blue-Green chạy hai pool 10 VM, nhu cầu disk gắn instance có thể gần 2 TiB, chưa tính snapshot và dữ liệu độc lập. Dữ liệu dùng chung hoặc volume attach riêng cần tính theo kiến trúc thực tế.

## 15. Autoscaling và headroom

Autoscaling giúp điều chỉnh capacity theo tải nhưng không thay thế capacity planning.

### 15.1. Horizontal scaling

HPA hoặc autoscaling group tăng số replica/VM theo metric. Xác định:
- Min/max replica.
- Scale-up rate và stabilization window.
- Startup/boot time.
- Warmup và readiness.
- Quota, subnet IP và node capacity.
- Ảnh hưởng tới DB connection và downstream.

Nếu autoscaler tăng replica nhanh hơn khả năng cấp IP hoặc DB connection, scale-out có thể làm sự cố nặng hơn.

### 15.2. Vertical scaling

Tăng CPU/memory cho instance hoặc Pod có thể giảm số replica cần thiết nhưng làm tăng chi phí, giảm khả năng placement và có thể cần restart. Xác định giới hạn của node flavor, VM family và application runtime.

### 15.3. Headroom theo failure mode

Headroom cần đủ cho tình huống đã chọn:
- Peak traffic.
- Một node/zone mất.
- Rolling surge.
- Blue-Green overlap.
- Canary pool và retry.
- Queue backlog catch-up.
- Scale-out delay.

Không cộng các tình huống loại trừ lẫn nhau một cách máy móc, nhưng cũng không bỏ qua trường hợp chúng có thể xảy ra đồng thời. Ghi rõ planning scenario và giả định.

### 15.4. Warm capacity và cold capacity

Warm capacity là tài nguyên đã chạy hoặc sẵn sàng nhận tải; cold capacity cần thời gian cấp phát, boot và warmup. Với RTO thấp, không thể chỉ dựa vào quota còn trống hoặc autoscaling từ zero. Đo thời gian cấp VM, boot, pull image, readiness và warm cache.

## 16. Ước lượng chi phí rollout

Chi phí release gồm steady-state và phần tăng tạm thời.

### 16.1. Thành phần chi phí

- Compute instance/node trong thời gian overlap.
- Memory/CPU overprovisioning và reserved capacity.
- Disk, snapshot và image storage.
- Load balancer, NAT, public IP và data transfer.
- Managed database connection/proxy hoặc read replica.
- Observability ingest trong rollout.
- License theo core/instance.
- Chi phí môi trường DR hoặc Blue-Green.
- Chi phí idle resource trong rollback window.

### 16.2. Công thức ước lượng đơn giản

\[
Cost_{release} = \sum_i (Rate_i \times Quantity_i \times Duration_i)
\]

Ví dụ, nếu Green cần 4 VM bổ sung trong 2 giờ, đơn giá mỗi VM là 0,20 đơn vị tiền/giờ, chi phí compute overlap là:

\[
4 \times 0,20 \times 2 = 1,60
\]

Cộng thêm disk, LB, network và các dịch vụ khác. Giá thực tế phụ thuộc provider, region, discount, commitment và billing granularity.

### 16.3. So sánh chi phí với rủi ro

Recreate có thể rẻ hơn nhưng tạo downtime. Blue-Green tốn tài nguyên hơn nhưng có thể chuyển traffic nhanh nếu pool cũ vẫn sẵn sàng. Canary thường tiết kiệm compute overlap nhưng cần telemetry, routing và automation tốt. Quyết định phải cân bằng chi phí với impact của downtime và failure.

## 17. Capacity gate trước khi release

Trước khi promote, tạo capacity gate cho từng tài nguyên quan trọng.

| Tài nguyên | Điều kiện trước release | Điều kiện trong rollout |
| --- | --- | --- |
| CPU requests | Có schedulable capacity cho peak replicas | Không có Pod Pending do CPU; throttling trong ngưỡng |
| Memory | Node còn memory headroom | Không OOM/restart hoặc node memory pressure |
| Connections | Tổng pool tối đa dưới DB/proxy budget | Active/waiting connections không vượt guardrail |
| IP | Subnet/CNI còn đủ IP cho peak Pod/VM | Không có IP allocation failure |
| Network | NIC/NAT/LB đủ throughput và port | Không có drops, NAT exhaustion hoặc packet loss |
| Quota | Quota đã đủ và đúng region/family | Create/attach/update API không bị quota/throttle |
| Storage | Disk/IOPS/volume quota đủ | Không có disk pressure hoặc latency bất thường |
| Cost | Chi phí overlap nằm trong budget | Có owner và điều kiện cleanup |

Nếu capacity metric thiếu hoặc stale, trạng thái phải là chưa đủ bằng chứng. Không xem “không thấy cảnh báo” là xác nhận còn capacity.

## 18. Ví dụ tính capacity cho một service

Giả sử orders-api có 10 replica production. Load test cho thấy mỗi replica chịu được 500 request/giây với CPU request 1 core và memory request 1,5 GiB trong SLO. Peak dự kiến là 4.000 request/giây. Rolling Update dùng maxSurge 30%. Mỗi Pod có DB pool tối đa 20 connection và cần một Pod IP.

### 18.1. Số replica steady-state

\[
N = \left\lceil \frac{4.000}{500} \right\rceil = 8
\]

Tuy nhiên, tổ chức muốn giữ 10 replica để có headroom và phân bố zone. Dùng 10 làm desired replicas.

### 18.2. Peak Pod trong Rolling Update

Surge 30% của 10 là 3 Pod. Peak xấp xỉ 13 Pod. CPU requests là 13 cores; memory requests là 19,5 GiB. Cần cộng sidecar/system overhead và kiểm tra node allocatable.

### 18.3. Connection budget

10 Pod steady-state có tối đa 200 DB connections. Trong surge 13 Pod, pool có thể đạt 260. Nếu database chỉ dành 220 connection cho service này, cấu hình pool hiện tại vượt budget 40 connection. Cần giảm pool, dùng proxy/multiplex, tăng budget có kiểm soát hoặc điều chỉnh rollout concurrency.

### 18.4. Pod IP

Nếu mỗi Pod cần một IP riêng, cần ít nhất 13 IP cho service ở peak, cộng Pod khác, job, HPA và headroom. Xác minh IPAM/CNI còn cấp được số lượng này trên các node/zone phù hợp.

### 18.5. Blue-Green

Nếu Blue có 10 Pod và Green tạo 10 Pod song song, peak có thể là 20 Pod, 20 CPU requests, 30 GiB memory requests và tối đa 400 DB connections nếu mỗi Pod mở pool 20. Database connection budget có thể là bottleneck trước CPU. Có thể giảm pool Green trong smoke phase rồi scale lên theo cutover plan, nhưng phải xác minh khi Green nhận full traffic.

Ví dụ cho thấy cùng một service nhưng chiến lược rollout làm thay đổi đáng kể nhu cầu tài nguyên tạm thời.

## 19. Bài thực hành: capacity review trước Canary và Blue-Green

Một hệ thống checkout chạy 12 replica. Load test cho thấy mỗi replica cần 1,2 CPU và 2 GiB memory ở tải mục tiêu. Mỗi replica mở tối đa 25 DB connections. Hệ thống cần:
- Canary thêm 3 replica.
- Blue-Green có thể chạy thêm 12 replica.
- DB dành tối đa 360 connection cho checkout.
- Subnet/CNI còn 40 Pod IP khả dụng.
- Node pool còn 10 CPU request capacity và 16 GiB memory request capacity sau khi trừ steady-state.
- Cloud quota còn đủ VM nhưng quota target group của load balancer đã hết phần capacity còn trống.

Hãy trả lời:

1. Tính CPU và memory requests steady-state cho 12 replica.
2. Tính peak CPU, memory và DB connections khi Canary thêm 3 replica.
3. Tính peak CPU, memory và DB connections khi Blue-Green thêm 12 replica.
4. Subnet/CNI có đủ IP cho mỗi kịch bản không, nếu chỉ tính Pod của checkout?
5. Node pool còn đủ request capacity cho Canary và Blue-Green không?
6. Quota nào đang chặn Blue-Green dù compute quota còn đủ?
7. Đề xuất cách triển khai và các điều kiện cần hoàn tất trước release.

### Hướng giải quyết tham khảo

Steady-state:
- CPU requests = 12 × 1,2 = 14,4 CPU.
- Memory requests = 12 × 2 = 24 GiB.
- DB connections tối đa = 12 × 25 = 300.

Canary với 15 replica:
- CPU = 18 CPU.
- Memory = 30 GiB.
- DB connections tối đa = 375.
- Pod IP tối thiểu = 15.

Node pool còn 10 CPU và 16 GiB request capacity, nên đủ cho phần Canary tăng thêm 3,6 CPU và 6 GiB nếu placement và headroom đáp ứng. DB budget 360 không đủ cho 375 connection; phải giảm pool hoặc điều chỉnh connection architecture trước khi rollout. Subnet còn 40 IP đủ cho riêng 15 Pod nhưng cần cộng workload khác và headroom.

Blue-Green với 24 replica:
- CPU = 28,8 CPU.
- Memory = 48 GiB.
- DB connections tối đa = 600.
- Pod IP tối thiểu = 24.

Pool Green bổ sung cần 14,4 CPU và 24 GiB, vượt phần capacity còn trống 10 CPU và 16 GiB. DB budget 360 cũng không đủ 600. Load balancer không còn target group quota trống để tạo pool Green. Cần tăng node/cluster capacity, điều chỉnh connection pool hoặc proxy, xác minh IP và yêu cầu tăng quota target group trước khi chọn phương án.

Không kết luận đủ capacity chỉ từ tổng CPU/RAM. Cần kiểm tra node placement, zone, autoscaler delay, CNI, LB, database và các workload chia sẻ. Nếu chưa giải quyết các blocker, có thể chọn Canary với pool nhỏ hơn sau khi connection budget đạt, hoặc chia release thành batch có kiểm soát.

## 20. Checklist và nguyên tắc vận hành

### Trước khi tính

- [ ] Có baseline peak và workload mix.
- [ ] Có load test ở mức tải mục tiêu.
- [ ] Đã xác định SLO, concurrency và growth forecast.
- [ ] Đã inventory workload chia sẻ dependency.

### CPU và memory

- [ ] Tính demand theo benchmark hoặc telemetry.
- [ ] Tách request, limit và usage.
- [ ] Tính startup/peak memory và OOM risk.
- [ ] Cộng sidecar, DaemonSet, worker và system overhead.
- [ ] Có headroom cho node/zone failure theo yêu cầu.

### Connections và network

- [ ] Tính tổng pool theo max replicas và surge.
- [ ] Cộng worker, job, admin và monitoring connections.
- [ ] Có DB/proxy budget và reserved connections.
- [ ] Theo dõi pool wait, timeout và connection storm.
- [ ] Tính bandwidth, packet rate, NAT, conntrack và ephemeral ports.

### IP và quota

- [ ] Tính node, Pod, LB, public/private và egress IP.
- [ ] Xác minh CNI/IPAM mode và subnet headroom.
- [ ] Kiểm tra quota đúng account/project, region và resource family.
- [ ] Kiểm tra VM, vCPU, disk, LB, NAT, IP và API rate limits.
- [ ] Có xác nhận tăng quota trước ngày release nếu cần.

### Rollout và cost

- [ ] Tính peak overlap theo Recreate/Rolling/Blue-Green/Canary.
- [ ] Tính storage/IOPS và observability overhead.
- [ ] Có capacity gate và telemetry freshness.
- [ ] Ước lượng chi phí overlap và rollback window.
- [ ] Có kế hoạch scale-out, rollback và cleanup.

### Nguyên tắc vận hành

Dự trù capacity dựa trên workload đo được và SLO, sau đó tính cả peak và phần tài nguyên tăng tạm thời khi rollout. CPU và memory chỉ là hai phần của bài toán; connection, IP, network, storage và quota có thể trở thành giới hạn trước chúng. Với Kubernetes, dùng allocatable và requests để đánh giá khả năng schedule; dùng usage, throttling, OOM và latency để đánh giá hành vi runtime.

Tính connection theo số replica tối đa, không chỉ số replica bình thường. Tính IP theo cách CNI và cloud cấp phát thực tế. Kiểm tra quota theo đúng region/family và phân biệt quota với provider capacity. Cuối cùng, chạy rehearsal để xác minh hệ thống thực sự cấp được tài nguyên, chuyển traffic và rollback trong thời gian yêu cầu.
