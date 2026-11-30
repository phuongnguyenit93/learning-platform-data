# Xây HTTP streaming endpoint hoặc WebSocket server

## Mục tiêu thực hành

Trong bài này, bạn xây dựng một endpoint HTTP gửi dữ liệu theo từng đợt bằng Netty. Endpoint trả về luồng Server-Sent Events (SSE), gửi một sự kiện mỗi giây và kết thúc sau mười sự kiện. Qua đó, bạn thực hành cách Netty giải mã HTTP, tổ chức `ChannelPipeline`, ghi dữ liệu bất đồng bộ, quản lý vòng đời `Channel` và tạm dừng phát dữ liệu khi client đọc chậm.

Sau khi hoàn thành, bạn có thể:

- Giải thích đường đi của một HTTP request và response qua `ChannelPipeline`.
- Phân biệt HTTP streaming với WebSocket và chọn cách phù hợp cho một luồng dữ liệu.
- Tạo `HttpResponse`, ghi nhiều `HttpContent` và kết thúc response bằng `LastHttpContent`.
- Tạo `ByteBuf` đúng cách, hiểu thời điểm quyền sở hữu bộ đệm được chuyển cho Netty.
- Dùng `EventLoop` để lên lịch công việc nhẹ, xử lý backpressure và dọn tác vụ khi channel đóng.
- Kiểm thử handler bằng `EmbeddedChannel` và nhận biết những việc không được thực hiện trên EventLoop.

## 1. Chọn HTTP streaming hay WebSocket

HTTP streaming giữ một HTTP response mở và gửi nội dung thành nhiều phần. Với SSE, server gửi sự kiện một chiều tới trình duyệt theo định dạng văn bản. Trình duyệt có thể dùng `EventSource` để nhận sự kiện và tự kết nối lại khi kết nối bị ngắt.

WebSocket bắt đầu bằng HTTP handshake rồi nâng cấp kết nối thành một kênh hai chiều. Client và server đều có thể gửi frame bất cứ lúc nào. Ứng dụng phải tự thiết kế heartbeat, xử lý reconnect và giới hạn dữ liệu chờ gửi.

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Server đẩy trạng thái đơn hàng, tiến độ hoặc thông báo tới trình duyệt | SSE | Một chiều, dùng HTTP và có cơ chế reconnect ở `EventSource` |
| Client và server trao đổi liên tục, chẳng hạn chat hoặc cộng tác trực tiếp | WebSocket | Hai chiều trên cùng kết nối sau handshake |
| Trình duyệt gửi lệnh theo HTTP thông thường, server chỉ cần trả kết quả dài | HTTP streaming | Vẫn giữ ngữ nghĩa request/response của HTTP |

Trong phần chính, ta xây SSE endpoint tại `GET /events`. Phần cuối trình bày cách chuyển pipeline sang WebSocket nếu yêu cầu sản phẩm cần giao tiếp hai chiều.

## 2. Thiết kế pipeline và luồng xử lý

Server dùng một `NioEventLoopGroup` để nhận kết nối và một nhóm worker để xử lý I/O của các channel đã được chấp nhận. Mỗi channel được gắn với một EventLoop; các callback I/O của channel đó được thực thi tuần tự trên EventLoop tương ứng.

```mermaid
flowchart LR
    C[HTTP client] -->|TCP bytes| S[SocketChannel]
    S --> TLS[Tùy chọn: SslHandler]
    TLS --> CODEC[HttpServerCodec]
    CODEC --> H[SseHandler]
    H -->|HttpResponse và HttpContent| CODEC
    CODEC -->|HTTP bytes| S
    S --> C
```

Pipeline được thêm theo thứ tự inbound: TLS, HTTP codec, rồi handler nghiệp vụ. Inbound data đi từ đầu pipeline về cuối. Khi `SseHandler` gọi `ctx.writeAndFlush(...)`, outbound data đi ngược qua các handler đứng trước nó; `HttpServerCodec` mã hóa các HTTP object thành bytes trước khi gửi qua socket.

`HttpServerCodec` xử lý cả giải mã request và mã hóa response. Ta không thêm `HttpObjectAggregator` vào pipeline SSE này: aggregator ghép các phần request thành một thông điệp đầy đủ và có thể giữ lại một lượng dữ liệu lớn. Endpoint chỉ cần đọc request line và header, còn response sẽ được phát thành nhiều phần.

