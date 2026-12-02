# Giới hạn kích thước frame và kích thước thông điệp

## 1. Một frame nhỏ không có nghĩa thông điệp nhỏ

WebSocket là giao thức trao đổi dữ liệu hai chiều trên một kết nối lâu dài. Sau khi HTTP/1.1 Upgrade handshake thành công, hai bên gửi các **WebSocket frames** thay vì HTTP request/response thông thường.

Một **message** của WebSocket có thể nằm trong một frame hoặc được chia thành nhiều frame (fragmentation). Nếu server chỉ giới hạn payload của **từng frame**, client vẫn có thể gửi thông điệp tổng cộng rất lớn bằng hàng nghìn continuation frames nhỏ.

~~~text
WebSocket TEXT message = 300 KiB

Fragment 1: Text frame, FIN=0, payload=60 KiB
Fragment 2: Continuation, FIN=0, payload=60 KiB
Fragment 3: Continuation, FIN=0, payload=60 KiB
Fragment 4: Continuation, FIN=0, payload=60 KiB
Fragment 5: Continuation, FIN=1, payload=60 KiB
                  |
                  v
    Mỗi frame <= 64 KiB -> PASS frame-limit
    Cả message = 300 KiB -> FAIL nếu message-limit = 256 KiB
~~~

**Hai giới hạn độc lập phải được thiết kế cùng nhau:**

1. **Giới hạn frame payload:** số byte tối đa trong **một frame**, do WebSocket frame decoder kiểm tra.
2. **Giới hạn message payload:** tổng bytes của **toàn bộ text/binary message**, đặc biệt quan trọng khi ghép nhiều fragments.

Bài này thuộc chương **WebSocket** của module **RUNTIME_NETWORK_ENGINE_NETTY**, nơi học xây dựng client/server mạng bất đồng bộ với `Netty`, quản lý `EventLoop`, `Channel`, pipeline, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Mục tiêu là viết được server có quota rõ ràng, tránh memory exhaustion/denial of service, không giải phóng nhầm buffer và biết kiểm thử cả một frame quá lớn lẫn một message bị chia thành nhiều frames.

## 2. Từ HTTP Upgrade tới WebSocket frames

Trước khi trao đổi dữ liệu WebSocket, client thường khởi tạo HTTP/1.1 Upgrade handshake:

~~~http
GET /ws HTTP/1.1
Host: api.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: exampleBase64Key==
Sec-WebSocket-Version: 13

~~~

Đây chỉ là **minh họa cấu trúc headers**, không phải request handshake hoàn chỉnh hợp lệ: giá trị `Sec-WebSocket-Key` thực tế phải tuân thủ base64 và độ dài theo RFC 6455.

Một server Netty thường cấu hình:

~~~text
TCP SocketChannel
   |
   +-- SslHandler (nếu wss://)
   |
   +-- HttpServerCodec
   |
   +-- HttpObjectAggregator (giới hạn HTTP handshake)
   |
   +-- WebSocketServerProtocolHandler("/ws", ...)
   |      |
   |      +-- Upgrade handshake
   |      +-- WebSocket frame encoder/decoder
   |
   +-- WebSocketFrameAggregator (giới hạn tổng message)
   |
   +-- WebSocketMessageHandler (nghiệp vụ)
~~~

**Ba tầng giới hạn khác nhau:**

| Tầng | Giới hạn gì? | Không bảo vệ trực tiếp điều gì? |
| --- | --- | --- |
| `HttpServerCodec` + `HttpObjectAggregator` | HTTP handshake headers/body | Dữ liệu WebSocket sau Upgrade |
| WebSocket frame decoder | Payload tối đa của một frame | Tổng bytes của nhiều fragments |
| `WebSocketFrameAggregator` hoặc bộ đếm ứng dụng | Payload của một message | Tổng bytes của nhiều messages/queue lâu dài |

Dùng `HttpObjectAggregator(64 * 1024)` rồi tưởng WebSocket messages đều bị chặn ở 64 KiB là nhầm lẫn: HTTP aggregator xử lý **HTTP objects** cho handshake, không phải toàn bộ message WebSocket sau Upgrade.

## 3. Cấu trúc một WebSocket frame

Theo RFC 6455, một frame có:

- Bit **FIN**: frame kết thúc message hay còn fragments tiếp theo.
- **RSV1/RSV2/RSV3**: dành cho extensions nếu được thương lượng.
- **Opcode**: text, binary, continuation hoặc control frame.
- **MASK**: client gửi server phải mask payload trên wire; server gửi client không được mask theo RFC 6455.
- **Payload length**: độ dài body frame, có thể dùng trường mở rộng.
- Masking key và payload bytes khi tương ứng.

~~~text
+---+--------------+--------+------+----------------------+
|FIN|RSV1 RSV2 RSV3| OPCODE | MASK | PAYLOAD LENGTH       |
+---+--------------+--------+------+----------------------+
| Extended payload length (nếu cần)                   |
+------------------------------------------------------+
| Masking key 4 bytes (nếu MASK=1)                     |
+------------------------------------------------------+
| Payload data                                         |
+------------------------------------------------------+
~~~

Đây là sơ đồ khái niệm, không biểu diễn chính xác từng bit theo vị trí on-wire.

### Các opcode cần biết

| Opcode | Ý nghĩa | Có được phân mảnh? |
| --- | --- | --- |
| 0x1 | Text frame | Có, bắt đầu một text message |
| 0x2 | Binary frame | Có, bắt đầu một binary message |
| 0x0 | Continuation frame | Tiếp nối message đang phân mảnh |
| 0x8 | Close control frame | Không |
| 0x9 | Ping control frame | Không |
| 0xA | Pong control frame | Không |

Control frames phải có payload **tối đa 125 byte** và không được phân mảnh. Những điều kiện protocol này cần được kiểm tra bởi WebSocket decoder, độc lập với quota business message.

Một giới hạn `maxFramePayloadLength = 64 * 1024` nói về **WebSocket frame payload**, không phải tổng kích thước TCP segments, TLS records, masking key hoặc HTTP headers.

## 4. Fragmentation: một message có thể gồm nhiều frames

~~~text
TextWebSocketFrame(FIN=false, payload="Xin ")
  |
  +-- ContinuationWebSocketFrame(FIN=false, payload="chào ")
  |
  +-- PingWebSocketFrame(payload=...)
  |     (control frame có thể xen giữa fragments)
  |
  +-- ContinuationWebSocketFrame(FIN=true, payload="bạn")
       |
       v
Message logic: "Xin chào bạn"
~~~

Server phải phân biệt:

- **Frame**: từng phần mà decoder phát.
- **Message**: từ text/binary opener đến continuation cuối có FIN=1.
- **Control frame**: có thể xuất hiện xen giữa nhưng không cộng payload ping/pong vào message đang ghép.

### Không phải mọi TextWebSocketFrame là một message hoàn chỉnh

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, WebSocketFrame frame) {

    if (frame instanceof TextWebSocketFrame) {
        saveCompleteText(((TextWebSocketFrame) frame).text());
        // SAI nếu frame.isFinalFragment() == false.
    }
}
~~~

Nếu text frame có `isFinalFragment() == false`, nó mới là fragment đầu. Các continuation sẽ đến sau. UTF-8 có thể bị chia **giữa các bytes của cùng một ký tự**, nên không decode mỗi fragment độc lập thành String rồi ghép các String đã có ký tự thay thế.

### Vì sao cần cả frame limit và message limit?

Nếu max frame là 64 KiB, peer có thể gửi 10.000 frames, mỗi frame 1 KiB. Không có message limit, một aggregator có thể cố gom gần 10 MiB cho **một** message. Ngược lại, nếu chỉ có message limit nhưng frame decoder chấp nhận một frame 1 GiB, application có thể đã phải cấp phát rất nhiều trước khi bộ đếm business được chạy.

**Kiểm tra kích thước càng sớm càng tốt ở từng lớp.**

## 5. Ba loại hạn mức không được đánh đồng

