# Close frame và quá trình đóng đúng giao thức

## 1. Bối cảnh và mục tiêu

Trong một kết nối WebSocket, **đóng kết nối đúng giao thức** không đơn thuần là gọi `Channel.close()` để ngắt TCP. Hai đầu kết nối cần trao đổi **Close control frame** để thông báo ý định kết thúc, ghi nhận mã nguyên nhân và giải phóng tài nguyên có kiểm soát. Trong Netty, quá trình này gắn với `Channel`, `ChannelPipeline`, `WebSocketServerProtocolHandler`, `CloseWebSocketFrame` và các `ChannelFuture` bất đồng bộ.

Bài này thuộc nhóm **WebSocket** của module `RUNTIME_NETWORK_ENGINE_NETTY`: xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec, transport TCP/UDP, quản lý `ByteBuf` và reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel`, đồng thời tránh chặn event loop.

Sau bài học, người học có thể:

- Giải thích cấu trúc của Close frame và ý nghĩa của close code/reason.
- Phân biệt **WebSocket closing handshake** với việc đóng kết nối TCP.
- Xử lý đúng ba tình huống: phía bên kia đóng trước, ứng dụng đóng trước và hai phía đóng đồng thời.
- Sử dụng đúng cơ chế tự động của Netty hoặc chủ động xử lý Close frame khi có yêu cầu riêng.
- Kiểm tra timeout, lỗi bất thường, reference counting và tính đúng thứ tự của các frame.

## 2. Close frame là gì?

RFC 6455 định nghĩa ba control frame chính: `Close` (opcode `0x8`), `Ping` (`0x9`) và `Pong` (`0xA`). Close frame là tín hiệu **ở tầng WebSocket** để bắt đầu hoặc xác nhận việc đóng. Nó khác với:

- **HTTP opening handshake:** yêu cầu/đáp ứng HTTP dùng để nâng cấp kết nối thành WebSocket trước khi truyền frame.
- **TCP FIN/RST:** cơ chế đóng ở tầng vận chuyển. TCP có thể bị ngắt mà ứng dụng chưa hề nhận được Close frame.
- **Thông báo nghiệp vụ "logout":** một thông điệp Text/Binary có thể yêu cầu đăng xuất, nhưng bản thân nó không thay thế Close frame.

### 2.1. Quy tắc mã hóa

| Thuộc tính | Quy tắc |
|---|---|
| Opcode | `0x8` |
| FIN | Phải bằng `1`; control frame không được phân mảnh |
| RSV | Bằng `0` trừ khi có extension thương lượng cho phép quy tắc khác |
| Payload | Tối đa **125 byte** |
| Nội dung payload | Rỗng, hoặc 2 byte status code + chuỗi reason UTF-8 tùy chọn |
| Byte order của status | Network byte order (big-endian) |
| Reason | Tối đa **123 byte UTF-8** nếu có status code |
| Client → server | Frame phải được **mask** |
| Server → client | Frame **không** được mask |

Payload dài đúng **1 byte là không hợp lệ**, vì một status code cần đủ 2 byte. Payload rỗng là hợp lệ và có nghĩa không gửi status code; một Close frame chỉ gồm 2 byte cũng hợp lệ, với reason rỗng.

Ví dụ, payload `03 E8 42 79 65` gồm mã `0x03E8 = 1000` và văn bản UTF-8 `"Bye"`. Giới hạn 123 byte áp dụng lên **số byte sau mã hóa**, không phải số ký tự; chữ tiếng Việt có dấu thường chiếm nhiều hơn một byte.

~~~text
Opcode Close = 0x8; FIN=1; RSV=000
Payload có mã:    [status 2 byte, big-endian] [UTF-8 reason 0..123 byte]
Payload không mã: [rỗng]
Không hợp lệ:     [đúng 1 byte], hoặc [status + reason UTF-8 lỗi]
~~~

Client phải mask frame gửi tới server, server không mask frame gửi tới client. Decoder WebSocket chịu trách nhiệm kiểm tra mask/FIN/opcode/payload trước khi business handler xử lý; không tự tạo khung raw bytes để tránh sai RFC.

Close là control frame nên có thể xuất hiện xen giữa các mảnh của một data message. Tuy nhiên, khi đã **gửi Close**, endpoint không được phát thêm **data frame**. Không thể coi Close như một fragment cuối của Text/Binary message.

## 3. Trình tự đóng đúng giao thức

### 3.1. Bên client chủ động đóng

`WebSocket A` là client, `WebSocket B` là server.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Server B
    A->>B: Close(1000, "Done")
    Note over A: Ngừng gửi data frame
    B-->>A: Close(1000)
    Note over B: Đã gửi và nhận Close
    B-xA: Đóng TCP sau khi flush Close
    Note over A: TCP đóng, giải phóng tài nguyên
```