## 3. Tạo HTTP server

Ví dụ dùng Netty 4.1.x. Hãy dùng cùng phiên bản Netty đã được quản lý trong build của dự án; dependency tối thiểu cho HTTP codec là `netty-codec-http`.

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec-http</artifactId>
    <version>${netty.version}</version>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
    <version>${netty.version}</version>
</dependency>
```

Các đoạn Java bên dưới dùng những import Netty chính sau; test dùng JUnit 5:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.codec.http.websocketx.*;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.util.CharsetUtil;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
```

Tạo server với một boss group nhận kết nối và một worker group phục vụ các channel:

```java
public final class SseServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        ChannelPipeline pipeline = channel.pipeline();
                        pipeline.addLast("http", new HttpServerCodec());
                        pipeline.addLast("sse", new SseHandler());
                    }
                });

            Channel serverChannel = bootstrap.bind(8080).sync().channel();
            System.out.println("SSE server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

`bind(...).sync()` chờ thao tác bind hoàn tất trong luồng khởi động server. Không đưa thao tác chờ kiểu này vào handler đang chạy trên EventLoop. Khi server dừng, hai group được shutdown để giải phóng thread và tài nguyên.

## 4. Viết handler phát SSE

SSE yêu cầu response có content type `text/event-stream`. Mỗi sự kiện kết thúc bằng một dòng trống. Trong ví dụ này, mỗi sự kiện có `id`, `event` và `data`; HTTP response dùng transfer encoding dạng chunked vì tổng kích thước response chưa biết trước.

```java
public final class SseHandler extends SimpleChannelInboundHandler<HttpObject> {
    private static final int MAX_EVENTS = 10;

