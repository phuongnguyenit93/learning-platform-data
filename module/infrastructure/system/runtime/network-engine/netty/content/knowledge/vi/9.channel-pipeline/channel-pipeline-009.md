# Thêm, thay thế và gỡ handler trong vòng đời kết nối

## 1. Vì sao pipeline cần thay đổi khi kết nối vẫn hoạt động?

Một TCP connection không phải lúc nào cũng được xử lý bởi cùng một tập handler từ lúc accept đến lúc đóng. Kết nối có thể đi qua các giai đoạn:

- **Mới kết nối:** giải mã byte, xác định phiên bản giao thức hoặc yêu cầu bắt tay.
- **Đã xác thực/khởi tạo phiên:** chuyển sang handler xử lý lệnh nghiệp vụ.
- **Đang hoạt động:** bật/tắt instrumentation có kiểm soát, lắp thêm timeout, rate limit hoặc chuyển chế độ codec theo đặc tả giao thức.
- **Đang đóng:** ngừng nhận công việc mới, gửi phản hồi cuối, dọn tài nguyên theo ownership.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, việc thêm, thay thế và gỡ `ChannelHandler` đúng lúc giúp tách trách nhiệm trong `ChannelPipeline`, tổ chức client/server bất đồng bộ, không chặn `EventLoop` và xử lý đúng `ByteBuf`, reference counting, backpressure, TLS hay giao thức TCP/UDP.

**Câu hỏi cốt lõi:** Khi gọi `pipeline.addLast(...)`, `replace(...)` hoặc `remove(...)`, những **sự kiện đang đi qua pipeline** và **dữ liệu mà handler đang giữ** sẽ ra sao?

Cần phân biệt:

1. **Thay cấu trúc pipeline**: thay đổi danh sách các handler tham gia xử lý các sự kiện tiếp theo.
2. **Thay trạng thái nghiệp vụ**: chuyển kết nối từ bắt tay sang đã sẵn sàng; trạng thái này có thể được lưu trong handler hoặc attribute của `Channel`.
3. **Đóng channel**: kết thúc vòng đời kết nối; đây là việc khác với chỉ xóa một handler.

Một lần `remove()` **không phải** lệnh đóng TCP socket, không tự giải quyết timeout, không mặc nhiên giải phóng các `ByteBuf` mà mã ứng dụng đã `retain()` để dùng về sau.

## 2. ChannelPipeline là cấu trúc theo từng Channel

Mỗi Netty `Channel` có một `ChannelPipeline` riêng. Khi server `accept` nhiều TCP client, các child `Channel` có pipeline độc lập, dù có thể cùng chia sẻ một `EventLoop`.

~~~text
TCP server channel (NioServerSocketChannel)
     |
     +-- TCP child A (NioSocketChannel)
     |     Pipeline A:
     |     HEAD -> frame -> decode -> encode -> handshake -> TAIL
     |
     +-- TCP child B (NioSocketChannel)
           Pipeline B:
           HEAD -> frame -> decode -> encode -> handshake -> TAIL
~~~

Khi A bắt tay thành công, ta có thể chỉ thay pipeline A:

~~~text
Child A: HEAD -> idle -> frame -> decode -> encode -> commands -> TAIL
Child B: HEAD -> frame -> decode -> encode -> handshake -> TAIL
~~~

**Không nên tái sử dụng vô điều kiện một instance handler có state mutable cho nhiều kết nối.** Có thể dùng chung handler được thiết kế thread-safe và khai báo `@ChannelHandler.Sharable` khi đúng hợp đồng; các handler tích lũy byte, quản lý session hoặc giữ trạng thái per-connection thường cần **instance riêng**.

### HandlerContext: vị trí cụ thể trong pipeline

Khi một handler được thêm, Netty tạo `ChannelHandlerContext` gắn với vị trí của handler trong pipeline. Context cung cấp:

- `ctx.channel()`: channel sở hữu pipeline.
- `ctx.pipeline()`: pipeline của channel.
- `ctx.executor()`: executor phụ trách callback ở context đó.
- `ctx.fireChannelRead(msg)`: chuyển inbound event tới handler **tiếp theo**.
- `ctx.writeAndFlush(msg)`: phát outbound event theo hướng về phía **HEAD**, bắt đầu từ context này.

Khác biệt giữa `ctx.writeAndFlush(...)` và `channel.writeAndFlush(...)` sẽ quan trọng khi vừa thay hoặc gỡ handler: lệnh trên `Channel` bắt đầu từ phía **TAIL** của pipeline hiện tại, trong khi lệnh trên context phụ thuộc vị trí của context gọi.

## 3. Hướng đi của inbound và outbound quyết định vị trí handler

Giả sử pipeline của một kết nối TCP:

~~~text
               inbound:  HEAD -------------------------> TAIL
[HEAD] -> [frame] -> [decode] -> [encode] -> [commands] -> [TAIL]
                                    |
               outbound: HEAD <-----+-- ctx.writeAndFlush("PONG\n")
~~~

- `frame`: `LineBasedFrameDecoder` nhận `ByteBuf` và chỉ phát frame đầy đủ.
- `decode`: `StringDecoder` chuyển nội dung frame sang `String`.
- `encode`: `StringEncoder` xử lý message **outbound**; với inbound nó không nhận trách nhiệm giải mã.
- `commands`: handler nghiệp vụ nhận `String` đã decode.

Khi `commands` gọi `ctx.writeAndFlush("PONG\n")`, outbound đi ngược về HEAD và gặp `StringEncoder`. Nếu chuyển encoder **sau** context đó mà vẫn dùng `ctx.writeAndFlush`, nó sẽ không được đi qua; Netty có thể báo lỗi vì outbound message `String` không được chuyển thành `ByteBuf`.

