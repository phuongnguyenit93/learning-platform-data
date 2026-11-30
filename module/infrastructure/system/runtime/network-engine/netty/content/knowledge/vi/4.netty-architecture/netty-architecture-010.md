# Quan hệ thành phần từ bind đến xử lý thông điệp

## 1. Nhìn Netty như một chuỗi trách nhiệm

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu không chỉ là gọi `bind(9000)` để mở một cổng mạng. Cần hiểu sau thao tác đó thành phần nào nhận kết nối, thành phần nào phát hiện dữ liệu đến, ai giải mã byte, ai thực thi nghiệp vụ và đường đi của phản hồi ra socket.

Với **Netty 4.x** và một TCP server, chuỗi xử lý phổ biến là:

~~~text
Ứng dụng khởi tạo
    |
    v
ServerBootstrap
    |-- cấu hình nhóm nhận kết nối (boss EventLoopGroup)
    |-- cấu hình nhóm I/O kết nối con (worker EventLoopGroup)
    |-- cấu hình NioServerSocketChannel
    |-- gắn ChannelInitializer làm childHandler
    |
    v
bind(host, port) ---> Server Channel được đăng ký và lắng nghe TCP
    |
    v
Boss EventLoop nhận sự kiện ACCEPT
    |
    v
Tạo / nhận SocketChannel cho client
    |
    +--> childOption được áp dụng cho kết nối con
    +--> ChannelInitializer xây pipeline cho kết nối con
    +--> Worker EventLoop đăng ký và phục vụ Channel
                  |
                  v
       ChannelPipeline nhận sự kiện inbound
                  |
       FrameDecoder -> MessageDecoder -> BusinessHandler
                                             |
                                         xử lý request
                                             |
                                        write / flush
                                             |
       TCP socket <-- Encoder <--- outbound event
~~~

Đây là bản đồ khái niệm, không có nghĩa rằng mỗi mũi tên tương ứng với một thread mới. Netty sử dụng các `EventLoop` để điều phối nhiều `Channel`; thường **không có một thread I/O dành riêng cho từng kết nối**.

Cần phân biệt ba tầng trách nhiệm:

- **Vòng đời transport:** khởi tạo, bind/connect, accept, register, đọc/ghi, đóng. Các thành phần chính là `Bootstrap`, `Channel`, `EventLoopGroup` và `EventLoop`.
- **Luồng xử lý thông điệp:** sự kiện qua `ChannelPipeline` và các `ChannelHandler`, có thể phân khung/giải mã/mã hóa bằng codec.
- **Quy tắc ứng dụng:** ý nghĩa request, xác thực, quyền truy cập, response, lỗi, timeout và giới hạn tải do ứng dụng quyết định.

Netty cung cấp kiến trúc tổ chức hai tầng đầu và nhiều codec có sẵn; nó không tự hiểu một giao thức nhị phân riêng hay tự xử lý nghiệp vụ.

## 2. Bản đồ thành phần và quan hệ sở hữu

| Thành phần | Vai trò trong server | Liên hệ với thành phần khác |
| --- | --- | --- |
| `ServerBootstrap` | Cấu hình và khởi chạy TCP server | Nhận `bossGroup`, `workerGroup`, loại server `Channel` và `childHandler` |
| `NioServerSocketChannel` | Channel lắng nghe kết nối TCP trên địa chỉ/cổng đã bind | Được đăng ký với một event loop phía boss |
| `NioSocketChannel` | Channel của **một kết nối TCP client** đã được accept | Được đăng ký với một event loop phía worker, có pipeline riêng |
| `EventLoopGroup` | Tập các event loop làm công việc I/O và task | `ServerBootstrap.group(boss, worker)` phân công công việc |
| `EventLoop` | Điều phối sự kiện và task cho các channel được đăng ký | Một event loop có thể quản lý nhiều channel |
| `ChannelInitializer` | Thiết lập pipeline cho channel mới | Được sử dụng làm `childHandler` để thêm handler vào mỗi kết nối con |
| `ChannelPipeline` | Chuỗi các handler gắn với một channel | Chuyển tiếp inbound/outbound event và xử lý ngoại lệ |
| `ChannelHandlerContext` | Ngữ cảnh của một handler tại một vị trí trong pipeline | Hỗ trợ chuyển sự kiện, ghi, đóng và truy cập executor/channel |
| Frame decoder / codec | Biến byte stream thành frame/message và chiều ngược lại | Nằm trong pipeline, trước hoặc quanh handler nghiệp vụ |
| Handler nghiệp vụ | Xác định phản hồi sau khi nhận message hợp lệ | Nhận message đã decode, phát outbound write và xử lý lỗi |
| `ChannelFuture` | Theo dõi kết quả thao tác bất đồng bộ | Được trả về khi bind, connect, write, close; có thể gắn listener |

