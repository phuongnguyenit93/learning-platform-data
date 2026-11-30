# Luồng thao tác outbound từ cuối về đầu Pipeline

> **Chương: Pipeline**  
> Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, bài này giải thích cách Netty chuyển một thao tác outbound qua `ChannelPipeline`, cách lựa chọn điểm bắt đầu với `Channel` hoặc `ChannelHandlerContext`, thứ tự của codec/framing/TLS, và cách quản lý `ChannelFuture`, `ByteBuf`, backpressure và kiểm thử `EmbeddedChannel`. Kiến thức áp dụng khi xây TCP client/server bất đồng bộ, đồng thời làm nền tảng cho những transport khác.

## 1. Định nghĩa: inbound và outbound là hai luồng sự kiện khác nhau

`ChannelPipeline` là danh sách các `ChannelHandler` được gắn theo thứ tự từ **head** đến **tail**. Netty duyệt pipeline theo hai hướng logic:

- **Inbound** là sự kiện từ hệ thống I/O đi vào ứng dụng, chẳng hạn `channelRegistered`, `channelActive`, `channelRead`, `channelInactive`. Khi các handler chuyển tiếp sự kiện bằng `ctx.fireChannelRead(msg)` hoặc phương thức `fire...` tương ứng, luồng đi **head → tail** qua những handler hỗ trợ inbound.
- **Outbound** là thao tác ứng dụng yêu cầu Channel thực hiện, như `write`, `flush`, `connect`, `close` và thậm chí `read` (yêu cầu đọc, không phải dữ liệu đọc). Luồng đi **tail → head** qua những handler hỗ trợ outbound, cuối cùng đến phần triển khai transport.

Đi từ cuối về đầu **không có nghĩa byte TCP được gửi ngược**. Đây là thứ tự các bộ xử lý trong JVM. Byte vẫn đi từ ứng dụng ra socket.

### 1.1. Minh họa pipeline hai chiều

~~~mermaid
flowchart LR
    HEAD["HEAD / transport"] --> TLS["TLS handler"]
    TLS --> FRAME["Frame decoder / prepender"]
    FRAME --> CODEC["String decoder / encoder"]
    CODEC --> APP["Business handler"]
    APP --> TAIL["TAIL"]
~~~

~~~text
Inbound (network → ứng dụng):
HEAD → TLS.decrypt → FrameDecoder → StringDecoder → Business → TAIL

Outbound (ứng dụng → network):
TAIL → Business → StringEncoder → LengthFieldPrepender → TLS.encrypt → HEAD
~~~

Sơ đồ trên biểu diễn đường outbound **nếu khởi phát ở tail**. Khi business handler gọi `ctx.writeAndFlush(...)` thì điểm xuất phát là **phía head của context đó**; kết quả có thể bỏ qua những outbound handler đặt **sau business**.

### 1.2. Không phải handler nào cũng tham gia cả hai hướng

| Loại handler | Inbound | Outbound | Ví dụ |
|---|---|---|---|
| `ChannelInboundHandler` | Có | Không | `channelRead`, `channelActive` |
| `ChannelOutboundHandler` | Không | Có | `write`, `flush` |
| `ChannelDuplexHandler` | Có | Có | Quan sát hai chiều |
| `ChannelInboundHandlerAdapter` | Có | Không | Xử lý business inbound |
| `ChannelOutboundHandlerAdapter` | Không | Có | Audit outbound |
| `MessageToMessageDecoder` | Có | Không | Giải mã message inbound |
| `MessageToMessageEncoder` | Không | Có | `StringEncoder`, `LengthFieldPrepender` |
| `SslHandler` | Có | Có | TLS decrypt/encrypt |

Khi duyệt outbound, Netty **bỏ qua handler không xử lý outbound**. Chẳng hạn một `StringDecoder` đứng giữa hai encoder sẽ không được gọi khi ghi response. Ngược lại, `StringEncoder` không nhận sự kiện `channelRead`.

## 2. Điểm bắt đầu outbound: Channel khác ChannelHandlerContext

Đây là khác biệt quan trọng nhất của bài.

