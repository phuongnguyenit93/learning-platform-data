# Tránh rò ngữ cảnh hoặc gắn span vào sai yêu cầu

Trong distributed tracing, một span chỉ được gắn đúng vào trace khi ứng dụng giữ và truyền đúng ngữ cảnh của operation đang xử lý. Lỗi context propagation có thể khiến span của request A xuất hiện trong trace của request B, một trace bị tách thành nhiều phần hoặc log mang TraceId không khớp với span. Các lỗi này thường xuất hiện ở ranh giới giữa thread, thread pool, callback bất đồng bộ, reactive pipeline và message broker.

OpenTelemetry cung cấp Context API để quản lý ngữ cảnh trong một đơn vị thực thi và Propagators API để truyền ngữ cảnh qua ranh giới tiến trình. Jaeger v2 nhận các span đã mang TraceId, SpanId và quan hệ cha-con; backend không thể tự sửa một quan hệ đã bị ứng dụng gắn sai. Vì vậy, cần bảo đảm context được tạo, kích hoạt, truyền và khôi phục đúng trước khi OTLP exporter gửi span tới Jaeger.

Bài học này tập trung vào việc ngăn rò context và liên kết nhầm span trong Java service. Nội dung áp dụng cho ứng dụng Spring Boot, xử lý bất đồng bộ, Reactor, message consumer và các workload chạy trên Kubernetes.

## 1. Context propagation là gì?

OpenTelemetry Context là một đối tượng chứa giá trị gắn với đơn vị thực thi hiện tại. Với tracing, Context thường chứa Span hiện tại cùng các thông tin liên quan như Baggage. Context được dùng để xác định span cha khi tạo span mới, liên kết log với trace và duy trì ngữ cảnh qua các lời gọi hàm.

Context propagation gồm hai hoạt động:

- **Extract:** đọc ngữ cảnh từ carrier bên ngoài, chẳng hạn HTTP header hoặc message header, rồi khôi phục thành OpenTelemetry Context.
- **Inject:** lấy Context hiện tại và ghi thông tin cần truyền vào carrier để hệ thống tiếp theo có thể extract.

~~~mermaid
flowchart LR
    A["Request A"] --> B["HTTP server"]
    B --> C["Extract traceparent"]
    C --> D["Context A / Server span A"]
    D --> E["Async task hoặc HTTP client"]
    E --> F["Inject traceparent"]
    F --> G["Service tiếp theo"]
    G --> H["Extract và tạo span con"]
~~~

Khi Service A gọi Service B, A truyền TraceId và SpanId hiện tại. B dùng SpanId của A làm ParentSpanId cho span mới. Nhờ đó, Jaeger có thể dựng quan hệ nhân quả giữa hai service. OpenTelemetry mặc định sử dụng W3C Trace Context và W3C Baggage trong cấu hình Java phổ biến. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/).

### 1.1. Context khác với Span

Context là vùng chứa ngữ cảnh đang hoạt động; Span là bản ghi một operation cụ thể.

| Khái niệm | Nội dung | Vai trò |
|---|---|---|
| TraceId | Định danh trace | Nhóm các span thuộc cùng hành trình |
| SpanId | Định danh span hiện tại | Nhận diện operation và làm parent cho span con |
| ParentSpanId | Span cha | Biểu diễn quan hệ cha-con |
| OpenTelemetry Context | Span hiện tại và các giá trị context khác | Cung cấp ngữ cảnh cho code đang thực thi |
| Baggage | Các cặp key/value cần truyền giữa service | Chia sẻ metadata có kiểm soát qua ranh giới service |

Không nên coi một chuỗi TraceId được lưu trong biến là đầy đủ context. Context còn mang SpanContext, trạng thái remote/local, sampling flags và có thể chứa Baggage. Tự sao chép riêng TraceId rồi tạo span mới có thể làm mất quan hệ parent hoặc thông tin propagation khác.

### 1.2. Context được kích hoạt theo phạm vi

Trong OpenTelemetry Java, **Context.current()** trả về Context đang được kích hoạt trên thread hiện tại. Khi cần đặt một span làm span hiện tại, gọi **span.makeCurrent()** để nhận **Scope**. Khi kết thúc phạm vi xử lý, phải đóng Scope để khôi phục Context trước đó.

Mẫu chuẩn:

~~~java
Span span = tracer.spanBuilder("checkout.calculate").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateTotal();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

