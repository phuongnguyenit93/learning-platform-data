# Kiểm tra sự kiện, ngoại lệ, liên kết và kết thúc span

Kiểm thử instrumentation OpenTelemetry cần xác nhận không chỉ span có được tạo hay không, mà còn kiểm tra nội dung và vòng đời của span. Một span có thể chứa events mô tả các mốc quan trọng, exception event ghi nhận lỗi, links biểu diễn quan hệ nhân quả với span khác và thời điểm kết thúc xác định khoảng thời gian thao tác được đo. Nếu các phần này sai, trace vẫn có thể xuất hiện trên backend nhưng không đủ ngữ cảnh để điều tra.

Với ứng dụng Java/Spring Boot, có thể kiểm tra logic instrumentation ở cấp unit test bằng OpenTelemetry SDK và `InMemorySpanExporter`. Cách này cho phép lấy `SpanData` đã hoàn tất và kiểm tra tên span, attributes, events, exception, links, status và thời điểm end mà không cần gửi dữ liệu qua mạng. Sau đó, integration test xác nhận instrumentation hoạt động cùng Spring context, Java Agent hoặc Collector trong môi trường gần production.

## Những gì cần kiểm tra trong một span

| Thành phần | Ý nghĩa | Assertion nên có |
| --- | --- | --- |
| Span name/kind | Mô tả thao tác và vai trò client/server/internal/producer/consumer. | Tên đúng, `SpanKind` đúng với semantics. |
| Attributes | Ngữ cảnh có cấu trúc của thao tác. | Key/value đúng, không chứa dữ liệu nhạy cảm hoặc ID động không cần thiết. |
| Events | Các mốc xảy ra trong thời gian span. | Tên event, timestamp và attributes đúng. |
| Exception event | Lỗi xảy ra trong span. | Có event `exception`, exception attributes phù hợp và status ERROR khi thao tác thất bại. |
| Links | Quan hệ nhân quả với span context khác. | SpanContext được liên kết đúng và attributes của link đúng. |
| End time | Thời điểm thao tác hoàn tất. | Span được kết thúc ở cả success và failure; dữ liệu chỉ được export sau khi end. |
| Parent/context | Quan hệ với span hiện hành. | Parent đúng, context được khôi phục sau khi scope đóng. |

Không nên chỉ assert rằng exporter có một span. Hãy xác minh dữ liệu mà hệ thống quan sát thực sự cần để chẩn đoán request.

## Thêm thư viện kiểm thử

`InMemorySpanExporter` nằm trong artifact `opentelemetry-sdk-testing`. Dùng cùng version với OpenTelemetry SDK và các artifact instrumentation của ứng dụng. Nếu project quản lý dependency bằng OpenTelemetry BOM, import BOM một lần để tránh lệch version.

Ví dụ Maven:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

`${otel.version}` phải là version BOM được project chọn. Không trộn SDK testing của một version với SDK runtime của version khác.

## Thiết lập InMemorySpanExporter cho JUnit 5

`InMemorySpanExporter` giữ các span đã hoàn tất trong bộ nhớ để test đọc lại. Dùng `SimpleSpanProcessor` để exporter nhận span ngay khi span kết thúc; cách này thuận tiện cho unit test vì không cần chờ batch interval.

```java
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class InstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();
        tracerProvider = SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
        tracer = tracerProvider.get("com.example.orders");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.shutdown();
    }
}
```

Mỗi test tạo exporter/provider riêng để tránh dữ liệu của test trước ảnh hưởng test sau. Nếu tái sử dụng exporter, gọi `reset()` giữa các test và đảm bảo provider được shutdown khi kết thúc. `SimpleSpanProcessor` phù hợp với test nhỏ; production thường dùng batch processor để giảm overhead export.

## Kiểm tra event và event attributes

Event ghi nhận một mốc xảy ra trong vòng đời span, ví dụ validation hoàn tất, retry bắt đầu hoặc fallback được sử dụng. Event không tạo một span con mới; nó nằm trên span hiện tại và có timestamp riêng.

