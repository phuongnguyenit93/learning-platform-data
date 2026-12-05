# Tăng tải theo bước để xác định điểm bão hòa

## Mục tiêu

Step-load testing tăng tải theo từng nấc, giữ mỗi nấc đủ lâu để hệ thống ổn định và đo được phản ứng của ứng dụng. Phương pháp này giúp tìm mức tải cao nhất mà service vẫn đáp ứng SLO, nhận diện tài nguyên hoặc dependency trở thành bottleneck, và xác định vùng mà tăng thêm tải chỉ làm latency, queue hoặc lỗi xấu đi.

Điểm bão hòa không đơn giản là lúc CPU đạt 100%. Service có thể bão hòa vì connection pool, executor queue, database quota, file descriptor, memory, network hoặc downstream concurrency trong khi CPU vẫn thấp. Ngược lại, CPU có thể cao nhưng throughput vẫn tăng và latency vẫn trong SLO; khi đó service chưa nhất thiết vượt capacity đã cam kết.

Sau bài học, người học có thể:

- Thiết kế step-load profile có baseline, các nấc tải và plateau.
- Chọn mô hình open-loop hoặc closed-loop phù hợp.
- Đo offered, accepted và completed throughput riêng biệt.
- Theo dõi latency percentiles, queueing, rejection và resource budgets.
- Xác định saturation knee và capacity an toàn theo SLO.
- Phân biệt bottleneck của service, load generator và downstream.
- Ước lượng concurrency bằng Little's Law.
- Đo CPU, heap, GC, direct memory, thread, FD, socket, pool và disk.
- Kiểm tra capacity theo replica và tổng quota downstream.
- Lập lại thí nghiệm có thể so sánh và dùng kết quả để đặt load limits.

Ví dụ dùng một HTTP service chạy trong container. Ngưỡng tải, thời gian plateau và giới hạn tài nguyên phải lấy từ SLO, workload và môi trường thử nghiệm; không có một con số cố định phù hợp mọi service.

## 1. Step-load test là gì?

Step-load test tăng offered load theo các mức rời rạc. Ở mỗi mức, test giữ tải trong một khoảng thời gian để quan sát throughput, latency và tài nguyên.

~~~text
Offered load
  |
  |                         +-----------+
  |               +---------+           |
  |      +--------+                     |
  |  +---+                               
  +--+--------------------------------------> Time
     S1      S2       S3          S4
       plateau at each step
~~~

Ví dụ một profile minh họa:

| Giai đoạn | Offered load | Mục đích |
| --- | ---: | --- |
| Baseline | 50 req/s | Đo trạng thái ổn định ban đầu |
| Step 1 | 100 req/s | Quan sát tải thấp |
| Step 2 | 150 req/s | Đo khả năng tăng throughput |
| Step 3 | 200 req/s | Quan sát queue và latency |
| Step 4 | 250 req/s | Tiến gần vùng bão hòa |
| Step 5 | 300 req/s | Xác định giới hạn nếu test vẫn an toàn |

Các mức trên chỉ là ví dụ. Chọn step size theo capacity ước lượng và rủi ro; gần saturation nên dùng bước nhỏ hơn để xác định knee chính xác hơn.

## 2. Vì sao tăng tải theo bước?

Một ramp liên tục có thể đi qua saturation quá nhanh để quan sát. Step-load tạo plateau cho phép:

- JVM hoàn thành JIT compilation và warm-up.
- Cache đạt trạng thái gần ổn định.
- GC chạy qua một số chu kỳ.
- Queue thể hiện xu hướng tăng hoặc giảm.
- Connection pool và thread pool bộc lộ giới hạn.
- Downstream quota thể hiện phản ứng.
- Metric có đủ sample để tính percentile đáng tin cậy hơn.

Step-load cũng giúp so sánh từng mức tải trong cùng điều kiện. Tuy nhiên, mỗi plateau phải đủ dài; nếu quá ngắn, kết quả có thể chỉ phản ánh transient startup hoặc burst.

## 3. Phân biệt step-load, ramp test và spike test

| Kiểu test | Hình dạng tải | Câu hỏi chính |
| --- | --- | --- |
| Step-load | Tăng từng nấc, giữ plateau | Capacity tại mỗi mức và saturation knee ở đâu? |
| Ramp test | Tăng liên tục theo thời gian | Hệ thống phản ứng thế nào khi tải tăng đều? |
| Spike test | Tăng đột ngột rồi giữ/giảm | Burst có gây queue, timeout hoặc mất ổn định không? |
| Soak test | Giữ tải ổn định lâu | Có leak, drift, pool growth hoặc degradation theo thời gian không? |
| Stress test | Vượt capacity dự kiến có kiểm soát | Failure mode và recovery behavior là gì? |
| Breakpoint test | Tăng cho tới khi SLO hoặc giới hạn bị vi phạm | Ranh giới vận hành nằm ở đâu? |

