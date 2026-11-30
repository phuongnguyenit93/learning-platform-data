# Thay đổi Pipeline sau khi nâng cấp giao thức

WebSocket bắt đầu từ một yêu cầu HTTP/1.1, nhưng sau khi **Upgrade** thành công, các byte tiếp theo trên cùng kết nối TCP **không còn là thông điệp HTTP**. Chúng trở thành WebSocket frames: text, binary, continuation, ping, pong và close. Nếu pipeline Netty tiếp tục dùng decoder HTTP như trước, dữ liệu sẽ bị diễn giải sai; nếu ứng dụng xóa HTTP codec quá sớm, server lại không thể tạo phản hồi `101 Switching Protocols`. Nâng cấp giao thức vì thế không chỉ là một HTTP response mà còn là một **điểm chuyển trạng thái của ChannelPipeline**.

Trong Netty 4.x, `WebSocketServerProtocolHandler` thường đảm nhiệm handshake HTTP/1.1 → WebSocket và phối hợp thay thế/gỡ các HTTP codec cần thiết. Mã ứng dụng cần phân biệt phần việc Netty đã quản lý với **HTTP-only handlers do chính ứng dụng thêm vào**, có thể cần loại bỏ sau handshake; đồng thời phải kích hoạt các WebSocket-specific handlers, quản lý `ByteBuf` và tránh để callback bất đồng bộ ghi nhầm lên một Channel đã đổi trạng thái.

Bài thuộc chương **WebSocket** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP, đồng thời quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Chủ đề trực tiếp của bài là **thay đổi Pipeline sau khi nâng cấp giao thức**, không chỉ tạo một echo server: ta sẽ tìm hiểu thứ tự đổi pipeline, các sự kiện handshake, sự khác biệt giữa HTTP object và WebSocket frame, cách thêm/gỡ handler an toàn và kiểm thử chuyển trạng thái.

## 1. Một kết nối TCP, hai giai đoạn giao thức

WebSocket thông dụng qua HTTP/1.1 bắt đầu bằng một request có ý định nâng cấp, server kiểm tra yêu cầu rồi gửi `101 Switching Protocols`. Kể từ khi handshake hoàn tất, cùng socket TCP chuyển sang framing WebSocket hai chiều.

~~~text
Client                                         Netty server
  |                                                 |
  |--- GET /ws HTTP/1.1 ---------------------------->|
  |    Upgrade: websocket                            |
  |    Connection: Upgrade                           |
  |    Sec-WebSocket-Key: ...                        |
  |    Sec-WebSocket-Version: 13                     |
  |                                                 |
  |       Validate handshake / auth / origin        |
  |       Send HTTP 101 response                    |
  |       Switch HTTP pipeline to WebSocket framing |
  |                                                 |
  |<-- HTTP/1.1 101 Switching Protocols ------------|
  |    Upgrade: websocket                            |
  |    Connection: Upgrade                           |
  |    Sec-WebSocket-Accept: ...                     |
  |                                                 |
  |--- masked WebSocket Text frame ----------------->|
  |<-- unmasked WebSocket Text frame ----------------|
  |--- Ping / Binary / Continuation / Close -------->|
  |                                                 |
~~~

Đây là **HTTP/1.1 Upgrade** được bài này mô tả. WebSocket qua HTTP/2 có cơ chế extended CONNECT riêng và không được triển khai bằng cách áp dụng mù quáng chuỗi `HttpServerCodec + WebSocketServerProtocolHandler` của HTTP/1.1.

### Những gì thay đổi và không thay đổi

| Thành phần | Trước handshake | Sau handshake |
|---|---|---|
| TCP socket | Đang kết nối | **Cùng socket đó**, không tạo kết nối TCP mới |
| `Channel` | Child `SocketChannel` của server | **Cùng Channel**, lifecycle tiếp tục |
| `EventLoop` | Xử lý inbound/outbound HTTP | Tiếp tục xử lý WebSocket frames trên cùng EventLoop |
| Framing inbound | HTTP request line, headers, body | WebSocket opcode, FIN, mask, payload length |
| Dữ liệu ứng dụng | `HttpRequest`, `HttpContent`, `FullHttpRequest` | `WebSocketFrame` và các subclass |
| Framing outbound | HTTP response encoder | WebSocket frame encoder |
| HTTP-specific handlers | Cần cho request Upgrade | Thường không còn cần sau khi nâng cấp |
| WS-specific handlers | Chưa có frame để xử lý | Xử lý text, binary, control frames |
| Connection metadata | URI, headers, Origin, auth context | Session đã xác minh; không đọc lại HTTP headers ở từng frame |

**WebSocket upgrade không tạo một Channel mới.** Vì vậy mọi attribute, timeout, pending tasks và các handler chung vẫn liên quan tới cùng vòng đời kết nối. Nhưng ứng dụng phải biết một Channel đang ở trạng thái HTTP, đang handshake hay đã là WebSocket.

## 2. Đọc đúng HTTP Upgrade request

Ví dụ handshake client:

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test

~~~

Server đáp ứng nếu request hợp lệ, path được hỗ trợ và các chính sách bảo mật được đáp ứng:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

`Sec-WebSocket-Accept` trong ví dụ là giá trị phản hồi chuẩn cho khóa ví dụ trên, không phải token đăng nhập. Trình duyệt tự tạo `Sec-WebSocket-Key`; server không nên nhầm handshake key với bằng chứng xác thực người dùng.

Một số điều cần kiểm:

- Phương thức handshake HTTP/1.1 thường là `GET`.
- `Upgrade: websocket` và token `Upgrade` trong header `Connection` phải hợp lệ.
- `Sec-WebSocket-Version: 13` theo WebSocket protocol được sử dụng thông dụng.
- `Sec-WebSocket-Key` cần được kiểm tra và dùng để tạo `Sec-WebSocket-Accept`.
- Đường dẫn, Origin, cookie, token, quyền người dùng và subprotocol phải theo policy ứng dụng.
- Server chỉ gửi `101` **sau khi** quyết định chấp nhận handshake.
- Nếu không hợp lệ, trả lỗi HTTP phù hợp hoặc đóng, **không** chuyển Channel sang xử lý WebSocket frames.

### Upgrade response phải đi qua HTTP encoder

Đây là lý do không được “thấy header Upgrade là xóa ngay HttpServerCodec”. HTTP `101` còn cần được encode và flush. Netty handshaker biết cách phối hợp write/flush và thay đổi codec, kể cả trường hợp byte của frame đầu tiên đến rất gần cuối request HTTP.

Nếu tự remove `HttpServerCodec`/`HttpResponseEncoder` trước khi gửi `101`, outbound response có thể không được serialize đúng. Nếu remove decoder khi chưa xử lý xong `FullHttpRequest`, các byte còn lại có thể bị mất hoặc phân loại sai.

## 3. Pipeline trước và sau handshake

Trước upgrade, một server HTTP/1.1 dùng pipeline tương tự:

~~~text
Inbound TCP
    |
    v
