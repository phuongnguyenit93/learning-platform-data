# Quan sát luồng ảo bằng JFR và dạng thread dump được hỗ trợ

Virtual thread cho phép một ứng dụng tạo rất nhiều thread Java mà không cần giữ một platform thread riêng cho mỗi tác vụ trong suốt thời gian chờ. Khi virtual thread thực thi Java code, nó được mount lên một carrier thread (platform thread). Khi gặp một thao tác blocking mà JVM và thư viện hỗ trợ unmount, virtual thread có thể nhường carrier để carrier chạy virtual thread khác. Vì vậy, số virtual thread của ứng dụng có thể lớn hơn nhiều so với số carrier thread.

Đặc điểm này làm thay đổi cách quan sát runtime. Thread dump truyền thống tập trung vào platform thread và không phải lúc nào cũng liệt kê đầy đủ virtual thread. JDK hỗ trợ virtual thread cung cấp dạng thread dump JSON qua `jcmd Thread.dump_to_file`; Java Flight Recorder (JFR) cung cấp các event để quan sát vòng đời virtual thread, pinning và một số hoạt động liên quan đến scheduler. Cần kết hợp hai công cụ: JFR cho timeline và hành vi theo thời gian, JSON thread dump cho snapshot stack của các virtual thread tại một thời điểm.

Bài học này trình bày cách thu thập và đọc hai loại dữ liệu đó, cách phân biệt virtual thread với carrier thread, cách nhận biết pinning theo phiên bản JDK và quy trình điều tra khi ứng dụng có nhiều virtual thread nhưng throughput hoặc latency không như mong đợi.

## 1. Mô hình thực thi virtual thread

### 1.1 Virtual thread và platform thread

Platform thread thường gắn với một OS thread trong phần lớn vòng đời. Virtual thread là thread Java được JVM lập lịch trên một tập carrier platform thread. Khi virtual thread thực hiện Java code, nó chạy trên carrier; khi nó unmount, carrier có thể tiếp tục thực thi virtual thread khác.

```mermaid
flowchart TD
    A[Virtual thread task A] --> M[Mount lên carrier]
    B[Virtual thread task B] --> M2[Mount lên carrier]
    M --> C[Carrier platform thread 1]
    M2 --> D[Carrier platform thread 2]
    C --> E{Task A có blocking hỗ trợ unmount?}
    E -- Có --> F[Unmount A, giải phóng carrier]
    F --> G[Carrier chạy virtual thread khác]
    E -- Không / bị pin --> H[Carrier tiếp tục bị chiếm dụng]
```

Virtual thread giữ identity Java của riêng nó xuyên suốt các lần mount/unmount. Carrier thread có thể thay đổi giữa các lần tiếp tục; không nên dựa vào thread affinity hoặc giả định một virtual thread luôn chạy trên cùng platform thread.

### 1.2 Mount và unmount

- **Mount:** JVM gắn virtual thread đang chạy vào một carrier thread để thực thi Java code.
- **Unmount:** JVM tách virtual thread khỏi carrier khi virtual thread nhường quyền thực thi theo cơ chế được hỗ trợ.
- **Carrier thread:** platform thread thực sự được scheduler dùng để chạy virtual thread.
- **Scheduler:** thành phần runtime phân phối virtual thread runnable lên carrier threads.

Các thao tác chờ như nhiều API I/O của JDK, `LockSupport.park()` hoặc `Thread.sleep()` có thể cho phép virtual thread unmount. Không phải mọi lời gọi blocking đều có thể unmount; native/foreign calls và một số trạng thái đặc biệt có thể giữ virtual thread gắn với carrier.

### 1.3 Vì sao cần công cụ quan sát riêng?

Một server có thể có hàng chục nghìn hoặc nhiều hơn virtual thread đang chờ I/O, nhưng chỉ có một nhóm nhỏ carrier thread. Nếu chỉ xem thread dump truyền thống hoặc số liệu platform thread, ta có thể thấy ít thread và bỏ lỡ số lượng virtual thread đang chờ.

Các API/tiện ích vốn được thiết kế trước virtual thread cũng có giới hạn:

- Thread dump truyền thống không phải nguồn đầy đủ để liệt kê mọi virtual thread.
- `ThreadMXBean` chủ yếu quản lý và thống kê platform thread, không phải công cụ kiểm kê toàn bộ virtual thread.
- `Thread.getAllStackTraces()` không cung cấp danh sách đầy đủ virtual thread.
- Số carrier thread không đại diện cho số tác vụ virtual thread đang tồn tại.

Để quan sát virtual thread, hãy dùng JFR và JSON thread dump được hỗ trợ bởi JDK phù hợp.

## 2. Java Flight Recorder cho virtual thread

### 2.1 JFR là gì?

Java Flight Recorder là hệ thống ghi sự kiện trong JVM. JFR lưu các event có timestamp và metadata, ví dụ compilation, GC, thread state, allocation, lock contention và các event liên quan virtual thread. Recording có thể chạy trong một khoảng thời gian ngắn hoặc kéo dài tùy cấu hình.

JFR phù hợp để trả lời các câu hỏi theo thời gian:

- Ứng dụng tạo và kết thúc virtual thread với tốc độ nào?
- Có virtual thread nào bị pin khi thực hiện thao tác blocking không?
- Pinning xảy ra ở stack trace nào và kéo dài bao lâu?
- Sự kiện virtual thread có trùng với latency spike, CPU tăng hoặc scheduler pressure không?
- Tình trạng thread thay đổi thế nào trước, trong và sau sự cố?

JFR không tự động giải thích nguyên nhân nghiệp vụ của mỗi thread. Cần đối chiếu event, stack trace, tên thread, application log và workload.

### 2.2 Các event virtual thread thường gặp

Các JDK có hỗ trợ virtual thread cung cấp một số event quan trọng:

| JFR event | Ý nghĩa khái quát | Câu hỏi điều tra |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread bắt đầu chạy. | Có bao nhiêu task/thread được tạo? Tốc độ tạo có bất thường không? |
| `jdk.VirtualThreadEnd` | Virtual thread kết thúc. | Thread/task có hoàn tất hay tồn tại quá lâu? |
| `jdk.VirtualThreadPinned` | Virtual thread bị pin trong một khoảng thời gian được cấu hình. | Thread bị pin ở stack nào, trong thao tác nào và trong bao lâu? |
| `jdk.VirtualThreadSubmitFailed` | Việc submit virtual thread vào scheduler thất bại. | Scheduler/runtime có gặp lỗi submit hoặc trạng thái shutdown không? |

Event và field có thể thay đổi theo JDK. Một số phiên bản mới có thêm event phục vụ quan sát mount/unmount hoặc scheduler; chỉ sử dụng event thực sự có trong runtime đang chạy. Lệnh `jfr metadata` cho biết danh sách event và schema của recording/JDK hiện tại.

### 2.3 Start/end event và event volume

Virtual thread được thiết kế để tạo nhiều thread nhẹ. Nếu ứng dụng tạo hàng triệu task ngắn, `VirtualThreadStart` và `VirtualThreadEnd` có thể phát sinh với tần suất cao. Ghi mọi event với stack trace đầy đủ có thể làm recording lớn và tăng overhead.

Khi bật JFR:

- Chọn thời lượng recording phù hợp với sự cố.
- Chỉ bật event và stack trace cần thiết.
- Xem xét lọc theo event threshold nếu có.
- Tránh giữ recording chi tiết quá lâu khi event rate rất cao.
- Kiểm tra dung lượng file và tác động của recording trong workload đại diện.

### 2.4 Pinning event và threshold

`jdk.VirtualThreadPinned` ghi nhận tình huống virtual thread bị pin khi nó thực hiện một thao tác có thể blocking. Event thường được điều khiển bằng threshold; các lần pin ngắn hơn threshold có thể không xuất hiện. Threshold mặc định và trạng thái enable phụ thuộc JDK/JFR configuration.

Nếu cần điều tra pinning ngắn, có thể tạo cấu hình JFR riêng để bật event và giảm threshold, nhưng cần cân nhắc event volume. Trong JDK Mission Control (JMC), có thể xem thời điểm, duration và stack trace của các event đã được ghi.

Không thấy `VirtualThreadPinned` trong recording không chứng minh ứng dụng không có vấn đề về scheduler hoặc blocking. Có thể event chưa được bật, threshold quá cao, thời gian recording không trùng sự cố hoặc nguyên nhân không phải pinning.

