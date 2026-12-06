# Đọc thread dump để nối trạng thái với mã ứng dụng

Thread dump là ảnh chụp các thread của một tiến trình JVM tại một thời điểm. Nó cho biết thread đang ở trạng thái Java nào, stack trace đang đi qua những phương thức nào, thread đang giữ monitor nào và đang chờ lock hoặc thao tác gì. Giá trị lớn nhất của thread dump không nằm ở việc đếm bao nhiêu thread RUNNABLE hay WAITING, mà ở khả năng nối các dấu hiệu đó với mã ứng dụng, request và tài nguyên đang gây chờ.

Khi một request bị treo, một worker không xử lý thêm task hoặc latency tăng bất thường, thread dump giúp trả lời: thread đang thực thi ở đâu, đang chờ điều gì, ai đang giữ lock, và các thread khác có cùng bị mắc ở một điểm hay không. Để kết luận đúng, cần đọc cả header, Thread.State, stack trace, thông tin lock và nhiều snapshot theo thời gian. Một dump đơn lẻ chỉ là trạng thái tại một thời điểm; nó không chứng minh thread bị treo vĩnh viễn.

Bài học thuộc phần Luồng Java của module RUNTIME_JVM_RUNTIME. Nội dung hướng dẫn cách thu thập thread dump, đọc cấu trúc dump HotSpot, ánh xạ stack frame về mã nguồn và luồng xử lý ứng dụng, nhận diện lock contention/deadlock/thread pool starvation, rồi ghép dữ liệu với log, metrics và JFR để xác định nguyên nhân.

## Mục tiêu

Sau bài học, bạn có thể:

- Thu thập thread dump bằng jcmd, jstack và cơ chế gửi tín hiệu phù hợp.
- Đọc header, Java Thread.State, stack trace, monitor và ownable synchronizer.
- Nối stack frame về class, method, file và dòng mã nguồn.
- Phân biệt chờ monitor, park, I/O, queue, Future và công việc CPU-bound.
- Tìm lock owner, chuỗi phụ thuộc và dấu hiệu deadlock.
- Phát hiện thread pool starvation, worker bị block và request không tiến triển.
- So sánh nhiều dump để tìm thread hoặc stack không thay đổi.
- Kết hợp thread dump với request ID, application log, JFR và CPU metrics.
- Tránh các kết luận sai từ một trạng thái hoặc một dòng stack trace.

## 1. Thread dump trả lời câu hỏi gì?

Thread dump giúp quan sát hoạt động thread trong JVM tại thời điểm lấy mẫu. Tùy JVM và phiên bản, dump có thể chứa:

- Tên thread và thread ID.
- Trạng thái Java như RUNNABLE, BLOCKED, WAITING, TIMED_WAITING.
- Native thread ID (nid) trên HotSpot.
- Stack trace của từng thread.
- Monitor thread đang chờ hoặc đang giữ.
- Ownable synchronizer mà thread đang giữ hoặc chờ.
- Thông tin CPU time và elapsed time nếu runtime cung cấp.
- Báo cáo deadlock nếu JVM phát hiện được chu trình lock.

Thread dump không tự động cho biết ý nghĩa nghiệp vụ của một thread. Tên thread như http-worker-17 chỉ gợi ý vai trò; stack trace và log ứng dụng mới giúp nối thread đó với request hoặc task cụ thể.

### 1.1. Khi nào nên lấy thread dump?

Các tình huống thường cần thread dump:

- Request timeout hoặc latency tăng đột ngột.
- Thread pool có nhiều worker bận nhưng throughput thấp.
- Ứng dụng không phản hồi hoặc có vẻ bị treo.
- CPU cao và cần tìm thread đang tiêu thụ CPU.
- Nhiều thread BLOCKED hoặc WAITING kéo dài.
- Nghi ngờ deadlock, lock contention hoặc starvation.
- Shutdown bị kẹt vì một số thread không kết thúc.
- Virtual thread tăng nhiều hoặc carrier bị pin.

Không cần lấy dump chỉ vì thấy một thread WAITING. Thread pool worker chờ task mới hoặc scheduler chờ sự kiện có thể là trạng thái bình thường.

## 2. Thu thập thread dump trên HotSpot

Trước khi lấy dump, xác định đúng PID của tiến trình Java cần điều tra. Dùng JDK tương thích với tiến trình và tài khoản có quyền attach.

### 2.1. Dùng jcmd

Liệt kê tiến trình Java:

~~~bash
jcmd -l
~~~

Lấy thread dump cùng thông tin lock:

~~~bash
jcmd <pid> Thread.print -l
~~~

