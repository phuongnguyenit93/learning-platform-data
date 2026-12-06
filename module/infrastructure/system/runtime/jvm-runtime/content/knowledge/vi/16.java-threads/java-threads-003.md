# Phân biệt trạng thái luồng Java với trạng thái lập lịch của hệ điều hành

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Liệt kê và giải thích sáu trạng thái trong `Thread.State` của Java.
- Phân biệt `RUNNABLE`, `BLOCKED`, `WAITING` và `TIMED_WAITING` theo ngữ nghĩa JVM.
- Giải thích vì sao trạng thái Java không phải bản sao trực tiếp của trạng thái scheduler trong hệ điều hành.
- Phân biệt thread đang chạy trên CPU, thread sẵn sàng chạy và thread đang chờ tài nguyên ở góc nhìn OS.
- Đọc thread dump để nhận biết monitor contention, park, sleep, I/O và worker thread đang idle.
- Kết hợp Java thread dump với công cụ hệ điều hành và Java Flight Recorder để điều tra vấn đề concurrency.
- Hiểu sự khác biệt giữa platform thread và virtual thread khi đối chiếu trạng thái Java với native carrier thread.

## 1. Hai hệ thống trạng thái cho hai mục đích khác nhau

Khi quan sát một ứng dụng Java, ta thường thấy những trạng thái như `RUNNABLE`, `BLOCKED` hoặc `WAITING`. Khi quan sát tiến trình ở hệ điều hành, ta lại thấy các trạng thái như running, ready, sleeping hoặc uninterruptible sleep. Hai nhóm tên này mô tả những lớp thông tin khác nhau.

**Java thread state** là trạng thái vòng đời và đồng bộ hóa được Java API công bố qua `Thread.State`. Nó cho biết thread đang ở giai đoạn nào theo mô hình thực thi Java: chưa start, có thể thực thi, chờ monitor, chờ một điều kiện, chờ có timeout hoặc đã kết thúc.

**OS scheduling state** là trạng thái của native thread hoặc kernel task theo scheduler và hệ điều hành. Nó cho biết thread đang được chạy trên CPU, sẵn sàng được chọn chạy, đang chờ một sự kiện kernel, bị dừng hoặc ở trạng thái hệ điều hành khác.

Không có phép ánh xạ một-một giữa hai nhóm. Ví dụ, Java thread ở trạng thái `RUNNABLE` có thể đang thực sự chạy trên CPU, đang nằm trong hàng đợi ready của scheduler hoặc đang ở native call chờ I/O. Tương tự, trạng thái OS `sleeping` không đủ để kết luận Java thread phải là `WAITING`; thread có thể đang chờ trong native code mà Java API vẫn báo `RUNNABLE`.

```mermaid
flowchart TB
    J[Java Thread.State] --> J1[NEW]
    J --> J2[RUNNABLE]
    J --> J3[BLOCKED]
    J --> J4[WAITING]
    J --> J5[TIMED_WAITING]
    J --> J6[TERMINATED]
    O[OS scheduler state] --> O1[Running on CPU]
    O --> O2[Ready / runnable]
    O --> O3[Waiting / sleeping]
    O --> O4[Stopped / terminated]
    J2 -. co the tuong ung .-> O1
    J2 -. co the tuong ung .-> O2
    J2 -. native call co the cho .-> O3
    J3 -. dang cho monitor .-> O3
    J4 -. dang park/wait .-> O3
    J5 -. dang cho co timeout .-> O3
```

Sơ đồ chỉ biểu diễn những trường hợp thường gặp, không phải bảng quy đổi cố định. Java state được định nghĩa bởi Java API; OS state do hệ điều hành quyết định.

## 2. Sáu trạng thái trong `Thread.State`

Java định nghĩa sáu giá trị trong enum `java.lang.Thread.State`:

| Java state | Ý nghĩa theo Java API | Ví dụ thường gặp |
|---|---|---|
| `NEW` | Thread đã được tạo nhưng chưa bắt đầu | Đã gọi `new Thread(...)`, chưa gọi `start()` |
| `RUNNABLE` | Thread đang thực thi trong JVM hoặc có thể được OS scheduler cho chạy | Đang chạy Java code, sẵn sàng chạy hoặc thực hiện native call |
| `BLOCKED` | Thread đang chờ lấy intrinsic monitor để vào hoặc vào lại `synchronized` | Chờ khóa object đang được thread khác giữ |
| `WAITING` | Thread đang chờ vô thời hạn một thread khác thực hiện hành động cụ thể | `Object.wait()`, `Thread.join()`, `LockSupport.park()` không timeout |
| `TIMED_WAITING` | Thread đang chờ trong một khoảng thời gian giới hạn | `Thread.sleep()`, `wait(timeout)`, `join(timeout)`, `parkNanos()` |
| `TERMINATED` | Thread đã hoàn tất thực thi | `run()` kết thúc hoặc thoát do exception không được xử lý |