Điểm cần nhớ khi sửa pipeline: **sơ đồ là thứ tự các context, không chỉ là danh sách tên handler**. Sau khi thêm/thay/gỡ, hãy lần lại đường đi inbound/outbound cho từng kiểu message.

## 4. Các API thay đổi pipeline và ý nghĩa

| API Netty 4.x | Tác dụng | Ví dụ sử dụng |
| --- | --- | --- |
| `addFirst(name, handler)` | Thêm gần HEAD của pipeline | Handler cần quan sát inbound sớm |
| `addLast(name, handler)` | Thêm gần TAIL | Handler nghiệp vụ mới sau các decoder |
| `addBefore(baseName, name, handler)` | Chèn trước một handler đã có tên | Thêm `IdleStateHandler` trước frame decoder |
| `addAfter(baseName, name, handler)` | Chèn sau một handler đã có tên | Thêm bước kiểm tra sau decoder |
| `replace(oldName, newName, handler)` | Thay một handler tại vị trí của nó | Đổi handler bắt tay sang handler lệnh |
| `remove(name)` | Gỡ handler có tên | Bỏ probe dùng một lần |
| `remove(handler)` | Gỡ đúng instance đó | Handler tự gỡ chính nó |
| `remove(Class<? extends ChannelHandler>)` | Gỡ handler được tìm theo lớp | Dùng khi có lựa chọn rõ; tên thường dễ kiểm soát hơn |
| `context(name)` | Trả context nếu tồn tại, hoặc `null` | Kiểm tra trước khi sửa cấu trúc |
| `get(name)` | Lấy handler theo tên nếu có | Xem handler đang được cài |
| `names()` | Liệt kê tên handler theo thứ tự | Chẩn đoán pipeline |

Ví dụ:

~~~java
ChannelPipeline pipeline = channel.pipeline();

pipeline.addLast("commands", new CommandHandler());
pipeline.addBefore("commands", "audit", new AuditHandler());
pipeline.addAfter("audit", "rateLimit", new RateLimitHandler());

pipeline.replace("commands", "commandsV2", new CommandV2Handler());
pipeline.remove("audit");
~~~

Đây là **mã minh họa**, các handler do ứng dụng định nghĩa. Các tên sử dụng trong một pipeline cần **không trùng**. Thao tác dùng một `baseName` không tồn tại hoặc xóa handler không hiện diện có thể ném ngoại lệ; không nên coi mọi lần gọi `remove("name")` đều an toàn để lặp vô hạn.

### Thêm theo tên hay theo instance?

Tên biểu thị **vai trò** trong pipeline như `"tls"`, `"frame"`, `"auth"`, `"commands"`, `"idle"`. Tên rõ ràng giúp:

- Kiểm tra sự hiện diện bằng `pipeline.context("idle") != null`.
- Thay đúng giai đoạn mà không phụ thuộc instance nội bộ.
- Chèn trước/sau một thành phần ổn định.
- Ghi log trạng thái pipeline mà không phải dựa vào class name có thể xuất hiện nhiều lần.

Khi không truyền tên, Netty có thể tự sinh tên, nhưng trong các thao tác runtime theo trạng thái giao thức, **tên cố định có ý nghĩa** thường đơn giản và dễ kiểm thử hơn.

## 5. handlerAdded() và handlerRemoved() xảy ra lúc nào?

`ChannelHandler` có callback vòng đời:

~~~java
public void handlerAdded(ChannelHandlerContext ctx) throws Exception;
public void handlerRemoved(ChannelHandlerContext ctx) throws Exception;
~~~

- `handlerAdded()` được gọi khi handler được thêm và có thể hoàn thành việc khởi tạo gắn với pipeline.
- `handlerRemoved()` được gọi khi handler được gỡ/thay và cần dọn **tài nguyên do handler sở hữu**.
- `channelActive()`, `channelInactive()`, `channelRegistered()`, `channelUnregistered()` là **sự kiện vòng đời Channel**, không đồng nghĩa callback thêm/gỡ handler.

Ví dụ một handler đo số lần cài/gỡ:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.AtomicLong;

final class AuditHandler extends ChannelInboundHandlerAdapter {
    static final AtomicLong ADDED = new AtomicLong();
    static final AtomicLong REMOVED = new AtomicLong();

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        ADDED.incrementAndGet();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        REMOVED.incrementAndGet();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Không nhận ownership nếu chỉ muốn quan sát rồi chuyển tiếp.
        ctx.fireChannelRead(msg);
    }
}
~~~

Đây là ví dụ đơn giản; nếu handler thật có timer, buffer, file handle hoặc trạng thái theo phiên, `handlerRemoved()` là nơi thích hợp để dọn các tài nguyên **riêng của handler**, với logic idempotent khi cần.

### Không mặc định callback chạy ngay trên thread gọi

Netty điều phối các callback lifecycle theo executor của context và trạng thái đăng ký của channel. Nếu pipeline được thay từ một thread khác trong khi channel đang hoạt động, các tác vụ liên quan có thể được chuyển tới executor phù hợp. Vì vậy, đừng dựa vào suy luận “sau khi gọi `addLast` ở thread bất kỳ, callback `handlerAdded` đã chắc chắn chạy xong và mọi message đều thấy handler mới”.

Khi cần **thứ tự mạnh giữa cập nhật pipeline và xử lý message**, nên điều phối thao tác thay đổi trên executor/event loop tương ứng, đồng thời quản lý trạng thái chuyển giai đoạn. Nếu sử dụng `DefaultEventExecutorGroup` cho handler, cần xem xét cả executor riêng của handler đó, không giả định mọi callback nằm trên một event loop duy nhất.

### HandlerInitializer khác handlerAdded

`ChannelInitializer<SocketChannel>` thường được dùng làm `childHandler` của `ServerBootstrap` để cài pipeline cho từng client. Sau khi khởi tạo, Netty tự bỏ initializer khỏi pipeline.

