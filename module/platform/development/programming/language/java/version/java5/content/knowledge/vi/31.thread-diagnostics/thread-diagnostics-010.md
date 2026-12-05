# Phối hợp trạng thái luồng với số liệu hàng đợi và khóa

## 1. Vì sao cần đọc trạng thái luồng cùng với queue và lock?

Khi một hệ thống Java xử lý chậm, nhìn riêng trạng thái thread hoặc độ dài queue thường không đủ để tìm nguyên nhân. Một thread ở `WAITING` có thể chỉ đang chờ công việc bình thường; một queue dài có thể do tải tăng tạm thời; một lock có nhiều waiter có thể là điểm nghẽn hoặc chỉ là critical section đang chạy lâu.

Chẩn đoán có ý nghĩa khi ghép ba góc nhìn:

1. **Trạng thái và stack của thread:** thread đang chạy, chờ, bị chặn hay đã kết thúc; nó đang dừng ở lời gọi nào?
2. **Số liệu executor và queue:** pool có đủ worker không, backlog đang tăng hay giảm, tác vụ hoàn tất với tốc độ nào?
3. **Số liệu lock:** có thread đang giữ khóa, bao nhiêu thread đang xếp hàng chờ và writer/reader có bị trì hoãn không?

Ví dụ, nếu queue của `ThreadPoolExecutor` liên tục tăng, toàn bộ worker đang hoạt động và stack trace cho thấy nhiều worker cùng chờ một lock, nguyên nhân có thể là critical section hoặc một dependency phía sau lock. Nếu queue tăng nhưng worker chủ yếu ở `RUNNABLE` và CPU cao, hệ thống có thể đang bị giới hạn bởi CPU hoặc vòng lặp tính toán. Nếu queue rỗng và worker ở `WAITING` trên `LinkedBlockingQueue.take()`, đó thường là trạng thái idle bình thường.

Bài thuộc chương **Chẩn đoán luồng** của module `JAVA_VERSION_JAVA5`. Các API quản lý thread, executor và lock được giới thiệu từ Java 5 hoặc phát triển tiếp sau đó vẫn còn hữu ích trong Java hiện đại. Trọng tâm là phối hợp dữ liệu từ `ThreadMXBean`, `ThreadInfo`, `ThreadPoolExecutor` và các lock để giải thích hiện tượng, thay vì kết luận từ một chỉ số đơn lẻ.

## 2. Ba lớp dữ liệu cần thu thập

| Lớp quan sát | Nguồn dữ liệu | Câu hỏi trả lời |
| --- | --- | --- |
| Thread | `ThreadMXBean`, `ThreadInfo`, thread dump | Thread đang ở state nào, stack đang dừng ở đâu, lock owner là ai? |
| Executor/queue | `ThreadPoolExecutor`, `BlockingQueue` | Pool có bão hòa không, backlog tăng không, task hoàn tất được bao nhiêu? |
| Lock | `ReentrantLock`, `ReentrantReadWriteLock`, `ThreadInfo` | Có bao nhiêu waiter, lock có đang giữ không, thread nào đang sở hữu monitor? |

Mỗi lớp có giới hạn riêng:

- Thread dump là ảnh chụp tại một thời điểm, không phải lịch sử liên tục.
- Các counter của executor và queue thường là số liệu ước lượng hoặc được đọc ở những thời điểm hơi khác nhau.
- Số waiter của lock thường là ước lượng, không phải danh sách chính xác để quyết định nghiệp vụ.
- Một stack trace cho biết thread đang ở đâu khi chụp, nhưng không tự giải thích vì sao nó ở đó.

Nên thu thập nhiều snapshot có timestamp và so sánh xu hướng. Một thread ở `WAITING` trong một snapshot chưa phải lỗi; một nhóm thread lặp lại cùng stack trong nhiều snapshot, đồng thời queue tăng và throughput giảm, mới là bằng chứng đáng điều tra.

## 3. Đọc Thread.State đúng ngữ cảnh

`Thread.State` có sáu trạng thái. Chúng mô tả trạng thái của thread trong JVM, không phải trạng thái nghiệp vụ của task.

| Trạng thái | Ý nghĩa | Dấu hiệu cần xem thêm |
| --- | --- | --- |
| `NEW` | Thread đã được tạo nhưng chưa start | Có phải thread bị tạo rồi bỏ quên? |
| `RUNNABLE` | Thread đang thực thi hoặc có thể được hệ điều hành cấp CPU | CPU time có tăng không, stack có lặp ở cùng đoạn tính toán không? |
| `BLOCKED` | Thread đang chờ lấy hoặc lấy lại intrinsic monitor (`synchronized`) | Lock owner là thread nào, monitor nào bị tranh chấp? |
| `WAITING` | Thread chờ vô thời hạn một hành động từ thread khác | Stack có ở `Object.wait`, `Thread.join`, `LockSupport.park` hoặc `Condition.await` không? |
| `TIMED_WAITING` | Thread chờ có thời hạn | Có phải `sleep`, timed wait, timed park hoặc timed condition không? |
| `TERMINATED` | Thread đã kết thúc | Task đã hoàn tất hay thread pool đã thay worker? |

### 3.1. BLOCKED không đại diện cho mọi loại lock contention

`BLOCKED` có nghĩa thread đang chờ intrinsic monitor, thường do đi vào một khối hoặc phương thức `synchronized` đang được thread khác giữ.

`ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore` và các cấu trúc dựa trên AQS thường dùng cơ chế park/unpark. Thread chờ các cấu trúc này thường xuất hiện ở `WAITING` hoặc `TIMED_WAITING`, với stack trace có thể đi qua `LockSupport.park()`.