Ngoài hai quota trọng tâm, production cần thêm quotas liên quan:

| Hạn mức | Ví dụ cấu hình | Ý nghĩa |
| --- | --- | --- |
| Max frame payload | 64 KiB | Một frame không được lớn hơn |
| Max message payload | 256 KiB | Tổng text/binary message sau fragmentation |
| Max HTTP handshake size | 16 KiB | HTTP Upgrade headers/body |
| Max decompressed message bytes | 256 KiB | Chống compressed message phình sau giải nén |
| Max JSON depth/items | Theo schema | Tránh CPU/memory abuse khi parse |
| Max in-flight messages per connection | 8, 16,... | Giới hạn tác vụ nghiệp vụ chưa xong |
| Max queued outbound bytes | Theo client quota | Tránh phản hồi bị giữ vô hạn khi client chậm |
| Max concurrent WebSocket channels | Theo server capacity | Quản lý socket/FD/direct memory |
| Max message processing time | Deadline hữu hạn | Không giữ backend resources quá lâu |
| Message rate limit | Token bucket | Chống số lượng lớn messages nhỏ |

Các giá trị 64 KiB/256 KiB là **ví dụ minh họa**, không phải ngưỡng mặc định an toàn cho mọi ứng dụng. Chat văn bản và video/audio streaming có nhu cầu khác nhau.

### Ví dụ chính sách 64 KiB / 256 KiB

- Text message 100 KiB bằng một frame: **reject** ở frame decoder.
- Cùng message 100 KiB chia 4 frames 25 KiB: **có thể accept** nếu fragmentation đúng.
- Message 300 KiB chia 10 frames 30 KiB: từng frame hợp lệ nhưng **reject** ở total-message limit.
- 1.000 messages riêng, mỗi message 10 KiB: từng message hợp lệ; vẫn cần **rate/in-flight limits** để bảo vệ tổng tải.

## 6. Netty cung cấp các API giới hạn nào?

| Thành phần | Vai trò |
| --- | --- |
| `WebSocketServerProtocolHandler` | Handshake và frame pipeline server |
| `WebSocketClientProtocolHandler` | Client handshake và protocol |
| `WebSocket13FrameDecoder` | Decoder RFC 6455, có frame-payload limit |
| `WebSocketServerProtocolHandler(..., maxFrameSize)` | Constructor cấu hình giới hạn frame |
| `WebSocketDecoderConfig` | Cấu hình WebSocket frame decoder ở các bản hỗ trợ |
| `WebSocketFrameAggregator(maxContentLength)` | Gom fragments, giới hạn message |
| `Utf8FrameValidator` | Kiểm tra UTF-8 text qua các fragments |
| `TextWebSocketFrame` | Text frame có content `ByteBuf` |
| `BinaryWebSocketFrame` | Binary frame có content `ByteBuf` |
| `ContinuationWebSocketFrame` | Continuation frame |
| `PingWebSocketFrame` / `PongWebSocketFrame` | Control frames |
| `CloseWebSocketFrame` | Close control frame |
| `TooLongFrameException` | Lỗi giới hạn payload trong những đường decode/aggregate |

Các version Netty 4.x có thể thay đổi constructor/builder API. Ví dụ tiếp theo dùng constructor `WebSocketServerProtocolHandler(String path, String subprotocols, boolean allowExtensions, int maxFrameSize)` phổ biến trên Netty 4.1.x. Hãy xác minh chữ ký cụ thể khi tích hợp; quan trọng nhất là **tham số frame-size không tự trở thành message-size limit**.

### WebSocketFrameAggregator khác HttpObjectAggregator

~~~text
HttpObjectAggregator:
  HttpRequest + HttpContent -> FullHttpRequest

WebSocketFrameAggregator:
  Text/Binary start + Continuation frames
    -> TextWebSocketFrame / BinaryWebSocketFrame đã ghép
~~~

Nếu muốn xử lý fragmentation theo streaming, **không** dùng WebSocketFrameAggregator rồi mong downstream vẫn nhận từng continuation.

## 7. Pipeline server với hai mức giới hạn

Pipeline điển hình cho endpoint `/ws`:

~~~text
ChannelPipeline HEAD -> TAIL, inbound

[SslHandler]                     WSS, nếu có
    |
[HttpServerCodec]                HTTP Upgrade request
    |
[HttpObjectAggregator(16 KiB)]   Giới hạn body HTTP handshake
    |
[WebSocketServerProtocolHandler(
  "/ws", null, false, 64 KiB)]    Handshake + giới hạn mỗi frame
    |
[Utf8FrameValidator]             Kiểm tra UTF-8 qua fragments
    |
[WebSocketFrameAggregator(
  256 KiB)]                      Giới hạn tổng fragmented message
    |
[BoundedMessageHandler]          Kiểm tra thêm quota nghiệp vụ
~~~

Đặt WebSocket frame aggregator sau protocol handler để nhận `WebSocketFrame` đã decode. Nếu decoder/stack đã bật xác thực UTF-8, tránh validator trùng không cần thiết theo phiên bản. Ví dụ dưới đây **tắt extensions** để tránh trộn quota payload với cơ chế giải nén.

### ServerBootstrap và child pipeline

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
import io.netty.handler.codec.http.websocketx.Utf8FrameValidator;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class BoundedWebSocketServer {

    static final int MAX_HANDSHAKE_BYTES = 16 * 1024;
    static final int MAX_FRAME_BYTES = 64 * 1024;
    static final int MAX_MESSAGE_BYTES = 256 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http-codec",
                                new HttpServerCodec(4096, 8192, 8192))
                            .addLast("http-aggregator",
                                new HttpObjectAggregator(
                                    MAX_HANDSHAKE_BYTES))
                            .addLast("websocket-protocol",
                                new WebSocketServerProtocolHandler(
                                    "/ws", null, false,
                                    MAX_FRAME_BYTES))
                            .addLast("utf8-validator",
                                new Utf8FrameValidator())
                            .addLast("websocket-aggregator",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new BoundedMessageHandler(
                                    MAX_MESSAGE_BYTES));
                    }
                });

            Channel listening = server.bind(8080).sync().channel();
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Các lời gọi `sync()` nằm ở thread `main` để quản lý vòng đời, **không** gọi `sync()/await()/join()` từ I/O `EventLoop` hay `channelRead0()`.

Với `wss://`, đặt `SslHandler` trước HTTP codec, cùng TLS trust/certificate policy thích hợp. Với production, bổ sung handshake timeout, read idle timeout, giới hạn kết nối và shutdown có deadline. `SO_BACKLOG` không phải quota của các WebSocket connections đang mở.

### HTTP quota không giới hạn WebSocket sau Upgrade

`HttpObjectAggregator(MAX_HANDSHAKE_BYTES)` chỉ xử lý HTTP objects trước khi Upgrade. WebSocket frame decoder quản lý payload sau handshake. Có thể nhận một frame 40 KiB trong khi handshake limit chỉ 16 KiB; đó là hai giao thức và hai thời điểm khác nhau.

### maxFrameSize phải nhỏ hơn hoặc bằng maxMessageBytes?

Trong ví dụ, `MAX_FRAME_BYTES <= MAX_MESSAGE_BYTES` cho phép nhận một message 100 KiB chia fragments dưới 64 KiB, nhưng chặn một frame 100 KiB. Nếu đặt max frame lớn hơn max message, vẫn cần kiểm tra max message ở tầng aggregator/application, kể cả đối với unfragmented frame. Một thiết kế nhất quán thường chọn frame cap không vượt message cap, nhưng tùy protocol nghiệp vụ.

## 8. Handler nhận message đã ghép và trả ack nhỏ

Sau WebSocketFrameAggregator, application có thể nhận message text/binary hoàn chỉnh. Handler bên dưới chỉ hỗ trợ text và kiểm tra `content().readableBytes()` trước khi decode UTF-8:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.http.websocketx.*;

