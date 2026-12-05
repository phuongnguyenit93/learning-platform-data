# CPU throttling và tác động lên độ trễ, GC và timeout

## Mục tiêu

JVM có thể dùng CPU hiệu quả khi chạy trực tiếp trên máy chủ nhưng phản hồi chậm rõ rệt khi được đưa vào container có CPU limit. Nguyên nhân thường gặp là CPU throttling: cgroup cho phép container dùng một ngân sách CPU trong mỗi chu kỳ, sau đó tạm ngừng các task trong cgroup khi ngân sách đã hết cho tới chu kỳ tiếp theo.

Throttling làm thời gian thực thi theo wall clock tăng dù lượng công việc CPU không đổi. Request có thể chạm deadline, GC có thể mất lâu hơn, timer callback có thể chạy muộn và queue có thể tích lũy. CPU usage trung bình đơn lẻ không đủ để giải thích các hiện tượng này.

Sau bài học, người học có thể:

- Phân biệt CPU request, CPU limit, CPU quota, CPU weight và cpuset.
- Giải thích quota/period của cgroup và cách task bị throttled.
- Đọc metric throttling trong cgroup v1/v2 và Kubernetes.
- Phân biệt CPU saturation, throttling và CPU pressure.
- Hiểu JVM container awareness và số processor JVM nhìn thấy.
- Giải thích tác động của throttling lên latency, GC và timeout.
- Đối chiếu metric cgroup, JVM, thread và request latency.
- Chọn biện pháp giảm throttling mà không tăng concurrency mù quáng.
- Thiết kế load test phản ánh CPU limit và replica topology thực tế.

Các ví dụ dùng Linux cgroup và Kubernetes. Tên file, metric và hành vi cụ thể phụ thuộc kernel, container runtime, kubelet, JDK và cấu hình cluster; cần xác minh trên môi trường đang chạy.

## 1. CPU throttling là gì?

CPU throttling là việc scheduler hạn chế thời gian CPU mà một cgroup được phép sử dụng trong một khoảng thời gian. Khi cgroup tiêu thụ hết quota của chu kỳ hiện tại, các task thuộc cgroup có thể bị tạm dừng cho tới khi quota được cấp lại.

Điều này khác với việc CPU luôn chạy ở tốc độ thấp. Container có thể chạy nhanh trên một hoặc nhiều CPU lúc đầu chu kỳ, dùng hết quota sớm, rồi bị throttled trong phần còn lại của chu kỳ.

~~~text
Một chu kỳ quota
|------------------------------------------------|
| Task được chạy | Quota hết | Bị throttled      |
| CPU available  |           | Chờ chu kỳ mới    |
|------------------------------------------------|
                 ^
                 quota exhausted
~~~

CPU throttling thường xuất hiện khi container có CPU limit. Nó có thể làm tăng latency ngay cả khi node chưa dùng hết toàn bộ CPU vật lý, vì quota được áp dụng theo cgroup và không tự động mượn toàn bộ CPU rảnh của node sau khi quota đã cạn.

## 2. CPU request và CPU limit trong Kubernetes

Kubernetes phân biệt request và limit:

| Thuộc tính | Ý nghĩa chính | Tác động |
| --- | --- | --- |
| CPU request | Lượng CPU được khai báo để scheduler đặt Pod và tính phân bổ tương đối khi tranh chấp | Ảnh hưởng scheduling và CPU shares/weight |
| CPU limit | Mức CPU tối đa container được phép tiêu thụ theo cấu hình runtime | Thường được thực thi bằng cgroup quota và có thể gây throttling |

Request không phải hard cap. Container có thể dùng vượt request khi node còn CPU capacity và không bị giới hạn bởi limit thấp hơn.

Limit là ngưỡng cứng theo thời gian. Nếu container cần nhiều CPU hơn quota trong một chu kỳ, task có thể bị throttled.

Ví dụ:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1"
~~~

Container yêu cầu 0,5 CPU để scheduler tính toán placement và có limit 1 CPU. Trong điều kiện bình thường nó có thể dùng tới khoảng một CPU theo quota; request không giới hạn usage ở 0,5 CPU.

## 3. CPU unit và millicore

Kubernetes biểu diễn CPU theo core hoặc millicore:

| Giá trị | CPU tương đương |
| --- | ---: |
| 100m | 0,1 core |
| 250m | 0,25 core |
| 500m | 0,5 core |
| 1000m | 1 core |
| 2000m | 2 core |

1000m tương đương một CPU logic theo cách Kubernetes biểu diễn resource. Đây là ngân sách thời gian CPU, không phải cam kết một core vật lý riêng biệt.

CPU limit 500m có nghĩa container được phép tiêu thụ tương đương nửa CPU liên tục trong dài hạn. Nó vẫn có thể chạy song song trên nhiều core trong một phần chu kỳ rồi bị throttled sớm hơn.

## 4. CFS quota và period

Trên Linux, CPU limit thường được thực thi qua CFS bandwidth control của scheduler fair class. Hai tham số cơ bản:

- quota: tổng thời gian CPU được cấp trong một period.
- period: độ dài chu kỳ cấp quota.

Số CPU tương đương được tính gần đúng:

\[
C_{\text{quota}} =
\frac{Q_{\text{microseconds}}}
{P_{\text{microseconds}}}
\]

Ví dụ quota 50.000 microsecond trong period 100.000 microsecond:

\[
C_{\text{quota}} =
\frac{50.000}{100.000} = 0,5
\]

Container có ngân sách tương đương 0,5 CPU trong dài hạn.

Period phổ biến thường là 100 ms nhưng có thể được cấu hình khác. Đừng hardcode giả định period; đọc cgroup thực tế.

## 5. Vì sao container có thể bị throttled dù CPU usage trung bình chưa cao?

Quota là ngân sách theo chu kỳ, không phải một giới hạn tốc độ mượt theo từng millisecond.

Giả sử container có quota tương đương 0,5 CPU trong period 100 ms. Hai thread có thể cùng chạy trên hai CPU trong khoảng 25 ms và tiêu thụ tổng cộng 50 ms CPU. Khi quota đã hết, cả cgroup có thể bị throttled trong phần còn lại của period.

~~~text
Period 100 ms, quota 50 ms CPU

Wall time: 0 ms              25 ms                         100 ms
             |----------------|------------------------------|
CPU 0        [---- chạy ------]
CPU 1        [---- chạy ------]
CPU budget   [ 25 ms + 25 ms = 50 ms ]
Tasks        [ runnable ]     [-------- throttled -----------]
~~~

Đây là ví dụ minh họa cho hai CPU chạy song song; chi tiết phân phối quota phụ thuộc kernel và cấu hình cgroup. Điểm chính là nhiều thread có thể tiêu thụ quota nhanh hơn thời gian wall clock.

Một dashboard chỉ hiển thị CPU trung bình trong một phút có thể che mất các đợt throttling ngắn xảy ra nhiều lần trong từng period.

## 6. Quota là ngân sách chung của cgroup

Các thread trong cùng cgroup cùng tiêu thụ ngân sách CPU của cgroup. Tăng số worker không tạo thêm quota.

Nếu container có 0,5 CPU limit nhưng chạy 16 worker CPU-bound:

- Nhiều worker có thể chạy song song trong một khoảng ngắn.
- Tổng CPU time tiêu thụ nhanh hơn.
- Cgroup có thể hết quota sớm.
- Nhiều task runnable cùng bị chờ.
- Context switching và contention có thể tăng.

Concurrency cao hơn có thể làm throughput không tăng nhưng latency và số period bị throttled tăng. Cần phân biệt số thread đang tồn tại với số thread thực sự có thể nhận CPU.

## 7. CPU limit, CPU weight và cpuset

Ba cơ chế này không giống nhau:

| Cơ chế | Vai trò |
| --- | --- |
| CPU quota/limit | Giới hạn tổng CPU time trong period |
| CPU weight/shares | Phân chia CPU tương đối khi nhiều cgroup tranh CPU |
| cpuset | Chỉ định CPU logic mà task được phép chạy |

CPU weight không phải hard cap. Khi node rảnh, cgroup có weight thấp vẫn có thể dùng nhiều CPU nếu không bị quota hoặc cpuset giới hạn.

cpuset giới hạn nơi task có thể chạy. Một container có thể có quota 2 CPU nhưng cpuset chỉ cho phép chạy trên một CPU logic; khi đó quota không đảm bảo có hai core chạy song song.

Đọc cả quota, weight và cpuset khi điều tra. Không suy ra toàn bộ CPU capacity từ một con số.

## 8. Cgroup v2: cpu.max

Trong cgroup v2, file cpu.max chứa quota và period:

~~~text
50000 100000
~~~

Giá trị trên minh họa quota 50.000 microsecond và period 100.000 microsecond, tương đương 0,5 CPU.

Nếu quota là max:

~~~text
max 100000
~~~

thì cgroup không có quota CPU tối đa ở cấp này; các giới hạn ở cgroup cha, cpuset và tranh chấp node vẫn có thể ảnh hưởng.

Trong container cgroup v2, các file thường được mount dưới /sys/fs/cgroup, nhưng đường dẫn thực tế có thể thay đổi theo namespace và runtime.

## 9. Cgroup v1: cpu.cfs_quota_us và cpu.cfs_period_us

Trong cgroup v1, các file thường gặp:

- cpu.cfs_quota_us: quota CPU tính bằng microsecond.
- cpu.cfs_period_us: period tính bằng microsecond.
- cpu.stat: thống kê period và throttling.
- cpu.shares: trọng số tương đối khi tranh CPU.

Ví dụ:

~~~text
cpu.cfs_quota_us = 50000
cpu.cfs_period_us = 100000
~~~

Tỷ lệ quota tương đương 0,5 CPU. Giá trị quota âm trong một số cấu hình cgroup v1 biểu thị không giới hạn ở cấp đó; xác minh semantics trên kernel đang dùng.

Đường dẫn controller cgroup v1 có thể nằm dưới /sys/fs/cgroup/cpu hoặc mount point khác. Không giả định một đường dẫn cố định trong mọi image.

## 10. Đọc metric throttling từ cgroup

Metric cgroup giúp xác nhận task có bị scheduler throttled hay không.

Trong cgroup v2, cpu.stat thường có các trường như:

~~~text
usage_usec 123456789
user_usec 100000000
system_usec 23456789
nr_periods 12000
nr_throttled 2400
throttled_usec 9876543
~~~

Các trường thường được hiểu:

- usage_usec: tổng CPU time đã dùng.
- user_usec: CPU time ở user mode.
- system_usec: CPU time ở kernel mode.
- nr_periods: số period đã được theo dõi.
- nr_throttled: số period có throttling.
- throttled_usec: thời gian throttling tích lũy theo accounting của kernel.