Một `Channel` có một `ChannelPipeline` gắn liền với nó. Tuy nhiên, **pipeline của server channel** và **pipeline của từng child channel** là các pipeline khác nhau. Đây là điểm đặc biệt quan trọng khi chọn `handler()` hoặc `childHandler()` trong `ServerBootstrap`.

## 3. Trình tự khởi động: từ ServerBootstrap đến bind

### 3.1. Khởi tạo EventLoopGroup

Cấu hình TCP server dùng Netty NIO thường bắt đầu bằng:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();
~~~

- **Boss group** phụ trách sự kiện chấp nhận kết nối mới từ server channel. Một boss event loop có thể phục vụ một hoặc nhiều server channel.
- **Worker group** phụ trách I/O của các kết nối con đã được chấp nhận. Một worker event loop có thể phục vụ nhiều TCP client.
- Số lượng thread phù hợp phụ thuộc số cổng lắng nghe, kết nối, đặc điểm tải và tác vụ trên event loop. Không thể suy ra “mỗi client có một worker thread”.

Các group thường được tạo trong vòng đời khởi động server và **tái sử dụng**, thay vì tạo mới cho mỗi client hoặc mỗi request.

### 3.2. Cấu hình ServerBootstrap

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Khai báo các handler của MỖI kết nối client.
        }
    });
~~~

Phân biệt các phương thức:

- `channel(NioServerSocketChannel.class)` chọn loại **server channel** dùng để lắng nghe TCP với NIO transport.
- `option(...)` áp dụng option cho **server channel**; ở đây `SO_BACKLOG` liên quan hàng đợi kết nối đang chờ ở tầng hệ điều hành, chịu ảnh hưởng của OS.
- `childOption(...)` áp dụng option cho **accepted child channel**; `SO_KEEPALIVE` liên quan TCP keepalive của socket.
- `handler(...)` cấu hình handler cho **server channel** (ví dụ quan sát sự kiện của socket lắng nghe).
- `childHandler(...)` gắn bộ khởi tạo handler cho **mỗi child channel**. Decoder đọc dữ liệu client và handler nghiệp vụ TCP thường nằm ở đây.

Nếu đặt `StringDecoder` chỉ trong `handler(...)` của `ServerBootstrap` thì decoder đó sẽ không tự động xuất hiện trong pipeline của các kết nối client.

### 3.3. Bind không trực tiếp xử lý message

~~~java
ChannelFuture bindFuture = bootstrap.bind(9000);
bindFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Bind thành công");
    } else {
        future.cause().printStackTrace();
    }
});
~~~

`bind()` khởi tạo thao tác bất đồng bộ và trả về `ChannelFuture`. Với đường đi khởi tạo thông dụng, Netty tạo server channel, đăng ký nó với event loop và thực hiện bind vào địa chỉ/cổng. Khi thao tác thành công, server channel sẵn sàng lắng nghe kết nối; **nó chưa đại diện cho một client đã gửi request**.

Có thể dùng `bootstrap.bind(9000).sync()` ở **thread `main`** để chờ quá trình khởi tạo hoàn tất trước khi phục vụ vận hành. Không gọi `sync()` hoặc `await()` chờ future liên quan đến event loop ngay trong handler đang chạy trên event loop.

