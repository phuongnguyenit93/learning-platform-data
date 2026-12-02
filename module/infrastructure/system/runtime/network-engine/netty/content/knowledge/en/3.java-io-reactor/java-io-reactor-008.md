# Những công việc Netty thực hiện thay cho Java NIO trực tiếp

Khi lập trình server TCP bất đồng bộ bằng Java NIO thuần, bạn phải tự quản lý `Selector`, `SelectionKey`, các `SocketChannel` không chặn, bộ đệm, hàng đợi ghi và trình tự phát sự kiện. **Netty xây dựng sẵn một mô hình Reactor cùng hạ tầng xử lý I/O**, để ứng dụng tập trung vào giao thức, luồng dữ liệu và nghiệp vụ. Nhưng Netty không thể thay ứng dụng quyết định một bản tin kết thúc ở đâu, xử lý lỗi ra sao hoặc có thể nhận bao nhiêu dữ liệu.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, việc phân biệt **Netty lo phần nào** với **lập trình viên vẫn phải chịu trách nhiệm phần nào** là bước quan trọng để xây dựng client/server bất đồng bộ đúng cách, tận dụng `EventLoop`, `Channel`, pipeline handler, codec, `ByteBuf`, backpressure, TLS và kiểm thử `EmbeddedChannel`.

## 1. Ôn lại: những việc cần làm khi dùng Java NIO thuần

Java NIO cho phép làm việc với socket ở chế độ **non-blocking**:

- `ServerSocketChannel` mở cổng lắng nghe và chấp nhận kết nối.
- `SocketChannel` đại diện một kết nối TCP; `read()` và `write()` có thể xử lý **một phần** dữ liệu, hoặc tạm thời không xử lý được byte nào.
- `Selector` theo dõi nhiều channel trên một luồng và trả về các `SelectionKey` có trạng thái sẵn sàng: `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`.
- `ByteBuffer` chứa dữ liệu đọc/ghi. Lập trình viên phải giữ đúng `position`, `limit`, `flip()`, `compact()` và bộ đệm dở dang cho mỗi kết nối.

Một vòng lặp Reactor rút gọn có thể hình dung như sau:

~~~java
// Pseudocode: minh họa trách nhiệm; các hàm handle... do ứng dụng tự viết.
Selector selector = Selector.open();
ServerSocketChannel server = ServerSocketChannel.open();
server.configureBlocking(false);
server.bind(new InetSocketAddress(9000));
server.register(selector, SelectionKey.OP_ACCEPT);

while (running) {
    selector.select(); // Chờ kênh có sự kiện I/O sẵn sàng.

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove(); // Phải loại khỏi tập selectedKeys.

        if (!key.isValid()) {
            continue;
        }
        if (key.isAcceptable()) {
            handleAcceptAndRegister(key, selector);
        } else {
            if (key.isReadable()) {
                handleReadAndDecode(key);
            }
            if (key.isValid() && key.isWritable()) {
                handlePendingWrites(key);
            }
        }
    }
}
~~~

Đoạn trên mới chỉ là **khung điều phối**. Các hàm `handle...` chưa được định nghĩa vì mỗi hàm thực tế có nhiều việc khó cần giải quyết:

1. `accept()` có thể trả `null` trong chế độ không chặn; socket con phải được cấu hình và đăng ký vào `Selector` phù hợp.
2. `read()` trả số byte đã đọc, `0` nếu hiện chưa có dữ liệu, hoặc `-1` khi peer kết thúc chiều gửi; mỗi trường hợp có cách xử lý riêng.
3. TCP là **luồng byte**, vì vậy một lần đọc có thể chứa nửa thông điệp hoặc nhiều thông điệp. Ứng dụng phải tích lũy byte và tách frame trước khi parse.
4. `write()` có thể ghi chưa hết `ByteBuffer`. Phần còn lại phải nằm trong hàng đợi để tiếp tục khi channel có thể ghi.
5. Chỉ nên bật quan tâm `OP_WRITE` lúc **còn dữ liệu chờ ghi**: socket thường ở trạng thái có thể ghi, nên theo dõi `OP_WRITE` liên tục có thể khiến vòng `select` thức dậy và quay CPU vô ích.
6. Khi có lỗi hoặc peer đóng, phải hủy key, đóng socket, giải phóng tài nguyên, đồng thời tránh xử lý tiếp một key không hợp lệ.
7. Có thể phải tự thực hiện TLS bằng `SSLEngine`, quản lý các vòng `wrap/unwrap`, handshake và bộ đệm phù hợp.
8. Khi ứng dụng chạy nhiều thread, cập nhật `interestOps`/đăng ký channel từ thread khác cần được phối hợp với `selector.wakeup()` và cơ chế quản lý tác vụ an toàn.

