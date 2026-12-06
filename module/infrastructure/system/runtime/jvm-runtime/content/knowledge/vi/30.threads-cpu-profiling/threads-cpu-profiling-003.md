# Phân biệt tính toán CPU, vòng lặp bận và chờ I/O

Khi một service phản hồi chậm, nguyên nhân có thể nằm ở việc thread đang thực hiện tính toán, liên tục kiểm tra một điều kiện trong vòng lặp bận, hoặc chờ dữ liệu từ mạng, đĩa và hệ thống bên ngoài. Ba trường hợp này có thể tạo ra cùng một triệu chứng ở tầng ứng dụng là request chưa hoàn tất, nhưng chúng sử dụng CPU và tài nguyên theo cách rất khác nhau.

- **Tính toán CPU (CPU-bound):** thread thực thi instruction và phép tính trong phần lớn thời gian. CPU time tăng gần với wall-clock time của thread khi nó chạy liên tục.
- **Vòng lặp bận (busy-wait/spin):** thread liên tục kiểm tra điều kiện hoặc trạng thái, dù chưa có công việc hữu ích để thực hiện. Nó tiêu thụ CPU để chờ một sự kiện.
- **Chờ I/O (I/O-bound):** tiến trình cần dữ liệu hoặc thao tác từ socket, file, database hay thiết bị. Thread dành phần lớn thời gian chờ hoàn tất, nên wall-clock time có thể lớn trong khi CPU time thấp.

Phân biệt đúng giúp chọn công cụ chẩn đoán và cách xử lý. CPU-bound thường cần profiling và tối ưu thuật toán; busy-wait cần xem lại cơ chế đồng bộ/chờ; I/O-bound cần đo latency, throughput, connection pool, queue và hệ thống phụ thuộc. Tăng số thread hoặc tăng heap không tự giải quyết được cả ba loại vấn đề.

Bài học thuộc chương **Phân tích luồng và CPU** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách nhận diện ba kiểu hoạt động bằng CPU time, wall time, thread dump, JFR và công cụ hệ điều hành, cùng các ví dụ Java và quy trình điều tra thực tế.

## 1. Ba kiểu hoạt động nhìn từ CPU và thời gian

### 1.1 CPU-bound computation

Một tác vụ CPU-bound dành phần lớn thời gian thực thi code trên CPU. Ví dụ:

- Mã hóa/giải mã, nén dữ liệu.
- Tính toán số học, hashing hoặc kiểm tra chữ ký.
- Parse hoặc biến đổi dữ liệu lớn trong bộ nhớ.
- Render, xử lý ảnh hoặc tính toán mô hình.
- Sắp xếp, tìm kiếm hoặc xử lý graph trên tập dữ liệu lớn.

Khi CPU có thể cấp phát thời gian chạy cho thread, CPU time tăng nhanh. Nếu tác vụ đơn luồng chạy liên tục trong một giây, CPU time của thread có thể xấp xỉ một giây. Nếu nó bị preempt, bị giới hạn quota hoặc chia sẻ CPU với thread khác, CPU time có thể thấp hơn wall time.

### 1.2 Busy-wait hoặc spin loop

Busy-wait là một thread liên tục đọc trạng thái để phát hiện sự kiện:

~~~java
while (!ready) {
    // tiếp tục kiểm tra
}
~~~

Trong lúc điều kiện chưa đúng, thread vẫn runnable và tiêu thụ CPU. Nó đang chờ về mặt logic nhưng không nhường CPU. Nếu có nhiều thread cùng spin, chúng có thể tranh chấp core, tăng context switching và làm chậm thread đang cần CPU để hoàn tất sự kiện.

Spin có thể hữu ích trong một số vùng đồng bộ cực ngắn, độ trễ rất thấp và có kiểm soát. Dùng spin vô hạn để chờ I/O, network response hoặc công việc có thời gian không xác định thường lãng phí CPU.

### 1.3 I/O-bound

Tác vụ I/O-bound thường dành nhiều thời gian đợi một thao tác bên ngoài:

- Đọc response từ socket hoặc gọi HTTP service.
- Đợi database query hoàn tất.
- Đọc/ghi file hoặc object storage.
- Đợi message broker hoặc thiết bị.
- Đợi lock hoặc semaphore đại diện cho tài nguyên giới hạn; đây là chờ đồng bộ, không nhất thiết là I/O.

Ví dụ:

~~~java
byte[] response = inputStream.readNBytes(4096);
~~~

Thread có thể phải đợi dữ liệu đến. Trong thời gian đợi, CPU time của thread thường tăng ít hơn wall time. Với API blocking, thread có thể không thực thi code Java trong phần lớn thời gian đó.

### 1.4 So sánh nhanh

