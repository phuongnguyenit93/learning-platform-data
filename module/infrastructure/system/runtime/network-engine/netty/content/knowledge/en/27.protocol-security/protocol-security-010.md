# Che payload, token và thông tin cá nhân trong log khi dùng Netty

## 1. Vấn đề và mục tiêu

Trong một server hoặc client bất đồng bộ xây bằng Netty, log giúp tìm lỗi kết nối, theo dõi độ trễ, phát hiện sự cố giải mã và đối chiếu các bước xử lý qua `Channel`, `ChannelPipeline`, `EventLoop`. Nhưng cùng một pipeline có thể xử lý mật khẩu, access token, cookie phiên, thông tin định danh và nội dung nghiệp vụ. Nếu ghi nguyên `ByteBuf`, `HttpRequest`, thông điệp WebSocket hoặc ngoại lệ ra log, dữ liệu nhạy cảm có thể bị sao chép đến stdout, hệ thống tập trung log, APM, bản sao lưu và thiết bị của người trực vận hành.

**Mục tiêu bài học:** xây dựng cách ghi log đủ quan sát sự cố mà hạn chế tối đa thông tin có thể nhận diện người dùng hoặc cho phép chiếm quyền truy cập. Sau bài này, người học có thể:

- Xác định điểm rò rỉ ở các handler, codec, TLS, HTTP và công cụ quan sát.
- Phân biệt loại bỏ, che một phần và dùng định danh giả; chọn chính sách phù hợp cho từng trường dữ liệu.
- Thiết kế log theo **danh sách trường cho phép** (allowlist) và giữ nguyên semantics chuyển tiếp, quản lý bộ nhớ của Netty.
- Dùng `EmbeddedChannel` kiểm tra rằng các giá trị nhạy cảm cố ý cài vào request không xuất hiện trong bản ghi.
- Đặt biện pháp bảo vệ cả ở nơi tạo log, đường truyền log và hệ thống lưu trữ log.

Phạm vi ví dụ chính là **Netty HTTP/1.1**, nhưng nguyên tắc áp dụng cho TCP tùy biến, UDP, WebSocket, protobuf và các protocol handler khác. Log đã được làm sạch ở tầng HTTP không có nghĩa rằng log ở tầng socket hoặc tầng nghiệp vụ cũng đã an toàn.

## 2. Vì sao TLS không giải quyết việc lộ dữ liệu qua log?

TLS bảo vệ dữ liệu *trên đường truyền*. Sau khi `SslHandler` giải mã dữ liệu đi vào, các handler kế tiếp có thể nhìn thấy payload ở dạng rõ; khi gửi ra, dữ liệu cũng có thể đi qua handler nghiệp vụ trước khi được mã hóa. Dù kênh mạng dùng TLS 1.3, một lệnh log payload đặt sai vị trí vẫn có thể ghi nội dung rõ ra đĩa.

~~~text
Luồng inbound (client -> server):
Socket -> SslHandler -> HttpServerCodec -> SafeAuditHandler -> BusinessHandler
              |                |                  |
           giải mã TLS     giải mã HTTP       chỉ ghi metadata an toàn

Luồng outbound: các sự kiện outbound thường truyền theo chiều ngược
qua pipeline; SslHandler mã hóa dữ liệu trước khi gửi xuống socket.
~~~

Vị trí của handler quyết định kiểu dữ liệu nó quan sát. Trước `SslHandler` ở đường inbound thường là bản mã TLS; sau `SslHandler` có thể là plaintext. Trước codec có thể là `ByteBuf`; sau codec là `HttpRequest`, `HttpContent` hoặc đối tượng giao thức. Không nên suy ra rằng một handler ghi log là an toàn chỉ vì nó nằm “gần socket” hay vì hệ thống đã bật HTTPS.

**Tình huống điển hình:** một yêu cầu `POST /login` chứa `Authorization: Bearer ...`, cookie, email và mật khẩu trong JSON. Thêm `LoggingHandler` để chẩn đoán lỗi HTTP có thể vô tình ghi cả thông tin xác thực. Thay mức log từ `INFO` sang `DEBUG` hoặc bật ghi hex dump trong sự cố cũng có thể làm thay đổi lượng dữ liệu bị lộ mà người vận hành không nhận ra.

## 3. Xác định các nguồn rò rỉ trong Netty

