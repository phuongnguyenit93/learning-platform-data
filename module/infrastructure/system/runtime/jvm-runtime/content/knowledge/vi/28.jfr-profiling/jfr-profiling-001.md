# Java Flight Recorder và mô hình ghi nhận sự kiện runtime

## 1. Java Flight Recorder là gì?

**Java Flight Recorder (JFR)** là hệ thống ghi nhận sự kiện được tích hợp trong JVM. Nó thu thập dữ liệu về hoạt động của runtime và ứng dụng trong một khoảng thời gian, sau đó lưu thành recording để phân tích bằng Java Mission Control (JMC), công cụ dòng lệnh `jfr` hoặc API JFR.

JFR giúp trả lời những câu hỏi vận hành như:

- CPU đang được dùng bởi phương thức hoặc luồng nào?
- Allocation rate tăng ở thời điểm nào và call stack nào tạo nhiều object?
- GC pause kéo dài bao lâu, collector đang thực hiện pha nào?
- Thread chờ monitor, park, socket hoặc file I/O ở đâu?
- JIT compiler đang biên dịch phương thức nào và có compilation activity bất thường không?
- Class loading, exception, safepoint hoặc virtual-thread pinning xuất hiện lúc nào?
- Một thao tác nghiệp vụ cụ thể mất bao lâu nếu ứng dụng phát event riêng?

JFR không chỉ là CPU profiler. Nó là mô hình ghi nhận nhiều loại sự kiện runtime, bao gồm event tức thời, event có thời lượng, event lấy mẫu định kỳ và event được phát khi một điều kiện xảy ra.

JFR được thiết kế để có overhead thấp và có thể dùng trong môi trường production khi cấu hình phù hợp. Tuy nhiên, overhead không bằng không: bật nhiều event, ghi stack trace sâu hoặc ghi quá chi tiết có thể làm tăng CPU, bộ nhớ đệm và kích thước recording. Cần chọn cấu hình theo câu hỏi cần trả lời và kiểm chứng trên workload đại diện.

## 2. Mô hình event: dữ liệu được ghi nhận như thế nào?

Một JFR event là bản ghi có tên và một tập trường dữ liệu. Tùy loại event, dữ liệu có thể bao gồm:

- Timestamp hoặc thời điểm bắt đầu/kết thúc.
- Thread đang thực hiện sự kiện.
- Duration nếu event đo một khoảng thời gian.
- Class, method, object size hoặc loại hoạt động liên quan.
- Stack trace nếu cấu hình bật và event hỗ trợ.
- Các trường bổ sung do JVM hoặc ứng dụng cung cấp.

JFR có nhiều nhóm event, ví dụ:

| Nhóm | Ví dụ dữ liệu |
|---|---|
| Execution/CPU | Các stack sample của thread đang chạy |
| Allocation | Object allocation sample, kích thước và call stack |
| Garbage collection | Chu kỳ GC, pause, phase và heap occupancy |
| Thread/synchronization | Thread park, monitor contention, thread lifecycle |
| I/O | Socket read/write, file read/write và thời gian chờ |
| Class loading | Lớp được nạp, class loader và thời điểm |
| JIT/compiler | Compilation, inlining và compiler activity |
| Runtime/application | Exception, safepoint, custom application events |

Tên event và trường dữ liệu thay đổi theo JDK. Khi phân tích một recording, hãy xem event metadata của đúng runtime thay vì giả định mọi phiên bản đều có cùng danh sách.

## 3. Các dạng event thường gặp

### 3.1. Instant event

Instant event ghi nhận một sự kiện tại một thời điểm, không đo một khoảng thời gian kéo dài. Ví dụ có thể gồm một số event class loading, exception hoặc thay đổi trạng thái runtime.

Một instant event thường giúp trả lời “điều gì đã xảy ra và khi nào?”. Để hiểu thời lượng, cần event duration riêng hoặc kết hợp timestamp với event khác.

### 3.2. Duration event

Duration event ghi nhận thời điểm bắt đầu và kết thúc của một hoạt động. Ví dụ:

- Một lần đọc socket mất bao lâu.
- Một lần chờ monitor kéo dài bao lâu.
- Một thao tác file I/O mất bao lâu.
- Một pha runtime hoặc GC có duration cụ thể.