## 3. Ghi JFR cho một ứng dụng đang chạy

### 3.1 Bắt đầu recording bằng jcmd

Với JDK hỗ trợ JFR, tìm PID của ứng dụng rồi chạy:

```bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=60s filename=virtual-threads.jfr
```

Lệnh bắt đầu recording tên `virtual-threads`, dùng cấu hình `profile`, tự dừng sau 60 giây và ghi ra file `virtual-threads.jfr`. Cú pháp/setting có thể khác theo JDK; xem trợ giúp của tiến trình:

```bash
jcmd <pid> help JFR.start
```

Nếu cần ghi thủ công và dừng sau khi đã thu thập đủ dữ liệu:

```bash
jcmd <pid> JFR.start name=virtual-threads settings=profile filename=virtual-threads.jfr
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=virtual-threads filename=virtual-threads.jfr
jcmd <pid> JFR.stop name=virtual-threads
```

Kiểm tra cú pháp `JFR.dump` và `JFR.stop` theo JDK đang dùng. Không nên vừa ghi recording tự động có `duration` vừa giả định recording còn chạy sau thời điểm hết hạn.

### 3.2 Bắt đầu recording khi khởi động ứng dụng

Có thể dùng startup option:

```bash
java -XX:StartFlightRecording=name=virtual-threads,settings=profile,filename=virtual-threads.jfr,dumponexit=true -jar app.jar
```

Đây là lựa chọn hữu ích khi cần quan sát startup, warmup hoặc một sự cố xảy ra ngay khi ứng dụng khởi động. Với production, nên quản lý recording theo chính sách vận hành và giới hạn dung lượng.

### 3.3 Xem summary và metadata

Sau khi có file:

```bash
jfr summary virtual-threads.jfr
jfr metadata virtual-threads.jfr
```

`summary` cho biết thời lượng recording và số lượng event. `metadata` cho biết event nào tồn tại cùng các field được ghi. Đây là bước cần thiết trước khi viết lệnh lọc event vì event list có thể khác giữa JDK.

### 3.4 In event virtual thread

Với runtime có các event cơ bản:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-threads.jfr
```

Chỉ định event giúp output gọn hơn so với in toàn bộ recording. Có thể lọc sâu hơn bằng JMC hoặc công cụ xử lý JFR phù hợp. Không nên giả định mọi event đều có cùng field hoặc stack trace trong mọi cấu hình.

## 4. Tạo cấu hình JFR tập trung vào pinning

### 4.1 Vì sao cần cấu hình riêng?

Cấu hình `profile` được thiết kế để thu thập nhiều loại thông tin hiệu năng nói chung. Với một bài điều tra pinning cụ thể, có thể cần bảo đảm `jdk.VirtualThreadPinned` được bật và đặt threshold phù hợp.

Một cấu hình tùy chỉnh có thể được tạo từ cấu hình có sẵn bằng công cụ `jfr configure` (cú pháp chi tiết tùy JDK):

```bash
jfr configure --input profile.jfc --output virtual-threads.jfc jdk.VirtualThreadPinned#enabled=true jdk.VirtualThreadPinned#threshold=10ms
```

Nếu JDK không chấp nhận option hoặc event name, hãy xem `jfr configure --help` và `jfr metadata` của runtime đó. Không sao chép cấu hình của một JDK khác mà không kiểm tra schema.

### 4.2 Chọn threshold

Threshold thấp hơn giúp ghi nhận nhiều pin event ngắn hơn nhưng tăng event volume. Threshold cao hơn chỉ giữ những lần pin dài, hữu ích khi tìm pause/latency nghiêm trọng nhưng có thể bỏ qua nhiều lần pin nhỏ lặp lại.

Chọn threshold theo câu hỏi:

- Điều tra một lần pin rất dài: dùng threshold cao hơn để giảm noise.
- Điều tra nhiều lần pin ngắn gây cạn carrier: giảm threshold trong một recording có thời lượng giới hạn.
- So sánh trước/sau thay đổi: giữ nguyên threshold và recording settings giữa các lần đo.

### 4.3 Đọc stack trace của pin event

Stack trace thường cho biết virtual thread đang ở đâu khi bị pin. Tập trung vào:

- Native method hoặc foreign-function call.
- Đường gọi blocking nằm trong vùng giữ monitor.
- Framework hoặc thư viện gọi native code bên dưới.
- Đoạn code giữ lock trong lúc thực hiện I/O hoặc chờ dài.

Stack trace cho biết vị trí xảy ra, nhưng cần đọc call chain để tìm nguyên nhân gốc. Một method ứng dụng có thể chỉ là caller của thư viện đang giữ virtual thread pinned.

## 5. Pinning và khác biệt giữa các phiên bản JDK

### 5.1 Pinning là gì?

Virtual thread bị **pinned** khi nó không thể unmount khỏi carrier trong một khoảng thực thi nhất định. Nếu virtual thread bị blocking trong lúc pinned, carrier thread cũng bị giữ lại thay vì được trả về scheduler để chạy virtual thread khác.

Pinning kéo dài có thể làm giảm số carrier sẵn sàng, tăng hàng đợi runnable và làm latency tăng. Một vài pin event ngắn không nhất thiết là sự cố; cần xem duration, tần suất, số carrier và workload.

### 5.2 JDK 21 đến JDK 23

Trong các phiên bản đầu của virtual threads (JDK 21–23), một tình huống phổ biến gây pinning là virtual thread thực hiện blocking trong khi đang giữ intrinsic monitor, ví dụ bên trong `synchronized` method hoặc block. Native method cũng có thể pin virtual thread.

Ví dụ:

```java
private final Object lock = new Object();