| Nguồn | Dữ liệu có thể lộ | Cách kiểm soát |
| --- | --- | --- |
| `LoggingHandler`, debug/wire log | ByteBuf/ByteBufHolder, hex dump; chuỗi biểu diễn thông điệp khác | Tránh ghi log giao thức tổng quát trên luồng production chứa bí mật; thay bằng sự kiện cho phép có cấu trúc |
| `ByteBuf.toString(CharsetUtil.UTF_8)`, `ByteBufUtil.prettyHexDump` | Payload rõ hoặc hex có thể khôi phục | Không chuyển toàn bộ buffer thành chuỗi để log; chỉ ghi loại sự kiện, trạng thái và độ dài nếu được phép |
| `HttpRequest.uri()`, `QueryStringDecoder`, `HttpHeaders` | Query chứa token, email, mã đặt lại mật khẩu; Authorization, Cookie, Set-Cookie | Chỉ ghi **mẫu route** đã định nghĩa; không log URI, query hoặc bản đồ headers thô |
| `FullHttpRequest`, `HttpContent`, `WebSocketFrame` | JSON, form, multipart, tin nhắn, file | Chỉ đo thông tin cần thiết (ví dụ loại thông điệp và số byte); không in nội dung |
| `toString()` của DTO/protobuf/exception | Các field nhạy cảm, thông điệp lỗi có chứa input | Không dựa vào `toString()` để “tự động” khử nhạy cảm; tạo schema log riêng |
| `Channel.remoteAddress()`, trace/span attributes | IP, địa chỉ thiết bị, định danh, tag có thông tin người dùng | Phân loại theo chính sách dữ liệu; không ghi mặc định khi không cần |
| Metric, tracing, access log, error reporter | URL đầy đủ, header, body, exception message, baggage | Lọc trước khi chuyển sang OpenTelemetry, APM hoặc hệ thống thu thập tập trung |

Với `LoggingHandler`, cấu hình `ByteBufFormat.SIMPLE` có thể giảm nội dung hex dump của **ByteBuf**, nhưng **không phải cơ chế xóa bí mật cho mọi loại thông điệp**. Handler vẫn có thể biểu diễn đối tượng khác bằng `toString()`, trong đó request HTTP có thể chứa headers. Vì vậy, không coi `SIMPLE` hay việc giảm log level là biện pháp bảo đảm chống lộ dữ liệu.

Các ví dụ **không an toàn**:

~~~java
// Mỗi dòng dưới đây đều có thể ghi bí mật ra nơi lưu log.
logger.debug("request={}", request);
logger.debug("headers={}", request.headers());
logger.debug("raw_body={}", content.toString(CharsetUtil.UTF_8));
logger.debug("payload_hex={}", ByteBufUtil.prettyHexDump(content));
logger.warn("authentication failed, token={}", authorizationHeader);

// Không bật mặc định cho traffic production có dữ liệu nhạy cảm:
pipeline.addLast("wireLog", new LoggingHandler(LogLevel.DEBUG));
~~~

Trong trường hợp bất khả kháng phải bật wire log khi điều tra sự cố, cần có phạm vi chẩn đoán cô lập, dữ liệu tổng hợp không chứa thông tin thật, thời hạn tự tắt và kiểm soát đầu ra. Chỉ “che trên dashboard” là quá muộn nếu log thô đã được lưu hoặc chuyển đi.

## 4. Chính sách che dữ liệu: quyết định trước khi viết code

**Nguyên tắc mặc định:** không đưa dữ liệu nguồn vào log rồi tìm cách xóa bằng regex; hãy quyết định trước các trường được ghi và tạo bản ghi mới từ những trường đó. Một log có thể phục vụ chẩn đoán bằng loại sự kiện, route, trạng thái, thời gian, cỡ thông điệp và mã lỗi đã chuẩn hóa.

| Nhóm dữ liệu | Ví dụ | Chính sách mặc định |
| --- | --- | --- |
| Bí mật xác thực | Password, OTP, JWT access/refresh token, API key, session cookie, private key | **Loại bỏ hoàn toàn giá trị**; nếu cần có thể log cờ `credential_present=true/false` |
| Dữ liệu cá nhân trực tiếp | Email, số điện thoại, họ tên, số giấy tờ, địa chỉ | Không log; chỉ có thể dùng biểu diễn rút gọn theo chính sách nghiệp vụ được phê duyệt |
| Định danh gián tiếp | IP, user ID, device ID, request path chứa ID | Tối thiểu hóa; dùng route template hoặc định danh giả có kiểm soát khi thật sự cần |
| Nội dung nghiệp vụ | JSON body, chat message, WebSocket payload, form, file | Không log nội dung; cân nhắc loại thông điệp, kích thước, phiên bản schema |
| Thông tin vận hành | Event name, HTTP method được chuẩn hóa, status code, latency, error code | Cho phép theo schema rõ ràng và giới hạn mức độ chi tiết |

