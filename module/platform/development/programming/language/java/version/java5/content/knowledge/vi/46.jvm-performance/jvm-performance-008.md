# Đơn vị nanosecond và giới hạn độ phân giải thực tế

Java cung cấp `System.nanoTime()` để đo khoảng thời gian đã trôi qua. Giá trị trả về được biểu diễn theo nanosecond, nhưng điều đó không có nghĩa đồng hồ của máy thay đổi chính xác từng nanosecond hoặc mọi phép đo đều chính xác đến mức đó. Độ phân giải thực tế phụ thuộc JVM, hệ điều hành, phần cứng và môi trường chạy.

Điểm quan trọng khi dùng API này là phân biệt **đơn vị biểu diễn**, **độ phân giải**, **độ chính xác** và **thời gian thực thi quan sát được**. Một phép đo có đơn vị nanosecond vẫn có thể chỉ thay đổi theo bước microsecond hoặc millisecond; bản thân lời gọi đo cũng tiêu tốn thời gian và chịu ảnh hưởng của scheduling, JIT, GC và tải hệ thống.

`System.nanoTime()` có từ Java 5 và vẫn là lựa chọn chuẩn để đo elapsed time trong Java hiện đại. Hãy dùng nó cho thời lượng, timeout và khoảng chờ; dùng clock lịch như `System.currentTimeMillis()` hoặc `java.time.Instant` cho timestamp cần gắn với ngày giờ thực tế.

## 1. Nanosecond là đơn vị, không phải cam kết độ phân giải

Một giây có các đơn vị nhỏ hơn:

| Đơn vị | Ký hiệu | Quy đổi |
| --- | --- | ---: |
| Giây | s | 1 s |
| Millisecond | ms | 1.000.000 ns |
| Microsecond | µs | 1.000 ns |
| Nanosecond | ns | 1 ns |

Về mặt đơn vị:

\[
1\text{ s} = 10^3\text{ ms} = 10^6\text{ µs} = 10^9\text{ ns}
\]

`System.nanoTime()` trả về một số `long` có đơn vị nanosecond. API cho biết đây là nguồn thời gian có độ phân giải cao của JVM; API không bảo đảm mỗi lần đọc tăng đúng 1 ns. Trên một runtime, nhiều lần gọi liên tiếp có thể trả cùng giá trị; trên runtime khác, giá trị có thể nhảy theo bước vài chục, vài trăm hoặc nhiều nanosecond hơn.

Ví dụ, nếu hai lần đọc cách nhau 80 ns theo giá trị trả về, không thể kết luận công việc ở giữa luôn mất chính xác 80 ns. Kết quả chỉ là chênh lệch của clock source mà JVM cung cấp tại hai thời điểm đọc, trong giới hạn độ phân giải và overhead của môi trường.

**Đơn vị đo** cho biết cách diễn giải con số. **Độ phân giải** cho biết mức thay đổi nhỏ nhất có thể quan sát. Hai khái niệm này không đồng nhất.

## 2. Phân biệt resolution, accuracy và overhead

Khi đánh giá phép đo thời gian, nên phân biệt các yếu tố:

| Khái niệm | Ý nghĩa thực tế | Ví dụ ảnh hưởng |
| --- | --- | --- |
| Unit (đơn vị) | Đơn vị mà API dùng để biểu diễn kết quả | `nanoTime()` trả nanosecond |
| Resolution (độ phân giải) | Mức thay đổi nhỏ nhất mà nguồn clock thể hiện được | Clock chỉ cập nhật mỗi vài trăm nanosecond |
| Accuracy (độ chính xác) | Mức gần với thời lượng thực tế cần đo | Clock source, sai số và hiệu chuẩn của nền tảng |
| Call overhead | Thời gian bản thân thao tác đọc clock tiêu tốn | Lời gọi đo có thể lớn so với đoạn code cực ngắn |
| Scheduling latency | Thời gian thread phải chờ được CPU chạy | Thread bị preempt hoặc máy đang tải cao |
| Jitter | Mức dao động giữa các lần đo tương tự | GC, JIT compilation, CPU frequency và I/O |

Một timer có thể trả về số nanosecond nhưng độ phân giải thấp hơn nhiều. Một phép đo có độ phân giải tốt vẫn có thể bị nhiễu bởi scheduling hoặc công việc nền. Vì vậy, không nên dùng số chữ số sau dấu phẩy hoặc số 0 ở cuối kết quả để suy ra độ chính xác.

