# Từ HTTP handshake đến kết nối WebSocket

> **Chương:** WebSocket  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; luyện quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.  
> **Mục tiêu:** Tự giải thích được quá trình **HTTP/1.1 Upgrade → 101 Switching Protocols → WebSocket frames**, thiết kế server/client Netty có handshake đúng, biết khi nào cùng một TCP `Channel` được chuyển từ HTTP sang WebSocket, và kiểm soát authentication, masking, fragmentation, ping/pong, close handshake cùng vòng đời bộ nhớ.

## 1. Vì sao phải bắt đầu bằng HTTP handshake?

HTTP/1.1 thông thường là mô hình request–response: client gửi request, server gửi response, có thể tái sử dụng TCP connection để trao đổi request tiếp theo. Nhưng các ứng dụng chat, dashboard realtime, cộng tác hoặc push events cần trao đổi **hai chiều** trong thời gian dài. WebSocket cung cấp một phiên truyền thông hai chiều trên một kết nối nền, sau khi client và server thống nhất chuyển giao thức.

Một WebSocket connection trong trường hợp phổ biến **bắt đầu bằng HTTP/1.1 request** với headers `Upgrade: websocket` và `Connection: Upgrade`. Nếu server chấp nhận, nó trả `101 Switching Protocols` và sau đó hai phía trao đổi **WebSocket frames**, không còn gửi các HTTP/1.1 requests bình thường trên socket đã upgrade.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty server
    C->>S: TCP connect (và TLS handshake nếu wss)
    C->>S: HTTP/1.1 GET /ws + Upgrade headers
    Note over S: Kiểm tra URI, version, key, Origin và auth
    S-->>C: HTTP/1.1 101 Switching Protocols
    Note over C,S: Cùng TCP Channel, nhưng giao thức ứng dụng đã đổi
    C->>S: WebSocket TEXT frame (masked)
    S-->>C: WebSocket TEXT frame (unmasked)
    S-->>C: WebSocket PING frame
    C->>S: WebSocket PONG frame
    C->>S: WebSocket CLOSE frame
    S-->>C: WebSocket CLOSE frame
    Note over C,S: Kết thúc close handshake và đóng transport
~~~

**Điểm then chốt:** WebSocket không tạo một TCP connection thứ hai sau handshake thành công. Kết nối vật lý đã tồn tại, nhưng bộ giải mã và handler tại tầng ứng dụng chuyển từ HTTP protocol sang WebSocket framing.

### 1.1. So với HTTP keep-alive

| Tiêu chí | HTTP/1.1 keep-alive | WebSocket sau handshake |
|---|---|---|
| Kết nối nền | Một TCP connection có thể phục vụ nhiều HTTP exchanges | Một TCP connection trở thành phiên WebSocket lâu dài |
| Đơn vị thông điệp | HTTP requests/responses | WebSocket data/control frames |
| Có thể server gửi dữ liệu chủ động? | Không theo kiểu request/response thông thường | Có, khi protocol và ứng dụng cho phép |
| Ranh giới message | HTTP framing, ví dụ Content-Length/chunked | WebSocket frames và phân mảnh logical message |
| Kết thúc phiên | HTTP `Connection: close`/socket close, idle timeout | WebSocket CLOSE control frame và transport close |
| Sau khi bắt đầu | Vẫn parse HTTP/1.1 | Không tiếp tục parse HTTP/1.1 bytes như cũ |
| Bảo mật | HTTPS là HTTP trên TLS | `wss://` là WebSocket trên TLS |
| Thích hợp | REST, request/response API | Chat, realtime notifications, collaborative sync |

WebSocket không loại bỏ nhu cầu xử lý application messages và backpressure. Nó thay đổi **ngữ nghĩa truyền thông**, không làm business code tự động bất đồng bộ.

### 1.2. Đường dữ liệu sau Upgrade

~~~text
Trước handshake:
TCP bytes → HttpServerCodec → HttpObjectAggregator
          → HTTP upgrade/authorization → WebSocket handshaker

Sau handshake thành công:
TCP bytes → WebSocket frame decoder
          → Text/Binary/Ping/Pong/Close/Continuation frames
          → WebSocket application handler

Outbound:
Application WebSocketFrame → frame encoder → TCP bytes
~~~

Trong Netty, `WebSocketServerProtocolHandler` hỗ trợ handshake và cập nhật pipeline phục vụ WebSocket. Không nên tự xóa toàn bộ HTTP handlers bằng tay nếu dùng abstraction này; nó có lifecycle và xử lý đổi codec riêng.

## 2. WebSocket URI: ws://, wss:// và endpoint

Một URL WebSocket ví dụ:

~~~text
ws://127.0.0.1:8080/ws
wss://chat.example.test/ws
~~~

`ws://` dùng kết nối không TLS; `wss://` dùng TLS. Trong demo local sẽ dùng `ws://127.0.0.1:8080/ws` để tập trung vào handshake.

| Thành phần | Ý nghĩa |
|---|---|
| `ws` hoặc `wss` | Scheme giao thức |
| Host/port | Nơi mở TCP connection (TLS với `wss`) |
| `/ws` | Request target của HTTP handshake |
| Query nếu được hỗ trợ | Tham số ứng dụng, dễ bị ghi log nên tránh chứa token nhạy cảm |
| Subprotocol | Thỏa thuận trong `Sec-WebSocket-Protocol`, **không** nằm trong URL scheme |

Sau handshake, URI không tự trở thành danh tính. Server vẫn cần xác thực người dùng, kiểm soát quyền và giới hạn các hành động được phép trên phiên WebSocket.

### 2.1. wss không đồng nghĩa authenticated user

TLS trong `wss` bảo vệ transport và xác thực server thông qua chứng chỉ khi client kiểm tra đúng. TLS không tự chứng minh ai là người dùng ứng dụng. Cookie session, token có kiểm tra, mutual TLS hoặc một cơ chế xác thực được thiết kế phải được áp theo hệ thống.

### 2.2. WebSocket over HTTP/2 là nhánh khác

Bài tập trung vào HTTP/1.1 Upgrade theo RFC 6455. HTTP/2 có cơ chế WebSocket qua **extended CONNECT** (RFC 8441) với điều kiện thỏa thuận riêng, **không** phải copy nguyên request `Upgrade`/response `101` của HTTP/1.1 vào HTTP/2. Cũng không áp cùng đoạn code `HttpServerCodec` lên HTTP/2 parent frame pipeline.

## 3. HTTP Upgrade request theo RFC 6455

Một browser/client gửi handshake request dạng:

~~~http
GET /ws HTTP/1.1
Host: 127.0.0.1:8080
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Sec-WebSocket-Protocol: chat.v1

~~~

Trên wire thực, headers kết thúc bằng CRLF (`\r\n`) và một dòng rỗng CRLF; các dòng trên là cách hiển thị dễ đọc.

### 3.1. Các headers quan trọng

| Header | Ý nghĩa |
|---|---|
| `Upgrade: websocket` | Client muốn chuyển sang WebSocket |
| `Connection: Upgrade` | Đánh dấu `Upgrade` là hop-by-hop option của kết nối HTTP/1.1 hiện tại |
| `Sec-WebSocket-Key` | Giá trị ngẫu nhiên 16 bytes được Base64 để server chứng minh hiểu WebSocket handshake |
| `Sec-WebSocket-Version: 13` | Phiên bản giao thức được RFC 6455 định nghĩa |
| `Host` | HTTP/1.1 authority/virtual host cần routing và validation |
| `Origin` | Nguồn trang web trong browser context, quan trọng để chống cross-site WebSocket hijacking |
| `Sec-WebSocket-Protocol` | Danh sách subprotocols ứng dụng muốn dùng, ví dụ `chat.v1` |
| `Sec-WebSocket-Extensions` | Đề nghị khả năng mở rộng, ví dụ compression khi được hỗ trợ và quản lý an toàn |

Không nên tin headers chỉ vì chúng “trông giống browser”. Non-browser clients có thể tự tạo `Origin` và các headers khác; authentication luôn phải được kiểm tra riêng.

### 3.2. Sec-WebSocket-Key có phải token đăng nhập?

**Không.** Đây là một challenge phục vụ handshake, không phải credential. Client gửi một giá trị nonce mới và ngẫu nhiên; server kết hợp nó với hằng GUID quy định rồi trả `Sec-WebSocket-Accept`. Nó giảm nguy cơ vô tình giao tiếp nhầm protocol/proxy/cached responses, nhưng **không** thay TLS, session authentication hay authorization.

### 3.3. Connection và Upgrade là token headers

HTTP header names không phân biệt chữ hoa/chữ thường; `Connection` có thể chứa nhiều token phân tách bằng dấu phẩy. Không tự kiểm tra đơn giản `"Upgrade".equals(headers.get("Connection"))` rồi coi mọi trường hợp khác là sai. Hãy để HTTP/WebSocket codec có contract rõ xử lý; nếu viết policy custom, parse token đúng chuẩn và reject ambiguity.

### 3.4. Vì sao method GET?

HTTP/1.1 WebSocket handshake theo RFC 6455 bắt đầu bằng HTTP GET request với các trường Upgrade phù hợp. Một POST thông thường tới `/ws` không biến thành WebSocket chỉ vì app muốn streaming.

## 4. HTTP 101 Switching Protocols: bước chuyển chính thức

Nếu server chấp nhận Upgrade, response điển hình:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: chat.v1

~~~

`101` là trạng thái **chuyển giao thức**, không phải response HTTP 200 OK với body JSON. Sau khi cả hai phía xác nhận handshake, bytes tiếp theo trên connection được giải mã như WebSocket frames.

### 4.1. Sec-WebSocket-Accept được tính thế nào?

Chuẩn dùng GUID cố định:

~~~text
258EAFA5-E914-47DA-95CA-C5AB0DC85B11
~~~

Với giá trị `Sec-WebSocket-Key` **dưới dạng chuỗi Base64 trong header**, tính:

~~~text
Sec-WebSocket-Accept =
    Base64( SHA-1( ASCII(Sec-WebSocket-Key + GUID) ) )
~~~