Một số điểm dễ nhầm:

1. **Cắt ngắn** token hoặc chỉ che vài ký tự không đồng nghĩa an toàn. Token có thể vẫn bị nhận diện, tái sử dụng trong vài dạng triển khai hoặc hỗ trợ tấn công tương quan.
2. **Base64 và hex là mã hóa biểu diễn, không phải che giấu**; người nhận có thể giải mã lại.
3. **SHA-256 thuần** trên email, số điện thoại hoặc ID ít khả năng đoán có thể bị dò bằng từ điển. Nếu bắt buộc cần một định danh ổn định để tương quan, cân nhắc `HMAC-SHA-256` với khóa bí mật quản lý ngoài mã nguồn, giới hạn mục đích và thời gian sử dụng, phân tách ngữ cảnh đầu vào. HMAC vẫn là dữ liệu có thể liên kết, không đương nhiên trở thành dữ liệu vô danh.
4. **Regex chỉ là lớp phụ trợ** khi kiểm tra lại log; nó bỏ sót tên trường mới, dữ liệu lồng nhau, URL-encoding, Unicode, multipart và giao thức nhị phân. Hãy dùng schema và allowlist ngay ở nơi phát log.
5. **Cờ boolean và metadata cũng cần cân nhắc**: việc tồn tại tài khoản, trạng thái xác thực hay thời điểm hoạt động có thể nhạy cảm trong một số sản phẩm. Không đưa những cờ này vào log nếu mục đích vận hành không cần.

### Chọn các trường log tối thiểu

Một mẫu log truy cập có cấu trúc có thể là:

~~~json
{
  "event": "http_request_complete",
  "method": "POST",
  "route": "/users/{id}",
  "status": 403,
  "latency_ms": 18,
  "request_id": "generated-server-side-id",
  "error_code": "ACCESS_DENIED"
}
~~~

`route` là **mẫu route** từ bộ định tuyến, không phải đường dẫn thực tế như `/users/alice@example.com`. `request_id` được sinh hoặc xác thực bằng quy tắc chặt chẽ; không đưa thẳng một header `X-Request-ID` tùy ý do client gửi vào log. `error_code` là mã nội bộ hữu hạn, không phải `exception.getMessage()`. Nếu vẫn chưa biết mẫu route, dùng giá trị cố định `other`.

Không ghi đầy đủ `User-Agent`, `Referer`, `Host`, `Origin` hoặc một header “trông có vẻ không nhạy cảm” chỉ vì tên của nó không nằm trong danh sách bí mật: giá trị từ client có thể tự chứa email, token, chuỗi điều khiển hoặc thông tin nhận dạng.

## 5. Xây dựng handler log an toàn cho HTTP/1.1

Ví dụ dưới đây chỉ ghi ba thuộc tính đã được chuẩn hóa: phương thức, route template và việc có header Authorization hay không. `SafeHttpAuditHandler` không đọc body, không gọi `toString()` trên request, không lưu `ByteBuf` và chuyển tiếp đúng đối tượng gốc cho handler kế tiếp.

**File ví dụ: `SafeHttpAuditHandler.java`** (Java 8+, Netty 4.1 API):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpRequest;

import java.util.Objects;
import java.util.function.Consumer;

public final class SafeHttpAuditHandler extends ChannelInboundHandlerAdapter {
    // Consumer nhận duy nhất dữ liệu log đã được cho phép.
    // Production: callback phải nhanh, không chặn EventLoop.
    private final Consumer<AuditEvent> sink;

