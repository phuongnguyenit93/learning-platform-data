# Đọc trạng thái RUNNABLE, BLOCKED, WAITING và TIMED_WAITING

Khi ứng dụng Java chậm, thread dump thường là một trong những dữ liệu đầu tiên được kiểm tra. Mỗi thread có một trạng thái như RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING, kèm stack trace cho biết thread đang ở đoạn code nào. Các trạng thái này giúp nhận ra thread đang thực thi, chờ khóa hay chờ một sự kiện khác.

Tuy nhiên, chỉ nhìn tên trạng thái là chưa đủ để kết luận nguyên nhân. Một thread RUNNABLE có thể đang chạy trên CPU hoặc đang sẵn sàng chạy nhưng chưa được scheduler cấp CPU. Một thread WAITING có thể chỉ đang nghỉ bình thường trong executor để chờ việc mới. Một thread BLOCKED có thể đang tranh chấp monitor, nhưng số lượng BLOCKED lớn chưa tự động chứng minh có deadlock.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: theo dõi và kiểm soát CPU, thread, heap/off-heap, file, socket, connection pool và bộ đệm để phát hiện nghẽn hoặc rò rỉ. Trọng tâm là đọc đúng các trạng thái thread của Java, kết hợp chúng với stack trace và số liệu CPU để tìm điểm nghẽn.

## 1. Trạng thái thread trong Java

Java định nghĩa các trạng thái trong enum Thread.State:

| Trạng thái | Ý nghĩa | Tình huống thường gặp |
|---|---|---|
| NEW | Thread đã được tạo nhưng chưa gọi start() | Tạo một Thread object |
| RUNNABLE | Thread đang thực thi trong JVM hoặc sẵn sàng được hệ điều hành cấp CPU | Chạy code, tính toán, xử lý dữ liệu |
| BLOCKED | Thread đang chờ lấy intrinsic lock/monitor để vào hoặc vào lại khối synchronized | Tranh chấp synchronized |
| WAITING | Thread chờ vô thời hạn một thread khác hoặc một điều kiện đánh thức | Object.wait(), Thread.join(), LockSupport.park() |
| TIMED_WAITING | Thread chờ một khoảng thời gian xác định hoặc đến timeout | Thread.sleep(), wait(timeout), join(timeout), parkNanos() |
| TERMINATED | Thread đã kết thúc thực thi | run() hoàn tất hoặc thoát do exception không được xử lý |

Một thread chuyển trạng thái nhiều lần trong vòng đời. Thread dump chỉ chụp trạng thái tại một thời điểm; trạng thái có thể thay đổi ngay sau khi snapshot được tạo. Vì vậy, cần đọc trạng thái cùng stack trace, thông tin khóa, CPU time và các lần chụp liên tiếp.

Các trạng thái trên là trạng thái do JVM công bố. Chúng không phải bản sao trực tiếp của mọi trạng thái scheduling trong hệ điều hành. Đặc biệt, RUNNABLE không khẳng định thread đang tiêu thụ CPU tại đúng thời điểm lấy mẫu.

## 2. RUNNABLE: đang chạy hoặc sẵn sàng chạy

RUNNABLE là trạng thái thường bị diễn giải sai nhất. Theo mô hình Java, thread RUNNABLE có thể đang thực thi trên CPU hoặc đang chờ được hệ điều hành cấp CPU. JVM không tách hai tình huống này thành hai giá trị Thread.State khác nhau.

Một thread RUNNABLE có thể đang:

- Thực hiện vòng lặp tính toán, nén dữ liệu, mã hóa hoặc xử lý collection.
- Chạy logic ứng dụng, framework hoặc mã thư viện.
- Đang ở một lời gọi native hoặc I/O mà Thread.State không biểu diễn thành một trạng thái chờ riêng; cần xem stack trace và số liệu hệ điều hành để hiểu nó đang chờ điều gì.
- Sẵn sàng chạy nhưng phải chờ scheduler cấp CPU vì tiến trình đang có quá nhiều thread runnable hoặc CPU quota đã bão hòa.