Một số nguyên nhân khiến bind thất bại: cổng đang được tiến trình khác sử dụng, địa chỉ bind không tồn tại/không phù hợp, quyền hệ điều hành, cấu hình transport sai. Kiểm tra kết quả qua `ChannelFuture`, không giả định lời gọi `bind()` đã tức thì thành công.

## 4. Một kết nối TCP mới đi qua những thành phần nào?

Sau bind thành công:

1. **Client mở TCP connection** tới địa chỉ IP và cổng server đang lắng nghe.
2. Hệ điều hành và transport của Netty nhận biết kết nối mới có thể được accept.
3. **Boss EventLoop** xử lý sự kiện accept ở server channel; Netty tạo/nhận một child channel, chẳng hạn `NioSocketChannel`.
4. Netty áp dụng cấu hình cho child channel và gắn `ChannelInitializer` được cung cấp qua `childHandler`.
5. **Worker EventLoopGroup** đăng ký child channel vào một worker event loop.
6. `ChannelInitializer` xây pipeline của child channel; các handler từ đây tham gia nhận/ghi dữ liệu và xử lý lifecycle event.
7. Khi channel hoạt động, các callback phù hợp như `channelRegistered()`, `channelActive()` và `channelRead()` được phát theo trạng thái channel.

Thời điểm chính xác của việc gọi `initChannel()` phụ thuộc đường đi đăng ký và cơ chế của `ChannelInitializer`; điều quan trọng ở mức kiến trúc là pipeline của child được chuẩn bị để xử lý các sự kiện của kết nối đó.

### Server channel và child channel không giống nhau

~~~text
Server Channel: 0.0.0.0:9000
    |                   [lắng nghe + accept]
    |
    +--> Child Channel A: client 192.0.2.10:51001
    |        +-- Pipeline A
    |        +-- Worker EventLoop #1
    |
    +--> Child Channel B: client 192.0.2.11:51002
    |        +-- Pipeline B
    |        +-- Worker EventLoop #2
    |
    +--> Child Channel C: client 192.0.2.12:51003
             +-- Pipeline C
             +-- Worker EventLoop #1
~~~

Các địa chỉ trên chỉ minh họa. Child A và C có thể cùng một event loop nhưng **không dùng chung cùng một pipeline**. Thay đổi pipeline của A không mặc nhiên thay đổi pipeline của C.

Handler state cũng cần thiết kế phù hợp: một handler mới được tạo trong `initChannel()` thường phù hợp cho trạng thái của một connection. Chỉ tái sử dụng **cùng instance handler** giữa nhiều pipeline khi handler được thiết kế an toàn để chia sẻ và khai báo `@ChannelHandler.Sharable` khi phù hợp; không tùy tiện chia sẻ handler có state mutable theo client.

## 5. Dữ liệu inbound đi từ socket đến nghiệp vụ

Với TCP, transport cung cấp **luồng byte có thứ tự**, không giữ ranh giới giữa các lần `write()` của ứng dụng phía gửi. Netty nhận byte vào `ByteBuf`; trước khi gọi logic nghiệp vụ, pipeline thường cần xử lý **framing** và **decoding**.

Ví dụ client gửi dòng `PING\n`, nhưng dữ liệu đến hai lần đọc:

~~~text
Lần đọc 1: "PI"
Lần đọc 2: "NG\n"
~~~

Một pipeline phù hợp:

~~~text
             Sự kiện inbound (đi từ HEAD về TAIL)
Socket -> ByteBuf
           |
           v
  LineBasedFrameDecoder
  - chờ cho đến khi gặp '\n'
  - chặn frame quá dài
           |
           v
       StringDecoder
  - ByteBuf -> String UTF-8
           |
           v
      BusinessHandler
  - nhận String "PING"
  - quyết định phản hồi "PONG\n"
~~~

`LineBasedFrameDecoder` là handler inbound xử lý phân khung; `StringDecoder` giải mã nội dung frame thành `String`; handler nghiệp vụ nhận request đã hoàn chỉnh. Khi decoder chưa có đủ một frame, nó giữ/phối hợp phần byte cần thiết cho lần đọc tiếp theo và **chưa phát message hoàn chỉnh** cho handler sau.