**try-with-resources** bảo đảm Scope được đóng cả khi method kết thúc bình thường hoặc ném exception. **span.end()** kết thúc vòng đời span. Đóng Scope và kết thúc Span là hai việc khác nhau: Scope khôi phục Context hiện tại, còn end() hoàn tất bản ghi span.

Không giữ Scope mở qua toàn bộ vòng đời của một request khác, không lưu Scope trong biến static và không đóng Scope ở một thread khác với thread đã kích hoạt nó.

## 2. W3C Trace Context và Baggage

### 2.1. Header traceparent

W3C Trace Context dùng header **traceparent** để truyền thông tin trace cơ bản. Dạng phổ biến của version 00:

~~~text
00-<trace-id>-<parent-id>-<trace-flags>
~~~

Ví dụ minh họa:

~~~text
00-a0892f3577b34da6a3ce929d0e0e4736-f03067aa0ba902b7-01
~~~

Các phần gồm:

- **version:** phiên bản định dạng header, ví dụ 00.
- **trace-id:** 32 ký tự hex định danh trace.
- **parent-id:** 16 ký tự hex định danh span hiện tại ở phía gửi; phía nhận dùng nó làm parent.
- **trace-flags:** các cờ trace, trong đó bit sampled thường được biểu diễn bằng giá trị 01.

Header **tracestate** có thể đi kèm để mang thông tin trạng thái vendor-specific. Không tự parse hoặc nối chuỗi traceparent bằng code nghiệp vụ. Dùng W3C propagator để kiểm tra định dạng, xử lý version và extract context theo chuẩn.

Nếu header thiếu hoặc không hợp lệ, propagator không thể khôi phục remote parent hợp lệ. Khi đó server instrumentation thường tạo trace mới. Nếu một service nhận trace context hợp lệ nhưng gắn nhầm context từ request khác, các span có thể bị nối vào trace sai.

### 2.2. Baggage không phải trace identity

Baggage là tập key/value được truyền cùng context, ví dụ:

~~~text
baggage: tenant.tier=standard,workflow=checkout
~~~

Baggage không thay thế TraceId hoặc SpanId. Nó cung cấp metadata để các service có thể đưa ra quyết định hoặc bổ sung ngữ cảnh xử lý. Chỉ thêm những giá trị thực sự cần thiết, có kích thước nhỏ và được phép truyền qua các ranh giới service.

Không đưa password, access token, session cookie, email, số điện thoại hoặc dữ liệu cá nhân nhạy cảm vào Baggage. Baggage có thể được chuyển tiếp qua nhiều service và ranh giới tổ chức; một giá trị được thêm ở đầu chuỗi có thể xuất hiện trong nhiều thành phần phía sau. Baggage cũng không phải cơ chế xác thực hay phân quyền.

Nếu cần dùng Baggage để tạo span attribute, hãy chọn rõ key cần thiết, kiểm tra nguồn dữ liệu và tránh biến giá trị có cardinality cao thành nhãn truy vấn không kiểm soát.

### 2.3. Cấu hình propagator trong Java

Có thể cấu hình propagator bằng system property hoặc biến môi trường:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Các propagator thường gặp gồm:

| Propagator | Mục đích |
|---|---|
| tracecontext | W3C Trace Context (traceparent, tracestate) |
| baggage | W3C Baggage |
| b3 | B3 single-header |
| b3multi | B3 multi-header |
| jaeger | Định dạng propagation Jaeger cũ |
| xray | AWS X-Ray trace header |

Các service trong cùng một luồng cần có cấu hình tương thích. Nếu một service chỉ inject B3 nhưng service kế tiếp chỉ extract W3C Trace Context, trace có thể bị đứt tại ranh giới đó. Không bật nhiều định dạng chỉ để “chắc chắn”; xác định giao thức được các service và proxy sử dụng rồi cấu hình propagator thống nhất. [OpenTelemetry Java SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/).

## 3. Vì sao context có thể rò hoặc gắn sai request?

### 3.1. Không đóng Scope

Đây là nguyên nhân thường gặp khi code tự instrument. Nếu gọi makeCurrent() nhưng không đóng Scope, thread có thể tiếp tục giữ Context của operation trước. Khi thread được tái sử dụng, code xử lý request tiếp theo có nguy cơ tạo span con dưới parent cũ.

Ví dụ dễ gây lỗi:

~~~java
Span span = tracer.spanBuilder("request.process").startSpan();
Scope scope = span.makeCurrent();

processRequest();

// Nếu exception hoặc return xảy ra trước scope.close(),
// context cũ có thể còn được kích hoạt trên thread.
span.end();
~~~

Cách an toàn:

~~~java
Span span = tracer.spanBuilder("request.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    processRequest();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Luôn đóng Scope trong finally hoặc try-with-resources. Không dựa vào việc thread sẽ tự được reset khi request hoàn thành.

### 3.2. Thread pool tái sử dụng thread

Thread pool thường dùng một nhóm thread cố định để thực hiện nhiều task. Thread A có thể xử lý request A, sau đó được dùng lại cho task B. Nếu context của A không được khôi phục đúng, task B có thể nhìn thấy context cũ.

Không nên tự lưu TraceId trong ThreadLocal rồi đọc lại ở task kế tiếp. ThreadLocal gắn với thread, không tự hiểu ranh giới request. Nếu cần dùng ThreadLocal cho thư viện tích hợp, phải có cơ chế lưu giá trị trước đó, đặt context mới và khôi phục giá trị cũ trong finally.

OpenTelemetry Context API cung cấp wrapper cho Executor để capture Context lúc submit task và kích hoạt Context đó khi task chạy.

### 3.3. Bất đồng bộ nhưng không truyền context

Một request có thể tạo task mới qua Executor, CompletableFuture, @Async, scheduler hoặc callback. Khi code chạy trên thread khác, Context.current() không tự động mang context của thread gửi task trong mọi trường hợp.

Nếu không truyền context, span được tạo bên trong task có thể trở thành root span mới hoặc gắn vào một context không liên quan. Trace sẽ bị tách hoặc parent sai.

### 3.4. Dùng chung carrier hoặc header map

Nếu một message producer tái sử dụng header map giữa các message mà không xóa traceparent, tracestate hoặc baggage cũ, message tiếp theo có thể mang context của message trước.

Mỗi message cần có carrier phù hợp với lần gửi đó. Khi tái sử dụng cấu trúc header, hãy thay thế hoặc xóa các propagation header trước khi inject context mới. Không giữ traceparent trong biến toàn cục hoặc object singleton để dùng cho nhiều request.

### 3.5. Nhầm Context với MDC

MDC của SLF4J/Logback thường dùng để gắn TraceId, SpanId vào log. MDC là logging context, còn OpenTelemetry Context quản lý span và propagation. Hai cơ chế có thể được bridge nhưng không tự động đồng nhất trong mọi cấu hình.

Nếu tự đặt TraceId vào MDC mà không khôi phục giá trị cũ, log của request tiếp theo có thể mang TraceId sai. Không dùng MDC làm nguồn để tạo parent span; hãy lấy span hiện tại từ OpenTelemetry Context.

## 4. Truyền context qua Executor và CompletableFuture

### 4.1. Dùng Context.taskWrapping

OpenTelemetry Java cung cấp **Context.taskWrapping()** để bọc Executor hoặc ExecutorService. Wrapper capture Context hiện tại khi task được submit và khôi phục context khi task chạy.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService rawExecutor = Executors.newFixedThreadPool(8);
Executor executor = Context.taskWrapping(rawExecutor);

void processAsync(Tracer tracer) {
    executor.execute(() -> {
        Span child = tracer.spanBuilder("inventory.lookup").startSpan();

        try (Scope scope = child.makeCurrent()) {
            lookupInventory();
        } catch (RuntimeException exception) {
            child.recordException(exception);
            child.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            child.end();
        }
    });
}
~~~

Khi processAsync() được gọi bên trong request span đang hoạt động, wrapper capture Context đó. Khi task chạy, span inventory.lookup được tạo dưới đúng parent. Sau khi callback kết thúc, wrapper khôi phục Context trước đó của thread worker.

Nếu dùng ExecutorService:

~~~java
ExecutorService rawPool = Executors.newFixedThreadPool(8);
ExecutorService contextualPool = Context.taskWrapping(rawPool);

contextualPool.submit(() -> {
    performBackgroundWork();
});
~~~

Context.taskWrapping() xử lý việc truyền Context qua lời gọi executor. Nếu code trong task tự tạo span và cần đặt span đó làm current trong một phạm vi cụ thể, vẫn dùng try (Scope scope = span.makeCurrent()) và đóng scope đúng cách. [OpenTelemetry Java Context API](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java).

### 4.2. Capture context rõ ràng cho task độc lập

Khi cần giữ context tại thời điểm submit, có thể capture và wrap task trực tiếp:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    processPayment();
}));
~~~