void callRemoteService() {
    synchronized (lock) {
        // Giả sử lời gọi này block lâu.
        blockingOperation();
    }
}
```

Trên JDK 21–23, nếu `blockingOperation()` thực sự block trong lúc virtual thread giữ monitor, virtual thread có thể bị pin lên carrier. Điều này đặc biệt bất lợi nếu critical section chứa network I/O hoặc chờ lâu.

### 5.3 JDK 24 trở lên và JEP 491

JEP 491, được triển khai trong JDK 24, thay đổi cách virtual thread tương tác với intrinsic monitor: virtual thread không còn bị pin chỉ vì nó block trong `synchronized` method hoặc block. Điều này loại bỏ một nguồn pinning phổ biến của JDK 21–23.

Native method và foreign-function call vẫn có thể pin virtual thread vì JVM không thể luôn tách virtual thread khỏi carrier trong khi native code đang sử dụng trạng thái thread đó. Vì vậy, trên JDK 24+, vẫn cần quan sát `jdk.VirtualThreadPinned` và điều tra native/foreign call hoặc các trường hợp đặc biệt.

Việc JDK 24 giảm pinning trong synchronized không có nghĩa giữ monitor trong lúc I/O trở nên miễn phí. Thread khác vẫn không thể lấy monitor đó cho đến khi critical section kết thúc; lock contention ở cấp ứng dụng vẫn có thể xảy ra dù carrier được giải phóng.

### 5.4 Cách diễn giải pin event theo JDK

| Runtime | Điều cần chú ý |
|---|---|
| JDK 21–23 | Blocking trong `synchronized` có thể pin; native method cũng có thể pin. |
| JDK 24+ | JEP 491 loại bỏ pinning do blocking khi giữ intrinsic monitor; native/foreign call vẫn cần chú ý. |
| JDK khác hoặc vendor build | Xác nhận release, backport và event support của runtime cụ thể. |

Không nên áp dụng khuyến nghị “loại bỏ synchronized khỏi mọi đường blocking” cho mọi JDK như một quy tắc bất biến. Hãy xác định phiên bản runtime, đo pin event và vẫn giữ critical section ngắn để tránh contention thông thường.

## 6. Thread dump JSON cho virtual thread

### 6.1 Vì sao cần định dạng được hỗ trợ?

Thread dump truyền thống được thiết kế chủ yếu quanh platform thread. Khi ứng dụng dùng hàng nghìn hoặc hàng triệu virtual thread, dạng dump cũ không phải cách đầy đủ để xem mọi virtual thread.

JDK 21 trở lên cung cấp lệnh `jcmd Thread.dump_to_file` với định dạng JSON dành cho việc quan sát thread, bao gồm virtual thread. Dùng JSON khi mục tiêu là lấy snapshot của virtual thread và xử lý bằng công cụ.

### 6.2 Tạo JSON thread dump

```bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

