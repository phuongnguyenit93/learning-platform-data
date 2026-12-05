# Phân biệt thời gian chạy CPU với thời gian chờ

## 1. Vì sao phải tách CPU time khỏi thời gian phản hồi?

Một request có thể mất 2 giây mới hoàn tất nhưng chỉ sử dụng CPU trong 80 ms. Phần thời gian còn lại có thể được dùng để chờ connection từ pool, chờ database, chờ socket, chờ lock, nằm trong hàng đợi executor hoặc bị scheduler trì hoãn. Nếu chỉ nhìn thời gian phản hồi, ta biết request chậm nhưng chưa biết CPU có phải nguyên nhân hay không.

Ngược lại, một request có thể hoàn tất nhanh nhưng tiêu thụ nhiều CPU trong một khoảng ngắn. Nếu nhiều request như vậy đến đồng thời, CPU có thể trở thành nút nghẽn dù latency của từng request riêng lẻ vẫn có vẻ chấp nhận được.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý CPU phải được xem cùng thread, heap/off-heap, file, socket và connection pool. Bài này giúp phân biệt:

- **Wall-clock time (thời gian thực trôi qua):** khoảng thời gian từ lúc bắt đầu đến lúc kết thúc một công việc.
- **CPU time (thời gian CPU):** lượng thời gian CPU thực sự được dùng để thực thi thread hoặc process.
- **Waiting time (thời gian chờ):** phần thời gian công việc không tiến triển vì đang đợi một sự kiện, tài nguyên hoặc lượt được scheduler chạy.

Ba đại lượng trả lời ba câu hỏi khác nhau. Wall-clock time cho biết người dùng phải chờ bao lâu. CPU time cho biết công việc tiêu thụ bao nhiêu năng lực xử lý. Waiting time và các chỉ số trạng thái giúp tìm ra request đang chờ điều gì.

## 2. Ba loại thời gian và mối quan hệ giữa chúng

### 2.1. Wall-clock time

Wall-clock time là thời gian thực tế trôi qua. Với một đoạn code đồng bộ, có thể đo bằng System.nanoTime():

    long startedAt = System.nanoTime();

    Result result = handleRequest();

    long elapsedNanos = System.nanoTime() - startedAt;
    recordLatency(elapsedNanos);

System.nanoTime() phù hợp để đo khoảng thời gian vì nó dùng đồng hồ đơn điệu, không bị thay đổi bởi việc đồng bộ đồng hồ hệ thống hoặc chỉnh giờ. Không dùng System.currentTimeMillis() để đo duration nếu cần độ chính xác và tính đơn điệu.

Wall-clock time của request có thể bao gồm:

- Thời gian chờ request trong queue.
- Thời gian thread chờ scheduler cấp CPU.
- Thời gian chạy code trên CPU.
- Thời gian chờ lock hoặc monitor.
- Thời gian chờ connection pool hoặc semaphore.
- Thời gian chờ file, socket, database hoặc dịch vụ bên ngoài.
- Thời gian pause do GC, safepoint hoặc CPU throttling.
- Thời gian chuyển tiếp giữa các tác vụ bất đồng bộ.

Vì thế, latency cao không đồng nghĩa CPU usage cao.

### 2.2. CPU time

CPU time là thời gian thread hoặc process thực sự được CPU thực thi. Một thread có thể tồn tại trong 10 giây nhưng chỉ nhận 200 ms CPU time nếu phần lớn thời gian nó block hoặc chờ.

Đối với một thread, CPU time thường bao gồm thời gian chạy ở user mode và có thể bao gồm system mode tùy cách hệ điều hành/JVM cung cấp số liệu. Nó không bao gồm thời gian thread ngủ, chờ monitor, chờ socket hoặc nằm trong queue.

CPU time của process là tổng thời gian CPU được tính cho các thread thuộc process. Trên máy nhiều core, tổng CPU time có thể tăng nhanh hơn wall-clock time vì nhiều thread chạy song song.

### 2.3. Waiting time

Waiting time là khái niệm phân tích, không phải lúc nào cũng có một metric duy nhất đo trực tiếp được. Nó có thể gồm nhiều loại:

| Loại chờ | Ví dụ | Nơi cần kiểm tra |
|---|---|---|
| Queue wait | Request nằm trong executor queue | Queue depth, task age, thời gian submit-to-start |
| Scheduler wait | Thread sẵn sàng nhưng chưa được cấp CPU | Run queue, CPU quota, throttling |
| Lock wait | Thread chờ synchronized hoặc Lock | Thread dump, monitor contention, lock profile |
| Pool wait | Chờ connection, semaphore permit hoặc buffer | Active/idle/pending, acquire latency |
| I/O wait | Chờ file, socket, database hoặc dịch vụ ngoài | I/O latency, socket metrics, client timeout |
| Condition wait | Chờ event, message hoặc trạng thái thay đổi | WAITING/TIMED_WAITING, queue/event metrics |
| Runtime pause | GC hoặc safepoint pause | GC log, JFR, safepoint log |

Với một request chạy trên một thread đồng bộ, có thể dùng mô hình gần đúng:

    Wall-clock time
      ≈ CPU time
      + thời gian chờ
      + các khoảng chuyển tiếp/đo lường

Đây là mô hình tư duy, không phải phép cộng chính xác trong mọi hệ thống. Một request bất đồng bộ có thể chuyển qua nhiều thread; thời gian chờ và CPU time phải được tổng hợp theo trace hoặc task context. Một khoảng GC pause cũng có thể làm request đứng lại dù thread không ở trạng thái WAITING.

## 3. Ví dụ: request chậm nhưng CPU thấp

Giả sử một request được đo như sau:

| Thành phần | Thời gian |
|---|---:|
| Tổng latency | 1.000 ms |
| CPU time của thread xử lý | 80 ms |
| Chờ connection pool | 250 ms |
| Chờ database | 500 ms |
| Chờ queue và scheduler | 120 ms |
| Phần còn lại | 50 ms |

Trong ví dụ, CPU chỉ chiếm khoảng 8% wall-clock time. Tối ưu thuật toán CPU có thể không cải thiện đáng kể latency. Cần tìm nguyên nhân pool wait hoặc database wait trước.

Một trường hợp khác:

| Thành phần | Thời gian |
|---|---:|
| Tổng latency | 100 ms |
| CPU time | 85 ms |
| Chờ I/O và pool | 10 ms |
| Phần còn lại | 5 ms |

Ở đây CPU chiếm phần lớn thời gian. Cần dùng profiler để tìm method tốn CPU, allocation quá nhiều, serialization, nén, mã hóa hoặc xử lý dữ liệu không hiệu quả.

Hai request có latency khác nhau nhưng cách chẩn đoán cũng khác nhau. Một số liệu latency đơn lẻ không đủ để chọn hướng tối ưu.

### 3.1. CPU time không phải thời gian của một core cố định

Nếu một process có 4 thread chạy song song, trong một giây wall-clock, tổng CPU time của process có thể tăng gần 4 giây nếu cả bốn thread đều chạy liên tục và có đủ CPU. Do đó, CPU percentage của process có thể vượt 100% trong các công cụ hiển thị theo một core.

Khi so sánh CPU usage, cần biết công cụ đang chuẩn hóa theo một core, tổng số core hay CPU quota của container. Không so sánh trực tiếp các phần trăm nếu cách chuẩn hóa khác nhau.

### 3.2. Request bất đồng bộ không thể đo bằng một thread duy nhất

Một request có thể bắt đầu trên thread HTTP, gửi một tác vụ sang executor, nhận callback trên event loop rồi tiếp tục xử lý ở thread khác. CPU time của thread đầu tiên không đại diện cho toàn request.

Với luồng bất đồng bộ, hãy dùng trace/span hoặc correlation ID để nối các đoạn xử lý. Ghi nhận thời điểm enqueue, task start, dependency start/end và response completion. Khi cần tính CPU time theo request, phải cộng CPU time của các đoạn thực thi thuộc request mà không cộng nhầm thời gian chờ hoặc thời gian của công việc nền không liên quan.

## 4. Đọc trạng thái thread trong JVM

Java cung cấp Thread.State với các trạng thái chính sau:

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| NEW | Thread đã tạo nhưng chưa start | Chưa thực thi |
| RUNNABLE | Thread đang chạy hoặc sẵn sàng chạy | Có thể đang dùng CPU hoặc chờ tài nguyên ở mức hệ điều hành |
| BLOCKED | Đang chờ lấy monitor intrinsic lock | Có contention trên synchronized |
| WAITING | Chờ thread khác thực hiện hành động không giới hạn thời gian | Ví dụ Object.wait(), join() hoặc LockSupport.park() |
| TIMED_WAITING | Chờ có thời hạn | Ví dụ sleep(), wait(timeout), join(timeout), parkNanos() |
| TERMINATED | Thread đã kết thúc | Không còn thực thi |