Trình tự:

1. Client gửi một Close frame hợp lệ và chuyển sang trạng thái **CLOSING**.
2. Server nhận Close; nếu chưa từng gửi Close, server **phản hồi bằng một Close frame**. Thông thường server dùng cùng status code mà client gửi, nhưng giao thức không buộc phải sao chép reason.
3. Sau khi đã gửi **và** nhận Close, hai phía có thể đóng TCP; phía server thường chủ động đóng transport.
4. Khi kết nối TCP thực sự đóng, trạng thái chuyển thành **CLOSED**, ứng dụng xử lý `channelInactive()`, hủy subscription, giải phóng bộ đệm và cập nhật trạng thái phiên.

**Không có loại frame ACK riêng:** Close frame đáp lại chính là bước xác nhận trong closing handshake.

### 3.2. Server chủ động đóng

Server có thể cần đóng vì bảo trì, hết hạn phiên hoặc chính sách truy cập:

1. Server dừng xếp hàng công việc ứng dụng mới, gửi `Close(1001, "...")` (nếu dịch vụ sắp rời đi) hoặc mã phù hợp.
2. Server **không đóng TCP ngay khi lời gọi `writeAndFlush()` trả về**, mà chờ Close phản hồi.
3. Khi nhận Close của client, server đóng TCP; nếu client im lặng quá thời hạn cho phép, server chủ động đóng để tránh rò rỉ `Channel`.

Ghi nhớ: `writeAndFlush()` chỉ bắt đầu một tác vụ bất đồng bộ. `ChannelFuture` hoàn tất thành công thể hiện thao tác ghi/flush đã thành công ở phía Netty, **không chứng minh rằng peer đã nhận hay đã phản hồi Close**.

### 3.3. Hai phía gửi Close cùng lúc

Hai đầu có thể cùng quyết định đóng và cùng gửi Close trước khi nhận frame từ phía kia. Khi nhận Close của peer, **không gửi thêm Close thứ hai** vì cả hai đã có một Close outbound. Mỗi phía chờ frame outbound hoàn tất rồi đóng TCP.

Hệ quả: mỗi đầu có thể quan sát close code khác nhau, vì "mã đóng nhận được" là mã nằm trong **Close frame đầu tiên của phía bên kia**, không phải nhất thiết là mã mà mình đã gửi.

### 3.4. Trạng thái cần quản lý

```mermaid
stateDiagram-v2
    [*] --> OPEN: Opening handshake thành công
    OPEN --> CLOSING: Gửi hoặc nhận Close
    CLOSING --> CLOSED: Đã trao đổi Close và đóng TCP
    OPEN --> CLOSED: Mất TCP/TLS, lỗi kết nối
    CLOSING --> CLOSED: Timeout hoặc lỗi transport
```

Ở mức triển khai, nên theo dõi riêng `closeSent`, `closeReceived` và trạng thái `Channel`. `CLOSING` không đồng nghĩa `Channel.isActive() == false`: TCP có thể vẫn còn hoạt động trong khi ứng dụng **không được gửi data frame mới**.

## 4. Close code: chọn mã và giải thích nguyên nhân

