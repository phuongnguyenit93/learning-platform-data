# Đặt giới hạn thread theo CPU, bộ nhớ và kiểu công việc

Platform thread giúp Java thực hiện nhiều công việc đồng thời, nhưng mỗi thread đều tiêu thụ tài nguyên. Thread cần stack riêng, cấu trúc quản lý trong JVM và hệ điều hành, vị trí trong scheduler, cùng các tham chiếu đến task hoặc request đang xử lý. Nếu tạo quá nhiều thread, ứng dụng có thể dùng hết native memory, chạm giới hạn PID của container, tăng context switch hoặc làm CPU tranh chấp đến mức throughput giảm.

Đặt giới hạn thread vì vậy là bài toán ngân sách tài nguyên. Cần tính số CPU thực sự được cấp, loại công việc (CPU-bound hay I/O-bound), bộ nhớ stack và các giới hạn của hệ điều hành. Ngân sách phải bao gồm cả thread của ứng dụng, framework, JVM và thư viện native; chỉ đếm worker trong một thread pool sẽ bỏ sót phần lớn nhu cầu thực tế.

## 1. Platform thread tiêu thụ những tài nguyên nào?

Platform thread là thread truyền thống của Java, thường được ánh xạ một-một với native thread của hệ điều hành. JVM và OS cùng quản lý việc tạo, lập lịch, chuyển trạng thái và kết thúc thread.

Mỗi platform thread có thể tiêu thụ:

- **Stack memory:** vùng nhớ dùng cho stack frame, local variable, lời gọi hàm và thông tin điều khiển.
- **Native thread structures:** cấu trúc quản lý thread của JVM và hệ điều hành.
- **CPU time:** thời gian được scheduler cấp để thực thi.
- **Scheduler overhead:** chi phí chuyển ngữ cảnh, đánh thức, block và quản lý trạng thái.
- **Heap references:** `ThreadLocal`, task, context, callback và object mà thread đang giữ có thể giữ thêm heap sống lâu.
- **Các tài nguyên liên quan:** socket, connection, file descriptor hoặc buffer mà task đang sử dụng.

Do đó, tăng thread count có thể đồng thời tăng native memory, heap retention, số kết nối đang mở và mức cạnh tranh CPU.

### 1.1. Ngân sách tổng thread của tiến trình

Một cách lập ngân sách là chia tổng thread thành các nhóm:

\[
T_{total} = T_{application} + T_{framework} + T_{JVM} + T_{native} + T_{reserve}
\]

Trong đó:

- `T_application`: worker pool, request handler, scheduler và task do ứng dụng tạo.
- `T_framework`: thread của web server, HTTP client, database driver, logging, metrics và framework.
- `T_JVM`: GC, JIT compiler, service thread và các thread runtime.
- `T_native`: thread do thư viện JNI hoặc native library tạo.
- `T_reserve`: khoảng dự phòng cho khởi động, deploy, hoạt động vận hành và biến động tải.

Đây là mô hình phân bổ, không phải danh sách thread cố định của mọi JVM. Số thread runtime thay đổi theo JDK, collector, cấu hình và workload. Cần đo thread count thực tế trên ứng dụng đang chạy.

### 1.2. Một pool không đại diện toàn bộ tiến trình

Một ứng dụng có thể có executor xử lý request, executor cho I/O, scheduler, ForkJoinPool, thread của server và thread do thư viện tạo. Nếu mỗi nhóm tự chọn giới hạn tối đa mà không có ngân sách chung, tổng thread có thể vượt giới hạn dù từng pool riêng lẻ trông hợp lý.

Hãy lập bảng tổng hợp tất cả pool và nhóm thread, ghi rõ owner, mục đích, min/max, queue capacity, thời gian idle và chính sách shutdown. Mọi thread pool phải có người chịu trách nhiệm vòng đời.

## 2. Ba giới hạn phải thỏa mãn

Số platform thread an toàn bị ràng buộc bởi memory, giới hạn hệ điều hành/container và concurrency phù hợp với workload. CPU quyết định số worker runnable hữu ích cho phần CPU-bound; nó không phải giới hạn cứng cho tổng platform thread vì I/O-bound worker có thể đang chờ. Có thể biểu diễn giới hạn tổng quát như sau:

\[
T_{platform,max} \leq \min(T_{memory}, T_{OS}, T_{workload})
\]

`T_workload` được xác định từ CPU-bound concurrency, tỷ lệ wait/compute, giới hạn downstream và SLO. Các đại lượng ở vế phải phụ thuộc cấu hình triển khai; không nên dùng số core làm trần cho mọi thread hoặc lấy giới hạn cao nhất của một thành phần rồi bỏ qua phần còn lại.

