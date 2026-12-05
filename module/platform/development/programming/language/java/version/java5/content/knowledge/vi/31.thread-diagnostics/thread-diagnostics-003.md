# Giới hạn của ảnh chụp trạng thái tại một thời điểm

## 1. Thread state là ảnh chụp, không phải lịch sử thực thi

`Thread.getState()` trả về trạng thái hiện tại mà JVM quan sát được của một thread tại thời điểm gọi. Giá trị đó hữu ích khi giám sát và chẩn đoán, nhưng chỉ là **một ảnh chụp ngắn tại một thời điểm**. Ngay sau khi phương thức trả về, thread có thể đã chuyển sang trạng thái khác.

Ví dụ, một thread được quan sát ở `WAITING` có thể vừa được đánh thức và đang chờ CPU. Khi lấy mẫu tiếp theo, nó có thể đã ở `RUNNABLE` hoặc đã kết thúc. Một lần đọc state không cho biết đầy đủ chuỗi sự kiện đã dẫn đến trạng thái đó.

Cần phân biệt ba loại thông tin:

- **State snapshot:** thread đang ở một trạng thái Java-level nào tại thời điểm quan sát.
- **Execution history:** thread đã thực hiện những bước nào, chờ bao lâu, ai đánh thức hoặc ai giữ tài nguyên.
- **Coordination guarantee:** một thread đã thực sự hoàn tất, công bố dữ liệu hoặc nhường quyền truy cập theo một giao thức đồng bộ hay chưa.

`getState()` chỉ phục vụ loại thông tin thứ nhất. Không dùng nó thay cho `join()`, `Future.get()`, `CountDownLatch.await()`, `Lock` hoặc một cơ chế phối hợp tương ứng.

## 2. Sáu trạng thái Java-level

Enum `Thread.State` có sáu giá trị. Đây là trạng thái của thread theo mô hình JVM, không phải danh sách đầy đủ các trạng thái nội bộ của hệ điều hành.

| State | Ý nghĩa ở mức Java | Ví dụ thường gặp |
| --- | --- | --- |
| `NEW` | Thread chưa được start | Vừa tạo object Thread |
| `RUNNABLE` | Đang thực thi trong JVM hoặc sẵn sàng/chờ tài nguyên thực thi ở mức hệ thống | Đang chạy mã Java, có thể chờ CPU hoặc tài nguyên OS |
| `BLOCKED` | Đang chờ lấy intrinsic monitor để vào synchronized block/method | Một thread khác đang giữ monitor |
| `WAITING` | Chờ thread khác thực hiện hành động nào đó, không có timeout | `Object.wait()`, `Thread.join()`, `LockSupport.park()` |
| `TIMED_WAITING` | Chờ một khoảng thời gian giới hạn | `Thread.sleep()`, timed wait/join/park |
| `TERMINATED` | Đã chạy xong | `run()` kết thúc hoặc thoát do exception |

Một state không giải thích đầy đủ nguyên nhân. Chẳng hạn, `WAITING` có thể đến từ nhiều API khác nhau; chỉ nhìn enum không thể kết luận thread đang đợi monitor, đợi một Future hay đợi một tín hiệu từ LockSupport.

## 3. RUNNABLE không chứng minh thread đang dùng CPU

Một nhầm lẫn phổ biến là thấy `RUNNABLE` rồi kết luận thread đang chạy trên CPU. Theo mô hình Java, RUNNABLE bao gồm thread đang thực thi trong JVM và thread có thể đang chờ tài nguyên khác từ hệ điều hành, chẳng hạn thời gian CPU hoặc một thao tác native.

Vì vậy:

- Một thread RUNNABLE có thể đang thực thi mã Java.
- Nó cũng có thể đang sẵn sàng nhưng chưa được scheduler cấp CPU.
- Một số thao tác native hoặc I/O có thể khiến thread vẫn được báo RUNNABLE tùy cách JVM ánh xạ trạng thái.
- Một lần lấy mẫu không cho biết thread đã tiêu thụ bao nhiêu CPU trong khoảng thời gian trước đó.

Muốn biết thread có đang tiêu thụ CPU hay không, cần kết hợp nhiều mẫu, CPU time qua công cụ quản lý luồng hoặc profiling. Không dùng state đơn lẻ để kết luận CPU-bound hay I/O-bound.

## 4. BLOCKED chỉ nói về việc chờ intrinsic monitor

