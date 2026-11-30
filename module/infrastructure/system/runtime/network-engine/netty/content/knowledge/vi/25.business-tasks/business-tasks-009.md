# Truyền ngữ cảnh người dùng, log và truy vết

## 1. Bối cảnh: vì sao ngữ cảnh dễ bị mất trong Netty?

Trong chương **Tác vụ nghiệp vụ** của module RUNTIME_NETWORK_ENGINE_NETTY, một server thường nhận request trên Channel, chạy chuỗi handler trong pipeline, chuyển phần I/O chặn hoặc tính toán dài sang bộ thực thi riêng, rồi gửi kết quả về client. Netty giúp tổ chức I/O bất đồng bộ bằng EventLoop; đổi lại, **một request có thể đi qua nhiều callback và nhiều luồng** trước khi hoàn tất.

Ở mỗi bước, hệ thống vẫn phải biết:

- Request này thuộc **người dùng hoặc service principal nào**, tenant nào, với quyền truy cập nào đã được xác thực?
- Log này thuộc **request nào** để ghép các sự kiện của cùng một thao tác?
- Công việc trên Netty, executor và dịch vụ phía sau thuộc **trace/span nào** để tìm nguyên nhân chậm hoặc lỗi?

Nếu chỉ dựa vào ThreadLocal như MDC của SLF4J, dữ liệu có thể biến mất khi callback chạy trên một luồng khác. Ngược lại, nếu quên dọn MDC trên luồng dùng chung, log của người dùng A có thể bị gán nhầm sang người dùng B. Đây vừa là lỗi quan sát hệ thống, vừa có thể gây rò rỉ thông tin trong log.

Mục tiêu của bài học: **xây một request context rõ ràng, truyền nó qua ranh giới bất đồng bộ, thiết lập và dọn logging context đúng phạm vi, đồng thời nối trace giữa các thành phần**. Các ví dụ dùng Java, Netty, SLF4J MDC và minh họa các điểm tích hợp OpenTelemetry.

## 2. Phân biệt các loại ngữ cảnh

| Thành phần | Mục đích | Phạm vi và lưu ý |
| --- | --- | --- |
| **Principal / actorId** | Nhận diện người dùng hoặc dịch vụ đã xác thực | Lấy từ bước authentication tin cậy; không xem header user-id do client gửi là bằng chứng danh tính |
| **tenantId** | Ràng buộc dữ liệu và phân quyền theo tenant | Kiểm tra tenant được phép truy cập; không coi tenant trong request là đáng tin chỉ vì đã parse được |
| **requestId / correlationId** | Ghép các log và response của một request nghiệp vụ | Duy nhất trong phạm vi đủ rộng; kiểm soát kích thước/ký tự nếu chấp nhận giá trị client gửi |
| **traceId** | Ghép tất cả span của một giao dịch phân tán | Một trace có thể chứa nhiều request downstream; lấy từ trace context hợp lệ, không dùng làm dữ liệu phân quyền |
| **spanId** | Định danh một bước công việc trong trace | Thay đổi khi tạo span con; không đồng nghĩa với requestId |
| **MDC** | Gắn các trường như requestId, traceId vào từng bản ghi log | Thường gắn với **thread**; phải thiết lập/khôi phục khi đổi thread |
| **OpenTelemetry Context** | Mang span hiện tại và baggage theo luồng thực thi logic | Có phạm vi thread khi makeCurrent(); cần capture và re-scope ở mỗi ranh giới async |
| **Netty Channel Attribute** | Lưu trạng thái của một kết nối | Hợp cho connectionId, thông tin session của một connection; không tự động đúng cho mỗi request, nhất là HTTP/2 multiplexing |

**Quy tắc quan trọng:** ngữ cảnh xác thực, ngữ cảnh log và ngữ cảnh truy vết có liên hệ, nhưng không thay thế nhau. traceId là công cụ điều tra; principal/tenant là dữ liệu bảo mật đã được kiểm chứng; requestId là khóa tương quan nghiệp vụ.