Tương tự, với giao thức nhị phân có tiền tố độ dài, có thể dùng `LengthFieldBasedFrameDecoder` với offset, độ dài trường và giới hạn frame đúng định dạng. **Dùng Netty không tự giải quyết framing:** pipeline phải chọn đúng decoder.

### Handler nhận những sự kiện nào?

Một `ChannelInboundHandler` có thể tham gia:

| Sự kiện | Ý nghĩa thực tế |
| --- | --- |
| `channelRegistered` | Channel đã đăng ký với EventLoop |
| `channelActive` | Channel trở nên active; với TCP client đã kết nối, có thể bắt đầu giao tiếp |
| `channelRead` | Dữ liệu/message inbound được phát tới pipeline |
| `channelReadComplete` | Đợt đọc hiện tại đã hoàn tất theo cơ chế Netty |
| `userEventTriggered` | Sự kiện do handler/framework phát ra (ví dụ idle detector) |
| `exceptionCaught` | Ngoại lệ được chuyển qua pipeline |
| `channelInactive` | Channel không còn active |
| `channelUnregistered` | Channel rời EventLoop |

Sự kiện của handler phụ thuộc loại channel và pipeline thực tế. `channelReadComplete()` **không** có nghĩa một yêu cầu ứng dụng hay transaction đã hoàn tất; nó chỉ phản ánh một vòng/đợt đọc I/O theo Netty.

## 6. Dữ liệu outbound đi ngược pipeline như thế nào?

Inbound và outbound có **hướng truyền khác nhau**:

~~~text
Pipeline:
[HEAD] -> [FrameDecoder] -> [StringDecoder] -> [StringEncoder] -> [BusinessHandler] -> [TAIL]
           inbound -->       inbound -->        <-- outbound

Inbound (channelRead): HEAD -> ... -> BusinessHandler -> TAIL
Outbound (ctx.writeAndFlush tại BusinessHandler):
                       BusinessHandler -> StringEncoder -> HEAD -> socket
~~~

Các điểm cần nhớ:

- `ctx.fireChannelRead(msg)` chuyển sự kiện inbound tới handler inbound **tiếp theo** sau context hiện tại.
- `ctx.writeAndFlush(msg)` tìm các outbound handler theo hướng về **đầu pipeline**, bắt đầu từ vị trí của context gọi.
- `channel.writeAndFlush(msg)` bắt đầu từ phía **TAIL** và tìm outbound handler ngược về HEAD.
- `write()` đưa dữ liệu vào luồng ghi Netty; `flush()` yêu cầu đẩy những dữ liệu đã được ghi trước đó. `writeAndFlush()` kết hợp hai thao tác.

Vì vậy **vị trí của encoder và nơi phát lệnh write đều quan trọng**. Trong pipeline mẫu, `StringEncoder` phải xuất hiện ở phía trước `BusinessHandler` nếu business handler gọi `ctx.writeAndFlush("PONG\n")`, để outbound đi qua encoder trước khi tới transport.

Ghi bất đồng bộ trả về `ChannelFuture`. Future hoàn thành thành công không có nghĩa client đã đọc, giải mã hoặc lưu dữ liệu nghiệp vụ. Khi cần xác nhận nghiệp vụ, giao thức phải có phản hồi/acknowledgement ở mức ứng dụng.

## 7. Ví dụ TCP server: đầy đủ từ bind đến phản hồi

Đoạn mã sau sử dụng **API Netty 4.x**, giả sử các module Netty cần thiết đã có trong classpath. Server giao tiếp theo dòng: client gửi `PING\n` thì nhận `PONG\n`; với thông điệp khác, nhận `UNKNOWN\n`.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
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
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new PingHandler());
                    }
                });

            // Chỉ thread main chờ bind/đóng server.
            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println("Listening on port 9000");

            // Đợi đến khi server channel được đóng.
            bound.channel().closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class PingHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            String response = "PING".equals(request)
                ? "PONG\n" : "UNKNOWN\n";

            // Dữ liệu String đi qua StringEncoder theo hướng outbound.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
~~~

