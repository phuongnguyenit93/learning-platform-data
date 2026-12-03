# Mức sử dụng CPU, thời gian CPU và thời gian chờ

Khi một chương trình phản hồi chậm, nhìn vào phần trăm CPU đơn lẻ thường chưa đủ để biết nguyên nhân. CPU có thể đang bận tính toán, thread có thể đang chờ được scheduler cấp CPU, request có thể đang chờ đọc dữ liệu, chờ lock hoặc nằm trong queue trước khi được xử lý. Một process cũng có thể tiêu thụ nhiều CPU time trong một khoảng wall-clock ngắn nếu nhiều thread chạy song song. Muốn hiểu runtime đang làm gì, cần phân biệt **mức sử dụng CPU (CPU utilization)**, **thời gian CPU (CPU time)** và **thời gian chờ (wait time)**, đồng thời xác định rõ phạm vi đo.

Bài thuộc chương **Quan sát runtime** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích cách các hệ thống đo CPU và thời gian, cách phân loại các dạng chờ, cách đọc số liệu theo process/thread/container/host và cách kết hợp metrics, tracing, profiling để xác định bottleneck.

Sau bài học, bạn có thể:

- Phân biệt CPU utilization, CPU time và wall-clock time.
- Hiểu user CPU time và system CPU time.
- Tính mức sử dụng CPU từ counter tích lũy theo một khoảng đo.
- Giải thích vì sao CPU time của process đa luồng có thể lớn hơn wall-clock time.
- Phân biệt runnable wait, I/O wait, lock wait, queue wait, sleep và CPU throttling.
- Tránh nhầm host iowait với thời gian một process chờ I/O.
- Đọc số liệu CPU ở phạm vi thread, process, container, host và service.
- Kết hợp CPU profile, off-CPU profile, runtime metrics và distributed tracing.
- Nhận diện CPU saturation, scheduler contention, dependency latency và giới hạn quota.
- Thiết kế phép đo có khoảng thời gian, đơn vị và phạm vi rõ ràng.

## 1. Ba câu hỏi khác nhau

| Chỉ số | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **CPU utilization** | Trong khoảng đo, CPU capacity được sử dụng ở mức nào? | Một core bận 80% trong 10 giây |
| **CPU time** | CPU đã thực sự chạy process/thread trong bao lâu? | Process tích lũy 3,2 giây CPU time |
| **Wait time** | Operation hoặc thread đã chờ bao lâu và chờ vì lý do gì? | Request chờ database 120 ms |

Ba chỉ số có liên quan nhưng không thể thay thế nhau. CPU utilization là một tỷ lệ theo thời gian và capacity; CPU time là lượng thời gian CPU tích lũy; wait time mô tả thời gian không thực hiện CPU work hoặc chưa được bắt đầu xử lý.

Một request có thể có CPU time thấp nhưng latency cao vì chờ network. Một process có CPU utilization cao nhưng request vẫn chậm vì contention. Một service có CPU utilization thấp nhưng queue wait cao vì worker pool bị giới hạn hoặc dependency bị treo.

## 2. CPU time là gì?

**CPU time** là lượng thời gian CPU thực sự thực thi công việc của một process hoặc thread. Đây là thời gian được cộng dồn khi thread được scheduler cho chạy trên CPU.

Ở cấp process, CPU time thường là tổng CPU time của các thread thuộc process trong khoảng đời sống được đo. Vì vậy, nếu nhiều thread chạy đồng thời trên nhiều core, tổng CPU time có thể tăng nhanh hơn thời gian thực trôi qua.

### 2.1. User time và system time

CPU time thường được chia thành:

- **User CPU time:** thời gian CPU thực thi mã ở user mode, tức phần công việc của ứng dụng và thư viện trong không gian user.
- **System CPU time (kernel time):** thời gian CPU thực thi mã kernel thay mặt process, ví dụ xử lý system call, filesystem, network stack hoặc quản lý bộ nhớ.

Tổng quát:

\[
\text{CPU time} = \text{User time} + \text{System time}
\]

Đây là cách phân loại phổ biến ở cấp process/thread; tên counter và cách báo cáo có thể khác theo hệ điều hành.