`BLOCKED` có ý nghĩa khá cụ thể: thread đang chờ lấy monitor để vào một synchronized block hoặc synchronized method. Nó không phải tên chung cho mọi loại chờ khóa trong Java.

Ví dụ:

~~~java
synchronized (sharedMonitor) {
    updateSharedState();
}
~~~

Nếu thread A đang giữ `sharedMonitor`, thread B muốn vào cùng synchronized block sẽ có thể ở trạng thái `BLOCKED`.

Nhưng thread chờ `ReentrantLock.lock()` thường được AQS/LockSupport quản lý bằng cơ chế park; snapshot có thể thể hiện là `WAITING` hoặc `TIMED_WAITING`, không nhất thiết là `BLOCKED`.

Do đó, đừng dùng số lượng thread BLOCKED làm thước đo duy nhất cho mọi contention trên Lock, Semaphore hoặc synchronizer trong `java.util.concurrent`.

## 5. WAITING và TIMED_WAITING không cho biết đầy đủ điều kiện chờ

`WAITING` và `TIMED_WAITING` mô tả kiểu chờ, không mô tả nguyên nhân nghiệp vụ.

| API hoặc thao tác | State thường gặp | Điều kiện tiếp tục |
| --- | --- | --- |
| `Object.wait()` | WAITING | `notify/notifyAll`, interrupt hoặc spurious wakeup; luôn kiểm tra predicate trong `while` |
| `Thread.join()` | WAITING | Thread được join kết thúc |
| `LockSupport.park()` | WAITING | Permit, unpark, interrupt hoặc spurious return |
| `Thread.sleep(...)` | TIMED_WAITING | Hết thời gian hoặc interrupt |
| `Object.wait(timeout)` | TIMED_WAITING | Notify, interrupt hoặc timeout |
| `Thread.join(timeout)` | TIMED_WAITING | Thread kết thúc hoặc timeout |
| `LockSupport.parkNanos/parkUntil` | TIMED_WAITING | Unpark, interrupt, timeout hoặc spurious return |
| `Condition.await(timeout)` | Thường là TIMED_WAITING | Signal, interrupt, timeout hoặc spurious wakeup; sau đó phải reacquire lock |

Đây là các trạng thái thường quan sát được, không phải cam kết rằng mọi JVM hoặc mọi thời điểm đều trả về đúng cùng một state. Một thread có thể rời trạng thái chờ ngay trong lúc công cụ đang thu thập thông tin.

## 6. State có thể đổi ngay sau khi được đọc

Giả sử một thread đang chờ latch. Luồng giám sát gọi `getState()` và nhận `WAITING`. Ngay sau đó, worker khác gọi `countDown()`, latch mở và thread được đánh thức.

~~~text
Thời điểm T0: Monitor gọi getState()
               |
               v
           WAITING
               |
Thời điểm T1: Worker gọi countDown()
               |
               v
           Thread được đánh thức
               |
Thời điểm T2: Thread cạnh tranh CPU và tiếp tục
~~~

Kết quả WAITING tại T0 không sai. Nó chỉ không còn phản ánh trạng thái tại T1 hoặc T2.

Đây là race tự nhiên của hoạt động quan sát một hệ thống đang chạy. Không có lỗi trong `getState()`; lỗi nằm ở việc diễn giải snapshot như thể nó là cam kết về trạng thái tương lai.

Không nên viết logic kiểu “nếu state là WAITING thì gọi một hành động chỉ hợp lệ khi thread vẫn còn chờ”. Trạng thái có thể đổi trước khi hành động được thực hiện.

## 7. Không dùng getState để phối hợp thread

Mẫu sau không an toàn:

~~~java
while (worker.getState() != Thread.State.TERMINATED) {
    // Chờ cho đến khi thread kết thúc.
}
readResult();
~~~

Đây là busy-wait: thread gọi liên tục lấy snapshot, tiêu thụ CPU và vẫn không có bảo đảm đồng bộ dữ liệu. Nó cũng có thể gây contention khiến worker cần hoàn tất lại chậm hơn.

Dùng `join()` để chờ thread kết thúc:

~~~java
worker.start();
worker.join();
readResult();
~~~

Khi `join()` trả về bình thường vì worker đã kết thúc, các hành động của worker happen-before các hành động sau `join()` trong thread chờ. Đây là bảo đảm phối hợp và visibility mà `getState()` không cung cấp.

