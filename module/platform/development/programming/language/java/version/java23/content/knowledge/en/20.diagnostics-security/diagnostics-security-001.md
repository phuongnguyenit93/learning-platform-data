# `jcmd`, JFR và phép đo có thể tái hiện

Khi ứng dụng Java chạy chậm, tăng bộ nhớ hoặc xuất hiện độ trễ bất thường, cần thu thập dữ liệu từ đúng JVM và đúng workload trước khi thay đổi code hay tuning flags. Có thể kết hợp các công cụ sau:

- **`jcmd`** gửi diagnostic command đến một JVM đang chạy để xem trạng thái, thread, heap, flags hoặc điều khiển recording.
- **Java Flight Recorder (JFR)** ghi các event có timestamp về JVM, ứng dụng và môi trường trong một file `.jfr` để phân tích theo thời gian.
- **JDK Mission Control (JMC)** mở recording, hiển thị biểu đồ và bảng về code, memory, GC, thread, lock và I/O, giúp tìm nguyên nhân của vấn đề.
- **Java Microbenchmark Harness (JMH)** giúp đo các đoạn code nhỏ với warmup, measurement iterations và các JVM fork riêng.

Các công cụ này phục vụ chẩn đoán. Một lần chạy `jcmd`, một thread dump hoặc một file JFR đơn lẻ chưa phải benchmark chứng minh thay đổi code nhanh hơn. Muốn so sánh hiệu năng, phải kiểm soát workload, warmup JVM và lặp lại phép đo trong điều kiện có thể tái tạo.

## Trạng thái công cụ trên JDK 27

`jcmd` và JFR là công cụ chẩn đoán hiện hành của JDK 27. JFR được tích hợp trong JVM; JMC là ứng dụng riêng cần cài đặt.

| Thành phần | Vai trò | Trạng thái/cách sử dụng |
|---|---|---|
| `jcmd` | Gửi lệnh chẩn đoán đến JVM đang chạy | Công cụ đi kèm JDK, dùng trực tiếp từ `JAVA_HOME/bin` |
| JFR | Ghi event JVM/ứng dụng theo thời gian | Tích hợp trong JDK, có thể chạy recording khi JVM khởi động hoặc khi JVM đang chạy |
| `jfr` | Tóm tắt, lọc và in nội dung file `.jfr` | Công cụ dòng lệnh đi kèm JDK |
| JMC | Phân tích recording bằng biểu đồ, bảng và báo cáo | Cài riêng; không nằm trong bộ cài JDK thông thường |
| JMH | Benchmark Java có warmup, measurement iterations và fork | Công cụ benchmark riêng của OpenJDK, không phải thành phần JDK |

Các lệnh và ví dụ trong bài theo JDK 27. Một số diagnostic command hoặc `-XX` flags có thể thay đổi theo JVM và phiên bản; luôn kiểm tra `help` trên chính process đích trước khi chạy.

## Điều kiện attach trước khi dùng `jcmd`

`jcmd` không phải công cụ kết nối tùy ý tới một JVM từ bất kỳ máy hoặc tài khoản nào. Trước khi attach, xác minh các điều kiện sau:

1. **Cùng máy:** chạy `jcmd` trên máy đang chạy JVM đích.
2. **Cùng danh tính hệ điều hành:** người chạy `jcmd` phải có cùng effective user và group identifiers với tài khoản đã khởi chạy JVM.
3. **Attach mechanism đang bật:** JVM không được khởi chạy với `-XX:+DisableAttachMechanism`. Tùy chọn này tắt cơ chế attach; mặc định attach được bật.
4. **Dùng công cụ tương thích:** ưu tiên `jcmd` từ cùng JDK version với JVM đích. Oracle không hỗ trợ dùng các công cụ `jcmd`, `jinfo`, `jmap`, `jstack` của một JDK version để chẩn đoán JVM từ JDK version khác.
5. **Đúng PID và môi trường tiến trình:** xác minh PID trong đúng máy/container và đúng user namespace.

Nếu JVM chạy trong Docker container riêng, `jcmd -l` trên host không liệt kê process nằm trong container đó. Hãy lấy PID trong container bằng công cụ hệ điều hành như `ps`, rồi chạy `jcmd` trong môi trường có thể truy cập process với đúng user. Không đoán PID từ danh sách process trên host.

### Kiểm tra attach mechanism