    private boolean streaming;
    private boolean waitingForWritable;
    private int sentEvents;
    private ScheduledFuture<?> nextWrite;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, HttpObject message) {
        if (!(message instanceof HttpRequest)) {
            // HttpContent của request được SimpleChannelInboundHandler tự giải phóng.
            return;
        }
        HttpRequest request = (HttpRequest) message;

        if (!request.decoderResult().isSuccess()) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        if (streaming) {
            // Một response streaming đang mở; không nhận request thứ hai trên channel này.
            ctx.close();
            return;
        }

        if (!HttpMethod.GET.equals(request.method())) {
            reject(ctx, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }

        if (!"/events".equals(request.uri())) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }

        if (HttpUtil.getContentLength(request, 0) > 0
                || HttpUtil.isTransferEncodingChunked(request)) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        streaming = true;
        HttpResponse response = new DefaultHttpResponse(
            HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
        response.headers().set(HttpHeaderNames.CONTENT_TYPE,
            "text/event-stream; charset=UTF-8");
        response.headers().set(HttpHeaderNames.CACHE_CONTROL, "no-cache");
        response.headers().set("X-Accel-Buffering", "no");
        HttpUtil.setTransferEncodingChunked(response, true);
        // Demo hữu hạn: đóng kết nối sau event cuối.
        HttpUtil.setKeepAlive(response, false);

        ctx.writeAndFlush(response).addListener(future -> {
            if (future.isSuccess()) {
                writeNextEvent(ctx);
            } else {
                ctx.close();
            }
        });
    }

    private void writeNextEvent(ChannelHandlerContext ctx) {
        if (!streaming || !ctx.channel().isActive()) {
            return;
        }

        if (!ctx.channel().isWritable()) {
            // Đợi outbound buffer giảm xuống dưới ngưỡng low water mark.
            waitingForWritable = true;
            return;
        }

        waitingForWritable = false;
        int eventId = ++sentEvents;
        String event = "id: " + eventId
            + "\nevent: tick"
            + "\ndata: Netty event " + eventId
            + "\n\n";

        ChannelFuture chunkFuture = ctx.writeAndFlush(
            new DefaultHttpContent(
                Unpooled.copiedBuffer(event, CharsetUtil.UTF_8)));

        if (eventId == MAX_EVENTS) {
            chunkFuture.addListener(future -> {
                if (future.isSuccess()) {
                    ctx.writeAndFlush(LastHttpContent.EMPTY_LAST_CONTENT)
                        .addListener(ChannelFutureListener.CLOSE);
                } else {
                    ctx.close();
                }
            });
            return;
        }

        chunkFuture.addListener(future -> {
            if (!future.isSuccess()) {
                streaming = false;
                ctx.close();
                return;
            }
            if (streaming && ctx.channel().isActive()) {
                nextWrite = ctx.executor().schedule(() -> {
                    nextWrite = null;
                    writeNextEvent(ctx);
                }, 1, TimeUnit.SECONDS);
            }
        });
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable() && waitingForWritable) {
            waitingForWritable = false;
            writeNextEvent(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        streaming = false;
        if (nextWrite != null) {
            nextWrite.cancel(false);
            nextWrite = null;
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        streaming = false;
        if (nextWrite != null) {
            nextWrite.cancel(false);
            nextWrite = null;
        }
        ctx.close();
    }

    private static void reject(ChannelHandlerContext ctx,
                               HttpResponseStatus status) {
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status);
        HttpUtil.setContentLength(response, 0);
        HttpUtil.setKeepAlive(response, false);
        if (HttpResponseStatus.METHOD_NOT_ALLOWED.equals(status)) {
            response.headers().set("Allow", HttpMethod.GET.name());
        }
        ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
    }
}
```

### Những điểm cần hiểu trong handler

**Response được gửi thành nhiều phần.** `DefaultHttpResponse` gửi status và header. Mỗi `DefaultHttpContent` mang một phần nội dung. `LastHttpContent.EMPTY_LAST_CONTENT` báo rằng response đã kết thúc; nếu bỏ qua phần kết thúc này, client có thể tiếp tục chờ dữ liệu và kết nối không hoàn tất đúng giao thức.

**Ranh giới HTTP chunk không phải ranh giới SSE event.** Một HTTP chunk có thể chứa một hoặc nhiều phần dữ liệu ứng dụng. Client phân tích SSE dựa trên các dòng và dòng trống trong payload, không dựa vào cách HTTP chia chunk trên wire.

**Không chặn EventLoop.** `ctx.executor().schedule(...)` lên lịch phát sự kiện nhẹ trên EventLoop của channel. Không dùng `Thread.sleep`, truy vấn database đồng bộ, đọc file lớn, gọi HTTP đồng bộ hoặc chạy vòng lặp tính toán dài trong handler. Những việc tốn thời gian cần chuyển sang executor có giới hạn; khi có kết quả, đưa thao tác ghi trở lại EventLoop bằng `ctx.executor().execute(...)` và kiểm tra channel còn hoạt động.

**Tôn trọng quyền sở hữu ByteBuf.** `Unpooled.copiedBuffer(...)` tạo một buffer mới. Khi truyền `DefaultHttpContent` vào `writeAndFlush`, quyền sở hữu message được chuyển cho pipeline Netty; handler không được tự giải phóng buffer đó sau khi ghi. Với inbound message được xử lý bởi `SimpleChannelInboundHandler`, Netty tự release message sau `channelRead0`. Nếu cần giữ một inbound `ByteBuf` để dùng sau callback, phải `retain()` đúng lúc và `release()` khi hoàn tất.

**Backpressure được kiểm tra trước khi tạo chunk tiếp theo.** `Channel.isWritable()` phản ánh trạng thái outbound buffer so với write buffer watermarks. Khi channel không writable, handler tạm dừng phát; `channelWritabilityChanged` tiếp tục khi buffer giảm xuống dưới ngưỡng cho phép. Điều này giúp tránh tiếp tục đẩy dữ liệu vào một kết nối đang đọc chậm. Với hệ thống thực tế, hãy bổ sung giới hạn thời gian chờ, giới hạn số dữ liệu đang chờ, chính sách bỏ/coalesce sự kiện cũ và metric cho client chậm.

**Tác vụ phải kết thúc cùng channel.** Scheduled task được hủy trong `channelInactive` và `exceptionCaught`. Nếu không dọn tác vụ, nó có thể tiếp tục giữ tham chiếu tới handler hoặc channel sau khi client đã ngắt kết nối.

## 5. Chạy và quan sát endpoint

Khởi động `SseServer`, sau đó mở terminal khác và chạy:

```bash
curl -i -N http://localhost:8080/events
```

`-N` yêu cầu curl không buffer output ở phía client. Bạn sẽ nhận được response `200 OK`, content type `text/event-stream` và mười sự kiện cách nhau khoảng một giây. Sau sự kiện cuối, server gửi `LastHttpContent` rồi đóng kết nối.

Trong trình duyệt, có thể kiểm tra bằng:

```javascript
const source = new EventSource("http://localhost:8080/events");

source.addEventListener("tick", (event) => {
  console.log(event.lastEventId, event.data);
});

source.onerror = (error) => {
  console.log("SSE connection state:", source.readyState, error);
};
```

`EventSource` tự thử kết nối lại khi stream kết thúc hoặc bị ngắt. Ví dụ server hiện tại luôn bắt đầu lại từ event id `1`; để khôi phục đúng vị trí, ứng dụng cần đọc header `Last-Event-ID` và phát tiếp từ event tương ứng. Khi triển khai sau reverse proxy, kiểm tra proxy có buffer response hay áp dụng idle timeout quá ngắn không. Header `X-Accel-Buffering: no` hỗ trợ tắt buffering trên Nginx khi cấu hình cho phép.

Endpoint minh họa dùng HTTP/1.1 và chunked transfer encoding. Với HTTP/2, không gửi header `Transfer-Encoding: chunked`; cần dùng codec/frame API HTTP/2 phù hợp. TLS cũng cần được cấu hình ở pipeline trước HTTP codec.

## 6. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa message vào pipeline và đọc outbound message mà không cần mở socket thật. Có thể kiểm tra status, header chunked và chunk đầu tiên:

```java
class SseHandlerTest {
    @Test
    void streamsEventsForEventsRoute() {
        EmbeddedChannel channel = new EmbeddedChannel(new SseHandler());

        channel.writeInbound(new DefaultHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/events"));

        HttpResponse response = channel.readOutbound();
        assertEquals(HttpResponseStatus.OK, response.status());
        assertEquals("chunked", response.headers().get(
            HttpHeaderNames.TRANSFER_ENCODING));

        HttpContent firstChunk = channel.readOutbound();
        assertTrue(firstChunk.content().toString(CharsetUtil.UTF_8)
            .contains("event: tick"));
        firstChunk.release();

        channel.finishAndReleaseAll();
    }

    @Test
    void rejectsUnknownRoute() {
        EmbeddedChannel channel = new EmbeddedChannel(new SseHandler());

        channel.writeInbound(new DefaultHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/missing"));

        FullHttpResponse response = channel.readOutbound();
        assertEquals(HttpResponseStatus.NOT_FOUND, response.status());
        response.release();

        channel.finishAndReleaseAll();
    }
}
```

Trong test đầu, `EmbeddedChannel` chạy listener ghi header và chunk đầu tiên ngay trong pipeline; scheduled task cho chunk tiếp theo chưa đến hạn. Test giải phóng chunk đã đọc và gọi `finishAndReleaseAll()` để dọn các message còn lại. Khi mở rộng test backpressure hoặc lịch phát, dùng khả năng điều khiển thời gian/tác vụ của phiên bản Netty đang dùng hoặc tách bộ phát sự kiện thành thành phần có thể kiểm soát trong test.

Ngoài unit test, nên kiểm tra thủ công các tình huống sau:

- Client ngắt kết nối giữa chừng: scheduled task phải bị hủy và không còn ghi lên channel đã đóng.
- Client đọc chậm: handler ngừng phát khi channel không writable và tiếp tục khi channel writable trở lại.
- Request sai method, sai path hoặc có body: server trả status phù hợp và đóng kết nối.
- Nhiều client đồng thời: mỗi client có trạng thái phát riêng; một client chậm không được làm nghẽn EventLoop của các client khác.

## 7. Bật TLS cho HTTP streaming

Với HTTPS, tạo `SslContext` một lần khi khởi động server rồi thêm `SslHandler` trước `HttpServerCodec`:

```java
SslContext sslContext = SslContextBuilder
    .forServer(certificateFile, privateKeyFile)
    .build();

// Trong ChannelInitializer:
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("sse", new SseHandler());
```

`SslHandler` giải mã TLS trước khi bytes tới HTTP codec và mã hóa response trước khi dữ liệu ra socket. Đường dẫn certificate và private key phải đến từ cấu hình triển khai an toàn. Không tạo `SslContext` mới cho từng kết nối; việc khởi tạo context tốn tài nguyên và nên được thực hiện một lần rồi tái sử dụng.

## 8. Biến thể WebSocket server

Nếu client cần gửi và nhận dữ liệu liên tục, có thể dùng WebSocket. Pipeline cần gom HTTP handshake thành `FullHttpRequest` trước khi xử lý upgrade. `HttpObjectAggregator` trong ví dụ được giới hạn ở 64 KiB để tránh gom request không giới hạn.

```java
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("http-aggregate", new HttpObjectAggregator(64 * 1024));
pipeline.addLast("websocket", new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast("frames", new SimpleChannelInboundHandler<WebSocketFrame>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame = (TextWebSocketFrame) frame;
            ctx.writeAndFlush(new TextWebSocketFrame("echo: " + textFrame.text()));
        }
    }
});
```

`WebSocketServerProtocolHandler` thực hiện handshake và xử lý các frame điều khiển theo giao thức. Handler phía sau xử lý frame dữ liệu, ở đây chỉ echo text frame. Do dùng `SimpleChannelInboundHandler`, frame inbound được tự động release sau callback. Nếu cần chuyển nội dung của một frame sang tác vụ bất đồng bộ, phải retain phần dữ liệu cần giữ và release sau khi tác vụ hoàn tất.

Client thử nghiệm trong trình duyệt:

```javascript
const socket = new WebSocket("ws://localhost:8080/ws");

socket.addEventListener("open", () => socket.send("hello Netty"));
socket.addEventListener("message", (event) => console.log(event.data));
```

Khi triển khai qua TLS, dùng `wss://` và đặt `SslHandler` trước `HttpServerCodec`, giống pipeline HTTPS. Với WebSocket thực tế, cần xác thực ở handshake, giới hạn kích thước frame, đặt idle timeout, theo dõi ping/pong và xử lý reconnect ở client. Không gửi dữ liệu không giới hạn khi channel không writable.

## 9. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Client nhận header nhưng không nhận event | Handler chưa gọi `writeAndFlush`, task chưa được lên lịch hoặc channel đã đóng | Kiểm tra future của lần ghi header, `channelActive`, `channelInactive` và scheduled task |
| Client chờ mãi dù server đã gửi dữ liệu | Thiếu `LastHttpContent`, proxy buffer response hoặc response chưa flush | Kiểm tra phần kết thúc response, dùng `curl -N` và kiểm tra cấu hình proxy |
| Bộ nhớ tăng khi client đọc chậm | Producer tiếp tục ghi vào outbound buffer hoặc queue ứng dụng không có giới hạn | Theo dõi `channel.isWritable()`, watermarks và số byte đang chờ |
| `IllegalReferenceCountException` | Buffer đã release nhưng vẫn được đọc/ghi, hoặc retain mà không release | Xác định nơi chuyển quyền sở hữu; kiểm tra từng nhánh retain/release |
| EventLoop bị trễ trên nhiều kết nối | Handler đang block hoặc thực hiện công việc CPU nặng | Lấy thread dump, đo thời gian handler và chuyển tác vụ chậm sang executor có giới hạn |
| WebSocket handshake thất bại | Sai path, thiếu aggregator, proxy không chuyển tiếp Upgrade hoặc sai TLS scheme | Kiểm tra HTTP status handshake, header Upgrade và cấu hình proxy |

## 10. Bài tập mở rộng và tiêu chí hoàn thành

1. Thay dữ liệu mẫu bằng sự kiện trạng thái đơn hàng; mỗi sự kiện có `id` ổn định và payload JSON.
2. Đọc `Last-Event-ID` để tiếp tục stream từ sự kiện kế tiếp sau reconnect.
3. Thêm giới hạn thời gian cho một client không trở lại trạng thái writable; đóng channel khi vượt giới hạn.
4. Đặt `WriteBufferWaterMark` tường minh và quan sát thời điểm `channelWritabilityChanged` được gọi.
5. Viết test cho request sai method, request có body, client disconnect và việc hủy scheduled task.
6. Bật TLS, sau đó xác minh client kết nối qua HTTPS.
7. Nếu chọn WebSocket, bổ sung broadcast tới nhiều client, ping/pong, xác thực handshake và giới hạn frame.

Bài thực hành đạt yêu cầu khi server phục vụ đúng route, gửi được nhiều event theo thời gian, kết thúc response hợp lệ, dọn scheduled task khi channel đóng, tôn trọng trạng thái writable và có kiểm thử `EmbeddedChannel` cho luồng thành công lẫn request không hợp lệ. Người học cần giải thích được vì sao handler không block EventLoop và ai chịu trách nhiệm release mỗi `ByteBuf` trong các đường đi đã triển khai.