Đừng thay chuỗi key trong phép nối bằng 16 bytes đã Base64-decode; đó là lỗi tính Accept rất phổ biến.

Ví dụ RFC kinh điển:

~~~text
Client Sec-WebSocket-Key:
dGhlIHNhbXBsZSBub25jZQ==

Server Sec-WebSocket-Accept:
s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Hai giá trị này dành cho **test vector minh họa**. Trong request thật, key phải mới/ngẫu nhiên thay vì hardcode chuỗi trên.

### 4.2. Validation ở phía client

Client phải xác minh response:

- HTTP status là `101 Switching Protocols`;
- `Upgrade` và `Connection` hợp lệ;
- `Sec-WebSocket-Accept` đúng với key mà client đã gửi;
- Subprotocol và extension được chọn phải phù hợp với đề nghị ban đầu;
- TLS certificate/hostname verification đạt nếu dùng `wss`;
- Response không bị coi là WebSocket nếu chỉ là HTTP 200/301/403/404.

Netty `WebSocketClientHandshaker`/`WebSocketClientProtocolHandler` thực hiện phần handshake protocol phù hợp; application không nên tự lấy status 101 làm điều kiện duy nhất để bắt đầu gửi frame.

### 4.3. Handshake không thành công

| Tình huống | Hành vi hợp lý |
|---|---|
| Sai path | HTTP 404 hoặc routing policy tương ứng |
| Client chưa xác thực | HTTP 401/403 theo contract/auth scheme |
| Origin không nằm trong allowlist browser | HTTP 403, không nâng cấp |
| Phiên bản WebSocket không hỗ trợ | Response lỗi handshake, có thể kèm `Sec-WebSocket-Version: 13` |
| Key/Upgrade/Connection sai cú pháp | Reject handshake, không chuyển codec |
| Server đang overload/draining | HTTP 503/429 hoặc từ chối theo policy |
| Client không nhận status 101 hoặc Accept sai | Không gửi WebSocket frames |

Khi reject, kết nối chưa bước vào trạng thái WebSocket. Trả một HTTP response hợp lệ và đóng/giữ socket theo HTTP policy; không đột ngột gửi `TextWebSocketFrame` cho client HTTP.

## 5. WebSocket handshake là chuyển trạng thái, không phải channelActive

Một Netty TCP Channel có thể active **trước khi HTTP handshake bắt đầu**.

~~~mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTING
    TCP_CONNECTING --> HTTP_HANDSHAKE: TCP active
    HTTP_HANDSHAKE --> WEBSOCKET_OPEN: HTTP 101 accepted and validated
    HTTP_HANDSHAKE --> REJECTED: 4xx/5xx, invalid Upgrade, auth denied
    WEBSOCKET_OPEN --> CLOSING: CLOSE frame / timeout / policy
    CLOSING --> CLOSED: close handshake và transport close
    REJECTED --> CLOSED: HTTP close / cleanup
    CLOSED --> [*]
~~~

**Không gửi WebSocket application frames trong `channelActive`**, vì tại thời điểm đó TCP đã kết nối nhưng client/server có thể chưa đàm phán xong WebSocket.

Với Netty:

- Server thường quan sát `WebSocketServerProtocolHandler.ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` hoặc handshake completion event.
- Client thường quan sát `WebSocketClientProtocolHandler.ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
- Chỉ sau sự kiện tương ứng mới nên gửi `TextWebSocketFrame`, `BinaryWebSocketFrame` hoặc khởi động push subscription.
- Handshake failure phải fail request Future/callback, dọn Channel hoặc chuyển chính sách ứng dụng phù hợp.

### 5.1. HTTP handler sau Upgrade thì sao?

`HttpServerCodec` và handshaker không tiếp tục giải mã WebSocket frames thành `FullHttpRequest`. Netty handshaker/protocol handler lắp HTTP/WebSocket codecs theo lifecycle; các bytes sau `101` thuộc framing WebSocket.

Không giữ một handler `SimpleChannelInboundHandler<FullHttpRequest>` như nơi nhận các tin nhắn chat WebSocket. Handler đó nhận HTTP messages, không tự biết `TextWebSocketFrame`.

### 5.2. WebSocket cũng không giữ kết nối mãi mãi

Một phiên WebSocket có thể đóng vì peer gửi CLOSE, client refresh page, idle/pong timeout, reverse proxy, server shutdown, TCP reset hoặc lỗi protocol. Channel active không phải bảo đảm remote application vẫn sống.

Một hệ thống production cần connection registry, cleanup subscription, authentication lifetime, heartbeat và quota. Không coi handshake success là “được bỏ qua toàn bộ lifecycle”.

## 6. Netty pipeline từ HTTP đến WebSocket

Một pipeline server học tập:

~~~text
NioSocketChannel (mỗi TCP connection)
   → HttpServerCodec
   → HttpObjectAggregator(max 64 KiB)
   → UpgradePolicyHandler
   → WebSocketServerProtocolHandler("/ws", "chat.v1", false, maxFrame)
   → WebSocketFrameAggregator(maxMessage)
   → EchoTextFrameHandler

Handshake:
   HTTP request → UpgradePolicyHandler → WebSocketServerProtocolHandler
   101 response ← handshaker (HTTP encoder)
   handshake-complete user event → EchoTextFrameHandler

Sau Upgrade:
   WebSocket frame decoder → protocol/control handling
   → frame aggregator → EchoTextFrameHandler
~~~

Các lớp cần phân biệt:

| Netty component | Vai trò |
|---|---|
| `HttpServerCodec` | Giải mã HTTP/1.1 request và mã hóa HTTP response trong pha handshake |
| `HttpObjectAggregator` | Biến HTTP request chunks thành `FullHttpRequest` có max size |
| `UpgradePolicyHandler` | Kiểm tra path/Origin và chính sách trước khi handshake; không thay authentication |
| `WebSocketServerProtocolHandler` | Đàm phán HTTP Upgrade, WebSocket frame codecs và một số control frames |
| `WebSocketFrameAggregator` | Ghép các fragment của **một WebSocket message** thành frame hoàn chỉnh, có giới hạn |
| `EchoTextFrameHandler` | Xử lý message ứng dụng và gửi response frame |
| `SslHandler` | TLS encrypt/decrypt trên TCP khi dùng `wss`, đặt trước HTTP codec |
| `IdleStateHandler` | Phát idle events để ứng dụng triển khai liveness policy |

### 6.1. Thứ tự handlers có quan trọng không?

Có. HTTP request phải qua HTTP decoder trước khi upgrade handler kiểm tra. Phần policy kiểm soát HTTP headers cần chạy **trước** `WebSocketServerProtocolHandler`, vì khi handshake đã được chấp nhận thì không còn thời điểm thích hợp để reject bằng HTTP 403.

`WebSocketFrameAggregator` nên nằm ở vị trí nhận được các WebSocket frames **sau WebSocket protocol/codec**, trước application handler nếu application chỉ muốn xử lý logical messages hoàn chỉnh.

### 6.2. HttpObjectAggregator và WebSocketFrameAggregator là hai việc khác nhau

| Aggregator | Ghép gì? | Giai đoạn |
|---|---|---|
| `HttpObjectAggregator` | Các HTTP contents của handshake request | Trước Upgrade |
| `WebSocketFrameAggregator` | `Text/Binary` đầu và các `Continuation` fragments cùng một message | Sau Upgrade |

Không dùng HTTP aggregator để gom fragmented WebSocket messages. Không dùng một `ByteToMessageDecoder` tùy tiện để “đọc dòng chat” sau handshake nếu WebSocket frames chưa được giải mã.

### 6.3. Giới hạn frame và message phải khác nhau

WebSocket có thể phân mảnh một logical message thành nhiều frames. `maxFramePayloadLength` chỉ hạn chế payload của **mỗi frame** theo decoder; cần thêm giới hạn **tổng message** trong aggregator hoặc streaming handler.

Ví dụ demo dùng:

~~~text
MAX_HTTP_HANDSHAKE_CONTENT = 64 KiB
MAX_SINGLE_FRAME_PAYLOAD   = 16 KiB
MAX_AGGREGATED_MESSAGE     = 64 KiB
~~~

Những giá trị này là cấu hình minh họa, không phải yêu cầu chuẩn. Trong production, phải có thêm quota số connections, số in-flight business tasks và tổng bytes tất cả clients.

## 7. Chặn yêu cầu không hợp lệ trước handshake

Trong môi trường browser, kiểm tra `Origin` là biện pháp cần thiết để giảm rủi ro cross-site WebSocket hijacking (đặc biệt nếu cookie tự động được gửi). Nhưng `Origin` **không phải authentication**: non-browser clients có thể tự điền bất kỳ giá trị nào.

Ví dụ gate từ chối URI khác `/ws`, method khác GET, Origin lạ. Với demo CLI không gửi Origin, nó cho phép không có Origin; production có thể yêu cầu Origin cho browser clients, và **luôn** cần auth/authorization theo ứng dụng.

~~~java
// UpgradePolicyHandler.java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;

public final class UpgradePolicyHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final String ALLOWED_BROWSER_ORIGIN =
        "https://app.example.test";

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        if (!request.decoderResult().isSuccess()) {
            reject(ctx, request, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        // Demo chọn endpoint /ws chính xác, không hỗ trợ query.
        if (!"/ws".equals(request.uri())) {
            reject(ctx, request, HttpResponseStatus.NOT_FOUND);
            return;
        }

        if (request.method() != HttpMethod.GET) {
            reject(ctx, request, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }

        String origin = request.headers().get(
            HttpHeaderNames.ORIGIN);

        if (origin != null
                && !ALLOWED_BROWSER_ORIGIN.equals(origin)) {
            reject(ctx, request, HttpResponseStatus.FORBIDDEN);
            return;
        }

        // TODO sản phẩm thật: kiểm tra authenticated session/token,
        // authority/host và quyền ứng dụng TRƯỚC handshake.
        // Không chỉ tin Origin hoặc remoteAddress.

        // Input được SimpleChannelInboundHandler auto-release.
        // retain tạo quyền sở hữu cho WebSocket handler kế tiếp.
        ctx.fireChannelRead(request.retain());
    }

    private static void reject(
            ChannelHandlerContext ctx,
            FullHttpRequest request,
            HttpResponseStatus status) {

        FullHttpResponse response = new DefaultFullHttpResponse(
            request.protocolVersion(), status, Unpooled.EMPTY_BUFFER);

        HttpUtil.setContentLength(response, 0);
        response.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

### 7.1. Vì sao request.retain() khi forward?

`SimpleChannelInboundHandler<FullHttpRequest>` mặc định auto-release input sau `channelRead0`. Khi forward đúng object `request` tới protocol handler sau, nó phải có reference ownership hợp lệ, nên gọi `request.retain()` trước `ctx.fireChannelRead(...)`.

Nếu dùng `ChannelInboundHandlerAdapter` và chỉ forward, có thể không cần retain theo cùng mẫu vì adapter **không** tự auto-release. Không pha trộn hai mô hình rồi double-release.

### 7.2. Khi reject HTTP request

Response vẫn là `FullHttpResponse` HTTP, không phải `CloseWebSocketFrame`. Chúng ta chưa hoàn tất WebSocket handshake. Đặt `Connection: close` và close **sau khi response write hoàn tất**.

### 7.3. Cần làm gì thêm khi triển khai thật?

- Authenticate người dùng trước Upgrade; không coi Origin hoặc key là credential.
- Nếu dùng cookies, kiểm tra Origin allowlist và chính sách session/CSRF tương ứng.
- Kiểm tra scheme, Host/authority, proxy forwarding headers chỉ khi có trusted proxy.
- Có rate limit cho handshake, headers, concurrent connections per principal/IP và failed attempts.
- Không truyền bearer token trong URL query nếu dễ bị log; chọn cơ chế browser/non-browser phù hợp.
- Revalidate authorization khi xử lý các business messages nhạy cảm, đặc biệt khi phiên kéo dài.
- Không cho phép client tự chọn room/tenant mà không kiểm tra quyền.

Đây là **security boundary**, không phải thủ tục hình thức trước `101`.

## 8. Java Netty server hoàn chỉnh cho ws:// trên loopback

Mã server dùng Java 11+, Netty 4.1.x. Mỗi TCP connection có riêng `EchoTextFrameHandler` và trạng thái handshake. Handler chỉ echo các text messages đã được aggregate, không xử lý database blocking.

~~~java
// WebSocketEchoServer.java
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
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WebSocketEchoServer {
    public static final int PORT = 8080;
    public static final int MAX_FRAME_BYTES = 16 * 1024;
    public static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args)
            throws InterruptedException {

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {

                        child.pipeline()
                            .addLast("http",
                                new HttpServerCodec())
                            .addLast("httpAggregate",
                                new HttpObjectAggregator(64 * 1024))
                            .addLast("upgradePolicy",
                                new UpgradePolicyHandler())
                            .addLast("websocketProtocol",
                                new WebSocketServerProtocolHandler(
                                    "/ws",
                                    "chat.v1",
                                    false, // Không negotiate extensions.
                                    MAX_FRAME_BYTES))
                            .addLast("wsMessageAggregate",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new EchoTextFrameHandler());
                    }
                });

            listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("WebSocket listening on "
                + listener.localAddress());

            // Main thread được sync; EventLoop callback không được.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Production: drain active WS children và app services
            // có deadline trước khi dừng EventLoopGroups.
        }
    }
}
~~~

### 8.1. Tại sao WebSocketServerProtocolHandler cần path?

WebSocket endpoint `/ws` được dùng khi xác nhận Upgrade. Nó không phải một thư mục tĩnh hoặc HTTP resource để download. Gate phía trước cũng kiểm tra path để các HTTP requests khác nhận response hợp lệ thay vì im lặng rơi vào tail handler.

### 8.2. Tại sao subprotocol là chat.v1?

Ứng dụng có thể định nghĩa schema message riêng, chẳng hạn:

~~~json
{"type":"join","room":"general"}
{"type":"message","room":"general","text":"xin chào"}
~~~

Trong ví dụ echo, `chat.v1` chỉ là tên minh họa để thấy client/server thương lượng. Nó **không tự tạo schema JSON**, validation hay authentication. Production nên định nghĩa rõ payload grammar, version, unsupported commands và error behavior.

### 8.3. Tại sao allowExtensions=false?

Extension negotiation có thể thay đổi framing semantics, RSV bits và tài nguyên xử lý. Chúng ta tắt extensions để tập trung vào RFC 6455 cơ bản. Nếu muốn `permessage-deflate`, cần pipeline/compression support tương ứng và cân nhắc CPU/memory, rủi ro dữ liệu nhạy cảm với compression. Đừng chỉ bật flag mà bỏ qua cơ chế encode/decode và quota.

### 8.4. HTTP limit không phải WebSocket limit

`HttpObjectAggregator(64 KiB)` giới hạn HTTP content được aggregate trong pha handshake; `WebSocketServerProtocolHandler` giới hạn frame payload; `WebSocketFrameAggregator` giới hạn logical message. Một kết nối kéo dài vẫn cần quota riêng cho business queue, lượng outbound pending và tuổi phiên.

## 9. EchoTextFrameHandler: xử lý sau handshake

~~~java
// EchoTextFrameHandler.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class EchoTextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    // Chỉ thuộc một child TCP Channel, không @Sharable.
    private boolean websocketReady;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event == WebSocketServerProtocolHandler
                .ServerHandshakeStateEvent.HANDSHAKE_COMPLETE) {
            websocketReady = true;
            System.out.println("WebSocket handshake accepted: "
                + ctx.channel().remoteAddress());
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (!websocketReady) {
            ctx.close();
            return;
        }

        // WebSocketFrameAggregator đã cung cấp một message text
        // hoàn chỉnh theo giới hạn MAX_MESSAGE_BYTES.
        String message = frame.text();

        // Aggregator chấp nhận nhiều fragments tới 64 KiB, nhưng
        // client demo chỉ nhận tối đa 16 KiB trong MỘT frame.
        // Echo một frame lớn hơn mức đó sẽ làm client reject.
        if (ByteBufUtil.utf8Bytes(message)
                > WebSocketEchoServer.MAX_FRAME_BYTES) {
            ctx.writeAndFlush(
                new TextWebSocketFrame("error:echo-frame-limit"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        // Echo đơn giản không làm tăng kích thước message.
        // Không giữ frame.content() sau callback auto-release.
        ctx.writeAndFlush(new TextWebSocketFrame(message))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        // Dọn subscriptions, timer và leases riêng của connection.
        websocketReady = false;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: log/metric có rate limit, không log payload nhạy cảm.
        ctx.close();
    }
}
~~~

### 9.1. Vì sao lắng nghe userEventTriggered?

`channelActive` chỉ cho biết TCP Channel đã active. Sự kiện `HANDSHAKE_COMPLETE` cho biết HTTP Upgrade đã được Netty chấp nhận và WebSocket pipeline đã chuyển trạng thái.

Không tạo business session hoặc gửi push frames trước khi biết handshake đã thành công. Với ứng dụng dùng authentication gate, nên lập identity/context trước handshake rồi chỉ bật session WebSocket sau event thành công.

### 9.2. Vì sao handler chỉ bắt TextWebSocketFrame?

Netty `WebSocketServerProtocolHandler` thực hiện handshake và xử lý các control frames cơ bản theo cấu hình như ping/pong và close. Handler echo chỉ cần logical text message. Các loại inbound không phải `TextWebSocketFrame` được `SimpleChannelInboundHandler<TextWebSocketFrame>` chuyển tiếp theo pipeline; phải có policy nếu ứng dụng hỗ trợ binary, và không giả định ứng dụng tự nhận mọi Ping/Pong/Close.

Nếu muốn ứng dụng tự nhận control frames hoặc theo dõi Pong RTT, kiểm tra cấu hình protocol handler (ví dụ chính sách drop Pong frames) và đặt control/observer handler phù hợp. Tránh **phản hồi Ping hai lần** khi Netty protocol handler đã xử lý.

### 9.3. Không chặn EventLoop trong message handler

Sai:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    String result = jdbcRepository.load(frame.text()); // Blocking!
    ctx.writeAndFlush(new TextWebSocketFrame(result));
}
~~~

Một EventLoop có thể phục vụ nhiều Channels; blocking JDBC/HTTP call gây latency cho **mọi** kết nối chung EventLoop đó. Đúng hơn: parse thành DTO immutable, offload qua bounded executor hoặc async driver, giữ deadline, rồi dispatch callback về `ctx.executor()` khi cần cập nhật state/ghi response.

### 9.4. Không lưu frame vào Future không có ownership

`SimpleChannelInboundHandler<TextWebSocketFrame>` mặc định auto-release sau callback. Worker thread dùng `frame.content()` sau đó có thể gặp `IllegalReferenceCountException`. Với message nhỏ, lấy `frame.text()` thành String trước khi enqueue thường đơn giản hơn. Với binary, copy/retain có cleanup đầy đủ.

### 9.5. HTTP Upgrade khác HTTP/1.1 keep-alive

Sau `101`, connection thuộc WebSocket. Server không đáp lại các WebSocket messages bằng `FullHttpResponse` hoặc `Connection: keep-alive` nữa. Khi muốn đóng phiên, dùng WebSocket close handshake và TCP lifecycle thích hợp, không coi mỗi text message là một HTTP request mới.

## 10. Client Netty: gửi frame sau handshake thành công

Client cần HTTP codec lúc đầu rồi chuyển sang WebSocket frame codec. Netty cung cấp `WebSocketClientHandshakerFactory` và `WebSocketClientProtocolHandler`, nhờ đó không phải tự xây key/verify Accept hoặc tự thay encoder/decoder sau HTTP `101`.

### 10.1. Client pipeline

~~~text
NioSocketChannel (ws://127.0.0.1:8080/ws)
   ├── HttpClientCodec
   ├── HttpObjectAggregator(64 KiB)
   ├── WebSocketClientProtocolHandler(handshaker V13)
   ├── WebSocketFrameAggregator(64 KiB)
   └── EchoClientTextHandler

TCP connect
   → WebSocketClientProtocolHandler gửi HTTP Upgrade
   → nhận/validate HTTP 101
   → ClientHandshakeStateEvent.HANDSHAKE_COMPLETE
   → EchoClientTextHandler gửi TextWebSocketFrame
   → nhận echoed TextWebSocketFrame
   → CloseWebSocketFrame + close handshake
~~~

### 10.2. Client application handler

~~~java
// EchoClientTextHandler.java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketClientProtocolHandler;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;

public final class EchoClientTextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private final CompletableFuture<String> reply;
    private boolean handshakeComplete;

    public EchoClientTextHandler(CompletableFuture<String> reply) {
        this.reply = reply;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event == WebSocketClientProtocolHandler
                .ClientHandshakeStateEvent.HANDSHAKE_COMPLETE) {
            handshakeComplete = true;

            // HTTP Upgrade hoàn tất: được gửi WebSocket frames.
            ctx.writeAndFlush(
                new TextWebSocketFrame("xin chào Netty"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (!handshakeComplete) {
            reply.completeExceptionally(
                new IllegalStateException("frame before handshake"));
            ctx.close();
            return;
        }

        // Không giữ ByteBuf sau callback auto-release.
        reply.complete(frame.text());
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {
        if (!reply.isDone()) {
            reply.completeExceptionally(new ClosedChannelException());
        }
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        reply.completeExceptionally(cause);
        ctx.close();
    }
}
~~~

Ví dụ chỉ đợi một echo message. Nếu dùng WebSocket để stream liên tục, cần API subscription/queue có giới hạn và state theo connection; một `CompletableFuture<String>` duy nhất không biểu diễn đủ phiên chat dài.

### 10.3. Bootstrap và WebSocketClientHandshaker

~~~java
// WebSocketEchoClient.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshaker;
import io.netty.handler.codec.http.websocketx.WebSocketClientHandshakerFactory;
import io.netty.handler.codec.http.websocketx.WebSocketClientProtocolHandler;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketVersion;

import java.net.URI;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class WebSocketEchoClient {
    private static final int PORT = 8080;

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("ws://127.0.0.1:" + PORT + "/ws");

        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<String> echoed = new CompletableFuture<>();
        Channel channel = null;

        try {
            WebSocketClientHandshaker handshaker =
                WebSocketClientHandshakerFactory.newHandshaker(
                    uri,
                    WebSocketVersion.V13,
                    "chat.v1",
                    false, // Không đề nghị extensions.
                    new DefaultHttpHeaders(),
                    WebSocketEchoServer.MAX_FRAME_BYTES
                );

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("http", new HttpClientCodec())
                            .addLast("httpAggregate",
                                new HttpObjectAggregator(64 * 1024))
                            .addLast("wsClient",
                                new WebSocketClientProtocolHandler(
                                    handshaker))
                            .addLast("wsMessageAggregate",
                                new WebSocketFrameAggregator(
                                    64 * 1024))
                            .addLast("application",
                                new EchoClientTextHandler(echoed));
                    }
                });

            channel = bootstrap.connect("127.0.0.1", PORT)
                .sync().channel();

            // Đợi trong main, không trong EventLoop.
            String result = echoed.get(5, TimeUnit.SECONDS);
            System.out.println("Echo: " + result);

            // CLOSE control frame: protocol handler quản lý
            // closing state theo cấu hình Netty.
            channel.writeAndFlush(
                new CloseWebSocketFrame(1000, "done"))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            channel.closeFuture().await(3, TimeUnit.SECONDS);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Các lớp server/client ví dụ cần được đặt cùng package/source set hoặc thêm imports theo package bạn chọn. Khi server đang chạy, kết quả dự kiến:

~~~text
Echo: xin chào Netty
~~~

Nếu timeout, chưa thể khẳng định server chưa xử lý; handshake hoặc response có thể bị trễ/connection bị đóng.

### 10.4. Một handshaker cho một connection

`WebSocketClientHandshaker` có handshake state gắn với URI, key và response. Mã tạo một handshaker cho một `Channel`. Trong client pool/reconnect manager, mỗi Channel nên có instance handshaker và protocol handler riêng; đừng tái dùng object có mutable handshake state cho nhiều connections.

### 10.5. Client không gửi Text frame trong channelActive

`channelActive` chỉ nghĩa là TCP đã connected. Chỉ gửi `TextWebSocketFrame` sau `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`. Nếu server trả HTTP 403, 404 hoặc 101 sai Accept, client phải fail handshake, không tiếp tục trao đổi WebSocket frames.

### 10.6. wss client cần TLS handler

Đổi URI thành `wss://...` chưa đủ. Client Netty cần `SslHandler` trước `HttpClientCodec`:

~~~java
// Snippet bổ sung, không thay toàn file Bootstrap.
SslContext ssl = SslContextBuilder.forClient().build();

pipeline.addLast("tls",
    ssl.newHandler(channel.alloc(), host, 443));
pipeline.addLast("http", new HttpClientCodec());
pipeline.addLast("websocket",
    new WebSocketClientProtocolHandler(handshaker));
~~~

Cần imports `io.netty.handler.ssl.SslContext`/`SslContextBuilder`, cấu hình đúng host/port, hostname verification, trust store và TLS policies theo môi trường. Không dùng `InsecureTrustManagerFactory` trong production. Server `wss` cũng đặt TLS trước HTTP/Upgrade handlers.

## 11. WebSocket frame: không còn là HTTP message

WebSocket là một framed protocol trên TCP. Netty có các loại frame:

| Netty frame | Opcode | Ý nghĩa |
|---|---|---|
| `TextWebSocketFrame` | 0x1 | Text message fragment, UTF-8 |
| `BinaryWebSocketFrame` | 0x2 | Binary message fragment |
| `ContinuationWebSocketFrame` | 0x0 | Phần tiếp theo của fragmented message |
| `CloseWebSocketFrame` | 0x8 | Bắt đầu/đáp close handshake |
| `PingWebSocketFrame` | 0x9 | Control Ping |
| `PongWebSocketFrame` | 0xA | Control Pong |

### 11.1. Frame header ở mức khái niệm

~~~text
FIN RSV1 RSV2 RSV3 OPCODE | MASK | PAYLOAD_LEN | EXT_LENGTH? | MASK_KEY? | PAYLOAD
 1    1    1    1    4        1          7       optional     4 bytes     N
~~~

- **FIN:** đánh dấu fragment cuối của logical message;
- **RSV bits:** dành cho extensions đã negotiate, không tự bật;
- **Opcode:** Text, Binary, Continuation hoặc control;
- **MASK:** chiều client → server phải mask;
- **Payload length:** hỗ trợ dạng 7 bits hoặc mở rộng 16/64 bits;
- **Masking key:** 4 bytes với masked frames, dùng để XOR payload;
- **Payload:** có thể chỉ là một phần logical message.

Không dùng `new String(rawTcpBytes)` hoặc `readLine` để parse WebSocket: một network read có thể chứa nửa frame, nhiều frames, binary bytes hoặc control frames.

### 11.2. Client mask, server không mask

Đối với RFC 6455 phổ biến:

- Frame từ client tới server **phải mask** bằng key theo yêu cầu ngẫu nhiên;
- Frame từ server tới client **không được mask**;
- Quy tắc vẫn áp dụng với TLS (`wss://`);
- Masking **không phải encryption**. TLS mới bảo vệ confidentiality/integrity;
- Netty client WebSocket encoder thực hiện masking, ứng dụng không phải tự XOR trong production.

### 11.3. TCP read không có WebSocket frame boundary

~~~text
TCP read #1: [nửa header frame A]
TCP read #2: [header còn lại + payload A + frame B]
TCP read #3: [frame C + một phần frame D]

WebSocket decoder:
    → Frame A
    → Frame B
    → Frame C
    → đợi đủ Frame D
~~~

Một lần `writeAndFlush(new TextWebSocketFrame(...))` cũng không bảo đảm remote nhận trọn frame trong một `channelRead`; decoder chịu trách nhiệm framing.

## 12. Fragmentation: một logical message có thể có nhiều frames

Một text message `"xin chào"` có thể gồm:

~~~text
TEXT frame:         FIN=0, payload="xin "
CONTINUATION frame: FIN=1, payload="chào"
~~~

Nếu handler nhận fragment đầu rồi coi đó là toàn message, nghiệp vụ sẽ thấy text bị cắt. Có hai cách thiết kế.

### 12.1. Aggregate logical message với giới hạn