Event duration hữu ích khi điều tra latency. Một event chỉ được ghi nếu nó được bật và vượt các điều kiện cấu hình như threshold (nếu có).

### 3.3. Periodic event

Periodic event được phát theo chu kỳ cấu hình. Ví dụ, JVM có thể ghi thông tin thống kê theo khoảng thời gian hoặc trạng thái runtime định kỳ.

Chu kỳ quá ngắn có thể làm tăng overhead và kích thước file. Chu kỳ quá dài có thể bỏ lỡ biến động ngắn. Hãy chọn period theo độ phân giải cần thiết.

### 3.4. Sampled event

Sampled event lấy mẫu trạng thái thay vì ghi mọi lần thực thi. Ví dụ, `jdk.ExecutionSample` định kỳ lấy stack trace của các thread đang thực thi để ước lượng nơi CPU time được tiêu thụ.

Sampling giúp giảm chi phí so với instrument từng method invocation, nhưng nó là phép lấy mẫu thống kê:

- Không phải mọi lần gọi phương thức đều xuất hiện.
- Phương thức ngắn có thể ít được lấy mẫu.
- Kết quả phản ánh phân bố sample trong khoảng ghi, không phải số lần gọi chính xác.
- Tần suất sample và trạng thái thread ảnh hưởng độ phân giải.

Không dùng số sample như một bộ đếm invocation tuyệt đối.

## 4. Event settings: chọn điều gì được ghi?

JFR recording dùng một cấu hình event settings. Cấu hình quyết định event nào được bật và cách ghi chúng.

Các thuộc tính quan trọng thường gặp:

- **Enabled:** event có được ghi hay không.
- **Threshold:** chỉ ghi event duration khi vượt ngưỡng cấu hình.
- **Period:** chu kỳ ghi đối với event định kỳ hoặc lấy mẫu.
- **Stack trace:** có ghi stack trace cho event hay không.
- **Cutoff/stack depth và các giới hạn liên quan:** giới hạn lượng dữ liệu theo event hoặc recording, tùy cấu hình/JDK.

JDK thường cung cấp hai template phổ biến:

| Template | Mục đích |
|---|---|
| `default` | Ghi tập event cơ bản với overhead và lượng dữ liệu phù hợp cho quan sát liên tục |
| `profile` | Ghi chi tiết hơn để phân tích hiệu năng, thường có thêm stack trace và event hữu ích cho profiling |

Tên template và nội dung cụ thể phụ thuộc JDK distribution/version. Có thể kiểm tra các template trên máy bằng `jcmd` help hoặc tài liệu JDK tương ứng.

### 4.1. Vì sao không bật tất cả event ở mức chi tiết cao?

Ghi nhiều event hơn có thể làm tăng:

- CPU dùng để tạo và ghi event.
- Bộ nhớ buffer trong JVM.
- Dung lượng file `.jfr`.
- Số lượng stack trace và chi phí thu thập stack.
- Chi phí xử lý khi mở recording trong JMC.

Nên bắt đầu từ template phù hợp, sau đó chỉ tăng chi tiết cho event liên quan đến giả thuyết đang kiểm tra. Ví dụ, nếu cần điều tra lock contention, hãy bật/kiểm tra monitor event và stack trace thay vì bật mọi event allocation ở tần suất cao.

## 5. JFR lưu dữ liệu ở đâu và theo cấu trúc nào?

JFR ghi event vào các buffer trong runtime rồi tổ chức dữ liệu thành các chunk trong recording. Với recording lưu trên đĩa, các chunk được ghi vào file `.jfr`. Cơ chế buffering giúp runtime ghi dữ liệu hiệu quả và tránh phải mở/đóng file cho từng event.

Một recording có thể gồm:

- Metadata mô tả event type và các trường dữ liệu.
- Event records cùng timestamp.
- Stack trace và thông tin thread/class/method nếu được ghi.
- Các chunk chứa dữ liệu theo thời gian.
- Thông tin cấu hình và phiên bản recording.