Nếu task chạy trong ExecutorService, dùng `Future.get()` để chờ và nhận kết quả hoặc exception. Nếu cần chờ một nhóm công việc, dùng CountDownLatch hoặc abstraction phù hợp.

## 8. getState không tạo happens-before

Việc gọi `getState()` không phải thao tác đồng bộ hóa dữ liệu ứng dụng. Nó không tạo quan hệ happens-before giữa thread được quan sát và thread quan sát.

Ví dụ không nên dựa vào state để đọc một trường kết quả:

~~~java
final class Worker extends Thread {
    int result;

    @Override
    public void run() {
        result = 42;
    }
}

Worker worker = new Worker();
worker.start();

while (worker.getState() != Thread.State.TERMINATED) {
    // Chỉ quan sát trạng thái.
}

System.out.println(worker.result);
~~~

Ngay cả khi vòng lặp thoát sau khi thấy TERMINATED, giao thức vẫn sai: state snapshot không phải primitive công bố dữ liệu. Dùng `join()` hoặc Future thay thế:

~~~java
worker.start();
worker.join();

System.out.println(worker.result);
~~~

Sau join thành công, kết quả được công bố theo quy tắc Java Memory Model. Với Future, hợp đồng của Future cũng quy định hành động của computation happen-before hành động sau `get()` thành công tương ứng.

## 9. isAlive cũng chỉ là phép quan sát

`Thread.isAlive()` trả về true nếu thread đã được start và chưa kết thúc tại thời điểm kiểm tra. Nó hữu ích cho giám sát, nhưng kết quả cũng có thể lỗi thời ngay sau khi trả về.

Mẫu sau không phải cơ chế chờ:

~~~java
while (worker.isAlive()) {
    // Không phải cách tốt để chờ kết thúc.
}
~~~

Dùng:

~~~java
worker.join();
~~~

Hoặc nếu thread thuộc executor, dùng Future/ExecutorService. `isAlive()` thích hợp cho câu hỏi “thread có đang sống theo snapshot hiện tại không?”, không thích hợp để đảm bảo một hành động xảy ra sau khi thread hoàn tất.

## 10. Snapshot của một thread khác không phải giao dịch trạng thái toàn hệ thống

Khi giám sát nhiều thread, thường có một vòng lặp gọi `getState()` trên từng thread. Các lần đọc không xảy ra đồng thời tại cùng một instant:

~~~java
for (Thread thread : threads) {
    System.out.println(thread.getName() + ": " + thread.getState());
}
~~~

Trong lúc vòng lặp chạy:

- Thread đầu tiên có thể đổi state nhiều lần.
- Thread thứ hai có thể bắt đầu hoặc kết thúc.
- Một lock có thể được release rồi acquire lại.
- Quan hệ giữa hai snapshot có thể không phản ánh một trạng thái toàn hệ thống từng tồn tại cùng lúc.

Vì vậy, bảng state thu được là một tập quan sát gần nhau về thời gian, không phải transaction hoặc snapshot nguyên tử của toàn bộ JVM.

Khi chẩn đoán deadlock hoặc contention, hãy kết hợp stack trace, lock owner, thời gian quan sát và nhiều lần dump thay vì chỉ đếm state ở một vòng lấy mẫu.

## 11. Thread dump cũng là dữ liệu chẩn đoán tại thời điểm thu thập

Thread dump cung cấp nhiều thông tin hơn enum state: stack trace, trạng thái chờ, thông tin monitor hoặc synchronizer tùy JVM và công cụ. Tuy nhiên, dump vẫn là ảnh chụp phục vụ chẩn đoán.

Một thread dump không phải nhật ký đầy đủ mọi lần chuyển state. Nó không cho biết chắc chắn thread đã ở trạng thái hiện tại bao lâu nếu công cụ không cung cấp duration riêng; cũng không chứng minh rằng trạng thái đó vẫn còn khi người vận hành đọc file.

Một quy trình chẩn đoán thường lấy nhiều dump cách nhau một khoảng thời gian hợp lý:

- Nếu stack và trạng thái lặp lại, có thể thread đang bị kẹt hoặc chờ lâu.
- Nếu stack thay đổi, thread có thể đang tiến triển.
- Nếu cùng các thread giữ và chờ cùng tài nguyên qua nhiều lần dump, cần điều tra deadlock hoặc lock contention.
- Nếu thread biến mất giữa các lần dump, có thể nó đã kết thúc hoặc được thay thế.