| API | Điểm bắt đầu | Những handler được xem xét |
|---|---|---|
| `channel.write(msg)` | Tail | Toàn bộ outbound chain hướng về head |
| `channel.writeAndFlush(msg)` | Tail | Write rồi flush trên outbound chain đầy đủ |
| `channel.pipeline().writeAndFlush(msg)` | Tail | Tương tự lời gọi qua Channel |
| `ctx.write(msg)` | Trước context hiện tại | Chỉ các outbound handler nằm **về phía head** của context |
| `ctx.writeAndFlush(msg)` | Trước context hiện tại | Write + flush nhưng không đi qua phần pipeline sau context |
| `ctx.flush()` | Trước context hiện tại | Chỉ truyền flush lên phía head |

Với một handler C:

~~~text
HEAD ← [A: outbound audit] ← [B: encoder] ← [C: business]
     ← [D: outbound logger] ← TAIL
~~~

Nếu C gọi:

~~~java
ctx.writeAndFlush(response);
~~~

thì:

~~~text
C.ctx → B → A → HEAD       (D không được gọi)
~~~

Nếu dùng:

~~~java
ctx.channel().writeAndFlush(response);
~~~

thì:

~~~text
TAIL → D → C (nếu C có outbound callback) → B → A → HEAD
~~~

**Vì sao có API context?** Khi một outbound handler đang xử lý `write`, nó cần chuyển tiếp sang outbound handler kế tiếp về phía head. Gọi `ctx.write(msg, promise)` khiến hành trình tiếp tục từ handler trước nó; nếu mỗi handler lại bắt đầu ở tail, cùng handler có thể bị gọi lại không cần thiết hoặc phát sinh vòng lặp.

**Quy tắc thực hành:** encoder, framing và TLS bắt buộc phải chạy với `ctx.writeAndFlush(...)` nên đặt **phía trước business handler**. Khi gọi từ mã nằm ngoài pipeline, `channel.writeAndFlush(...)` thường tiện lợi vì luôn bắt đầu ở tail.

## 3. Outbound không chỉ có write

Những phương thức của `ChannelOutboundHandler` bao gồm:

| Operation | Tác dụng | Điều cần nhớ |
|---|---|---|
| `bind(ctx, local, promise)` | Yêu cầu bind | Khác `channelActive` inbound |
| `connect(ctx, remote, local, promise)` | Yêu cầu kết nối | Kết quả thường bất đồng bộ |
| `disconnect(ctx, promise)` | Yêu cầu disconnect | Semantics phụ thuộc transport |
| `close(ctx, promise)` | Yêu cầu đóng Channel | Không tự thay thế cleanup nghiệp vụ |
| `deregister(ctx, promise)` | Hủy đăng ký khỏi EventLoop | Khác `channelUnregistered` |
| `read(ctx)` | Yêu cầu thực hiện đọc | Outbound *operation*, không phải `channelRead` |
| `write(ctx, msg, promise)` | Đưa message vào đường ghi | Chưa nhất thiết flush |
| `flush(ctx)` | Yêu cầu flush các write trước đó | Không chứng minh peer đã nhận |

`read()` là một **outbound operation** bởi vì ứng dụng yêu cầu transport đọc từ socket. Khi byte đến và được chuyển qua pipeline, `channelRead(...)` mới là **inbound event**. Đừng phân loại chỉ dựa vào chữ “read” hay “write” trong tên.

### 3.1. Handler quan sát write và flush

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

public final class WriteAuditHandler
        extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        // Tính metric đơn giản, không log payload hoặc block EventLoop.
        recordAttempt();
        ctx.write(msg, promise); // Chuyển tiếp hướng về HEAD.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Chuyển tiếp flush.
    }

    private void recordAttempt() {
        // Ứng dụng có thể cập nhật bộ đếm.
    }
}
~~~

Nếu override `write` nhưng không chuyển tiếp message, không giải phóng message bị loại và cũng không hoàn tất promise, write có thể “treo” và gây leak. Một handler chủ động từ chối message phải xử lý cả **quyền sở hữu buffer** và **ChannelPromise**.

## 4. Thứ tự các encoder: thiết kế ngược chiều đăng ký

Giả sử TCP protocol có format:

~~~text
[4 byte độ dài payload, big-endian][payload UTF-8]
~~~

Business handler gửi String `"pong"`. Outbound phải thực hiện:

~~~text
String → ByteBuf chứa UTF-8 → thêm 4 byte length prefix → TCP
~~~

