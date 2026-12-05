# Giới hạn tài nguyên theo instance và ngân sách chung của cụm

Một giới hạn được đặt trong một Pod chỉ kiểm soát một instance. Khi HPA tăng số replica, Deployment tạo Pod surge trong rollout, batch job chạy đồng thời hoặc nhiều zone cùng phục vụ traffic, tổng tài nguyên tiêu thụ có thể tăng nhiều lần. Mỗi instance có thể tuân thủ pool size, thread count và memory limit riêng nhưng toàn service vẫn làm cạn database connections, remote API quota, file descriptor, node capacity hoặc ngân sách memory của cluster.

Capacity planning vì vậy cần hai góc nhìn:

- **Per-instance budget:** giới hạn CPU, memory, thread, socket, connection, buffer và queue mà một process được phép sử dụng.
- **Fleet/cluster budget:** tổng giới hạn của tất cả instance, tính cả replica tối đa, rollout surge, terminating Pod, background job, tenant và phần capacity dự phòng cho failure.

Hai góc nhìn phải khớp nhau. Một connection pool 20 connection có thể an toàn khi chạy 3 Pod, nhưng tạo 240 connection khi HPA mở rộng lên 12 Pod. Một heap 2 GiB có thể vừa trong một container, nhưng 20 Pod cùng dùng mức đó có thể vượt capacity node hoặc cluster.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp người học lập ngân sách CPU và bộ nhớ, thread, file descriptor, socket, connection pool, buffer và queue theo instance lẫn toàn cụm. Người học cũng thiết kế admission control, quota dùng chung, rollout và autoscaling sao cho scale-out không làm quá tải dependency.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt per-instance, per-node, per-zone và fleet-wide budget.
- Tính số instance đỉnh từ HPA maxReplicas, rollout surge và terminating overlap.
- Cộng tổng resource demand từ pool/thread/queue/buffer của mọi replica.
- Phân biệt Kubernetes requests, limits, allocatable và mức sử dụng thực tế.
- Lập ngân sách heap, native memory, RSS và container memory.
- Tính tổng database/HTTP connections và remote concurrency.
- Giới hạn thread, file descriptor, socket và pending bytes.
- Dành reserve cho hệ thống, workload khác và tình huống failure.
- Chia global quota thành per-replica quota hoặc quota lease.
- Dùng distributed semaphore/admission control cho dependency dùng chung.
- Tính capacity khi mất node/zone hoặc khi rolling/blue-green deployment.
- Theo dõi budget theo thời gian và kiểm thử scale/failure scenario.

## 1. Vì sao giới hạn per-instance chưa đủ?

Giả sử mỗi Pod có:

- Database pool tối đa 15 connections.
- HTTP client tối đa 40 connections.
- 80 platform threads.
- Queue tối đa 200 tasks.
- Heap tối đa 1 GiB.

Nếu service có 4 Pod, tổng database pool có thể đạt 60 connections và tổng HTTP connections có thể đạt 160. Khi HPA tăng lên 12 Pod, các tổng số này lần lượt thành 180 và 480. Nếu rollout đồng thời thêm Pod mới trong lúc Pod cũ chưa kết thúc, tổng demand có thể còn cao hơn.

Một Pod không vượt giới hạn riêng của nó, nhưng dependency hoặc cluster vẫn có thể vượt giới hạn tổng. Đây là vấn đề **multiplication by replicas**.

### 1.1. Bốn tầng ngân sách

| Tầng | Phạm vi | Ví dụ |
|---|---|---|
| Instance | Một process/container | Xmx, worker pool, local connection pool |
| Node | Các Pod cùng node | CPU allocatable, memory, PID, ephemeral port |
| Zone/cluster | Nhiều node/zone | Tổng replica, storage/network capacity |
| Shared dependency | Tất cả caller tới một backend | Database max connections, API quota, broker throughput |

Một giới hạn ở tầng dưới không tự động tạo giới hạn ở tầng trên. Ví dụ, pool size 10 cho mỗi Pod không giới hạn toàn service ở 10 connections.

### 1.2. Resource demand không chỉ là usage hiện tại

Capacity plan phải tính theo **configured maximum** và **peak expected concurrency**, không chỉ nhìn usage tại thời điểm yên tĩnh.

Các con số cần phân biệt:

- Configured maximum: mức tối đa có thể được cấp phát.
- Observed peak: mức cao nhất đã đo trong cửa sổ quan sát.
- Expected peak: mức dự kiến khi traffic, replica và background work cùng tăng.
- Safe budget: mức được phép sử dụng sau khi trừ reserve.

Nếu chỉ cộng usage trung bình, hệ thống có thể thất bại khi HPA scale-out, rollout hoặc một node/zone bị mất.

## 2. Xác định số instance đỉnh

Tổng budget bắt đầu từ số process có thể tồn tại đồng thời.

### 2.1. HPA maxReplicas

HPA có thể scale từ số replica bình thường lên maxReplicas. Dùng maxReplicas để tính peak fleet capacity, không dùng replica count trung bình.

Ví dụ:

- Bình thường: 4 Pod.
- HPA minReplicas: 3.
- HPA maxReplicas: 12.

Capacity plan phải chịu được ít nhất 12 Pod hoạt động theo policy autoscaling.

### 2.2. Rolling update và maxSurge

Deployment rolling update có thể tạo thêm Pod mới trước khi xóa Pod cũ. maxSurge cho phép số Pod vượt desired replicas trong rollout.

Một ước lượng ban đầu:

\[
N_{\text{rollout}} = N_{\text{desired,max}} + N_{\text{maxSurge}}
\]

Nếu HPA maxReplicas là 12 và maxSurge là 25% (làm tròn theo quy tắc Kubernetes), số Pod mới/cũ có thể cùng tồn tại vượt 12 trong giai đoạn rollout.

### 2.3. Terminating overlap

Pod đang Terminating vẫn có thể giữ process, connection, buffer và memory trong grace period. Việc Pod đã bị xóa khỏi endpoint hoặc không còn Ready không có nghĩa resource được giải phóng ngay.

Vì vậy, khi lập ngân sách nghiêm ngặt, thêm phần terminating overlap dựa trên terminationGracePeriodSeconds, thời gian drain, shutdown hook và tốc độ rollout:

\[
N_{\text{peak}} \approx N_{\text{max}} + N_{\text{surge}} + N_{\text{terminating overlap}}
\]

Đây là mô hình bảo thủ để capacity planning, không phải công thức đảm bảo số Pod tối đa tuyệt đối của mọi controller. Đo lifecycle thực tế và chính sách rollout của cluster.

### 2.4. Blue-green và canary

Blue-green có thể giữ cả fleet cũ và fleet mới cùng hoạt động trước khi chuyển traffic. Khi đó peak process count có thể gần gấp đôi số replica bình thường, cộng thêm job hoặc sidecar.

Canary thường chỉ thêm một phần replica mới, nhưng vẫn cần tính connection pool, cache warm-up và background task của nhóm canary.

### 2.5. Batch job và scheduled work

CronJob, consumer worker và maintenance task có thể chạy song song với API Pod. Nếu nhiều job cùng mở database connection hoặc tạo file tạm, chúng phải nằm trong cùng budget của dependency và node.

Không chỉ tính Deployment. Lập danh sách tất cả workload có thể chạm cùng resource.

## 3. Công thức ngân sách fleet-wide

Với một resource có mức tiêu thụ tối đa \(r_i\) trên mỗi instance và số instance đỉnh \(N_{\text{peak}}\):

\[
R_{\text{fleet}} = N_{\text{peak}} \times r_i + R_{\text{fixed}} + R_{\text{background}}
\]

Trong đó:

- \(r_i\): budget per-instance.
- \(N_{\text{peak}}\): số instance đồng thời ở tình huống đỉnh.
- \(R_{\text{fixed}}\): resource của thành phần cố định như sidecar, controller hoặc gateway.
- \(R_{\text{background}}\): resource của batch job, migration và scheduled work.

Phải bảo đảm:

\[
R_{\text{fleet}} \le R_{\text{shared safe budget}}
\]

Nếu có nhiều loại workload, cộng từng loại theo mức peak có thể xảy ra đồng thời. Nếu peak không đồng thời do policy được bảo đảm, ghi rõ giả định và kiểm chứng bằng scheduler/coordination.

### 3.1. Reserve trước khi chia quota

Shared safe budget không nhất thiết bằng toàn bộ capacity backend/cluster:

\[
R_{\text{safe}} = R_{\text{hard capacity}} - R_{\text{reserved}} - R_{\text{other workloads}}
\]

Reserve có thể dành cho:

- Admin, monitoring và health operations.
- Migration, failover và recovery.
- Workload khác dùng chung dependency.
- Replica/zone failure.
- Burst và sai số ước lượng.

Không chia toàn bộ hard capacity cho ứng dụng chính rồi để mọi workload khác cạnh tranh phần còn lại.

### 3.2. Budget count và budget bytes

Một số resource đo bằng count: thread, connection, socket, file descriptor, task. Một số đo bằng bytes: heap, native memory, direct buffer, payload và temporary file.

Với resource count:

\[
C_{\text{fleet}} = \sum_{k=1}^{N_{\text{peak}}} C_k
\]

Với memory:

\[
M_{\text{fleet}} = \sum_{k=1}^{N_{\text{peak}}} M_{k,\text{peak}} + M_{\text{fixed}}
\]

Không dùng một phép tính count để thay cho byte budget. 100 message có thể là 100 KiB hoặc 10 GiB tùy payload.

## 4. Ngân sách CPU của instance và cluster

### 4.1. Requests và allocatable

Kubernetes scheduler đặt Pod dựa trên resource requests so với allocatable của node. Tổng request của Pod, init container theo quy tắc scheduler và Pod overhead ảnh hưởng khả năng placement.

Ở cluster level:

\[
CPU_{\text{requests,total}} = \sum_{\text{all scheduled Pods}} CPU_{\text{request}}
\]

Tổng requests phải phù hợp allocatable sau khi dành phần cho kube/system daemons và workload nền.

### 4.2. Limits và oversubscription

CPU limits có thể cộng vượt số core vật lý/allocatable vì CPU là tài nguyên chia sẻ theo thời gian. Điều đó không có nghĩa mọi container có thể dùng limit cùng lúc.

Nếu nhiều Pod cùng chạy CPU-bound, tổng demand vượt node capacity sẽ tạo contention/throttling và tail latency tăng. Capacity plan cần tính cả tổng request, tổng limit và mức đồng thời dự kiến.

### 4.3. Fleet CPU budget

Ví dụ mỗi Pod có CPU limit 1,5 CPU và số Pod đỉnh là 15:

\[
CPU_{\text{limit,fleet}} = 1.5 \times 15 = 22.5\ CPU
\]

Nếu service có 3 Pod batch bổ sung, peak limit budget tăng lên 27 CPU. Đây là tổng trần cấu hình, không phải mức CPU usage chắc chắn.