Không suy ra nguyên nhân chỉ từ một dòng state. Đọc stack trace và quan hệ lock/wait cùng lúc.

## 12. Dùng ThreadMXBean và ThreadInfo có mục đích

Java cung cấp `ThreadMXBean` trong `java.lang.management` từ Java 5 để giám sát thread trong JVM. Có thể lấy danh sách ID, số lượng thread và thông tin thread theo ID.

Ví dụ cơ bản:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

long[] ids = bean.getAllThreadIds();
ThreadInfo[] infos = bean.getThreadInfo(ids);

for (ThreadInfo info : infos) {
    if (info != null) {
        System.out.println(info.getThreadName()
                + " state=" + info.getThreadState());
        System.out.println(info.getStackTrace().length + " stack frames");
    }
}
~~~

`ThreadInfo` có thể là null nếu thread không còn tồn tại hoặc không còn thông tin tại thời điểm truy vấn. Điều này cũng phản ánh tính chất snapshot: thread có thể kết thúc giữa lúc lấy ID và lúc lấy chi tiết.

ThreadMXBean hữu ích cho monitoring và diagnostics, nhưng không thay thế synchronization trong logic ứng dụng. Không dùng một lần `getThreadInfo()` để quyết định rằng thread chắc chắn vẫn giữ tài nguyên khi hành động tiếp theo xảy ra.

## 13. Lock owner và synchronizer cần thông tin chi tiết hơn state

State BLOCKED không nói đầy đủ ai giữ monitor hoặc thread đang chờ trên synchronizer nào. `ThreadInfo` có thể cung cấp thông tin lock name và lock owner; các API mở rộng để lấy monitor/synchronizer đang giữ phụ thuộc phiên bản JDK và khả năng JVM.

Từ Java 6, các API quản lý thread được mở rộng với thông tin monitor/synchronizer và phát hiện deadlock rộng hơn. Khi dùng `ThreadMXBean`, cần kiểm tra capability như `isObjectMonitorUsageSupported()` và `isSynchronizerUsageSupported()` trước khi yêu cầu các thông tin đó.

Một số phương thức liên quan:

- `ThreadInfo.getLockName()`: tên mô tả lock mà thread đang chờ.
- `ThreadInfo.getLockOwnerName()` và `getLockOwnerId()`: thông tin owner nếu xác định được.
- `ThreadInfo.getLockedMonitors()`: monitor đang giữ, khi JVM hỗ trợ.
- `ThreadInfo.getLockedSynchronizers()`: ownable synchronizer đang giữ, khi JVM hỗ trợ.

Đừng giả định mọi JVM, runtime hoặc loại synchronizer đều cung cấp đầy đủ dữ liệu lock. Capability và phiên bản JDK ảnh hưởng đến thông tin có thể lấy.

## 14. Deadlock detection là chẩn đoán, không phải cơ chế sửa lỗi

`ThreadMXBean` có các phương thức phát hiện deadlock. API `findMonitorDeadlockedThreads()` kiểm tra deadlock liên quan đến monitor; `findDeadlockedThreads()` mở rộng sang ownable synchronizers như các lock được quản lý bởi AQS trên JVM hỗ trợ.

Các phương thức này hữu ích khi điều tra một nhóm thread bị khóa vòng. Tuy nhiên:

- Kết quả chỉ mô tả deadlock được phát hiện tại thời điểm truy vấn.
- Một thread có thể thay đổi trạng thái sau khi truy vấn.
- Không phải mọi dạng treo logic đều là deadlock có chu trình lock.
- ThreadMXBean không tự giải phóng lock hoặc hủy task.
- Một lần trả về null không chứng minh ứng dụng không có starvation, livelock hoặc chờ vô hạn do logic.

Cần kết hợp thread dump, log, metric và phân tích thứ tự lấy lock. Phòng tránh deadlock bằng thứ tự khóa nhất quán, timeout phù hợp và vùng tới hạn ngắn.

## 15. Nhiều mẫu theo thời gian giúp phân biệt chờ lâu với tiến triển

Một thread WAITING trong một snapshot chưa chắc có vấn đề. Nó có thể đang chờ một sự kiện hợp lệ. Điều quan trọng là quan sát sự thay đổi theo thời gian và đối chiếu với kỳ vọng nghiệp vụ.

