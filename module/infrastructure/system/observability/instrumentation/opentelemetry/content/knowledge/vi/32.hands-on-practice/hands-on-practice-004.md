# Thiết kế công cụ đo cho giao dịch, hàng đợi và thời gian xử lý

Một luồng nghiệp vụ bất đồng bộ cần được đo ở cả ba chặng: giao dịch được tiếp nhận, thông điệp chờ trong hàng đợi và consumer thực hiện công việc. Nếu chỉ đo thời gian HTTP request, ta có thể thấy API trả về nhanh dù hàng đợi đang ùn tắc và người dùng phải chờ lâu mới nhận được kết quả. Nếu chỉ đo queue depth, ta biết có backlog nhưng chưa biết consumer xử lý từng message mất bao lâu hoặc lỗi ở operation nào.

Trong ứng dụng Java/Spring Boot dùng OpenTelemetry, hãy kết hợp metrics để theo dõi xu hướng và tải tổng thể, traces để phân tích một giao dịch cụ thể xuyên producer/consumer, và logs để ghi lại sự kiện hoặc lỗi có ngữ cảnh. Bài thực hành này xây dựng bộ đo cho luồng checkout: API tiếp nhận giao dịch, gửi lệnh xử lý vào queue, worker lấy message, gọi dependency và hoàn tất giao dịch.

## 1. Mục tiêu và luồng cần đo

Giả sử checkout service nhận yêu cầu tạo đơn hàng. API xác thực yêu cầu, ghi nhận giao dịch, phát message vào queue. Một worker đọc message, gọi inventory và payment, ghi kết quả rồi đánh dấu hoàn tất.

~~~text
Client
  |
  | POST /orders
  v
Spring Boot API (producer)
  |  transaction count
  |  transaction duration
  |  in-flight transactions
  |  producer span
  v
Message broker / queue
  |  queue depth
  |  oldest message age
  |  enqueue-to-dequeue wait
  v
Spring Boot worker (consumer)
  |  consumer span
  |  processing duration
  |  success / failure / retry
  +----> inventory
  +----> payment
  +----> database
  |
  v
Transaction completed / failed
~~~

Bộ đo cần trả lời được các câu hỏi:

- Có bao nhiêu giao dịch được tiếp nhận và hoàn tất trong một khoảng thời gian?
- Tỷ lệ thành công, thất bại và retry thay đổi thế nào?
- API tiếp nhận giao dịch có chậm không?
- Queue đang có bao nhiêu message và message cũ nhất đã chờ bao lâu?
- Một message thường chờ bao lâu trước khi consumer bắt đầu xử lý?
- Consumer mất bao lâu để xử lý message?
- Thời gian bị tiêu tốn ở dependency nào?
- Trace context có được truyền từ producer sang consumer không?
- Khi backlog tăng, nguyên nhân là producer gửi quá nhanh, consumer xử lý chậm hay dependency downstream gặp lỗi?

### 1.1. Phân biệt các loại thời gian

Không dùng một metric duration cho tất cả giai đoạn.

| Thời gian | Điểm bắt đầu | Điểm kết thúc | Ý nghĩa |
|---|---|---|---|
| API duration | Request vào API | API trả response | Thời gian tiếp nhận giao dịch |
| Queue wait | Message được enqueue | Consumer bắt đầu xử lý | Thời gian message chờ |
| Processing duration | Consumer bắt đầu xử lý | Consumer hoàn tất hoặc thất bại | Thời gian thực thi |
| End-to-end duration | Giao dịch được tiếp nhận | Kết quả cuối cùng được ghi nhận | Trải nghiệm tổng thể của giao dịch |

Với xử lý bất đồng bộ, API duration có thể chỉ phản ánh thời gian enqueue. Không diễn giải nó thành thời gian hoàn tất đơn hàng.

## 2. Thiết kế telemetry contract trước khi viết code