Tùy chọn -l yêu cầu hiển thị thêm thông tin về các lock/synchronizer mà JVM có thể cung cấp. Đây thường là lựa chọn tốt để điều tra monitor contention và deadlock.

### 2.2. Dùng jstack

~~~bash
jstack -l <pid>
~~~

jstack -l lấy thread dump và hiển thị thông tin lock bổ sung trên HotSpot. Tùy JDK, jstack có thể không hỗ trợ mọi kiểu thread hoặc mọi cấu trúc runtime mới bằng các lệnh chuyên biệt hơn.

### 2.3. Gửi tín hiệu trên Unix-like

Trên một số hệ thống Unix/Linux, có thể gửi SIGQUIT đến tiến trình Java:

~~~bash
kill -3 <pid>
~~~

HotSpot thường ghi thread dump vào standard error hoặc nơi log của tiến trình được cấu hình. SIGQUIT trong trường hợp này yêu cầu JVM in thông tin chẩn đoán; nó không giống SIGKILL.

Không dùng lệnh này nếu chưa biết stdout/stderr của service được chuyển đi đâu, vì dump có thể làm log tăng nhanh.

### 2.4. Kiểm tra lệnh được hỗ trợ

Các lệnh chẩn đoán thay đổi theo JDK và vendor. Có thể kiểm tra:

~~~bash
jcmd <pid> help
jcmd <pid> help Thread.print
~~~

Nếu attach thất bại, hãy kiểm tra user chạy service, quyền attach, container namespace, phiên bản công cụ và chính sách JVM. Không suy ra rằng tiến trình không có thread dump chỉ vì một lệnh không kết nối được.

## 3. Lấy nhiều snapshot để biết thread có tiến triển không

Một thread có thể tạm thời WAITING hoặc BLOCKED trong lúc chờ tài nguyên. Muốn biết nó có bị kẹt hay không, hãy lấy nhiều dump cách nhau một khoảng thời gian phù hợp với triệu chứng.

Ví dụ, trong lúc sự cố đang diễn ra:

~~~bash
jcmd <pid> Thread.print -l > thread-1.txt
~~~

Chờ một khoảng ngắn, sau đó lấy tiếp:

~~~bash
jcmd <pid> Thread.print -l > thread-2.txt
~~~

Và một snapshot nữa:

~~~bash
jcmd <pid> Thread.print -l > thread-3.txt
~~~

Khoảng cách lấy mẫu phụ thuộc ứng dụng. Với sự cố kéo dài nhiều phút, có thể lấy các dump cách nhau vài giây. Tránh lấy liên tục quá dày vì thao tác chẩn đoán cũng có chi phí và có thể tạo lượng log lớn.

### 3.1. So sánh điều gì?

Với mỗi thread quan trọng, so sánh:

- Trạng thái có thay đổi không?
- Stack top frame có thay đổi không?
- Thread có đi qua các phương thức khác nhau hay luôn dừng ở cùng một dòng?
- Monitor đang chờ có cùng owner không?
- Task/request liên quan có thay đổi không?
- CPU time có tăng không, nếu dump cung cấp?

Nếu thread giữ nguyên stack trong nhiều dump và không có tiến triển, đó là dấu hiệu đáng điều tra. Nhưng thread chờ một điều kiện bên ngoài có thể giữ nguyên stack hoàn toàn bình thường; cần kiểm tra điều kiện đánh thức và thời gian chờ dự kiến.

### 3.2. Không so sánh object monitor ID như định danh vĩnh viễn

Dump có thể hiển thị địa chỉ hoặc ID nội bộ của monitor/object. Các giá trị này hữu ích trong một snapshot để nối waiter với owner. Không nên mặc định chúng là định danh ổn định giữa các lần dump hoặc giữa các tiến trình khác nhau. Object có thể di chuyển trong heap và địa chỉ có thể thay đổi.

Ưu tiên so sánh tên thread, stack, quan hệ owner/waiter và ngữ cảnh ứng dụng thay vì chỉ dựa vào một địa chỉ object.

## 4. Cấu trúc một thread entry trong dump HotSpot

Một thread entry HotSpot có thể trông như sau:

~~~text
"http-worker-17" #42 prio=5 os_prio=0 cpu=153.42ms elapsed=812.11s
   tid=0x000001f6a1c2d000 nid=0x4a20 waiting for monitor entry
   [0x000000d4a2afe000]
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.order.InventoryService.reserve(InventoryService.java:87)
        at com.example.order.OrderService.submit(OrderService.java:142)
        at com.example.web.OrderController.create(OrderController.java:61)
        ...
   - waiting to lock <0x0000000712345678> (a java.lang.Object)
~~~

Đây là ví dụ minh họa, không phải định dạng cố định cho mọi JDK.