Java không định nghĩa enum riêng cho `READY` và `RUNNING`. Cả hai tình huống ở góc nhìn scheduler đều có thể được quan sát thành `RUNNABLE` từ Java.

### 2.1. `NEW`

Một thread mới tạo ở trạng thái `NEW`:

```java
Thread worker = new Thread(() -> doWork(), "worker");
System.out.println(worker.getState()); // NEW
```

Tạo object `Thread` chưa tạo ra một luồng thực thi đang chạy. Khi gọi `start()`, JVM và hệ điều hành thiết lập thực thi cho thread; thread chuyển sang trạng thái có thể chạy. Không gọi `run()` trực tiếp nếu mục tiêu là khởi chạy thread mới: gọi `run()` như method thông thường sẽ thực thi trên thread hiện tại.

### 2.2. `RUNNABLE`

`RUNNABLE` bao gồm cả trường hợp thread đang chạy và trường hợp thread đã sẵn sàng nhưng đang chờ scheduler cấp CPU. Java API không phân biệt hai tình huống đó.

Ví dụ:

```java
while (!Thread.currentThread().isInterrupted()) {
    processNextItem();
}
```

Khi thread đang thực thi vòng lặp này, nó thường ở `RUNNABLE`. Nếu thread bị OS preempt và đưa về ready queue, `Thread.getState()` vẫn có thể trả về `RUNNABLE`.

Một thread gọi native method hoặc thực hiện I/O qua một số đường native cũng có thể được Java quan sát là `RUNNABLE` dù native thread đang chờ bên trong kernel. Vì vậy, `RUNNABLE` không đồng nghĩa CPU đang ở mức cao.

### 2.3. `BLOCKED`

`BLOCKED` có nghĩa thread đang chờ lấy một intrinsic monitor để vào hoặc vào lại một vùng `synchronized`.

```java
final class SharedCounter {
    private final Object lock = new Object();
    private int value;

    void increment() {
        synchronized (lock) {
            value++;
        }
    }
}
```

Nếu thread A đang giữ monitor `lock`, thread B gọi `increment()` và cần cùng monitor, B có thể chuyển sang `BLOCKED` cho đến khi monitor được giải phóng và B giành được quyền vào.

`BLOCKED` trong `Thread.State` có nghĩa rất cụ thể: chờ intrinsic monitor. Nó không phải tên chung cho mọi tình huống bị chặn. Một thread chờ socket, file I/O, semaphore hoặc `ReentrantLock` có thể được biểu diễn bằng trạng thái Java khác, thường là `RUNNABLE` hoặc `WAITING`, tùy API và implementation.

### 2.4. `WAITING`

`WAITING` biểu thị thread đang chờ một hành động từ thread khác mà không đặt timeout ở lời gọi chờ.

Các thao tác thường dẫn đến trạng thái này:

- `Object.wait()` không timeout.
- `Thread.join()` không timeout.
- `LockSupport.park()` không đặt thời hạn.
- Một số cấu trúc concurrency gọi park bên trong, ví dụ `CountDownLatch.await()` hoặc `Future.get()` không timeout.

Ví dụ:

```java
final Object signal = new Object();

void awaitSignal() throws InterruptedException {
    synchronized (signal) {
        signal.wait();
    }
}
```

Khi gọi `wait()`, thread phải đang sở hữu monitor của object. `wait()` giải phóng monitor đó và đưa thread vào trạng thái chờ. Khi được `notify()`, `notifyAll()` hoặc bị interrupt, thread chưa lập tức chạy tiếp; nó phải lấy lại monitor trước khi thoát khỏi `wait()`.

### 2.5. `TIMED_WAITING`

`TIMED_WAITING` giống `WAITING` nhưng thao tác chờ có giới hạn thời gian:

```java
Thread.sleep(500);
```

Các ví dụ khác gồm `Object.wait(timeout)`, `Thread.join(timeout)` và `LockSupport.parkNanos()`.