Chọn các operation và đại lượng cần quan sát. Tên metric bên dưới là tên custom minh họa; nếu OpenTelemetry semantic conventions hoặc instrumentation thư viện đã cung cấp metric tương ứng, ưu tiên dùng metric chuẩn và tránh tạo bản sao cùng ý nghĩa.

### 2.1. Metrics cho giao dịch

| Metric | Instrument | Unit | Attributes gợi ý |
|---|---|---|---|
| app.transaction.completed | Counter | {transaction} | transaction.type, outcome |
| app.transaction.duration | Histogram | s | transaction.type, outcome |
| app.transaction.in_flight | UpDownCounter | {transaction} | transaction.type |
| app.transaction.rejected | Counter | {transaction} | transaction.type, reason |

Counter đếm số lần sự kiện xảy ra. Histogram ghi phân bố thời gian. UpDownCounter biểu diễn số giao dịch đang hoạt động bằng cách tăng khi bắt đầu và giảm khi kết thúc.

Định nghĩa rõ completed có nghĩa là giao dịch đã kết thúc ở consumer hay API đã chấp nhận yêu cầu. Nếu cần cả hai, đặt hai metric có tên riêng để tránh trộn accepted với business completed.

### 2.2. Metrics cho hàng đợi

| Metric | Instrument | Unit | Ý nghĩa |
|---|---|---|---|
| app.queue.depth | Observable Gauge | {message} | Số message đang chờ tại thời điểm quan sát |
| app.queue.messages.enqueued | Counter | {message} | Số message được gửi vào queue |
| app.queue.messages.dequeued | Counter | {message} | Số message được consumer nhận |
| app.queue.wait.duration | Histogram | s | Thời gian enqueue đến dequeue |
| app.queue.oldest_message_age | Observable Gauge | s | Tuổi của message cũ nhất |
| app.queue.messages.retried | Counter | {message} | Số lần retry |
| app.queue.messages.failed | Counter | {message} | Số message xử lý thất bại hoặc bị đưa vào dead-letter queue |

Queue depth và oldest message age thường lấy từ broker metrics hoặc API quản trị queue. Nếu dùng broker ngoài process, không nên chỉ ước lượng depth bằng counter enqueue trừ counter dequeue: redelivery, purge, dead-letter và consumer acknowledgement có thể làm sai số.

### 2.3. Metrics cho consumer processing

| Metric | Instrument | Unit | Attributes gợi ý |
|---|---|---|---|
| app.queue.processing.duration | Histogram | s | queue.name, outcome |
| app.queue.consumer.in_flight | UpDownCounter | {message} | queue.name, consumer.group |
| app.queue.consumer.errors | Counter | {error} | queue.name, error.type |
| app.queue.consumer.batch_size | Histogram | {message} | queue.name |

Nếu consumer xử lý batch, đo cả batch size và processing duration. Đừng chia thời gian batch cho số message rồi giả định mỗi message có cùng latency; một message lỗi hoặc dependency chậm có thể làm cả batch bị giữ lại.

### 2.4. Chọn attributes có cardinality thấp

Dùng các giá trị có tập hữu hạn:

- transaction.type: create_order, cancel_order, refund.
- outcome: success, error, rejected.
- queue.name: orders, payments, inventory.
- consumer.group: checkout-worker.
- error.type: timeout, validation, dependency_unavailable.

Không đưa các giá trị duy nhất vào metric attributes:

- transaction.id, order.id hoặc message.id.
- Trace ID hoặc Span ID.
- User ID, email hoặc session ID.
- Exception message tùy biến.
- URL path chứa ID thực.

Các định danh duy nhất phù hợp hơn với trace hoặc log attributes theo policy dữ liệu. Metrics cần dimension có thể tổng hợp và có cardinality được kiểm soát.

## 3. Đo giao dịch trong Java/Spring Boot

Bắt đầu bằng cách định nghĩa điểm bắt đầu và kết thúc của một giao dịch. Dùng System.nanoTime() để đo elapsed time trong cùng JVM; không dùng System.currentTimeMillis() cho duration vì đồng hồ hệ thống có thể bị điều chỉnh.

