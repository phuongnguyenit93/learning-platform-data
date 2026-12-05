# Xác định capacity theo instance và ngân sách downstream chung

Capacity của một service bị giới hạn đồng thời bởi năng lực xử lý của từng instance và ngân sách của các dependency mà toàn fleet cùng sử dụng. Một Pod có thể xử lý nhanh, connection pool riêng vẫn còn chỗ và CPU chưa bão hòa, nhưng khi nhiều replica cùng gọi database hoặc remote API, tổng connection, request rate hoặc concurrency có thể vượt hard limit của backend.

Capacity planning vì vậy cần hai phép tính khác nhau:

- **Capacity theo instance:** một replica có thể duy trì bao nhiêu goodput trong khi vẫn đạt SLO và còn headroom.
- **Capacity theo fleet và downstream:** khi có số replica đỉnh, toàn service có thể tạo bao nhiêu tải mà không vượt ngân sách dùng chung của database, HTTP service, broker, cache hoặc hệ thống khác.

Hai phép tính phải được kết hợp trước khi chọn HPA maxReplicas, pool size, concurrency limit và rate limit. Nếu chỉ đo một Pod, phép nhân số replica có thể tạo ra tải vượt xa năng lực downstream. Nếu chỉ nhìn quota backend, có thể bỏ qua CPU, memory hoặc queue của từng Pod.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học kết nối load testing với ngân sách CPU, heap/off-heap, thread, file descriptor, socket, connection pool và buffer. Người học sẽ tính capacity an toàn của từng replica, quy đổi fan-out của request thành tải downstream, phân bổ global quota và xác nhận cấu hình bằng kiểm thử ở quy mô fleet.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt capacity per-instance, fleet capacity và downstream capacity.
- Định nghĩa sustainable capacity theo goodput, latency, error rate và headroom.
- Đo capacity của một replica bằng workload đại diện.
- Tính số instance đỉnh từ HPA, rollout surge, terminating overlap và blue-green deployment.
- Cộng tổng CPU, memory, thread, socket, connection và queue budget trên toàn fleet.
- Mô hình hóa downstream fan-out và chi phí trung bình của mỗi request.
- Dùng Little's Law để quy đổi request rate thành concurrency.
- Phân biệt giới hạn downstream theo request rate, concurrency, connection và byte throughput.
- Tính service request rate tối đa từ nhiều downstream budget.
- Chọn static per-instance quota, global rate limiter, distributed semaphore hoặc quota lease.
- Giữ quota ổn định khi replica count thay đổi.
- Kiểm thử autoscaling, rollout, failover và recovery với shared dependency.
- Theo dõi headroom bằng metric per-instance và aggregate.

## 1. Ba lớp capacity cần tính

### 1.1. Capacity của một instance

Capacity per-instance là mức tải cao nhất một replica duy trì được trong khoảng thời gian đo khi:

- Goodput đạt mục tiêu.
- Latency p95/p99 nằm trong SLO.
- Error và timeout rate nằm trong ngưỡng.
- CPU, heap, native memory và container RSS còn headroom.
- Thread, queue, socket và connection pool không bị bão hòa.
- Không có queue tăng liên tục hoặc resource leak.

Không lấy throughput cực đại tức thời làm capacity. Khi goodput bắt đầu plateau nhưng latency và queue tăng nhanh, instance đã đi qua saturation knee.

### 1.2. Capacity của fleet

Nếu mỗi instance có sustainable capacity là C_instance và có N_serving instance có thể nhận tải mới đồng thời:

\[
C_{\text{fleet,local}} = N_{\text{serving}} \times C_{\text{instance}}
\]

Đây là capacity tổng theo giới hạn local. Nó giả định các replica có workload tương đương và không có shared dependency giới hạn thấp hơn.

### 1.3. Capacity của downstream dùng chung

Một request của service có thể gọi một hoặc nhiều dependency. Nếu mỗi request tạo trung bình f lần gọi tới dependency j, tổng downstream request rate là:

\[
\lambda_j = \lambda_{\text{service}} \times f_j
\]

Nếu dependency chỉ cho phép R_j calls/second:

\[
\lambda_{\text{service}} \le \frac{R_j}{f_j}
\]

Nếu dependency có concurrency budget K_j và mỗi call giữ resource trung bình W_j giây:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

Theo Little's Law, để không vượt concurrency budget:

\[
\lambda_{\text{service}} \le \frac{K_j}{f_j \times W_j}
\]

Capacity service cuối cùng bị giới hạn bởi giới hạn nhỏ nhất giữa local fleet capacity và tất cả downstream budget.

## 2. Định nghĩa sustainable capacity theo SLO

### 2.1. Goodput thay vì chỉ throughput

Tách các đại lượng:

- Offered load: tốc độ load generator cố gửi.
- Accepted rate: tốc độ service nhận request.
- Completed throughput: tốc độ request kết thúc.
- Goodput: tốc độ operation hoàn tất thành công và đúng nghiệp vụ.
- Rejected rate: tốc độ request bị từ chối bởi admission/rate/concurrency limit.

Nếu service trả 503 nhanh, throughput có thể trông cao nhưng goodput thấp. Không tính response lỗi như capacity hữu ích.

### 2.2. SLO và điều kiện đạt

Capacity test cần xác định trước:

| Chỉ số | Câu hỏi |
|---|---|
| Goodput | Có đủ operation thành công mỗi giây không? |
| p95/p99 latency | Tail latency có còn trong SLO không? |
| Error/timeout rate | Tỷ lệ lỗi có vượt ngưỡng không? |
| Queue wait | Công việc chờ có làm trễ deadline không? |
| CPU throttling | Container có bị quota cắt thời gian chạy không? |
| Heap/GC/native | Memory và GC có ổn định không? |
| Dependency wait | Pool acquire hoặc remote latency có tăng không? |
| Rejection | Admission control có từ chối đúng lúc không? |

Ví dụ SLO minh họa: p99 dưới 400 ms, error rate dưới 0,5%, và database acquire wait p95 dưới 30 ms. Số liệu thực tế phải theo cam kết của service.

### 2.3. Workload đại diện

Mô tả workload mix trước khi đo:

- Tỷ lệ từng endpoint và operation.
- Tỷ lệ read/write và CPU-bound/I/O-bound.
- Payload size p50/p95/p99 và maximum.
- Số lần gọi database/HTTP/broker trên mỗi request.
- Fan-out song song hay tuần tự.
- Cache hit/miss, hot key và tenant distribution.
- Background job, scheduled task và message consumer.
- Burst, think time và session journey.

Workload chỉ gọi một endpoint cache-hit không đại diện cho request phải truy vấn database, gọi nhiều remote service và giữ response stream.

### 2.4. Đo capacity của một replica

Chạy test ở số replica cố định và tăng offered load theo từng bậc. Mỗi bậc cần đủ lâu để latency, queue và resource ổn định.

Ghi:

- Goodput và offered rate.
- p50/p95/p99 latency.
- CPU usage, throttled periods/time và CPU profile.
- Heap after GC, allocation rate, direct memory và RSS.
- Thread count, active worker và queue depth.
- FD, socket state và connection pool wait.
- Downstream request rate, latency và concurrency.

Capacity per-instance là điểm cao nhất vẫn đạt toàn bộ SLO và có headroom. Nếu phải tăng queue liên tục hoặc dependency wait tăng mạnh, đó không phải sustainable operating point.

### 2.5. Headroom của instance

Không đặt giới hạn vận hành ngay tại saturation knee. Headroom cần dựa trên burst, biến động payload, GC, CPU throttling, noisy neighbor và thời gian autoscaling.

Một cách biểu diễn:

\[
C_{\text{instance,safe}} =
C_{\text{instance,measured}} \times (1-h)
\]

Trong đó h là tỷ lệ headroom được chọn từ dữ liệu vận hành. Không có một tỷ lệ cố định phù hợp cho mọi workload.

## 3. Tính số instance đỉnh

Ngân sách downstream phải dùng số instance có thể cùng tồn tại, không chỉ số Pod đang Ready tại thời điểm đo.

### 3.1. HPA maxReplicas

HPA có thể scale từ mức bình thường tới maxReplicas. Dùng maxReplicas làm cơ sở peak fleet capacity. Nếu service có HPA max 12, capacity plan phải xét ít nhất 12 replica hoạt động theo policy autoscaling.

### 3.2. Rolling update và maxSurge

Deployment rolling update có thể tạo Pod mới trước khi Pod cũ kết thúc. Với desired replicas N và maxSurge S:

\[
N_{\text{rollout}} \approx N + S
\]

Nếu maxSurge được khai báo theo phần trăm, Kubernetes làm tròn lên theo quy tắc của Deployment. Ví dụ 25% của 12 replica tương ứng surge tối đa 3 Pod.

### 3.3. Terminating overlap

Pod đang Terminating vẫn có thể giữ process, connection, worker và memory trong lúc drain. Nó có thể không còn nhận traffic mới nhưng resource chưa được giải phóng.

Một mô hình capacity bảo thủ:

\[
N_{\text{peak}} =
N_{\text{HPA max}} +
N_{\text{surge}} +
N_{\text{terminating overlap}}
\]

Đây là mô hình lập ngân sách. Số terminating Pod thực tế phụ thuộc rollout, termination grace period, controller và tốc độ drain; đo lifecycle thực tế thay vì coi công thức là giới hạn controller tuyệt đối.

### 3.4. Blue-green và canary

Blue-green có thể giữ cả fleet cũ và mới cùng hoạt động. Khi đó peak process count có thể gần gấp đôi số replica bình thường. Canary cũng tạo thêm connection pool, cache và background work.

Tính riêng:

- Replica cũ còn phục vụ traffic.
- Replica mới warm-up.
- Pod surge và terminating.
- Sidecar, worker và migration job.
- Consumer hoặc scheduled task có thể chạy ở cả hai fleet.

### 3.5. Batch và scheduled jobs

CronJob, consumer worker, export và maintenance job có thể dùng chung database/API quota với request path. Đưa tất cả caller vào cùng capacity model.

Nếu job được bảo đảm không chạy đồng thời với peak API traffic bằng scheduler/lock, ghi rõ cơ chế bảo đảm đó và kiểm thử nó. Không dựa trên giả định lịch chạy thường không trùng nhau.

## 4. Capacity local và resource budget per-instance

### 4.1. CPU

Đo CPU usage theo core, quota/throttling và CPU time theo operation. Request/limit trong Kubernetes ảnh hưởng scheduling và CPU time; chúng không trực tiếp cho biết service request rate.

Nếu CPU là bottleneck, capacity per-instance cần dựa trên CPU profile, container quota, runnable thread và latency. Nếu CPU thấp nhưng pool wait cao, tăng CPU limit thường không tăng capacity.

### 4.2. Heap, native và container memory