Timeout chỉ giới hạn thời gian chờ theo semantics của API. Nó không bảo đảm thread được scheduler chạy đúng tại thời điểm timeout vừa hết. Sau khi hết thời hạn, thread có thể phải chờ CPU hoặc monitor trước khi tiếp tục.

### 2.6. `TERMINATED`

Thread ở `TERMINATED` khi luồng thực thi đã kết thúc. Nó không thể được start lại:

```java
Thread worker = new Thread(() -> System.out.println("done"));
worker.start();
worker.join();

System.out.println(worker.getState()); // TERMINATED
```

Nếu gọi `start()` lần thứ hai trên cùng object `Thread`, Java ném `IllegalThreadStateException`. Muốn thực hiện công việc mới, tạo object Thread mới hoặc submit task mới vào executor.

## 3. Các trạng thái Java không mô tả đầy đủ scheduler

### 3.1. OS thường phân biệt running và ready

Scheduler của hệ điều hành cần quyết định native thread nào được cấp CPU. Hai trạng thái cơ bản thường gặp là:

- **Running:** thread đang thực thi trên một logical CPU.
- **Ready/runnable:** thread có thể chạy nhưng đang chờ CPU hoặc đang bị scheduler preempt.

Java gộp cả hai vào `RUNNABLE`. Vì thế, một snapshot `Thread.State.RUNNABLE` không trả lời câu hỏi thread có đang tiêu thụ CPU tại đúng thời điểm chụp hay không.

Để biết thread có dùng CPU, hãy xem CPU time, execution samples hoặc số liệu scheduler của OS. `ThreadMXBean` có thể cung cấp CPU time cho một số JVM khi tính năng được hỗ trợ và bật; JFR hoặc profiler có thể giúp gắn CPU activity với stack trace.

### 3.2. OS waiting không đồng nghĩa Java `WAITING`

Hệ điều hành có thể đưa native thread vào trạng thái chờ vì timer, I/O, page fault, futex, condition variable hoặc kernel resource. Java state phản ánh cách thread đang được JVM/API quản lý, không nhất thiết phản ánh chính xác lý do kernel đang chờ.

Ví dụ, một Java thread đang gọi native method đọc file. Nếu native call block trong system call, OS có thể báo thread đang sleeping hoặc waiting. Tuy nhiên, Java thread dump có thể vẫn hiển thị thread là `RUNNABLE` tại `Native Method`.

### 3.3. OS state là chi tiết phụ thuộc nền tảng

Tên và mã trạng thái khác nhau giữa Linux, Windows, macOS và các hệ điều hành khác. Không nên đưa ra một bảng ánh xạ cố định từ Java state sang một chữ cái hoặc mã kernel.

Trên Linux, `ps` thường hiển thị các trạng thái như:

| Mã `STAT` thường gặp | Ý nghĩa khái quát |
|---|---|
| `R` | Running hoặc runnable |
| `S` | Interruptible sleep |
| `D` | Uninterruptible sleep, thường chờ kernel I/O/resource |
| `T` | Stopped hoặc traced |
| `Z` | Zombie process/task theo ngữ cảnh tiến trình |

Đây là trạng thái kernel/tiến trình, không phải các giá trị của `Thread.State`. `ps` có thể thêm ký tự phụ như `<`, `N`, `L`, `s` hoặc `+`; ý nghĩa phụ thuộc công cụ và hệ thống.

Trên Windows, scheduler có các trạng thái native như Ready, Running, Waiting, Standby, Transition và những trạng thái vòng đời khác. Các công cụ như Process Explorer, Windows Performance Recorder/Analyzer hoặc debugger có thể hiển thị trạng thái và wait reason. Những trạng thái này không trùng tên và không có ánh xạ một-một với `Thread.State`.

## 4. Phân biệt `BLOCKED`, `WAITING` và `TIMED_WAITING` qua cơ chế đồng bộ

Đây là ba trạng thái thường bị nhầm khi đọc thread dump.

| Tình huống | Java state thường thấy | Monitor có được nhả không? |
|---|---|---|
| Chờ vào `synchronized` vì thread khác đang giữ monitor | `BLOCKED` | Chưa sở hữu monitor nên không có monitor để nhả |
| Gọi `Object.wait()` không timeout | `WAITING` | Có, `wait()` nhả monitor của object |
| Gọi `Object.wait(timeout)` | `TIMED_WAITING` | Có, monitor được nhả trong thời gian chờ |
| Gọi `Thread.sleep()` | `TIMED_WAITING` | Không nhả monitor đang giữ |
| Gọi `Thread.join()` không timeout | `WAITING` | Không tự động nhả monitor ứng dụng khác mà thread đang giữ |
| Gọi `LockSupport.park()` | Thường `WAITING` | Không tự động nhả monitor |
| Gọi `LockSupport.parkNanos()` | Thường `TIMED_WAITING` | Không tự động nhả monitor |