### 3.1. Tạo metric instruments

Ví dụ component dùng OpenTelemetry API:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class TransactionTelemetry {
    private static final AttributeKey<String> TYPE =
        AttributeKey.stringKey("transaction.type");
    private static final AttributeKey<String> OUTCOME =
        AttributeKey.stringKey("outcome");

    private final LongCounter completed;
    private final DoubleHistogram duration;
    private final LongUpDownCounter inFlight;

    public TransactionTelemetry(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.checkout");

        completed = meter.counterBuilder("app.transaction.completed")
            .setDescription("Number of completed business transactions")
            .setUnit("{transaction}")
            .build();

        duration = meter.histogramBuilder("app.transaction.duration")
            .setDescription("Time spent processing a business transaction")
            .setUnit("s")
            .build();

        inFlight = meter.upDownCounterBuilder("app.transaction.in_flight")
            .setDescription("Number of transactions currently being processed")
            .setUnit("{transaction}")
            .build();
    }

    public long begin(String transactionType) {
        inFlight.add(1, Attributes.of(TYPE, transactionType));
        return System.nanoTime();
    }

    public void finish(
        long startedAtNanos,
        String transactionType,
        String outcome
    ) {
        double elapsedSeconds =
            (System.nanoTime() - startedAtNanos) / 1_000_000_000.0;

        Attributes resultAttributes = Attributes.builder()
            .put(TYPE, transactionType)
            .put(OUTCOME, outcome)
            .build();

        try {
            completed.add(1, resultAttributes);
            duration.record(elapsedSeconds, resultAttributes);
        } finally {
            inFlight.add(-1, Attributes.of(TYPE, transactionType));
        }
    }
}
~~~

Component này dùng metric custom và attributes có tập giá trị giới hạn. finish cần được gọi đúng một lần cho mỗi lần begin; đặt nó trong finally ở caller để bảo đảm counter in-flight được giảm cả khi operation ném exception.

Nếu ứng dụng đã có instrumentation tạo metric HTTP server duration hoặc transaction metric từ framework, không tạo metric trùng chỉ để có tên riêng. Hãy bổ sung business metric cho khái niệm chưa được instrumentation chuẩn biểu diễn.

### 3.2. Dùng component quanh transaction boundary

Ví dụ service:

~~~java
public OrderResult createOrder(CreateOrderCommand command) {
    long startedAt = telemetry.begin("create_order");
    String outcome = "success";

    try {
        OrderResult result = orderWorkflow.create(command);
        return result;
    } catch (PaymentTimeoutException error) {
        outcome = "error";
        throw error;
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        telemetry.finish(startedAt, "create_order", outcome);
    }
}
~~~

Đây là ví dụ minh họa. Trong code thực tế, phân biệt rejected, cancelled và error nếu đó là các kết quả nghiệp vụ khác nhau. Không gắn mọi HTTP 4xx thành lỗi kỹ thuật nếu request bị từ chối là một kết quả hợp lệ theo contract.

### 3.3. Đo duration bằng histogram

Histogram giữ phân bố để có thể tính p50/p95/p99 ở backend. Chọn bucket boundaries theo SLO và thời gian xử lý dự kiến. Ví dụ một operation có SLO 2 giây nên có các ngưỡng đủ chi tiết quanh vùng vài trăm millisecond đến vài giây.

Không tính p95 bằng cách lấy trung bình các giá trị trung bình. Dùng histogram aggregation và query percentile của backend tương ứng.

## 4. Đo queue depth, queue wait và tuổi message

Queue có ít nhất ba góc nhìn riêng:

- **Depth:** có bao nhiêu message đang chờ?
- **Wait:** message đã chờ bao lâu trước khi được nhận?
- **Oldest age:** message cũ nhất đang chờ đã tồn tại bao lâu?

Depth cao chưa chắc là sự cố nếu consumer có thể xử lý backlog trong thời gian chấp nhận được. Oldest message age và queue wait thường giúp xác định ảnh hưởng đến giao dịch rõ hơn.

