# Thread.getStackTrace và Thread.getAllStackTraces

## 1. Bối cảnh và mục tiêu

Khi một ứng dụng Java bị treo, phản hồi chậm hoặc có nhiều worker không tiến triển, stack trace giúp xác định mỗi luồng đang thực thi phương thức nào và đang chờ ở đâu. Java cung cấp hai API trong `java.lang.Thread`:

- `getStackTrace()` lấy stack trace của một luồng cụ thể.
- `getAllStackTraces()` lấy snapshot stack trace của các platform thread đang sống trong JVM.

Hai API này được đưa vào Java 5 và vẫn hữu ích để chẩn đoán ứng dụng Java hiện đại. Tuy nhiên, chúng cung cấp ảnh chụp tại một thời điểm, không khóa luồng để tạo snapshot nhất quán cho toàn bộ chương trình và không phải cơ chế đồng bộ.

Một giới hạn cần nhớ khi vận hành JDK hiện đại: từ khi có virtual thread (Java 21+), `getAllStackTraces()` chỉ trả về platform thread và **không bao gồm virtual thread**. Muốn quan sát virtual thread ở quy mô lớn, cần dùng thread dump/JFR hoặc công cụ quan sát phù hợp.

Sau bài học, bạn có thể:

- Lấy stack trace của một luồng đã biết và diễn giải thứ tự stack frame.
- Thu thập snapshot stack trace của các platform thread đang sống.
- Kết hợp stack trace với `Thread.State` để tìm luồng bị chặn hoặc chờ.
- Hiểu giới hạn của snapshot, thread kết thúc trong lúc thu thập và stack frame bị lược bỏ.
- Phân biệt chẩn đoán bằng stack trace với phát hiện deadlock và đo hiệu năng.
- Chọn công cụ phù hợp khi ứng dụng dùng virtual thread.

## 2. Stack trace gồm những gì?

Stack trace là chuỗi các stack frame mô tả đường gọi phương thức của một luồng. Mỗi frame được biểu diễn bằng `StackTraceElement`.

Các thông tin có thể đọc từ một frame:

| Phương thức | Ý nghĩa |
| --- | --- |
| `getClassName()` | Tên lớp chứa phương thức. |
| `getMethodName()` | Tên phương thức. |
| `getFileName()` | Tên file nguồn nếu JVM có thông tin; có thể là `null`. |
| `getLineNumber()` | Dòng nguồn nếu có; giá trị âm biểu thị không có thông tin dòng. |
| `isNativeMethod()` | Cho biết frame đại diện cho phương thức native. |
| `toString()` | Biểu diễn frame dạng chuỗi để log. |

Phần tử đầu tiên của mảng là frame trên cùng (top frame), tức lời gọi phương thức gần thời điểm lấy stack trace nhất. Các phần tử tiếp theo đi dần về phía caller; phần tử cuối cùng là frame thấp nhất còn được cung cấp.

Ví dụ một chuỗi gọi:

~~~text
Thread.run()
  -> Worker.run()
     -> OrderService.process()
        -> PaymentClient.call()
           -> SocketInputStream.read()

Stack trace (top -> bottom):
0 SocketInputStream.read()
1 PaymentClient.call()
2 OrderService.process()
3 Worker.run()
4 Thread.run()
~~~

Stack trace cho biết luồng đang ở đâu trong đường gọi tại thời điểm lấy mẫu. Nó không trực tiếp cho biết nguyên nhân gốc của sự chậm trễ; cần đọc frame cùng thread state, log, metric và thông tin khóa.

## 3. Lấy stack trace của một luồng bằng getStackTrace()

Chữ ký:

~~~java
StackTraceElement[] getStackTrace()
~~~

Phương thức instance này trả về mảng frame của chính đối tượng `Thread` được gọi. Nó hữu ích khi ứng dụng đã giữ tham chiếu tới một worker hoặc thread đang được giám sát.

Ví dụ:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performWork();
    }
}, "order-worker");