### 4.4. N-1 node capacity

Nếu workload phải duy trì khi mất một node, tính capacity còn lại:

\[
CPU_{\text{remaining}} = CPU_{\text{allocatable,total}} - CPU_{\text{lost node}}
\]

Đặt workload requests và safe CPU demand sao cho phần còn lại vẫn đủ cho replica cần thiết. Anti-affinity và topology spread có thể giúp phân tán Pod, nhưng không tự tạo thêm CPU.

### 4.5. Throttling ở nhiều tầng

Pod có thể bị giới hạn bởi container cgroup, Pod parent cgroup hoặc node/system cgroup. Tổng CPU request và limit theo replica cần được so với node placement và cgroup metrics, không chỉ cấu hình một container.

### 4.6. Placement theo node

Tổng CPU request của cả cluster có thể vừa allocatable nhưng Pod vẫn Pending nếu request không thể đặt vừa vào các node còn capacity. Kiểm tra từng node:

\[
CPU_{\text{requests,node}} =
\sum_{\text{Pods on node}} CPU_{\text{request}}
\]

Giá trị này phải nằm trong allocatable sau khi tính DaemonSet và phần system đã reserve. Tương tự với memory requests. Topology spread, anti-affinity, zone failure và kích thước Pod ảnh hưởng khả năng bin-pack; không chỉ nhìn tổng CPU/memory của toàn cluster.

## 5. Ngân sách memory: heap, native và container RSS

Một JVM process có nhiều vùng memory:

- Java heap.
- Metaspace và class metadata.
- Code cache/JIT.
- Thread stacks.
- Direct buffers.
- JNI/native allocations.
- Memory-mapped files.
- TLS/network buffers và native libraries.
- Memory accounting khác trong cgroup như page cache tùy workload.

Xmx chỉ giới hạn heap, không giới hạn toàn bộ RSS của process/container.

### 5.1. Per-instance memory budget

Một container memory limit cần đủ cho:

\[
M_{\text{container}} \ge
M_{\text{heap}} +
M_{\text{nonheap}} +
M_{\text{native}} +
M_{\text{stacks}} +
M_{\text{buffers}} +
M_{\text{margin}}
\]

Các thành phần có thể chồng lấp trong metric tùy cách đo; công thức là khung lập ngân sách, không phải phép cộng trực tiếp các metric có accounting trùng nhau.

### 5.2. Fleet memory budget

Nếu mỗi Pod có peak RSS budget 1,8 GiB và số instance peak là 15:

\[
M_{\text{fleet}} \approx 1.8 \times 15 = 27\ GiB
\]

Chưa tính sidecar, terminating Pod overlap, batch jobs và node/system overhead. Cluster phải có allocatable memory đủ cho peak placement sau khi trừ daemon/system reserve.

### 5.3. Heap không nên bằng container limit

Nếu Xmx bằng toàn bộ container memory limit, non-heap/native/thread stack/direct buffer có thể đẩy RSS vượt limit và dẫn tới OOM kill. Để lại margin dựa trên Native Memory Tracking, RSS, direct buffer pool và soak test.

### 5.4. Native/direct memory

Đặt giới hạn direct memory nếu workload sử dụng nhiều direct buffer và JDK hỗ trợ cấu hình tương ứng. Theo dõi NMT, BufferPoolMXBean, RSS và cgroup memory. Một Pod có heap thấp vẫn có thể vượt memory limit do native allocation hoặc memory mapping.

### 5.5. Shared page cache và memory accounting

Container memory accounting có thể bao gồm file cache và các khoản kernel memory theo cgroup version/configuration. Không cộng RSS của mọi process rồi so trực tiếp với node memory nếu có shared pages; dùng cgroup memory.current/working set và metric runtime phù hợp để tránh double counting.

### 5.6. Kubernetes memory request và limit

Memory request ảnh hưởng scheduling và memory limit đặt ngưỡng cgroup có thể dẫn tới OOM kill khi container vượt mức. Khác CPU, memory không được chia sẻ bằng throttling theo thời gian khi vượt limit.

Ở node level, cộng memory requests để kiểm tra placement và allocatable; đồng thời đánh giá peak working set/RSS, page cache và memory pressure. Tổng memory limits có thể oversubscribe node, nhưng nếu nhiều container cùng chạm limit/usage peak, node có thể rơi vào memory pressure hoặc OOM. Không coi tổng limits là lượng memory vật lý đã được bảo đảm.

## 6. Thread và task concurrency trên toàn cụm

### 6.1. Platform threads

Nếu mỗi Pod có 120 platform threads và peak là 15 Pod:

\[
T_{\text{fleet}} = 120 \times 15 = 1800\ threads
\]

Chưa tính sidecar, JVM internal threads, agent, native library và batch worker. Thread stack reservation/commit và native thread resource cần nằm trong memory/PID budget.

### 6.2. Virtual threads

Virtual threads giảm chi phí tạo thread cho nhiều tác vụ blocking I/O, nhưng không làm socket, connection, heap, native handle hoặc remote concurrency trở nên vô hạn.

Có thể có rất nhiều virtual threads đang chờ trong một process. Cần giới hạn số operation thực sự đi tới database/HTTP dependency bằng semaphore/bulkhead và giới hạn pending work/bytes.

### 6.3. Worker pool nhân theo replica

Nếu mỗi Pod tạo executor 32 worker, 15 Pod có thể tạo 480 worker. Nếu mỗi worker gọi database, tổng concurrency có thể vượt pool/backend budget.

Khi tăng replica, tổng worker concurrency tăng theo:

\[
C_{\text{fleet}} = C_{\text{per Pod}} \times N_{\text{peak}}
\]

Đặt per-Pod worker count theo global capacity hoặc dùng quota dùng chung.

### 6.4. JVM internal threads

GC, JIT, ForkJoinPool, scheduler, monitoring agent và framework đều tạo thread riêng. Không lấy số worker business làm tổng thread count. Đo thread count thực tế và đặt headroom cho internal threads.

## 7. File descriptor và socket budget

File descriptor là tài nguyên theo process. Mỗi socket, file, pipe, event descriptor và một số resource khác có thể tiêu thụ descriptor.

### 7.1. Per-process limit

Kiểm tra:

- RLIMIT_NOFILE soft/hard.
- Số FD đang mở.
- Connection pool và socket count.
- File/temp file và log file.
- Socket accept queue và outbound connections.

Nếu một process có limit 4096 FD, không nên thiết kế để mọi FD đều bị dùng bởi connection pool. Dành reserve cho log, file, monitoring, DNS, health check và spike.

### 7.2. Fleet FD và socket count

Nếu mỗi Pod giữ 300 outbound sockets và peak có 15 Pod, tổng outbound sockets có thể đạt 4500. Đây là tải lên remote service, load balancer, NAT và conntrack table.

Per-process FD limit không bảo vệ NAT gateway hoặc remote server khỏi tổng socket của toàn fleet.

### 7.3. Ephemeral ports và TIME_WAIT

Nhiều kết nối outbound ngắn hạn có thể làm cạn ephemeral port hoặc tăng TIME_WAIT. Dùng connection reuse/pooling khi phù hợp, đặt timeout/lifetime hợp lý và theo dõi connection churn.

Không chỉ đếm established sockets; kiểm tra cả SYN-SENT, CLOSE-WAIT, TIME_WAIT và conntrack/NAT capacity.

### 7.4. Connection churn khi scale

Scale-out tạo nhiều Pod mới cùng lúc có thể mở hàng trăm connection đồng thời. Nếu mỗi Pod khởi động và mở pool ngay tới max size, backend nhận connection storm.

Dùng lazy/minimum pool size phù hợp, warm-up có giới hạn, connection creation rate limit và rollout batch. Đặt max lifetime/idle timeout để tránh mọi connection hết hạn cùng lúc.

## 8. Database và HTTP connection pool

### 8.1. Công thức tổng pool

Với pool size \(P_i\) trên mỗi Pod:

\[
P_{\text{fleet}} = P_i \times N_{\text{peak}}
\]

Nếu có nhiều loại pool:

\[
P_{\text{total}} = \sum_j P_{j,\text{per Pod}} \times N_{j,\text{peak}}
\]

Phải cộng cả API Pod, worker Pod, migration job và service khác cùng dùng database.

### 8.2. Ví dụ database budget

Giả sử database có max 240 connections:

- Reserve 40 cho admin/monitoring/replication.
- Reserve 20 cho workload khác.
- Safe budget dành cho service này là 180.
- HPA maxReplicas là 12.
- Rollout maxSurge là 3.
- Có thể có 3 Pod cũ đang terminating trong giai đoạn drain.

Peak instance estimate:

\[
N_{\text{peak}} = 12 + 3 + 3 = 18
\]

Nếu mỗi Pod mở pool 8 connections:

\[
P_{\text{fleet}} = 18 \times 8 = 144
\]

Service còn 36 connections headroom trong safe budget. Nếu tăng pool lên 12, tổng sẽ là 216 và vượt safe budget 180 dù database max vẫn là 240.

Ví dụ này minh họa cách tính; số Pod terminating thực tế cần dựa vào rollout/drain policy.

### 8.3. Pool size không phải throughput

Tăng connection pool có thể tăng số query đồng thời, nhưng database có giới hạn CPU, I/O, lock, memory và worker. Khi database đã bão hòa, pool lớn hơn chỉ làm tăng active query, queue và contention.

Đặt pool theo khả năng xử lý database và thời gian giữ connection, không theo số thread có thể tạo.

### 8.4. HTTP client pool

HTTP pool cần tính:

- Max connections per route/host.
- Max total connections.
- HTTP/1.1 keep-alive vs HTTP/2 multiplexing.
- Concurrent streams và server limits.
- Idle/lifetime eviction.
- Retry và connection churn.

Với HTTP/2, số TCP connection không bằng số concurrent request; giới hạn stream và server concurrency cũng cần tính.

### 8.5. Shared dependency cap

Database hoặc remote API có thể được gọi bởi nhiều service. Tổng budget phải dành cho toàn bộ caller:

\[
C_{\text{dependency}} =
\sum_{\text{services}} C_{\text{service peak}}
\]

Nếu không có global coordinator, phân chia quota theo service/tenant và reserve rõ. Một service scale-out không được chiếm toàn bộ shared capacity.

## 9. Buffer, queue và pending bytes

### 9.1. Queue count nhân theo replica

Nếu mỗi Pod có queue capacity 500 tasks và peak là 18 Pod:

\[
Q_{\text{fleet}} = 500 \times 18 = 9000\ pending\ tasks
\]

Queue per Pod bounded nhưng tổng pending vẫn có thể quá lớn. Queue capacity phải được tính theo fleet-wide deadline và downstream service rate.

### 9.2. Byte budget

Nếu mỗi pending task giữ trung bình 256 KiB, 9000 task có thể giữ khoảng 2,2 GiB payload, chưa tính object overhead và buffer copy. Dùng p95/p99/hard maximum payload để lập budget bảo thủ.