| Mã | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| `1000` | Normal Closure | Người dùng rời phòng chat bình thường |
| `1001` | Going Away | Server tắt để triển khai, client rời trang |
| `1002` | Protocol Error | Peer gửi frame vi phạm quy tắc WebSocket |
| `1003` | Unsupported Data | Endpoint không hỗ trợ loại dữ liệu nhận được |
| `1007` | Invalid Frame Payload Data | Text payload chứa UTF-8 sai |
| `1008` | Policy Violation | Hành vi vi phạm chính sách, có thể không tiết lộ chi tiết |
| `1009` | Message Too Big | Message vượt giới hạn xử lý |
| `1010` | Mandatory Extension | **Client** kỳ vọng extension mà server không thương lượng |
| `1011` | Internal Error | Server gặp lỗi bất ngờ khiến không thể xử lý yêu cầu |
| `1012` | Service Restart | Máy chủ hoặc dịch vụ đang khởi động lại (mã mở rộng theo IANA). |
| `1013` | Try Again Later | Tạm thời quá tải hoặc không sẵn sàng (mã IANA). |
| `1014` | Bad Gateway | Gateway/proxy gặp lỗi phản hồi upstream (mã IANA). |

**Các mã tuyệt đối không được đặt vào Close frame trên đường truyền:**

- `1005`: giá trị quy ước **không có close code trong frame nhận được**.
- `1006`: giá trị quy ước **đóng bất thường, không nhận Close frame**.
- `1015`: giá trị quy ước **lỗi bắt tay TLS**; không gửi như close code WebSocket.
- `1004`: mã được giữ lại (reserved), không chọn làm mã ứng dụng.

Các mã `3000–3999` dành cho thư viện/framework theo cơ chế đăng ký; `4000–4999` dành cho ứng dụng tự quy ước và cần nhất quán giữa client/server. Không dùng `1006` để "thông báo mất mạng": mã này chỉ là kết quả **quan sát tại endpoint**.

Với **browser JavaScript**, `WebSocket.close(code, reason)` thường chỉ chấp nhận `1000` hoặc mã tùy biến trong khoảng `3000–4999` do application chủ động chỉ định, dù `CloseEvent.code` có thể hiển thị các mã chuẩn khác như `1001` hoặc `1006`. Đừng suy ra API browser cho phép **gửi** mọi mã mà browser có thể **quan sát**.

Reason là chuỗi diễn giải ngắn để hỗ trợ chẩn đoán, không phải kênh gửi stack trace, token, nội dung nhạy cảm hay dữ liệu dài. Nếu không cần mô tả, chỉ cần close code.

### Reason phải đúng UTF-8 và tính theo byte

Một Close control frame tối đa 125 byte; nếu có 2 byte status code, reason chỉ tối đa **123 byte UTF-8**. Không cắt giữa một ký tự nhiều byte. Reason do client gửi là input không tin cậy: giới hạn, làm sạch trước khi log và không đưa thẳng vào UI hoặc metric label có cardinality không giới hạn.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static int checkedReasonBytes(String reason) throws CharacterCodingException {
    if (reason == null) {
        return 0;
    }
    // REPORT tránh âm thầm thay surrogate UTF-16 không hợp lệ.
    ByteBuffer bytes = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(reason));
    if (bytes.remaining() > 123) {
        throw new IllegalArgumentException("Close reason quá 123 byte UTF-8");
    }
    return bytes.remaining();
}
~~~

Đối với code riêng của ứng dụng: `1000` (kết thúc bình thường), `1001` (server đi khỏi), `1008` (policy), `1009` (quá lớn) và `1011` (lỗi server) thường đủ cho nhiều trường hợp. Không sử dụng `1006` hoặc `1015` trong constructor outbound: chúng là mã **quan sát**, không tồn tại trên wire.

## 5. Netty: để framework tự xử lý Close

Trên server Netty 4.2, `WebSocketServerProtocolHandler` phụ trách opening handshake và các control frame. Mặc định `handleCloseFrames = true`: handler sẽ tiêu thụ Close inbound và phản hồi/đóng kết nối theo chính sách của Netty. Handler nghiệp vụ **ở sau** nó trong pipeline thường không nhận được Close frame.

Đoạn Java dưới đây cấu hình server chỉ xử lý Text frame và cho phép client nhập `QUIT` để server chủ động đóng:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketCloseStatus;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class WsInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        WebSocketServerProtocolConfig config =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .handleCloseFrames(true)
                .sendCloseFrame(WebSocketCloseStatus.NORMAL_CLOSURE)
                .forceCloseTimeoutMillis(5_000)
                .build();

        ch.pipeline().addLast(new HttpServerCodec());
        ch.pipeline().addLast(new HttpObjectAggregator(65_536));
        ch.pipeline().addLast(new WebSocketServerProtocolHandler(config));
        ch.pipeline().addLast(new TextHandler());
    }
}