    public SafeHttpAuditHandler(Consumer<AuditEvent> sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception {
        if (msg instanceof HttpRequest) {
            HttpRequest request = (HttpRequest) msg;
            AuditEvent event = new AuditEvent(
                safeMethod(request.method()),
                routeTemplate(request.uri()),
                request.headers().contains(HttpHeaderNames.AUTHORIZATION)
            );

            // Lỗi từ hệ thống quan sát không được làm rơi message mạng.
            try {
                sink.accept(event);
            } catch (RuntimeException logFailure) {
                // Production: tăng metric audit_sink_failure bằng bộ đếm
                // không chứa dữ liệu request; không log exception message.
            }
        }

        // Không giữ reference, không release; quyền sở hữu chuyển tiếp.
        ctx.fireChannelRead(msg);
    }

    private static String safeMethod(HttpMethod method) {
        if (HttpMethod.GET.equals(method)) return "GET";
        if (HttpMethod.POST.equals(method)) return "POST";
        if (HttpMethod.PUT.equals(method)) return "PUT";
        if (HttpMethod.DELETE.equals(method)) return "DELETE";
        return "OTHER"; // Không log tên method tùy ý từ request
    }

    private static String routeTemplate(String uri) {
        // URI chỉ được đọc trong bộ định tuyến; không phát vào log.
        int q = uri.indexOf('?');
        String path = (q >= 0) ? uri.substring(0, q) : uri;

        if ("/login".equals(path)) return "/login";
        if ("/health".equals(path)) return "/health";
        if (path.startsWith("/users/")) return "/users/{id}";
        return "other"; // Unknown path: không log bản gốc
    }

    public static final class AuditEvent {
        public final String method;
        public final String route;
        public final boolean authorizationPresent;

        private AuditEvent(String method, String route, boolean authorizationPresent) {
            this.method = method;
            this.route = route;
            this.authorizationPresent = authorizationPresent;
        }

        public String toSafeLogLine() {
            return "event=http_request method=" + method
                + " route=" + route
                + " authorization_present=" + authorizationPresent;
        }
    }
}
~~~

Lắp handler **sau `HttpServerCodec`** để nhận các đối tượng HTTP đã giải mã. Ví dụ (các biến `sslCtx`, `logger` và `businessHandler` do ứng dụng cung cấp):

~~~java
pipeline.addLast("tls", sslCtx.newHandler(channel.alloc()));
pipeline.addLast("httpCodec", new HttpServerCodec());
pipeline.addLast("safeAudit", new SafeHttpAuditHandler(
    event -> logger.info("{}", event.toSafeLogLine())
));
pipeline.addLast("business", businessHandler);
~~~

Code chủ động dùng định tuyến minh họa cố định để dễ nhìn thấy ranh giới an toàn. Trong sản phẩm thực tế, lấy **route template đã match** từ router của ứng dụng sau khi router xác định tuyến; tuyệt đối không tự in fallback raw path khi match thất bại. Nếu dùng HTTP/2, handler này cần được điều chỉnh cho biểu diễn header/stream của HTTP/2. Với WebSocket hoặc protobuf, ánh xạ message sang các loại sự kiện allowlist tương ứng.

Một số lưu ý khi đưa ví dụ vào hệ thống thực:

- `Consumer` phải không chặn `EventLoop`. Tránh ghi file/HTTP đồng bộ trong handler; có thể chuyển sự kiện nhỏ đã làm sạch sang appender bất đồng bộ có hàng đợi giới hạn và metric khi bị drop.
- Không giữ `HttpRequest`, `ByteBuf` hoặc `ByteBufHolder` trong hàng đợi log. Nếu cần log số byte của payload, chỉ sao chép **con số**, sau khi xem xét giá trị chẩn đoán và yêu cầu riêng tư.
- `HttpRequest` có thể đi trước nhiều `HttpContent` khi streaming; handler chỉ ghi một sự kiện ở request head. Không dùng `Channel.attr()` như kho request ID duy nhất cho mọi request trên kết nối HTTP keep-alive hoặc có multiplexing: một channel có thể phục vụ nhiều request.
- Nếu sink lỗi, ví dụ vẫn chuyển tiếp message. Ứng dụng cần có metric riêng cho lỗi hệ thống log; đoạn `catch` không có nghĩa chấp nhận mất log audit bắt buộc mà không cảnh báo. Với audit chịu yêu cầu pháp lý, thiết kế hàng đợi bền vững và chính sách xử lý lỗi tách biệt.
- Với input do client điều khiển, chỉ đưa vào log các giá trị đã chuẩn hóa hoặc mã hóa/escape theo định dạng log. Chuỗi chứa CR/LF có thể gây *log forging* nếu được chèn trực tiếp vào log dạng dòng.

## 6. Kiểm thử chống lộ dữ liệu bằng EmbeddedChannel

Kiểm thử nên cố tình đưa một chuỗi bí mật “canary” vào **nhiều vị trí**: query, header, cookie và body. Sau đó xác nhận hệ thống log của handler không xuất hiện canary hoặc email. Đồng thời xác minh request được chuyển qua pipeline để không đánh đổi khả năng xử lý và an toàn bộ nhớ lấy việc che dữ liệu.

Ví dụ kiểm thử dùng JUnit 5 và `EmbeddedChannel`:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.util.CharsetUtil;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class SafeHttpAuditHandlerTest {
    @Test
    void doesNotLeakTokensOrPersonalData() {
        String canary = "CANARY_SECRET_NEVER_LOG_7341";
        String email = "alice@example.com";
        List<String> logLines = new ArrayList<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SafeHttpAuditHandler(event -> logLines.add(event.toSafeLogLine()))
        );

        FullHttpRequest request = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1,
            HttpMethod.POST,
            "/users/" + email + "?access_token=" + canary,
            Unpooled.copiedBuffer(
                "{\"password\":\"" + canary + "\",\"email\":\"" + email + "\"}",
                CharsetUtil.UTF_8
            )
        );
        request.headers().set(HttpHeaderNames.AUTHORIZATION, "Bearer " + canary);
        request.headers().set(HttpHeaderNames.COOKIE, "sid=" + canary);