Kiểm tra trợ giúp của đúng tiến trình nếu cú pháp thay đổi:

```bash
jcmd <pid> help Thread.dump_to_file
```

Lệnh tạo một snapshot thread dump vào file. Với ứng dụng có số lượng virtual thread rất lớn, file có thể rất lớn và thao tác thu thập có thể tốn thời gian; hãy chọn thời điểm và nơi lưu có đủ dung lượng.

### 6.3 Nội dung JSON

JSON dump có thể được xử lý bởi script hoặc công cụ hỗ trợ để phân nhóm thread theo trạng thái và stack trace. Cấu trúc JSON/field cụ thể phụ thuộc JDK; hãy đọc output hoặc tài liệu runtime thay vì giả định schema cố định.

Thông tin hữu ích để điều tra gồm:

- Tên hoặc định danh thread.
- Thread là virtual hay platform theo schema dump.
- Trạng thái thread tại thời điểm snapshot.
- Stack trace cho biết thread đang chạy hoặc chờ ở đâu.
- Quan hệ/metadata carrier nếu runtime và định dạng cung cấp.

Không nên giả định JSON dump luôn có đầy đủ thông tin monitor ownership, locked synchronizer hoặc mọi metadata mà `jcmd Thread.print -l` cung cấp cho platform thread. Dạng JSON được thiết kế để hỗ trợ số lượng lớn virtual thread; mục tiêu và mức chi tiết khác với dump truyền thống.

### 6.4 JSON dump là snapshot, không phải timeline

Thread dump cho biết trạng thái gần như tại thời điểm lấy dump. Nó không cho biết một virtual thread đã chờ bao lâu, nó đã mount/unmount bao nhiêu lần hoặc sự kiện nào xảy ra trước đó.

Để có timeline, dùng JFR. Để hiểu trạng thái cụ thể tại thời điểm sự cố, dùng JSON thread dump. Hai nguồn bổ sung cho nhau.

## 7. Thread dump truyền thống và các API không bao phủ virtual thread

### 7.1 `jcmd Thread.print` và `jstack`

Các lệnh truyền thống vẫn hữu ích để xem platform thread, carrier thread, VM thread, monitor contention và stack trace:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Tuy nhiên, không dùng chúng làm nguồn duy nhất để kiểm kê toàn bộ virtual thread. Dạng dump truyền thống không liệt kê đầy đủ virtual thread như JSON dump được hỗ trợ.

### 7.2 ThreadMXBean

`ThreadMXBean` vẫn hữu ích để theo dõi platform thread, CPU time và một số thông tin monitor/synchronizer tùy implementation. Nó không phải công cụ thống kê đầy đủ virtual thread. Vì thế, số thread từ `ThreadMXBean` không nên được báo cáo như tổng số thread Java khi ứng dụng sử dụng virtual thread.

### 7.3 `Thread.getAllStackTraces()`

API này không cung cấp snapshot đầy đủ của virtual thread. Nếu cần quan sát virtual thread, hãy dùng JSON dump qua `jcmd` hoặc JFR thay vì dựa vào `Thread.getAllStackTraces()`.

### 7.4 Nên dùng loại dump nào?

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Virtual thread nào đang chờ và stack của chúng là gì? | `jcmd Thread.dump_to_file -format=json`. |
| Carrier/platform thread nào đang chạy hoặc bị block trên monitor? | `jcmd Thread.print -l` hoặc `jstack -l`. |
| Pinning xảy ra lúc nào, duration và stack nào? | JFR `jdk.VirtualThreadPinned`. |
| Virtual thread bắt đầu/kết thúc với tần suất nào? | JFR `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd`. |
| Scheduler hoặc runtime có lỗi submit? | JFR `jdk.VirtualThreadSubmitFailed` nếu event được hỗ trợ. |
| Tổng số task virtual thread đang hoạt động theo nghiệp vụ? | Application metrics/counter do ứng dụng quản lý; không suy từ platform thread count. |

## 8. Thực hành: ứng dụng tạo nhiều virtual thread

### 8.1 Ví dụ workload I/O-bound