final class TextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {
    // Mỗi Channel tạo một handler, thao tác trên cùng EventLoop.
    private boolean closeInitiated;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                TextWebSocketFrame frame) {
        if (closeInitiated) {
            return; // Không xử lý data mới sau khi bắt đầu đóng.
        }

        String text = frame.text();
        if ("QUIT".equals(text)) {
            closeInitiated = true;
            // Outbound close đi qua WebSocketServerProtocolHandler ở phía trước:
            // handler protocol tạo/sắp xếp Close theo sendCloseFrame.
            // Không tự write thêm một CloseWebSocketFrame ở nhánh này.
            ctx.close();
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text));
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        // Hủy timer, subscription và trạng thái phiên tại đây.
        super.channelInactive(ctx);
    }
}
```

Giải thích các điểm quan trọng:

- Khi server nhận Close trước, `WebSocketServerProtocolHandler` xử lý phản hồi theo `handleCloseFrames(true)`; `TextHandler` không cần tự viết lại Close.
- Khi nhận `QUIT`, handler **không tự viết một Close frame** rồi lại gọi `close()`: nó gọi `ctx.close()`, cho outbound close đi qua `WebSocketServerProtocolHandler` để Netty dùng mã `sendCloseFrame` đã cấu hình. Tránh hai thành phần cùng phát Close.
- `forceCloseTimeoutMillis(5_000)` đặt giới hạn cho cơ chế force-close của protocol handler; thời gian thực tế chờ peer và thứ tự đóng phụ thuộc API/phiên bản và nhánh đóng. Đây không phải ứng dụng-level ACK. Nếu cần chủ động đợi và ghi nhận Close **inbound** trước khi đóng, dùng state machine thủ công có timer như phần 6.
- `CloseWebSocketFrame` kế thừa `ByteBufHolder`, có reference counting. Khi ứng dụng tự tạo frame và gọi `writeAndFlush()` ở mô hình thủ công, ownership chuyển cho outbound pipeline: không `release()` sau handoff.
- `SimpleChannelInboundHandler` tự giải phóng `TextWebSocketFrame` inbound sau `channelRead0`. Không lưu `frame` hoặc `frame.content()` để xử lý bất đồng bộ nếu chưa `retain()` hoặc copy dữ liệu cần thiết.
- `channelInactive()` là thời điểm thu dọn cuối cùng; sự kiện này **không tự chứng minh** closing handshake đã hoàn tất bình thường.

Ở client, `WebSocketClientProtocolHandler` cũng có tùy chọn `handleCloseFrames`, mặc định là `true`. Nếu cần đọc close code/reason ở handler ứng dụng thì phải chọn chiến lược xử lý frame riêng có chủ đích.

> **Lưu ý về `close()`:** `ctx.close()` từ handler **phía sau** protocol handler đi ngược qua nó và có thể được Netty chuyển thành Close control frame; `ChannelHandlerContext.close()` từ **phía trước** protocol handler hoặc lời gọi bypass handler có thể đóng transport trực tiếp. Không đồng nhất mọi lời gọi close với việc thực hiện đầy đủ WebSocket closing handshake. Nếu tự write Close và cần đợi peer đáp lại, chọn một chiến lược thủ công rõ ràng, có timeout.

## 6. Khi cần xử lý Close frame thủ công

Một số hệ thống cần ghi nhận đúng Close code từ peer, drain message trước khi đóng hoặc chỉ kết thúc transport **sau khi** đã nhận được Close phản hồi. Khi đó cấu hình `handleCloseFrames(false)` để frame Close inbound được chuyển đến handler ứng dụng. Đây là **một chiến lược thay thế**, không kết hợp với handler nghiệp vụ tự gửi Close trong khi protocol handler cũng đang tự đáp lại.

### State và deadline phải thuộc về một Channel

Trạng thái tối thiểu theo mỗi connection: `closeSent`, `closeReceived`, `closeWrite` và `forceCloseTask`. Các field chỉ thay đổi trên EventLoop. Khi client đóng trước, trả **đúng một** Close rồi đóng transport sau write Future; khi server đóng trước, gửi Close, chờ Close từ client hoặc deadline 5 giây. Nếu hai bên đóng đồng thời, không gửi Close lần hai.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class ManualCloseHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {
    // Handler mới cho từng Channel; truy cập state từ EventLoop.
    private boolean closeSent;
    private boolean closeReceived;
    private ChannelFuture closeWrite;
    private ScheduledFuture<?> forceCloseTask;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
        if (frame instanceof CloseWebSocketFrame) {
            CloseWebSocketFrame incoming = (CloseWebSocketFrame) frame;
            closeReceived = true;

            int peerCode = incoming.statusCode();
            String peerReason = incoming.reasonText();
            // Có thể ghi metric code + reason đã giới hạn/sanitize.
            // Không tin nội dung do peer cung cấp.

            if (!closeSent) {
                closeSent = true;
                armTimeout(ctx);
                // Inbound được SimpleChannelInboundHandler auto-release
                // sau callback: retain thêm reference giao cho outbound.
                closeWrite = ctx.writeAndFlush(incoming.retain());
                closeWrite.addListener(done -> closeTransport(ctx));
            } else {
                // Đã gửi Close trước đó: không trả Close lần thứ hai.
                // Nếu write Close đầu vẫn pending, chờ Future đó trước.
                if (closeWrite != null && !closeWrite.isDone()) {
                    closeWrite.addListener(done -> closeTransport(ctx));
                } else {
                    closeTransport(ctx);
                }
            }
            return;
        }

        // Sau khi gửi hoặc nhận Close, không xử lý data application mới.
        if (closeSent || closeReceived) {
            return;
        }
        if (frame instanceof TextWebSocketFrame) {
            String text = ((TextWebSocketFrame) frame).text();
            ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text));
        }
    }

    // Chỉ gọi từ EventLoop, sau khi đã dừng application producers.
    void initiateClose(ChannelHandlerContext ctx) {
        if (closeSent || !ctx.channel().isActive()) {
            return;
        }
        closeSent = true;
        armTimeout(ctx);
        closeWrite = ctx.writeAndFlush(
            new CloseWebSocketFrame(1001, "Server going away"));
        closeWrite.addListener(done -> {
            if (!done.isSuccess() || closeReceived) {
                closeTransport(ctx);
            }
            // Nếu write thành công mà chưa có Close inbound:
            // chờ peer hoặc forceCloseTask, KHÔNG chặn EventLoop.
        });
    }

    private void armTimeout(ChannelHandlerContext ctx) {
        if (forceCloseTask == null) {
            forceCloseTask = ctx.executor().schedule(
                () -> closeTransport(ctx), 5, TimeUnit.SECONDS);
        }
    }

    private void cancelTimeout() {
        ScheduledFuture<?> task = forceCloseTask;
        forceCloseTask = null;
        if (task != null) {
            task.cancel(false);
        }
    }

    private void closeTransport(ChannelHandlerContext ctx) {
        cancelTimeout();
        // Vì ứng dụng đã tự phát Close, tránh outbound close hook
        // của WebSocketServerProtocolHandler tự phát thêm Close.
        ChannelHandlerContext protocol =
            ctx.pipeline().context(WebSocketServerProtocolHandler.class);
        if (protocol != null) {
            protocol.close(); // Bắt đầu từ handler TRƯỚC protocol.
        } else {
            ctx.close();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        // Dừng producers, hủy tasks, release queue ứng dụng chưa handoff.
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTimeout();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        closeTransport(ctx);
    }
}
~~~

### Cấu hình pipeline tương ứng

~~~java
WebSocketServerProtocolConfig config =
    WebSocketServerProtocolConfig.newBuilder()
        .websocketPath("/ws")
        .handleCloseFrames(false)
        .build();

// Nằm sau HTTP codec và aggregator:
pipeline.addLast("ws-protocol",
    new WebSocketServerProtocolHandler(config));
pipeline.addLast("manual-close", new ManualCloseHandler());
~~~

Đây là code rút gọn nằm trong initializer/server có sẵn, cần imports của `WebSocketServerProtocolConfig` và `WebSocketServerProtocolHandler`. `ManualCloseHandler` chỉ nhận state của **một** connection; không đánh dấu `@Sharable`. Nếu ứng dụng cần gọi `initiateClose` từ worker thread hoặc shutdown hook, hãy đưa yêu cầu lên `ctx.executor().execute(...)` thay vì sửa field từ nhiều thread.

**Tại sao close bằng context của protocol handler?** Khi calling `ChannelHandlerContext.close()`, outbound event bắt đầu từ vị trí **trước** context đó. Trong nhánh thủ công này, Close frame đã được ứng dụng phát, vì vậy `protocol.close()` chủ động bypass outbound close hook của `WebSocketServerProtocolHandler` để tránh tự phát thêm frame. Cách này phụ thuộc thứ tự pipeline: nếu bỏ hoặc đổi vị trí protocol handler, phải kiểm tra lại hành vi bằng integration test.

### Lưu ý khi hai phía cùng đóng

Khi server đã gửi Close nhưng `closeWrite` còn pending, Close inbound có thể đến sớm. Handler chờ write Future hoàn tất trước khi đóng transport; timer không bị hủy cho đến khi thực sự đóng, để tránh treo vô hạn khi write không hoàn tất. Ngược lại, nếu peer gửi Close đầu tiên, handler retain inbound frame khi gửi trả vì callback sẽ auto-release reference nhận vào.

Handler demo chỉ quản lý data outbound do nó tạo. Trong production, **tất cả producer theo Channel** (subscription, broadcast, worker, timer) phải tôn trọng một state đóng chung: ngừng enqueue Text/Binary/Continuation khi bắt đầu gửi Close, release queue ứng dụng chưa handoff và xử lý các write Future thất bại. Một frame đã được giao cho outbound pipeline thì không release lại trong listener.

## 7. Các tình huống lỗi và chẩn đoán

| Triệu chứng | Khả năng xảy ra | Cách xử lý |
|---|---|---|
| Client thấy `1006` dù server muốn đóng `1000` | TCP/TLS ngắt trước khi nhận Close, mất mạng hoặc timeout | Kiểm tra thứ tự Close outbound, flush, timeout và lỗi socket |
| Server nhận Close nhưng handler nghiệp vụ không thấy | `handleCloseFrames = true` nên Netty tiêu thụ control frame | Cố ý cấu hình `false` nếu cần inspect và tự quản lý |
| Hai Close outbound xuất hiện liên tiếp | Có hai nơi cùng đóng hoặc nhánh đáp lại không kiểm tra `closeSent` | Gom logic đóng vào một state machine/channel |
| Gọi `writeAndFlush(Close)` xong ứng dụng vẫn gửi Text | Không chặn luồng nghiệp vụ khi chuyển sang `CLOSING` | Đặt cờ đóng trước khi phát frame; từ chối data mới |
| Channel mãi không đóng | Peer không phản hồi hoặc write bị treo | Thiết lập force-close timeout và quan sát `ChannelFuture` |
| `IllegalReferenceCountException` khi echo Close | Frame inbound đã auto-release trong `SimpleChannelInboundHandler` | `retain()` khi chuyển sở hữu hoặc tạo outbound frame mới |
| Reason dài bất thường, payload sai UTF-8 | Vi phạm giới hạn 125 byte / yêu cầu UTF-8 | Giới hạn theo byte và để decoder/validator từ chối frame không hợp lệ |
| Không phân biệt đóng bình thường với lỗi mạng | Chỉ dựa vào `channelInactive()` | Ghi trạng thái đã gửi/nhận Close và lỗi transport riêng |

Đối với `wss://`, lớp TLS nằm dưới WebSocket. Sự cố TLS handshake xảy ra **trước** khi nâng cấp WebSocket không có Close frame WebSocket; đó là lý do `1015` chỉ là mã quan sát dành riêng, không được gửi qua wire.