| Đặc điểm | CPU-bound | Busy-wait | I/O-bound |
|---|---|---|---|
| Công việc chính | Tính toán hữu ích | Kiểm tra lặp lại để chờ | Chờ thao tác/dữ liệu bên ngoài |
| CPU time | Cao | Cao dù ít tiến triển | Thường thấp trong lúc chờ |
| Wall time | Phụ thuộc lượng tính toán và CPU | Có thể kéo dài trong lúc spin | Thường bị chi phối bởi I/O latency |
| Thread khi quan sát | Thường RUNNABLE | Thường RUNNABLE | Có thể WAITING, TIMED_WAITING hoặc RUNNABLE tùy API/runtime |
| Tín hiệu hệ thống | CPU utilization cao | CPU cao, ít throughput hữu ích | I/O latency/queue hoặc wait duration cao |
| Hướng điều tra | Hot methods, algorithm, allocation | Polling loop, synchronization | Socket/file/DB latency, pool và downstream |

Không phân loại chỉ dựa trên một cột trong thread dump. Cần kết hợp CPU time, stack trace lặp lại, JFR events và metrics của hệ thống phụ thuộc.

## 2. CPU time và wall-clock time

### 2.1 Hai phép đo trả lời hai câu hỏi khác nhau

- **Wall-clock time** là thời gian thực trôi qua từ lúc bắt đầu tới lúc kết thúc.
- **CPU time** là tổng thời gian CPU thực sự thực thi thread hoặc process.

Ví dụ một request mất 800 ms wall time, trong đó thread dùng 40 ms CPU và chờ database 760 ms. Request đó chủ yếu bị giới hạn bởi I/O/database. Một request khác mất 800 ms và dùng 760 ms CPU thì nhiều khả năng CPU-bound hoặc spin.

### 2.2 Tỷ lệ CPU time trên wall time

Với một thread đơn:

\[
CPU\ ratio = \frac{Thread\ CPU\ time}{Elapsed\ wall\ time}
\]

Tỷ lệ gần 1 cho thấy thread dùng gần một core trong phần lớn khoảng đo. Tỷ lệ thấp cho thấy thread thường chờ, bị deschedule hoặc không được cấp CPU. Một thread bị CPU quota throttling cũng có thể có CPU ratio thấp dù muốn chạy liên tục.

Với process nhiều thread, tổng CPU time có thể vượt wall time vì nhiều thread chạy song song. Ví dụ tổng 4 CPU-seconds trong một giây wall time tương ứng trung bình khoảng bốn core bận trong khoảng đó, nếu không bị ảnh hưởng bởi cách đo hoặc quota.

### 2.3 Không nhầm phần trăm CPU giữa các công cụ

Một số công cụ hiển thị 100% là một logical CPU bận; công cụ khác chuẩn hóa theo toàn máy hoặc theo quota container. Trước khi diễn giải, xác định:

- Phần trăm được tính theo một core hay toàn máy.
- Máy có bao nhiêu logical CPUs.
- Container được cấp bao nhiêu CPU quota/cpuset.
- Metric là process CPU, thread CPU hay host CPU.

Trong container, process có thể chạm quota dù host vẫn còn CPU nhàn rỗi. CPU throttling có thể làm wall time tăng mà thread không có đủ CPU time để tiến triển.

## 3. CPU-bound không đồng nghĩa với CPU utilization cao toàn máy

Một tác vụ đơn luồng có thể chiếm gần 100% một core nhưng chỉ chiếm một phần nhỏ tổng CPU của máy nhiều core. Ngược lại, nhiều request CPU-bound chạy đồng thời có thể làm mọi core bận.

Các dấu hiệu thường gặp:

- Process CPU cao và thread CPU time tập trung ở một số thread.
- Nhiều sample JFR ExecutionSample lặp lại cùng call stack.
- Thread dump nhiều lần cho thấy cùng thread ở các method tính toán.
- Throughput không tăng khi tăng concurrency vì CPU đã bão hòa.
- Run queue hoặc CPU throttling tăng.

Nếu CPU thấp nhưng latency cao, hãy kiểm tra I/O, lock contention, queueing, rate limiting và downstream. CPU thấp không tự chứng minh I/O; thread có thể chờ monitor, park, semaphore hoặc scheduler.

## 4. Nhận diện busy-wait và spin loop

### 4.1 Busy-wait trong code

Một vòng lặp bận thường có dạng:

~~~java
while (!completed) {
    // poll trạng thái
}
~~~

Nếu completed không được cập nhật trong thời gian dài, thread vẫn liên tục chạy. Một biến thể dùng timeout:

Trong Java, biến điều kiện phải có cơ chế bảo đảm visibility giữa các thread, chẳng hạn volatile, AtomicBoolean hoặc truy cập dưới cùng một lock. Nếu không, vòng lặp có thể đọc giá trị cũ do data race và tối ưu của compiler/JIT.

~~~java
long deadline = System.nanoTime() + timeoutNanos;
while (!completed && System.nanoTime() < deadline) {
    // spin cho tới khi hoàn tất hoặc hết hạn
}
~~~

Timeout ngăn vòng lặp chạy vô hạn nhưng không làm nó miễn phí. Trong thời gian spin, thread vẫn sử dụng CPU và có thể gây contention với thread cần cập nhật completed.

### 4.2 Busy-wait có thể bị che khuất