public final class BoundedMessageHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private final int maxMessageBytes;

    public BoundedMessageHandler(int maxMessageBytes) {
        this.maxMessageBytes = maxMessageBytes;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        // Control frames thường do protocol handler xử lý trước.
        // Không cộng payload control vào quota text/binary message.
        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame text = (TextWebSocketFrame) frame;
            int bytes = text.content().readableBytes();

            if (bytes > maxMessageBytes) {
                closeTooBig(ctx);
                return;
            }

            String content = text.text();
            // Demo: chỉ gửi acknowledgment, không echo message lớn.
            ctx.writeAndFlush(new TextWebSocketFrame(
                "accepted:" + content.length()));
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            BinaryWebSocketFrame binary = (BinaryWebSocketFrame) frame;

            if (binary.content().readableBytes() > maxMessageBytes) {
                closeTooBig(ctx);
                return;
            }

            ctx.writeAndFlush(
                new CloseWebSocketFrame(
                    1003, "Binary payload not supported"))
                .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // Nếu Pong hoặc loại frame không mong đợi tới đây,
        // xử lý theo policy đã xác định của ứng dụng/protocol.
    }

    private static void closeTooBig(ChannelHandlerContext ctx) {
        ctx.writeAndFlush(
            new CloseWebSocketFrame(1009, "Message too big"))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        // Codec/aggregator có thể đã xử lý oversized frame/close
        // theo version. Không gửi hai Close frames mâu thuẫn.
        if (cause instanceof TooLongFrameException) {
            recordSizeReject(ctx);
        }
        ctx.close();
    }

    private static void recordSizeReject(ChannelHandlerContext ctx) {
        // Ghi metric có cardinality thấp, tránh log payload.
    }
}
~~~

`SimpleChannelInboundHandler<WebSocketFrame>` mặc định auto-release inbound frame sau callback. Không tự `release()` cả `frame` hoặc `content()` trong `channelRead0()`, và không giữ chúng cho worker sau callback nếu chưa copy/retain đúng cách.

**Close code 1009** biểu thị message quá lớn; **1003** là loại dữ liệu không được hỗ trợ. Với lỗi do decoder/aggregator, đường báo lỗi có thể khác nhau theo Netty version, handshake state và pipeline: đôi khi không còn khả năng gửi một Close frame hợp lệ. Thiết kế **một owner quyết định close**, tránh gửi trùng và dựa vào test xác minh hành vi thực.

### Vì sao không echo toàn bộ text message?

Message 200 KiB chia bốn fragments 50 KiB có thể được chấp nhận. Nếu echo thành **một** `TextWebSocketFrame` 200 KiB, peer có thể áp dụng giới hạn frame 64 KiB và từ chối. Ví dụ trả ack ngắn để không gây vấn đề fragmentation outbound; production cần quota outbound/fragmentation riêng.

## 9. Quota được đo bằng bytes, không bằng số ký tự

Text WebSocket message được mã hóa UTF-8. Số ký tự Java/Unicode và số byte payload khác nhau.

~~~java
String text = "Xin chào";
int javaUnits = text.length();
int utf8Bytes = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8).length;
~~~

`String.length()` đếm UTF-16 code units, **không** phản ánh byte length trên wire. Với emoji, một code point có thể chiếm nhiều UTF-8 bytes và 2 UTF-16 code units. Vì vậy:

- **Frame/message byte quota:** kiểm tra `ByteBuf.readableBytes()` sau decode, trước khi tạo String.
- **Business character quota:** nếu sản phẩm giới hạn số code points/grapheme clusters, đo riêng sau khi decode/validate.
- **JSON/schema quota:** giới hạn độ sâu, số phần tử, độ dài từng field và CPU parse.

### Validate UTF-8 qua fragments

Một text message bị chia giữa hai bytes của một UTF-8 character là hợp lệ nếu **toàn message** tạo thành UTF-8 hợp lệ. Không kiểm tra mỗi fragment như một String hoàn chỉnh rồi gắn ký tự thay thế.

`Utf8FrameValidator` hoặc cơ chế validator tương ứng phải theo dõi trạng thái text qua fragments. Một text message không hợp lệ nên được đóng theo protocol error/invalid payload policy (ví dụ close status 1007 khi phù hợp). Không phải cứ vượt quota thì dùng 1007; quá kích thước dùng 1009.

## 10. Control frames giữa message fragments

Theo RFC 6455, control frames có thể xuất hiện giữa các fragments của một message. Ví dụ:

~~~text
Text start (FIN=false, 30 KiB)
Ping       (FIN=true, 4 bytes)
Continuation (FIN=false, 20 KiB)
Pong       (FIN=true, 4 bytes)
Continuation (FIN=true, 15 KiB)

Text message byte total = 30 + 20 + 15 = 65 KiB.
Ping/Pong payload không phải phần text message này.
~~~

Bốn lỗi thường gặp:

1. Cộng cả Ping/Pong vào message bytes và từ chối nhầm.
2. Đợi toàn bộ message được ghép xong mới trả Pong, làm heartbeat timeout.
3. Cho phép Ping có payload lớn hơn 125 bytes vì message cap là 256 KiB.
4. Coi Close frame là một continuation rồi trả dữ liệu sau khi connection đã bắt đầu đóng.

`WebSocketServerProtocolHandler` xử lý nhiều khía cạnh control frames; các chi tiết tự động phản hồi Ping, bỏ/forward Pong và close handshake cần được xác minh theo cấu hình/version. Nếu tự xử lý control frames, phải giữ quy tắc frame control độc lập và không chặn EventLoop.

## 11. Giới hạn message không có nghĩa giới hạn tổng bộ nhớ

Giả sử:

- 10.000 WebSocket connections.
- Mỗi connection có thể gom một message tối đa 256 KiB.
- Ở thời điểm xấu nhất, mọi connection đều gửi gần giới hạn.

Chỉ dữ liệu message có thể lên tới khoảng **2,44 GiB** trước khi tính TLS buffers, HTTP headers, pooled allocator, worker queues và outbound writes. Một quota per-message hợp lý vẫn có thể làm hết memory ở quy mô lớn.

Cần thêm:

- Số connections tối đa theo node và tenant.
- Quota số message đang được xử lý đồng thời trên Channel.
- Giới hạn bytes retained trong worker queue và pending map.
- Outbound write buffer high/low watermarks.
- Deadline cho fragmented message đang chờ fragment cuối.
- Rate limit messages/s và bytes/s.
- Khi bị quá tải: reject/close/cancel hoặc queue hữu hạn, không giữ vô hạn.

### Inbound quota và outbound backpressure khác nhau

`Channel.isWritable()` thường phản ánh áp lực outbound buffer của Channel. Nó không nói toàn bộ message inbound đã được decode/aggregate chiếm bao nhiêu memory. Do đó chỉ nhìn `isWritable()` không thể thay giới hạn frame, message, aggregation concurrency hoặc worker queue.

### Cân nhắc fair sharing

Một client tạo message 250 KiB liên tục có thể chiếm nhiều CPU, heap/direct memory hơn một client chỉ gửi 1 KiB mỗi phút. Quota nên kết hợp **bytes/s**, **messages/s**, **pending operations**, **connection lifetime**, và giới hạn tenant nếu dùng chung hạ tầng.

## 12. Không dùng aggregator: kiểm soát tổng message theo từng fragment

Với message rất lớn, đôi khi ứng dụng cần xử lý dữ liệu từng phần mà **không** giữ toàn bộ payload trong bộ nhớ. Khi đó, bỏ `WebSocketFrameAggregator` và tự theo dõi:

- Fragment đầu là text hay binary.
- Tổng byte đã nhận của message hiện tại.
- Frame cuối (FIN=1) và trạng thái completion.
- Control frames xen giữa.
- Deadline nhận đủ một message.
- Cleanup khi close, exception hoặc handler bị gỡ.

Một state machine per-channel:

~~~text
IDLE
  |
  +-- Text/Binary FIN=1 --> consume one-frame message --> IDLE
  |
  +-- Text/Binary FIN=0 --> FRAGMENTED
                               |
                               +-- Continuation FIN=0 --> FRAGMENTED
                               |
                               +-- Ping/Pong --> vẫn FRAGMENTED
                               |
                               +-- Continuation FIN=1 --> IDLE
                               |
                               +-- quá byte/time quota --> CLOSING
                               |
                               +-- new Text/Binary opener --> protocol error