## 3. Chọn đúng phạm vi: connection, request, thread

Trong Netty, Channel có thể nhận nhiều request liên tiếp, và EventLoop có thể phục vụ rất nhiều Channel. Với HTTP/2, nhiều stream/request còn có thể chạy đồng thời trên cùng một TCP connection. Vì vậy, giữ một biến currentUser hoặc currentRequestId trên EventLoop thread hay Channel chung không đủ để đại diện cho request đang xử lý.

Ví dụ với server TCP có xác thực một lần cho mỗi kết nối:

- AttributeKey tại Channel có thể giữ **session đã xác thực** nếu giao thức thực sự ràng buộc phiên với connection; cần xử lý đăng xuất, thay phiên và đóng kết nối.
- Tại thời điểm nhận từng message/request, đọc session đã xác thực, kiểm tra quyền và **tạo RequestContext riêng cho request**.
- Khi request được xử lý bất đồng bộ, worker nhận chính RequestContext của nó, kể cả khi Channel tiếp tục nhận nhiều request khác.
- Với HTTP/2, WebSocket đa yêu cầu logic hoặc giao thức có multiplexing, giữ context theo request/stream, không ghi đè một trường requestId duy nhất trên parent Channel.

**Không lưu dữ liệu toàn cục** kiểu static currentUser, ThreadLocal sống lâu hoặc một MDC map để dùng xuyên request. ThreadLocal chỉ phản ánh luồng đang chạy; khi callback nhảy luồng, nó không biết request nào đã tạo callback đó.

## 4. Hình dung một luồng request xuyên qua executor

~~~mermaid
sequenceDiagram
    participant Client
    participant Netty as EventLoop / Pipeline
    participant Auth as Authentication
    participant Pool as Business Executor
    participant DB as Database / Downstream
    Client->>Netty: request + traceparent (nếu có)
    Netty->>Auth: Xác thực và phân quyền
    Auth-->>Netty: principal + tenant đã kiểm chứng
    Netty->>Netty: Tạo RequestContext + server span
    Netty->>Netty: MDC scope -> log request_received -> clear
    Netty->>Pool: submit(requestContext, businessWork)
    Netty-->>Netty: Tiếp tục xử lý I/O
    Pool->>Pool: Khôi phục context/MDC, tạo child span
    Pool->>DB: Gọi downstream, inject trace context
    DB-->>Pool: Result hoặc error
    Pool->>Pool: Kết thúc span, khôi phục MDC cũ
    Pool->>Netty: eventLoop.execute(completion)
    Netty->>Netty: Re-scope, kiểm tra deadline/request
    Netty-->>Client: Response + requestId
    Netty->>Netty: Kết thúc server span, dọn request state
~~~

Mỗi callback phải nhận được **giá trị ngữ cảnh đã capture**, rồi mở một scope ngắn tại luồng mà callback thực sự chạy. Không giữ một đối tượng Scope của OpenTelemetry hoặc một trạng thái MDC được mở trên EventLoop rồi đóng ở worker: scope gắn với luồng nơi nó được mở.

## 5. Thiết kế RequestContext bất biến

Một cách dễ kiểm soát là mô hình hóa ngữ cảnh tối thiểu thành đối tượng bất biến, truyền tường minh cùng request. Ví dụ Java 11:

~~~java
public final class RequestContext {
    private final String requestId;
    private final String actorId;
    private final String tenantId;
    private final String traceId;

    public RequestContext(
            String requestId,
            String actorId,
            String tenantId,
            String traceId) {
        this.requestId = java.util.Objects.requireNonNull(requestId);
        this.actorId = java.util.Objects.requireNonNull(actorId);
        this.tenantId = java.util.Objects.requireNonNull(tenantId);
        this.traceId = java.util.Objects.requireNonNull(traceId);
    }

    public String requestId() { return requestId; }
    public String actorId()   { return actorId; }
    public String tenantId()  { return tenantId; }
    public String traceId()   { return traceId; }
}
~~~