### 4.1. `wait()` và `notify()`

`wait()` phải được gọi khi thread đang giữ monitor tương ứng. Khi gọi, thread nhả monitor và chờ. Thread khác có thể lấy monitor, thay đổi trạng thái dùng chung rồi gọi `notify()` hoặc `notifyAll()`.

`notify()` không chuyển quyền sở hữu monitor ngay cho thread được đánh thức. Thread đang chờ chỉ có thể tiếp tục sau khi nó giành lại monitor. Trong khoảng đó, nó có thể chuyển từ `WAITING` sang `BLOCKED` nếu một thread khác vẫn đang giữ monitor.

Mẫu sử dụng đúng thường kiểm tra điều kiện trong vòng lặp:

```java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    Item item = queue.remove();
}
```

Vòng lặp cần thiết vì có thể xảy ra spurious wakeup và vì điều kiện có thể đã thay đổi trước khi thread lấy lại monitor.

### 4.2. `sleep()` không nhả monitor

```java
synchronized (lock) {
    Thread.sleep(1_000);
    updateState();
}
```

Trong thời gian ngủ, thread vẫn giữ monitor `lock`. Thread khác cần cùng monitor có thể bị `BLOCKED` suốt thời gian đó. Nếu mục tiêu là chờ một điều kiện phối hợp giữa các thread, hãy dùng wait/condition hoặc primitive concurrency thích hợp thay vì sleep trong vùng khóa.

### 4.3. `LockSupport.park()` và các synchronizer

`LockSupport.park()` tạm dừng thread cho đến khi có permit, interrupt hoặc một số tình huống đánh thức khác. Các cấu trúc như `AbstractQueuedSynchronizer`, `ReentrantLock`, semaphore và latch thường dùng park/unpark bên dưới.

Vì vậy, thread chờ `ReentrantLock` có thể hiện là `WAITING` hoặc `TIMED_WAITING`, không phải `BLOCKED`. `BLOCKED` được dành cho việc chờ intrinsic monitor của `synchronized`.

`park()` có thể trở về sớm; code dùng nó phải kiểm tra điều kiện trong vòng lặp và xử lý interrupt/permit đúng semantics. Không nên dùng `Thread.getState()` để thay thế giao thức đồng bộ.

## 5. Trạng thái Java thay đổi theo thời gian

`Thread.getState()` trả về một snapshot tại thời điểm gọi. Ngay sau khi đọc, thread có thể đã chuyển sang trạng thái khác. Một thread có thể nhanh chóng chuyển qua `RUNNABLE`, `BLOCKED` và `RUNNABLE` trong khoảng thời gian ngắn.

Ví dụ:

```java
Object lock = new Object();
Thread worker = new Thread(() -> {
    synchronized (lock) {
        // Thuc hien cong viec trong vung synchronized.
    }
});

worker.start();
System.out.println(worker.getState());
```

Kết quả không cố định. Sau khi `start()` trả về, worker không còn ở `NEW`, nhưng tại thời điểm `getState()` chạy, nó có thể đã `RUNNABLE`, `BLOCKED` hoặc thậm chí `TERMINATED` nếu công việc kết thúc rất nhanh. Không nên viết test yêu cầu một trạng thái xuất hiện đúng vào một thời điểm không được đồng bộ hóa.

### 5.1. Không dùng polling state để phối hợp

Đoạn code sau là thiết kế không đáng tin cậy:

```java
while (worker.getState() != Thread.State.TERMINATED) {
    // Busy wait
}
```

Nó có thể tiêu thụ CPU, có race giữa lần kiểm tra và lần chuyển trạng thái, và không cung cấp semantics phối hợp tốt. Dùng `join()` để đợi thread kết thúc:

```java
worker.join();
```

Để phối hợp điều kiện, dùng `CountDownLatch`, `Semaphore`, `BlockingQueue`, `CompletableFuture`, `Condition` hoặc primitive phù hợp.

### 5.2. Trạng thái không phải thước đo CPU