captured.wrap() kích hoạt context đã capture khi Runnable chạy và khôi phục context của worker sau khi Runnable hoàn thành. Đây là cách rõ ràng khi muốn kiểm soát chính xác context nào được chuyển vào task.

Không capture context ở thời điểm task thực sự chạy nếu mục tiêu là truyền context của request gửi task. Khi đó thread worker có thể đang có context khác hoặc không còn request ban đầu.

### 4.3. CompletableFuture

Các phương thức thenApplyAsync, thenComposeAsync hoặc supplyAsync có thể chuyển công việc sang executor khác. Dùng executor đã được bọc context:

~~~java
ExecutorService rawPool = Executors.newFixedThreadPool(8);
Executor contextualExecutor = Context.taskWrapping(rawPool);

CompletableFuture.supplyAsync(
        () -> loadOrder(),
        contextualExecutor)
    .thenApplyAsync(
        order -> calculateTotal(order),
        contextualExecutor)
    .thenAcceptAsync(
        total -> publishInvoice(total),
        contextualExecutor);
~~~

Mỗi bước async được thực thi qua contextual executor nên context được capture tại lúc submit từng bước. Nếu dùng common ForkJoinPool mặc định hoặc executor không được instrument, không nên giả định context sẽ được truyền đúng. Hãy dùng executor được hỗ trợ hoặc bọc rõ ràng.

Nếu chuỗi async được khởi tạo sau khi request span đã kết thúc, context vẫn có thể mang SpanContext của parent đã kết thúc. Khi đó cần thiết kế vòng đời span phù hợp: tạo span cho background operation với parent hoặc link thích hợp, rồi kết thúc span khi task hoàn thành. Không giữ một Scope mở trên thread request để chờ một tác vụ chạy ở thread khác.

## 5. Spring @Async và ThreadPoolTaskExecutor

Trong Spring, @Async thường chạy method trên executor. Nếu executor sử dụng thread pool, context cần được capture tại thời điểm gửi task và kích hoạt khi task chạy.

Spring ThreadPoolTaskExecutor hỗ trợ TaskDecorator. Có thể dùng decorator để wrap Runnable bằng OpenTelemetry Context:

~~~java
import io.opentelemetry.context.Context;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
public class AsyncConfiguration {

    @Bean("traceExecutor")
    public Executor traceExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("trace-async-");
        executor.setTaskDecorator(task -> Context.current().wrap(task));
        executor.initialize();
        return executor;
    }
}
~~~

Dùng executor này trong service:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReceiptService {

    @Async("traceExecutor")
    public void sendReceipt(String orderId) {
        renderAndSendReceipt(orderId);
    }
}
~~~

Bật async processing trong ứng dụng bằng @EnableAsync trên configuration phù hợp. TaskDecorator được áp dụng khi task được đưa vào executor; decorator capture Context hiện tại rồi wrap task để khôi phục context khi chạy.

Nếu Spring Boot hoặc instrumentation đang tự động quản lý propagation cho executor cụ thể, hãy xác minh trước khi thêm decorator thủ công để tránh bọc lặp hoặc gây overhead không cần thiết. Spring Framework cũng cung cấp ContextPropagatingTaskDecorator từ Spring Framework 6.1 để truyền observation/logging context qua task; khả năng tích hợp với OpenTelemetry phụ thuộc context propagation bridge được cài trong ứng dụng. [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html).

### 5.1. Những lỗi riêng của @Async

- Gọi method @Async trong cùng class có thể bỏ qua Spring proxy, khiến method không chạy trên executor như dự kiến.
- Tạo new Thread() trực tiếp không dùng executor đã cấu hình.
- Chỉ thêm TaskDecorator vào một executor trong khi @Async đang sử dụng executor khác.
- Dùng executor chung cho nhiều workload nhưng không áp dụng cùng chính sách context.
- Bắt exception rồi bỏ qua khiến span không được đánh dấu lỗi dù operation thất bại.

Hãy kiểm tra executor thực tế mà Spring chọn, xác nhận task chạy trên thread có prefix mong muốn và xem trace trong Jaeger để bảo đảm span async thuộc đúng request.