### 4.1. Đo queue depth

Với queue nội bộ trong process, có thể đọc size từ cấu trúc queue trong Observable Gauge. Với broker ngoài process, ưu tiên metric do broker exporter hoặc API quản trị cung cấp.

Ví dụ dạng callback:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .setDescription("Messages currently waiting in the queue")
    .setUnit("{message}")
    .buildWithCallback(measurement -> {
        long depth = queueDepthProvider.currentDepth("orders");
        measurement.record(
            depth,
            Attributes.of(AttributeKey.stringKey("queue.name"), "orders")
        );
    });
~~~

Đây là ví dụ API cho Observable Gauge. Callback phải nhẹ, không thực hiện network call chậm hoặc truy vấn database khi SDK thu thập metrics. Với queue broker, scrape/exporter riêng thường là nguồn dữ liệu phù hợp hơn.

### 4.2. Đo queue wait duration

Ghi thời điểm enqueue vào message metadata hoặc dùng timestamp broker cung cấp. Khi consumer nhận message, tính thời gian từ enqueue đến dequeue và ghi vào histogram.

Với queue trong cùng JVM, có thể dùng System.nanoTime() vì cả hai mốc nằm trong cùng clock domain. Với message đi qua broker hoặc nhiều host, không truyền giá trị nanoTime giữa process. Dùng timestamp có ý nghĩa thống nhất hoặc broker timestamp; đồng bộ clock và tính đến clock skew.

Ví dụ:

~~~java
public void onMessage(OrderMessage message) {
    long processingStartedAt = System.nanoTime();

    double queueWaitSeconds =
        Duration.between(message.enqueuedAt(), Instant.now()).toNanos()
            / 1_000_000_000.0;

    queueWait.record(
        Math.max(0, queueWaitSeconds),
        Attributes.of(QUEUE_NAME, "orders")
    );

    // Tiếp tục xử lý message...
}
~~~

Đoạn code giả định enqueuedAt là timestamp có cùng quy ước với clock của consumer. Trong hệ thống phân tán, dùng broker timestamp hoặc timestamp chuẩn hóa và giám sát clock skew. Giá trị âm hoặc bất thường cần được ghi nhận như vấn đề dữ liệu thời gian, không âm thầm diễn giải thành latency hợp lệ.

### 4.3. Đo oldest message age

Oldest message age cho biết message cũ nhất chưa được xử lý đã chờ bao lâu. Metric này thường được broker cung cấp. Nếu tự tính, cần biết timestamp của message cũ nhất đang tồn tại; chỉ lấy timestamp message mới nhất hoặc trung bình queue wait không thể thay thế nó.

Khi depth bằng 0, oldest age nên được biểu diễn theo quy ước của nguồn metric, thường là 0 hoặc không có datapoint. Dashboard phải phân biệt “không có message” với “không thu được metric”.

## 5. Đo thời gian consumer xử lý và retry

Queue wait kết thúc khi consumer bắt đầu xử lý. Processing duration đo từ thời điểm đó đến khi message được acknowledge, hoàn tất hoặc chuyển sang trạng thái thất bại theo contract.

### 5.1. Đo processing duration

~~~java
public void process(OrderMessage message) {
    long startedAt = System.nanoTime();
    String outcome = "success";

    try {
        inventory.reserve(message);
        payment.authorize(message);
        orderRepository.markCompleted(message.orderId());
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        double seconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;

        processingDuration.record(
            seconds,
            Attributes.of(
                QUEUE_NAME, "orders",
                OUTCOME, outcome
            )
        );
    }
}
~~~

Trong consumer thật, xác định rõ điểm kết thúc: business method return, database commit hay broker acknowledgement. Nếu message được acknowledge sau khi commit, processing duration nên bao gồm phần cần thiết để bảo đảm công việc hoàn tất theo semantics của hệ thống.

### 5.2. Đo retry và dead-letter

Một message có thể được xử lý nhiều lần. Đo riêng:

- Số lần consumer attempt.
- Số lần retry.
- Số message chuyển dead-letter.
- Processing duration của từng attempt.
- Tổng thời gian từ lần enqueue đầu đến khi kết quả cuối cùng.

Không dùng message ID làm metric attribute để phân biệt lần thử. Có thể ghi attempt number trong span/log nếu hữu ích và được giới hạn; counter retry chỉ cần các dimensions ổn định như queue, consumer group và error type.

### 5.3. Phân biệt lỗi xử lý với lỗi nhận message

Nếu consumer nhận message nhưng không xử lý được do dependency timeout, đó là processing failure. Nếu broker không thể deliver message, đó là lỗi delivery/broker. Hai lỗi có nguyên nhân và người chịu trách nhiệm khác nhau; dashboard nên tách chúng.

## 6. Thiết kế traces cho giao dịch và queue

Metrics cho biết xu hướng tổng thể. Traces giúp giải thích một giao dịch cụ thể đã đi qua API, queue và consumer như thế nào.

### 6.1. Chọn span boundary

Một trace có thể gồm:

~~~text
HTTP SERVER: POST /orders
  |
  +-- INTERNAL: checkout.accept-order
        |
        +-- PRODUCER: orders publish
              |
              | message carries trace context
              v
          queue wait (measured by metric / timestamps)
              |
              v
          CONSUMER: orders process
              |
              +-- CLIENT: inventory.reserve
              |
              +-- CLIENT: payment.authorize
              |
              +-- CLIENT: database update
~~~

Dùng Span Kind theo vai trò:

- SERVER cho HTTP request được nhận.
- PRODUCER cho message được gửi.
- CONSUMER cho message được nhận và xử lý.
- CLIENT cho call đến HTTP/database dependency.
- INTERNAL cho business operation nội bộ.

Tên span nên mô tả operation ổn định. Không gắn transaction ID hoặc message ID vào span name.

### 6.2. Truyền context trong message

Nếu thư viện messaging đã được Java Agent hoặc instrumentation library hỗ trợ, ưu tiên auto instrumentation và propagation tích hợp. Với queue tùy chỉnh, inject/extract W3C Trace Context qua message headers.

Ví dụ inject:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(
    Context.current(),
    messageHeaders,
    (carrier, key, value) -> carrier.put(key, value)
);
~~~

Consumer extract context trước khi tạo span:

~~~java
Context parent = propagator.extract(
    Context.root(),
    messageHeaders,
    headerGetter
);

Span span = tracer.spanBuilder("orders process")
    .setParent(parent)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();
~~~

messageHeaders và headerGetter là adapter theo broker. Không tự viết lại định dạng traceparent; dùng propagator của OpenTelemetry để tuân thủ W3C Trace Context.

### 6.3. Batch và nhiều parent contexts

Một consumer có thể xử lý batch chứa message đến từ nhiều trace khác nhau. Khi đó không thể biểu diễn mọi message bằng một parent duy nhất. Dùng span links để liên kết consumer/batch span với các context nguồn theo messaging instrumentation convention phù hợp.

Không tạo một trace cha giả rồi gắn mọi message vào đó chỉ để có một cây trace đơn giản.

### 6.4. Queue wait có thể nằm ngoài span duration

Nếu producer span kết thúc khi publish xong và consumer span chỉ bắt đầu khi nhận message, thời gian message nằm trong broker không nhất thiết nằm trong duration của một span liên tục. Đây là lý do cần queue wait histogram và oldest message age bên cạnh traces.

Có thể tạo một span bao trùm toàn bộ business transaction nếu lifecycle và context được thiết kế phù hợp, nhưng không giữ một span active trong thời gian dài chỉ để thay thế metric queue wait. Với thời gian chờ dài, metrics thường phù hợp hơn để theo dõi tổng thể.

## 7. Kết hợp logs với trace context