Ví dụ thêm event có attributes:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;

Span span = tracer.spanBuilder("order.validate").startSpan();
try {
    span.addEvent("order.validation.completed",
            Attributes.of(
                    AttributeKey.stringKey("order.priority"), "standard",
                    AttributeKey.booleanKey("order.has_items"), true));
} finally {
    span.end();
}
```

Sau khi span kết thúc, đọc `SpanData` và kiểm tra event:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.trace.data.EventData;
import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals("order.validate", data.getName());
assertEquals(1, data.getEvents().size());

EventData event = data.getEvents().get(0);
assertEquals("order.validation.completed", event.getName());
assertEquals("standard", event.getAttributes().get(
        AttributeKey.stringKey("order.priority")));
assertTrue(event.getAttributes().get(
        AttributeKey.booleanKey("order.has_items")));
```

Khi test nhiều event, không phụ thuộc thứ tự nếu code có thể tạo event từ nhiều nhánh hoặc callback bất đồng bộ. Tìm event theo tên rồi kiểm tra attributes. Không đưa email, token, request body, số thẻ hoặc định danh cá nhân vào event chỉ để assertion dễ viết.

### Chọn event hay span con?

Dùng event cho một mốc ngắn nằm trong thao tác hiện tại. Dùng span con khi thao tác có thời lượng riêng, cần parent-child relationship, status hoặc attributes độc lập. Ví dụ, “cache fallback activated” có thể là event; một lần gọi HTTP sang service khác nên là client span.

Không tạo một event cho mọi vòng lặp hoặc mọi record trong batch nếu số lượng có thể rất lớn. Quá nhiều events làm span payload lớn và tăng chi phí memory, network và backend indexing.

## Kiểm tra exception event và span status

Khi một thao tác ném exception, instrumentation thường ghi exception lên span và đặt status `ERROR`. `recordException()` tạo event theo quy ước exception; việc ghi event không nên được hiểu là tự động đặt status ERROR trong mọi trường hợp. Hãy đặt status rõ ràng khi thao tác thất bại.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try {
    reserveInventory();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "inventory reservation failed");
    throw exception;
} finally {
    span.end();
}
```

Kiểm tra exception event và status:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(StatusCode.ERROR, data.getStatus().getStatusCode());
assertTrue(data.getEvents().stream()
        .anyMatch(event -> event.getName().equals("exception")));
```

Nếu cần kiểm tra exception attributes, có thể kiểm tra `exception.type` và `exception.message` trong event. Tránh assert toàn bộ stack trace vì đường dẫn file, line number và frame có thể thay đổi theo compiler/runtime. Không đưa nội dung exception chứa bí mật vào status description hoặc log.

### Không ghi nhận cùng một exception nhiều lần

Một exception có thể đi qua nhiều lớp. Nếu mỗi lớp đều gọi `recordException()` trên cùng span hoặc tạo nhiều span rồi ghi cùng exception, trace sẽ chứa event trùng và gây nhiễu. Chọn lớp chịu trách nhiệm ghi lỗi tại ranh giới thao tác phù hợp; các lớp khác có thể bổ sung context hoặc rethrow mà không ghi lại cùng exception trên cùng span.

Không nuốt exception chỉ để span có status OK. Nếu exception được xử lý thành fallback thành công, quyết định status cần theo semantics của thao tác và lỗi có còn là failure đối với caller hay không.

## Kiểm tra links giữa các span

Span link biểu diễn quan hệ nhân quả với một `SpanContext` khác mà không biến nó thành parent. Links hữu ích cho batch consumer xử lý nhiều message, fan-in, workflow hoặc tác vụ async có nhiều nguồn gốc. Parent-child thường biểu diễn một cây call; links cho phép một span liên quan tới nhiều context hoặc một context không phù hợp làm parent.

Links được thêm qua `SpanBuilder` trước khi span bắt đầu:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;

SpanContext producerContext = SpanContext.create(
        "0123456789abcdef0123456789abcdef",
        "0123456789abcdef",
        TraceFlags.getSampled(),
        TraceState.getDefault());