Java không cung cấp một API portable để hỏi chính xác độ phân giải vật lý của `System.nanoTime()` trên mọi JVM. Có thể quan sát mức thay đổi của các lần đọc trong môi trường cụ thể, nhưng phép thử đó chỉ mô tả runtime/máy đang kiểm tra, không tạo ra bảo đảm cho lần chạy khác.

## 3. nanoTime và currentTimeMillis dùng cho hai mục đích khác nhau

Hai API thường bị nhầm:

| API | Loại thời gian | Dùng cho |
| --- | --- | --- |
| `System.nanoTime()` | Clock đơn điệu dùng đo thời lượng | Benchmark, timeout, deadline tương đối, latency |
| `System.currentTimeMillis()` | Wall clock, milliseconds từ Unix epoch | Timestamp log, thời điểm tạo/cập nhật, tích hợp hệ thống |

`currentTimeMillis()` biểu diễn thời điểm trên lịch. Đồng hồ hệ thống có thể được điều chỉnh bởi đồng bộ thời gian, quản trị viên hoặc môi trường ảo hóa; vì vậy hiệu hai lần đọc không phải lựa chọn tốt nhất để đo elapsed time.

`nanoTime()` có nguồn gốc tùy ý, không phải Unix epoch. Giá trị có thể âm và không có ý nghĩa như ngày giờ. Chỉ hiệu giữa hai giá trị đọc trong cùng một JVM instance mới có ý nghĩa:

```java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;

System.out.println("Elapsed ns: " + elapsedNanos);
```

Không ghi `nanoTime()` như timestamp, không chuyển trực tiếp nó thành ngày giờ và không so sánh giá trị tuyệt đối giữa hai máy hoặc hai lần khởi động JVM. Nếu cần timestamp cho log, ghi `Instant.now()` trên Java 8+ hoặc `currentTimeMillis()` trên baseline Java 5; nếu cần thời lượng, đo bằng `nanoTime()`.

## 4. Mẫu đo elapsed time đúng

Mẫu cơ bản luôn lấy hiệu giữa hai lần đọc:

```java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMicros =
        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);

System.out.println("Elapsed: " + elapsedMicros + " microseconds");
```

Các nguyên tắc:

- Lấy mốc bắt đầu ngay trước đoạn cần đo.
- Lấy mốc kết thúc sau khi đoạn cần đo hoàn tất.
- Dùng phép trừ `end - start`, không diễn giải từng giá trị như timestamp.
- Giữ kết quả ở `long` để tránh giới hạn 32 bit.
- Chỉ chuyển đơn vị ở bước hiển thị hoặc khi API đích yêu cầu đơn vị khác.

Không chuyển từng mốc `nanoTime()` sang millisecond rồi mới trừ. Việc chuyển đổi có thể làm mất phần lẻ và khiến một đoạn rất ngắn bị hiển thị thành 0 ms.

## 5. Vì sao phép trừ vẫn đúng khi long tràn?

Giá trị `nanoTime()` dùng kiểu `long` có dấu và nguồn thời gian có thể wrap quanh sau một khoảng thời gian rất dài. Không nên dựa vào việc giá trị kết thúc luôn lớn hơn giá trị bắt đầu.

Idiom đúng là:

```java
long start = System.nanoTime();
performOperation();
long elapsed = System.nanoTime() - start;
```

Phép trừ này vẫn cho kết quả đúng cho các khoảng đo nhỏ hơn \(2^{63}\) nanosecond, tương đương khoảng 292 năm. Đây là giới hạn thực tế rất lớn đối với một lần đo elapsed time.

Tránh cách kiểm tra:

```java
if (end >= start) {
    long elapsed = end - start;
}
```

Điều kiện `end >= start` không cần thiết và có thể sai khi bộ đếm wrap quanh. Cũng không cộng timeout vào mốc bắt đầu rồi so sánh tuyệt đối theo cách dễ gặp overflow. Hãy tính thời lượng đã trôi qua bằng phép trừ.

## 6. TimeUnit và chuyển đổi đơn vị

`java.util.concurrent.TimeUnit` có từ Java 5 và cung cấp các đơn vị chuẩn:

- `NANOSECONDS`
- `MICROSECONDS`
- `MILLISECONDS`
- `SECONDS`
- `MINUTES`
- `HOURS`
- `DAYS`

Các method thường dùng:

| Method | Ý nghĩa |
| --- | --- |
| `toNanos(value)` | Chuyển giá trị sang nanosecond |
| `toMicros(value)` | Chuyển giá trị sang microsecond |
| `toMillis(value)` | Chuyển giá trị sang millisecond |
| `toSeconds(value)` | Chuyển giá trị sang second |
| `convert(value, sourceUnit)` | Chuyển từ một TimeUnit khác |

Ví dụ:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3L);
long elapsedNanos = 1250000L;

long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

System.out.println(timeoutNanos); // 3 giây theo đơn vị ns
System.out.println(elapsedMillis); // 1 ms
```

Khi đổi từ đơn vị nhỏ sang đơn vị lớn, phần lẻ bị bỏ đi theo phép chia nguyên. Ví dụ `999999` nanosecond chuyển sang millisecond thành `0`. Điều này không có nghĩa đoạn code mất 0 thời gian; chỉ có nghĩa chưa đủ một millisecond.

Các phép chuyển đổi của `TimeUnit` có cơ chế saturating khi kết quả vượt miền `long`: kết quả được chặn ở `Long.MAX_VALUE` hoặc `Long.MIN_VALUE` thay vì wrap thành số trái dấu. Tuy nhiên, ứng dụng vẫn phải chọn đơn vị và giới hạn timeout hợp lý; giá trị đã bão hòa không thể hiện chính xác thời lượng ban đầu.

## 7. So sánh duration mà không làm mất độ phân giải

Nếu mục tiêu là kiểm tra một thao tác mất ít hơn ngưỡng bao nhiêu, giữ đơn vị nanosecond trong phép so sánh:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;

long budgetNanos = TimeUnit.MILLISECONDS.toNanos(5L);
if (elapsedNanos > budgetNanos) {
    System.out.println("Operation exceeded 5 ms");
}
```

Chỉ đổi sang millisecond hoặc giây khi hiển thị cho người vận hành. Không đổi sang millisecond trước phép so sánh nếu ngưỡng có thể nhỏ hơn một millisecond.

Đồng thời, đừng diễn giải kết quả quá mức. Nếu resolution của clock lớn hơn ngưỡng đang đo, phép đo không đủ khả năng phân biệt đáng tin cậy các trường hợp sát ngưỡng. Khi cần đánh giá hiệu năng, hãy đo nhiều lần, dùng workload đại diện và xem phân phối thay vì kết luận từ một mẫu đơn lẻ.

## 8. Dùng nanoTime cho timeout và deadline tương đối

Timeout là thời lượng tương đối. Không nên dựa vào wall clock vì điều chỉnh giờ hệ thống có thể làm deadline tiến/lùi ngoài dự kiến.

Mẫu tính thời gian còn lại:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);
long startedAt = System.nanoTime();