Điểm quan trọng là RUNNABLE không có nghĩa thread chắc chắn đang chạy trên CPU. Nó có thể đang sẵn sàng nhưng chưa được scheduler cấp CPU, hoặc đang chờ một hoạt động ở tầng hệ điều hành. Muốn biết thread có tiêu thụ CPU hay không, cần đối chiếu CPU time hoặc profiler.

### 4.1. RUNNABLE nhưng CPU thấp

Nếu nhiều thread ở trạng thái RUNNABLE nhưng process CPU thấp, có thể:

- Thread đang chờ một syscall hoặc tài nguyên hệ điều hành.
- CPU quota hoặc scheduler khiến thread chưa được chạy thường xuyên.
- Thread dump chụp đúng thời điểm ngắn khi thread chuyển trạng thái.
- Workload sử dụng native code hoặc I/O có cách biểu diễn trạng thái khác nhau.

Cần lấy nhiều thread dump cách nhau một khoảng và đối chiếu CPU time. Không kết luận busy loop chỉ từ một snapshot RUNNABLE.

### 4.2. BLOCKED: tranh chấp monitor

BLOCKED trong Java mô tả thread đang chờ monitor intrinsic lock, thường do synchronized. Nếu nhiều request cùng cần một lock được giữ lâu, throughput có thể bị giới hạn bởi critical section đó.

Thread dump thường cho biết thread đang blocked ở đâu và monitor nào đang được chờ hoặc được giữ. Cần xem thread owner, stack trace và thời gian giữ lock.

Một ví dụ:

    synchronized (sharedCache) {
        refreshCacheFromRemoteService();
    }

Nếu refreshCacheFromRemoteService() gọi mạng trong khi giữ monitor, các thread khác cần sharedCache sẽ phải chờ cả thời gian mạng. Nên rút ngắn critical section: lấy dữ liệu bên ngoài lock, sau đó cập nhật trạng thái dùng chung trong một vùng đồng bộ hóa ngắn nếu semantics cho phép.

### 4.3. WAITING và TIMED_WAITING

WAITING thường xuất hiện khi thread chờ một tín hiệu hoặc một công việc khác hoàn tất. TIMED_WAITING xuất hiện khi thread chờ có thời hạn, ví dụ Thread.sleep() hoặc parkNanos().

Không phải WAITING nào cũng là lỗi. Một worker đang chờ BlockingQueue.take() khi queue rỗng là hành vi bình thường. Một thread chờ Future.get() có thể hợp lệ nếu thời gian chờ được giới hạn và tác vụ có thể hoàn tất.

Cần hỏi thread đang chờ điều kiện gì, ai sẽ đánh thức nó, và điều kiện đó có thể không bao giờ xảy ra hay không.

## 5. Đo CPU time bằng ThreadMXBean

ManagementFactory.getThreadMXBean() cung cấp ThreadMXBean để đọc thông tin thread. Khi JVM và nền tảng hỗ trợ, có thể lấy CPU time theo thread.

Ví dụ:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();

    if (bean.isThreadCpuTimeSupported()) {
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long cpuNanos = bean.getThreadCpuTime(threadId);

        if (cpuNanos >= 0) {
            recordThreadCpuTime(threadId, cpuNanos);
        }
    }

Một số lưu ý:

- isThreadCpuTimeSupported() cho biết JVM có hỗ trợ đo CPU time hay không.
- isThreadCpuTimeEnabled() cho biết tính năng đang bật chưa.
- getThreadCpuTime() có thể trả về giá trị âm nếu thread không tồn tại hoặc phép đo không khả dụng.
- Việc bật CPU time có thể cần quyền quản trị trong một số runtime.
- Không phải mọi JVM hoặc nền tảng đều có cùng độ chính xác và overhead.

### 5.1. Tính CPU time trong một khoảng

Một mẫu CPU time đơn lẻ không cho biết thread đang bận bao nhiêu trong khoảng thời gian. Cần lấy hai mẫu:

    long cpuStart = bean.getThreadCpuTime(threadId);
    long wallStart = System.nanoTime();

    performWork();

    long wallElapsed = System.nanoTime() - wallStart;
    long cpuEnd = bean.getThreadCpuTime(threadId);
    long cpuElapsed = cpuEnd - cpuStart;

    double oneCoreRatio =
        (double) cpuElapsed / (double) wallElapsed;