Vì thế, không thể kết luận CPU cao chỉ từ số lượng RUNNABLE. Cần kết hợp với CPU time hoặc mức sử dụng CPU của tiến trình/container.

### 2.1. RUNNABLE và CPU-bound

Nếu một thread có trạng thái RUNNABLE qua nhiều thread dump liên tiếp, stack trace gần như không đổi và CPU time của thread tăng nhanh, đó là dấu hiệu công việc đang tiêu thụ CPU. Ví dụ thường gặp:

- Vòng lặp không có điều kiện dừng hợp lý.
- Tính toán phức tạp hoặc thuật toán có độ phức tạp cao.
- Retry hoặc polling không có backoff.
- Parse, serialize, nén hoặc mã hóa dữ liệu lớn.
- Tạo object và xử lý dữ liệu quá mức, kéo theo allocation và GC.

Hãy tìm method xuất hiện lặp lại trong stack trace, sau đó dùng profiler hoặc Java Flight Recorder (JFR) để xác định hotspot. Một stack trace đơn lẻ cho biết vị trí thread đang đứng, nhưng chưa cho biết method đó đã tiêu tốn bao nhiêu CPU trong một khoảng thời gian.

### 2.2. RUNNABLE nhưng CPU thấp

Một số thread RUNNABLE có thể không tiêu thụ nhiều CPU. Chúng có thể đang chờ hoạt động I/O hoặc chờ được scheduler cấp CPU. Cần xem stack trace để nhận diện API hoặc thư viện đang được gọi, rồi đối chiếu với CPU quota và trạng thái container.

Nếu CPU usage thấp nhưng latency cao, hãy kiểm tra thêm:

- Thread có đang chờ network, disk hoặc dịch vụ ngoài hay không.
- Connection pool có đang hết slot hoặc acquire wait tăng không.
- Queue của executor có backlog không.
- Có lock contention hoặc thread khác giữ tài nguyên quá lâu không.
- Thread có bị thiếu cơ hội chạy do số lượng thread runnable lớn so với CPU quota không.

Đừng tăng worker ngay khi thấy nhiều request đang chậm. Tăng thread trong lúc CPU đã bão hòa có thể làm context switching tăng và khiến latency xấu hơn.

## 3. BLOCKED: chờ intrinsic lock

BLOCKED có ý nghĩa cụ thể: thread đang chờ lấy một monitor lock để vào một khối hoặc phương thức synchronized, hoặc để tiếp tục sau khi đã gọi wait() và cần lấy lại monitor.

Ví dụ:

~~~java
final class SharedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int currentValue() {
        return value;
    }
}
~~~

Nếu một thread đang giữ monitor của SharedCounter trong lúc chạy một thao tác lâu, các thread khác gọi increment() hoặc currentValue() trên cùng object phải chờ. Những thread đang chờ monitor có thể xuất hiện ở trạng thái BLOCKED.

### 3.1. Đọc thông tin lock trong thread dump

Thread dump thường hiển thị các thông tin như:

- locked: thread đang giữ monitor nào.
- waiting to lock: thread đang chờ monitor nào.
- Định danh monitor: đối chiếu monitor mà thread đang chờ với thông tin thread đang locked cùng monitor hoặc lock owner nếu bản dump cung cấp.
- Stack trace: đường gọi dẫn đến vị trí chờ lock.

Nếu nhiều thread BLOCKED cùng chờ một monitor và cùng chỉ ra một thread giữ lock, hãy kiểm tra stack trace của thread giữ lock. Nó có thể đang thực hiện I/O, gọi dịch vụ ngoài, xử lý dữ liệu lớn hoặc giữ lock trong một vùng code quá rộng.

### 3.2. BLOCKED không đồng nghĩa với deadlock

Một thread BLOCKED có thể chỉ đang chờ một thread khác hoàn tất công việc và nhả monitor. Đây là contention, chưa chắc là deadlock. Deadlock xảy ra khi các thread giữ tài nguyên mà thread khác cần, tạo thành chu trình chờ không thể tự phá vỡ.