Do đó:

- Nhiều thread `BLOCKED` cùng một monitor là dấu hiệu cần xem monitor owner.
- Nhiều thread `WAITING` trong `AbstractQueuedSynchronizer` hoặc `LockSupport.park` có thể đang chờ `ReentrantLock`, semaphore, condition hoặc một primitive khác.
- Không thấy `BLOCKED` không có nghĩa hệ thống không có lock contention.

Phải đọc cả `ThreadInfo.getLockInfo()`, lock owner và stack trace. Không phân loại lock contention chỉ bằng `Thread.State`.

### 3.2. WAITING không mặc nhiên là thread bị treo

Một worker trong pool thường gọi `BlockingQueue.take()` khi không có task. Nó có thể ở `WAITING` cho đến khi producer đưa công việc vào queue. Đây là hành vi bình thường.

Tương tự, một thread chờ `CountDownLatch.await()` hoặc `Condition.await()` có thể đang thực hiện đúng giao thức phối hợp.

Hãy hỏi:

- Thread có đang chờ đúng điều kiện dự kiến không?
- Điều kiện có thread nào chịu trách nhiệm làm thay đổi không?
- Queue có phần tử nhưng consumer vẫn không thức dậy không?
- Thread chờ đã vượt quá deadline hoặc SLA chưa?
- Stack và trạng thái có lặp lại qua nhiều snapshot không?

### 3.3. RUNNABLE không đồng nghĩa chắc chắn đang dùng CPU

`RUNNABLE` bao gồm thread đang chạy và thread có thể chạy khi được scheduler cấp CPU. Một số thread có thể đang ở lời gọi native hoặc chờ tài nguyên từ hệ điều hành mà vẫn được JVM biểu diễn là `RUNNABLE`.

Muốn biết thread có thực sự tiêu thụ CPU, hãy so sánh CPU time qua các khoảng đo, dùng profiler hoặc JFR. Không kết luận CPU-bound chỉ từ số thread `RUNNABLE`.

## 4. Lấy thread state, stack trace và lock owner bằng ThreadMXBean

`ThreadMXBean` thuộc `java.lang.management` và cung cấp góc nhìn quản lý thread trong JVM. Có thể lấy bean qua `ManagementFactory`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
        ManagementFactory.getThreadMXBean();

boolean includeMonitors =
        threadBean.isObjectMonitorUsageSupported();
boolean includeSynchronizers =
        threadBean.isSynchronizerUsageSupported();
ThreadInfo[] threadInfos = threadBean.dumpAllThreads(
        includeMonitors,
        includeSynchronizers
);

for (ThreadInfo info : threadInfos) {
    if (info == null) {
        continue;
    }

    System.out.println(
        info.getThreadName() + " " + info.getThreadState()
    );
    System.out.println("lock=" + info.getLockInfo());
    System.out.println(
        "owner=" + info.getLockOwnerName()
        + ", ownerId=" + info.getLockOwnerId()
    );

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("  at " + frame);
    }
}
```

`dumpAllThreads(true, true)` yêu cầu lấy thông tin monitor đang giữ và ownable synchronizer đang giữ nếu JVM hỗ trợ. Trước khi bật hai tùy chọn này trong công cụ tổng quát, có thể kiểm tra:

```java
boolean monitorsSupported =
        threadBean.isObjectMonitorUsageSupported();

boolean synchronizersSupported =
        threadBean.isSynchronizerUsageSupported();

