# CPU bão hòa và ảnh hưởng lên thời gian phản hồi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt CPU utilization cao với tình trạng CPU thực sự bão hòa.
- Giải thích vì sao hàng đợi công việc và thời gian phản hồi thường tăng nhanh khi nhu cầu CPU tiến gần năng lực xử lý.
- Nhận biết dấu hiệu bão hòa qua run queue, CPU throttling, CPU pressure, context switch và latency percentile.
- Phân biệt CPU bottleneck với nghẽn do I/O, lock, connection pool hoặc dependency.
- Thiết kế workload tăng dần để xác định ngưỡng bão hòa và hành vi khi quá tải.
- Đánh giá queue depth, backpressure, giới hạn tài nguyên và khả năng phục hồi sau khi tải giảm.

## 1. CPU bão hòa là gì?

CPU utilization cho biết tỷ lệ thời gian CPU được sử dụng trong một khoảng đo. CPU bão hòa xảy ra khi nhu cầu xử lý runnable work tiến sát hoặc vượt năng lực CPU có thể cung cấp, khiến công việc phải chờ được lập lịch hoặc bị giới hạn bởi quota. Ở trạng thái này, thêm request không nhất thiết làm throughput tăng tương ứng; thay vào đó, thời gian chờ và latency có thể tăng mạnh.

Không nên dùng một ngưỡng utilization duy nhất để kết luận bão hòa cho mọi hệ thống. CPU 90% có thể là trạng thái bình thường của một batch worker được thiết kế để dùng hết CPU, trong khi CPU 55% vẫn có thể gây latency cao nếu một core đơn lẻ hoặc một thread quan trọng bị nghẽn. Cần xem utilization cùng run queue, CPU throttling, số core khả dụng, latency và throughput.

Một số khái niệm cần phân biệt:

- **CPU utilization:** mức CPU đã được sử dụng trong cửa sổ đo.
- **CPU capacity:** năng lực CPU thực tế được cấp cho tiến trình hoặc workload, xét số core, quota, affinity và giới hạn nền tảng.
- **Runnable queue / run queue:** số tác vụ sẵn sàng chạy nhưng đang chờ CPU.
- **CPU throttling:** thời gian tiến trình/container bị hạn chế không được chạy do vượt quota.
- **CPU pressure:** mức độ tác vụ bị trì hoãn vì thiếu thời gian CPU.
- **CPU saturation:** trạng thái nhu cầu runnable work không được đáp ứng kịp, thường biểu hiện qua queueing, throttling hoặc pressure tăng cùng latency.

CPU bão hòa là một vấn đề về năng lực và hàng đợi. Khi hệ thống không xử lý kịp tốc độ công việc đến, request tích tụ, worker phải chờ và các timeout ở tầng trên có thể xuất hiện dù code nghiệp vụ không thay đổi.

## 2. Vì sao latency tăng nhanh khi CPU gần hết năng lực

### 2.1 Công việc phải chờ CPU

Một request thường cần CPU để parse dữ liệu, xác thực, chạy logic, serialize response, ghi log và xử lý callback. Nếu tất cả core phù hợp đều đang bận, request mới có thể nằm trong hàng đợi của runtime, thread scheduler hoặc hệ điều hành trước khi thực thi.

Khi tải còn thấp, phần lớn request được chạy gần như ngay sau khi đến. Khi tải tăng tới gần năng lực tối đa, chỉ một lượng công việc chờ nhỏ cũng có thể làm thời gian phản hồi tăng đáng kể. Nếu tải tiếp tục vượt năng lực, queue tăng liên tục cho tới khi hệ thống từ chối request, timeout hoặc cạn tài nguyên khác.

### 2.2 Mô hình hàng đợi minh họa

Với một mô hình hàng đợi đơn giản M/M/1, thời gian phản hồi trung bình có thể được biểu diễn:

\[
W = \frac{S}{1-\rho}
\]

Trong đó:

- `S` là thời gian phục vụ trung bình khi công việc thực sự được chạy.
- `ρ` là tỷ lệ tải so với năng lực phục vụ, nằm trong khoảng từ 0 đến 1 khi hệ thống ổn định.
- `W` là thời gian trung bình gồm cả chờ và phục vụ theo giả định của mô hình.

Mô hình này chỉ minh họa tính phi tuyến của queueing; hệ thống thực tế có nhiều core, nhiều hàng đợi, workload không đồng nhất và nhiều dependency. Tuy vậy, nó giúp thấy vì sao latency có thể tăng mạnh khi `ρ` tiến gần 1.

