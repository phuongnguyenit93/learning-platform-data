# Tái hiện tranh chấp khóa, deadlock và tác vụ bị chặn

Một Java service có thể chậm hoặc ngừng xử lý request dù process vẫn sống và CPU không cao. Một nhóm thread có thể chờ cùng một monitor, hai thread có thể giữ khóa theo thứ tự ngược nhau và tạo deadlock, hoặc toàn bộ worker của một thread pool có thể bị chiếm bởi các tác vụ đang chờ những tác vụ con nằm trong chính queue của pool đó.

Bài thực hành này giúp bạn chủ động tái hiện ba tình huống, thu thập thread dump và JFR, đọc thread state cùng lock ownership, xây dựng wait-for graph, xác định nguyên nhân gốc và kiểm chứng cách sửa. Các ví dụ có thời lượng hữu hạn để có thể quan sát trong môi trường lab.

Sau bài thực hành, bạn có thể:

- Phân biệt lock contention, deadlock, thread starvation và task blocking.
- Tạo contention có kiểm soát bằng `synchronized`.
- Tạo deadlock hai monitor có thể tái hiện ổn định.
- Tái hiện thread-pool starvation khi parent task chờ child task trên cùng executor.
- Lấy nhiều thread dump và tìm thread đang giữ hoặc chờ khóa.
- Đọc `BLOCKED`, `WAITING`, `TIMED_WAITING` cùng stack trace.
- Dùng JFR/JMC để đối chiếu monitor contention, thread park và latency.
- Sửa bằng lock ordering, critical section ngắn, timeout và thiết kế executor phù hợp.

## 1. Phân biệt các hiện tượng

Các hiện tượng dưới đây có thể cùng làm giảm throughput nhưng cơ chế khác nhau.

| Hiện tượng | Điều xảy ra | Dấu hiệu thường gặp |
|---|---|---|
| Lock contention | Nhiều thread tranh cùng một khóa; một số phải đợi owner nhả khóa | Thread `BLOCKED`, monitor wait/enter, critical section kéo dài |
| Deadlock | Một chu trình chờ khóa khiến các thread trong chu trình không thể tiến triển | Các thread giữ và chờ khóa theo vòng; thread dump có thể báo deadlock |
| Task blocking | Thread đang chờ một điều kiện, I/O, future hoặc queue | `WAITING`, `TIMED_WAITING`, đôi khi `RUNNABLE` ở native I/O |
| Thread-pool starvation | Worker bị chiếm bởi task không hoàn tất, task cần chạy lại nằm trong queue của pool | Pool active hết, queue tăng, parent task chờ child task |
| Starvation | Một thread/task liên tục không được cấp CPU hoặc tài nguyên cần thiết | Một số task tiến triển, task khác chờ rất lâu |
| Livelock | Các thread vẫn hoạt động và thay đổi trạng thái nhưng không hoàn thành công việc | CPU có thể cao; log cho thấy retry/nhường nhau lặp lại |

Deadlock là một dạng kẹt tiến triển có chu trình phụ thuộc. Starvation có thể xảy ra mà không có chu trình khóa. Một thread ở `WAITING` cũng chưa chắc là lỗi: worker nhàn rỗi chờ task là bình thường.

## 2. Java thread state và khóa

Java định nghĩa các trạng thái thread quan sát được qua `Thread.State`:

| State | Ý nghĩa | Ví dụ |
|---|---|---|
| `NEW` | Thread đã tạo nhưng chưa start | `new Thread(...)` |
| `RUNNABLE` | Đang chạy hoặc sẵn sàng chạy; có thể đang ở native code | Tính toán, một số native I/O |
| `BLOCKED` | Chờ lấy intrinsic monitor | Đi vào `synchronized` đang bị thread khác giữ |
| `WAITING` | Chờ vô thời hạn một hành động khác | `Object.wait()`, `Thread.join()`, `LockSupport.park()` |
| `TIMED_WAITING` | Chờ với timeout | `sleep()`, `wait(timeout)`, timed park |
| `TERMINATED` | Đã kết thúc | `run()` hoàn tất |

### 2.1. BLOCKED khác WAITING

`BLOCKED` trong thread dump thường có nghĩa thread đang chờ monitor của một khối hoặc method `synchronized`. Thread đó chưa vào được critical section vì monitor đang thuộc về thread khác.

`WAITING` mô tả thread đang chờ một sự kiện hoặc điều kiện. Ví dụ:

- `Object.wait()`: thread nhả monitor và chờ được notify.
- `Future.get()`: thread chờ kết quả task.
- `Thread.join()`: thread chờ thread khác kết thúc.
- `LockSupport.park()`: thread bị park, thường xuất hiện trong các synchronizer như `ReentrantLock`.

Thread chờ `ReentrantLock` có thể hiện là `WAITING`/park thay vì `BLOCKED`, vì `ReentrantLock` dùng cơ chế synchronizer riêng chứ không phải intrinsic monitor.

### 2.2. Monitor và ReentrantLock