Trong cgroup v1, cpu.stat thường có nr_periods, nr_throttled và throttled_time. throttled_time thường được biểu diễn bằng nanosecond.

Tên field và đơn vị phụ thuộc cgroup version/kernel. Đọc header hoặc tài liệu của môi trường thực tế trước khi viết parser.

## 11. Đọc tỷ lệ period bị throttled đúng cách

Có thể tính tỷ lệ period có throttling trong một khoảng lấy mẫu:

\[
R_{\text{throttled periods}} =
\frac{\Delta nr_{\text{throttled}}}
{\Delta nr_{\text{periods}}}
\]

Ví dụ trong một cửa sổ, 200 period được ghi nhận và 80 period có throttling:

\[
R = \frac{80}{200} = 40\%
\]

Đây là tỷ lệ period có throttling, không phải tỷ lệ CPU capacity bị mất và cũng không phải phần trăm thời gian wall clock request bị chậm.

Không chuyển trực tiếp throttled_usec thành latency của request. Một cgroup có nhiều task có thể có accounting throttling khác với wall time của một request cụ thể.

Hãy so sánh delta của metric trong cùng cửa sổ với request latency, CPU usage và queueing.

## 12. CPU pressure và run queue

Cgroup v2 có thể cung cấp PSI qua cpu.pressure. PSI (Pressure Stall Information) phản ánh thời gian task bị trì hoãn vì thiếu tài nguyên CPU.

CPU pressure có thể tăng do:

- CPU quota throttling.
- Nhiều task runnable tranh CPU.
- Node có CPU contention.
- cpuset nhỏ so với số task cần chạy.

PSI bổ sung thông tin về thời gian bị stall, nhưng không thay thế cgroup throttling counters. Dùng cả hai để phân biệt quota exhaustion với contention trên node.

Nếu kernel hoặc container runtime không expose PSI trong namespace, cần lấy từ node hoặc nguồn telemetry khác.

## 13. Phân biệt CPU saturation, throttling và CPU pressure

| Hiện tượng | Dấu hiệu thường gặp | Hướng điều tra |
| --- | --- | --- |
| CPU saturation | CPU usage gần capacity có thể dùng | Profiling, throughput, runnable threads |
| Quota throttling | nr_throttled và throttled time tăng | CPU limit, quota/period, concurrency |
| Node contention | CPU usage có thể thấp hơn limit nhưng task chờ CPU | Node pressure, CPU weight, cpuset, PSI |
| Blocking I/O | Thread WAITING/BLOCKED hoặc socket wait | Dependency latency, pool wait, network |
| GC CPU pressure | GC CPU tăng và concurrent cycle kéo dài | Allocation rate, heap, GC workers, throttling |

Một request chậm không tự chứng minh CPU throttling. Cần đồng bộ timeline của request, cgroup metrics, JVM metrics và downstream latency.

## 14. CPU throttling làm tăng wall-clock latency

Một request có thể cần 40 ms CPU time nhưng mất 300 ms wall time vì:

- Chờ worker trong executor queue.
- Chạy được một phần rồi cgroup hết quota.
- Chờ tới period tiếp theo.
- Cạnh tranh CPU với thread khác trong cgroup.
- Chờ downstream hoặc lock.

CPU time và elapsed time trả lời hai câu hỏi khác nhau. Throttling làm giảm tốc độ tiến triển theo wall clock mà không nhất thiết làm tăng lượng CPU time cần cho thuật toán.

Nếu CPU-bound request có latency tăng đồng thời nr_throttled tăng, đó là tín hiệu mạnh cần kiểm tra quota. Nếu CPU time thấp và thread chủ yếu WAITING, cần điều tra blocking hoặc queue thay vì chỉ tăng CPU limit.

## 15. Tác động lên queue và Little's Law

Khi throttling làm service time tăng, số request đang nằm trong hệ thống tăng nếu arrival rate không đổi.

Little's Law:

\[
L = \lambda \times W
\]

Trong đó:

- L: số request trung bình đang chạy hoặc chờ.
- lambda: throughput vào hệ thống.
- W: thời gian trung bình trong hệ thống.

Ví dụ service nhận 100 request/giây:

| Thời gian trong hệ thống | Concurrency trung bình |
| ---: | ---: |
| 100 ms | 10 |
| 250 ms | 25 |
| 500 ms | 50 |
| 1 giây | 100 |

Nếu throttling kéo dài W từ 100 ms lên 500 ms, concurrency trung bình có thể tăng từ 10 lên 50 khi throughput đầu vào vẫn giữ 100 request/giây. Điều này làm queue, heap retention và connection usage tăng thêm.

Đó là vòng khuếch đại: CPU bị throttled, latency tăng, concurrency tăng, thêm work được giữ lại và hệ thống càng khó phục hồi.

## 16. Tác động lên Garbage Collection

GC cần CPU để:

- Mark object còn sống.
- Scan object graph.
- Copy hoặc evacuate object.
- Compact heap tùy collector.
- Thực hiện cleanup và bookkeeping.
- Chạy concurrent marking hoặc refinement.

Khi GC worker bị throttled, các phase cần CPU có thể kéo dài theo wall clock. Trong lúc đó ứng dụng vẫn có thể tiếp tục allocate ở các phase concurrent, khiến heap occupancy tăng nhanh hơn tốc độ GC thu hồi.