Không nên nhầm **initializer tự gỡ sau khi cài đặt** với việc một handler nghiệp vụ bị gỡ do kết nối đóng. Nhiệm vụ của initializer là **thiết lập**, không phải xử lý mọi message của kết nối lâu dài.

## 6. Khi nào nên thêm, thay hoặc gỡ trong vòng đời TCP?

Một thiết kế thường gặp là **pipeline theo trạng thái kết nối**:

~~~text
TCP accepted
  |
  v
[frame] -> [decode] -> [encode] -> [handshake]
                                        |
                               nhận HELLO hợp lệ
                                        |
                  +---------------------+--------------------+
                  |                                          |
                  v                                          v
        addBefore("frame","idle")                  addBefore("handshake",
        để theo dõi raw I/O                        "firstCommandProbe")
                  |                                          |
                  +---------------------+--------------------+
                                        |
                                        v
             replace("handshake","commands", CommandHandler)
                                        |
                                        v
[ idle ] -> [ frame ] -> [ decode ] -> [ encode ] -> [ probe ] -> [ commands ]
                                                         |
                                             một command đầu tiên
                                                         |
                                                  forward message
                                                         |
                                                  remove("probe")
                                                         |
                                        v
[ idle ] -> [ frame ] -> [ decode ] -> [ encode ] -> [ commands ]
                                        |
                                   client QUIT
                                        |
                             write BYE, rồi đóng
~~~

Mỗi thao tác có một lý do:

- **Thêm:** thiết lập khả năng mới chỉ khi phiên đã chuyển trạng thái (ví dụ idle detection).
- **Thay:** bỏ trách nhiệm bắt tay và chuyển sang xử lý lệnh, tránh cả hai handler tranh quyền xử lý cùng một message.
- **Gỡ:** bỏ thành phần tạm thời khi đã hoàn thành nhiệm vụ; tránh chạy logic dư thừa trên các message tiếp theo.

**Đừng thay handler để “giấu” lỗi security state.** Việc chuyển từ handshake sang commands chỉ hợp lệ khi đã kiểm tra đầy đủ những điều kiện cần thiết. Ví dụ `HELLO` bên dưới chỉ mô phỏng một bước mở phiên, **không phải xác thực thật**.

## 7. Ví dụ Netty 4.x hoàn chỉnh: HELLO → command → QUIT

Ví dụ TCP server sau đây minh họa cả ba thao tác:

1. Sau khi client gửi dòng `HELLO\n`, `HandshakeHandler` thêm `IdleStateHandler` và `FirstCommandProbe`.
2. Thay chính nó bằng `CommandHandler`; phản hồi `WELCOME\n`.
3. `FirstCommandProbe` chỉ quan sát **command đầu tiên sau HELLO**, chuyển tiếp nó rồi tự gỡ.
4. `CommandHandler` nhận `PING\n` và trả `PONG\n`; nhận `QUIT\n` thì trả `BYE\n` và đóng channel sau thao tác ghi.