while (!conditionSatisfied()) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        throw new TimeoutException("Operation timed out");
    }

    waitForProgress(remaining);
}
```

`waitForProgress()` là phần chờ phù hợp với cơ chế đồng bộ của ứng dụng. Vòng lặp phải tính lại thời gian còn lại sau mỗi lần thức dậy, vì thread có thể bị đánh thức sớm, bị interrupt hoặc điều kiện chưa thỏa mãn.

Với `Condition`, Java 5 có `awaitNanos()`:

```java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(2L);
    while (!conditionSatisfied()) {
        if (remaining <= 0L) {
            return false;
        }
        remaining = condition.awaitNanos(remaining);
    }
    return true;
} finally {
    lock.unlock();
}
```

`awaitNanos()` trả về ước lượng số nanosecond còn lại khi thức dậy. Vẫn cần vòng lặp kiểm tra điều kiện vì condition wait có thể wakeup giả hoặc được đánh thức nhưng điều kiện nghiệp vụ chưa đúng.

Các API đồng bộ hiện hành như `Future.get(timeout, unit)`, `BlockingQueue.poll(timeout, unit)`, `Lock.tryLock(timeout, unit)` và `Condition.awaitNanos()` nhận timeout kèm đơn vị. Chúng giúp code không phải tự quy đổi sang millisecond và vẫn giữ ý nghĩa timeout tương đối.

## 9. Nanosecond trong sleep và park không có nghĩa thức dậy đúng hạn

Một số API nhận tham số nanosecond:

- `Thread.sleep(long millis, int nanos)`
- `Object.wait(long timeoutMillis, int nanos)`
- `LockSupport.parkNanos(long nanos)`
- `Condition.awaitNanos(long nanos)`

Tham số nanosecond mô tả thời lượng yêu cầu hoặc giới hạn chờ. Nó không buộc hệ điều hành phải đánh thức thread đúng tại nanosecond đó. Thread có thể thức dậy muộn do scheduler, tải CPU, timer resolution, GC pause hoặc contention.

`parkNanos()` cũng có thể trở về do `unpark`, interrupt hoặc wakeup không dự kiến. Hãy luôn đặt nó trong vòng lặp kiểm tra điều kiện và tính lại thời gian còn lại từ `nanoTime()`.

Không dùng `sleep(1)` hoặc `parkNanos(1)` như cách tạo delay chính xác 1 millisecond hay 1 nanosecond. Nếu ứng dụng cần deadline, dùng timeout tương đối và chấp nhận rằng scheduling latency có thể làm thao tác hoàn tất muộn hơn deadline.

## 10. Độ phân giải phụ thuộc runtime và nền tảng

Nguồn thời gian có thể phụ thuộc:

- JDK/JVM vendor và phiên bản runtime.
- Hệ điều hành và API timer mà JVM sử dụng.
- Bộ đếm phần cứng và cách hệ thống đồng bộ các CPU core.
- Máy ảo, container, hypervisor hoặc môi trường cloud.
- Chính sách tiết kiệm năng lượng và thay đổi tần số CPU.
- Tải hệ thống và hoạt động nền.

Vì vậy, hai máy cùng chạy một phiên bản Java có thể cho đặc tính timer khác nhau. Cùng một máy sau khi đổi kernel, JDK hoặc cấu hình ảo hóa cũng có thể có resolution/overhead khác.

Không hard-code một con số như “nanoTime luôn chính xác 1 ns” hoặc “mỗi lần gọi mất X ns”. Nếu cần biết đặc tính trong môi trường production, đo/quan sát trên đúng runtime và lưu kèm thông tin môi trường; kết quả quan sát không phải cam kết của Java API.

## 11. Đo đoạn code rất ngắn

Khi đoạn code cần đo ngắn hơn hoặc gần với timer resolution, một phép đo đơn lẻ dễ bị lượng tử hóa và overhead lấn át:

```java
long start = System.nanoTime();
int result = smallCalculation();
long elapsed = System.nanoTime() - start;

System.out.println(result + " in " + elapsed + " ns");
```

Nếu `elapsed` bằng 0 hoặc có vẻ quá nhỏ, không kết luận rằng thao tác không tốn thời gian. Có thể chênh lệch nhỏ hơn độ phân giải quan sát được, hoặc phép đo bị ảnh hưởng bởi tối ưu hóa JIT.

Với phép đo vi mô:

1. Đo nhiều lần thay vì dựa vào một lần gọi.
2. Tách warmup khỏi measurement để JIT có thời gian biên dịch mã nóng.
3. Ngăn dead-code elimination bằng cách tiêu thụ kết quả một cách hợp lệ.
4. Dùng nhiều fork để tránh kết luận phụ thuộc một JVM process.
5. Ghi nhận phân phối, outlier và môi trường chạy.
6. Tránh chạy benchmark cùng workload nặng khác trên máy đo.

Không tự viết vòng lặp `nanoTime()` rồi coi trung bình là benchmark đáng tin cậy. Vòng lặp tự viết có thể đo cả overhead của harness, bị JIT gộp/tối ưu hoặc chịu ảnh hưởng của GC.

## 12. Benchmark Java hiện đại với JMH

Đối với benchmark JVM có thể so sánh, JMH (Java Microbenchmark Harness) là công cụ chuyên dụng được dùng rộng rãi trong hệ sinh thái OpenJDK. JMH không thuộc Java SE và cần dependency riêng, nhưng phù hợp với công việc đo hiệu năng Java hiện đại hơn các vòng lặp tự chế.

Một benchmark tối giản:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Param;

@State(Scope.Thread)
public class CalculationBenchmark {

    @Param({"37", "41"})
    public int left;

    @Param({"41", "37"})
    public int right;

    @Benchmark
    public int calculate() {
        return left * right;
    }
}
```

Trong project thực tế, cấu hình JMH thêm warmup, measurement, fork, mode và output phù hợp. Với kết quả cần giữ lại, ghi rõ JDK, CPU, OS, flags, benchmark parameters và phiên bản code.

