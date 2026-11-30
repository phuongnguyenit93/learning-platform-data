# Custom spans và OpenTelemetry API với Datadog SDK

Automatic instrumentation thường cho biết request đi qua HTTP server, database, cache và các thư viện được hỗ trợ. Nhưng một bước nghiệp vụ như tính giá, chọn chính sách hoặc chuẩn bị giao dịch có thể chưa hiện thành một khối thời gian dễ hiểu. Custom span giúp đặt tên và đo đúng bước còn thiếu đó.

Trong Java/Spring Boot, có thể viết custom instrumentation bằng OpenTelemetry Tracing API và để Datadog Java SDK đang chạy thực hiện việc tạo, xử lý và gửi telemetry. Bài học này dùng mô hình JVM đã nạp `dd-java-agent.jar`, gửi APM qua Datadog Agent; không yêu cầu chuyển toàn bộ ứng dụng sang một pipeline OTLP mới.

## 1. Tạo span để trả lời một câu hỏi cụ thể

Trước khi thêm code, viết câu hỏi mà span cần trả lời. Ví dụ:

| Câu hỏi | Instrumentation phù hợp |
| --- | --- |
| Tính giá đơn hàng mất bao lâu? | Span bao quanh một lần tính giá |
| Request thuộc kênh web hay mobile? | Thuộc tính phân loại trên span phù hợp |
| Tại sao request gọi database chậm? | Xem span JDBC đã có, bổ sung nghiệp vụ nếu cần |
| Hàm tiện ích này có được gọi không? | Có thể chỉ cần log/metric hoặc công cụ profiling |
| Một tác vụ bất đồng bộ thuộc request nào? | Context propagation và lifecycle span đúng |

Không phải mọi phương thức đều cần span. Chọn ranh giới có ý nghĩa đối với điều tra, chẳng hạn `orders.price.calculate`, thay vì thêm một span cho từng phép cộng hoặc mỗi phần tử trong một vòng lặp lớn.

Một cây trace mong muốn:

```text
HTTP POST /orders                 ← auto instrumentation
└─ orders.price.calculate          ← custom span
   ├─ HTTP pricing-service         ← auto instrumentation nếu được hỗ trợ
   └─ JDBC query                   ← auto instrumentation nếu được hỗ trợ
```

Nếu cùng một lần gọi HTTP đã có span tự động, tạo thêm một span HTTP thủ công giống hệt sẽ làm cây trace khó đọc và tăng volume. Custom span trong ví dụ là ranh giới tính giá nghiệp vụ, không phải bản sao của integration HTTP.

## 2. Phân biệt API, SDK, Java agent và exporter

| Thành phần | Vai trò |
| --- | --- |
| OpenTelemetry Tracing API | Các interface để lấy tracer, tạo span, thêm thuộc tính và quản lý context |
| Datadog Java SDK | Implementation xử lý instrumentation và telemetry theo cấu hình Datadog |
| `dd-java-agent.jar` | Artifact được JVM nạp để bật SDK/instrumentation trong mô hình của bài |
| Datadog Agent | Nhận dữ liệu APM theo topology triển khai rồi chuyển tới Datadog |
| Exporter/transport | Đường truyền dữ liệu; được chọn bởi cấu hình runtime/pipeline |

Ứng dụng phụ thuộc API để code biên dịch, còn runtime cung cấp implementation. Datadog hướng dẫn dùng OpenTelemetry API cho custom instrumentation và chỉ phụ thuộc API, không thêm OpenTelemetry SDK độc lập vào cùng mô hình bridge này. [Hướng dẫn custom instrumentation phía server](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/server-side/).

Không tự tạo thêm `OpenTelemetrySdk`, `SdkTracerProvider` hoặc exporter trong code chỉ để làm ví dụ chạy khi Datadog agent đã là implementation mong muốn. Hai implementation hoặc hai agent cùng sở hữu instrumentation có thể tạo dữ liệu trùng, tách context hoặc gửi qua hai pipeline khác nhau.