ThreadInfo[] infos = threadBean.dumpAllThreads(
        monitorsSupported,
        synchronizersSupported
);
```

Nếu cần lấy một snapshot nhẹ hơn, có thể dùng overload giới hạn độ sâu stack hoặc lấy thông tin theo danh sách thread ID. Chỉ dump toàn bộ stack khi cần; số lượng thread lớn có thể tạo lượng dữ liệu đáng kể.

### 4.1. Các trường quan trọng trong ThreadInfo

| Phương thức | Ý nghĩa |
| --- | --- |
| `getThreadId()` | ID của thread trong JVM |
| `getThreadName()` | Tên thread, nên đặt tên có quy ước cho worker |
| `getThreadState()` | State tại thời điểm chụp |
| `getStackTrace()` | Stack trace tại thời điểm chụp |
| `getLockInfo()` | Thông tin lock mà thread đang chờ, nếu có |
| `getLockOwnerId()` | ID thread đang giữ lock mà thread này chờ |
| `getLockOwnerName()` | Tên owner của lock |
| `getLockedMonitors()` | Monitor đang được thread giữ, nếu thông tin được hỗ trợ và yêu cầu |
| `getLockedSynchronizers()` | Ownable synchronizer đang được thread giữ, nếu được hỗ trợ |

Khi một thread đang `BLOCKED`, lock owner thường giúp tìm thread đang giữ monitor. Với lock dựa trên AQS, `getLockOwnerId()` và stack trace có thể giúp nối waiter với owner; khả năng hiển thị cụ thể phụ thuộc loại synchronizer và JVM.

### 4.2. Đừng chỉ in state mà bỏ stack trace

Một báo cáo chỉ ghi `pool-1-thread-3: WAITING` gần như không đủ để chẩn đoán. Stack trace có thể cho biết thread đang:

- Chờ `LinkedBlockingQueue.take()` để nhận task.
- Chờ `Condition.await()` vì predicate chưa đúng.
- Chờ `ReentrantLock.lock()` qua `LockSupport.park()`.
- Chờ `Future.get()` để lấy kết quả của task khác.
- Chờ `Object.wait()` trên monitor.
- Đang thực thi một đoạn tính toán lặp lại.

Tên thread có ý nghĩa khi được đặt theo pool hoặc vai trò, ví dụ `orders-worker-1`, `billing-writer-2`, thay vì chỉ dùng tên mặc định khó phân biệt.

## 5. Ghép ThreadPoolExecutor với số liệu queue

`ThreadPoolExecutor` cung cấp các counter hữu ích cho giám sát:

| API | Thông tin |
| --- | --- |
| `getPoolSize()` | Số worker hiện tại trong pool |
| `getActiveCount()` | Ước lượng số worker đang thực thi task |
| `getLargestPoolSize()` | Số worker lớn nhất từng có |
| `getTaskCount()` | Ước lượng tổng số task đã được lên lịch thực thi |
| `getCompletedTaskCount()` | Ước lượng số task đã hoàn tất |
| `getQueue().size()` | Số task đang nằm trong work queue tại lúc đọc |
| `getQueue().remainingCapacity()` | Dung lượng còn lại nếu queue có giới hạn |
| `isShutdown()` / `isTerminated()` | Trạng thái vòng đời executor |

Các counter như `getActiveCount`, `getTaskCount` và `getCompletedTaskCount` là ước lượng. Chúng phù hợp để theo dõi xu hướng và dashboard, không phải số liệu đồng bộ chính xác để điều khiển logic nghiệp vụ.

`ThreadPoolExecutor` không cung cấp một counter rejection tích lũy chuẩn. Nếu cần metric này, hãy ghi nhận trong `RejectedExecutionHandler` của ứng dụng hoặc ở lớp submit task; giữ nguyên chính sách từ chối và không tự retry vô hạn trong handler.

`getQueue()` trả về work queue nội bộ. API này dành cho giám sát và debug; không nên tự ý xóa, thêm hoặc thao tác task qua queue này để điều khiển executor.

Ví dụ lấy snapshot:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;

static void reportPool(ThreadPoolExecutor executor) {
    BlockingQueue<Runnable> queue = executor.getQueue();

    System.out.println("poolSize=" + executor.getPoolSize());
    System.out.println("active~=" + executor.getActiveCount());
    System.out.println("largest=" + executor.getLargestPoolSize());
    System.out.println("tasks~=" + executor.getTaskCount());
    System.out.println("completed~=" + executor.getCompletedTaskCount());
    System.out.println("queueSize=" + queue.size());
    System.out.println(
        "remainingCapacity=" + queue.remainingCapacity()
    );
    System.out.println(
        "shutdown=" + executor.isShutdown()
        + ", terminated=" + executor.isTerminated()
    );
}
```

Các giá trị được đọc liên tiếp nên không phải một snapshot nguyên tử tại cùng một thời điểm. Khi tải thay đổi nhanh, tổng hoặc hiệu giữa các counter có thể không khớp chính xác. Hãy dùng timestamp và đọc lặp lại để xem xu hướng.

### 5.1. Queue dài nói lên điều gì?

Queue tăng liên tục thường cho thấy tốc độ submit lớn hơn tốc độ xử lý trong một khoảng thời gian. Có thể do:

- Worker đã đạt giới hạn và không thể nhận thêm task.
- Task chạy lâu hơn dự kiến.
- Worker bị block chờ lock, queue khác, Future hoặc I/O.
- Số worker quá ít so với workload.
- Một dependency downstream chậm làm worker giữ chỗ lâu.
- Task được submit theo burst vượt khả năng hấp thụ của pool.

Một queue lớn trong một khoảng ngắn không đủ để kết luận pool lỗi. Quan trọng là tốc độ queue tăng, tuổi của task chờ lâu nhất, throughput hoàn tất và latency của request.

### 5.2. Queue size không thể hiện tuổi của task

Hai queue có cùng 100 task có thể có tình trạng khác nhau:

- Queue A: task mới đến đều, worker xử lý nhanh, task cũ chỉ chờ vài mili giây.
- Queue B: task đầu tiên đã chờ nhiều giây và worker gần như không hoàn tất task nào.

Nên đo thêm queue wait time bằng cách ghi thời điểm enqueue và thời điểm task bắt đầu. Có thể bọc task bằng một đối tượng ghi `System.nanoTime()` lúc tạo/enqueue, sau đó ghi nhận thời gian khi `run()` bắt đầu. Với `submit`, cần giữ nguyên semantics của `FutureTask` hoặc bọc `Runnable`/`Callable` theo thiết kế phù hợp.

### 5.3. Phân biệt work queue của executor với queue nghiệp vụ

Một ứng dụng producer/consumer có thể có hai loại queue:

| Queue | Chứa gì? | Ý nghĩa khi giám sát |
| --- | --- | --- |
| Work queue của `ThreadPoolExecutor` | `Runnable`/task chờ worker thực thi | Cho biết backlog task trong executor |
| Queue nghiệp vụ (`BlockingQueue<Job>`) | Message/job đang chờ consumer | Cho biết backlog dữ liệu của pipeline |

Queue nghiệp vụ có thể tăng trong khi executor work queue vẫn rỗng, ví dụ consumer đang block hoặc số consumer không đủ. Ngược lại, work queue có thể tăng vì task chờ worker, dù queue nghiệp vụ không có phần tử.

Phải đặt tên metric rõ ràng như `executor_work_queue_depth` và `job_queue_depth`; không gộp chúng thành một con số "queue size".

## 6. Đọc số liệu lock

Các lock hiện hành cung cấp một số thông tin phục vụ quan sát. Đây là API chẩn đoán, không phải cơ chế khóa thay thế.

### 6.1. ReentrantLock