JMH thường quản lý việc lấy thời gian bằng clock phù hợp với harness. Người viết benchmark không cần tự bọc mỗi operation bằng hai lời gọi `nanoTime()` nếu đã dùng JMH. Hãy đọc tài liệu JMH và tránh tự diễn giải score thành latency production nếu workload benchmark khác workload thực.

## 13. Dùng wall-clock cho timestamp, nanoTime cho duration

Một hệ thống thường cần cả thời điểm và thời lượng:

| Nhu cầu | API phù hợp |
| --- | --- |
| Ghi thời điểm request đến | `Instant.now()` trên Java 8+, hoặc `currentTimeMillis()` |
| Đo thời gian xử lý request trong một JVM | `System.nanoTime()` |
| Đặt timeout chờ lock hoặc future | API timed với `TimeUnit` |
| Lưu thời điểm nghiệp vụ trong database | Timestamp/Instant theo hợp đồng dữ liệu |
| Tính latency của một đoạn xử lý | Hiệu hai lần đọc `nanoTime()` |

Ví dụ kết hợp timestamp và duration trên Java hiện đại:

```java
Instant receivedAt = Instant.now();
long startedAt = System.nanoTime();

processRequest();

long durationNanos = System.nanoTime() - startedAt;
Instant completedAt = Instant.now();

logRequest(receivedAt, completedAt, durationNanos);
```

`Instant` thuộc `java.time`, có từ Java 8; ví dụ này dành cho code hiện đại, không phải source phải biên dịch trên Java 5. Với baseline Java 5, có thể dùng `System.currentTimeMillis()` cho timestamp và `System.nanoTime()` cho elapsed duration.

Không trừ hai giá trị `nanoTime()` lấy ở hai máy khác nhau. Origin của monotonic clock không phải một epoch dùng chung. Trong hệ thống phân tán, gửi timestamp theo clock lịch và dùng tracing/telemetry phù hợp để phân tích latency xuyên dịch vụ; đồng thời hiểu sai lệch clock giữa các host.

## 14. Ghi nhận và trình bày số đo

Để số liệu hữu ích cho vận hành:

- Ghi đơn vị ngay trong tên metric hoặc metadata, ví dụ `request.duration` với unit `nanoseconds`.
- Chuyển đổi đơn vị ở tầng hiển thị, không làm mất độ phân giải trong phép tính.
- Dùng histogram/percentile để theo dõi p50, p95, p99 thay vì chỉ ghi average.
- Gắn metric với operation, phiên bản ứng dụng và môi trường.
- Không log từng phép đo cực nhỏ trên đường xử lý nóng nếu logging tạo overhead lớn.
- Tách thời gian chờ I/O, thời gian CPU và thời gian queue nếu cần xác định nguyên nhân latency.

Khi xuất milliseconds, có thể làm tròn để dễ đọc; nhưng không dùng số đã làm tròn để ra quyết định timeout hoặc SLA. Hãy giữ giá trị gốc và quy ước chuyển đổi rõ ràng.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ đơn vị nanosecond đồng nghĩa resolution 1 ns | Đưa ra kết luận chính xác giả | Phân biệt unit với resolution và accuracy |
| Dùng `currentTimeMillis()` để đo latency | Clock lịch có thể bị điều chỉnh | Dùng hiệu hai lần đọc `nanoTime()` |
| Coi giá trị `nanoTime()` là timestamp | Log không có epoch và không so sánh được giữa máy | Dùng wall-clock/Instant cho thời điểm |
| So sánh `end >= start` | Sai khi counter wrap quanh | Dùng `end - start` cho khoảng đo thực tế |
| Chuyển sang millisecond trước khi trừ | Mất phần thời lượng nhỏ hơn 1 ms | Trừ ở nanosecond rồi mới đổi đơn vị |
| Chia duration cho 1.000.000 mà không xét kiểu dữ liệu | Có thể dùng phép chia nguyên ngoài ý muốn | Giữ `long`, chọn kiểu khi cần biểu diễn số thực |
| Coi kết quả 0 ns là công việc miễn phí | Bỏ qua giới hạn resolution và overhead | Đo batch, lặp nhiều lần và dùng benchmark harness |
| Gọi `sleep(1)` để chờ chính xác 1 ms | Thread có thể thức dậy muộn | Dùng timeout/deadline và chấp nhận scheduler latency |
| Dùng `parkNanos()` một lần rồi giả định điều kiện đúng | Bỏ sót wakeup giả hoặc interrupt | Kiểm tra điều kiện trong vòng lặp |
| Tự viết microbenchmark bằng vòng lặp đơn giản | JIT/GC/dead-code elimination làm sai kết quả | Dùng JMH và cấu hình warmup/fork/measurement |
| So sánh `nanoTime()` giữa hai JVM | Origin monotonic clock không dùng chung | Chỉ lấy hiệu trong cùng JVM instance |
| Hard-code resolution của một máy | Sai khi đổi JDK/OS/VM | Quan sát đúng môi trường và không coi là API guarantee |

