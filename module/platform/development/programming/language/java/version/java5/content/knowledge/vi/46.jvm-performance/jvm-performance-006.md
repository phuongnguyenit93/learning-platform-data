# System.nanoTime cho đo khoảng thời gian

## 1. Vì sao cần đồng hồ đo thời gian trôi qua?

Một ứng dụng Java thường cần biết một thao tác mất bao lâu, một request đã chờ bao lâu, một tác vụ có vượt deadline hay không, hoặc một thay đổi có cải thiện hiệu năng không. Đây là các câu hỏi về **thời gian trôi qua** (elapsed time), không phải thời điểm theo lịch.

Java cung cấp `System.nanoTime()` từ Java 5 để đo khoảng thời gian. Method này đọc một nguồn thời gian độ phân giải cao của JVM. Giá trị trả về là một mốc tùy ý, không phải số nanosecond kể từ Unix epoch và không thể dùng làm timestamp.

Quy tắc cơ bản:

1. Đọc `System.nanoTime()` ngay trước thao tác.
2. Đọc lại sau khi thao tác kết thúc.
3. Lấy hiệu `end - start` để có thời lượng nanosecond.
4. Chỉ chuyển đơn vị khi cần hiển thị hoặc truyền cho API khác.

Trong module `JAVA_VERSION_JAVA5`, chủ đề này là nền tảng cho đo latency, timeout, deadline và phân tích hiệu năng. Các nguyên tắc vẫn áp dụng trong JDK hiện đại; API `System.nanoTime()` không bị thay thế bởi đồng hồ lịch.

## 2. nanoTime khác currentTimeMillis

Java có hai method thường được nhầm lẫn:

| Method | Mục đích | Đặc điểm |
| --- | --- | --- |
| `System.nanoTime()` | Đo thời gian trôi qua | Mốc tùy ý, độ phân giải cao, dùng hiệu hai lần đọc |
| `System.currentTimeMillis()` | Lấy thời gian lịch | Millisecond kể từ Unix epoch, có thể bị điều chỉnh bởi đồng hồ hệ thống |

`currentTimeMillis()` phù hợp để tạo timestamp cho log, lưu thời điểm tạo bản ghi hoặc hiển thị ngày giờ. Nó không phù hợp để đo thời lượng vì đồng hồ hệ thống có thể được đồng bộ NTP, chỉnh thủ công hoặc thay đổi theo chính sách hệ điều hành.

Ví dụ, nếu đồng hồ lịch bị chỉnh lùi trong lúc request đang chạy, phép trừ hai lần đọc `currentTimeMillis()` có thể cho thời lượng âm hoặc sai lệch. `nanoTime()` được thiết kế cho phép đo elapsed time và không phụ thuộc vào việc đồng hồ lịch được chỉnh.

Không dùng `nanoTime()` để trả lời câu hỏi “bây giờ là mấy giờ?”. Không dùng `currentTimeMillis()` để quyết định một timeout đã trôi qua bao lâu.

## 3. Mốc nanoTime là tùy ý

Giá trị trả về của `System.nanoTime()` có thể âm, dương hoặc thay đổi theo lần khởi động JVM. Không có ý nghĩa nếu đọc một giá trị riêng lẻ rồi diễn giải nó thành thời điểm thực.

Chỉ hiệu giữa hai lần đọc trong cùng một JVM mới có ý nghĩa đo thời lượng:

```java
long start = System.nanoTime();

// Thực hiện công việc cần đo.
performOperation();

long elapsedNanos = System.nanoTime() - start;
```

Không lưu giá trị nanoTime vào database như timestamp, không gửi giá trị đó sang máy khác để so sánh, và không so sánh trực tiếp với `currentTimeMillis()`. Hai loại mốc có epoch và semantics khác nhau.

Nếu cần ghi nhận thời điểm sự kiện, lấy wall-clock timestamp riêng. Nếu cần thời lượng, lấy hiệu nanoTime riêng. Hai dữ liệu có thể được ghi cùng một bản ghi telemetry nhưng không được thay thế cho nhau.

## 4. Đo một thao tác cơ bản

Mẫu đo phổ biến nhất:

```java
long start = System.nanoTime();

doWork();

long elapsed = System.nanoTime() - start;

System.out.println("Elapsed: " + elapsed + " ns");
```

Phép trừ nên thực hiện trực tiếp trên hai giá trị `long`. Không cần kiểm tra `end >= start`; phép kiểm tra đó có thể sai khi bộ đếm cuộn vòng. Cách dùng hiệu `end - start` vẫn đúng với các khoảng thời gian nhỏ hơn khoảng một nửa miền biểu diễn của `long`.

Nên đặt điểm bắt đầu ngay trước vùng cần đo và điểm kết thúc ngay sau vùng đó. Nếu đặt quá rộng, thời lượng sẽ bao gồm cả setup, logging, cấp phát dữ liệu hoặc công việc không thuộc mục tiêu đo.

Nếu thao tác có thể ném exception, quyết định rõ có cần đo cả thời gian thất bại hay không. Có thể ghi thời lượng trong `finally` để bao gồm cả đường thành công và thất bại.

## 5. Độ chính xác và độ phân giải không giống nhau

Tên method có chữ “nano” không có nghĩa mọi phép đo đều chính xác tới từng nanosecond.

- **Đơn vị biểu diễn:** giá trị được trả về theo nanosecond.
- **Độ phân giải (resolution):** khoảng thời gian nhỏ nhất mà nguồn đồng hồ thực sự phân biệt được.
- **Độ chính xác (accuracy):** mức độ gần với thời lượng thực tế.
- **Chi phí đọc đồng hồ:** thời gian mà chính lời gọi `nanoTime()` tiêu thụ.

Độ phân giải phụ thuộc hệ điều hành, phần cứng, JVM và runtime environment. Nhiều lần đọc liên tiếp có thể trả về cùng một giá trị; một khoảng cực ngắn có thể nhỏ hơn độ phân giải hữu hiệu.

Với thao tác nhanh hơn hoặc gần bằng chi phí đo, kết quả bị chi phối bởi overhead. Đừng diễn giải một con số nanosecond như phép đo tuyệt đối chính xác của CPU.

## 6. Chuyển đổi đơn vị đúng cách

`System.nanoTime()` trả về `long` nanosecond. Có thể đổi sang millisecond hoặc đơn vị khác bằng `TimeUnit`, API có từ Java 5:

```java
import java.util.concurrent.TimeUnit;

long elapsedNanos = System.nanoTime() - start;

long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

long elapsedMicros =
        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
```

Các phép chuyển đổi về đơn vị lớn hơn thường bỏ phần lẻ. Ví dụ, 1.900.000 nanosecond đổi sang millisecond sẽ thành 1 millisecond. Nếu cần hiển thị số thập phân, giữ nanosecond cho tới bước định dạng:

```java
double elapsedMillis = elapsedNanos / 1_000_000.0;
double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
```

Tránh chia hai số nguyên rồi mới gán vào `double`, vì phần lẻ đã bị loại bỏ. Cũng không nhân thời lượng lớn với một hằng số nếu phép nhân có thể tràn `long`; dùng `TimeUnit` hoặc đổi sang kiểu số thực ở bước trình bày.

## 7. Phép trừ và hiện tượng tràn long

`long` là số nguyên có dấu 64-bit. Giá trị nanoTime tăng theo nguồn đồng hồ và cuối cùng có thể cuộn vòng. Java API lưu ý hiệu hai lần đọc chỉ đảm bảo tính toán đúng cho khoảng thời gian nhỏ hơn khoảng 292 năm (xấp xỉ một nửa chu kỳ biểu diễn nanosecond có dấu).

Trong ứng dụng thông thường, timeout và benchmark ngắn hơn giới hạn đó rất nhiều. Cách viết đúng là:

```java
long start = System.nanoTime();

// ... công việc ...

long elapsed = System.nanoTime() - start;
if (elapsed >= timeoutNanos) {
    handleTimeout();
}
```

Không viết điều kiện `System.nanoTime() >= start + timeoutNanos` như cách kiểm tra deadline tổng quát. Phép cộng deadline có thể tràn và so sánh tuyệt đối không tận dụng được tính chất của hiệu modulo. Dùng hiệu thời gian hoặc API timeout của thư viện đồng thời.