Nếu `jcmd` không tìm thấy JVM hoặc báo không thể attach, hãy kiểm tra command line lúc khởi chạy và quyền của user. Nếu process có:

```bash
-XX:+DisableAttachMechanism
```

thì attach bị vô hiệu hóa. Không thể bật lại cơ chế này bằng một lệnh `jcmd` từ bên ngoài; cần thay đổi cấu hình khởi chạy và restart JVM theo quy trình vận hành phù hợp.

Việc attach cho phép đọc thông tin nhạy cảm về process và có thể yêu cầu JVM thực hiện các thao tác chẩn đoán có tác động đáng kể. Chỉ cấp quyền cho tài khoản vận hành cần thiết, dùng đúng process và cân nhắc tác động của từng command trước khi chạy trên production.

## Khám phá JVM và các lệnh `jcmd` thường dùng

### Liệt kê process Java

```bash
jcmd -l
```

Lệnh hiển thị PID, main class và command line của các JVM mà công cụ có thể liệt kê. Không có tham số cũng tương đương `jcmd -l`.

### Xem các command mà JVM đích hỗ trợ

```bash
jcmd 12345 help
jcmd 12345 help JFR.start
```

Thay `12345` bằng PID thực tế. Danh sách command phụ thuộc JVM đích; dùng `help` để xem cú pháp và option của đúng phiên bản đang chạy. Option của diagnostic command dùng dạng `key` hoặc `key=value`.

### Nhóm command đọc trạng thái

| Lệnh | Thông tin | Impact theo tài liệu JDK 27 |
|---|---|---|
| `jcmd 12345 VM.version` | Phiên bản HotSpot/JDK của process | Low |
| `jcmd 12345 VM.command_line` | Command line dùng để khởi chạy JVM | Low |
| `jcmd 12345 VM.flags` | Các VM flags và giá trị hiện tại | Low |
| `jcmd 12345 VM.security_properties` | Các Java security properties đang hoạt động | Lệnh bổ sung trong JDK 27 |
| `jcmd 12345 VM.uptime` | Thời gian JVM đã chạy | Low |
| `jcmd 12345 GC.heap_info` | Thông tin tổng quát về Java heap | Medium |
| `jcmd 12345 Thread.print` | Stack trace của platform threads và mounted virtual threads | Medium; phụ thuộc số lượng thread |
| `jcmd 12345 GC.class_histogram` | Thống kê heap theo class | High; phụ thuộc kích thước và nội dung heap |
| `jcmd 12345 GC.heap_dump C:\temp\heap.hprof` | Tạo heap dump | High; có thể yêu cầu full GC |

Ví dụ kiểm tra nhanh một JVM:

```bash
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.security_properties
jcmd 12345 VM.uptime
jcmd 12345 GC.heap_info
```

Không chạy hàng loạt mọi diagnostic command theo thói quen. Bắt đầu bằng các lệnh impact thấp, sau đó chọn lệnh sâu hơn theo giả thuyết. `GC.class_histogram` và `GC.heap_dump` có thể làm tăng pause hoặc I/O đáng kể; chỉ dùng khi cần dữ liệu heap cụ thể và đã cân nhắc tác động.

### Chụp thread dump

```bash
jcmd 12345 Thread.print
```

Có thể yêu cầu thêm thông tin và lock:

```bash
jcmd 12345 Thread.print -e=true -l=true
```

Thread dump là ảnh chụp trạng thái thread tại một thời điểm. Một snapshot có thể cho thấy thread đang block hoặc chờ lock, nhưng chưa đủ kết luận đó là deadlock hoặc tình trạng kéo dài. Khi điều tra vấn đề không ổn định, hãy lấy nhiều snapshot cách nhau một khoảng thời gian và đối chiếu với JFR.

## JFR ghi lại điều gì?

JFR là framework thu thập event và profiling được tích hợp trong JDK. Mỗi event có timestamp, có thể chứa thông tin về JVM, code đang chạy và môi trường. Các nhóm event thường gặp:

- **Duration event:** ghi một hoạt động có thời điểm bắt đầu và kết thúc, ví dụ thời gian chờ lock hoặc I/O.
- **Instant event:** ghi sự kiện xảy ra tại một thời điểm, ví dụ thread bị block.
- **Sample event:** lấy mẫu định kỳ, ví dụ thread CPU sampling.
- **Custom event:** event do ứng dụng hoặc thư viện tự định nghĩa.