Một chiến dịch capacity thường kết hợp baseline, step-load, stress và soak. Không dùng một spike ngắn để kết luận sustained capacity.

## 4. Xác định câu hỏi trước khi chạy

Trước khi tạo traffic, ghi rõ:

- Service/endpoint hoặc workload class cần đo.
- SLO latency và availability.
- Workload mix và payload size distribution.
- Offered load mục tiêu.
- Số replica, CPU/memory request/limit và cấu hình JVM.
- Dependency nào được gọi và quota tương ứng.
- Resource budget cần xác minh.
- Điều kiện dừng an toàn.
- Người chịu trách nhiệm quan sát test.

Không bắt đầu bằng câu hỏi chung chung “service chịu được bao nhiêu request?”. Một con số chỉ có ý nghĩa khi gắn với payload, endpoint mix, dependency, SLO và topology cụ thể.

## 5. Định nghĩa workload đại diện

Request khác nhau có cost khác nhau. Một GET nhỏ từ cache không tương đương POST lớn phải parse JSON, truy vấn database và gọi ba dependency.

Mô tả workload bằng:

- Tỷ lệ endpoint/operation.
- Request và response bytes.
- Payload size distribution.
- Cache hit/miss ratio.
- Read/write ratio.
- Fan-out tới downstream.
- Transaction duration.
- Authentication/serialization/compression.
- Think time hoặc arrival pattern nếu có.

Ghi lại seed và dữ liệu test để có thể lặp lại. Dùng payload và dataset đủ đại diện nhưng không chứa dữ liệu production nhạy cảm.

## 6. Chọn open-loop hay closed-loop

Hai mô hình phát tải tạo ra hành vi khác nhau:

| Mô hình | Cách phát request | Hệ quả |
| --- | --- | --- |
| Closed-loop | Client gửi request mới sau khi request trước hoàn tất | Khi service chậm, offered rate tự giảm |
| Open-loop | Client phát request theo lịch độc lập với thời gian phản hồi | Giữ được arrival rate mục tiêu khi service chậm |

Closed-loop phù hợp một số workload người dùng có số client đồng thời hữu hạn. Open-loop phù hợp kiểm tra arrival rate cố định, message ingestion hoặc API nhận traffic liên tục.

Không so sánh kết quả của hai mô hình như thể chúng có cùng semantics.

## 7. Coordinated omission

Closed-loop load generator có thể che latency tail. Khi service chậm, generator chờ response rồi mới gửi request tiếp theo; trong thời gian đó nó không ghi nhận các request đáng lẽ đã đến.

Hiện tượng này gọi là coordinated omission. Kết quả latency có thể trông tốt hơn thực tế dưới một arrival rate cố định.

Để giảm sai lệch:

- Dùng open-loop generator khi cần giữ offered rate.
- Dùng công cụ có correction cho coordinated omission nếu phù hợp.
- Ghi planned send time và actual send time.
- Báo cáo cả queueing delay ở generator và service.
- Không loại bỏ request bị timeout hoặc chưa hoàn tất khỏi thống kê.

## 8. Offered, accepted và completed throughput

Không gộp mọi request rate thành một con số:

- Offered: generator dự định gửi bao nhiêu request.
- Sent: generator thực sự phát đi bao nhiêu.
- Accepted: service nhận/admit bao nhiêu.
- Completed: service hoàn tất bao nhiêu.
- Rejected: service chủ động từ chối bao nhiêu.
- Failed/timed out: bao nhiêu request thất bại hoặc quá deadline.

Ở trạng thái ổn định, completed throughput có thể gần accepted throughput nếu không có backlog tăng. Khi queue tăng, accepted có thể cao hơn completed trong một thời gian nhưng hệ thống đang tích lũy công việc chưa xử lý.

Nếu offered 250 req/s nhưng generator chỉ gửi được 180 req/s, không thể kết luận service capacity là 180 req/s. Load generator hoặc mạng giữa generator và service có thể là bottleneck.

## 9. Chuẩn bị load generator

Load generator cũng là một hệ thống cần capacity:

- CPU đủ để tạo request, TLS và ghi kết quả.
- Network bandwidth đủ.
- File descriptor và ephemeral ports đủ.
- Thread/event loop không bị block.
- Không ghi log đồng bộ quá nhiều.
- Có thể phát đúng arrival schedule.
- Có metric về dropped/late scheduled sends.

Chạy generator trên máy riêng hoặc nhiều generator node khi cần. Đo generator CPU, memory, network, socket count và scheduled-versus-actual request rate.

Nếu generator đạt saturation trước service, kết quả test không hợp lệ cho mục tiêu xác định capacity service.

## 10. Baseline trước khi tăng tải