+---------------------------------------+
| SslHandler (nếu wss://)                |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpServerCodec                       |
| HTTP request decoder / response enc. |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpObjectAggregator                  |
| Gom thành FullHttpRequest có giới hạn |
+---------------------------------------+
    |
    v
+---------------------------------------+
| HttpHandshakeGuard (ứng dụng)         |
| Method/path/origin/auth policy        |
+---------------------------------------+
    |
    v
+---------------------------------------+
| WebSocketServerProtocolHandler        |
| HTTP Upgrade handshake management     |
+---------------------------------------+
    |
    v
+---------------------------------------+
| WebSocketSessionHandler               |
| Kích hoạt WS-specific handlers        |
+---------------------------------------+
~~~

Sau khi handshake thành công, Netty chuyển phần framing cần thiết sang WebSocket. Đồng thời, ứng dụng có thể gỡ handler chỉ phục vụ HTTP và thêm handler tập trung vào WebSocket frames:

~~~text
Inbound TCP, SAU 101
    |
    v
+----------------------------------+
| SslHandler (nếu wss://)           |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketFrameDecoder (*)        |
| WebSocketFrameEncoder (*)        |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketServerProtocolHandler   |
| Hoặc các handler nội bộ còn lại  |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketFrameAggregator         |
| Gom fragmented data message      |
+----------------------------------+
    |
    v
+----------------------------------+
| WebSocketSessionHandler          |
| Text/Binary/control + business   |
+----------------------------------+

(*) Vị trí, tên và cách replace/remove codec cụ thể
    phụ thuộc phiên bản Netty, handler setup và handshake.
~~~

**Sơ đồ sau nâng cấp là mô hình trách nhiệm, không phải danh sách tên chính xác của mọi handler ở mọi Netty 4.x release.** Khi dùng `WebSocketServerProtocolHandler`, không nên tự giả định codec HTTP nào luôn còn hoặc luôn bị xóa rồi remove lại. Hãy dùng `pipeline.names()`/`pipeline.context(...)` để quan sát version đang chạy và để bộ handshaker của Netty xử lý codec protocol.

### Một handler là inbound, outbound hay cả hai?

- Inbound data đi từ head → tail theo thứ tự handler.
- Outbound write đi ngược từ vị trí gọi `ctx.write(...)` về head.
- `WebSocketFrameEncoder` phải nằm trên outbound path trước khi byte ra TCP.
- `WebSocketFrameDecoder` phải nhận inbound bytes trước khi business handler đọc `WebSocketFrame`.
- `SslHandler` ở phía transport để inbound decrypt trước parsing và outbound encrypt trước socket write.
- Một custom HTTP guard có thể vô hại khi pass-through, nhưng nếu nó ép cast `FullHttpRequest` sau upgrade sẽ gây lỗi.

Không thêm `WebSocketFrameDecoder` thủ công vào pipeline đã được `WebSocketServerProtocolHandler` cấu hình, trừ khi chủ đích làm handshake ở mức thấp và biết chính xác codec hiện có. Hai WebSocket frame decoders nối tiếp nhau không tương đương “decode an toàn hai lần”.

## 4. Ba cách tổ chức chuyển pipeline

Có ba kiểu thường gặp:

| Phương án | Ai thực hiện handshake/codec switch? | Khi phù hợp |
|---|---|---|
| `WebSocketServerProtocolHandler` | Netty quản lý phần protocol | Khuyến nghị cho WebSocket HTTP/1.1 phổ biến |
| `WebSocketServerHandshakerFactory` và handshaker | Ứng dụng điều phối handshaker API | Cần nhiều route/subprotocol hoặc policy tùy biến sâu |
| Tự viết HTTP Upgrade/WS frame codec | Ứng dụng tự quản lý tất cả | Hiếm khi cần; rủi ro lỗi protocol và security cao |

**Không trộn phương án 1 và 2 trên cùng Channel** bằng cách vừa gọi `handshaker.handshake(...)` thủ công vừa để `WebSocketServerProtocolHandler` nhận cùng request. Điều đó có thể tạo hai HTTP 101 responses, double-remove codec hoặc hai bộ state mâu thuẫn.

Trong bài này, ví dụ chính dùng `WebSocketServerProtocolHandler` và chỉ thay đổi **application handlers** khi handshake hoàn tất.

## 5. WebSocketServerProtocolHandler làm gì?

Netty cung cấp `io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler` để xử lý các phần việc nền:

- Nhận HTTP handshake request ở WebSocket path được chỉ định.
- Kiểm tra các trường protocol handshake và dùng handshaker tương ứng.
- Ghi HTTP response nâng cấp hoặc lỗi handshake theo contract.
- Phối hợp pipeline chuyển từ HTTP codec sang WebSocket framing.
- Xử lý một số control frames như Close/Ping/Pong theo cấu hình.
- Phát sự kiện thông báo handshake thành công cho downstream handlers.

Ví dụ:

~~~java
pipeline.addLast(
        "wsProtocol",
        new WebSocketServerProtocolHandler(
                "/ws",        // WebSocket endpoint
                null,         // Không yêu cầu subprotocol
                false,        // Không negotiate extensions trong demo
                16 * 1024));  // max frame payload
~~~

Các constructor/config builders thay đổi theo minor version Netty 4.x, nên cần giữ version dependency nhất quán. Trường `maxFramePayloadLength` là giới hạn **một frame**, không tự động giới hạn **toàn bộ message khi bị fragment thành nhiều frames**.

### HandshakeComplete event

Netty có thể thông báo handshake qua:

- `WebSocketServerProtocolHandler.HandshakeComplete`, mang thông tin request URI, request headers và selected subprotocol.
- `WebSocketServerProtocolHandler.ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` trong các API/phiên bản có hỗ trợ.

Trong handler downstream:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) throws Exception {

    if (event instanceof
            WebSocketServerProtocolHandler.HandshakeComplete) {
        // Handshake đã hoàn tất.
        activateWebSocketSession(ctx);
    }

    ctx.fireUserEventTriggered(event);
}
~~~

Sự kiện này **khác** inbound `channelRead(...)`: nó là user event, không phải `TextWebSocketFrame` hay `FullHttpRequest`. Handler nào không override `userEventTriggered` vẫn có thể chuyển event qua pipeline bằng cơ chế mặc định.

Vì một số cấu hình có thể phát nhiều dạng event, xử lý transition theo kiểu **idempotent**: được gọi lại không được chèn thêm aggregator lần hai hoặc giải phóng HTTP handler không còn tồn tại.

## 6. Vì sao không gỡ HTTP handler trước khi có handshake success?

Một request có thể thất bại ở nhiều thời điểm:

- Sai path/method hoặc thiếu Upgrade headers.
- `Sec-WebSocket-Version` không hỗ trợ.
- Origin không nằm trong allowlist.
- Authentication hoặc authorization thất bại.
- Số session đã đạt quota.
- Handshake timeout.
- Client đóng Channel trước khi HTTP 101 được flush.

Nếu xóa HTTP decoder/encoder chỉ vì nhìn thấy `Upgrade` trong headers, các request này không còn đường xử lý HTTP lỗi chính xác. Nếu tự chuyển sang WebSocket app state trước khi handshake hoàn tất, ứng dụng có thể nhận frame không hợp lệ hoặc làm hỏng request còn trong HTTP aggregator.

~~~text
HTTP request
     |
     v
Validate method/path/header/policy
     |
     +-- reject --> HTTP 4xx/5xx -> close/drain -> CLEANUP
     |
     v
Netty handshaker constructs 101
     |
     v
Successful handshake / pipeline transition
     |
     v
User event HANDSHAKE_COMPLETE
     |
     v
Remove HTTP-only app handlers / add WS handlers
     |
     v
ACTIVE WEBSOCKET SESSION
~~~

**Đừng dựa vào timer “sau 100 ms” để đổi pipeline.** Nâng cấp phụ thuộc vào sự kiện handshake thật, không phải thời gian ước lượng hoặc số bytes đọc được.

## 7. Phân biệt HTTP-only và connection-wide handlers

Không phải mọi handler đứng trước websocket protocol handler đều phải bị xóa.

| Handler | Sau handshake | Ghi chú |
|---|---|---|
| `SslHandler` | Giữ | `wss://` dùng TLS cả trước và sau handshake |
| Metrics/tracing connection-level | Thường giữ | Nếu xử lý được cả HTTP và WS frames |
| Global connection quota/idle tracking | Thường giữ | Cần resource accounting xuyên suốt Channel lifecycle |
| HTTP request authentication/Origin guard | Có thể gỡ | Chỉ nhận HTTP request; không còn HTTP message sau upgrade |
| HTTP request body aggregator | Thường được handshaker/Netty xử lý | Không tự remove theo tên nếu Netty đã quản lý |
| HTTP routing/REST handler | Gỡ hoặc tổ chức path riêng | Không còn HTTP REST trên upgraded socket |
| WebSocket frame decoder/encoder | Phải hiện diện theo protocol | Thường handshaker tự cài |
| `WebSocketFrameAggregator` | Thêm nếu muốn gom fragments | Có max message length |
| WebSocket UTF-8 validator | Thêm/cấu hình nếu cần | Tránh text invalid UTF-8 và bypass validation |
| WS application handler | Giữ/kích hoạt | Nhận Text/Binary/Close/Ping/Pong tùy pipeline |
| Authenticated session context | Giữ | Chỉ lưu principal đã được verify, không lấy từ user-supplied text |

Ví dụ một handler logging HTTP request do ứng dụng tự tạo:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.FullHttpRequest;

final class HttpOnlyObserver extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {

        if (msg instanceof FullHttpRequest request) {
            // Chỉ ghi metric/path đã chuẩn hóa, không log token/cookie.
            // Production dùng logger không chặn EventLoop.
            String method = request.method().name();
            String uri = request.uri();
        }

        // Không cast cứng Object thành HttpRequest.
        // Forward ownership cho handler kế tiếp.
        ctx.fireChannelRead(msg);
    }
}
~~~