Tỷ lệ này xấp xỉ phần wall-clock mà thread nhận CPU trên một core. Ví dụ, tỷ lệ 0,75 nghĩa là thread dùng khoảng 75% một core trong khoảng đo. Nếu thread bị block hoặc chờ, tỷ lệ sẽ thấp hơn.

Đoạn code trên phù hợp nhất với tác vụ chạy trên cùng một platform thread. Nếu performWork() chuyển sang thread khác hoặc bất đồng bộ, CPU time của thread hiện tại không đại diện toàn tác vụ.

### 5.2. Đo CPU time của process

ThreadMXBean có thể liệt kê thread ID và đọc CPU time từng thread. Có thể cộng các delta của thread đang tồn tại để ước lượng CPU time của JVM process, nhưng cần xử lý thread mới tạo, thread kết thúc giữa hai mẫu và thread ID không còn hợp lệ.

Ở môi trường production, số liệu process CPU từ hệ điều hành hoặc container thường phù hợp hơn để xem tổng mức sử dụng. ThreadMXBean hữu ích khi cần tìm thread cụ thể tiêu thụ CPU.

### 5.3. Đo thời gian chờ monitor

ThreadMXBean cũng có thể cung cấp thông tin contention như thời gian blocked và waited nếu tính năng contention monitoring được hỗ trợ và bật. Đây là dữ liệu hữu ích để tìm synchronized contention, nhưng không đại diện cho toàn bộ I/O wait hoặc mọi loại pool wait.

Không bật instrumentation chi tiết trên toàn hệ thống mà không đánh giá overhead. Hãy bật có chủ đích, lấy mẫu trong thời gian cần chẩn đoán và tắt nếu không còn cần thiết.

## 6. Đo wall-clock time và thời gian chờ theo từng giai đoạn

Để hiểu latency, nên chia request thành các span hoặc giai đoạn có ý nghĩa. Ví dụ:

    request received
       |
       v
    executor queue wait
       |
       v
    application processing
       |
       +----> connection pool acquire
       |             |
       |             v
       |         database query
       |
       +----> remote HTTP call
       |
       v
    response serialization
       |
       v
    response sent

Với mỗi giai đoạn, ghi start/end time bằng đồng hồ đơn điệu và correlation ID. Không cần log mọi lần gọi ở mức quá chi tiết; metric histogram và tracing thường phù hợp hơn.

Một bảng latency breakdown có thể gồm:

| Giai đoạn | Metric | Câu hỏi |
|---|---|---|
| Queue | Submit-to-start duration | Request chờ worker bao lâu? |
| Application | Handler duration | Code ứng dụng mất bao lâu? |
| Pool acquire | Acquire duration | Chờ connection hoặc permit bao lâu? |
| Database | Query duration | Database xử lý bao lâu? |
| HTTP dependency | Client duration | Chờ dịch vụ ngoài bao lâu? |
| Lock | Contention duration | Thread chờ vùng đồng bộ nào? |
| Serialization | Encode duration | CPU có bị dùng nhiều khi tạo response? |

Khi dùng tracing, cần phân biệt span duration với CPU time. Span thường đo wall-clock duration, bao gồm thời gian chờ. CPU profiling mới chỉ ra thời gian thực thi method trên CPU.

## 7. Tranh chấp tài nguyên và cách phân biệt với CPU-bound

Một ứng dụng có thể chậm vì nhiều thread cùng tranh một tài nguyên. Khi đó, tăng số thread có thể làm vấn đề tệ hơn.

### 7.1. Lock contention

Dấu hiệu:

- Nhiều thread BLOCKED ở cùng monitor.
- Stack trace hội tụ vào một synchronized method hoặc vùng code.
- CPU không nhất thiết cao vì thread chờ lock.
- Throughput tăng rất ít khi thêm worker.

Cách xử lý:

- Giảm thời gian giữ lock.
- Không gọi I/O trong critical section.
- Chia nhỏ lock hoặc dùng cấu trúc dữ liệu concurrent nếu phù hợp.
- Tránh lock toàn cục cho dữ liệu có thể phân vùng.
- Đo lại contention và throughput sau thay đổi.

### 7.2. Connection pool contention

Dấu hiệu:

- Nhiều request chờ acquire connection.
- Active connection thường sát giới hạn.
- CPU của ứng dụng có thể thấp trong khi latency cao.
- Database query có thể chậm hoặc connection lease kéo dài.

Cần phân biệt pool thiếu capacity với connection bị giữ quá lâu. Xem acquire wait, active/idle/pending, lease duration, query duration và tổng capacity của database. Tăng pool size khi database đã quá tải có thể làm latency tăng thêm.

### 7.3. Executor queue contention

Nếu request nằm trong queue, nó chưa thực thi nên CPU time của handler chưa tăng. Latency vẫn tăng vì thời gian chờ trước khi worker bắt đầu.

Theo dõi queue depth, task age, thời gian submit-to-start, số worker active và số task bị reject. Nếu queue tăng liên tục, tốc độ đến đang vượt tốc độ xử lý. Cần backpressure, giới hạn queue hoặc tăng capacity sau khi xác minh dependency phía sau có thể chịu tải.

### 7.4. I/O wait

Thread chờ database hoặc socket có thể không tiêu thụ CPU trong phần lớn thời gian. Cần đo connect, read, write và response duration; đồng thời kiểm tra timeout và trạng thái connection.

Đừng nhầm thời gian client chờ response với thời gian server xử lý CPU. Một dịch vụ ngoài có thể chậm do queue, lock hoặc tài nguyên riêng của nó.

### 7.5. GC và safepoint pause

GC pause có thể làm nhiều thread ứng dụng tạm dừng hoặc giảm tiến triển trong một khoảng. Request latency tăng dù CPU profile của handler không giải thích được toàn bộ khoảng dừng.

Đối chiếu GC log, pause duration, allocation rate, heap occupancy và JFR. Không nên kết luận mọi latency spike là do GC; cần so timestamp giữa request trace và runtime pause.

### 7.6. CPU throttling trong container

Container có CPU quota có thể bị throttled khi dùng hết ngân sách trong chu kỳ quota. Thread có thể sẵn sàng chạy nhưng không được thực thi cho tới chu kỳ tiếp theo. Kết quả là wall-clock time tăng trong khi lượng CPU time không tăng tương ứng.

Theo dõi CPU usage, quota, throttling periods và throttled time. Đánh giá cả giới hạn CPU của container lẫn số core thực tế mà node có thể cấp. Không nên chỉ nhìn CPU percentage trung bình vì throttling có thể tạo latency spike ngắn.

## 8. Dùng thread dump, JFR và profiler

### 8.1. Thread dump

Thread dump là ảnh chụp trạng thái thread tại một thời điểm. Nên lấy nhiều snapshot cách nhau một khoảng để xem trạng thái có ổn định hay thay đổi.

Tìm các mẫu:

- Nhiều thread cùng BLOCKED tại một monitor.
- Nhiều thread WAITING trên cùng queue hoặc future.
- Nhiều thread TIMED_WAITING trong sleep/polling.
- Một số thread RUNNABLE lặp lại cùng stack trace.
- Worker không đổi trạng thái qua nhiều snapshot.
- Thread giữ lock trong lúc thực hiện I/O hoặc thao tác dài.

Thread dump cho biết vị trí chờ và stack, nhưng không đo chính xác CPU time. Kết hợp với CPU profile và pool metrics để tìm nguyên nhân.

### 8.2. Java Flight Recorder

JFR có thể ghi lại các event về execution sample, thread park, monitor enter, socket I/O, file I/O, GC và nhiều sự kiện runtime khác tùy cấu hình. Nó giúp nối thời gian thực thi với thời gian chờ.

Dùng JFR để trả lời:

- Method nào tiêu thụ CPU nhiều?
- Thread nào chờ monitor và chờ trong bao lâu?
- Socket hoặc file I/O nào có latency cao?
- GC pause xảy ra lúc nào và kéo dài bao lâu?
- Có allocation burst hoặc lock contention trùng với latency spike không?

JFR có thể chạy với overhead thấp trong nhiều cấu hình production, nhưng cần chọn profile và thời gian ghi phù hợp. File recording có thể chứa dữ liệu nhạy cảm hoặc thông tin hệ thống; bảo vệ và giới hạn quyền truy cập.

### 8.3. CPU profiler và wall-clock profiler

CPU profiler lấy mẫu stack khi thread đang chạy trên CPU. Nó phù hợp để tìm hot method và thuật toán tốn CPU.