```java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock lock = new ReentrantLock(true);

boolean locked = lock.isLocked();
boolean hasWaiters = lock.hasQueuedThreads();
int estimatedWaiters = lock.getQueueLength();
boolean fair = lock.isFair();
```

- `isLocked()` cho biết lock hiện có đang được giữ không.
- `hasQueuedThreads()` cho biết có thread đang chờ lock hay không.
- `getQueueLength()` trả về ước lượng số thread đang chờ.
- `isFair()` cho biết lock được cấu hình theo fairness policy hay không.

Các giá trị này có thể thay đổi ngay sau khi đọc. Không dùng `getQueueLength()` làm điều kiện nghiệp vụ kiểu "đủ chỗ thì cho phép ghi"; hãy dùng thao tác khóa hoặc semaphore thực sự để đồng bộ.

### 6.2. ReentrantReadWriteLock

Với read/write lock, các chỉ số có thể giúp phân biệt reader và writer:

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

int readers = lock.getReadLockCount();
boolean writerActive = lock.isWriteLocked();
boolean queued = lock.hasQueuedThreads();
int estimatedWaiters = lock.getQueueLength();
```

`getReadLockCount()` là số lượt giữ read lock đang tồn tại tại thời điểm quan sát. Do lock có tính reentrant, giá trị này không nhất thiết bằng số thread đang đọc và cũng không phải số lượt đọc tích lũy. `isWriteLocked()` cho biết write lock đang được giữ. `getQueueLength()` vẫn chỉ là ước lượng.

Khi writer chờ lâu, hãy ghép các số liệu này với stack trace của reader đang giữ lock và thời gian critical section. Không chỉ nhìn số reader hiện tại; một reader giữ lock quá lâu có thể khiến writer latency tăng.

### 6.3. Không phải mọi lock đều cung cấp cùng bộ metric

`StampedLock` có API stamp và optimistic read khác với `ReentrantLock`; không nên giả định nó có cùng queue metrics hoặc semantics. Với synchronizer tự xây dựng, khả năng quan sát phụ thuộc API công khai của implementation.

Ưu tiên metric được API công khai bảo đảm. Không dựa vào reflection để đọc field nội bộ của AQS hoặc trạng thái private của JDK; các chi tiết đó có thể đổi giữa các phiên bản và module encapsulation.

## 7. Tương quan thread state, queue và lock

Không có một công thức đơn lẻ, nhưng một số mẫu kết hợp thường giúp thu hẹp nguyên nhân:

| Quan sát kết hợp | Giả thuyết cần kiểm tra |
| --- | --- |
| Queue tăng, active gần pool size, nhiều worker `BLOCKED` trên cùng monitor | Monitor contention hoặc owner giữ synchronized section quá lâu |
| Queue tăng, active gần pool size, nhiều worker `WAITING` ở `LockSupport.park`/AQS | Có thể chờ `ReentrantLock`, semaphore, condition hoặc synchronizer khác |
| Queue tăng, worker `RUNNABLE`, CPU cao | CPU-bound, vòng lặp retry/spin hoặc xử lý quá nặng |
| Queue tăng, worker chờ cùng một `Future.get()` | Task phụ thuộc chưa hoàn tất; kiểm tra task được chờ và nguy cơ pool starvation |
| Queue nghiệp vụ tăng, executor work queue rỗng | Consumer không đủ, consumer bị block hoặc pipeline downstream chậm |
| Queue rỗng, worker `WAITING` trong queue `take()` | Có thể là pool idle bình thường |
| Writer latency tăng, nhiều reader đang giữ read lock | Read critical section dài hoặc reader liên tục tới |
| Nhiều thread cùng chờ một owner ID | Kiểm tra thread owner, stack và thời gian giữ lock |
| Queue tăng, completed count gần như đứng yên | Worker bị treo, chờ lâu hoặc task không tiến triển |
| Nhiều thread `RUNNABLE` nhưng CPU time thấp | Thread có thể đang runnable nhưng không được cấp CPU thường xuyên, hoặc snapshot không phản ánh đủ thời gian |

Các mẫu trên là giả thuyết điều tra. Cần xác nhận bằng nhiều snapshot, CPU time, task latency và stack trace trước khi thay cấu hình pool hoặc loại lock.

## 8. Phân biệt deadlock, starvation, livelock và saturation

### 8.1. Deadlock

Deadlock xảy ra khi một nhóm thread tạo thành chu trình chờ tài nguyên. Ví dụ:

- Thread A giữ lock X và chờ lock Y.
- Thread B giữ lock Y và chờ lock X.

Thread trong chu trình không thể tiến triển nếu không có can thiệp. `ThreadMXBean.findDeadlockedThreads()` có thể phát hiện chu trình deadlock liên quan đến monitor và ownable synchronizer mà JVM hỗ trợ giám sát.

```java
long[] deadlockedIds = threadBean.findDeadlockedThreads();