Đây là công việc mà một ứng dụng mạng lớn dễ phải viết đi viết lại và dễ phát sinh lỗi khó tái hiện. Netty cung cấp các thành phần tiêu chuẩn để xử lý phần lớn **hạ tầng vận chuyển, vòng lặp sự kiện và điều phối handler**.

## 2. Bản đồ tương ứng: Java NIO thuần và Netty

| Công việc | Với Java NIO trực tiếp | Netty cung cấp |
| --- | --- | --- |
| Tạo client/server | Mở `SocketChannel`, `ServerSocketChannel`, cấu hình non-blocking, `bind()/connect()` | `Bootstrap`, `ServerBootstrap` và các tùy chọn channel |
| Chọn transport | Dùng các channel/socket và `Selector` tương ứng | `NioSocketChannel`, `NioServerSocketChannel`; có thể chọn transport khác như epoll/kqueue khi hỗ trợ |
| Theo dõi readiness | Tự tạo `Selector`, đăng ký/hủy `SelectionKey`, điều chỉnh `interestOps` | `EventLoopGroup` và `EventLoop` điều phối đăng ký, đọc, ghi và sự kiện |
| Chấp nhận kết nối | Tự xử lý `OP_ACCEPT` rồi tạo trạng thái cho mỗi socket | `ServerBootstrap` giao kết nối mới vào child `Channel` và khởi tạo pipeline |
| Phân phối sự kiện | Tự kiểm tra `isReadable/isWritable` và gọi phương thức tương ứng | Callback `channelActive`, `channelRead`, `channelInactive`, `channelWritabilityChanged`, v.v. |
| Ghi một phần / hàng đợi outbound | Tự lưu phần `ByteBuffer` chưa ghi, đăng ký `OP_WRITE`, flush khi có thể | `Channel.write()/flush()/writeAndFlush()` cùng outbound buffer và I/O transport |
| Buffer ứng dụng | Tự tổ chức `ByteBuffer`, trạng thái `flip/compact` và vòng đời dữ liệu | `ByteBuf`, `ByteBufAllocator`, buffer heap/direct/composite, tùy chọn pooling |
| Gắn bộ xử lý | Tự xây dispatcher và chuỗi xử lý request | `ChannelPipeline`, `ChannelHandler`, `ChannelHandlerContext` |
| Tách bản tin | Tự tích lũy byte và viết state machine cho framing | Các codec như `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, `ByteToMessageDecoder` |
| Kết quả bất đồng bộ | Tự theo dõi trạng thái kết nối/ghi và thông báo hoàn tất | `ChannelFuture`, `ChannelPromise`, listener |
| Đọc và ghi theo tải | Tự áp dụng chính sách pause/resume và giới hạn bộ đệm | `AUTO_READ`, `Channel.isWritable()`, `WriteBufferWaterMark` và sự kiện liên quan |
| SSL/TLS | Tự phối hợp `SSLEngine` với đọc/ghi non-blocking | `SslHandler` và `SslContext` khi ứng dụng cấu hình TLS |
| Kiểm thử handler | Phải xây bộ giả lập hoặc chạy socket thực | `EmbeddedChannel` để kiểm thử pipeline trong bộ nhớ |

**Giới hạn của bảng:** Netty cung cấp **cơ chế**, không tự chọn **chính sách**. Ví dụ, Netty có `LengthFieldBasedFrameDecoder` nhưng ứng dụng vẫn phải quy định vị trí/độ rộng length field, byte order, giới hạn frame và cách từ chối đầu vào không hợp lệ. Netty có write-buffer watermark nhưng ứng dụng vẫn phải quyết định tạm dừng nguồn dữ liệu nào khi peer nhận quá chậm.

## 3. Reactor do Netty quản lý: EventLoop, Channel và pipeline

Với NIO transport, mỗi `NioEventLoop` dùng một luồng xử lý và một `Selector` để đợi các sự kiện I/O, rồi đưa chúng vào vòng đời `Channel`. Một `EventLoop` thường quản lý **nhiều** connection; còn một `Channel` thường được gắn với **một EventLoop** cho suốt vòng đời hoạt động của nó.

~~~text
                      ServerBootstrap
                            |
                    listening Channel
                    (boss EventLoop)
                            |
                         accept()
                            |
                  đăng ký child Channel
                            |
                   worker EventLoopGroup
                       /           \
                EventLoop 1      EventLoop 2
                  /     \             |
             Channel A Channel B   Channel C
                |        |           |
           pipeline A pipeline B  pipeline C

     Mỗi pipeline: decoder -> business handler -> encoder
~~~

Sơ đồ thể hiện **vai trò**, không hàm ý mọi kết nối phải được phân vào EventLoop khác nhau. Nhiều `Channel` có thể cùng chia sẻ một worker EventLoop; một server thông thường có một boss group để accept và worker group để xử lý các kết nối đã được chấp nhận.

- **`EventLoopGroup`** là tập các event loop, quản lý worker thread và phân công channel.
- **`Channel`** là abstraction cho socket/transport; phía server có **listening channel**, mỗi client tạo một **accepted child channel**.
- **`ChannelPipeline`** chứa các handler theo thứ tự, thực hiện decode, xác thực, logic, encode, logging và các bước khác.
- **`ChannelHandlerContext`** cho phép handler chuyển tiếp inbound, ghi outbound, truy cập `Channel` và điều khiển pipeline.
- **`ChannelFuture`** biểu diễn kết quả một thao tác bất đồng bộ như `connect()`, `bind()`, `writeAndFlush()` hoặc `close()`.

### Luồng inbound và outbound

~~~text
TCP bytes
   |
[Netty transport / EventLoop]
   |
   v
[frame decoder] --> [text decoder] --> [business handler]
                                            |
                                            | ctx.writeAndFlush("ACK...\n")
                                            v
[Netty transport] <-- [text encoder] <------+
   |
TCP bytes outbound
~~~

Pipeline hỗ trợ handler inbound/outbound đi qua theo hướng thích hợp. Cụ thể, khi business handler gọi `ctx.writeAndFlush(...)`, outbound event bắt đầu từ **vị trí handler đó** và đi ngược về các outbound handler đứng **trước nó**. Đó là lý do cần đặt `StringEncoder` phía trước business handler trong ví dụ bên dưới. Nếu gọi `channel.writeAndFlush(...)` thì outbound đi từ đuôi pipeline.

Một event loop xử lý tuần tự callback của các channel mà nó quản lý, giúp giảm việc khóa trạng thái socket giữa nhiều thread. Tuy nhiên, **một handler chặn EventLoop cũng làm chậm các kết nối khác trên cùng event loop**. Việc truy vấn database đồng bộ, sleep hoặc đợi `Future.sync()` phải được chuyển sang cơ chế bất đồng bộ/executor thích hợp.

Netty cũng có các transport khác, chẳng hạn Linux epoll hoặc macOS/BSD kqueue khi có hỗ trợ. Khi đổi transport, những abstraction như `Channel`, `EventLoop` và pipeline vẫn giữ mô hình chính, nhưng không nên cho rằng **mọi transport** bên dưới đều dùng chính `java.nio.channels.Selector`.

## 4. Ví dụ: server TCP theo dòng với Java Netty

Giả sử server nhận từng lệnh văn bản kết thúc bằng `\n` và phản hồi `ACK: <lệnh>\n`. Với NIO thuần, ta phải tự giữ các mảnh bytes, tìm ký tự xuống dòng, gom/ghi phần còn lại và quản lý readiness. Với Netty, chỉ cần chọn các handler đáp ứng giao thức dòng và viết nghiệp vụ.

Ví dụ dùng Netty 4.x, chạy trên main thread và sử dụng NIO transport:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NettyLineServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
        NioEventLoopGroup workerGroup = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline pipeline = ch.pipeline();
                        pipeline.addLast("frame",
                                new LineBasedFrameDecoder(8192));
                        pipeline.addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8));
                        pipeline.addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8));
                        pipeline.addLast("application",
                                new LineReplyHandler());
                    }
                });

            // Chỉ chặn luồng main để chạy vòng đời server.
            ChannelFuture bindFuture = bootstrap.bind(9000).sync();
            Channel serverChannel = bindFuture.channel();
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static final class LineReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            String response = "ACK: " + request + "\n";

            ctx.writeAndFlush(response).addListener(future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Ứng dụng thật nên ghi log có ngữ cảnh và kiểm soát thông tin.
            ctx.close();
        }
    }
}
~~~

Điều gì đã được Netty xử lý trong ví dụ này?

1. `ServerBootstrap` tạo listening channel, accept client, phân công child channel cho worker group và gọi `initChannel()` cho từng kết nối.
2. `NioEventLoopGroup` vận hành cơ chế NIO readiness. Ta không viết `Selector.select()`, không lặp các `SelectionKey` và không tự đăng ký `OP_READ/OP_WRITE`.
3. `LineBasedFrameDecoder` tích lũy byte cho đến khi đủ một dòng. Nếu client gửi `"PI"` rồi `"NG\n"`, handler nghiệp vụ chỉ nhận chuỗi `"PING"` sau khi đủ delimiter. Nếu một lần đọc có `"PING\nPONG\n"`, handler được gọi cho hai thông điệp.
4. `StringDecoder` chuyển một frame UTF-8 thành `String`. `StringEncoder` chuyển response `String` thành `ByteBuf` để Netty gửi ra socket.
5. `ctx.writeAndFlush()` ghi vào pipeline, để Netty quản lý outbound buffer, các lượt write chưa hoàn tất và sự kiện có thể ghi. `ChannelFuture` cho biết thao tác ghi ở Netty thành công/thất bại; nó **không chứng minh client đã xử lý phản hồi**.
6. Khi ứng dụng dừng, `shutdownGracefully()` cho phép Netty kết thúc các event loop; `sync()` được dùng tại **main thread**, không đặt trong handler của EventLoop.

**Tự kiểm tra ví dụ:** Hãy thử gửi hai dòng `HELLO\nWORLD\n` trên một kết nối TCP. Server trả hai dòng riêng biệt nhờ `LineBasedFrameDecoder` và việc thêm `\n` vào response. Một lời gọi `channelRead()` không có nghĩa một dòng đã đủ; decoder chịu trách nhiệm ghép và tách.

**Chú ý:** Ở đây `LineBasedFrameDecoder(8192)` áp giới hạn độ dài frame để không giữ vô hạn dữ liệu nếu peer không gửi xuống dòng; nên xử lý lỗi frame quá dài theo chính sách của giao thức. `StringDecoder` không có nghĩa mọi giao thức đều hợp UTF-8: protocol nhị phân cần codec khác.

## 5. Những việc Netty vẫn yêu cầu ứng dụng tự quyết định

Netty giải quyết phần đáng kể của I/O plumbing, nhưng **không tự hiểu nghiệp vụ và hợp đồng giao thức**:

| Phần việc còn lại | Ví dụ quyết định của ứng dụng |
| --- | --- |
| Quy tắc thông điệp | Mỗi lệnh kết thúc bằng newline, có length-prefix hay có header nhị phân? |
| Kiểm tra payload | Dữ liệu có đúng định dạng, encoding, schema, version, quyền truy cập và giới hạn kích thước? |
| Bảo mật | Có dùng TLS không, chứng chỉ lấy từ đâu, xác thực peer và quyền truy cập thế nào? |
| Chính sách lỗi | Cú pháp sai cần phản hồi lỗi, bỏ request hay đóng connection? |
| Flow control | Khi peer nhận chậm, nên dừng đọc, hoãn producer, drop message hay từ chối request? |
| Hoàn tất nghiệp vụ | Request xử lý thành công theo ngữ nghĩa nghiệp vụ khi nào, có cần ACK ở tầng ứng dụng? |
| Nhiệm vụ nặng | Chuyển xử lý CPU/DB chậm khỏi EventLoop; định nghĩa timeout, cancellation và giới hạn concurrency |
| Vòng đời | Idle timeout, heartbeat, reconnect, graceful shutdown, xử lý peer half-close và cleanup |

### ByteBuf: Netty giúp cấp phát, nhưng ownership vẫn quan trọng

`ByteBuf` thay `ByteBuffer` ở nhiều API Netty để cung cấp reader/writer index riêng, thao tác tiện hơn, hỗ trợ pooling và reference counting cho các dạng buffer phù hợp. Thường không cần thủ công `flip()/compact()` khi handler đọc/ghi `ByteBuf`.

Tuy vậy, **không được coi mọi `ByteBuf` tự giải phóng**:

- `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release message sau khi `channelRead0()` kết thúc.
- Nếu dùng `ChannelInboundHandlerAdapter` nhận `ByteBuf` mà không chuyển tiếp, thường phải tự `ReferenceCountUtil.release(msg)` khi xong.
- Khi cần giữ `ByteBuf` sau callback để xử lý bất đồng bộ, phải quản lý ownership bằng `retain()`/`release()` cân bằng; có thể sao chép dữ liệu khi phù hợp.
- Buffer đã chuyển quyền sở hữu vào `ctx.writeAndFlush(buf)` không được tự `release()` thêm ngay lập tức.