Chạy một mức tải thấp đã biết là an toàn để xác minh:

- Request mix đúng.
- Authentication và routing đúng.
- Dependency test hoạt động.
- Metric label/trace đúng.
- Latency histogram có sample.
- Load generator gửi đủ rate.
- Service không có lỗi cấu hình.

Ghi baseline cho CPU, heap, GC, threads, direct memory, connection pool, FD, sockets, queue và downstream latency.

Baseline cũng là điểm tham chiếu để nhận diện thay đổi khi tăng tải.

## 11. Warm-up trước khi đo plateau

JVM và service có transient khi mới khởi động:

- Class loading.
- JIT compilation.
- Cache population.
- Connection pool creation.
- TLS/session establishment.
- Lazy initialization.
- Initial GC cycles.

Không lấy toàn bộ thời gian warm-up làm steady-state result. Định nghĩa warm-up policy trước test, chẳng hạn bỏ qua một khoảng thời gian hoặc chờ các metric đạt trạng thái ổn định.

Không bỏ qua warm-up nếu startup latency là một phần SLO cần kiểm thử; khi đó đo riêng cold-start behavior.

## 12. Chọn step size

Step size quá lớn có thể bỏ qua saturation knee. Step size quá nhỏ làm test kéo dài và tạo nhiều lần chuyển trạng thái.

Một cách thực tế:

1. Dùng capacity estimate hoặc test trước để chọn vùng tải ban đầu.
2. Tăng 20-30% ở vùng còn xa saturation.
3. Khi p99, queue hoặc resource pressure bắt đầu đổi rõ, giảm bước còn 5-10%.
4. Giữ plateau ở mỗi mức.
5. Dừng khi SLO/guardrail bị vi phạm hoặc test đạt giới hạn an toàn.

Tỷ lệ chỉ là ví dụ cho cách chọn nấc. Chọn theo độ nhạy workload và độ chính xác cần thiết.

## 13. Chọn thời gian plateau

Plateau cần dài đủ để:

- Có đủ request samples cho latency percentiles.
- Queue đạt xu hướng rõ ràng.
- GC đi qua chu kỳ liên quan.
- Cache và pool đạt trạng thái đại diện.
- Metrics backend ghi nhận ổn định.

Plateau quá ngắn chỉ đo transient; plateau quá dài có thể tốn chi phí và tạo rủi ro nếu test vượt capacity.

Đối với mỗi step, ghi warm-up portion và measurement window riêng. Không trộn thời gian chuyển step vào steady-state measurement nếu mục tiêu là capacity ổn định.

## 14. Kiểm tra steady state

Một plateau có thể coi là ổn định khi các tín hiệu chính không có xu hướng tăng hoặc giảm kéo dài:

- Completed throughput gần như ổn định.
- Queue depth/age không tăng đều.
- In-flight count không drift liên tục.
- Latency distribution không tiếp tục xấu đi.
- Heap sau GC và retained memory không tăng bất thường.
- Connection pool và thread usage không tăng vô hạn.

CPU có thể dao động theo chu kỳ; không yêu cầu mọi gauge phẳng tuyệt đối. Tìm xu hướng và biến động trong phạm vi đã xác định.

## 15. Định nghĩa saturation point

Saturation point là vùng tải mà hệ thống không còn tăng completed throughput tương xứng với offered load, trong khi một hoặc nhiều chỉ báo chất lượng/capacity bắt đầu vượt ngưỡng.

Dấu hiệu thường gặp:

- Completed throughput đi ngang dù offered load tăng.
- p95/p99 tăng nhanh hoặc vượt SLO.
- Queue depth/age tăng liên tục.
- Rejection, timeout hoặc retry tăng.
- Một resource budget đạt cap.
- Downstream latency hoặc quota vượt ngưỡng.

Saturation knee là vùng chuyển từ tăng tải tương đối tuyến tính sang tăng latency/queue nhanh. Thường là một vùng, không phải một điểm toán học tuyệt đối.

## 16. Throughput và latency theo từng step

Ví dụ minh họa:

| Offered req/s | Completed req/s | p99 latency | Queue trend | Kết luận |
| ---: | ---: | ---: | --- | --- |
| 50 | 50 | 80 ms | Ổn định | Dư capacity |
| 100 | 100 | 95 ms | Ổn định | Dư capacity |
| 150 | 149 | 130 ms | Ổn định | Còn trong SLO |
| 200 | 198 | 210 ms | Nhích nhẹ | Gần knee |
| 250 | 205 | 620 ms | Tăng liên tục | Bão hòa |
| 300 | 207 | 1.4 s | Tăng nhanh | Quá tải |

Giả sử p99 SLO là 300 ms, mức 200 req/s vẫn có thể đạt SLO trong ví dụ này, còn 250 req/s không đạt. Capacity an toàn nên có headroom dưới vùng bão hòa, không đặt bằng throughput tối đa khi hệ thống đã mất ổn định.

