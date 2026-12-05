# Nhận diện lock contention, spin và retry loop

Một ứng dụng có thể sử dụng CPU rất cao nhưng xử lý được ít request hơn dự kiến. Một nguyên nhân thường gặp là nhiều thread tranh quyền truy cập cùng một tài nguyên, liên tục kiểm tra điều kiện hoặc thử lại thao tác thất bại. CPU time khi đó bị tiêu thụ bởi việc chờ lock, quay vòng (spin) hoặc retry thay vì hoàn thành công việc hữu ích.

Ba hiện tượng này có liên quan nhưng không giống nhau. **Lock contention** xảy ra khi nhiều thread muốn giữ cùng một lock và phải chờ nhau. **Spin** là cách chờ bằng việc lặp kiểm tra trạng thái thay vì ngủ hoặc park, thường tiêu thụ CPU trong lúc chờ. **Retry loop** là việc thử lại một thao tác, có thể do tranh chấp nội bộ hoặc lỗi tạm thời ở dịch vụ phụ thuộc. Nếu không có giới hạn và backoff, retry có thể khuếch đại tải và tạo thành vòng lặp nóng.

Quản lý tài nguyên runtime cần nhận diện đúng nguyên nhân để chọn cách xử lý. Tăng số thread hoặc tăng CPU có thể không giải quyết được một critical section quá dài, một vòng spin vô hạn hay một chính sách retry không có giới hạn. Bài học này trình bày dấu hiệu, cách đo, công cụ chẩn đoán và các biện pháp giảm tranh chấp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích lock contention, critical section, spin/busy-wait và retry loop.
- Phân biệt thread đang chờ lock với thread đang quay vòng tiêu thụ CPU.
- Nhận biết các trạng thái thread Java và giới hạn của việc suy luận chỉ từ Thread.State.
- Dùng thread dump, Java Flight Recorder (JFR), profiler và chỉ số hệ điều hành để tìm điểm tranh chấp.
- Đo thời gian chờ lock, thời gian giữ lock, số lần retry và tác động lên throughput/latency.
- Giảm contention bằng cách rút ngắn critical section, giảm chia sẻ, phân vùng dữ liệu và chọn concurrency phù hợp.
- Thiết kế retry có giới hạn, backoff, jitter, deadline và điều kiện idempotency.

## 1. Lock contention là gì?

Lock là cơ chế đồng bộ để bảo vệ dữ liệu hoặc trạng thái dùng chung. Khi một thread lấy lock, nó có quyền đi vào vùng code được bảo vệ (critical section). Những thread khác cần cùng lock phải chờ cho đến khi lock được nhả.

Lock contention xảy ra khi có nhiều thread cùng muốn lấy một lock và thời gian chờ trở thành đáng kể. Một lock có thể đúng về mặt đồng bộ nhưng vẫn là điểm nghẽn hiệu năng nếu quá nhiều công việc phải đi qua nó.

Ví dụ:

~~~java
public final class Account {
    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public synchronized long balance() {
        return balance;
    }
}
~~~

Trong ví dụ này, các thao tác deposit và balance trên cùng một instance dùng cùng intrinsic monitor. Nếu nhiều thread liên tục gọi hai phương thức, chúng phải lần lượt vào monitor. Với thao tác rất ngắn, chi phí có thể nhỏ; nhưng khi số thread tăng hoặc critical section dài, thời gian chờ có thể tăng đáng kể.

Cần phân biệt hai khái niệm:

- **Lock wait time:** thời gian thread chờ để lấy lock.
- **Lock hold time:** thời gian thread giữ lock sau khi đã lấy được.

Nếu hold time dài, các thread khác phải chờ lâu. Nếu lock được lấy/nhả rất thường xuyên với số lượng thread lớn, overhead đồng bộ cũng có thể cao dù mỗi lần giữ lock ngắn.

Một lock có contention cao thường biểu hiện qua số lượng waiter lớn, thời gian chờ tăng, CPU hoặc latency tăng và throughput không tăng tương ứng.

## 2. Vì sao lock contention xuất hiện?

Các nguyên nhân thường gặp:

**Critical section quá rộng.** Code giữ lock trong lúc làm việc không cần bảo vệ, chẳng hạn gọi API, truy vấn database, đọc file hoặc thực hiện tính toán lâu.

**Một lock bảo vệ quá nhiều dữ liệu.** Các thao tác độc lập trên nhiều key hoặc nhiều tài khoản vẫn phải chờ cùng một lock toàn cục.

**Tần suất cập nhật cao.** Nhiều thread cùng cập nhật một counter, cache entry, queue hoặc trạng thái dùng chung.

