# WebSocketServerProtocolHandler và WebSocketClientProtocolHandler trong Netty

WebSocket cho phép client và server trao đổi các thông điệp hai chiều trên một kết nối tồn tại lâu. Khi chạy theo cách phổ biến với HTTP/1.1, kết nối bắt đầu là TCP (hoặc TLS trên TCP), sau đó thực hiện một **HTTP Upgrade handshake**. Chỉ khi handshake thành công, hai bên mới trao đổi **WebSocket frames** thay vì HTTP requests/responses thông thường.

Netty cung cấp hai handler giúp ứng dụng quản lý phần giao thức này:

- `WebSocketServerProtocolHandler`: nhận và xử lý HTTP Upgrade trên server, thương lượng subprotocol/extension theo cấu hình, lắp bộ xử lý frame và xử lý một số control frames.
- `WebSocketClientProtocolHandler`: gửi yêu cầu Upgrade từ client, kiểm tra handshake response và phát sự kiện handshake thành công/thất bại để ứng dụng biết khi nào có thể gửi frame.

Cả hai handler **không phải business handler**: chúng không tự triển khai chat, authentication, phát thông điệp vào room, giới hạn số message đang chờ hoặc bảo đảm ứng dụng xử lý được message. Những việc đó phải được thiết kế thêm trong pipeline, theo đúng ownership của `ByteBuf` và không chặn `EventLoop`.

Bài thuộc chương **WebSocket** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn event loop. Đề bài của bài học là **WebSocketServerProtocolHandler và WebSocketClientProtocolHandler**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TCP connect, TLS handshake, HTTP Upgrade và WebSocket handshake complete.
2. Giải thích vai trò của `WebSocketServerProtocolHandler` và `WebSocketClientProtocolHandler` trong pipeline Netty 4.x.
3. Đọc đúng yêu cầu `GET /ws` với `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Key` và `Sec-WebSocket-Version: 13`.
4. Biết ý nghĩa status `101 Switching Protocols` và `Sec-WebSocket-Accept` trong RFC 6455.
5. Cấu hình server pipeline có `HttpServerCodec`, `HttpObjectAggregator`, WebSocket server protocol handler, UTF-8 validator, frame aggregator và business handler.
6. Xử lý sự kiện `WebSocketServerProtocolHandler.HandshakeComplete` trước khi phát thông điệp ứng dụng.
7. Cấu hình client với `HttpClientCodec`, `WebSocketClientProtocolHandler` và theo dõi `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
8. Phân biệt `TextWebSocketFrame`, `BinaryWebSocketFrame`, `ContinuationWebSocketFrame`, `PingWebSocketFrame`, `PongWebSocketFrame` và `CloseWebSocketFrame`.
9. Hiểu masking, message fragmentation, control frames, UTF-8 validation, subprotocol và compression extension.
10. Quản lý close handshake, ping/pong, heartbeat timeout và lỗi bất đồng bộ.
11. Áp dụng TLS `wss://`, Origin checking, session authentication và giới hạn kích thước/bộ nhớ.
12. Giữ đúng `ByteBuf` ownership khi đọc frame, broadcast hoặc offload message.
13. Kiểm thử business handler, fragmentation, handshake events và HTTP Upgrade bằng `EmbeddedChannel`.
14. Nhận diện giới hạn của HTTP/1.1 Upgrade khi triển khai HTTP/2 WebSocket, reverse proxy hoặc connection pool.

**Kiến thức nền:** Java 11+, TCP, HTTP/1.1, `ChannelPipeline`, `EventLoop`, `ChannelFuture`, `ByteBuf`, Netty 4.1 và JUnit 5.

## 2. WebSocket khác HTTP request/response thế nào?

HTTP/1.1 thông thường có mô hình request rồi response. WebSocket khởi đầu bằng HTTP handshake, nhưng sau khi Upgrade thành công, cả hai phía có thể chủ động gửi messages qua cùng một connection.

| Đặc điểm | HTTP/1.1 thông thường | WebSocket trên HTTP/1.1 |
| --- | --- | --- |
| Thiết lập | TCP/TLS rồi HTTP request | TCP/TLS, HTTP Upgrade handshake |
| Định dạng sau thiết lập | HTTP requests/responses | WebSocket binary frames |
| Chiều truyền thông điệp | Thường request/response | Song công, hai bên có thể chủ động gửi |
| Đơn vị | HTTP message/body | WebSocket message chia thành một hoặc nhiều frames |
| Kết thúc | HTTP connection close/keep-alive | Close frame handshake rồi đóng transport |
| Keepalive ứng dụng | HTTP heartbeat/request | Ping/Pong control frames hoặc heartbeat ở tầng ứng dụng |
| ByteBuf ownership | HTTP content/full request | WebSocket frames và payload ByteBuf |

**Không** tiếp tục gọi `ctx.writeAndFlush(new DefaultFullHttpResponse(...))` sau khi Channel đã nâng cấp sang WebSocket, trừ khi đang chủ động xử lý một đường HTTP khác trước handshake. Sau Upgrade, response nghiệp vụ nên là `WebSocketFrame` hoặc abstraction message phù hợp.

### 2.1. Sơ đồ đường đi

~~~mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    C->>S: TCP connect
    Note over C,S: TLS handshake nếu wss://
    C->>S: GET /ws HTTP/1.1 + Upgrade headers
    S-->>C: 101 Switching Protocols + Sec-WebSocket-Accept
    Note over C,S: WebSocket handshake complete
    C->>S: Masked Text frame "hello"
    S-->>C: Unmasked Text frame "echo:hello"
    C->>S: Ping frame
    S-->>C: Pong frame
    C->>S: Close frame (1000)
    S-->>C: Close frame
    Note over C,S: Transport close
~~~

## 3. HTTP/1.1 Upgrade handshake theo RFC 6455

Một client RFC 6455 điển hình gửi:

~~~http
GET /ws HTTP/1.1
Host: localhost:9000
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Để nhìn raw bytes, mỗi dòng kết thúc bằng `\r\n` và có một dòng trống sau headers. Server chấp nhận handshake sẽ phản hồi dạng:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

Giá trị `Sec-WebSocket-Accept` ví dụ xuất phát từ nonce `Sec-WebSocket-Key` theo thuật toán trong RFC 6455. **Đó là bước kiểm tra WebSocket handshake, không phải xác thực người dùng**; nó không thay thế TLS, cookie/session validation hoặc authorization.

### 3.1. Ý nghĩa các thành phần

| Thành phần | Vai trò |
| --- | --- |
| HTTP `GET` | Phương thức bắt đầu handshake WebSocket theo HTTP/1.1 |
| Request target `/ws` | Endpoint mà server cho phép nâng cấp |
| `Upgrade: websocket` | Đề nghị chuyển sang WebSocket |
| `Connection: Upgrade` | Chỉ rõ Upgrade là connection-level option của HTTP/1.1 |
| `Sec-WebSocket-Key` | Nonce ngẫu nhiên phía client phục vụ handshake |
| `Sec-WebSocket-Version: 13` | Phiên bản giao thức được RFC 6455 chuẩn hóa |
| `101 Switching Protocols` | Server đồng ý nâng cấp |
| `Sec-WebSocket-Accept` | Chứng minh server nhận biết quy tắc handshake |
| `Sec-WebSocket-Protocol` | Subprotocol được thương lượng, nếu có |
| `Sec-WebSocket-Extensions` | Các extension được thương lượng, nếu có |

**Một response HTTP 200 không phải WebSocket handshake thành công.** Client phải kiểm tra status và các headers thích hợp; `WebSocketClientProtocolHandler` xử lý phần này.

### 3.2. Những trạng thái cần tách riêng

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TCP_ACTIVE: transport connected
    CONNECTING --> FAILED: connect failure
    TCP_ACTIVE --> TLS_HANDSHAKING: wss
    TCP_ACTIVE --> WS_HANDSHAKING: ws
    TLS_HANDSHAKING --> WS_HANDSHAKING: TLS success
    TLS_HANDSHAKING --> FAILED: TLS/cert failure
    WS_HANDSHAKING --> OPEN: HTTP 101 validated
    WS_HANDSHAKING --> FAILED: bad response/timeout
    OPEN --> CLOSING: Close frame sent/received
    OPEN --> FAILED: channel exception/unrecoverable error
    CLOSING --> CLOSED: close handshake/transport close
    FAILED --> CLOSED: cleanup