Recording có thể cung cấp thông tin về CPU, allocation, GC, thread, lock contention, exception, file I/O, socket I/O, class loading và môi trường hệ thống. Dữ liệu này giúp trả lời câu hỏi *điều gì xảy ra trong khoảng thời gian ứng dụng có vấn đề?*

JFR có overhead thấp nhưng không bằng không. Cấu hình `default.jfc` thường có overhead dưới 1% theo tài liệu JDK 27 và phù hợp ghi liên tục. `profile.jfc` thu nhiều event hơn, có thể tác động hiệu năng nhiều hơn và nên dùng trong khoảng thời gian ngắn khi cần chi tiết profiling.

| Recording settings | Mục đích | Cách dùng |
|---|---|---|
| `default.jfc` | Theo dõi liên tục, overhead thấp | Giữ recording dài hạn hoặc thu thập sự cố theo thời gian |
| `profile.jfc` | Thu thêm dữ liệu profiling | Ghi ngắn trong lúc tái hiện bottleneck |
| Custom `.jfc` | Bật/tắt hoặc thay đổi event settings | Tạo từ cấu hình có sẵn, chỉ bật event cần thiết |

Hai file cấu hình có sẵn trong `JAVA_HOME/lib/jfr`. Không chỉnh sửa trực tiếp `default.jfc` hoặc `profile.jfc`; hãy tạo bản custom khi cần thay đổi event settings.

## Bắt đầu recording bằng `jcmd`

Giả sử PID ứng dụng là `12345`. Bắt đầu một recording hai phút với cấu hình profiling:

```bash
jcmd 12345 JFR.start name=checkout-profile settings=profile duration=2m filename=C:\temp\checkout-profile.jfr
```

Ý nghĩa:

- `name=checkout-profile`: đặt tên recording để có thể kiểm tra, dump hoặc stop.
- `settings=profile`: chọn cấu hình thu thập chi tiết hơn `default`.
- `duration=2m`: tự kết thúc sau hai phút.
- `filename=...`: đường dẫn file recording được ghi khi recording kết thúc.

Tên và đường dẫn file phải phù hợp với hệ điều hành của process đích; thư mục đích phải tồn tại và user chạy JVM phải có quyền ghi.

### Kiểm tra recording đang chạy

```bash
jcmd 12345 JFR.check
```

Muốn xem event settings của một recording:

```bash
jcmd 12345 JFR.check name=checkout-profile verbose=true
```

### Dump dữ liệu nhưng vẫn tiếp tục recording

```bash
jcmd 12345 JFR.dump name=checkout-profile filename=C:\temp\checkout-snapshot.jfr
```

`JFR.dump` ghi dữ liệu hiện có ra file nhưng recording vẫn tiếp tục. Điều này hữu ích khi cần lưu một snapshot trong lúc vẫn theo dõi process.

### Dừng recording và lưu file

```bash
jcmd 12345 JFR.stop name=checkout-profile filename=C:\temp\checkout-final.jfr
```

`JFR.stop` dừng recording. Cần chỉ định `filename` nếu muốn lưu dữ liệu; nếu không có đường dẫn, dữ liệu recording bị loại bỏ. Hãy lưu tên recording do `JFR.start` trả về để tránh dừng nhầm recording khác.

### Recording liên tục có giới hạn dung lượng

Với hệ thống cần giữ một cửa sổ dữ liệu gần đây, có thể dùng `default` cùng giới hạn tuổi và kích thước:

```bash
jcmd 12345 JFR.start name=continuous settings=default disk=true maxage=1h maxsize=512M
```

Khi cần điều tra, dump phần dữ liệu đang lưu:

```bash
jcmd 12345 JFR.dump name=continuous filename=C:\temp\last-hour.jfr
```

Giới hạn `maxage` và `maxsize` giúp kiểm soát dung lượng recording liên tục. Hãy chọn mức phù hợp với dung lượng đĩa và chính sách lưu trữ của môi trường.

## Bắt đầu JFR ngay khi JVM khởi chạy

Nếu ứng dụng khởi động ngắn, không attach kịp hoặc attach bị tắt, có thể cấu hình JFR từ command line lúc launch:

```bash
java -XX:StartFlightRecording:name=startup,settings=profile,duration=2m,filename=C:\temp\startup.jfr -jar app.jar
```