Một JVM process dùng heap, Metaspace, code cache, thread stack, direct buffer, JNI/native allocation và memory mapping. Xmx không phải toàn bộ container memory.

Capacity test phải kiểm tra:

- Heap after GC và allocation rate.
- Direct/mapped buffer pool.
- NMT categories nếu bật.
- RSS và cgroup memory.
- OOM/reclaim behavior.

Tăng replica nhân memory footprint. Tổng fleet memory phải tính cả sidecar và terminating overlap.

### 4.3. Thread và executor

Nếu mỗi Pod có T worker threads và peak là N_peak:

\[
T_{\text{fleet}} = T_{\text{per instance}} \times N_{\text{peak}}
\]

Cộng thêm JVM internal threads, monitoring agent và sidecar. Virtual threads không loại bỏ giới hạn downstream, socket, connection hoặc pending bytes.

### 4.4. File descriptor và socket

FD limit thường áp dụng theo process. Tuy nhiên tổng socket toàn fleet tác động tới remote server, NAT, conntrack và ephemeral ports.

Đo:

- Open FD và RLIMIT_NOFILE.
- Established, CLOSE_WAIT, TIME_WAIT và connection churn.
- Connection creation rate.
- Socket queue và remote endpoint.

Không coi per-process FD limit là global socket budget.

### 4.5. Queue và pending bytes

Nếu mỗi Pod có queue capacity Q và N_peak replica:

\[
Q_{\text{fleet}} = Q \times N_{\text{peak}}
\]

Count-only queue chưa đủ khi payload size biến động. Tính tổng pending bytes và thời gian queue wait. Queue không làm tăng service rate; nó chỉ hấp thụ burst trong một khoảng thời gian.

### 4.6. Local connection pool

Pool size per Pod nhân theo số replica. Nếu mỗi Pod có P connections:

\[
P_{\text{fleet}} = P \times N_{\text{peak}}
\]

Phải cộng API Pod, worker Pod, batch job và service khác cùng dùng backend.

## 5. Mô hình hóa fan-out tới downstream

### 5.1. Số call trên mỗi request

Một request service có thể:

- Gọi database một lần hoặc nhiều lần.
- Gọi nhiều HTTP dependency.
- Phát message.
- Đọc cache rồi fallback sang database.
- Gọi downstream song song hoặc tuần tự.

Với dependency j, f_j là số call trung bình tới dependency đó trên một request service. Nếu một phần request không gọi dependency, dùng tỷ lệ trung bình theo workload mix.

Ví dụ 40% request gọi API fraud một lần, 60% không gọi:

\[
f_{\text{fraud}} = 0.4 \times 1 + 0.6 \times 0 = 0.4
\]

Nếu 20% request gọi database hai lần và 80% gọi một lần:

\[
f_{\text{DB}} = 0.2 \times 2 + 0.8 \times 1 = 1.2
\]

Không dùng fan-out trung bình nếu workload có tenant/endpoint riêng với fan-out lớn hơn; cần tính theo class hoặc peak scenario.

### 5.2. Fan-out song song và tuần tự

Fan-out song song có thể làm request latency thấp hơn nhưng tăng concurrency đồng thời trên dependency. Fan-out tuần tự có thể giữ caller lâu hơn nhưng không nhất thiết tạo cùng lúc nhiều downstream operation.

Khi tính concurrency, dùng thời gian resource thực sự được giữ ở downstream và số operation đồng thời, không chỉ tổng latency end-to-end của request.

### 5.3. Weighted operation cost

Không phải mọi call có chi phí giống nhau. Một query lớn, export hoặc search có thể tiêu thụ nhiều CPU/connection time hơn một lookup nhỏ.

Có thể quy đổi thành cost unit:

\[
Cost_{\text{request}} = \sum_j f_j \times w_j
\]

Trong đó w_j là trọng số dựa trên tài nguyên đo được như connection-seconds, CPU-seconds, bytes hoặc quota unit. Chọn trọng số có thể giải thích và hiệu chỉnh bằng dữ liệu.

### 5.4. Retry và hedged request

Retry, hedge và speculative request làm số downstream call lớn hơn fan-out logic ban đầu. Nếu mỗi request retry tối đa r lần, worst-case call count có thể tăng nhiều lần; thực tế phụ thuộc retry policy và failure.

Tính cả:

- Retry attempt rate.
- Timeout và retry overlap.
- Hedged request còn chạy sau khi một response đã thắng.
- Cancellation có thật sự dừng operation loser không.

Retry budget phải nằm trong downstream budget, không cộng thêm ngoài mô hình.

## 6. Little's Law: quy đổi rate thành concurrency

Little's Law:

\[
L = \lambda W
\]

Trong đó:

- L là số operation trung bình đang ở trong hệ thống.
- λ là throughput ổn định, operation/giây.
- W là thời gian trung bình trong hệ thống, giây.

Với service request rate λ_service và dependency fan-out f_j:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

W_j là thời gian trung bình một call giữ resource tại dependency j. Nếu call chờ pool acquire trước khi có connection, cần tách pool wait khỏi thời gian giữ connection.

### 6.1. Ví dụ

Service nhận 500 request/giây. Mỗi request gọi database trung bình 1,2 lần. Một database call giữ connection trung bình 40 ms:

\[
L_{\text{DB}} = 500 \times 1.2 \times 0.040 = 24
\]

Theo mô hình ổn định, trung bình khoảng 24 database operations đang giữ connection. Đây là giá trị trung bình, không phải pool size đề xuất. Cần thêm tail latency, burst, transaction overlap và headroom.