Đây là lựa chọn kiến trúc của bài. Nếu hệ thống chủ động dùng OpenTelemetry SDK/Collector riêng, phải thiết kế pipeline đó theo hướng dẫn tương ứng, không ghép từng mảnh cấu hình từ hai mô hình.

## 3. Chuẩn bị dependency và bật hỗ trợ API

Ứng dụng cần dependency có tọa độ:

```text
io.opentelemetry:opentelemetry-api
```

Ví dụ Maven, với property `otel.api.version` đã được định nghĩa trong cấu hình build bằng phiên bản tương thích đã chọn:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
    <version>${otel.api.version}</version>
</dependency>
```

Nếu dự án đã quản lý phiên bản bằng BOM/dependency management phù hợp, dùng cơ chế đó nhất quán. Không thêm hai bản API hoặc chép agent JAR vào thư mục dependency của Spring Boot để thay cho cấu hình JVM.

Phiên bản API và tracer phải tương thích; chốt chúng trong quy trình build và triển khai. Tên package giống nhau không chứng minh mọi API mới đều được một tracer cũ hỗ trợ.

Trong mô hình custom tracing API này, bật bridge theo hướng dẫn Java của Datadog:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_OTEL_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

Có thể dùng JVM system property tương ứng `-Ddd.trace.otel.enabled=true` trước `-jar`. Kiểm tra lựa chọn phù hợp với phiên bản SDK đang chạy. Bật `DD_TRACE_OTEL_ENABLED` hỗ trợ OpenTelemetry Tracing API; riêng cờ này không tự chọn OTLP trace export. [Tài liệu cấu hình Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Địa chỉ loopback trong ví dụ chỉ đúng khi trace receiver có thể truy cập ở đó từ JVM. Trong container riêng, dùng endpoint của topology thực tế.

## 4. Năm khái niệm trong một custom span

| Khái niệm | Ý nghĩa thực hành |
| --- | --- |
| Tracer | Đối tượng API dùng tạo span cho một phạm vi instrumentation |
| Span | Khoảng thời gian của một thao tác |
| Parent context | Quan hệ nhân quả/span cha được dùng khi tạo span |
| Scope | Khoảng mà context của span trở thành current trong luồng thực thi hiện tại |
| End | Đánh dấu thao tác của span đã kết thúc |

Tên dùng trong `getTracer(...)` nhận diện phạm vi instrumentation, không phải cách đổi `DD_SERVICE`. Một service có thể có nhiều thư viện hoặc lớp instrumentation cùng tạo span.

Khi tạo span, context hiện tại được dùng làm parent nếu không chủ động ghi đè. Tạo span không tự làm span đó thành current. Cần quản lý scope để các thao tác bên trong có đúng quan hệ. [Tài liệu OpenTelemetry Java API](https://opentelemetry.io/docs/languages/java/api/).

Phân biệt hai thao tác đóng:

```text
Đóng scope → khôi phục current context trước đó
end span   → kết thúc khoảng thời gian của thao tác
```

Chỉ làm một trong hai sẽ chưa hoàn thành lifecycle. Một span không được end có thể không được báo cáo đúng; một scope không đóng có thể làm công việc tiếp theo trên thread dùng nhầm context.

## 5. Ví dụ hoàn chỉnh cho một thao tác đồng bộ

Lớp dưới đây bọc một phép tính giá đồng bộ. `Supplier<BigDecimal>` đại diện cho logic hiện có của ứng dụng; mọi exception thoát ra từ supplier được xem là thao tác tính giá thất bại theo hợp đồng ví dụ.

```java
package example.orders.observability;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.math.BigDecimal;
import java.util.function.Supplier;

public final class PricingTelemetry {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.orders.pricing");