Netty làm **cơ chế quản lý bộ nhớ** tốt hơn, nhưng không thể biết ứng dụng giữ reference vượt vòng đời nào. Rò rỉ `ByteBuf` vẫn có thể làm tăng direct memory và gây sự cố.

### Backpressure: có công cụ, nhưng vẫn cần chính sách

Outbound buffer không thể tăng vô hạn khi client nhận chậm. Netty có `WriteBufferWaterMark` và `Channel.isWritable()` để cho biết khả năng tiếp nhận thêm dữ liệu outbound theo watermark. Handler có thể phản ứng trong `channelWritabilityChanged()`:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canSendMore = ctx.channel().isWritable();

    // Cập nhật trạng thái producer của ứng dụng:
    // canSendMore == false: tạm dừng hoặc giới hạn sinh thêm dữ liệu.
    // canSendMore == true: có thể tiếp tục theo chính sách hàng đợi.
    updateApplicationProducer(canSendMore);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateApplicationProducer` ở đây là hàm minh họa do ứng dụng tự xây dựng. `isWritable()` **không** xác nhận socket luôn ghi ngay được, và watermark **không** tự giới hạn mọi hàng đợi ở tầng ứng dụng. Nếu cần điều khiển inbound, có thể cân nhắc `AUTO_READ` hoặc `ChannelConfig.setAutoRead(false)`, sau đó chủ động `read()` khi sẵn sàng, kèm cơ chế khôi phục đọc an toàn.

### TLS và các protocol khác

Với Java NIO thuần, triển khai TLS không chặn thường phải phối hợp `SSLEngine`, trạng thái handshake và các byte đã mã hóa/giải mã. Netty có `SslContext` và `SslHandler` để tích hợp TLS vào pipeline; tuy nhiên bạn vẫn phải cấu hình chứng chỉ/trust, chính sách xác thực và xử lý lỗi handshake. **Không thêm `SslHandler` thì Netty TCP server thông thường vẫn truyền dữ liệu không mã hóa.**

Với UDP, Netty có `DatagramChannel` và các kiểu message datagram; nhưng ý nghĩa transport vẫn khác TCP (UDP giữ ranh giới datagram, không tự bảo đảm thứ tự hay truyền lại). Netty trừu tượng hóa thao tác I/O, không thay đổi các bảo đảm cơ bản của TCP/UDP.

## 6. Kiểm thử pipeline mà không mở cổng mạng

`EmbeddedChannel` kiểm thử trình tự inbound → decoder → business handler → encoder → outbound trực tiếp trong bộ nhớ. Với handler `LineReplyHandler` của ví dụ trên, có thể kiểm thử một dòng bị chia qua hai lần đưa dữ liệu vào và hai dòng đến cùng lúc:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class NettyLineServerTest {
    @Test
    void ghepMangTinVaTachHaiDong() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyLineServer.LineReplyHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Chưa có newline.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nHELLO\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("ACK: PING\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK: HELLO\n",
                        second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Phần kiểm thử xác minh **framing và thứ tự xử lý pipeline**. Nó không kiểm chứng TCP thật, `Selector`, lỗi mạng, TLS handshake hoặc hiệu năng dưới tải; những thứ đó cần kiểm thử tích hợp bằng client/server thật và công cụ đo phù hợp. Trong ví dụ, test chủ động `release()` các `ByteBuf` lấy từ outbound của `EmbeddedChannel` để tránh leak.

## 7. Khi nào nên dùng Netty, khi nào có thể dùng NIO thuần?

| Tiêu chí | Java NIO thuần | Netty |
| --- | --- | --- |
| Học cơ chế readiness/Reactor | Rất trực quan vì chạm trực tiếp `Selector`, `SelectionKey` | Thấy cơ chế qua `EventLoop` và abstraction |
| Làm demo cực nhỏ chỉ cần đọc/ghi | Có thể đủ nếu chủ động kiểm soát vòng lặp | Có thêm dependency/khái niệm cần học |
| Server nhiều kết nối, nhiều loại codec | Tự xây dispatcher, buffer, framing, quản lý lỗi | Có bootstrap, pipeline, codec và future sẵn |
| Cần TLS, idle timeout, đo đạc, kiểm thử logic I/O | Tự tích hợp và duy trì nhiều thành phần | Có handler/công cụ hỗ trợ, vẫn cần cấu hình đúng |
| Cần hiệu năng ổn định | Tùy rất nhiều vào chất lượng implementation | Có các tối ưu và transport lựa chọn, vẫn phải đo trên workload thực tế |

Chọn Netty **không phải** là bảo đảm ứng dụng sẽ luôn nhanh hơn NIO thuần; kết quả phụ thuộc cách cấu hình, giao thức, cấp phát bộ nhớ, số lượng kết nối và tính chất nghiệp vụ. Giá trị lớn của Netty là giảm khối lượng hạ tầng I/O mà đội ngũ phải tự duy trì, đồng thời cung cấp các điểm mở rộng nhất quán.

### Lỗi thường gặp khi chuyển từ NIO sang Netty

1. **Viết lại `Selector.select()` trong handler.** Netty đã điều phối readiness; handler chỉ cần phản ứng với event và chuyển dữ liệu đúng pipeline.
2. **Nghĩ `channelRead()` = một request TCP.** TCP vẫn là luồng byte. Muốn nhận thông điệp, phải có framing decoder phù hợp.
3. **Gọi `sync()`/`await()` ngay trong EventLoop.** Các lệnh này có thể gây chặn hoặc deadlock; hãy dùng listener hoặc callback bất đồng bộ. `sync()` tại main thread để giữ server chạy là trường hợp khác.
4. **Xử lý nghiệp vụ nặng trong `channelRead()`.** Một EventLoop có thể phục vụ nhiều kết nối, nên hành vi chặn ảnh hưởng đến các connection khác.
5. **Quên giới hạn frame và buffer.** Decoder chỉ hữu ích khi được cấu hình ngưỡng phù hợp; watermark không thay thế quota/timeout nghiệp vụ.
6. **Quên `ByteBuf` reference counting.** Không release khi sở hữu thì leak, release khi Netty đã nhận ownership thì có thể gây lỗi sử dụng buffer đã giải phóng.
7. **Cho rằng Netty tự mã hóa TLS, xác thực hoặc reconnect.** Các tính năng này cần thêm handler, cấu hình và chính sách cụ thể.
8. **Tin rằng write future success là peer đã xử lý.** Cần xây ACK/response ở tầng giao thức nếu phải chứng minh xử lý nghiệp vụ.

## 8. Tình huống ứng dụng và câu hỏi tự kiểm tra

Một hệ thống nhận lệnh thiết bị có 20.000 kết nối TCP, các gói tin nhị phân có header độ dài 4 byte và payload tối đa 256 KiB. Nếu dùng NIO thuần, đội ngũ phải tự xử lý `Selector`, số byte đọc chưa đủ, ghi dở, timeout, đóng kết nối và các hàng đợi. Dùng Netty, đội ngũ có thể chọn `ServerBootstrap` + worker `EventLoopGroup`, thêm `LengthFieldBasedFrameDecoder`, rồi tập trung vào kiểm tra payload, phân quyền thiết bị và phân phối tác vụ. Đồng thời phải định nghĩa timeout, giới hạn số lượng request đang xử lý, cơ chế backpressure và ứng xử khi peer gửi header sai hoặc ngắt giữa frame.

Câu hỏi: *Netty đã có `LengthFieldBasedFrameDecoder`, vậy có cần hiểu TCP stream và cấu trúc frame không?* **Có.** Decoder cần đúng các tham số header/length/giới hạn do **giao thức của bạn** quy định; đưa sai tham số có thể khiến đọc nhầm ranh giới và chờ dữ liệu vô hạn hoặc từ chối frame hợp lệ.

Câu hỏi: *Netty đã có `ChannelFuture`, vậy có cần ACK ứng dụng không?* **Có nếu cần biết nghiệp vụ đã hoàn thành.** Future báo trạng thái thao tác bất đồng bộ trong Netty, còn ACK ứng dụng xác nhận hành vi ở tầng giao thức.

**Ghi nhớ:** Netty đảm nhận bootstrap, mô hình Reactor/EventLoop, Channel lifecycle, điều phối pipeline, outbound buffering, codec có thể cấu hình và các API bất đồng bộ. Ứng dụng vẫn chịu trách nhiệm về framing, bảo mật, giới hạn tài nguyên, ownership `ByteBuf`, chính sách backpressure và nghiệp vụ. Hiểu ranh giới trách nhiệm này giúp dùng Netty để giảm mã I/O phải tự viết, trong khi vẫn giữ được tính đúng đắn và khả năng vận hành của hệ thống.