Trong thread dump, busy-wait thường hiện ở trạng thái RUNNABLE với stack trace lặp lại tại cùng vòng lặp. Một dump đơn lẻ không cho biết thread đã ở đó bao lâu. Chụp nhiều thread dump cách nhau một khoảng thời gian và so sánh:

- Cùng thread ID/name có ở cùng stack không?
- Stack có lặp lại trong nhiều lần không?
- CPU time của thread có tăng nhanh không?
- Throughput hoặc event progress có tăng tương ứng không?

Nếu stack giống nhau và CPU time tăng nhưng trạng thái nghiệp vụ không tiến triển, đó là dấu hiệu của spin/polling không hiệu quả.

### 4.3 Thread.onSpinWait()

Java cung cấp Thread.onSpinWait() để báo cho runtime/CPU rằng thread đang trong spin-wait loop:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

Hint này có thể giúp kiến trúc CPU tối ưu spin behavior, nhưng không biến vòng lặp thành blocking wait và không bảo đảm giảm CPU trên mọi nền tảng. Dùng nó khi spin thực sự ngắn và có lý do về latency; không dùng để hợp thức hóa vòng lặp chờ dài.

### 4.4 Dùng wait/notify, LockSupport hoặc cấu trúc đồng bộ

Nếu thread phải đợi một sự kiện không có thời hạn rất ngắn, nên dùng cơ chế chờ có thể park:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
}
~~~

Thread gọi wait() nhường monitor và chuyển sang trạng thái chờ cho tới khi được notify/notifyAll, interrupt hoặc timeout. Điều kiện cần kiểm tra trong while vì wakeup có thể là spurious hoặc điều kiện chưa được đáp ứng.

Với concurrent utilities, dùng BlockingQueue, CountDownLatch, Semaphore, CompletableFuture hoặc các abstraction phù hợp thay vì tự viết polling loop.

### 4.5 Polling có thể là yêu cầu thiết kế

Polling định kỳ có thể phù hợp khi hệ thống ngoài chỉ cung cấp API kiểm tra trạng thái, cần phát hiện thay đổi theo chu kỳ đã định, có giới hạn tần suất/backoff/timeout và độ trễ phát hiện là chấp nhận được.

Polling không nên chạy tight loop. Dùng khoảng nghỉ, exponential backoff có jitter, giới hạn thời gian và hủy khi request hết hạn. Nếu hệ thống hỗ trợ callback, event, notification hoặc long polling, cân nhắc dùng cơ chế đó để giảm request thăm dò.

## 5. Nhận diện I/O wait

### 5.1 Blocking I/O

Với blocking socket/file API, thread gọi thao tác và không tiếp tục cho tới khi dữ liệu hoặc kết quả sẵn sàng:

~~~java
try (InputStream in = socket.getInputStream()) {
    byte[] buffer = new byte[8192];
    int count = in.read(buffer);
    process(buffer, count);
}
~~~

Nếu peer gửi dữ liệu chậm hoặc không gửi, wall time của request tăng trong khi CPU time của thread có thể rất thấp. Thread có thể đang chờ trong native I/O path.

### 5.2 Non-blocking và asynchronous I/O

Non-blocking I/O cho phép một thread kiểm tra hoặc nhận thông báo khi channel sẵn sàng, thay vì giữ một thread riêng chờ mỗi socket. Java NIO cung cấp SocketChannel, Selector và các API asynchronous.

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);
// Đăng ký channel với Selector và xử lý key khi có readiness.
~~~

Non-blocking không có nghĩa là không bao giờ chờ. Selector/event loop vẫn có thể park để đợi readiness; điểm khác là một thread có thể quản lý nhiều channel và không cần busy-poll từng channel.

### 5.3 I/O wait khác lock wait

Một thread có thể có CPU thấp vì đang chờ socket/file/database I/O, monitor lock, LockSupport/synchronizer, queue/semaphore/latch/future hoặc sleep theo lịch. Các trạng thái chờ có nguyên nhân và cách xử lý khác nhau. Cần đọc stack trace và event timeline, không gộp mọi thread không chạy thành I/O-bound.

### 5.4 Database và remote service

Khi code gọi JDBC hoặc HTTP client đồng bộ, thời gian chờ thường nằm trong driver/client hoặc socket layer. Hãy đo:

- Connection acquisition time.
- DNS/connect/TLS latency nếu có.
- Time to first byte và response body read.
- Database execution time và lock wait ở database.
- Retry count, timeout count và connection pool pending queue.
- Downstream saturation và rate limit.

Nếu thread chờ lấy connection từ pool, request chưa chắc đã gửi I/O tới database. Đó là pool wait; tăng số thread có thể làm hàng đợi dài hơn nếu pool/database đã bão hòa.

## 6. Java Thread.State và những giới hạn khi đọc thread dump

### 6.1 Sáu trạng thái Java

Java định nghĩa các trạng thái thread:

| State | Ý nghĩa |
|---|---|
| NEW | Đã tạo nhưng chưa start. |
| RUNNABLE | Đang chạy trong JVM hoặc sẵn sàng chạy; có thể bao gồm thread đang chờ tài nguyên hệ điều hành như I/O. |
| BLOCKED | Đang chờ lấy intrinsic monitor lock để vào/tiếp tục synchronized block. |
| WAITING | Đang chờ vô thời hạn một thread khác thực hiện hành động cụ thể. |
| TIMED_WAITING | Đang chờ trong thời hạn, ví dụ sleep, timed wait hoặc timed park. |
| TERMINATED | Đã kết thúc. |

### 6.2 RUNNABLE không đồng nghĩa với đang dùng CPU

Thread dump có thể hiển thị thread ở RUNNABLE trong khi thread đang nằm trong native socket read hoặc một lời gọi hệ điều hành. Vì vậy:

- RUNNABLE không chứng minh thread đang bận CPU.
- WAITING không chứng minh thread đang chờ I/O.
- BLOCKED trong Java thường chỉ việc chờ intrinsic monitor, không phải mọi loại block.
- TIMED_WAITING có thể là sleep, timed park hoặc timed wait.

Để biết thread có thực sự tiêu thụ CPU, lấy CPU time theo thread hoặc dùng OS thread-level metrics/profiler.

### 6.3 Đọc stack trace theo nguyên nhân

Ví dụ stack có thể gợi ý:

| Stack/operation | Hướng điều tra |
|---|---|
| Method tính toán lặp lại | CPU-bound hoặc busy-wait; kiểm tra CPU time và JFR samples. |
| SocketInputStream/socket read | Network I/O hoặc peer chậm; kiểm tra socket/client metrics. |
| FileChannel/native read | File/storage I/O; kiểm tra latency và throughput thiết bị. |
| Object.wait | Monitor wait/condition; kiểm tra notify và điều kiện. |
| LockSupport.park | Synchronizer, queue, future hoặc executor; xem ai sẽ unpark. |
| Thread.sleep | Delay có chủ đích, retry/backoff hoặc polling; kiểm tra cadence. |
| BLOCKED tại synchronized | Contended monitor; tìm owner và thời gian giữ lock. |

Stack frame là manh mối, không phải kết luận. Một thread có thể nằm trong framework method trong khi nguyên nhân thực nằm ở peer, lock owner hoặc queue phía trước.

## 7. Đo CPU time theo thread trong Java

### 7.1 ThreadMXBean

ThreadMXBean có thể cung cấp CPU time cho thread trên JVM hỗ trợ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();
if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    long id = Thread.currentThread().threadId();
    long cpuNanos = threads.getThreadCpuTime(id);
    System.out.println("thread CPU ns = " + cpuNanos);
}
~~~

Thread.currentThread().threadId() có từ Java 19; trên các JDK cũ hơn có thể dùng getId(). CPU time có thể không được hỗ trợ hoặc bị vô hiệu hóa bởi runtime/security policy. Giá trị âm có thể biểu thị không có số liệu.

### 7.2 Đo delta, không chỉ đọc một giá trị

CPU time thường là bộ đếm tích lũy từ khi thread bắt đầu. Để đo một khoảng:

~~~java
long cpuBefore = threads.getThreadCpuTime(id);
long wallBefore = System.nanoTime();

runTask();

long wallElapsed = System.nanoTime() - wallBefore;
long cpuElapsed = threads.getThreadCpuTime(id) - cpuBefore;
~~~

Nếu task chạy trên nhiều thread, lấy CPU time của thread thực hiện hoặc tổng hợp các thread liên quan. Đo trong một khoảng đại diện và tránh thêm instrumentation nặng vào đường xử lý.

### 7.3 Đo process CPU time

ThreadMXBean chỉ đo thread CPU time. Để đo process/host CPU, dùng OS metrics, container metrics hoặc runtime telemetry tương ứng. Không cộng CPU time của một thread rồi coi là tổng CPU của process.

### 7.4 Chi phí và độ chính xác

Bật CPU-time measurement có chi phí nhỏ nhưng không bằng nhau trên mọi platform. Dùng lấy mẫu hoặc đo có mục tiêu, không truy vấn từng thread quá dày trong production. Kiểm tra hỗ trợ và cấu hình trên đúng JDK.

## 8. Chẩn đoán bằng thread dump

### 8.1 Chụp thread dump bằng jcmd

~~~bash
jcmd <pid> Thread.print -l
~~~

Lệnh in stack trace của các thread và thông tin monitor/lock theo khả năng của runtime. Lưu timestamp cùng dump để so sánh. Trên một số JDK có thể dùng jstack; kiểm tra cú pháp và quyền attach của môi trường thực tế.

### 8.2 Chụp nhiều lần

Một thread dump là snapshot. Để phân biệt thread đang chạy, spin hay chờ:

1. Chụp dump thứ nhất và ghi timestamp.
2. Đợi một khoảng ngắn phù hợp với latency của hệ thống.
3. Chụp dump thứ hai.
4. So sánh thread name, Java thread ID, native thread ID và stack frames.
5. Đối chiếu với CPU time hoặc OS thread CPU.