### 6.2. Tính rate từ concurrency cap

Nếu database concurrency budget dành cho service là 120 và f_DB là 1,2, W_DB là 40 ms:

\[
\lambda_{\text{service}} \le
\frac{120}{1.2 \times 0.040}
= 2500\ requests/s
\]

Đây chỉ là giới hạn theo concurrency. Database có thể có RPS, CPU hoặc I/O cap thấp hơn.

### 6.3. Không dùng p99 thay cho W trung bình trong Little's Law

Little's Law dùng giá trị trung bình trong điều kiện ổn định. p95/p99 hữu ích để kiểm tra tail và chọn headroom, nhưng thay trực tiếp percentile vào công thức không còn là Little's Law chuẩn.

Để thiết kế an toàn, dùng mean occupancy cho phép tính cơ sở và dùng phân bố service time, burst, tail latency cùng stress test để đánh giá vùng xấu.

### 6.4. Queue wait và service time

Tách:

- Queue wait trước khi operation được xử lý.
- Pool acquire wait.
- Service time khi resource thực sự được sử dụng.
- End-to-end latency.

Nếu dùng end-to-end latency chứa queue wait để ước lượng connection occupancy, có thể phóng đại concurrency của connection. Đo đúng thời gian giữ resource.

## 7. Phân biệt downstream rate, concurrency và connection budget

### 7.1. Request rate budget

Nếu remote API cho phép R_j requests/second và mỗi service request tạo f_j calls:

\[
\lambda_{\text{service,max}} = \frac{R_j}{f_j}
\]

Rate limit bảo vệ số call theo thời gian. Nó không tự giới hạn số call đang chạy nếu response time tăng.

### 7.2. Concurrency budget

Nếu downstream chỉ chịu K_j operation đồng thời:

\[
\lambda_{\text{service,max}} =
\frac{K_j}{f_j \times W_j}
\]

Concurrency limit bảo vệ số operation đang giữ resource. Nó không bảo đảm RPS nếu service time giảm mạnh hoặc có burst.

### 7.3. Connection budget

Connection cap là số transport/database connections có thể mở. Nó không nhất thiết bằng số concurrent operation:

- HTTP/2 multiplex nhiều stream trên một TCP connection.
- Một database connection thường chỉ xử lý một transaction/operation tại một thời điểm theo driver/pool usage.
- Connection idle vẫn chiếm backend connection budget.
- Một request có thể giữ connection trong một phần thời gian, không phải toàn bộ request lifetime.

Đo connection occupancy, stream concurrency và pool pending riêng.

### 7.4. Byte throughput budget

Dependency có thể giới hạn bandwidth hoặc bytes/second. Nếu mỗi request chuyển trung bình b_j bytes:

\[
\lambda_{\text{service,max}} = \frac{B_j}{b_j}
\]

Trong đó B_j là byte throughput budget/second. Với streaming và payload skew, cần dùng distribution và hard max chứ không chỉ average.

### 7.5. Nhiều giới hạn cùng tồn tại

Capacity từ một dependency là giá trị nhỏ nhất của các ràng buộc:

\[
C_j = \min(
C_{\text{rate}},
C_{\text{concurrency}},
C_{\text{connections}},
C_{\text{bytes}},
C_{\text{CPU/I/O}})
\]

Chỉ tăng một loại quota không giúp nếu loại khác đã bão hòa.

## 8. Tính global downstream budget

### 8.1. Bắt đầu từ hard capacity

Lấy giới hạn thực tế của backend:

- Database max connections, CPU, query throughput và I/O.
- Remote API quota, concurrent request và rate limit.
- Broker throughput, partition/consumer capacity và unacked messages.
- Cache command rate, connection và memory budget.
- File/object store request rate và bandwidth.

Phân biệt hard limit, tested sustainable capacity và mức service được cấp.

### 8.2. Trừ reserve và workload khác

Global safe budget:

\[
B_{\text{service}} =
B_{\text{hard}} -
B_{\text{other callers}} -
B_{\text{reserve}}
\]

Reserve dành cho admin, monitoring, migration, failover, recovery, traffic burst và các caller chưa được đo đầy đủ.

Không dùng toàn bộ hard capacity của database cho một service. Database còn workload khác và cần headroom cho checkpoint, replication, maintenance hoặc query đặc biệt.

### 8.3. Tổng hợp nhiều caller

Nếu service A, B và C cùng dùng database:

\[
B_{\text{DB,total}} =
B_A + B_B + B_C + B_{\text{admin}} + B_{\text{background}}
\]

Mỗi service cần quota được thống nhất với owner của dependency. Autoscaling của một service không được tự ý chiếm quota của service khác.

### 8.4. Budget theo tenant hoặc class

Chia quota theo tenant tier, endpoint hoặc operation cost khi cần fairness. Một tenant có thể tạo nhiều fan-out hoặc query nặng hơn tenant khác.

Dùng weighted fair queue, per-tenant rate/concurrency cap và reserved capacity cho workload quan trọng. Tenant quota phải được tính global across replicas.

## 9. Kết hợp capacity per-instance với downstream budget

### 9.1. Công thức tổng thể

Với N_serving peak replica có thể nhận tải mới, capacity safe per-instance C_i và các dependency j:

\[
C_{\text{service,safe}} =
\min\left(
N_{\text{serving peak}} \times C_i,\;
\min_j C_{j,\text{service limit}}
\right)
\]