## 6. Context trong Reactor và reactive pipeline

Reactive pipeline có thể chuyển execution giữa nhiều thread qua publishOn, subscribeOn, scheduler hoặc callback. Reactor sử dụng Reactor Context để giữ dữ liệu theo subscription; OpenTelemetry Context là một API riêng. Không nên giả định ThreadLocal luôn đại diện cho đúng subscription hiện tại.

Các instrumentation phù hợp của OpenTelemetry có thể kết nối Reactor Context với OpenTelemetry Context để duy trì trace qua các operator. Khi dùng Spring WebFlux, Reactor Netty hoặc thư viện reactive khác, kiểm tra phiên bản instrumentation và cơ chế context propagation được bật.

Nguyên tắc khi làm việc với reactive code:

- Không giữ Scope mở từ lúc tạo Mono tới khi pipeline kết thúc nếu việc subscribe có thể xảy ra ở thread khác.
- Tránh đọc Context.current() tại thời điểm khai báo pipeline nếu operation thực sự chạy ở thời điểm subscribe.
- Dùng instrumentation tương thích với Reactor để context được kích hoạt đúng trong callback.
- Nếu tự instrument operator, tạo span trong phạm vi thực thi thực tế và kết thúc span theo tín hiệu terminal như complete, error hoặc cancel.
- Không lưu một Span vào biến mutable dùng chung cho nhiều subscription.

Một lỗi thường gặp là tạo span ngay khi method trả về Mono, rồi kết thúc span trước khi publisher thực sự được subscribe. Khi đó span có thể có thời lượng gần bằng không và không bao phủ operation. Hãy tạo span trong execution path phù hợp, ví dụ dùng defer hoặc instrumentation reactive được hỗ trợ, rồi kết thúc khi publisher hoàn tất.

Với Spring Framework 6.1+, ContextPropagatingTaskDecorator hỗ trợ task được chạy trên thread khác trong TaskExecutor, nhưng nó không thay thế Reactor Context propagation. Hai cơ chế giải quyết hai loại chuyển execution khác nhau.

## 7. Truyền context qua message broker

HTTP thường có một request và một response đồng bộ. Message broker có thể tạo ra luồng xử lý bất đồng bộ kéo dài qua nhiều service, nhiều consumer và nhiều lần retry. Producer cần inject context vào message header; consumer extract context từ header để tạo span xử lý.

### 7.1. Producer inject context

Ví dụ carrier-agnostic với Map làm message header:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(
        Context.current(),
        headers,
        (carrier, key, value) -> carrier.put(key, value));

sendMessage(topic, payload, headers);
~~~

Producer inject context hiện tại vào carrier. Adapter của Kafka, RabbitMQ hoặc broker khác sẽ chuyển các key/value đó sang message header theo API tương ứng. Ví dụ này mô tả cơ chế chung; cách chuyển String thành byte[] và thêm header phụ thuộc client library.

Mỗi message phải mang context của operation đã tạo ra message đó. Nếu tái sử dụng header map, cần loại bỏ propagation header cũ trước khi inject.

### 7.2. Consumer extract và tạo span

Khi nhận message, consumer extract context từ header. Dùng Context.root() làm context nền cho message độc lập giúp task không kế thừa context còn sót lại trên worker thread nếu message không có trace header hợp lệ.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.Collections;
import java.util.Map;

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<Map<String, String>>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier == null ? Collections.emptyList() : carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier == null ? null : carrier.get(key);
            }
        };

TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();

Context extracted = propagator.extract(Context.root(), messageHeaders, getter);

Span consumerSpan = tracer.spanBuilder("orders.consume")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    processOrder(messagePayload);
} catch (RuntimeException exception) {
    consumerSpan.recordException(exception);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    consumerSpan.end();
}
~~~

Trong code thực tế, khai báo getter dùng chung thay vì tạo lại cho mỗi message. Nếu dùng Kafka instrumentation hoặc instrumentation của broker tương ứng, thư viện có thể tự inject/extract context và tạo producer/consumer span; tránh thực hiện thêm propagation thủ công song song nếu sẽ tạo span trùng.

### 7.3. Batch consumer và Span Links

Một consumer có thể nhận nhiều message trong cùng một batch. Mỗi message có thể đến từ một trace khác nhau. Nếu chọn context của message đầu tiên làm parent cho toàn bộ batch, các message còn lại sẽ bị gắn sai vào trace đó.

