# Đọc nhiều thread dump theo thời gian thay cho một ảnh chụp

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích thread dump là snapshot của thread state, stack trace và thông tin đồng bộ tại một thời điểm.
- Thu thập nhiều thread dump trong cùng cửa sổ sự cố với timestamp, uptime và metadata có thể đối chiếu.
- Nhận diện thread qua tên, Java thread ID, native thread ID và stack signature; hiểu giới hạn của từng định danh.
- So sánh state, stack trace, monitor owner, synchronizer và số lượng thread qua các snapshot.
- Phân biệt CPU-bound, monitor contention, deadlock, I/O wait, thread-pool starvation và worker idle.
- Hiểu vì sao trạng thái RUNNABLE không đồng nghĩa thread chắc chắn đang tiêu thụ CPU.
- Đo CPU time theo thread bằng ThreadMXBean và đối chiếu với OS-level thread metrics.
- Kết hợp thread dump với JFR, GC logs, request latency và executor metrics để kiểm chứng giả thuyết.
- Điều tra thread count tăng, thread leak và các vấn đề liên quan virtual threads.
- Viết kết luận dựa trên thay đổi quan sát được qua thời gian thay vì suy luận từ một snapshot.

## 1. Thread dump là gì?

Thread dump là ảnh chụp trạng thái các thread trong một JVM tại thời điểm thu thập. Một dump thường chứa tên thread, trạng thái, stack trace và một số thông tin về monitor hoặc synchronizer mà thread đang giữ hay chờ.

Thread dump giúp trả lời:

- Thread đang thực thi đoạn code nào?
- Thread đang chờ monitor, condition, queue, future hay I/O?
- Có nhiều thread cùng chờ một lock không?
- Thread pool còn worker hoạt động hay tất cả đang bị giữ?
- Có chu trình deadlock không?
- Thread count có tăng qua thời gian không?

Một dump chỉ là một thời điểm. Nó không cho biết thread đã ở trạng thái đó bao lâu, vừa chuyển từ trạng thái nào, hay sẽ tiếp tục làm gì sau đó.

Ví dụ, một worker đang WAITING trên queue có thể là trạng thái bình thường khi hệ thống rảnh. Nếu nhiều worker ở trạng thái này trong khi queue rỗng, đó thường là dấu hiệu pool đang idle. Ngược lại, nếu tất cả worker đều BLOCKED hoặc chờ downstream trong khi queue tăng, hệ thống có thể bị thread-pool starvation.

## 2. Vì sao cần nhiều snapshot?

### 2.1. Snapshot không thể hiện diễn biến

Một thread có thể đang BLOCKED trong dump đầu tiên nhưng được giải phóng ngay sau đó. Một thread RUNNABLE có thể đang chạy CPU, đang ở native code hoặc vừa được scheduler đưa vào trạng thái có thể chạy.

Khi thu nhiều dump theo khoảng thời gian, ta quan sát được:

- Thread có giữ nguyên stack hay di chuyển qua các method?
- Thread có ở cùng trạng thái qua nhiều lần chụp không?
- Một nhóm thread có cùng chờ một monitor không?
- Thread owner có tiến triển hay bị mắc ở một operation khác?
- Số thread mới có tiếp tục xuất hiện?
- Queue và request latency có tăng cùng thời điểm không?

### 2.2. Ba dạng diễn biến điển hình

~~~text
A. CPU-bound: cùng thread, cùng call path lặp lại

T0: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate
T1: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate
T2: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate

B. Lock contention: nhiều thread chờ cùng monitor

T0: worker-1 BLOCKED -> waiting for Cache.lock
    worker-2 BLOCKED -> waiting for Cache.lock
    worker-3 RUNNABLE -> Cache.refresh (đang giữ lock)

T1: worker-1 BLOCKED -> waiting for Cache.lock
    worker-2 BLOCKED -> waiting for Cache.lock
    worker-3 RUNNABLE -> RemoteClient.read (vẫn giữ lock)

C. Worker idle: chờ queue bình thường

T0: worker-1 WAITING -> LinkedBlockingQueue.take
    worker-2 WAITING -> LinkedBlockingQueue.take
T1: worker-1 WAITING -> LinkedBlockingQueue.take
    worker-2 WAITING -> LinkedBlockingQueue.take
~~~

Các sơ đồ chỉ minh họa. Kết luận phải dựa trên stack thực tế, trạng thái qua thời gian và metric của ứng dụng.

### 2.3. Nhiều dump không tự động là profiler

Thread dump là sampling thưa của stack và state. Ba snapshot cùng một stack có thể gợi ý thread đang mắc ở một code path, nhưng không cho biết chính xác phần trăm CPU của method đó.