Ví dụ hai lock được lấy theo thứ tự ngược nhau:

~~~java
final Object lockA = new Object();
final Object lockB = new Object();

void operationOne() {
    synchronized (lockA) {
        synchronized (lockB) {
            work();
        }
    }
}

void operationTwo() {
    synchronized (lockB) {
        synchronized (lockA) {
            work();
        }
    }
}
~~~

Nếu thread thứ nhất giữ lockA và chờ lockB, trong khi thread thứ hai giữ lockB và chờ lockA, cả hai có thể chờ nhau vô hạn. Để giảm nguy cơ, lấy nhiều lock theo một thứ tự thống nhất, thu hẹp vùng synchronized và tránh gọi code bên ngoài khi đang giữ monitor.

### 3.3. ReentrantLock không nhất thiết xuất hiện là BLOCKED

BLOCKED chỉ mô tả việc chờ intrinsic monitor của synchronized. Thread chờ ReentrantLock hoặc các synchronizer dựa trên AbstractQueuedSynchronizer thường được park và xuất hiện ở WAITING hoặc TIMED_WAITING, tùy cách chờ.

Do đó, không thể kết luận không có lock contention chỉ vì thread dump không có BLOCKED. Hãy kiểm tra stack trace có các method như LockSupport.park(), AbstractQueuedSynchronizer.acquire() hoặc các method của ReentrantLock, đồng thời bật tùy chọn hiển thị ownable synchronizers khi lấy thread dump nếu công cụ hỗ trợ.

## 4. WAITING: chờ vô thời hạn

WAITING nghĩa là thread đang chờ một hành động từ thread khác hoặc một điều kiện đánh thức, không có timeout được chỉ định trong thao tác chờ.

Các tình huống phổ biến:

- Gọi Object.wait() và chờ thread khác gọi notify() hoặc notifyAll().
- Gọi Thread.join() không có timeout để chờ thread khác kết thúc.
- Gọi LockSupport.park() để chờ được unpark hoặc bị interrupt.
- Chờ trong một synchronizer hoặc queue thông qua cơ chế park.

WAITING không nhất thiết là bất thường. Worker thread của một executor có thể ở trạng thái WAITING khi pool đang rảnh và chờ công việc mới. Một thread chờ điều kiện trong queue cũng có thể đang hoạt động đúng thiết kế.

### 4.1. Object.wait() và monitor

Khi gọi Object.wait(), thread phải đang sở hữu monitor của object đó. JVM đưa thread vào trạng thái chờ và nhả monitor để thread khác có thể vào synchronized trên cùng object. Khi được notify, notifyAll hoặc bị interrupt, thread trở thành ứng viên tiếp tục nhưng phải lấy lại monitor trước khi trở về từ wait().

Ví dụ:

~~~java
final class Signal {
    private boolean ready;

    synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
    }

    synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

Điều kiện được kiểm tra trong vòng lặp vì thread có thể thức dậy mà điều kiện chưa đúng, hoặc nhiều thread cùng được đánh thức nhưng chỉ một thread xử lý được điều kiện trước. Việc notify không trao monitor ngay lập tức cho thread đang chờ; thread đó phải cạnh tranh để lấy lại monitor.

Không gọi wait() trên object không được bảo vệ bằng cùng một quy ước đồng bộ. Cũng không nên dùng một object monitor chung cho nhiều mục đích không liên quan vì sẽ tạo contention khó kiểm soát.

### 4.2. WAITING trong executor và queue

Thread pool thường có worker chờ công việc. Stack trace có thể đi qua BlockingQueue.take(), LockSupport.park() hoặc các method nội bộ của executor. Nếu queue rỗng và worker chờ, đó thường là trạng thái bình thường.

Nếu queue có backlog nhưng nhiều worker vẫn WAITING, cần kiểm tra:

- Worker có đang chờ nhầm queue hoặc executor khác không.
- Có deadlock giữa các task cùng dùng một pool không.
- Task cha đang chờ task con được submit vào chính pool nhưng không còn worker rảnh không.
- Có lỗi cấu hình hoặc logic khiến công việc không được signal/notify không.