Do đường outbound đi từ tail về head, ta cấu hình:

~~~java
channel.pipeline()
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(
            64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("frameOut",
        new LengthFieldPrepender(4))
    .addLast("textIn",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("textOut",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business",
        new RequestHandler());
~~~

`RequestHandler` là lớp ứng dụng cần tự triển khai. Khi nhận một frame TCP và tạo response String:

**Inbound:**

~~~text
HEAD → frameIn: tách length-prefix thành payload ByteBuf
     → textIn: ByteBuf → String
     → business: xử lý request
~~~

**Outbound từ business context:**

~~~text
business.ctx → textOut: String → ByteBuf
             → frameOut: thêm length-prefix
             → HEAD: gửi ra socket
~~~

Nếu business gọi `ctx.writeAndFlush("pong")`, byte logic gửi ra TCP là:

~~~text
00 00 00 04 70 6F 6E 67
| length=4 | p  o  n  g |
~~~

Lưu ý Netty có thể tạo **hai outbound `ByteBuf`** tách biệt cho header/payload. TCP có thể chia/gộp các lần truyền; không được giả định một write tương ứng một TCP packet.

### 4.1. Thứ tự sai khó phát hiện

Nếu đổi hai encoder:

~~~java
// SAI cho ctx.writeAndFlush(String) từ business:
.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8))
.addLast("frameOut", new LengthFieldPrepender(4))
.addLast("business", new RequestHandler());
~~~

Outbound bắt đầu ở business, gặp `LengthFieldPrepender` trước. Prepender mong `ByteBuf` nên có thể bỏ qua `String`; sau đó `StringEncoder` mới biến String thành ByteBuf, nhưng không còn prepender nào phía head để thêm header. Client nhận payload không có length-prefix; nhiều khi pipeline không ném exception rõ ràng.

**Kết luận:** muốn xử lý outbound theo thứ tự `StringEncoder → LengthFieldPrepender` thì đăng ký `LengthFieldPrepender` **trước** `StringEncoder`.

### 4.2. Khác biệt giữa outbound encoder và inbound decoder

Không đặt `LengthFieldBasedFrameDecoder` vào outbound để tự thêm header: nó là decoder **inbound**. Cặp thường thấy là:

| Inbound | Outbound |
|---|---|
| `LengthFieldBasedFrameDecoder` | `LengthFieldPrepender` |
| `StringDecoder` | `StringEncoder` |
| Decoder protocol object | Encoder protocol object |

Một codec có thể vừa decode vừa encode nếu triển khai hai chiều, nhưng cơ chế traversal vẫn không thay đổi: inbound theo head→tail, outbound theo tail→head.

## 5. Write và flush là hai thao tác riêng

Trong Netty:

~~~java
ctx.write(first);
ctx.write(second);
ctx.flush();
~~~

khác với:

~~~java
ctx.writeAndFlush(first);
ctx.writeAndFlush(second);
~~~

`write(...)` đưa message qua các handler outbound và vào đường đệm ghi; `flush()` yêu cầu đẩy các dữ liệu đang chờ theo transport. `writeAndFlush(...)` tiện lợi khi muốn cả hai.

Một đường đi qua hai outbound handlers có thể minh họa:

~~~text
channel.write(msg):
TAIL → B.write → A.write → HEAD.write

channel.flush():
TAIL → B.flush → A.flush → HEAD.flush
~~~

### 5.1. Vì sao batching có lợi?

Một TCP server trả nhiều message nhỏ có thể:

~~~java
for (String response : responses) {
    ctx.write(response);
}
ctx.flush();
~~~

Nhờ giảm số lượt flush, batching **có thể** giảm overhead, nhưng cũng có nhược điểm: response có thể bị giữ lâu trong bộ đệm nếu thiếu deadline flush và hàng đợi có thể tăng khi client đọc chậm.

Một chính sách thực tế cần quy định **số response/byte tối đa mỗi batch**, deadline flush, quota trên mỗi kết nối và hành vi khi quá tải. Không đặt vô hạn dữ liệu vào `write(...)` chỉ để giảm số lần flush.

### 5.2. Flush không đồng nghĩa remote application đã nhận

~~~text
Application response
    ↓ write
Outbound encoders
    ↓
Channel outbound buffer
    ↓ flush