Với batch có nhiều upstream context độc lập, có thể tạo một span xử lý batch riêng và thêm Span Link tới từng SpanContext hợp lệ:

~~~java
SpanBuilder builder = tracer.spanBuilder("orders.batch.process")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

for (Context messageContext : extractedMessageContexts) {
    SpanContext remote = Span.fromContext(messageContext).getSpanContext();

    if (remote.isValid()) {
        builder.addLink(remote);
    }
}

Span batchSpan = builder.startSpan();

try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(messages);
} finally {
    batchSpan.end();
}
~~~

Links biểu diễn quan hệ với nhiều operation nguồn mà không giả vờ rằng tất cả message đều có cùng một parent. Đây là mô hình phù hợp hơn cho batch, fan-in hoặc công việc được kích hoạt bởi nhiều sự kiện độc lập.

### 7.4. Retry và dead-letter queue

Khi consumer retry message, hãy quyết định rõ quan hệ trace cho từng lần thử:

- Giữ trace context gốc của message để lần xử lý tiếp tục liên quan tới producer.
- Tạo span riêng cho mỗi lần xử lý hoặc retry để quan sát từng attempt.
- Ghi số lần thử bằng attribute có cardinality được kiểm soát.
- Khi chuyển message sang dead-letter queue, inject context của operation chuyển tiếp hoặc tạo span cho thao tác dead-letter.

Không giữ lại context của message trước trong consumer thread. Mỗi message mới phải extract context từ header của chính nó, kể cả khi header bị thiếu hoặc không hợp lệ.

## 8. Ngăn context từ bên ngoài gây liên kết sai

Context nhận qua HTTP header hoặc message header có thể đến từ hệ thống bên ngoài phạm vi tin cậy. Trace context là metadata quan sát, không phải danh tính người dùng và không phải bằng chứng xác thực.

Nếu một endpoint công khai chấp nhận mọi traceparent, caller bên ngoài có thể gửi TraceId tùy ý hoặc sampling flag. Điều này có thể làm trace bị trộn với dữ liệu do bên ngoài kiểm soát, ảnh hưởng tới sampling hoặc gây nhầm lẫn khi điều tra.

Tại trust boundary, hãy xác định chính sách rõ ràng:

- Với service nội bộ đã được xác thực, thường có thể tiếp tục remote context hợp lệ.
- Với request từ Internet hoặc đối tác không tin cậy, cân nhắc bỏ remote parent và bắt đầu trace nội bộ mới.
- Nếu cần giữ mối liên hệ với trace bên ngoài, có thể lưu remote SpanContext dưới dạng link sau khi kiểm tra tính hợp lệ.
- Không dùng trace ID, baggage hoặc tracestate để quyết định quyền truy cập.
- Không chuyển tiếp Baggage không được kiểm soát qua ranh giới tổ chức.

Nếu cần bắt đầu trace mới tại edge, instrumentation có thể được cấu hình để không nhận parent từ nguồn không tin cậy hoặc tạo root span riêng theo chính sách. Hãy kiểm tra cách framework instrumentation extract context trước khi thêm filter thủ công; tránh tạo hai server span cho cùng request.

## 9. Context propagation và Jaeger v2

Jaeger nhận các span qua OTLP. Mỗi span đã mang TraceId, SpanId, ParentSpanId hoặc links. Jaeger dựng trace dựa trên những trường đó; nó không tự suy ra request nào đã tạo span hoặc sửa lại quan hệ bị ứng dụng gắn sai.

| Tình trạng propagation | Kết quả có thể thấy trong Jaeger |
|---|---|
| Context được truyền đúng | Span ở các service nằm trong cùng trace và có quan hệ parent hợp lý |
| Không truyền context | Mỗi service có thể tạo root span riêng, trace bị phân mảnh |
| Dùng context của request trước | Span của request mới xuất hiện dưới trace cũ |
| Không đóng Scope | Span sau có thể kế thừa context không đúng trên thread tái sử dụng |
| Batch dùng parent tùy ý | Nhiều operation độc lập bị gom vào một trace theo quan hệ giả |
| Baggage bị truyền quá rộng | Metadata không cần thiết xuất hiện ở nhiều service, tăng rủi ro lộ dữ liệu |

Khi điều tra, mở trace và kiểm tra:

- TraceId có đúng với request đang kiểm thử không?
- Span server có phải root hoặc child của remote parent dự kiến không?
- Span async có được tạo dưới đúng request span không?
- Span consumer có liên hệ với producer span qua parent hoặc links phù hợp không?
- Các span có timestamp và thời lượng hợp lý không?
- Có span nào từ service hoặc request khác xuất hiện trong cùng trace không?

Nếu TraceId đúng nhưng ParentSpanId sai, kiểm tra nơi tạo span và Context hiện tại tại thời điểm gọi startSpan(). Nếu trace bị tách, kiểm tra inject/extract ở ranh giới HTTP hoặc message trước khi điều tra storage.

## 10. Chẩn đoán context leak và liên kết nhầm

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Request B có TraceId của request A | Scope A chưa đóng hoặc ThreadLocal tự quản lý không được khôi phục | Dùng try-with-resources, loại bỏ ThreadLocal thủ công |
| Span async trở thành root span | Context không được truyền qua executor | Dùng Context.taskWrapping hoặc Context.wrap |
| Span async gắn vào trace không liên quan | Context được capture quá muộn trên worker thread | Capture context lúc submit task |
| Chỉ lỗi khi tải cao | Thread pool tái sử dụng thread và có race/context leak | Kiểm tra scope, executor decorator và concurrent requests |
| Trace bị đứt sau HTTP call | Header không được inject hoặc extract, protocol không tương thích | Kiểm tra W3C Trace Context và HTTP instrumentation |
| Trace bị đứt sau message broker | Producer không ghi header hoặc consumer không extract | Kiểm tra carrier và broker instrumentation |
| Mọi message batch cùng parent | Dùng một message context làm parent cho cả batch | Tạo batch span với links tới các upstream context |
| Log mang TraceId sai nhưng trace đúng | MDC không được khôi phục | Dùng logging instrumentation và dọn MDC theo scope |
| Baggage xuất hiện ngoài phạm vi mong muốn | Propagator chuyển tiếp metadata quá rộng | Giới hạn key, lọc tại trust boundary |
| Trace bên ngoài chi phối sampling | Tin sampling flag từ remote caller không đáng tin | Áp dụng chính sách trust boundary và sampler phù hợp |

### 10.1. Kiểm tra Context.current()

Khi nghi ngờ thread còn context cũ, ghi log có kiểm soát ngay tại ranh giới task:

~~~java
SpanContext current = Span.current().getSpanContext();

logger.debug(
        "traceId={}, spanId={}, valid={}",
        current.getTraceId(),
        current.getSpanId(),
        current.isValid());
~~~

Chỉ dùng log này trong môi trường kiểm thử hoặc khi cần chẩn đoán; tránh log baggage hoặc dữ liệu request nhạy cảm. Đặt kiểm tra ở đầu và cuối task để xác nhận context được kích hoạt trong đúng phạm vi.

Nếu task được kỳ vọng là độc lập nhưng Span.current() vẫn hợp lệ trước khi tạo span mới, hãy xác minh task bắt đầu với context root hoặc context được capture có chủ đích. Đừng chỉ xóa ThreadLocal toàn cục vì có thể phá context do instrumentation quản lý.

### 10.2. Kiểm tra Scope và exception path

Thêm kiểm thử cho cả đường thành công và đường ném exception. Scope phải được đóng trong cả hai trường hợp. Với callback có nhiều nhánh return, dùng try-with-resources để tránh một nhánh quên khôi phục context.

### 10.3. Kiểm tra header propagation

Ở môi trường kiểm thử, có thể kiểm tra request outbound có traceparent hợp lệ và service đích tạo span với TraceId tương ứng. Không chỉnh sửa header thủ công bằng cách nối TraceId từ log. Dùng propagator để inject/extract nhằm bảo đảm định dạng và cờ được xử lý đúng.

## 11. Bài thực hành: kiểm tra hai request đồng thời

Mục tiêu là chứng minh request A và request B không dùng chung context dù được xử lý trên cùng thread pool.

### Bước 1: Tạo hai request độc lập

Gửi hai request gần như đồng thời tới cùng endpoint, mỗi request có trace context riêng hoặc để server instrumentation tạo trace mới. Dùng hai giá trị correlation test riêng để nhận diện workload trong log kiểm thử; không dùng correlation ID làm TraceId.