Để định lượng CPU, dùng per-thread CPU time hoặc profiler/JFR. Để đo wall-clock latency, dùng request tracing, duration events và application metrics.

## 3. Thu thập nhiều thread dump có thể so sánh

### 3.1. Xác nhận đúng process

Trước khi chụp, xác nhận PID và runtime:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Đảm bảo PID thuộc đúng service, đúng container/host và đúng thời điểm. Trong container, PID nhìn từ host có thể khác PID trong namespace của container. Ghi cả process identity và container/pod identity.

### 3.2. Dùng jcmd

Trên HotSpot, lệnh thường dùng:

~~~bash
jcmd <pid> Thread.print
~~~

Để yêu cầu thêm thông tin về ownable synchronizers trên các runtime hỗ trợ:

~~~bash
jcmd <pid> Thread.print -l
~~~

Kiểm tra cú pháp trên JDK đang chạy:

~~~bash
jcmd <pid> help Thread.print
~~~

Một số tùy chọn và định dạng thay đổi theo JDK/vendor. Không giả định mọi runtime cung cấp cùng output.

### 3.3. Dùng jstack

Có thể dùng:

~~~bash
jstack -l <pid>
~~~

jstack thường đi kèm JDK. Dùng đúng phiên bản công cụ tương thích với JVM đang điều tra. Tùy môi trường, attach có thể yêu cầu cùng user hoặc quyền phù hợp.

### 3.4. Signal và console

Trên Unix-like systems, HotSpot thường có thể tạo thread dump khi nhận SIGQUIT:

~~~bash
kill -3 <pid>
~~~

Dump thường được ghi vào stdout/stderr của JVM, tùy cách service được khởi chạy và redirect log. SIGQUIT trong HotSpot được dùng để yêu cầu dump; vẫn phải xác nhận behavior trên JVM/vendor cụ thể.

Trên Windows, Ctrl+Break trong console phù hợp có thể yêu cầu JVM in thread dump. Với service chạy nền, dùng công cụ attach được hỗ trợ thay vì giả định có console tương tác.

### 3.5. Chụp theo chuỗi

Một quy trình khởi đầu có thể là:

1. Chụp snapshot T0 khi triệu chứng đang xảy ra.
2. Chờ một khoảng ngắn, chẳng hạn 5–10 giây.
3. Chụp T1.
4. Chụp T2 sau một khoảng tương tự.
5. Nếu cần, chụp thêm snapshot khi tải giảm hoặc sau khi dependency phục hồi.

Khoảng cách phụ thuộc loại vấn đề. CPU loop có thể cần các snapshot cách nhau vài giây; deadlock tồn tại lâu có thể chỉ cần vài snapshot để xác nhận; sự cố ngắn cần chu kỳ chụp dày hơn nhưng phải cân nhắc overhead và dung lượng.

Không chụp liên tục với tần suất quá cao nếu chưa đánh giá tác động. Thread dump lớn có thể tạo I/O, tốn thời gian attach và làm tăng log volume.

### 3.6. Lưu riêng từng snapshot

Đặt tên file có PID và timestamp:

~~~bash
jcmd <pid> Thread.print -l > thread-2026-12-05T101500.txt
jcmd <pid> Thread.print -l > thread-2026-12-05T101510.txt
jcmd <pid> Thread.print -l > thread-2026-12-05T101520.txt
~~~

Ví dụ trên minh họa quy ước tên. Trong script thực tế, sinh timestamp duy nhất và ghi exit code. Không ghi đè dump trước bằng tên file cố định.

## 4. Metadata phải ghi cùng thread dump

Mỗi snapshot nên có một record đi kèm:

| Metadata | Vì sao cần |
|---|---|
| Timestamp có timezone | Ghép với logs, traces và metrics |
| JVM uptime | Phân biệt cùng process và process restart |
| PID/process start time | Tránh nhầm PID được tái sử dụng |
| Host/container/pod | Xác định đúng runtime instance |
| JDK vendor/version/build | Output và behavior có thể khác |
| GC/heap flags | Giải thích pause hoặc memory pressure |
| Request rate và concurrency | Biết tải tại thời điểm chụp |
| p50/p95/p99 latency | Gắn trạng thái thread với triệu chứng |
| Process/container CPU | Phân biệt CPU saturation với waiting |
| Queue depth/active workers | Đánh giá executor saturation |
| Downstream latency/error | Phát hiện dependency chậm |
| GC event gần thời điểm chụp | Nhận diện pause hoặc CPU cạnh tranh |

Nếu timestamp của thread dump và metrics không đồng bộ, correlation có thể sai. Đồng bộ clock và lưu timezone/uptime.