Kernel send buffer / network
    ↓
Peer socket
    ↓
Peer application
~~~

`ChannelFuture` hoàn tất thành công theo hợp đồng ghi của Netty/transport, **không phải** bằng chứng ứng dụng bên kia đã phân tích hoặc lưu message. Nếu giao thức cần xác nhận xử lý, phải xây dựng message ID, ACK, timeout và retry riêng.

### 5.3. Không dùng sync trên I/O EventLoop

Sai:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String msg)
        throws Exception {
    ctx.writeAndFlush("OK").sync(); // Sai trong callback của EventLoop.
}
~~~

Việc chờ đồng bộ một future phụ thuộc cùng event loop có thể gây deadlock hoặc bị Netty từ chối. Dùng listener:

~~~java
ctx.writeAndFlush("OK")
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Ở thread khởi động như `main`, `bind(...).sync()` có thể hợp lý vì đó không phải I/O callback của cùng loop.

## 6. ChannelFuture và ChannelPromise

Khi gọi `writeAndFlush`, ứng dụng nhận `ChannelFuture` để theo dõi kết quả:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(response);

writeFuture.addListener((ChannelFuture future) -> {
    if (!future.isSuccess()) {
        recordFailure(future.cause());
        future.channel().close();
    }
});
~~~

`recordFailure` là hàm do ứng dụng tự định nghĩa. Không được kết luận thành công chỉ vì `writeAndFlush(...)` không ném exception ngay.

**`ChannelPromise`** là đối tượng mang khả năng hoàn tất kết quả trong chuỗi outbound handler. Chữ ký:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {
    ctx.write(msg, promise); // Forward cùng promise, không đánh dấu success sớm.
}
~~~

Nếu handler chủ động từ chối:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {

    if (reject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IllegalStateException("Rejected"));
        return;
    }

    ctx.write(msg, promise);
}
~~~

`reject(...)` là chính sách ứng dụng; `ReferenceCountUtil.release(...)` đến từ `io.netty.util`. Khi **bỏ** message mà không forward, phải giải phóng tài nguyên thuộc quyền sở hữu và báo kết quả thất bại. Khi **đã forward**, không release vô điều kiện nữa, vì ownership đã được chuyển tiếp.

Không gọi `promise.setSuccess()` ngay sau `ctx.write(...)`: transport có thể chưa hoàn tất write và phải có cơ hội báo lỗi đúng.

## 7. Ví dụ TCP echo server có outbound pipeline đúng thứ tự

Ví dụ Netty 4.1.x dưới đây minh họa đồng thời inbound decode và outbound encode. Server lắng nghe loopback `127.0.0.1:9000`, đọc frame có length-prefix rồi gửi `"echo: " + request` theo cùng định dạng.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class OutboundEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String request) {
                                        // EventLoop: làm việc ngắn, không JDBC blocking.
                                        ctx.writeAndFlush("echo: " + request)
                                           .addListener(
                                               ChannelFutureListener
                                                   .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Production: ghi metric và log có kiểm soát.
                                        ctx.close();
                                    }
                                });
                    }
                });

            Channel listening = server.bind("127.0.0.1", PORT)
                .sync().channel();

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 7.1. Truy vết response

Client gửi `"ping"`:

~~~text
00 00 00 04 70 69 6E 67
|length=4 | p  i  n  g
~~~

Server nhận `String "ping"` rồi tạo `String "echo: ping"`. Payload phản hồi gồm 10 byte ASCII:

~~~text
00 00 00 0A 65 63 68 6F 3A 20 70 69 6E 67
|length=10|  e  c  h  o  :     p  i  n  g
~~~

Đường outbound theo thứ tự:

1. `business.ctx.writeAndFlush("echo: ping")` bắt đầu trước context business.
2. `textOut` chuyển String sang `ByteBuf` UTF-8.
3. `frameOut` thêm 4 byte độ dài.
4. Transport nhận bytes và thực hiện ghi/flush TCP bất đồng bộ.

Không mặc định response nằm trong một TCP packet hoặc một `ByteBuf` duy nhất; hai thành phần header/payload có thể được gửi qua những chunk khác nhau.

### 7.2. Vì sao đặt business sau các outbound handler?