Ví dụ:

| Quan sát qua nhiều mẫu | Diễn giải cần điều tra |
| --- | --- |
| Cùng state và cùng stack trong thời gian dài | Có thể đang chờ lâu, deadlock hoặc tác vụ chưa được kích hoạt |
| State/stack thay đổi liên tục | Thread có thể đang tiến triển |
| Nhiều thread WAITING cùng một Condition/queue | Có thể producer chưa gửi dữ liệu hoặc predicate chưa đổi |
| Nhiều thread BLOCKED cùng monitor | Có thể monitor contention |
| Thread RUNNABLE liên tục, CPU time tăng mạnh | Có thể CPU-bound hoặc busy loop |
| Thread RUNNABLE nhưng CPU time gần như không tăng | Có thể đang chờ tài nguyên/native hoặc không được scheduler cấp CPU |
| Worker biến mất khỏi lần dump sau | Có thể đã kết thúc hoặc lifecycle thay đổi |

Đây là heuristic chẩn đoán, không phải kết luận tự động. Cần xác minh bằng stack trace, CPU time, lock owner, log và metric của ứng dụng.

## 16. Chọn công cụ đúng cho loại câu hỏi

| Câu hỏi | Công cụ phù hợp |
| --- | --- |
| Thread đang ở state nào ngay lúc này? | `Thread.getState()` |
| Thread đã bắt đầu và chưa kết thúc chưa? | `Thread.isAlive()` |
| Chờ thread kết thúc và nhận memory visibility | `Thread.join()` |
| Chờ kết quả và exception của task | `Future.get()` |
| Chờ nhóm task hoàn tất một lần | `CountDownLatch.await()` |
| Chờ một predicate dưới Lock | `Condition.await()` |
| Quan sát stack và lock owner | `ThreadMXBean` / `ThreadInfo` |
| Thu thập thread dump khi sự cố xảy ra | `jcmd <pid> Thread.print` |
| Phân tích hành vi theo thời gian | Java Flight Recorder (JFR) và profiler |

Các API phối hợp ở cột giữa cung cấp semantics mà state snapshot không có. Công cụ chẩn đoán ở cột cuối cung cấp bằng chứng sâu hơn để người vận hành phân tích, nhưng vẫn không thay thế giao thức đồng bộ.

## 17. Công cụ chẩn đoán trên JDK hiện đại

Với JDK 7 trở lên, có thể dùng `jcmd` để yêu cầu JVM xuất thread dump:

~~~text
jcmd <pid> Thread.print
~~~

Thread dump cho phép đọc tên thread, state, stack trace và một phần thông tin lock. Có thể lấy nhiều dump theo thời gian để so sánh tiến triển.

Java Flight Recorder (JFR) cung cấp dữ liệu sự kiện theo thời gian, hữu ích khi cần hiểu thread park, monitor contention, CPU usage và độ trễ. JFR được cung cấp trong OpenJDK từ JDK 11; khả năng và cấu hình sự kiện phụ thuộc phiên bản runtime.

Khi dùng virtual threads (Java 21+), không nên mặc định mọi công cụ đếm hoặc dump platform thread đều mô tả đầy đủ virtual thread. Hãy dùng công cụ và chế độ ghi nhận được JDK đang chạy hỗ trợ cho virtual thread; đọc tài liệu của đúng phiên bản thay vì suy ra từ một Thread.State snapshot.

Các công cụ này giúp quan sát và điều tra. Chúng không biến state thành cơ chế điều khiển và không tự giải quyết deadlock.