Ví dụ minh họa với thời gian phục vụ trung bình 20 ms:

| Mức tải so với năng lực (`ρ`) | Thời gian phản hồi theo mô hình |
| ---: | ---: |
| 50% | 40 ms |
| 70% | Khoảng 67 ms |
| 90% | 200 ms |
| 95% | 400 ms |
| 99% | 2.000 ms |

Đây không phải dự báo trực tiếp cho một API cụ thể. Nó cho thấy một hệ thống ít headroom có thể rất nhạy với biến động tải, thời gian phục vụ hoặc một tác vụ nền bất ngờ.

### 2.3 Queueing làm p95/p99 tăng trước khi throughput giảm

Throughput có thể vẫn ổn định trong khi latency p95/p99 đã tăng. Hệ thống còn hoàn tất được gần cùng số request mỗi giây, nhưng request phải chờ lâu hơn. Khi queue tiếp tục tăng, timeout và lỗi mới xuất hiện; throughput thành công có thể giảm sau đó.

Do đó, chỉ theo dõi CPU và throughput trung bình có thể bỏ lỡ giai đoạn đầu của bão hòa. Cần theo dõi đồng thời:

- Arrival rate và completion throughput.
- In-flight requests và queue depth.
- Queue wait time và service time.
- p50, p95, p99 latency.
- Timeout, rejected request và error rate.
- CPU utilization, run queue, throttling và CPU pressure.

## 3. Dấu hiệu nhận biết CPU saturation

Không có metric đơn lẻ nào đủ kết luận. Hãy tìm một nhóm tín hiệu có tương quan về thời gian.

| Tín hiệu | Dấu hiệu cần chú ý | Cách diễn giải |
| --- | --- | --- |
| CPU utilization | Nhiều core hoặc quota liên tục ở mức cao | Nhu cầu CPU có thể đang gần giới hạn. Cần xem theo từng core/container. |
| Run queue | Runnable task chờ CPU tăng và duy trì | Có nhiều công việc sẵn sàng chạy hơn năng lực scheduler đáp ứng. |
| CPU throttling | Container bị throttle thường xuyên hoặc thời gian throttle tăng | CPU limit/quota có thể đang giới hạn tiến trình. |
| CPU pressure | Thời gian tác vụ bị trì hoãn vì thiếu CPU tăng | Có thể thấy ảnh hưởng trực tiếp lên khả năng chạy công việc. |
| Context switch | Tăng mạnh cùng concurrency và latency | Có thể có quá nhiều thread/task cạnh tranh; cần xem thêm profile. |
| p95/p99 latency | Tăng khi arrival rate tăng, dù service time không đổi nhiều | Queue wait có thể đang chiếm phần lớn latency. |
| Queue depth | Tăng liên tục hoặc không giảm sau peak | Completion rate thấp hơn arrival rate trong khoảng quan sát. |
| Timeout/rejection | Tăng sau khi queue và latency tăng | Hệ thống đã chạm deadline hoặc giới hạn bảo vệ. |

### 3.1 Utilization cao nhưng chưa chắc bão hòa

Một batch job có thể dùng CPU cao và vẫn hoàn thành đúng thời hạn, không có queue chờ quan trọng. Trong trường hợp đó, CPU utilization cao là mục tiêu khai thác tài nguyên, không nhất thiết là sự cố reliability.

Ngược lại, utilization tổng của máy có thể ở mức vừa phải nhưng một core bị bão hòa do single-threaded event loop, lock hoặc CPU affinity. Dashboard chỉ hiển thị trung bình toàn node có thể che khuất nút thắt này.

### 3.2 CPU thấp nhưng latency vẫn cao

Latency cao không đồng nghĩa CPU bão hòa. Nếu CPU thấp nhưng request chờ lâu, hãy kiểm tra:

- I/O wait, disk latency hoặc network delay.
- Database lock, transaction contention hoặc query chậm.
- Connection pool hết kết nối hoặc chờ acquisition.
- Thread bị block trên lock, semaphore hoặc dependency.
- Rate limit, queue ở load balancer hoặc service mesh.
- Dependency bên ngoài không phản hồi.

Phân biệt đúng nguyên nhân giúp tránh tăng CPU hoặc replica mà không giải quyết bottleneck thực tế.

## 4. CPU quota và giới hạn trong container