## 5. Đọc cấu trúc một thread dump

### 5.1. Thread header

Một thread header của HotSpot có thể trông như:

~~~text
"api-worker-17" #84 prio=5 os_prio=0 cpu=1250.00ms elapsed=52.00s tid=0x00007f... nid=0x2a17 waiting on condition
   java.lang.Thread.State: WAITING (parking)
~~~

Các trường có thể gồm:

- **Thread name:** tên do ứng dụng hoặc runtime đặt.
- **Java thread number/ID:** định danh thread trong JVM, tùy định dạng.
- **prio/os_prio:** mức ưu tiên Java/OS nếu được hiển thị.
- **cpu:** CPU time tích lũy nếu định dạng/runtime cung cấp.
- **elapsed:** thời gian elapsed theo cách output định nghĩa.
- **tid:** thông tin định danh thread nội bộ JVM trong output HotSpot.
- **nid:** native thread ID; thường hiển thị ở dạng hex trên HotSpot.
- **State:** trạng thái Java thread.

Không phải mọi JDK đều in cùng trường. Một số field có thể bị bỏ qua, thay đổi tên hoặc có semantics khác.

### 5.2. Nhận diện thread qua nhiều dump

Không nên ghép thread chỉ bằng một field:

- Tên thread có thể trùng nhau nếu pool tạo nhiều worker cùng pattern.
- Native ID có thể được OS tái sử dụng sau khi thread kết thúc.
- Java thread ID có thể không ổn định qua process restart.
- Stack thay đổi theo task đang thực thi.

Khi đối chiếu, kết hợp thread name, Java ID, native ID, process uptime, pool identity và stack signature. Xác nhận thread thuộc cùng process instance.

### 5.3. Stack trace

Stack trace thường hiển thị method đang hoạt động và các frame caller. Frame đầu gần điểm thực thi/chờ hiện tại nhất; các frame sau là caller sâu hơn.

So sánh stack qua nhiều dump:

- Cùng stack ở nhiều snapshot có thể chỉ ra operation kéo dài.
- Stack thay đổi liên tục có thể là tiến triển bình thường hoặc workload đa dạng.
- Cùng stack ở worker khác nhau có thể chỉ ra nhiều request cùng đi qua một code path.
- Một native frame có thể khiến Java stack không giải thích đủ thời gian chờ.

Stack signature có thể được tạo từ một số frame đầu có ý nghĩa, bỏ qua line number hoặc frame biến động không quan trọng.

## 6. Hiểu thread state đúng cách

### 6.1. RUNNABLE

RUNNABLE có nghĩa thread đang chạy hoặc có thể chạy theo định nghĩa của JVM. Nó không chứng minh thread đang chiếm CPU liên tục.

Thread RUNNABLE có thể:

- Thực thi bytecode Java.
- Ở trong native code.
- Đang thực hiện một operation có thể chờ ở cấp OS.
- Sẵn sàng chạy nhưng chưa được scheduler cấp CPU.

Nếu cùng thread RUNNABLE và cùng stack qua nhiều dump, đây là dấu hiệu cần kiểm tra CPU time, JFR execution samples và OS thread metrics.

### 6.2. BLOCKED

BLOCKED trong Java thread state thường có nghĩa thread đang chờ acquire intrinsic monitor, tức chờ vào synchronized block/method.

Dump có thể hiển thị:

~~~text
- waiting to lock <0x00000007...> (a com.example.Cache)
- locked <0x00000008...> (a java.lang.Object)
~~~

Nhiều thread BLOCKED chờ cùng monitor là dấu hiệu contention. Cần xác định owner đang giữ monitor và xem owner có tiến triển hay đang gọi I/O/remote service trong critical section.

### 6.3. WAITING

WAITING là trạng thái chờ không giới hạn thời gian theo API, ví dụ Object.wait(), Thread.join() hoặc LockSupport.park().

Đây có thể là trạng thái bình thường của:

- Worker chờ task trong queue.
- Thread chờ condition.
- Thread chờ future hoặc synchronizer.
- Background service đang idle.

Cần đọc stack để hiểu thread chờ điều gì và kiểm tra có task/condition nào lẽ ra phải đánh thức nó.

### 6.4. TIMED_WAITING

TIMED_WAITING là chờ có timeout, ví dụ sleep, wait(timeout), join(timeout) hoặc parkNanos.

Nhiều thread TIMED_WAITING có thể là timer, scheduler, polling worker hoặc retry loop. Nếu số thread tăng và mỗi thread chờ dài hạn, kiểm tra việc tạo thread không giới hạn hoặc lifecycle không shutdown.

### 6.5. NEW và TERMINATED