**Điểm tạo context nằm sau bước xác thực/ủy quyền**, hoặc sau khi hệ thống chọn danh tính anonymous rõ ràng theo chính sách. Nếu client gửi requestId, cần kiểm tra giới hạn độ dài, ký tự cho phép và chính sách tin cậy; trong nhiều hệ thống, server tạo một requestId nội bộ mới bằng UUID/ULID và ghi giá trị phía client vào trường khác nếu thật sự cần.

Trường traceId phải lấy từ tracing API sau khi parse trace context, không tự nhận nguyên văn header traceparent làm một chuỗi tùy ý. Một traceId hợp lệ cũng không chứng minh rằng người gửi được quyền xem dữ liệu trong trace đó.

Đừng đưa toàn bộ access token, cookie, mật khẩu, payload chứa dữ liệu nhạy cảm hoặc đối tượng Principal mutable vào RequestContext chỉ để tiện logging. Chỉ lưu định danh tối thiểu hoặc giá trị đã chuẩn hóa; nếu công việc cần thông tin quyền, truyền một cấu trúc quyền được thiết kế riêng và xác minh còn phù hợp với yêu cầu nghiệp vụ.

## 6. MDC trong SLF4J: thiết lập, truyền và dọn đúng

Các thư viện log như Logback có thể chèn các trường trong MDC vào log pattern/JSON. Chẳng hạn, một bản ghi lý tưởng có dạng:

~~~json
{
  "time": "2026-11-30T04:22:00Z",
  "level": "INFO",
  "message": "business_completed",
  "requestId": "req-73f2",
  "traceId": "9f2c1b5d4c6b7a8899aabbccddeeff00",
  "actorId": "u-284",
  "tenantId": "t-11"
}
~~~

Đây là dữ liệu ví dụ, không phải định dạng Netty tự sinh. Cấu hình log encoder phải lấy các khóa tương ứng từ MDC và phải hạn chế truy cập/retention theo độ nhạy của dữ liệu.

MDC thường sử dụng ThreadLocal nên **không tự đi theo CompletableFuture, Executor, EventLoop hay callback**. Đoạn mã sau đặt các trường cần thiết vào MDC trên luồng hiện tại và hoàn nguyên MDC cũ khi kết thúc:

~~~java
import java.util.Map;
import org.slf4j.MDC;

public final class RequestMdcScope implements AutoCloseable {
    private final Map<String, String> previous;

    private RequestMdcScope(RequestContext context) {
        previous = MDC.getCopyOfContextMap();
        MDC.clear();
        MDC.put("requestId", context.requestId());
        MDC.put("traceId", context.traceId());
        // Chỉ thêm ID được phép ghi log, không thêm token hoặc PII.
        MDC.put("actorId", context.actorId());
        MDC.put("tenantId", context.tenantId());
    }

    public static RequestMdcScope open(RequestContext context) {
        return new RequestMdcScope(context);
    }