Container có thể được cấp CPU theo quota hoặc giới hạn của orchestrator. Một container có thể bị throttle dù node vẫn còn CPU rảnh, vì quota riêng của container đã dùng hết trong chu kỳ scheduler.

Trong Kubernetes, các khái niệm thường gặp:

- **CPU request:** lượng CPU dùng để lập lịch và bảo đảm tương đối trong điều kiện tranh chấp.
- **CPU limit:** giới hạn CPU mà container được phép sử dụng theo cơ chế quota.
- **Throttling:** container bị tạm ngăn chạy khi đã tiêu thụ hết quota trong chu kỳ.

CPU limit thấp có thể làm latency tail tăng khi workload burst. Tăng limit có thể giảm throttling nhưng cũng cần xem capacity node và tổng quota của các workload. Bỏ limit hoàn toàn cũng không tự động giải quyết quá tải; nó có thể khiến một workload chiếm CPU của workload khác.

Khi phân tích container, cần xem CPU usage theo container, CPU limit, throttled periods/throttled time và CPU pressure. Không chỉ nhìn CPU node.

## 5. Từ CPU saturation tới cạn tài nguyên và queue growth

CPU bão hòa thường kéo theo các dạng tích tụ khác:

1. Worker xử lý chậm hơn tốc độ request đến.
2. Queue depth và số request in-flight tăng.
3. Request giữ connection, memory và thread lâu hơn.
4. Connection pool hoặc thread pool đạt giới hạn.
5. Client timeout rồi retry, làm arrival rate hiệu dụng tăng thêm.
6. Retry và queue tiếp tục làm hệ thống chịu áp lực cao hơn.

Đây là vòng khuếch đại quá tải. Một request timeout ở client không có nghĩa công việc phía server đã dừng; server có thể tiếp tục xử lý, trong khi client gửi lại. Nếu không có cancellation, deadline propagation và idempotency phù hợp, một thao tác logic có thể tiêu thụ tài nguyên nhiều lần.

### 5.1 Queue depth và queue age

Queue depth cho biết số công việc đang chờ tại một thời điểm. Queue age hoặc oldest-message age cho biết công việc cũ nhất đã chờ bao lâu. Hai chỉ số bổ sung cho nhau:

- Queue depth cao nhưng giảm nhanh có thể là burst ngắn đã được xử lý.
- Queue depth không quá lớn nhưng oldest age tăng có thể cho thấy một số công việc bị kẹt.
- Queue depth tăng liên tục trong khi completion throughput không đổi là dấu hiệu hệ thống không theo kịp arrival rate.

Với hệ thống message, theo dõi cả consumer lag, retry queue và dead-letter queue. Queue chính giảm về zero nhưng message bị chuyển sang DLQ không đồng nghĩa tất cả công việc đã hoàn tất đúng.

### 5.2 Backpressure và từ chối sớm

Khi hệ thống không còn headroom, tiếp tục nhận mọi request có thể làm queue tăng vô hạn. Backpressure giúp giới hạn tốc độ đầu vào hoặc báo cho upstream giảm tải. Một số biện pháp:

- Giới hạn queue capacity và thời gian chờ tối đa.
- Giới hạn concurrency theo dependency hoặc loại công việc.
- Từ chối sớm bằng phản hồi có thể retry sau hoặc mã quá tải rõ ràng.
- Dùng rate limit, admission control hoặc load shedding.
- Giảm công việc không thiết yếu, chẳng hạn tính năng gợi ý hoặc tác vụ nền có thể trì hoãn.
- Truyền deadline và hủy công việc không còn giá trị khi client đã bỏ request.

Backpressure cần có hợp đồng với upstream. Nếu chỉ từ chối nhưng client retry đồng loạt ngay lập tức, tải có thể quay lại thành một đợt burst lớn hơn. Retry cần backoff, jitter và giới hạn số lần.

## 6. Tác động lên thời gian phản hồi end-to-end

Latency người dùng nhìn thấy gồm nhiều phần:

```text
End-to-end latency
  = network / gateway wait
  + application queue wait
  + CPU processing time
  + dependency wait
  + serialization / response transfer
```

Khi CPU bão hòa, queue wait trong ứng dụng tăng; các thao tác CPU-bound cũng mất lâu hơn vì cạnh tranh. Nếu một request giữ thread trong lúc chờ CPU, dependency hoặc lock, thread pool có thể cạn và tạo thêm hàng đợi ở tầng trước.