Thread NEW chưa bắt đầu thực thi; TERMINATED đã kết thúc. Thread dump thông thường tập trung vào thread đang tồn tại, nên hai trạng thái này có thể không xuất hiện như các thread sống.

### 6.6. Không kết luận từ state riêng lẻ

| State | Có thể bình thường | Cần điều tra khi |
|---|---|---|
| RUNNABLE | Worker xử lý request | CPU cao và stack lặp lại không tiến triển |
| BLOCKED | Chờ monitor ngắn | Nhiều thread chờ cùng lock lâu |
| WAITING | Worker idle trên queue | Task cần xử lý nhưng không có worker tiến triển |
| TIMED_WAITING | Scheduler/sleep | Polling dày, retry hoặc thread tăng không giới hạn |

State phải được đọc cùng stack, duration qua snapshot, lock owner và metrics.

## 7. So sánh nhiều dump theo thread identity và stack

### 7.1. Lập bảng thread theo snapshot

Sau khi đọc T0, T1 và T2, tạo bảng:

| Thread | T0 | T1 | T2 | Diễn giải ban đầu |
|---|---|---|---|---|
| api-worker-17 | RUNNABLE, Cache.load | RUNNABLE, Cache.load | RUNNABLE, Cache.load | Code path lặp; cần đo CPU |
| api-worker-18 | BLOCKED, Cache.lock | BLOCKED, Cache.lock | BLOCKED, Cache.lock | Contention kéo dài |
| api-worker-19 | WAITING, queue.take | RUNNABLE, Handler.run | WAITING, queue.take | Có vẻ xử lý task rồi idle |
| scheduler-1 | TIMED_WAITING, sleep | TIMED_WAITING, sleep | TIMED_WAITING, sleep | Có thể là timer bình thường |

Đây là ví dụ minh họa, không phải mẫu state cố định.

### 7.2. So sánh stack signature

Một cách nhóm đơn giản:

1. Chọn một số frame đầu của stack.
2. Chuẩn hóa line number nếu không cần.
3. Nhóm thread có stack signature giống nhau.
4. Đếm số thread trong từng nhóm ở mỗi snapshot.
5. Xem nhóm nào tăng, giảm hoặc tồn tại liên tục.

Ví dụ, nếu 30 worker cùng dừng ở RemoteClient.readResponse() qua nhiều snapshot, hãy kiểm tra downstream latency, socket timeout và connection pool.

### 7.3. Theo dõi thread count

Ghi tổng số thread và phân nhóm:

- Application worker.
- HTTP server worker.
- Scheduler/timer.
- GC/compiler/service thread.
- Virtual threads nếu công cụ hiển thị.
- Thread từ thư viện hoặc driver.

Thread count tăng liên tục có thể là thread leak, thread-per-request không được shutdown, tạo executor lặp lại hoặc scheduler không đóng.

Tổng thread count không đủ. Phân loại theo name prefix, stack, thread group và owner component.

### 7.4. Thread xuất hiện rồi biến mất

Thread mới xuất hiện ở T1 và không còn ở T2 có thể là task thread ngắn hạn hoặc worker được tạo theo nhu cầu. Điều này không nhất thiết là leak.

Quan tâm đến thread tồn tại lâu bất thường, tốc độ tạo thread cao và số lượng đồng thời tăng vượt dự kiến. So sánh thread start/termination metrics nếu có.

## 8. Phân biệt CPU-bound với waiting

### 8.1. Dấu hiệu CPU-bound

- Process/container CPU cao trong cùng cửa sổ.
- Nhiều thread RUNNABLE.
- Cùng thread hoặc nhóm thread lặp lại stack tính toán qua nhiều dump.
- Per-thread CPU time tăng đáng kể giữa các snapshot.
- JFR ExecutionSample tập trung vào cùng call tree.

Một thread có stack lặp lại nhưng CPU time không tăng nhiều có thể đang bị deschedule hoặc đang ở native path. Cần đối chiếu thêm.

### 8.2. Đo CPU time bằng ThreadMXBean

ThreadMXBean có thể cung cấp CPU time tích lũy theo thread nếu JVM hỗ trợ và cho phép bật:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()
        && !bean.isThreadCpuTimeEnabled()) {
    bean.setThreadCpuTimeEnabled(true);
}

long[] ids = bean.getAllThreadIds();

for (long id : ids) {
    long cpuNanos = bean.getThreadCpuTime(id);
    if (cpuNanos >= 0) {
        System.out.printf("threadId=%d cpuMs=%.3f%n",
                id, cpuNanos / 1_000_000.0);
    }
}
~~~