### 2.1. Giới hạn CPU

CPU xác định số thread có thể thực thi cùng lúc mà không phải chờ chia sẻ thời gian xử lý. Một host có thể có nhiều core, nhưng container chỉ được cấp quota hoặc cpuset nhỏ hơn. JVM có thể nhìn thấy số processor khác với số core vật lý của host.

Với CPU-bound task, tăng số worker vượt số CPU khả dụng thường không tăng throughput tương ứng. Nhiều worker runnable cùng tranh CPU có thể làm run queue, context switch và latency tăng.

Với I/O-bound task, worker có thể bị block chờ network, database hoặc disk. Trong lúc một thread chờ, CPU có thể chạy thread khác; do đó số thread đồng thời có thể lớn hơn số CPU. Tuy vậy, giới hạn cuối cùng vẫn đến từ bộ nhớ, downstream và giới hạn OS.

### 2.2. Giới hạn bộ nhớ

Stack của platform thread nằm ngoài Java heap. `-Xss` cấu hình kích thước stack cho thread Java trên HotSpot, nhưng giá trị cụ thể mặc định phụ thuộc nền tảng/JVM. Stack có thể được reserve và commit theo cách triển khai; không phải toàn bộ kích thước tối đa đều nhất thiết resident ngay từ lúc tạo thread.

Ước lượng ban đầu cho phần stack:

\[
M_{stack,budget} \approx T_{platform} \times S_{stack}
\]

Trong đó `S_stack` là kích thước stack được cấu hình hoặc mức ước lượng bảo thủ cho mỗi thread. Đây là ngân sách dự phòng, không phải dự báo RSS chính xác. Cần cộng thêm native thread structures, JNI/native allocation, metaspace, code cache, direct memory và các thành phần ngoài heap khác.

Ví dụ, nếu một tiến trình có 300 platform thread và cấu hình stack tối đa 1 MiB, ngân sách địa chỉ stack theo phép nhân đơn giản là khoảng 300 MiB. RSS thực tế có thể thấp hơn vì không phải mọi trang stack đều được chạm, nhưng không nên bỏ qua phần reserve/commit và native overhead khi đặt container memory limit.

### 2.3. Giới hạn hệ điều hành và container

Tạo platform thread cần tài nguyên native và một task/thread slot của hệ điều hành. Số thread có thể bị giới hạn bởi:

- Cgroup `pids.max` trong container.
- Giới hạn process/thread của người dùng hoặc hệ điều hành, ví dụ `ulimit -u` trên Linux.
- Bộ nhớ khả dụng để tạo stack và native structures.
- Giới hạn của runtime/container platform.
- Các giới hạn nội bộ của JVM hoặc native library.

Trên Linux, cgroup PID controller tính cả thread như task trong nhóm cgroup. Vì vậy, số thread của tiến trình Java cần nằm trong giới hạn PID cùng với mọi process khác trong cùng container. Một container có thể gặp lỗi tạo thread dù heap còn nhiều.

Lỗi thường gặp là `java.lang.OutOfMemoryError: unable to create native thread`. Đây không nhất thiết là Java heap đầy; nguyên nhân có thể là hết native memory, chạm PID/thread limit hoặc giới hạn OS.

## 3. Xác định CPU khả dụng trong môi trường triển khai

Không dùng số core của máy phát triển để chọn thread pool cho production. Cần đo hoặc đọc cấu hình thực tế của host, VM và container.

Trong Java:

```java
int available = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + available);
```

`availableProcessors()` trả về số processor JVM xem là khả dụng. Đây là điểm khởi đầu hữu ích, nhưng vẫn cần đối chiếu với CPU quota, cpuset và trạng thái throttling của container.

### 3.1. CPU quota và cpuset

CPU quota giới hạn tổng thời gian CPU mà container được sử dụng trong một chu kỳ. Cpuset giới hạn tập CPU mà tiến trình được phép chạy. Hai cơ chế này có thể khiến năng lực thực tế thấp hơn số logical processor trên host.

Ví dụ, host có 32 logical processor nhưng container chỉ có quota tương đương 2 CPU. Một pool 16 worker CPU-bound không có 16 CPU để chạy; các worker phải chia sẻ quota tương đương 2 CPU.

Theo dõi:

- CPU request/limit của container.
- Cpuset hoặc danh sách CPU được phép chạy.
- CPU usage, throttled periods và throttled time.
- Số processor JVM nhìn thấy.
- CPU contention trên node.