    @Override
    public void close() {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

~~~java
try (RequestMdcScope ignored = RequestMdcScope.open(requestContext)) {
    log.info("request_received");
    // Đoạn xử lý đồng bộ, ngắn trên EventLoop.
} // Phục hồi MDC đã tồn tại trước khi vào scope.
~~~

Lý do cần **khôi phục** thay vì chỉ gọi MDC.clear() ở cuối: một thao tác lồng nhau có thể có ngữ cảnh hợp lệ từ tầng trước. Scope phải bảo toàn trạng thái trước khi vào. Ví dụ sử dụng API MDC của SLF4J yêu cầu logging binding hỗ trợ MDC; một số cấu hình chỉ có no-op MDC sẽ không chèn trường log dù code vẫn chạy.

Không đặt MDC vào handlerAdded() rồi mong mọi lần channelRead() sau đó đều đúng. Các sự kiện này có thể chạy ở những thời điểm và phạm vi khác nhau; với HTTP/2, các request cũng không đồng nhất với connection.

## 7. Ví dụ Netty: truyền context qua pool và callback

Giả sử pipeline đã giải mã và xác thực request, tạo BusinessRequest chứa payload cùng RequestContext riêng. Một outbound encoder phù hợp chuyển BusinessReply thành frame giao thức. Hai lớp sau là DTO minh họa:

~~~java
public final class BusinessRequest {
    private final RequestContext context;
    private final String payload;

    public BusinessRequest(RequestContext context, String payload) {
        this.context = java.util.Objects.requireNonNull(context);
        this.payload = java.util.Objects.requireNonNull(payload);
    }

    public RequestContext context() { return context; }
    public String payload() { return payload; }
}

public final class BusinessReply {
    private final String requestId;
    private final String status;
    private final String body;

    public BusinessReply(String requestId, String status, String body) {
        this.requestId = requestId;
        this.status = status;
        this.body = body;
    }

    public String requestId() { return requestId; }
    public String status() { return status; }
    public String body() { return body; }
}
~~~

Handler sau giữ phần chặn ở executor, thiết lập MDC riêng ở worker và riêng trong callback quay về EventLoop. Hàm businessService.apply(payload) tượng trưng cho lời gọi đồng bộ đã được cấu hình timeout phía downstream.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

public final class ContextAwareBusinessHandler
        extends SimpleChannelInboundHandler<BusinessRequest> {

    private static final Logger log =
            LoggerFactory.getLogger(ContextAwareBusinessHandler.class);

    private final Executor businessPool;
    private final Function<String, String> businessService;

    public ContextAwareBusinessHandler(
            Executor businessPool, Function<String, String> businessService) {
        this.businessPool = businessPool;
        this.businessService = businessService;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, BusinessRequest req) {
        final RequestContext rc = req.context();
        final String payload = req.payload(); // Dữ liệu bất biến, đã validate.

        try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
            log.info("business_submitted");
        }

        final CompletableFuture<String> task;
        try {
            task = CompletableFuture.supplyAsync(() -> {
                try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                    log.info("business_started");
                    return businessService.apply(payload);
                }
            }, businessPool);
        } catch (RejectedExecutionException overloaded) {
            try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                log.warn("business_rejected");
                ctx.writeAndFlush(
                    new BusinessReply(rc.requestId(), "BUSY", ""));
            }
            return;
        }

        task.whenComplete((value, failure) -> {
            // Khi hoàn thành, callback có thể chạy trên worker.
            // Đưa thao tác Channel và trạng thái request về EventLoop.
            ctx.channel().eventLoop().execute(() -> {
                try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                    if (!ctx.channel().isActive()) {
                        log.info("request_abandoned_channel_closed");
                        return;
                    }
                    if (failure != null) {
                        log.warn("business_failed", failure);
                        ctx.writeAndFlush(
                            new BusinessReply(rc.requestId(), "ERROR", ""));
                    } else {
                        log.info("business_completed");
                        ctx.writeAndFlush(
                            new BusinessReply(rc.requestId(), "OK", value));
                    }
                }
            });
        });
    }
}
~~~

Ví dụ chủ yếu minh họa **ranh giới thread và MDC**. Để vận hành thực tế, cần kết hợp bộ thực thi có hàng đợi hữu hạn, deadline theo request, trạng thái pending/completed, xử lý lỗi ghi ra Channel và quy tắc gửi response một lần. Nếu server đang shutdown, eventLoop.execute(...) có thể bị từ chối; bước dừng server phải quản lý callback còn tồn đọng và kết thúc request/trace phù hợp. Không chặn EventLoop để chờ task bằng Future.get() hay join().

**Vì sao không chỉ set MDC một lần rồi chờ?** Trên EventLoop, log business_submitted chạy với context A. Sau khi thoát scope, EventLoop có thể xử lý context B của Channel khác. Worker chạy sau đó cần tạo scope A riêng; khi callback trả về EventLoop, scope A phải được tạo lần thứ ba. Nếu một bước thiếu, log có thể thiếu requestId hoặc bị lẫn dữ liệu từ công việc trước.