Stack lặp lại ở một method tính toán cùng CPU time tăng là dấu hiệu CPU-bound. Stack lặp lại ở vòng poll cùng CPU time tăng nhưng không có tiến triển gợi ý busy-wait. Stack ở socket read lặp lại với CPU thấp có thể là I/O wait, nhưng cần xác nhận bằng client/OS metrics.

### 8.3 BLOCKED và deadlock

Thread ở BLOCKED thường đang chờ intrinsic monitor. Kiểm tra monitor owner, lock identity và chuỗi lock acquisition. Nếu nhiều thread chờ cùng một lock, thread giữ lock có thể là bottleneck.

Deadlock là chu trình chờ lock mà các thread không thể tiến triển; nó khác với I/O chậm hoặc CPU-bound. Thread dump thường có thể báo deadlock nếu JVM phát hiện monitor deadlock. Lock contention cũng có thể gây latency cao dù CPU thấp.

### 8.4 Không kết luận từ thread state đơn lẻ

Thread state không chứa toàn bộ lịch sử. Một thread có thể chuyển từ RUNNABLE sang WAITING rất nhanh giữa hai dump. Lấy nhiều snapshot và kết hợp JFR/CPU metrics để có timeline.

## 9. Quan sát theo thread ở hệ điều hành

Các lệnh dưới đây là ví dụ Linux; option và quyền phụ thuộc distribution/container:

### 9.1 Xem thread CPU

~~~bash
top -H -p <pid>
~~~

top -H hiển thị các thread của process. Thread có CPU cao có thể là CPU-bound hoặc busy-wait. Ghi TID của thread và đối chiếu với native thread ID trong thread dump.

Có thể dùng:

~~~bash
pidstat -t -p <pid> 1
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
~~~

pidstat cho thấy CPU usage theo thread qua các khoảng đo; ps có thể hiển thị trạng thái và CPU của từng LWP. Các lệnh này phụ thuộc sysstat/procps và quyền trong container.

### 9.2 Đối chiếu native TID với thread dump

Trong HotSpot thread dump, trường nid thường biểu diễn native thread ID ở dạng hexadecimal. Công cụ OS có thể hiển thị TID ở dạng decimal. Chuyển đổi đúng hệ cơ số trước khi ghép hai bản ghi; không nhầm nid với Java thread ID.

Thread có CPU cao trong top -H cần được ánh xạ tới stack tương ứng. Nếu CPU cao tập trung ở một native thread nhưng stack Java không rõ, xem native frames, JNI hoặc profiler hỗ trợ native sampling.

### 9.3 Kiểm tra CPU saturation và throttling

~~~bash
vmstat 1
mpstat -P ALL 1
~~~

Quan sát run queue, CPU idle, system/user time và mức sử dụng từng core. Trong container, kiểm tra cgroup CPU quota/throttling metrics và cpuset. Process có thể bị throttled dù host còn CPU.

### 9.4 Kiểm tra I/O

~~~bash
iostat -xz 1
~~~

Đối chiếu device latency, queue depth, throughput và utilization với thời điểm request chậm. Với network, kiểm tra socket metrics, retransmits, connection count và downstream latency. Một thiết bị có utilization cao chưa tự chứng minh nó là bottleneck; cần tương quan với latency của ứng dụng.

### 9.5 Công cụ tracing

perf, eBPF tools hoặc strace có thể cung cấp thêm bằng chứng về CPU samples, scheduler, syscalls và I/O. Attach tracing vào production có thể tạo overhead hoặc cần quyền cao; bắt đầu bằng mức sampling/trace nhỏ và thử trên staging khi có thể.

## 10. Phân tích bằng Java Flight Recorder

### 10.1 Recording có profile settings

Có thể bắt đầu recording ngắn trên JVM đang chạy:

~~~bash
jcmd <pid> JFR.start name=thread-cpu settings=profile duration=5m filename=/var/tmp/thread-cpu.jfr
~~~

Kiểm tra recording:

~~~bash
jcmd <pid> JFR.check
jfr summary /var/tmp/thread-cpu.jfr
~~~

JFR profile thường thu thập execution samples và các event chẩn đoán khác. Event, threshold, period và stack trace phụ thuộc JDK/settings. Recording cũng có overhead; chọn duration và event theo câu hỏi.

### 10.2 Execution samples

ExecutionSample ghi nhận stack của thread đang thực thi tại thời điểm lấy mẫu. Nếu một method hoặc vòng lặp xuất hiện nhiều trong sample, nó có thể chiếm nhiều CPU. Sampling là ước lượng thống kê, không phải trace từng instruction hay đo chính xác thời gian của mọi method.

Một busy loop có thể xuất hiện lặp lại ở cùng stack dù không tạo throughput hữu ích. Đối chiếu sample với CPU time và tiến triển nghiệp vụ để phân biệt computation với spin.

### 10.3 Thread CPU load

Trên runtime có hỗ trợ, event jdk.ThreadCPULoad cung cấp thông tin tải CPU theo thread trong các khoảng sampling. Dùng để xác định thread nào tiêu thụ CPU, sau đó xem execution samples để tìm stack. Event và field có thể thay đổi theo JDK; kiểm tra metadata của recording.