Đây là cách ghi lại cả giai đoạn startup. Nếu chỉ muốn recording dài hạn với overhead thấp, cân nhắc `settings=default` và giới hạn `maxage`/`maxsize`.

Không cần thêm `-XX:+FlightRecorder`: JDK 27 đánh dấu tùy chọn này là deprecated và ghi rõ từ JDK 8u40 nó không còn cần thiết để dùng JFR. Dùng `-XX:StartFlightRecording` khi cần recording từ lúc khởi động.

## Đọc file `.jfr` bằng công cụ dòng lệnh

JDK 27 cung cấp lệnh `jfr` để xem recording mà không cần mở JMC.

```bash
jfr summary C:\temp\checkout-final.jfr
```

`jfr summary` hiển thị số lượng event và dung lượng recording. Để xem event cụ thể:

```bash
jfr print --categories GC --events CPULoad C:\temp\checkout-final.jfr
```

Có thể xuất JSON để xử lý tiếp:

```bash
jfr print --json --events jdk.GarbageCollection C:\temp\checkout-final.jfr
```

`jfr view` tổng hợp event theo view có sẵn; `jfr view all-views file.jfr` liệt kê view, còn `jfr view all-events file.jfr` liệt kê event. Khi file lớn, hãy lọc theo category/event thay vì in toàn bộ dữ liệu.

## Phân tích recording bằng JDK Mission Control

JMC không nằm trong cài đặt JDK thông thường; cần cài JMC riêng. Sau khi mở file `.jfr`, có thể dùng các khu vực phân tích để xem:

| Khu vực trong JMC | Dữ liệu cần quan sát | Câu hỏi chẩn đoán |
|---|---|---|
| Automated Analysis | Các cảnh báo và quy tắc phân tích | Recording có dấu hiệu bottleneck nào đáng điều tra? |
| Code / Method Profiling | Method và stack trace tiêu tốn CPU | Method nào chiếm nhiều thời gian thực thi? |
| Memory / Allocation | Allocation theo class và call site, live set | Loại object nào được tạo nhiều hoặc tăng dần? |
| Garbage Collections | GC event, pause, heap trước/sau GC | GC có liên quan đến latency spike không? |
| Threads | CPU sampling, thread states, thread count | Thread nào chạy nhiều, chờ lâu hoặc bị block? |
| Locks | Lock contention và thời gian chờ | Có tranh chấp đồng bộ làm giảm throughput không? |
| I/O | File và socket read/write | Ứng dụng đang chờ I/O ở đâu? |
| Environment | CPU, memory, OS và process khác | Môi trường có tải cạnh tranh hoặc giới hạn tài nguyên không? |

JMC giúp khoanh vùng giả thuyết, không tự chứng minh quan hệ nhân quả. Ví dụ, một method có nhiều CPU samples là ứng viên cần xem xét; cần xác định workload, tần suất gọi và tác động thực tế trước khi tối ưu.

## Quy trình chẩn đoán có thể tái hiện

Một quy trình thực tế nên bắt đầu bằng câu hỏi cụ thể, sau đó thu dữ liệu trong cùng điều kiện để có thể lặp lại.

### Bước 1: mô tả triệu chứng và giả thuyết

Ví dụ:

- p99 latency tăng khi tải đạt 500 request/giây.
- CPU tăng nhưng throughput không tăng tương ứng.
- Heap sau GC tăng qua từng chu kỳ.
- Thread pool có nhiều thread chờ cùng một lock.
- Thời gian đọc database hoặc gọi HTTP tăng.

Ghi lại mốc bắt đầu/kết thúc, endpoint hoặc tác vụ liên quan, tỷ lệ lỗi và điều kiện tải. Tránh câu mô tả chung như “ứng dụng chậm” mà không có ngưỡng hoặc tình huống tái hiện.

### Bước 2: xác minh process và cấu hình

```bash
java -version
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
```

Ghi lại JDK build, JVM flags, heap sizing, collector, command line và thời gian uptime. Nếu đang so sánh hai bản ứng dụng, hãy xác nhận chúng dùng cùng JDK, cùng cấu hình và cùng tài nguyên cấp phát.

### Bước 3: ghi baseline và tái hiện workload

Định nghĩa workload trước khi chạy:

- Cùng tập dữ liệu, kích thước dữ liệu và trạng thái cache ban đầu.
- Cùng request mix, tỷ lệ đọc/ghi, concurrency và tốc độ gửi tải.
- Cùng thời lượng warmup và measurement.
- Cùng JDK build, JVM flags, heap, GC, container CPU/memory limits.
- Hạn chế tiến trình nền và tải cạnh tranh; ghi lại nếu không thể loại bỏ.

Tạo một lần chạy baseline bằng phiên bản hiện tại. Lưu command line, cấu hình, log, JFR recording và các số đo chính.

### Bước 4: warmup trước khi lấy số đo

JVM có JIT compilation, class loading, profile collection và các cache được làm nóng theo thời gian. Kết quả ngay sau khi process khởi động có thể phản ánh startup và compilation thay vì steady state.

Với workload phục vụ lâu dài, chạy cùng loại tải trong giai đoạn warmup trước khi bắt đầu đo. Không đưa thời gian warmup vào số đo steady-state. Nếu mục tiêu là đo startup hoặc cold start, hãy tách nó thành một thí nghiệm riêng và giữ cùng điều kiện cho mọi lần chạy.

### Bước 5: ghi JFR trong cửa sổ đo

Sau warmup, bắt đầu recording có thời lượng cố định, ví dụ hai phút với `profile.jfc`. Tái hiện workload trong suốt cửa sổ này, rồi dừng hoặc để recording tự kết thúc. Dùng JMC để tìm method nóng, allocation, GC, lock hoặc I/O có liên quan đến triệu chứng.

Nếu cần theo dõi liên tục trong production, dùng `default.jfc` và giới hạn tuổi/dung lượng. Khi sự cố xuất hiện, dump phần recording quanh khoảng thời gian đó. Không bật toàn bộ event profiling nặng liên tục nếu chưa có lý do.

### Bước 6: lặp lại và so sánh

Chạy nhiều lượt độc lập với cùng điều kiện. Có thể bắt đầu với 5 lượt đo cho mỗi phiên bản như một quy tắc thực hành, sau đó tăng số lượt nếu kết quả biến động lớn. Nếu có thể, chạy xen kẽ baseline và candidate để giảm ảnh hưởng của nhiệt độ CPU, tải nền hoặc thay đổi môi trường theo thời gian.

Báo cáo median, độ phân tán và các percentile phù hợp. Với API latency, thường theo dõi p50, p95, p99 và error rate; với throughput, báo request/second cùng mức CPU và memory. Không chỉ báo giá trị trung bình nếu đuôi phân phối mới là vấn đề người dùng gặp.

### Bước 7: thay đổi một biến và kiểm chứng lại

Nếu thay đổi thuật toán, heap size, GC flags và thread pool cùng lúc, sẽ khó biết yếu tố nào tạo ra khác biệt. Thay đổi một nhóm biến có chủ đích, ghi lại cấu hình, rồi chạy lại cùng quy trình. Sau khi xác nhận hiệu năng, kiểm tra correctness và hành vi dưới tải gần production.

## Dùng JMH cho microbenchmark

JFR giúp quan sát ứng dụng thật dưới workload; JMH được thiết kế để xây dựng và chạy benchmark cho đoạn code Java nhỏ. Không nên dùng một vòng `for` tự viết rồi lấy thời gian một lần làm kết luận microbenchmark: kết quả có thể bị ảnh hưởng bởi JIT, dead-code elimination, constant folding, allocation và các tác động của chính harness.

Ví dụ benchmark có warmup, measurement và fork:

```java
import java.util.stream.IntStream;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class SumBenchmark {
    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, 100_000).toArray();
    }

    @Benchmark
    public long sum() {
        long result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }
}
```

Trong ví dụ:

- `@Warmup` chỉ định 5 warmup iterations, mỗi iteration một giây.
- `@Measurement` thu 5 measurement iterations, mỗi iteration một giây.
- `@Fork(3)` chạy benchmark trong ba JVM fork riêng để giảm ảnh hưởng trạng thái JVM giữa các lần chạy.
- `@Setup(Level.Trial)` tạo dữ liệu ngoài phần code được đo.
- Method benchmark trả về kết quả để harness quan sát giá trị tính toán.

Các giá trị trên là điểm bắt đầu minh họa, không phải cấu hình tối ưu cho mọi benchmark. Điều chỉnh thời lượng, số iteration, fork và state theo độ ổn định của workload. OpenJDK khuyến nghị tạo project JMH độc lập bằng Maven archetype; chạy benchmark trong IDE có môi trường khó kiểm soát hơn và kết quả kém tin cậy hơn.