Handler nhận BusinessRequest ở ví dụ không chuyển ByteBuf có vòng đời reference-counted sang worker. Nếu codec trả ByteBuf hoặc ByteBufHolder, cần decode/copy dữ liệu thành DTO sở hữu riêng trước khi submit, hoặc retain/release đúng từng nhánh lỗi, từ chối và shutdown. Một context đúng nhưng payload đã bị giải phóng vẫn là một triển khai sai.

## 8. Distributed tracing với OpenTelemetry

MDC cho phép tìm log bằng các khóa tương quan, còn **distributed tracing** biểu diễn quan hệ cha–con và thời lượng giữa các bước. OpenTelemetry thường dùng bộ propagator để đọc/ghi định dạng W3C Trace Context:

- **traceparent:** mang phiên bản, trace-id, parent-id và trace-flags của upstream.
- **tracestate:** metadata của hệ thống tracing liên quan (nếu có).
- **baggage:** các cặp thuộc tính có thể đi theo lời gọi; tuyệt đối không tự động nhồi token, PII hoặc tenant secret vào baggage.

Thông thường, trên server:

1. Nhận các header từ request; sử dụng **TextMapPropagator** để extract parent context, không parse thủ công theo vị trí byte.
2. Tạo **server span** từ parent context đã extract; span mới có spanId mới và cùng traceId nếu parent hợp lệ.
3. Lưu tham chiếu OpenTelemetry Context của request (hoặc một đối tượng chứa nó) để dùng lại khi submit task và khi callback hoàn tất.
4. Tạo **internal span** quanh phần xử lý nghiệp vụ; khi gọi HTTP/gRPC downstream, dùng propagator inject context vào outbound carrier.
5. Ghi trạng thái lỗi và exception trên span theo chính sách; kết thúc mỗi span **đúng một lần** khi thao tác tương ứng kết thúc.

Mẫu code sử dụng API OpenTelemetry minh họa cách capture và mở lại một Context khi đổi luồng:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;

// Trên luồng nhận request: parent đã được propagator extract.
// tracer được cấu hình một lần tại cấp ứng dụng.
Span serverSpan = tracer.spanBuilder("netty.handle-request")
    .setParent(extractedParent)
    .setSpanKind(SpanKind.SERVER)
    .startSpan();
Context captured = extractedParent.with(serverSpan);

// Khi submit vào worker, truyền captured như một giá trị tường minh.
businessPool.execute(() -> {
    try (Scope ignored = captured.makeCurrent()) {
        Span child = tracer.spanBuilder("business.execute").startSpan();
        try (Scope childScope = child.makeCurrent()) {
            runBlockingBusinessOperation();
        } catch (RuntimeException ex) {
            child.recordException(ex);
            throw ex;
        } finally {
            child.end();
        }
    }
});

// serverSpan.end() phải được gọi bởi logic hoàn tất request:
// sau response/timeout/cancel, duy nhất một lần, không đặt ở
// cuối lời gọi submit ở trên.
~~~

Đây là khung minh họa API, chưa bao gồm phần extract/inject carrier, timeout và callback response. Ứng dụng cần phụ thuộc thư viện OpenTelemetry tương thích, tracer/provider và exporter hoặc collector đã cấu hình. Trong thực tế có thể dùng instrumentation sẵn có cho Netty/HTTP client, sau đó bổ sung span nghiệp vụ khi cần; tránh tạo hai server span cho cùng một request nếu đã có instrumentation tự động.

**Không để Scope tồn tại xuyên qua await bất đồng bộ.** Scope chỉ có ý nghĩa trên luồng hiện tại. Nếu callback được đăng ký ở bên trong scope nhưng chạy sau khi scope đã đóng, callback không được thừa hưởng context theo logic một cách tự động. Cần capture Context và thực hiện makeCurrent() ngay trong callback đó. Nếu callback tự chạy trên cùng thread trước khi scope đóng, nguyên tắc này vẫn giúp code không phụ thuộc vào thời điểm hoàn thành.

### 8.1. Log và trace liên kết như thế nào?