Nếu container thường xuyên bị throttling, tăng worker có thể làm hàng đợi runnable dài hơn mà không tăng năng lực. Cần xem lại quota, concurrency hoặc thuật toán.

### 3.2. Dành chỗ cho các công việc CPU khác

Không phải toàn bộ CPU khả dụng đều nên được giao cho một pool. GC, JIT, request routing, logging, metrics, health check và các executor khác cũng cần CPU. Nếu một pool CPU-bound chiếm hết quota, những công việc vận hành khác có thể chậm theo.

Có thể bắt đầu bằng cách dành một phần capacity cho các công việc ngoài pool, sau đó benchmark để hiệu chỉnh. Không có tỷ lệ reserve cố định phù hợp với mọi service; mức dự phòng phụ thuộc collector, số pool và mức độ biến động tải.

## 4. Chọn giới hạn theo kiểu công việc

### 4.1. CPU-bound task

CPU-bound task dành phần lớn thời gian thực hiện tính toán, ít chờ I/O. Ví dụ: mã hóa, nén, xử lý ảnh, tính toán số, parsing nặng hoặc transform dữ liệu trong bộ nhớ.

Với nhóm này, số worker thường bắt đầu gần số CPU khả dụng dành cho pool. Nếu có nhiều pool CPU-bound, cần chia ngân sách giữa chúng thay vì mỗi pool đều dùng `availableProcessors()` worker.

Một điểm bắt đầu có thể là:

\[
T_{cpuPool} = \max(1, C_{effective} - C_{reserve})
\]

Trong đó `C_effective` là CPU khả dụng của container và `C_reserve` là phần dự phòng cho runtime, framework và công việc khác. Công thức chỉ là điểm xuất phát; phải benchmark theo SLO.

Nếu CPU-bound pool có worker vượt quá mức hữu ích, các dấu hiệu thường gặp là CPU gần bão hòa, run queue tăng, throughput đi ngang, p95/p99 tăng và context switch cao. Khi đó, giảm worker có thể cải thiện latency mà không làm giảm throughput.

### 4.2. I/O-bound task

I/O-bound task dành nhiều thời gian chờ. Một thread đang chờ DB hoặc HTTP có thể không sử dụng CPU trong phần lớn thời gian. Vì vậy, số worker có thể lớn hơn số core.

Một heuristic thường dùng để ước lượng ban đầu:

\[
T_{threads} \approx C_{effective} \times U_{target} \times \left(1 + \frac{W}{C}\right)
\]

Trong đó:

- `C_effective`: số CPU khả dụng.
- `U_target`: mức sử dụng CPU mục tiêu cho phần công việc này, nằm trong khoảng 0 đến 1.
- `W`: thời gian chờ I/O trung bình của một task.
- `C`: thời gian CPU thực thi trung bình của task.

Ví dụ, một workload có 4 CPU khả dụng, mục tiêu CPU 70%, thời gian chờ 90 ms và CPU time 10 ms:

\[
T \approx 4 \times 0.7 \times (1 + 90/10) = 28
\]

Khoảng 28 worker là một giả thuyết để thử nghiệm, không phải cấu hình được bảo đảm tối ưu. Công thức không tính đầy đủ burst, tail latency, memory per task, downstream capacity, lock contention và các pool khác.

Nếu mỗi worker giữ một connection DB trong lúc chờ, số worker còn phải bị giới hạn bởi ngân sách connection toàn hệ thống. Không tạo 28 worker chỉ vì công thức gợi ý nếu DB chỉ cho phép 12 thao tác đồng thời từ service.

### 4.3. Workload hỗn hợp

Request thực tế thường gồm cả tính toán và I/O. Có thể tách các giai đoạn vào executor khác nhau hoặc dùng async/non-blocking I/O cho phần chờ. Việc tách pool giúp cô lập loại công việc, nhưng mỗi pool cần giới hạn riêng và tổng số thread phải nằm trong ngân sách tiến trình.

Không nên tạo một pool cho mỗi loại task nhỏ nếu không có nhu cầu vận hành rõ. Quá nhiều pool làm tăng thread count, queue, context switch và độ phức tạp shutdown.

### 4.4. Bảng chọn điểm bắt đầu