~~~

`channelActive` chỉ phản ánh transport. **Không gửi `TextWebSocketFrame` từ client ngay trong `channelActive` nếu WebSocket Upgrade chưa hoàn tất**. Nơi đúng để gửi business frame là sau sự kiện client handshake complete.

## 4. Vai trò hai protocol handlers

### 4.1. WebSocketServerProtocolHandler

Trách nhiệm ở server:

- Nhận HTTP Upgrade request cho đường dẫn WebSocket được cấu hình.
- Dùng WebSocket handshaker của Netty cho phiên bản protocol phù hợp.
- Tạo HTTP response handshake và nâng cấp connection.
- Cung cấp frame codec cho WebSocket.
- Phát lifecycle event khi handshake thành công.
- Xử lý một số control frames (ví dụ Ping/Pong/Close) theo contract và cấu hình.

Nó **không tự** định tuyến tất cả HTTP endpoints, kiểm tra quyền join chat room, parse JSON schema nghiệp vụ hoặc broadcast messages.

### 4.2. WebSocketClientProtocolHandler

Trách nhiệm ở client:

- Khởi tạo HTTP Upgrade request sau khi transport sẵn sàng.
- Kiểm tra handshake response phù hợp với yêu cầu đã gửi.
- Phát các sự kiện lifecycle để ứng dụng biết lúc nào kết nối WebSocket usable.
- Cung cấp đường xử lý WebSocket frames sau handshake.
- Hỗ trợ các tùy chọn như subprotocol, extensions, max frame payload và handshake timeout.

Nó **không tự** retry connect, tạo authentication token, lưu queued messages hoặc hoàn tất một business RPC future khi server trả data.

### 4.3. So sánh nhanh

| Câu hỏi | Server handler | Client handler |
| --- | --- | --- |
| Bên nào nhận Upgrade HTTP request? | Server | — |
| Bên nào gửi Upgrade HTTP request? | — | Client |
| Sự kiện handshake hoàn tất | `WebSocketServerProtocolHandler.HandshakeComplete` | `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE` |
| Đường dẫn | `websocketPath` (ví dụ `/ws`) | `webSocketUri` (ví dụ `ws://localhost:9000/ws`) |
| Xử lý frame sau handshake | Handler ứng dụng phía sau | Handler ứng dụng phía sau |
| Tự xác thực business user? | Không | Không |
| Tự thực hiện heartbeat theo SLA? | Không | Không |
| Tự giải quyết outbound queue/broadcast backpressure? | Không | Không |

## 5. Server pipeline: từ HTTP sang WebSocket

Một cấu hình phổ biến:

~~~text
Inbound bytes
     |
     v
HttpServerCodec
     |
     v
HttpObjectAggregator(8192)
     |
     v
WebSocketServerProtocolHandler("/ws")
     |
     v
Utf8FrameValidator
     |
     v
WebSocketFrameAggregator(65536)
     |
     v
TextEchoHandler
     |
     v
HttpFallbackHandler (cho request HTTP không upgrade)
~~~

### 5.1. Tại sao cần HttpServerCodec?

`HttpServerCodec` giải mã HTTP request đầu tiên để WebSocket server protocol handler nhìn thấy handshake HTTP. Trong cùng handler codec, chiều outbound ban đầu có thể encode HTTP 101 response. Sau Upgrade, Netty chuyển sang xử lý WebSocket frames.

### 5.2. HttpObjectAggregator làm gì?

`HttpObjectAggregator` giúp cung cấp một `FullHttpRequest` cho phần HTTP handshake. Hạn mức `8192` ở ví dụ là **giới hạn HTTP body** được aggregate, không phải giới hạn WebSocket message. WebSocket messages sau Upgrade cần giới hạn riêng.

Một số pipeline/constructor Netty hỗ trợ các cấu hình handshake khác, nhưng quy tắc quan trọng là handler giao thức WebSocket phải nhận HTTP objects hợp lệ, không nhận raw bytes rồi tự đoán headers.

### 5.3. WebSocketFrameAggregator khác HttpObjectAggregator

| Handler | Ghép dữ liệu gì? | Áp dụng khi nào? |
| --- | --- | --- |
| `HttpObjectAggregator` | HTTP headers + HttpContent → FullHttpRequest | Trước WebSocket Upgrade |
| `WebSocketFrameAggregator` | Các fragment Text/Binary/Continuation → message hoàn chỉnh | Sau WebSocket Upgrade |
| `Utf8FrameValidator` | Kiểm tra UTF-8 của text messages, kể cả fragment | Trên WebSocket frame path |

Đặt `WebSocketFrameAggregator` sau protocol handler và trước application handler nếu business muốn nhận message text/binary hoàn chỉnh. Nếu làm streaming WebSocket fragments, bỏ aggregator và tự quản lý state/giới hạn memory.

### 5.4. Đừng đặt HttpServerCodec và WebSocketFrameAggregator thay thế nhau

`HttpServerCodec` đọc HTTP trên wire trước Upgrade. `WebSocketFrameAggregator` nhận **WebSocketFrame objects**, không hiểu HTTP raw bytes. Chỉ thêm frame aggregator không tạo handshake, và chỉ thêm HTTP codec không decode payload WebSocket sau Upgrade.

## 6. WebSocket frames: không phải một byte stream tự do

WebSocket truyền **frames**, một message có thể nằm trong một hoặc nhiều frames.

| Loại frame Netty | Chức năng | Ghi chú |
| --- | --- | --- |
| `TextWebSocketFrame` | Message text UTF-8 | Có thể bị fragment |
| `BinaryWebSocketFrame` | Message binary | Payload cần protocol schema riêng |
| `ContinuationWebSocketFrame` | Fragment nối tiếp message | Không tự decode từng fragment như message hoàn chỉnh |
| `PingWebSocketFrame` | Control frame liveness | Peer trả Pong theo protocol |
| `PongWebSocketFrame` | Phản hồi Ping | Có thể được protocol handler tiêu thụ |
| `CloseWebSocketFrame` | Đề nghị đóng WebSocket | Chứa status code/reason nếu có |

### 6.1. Frame và message khác nhau

~~~text
Message: "Hello Netty"

Frame #1: TextWebSocketFrame(final=false, "Hello ")
Frame #2: ContinuationWebSocketFrame(final=true, "Netty")

WebSocketFrameAggregator:
  -> TextWebSocketFrame(final=true, "Hello Netty")
~~~

Một text message có thể gồm nhiều frames; một TCP read cũng có thể chỉ chứa một phần frame, hoặc chứa nhiều frames. Netty frame decoder xử lý wire framing, còn frame aggregator xử lý **message fragmentation**.

### 6.2. Control frames

Ping, Pong và Close là **control frames**; chúng không được fragment theo RFC 6455, có giới hạn payload riêng (tối đa 125 byte cho control payload). Ping có thể xen giữa fragments của một data message. Vì vậy business handler xử lý fragmentation không được bỏ qua control flow hoặc giả định các fragments luôn đến liền nhau không gián đoạn.

### 6.3. Masking

WebSocket RFC 6455 yêu cầu client → server frames được **mask**, server → client frames không mask theo protocol thông thường. Masking không phải encryption hoặc authentication. Netty frame codecs xử lý việc này sau khi handshake; ứng dụng **không tự XOR payload**.

Nếu test viết `new TextWebSocketFrame("hello")` trực tiếp vào `EmbeddedChannel` ở object-level, bạn đang kiểm tra business frame handler chứ **không kiểm tra masking trên wire**. Để kiểm tra mask/unmask, cần test đi qua WebSocket frame encoder/decoder hoặc socket thật.

## 7. Server Netty hoàn chỉnh: WebSocket echo endpoint

Ví dụ dưới đây lắng nghe `ws://127.0.0.1:9000/ws`, nhận text message rồi phản hồi `echo:<message>`. Bài chọn loopback plaintext để dễ thực hành, không phải khuyến nghị triển khai trên Internet. Trong môi trường thật dùng `wss://` và authentication/origin policy.

### 7.1. ServerTextHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

