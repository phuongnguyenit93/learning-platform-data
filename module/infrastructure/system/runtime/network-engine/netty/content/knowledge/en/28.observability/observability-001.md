# Log theo ChannelId và mã tương quan yêu cầu trong Netty

## 1. Mục tiêu và tình huống thực tế

Một server Netty nhận hàng nghìn kết nối TCP; mỗi kết nối có thể trao đổi nhiều thông điệp hoặc nhiều HTTP request. Khi khách hàng báo “yêu cầu trả về lỗi 500”, dòng `channelInactive` cho biết một kết nối đã đóng nhưng không đủ để xác định **yêu cầu nào** lỗi. Ngược lại, chỉ ghi mã yêu cầu sẽ khiến việc lần theo timeout, TLS handshake, kết nối bị reset hoặc backpressure ở tầng vận chuyển khó khăn.

Sau bài học, người học có thể:

- Phân biệt `ChannelId`, mã tương quan yêu cầu (`request_id`) và `trace_id`; biết thời gian tồn tại và phạm vi của từng mã.
- Gắn hai mã vào những log có liên quan, từ lúc nhận request đến khi ghi xong response.
- Truyền mã yêu cầu an toàn qua Netty pipeline và các bước bất đồng bộ mà không nhầm lẫn dữ liệu giữa các request.
- Kiểm thử luồng log với `EmbeddedChannel`, chuẩn hóa trường log và giảm rò rỉ dữ liệu nhạy cảm.