### 2.2. Vì sao system time cao?

System time tăng có thể gợi ý ứng dụng đang tạo nhiều hoạt động kernel:

- Nhiều system call nhỏ.
- Nhiều lần đọc/ghi file hoặc socket.
- Copy dữ liệu qua kernel boundary.
- Tạo/hủy thread hoặc process thường xuyên.
- Nhiều page fault hoặc hoạt động quản lý bộ nhớ.
- Networking, filesystem hoặc synchronization overhead.

System time cao không tự chứng minh có lỗi. Nó cho biết cần xem loại system call, workload và profile tương ứng.

### 2.3. CPU time thường là counter tích lũy

Nhiều hệ thống cung cấp CPU time dạng counter tăng dần từ khi process bắt đầu. Để tính mức tiêu thụ trong một khoảng, lấy chênh lệch hai lần đọc:

\[
\Delta CPU = CPU(t_2) - CPU(t_1)
\]

Không nên đọc một giá trị cumulative rồi coi đó là CPU utilization hiện tại. Muốn biết mức tiêu thụ theo thời gian, cần đo delta và chia cho khoảng wall-clock tương ứng.

## 3. CPU utilization là gì?

**CPU utilization** mô tả tỷ lệ capacity CPU đã được sử dụng trong một khoảng đo. Kết quả phụ thuộc phạm vi và cách chuẩn hóa:

- Phần trăm của một logical CPU/core.
- Tổng phần trăm CPU của process so với một core.
- Phần trăm capacity của toàn máy.
- Phần trăm quota CPU được cấp cho container hoặc workload.

Vì vậy, con số 100% không có ý nghĩa đầy đủ nếu thiếu scope và denominator.

### 3.1. Tính từ CPU time và wall-clock time

Với một process, mức sử dụng theo đơn vị một logical CPU có thể ước lượng:

\[
\text{CPU utilization (one-core basis)}
= \frac{\Delta CPU\ time}{\Delta wall\ time} \times 100\%
\]

Nếu process dùng trung bình một core liên tục trong toàn khoảng đo, kết quả xấp xỉ 100%. Nếu nhiều thread chạy đồng thời, kết quả có thể lớn hơn 100%.

Ví dụ, trong 10 giây wall-clock, process tích lũy 15 giây CPU time:

\[
\frac{15}{10}\times100\%=150\%
\]

Điều này tương đương trung bình 1,5 logical CPU được sử dụng trong khoảng đo, không phải phép đo sai.

### 3.2. Chuẩn hóa theo số CPU khả dụng

Nếu muốn biểu diễn tỷ lệ trên toàn capacity có thể dùng:

\[
\text{Normalized utilization}
= \frac{\Delta CPU\ time}
{\Delta wall\ time \times N_{\text{available}}}\times100\%
\]

Trong đó số CPU khả dụng phải phản ánh capacity thực sự được cấp cho workload. Với container có quota tương đương 1,5 core, không nên tùy tiện dùng số logical CPU của host làm mẫu số.

### 3.3. Host CPU utilization

Ở cấp host, hệ điều hành thường phân loại thời gian CPU theo các trạng thái như user, system, idle, interrupt và một số category khác. Công cụ có thể định nghĩa busy/idle và cách tính iowait khác nhau. Khi so sánh dashboard hoặc hệ điều hành, phải đọc định nghĩa metric thay vì giả định mọi phần trăm CPU có cùng công thức.

## 4. Wall-clock time và CPU time

**Wall-clock time** là thời gian thực trôi qua từ lúc bắt đầu đến lúc kết thúc một operation. Nó bao gồm CPU execution và các khoảng thời gian khác như chờ I/O, chờ lock, chờ scheduler, chờ queue hoặc sleep.

Với một operation tuần tự, có thể hình dung:

\[
\text{Wall time} =
\text{CPU execution} + \text{các khoảng không chạy CPU}
\]

Đây là mô hình trực quan, không phải công thức cộng counter áp dụng nguyên xi cho process đa luồng hoặc operation chồng lấp.

### 4.1. Ví dụ một request

Một request mất 200 ms:

| Thành phần | Thời gian minh họa |
|---|---:|
| CPU xử lý | 25 ms |
| Chờ database | 110 ms |
| Chờ lock | 20 ms |
| Chờ queue/scheduler | 15 ms |
| Các bước khác | 30 ms |
| **Tổng wall time** | **200 ms** |

CPU time chỉ chiếm một phần nhỏ. Tối ưu thuật toán CPU có thể giảm 25 ms nhưng không trực tiếp loại bỏ 110 ms chờ database.

### 4.2. Process đa luồng làm phép trừ phức tạp hơn

CPU time ở cấp process cộng thời gian của nhiều thread. Một request có thể chờ trong khi thread khác của process vẫn đang chạy. Nhiều request cũng có thể xử lý song song. Do đó, không thể lấy wall time của cả process trừ CPU time tích lũy rồi gọi kết quả là “wait time của request”.

Muốn phân tích một request, cần trace/span hoặc instrumentation gắn với request đó. Muốn phân tích process, cần dùng counter và profiler ở cấp process/thread phù hợp.

## 5. Các loại thời gian chờ

“Wait time” là tên gọi tổng quát. Để chẩn đoán, cần phân loại thread hoặc operation đang chờ điều gì.

| Loại chờ | Trạng thái điển hình | Nguyên nhân |
|---|---|---|
| Runnable/scheduler wait | Đã sẵn sàng chạy nhưng chưa được cấp CPU | CPU saturation, run queue dài, scheduling contention |
| I/O wait của thread | Blocked hoặc pending | Disk, network, pipe, device hoặc file service |
| Lock/synchronization wait | Blocked | Mutex, semaphore, condition variable, futex |
| Application queue wait | Chưa được worker xử lý | Worker pool đầy, admission control, backlog |
| Sleep/timer wait | Sleeping | Delay, polling interval, retry backoff, timer |
| CPU throttling | Bị giới hạn bởi quota/policy | Cgroup/container CPU quota |
| VM steal | vCPU không được hypervisor cấp chạy | Host virtualization contention |

Một số công cụ gộp hoặc đặt tên các trạng thái khác nhau. Cần xem metric source và semantics cụ thể.

## 6. Runnable wait và run queue

Thread ở trạng thái **runnable/ready** đã có thể chạy nhưng đang chờ scheduler cấp một logical CPU. Đây là một dạng chờ liên quan trực tiếp tới cạnh tranh CPU.

### 6.1. Dấu hiệu CPU scheduling bottleneck

- CPU utilization của host hoặc container gần capacity.
- Run queue hoặc runnable thread count tăng.
- Thread runnable chờ lâu trước khi được chạy.
- Context switch và scheduling activity tăng.
- Latency tăng cùng thời điểm CPU saturation.

CPU utilization cao đơn lẻ chưa đủ chứng minh run queue là nguyên nhân. Cần đối chiếu runnable delay và workload.

### 6.2. CPU utilization thấp nhưng runnable wait vẫn có thể xuất hiện?

Có thể có các trường hợp quan sát không đồng bộ, affinity giới hạn một số thread vào một tập CPU nhỏ, hoặc một CPU/nhóm CPU bị bão hòa trong khi phần còn lại rảnh. Số liệu tổng host có thể che giấu hotspot theo core hoặc CPU affinity.

### 6.3. Context switch

Context switch xảy ra khi CPU chuyển từ thread/process này sang thread/process khác. Một mức context switch cao có thể là hệ quả bình thường của concurrency; nhưng nếu tăng mạnh cùng runnable wait, lock contention hoặc throughput giảm, nó có thể là dấu hiệu cần điều tra.

Không phải mọi context switch đều xấu. Mục tiêu là xác định liệu chi phí scheduling có đáng kể trong workload hay không.

## 7. I/O wait và thời gian chờ I/O

Thread có thể chờ hoàn thành thao tác file, network, database hoặc device. Trong thời gian blocked, thread không tiêu thụ CPU cho đến khi có sự kiện đánh thức hoặc completion.

### 7.1. Chờ I/O của một operation

Một request có thể chờ:

- DNS lookup.
- Thiết lập TCP/TLS connection.
- Response từ remote service.
- Disk read/write.
- Database query.
- Message broker acknowledgement.

Đo wall-clock span quanh operation giúp biết thời gian chờ ở dependency nào.

### 7.2. Host iowait không đồng nghĩa process I/O wait

Trên một số hệ thống, metric CPU iowait mô tả thời gian CPU idle trong khi hệ thống có I/O đang chờ hoàn tất theo cách kernel thống kê. Nó không phải bộ đếm trực tiếp cho biết một process cụ thể đã chờ I/O bao lâu. Một process có thể chờ network mà host iowait không tăng; host iowait cũng có thể phản ánh hoạt động I/O của process khác.

Muốn đo I/O wait của một ứng dụng, nên xem thread state, block I/O metrics, syscall tracing hoặc distributed trace của thao tác tương ứng.

### 7.3. I/O bất đồng bộ

Với asynchronous I/O, thread có thể không bị block trong lúc chờ completion. Operation vẫn có wall-clock latency, nhưng thread có thể xử lý công việc khác. Vì vậy, wait time của operation và blocked time của một thread không phải lúc nào cũng bằng nhau.

## 8. Lock wait và synchronization

Thread có thể phải chờ một tài nguyên đồng bộ đang được thread khác giữ.

Ví dụ:

- Mutex bảo vệ cấu trúc dùng chung.
- Semaphore giới hạn số worker.
- Condition variable chờ trạng thái.
- Barrier chờ các worker cùng tới một điểm.
- Runtime monitor hoặc lock nội bộ.

### 8.1. Dấu hiệu lock contention

- Nhiều thread có stack dừng ở cùng primitive lock.
- CPU utilization không cao nhưng latency tăng.
- Critical section có thời gian giữ lock dài.
- Throughput không tăng dù tăng số thread.
- Wait duration tăng theo concurrency.

### 8.2. Lock wait không nhất thiết là CPU bottleneck

Thread đang ngủ chờ lock thường không tiêu thụ CPU đáng kể. Nếu chỉ xem CPU profile, vùng code giữ lock có thể nổi bật, nhưng thread đang chờ lock lại không xuất hiện trong on-CPU samples. Off-CPU profiling hoặc lock profiling giúp tìm cả phía chờ lẫn phía giữ lock.

## 9. Application queue wait

Một request có thể chưa được gán cho worker nên chưa bắt đầu thực thi. Đây là queue wait ở tầng ứng dụng, khác với run queue của OS.

Ví dụ:

1. Request tới server.
2. Admission controller chấp nhận request.
3. Request nằm trong queue của worker pool.
4. Worker lấy request và bắt đầu chạy.
5. Request gọi dependency và hoàn tất.

Nếu chỉ đo thời gian xử lý từ bước 4, dashboard có thể báo handler nhanh trong khi người dùng vẫn thấy latency cao do bước 3.

Nên tách các timestamp:

- Request arrival.
- Enqueue.
- Dequeue/worker start.
- Operation start/end.
- Response completion.

## 10. CPU throttling và quota

Trong container hoặc nhóm tài nguyên, CPU có thể bị giới hạn theo quota hoặc bandwidth. Khi workload dùng hết quota trong một period, thread có thể bị throttled cho tới period tiếp theo dù host còn CPU rảnh.

### 10.1. Dấu hiệu throttling

- CPU usage của container chạm mức quota.
- Số period hoặc thời gian throttled tăng.
- Latency tăng theo tải dù host chưa bão hòa toàn bộ.
- Tăng số replica hoặc thay đổi CPU limit làm hành vi khác đi.

### 10.2. Quota khác CPU utilization của host

Một container bị giới hạn tương đương một core có thể bị throttled khi dùng hết quota, trong khi host nhiều core vẫn còn CPU rảnh. Vì vậy, host CPU thấp không chứng minh container không bị giới hạn.

### 10.3. Đo đúng scope

Khi phân tích container, cần xem:

- CPU usage của container.
- CPU quota/limit và period.
- Throttled periods/time.
- CPU request/weight hoặc scheduling share nếu nền tảng dùng.
- Node CPU saturation và workload cạnh tranh.