Trong lúc consumer xử lý message, logs cần có Trace ID và Span ID của consumer span khi logging integration hỗ trợ. Điều này giúp từ metric queue processing tăng có thể mở trace, sau đó tìm log của operation lỗi.

Các log event hữu ích:

- Message accepted hoặc rejected.
- Consumer bắt đầu và kết thúc attempt.
- Dependency timeout hoặc retry.
- Message chuyển dead-letter.
- Business transaction completed hoặc failed.

Không log toàn bộ message payload hoặc headers. Dùng message type, queue name, error type và một correlation identifier đã được policy cho phép. Không đưa secret hoặc thông tin cá nhân vào baggage hoặc log attributes.

## 8. Cấu hình export và Collector

Ứng dụng có thể export telemetry bằng OTLP đến Collector. Ví dụ biến môi trường cho Java Agent:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Đây là ví dụ cho môi trường nội bộ. Production cần TLS/auth và endpoint phù hợp. Baggage chỉ nên bật khi ứng dụng có policy allowlist rõ ràng; không truyền dữ liệu nhạy cảm.

Collector pipeline tối thiểu:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Cấu hình minh họa; cần kiểm tra component, TLS/auth và endpoint của Collector distribution/backend đang dùng. Đảm bảo Resource attributes như service.name và deployment environment được giữ nhất quán giữa ba pipeline.

## 9. Xây dashboard cho giao dịch và queue

Dashboard nên thể hiện cả throughput, latency, outcome và backlog.

### 9.1. Bảng điều khiển gợi ý

| Panel | Metric | Cách đọc |
|---|---|---|
| Transactions accepted/completed | Counter rate | Tốc độ giao dịch đầu vào và đầu ra |
| Transaction success/error ratio | Counter theo outcome | Chất lượng xử lý |
| API latency p95 | Histogram | Thời gian tiếp nhận request |
| Queue depth | Gauge | Backlog hiện tại |
| Oldest message age | Gauge | Message cũ nhất đang chờ |
| Queue wait p95 | Histogram | Thời gian chờ trước consumer |
| Processing duration p95 | Histogram | Thời gian consumer xử lý |
| Consumer in-flight | UpDownCounter | Mức concurrency đang sử dụng |
| Retry/dead-letter rate | Counter rate | Dấu hiệu xử lý không ổn định |

So sánh enqueue rate và completion rate. Nếu enqueue liên tục cao hơn completion, backlog có xu hướng tăng. Nếu depth cao nhưng oldest age thấp và completion rate cao, consumer có thể đang xử lý burst bình thường.

### 9.2. Query percentile

Ví dụ PromQL minh họa cho p95 queue wait sau khi metric được chuyển sang Prometheus naming:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, queue_name) (
    rate(app_queue_wait_duration_seconds_bucket[5m])
  )
)
~~~

Tên metric và label thực tế phụ thuộc quy tắc chuyển OTLP metrics sang Prometheus. Xác nhận metric exposition trước khi dùng query.

### 9.3. Alerts nên kết hợp nhiều tín hiệu

Một alert backlog hữu ích có thể yêu cầu queue depth tăng cùng oldest message age hoặc queue wait p95 vượt ngưỡng. Depth đơn lẻ có thể gây cảnh báo giả khi traffic burst ngắn.

Ví dụ các điều kiện cần xem xét:

- Oldest message age vượt ngưỡng trong một khoảng liên tục.
- Queue wait p95 vượt mục tiêu.
- Completion rate thấp hơn enqueue rate kéo dài.
- Consumer error/retry rate tăng.
- Queue depth tiến gần giới hạn broker.

Ngưỡng phải dựa trên SLO và năng lực thực tế, không sao chép một giá trị chung cho mọi queue.

## 10. Bài lab: instrument giao dịch checkout bất đồng bộ

### 10.1. Chuẩn bị

Dựng môi trường gồm:

- Spring Boot API nhận lệnh tạo đơn hàng.
- Message broker có queue orders.
- Consumer worker xử lý đơn hàng.
- Mock hoặc test services cho inventory và payment.
- OpenTelemetry Java Agent hoặc SDK.
- OpenTelemetry Collector.
- Backend hoặc test sink cho traces, metrics và logs.