~~~java
pipeline.addLast(
    new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(new EchoTextFrameHandler());
~~~

`WebSocketFrameAggregator` hợp nhất một message phân mảnh, giới hạn **tổng dung lượng**, trước khi gửi vào app handler. Điều này phù hợp cho chat message nhỏ. Nó không thay quota trên tổng connections hay hàng đợi business.

### 12.2. Streaming fragments khi message lớn

Nếu hỗ trợ upload/binary streaming lớn, không nên aggregate hàng trăm MiB cho mỗi client. Khi đó ứng dụng phải quản lý `isFinalFragment`, `ContinuationWebSocketFrame`, byte budget, timeout, UTF-8 validation và cleanup theo state của **một connection/message**.

### 12.3. Control frames có thể xen giữa fragments

~~~text
TEXT(FIN=0, "long-")
PING("p")
CONTINUATION(FIN=1, "message")
~~~

Control frames có payload tối đa **125 bytes** và **không được fragmented**. Handler/protocol stack cần xử lý Ping kịp thời ngay cả khi một data message đang dở.

### 12.4. UTF-8 có thể bị tách ở ranh giới fragment

Một ký tự Unicode nhiều byte có thể bị chia giữa hai fragments. Không decode mỗi fragment độc lập rồi cho rằng đó là một UTF-8 string hợp lệ. Dùng UTF-8 validator/aggregator và đóng đúng mã khi payload không hợp lệ (thường `1007`), thay vì thay thế bytes lỗi trong dữ liệu nhạy cảm.

## 13. Ping, Pong và phát hiện kết nối không còn hoạt động

WebSocket có control frames Ping/Pong để phát hiện một peer có còn phản hồi ở cấp ứng dụng hay không.

~~~text
Client  ---- PING(payload="k1") ----> Server
Client  <--- PONG(payload="k1") ----- Server
~~~

Pong trả lời Ping thường giữ nguyên payload của Ping. Pong không phải application ACK cho nghiệp vụ.

### 13.1. Netty đã xử lý control frames ở đâu?

`WebSocketServerProtocolHandler` và các lớp cơ sở có cơ chế xử lý Ping/Pong và close; hành vi cụ thể như tự phản hồi Ping, có forward Pong hay không phụ thuộc cấu hình/handler. Không tạo thêm một handler tự phát Pong cho mọi Ping nếu protocol handler đã thực hiện, vì có thể gây phản hồi trùng.

Nếu muốn đo RTT hoặc heartbeat theo Pong, đặt observer/handler phù hợp và kiểm tra event flow trên phiên bản Netty đang sử dụng. Handler chỉ nhận `TextWebSocketFrame` sẽ không tự thấy mọi `PongWebSocketFrame`.

### 13.2. IdleStateHandler không tự gửi Ping

~~~java
// Có thể đặt tại vị trí thích hợp trong WS pipeline:
pipeline.addLast("idle",
    new IdleStateHandler(0, 20, 0));
~~~

`IdleStateHandler` phát idle user event; nó không tự gửi Ping và cũng không tự đóng connection. Một handler quản lý liveness cần theo dõi heartbeat deadline, gửi `PingWebSocketFrame` nếu policy yêu cầu, và đóng kết nối khi không có phản hồi sau khoảng thời gian hợp lý.

### 13.3. Không giữ một thread cho mỗi WebSocket connection

Một Netty EventLoop phục vụ nhiều Channels. Timers nên được schedule có giới hạn trên EventLoop hoặc hệ thống scheduling chung, không tạo `Thread.sleep` hay một Java thread riêng cho từng browser tab. Kế hoạch heartbeat phải xét mobile sleep, proxy idle timeout, CPU và bandwidth.

### 13.4. TCP keepalive khác WebSocket heartbeat

`SO_KEEPALIVE` sử dụng probe của kernel TCP theo OS policy, trong khi WebSocket Ping/Pong là application protocol frames. Cả hai không chứng minh user session còn hợp lệ hoặc một command đã commit; việc xác thực và transaction acknowledgment thuộc tầng business.

## 14. WebSocket Close handshake và kết thúc TCP Channel

WebSocket có `CloseWebSocketFrame` riêng để báo ý định kết thúc phiên. Nếu có thể đóng lịch sự, hai phía thường trao đổi Close frames trước khi đóng transport.

~~~mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: CLOSE(code=1000, reason="done")
    B-->>A: CLOSE(code=1000)
    Note over A,B: Không tiếp tục gửi data frames
    A-xB: Kết thúc transport (TCP/TLS)
~~~

Thông thường:

1. Một phía gửi Close frame và ngừng tạo data frames mới.
2. Phía nhận trả Close frame nếu chưa gửi.
3. Khi close handshake hoàn thành, đóng TCP/TLS theo policy.
4. Nếu peer không hồi đáp, dùng deadline rồi force-close, không giữ Channel vô hạn.

### 14.1. Một số close status codes

| Mã | Ý nghĩa |
|---|---|
| `1000` | Normal closure |
| `1001` | Going away, ví dụ rời trang hoặc shutdown |
| `1002` | Protocol error |
| `1003` | Unsupported data |
| `1007` | Invalid payload data, ví dụ UTF-8 lỗi |
| `1008` | Policy violation |
| `1009` | Message too big |
| `1011` | Server gặp unexpected condition |

Các mã `1005`, `1006` và `1015` được reserved/định nghĩa đặc biệt trong API và **không được truyền như close status trên wire**. `1006` thường xuất hiện ở trạng thái client/log để biểu thị mất kết nối mà không nhận được Close frame hợp lệ.

### 14.2. Gửi Close rồi chờ theo protocol

~~~java
// Chỉ gọi khi WS handshake đã hoàn thành.
ctx.writeAndFlush(
    new CloseWebSocketFrame(1000, "normal"))
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Production: theo dõi close-response và timeout.
// Không gọi sync()/await() trong EventLoop.
~~~

Đoạn trên chỉ cho thấy thao tác **khởi tạo** close. Bản thân nó chưa mô tả toàn bộ close state machine; Netty protocol handler và application phải phối hợp chờ phản hồi, dọn connection state rồi kết thúc transport.

### 14.3. Đóng ngay trước write có thể làm mất Close frame

~~~java
ctx.writeAndFlush(new CloseWebSocketFrame(1000, "bye"));
ctx.close(); // Có thể cắt ngắn write hoặc bỏ qua handshake.
~~~

Force-close vẫn hợp lý khi gặp protocol violation nghiêm trọng, resource exhaustion hoặc deadline shutdown. Nhưng phải phân biệt **graceful close** với **abort**.

### 14.4. channelInactive không yêu cầu từng nhận Close frame

TCP connection có thể bị reset, browser crash hoặc mất mạng. `channelInactive` phải dọn hết subscriptions, pending Futures, timers và buffer leases kể cả khi không thấy `CloseWebSocketFrame`. Nếu chỉ cleanup trong nhánh Close, application sẽ rò tài nguyên khi transport mất bất ngờ.

## 15. WebSocket chỉ là transport của application messages

WebSocket định nghĩa cách gửi/nhận text và binary frames, nhưng không tự định nghĩa JSON schema, authorization, correlation hay retry.

Một protocol chat có thể định nghĩa:

~~~json
{"type":"join","room":"general"}
{"type":"message","id":"m-001","room":"general","text":"xin chào"}
{"type":"ack","id":"m-001","status":"received"}
~~~

Các bản tin này chỉ là ví dụ **application contract**; echo server ở trên không tự triển khai room, persistence hay ACK. Hệ thống thật cần:

- Parse message với byte/depth/field-count limits;
- Xác thực người dùng và quyền truy cập từng room/command;
- Giới hạn message rate theo user/session;
- Bounded in-flight processing, timeout và cleanup;
- Message IDs/idempotency keys nếu retry có side effect;
- Application acknowledgment nếu cần biết server đã xử lý;
- Không đưa credential, toàn bộ payload hoặc token vào log mặc định;
- Đóng connection khi phiên authentication hết hạn hoặc bị thu hồi theo policy.

### 15.1. WebSocket không tự bảo đảm exactly-once

TCP truyền bytes đáng tin cậy trong vòng đời một connection hợp lệ, nhưng nếu connection đóng ngay sau khi client gửi message, client có thể không biết server đã commit side effect hay chưa. Reconnect rồi gửi lại có nguy cơ thực thi hai lần.

Khi yêu cầu exactly-once hoặc effectively-once, ứng dụng cần transaction semantics, deduplication và idempotency key. `ChannelFuture` write success, Ping/Pong hoặc server echo không tự thay thế application ACK có ý nghĩa nghiệp vụ.

### 15.2. ChannelId, Origin và Sec-WebSocket-Key không phải identity

`Channel.id()` nhận diện một kết nối local, thay đổi khi reconnect. `Origin` là chính sách bảo vệ browser context nhưng có thể được non-browser client giả mạo. `Sec-WebSocket-Key` là handshake nonce. Tất cả đều không phải authenticated principal.

Nếu có user permissions, dùng identity đã xác thực và gắn nó với connection context được quản lý; reauthorize messages khi cần.

### 15.3. Subprotocol không thay schema validation

Server và client có thể thương lượng `Sec-WebSocket-Protocol: chat.v1`. Giá trị này giúp phân biệt application protocol/version, nhưng mọi message vẫn phải validate schema và authorization. Client tuyên bố `chat.v1` không có nghĩa nó được quyền gửi command bất kỳ.

## 16. Backpressure, EventLoop và ByteBuf lifetime khi connection lâu dài

WebSocket khác một HTTP request/response ngắn: một connection có thể sống hàng giờ, trong khi lượng outbound data từ server lớn hơn tốc độ client đọc.

### 16.1. Hai loại giới hạn độc lập

| Tầng | Rủi ro | Biện pháp |
|---|---|---|
| HTTP handshake | Slowloris hoặc header quá lớn | Max header size, request deadline, connection quota |
| WebSocket frame | Payload cực lớn | `maxFramePayloadLength` |
| Fragmented logical message | Nhiều fragments nhỏ tạo message rất lớn | `WebSocketFrameAggregator` có max |
| Application JSON | Parser sâu/fields quá nhiều | JSON parser limits và validation |
| Business async | Hàng đợi worker vô hạn | Bounded executor/admission quota |
| Outbound write | Client đọc chậm, pending bytes tăng | `WriteBufferWaterMark`, writable events, bounded queues |
| Session lifetime | Registry/timers không cleanup | Lifecycle owner, idle/heartbeat timeout |
| Toàn server | Rất nhiều WebSocket connections | Global/max per principal quotas, metrics |

### 16.2. Channel.isWritable không có nghĩa peer đã nhận

~~~java
if (!ctx.channel().isWritable()) {
    // Không tiếp tục tạo vô hạn outbound messages.
    // Drop, reject, coalesce hoặc lưu bounded queue theo policy.
}
~~~

`Channel.isWritable()` phản ánh writable state của local outbound buffer theo Netty watermarks; nó không phải ACK của browser/application. `writeAndFlush` Future completion cũng không chứng minh business message đã được đọc/hiển thị.

### 16.3. Không block EventLoop để đợi writable

Sai:

~~~java
while (!ctx.channel().isWritable()) {
    Thread.sleep(10); // Chặn EventLoop, làm hại nhiều connections.
}
~~~

Đúng hơn: quan sát `channelWritabilityChanged`, ngừng producer, xả bounded queue khi writable hoặc drop messages có tính chất realtime không cần tích lũy. Nếu dùng async producer, quản lý cancellation/deadline và quota cả theo bytes, không chỉ số lượng messages.

### 16.4. Reference counting của WebSocket frames

`TextWebSocketFrame` và `BinaryWebSocketFrame` chứa `ByteBuf`, có reference counting. Với `SimpleChannelInboundHandler<TextWebSocketFrame>`, input frame được auto-release sau callback.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String snapshot = frame.text(); // Copy/convert trước khi async.
    applicationExecutor.execute(() -> process(snapshot));

    // Không giữ frame.content() sau callback mặc định.
}
~~~