Khi tạo log, logger/encoder có thể lấy traceId, spanId từ span hiện tại thông qua instrumentation/logging integration hoặc MDC. Nếu tự ghi MDC theo RequestContext, traceId dùng cho log phải khớp trace context thực đang active. Nếu child span đổi spanId, đừng giữ spanId cũ trong MDC xuyên toàn bộ xử lý; nên để instrumentation cập nhật spanId theo span active, hoặc đặt lại khi vào child scope.

**Sampling** có thể khiến một request có traceId nhưng span không được exporter lưu. Vì vậy, tìm trace không thấy chưa đủ để kết luận request chưa chạy; dùng thêm requestId, metrics và log được phép lưu theo chính sách.

### 8.2. Propagation sang downstream

Khi gọi dịch vụ khác bằng HTTP/gRPC, dùng propagator của OpenTelemetry để **inject** active context vào outbound headers. Cần bảo đảm instrumentation phù hợp với HTTP client đang dùng; truyền nguyên xi header traceparent từ inbound sang outbound sẽ bỏ qua span hiện tại và có thể làm sai cấu trúc cha–con.

Một service downstream sẽ extract context, tạo server span của riêng nó, rồi tiếp tục trace. Nếu trust boundary không cho phép nhận baggage/trace headers từ khách ngoài, hãy áp dụng chính sách lọc, kích thước tối đa và chuẩn hóa ngay tại ingress.

## 9. Logging bảo mật và quyền riêng tư

Ngữ cảnh log phục vụ điều tra và vận hành. Nó không nên trở thành nguồn danh tính dùng để cấp quyền hoặc nơi chứa bí mật. Một số quy tắc thực hành:

| Cần làm | Vì sao |
| --- | --- |
| Lấy actorId/tenantId sau authentication và authorization | Tránh log gán danh tính do client tự khai, giảm nguy cơ hiểu nhầm người thao tác |
| Chỉ đưa ID và các thuộc tính đã cho phép vào MDC | Giảm rủi ro lộ token, cookie, email, số điện thoại, payload nhạy cảm |
| Giới hạn độ dài/ký tự của correlation ID, user agent và mọi trường do client kiểm soát | Hạn chế log forging, ký tự xuống dòng, dữ liệu quá lớn và bùng nổ cardinality |
| Dùng logging có cấu trúc, tránh nối chuỗi log từ đầu vào thô | Giúp truy vấn ổn định, tránh biến nội dung người dùng thành một phần định dạng log |
| Phân quyền truy cập log và quản lý thời gian lưu | Trace/log có thể tiết lộ hành vi, luồng nghiệp vụ và topology nội bộ |
| Bảo đảm context được cleanup ở mọi nhánh | Tránh log của request sau bị nhiễm ngữ cảnh request trước |

Không ghi toàn bộ request/response chỉ để dễ debug trong production. Khi cần lưu payload phục vụ sự cố, phải có điều kiện bật, che dữ liệu nhạy cảm và thời gian lưu phù hợp.

## 10. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Log trên EventLoop có requestId, log trên worker không có | MDC là ThreadLocal, chưa truyền qua executor | Capture RequestContext, mở MDC scope trong task |
| Log của request B lại mang user của request A | Quên close/restore MDC trong thread pool | Dùng try-with-resources và kiểm tra nhánh exception/rejection |
| HTTP/2 request đồng thời ghi đè requestId lẫn nhau | Gắn request context vào parent Channel thay vì từng stream/request | Mang context theo message/stream và completion callback |
| Trace bị đứt sau CompletableFuture hoặc ChannelFuture | Callback chạy khi Scope đã đóng, context không được capture | Truyền Context vào callback, gọi makeCurrent() trong callback |
| Một request xuất hiện hai server spans | Tạo span thủ công trùng auto instrumentation | Xác định nguồn instrument và ranh giới span rõ ràng |
| Log có traceId nhưng không có trace trong backend | Sampling, exporter lỗi, mismatch traceId hoặc retention | Đối chiếu exporter/sampling, log structured và metrics |
| Mọi request hiện thành cùng một user | Tin header user-id hoặc giữ biến global | Dùng principal đã xác thực, tạo request context riêng |
| Có log hoàn thành sau khi client timeout | Worker vẫn chạy và callback chưa kiểm tra trạng thái request | Gắn deadline/request state; chỉ phát một kết quả, xử lý late completion |