Không phải mọi GC pause đều do throttling. Heap pressure, allocation burst, fragmentation, promotion failure, safepoint và cấu hình collector cũng có thể gây pause dài.

## 17. Stop-the-world pause và throttling

Một số phase GC dừng application threads (stop-the-world). GC worker cần CPU để hoàn tất phase. Nếu cgroup hết quota trong lúc phase đang chạy, worker có thể phải chờ period tiếp theo.

Hệ quả:

- GC pause wall time tăng.
- Request đang chạy trên application threads bị dừng lâu hơn.
- Request deadline có thể hết trong pause.
- p99/p999 latency tăng dù throughput trung bình chưa giảm nhiều.

GC pause time là elapsed time, không phải chỉ CPU time của GC worker. Khi so sánh GC log với cgroup metrics, dùng cùng timeline và đơn vị.

## 18. Concurrent GC cũng bị ảnh hưởng

Concurrent GC chạy song song với application threads. Nếu GC không có đủ CPU:

- Marking hoặc refinement có thể chậm.
- Concurrent cycle có thể kéo dài.
- Application tiếp tục allocate trong khi GC tiến triển chậm.
- Free space có thể cạn trước khi collector hoàn tất phase cần thiết.
- Collector có thể phải dùng phase stop-the-world hoặc fallback tốn kém hơn.

Tăng số GC worker không phải luôn là giải pháp. Nhiều worker có thể tiêu thụ quota nhanh hơn và tranh CPU với application threads.

## 19. JVM container awareness

JVM cần biết giới hạn tài nguyên của container để chọn các giá trị mặc định phù hợp, ví dụ:

- Số processor khả dụng.
- Số GC worker.
- Kích thước hoặc số worker của một số executor nội bộ.
- Ergonomics liên quan đến CPU và memory.

Các phiên bản HotSpot hiện đại có hỗ trợ nhận biết container trên Linux. Hành vi phụ thuộc JDK version, vendor, cgroup version, runtime và các flag được bật/tắt.

Không giả định JVM luôn nhìn thấy CPU limit chính xác. Xác minh từ chính process:

~~~java
System.out.println(
    "availableProcessors=" + Runtime.getRuntime().availableProcessors()
);
~~~

Đối chiếu giá trị này với CPU quota, cpuset và cấu hình JVM. Nếu JVM cũ hoặc container support bị tắt, JVM có thể nhìn thấy số CPU của host thay vì capacity thực tế của container.

## 20. ActiveProcessorCount

HotSpot có flag -XX:ActiveProcessorCount để chỉ định số processor mà JVM dùng cho một số phép tính nội bộ và trả về qua availableProcessors().

Ví dụ:

~~~text
-XX:ActiveProcessorCount=2
~~~

Flag này có thể hữu ích khi JVM nhận diện CPU capacity không phù hợp hoặc khi muốn kiểm soát rõ số processor được dùng cho ergonomics.

Không đặt giá trị bằng cảm tính. Đối chiếu với quota, cpuset, workload và phiên bản JDK. ActiveProcessorCount không tăng CPU quota của container và không ngăn kernel throttling.

## 21. JVM thread pool và CPU quota

Ứng dụng thường tạo worker pool dựa trên availableProcessors(). Nếu JVM nhìn thấy nhiều CPU hơn quota thực tế, pool có thể lớn hơn mức hữu ích.

Ví dụ:

- Container có CPU limit 1 core.
- JVM nhìn thấy 8 processors do container awareness không hoạt động đúng.
- Ứng dụng tạo 8 hoặc nhiều worker CPU-bound.
- Tất cả worker cùng tranh một quota tương đương 1 CPU.

Tác động có thể là context switching, queueing, quota cạn sớm và latency tail tăng.

Rà soát:

- availableProcessors().
- Kích thước common ForkJoinPool.
- Executor do ứng dụng tự tạo.
- Parallel stream.
- Worker của framework.
- GC worker.
- Timer và scheduler threads.

Không giảm mọi thread xuống bằng số CPU. Blocking I/O và CPU-bound có nhu cầu khác nhau; hãy giới hạn theo resource mà từng pool tiêu thụ.

## 22. GC worker count và CPU quota

GC ergonomics thường dựa vào số processor JVM nhận diện. Các collector có thể có parallel worker và concurrent worker riêng.

Nếu JVM nhận diện sai CPU capacity:

- GC có thể tạo quá nhiều worker so với quota.
- Worker tranh CPU với application threads.
- Quota bị tiêu thụ sớm trong period.
- Pause hoặc concurrent cycle kéo dài.

Các flag như ParallelGCThreads và ConcGCThreads có thể điều chỉnh số worker ở một số collector. Không đặt chúng trước khi xác minh JVM đã nhận đúng processor count và đã đo GC phase thực tế.

Giảm GC worker có thể làm giảm contention nhưng cũng có thể kéo dài GC do thiếu parallelism. Tăng worker có thể rút ngắn phase khi CPU còn headroom nhưng làm throttling nặng hơn khi quota đã chặt.

## 23. Tác động lên timeout và deadline

Timeout thường được đo bằng elapsed wall-clock duration. Monotonic clock vẫn tiến trong khi thread bị throttled; do đó deadline có thể hết dù request chưa được cấp đủ CPU để hoàn tất.

Ví dụ:

- Request có deadline 200 ms.
- Request cần 50 ms CPU time.
- Cgroup chỉ cấp một phần CPU và throttling làm request mất 250 ms wall time.
- Deadline hết trước khi request hoàn tất.

Đây không phải lỗi của monotonic clock. Deadline phản ánh thời gian người dùng phải chờ, bao gồm thời gian hệ thống không thể cấp CPU.

## 24. Timer thread cũng có thể bị throttled

ScheduledExecutorService, timeout wheel và callback thường chạy trên thread thuộc cùng container/cgroup. Nếu cgroup hết quota, callback timeout có thể chạy muộn.

Điều này tạo ra hai hiện tượng:

- Deadline đã hết theo thời gian nhưng callback xử lý timeout chưa được scheduler chạy.
- Caller đã timeout ở tầng trên trong khi worker hoặc I/O operation phía dưới vẫn tiếp tục.

Timeout không bảo đảm cleanup xảy ra đúng thời điểm. Cancellation và resource release cần có ownership rõ ràng, và hệ thống phải đo cả timeout event lẫn thời điểm cleanup thực tế.

## 25. Timeout, retry và retry storm

CPU throttling có thể làm nhiều request vượt deadline cùng lúc. Client retry ngay lập tức sẽ tạo thêm CPU work và downstream calls.

Vòng lặp nguy hiểm:

~~~text
CPU throttling
      |
      v
Latency increases
      |
      v
Requests time out
      |
      v
Clients retry
      |
      v
More CPU and downstream work
      |
      +------> CPU throttling worsens
~~~

Biện pháp:

- Exponential backoff có jitter.
- Retry budget theo request và service.
- Không retry lỗi overload hoặc bulkhead rejection ngay lập tức.
- Giữ deadline end-to-end.
- Giới hạn concurrency và queue.
- Dùng circuit breaker khi dependency lỗi.

Không tăng retry count để bù cho CPU throttling. Điều đó thường khuếch đại overload.

## 26. CPU usage và throttling metrics trong Kubernetes

Các metric phổ biến từ cAdvisor/kubelet hoặc Prometheus có thể gồm:

| Metric | Ý nghĩa |
| --- | --- |
| container_cpu_usage_seconds_total | CPU time tích lũy của container |
| container_cpu_cfs_periods_total | Số CFS periods |
| container_cpu_cfs_throttled_periods_total | Số periods có throttling |
| container_cpu_cfs_throttled_seconds_total | Thời gian throttling tích lũy theo metric exporter |
| container_spec_cpu_quota | Quota được exporter báo cáo nếu có |
| container_spec_cpu_period | Period được exporter báo cáo nếu có |

Tên metric và khả năng export phụ thuộc cAdvisor, kubelet, runtime và phiên bản. Một số môi trường cgroup v2 có metric hoặc mapping khác.

CPU usage rate có thể tính từ delta của counter usage. Tỷ lệ throttled periods nên tính từ delta của hai counter period, không lấy giá trị tổng từ lúc container khởi động.

## 27. Vì sao kubectl top chưa đủ?

kubectl top pods hiển thị CPU/memory usage trung bình trong cửa sổ metric. Nó hữu ích để xem xu hướng nhưng thường không cho biết:

- Có bao nhiêu period bị throttled.
- Throttling xảy ra theo burst hay liên tục.
- Queue wait của từng executor.
- Thread nào runnable nhưng không được cấp CPU.
- GC pause nào trùng với throttling.
- CPU pressure của node.

Kết hợp kubectl top với cgroup stats, Prometheus, JVM metrics, GC logs và request latency.

## 28. Thu thập cgroup v2 metrics

Trong container có thể kiểm tra:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Không phải image hoặc runtime nào cũng mount đúng các file tại đường dẫn trên. Nếu không thấy, kiểm tra mount point và cgroup namespace của container; có thể cần quan sát từ node.

Lấy mẫu định kỳ và tính delta của counter. Không chỉ chụp một giá trị tuyệt đối rồi kết luận.

## 29. Thu thập cgroup v1 metrics

Trong cgroup v1, các đường dẫn có thể có dạng:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
cat /sys/fs/cgroup/cpu/cpu.shares
~~~

Đường dẫn có thể khác nếu controller được mount riêng hoặc dùng systemd hierarchy. Xác định đúng cgroup của container thay vì đọc nhầm cgroup root.

## 30. Kiểm tra cấu hình Pod

Dùng:

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl top pod <pod-name> -n <namespace> --containers
~~~

Kiểm tra:

- CPU request và limit của từng container.
- Số replica và rolling update surge.
- Node đang chạy Pod.
- Restart/OOM events và scheduling events.
- CPU usage cùng thời điểm latency tăng.
- HPA target và CPU utilization.

Không suy luận quota từ YAML alone nếu admission controller hoặc policy có thể mutate resource. Đối chiếu spec đang chạy và cgroup thực tế.

## 31. JVM metrics cần đối chiếu

Theo dõi:

- Process CPU usage.
- Thread count và runnable thread count.
- Executor active count, queue depth và rejection.
- GC pause duration/count.
- GC CPU time hoặc phase duration nếu có.
- Heap used/committed và allocation rate.
- Safepoint duration.
- Request p50/p95/p99 latency.
- Timeout, cancellation và retry count.

Một biểu đồ hữu ích đặt các tín hiệu theo cùng timeline:

~~~text
Thời gian       t0       t1       t2       t3
CPU throttling  thấp     tăng     cao      giảm
GC pause        bình     tăng     dài      bình
Queue depth     thấp     tăng     cao      giảm
p99 latency     thấp     tăng     cao      hồi phục
Timeouts        thấp     tăng     cao      giảm
~~~

Tương quan không tự chứng minh nhân quả, nhưng giúp khoanh vùng giai đoạn cần profiling hoặc load test.

## 32. GC logs và safepoint logs

Với HotSpot hỗ trợ unified logging, có thể bật log GC và safepoint theo cú pháp phù hợp JDK:

~~~text
-Xlog:gc*,safepoint
~~~

Kiểm tra tài liệu đúng phiên bản JDK vì cú pháp và tag log thay đổi theo phiên bản. Tránh bật log quá chi tiết lâu dài nếu overhead hoặc volume chưa được đánh giá.

Đọc:

- Pause duration.
- GC phase duration.
- Concurrent cycle duration.
- Time to safepoint.
- Allocation/promotion pressure.
- Humongous allocation hoặc evacuation failure nếu collector báo.

So sánh thời điểm pause/phase với cgroup throttling. Nếu GC phase kéo dài đúng lúc quota bị exhausted, CPU throttling có thể là một yếu tố góp phần.

## 33. Thread dump và JFR

Thread dump giúp phân biệt:

- RUNNABLE: thread có thể đang chạy hoặc sẵn sàng chạy; trạng thái này không chứng minh thread đang dùng CPU liên tục.
- BLOCKED: chờ monitor lock.
- WAITING/TIMED_WAITING: chờ condition, future, sleep hoặc I/O abstraction.

Thread dump không trực tiếp cho biết một thread runnable đã bị cgroup throttled bao lâu. Kết hợp với CPU pressure và cgroup metrics.

Java Flight Recorder có thể hỗ trợ phân tích CPU load, execution samples, thread scheduling, allocation và GC tùy event/version/configuration. JFR không thay thế cgroup counters; dùng cả hai để liên kết hành vi JVM với giới hạn OS.

## 34. Phân biệt throttling với GC pressure

GC pressure có thể làm CPU usage tăng và throttling xuất hiện. Ngược lại, throttling có thể làm GC tiến triển chậm và heap tăng. Hai hiện tượng có thể khuếch đại nhau.

Đặt câu hỏi theo trình tự:

1. Throttling có tăng trước khi latency và GC pause tăng không?
2. Allocation rate có tăng bất thường trước đó không?
3. GC worker có dùng gần hết quota không?
4. Thread runnable có tăng trong cùng cửa sổ không?
5. Heap occupancy có tăng do concurrent cycle chậm không?
6. Sau khi tăng CPU headroom trong test, latency/GC có cải thiện không?

Nếu GC pause cao nhưng throttling counters ổn định, điều tra heap, allocation, collector và safepoint trước.

## 35. Tác động của CPU limit quá thấp

Limit thấp có thể:

- Kéo dài latency p95/p99.
- Làm GC pause và concurrent cycle dài hơn.
- Làm timer và scheduled task chạy trễ.
- Tăng queue depth và in-flight requests.
- Làm timeout và retry tăng.
- Làm health check chậm, dẫn tới restart không cần thiết.
- Làm throughput thấp dù node còn CPU rảnh.

Tuy nhiên, limit thấp đôi khi được dùng để bảo vệ node hoặc đảm bảo fairness. Cần cân bằng SLA của workload với capacity cluster, không chỉ bỏ limit để làm một Pod nhanh hơn.

## 36. Tác động của CPU request quá thấp

CPU request quá thấp có thể khiến scheduler đặt quá nhiều Pod lên một node hoặc làm cgroup có weight thấp khi tranh CPU.

Khi node contention:

- Pod có thể không nhận đủ CPU dù không chạm hard limit riêng.
- Latency tăng.
- CPU pressure tăng.
- Scheduling và autoscaling có thể bị ảnh hưởng.

Request cần phản ánh nhu cầu CPU thực tế và headroom. Limit và request giải quyết vấn đề khác nhau; tăng request không tự sửa quota limit quá thấp.

## 37. Tác động của CPU limit quá cao hoặc không đặt limit

CPU limit cao hơn có thể giảm throttling nhưng cho phép một container chiếm nhiều CPU khi node có capacity. Điều này có thể ảnh hưởng tenant hoặc Pod khác.

Không đặt limit có thể giúp workload burst khi node rảnh, nhưng cần dựa trên policy cluster, node capacity và isolation model. Nếu nhiều Pod cùng không có limit, một workload CPU-bound có thể làm node contention tăng.

Đánh giá:

- SLA của service.
- CPU request và utilization profile.
- Node allocatable capacity.
- Số Pod tối đa cùng node.
- Priority và QoS policy.
- Tác động tới workload lân cận.

## 38. Điều chỉnh CPU request và limit

Quy trình:

1. Đo CPU usage và throttling qua peak traffic.
2. Xác định quota có bị cạn thường xuyên không.
3. Kiểm tra node CPU pressure và cpuset.
4. Xác định request có thấp hơn nhu cầu ổn định không.
5. Tính headroom cho GC, burst và background work.
6. Thay đổi limit/request theo từng bước.
7. Load test và theo dõi latency, GC, throughput, node contention.
8. Kiểm tra tác động tới Pod khác sau rollout.

Không tăng limit chỉ dựa trên một spike. Xem cả phân bố và thời gian kéo dài của throttling.