Đây là server **minh họa kiến trúc**, chưa bao gồm TLS, xác thực, timeout, rate limit, backpressure ở mức nghiệp vụ hay việc xử lý ngắt kết nối có chủ đích.

### Lần theo một request

Giả sử client gửi `PING\n`:

1. `ServerBootstrap.bind(9000)` đã tạo và bind server channel. Server đang lắng nghe.
2. Client kết nối; boss loop xử lý accept; Netty tạo child `NioSocketChannel` và đăng ký nó với worker loop.
3. `ChannelInitializer.initChannel()` thêm bốn handler vào pipeline của child đó.
4. Transport nhận byte TCP và phát sự kiện inbound chứa `ByteBuf` tới pipeline.
5. `LineBasedFrameDecoder` gom đủ một dòng, giới hạn kích thước frame; `StringDecoder` tạo `String` bằng UTF-8.
6. `PingHandler.channelRead0()` nhận chuỗi `PING`; không cần tự thao tác `Selector` hoặc ghép byte.
7. `ctx.writeAndFlush("PONG\n")` phát thao tác outbound: `StringEncoder` đổi `String` thành `ByteBuf`, transport đưa dữ liệu tới hệ điều hành để gửi.
8. `ChannelFutureListener.CLOSE_ON_FAILURE` đóng channel nếu thao tác ghi thất bại. Khi client/người quản trị đóng kết nối, Netty xử lý các sự kiện inactive/close tương ứng.

**Server channel** tiếp tục lắng nghe các client khác. **Child channel** và pipeline của client này tồn tại độc lập cho đến khi nó bị đóng.

### Vì sao đoạn mã không gọi read() thủ công?

Netty NIO transport và pipeline xử lý các sự kiện đọc tự động khi `autoRead` được bật (thông thường theo cấu hình mặc định). `LineBasedFrameDecoder` chỉ phát message sau khi nhận đủ dữ liệu; handler nghiệp vụ được gọi theo luồng sự kiện. Khi cần backpressure chặt hơn, ứng dụng có thể điều chỉnh `autoRead` và chính sách nhận request, nhưng phải bảo đảm có cơ chế đọc lại khi sẵn sàng.

## 8. Kiểm chứng pipeline mà không cần mở cổng: EmbeddedChannel

`EmbeddedChannel` cho phép đưa dữ liệu vào pipeline trong bộ nhớ và kiểm tra thông điệp outbound mà không cần thực sự bind port hoặc tạo socket. Đây là cách hiệu quả để kiểm tra việc **framing, decoding, handler, encoding và ownership** hoạt động cùng nhau.

Ví dụ sau có thể dùng trong một chương trình Java riêng cùng classpath với server:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class PipelineCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyLineServer.PingHandler()
        );

        try {
            // TCP có thể giao byte thành nhiều mảnh khác nhau.
            ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)
            );

            if (ch.readOutbound() != null) {
                throw new AssertionError("Phản hồi quá sớm");
            }

            ch.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8)
            );

            ByteBuf reply = ch.readOutbound();
            if (reply == null) {
                throw new AssertionError("Thiếu phản hồi");
            }
            try {
                String actual = reply.toString(StandardCharsets.UTF_8);
                if (!"PONG\n".equals(actual)) {
                    throw new AssertionError(actual);
                }
                System.out.println("PASS: " + actual.trim());
            } finally {
                reply.release(); // Test sở hữu outbound ByteBuf đã lấy ra.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Kỳ vọng: sau phần `PI` chưa có phản hồi; sau phần `NG\n`, decoder phát đủ một frame, handler sinh `PONG\n` và encoder chuyển thành `ByteBuf` outbound. Đây là kiểm tra logic pipeline, **không** chứng minh server bind được cổng, TLS handshake hoạt động hoặc p99 latency tốt với hàng nghìn kết nối thật.

Với kiểm thử tích hợp, có thể mở server trên cổng tạm được hệ điều hành cấp, tạo client thật và gửi dữ liệu; cần bảo đảm đóng channel/group sau khi test.

## 9. EventLoop và ChannelPipeline quyết định mô hình luồng

Một `Channel` thường được gắn với một `EventLoop` trong thời gian đăng ký với event loop đó. Với handler bình thường, callback của một channel được thực thi tuần tự trên executor của handler, thường là I/O event loop.

Điều đó giúp handler xử lý state theo connection mà không phải đặt khóa cho mỗi callback. Nhưng **không đồng nghĩa toàn hệ thống là single-threaded**: các channel khác có thể chạy trên các event loop khác nhau, và handler có thể được offload sang executor khác.

### Chặn event loop ảnh hưởng nhiều kết nối

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    Thread.sleep(1000);  // Tránh trên I/O EventLoop!
    ctx.writeAndFlush("DONE\n");
}
~~~