Handler trên pass-through cả non-HTTP messages nên không làm vỡ pipeline nếu được gỡ muộn. Nhưng giữ một HTTP-only observer mãi sau upgrade không mang lợi ích, tăng chi phí và có thể phát sinh bug khi logic được mở rộng sau này. Vì vậy ta sẽ gỡ nó khi handshake thành công.

## 8. Ví dụ Netty 4.x: đổi application pipeline qua handshake event

Thiết kế ví dụ:

- Trước handshake: HTTP codec + aggregator + HTTP-only observer + WebSocketServerProtocolHandler + session handler.
- Sau handshake thành công: Netty đã điều phối WebSocket protocol codec; `WebSocketSessionHandler` gỡ observer HTTP-only và thêm `WebSocketFrameAggregator` ngay trước chính nó.
- Session handler chỉ xử lý WebSocket frames **sau** khi đã xác nhận upgraded state.
- `ByteBuf` inbound auto-release bởi `SimpleChannelInboundHandler`.
- Text và binary echo có kích thước giới hạn, không giữ payload vô hạn.
- Control frames được xử lý bởi protocol handler trước hoặc tại session handler tùy cấu hình.

Ví dụ dùng Java 17 và Netty 4.x. Code tách theo class để dễ hiểu; với dự án thật phải import và quản lý các phần được phân chia theo package.

### 8.1. Session handler phát hiện chuyển trạng thái

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;

public final class WebSocketSessionHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    static final AttributeKey<Boolean> UPGRADED =
            AttributeKey.valueOf("demo.ws.upgraded");

    private static final int MAX_MESSAGE_BYTES = 64 * 1024;
    private static final int MAX_ECHO_BYTES = 8 * 1024;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof
                WebSocketServerProtocolHandler.HandshakeComplete) {
            onHandshakeComplete(ctx);
        } else if (event ==
                WebSocketServerProtocolHandler.ServerHandshakeStateEvent
                        .HANDSHAKE_COMPLETE) {
            // Một số Netty 4.x API phát enum event.
            onHandshakeComplete(ctx);
        }

        ctx.fireUserEventTriggered(event);
    }

    private void onHandshakeComplete(ChannelHandlerContext ctx) {

        if (Boolean.TRUE.equals(
                ctx.channel().attr(UPGRADED).get())) {
            return; // Idempotent khi nhiều event cùng nghĩa.
        }

        // Callback và pipeline mutation chạy trên Channel EventLoop.
        ChannelPipeline pipeline = ctx.pipeline();

        if (pipeline.context("httpOnly") != null) {
            pipeline.remove("httpOnly");
        }

        if (pipeline.context("wsAggregate") == null) {
            pipeline.addBefore(
                    ctx.name(),
                    "wsAggregate",
                    new WebSocketFrameAggregator(MAX_MESSAGE_BYTES));
        }

        ctx.channel().attr(UPGRADED).set(Boolean.TRUE);

        // Tại đây mới đánh dấu session ACTIVE và chạy WS-specific
        // business initialization nếu authentication đã pass.
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (!Boolean.TRUE.equals(
                ctx.channel().attr(UPGRADED).get())) {
            ctx.close();
            return;
        }

        if (frame instanceof TextWebSocketFrame text) {
            String message = text.text();
            byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);

            if (utf8.length > MAX_ECHO_BYTES) {
                closeTooLarge(ctx);
                return;
            }

            ctx.writeAndFlush(
                    new TextWebSocketFrame("echo:" + message))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof BinaryWebSocketFrame binary) {
            ByteBuf content = binary.content();

            if (content.readableBytes() > MAX_ECHO_BYTES) {
                closeTooLarge(ctx);
                return;
            }

            // Outbound view giữ reference riêng; inbound sẽ
            // được SimpleChannelInboundHandler auto-release.
            ctx.writeAndFlush(new BinaryWebSocketFrame(
                    content.retainedDuplicate()))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PingWebSocketFrame ping) {
            ctx.writeAndFlush(new PongWebSocketFrame(
                    ping.content().retainedDuplicate()))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (frame instanceof PongWebSocketFrame) {
            // Nếu protocol handler chưa consume, cập nhật heartbeat.
            return;
        }

        if (frame instanceof CloseWebSocketFrame) {
            // Protocol handler thường xử lý close handshake trước đây.
            ctx.close();
            return;
        }

        // Không âm thầm chấp nhận frame bất thường.
        // Continuation frames đã được wsAggregate xử lý.
        ctx.close();
    }

    private static void closeTooLarge(ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1009, "message too large"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        // Dọn timers, application queues, subscriptions và quota lease
        // nếu có; không giữ session sau disconnect.
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: phân loại lỗi, log metadata có sampling.
        // Không log credential hoặc toàn bộ payload.
        ctx.close();
    }
}
~~~

Điểm chính nằm trong `onHandshakeComplete`, **không** nằm ở một lời gọi `pipeline.replace(...)` tùy ý ngay khi thấy HTTP Upgrade headers. Vì handshake do `WebSocketServerProtocolHandler` điều phối, ứng dụng chỉ gỡ `httpOnly` và thêm `wsAggregate` theo đúng thời điểm.

### Vì sao thêm aggregator bằng addBefore(ctx.name(), ...)?

`WebSocketFrameAggregator` cần nhìn thấy fragmented data frames **trước** khi `WebSocketSessionHandler` nhận chúng. Vì handler hiện tại được gọi theo tên `ctx.name()`, dùng:

~~~java
pipeline.addBefore(
        ctx.name(),
        "wsAggregate",
        new WebSocketFrameAggregator(64 * 1024));
~~~

Kết quả khái niệm:

~~~text
WebSocket frame decoder
        |
        v
WebSocketFrameAggregator
        |
        v
WebSocketSessionHandler
~~~

Nếu thêm aggregator **sau** session handler, session handler vẫn thấy `ContinuationWebSocketFrame` từng mảnh; aggregator không còn tác dụng với business logic phía trước nó.

### Vì sao phải kiểm tra context trước khi remove?

`pipeline.remove("httpOnly")` ném exception nếu handler name không tồn tại. Một handshake event có thể được xử lý hai lần do các API event khác nhau, hoặc code thay đổi pipeline trong một nhánh khác. Mẫu:

~~~java
if (pipeline.context("httpOnly") != null) {
    pipeline.remove("httpOnly");
}
~~~