JMH không thay thế load test hoặc JFR của một service đang chạy. Dùng JMH để so sánh một phép tính cô lập; dùng load test cùng JFR để đánh giá ảnh hưởng trên ứng dụng tích hợp.

## Vì sao một snapshot không phải benchmark?

| Dữ liệu | Nó cho biết điều gì | Không thể kết luận một mình |
|---|---|---|
| Một lần `jcmd Thread.print` | Thread state tại thời điểm lấy snapshot | Thread luôn bị block hoặc deadlock kéo dài |
| Một lần `GC.heap_info` | Heap tại thời điểm chụp | Heap có xu hướng tăng hoặc memory leak |
| Một `GC.class_histogram` | Số lượng/kích thước object theo class tại một thời điểm | Tốc độ allocation hoặc nguyên nhân tăng heap |
| Một JFR recording | Event trong một cửa sổ thời gian và workload cụ thể | Mọi workload khác sẽ có cùng bottleneck |
| Một lượt benchmark | Một quan sát trong một lần chạy | Candidate nhanh hơn một cách ổn định |

Muốn kết luận xu hướng, cần chuỗi quan sát theo thời gian hoặc nhiều lần chạy độc lập. Một snapshot có thể giúp đặt giả thuyết; recording và phép đo lặp lại giúp kiểm chứng giả thuyết.

## Kiểm soát overhead và bảo vệ dữ liệu chẩn đoán

- Ưu tiên `default.jfc` cho recording dài hạn; chỉ dùng `profile.jfc` trong cửa sổ ngắn khi cần thêm event.
- Chú ý impact của `jcmd`: `Thread.print` có impact medium; `GC.class_histogram` và `GC.heap_dump` có impact high.
- Không chạy heap dump hoặc path-to-GC-roots trong giờ cao điểm nếu chưa đánh giá pause, dung lượng file và I/O.
- Recording JFR có thể chứa command line, system properties, environment variables, tên class, stack trace và đường dẫn. Xem recording như dữ liệu vận hành nhạy cảm; giới hạn quyền đọc và kiểm tra trước khi chia sẻ ra ngoài.
- **JDK 27 bổ sung JFR In-Process Data Redaction (JEP 536):** mặc định JFR che các command-line argument và giá trị ban đầu của environment variable/system property được nhận diện là nhạy cảm trước khi ghi vào recording. Đây là bảo vệ best-effort cho các event cụ thể, không phải cam kết mọi secret trong mọi event hoặc custom event đều được che.
- `-XX:FlightRecorderOptions:redact-key` lọc key của environment variable và system property; `redact-argument` lọc command-line argument. Bộ lọc dùng glob `*` và `?`, không phân biệt hoa thường. Thêm `+` trước danh sách để mở rộng bộ lọc mặc định; nếu bỏ `+`, danh sách mới thay thế bộ lọc mặc định. Giá trị `none` tắt bộ lọc tương ứng.
- Xem các bộ lọc mặc định và cú pháp trên đúng runtime bằng `java -XX:FlightRecorderOptions:help`. Không tắt redaction mặc định trong môi trường production chỉ để tiện phân tích.
- Redaction không thay thế việc kiểm soát quyền truy cập file `.jfr`. Kiểm tra nội dung trước khi chia sẻ; có thể dùng `jfr scrub` để lọc bỏ event hoặc nhóm event không nên chia sẻ khỏi file đã ghi.
- Dùng recording có thời hạn và giới hạn dung lượng. Dọn file `.jfr` sau khi hoàn tất phân tích theo chính sách lưu trữ.
- Không bật `-XX:+FlightRecorder` trong cấu hình mới; tùy chọn này đã deprecated và không cần thiết để sử dụng JFR.

## Quy trình mẫu từ attach đến phân tích

Ví dụ hoàn chỉnh trên JDK 27, với PID giả định `12345`:

```bash
# 1. Xác định process và xác minh runtime
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line

# 2. Xem command và option JFR có trên JVM đích
jcmd 12345 help JFR.start

# 3. Bắt đầu recording trong cửa sổ tái hiện workload
jcmd 12345 JFR.start name=api-investigation settings=profile duration=2m filename=C:\temp\api-investigation.jfr

# 4. Kiểm tra recording nếu cần
jcmd 12345 JFR.check name=api-investigation

# 5. Sau khi file được ghi, xem summary và event cần thiết
jfr summary C:\temp\api-investigation.jfr
jfr print --categories GC --events CPULoad C:\temp\api-investigation.jfr
```