if (deadlockedIds != null && deadlockedIds.length > 0) {
    ThreadInfo[] deadlocked = threadBean.getThreadInfo(
            deadlockedIds,
            true,
            true
    );

    for (ThreadInfo info : deadlocked) {
        if (info != null) {
            System.err.println(
                info.getThreadName() + " " + info.getThreadState()
            );
            for (StackTraceElement frame : info.getStackTrace()) {
                System.err.println("  at " + frame);
            }
        }
    }
}
```

`findDeadlockedThreads()` hữu ích hơn `findMonitorDeadlockedThreads()` khi cần xét cả ownable synchronizer như các lock thuộc `java.util.concurrent.locks`, nếu JVM hỗ trợ. Nếu implementation không hỗ trợ loại giám sát cần thiết, API có thể không cung cấp đầy đủ kết quả.

### 8.2. Starvation

Starvation là tình huống một thread không được cấp tài nguyên hoặc CPU đủ để tiến triển, trong khi thread khác vẫn tiếp tục. Nó không nhất thiết tạo chu trình deadlock nên công cụ deadlock detection có thể không phát hiện.

Dấu hiệu cần tìm:

- Một nhóm waiter có thời gian chờ tăng liên tục.
- Thread hoặc nhóm thread khác liên tục hoàn tất task.
- Fairness policy, ưu tiên thread hoặc tải không cân bằng gây bất lợi cho một nhóm.
- Writer chờ lâu trong workload read-heavy.

### 8.3. Livelock

Livelock xảy ra khi các thread vẫn hoạt động và liên tục phản ứng với nhau nhưng không hoàn tất công việc hữu ích. Stack có thể ở `RUNNABLE`, CPU có thể cao, nhưng throughput nghiệp vụ thấp.

Ví dụ hai thread liên tục retry một thao tác hoặc nhường nhau theo một giao thức không tạo tiến triển. Cần xem log trạng thái, retry count, CPU profile và kết quả nghiệp vụ.

### 8.4. Saturation

Saturation là pool hoặc tài nguyên đã đạt khả năng xử lý hiện tại. Queue có thể tăng, rejection có thể xuất hiện, nhưng không nhất thiết có deadlock. Cách xử lý có thể là backpressure, giới hạn submit, điều chỉnh concurrency hoặc tối ưu task; tăng thread mù quáng có thể làm downstream quá tải hơn.

## 9. Theo dõi CPU time và contention time

`ThreadMXBean` có thể cung cấp CPU time theo thread nếu JVM hỗ trợ:

```java
if (threadBean.isThreadCpuTimeSupported()) {
    if (!threadBean.isThreadCpuTimeEnabled()) {
        threadBean.setThreadCpuTimeEnabled(true);
    }

    long[] ids = threadBean.getAllThreadIds();

    for (long id : ids) {
        long cpuNanos = threadBean.getThreadCpuTime(id);
        long userNanos = threadBean.getThreadUserTime(id);

        System.out.println(
            "threadId=" + id
            + ", cpuNs=" + cpuNanos
            + ", userNs=" + userNanos
        );
    }
}
```

CPU time là tổng thời gian CPU thread đã sử dụng, không phải wall-clock latency. Để đánh giá mức tiêu thụ trong một khoảng, lấy hai mẫu cách nhau một khoảng thời gian và tính chênh lệch cho cùng thread ID còn sống.

Không so sánh trực tiếp CPU time tích lũy giữa thread đã sống lâu và thread mới tạo. Cũng cần xử lý trường hợp thread kết thúc giữa hai lần lấy mẫu.

### 9.1. Bật contention monitoring khi cần

Một số JVM hỗ trợ đo thời gian thread bị block hoặc chờ. Có thể kiểm tra và bật:

```java
if (threadBean.isThreadContentionMonitoringSupported()) {
    if (!threadBean.isThreadContentionMonitoringEnabled()) {
        threadBean.setThreadContentionMonitoringEnabled(true);
    }
}
```

Sau đó `ThreadInfo.getBlockedTime()` và `getWaitedTime()` có thể cung cấp thời gian tích lũy theo millisecond. Nếu monitoring chưa được bật hoặc không được hỗ trợ, giá trị có thể là `-1`.

Contended time và waited time không phải latency của một request cụ thể. Chúng là dữ liệu chẩn đoán ở cấp thread và có thể có overhead. Chỉ bật khi cần, kiểm tra hỗ trợ của JVM và đánh giá chi phí trên môi trường mục tiêu.

### 9.2. So sánh CPU time với wall-clock time

| Mẫu quan sát | Diễn giải có thể có |
| --- | --- |
| Wall time cao, CPU time tăng thấp | Thread dành nhiều thời gian chờ lock, I/O, queue hoặc dependency |
| Wall time cao, CPU time tăng gần tương ứng | Thread đang làm nhiều công việc CPU |
| CPU cao, throughput thấp, retry count cao | CAS/spin/retry có thể tiêu thụ CPU mà ít tạo tiến triển |
| Blocked/waited time tăng cùng queue backlog | Tắc nghẽn đồng bộ có thể đang làm chậm worker |

Đây là chỉ báo để điều tra, không phải bằng chứng duy nhất. CPU time không bao gồm mọi chi phí ở hệ điều hành hoặc thời gian thread không được schedule.

## 10. Một collector chẩn đoán kết hợp pool, thread và deadlock

Ví dụ sau gom các số liệu thường cần khi kiểm tra một pool. Nó dùng API công khai của JDK hiện đại và chỉ đọc trạng thái để quan sát.

Tạo tệp `ThreadPoolDiagnostics.java`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;

public final class ThreadPoolDiagnostics {

    private final ThreadPoolExecutor executor;
    private final ThreadMXBean threadBean;

    public ThreadPoolDiagnostics(ThreadPoolExecutor executor) {
        if (executor == null) {
            throw new NullPointerException("executor");
        }
        this.executor = executor;
        this.threadBean = ManagementFactory.getThreadMXBean();
    }

    public void dump() {
        BlockingQueue<Runnable> queue = executor.getQueue();

        System.out.println("=== EXECUTOR ===");
        System.out.println("poolSize=" + executor.getPoolSize());
        System.out.println("active~=" + executor.getActiveCount());
        System.out.println("largest=" + executor.getLargestPoolSize());
        System.out.println("taskCount~=" + executor.getTaskCount());
        System.out.println(
            "completed~=" + executor.getCompletedTaskCount()
        );
        System.out.println("workQueueSize=" + queue.size());
        System.out.println(
            "remainingCapacity=" + queue.remainingCapacity()
        );

        boolean monitors =
                threadBean.isObjectMonitorUsageSupported();
        boolean synchronizers =
                threadBean.isSynchronizerUsageSupported();

        ThreadInfo[] infos =
                threadBean.dumpAllThreads(monitors, synchronizers);

        System.out.println("=== THREADS ===");
        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }

            // Quy ước tên worker được ứng dụng cấu hình.
            if (!info.getThreadName().startsWith("orders-worker-")) {
                continue;
            }

            System.out.println(
                info.getThreadName()
                + " state=" + info.getThreadState()
                + " lock=" + info.getLockInfo()
                + " owner=" + info.getLockOwnerName()
                + "/" + info.getLockOwnerId()
            );

            StackTraceElement[] stack = info.getStackTrace();
            int limit = Math.min(stack.length, 5);
            for (int i = 0; i < limit; i++) {
                System.out.println("  at " + stack[i]);
            }
        }

        System.out.println("=== DEADLOCKS ===");
        try {
            long[] ids = threadBean.findDeadlockedThreads();
            if (ids == null || ids.length == 0) {
                System.out.println("none detected");
            } else {
                ThreadInfo[] deadlocked =
                        threadBean.getThreadInfo(ids, monitors, synchronizers);

                for (ThreadInfo info : deadlocked) {
                    if (info != null) {
                        System.out.println(
                            info.getThreadName()
                            + " state=" + info.getThreadState()
                        );
                    }
                }
            }
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                "deadlock detection for synchronizers is unsupported"
            );
        }
    }
}
```