~~~

### Handler đếm tổng byte không lưu fragments

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class StreamingSizeGuard
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final long MAX_MESSAGE_BYTES = 256 * 1024L;
    private static final long FRAGMENT_TIMEOUT_SECONDS = 10;

    private boolean fragmented;
    private long bytesInMessage;
    private ScheduledFuture<?> timeout;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof PingWebSocketFrame ||
                frame instanceof PongWebSocketFrame ||
                frame instanceof CloseWebSocketFrame) {
            // Control frame không thuộc message data đang ghép.
            // Protocol handler thường xử lý riêng các control frames.
            return;
        }

        boolean continuation =
            frame instanceof ContinuationWebSocketFrame;
        boolean opener =
            frame instanceof TextWebSocketFrame ||
            frame instanceof BinaryWebSocketFrame;

        if (!continuation && !opener) {
            close(ctx, 1002, "Unexpected opcode");
            return;
        }

        if (continuation && !fragmented) {
            close(ctx, 1002, "Unexpected continuation");
            return;
        }

        if (opener && fragmented) {
            close(ctx, 1002, "New message during fragmentation");
            return;
        }

        if (opener) {
            bytesInMessage = 0;
            if (!frame.isFinalFragment()) {
                fragmented = true;
                timeout = ctx.executor().schedule(
                    () -> {
                        if (fragmented) {
                            close(ctx, 1008, "Fragment timeout");
                        }
                    },
                    FRAGMENT_TIMEOUT_SECONDS,
                    TimeUnit.SECONDS);
            }
        }

        ByteBuf chunk = frame.content();
        int length = chunk.readableBytes();

        // Cách trừ tránh overflow khi bytesInMessage + length.
        if (length > MAX_MESSAGE_BYTES - bytesInMessage) {
            close(ctx, 1009, "Message too big");
            return;
        }

        bytesInMessage += length;

        consumeChunkDuringCallback(chunk);

        if (frame.isFinalFragment()) {
            completeMessage(bytesInMessage);
            reset();
        }
        // SimpleChannelInboundHandler tự release frame inbound.
    }

    private static void consumeChunkDuringCallback(ByteBuf chunk) {
        // Chỉ đọc trong callback; không giữ ByteBuf nếu chưa retain/copy.
        // Parser streaming thật phải xử lý đúng ranh giới UTF-8/codecs.
    }

    private static void completeMessage(long bytes) {
        // Kết thúc message ở tầng ứng dụng.
    }

    private void reset() {
        fragmented = false;
        bytesInMessage = 0;
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
    }

    private void close(
            ChannelHandlerContext ctx, int code, String reason) {
        reset();
        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        reset();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        reset();
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        reset();
        ctx.close();
    }
}
~~~

**Sử dụng:** thay `WebSocketFrameAggregator` và `BoundedMessageHandler` bằng `StreamingSizeGuard` trong pipeline của phần 7. Đừng đặt cả hai theo thứ tự rồi mong StreamingSizeGuard vẫn nhận fragments, vì aggregator đã gom chúng trước.

### Giới hạn của ví dụ streaming

Đây là khung **đếm byte**, chưa phải parser nghiệp vụ hoàn chỉnh:

- `completeMessage()` phải phân biệt text/binary và xây dựng semantics phù hợp.
- Đối với text, không decode từng fragment độc lập; dùng UTF-8 validator/streaming decoder giữ trạng thái qua fragments.
- `consumeChunkDuringCallback()` phải xử lý non-blocking, và nếu giữ dữ liệu qua callback phải copy/retain.
- Cần giới hạn bytes đã offload, số task, disk/storage và outbound queue ngoài max message.
- Nếu scheduling timer thất bại lúc EventLoop shutdown, phải đóng/dọn state theo error path (không để message sống vô hạn).
- Nếu pipeline/protocol handler đã xử lý close control frames, không phát thêm close trùng.
- Cơ chế deadline phải phù hợp tổng thời gian message, kể cả peer gửi fragments rất nhỏ liên tục.

### Ví dụ này không “stream” text vào một String vô hạn

Nếu bên trong `consumeChunkDuringCallback()` code chỉ `ByteArrayOutputStream.write(...)` hoặc `StringBuilder.append(...)` rồi giữ hết nội dung đến FIN, thực tế bạn đã tự tạo một aggregator. Khi đó vẫn phải giới hạn số bytes, bộ nhớ, và kiểm soát bùng nổ các request song song.

## 13. Compression và decompression bomb

WebSocket có extension như `permessage-deflate`. Payload **trên đường truyền** có thể nhỏ nhưng sau giải nén rất lớn:

~~~text
Compressed WebSocket payload: 12 KiB
                |
                v
      Decompression / extension
                |
                v
Uncompressed message: 4 MiB

Nếu policy chỉ check 64 KiB compressed frame -> nhìn có vẻ hợp lệ
Nhưng application phải xử lý 4 MiB -> vượt quota 256 KiB
~~~

Khi bật WebSocket compression trong Netty (ví dụ sử dụng thành phần `WebSocketServerCompressionHandler` ở cấu hình tương thích), cần phân biệt:

1. **Wire frame bytes:** kích thước frame trước/ở ranh giới extension.
2. **Decompressed bytes:** nội dung sau extension decompression.
3. **Aggregated message bytes:** tổng nội dung khi ghép fragments.
4. **Application-decoded bytes/objects:** khi parse JSON/Protobuf/etc.

Vị trí và thứ tự thực tế của extension decoder trong pipeline phải được kiểm chứng theo Netty version. **Một cách đo bảo vệ memory có giá trị là đặt tổng-size guard trên nội dung đã được giải nén trước khi ứng dụng giữ lại**; đồng thời giới hạn tỷ lệ giải nén, CPU time, số stream/connection và concurrency.

### Khi nào nên tắt compression?

Nếu service chỉ truyền các message nhỏ, hoặc nhiều message có chứa dữ liệu nhạy cảm khó kiểm soát context nén, việc tắt compression giúp giảm CPU, complexity và rủi ro nén dữ liệu có tỷ lệ quá cao. Bật compression phải dựa trên số liệu và chính sách bảo mật, không mặc định để giảm traffic trong mọi tình huống.

### Không tin Content-Length sau Upgrade

WebSocket messages không dùng HTTP `Content-Length` để nói tổng kích thước. Một header Content-Length thuộc HTTP handshake không thể giới hạn số bytes của một WebSocket message sau khi nâng cấp.

## 14. UTF-8, JSON và message type có giới hạn riêng

WebSocket phân biệt text và binary. Text frames có semantics UTF-8, còn binary frames chứa bytes tùy ý. Không tự dùng String conversion trên binary payload như một bước kiểm tra size.

Với text JSON:

~~~text
Wire:       TextWebSocketFrame + continuations
Protocol:   validate UTF-8 toàn message
Quota:      max message UTF-8 bytes
Parser:     max JSON depth, number of keys, string lengths
Business:   max messages/s, max in-flight tasks
~~~

Một text message 128 KiB có thể chứa JSON với nesting sâu hoặc hàng nghìn keys. Chỉ chặn max byte **không** đủ chống CPU exhaustion. Parser phải có depth/item limits, timeouts và rate limiting.

### Tại sao không chỉ so sánh String.length()?

~~~java
String message = "😀😀😀";
int codeUnits = message.length(); // 6 UTF-16 code units
int utf8Bytes = message.getBytes(
    java.nio.charset.StandardCharsets.UTF_8).length; // 12 bytes
~~~

Quota frame/message ở tầng WebSocket tính bằng payload **bytes**. Business rule như “tối đa 200 ký tự người dùng nhìn thấy” cần được định nghĩa riêng, không lấy byte cap làm số chữ.

### Bản tin binary phải có schema