Trong khoảng một giây, event loop đang chạy đoạn này không xử lý kịp các sự kiện khác được giao cho chính nó. Các lời gọi JDBC đồng bộ, HTTP client blocking, `Future.get()`, `join()` hoặc CPU-intensive work cũng có thể gây hiện tượng tương tự.

Có hai hướng thường dùng:

- Chuyển handler có I/O blocking bắt buộc sang `DefaultEventExecutorGroup` hoặc worker executor thích hợp, kèm giới hạn concurrency, hàng đợi và timeout.
- Dùng API I/O bất đồng bộ thật, gắn callback khi hoàn tất và **không gọi `get()`/`join()`** trên event loop.

Ví dụ cấu hình offload trực tiếp trong pipeline:

~~~java
DefaultEventExecutorGroup businessWorkers =
    new DefaultEventExecutorGroup(8);

// Khi init child pipeline:
pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
pipeline.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast(businessWorkers, "business", new BlockingHandler());
~~~

Đây là **đoạn minh họa**: cần khai báo `pipeline`, `BlockingHandler`, import và quản lý `businessWorkers.shutdownGracefully()` khi server kết thúc. Offload giúp tránh giữ I/O loop bởi blocking handler, nhưng không làm biến mất giới hạn công suất của worker và dịch vụ phụ thuộc.

## 10. ByteBuf, quyền sở hữu message và reference counting

Transport TCP của Netty đọc byte vào `ByteBuf`. Một số loại `ByteBuf` sử dụng **reference counting**, do đó kiến trúc pipeline cũng là kiến trúc **chuyển quyền sở hữu dữ liệu**.

| Tình huống | Trách nhiệm |
| --- | --- |
| `SimpleChannelInboundHandler<String>` nhận `String` sau decoder | Không cần thủ công `release()` vì `String` không phải reference-counted |
| `SimpleChannelInboundHandler<ByteBuf>` nhận `ByteBuf` với `autoRelease=true` (mặc định) | Handler không được giữ buffer sau khi callback kết thúc nếu chưa `retain()` hoặc copy |
| `ChannelInboundHandlerAdapter.channelRead()` xử lý xong một `ByteBuf` và **không** chuyển tiếp | Handler phải giải phóng khi còn giữ quyền sở hữu, ví dụ `ReferenceCountUtil.release(msg)` |
| Handler chuyển tiếp inbound bằng `ctx.fireChannelRead(msg)` | Chuyển quyền xử lý xuống handler tiếp theo, không tự release thêm cùng reference |
| Handler giữ dữ liệu cho worker bất đồng bộ | Chuyển sang dữ liệu bất biến hoặc dùng `retain()`/`release()` cân bằng, tránh truy cập đồng thời không an toàn |
| Test lấy `ByteBuf` outbound từ `EmbeddedChannel.readOutbound()` | Test có trách nhiệm giải phóng buffer đã lấy ra |

Trong ví dụ TCP, `LineBasedFrameDecoder` và `StringDecoder` làm việc với `ByteBuf` trước khi handler nghiệp vụ nhận `String`; pipeline/codec quản lý dữ liệu theo hợp đồng của từng handler.

Nếu một handler tự tạo `ByteBuf` rồi gọi `writeAndFlush(buf)`, thông thường nó đã chuyển quyền sở hữu cho phần outbound. Không `release()` cùng buffer ngay sau khi phát ghi trừ khi có cơ chế ownership rõ ràng.