public final class ServerTextHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final int MAX_TEXT_BYTES = 16 * 1024;
    private boolean handshakeComplete;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {

        if (event instanceof
                WebSocketServerProtocolHandler.HandshakeComplete) {

            WebSocketServerProtocolHandler.HandshakeComplete done =
                (WebSocketServerProtocolHandler.HandshakeComplete) event;

            // Event này đến sau handshake WebSocket thành công.
            handshakeComplete = true;

            // Chỉ log metadata được kiểm soát.
            // Không log cookies, Authorization hoặc raw payload.
            System.out.println(
                "WebSocket OPEN, uri=" + done.requestUri());
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!handshakeComplete) {
            ctx.close();
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame =
                (TextWebSocketFrame) frame;

            if (textFrame.content().readableBytes()
                    > MAX_TEXT_BYTES) {
                ctx.writeAndFlush(
                    new CloseWebSocketFrame(
                        1009, "message too large"))
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            String text = textFrame.text();

            ctx.writeAndFlush(
                new TextWebSocketFrame("echo:" + text))
                .addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame) {
            // Protocol handler thường xử lý Ping và,
            // tùy cấu hình, bỏ qua Pong trước khi đến đây.
            return;
        }

        // Demo chỉ hỗ trợ text messages.
        ctx.writeAndFlush(
            new CloseWebSocketFrame(1003, "text only"))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: phân loại lỗi, metric và log có giới hạn.
        ctx.close();
    }
}
~~~

**Tại sao handler chỉ gửi text response sau HandshakeComplete?** Vì `channelActive` có thể đã xảy ra khi TCP vừa kết nối nhưng WebSocket HTTP Upgrade vẫn chưa thành công. Application state cần đi theo sự kiện protocol, không dựa vào `ctx.channel().isActive()`.

**Tại sao không tự release frame?** `SimpleChannelInboundHandler<WebSocketFrame>` mặc định auto-release inbound frame sau `channelRead0`. Nếu tự `frame.release()` thêm có thể double-release. Outbound `TextWebSocketFrame` mới được Netty pipeline quản lý sau `writeAndFlush`.

### 7.2. HttpFallbackHandler.java

Nếu cùng server pipeline cần xử lý những HTTP requests không khớp `/ws`, bổ sung fallback handler ở cuối. Demo trả HTTP 404 cho non-WebSocket path; một REST app thật có thể có router riêng.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;

import java.nio.charset.StandardCharsets;

public final class HttpFallbackHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        FullHttpResponse response =
            new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                HttpResponseStatus.NOT_FOUND,
                Unpooled.copiedBuffer(
                    "not found\n", StandardCharsets.UTF_8));

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");

        HttpUtil.setContentLength(
            response, response.content().readableBytes());

        ctx.writeAndFlush(response)
            .addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

Không xây dựng authorization theo giả định “mọi request không đi qua router HTTP sẽ an toàn vì WebSocket protocol handler đã đứng trước”. Nếu server có endpoint HTTP và WebSocket trên cùng port, **thứ tự middleware/auth/routing** cần được thiết kế và kiểm thử cho cả hai đường.

### 7.3. WebSocketEchoServer.java

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.*;

public final class WebSocketEchoServer {

    private static final int MAX_FRAME_BYTES = 64 * 1024;
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("http-aggregate",
                                    new HttpObjectAggregator(8192))
                                .addLast("ws-protocol",
                                    new WebSocketServerProtocolHandler(
                                        "/ws", null, false,
                                        MAX_FRAME_BYTES))
                                .addLast("utf8",
                                    new Utf8FrameValidator())
                                .addLast("ws-aggregate",
                                    new WebSocketFrameAggregator(
                                        MAX_MESSAGE_BYTES))
                                .addLast("business",
                                    new ServerTextHandler())
                                .addLast("http-fallback",
                                    new HttpFallbackHandler());
                        }
                    });

            Channel listener = bootstrap
                .bind("127.0.0.1", 9000)
                .sync() // Main thread, không phải EventLoop.
                .channel();

            System.out.println(
                "WebSocket endpoint ws://127.0.0.1:9000/ws");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Mỗi TCP child Channel có một instance `ServerTextHandler` riêng và một biến `handshakeComplete` riêng. **Không** tạo một mutable `@Sharable` handler lưu chung trạng thái ready/room membership cho mọi connection.

### 7.4. Vì sao có hai giới hạn kích thước?

- `MAX_FRAME_BYTES`: giới hạn payload của từng WebSocket frame mà protocol decoder được phép nhận.
- `MAX_MESSAGE_BYTES`: giới hạn tổng kích thước message khi các fragments được `WebSocketFrameAggregator` ghép lại.
- `MAX_TEXT_BYTES`: chính sách nghiệp vụ của echo endpoint, thấp hơn giới hạn giao thức.

Một message gồm nhiều fragments nhỏ vẫn có thể quá lớn tổng thể. Nếu chỉ giới hạn từng frame, attacker có thể gửi rất nhiều fragments nhỏ để buộc aggregator giữ bộ nhớ. Ngược lại, body limit HTTP handshake không giới hạn dữ liệu sau Upgrade.

### 7.5. Pipeline theo thời gian

~~~mermaid
flowchart TD
    A["TCP Channel active"] --> B["HttpServerCodec decodes Upgrade"]
    B --> C["WebSocketServerProtocolHandler validates handshake"]
    C --> D{"Handshake success?"}
    D -->|"No"| E["HTTP error / close"]
    D -->|"Yes"| F["HTTP 101 Switching Protocols"]
    F --> G["HandshakeComplete event"]
    G --> H["WebSocketFrame decode"]
    H --> I["Utf8FrameValidator"]
    I --> J["WebSocketFrameAggregator"]
    J --> K["ServerTextHandler: echo"]
~~~

Không gọi WebSocket business handler trong HTTP request phase nếu chỉ vì URI bằng `/ws`. Protocol handler phải hoàn tất Upgrade trước.

## 8. Client pipeline: WebSocketClientProtocolHandler

Client ví dụ gửi message `"hello"` **chỉ sau** khi nhận sự kiện handshake hoàn tất, đợi `"echo:hello"` rồi gửi Close frame.

### 8.1. WebSocketClientProtocolConfig

Netty 4.1 cung cấp builder để cấu hình client handler rõ ràng:

~~~java
import io.netty.handler.codec.http.websocketx.*;

WebSocketClientProtocolConfig wsConfig =
    WebSocketClientProtocolConfig.newBuilder()
        .webSocketUri("ws://127.0.0.1:9000/ws")
        .version(WebSocketVersion.V13)
        .allowExtensions(false)
        .maxFramePayloadLength(64 * 1024)
        .handshakeTimeoutMillis(5_000)
        .build();

WebSocketClientProtocolHandler protocol =
    new WebSocketClientProtocolHandler(wsConfig);
~~~

Các thuộc tính có thể gồm subprotocol, custom headers, masking policy và close handling; một số API/overload khác nhau theo Netty 4.1 minor version. Trong production, **giữ masking client→server đúng RFC** và không tắt validation chỉ để kết nối được với peer không tuân chuẩn.

### 8.2. ClientFramesHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;