    public BigDecimal calculate(
            String channel,
            int lineCount,
            Supplier<BigDecimal> operation) {

        Span span = TRACER.spanBuilder("orders.price.calculate")
                .setSpanKind(SpanKind.INTERNAL)
                .setAttribute("orders.channel", normalizeChannel(channel))
                .setAttribute("orders.line_count", (long) lineCount)
                .startSpan();

        try (Scope ignored = span.makeCurrent()) {
            BigDecimal result = operation.get();
            span.setAttribute("orders.result", "calculated");
            return result;
        } catch (RuntimeException failure) {
            span.setAttribute("orders.result", "failed");
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR, "pricing operation failed");
            throw failure;
        } finally {
            span.end();
        }
    }

    private static String normalizeChannel(String channel) {
        if ("web".equals(channel) || "mobile".equals(channel)) {
            return channel;
        }
        return "other";
    }
}
```

Cách sử dụng từ một service đang nằm trong request:

```java
BigDecimal total = pricingTelemetry.calculate(
        "web",
        3,
        () -> pricingEngine.calculateCurrentOrder());
```

Ở đoạn sử dụng, `pricingTelemetry` và `pricingEngine` là các đối tượng đã được ứng dụng tạo hoặc inject. Logic tính giá hiện có nằm trong supplier; lớp telemetry không thay cách tính giá hoặc nuốt exception.

`SpanKind.INTERNAL` phù hợp với bước nghiệp vụ nội bộ trong ví dụ. Không đặt `CLIENT` chỉ vì bên trong có HTTP call; span HTTP client riêng đã có thể được integration tạo và có mục đích khác.

## 6. Đọc lifecycle trong ví dụ

Trình tự của một lần gọi thành công:

```text
Request span đang current
    ↓ startSpan
Tạo orders.price.calculate với parent từ request context
    ↓ makeCurrent
Đặt custom span thành current trong scope
    ↓ operation.get()
Chạy nghiệp vụ, các instrumentation con dùng context phù hợp
    ↓ đóng scope
Khôi phục context trước đó
    ↓ finally / end
Kết thúc custom span
```

Nếu supplier ném exception, try-with-resources vẫn đóng scope. Catch ghi thông tin lên biến `span` đã tạo, sau đó ném lại lỗi. `finally` kết thúc span cho cả nhánh thành công và thất bại.

Không gọi `Span.current().end()` để kết thúc một span mà đoạn code không sở hữu. Span current có thể là span HTTP do auto instrumentation quản lý. Chỉ chủ sở hữu lifecycle của span mới nên quyết định end nó.

Nếu phương thức được gọi ngoài một request hoặc tác vụ có context, custom span có thể trở thành root. Đây không tự là lỗi: cần so với thiết kế. Nếu mong nó là child nhưng lại thành root, kiểm tra việc truyền context thay vì sửa trace ID bằng tay.

Theo Tracing API, kết thúc span và gỡ context đang active là hai việc riêng; end một parent cũng không tự end các child còn chạy. [Đặc tả OpenTelemetry Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/).

## 7. Gắn thuộc tính lên span hiện tại khi không cần thêm thời gian đo

Nếu chỉ cần phân loại một bước đã có span phù hợp, có thể bổ sung thuộc tính mà không tạo custom span mới:

```java
import io.opentelemetry.api.trace.Span;

Span current = Span.current();
current.setAttribute("orders.flow", "checkout");
current.setAttribute("orders.priority", "normal");
```

Đoạn này phải chạy ở vị trí có current span đúng với ý định. Nếu nó chạy trong một JDBC span hoặc một custom span con, thuộc tính sẽ được gắn lên span hiện tại đó, không tự được sao chép lên HTTP entry span.

Trước khi đặt thuộc tính, xác định nơi cần tìm kiếm:

| Câu hỏi | Vị trí thuộc tính nên được cân nhắc |
| --- | --- |
| Tìm request theo luồng nghiệp vụ | Entry span hoặc span mà query request thực sự nhắm tới |
| Phân tích bước tính giá | Custom pricing span |
| Xác định kết quả gọi provider | Span thao tác provider phù hợp |

Không giữ một biến `Span` của request trong singleton rồi dùng lại cho request sau. Span mô tả một lần thao tác; tracer hoặc đối tượng instrumentation có thể dùng chung, còn current context cần được lấy trong đúng luồng thực thi.

## 8. Đặt tên, thuộc tính và dữ liệu lỗi có kiểm soát

Tên span nên ổn định:

```text
Nên dùng:
  orders.price.calculate
  orders.policy.evaluate
  orders.reservation.prepare