Hãy phân rã latency theo trace span hoặc metric tương ứng. Nếu server processing time tăng cùng CPU throttling và run queue, CPU là giả thuyết mạnh. Nếu thời gian chờ database tăng nhưng CPU service thấp, bottleneck có thể nằm ở database hoặc connection pool.

### 6.1 Headroom và tail latency

Headroom là phần năng lực còn lại để hấp thụ biến động. Hệ thống chạy sát giới hạn có ít khả năng chịu burst, GC pause, batch job hoặc một dependency chậm. Không nên tối ưu chỉ để CPU trung bình luôn ở mức cao nhất; mục tiêu là đạt thông lượng cần thiết trong khi vẫn giữ latency, error rate và khả năng phục hồi trong SLO.

Tail latency đặc biệt quan trọng. Một số request có payload lớn hoặc đường xử lý đắt có thể chiếm CPU lâu, khiến các request nhỏ khác phải chờ. p50 có thể ổn định trong khi p99 tăng mạnh.

## 7. Thiết kế kiểm thử tìm ngưỡng CPU saturation

### 7.1 Chuẩn bị baseline

Trước khi tăng tải, ghi nhận:

- Phiên bản ứng dụng, cấu hình, số replica và tài nguyên CPU được cấp.
- Workload profile: arrival rate hoặc virtual users, payload mix, tỷ lệ đọc/ghi.
- CPU usage theo core/container, run queue, throttling và pressure.
- Queue depth, in-flight requests, throughput và latency percentile.
- Thread count, GC, memory, connection pool và dependency latency.
- SLI/SLO và điều kiện dừng đã được phê duyệt.

Generator phải có đủ năng lực tạo tải mục tiêu. Nếu load generator bão hòa trước hệ thống đích, kết quả không phản ánh ngưỡng CPU của dịch vụ.

### 7.2 Tăng tải theo từng nấc

Một quy trình có kiểm soát:

1. Chạy mức tải thấp để xác nhận baseline và tính đúng nghiệp vụ.
2. Tăng arrival rate hoặc concurrency theo từng nấc có thời gian giữ đủ để metric ổn định.
3. Ở mỗi nấc, ghi arrival rate, completion throughput, p95/p99, error rate, queue depth và CPU signals.
4. Xác định điểm throughput bắt đầu chững trong khi latency hoặc queue tăng nhanh.
5. Dừng tăng tải khi chạm điều kiện an toàn hoặc SLO đã định.
6. Giảm tải và quan sát queue drain, latency recovery và tài nguyên trở lại bình thường.
7. Lặp lại nếu cần để xác minh ngưỡng có thể tái hiện.

Open workload phù hợp khi nguồn yêu cầu thực tế tiếp tục gửi theo lịch bất kể response time. Closed workload phù hợp khi mô phỏng số người dùng cố định chờ phản hồi trước thao tác tiếp theo. Ghi rõ mô hình đã dùng vì closed workload có thể tự giảm tốc độ phát sinh yêu cầu khi hệ thống chậm.

### 7.3 Xác định ngưỡng và điều kiện dừng

Ngưỡng bão hòa không nên được xác định chỉ bằng một phần trăm CPU. Có thể xem xét tổ hợp:

- Throughput không tăng tương ứng với arrival rate.
- p95/p99 vượt SLO hoặc tăng nhanh giữa hai nấc tải.
- Run queue, throttling hoặc CPU pressure tăng kéo dài.
- Queue depth/age tăng và không tự giảm trong cửa sổ giữ tải.
- Timeout/rejection tăng hoặc thread/connection pool chạm giới hạn.
- Tính đúng nghiệp vụ bắt đầu suy giảm.

Điều kiện dừng phải được đặt trước khi chạy, ví dụ error rate, latency, queue age, memory, CPU pressure hoặc số instance bị ảnh hưởng vượt giới hạn được phê duyệt. Không tiếp tục tăng tải chỉ để tìm điểm sập nếu mục tiêu thử nghiệm đã đạt hoặc điều kiện dừng đã bị kích hoạt.

## 8. Công cụ quan sát CPU và queue trên Linux

Các công cụ sau có thể giúp thu thập bằng chứng. Tùy môi trường, quyền truy cập và package cài đặt mà một số lệnh có thể không có sẵn.