public final class ClientFramesHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private final CompletableFuture<String> result;
    private boolean handshakeComplete;
    private boolean sentRequest;

    public ClientFramesHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {

        if (event ==
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_COMPLETE) {

            if (handshakeComplete || sentRequest) {
                return;
            }

            handshakeComplete = true;
            sentRequest = true;

            // Không gửi Text frame trong channelActive.
            ctx.writeAndFlush(new TextWebSocketFrame("hello"))
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        fail(ctx, future.cause());
                    }
                });
            return;
        }

        if (event ==
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_TIMEOUT) {

            fail(ctx, new IllegalStateException(
                "WebSocket handshake timed out"));
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!handshakeComplete) {
            fail(ctx, new IllegalStateException(
                "Frame received before handshake"));
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            String response =
                ((TextWebSocketFrame) frame).text();

            if (!"echo:hello".equals(response)) {
                fail(ctx, new IllegalStateException(
                    "Unexpected WebSocket response"));
                return;
            }

            result.complete(response);

            // Bắt đầu WebSocket close handshake.
            // Chưa đóng parent TCP Channel ngay lập tức.
            ctx.writeAndFlush(
                new CloseWebSocketFrame(1000, "done"))
                .addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame) {
            return;
        }

        fail(ctx, new IllegalStateException(
            "Unexpected frame type"));
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable cause) {
        result.completeExceptionally(
            cause == null
                ? new IllegalStateException("Unknown error")
                : cause);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (!result.isDone()) {
            result.completeExceptionally(
                new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

**Kết quả business future và kết nối đã đóng là hai điều khác nhau.** `result.complete("echo:hello")` xác nhận response ứng dụng đã nhận, sau đó client bắt đầu WebSocket close handshake; parent TCP Channel có thể còn tồn tại cho tới khi peer phản hồi Close hoặc deadline kết thúc.

Để biết peer đã đáp ứng Close, cần theo dõi close event/`closeFuture()` và deadline. Ví dụ main ở mục sau chờ `closeFuture()` có giới hạn trước khi force close.

### 8.3. WebSocketEchoClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.*;

import java.net.URI;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class WebSocketEchoClient {

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("ws://127.0.0.1:9000/ws");
        EventLoopGroup group = new NioEventLoopGroup(1);

        CompletableFuture<String> reply =
            new CompletableFuture<>();

        try {
            WebSocketClientProtocolConfig protocolConfig =
                WebSocketClientProtocolConfig.newBuilder()
                    .webSocketUri(uri)
                    .version(WebSocketVersion.V13)
                    .allowExtensions(false)
                    .maxFramePayloadLength(64 * 1024)
                    .handshakeTimeoutMillis(5_000)
                    .build();

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http", new HttpClientCodec())
                            .addLast("http-aggregate",
                                new HttpObjectAggregator(8192))
                            .addLast("ws-protocol",
                                new WebSocketClientProtocolHandler(
                                    protocolConfig))
                            .addLast("utf8",
                                new Utf8FrameValidator())
                            .addLast("ws-aggregate",
                                new WebSocketFrameAggregator(
                                    64 * 1024))
                            .addLast("app",
                                new ClientFramesHandler(reply));
                    }
                });

            ChannelFuture connecting =
                bootstrap.connect(
                    uri.getHost(), uri.getPort());

            connecting.addListener((ChannelFutureListener) f -> {
                if (!f.isSuccess()) {
                    reply.completeExceptionally(f.cause());
                }
                // Connect success không gửi business frame.
            });

            Channel channel = connecting.channel();

            try {
                // Chỉ block trên MAIN THREAD.
                String text = reply.get(
                    10, TimeUnit.SECONDS);

                System.out.println("Received: " + text);

                // Để peer có cơ hội hoàn tất close handshake.
                // Không block EventLoop.
                channel.closeFuture().await(
                    2, TimeUnit.SECONDS);
            } finally {
                channel.close();
            }
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### 8.4. Client lifecycle

~~~text
Bootstrap.connect()
   |
   +-- connectFuture success: TCP connected
   |
   +-- WebSocketClientProtocolHandler sends HTTP GET Upgrade
   |
   +-- valid HTTP 101 response received
   |
   +-- HANDSHAKE_COMPLETE event
   |
   +-- ClientFramesHandler sends TextWebSocketFrame("hello")
   |
   +-- receives TextWebSocketFrame("echo:hello")
   |
   +-- completes result future
   |
   +-- sends CloseWebSocketFrame(1000)
   |
   +-- peer Close/transport close (or bounded forced cleanup)
~~~

Nếu connection hoặc HTTP handshake thất bại, caller future phải fail; không để caller chờ vô hạn. `WebSocketClientProtocolHandler` có handshake timeout, nhưng một **overall deadline** vẫn cần cho TCP connect, WebSocket handshake và business response.

## 9. Chạy thử với browser WebSocket API

Một browser có thể kết nối demo server:

~~~javascript
const ws = new WebSocket("ws://127.0.0.1:9000/ws");

ws.addEventListener("open", () => {
  console.log("WebSocket handshake complete");
  ws.send("hello");
});

ws.addEventListener("message", event => {
  console.log("Received:", event.data);
});

ws.addEventListener("error", () => {
  console.warn("WebSocket error");
});

ws.addEventListener("close", event => {
  console.log("Closed:", event.code, event.reason);
});
~~~

**Lưu ý bảo mật:** Một ứng dụng web chạy qua HTTPS thông thường cần dùng `wss://` để tránh mixed-content/transport security problems. Browser có thể tự gửi Cookie theo policy, nhưng JavaScript WebSocket API **không cho phép đặt tùy ý các HTTP headers** như `Authorization` trong constructor. Vì vậy authentication browser WebSocket thường cần session cookie được bảo vệ, cơ chế cấp vé ngắn hạn hoặc một thiết kế phù hợp khác; `Origin` vẫn phải được kiểm tra để chống cross-site WebSocket hijacking.

## 10. TLS: từ ws:// sang wss://

`ws://` truyền dữ liệu không mã hóa trên TCP; `wss://` đặt WebSocket qua TLS, sau đó mới HTTP Upgrade. Với client:

~~~text
TCP connected
   |
   v
TLS handshake / certificate + hostname verification
   |
   v
HTTP/1.1 Upgrade request
   |
   v
HTTP 101 handshake validated
   |
   v
WebSocket frames over TLS
~~~

### 10.1. Thêm SslHandler phía server

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

SslContext tlsServer = SslContextBuilder
    .forServer(certFile, privateKeyFile)
    .build();

// Bên trong child ChannelInitializer:
ch.pipeline().addLast(
    "tls", tlsServer.newHandler(ch.alloc()));

// Tiếp theo mới là HttpServerCodec,
// HttpObjectAggregator và WebSocketServerProtocolHandler.
~~~

`certFile` và `privateKeyFile` là file PEM được quản lý theo môi trường. Không hardcode private key trong source hoặc logging.

### 10.2. Thêm SslHandler phía client

~~~java
import io.netty.handler.ssl.*;
import javax.net.ssl.SSLParameters;

SslContext tlsClient =
    SslContextBuilder.forClient().build();

// Với URI wss://example.com/ws:
SslHandler ssl = tlsClient.newHandler(
    ch.alloc(), "example.com", 443);

SSLParameters params =
    ssl.engine().getSSLParameters();

params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ch.pipeline().addLast("tls", ssl);
// Sau đó mới HttpClientCodec + WS client protocol handler.
~~~

Client cần trust roots/certificate phù hợp, xác minh hostname theo SAN và không sử dụng trust-all trong production. **TLS handshake thành công không đồng nghĩa WebSocket Upgrade đã thành công**; ứng dụng vẫn chờ sự kiện WebSocket handshake complete.

### 10.3. Reverse proxy và load balancer

Nếu TLS termination ở reverse proxy, kết nối client→proxy là `wss://`, nhưng proxy→Netty backend có thể là `ws://` hoặc TLS riêng. Proxy phải cho phép HTTP Upgrade và giữ connection lâu dài. Timeout của gateway/idle policy, maximum frame/connection duration và tải long-lived sockets cần được kiểm tra trên từng hop.

## 11. Ping/Pong: heartbeats không phải business ACK

RFC 6455 có Ping/Pong control frames. Trong cấu hình thường dùng, Netty WebSocket protocol handler có thể **tự phản hồi Ping bằng Pong** và bỏ qua inbound Pong theo mặc định. Vì vậy application handler có thể không bao giờ nhận những frame này trừ khi cấu hình cho phép.

### 11.1. Protocol Ping/Pong và application heartbeat

~~~text
Protocol heartbeat:
  send Ping(payload="nonce")
  receive matching Pong within deadline

Application heartbeat:
  send Text frame {"type":"ping","requestId":"..."}
  receive Text frame {"type":"pong","requestId":"..."}
~~~

Hai cơ chế không giống nhau. Protocol Pong xác nhận peer xử lý control frame; nó không chứng minh backend/database hoạt động. Application heartbeat có thể kiểm tra một logic khác, nhưng vẫn cần deadline, giới hạn tần suất và tránh tạo tải quá lớn.

### 11.2. IdleStateHandler chỉ tạo sự kiện

~~~java
ch.pipeline().addLast(
    "idle", new IdleStateHandler(0, 20, 0));
~~~

Handler này **không tự gửi Ping frame hoặc đóng WebSocket**. Nó phát `IdleStateEvent` khi đến ngưỡng tương ứng; cần application handler lắng nghe sự kiện và gửi `PingWebSocketFrame`/theo dõi timeout.

### 11.3. Nếu ứng dụng cần thấy Pong

Cần cấu hình WebSocket protocol handler để **không drop Pong frames**, theo API/config version đang dùng. Sau đó kiểm tra Pong payload tương ứng probe đang outstanding.

Không đọc raw Ping/Pong ở nhiều handler đồng thời mà không rõ ownership; Netty có thể đã phản hồi/consume control frames trước khi business handler nhận.

### 11.4. Không spam ping trên mỗi client

Một server có 100.000 WebSocket connections gửi ping mỗi giây có thể tạo rất nhiều wakeups/frames. Nên dùng interval hợp lý, jitter/staggering, per-connection deadline, bounded outstanding probes và metrics EventLoop lag/`isWritable()`. Ping future success chỉ cho biết local write, **không phải peer đã trả Pong**.

## 12. Close handshake, status codes và timeout

Một WebSocket close bình thường theo RFC 6455:

~~~text
Endpoint A                       Endpoint B
   |                                |
   +--- Close frame (1000) -------->|
   |<-------- Close frame ----------+
   |                                |
   +--- TCP/TLS close (sau đó) ---->|
~~~

Những close status codes thường gặp:

| Code | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `1000` | Normal Closure | Đóng hợp lệ |
| `1001` | Going Away | Peer chuyển trang/endpoint rời |
| `1002` | Protocol Error | Vi phạm giao thức |
| `1003` | Unsupported Data | Loại dữ liệu không hỗ trợ |
| `1007` | Invalid frame payload data | Dữ liệu không hợp lệ, ví dụ UTF-8 lỗi |
| `1008` | Policy Violation | Vi phạm chính sách |
| `1009` | Message Too Big | Message vượt giới hạn |
| `1011` | Internal Error | Server gặp lỗi bất ngờ |
| `1005`, `1006`, `1015` | Reserved/not sent on wire | Không tự gửi thành close status |

`WebSocketServerProtocolHandler` có thể tự quản lý Close frames theo cấu hình. Khi application tự gửi `CloseWebSocketFrame`, phải hiểu nó đã chuyển quyền ownership cho outbound pipeline và cần deadline để tránh chờ peer vô hạn.

### 12.1. Đóng TCP không thay thế Close frame

Gọi `ctx.close()` trực tiếp làm đóng transport; không có nghĩa một WebSocket close handshake chuẩn đã được thực hiện. Với lỗi nặng hoặc network failure, hard close có thể là cần thiết. Với shutdown bình thường, nên phát Close frame và cho peer cơ hội phản hồi trong thời hạn giới hạn.

### 12.2. Close reason không được quá dài

Close control frame có tối đa 125 payload bytes; khi có 2-byte code, phần reason tối đa 123 bytes. Đếm bytes UTF-8 chứ không phải Java `String.length()`. Không đưa nội dung nhạy cảm hoặc stack trace vào Close reason.

### 12.3. Graceful shutdown WebSocket server

~~~mermaid
flowchart TD
    Begin["Shutdown requested"] --> Stop["Stop accepting new connections"]
    Stop --> Drain["Mark connections draining"]
    Drain --> CloseFrames["Send Close(1001) where appropriate"]
    CloseFrames --> Wait["Wait for peer close up to deadline"]
    Wait --> Force["Force close remaining Channels"]
    Force --> Tasks["Cancel tasks, release buffers"]
    Tasks --> Group["shutdownGracefully EventLoopGroups"]
~~~

Với nhiều clients, cần track active Channels bằng `ChannelGroup`, deadline tổng, metrics close codes và cleanup requests đang xử lý. Không giữ server EventLoop chờ đồng bộ từng client bằng `sync()`.

## 13. Fragmentation và Utf8FrameValidator

WebSocket data message có thể phân mảnh qua `ContinuationWebSocketFrame`. Nếu business handler muốn nhận một message hoàn chỉnh, `WebSocketFrameAggregator` giúp gom lại.

### 13.1. Ví dụ fragments

~~~java
TextWebSocketFrame first =
    new TextWebSocketFrame(false, 0, "Hel");

ContinuationWebSocketFrame last =
    new ContinuationWebSocketFrame(true, 0, "lo");
~~~

Sau aggregator, business handler có thể nhận `TextWebSocketFrame` hoàn chỉnh chứa `Hello`.

### 13.2. Không dùng String trên từng fragment tùy ý

Một UTF-8 character có thể bị chia giữa hai frames. Nếu decode riêng từng fragment thành String, bạn có thể tạo replacement characters/sai dữ liệu. `Utf8FrameValidator` và một aggregator/message decoder phù hợp giúp bảo đảm text được xử lý đúng ranh giới.

### 13.3. Streaming fragments

Nếu xử lý một file/binary message lớn, có thể muốn streaming từng frame thay vì aggregate. Khi đó cần tự quản lý state:

~~~text
FIRST BinaryWebSocketFrame
   |
   v
ContinuationWebSocketFrame(s)
   |
   v
FINAL ContinuationWebSocketFrame
   |
   +-- commit data / verify checksum / release resources
~~~

Phải giới hạn tổng message bytes, thời gian assembly và số in-flight messages; một WebSocket connection có thứ tự frames nhưng một business consumer không nên giữ payload vô hạn chỉ vì fragment cuối chưa đến.

## 14. Backpressure và quản lý memory trên WebSocket

WebSocket truyền trên TCP, nên traffic chịu các giới hạn socket, Netty outbound buffering và khả năng đọc của peer. `Channel.isWritable()` phản ánh trạng thái outbound buffer/watermark **của Netty**, không chứng minh peer application đã nhận message.

### 14.1. Broadcast chat dễ gây nghẽn

Giả sử phòng chat có 1.000 connections. Một client chậm nhận có thể làm queue outbound của riêng Channel đó tích tụ:

~~~text
Incoming chat message
    |
    +--> client A (fast): write completes
    |
    +--> client B (slow): pending bytes grow
    |
    +--> client C (disconnected): write fails
~~~

Cần chính sách cho từng Channel: bounded pending queue, giới hạn tổng byte, drop/coalesce messages không quan trọng, tạm ngừng producer hoặc đóng slow consumer theo SLA.

### 14.2. ChannelGroup không tự giải quyết mọi vấn đề

`ChannelGroup.writeAndFlush(...)` tiện cho broadcast, nhưng phải quản lý payload ownership, giới hạn tốc độ, failure results và khả năng queue riêng từng Channel. Nếu broadcast một message reference-counted, cần hiểu cơ chế duplicate/retain của thư viện; không viết vòng for dùng **cùng một `ByteBuf` đã transfer ownership** vào nhiều Channels rồi hy vọng nó còn sống.

Một pattern dễ audit là tạo **mỗi outbound frame và ByteBuf riêng cho mỗi Channel** khi payload nhỏ, hoặc dùng immutable snapshot và copy có giới hạn:

~~~java
String text = "announcement";

for (Channel target : selectedChannels) {
    if (!target.isActive() || !target.isWritable()) {
        // Skip/queue/close theo policy.
        continue;
    }

    target.writeAndFlush(new TextWebSocketFrame(text))
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

`selectedChannels` là danh sách giả định; production phải có giới hạn queue và account cho race giữa kiểm tra writable và thực tế write. Một `isWritable()==true` không phải cam kết tuyệt đối nó sẽ luôn writable.

### 14.3. EventLoop không xử lý blocking work

Sai:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    Thread.sleep(2000); // SAI trên EventLoop.
    database.save(frame.text()); // SAI nếu blocking.
}
~~~

Đúng là decode/validate nhanh rồi chuyển công việc nặng sang bounded asynchronous service hoặc executor. Với ByteBuf async phải copy/retain có owner rõ và release khi success/failure/reject/cancel/timeout.

## 15. Reference counting: WebSocketFrame sở hữu ByteBuf

`WebSocketFrame` là reference-counted holder của payload `ByteBuf`. Ví dụ:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    ByteBuf content = frame.content();

    // Đọc dữ liệu bên trong callback: hợp lệ.
    int bytes = content.readableBytes();
    String text = frame.text();
}
~~~

Với `SimpleChannelInboundHandler` mặc định, inbound frame bị auto-release sau callback.

### 15.1. Sai: giữ frame sau callback mà không retain

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    executor.execute(() -> {
        // SAI: frame có thể đã bị auto-release.
        process(frame.content());
    });
}
~~~