JFR có thể dùng recording trên đĩa hoặc trong bộ nhớ tùy cách khởi tạo. Recording liên tục thường dùng cơ chế lưu giữ dữ liệu gần nhất theo giới hạn thời gian/dung lượng; dữ liệu cũ có thể bị loại khi vượt giới hạn cấu hình.

File `.jfr` không phải heap dump. Nó ghi sự kiện runtime theo thời gian, không chứa toàn bộ object graph và mọi field của mọi object đang sống.

## 6. Bắt đầu recording bằng `jcmd`

`jcmd` là cách phổ biến để điều khiển JFR trên JVM đang chạy, nếu attach được và runtime hỗ trợ command tương ứng.

### 6.1. Ghi recording trong một khoảng thời gian

```bash
jcmd 18420 JFR.start name=latency settings=profile duration=120s filename=/tmp/latency.jfr
```

Trong ví dụ:

- `18420` là PID đã được xác minh của JVM đích.
- `name=latency` đặt tên recording.
- `settings=profile` chọn template profiling.
- `duration=120s` đặt thời lượng ghi.
- `filename` là nơi lưu recording khi hoàn tất.

Thay PID và đường dẫn theo môi trường thực tế. Cần đảm bảo user có quyền attach và có quyền ghi file ở đích.

### 6.2. Kiểm tra recording đang hoạt động

```bash
jcmd 18420 JFR.check
```

Lệnh này liệt kê recording và trạng thái liên quan. Nếu không thấy recording mong muốn, kiểm tra tên, PID, quyền attach và lỗi khi start.

### 6.3. Dump recording khi vẫn đang chạy

```bash
jcmd 18420 JFR.dump name=latency filename=/tmp/latency-snapshot.jfr
```

`JFR.dump` ghi dữ liệu hiện có của recording ra file để phân tích mà không nhất thiết phải dừng recording gốc. Điều này hữu ích khi cần lấy bằng chứng trong lúc incident đang diễn ra.

### 6.4. Dừng recording

```bash
jcmd 18420 JFR.stop name=latency
```

Nếu recording đã được cấu hình lưu file khi kết thúc, JFR hoàn tất file tương ứng. Cú pháp và tùy chọn của diagnostic command có thể khác theo JDK; dùng `jcmd 18420 help JFR.start`, `JFR.dump` hoặc `JFR.stop` để xác nhận cú pháp mà target hỗ trợ.

## 7. Recording liên tục từ lúc JVM khởi động

Để có dữ liệu trước khi sự cố xảy ra, có thể cấu hình JFR ngay lúc khởi động JVM:

```bash
java -XX:StartFlightRecording:name=continuous,settings=default,disk=true,maxage=6h,maxsize=1g,dumponexit=true -jar app.jar
```

Các thuộc tính minh họa:

- `name=continuous`: tên recording.
- `settings=default`: dùng template ít chi tiết hơn cho quan sát nền.
- `disk=true`: lưu recording trên đĩa.
- `maxage=6h`: giới hạn tuổi dữ liệu được giữ.
- `maxsize=1g`: giới hạn dung lượng recording.
- `dumponexit=true`: yêu cầu dump dữ liệu khi JVM kết thúc bình thường theo cấu hình.

Cú pháp `StartFlightRecording` và các tùy chọn được hỗ trợ phụ thuộc JDK. Kiểm tra `java -XX:StartFlightRecording:help` hoặc tài liệu của đúng phiên bản nếu cần xác nhận trước khi triển khai.

Recording liên tục có ích khi lỗi xảy ra ngẫu nhiên hoặc khó tái hiện. Cần chọn `maxage`, `maxsize` và template để cân bằng thời gian lưu, overhead, dung lượng đĩa và yêu cầu bảo mật.

## 8. Phân tích file bằng `jfr` command-line tool

JDK cung cấp công cụ `jfr` để xem metadata và trích xuất event từ recording.

### 8.1. Tóm tắt recording

```bash
jfr summary /tmp/latency.jfr
```

Summary giúp xem:

- Khoảng thời gian recording.
- Số lượng event theo loại.
- Thông tin chunk và metadata tổng quát.
- Event nào có dữ liệu và event nào không xuất hiện.