Khi nhận một giá trị thời lượng từ cấu hình, xác thực nó là không âm và nằm trong giới hạn nghiệp vụ. Đừng để một timeout cực lớn hoặc số âm vô tình biến thành chờ vô hạn.

## 8. Dùng nanoTime để kiểm tra timeout

Để tự kiểm tra timeout, ghi lại mốc bắt đầu rồi so sánh thời lượng đã trôi qua với giới hạn:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long start = System.nanoTime();

while (!operationCompleted()) {
    long elapsed = System.nanoTime() - start;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        throw new RuntimeException("Operation timed out");
    }

    waitForProgress(remaining);
}
```

`waitForProgress()` là phần điều phối riêng của ứng dụng, phải có khả năng chờ hữu hạn và thức dậy khi có tiến triển. Không dùng vòng lặp bận (busy spin) để liên tục đọc nanoTime vì nó tiêu thụ CPU và có thể làm chậm chính công việc cần hoàn tất.

Nếu thư viện đã có overload nhận timeout và `TimeUnit`, ưu tiên dùng API đó. Những API đồng thời chuẩn như `BlockingQueue.poll(timeout, unit)`, `Future.get(timeout, unit)` và `Condition.awaitNanos()` giúp quản lý timeout đúng hơn, tránh tự viết vòng lặp chờ.

## 9. Dùng Condition.awaitNanos cho deadline

`Condition.awaitNanos(long)` trả về thời gian ước lượng còn lại sau khi thức dậy. Đây là cách hữu ích để chờ một điều kiện với timeout mà vẫn xử lý được wakeup sớm:

```java
lock.lockInterruptibly();
try {
    long remaining = timeoutNanos;

    while (!ready && remaining > 0L) {
        remaining = condition.awaitNanos(remaining);
    }

    if (!ready) {
        throw new TimeoutException("Timed out waiting for ready");
    }
} finally {
    lock.unlock();
}
```

Vòng lặp `while` là cần thiết vì condition có thể thức dậy do signal khi điều kiện chưa đúng, hoặc do spurious wakeup. Luôn kiểm tra lại predicate dưới lock.

`awaitNanos()` có từ Java 5 và được thiết kế cho thời lượng chờ. Nếu API đã cung cấp kết quả remaining time, dùng giá trị trả về để tiếp tục thay vì tự dựng deadline bằng phép cộng dễ tràn.

## 10. Ưu tiên timeout API có sẵn

Nhiều API Java hiện đại đã nhận timeout cùng `TimeUnit`. Chúng giúp giảm lỗi tính deadline và xử lý interrupt:

```java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (TimeoutException e) {
    future.cancel(true);
    handleTimeout(e);
}
```

Với queue:

```java
Item item = queue.poll(500, TimeUnit.MILLISECONDS);
if (item == null) {
    handleNoItemBeforeTimeout();
}
```

Các API này không bảo đảm tác vụ bị hủy sẽ dừng ngay lập tức. `cancel(true)` yêu cầu interrupt; task phải hợp tác với interrupt hoặc timeout của tài nguyên bên dưới. `nanoTime()` giúp đo thời lượng và kiểm tra deadline, nhưng không tự hủy công việc, đóng socket hoặc giải phóng lock.

## 11. Timeout khác timestamp và deadline nghiệp vụ

Deadline có thể được biểu diễn theo hai cách tùy mục đích:

- **Deadline theo thời lượng trong tiến trình:** tính bằng nanoTime, phù hợp với “còn tối đa 2 giây”.
- **Deadline theo lịch:** biểu diễn thời điểm cụ thể, ví dụ “hạn xử lý lúc 15:00 UTC”, phù hợp với timestamp và lịch nghiệp vụ.

Nếu request nhận deadline tuyệt đối từ hệ thống khác, cần chuyển đổi theo protocol và clock policy một cách rõ ràng. Không gửi trực tiếp mốc nanoTime qua mạng vì mốc này chỉ có ý nghĩa trong một JVM.

Một pattern thường dùng là nhận wall-clock deadline, xác định thời lượng còn lại theo đồng hồ lịch tại biên hệ thống, sau đó dùng monotonic elapsed time để thực thi timeout nội bộ. Cần cân nhắc sai lệch đồng hồ giữa các máy và quy tắc khi deadline đã hết.

## 12. Đo nhiều giai đoạn trong một request

Một request có thể gồm parse, xác thực, truy vấn database và serialize response. Đo từng giai đoạn giúp tìm nơi tạo độ trễ:

```java
long requestStart = System.nanoTime();