## 8. Kiểm thử hành vi đóng

Dùng `EmbeddedChannel` cho logic handler và frame, sau đó bổ sung kiểm thử tích hợp client/server thật để kiểm tra flush và đóng TCP/TLS. Một bộ kịch bản tối thiểu:

1. **Peer đóng trước:** bơm `Close(1000)` vào pipeline thủ công; kiểm tra đúng **một** Close outbound, cùng mã hoặc mã đã thống nhất, sau đó Channel đóng.
2. **Server đóng trước:** gọi `initiateClose`, kiểm tra một Close outbound, chưa có data mới; bơm Close phản hồi và xác minh Channel được đóng.
3. **Đồng thời đóng:** server gửi `1001` rồi nhận `1000`; xác minh không sinh Close outbound thứ hai.
4. **Không có phản hồi:** gửi Close từ server và không bơm Close của client; kiểm tra cơ chế timeout trong kiểm thử có thời gian hoặc kiểm thử tích hợp.
5. **Close không có status:** payload rỗng được chấp nhận; không ánh xạ thành `1000` giả.
6. **Close bị lỗi:** thử payload dài 1 byte, opcode control có FIN=0, code bị cấm trên wire, UTF-8 reason sai và sai masking; frame decoder phải xử lý theo quy định giao thức, không chuyển dữ liệu hỏng cho nghiệp vụ.
7. **Kết thúc bất thường:** ngắt TCP trước closing handshake; ứng dụng ghi nhận đóng bất thường, không tuyên bố đã hoàn tất Close hai chiều.
8. **Reference counting:** sau khi nhận/ghi Close, bảo đảm không còn `ByteBuf` được giữ không cần thiết và không truy cập frame đã release.