Đoạn mã dùng API **Netty 4.x**, cần classpath có các module Netty phù hợp. Ví dụ này cố ý không triển khai đăng nhập thật, TLS hay giới hạn concurrency sản xuất.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class DynamicPipelineServer {
    static final AtomicLong FIRST_COMMAND_COUNT = new AtomicLong();

    // Dùng lại chính phương thức này trong EmbeddedChannel test.
    public static void installPipeline(ChannelPipeline pipeline) {
        pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
        pipeline.addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("handshake", new HandshakeHandler());
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // Mỗi TCP connection có pipeline và handler riêng.
                        installPipeline(ch.pipeline());
                    }
                });

            ChannelFuture bind = bootstrap.bind(9000).sync();
            System.out.println("Listening: " + bind.channel().localAddress());

            // Chờ ở thread main, KHÔNG chờ trong EventLoop.
            bind.channel().closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class HandshakeHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {

            if (!"HELLO".equals(message)) {
                ctx.channel().writeAndFlush("ERR_EXPECT_HELLO\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            ChannelPipeline pipeline = ctx.pipeline();

            // Idle handler quan sát raw inbound read trước frame decoder.
            pipeline.addBefore(
                "frame", "idle", new IdleStateHandler(60, 0, 0));

            // Probe chỉ tồn tại tới khi command đầu tiên được chuyển tiếp.
            pipeline.addBefore(
                "handshake", "firstCommandProbe",
                new FirstCommandProbe());

            // Chuyển trách nhiệm: từ handshake sang command protocol.
            pipeline.replace(this, "commands", new CommandHandler());

            // Viết từ Channel (TAIL) để chắc chắn qua StringEncoder.
            // HELLO đã được tiêu thụ, không phát lại nó như một command.
            ctx.channel().writeAndFlush("WELCOME\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    private static final class FirstCommandProbe
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            FIRST_COMMAND_COUNT.incrementAndGet();

            // Trước tiên chuyển ownership/sự kiện inbound đi tiếp.
            ctx.fireChannelRead(msg);

            // Sau đó xóa mình; không được xử lý những command sau nữa.
            ctx.pipeline().remove(this);
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            if ("PING".equals(message)) {
                ctx.writeAndFlush("PONG\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else if ("QUIT".equals(message)) {
                ctx.writeAndFlush("BYE\n")
                    .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush("UNKNOWN\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event)
                throws Exception {
            if (event instanceof IdleStateEvent &&
                ((IdleStateEvent) event).state() == IdleState.READER_IDLE) {
                ctx.close(); // Chính sách demo: 60 giây không có read.
                return;
            }
            super.userEventTriggered(ctx, event);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
~~~

### Lần theo các message cụ thể

~~~text
Client gửi "HELLO\n"
   |
   v
LineBasedFrameDecoder -> StringDecoder -> HandshakeHandler
   |
   +-- thêm IdleStateHandler
   +-- thêm FirstCommandProbe
   +-- thay HandshakeHandler bằng CommandHandler
   +-- gửi "WELCOME\n"

Client gửi "PING\n"
   |
   v
IdleStateHandler -> FrameDecoder -> StringDecoder
   |
   v
FirstCommandProbe: đếm + forward
   |
   v
CommandHandler: gửi "PONG\n"
   |
   v
FirstCommandProbe tự remove

Client gửi "PING\n" lần nữa
   |
   v
IdleStateHandler -> FrameDecoder -> StringDecoder -> CommandHandler
   |
   v
Gửi "PONG\n" (không còn đi qua probe)

Client gửi "QUIT\n"
   |
   v
CommandHandler: gửi "BYE\n", gắn CLOSE listener
   |
   v
Channel đóng, closeFuture hoàn tất
~~~

### Những điểm đáng chú ý

- `LineBasedFrameDecoder` giải quyết chuyện TCP chia/gộp byte: một lần `channelRead` không đồng nghĩa một message.
- `HandshakeHandler` là `SimpleChannelInboundHandler<String>` nên tiêu thụ `HELLO` ở thời điểm hiện tại; vì đó là `String`, không có nghĩa vụ release một `ByteBuf` ứng dụng.
- `FirstCommandProbe` dùng `ChannelInboundHandlerAdapter` và **chuyển tiếp message trước khi tự gỡ**; nó không nuốt message của handler tiếp theo.
- `StringEncoder` đứng trước handler nghiệp vụ. Trong nhánh handshake, dùng `ctx.channel().writeAndFlush(...)` từ **TAIL** là cách rõ ràng khi handler đang bị thay; không phụ thuộc một context vừa được gỡ.
- Trong ví dụ, thay đổi pipeline xảy ra từ callback của một channel ở I/O event loop; một channel khác vẫn có pipeline và trạng thái độc lập.
- `IdleStateHandler` được thêm **trước frame decoder** để thấy hoạt động inbound ở tầng read, kể cả khi chưa có đủ một dòng. Đặt sau frame decoder có thể tạo semantics idle khác.
- Việc gắn listener `CLOSE` vào phản hồi cuối là quyết định của giao thức demo, không phải hành vi mặc định của `replace()` hoặc `remove()`.

## 8. Thay pipeline trong lúc dữ liệu vẫn đang đến

Sự kiện nhận byte, giải mã và truyền tới handler là **một chuỗi công việc**. Khi thay cấu trúc giữa chuỗi, cần quyết định:

1. **Message hiện tại thuộc giai đoạn cũ hay mới?** Ví dụ `HELLO` được xử lý trọn vẹn bởi handshake, không gửi lại cho command handler.
2. **Message tiếp theo được chuyển cho ai?** Sau `replace()`, các message tiếp theo đi theo pipeline mới.
3. **Có byte/frame đã được tích lũy trong decoder không?** Nếu đổi cả framing, phải xử lý các byte còn trong cumulation.
4. **Có callback bất đồng bộ đang xử lý trạng thái cũ không?** Phải có cơ chế xác nhận transition hoặc hủy task.
5. **Ai sở hữu ByteBuf ở thời điểm thay?** Không để buffer bị release sớm hoặc leak.

### Khi một lần đọc chứa hai lệnh

Giả sử socket nhận cùng lúc chuỗi `HELLO\nPING\n`. Frame decoder có thể tách thành hai message và phát lần lượt qua pipeline. Handler đầu tiên xử lý `HELLO` rồi thay pipeline; message thứ hai có thể được gửi tới handler mới.

Điều đó hoạt động khi **ranh giới protocol rõ ràng** và logic transition được tổ chức đồng bộ trong cùng luồng xử lý. Không viết test khẳng định hai `write()` ở client luôn tương ứng hai lần `channelRead()` ở server: TCP là byte stream.

### Không tùy ý “phát lại message” sau khi replace

Đoạn code dễ gây nhầm:

~~~java
pipeline.replace("handshake", "commands", new CommandHandler());
ctx.fireChannelRead(message); // Có thật sự muốn gửi lại message?
~~~

Nếu `message` là `HELLO`, phát lại nó như một command có thể tạo lỗi giao thức. Nếu message là `ByteBuf` đã bị auto-release hoặc decoder có ownership đặc biệt, phát lại có thể gây lỗi bộ nhớ.

Nếu một protocol **thực sự yêu cầu chuyển tiếp message hiện tại sang giai đoạn mới**, cần thiết kế một API rõ về ownership và điểm chuyển:

- Giữ nguyên handler điều phối, chuyển message dưới dạng value/DTO có ownership rõ ràng tới logic giai đoạn mới; hoặc
- Xếp lịch chuyển trạng thái rồi phát event từ vị trí chính xác, chỉ khi message còn hợp lệ và không bị handler trước tiêu thụ; hoặc
- Chuẩn hóa event như `SessionReady`, `AuthenticatedUser` thay vì gửi lại raw `ByteBuf`.

Không dùng `pipeline.fireChannelRead(msg)` một cách tùy tiện để “chạy lại từ HEAD”: điều này có thể khiến msg đã decode đi qua các handler không mong đợi, tạo event trùng hoặc vòng lặp logic.

## 9. Gỡ decoder đang giữ byte: thận trọng với ByteToMessageDecoder

`ByteToMessageDecoder` và những lớp con như `LineBasedFrameDecoder` có thể **tích lũy byte** giữa nhiều lần đọc. Ví dụ giao thức theo dòng nhận:

~~~text
read #1: "LOGIN ali"
read #2: "ce\n"
~~~

Nếu thay decoder sau `read #1`, chưa có frame hoàn chỉnh. Không thể coi việc `remove("frame")` là động tác vô hại rồi giả định phần byte `"LOGIN ali"` sẽ tự được giải thích theo định dạng mới.

Trong Netty 4.x, việc gỡ `ByteToMessageDecoder` có thể kích hoạt cơ chế chuyển các byte còn lại cho pipeline phía sau khi `handlerRemoved` được xử lý. Tuy nhiên, **handler phía sau có hiểu những byte thô đó hay không** phụ thuộc hoàn toàn vào cấu hình. Nếu downstream đang chờ `String` hoặc một loại message khác, việc chuyển byte còn dư có thể gây lỗi hoặc mất nghĩa.

Các nguyên tắc an toàn khi đổi codec/framing:

- **Chỉ đổi ở ranh giới thông điệp hợp lệ** (không để lại frame đang dở nếu giao thức không quy định cách chuyển phần còn lại).
- Kiểm tra decoder cũ còn dữ liệu chờ hay không theo khả năng/thiết kế của decoder.
- Khi protocol đổi framing, chuẩn bị decoder mới trước khi nhận frame ở định dạng mới và kiểm soát chính xác byte đầu tiên thuộc định dạng mới.
- Giới hạn kích thước frame để chống payload lớn làm tăng allocation và event-loop lag.
- Có test dữ liệu bị chia byte, nhiều frame gộp, message vượt giới hạn và chuyển phase ở các điểm biên.

Đây là một trong các lý do **thay handler nghiệp vụ thường đơn giản hơn thay decoder đang có state**.

## 10. Thêm/gỡ TLS handler: chỉ ở ranh giới giao thức an toàn

Với Netty, TLS thường được triển khai bằng `SslHandler` trong pipeline. Nếu TCP session dùng TLS **ngay từ đầu**, thông thường pipeline dạng:

~~~text
[HEAD] -> [SslHandler] -> [FrameDecoder]
                   -> [MessageDecoder] -> [BusinessHandler] -> [TAIL]
~~~

Ở hướng inbound, `SslHandler` giải mã dữ liệu TLS trước khi frame decoder đọc plaintext. Ở hướng outbound, dữ liệu đã encode đi qua `SslHandler` để mã hóa.

Một số giao thức có cơ chế **nâng cấp từ plaintext lên TLS** theo một lệnh rõ ràng (ví dụ mô hình STARTTLS). Khi đó ứng dụng có thể cần **thêm `SslHandler` vào pipeline khi kết nối đang mở**, nhưng đây không phải thao tác gắn thêm tùy ý:

1. Xác nhận đúng lệnh yêu cầu nâng cấp theo giao thức và gửi phản hồi plaintext phù hợp nếu protocol đòi hỏi.
2. Đảm bảo không đưa byte TLS vào plaintext decoder hoặc để byte plaintext còn dở trong decoder khi chuyển giai đoạn.
3. Cài `SslHandler` đúng vị trí **trước các decoder plaintext** khi nhận dữ liệu.
4. Theo dõi `SslHandler.handshakeFuture()` và chỉ cho phép dữ liệu nghiệp vụ được xử lý theo trạng thái xác thực/bảo mật khi handshake hợp lệ.
5. Có timeout, xử lý handshake thất bại và cleanup đúng; chống trường hợp client gửi xen kẽ plaintext/chuỗi TLS không hợp lệ.

**Không gỡ `SslHandler` giữa chừng để “bật lại plaintext” trên một connection TLS thông thường.** Việc kết thúc TLS, close_notify và vòng đời TCP phải tuân thủ giao thức/bảo mật được thiết kế. Nếu không có yêu cầu nâng cấp chuẩn, cách an toàn hơn là **khởi tạo TLS ngay từ đầu**.

## 11. Thao tác thay đổi từ thread khác và race condition

Trên một child channel thông thường, các callback inbound chạy theo executor của context, thường là I/O `EventLoop`. Khi mọi quyết định chuyển phase nằm trên cùng event loop, thứ tự có thể dễ suy luận hơn.

Nhưng thread quản trị, worker pool hoặc callback từ HTTP/DB client có thể muốn bật/tắt một handler trên kết nối. Cần phân biệt **API pipeline có hỗ trợ thay đổi từ nhiều thread** với **thứ tự cập nhật trạng thái nghiệp vụ phải do ứng dụng đảm bảo**.

Ví dụ muốn thêm một audit handler cho channel đang active:

~~~java
// Đây là code ở một thread quản trị, channel do ứng dụng quản lý.
// Đưa thay đổi về EventLoop của chính channel để dễ tuần tự hóa.
channel.eventLoop().execute(() -> {
    if (!channel.isActive()) {
        return;
    }

    ChannelPipeline p = channel.pipeline();
    if (p.context("commands") != null &&
        p.context("audit") == null) {
        p.addBefore("commands", "audit", new AuditHandler());
    }
});
~~~

Đoạn này giả định `AuditHandler` đã có và `channel` còn đăng ký với event loop khi task được giao. Ở lúc shutdown, executor có thể từ chối task; ứng dụng phải xử lý tình huống đó phù hợp. Không đặt công việc blocking vào lambda chỉ vì nó chạy trên event loop.

### Vì sao không chỉ gọi remove() tùy lúc?

Nếu hai task cùng cố gỡ `"audit"`, task thứ nhất thành công có thể làm task thứ hai gặp ngoại lệ do handler không còn tồn tại. Một pattern tốt là:

~~~java
channel.eventLoop().execute(() -> {
    ChannelPipeline p = channel.pipeline();
    if (p.context("audit") != null) {
        p.remove("audit");
    }
});
~~~

Kiểm tra rồi thao tác trong cùng event loop sẽ dễ kiểm soát khi **mọi thay đổi liên quan được tuần tự hóa ở đó**. Nếu các executor khác vẫn sửa pipeline hoặc trạng thái đồng thời, cần thêm cơ chế phối hợp, không mặc nhiên coi check-then-act là atomic toàn hệ thống.

### Khi handler chạy trên EventExecutorGroup khác

Netty cho phép:

~~~java
pipeline.addLast(
    businessExecutors, "business", new BlockingBusinessHandler());
~~~

Các callback của handler nghiệp vụ có thể chạy trên executor riêng thay vì I/O event loop. Nếu chính handler này quyết định tháo/cài các handler khác, cần xác định rõ **executor sở hữu state transition**, thứ tự sự kiện còn đang xử lý và quyền truy cập state dùng chung. Không giả định tất cả các handler trong pipeline đều chạy cùng một thread chỉ vì chúng thuộc cùng `Channel`.

Mục tiêu vẫn là giữ việc I/O trên event loop **không bị chặn**; offload blocking JDBC/HTTP hoặc CPU-heavy logic sang executor phù hợp có giới hạn, không tạo queue vô hạn.

## 12. Ownership của message khi gỡ handler

Mỗi handler inbound phải quyết định đối với một message:

- **Tiêu thụ:** xử lý, không forward và giải phóng nếu mình sở hữu một đối tượng reference-counted.
- **Chuyển tiếp:** gọi `ctx.fireChannelRead(msg)` **đúng một lần** và trao trách nhiệm cho handler phía sau.
- **Giữ để xử lý bất đồng bộ:** sao chép sang immutable object hoặc `retain()` trước khi callback kết thúc, sau đó `release()` tương ứng.

Ví dụ handler quan sát rồi tự gỡ:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    inspectWithoutRetaining(msg);
    ctx.fireChannelRead(msg);
    ctx.pipeline().remove(this);
}
~~~

`inspectWithoutRetaining()` là hàm minh họa chỉ đọc message khi callback còn sở hữu quyền truy cập. Nó không giữ `msg` trong map hay worker. Trong trường hợp handler cần xử lý riêng `ByteBuf` sau callback, phải có ownership rõ ràng.

Với `SimpleChannelInboundHandler<ByteBuf>`, `autoRelease=true` mặc định giải phóng inbound message phù hợp sau khi `channelRead0()` kết thúc. Nếu forward chính `ByteBuf` đó, cần `retain()` phù hợp hoặc tắt auto-release và tự quản lý; nếu không downstream có thể nhận buffer đã bị giải phóng.

### handlerRemoved() không tự giải phóng mọi buffer

Nếu handler đã đưa một `ByteBuf` sang worker bằng `retainedDuplicate()`, việc handler bị gỡ **không** tự giảm refcount của buffer worker đang sở hữu. Worker phải release buffer của mình trong `finally`. Handler cũng phải dọn những buffer riêng nó đang giữ trong `handlerRemoved()` hoặc khi hủy trạng thái.

Để tránh double-release, xác định **một bên** chịu trách nhiệm cho mỗi reference: pipeline, handler giữ state, worker task hay caller nhận outbound buffer.

## 13. handlerRemoved, channelInactive và closeFuture khác nhau

Đây là ba thời điểm với mục đích khác nhau:

| Tín hiệu | Khi nào liên quan | Ví dụ hành động |
| --- | --- | --- |
| `handlerRemoved(ctx)` | Handler rời pipeline do `remove()`, `replace()` hoặc teardown phù hợp | Dừng task/timer/metric riêng của **handler** |
| `channelInactive(ctx)` | Channel chuyển khỏi trạng thái active; sự kiện trong pipeline | Cleanup session gắn với kết nối, xử lý outstanding request |
| `channel.closeFuture()` | Channel báo hoàn tất đóng | Supervisor cập nhật active connection registry, biết kết nối đã kết thúc |

Nếu thay handler `"handshake"` bằng `"commands"` ngay trên kết nối đang active, **channel không vì thế bị đóng**; `closeFuture()` vẫn chưa hoàn tất. `handlerRemoved()` của handshake được gọi vì thay đổi cấu trúc, không có nghĩa client disconnect.

Không nên giảm active-connection gauge mỗi khi một handler bị gỡ; một connection có thể đổi handler nhiều lần. Tương tự, nếu dọn cùng một session trong cả `handlerRemoved()` và `channelInactive()`, cần cơ chế idempotent hoặc phân quyền sở hữu rõ ràng để tránh dọn hai lần.

## 14. Kiểm thử động pipeline bằng EmbeddedChannel

`EmbeddedChannel` giúp thử pipeline trong bộ nhớ mà không cần bind cổng hay tạo TCP socket. Nó phù hợp để kiểm tra:

- Handler nào được thêm/thay/gỡ tại từng giai đoạn.
- Dữ liệu bị chia mảnh vẫn đi qua frame decoder đúng.
- Thứ tự phản hồi trong quá trình handshake và sau khi nâng cấp phiên.
- Handler tạm thời chỉ nhận đúng số message dự kiến.
- `ByteBuf` outbound và các reference-counted message được release đúng khi test sở hữu chúng.

Ví dụ sau dùng phương thức `DynamicPipelineServer.installPipeline(...)` từ phần trước:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;

public final class DynamicPipelineCheck {

    private static void expectText(
            EmbeddedChannel channel, String expected) {
        ByteBuf buf = channel.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing: " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected=" + expected + ", actual=" + actual);
            }
        } finally {
            buf.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel();
        DynamicPipelineServer.installPipeline(ch.pipeline());

        try {
            // Dữ liệu TCP có thể bị chia giữa nhiều lần nhận.
            ch.writeInbound(Unpooled.copiedBuffer(
                "HE", StandardCharsets.UTF_8));

            if (ch.readOutbound() != null) {
                throw new AssertionError("Responded before full HELLO");
            }

            // HELLO hoàn tất, sau đó PING trong cùng một batch bytes.
            ch.writeInbound(Unpooled.copiedBuffer(
                "LLO\nPING\n", StandardCharsets.UTF_8));

            expectText(ch, "WELCOME\n");
            expectText(ch, "PONG\n");

            if (ch.pipeline().context("handshake") != null ||
                ch.pipeline().context("commands") == null ||
                ch.pipeline().context("firstCommandProbe") != null ||
                ch.pipeline().context("idle") == null) {
                throw new AssertionError("Unexpected pipeline state");
            }

            // Sau khi probe gỡ, command tiếp tục hoạt động.
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));
            expectText(ch, "PONG\n");

            // QUIT sinh response cuối và yêu cầu đóng.
            ch.writeInbound(Unpooled.copiedBuffer(
                "QUIT\n", StandardCharsets.UTF_8));
            expectText(ch, "BYE\n");
            ch.runPendingTasks();

            if (!ch.closeFuture().isDone()) {
                throw new AssertionError("Channel should be closed");
            }

            System.out.println("PASS: dynamic handler lifecycle");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test không phụ thuộc vào số lần `channelRead()` do TCP thật phát ra; nó chủ động chia/gộp input để kiểm tra logic framing. Tuy nhiên, **`EmbeddedChannel` không kiểm chứng** TLS handshake với peer, kernel TCP, event-loop lag dưới tải hay vấn đề concurrent mutation thực tế. Những phần đó cần integration/load test với socket thật và executor thực.

### Test matrix nên có

| Ca kiểm thử | Bất biến cần xác nhận |
| --- | --- |
| Client gửi `PING` trước `HELLO` | Trạng thái handshake từ chối và đóng theo protocol |
| Client gửi `HELLO` hợp lệ | Thay handler một lần; phản hồi `WELCOME` |
| `HELLO\nPING\n` trong một lần inbound | `HELLO` được handshake tiêu thụ; `PING` sang handler mới |
| `HE` rồi `LLO\n` | Không sinh phản hồi sớm trước frame hoàn chỉnh |
| Hai client nối cùng server | Chỉ channel đã handshake mới đổi pipeline |
| Probe được thêm trước command | Chỉ nhận/forward command đầu tiên rồi gỡ chính nó |
| `replace()` với handler không tồn tại | Có xử lý lỗi/kiểm tra trước, không giả định im lặng thành công |
| Codec có byte chưa hoàn chỉnh khi gỡ | Không mất byte âm thầm hoặc parse sai dạng |
| Tác vụ quản trị yêu cầu gỡ trong lúc đóng | Không crash, không thao tác trên context đã hết hiệu lực |
| ByteBuf bị giữ cho worker | Reference counting cân bằng khi replace/close/cancel |
| Runtime bật TLS hoặc đổi frame protocol | Đúng ranh giới nâng cấp và không chuyển lẫn ciphertext/plaintext |

## 15. Chẩn đoán pipeline động trong hệ thống thật

Khi một message “bị mất” sau khi chuyển phase, thay vì tăng logging không giới hạn, nên lần theo:

1. **Pipeline hiện tại:** `channel.pipeline().names()` ở thời điểm quan sát; có trùng tên hoặc thiếu decoder/encoder không?
2. **Sự kiện inbound:** message vào ở kiểu `ByteBuf`, `String` hay DTO? Handler nào tiêu thụ, handler nào forward?
3. **Vị trí outbound:** write được phát từ `ctx` của handler nào? Encoder cần thiết có nằm về phía HEAD không?
4. **Callback lifecycle:** handler đã thật sự `handlerAdded()`/`handlerRemoved()` chưa? Có thay từ thread ngoài event loop hoặc executor khác không?
5. **ByteBuf và decoder:** có cumulation chưa hoàn chỉnh, `refCnt() == 0` hay retain/release không cân bằng?
6. **Thứ tự nghiệp vụ:** pipeline chuyển trạng thái sau lệnh nào; callback bất đồng bộ nào về muộn?
7. **Tải và backpressure:** queue của business executor, `Channel.isWritable()`, client đọc chậm, event-loop lag và phân bổ memory.
8. **Vòng đời channel:** channel có còn `isActive()`, đã `channelInactive` hoặc `closeFuture()` xong chưa?

Trong môi trường sản xuất, metric tổng hợp nên theo loại handler/phase và nguyên nhân transition, tránh gắn label cho mỗi `channel.id()` làm cardinality tăng quá lớn. Log request/transition có thể gắn ID kết nối ở tần suất có kiểm soát, không log payload nhạy cảm hay toàn bộ `ByteBuf`.

## 16. Những lỗi thường gặp khi thay đổi pipeline

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Thêm handler sau `BusinessHandler` rồi gọi `ctx.writeAndFlush` từ business | Outbound có thể không đi qua encoder mới | Hiểu hướng outbound từ context và đặt encoder đúng chỗ |
| Thay handler nhưng phát lại raw message cũ vô điều kiện | Xử lý trùng hoặc sai protocol | Xác định rõ giai đoạn sở hữu message hiện tại |
| `remove()` trước khi forward inbound `ByteBuf` mà không quản lý ownership | Mất dữ liệu, leak hoặc use-after-release | Quy định consume/forward/retain rõ ràng |
| Dùng `SimpleChannelInboundHandler<ByteBuf>` auto-release rồi chuyển tiếp không retain | Downstream có thể nhận refcount đã về 0 | Retain hoặc tự quản ownership đúng |
| Gỡ frame decoder khi đang có byte dở | Dữ liệu còn lại được hiểu sai | Chuyển phase ở ranh giới frame và test cumulation |
| Gắn `SslHandler` sau plaintext decoder khi nâng cấp TLS | TLS bytes bị parse như plaintext | Đặt TLS đúng vị trí và kiểm soát handshake |
| Thêm handler với tên đã có | Exception khi xây pipeline | Đặt tên ổn định và kiểm tra hiện diện |
| Cùng một instance handler có mutable state cho nhiều child | Lẫn trạng thái và lỗi chia sẻ | Tạo instance per-channel hoặc thiết kế sharable thật |
| Tưởng `handlerRemoved()` đồng nghĩa client disconnect | Đếm sai active connection hoặc cleanup sớm | Tách vòng đời handler khỏi vòng đời channel |
| Thao tác pipeline từ nhiều executor không phối hợp | Thứ tự transition khó xác định | Tuần tự hóa thay đổi trên executor sở hữu state |
| Cho handler lifecycle làm JDBC/HTTP blocking | Gây nghẽn event loop | Chỉ cleanup nhẹ; offload tác vụ nặng và giới hạn queue |
| Xóa handler rate limit khi đang quá tải mà không có chính sách | Có thể nhận thêm request quá năng lực | Giữ admission control/backpressure ở tầng phù hợp |
| Chỉ test bằng `EmbeddedChannel` | Không chứng minh được socket/TLS/tải thực | Bổ sung integration và load test |

## 17. Bài tập vận dụng

**Tình huống:** Gateway Netty hỗ trợ protocol theo dòng với hai giai đoạn: `HELLO` rồi lệnh `PING/QUIT`. Một số client gửi `HELLO\nPING\n` trong cùng một TCP segment. Hệ thống có thêm yêu cầu nâng cấp TLS cho một nhóm kết nối và theo dõi message đầu tiên sau khi đăng nhập.

**Câu 1.** Vì sao không nên chỉ `pipeline.addLast(new CommandHandler())` mà giữ lại `HandshakeHandler`?

**Gợi ý:** Cả hai handler có thể cùng tham gia inbound và cùng mang trách nhiệm xử lý message, dễ gây consume/forward sai. Khi giai đoạn handshake đã kết thúc, `replace()` thể hiện chuyển trạng thái rõ hơn.

**Câu 2.** Với `HELLO\nPING\n` trong cùng một lần đọc TCP, làm sao đảm bảo `PING` đến handler mới?

**Gợi ý:** Có frame decoder tách message độc lập, hoàn tất transition trong luồng xử lý `HELLO`; không dựa vào số lần `channelRead()` hoặc TCP segment để phân chia giai đoạn.

**Câu 3.** Handler quan sát message đầu tiên cần làm gì để không làm mất message?

**Gợi ý:** Dùng inbound adapter, `fireChannelRead(msg)` đúng một lần, rồi `remove(this)`; nếu giữ `ByteBuf` để xử lý sau, quản lý reference counting.

**Câu 4.** Khi nào `handlerRemoved()` được gọi, và có nên giảm số lượng active TCP connection mỗi lần nhận callback này?

**Gợi ý:** Nó tương ứng handler rời pipeline. Kết nối có thể vẫn active; dùng `channelInactive()`/`closeFuture()` cho connection lifecycle.

**Câu 5.** Nếu phải bật TLS sau một lệnh plaintext, có thể chỉ thêm `SslHandler` vào cuối pipeline rồi coi như hoàn thành?

**Gợi ý:** Không. Cần giao thức nâng cấp rõ ràng, đúng ranh giới byte, vị trí SSL trước plaintext decoder, handshake future, deadline và xử lý lỗi.

**Câu 6.** Một worker pool đang xử lý `ByteBuf` đã giữ bằng `retain()`, nhưng handler gốc bị replace. Ai release?

**Gợi ý:** Worker sở hữu reference đã retain và phải release khi xử lý kết thúc/hủy; `replace()` không thay ownership đó.

**Câu 7.** Có nên cho thread quản trị gọi `pipeline.remove("audit")` trong khi thread event loop đang thêm cùng tên?

**Gợi ý:** Cần tuần tự hóa state transition trên executor thống nhất và kiểm tra hiện diện. API hỗ trợ thay đổi động không tự giải quyết yêu cầu thứ tự nghiệp vụ.

### Checklist trước khi sửa pipeline đang chạy

- [ ] Xác định handler xử lý inbound/outbound và hướng event qua vị trí cần thêm/thay/gỡ.
- [ ] Xác định message hiện tại thuộc phase nào, có cần forward hay được consume.
- [ ] Đặt tên handler ổn định và kiểm tra hiện diện trước khi add/replace/remove.
- [ ] Chuyển phase trên executor thích hợp, tránh race với callback bất đồng bộ.
- [ ] Không gỡ decoder/SSL ở giữa một message hoặc TLS handshake chưa hoàn tất.
- [ ] Quản lý rõ ownership của `ByteBuf`, timer và task trong `handlerRemoved()`.
- [ ] Không nhầm callback handler lifecycle với `channelInactive()`/`closeFuture()`.
- [ ] Không làm việc blocking trên event loop; vẫn có giới hạn queue và backpressure.
- [ ] Test bằng `EmbeddedChannel` cho phase/framing, thêm integration test socket/TLS khi cần.

**Ghi nhớ:** `ChannelPipeline` là **cấu trúc xử lý có thể thay đổi trong vòng đời của từng Channel**. `add...()` cài khả năng mới, `replace()` thể hiện chuyển trách nhiệm, `remove()` kết thúc vai trò một handler. Chỉnh pipeline đúng không chỉ là gọi đúng API: phải hiểu **hướng event, ownership của message, dữ liệu decoder đang giữ, thứ tự thực thi và vòng đời channel**. Khi kiểm soát đủ các yếu tố đó, Netty mới có thể nâng cấp phiên và thay đổi hành vi kết nối mà không mất message, không rò rỉ `ByteBuf` và không làm nghẽn EventLoop.