long parseStart = System.nanoTime();
Request request = parse(input);
long parseNanos = System.nanoTime() - parseStart;

long queryStart = System.nanoTime();
Data data = repository.load(request);
long queryNanos = System.nanoTime() - queryStart;

long encodeStart = System.nanoTime();
byte[] response = encode(data);
long encodeNanos = System.nanoTime() - encodeStart;

long totalNanos = System.nanoTime() - requestStart;
recordTimings(parseNanos, queryNanos, encodeNanos, totalNanos);
```

Tổng thời gian có thể không bằng tổng các stage nếu còn thời gian nằm ngoài các vùng đo, ví dụ queueing, scheduling hoặc callback. Nếu các stage lồng nhau, cộng duration có thể đếm trùng thời gian.

Đặt tên metric có đơn vị rõ ràng, ví dụ `request_duration_nanos` hoặc xuất duration theo giây theo convention của hệ thống metrics. Tránh dùng tên mơ hồ như `time`.

## 13. Đo thời gian trong code đồng thời

Trong ứng dụng đa luồng, một phép đo quanh `submit()` chỉ đo thời gian đưa task vào executor, không đo thời gian task hoàn tất. Muốn đo end-to-end, bắt đầu trước submit và kết thúc sau khi nhận kết quả:

```java
long start = System.nanoTime();

Future<Result> future = executor.submit(task);
Result result = future.get();

long endToEndNanos = System.nanoTime() - start;
consume(result);
```

Muốn đo thời gian thực thi bên trong task, đặt mốc bắt đầu và kết thúc bên trong `Callable`/`Runnable`, rồi xuất kết quả đo riêng. Hai metric trả lời hai câu hỏi khác nhau: thời gian chờ + thực thi ở phía caller, và thời gian task thực sự chạy ở worker.

Trong môi trường concurrent, elapsed time có thể bao gồm queue wait, lock contention, scheduler delay, I/O và GC pause. Không gọi toàn bộ duration đó là CPU time.

## 14. Wall-clock, elapsed time và CPU time

Ba khái niệm thường bị trộn lẫn:

| Loại thời gian | Trả lời câu hỏi | API/công cụ phù hợp |
| --- | --- | --- |
| Wall-clock timestamp | Sự kiện xảy ra lúc nào? | `System.currentTimeMillis()`, `Instant.now()` |
| Elapsed time | Bao lâu đã trôi qua? | `System.nanoTime()` |
| CPU time | Thread/process thực sự dùng CPU bao lâu? | `ThreadMXBean` nếu JVM hỗ trợ, JFR hoặc profiler |

Một request mất 500 ms elapsed time không có nghĩa thread dùng 500 ms CPU. Thread có thể chờ database 450 ms và dùng CPU 50 ms.

`ThreadMXBean` có thể cung cấp CPU time theo thread khi runtime hỗ trợ và đã bật capability tương ứng. Đây là metric khác với nanoTime. Khi điều tra CPU, dùng CPU time hoặc profiler; khi điều tra latency, dùng elapsed time và phân rã các giai đoạn.

## 15. Đo benchmark không giống đo một request

Một phép đo đơn giản quanh một method hữu ích để ghi latency của thao tác thực tế, nhưng chưa đủ để kết luận implementation nào nhanh hơn. Kết quả có thể bị ảnh hưởng bởi:

- JIT compilation và tiered compilation.
- Class loading và khởi tạo lazy.
- Garbage collection và allocation.
- CPU frequency scaling, scheduler và tải máy.
- Cache nóng/lạnh và dữ liệu đầu vào.
- Dead-code elimination hoặc tối ưu hóa của JIT.
- Overhead của chính instrumentation.

Không lấy một lần chạy làm kết luận benchmark. Chạy nhiều iteration, nhiều process fork khi phù hợp, dùng dữ liệu đại diện và so sánh phân phối thay vì chỉ một giá trị.

## 16. Vì sao vòng lặp tự viết dễ cho kết quả sai?

Ví dụ benchmark ngây thơ:

```java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    calculateSomething();
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