Tên counter phụ thuộc hệ thống quản lý tài nguyên và phiên bản kernel/runtime.

## 11. VM steal và môi trường ảo hóa

Trong máy ảo, guest OS có thể có thread runnable nhưng hypervisor chưa cấp physical CPU để chạy vCPU. Thời gian này thường được biểu diễn qua metric steal time nếu nền tảng cung cấp.

Steal time cao có thể cho thấy:

- Host vật lý đang quá tải.
- Nhiều VM cạnh tranh cùng CPU.
- Scheduling hoặc quota ở tầng hypervisor.

Ứng dụng có thể thấy latency tăng mà CPU time trong guest không tăng tương ứng. Cần phân biệt vấn đề trong guest với contention ở host ảo hóa.

## 12. Đo CPU và wait ở những phạm vi khác nhau

Một metric chỉ có ý nghĩa khi biết nó thuộc đối tượng nào.

| Phạm vi | Chỉ số hữu ích | Câu hỏi |
|---|---|---|
| Thread | CPU time, state, runnable delay, blocked time | Thread đang chạy hay chờ? |
| Process | User/system CPU time, CPU utilization, thread count | Process tiêu thụ bao nhiêu CPU? |
| Container/cgroup | CPU usage, quota, throttling, pressure | Workload có bị giới hạn bởi container policy? |
| Host/node | Per-core utilization, run queue, idle, iowait, steal | Máy có bão hòa hoặc tranh chấp CPU không? |
| Service | Request rate, latency, queue time, CPU per request | Một operation tiêu thụ bao nhiêu tài nguyên? |
| Cluster | Capacity, saturation, workload distribution | Tải có tập trung vào một số node không? |

### 12.1. Process average có thể che giấu thread hotspot

Một process có 16 thread nhưng chỉ một thread chạy CPU-bound trên một core. CPU tổng có thể trông thấp so với capacity toàn máy, trong khi một request phụ thuộc thread đó vẫn chậm.

### 12.2. Service average có thể che giấu instance hotspot

Một instance có thể nhận phần lớn traffic hoặc chạy trên node bận. Average toàn service che giấu sự khác biệt. Hãy phân rã theo instance, node, zone hoặc worker khi cần.

## 13. Kết hợp metrics, profiling và tracing

Không một công cụ đơn lẻ giải thích mọi loại thời gian.

| Phương pháp | Dữ liệu | Dùng để |
|---|---|---|
| CPU counters | CPU time tích lũy, user/system time | Tính CPU usage theo interval |
| OS scheduler metrics | Runnable delay, run queue, context switch, thread state | Tìm CPU scheduling wait |
| CPU sampling profile | Stack khi CPU đang chạy | Tìm code tiêu thụ CPU |
| Off-CPU/lock profile | Stack hoặc sự kiện khi thread không chạy/chờ | Tìm lock và blocked wait |
| Runtime metrics | Worker queue, GC, task scheduler, thread pool | Tìm chờ trong runtime |
| Distributed tracing | Span duration và dependency breakdown | Tìm wait trên critical path của request |
| I/O metrics/tracing | Disk/network/database latency | Tìm dependency hoặc thiết bị chậm |

### 13.1. On-CPU và off-CPU profile

On-CPU profile lấy mẫu khi thread đang chạy trên CPU. Nó giúp tìm nơi CPU được tiêu thụ. Off-CPU profile hoặc wait tracing quan sát khoảng thread không chạy và nguyên nhân liên quan, tùy công cụ.

Nếu một request chậm nhưng on-CPU profile không có vùng nào chiếm tỷ lệ lớn, cần kiểm tra off-CPU, dependency span, queue và scheduler wait.

### 13.2. Tracing phải tách queue và execution

Một span tổng từ arrival tới completion chỉ cho biết tổng latency. Để tìm nguyên nhân, nên tạo span hoặc event cho queue wait, handler execution, database call, remote call và serialization.

### 13.3. Correlate với cùng khoảng thời gian

Khi đối chiếu CPU dashboard và request trace, phải dùng cùng time window và đúng service/instance. So sánh CPU spike lúc 10:00 với trace của request lúc 10:15 có thể dẫn tới kết luận sai.