Một ví dụ dễ gây nghẽn là mọi worker trong pool đều chờ kết quả của task con được submit vào cùng pool. Task con nằm trong queue nhưng không có worker rảnh để chạy. Đây là thread starvation deadlock; thread dump có thể cho thấy nhiều worker WAITING ở Future.get() hoặc join(), trong khi queue chứa task đang chờ.

## 5. TIMED_WAITING: chờ có thời hạn

TIMED_WAITING xuất hiện khi thread chờ một khoảng thời gian cụ thể hoặc đến khi timeout. Các API phổ biến gồm:

- Thread.sleep(duration).
- Object.wait(timeout).
- Thread.join(timeout).
- LockSupport.parkNanos() hoặc parkUntil().
- Một số queue, synchronizer và thư viện dùng timed wait/park.

TIMED_WAITING thường là hành vi có chủ đích: polling theo chu kỳ, backoff trước khi retry, timeout khi chờ điều kiện hoặc worker chờ việc mới trong một khoảng thời gian. Tuy nhiên, số lượng lớn TIMED_WAITING cũng có thể cho thấy quá nhiều thread được tạo, polling quá thường xuyên hoặc timeout được đặt quá dài.

### 5.1. sleep() và wait() khác nhau

Thread.sleep() tạm dừng thread trong khoảng thời gian chỉ định nhưng không nhả monitor mà thread đang giữ. Ngược lại, Object.wait() nhả monitor của object mà thread đang sở hữu và chỉ tiếp tục sau khi được đánh thức, lấy lại monitor và hoàn tất điều kiện chờ.

Đây là khác biệt quan trọng. Nếu thread gọi sleep() bên trong synchronized, thread khác vẫn không lấy được monitor trong thời gian sleep.

~~~java
synchronized (sharedLock) {
    Thread.sleep(1000); // Vẫn giữ sharedLock trong lúc ngủ.
    updateSharedState();
}
~~~

Không dùng sleep() như cách đồng bộ hóa giữa các thread. Hãy dùng wait/notify, Condition, BlockingQueue, CountDownLatch hoặc cơ chế đồng bộ phù hợp với quan hệ công việc.

### 5.2. Timeout và polling

Nếu thread thường xuyên ở TIMED_WAITING tại Thread.sleep(), hãy kiểm tra đây có phải polling không. Polling với chu kỳ quá ngắn tạo wake-up liên tục, làm tăng CPU và context switching. Chu kỳ quá dài lại làm tăng độ trễ phát hiện công việc mới.

Ưu tiên cơ chế event-driven hoặc blocking queue khi có thể. Nếu cần polling, dùng backoff có giới hạn, jitter khi nhiều client cùng retry và timeout phù hợp với SLA. Timeout cần bao gồm cả thời gian chờ lấy tài nguyên và thời gian thực thi khi nghiệp vụ yêu cầu một deadline tổng thể.

## 6. So sánh WAITING, TIMED_WAITING và BLOCKED

Ba trạng thái này đều có thể xuất hiện khi thread không thực hiện công việc ứng dụng, nhưng nguyên nhân khác nhau:

| Tiêu chí | BLOCKED | WAITING | TIMED_WAITING |
|---|---|---|---|
| Đang chờ điều gì? | Lấy intrinsic monitor | Sự kiện hoặc hành động đánh thức | Sự kiện hoặc hết thời gian chờ |
| Có timeout trong thao tác chờ? | Không | Không | Có |
| Ví dụ API | Vào synchronized | wait(), join(), park() | sleep(), wait(timeout), join(timeout), parkNanos() |
| Có thể là bình thường? | Có, nếu contention ngắn | Có, worker rảnh hoặc chờ điều kiện | Có, sleep/backoff/timeout |
| Điều cần điều tra | Thread giữ monitor và thời gian giữ | Điều kiện đánh thức, queue, synchronizer, deadlock | Timeout, chu kỳ polling, backoff, số lượng thread |