## 11. Quan hệ với backpressure, TLS và transport TCP/UDP

### 11.1. Backpressure nối tầng socket với tầng nghiệp vụ

Netty có `Channel.isWritable()`, `channelWritabilityChanged()` và write-buffer watermarks để báo áp lực **outbound** trên channel. Khi phía nhận chậm, hàng đợi ghi có thể tăng; việc viết thêm vô hạn có nguy cơ tốn bộ nhớ.

Điều này **khác** với hàng đợi request đợi xử lý nghiệp vụ. Nếu decoder phát message nhanh hơn handler/DB xử lý, cần thêm giới hạn số request đang xử lý, timeout, admission control hoặc cơ chế tạm dừng/giảm đọc.

Có thể cân nhắc `channel.config().setAutoRead(false)` và bật lại khi đã kiểm soát được áp lực. Tuy nhiên, tắt `autoRead` không xóa các message đã decode hoặc các công việc đã xếp hàng, nên không thể dùng nó làm cơ chế giới hạn in-flight duy nhất.

### 11.2. TLS xuất hiện ở đâu trong pipeline?

Với TCP server dùng TLS, thường thêm `SslHandler` **trước** frame decoder ở hướng inbound:

~~~text
Socket/TCP ByteBuf
       |
       v
    SslHandler   (TLS handshake + decrypt inbound)
       |
       v
 FrameDecoder -> MessageDecoder -> BusinessHandler

BusinessHandler -> Encoder -> SslHandler (encrypt outbound) -> Socket
~~~

Khi dùng TLS, cần tạo/cấu hình `SslContext`, chứng chỉ, trust policy và theo dõi handshake. Thêm `SslHandler` không tự giải quyết xác thực người dùng hoặc phân quyền nghiệp vụ. Không xử lý byte của HTTP hay giao thức riêng trước khi giải mã TLS nếu kênh đó được cấu hình TLS từ đầu.

### 11.3. UDP có bind nhưng không có bước accept TCP

`Bootstrap` dùng với `NioDatagramChannel` có thể `bind()` địa chỉ/port UDP và nhận message `DatagramPacket`. **Không** có `NioServerSocketChannel` nhận TCP connection, và cũng không có bước accept tạo child channel riêng cho mỗi datagram:

~~~text
Bootstrap + NioDatagramChannel
     |
   bind(UDP port)
     |
 DatagramPacket(sender, recipient, content)
     |
 Datagram handler / application protocol
     |
 outbound DatagramPacket
~~~

Vì UDP giữ ranh giới datagram, quy tắc xử lý message khác TCP byte stream. UDP không tự bảo đảm thứ tự hay truyền lại datagram đã mất. Chọn `NioDatagramChannel` không tự kích hoạt cơ chế TCP hoặc biến datagram thành request/response có độ tin cậy.

## 12. Những nhầm lẫn thường gặp khi đọc kiến trúc Netty

| Nhầm lẫn | Giải thích đúng |
| --- | --- |
| “`bind()` trả về là đã có client” | Bind server channel vào port; client phải kết nối và được accept riêng |
| “ServerBootstrap dùng một Channel cho mọi client” | Server channel để lắng nghe; mỗi TCP connection có child channel của riêng nó |
| “Một Channel có một Java thread riêng” | Nhiều channel có thể dùng chung một EventLoop |
| “`handler()` và `childHandler()` tương đương” | Handler của server channel khác pipeline của các child channel |
| “TCP đã nhận 1 lần `channelRead` tức là có 1 message” | TCP là byte stream; decoder ứng dụng xác định ranh giới message |
| “Handler được gọi theo thứ tự khai báo ở cả hai chiều” | Inbound và outbound chạy theo hướng khác nhau; `ctx.write` xuất phát từ vị trí context |
| “`writeAndFlush()` nghĩa là client đã xử lý thành công” | Future chỉ báo kết quả thao tác ghi theo Netty, không xác nhận nghiệp vụ bên kia |
| “Dùng EventLoop nghĩa là không lo blocking” | Logic chạy trên loop vẫn có thể chặn hoặc chiếm CPU quá lâu |
| “String decoder đủ cho mọi giao thức TCP” | Phải có framing và giới hạn kích thước message phù hợp |
| “`EmbeddedChannel` chứng minh throughput thực tế” | Nó kiểm thử pipeline trong bộ nhớ; cần test socket và tải để đánh giá network behavior |

