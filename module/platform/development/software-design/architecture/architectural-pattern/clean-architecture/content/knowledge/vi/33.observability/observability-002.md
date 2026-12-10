# Đặt logging, metric và tracing tại adapter hoặc decorator thích hợp

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt vai trò của log, metric và distributed trace.
- Chọn ranh giới instrumentation phù hợp mà không kéo framework quan sát vào domain.
- Dùng decorator để đo một output port mà không sửa use case.
- Thiết kế metric label có cardinality giới hạn và log không lộ dữ liệu nhạy cảm.
- Kiểm thử instrumentation bằng registry và dependency giả.

## 1. Ba tín hiệu trả lời ba câu hỏi khác nhau

| Tín hiệu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Log** | Điều gì đã xảy ra tại một thời điểm? | Provider trả 503 khi đọc đơn hàng |
| **Metric** | Hiện tượng xảy ra bao nhiêu lần, kéo dài bao lâu? | Tỷ lệ lỗi 2%, p95 latency 180 ms |
| **Trace** | Một request đi qua những thành phần nào và chậm ở đâu? | HTTP → use case → repository → dịch vụ ngoài |

Không ghi cùng một thông tin chi tiết vào cả ba nơi. Metric dùng để quan sát xu hướng và cảnh báo; trace dùng để lần theo một request; log giữ sự kiện có ngữ cảnh để điều tra.

## 2. Đặt instrumentation ở đúng ranh giới

Trong Clean Architecture, domain và use case không cần import SLF4J, Micrometer, OpenTelemetry hoặc API của vendor quan sát.

| Vị trí | Nên quan sát |
| --- | --- |
| HTTP/message inbound adapter | Request count, status/outcome, latency, authentication failure, trace đầu vào |
| Output adapter (database, HTTP client, broker) | Dependency latency, timeout, retry, status lỗi |
| Decorator quanh input/output port | Thời gian của một use case/operation và outcome có ý nghĩa |
| Domain entity/value object | Invariant và quyết định nghiệp vụ; không gọi logger/metrics SDK |
| Composition root | Cấu hình exporter, registry, sampling, decorator và context propagation |

Ví dụ: `GetOrder` phụ thuộc `OrderReader`. Một decorator ở adapter bao quanh `OrderReader` để đo thời gian và lỗi đọc dữ liệu. Use case vẫn chỉ biết hợp đồng nghiệp vụ.

~~~java
// application/OrderReader.java
package example.application;

import java.util.Optional;

public interface OrderReader {
    Optional<OrderView> findById(String orderId);
}

// application/OrderView.java
package example.application;

public record OrderView(String id, String status) {}
~~~

## 3. Decorator đo latency, outcome và lỗi

Ví dụ dưới đây dùng Micrometer, SLF4J 2 và OpenTelemetry API. Tên metric và label được cố định; không đưa `orderId` vào metric label. Nếu cần ghi ID trong log, chỉ làm khi chính sách dữ liệu cho phép.

~~~java
// adapter/observability/ObservedOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.application.OrderView;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import java.util.Optional;

public final class ObservedOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final MeterRegistry metrics;
    private final Tracer tracer;
    private final Logger log;

    public ObservedOrderReader(
        OrderReader delegate, MeterRegistry metrics,
        Tracer tracer, Logger log
    ) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.metrics = java.util.Objects.requireNonNull(metrics);
        this.tracer = java.util.Objects.requireNonNull(tracer);
        this.log = java.util.Objects.requireNonNull(log);
    }

    @Override
    public Optional<OrderView> findById(String orderId) {
        Timer.Sample timer = Timer.start(metrics);
        Span span = tracer.spanBuilder("order.read")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        span.setAttribute("app.operation", "order.read");
        try (Scope ignored = span.makeCurrent()) {
            Optional<OrderView> result = delegate.findById(orderId);
            String outcome = result.isPresent() ? "found" : "missing";
            span.setAttribute("app.outcome", outcome);
            metrics.counter("app.order.reads", "outcome", outcome)
                .increment();
            log.atInfo()
                .addKeyValue("operation", "order.read")
                .addKeyValue("outcome", outcome)
                .log("Order lookup completed");
            return result;
        } catch (RuntimeException ex) {
            span.setAttribute("app.outcome", "error");
            span.setStatus(StatusCode.ERROR);
            span.recordException(ex);
            metrics.counter(
                "app.order.read.errors",
                "category", errorCategory(ex)
            ).increment();
            log.atError()
                .addKeyValue("operation", "order.read")
                .addKeyValue("outcome", "error")
                .setCause(ex)
                .log("Order lookup failed");
            throw ex;
        } finally {
            timer.stop(metrics.timer(
                "app.order.read.duration", "operation", "find_by_id"
            ));
            span.end();
        }
    }

    private static String errorCategory(RuntimeException ex) {
        // Ánh xạ vào tập hữu hạn, không dùng message/ID tùy ý làm label.
        if (ex.getCause() instanceof java.net.SocketTimeoutException) return "timeout";
        if (ex instanceof IllegalArgumentException) return "invalid_input";
        return "other";
    }
}
~~~