Nếu service hỗ trợ binary Protobuf/custom messages, vẫn cần giới hạn field sizes, nesting, số phần tử, tránh tin vào length field của payload không xác thực. WebSocket framing chỉ đảm bảo ranh giới message ở tầng giao thức, không bảo đảm payload nghiệp vụ hợp lệ.

## 15. ByteBuf ownership: giới hạn đúng nhưng release sai vẫn lỗi

`WebSocketFrame` là một `ByteBufHolder` reference-counted. Với handler mặc định:

~~~java
public final class TextOnlyHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        ByteBuf payload = frame.content();
        int bytes = payload.readableBytes();
        String text = frame.text();

        // Không frame.release() hoặc payload.release() ở đây.
        // SimpleChannelInboundHandler auto-release frame khi return.
    }
}
~~~

Những quy tắc cần nhớ:

- **Consume:** `SimpleChannelInboundHandler` auto-release message matching khi callback kết thúc.
- **Forward:** nếu dùng `ChannelInboundHandlerAdapter`, gọi `ctx.fireChannelRead(frame)` và không release cùng reference.
- **Drop:** handler tự quản lý inbound phải `ReferenceCountUtil.release(frame)` khi không forward.
- **Async worker:** copy bytes hoặc `retain()/retainedDuplicate()` trước khi callback return; worker chịu trách nhiệm release reference được retain.
- **Outbound:** khi đã `ctx.writeAndFlush(new TextWebSocketFrame(...))`, outbound pipeline sở hữu message đó; không release thêm ở caller.
- **Aggregator:** nó quản lý các fragments được tiêu thụ theo hợp đồng; downstream release **aggregated frame** mình nhận, không release từng fragment mà aggregator đã dùng.

### Kiểm chứng refCnt() sau một callback auto-release

Một test nhỏ có thể giữ biến tham chiếu **chỉ để quan sát** refcount sau khi handler tiêu thụ frame, không đọc lại payload đã release:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class AutoReleaseFrameCheck {

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx,
                        TextWebSocketFrame frame) {
                    if (frame.refCnt() <= 0) {
                        throw new AssertionError("Frame already released");
                    }
                    // Không retain, không forward: framework sẽ release.
                }
            });

        TextWebSocketFrame message = new TextWebSocketFrame("abc");
        try {
            channel.writeInbound(message);
            if (message.refCnt() != 0) {
                throw new AssertionError("Expected auto-release");
            }
            // Không dùng message.text() sau khi refCnt() == 0.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Ở đây `refCnt()` giúp xác minh lifecycle trong test. Trong production, không nên giữ pointer tới một frame đã auto-release; nếu cần giữ payload để xử lý sau thì copy hoặc retain **trước** khi callback kết thúc.

### Sai: giữ content rồi dùng sau callback

~~~java
private ByteBuf saved;

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    saved = frame.content(); // SAI: chưa retain/copy.
    scheduleWorker(() -> parse(saved));
}
~~~

Sau callback, framework có thể release frame, và `saved` không còn hợp lệ. Đúng hơn, copy thành `byte[]` có hạn mức hoặc tạo retained view với owner rõ ràng.

### Copy sang worker để giảm rủi ro lifetime

~~~java
ByteBuf source = frame.content();
byte[] snapshot = new byte[source.readableBytes()];
source.getBytes(source.readerIndex(), snapshot);

try {
    boundedExecutor.execute(() -> {
        // snapshot là mảng độc lập với pooled ByteBuf.
        processBinary(snapshot);
    });
} catch (RejectedExecutionException overloaded) {
    rejectOrClose(ctx);
}
~~~

Đoạn code minh họa dùng các hàm/executor do ứng dụng định nghĩa. Với payload lớn, copy cũng tiêu thụ bộ nhớ: giới hạn queue bytes và max in-flight, tránh biến một leak direct memory thành heap OOM.

## 16. Backpressure: một client chậm có thể ảnh hưởng cả server

Bên cạnh inbound message size, server có thể gửi dữ liệu nhanh hơn client đọc. Outbound buffer sẽ tích lũy.

~~~text
Incoming messages -> business handler -> outbound writes
                                         |
                                         v
                                 Channel outbound queue
                                         |
                              client đọc nhanh hay chậm?
                               /                \
                          nhanh                  chậm
                           |                      |
                        flush tốt           pending bytes tăng
                                                 |
                                             isWritable=false
~~~

Trên Netty, có thể đặt write buffer watermarks:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        32 * 1024, 64 * 1024))
~~~

Nhớ import `io.netty.channel.WriteBufferWaterMark` cho code này.

Trong handler:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

`pauseProducerFor()/resumeProducerFor()` là chính sách ứng dụng, không có sẵn. `isWritable()` chỉ là tín hiệu gần thời gian thực; giá trị có thể đổi ngay sau khi kiểm tra.

### Chính sách với outbound messages

| Loại dữ liệu | Khi client non-writable |
| --- | --- |
| Typing/presence | Drop hoặc coalesce trạng thái mới |
| Live telemetry | Sampling/coalesce/batch |
| Chat message bắt buộc | Bounded per-client queue, ACK hoặc disconnect |
| Snapshot trạng thái | Bỏ snapshot cũ, giữ bản mới nhất |
| Business command cần giao | Deadline, retry/ACK và quota rõ |

**Không tự ý retry mọi message** chỉ vì write future fail. Một send không chứng minh peer đã nhận hoặc application đã xử lý; nếu cần delivery guarantee, phải có ACK/idempotency ở protocol nghiệp vụ.

### setAutoRead(false) không xóa outbound bytes

Tạm dừng inbound read có thể giảm dữ liệu mới từ peer, nhưng không tự giải quyết outbound data đã nằm trong queue. Nó cũng có thể làm heartbeat/ping xử lý chậm nếu policy không cẩn thận. Muốn inbound backpressure nên có cơ chế resume rõ ràng và cân nhắc fairness cho nhiều Channel trên cùng EventLoop.

## 17. Close codes và lỗi giới hạn

Các close status WebSocket quan trọng:

| Code | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| 1000 | Normal closure | Client/server kết thúc bình thường |
| 1002 | Protocol error | Continuation không hợp lệ, opcode/framing sai |
| 1003 | Unsupported data | Chỉ hỗ trợ text nhưng nhận binary |
| 1007 | Invalid payload data | Text không hợp lệ UTF-8 |
| 1008 | Policy violation | Deadline/authorization/rate policy |
| 1009 | Message too big | Vượt frame/message quota |
| 1011 | Unexpected server condition | Lỗi server không thể hoàn thành trao đổi |

Các status như **1005, 1006, 1015 không được gửi như close status trên wire**; chúng dành cho ý nghĩa đặc biệt hoặc biểu diễn nội bộ.

### Không luôn gửi Close frame được

Khi decoder phát hiện frame không hợp lệ hoặc lỗi xảy ra trước khi handshake hoàn tất, đôi lúc connection phải đóng trực tiếp. Nếu đã gửi một Close frame, không đua nhau gửi frame thứ hai từ nhiều handler. Cần test đường lỗi trên Netty version thực tế thay vì giả định mọi decoder exception đều được ứng dụng chuyển thành 1009.

### Đừng log payload bị từ chối

Khi chặn oversized message, đủ ghi: channel ID/tenant đã được kiểm soát, frame/message byte counts, limit, close code, loại lỗi và thời điểm. Không log toàn bộ message trái phép hoặc token/credential chỉ để debug.

## 18. Giới hạn fragmentation theo thời gian

Byte quota không chống được một client:

1. Gửi text opener `FIN=false` dài 1 byte.
2. Chờ rất lâu không gửi continuation cuối.
3. Tiếp tục giữ trạng thái partially aggregated message và tài nguyên.

Vì thế cần **deadline** từ fragment đầu tới FIN cuối. Có thể thêm giới hạn số fragments, messages/s và connection idle timeouts.