Span consumerSpan = tracer.spanBuilder("orders.batch.process")
        .addLink(producerContext,
                Attributes.of(AttributeKey.stringKey("messaging.operation"), "process"))
        .startSpan();
try {
    processBatch();
} finally {
    consumerSpan.end();
}
```

Trong ứng dụng thực tế, lấy `SpanContext` từ message metadata đã được propagate hoặc từ context được extract. Không tự tạo Trace ID/Span ID giả trong code production. Hai ID trong ví dụ chỉ để minh họa context hợp lệ cho unit test.

Test link:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(1, data.getLinks().size());
assertEquals(producerContext,
        data.getLinks().get(0).getSpanContext());
assertEquals("process", data.getLinks().get(0).getAttributes().get(
        AttributeKey.stringKey("messaging.operation")));
```

Khi batch xử lý nhiều message, test số links và xác nhận mỗi link trỏ đúng producer context. Không giả định một consumer span chỉ có một link. Cũng không dùng link thay cho parent nếu quan hệ thực tế là một lời gọi con đồng bộ.

## Kiểm tra span chỉ được export sau khi end

Span biểu diễn một thao tác có thời gian bắt đầu và kết thúc. SDK thường export span hoàn chỉnh sau khi `end()` được gọi. Nếu quên gọi `end()`, span có thể không xuất hiện trong exporter và batch processor có thể giữ tài nguyên lâu hơn cần thiết.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.sdk.trace.data.SpanData;

Span span = tracer.spanBuilder("cache.refresh").startSpan();
assertTrue(exporter.getFinishedSpanItems().isEmpty());

span.end();

assertEquals(1, exporter.getFinishedSpanItems().size());
SpanData data = exporter.getFinishedSpanItems().get(0);
assertTrue(data.getEndEpochNanos() >= data.getStartEpochNanos());
```

`SimpleSpanProcessor` export đồng bộ khi span kết thúc nên assertion có thể đọc exporter ngay sau `end()`. Nếu dùng `BatchSpanProcessor`, cần gọi `forceFlush()` hoặc chờ theo cơ chế đồng bộ phù hợp trong test; không dùng `Thread.sleep()` cố định để đoán thời điểm batch export.

### Luôn kết thúc span trong finally

Kết thúc span trong `finally` bảo đảm cả success và exception đều đóng span:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try {
    authorizePayment();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "authorization failed");
    throw exception;
} finally {
    span.end();
}
```

Không chỉ gọi `end()` ở nhánh success. Với async work, span phải được kết thúc khi công việc async thực sự hoàn tất, không phải ngay sau khi method trả về một `CompletionStage` hoặc `Mono` chưa được thực thi.

### Span đã end không còn là nơi bổ sung dữ liệu

Hãy thêm events, attributes, status và links ở đúng thời điểm trước khi span kết thúc. Sau `end()`, không dựa vào việc thêm event/attribute để cập nhật `SpanData` đã export. Nếu cần ghi nhận một thao tác xảy ra sau đó, tạo span/event phù hợp ở một span khác đang hoạt động.

## Kiểm tra Scope và khôi phục context