### 9.3. Streaming và backpressure

Với streaming, giới hạn:

- Số stream đang mở.
- Số chunk pending mỗi stream.
- Tổng pending bytes.
- Số buffer direct/native đang giữ.
- Timeout và cancellation lifecycle.

Không chỉ giới hạn số request/stream. Một stream có thể giữ nhiều chunk và buffer nếu consumer chậm.

### 9.4. Broker prefetch và consumer fleet

Nếu mỗi consumer prefetch \(P\), số consumer peak là \(N_c\):

\[
N_{\text{unacked,fleet}} \le P \times N_c
\]

Giới hạn này là số message, không phải byte. Cộng thêm message payload budget và client dispatch buffers. Tính số consumer trên mọi Pod và mọi replica.

### 9.5. Cache và in-flight load

Local cache memory nhân theo replica nếu mỗi Pod giữ cache riêng. Cache distributed có thể tập trung memory nhưng tạo network/connection demand. Single-flight local chỉ gộp trong một process; scale-out có thể tạo một loader trên mỗi replica cho cùng key.

Nếu backend không chịu được một loader trên mỗi replica, cần distributed coordination hoặc global load cap.

## 10. Per-instance quota và global quota

Có ba cách phổ biến để giữ tổng concurrency/rate trong ngân sách dependency.

### 10.1. Chia quota tĩnh

Nếu global concurrency budget là 120 và peak instance count là 15 sau khi tính cả HPA max, rollout surge và terminating overlap, có thể cấp 8 permits mỗi instance:

\[
C_{\text{per instance}} = \left\lfloor \frac{C_{\text{global}}}{N_{\text{peak}}} \right\rfloor
\]

Phần dư sau phép chia được giữ làm reserve hoặc do coordinator cấp theo policy riêng; không tự cộng phần dư vào mọi instance.

Ưu điểm:

- Không cần central request cho mỗi operation.
- Dễ dự đoán tổng giới hạn.
- Pod mới không được cấp quá phần quota đã định.

Nhược điểm:

- Khi chỉ có 4 Pod, chỉ dùng được 32/120 permits nếu quota không được chia lại.
- Một Pod bận có thể hết permit trong khi Pod khác rảnh.
- Thay đổi HPA max, maxSurge hoặc terminating overlap đòi hỏi cập nhật quota đồng bộ.

Đây là cách đơn giản và an toàn khi dependency có hard cap, nhưng có thể lãng phí capacity.

### 10.2. Distributed semaphore

Distributed semaphore cấp permit dùng chung cho tất cả replica. Mỗi operation acquire một permit trước khi gọi dependency và release sau khi operation thực sự kết thúc.

Cần xử lý:

- Acquire timeout/deadline.
- Lease expiration.
- Process crash và permit recovery.
- Double release hoặc release từ owner sai.
- Network partition.
- Permit fencing/owner token.
- Central store outage.

Không giữ permit vô hạn nếu process chết. Nếu dùng lease, operation cũ có thể vẫn chạy sau khi lease hết hạn; lease expiry tự nó không dừng operation đó. Nếu cấp lại permit ngay, concurrency thực tế có thể tạm vượt hard cap. Dùng deadline/cancellation để dừng operation cũ, đồng thời fencing token hoặc idempotency ở dependency nếu stale holder vẫn có thể tạo side effect. Fencing chỉ bảo vệ được tài nguyên downstream khi nơi nhận kiểm tra token.

### 10.3. Quota lease theo lô

Thay vì gọi central coordinator cho từng request, mỗi Pod thuê một lượng permit trong một khoảng thời gian. Ví dụ coordinator cấp 20 tokens cho Pod A trong lease 5 giây.

Ưu điểm:

- Ít network round trip.
- Tốt cho high-throughput admission.
- Coordinator quản lý tổng số token đã cấp.

Nhược điểm:

- Token chưa dùng có thể bị giữ ở Pod rảnh.
- Pod chết có thể giữ quota tới khi lease hết hạn.
- Lease renewal và expiry tạo overshoot nếu thiết kế sai.

Coordinator chỉ được cấp tổng lease chưa hết hạn không vượt global budget. Khi lease hết, Pod không được tiếp tục dùng token cũ. Dùng fencing/generation để ngăn lease cũ được tái sử dụng.

### 10.4. Central rate limiter

Rate limit global có thể dùng atomic token bucket hoặc centralized quota service. Cần xác định:

- Global refill rate và burst capacity.
- Tenant/service partition.
- Behavior khi limiter không truy cập được.
- Timeout và local fallback.
- Consistency và mức overshoot cho phép.

Fail-open giúp availability nhưng có thể vượt backend cap. Fail-closed bảo vệ dependency nhưng có thể từ chối traffic hợp lệ khi limiter gặp sự cố. Chọn theo risk và có emergency local budget.

Nếu mỗi Pod dùng local token bucket có burst capacity \(B\) và refill rate \(r\), fleet có thể cho phép burst xấp xỉ \(B \times N_{\text{peak}}\) và refill tổng xấp xỉ \(r \times N_{\text{peak}}\). Local rate limit vì vậy tự nhân theo replica. Muốn giữ global rate không đổi, phải chia burst/refill theo peak instance count hoặc dùng centralized limiter/quota lease.

### 10.5. Shared proxy/pool

Connection pool tập trung hoặc database proxy có thể gom nhiều client pool thành một điểm kiểm soát tổng. Tuy nhiên proxy cũng có capacity, file descriptor, memory và failure domain riêng. Vẫn cần per-client cap và monitoring.