Nếu event mong muốn không có trong summary, có thể event chưa được bật, không xảy ra trong khoảng ghi, bị lọc bởi threshold hoặc không được phiên bản đó hỗ trợ.

### 8.2. In một số event cụ thể

```bash
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample /tmp/latency.jfr
```

Có thể lọc event theo tên để tránh output quá lớn. Một số event hữu ích tùy mục tiêu:

- `jdk.ExecutionSample`: stack sample của thread đang chạy.
- `jdk.GarbageCollection`: thông tin chu kỳ GC.
- `jdk.GCPhasePause`: pha GC có pause, nếu runtime ghi event này.
- `jdk.JavaMonitorEnter`: chờ vào intrinsic monitor, theo cấu hình và JDK.
- `jdk.ThreadPark`: thread park/chờ.
- `jdk.SocketRead` và `jdk.SocketWrite`: hoạt động socket.
- `jdk.FileRead` và `jdk.FileWrite`: hoạt động file.
- `jdk.ClassLoad`: class loading.
- `jdk.Compilation`: hoạt động JIT compilation.
- `jdk.VirtualThreadPinned`: pinning của virtual thread trên các JDK hỗ trợ.

Tên và availability của event có thể thay đổi. Dùng `jfr metadata` hoặc JMC để xem event type có trong file thực tế.

### 8.3. Xuất định dạng khác

`jfr print` có thể xuất dữ liệu theo định dạng văn bản hoặc JSON ở các JDK hỗ trợ:

```bash
jfr print --json --events jdk.GarbageCollection /tmp/latency.jfr
```

JSON hữu ích cho xử lý tự động, nhưng file có thể rất lớn. Hãy lọc event trước khi chuyển cho pipeline hoặc lưu log.

## 9. Phân tích recording bằng Java Mission Control

**Java Mission Control (JMC)** là công cụ phân tích JFR với giao diện đồ họa. JMC thường được cài hoặc phân phối riêng tùy môi trường; không nên mặc định mọi production container đều có sẵn.

Quy trình cơ bản:

1. Mở file `.jfr` trong JMC.
2. Xem Overview để hiểu thời gian ghi, JVM, hệ điều hành và các chỉ số chính.
3. Mở mục Threads/Method Profiling để xem CPU sample và stack trace.
4. Mở Memory/Allocation để tìm class hoặc call stack tạo nhiều object.
5. Mở Garbage Collections để xem pause, phase và heap behavior.
6. Mở Locks/Threads để tìm monitor contention, park và thread state.
7. Mở I/O để tìm socket/file operation chậm.
8. Dùng event timeline để đối chiếu thời điểm latency spike với GC, compilation, safepoint hoặc I/O.

Tên tab và cách bố trí thay đổi theo phiên bản JMC. Hãy dùng event browser và filter để kiểm tra dữ liệu gốc khi một biểu đồ tổng hợp chưa giải thích được nguyên nhân.

### 9.1. CPU profiling và flame graph

Execution samples có thể được nhóm theo stack để hiển thị call tree hoặc flame graph. Stack rộng hơn thường biểu thị nhiều sample hơn trong khoảng ghi, không phải chính xác số lần gọi.

Khi đọc flame graph:

- Xác định frame rộng ở tầng ứng dụng, không chỉ nhìn method ở trên cùng.
- Phân biệt code của ứng dụng với framework, runtime và native frame.
- Xem thread type và thời gian ghi để tránh so sánh workload khác nhau.
- Kiểm tra stack sample đủ nhiều và event được bật.

Một phương thức xuất hiện nhiều sample có thể tiêu thụ CPU đáng kể, nhưng cần xác minh bằng benchmark hoặc profile lặp lại trước khi tối ưu.

### 9.2. Allocation profiling

Allocation event/sample giúp tìm nơi tạo object và loại object có allocation pressure cao. Hãy phân biệt:

- Allocation rate cao: nhiều byte được cấp phát theo thời gian.
- Retained heap cao: object còn sống và giữ bộ nhớ sau GC.
- Object count cao: nhiều instance tồn tại hoặc được tạo.

JFR allocation sampling không nhất thiết ghi mọi object. Heap dump phù hợp hơn khi cần xem object graph còn sống; JFR phù hợp để tìm call stack tạo allocation theo thời gian.