## 17. Tính marginal throughput

Xem throughput tăng thêm khi offered load tăng:

\[
\Delta T = T_{i} - T_{i-1}
\]

Và efficiency của step:

\[
E_i = \frac{\Delta T}{\Delta O}
\]

Trong đó O là offered load và T là completed throughput.

Nếu offered tăng 50 req/s nhưng completed chỉ tăng 5 req/s, marginal efficiency giảm rõ. Nếu queue và latency đồng thời tăng, service đang tiến vào saturation.

Không dùng efficiency riêng lẻ; workload mix, caching và noise có thể làm throughput không tuyến tính ngay cả khi service chưa bão hòa.

## 18. Little's Law để kiểm tra concurrency

Little's Law:

\[
L = \lambda \times W
\]

Trong đó:

- L: số công việc trung bình trong hệ thống.
- lambda: throughput ổn định.
- W: thời gian trung bình trong hệ thống.

Ví dụ completed throughput 200 req/s và thời gian trung bình trong service 150 ms:

\[
L = 200 \times 0.15 = 30
\]

Trung bình khoảng 30 request đang ở trong hệ thống. Khi latency tăng lên 500 ms ở cùng throughput:

\[
L = 200 \times 0.5 = 100
\]

Concurrency trung bình tăng lên khoảng 100. Điều này có thể làm thread, buffer, heap và connection pressure tăng.

Little's Law áp dụng cho hệ thống ổn định với ranh giới và đơn vị nhất quán. Dùng throughput completed và thời gian nằm trong đúng ranh giới đang đo.

## 19. Queue growth là dấu hiệu mất cân bằng

Queue tăng khi arrival rate lớn hơn service rate trong khoảng thời gian quan sát:

\[
\frac{dQ}{dt} \approx \lambda_{\text{in}} - \mu_{\text{out}}
\]

Nếu queue tăng đều, plateau chưa đạt steady state. Một service có thể tạm thời chấp nhận nhiều request hơn completed throughput nhưng đang dùng queue để trì hoãn failure.

Theo dõi cả queue depth và queue age. Queue depth thấp nhưng item cũ vẫn tồn tại có thể cho thấy một số task bị kẹt; queue depth cao với age thấp có thể là burst đang được xử lý.

## 20. Latency percentiles và sample size

Báo cáo:

- p50: trải nghiệm trung vị.
- p90/p95: phần đuôi phổ biến.
- p99/p99.9: tail latency.
- Maximum: quan sát cực trị, nhạy với sample size.

Percentile ở mỗi step cần đủ sample và cùng cách tính. Một p99 từ 100 request có độ tin cậy hạn chế; không so sánh trực tiếp với p99 từ hàng triệu request như thể chính xác ngang nhau.

Ghi histogram buckets hoặc raw latency phù hợp để có thể tính lại. Tránh chỉ lấy average vì nó che tail latency.

## 21. Theo dõi CPU và throttling

CPU metrics:

- CPU cores consumed hoặc CPU time rate.
- Container CPU utilization.
- Process CPU.
- Runnable threads.
- CPU pressure.
- Cgroup throttled periods/time.

Nếu CPU đạt quota và throttling tăng, latency có thể tăng dù host còn CPU rảnh. Phân biệt service CPU saturation với quota throttling và node contention.

CPU cao nhưng throughput còn tăng và p99 trong SLO có thể là vùng tải hiệu quả. CPU không nên là tín hiệu duy nhất để tuyên bố saturation.

## 22. Theo dõi heap và GC

Theo dõi:

- Heap used/committed/max.
- Heap occupancy sau GC.
- Allocation rate.
- GC count và duration.
- Pause percentiles.
- Concurrent cycle duration.
- Promotion/old-generation trend.
- OOM và allocation failure.

Một step tải có thể làm allocation tăng trước khi heap used tăng. Nếu heap sau GC liên tục tăng qua các plateau, kiểm tra live set, cache, queue và retained request.

Không dùng heap used instantaneous làm đại diện duy nhất cho memory capacity.

## 23. Theo dõi off-heap và native memory

Trong mỗi step, đo:

- Direct buffer count/capacity/memory used.
- Pooled allocator active/reserved bytes.
- Mapped buffer bytes.
- Thread stack/native memory nếu có thể.
- RSS và cgroup memory current/max.

Heap có thể còn thấp trong khi direct buffer hoặc native memory đẩy container tới memory limit. Nếu chỉ nhìn heap, có thể bỏ qua nguyên nhân OOM kill.

Phân biệt active với reserved pool memory và tránh cộng trùng cùng allocation qua nhiều metric.

## 24. Theo dõi thread và executor

Theo dõi:

- Platform thread count.
- Virtual thread count nếu workload dùng virtual threads.
- Runnable/blocked/waiting distribution.
- Executor active workers.
- Queue depth và queue age.
- Rejection count.
- Task execution time.

Thread count tăng không tự chứng minh saturation. Quan trọng là worker utilization, queue wait, runnable backlog và resource mà task đang chờ.

Nếu executor queue tăng trong khi CPU thấp, có thể worker đang block I/O hoặc pool downstream. Nếu runnable threads tăng cùng CPU/throttling, có thể CPU scheduling là bottleneck.

## 25. Theo dõi file descriptor và socket

Theo dõi:

- Open FD count so với process limit.
- Socket count và TCP states.
- Connection creation/close rate.
- TIME_WAIT/CLOSE_WAIT trend.
- Accept queue và connection backlog.
- Ephemeral port usage nếu liên quan.

Tăng tải có thể làm socket count tăng theo concurrency. Nếu count không giảm sau khi tải giảm, kiểm tra connection lifecycle hoặc leak.

Không chỉ đo FD count; phân biệt file, pipe, eventfd và socket nếu cần xác định owner.

## 26. Theo dõi connection pool và downstream

Với JDBC/HTTP pool, đo:

- Active/idle/maximum connections.
- Pending acquisition.
- Acquisition latency.
- Connection hold duration.
- Timeout/rejection.
- Query hoặc downstream request latency.
- Downstream quota/429/503.

Nếu pool active đạt max và pending tăng, bottleneck có thể là pool hoặc downstream. Tăng pool chỉ hợp lý khi database/provider còn capacity và global connection budget cho phép.

## 27. Theo dõi disk và network

Disk:

- Read/write bytes per second.
- IOPS và latency.
- Queue depth.
- fsync/flush latency.
- Free bytes và inodes.

Network:

- Bytes/packets per second.
- RTT và retransmission.
- Connection establishment time.
- Socket send/receive queue.
- Remote dependency latency.

Đối chiếu application phase timing với OS metrics. CPU thấp và latency cao có thể do chờ network, disk, pool hoặc lock.

## 28. Resource budget theo từng nấc

Lập bảng cho mỗi plateau:

| Resource | Budget/cap | Metric đo | Guardrail |
| --- | --- | --- | --- |
| CPU | Container quota | CPU usage/throttling | Không vượt SLO latency |
| Heap | Xmx/heap budget | Used, post-GC, allocation | Không có trend tăng mất kiểm soát |
| Direct/native | Native budget | Buffer pool, RSS | Có headroom trước cgroup max |
| Threads | Pool/thread cap | Active, runnable, queue | Không tăng queue vô hạn |
| File descriptors | ulimit/process cap | Open FD | Còn reserve cho accept/log |
| Sockets | Connection budget | Active/TCP states | Không cạn port/FD |
| DB pool | Per-Pod/global cap | Active/pending/wait | Không vượt DB capacity |
| Queue | Count/byte cap | Depth/age/bytes | Backpressure/reject có kiểm soát |
| Disk | Ephemeral/storage budget | Used/free/inodes | Không chạm reserve |

Guardrail phải có ngưỡng định lượng trước khi test. Không đợi OOM hoặc FD exhaustion mới dừng.

## 29. Tổng budget theo replica

Resource local nhân theo số replica:

\[
B_{\text{total}} \approx
N_{\text{replicas}} \times B_{\text{per replica}}
\]

Ví dụ 8 replica, mỗi Pod có connection pool max 25:

\[
K_{\text{DB potential}} = 8 \times 25 = 200
\]

Tính thêm rollout surge, background workers, migration jobs và các service khác cùng database. Per-Pod cap an toàn chưa chắc tổng cap an toàn.

## 30. Fan-out làm tăng downstream load

Nếu mỗi request gọi F operation downstream và service nhận R request/s:

\[
\lambda_{\text{downstream}} \approx R \times F
\]

Nếu một request có fan-out 4 và service nhận 200 req/s, dependency có thể nhận khoảng 800 calls/s trước khi tính retry hoặc background traffic.

Trong step-load test, đo downstream request rate và concurrency riêng. Một service có thể chưa bão hòa CPU nhưng đã làm dependency bão hòa.

## 31. Capacity theo SLO, không theo crash point

Ba mức nên phân biệt:

- **Observed maximum**: mức cao nhất đã quan sát trong test.
- **Saturation capacity**: vùng bắt đầu mất hiệu quả hoặc vi phạm SLO/guardrail.
- **Safe operating capacity**: mức tải thấp hơn saturation, có headroom cho burst và biến động.

Không dùng mức tải ngay trước OOM làm production capacity. Capacity vận hành cần giữ SLO trong điều kiện tải và dependency đại diện.

## 32. Tính headroom

Headroom là phần capacity còn lại trước saturation:

\[
H = \frac{C_{\text{safe}} - L_{\text{current}}}
{C_{\text{safe}}}
\]

Trong đó C_safe là capacity đã xác minh theo SLO, L_current là tải hiện tại. Nếu safe capacity 200 req/s và tải hiện tại 150 req/s:

\[
H = \frac{200-150}{200}=25\%
\]

Headroom cần được đánh giá theo workload mix và bottleneck. 25% CPU headroom không đồng nghĩa 25% DB connection headroom.

## 33. Xác định saturation knee

Một cách thực hiện:

1. Vẽ offered load và completed throughput theo step.
2. Vẽ p95/p99 latency và SLO threshold.
3. Vẽ queue depth/age và rejection.
4. Vẽ CPU, throttling, GC, memory và pool metrics.
5. Tìm vùng completed throughput bắt đầu đi ngang.
6. Kiểm tra metric nào đổi trước hoặc cùng lúc với latency.
7. Lặp lại vùng gần knee với step nhỏ hơn.
8. Chạy plateau dài hơn để xác nhận không phải transient.

Knee có thể khác nhau theo endpoint mix, payload, replica count và dependency state. Ghi rõ điều kiện của từng kết quả.

## 34. Khi nhiều resource cùng bão hòa

Một sự cố có thể có chuỗi khuếch đại:

~~~text
DB latency increases
       |
       v
Connections held longer
       |
       v
Pool pending grows
       |
       v
Request lifetime increases
       |
       v
More in-flight payloads
       |
       v
Heap / GC pressure grows
       |
       v
CPU and latency worsen
~~~

Không nhất thiết chỉ có một bottleneck. Xác định tín hiệu khởi phát và các hiệu ứng thứ cấp bằng timeline, dependency metrics và controlled tests.

## 35. Step-load với autoscaling

HPA làm thay đổi số replica trong khi test. Ghi:

- Desired replicas.
- Ready replicas.
- Pending replicas.
- Pod startup/readiness time.
- CPU/memory request/limit.
- Node capacity.
- Downstream total concurrency.

Chạy hai loại thí nghiệm riêng:

- Fixed replica test để đo capacity của một topology cố định.
- Autoscaling test để đo phản ứng của toàn hệ thống khi replica thay đổi.

Không gộp kết quả nếu mục tiêu và topology khác nhau. HPA có thể scale chậm hơn tốc độ tăng tải; trong plateau ngắn, capacity mới có thể chưa sẵn sàng.

## 36. Chọn step profile cho fixed replicas

Fixed replica test hữu ích để so sánh:

- Một Pod với hai Pod.
- CPU limit khác nhau.
- Heap sizing khác nhau.
- Executor cap khác nhau.
- Connection pool cap khác nhau.

Giữ workload mix, dataset, dependency và generator constant. Thay đổi một biến chính giữa các run để hiểu tác động.

Ghi cả throughput per Pod và total throughput. Nếu tổng throughput tăng nhưng p99 xấu đi hoặc downstream quota bị chạm, thay đổi có thể không cải thiện capacity hữu ích.

## 37. Step profile cho autoscaling

Với autoscaling:

1. Bắt đầu từ minReplicas.
2. Tăng offered load theo từng nấc.
3. Giữ plateau đủ lâu cho metric, HPA và Pod startup.
4. Quan sát thời gian từ saturation signal tới ready capacity.
5. Kiểm tra downstream budget khi replica tăng.
6. Giảm tải theo bước và quan sát scale-down/stabilization.

Đo cả transient và steady state. Một hệ thống có thể đạt capacity cuối cùng nhưng vi phạm SLO trong khoảng scale-out delay.

## 38. Kiểm soát downstream trong test

Dùng dependency test có giới hạn rõ:

- Dataset và query mix đại diện.
- Connection cap tương đương production hoặc test target.
- Quota/rate limit đã biết.
- Latency profile có thể lặp lại.
- Không chia sẻ dependency không kiểm soát với workload khác.

Nếu dùng mock, ghi rõ phần nào không mô phỏng được: lock contention, query plan, network behavior, transaction, storage I/O hoặc quota thật.

Không để test vô tình gây sự cố cho production dependency. Dùng environment được phê duyệt và có giới hạn tải.

## 39. Điều kiện dừng test

Định nghĩa abort criteria trước khi chạy:

- Error/timeout rate vượt ngưỡng.
- p99 vượt ngưỡng an toàn trong thời gian quy định.
- Queue age/depth vượt cap.
- Memory headroom gần cgroup limit.
- FD/socket/connection pool gần hard limit.
- Disk free bytes/inodes dưới reserve.
- Downstream 429/503 hoặc latency vượt guardrail.
- Generator không còn phát đúng offered rate.

Khi abort:

1. Ngừng tăng tải.
2. Giảm offered load hoặc dừng generator theo runbook.
3. Giữ đủ telemetry để phân tích.
4. Xác nhận queue và in-flight work drain.
5. Kiểm tra service/dependency hồi phục trước lần chạy tiếp theo.

## 40. Ramp-down và recovery

Sau step cuối, giảm tải theo kế hoạch và quan sát:

- Queue có drain về baseline không?
- In-flight requests có kết thúc không?
- Connection pool trả connection về idle không?
- Heap sau GC có trở về vùng bình thường không?
- Direct allocator có giữ reserved capacity nhưng active giảm không?
- FD/socket count có giảm hợp lý không?
- Error và retry có tiếp tục tăng sau khi tải đã giảm không?

Recovery time là một phần của capacity behavior. Service không chỉ cần chịu tải; nó còn cần phục hồi mà không restart hoặc rò rỉ tài nguyên.

## 41. Soak test sau khi xác định knee

Sau step-load, chọn một mức dưới safe capacity và chạy dài hơn:

- Kiểm tra heap/live set drift.
- Kiểm tra direct/native retention.
- Kiểm tra FD/socket leak.
- Kiểm tra cache/queue growth.
- Kiểm tra pool churn và connection leak.
- Kiểm tra latency drift.
- Kiểm tra GC frequency thay đổi theo thời gian.

Step-load xác định phản ứng theo tải; soak test xác định vấn đề tích lũy theo thời gian. Hai loại test bổ sung cho nhau.

## 42. Phân tích kết quả theo step

Mỗi plateau nên lưu một record:

| Nhóm | Dữ liệu |
| --- | --- |
| Test setup | Run ID, build, config, topology, dataset |
| Offered load | Target rate, actual sent rate, request mix |
| Service result | Accepted/completed/rejected, errors |
| Latency | p50/p95/p99/p99.9, timeout |
| Queue | Depth, age, bytes, in-flight |
| CPU | Usage, throttling, runnable |
| Memory | Heap, post-GC, direct, RSS, cgroup |
| Runtime | GC pause, allocation, threads |
| OS | FD, sockets, disk, network |
| Dependency | Pool wait, downstream rate/latency/errors |
| Decision | Stable, near knee, saturated, aborted |

Lưu raw results và cấu hình test cùng timestamp. Một screenshot dashboard không đủ để tái tạo phân tích.

## 43. Ví dụ capacity decision

Giả sử các step cho kết quả:

| Offered req/s | Completed req/s | p99 | DB pending | CPU |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 100 | 90 ms | 0 | 35% |
| 150 | 150 | 120 ms | 0 | 48% |
| 200 | 199 | 180 ms | 2 | 65% |
| 225 | 218 | 290 ms | 12 | 74% |
| 250 | 220 | 700 ms | 45 | 76% |

Giả sử p99 SLO là 300 ms và DB pending threshold là 10. Step 225 req/s gần ngưỡng, còn 250 req/s bão hòa dù CPU chưa đạt 100%.

Kết luận ban đầu: bottleneck có khả năng liên quan database connection/concurrency hoặc query capacity. Cần xác minh DB latency, connection hold duration và pool wait trước khi tăng CPU hoặc thread.

Safe operating point có thể thấp hơn 225 req/s để chừa headroom; chọn margin theo burst và variability.

## 44. Phân biệt service bottleneck và downstream bottleneck

Nếu:

- CPU service thấp.
- Local queue hoặc pool pending tăng.
- Downstream latency/429/connection saturation tăng.

thì thêm replica có thể tăng tổng caller và làm downstream nặng hơn.

Nếu:

- CPU service cao.
- Downstream latency ổn định.
- Queue local tăng.
- Throughput per Pod tăng khi thêm replica.

thì scale service có thể giúp, miễn node và downstream còn headroom.

Kiểm tra per-replica và global limits trước khi quyết định.

## 45. Lặp lại test và kiểm soát biến

Để kết quả có thể so sánh:

- Giữ cùng build hoặc ghi rõ build khác nhau.
- Giữ cùng request mix và dataset.
- Giữ cùng replica topology nếu đo fixed capacity.
- Ghi CPU/memory limits và JVM flags.
- Ghi dependency version và quota.
- Dùng cùng generator mode và connection reuse policy.
- Chạy nhiều lần khi kết quả gần ngưỡng.
- Ghi environmental noise như node contention hoặc background jobs.

Nếu thay nhiều biến cùng lúc, không biết yếu tố nào làm capacity thay đổi.