| Kiểu công việc | Điểm bắt đầu | Giới hạn bổ sung |
| --- | --- | --- |
| CPU-bound | Gần số CPU dành cho pool | CPU quota, GC/runtime reserve, tổng worker các pool |
| I/O-bound | Có thể cao hơn CPU; ước lượng theo tỷ lệ wait/compute | Connection pool, socket, memory/task, timeout |
| Mixed | Tách CPU và I/O nếu có lợi ích đo được | Tổng thread, queue và dependency capacity |
| Scheduled/background | Giới hạn theo thời gian chạy và tần suất | Không để task chồng lấn vô hạn hoặc queue tích lũy |
| Batch | Giới hạn concurrency và kích thước batch | Peak memory, disk/network và thời gian hoàn tất |

## 5. Tính ngân sách stack và memory theo thread

Số thread cần được kiểm tra với memory limit của container. Heap (`-Xmx`) chỉ là một phần ngân sách; platform thread stack và native structures nằm ngoài heap.

Một mô hình tổng quát:

\[
M_{container} \geq M_{heap} + M_{stack} + M_{native} + M_{metaspace} + M_{codecache} + M_{reserve}
\]

`M_stack` cần tính theo số platform thread và stack size cấu hình. `M_native` gồm thư viện native, direct allocation, JNI và cấu trúc runtime khác. Các thành phần đo có thể chồng lấp tùy công cụ; dùng mô hình này để lập ngân sách rồi xác minh bằng RSS/cgroup metrics.

### 5.1. `-Xss` và rủi ro giảm stack quá thấp

`-Xss` điều chỉnh kích thước stack cho thread Java trong HotSpot. Giảm `-Xss` có thể giảm phần reserve cho mỗi thread và cho phép tạo nhiều thread hơn trong cùng memory budget. Nhưng stack quá nhỏ có thể gây `StackOverflowError`, đặc biệt với recursion sâu, call chain dài hoặc JNI/native call cần stack.

Không giảm `-Xss` chỉ để làm cho số thread cấu hình cao hơn. Hãy kiểm tra workload thực tế, độ sâu call stack, framework, thư viện native và test dưới tải. Giá trị mặc định cũng có thể khác theo OS và kiến trúc.

### 5.2. Stack không phải toàn bộ memory của thread

Ngoài stack, mỗi thread còn có native structures, scheduler metadata và có thể giữ object qua local reference, ThreadLocal hoặc task context. Khi thread chờ lâu, những reference đó có thể giữ payload lớn trên heap.

Do đó, memory budget per thread nên xét cả stack/native overhead lẫn heap retained bởi task đang chạy. Với queue, cần tính thêm memory của task chưa được gán cho worker.

### 5.3. Ví dụ tính sơ bộ

Giả sử service có:

- 180 platform thread tổng cộng.
- Stack size cấu hình 1 MiB.
- Heap tối đa 1 GiB.
- Native memory, metaspace, code cache và các vùng khác cần thêm ngân sách.

Ngân sách stack theo phép nhân đơn giản là khoảng 180 MiB. Đây không phải dự báo RSS chính xác vì stack có thể chưa commit toàn bộ. Tuy nhiên, nếu container limit là 1,5 GiB, chỉ nhìn `-Xmx 1 GiB` rồi cho rằng còn 512 MiB tự do là không an toàn. Cần đo RSS, native memory và mức dùng stack thực tế trong tải đỉnh.

## 6. Giới hạn số thread ở cấp hệ điều hành

Một tiến trình có thể hết khả năng tạo native thread trước khi Java heap đầy. Điều này thường xảy ra khi số thread tăng không kiểm soát, stack size lớn hoặc container PID limit thấp.

### 6.1. PID limit trong container

Trong môi trường container sử dụng cgroup, `pids.max` đặt giới hạn số task trong cgroup. Thread của JVM cũng tiêu thụ PID/task slot. Nếu container có sidecar hoặc process phụ, chúng cùng dùng một giới hạn.

Đặt thread budget cần chừa chỗ cho process phụ và dao động lúc startup/rolling update. Không đặt pool max bằng đúng `pids.max`; JVM cần thread runtime và ứng dụng còn có thể tạo thread ngắn hạn.

### 6.2. Giới hạn người dùng và host

Trên Linux, `ulimit -u` hoặc giới hạn tương đương có thể hạn chế số process/thread theo user. Host còn có giới hạn kernel và memory. Nhiều JVM cùng chạy trên node cũng cạnh tranh các giới hạn chung.

Khi gặp `unable to create native thread`, cần kiểm tra:

- Thread count của tiến trình Java.
- Số task trong cgroup và `pids.max`.
- Giới hạn process/thread của user.
- RSS, native memory và memory pressure.
- Stack size và số thread đang ở trạng thái sống lâu.
- Thread leak hoặc pool không được shutdown.