`WebSocketFrameAggregator` giải quyết aggregate byte size, nhưng đừng mặc định nó áp dụng business-level per-message deadline đúng SLA. Deadline có thể được theo dõi bởi một handler per-channel trước/hoặc sau một đường xử lý được thiết kế phù hợp. Nếu cần đếm fragments và giám sát thời gian ngay từ opener, đặt guard **trước aggregator** hoặc dùng streaming state machine như phần 12.

~~~text
Fragmented message:
  opened_at = t0
  bytes_received <= max_message
  fragments_received <= max_fragments
  now - t0 <= message_deadline

Violation -> reject/close, cancel timer, release retained data.
~~~

Lưu ý: TCP có thể ngừng đọc nhưng connection vẫn chưa inactive. Request/message deadline bổ sung cho ping/pong keepalive; không thay thế nhau.

## 19. Security: ngăn bypass quota bằng hành vi đối kháng

Các trường hợp cần tính đến khi đối diện client không tin cậy:

- Nhiều fragments rất nhỏ để vượt tổng message limit.
- Text frame có UTF-8 bị chia giữa fragment boundary.
- Một frame khai báo độ dài rất lớn trên wire.
- Compression bomb với payload nén nhỏ nhưng giải nén khổng lồ.
- Control frame không hợp lệ (payload quá 125 bytes, FIN sai).
- Ping flood hoặc message flood dù từng frame rất nhỏ.
- Message opener rồi kéo dài vô hạn, không có FIN cuối.
- Gửi rất nhiều connections qua IP/tenant khác nhau.
- JSON/Protobuf parse abuse sau khi đã qua WebSocket size limit.
- Tạo nhiều outbound messages cho một client không đọc.
- Gửi frames bị mask sai hoặc vi phạm extension RSV rules.
- Thử gửi message mới khi previous fragmented message chưa kết thúc.

Quota hiệu quả phải đặt ở **nhiều lớp**, và tất cả các lớp cần cleanup khi reject:

~~~text
HTTP handshake limits
     |
WebSocket wire frame decoder limits
     |
UTF-8 / compression extension validation
     |
Message aggregation byte limit / streaming byte counter
     |
Business schema + rate/inflight/time quotas
     |
Bounded worker/outbound queues
     |
Metrics, timeout, close/error cleanup
~~~

Nếu sử dụng reverse proxy/CDN để terminate WebSocket, cần biết ranh giới nào thực thi limits: frame/message quota của proxy không bảo đảm backend Netty luôn an toàn, và ngược lại.

## 20. EmbeddedChannel: kiểm tra gom message phân mảnh

`EmbeddedChannel` cho phép test WebSocket handlers trong bộ nhớ. Với `WebSocketFrameAggregator`, test trực tiếp các WebSocketFrame objects **không cần handshake HTTP**; nhưng vì không đi qua raw frame decoder, test này chỉ chứng minh aggregation/message limit, **không** chứng minh masking, WebSocket frame header hoặc `maxFramePayloadLength`.

Ví dụ test một text message được chia hai frames:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.StandardCharsets;

public final class FragmentAggregationCheck {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new WebSocketFrameAggregator(32));

        try {
            ch.writeInbound(new TextWebSocketFrame(
                false, 0,
                Unpooled.copiedBuffer(
                    "Hello ", StandardCharsets.UTF_8)));

            check(ch.readInbound() == null,
                "Fragment opener must not appear as full message");

            ch.writeInbound(new ContinuationWebSocketFrame(
                true, 0,
                Unpooled.copiedBuffer(
                    "world", StandardCharsets.UTF_8)));

            TextWebSocketFrame full = ch.readInbound();
            check(full != null, "Missing aggregated text message");

            try {
                check(full.isFinalFragment(),
                    "Result should be a final message");
                check("Hello world".equals(full.text()),
                    "Incorrect aggregated payload");
                check(full.content().readableBytes() == 11,
                    "Expected 11 UTF-8 bytes");
            } finally {
                full.release(); // Test sở hữu message từ readInbound.
            }
        } finally {
            ch.finishAndReleaseAll();
        }

        System.out.println("PASS: two fragments -> one message");
    }
}
~~~

### Test đang xác minh điều gì?

- Opener với `FIN=false` chưa được đưa tới downstream như message hoàn chỉnh.
- Continuation có `FIN=true` kết thúc message.
- Payload hợp nhất có đúng 11 bytes và nội dung mong đợi.
- Test tự release aggregated `TextWebSocketFrame` sau khi nhận từ `readInbound()`.
- Phần còn tồn trong EmbeddedChannel được dọn bằng `finishAndReleaseAll()`.

Đừng gọi `full.content().release()` rồi `full.release()`: đó là giảm refcount hai lần cho cùng ownership.

## 21. EmbeddedChannel: tách test frame-limit và message-limit

Một test tổng hợp nên có **hai pipeline độc lập**, vì frame decoder và frame aggregator hoạt động ở hai ranh giới khác nhau.

### Case A: một frame vượt giới hạn

Cấu hình:

~~~java
// Decoder phía server kỳ vọng frames do client mask trên wire.
EmbeddedChannel frameDecoder = new EmbeddedChannel(
    new WebSocket13FrameDecoder(true, false, 8)
);
~~~

Dùng một `WebSocket13FrameEncoder(true)` ở client test để tạo **masked raw WebSocket frame** có payload 9 bytes, rồi đưa các ByteBuf encoded vào frameDecoder. Điều cần chứng minh: decoder từ chối frame **trước** khi application nhận 9-byte message.

Không test bằng cách đưa thẳng `new TextWebSocketFrame("123456789")` vào pipeline chỉ có `WebSocket13FrameDecoder`: decoder nhận **raw ByteBuf**, còn TextWebSocketFrame là message **sau decode**, sẽ không kiểm tra WebSocket wire length theo cách bạn nghĩ.

Khi kiểm thử lỗi decoder, API có thể ném exception, đóng Channel hoặc truyền exception đến pipeline theo cấu hình/version. Dọn tất cả raw/decoded ByteBuf theo ownership và xác minh không có outbound data bị giữ. Nếu test error path dùng `EmbeddedChannel.writeInbound()`, không release thêm input mà decoder đã nhận ownership.

### Case B: mỗi frame hợp lệ, tổng message vượt giới hạn

Cấu hình:

~~~java
EmbeddedChannel messageAggregator = new EmbeddedChannel(
    new WebSocketFrameAggregator(8)
);
~~~

Đưa hai WebSocket frames được dựng ở tầng object:

~~~java
messageAggregator.writeInbound(new TextWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("12345", StandardCharsets.US_ASCII)));

// 5 bytes đầu hợp lệ; continuation thêm 4 -> tổng 9 > 8.
messageAggregator.writeInbound(new ContinuationWebSocketFrame(
    true, 0,
    Unpooled.copiedBuffer("6789", StandardCharsets.US_ASCII)));
~~~

Đây là **đoạn ý tưởng fault injection**, không phải test hoàn chỉnh có thể chạy không bắt exception. Theo hành vi Netty version, oversize có thể làm lời gọi viết ném lỗi, báo qua pipeline, phát close hoặc chuyển Channel sang trạng thái đóng. Test production cần bao quanh error path và kiểm tra **không có message 9 bytes nào được giao cho application**, không còn retained buffers/timer, đồng thời kiểm tra close/error semantics tương ứng.

**Không dùng một code snippet “happy path” rồi mặc định mọi bản Netty đều có cùng hình thức báo lỗi 1009.** Điều quan trọng là quota có hiệu lực và cleanup đúng; số close frame và exception type cần test trên đúng version đang dùng.

### Case C: một message vừa đủ hạn mức

Giới hạn 8 bytes, gửi một frame text 8 bytes hoặc chia 3 + 5; phải được xử lý hợp lệ nếu sequence/protocol đúng.

### Case D: chuỗi fragments không kết thúc

Giới hạn message 8 bytes, gửi opener FIN=false 1 byte rồi không gửi tiếp. Đây không phải oversize, nhưng phải bị kiểm soát bởi **message lifetime deadline**, chứ không thể trông chờ byte limit tự đóng.

