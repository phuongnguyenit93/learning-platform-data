# Thời gian theo đồng hồ và phép đo khoảng thời gian

Trong trace, mỗi span có thời điểm bắt đầu và kết thúc. Backend dùng hai mốc này để tính thời lượng, sắp xếp các thao tác và hiển thị luồng xử lý xuyên dịch vụ. Tuy nhiên, thời điểm trên lịch và khoảng thời gian trôi qua là hai đại lượng khác nhau. Ứng dụng Java có đồng hồ hệ thống để lấy thời điểm tuyệt đối và đồng hồ đơn điệu để đo elapsed time. Dùng nhầm hai loại đồng hồ có thể tạo timestamp sai, duration không ổn định hoặc trace khó đọc khi các dịch vụ chạy trên nhiều máy.

Với ứng dụng Java/Spring Boot tích hợp OpenTelemetry, cần hiểu cách SDK ghi timestamp của span, khi nào nên tự cung cấp thời điểm bắt đầu/kết thúc, cách đo duration bằng `System.nanoTime()` và cách xử lý chênh lệch đồng hồ giữa các host. Những nguyên tắc này cũng áp dụng cho metrics và logs, nơi timestamp sự kiện và thời điểm quan sát có ý nghĩa riêng.

## 1. Thời điểm tuyệt đối và khoảng thời gian trôi qua

Hai câu hỏi sau nghe gần giống nhau nhưng cần hai loại đồng hồ khác nhau:

- **Thời điểm tuyệt đối:** thao tác xảy ra lúc nào trên trục thời gian chung, ví dụ `2026-12-05T08:30:00Z`.
- **Khoảng thời gian:** thao tác kéo dài bao lâu, ví dụ `125 ms`.

Thời điểm tuyệt đối thường được biểu diễn theo Unix epoch, tức số thời gian tính từ mốc `1970-01-01T00:00:00Z`. Khoảng thời gian là hiệu giữa hai lần đọc đồng hồ hoặc hai timestamp.

```mermaid
flowchart LR
    A[Wall clock: Instant.now()] --> B[Thời điểm bắt đầu]
    C[Wall clock: Instant.now()] --> D[Thời điểm kết thúc]
    B --> E[Timestamp tuyệt đối]
    D --> E
    F[Monotonic clock: nanoTime] --> G[Đọc lúc bắt đầu]
    H[Monotonic clock: nanoTime] --> I[Đọc lúc kết thúc]
    G --> J[Hiệu hai lần đọc = duration]
    I --> J
```

Timestamp cho biết vị trí của sự kiện trên dòng thời gian. Duration cho biết độ dài của khoảng giữa hai mốc. Không thể dùng một giá trị đồng hồ đơn điệu như thể nó là thời điểm UTC; cũng không nên dùng đồng hồ lịch để đo duration có yêu cầu ổn định khi đồng hồ hệ thống được điều chỉnh.

## 2. Wall clock trong Java

Wall clock là đồng hồ hệ thống biểu diễn thời điểm hiện tại. Trong Java, các API thường dùng gồm:

| API | Giá trị | Cách sử dụng |
|---|---|---|
| `System.currentTimeMillis()` | Milliseconds từ Unix epoch | Timestamp đơn giản, độ phân giải phụ thuộc hệ điều hành |
| `Instant.now()` | Thời điểm hiện tại theo UTC/epoch | Biểu diễn thời điểm có độ chính xác tới nanosecond ở API |
| `ZonedDateTime.now()` | Thời điểm kèm múi giờ | Hiển thị hoặc xử lý lịch theo timezone |

Ví dụ:

```java
Instant receivedAt = Instant.now();
long receivedAtMillis = System.currentTimeMillis();

log.info("Request received at {} (epochMillis={})",
    receivedAt, receivedAtMillis);
```

`Instant` là lựa chọn phù hợp để biểu diễn thời điểm tuyệt đối trong code. Nó không gắn với múi giờ địa phương; việc hiển thị theo múi giờ là bước chuyển đổi riêng. `System.currentTimeMillis()` trả về milliseconds, nên có độ phân giải thấp hơn đơn vị nanosecond mà OpenTelemetry có thể lưu.