Trong đó C_j đã được quy đổi về service requests/second theo fan-out và loại budget tương ứng. N_serving peak là số replica có thể nhận tải mới; không cộng Pod đang drain vào local throughput capacity.

### 9.2. Phân biệt số instance phục vụ, N_peak và N_available

Ba số lượng phục vụ các phép tính khác nhau:

- N_serving peak: số replica có thể nhận tải mới đồng thời, ví dụ desired replicas cộng surge replica đã Ready.
- N_peak: tổng instance/process có thể còn giữ resource, gồm cả Pod Terminating, blue-green overlap và background workers.
- N_available: số replica còn có thể phục vụ sau node/zone failure.

N_serving peak dùng để tính local throughput. N_peak dùng để tính resource budget như memory, connection pool, thread và quota lease. N_available dùng để tính throughput trong failure scenario.

Ví dụ:

- HPA max: 12.
- Rollout surge: 3.
- Terminating overlap: 2.
- N_serving peak: 15.
- N_peak resource: 17.
- Sau khi mất một zone, chỉ còn 8 replica có thể phục vụ.

Global downstream quota vẫn giữ nguyên. Local fleet capacity bình thường được tính từ 15 replica có thể nhận tải mới; resource budget vẫn tính 17 process vì hai Pod Terminating còn có thể giữ connection/memory. Sau failure, local fleet capacity giảm còn 8 × C_i. Không tăng quota backend chỉ vì replica còn lại ít hơn; trước tiên kiểm tra dependency headroom và degraded mode.

### 9.3. N-1 capacity

Nếu cần duy trì SLO khi mất một node hoặc zone:

\[
N_{\text{surviving}} \times C_{\text{instance,safe}}
\ge C_{\text{required after failure}}
\]

Điều kiện này phải đúng đồng thời với downstream budget. Replica còn lại có thể xử lý đủ CPU nhưng không thể vượt global database quota.

### 9.4. Giới hạn service cuối cùng

Một service có thể bị giới hạn bởi:

- CPU capacity per-instance.
- Memory/GC hoặc thread saturation.
- Global DB concurrency.
- Remote API RPS quota.
- Broker throughput.
- Global pending byte budget.

Lấy giới hạn thấp nhất sau khi quy đổi về cùng đơn vị request rate. Nếu đơn vị khác nhau, giữ từng constraint và kiểm tra chúng cùng lúc thay vì so trực tiếp các con số.

## 10. Phân bổ global quota cho replica

### 10.1. Static quota theo peak instance count

Nếu global concurrency budget là B và số instance đỉnh là N_peak:

\[
C_{\text{per instance}} =
\left\lfloor \frac{B}{N_{\text{peak}}} \right\rfloor
\]

Phần dư được giữ làm reserve hoặc do coordinator cấp theo policy riêng. Không chia theo replica count hiện tại nếu HPA có thể scale cao hơn.

Ưu điểm:

- Không cần central coordination trên mỗi request.
- Tổng cap dễ dự đoán.
- Pod mới luôn có quota giới hạn.

Nhược điểm:

- Khi số Pod thấp, quota không dùng có thể bị lãng phí.
- Pod bận có thể hết permit trong khi Pod khác rảnh.
- Thay đổi HPA max hoặc rollout policy cần cập nhật quota.

### 10.2. Local token bucket không tự là global limit

Nếu mỗi Pod có local token bucket refill rate r và burst B:

\[
R_{\text{fleet}} \approx N_{\text{serving peak}} \times r
\]

\[
Burst_{\text{fleet}} \approx N_{\text{serving peak}} \times B
\]

Local limiter trên 10 replica đang nhận tải có thể cho phép gấp 10 lần refill và burst của một limiter đơn. Muốn global rate ổn định, phải chia quota theo N_serving peak hoặc phối hợp quota dùng chung.

### 10.3. Distributed semaphore

Distributed semaphore cấp permit chung cho mọi replica. Operation acquire trước khi gọi dependency và release khi operation thực sự kết thúc.

Cần xác định:

- Acquire timeout/deadline.
- Lease/owner identity.
- Release idempotency.
- Process crash và permit recovery.
- Network partition.
- Stale owner sau lease expiry.
- Fencing token hoặc idempotency ở downstream.

Lease hết hạn không tự dừng operation cũ. Nếu coordinator cấp lại permit trong khi operation cũ vẫn chạy, concurrency thực tế có thể vượt cap. Cần cancellation/deadline cho operation cũ và downstream phải kiểm tra fencing token nếu stale owner có thể tạo side effect.

### 10.4. Quota lease theo lô

Coordinator có thể cấp một batch permit cho từng Pod trong thời hạn ngắn. Pod dùng quota local mà không gọi central store mỗi request.

Ưu điểm:

- Giảm round trip tới coordinator.
- Tốt cho high-throughput admission.
- Coordinator kiểm soát tổng quota đã cấp.

Nhược điểm:

- Token chưa dùng bị giữ ở replica rảnh.
- Pod chết có thể giữ quota đến khi lease hết hạn.
- Lease expiry/renewal có thể gây overshoot nếu token cũ vẫn được dùng.

Dùng generation/fencing để vô hiệu lease cũ. Tổng lease chưa hết hạn đã cấp không được vượt global budget.

### 10.5. Central rate limiter

Global token bucket hoặc quota service có thể giữ refill rate và burst chung. Thiết kế cần nêu rõ:

- Atomicity và consistency cần thiết.
- Timeout khi gọi limiter.
- Fail-open hay fail-closed.
- Local fallback budget.
- Tenant fairness.
- Behavior khi coordinator mất kết nối.