### 4.1. Tên thread

http-worker-17 là tên do ứng dụng hoặc framework đặt. Tên tốt giúp xác định nhóm thread, ví dụ:

- http-nio hoặc http-worker: request handling.
- pool-thread: worker của ExecutorService.
- scheduler: tác vụ định kỳ.
- ForkJoinPool.commonPool-worker: common ForkJoinPool.
- Reference Handler hoặc các tên JVM nội bộ: thread runtime.

Tên thread không đủ để xác định request cụ thể. Nếu cần correlation, ứng dụng nên ghi request ID hoặc task ID vào log và trace context.

### 4.2. Java thread number và tid

Header có thể chứa #42 là số thứ tự thread trong tiến trình và tid là định danh nội bộ của JVM. Các trường này không nên được coi là cùng một định danh với native thread ID.

### 4.3. nid — native thread ID

Trên HotSpot, nid thường là native thread ID ở dạng hexadecimal. Nó giúp nối Java thread với OS thread khi điều tra CPU hoặc scheduler.

Trên Linux, có thể xem thread theo PID:

~~~bash
top -H -p <pid>
~~~

Nếu cần đối chiếu, chuyển nid dạng hex sang số thập phân để so với TID mà công cụ hệ điều hành hiển thị. Cách hiển thị và công cụ tương đương khác nhau trên Windows và macOS.

### 4.4. CPU time và elapsed time

Nếu header có cpu=... và elapsed=..., chúng cung cấp thông tin về thời gian CPU đã dùng và thời gian kể từ khi thread bắt đầu hoặc theo định nghĩa của dump. Một thread có CPU time tăng mạnh có thể đang thực hiện công việc CPU-bound; thread có elapsed lớn nhưng CPU thấp có thể dành phần lớn thời gian chờ.

Các trường này không có mặt trong mọi dump. Đừng giả định một trường bị thiếu đồng nghĩa với giá trị bằng 0.

## 5. Đọc Thread.State cùng stack trace

Trạng thái là điểm bắt đầu, còn stack trace cho biết thread đang thực hiện thao tác nào.

| Trạng thái | Câu hỏi cần trả lời khi đọc stack |
|---|---|
| RUNNABLE | Thread đang tính toán, ở native code hay đang chờ tài nguyên hệ điều hành? |
| BLOCKED | Thread chờ monitor nào và thread nào đang giữ monitor đó? |
| WAITING | Thread đang park, wait, join hay chờ một abstraction nào? |
| TIMED_WAITING | Timeout nào đang được áp dụng và khi nào thread có thể tiếp tục? |
| NEW | Vì sao thread đã được tạo nhưng chưa start? |
| TERMINATED | Thread đã kết thúc; có exception hoặc task failure được ghi ở nơi khác không? |

### 5.1. RUNNABLE: CPU hay native I/O?

RUNNABLE không chứng minh thread đang sử dụng CPU. Hãy xem stack:

- Vòng lặp tính toán hoặc parser: có thể CPU-bound.
- SocketDispatcher.read, SocketInputStream hoặc native read: có thể đang ở I/O.
- Mã native: cần xem tài liệu thư viện và OS metrics.
- Lock-free retry loop: có thể tiêu thụ CPU dù không chờ monitor.

Đối chiếu native thread ID với CPU usage để xác định thread nào thực sự tiêu thụ CPU. JFR execution samples cũng giúp tìm các stack nóng.

### 5.2. BLOCKED: chờ intrinsic monitor

BLOCKED trong Thread.State thường có nghĩa thread đang chờ vào synchronized block hoặc synchronized method vì một thread khác đang giữ monitor.

Ví dụ stack:

~~~text
java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.cache.Cache.refresh(Cache.java:54)
    - waiting to lock <0x...> (a java.lang.Object)
~~~

Dòng waiting to lock chỉ ra monitor thread muốn lấy. Tìm entry khác có dòng locked tương ứng để xác định owner trong cùng snapshot.

### 5.3. WAITING: xem phương thức tạo chờ

WAITING có thể xuất phát từ nhiều cơ chế:

- Object.wait(): chờ notify/notifyAll, interrupt hoặc wakeup.
- Thread.join(): chờ thread khác kết thúc.
- LockSupport.park(): chờ unpark, interrupt hoặc điều kiện của thư viện.
- AbstractQueuedSynchronizer: có thể là ReentrantLock, Semaphore, CountDownLatch hoặc Condition.
- BlockingQueue.take(): chờ có phần tử.

Không suy luận Object.wait chỉ từ WAITING. Stack trace mới cho biết primitive nào đang được dùng.

### 5.4. TIMED_WAITING: xác định timeout

Stack có thể cho thấy:

- Thread.sleep: thread đang ngủ.
- Object.wait(timeout): chờ monitor condition có thời hạn.
- Thread.join(timeout): chờ thread khác trong thời gian giới hạn.
- LockSupport.parkNanos hoặc parkUntil: chờ theo timeout.
- API thư viện có timeout: cần đọc stack sâu hơn để xác định tầng gọi.

Nếu nhiều worker đều sleep hoặc chờ retry với cùng chu kỳ, hãy kiểm tra backoff, retry storm và cách cấu hình timeout.

## 6. Nối stack frame về mã nguồn

Stack trace Java thường hiển thị class, method, file và line number. Đây là cầu nối từ trạng thái thread đến dòng code ứng dụng.

Ví dụ:

~~~text
at com.example.order.InventoryService.reserve(InventoryService.java:87)
~~~

Có thể diễn giải:

- Class: com.example.order.InventoryService.
- Method: reserve.
- Source file: InventoryService.java.
- Line: 87.

Mở đúng phiên bản source tương ứng với binary đang chạy và xem dòng 87 cùng các dòng xung quanh. Nếu đó là lời gọi database hoặc lock, tiếp tục lần theo implementation và caller.

### 6.1. Dùng đúng source version

Stack trace chỉ hữu ích nếu source khớp với artifact đang chạy. Nếu service được build từ commit khác, dòng 87 có thể đã là code khác.

Hãy đối chiếu:

- Build version hoặc commit SHA của service.
- JAR/WAR đang được deploy.
- Class loader nếu có plugin hoặc nhiều phiên bản class.
- Source branch/tag tương ứng.
- LineNumberTable trong class file.

Không mở file source mới nhất rồi mặc định đó là code đã chạy trong production.

### 6.2. LineNumberTable và javap

Class file có thể chứa LineNumberTable ánh xạ bytecode index về source line. Có thể kiểm tra bằng:

~~~bash
javap -classpath application.jar -c -l com.example.order.InventoryService
~~~

Tùy class nằm trong JAR hoặc module, cần cung cấp đúng classpath. Output -l hiển thị thông tin line number nếu class được biên dịch có metadata đó; -c hiển thị bytecode để xem vị trí thực thi.

Nếu stack hiện Unknown Source hoặc không có line number, binary có thể thiếu debug metadata hoặc runtime không cung cấp mapping. Cần build artifact có line information nếu yêu cầu chẩn đoán theo dòng nguồn.

### 6.3. Ý nghĩa của top frame và caller frames

Trong stack trace, frame đầu tiên thường là vị trí thread đang thực thi hoặc đang chờ tại thời điểm snapshot. Các frame phía dưới là caller chain.

Ví dụ:

~~~text
at java.net.SocketInputStream.read(...)
at com.example.client.RemoteClient.fetch(RemoteClient.java:118)
at com.example.service.ProfileService.load(ProfileService.java:73)
at com.example.web.ProfileController.get(ProfileController.java:42)
~~~

Đọc từ trên xuống:

1. Thread đang ở thao tác đọc socket.
2. Mã ứng dụng gọi thao tác đó từ RemoteClient.fetch.
3. ProfileService.load gọi RemoteClient.
4. Request được khởi phát từ ProfileController.

Như vậy, vấn đề quan sát được là thread đang chờ network read; caller chain cho biết request path nào đã dẫn đến thao tác đó.

### 6.4. Lambda, proxy và framework frames

Stack có thể chứa các frame tổng hợp hoặc framework:

- Lambda frames.
- Dynamic proxy frames.
- Reflection hoặc MethodHandle frames.
- Spring proxy/interceptor.
- Servlet container hoặc RPC framework.

Hãy lần qua các frame này đến method ứng dụng đầu tiên. Nếu cần xác định request cụ thể, ghép thread name, request ID trong log và trace span.

### 6.5. Native và compiled frames

Một số frame có thể là native method, mã runtime hoặc không có source line. Điều đó không tự động cho biết JVM bị lỗi. Với native call, cần xem thư viện đang gọi, thời gian call, OS thread và công cụ native profiling nếu cần.

JIT biên dịch bytecode thành mã máy, nhưng HotSpot có thể cung cấp stack trace Java đã tái tạo ở mức method/source line. Khi thiếu thông tin, có thể dùng JFR, debugger hoặc profiler để có góc nhìn sâu hơn.

## 7. Tìm monitor owner và lock contention

Một thread BLOCKED thường chờ monitor do thread khác giữ. Để tìm nguyên nhân:

1. Tìm thread BLOCKED và dòng waiting to lock.
2. Ghi nhận monitor ID trong snapshot.
3. Tìm thread có dòng locked cùng monitor.
4. Đọc stack của owner để xác định owner đang làm gì khi vẫn giữ lock.
5. Xem owner có chờ I/O, gọi callback, lấy lock khác hoặc thực hiện công việc dài trong synchronized không.
6. Kiểm tra nhiều waiter cùng chờ monitor đó hay không.

Ví dụ:

~~~text
"http-worker-17" #42
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.order.InventoryService.reserve(InventoryService.java:87)
    - waiting to lock <0x0000000712345678> (a java.lang.Object)

"scheduler-1" #18
   java.lang.Thread.State: RUNNABLE
    at com.example.cache.Cache.refresh(Cache.java:54)
    - locked <0x0000000712345678> (a java.lang.Object)
    at com.example.scheduler.RefreshJob.run(RefreshJob.java:31)
~~~

Trong ví dụ, scheduler-1 giữ monitor khi chạy Cache.refresh, còn http-worker-17 chờ cùng monitor trong InventoryService.reserve. Cần kiểm tra vì sao refresh giữ lock lâu và liệu thao tác bên trong lock có thể rút ngắn hay chuyển ra ngoài vùng synchronized không.

### 7.1. Một owner có thể làm nghẽn nhiều request

Nếu một thread giữ lock lâu và hàng chục worker chờ cùng monitor, throughput có thể giảm mạnh dù chỉ có một thread gây nghẽn.

Đừng chỉ đếm waiter. Hãy tìm owner và xem:

- Owner có bị block ở I/O trong khi giữ lock không?
- Owner có gọi code bên ngoài hoặc callback không?
- Owner có chờ lock khác không?
- Critical section có thực hiện công việc nặng không?
- Có thể giảm phạm vi synchronized hoặc dùng cấu trúc đồng bộ khác không?

## 8. Nhận diện deadlock

Deadlock xảy ra khi các thread giữ tài nguyên và chờ tài nguyên do thread khác giữ, tạo thành một chu trình không thể tiến triển.

Ví dụ:

~~~java
final Object lockA = new Object();
final Object lockB = new Object();

void taskOne() {
    synchronized (lockA) {
        synchronized (lockB) {
            work();
        }
    }
}

void taskTwo() {
    synchronized (lockB) {
        synchronized (lockA) {
            work();
        }
    }
}
~~~

Nếu taskOne giữ lockA và chờ lockB, trong khi taskTwo giữ lockB và chờ lockA, hai thread có thể deadlock.

### 8.1. Dấu hiệu trong dump

HotSpot có thể in phần báo cáo tương tự:

~~~text
Found one Java-level deadlock:
"worker-A":
  waiting to lock monitor 0x... (object A)
  which is held by "worker-B"
"worker-B":
  waiting to lock monitor 0x... (object B)
  which is held by "worker-A"
~~~

Đọc báo cáo để xác định chu trình owner/waiter. Sau đó xem stack trace của từng thread để tìm hai vùng code đã lấy lock theo thứ tự khác nhau.

### 8.2. Dùng ThreadMXBean

JMX có thể phát hiện một số dạng deadlock:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockCheck {
    public static void inspect() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null) {
            System.out.println("No JVM-detected deadlock");
            return;
        }

        ThreadInfo[] infos =
                bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.out.println(info);
        }
    }
}
~~~

Khả năng và overload của ThreadMXBean phụ thuộc JDK. findDeadlockedThreads có thể phát hiện chu trình liên quan monitor và ownable synchronizer mà JVM hỗ trợ. Nó không phát hiện mọi deadlock logic ở tầng ứng dụng, ví dụ chu trình Future hoặc distributed lock mà JVM không nhìn thấy.

## 9. Đọc WAITING và park để tìm nguyên nhân ở tầng thư viện

Nhiều thư viện đồng bộ hóa không dùng intrinsic monitor. Vì vậy thread có thể ở WAITING dù đang chờ một lock hoặc permit.

Một số stack thường gặp:

| Stack frame nổi bật | Khả năng đang chờ |
|---|---|
| Object.wait | Condition trên intrinsic monitor |
| Thread.join | Thread khác kết thúc |
| LockSupport.park | Cơ chế park của thư viện |
| AbstractQueuedSynchronizer.acquire | ReentrantLock hoặc synchronizer dựa trên AQS |
| ConditionObject.await | Condition của lock |
| Semaphore.acquire | Permit |
| LinkedBlockingQueue.take | Phần tử trong queue |
| FutureTask.get | Kết quả task |
| ForkJoinPool.awaitWork | Worker chờ công việc |

Đọc các frame phía dưới để xác định thư viện và caller ứng dụng. Nếu nhiều request cùng chờ một Semaphore, hãy kiểm tra permit đang được giữ bởi tác vụ nào và có bị quên release hay không.