### 10.4 Events cho I/O và waiting

Một số event hữu ích:

| JFR event | Điều tra |
|---|---|
| jdk.SocketRead / jdk.SocketWrite | Thời gian và thông tin socket I/O theo event được hỗ trợ. |
| jdk.FileRead / jdk.FileWrite | File I/O duration và call site nếu có stack trace. |
| jdk.ThreadPark | Thread park do synchronizer, executor, future hoặc queue. |
| jdk.JavaMonitorEnter | Chờ intrinsic monitor và contention. |
| jdk.ExecutionSample | Stack của thread đang thực thi. |
| jdk.ThreadCPULoad | CPU load theo thread trên runtime hỗ trợ. |

Tên event và field phụ thuộc JDK. Một event duration có thể bị lọc bởi threshold; không có event trong recording không chứng minh hoạt động không xảy ra.

### 10.5 Đọc recording

~~~bash
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad,jdk.SocketRead,jdk.FileRead,jdk.ThreadPark,jdk.JavaMonitorEnter /var/tmp/thread-cpu.jfr
~~~

Nếu JDK không có một event, kiểm tra jfr metadata hoặc dùng JMC để xem event thực tế. Không giả định một danh sách event hoạt động giống nhau trên mọi vendor/version.

### 10.6 CPU sampling không đo I/O wait

Execution samples chủ yếu phản ánh thread đang thực thi. Thời gian chờ socket/file thường không xuất hiện như stack CPU đang chạy. Để hiểu I/O wait, xem event duration tương ứng, thread state, client metrics và hệ thống phụ thuộc.

## 11. Ghép các nguồn dữ liệu

| Nguồn | Trả lời câu hỏi |
|---|---|
| Process CPU / container CPU | Process có đang tiêu thụ CPU hoặc chạm quota không? |
| Per-thread CPU | Thread nào dùng CPU? |
| Thread dump | Thread đang ở stack/state nào tại snapshot? |
| JFR ExecutionSample | Stack nào thường chạy khi thread được sample? |
| JFR I/O events | Socket/file operation mất bao lâu? |
| JFR ThreadPark/MonitorEnter | Thread đang park hoặc chờ monitor ở đâu? |
| Application metrics | Request latency, throughput, queue, pool và timeout diễn biến thế nào? |
| OS I/O/network metrics | Thiết bị, socket hoặc downstream có dấu hiệu bão hòa không? |

Một kết luận vững cần cùng một khoảng thời gian và cùng workload. Nếu thread dump được chụp lúc 10:00 nhưng CPU metrics lấy trung bình cả giờ, không thể ghép chúng như cùng một sự kiện.

## 12. Chọn cách xử lý theo loại bottleneck

### 12.1 Khi tác vụ CPU-bound

Nếu profiling xác nhận CPU-bound:

- Tìm hot methods bằng JFR ExecutionSample hoặc CPU profiler.
- Kiểm tra thuật toán, độ phức tạp và cấu trúc dữ liệu.
- Giảm phép tính trùng lặp và chuyển đổi dữ liệu không cần thiết.
- Giảm allocation trong hot path nếu allocation/GC đang góp phần vào CPU.
- Xem khả năng batch, vectorization hoặc dùng thư viện tối ưu.
- Chỉ song song hóa khi có đủ CPU và phần việc có thể chia độc lập.

Tăng thread count khi CPU đã bão hòa thường làm context switching và contention tăng. Tăng concurrency không làm một phép tính đơn luồng chạy nhanh hơn.

### 12.2 Khi busy-wait

Nếu thread đang spin:

- Xác định điều kiện mà vòng lặp đang chờ.
- Kiểm tra thread nào cập nhật điều kiện và vì sao sự kiện đến chậm.
- Dùng wait/notify, LockSupport, BlockingQueue, latch hoặc future phù hợp.
- Nếu polling là yêu cầu, thêm interval, backoff, jitter, timeout và cancellation.
- Chỉ giữ spin ngắn khi có lý do latency rõ ràng và đã đo trên phần cứng mục tiêu.

Không chỉ thêm Thread.sleep(1) vào mọi vòng lặp. Sleep có thể giảm CPU nhưng tạo độ trễ và vẫn là polling; chọn cadence theo yêu cầu phát hiện sự kiện.

### 12.3 Khi I/O-bound

Nếu phần lớn thời gian nằm ở I/O:

- Đo latency riêng từng dependency.
- Kiểm tra connection pool, queue và timeout.
- Dùng connection reuse và pooling phù hợp.
- Giảm round trips hoặc payload nếu có thể.
- Dùng async/non-blocking API khi cần nhiều I/O đồng thời.
- Áp dụng backpressure và giới hạn concurrency theo sức chứa downstream.
- Đặt timeout, retry budget và circuit breaker hợp lý.

Thêm thread chỉ có ích khi thread đang chờ có thể chạy độc lập và downstream còn sức chứa. Nếu database đã bão hòa, nhiều thread hơn thường làm queue và latency tăng.

## 13. Thread pool và concurrency theo loại công việc

### 13.1 CPU-bound pool