**Lock lồng nhau.** Một thao tác lấy nhiều lock theo thứ tự không nhất quán, làm tăng thời gian giữ lock và có thể dẫn đến deadlock.

**Workload lệch.** Một key nóng hoặc một tenant có lượng request cao khiến nhiều thread tập trung vào cùng một vùng dữ liệu.

**I/O bên trong lock.** Một thread giữ lock trong lúc chờ mạng hoặc database. Các thread khác không thể tiếp tục dù chúng chỉ cần truy cập dữ liệu trong bộ nhớ.

**GC, scheduling hoặc pause dài.** Thread giữ lock bị tạm dừng trong khi thread khác chờ. Pause hoặc CPU starvation có thể làm thời gian giữ lock quan sát được tăng lên.

Không phải mọi lock đều cần loại bỏ. Lock giúp bảo đảm tính đúng đắn. Mục tiêu là giữ vùng đồng bộ đủ nhỏ, chọn phạm vi bảo vệ hợp lý và đo được chi phí khi tranh chấp.

## 3. Spin và busy-wait

Spin (quay vòng) là cách chờ bằng cách lặp kiểm tra một điều kiện cho đến khi điều kiện đúng. Thread không park hoặc sleep trong lúc lặp, do đó vẫn có thể tiêu thụ CPU.

Ví dụ minh họa busy-wait:

~~~java
while (!ready) {
    // Lặp kiểm tra trạng thái.
}
process();
~~~

Nếu ready chưa chuyển thành true trong thời gian dài, thread tiếp tục chạy vòng lặp và chiếm CPU. Nếu nhiều thread cùng chờ, mỗi thread có thể tiêu thụ một phần CPU dù không hoàn thành công việc hữu ích.

Một số hệ thống dùng spin ngắn trước khi park vì chi phí park/wakeup có thể lớn hơn việc chờ vài chu kỳ khi lock sắp được nhả. Đây là kỹ thuật adaptive spinning. Nó chỉ có ích trong điều kiện phù hợp, ví dụ critical section rất ngắn, owner đang chạy trên core khác và lock có khả năng được nhả gần như ngay lập tức.

Spin quá lâu có thể gây hại:

- Thread chờ vẫn chiếm CPU và cạnh tranh với thread đang giữ lock.
- Trên máy ít core hoặc container có CPU quota nhỏ, spinner có thể làm owner khó được chạy để nhả lock.
- Nhiều spinner làm tăng run queue, context switch và cache coherence traffic.
- CPU utilization cao nhưng throughput thấp vì phần lớn chu kỳ dành cho polling.
- Nếu điều kiện không bao giờ đổi, vòng lặp trở thành lỗi logic hoặc lãng phí CPU kéo dài.

### Thread.onSpinWait()

Từ Java 9, Thread.onSpinWait() cung cấp gợi ý cho runtime/CPU rằng thread đang trong vòng spin:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

Đây là hint tối ưu hóa, không phải lệnh sleep, yield hay park. Nó không bảo đảm thread nhường CPU và không thay thế cơ chế đồng bộ hoặc timeout. Biến ready trong ví dụ cũng phải được công bố an toàn giữa các thread, ví dụ bằng volatile, AtomicBoolean hoặc lock; nếu không, thread có thể không nhìn thấy thay đổi.

~~~java
private volatile boolean ready;

void awaitReady() {
    while (!ready) {
        Thread.onSpinWait();
    }
}
~~~

Ví dụ này vẫn có thể quay vô hạn nếu ready không bao giờ thành true. Trong ứng dụng thông thường, nên dùng CountDownLatch, Condition, BlockingQueue, Future hoặc cơ chế chờ có timeout thay vì tự viết busy-wait.

## 4. Phân biệt lock waiting, spinning và blocking

Thread có thể ở những trạng thái khác nhau tùy cách đồng bộ được triển khai:

| Hiện tượng | Dấu hiệu có thể thấy trong Java Thread.State | CPU trong lúc chờ |
|---|---|---|
| Chờ intrinsic monitor | BLOCKED | Thường không tiêu thụ CPU đáng kể khi đang chờ monitor |
| Chờ Condition/LockSupport.park | WAITING hoặc TIMED_WAITING | Thường park và không liên tục tiêu thụ CPU |
| Thread.sleep | TIMED_WAITING | Không chạy mã ứng dụng trong thời gian ngủ |
| Spin loop | Thường RUNNABLE | Có thể tiêu thụ CPU liên tục |
| Đang thực thi công việc | RUNNABLE | Có thể tiêu thụ CPU |
| Chờ I/O native | Có thể vẫn hiện RUNNABLE tùy API/JVM | Có thể đang chờ trong kernel, không nhất thiết dùng CPU |