Không thể kết luận thread đang gây CPU cao chỉ vì `RUNNABLE`, cũng không thể kết luận ứng dụng ổn định chỉ vì nhiều thread `WAITING`. Một pool có nhiều worker `WAITING` tại `getTask()` có thể đang idle bình thường; một thread `RUNNABLE` trong vòng lặp vô hạn có thể chiếm CPU liên tục.

Hãy kết hợp Java state với CPU time, stack trace, OS scheduling data và thời gian quan sát.

## 6. Platform thread và virtual thread

### 6.1. Platform thread

Platform thread thường được ánh xạ tương đối trực tiếp với một native OS thread. JVM duy trì Java thread state và OS scheduler quản lý trạng thái native thread tương ứng.

Khi platform thread ở `RUNNABLE`, native thread có thể đang chạy hoặc ready. Khi Java thread chờ monitor/park, OS thread thường chờ trên cơ chế đồng bộ hoặc runtime tương ứng. Tuy nhiên, không nên giả định mọi state có cùng một OS wait primitive trên mọi nền tảng.

### 6.2. Virtual thread

Virtual thread là thread Java nhẹ được JVM lập lịch trên một nhóm platform thread gọi là carrier thread. Nhiều virtual thread có thể luân phiên chạy trên cùng một carrier.

Java `Thread.State` vẫn là abstraction để quan sát virtual thread. Nhưng trạng thái của virtual thread không phải trạng thái scheduler của carrier:

- Virtual thread có thể ở `WAITING` vì đang park và được unmount khỏi carrier.
- Carrier thread sau đó có thể chạy một virtual thread khác.
- Carrier có thể đang `RUNNABLE` trong khi virtual thread trước đó vẫn đang chờ.
- Native method hoặc thao tác pinning có thể giữ virtual thread gắn với carrier trong thời gian thực thi native code.

Vì vậy, không thể lấy state của carrier để kết luận virtual thread đang làm gì. Cần quan sát đúng loại thread và dùng công cụ hỗ trợ virtual thread của JDK hiện tại.

### 6.3. Thread dump với virtual thread

Các JDK hiện đại có thể hiển thị virtual thread trong thread dump theo định dạng riêng, và `jcmd` có các lệnh hỗ trợ dump virtual thread tùy phiên bản. Ví dụ, một số bản JDK hỗ trợ:

```bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

Hoặc dùng `jcmd <pid> Thread.dump_to_file` theo cú pháp được `jcmd <pid> help` của runtime đó công bố. Khả năng hiển thị, số lượng thread và định dạng thay đổi theo JDK. Luôn kiểm tra `jcmd <pid> help` và tài liệu của đúng phiên bản trước khi dùng trong production.

## 7. Đọc thread dump: Java state và stack trace

Thread dump là snapshot hữu ích để xem thread Java đang ở đâu, chờ điều gì và giữ khóa nào. Nó không phải bản đồ đầy đủ của trạng thái kernel scheduler.

### 7.1. Lấy thread dump

Trên HotSpot, có thể dùng:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Tùy JDK, công cụ và quyền attach, output có thể khác nhau. `-l` yêu cầu thêm thông tin về ownable synchronizers/locks khi được hỗ trợ.

### 7.2. Ví dụ `BLOCKED`

```text
"request-worker-12" BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.acme.Cache.refresh(Cache.java:42)
    - waiting to lock <0x00000007aabbccdd>

"request-worker-03" RUNNABLE
   java.lang.Thread.State: RUNNABLE
    at com.acme.Cache.rebuild(Cache.java:88)
    - locked <0x00000007aabbccdd>
```

Đọc ví dụ:

- `request-worker-12` đang chờ intrinsic monitor có identity hiển thị trong dump.
- `request-worker-03` đang giữ cùng monitor khi thực thi `rebuild()`.
- Đây là bằng chứng về contention tại monitor đó, chưa đủ để kết luận deadlock.

Nếu thread giữ khóa thực hiện I/O hoặc xử lý quá lâu trong synchronized block, nhiều request có thể bị chặn. Hãy kiểm tra stack của thread giữ khóa và các dump tiếp theo.

### 7.3. Ví dụ `WAITING (parking)`

```text
"pool-1-thread-1" WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
    at java.util.concurrent.LinkedBlockingQueue.take(LinkedBlockingQueue.java:...)
    at java.util.concurrent.ThreadPoolExecutor.getTask(ThreadPoolExecutor.java:...)