Một thread ở BLOCKED thường đang cần một monitor cụ thể. WAITING và TIMED_WAITING thường có stack trace cho biết API chờ hoặc synchronizer. Dù vậy, cần xem toàn bộ stack trace và lock information thay vì chỉ phân loại theo tên trạng thái.

## 7. Đọc thread dump đúng cách

Thread dump là ảnh chụp các thread và stack trace tại một thời điểm. Có thể lấy bằng công cụ như jcmd hoặc jstack, tùy môi trường và quyền truy cập tiến trình.

Ví dụ lệnh:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Tùy phiên bản JDK và môi trường triển khai, cú pháp hoặc quyền truy cập có thể khác. Chạy công cụ trên đúng host/container và đúng JVM cần chẩn đoán.

### 7.1. Chụp nhiều lần

Một thread dump đơn lẻ có thể bắt trúng một trạng thái tạm thời. Khi điều tra contention hoặc deadlock, chụp một số snapshot cách nhau một khoảng ngắn và so sánh:

1. Thread nào giữ nguyên trạng thái và stack qua nhiều lần?
2. Thread nào liên tục chuyển giữa RUNNABLE và WAITING?
3. Monitor nào có nhiều thread cùng chờ?
4. Thread giữ lock có đang thực hiện công việc dài hoặc chờ I/O?
5. Queue, executor hoặc connection pool có tăng backlog cùng thời điểm không?

Không chụp thread dump liên tục với tần suất quá cao trên hệ thống đang quá tải. Việc lấy dump cũng có chi phí và có thể làm tăng áp lực vận hành.

### 7.2. Đọc stack trace từ dưới lên

Stack trace hiển thị chuỗi lời gọi. Các frame gần đầu thường là vị trí thread đang dừng hoặc chờ; các frame sâu hơn cho biết đường đi từ code ứng dụng đến thư viện/runtime.

Hãy tìm:

- Method ứng dụng gọi trước khi đi vào wait/park/sleep.
- API đồng bộ hóa như synchronized, wait, ReentrantLock, Condition hoặc Future.get().
- API I/O, JDBC, HTTP client hoặc queue.
- Method lặp lại ở nhiều thread, có thể chỉ ra một điểm tranh chấp chung.

Nếu nhiều thread cùng chờ một lock, hãy tìm thread giữ lock và xem toàn bộ đường gọi của nó. Nếu thread giữ lock đang gọi HTTP hoặc truy vấn database, vùng lock có thể đang bao trùm một thao tác chậm.

### 7.3. Đọc thông tin owner và synchronizer

Thread dump chi tiết có thể cho biết monitor đang được giữ bởi thread nào, monitor mà thread đang chờ và ownable synchronizer như ReentrantLock. Khi một số thread cùng chờ một lock, quan hệ owner/waiter giúp lần theo chuỗi phụ thuộc.

Không suy luận deadlock chỉ vì có nhiều thread BLOCKED. Cần xác nhận chu trình chờ: thread A giữ tài nguyên X và chờ Y, trong khi thread khác giữ Y và chờ X, hoặc một chu trình nhiều thread tương tự.

## 8. Kết hợp trạng thái thread với số liệu CPU

Trạng thái thread cho biết loại chờ hoặc khả năng thực thi; CPU time cho biết thread đã thực sự sử dụng bao nhiêu thời gian xử lý. Hai loại dữ liệu bổ sung cho nhau.