CPU time là giá trị tích lũy. Để biết thread có tiêu thụ CPU trong cửa sổ quan sát hay không, lấy hai mẫu:

- cpu0 tại T0.
- cpu1 tại T1.
- deltaCpu = cpu1 - cpu0.
- deltaWall = thời gian thực giữa hai lần lấy mẫu.

Ước lượng phần trăm một logical CPU được thread sử dụng:

\[
\text{CPU percent per thread}
=
\frac{\Delta \text{CPU time}}{\Delta \text{wall time}}
\times 100
\]

Nếu một thread tiêu thụ một logical CPU liên tục trong toàn cửa sổ, giá trị gần 100%. Tổng phần trăm của nhiều thread có thể vượt 100% trên process đa core.

Giá trị -1 có thể cho biết CPU time không được hỗ trợ hoặc không khả dụng. Việc bật CPU time có thể có overhead; chỉ bật khi cần và kiểm tra quyền/runtime.

### 8.3. CPU time không phải wall-clock time

Một operation mất 2 giây wall-clock nhưng chỉ dùng 10 ms CPU có thể dành phần lớn thời gian chờ I/O, lock hoặc scheduler. Ngược lại, một method tính toán liên tục có thể dùng CPU gần hết thời gian elapsed.

Đừng xếp hạng bottleneck chỉ bằng stack trace hoặc elapsed time trong header.

### 8.4. Đối chiếu OS-level thread CPU

Trên Linux, các công cụ có thể hữu ích:

~~~bash
top -H -p <pid>
pidstat -t -p <pid> 1
ps -L -p <pid> -o pid,tid,pcpu,stat,comm
~~~

Một số công cụ hiển thị OS TID ở decimal trong khi HotSpot dump hiển thị nid dạng hex. Chuyển đổi đúng trước khi ghép thread; xác nhận bằng tên/process và khoảng thời gian.

Trong container, kiểm tra CPU quota, throttling và cgroup metrics. Thread có thể RUNNABLE nhưng không được cấp CPU do quota hoặc host contention.

## 9. Phân tích monitor contention và deadlock

### 9.1. Tìm nhiều waiter cùng monitor

Khi nhiều thread BLOCKED, so sánh monitor identity trong dump. Nếu chúng cùng chờ một object monitor, nhóm đó có thể đang tranh chấp một critical section.

Tìm thread đang giữ monitor tương ứng. Stack của owner giúp biết nó đang:

- Tính toán trong synchronized block.
- Chờ I/O khi vẫn giữ monitor.
- Gọi callback có thể chặn.
- Chờ lock khác và tạo lock chain.
- Chạy code bình thường nhưng critical section quá dài.

### 9.2. Theo dõi owner qua nhiều snapshot

Nếu cùng owner vẫn giữ monitor và cùng stack qua nhiều dump, lock có thể bị giữ quá lâu. Nếu owner thay đổi và waiter được giải phóng, contention có thể là burst ngắn.

Đối chiếu với p95/p99 latency và số waiter. Một lock chỉ chặn một thread có thể không đáng kể; một monitor chặn hầu hết request worker có thể làm service ngừng tiến triển.

### 9.3. Deadlock

Deadlock là chu trình chờ tài nguyên: thread A giữ lock 1 và chờ lock 2, thread B giữ lock 2 và chờ lock 1.

Thread dump có thể in phần kết luận deadlock và chuỗi lock ownership. Dùng:

~~~bash
jcmd <pid> Thread.print -l
~~~

ThreadMXBean cũng có API tìm deadlocked threads qua monitor/synchronizer. Deadlock thường tồn tại qua nhiều snapshot với cùng chu trình; nhưng cần kiểm tra đúng monitor ownership và thread identity.

### 9.4. AQS và ownable synchronizers

ReentrantLock, Semaphore và các synchronizer khác có thể dựa trên AbstractQueuedSynchronizer và park. Chúng không nhất thiết xuất hiện như intrinsic monitor BLOCKED.

Dùng Thread.print -l khi runtime hỗ trợ để xem ownable synchronizers. Kết hợp JFR ThreadPark, stack trace và application-level lock metrics.

Không kết luận không có contention chỉ vì không thấy nhiều dòng waiting to lock.

## 10. Phân biệt I/O wait, queue wait và pool starvation

### 10.1. I/O wait

Thread có thể nằm trong socket/file operation. Stack có thể đi qua socket read/write hoặc native I/O method.

Dấu hiệu:

- CPU thấp so với wall-clock latency.
- Nhiều worker cùng chờ một endpoint hoặc client call.
- JFR SocketRead/SocketWrite duration dài nếu event được bật.
- Downstream latency/error hoặc connection pool wait tăng.