`ctx.writeAndFlush(...)` chỉ tìm outbound handler **phía head của context**. Đặt `textOut` hoặc `frameOut` sau business khiến chúng bị bỏ qua. Với `channel.writeAndFlush(...)` từ mã ngoài pipeline, outbound bắt đầu ở tail và có thể thấy những handler nằm sau business; vì vậy cùng một pipeline có thể cư xử khác nhau theo điểm gọi.

### 7.3. Hạn chế của server minh họa

Ví dụ nhằm dạy thứ tự pipeline, chưa triển khai TLS, authentication, giới hạn tổng số kết nối, quota outbound queue, idle timeout, memory metrics hay graceful drain các child channels. Production cần bổ sung các lớp bảo vệ phù hợp với hệ thống thực tế.

## 8. Thêm TLS mà không đảo sai outbound

`SslHandler` thường được đặt **gần head**, trước decoder và encoder giao thức ứng dụng:

~~~java
child.pipeline()
    .addLast("tls", sslContext.newHandler(child.alloc()))
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("frameOut", new LengthFieldPrepender(4))
    .addLast("textIn", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("textOut", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new MyBusinessHandler());
~~~

`sslContext` và `MyBusinessHandler` do ứng dụng tạo; cần cấu hình chứng thư, trust và TLS policy phù hợp.

Outbound từ business context:

~~~text
business.ctx
 → StringEncoder: response String thành plaintext bytes
 → LengthFieldPrepender: thêm header ứng dụng
 → SslHandler: mã hóa plaintext bytes thành TLS records
 → HEAD: truyền TLS records qua TCP
~~~

Inbound ngược lại:

~~~text
TCP → SslHandler giải mã TLS → FrameDecoder
    → StringDecoder → business
~~~

Đặt `SslHandler` phía sau business có thể khiến `ctx.writeAndFlush(...)` **không đi qua TLS**, dẫn tới sai giao thức hoặc dữ liệu ra mạng không được mã hóa như yêu cầu. Đồng thời `channelActive` của TCP không có nghĩa TLS handshake đã thành công; theo dõi `SslHandler.handshakeFuture()` hoặc sự kiện handshake tương ứng trước khi chấp nhận dữ liệu nhạy cảm.

## 9. ByteBuf ownership khi ghi outbound

Netty có `ByteBuf` và một số vùng nhớ dạng pooled/direct, có thể quản lý bằng **reference counting**. Quy tắc khi gọi write:

1. Ứng dụng tạo `ByteBuf` rồi bàn giao cho `ctx.writeAndFlush(buf)` hoặc `channel.writeAndFlush(buf)` thì Netty đã nhận trách nhiệm xử lý message outbound đó.
2. **Không** gọi `buf.release()` ngay sau khi write trả về future; Netty có thể vẫn cần buffer.
3. Nếu handler **bỏ** message mà không forward thì phải release tài nguyên phù hợp và kết thúc promise.
4. Nếu cần sử dụng buffer sau khi bàn giao, hãy tạo reference riêng bằng `retain()`/`retainedDuplicate()` hoặc tạo bản sao phù hợp, rồi release reference mình sở hữu.

Ví dụ sai:

~~~java
ByteBuf bytes = ctx.alloc().buffer();
bytes.writeBytes(payload);

ctx.writeAndFlush(bytes);
bytes.release(); // Sai: Netty có thể chưa hoàn tất dùng bytes.
~~~

Ví dụ đúng khi không cần giữ buffer:

~~~java
ByteBuf bytes = ctx.alloc().buffer(payload.length);
bytes.writeBytes(payload);

ctx.writeAndFlush(bytes)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Không tự release buffer đã bàn giao.
~~~

Ví dụ giữ một reference riêng:

~~~java
ByteBuf bytes = ctx.alloc().buffer();
bytes.writeBytes(payload);

ByteBuf view = bytes.retainedDuplicate();

ctx.writeAndFlush(bytes).addListener(future -> {
    try {
        // Chỉ đọc view trong thời gian reference còn hợp lệ.
        recordCompletion(future.isSuccess(), view.readableBytes());
    } finally {
        view.release();
    }
});
~~~

`retainedDuplicate()` chia sẻ bộ nhớ nền với buffer ban đầu; **không** phải bản sao độc lập. `recordCompletion(...)` là hàm minh họa của ứng dụng. Nếu muốn dữ liệu bất biến, không phụ thuộc vòng đời vùng nhớ cũ, hãy dùng `copy()` có giới hạn và quản lý reference của bản sao.

### 9.1. Encoder có hợp đồng release riêng

Các lớp như `MessageToMessageEncoder` và `MessageToByteEncoder` quản lý message đầu vào theo hợp đồng của chúng; không tự `release` lần nữa bên trong `encode(...)` nếu lớp cha đã chịu trách nhiệm release. Khi viết custom encoder có `ByteBuf`, slice hoặc outbound list, phải xác nhận rõ reference nào chuyển cho handler tiếp theo và reference nào mình giữ.

Với `SimpleChannelInboundHandler<ByteBuf>`, input message thường được tự release khi callback kết thúc; nếu dùng nó ngoài callback, cần `retain()` hoặc copy đúng lúc. Đây là quy tắc inbound liên quan mật thiết đến việc tạo response outbound từ dữ liệu vừa nhận.

## 10. Backpressure và flush khi client đọc chậm

Khi producer tạo response nhanh hơn client tiêu thụ, dữ liệu có thể tích tụ trong outbound buffer của Channel hoặc trong queue ứng dụng. Netty cung cấp:

- `Channel.isWritable()` để kiểm tra khả năng nhận thêm dữ liệu ghi theo ngưỡng đang cấu hình;
- `channelWritabilityChanged(...)` để phản ứng khi trạng thái writable đổi;
- `ChannelOption.WRITE_BUFFER_WATER_MARK` để điều chỉnh high/low watermarks;
- `setAutoRead(false)`/`setAutoRead(true)` hoặc `read()` cho những protocol cần điều tiết đọc có kiểm soát.

Ví dụ:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Các con số chỉ là **ngưỡng minh họa**: low 32 KiB, high 64 KiB. Chúng không áp dụng lên mọi queue nghiệp vụ hoặc bộ đệm kernel, cũng không giới hạn tổng direct memory của server.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Ứng dụng phải tự có chính sách pause/resume producer.
    updateProducerPermission(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerPermission` là hàm ứng dụng, không phải API Netty. Không tiếp tục tạo response vô hạn khi channel không writable rồi kỳ vọng Netty tự chặn caller. Nếu tạm dừng inbound read, phải biết **khi nào bật lại**; một số protocol có thể bế tắc nếu chặn cả những thông điệp cần thiết để tiếp tục tiến trình.

### 10.1. Ba giới hạn cần đo

| Phạm vi | Điều cần kiểm soát |
|---|---|
| Mỗi Channel | Pending outbound bytes, queue, client đọc chậm |
| Mỗi EventLoop | Thời gian handler, blocking, số tác vụ đang đợi |
| Toàn server | Số kết nối, heap/direct memory, TLS, CPU, downstream |

Native epoll/kqueue không loại bỏ những giới hạn này. Đổi transport không sửa lỗi reference counting hay queue không giới hạn.

## 11. EmbeddedChannel: chứng minh outbound đi từ cuối về đầu

`EmbeddedChannel` chạy handler và đưa outbound messages vào queue kiểm thử mà không mở TCP socket. Đây là cách dễ nhất để thấy thứ tự duyệt handler.

### 11.1. Kiểm thử ba outbound handler

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class OutboundOrderTest {
    private static final class Trace extends ChannelOutboundHandlerAdapter {
        private final String name;
        private final List<String> visits;

        Trace(String name, List<String> visits) {
            this.name = name;
            this.visits = visits;
        }

        @Override
        public void write(
                ChannelHandlerContext ctx,
                Object msg,
                ChannelPromise promise) {
            visits.add(name);
            ctx.write(msg, promise);
        }
    }

    @Test
    void outboundFromTailVisitsCThenBThenA() {
        List<String> visits = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel(
            new Trace("A", visits),
            new Trace("B", visits),
            new Trace("C", visits)
        );

        try {
            assertTrue(channel.writeOutbound(
                Unpooled.wrappedBuffer(new byte[] {1, 2, 3})
            ));

            assertEquals(List.of("C", "B", "A"), visits);

            ByteBuf actual = channel.readOutbound();
            try {
                assertEquals(3, actual.readableBytes());
            } finally {
                actual.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Mặc dù pipeline đăng ký A, B, C, khi gọi `writeOutbound(...)` từ tail, các outbound handler ghi lại thứ tự **C, B, A**. `readOutbound()` bàn giao quyền sở hữu buffer cho test, nên cần `release()` trong `finally`.

### 11.2. Kiểm thử thứ tự StringEncoder và LengthFieldPrepender

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class LengthPrefixOutboundTest {
    @Test
    void stringIsEncodedBeforeLengthIsPrepended() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeOutbound("netty"));

            // Netty 4.1.x có thể xuất prefix và payload
            // thành hai outbound ByteBuf riêng.
            ByteBuf header = channel.readOutbound();
            ByteBuf payload = channel.readOutbound();

            try {
                assertEquals(5, header.readInt());
                assertEquals(
                    "netty",
                    payload.toString(StandardCharsets.UTF_8)
                );
            } finally {
                header.release();
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test xác minh String trở thành payload 5 byte và 4 byte header mang length 5. Không kiểm tra rằng header và payload bắt buộc nằm trong **một ByteBuf** hoặc **một TCP packet**; framing là quy ước **chuỗi byte logic**.

### 11.3. Bài kiểm thử điểm gọi context

Tạo pipeline:

~~~text
HEAD → A(outbound) → B(outbound) → BUSINESS(inbound) → C(outbound) → TAIL
~~~

Nếu BUSINESS gọi `ctx.writeAndFlush(msg)` thì A/B được truy cập, C bị bỏ qua. Nếu gọi `ctx.channel().writeAndFlush(msg)` thì traversal từ tail sẽ gặp C, B, A (và BUSINESS nếu nó cũng hỗ trợ outbound). Hãy mở rộng test ở mục 11.1 bằng một inbound handler tại vị trí BUSINESS để xác minh điều này; chú ý ownership của message khi chuyển từ inbound sang outbound.

## 12. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Lỗi thiết kế có thể có | Cách sửa |
|---|---|---|
| Client nhận payload nhưng thiếu length-prefix | Prepender đứng sai phía so với StringEncoder | Đặt prepender gần head hơn StringEncoder |
| Outbound handler không bao giờ được gọi | Handler nằm sau context tạo write | Kiểm tra `ctx.write` khác `channel.write` |
| Message type không được transport chấp nhận | Không có encoder phù hợp hoặc encoder bị bỏ qua | Truy vết String/POJO → ByteBuf |
| Write future không hoàn tất | Handler chặn `write` nhưng không forward/fail promise | Chuyển tiếp hoặc kết thúc rõ ràng |
| Client không thấy phản hồi ngay | `write` thiếu `flush` | Flush theo batch/deadline |
| ByteBuf bị giải phóng quá sớm | Release buffer sau khi đã bàn giao | Quản lý ownership và retain đúng |
| Direct memory tăng | Leak, pending writes hoặc queue vô hạn | Kiểm tra release, quotas, watermarks |
| TLS không hoạt động đúng | `SslHandler` bị bypass bởi context write | Đặt TLS gần head, kiểm thử handshake |
| Future success nhưng client không xác nhận xử lý | Nhầm write completion với ACK nghiệp vụ | Thêm application-level ACK |
| EventLoop lag | Encoder, logger hoặc handler dùng blocking I/O | Offload, giảm log, đo callback duration |
| EmbeddedChannel pass nhưng socket fail | Chưa test transport/TLS và môi trường thật | Thêm integration test |

Để debug, ưu tiên xác định: **điểm gọi outbound**, thứ tự pipeline, loại handler, message type tại từng encoder, kết quả future và byte thực tế. Không thêm logging đồng bộ mọi payload lên EventLoop để điều tra vì bản thân logging có thể trở thành nguyên nhân chậm.

### 12.1. Thay đổi pipeline lúc runtime

`ChannelPipeline.addFirst/addLast/addBefore/addAfter/remove` có thể thay đổi thứ tự handler. Nhưng nếu chèn encoder phía sau business khi business gọi `ctx.writeAndFlush(...)`, encoder ấy có thể không tham gia đường outbound. Đồng thời, một handler có state không nên được tái sử dụng cho nhiều channel trừ khi thiết kế `@Sharable`/thread-safety rõ ràng. Nên cấu hình đúng từ `ChannelInitializer` và kiểm thử đường outbound trước khi mở traffic thật.

## 13. Bài tập thực hành

### Bài tập 1 — Truy vết hai đường gọi

Pipeline:

~~~text
HEAD → A(outbound) → B(inbound) → C(outbound)
     → D(duplex) → E(inbound business) → TAIL
~~~

Liệt kê outbound handlers được gọi khi (a) `channel.writeAndFlush(msg)` từ bên ngoài pipeline và (b) `ctx.writeAndFlush(msg)` từ E. Giải thích vì sao B bị bỏ qua, và sự khác nhau nếu D nằm sau E.

### Bài tập 2 — Sửa encoder sai thứ tự

Cho:

~~~java
p.addLast(new StringEncoder(StandardCharsets.UTF_8));
p.addLast(new LengthFieldPrepender(4));
p.addLast(new MyBusinessHandler());
~~~

Handler business viết String với `ctx.writeAndFlush`. Dự đoán frame bị thiếu thành phần gì, sửa thứ tự đăng ký rồi viết test `EmbeddedChannel` cho payload `"hello"`.

### Bài tập 3 — So sánh flush

Một gateway gửi 100 phản hồi nhỏ. So sánh `writeAndFlush` 100 lần với `write` 100 lần rồi `flush` một lần. Nêu lợi ích/rủi ro về độ trễ, throughput, số byte pending; đề xuất một chính sách batching có giới hạn số message, bytes và deadline.

### Bài tập 4 — Ownership

Handler tạo `ByteBuf`, gọi `ctx.writeAndFlush(buf)` rồi `buf.release()`. Giải thích vì sao sai và sửa bằng (a) bàn giao ownership, (b) giữ reference riêng bằng `retainedDuplicate()` rồi release đúng lúc. Đề cập cách xử lý khi future thất bại.

### Bài tập 5 — Bảo vệ TLS

Một pipeline đặt `SslHandler` sau business, trong khi business gọi `ctx.writeAndFlush("secret")`. Truy vết event và đề xuất vị trí đúng cho TLS, framing, encoder, decoder. Viết tiêu chí kiểm thử handshake và đường ghi dữ liệu bí mật.

### Bài tập 6 — Socket integration test

Từ `OutboundEchoServer`, viết TCP client gửi length-prefix frame `"a"` và `"b"`, có thể chia header thành nhiều lần gửi. Client phải parse lại length-prefix, không giả định mỗi lần đọc là một message. Chạy với kết nối bình thường, frame quá giới hạn và client đọc chậm; đóng đúng các Channel, EventLoopGroup và buffer sau test.

## 14. Checklist và kết luận

- [ ] Hiểu outbound là các thao tác `write/flush/connect/close/read` và đi từ **tail về head**.
- [ ] Phân biệt điểm bắt đầu `Channel.writeAndFlush` và `ChannelHandlerContext.writeAndFlush`.
- [ ] Đặt encoder cần thiết **trước business** nếu business gọi `ctx.writeAndFlush`.
- [ ] Có thứ tự đúng: ứng dụng → encoder → framing → TLS → transport.
- [ ] Handler outbound forward `write/flush` hoặc có chính sách kết thúc promise/ownership đầy đủ.
- [ ] Hiểu write khác flush và future success khác application ACK.
- [ ] Không đồng bộ chờ future ngay trên I/O EventLoop.
- [ ] Không release `ByteBuf` sau khi đã bàn giao cho Netty; có hợp đồng rõ cho retained buffer.
- [ ] Có backpressure, watermarks, giới hạn queue và chính sách đối với client chậm.
- [ ] Kiểm thử thứ tự handler bằng `EmbeddedChannel` và kiểm thử TCP/TLS thật khi cần.

**Kết luận:** **Outbound đi từ tail về head**, nhưng lời gọi qua **`ChannelHandlerContext` chỉ đi về head bắt đầu trước context hiện tại**. Hai quy tắc này quyết định encoder nào được chạy và thứ tự biến đổi dữ liệu. Kết hợp chúng với `write/flush`, `ChannelFuture`, quyền sở hữu `ByteBuf`, backpressure và TLS sẽ giúp ứng dụng Netty gửi response đúng giao thức, tránh lỗi buffer và giữ `EventLoop` không bị chặn.