| Đặc điểm | `synchronized` | `ReentrantLock` |
|---|---|---|
| Loại khóa | Intrinsic monitor | Explicit lock |
| Giải phóng | Tự động khi rời synchronized block/method | Phải gọi `unlock()`, thường trong `finally` |
| Timeout khi lấy khóa | Không có API timeout trực tiếp | Có `tryLock(timeout, unit)` |
| Interruptible acquisition | Không có cách interrupt chờ monitor như API lock | Có `lockInterruptibly()` |
| Condition | `wait/notify/notifyAll` trên monitor | Có thể tạo nhiều `Condition` |
| Chẩn đoán | Thread dump hiển thị monitor ownership | `jstack -l` có thể hiển thị ownable synchronizers |

Không nên chọn explicit lock chỉ vì có nhiều API hơn. `synchronized` phù hợp với nhiều critical section ngắn và dễ kiểm tra. Chọn lock rõ ràng khi cần timeout, interruptible acquisition hoặc nhiều condition.

## 3. Chuẩn bị môi trường lab

Bạn cần JDK có:

- `java` và `javac`.
- `jps`, `jstack` hoặc `jcmd`.
- JFR và Java Mission Control nếu muốn phân tích recording.

Kiểm tra:

~~~bash
java -version
javac -version
jcmd -h
jps -h
~~~

Chạy ví dụ trong process riêng, không dùng production service. Các chương trình deadlock cố ý tạo thread không tiến triển; ví dụ bên dưới dùng daemon thread hoặc thời gian chạy giới hạn để lab có thể kết thúc.

Ghi lại JDK vendor/version, OS, CPU quota và command line. Thread dump và JFR event details có thể thay đổi giữa các bản JDK.

## 4. Lab A — tái hiện lock contention bằng synchronized

Trong ví dụ này, nhiều worker cùng cập nhật một bộ đếm được bảo vệ bởi một monitor. Ta cố ý giữ monitor trong lúc `Thread.sleep()` để tạo khoảng chờ rõ ràng. Đây là cách mô phỏng contention; trong ứng dụng thật, không nên sleep hoặc thực hiện I/O trong critical section nếu không cần thiết.

Tạo file `LockContentionDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;

public final class LockContentionDemo {
    private static final Object LOCK = new Object();
    private static int counter;

    public static void main(String[] args) throws Exception {
        int workers = 6;
        int iterations = 80;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] threads = new Thread[workers];

        for (int i = 0; i < workers; i++) {
            final int workerId = i;
            threads[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                    for (int n = 0; n < iterations; n++) {
                        synchronized (LOCK) {
                            counter++;
                            // Cố ý giữ monitor để quan sát contention.
                            Thread.sleep(25);
                        }
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }, "contender-" + workerId);
            threads[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread thread : threads) {
            thread.join();
        }
        System.out.println("counter=" + counter);
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac LockContentionDemo.java
java LockContentionDemo
~~~

Vì mỗi worker phải vào cùng monitor và giữ khóa 25 ms ở mỗi vòng, các thread khác có thể xuất hiện ở trạng thái `BLOCKED`. Thời gian chạy đủ dài để bạn lấy dump trong lúc contention đang diễn ra.

### 4.1. Quan sát trong lúc chương trình chạy

Mở terminal khác, tìm PID:

~~~bash
jps -lv
~~~

Lấy thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid> > contention-1.txt
~~~

Tìm các thread tên `contender-*`. Bạn có thể thấy:

- Một thread đang ở trong synchronized block và sở hữu monitor.
- Các thread khác ở `BLOCKED`.
- Dòng `waiting to lock` trỏ tới monitor đang được giữ.
- Dòng `locked` trong stack của owner chỉ ra monitor mà thread đó đang sở hữu.

Lấy nhiều dump cách nhau vài giây. Nếu cùng một thread thường xuyên giữ khóa lâu và các thread khác liên tục chờ cùng monitor, đây là bằng chứng contention có tính lặp lại.

### 4.2. Đọc kết quả

Hãy trả lời:

1. Thread nào đang giữ monitor?
2. Thread nào đang chờ monitor?
3. Critical section kéo dài bao lâu?
4. Có công việc nào bên trong khóa không cần được bảo vệ không?
5. Số worker tăng có làm throughput tăng tương ứng không?

Trong ví dụ này, số worker nhiều hơn không tăng tốc vì chỉ một thread có thể vào critical section tại một thời điểm. Thêm worker chỉ làm số thread chờ tăng.

## 5. Lab B — tạo deadlock hai monitor

Deadlock kinh điển xảy ra khi hai thread giữ hai khóa theo thứ tự ngược nhau:

- Thread A giữ Lock A rồi chờ Lock B.
- Thread B giữ Lock B rồi chờ Lock A.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"giữ"| LA["Lock A"]
    A -->|"chờ"| LB["Lock B"]
    B["Thread B"] -->|"giữ"| LB
    B -->|"chờ"| LA
~~~

### 5.1. Code tái hiện có đồng bộ thời điểm

Tạo file `DeadlockDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;

public final class DeadlockDemo {
    private static final Object LOCK_A = new Object();
    private static final Object LOCK_B = new Object();
    private static final CountDownLatch BOTH_HOLD_FIRST_LOCK =
            new CountDownLatch(2);