## 46. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ nhìn CPU để xác định saturation | Bỏ lỡ pool/queue/downstream bottleneck | Theo dõi mọi resource budget |
| Dùng ramp quá nhanh | Bỏ qua plateau và knee | Giữ tải theo bước |
| Plateau quá ngắn | Đo transient thay steady state | Tách warm-up và measurement window |
| Closed-loop khi cần arrival rate cố định | Coordinated omission, offered rate tự giảm | Dùng open-loop hoặc correction |
| Không đo generator | Nhầm generator saturation với service | Theo dõi CPU/network/scheduled sends |
| Chỉ báo cáo average latency | Che tail latency | Báo p50/p95/p99 và sample count |
| Gộp sent với completed | Che backlog/rejection | Đo offered/accepted/completed riêng |
| Queue tăng nhưng vẫn gọi plateau ổn định | Bỏ qua công việc tích lũy | Xem queue slope và age |
| Không tính fan-out | Đánh giá thấp downstream load | Tính calls/request và retry |
| Không tính rollout surge | Vượt DB connection budget | Dùng peak concurrent replica count |
| Tăng thread pool để chữa I/O | Tăng waiter và memory retention | Xác định resource đang chờ |
| Chạy stress không có abort criteria | Làm test environment/dependency sập | Đặt guardrail và stop procedure |
| Dùng một lần chạy làm capacity chuẩn | Kết quả bị ảnh hưởng bởi noise | Lặp lại và ghi điều kiện |
| Lấy crash point làm production capacity | Không còn headroom | Chọn safe capacity dưới saturation |

## 47. Runbook thực hiện step-load test

1. Chốt SLO, workload mix, topology và dependency budget.
2. Kiểm tra load generator có đủ capacity.
3. Xác minh dashboard, histogram và alert hoạt động.
4. Chạy baseline và warm-up.
5. Tăng offered load theo step đã định.
6. Giữ plateau, tách warm-up khỏi measurement window.
7. Ghi offered/sent/accepted/completed/rejected.
8. Theo dõi latency, queue, CPU, memory, threads, FD, sockets, pools và downstream.
9. Giảm step size gần saturation knee.
10. Dừng khi SLO hoặc guardrail bị vi phạm.
11. Ramp-down và xác nhận recovery.
12. Lưu cấu hình, raw result, metric và kết luận.

## 48. Runbook phân tích khi throughput đi ngang

1. Xác nhận generator vẫn phát đủ offered rate.
2. So sánh accepted với completed throughput.
3. Xem queue depth, age và slope.
4. Xác định resource budget chạm ngưỡng đầu tiên.
5. Kiểm tra CPU/throttling, GC và memory.
6. Kiểm tra executor, thread, FD và socket.
7. Kiểm tra connection pool và downstream quota/latency.
8. Tính tổng fan-out và concurrency theo replica.
9. Chạy test cô lập dependency hoặc thay đổi một biến.
10. Xác định safe capacity và headroom, không chỉ observed maximum.

## 49. Checklist xác định saturation point

- [ ] Câu hỏi test và SLO được định nghĩa trước.
- [ ] Workload mix/payload đại diện và có thể lặp lại.
- [ ] Open-loop/closed-loop được chọn có chủ đích.
- [ ] Coordinated omission được kiểm soát.
- [ ] Load generator có headroom và được monitor.
- [ ] Có baseline và warm-up policy.
- [ ] Step size giảm khi tiến gần saturation.
- [ ] Mỗi step có plateau và measurement window rõ.
- [ ] Offered, sent, accepted, completed và rejected được tách riêng.
- [ ] Latency percentiles đi kèm sample count.
- [ ] Queue depth, age, bytes và slope được đo.
- [ ] CPU, throttling, heap, GC và direct/native được đo.
- [ ] Thread/executor, FD/socket và connection pool được đo.
- [ ] Disk, network và downstream latency/quota được đo.
- [ ] Tổng connection/concurrency tính theo replica, fan-out và surge.
- [ ] Abort criteria và ramp-down procedure được chuẩn bị.
- [ ] Saturation knee được xác nhận bằng step nhỏ và plateau dài hơn.
- [ ] Safe operating capacity có headroom dưới saturation.
- [ ] Recovery sau giảm tải được xác minh.
- [ ] Kết quả, config, raw data và điều kiện môi trường được lưu.

Step-load testing xác định điểm bão hòa bằng cách tăng offered load theo từng nấc, giữ plateau và quan sát throughput, latency, queue cùng resource budgets. Điểm quan trọng là tách offered, accepted và completed throughput; nếu queue tăng hoặc generator không phát đủ tải, kết quả dễ bị diễn giải sai. Saturation thường xuất hiện khi completed throughput đi ngang trong khi tail latency, queue age, rejection hoặc một giới hạn CPU, memory, thread, FD, pool hay downstream xấu đi. Dùng open-loop khi cần giữ arrival rate, kiểm soát coordinated omission, xác minh generator và tính tổng downstream load theo replica/fan-out. Capacity vận hành phải nằm dưới saturation knee với headroom phù hợp SLO, sau đó được xác nhận bằng ramp-down và soak test.