Khi kiểm thử `EmbeddedChannel`, phải tự thu hồi đối tượng outbound được `readOutbound()` trả về bằng `ReferenceCountUtil.release(...)` sau khi kiểm tra. Với handler chạy bất đồng bộ, kích hoạt các tác vụ đã lên lịch (`runPendingTasks()`, `runScheduledPendingTasks()`) nếu phù hợp; không giả định một lần `writeInbound()` mô phỏng được toàn bộ độ trễ mạng.

Các chỉ số hữu ích trong production gồm: `close_initiator` (client/server), `close_code_sent`, `close_code_received`, thời gian từ Close outbound đến Close inbound, số lần force-close timeout, lỗi ghi frame cuối, số kết nối bị ngắt khi chưa trao đổi Close và số `Channel` chưa được thu dọn.

### Kiểm thử được bằng EmbeddedChannel

Với mode `handleCloseFrames(false)`, có thể kiểm thử **riêng state machine** `ManualCloseHandler` mà không cần socket TCP. `EmbeddedChannel` dưới đây không kiểm thử wire-level masking hay HTTP Upgrade; những phần đó thuộc integration test.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.util.ReferenceCountUtil;

public final class ManualCloseHandlerTest {
    static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    static CloseWebSocketFrame outboundClose(EmbeddedChannel ch) {
        Object message = ch.readOutbound();
        if (!(message instanceof CloseWebSocketFrame)) {
            ReferenceCountUtil.release(message);
            throw new AssertionError("Expected outbound Close frame");
        }
        return (CloseWebSocketFrame) message;
    }