## 22. Kiểm thử RFC 6455, UTF-8, compression và backpressure

Ma trận bao quát các trường hợp nên triển khai thành JUnit hoặc integration tests theo Netty version thực tế:

| Test | Mong đợi |
| --- | --- |
| Một text frame nhỏ dưới max frame | Chấp nhận, đúng payload |
| Một frame vượt maxFramePayloadLength | Frame decoder từ chối, không dispatch ứng dụng |
| Hai fragments tổng dưới max message | Aggregator phát đúng một text/binary message |
| Nhiều fragments tổng vượt max message | Từ chối, cleanup và close/error policy |
| Message đúng bằng maxMessageBytes | Chấp nhận nếu các giới hạn khác hợp lệ |
| Message vượt maxMessageBytes đúng 1 byte | Từ chối |
| Một unfragmented message vượt business cap | App guard từ chối dù không có continuation |
| Ping xen giữa fragments | Control được xử lý, không cộng vào data message bytes |
| Control frame FIN=0 | Decoder báo protocol error |
| Ping/Pong payload 126 bytes | Protocol error; control cap tối đa 125 |
| Text UTF-8 chia giữa code-point bytes | Ghép và validate đúng toàn message |
| Text bytes UTF-8 không hợp lệ | 1007/protocol rejection theo policy |
| Continuation không có opener | Protocol error |
| Opener mới giữa fragmented message | Protocol error |
| Mask bit không hợp lệ theo chiều client/server | Decoder từ chối |
| RSV bits không hợp lệ khi chưa thương lượng extension | Decoder từ chối |
| Compression tỷ lệ giải nén cực cao | Decompressed-size/quota bảo vệ memory |
| Message opener FIN=false rồi im lặng | Deadline đóng/cleanup |
| Client gửi messages nhỏ với tần suất cực cao | Rate/in-flight quota |
| Nhiều connection gửi gần max message đồng thời | Connection/global memory cap |
| Client chậm đọc outbound | Watermark, bounded queue, drop/disconnect policy |
| Client đóng trong khi aggregator đang ghép | Codec/handler release retained buffers |
| Worker task giữ snapshot từ payload | Snapshot còn hợp lệ sau auto-release |
| Worker queue reject task sau retain | Release retained reference của task chưa bàn giao |
| Shutdown hủy task trong queue | Dọn buffers của những task chưa chạy |
| WebSocket handshake sai | Không coi lỗi HTTP handshake là WebSocket frame limit |
| WebSocket over TLS | Handshake và dữ liệu đi qua SslHandler đúng thứ tự |

### Phải phân biệt unit test với integration test

- Test trực tiếp `WebSocketFrameAggregator`: kiểm tra aggregation và quota payload.
- Test raw frame encoder/decoder: kiểm tra WebSocket frame header, mask, OPCODE, FIN và frame limit.
- Test HTTP Upgrade thực: kiểm tra handshake và việc pipeline chuyển từ HTTP sang WebSocket.
- Test WSS socket thật: kiểm tra TLS và ALPN/connection lifecycle.
- Test mạng có tải: kiểm tra nhiều connections, fragment timeout, direct memory, outbound slow consumer.

Một `EmbeddedChannel` đơn lẻ không mô phỏng được toàn bộ tốc độ đọc TCP, mất gói, NAT hoặc các tình huống TLS sống thật.

## 23. Khi nào nên chọn aggregator, khi nào nên streaming?

| Tiêu chí | Dùng WebSocketFrameAggregator | Dùng streaming guard |
| --- | --- | --- |
| Message nhỏ/vừa, giới hạn rõ | Phù hợp | Có thể nhưng nhiều code |
| Cần `String`/DTO đầy đủ trước business parse | Thuận tiện | Phải tự ghép hoặc parser streaming |
| Message lớn nhiều MB | Tốn bộ nhớ cho toàn message | Thường phù hợp hơn |
| Muốn xử lý chunk ngay khi nhận | Không, aggregator chờ FIN | Có |
| Kiểm tra max total message bytes | Cấu hình maxContentLength | Tự đếm bytes qua fragments |
| Deadline chờ FIN | Cần bổ sung policy/handler nếu không có sẵn | Có thể tích hợp vào state machine |
| Control frames xen kẽ | Protocol handler và pipeline cần xử lý đúng | Handler tự giữ state và không đếm control |
| ByteBuf ownership | Aggregator + full frame auto-release | Từng fragment auto-release hoặc manual release |
| Complexity | Thấp hơn | Cao hơn, nhiều trạng thái/race |
| Backpressure tới storage/worker | Vẫn cần bổ sung | Cần thiết rõ ràng |

### Một chiến lược thực dụng

Với chat realtime và notifications có message giới hạn 16–256 KiB, sử dụng frame decoder limit + `WebSocketFrameAggregator` + handler kiểm tra size/rate thường dễ duy trì hơn.

Với streaming binary data hoặc hệ thống cần xử lý hàng trăm MB, không cố tăng maxMessageBytes lên rất lớn rồi gom hết trong memory. Hãy thiết kế **protocol nghiệp vụ chia message thành nhiều đơn vị có thể xác nhận** hoặc xử lý fragments từng phần kèm quota/deadline, backpressure, idempotency và validation riêng.

## 24. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ cấu hình maxFramePayloadLength | Fragmented message vẫn có thể quá lớn | Giới hạn tổng message |
| Dùng HttpObjectAggregator để giới hạn WebSocket | Không bao phủ dữ liệu sau Upgrade | Dùng WebSocketFrameAggregator hoặc streaming guard |
| Chỉ kiểm tra String.length() | Giới hạn byte UTF-8 không chính xác | Dùng readableBytes trước decode |
| Decode mỗi text fragment thành String | Làm hỏng UTF-8 bị chia giữa fragments | Validate/decode toàn text message |
| Coi mỗi TextWebSocketFrame là full message | Xử lý thiếu continuation | Kiểm tra FIN hoặc dùng aggregator |
| Bỏ qua Ping/Pong xen fragments | Heartbeat lỗi/đếm sai quota | Tách control và data frames |
| Cho phép control frame >125 bytes | Vi phạm RFC 6455 | Để frame decoder validate |
| Dùng maxMessageBytes rất lớn cho mọi kết nối | OOM khi nhiều connections đồng thời | Chọn quota theo capacity; global budget |
| Chặn frame quá lớn sau khi đã cấp phát toàn bộ | Peak memory vẫn lớn | Chặn sớm tại frame decoder |
| Bật compression nhưng chỉ đo compressed bytes | Decompression bomb | Kiểm tra size sau giải nén |
| Một client gửi message nhỏ liên tục | DoS CPU/queue dù message size hợp lệ | Rate/in-flight quotas |
| Fragment đầu tới rồi không có FIN cuối | Giữ aggregation state rất lâu | Message deadline, cleanup khi close |
| Giữ WebSocketFrame sau auto-release | Use-after-release | Copy hoặc retain trước async |
| Release frame và content riêng | Double release | Release holder đúng một lần |
| Write frame rồi release ngay tại caller | Outbound use-after-release | Pipeline đã nhận ownership |
| Echo aggregated 200 KiB thành một frame 200 KiB | Có thể vượt peer frame limit | Fragment outbound hoặc ack nhỏ |
| Gọi sync() trong channelRead0 | Chặn EventLoop | Listener/callback bất đồng bộ |
| setAutoRead(false) rồi không resume | Kết nối không tiến triển | Chỉ pause khi có resume policy |
| Không kiểm thử decoder mask/FIN | Client độc hại bypass happy-path tests | Raw encoder/decoder tests |
| Gửi hai Close frames cho một lỗi | Close handshake lộn xộn | Chọn một handler owner |
| Giả định close 1009 luôn gửi được | Decoder có thể đã phá kết nối | Kiểm tra error path/version thực |
| Log nguyên message oversized | Lộ dữ liệu, tăng IO | Log counts/metadata an toàn |

## 25. Tình huống thiết kế: hệ thống chat có 20.000 kết nối