## 10. Nhận diện thread pool starvation

Thread pool starvation xảy ra khi các worker hiện có đều bị chiếm dụng bởi task chờ hoặc task không kết thúc, khiến task mới không được chạy dù hệ thống có thể còn tài nguyên khác.

Ví dụ, một pool có bốn worker. Mỗi worker xử lý task cha, sau đó submit task con vào cùng pool và gọi Future.get() để chờ task con. Nếu cả bốn worker đều chờ Future, không còn worker rảnh để chạy task con.

### 10.1. Dấu hiệu trong thread dump

- Nhiều thread cùng tên pool worker.
- Stack của chúng dừng ở Future.get, join hoặc queue wait.
- Task queue tăng nhưng không có worker thực thi task mới.
- CPU có thể thấp dù request bị treo.
- Không nhất thiết có BLOCKED hoặc deadlock monitor.

### 10.2. Nối với cấu hình executor

Từ thread name và stack trace, tìm executor tương ứng trong code:

- Nơi tạo pool và kích thước pool.
- Queue implementation và capacity.
- Rejection policy.
- Task nào submit task khác vào cùng pool.
- Task nào block chờ Future hoặc I/O.
- Timeout và cancellation policy.

Nếu worker chờ task con trên cùng pool, cân nhắc thiết kế không block, tách executor theo loại task hoặc dùng cấu trúc async phù hợp. Tăng pool size có thể trì hoãn vấn đề nhưng không phải lúc nào cũng sửa được dependency cycle.

## 11. RUNNABLE và tìm thread tiêu thụ CPU

Khi CPU của tiến trình cao, lấy thread dump và đối chiếu native thread ID với công cụ OS. Trên Linux:

~~~bash
top -H -p <pid>
~~~

Sau khi xác định TID có CPU cao:

1. Đối chiếu TID với nid trong dump (chuyển hệ hexadecimal sang decimal nếu cần).
2. Đọc stack của thread đó.
3. Xác định vòng lặp hoặc phương thức ứng dụng đang chạy.
4. Lấy thêm dump hoặc JFR execution samples để xác nhận stack có lặp lại.
5. Kiểm tra input hoặc request tạo ra workload đó.

Một stack RUNNABLE không nhất thiết là vấn đề. Thread có thể đang làm công việc hợp lệ. Cần xem CPU time, tần suất xuất hiện và liệu nó có chiếm phần lớn CPU trong khi throughput không tăng hay không.

## 12. Nối thread với request và mã ứng dụng

Thread dump thường không chứa đầy đủ request ID, URL, user hoặc trace ID. Cần thiết kế khả năng correlation trong ứng dụng.

### 12.1. Đặt tên thread có ý nghĩa

Tên thread nên giúp nhận diện pool hoặc vai trò. Ví dụ:

~~~java
ThreadFactory factory = Thread.ofPlatform()
        .name("payment-worker-", 0)
        .factory();
~~~

Với virtual thread, có thể đặt tên theo loại task hoặc dùng structured logging để liên kết request. Tránh đặt tên chứa dữ liệu nhạy cảm hoặc thông tin người dùng.

### 12.2. Ghi request ID và trace context

Khi nhận request, tạo hoặc tiếp nhận correlation ID và ghi nó vào log ở các bước quan trọng:

- Request accepted.
- Bắt đầu truy vấn database.
- Gọi downstream.
- Chờ lock hoặc queue nếu có instrumentation.
- Hoàn tất hoặc timeout.

Nếu dùng distributed tracing, ghép trace/span với timestamp trong thread dump. Thread dump không thay thế trace; nó cho biết thread đang ở đâu, còn trace cho biết request đã đi qua service và dependency nào.

### 12.3. ThreadLocal và context propagation

Một số framework lưu context trong ThreadLocal. Với thread pool, worker được tái sử dụng nên cần dọn context sau request. Với virtual thread, ThreadLocal gắn với virtual thread, nhưng dữ liệu được giữ trên số lượng task lớn vẫn có thể làm tăng heap.

Không suy ra request context chỉ từ thread name. Dùng logging/tracing context được framework hỗ trợ và xác nhận cách context được truyền qua executor, callback hoặc virtual thread.

## 13. Virtual thread trong thread dump

Từ Java 21, virtual thread có thể xuất hiện với số lượng rất lớn. Các công cụ dump truyền thống không phải lúc nào cũng hiển thị đầy đủ virtual thread hoặc cấu trúc mount/unmount.

Trên HotSpot JDK hỗ trợ, có thể dùng:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Kiểm tra cú pháp của runtime:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