## 11. Phân bổ budget theo node và zone

Global budget có thể hợp lệ về tổng nhưng không thể đặt Pod lên node do topology hoặc thiếu capacity tại một zone.

### 11.1. Node allocatable

Node capacity phải trừ:

- Kube/system reserved.
- DaemonSets.
- Monitoring/logging agents.
- OS/kernel needs.
- Workload khác.

Tính requests để scheduler placement; dùng observed peak và limits để đánh giá actual resource pressure.

### 11.2. Topology spread và anti-affinity

Phân tán replica qua node/zone giúp giảm single-node failure risk. Nhưng nếu zone mất, replica còn lại phải nhận traffic lớn hơn và tổng CPU/connection/memory demand trên zone còn lại tăng.

Kiểm tra khả năng N-1 node và N-1 zone:

\[
C_{\text{remaining}} \ge C_{\text{required after failure}}
\]

Không chỉ kiểm tra cluster total khi tất cả zone đều khỏe.

### 11.3. Per-zone dependency budget

Nếu mỗi zone có connection quota riêng hoặc remote endpoint theo region, tính budget theo zone. Traffic failover có thể dồn về một zone và vượt quota dù tổng cluster budget chưa vượt.

### 11.4. Locality và cross-zone traffic

Scale-out hoặc failover có thể tăng cross-zone network traffic, latency và egress cost. Đo socket/connection theo zone, không chỉ tổng connection.

## 12. Autoscaling và ngân sách resource

Autoscaling thay đổi số instance; local pool/thread/queue settings phải tương thích với replica count động.

### 12.1. HPA maxReplicas là một phần của capacity contract

HPA maxReplicas cần được chọn dựa trên:

- Node allocatable và scheduling headroom.
- Global DB/HTTP connection budget.
- Fleet-wide memory/CPU.
- Remote API quota.
- Cache and broker capacity.
- Rollout surge and terminating overlap.

Nếu HPA có thể tăng lên 30 Pod nhưng database budget chỉ chịu 120 connections, pool size per Pod 10 sẽ vượt cap.

### 12.2. Scale-out storm

Khi nhiều Pod khởi động cùng lúc:

- JVM warm-up và JIT dùng CPU.
- Class loading và cache warm-up dùng memory/network.
- Pool mở connection đồng loạt.
- Consumer bắt đầu prefetch message.
- Health check và registration tạo request burst.

Dùng startup jitter, bounded warm-up, lazy pool initialization và rate-limited connection creation.

### 12.3. Scale-in và graceful drain

Khi scale-in:

- Ngừng nhận request/message mới.
- Drain worker và in-flight operation.
- Release distributed permits.
- Close connection/socket/file.
- Hủy hoặc chuyển task theo policy.
- Chờ termination grace period đủ dài.

Nếu Pod bị kill trước khi release permit, lease timeout phải khôi phục quota. Nếu không, global semaphore có thể rò rỉ permit.

### 12.4. HPA signal không nên chỉ là CPU

CPU utilization thấp không có nghĩa dependency còn capacity. Service có thể bị giới hạn bởi DB pool hoặc remote API. Custom metrics như queue depth, pending request, latency và in-flight operation có thể phản ánh pressure tốt hơn.

Scale-out chỉ giúp khi bottleneck có thể chia sẻ theo replica. Nếu database đã bão hòa, tăng replica làm tổng connection và query concurrency tăng, khiến tình hình xấu hơn.

## 13. Rolling update, canary và blue-green

### 13.1. Rolling update

Tính maxSurge và terminating overlap vào số process đỉnh. Đảm bảo node và shared dependency có đủ headroom trong thời gian Pod mới warm-up và Pod cũ drain.

### 13.2. Canary

Canary thêm replica mới và có thể nhân pool/cache/buffer. Dành quota cho canary thay vì cho phép nó tự mở pool tối đa.

### 13.3. Blue-green

Trong blue-green, hai fleet có thể cùng hoạt động. Tính cả:

- Memory và CPU của hai fleet.
- Database/HTTP connections của hai fleet.
- Cache warm-up và duplicate background jobs.
- Broker consumers và prefetch.
- Logging/tracing volume.

Nếu không đủ budget, dùng traffic shifting theo giai đoạn hoặc giảm capacity của fleet mới trước khi mở traffic.

### 13.4. Migration và scheduled task

Tránh để cả fleet mới và cũ cùng chạy migration hoặc scheduled job. Dùng leader election, distributed lock hoặc job singleton có fencing. Distributed lock cần lease/owner semantics và operation idempotent.

## 14. Multi-tenant và quota fairness

Global limit bảo vệ dependency nhưng một tenant có thể tiêu thụ hết quota. Kết hợp:

- Per-tenant request rate.
- Per-tenant concurrency.
- Reserved capacity cho tenant/service quan trọng.
- Weighted fair queue.
- Per-tenant byte budget.
- Quota cho batch/export riêng.

Tenant quota phải được cộng across replicas. Local limit 10 mỗi Pod không bảo đảm tenant chỉ có 10 operation toàn fleet.

### 14.1. Cardinality và quota state

Không tạo limiter state vô hạn cho user/tenant ID không giới hạn. Dùng TTL/eviction, giới hạn số key, hoặc quota store có capacity rõ.

### 14.2. Fairness khi scale

Khi replica tăng, tenant quota không được tự nhân lên nếu quota contract là global. Tenant budget phải giữ nguyên qua scale-out và failover.

## 15. Worked example: lập ngân sách cho một service