Đặt Resource attributes tối thiểu:

- service.name.
- service.version.
- deployment.environment.name.

Nếu producer và consumer là hai service riêng, mỗi service có service.name riêng nhưng cùng truyền Trace Context cho message.

### 10.2. Giai đoạn 1: đo giao dịch đồng bộ ở API

1. Tạo Counter cho số giao dịch hoàn tất.
2. Tạo Histogram cho transaction duration.
3. Tạo UpDownCounter cho in-flight transactions.
4. Instrument transaction boundary bằng begin và finish.
5. Gửi request thành công, request bị từ chối và request phát sinh lỗi.
6. Xác nhận counter theo outcome và duration histogram được ghi đúng.
7. Xác nhận in-flight trở về 0 sau khi các request kết thúc.

### 10.3. Giai đoạn 2: đo queue

1. Đếm message được enqueue và dequeue.
2. Lấy queue depth từ broker metrics hoặc queue provider.
3. Ghi enqueue timestamp vào metadata theo quy ước thời gian đã chọn.
4. Khi consumer nhận message, ghi queue wait duration.
5. Ghi oldest message age nếu broker cung cấp.
6. Tạo backlog có kiểm soát bằng cách giảm tốc độ consumer.
7. Xác nhận depth và oldest age tăng trong lúc backlog tích tụ, rồi giảm khi consumer bắt kịp.

### 10.4. Giai đoạn 3: đo consumer processing

1. Tạo Histogram cho processing duration.
2. Tăng in-flight khi consumer bắt đầu và giảm khi attempt kết thúc.
3. Ghi outcome success/error.
4. Mô phỏng inventory timeout và payment timeout.
5. Tạo retry có giới hạn và kiểm tra retry counter.
6. Đưa một message giả lập không hợp lệ vào dead-letter queue.
7. Xác nhận lỗi được phân loại bằng error.type ổn định, không dùng exception message làm metric dimension.

### 10.5. Giai đoạn 4: nối producer và consumer bằng traces

1. Tạo producer span khi publish message.
2. Inject W3C Trace Context vào message headers.
3. Extract context khi consumer nhận message.
4. Tạo consumer span với parent context hoặc links theo batch semantics.
5. Tạo client spans cho inventory, payment và database calls nếu chưa có auto instrumentation.
6. Phát log trong consumer span.
7. Xác nhận Trace ID xuyên producer/consumer và log correlation đúng.
8. Kiểm tra không có span trùng cho cùng một dependency call.

### 10.6. Giai đoạn 5: kiểm thử tình huống tải và lỗi

Chạy các kịch bản:

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Traffic thấp, consumer khỏe | Queue depth thấp, wait và processing ổn định |
| Producer tăng tốc | Enqueue rate tăng; backlog có thể tăng |
| Consumer chậm | Queue wait và oldest age tăng |
| Dependency timeout | Processing duration và error/retry tăng |
| Consumer restart | Redelivery hoặc queue backlog theo broker behavior |
| Poison message | Retry đạt giới hạn và message vào dead-letter |
| Batch processing | Batch size và links/context phản ánh đúng nguồn |
| Collector unavailable | Business processing theo policy; export failure được quan sát |

Không giả lập tải production trên broker hoặc backend thật nếu chưa có môi trường được cấp riêng.

## 11. Cách đọc kết quả và tìm bottleneck