Khi span được make current, code chạy trong scope có thể lấy span qua `Span.current()`. Đóng `Scope` phải khôi phục context trước đó, kể cả khi code ném exception.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span previous = Span.current();
Span span = tracer.spanBuilder("request.handle").startSpan();
try (Scope scope = span.makeCurrent()) {
    assertEquals(span.getSpanContext(), Span.current().getSpanContext());
} finally {
    span.end();
}
assertEquals(previous.getSpanContext(), Span.current().getSpanContext());
```

Không giữ `Scope` qua thread boundary. Với executor, `CompletableFuture`, Reactor hoặc message listener, cần propagate context theo cơ chế tương ứng. Test context ở cả thread/callback nhận việc, không chỉ ở thread tạo span.

## Kiểm thử một thao tác có event, exception và end

Có thể viết một service nhỏ để kiểm tra các hành vi cùng lúc. Trong production, tracer nên được inject hoặc lấy từ OpenTelemetry SDK/Java Agent đã cấu hình; ví dụ dưới đây minh họa manual instrumentation:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;

class InventoryService {
    private final Tracer tracer;

    InventoryService(Tracer tracer) {
        this.tracer = tracer;
    }

    void reserve(boolean available) {
        Span span = tracer.spanBuilder("inventory.reserve").startSpan();
        try {
            span.addEvent("inventory.check.started");
            if (!available) {
                throw new IllegalStateException("inventory unavailable");
            }
            span.addEvent("inventory.reservation.completed");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR, "inventory reservation failed");
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Unit test có thể gọi `reserve(true)` rồi xác nhận event success và status không phải ERROR; gọi `reserve(false)` rồi xác nhận exception event, status ERROR và span vẫn xuất hiện sau khi kết thúc. Kiểm tra chính xác số events theo từng đường đi.

Không ghi `orderId`, email hoặc thông tin tồn kho nhạy cảm vào event chỉ để test. Dùng thuộc tính giả lập có miền giá trị nhỏ như `inventory.region` hoặc `inventory.source` nếu cần kiểm tra attributes.

## Kiểm thử với BatchSpanProcessor

Trong ứng dụng thực tế, BatchSpanProcessor thường được dùng để giảm số lần export. Vì vậy test không nên giả định span sẽ có ngay trong exporter sau khi `end()`.

Ví dụ kiểm tra flush:

```java
import java.util.concurrent.TimeUnit;

import io.opentelemetry.sdk.common.CompletableResultCode;

span.end();
CompletableResultCode flushResult = tracerProvider.forceFlush();
flushResult.join(10, TimeUnit.SECONDS);