## 11. Kiểm thử ngữ cảnh trên Netty

**Kiểm thử từng ranh giới thực thi** quan trọng hơn chỉ thử nội dung phản hồi. Nên kết hợp EmbeddedChannel cho pipeline với một executor giả hoặc executor được điều khiển bằng latch/Future để chủ động quyết định khi nào task hoàn tất.

Các tình huống tối thiểu:

1. **Hai request khác nhau trên một Channel:** request A và B có requestId/actorId/traceId khác nhau; hoàn tất B trước A. Xác minh log của mỗi callback vẫn mang context tương ứng, và response được đối chiếu bằng requestId.
2. **Hai Channel cùng EventLoop:** cho request A vào scope MDC, sau đó xử lý B trên cùng thread; kiểm tra MDC B không mang trường của A.
3. **Dọn MDC sau exception:** cho businessService ném lỗi; xác minh error log có context đúng, đồng thời MDC trên worker trở lại giá trị ban đầu.
4. **Hàng đợi đầy:** executor ném RejectedExecutionException; log rejection và phản hồi BUSY đều có đúng requestId. Không để EventLoop chạy nghiệp vụ blocking theo chính sách CallerRunsPolicy.
5. **Channel đóng hoặc timeout:** worker trả kết quả muộn; không gửi response thứ hai, không giữ context/tracing span vô hạn.
6. **Truy vết liên dịch vụ:** dùng in-memory exporter để kiểm tra parentId của business span, server span, traceId và propagation xuống client HTTP; kiểm tra span được end đúng một lần.
7. **Đầu vào không tin cậy:** header traceparent sai định dạng, correlation ID rất dài, ký tự xuống dòng, tenant giả; xác minh không thay đổi quyền truy cập và log không bị chèn dòng.
8. **HTTP/2 multiplexing:** hai stream trên cùng connection nhưng thuộc hai request đang chạy song song; không rò rỉ ngữ cảnh giữa stream.

Với test log, có thể gắn test appender hoặc mock cấu trúc logging để đọc chính xác MDC của từng event. Chỉ đọc MDC của thread chạy test ở cuối chưa đủ để chứng minh MDC bên worker đúng: phải kiểm tra **ngay tại lúc log được tạo**. Với trace, kiểm tra span đã export theo ID/quan hệ, không phụ thuộc vào thứ tự thời gian tuyệt đối hay Thread.sleep().

## 12. Checklist khi đưa vào hệ thống thật

- Ngữ cảnh định danh và tenant được tạo từ nguồn đã xác thực, ràng buộc với quyền truy cập hợp lệ?
- RequestContext bất biến, mang theo từng request/stream, tách khỏi trạng thái connection?
- Có requestId duy nhất và traceId/spanId hợp lệ, được tạo hoặc extract theo tiêu chuẩn?
- MDC được mở và khôi phục tại **mọi** điểm log qua EventLoop, executor và callback?
- Có xử lý overload, timeout, Channel đóng, write failure, duplicate completion và shutdown?
- Có propagation chính xác khi gọi downstream, chính sách baggage và tránh trùng auto instrumentation?
- Có bảo vệ dữ liệu log: allowlist trường, chuẩn hóa ID, che dữ liệu nhạy cảm và giới hạn retention?
- Đã kiểm chứng hai request chạy xen kẽ trên cùng thread không lẫn context, đặc biệt với HTTP/2?

Tổ chức ngữ cảnh đúng giúp nối được lịch sử xử lý từ request đầu vào, qua pipeline Netty, sang worker nghiệp vụ và downstream rồi quay về response. Nguyên tắc nhất quán là **ngữ cảnh nghiệp vụ đi cùng request; MDC và tracing scope chỉ được mở trong phạm vi thực thi hiện tại và luôn được dọn đúng cách**.