Tránh đưa giá trị biến động vào tên:
  orders.price.calculate.order-984321
  evaluate.customer-alice@example.test
```

Dùng thuộc tính có kiểu rõ ràng và số lượng giá trị phù hợp để mô tả khác biệt. Ví dụ `orders.channel` có `web`, `mobile`, `other`; `orders.line_count` là số; `orders.result` là một tập kết quả đã định nghĩa.

Không serialize toàn bộ order, request body hay đối tượng customer vào span. Chúng có thể chứa thông tin nhạy cảm, tăng kích thước dữ liệu và khó dùng trong truy vấn. Một mã nhóm hoặc phân loại có kiểm soát thường đủ cho mục đích điều tra.

Các key trong bài là namespace nghiệp vụ minh họa, không phải thuộc tính mà Datadog tự sinh cho mọi ứng dụng. Với HTTP, database hoặc messaging chuẩn, xem semantic conventions và integration hiện có trước khi tự định nghĩa một bộ key song song.

## 9. Phân biệt exception, error status và kết quả nghiệp vụ

`recordException(...)` ghi thông tin exception; việc đánh dấu span lỗi là một quyết định riêng. Khi thao tác thất bại, ví dụ dùng thêm `setStatus(StatusCode.ERROR, ...)`. Không coi chỉ ghi exception là đã hoàn thành mọi yêu cầu phân loại lỗi. [Hướng dẫn ghi exception của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/trace/exceptions/).

Ba tình huống cần được phân biệt:

| Tình huống | Cách mô tả phù hợp với hợp đồng thao tác |
| --- | --- |
| Pricing service timeout làm không tính được giá | Pricing span thất bại, ghi exception và error status |
| Khách hàng không đủ điều kiện hưởng khuyến mãi | Kết quả nghiệp vụ có thể là `not_eligible`, không mặc định là lỗi kỹ thuật |
| Lần gọi đầu lỗi nhưng retry hoàn thành bước tính giá | Span lần gọi có thể lỗi; span tổng thể phản ánh kết quả cuối theo thiết kế |

Nếu nghiệp vụ dùng exception cho một từ chối dự kiến, không áp dụng catch mọi `RuntimeException` của ví dụ một cách máy móc. Tách loại lỗi hoặc đổi kết quả miền nghiệp vụ để phân loại đúng.

Dùng status description ngắn và ổn định. Message/stack của exception có thể chứa dữ liệu từ đầu vào hoặc hệ thống ngoài; rà soát cách ứng dụng tạo exception trước khi ghi nó vào telemetry. Không đưa payload thật vào mô tả lỗi.

Không đặt `OK` cuối cùng một cách vô điều kiện để “đánh dấu hoàn tất”, vì nó có thể làm sai ý nghĩa lỗi đã được ghi trước đó. Thành công thông thường có thể giữ trạng thái mặc định theo API và quy ước instrumentation đang áp dụng.

## 10. Context khi chuyển sang executor

Current context trong luồng gọi không có nghĩa mọi thread tự nhìn thấy cùng context. Với executor, `CompletableFuture`, `@Async` hoặc reactive pipeline, kiểm tra support tự động của SDK và đường chạy thực tế trước khi bổ sung code thủ công.

Khi cần truyền context tường minh, nguyên tắc là capture context tại nơi gửi việc, rồi activate và đóng scope ở thread thực hiện việc. Ví dụ đồng bộ tính giá được gọi trong một tác vụ async:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<BigDecimal> calculateAsync(
        Executor executor,
        PricingTelemetry telemetry,
        java.util.function.Supplier<BigDecimal> calculation) {

    Context captured = Context.current();

    return CompletableFuture.supplyAsync(() -> {
        try (Scope ignored = captured.makeCurrent()) {
            return telemetry.calculate("web", 3, calculation);
        }
    }, executor);
}
```