Thread dump dạng JSON có thể hữu ích khi cần phân tích số lượng lớn virtual thread. Tùy phiên bản JDK, định dạng và khả năng hiển thị khác nhau.

### 13.1. Điều cần tìm

- Nhiều virtual thread cùng chờ một downstream service.
- Virtual thread bị park trên cùng synchronizer.
- Virtual thread đang bị pin trong thao tác native hoặc synchronized theo phiên bản JDK.
- Carrier platform thread bị chiếm dụng trong thời gian dài.
- Task không có timeout và giữ nhiều object trong stack.

Không giả định mỗi virtual thread tương ứng một OS thread. Hãy phân biệt virtual thread với carrier platform thread khi đọc dump và JFR.

## 14. Kết hợp thread dump với JFR

Thread dump là snapshot; JFR cung cấp timeline. Hai công cụ bổ sung cho nhau:

| Thread dump | JFR |
|---|---|
| Stack trace tại một thời điểm | Event và execution samples theo thời gian |
| Trạng thái thread | Thread start/end, park, sleep, monitor contention tùy event |
| Monitor đang chờ/đang giữ | Thời lượng và tần suất một số dạng contention |
| Hữu ích để tìm owner/waiter | Hữu ích để xác định khi nào và bao lâu vấn đề xảy ra |

Có thể bắt đầu recording trên HotSpot:

~~~bash
jcmd <pid> JFR.start name=thread-analysis settings=profile duration=60s filename=thread-analysis.jfr
~~~

Mở recording bằng JDK Mission Control. Event names và mức chi tiết phụ thuộc JDK/recording settings. Kiểm tra metadata để xác nhận event cần thiết đã được ghi.

Nếu thread dump cho thấy một worker BLOCKED trên monitor, JFR có thể giúp biết contention đó xảy ra thường xuyên hay chỉ một lần. Nếu nhiều thread WAITING trên queue, metrics queue và JFR giúp xác định thời gian chờ tăng từ khi nào.

## 15. Quy trình điều tra từ triệu chứng đến dòng code

Khi một service bị treo hoặc chậm, có thể làm theo quy trình:

1. **Ghi nhận triệu chứng:** thời điểm bắt đầu, endpoint, latency, error rate, throughput và mức tải.
2. **Xác định PID và runtime:** JDK vendor/version, container và command line.
3. **Lấy nhiều thread dump:** dùng jcmd Thread.print -l; giữ timestamp của từng snapshot.
4. **Nhóm thread:** theo tên, trạng thái, top frame và pool.
5. **Tìm điểm chờ:** monitor, park, Future, queue, socket read hoặc native call.
6. **Tìm owner hoặc dependency:** với BLOCKED, tìm monitor owner; với WAITING, lần theo synchronizer hoặc task đang chờ.
7. **Nối source:** mở đúng artifact/source version, class, method và line number.
8. **Nối request:** dùng request ID, trace ID, log và timestamp để xác định luồng nghiệp vụ.
9. **Kiểm tra tiến triển:** so sánh các dump và CPU time; xác định thread có thoát chờ hoặc thay đổi stack không.
10. **Thu thập JFR/metrics:** đo contention, park, CPU, GC và queueing trong cùng khoảng thời gian.
11. **Xác định nguyên nhân gốc:** lock scope dài, I/O trong lock, pool starvation, downstream chậm, CPU loop hoặc timeout thiếu.
12. **Sửa và xác minh:** tái hiện cùng workload, lấy dump/metrics mới và kiểm tra triệu chứng đã biến mất.

## 16. Ví dụ điều tra thực tế: request chờ inventory

Giả sử dashboard cho thấy request tạo đơn hàng có p99 tăng cao. Ba thread dump cách nhau vài giây đều cho thấy nhiều http-worker thread ở BLOCKED tại InventoryService.reserve.

Một thread khác tên scheduler-1 đang giữ monitor tương ứng và stack của nó ở Cache.refresh. Dòng code đó gọi remote configuration service trong khi vẫn ở trong synchronized block.

Quy trình suy luận:

1. Nhiều request worker cùng chờ một monitor, nên điểm nghẽn có khả năng tập trung ở critical section.
2. Monitor owner là scheduler-1, không phải một request worker.
3. Stack owner cho thấy remote call diễn ra khi monitor vẫn đang được giữ.
4. Remote call có latency cao khiến lock bị giữ lâu.
5. Các request inventory phải chờ owner nhả monitor, làm worker pool cạn dần.
6. Log và trace xác nhận thời gian remote call trùng với latency spike.

Hướng sửa có thể là lấy dữ liệu remote bên ngoài synchronized block, sau đó chỉ vào vùng lock ngắn để cập nhật cache. Cần xử lý race và tính nhất quán dữ liệu khi tách vùng khóa.