Xác minh timeout, retry, connection pool, DNS, network và downstream metrics. Thread dump không tự cho biết remote service nào là nguyên nhân.

### 10.2. Queue wait bình thường

Worker WAITING trên queue như LinkedBlockingQueue.take() có thể là idle bình thường khi không có task.

Nếu queue rỗng, worker chờ là trạng thái tốt. Không cố làm cho mọi thread RUNNABLE.

### 10.3. Thread-pool starvation

Pool starvation có thể xảy ra khi:

- Tất cả worker đang bị block ở dependency.
- Task cần worker để hoàn tất nhưng worker lại chờ task khác trong cùng pool.
- Queue tăng nhưng active worker không tiến triển.
- CallerRuns hoặc nested submit tạo dependency vòng.
- Thread pool quá nhỏ so với blocking workload.

So sánh queue depth, active count, completed task count, oldest task age và worker stack qua nhiều snapshot. Tăng pool size không phải giải pháp mặc định; có thể làm downstream quá tải hoặc tăng contention.

### 10.4. ForkJoinPool và common pool

ForkJoinPool dùng worker và work-stealing. Thread dump có thể cho thấy worker đang chạy task, park hoặc chờ join. Blocking operation không được quản lý phù hợp có thể làm giảm parallelism.

Kiểm tra số worker, queued submissions, steals và task behavior. Nếu dùng blocking I/O trong ForkJoinPool, đánh giá managed blocking hoặc executor riêng theo workload.

## 11. Kết hợp JFR và thread dump

Thread dump cho stack/state snapshot. JFR ghi event theo timeline và sampling. Hai nguồn bổ sung nhau:

| Câu hỏi | Thread dump | JFR |
|---|---|---|
| Thread đang ở stack nào? | Có | Có trong event có stack |
| State hiện tại là gì? | Có | Có event liên quan nhưng không phải snapshot state đầy đủ |
| Method nào tiêu thụ CPU nhiều? | Chỉ gợi ý qua stack lặp | Execution samples giúp định lượng tương đối |
| Monitor contention kéo dài? | Owner/waiter snapshot | JavaMonitorEnter duration và stack nếu enabled |
| Thread park? | Stack/state snapshot | ThreadPark events |
| Socket/file I/O duration? | Stack có thể gợi ý | I/O duration events nếu enabled |
| Thread count thay đổi? | Đếm snapshot | Thread lifecycle events tùy settings |

Các event JFR phổ biến tùy JDK/settings gồm:

- jdk.ExecutionSample.
- jdk.ThreadCPULoad.
- jdk.JavaMonitorEnter.
- jdk.ThreadPark.
- jdk.SocketRead và jdk.SocketWrite.
- Thread start/end events.

Kiểm tra event metadata và recording settings. Event không xuất hiện có thể do disabled, threshold hoặc runtime không hỗ trợ.

## 12. Quy trình điều tra nhiều thread dump

### Bước 1: Xác nhận triệu chứng

Ghi nhận CPU, latency, timeout, throughput, queue depth, error rate và thời điểm bắt đầu.

### Bước 2: Xác nhận process

Ghi PID, process start time, JDK, host/container và JVM uptime.

### Bước 3: Chụp T0, T1, T2

Dùng cùng command, cùng process và khoảng thời gian phù hợp. Ghi timestamp chính xác cho mỗi file.

### Bước 4: Đếm thread và phân nhóm

Nhóm theo pool/name prefix, state, stack signature và native ID. Ghi thread count tổng và count theo nhóm.

### Bước 5: So sánh state và stack

Xác định thread giữ nguyên stack, đổi stack, đổi state, biến mất hoặc mới xuất hiện. Không coi một state đơn lẻ là kết luận.

### Bước 6: Tìm lock chain

Nhóm BLOCKED thread theo monitor. Tìm owner và xem owner có tiến triển qua snapshot không. Kiểm tra ownable synchronizers nếu có.

### Bước 7: Đo CPU

Dùng ThreadMXBean hoặc OS per-thread metrics để tính delta CPU time. Đối chiếu với process/container CPU và quota.

### Bước 8: Kiểm tra I/O và queue

Đối chiếu stack, JFR I/O events, downstream metrics, executor active count và queue age.

### Bước 9: Xác minh bằng nguồn độc lập

Dùng JFR, GC logs, request traces, application metrics và thread pool metrics để kiểm chứng.

### Bước 10: Ghi kết luận và hành động

Mỗi kết luận cần có:

- Snapshot/time window.
- Thread identity hoặc nhóm thread.
- State/stack/lock pattern qua các dump.
- CPU/queue/I/O/latency evidence.
- Giả thuyết chính và alternative explanation.
- Hành động sửa và metric dùng để xác minh.