## 7. Thiết kế thread pool có giới hạn

Thread pool cần giới hạn cả số worker lẫn lượng công việc đang chờ. Một pool có worker count hữu hạn nhưng queue không giới hạn vẫn có thể gây memory leak qua backlog.

### 7.1. Ví dụ CPU-bound pool

```java
int available = Runtime.getRuntime().availableProcessors();
int reserve = 1;
int workers = Math.max(1, available - reserve);

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Đây là cấu hình minh họa. `reserve = 1` không phải quy tắc chung; nó chỉ thể hiện việc chừa CPU cho runtime và công việc khác. Queue 200 cũng phải được chọn theo memory/task, thời gian chờ cho phép và tải burst. Trong service có nhiều executor, cần chia CPU budget thay vì mỗi pool tự trừ một core.

### 7.2. Ví dụ I/O-bound pool

```java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        16,
        32,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(300),
        new ThreadPoolExecutor.AbortPolicy());
```

Pool này cho phép tối đa 32 worker và queue 300 task. Các con số chỉ minh họa một pool có giới hạn; cần kiểm tra số connection, socket, payload và thời gian chờ của dependency trước khi chọn. Nếu worker giữ connection DB, concurrency không được vượt ngân sách connection dành cho pool.

### 7.3. Tránh queue không giới hạn

`Executors.newFixedThreadPool(n)` dùng số worker cố định cùng queue không giới hạn. Khi submit rate lớn hơn completion rate, backlog có thể tăng liên tục.

`Executors.newCachedThreadPool()` có thể tạo thêm platform thread theo nhu cầu và dùng chính sách giữ thread idle; nếu tải tăng nhanh hoặc task block lâu, số thread có thể tăng rất lớn. Không dùng hai factory này mà không hiểu giới hạn và hành vi của chúng.

Với service chịu tải biến động, `ThreadPoolExecutor` cùng bounded queue và rejection policy rõ ràng thường giúp kiểm soát tốt hơn.

### 7.4. Chọn rejection policy

| Policy | Hành vi | Khi cân nhắc |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Cần báo quá tải rõ cho tầng gọi |
| `CallerRunsPolicy` | Thread gọi thực hiện task | Có thể tạo backpressure; tránh trên event loop hoặc request thread nhạy latency |
| `DiscardPolicy` | Bỏ task mới | Chỉ dùng khi task có thể mất và đã có metric |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit mới | Có nguy cơ bỏ công việc quan trọng |

Nếu task mang side effect hoặc nghĩa vụ nghiệp vụ, không được âm thầm discard. Hãy trả lỗi quá tải, dùng durable queue hoặc cơ chế retry có giới hạn.

## 8. Thread budget và tài nguyên downstream

Số worker không thể chọn độc lập với tài nguyên mà worker sử dụng. Một worker có thể giữ connection DB, socket HTTP, file descriptor, buffer và request context trong suốt thời gian task.

Nếu mỗi worker có thể giữ một connection DB, giới hạn worker đồng thời phải tương thích với connection pool và tổng giới hạn DB. Nếu mỗi task giữ 2 MiB payload, 100 task đang chạy hoặc chờ có thể giữ lượng heap đáng kể.

### 8.1. Tính concurrency theo tốc độ đến

Định luật Little liên hệ concurrency trung bình với throughput và thời gian ở trong hệ thống:

\[
L = \lambda \times W
\]

Nếu service nhận 120 request/giây và thời gian một request ở trong hệ thống trung bình 0,25 giây, số request đồng thời trung bình khoảng 30. Đây là concurrency trung bình, không phải số thread tối đa cần cấu hình. Cần xét burst, phân bố latency, số thread thực sự bị block và giới hạn downstream.

### 8.2. Tổng connection trên toàn fleet

Nếu mỗi replica có pool tối đa `K` connection và có `N` replica, tổng connection tối đa từ service có thể xấp xỉ:

\[
K_{total} = N \times K + K_{other}
\]

`K_other` gồm worker nền, service khác và công cụ vận hành. Tăng số thread trong từng replica có thể làm số connection active tăng và đẩy DB đến giới hạn. Cần tính cả replica trong autoscaling và rolling deployment.

### 8.3. Không để thread giữ tài nguyên trong lúc chờ không cần thiết

Không giữ connection DB trong lúc chờ API bên ngoài nếu không có yêu cầu transaction buộc phải làm vậy. Không giữ lock trong thời gian chờ I/O dài. Giảm thời gian giữ tài nguyên có thể giúp cùng một thread budget phục vụ throughput cao hơn.

## 9. Virtual thread khác platform thread như thế nào?

Virtual thread được giới thiệu chính thức trong Java 21. Virtual thread là thread do JVM quản lý và được lập lịch trên một tập platform thread gọi là carrier thread. Một ứng dụng có thể tạo rất nhiều virtual thread với chi phí thấp hơn việc tạo cùng số platform thread.

Virtual thread phù hợp với nhiều tác vụ blocking I/O, giúp mô hình code đồng bộ dễ viết trong khi giảm số platform thread cần duy trì. Nhưng virtual thread không làm CPU-bound task chạy nhanh hơn số core hiện có.

### 9.1. Không áp cùng ngân sách 1:1

Nếu tạo 10.000 virtual thread, không có nghĩa tiến trình tạo 10.000 native thread. Carrier platform thread thường ít hơn nhiều. Tuy vậy, virtual thread vẫn giữ trạng thái thực thi và có thể giữ request context, payload, connection hoặc object graph trên heap.

Vì vậy, virtual thread giảm áp lực native thread/stack theo mô hình platform thread, nhưng không loại bỏ memory budget cho task đang tồn tại hoặc giới hạn downstream.

### 9.2. Giới hạn tài nguyên bằng semaphore hoặc admission control

Với virtual thread, thay vì giới hạn mọi task bằng platform thread pool, hãy giới hạn tài nguyên thật sự cần bảo vệ. Ví dụ, DB chỉ cho phép 30 query đồng thời:

```java
Semaphore dbPermits = new Semaphore(30);