Không thể kết luận thread đang sử dụng CPU chỉ từ trạng thái RUNNABLE. RUNNABLE có thể là thread đang chạy, đang chờ được cấp CPU hoặc trong một số trường hợp đang thực hiện native call. Cần kết hợp CPU time, OS thread state, stack trace và profiler.

Intrinsic monitor của synchronized thường thể hiện thread chờ monitor ở trạng thái BLOCKED. ReentrantLock thường dùng cơ chế đồng bộ dựa trên AQS và LockSupport; waiter có thể park và xuất hiện WAITING hoặc TIMED_WAITING. Cách hiển thị phụ thuộc implementation và phiên bản JDK.

Một thread WAITING không nhất thiết là lock contention: nó có thể chờ queue, latch, future hoặc điều kiện nghiệp vụ. Một thread RUNNABLE cũng không nhất thiết là spin. Hãy đọc stack trace để tìm vòng lặp, lock API hoặc lời gọi đang chờ.

## 5. Retry loop là gì?

Retry là việc thử lại một thao tác sau khi lần trước thất bại. Retry có thể hữu ích với lỗi tạm thời như timeout mạng, connection reset, throttling hoặc xung đột cập nhật có thể thử lại.

Retry loop trở thành vấn đề khi:

- Không có số lần thử tối đa.
- Không có khoảng chờ giữa các lần thử.
- Thử lại cả lỗi không thể phục hồi.
- Nhiều client retry cùng lúc sau một sự cố.
- Request tiếp tục retry sau khi deadline đã hết.
- Thao tác không idempotent nhưng được gửi lại sau khi kết quả lần trước chưa rõ.
- Retry ở nhiều tầng nhân số lần gọi lên theo cấp số nhân.

Ví dụ retry nóng:

~~~java
while (true) {
    try {
        return callRemoteService();
    } catch (TransientException exception) {
        // Thử lại ngay lập tức.
    }
}
~~~

Nếu dịch vụ đang quá tải, vòng lặp gửi request liên tục có thể làm tình hình xấu hơn. CPU ứng dụng tăng do xử lý exception, tạo request, logging và scheduling; dịch vụ phụ thuộc nhận thêm tải; nhiều client có thể cùng retry và tạo retry storm.

### Retry do CAS contention

Một loại retry khác xuất hiện trong thuật toán lock-free hoặc atomic update. Thread đọc giá trị, tính giá trị mới rồi dùng compare-and-set (CAS). Nếu thread khác thay đổi giá trị trước khi CAS thành công, thao tác phải thử lại.

~~~java
AtomicInteger counter = new AtomicInteger();

void increment() {
    while (true) {
        int current = counter.get();
        int next = current + 1;

        if (counter.compareAndSet(current, next)) {
            return;
        }
        // CAS thất bại: đọc lại và thử tiếp.
    }
}
~~~

CAS giúp tránh lock truyền thống trong một số tình huống, nhưng không có nghĩa là miễn phí hoặc luôn nhanh hơn. Khi rất nhiều thread cập nhật cùng một biến, CAS có thể thất bại liên tục, tạo vòng lặp retry và cache line bouncing. Một cấu trúc lock-free vẫn có thể chịu contention CPU cao.

Nếu chỉ cần bộ đếm thống kê có thể chấp nhận đọc không tuyến tính tuyệt đối, LongAdder có thể giảm contention khi cập nhật từ nhiều thread. Nếu cần giá trị tuyến tính chính xác cho một giao dịch hoặc invariant phức tạp, phải chọn cơ chế dựa trên yêu cầu đúng đắn, không thay AtomicInteger bằng LongAdder một cách máy móc.

## 6. Backoff, jitter và deadline cho retry

Retry có kiểm soát thường kết hợp các cơ chế:

- **Max attempts:** giới hạn số lần thử.
- **Backoff:** tăng khoảng chờ giữa các lần thử, thường theo cấp số nhân có trần.
- **Jitter:** thêm ngẫu nhiên vào khoảng chờ để nhiều client không retry cùng một thời điểm.
- **Deadline:** không thử tiếp khi thời gian request còn lại không đủ.
- **Error classification:** chỉ retry lỗi có thể phục hồi.
- **Idempotency:** bảo đảm gửi lại không tạo tác dụng phụ trùng lặp hoặc có khóa idempotency.
- **Circuit breaker/rate limit:** ngừng hoặc giảm request khi dependency đang lỗi kéo dài.

Ví dụ minh họa retry có giới hạn và backoff:

~~~java
Result callWithRetry() throws TransientException, InterruptedException {
    int maxAttempts = 4;
    long delayMillis = 50;
    long maxDelayMillis = 500;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return callRemoteService();
        } catch (TransientException exception) {
            if (attempt == maxAttempts) {
                throw exception;
            }

            long jitteredDelay = ThreadLocalRandom.current()
                .nextLong(Math.max(1, delayMillis / 2), delayMillis + 1);

            try {
                Thread.sleep(jitteredDelay);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }

            delayMillis = Math.min(maxDelayMillis, delayMillis * 2);
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

Ví dụ này minh họa số lần thử, exponential backoff có trần và jitter. Trong code thực tế, cần thêm deadline tổng và chỉ retry những lỗi đã được xác định là transient. Với thời gian rất lớn, cần tránh overflow khi nhân delay; với request có deadline, phải tính phần thời gian còn lại trước khi ngủ và trước khi bắt đầu lần thử tiếp theo.

Không phải thao tác nào cũng nên retry. Một lệnh thanh toán, gửi email hoặc tạo đơn hàng có thể đã được xử lý ở phía server dù client nhận timeout. Gửi lại mà không có idempotency key có thể tạo tác dụng phụ hai lần. Retry chỉ an toàn khi hợp đồng nghiệp vụ và giao thức hỗ trợ.

## 7. Cách lock contention, spin và retry làm CPU tăng

Ba hiện tượng có thể tạo thành chuỗi:

1. Nhiều thread cùng vào một critical section.
2. Một số thread chờ lock, một số thuật toán dùng spin hoặc CAS loop để chờ điều kiện.
3. Thao tác thất bại dẫn đến retry ngay lập tức.
4. Số thread runnable tăng, scheduler phải chia CPU cho nhiều công việc cạnh tranh.
5. Thread giữ lock bị chậm hơn vì CPU bị chia sẻ và cache line bị tranh chấp.
6. Thời gian giữ lock kéo dài, khiến các thread khác chờ lâu hơn.
7. Throughput giảm, latency tăng, client retry thêm và tải tiếp tục tăng.

Đây là một vòng khuếch đại. Chỉ tăng thread pool có thể làm số contender tăng lên. Chỉ tăng CPU có thể trì hoãn vấn đề nhưng không sửa một lock toàn cục hoặc retry policy không giới hạn.

### Sơ đồ vòng khuếch đại

~~~mermaid
flowchart TD
    A[Nhiều request đồng thời] --> B[Tranh chấp lock]
    B --> C[Wait, spin hoặc CAS retry]
    C --> D[CPU và run queue tăng]
    D --> E[Owner giữ lock lâu hơn]
    E --> F[Latency và timeout tăng]
    F --> G[Client retry thêm]
    G --> A
~~~

Cần phá vòng lặp ở một hoặc nhiều điểm: giảm số contender, rút ngắn critical section, giới hạn concurrency, thêm backoff, dừng retry khi dependency quá tải hoặc phân vùng dữ liệu để giảm chia sẻ.

## 8. Chẩn đoán từ triệu chứng

| Triệu chứng | Khả năng | Bằng chứng cần thu thập |
|---|---|---|
| CPU cao, một method lặp lại chiếm nhiều sample | Spin loop hoặc CAS retry | CPU profile, JFR execution samples, stack trace lặp |
| Nhiều thread BLOCKED trên cùng monitor | Intrinsic monitor contention | Thread dump có monitor owner và stack trace |
| Nhiều thread WAITING/TIMED_WAITING trong LockSupport.park | Có thể chờ ReentrantLock, Condition hoặc queue | Stack trace, JFR ThreadPark, lock metrics |
| CPU cao, throughput thấp, CAS thất bại nhiều | Atomic contention hoặc false sharing | CPU profile, retry counter, hardware/cache profile nếu có |
| Request đến dependency tăng đột biến sau timeout | Retry storm | Attempts/request, retry rate, dependency error rate |
| Latency tăng nhưng CPU thấp | Thread chờ lock/I/O/pool hoặc dependency | Thread dump, pool pending, wait duration |
| p95/p99 tăng khi tăng worker | Contention hoặc queueing | Lock wait/hold, run queue, queue depth, CPU throttling |
| Deadlock | Chu trình chờ lock không thể phá | Thread dump, deadlock detection, lock ownership graph |

Không nên dựa vào một snapshot duy nhất. Lấy nhiều thread dump cách nhau vài giây để xem stack trace có lặp lại và thread có tiến triển hay không. Kết hợp với CPU profile và số liệu ứng dụng để xác định phần thời gian đang dùng cho công việc hữu ích, chờ lock hay retry.

## 9. Đọc thread dump để tìm lock contention

Thread dump cung cấp trạng thái thread, stack trace và trong nhiều trường hợp thông tin lock owner hoặc monitor đang chờ.

Với intrinsic monitor, có thể gặp dạng thông tin tương tự:

~~~text
"worker-17" BLOCKED
  - waiting to lock <0x00000000...> (a java.lang.Object)
  - locked <0x00000000...> (a java.lang.Object)
  at com.example.Cache.update(Cache.java:84)
  at com.example.RequestHandler.handle(RequestHandler.java:42)

"worker-03" RUNNABLE
  - locked <0x00000000...> (a java.lang.Object)
  at com.example.Cache.refresh(Cache.java:51)
~~~

Đây là ví dụ minh họa định dạng; chi tiết output phụ thuộc JDK. Điều cần tìm là nhiều thread chờ cùng một monitor và một thread đang giữ monitor ở stack trace nào.

Với ReentrantLock, thread chờ có thể xuất hiện trong stack trace tại LockSupport.park hoặc các lớp AQS. Không phải lúc nào dump cũng hiển thị cùng dạng waiting-to-lock như intrinsic monitor. Cần xem stack trace, owner nếu có và JFR events để xác nhận.

Có thể lấy thread dump bằng:

~~~bash
jcmd <PID> Thread.print -l
~~~

Tùy nền tảng, có thể dùng jstack hoặc công cụ quản trị JVM khác. Nên lấy nhiều dump theo khoảng thời gian để so sánh. Nếu một thread luôn giữ lock ở cùng một lời gọi I/O, đó là dấu hiệu critical section đang bao trùm thao tác chờ.

Thread dump có thể phát hiện deadlock nếu JVM nhận diện được chu trình. Nhưng lock contention không đồng nghĩa deadlock. Contention có thể làm hệ thống chậm trong khi các thread vẫn tiếp tục hoàn thành công việc.

## 10. Dùng Java Flight Recorder và profiler

Java Flight Recorder (JFR) là công cụ hữu ích để quan sát hành vi theo thời gian. Các sự kiện liên quan có thể gồm:

- `jdk.JavaMonitorEnter`: thời gian chờ lấy intrinsic monitor, tùy cấu hình và threshold.
- `jdk.JavaMonitorWait`: hoạt động Object.wait.
- `jdk.ThreadPark`: thread park, thường liên quan LockSupport, AQS hoặc các cơ chế chờ.
- `jdk.ExecutionSample`: mẫu stack trace của thread đang thực thi.
- `jdk.ThreadCPULoad` và các sự kiện CPU/thread khác tùy phiên bản JDK.

Ví dụ bắt đầu recording trong khoảng thời gian ngắn:

~~~bash
jcmd <PID> JFR.start name=contention settings=profile duration=60s filename=contention.jfr
~~~

Sau khi recording hoàn tất, mở file trong Java Mission Control để xem lock instances, thời gian chờ, stack trace và các sự kiện liên quan. Tên sự kiện, threshold và dữ liệu thu thập phụ thuộc phiên bản JDK và cấu hình recording. Nếu event bị tắt hoặc threshold quá cao, contention ngắn có thể không xuất hiện.

Có thể dùng ThreadMXBean để lấy thông tin thread, CPU time và lock contention. Khi JVM hỗ trợ, `setThreadContentionMonitoringEnabled(true)` bật thống kê thời gian thread bị BLOCKED hoặc WAITING; tính năng này có thể có overhead nên cần cân nhắc khi bật liên tục. `getThreadInfo` có thể trả thông tin lock đang chờ và lock owner; `findDeadlockedThreads` giúp phát hiện chu trình deadlock mà JVM nhận diện được. Các API deadlock không thay thế việc đo contention thông thường: một lock có nhiều waiter nhưng vẫn có tiến triển không phải deadlock.

Profiler CPU như JFR, async-profiler hoặc profiler tương đương giúp tìm method tiêu thụ CPU. Nếu stack trace thường xuyên nằm trong một vòng while, CAS loop hoặc retry handler, có thể có spin hoặc retry nóng. Lock profiling giúp nhận diện thời gian chờ và điểm giữ lock.

Cần phân biệt CPU profile với lock profile: CPU profile cho biết thread đang tiêu thụ CPU ở đâu; lock profile cho biết thời gian bị chặn/chờ ở đâu. Một ứng dụng có thể có CPU thấp nhưng lock wait rất cao.

## 11. Chỉ số ở cấp hệ điều hành và JVM

### Chỉ số hệ điều hành

Trên Linux, một số công cụ hữu ích:

~~~bash
pidstat -w -t -p <PID> 1
pidstat -u -t -p <PID> 1
perf stat -e context-switches,cpu-migrations -p <PID>
~~~

- pidstat -w theo dõi context switch theo process/thread.
- pidstat -u theo dõi CPU usage theo thread.
- perf stat đo các sự kiện context switch và CPU migration nếu kernel/quyền hệ thống cho phép.

Các số liệu cần được chuẩn hóa theo thời gian hoặc số request. Context switch cao có thể đến từ I/O blocking, wake-up hoặc scheduler pressure, không chỉ từ lock contention.

### Chỉ số JVM và ứng dụng

- Thread count, trạng thái thread và CPU time theo thread.
- Lock wait time và lock hold time.
- Số lần acquire thất bại hoặc số lần CAS retry.
- Số lần retry theo request và theo dependency.
- Queue depth, active worker, rejected task.
- Request throughput, p50/p95/p99 latency và error rate.
- Dependency timeout, connection pool pending và thời gian lấy connection.
- CPU utilization, run queue và CPU throttling của container.

Nếu CPU cao nhưng thread count không tăng, có thể một số thread đang spin hoặc chạy tác vụ CPU nặng. Nếu CPU thấp nhưng latency cao, có thể thread đang park/block hoặc chờ dependency. Cần xem đồng thời cả CPU time và wait time.

## 12. Giảm lock contention

### 12.1. Rút ngắn critical section

Chỉ giữ lock trong phần code cần bảo vệ dữ liệu. Không gọi network, database, file I/O hoặc callback không kiểm soát bên trong lock.

Ví dụ chưa tốt:

~~~java
synchronized (cacheLock) {
    CacheEntry entry = cache.get(key);
    RemoteValue remote = remoteClient.fetch(key);
    cache.put(key, remote);
    return remote;
}
~~~

Thread giữ cacheLock trong toàn bộ thời gian gọi remote. Các request cho key khác cũng phải chờ.

Có thể tách thao tác I/O khỏi vùng khóa:

~~~java
CacheEntry cached;

synchronized (cacheLock) {
    cached = cache.get(key);
}

if (cached != null) {
    return cached.value();
}

RemoteValue remote = remoteClient.fetch(key);

synchronized (cacheLock) {
    CacheEntry current = cache.get(key);
    if (current != null) {
        return current.value();
    }
    cache.put(key, new CacheEntry(remote));
    return remote;
}
~~~

Ví dụ giảm thời gian giữ lock, nhưng có thể tạo nhiều remote fetch đồng thời cho cùng một key. Nếu cần single-flight hoặc chỉ một lần fetch cho mỗi key, dùng cơ chế phối hợp theo key như Future/CompletableFuture, loading cache hoặc lock phân vùng. Đừng đổi một lock toàn cục thành duplicate work không kiểm soát.

### 12.2. Phân vùng lock và dữ liệu

Nếu nhiều thao tác độc lập không cần đồng bộ với nhau, hãy tránh dùng một lock toàn cục. Có thể:

- Dùng lock theo key hoặc theo partition.
- Dùng striped lock với số stripe hữu hạn.
- Chia dữ liệu thành shard để mỗi nhóm thread cập nhật vùng riêng.
- Dùng actor hoặc message queue để tuần tự hóa thao tác theo entity.
- Dùng immutable snapshot hoặc copy-on-write cho workload đọc nhiều, ghi ít.

Phân vùng làm giảm số thread tranh cùng một lock. Tuy nhiên, cần cân nhắc thứ tự lấy nhiều lock, cân bằng shard và trường hợp key nóng.

### 12.3. Chọn primitive phù hợp

- synchronized: đơn giản, dễ kiểm tra và thường đủ cho critical section ngắn.
- ReentrantLock: hỗ trợ tryLock, timeout, interruptible lock và fairness tùy nhu cầu.
- ReadWriteLock: có thể tăng concurrency khi đọc nhiều, ghi ít; nhưng writer có thể bị starvation tùy fairness và workload.
- StampedLock: hỗ trợ optimistic read nhưng có hợp đồng phức tạp, không reentrant; cần validate và xử lý fallback đúng.
- AtomicLong/AtomicReference: phù hợp cho cập nhật nguyên tử đơn giản; nhiều writer trên cùng biến vẫn có thể contention.
- LongAdder: hữu ích cho counter thống kê có nhiều cập nhật; không thay thế atomic value khi cần đọc nhất quán tuyến tính.
- ConcurrentHashMap: phù hợp cho truy cập map đồng thời; callback trong compute vẫn cần ngắn và tránh I/O/blocking.

Không có primitive nào tự động loại bỏ contention. Cần chọn theo invariant dữ liệu, mẫu đọc/ghi, độ dài critical section và yêu cầu công bằng.

## 13. Giảm spin và retry nóng

**Thay busy-wait bằng cơ chế chờ.** Dùng BlockingQueue, CountDownLatch, Semaphore, Condition, Future hoặc event-driven I/O nếu thread không cần liên tục kiểm tra điều kiện.

**Dùng timeout.** Chờ lock có timeout hoặc deadline giúp request không giữ tài nguyên vô hạn. Với ReentrantLock, tryLock(timeout, unit) có thể dùng khi caller cần từ chối hoặc fallback nếu không lấy được lock đúng hạn.

~~~java
if (lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    throw new ServiceBusyException();
}
~~~

Thread bị interrupt trong lúc tryLock có thể ném InterruptedException. Caller cần xử lý hoặc truyền tiếp interruption theo hợp đồng. Không bỏ qua interrupt một cách im lặng.

**Thêm backoff cho CAS loop khi phù hợp.** Nếu contention cao, cân nhắc giảm số thread cập nhật cùng một biến, phân vùng state hoặc dùng cấu trúc phù hợp hơn. Thread.onSpinWait chỉ là hint trong spin ngắn, không phải chiến lược backoff hoàn chỉnh.

**Giới hạn retry.** Mỗi request có số lần thử tối đa và deadline tổng. Retry chỉ lỗi transient; lỗi validation, authorization hoặc dữ liệu không hợp lệ không nên retry.

**Dùng exponential backoff và jitter.** Tránh để nhiều client cùng retry đúng một thời điểm. Có thể thêm circuit breaker và rate limit để bảo vệ dependency khi lỗi kéo dài.

**Bảo đảm idempotency.** Nếu không chắc lần gọi trước đã được xử lý hay chưa, cần idempotency key hoặc cơ chế deduplication trước khi gửi lại.

**Tránh retry ở nhiều tầng cùng lúc.** Nếu client, gateway, service và database wrapper đều retry độc lập, số lần gọi có thể nhân lên. Chỉ định tầng sở hữu retry và truyền deadline/attempt budget xuống các tầng khác.

## 14. Deadlock, livelock và starvation

Các hiện tượng này thường bị nhầm với contention:

- **Contention:** nhiều thread tranh tài nguyên; hệ thống có thể vẫn tiến triển nhưng chậm.
- **Deadlock:** các thread chờ lẫn nhau theo một chu trình, không thread nào có thể tiến triển.
- **Livelock:** các thread vẫn hoạt động và thay đổi trạng thái nhưng liên tục nhường/đụng độ nhau nên không hoàn thành công việc.
- **Starvation:** một thread hoặc nhóm request liên tục không được cấp lock/CPU/tài nguyên cần thiết vì các tác vụ khác chiếm ưu thế.

Deadlock thường liên quan thứ tự lấy lock không nhất quán. Livelock có thể xuất hiện khi các thread liên tục retry hoặc nhường nhau cùng lúc mà không có jitter. Starvation có thể xảy ra với lock không công bằng, scheduler priority hoặc workload không được phân bổ hợp lý.

Biện pháp phòng tránh gồm:

- Quy định thứ tự lấy nhiều lock trên toàn hệ thống.
- Giữ critical section ngắn và tránh gọi callback không kiểm soát.
- Dùng timeout/tryLock khi phù hợp.
- Dùng backoff và jitter để giảm livelock do retry đồng bộ.
- Theo dõi thời gian chờ cực đại, không chỉ thời gian chờ trung bình.
- Xem xét fairness khi yêu cầu không để một nhóm request chờ quá lâu.

Fair lock không phải lúc nào cũng nhanh hơn; nó có thể giảm starvation nhưng tăng overhead và giảm throughput ở một số workload. Chỉ bật fairness khi yêu cầu nghiệp vụ và đo lường cho thấy cần thiết.

## 15. Quy trình chẩn đoán thực tế

Một quy trình có thể thực hiện theo thứ tự sau:

1. **Xác định triệu chứng:** CPU cao, latency tăng, throughput giảm, timeout hoặc một endpoint bị ảnh hưởng.
2. **Đối chiếu tải:** kiểm tra request rate, số thread, worker active, queue depth và CPU quota.
3. **Lấy nhiều thread dump:** cách nhau vài giây để xem thread nào lặp lại stack trace, đang BLOCKED, park hay RUNNABLE.
4. **Ghi JFR hoặc CPU profile:** tìm method nóng, monitor contention, thread park, CAS loop và retry handler.
5. **Đo lock wait/hold:** xác định lock nào bị tranh chấp, owner nào giữ lâu và đường code nào nằm trong critical section.
6. **Đo retry:** số lần thử trên mỗi request thành công, lỗi transient, thời gian backoff và retry rate theo dependency.
7. **Tách nguyên nhân:** lock contention nội bộ, spin/CAS contention, retry storm từ dependency, CPU saturation hay I/O wait.
8. **Thử thay đổi nhỏ:** giảm critical section, phân vùng lock, giới hạn concurrency hoặc thêm backoff.
9. **Benchmark và so sánh:** giữ nguyên workload, CPU quota và dữ liệu; so throughput, p95/p99, CPU time, lock wait và retry.
10. **Theo dõi sau triển khai:** xác nhận cải thiện ổn định dưới tải đỉnh và khi dependency gặp lỗi.

Không nên tối ưu dựa trên một chỉ số đơn lẻ. Context switch cao không đủ chứng minh lock contention; CPU cao không đủ chứng minh spin; số lần retry cao có thể là triệu chứng của dependency chậm. Cần kết hợp nhiều nguồn bằng chứng.

## 16. Ví dụ tổng hợp: cache dùng chung và dịch vụ chậm

Giả sử một API đọc dữ liệu từ cache. Khi cache miss, service gọi một API bên ngoài rồi cập nhật cache. Ban đầu, toàn bộ thao tác được đặt trong một synchronized block. Khi API bên ngoài chậm, thread đầu tiên giữ lock lâu; các request khác bị BLOCKED. Timeout ở client khiến nhiều request retry, làm tăng số contender và request gửi sang dependency.

Cách điều tra:

- Thread dump cho thấy nhiều thread chờ cùng monitor trong cache service.
- Thread đang giữ monitor có stack trace tại remoteClient.fetch.
- JFR cho thấy thời gian JavaMonitorEnter cao và remote call có latency lớn.
- Metrics cho thấy retry/request tăng cùng thời điểm dependency chậm.

Cách xử lý:

1. Đưa remote call ra ngoài critical section.
2. Dùng single-flight theo key để tránh nhiều request cùng fetch một cache miss.
3. Giới hạn số remote call đồng thời và đặt timeout theo deadline request.
4. Dùng backoff, jitter, retry tối đa và circuit breaker cho lỗi transient.
5. Ghi nhận cache hit/miss, lock wait, remote latency và retry count.
6. Benchmark với key nóng và tải đồng thời để xác nhận không còn một lock toàn cục.

Ví dụ này cho thấy lock contention, retry loop và dependency latency có thể tạo thành một vấn đề chung. Cần xác định chuỗi nguyên nhân trước khi thay đổi lock hoặc thread pool.

## 17. Checklist rà soát

- [ ] Đã xác định lock hoặc shared state nào đang bị nhiều thread truy cập.
- [ ] Critical section không bao gồm I/O, network call hoặc công việc kéo dài không cần thiết.
- [ ] Có số liệu lock wait time và hold time cho điểm nóng quan trọng.
- [ ] Đã phân biệt thread BLOCKED, WAITING, TIMED_WAITING và RUNNABLE bằng stack trace.
- [ ] Không có busy-wait vô hạn hoặc spin không có điều kiện kết thúc.
- [ ] Thread.onSpinWait chỉ được dùng như hint trong trường hợp spin ngắn có chủ đích.
- [ ] Retry có max attempts, backoff, jitter và deadline tổng.
- [ ] Chỉ retry lỗi transient và thao tác có idempotency phù hợp.
- [ ] Không retry đồng thời ở quá nhiều tầng.
- [ ] Có giới hạn concurrency và queue cho dependency.
- [ ] JFR/profiler/thread dump được dùng để xác nhận nguyên nhân.
- [ ] Throughput, p95/p99, CPU, lock wait và retry rate được so sánh trước/sau.
- [ ] Có theo dõi deadlock, livelock và starvation nếu workload yêu cầu.

## Kết luận

Lock contention xảy ra khi nhiều thread phải chờ cùng một vùng đồng bộ. Spin giữ thread ở trạng thái chạy để liên tục kiểm tra điều kiện và có thể tiêu thụ CPU trong lúc không tạo tiến triển. Retry loop thử lại thao tác thất bại; nếu không giới hạn và backoff, nó có thể khuếch đại tải, tạo retry storm và làm dịch vụ phụ thuộc quá tải hơn.

Để chẩn đoán, kết hợp thread dump, JFR, CPU profiler, lock wait/hold metrics, context switch, run queue và retry rate. Để khắc phục, rút ngắn critical section, giảm chia sẻ hoặc phân vùng lock, thay busy-wait bằng cơ chế chờ phù hợp và thiết kế retry có giới hạn, backoff, jitter, deadline cùng idempotency. Chỉ thay đổi concurrency sau khi đã đo và xác định đúng điểm nghẽn.