## 13. Ví dụ thực hành

### 13.1. CPU-bound loop

Một endpoint chậm và process CPU cao. Ba dump cách nhau vài giây cho thấy cùng nhóm worker RUNNABLE, stack lặp tại RuleEngine.evaluate() và PricingService.calculate().

ThreadMXBean cho thấy CPU time của các worker tăng gần bằng elapsed time. JFR ExecutionSample tập trung vào cùng call tree.

Giả thuyết CPU-bound được củng cố. Tiếp theo dùng profiler/benchmark để xác định vòng lặp hoặc thuật toán, sau đó đo lại CPU/request và latency.

### 13.2. Lock contention do remote call trong synchronized

Ba dump cho thấy 20 request workers BLOCKED chờ cùng monitor của cache. Một owner giữ monitor qua cả ba snapshot; stack owner nằm trong remote HTTP call.

Process CPU không cao nhưng p99 latency tăng. JFR JavaMonitorEnter cho thấy duration contention dài.

Nguyên nhân có khả năng là remote call được thực hiện trong critical section. Tách fetch remote khỏi synchronized region, dùng single-flight refresh hoặc snapshot update; xác minh contention và p99 giảm.

### 13.3. Downstream chậm làm pool starvation

Queue depth tăng, active worker count bằng pool size. Nhiều dump cho thấy worker stack trong socket read tới cùng downstream. CPU process thấp, request timeout tăng.

Đây là dấu hiệu worker bị giữ bởi I/O. Kiểm tra downstream latency, timeout, connection pool và retry. Bounded queue/backpressure bảo vệ heap; executor riêng hoặc async design có thể cô lập workload nếu phù hợp.

### 13.4. Worker idle bình thường

Nhiều worker WAITING tại queue take trong các snapshot, queue depth bằng 0, CPU thấp, latency bình thường. Đây là pool idle, không phải treo.

Không tăng worker chỉ vì thấy nhiều WAITING thread. Hãy xem workload và queue metrics.

### 13.5. Thread leak

Thread count tăng từ 80 lên 300 qua các chu kỳ. Các thread mới có tên report-worker-* , stack chờ queue riêng và không biến mất sau khi job hoàn tất.

Source/metrics cho thấy mỗi lần tạo report lại tạo một executor mới nhưng không shutdown. Đóng executor theo lifecycle, tái sử dụng pool phù hợp và xác minh thread count plateau sau nhiều chu kỳ.

## 14. Virtual threads và giới hạn của platform-thread dump

Virtual threads có thể tồn tại với số lượng rất lớn và được mount/unmount trên platform threads. Vì vậy, dump chỉ tập trung vào platform threads có thể không thể hiện đầy đủ trạng thái từng virtual thread.

Khi ứng dụng dùng virtual threads:

- Xác định JDK version và cách dump hỗ trợ virtual threads.
- Kiểm tra command Thread.dump_to_file và help trên đúng JDK nếu cần structured dump.
- Dùng JFR virtual-thread events nếu runtime hỗ trợ.
- Theo dõi số virtual thread đang sống và lifecycle.
- Phân biệt virtual thread đang chờ với carrier/platform thread bị chiếm dụng.
- Điều tra pinning khi virtual thread giữ carrier trong tình huống runtime ghi nhận.

Không áp dụng trực tiếp cách đếm worker platform thread để suy ra số task đang hoạt động trong ứng dụng virtual-thread-per-task.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Kết luận từ một dump | Không biết state có kéo dài hay không | Chụp nhiều snapshot có timestamp |
| RUNNABLE nghĩa là CPU cao | Có thể ở native code hoặc chờ scheduler | Đo CPU time/JFR/OS metrics |
| WAITING luôn là thread bị treo | Worker idle thường chờ queue | Đọc stack và queue depth |
| BLOCKED luôn là deadlock | Có thể chỉ là contention ngắn | So owner/waiter qua thời gian |
| Thread name đủ để ghép thread | Tên có thể trùng hoặc tái sử dụng | Kết hợp IDs, process uptime và stack |
| nid luôn là decimal | HotSpot thường in nid dạng hex | Chuyển đổi trước khi ghép OS TID |
| Cùng stack chứng minh CPU loop | Thread có thể bị block/deschedule | Đối chiếu per-thread CPU delta |
| Không có monitor contention nghĩa không có lock wait | AQS/park không nhất thiết là intrinsic monitor | Xem synchronizer, ThreadPark và metrics |
| Tăng thread pool luôn sửa starvation | Có thể quá tải downstream | Xác định nơi worker bị giữ và thêm backpressure |
| Thread dump thay thế JFR | Snapshot không cho timeline/sample đầy đủ | Dùng hai nguồn bổ sung nhau |
| Thread count cao luôn là leak | Pool có thể được cấu hình lớn hợp lệ | Theo dõi trend, owner và lifecycle |
| Dump dày càng tốt | Tăng overhead và log volume | Chọn cadence theo incident |