```bash
# Tổng quan CPU, run queue và load average
uptime
vmstat 1

# CPU theo từng core
mpstat -P ALL 1

# CPU và thread của từng process
pidstat -u -t 1

# Tiến trình tiêu thụ CPU theo thời gian
top -H -p <PID>

# Kiểm tra pressure stall information nếu kernel hỗ trợ
cat /proc/pressure/cpu
```

Một số điểm khi đọc:

- Load average gồm runnable task và một số task ở trạng thái uninterruptible sleep; không đồng nghĩa trực tiếp với CPU utilization.
- `vmstat` có thể hiển thị số runnable task và CPU time; đọc đúng cột theo phiên bản hệ thống.
- `mpstat -P ALL` giúp phát hiện một core bão hòa dù CPU tổng chưa cao.
- `pidstat -t` giúp xem thread nào dùng CPU, hữu ích khi một worker hoặc event loop là nút thắt.
- `/proc/pressure/cpu` cho biết mức stall do CPU pressure theo cửa sổ; không phải mọi kernel đều có PSI.

Trong container/Kubernetes, bổ sung metric CPU usage, limit, throttled periods/time, pod restart, node pressure và queue/latency ở cấp ứng dụng. Tên metric phụ thuộc hệ thống thu thập như cAdvisor hoặc Prometheus.

## 9. Tìm nguyên nhân trong ứng dụng

Khi đã có bằng chứng CPU bão hòa, cần xác định công việc nào tiêu thụ CPU và vì sao. Có thể dùng:

- CPU profile hoặc flame graph để tìm hàm chiếm nhiều CPU.
- Thread dump để xem luồng đang chạy, chờ lock hoặc tranh chấp.
- GC log và allocation profile để kiểm tra chi phí garbage collection.
- Trace để tìm request hoặc span có thời gian xử lý tăng.
- Metric theo endpoint, tenant, payload class và background job.

Các nguyên nhân phổ biến gồm:

- Thuật toán có độ phức tạp cao hoặc vòng lặp không giới hạn.
- Serialization/deserialization hoặc compression tốn CPU.
- Regex, parsing hoặc validation xử lý payload bất thường.
- Quá nhiều thread gây context switch và lock contention.
- GC hoạt động dày do allocation rate cao hoặc heap không phù hợp.
- Logging đồng bộ hoặc metric cardinality cao.
- Retry storm hoặc batch job tranh CPU với request quan trọng.
- Một partition/key nóng làm nhiều request tập trung vào cùng luồng xử lý.

Không kết luận rằng tăng số thread sẽ tăng throughput. Khi CPU đã bão hòa, thêm thread có thể tăng context switch, contention và bộ nhớ stack mà không tăng năng lực xử lý.

## 10. Ví dụ: API checkout bão hòa CPU

Giả sử API checkout chạy trên mỗi pod với giới hạn CPU cố định. Khi tải tăng từ 100 lên 250 request/giây, throughput tăng gần tương ứng. Ở mức 300 request/giây, throughput chỉ tăng nhẹ, p99 tăng mạnh và queue depth bắt đầu tích tụ.

Một nhóm metric minh họa:

| Arrival rate | Completion throughput | CPU usage | CPU throttling | p99 latency | Queue depth |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 RPS | 99 RPS | 35% | Gần 0 | 120 ms | 0–2 |
| 200 RPS | 198 RPS | 68% | Thấp | 180 ms | 1–5 |
| 250 RPS | 247 RPS | 86% | Tăng | 310 ms | 5–20 |
| 300 RPS | 252 RPS | 99% | Cao | 1.400 ms | 300–700 |

Số liệu chỉ minh họa. Tín hiệu quan trọng là arrival rate tiếp tục tăng nhưng throughput gần như chững, trong khi CPU throttling, p99 và queue depth tăng. Đây là bằng chứng phù hợp với giả thuyết CPU saturation.

Tiếp theo, đội kiểm thử nên:

1. Kiểm tra CPU theo core và thread để xác định công việc nóng.
2. Lấy CPU profile trong cửa sổ tải cao.
3. Đối chiếu GC, serialization, logging và retry.
4. Xem queue và worker pool có giới hạn hay đang giữ request quá lâu.
5. Thử một thay đổi có kiểm soát, ví dụ tối ưu hàm CPU-bound hoặc điều chỉnh quota phù hợp.
6. Chạy lại cùng workload và so sánh throughput, p99, queue, throttling và tính đúng nghiệp vụ.

Sau khi giảm tải, tiếp tục quan sát cho tới khi queue drain và p99 trở về vùng bình thường. Nếu latency vẫn cao dù CPU đã giảm, có thể backlog, connection pool hoặc dependency chưa phục hồi.