Đoạn code có thể đo được một khoảng thời gian, nhưng kết quả chưa chắc phản ánh chi phí thực tế của một lời gọi. JIT có thể inline, loại bỏ phép tính không tạo kết quả quan sát được, hoist invariant hoặc tối ưu toàn bộ vòng lặp.

Ngoài ra, vòng lặp có thể bao gồm overhead của loop counter và branch. Nếu method cấp phát object, GC có thể xảy ra trong vùng đo. Nếu chạy ngay sau startup, phần đầu có thể chịu class loading và compilation.

Dùng đoạn code này cho phép đo thô trong ứng dụng hoặc kiểm tra nhanh, không dùng làm bằng chứng duy nhất cho quyết định tối ưu hiệu năng.

## 17. Dùng JMH cho microbenchmark

JMH (Java Microbenchmark Harness) là công cụ benchmark dành cho JVM, được duy trì trong hệ sinh thái OpenJDK. JMH xử lý warmup, measurement iteration, fork, state và tiêu thụ kết quả để giảm một số sai lệch thường gặp trong benchmark tự viết.

Ví dụ cấu trúc benchmark:

```java
@State(Scope.Thread)
public class ParseBenchmark {
    @Param({"12345", "987654"})
    public String input;

    @Benchmark
    public int parseInteger() {
        return Integer.parseInt(input);
    }
}
```

Đây là ví dụ cấu trúc; cần tạo project benchmark theo phiên bản JMH hiện hành và cấu hình build riêng. JMH không thuộc JDK và không phải API Java 5. Dùng nó trong môi trường JDK hiện đại khi cần so sánh microbenchmark.

Không thêm `System.nanoTime()` thủ công vào từng vòng lặp benchmark JMH. Harness tự đo và điều phối iteration; benchmark method nên mô tả đúng thao tác cần so sánh.

## 18. Warmup, measurement và fork

Benchmark JVM nên tách ba giai đoạn:

- **Warmup:** cho class loading, JIT và runtime đạt trạng thái ổn định hơn.
- **Measurement:** thu thập mẫu sau warmup theo cấu hình đã chọn.
- **Fork:** chạy benchmark trong JVM process mới để giảm ảnh hưởng trạng thái giữa các lần chạy.

Một benchmark tốt cần ghi lại JDK vendor/version, JVM flags, CPU, hệ điều hành, số thread, dữ liệu đầu vào, phiên bản thư viện và cấu hình JMH. Nếu benchmark trên container, ghi nhận CPU quota và memory limit.

Warmup không làm mọi yếu tố trở nên cố định. GC, OS scheduling, CPU throttling và tải máy vẫn có thể tạo biến động. Chạy benchmark trong môi trường có kiểm soát và lặp lại để kiểm tra độ ổn định.

## 19. Đo latency production và phân vị

Trong production, đo latency bằng nanoTime quanh ranh giới request hoặc stage. Nên lưu histogram để tính percentile như p50, p95 và p99.

Average có thể che khuất tail latency. Ví dụ, phần lớn request hoàn tất nhanh nhưng một nhóm nhỏ bị queue dài hoặc GC pause có thể làm p99 tăng mạnh.

Các nguyên tắc:

- Ghi duration bằng đơn vị nhất quán.
- Dùng histogram hoặc distribution summary phù hợp.
- Tách thời gian queue, service và end-to-end nếu có thể.
- Gắn nhãn metric với cardinality thấp.
- Không ghi một metric time series cho mỗi request ID.
- Dùng sampling hoặc tracing có kiểm soát cho phân tích chi tiết.

Không tính percentile bằng cách lấy trung bình các percentile của nhiều instance. Cần hợp nhất histogram/bucket theo cách mà hệ metrics hỗ trợ.

## 20. Chi phí và vị trí đặt instrumentation

Mỗi lần gọi nanoTime có chi phí. Đặt quá nhiều phép đo trong vòng lặp cực nóng có thể làm thay đổi workload và tạo overhead đáng kể.