Ứng dụng cần đặt tên worker nhất quán, ví dụ qua `ThreadFactory`, để collector lọc đúng nhóm thread. Không nên gọi `dump()` quá thường xuyên trong đường xử lý request; hãy chạy theo chu kỳ giám sát hoặc kích hoạt khi có cảnh báo.

### 10.1. Cách dùng collector

```java
ThreadPoolDiagnostics diagnostics =
        new ThreadPoolDiagnostics(ordersExecutor);

// Gọi từ health/diagnostic endpoint có kiểm soát
// hoặc từ tác vụ giám sát định kỳ.
diagnostics.dump();
```

Ví dụ chỉ in năm stack frame đầu tiên để báo cáo gọn. Khi cần điều tra sâu, lưu thread dump đầy đủ và bảo vệ dữ liệu log vì stack có thể chứa tên lớp, endpoint hoặc thông tin nội bộ.

## 11. Đo queue wait time và task execution time

Queue depth chỉ là số lượng. Để hiểu backlog ảnh hưởng request ra sao, nên đo hai khoảng:

- **Queue wait:** từ lúc task được enqueue đến lúc worker bắt đầu chạy.
- **Execution time:** từ lúc worker bắt đầu chạy đến khi task hoàn tất.

Một wrapper minh họa:

```java
final class TimedRunnable implements Runnable {
    private final Runnable delegate;
    private final long enqueuedAt;
    private final Metrics metrics;

    TimedRunnable(Runnable delegate, Metrics metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
        this.enqueuedAt = System.nanoTime();
    }

    @Override
    public void run() {
        long startedAt = System.nanoTime();
        metrics.recordQueueWait(startedAt - enqueuedAt);

        try {
            delegate.run();
        } finally {
            metrics.recordExecutionTime(
                System.nanoTime() - startedAt
            );
        }
    }
}
```

`Metrics` ở đây là abstraction của ứng dụng để ghi histogram hoặc timer. Nên dùng histogram có percentile phù hợp, không chỉ một biến trung bình. Wrapper cần giữ nguyên chính sách exception, context propagation và cancellation của hệ thống task. Với `submit(Callable)`, phải bọc Callable/FutureTask tương ứng để caller vẫn nhận được Future và exception như thiết kế.

Nếu wrapper được tạo trước khi task thực sự vào queue, thời gian chờ sẽ bao gồm cả khoảng từ lúc tạo wrapper đến lúc enqueue. Nếu cần đo chính xác queue wait, ghi timestamp ngay tại ranh giới submit/enqueue theo cách nhất quán với executor.

## 12. Chẩn đoán theo chuỗi bằng chứng

Một quy trình thực tế có thể thực hiện như sau:

1. **Xác nhận ảnh hưởng:** request latency, error rate, timeout và throughput có thay đổi không?
2. **Chụp executor metrics:** pool size, active count, queue depth, remaining capacity, completed task rate và rejected task count.
3. **Chụp nhiều thread dump:** lấy ít nhất vài snapshot cách nhau một khoảng ngắn phù hợp, không kết luận từ một dump duy nhất.
4. **Nhóm theo stack/state:** xem nhiều worker có cùng chờ một lock, Future, queue hoặc I/O không.
5. **Nối lock owner:** kiểm tra `lockOwnerId`, `lockOwnerName`, monitor và synchronizer đang giữ.
6. **Kiểm tra CPU:** so CPU time giữa hai mẫu và xem JFR/profiler nếu CPU cao.
7. **Kiểm tra deadlock:** gọi `findDeadlockedThreads()` và xem chu trình nếu có.
8. **Đối chiếu queue trend:** queue tăng, đứng yên hay giảm; task cũ nhất đã chờ bao lâu?
9. **Xác nhận giả thuyết:** thay đổi có kiểm soát một yếu tố và quan sát metric phục hồi.
10. **Ghi lại bằng chứng:** timestamp, JDK, cấu hình pool, thread dump, JFR recording và metric liên quan.