worker.start();

StackTraceElement[] trace = worker.getStackTrace();
for (int i = 0; i < trace.length; i++) {
    System.out.println("#" + i + " " + trace[i]);
}
~~~

Trong ví dụ, stack trace có thể phản ánh `performWork()` hoặc một frame sâu hơn nếu worker đang chạy đúng lúc lấy mẫu. Vì worker chạy độc lập, kết quả phụ thuộc thời điểm gọi `getStackTrace()`.

### 3.1. Stack trace rỗng không luôn có nghĩa là lỗi

Theo hợp đồng API:

- Nếu thread chưa được start, mảng trả về rỗng.
- Nếu thread đã kết thúc, mảng trả về rỗng.
- Với thread đang sống, JVM có thể không cung cấp thông tin stack trong một số tình huống và được phép trả mảng rỗng.
- Một số JVM có thể lược bỏ một hoặc nhiều frame.

Do đó, không suy luận rằng một thread còn sống chắc chắn phải có ít nhất một frame. Khi nhận mảng rỗng, hãy kiểm tra thêm `getState()` và vòng đời thread.

### 3.2. Lấy stack của thread hiện tại

Có thể gọi:

~~~java
StackTraceElement[] current =
        Thread.currentThread().getStackTrace();
~~~

Stack trace này thường bao gồm chính lời gọi lấy stack và các frame của caller. Nếu chỉ muốn in stack của luồng hiện tại để chẩn đoán nhanh, `Thread.dumpStack()` cũng có thể in stack ra standard error; còn `getStackTrace()` phù hợp khi cần xử lý frame trong code.

Không gọi `getStackTrace()` liên tục trong đường xử lý request chỉ để ghi log từng bước. Thu thập stack có chi phí và có thể tạo lượng log lớn; chỉ lấy khi có điều kiện chẩn đoán hoặc lấy mẫu có kiểm soát.

## 4. Lấy snapshot của nhiều platform thread bằng getAllStackTraces()

Chữ ký:

~~~java
static Map<Thread, StackTraceElement[]> getAllStackTraces()
~~~

Phương thức static trả về map:

- Key là đối tượng `Thread`.
- Value là mảng `StackTraceElement[]` của thread tương ứng.
- Snapshot bao gồm các platform thread đang sống tại thời điểm thu thập.
- Không có cam kết thứ tự duyệt của map.

Ví dụ:

~~~java
import java.util.Map;

public class ThreadDumpDemo {
    public static void printPlatformThreadStacks() {
        Map<Thread, StackTraceElement[]> all =
                Thread.getAllStackTraces();

        for (Map.Entry<Thread, StackTraceElement[]> entry
                : all.entrySet()) {
            Thread thread = entry.getKey();
            StackTraceElement[] trace = entry.getValue();

            System.out.println(
                    "Thread name=" + thread.getName()
                    + ", state=" + thread.getState()
                    + ", daemon=" + thread.isDaemon());

            for (int i = 0; i < trace.length; i++) {
                System.out.println("    at " + trace[i]);
            }
        }
    }
}
~~~

Ví dụ trên dùng cú pháp Java 5 và không phụ thuộc vào thứ tự entry. Khi đọc kết quả, nên nhóm theo tên thread hoặc theo quy ước tên worker mà ứng dụng đã đặt.

### 4.1. Không giả định tên thread là duy nhất

Tên thread giúp đọc log dễ hơn nhưng không phải định danh duy nhất. Một thread pool có thể tái sử dụng tên hoặc nhiều thread được tạo cùng tên. Hãy đặt tên có quy ước rõ ràng, ví dụ `http-worker-1`, `http-worker-2`, `scheduler-refresh`, và kết hợp với thông tin khác của ứng dụng khi cần đối chiếu.

Không nên dùng `Thread.getId()` trong code mới chỉ để định danh: phương thức này đã deprecated trong JDK hiện đại. Từ Java 19, dùng `Thread.threadId()` khi cần ID thread; nếu cần tương thích Java 5, có thể dựa vào tên thread do ứng dụng đặt và không xem tên là duy nhất.