Wall-clock profiler lấy mẫu theo thời gian thực trôi qua, có thể bao gồm thread đang ngủ, block hoặc chờ. Nó hữu ích để tìm phần code có latency cao nhưng không tiêu thụ nhiều CPU.

Hai kiểu profile trả lời hai câu hỏi khác nhau:

| Loại profile | Mẫu được lấy khi nào? | Phù hợp để tìm |
|---|---|---|
| CPU profile | Thread đang được CPU thực thi | Hot method, tính toán nặng, allocation/serialization tốn CPU |
| Wall-clock profile | Theo thời gian thực trôi qua | I/O wait, lock wait, pool wait, sleep và latency dài |

Nếu CPU profile không cho thấy method nào chiếm nhiều CPU nhưng wall-clock profile cho thấy stack của request tồn tại lâu, hãy điều tra thời gian chờ ở dependency và tài nguyên dùng chung.

## 9. Quy trình chẩn đoán từ triệu chứng tới nguyên nhân

### Bước 1: Xác định triệu chứng

Phân loại vấn đề là:

- CPU usage cao.
- Latency cao nhưng CPU thấp.
- CPU cao và throughput thấp.
- Một thread hoặc một core nóng.
- Nhiều thread bị block hoặc chờ.
- Latency tăng theo số worker hoặc số replica.

Xác định phạm vi process, container, endpoint và khoảng thời gian.

### Bước 2: So sánh wall-clock với CPU time

Lấy request latency, process CPU time hoặc CPU usage, và CPU time theo thread nếu có thể. Nếu wall-clock cao nhưng CPU time thấp, tập trung vào waiting time. Nếu CPU time cao gần bằng hoặc vượt wall-clock theo mức song song, tập trung vào CPU profile.

### Bước 3: Tách latency theo giai đoạn

Kiểm tra queue wait, handler time, pool acquire, database query, HTTP call, lock contention và serialization. Xác định giai đoạn nào chiếm phần lớn thời gian.

### Bước 4: Lấy thread dump và profile

Lấy nhiều thread dump. Dùng JFR hoặc profiler để phân biệt thread chạy CPU với thread chờ. Với hot thread, xem stack trace và CPU time. Với blocked thread, tìm owner của lock.

### Bước 5: Kiểm tra capacity và tranh chấp

Đối chiếu:

- Executor active workers và queue depth.
- Connection pool active, idle, pending và acquire timeout.
- Semaphore permit và thời gian acquire.
- Lock contention và thời gian giữ lock.
- Socket/file I/O duration.
- CPU quota và throttling.
- GC pause và allocation rate.

### Bước 6: Chọn thay đổi ở đúng tầng

Ví dụ:

- CPU-bound: tối ưu thuật toán, giảm allocation, batch hoặc giới hạn concurrency.
- Lock-bound: rút ngắn critical section, giảm chia sẻ hoặc phân vùng dữ liệu.
- Pool-bound: sửa leak, giảm lease duration hoặc điều chỉnh capacity theo dependency.
- Queue-bound: backpressure, giới hạn queue hoặc cân bằng worker.
- I/O-bound: timeout, connection reuse, tối ưu truy vấn hoặc cải thiện dependency.
- Throttling-bound: điều chỉnh CPU request/limit hoặc giảm tải phù hợp với quota.
- GC-bound: giảm allocation không cần thiết, xem lại heap và object retention.

### Bước 7: Xác minh sau thay đổi

So sánh trước và sau trên cùng loại tải:

- p50, p95, p99 latency.
- CPU time và CPU usage.
- Throughput và error rate.
- Queue wait và pool acquire duration.
- Lock contention và I/O latency.
- GC pause và CPU throttling.

Một thay đổi tốt cần cải thiện triệu chứng mục tiêu mà không chuyển nút nghẽn sang dependency khác.

## 10. Ví dụ tổng hợp: tìm nguyên nhân latency tăng

Giả sử sau một lần triển khai, p95 latency tăng từ 200 ms lên 1,2 giây. CPU container chỉ khoảng 25%. Thread dump cho thấy nhiều worker đang chờ connection pool.

Đo tiếp cho thấy:

- CPU time trung bình của request thread chỉ tăng nhẹ.
- Pool active luôn ở mức tối đa.
- Acquire wait tăng từ vài ms lên 700 ms.
- Database query duration tăng từ 50 ms lên 300 ms.
- Một số code path giữ connection trong lúc gọi HTTP service.