Đây là phương thức minh họa đặt trong một lớp ứng dụng có thể tham chiếu `PricingTelemetry`; executor và supplier do caller cung cấp. Custom span được tạo khi worker thực sự chạy. Vì vậy, thời lượng span này đo công việc trong worker, không bao gồm thời gian tác vụ nằm chờ trong queue trước đó.

Không mở scope ở thread gửi việc rồi đóng scope đó ở worker. Mỗi scope phải được đóng tại đúng luồng/ngữ cảnh mà nó đã activate. Không lưu một context request để dùng cho công việc của nhiều request không liên quan.

Nếu SDK đã truyền context đúng cho executor đang dùng, không cần thêm một lớp quản lý context chỉ để có cùng kết quả. Dùng ca kiểm tra parent/child thực tế để quyết định.

## 11. Đo async và reactive theo thời điểm hoàn tất thật

Đoạn code sau có ý nghĩa khác với đo toàn bộ tác vụ:

```text
start span
try:
    return startAsyncWork()
finally:
    end span
```

Nếu `startAsyncWork()` trả về future trước khi công việc kết thúc, span chỉ đo việc khởi động/lập lịch. Nó không tự kéo dài đến lúc future hoàn thành.

Trước khi tạo async span, quyết định muốn đo:

| Mục tiêu | Mốc thời gian cần thể hiện |
| --- | --- |
| Thời gian gửi/lập lịch | Bắt đầu submit đến khi submit xong |
| Thời gian chờ hàng đợi | Chấp nhận tác vụ đến khi worker bắt đầu |
| Thời gian xử lý | Worker bắt đầu đến khi xử lý xong |
| Toàn bộ tác vụ | Bắt đầu hợp đồng async đến hoàn tất/thất bại/hủy |

Nếu muốn đo toàn bộ tác vụ, lifecycle phải gắn với completion, bao gồm exception và cancellation, đồng thời tránh end hai lần theo các callback cạnh tranh. Scope của từng đoạn chạy vẫn phải đóng đúng, không giữ mở trên một thread trong suốt thời gian chờ async.

Với Reactor, một phương thức trả về `Mono` hoặc `Flux` chưa đồng nghĩa pipeline đã được subscribe và xử lý xong. Ví dụ scope đồng bộ trong bài không phải công thức đo toàn bộ reactive pipeline. Dùng integration và cơ chế context/lifecycle phù hợp với Reactor cùng SDK đang chạy, rồi kiểm tra subscription và completion bằng dữ liệu thực tế.

## 12. Datadog @Trace là một lựa chọn khác cho ranh giới phương thức