## 18. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng getState để chờ thread kết thúc | Busy-wait, tốn CPU và thiếu đồng bộ | Dùng join hoặc Future.get |
| Nghĩ RUNNABLE đồng nghĩa đang chạy CPU | Chẩn đoán sai CPU-bound | Kết hợp CPU time, stack và nhiều mẫu |
| Nghĩ BLOCKED bao gồm mọi loại lock contention | Bỏ sót waiter trên AQS/LockSupport | Kiểm tra WAITING/TIMED_WAITING và lock information |
| Nghĩ WAITING cho biết nguyên nhân cụ thể | Suy luận sai API hoặc điều kiện đang chờ | Đọc stack trace và blocker/lock info |
| Coi state snapshot là trạng thái hiện tại mãi mãi | Hành động dựa trên dữ liệu đã lỗi thời | Xem snapshot là quan sát tức thời |
| Dùng getState để công bố kết quả worker | Không có happens-before | Dùng join, Future.get hoặc synchronizer |
| Coi thread dump là ảnh chụp nguyên tử toàn JVM | Ghép các trạng thái không cùng thời điểm | Lấy nhiều dump và đối chiếu thời gian |
| Dùng getCount hoặc state để điều phối logic | Race giữa kiểm tra và hành động | Dùng API đồng bộ có hợp đồng rõ ràng |
| Nghĩ ThreadMXBean tự sửa deadlock | Ứng dụng vẫn bị khóa | Dùng kết quả để chẩn đoán, sửa thiết kế khóa |
| Dùng một lần dump để kết luận starvation | Không có dữ liệu về tiến triển theo thời gian | So sánh nhiều mẫu, CPU time và latency |
| Giả định công cụ platform thread bao phủ virtual thread | Có thể bỏ sót thông tin trong runtime mới | Dùng công cụ JDK hỗ trợ virtual thread |

## 19. Bài tập thực hành

**Bài tập 1 — Quan sát state thay đổi.** Tạo thread chạy một công việc ngắn, lấy `getState()` nhiều lần trước và sau `start()`. Ghi nhận NEW, RUNNABLE và TERMINATED có thể chỉ xuất hiện trong một khoảng rất ngắn.

**Bài tập 2 — BLOCKED và WAITING.** Tạo một thread giữ intrinsic monitor và một thread chờ monitor đó. Sau đó thử với ReentrantLock. So sánh state và giải thích vì sao BLOCKED không đại diện mọi lock waiter.

**Bài tập 3 — Snapshot race.** Cho worker chờ CountDownLatch. Thread giám sát đọc state, sau đó mở latch ngay lập tức. Giải thích vì sao state vừa đọc có thể không còn đúng khi log được ghi.

**Bài tập 4 — getState so với join.** Tạo worker ghi kết quả. So sánh vòng lặp polling getState với join. Giải thích busy-wait và happens-before chỉ có ở giao thức join.

**Bài tập 5 — ThreadMXBean.** Lấy danh sách thread ID và ThreadInfo. Xử lý trường hợp ThreadInfo null vì thread đã kết thúc giữa hai lần truy vấn.

**Bài tập 6 — Nhiều thread dump.** Dùng jcmd lấy hai hoặc ba thread dump cách nhau một khoảng thời gian. So sánh stack và lock owner để phân biệt thread đang tiến triển với thread bị kẹt.

**Bài tập 7 — CPU time và state.** So sánh một thread tính toán liên tục với một thread chờ latch. Đọc state và CPU time để giải thích vì sao state đơn lẻ không đủ phân loại workload.

**Bài tập 8 — Chọn công cụ phối hợp.** Với yêu cầu chờ thread kết thúc, lấy kết quả task, chờ nhóm worker và chờ điều kiện dưới Lock, lần lượt chọn join, Future, CountDownLatch và Condition. Không dùng getState làm cơ chế đồng bộ.

## 20. Ghi nhớ

- `Thread.getState()` là snapshot phục vụ monitoring; state có thể thay đổi ngay sau khi đọc.
- Sáu state Java-level không phải lịch sử thực thi hoặc trạng thái chi tiết của hệ điều hành.
- RUNNABLE không chứng minh thread đang tiêu thụ CPU; BLOCKED chỉ mô tả chờ intrinsic monitor.
- WAITING và TIMED_WAITING có nhiều nguyên nhân; cần đọc stack trace và thông tin lock để hiểu thread đang chờ điều gì.
- Snapshot của từng thread và thread dump không phải transaction nguyên tử của toàn JVM.
- `getState()` và `isAlive()` không tạo happens-before, không công bố dữ liệu và không thay thế API phối hợp.
- Dùng `join()`, `Future.get()`, `CountDownLatch`, `Condition` hoặc synchronizer phù hợp để điều phối và bảo đảm visibility.
- Dùng ThreadMXBean, ThreadInfo, jcmd và JFR để chẩn đoán; kết hợp nhiều mẫu theo thời gian thay vì kết luận từ một snapshot.
- Kiểm tra capability và phiên bản JDK khi cần thông tin monitor/synchronizer hoặc chẩn đoán virtual thread.
- Chỉ xem state là tín hiệu quan sát; không dùng nó làm điều kiện điều khiển correctness của chương trình.