### Bước 2: Kích hoạt xử lý bất đồng bộ

Trong mỗi request, submit một task qua executor. Dùng Context.taskWrapping() hoặc TaskDecorator đã cấu hình để truyền context. Task tạo span con và thêm một attribute kiểm thử có giá trị không nhạy cảm để nhận diện operation.

### Bước 3: Cố ý tạo lỗi trong một task

Cho task A ném exception sau khi span được kích hoạt. Đảm bảo code bắt exception ghi exception/status rồi đóng Scope và kết thúc span. Task B tiếp tục chạy trên pool và phải giữ TraceId của B.

### Bước 4: Xác minh trong Jaeger

Trong Jaeger UI, kiểm tra:

- Trace A chỉ chứa span của request A và task A.
- Trace B chỉ chứa span của request B và task B.
- Task A có status Error nếu xử lý thất bại.
- Không có span của B xuất hiện dưới trace A hoặc ngược lại.
- Sau khi hai task kết thúc, task độc lập tiếp theo không kế thừa context cũ.

Lặp lại nhiều lần với tải đồng thời cao hơn để tăng khả năng phát hiện lỗi do thread reuse. Một lần chạy thành công chưa đủ chứng minh mọi exception path và callback đều khôi phục context đúng.

## 12. Bài thực hành: message consumer nhận message từ nhiều trace

Tạo hai producer operation độc lập, mỗi producer gửi một message với context riêng. Consumer xử lý từng message trên thread pool dùng chung.

Kiểm tra:

1. Producer inject context vào header của từng message.
2. Consumer extract context từ header của chính message đang nhận.
3. Consumer tạo span kind CONSUMER dưới đúng parent.
4. Sau khi xử lý message thứ nhất, thread được tái sử dụng cho message thứ hai.
5. Trace của message thứ hai không kế thừa TraceId hoặc Baggage của message thứ nhất.

Mở Jaeger UI và tìm từng TraceId. Mỗi trace phải chứa producer span và consumer span tương ứng. Nếu consumer xử lý batch, xác minh batch span dùng links tới các message nguồn thay vì chọn parent tùy ý.

## 13. Nguyên tắc triển khai an toàn

- Dùng OpenTelemetry Context API để quản lý span hiện tại; không tự xây dựng cơ chế ThreadLocal thay thế.
- Đóng mọi Scope bằng try-with-resources hoặc finally.
- Truyền Context tại thời điểm submit async task, không đọc context bất kỳ từ worker thread.
- Dùng executor wrapper hoặc TaskDecorator cho thread pool không được instrumentation tự động hỗ trợ.
- Với reactive pipeline, dùng instrumentation tương thích và giữ ngữ cảnh trong reactive execution context.
- Với message broker, inject/extract context theo từng message; không dùng chung propagation header giữa các message.
- Với batch có nhiều upstream, cân nhắc Span Links.
- Kiểm tra trust boundary trước khi chấp nhận remote context và Baggage.
- Không dùng TraceId hoặc Baggage làm cơ chế xác thực hay phân quyền.
- Kiểm thử concurrency, exception, retry, timeout và task chạy sau khi request gốc kết thúc.

## 14. Checklist hoàn thành

- [ ] Hiểu sự khác biệt giữa OpenTelemetry Context, Span và Baggage.
- [ ] Đã xác định propagator được các service sử dụng.
- [ ] HTTP request có inject/extract W3C Trace Context đúng.
- [ ] Mọi Scope được đóng trên mọi đường thực thi.
- [ ] Executor truyền context tại thời điểm submit task.
- [ ] Spring @Async dùng đúng executor có context propagation.
- [ ] Reactive pipeline không phụ thuộc ThreadLocal tùy tiện.
- [ ] Producer và consumer truyền context theo từng message.
- [ ] Batch consumer dùng links khi có nhiều upstream context độc lập.
- [ ] Baggage chỉ chứa metadata được phép truyền.
- [ ] Trust boundary có chính sách với remote trace context.
- [ ] Hai request đồng thời không chia sẻ TraceId hoặc parent span.
- [ ] Exception path không để context rò sang task kế tiếp.
- [ ] Jaeger hiển thị quan hệ span đúng với request và message nguồn.

## Tài liệu tham khảo

- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Instrumentation ecosystem and context propagation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Context API](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java)
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)
- [Spring Framework — TaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/TaskDecorator.html)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