Không tăng `maximumPoolSize` ngay khi queue tăng. Nếu worker đang chờ database connection hoặc lock toàn cục, thêm worker có thể làm contention nặng hơn và đẩy áp lực xuống dependency.

## 13. Dùng jcmd và JFR để quan sát theo thời gian

`ThreadMXBean` phù hợp để lấy snapshot qua code hoặc JMX. Khi cần điều tra tiến trình đang chạy, các công cụ JDK hiện đại bổ sung góc nhìn bên ngoài ứng dụng.

### 13.1. Thread dump bằng jcmd

Có thể yêu cầu JVM tạo thread dump:

```bash
jcmd <pid> Thread.print
```

Thay `<pid>` bằng process ID của JVM cần kiểm tra. Thread dump giúp xem thread state, stack và thông tin monitor/lock mà JVM cung cấp. Lấy nhiều dump cách nhau một khoảng để nhận biết thread nào đứng yên ở cùng vị trí và thread nào vẫn tiến triển.

Không lấy dump liên tục với chu kỳ quá ngắn trên hệ thống có hàng chục nghìn thread. Dữ liệu dump có thể lớn và thao tác chẩn đoán cũng có chi phí.

### 13.2. Ghi Java Flight Recorder

Java Flight Recorder (JFR) là công cụ quan sát JVM hiện đại, phù hợp để xem sự kiện theo thời gian như CPU execution sample, monitor contention, thread park, thread sleep, allocation và GC.

Một lệnh mẫu:

```bash
jcmd <pid> JFR.start name=ThreadDiag settings=profile duration=60s filename=thread-diagnostics.jfr
```

Sau khi recording kết thúc, mở file bằng Java Mission Control hoặc công cụ đọc JFR phù hợp. Chọn cấu hình và thời lượng recording theo mức độ ảnh hưởng chấp nhận được; profile recording có thể tạo dữ liệu và overhead.

JFR giúp trả lời câu hỏi "điều gì xảy ra trong 60 giây vừa qua?" mà một thread dump đơn lẻ không thể trả lời. Nó bổ sung chứ không thay thế metric ứng dụng như queue depth, task latency và rejection count.

### 13.3. Ứng dụng dùng virtual threads

Virtual threads là lựa chọn hiện hành trong Java hiện đại cho nhiều tác vụ có thời gian chờ I/O. Khi ứng dụng dùng virtual threads:

- Không áp dụng máy móc giả định "mỗi task là một platform worker" như mô hình fixed thread pool truyền thống.
- Các metric của một `ThreadPoolExecutor` không mô tả toàn bộ số virtual thread đang tồn tại nếu ứng dụng không dùng executor đó.
- Dùng công cụ thread dump và JFR có hỗ trợ virtual thread của JDK đang triển khai để xem task và điểm park.
- Tiếp tục đo queue nghiệp vụ, thời gian chờ dependency, semaphore/connection pool và request latency; số lượng virtual thread lớn không loại bỏ giới hạn tài nguyên bên ngoài.

Cần kiểm tra tài liệu của JDK triển khai vì khả năng quan sát virtual thread và định dạng thread dump thay đổi theo phiên bản.

## 14. Giới hạn và sai lầm khi đọc số liệu

| Sai lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Thấy `WAITING` rồi kết luận thread bị treo | Worker idle hoặc chờ condition là bình thường | Đọc stack và điều kiện chờ |
| Chỉ tìm `BLOCKED` để phát hiện lock contention | AQS/`ReentrantLock` thường park và hiện `WAITING` | Xem stack, lock info và synchronizer |
| Thấy `RUNNABLE` rồi kết luận CPU cao | RUNNABLE không bảo đảm đang tiêu thụ CPU | So CPU time và profiler |
| Dùng `getQueueLength()` làm điều kiện nghiệp vụ | Đây là ước lượng tại một thời điểm | Dùng API acquire/tryAcquire thực tế |
| Coi executor counters là snapshot nguyên tử | Các counter thay đổi trong lúc đọc | Gắn timestamp và phân tích xu hướng |
| Chỉ nhìn queue size | Không biết task đã chờ bao lâu | Đo queue wait và oldest task age |
| Gộp queue executor và queue nghiệp vụ | Hai backlog đại diện hai tầng khác nhau | Đặt metric riêng |
| Tăng worker khi queue tăng mà chưa tìm nguyên nhân | Có thể làm lock hoặc downstream contention nặng hơn | Kiểm tra stack và dependency trước |
| Chỉ lấy một thread dump | Một snapshot không cho thấy tiến triển theo thời gian | Lấy nhiều snapshot có khoảng cách |
| Cho rằng không có deadlock nghĩa là không có starvation | Deadlock detector không phát hiện mọi dạng thiếu tiến triển | Theo dõi waiter latency và throughput theo nhóm |
| Bật contention monitoring mọi lúc mà không đánh giá | Có thể tạo overhead | Kiểm tra hỗ trợ, đo chi phí và bật có chủ đích |
| Đọc field nội bộ AQS bằng reflection | Phụ thuộc implementation và có thể bị module encapsulation chặn | Dùng API công khai và JFR |

## 15. Checklist khi điều tra pool bị chậm