## 39. Giảm CPU work trước khi tăng quota

Tối ưu phần công việc CPU:

- Giảm serialization/deserialization dư thừa.
- Tránh copy payload nhiều lần.
- Dùng batch hợp lý thay vì vòng lặp gọi nhỏ.
- Giảm regex hoặc parsing tốn CPU.
- Cache kết quả phù hợp với freshness requirement.
- Tránh retry vô ích.
- Giảm fan-out và duplicate work.
- Dùng thuật toán có cost phù hợp với input size.
- Profile hot path trước khi tối ưu.

Tối ưu CPU work giúp giảm quota cần thiết và tăng khả năng chịu burst. Không tối ưu dựa trên giả định; dùng profiler và workload đại diện.

## 40. Điều chỉnh concurrency và executor

Nếu CPU quota nhỏ, nhiều worker CPU-bound có thể làm throttling tăng. Thử:

- Giảm worker CPU-bound.
- Tách CPU-bound khỏi blocking I/O.
- Giới hạn queue và admission.
- Đặt request deadline và bỏ task hết hạn.
- Giảm batch size nếu batch chiếm CPU dài.
- Dùng bounded parallelism cho fan-out.

Không giảm worker blocking I/O theo cùng tỷ lệ CPU một cách máy móc. Đo thread state và downstream wait để chọn cap phù hợp.

## 41. Điều chỉnh JVM và GC

Trước khi chỉnh GC:

1. Xác nhận JVM nhận đúng container CPU/memory.
2. Kiểm tra availableProcessors().
3. Kiểm tra GC collector và worker count.
4. Đối chiếu pause/concurrent phase với throttling.
5. Xem allocation rate và heap occupancy.

Sau đó mới thử:

- ActiveProcessorCount khi container detection sai hoặc cần override có chủ đích.
- ParallelGCThreads/ConcGCThreads nếu collector hỗ trợ và số worker đang không phù hợp.
- Heap sizing nếu GC frequency do heap quá nhỏ.
- Allocation reduction nếu churn cao.

Không giảm GC worker để chữa mọi pause dài. Nếu thiếu CPU headroom, giảm worker có thể làm GC chậm hơn; nếu quá nhiều worker tranh quota, giảm worker có thể giúp. Cần A/B test theo workload.

## 42. HPA và CPU throttling

Horizontal Pod Autoscaler có thể scale theo CPU utilization so với CPU request khi metric được cấu hình. Scale out có thể phân tán request và tăng tổng CPU capacity nếu cluster còn node capacity.

Nhưng HPA không phải lúc nào cũng giải quyết throttling:

- Scale có độ trễ; throttling có thể xảy ra trước khi Pod mới sẵn sàng.
- Nếu request/limit mỗi Pod quá thấp, mỗi Pod vẫn bị throttled.
- Nếu node hết CPU, Pod mới có thể pending hoặc làm contention tăng.
- CPU utilization có thể bị diễn giải theo request, không phải trực tiếp theo limit.
- Metric và target HPA có thể thiếu hoặc không phù hợp với workload.

Kết hợp HPA với cgroup throttling metrics, queue depth, request latency và saturation. Có thể cần scale theo custom metric hoặc concurrency thay vì CPU usage đơn lẻ.

## 43. Liveness và readiness probe dưới CPU pressure

CPU throttling có thể làm probe chạy muộn hoặc timeout. Nếu liveness probe quá chặt:

- Container bị restart dù process chưa deadlock.
- Restart làm mất cache và warm state.
- Traffic chuyển sang Pod khác, tăng tải trên các Pod còn lại.
- Sự cố có thể lan rộng thành restart loop.

Readiness probe nên phản ánh khả năng nhận traffic. Liveness probe nên phát hiện process thực sự không thể phục hồi, không chỉ phản ứng với một spike latency ngắn.

Đặt timeout/period/failureThreshold dựa trên startup, GC và CPU pressure thực tế. Tránh nới probe tới mức che giấu deadlock hoặc process treo.

## 44. CPU burst và cpu.max.burst

Một số kernel/cgroup configuration hỗ trợ burst allowance, cho phép cgroup tích lũy hoặc dùng thêm quota trong giới hạn nhất định. Khả năng này phụ thuộc kernel, cgroup version và runtime.

CPU burst có thể giúp hấp thụ spike ngắn nhưng không tạo thêm capacity liên tục. Nếu workload luôn vượt quota trung bình, throttling vẫn xuất hiện sau khi burst allowance cạn.

Không giả định Kubernetes hoặc runtime đã bật cpu.max.burst. Kiểm tra file cgroup và policy của cluster.

## 45. Load test phản ánh container limit

Load test trên laptop hoặc máy chủ không giới hạn CPU có thể che giấu throttling.

Test nên:

- Dùng cùng JDK/vendor với production.
- Dùng cùng cgroup version và container runtime nếu có thể.
- Áp CPU request/limit giống production.
- Dùng số replica và rolling surge tương đương.
- Tạo peak và burst traffic thực tế.
- Bao gồm GC allocation profile tương tự.
- Gọi dependency có latency thực tế hoặc mô phỏng có kiểm soát.
- Thu cgroup, JVM, queue và latency metrics.

Đo p50/p95/p99, throughput, timeout, throttled periods và GC pause. Chạy đủ lâu để thấy hành vi sau nhiều quota periods và GC cycles.

## 46. Ví dụ chẩn đoán theo timeline