giảm rủi ro remove hai lần. Tuy nhiên chỉ check-then-remove là đủ khi mọi mutation trên cùng Channel EventLoop. Nếu nhiều thread ngoài EventLoop cùng thay pipeline, ứng dụng cần quy định một chủ sở hữu mutation và schedule qua `ctx.executor().execute(...)`.

### Vì sao dùng AttributeKey cho upgraded state?

`AttributeKey<Boolean>` gắn trạng thái vào `Channel`, hữu ích nếu nhiều handler cần kiểm tra session đã nâng cấp hay chưa. Nó không phải authentication state. Một kết nối `UPGRADED=true` không có nghĩa đã xác minh user.

Trong code này handler cũng không có `@Sharable`. Nếu dùng chung một instance chứa mutable session state cho nhiều Channel, dễ xảy ra race và rò dữ liệu. Tạo handler riêng cho mỗi connection hoặc chỉ share handler hoàn toàn stateless.

## 9. Dựng ServerBootstrap và pipeline HTTP ban đầu

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WebSocketUpgradeServer {
    private WebSocketUpgradeServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {

                            ChannelPipeline p = ch.pipeline();

                            // Demo dùng ws:// trên loopback.
                            // Với wss://, đặt SslHandler TRƯỚC codec HTTP.
                            p.addLast("httpCodec", new HttpServerCodec(
                                    4096, 8192, 8192));

                            p.addLast("httpAggregate",
                                    new HttpObjectAggregator(8192));

                            // Custom HTTP-only handler của ứng dụng:
                            p.addLast("httpOnly",
                                    new HttpOnlyObserver());

                            p.addLast("wsProtocol",
                                    new WebSocketServerProtocolHandler(
                                            "/ws", null, false,
                                            16 * 1024));

                            p.addLast("wsSession",
                                    new WebSocketSessionHandler());
                        }
                    })
                    .bind("127.0.0.1", 8080)
                    .sync() // Chỉ đợi ở startup thread.
                    .channel();

            System.out.println("WebSocket demo: ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Với cấu hình trên:

1. `HttpServerCodec` parse HTTP request headers và encode response.
2. `HttpObjectAggregator` gom request GET thành `FullHttpRequest` có giới hạn.
3. `HttpOnlyObserver` xem metadata HTTP và forward.
4. `WebSocketServerProtocolHandler` nhận handshake request đúng path, gửi HTTP 101 và quản lý codec upgrade.
5. `WebSocketSessionHandler` được báo handshake complete, gỡ observer và thêm aggregator trước khi nhận WebSocket business frames.

`HttpObjectAggregator(8192)` không thay giới hạn HTTP header size; codec có giới hạn riêng. Đây là demo chỉ dành cho loopback, không có authentication và chưa có global session quota. Không đưa thẳng cấu hình này ra Internet công khai mà không bổ sung policy bảo mật, TLS và giới hạn tài nguyên.

### Kiểm tra pipeline đang chạy

Để debug, có thể quan sát `pipeline.names()` trong các thời điểm:

~~~java
// Chỉ in tên handler để debug trong môi trường test.
// Production nên dùng logger có kiểm soát.
System.out.println(ctx.pipeline().names());
~~~

Lấy snapshot **trước handshake**, **trong HandshakeComplete** và **sau upgrade** để thấy những codec mà Netty thực sự đã thay đổi. Các tên handler được Netty tự sinh có thể khác theo version; đừng dùng số thứ tự trong `names()` làm contract ổn định cho business logic.

**Không suy luận rằng HttpServerCodec luôn bị gỡ toàn bộ bằng một lệnh remove duy nhất.** Tùy loại codec ban đầu và Netty version, handshaker có thể remove/replace `HttpRequestDecoder`, `HttpResponseEncoder`, `HttpServerCodec` hay các handler liên quan bằng cơ chế nội bộ. Đặt trách nhiệm tại đúng API.

## 10. Thêm HTTP guard trước handshake mà không làm vỡ ownership

Một business service thường muốn xác minh `Origin`, cookie/token, authorization và quota **trước** HTTP 101. Guard chạy **trước** `WebSocketServerProtocolHandler`, do đó còn thấy `FullHttpRequest`.

Ví dụ đơn giản kiểm tra path, method và một Origin allowlist cố định. **Origin không phải authentication** và non-browser client có thể tự đặt Origin; code sau là lớp bảo vệ CSWSH bổ sung, không phải cơ chế xác minh user.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.*;
import io.netty.util.ReferenceCountUtil;

public final class HttpHandshakeGuard
        extends ChannelInboundHandlerAdapter {

    private final String allowedOrigin;

    public HttpHandshakeGuard(String allowedOrigin) {
        this.allowedOrigin = allowedOrigin;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {

        if (!(msg instanceof FullHttpRequest request)) {
            ctx.fireChannelRead(msg);
            return;
        }

        boolean expectedEndpoint =
                request.method() == HttpMethod.GET
                && "/ws".equals(request.uri());

        String origin =
                request.headers().get(HttpHeaderNames.ORIGIN);

        if (!expectedEndpoint
                || !allowedOrigin.equals(origin)) {

            // Request chưa được chuyển ownership cho downstream.
            ReferenceCountUtil.release(msg);

            FullHttpResponse response =
                    new DefaultFullHttpResponse(
                            HttpVersion.HTTP_1_1,
                            HttpResponseStatus.FORBIDDEN);

            HttpUtil.setContentLength(response, 0);
            ctx.writeAndFlush(response)
                    .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // Tại đây còn cần authentication/authorization thật:
        // verify token/cookie session, principal, tenant,
        // anti-CSRF/CSWSH, quota và handshake rate limit.
        //
        // Chỉ khi policy cho phép mới chuyển ownership.
        ctx.fireChannelRead(msg);
    }
}
~~~

Thay `HttpOnlyObserver` trong bootstrap bằng `HttpHandshakeGuard` nếu cần chính sách trước handshake:

~~~java
p.addLast("httpOnly",
        new HttpHandshakeGuard("http://localhost:3000"));
~~~

**Không dùng Origin làm user identity.** Browser tự quản lý Origin, nhưng script/custom TCP client có thể tạo header tùy ý. Với auth dựa vào cookie, cần chống Cross-Site WebSocket Hijacking (CSWSH); với bearer token, cần validate token đúng và không đưa token vào URI/log. Chính sách auth có thể cần xử lý bất đồng bộ, nhưng không block EventLoop bằng database hay HTTP client đồng bộ. Nếu auth chưa hoàn tất, đừng chuyển request cho WebSocket handshaker rồi cấp `101` trước.

### Khi nào cần giữ HTTP router?

Nếu cùng một port phục vụ cả HTTP REST và WebSocket, handler routing ở trước `WebSocketServerProtocolHandler` có thể xử lý các request HTTP không nhắm tới `/ws`. Sau khi một **Channel cụ thể** đã upgrade, chỉ gỡ HTTP-only handlers của Channel đó; các Channel khác trên cùng listener vẫn phục vụ HTTP bình thường.

Không remove handler trên **server listening Channel** để đổi tất cả client, cũng không dùng một pipeline global dùng chung cho mọi child Channel. Mỗi accepted connection có pipeline riêng.

## 11. Xử lý fragmentation: frame khác message

WebSocket có thể chia **một message** thành nhiều frames:

~~~text
Text message: "Xin chào WebSocket"

Frame #1:
  opcode = TEXT, FIN = 0
  payload = "Xin"

Frame #2:
  opcode = CONTINUATION, FIN = 0
  payload = " chào"

Frame #3:
  opcode = CONTINUATION, FIN = 1
  payload = " WebSocket"
~~~

Nếu app chỉ xử lý `TextWebSocketFrame` mà không có aggregator hoặc state machine ghép continuation, nó có thể chỉ nhận một đoạn nội dung. Ngoài ra, một frame có thể chứa bytes chưa tạo thành một UTF-8 string hợp lệ nếu ký tự nhiều byte bị tách giữa fragments.

`WebSocketFrameAggregator` có thể gộp data fragments thành một message ở phía ứng dụng:

~~~java
pipeline.addLast(
        "wsAggregate",
        new WebSocketFrameAggregator(64 * 1024));
~~~

Nhưng phải đặt nó **sau WebSocket frame decoder** và **trước business handler**. Ví dụ bài này thêm vào khi `HandshakeComplete` để làm rõ thời điểm ứng dụng chuyển sang mô hình frame.

### Max frame size khác max message size

| Giới hạn | Thành phần | Ví dụ |
|---|---|---|
| Max single frame payload | WebSocket frame decoder/protocol handler | 16 KiB |
| Max aggregated fragmented message | WebSocketFrameAggregator | 64 KiB |
| Max accepted business payload | WebSocketSessionHandler | 8 KiB |
| Max pending outbound bytes | App quota + Channel watermarks | Theo SLA/heap budget |
| Max active sessions | Admission/quota service | Theo tài nguyên server |

Chỉ đặt `maxFramePayloadLength=16*1024` không bảo vệ ứng dụng khỏi một message 100 MiB được gửi dưới dạng hàng nghìn fragment nhỏ, nếu tầng trên vẫn tích lũy mà không có giới hạn.

### Control frames có thể xen giữa fragments

Ping, Pong và Close là control frames; chúng có quy tắc FIN/payload riêng, và control frame có thể xuất hiện giữa các data fragments. Không thiết kế logic “mọi frame sau TEXT đều là CONTINUATION” bằng cách bỏ qua control frames. Dùng decoder/aggregator của Netty và không tạo codec text tùy tiện trên raw TCP bytes.

## 12. ByteBuf ownership khi pipeline đã chuyển sang WebSocket

Inbound `TextWebSocketFrame` và `BinaryWebSocketFrame` mang nội dung reference-counted. Nếu dùng:

~~~java
final class WsBusinessHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {
        // ...
    }
}
~~~

thì mặc định handler auto-release `WebSocketFrame` inbound sau `channelRead0()`. Điều đó ảnh hưởng cách echo hoặc chuyển payload sang worker.

### Echo text: tạo outbound frame mới

~~~java
if (frame instanceof TextWebSocketFrame text) {
    ctx.writeAndFlush(new TextWebSocketFrame(
            "ack:" + text.text()));
}
~~~

`text.text()` tạo String; outbound frame mới sở hữu buffer mới. Không retain inbound để làm gì nếu chỉ cần giá trị String. Nhưng phải giới hạn kích thước trước khi copy/format, tránh tạo chuỗi lớn vô hạn.

### Echo binary: retainedDuplicate

~~~java
if (frame instanceof BinaryWebSocketFrame binary) {
    ctx.writeAndFlush(new BinaryWebSocketFrame(
            binary.content().retainedDuplicate()));
}
~~~

`retainedDuplicate()` tăng tham chiếu để outbound data còn sống sau khi inbound wrapper được auto-release. Không tự `release()` outbound view ngay sau `writeAndFlush(...)`: ownership đã chuyển cho Netty.

### Chuyển BinaryWebSocketFrame sang worker

Không làm:

~~~java
// Sai: giữ reference tới buffer sẽ bị auto-release.
ByteBuf data = binary.content();
executor.execute(() -> process(data));
~~~

Hãy copy DTO nhỏ hoặc retain với cleanup ở mọi nhánh:

~~~java
ByteBuf data = binary.content();
byte[] copied = new byte[data.readableBytes()];
data.getBytes(data.readerIndex(), copied);

executor.execute(() -> {
    try {
        processCopiedBytes(copied);
    } finally {
        // Dọn tài nguyên riêng của worker nếu có.
    }
});
~~~

Với payload lớn, copy cần bounded queue/memory quota. Nếu executor reject, không giữ retained ByteBuf hoặc byte array không giới hạn. Nếu dùng retained buffer, release trong finally của owner và phải xử lý cả exception, timeout, cancellation.

## 13. Ping, Pong và Close sau handshake

Sau khi upgrade, các WebSocket control frames có lifecycle riêng:

| Frame | Mục đích | Ghi chú |
|---|---|---|
| `PingWebSocketFrame` | Kiểm tra peer còn responsive | Peer thường phản hồi bằng Pong |
| `PongWebSocketFrame` | Phản hồi Ping | Có thể được protocol handler tiêu thụ trước business handler |
| `CloseWebSocketFrame` | Khởi tạo/đáp ứng close handshake | Không chỉ là `ctx.close()` tùy tiện |
| `TextWebSocketFrame` | Text data | Cần UTF-8 hợp lệ, giới hạn payload/message |
| `BinaryWebSocketFrame` | Binary data | App phải có framing/schema riêng |
| `ContinuationWebSocketFrame` | Các đoạn tiếp của message | Ghép qua aggregator hoặc state machine |

`WebSocketServerProtocolHandler` thường xử lý một số control frame trước app handler. Do đó app **không nên mặc định nhận mọi Ping/Close**. Nếu tự xử lý Ping/Pong/Close, phải biết cấu hình Netty đang drop/forward frames thế nào để tránh trả Pong hai lần hoặc echo Close sai.

### Close frame và TCP close

~~~text
Endpoint A                               Endpoint B
    |                                         |
    |-------- WebSocket Close frame -------->|
    |<------- WebSocket Close frame ---------|
    |                                         |
    |------------ TCP close ---------------->|
~~~

Trong ứng dụng, có thể dùng `new CloseWebSocketFrame(1000, "normal")` rồi đóng sau khi write hoàn tất, hoặc dùng protocol handler để xử lý close handshake theo cấu hình. Các status codes như 1000 (normal closure), 1008 (policy violation), 1009 (message too big) có ý nghĩa cụ thể; không gửi mã lỗi không hợp lệ hay tiết lộ thông tin xác thực trong reason.

**`ctx.close()` không tự bảo đảm một WebSocket Close frame hợp lệ đã được gửi.** Nếu đóng ngay socket vì error bảo mật hoặc I/O fatal, peer có thể thấy abnormal closure. Với shutdown bình thường nên làm close handshake có timeout và cleanup.

### Heartbeat và idle

Một WebSocket Channel có thể sống lâu. Nếu cần phát hiện peer chết, có thể dùng `IdleStateHandler` và lịch Ping/Pong trên EventLoop với timeout. Phải hủy scheduled tasks khi `channelInactive`, tránh giữ Channel/callback references sau disconnect. TCP `SO_KEEPALIVE` thường không thay thế application heartbeat với SLA tính bằng giây hoặc phút.

## 14. Nâng cấp không thay authentication/authorization

Handshake `101` chỉ chứng minh WebSocket protocol được thương lượng thành công, **không phải bằng chứng user được xác thực**.

Các yêu cầu tối thiểu cho dịch vụ thực:

1. HTTPS/WSS nếu dữ liệu nhạy cảm.
2. Origin allowlist phù hợp để giảm CSWSH ở browser.
3. Xác thực người dùng/thiết bị trước `101` hoặc theo state machine ngay sau handshake, nhưng không nhận business command trước auth.
4. Authorization trên từng hành động/subscription chứ không chỉ lần đăng nhập.
5. Session ID/principal lấy từ auth verifier, không từ text frame tùy ý.
6. Giới hạn active Channel/session, message rate, bytes/in-flight và outbound queue.
7. Giới hạn frame/message size và UTF-8 validation.
8. Xử lý subprotocol/extensions được thương lượng, không tin client tự tuyên bố.
9. Dọn subscription, pending writes, executor tasks và session leases khi disconnect.
10. Rate limit handshake thất bại và handshake timeout.

### Cross-Site WebSocket Hijacking (CSWSH)

Browser có thể mở WebSocket từ origin khác và có thể gửi cookie theo chính sách trình duyệt/site. Nếu service dùng cookie authentication nhưng không xác minh Origin/CSRF policy, một trang ác ý có thể cố mở connection và gửi lệnh với quyền người dùng.

**Kiểm tra Origin là defense-in-depth, không thay user authentication.** Non-browser clients có thể giả Origin. Nên có chính sách auth, session cookies an toàn và authorization per message.

### Client masking và protocol validation

WebSocket client → server frames theo chuẩn phải có mask; server → client frames không dùng mask. Không tắt validation/mask mismatch checks để “cho chạy” một client sai protocol trên Internet. Decoder Netty có trách nhiệm kiểm tra frame flags/opcodes/masking; app phải dùng codec được cấu hình đúng và bổ sung limits.

## 15. Compression và subprotocol làm pipeline phức tạp hơn

### WebSocket compression

WebSocket có extension như `permessage-deflate`. Netty có handler hỗ trợ negotiation/compression tùy version và cấu hình, ví dụ `WebSocketServerCompressionHandler`. Nhưng không nên gắn compression bằng cách tự compress/decompress ở một handler không biết negotiated extension.

Nếu bật compression:

- Chỉ xử lý extension đã được handshake negotiation chấp nhận.
- Đặt giới hạn **decompressed** message bytes, không chỉ compressed frame size.
- Giới hạn CPU và memory, kiểm tra expansion ratio.
- Cân nhắc context takeover và dữ liệu nhạy cảm.
- Tránh thông báo extension mà pipeline chưa hỗ trợ.

Compression bomb có thể làm payload nhỏ trên wire giải nén thành lượng dữ liệu rất lớn. `WebSocketFrameAggregator` giới hạn dữ liệu nó thấy, nhưng thứ tự compression/decompression handlers quyết định giới hạn đang tính trên **compressed** hay **decompressed** representation. Cần kiểm tra pipeline và test với dữ liệu nén thực.

### Subprotocol

`Sec-WebSocket-Protocol` cho phép client đề xuất subprotocol như `chat.v1` hoặc `json-rpc.v2`; server chọn một giá trị nó hỗ trợ. Sau handshake, ứng dụng có thể chọn **một business handler** theo subprotocol đã chọn.

~~~text
Client offers:
  Sec-WebSocket-Protocol: chat.v1, chat.v2

Server selects:
  Sec-WebSocket-Protocol: chat.v2

After HandshakeComplete:
  selectedSubprotocol == "chat.v2"
  -> install ChatV2BusinessHandler
  -> do not interpret frames using chat.v1 schema.
~~~

Dùng `WebSocketServerProtocolHandler.HandshakeComplete.selectedSubprotocol()` khi API cung cấp, không đọc lại giá trị tự khai báo từ một text frame. Không thay framing WebSocket core chỉ vì đổi subprotocol; thay đổi ở đây là business message decoder/handler.

### Khi nào replace business handler?

Ví dụ một protocol mới muốn chuyển từ handler JSON đơn giản sang binary protocol:

~~~java
ChannelPipeline pipeline = ctx.pipeline();

if ("binary.v2".equals(selectedSubprotocol)) {
    if (pipeline.context("business") != null) {
        pipeline.replace(
                "business", "business",
                new BinaryBusinessHandler());
    }
}
~~~

Đây là mẫu **minh họa API mutation**, không phải ví dụ runnable độc lập: `selectedSubprotocol` và `BinaryBusinessHandler` thuộc ứng dụng. Thao tác replace phải chạy trên EventLoop, sau khi handshake quyết định subprotocol và trước khi xử lý dữ liệu theo schema mới.

## 16. Async task đang chạy khi pipeline đổi thì sao?

Một HTTP-only handler có thể đã gửi request đến worker trước lúc một connection cố nâng cấp. Nếu worker hoàn tất **sau** handshake và cố gọi `ctx.writeAndFlush(HttpResponse)`, outbound pipeline lúc này có thể chỉ có WebSocket encoder. Kết quả có thể là encoder không nhận message type, write failure, hoặc tạo response sai protocol.

~~~text
Time T0: HTTP handler submits async work
Time T1: HTTP Upgrade handshake accepted
Time T2: ChannelPipeline switches to WebSocket
Time T3: Old async HTTP callback completes
         -> attempts to write HttpResponse (WRONG)
~~~

### Quy tắc xử lý

- Không chấp nhận Upgrade nếu cùng Channel còn HTTP request/response chưa giải quyết theo state machine mà bạn không thể điều phối.
- Trước khi chuyển state, flush/complete hoặc hủy các HTTP tasks theo contract.
- Gắn generation/state vào callbacks và kiểm tra trước khi write.
- Chuyển kết quả về đúng EventLoop bằng `ctx.executor().execute(...)` nếu callback hoàn tất trên worker thread.
- Không giữ `ByteBuf`/`FullHttpRequest` đã auto-release để worker dùng sau.
- Khi Channel inactive, hủy task/timeout và giải phóng lease.
- Nếu pipeline đã đổi, không cố “write anyway”; chỉ gửi WebSocket frame nếu contract cho phép và payload đã được chuyển đổi hợp lệ.

### Phân biệt protocol state và business state

~~~text
Connection protocol state:
  HTTP -> UPGRADING -> WEBSOCKET -> CLOSING -> CLOSED

WebSocket app state:
  CONNECTED -> AUTHENTICATED -> SUBSCRIBED -> CLOSING

Hai state machine không đồng nhất.
HTTP 101 không có nghĩa user đã AUTHENTICATED.
~~~

Với handshake tự quản lý, trạng thái `UPGRADING` cần ràng buộc với future của `101` và codec switch thành công. Với `WebSocketServerProtocolHandler`, hãy dựa vào success event, không dựa vào việc HTTP request đã được parse.

## 17. Backpressure sau khi đổi pipeline

WebSocket là kết nối full-duplex sống dài. Một client đọc chậm có thể khiến server xếp hàng rất nhiều outbound frames. `Channel.isWritable()` và `WriteBufferWaterMark` giúp nhận biết backpressure Netty, nhưng không ngăn ứng dụng đã tạo sẵn hàng triệu `TextWebSocketFrame` trong queue riêng.

Một thiết kế producer tốt:

~~~text
Business event
      |
      v
Per-session bounded queue (count + total bytes)
      |
      v
Check Channel active && upgraded && writable
      |
      +--> not writable: coalesce/drop/disconnect by policy
      |
      +--> writable: write bounded batch
                 |
                 v
          write futures / writabilityChanged
                 |
                 v
           schedule next batch
~~~

### Tại sao cần giới hạn cả count và byte?

1. Một queue 1.000 messages có thể chứa 1.000 payload × 1 MiB.
2. Một queue 4 MiB có thể chứa hàng trăm nghìn messages cực nhỏ gây overhead.
3. Có thể có cả `ByteBuf` từ Netty và application DTO/String trên heap.
4. Fan-out tới nhiều WebSocket clients phải dùng retain/copy ownership phù hợp cho từng outbound recipient.
5. Khi disconnect, pending queue cần được cancel/release ngay, không đợi GC hoặc TCP timeout.

Không block EventLoop bằng `Thread.sleep`, JDBC, `Future.get` hoặc `CompletableFuture.join()` để chờ Channel writable. Nếu backend tạo message nhanh hơn network có thể gửi, cần throttle, batching, coalescing, drop theo policy hoặc đóng slow client.

### ChannelWritabilityChanged

Một handler có thể nhận `channelWritabilityChanged` và gọi producer khi Channel writable trở lại:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        // Drain một batch giới hạn từ bounded outbound queue.
        // Không loop vô hạn hoặc block EventLoop.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

Đây là API event, không thay rate limiting và không bảo đảm remote đã đọc message. `writeAndFlush` thành công cũng không phải ACK nghiệp vụ.

## 18. Kiểm thử chuyển pipeline bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra **application pipeline mutation** mà không cần socket thật. Ta có thể mô phỏng handshake-success event, xác nhận HTTP-only handler bị gỡ, aggregator được thêm **trước** session handler, và inbound/outbound WebSocket frames được release đúng.

Một test gọi `fireUserEventTriggered(...)` **không kiểm tra HTTP 101 thực sự**; nó chỉ kiểm tra hành động sau khi protocol handler đã báo success. Cần thêm test tích hợp với `HttpServerCodec`/`WebSocketServerProtocolHandler` hoặc loopback socket để kiểm tra handshake wire.

### 18.1. Sau success event, HTTP-only handler biến mất

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketPipelineMutationTest {

    @Test
    void upgradeEventGioBoHttpOnlyVaThemAggregator() {

        EmbeddedChannel channel = new EmbeddedChannel();

        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            assertNull(channel.pipeline().context("httpOnly"));
            assertNotNull(channel.pipeline().context("wsAggregate"));
            assertEquals(Boolean.TRUE,
                    channel.attr(WebSocketSessionHandler.UPGRADED).get());

            int aggregateIndex =
                    channel.pipeline().names().indexOf("wsAggregate");
            int sessionIndex =
                    channel.pipeline().names().indexOf("wsSession");

            assertTrue(aggregateIndex >= 0);
            assertTrue(sessionIndex > aggregateIndex);
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void nhanHaiEventKhongThemHaiAggregator() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            for (int i = 0; i < 2; i++) {
                channel.pipeline().fireUserEventTriggered(
                        WebSocketServerProtocolHandler
                                .ServerHandshakeStateEvent
                                .HANDSHAKE_COMPLETE);
            }

            long count = channel.pipeline().names().stream()
                    .filter("wsAggregate"::equals)
                    .count();

            assertEquals(1L, count);
            assertNull(channel.pipeline().context("httpOnly"));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` không tự tạo `HandshakeComplete` nếu ta không lắp WebSocket protocol codec và không gửi HTTP handshake bytes. Test trên **cố ý phát sự kiện giả lập** để cô lập logic đổi application pipeline.

### 18.2. Sau upgrade, TextWebSocketFrame được echo

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFrameEchoTest {

    @Test
    void echoTextSauKhiChuyenPipeline() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "httpOnly", new HttpOnlyObserver());
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            TextWebSocketFrame request =
                    new TextWebSocketFrame("hello");

            channel.writeInbound(request);

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:hello", response.text());
            } finally {
                response.release();
            }

            // Inbound được SimpleChannelInboundHandler auto-release.
            assertEquals(0, request.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Vì test chỉ dùng `WebSocketFrame` objects, không có socket codec thật, response outbound vẫn là `TextWebSocketFrame` thay vì bytes trên wire. Đây là kỳ vọng đúng cho **unit test handler**, không phải test handshake toàn trình.

### 18.3. Fragmented frames được aggregator ghép trước business

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentTest {

    @Test
    void textFragmentDuocGhepThanhMotMessage() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.pipeline().addLast(
                "wsSession", new WebSocketSessionHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                    WebSocketServerProtocolHandler
                            .ServerHandshakeStateEvent
                            .HANDSHAKE_COMPLETE);

            channel.writeInbound(new TextWebSocketFrame(
                    false, 0,
                    Unpooled.copiedBuffer(
                            "Xin", StandardCharsets.UTF_8)));

            assertNull(channel.readOutbound());

            channel.writeInbound(new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.copiedBuffer(
                            " chào", StandardCharsets.UTF_8)));

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("echo:Xin chào", response.text());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này xác minh `WebSocketFrameAggregator` có mặt trước handler. Với UTF-8 split giữa fragments, cần thêm test byte sequence multi-byte và xác minh decoder/UTF-8 validator phù hợp; không giả định mọi fragment tự nó là một chuỗi Unicode hoàn chỉnh.

### 18.4. Frame trước handshake phải bị từ chối

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketStateGateTest {

    @Test
    void khongXuLyFrameKhiChuaUpgrade() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new WebSocketSessionHandler());

        TextWebSocketFrame unexpected =
                new TextWebSocketFrame("hello");

        try {
            channel.writeInbound(unexpected);

            assertFalse(channel.isActive());
            assertNull(channel.readOutbound());
            assertEquals(0, unexpected.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Mức test này là **defense-in-depth** trong business handler. Pipeline thực tế trước handshake vẫn xử lý raw HTTP bytes qua HTTP decoder; một client gửi WebSocket bytes khi chưa handshake sẽ bị từ chối ở codec/protocol layer, không có nghĩa business handler luôn nhận một `TextWebSocketFrame` như trong unit test.

## 19. Test handshake thật: HTTP 101 và wire frame

Để chứng minh việc chuyển codec thực sự hoạt động, cần integration test với `HttpServerCodec`, `HttpObjectAggregator`, `WebSocketServerProtocolHandler` và raw HTTP/1.1 handshake bytes, hoặc dùng một WebSocket client thật nối vào server loopback.

Một handshake request mẫu để test:

~~~http
GET /ws HTTP/1.1
Host: 127.0.0.1:8080
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Với production guard Origin, test phải cung cấp Origin hợp lệ và token/cookie phù hợp. Các assertion nên bao gồm:

1. Server gửi HTTP 101 với `Upgrade: websocket` và `Sec-WebSocket-Accept` chính xác.
2. Request bị từ chối khi path/method/header/version/Origin/auth sai; không tạo WebSocket session.
3. Sau handshake, pipeline không còn ứng dụng HTTP-only handler.
4. WebSocket protocol decoder xử lý masked client frame hợp lệ.
5. Server gửi unmasked WebSocket outbound frame.
6. Fragmented text message tới business handler dưới dạng message hoàn chỉnh khi aggregator được cấu hình.
7. Client gửi frame quá lớn → xử lý lỗi theo close policy (thường 1009).
8. Client gửi malformed opcode/mask/control frame → protocol error/close.
9. Frame đầu tiên đến ngay sau HTTP Upgrade request không bị mất hoặc decode nhầm.
10. Các callback/ByteBuf được cleanup khi handshake bị hủy giữa chừng.

### Vì sao chỉ unit test event là chưa đủ?

`fireUserEventTriggered(HANDSHAKE_COMPLETE)` bỏ qua bước Netty đọc HTTP request, tạo `101`, đổi codec và phát sự kiện thật. Test có thể pass dù pipeline production đặt `HttpObjectAggregator` sai thứ tự hoặc route không khớp path.

Cần có **hai lớp kiểm thử**: unit test logic mutation theo user event và wire/integration test nâng cấp thật. Kết quả kỹ thuật ở hai lớp bổ sung nhau, không thể thay thế nhau.

## 20. Những lỗi thường gặp khi thay pipeline

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra/xử lý |
|---|---|---|
| WebSocket client nhận 400 thay vì 101 | HTTP Upgrade headers/path không hợp lệ | Kiểm tra request/Origin/auth, HTTP pipeline |
| 101 thành công nhưng frame đầu bị lỗi HTTP parser | HTTP decoder chưa chuyển đúng | Dùng Netty handshaker, đừng tự remove/replace quá sớm |
| `ClassCastException: TextWebSocketFrame → FullHttpRequest` | HTTP-only handler vẫn ép cast sau upgrade | Gỡ handler sau success hoặc pass-through có type check |
| `DecoderException: invalid WebSocket frame` | Hai decoders, masking/opcode lỗi hoặc frame limit | Inspect pipeline names và WS codec config |
| Reply không được encode | Outbound encoder không nằm trên write path | Kiểm tra thứ tự handler, `ctx.write` vs `channel.write` |
| Fragmented message chỉ nhận đoạn đầu | Chưa có WebSocketFrameAggregator/state machine | Thêm aggregator đúng vị trí, giới hạn size |
| `IllegalReferenceCountException` | Frame inbound auto-release nhưng async vẫn giữ buffer | Copy/retain và release đúng owner |
| HTTP-only handler bị remove trước 101 | HTTP response encoder mất sớm | Chuyển qua handshaker API, đợi event thành công |
| Gỡ handler lần hai ném exception | Hai sự kiện handshake cùng được xử lý | Idempotent + context existence checks |
| Client kết nối nhưng business chưa auth | HTTP 101 bị coi như login thành công | Tách protocol state và auth state |
| Server heap/direct tăng với slow client | Outbound queue unbounded | Byte caps, writability, slow-client policy |
| Ping/Pong bị lặp | Protocol handler và application cùng respond | Biết handler nào consume control frames |
| Close frame không được gửi | Gọi `ctx.close()` trực tiếp cho mọi đường | Dùng WS close handshake khi thích hợp |
| Pipeline biến đổi trên worker thread | Race với inbound frames/callbacks | Schedule mutation trên Channel EventLoop |
| HTTP/2 client không upgrade được bằng cơ chế trên | HTTP/2 dùng extended CONNECT | Dùng setup WebSocket-over-H2 riêng |
| 101 thành công nhưng subprotocol sai schema | Dùng version client yêu cầu thay vì server chọn | Dùng selected subprotocol từ handshake event |
| Đưa WSS vào pipeline sau WS handler | TLS không bao phủ handshake/framing | SslHandler trước HTTP/WS codec |
| Một Channel bị leak sau handshake failure | Timer/session references không cleanup | Handshake timeout, channelInactive, lease cleanup |

## 21. Checklist khi triển khai WebSocket upgrade trong Netty

Trước khi đưa service lên production:

- Request handshake có được xử lý theo HTTP/1.1 Upgrade đúng protocol?
- Pipeline ban đầu có HTTP codec và aggregator đặt đúng thứ tự?
- `SslHandler` có ở trước HTTP codec nếu dùng WSS?
- Có dùng `WebSocketServerProtocolHandler` hoặc handshaker API nhất quán, không duplicate?
- Có kiểm tra method/path/Origin/auth/quota trước khi cấp HTTP 101?
- Có biết handler nào do Netty tự replace/remove sau handshake?
- HTTP-only application handlers có được gỡ sau **success event**?
- Thao tác pipeline mutation có chạy trên đúng EventLoop?
- Transition có idempotent nếu nhiều handshake event cùng nghĩa?
- Có tách `UPGRADED` protocol state khỏi `AUTHENTICATED` business state?
- WS business handler có nhận đúng `WebSocketFrame` subclasses?
- Có aggregator hoặc state machine cho fragmentation?
- Có giới hạn frame payload, aggregated message, business payload?
- Có validate masking, opcode, UTF-8 và subprotocol?
- Có hiểu Ping/Pong/Close frames do Netty hay app xử lý?
- Có cơ chế close handshake/heartbeat/idle timeout?
- Inbound `ByteBuf` có đúng ownership khi async?
- Có bounded outbound queue và phản hồi `isWritable()`?
- Callback từ HTTP giai đoạn cũ có được hủy/chặn khi pipeline đã đổi?
- Có metrics cho handshake success/failure, active sessions, write queue và errors?
- Có test EmbeddedChannel cho mutation, fragmentation và reference counting?
- Có integration test HTTP 101 + masked client frames + WSS?
- Có cleanup timers/subscriptions/session leases khi Channel inactive?
- Có kế hoạch shutdown gửi close frames và drain có deadline?

### Câu hỏi tự kiểm tra

1. **WebSocket upgrade có tạo một TCP connection mới không?** Không, cùng Channel/connection chuyển protocol.
2. **HTTP response nào đánh dấu handshake chấp nhận?** `101 Switching Protocols`.
3. **Tại sao không remove HttpServerCodec ngay khi thấy header Upgrade?** Vì HTTP 101 vẫn cần được encode/flush theo thứ tự handshake.
4. **Netty handler nào thường quản lý handshake và codec switch?** `WebSocketServerProtocolHandler`.
5. **Sự kiện nào dùng để kích hoạt application WebSocket state?** Handshake success event được Netty phát.
6. **Sau upgrade nên xử lý FullHttpRequest hay TextWebSocketFrame?** WebSocket frames.
7. **Vì sao HTTP-only handler nên bị gỡ?** Nó không còn vai trò, có thể ép cast nhầm hoặc gây chi phí.
8. **Có nên remove cùng handler hai lần không?** Không, cần idempotent transition và kiểm tra context.
9. **WebSocketFrameAggregator được đặt trước hay sau business handler?** Trước business handler, sau frame decoder.
10. **Max frame payload có tự động giới hạn tổng message fragment không?** Không, cần message-level cap.
11. **Khi dùng SimpleChannelInboundHandler<WebSocketFrame>, inbound được release không?** Có, mặc định sau callback.
12. **Làm sao echo binary an toàn khi inbound auto-release?** Dùng retainedDuplicate hoặc copy đúng ownership.
13. **Có thể dùng ctx.channel().remoteAddress() làm user identity không?** Không, địa chỉ peer không phải authentication.
14. **WSS ảnh hưởng vị trí SslHandler thế nào?** TLS handler nằm trước HTTP/WS codec.
15. **Origin header có đủ xác thực người dùng không?** Không.
16. **HTTP 101 có nghĩa user đã AUTHENTICATED chưa?** Chưa, cần verifier/authorization riêng.
17. **Ping/Pong/Close luôn được gửi đến business handler không?** Không, protocol handler có thể đã consume.
18. **Một worker HTTP callback đến sau upgrade nên làm gì?** Kiểm tra state/generation và không write HttpResponse sai protocol.
19. **Một WebSocket connection chậm đọc có thể làm server đầy outbound queue không?** Có, nếu không có bounded queue/backpressure.
20. **Unit test giả lập handshake event có kiểm tra HTTP wire 101 thật không?** Không, cần integration test.
21. **WebSocket qua HTTP/2 có dùng chính HTTP/1.1 Upgrade này không?** Không, có cơ chế extended CONNECT.
22. **Tại sao pipeline mutation nên chạy trên Channel EventLoop?** Để tránh race với inbound events, encoder và lifecycle.
23. **Khi nào được chọn business handler theo subprotocol?** Sau khi handshake hoàn tất và biết selectedSubprotocol thực.
24. **Close TCP ngay có tương đương WebSocket close handshake không?** Không.
25. **Gửi text sau upgrade có đi qua HTTP response encoder không?** Không; phải đi qua WebSocket frame encoder phù hợp.

**Ghi nhớ:** WebSocket HTTP/1.1 là một giao thức **đổi framing trên cùng TCP Channel**. Trước `101`, pipeline cần HTTP codec và HTTP request handlers; sau handshake success, Netty handshaker chuyển phần codec sang WebSocket và ứng dụng có thể gỡ HTTP-only handlers, thêm `WebSocketFrameAggregator`/business handlers theo đúng thứ tự. **Đừng chuyển pipeline trước khi handshake thành công**, đừng double-remove codec do Netty quản lý và đừng coi `UPGRADED` là `AUTHENTICATED`. Gắn mọi mutation với EventLoop, quản lý ByteBuf ownership, kiểm soát fragmentation/backpressure và kiểm thử cả handshake wire thực lẫn user-event-driven pipeline mutation.