Kết luận: request chậm chủ yếu do chờ pool và thời gian giữ connection. Tối ưu CPU không giải quyết nút nghẽn chính. Cần rút ngắn phạm vi lease, không giữ connection khi gọi HTTP, và đánh giá truy vấn database. Sau thay đổi, xác minh acquire wait, query duration và p95 latency cùng giảm.

Một tình huống khác: p95 latency tăng, CPU container đạt quota và thread dump có nhiều RUNNABLE. CPU profile cho thấy một method serialize JSON chiếm phần lớn mẫu. Khi giảm kích thước payload và tối ưu serialization, CPU time mỗi request giảm và throughput tăng. Đây là CPU-bound, khác với trường hợp pool-bound.

## 11. Những lỗi diễn giải thường gặp

1. **Thấy RUNNABLE rồi kết luận thread đang dùng CPU.** RUNNABLE cũng có thể là thread sẵn sàng chạy hoặc đang chờ tài nguyên ở tầng hệ điều hành. Cần đối chiếu CPU time.
2. **Thấy CPU thấp rồi kết luận ứng dụng rảnh.** Thread có thể đang chờ database, socket, lock hoặc pool; latency vẫn cao.
3. **Dùng latency thay cho CPU time.** Latency đo thời gian người dùng chờ, không đo năng lực CPU tiêu thụ.
4. **Cộng CPU time của thread rồi so trực tiếp với wall-clock mà quên song song.** Nhiều thread có thể dùng CPU đồng thời nên tổng CPU time lớn hơn wall-clock.
5. **Chỉ lấy một thread dump.** Một snapshot không thể hiện được thread có đang tiến triển hay bị kẹt lâu.
6. **Tăng worker khi thấy request chậm.** Nếu nút nghẽn là pool hoặc dependency, tăng worker có thể làm số thread chờ và áp lực tài nguyên tăng.
7. **Chỉ dùng CPU profiler để tìm mọi loại latency.** CPU profiler bỏ qua phần lớn thời gian thread không chạy trên CPU; cần wall-clock profile và tracing.
8. **Bỏ qua CPU quota.** Process có thể chưa đạt 100% theo cách hiển thị nhưng container vẫn bị throttling theo quota hoặc cpuset.
9. **Đo thời gian bằng đồng hồ không đơn điệu.** Dùng nanoTime cho duration để tránh sai lệch khi đồng hồ hệ thống thay đổi.
10. **Không nối các span bất đồng bộ.** Đo một thread hoặc một method riêng lẻ có thể bỏ sót CPU time và wait time của các tác vụ con.

## 12. Checklist review và vận hành

Khi điều tra hoặc review một luồng xử lý, hãy xác nhận:

- Có metric wall-clock latency và histogram theo endpoint hoặc loại tác vụ.
- Có cách đo CPU usage của process/container và CPU quota/throttling.
- Có thể lấy CPU time theo thread khi JVM hỗ trợ.
- Có trace hoặc span để tách queue, application, pool và dependency time.
- Thread dump được lấy nhiều lần khi cần điều tra.
- RUNNABLE được đối chiếu với CPU time hoặc profiler trước khi kết luận.
- BLOCKED được nối với monitor owner và critical section.
- WAITING/TIMED_WAITING có điều kiện đánh thức và timeout phù hợp.
- Connection pool, executor queue và semaphore có metric active/pending/wait.
- I/O timeout và latency được đo riêng theo dependency.
- GC pause và safepoint được đối chiếu với latency spike.
- CPU profiler và wall-clock profiler được dùng cho đúng câu hỏi.
- Các thay đổi được xác minh bằng p95/p99, throughput, CPU và waiting metrics.
- Khi tăng concurrency, capacity của database, HTTP service và container vẫn đáp ứng được.

Phân biệt CPU time với thời gian chờ là bước đầu để chọn đúng hướng tối ưu. CPU time cao cho thấy công việc thực sự cần nhiều năng lực xử lý. Wall-clock cao nhưng CPU time thấp cho thấy phần lớn thời gian đang nằm ở một điểm chờ hoặc một giới hạn tài nguyên. Khi kết hợp metric, thread dump, tracing và profiling, nhóm vận hành có thể xác định chính xác nơi request tiêu tốn thời gian và xử lý đúng nút nghẽn.