Mở `api-investigation.jfr` bằng JMC để xem timeline, CPU, allocation, GC, threads, locks và I/O. Lặp lại cùng workload trên baseline và candidate; so sánh các số đo ở cùng cửa sổ steady-state.

### Bổ sung bộ lọc redaction trên JDK 27

Nếu ứng dụng có key nhạy cảm riêng của tổ chức, hãy thêm bộ lọc của ứng dụng mà vẫn giữ các bộ lọc mặc định:

```bash
java '-XX:FlightRecorderOptions:redact-key=+*db*password*;*service*token*,redact-argument=+*api*key*' \
     -XX:StartFlightRecording:settings=profile,filename=app.jfr \
     -jar app.jar
```

Trong ví dụ, `+` giữ các mẫu mặc định rồi thêm các mẫu riêng. Cần đặt toàn bộ giá trị JVM option trong dấu nháy vì dấu `;` là ký tự phân tách filter và cũng có ý nghĩa đặc biệt với shell. Kiểm tra option thực tế bằng `-XX:FlightRecorderOptions:help`; sau đó xác minh recording:

```bash
jfr print --events jdk.JVMInformation,jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable app.jfr
```

Redaction chỉ áp dụng cho các event được JDK 27 mô tả: `redact-key` tác động đến `jdk.InitialSystemProperty`, `jdk.InitialEnvironmentVariable` và một số trường trong `jdk.JVMInformation`; `redact-argument` tác động đến command line trong `jdk.JVMInformation`, `java.command` trong `jdk.InitialSystemProperty` và chuỗi command line tương ứng trong `jdk.InitialEnvironmentVariable`. Các event khác, ví dụ `jdk.ProcessStart` hoặc `jdk.InitialSecurityProperty`, không được các bộ lọc này che tự động.

## Tóm tắt cách chọn công cụ

| Câu hỏi | Công cụ/cách làm |
|---|---|
| JVM đang chạy bằng JDK và flags nào? | `jcmd VM.version`, `VM.command_line`, `VM.flags` |
| Security properties nào đang hoạt động? | `jcmd VM.security_properties` (JDK 27+) |
| Thread đang chạy, chờ hoặc block ở đâu? | `jcmd Thread.print`, sau đó đối chiếu nhiều snapshot/JFR |
| Điều gì xảy ra trong lúc latency tăng? | JFR recording trên đúng cửa sổ workload |
| Method, allocation, GC, lock hoặc I/O nào đáng nghi? | Mở JFR bằng JMC |
| File recording có event gì và dung lượng bao nhiêu? | `jfr summary`, `jfr print`, `jfr view` |
| Một method nhỏ nhanh hơn hay chậm hơn? | JMH với warmup, measurement iterations và fork |
| Một phiên bản service có tốt hơn dưới tải thực không? | Workload cố định, warmup, nhiều lần chạy, JFR và số đo latency/throughput |

## Tài liệu tham khảo

- [The `jcmd` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — điều kiện attach, PID, diagnostic commands, JFR start/check/dump/stop và impact.
- [Diagnostic Tools — Java SE 27 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — jcmd, JFR, JMC, event types, recording templates và quy trình troubleshooting.
- [Flight Recorder Configurations — Java SE 27](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) — `default.jfc`, `profile.jfc` và cách tạo custom settings.
- [The `jfr` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `summary`, `print`, `view`, `configure`, `metadata` và `scrub`.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `DisableAttachMechanism`, `StartFlightRecording` và trạng thái deprecated của `-XX:+FlightRecorder`.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `VM.security_properties` và JFR In-Process Data Redaction được bổ sung trong JDK 27.
- [JEP 536: JFR In-Process Data Redaction](https://openjdk.org/jeps/536) — che dữ liệu nhạy cảm trong command-line arguments, environment variables và system properties trước khi dữ liệu được ghi vào JFR.
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — xác nhận JFR In-Process Data Redaction được tích hợp trong JDK 27.
- [JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html) — JMC, JVM Browser, JMX Console và phân tích JFR.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — mục đích JMH, cách dựng benchmark project và khuyến nghị chạy độc lập để tăng độ tin cậy.