Wall clock có thể được điều chỉnh bởi đồng bộ thời gian mạng (NTP), thao tác quản trị, thay đổi cấu hình máy ảo hoặc các sự kiện hệ thống. Vì vậy, hai lần gọi `Instant.now()` không phải lúc nào cũng tạo ra hiệu thời gian ổn định để đo hiệu năng. Nếu đồng hồ bị chỉnh lùi, phép trừ hai timestamp lịch thậm chí có thể cho duration âm.

## 3. Monotonic clock và System.nanoTime()

`System.nanoTime()` cung cấp bộ đếm thời gian đơn điệu với mốc gốc tùy ý. Giá trị của nó không đại diện cho ngày giờ, không phải Unix epoch và không thể chuyển thành `Instant` bằng cách coi nó là số nanosecond kể từ năm 1970.

Để đo khoảng thời gian, đọc đồng hồ hai lần rồi lấy hiệu:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
```

Phép trừ này là cách dùng đúng vì hai giá trị được đọc từ cùng một đồng hồ trong cùng tiến trình. `System.nanoTime()` thích hợp để đo latency, thời gian chờ, thời gian xử lý và timeout. Độ phân giải thực tế phụ thuộc nền tảng; tên phương thức có chữ nano không bảo đảm đồng hồ có độ chính xác vật lý đúng một nanosecond.

Các quy tắc quan trọng:

- Chỉ dùng hiệu hai giá trị `nanoTime()` để tính elapsed time.
- Không ghi trực tiếp giá trị `nanoTime()` vào `start_time_unix_nano` hoặc `end_time_unix_nano`.
- Không so sánh giá trị `nanoTime()` giữa hai tiến trình hoặc hai máy.
- Không lưu một giá trị `nanoTime()` để dùng làm mốc thời gian sau khi tiến trình khởi động lại.
- Khi đo duration, dùng phép trừ `end - start`; không cần chuyển từng giá trị sang thời điểm tuyệt đối.

Ví dụ đo một thao tác trong Spring service:

```java
long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    log.debug("Payment authorization took {} ns", elapsedNanos);
}
```

Nếu cần hiển thị milliseconds, có thể chuyển đổi sau khi đã tính hiệu:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

Giữ giá trị nanosecond hoặc `Duration` trong quá trình tính toán nếu cần độ chi tiết cao; chỉ làm tròn khi hiển thị hoặc xuất theo đơn vị đã chọn.

## 4. Timestamp của span trong OpenTelemetry

Span được xuất dưới dạng timestamp tuyệt đối theo Unix epoch nanoseconds. Dữ liệu span có `start_time_unix_nano` và `end_time_unix_nano`; duration được suy ra từ hiệu của hai trường này.

Với phần lớn thao tác, nên để SDK ghi thời điểm tự động:

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(request);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`startSpan()` ghi nhận thời điểm bắt đầu theo clock của SDK; `end()` ghi nhận thời điểm kết thúc. Đây là cách phù hợp cho hầu hết span đồng bộ trong ứng dụng. Không cần tự đọc `System.currentTimeMillis()` hoặc `System.nanoTime()` chỉ để điền timestamp khi SDK đã quản lý vòng đời span.

OpenTelemetry SDK cần xuất timestamp theo epoch, trong khi việc đo khoảng thời gian nội bộ có thể dựa vào clock đơn điệu. Ứng dụng không nên phụ thuộc vào chi tiết triển khai clock nội bộ của SDK; hãy dùng API `startSpan()` và `end()` để SDK quản lý thời gian bình thường.

## 5. Khi nào cần đặt timestamp tường minh?

`SpanBuilder.setStartTimestamp(long, TimeUnit)` và `Span.end(long, TimeUnit)` cho phép cung cấp thời điểm tuyệt đối tường minh. Chỉ nên dùng khi ứng dụng có timestamp đáng tin cậy cho thời điểm thao tác thực sự bắt đầu hoặc kết thúc, chẳng hạn xử lý một sự kiện đã được ghi nhận trước đó.

Ví dụ, worker ghi timestamp tường minh cho khoảng xử lý thực tế:

```java
Instant processingStartedAt = Instant.now();