Giả sử service có:

- HPA min 4, max 12 replicas.
- Deployment maxSurge 3.
- Terminating overlap 2 Pod trong rollout.
- Mỗi Pod heap budget 1,5 GiB.
- Mỗi Pod database pool 8 connections.
- Mỗi Pod HTTP client 30 connections.
- Mỗi Pod 64 platform worker threads.
- Mỗi Pod queue capacity 100 tasks, average retained payload 128 KiB.

### 15.1. Peak instance estimate

\[
N_{\text{peak}} = 12 + 3 + 2 = 17
\]

### 15.2. Database connections

\[
DB_{\text{fleet}} = 17 \times 8 = 136
\]

Nếu service được cấp 150 connections, còn 14 connections headroom. Nếu các batch jobs dùng thêm 20 connections, cấu hình vượt service budget. Phải giảm pool, dành quota riêng hoặc tính lại peak.

### 15.3. HTTP connections

\[
HTTP_{\text{fleet}} = 17 \times 30 = 510
\]

Nếu remote API cho phép 400 concurrent connections, per-Pod pool 30 không phù hợp trong rollout peak. Có thể giảm per-Pod cap, dùng global concurrency limit hoặc quota lease.

### 15.4. Platform threads

\[
Threads_{\text{fleet}} = 17 \times 64 = 1088
\]

Chưa tính JVM internal, sidecar, monitoring agent và batch workers. Kiểm tra node PID budget và native stack memory.

### 15.5. Heap

\[
Heap_{\text{fleet}} = 17 \times 1.5 = 25.5\ GiB
\]

Đây chỉ là heap budget. Container RSS cần cộng non-heap/native/direct memory, thread stack, sidecar và system overhead.

### 15.6. Queue payload

Mỗi Pod giữ tối đa:

\[
100 \times 128\ KiB = 12.5\ MiB
\]

Fleet:

\[
17 \times 12.5 = 212.5\ MiB
\]

Nếu payload p99 lớn hơn 128 KiB hoặc task giữ nhiều object/buffer copy, budget thực tế phải cao hơn. Dùng hard max hoặc weighted byte semaphore.

### 15.7. Quyết định

HTTP connection budget là điểm vượt giới hạn rõ nhất. Không tăng remote quota mặc định; trước tiên giảm pool per Pod hoặc đặt global concurrency cap 400, giữ reserve cho health/admin. Sau đó chạy test HPA max + rollout để xác nhận số connection, queue và latency.

Đây là ví dụ giả định. Thay số bằng hard cap, peak traffic và measured retained bytes của môi trường thật.

## 16. Observability cho ngân sách toàn cụm

Metric cần có cả per-instance và aggregate:

| Resource | Per-instance metric | Fleet/cluster metric |
|---|---|---|
| CPU | Usage, throttling, request/limit | Total usage, requests, limits, node pressure |
| Memory | Heap, RSS, direct/native | Sum RSS/working set, node allocatable/headroom |
| Threads | JVM thread count, pool active | Sum platform threads, PID usage |
| File descriptors | Open FD, process limit | Sum FD, node/system FD pressure |
| Sockets | Established, TIME_WAIT, churn | Total outbound connections, conntrack/NAT |
| DB pool | Active/idle/pending | Total connections across all callers |
| HTTP pool | Per-route/total active | Total remote concurrency across fleet |
| Queue | Depth, wait, pending bytes | Sum queued tasks/bytes, oldest age |
| Broker | Unacked, prefetch, consumers | Total unacked and consumers |
| Cache | Local cache weight, in-flight keys | Sum local cache memory and loader concurrency |

### 16.1. Đo max và peak đồng thời

Tổng các max riêng lẻ có thể bảo thủ quá mức nếu peaks không đồng thời; dùng peak đồng thời để hiểu hành vi thực tế. Nhưng capacity hard cap vẫn phải an toàn cho kịch bản được phép xảy ra đồng thời như rollout hoặc failover.

Ghi cả:

- Current aggregate.
- Peak trong cửa sổ.
- Configured upper bound.
- Safe budget.
- Headroom còn lại.

### 16.2. Alert theo budget utilization

Có thể cảnh báo khi:

\[
U = \frac{R_{\text{observed}}}{R_{\text{safe budget}}}
\]

Tiến gần 1 nghĩa là ít headroom. Chọn threshold cảnh báo theo thời gian cần scale/mitigate và độ biến động workload. Không dùng một ngưỡng chung cho mọi resource.

### 16.3. Cardinality và aggregation

Tránh metric label theo Pod UID/request ID nếu không cần. Dùng aggregate theo service, zone, tenant tier và dependency. Giữ drill-down per Pod qua dashboard hoặc trace khi điều tra.

## 17. Kiểm thử scale và failure scenario

Load test một Pod không chứng minh fleet-wide budget đúng. Cần kiểm thử:

- HPA scale từ min lên max replicas.
- Rolling update tại HPA maxReplicas.
- Terminating Pod giữ connection trong grace period.
- Blue-green fleet overlap.
- Một node mất và Pod được reschedule.
- Một zone mất và traffic failover.
- Database failover/reconnect storm.
- Remote API rate limit giảm đột ngột.
- Batch job trùng lịch với peak API traffic.
- Pod crash khi giữ distributed permit/lease.
- Autoscaler scale-in trong khi worker đang xử lý.
- Cache cold start đồng thời trên nhiều replica.
- Broker redelivery khi consumer fleet restart.

Đo aggregate resource và dependency metrics xuyên suốt test, không chỉ theo từng Pod.