Hãy đo ở ranh giới có ý nghĩa: request, task, I/O operation, queue wait hoặc stage nghiệp vụ. Nếu cần profiling chi tiết theo method, dùng JFR hoặc profiler thay vì chèn timestamp vào mọi dòng code.

Instrumentation nên:

- Có thể bật/tắt hoặc lấy mẫu theo policy.
- Không tạo object lớn trên hot path.
- Không ghi log đồng bộ cho từng lần đo.
- Không giữ lock chung khi xuất metric.
- Không làm tăng cardinality không giới hạn.
- Dùng buffer hoặc exporter có giới hạn và xử lý backpressure.

Đo lường tốt phải đủ thông tin để ra quyết định mà không làm thay đổi đáng kể hành vi hệ thống.

## 21. Kiểm thử logic timeout bằng ticker có thể thay thế

Code gọi trực tiếp `System.nanoTime()` khó kiểm thử chính xác vì thời gian thật tiếp tục trôi. Có thể bọc nguồn thời gian bằng interface nhỏ để inject clock giả:

```java
public interface Ticker {
    long read();
}

public final class SystemTicker implements Ticker {
    public long read() {
        return System.nanoTime();
    }
}
```

Trong unit test, dùng fake ticker trả về các giá trị được điều khiển:

```java
public final class FakeTicker implements Ticker {
    private long nanos;

    public long read() {
        return nanos;
    }

    public void advance(long deltaNanos) {
        nanos += deltaNanos;
    }
}
```

Logic timeout nhận `Ticker` qua constructor hoặc method parameter. Test có thể tăng thời gian giả để xác minh boundary, timeout và retry mà không phải `Thread.sleep()`.

Fake ticker nên kiểm thử cả trường hợp thời gian bằng đúng timeout, nhỏ hơn timeout và lớn hơn timeout. Nếu code hỗ trợ thời lượng dài, thêm test mô phỏng `long` wrap-around và bảo đảm phép so sánh dùng hiệu thay vì so sánh mốc tuyệt đối.

## 22. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng `currentTimeMillis()` để đo duration | Đồng hồ lịch có thể bị chỉnh | Dùng `nanoTime()` |
| Xem giá trị nanoTime là timestamp | Mốc bắt đầu tùy ý | Chỉ dùng hiệu hai lần đọc |
| So sánh `end >= start` | Có thể sai khi bộ đếm cuộn vòng | Tính `end - start` |
| Dùng `start + timeout` rồi so sánh trực tiếp | Phép cộng deadline có thể tràn | So sánh elapsed với timeout |
| Nghĩ nanosecond nghĩa là chính xác từng ns | Resolution phụ thuộc runtime/phần cứng | Đo đủ dài và lặp lại |
| Đổi sang millisecond quá sớm | Mất phần lẻ | Giữ nanosecond đến bước hiển thị |
| Đo một lần rồi kết luận | JIT, GC và scheduler làm kết quả nhiễu | Warmup, lặp lại và dùng JMH |
| Benchmark method không tạo kết quả quan sát được | JIT có thể loại bỏ phép tính | Dùng JMH và tiêu thụ kết quả |
| Gọi elapsed là CPU time | Duration gồm cả thời gian chờ | Dùng ThreadMXBean/JFR cho CPU |
| Dùng nanoTime giữa hai JVM | Mốc không chia sẻ giữa process | Đo duration trong cùng JVM |
| Busy spin để chờ timeout | Tiêu thụ CPU và làm tăng tải | Dùng API chờ có timeout |
| Instrument mọi lệnh nhỏ | Overhead làm méo kết quả | Đặt ranh giới đo có ý nghĩa |

## 23. Bài tập tự đánh giá

### Bài 1. Chọn API

Cần đo thời gian xử lý một request trong 250 ms. Dùng `currentTimeMillis()` hay `nanoTime()`?

**Đáp án:** Dùng `System.nanoTime()` trước và sau request rồi lấy hiệu. `currentTimeMillis()` dành cho timestamp lịch.

### Bài 2. Mốc tùy ý

Vì sao không lưu kết quả `System.nanoTime()` làm thời điểm tạo bản ghi?