Nếu muốn forward chính `WebSocketFrame` qua pipeline, hiểu rõ auto-release/`retain()`. Nếu chuyển sang worker queue với retained buffer, phải release đúng một lần ở success, failure, rejection, cancellation, timeout và shutdown.

### 16.5. Outbound ownership sau writeAndFlush

~~~java
TextWebSocketFrame outbound =
    new TextWebSocketFrame("hello");

ctx.writeAndFlush(outbound);

// Không outbound.release() sau khi message đã bàn giao.
// Netty pipeline/transport quản lý lifetime outbound.
~~~

Nếu tạo buffer rồi phát hiện lỗi **trước** khi gọi write, caller sở hữu buffer và phải cleanup. Không cố release một message đã chuyển ownership rồi trông đợi “ngăn leak”; đó thường là nguồn double-release.

### 16.6. Async callback từ worker thread

Netty write API hỗ trợ gọi từ ngoài EventLoop, nhưng nếu callback thay đổi mutable state per Channel, hãy điều phối về owner EventLoop để tránh race:

~~~java
service.computeAsync(snapshot).whenComplete((result, failure) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Connection đã đóng; không write muộn.
        }

        if (failure != null) {
            // Mapping lỗi an toàn theo application protocol.
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame(result))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    });
});
~~~

Đây là mô hình điều phối, không bao gồm reject/cancellation của executor: production phải xử lý `RejectedExecutionException` khi event loop shutdown và giới hạn toàn bộ work đang chạy. Đừng hoàn tất future/callback nặng trực tiếp trên EventLoop nếu nó kích hoạt blocking user code.

## 17. Kiểm thử handshake và chuyển codec theo đúng ranh giới

Một test chỉ gọi `EchoTextFrameHandler.channelRead0(new TextWebSocketFrame(...))` chứng minh được logic echo, **nhưng không chứng minh được** HTTP Upgrade, `Sec-WebSocket-Accept` hay WebSocket masking. Cần ít nhất hai cấp kiểm thử:

| Cấp kiểm thử | Input | Điều được chứng minh |
|---|---|---|
| Pure application handler | `TextWebSocketFrame` đã decode | Logic nghiệp vụ, ownership, outbound type |
| EmbeddedChannel full pipeline | Raw HTTP bytes rồi raw WebSocket bytes | HTTP decoder, policy, handshake, codec transition và framing |
| Socket loopback integration | TCP bytes qua kernel/network stack | Bind/connect, handshake thật, timing, half-close |
| WSS/TLS integration | TLS handshake + Upgrade + frames | Certificate/hostname/TLS pipeline |
| Load/fault test | Slow client, reconnect, invalid frame, proxy | Backpressure, timeout, protocol failure, cleanup |

Với bài học này, một `EmbeddedChannel` chứa đủ HTTP codec, gate, WS protocol handler, WS aggregator và echo handler sẽ cho phép gửi **raw HTTP/1.1 request** rồi tiếp tục **raw masked client WebSocket frames trên cùng Channel**.

### 17.1. RFC handshake test vector

Chuỗi dùng trong test:

~~~text
Sec-WebSocket-Key:
  dGhlIHNhbXBsZSBub25jZQ==

Sec-WebSocket-Accept:
  s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Test key cố định là hợp lý để đối chiếu thuật toán; đừng hardcode key khi phát request từ client thật. Netty `WebSocketClientHandshaker` tạo key ngẫu nhiên cho handshake thực tế.

### 17.2. Cách tạo HTTP request

~~~java
String request =
    "GET /ws HTTP/1.1\r\n"
    + "Host: 127.0.0.1:8080\r\n"
    + "Upgrade: websocket\r\n"
    + "Connection: Upgrade\r\n"
    + "Sec-WebSocket-Version: 13\r\n"
    + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
    + "Sec-WebSocket-Protocol: chat.v1\r\n"
    + "\r\n";
~~~

`\r\n\r\n` kết thúc HTTP header section, không kết thúc WebSocket connection. Nếu server chấp nhận, bytes tiếp theo là frame stream của WebSocket.

## 18. EmbeddedChannel: từ raw HTTP tới raw WebSocket frame

Đây là test JUnit 5 cho pipeline ở mục 8. Các helper tạo một frame client có MASK bit đúng và masking key cố định **chỉ để test deterministic**; client production phải tạo key ngẫu nhiên cho từng frame bằng Netty encoder.

### 18.1. Bộ test đầy đủ

~~~java
// WebSocketUpgradePipelineTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

final class WebSocketUpgradePipelineTest {
    private static final String KEY =
        "dGhlIHNhbXBsZSBub25jZQ==";
    private static final String ACCEPT =
        "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=";