| Quan sát | Diễn giải có thể có | Bước kiểm tra tiếp theo |
|---|---|---|
| Nhiều RUNNABLE, CPU process cao | Có thể có nhiều công việc CPU-bound hoặc vòng lặp nóng | Lấy CPU profile/JFR, tìm hotspot |
| RUNNABLE ổn định, CPU process thấp | Thread có thể chờ I/O hoặc chưa được cấp CPU | Đọc stack, kiểm tra OS scheduling và container quota |
| Nhiều BLOCKED cùng chờ một monitor | Contention trên synchronized | Tìm owner, thời gian giữ lock và vùng code giữ lock |
| Nhiều WAITING tại Future.get()/join() | Thread đang chờ kết quả task khác | Kiểm tra dependency task và starvation trong executor |
| WAITING ở BlockingQueue.take() khi queue rỗng | Worker đang chờ công việc | Thường bình thường; kiểm tra producer nếu throughput thấp |
| TIMED_WAITING ở sleep() hoặc parkNanos() | Backoff, polling hoặc delay có chủ đích | Kiểm tra chu kỳ, số worker và tần suất wake-up |
| CPU cao, nhiều WAITING/BLOCKED | Một nhóm thread có thể nóng trong khi nhóm khác bị chặn | Xác định thread tiêu thụ CPU và tài nguyên chúng đang giữ |
| CPU thấp, latency cao, connection pending tăng | Request chờ connection hoặc dependency | Kiểm tra pool, acquire timeout và thời gian giữ connection |

### 8.1. Đo CPU time bằng ThreadMXBean

ThreadMXBean có thể cung cấp CPU time cho thread nếu JVM hỗ trợ và tính năng này được bật. CPU time tăng giữa hai lần lấy mẫu cho biết thread đã được CPU thực thi trong khoảng đó.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
if (bean.isThreadCpuTimeSupported() && bean.isThreadCpuTimeEnabled()) {
    long threadId = Thread.currentThread().getId();
    long cpuNanos = bean.getThreadCpuTime(threadId);
    System.out.println("CPU time (ns): " + cpuNanos);
}
~~~

Để so sánh mức tiêu thụ, lấy hai mẫu cách nhau một khoảng thời gian và tính chênh lệch CPU time. Không so sánh CPU time tích lũy của hai thread có tuổi đời khác nhau mà không chuẩn hóa theo khoảng đo.

CPU time của thread không bao gồm thời gian chờ. Một thread có wall time dài nhưng CPU time tăng rất ít thường dành phần lớn thời gian để chờ hoặc bị trì hoãn. Với công việc chuyển qua nhiều thread, cần tổng hợp theo trace hoặc profiler; không chỉ đo thread nhận request ban đầu.

### 8.2. Đối chiếu với CPU của hệ điều hành

Khi tiến trình dùng CPU cao, có thể xác định thread native nào tiêu thụ CPU bằng công cụ hệ điều hành. Trên Linux, các công cụ như top -H hoặc pidstat có thể hiển thị mức sử dụng theo thread. Một số thread ID hiển thị dạng số thập phân; thread dump JVM thường dùng native ID dạng hex (nid), cần chuyển đổi đúng trước khi đối chiếu.

Không so sánh ID thread của JVM với PID/TID hệ điều hành một cách trực tiếp nếu chưa xác định trường ID tương ứng. Trên Windows, dùng công cụ chẩn đoán phù hợp để xem thread của tiến trình và đối chiếu bằng thông tin native thread ID khi có.

## 9. Dùng ThreadMXBean để lấy thông tin trạng thái

Ứng dụng có thể lấy thông tin thread để hỗ trợ diagnostics, nhưng nên dùng có kiểm soát vì việc quét tất cả thread và lấy stack trace có chi phí.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.getAllThreadIds();
boolean monitorsSupported = bean.isObjectMonitorUsageSupported();
boolean synchronizersSupported = bean.isSynchronizerUsageSupported();
ThreadInfo[] infos = bean.getThreadInfo(
        ids, monitorsSupported, synchronizersSupported);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }
    System.out.printf(
            "%s state=%s lock=%s owner=%s%n",
            info.getThreadName(),
            info.getThreadState(),
            info.getLockName(),
            info.getLockOwnerName()
    );
}
~~~

Overload getThreadInfo(ids, lockedMonitors, lockedSynchronizers) có thể lấy thông tin monitor và synchronizer. Đoạn mã kiểm tra hai khả năng hỗ trợ trước khi yêu cầu dữ liệu; một số JVM có thể không cung cấp đầy đủ thông tin này.