        assertTrue(channel.writeInbound(request));
        Object forwarded = channel.readInbound();
        assertSame(request, forwarded);

        // Consumer đã nhận message nên consumer phải release một lần.
        ReferenceCountUtil.release(forwarded);
        channel.finishAndReleaseAll();

        assertEquals(1, logLines.size());
        String emitted = String.join("\n", logLines);
        assertFalse(emitted.contains(canary));
        assertFalse(emitted.contains(email));
        assertFalse(emitted.contains("Bearer"));
        assertTrue(emitted.contains("route=/users/{id}"));
        assertTrue(emitted.contains("authorization_present=true"));
    }
}
~~~

Kiểm thử trên chỉ chứng minh **sink được chèn vào handler** không nhận các dữ liệu nhạy cảm trong tình huống này. Khi tích hợp, còn phải kiểm tra cả appender thật, `LoggingHandler` của pipeline, access log, bộ thu OpenTelemetry/APM, exception reporter và log ở reverse proxy. Tăng độ bao phủ bằng request malformed, URL-encoded email/token, body lớn, frame phân mảnh, header trùng lặp, lỗi xác thực, timeout và kết nối bị hủy.

Một kiểm tra hồi quy có ích là dùng **giá trị canary riêng cho từng lớp dữ liệu** rồi tìm chúng ở đầu ra log được phép truy cập trong môi trường thử nghiệm. Nếu thấy canary, xác định vị trí phát log để sửa tận gốc; không chỉ thêm bộ lọc hiển thị ở nơi đọc log.

## 7. Thiết kế log và truy vết có kiểm soát

### Không bỏ qua các nguồn log phụ

Một request thường đi qua nhiều lớp: load balancer → proxy → Netty → auth handler → business handler → tracing exporter → hệ thống lưu log. Cùng một secret có thể xuất hiện ở query, header, exception message, tag, span attribute hoặc log của thư viện bên thứ ba. Chính sách an toàn phải bao phủ mọi điểm xuất dữ liệu, kể cả log khởi tạo kết nối và log lỗi không thuộc handler ví dụ.

Chọn **mã sự kiện hữu hạn** như `TLS_HANDSHAKE_FAILED`, `HTTP_BAD_REQUEST`, `AUTH_REJECTED` và **mã nguyên nhân đã kiểm soát** thay vì in ngoại lệ hoặc request gốc. Cần stack trace để chẩn đoán thì chỉ dùng tại nơi đã đánh giá dữ liệu ngoại lệ, giới hạn quyền truy cập và thời gian lưu. `exception.getMessage()` có thể chứa giá trị client hoặc token do thư viện nối vào chuỗi.

Để tương quan, tạo request ID hoặc trace ID độc lập với dữ liệu cá nhân. Không đưa email, access token, số điện thoại hoặc IP thô vào MDC, baggage, tên span hay nhãn metric; các nhãn này thường được hệ thống quan sát tự động thu thập và sao chép. Hạn chế cardinality bằng route template và error code cố định.

### Ẩn ở nguồn, bảo vệ trong suốt vòng đời log