Ví dụ sau tạo một virtual thread cho mỗi tác vụ. Các task chờ bằng `Thread.sleep()` để mô phỏng thời gian chờ; ứng dụng thực tế có thể chờ network/database I/O bằng API hỗ trợ virtual thread.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadWorkload {
    public static void main(String[] args) throws InterruptedException {
        int taskCount = 10_000;

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < taskCount; i++) {
                int taskId = i;
                executor.submit(() -> {
                    try {
                        Thread.sleep(200);
                        if (taskId % 1_000 == 0) {
                            System.out.println("completed " + taskId);
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });
            }
        }
    }
}
```

`newVirtualThreadPerTaskExecutor()` tạo một virtual thread cho mỗi task được submit. Ví dụ này cố ý dùng số lượng task hữu hạn; trong production vẫn cần giới hạn tài nguyên downstream như connection pool, request rate và queue. Virtual thread rẻ hơn platform thread nhưng không làm database, remote service hoặc file descriptor trở nên vô hạn.

### 8.2 Chạy ứng dụng và ghi JFR

Biên dịch/chạy trên JDK hỗ trợ virtual thread, ví dụ JDK 21 trở lên:

```bash
javac VirtualThreadWorkload.java
java VirtualThreadWorkload
```

Để quan sát ứng dụng đang chạy lâu, chạy nó ở một terminal và bắt đầu recording từ terminal khác:

```bash
jcmd <pid> JFR.start name=vt settings=profile duration=60s filename=vt.jfr
```

Sau recording, xem summary và event:

```bash
jfr summary vt.jfr
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned vt.jfr
```

Trong workload chỉ dùng `Thread.sleep()` và không giữ monitor, không nên mong đợi pinning event chỉ vì có nhiều virtual thread. Mục tiêu là xác nhận start/end và xem hoạt động theo thời gian.

### 8.3 Lấy JSON thread dump khi workload đang chạy

Trong lúc ứng dụng có nhiều task đang chờ:

```bash
jcmd <pid> Thread.dump_to_file -format=json vt-threads.json
```

Mở file bằng JSON viewer hoặc công cụ hỗ trợ. Tìm virtual thread ở trạng thái chờ, nhóm stack trace lặp lại và các task đang chạy. Nếu ứng dụng đã hoàn thành toàn bộ task trước khi dump, snapshot có thể không còn virtual thread cần quan sát; hãy lấy dump trong thời gian workload còn hoạt động.

## 9. Thực hành: nhận diện pinning

### 9.1 Minh họa vùng synchronized có blocking

```java
final class PinnedExample {
    private final Object lock = new Object();