ThreadMXBean còn có thể cung cấp thông tin deadlock qua findMonitorDeadlockedThreads() hoặc findDeadlockedThreads(). Phương thức thứ hai có thể phát hiện deadlock liên quan đến monitor và ownable synchronizer trên JVM hỗ trợ. Kết quả null có nghĩa là lần kiểm tra đó không phát hiện chu trình deadlock theo phạm vi API; nó không chứng minh mọi loại starvation hoặc chờ vô hạn đều không tồn tại.

## 10. Những mẫu trạng thái thường gặp trong hệ thống

### 10.1. Worker pool đang rảnh

Nhiều worker WAITING tại BlockingQueue.take() hoặc một method park nội bộ, queue rỗng, CPU thấp. Đây thường là trạng thái bình thường: worker đang đợi công việc mới. Không cần cố làm các thread này chạy liên tục.

### 10.2. Worker pool bị starvation

Tất cả worker đang chờ Future.get() hoặc join() trong khi task con nằm trong queue của chính executor đó. Queue không rỗng nhưng không còn worker để chạy task con. Cần tránh submit task con vào cùng pool rồi đồng bộ chờ kết quả; có thể tách executor, dùng composition bất đồng bộ hoặc thiết kế lại dependency.

### 10.3. Contention trên synchronized

Nhiều thread BLOCKED cùng chờ một monitor; một thread giữ monitor trong method ứng dụng lâu. Hãy thu hẹp vùng synchronized, tránh I/O trong vùng giữ lock, giảm thời gian thao tác trên dữ liệu dùng chung hoặc chuyển sang cấu trúc concurrency phù hợp.

### 10.4. Polling quá thường xuyên

Nhiều thread TIMED_WAITING ở Thread.sleep() với chu kỳ ngắn, liên tục thức dậy để kiểm tra trạng thái. Điều này có thể tạo wake-up không cần thiết và tăng CPU. Hãy xem xét BlockingQueue, condition signal, event hoặc backoff.

### 10.5. CPU-bound worker

Một số thread RUNNABLE xuất hiện ổn định ở cùng method tính toán, CPU time tăng nhanh và process CPU cao. Dùng profiler/JFR để tìm method nóng, kiểm tra thuật toán, dữ liệu đầu vào, allocation và khả năng song song hóa. Nếu CPU container đã bị throttling, tăng worker có thể làm tình hình xấu hơn.

### 10.6. Deadlock

Các thread tạo thành chu trình chờ lock; thread dump có thể ghi rõ deadlock detected. Xác nhận owner/waiter và thứ tự lấy lock. Sau khi xử lý, bổ sung quy ước thứ tự lock và kiểm thử concurrency để tránh tái diễn.

## 11. Quy trình chẩn đoán khi ứng dụng chậm

Thực hiện theo trình tự để liên kết trạng thái thread với triệu chứng hệ thống:

1. **Xác định phạm vi:** ghi lại thời điểm, instance/container, request hoặc tác vụ bị ảnh hưởng và latency/throughput.
2. **Kiểm tra CPU và container:** xem CPU usage, throttling, quota, memory pressure và số thread tổng.
3. **Lấy nhiều thread dump:** chụp các snapshot cách nhau một khoảng hợp lý, lưu cùng timestamp và không lấy quá dày.
4. **Nhóm theo trạng thái:** đếm RUNNABLE, BLOCKED, WAITING, TIMED_WAITING; xem tên thread và executor sở hữu chúng.
5. **Đọc stack và lock:** xác định method lặp lại, monitor owner, synchronizer, Future.get(), I/O hoặc pool acquisition.
6. **Đối chiếu CPU time:** tìm thread thực sự tiêu thụ CPU và phân biệt CPU-bound với thread đang chờ.
7. **Kiểm tra pool và queue:** đối chiếu worker active, queue depth, rejected task, connection pending và thời gian acquire.
8. **Tạo giả thuyết và xác minh:** dùng JFR/profiler hoặc thử tải có kiểm soát để kiểm tra nguyên nhân, sau đó thay đổi một yếu tố và đo lại.

Một báo cáo chẩn đoán nên ghi rõ bằng chứng và giới hạn của bằng chứng: trạng thái nào chiếm đa số, stack nào lặp lại, lock nào có owner, CPU time thay đổi ra sao, queue/pool có bão hòa không và snapshot được lấy ở thời điểm nào.