```

Đây có thể là worker thread đang idle và chờ task mới trong queue. `WAITING` không tự động là lỗi. Cần xem queue, số task, thread pool và workload để biết đây là trạng thái bình thường hay một nhóm worker bị chờ không đúng kỳ vọng.

### 7.4. Ví dụ `TIMED_WAITING (sleeping)`

```text
"retry-scheduler" TIMED_WAITING (sleeping)
    at java.lang.Thread.sleep(Native Method)
    at com.acme.RetryLoop.pause(RetryLoop.java:25)
```

Thread đang ngủ theo timeout. Nếu đây là retry/backoff có chủ đích, trạng thái có thể bình thường. Nếu nhiều thread cùng sleep lâu trong khi request bị treo, hãy kiểm tra retry policy và timeout.

### 7.5. `RUNNABLE` không luôn có nghĩa đang dùng CPU

Ví dụ:

```text
"socket-reader" RUNNABLE
    at java.net.SocketInputStream.socketRead0(Native Method)
```

Thread dump có thể báo `RUNNABLE` vì thread đang ở native method. OS thread thực tế có thể đang chờ dữ liệu socket. Muốn biết có CPU burn hay không, cần xem CPU time, OS thread state/wait channel và JFR/profiler.

### 7.6. Thread dump là snapshot, cần so sánh theo thời gian

Một thread `BLOCKED` trong một dump có thể chỉ đang chờ khóa ngắn. Một thread `WAITING` có thể là worker idle hợp lệ. Để nhận diện vấn đề kéo dài:

- Lấy nhiều dump cách nhau một khoảng thời gian.
- So sánh thread name, native ID, state và stack trace.
- Xem khóa đang chờ có cùng object/owner không.
- Xác định thread có tiến triển hoặc thay đổi stack không.
- Đối chiếu với throughput, latency và CPU.

Nếu JVM báo `Found one Java-level deadlock`, hãy đọc chu trình khóa và thread liên quan. Tuy nhiên, không phải mọi deadlock ở native library hoặc hệ điều hành đều được JVM phát hiện như Java-level deadlock.

## 8. Đối chiếu Java thread với native OS thread

### 8.1. Native thread ID trong HotSpot dump

Thread dump HotSpot thường hiển thị `nid` (native thread ID) bên cạnh tên Java thread. Giá trị thường được hiển thị ở dạng hexadecimal. Có thể dùng ID này để tìm thread tương ứng trong công cụ OS nếu công cụ và nền tảng cung cấp mapping phù hợp.

Trên Linux, `ps -L` hiển thị TID ở dạng thập phân. Có thể chuyển đổi giữa decimal và hexadecimal để đối chiếu với `nid` trong thread dump. Cần xác nhận đúng PID và đúng thời điểm vì thread có thể đã kết thúc hoặc ID được tái sử dụng sau đó.

### 8.2. Quan sát thread trên Linux

Một số lệnh hữu ích:

```bash
ps -L -p <pid> -o pid,tid,stat,psr,pcpu,wchan:32,comm
```

Lệnh này hiển thị process ID, thread ID, trạng thái kernel, CPU được chạy gần đây, CPU usage, wait channel và tên thread.

```bash
top -H -p <pid>
```

`top -H` hiển thị từng thread, hữu ích để tìm native thread dùng CPU cao.

Đọc `STAT` và `WCHAN` cùng với `nid` giúp xác định native thread đang runnable, sleeping hoặc chờ kernel function nào. `WCHAN` có thể không có thông tin tùy kernel/quyền cấu hình.

### 8.3. Quan sát thread trên Windows

Trên Windows, có thể dùng:

- **Process Explorer** để xem thread list, thread ID, CPU và stack khi symbol phù hợp.
- **Windows Performance Recorder/Analyzer (WPR/WPA)** để thu và phân tích ETW scheduling events, thời gian Ready/Running/Waiting và CPU scheduling.
- **WinDbg** để kiểm tra thread, native stack và wait reason khi có dump phù hợp.
- **PerfView** để phân tích CPU sampling và một số dữ liệu ETW.

`Get-Process` có thể cung cấp số lượng thread và một số thuộc tính tiến trình, nhưng không thay thế công cụ scheduler trace nếu cần biết chính xác thread đang Ready, Running hay Waiting.

### 8.4. Không suy luận state chỉ từ tên thread

Tên `pool-1-thread-4`, `http-nio-*` hoặc `ForkJoinPool-*` gợi ý framework nhưng không xác định thread đang chạy hay chờ. Hãy đọc state, stack trace, lock information và số liệu OS thực tế.

## 9. Dùng Java Flight Recorder để hiểu thời gian chờ và CPU

JFR ghi nhận các sự kiện runtime theo thời gian, giúp bổ sung thông tin mà một thread dump snapshot không có.

Các event thường hữu ích tùy JDK và recording settings:

| JFR event | Điều tra |
|---|---|
| `jdk.ExecutionSample` | Stack của thread tại các thời điểm sampling, hữu ích cho CPU profiling |
| `jdk.ThreadCPULoad` | CPU load của thread theo thời gian khi event được hỗ trợ/bật |
| `jdk.JavaMonitorEnter` | Contention khi thread cố lấy intrinsic monitor |
| `jdk.JavaMonitorWait` | Hoạt động chờ trên monitor qua `Object.wait()` |
| `jdk.ThreadPark` | Thread park/unpark và các synchronizer dựa trên `LockSupport` |
| `jdk.ThreadSleep` | Thời gian ngủ do `Thread.sleep()` |
| `jdk.NativeMethodSample` | Một số native stack sample khi recording hỗ trợ |

Tên event và trường dữ liệu có thể thay đổi theo phiên bản JDK; kiểm tra recording và metadata event thực tế.

Bắt đầu recording ngắn trên tiến trình đang chạy:

```bash
jcmd <pid> JFR.start name=thread-state settings=profile duration=60s filename=thread-state.jfr
```

Sau đó xem tổng quan:

```bash
jfr summary thread-state.jfr
```

Mở file trong Java Mission Control để lọc theo thread, event và stack trace. JFR giúp trả lời thread đã dành bao nhiêu thời gian trong monitor contention, park, sleep hoặc CPU sample trong khoảng ghi.

JFR không biến Java state thành OS scheduler state. Nếu cần Ready/Running/Waiting ở kernel, dùng ETW/WPA trên Windows hoặc công cụ scheduler của Linux; đối chiếu thời gian với JFR bằng native thread ID và timestamp.

## 10. Một quy trình điều tra khi ứng dụng chậm hoặc treo

Giả sử service có latency tăng, một số request không hoàn tất và CPU tổng thể không cao. Có thể làm theo các bước:

1. **Ghi nhận triệu chứng:** thời điểm bắt đầu, request bị ảnh hưởng, throughput, latency p95/p99, CPU và số thread.
2. **Lấy thread dump:** dùng `jcmd <pid> Thread.print -l`; tìm nhóm `BLOCKED`, `WAITING`, `TIMED_WAITING` và các stack `RUNNABLE` đáng chú ý.
3. **Xác định semantics chờ:** `BLOCKED` có monitor owner nào? `WAITING` đang park, wait hay join? `TIMED_WAITING` đang sleep hay chờ timeout? `RUNNABLE` có đang ở native I/O không?
4. **Lấy dump tiếp theo:** xem state và stack có thay đổi không; xác nhận chờ kéo dài hay chỉ là snapshot tình cờ.
5. **Đối chiếu OS thread:** dùng `nid` để tìm native TID; xem CPU, kernel state, wait channel hoặc ETW scheduling timeline.
6. **Ghi JFR:** kiểm tra execution sample, monitor enter, monitor wait, thread park, sleep và thread CPU load.
7. **Dựng nguyên nhân:** phân biệt CPU saturation, monitor contention, worker idle, I/O wait, deadlock hoặc thiếu task signal.
8. **Sửa theo nguyên nhân:** rút ngắn critical section, tránh I/O trong synchronized, sửa pool/queue, đặt timeout hoặc điều chỉnh backpressure.
9. **Đo lại:** xác nhận latency, throughput, CPU và thời gian chờ đã cải thiện trong workload tương đương.

Không nên tăng số thread chỉ vì thấy nhiều thread `BLOCKED` hoặc `WAITING`. Nếu nguyên nhân là một monitor bị giữ lâu hoặc một dependency I/O bị treo, thêm thread có thể làm queue và contention tăng.

## 11. Các tình huống minh họa

| Quan sát | Diễn giải có thể | Cần xác minh |
|---|---|---|
| Nhiều thread `BLOCKED` trên cùng monitor | Contention ở synchronized block/method | Thread giữ monitor, thời gian giữ khóa, critical section |
| Nhiều worker `WAITING (parking)` trong `ThreadPoolExecutor.getTask()` | Pool đang idle, chờ task | Queue depth, incoming workload, pool configuration |
| Nhiều thread `TIMED_WAITING (sleeping)` | Retry/backoff, scheduler hoặc polling | Timeout, retry policy, lịch tác vụ |
| Một thread `RUNNABLE` có CPU time tăng liên tục | Vòng lặp nóng hoặc xử lý CPU-bound | JFR execution sample, OS thread CPU |
| Một thread `RUNNABLE` ở native socket read | Có thể đang chờ I/O trong native code | OS wait channel, socket state, I/O timeout |
| Thread `WAITING` ở `Future.get()` | Đang chờ task khác hoàn thành | Task producer, executor starvation, dependency chain |
| Thread dump báo deadlock | Có chu trình khóa được JVM nhận diện | Lock owner, lock order, các thread trong chu trình |
| Virtual thread `WAITING`, carrier vẫn `RUNNABLE` | Virtual thread đã park/unmount và carrier chạy việc khác | Virtual thread dump, carrier activity, JFR |

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `RUNNABLE` nghĩa là thread đang chạy trên CPU | Nó bao gồm cả running và ready; một số native wait vẫn hiện `RUNNABLE` |
| Java có trạng thái `READY` và `RUNNING` riêng | `Thread.State` gộp chúng vào `RUNNABLE` |
| `BLOCKED` là mọi kiểu chờ tài nguyên | `BLOCKED` cụ thể là chờ intrinsic monitor |
| Chờ `ReentrantLock` luôn là `BLOCKED` | Thường park và được biểu diễn `WAITING` hoặc `TIMED_WAITING` |
| `wait()` và `sleep()` đều nhả monitor | `wait()` nhả monitor của object; `sleep()` không nhả monitor |
| `notify()` trao monitor ngay cho waiter | Waiter phải cạnh tranh và lấy lại monitor trước khi tiếp tục |
| `WAITING` luôn là deadlock | Có thể là worker idle hoặc chờ điều kiện bình thường |
| OS sleeping tương đương Java `WAITING` | OS state và Java state mô tả hai lớp khác nhau |
| Thread dump cho biết chính xác scheduler state | Thread dump chủ yếu cho biết Java state/stack; cần OS trace để xem scheduling |
| State đọc bằng `getState()` ổn định cho đến lần đọc sau | Nó chỉ là snapshot và có thể đổi ngay lập tức |
| Carrier state chính là virtual thread state | Một carrier có thể chạy nhiều virtual thread theo thời gian |

## 13. Tự kiểm tra sau bài học

1. Vì sao Java gộp OS `Ready` và `Running` vào `Thread.State.RUNNABLE`?
2. Một thread đang chờ lấy monitor của `synchronized` khác gì thread gọi `Object.wait()`?
3. Vì sao `Thread.sleep()` không giải phóng monitor mà thread đang giữ?
4. Một thread ở `RUNNABLE` trong `SocketInputStream.socketRead0()` có chắc đang tiêu thụ CPU không? Cần thêm dữ liệu gì?
5. Một worker `WAITING (parking)` trong `ThreadPoolExecutor.getTask()` có thể là trạng thái bình thường trong tình huống nào?
6. Vì sao thread được `notify()` vẫn có thể phải chuyển sang `BLOCKED` trước khi tiếp tục?
7. `Thread.getState()` có phù hợp để làm cơ chế phối hợp giữa hai thread không? Vì sao?
8. Trên Linux, cần đối chiếu thông tin nào giữa `nid` trong thread dump và TID từ `ps -L`?
9. JFR event nào hữu ích để tìm monitor contention, park và CPU activity?
10. Vì sao trạng thái virtual thread không thể được suy ra trực tiếp từ trạng thái carrier thread?

## Ghi nhớ

`Thread.State` mô tả trạng thái thread theo mô hình Java: `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING` và `TERMINATED`. Trạng thái scheduler của hệ điều hành mô tả native thread đang chạy, sẵn sàng chạy hoặc chờ kernel; hai mô hình không ánh xạ một-một. `RUNNABLE` không chứng minh thread đang dùng CPU, còn `BLOCKED` chỉ nói về việc chờ intrinsic monitor. Hãy đọc state cùng stack trace, lock owner và thời gian quan sát; dùng thread dump để hiểu Java call stack, JFR để xem hoạt động theo thời gian và công cụ OS như `ps -L`, `top -H`, ETW/WPA hoặc Process Explorer để xác định trạng thái scheduler thực tế. Với virtual thread, luôn phân biệt trạng thái của virtual thread với carrier platform thread đang thực thi nó.