## 5. Snapshot không phải trạng thái đồng bộ của toàn JVM

`getAllStackTraces()` không dừng tất cả thread để chụp cùng một thời điểm. Trong lúc JVM thu thập:

- Các thread có thể tiếp tục chạy và chuyển sang frame khác.
- Stack trace của mỗi thread có thể được lấy ở những thời điểm hơi khác nhau.
- Một thread có thể kết thúc sau khi được đưa vào map; đối tượng `Thread` vẫn có thể xuất hiện trong snapshot.
- Stack trace có thể không có frame hoặc bị JVM lược bớt.

Vì vậy, không diễn giải một map trả về như ảnh chụp transaction nhất quán của toàn bộ ứng dụng. Nó là tập hợp các snapshot hữu ích để tìm dấu hiệu, chẳng hạn nhiều worker cùng chờ ở một điểm, nhưng cần xác minh bằng lần lấy mẫu khác hoặc công cụ chuyên sâu.

`getStackTrace()` trên một thread cụ thể cũng là snapshot. Khi bạn in frame ra log, thread có thể đã tiếp tục chạy hoặc kết thúc. Stack trace không giữ thread ở vị trí đó.

## 6. Kết hợp stack trace với Thread.State

`Thread.getState()` trả về một trong các trạng thái `Thread.State`. Trạng thái cũng chỉ là ảnh chụp tại thời điểm gọi:

| State | Ý nghĩa thực tế | Dấu hiệu cần xem trong stack |
| --- | --- | --- |
| `NEW` | Thread đã tạo nhưng chưa start. | Chưa có công việc được chạy. |
| `RUNNABLE` | Đang chạy trong JVM hoặc chờ tài nguyên hệ điều hành. | Xem frame đầu và đường gọi CPU/I/O; không đồng nghĩa chắc chắn đang dùng CPU. |
| `BLOCKED` | Đang chờ lấy intrinsic monitor để vào hoặc vào lại khối `synchronized`. | Tìm frame nơi luồng cố vào vùng synchronized. |
| `WAITING` | Đang chờ vô thời hạn một hành động từ thread khác. | Có thể đang ở `Object.wait()`, `Thread.join()` hoặc `LockSupport.park()`. |
| `TIMED_WAITING` | Đang chờ có thời hạn. | Có thể ở `Thread.sleep()`, timed wait/join hoặc timed park. |
| `TERMINATED` | Đã kết thúc. | Không còn stack đang thực thi; `getStackTrace()` trả mảng rỗng. |

### 6.1. BLOCKED không có nghĩa mọi loại lock đều hiển thị BLOCKED

`BLOCKED` là trạng thái chờ intrinsic monitor, thường liên quan tới `synchronized`. Khi chờ một `ReentrantLock` hoặc synchronizer dựa trên `LockSupport`, thread thường xuất hiện ở `WAITING` hoặc `TIMED_WAITING` với frame như `LockSupport.park()` và các frame của thư viện khóa.

Vì thế:

- Đừng kết luận không có tranh chấp lock chỉ vì không thấy `BLOCKED`.
- Đừng kết luận một thread `WAITING` đang lỗi; nó có thể chờ hợp lệ.
- Đọc stack frame để xác định đang chờ ở API nào và đối chiếu với thread sở hữu tài nguyên nếu có.

### 6.2. Ví dụ phân nhóm thread theo trạng thái

~~~java
import java.util.Map;

public class ThreadStateSummary {
    public static void printSummary() {
        Map<Thread, StackTraceElement[]> all =
                Thread.getAllStackTraces();

        for (Map.Entry<Thread, StackTraceElement[]> entry
                : all.entrySet()) {
            Thread thread = entry.getKey();
            System.out.println(
                    thread.getName() + " -> " + thread.getState()
                    + ", frames=" + entry.getValue().length);
        }
    }
}
~~~