| Triệu chứng | Dữ liệu cần đối chiếu | Hướng điều tra |
|---|---|---|
| API nhanh nhưng giao dịch hoàn tất chậm | API duration, queue wait, processing duration | Backlog hoặc consumer chậm |
| Queue depth tăng liên tục | Enqueue/dequeue rate, consumer in-flight | Producer vượt capacity hoặc consumer bị nghẽn |
| Oldest age tăng nhưng depth không lớn | Queue wait, retry, partition/ordering | Một số message bị kẹt hoặc consumer không xử lý được |
| Processing p95 tăng | Consumer trace và dependency spans | Database/API downstream chậm |
| Retry tăng | Error type, dependency status, logs | Lỗi tạm thời hoặc policy retry không phù hợp |
| In-flight luôn cao | Processing duration, thread pool, broker concurrency | Worker saturation hoặc operation bị treo |
| Metrics tăng series bất thường | Attribute sets | Có ID duy nhất hoặc exception message trong dimensions |
| Trace producer/consumer bị đứt | Message headers và propagation | Inject/extract sai hoặc broker instrumentation chưa bật |
| Logs không liên kết trace | Current context và logging integration | Context không được truyền qua thread/consumer |

Khi điều tra một giao dịch, dùng trace để xem operation cụ thể. Khi xác định xu hướng hệ thống, dùng metrics để xem phân bố và tốc độ. Dùng logs để hiểu lỗi và trạng thái nghiệp vụ tại thời điểm span xảy ra.

## 12. Những lỗi thiết kế thường gặp

- Chỉ đo HTTP request duration rồi kết luận toàn bộ giao dịch đã hoàn tất.
- Dùng queue depth thay cho queue wait hoặc oldest message age.
- Tính queue wait giữa hai host bằng System.nanoTime().
- Đếm enqueue/dequeue rồi coi hiệu số là depth dù broker có redelivery, purge hoặc dead-letter.
- Đưa message ID, order ID hoặc Trace ID vào metric attributes.
- Dùng exception message làm error dimension.
- Tăng in-flight nhưng không giảm trong finally.
- Kết thúc consumer span ngay sau khi submit async task.
- Tạo một parent span duy nhất cho batch chứa nhiều trace nguồn.
- Tự inject/extract header bằng cách nối chuỗi thay vì dùng propagator.
- Tạo manual spans trùng với auto instrumentation.
- Coi API accepted là business transaction completed.
- Không đo retry và dead-letter nên backlog khó giải thích.
- Dùng dashboard chỉ có average duration, bỏ qua p95/p99.

## 13. Checklist nghiệm thu

- [ ] Transaction accepted và completed được định nghĩa riêng.
- [ ] Counter có outcome ổn định.
- [ ] Transaction duration dùng monotonic clock và ghi bằng seconds.
- [ ] In-flight tăng/giảm cân bằng trên cả success và failure.
- [ ] Queue depth lấy từ nguồn có thẩm quyền.
- [ ] Queue wait đo từ enqueue đến dequeue.
- [ ] Oldest message age được theo dõi nếu broker hỗ trợ.
- [ ] Processing duration bao trùm operation cần thiết đến completion/ack.
- [ ] Retry, failure và dead-letter có metrics riêng.
- [ ] Metric attributes có cardinality giới hạn.
- [ ] Producer/consumer spans dùng Span Kind đúng.
- [ ] Trace Context được inject/extract qua message headers.
- [ ] Batch consumers dùng links khi có nhiều parent contexts.
- [ ] Logs trong active span có Trace ID/Span ID.
- [ ] Resource identity thống nhất theo service và environment.
- [ ] Dashboard hiển thị throughput, latency, backlog và outcome.
- [ ] Alert kết hợp backlog với queue age/wait hoặc completion rate.
- [ ] Có test cho timeout, retry, redelivery, consumer restart và poison message.

## Kết luận

Một bộ đo hữu ích cho giao dịch bất đồng bộ cần tách transaction duration, queue wait, queue depth, oldest message age và consumer processing duration. Metrics cho biết tải, backlog và phân bố thời gian; traces nối producer, consumer và dependency calls; logs cung cấp sự kiện có Trace ID/Span ID để điều tra. Khi chọn đúng boundary, dùng clock phù hợp, giữ metric cardinality thấp và truyền context đúng qua message headers, nhóm vận hành có thể phân biệt API chậm, queue ùn tắc và consumer/dependency xử lý chậm trong cùng một luồng checkout.