Sau khi sửa, chạy lại cùng tải và kiểm tra:

- Số thread BLOCKED tại InventoryService giảm.
- Thời gian giữ monitor ngắn hơn.
- p99 request giảm.
- Throughput và error rate cải thiện.
- Không xuất hiện race condition hoặc dữ liệu cache không nhất quán.

Ví dụ cho thấy thread dump chỉ ra vị trí chờ; source code, log và trace giúp giải thích nguyên nhân nghiệp vụ.

## 17. Những nhầm lẫn thường gặp

1. **“Nhiều thread WAITING nghĩa là ứng dụng bị treo.”** Không đúng. Worker chờ queue, latch hoặc task mới có thể là bình thường.
2. **“RUNNABLE luôn tiêu thụ CPU.”** Không đúng. Thread có thể đang ở native code hoặc chờ tài nguyên hệ điều hành.
3. **“BLOCKED là mọi loại lock contention.”** Không đúng. BLOCKED chủ yếu mô tả chờ intrinsic monitor; ReentrantLock thường park thread.
4. **“Top frame cho biết nguyên nhân gốc.”** Không nhất thiết. Nó cho biết vị trí hiện tại; cần caller chain và code path.
5. **“Line number luôn khớp source mới nhất.”** Không đúng. Cần đúng artifact và build version.
6. **“Một dump đủ chứng minh deadlock.”** Không đủ. Cần chu trình lock hoặc bằng chứng tiến triển không thể xảy ra; nhiều dump giúp phân biệt chờ tạm thời.
7. **“Monitor ID là định danh ổn định giữa mọi snapshot.”** Không nên giả định như vậy; dùng quan hệ owner/waiter trong từng dump.
8. **“Thread dump luôn có request ID.”** Không đúng. Phải ghép log/tracing hoặc instrumentation ứng dụng.
9. **“Thread pool starvation luôn xuất hiện dưới dạng BLOCKED.”** Không đúng. Worker có thể WAITING trên Future hoặc queue.
10. **“jstack và jcmd có cùng khả năng trên mọi JDK.”** Không đúng. Kiểm tra lệnh hỗ trợ của runtime.
11. **“Thread dump cho biết đầy đủ hành vi theo thời gian.”** Không đúng. Nó là snapshot; dùng nhiều dump và JFR để thấy diễn tiến.
12. **“Có thể sửa bằng cách tăng pool size ngay.”** Không nên kết luận vội. Nếu task giữ lock hoặc chờ task con trong cùng pool, tăng pool có thể chỉ trì hoãn nghẽn hoặc làm tải downstream nặng hơn.

## 18. Checklist đọc một thread dump

- Đã xác nhận PID và JDK đúng với service đang gặp sự cố.
- Đã ghi timestamp và lấy nhiều snapshot nếu sự cố kéo dài.
- Đã nhóm thread theo tên, pool và trạng thái.
- Đã đọc stack top frame và caller chain.
- Đã xác định thread BLOCKED đang chờ monitor nào.
- Đã tìm owner trong cùng snapshot.
- Đã đọc WAITING/TIMED_WAITING để xác định API tạo chờ.
- Đã đối chiếu RUNNABLE với CPU time hoặc OS thread metrics.
- Đã mở đúng source version tương ứng với binary.
- Đã ghép thread với request ID/trace ID nếu có.
- Đã kiểm tra thread pool, queue, timeout và downstream.
- Đã dùng JFR hoặc metrics để xác nhận tần suất và thời lượng.
- Đã ghi giả thuyết, bằng chứng và cách xác minh sau khi sửa.

## Kết luận

Đọc thread dump hiệu quả là nối ba lớp thông tin: trạng thái Java cho biết thread đang ở dạng nào, stack trace cho biết nó đang thực hiện hoặc chờ trong phương thức nào, còn mã ứng dụng và log/trace giải thích vì sao luồng nghiệp vụ đi đến vị trí đó. Với BLOCKED, hãy tìm monitor owner và vùng code giữ lock. Với WAITING, đọc stack để phân biệt wait, park, Future, queue hoặc synchronizer. Với RUNNABLE, đối chiếu CPU và native thread ID để phân biệt tính toán với I/O hoặc native work.

Một dump chỉ là snapshot. Hãy lấy nhiều dump có timestamp, ghép với GC/JFR/CPU metrics và request tracing, rồi lần từ class/method/line trong đúng artifact về source code. Cách làm này giúp phân biệt chờ bình thường với lock contention, deadlock, pool starvation, I/O chậm hoặc CPU loop, đồng thời tạo bằng chứng để xác minh bản sửa trên tải đại diện.