    private static EmbeddedChannel server(
            AtomicBoolean handshakeComplete) {

        return new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(64 * 1024),
            new UpgradePolicyHandler(),
            new WebSocketServerProtocolHandler(
                "/ws", "chat.v1", false, 16 * 1024),
            new WebSocketFrameAggregator(64 * 1024),

            // Quan sát event mà không nuốt event của app handler.
            new ChannelInboundHandlerAdapter() {
                @Override
                public void userEventTriggered(
                        ChannelHandlerContext ctx,
                        Object evt) throws Exception {

                    if (evt == WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE) {
                        handshakeComplete.set(true);
                    }
                    super.userEventTriggered(ctx, evt);
                }
            },
            new EchoTextFrameHandler()
        );
    }

    private static String httpUpgrade(
            String path, String origin) {

        return "GET " + path + " HTTP/1.1\r\n"
            + "Host: 127.0.0.1:8080\r\n"
            + "Upgrade: websocket\r\n"
            + "Connection: Upgrade\r\n"
            + "Sec-WebSocket-Version: 13\r\n"
            + "Sec-WebSocket-Key: " + KEY + "\r\n"
            + "Sec-WebSocket-Protocol: chat.v1\r\n"
            + (origin == null
                ? ""
                : "Origin: " + origin + "\r\n")
            + "\r\n";
    }

    /**
     * Gom các outbound ByteBuf của EmbeddedChannel thành bytes
     * để kiểm tra HTTP response hoặc WS frame trên wire.
     * readOutbound() chuyển ownership của từng ByteBuf cho test.
     */
    private static ByteBuf drainBytes(EmbeddedChannel ch) {
        ByteBuf joined = Unpooled.buffer();
        Object outbound;

        while ((outbound = ch.readOutbound()) != null) {
            if (!(outbound instanceof ByteBuf)) {
                ReferenceCountUtil.release(outbound);
                joined.release();
                throw new AssertionError(
                    "Unexpected outbound message type");
            }

            ByteBuf part = (ByteBuf) outbound;
            try {
                joined.writeBytes(
                    part, part.readerIndex(), part.readableBytes());
            } finally {
                part.release();
            }
        }

        return joined; // Caller release joined.
    }

    private static String performUpgrade(
            EmbeddedChannel ch, String path, String origin) {

        byte[] http = httpUpgrade(path, origin)
            .getBytes(StandardCharsets.US_ASCII);

        // Giả lập HTTP headers bị chia qua hai TCP read chunks.
        int first = 21;
        ch.writeInbound(
            Unpooled.copiedBuffer(http, 0, first));

        // Chưa đủ headers, chưa có response handshake.
        assertNull(ch.readOutbound());

        ch.writeInbound(
            Unpooled.copiedBuffer(
                http, first, http.length - first));
        ch.runPendingTasks();

        ByteBuf response = drainBytes(ch);
        try {
            return response.toString(StandardCharsets.US_ASCII);
        } finally {
            response.release();
        }
    }

    /**
     * Tạo một WebSocket frame từ CLIENT, với MASK bit.
     * Chỉ hỗ trợ payload ngắn, không hỗ trợ extended length.
     */
    private static ByteBuf maskedFrame(
            int opcode, boolean fin, String text) {

        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        if (payload.length > 125) {
            throw new IllegalArgumentException(
                "test helper supports <=125 bytes");
        }

        // Fixed mask CHỈ trong test, không dùng với client thật.
        byte[] mask = new byte[] {1, 2, 3, 4};

        ByteBuf wire = Unpooled.buffer(
            2 + mask.length + payload.length);

        wire.writeByte((fin ? 0x80 : 0) | opcode);
        wire.writeByte(0x80 | payload.length);
        wire.writeBytes(mask);

        for (int i = 0; i < payload.length; i++) {
            wire.writeByte(
                (payload[i] ^ mask[i % mask.length]) & 0xff);
        }
        return wire;
    }

    /**
     * Parse outbound TEXT frame đơn giản của SERVER.
     * Giả định payload <126 bytes cho các tests dưới đây.
     */
    private static String readServerText(ByteBuf wire) {
        assertEquals(0x81, wire.readUnsignedByte());

        int second = wire.readUnsignedByte();
        assertEquals(0, second & 0x80,
            "server must not mask outgoing frames");
        int n = second & 0x7f;
        assertTrue(n < 126);
        assertEquals(n, wire.readableBytes());

        return wire.readCharSequence(
            n, StandardCharsets.UTF_8).toString();
    }

    @Test
    void validUpgradeReturns101AndCompletesHandshake() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            assertFalse(ready.get());
            assertTrue(ch.isActive()); // TCP active trước handshake.

            String reply = performUpgrade(ch, "/ws", null);
            String lower = reply.toLowerCase(Locale.ROOT);

            assertTrue(reply.startsWith(
                "HTTP/1.1 101 Switching Protocols"));
            assertTrue(lower.contains("upgrade: websocket"));
            assertTrue(lower.contains("connection: upgrade"));
            assertTrue(lower.contains(
                "sec-websocket-accept: "
                    + ACCEPT.toLowerCase(Locale.ROOT)));
            assertTrue(lower.contains(
                "sec-websocket-protocol: chat.v1"));

            assertTrue(ready.get()); // WS ready sau HTTP 101.
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void disallowedOriginReceivesHttp403NotWebSocketFrame() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            String response = performUpgrade(
                ch, "/ws", "https://evil.example.test");

            assertTrue(response.startsWith("HTTP/1.1 403"));
            assertFalse(ready.get());
            ch.runPendingTasks();
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void maskedTextAfterUpgradeIsEchoedAsUnmaskedFrame() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);
            assertTrue(ready.get());

            // Một raw MASKED text frame của client.
            ch.writeInbound(maskedFrame(0x1, true, "hello"));

            ByteBuf outbound = drainBytes(ch);
            try {
                assertEquals("hello", readServerText(outbound));
            } finally {
                outbound.release();
            }
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedTextIsOneLogicalMessage() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);

            // TEXT đầu chưa FIN.
            ch.writeInbound(maskedFrame(0x1, false, "xin "));
            assertNull(ch.readOutbound());

            // CONTINUATION cuối cùng có FIN.
            ch.writeInbound(maskedFrame(0x0, true, "chào"));

            ByteBuf outbound = drainBytes(ch);
            try {
                assertEquals("xin chào",
                    readServerText(outbound));
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void pingIsAnsweredByProtocolHandler() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            performUpgrade(ch, "/ws", null);
            assertTrue(ready.get());

            ch.writeInbound(maskedFrame(0x9, true, "k1"));

            ByteBuf outbound = drainBytes(ch);
            try {
                // Pong: FIN(1) + opcode 0xA.
                assertEquals(0x8A, outbound.readUnsignedByte());

                int second = outbound.readUnsignedByte();
                assertEquals(0, second & 0x80);
                assertEquals(2, second & 0x7f);

                assertEquals("k1", outbound.readCharSequence(
                    2, StandardCharsets.UTF_8).toString());
            } finally {
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void nonWebSocketPathGetsHttp404() {
        AtomicBoolean ready = new AtomicBoolean();
        EmbeddedChannel ch = server(ready);

        try {
            String response = performUpgrade(ch, "/other", null);
            assertTrue(response.startsWith("HTTP/1.1 404"));
            assertFalse(ready.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 18.2. Những gì bộ test xác minh

- TCP Channel đã active trước handshake nhưng app chưa được phép gửi WS frames;
- HTTP header bị chia qua hai `writeInbound` vẫn được `HttpServerCodec` parse đúng;
- Response có status `101` và `Sec-WebSocket-Accept` khớp test vector;
- Subprotocol `chat.v1` được trả khi được hai phía đồng ý;
- Origin bị từ chối tạo HTTP `403`, không phát WebSocket frame;
- Sau Upgrade, **cùng EmbeddedChannel** nhận raw client masked frames rồi xuất server unmasked frame;
- Text message phân mảnh không bị xử lý nửa chừng;
- Ping được protocol handler xử lý thành Pong theo cấu hình demo;
- Path khác không bị nâng cấp.

### 18.3. Vì sao test dùng mask cố định?

Trong test, masking key được hardcode để dễ đối chiếu bytes và không phụ thuộc random seed. Điều này chỉ đúng cho **test fixture**. RFC 6455 yêu cầu client frame masking key phù hợp về tính ngẫu nhiên trong thực tế; Netty client encoder sẽ làm việc đó. Không copy helper này thành production WebSocket client.

### 18.4. Vì sao cần drain nhiều ByteBuf?

Netty outbound encoder có thể xuất HTTP response headers hoặc WS frame header và payload thành nhiều `ByteBuf`. Test không được giả định một `readOutbound()` tương đương một HTTP response hay một WebSocket frame; cần ghép bytes theo thứ tự, rồi parse theo protocol.

Sau khi `readOutbound()` trả một `ByteBuf`, test sở hữu buffer đó và phải `release()`; còn bytes input đã viết qua `writeInbound` thuộc pipeline, không release lại từ caller.

### 18.5. Không nên dùng EmbeddedChannel làm bằng chứng TLS hoạt động

`EmbeddedChannel` kiểm tra in-memory codec/handler. Nó không thực hiện TCP accept, TLS certificate validation, reverse proxy behavior hay kernel-level I/O. Hãy bổ sung integration test mở socket thật hoặc dùng WebSocket client chuẩn với TLS trust kiểm tra đúng.

## 19. Kiểm tra từ browser và qua reverse proxy

Browser có WebSocket API và tự xử lý Upgrade headers, masking và control frames ở tầng protocol; JavaScript ứng dụng không tự tạo `Sec-WebSocket-Key` hay raw `Connection: Upgrade`.

~~~javascript
// Chạy từ một trang có Origin được server chấp nhận.
const ws = new WebSocket("ws://127.0.0.1:8080/ws", ["chat.v1"]);

ws.addEventListener("open", () => {
  console.log("connected, protocol:", ws.protocol);
  ws.send("xin chào Netty");
});

ws.addEventListener("message", (event) => {
  console.log("received:", event.data);
});

ws.addEventListener("error", () => {
  // Browser không nhất thiết bộc lộ HTTP handshake error chi tiết.
  console.log("WebSocket error");
});

ws.addEventListener("close", (event) => {
  console.log(event.code, event.reason, event.wasClean);
});
~~~

**Chú ý:** Demo `UpgradePolicyHandler` chỉ chấp nhận Origin `https://app.example.test` hoặc Origin vắng mặt (cho non-browser CLI). Nếu trang development có Origin `http://localhost:3000`, handshake bị 403. Muốn test browser, hãy thêm **Origin tin cậy cụ thể** vào allowlist hoặc phục vụ trang từ origin được chấp nhận; không mở `Access-Control-Allow-Origin: *` rồi cho rằng đã an toàn cho WebSocket.

### 19.1. Browser không tùy ý đặt Authorization header

WebSocket browser API thông thường không cho JavaScript đặt raw custom HTTP headers như `Authorization` tùy ý. Xác thực có thể dùng cookie/session được kiểm tra (kèm Origin validation), một cơ chế token phù hợp browser, hoặc bước xác thực sau khi mở connection theo security contract.

Nếu truyền token trong URL query, lưu ý rò rỉ qua access log, proxy, trace và metrics. Nếu lạm dụng `Sec-WebSocket-Protocol` làm nơi chứa token, có thể sai ý nghĩa negotiated subprotocol và làm lộ dữ liệu trong handshake metadata. Không coi hai cách này là mặc định an toàn.

### 19.2. Trang HTTPS thường phải dùng WSS

Một trang HTTPS kết nối `ws://` có thể bị browser từ chối do mixed-content rules. Production nên dùng `wss://` và chứng chỉ TLS tin cậy. Loopback `ws://127.0.0.1` trong ví dụ chỉ phục vụ phát triển.

### 19.3. Reverse proxy phải giữ đúng Upgrade

~~~text
Browser
   │ TLS/WSS
   ▼
Reverse proxy / load balancer
   │ HTTP/1.1 Upgrade, chuyển bytes hai chiều sau 101
   ▼
Netty WebSocket server
~~~

Proxy cần:

- Forward HTTP/1.1 `Upgrade` và `Connection` đúng cho từng hop;
- Không tiếp tục parse data sau `101` như HTTP request mới;
- Có idle/read/write timeouts phù hợp WebSocket sống lâu;
- Rate-limit connections và HTTP handshake failures;
- Không tin `X-Forwarded-*` headers do client tùy ý gửi nếu không qua trusted proxy;
- Forward/apply identity session và Origin policy nhất quán;
- Không tự giả định HTTP/2 extended CONNECT có cùng wire protocol với HTTP/1.1 101.

### 19.4. Socket/WSS integration test cần gì?

Sau khi chạy server/client thật, cần kiểm tra: TCP connect, TLS handshake nếu WSS, HTTP 101/Accept, negotiated subprotocol, masked/unmasked frames, fragmentation, Ping/Pong, Close/timeout, reconnect, slow consumer, proxy idle timeout và security rejects.

Một test chỉ thấy 101 chưa chứng minh framing, masking, authorization và cleanup sau nhiều giờ đều đúng. `EmbeddedChannel` bổ trợ logic, integration test kiểm chứng socket/TLS/proxy behavior.

## 20. Troubleshooting và quan sát khi vận hành

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
|---|---|---|
| TCP connect được nhưng Text frame bị reject | Gửi trước WS handshake complete | Chờ đúng handshake event |
| Client nhận HTTP 200/403/404 thay vì 101 | Sai endpoint, auth, Origin hoặc proxy | Xem HTTP Upgrade request/response |
| Nhận 101 nhưng client không cho OPEN | Accept/subprotocol/extension sai | Verify bằng Netty handshaker |
| Browser 403, Java CLI hoạt động | Origin allowlist khác nhau | Kiểm tra Origin và session |
| Server báo protocol error sau Upgrade | Masking/RSV/length/opcode sai | Dùng WS decoder và kiểm tra protocol |
| Chỉ xử lý được nửa text message | Quên continuation/FIN | Dùng aggregator hoặc fragmentation state |
| Tiếng Việt/emoji bị lỗi | UTF-8 decode sai ở fragment boundary | Validate toàn logical message |
| Một Ping sinh hai Pong | App và Netty đều trả lời | Kiểm tra control-frame handler |
| App không quan sát được Pong | Protocol handler tự tiêu thụ/drop Pong | Điều chỉnh observer/config |
| Close frame đã gửi mà socket không đóng | Chưa timeout/close state cleanup | Quản lý closing state + deadline |
| channelInactive đến mà không có Close | Peer crash, RST, proxy/mạng | Cleanup trong channelInactive |
| Direct memory tăng theo uptime | Retained frames, unbounded queues | Leak detector, ownership audit |
| WSS thất bại | Thiếu TLS handler hoặc chứng chỉ lỗi | TLS/hostname verification |
| Proxy ngắt sau vài phút | Idle/read timeout ngắn | Heartbeat hợp lý, proxy policy |
| Slow browser làm server OOM | Outbound backlog không giới hạn | Watermark, bounded queue, drop/close |
| Mọi client đều chậm sau một message | Blocking I/O trên EventLoop | Async service/bounded worker pool |
| Reconnect tạo subscription trùng | Lifecycle/cancellation không dọn | Registry cleanup và session identity |
| Người dùng đọc room không có quyền | Bỏ authorization theo message | Per-command ACL và principal |
| Retry message gây side effect hai lần | Thiếu deduplication | Idempotency key/application ACK |

### 20.1. Debug theo thứ tự các lớp

1. **Network:** DNS, TCP port, firewall, proxy có kết nối được không?
2. **TLS nếu WSS:** Certificate/hostname/trust/handshake hợp lệ?
3. **HTTP:** Request GET/path/Host/Upgrade/Connection/Version/Key đúng?
4. **Security gate:** Origin và authentication/authorization có được chấp nhận?
5. **Handshake:** HTTP `101`, Accept, subprotocol và extension hợp lệ?
6. **Pipeline:** HTTP encoder/decoder đã chuyển sang WebSocket codecs?
7. **Frame:** Mask chiều client, opcode/FIN/length/RSV và UTF-8?
8. **Business:** Schema, message quotas, ACL, idempotency?
9. **Liveness:** Ping/Pong/Close, channelInactive và timers cleanup?
10. **Capacity:** EventLoop latency, worker queue, pending outbound bytes, direct memory?

### 20.2. Metrics nên theo dõi

- `ws_handshake_attempt_total`, `ws_handshake_rejected_total` theo reason;
- `ws_active_connections` và connection lifetime;
- `ws_frames_in_total`/`frames_out_total` theo type;
- `ws_messages_in_total`/`messages_out_total`;
- `ws_decode_errors_total`, oversized frames/messages;
- `ws_close_total` theo code/reason chuẩn hóa;
- Ping/Pong RTT, heartbeat timeouts;
- Per-Channel pending outbound bytes, non-writable duration;
- Application queue depth, message processing latency;
- EventLoop task latency và ByteBuf leak warnings.

Tránh labels chứa full URI có token, raw client IP, request ID, session ID hoặc message payload. Log handshake/body theo chính sách dữ liệu nhạy cảm, sampling và rate-limit.

## 21. Bài tập thực hành

### Bài tập 1 — Truy vết HTTP Upgrade

Vẽ sơ đồ từ TCP connect, HTTP GET Upgrade, HTTP 101, handshake-complete event, hai data frames và Close handshake. Chỉ rõ lúc nào cùng `NioSocketChannel` chuyển từ HTTP parser sang WebSocket codec.

### Bài tập 2 — Tính Sec-WebSocket-Accept

Cho `Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==` và GUID RFC 6455. Viết một unit test tính Base64(SHA-1(key-string + GUID)) rồi so sánh kết quả. Giải thích vì sao không lấy bytes đã Base64-decode làm input của phép nối.

### Bài tập 3 — HTTP handshake bị thiếu header

Thử lần lượt thiếu `Connection: Upgrade`, thiếu `Sec-WebSocket-Key`, `Sec-WebSocket-Version` không được hỗ trợ, request method POST và path khác `/ws`. Phân loại lỗi phải reject ở HTTP phase, không gửi `TextWebSocketFrame`.

### Bài tập 4 — Origin và cookie session

Một trang ở `https://evil.example.test` kết nối tới WebSocket server và browser tự mang cookie session. Thiết kế Origin allowlist, session validation và per-room ACL để ngăn cross-site WebSocket hijacking. Giải thích tại sao Origin không phải credentials.

### Bài tập 5 — Dựng Netty pipeline

Viết `HttpServerCodec` → `HttpObjectAggregator` → security gate → `WebSocketServerProtocolHandler` → `WebSocketFrameAggregator` → application handler. Mô tả message type đi qua từng handler trước và sau handshake.

### Bài tập 6 — Handshake event trên client

Triển khai một `WebSocketClientProtocolHandler` và `EchoClientTextHandler`. Vì sao gọi `ctx.writeAndFlush(new TextWebSocketFrame(...))` trong `channelActive` chưa an toàn? Chuyển lệnh gửi vào `ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.

### Bài tập 7 — Masked WebSocket frame

Trong `EmbeddedChannel`, tạo raw client frame TEXT với FIN=1, MASK=1, masking key 4 bytes và payload `hello`. Xác minh sau HTTP 101 server xuất frame TEXT không mask, payload đúng.

### Bài tập 8 — Fragmentation và control interleaving

Gửi một TEXT fragment FIN=0, một Ping và một CONTINUATION FIN=1. Chứng minh application chỉ nhận một logical text message, Ping được xử lý và không có lỗi UTF-8 khi ký tự nhiều bytes bị chia ở ranh giới fragment.

### Bài tập 9 — Binary ByteBuf ownership

Thêm handler cho `BinaryWebSocketFrame`. Chuyển payload sang bounded worker pool bằng copy hoặc retain/release có cleanup ở tất cả nhánh success, failure, queue reject, cancel và channelInactive. Viết test với leak detector.

### Bài tập 10 — Heartbeat và timeout

Thiết kế Ping khi reader/writer idle trong khoảng phù hợp, giữ một deadline chờ Pong. Không tạo thread riêng cho từng Channel, không trả Pong hai lần nếu protocol handler đã xử lý. Xác minh khi peer không phản hồi thì connection được close và cleanup.

### Bài tập 11 — Close handshake

Client gửi Close code 1000, server phản hồi Close và ngừng phát data frames mới. Thử peer không trả lời, sau deadline force-close; đảm bảo cleanup chạy dù không nhận Close.

### Bài tập 12 — Slow consumer

Server cần push 10 notifications/giây đến 20.000 WebSocket connections. Một phần clients chỉ đọc 1 notification/phút. Thiết kế bounded outbound queue, watermarks, coalescing/drop và disconnect policy để không làm đầy direct memory.

### Bài tập 13 — WSS và reverse proxy

Nâng server từ `ws://` loopback lên `wss://` sau reverse proxy. Vẽ TLS terminator, Upgrade forwarding, authentication, Origin, idle timeout và log redaction. Kiểm thử certificate/hostname validation đúng thay vì tắt kiểm tra TLS.

### Bài tập 14 — Reconnect và idempotency

Một client gửi lệnh tạo đơn hàng rồi mất kết nối trước ACK. Khi reconnect, làm sao biết server đã commit chưa? Đề xuất message ID, idempotency key, deduplication và API tra cứu trạng thái.

### Bài tập 15 — Phân biệt HTTP/1.1 và HTTP/2 WebSocket

So sánh WebSocket HTTP/1.1 Upgrade với HTTP/2 extended CONNECT. Tại sao không đưa `WebSocketServerProtocolHandler` của HTTP/1.1 trực tiếp vào HTTP/2 parent pipeline rồi mong nó tự làm handshake 101?

## 22. Checklist trước khi đưa WebSocket vào vận hành

- [ ] Hiểu WebSocket HTTP/1.1 bắt đầu bằng GET Upgrade, không phải mở TCP socket thứ hai.
- [ ] Phân biệt HTTP request/response trước handshake với WebSocket frames sau handshake.
- [ ] Đảm bảo `Upgrade`, `Connection`, `Sec-WebSocket-Version` và `Sec-WebSocket-Key` hợp lệ.
- [ ] Client verify HTTP `101` và `Sec-WebSocket-Accept`, không chấp nhận 200/403 thay cho Upgrade.
- [ ] Không dùng `Sec-WebSocket-Key` như session token.
- [ ] Có path, Host/authority, Origin và authentication policy trước khi chấp nhận handshake.
- [ ] Kiểm tra authorization với từng hành động/room, không chỉ một lần ở handshake.
- [ ] Subprotocol và extensions được negotiate rõ, không tự bật RSV/compression.
- [ ] Dùng `WebSocketServerProtocolHandler`/`WebSocketClientProtocolHandler` và codecs đúng thứ tự.
- [ ] Gửi application frames chỉ sau handshake-complete event.
- [ ] Không trả `FullHttpResponse` cho một WebSocket data message sau Upgrade.
- [ ] Giới hạn HTTP handshake size/time, WebSocket frame payload và logical message size.
- [ ] Kiểm tra client-to-server masking, server-to-client không masking.
- [ ] Xử lý fragmented text/binary messages và UTF-8 validation.
- [ ] Có policy Ping/Pong và xác định handler nào chịu trách nhiệm control frames.
- [ ] Có heartbeat và liveness timeout, không block EventLoop hoặc tạo thread mỗi connection.
- [ ] Close handshake có thời hạn; cưỡng bức đóng nếu peer không hợp tác.
- [ ] Cleanup trong `channelInactive` kể cả khi không nhận Close frame.
- [ ] Rõ ownership `ByteBuf` khi auto-release, forward, async worker và outbound write.
- [ ] Có bounded business executor, queue, per-Channel/global quotas.
- [ ] Có backpressure khi `Channel.isWritable()==false` và giới hạn pending bytes.
- [ ] Dùng TLS/WSS đúng chứng chỉ/hostname verification, không bỏ qua trust.
- [ ] Reverse proxy hỗ trợ HTTP Upgrade và WebSocket tunnel, có timeout/connection limits.
- [ ] Không đặt credentials trên URL/log/metric labels thiếu kiểm soát.
- [ ] Kiểm thử HTTP 101, RFC Accept vector, Origin reject, masked frame, fragmentation, Ping/Pong.
- [ ] Kiểm thử socket/TLS/proxy thật, reconnect, slow consumers và graceful shutdown.

**Kết luận:** WebSocket không mở thêm một loại TCP socket mới sau khi bắt đầu. Theo HTTP/1.1 Upgrade, client kết nối TCP/TLS, gửi **HTTP handshake**; server kiểm tra điều kiện và trả **101 Switching Protocols** với `Sec-WebSocket-Accept` hợp lệ. Sau đó, **chính Netty Channel ấy** tiếp tục truyền WebSocket frames, không còn trao đổi HTTP requests/responses thông thường. Server và client phải chờ handshake-complete event trước khi gửi data frames, quản lý masking, fragmentation, Ping/Pong, Close handshake, authentication và `ByteBuf` ownership. Khi phối hợp đúng protocol handlers, backpressure và giới hạn tài nguyên, WebSocket cung cấp kết nối hai chiều bền vững mà không gây lỗi framing, rò bộ nhớ hoặc mất an toàn.