### 17.1. Test global quota recovery

Giả lập Pod chết khi giữ permit:

1. Pod acquire permit.
2. Pod bị kill trước release.
3. Lease hết hạn hoặc coordinator phát hiện owner mất.
4. Permit trở lại pool.
5. Pod mới có thể acquire mà tổng active operation vẫn không vượt cap.

Nếu operation cũ có thể tiếp tục sau lease expiry, dùng fencing/idempotency để tránh hai owner cùng tạo side effect.

### 17.2. Test scale-down

Scale-in không được làm permit, connection hoặc byte reservation bị rò rỉ. Kiểm tra grace period, cancellation và coordinator state sau khi Pod biến mất.

## 18. Các lỗi thường gặp

- **Chỉ giới hạn per Pod:** tổng resource nhân theo replica.
- **Dùng replica hiện tại:** bỏ qua HPA max và surge.
- **Bỏ qua terminating Pod:** process cũ vẫn giữ resource trong drain.
- **Bỏ qua blue-green:** hai fleet cùng mở pool/cache/consumer.
- **Pool size bằng toàn DB capacity:** không dành chỗ cho service khác và admin.
- **Tăng HPA max mà không tính connection:** scale-out làm DB quá tải.
- **Tính heap bằng Xmx:** bỏ qua native/direct/stack/RSS.
- **Chỉ đếm threads:** bỏ qua platform vs virtual và JVM internal.
- **Per-process FD limit coi như global socket cap:** NAT/remote service vẫn có thể quá tải.
- **Queue bounded per Pod nhưng tổng queue quá lớn:** fleet giữ hàng nghìn pending task.
- **Local rate limiter coi là global:** mỗi replica được cấp quota riêng và tổng tăng theo replica.
- **Distributed semaphore không lease/fencing:** permit leak hoặc stale owner.
- **Fail-open khi coordinator lỗi:** vượt shared dependency cap.
- **Scale-out để chữa dependency saturation:** làm tăng tổng caller.
- **Không dành N-1/zone headroom:** failure làm remaining fleet quá tải.
- **Không kiểm thử rollout:** peak resource cao hơn steady state.
- **Không aggregate metrics:** dashboard từng Pod xanh nhưng fleet/dependency đã đỏ.

## 19. Quy trình lập ngân sách và phân bổ

**1. Liệt kê resource.** CPU, heap/RSS/native, thread, FD, socket, connection, queue, buffer và downstream quota.

**2. Xác định workload owners.** Deployment, worker, CronJob, sidecar, migration và service khác dùng chung dependency.

**3. Tính peak instance count.** HPA max, maxSurge, terminating overlap, blue-green và failure replacement.

**4. Xác định hard capacity.** Node allocatable, DB max connections, remote API quota, broker capacity, PID/FD/NAT limits.

**5. Trừ reserve.** System/admin, other tenants, N-1/zone failure, rollout và recovery.

**6. Tính fleet demand.** Nhân per-instance cap với peak instance count và cộng fixed/background resource.

**7. Phân bổ local/global quotas.** Chia tĩnh, distributed semaphore, quota lease hoặc shared proxy.

**8. Đặt lifecycle.** Acquire, renew, release, cancellation, lease expiry, shutdown và fencing.

**9. Kiểm thử scale/failure.** HPA max, rollout, node/zone loss, backend failover và batch overlap.

**10. Theo dõi aggregate.** So sánh observed peak, configured bound, safe budget và headroom.

**11. Cập nhật khi scale policy đổi.** HPA max, maxSurge, replica count hoặc dependency quota thay đổi đều cần capacity review.

## 20. Checklist vận hành

- [ ] Per-instance và fleet-wide budget được ghi riêng.
- [ ] HPA maxReplicas được dùng trong phép tính.
- [ ] Rolling maxSurge và terminating overlap được tính.
- [ ] Blue-green/canary và batch jobs được đưa vào peak model.
- [ ] CPU requests/limits và node allocatable được kiểm tra.
- [ ] Heap, native, direct memory, stack và container RSS có budget.
- [ ] Platform/virtual threads và JVM internal threads được phân biệt.
- [ ] File descriptor, socket, ephemeral port và conntrack có headroom.
- [ ] DB/HTTP pool được nhân theo peak replicas và cộng mọi caller.
- [ ] Queue count, pending bytes và broker unacked được tính fleet-wide.
- [ ] Shared dependency reserve cho admin và workload khác.
- [ ] N-1 node/zone capacity được kiểm tra.
- [ ] Global quota không tự nhân theo replica.
- [ ] Distributed permit/lease có timeout, owner và recovery semantics.
- [ ] Scale-out/rollout có warm-up và connection creation rate limit.
- [ ] Scale-in drain và release resource đúng lifecycle.
- [ ] Dashboard có per-instance và aggregate metrics.
- [ ] Đã test HPA max, rollout, failover, crash và recovery.
- [ ] Có headroom và quy trình review khi config/capacity đổi.

Giới hạn per-instance kiểm soát một process; ngân sách chung kiểm soát tổng resource mà toàn fleet có thể chiếm. Muốn scale an toàn, hãy tính số instance đỉnh gồm HPA max, surge và terminating overlap, nhân các pool/thread/queue/memory theo từng instance, cộng workload nền, rồi trừ reserve của cluster và shared dependency. Global quota, quota lease hoặc phân bổ tĩnh giữ tổng concurrency/rate trong hard budget; aggregate metrics và scale/failure tests xác nhận các giới hạn vẫn đúng khi replica count thay đổi.