assertEquals(1, exporter.getFinishedSpanItems().size());
```

Đặt timeout hữu hạn để test không treo. Nếu flush thất bại hoặc timeout, báo test failure rõ ràng thay vì tiếp tục assertion trên danh sách rỗng. `forceFlush()` có thể flush nhiều processor của provider; chỉ dùng trong test hoặc lifecycle cần thiết, không gọi cho mọi request production.

## Kiểm thử Spring Boot integration

Unit test với in-memory exporter kiểm tra logic tạo span. Integration test cần xác nhận instrumentation hoạt động trong Spring context và các framework được dùng:

- Khởi động context bằng `@SpringBootTest` hoặc test slice phù hợp.
- Gọi HTTP endpoint test để tạo server span.
- Thực hiện một dependency call (HTTP client, JDBC hoặc messaging) để xác nhận client span.
- Xác nhận context được propagate và parent-child relationship đúng.
- Kiểm tra exception handler có giữ thông tin lỗi phù hợp mà không ghi duplicate exception events.
- Đóng context sau test để SDK/provider được shutdown đúng lifecycle.

Nếu Java Agent là thành phần production, cần có một integration test chạy JVM với agent tương ứng hoặc một smoke test trong môi trường staging. Unit test tự tạo SDK provider không chứng minh Java Agent đã được nạp trong deployment thật.

Với Spring Boot auto-configuration, tránh tạo thêm một `SdkTracerProvider` toàn cục chỉ để test nếu starter/agent đã sở hữu provider. Có thể inject `OpenTelemetry`/`Tracer` từ context và dùng test exporter theo cách cấu hình test được hỗ trợ. Khi thay bean, đảm bảo chỉ có một provider được dùng để tránh span trùng hoặc context không nhất quán.

## Kiểm thử OTLP và Collector riêng biệt

In-memory exporter không kiểm tra serialization OTLP, DNS, TLS, authentication, Collector processors hoặc backend ingest. Những phần này cần integration test riêng:

1. Khởi động Collector test với OTLP receiver và debug exporter hoặc backend test.
2. Cấu hình ứng dụng/SDK gửi OTLP tới endpoint test.
3. Tạo một request canary có span name và attributes đã biết.
4. Xác nhận Collector receiver accepted tăng.
5. Xác nhận exporter/debug output có event, exception, links và status dự kiến.
6. Kiểm tra backend query được span và trace context đúng.
7. Thử lỗi network/TLS/auth để xác nhận test phát hiện export failure.

Giữ test endpoint và credentials riêng cho môi trường test. Không dùng backend production hoặc ghi dữ liệu cá nhân thật trong integration test.

## Những lỗi test instrumentation thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Exporter không có span | Quên `end()`, sampler không recording hoặc provider chưa dùng processor. | Kiểm tra sampler, provider wiring và `finally` end. |
| Span có nhưng không có event | Event được thêm sau end hoặc code path không chạy. | Thêm event trước end và assert đường đi cụ thể. |
| Exception event có nhưng status vẫn UNSET | Chỉ gọi `recordException()` mà không đặt status. | Đặt `StatusCode.ERROR` khi thao tác thất bại theo semantics. |
| Exception event bị trùng | Nhiều lớp ghi cùng exception trên cùng span. | Chọn một ranh giới chịu trách nhiệm ghi exception. |
| Link không xuất hiện | Link được thêm sau khi span bắt đầu hoặc context không hợp lệ. | Dùng `SpanBuilder.addLink()` trước `startSpan()` và kiểm tra IDs. |
| Span chưa có trong exporter ngay sau end | Dùng BatchSpanProcessor và chưa flush. | Gọi `forceFlush()` với timeout hữu hạn trong test. |
| Parent/context sai trong callback | Context không được propagate qua async boundary. | Dùng context propagation và test trên executor/reactive callback. |
| Test pass nhưng production không có spans | Unit test không chạy Java Agent hoặc cấu hình runtime thật. | Thêm agent smoke test/integration test với topology thật. |

## Checklist cho từng loại assertion

**Events**

- Tên event mô tả hành động rõ ràng.
- Event được thêm trước khi span end.
- Attributes có kiểu dữ liệu và giá trị đúng.
- Không tạo event quá nhiều hoặc chứa dữ liệu nhạy cảm.

**Exceptions**

- Exception event được ghi đúng một lần tại ranh giới phù hợp.
- Span status được đặt ERROR khi thao tác thất bại.
- Exception type/message có ích nhưng không làm lộ secret/PII.
- Span vẫn được end trong `finally` khi exception được ném lại.

**Links**

- Link trỏ đúng Trace ID/Span ID và TraceFlags.
- Link được thêm khi build span, trước `startSpan()`.
- Dùng link cho quan hệ nhân quả không phải parent-child.
- Batch consumer có thể có nhiều links và được test đầy đủ.

**End/lifecycle**

- Span được end trên cả success và failure.
- Scope được đóng và context trước đó được khôi phục.
- Batch processor được force flush trong test khi cần.
- Async span chỉ end khi công việc thực sự hoàn tất.

## Nguyên tắc viết test bền vững

- Dùng in-memory exporter để assertion trên `SpanData`, không kiểm tra log console bằng chuỗi dễ thay đổi.
- Tạo provider/exporter riêng cho mỗi test hoặc reset rõ ràng.
- Kiểm tra semantics và attributes quan trọng, tránh phụ thuộc stack trace hoặc timestamp chính xác.
- Không dùng sleep cố định để đợi batch; dùng `forceFlush()` với timeout.
- Không kiểm tra implementation detail không phải hợp đồng instrumentation.
- Test cả success, exception, link, end và context restoration.
- Bổ sung integration test cho Java Agent, Spring Boot, OTLP và Collector.
- Không để test ghi telemetry thật tới backend production.

Kiểm tra events, exceptions, links và kết thúc span giúp bảo đảm trace có đủ ngữ cảnh để giải thích điều gì đã xảy ra trong ứng dụng Java/Spring Boot. Dùng `InMemorySpanExporter` để kiểm tra `SpanData` sau khi span hoàn tất; xác nhận event và attributes, exception event cùng status ERROR, links được thêm trước khi start, và `end()` luôn chạy trong cả success lẫn failure. Kết hợp unit test với Spring/Java Agent và OTLP/Collector integration test để kiểm tra cả semantics trong code lẫn đường đi telemetry thực tế.