**Ngữ cảnh module:** Netty là nền tảng lập trình mạng bất đồng bộ dựa trên `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP. Vì một `EventLoop` phục vụ nhiều channel và một channel có thể phục vụ nhiều request, cách đặt ngữ cảnh log phải phù hợp với cơ chế xử lý này.

## 2. Ba loại định danh phục vụ ba câu hỏi khác nhau

| Định danh | Được tạo/nhận ở đâu? | Phạm vi tồn tại | Trả lời câu hỏi |
| --- | --- | --- | --- |
| `channel_id` | `ctx.channel().id()`, được Netty cấp cho channel | Suốt vòng đời `Channel` | Sự kiện mạng nào xảy ra trên cùng channel? |
| `request_id` | Tạo tại ranh giới nhận request, hoặc nhận có kiểm soát từ upstream đáng tin cậy | Một yêu cầu logic | Những log nào thuộc cùng một yêu cầu? |
| `trace_id` / `span_id` | Hệ thống distributed tracing, thường qua W3C Trace Context | Một vết truy vết xuyên dịch vụ / một span | Yêu cầu đi qua các dịch vụ và bước xử lý nào? |

Trong Netty, lấy mã kênh bằng `ctx.channel().id().asLongText()` hoặc dạng ngắn `asShortText()`. Dạng dài thích hợp hơn khi tổng hợp log ở nhiều tiến trình; **không coi bất kỳ dạng nào là ID bền vững, danh tính người dùng hay khóa bảo mật**. Khi truy vấn tập trung nên ghép thêm `service` và `instance_id` để biết log đến từ tiến trình nào. Sau khi reconnect, client thường nhận một channel mới với ID mới.

Ví dụ một TCP connection mang hai HTTP/1.1 request theo cơ chế keep-alive:

~~~text
Channel C1: channelActive
     |
     +-- Request R1: GET /orders       -> response 200
     |
     +-- Request R2: GET /orders        -> response 500
     |
Channel C1: channelInactive
~~~

Cả R1 và R2 mang `channel_id=C1`; mỗi request phải có `request_id` khác nhau. Nếu tìm tất cả log `channel_id=C1` thì thu được lịch sử kết nối; nếu tìm `request_id=R2` thì thấy luồng xử lý riêng của request lỗi. Với HTTP/2 multiplexing, các stream có thể song song trên một TCP connection; nếu dùng `Http2MultiplexHandler` thì cần phân biệt ID channel của stream với ID channel của kết nối cha.

## 3. Thiết kế schema log nhất quán

Nên ghi log dưới dạng sự kiện có trường máy đọc được. Các tên trường cơ bản:

| Trường | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `timestamp`, `level`, `service`, `instance_id` | Thời gian, mức độ, nguồn phát | Do logger/collector bổ sung thống nhất; timestamp có múi giờ |
| `event` | Loại sự kiện | Tên ít biến thể: `channel_open`, `request_start`, `response_done` |
| `channel_id` | Khóa tra cứu sự kiện trên channel | Có ở cả sự kiện mạng và request |
| `request_id` | Khóa tra cứu một yêu cầu | Có khi đã nhận dạng được request |
| `trace_id`, `span_id` | Khóa truy vết phân tán | Bổ sung khi có instrumentation tracing |
| `route`, `method`, `status` | Ngữ cảnh HTTP | Dùng route template, tránh URI/query chứa dữ liệu nhạy cảm |
| `duration_ms`, `outcome`, `error_type` | Thời gian và kết quả | Đo bằng đồng hồ đơn điệu; lỗi phân loại ổn định |

Ví dụ các sự kiện của hai yêu cầu trên cùng một kết nối (rút gọn để dễ đọc):

~~~json
{"event":"channel_open","channel_id":"C1","instance_id":"netty-01"}
{"event":"request_start","channel_id":"C1","request_id":"R1","method":"GET","route":"/orders"}
{"event":"response_done","channel_id":"C1","request_id":"R1","status":200,"duration_ms":12,"outcome":"write_success"}
{"event":"request_start","channel_id":"C1","request_id":"R2","method":"GET","route":"/orders"}
{"event":"response_done","channel_id":"C1","request_id":"R2","status":500,"duration_ms":43,"outcome":"write_success"}
{"event":"channel_close","channel_id":"C1","instance_id":"netty-01"}
~~~

Các giá trị C1/R1/R2 chỉ để minh họa; triển khai dưới đây dùng Netty `ChannelId` và UUID. Trường `status` là HTTP status; `outcome=write_success` chỉ biểu thị Netty ghi thành công, nên có thể đi cùng `status=500`. Dòng log `response_done` nên được phát sau khi `ChannelFuture` hoàn tất, vì gọi `writeAndFlush()` **chưa đồng nghĩa** dữ liệu đã được Netty ghi thành công. Thành công của `ChannelFuture` vẫn không chứng minh client đã xử lý response.

## 4. Triển khai mẫu Netty HTTP/1.1

Giả sử ứng dụng dùng Netty 4.1.x, Java 17 trở lên và SLF4J với một logging backend đã cấu hình. Mẫu này cho thấy rõ vòng đời hai loại ID trên HTTP keep-alive. Handler cuối **tiêu thụ** `FullHttpRequest` và tự trả response; trong ứng dụng thực, thay nhánh xử lý giả lập bằng business handler có mang theo `RequestContext`.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.QueryStringDecoder;
import io.netty.handler.codec.http.HttpVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class ObservabilityHttpHandlers {
    private static final Logger LOG =
        LoggerFactory.getLogger(ObservabilityHttpHandlers.class);

    private ObservabilityHttpHandlers() {}

    // Gọi hàm này từ initChannel(SocketChannel ch) khi khởi tạo pipeline.
    public static void install(ChannelPipeline pipeline) {
        pipeline.addLast("httpCodec", new HttpServerCodec());
        pipeline.addLast("aggregator", new HttpObjectAggregator(64 * 1024));
        pipeline.addLast("connectionLog", new ConnectionLogHandler());
        pipeline.addLast("requestLog", new CorrelatedHttpHandler());
    }

    public static final class ConnectionLogHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelActive(ChannelHandlerContext ctx) throws Exception {
            LOG.info("event=channel_open channel_id={}",
                ctx.channel().id().asLongText());
            super.channelActive(ctx);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) throws Exception {
            LOG.info("event=channel_close channel_id={}",
                ctx.channel().id().asLongText());
            super.channelInactive(ctx);
        }
    }

    public static final class CorrelatedHttpHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    FullHttpRequest request) {
            // Mỗi lời gọi tương ứng một request đã được aggregator ghép đủ.
            // Không đặt request ID vào AttributeKey toàn channel.
            String channelId = ctx.channel().id().asLongText();
            String requestId = UUID.randomUUID().toString();
            long startedNanos = System.nanoTime();

            // Chỉ dùng route đã phân loại; không log URI và query raw.
            String path = new QueryStringDecoder(request.uri()).path();
            boolean isHealth = HttpMethod.GET.equals(request.method())
                && "/health".equals(path);
            String route = isHealth ? "/health" : "unmatched";
            HttpResponseStatus status = isHealth
                ? HttpResponseStatus.OK
                : HttpResponseStatus.NOT_FOUND;

            LOG.info("event=request_start channel_id={} request_id={} "
                    + "method={} route={}",
                channelId, requestId, request.method().name(), route);

            byte[] payload = (isHealth ? "ok\n" : "not found\n")
                .getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1, status,
                Unpooled.wrappedBuffer(payload)
            );
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE, "text/plain; charset=UTF-8");
            response.headers().setInt(
                HttpHeaderNames.CONTENT_LENGTH, payload.length);
            response.headers().set("X-Request-Id", requestId);

            boolean keepAlive = HttpUtil.isKeepAlive(request);
            if (keepAlive) {
                response.headers().set(
                    HttpHeaderNames.CONNECTION, HttpHeaderValues.KEEP_ALIVE);
            }

            // Các biến bên trên được capture RIÊNG cho request này.
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener((ChannelFutureListener) future -> {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedNanos);

                if (future.isSuccess()) {
                    LOG.info("event=response_done channel_id={} request_id={} "
                            + "status={} duration_ms={} outcome=write_success",
                        channelId, requestId, status.code(), durationMs);
                } else {
                    Throwable error = future.cause();
                    String errorType = error == null ? "unknown"
                        : error.getClass().getSimpleName();
                    LOG.warn("event=response_done channel_id={} request_id={} "
                            + "status={} duration_ms={} outcome=write_error "
                            + "error_type={}",
                        channelId, requestId, status.code(), durationMs,
                        errorType);
                }

                if (!keepAlive) {
                    future.channel().close();
                }
            });
            // SimpleChannelInboundHandler tự release request sau callback.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            LOG.warn("event=pipeline_error channel_id={} error_type={}",
                ctx.channel().id().asLongText(),
                cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
~~~

Đưa các handler này vào `initChannel` của `ServerBootstrap` sau khi đã cấu hình `EventLoopGroup` và server channel. `HttpServerCodec` đọc/ghi HTTP; `HttpObjectAggregator` chuyển các mảnh nội dung thành `FullHttpRequest` (giới hạn ví dụ: 64 KiB); `ConnectionLogHandler` ghi vòng đời channel; `CorrelatedHttpHandler` tạo ID từng request và phản hồi kèm header `X-Request-Id`. Response sử dụng buffer độc lập, còn request được `SimpleChannelInboundHandler` tự giải phóng; khi chuyển request sang luồng khác, phải chủ động quản lý `retain/release` hoặc copy dữ liệu cần dùng.

Mẫu chỉ nhận GET `/health` để minh họa. Nó không thay thế router, xác thực, TLS, quy tắc timeout, handler xử lý lỗi HTTP của ứng dụng hay cấu hình logging production. `exceptionCaught` ở đây ghi loại lỗi và đóng channel khi lỗi đi tới handler; những lỗi được xử lý ở handler khác phải có chính sách ghi log riêng để không bỏ sót hoặc nhân đôi.

**Vì sao không dùng một request ID lưu trên channel?** Hai request có thể được xử lý chồng lấp trên HTTP pipelining, HTTP/2 hoặc giao thức TCP có multiplexing. Nếu R1 ghi `channel.attr(REQUEST_ID).set("R1")` rồi R2 cập nhật thành `"R2"` trước khi callback của R1 chạy, callback sẽ ghi sai ID. Gắn ngữ cảnh vào đối tượng của *từng* request hoặc capture các giá trị bất biến trong closure như ví dụ mới bảo đảm đúng. Ở tầng TCP thuần, cần xác định ranh giới thông điệp bằng frame decoder rồi mới gán ID; một lần `channelRead()` không nhất thiết là một message logic.

## 5. Truyền ngữ cảnh qua pipeline và tác vụ bất đồng bộ

Trong ví dụ trên, `channelId` và `requestId` là biến local được callback `ChannelFutureListener` capture. Nếu đưa business logic sang các handler tiếp theo, nên đóng gói ngữ cảnh để truyền theo **message**:

~~~java
public record RequestContext(
    String channelId,
    String requestId,
    long startedNanos
) {}

public record BusinessCommand(
    RequestContext context,
    String operation,
    String resourceKey
) {}
~~~

Sau codec/decoder, tạo một `BusinessCommand` (hoặc message wrapper tương đương) cho mỗi yêu cầu; các handler dùng `command.context().requestId()` và chuyển tiếp ngữ cảnh cùng dữ liệu nghiệp vụ. Nếu message chứa `ByteBuf` hoặc một `ReferenceCounted`, quy ước quyền sở hữu và giải phóng bộ nhớ phải tường minh; record ở trên chỉ minh họa cách lưu metadata bất biến.

Với `MDC` của SLF4J, lưu ý nó thường dựa trên `ThreadLocal`. Một `EventLoop` phục vụ nhiều channel nên **không** `MDC.put("request_id", ...)` một lần ở `channelActive` và chỉ `MDC.clear()` ở `channelInactive`. Ngữ cảnh có thể rò sang request kế tiếp. Nếu backend cần MDC để tự thêm trường vào mọi dòng log, chỉ mở scope khi chạy đoạn mã cụ thể và luôn phục hồi trạng thái cũ:

~~~java
import java.util.Map;
import org.slf4j.MDC;

static void withRequestMdc(RequestContext context, Runnable work) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        MDC.put("channel_id", context.channelId());
        MDC.put("request_id", context.requestId());
        work.run();
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

Khi dùng `CompletableFuture`, worker pool, scheduler hoặc `ctx.executor().execute(...)`, **capture `RequestContext` và tạo lại scope MDC trong callback chạy ở thread đích**; MDC không tự truyền qua ranh giới thread hoặc qua mọi callback bất đồng bộ. Ví dụ ý tưởng:

~~~java
RequestContext context = new RequestContext(channelId, requestId, startedNanos);
workerPool.execute(() -> {
    withRequestMdc(context, () ->
        LOG.info("event=business_start operation=lookup"));

    // Khi cần tương tác trở lại với Channel, chuyển về EventLoop của nó.
    ctx.executor().execute(() ->
        withRequestMdc(context, () ->
            LOG.info("event=business_callback channel_id={} request_id={}",
                context.channelId(), context.requestId())));
});
~~~

`workerPool` là executor giới hạn tài nguyên đã được ứng dụng quản lý. Không chạy tác vụ blocking hoặc logger ghi đĩa đồng bộ kéo dài trên `EventLoop`. Khi hoàn tất công việc ngoài thread, quay lại `ctx.executor()` để thao tác với trạng thái gắn với channel theo đúng mô hình threading.

## 6. Nhận ID từ client, kết hợp tracing và bảo mật log

**Tại biên public, cách mặc định đơn giản là tạo `request_id` mới ở server** như code mẫu. Nếu hệ thống có gateway đáng tin cậy cần duy trì mã xuyên dịch vụ, chỉ nhận header `X-Request-Id` theo chính sách trust boundary: một giá trị, giới hạn độ dài, tập ký tự cho phép, loại bỏ ký tự điều khiển/CRLF và sinh lại nếu không hợp lệ. Không dùng header do client tự khai báo để quyết định quyền truy cập hoặc làm bằng chứng xác thực.

Ví dụ chính sách kiểm tra đầu vào (chỉ áp dụng khi upstream được phép truyền ID):

~~~java
private static final java.util.regex.Pattern SAFE_ID =
    java.util.regex.Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

static String acceptedIdOrNew(String trustedHeader) {
    if (trustedHeader != null && SAFE_ID.matcher(trustedHeader).matches()) {
        return trustedHeader;
    }
    return java.util.UUID.randomUUID().toString();
}
~~~

Nếu cần truy vết xuyên dịch vụ, ưu tiên instrumentation OpenTelemetry và chuẩn W3C `traceparent`/`tracestate` thay vì gán `channel_id` làm trace ID. Có thể ghi đồng thời `channel_id`, `request_id` và `trace_id` vào log. `request_id` là công cụ hỗ trợ tra cứu, còn trace/span giúp quan sát chuỗi gọi nhiều dịch vụ.

Không đưa vào log hoặc MDC: mật khẩu, token, header `Authorization`, cookie, nội dung payload, khóa phiên, thông tin cá nhân hoặc URI query thô. Với các route như `/users/12345`, ghi route mẫu `/users/{id}` thay cho ID người dùng; nếu cần IP để điều tra, tuân thủ chính sách dữ liệu và thời hạn lưu trữ. Hạn chế log các giá trị lỗi thô nếu thông báo có thể chứa dữ liệu nhạy cảm; ưu tiên `error_type`/`error_code` đã phân loại.

## 7. Kiểm thử hành vi bằng EmbeddedChannel

Vì `CorrelatedHttpHandler` nhận `FullHttpRequest`, ta có thể kiểm thử riêng handler mà không khởi tạo socket thật. Bài kiểm thử sau chứng minh **cùng một channel** vẫn nhận **hai request ID khác nhau** và ID trả về có thể dùng để truy log.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CorrelatedHttpHandlerTest {
    @Test
    void differentRequestIdsOnTheSameChannel() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ObservabilityHttpHandlers.CorrelatedHttpHandler());
        try {
            channel.writeInbound(new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1, HttpMethod.GET, "/health"));
            FullHttpResponse first = channel.readOutbound();
            assertNotNull(first);
            String firstId = first.headers().get("X-Request-Id");
            assertNotNull(firstId);
            assertEquals("3", first.headers().get(
                HttpHeaderNames.CONTENT_LENGTH)); // "ok\n" chứa 3 byte
            first.release();

            channel.writeInbound(new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1, HttpMethod.GET, "/health"));
            FullHttpResponse second = channel.readOutbound();
            assertNotNull(second);
            String secondId = second.headers().get("X-Request-Id");
            assertNotNull(secondId);
            assertNotEquals(firstId, secondId);
            second.release();
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Để kiểm tra log thực tế, gắn một in-memory appender của logging backend và xác nhận cặp (`channel_id`, `request_id`) xuất hiện đồng nhất ở `request_start` và `response_done`; không nên cố định nguyên giá trị UUID trong test. Các tình huống kiểm tra thêm gồm: HTTP keep-alive với nhiều request; response write thất bại; invalid/trusted header nếu ứng dụng nhận ID ngoài; callback hoàn tất khác thứ tự; và context MDC được dọn khi task ném exception.

## 8. Vận hành và xử lý sự cố

Khi điều tra một lỗi, bắt đầu từ `request_id` do server trả về trong response hoặc từ nguồn báo lỗi đã xác minh. Tìm `request_start`, các bước business, `response_done` và đối chiếu cùng `channel_id` để kiểm tra disconnect, timeout, backpressure hay TLS event gần thời điểm đó. Nếu chỉ có sự kiện `channel_close` mà chưa nhận request, không tự gán một request ID giả: đây là sự kiện của tầng kết nối.

Các chỉ số nên quan sát cùng log gồm: số channel active, số channel exception/close, số request theo trạng thái, phân bố latency, tỉ lệ write failure, hàng đợi logger và số bản ghi bị drop. Chỉ số có nhãn như `status` hoặc `route` đã chuẩn hóa; **không** đưa `request_id`/`channel_id` làm nhãn metric vì cardinality quá lớn. Với lưu lượng cao, áp dụng log level, sampling cho log thành công và cấu hình async appender có giới hạn queue; vẫn bảo đảm khả năng điều tra log lỗi và có metric đếm log bị bỏ.

Các lỗi thiết kế thường gặp:

| Dấu hiệu | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| Cùng request xuất hiện nhiều `request_id` | Mỗi handler sinh lại ID | Chỉ tạo ID một lần tại ranh giới ingress, truyền `RequestContext` |
| Log R1 mang ID của R2 | Dùng `AttributeKey` toàn channel hoặc MDC sống quá lâu | Giữ ID theo message/callback, scope MDC bằng `try/finally` |
| Có `channel_id` nhưng không tìm thấy request | Lỗi xảy ra trước decode, ví dụ TLS/HTTP parse | Ghi sự kiện tầng kết nối riêng; không gán request ID giả |
| Có `response_done` nhưng client báo mất phản hồi | Write future thành công không đảm bảo client đã nhận/xử lý | Đối chiếu client log, timeout và trace; không hiểu sai ý nghĩa write future |
| Truy vấn log chậm và metric phình to | ID động bị dùng làm nhãn metric hoặc trường không chuẩn | Chỉ dùng ID để tìm log/trace; metric nhãn hữu hạn |

## 9. Bài tập vận dụng

1. Mở rộng code để gắn `request_id` vào log của một bước xử lý business bất đồng bộ, cố ý hoàn tất R2 trước R1 và kiểm tra ID không bị đảo.
2. Thêm correlation vào giao thức TCP tự định nghĩa: sau `LengthFieldBasedFrameDecoder`, tạo một ID cho từng frame logic (hoặc ID có sẵn trong protocol) và mô tả cách nối request với response.
3. Đề xuất schema log cho TLS handshake failure trước khi có HTTP request: trường nào có thể xuất hiện, trường nào buộc phải vắng mặt, và bằng cách nào điều tra kết nối đó?

**Ghi nhớ:** `ChannelId` trả lời “điều gì xảy ra trên kết nối/kênh này”, `request_id` trả lời “điều gì xảy ra với yêu cầu này”, còn `trace_id` giúp theo dõi luồng xuyên dịch vụ. Trong hệ thống bất đồng bộ, chất lượng log phụ thuộc vào việc giữ đúng ngữ cảnh ở **ranh giới mỗi message và callback**.