- Queue executor và queue nghiệp vụ có được đo riêng không?
- Queue depth đang tăng liên tục hay chỉ tăng theo burst?
- Worker active có gần pool size không?
- Completed task rate có giảm không?
- Rejected task count và timeout count có tăng không?
- Worker đang `BLOCKED`, `WAITING`, `TIMED_WAITING` hay `RUNNABLE`?
- Stack trace của các worker có hội tụ về cùng lock hoặc dependency không?
- Lock owner có xác định được không?
- ReentrantLock queue length/read lock count có tăng kéo dài không?
- CPU time tăng nhanh hay thread chủ yếu chờ?
- Có deadlock cycle được JVM phát hiện không?
- Writer hoặc một nhóm task có dấu hiệu starvation không?
- Queue wait time và execution time phân bố thế nào?
- Nhiều thread dump có cho thấy cùng một nhóm thread không tiến triển?
- JFR có chỉ ra monitor contention, thread park hoặc CPU hot path không?
- Nếu dùng virtual threads, công cụ đang xem có bao phủ đúng loại thread đó không?

## 16. Bài tập tự kiểm tra

1. Vì sao một thread `WAITING` trong worker pool có thể là trạng thái bình thường?
2. `BLOCKED` khác `WAITING` như thế nào khi chẩn đoán lock?
3. Vì sao thread chờ `ReentrantLock` có thể không xuất hiện ở `BLOCKED`?
4. `RUNNABLE` có đảm bảo thread đang sử dụng CPU không?
5. `ThreadMXBean.dumpAllThreads(true, true)` thu thập loại thông tin nào?
6. Vì sao nên kiểm tra `isObjectMonitorUsageSupported()` và `isSynchronizerUsageSupported()`?
7. `ThreadPoolExecutor.getActiveCount()` có phải counter chính xác tại mọi thời điểm không?
8. Queue depth tăng cùng active count gần pool size gợi ý điều gì?
9. Vì sao cần phân biệt work queue của executor và queue nghiệp vụ?
10. `ReentrantLock.getQueueLength()` có thể dùng làm điều kiện nghiệp vụ không?
11. `findDeadlockedThreads()` giúp phát hiện dạng lỗi nào và không phát hiện được điều gì?
12. Phân biệt deadlock, starvation, livelock và saturation.
13. CPU time khác wall-clock latency như thế nào?
14. Vì sao `ThreadInfo.getBlockedTime()` có thể trả `-1`?
15. JFR bổ sung thông tin gì so với một thread dump?
16. Vì sao thêm worker không phải lúc nào cũng giải quyết queue backlog?
17. Khi dùng virtual threads, vì sao không thể chỉ dựa vào metrics của một fixed thread pool?

**Gợi ý đáp án:**

1. Worker có thể đang chờ queue có task; đó là trạng thái idle bình thường.
2. `BLOCKED` là chờ intrinsic monitor; `WAITING` là chờ một hành động không có timeout theo cơ chế như park, wait hoặc join.
3. AQS thường park thread qua `LockSupport`, nên state thường là `WAITING` hoặc `TIMED_WAITING`.
4. Không. RUNNABLE còn bao gồm thread có thể chạy khi scheduler cấp CPU và một số tình huống chờ tài nguyên hệ điều hành.
5. Thread state, stack trace, lock đang chờ, owner và tùy chọn monitor/ownable synchronizer đang giữ.
6. Vì JVM có thể không hỗ trợ một hoặc cả hai loại thông tin giám sát.
7. Không. Đây là ước lượng và có thể đổi ngay sau khi đọc.
8. Pool có thể bão hòa; cần xem task duration, stack và dependency để xác định nguyên nhân.
9. Chúng giữ loại dữ liệu khác nhau và backlog ở hai tầng khác nhau.
10. Không. Queue length là ước lượng chẩn đoán, không phải cơ chế đồng bộ.
11. Phát hiện chu trình deadlock monitor/ownable synchronizer mà JVM hỗ trợ; không phát hiện mọi starvation, livelock hay tắc nghẽn dependency ngoài JVM.
12. Deadlock là chu trình chờ; starvation là một thread bị trì hoãn kéo dài; livelock là hoạt động nhưng không tiến triển; saturation là đạt giới hạn năng lực xử lý.
13. CPU time là thời gian CPU thread đã dùng; wall-clock latency gồm cả thời gian chờ và xử lý.
14. Vì contention monitoring không được bật hoặc JVM không hỗ trợ.
15. JFR lưu sự kiện theo thời gian như CPU sample, monitor contention, thread park, allocation và GC.
16. Worker thêm có thể làm contention trên lock hoặc dependency downstream nặng hơn.
17. Metrics của pool chỉ mô tả pool đó; virtual threads và queue/dependency khác cần công cụ và metric riêng.

## 17. Tài liệu tham khảo

- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread dump, CPU time, contention monitoring và deadlock detection.
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): state, stack trace, lock owner và thông tin synchronizer.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool metrics, work queue và hook quản lý task.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): queue length và trạng thái lock phục vụ monitoring.
- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): số reader, write lock và queue metrics.
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): truy cập platform management beans.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api.html): ghi và phân tích sự kiện JVM.
- [JDK jcmd documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): chẩn đoán tiến trình JVM đang chạy.

**Ghi nhớ:** Chẩn đoán luồng hiệu quả cần ghép thread state và stack trace với queue backlog, tốc độ hoàn tất task và lock metrics. `BLOCKED` chủ yếu chỉ intrinsic monitor; lock dựa trên AQS thường park và xuất hiện ở `WAITING` hoặc `TIMED_WAITING`. Counter executor và queue length là số liệu quan sát, không phải snapshot nguyên tử. Hãy lấy nhiều mẫu có timestamp, kiểm tra CPU time và lock owner, dùng deadlock detection cho chu trình chờ, rồi xác nhận bằng JFR hoặc thread dump trước khi điều chỉnh pool.