Result query(Query query) throws InterruptedException, SQLException {
    dbPermits.acquire();
    try {
        return database.execute(query);
    } finally {
        dbPermits.release();
    }
}
```

Trong ứng dụng thực tế, cân nhắc `tryAcquire(timeout, unit)` hoặc deadline để không chờ vô hạn. Permit phải được release trong `finally`, kể cả khi query lỗi. Giới hạn 30 cần tính tổng trên toàn fleet nếu DB có quota dùng chung.

### 9.3. Virtual thread vẫn có giới hạn

Virtual thread không phù hợp để tạo vô hạn task mà không có admission control. Mỗi task có thể giữ heap object, socket, connection hoặc buffer. Blocking trong một số vùng synchronized hoặc native call có thể ảnh hưởng khả năng unmount tùy JDK và tình huống; cần kiểm tra tài liệu phiên bản đang triển khai.

Không dùng virtual thread như lý do bỏ timeout, queue budget hoặc giới hạn concurrency đến dependency.

## 10. ThreadLocal và dữ liệu giữ theo thread

Platform thread thường sống lâu trong pool. `ThreadLocal` gắn dữ liệu vào thread và có thể giữ object qua nhiều request nếu không được xóa.

```java
try {
    requestContext.set(context);
    handleRequest(context);
} finally {
    requestContext.remove();
}
```

Nếu bỏ `remove()`, worker thread có thể giữ request context, security data hoặc payload lâu hơn vòng đời request. Số thread không đổi nhưng retained heap tăng theo dữ liệu được giữ trong ThreadLocal.

Với virtual thread, ThreadLocal gắn với từng virtual thread thay vì carrier theo cách tương tự platform thread, nhưng nếu virtual thread sống lâu hoặc giữ dữ liệu lớn, memory vẫn tăng. Không lưu dữ liệu lớn vào ThreadLocal nếu có thể truyền tường minh hoặc dùng scoped context phù hợp.

## 11. Đo lường và giám sát thread budget

Thread budget phải được kiểm chứng trong tải thực tế. Theo dõi cả số thread, trạng thái, thời gian chờ và tài nguyên mà thread giữ.

| Nhóm | Metrics/công cụ | Mục đích |
| --- | --- | --- |
| Thread count | `ThreadMXBean`, JMX, `jcmd Thread.print` | Theo dõi tổng thread và xu hướng tăng |
| Thread state | RUNNABLE, BLOCKED, WAITING, TIMED_WAITING | Tìm chờ lock, I/O hoặc pool |
| CPU | Process/container CPU, run queue, throttling | Xác định oversubscription hoặc quota |
| Pool | Active, pool size, queue depth, completed, rejected | Xác định pool bão hòa và backlog |
| Latency | Task wait time, task duration, p95/p99 | Phân biệt chờ worker với thời gian xử lý |
| Memory | RSS, native memory, stack size, heap retained | Xác định áp lực theo số thread và task |
| OS/container | `pids.current`, `pids.max`, process/thread limits | Phát hiện nguy cơ không tạo được native thread |
| Dependency | Connection pool active/pending, DB latency, socket count | Đảm bảo worker không vượt năng lực downstream |

### 11.1. Thread dump

Thread dump giúp xem thread đang ở trạng thái nào, stack trace tại thời điểm chụp và các lock đang chờ/được giữ. Có thể dùng:

```text
jcmd <pid> Thread.print
```

Lấy nhiều thread dump cách nhau một khoảng thời gian có ý nghĩa để phân biệt thread đang tiến triển với thread bị kẹt lâu. Một thread ở WAITING không nhất thiết là lỗi; worker idle thường chờ queue. Cần đọc stack trace và trạng thái pool trong ngữ cảnh.

### 11.2. `ThreadMXBean`

Java Management API cung cấp `ThreadMXBean` để lấy số thread, peak thread count, daemon thread count và thông tin thread. Có thể dùng JMX hoặc code để thu thập định kỳ.

```java
ThreadMXBean threads = ManagementFactory.getThreadMXBean();
int current = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();
```

Các số liệu này là snapshot của JVM. Nếu cần biết thread thuộc executor nào, nên thêm metric theo pool hoặc đặt tên thread có quy ước để phân tích thread dump dễ hơn.

### 11.3. Cảnh báo theo xu hướng

Alert nên xét:

- Thread count tiến gần ngân sách hoặc PID limit.
- Pool active liên tục bằng maximum và queue tăng.
- Rejected task tăng.
- Thread creation failure hoặc `unable to create native thread`.
- Số thread tăng liên tục sau mỗi đợt tải.
- BLOCKED thread tăng bất thường hoặc deadlock được phát hiện.
- CPU throttling/run queue tăng cùng latency.
- RSS tăng theo thread count hoặc task context.

Không đặt cảnh báo chỉ dựa trên một ngưỡng thread cố định cho mọi service. Cần hiệu chỉnh theo CPU, memory, OS limits và baseline của ứng dụng.

## 12. Quy trình chọn và xác minh thread budget

Một quy trình có thể áp dụng khi thiết kế hoặc điều chỉnh service:

1. **Liệt kê thread:** đo thread runtime, framework, native và tất cả executor.
2. **Xác định CPU:** đọc `availableProcessors`, quota, cpuset và throttling.
3. **Phân loại task:** CPU-bound, I/O-bound, mixed, scheduled hoặc batch.
4. **Ước lượng concurrency:** dùng CPU heuristic, wait/compute ratio và Little's Law như điểm khởi đầu.
5. **Tính memory:** số platform thread nhân stack budget, cộng native overhead và heap retention của task.
6. **Kiểm tra OS/container:** PID limit, user limit, memory limit và số process phụ.
7. **Đặt pool/queue hữu hạn:** cấu hình worker, queue, timeout và rejection policy.
8. **Tính dependency:** connection pool, socket, file descriptor và giới hạn downstream.
9. **Benchmark:** tăng concurrency từng bước, đo throughput, p95/p99, CPU, queue và RSS.
10. **Thử tải suy giảm:** dependency chậm, replica mất, rollout và shutdown.
11. **Ghi ngân sách:** owner, max thread, stack size, queue capacity, assumptions và alert threshold.

### 12.1. Ví dụ tổng hợp

Giả sử một service Java chạy trong container với quota 4 CPU, memory limit 2 GiB và PID limit 512. Service có web server, một CPU executor, một I/O executor, scheduler và các thread JVM/framework.

Quy trình chọn:

- Đo baseline để biết framework/JVM đang dùng bao nhiêu thread trước khi tạo pool ứng dụng.
- Dành phần CPU cho GC, request dispatch và công việc vận hành; bắt đầu CPU executor ở mức gần nhưng thấp hơn CPU khả dụng, rồi benchmark.
- Chọn I/O concurrency dựa trên wait/compute ratio, nhưng giới hạn theo DB/HTTP connection budget.
- Tính stack budget theo `-Xss` và số platform thread tối đa; cộng native overhead và heap retention do request/task.
- Giữ tổng thread thấp hơn PID limit đủ xa để còn chỗ cho JVM, sidecar/process phụ và startup surge.
- Dùng bounded queue; đặt capacity theo memory/task và thời gian chờ cho phép.
- Theo dõi active worker, queue wait, completed/rejected, thread count, RSS, pids usage và CPU throttling.

Không thể kết luận một con số worker tối ưu chỉ từ quota 4 CPU và PID limit 512. Cần biết workload, `-Xss`, thread nền, connection limit và số replica. Sau benchmark, chọn điểm đáp ứng SLO với headroom, không chọn điểm tạo nhiều thread nhất.

## 13. Shutdown và vòng đời thread pool

Thread pool là tài nguyên có owner. Component tạo pool thường chịu trách nhiệm shutdown; component chỉ nhận executor từ bên ngoài thường chỉ được mượn và không nên tự đóng.

Một trình tự shutdown phổ biến:

1. Ngừng nhận task mới.
2. Gọi `shutdown()` để executor không nhận thêm task.
3. Chờ task đang chạy hoàn tất trong một khoảng thời gian giới hạn.
4. Nếu quá hạn, gọi `shutdownNow()` theo policy.
5. Xử lý task còn trong queue nếu chúng giữ payload hoặc resource.
6. Ghi nhận task chưa hoàn tất và cleanup các tài nguyên do component sở hữu.

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordCancelledTasks(neverStarted.size());
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

`shutdownNow()` chỉ cố gắng interrupt worker và trả về task chưa bắt đầu; nó không bảo đảm task đang chạy dừng nếu task không phản hồi interruption. Code task cần hỗ trợ cancellation và giải phóng resource trong `finally`.

Không tạo executor mới cho từng request nếu không có lifecycle owner rõ ràng. Thread pool bị bỏ quên hoặc không shutdown có thể giữ thread, context class loader và object graph lâu hơn dự kiến.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn worker bằng số core của host | Vượt CPU quota của container | Dùng CPU khả dụng của runtime và xác minh quota/cpuset |
| Mỗi pool đều dùng `availableProcessors()` | Tổng worker vượt ngân sách CPU | Chia ngân sách giữa các pool |
| Tăng thread để xử lý queue dài | CPU/downstream có thể bão hòa hơn | Kiểm tra service rate, queue wait và dependency |
| Chỉ tính heap, bỏ qua stack | Native memory pressure hoặc không tạo được thread | Tính stack/native budget và RSS |
| Giảm `-Xss` quá thấp | `StackOverflowError` hoặc lỗi native call | Benchmark stack depth trước khi thay đổi |
| Dùng unbounded queue | Backlog giữ payload và làm heap tăng | Bounded queue, deadline và backpressure |
| Dùng cached pool không giới hạn | Thread count tăng mạnh khi task block | Pool có maximum và queue/rejection rõ |
| Không shutdown executor | Thread và context tồn tại sau lifecycle | Owner quản lý shutdown có thời hạn |
| Không xóa ThreadLocal | Request data bị giữ qua nhiều task | `remove()` trong `finally` |
| Coi virtual thread là tài nguyên miễn phí | Heap, connection và downstream vẫn bị cạn | Giới hạn concurrency theo tài nguyên thật |

## 15. Nguyên tắc thực hành

- Tính tổng thread của JVM, framework, native library và mọi executor.
- Dùng CPU quota/cpuset thực tế thay vì số core của host để bắt đầu chọn worker.
- Phân biệt CPU-bound với I/O-bound; không áp cùng một công thức cho mọi task.
- Tính stack/native memory cùng heap retention do task và ThreadLocal.
- Kiểm tra PID limit, user thread limit và memory limit của container.
- Chia sẻ một CPU budget giữa các pool; tránh để mỗi pool tự dùng toàn bộ CPU.
- Giới hạn cả worker count và queue capacity; định nghĩa rejection/backpressure.
- Giới hạn I/O concurrency theo connection pool và năng lực downstream trên toàn fleet.
- Dùng virtual thread khi phù hợp với blocking workload, nhưng vẫn đặt giới hạn tài nguyên downstream.
- Đo thread count/state, queue wait, task duration, CPU throttling, RSS và PID usage.
- Shutdown executor theo owner và lifecycle; bảo đảm task cleanup khi lỗi hoặc cancellation.
- Chọn cấu hình bằng benchmark và SLO, sau đó giữ headroom cho biến động và sự cố.

Thread budget tốt là giới hạn tổng thể được tính từ CPU, bộ nhớ và khả năng tạo native thread của môi trường chạy. CPU-bound task thường cần số worker gần năng lực CPU được cấp; I/O-bound task có thể cần concurrency cao hơn nhưng bị giới hạn bởi stack, payload, connection và downstream. Khi mọi pool có giới hạn, queue có backpressure và metrics phản ánh trạng thái thực tế, ứng dụng có thể duy trì throughput ổn định mà không làm cạn native memory hoặc thread capacity.