Với tác vụ CPU-bound, số worker thường được bắt đầu quanh số logical CPUs khả dụng, sau đó đo và điều chỉnh theo workload. Không có một công thức tối ưu cố định: GC threads, event loops, kernel work, container quota và các process khác cũng dùng CPU.

Nếu có N CPU thực sự được cấp cho process, một pool có số worker lớn hơn nhiều N có thể làm runnable queue và context switching tăng mà throughput không tăng.

### 13.2 I/O-bound pool

Với tác vụ blocking I/O, có thể cần nhiều tác vụ đồng thời hơn số core vì nhiều worker đang chờ. Tuy nhiên, giới hạn thực tế là connection pool capacity, downstream concurrency limit, file descriptors/socket limits, memory mỗi thread/task, queue capacity/timeout và rate limit/backpressure.

Không tăng pool size vô hạn để che giấu I/O chậm. Tìm dependency chậm và điều chỉnh concurrency theo capacity của nó.

### 13.3 Virtual threads

Virtual threads giúp chạy nhiều tác vụ blocking I/O đồng thời với chi phí quản lý thấp hơn so với việc tạo platform thread cho mỗi tác vụ. Khi virtual thread chờ ở các thao tác blocking được hỗ trợ, runtime thường có thể unmount nó khỏi carrier platform thread.

Virtual threads phù hợp để đơn giản hóa code I/O-bound có nhiều tác vụ chờ. Chúng không làm CPU-bound computation chạy nhanh hơn số core hiện có, không tăng capacity của database và không xóa giới hạn connection/socket.

Không tạo hàng triệu tác vụ mà không có giới hạn nghiệp vụ. Vẫn cần semaphore, rate limit, bounded queue hoặc admission control để bảo vệ downstream.

### 13.4 Event loop và non-blocking I/O

Event loop phù hợp khi một số ít thread quản lý nhiều channel/socket. Không được thực hiện CPU-bound work kéo dài hoặc blocking I/O ngoài dự kiến trên event-loop thread vì sẽ làm chậm mọi connection được quản lý bởi loop đó.

Nếu cần tính toán nặng, chuyển sang bounded worker pool; nếu cần I/O, dùng API non-blocking/asynchronous tương thích với framework.

## 14. Ví dụ tổng hợp: ba request có cùng latency

Giả sử ba request đều mất khoảng 1 giây wall time:

| Trường hợp | Wall time | CPU time của worker | Dấu hiệu chính |
|---|---:|---:|---|
| Tính toán hash lớn | 1.000 ms | 930 ms | Execution samples tập trung ở hash/loop. |
| Spin chờ flag | 1.000 ms | 900 ms | Stack lặp ở polling loop, trạng thái chưa tiến triển. |
| Đợi HTTP response | 1.000 ms | 25 ms | Socket read duration cao, CPU thấp trong lúc đợi. |

Latency bằng nhau nhưng nguyên nhân khác nhau. Nếu chỉ đo wall time, ba request trông giống nhau. Nếu chỉ nhìn thread state RUNNABLE, có thể nhầm I/O wait với CPU work. Ghép CPU time, stack samples và I/O duration mới phân biệt được.

### 14.1 Điều tra request CPU-bound

1. Lấy process/thread CPU cùng thời điểm latency tăng.
2. Dùng JFR ExecutionSample tìm stack nóng.
3. Xem allocation/GC nếu CPU bị dùng bởi allocation hoặc collection.
4. Tối ưu hot method và benchmark lại throughput/latency.

### 14.2 Điều tra busy-wait

1. Chụp nhiều thread dump.
2. Tìm thread có stack lặp lại ở vòng poll.
3. Đo CPU time delta của thread.
4. Xác định điều kiện không được cập nhật hoặc producer bị chậm.
5. Thay bằng cơ chế chờ/event hoặc polling có backoff.
6. Xác nhận CPU giảm mà latency phát hiện sự kiện vẫn đạt yêu cầu.

### 14.3 Điều tra I/O-bound

1. Xem thread dump để tìm socket/file/driver frames.
2. Dùng JFR SocketRead/FileRead và client metrics để đo duration.
3. Kiểm tra pool pending, timeout, retries và downstream.
4. Xác định latency nằm ở connect, server processing, transfer hay pool acquisition.
5. Điều chỉnh dependency, timeout, pool và concurrency theo capacity.