Với một phương thức đồng bộ đơn giản, Datadog cung cấp `@Trace` qua dependency `com.datadoghq:dd-trace-api`. Khi JVM có `dd-java-agent.jar` phù hợp, annotation có thể tạo span cho phương thức. [Ví dụ custom instrumentation bằng annotation](https://docs.datadoghq.com/tracing/guide/tutorial-enable-java-container-agent-host/).

Ví dụ phần khai báo:

```java
import datadog.trace.api.Trace;

@Trace(
    operationName = "orders.policy.evaluate",
    resourceName = "OrderPolicy.evaluate")
public PolicyResult evaluate(OrderInput input) {
    return evaluateRules(input);
}
```

`PolicyResult`, `OrderInput` và `evaluateRules` là kiểu và logic nghiệp vụ hiện có trong ví dụ. Để biên dịch, dùng phiên bản `dd-trace-api` tương thích với tracer trong cấu hình dependency của ứng dụng.

Chọn một cách tạo span cho cùng một ranh giới. Nếu đã bọc `evaluate` bằng OpenTelemetry span rồi thêm `@Trace` cho chính phương thức đó, có thể tạo hai span trùng ý nghĩa. OpenTelemetry API phù hợp khi cần điều khiển một khối code, thuộc tính và lifecycle rõ; annotation thuận tiện khi muốn đo ranh giới phương thức được SDK hỗ trợ.

Không dùng tùy chọn tách parent hoặc tạo root mới chỉ để custom span dễ thấy hơn. Quan hệ với request gọi nó là dữ liệu quan trọng cho điều tra.

## 13. Kiểm chứng custom span đã nối đúng vào trace

Một ca xác minh nên bắt đầu bằng request có định danh thử không nhạy cảm và thời điểm rõ ràng. Trình tự:

1. Xác nhận JVM thực sự nạp Datadog Java agent và cấu hình hỗ trợ OpenTelemetry API đã có hiệu lực.
2. Gọi endpoint đi qua đúng nhánh nghiệp vụ có custom span.
3. Tìm request trong APM theo service, môi trường và thời gian.
4. Mở trace, kiểm tra custom span là child ở vị trí dự kiến.
5. Kiểm tra thời lượng có bao đúng công việc muốn đo không.
6. Kiểm tra thuộc tính có nằm trên đúng span và đúng kiểu không.
7. Chạy ca thất bại, kiểm tra status/exception và kết quả ứng dụng vẫn đúng.
8. Chạy lại bằng nhánh executor/reactive nếu có để kiểm tra context propagation.

Không chỉ kiểm tra số lượng span. Một custom span tồn tại nhưng đứng thành root ngoài ý định, có thời lượng gần 0 do end sớm hoặc chứa thuộc tính trên sai đối tượng vẫn chưa đáp ứng mục tiêu.

Các trường hợp cần đưa vào bộ ca:

| Ca | Điều mong đợi |
| --- | --- |
| Đồng bộ thành công | Child span dưới request, có kết quả và thời lượng phù hợp |
| Đồng bộ thất bại | Span kết thúc, lỗi được phân loại, exception vẫn truyền theo hợp đồng |
| Từ chối nghiệp vụ dự kiến | Kết quả được mô tả đúng, không biến mọi từ chối thành lỗi kỹ thuật |
| Worker async | Context đúng, scope không rò sang tác vụ tiếp theo |
| Hai request chạy liên tiếp trên cùng thread pool | Không dùng nhầm parent của request trước |
| Không có parent theo thiết kế | Root span mới là hành vi có chủ đích |
| SDK/bridge không hoạt động trong môi trường thử | Nhận diện thiếu telemetry, không giả định API tự gửi dữ liệu |

## 14. Span context hợp lệ chưa bằng span đã được giữ

Ba câu hỏi khác nhau:

```text
Có span context hợp lệ không?
Span có đang ghi nhận dữ liệu không?
Dữ liệu cuối cùng có được ingest và index để tìm lịch sử không?
```

Có context giúp duy trì quan hệ trace. Nó không bảo đảm span được chọn giữ ở mọi tầng. `isRecording()` cũng không phải xác nhận end to end rằng span đã tới Datadog hoặc đã được retention index.

Nếu custom span không xuất hiện, phân loại vấn đề theo tầng:

| Tầng | Điều cần kiểm tra |
| --- | --- |
| Code | Nhánh có chạy không, span có start/end không |
| Runtime | Agent và bridge có hoạt động, API version có phù hợp không |
| Context | Parent hiện tại có đúng, scope có bị rò không |
| Transport/ingestion | Tracer kết nối Agent và dữ liệu có được ingest không |
| Retention/search | Span có được index trong nguồn và cửa sổ đang tìm không |

Một span có thể thấy trong ngữ cảnh trace nhưng chưa tự trở thành đối tượng searchable riêng trong mọi dataset. Nếu muốn tìm theo `orders.channel` hoặc `orders.result`, kiểm tra query vào span mang thuộc tính đó và chính sách retention tương ứng.

Không thay sampling thành giữ mọi thứ chỉ để che lỗi instrumentation. Trước hết chứng minh span được tạo đúng, sau đó chọn mức giữ phục vụ mục tiêu vận hành và chi phí.

## 15. Theo dõi volume và công sức vận hành sau khi thêm custom spans

Một span nghiệp vụ ở mỗi request có thể tăng lượng dữ liệu đáng kể khi traffic lớn. Span nằm trong vòng lặp sẽ tăng theo cả traffic lẫn số phần tử.

Ví dụ:

```text
100 request/giây
1 span tính giá/request
→ khoảng 100 custom span/giây trước các quyết định sampling

100 request/giây
200 span xử lý từng dòng hàng/request
→ khoảng 20.000 custom span/giây trước các quyết định sampling
```

Con số là mô hình số lượng, chưa phải lượng ingest, index hoặc công thức hóa đơn. Kích thước thuộc tính, sampling và retention còn quyết định mức sử dụng thực tế.

Sau triển khai, đo:

- Span và bytes ingest trên mỗi request trong nhóm traffic tương đương.
- Span indexed theo phạm vi muốn giữ.
- Độ trễ và tài nguyên ứng dụng sau giai đoạn warmup phù hợp.
- Tỷ lệ ca điều tra có thêm bằng chứng hữu ích nhờ custom span.

Nếu một span không giúp đặt giả thuyết, phân biệt kết quả hoặc xác định một đoạn thời gian có ý nghĩa, xem lại ranh giới đó. Một trace dễ giải thích thường hữu ích hơn một trace chỉ có rất nhiều ô nhỏ.

## 16. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân nên xem xét | Cách kiểm tra |
| --- | --- | --- |
| Code biên dịch nhưng không có custom span | Chỉ có API, runtime bridge/agent chưa hoạt động | Cấu hình startup và SDK thực tế |
| Auto spans có nhưng OTel custom spans không có | Hỗ trợ API chưa bật hoặc version không phù hợp | Cấu hình OTel API và dependency |
| Custom span đứng riêng thành root | Mất parent context hoặc chủ động bỏ parent | Context tại thời điểm startSpan |
| HTTP/JDBC span không nằm dưới custom span như dự kiến | Custom span chưa được makeCurrent | Scope của khối nghiệp vụ |
| Các request nối nhầm nhau | Scope/context bị giữ ngoài lifecycle | Request liên tiếp trên cùng thread pool |
| Span async quá ngắn | End khi trả future thay vì lúc thao tác hoàn tất | Mốc start/end và callback completion |
| Exception có nhưng không được phân loại lỗi như mong đợi | Chỉ ghi exception, chưa đặt status đúng hợp đồng | Nhánh error và quy ước API |
| Hai span cùng đo một hàm | Annotation cùng với span thủ công hoặc instrumentation trùng | Danh sách cơ chế tạo span |
| Tên span thay đổi theo request | Đưa ID/đầu vào động vào tên | Quy tắc đặt tên ổn định |
| Tìm theo thuộc tính không thấy dù mở trace thấy nó | Sai span mục tiêu hoặc retention dataset | Thuộc tính, span ID và nguồn truy vấn |

## 17. Bài thực hành

Trong một Spring Boot service thử nghiệm đã có HTTP tracing:

1. Chọn một bước nghiệp vụ đồng bộ chưa có ranh giới rõ trong trace.
2. Viết câu hỏi điều tra mà custom span sẽ trả lời.
3. Thêm OpenTelemetry API tương thích và bật hỗ trợ API qua Datadog Java SDK.
4. Tạo span có tên ổn định, hai thuộc tính phân loại và lifecycle được đóng đầy đủ.
5. Chạy ca thành công, thất bại kỹ thuật và từ chối nghiệp vụ dự kiến.
6. Đối chiếu parent/child, status, exception và thời lượng thực tế.
7. Chuyển một lần gọi sang executor, xác minh context không bị mất hoặc rò sang request khác.
8. Thử query trực tiếp thuộc tính trên custom span trong nguồn dữ liệu phù hợp.
9. Đo lượng dữ liệu tăng trên mỗi request và giải thích vì sao ranh giới span đó có ích.

Kết quả cần chứng minh được cả tính đúng của nghiệp vụ lẫn tính đúng của telemetry: custom span đo thao tác nào, thuộc request nào, kết thúc ở đâu và cung cấp thêm bằng chứng gì cho người vận hành.