**Đáp án:** Mốc bắt đầu là tùy ý và chỉ có ý nghĩa khi lấy hiệu trong cùng JVM. Dùng wall-clock timestamp cho thời điểm thực.

### Bài 3. Overflow

Vì sao kiểm tra `end >= start` không phải cách tốt để xác minh thời lượng?

**Đáp án:** Bộ đếm có thể cuộn vòng. Phép trừ `end - start` là cách API được thiết kế để tính elapsed time trong khoảng hợp lệ.

### Bài 4. Precision

`nanoTime()` trả đơn vị nanosecond có nghĩa đồng hồ thay đổi mỗi nanosecond không?

**Đáp án:** Không. Đơn vị biểu diễn và độ phân giải thực tế là hai khái niệm khác nhau.

### Bài 5. Timeout

Vì sao nên dùng `Future.get(timeout, TimeUnit)` thay vì tự polling liên tục?

**Đáp án:** API timeout chuẩn quản lý thời gian chờ và exception phù hợp, tránh busy loop và lỗi deadline tự viết.

### Bài 6. Benchmark

Vì sao cần warmup khi benchmark Java?

**Đáp án:** JVM có class loading và JIT compilation; các iteration đầu có thể không đại diện trạng thái chạy ổn định.

### Bài 7. CPU time

Request mất 1 giây elapsed có nghĩa thread dùng CPU 1 giây không?

**Đáp án:** Không. Request có thể chờ I/O, lock, queue hoặc scheduler. CPU time cần đo riêng.

### Bài 8. Test timeout

Làm sao kiểm thử timeout mà không phụ thuộc `Thread.sleep()`?

**Đáp án:** Inject một `Ticker` và dùng fake ticker để điều khiển thời gian trong test.

## 24. Checklist sử dụng trong production

1. Dùng `System.nanoTime()` cho duration và timeout trong cùng JVM.
2. Dùng wall-clock API riêng cho timestamp và thời điểm lịch.
3. Lấy hiệu `end - start`; không so sánh mốc nanoTime tuyệt đối.
4. Giữ nanosecond cho tới bước chuyển đổi hoặc hiển thị.
5. Kiểm tra timeout không âm và nằm trong giới hạn nghiệp vụ.
6. Ưu tiên API timeout chuẩn của Future, queue, lock và condition.
7. Xử lý interrupt và cancellation theo contract của task.
8. Không dùng busy spin để chờ deadline.
9. Đo đúng ranh giới request/task/stage.
10. Tách elapsed time khỏi CPU time.
11. Không kết luận benchmark từ một lần chạy.
12. Dùng JMH cho microbenchmark và cấu hình warmup/measurement/fork phù hợp.
13. Đo nhiều mẫu và xem p95/p99 khi phân tích latency.
14. Giữ overhead instrumentation và metric cardinality trong giới hạn.
15. Kiểm thử logic thời gian bằng ticker có thể thay thế.
16. Ghi lại JDK, JVM flags, CPU quota và môi trường khi benchmark.

## 25. Tài liệu tham khảo

- [Java SE 26 API — System.nanoTime()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#nanoTime()): hợp đồng API và cách dùng hiệu hai lần đọc.
- [Java SE 26 API — TimeUnit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html): chuyển đổi đơn vị và tham số timeout.
- [Java SE 26 API — Condition.awaitNanos()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/Condition.html#awaitNanos(long)): chờ condition với thời lượng còn lại.
- [Java SE 26 API — Future.get(timeout, unit)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html#get(long,java.util.concurrent.TimeUnit)): lấy kết quả với timeout.
- [OpenJDK JMH](https://github.com/openjdk/jmh): harness cho JVM microbenchmark, warmup và measurement.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/26/jfapi/): quan sát allocation, thread, GC và sự kiện runtime.

**Ghi nhớ:** `System.nanoTime()` dành cho thời gian trôi qua, không phải timestamp. Lấy hiệu hai lần đọc trong cùng JVM, dùng phép trừ để tránh lỗi so sánh deadline khi bộ đếm cuộn vòng, và ưu tiên timeout API chuẩn. Với benchmark, warmup, lặp lại và JMH quan trọng hơn việc chỉ tăng số lần gọi nanoTime.