## 15. Các lỗi diễn giải thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| RUNNABLE nghĩa là thread đang dùng CPU. | RUNNABLE có thể gồm thread sẵn sàng chạy hoặc đang ở native I/O. |
| WAITING luôn là I/O wait. | Có thể là monitor condition, park, future, queue hoặc latch. |
| BLOCKED là mọi dạng thread bị dừng. | BLOCKED trong Java thường là chờ intrinsic monitor. |
| CPU thấp chứng minh ứng dụng đang chờ I/O. | Có thể chờ lock, pool, scheduler, quota hoặc rate limiter. |
| CPU cao luôn là tính toán hữu ích. | Busy-wait có thể đốt CPU mà không tạo tiến triển. |
| Thread dump đơn lẻ đủ để phân loại. | Cần nhiều snapshot và CPU/I/O metrics theo cùng khoảng thời gian. |
| ExecutionSample đo chính xác mọi method duration. | Đây là sampling thống kê của thread đang thực thi. |
| Không thấy SocketRead event nghĩa là không có I/O. | Event có thể bị tắt, threshold lọc hoặc runtime không hỗ trợ. |
| Tăng thread pool luôn tăng throughput. | Có thể tăng contention, queueing và downstream saturation. |
| Virtual threads làm CPU-bound nhanh hơn. | Chúng giảm chi phí concurrency cho tác vụ chờ; CPU vẫn bị giới hạn bởi core. |
| Non-blocking nghĩa là không có wait. | Event loop/Selector vẫn có thể park chờ readiness. |
| Thêm sleep giải quyết mọi busy loop. | Sleep giảm spin nhưng vẫn polling và có thể thêm latency. |

## 16. Quy trình chẩn đoán từ triệu chứng tới nguyên nhân

1. **Định nghĩa symptom:** latency cao, throughput thấp, CPU cao hay thread pool cạn?
2. **Chọn cửa sổ đo:** ghi timestamp, request mix và tải.
3. **Đo process/container CPU:** xác định CPU saturation hoặc throttling.
4. **Đo per-thread CPU:** tìm thread tiêu thụ CPU hoặc có CPU time thấp dù wall time dài.
5. **Chụp nhiều thread dump:** so sánh stack, state, lock owner và native TID.
6. **Ghi JFR:** lấy execution samples, thread CPU load, I/O duration, park và monitor events phù hợp.
7. **Đối chiếu OS:** xem run queue, per-thread CPU, device/network latency và cgroup quota.
8. **Đối chiếu ứng dụng:** request latency, queue depth, connection pool, retry và downstream metrics.
9. **Phân loại:** CPU-bound, busy-wait, I/O wait, lock/pool wait hay kết hợp nhiều loại.
10. **Đặt giả thuyết:** xác định method, loop, lock, dependency hoặc queue cụ thể.
11. **Thay đổi có mục tiêu:** tối ưu computation, thay spin bằng wait, hoặc xử lý I/O/dependency.
12. **Benchmark lại:** dùng cùng workload và so CPU time, wall time, throughput, latency, queue và error rate.

## 17. Checklist trước khi kết luận

- CPU metric là process, thread, host hay container quota?
- Đã xác định số core/cpuset và CPU throttling chưa?
- Đã phân biệt CPU time với wall-clock time chưa?
- Đã chụp nhiều thread dump trong cùng incident window chưa?
- Đã ánh xạ native TID với thread dump đúng hệ cơ số chưa?
- Stack lặp lại có đi cùng CPU time tăng không?
- Có JFR ExecutionSample cho hot methods không?
- Có JFR I/O, ThreadPark hoặc monitor events phù hợp không?
- Thread chờ socket hay đang chờ connection pool/lock/queue?
- Downstream có đang bão hòa hoặc rate limit không?
- Workload và timestamp của các nguồn dữ liệu có tương ứng không?
- Sau thay đổi đã benchmark lại cùng request mix/concurrency chưa?

## 18. Những điểm cần ghi nhớ

- CPU-bound dành phần lớn thời gian thực thi tính toán; busy-wait liên tục kiểm tra trạng thái và tiêu thụ CPU mà ít tạo tiến triển; I/O-bound dành phần lớn thời gian chờ thao tác bên ngoài.
- Wall time đo thời gian thực trôi qua; CPU time đo thời gian thread/process thực sự chạy trên CPU.
- RUNNABLE không đồng nghĩa đang tiêu thụ CPU; socket/native I/O có thể vẫn hiện RUNNABLE.
- WAITING, TIMED_WAITING và BLOCKED mô tả các dạng chờ khác nhau; BLOCKED thường là chờ intrinsic monitor.
- Busy-wait có thể nhận diện bằng stack lặp lại qua nhiều dump và CPU time tăng; Thread.onSpinWait là hint, không phải cơ chế blocking.
- Blocking I/O thường có CPU thấp trong lúc chờ; đo duration ở socket/file/client và kiểm tra downstream.
- ThreadMXBean có thể đo CPU time theo thread; đo delta trong một khoảng đại diện và xác minh runtime hỗ trợ.
- JFR ExecutionSample tìm stack đang chạy; I/O, ThreadPark và monitor events giúp quan sát thời gian chờ.
- top -H, pidstat và profiler OS giúp ánh xạ thread CPU; nid trong HotSpot dump là native ID dạng hexadecimal.
- CPU-bound thường cần tối ưu hot path; busy-wait cần cơ chế chờ phù hợp; I/O-bound cần xử lý latency, pool, timeout và backpressure.
- Virtual threads hỗ trợ concurrency cho tác vụ blocking I/O nhưng không tăng năng lực CPU hoặc capacity của downstream.
- Kết luận cần ghép CPU time, wall time, thread dump, JFR, OS và application metrics trong cùng cửa sổ đo.