## 16. Bài tập thực hành

### Bài 1 — Đơn vị và độ phân giải

`System.nanoTime()` trả giá trị theo nanosecond. Điều đó có bảo đảm mỗi lần đọc tăng đúng 1 ns không?

**Đáp án:** không. Nanosecond là đơn vị biểu diễn; độ phân giải thực tế phụ thuộc JVM và nền tảng.

### Bài 2 — Chọn clock

Đo thời gian xử lý một request trong JVM nên dùng `currentTimeMillis()` hay `nanoTime()`?

**Đáp án:** dùng `nanoTime()` để đo elapsed duration. Dùng wall-clock như `Instant` hoặc `currentTimeMillis()` để ghi thời điểm request.

### Bài 3 — Origin của nanoTime

Có thể chuyển trực tiếp kết quả `nanoTime()` thành ngày giờ UTC không?

**Đáp án:** không. Origin của nó tùy ý và chỉ hiệu giữa hai lần đọc trong cùng JVM instance có ý nghĩa.

### Bài 4 — Phép trừ an toàn

Vì sao nên tính `end - start` thay vì kiểm tra `end >= start`?

**Đáp án:** phép trừ là idiom được thiết kế để xử lý counter wrap quanh cho khoảng đo nhỏ hơn giới hạn `long`; so sánh tuyệt đối có thể sai.

### Bài 5 — Chuyển đổi TimeUnit

`TimeUnit.NANOSECONDS.toMillis(999999L)` trả về bao nhiêu?

**Đáp án:** `0`, vì phép đổi sang millisecond bỏ phần lẻ. Thời lượng không phải bằng 0.

### Bài 6 — Timeout

Vì sao vòng lặp chờ condition cần tính lại remaining time sau mỗi lần thức dậy?

**Đáp án:** thread có thể wakeup giả, bị interrupt hoặc điều kiện chưa thỏa mãn; tính lại từ `nanoTime()` giúp không vượt timeout vì mỗi lần chờ.

### Bài 7 — Sleep

`parkNanos(1)` có bảo đảm thread chạy lại sau đúng 1 ns không?

**Đáp án:** không. Scheduler, timer resolution, interrupt và unpark có thể làm thời điểm trở lại khác yêu cầu.

### Bài 8 — Benchmark

Vì sao không nên kết luận hiệu năng từ một lần đo `nanoTime()` quanh một method rất ngắn?

**Đáp án:** timer resolution/overhead, JIT, GC và scheduling có thể lớn hơn thời gian cần đo. Dùng JMH, warmup, nhiều fork và nhiều mẫu.

## Ghi nhớ

- `System.nanoTime()` có từ Java 5 và dùng để đo elapsed time; đơn vị nanosecond không bảo đảm resolution 1 ns.
- Chỉ hiệu giữa hai lần đọc trong cùng JVM instance có ý nghĩa; origin có thể tùy ý và giá trị có thể âm.
- Dùng `end - start`; không dựa vào `end >= start` vì counter có thể wrap quanh.
- `currentTimeMillis()`/`Instant` dành cho timestamp; `nanoTime()` dành cho duration và timeout.
- `TimeUnit` có từ Java 5, giúp chuyển đổi và truyền timeout rõ đơn vị; chuyển sang đơn vị lớn có thể bỏ phần lẻ.
- Sleep, park và timed wait nhận nanosecond không đồng nghĩa scheduler đánh thức chính xác theo nanosecond.
- Đo code ngắn cần nhiều mẫu và kiểm soát JIT/GC/scheduling; benchmark JVM nên dùng JMH.
- Không so sánh giá trị nanoTime giữa process hoặc host; dùng clock lịch và tracing phù hợp cho hệ thống phân tán.
- Ghi rõ đơn vị metric, giữ độ phân giải trong tính toán và chỉ làm tròn khi trình bày.