### 15.2. Đúng: copy payload nếu nhỏ

~~~java
ByteBuf content = frame.content();
byte[] bytes = new byte[content.readableBytes()];

content.getBytes(content.readerIndex(), bytes);

// bytes không phụ thuộc refCnt của inbound frame.
// Chuyển sang bounded async queue.
~~~

### 15.3. Đúng: retain với ownership riêng

~~~java
ByteBuf retained = frame.content().retainedDuplicate();

try {
    boundedExecutor.execute(() -> {
        try {
            consume(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
~~~

Ví dụ `consume`/`boundedExecutor` là thành phần giả định. Nếu task bị cancel **trước khi bắt đầu**, `finally` bên trong Runnable không được chạy; cần một cơ chế cleanup/cancel ownership ngoài task. Khi WebSocket Channel đóng, cũng phải fail pending requests, hủy timers và release buffers đang giữ trong application queue.

### 15.4. Pong từ Ping có ownership riêng

Nếu tự trả Pong:

~~~java
if (frame instanceof PingWebSocketFrame) {
    ctx.writeAndFlush(
        new PongWebSocketFrame(frame.content().retain()));
    return;
}
~~~

`retain()` là cần thiết khi payload Ping inbound sắp auto-release nhưng outbound Pong dùng cùng buffer. Tuy nhiên, nếu `WebSocketServerProtocolHandler` đã tự xử lý Ping/Pong thì **không thêm logic tự trả Pong lần nữa**, tránh phản hồi trùng và quản lý ownership sai.

## 16. Authentication, Origin và bảo mật WebSocket

WebSocket handshake là một HTTP request, nhưng **101 Switching Protocols không xác nhận business user có quyền truy cập**.

### 16.1. Cần xác thực và phân quyền từ trước khi Upgrade

Một pipeline production có thể có admission handler đứng trước WebSocket protocol handler:

~~~text
HttpServerCodec
   |
HttpObjectAggregator
   |
Origin / session / rate-limit admission
   |
WebSocketServerProtocolHandler("/ws")
   |
WebSocket application handler
~~~

Trong handler admission:

1. Kiểm tra Host/route đúng deployment.
2. Kiểm tra Origin theo allow-list với browser sessions.
3. Xác thực session cookie hoặc credential được hỗ trợ.
4. Kiểm tra quyền sử dụng endpoint, quota và connection limits.
5. Từ chối bằng HTTP status phù hợp **trước khi phát 101**.
6. Nếu cho phép, chuyển tiếp `FullHttpRequest` với ownership chính xác.

### 16.2. Pattern chuyển tiếp FullHttpRequest qua admission handler

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {

    if (!authorized(request)) {
        FullHttpResponse denied =
            new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                HttpResponseStatus.FORBIDDEN);

        HttpUtil.setContentLength(denied, 0);

        ctx.writeAndFlush(denied)
            .addListener(ChannelFutureListener.CLOSE);
        return;
    }

    // SimpleChannelInboundHandler sẽ auto-release
    // reference gốc sau callback; retain một reference
    // để WebSocket protocol handler tiếp quản.
    ctx.fireChannelRead(request.retain());
}
~~~

`authorized` là hàm giả định; nó phải được triển khai đúng chính sách bảo mật và không block EventLoop. Với `ChannelInboundHandlerAdapter` không auto-release, ownership khác và cần cẩn thận không retain dư thừa.

### 16.3. Origin không thay thế authentication

`Origin` giúp ngăn một trang web khác lợi dụng browser/cookies của người dùng để mở kết nối WebSocket tới service của bạn (cross-site WebSocket hijacking). Nhưng non-browser clients có thể giả mạo/không gửi Origin, vì vậy nó **không phải phương thức authentication**.

Không mặc định áp dụng cơ chế CORS HTTP response headers là đủ để bảo vệ WebSocket; handshake WebSocket và browser Origin policy có các quy tắc khác. Cần xác minh Origin chủ động ở server khi dựa vào cookies/session.

### 16.4. Không để token nhạy cảm lộ qua URI

~~~text
ws://host/ws?token=<secret>
~~~

Token ở query có nguy cơ bị ghi vào access logs, browser history/monitoring, proxy traces hoặc metrics. Cần cân nhắc cookie bảo mật, short-lived ticket và log redaction; không đưa raw request URI/Authorization/Cookie ra console như một health metric.

### 16.5. Security headers và message validation

Sau Upgrade, WebSocket messages có thể chứa JSON/binary/UTF-8 không tin cậy. Phải kiểm tra schema, size, nesting depth, rate, authorization cho từng command, tránh injection và không cho client gửi message “join room X” để tự cấp quyền. TLS/masking/handshake không thay các bước này.

## 17. Subprotocol và compression extensions

WebSocket transport có thể mang nhiều **subprotocols** như text JSON chat, một RPC framing riêng hoặc một chuẩn cấp trên. Client có thể yêu cầu:

~~~http
Sec-WebSocket-Protocol: chat.v2, chat.v1
~~~

Server chọn một subprotocol mà nó thực sự hỗ trợ; selection được thông báo trong handshake. Trên server Netty, danh sách hỗ trợ có thể truyền vào constructor:

~~~java
new WebSocketServerProtocolHandler(
    "/ws",
    "chat.v2,chat.v1",
    false,
    64 * 1024);
~~~

Với application có nhiều subprotocols, business handler cần dùng **selected subprotocol** (được phản ánh trong handshake event/API phù hợp) để chọn message schema. Không giả định client yêu cầu `chat.v2` thì server đã chọn nó.

### 17.1. Compression permessage-deflate

WebSocket extensions có thể thương lượng compression (ví dụ `permessage-deflate`). Netty có handlers hỗ trợ cấu hình compression tương ứng nhưng không nên bật tùy tiện:

- Compression làm tăng CPU và có thể tạo decompression bombs.
- Cần giới hạn **kích thước dữ liệu sau giải nén**.
- Nguy cơ compression side channels nếu trộn dữ liệu bí mật với input attacker.
- Extension negotiation phải thống nhất giữa client, server và proxy.
- Không tự sửa RSV bits hoặc nén payload ngoài giao thức.

Demo **tắt extensions** để làm rõ handshake và giới hạn memory trước khi tối ưu.

## 18. HTTP/1.1 Upgrade không giống WebSocket qua HTTP/2

`WebSocketServerProtocolHandler` trong ví dụ phục vụ mô hình **HTTP/1.1 Upgrade**. Khi một endpoint sử dụng HTTP/2, WebSocket có một cơ chế riêng là **Extended CONNECT** theo RFC 8441, không phải cùng đường GET Upgrade 101.

| Trường hợp | Cơ chế cơ bản |
| --- | --- |
| WebSocket trên HTTP/1.1 | GET + Upgrade → 101 Switching Protocols |
| WebSocket over TLS HTTP/1.1 | TLS handshake → GET Upgrade → 101 |
| WebSocket qua HTTP/2 | Extended CONNECT với `:protocol = websocket` nếu được hỗ trợ |
| HTTP/2 bình thường | HEADERS/DATA streams, không tự tạo WebSocket |

Không cài `HttpServerCodec` và `WebSocketServerProtocolHandler("/ws")` trực tiếp vào HTTP/2 stream rồi kỳ vọng HTTP/1.1 Upgrade tự hoạt động. Cần stack/codec/interop phù hợp với HTTP/2 WebSocket mode và xác minh support của Netty/proxy/browser đang dùng.

## 19. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra state machine business handler, refCnt và outbound WebSocketFrame **không cần mở socket thật**. Những test object-level không kiểm tra TLS/HTTP Upgrade wire handshake, vì vậy nên bổ sung một test byte-level cho server protocol handler và integration test socket.

### 19.1. Test helpers

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ServerTextHandlerTest {

    private static EmbeddedChannel channel() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new ServerTextHandler());

        // Mô phỏng sự kiện server handshake success.
        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws",
                new DefaultHttpHeaders(),
                null));

        return ch;
    }

    @Test
    void sendsTextEchoAfterHandshakeComplete() {
        EmbeddedChannel ch = channel();
        try {
            assertFalse(ch.writeInbound(
                new TextWebSocketFrame("hello")));

            TextWebSocketFrame outbound = ch.readOutbound();
            assertNotNull(outbound);

            try {
                assertEquals("echo:hello", outbound.text());
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void binaryInputGetsUnsupportedDataClose() {
        EmbeddedChannel ch = channel();
        try {
            assertFalse(ch.writeInbound(
                new BinaryWebSocketFrame(
                    io.netty.buffer.Unpooled.wrappedBuffer(
                        new byte[] {1, 2, 3}))));

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);

            try {
                assertEquals(1003, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedTextGetsMessageTooBigClose() {
        EmbeddedChannel ch = channel();
        try {
            String large = "x".repeat(16 * 1024 + 1);

            assertFalse(ch.writeInbound(
                new TextWebSocketFrame(large)));

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(1009, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Các tests đặt event vào handler **trực tiếp**; chúng xác minh behavior khi đã handshake, không xác nhận handshake thực. `EmbeddedChannel.readOutbound()` chuyển ownership frame cho test nên test phải `release()` frame sau khi assert.

### 19.2. Kiểm thử fragmented text message

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentationTest {

    @Test
    void fragmentsAreAggregatedBeforeEcho() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(64),
            new ServerTextHandler());

        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws",
                new DefaultHttpHeaders(),
                null));

        try {
            assertFalse(ch.writeInbound(
                new TextWebSocketFrame(false, 0, "Hel")));

            assertNull(ch.readOutbound());

            assertFalse(ch.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0, "lo")));

            TextWebSocketFrame response = ch.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:Hello", response.text());
            } finally {
                response.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Dù input fragments đến qua hai `writeInbound`, business handler chỉ được gọi khi aggregator thấy fragment cuối; Netty không coi mỗi fragment là một text message độc lập.

### 19.3. Test client chỉ gửi frame sau HandshakeComplete

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ClientFramesHandlerTest {

    @Test
    void waitsForHandshakeBeforeSendingHello() {
        CompletableFuture<String> result =
            new CompletableFuture<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ClientFramesHandler(result));

        try {
            assertNull(ch.readOutbound());

            ch.pipeline().fireUserEventTriggered(
                WebSocketClientProtocolHandler
                    .ClientHandshakeStateEvent
                    .HANDSHAKE_COMPLETE);

            TextWebSocketFrame sent = ch.readOutbound();
            assertNotNull(sent);
            try {
                assertEquals("hello", sent.text());
            } finally {
                sent.release();
            }

            assertFalse(result.isDone());

            ch.writeInbound(
                new TextWebSocketFrame("echo:hello"));

            assertEquals("echo:hello", result.join());

            CloseWebSocketFrame close = ch.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(1000, close.statusCode());
            } finally {
                close.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closeBeforeHandshakeFailsCallerFuture() {
        CompletableFuture<String> result =
            new CompletableFuture<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new ClientFramesHandler(result));

        try {
            assertNull(ch.readOutbound());
            ch.close();

            assertTrue(result.isCompletedExceptionally());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Client handler test này **không gắn `WebSocketClientProtocolHandler`**, nên không tạo HTTP GET handshake thật; test chủ động bắn lifecycle event để cô lập logic của business handler.

### 19.4. Test byte-level HTTP Upgrade phía server

Để kiểm tra `WebSocketServerProtocolHandler` với HTTP codec, đưa raw HTTP request bytes vào pipeline:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebSocketUpgradeTest {

    @Test
    void validUpgradeRequestGetsStatus101() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new WebSocketServerProtocolHandler("/ws"),
            new ServerTextHandler());

        try {
            String handshake =
                "GET /ws HTTP/1.1\r\n"
                + "Host: localhost:9000\r\n"
                + "Upgrade: websocket\r\n"
                + "Connection: Upgrade\r\n"
                + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                + "Sec-WebSocket-Version: 13\r\n"
                + "\r\n";

            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer(
                    handshake, StandardCharsets.US_ASCII)));

            StringBuilder wire = new StringBuilder();
            for (;;) {
                ByteBuf bytes = ch.readOutbound();
                if (bytes == null) {
                    break;
                }

                try {
                    wire.append(bytes.toString(
                        StandardCharsets.US_ASCII));
                } finally {
                    bytes.release();
                }
            }

            String output = wire.toString()
                .toLowerCase(Locale.ROOT);

            assertTrue(output.startsWith(
                "http/1.1 101 switching protocols"));

            assertTrue(output.contains(
                "sec-websocket-accept: "
                    + "s3pplmbitxaq9kygzzhzrbk+xoo="));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Đây là test in-memory cho HTTP/1.1 handshake request và `101` response, chưa kiểm tra masking sau upgrade, TLS, Origin/auth hoặc kết nối browser thật. Nếu bộ handler trong một Netty minor version khác xử lý outbound task bất đồng bộ, cần chạy `EmbeddedChannel.runPendingTasks()` phù hợp trước khi assert.

## 20. Test matrix cho integration và end-to-end

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Valid `GET /ws` Upgrade | HTTP 101 và kết nối OPEN |
| GET đường dẫn khác | HTTP 404/đường HTTP khác theo router |
| Thiếu `Upgrade` hoặc sai version | Handshake bị từ chối đúng giao thức |
| Response 200 thay 101 | Client không coi là WebSocket ready |
| Handshake timeout | Future fail, Channel cleanup |
| Client gửi text trước handshake | Business handler không xử lý frame sớm |
| Text frame ngắn | Echo đúng nội dung |
| Binary frame trên text-only service | Close 1003 |
| Text vượt business limit | Close 1009 |
| Text fragment có UTF-8 chia giữa frames | Validator/aggregator xử lý đúng |
| Ping/Pong control frames | Không phát trùng Pong, deadline đúng |
| Close từ client | Server phản hồi Close và đóng |
| Close từ server | Client phản hồi, fail pending work |
| Client ngắt TCP không gửi Close | Application cleanup đúng |
| Slow receiver | Bounded outbound queue, không leak memory |
| Browser từ Origin không được phép | Server reject trước 101 |
| Session credential sai/hết hạn | Server reject/close theo policy |
| TLS certificate không hợp lệ | wss client fail trước Upgrade |
| Proxy không forward Upgrade | Client báo handshake failure |
| Concurrent connections | State/limits độc lập theo Channel |
| Chat broadcast tới disconnect/slow clients | Correct ownership/backpressure |
| Compression extension bật | Negotiation đúng, giới hạn decoded size |
| Server shutdown với nhiều clients | Drain + Close deadline + cleanup |

Các bài thực nghiệm trên cần socket/integration environment. `EmbeddedChannel` object-level không chứng minh TLS, network behavior hoặc proxy interoperability.

## 21. Troubleshooting: các lỗi thường gặp

| Hiện tượng | Nguyên nhân phổ biến | Cách xác minh/sửa |
| --- | --- | --- |
| Client connect TCP nhưng không gửi được text | Gửi frame trước WS handshake complete | Đợi `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE` |
| HTTP 400 khi Upgrade | Headers/version/key sai hoặc path mismatch | Kiểm tra HTTP request, URI và RFC 6455 fields |
| HTTP 404 cho `/ws?token=...` | Handler route khớp exact `/ws` nhưng query thay đổi | Dùng path/profile đúng, không nhét token vào query tùy tiện |
| HTTP 200 thay 101 | Request vào HTTP handler, không vào WS upgrade handler | Kiểm tra pipeline order/route |
| 101 nhưng không nhận WS frames | Thiếu frame codec/business handler hoặc pipeline upgrade sai | Inspect pipeline after handshake |
| Decoder exception sau 101 | Tiếp tục gửi HTTP bytes thay vì WebSocket frames | Chỉ ghi `WebSocketFrame` sau OPEN |
| Text message bị cắt | Xử lý fragmented frames như messages hoàn chỉnh | Dùng `WebSocketFrameAggregator` hoặc streaming state |
| Message lớn gây RAM tăng | Chỉ limit mỗi frame hoặc queue không giới hạn | Max frame+message+concurrent bytes |
| IllegalReferenceCountException | Auto-release inbound rồi dùng async | Copy/retain và release đúng |
| Ping nhận hai Pong | Protocol handler tự trả, application cũng tự trả | Chỉ một owner của Ping response |
| Không thấy Pong trong business handler | Protocol handler drop Pong theo config | Đổi policy nếu thật sự cần theo dõi |
| IdleStateHandler không tự đóng socket | Chưa có userEventTriggered policy | Viết heartbeat/close handler |
| Client gửi Close nhưng TCP không đóng | Peer không phản hồi, thiếu close deadline | Timeout rồi force close |
| Browser bị từ chối handshake | Origin/auth/cookie/gateway policy | Phân loại 401/403/handshake error |
| Browser hoạt động qua http:// nhưng lỗi qua https:// | Dùng ws:// trong secure origin | Chuyển wss:// và cấu hình TLS |
| wss handshake thất bại | Certificate/trust/hostname mismatch | Xác minh SAN, CA, trust store |
| Proxy đóng WebSocket sau 60 giây | Idle timeout của intermediary | Proxy config/heartbeat interval |
| EventLoop lag | JSON/DB/file I/O blocking trong handler | Offload có giới hạn, profile |
| Gửi broadcast gây memory leak | Reuse reference-counted frame sai ownership | Per-channel frame/copy/retain có audit |
| HTTP/2 WebSocket không Upgrade | RFC 8441 dùng Extended CONNECT | Dùng đúng stack HTTP/2 WebSocket |
| Kết nối OPEN nhưng backend không trả message | WebSocket handshake chỉ xác nhận protocol | Thêm business timeout, metrics |
| subprotocol mismatch | Client/server yêu cầu protocol khác nhau | Kiểm tra Sec-WebSocket-Protocol negotiation |

## 22. Bài tập thực hành

**Bài A — handshake.** Viết raw HTTP Upgrade request đúng RFC 6455 rồi giải thích ý nghĩa `Sec-WebSocket-Key`, `101` và `Sec-WebSocket-Accept`. Vì sao handshake này không phải authentication?

**Bài B — lifecycle.** Dùng `EmbeddedChannel` để kiểm tra business handler không gửi `TextWebSocketFrame` khi chỉ có `channelActive`. Sau `HANDSHAKE_COMPLETE`, verify outbound text mới xuất hiện.

**Bài C — server.** Chạy `WebSocketEchoServer`, kết nối bằng browser hoặc client Netty. Theo dõi TCP connect → HTTP Upgrade → Text echo → Close handshake.

**Bài D — frame fragmentation.** Inject một Text fragment chưa final và Continuation fragment final. Kiểm tra handler chỉ nhận message hoàn chỉnh sau aggregator.

**Bài E — payload limits.** Gửi text 1 KiB, 16 KiB và 17 KiB. Quan sát HTTP body limit khác WebSocket frame/message limit ra sao.

**Bài F — binary.** Mở rộng business handler hỗ trợ BinaryWebSocketFrame với schema 4-byte type + payload. Tự định nghĩa byte order, max payload và error responses.

**Bài G — close.** Client gửi Close 1000. Server nên trả gì? Thêm deadline 2 giây rồi force close nếu peer không phản hồi. Kiểm tra cleanup.

**Bài H — ping/pong.** Thêm heartbeat có nonce và timeout. Không để protocol handler và business handler trả Pong trùng; đo thời gian từ Ping tới Pong đúng nonce.

**Bài I — TLS.** Chuyển server sang wss:// bằng certificate test có SAN hợp lệ. Bật client trust store và hostname verification. Test mismatch phải fail trước HTTP Upgrade.

**Bài J — security.** Bổ sung Origin allow-list và session authentication middleware trước WebSocketServerProtocolHandler; viết test unauthorized handshake không được trả 101.

**Bài K — broadcast.** Tạo room chat nhiều Channel; gửi message tới các clients. Thiết kế bounded outbound buffer, cleanup khi disconnect và test slow consumer.

**Bài L — concurrency.** Có 1.000 WebSockets cùng EventLoopGroup, một handler gọi blocking DB 3 giây. Giải thích tác động đến Ping/Pong, read/write và close deadlines; thiết kế async offload.

**Bài M — extension.** Thêm permessage-deflate trong môi trường thử nghiệm; đo tỷ lệ nén, CPU, memory và giới hạn decompressed size.

**Bài N — HTTP/2.** So sánh RFC 6455 HTTP/1.1 Upgrade với RFC 8441 Extended CONNECT. Vì sao không copy nguyên pipeline `HttpServerCodec` sang HTTP/2 stream?

## 23. Checklist review WebSocket protocol handlers

- [ ] Phân biệt TCP active/TLS success với WebSocket handshake complete.
- [ ] Server HTTP pipeline có HTTP codec và WebSocket server protocol handler đúng thứ tự.
- [ ] Client đợi handshake event, không gửi business frame từ `channelActive`.
- [ ] HTTP Upgrade thành công được kiểm tra bằng 101 và headers hợp lệ.
- [ ] URI route `/ws` có match policy rõ; query không được dùng làm kho secret.
- [ ] Có handshake timeout và overall business request deadline.
- [ ] Server xác thực session, kiểm tra Origin/Host và quota trước Upgrade.
- [ ] WSS dùng certificate/trust/hostname validation đúng.
- [ ] Một Channel có business state riêng hoặc state sharing được đồng bộ đúng contract.
- [ ] Business xử lý Text/Binary và protocol errors theo schema.
- [ ] Fragmentation được hỗ trợ bằng frame aggregator hoặc stateful streaming.
- [ ] UTF-8 text được validate, không decode từng fragment sai ranh giới.
- [ ] Giới hạn per-frame, per-message, per-connection và tổng concurrency.
- [ ] Ping/Pong có một owner, không double-response.
- [ ] IdleStateHandler chỉ phát event; app cần heartbeat/close policy.
- [ ] Close frame codes/reasons hợp lệ; không gửi reserved status codes.
- [ ] Close handshake có timeout và forced cleanup.
- [ ] Channel inactive/exception fail pending futures, cancel timers.
- [ ] Không block EventLoop cho DB/file/JSON lớn.
- [ ] Outbound `isWritable()` có backpressure/bounded queue.
- [ ] `SimpleChannelInboundHandler` auto-release frame được hiểu và tôn trọng.
- [ ] Retained ByteBuf được release khi success/error/reject/cancel/close.
- [ ] Broadcast không reuse cùng reference-counted frame sai ownership.
- [ ] Subprotocol và compression extensions được negotiate rõ.
- [ ] HTTP/2 WebSocket có đường Extended CONNECT riêng nếu sử dụng.
- [ ] Unit test EmbeddedChannel các handler, frame fragmentation, close/error.
- [ ] Integration test HTTP Upgrade/wss/Origin/proxy và nhiều connections.
- [ ] Metrics phân biệt TCP/TLS/WS handshake, frame errors và business latency.

## 24. Tài liệu tham khảo

- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455) — HTTP Upgrade handshake, frames, masking, fragmentation, Ping/Pong và Close.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441) — HTTP/2 Extended CONNECT.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods/status/headers, trong đó có 101.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 request/response framing và Upgrade context.
- [Netty WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html) — server handshake và server events.
- [Netty WebSocketClientProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolHandler.html) — client handshake và client events.
- [Netty WebSocketClientProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolConfig.html) — cấu hình URI/timeout/frames/subprotocol.
- [Netty WebSocketServerProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html) — server-side handshake/close options.
- [Netty WebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrame.html) — parent type cho frames.
- [Netty WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html) — ghép fragmented frames.
- [Netty Utf8FrameValidator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/Utf8FrameValidator.html) — kiểm tra UTF-8 text messages.
- [Netty HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html) — server HTTP/1.1 codec trước upgrade.
- [Netty HttpClientCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpClientCodec.html) — client HTTP/1.1 codec trước upgrade.
- [Netty HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html) — nhận FullHttpRequest handshake.
- [Netty SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — wss TLS handshake và lifecycle.
- [Netty IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — I/O idle events.
- [Netty EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit test frame handlers/handshake.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — retain/release và ownership.

**Kết luận:** `WebSocketServerProtocolHandler` và `WebSocketClientProtocolHandler` tự động hóa các phần quan trọng của HTTP/1.1 WebSocket handshake, nhưng ứng dụng phải chờ **handshake complete** trước khi gửi business frames. Sau Upgrade, pipeline xử lý `WebSocketFrame` thay cho HTTP requests; có thể cần `WebSocketFrameAggregator`, UTF-8 validation, Ping/Pong/Close policy, TLS `wss://`, Origin/session authentication, giới hạn kích thước, backpressure và reference-counting đúng cách. Ví dụ trong bài minh họa Netty 4.x; Content QA chuyên môn, build và integration tests thuộc các bước tiếp theo của quy trình.