**Bối cảnh:** một node chat phục vụ nhiều clients WebSocket. Message text thông thường nhỏ hơn 8 KiB; có hỗ trợ payload binary cho một vài feature; một số client mạng chậm; có proxy phía trước.

Chính sách tham khảo:

- Text frame limit: 16 KiB.
- Text message limit: 32 KiB.
- Binary upload chuyển sang endpoint/protocol riêng khi lớn.
- Limit số message đang xử lý đồng thời trên một Channel.
- Limit bytes/s và messages/s theo Channel/tenant.
- Deadline cho fragmented message, không để giữ mãi fragment đầu.
- Compression mặc định tắt nếu không có lợi ích rõ ràng.
- Backpressure ở outbound: coalesce presence; hàng đợi chat có giới hạn; disconnect slow consumer kéo dài.
- Kiểm thử với 20.000 connections không cùng nghĩa phải để mỗi connection giữ quota cực đại đồng thời.
- Khi từ chối, trả close code tương ứng nếu handshake/Channel cho phép, cleanup toàn bộ state/timer/retained buffers.

### Vì sao byte quota không thay rate limit?

Một client gửi 200 messages mỗi giây, mỗi message 1 KiB, luôn nằm dưới giới hạn 32 KiB. Tuy vậy nó tạo 200 callback/s, 200 lượt validation, parse và có thể 200 backend tasks/s. Trên 20.000 connections, đó là tải có thể rất lớn. Giới hạn từng message không thể thay giới hạn *tốc độ và mức đồng thời*.

### Proxy và backend phải thống nhất

Nếu proxy giới hạn frame 1 MiB còn backend 16 KiB, client có thể handshake thành công nhưng message bị backend từ chối. Điều đó có thể hợp lệ theo policy; cần truyền thông rõ cho client và đo tỷ lệ rejected frames. **Không tin proxy duy nhất** để bảo vệ backend: một tuyến nội bộ khác hoặc cấu hình sai có thể bỏ qua proxy.

## 26. Bài tập vận dụng

1. **Một message 300 KiB chia thành 6 frames 50 KiB, max frame 64 KiB, max message 256 KiB. Kết quả?** Từng frame được decoder chấp nhận; toàn message phải bị từ chối bởi aggregator/streaming counter.
2. **Một message 100 KiB trong đúng một frame, cùng giới hạn trên. Kết quả?** Bị từ chối ngay ở frame decoder.
3. **Vì sao HttpObjectAggregator(16 KiB) không chặn message WebSocket 200 KiB?** HTTP aggregator dùng cho handshake, không xử lý WebSocket frames sau Upgrade.
4. **Một text UTF-8 character bị chia giữa fragments có hợp lệ không?** Có thể hợp lệ nếu toàn message là UTF-8 hợp lệ; không decode fragments độc lập thành String.
5. **Ping có được xen giữa continuation frames không?** Có, nếu control frame hợp lệ; không cộng payload Ping vào data message.
6. **Tại sao một frame Ping 126 bytes vẫn sai dù max frame 64 KiB?** Control frames có giới hạn riêng tối đa 125 bytes theo RFC 6455.
7. **Max message 256 KiB có đủ chống OOM trên 10.000 connections không?** Không. Cần quota concurrent connections/messages, queue bytes, CPU, deadline, rate.
8. **Nếu bật compression, nên giới hạn byte nào?** Cần giới hạn payload ở các ranh giới thích hợp, đặc biệt **số bytes sau giải nén** và tổng message.
9. **Giữ frame.content() rồi dùng ở worker sau callback của SimpleChannelInboundHandler có an toàn không?** Không, trừ khi copy hoặc retain reference với owner release rõ.
10. **Nếu app writeAndFlush(new TextWebSocketFrame(...)), có được release frame thêm không?** Không, outbound pipeline nhận ownership.
11. **Nếu message hoàn tất nhưng quá sâu JSON, có được tiếp tục parse không?** Phải áp dụng schema/depth/time quotas ở tầng nghiệp vụ.
12. **Khi nào nên bỏ WebSocketFrameAggregator?** Khi muốn xử lý streaming fragments mà không gom toàn message; phải tự xử lý state/byte/deadline/UTF-8.
13. **Một message 1 byte mở FIN=false rồi im lặng rất lâu sẽ bị chặn bởi byte quota chứ?** Không. Cần fragment/message deadline.
14. **Code 1009 và 1007 khác nhau thế nào?** 1009 cho message quá lớn; 1007 cho payload không hợp lệ như text UTF-8 lỗi.
15. **Vì sao outbound echo một message 200 KiB có thể gặp vấn đề dù inbound accepted?** Echo bằng một frame 200 KiB có thể vượt frame cap của peer.
16. **EmbeddedChannel aggregator test có chứng minh masking đúng không?** Không. Cần raw WebSocket frame decoder test.
17. **isWritable() có bảo đảm inbound message không làm đầy memory không?** Không. Nó phản ánh outbound pressure theo Channel, không thay byte quotas.
18. **Client gửi nhiều messages 1 KiB có thể làm nghẽn server không?** Có. Rate limit, in-flight cap và bounded worker queues vẫn bắt buộc.

### Checklist trước khi đưa WebSocket server vào production

- [ ] Giới hạn **frame payload** ở WebSocket decoder.
- [ ] Giới hạn **tổng message bytes** sau fragmentation.
- [ ] Hiểu rõ HTTP handshake quota khác với WebSocket data quota.
- [ ] Có UTF-8 validator cho text messages, kể cả fragmented text.
- [ ] Control frames tuân thủ RFC 6455; không cộng vào data message quota.
- [ ] Nếu dùng compression, giới hạn nội dung sau giải nén và CPU.
- [ ] Có deadline cho message fragmentation không hoàn tất.
- [ ] Có quotas per connection, tenant, global concurrent memory.
- [ ] Giới hạn messages/s, bytes/s và in-flight backend tasks.
- [ ] Không decode toàn bộ text/JSON trước khi kiểm tra byte length.
- [ ] Không giữ `ByteBuf` sau auto-release nếu chưa copy/retain.
- [ ] Không double-release các `WebSocketFrame`/`ByteBufHolder`.
- [ ] Không release outbound frames sau khi bàn giao pipeline.
- [ ] Outbound producer có bounded queue và slow-client policy.
- [ ] Close code rõ ràng (1009/1007/1002/1008/1003 theo nguyên nhân).
- [ ] Tránh hai handler cùng phát Close frame cho một lỗi.
- [ ] Test fragmented message dưới/trên/đúng biên.
- [ ] Test raw decoder, masking, control frames, compression và UTF-8.
- [ ] Test client ngắt kết nối giữa fragments, timeout và worker rejection.
- [ ] Kiểm tra Netty version cụ thể, TLS/WSS và proxy limits.

## 27. Kết luận

**Giới hạn frame và giới hạn message trả lời hai câu hỏi khác nhau:** “Một frame có được quá lớn không?” và “Nhiều frames cộng lại có tạo thành một message quá lớn không?”. Trong Netty, cấu hình giới hạn frame ở WebSocket decoder/`WebSocketServerProtocolHandler`, rồi giới hạn tổng message bằng `WebSocketFrameAggregator` hoặc một bộ đếm streaming theo từng Channel.

Giới hạn bytes chỉ là tuyến phòng thủ đầu. Server vẫn phải kiểm soát UTF-8, extensions/compression, số connections, số messages đang xử lý, rate, deadline, outbound backpressure và ByteBuf ownership. Khi kiểm thử, tách **raw frame decoder**, **message aggregator** và **application layer** để biết chính xác lớp nào chịu trách nhiệm từ chối và dọn tài nguyên.

**Ghi nhớ:** **Một message lớn có thể được chia thành nhiều frames nhỏ.** Chỉ giới hạn `maxFramePayloadLength` là chưa đủ; cần tổng-message limit, timeout cho fragmented messages, cleanup reference-counted buffers và kiểm thử các nhánh quá giới hạn để WebSocket server Netty không bị cạn bộ nhớ hoặc nghẽn EventLoop.