## 14. Công thức và ví dụ tính toán

Giả sử trong khoảng 20 giây:

- Process tích lũy thêm 30 giây CPU time.
- Container được cấp quota tương đương 2 core.
- Một request riêng có wall time 500 ms và CPU time 40 ms.

### 14.1. Process utilization theo một core

\[
\frac{30}{20}\times100\%=150\%
\]

Process dùng trung bình 1,5 core trong khoảng đo.

### 14.2. Tỷ lệ trên quota hai core

\[
\frac{30}{20\times2}\times100\%=75\%
\]

Process sử dụng trung bình 75% capacity tương đương hai core trong khoảng đo, nếu quota hai core là capacity hiệu lực và không có thay đổi quota trong interval.

### 14.3. Request utilization không giống process utilization

Request có CPU time 40 ms và wall time 500 ms:

\[
\frac{40}{500}\times100\%=8\%
\]

Đây là tỷ lệ CPU time trên wall time của request theo cách đo đã định nghĩa. Phần còn lại không thể tự động gán hết cho I/O wait; cần breakdown trace để biết bao nhiêu là queue, dependency, lock, scheduler hoặc các bước khác.

## 15. Diễn giải các mẫu số liệu

| Quan sát | Nguyên nhân có thể | Cần kiểm tra |
|---|---|---|
| CPU cao, throughput tăng chậm | CPU-bound hoặc contention | On-CPU profile, lock profile, instructions/cycles |
| CPU cao, run queue dài | Scheduler saturation | Per-core usage, runnable delay, affinity |
| CPU thấp, wall latency cao | I/O, queue, lock, sleep hoặc dependency | Trace, off-CPU profile, queue metrics |
| Host CPU thấp, container throttled | Container quota chặt | Quota và throttled time |
| Process CPU thấp, system time cao tương đối | System call hoặc kernel work đáng kể | Syscall/I/O profile |
| Một core cao, tổng host thấp | Hot thread hoặc CPU affinity | Per-core và per-thread profile |
| p99 cao, average ổn định | Tail wait, contention hoặc dependency outlier | Histogram, trace tail, queue/lock wait |
| Queue depth tăng, handler CPU thấp | Worker capacity hoặc downstream blocking | Queue age, active worker, dependency wait |
| CPU time tăng nhưng request count không tăng | Background work, retry, polling hoặc loop | Task counters, call count, scheduler trace |

Các quan sát này là giả thuyết điều tra, không phải kết luận tự động.

## 16. CPU per request và hiệu quả xử lý

CPU utilization cao có thể là dấu hiệu hệ thống đang xử lý nhiều công việc hữu ích. Để so sánh hiệu quả giữa các phiên bản, một metric hữu ích là CPU time trên mỗi operation hoàn tất.

\[
\text{CPU per operation}
= \frac{\Delta \text{CPU time}}{\text{Số operation hoàn tất}}
\]

Metric này giúp phát hiện:

- Mỗi request cần nhiều CPU hơn sau một thay đổi.
- Retry hoặc background work tăng.
- Throughput tăng nhưng chi phí CPU tăng nhanh hơn.
- Một instance xử lý cùng lượng request với chi phí khác biệt.

Chỉ số này cần tính trên cùng loại operation và cùng khoảng đo. Nếu request mix thay đổi, cần phân nhóm theo endpoint hoặc workload class.

### 16.1. CPU efficiency không thay thế latency

Một hệ thống có thể giảm CPU per request nhưng tăng queueing và latency do giảm concurrency quá mức. Cần theo dõi cùng lúc throughput, p50/p95/p99 latency, errors và resource usage.

## 17. Saturation và queueing

Khi một tài nguyên tiến gần capacity, công việc có thể phải xếp hàng. Thời gian queue thường tăng nhanh khi utilization tiến gần mức bão hòa, đặc biệt khi workload có biến động hoặc service time không ổn định.

### 17.1. Không nên chỉ nhìn phần trăm CPU

CPU utilization 70% có thể ổn định với workload đều, nhưng cũng có thể gây tail latency cao nếu:

- Một core cụ thể đã bão hòa.
- Workload đến theo burst.
- Thread pool nhỏ hoặc affinity hạn chế.
- CPU quota tạo các khoảng throttling.
- Critical section tuần tự hóa phần công việc.

### 17.2. Queue depth và queue age

Queue depth cho biết số công việc đang chờ; queue age cho biết công việc cũ nhất đã chờ bao lâu. Queue age thường hữu ích để hiểu trải nghiệm người dùng vì cùng một depth có thể có thời gian chờ khác nhau tùy throughput consumer.

### 17.3. Backpressure

Khi consumer không theo kịp, hệ thống nên giới hạn queue, giảm tốc độ producer hoặc từ chối sớm theo policy. Queue không giới hạn có thể chuyển overload thành memory exhaustion và latency kéo dài.

## 18. Thu thập số liệu đúng cách

### 18.1. Dùng delta cho counter tích lũy

CPU time, context switch và một số I/O counter tăng dần. Khi tính rate hoặc utilization, lấy delta giữa hai lần đo và chia cho elapsed time.

### 18.2. Chọn interval phù hợp

- Interval quá ngắn có thể nhiễu và nhạy với scheduler tick.
- Interval quá dài che mất burst và spike.
- Dashboard nên có nhiều độ phân giải để xem cả xu hướng và sự kiện ngắn.

### 18.3. Dùng clock phù hợp

Đo duration/elapsed time nên dùng monotonic clock. Wall clock dùng để gắn timestamp sự kiện và tương quan với hệ thống khác. Nếu wall clock bị chỉnh, duration tính bằng phép trừ wall-clock timestamp có thể sai.

### 18.4. Kiểm soát overhead

Tracing mọi event, lấy stack quá dày hoặc instrument từng lần lock có thể làm thay đổi workload. Dùng sampling, aggregation và capture có chọn lọc; ghi rõ khi profiling được bật.

### 18.5. Không chỉ dùng average

Average CPU và average wait có thể che giấu instance hoặc request chậm. Dùng histogram/percentile, phân rã theo instance và giữ đủ metadata để tìm tail.

## 19. Kiểm thử và so sánh trước/sau

Để đánh giá thay đổi về CPU và wait time:

1. Chọn workload và request mix đại diện.
2. Ghi baseline CPU time, CPU utilization, throughput và latency percentiles.
3. Thu trace hoặc profile để xác định phần CPU và phần chờ.
4. Giữ ổn định quota, số worker, affinity và môi trường.
5. Thay đổi một yếu tố mỗi lần khi có thể.
6. Chạy lặp lại đủ lâu để giảm nhiễu.
7. So sánh CPU per operation, queue wait, dependency wait và p95/p99.
8. Kiểm tra memory, error rate và fairness để phát hiện trade-off.

### 19.1. Kiểm thử các tình huống khác nhau

- CPU-bound workload với input tính toán lớn.
- I/O-bound workload với dependency latency được kiểm soát.
- Concurrency cao để tạo scheduler/lock contention.
- Container quota thấp để quan sát throttling.
- Worker pool nhỏ để quan sát application queue wait.
- Dependency chậm hoặc lỗi để kiểm tra timeout và backpressure.

Không nên tạo tải vượt giới hạn production khi chưa có phạm vi kiểm thử an toàn.

## 20. Ví dụ tổng hợp: request chậm nhưng CPU thấp

Một API có p95 latency tăng từ 120 ms lên 700 ms. CPU utilization của process chỉ khoảng 25%, CPU time trung bình mỗi request gần như không đổi.

### 20.1. Phân tích trace

Trace cho thấy:

| Thành phần | Trước | Sau |
|---|---:|---:|
| Application queue | 5 ms | 260 ms |
| CPU processing | 18 ms | 19 ms |
| Database call | 70 ms | 75 ms |
| Các bước khác | 27 ms | 346 ms |
| **Tổng** | **120 ms** | **700 ms** |

Các số liệu chỉ nhằm minh họa cách phân rã. Chúng gợi ý thời gian tăng chủ yếu ở queue và một nhóm bước khác, không phải do CPU execution tăng.

### 20.2. Điều tra tiếp