Span span = tracer.spanBuilder("order.process_event")
    .setSpanKind(SpanKind.CONSUMER)
    .setStartTimestamp(toEpochNanos(processingStartedAt), TimeUnit.NANOSECONDS)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    process(message);
} finally {
    Instant processingFinishedAt = Instant.now();
    span.end(toEpochNanos(processingFinishedAt), TimeUnit.NANOSECONDS);
}
```

Đây là ví dụ minh họa API. Trong code thực tế, cần xác định chính xác timestamp nào biểu diễn lúc bắt đầu và lúc kết thúc của span. `processingStartedAt` và `processingFinishedAt` đều là thời điểm tuyệt đối lấy từ wall clock; nếu mục tiêu là đo duration ổn định cho metric thì nên dùng `System.nanoTime()`.

Một cách chuyển `Instant` sang epoch nanoseconds:

```java
static long toEpochNanos(Instant instant) {
    return Math.addExact(
        Math.multiplyExact(instant.getEpochSecond(), 1_000_000_000L),
        instant.getNano());
}
```

`Math.multiplyExact` và `Math.addExact` giúp phát hiện tràn số nếu thời điểm nằm ngoài phạm vi biểu diễn của `long` nanoseconds. Với thời điểm hiện đại, phép chuyển đổi này thường nằm trong phạm vi `long`.

### Không truyền nanoTime vào API timestamp

Đoạn mã sau là sai:

```java
long start = System.nanoTime();
Span span = tracer.spanBuilder("order.process")
    .setStartTimestamp(start, TimeUnit.NANOSECONDS)
    .startSpan();