Fail-open tăng availability nhưng có thể vượt backend cap. Fail-closed bảo vệ dependency nhưng có thể từ chối traffic khi limiter lỗi. Chọn policy theo risk và có giới hạn local emergency rõ ràng.

### 10.6. Shared proxy hoặc connection pool

Proxy/pool tập trung có thể gom connection demand từ nhiều replica. Nó tạo một điểm kiểm soát tổng nhưng cũng trở thành resource cần budget: CPU, memory, FD, socket, queue và HA capacity.

Không xem proxy là capacity vô hạn. Tính cả client-side pool, proxy-side pool và backend connection.

## 11. Rate limit, concurrency limit và queue phối hợp

### 11.1. Rate limit kiểm soát arrival

Rate limit bảo vệ số operation bắt đầu trong một cửa sổ thời gian. Chọn refill rate và burst dựa trên downstream capacity và traffic contract.

### 11.2. Concurrency limit bảo vệ operation đang chạy

Semaphore hoặc bulkhead giữ số operation đồng thời không vượt budget. Permit phải được release khi operation thật sự kết thúc, kể cả timeout/cancel/error.

### 11.3. Queue chỉ hấp thụ burst ngắn

Queue cần bounded theo count và bytes. Nếu arrival rate lâu dài lớn hơn service rate, queue sẽ đầy. Tăng queue không làm tăng capacity downstream.

### 11.4. Deadline và retry budget

Queue wait, pool acquire và downstream call phải nằm trong overall deadline. Không retry khi đã hết deadline hoặc khi retry làm vượt global budget.

### 11.5. Admission order

Một luồng admission có thể:

1. Kiểm tra global/service rate budget.
2. Kiểm tra tenant quota.
3. Kiểm tra queue/pending byte budget.
4. Acquire dependency concurrency permit.
5. Bắt đầu operation và ghi nhận owner.
6. Release permit và byte reservation trong mọi completion path.

Tránh acquire nhiều dependency permits theo thứ tự khác nhau ở các code path vì có thể tạo deadlock hoặc giữ permit trong lúc chờ permit khác. Nếu cần nhiều permit, xác định thứ tự acquire nhất quán hoặc dùng admission coordinator.

## 12. Worked example: capacity của service có database và HTTP dependency

Giả sử một service có workload mix cố định và các số đo sau:

| Tham số | Giá trị |
|---|---:|
| Sustainable capacity mỗi Pod | 100 request/s |
| HPA maxReplicas | 12 |
| maxSurge | 3 Pod |
| Terminating overlap budget | 2 Pod |
| Database hard concurrency | 240 connections |
| Reserve cho admin/replication | 40 |
| Reserve cho workload khác | 30 |
| Reserve recovery/headroom | 20 |
| Database budget cho service | 150 |
| DB calls trung bình/request | 1,2 |
| DB connection hold time trung bình | 50 ms |
| Database call-rate budget cho service | 1.600 calls/s |
| HTTP API rate budget cho service | 900 calls/s |
| HTTP calls trung bình/request | 0,6 |

Các số liệu là giả định để minh họa phép tính.

### 12.1. Số instance phục vụ và số instance giữ resource

\[
N_{\text{serving peak}} = 12 + 3 = 15
\]

\[
N_{\text{resource peak}} = 15 + 2 = 17
\]

Local fleet capacity:

\[
C_{\text{fleet,local}} = 15 \times 100 = 1500\ requests/s
\]

### 12.2. Database concurrency constraint

Với database budget 150 connections:

\[
\lambda_{\text{DB,concurrency}} \le
\frac{150}{1.2 \times 0.050}
= 2500\ requests/s
\]

Theo concurrency, database chưa phải constraint nhỏ nhất.

### 12.3. Database call-rate constraint

Database chỉ cấp 1.600 calls/s cho service:

\[
\lambda_{\text{DB,rate}} \le
\frac{1600}{1.2}
\approx 1333\ requests/s
\]

Rate budget chặt hơn concurrency budget.

### 12.4. HTTP API constraint

Remote API cấp 900 calls/s và mỗi request service tạo trung bình 0,6 call:

\[
\lambda_{\text{HTTP}} \le
\frac{900}{0.6}
= 1500\ requests/s
\]

### 12.5. Service capacity tổng hợp

\[
C_{\text{service}} =
\min(1500,\;2500,\;1333,\;1500)
= 1333\ requests/s
\]

Database call-rate là constraint chặt nhất trong ví dụ.

### 12.6. Đặt operating limit

Nếu chọn headroom minh họa 20% cho biến động workload:

\[
C_{\text{operating}} = 1333 \times 0.8
\approx 1066\ requests/s
\]

Global rate limiter của service nên giới hạn gần operating budget này, với burst phù hợp. Local per-Pod cap 100 request/s vẫn bảo vệ từng replica; global limiter ngăn tổng rate vượt downstream budget khi nhiều Pod cùng hoạt động.

### 12.7. Pool connection per Pod

Nếu mỗi process, kể cả Pod đang Terminating, có thể giữ pool tối đa 8 connections:

\[
P_{\text{fleet}} = 17 \times 8 = 136
\]

136 thấp hơn database service budget 150, còn 14 connections headroom. Pool size phải được tính với cả API replica, worker, migration và caller khác nếu họ dùng chung database.

### 12.8. Điều gì xảy ra khi scale-out?