## 12. Sai lầm khi đọc trạng thái thread

1. **Đồng nhất RUNNABLE với đang dùng CPU:** trạng thái này cũng bao gồm thread sẵn sàng chạy; cần đối chiếu CPU time hoặc OS-level CPU.
2. **Cho rằng BLOCKED luôn là deadlock:** có thể chỉ là contention tạm thời; phải xác định owner và chu trình chờ.
3. **Cho rằng WAITING là thread bị treo:** worker pool rảnh thường WAITING để chờ việc.
4. **Cho rằng không có BLOCKED thì không có lock contention:** ReentrantLock và synchronizer có thể park thread ở WAITING/TIMED_WAITING.
5. **Nhầm sleep() với wait():** sleep không nhả monitor, còn wait nhả monitor của object rồi phải lấy lại trước khi tiếp tục.
6. **Chỉ lấy một thread dump:** snapshot có thể bắt trúng trạng thái tạm thời; cần so sánh nhiều snapshot.
7. **Chỉ nhìn trạng thái mà bỏ stack trace:** cùng trạng thái có thể xuất phát từ nhiều API và nguyên nhân khác nhau.
8. **Tăng thread khi thấy nhiều thread chờ:** nếu dependency hoặc CPU đã bão hòa, tăng concurrency có thể làm backlog và memory tăng thêm.
9. **Bỏ qua thread starvation trong executor:** worker có thể chờ task con trong khi task con không có worker để chạy.
10. **Không phân biệt thread Java và native thread ID:** đối chiếu sai ID dẫn đến điều tra nhầm thread.

## 13. Checklist đọc một thread dump

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Thread có đang thực sự tiêu thụ CPU? | CPU time delta, OS thread CPU, JFR/profile |
| RUNNABLE có bị scheduler trì hoãn? | CPU quota/throttling, runnable count, CPU saturation |
| BLOCKED đang chờ monitor nào? | waiting to lock, lock owner, stack trace |
| WAITING đang chờ sự kiện gì? | wait(), join(), park(), Future.get(), queue operation |
| TIMED_WAITING có timeout hợp lý? | sleep/wait/park timeout, retry/backoff, thời gian chờ |
| Có deadlock? | Chu trình owner/waiter hoặc kết quả ThreadMXBean deadlock detection |
| Có starvation? | Worker chờ task con, queue backlog, không còn worker thực thi |
| Pool hoặc dependency có bão hòa? | Queue depth, active/pending connection, acquire wait, timeout |
| Trạng thái có ổn định theo thời gian? | Nhiều snapshot có timestamp và stack tương ứng |

## 14. Tiêu chí hoàn thành

Người vận hành có thể đọc trạng thái thread đáng tin cậy khi:

- Phân biệt được RUNNABLE, BLOCKED, WAITING và TIMED_WAITING theo định nghĩa Java.
- Hiểu RUNNABLE không khẳng định thread đang tiêu thụ CPU.
- Biết BLOCKED gắn với intrinsic monitor và không đồng nhất với mọi dạng lock contention.
- Phân biệt wait(), sleep(), join() và park() theo cách chờ và ảnh hưởng đến monitor.
- Đọc được stack trace, lock owner và synchronizer trong thread dump.
- So sánh nhiều snapshot và kết hợp CPU time, queue, executor, connection pool và container metrics.
- Phân biệt contention, deadlock, starvation và worker pool đang rảnh.
- Đề xuất bước kiểm tra tiếp theo dựa trên bằng chứng thay vì chỉ dựa vào tên trạng thái.

Trạng thái thread là tín hiệu để đặt câu hỏi đúng về điều gì đang diễn ra trong JVM. Khi ghép trạng thái với stack trace, thông tin lock, CPU time và metric của executor/pool, người vận hành có thể phân biệt công việc CPU-bound, chờ tài nguyên, contention, deadlock và starvation, từ đó xử lý nghẽn mà không vô tình làm tăng áp lực lên runtime.