- Kiểm tra active worker và queue age.
- Xem thread có bị block chờ connection pool không.
- Đối chiếu CPU throttling và scheduler delay.
- Xem dependency latency và timeout.
- Kiểm tra một instance có nhận traffic không đồng đều.

### 20.3. Kết luận dựa trên bằng chứng

Nếu queue wait tăng do connection pool cạn, tăng CPU quota sẽ không giải quyết nguyên nhân. Nếu runnable delay tăng do CPU saturation trên một core, cần điều tra scheduling hoặc phân phối công việc. Chỉ sau khi xác định đúng loại wait mới chọn được thay đổi phù hợp.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “CPU 100% luôn là 100% toàn máy.” | Có thể là 100% một core; process đa luồng có thể vượt 100% theo cách báo cáo đó. |
| “CPU time bằng wall-clock time.” | CPU time chỉ tính thời gian thực thi trên CPU; wall time bao gồm cả chờ. |
| “Process CPU time không thể lớn hơn elapsed time.” | Tổng CPU time của nhiều thread có thể lớn hơn wall-clock time. |
| “CPU utilization thấp nghĩa là process đang rảnh.” | Process có thể đang chờ I/O, lock, queue hoặc bị giới hạn ở một scope khác. |
| “CPU utilization cao chắc chắn là code tính toán kém.” | Có thể do system work, retry, contention hoặc workload tăng. |
| “Host iowait là thời gian process chờ disk.” | Host iowait là metric CPU/kernel ở cấp hệ thống, không phải per-process I/O wait. |
| “Thread blocked chờ I/O luôn làm CPU iowait tăng.” | Network wait và nhiều dạng blocked wait không nhất thiết làm host iowait tăng. |
| “CPU thấp thì không có scheduler wait.” | Hot core, affinity hoặc quota có thể tạo chờ dù average host CPU thấp. |
| “Tăng thread luôn tăng throughput.” | Có thể tăng contention, context switch và queueing. |
| “Container CPU thấp trên host nghĩa là không bị throttle.” | Quota container có thể chặt dù host còn capacity. |
| “Một span tổng đủ để biết nơi chờ.” | Cần phân rã queue, execution và dependency spans. |
| “Average latency đủ để đánh giá.” | Tail latency và queue age có thể xấu dù average ổn định. |

## 22. Ghi nhớ và áp dụng

Khi điều tra mức sử dụng CPU và thời gian chờ, hãy hỏi:

1. **Scope:** Số liệu thuộc thread, process, container, host, service hay cluster?
2. **CPU time:** Counter là cumulative hay rate? User time và system time đóng góp bao nhiêu?
3. **Utilization:** Phần trăm được tính trên một core, toàn host hay quota được cấp?
4. **Wall time:** Operation mất bao lâu từ lúc đến tới lúc hoàn tất?
5. **Wait type:** Runnable, I/O, lock, application queue, sleep, throttling hay VM steal?
6. **Correlation:** CPU metrics và trace có cùng time window, instance và request class không?
7. **Concurrency:** Một thread/core có nóng trong khi average process/host thấp không?
8. **Capacity:** Có CPU quota, affinity, worker limit hoặc downstream pool giới hạn không?
9. **Distribution:** p95/p99, queue age và per-instance metrics nói lên điều gì?
10. **Verification:** Sau thay đổi, CPU per operation, throughput, latency và error rate có cùng cải thiện không?

**CPU utilization** cho biết mức dùng capacity trong một khoảng. **CPU time** cho biết lượng thời gian process/thread thực sự chạy trên CPU. **Wait time** cần được phân loại theo scheduler, I/O, lock, queue, timer hoặc quota. Kết hợp đúng các chỉ số này giúp phân biệt CPU-bound với waiting-bound và tìm đúng tầng đang giới hạn hiệu năng.

Trong **RUNTIME_FUNDAMENTALS**, quan sát runtime cần nhìn cả công việc CPU đang thực hiện lẫn thời gian operation chưa thể tiến lên. Đo đúng scope, dùng delta counter, monotonic clock cho duration và trace/profile phù hợp giúp giải thích vì sao chương trình chậm — độc lập với ngôn ngữ lập trình.