## 11. Hành vi cần xác minh khi quá tải

Một dịch vụ đáng tin cậy cần có hành vi xác định khi CPU gần bão hòa:

- Queue có giới hạn và có chính sách từ chối hoặc trì hoãn rõ ràng.
- Request có deadline; công việc hết hạn không tiếp tục tiêu thụ tài nguyên vô ích.
- Retry có backoff, jitter và giới hạn số lần.
- Tác vụ nền có thể giảm tốc hoặc nhường capacity cho luồng nghiệp vụ quan trọng.
- Tính năng không thiết yếu có thể suy giảm có kiểm soát.
- Hệ thống không tạo thread, connection hoặc queue không giới hạn.
- Sau khi tải giảm, backlog được xử lý trong thời gian dự kiến và SLI trở lại mục tiêu.

Kiểm tra cả correctness. Ví dụ, khi checkout bị từ chối do quá tải, không được giữ tồn kho hoặc tạo payment pending ngoài ý muốn. Một phản hồi `429` hoặc `503` có thể là hành vi bảo vệ đúng nếu hợp đồng quy định, nhưng cần xác minh client xử lý retry an toàn.

## 12. Những lỗi thường gặp khi đánh giá CPU saturation

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dùng CPU utilization tổng | Bỏ sót một core hoặc container bị bão hòa. | Xem theo core, process, container, run queue và throttling. |
| Coi CPU cao luôn là sự cố | Đánh giá sai batch workload được thiết kế để dùng CPU. | Đối chiếu SLO, queue, latency và deadline hoàn thành. |
| Coi CPU thấp là hệ thống còn capacity | Bỏ qua I/O, lock, pool hoặc dependency bottleneck. | Phân rã latency và kiểm tra thread/connection wait. |
| Chỉ đo throughput trung bình | Bỏ lỡ tail latency và queue growth. | Theo dõi p95/p99, queue depth/age và in-flight. |
| Tăng thread hoặc pool khi CPU đã bão hòa | Tăng context switch, contention và memory. | Xác định CPU demand và tối ưu công việc trước. |
| Tăng CPU limit mà không xem node capacity | Chuyển tranh chấp sang workload khác hoặc node. | Đánh giá capacity toàn node/cluster và QoS. |
| Không kiểm tra load generator | Nhầm generator bottleneck với giới hạn hệ thống đích. | Theo dõi tài nguyên và actual arrival rate của generator. |
| Kết thúc test ngay khi tải giảm | Bỏ qua backlog và thời gian phục hồi. | Theo dõi queue drain, SLI và dữ liệu đến khi ổn định. |

## 13. Checklist trước khi chấp nhận kết quả

- [ ] Workload profile, arrival rate/concurrency và payload mix được ghi rõ.
- [ ] Load generator đủ năng lực tạo tải mục tiêu.
- [ ] CPU usage được đo theo core, process/container và quota.
- [ ] Run queue, throttling hoặc CPU pressure được quan sát.
- [ ] Arrival rate, completion throughput, in-flight và queue depth/age được đối chiếu.
- [ ] p50/p95/p99, timeout, rejection và error rate được ghi nhận.
- [ ] Đã phân biệt CPU bottleneck với I/O, lock, connection pool và dependency wait.
- [ ] Ngưỡng tải được tìm bằng các nấc có kiểm soát và có điều kiện dừng.
- [ ] Queue, backpressure, retry và load shedding có hành vi xác định.
- [ ] Tính đúng nghiệp vụ được xác minh ở cả lúc quá tải và sau phục hồi.
- [ ] Sau khi giảm tải, backlog được xử lý và SLI trở lại mục tiêu.

## Kết luận

CPU bão hòa làm công việc phải chờ được lập lịch, khiến queue và thời gian phản hồi tăng nhanh khi nhu cầu tiến gần năng lực xử lý. Để nhận biết đúng, cần kết hợp utilization theo core/container với run queue, throttling, CPU pressure, throughput, queue depth và latency percentile. Kiểm thử tăng tải theo từng nấc, phân biệt CPU bottleneck với các dạng nghẽn khác, đồng thời xác minh backpressure, giới hạn queue và phục hồi sau khi tải giảm. Kết quả chỉ có ý nghĩa khi luồng nghiệp vụ vẫn đúng và SLI/SLO được đánh giá trong điều kiện đã ghi nhận.