```

`start` là số đo từ mốc gốc tùy ý của monotonic clock, không phải Unix epoch nanoseconds. Khi backend diễn giải nó như timestamp tuyệt đối, span sẽ xuất hiện ở một thời điểm không hợp lệ. Hãy dùng `Instant` hoặc để SDK tự ghi timestamp.

### Không đặt timestamp từ thời điểm nhận message nếu span chỉ đo xử lý

Nếu message được tạo lúc 10:00 nhưng consumer chỉ xử lý lúc 10:05, việc đặt start timestamp của span consumer thành 10:00 sẽ làm span có vẻ kéo dài cả năm phút, dù worker chỉ thực sự xử lý trong vài milliseconds. Nếu mục tiêu là đo thời gian xử lý, span nên bắt đầu khi worker bắt đầu xử lý. Thời điểm message được tạo có thể được ghi thành event timestamp hoặc attribute phù hợp, và context của producer có thể được liên kết bằng parent/link theo mô hình messaging.

## 6. Đo duration cho metrics

Span duration giúp phân tích một lần thực thi cụ thể. Metrics tổng hợp giúp theo dõi phân bố thời gian trên nhiều lần thực thi. Đối với latency, histogram thường phù hợp vì có thể phân tích phân bố, p50, p95 hoặc p99 tùy cách backend tổng hợp.

Ví dụ dùng OpenTelemetry `DoubleHistogram`:

```java
DoubleHistogram paymentDuration = meter
    .histogramBuilder("payment.authorization.duration")
    .setDescription("Time spent authorizing a payment")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    paymentDuration.record(elapsedSeconds);
}
```

Đoạn code dùng monotonic clock để đo elapsed time, sau đó chuyển sang giây để ghi vào histogram có unit `s`. Nếu dùng Micrometer `Timer`, có thể ghi trực tiếp `Duration` hoặc dùng `Timer.Sample` để đo một đoạn thực thi. Trong cả hai trường hợp, duration phải được tính từ hai mốc trong cùng một clock đơn điệu.

Không nên dùng Gauge để ghi duration của từng request; Gauge biểu diễn giá trị hiện tại tại thời điểm quan sát. Counter cũng không phù hợp để lưu trực tiếp thời gian của từng thao tác. Histogram/timer phù hợp hơn để tổng hợp phân bố latency.

Không thêm `trace_id` hoặc `span_id` làm metric attributes để liên kết một phép đo với trace. Những giá trị này có cardinality rất cao. Nếu pipeline hỗ trợ, exemplar có thể liên kết một phép đo đại diện với trace context mà không biến trace ID thành nhãn của mọi chuỗi thời gian.

## 7. Timestamp trong metrics và logs

Metrics và logs cũng mang thông tin thời gian nhưng mục đích có phần khác span.

### Metrics

Metric data point có timestamp biểu diễn thời điểm điểm dữ liệu được ghi nhận hoặc kết thúc khoảng thu thập. Một số dạng dữ liệu cumulative còn có start timestamp để biểu diễn thời điểm bắt đầu tích lũy. Với histogram hoặc counter, backend dùng timestamp và temporality để diễn giải dữ liệu theo khoảng thời gian.

SDK và exporter quản lý timestamp metric theo mô hình của instrument/reader. Ứng dụng nên tập trung ghi measurement đúng thời điểm, đúng đơn vị và đúng loại instrument. Nếu tự tạo timestamp cho metric qua API cấp thấp, phải dùng epoch time theo yêu cầu của API, không dùng `System.nanoTime()`.

### Logs

OpenTelemetry Logs Data Model phân biệt:

- `Timestamp`: thời điểm sự kiện xảy ra theo nguồn phát log.
- `ObservedTimestamp`: thời điểm hệ thống quan sát/tiếp nhận log record.

Hai thời điểm có thể khác nhau. Ví dụ một message được tạo lúc 10:00, nhưng consumer nhận và ghi log lúc 10:05. `Timestamp` có thể phản ánh thời điểm sự kiện nếu nguồn cung cấp đáng tin cậy; `ObservedTimestamp` phản ánh thời điểm collector hoặc pipeline quan sát record. Sự khác biệt này giúp nhận biết độ trễ vận chuyển hoặc xử lý.

Với logging framework truyền thống, trường timestamp trong JSON thường do appender/encoder tạo. Nếu cần giữ event time riêng với observed time, cần cấu hình logging pipeline hoặc chuyển đổi log record để không ghi đè một mốc bằng mốc còn lại.

## 8. Clock skew giữa các dịch vụ

Trong hệ thống phân tán, mỗi máy có wall clock riêng. NTP hoặc dịch vụ đồng bộ thời gian giúp các máy gần nhau hơn, nhưng không bảo đảm chúng luôn giống nhau tuyệt đối. Sai lệch này gọi là **clock skew**.

Ví dụ, Order Service ghi thời điểm gọi Payment Service là 10:00:00.120, nhưng đồng hồ của Payment Service chậm 80 ms nên span server bắt đầu lúc 10:00:00.040. Backend có thể hiển thị span server bắt đầu trước span client, dù về mặt logic request được gửi trước khi nhận.

Clock skew có thể dẫn tới:

- Span con có timestamp bắt đầu sớm hơn span cha.
- Hai span có vẻ chồng lấn hoặc không nằm gọn trong khoảng thời gian của parent.
- Log từ nhiều host hiển thị sai thứ tự khi sắp xếp chỉ theo wall clock.
- Duration suy ra từ timestamp tuyệt đối giữa hai máy không phản ánh chính xác thời gian mạng hoặc thời gian xử lý.

Quan hệ parent–child được xác định bằng trace/span context, không được suy ra chỉ từ việc timestamp nào sớm hơn. Khi trace có thứ tự thời gian bất thường, hãy kiểm tra clock sync và timestamp nguồn trước khi kết luận quan hệ trong instrumentation sai.

### Giảm sai lệch đồng hồ

Trong môi trường máy chủ hoặc Kubernetes, cần:

- Bảo đảm node/VM/container host đồng bộ thời gian với NTP hoặc dịch vụ thời gian được tổ chức quản lý.
- Theo dõi trạng thái đồng bộ và cảnh báo khi độ lệch vượt ngưỡng vận hành.
- Không để ứng dụng tự chỉnh đồng hồ hệ thống.
- Dùng monotonic clock để đo duration trong một tiến trình.
- Không suy ra latency một chiều chính xác bằng cách trừ timestamp từ hai host nếu chưa biết sai lệch đồng hồ.
- Dùng trace context để biểu diễn quan hệ nhân quả; dùng timestamp để đặt hoạt động trên trục thời gian.

Đồng bộ thời gian giúp cải thiện khả năng sắp xếp và đối chiếu log/trace nhưng không loại bỏ hoàn toàn clock skew. Các công cụ quan sát có thể áp dụng thuật toán hiệu chỉnh skew để hiển thị trace, song ứng dụng vẫn cần ghi timestamp hợp lý và vận hành clock ổn định.

## 9. Đo duration trong các tình huống bất đồng bộ

Với tác vụ chạy qua thread pool, đo duration tại nơi thực sự thực thi công việc. Không lấy `nanoTime()` ở thread gửi task rồi trừ với `nanoTime()` của một tiến trình khác; giá trị monotonic không có ý nghĩa xuyên tiến trình. Nếu task chạy trong cùng JVM, có thể đo từ lúc task bắt đầu chạy tới lúc kết thúc.

```java
executor.execute(() -> {
    long startedAt = System.nanoTime();
    try {
        generateInvoice(orderId);
    } finally {
        long elapsedNanos = System.nanoTime() - startedAt;
        invoiceDuration.record(elapsedNanos / 1_000_000_000.0);
    }
});
```

Nếu cần đo cả thời gian chờ trong queue, ghi nhận thêm timestamp tuyệt đối lúc enqueue và lúc worker nhận task, hoặc dùng một cơ chế đo duration được quản lý trong cùng tiến trình/clock. Khi enqueue và xử lý ở hai máy, không lấy chênh lệch wall-clock như số đo chính xác nếu chưa kiểm soát clock skew. Có thể ghi riêng enqueue event time và observed/processing time để phân tích độ trễ gần đúng.

Với message broker, phân biệt ít nhất ba khoảng thời gian:

1. **Thời gian từ tạo tới nhận:** phụ thuộc timestamp của producer và consumer, chịu ảnh hưởng clock skew.
2. **Thời gian chờ trong broker:** có thể lấy từ timestamp broker hoặc metadata của message nếu broker cung cấp.
3. **Thời gian xử lý trong consumer:** đo bằng monotonic clock tại worker.

Không gộp ba đại lượng thành một duration nếu chưa xác định chúng đo cùng một khoảng và cùng nguồn thời gian.

## 10. Độ chính xác, độ phân giải và đơn vị

Độ chính xác (accuracy), độ phân giải (resolution) và đơn vị (unit) là ba khái niệm khác nhau:

- **Độ chính xác:** mức gần với thời gian thực hoặc giá trị đúng.
- **Độ phân giải:** bước nhỏ nhất mà đồng hồ có thể biểu diễn hoặc phân biệt.
- **Đơn vị:** cách biểu diễn giá trị, chẳng hạn ns, µs, ms hoặc s.

Một API nhận nanoseconds không có nghĩa thiết bị đo chính xác tới một nanosecond. `System.nanoTime()` có đơn vị nanosecond, nhưng độ phân giải thực tế phụ thuộc hệ điều hành và phần cứng. Tương tự, `Instant` có trường nano nhưng nguồn clock có thể chỉ cập nhật ở mức microsecond hoặc millisecond.

Khi xuất duration metric, chọn unit thống nhất và khai báo đúng. Với OpenTelemetry, các đơn vị SI như `s` thường thuận tiện cho thời lượng. Tránh đổi qua lại nhiều lần làm mất độ chính xác hoặc ghi giá trị milliseconds nhưng khai báo unit là seconds.

## 11. Những lỗi thời gian thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng `currentTimeMillis()` để đo latency | Clock có thể bị điều chỉnh, độ phân giải hạn chế | Dùng hiệu `System.nanoTime()` |
| Đưa `nanoTime()` vào timestamp span | Backend hiểu giá trị thành epoch và hiển thị sai thời điểm | Dùng SDK timestamp mặc định hoặc epoch time từ `Instant` |
| So sánh `nanoTime()` giữa hai máy | Kết quả không có ý nghĩa vì mỗi JVM có mốc gốc riêng | Chỉ tính hiệu trong cùng tiến trình/clock |
| Dùng thời điểm publish làm start của consumer processing span | Span thể hiện cả thời gian chờ dù mục tiêu chỉ đo xử lý | Bắt đầu span khi consumer thực sự xử lý; ghi event time riêng |
| Dùng `Instant` để tính duration nhạy với điều chỉnh clock | Duration có thể tăng/giảm bất thường | Dùng monotonic clock cho elapsed time |
| Giả định timestamp các host hoàn toàn đồng bộ | Diễn giải sai thứ tự span/log | Đồng bộ NTP và tính đến clock skew |
| Nhầm unit ms với s hoặc ns | Latency sai nhiều bậc độ lớn | Đặt unit rõ ràng và kiểm tra dashboard |
| Ghi duration từng request thành Gauge | Mất phân bố và ý nghĩa tổng hợp | Dùng Histogram hoặc Timer |

## 12. Quy trình kiểm tra thời gian trong trace

Khi một trace có duration bất thường hoặc thứ tự span khó hiểu, có thể kiểm tra theo trình tự:

1. Xác nhận span dùng `startSpan()` và `end()` mặc định hay timestamp tường minh.
2. Nếu timestamp tường minh, xác nhận giá trị là Unix epoch nanoseconds và không phải `System.nanoTime()`.
3. Kiểm tra start/end có thực sự bao quanh thao tác cần đo hay vô tình bao gồm thời gian chờ queue.
4. Kiểm tra metric duration được đo bằng monotonic clock và unit khai báo có đúng không.
5. So sánh thời gian giữa các host, kiểm tra NTP/chrony hoặc dịch vụ đồng bộ thời gian của nền tảng.
6. Với logs, phân biệt event timestamp và observed timestamp.
7. Với message hoặc job nền, tách thời điểm tạo, thời điểm nhận và thời gian xử lý thành các đại lượng riêng.
8. Xem parent/span context để xác nhận quan hệ nhân quả; không dùng thứ tự timestamp làm bằng chứng duy nhất.

Một bài kiểm tra đơn giản có thể tạo span cho một thao tác có thời gian chờ được kiểm soát, đồng thời ghi histogram duration bằng `System.nanoTime()`. So sánh duration của span và histogram trong cùng tiến trình. Sau đó chạy request qua hai dịch vụ và kiểm tra các timestamp có hợp lý trong giới hạn clock skew của môi trường. Mục tiêu là xác nhận span đo đúng phạm vi thao tác và metric phản ánh đúng khoảng thời gian.

## 13. Nguyên tắc thiết kế

Dùng wall clock hoặc `Instant` để ghi thời điểm tuyệt đối và dùng monotonic clock như `System.nanoTime()` để đo khoảng thời gian. Với span thông thường, để OpenTelemetry SDK quản lý start/end timestamp. Chỉ đặt timestamp tường minh khi có thời điểm epoch đáng tin cậy của thao tác; tuyệt đối không truyền giá trị `nanoTime()` vào API timestamp. Với metrics latency, đo duration bằng đồng hồ đơn điệu rồi ghi vào histogram/timer với unit nhất quán.

Trong hệ thống nhiều dịch vụ, đồng bộ clock giúp timestamp có thể so sánh tốt hơn, nhưng trace context mới là căn cứ thể hiện quan hệ nhân quả. Phân biệt event time, processing time và observed time giúp ứng dụng Java/Spring Boot đo đúng thời lượng, giải thích độ trễ và chẩn đoán trace mà không nhầm lẫn giữa đồng hồ lịch với phép đo elapsed time.