    void runTask() {
        synchronized (lock) {
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Trên JDK 21–23, virtual thread block trong lúc giữ monitor có thể bị pin. Trên JDK 24 trở lên, JEP 491 cho phép virtual thread unmount khi block trong intrinsic monitor; tuy nhiên monitor vẫn bị giữ trong lúc sleep nên thread khác vẫn có thể bị chặn khi cần `lock`.

Ví dụ này dùng `sleep()` để làm rõ khác biệt phiên bản, không phải khuyến nghị đặt sleep hoặc I/O trong critical section. Trong code thực tế, nên giữ vùng synchronized ngắn và tránh thực hiện I/O khi đang giữ monitor.

### 9.2 Native/foreign call

Native method hoặc foreign-function call có thể giữ virtual thread gắn với carrier vì JVM không thể luôn tách thread khỏi trạng thái native đang hoạt động. Nếu JFR cho thấy `VirtualThreadPinned`, xem stack trace để tìm native boundary hoặc thư viện gọi native bên dưới.

### 9.3 Đọc pinning event

Khi JFR ghi `jdk.VirtualThreadPinned`, xem:

- Thời điểm và duration của event.
- Stack trace của virtual thread.
- Tên/định danh thread và task nghiệp vụ liên quan nếu được ghi.
- Số event trong một khoảng thời gian, không chỉ một event riêng lẻ.
- Sự tương quan với CPU, request latency, carrier availability và scheduler activity.

Một event pin dài có thể là nguyên nhân đáng chú ý; nhiều event ngắn có thể cộng dồn thành carrier pressure. Cần xem tỷ lệ so với tổng task và thời gian hoạt động.

## 10. Đọc JFR bằng JDK Mission Control

JDK Mission Control (JMC) có thể mở file `.jfr` và trình bày event theo timeline, bảng, histogram và stack trace. Khi điều tra virtual thread:

1. Mở recording trong JMC.
2. Xác nhận khoảng thời gian recording bao phủ sự cố.
3. Tìm nhóm event virtual thread nếu JDK/recording có hỗ trợ.
4. Xem start/end rate để nhận biết task creation burst hoặc task kéo dài.
5. Xem `VirtualThreadPinned` và stack trace; nhóm theo method hoặc package nếu công cụ hỗ trợ.
6. Đối chiếu CPU usage, thread state, GC pause và monitor contention.
7. So sánh các khoảng thời gian bình thường và bất thường.

JMC hiển thị những event thực sự được ghi. Nếu một tab hoặc event type không xuất hiện, kiểm tra `jfr metadata`, recording settings và phiên bản JDK trước khi kết luận runtime không hỗ trợ.

## 11. Phân tích số lượng virtual thread và carrier thread

### 11.1 Không so sánh hai con số như cùng một đại lượng

Virtual thread là đơn vị concurrency ở tầng Java; carrier là tài nguyên thực thi platform thread. Ví dụ 50.000 virtual thread có thể chỉ cần một số lượng carrier nhỏ hơn nhiều nếu phần lớn đang chờ I/O có thể unmount.

Một số liệu platform thread thấp không chứng minh ứng dụng chỉ có ít tác vụ. Ngược lại, số virtual thread lớn không tự động là lỗi nếu chúng chủ yếu chờ và có giới hạn hợp lý ở tài nguyên downstream.

### 11.2 Điều gì gây áp lực lên carrier?

- Virtual thread bị pin trong lúc blocking.
- Công việc CPU-bound chiếm carrier trong thời gian dài.
- Native/foreign call chạy lâu và giữ carrier.
- Scheduler không có đủ carrier khả dụng cho runnable virtual thread.
- Tác vụ blocking không dùng API có khả năng unmount.

Virtual thread giúp mô hình hóa concurrency thuận tiện, nhưng không làm tăng số core CPU. Công việc CPU-bound vẫn bị giới hạn bởi năng lực xử lý thực tế.

### 11.3 Giới hạn tài nguyên downstream

Nếu mỗi virtual thread mở một database connection hoặc gọi remote service đồng thời, hệ thống có thể vượt quá khả năng của database/service. Hãy dùng semaphore, connection pool, rate limiter hoặc bounded resource pool để giới hạn concurrency tại tài nguyên thực sự cần giới hạn.

Đừng dùng một fixed thread pool lớn chỉ để giới hạn số virtual thread. Virtual thread có thể tồn tại nhiều, trong khi concurrency của database/remote call nên được giới hạn bằng abstraction biểu đạt đúng tài nguyên đó.

## 12. Quy trình điều tra sự cố virtual thread

1. Ghi lại JDK vendor, version, flags và runtime environment.
2. Xác định triệu chứng: latency tăng, throughput giảm, carrier bận, task không hoàn tất hay native call kéo dài.
3. Bắt đầu JFR recording bao phủ khoảng thời gian sự cố; bật event virtual thread cần thiết.
4. Dùng `jfr summary` và `jfr metadata` xác nhận event đã được ghi và schema có hỗ trợ.
5. Phân tích `VirtualThreadStart`/`End` để hiểu task creation rate và thread lifetime.
6. Phân tích `VirtualThreadPinned` cùng stack trace, duration và JDK version.
7. Lấy JSON thread dump bằng `jcmd <pid> Thread.dump_to_file -format=json ...` khi sự cố đang diễn ra.
8. Lấy thêm thread dump truyền thống để quan sát carrier/platform thread, VM thread và monitor contention.
9. Đối chiếu JFR, JSON dump, classic dump, application metrics và downstream pool metrics.
10. Sửa nguyên nhân cụ thể: native blocking, pinning, CPU-bound work, lock contention hoặc giới hạn downstream; sau đó đo lại.

## 13. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| `jstack` luôn hiển thị mọi virtual thread. | Thread dump truyền thống không phải nguồn đầy đủ; dùng JSON dump qua `jcmd` trên JDK hỗ trợ. |
| `ThreadMXBean` cho biết tổng số virtual thread. | API này chủ yếu thống kê platform thread. |
| Carrier thread count bằng virtual thread count. | Nhiều virtual thread có thể được multiplex trên một nhóm carrier. |
| Mọi blocking operation đều unmount virtual thread. | Native/foreign calls và một số trạng thái có thể pin; khả năng unmount phụ thuộc API/runtime. |
| `synchronized` luôn pin virtual thread trên mọi JDK. | JDK 24 với JEP 491 loại bỏ pinning chỉ do blocking trong intrinsic monitor. |
| JDK 24 loại bỏ mọi pinning. | Native/foreign calls và trường hợp đặc biệt vẫn có thể pin. |
| Không có `VirtualThreadPinned` nghĩa là không có vấn đề. | Event có thể chưa bật, threshold cao hoặc nguyên nhân nằm ở CPU/scheduler/downstream. |
| JFR chỉ cho biết snapshot hiện tại. | JFR ghi timeline sự kiện; thread dump mới là snapshot stack. |
| JSON thread dump có đầy đủ mọi thông tin monitor của classic dump. | Hai định dạng phục vụ mục đích khác nhau; JSON tập trung vào số lượng virtual thread và không nên giả định có đủ lock metadata. |
| Virtual thread rẻ nên có thể tạo concurrency vô hạn. | Database, remote service, CPU, file descriptor và memory vẫn có giới hạn. |

## 14. Checklist thu thập dữ liệu

| Cần biết | Thu thập |
|---|---|
| Phiên bản và tính năng runtime | `java -version`, JVM flags, vendor/build. |
| Virtual thread lifecycle | JFR `VirtualThreadStart` và `VirtualThreadEnd`. |
| Pinning | JFR `VirtualThreadPinned`, threshold và stack trace. |
| Lỗi submit | JFR `VirtualThreadSubmitFailed` nếu runtime hỗ trợ. |
| Snapshot tất cả virtual thread | `jcmd <pid> Thread.dump_to_file -format=json <file>`. |
| Carrier/platform thread | `jcmd <pid> Thread.print -l` hoặc `jstack -l`. |
| Event/schema thực tế | `jfr summary` và `jfr metadata`. |
| Tác động ứng dụng | Request latency, throughput, queue depth, CPU và downstream pool metrics. |

## 15. Những điểm cần ghi nhớ

- Virtual thread được mount lên carrier để chạy Java code và có thể unmount khi blocking operation hỗ trợ điều đó.
- Carrier thread là platform thread; số carrier không đại diện cho số virtual thread hoặc số task đang tồn tại.
- JFR cung cấp event lifecycle như `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd`, cùng event pinning và submit failure trên JDK hỗ trợ.
- `jdk.VirtualThreadPinned` có threshold/configuration; không thấy event không chứng minh không có pinning.
- JDK 21–23 có thể pin virtual thread khi blocking trong intrinsic monitor; JDK 24 với JEP 491 bỏ pinning do monitor blocking, nhưng native/foreign calls vẫn có thể pin.
- JDK 21+ cung cấp `jcmd <pid> Thread.dump_to_file -format=json ...` để lấy thread dump có hỗ trợ virtual thread.
- `jcmd Thread.print`, `jstack`, `ThreadMXBean` và `Thread.getAllStackTraces()` không phải nguồn đầy đủ để liệt kê virtual thread.
- JSON thread dump là snapshot; JFR là timeline. Dùng cả hai khi cần biết trạng thái và lịch sử.
- Kiểm tra event/schema bằng `jfr metadata`; event availability và field có thể thay đổi theo JDK.
- JFR start/end event có thể tạo event volume lớn trong workload task ngắn; cấu hình recording có chọn lọc.
- Virtual thread không làm tăng CPU core hoặc giới hạn tài nguyên downstream; vẫn cần rate limit, semaphore và connection pool.

Khi điều tra ứng dụng dùng virtual thread, trước hết xác định đúng JDK và dùng đúng công cụ cho từng câu hỏi. JFR cho biết virtual thread được tạo, kết thúc hoặc bị pin khi nào; JSON thread dump cho thấy virtual thread nào đang chạy hay chờ tại snapshot; thread dump truyền thống giúp quan sát carrier và platform thread. Ghép các nguồn này với latency và metric downstream sẽ cho thấy vấn đề nằm ở pinning, CPU, scheduler hay tài nguyên mà tác vụ đang chờ.