    static void peerClosesFirst() {
        EmbeddedChannel ch = new EmbeddedChannel(new ManualCloseHandler());
        try {
            ch.writeInbound(new CloseWebSocketFrame(1000, "done"));
            ch.runPendingTasks();
            CloseWebSocketFrame response = outboundClose(ch);
            try {
                check(response.statusCode() == 1000,
                      "Phải phản hồi Close hợp lệ đúng một lần");
            } finally {
                ReferenceCountUtil.release(response);
            }
            check(ch.readOutbound() == null, "Không được gửi Close thứ hai");
            check(!ch.isOpen(), "Transport phải đóng sau write Close");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void serverClosesFirst() {
        ManualCloseHandler handler = new ManualCloseHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);
        try {
            handler.initiateClose(ch.pipeline().context(handler));
            ch.runPendingTasks();
            CloseWebSocketFrame first = outboundClose(ch);
            try {
                check(first.statusCode() == 1001,
                      "Server phải gửi Going Away");
            } finally {
                ReferenceCountUtil.release(first);
            }
            check(ch.isOpen(), "Chờ Close phản hồi hoặc timeout");

            ch.writeInbound(new CloseWebSocketFrame(1000, "ok"));
            ch.runPendingTasks();
            check(ch.readOutbound() == null,
                  "Khi peer trả Close, không được gửi lần hai");
            check(!ch.isOpen(), "Phải đóng transport sau khi nhận Close");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void closeWithoutStatus() {
        EmbeddedChannel ch = new EmbeddedChannel(new ManualCloseHandler());
        try {
            ch.writeInbound(new CloseWebSocketFrame());
            ch.runPendingTasks();
            CloseWebSocketFrame response = outboundClose(ch);
            try {
                check(response.content().readableBytes() == 0,
                      "Close rỗng không được tự thêm status 1000");
            } finally {
                ReferenceCountUtil.release(response);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        peerClosesFirst();
        serverClosesFirst();
        closeWithoutStatus();
        System.out.println("Manual Close handler: PASS");
    }
}
~~~

Test sử dụng `EmbeddedChannel` để điều khiển các callback theo thứ tự, đọc frame outbound và tự `ReferenceCountUtil.release(...)` sau khi lấy quyền sở hữu từ queue. Nếu kiểm tra timer, hãy dùng virtual/scheduled-time API phù hợp phiên bản `EmbeddedChannel` hoặc integration test có deadline; không dùng `Thread.sleep()` trong EventLoop. Trong integration test, gửi Close frame qua WebSocket client thực để kiểm tra encoder/masking, TLS `wss://` và transport shutdown.

## 9. Bài tập vận dụng

**Tình huống:** một server chat Netty cần triển khai phiên bản mới. Server có 30 giây để gửi thông báo hệ thống, ngừng nhận tin nhắn mới, kết thúc các tác vụ đã được nhận trước đó, sau đó đóng WebSocket với mã `1001`. Một số client phản hồi Close tức thì, một số mất mạng, và một số gửi Close `1000` đúng lúc server chủ động đóng.

Hãy thiết kế:

1. Bộ trạng thái `OPEN → DRAINING → CLOSING → CLOSED` cho từng Channel.
2. Vị trí gửi `CloseWebSocketFrame(1001, "...")` và điều kiện ngừng gửi Text/Binary.
3. Cách chờ Close từ client trong giới hạn 5 giây và đóng TCP đúng lúc.
4. Cách bảo đảm chỉ gửi một Close khi cả server và client cùng yêu cầu đóng.
5. Các chỉ số phân biệt **đóng bình thường**, **timeout** và **mất transport**.

**Tiêu chí đạt:** không phát data frame sau Close outbound; không gửi Close hai lần; không gắn `1006` vào outbound frame; không chặn EventLoop để đợi client; không rò rỉ `ByteBuf`; và kết nối được giải phóng khi peer im lặng.

## 10. Ghi nhớ

- `Close frame` là tín hiệu tầng WebSocket; `TCP close` là sự kiện tầng vận chuyển.
- Mỗi bên gửi **tối đa một Close frame** trong một closing handshake.
- Khi nhận Close mà chưa gửi, phản hồi bằng Close; khi đã gửi rồi, **không gửi trùng**.
- Sau khi **gửi Close**, ngừng phát các data frame mới.
- Đóng TCP sau khi đã trao đổi Close, hoặc sau timeout/lỗi transport khi không thể hoàn tất handshake.
- Trong Netty, xác định rõ `WebSocketServerProtocolHandler` có tự xử lý Close hay ứng dụng nhận và quản lý frame; luôn tôn trọng vòng đời `ByteBuf`.

### Tài liệu tham khảo

- [RFC 6455 — WebSocket Protocol, Sections 5.5.1, 7.1 và 7.4](https://www.rfc-editor.org/rfc/rfc6455.html): Close payload, handshake và status codes.
- [Netty 4.2 — WebSocketServerProtocolHandler](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html): xử lý opening/control frames trên server.
- [Netty 4.2 — WebSocketServerProtocolConfig.Builder](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.Builder.html): `handleCloseFrames`, `sendCloseFrame`, `forceCloseTimeoutMillis`.
- [Netty 4.2 — WebSocketServerProtocolConfig](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html): cấu hình đóng/handshake.
- [Netty 4.2 — CloseWebSocketFrame](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/CloseWebSocketFrame.html): constructors, status code, reason và ownership.
- [Netty 4.2 — WebSocketClientProtocolHandler](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolHandler.html): chiến lược xử lý Close ở client.
- [Netty 4.2 — EmbeddedChannel](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử handler trong bộ nhớ.
- [Netty 4.2 — ReferenceCounted](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): retain và release.