    private static void runA() {
        synchronized (LOCK_A) {
            BOTH_HOLD_FIRST_LOCK.countDown();
            awaitOtherThread();
            synchronized (LOCK_B) {
                System.out.println("A acquired both locks");
            }
        }
    }

    private static void runB() {
        synchronized (LOCK_B) {
            BOTH_HOLD_FIRST_LOCK.countDown();
            awaitOtherThread();
            synchronized (LOCK_A) {
                System.out.println("B acquired both locks");
            }
        }
    }

    private static void awaitOtherThread() {
        try {
            BOTH_HOLD_FIRST_LOCK.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        Thread a = new Thread(DeadlockDemo::runA, "deadlock-A");
        Thread b = new Thread(DeadlockDemo::runB, "deadlock-B");
        // Daemon thread để process lab tự thoát sau thời gian quan sát.
        a.setDaemon(true);
        b.setDaemon(true);
        a.start();
        b.start();

        BOTH_HOLD_FIRST_LOCK.await();
        Thread.sleep(20_000);
        System.out.println("Lab observation window ended");
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac DeadlockDemo.java
java DeadlockDemo
~~~

`CountDownLatch` bảo đảm cả hai thread đã giữ khóa thứ nhất trước khi cùng tiến tới khóa thứ hai. Khi latch mở, mỗi thread thử lấy khóa mà thread kia đang giữ. Hai daemon thread bị kẹt, nhưng main thread kết thúc sau 20 giây để process lab tự thoát.

### 5.2. Xác nhận deadlock bằng thread dump

Trong khoảng 20 giây:

~~~bash
jps -lv
jcmd <pid> Thread.print -l
~~~

HotSpot thường phát hiện monitor deadlock và in phần mô tả các thread tham gia chu trình. Tìm:

- `deadlock-A` giữ Lock A và chờ Lock B.
- `deadlock-B` giữ Lock B và chờ Lock A.
- Các dòng `waiting to lock` và `locked`.
- Phần deadlock summary ở cuối dump nếu VM phát hiện được chu trình.

### 5.3. Vì sao đây là deadlock thật?

Một thread đang `BLOCKED` chưa đủ để kết luận deadlock. Ở ví dụ này có chu trình phụ thuộc:

1. A chỉ có thể tiến triển nếu lấy được B.
2. B chỉ có thể tiến triển nếu lấy được A.
3. A vẫn giữ A trong lúc chờ B.
4. B vẫn giữ B trong lúc chờ A.
5. Không thread nào có thể tự giải phóng khóa đang giữ.

Chu trình này không có điều kiện bên ngoài nào có thể phá vỡ, nên cả hai thread không thể tiến triển.

### 5.4. Điều kiện Coffman

Deadlock thường được mô tả bằng bốn điều kiện cần cùng tồn tại:

- **Mutual exclusion:** tài nguyên chỉ một thread sử dụng tại một thời điểm.
- **Hold and wait:** thread giữ tài nguyên này trong khi chờ tài nguyên khác.
- **No preemption:** tài nguyên không bị cưỡng bức thu hồi khỏi owner.
- **Circular wait:** tồn tại chu trình thread chờ tài nguyên do thread khác giữ.

Thiết kế có thể giảm nguy cơ deadlock bằng cách phá vỡ ít nhất một điều kiện, thường là thống nhất lock ordering hoặc tránh giữ khóa khi chờ tài nguyên khác.

## 6. Lab C — thread-pool starvation do chờ task con

Không phải mọi tác vụ bị chặn đều là deadlock khóa. Một lỗi phổ biến khác là worker trong bounded thread pool submit task con vào cùng pool rồi gọi `Future.get()`. Nếu tất cả worker đều đang chờ task con, không còn worker nào chạy task con trong queue.

Tạo file `PoolStarvationDemo.java`:

~~~java
import java.util.concurrent.*;

public final class PoolStarvationDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch parentsStarted = new CountDownLatch(2);

        for (int i = 0; i < 2; i++) {
            final int parentId = i;
            pool.submit(() -> {
                parentsStarted.countDown();
                Future<String> child = pool.submit(
                    () -> "child-result-" + parentId
                );
                try {
                    System.out.println(
                        Thread.currentThread().getName()
                        + " waiting for child"
                    );
                    System.out.println(child.get());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } catch (ExecutionException e) {
                    throw new RuntimeException(e.getCause());
                }
            });
        }

        parentsStarted.await();
        System.out.println("Both parent tasks started");
        // Giữ cửa sổ quan sát để lấy thread dump.
        Thread.sleep(15_000);
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
    }
}
~~~

Chạy:

~~~bash
javac PoolStarvationDemo.java
java PoolStarvationDemo
~~~

Hai worker chạy parent tasks. Mỗi parent submit child task vào cùng executor rồi chờ child hoàn tất. Vì cả hai worker đều đang chờ, child tasks không có worker để thực thi. Sau 15 giây, main gọi `shutdownNow()` để ngắt parent tasks và kết thúc lab.

### 6.1. Dấu hiệu trong thread dump

Thread dump thường cho thấy hai pool worker:

- Không ở `BLOCKED` trên Java monitor của business lock.
- Đang `WAITING` hoặc `TIMED_WAITING` trong `FutureTask.get()`/AQS.
- Stack trace có parent task và future wait.
- Queue executor vẫn có child tasks chưa chạy.

Đây là thread-pool starvation do thiết kế phụ thuộc đồng bộ, không phải monitor deadlock. Thread dump có thể không in deadlock summary vì không tồn tại chu trình monitor ownership.

### 6.2. Vì sao tăng pool size không phải giải pháp tổng quát?

Tăng số worker từ hai lên ba có thể cho phép một child chạy trong ví dụ đơn giản này. Nhưng nếu child task tiếp tục submit task con và chờ, hoặc số parent task đồng thời lớn hơn pool size, starvation vẫn có thể xảy ra.

Thiết kế tốt hơn là tránh blocking wait giữa các task phụ thuộc trong cùng bounded executor. Dùng composition bất đồng bộ, tách executor theo loại công việc hoặc thiết kế task không cần submit rồi chờ task con.

## 7. Đọc thread dump có hệ thống

Thread dump là snapshot của thread state, stack và một phần thông tin đồng bộ tại thời điểm lấy. Một dump đơn lẻ hữu ích để định hướng; nhiều dump cách nhau vài giây giúp nhận ra trạng thái lặp lại hay tiến triển.

### 7.1. Lấy dump bằng jcmd

~~~bash
jcmd <pid> Thread.print
jcmd <pid> Thread.print -l
~~~

`-l` yêu cầu thông tin lock bổ sung trên các JDK hỗ trợ. Kiểm tra:

~~~bash
jcmd <pid> help Thread.print
~~~

### 7.2. Lấy dump bằng jstack

~~~bash
jstack -l <pid> > thread-1.txt
~~~

Trên Windows PowerShell:

~~~powershell
jstack.exe -l 12345 | Out-File -Encoding utf8 thread-1.txt
~~~

Lấy thêm dump sau một khoảng ngắn:

~~~bash
jstack -l <pid> > thread-2.txt
jstack -l <pid> > thread-3.txt
~~~

Không cần chụp liên tục với tần suất quá cao. Chọn khoảng cách đủ để quan sát trạng thái có thay đổi hay không và ghi lại timestamp.

### 7.3. Các dòng lock quan trọng

Một đoạn dump có thể có dạng minh họa:

~~~text
"worker-2" #18 prio=5 os_prio=0 tid=0x... nid=0x... waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.Service.update(Service.java:42)
        - waiting to lock <0x00000000abc> (a java.lang.Object)

"worker-1" #17 prio=5 os_prio=0 tid=0x... nid=0x... runnable
   java.lang.Thread.State: RUNNABLE
        at com.example.Service.update(Service.java:38)
        - locked <0x00000000abc> (a java.lang.Object)
~~~

Đây là output giả lập để giải thích cách đọc:

- `worker-2` đang chờ monitor có identity `0x...abc`.
- `worker-1` đang giữ cùng monitor.
- Stack trace cho biết call site nơi thread chờ và nơi owner đang chạy.

Identity hiển thị trong dump là giá trị chẩn đoán của VM, không phải địa chỉ ổn định để dùng giữa các lần chạy. Không so sánh object ID giữa hai process hoặc sau khi object lifecycle thay đổi.

### 7.4. Ownable synchronizers

Với `ReentrantLock` hoặc synchronizer dựa trên AQS, `jstack -l` có thể hiển thị phần ownable synchronizers và thread đang sở hữu synchronizer. Tên field và format thay đổi theo JDK.

Nếu chỉ đọc phần `BLOCKED`, bạn có thể bỏ lỡ thread đang park để chờ explicit lock. Hãy xem cả:

- Thread state.
- Stack frame trong `LockSupport.park`, AQS hoặc `ReentrantLock`.
- Ownable synchronizer section.
- Thread owner và các thread đang chờ.

### 7.5. Thread dump không phải CPU profile

`RUNNABLE` không có nghĩa thread chắc chắn đang dùng CPU. Nó có thể đang ở native code hoặc sẵn sàng chạy. Nếu cần tìm thread tiêu thụ CPU:

1. Dùng OS tool để tìm native thread ID đang dùng CPU.
2. Đối chiếu với `nid` trong thread dump.
3. Lấy JFR execution samples hoặc profiler để tìm hot stack.

## 8. Xây dựng wait-for graph

Khi có nhiều thread và nhiều khóa, hãy biểu diễn phụ thuộc thành đồ thị:

- Node thread: T1, T2, T3.
- Node lock/resource: L1, L2, L3.
- Cạnh thread → lock: thread đang chờ lock.
- Cạnh lock → thread: lock đang do thread sở hữu.

Ví dụ:

~~~mermaid
flowchart LR
    T1["T1"] -->|"chờ"| L2["L2"]
    L2 -->|"được giữ bởi"| T2["T2"]
    T2 -->|"chờ"| L3["L3"]
    L3 -->|"được giữ bởi"| T3["T3"]
    T3 -->|"chờ"| L1["L1"]
    L1 -->|"được giữ bởi"| T1
~~~

Chu trình T1 → L2 → T2 → L3 → T3 → L1 → T1 thể hiện circular wait. Nếu tài nguyên là monitor và ownership được xác định đầy đủ, đây là bằng chứng mạnh về deadlock.

### 8.1. Không nhầm graph với danh sách thread chờ

Nhiều thread cùng chờ một lock có thể chỉ là contention nếu owner cuối cùng vẫn tiến triển và sẽ nhả khóa. Deadlock cần chu trình không thể tiến triển. Một queue dài hoặc nhiều `WAITING` cũng không tự tạo thành deadlock.

### 8.2. Resource không phải monitor

Wait-for graph có thể bao gồm:

- Java monitor.
- Explicit lock.
- Semaphore hoặc permit.
- Connection pool slot.
- Thread pool worker.
- Future/task dependency.
- I/O hoặc remote response.

Thread dump có thể chỉ ra một phần graph. Để thấy queue, permit và remote dependency, cần thêm application metrics và tracing.

## 9. Dùng JFR để đo contention và blocking

JFR bổ sung góc nhìn theo thời gian cho thread dump. Thread dump cho snapshot; JFR giúp thấy event lặp lại, duration và stack trong một khoảng.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=locking-lab settings=profile duration=2m filename=locking-lab.jfr
~~~

Hoặc điều khiển từng bước:

~~~bash
jcmd <pid> JFR.start name=locking-lab settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=locking-lab filename=locking-lab.jfr
jcmd <pid> JFR.stop name=locking-lab
~~~

Kiểm tra command hỗ trợ trên JDK:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 9.1. Event cần quan sát

Tên event và threshold phụ thuộc JDK/recording settings. Các nhóm thường hữu ích:

| Nhóm event | Câu hỏi |
|---|---|
| Java monitor enter/contention | Thread nào chờ intrinsic monitor và trong bao lâu? |
| Java monitor wait | Thread nào gọi wait và thời gian chờ ra sao? |
| Thread park | Thread nào park trong synchronizer hoặc cơ chế chờ? |
| Thread CPU load/execution samples | Thread nào tiêu thụ CPU và đang ở stack nào? |
| Thread start/end | Có tạo/hủy thread bất thường không? |
| Socket/file I/O | Thread đang chờ I/O hay giữ lock trong lúc I/O? |

Trong JMC, chọn time range có latency tăng, lọc monitor/park events, sort theo duration, group theo thread và stack trace. Đối chiếu event với thread dump tại cùng thời điểm.

### 9.2. Threshold và event coverage

Một số event duration chỉ được ghi khi vượt threshold. Nếu contention ngắn không xuất hiện, không thể kết luận không có lock contention. Kiểm tra recording settings, threshold và JDK event availability.

JFR profile mặc định không phải lúc nào cũng ghi mọi sự kiện với mọi threshold. Khi cần chi tiết hơn, dùng custom JFR settings có kiểm soát và đo overhead.

### 9.3. Tương quan không tự chứng minh nguyên nhân

Monitor contention tăng cùng p99 có thể liên quan, nhưng cần xác định request nào chờ, lock owner đang làm gì và critical section có nằm trên request path không. Một monitor có contention cao ở background housekeeping có thể không ảnh hưởng endpoint đang chậm.

## 10. Phân tích contention: từ triệu chứng đến nguyên nhân

Một quy trình thực tế:

1. Xác định endpoint/task và time window có latency tăng.
2. Lấy thread dump ít nhất hai hoặc ba thời điểm.
3. Nhóm thread theo state, stack và lock identity.
4. Xác định monitor/synchronizer được chờ nhiều nhất.
5. Tìm owner và thời gian owner giữ lock.
6. Mở source tại acquisition/release path.
7. Kiểm tra critical section có I/O, sleep, logging, callback hoặc gọi code bên ngoài không.
8. Đối chiếu JFR duration, request trace và pool metrics.
9. Đề xuất thay đổi nhỏ nhất để giảm thời gian giữ khóa.
10. Đo lại cùng workload.

### 10.1. Lock convoy

Lock convoy xảy ra khi nhiều thread xếp hàng chờ cùng một khóa. Khi owner nhả khóa, một thread tiếp theo lấy được, thực hiện critical section dài rồi thread khác tiếp tục chờ. Hàng đợi làm throughput giảm và latency tăng.

Nếu critical section giữ lock trong 20 ms, một monitor đơn lẻ không thể cho nhiều thread chạy phần protected code song song. Tăng thread count có thể làm queue dài hơn mà không tăng throughput.

### 10.2. Critical section quá rộng

Các thao tác thường không nên đặt trong synchronized block nếu không cần bảo vệ trạng thái:

- Network call.
- File I/O.
- Database query.
- Sleep hoặc chờ future.
- Serialization/compression lớn.
- Callback vào code bên ngoài không kiểm soát.

Giữ lock trong lúc chờ tài nguyên bên ngoài kéo dài thời gian owner và có thể tạo chuỗi blocking lan rộng.

### 10.3. Lock granularity

Một global lock dễ hiểu nhưng có thể serialize toàn bộ hoạt động. Có thể cân nhắc:

- Chia khóa theo key hoặc partition.
- Dùng concurrent collection.
- Dùng immutable snapshot và atomic reference.
- Giảm dữ liệu cần bảo vệ.
- Chuyển công việc nặng ra ngoài critical section.

Lock striping tăng khả năng song song nhưng làm logic phức tạp hơn; cần kiểm thử race condition và lock ordering.

## 11. Khắc phục deadlock bằng lock ordering

Biện pháp phổ biến là định nghĩa một thứ tự toàn cục cho các khóa. Mọi code path phải lấy nhiều khóa theo cùng thứ tự.

Ví dụ chuyển tiền giữa hai account:

~~~java
final class Account {
    final long id;
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

static void transfer(Account from, Account to, long amount) {
    Account first = from.id < to.id ? from : to;
    Account second = from.id < to.id ? to : from;

    synchronized (first) {
        synchronized (second) {
            if (from.balance < amount) {
                throw new IllegalStateException("Insufficient funds");
            }
            from.balance -= amount;
            to.balance += amount;
        }
    }
}
~~~

Vì mọi transfer đều khóa account theo ID tăng dần, hai thread chuyển tiền theo hướng ngược nhau vẫn dùng cùng thứ tự khóa. Điều này phá vỡ circular wait trong thiết kế này.

Điều kiện: ID phải duy nhất và ổn định; mọi code path lấy các account lock phải tuân thủ cùng thứ tự. Nếu có khóa thứ ba, nó cũng phải nằm trong thứ tự toàn cục.

### 11.1. Dùng tryLock với timeout

Với `ReentrantLock`, có thể thử lấy khóa trong một khoảng thời gian:

~~~java
boolean firstLocked = false;
boolean secondLocked = false;
try {
    firstLocked = firstLock.tryLock(200, TimeUnit.MILLISECONDS);
    if (!firstLocked) {
        return false;
    }

    secondLocked = secondLock.tryLock(200, TimeUnit.MILLISECONDS);
    if (!secondLocked) {
        return false;
    }

    performUpdate();
    return true;
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return false;
} finally {
    if (secondLocked) {
        secondLock.unlock();
    }
    if (firstLocked) {
        firstLock.unlock();
    }
}
~~~

Timeout giúp thread không chờ vô hạn và có thể giải phóng khóa đã lấy trước đó. Nó không thay thế lock ordering: nhiều thread có thể liên tục timeout/retry tạo livelock hoặc starvation. Cần backoff, giới hạn retry và metric.

### 11.2. Tránh giữ lock khi chờ

Không giữ một monitor trong khi gọi network hoặc chờ future. Nếu cần lấy dữ liệu bên ngoài:

1. Đọc/chuẩn bị dữ liệu ngoài lock.
2. Vào critical section ngắn để kiểm tra và cập nhật trạng thái.
3. Thoát lock.
4. Gửi notification hoặc thực hiện I/O sau khi đã nhả lock nếu semantics cho phép.

Phải giữ tính nhất quán của state; không chuyển code ra ngoài lock một cách máy móc nếu nó làm xuất hiện race condition.

## 12. Khắc phục thread-pool starvation

Với parent/child task, tránh để parent chiếm worker trong lúc đồng bộ chờ child trên cùng bounded executor.

### 12.1. Dùng composition bất đồng bộ

Ví dụ với `CompletableFuture`:

~~~java
CompletableFuture<String> child =
    CompletableFuture.supplyAsync(this::computeChild, executor);

CompletableFuture<Result> result =
    child.thenApply(this::combine);
~~~

Callback được nối thành pipeline thay vì giữ một worker block trong `get()`. Cần chú ý executor được truyền vào và các callback blocking; `thenApplyAsync` với executor phù hợp giúp kiểm soát nơi callback chạy.

### 12.2. Tách executor theo loại công việc

Có thể tách:

- CPU-bound tasks vào pool có kích thước phù hợp CPU.
- Blocking I/O tasks vào executor được thiết kế cho blocking.
- Scheduled tasks vào scheduler riêng.
- Child tasks vào executor có capacity/lifecycle rõ ràng.

Tách pool giúp giảm ảnh hưởng chéo nhưng không tự loại bỏ deadlock giữa các executor nếu chúng chờ lẫn nhau.

### 12.3. Bounded queue và backpressure

Queue không giới hạn có thể biến starvation thành memory growth. Dùng queue có capacity, rejection policy phù hợp, timeout và admission control. Khi quá tải, từ chối hoặc trì hoãn công việc có kiểm soát thường tốt hơn giữ vô hạn task không thể chạy.

## 13. Các trường hợp chờ khác cần nhận diện

Không phải mọi task bị chặn đều do Java lock.

| Stack/state thường gặp | Khả năng | Dữ liệu bổ sung |
|---|---|---|
| `BLOCKED` tại `synchronized` | Monitor contention | Owner, lock identity, nhiều dump |
| `WAITING` trong `FutureTask.get` | Chờ task/future | Executor active count và queue |
| `WAITING` trong `LockSupport.park` | Explicit lock, condition hoặc queue | Ownable synchronizers, JFR park |
| `WAITING` tại `Object.wait` | Chờ notify/condition | Producer/consumer protocol |
| `TIMED_WAITING` tại `sleep` | Delay có chủ ý hoặc retry/backoff | Timer, retry policy |
| `RUNNABLE` trong native socket read | Có thể chờ I/O ở native layer | JFR I/O, OS/network metrics |
| Thread pool worker không có task | Idle bình thường | Queue depth và active count |

### 13.1. Object.wait và notify

Khi gọi `wait()`, thread phải sở hữu monitor; sau đó nó nhả monitor và chuyển sang chờ. Khi được notify, thread phải cạnh tranh lấy lại monitor trước khi tiếp tục.

Không nên dùng `if` để kiểm tra condition trước `wait()`; dùng vòng `while` vì có thể có spurious wakeup và condition có thể không còn đúng khi thread lấy lại monitor:

~~~java
synchronized (lock) {
    while (!condition) {
        lock.wait();
    }
    consume();
}
~~~

### 13.2. I/O blocking

Thread chờ socket hoặc file không nhất thiết ở `BLOCKED`. Kiểm tra stack native, JFR I/O events, socket metrics, timeout và downstream server. Nếu thread giữ monitor trong lúc chờ I/O, một vấn đề I/O có thể lan thành lock contention.

## 14. Từ thread dump đến sửa lỗi: case study

Giả sử API cập nhật hai tài khoản có p99 tăng và một số request timeout.

### Bằng chứng ban đầu

- Thread dump 1 và 2 đều có `transfer-17` chờ monitor của account B.
- `transfer-09` giữ monitor account B và chờ monitor account A.
- Một thread khác giữ A và chờ B.
- JFR cho thấy monitor contention duration tăng trong cùng time range.

### Phân tích

Hai code path khóa account theo thứ tự khác nhau. Có chu trình:

~~~text
transfer-09: giữ B -> chờ A
transfer-17: giữ A -> chờ B
~~~

Đây là deadlock, không chỉ là một thread giữ khóa lâu. Nếu chỉ có nhiều thread chờ B nhưng owner vẫn hoàn tất, đó là contention.

### Sửa

Chuẩn hóa thứ tự khóa theo account ID tăng dần cho mọi transfer. Thêm test chạy đồng thời transfer A→B và B→A với timeout để phát hiện kẹt.

### Kiểm chứng

- Chạy workload concurrency cao lặp lại.
- Lấy nhiều thread dump khi tải cao.
- Xác nhận không còn chu trình monitor ownership.
- Đo monitor contention duration và request p99.
- Kiểm tra số dư và invariant nghiệp vụ sau test.

Không chỉ kiểm tra service không timeout; cần xác minh tính đúng đắn dữ liệu sau khi thay đổi đồng bộ.

## 15. Kịch bản capstone thực hành

Thực hiện theo thứ tự:

### Bước 1: Chạy lock contention demo

Biên dịch và chạy `LockContentionDemo`. Trong lúc chạy, lấy ít nhất hai thread dump cách nhau vài giây. Ghi thread owner, waiting threads và monitor identity.

### Bước 2: Chạy deadlock demo

Chạy `DeadlockDemo`. Lấy thread dump trong cửa sổ quan sát. Vẽ wait-for graph và xác định chu trình. Ghi lại phần deadlock summary nếu JVM in ra.

### Bước 3: Chạy pool starvation demo

Chạy `PoolStarvationDemo`. Xác định parent tasks đang chờ future và child tasks chưa chạy. Giải thích vì sao không có monitor deadlock.

### Bước 4: Thu JFR

Chạy lại contention demo với JFR recording. Trong JMC:

- Chọn time range khi worker cùng tranh khóa.
- Lọc monitor contention/park events.
- Sort theo duration.
- Group theo thread và stack.
- Đối chiếu với thread dump.

### Bước 5: Áp dụng cách sửa

- Với contention: giảm critical section và loại bỏ sleep/I/O bên trong lock.
- Với deadlock: áp dụng lock ordering nhất quán.
- Với pool starvation: bỏ synchronous child wait hoặc tách executor.

### Bước 6: Chạy lại cùng workload

Giữ số worker, số iteration, input và môi trường như baseline. So sánh:

- Thời gian hoàn thành.
- Throughput.
- p95/p99 latency nếu đo request.
- Số thread `BLOCKED`/park và duration.
- Queue depth/active worker.
- Deadlock detection.
- Tính đúng đắn dữ liệu.

## 16. Ma trận bằng chứng và quyết định

| Bằng chứng | Diễn giải có thể | Hành động tiếp theo |
|---|---|---|
| Nhiều thread BLOCKED cùng monitor, owner tiến triển | Contention | Đo hold time, thu hẹp critical section |
| Chu trình thread giữ/chờ monitor | Deadlock | Chuẩn hóa lock ordering hoặc đổi protocol |
| Pool worker WAITING trong Future.get, queue còn child task | Pool starvation | Không block worker chờ task cùng pool |
| Thread park lâu nhưng pool queue rỗng | Có thể chờ condition/lock bình thường | Xem stack và protocol |
| Thread RUNNABLE cùng stack qua nhiều dump, CPU cao | Có thể compute loop/hot path | JFR execution samples/profiler |
| Thread RUNNABLE ở native socket read, CPU thấp | Có thể I/O wait | JFR I/O và downstream telemetry |
| Contention duration cao nhưng p99 không đổi | Lock có thể không nằm trên critical path | Đối chiếu request path trước khi tối ưu |

## 17. Các sai lầm khi chẩn đoán

- Kết luận deadlock chỉ vì thấy một thread `BLOCKED`.
- Kết luận thread đang dùng CPU chỉ vì state là `RUNNABLE`.
- Chỉ lấy một thread dump rồi suy ra trạng thái kéo dài.
- Không xác định lock owner.
- Nhầm `ReentrantLock` park với monitor `BLOCKED`.
- Chỉ nhìn thread dump mà bỏ qua executor queue và future dependency.
- Tăng thread pool size mà không kiểm tra task dependency.
- Giữ lock khi gọi network, database hoặc callback không kiểm soát.
- Sửa một lock ordering nhưng bỏ sót code path khác.
- Dùng timeout rồi retry liên tục, tạo livelock.
- Bật JFR event dày mà không cân nhắc overhead và event threshold.
- Chỉ xác minh hết timeout mà không kiểm tra data invariant.

## 18. Checklist trước và sau khi sửa

### Trước khi sửa

- [ ] Xác định process, JDK và workload.
- [ ] Ghi lại thời điểm triệu chứng và request/task bị ảnh hưởng.
- [ ] Lấy ít nhất hai thread dump có timestamp.
- [ ] Xác định thread state, stack và lock owner.
- [ ] Kiểm tra ownable synchronizers nếu dùng explicit locks.
- [ ] Kiểm tra executor active count, queue depth và task dependency.
- [ ] Thu JFR nếu cần duration, stack và timeline.
- [ ] Vẽ wait-for graph nếu nghi deadlock.
- [ ] Phân biệt contention, deadlock, starvation và I/O wait.

### Sau khi sửa

- [ ] Chạy lại cùng workload và concurrency.
- [ ] Xác nhận không còn deadlock cycle.
- [ ] Xác nhận lock hold/wait duration giảm.
- [ ] Xác nhận worker pool có thể chạy task con.
- [ ] Kiểm tra timeout, interruption và cancellation behavior.
- [ ] Kiểm tra data invariants và race conditions.
- [ ] So sánh throughput, p95/p99 và error rate.
- [ ] Kiểm tra queue không tăng không giới hạn.
- [ ] Lưu thread dump/JFR và ghi rõ cấu hình thử nghiệm.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| BLOCKED và WAITING giống nhau | BLOCKED thường chờ intrinsic monitor; WAITING chờ một điều kiện/sự kiện |
| Mọi thread WAITING đều có vấn đề | Worker idle hoặc thread chờ queue có thể bình thường |
| Nhiều thread chờ một khóa là deadlock | Có thể chỉ là contention nếu owner vẫn tiến triển |
| Deadlock luôn làm CPU cao | Thread deadlocked thường không tiêu thụ CPU đáng kể |
| Thread dump không có deadlock summary nghĩa là không deadlock | Có thể là logical/resource deadlock mà detector không nhận diện |
| ReentrantLock chờ luôn hiện BLOCKED | Thường có thể hiện WAITING/park qua AQS |
| Future.get là monitor deadlock | Nó có thể gây task dependency hoặc pool starvation |
| Tăng worker luôn sửa starvation | Parent task có thể tiếp tục chiếm hết pool dù pool lớn hơn |
| tryLock timeout loại bỏ mọi deadlock | Retry thiếu backoff có thể tạo livelock; vẫn cần thiết kế lock ordering |
| Thread dump đo chính xác CPU time | Cần OS metrics/JFR profiler để đo CPU |
| Một dump đủ để biết thread bị kẹt | Nhiều snapshot giúp xác định trạng thái có tiến triển hay không |
| Gỡ synchronized sẽ làm ứng dụng nhanh hơn | Có thể tạo race condition và làm hỏng invariant |

## Ghi nhớ

Lock contention là nhiều thread tranh một khóa; deadlock là chu trình phụ thuộc khiến các thread không thể tiến triển; task blocking và thread-pool starvation có thể xảy ra mà không cần monitor deadlock. Hãy đọc thread state cùng stack trace, lock owner và executor queue. `BLOCKED` thường gợi ý intrinsic monitor; `WAITING`/park có thể đến từ future, explicit lock hoặc condition; `RUNNABLE` không tự chứng minh CPU-bound.

Tái hiện có kiểm soát giúp hiểu dấu hiệu: dùng một monitor giữ lâu để thấy contention, hai monitor khóa ngược thứ tự để tạo deadlock, và bounded executor có parent chờ child để thấy pool starvation. Thu nhiều thread dump, dùng `jstack -l`/`jcmd Thread.print -l`, JFR và JMC để ghép event với thời điểm lỗi. Sửa bằng lock ordering, critical section ngắn, timeout/backoff hợp lý, composition bất đồng bộ và backpressure. Sau khi sửa, chạy lại cùng workload, kiểm tra cả tiến triển thread, latency/throughput và tính đúng đắn dữ liệu.