## 13. Bài tập tự kiểm tra theo dòng xử lý

**Tình huống:** Server TCP đã gọi `bootstrap.bind(9000)` thành công. Ba client A, B, C kết nối. A gửi `PING\n`; B gửi `PI` rồi mới gửi `NG\n`; C gửi một dòng vượt giới hạn frame.

1. **Ai lắng nghe port và ai đại diện kết nối của B?** Server `NioServerSocketChannel` lắng nghe; B có một child `NioSocketChannel` riêng.
2. **Boss group và worker group phân chia nhiệm vụ thế nào?** Boss xử lý accept; worker xử lý I/O và sự kiện của child channel.
3. **B có thể kích hoạt hai lần `channelRead` nhưng chỉ một lần `channelRead0(String)` không?** Có. Frame decoder đợi đến khi dòng hoàn chỉnh mới chuyển message.
4. **C sẽ ra sao khi có frame quá dài?** Tùy cấu hình decoder và pipeline, có thể phát ngoại lệ như `TooLongFrameException`; handler cần chính sách báo lỗi/đóng channel phù hợp. Không được mặc nhiên cho phép giữ frame vô hạn.
5. **Vì sao `PingHandler` cần encoder khi trả chuỗi?** Transport TCP cuối cùng cần byte, còn `StringEncoder` chuyển `String` outbound thành `ByteBuf`; trong pipeline mẫu `ctx.writeAndFlush()` sẽ đi qua encoder.
6. **Nếu B chạy nghiệp vụ JDBC 2 giây trên EventLoop, liệu A có thể chậm?** Có thể, nếu A và B chia sẻ event loop đó; cần offload blocking work hoặc dùng API non-blocking thật.
7. **Sau khi B ngắt kết nối, server có dừng lắng nghe không?** Không. Child channel của B đóng; server channel tiếp tục nhận client khác cho tới khi chính server channel bị đóng.

## 14. Sơ đồ tóm lược toàn bộ hành trình

~~~text
CONFIG / START
ServerBootstrap
    |-- bossGroup  ------> ServerChannel EventLoop
    |-- workerGroup -----> ChildChannel EventLoop(s)
    |-- channel(NioServerSocketChannel)
    |-- childHandler(ChannelInitializer)
    +-- bind(port) -------> server channel lắng nghe

CONNECTION
Client connects
    --> ServerChannel accept
    --> NioSocketChannel được tạo
    --> child pipeline được cài đặt
    --> child Channel được đăng ký trên worker EventLoop

INBOUND
TCP bytes
    --> ByteBuf
    --> FrameDecoder
    --> MessageDecoder
    --> BusinessHandler (message có nghĩa)

OUTBOUND
BusinessHandler
    --> ctx.writeAndFlush(response)
    --> MessageEncoder
    --> transport write / flush
    --> TCP peer

LIFECYCLE / OPERATIONS
ChannelFuture, channelInactive, closeFuture, shutdownGracefully
TLS: SslHandler trước codec ứng dụng
Backpressure: outbound watermarks + giới hạn inbound/in-flight
Tests: EmbeddedChannel cho pipeline; integration/load test cho socket thực
~~~

**Điểm cần nhớ:** `ServerBootstrap` tạo đường vào, `EventLoopGroup` cung cấp nơi chạy sự kiện, `Channel` đại diện cho server socket hoặc một kết nối, `ChannelPipeline` biến chuỗi sự kiện I/O thành các message và xử lý nghiệp vụ, còn `ChannelFuture` theo dõi kết quả thao tác bất đồng bộ. Khi lần theo được đường đi **bind → accept → child channel → pipeline → decoder → handler → encoder → write/flush**, bạn có thể định vị chính xác lỗi cấu hình, lỗi framing, nghẽn event loop, rò rỉ `ByteBuf` và sai vị trí handler.