### 9.3. GC và pause analysis

Kết hợp event GC với execution samples và application latency:

- Xem thời điểm bắt đầu/kết thúc GC.
- Xem pause duration và các phase được ghi.
- Đối chiếu heap occupancy trước/sau.
- Xem CPU activity và thread behavior trong cùng khoảng.
- Phân biệt thời gian GC pause với thời gian thread chờ safepoint nếu có dữ liệu tương ứng.

JFR không thay thế GC log chi tiết trong mọi tình huống. Khi cần phân tích collector sâu, bật unified GC logging phù hợp và đối chiếu hai nguồn.

## 10. Event threshold và stack trace: tinh chỉnh theo câu hỏi

Một recording có thể bỏ lỡ event ngắn nếu threshold đặt cao hơn duration của event. Ví dụ, nếu mục tiêu là tìm socket read chậm, threshold 20 ms chỉ giữ event vượt ngưỡng đó; các lần read ngắn hơn không xuất hiện.

Stack trace cũng có chi phí. Bật stack trace cho mọi event tần suất cao có thể làm recording lớn và tăng overhead. Hãy ưu tiên stack trace ở event giúp truy ra nguồn phát sinh:

- Allocation sample.
- Monitor contention.
- Thread park kéo dài.
- I/O duration vượt ngưỡng.
- Custom business event quan trọng.

Khi tinh chỉnh cấu hình `.jfc`, cần ghi lại thay đổi event setting để người khác có thể tái hiện phép đo. Không so sánh hai recording nếu một file bật event/threshold khác mà không tính đến khác biệt đó.

## 11. Ghi custom event cho nghiệp vụ

JFR không chỉ ghi event do JVM phát. Ứng dụng có thể định nghĩa event riêng để liên kết runtime activity với nghiệp vụ, ví dụ thời gian xử lý order, gọi một downstream service hoặc thực hiện một bước workflow.