1. **Tại nguồn:** chỉ tạo event từ allowlist; review các vị trí gọi logger, `toString()`, `prettyHexDump` và các handler debug.
2. **Trong vận chuyển:** TLS cho kênh gửi log, quyền của service account tối thiểu, tránh gửi sang endpoint chẩn đoán không được kiểm soát.
3. **Khi lưu trữ:** hạn chế người có quyền đọc, áp dụng thời gian lưu, phân vùng môi trường và kiểm soát export/bản sao lưu.
4. **Khi phát hiện rò rỉ:** tắt điểm phát sinh, xử lý dữ liệu đã lan truyền theo quy trình sự cố; với token còn hiệu lực cần xem xét thu hồi/rotate ngay, không chỉ sửa code.

Đừng dùng việc tăng mức log ở production như một lối tắt chẩn đoán. Thử nghiệm tải và thao tác logging phải tính tới chi phí format string, đồng bộ appender, áp lực I/O, hàng đợi bất đồng bộ và áp lực GC; những việc này đặc biệt quan trọng vì `EventLoop` không được phép bị chặn kéo dài.

## 8. Tình huống thực hành

**Bối cảnh:** sau khi triển khai, nhóm vận hành thấy tỷ lệ 401 tăng ở API `POST /login`. Trước đây hệ thống có dòng:

~~~java
logger.warn("login failed: uri={}, headers={}, body={}",
    request.uri(), request.headers(), body.toString(CharsetUtil.UTF_8));
~~~

Dòng này có thể ghi access token trong query/header, session cookie, email và mật khẩu. Cách chỉnh sửa phù hợp là lấy thông tin từ một event đã chuẩn hóa ở lớp auth và route:

~~~java
logger.warn("event=auth_rejected route={} reason={} request_id={}",
    "/login", "INVALID_CREDENTIALS", safeServerGeneratedRequestId);
~~~

`safeServerGeneratedRequestId` là biến do ứng dụng tạo và quản lý cho **từng request**, không lấy nguyên xi từ input; ví dụ thể hiện mẫu log nên có, không phải đoạn mã đầy đủ để tạo ID. Nếu muốn biết số lỗi theo endpoint, bộ đếm `auth_rejected_total{route="/login",reason="INVALID_CREDENTIALS"}` đủ để cảnh báo mà không cần email hoặc mật khẩu.

**Bài tập mở rộng:**

1. Với một server WebSocket, hãy liệt kê các chỗ có thể log `TextWebSocketFrame` hoặc `BinaryWebSocketFrame` và thiết kế schema sự kiện chỉ chứa `message_type`, `payload_size_bucket`, `close_code`.
2. Với giao thức TCP tùy biến, hãy tìm các điểm chuyển `ByteBuf` thành chuỗi, kiểm tra `ReferenceCountUtil`/`release()` và thay log dump bằng event/size/error code.
3. Viết thêm một ca `EmbeddedChannel` với query URL-encoded, header `Cookie` trùng lặp và request không trùng route. Kỳ vọng là route `other` hoặc route template đã định nghĩa, tuyệt đối không xuất hiện giá trị đầu vào.

## 9. Checklist đánh giá

- [ ] Log ở các handler Netty chỉ chứa trường từ schema allowlist; không in request/body/header/URI thô.
- [ ] Không bật `LoggingHandler` hay hex dump trên traffic thật có payload nhạy cảm; đã kiểm tra cả dạng `SIMPLE` và các object được gọi `toString()`.
- [ ] Access token, refresh token, cookie, password, OTP, API key và private key không xuất hiện trong bất kỳ sink log nào.
- [ ] Route, error code, method, trạng thái và trace ID đều được chuẩn hóa; dữ liệu client không đi thẳng vào nhãn metric, MDC hay span attribute.
- [ ] Handler chuyển tiếp message và quản lý quyền sở hữu `ByteBuf` đúng; logging không chặn `EventLoop`.
- [ ] Có test canary ở log của handler và kiểm thử tích hợp toàn đường đi log; quyền truy cập và thời gian lưu đã được giới hạn.
- [ ] Có quy trình dừng phát log sai, thu hồi token lộ và xử lý dữ liệu log đã được sao chép.

**Ghi nhớ:** khả năng quan sát tốt đến từ **sự kiện được thiết kế có chủ đích**. Khi chỉ ghi những gì cần để giải thích hành vi của hệ thống, ta vừa giữ được thông tin vận hành vừa hạn chế nguy cơ rò rỉ dữ liệu qua Netty và các dịch vụ quan sát xung quanh nó.