Không dùng trạng thái vừa đọc làm điều kiện điều khiển thread khác. Ví dụ, `getState() == WAITING` không phải bằng chứng đủ để interrupt thread hoặc restart service; cần biết tác vụ đó có được kỳ vọng chờ hay không.

## 7. Tìm dấu hiệu thread pool bị nghẽn

Khi một dịch vụ phản hồi chậm, snapshot của platform thread có thể giúp tìm các mẫu phổ biến:

| Dấu hiệu | Stack thường gợi ý | Hướng điều tra |
| --- | --- | --- |
| Nhiều worker `BLOCKED` tại cùng vùng `synchronized` | Tranh chấp intrinsic monitor. | Tìm thread giữ monitor, rút ngắn critical section và kiểm tra thứ tự khóa. |
| Nhiều worker `WAITING` tại `LockSupport.park()` | Có thể đang chờ lock, queue hoặc executor. | Đọc frame caller để xác định synchronizer hoặc hàng đợi. |
| Nhiều worker `TIMED_WAITING` tại `Thread.sleep()` | Tác vụ đang ngủ hoặc dùng polling. | Kiểm tra polling interval và cơ chế đánh thức. |
| Nhiều worker cùng chờ socket/database I/O | Tài nguyên bên ngoài phản hồi chậm hoặc pool cạn. | Đối chiếu connection pool, timeout, latency và số request đang xử lý. |
| Một worker `RUNNABLE` lặp lại ở cùng đoạn tính toán | Có thể là vòng lặp tốn CPU hoặc thuật toán không tiến triển. | Lấy nhiều mẫu cách nhau một khoảng và dùng profiler/JFR để xác nhận. |

Một stack trace đơn lẻ không đủ để kết luận CPU cao hay deadlock. Hãy lấy nhiều mẫu cách nhau một khoảng phù hợp. Nếu cùng một thread liên tục ở cùng frame và CPU cao, đó là dấu hiệu mạnh hơn của vòng lặp hoặc xử lý tốn CPU.

## 8. Phát hiện deadlock: dùng ThreadMXBean khi cần kết luận

Stack trace có thể cho thấy thread đang chờ, nhưng không tự chứng minh chu trình deadlock. Với platform thread, API quản lý JVM cung cấp `ThreadMXBean` để tìm deadlock trên monitor và ownable synchronizer.