Decorator không đổi kết quả hoặc nuốt exception của delegate. Nó chỉ thêm quan sát rồi trả kết quả/lan truyền lỗi như hợp đồng ban đầu. Với một HTTP inbound adapter đã được auto-instrument, không tạo thêm span trùng lặp cho cùng một request; chỉ tạo child span ở operation/dependency có giá trị chẩn đoán riêng.

Composition root quyết định có bọc adapter hay không:

~~~java
OrderReader reader = new ObservedOrderReader(
    sqlOrderReader, meterRegistry, openTelemetry.getTracer("orders"),
    LoggerFactory.getLogger("OrderReader")
);
GetOrder getOrder = new GetOrder(reader);
~~~

Khi cần tắt instrumentation trong test hoặc môi trường local, có thể truyền reader trực tiếp. Domain và use case không cần biết decorator tồn tại.

## 4. Metric label phải có cardinality giới hạn

Metric thường tạo một time series cho mỗi tổ hợp label. Các giá trị tùy ý làm số series tăng không giới hạn, gây tốn bộ nhớ và chi phí lưu trữ.

**Nên dùng label có tập giá trị nhỏ:**

- `operation`: `find_by_id`, `create`, `cancel`;
- `outcome`: `success`, `missing`, `rejected`, `error`;
- `dependency`: `orders_db`, `rate_provider`;
- `error_category`: `timeout`, `unavailable`, `invalid_response`.

**Không dùng làm metric label:**

- order/customer/user ID;
- email, IP, URL đầy đủ hoặc query string;
- exception message;
- raw SQL, trace ID hoặc request ID.

Các giá trị này có thể gần như duy nhất trên mỗi request. Nếu cần tra cứu một giao dịch, dùng trace/log correlation hoặc công cụ truy vấn log có kiểm soát.

Metric hữu ích cho decorator:

| Metric | Loại | Mục đích |
| --- | --- | --- |
| `app.order.reads` | Counter | Số lần đọc theo outcome |
| `app.order.read.errors` | Counter | Số lỗi theo nhóm nguyên nhân |
| `app.order.read.duration` | Timer/Histogram | Phân bố latency, p95/p99 |
| `app.order.read.in_flight` | Gauge | Số thao tác đang chạy, nếu thực sự cần |

Không tạo gauge bằng cách tăng/giảm thủ công nếu có thể dùng instrumentation/concurrency primitive an toàn. Chọn bucket/histogram và retention theo nhu cầu cảnh báo, không bật mọi metric mặc định.

## 5. Log có cấu trúc và bảo vệ dữ liệu

Log nên ghi sự kiện có nghĩa, outcome, operation và correlation context. Ví dụ:

~~~json
{
  "level": "WARN",
  "event": "dependency_call_failed",
  "operation": "order.read",
  "dependency": "orders_db",
  "error_category": "timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là cấu trúc minh họa; trace ID nên được thêm từ tracing/log correlation integration thay vì tự sinh một ID khác. Không ghi access token, mật khẩu, payment data, session cookie hoặc toàn bộ request/response body. ID tài nguyên chỉ ghi khi có lý do điều tra và chính sách dữ liệu cho phép; tránh log dữ liệu cá nhân trực tiếp.

Không log một lỗi ở mọi tầng. Adapter ghi đủ ngữ cảnh kỹ thuật một lần; tầng trên có thể chuyển lỗi thành response hoặc business outcome mà không log lại cùng stack trace. Log exception nội bộ có kiểm soát, nhưng thông điệp gửi người dùng chỉ nên chứa mã/lời giải thích an toàn.

## 6. Tracing và truyền context qua nhiều adapter

Một trace gồm nhiều span. Inbound HTTP instrumentation tạo span gốc; decorator có thể tạo span cho use case; HTTP/database client instrumentation tạo span dependency. Span nên có tên ổn định và attribute có cardinality thấp.

Với message hoặc background job:

1. Producer inject trace context vào message header theo chuẩn W3C Trace Context.
2. Consumer extract context trước khi xử lý.
3. Consumer tạo span xử lý message và liên kết với context nhận được.
4. Khi chuyển sang queue/job mới hoặc xử lý lâu sau, cân nhắc span link thay vì giữ một span cha mở quá lâu.

Không dựa vào `ThreadLocal` tự quản để truyền context qua executor/reactive pipeline. Dùng context propagation của OpenTelemetry hoặc integration tương ứng. Nếu trace sampling loại bỏ một trace, log và metric vẫn cần đủ để quan sát lỗi tổng thể.

## 7. Kiểm thử decorator mà không cần exporter thật

Dùng `SimpleMeterRegistry` và fake reader để kiểm tra counter/timer. Tracer có thể dùng `OpenTelemetry.noop()` cho unit test metric; test span attributes/exception recording riêng với in-memory span exporter ở integration test.

~~~java
import example.application.*;
import example.adapter.observability.ObservedOrderReader;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.opentelemetry.api.OpenTelemetry;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

class ObservedOrderReaderTest {
    @Test
    void recordsFoundOutcomeAndDuration() {
        OrderReader fake = id ->
            Optional.of(new OrderView(id, "PLACED"));
        var registry = new SimpleMeterRegistry();
        var reader = new ObservedOrderReader(
            fake, registry, OpenTelemetry.noop().getTracer("test"),
            LoggerFactory.getLogger("test")
        );

        var result = reader.findById("order-1");

        assertTrue(result.isPresent());
        assertEquals(1, registry.counter(
            "app.order.reads", "outcome", "found"
        ).count());
        assertEquals(1, registry.get("app.order.read.duration")
            .tag("operation", "find_by_id").timer().count());
    }

    @Test
    void recordsErrorAndRethrowsOriginalFailure() {
        var failure = new IllegalStateException("database unavailable");
        OrderReader fake = id -> { throw failure; };
        var registry = new SimpleMeterRegistry();
        var reader = new ObservedOrderReader(
            fake, registry, OpenTelemetry.noop().getTracer("test"),
            LoggerFactory.getLogger("test")
        );

        var thrown = assertThrows(
            IllegalStateException.class,
            () -> reader.findById("order-1")
        );

        assertSame(failure, thrown);
        assertEquals(1, registry.counter(
            "app.order.read.errors", "category", "other"
        ).count());
        assertEquals(1, registry.get("app.order.read.duration")
            .tag("operation", "find_by_id").timer().count());
    }
}
~~~

Test chứng minh decorator ghi metric cả khi thành công lẫn khi exception, và không đổi exception gốc. Nếu test log, dùng appender in-memory để kiểm tra field bắt buộc và xác nhận token/body nhạy cảm không xuất hiện. Nếu test tracing, dùng `InMemorySpanExporter` để xác minh span kết thúc, status ERROR và exception event.

## 8. Ma trận kiểm thử theo ranh giới

| Phạm vi | Kiểm tra |
| --- | --- |
| Decorator unit | Counter/timer, outcome, exception được lan truyền |
| Log test | Structured fields, correlation ID, redaction |
| Trace test | Parent/child hoặc link, status, context propagation |
| HTTP adapter integration | Request span, dependency span, status và latency |
| Message consumer integration | Extract context, span xử lý message, retry/dead-letter |
| Production smoke | Exporter endpoint, sampling, dashboard và alert hoạt động |

## 9. Checklist review

- [ ] Domain/entity không import logging, metrics hoặc tracing SDK.
- [ ] Instrumentation nằm ở inbound/outbound adapter hoặc decorator có ý nghĩa.
- [ ] Không tạo span trùng với auto-instrumentation.
- [ ] Metric label có cardinality giới hạn, không chứa ID tùy ý.
- [ ] Log có cấu trúc, không chứa secret/PII không cần thiết.
- [ ] Trace context được truyền qua HTTP/message/async boundary.
- [ ] Lỗi được log một lần ở tầng có đủ ngữ cảnh.
- [ ] Test dùng registry/exporter in-memory; không phụ thuộc backend quan sát thật.

## Ghi nhớ

**Log giải thích sự kiện, metric cho thấy xu hướng, trace chỉ ra đường đi của một request.** Đặt chúng tại adapter hoặc decorator nơi có thể quan sát ranh giới kỹ thuật mà không kéo SDK vào domain/use case. Giữ metric label có cardinality thấp, log an toàn và trace context xuyên suốt các adapter.

Instrumentation phải bổ sung khả năng chẩn đoán mà không đổi hành vi nghiệp vụ. Kiểm thử decorator bằng fake và registry in-memory; kiểm thử propagation/exporter ở integration hoặc smoke test.