## 16. Bảo vệ dữ liệu và vận hành an toàn

Thread dump có thể chứa tên package/class nội bộ, thread names, endpoint, file path và một phần dữ liệu trong stack/local representation tùy công cụ. Hãy:

- Lưu file ở thư mục có quyền hạn chế.
- Không upload dump công khai hoặc đính kèm vào ticket không được phép.
- Che thông tin nhạy cảm trước khi chia sẻ.
- Ghi metadata nhưng không đưa token/password vào tên thread hoặc custom labels.
- Giới hạn số snapshot và thời gian giữ file.
- Không chạy attach command liên tục trên instance đang quá tải.
- Bảo đảm dump thuộc đúng process và không nhầm PID sau restart.

Thread dump thường nhẹ hơn heap dump nhưng vẫn có chi phí và có thể rất lớn trong ứng dụng nhiều thread.

## 17. Checklist đọc nhiều thread dump

- [ ] Đã xác nhận đúng PID, process start time, host/container và JDK.
- [ ] Có ít nhất hai snapshot trong cùng incident window; thường dùng ba snapshot để nhìn xu hướng.
- [ ] Timestamp/timezone/uptime được ghi rõ.
- [ ] Khoảng cách giữa các lần chụp phù hợp với vấn đề.
- [ ] Thread được ghép bằng nhiều dấu hiệu, không chỉ thread name.
- [ ] Đã so sánh state và stack signature.
- [ ] Đã đếm thread theo pool/name prefix.
- [ ] Đã nhóm BLOCKED threads theo monitor và tìm owner.
- [ ] Đã xem WAITING/park stack để phân biệt idle với starvation.
- [ ] Đã đo CPU time delta cho nghi vấn CPU-bound.
- [ ] Đã đối chiếu OS/container CPU và throttling.
- [ ] Đã kiểm tra I/O duration, downstream latency và queue metrics.
- [ ] Đã xem JFR/GC logs khi cần.
- [ ] Đã ghi alternative explanations và giới hạn bằng chứng.
- [ ] Dump được lưu và chia sẻ theo chính sách bảo mật.

## 18. Tự kiểm tra sau bài học

1. Thread dump là snapshot của những thông tin nào?
2. Vì sao một dump không đủ để xác định thread bị kẹt?
3. Nên lưu metadata nào cùng mỗi snapshot?
4. Phân biệt Java thread ID, native thread ID và thread name.
5. Vì sao native ID có thể được tái sử dụng?
6. RUNNABLE có chứng minh thread đang tiêu thụ CPU không?
7. Phân biệt BLOCKED, WAITING và TIMED_WAITING.
8. Làm thế nào nhận diện CPU-bound qua nhiều snapshot?
9. Tính CPU percentage per thread từ hai lần đo ThreadMXBean như thế nào?
10. Vì sao CPU time và wall-clock time có thể khác nhau lớn?
11. Làm thế nào tìm monitor owner khi nhiều thread BLOCKED?
12. Vì sao AQS contention có thể không xuất hiện như intrinsic monitor BLOCKED?
13. Phân biệt worker idle với thread-pool starvation bằng metric nào?
14. Thread dump và JFR bổ sung cho nhau như thế nào?
15. Vì sao virtual-thread application cần cách quan sát khác platform-thread pool?
16. Cần lưu ý gì khi chụp và chia sẻ thread dump production?

## Tài liệu tham khảo

- [jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [jstack tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jstack.html)
- [ThreadMXBean API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Thread.State API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Ghi nhớ

Thread dump là snapshot; chuỗi snapshot có timestamp mới cho biết thread có tiến triển, giữ nguyên stack/state, chờ lock hay bị kẹt trong operation. Hãy ghép thread bằng name, Java/native IDs, process uptime và stack signature; đọc state cùng stack và lock ownership. RUNNABLE không đồng nghĩa CPU cao, WAITING có thể là worker idle, còn BLOCKED không tự động là deadlock. Đo CPU time delta bằng ThreadMXBean hoặc OS metrics, đối chiếu queue/active worker, downstream latency, JFR và GC logs. Với virtual threads, kiểm tra công cụ/JDK có hỗ trợ dump đầy đủ hay không. Kết luận cần nêu rõ time window, thread pattern, bằng chứng độc lập và giới hạn; lưu dump an toàn và chỉ chụp với cadence cần thiết.