Khi từ 6 lên 12 replica:

- Local fleet capacity tăng khi replica mới Ready và nhận tải.
- Tổng local pool connection tăng.
- Local token bucket tổng refill/burst tăng nếu không điều chỉnh.
- Global database và HTTP budget vẫn giữ nguyên.

Vì vậy HPA scale-out không tự làm global quota tăng. Nếu dependency là bottleneck, scale thêm Pod chỉ giúp service chia tải tốt hơn trong giới hạn quota; nó không tạo thêm database capacity.

## 13. Capacity khi replica count thay đổi

### 13.1. HPA scale-out

Khi replica tăng, local capacity tăng nhưng downstream budget không đổi. Global limiter phải giữ tổng offered load trong giới hạn đã cấp.

### 13.2. HPA scale-in

Khi replica giảm:

- Drain request và task.
- Release distributed permits.
- Đóng pool và socket.
- Hủy retry/timer.
- Trả quota lease hoặc chờ lease hết hạn.

Nếu quota lease chưa được thu hồi, replica còn lại có thể thiếu quota dù coordinator đã tính lại số Pod.

### 13.3. Rollout

Pod mới và cũ có thể cùng mở connection pool. Tính surge và terminating overlap vào connection budget. Dùng lazy pool initialization, warm-up có giới hạn và rollout batch nếu backend nhạy với connection storm.

### 13.4. Node/zone failure

Replica còn lại có thể nhận traffic dồn về nhưng global quota vẫn giữ nguyên. Nếu quota được chia tĩnh theo replica/zone, cần policy failover rõ ràng để chuyển phần quota của zone mất mà không cấp trùng.

### 13.5. Autoscaling không giải quyết mọi bottleneck

Nếu CPU của từng Pod bão hòa, scale-out có thể tăng fleet capacity. Nếu database hoặc remote API đã bão hòa, scale-out có thể tăng caller concurrency và làm dependency tệ hơn. HPA signal nên kết hợp queue, latency và dependency saturation, không chỉ CPU.

## 14. Observability cho capacity model

Theo dõi per-instance và aggregate cùng lúc:

| Nhóm | Per-instance | Fleet/downstream |
|---|---|---|
| Request | Offered, accepted, goodput, reject | Tổng rate và request mix |
| Latency | p50/p95/p99 | End-to-end và dependency latency |
| CPU | Usage, throttling, runnable threads | Total CPU và node pressure |
| Memory | Heap, direct, RSS | Tổng working set và headroom |
| Threads | Active/blocked/waiting | Tổng platform threads/PID |
| Queue | Depth, oldest age, pending bytes | Tổng queued work/bytes |
| DB pool | Active/idle/pending/acquire wait | Tổng connections và query rate |
| HTTP pool | Per-host active/pending | Tổng remote concurrency/RPS |
| Socket | State, churn, FD | Tổng connection, NAT/conntrack |
| Limiter | Local tokens/permits | Global quota, lease và rejection |

### 14.1. Configured bound và observed peak

Ghi riêng:

- Configured upper bound.
- Observed peak.
- Safe budget.
- Current usage.
- Headroom.

Observed peak thấp không chứng minh configured bound an toàn khi HPA hoặc rollout có thể tạo nhiều instance hơn.

### 14.2. Alert theo budget utilization

Với resource có safe budget B:

\[
U = \frac{R_{\text{observed}}}{B}
\]

Alert khi utilization tiến gần ngưỡng vận hành hoặc tốc độ tăng dự báo chạm hard limit trước khi scale/mitigation hoàn tất. Threshold tùy thời gian phản ứng và độ biến động của resource.

### 14.3. Metric limiter

Expose:

- Global rate limit và burst.
- Current token balance.
- Active global permits.
- Acquire wait và timeout.
- Lease allocated/expired/revoked.
- Permit leak/recovery count.
- Rejection theo dependency và tenant.

Nếu coordinator mất kết nối, ghi rõ local fallback quota và tổng overshoot tối đa có thể xảy ra.

## 15. Quy trình load test xác minh capacity

### 15.1. Test per-instance

1. Cố định một replica và workload mix.
2. Warm-up JVM, cache và connection pool.
3. Ramp offered load theo bậc.
4. Ghi goodput, p99, CPU, memory, queue và pool wait.
5. Xác định saturation knee.
6. Chọn sustainable capacity thấp hơn knee với headroom.

### 15.2. Test fleet

1. Chạy số replica đại diện.
2. Tăng HPA lên maxReplicas.
3. Xác minh tổng local pool/thread/queue.
4. Chạy rolling update với maxSurge.
5. Đo aggregate downstream rate/concurrency.
6. Xác minh global limiter giữ quota không đổi.

### 15.3. Test failure

Giả lập:

- Một Pod crash khi đang giữ permit.
- Limiter/coordinator mất kết nối.
- Database failover hoặc giảm connection budget.
- Remote API giảm rate limit.
- Một zone mất và traffic failover.
- Replica scale-in khi còn in-flight work.
- Lease hết hạn trong lúc operation cũ vẫn chạy.

Đo overshoot, rejection, recovery time, duplicate side effect và quota leak.

### 15.4. Test retry amplification

Khi downstream chậm hoặc lỗi, xác nhận retry budget không làm call rate vượt global cap. Test cả timeout đồng loạt và reconnect storm.

### 15.5. Test soak

Giữ workload gần operating point đủ lâu để phát hiện:

- Pool/permit leak.
- Queue hoặc pending bytes tăng.
- Connection churn.
- Direct memory và RSS tăng dần.
- Limiter state hoặc tenant cardinality tăng không giới hạn.

## 16. Các lỗi thường gặp

- **Nhân capacity per-Pod rồi coi là fleet capacity:** bỏ qua downstream budget.
- **Dùng replica hiện tại:** bỏ qua HPA max, surge và terminating overlap.
- **Tính N_peak cho throughput:** N_peak phục vụ resource budget; throughput sau failure cần N_available.
- **Dùng local rate limiter như global:** tổng refill/burst nhân theo replica.
- **Dùng connection count làm concurrency:** HTTP/2 stream và idle pool làm hai đại lượng khác nhau.
- **Dùng end-to-end latency cho connection hold time:** có thể tính sai Little's Law.
- **Dùng p99 như W trung bình:** percentile không phải mean trong công thức Little's Law.
- **Bỏ fan-out và retry:** downstream call rate cao hơn request rate.
- **Chỉ tính database:** remote API, broker, cache và object store cũng có budget.
- **Chia quota theo HPA max nhưng bỏ surge:** rollout có thể làm quota tổng vượt.
- **Lease expiry được coi là cancel:** operation cũ có thể vẫn chạy sau khi permit được cấp lại.
- **Tăng HPA khi dependency đã bão hòa:** tăng caller và connection demand.
- **Tăng pool để chữa throughput:** backend có thể đang giới hạn CPU/lock/I/O.
- **Không dành reserve:** admin, migration và failover mất capacity.
- **Không test scale-in:** permit, connection hoặc pending work bị rò rỉ.
- **Chỉ xem dashboard từng Pod:** fleet aggregate có thể vượt budget dù từng Pod xanh.

## 17. Checklist capacity và downstream budget

### Capacity per-instance

- [ ] Workload mix và payload distribution đại diện.
- [ ] SLO, goodput và error criteria được định nghĩa.
- [ ] Capacity đo qua ramp test và steady-state window.
- [ ] Saturation knee và headroom được xác định.
- [ ] CPU quota/throttling, heap, native/RSS và GC được đo.
- [ ] Thread, executor, queue và pending bytes có giới hạn.
- [ ] FD, socket và local pool có hard cap.

### Fleet instance count

- [ ] HPA maxReplicas được dùng trong peak model.
- [ ] Rolling maxSurge và terminating overlap được tính.
- [ ] Canary/blue-green và batch jobs được đưa vào.
- [ ] N_available sau node/zone failure được tính riêng.
- [ ] Total local pool/thread/memory/queue được cộng theo N_peak.

### Shared downstream

- [ ] Tất cả caller và workload dùng chung dependency đã được liệt kê.
- [ ] Hard capacity, tested capacity, other callers và reserve được phân biệt.
- [ ] Fan-out trung bình và worst-case được đo.
- [ ] Retry/hedge amplification được tính.
- [ ] RPS, concurrency, connections và byte throughput được tính riêng.
- [ ] Little's Law dùng mean service/hold time phù hợp.
- [ ] Global quota không tự nhân theo replica.
- [ ] Lease, fencing, cancellation và recovery semantics được xác định.

### Validation

- [ ] Đã test một replica và xác định sustainable capacity.
- [ ] Đã test fleet tại HPA max.
- [ ] Đã test rollout surge và terminating overlap.
- [ ] Đã test dependency degradation và limiter outage.
- [ ] Đã test scale-in, Pod crash và lease recovery.
- [ ] Aggregate metrics thể hiện usage, cap và headroom.
- [ ] Có runbook khi downstream budget gần cạn.

## 18. Quy trình ra quyết định capacity

**1. Đo capacity per-instance.** Dùng workload mix đại diện, xác định goodput cao nhất còn đạt SLO và chọn operating capacity có headroom.

**2. Tính peak instance count.** Cộng HPA max, rollout surge, terminating overlap, blue-green/canary và background workers có thể chạy đồng thời.

**3. Tính local fleet capacity.** Nhân safe capacity per-instance với N_serving peak; đồng thời cộng memory, thread, FD, socket, pool và queue budget theo N_peak vì Pod Terminating vẫn có thể giữ resource.

**4. Mô hình hóa downstream fan-out.** Tính số call trung bình/worst-case trên mỗi request và retry amplification.

**5. Tính downstream service limit.** Quy đổi RPS, concurrency, connection và byte budget về service request rate bằng fan-out và thời gian giữ resource.

**6. Trừ reserve.** Dành phần cho other callers, admin, migration, failover và recovery.

**7. Chọn global/local admission.** Dùng global rate limiter, distributed semaphore, quota lease hoặc static per-instance allocation dựa trên consistency và availability yêu cầu.

**8. Kiểm thử fleet.** Chạy HPA max, rollout, failover, scale-in và dependency degradation; xác nhận limiter không overshoot.

**9. Theo dõi và cập nhật.** Khi HPA, pool size, fan-out, timeout hoặc dependency quota thay đổi, tính lại capacity contract.

Capacity per-instance cho biết một replica có thể xử lý bao nhiêu việc; downstream budget cho biết toàn fleet được phép tạo bao nhiêu tải lên từng dependency. Sustainable service capacity là giới hạn nhỏ nhất sau khi quy đổi local throughput, fan-out, downstream rate/concurrency và headroom về cùng đơn vị. Giữ global quota độc lập với replica count, tính cả surge/terminating overlap và xác minh bằng load test ở quy mô fleet để scale-out không biến thành quá tải dependency.