Ví dụ dùng API `findDeadlockedThreads()` (có từ Java 6):

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockCheck {
    public static void printDeadlocks() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();

        if (ids == null) {
            System.out.println("No platform-thread deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids);
        for (int i = 0; i < infos.length; i++) {
            if (infos[i] != null) {
                System.out.println(infos[i]);
            }
        }
    }
}
~~~

`findDeadlockedThreads()` phát hiện chu trình thread đang chờ monitor hoặc ownable synchronizer; `findMonitorDeadlockedThreads()` chỉ xét monitor. `ThreadMXBean` là công cụ bổ sung khi cần xác định deadlock, còn `getAllStackTraces()` hữu ích để xem đường gọi của các platform thread.

JVM có thể không hỗ trợ một số khả năng giám sát monitor hoặc ownable synchronizer; khi đó API có thể ném `UnsupportedOperationException`. Có thể kiểm tra hỗ trợ tương ứng bằng `isObjectMonitorUsageSupported()` và `isSynchronizerUsageSupported()` trước khi dùng các phép chẩn đoán cần thông tin đó.

Lưu ý: các phương thức thống kê/định danh thread của `ThreadMXBean` trong JDK hiện đại cũng tập trung vào platform thread; không xem chúng là cách liệt kê toàn bộ virtual thread.

## 9. Giới hạn quan trọng với virtual thread (Java 21+)

Virtual thread là một `Thread`, nhưng JVM có thể quản lý số lượng rất lớn virtual thread. Trong JDK hiện đại:

- `Thread.getStackTrace()` trên một tham chiếu `Thread` cụ thể có thể lấy stack trace của thread đó nếu JVM cung cấp thông tin.
- `Thread.getAllStackTraces()` chỉ trả stack trace của live platform thread; virtual thread không có trong map.
- `ThreadMXBean` cũng không cung cấp danh sách tất cả virtual thread.
- Tên virtual thread mặc định có thể là chuỗi rỗng nếu ứng dụng không đặt tên.

Vì vậy, khi ứng dụng dùng virtual thread, kết quả `getAllStackTraces()` không thể đại diện cho toàn bộ công việc đang chạy.

### 9.1. Dùng thread dump hiện đại để quan sát virtual thread

JDK cung cấp `jcmd` để ghi thread dump ra file, gồm platform thread và virtual thread:

~~~text
jcmd <PID> Thread.dump_to_file -format=text thread-dump.txt
~~~

Có thể dùng `-format=json` nếu công cụ phân tích tiếp theo cần dữ liệu có cấu trúc. Thực hiện lệnh với PID của JVM cần chẩn đoán và lưu file ở nơi có quyền truy cập phù hợp.

### 9.2. Dùng JDK Flight Recorder

JDK Flight Recorder (JFR) cung cấp sự kiện phục vụ quan sát vòng đời và hành vi virtual thread, ví dụ:

- `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd` để quan sát bắt đầu/kết thúc.
- `jdk.VirtualThreadPinned` để phát hiện virtual thread bị pin vào carrier thread lâu hơn ngưỡng cấu hình.
- `jdk.VirtualThreadSubmitFailed` để ghi nhận lỗi khi submit/unpark virtual thread.

Các sự kiện này giúp phân tích ứng dụng có nhiều virtual thread mà không dựa vào `getAllStackTraces()` như một danh sách đầy đủ.

## 10. Chi phí và nguyên tắc vận hành

Lấy stack trace cần JVM thu thập thông tin stack và tạo dữ liệu trả về. Với `getAllStackTraces()`, chi phí tăng theo số platform thread và số frame được thu thập. Không nên gọi liên tục ở tần suất cao trong đường xử lý nghiệp vụ.

Khuyến nghị:

1. Chỉ lấy stack khi có tín hiệu bất thường, theo lịch lấy mẫu có giới hạn hoặc theo yêu cầu chẩn đoán.
2. Khi nghi ngờ nghẽn, lấy nhiều snapshot cách nhau một khoảng để phân biệt chờ hợp lệ với trạng thái không tiến triển.
3. Đặt tên worker có quy ước để dễ nhóm stack trace.
4. Kết hợp state, stack frame, log, metric, thread dump và profiler thay vì kết luận từ một frame.
5. Giới hạn số lần thu thập và dung lượng log; không ghi stack của mọi thread vào mỗi request.
6. Kiểm soát quyền đọc và lưu thread dump vì tên lớp, tên phương thức, đường dẫn file và cấu trúc nội bộ có thể tiết lộ thông tin vận hành.

Stack trace không chứa giá trị biến cục bộ hay đối số phương thức theo cách thông thường. Nó cho biết vị trí gọi và thông tin frame mà JVM cung cấp; không dùng nó để suy ra nội dung dữ liệu nhạy cảm hoặc trạng thái nghiệp vụ chưa được log.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `getAllStackTraces()` chụp mọi thread cùng một thời điểm. | Mỗi stack là snapshot và có thể được lấy ở thời điểm khác nhau; thread vẫn tiếp tục chạy. |
| `getAllStackTraces()` trên JDK hiện đại bao gồm virtual thread. | API chỉ trả live platform thread; virtual thread bị loại khỏi map. |
| Mảng rỗng luôn có nghĩa thread bị lỗi. | Thread có thể chưa start, đã kết thúc hoặc JVM không cung cấp stack information. |
| `RUNNABLE` chắc chắn đang dùng CPU. | Nó cũng có thể đang chờ tài nguyên hệ điều hành. |
| `BLOCKED` bao gồm mọi loại lock. | `BLOCKED` mô tả chờ intrinsic monitor; `LockSupport`/explicit lock thường hiển thị WAITING hoặc TIMED_WAITING. |
| Stack trace chứng minh deadlock. | Cần phân tích chu trình chờ; dùng `ThreadMXBean.findDeadlockedThreads()` cho platform thread. |
| Thread name là duy nhất. | Tên có thể trùng; đặt quy ước tên và đối chiếu thêm ngữ cảnh. |
| Stack trace có thể dùng làm cơ chế đồng bộ. | Nó chỉ là dữ liệu chẩn đoán, không khóa thread hay bảo vệ trạng thái. |
| Thu thập toàn bộ stack liên tục không ảnh hưởng ứng dụng. | Việc lấy mẫu và cấp phát mảng có chi phí; cần giới hạn tần suất. |

## 12. Bài tập tự kiểm tra

**Câu 1.** `getStackTrace()` trả về phần tử đầu tiên đại diện cho vị trí nào?

**Đáp án:** Frame trên cùng, tức phương thức được gọi gần thời điểm lấy stack nhất.

**Câu 2.** Thread chưa start hoặc đã kết thúc thì `getStackTrace()` trả gì?

**Đáp án:** Mảng `StackTraceElement` rỗng.

**Câu 3.** `getAllStackTraces()` trả về kiểu dữ liệu nào?

**Đáp án:** `Map<Thread, StackTraceElement[]>`, với key là thread và value là mảng frame tương ứng.

**Câu 4.** Vì sao snapshot từ `getAllStackTraces()` không phải ảnh chụp đồng bộ của toàn JVM?

**Đáp án:** Thread có thể tiếp tục chạy trong lúc thu thập và stack của từng thread có thể được lấy tại thời điểm khác nhau.

**Câu 5.** Trên JDK có virtual thread, `getAllStackTraces()` có liệt kê chúng không?

**Đáp án:** Không. API chỉ trả live platform thread; dùng `jcmd` thread dump hoặc JFR để quan sát virtual thread.

**Câu 6.** `Thread.State.BLOCKED` mô tả tình huống nào?

**Đáp án:** Thread đang chờ lấy intrinsic monitor để vào hoặc vào lại vùng `synchronized`; không đại diện mọi loại explicit lock.

**Câu 7.** API nào phù hợp hơn khi cần kiểm tra deadlock trên platform thread?

**Đáp án:** `ThreadMXBean.findDeadlockedThreads()`; stack trace giúp xem thêm đường gọi của các thread liên quan.

**Câu 8.** Vì sao không nên gọi `getAllStackTraces()` ở mỗi request?

**Đáp án:** Việc thu thập stack và tạo mảng có chi phí theo số thread/frame, đồng thời tạo log lớn và có thể ảnh hưởng hiệu năng.

## Ghi nhớ

`Thread.getStackTrace()` lấy snapshot stack của một thread đã biết; `Thread.getAllStackTraces()` trả map snapshot cho các live platform thread. Frame đầu là vị trí gần nhất trong đường gọi, nhưng thread vẫn chạy trong lúc thu thập và JVM có thể lược bỏ frame hoặc trả mảng rỗng. Kết hợp stack với `Thread.State`, log và metric để điều tra; dùng `ThreadMXBean` khi cần phát hiện deadlock trên platform thread. Trên JDK hiện đại, `getAllStackTraces()` không bao gồm virtual thread; dùng `jcmd` thread dump hoặc JFR cho ứng dụng virtual-thread. Thu thập có kiểm soát và không coi stack snapshot là cơ chế đồng bộ.

### Tài liệu tham khảo

- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): `getStackTrace()`, `getAllStackTraces()`, `Thread.State` và phạm vi platform thread.
- [Java SE API — `StackTraceElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackTraceElement.html): thông tin của từng stack frame.
- [Java SE API — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread information và deadlock detection.
- [Oracle Java — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): quan sát virtual thread bằng JFR và `jcmd`.