Giả sử sau một lần rollout:

| Tín hiệu | Trước rollout | Sau rollout |
| --- | ---: | ---: |
| CPU limit | 2 cores | 1 core |
| p99 request | 180 ms | 900 ms |
| Throttled periods ratio | 3% | 55% |
| GC pause p99 | 45 ms | 160 ms |
| Queue depth peak | 12 | 140 |
| Timeout rate | 0,2% | 6% |

Các tín hiệu đồng thời tăng cho thấy CPU limit mới có thể là yếu tố chính. Tiếp tục xác minh:

1. Node có CPU pressure hay không.
2. Allocation rate có thay đổi do release mới không.
3. availableProcessors() và GC worker count có phù hợp không.
4. Downstream latency có tăng đồng thời không.
5. Rollback limit trong staging có làm latency hồi phục không.

Không kết luận chỉ từ bảng tương quan; cần controlled test hoặc canary thay đổi một yếu tố.

## 47. Runbook khi throttling tăng

1. Xác định Pod/container và thời điểm bắt đầu tăng latency.
2. Đọc CPU request/limit của container đang chạy.
3. Đọc cpu.max hoặc cfs quota/period.
4. Lấy delta nr_periods và nr_throttled.
5. Kiểm tra throttled time và CPU pressure.
6. So sánh CPU usage, runnable threads và executor queue.
7. So sánh GC pause/concurrent cycle và allocation rate.
8. Kiểm tra timeout, retry và liveness probe.
9. Kiểm tra node CPU contention và cpuset.
10. Thử giảm CPU work/concurrency hoặc tăng quota có kiểm soát.
11. Load test và theo dõi workload lân cận sau thay đổi.

Nếu throttling thấp nhưng latency cao, chuyển hướng điều tra sang I/O, lock contention, GC pressure không liên quan CPU hoặc downstream.

## 48. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi CPU request là hard cap | Hiểu sai giới hạn CPU | Phân biệt request với limit |
| Chỉ xem CPU trung bình | Bỏ lỡ throttling theo period | Đọc cgroup counters |
| Tăng thread để tăng throughput | Quota cạn nhanh hơn | Đo runnable threads và CPU budget |
| Tăng GC workers ngay lập tức | Thêm contention dưới quota chặt | Kiểm tra container awareness và profile |
| Dùng nanoTime để đo CPU usage | Nhầm elapsed với CPU time | Đối chiếu process/thread CPU metrics |
| Coi timeout là task đã dừng | Resource vẫn bị operation giữ | Cancellation và cleanup theo ownership |
| Retry ngay sau timeout | Khuếch đại overload | Backoff, jitter và retry budget |
| Tăng CPU limit mà không xem node | Làm workload khác thiếu CPU | Kiểm tra node headroom và fairness |
| Tin JVM luôn thấy đúng CPU limit | Ergonomics có thể chọn sai | Kiểm tra availableProcessors và JDK |
| Chỉ dùng kubectl top | Thiếu throttling counters | Kết hợp cgroup và JVM telemetry |
| Restart Pod khi probe chậm | Tạo restart storm | Thiết kế probe chịu được pressure hợp lý |
| Nhầm throttled-period ratio với CPU lost percent | Đọc sai mức độ ảnh hưởng | Diễn giải từng counter đúng semantics |

## 49. Checklist CPU throttling trong JVM/container

- [ ] Đã phân biệt CPU request và CPU limit.
- [ ] Đã đọc quota và period thực tế từ cgroup.
- [ ] Đã xác định cgroup v1 hay v2.
- [ ] Đã đọc throttled periods và throttled time theo delta.
- [ ] Không coi throttled-period ratio là phần trăm CPU bị mất.
- [ ] Đã kiểm tra CPU weight, cpuset và node pressure.
- [ ] Đã kiểm tra PSI nếu kernel expose.
- [ ] Đã xác minh JVM container awareness và availableProcessors().
- [ ] Đã kiểm tra executor, parallel stream và GC worker count.
- [ ] Đã đối chiếu request latency với GC pause và throttling timeline.
- [ ] Đã phân biệt elapsed time với thread/process CPU time.
- [ ] Timeout và retry dùng deadline tổng và retry budget.
- [ ] Cancellation không release resource trước khi operation dừng.
- [ ] Liveness/readiness probe chịu được CPU pressure hợp lý.
- [ ] Đã load test với CPU limit và replica topology gần production.
- [ ] Đã cân nhắc CPU work reduction trước khi tăng quota.
- [ ] Thay đổi request/limit có đánh giá node capacity và workload lân cận.
- [ ] Có dashboard và runbook cho throttling, GC, queue và timeout.

CPU throttling xảy ra khi cgroup tiêu thụ hết CPU quota trong period và phải chờ quota được cấp lại. Nó có thể kéo dài wall-clock latency, GC phase và timeout dù lượng CPU work của request không đổi. Muốn chẩn đoán cần đọc quota/period cùng throttled counters, CPU pressure, JVM processor count, GC logs, thread/queue metrics và request latency trên cùng timeline. CPU request ảnh hưởng scheduling và phân bổ tương đối; CPU limit thường tạo hard quota. Tăng thread hoặc GC worker không tạo thêm CPU capacity và có thể làm quota cạn nhanh hơn. Điều chỉnh cần cân bằng request/limit, container awareness, concurrency, CPU work, autoscaling và node headroom bằng load test có giới hạn container thực tế.