Ví dụ:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public class OrderEvents {
    @Name("com.example.OrderProcessing")
    @Label("Order processing")
    @Category({"Application", "Orders"})
    public static class OrderProcessing extends Event {
        @Label("Order type")
        public String orderType;

        @Label("Item count")
        public int itemCount;
    }

    public static void process(String type, int count) {
        OrderProcessing event = new OrderProcessing();
        if (event.isEnabled()) {
            event.orderType = type;
            event.itemCount = count;
            event.begin();
            try {
                processOrder();
            } finally {
                event.end();
                if (event.shouldCommit()) {
                    event.commit();
                }
            }
        } else {
            processOrder();
        }
    }

    private static void processOrder() {
        // Logic xử lý nghiệp vụ.
    }
}
```

Event được ghi khi recording bật event tương ứng. `begin()` và `end()` đo duration; `shouldCommit()` giúp tránh commit event không đạt điều kiện cấu hình.

### 11.1. Thiết kế custom event tốt

- Đặt tên event ổn định, có namespace của ứng dụng.
- Dùng label/category để người phân tích hiểu ý nghĩa.
- Chọn field có giá trị chẩn đoán như operation type, result category hoặc item count.
- Tránh ghi token, password, session cookie, dữ liệu cá nhân hoặc payload nhạy cảm.
- Tránh field có cardinality quá cao nếu không cần, ví dụ raw request ID hoặc toàn bộ URL chứa query.
- Không tạo event quá dày cho mỗi thao tác cực ngắn nếu overhead lớn hơn lợi ích.
- Kiểm tra `isEnabled()` và `shouldCommit()` khi cần tránh chi phí tạo payload không cần thiết.

Custom event nên bổ sung ngữ cảnh nghiệp vụ cho JFR, không thay thế metric tổng hợp hoặc distributed tracing.

## 12. Programmatic recording và event streaming

Ngoài `jcmd`, ứng dụng hoặc công cụ có thể điều khiển JFR bằng API trong module `jdk.jfr`, ví dụ `Recording`, `FlightRecorder` và `RecordingStream` trên các JDK hỗ trợ.

Các nhu cầu thường gặp:

- Tạo recording với cấu hình cụ thể từ code.
- Bật/tắt event hoặc thay đổi setting theo workflow.
- Dump recording khi một điều kiện nghiệp vụ xảy ra.
- Đọc file recording bằng `RecordingFile`.
- Nhận event gần thời gian thực bằng `RecordingStream` trên các JDK hỗ trợ.

Streaming có ích khi cần đưa event vào hệ thống quan sát trực tiếp, nhưng phải kiểm soát backpressure, callback cost, lỗi consumer và lượng dữ liệu. Callback chậm không nên làm cản trở luồng ứng dụng hoặc làm tăng overhead không cần thiết.

Với phần lớn điều tra production, bắt đầu bằng `jcmd` và recording có thời hạn thường đơn giản hơn việc viết một recorder riêng.

## 13. JFR và các công cụ chẩn đoán khác

| Công cụ | Câu hỏi phù hợp | Giới hạn chính |
|---|---|---|
| JFR | Sự kiện runtime xảy ra khi nào, stack nào liên quan, duration và tương quan giữa CPU/GC/I/O/thread ra sao? | Chỉ có dữ liệu event đã bật và được ghi; sampling không phải bộ đếm chính xác |
| GC log | Collector làm gì, heap thay đổi thế nào, pause/phase kéo dài bao lâu? | Không mô tả đầy đủ call stack ứng dụng hoặc object graph |
| Thread dump | Thread đang chạy, block, wait hoặc deadlock ở đâu tại thời điểm chụp? | Là snapshot; không tự cung cấp lịch sử theo thời gian |
| Heap dump | Object nào đang sống và đường reference nào giữ chúng? | Có thể lớn/tốn pause; không ghi lịch sử allocation đầy đủ |
| NMT | Native memory do HotSpot quản lý tăng ở nhóm nào? | Không bao phủ toàn bộ native allocation bên thứ ba và không bằng RSS |
| OS process metrics | RSS, PSS, CPU, mapping và container accounting ra sao? | Không giải thích trực tiếp Java call stack/object graph |
| Distributed tracing | Request đi qua service nào và span nào chậm? | Không tự giải thích chi tiết nội bộ JVM nếu không kết hợp JFR/metrics |

JFR mạnh khi cần nối các tín hiệu runtime trên cùng timeline. Dùng GC log, heap dump, thread dump, NMT và tracing khi câu hỏi cần dữ liệu chuyên biệt hơn.

## 14. Quy trình điều tra một latency spike bằng JFR

1. **Xác định target JVM:** xác minh PID, JVM version, vendor, flags và quyền attach.
2. **Chọn cửa sổ ghi:** bao phủ thời điểm trước, trong và sau latency spike.
3. **Chọn template:** bắt đầu bằng `profile` cho phân tích ngắn hoặc `default` cho recording nền.
4. **Bắt đầu recording:** dùng `jcmd JFR.start` hoặc recording liên tục đã cấu hình từ startup.
5. **Ghi lại context:** timestamp, deployment/version, traffic level, PID/container và command settings.
6. **Thu file:** dùng `JFR.dump` khi sự cố đang diễn ra hoặc để recording tự kết thúc theo duration.
7. **Xem summary:** xác nhận thời gian và event có mặt.
8. **Phân tích timeline:** đối chiếu execution samples, GC, locks, I/O, compilation, safepoint và custom events.
9. **Tìm stack liên quan:** kiểm tra call tree, thread và duration thay vì chỉ nhìn tổng số event.
10. **Đối chiếu nguồn khác:** GC log, metrics, thread dump, heap dump hoặc trace theo giả thuyết.
11. **Tái hiện/so sánh:** ghi một baseline và một recording dưới workload tương đương.
12. **Lưu cấu hình:** kèm template/settings, JDK version và timestamp để phép đo có thể tái hiện.

Không bắt đầu recording với cấu hình quá nặng khi chưa xác định mục tiêu. Một recording dài, nhiều event và stack trace có thể tạo file lớn, chứa dữ liệu nhạy cảm và làm tăng overhead.

## 15. Bảo mật và quản lý file recording

JFR file có thể chứa nhiều thông tin nội bộ:

- Stack trace và tên class/method.
- Đường dẫn file và command line liên quan.
- Hostname, socket address hoặc endpoint.
- Tên thread, class loader và thông tin ứng dụng.
- Trường custom event do ứng dụng ghi.

Tùy event và cấu hình, recording có thể tiết lộ cấu trúc hệ thống hoặc dữ liệu không nên chia sẻ rộng. Hãy:

- Lưu file ở vị trí có quyền truy cập phù hợp.
- Giới hạn thời gian lưu và dung lượng.
- Không đưa recording lên ticket công khai hoặc dịch vụ ngoài khi chưa kiểm tra chính sách.
- Che hoặc loại bỏ trường nhạy cảm trong custom event.
- Kiểm soát ai có quyền chạy diagnostic command trên JVM production.
- Xóa recording sau khi hết thời hạn lưu trữ theo quy định.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JFR chỉ là CPU profiler | JFR ghi nhiều event runtime: GC, allocation, thread, I/O, class loading, JIT và custom events |
| JFR ghi mọi method invocation | Execution profiling thường dùng sampling; không phải bộ đếm mọi lần gọi |
| Không thấy event nghĩa là sự kiện không xảy ra | Event có thể chưa bật, bị threshold lọc, không được hỗ trợ hoặc nằm ngoài recording window |
| `profile` luôn không có overhead | Profile thường tăng chi tiết; overhead phụ thuộc event, stack trace, workload và JDK |
| JFR file là heap dump | JFR là recording event theo thời gian; heap dump mô tả object graph tại snapshot |
| `JFR.dump` luôn dừng recording | Dump có thể xuất snapshot trong khi recording tiếp tục |
| Event duration luôn được ghi | Event có thể bị threshold/cutoff hoặc settings lọc |
| Allocation sample là số object chính xác | Sampling ước lượng allocation; không nhất thiết ghi mọi object |
| Flame graph cho số lần gọi chính xác | Độ rộng thường phản ánh sample weight, không phải invocation count tuyệt đối |
| Custom event có thể chứa mọi dữ liệu request | Cần tránh secret/PII và kiểm soát cardinality, payload, overhead |
| JFR thay thế hoàn toàn GC log và heap dump | Mỗi công cụ trả lời câu hỏi khác nhau; thường cần kết hợp |

## 17. Tự kiểm tra kiến thức

1. JFR là gì và khác CPU profiler đơn giản ở điểm nào?
2. Phân biệt instant, duration, periodic và sampled event.
3. `jdk.ExecutionSample` cung cấp loại thông tin nào và không thể kết luận điều gì từ sample count?
4. Event settings như enabled, threshold, period và stackTrace ảnh hưởng recording ra sao?
5. Phân biệt template `default` và `profile`.
6. JFR buffer và chunk giúp tổ chức recording như thế nào?
7. Dùng `jcmd` để start, check, dump và stop recording ra sao?
8. Recording liên tục với `maxage` và `maxsize` phù hợp tình huống nào?
9. `jfr summary` và `jfr print` giúp phân tích file như thế nào?
10. JMC hỗ trợ CPU, allocation, GC, lock và I/O analysis ra sao?
11. Khi nào nên tạo custom JFR event và cần tránh dữ liệu gì?
12. Vì sao JFR cần được kết hợp với GC log, thread dump, heap dump hoặc NMT?

## 18. Ghi nhớ

Java Flight Recorder ghi nhận các event runtime theo thời gian bằng cấu hình event settings. Event có thể là instant, duration, periodic hoặc sampled; mỗi loại cung cấp góc nhìn khác nhau và không phải event nào cũng ghi mọi lần xảy ra. Dùng `jcmd` để start/check/dump/stop recording, `jfr` CLI để xem summary và lọc event, và JMC để phân tích timeline, stack, CPU, allocation, GC, thread và I/O. Recording liên tục giúp bắt sự cố khó tái hiện nhưng cần giới hạn thời gian/dung lượng. Custom event kết nối runtime với nghiệp vụ, đồng thời phải kiểm soát overhead và dữ liệu nhạy cảm. Chọn event theo giả thuyết điều tra, ghi lại cấu hình và đối chiếu JFR với các nguồn chẩn đoán khác.
