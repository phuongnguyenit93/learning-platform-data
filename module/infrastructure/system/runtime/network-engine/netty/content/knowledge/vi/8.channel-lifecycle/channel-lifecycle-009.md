# closeFuture và theo dõi kết thúc kết nối

## 1. Vì sao cần biết chính xác khi nào Channel kết thúc?

Trong Netty, tạo một `Channel`, gửi dữ liệu thành công và **biết rằng kết nối đã đóng** là ba sự kiện khác nhau. Một TCP server có thể đang lắng nghe trong khi hàng nghìn kết nối con đến rồi rời đi. Nếu ứng dụng không theo dõi đúng vòng đời của từng channel, nó dễ để lại trạng thái phiên, tài nguyên, timer, bộ đệm `ByteBuf` hoặc phép đếm kết nối sai.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server mạng bất đồng bộ, hiểu `EventLoop`, `ChannelPipeline`, handler, codec, TCP/UDP, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`. Chủ đề **`closeFuture()`** là điểm nối giữa kiến trúc bất đồng bộ và trách nhiệm dọn tài nguyên khi kết nối kết thúc.

Ba câu hỏi cần tách bạch:

1. **Ai yêu cầu đóng?** Client, server, handler, timeout, lỗi I/O hoặc quá trình tắt dịch vụ?
2. **Khi nào Netty đã hoàn tất việc đóng channel?** Có thể quan sát bằng `Channel.closeFuture()`.
3. **Ứng dụng cần làm gì sau khi đóng?** Hủy tác vụ gắn với connection, bỏ state phiên, cập nhật metric, giải phóng tài nguyên do ứng dụng sở hữu và xử lý request chưa hoàn tất.

**Định nghĩa cốt lõi:** `closeFuture()` là một `ChannelFuture` được Netty cung cấp để **thông báo khi Channel đóng**. Gọi `closeFuture()` **không ra lệnh đóng channel**. Muốn yêu cầu đóng, gọi `channel.close()` hoặc `ctx.close()`; muốn theo dõi kết thúc, dùng listener trên `closeFuture()` hoặc chờ future ở thread thích hợp.

## 2. Phân biệt close(), closeFuture() và close của một thao tác ghi

Ba đoạn code gần giống nhưng ý nghĩa khác nhau:

~~~java
// 1. YÊU CẦU đóng Channel theo cơ chế bất đồng bộ.
ChannelFuture closeOperation = channel.close();

// 2. QUAN SÁT khi Channel đóng, bất kể ai khởi phát.
ChannelFuture closed = channel.closeFuture();

// 3. GỬI phản hồi cuối, sau đó yêu cầu đóng Channel.
channel.writeAndFlush("BYE\n")
    .addListener(ChannelFutureListener.CLOSE);
~~~

| API hoặc sự kiện | Ý nghĩa | Khi nào sử dụng |
| --- | --- | --- |
| `channel.close()` | Yêu cầu đóng channel; trả `ChannelFuture` theo dõi thao tác đóng được yêu cầu | Server chủ động ngắt kết nối, shutdown hoặc xử lý lỗi |
| `ctx.close()` | Phát sự kiện đóng outbound từ vị trí handler hiện tại trong pipeline | Một handler muốn yêu cầu đóng qua pipeline |
| `channel.closeFuture()` | Future báo **khi chính channel này kết thúc** | Quản lý vòng đời, theo dõi disconnect, đợi server dừng |
| `channelInactive()` | Callback inbound khi channel chuyển sang trạng thái không active | Dọn trạng thái theo connection trong pipeline |
| `channelUnregistered()` | Callback khi channel không còn đăng ký với event loop | Theo dõi thay đổi registration; không nên tự đồng nhất với đóng |
| `ChannelFutureListener.CLOSE` | Đóng channel sau khi thao tác gắn listener hoàn tất, kể cả kết quả thất bại | Gửi câu trả lời cuối rồi đóng |
| `ChannelFutureListener.CLOSE_ON_FAILURE` | Chỉ đóng channel khi thao tác gắn listener thất bại | Ghi phản hồi thông thường, ngắt khi write lỗi |

### closeFuture không phải một lệnh

~~~java
ChannelFuture observed = channel.closeFuture();

// Chỉ đăng ký theo dõi; kết nối vẫn có thể đang mở.
observed.addListener((ChannelFutureListener) future -> {
    onConnectionClosed(future.channel());
});
~~~

Trong đoạn trên, `onConnectionClosed(...)` là hàm do ứng dụng định nghĩa. Nếu không có ai gọi close và kết nối vẫn hoạt động, listener chưa có lý do để chạy.

**Một future đóng được chia sẻ theo vòng đời của channel:** nhiều thành phần có thể gắn listener lên `channel.closeFuture()` để biết khi channel kết thúc. Không cần tạo thread chờ cho từng kết nối; Netty sẽ kích hoạt listener theo cơ chế future/executor khi channel đóng.

### Kết quả một lần ghi khác với kết quả đóng

Một lệnh `writeAndFlush()` trả future của **thao tác ghi**, còn `closeFuture()` báo **vòng đời channel**. Một thao tác ghi có thể thành công khi kết nối vẫn mở nhiều giờ. Ngược lại, channel có thể đóng vì lỗi mạng dù ứng dụng chưa gọi `close()`.

Ngay cả khi future ghi thành công, điều đó **không chứng minh** phía client đã nhận, giải mã hoặc xử lý phản hồi nghiệp vụ. Nếu cần bảo đảm, giao thức ứng dụng phải có response, acknowledgement, request ID và xử lý retry/idempotency phù hợp.

## 3. Vòng đời Channel: registered, active, inactive, closed

Hình dung một TCP child channel được tạo sau khi server accept client:

~~~text
Channel được tạo
      |
      v
Đăng ký với EventLoop
      |           channelRegistered()
      v
TCP connection hoạt động
      |           channelActive()
      |
      +---- nhận dữ liệu -> channelRead() / channelReadComplete()
      |                       |
      |                    decoder / handler / outbound write
      |
      +---- đóng chủ động / peer đóng / lỗi / timeout
      |
      v
Không còn active
      |           channelInactive() khi trạng thái active kết thúc
      v
Channel đóng, closeFuture hoàn tất
      |
      v
Không còn đăng ký
                  channelUnregistered() khi deregister
~~~

Sơ đồ giúp định hướng, **không phải cam kết thứ tự tuyệt đối của mọi callback và listener trong mọi transport**. Điều kiện active, cách đăng ký, đóng và thứ tự thông báo còn phụ thuộc loại `Channel`, trạng thái lúc đóng và đường đi nội bộ. Không thiết kế logic dựa vào suy đoán rằng `channelInactive()`, listener `closeFuture()` và `channelUnregistered()` luôn xảy ra đúng một thứ tự cố định.

### Ý nghĩa của các trạng thái

| Trạng thái/API | Cách hiểu |
| --- | --- |
| `channel.isOpen()` | Channel vẫn mở ở mức abstraction của Netty; khi đóng hoàn toàn sẽ thành false |
| `channel.isRegistered()` | Channel đang được đăng ký với một EventLoop |
| `channel.isActive()` | Channel đang ở trạng thái có thể hoạt động theo semantics của transport; với TCP thường là đã kết nối |
| `channel.closeFuture().isDone()` | Channel đã báo hoàn tất vòng đời đóng; là tín hiệu phù hợp để quan sát kết thúc |
| `channel.isWritable()` | Tín hiệu khả năng ghi chịu ảnh hưởng bởi hàng đợi outbound và các điều kiện khác; **không** có nghĩa channel còn kết nối |
| `channel.id()` | Định danh Netty của channel, hữu ích cho log/metric theo connection |

Không nên liên tục polling `isActive()` trong một vòng lặp để phát hiện client ngắt kết nối. Theo dõi lifecycle event và `closeFuture()` thường dễ kiểm soát và ít chi phí hơn.

### Đóng phía đọc không phải luôn là đóng toàn bộ kết nối

TCP cho phép **half-close**: một đầu ngừng gửi nhưng vẫn có thể nhận byte ở chiều ngược lại. Khi cấu hình cho phép xử lý half-closure, Netty có thể phát sự kiện về input shutdown thay vì ngay lập tức xem toàn bộ channel đã đóng. Vì vậy:

- Đừng đồng nhất “peer không gửi thêm byte” với “toàn bộ channel đã close”.
- `closeFuture()` chỉ hoàn tất khi **channel thật sự đóng**, không phải chỉ vì một chiều TCP đã shutdown.
- Nếu giao thức cần hỗ trợ half-close, cần thiết kế luồng phản hồi/đóng chiều còn lại, cấu hình phù hợp và kiểm thử với socket thật.

Đối với UDP, một channel bind cổng không đại diện cho một TCP connection có handshake với từng peer. `closeFuture()` của `NioDatagramChannel` báo khi **datagram channel** đóng, không báo “sender A vừa rời phiên”.

## 4. Phân biệt server channel và child channel

Một server Netty sử dụng `ServerBootstrap` thường có hai cấp vòng đời:

~~~text
ServerBootstrap.bind(9000)
          |
          v
Server Channel (NioServerSocketChannel)
          |           closeFuture: server ngừng lắng nghe
          |
          +-- Child A (NioSocketChannel)
          |      closeFuture: A đã đóng
          |
          +-- Child B (NioSocketChannel)
          |      closeFuture: B đã đóng
          |
          +-- Child C (NioSocketChannel)
                 closeFuture: C đã đóng
~~~

**Chờ `serverChannel.closeFuture()` không đồng nghĩa đã chờ tất cả accepted child channel đóng.** Đóng listening channel ngừng nhận các kết nối mới, nhưng các kết nối con đã được chấp nhận có thể còn hoạt động. Để dừng dịch vụ có kiểm soát, cần theo dõi/điều phối vòng đời của cả server channel và các child channel.

Ví dụ ở thread `main`:

~~~java
Channel server = bootstrap.bind(9000).sync().channel();

// Chờ cho tới khi listening channel được đóng bởi một bên nào đó.
// Đây là thao tác blocking, phù hợp tại thread main quản lý vòng đời.
server.closeFuture().sync();
~~~

Lệnh `sync()` ở đây không phải “đóng server”; nó **đợi** `closeFuture`. Nếu không có cơ chế nào gọi `server.close()` (ví dụ shutdown hook hoặc quản trị), `main` có thể tiếp tục chờ vô thời hạn trong khi server chạy — đây là điều thường được mong đợi ở server lâu dài.

**Tuyệt đối tránh** chờ `closeFuture().sync()` ngay trên I/O `EventLoop` của channel: thread điều phối I/O bị giữ, có thể gây deadlock hoặc Netty báo `BlockingOperationException`.

## 5. Theo dõi đóng bằng listener bất đồng bộ

Với kết nối con, có thể gắn listener ngay khi `ChannelInitializer` tạo pipeline:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.closeFuture().addListener((ChannelFutureListener) future -> {
        // Callback này được kích hoạt khi child channel đã đóng.
        closedConnectionCounter.incrementAndGet();
    });

    ch.pipeline()
        .addLast(new LineBasedFrameDecoder(1024))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new StringEncoder(StandardCharsets.UTF_8))
        .addLast(new BusinessHandler());
}
~~~

Đây là khung minh họa: `closedConnectionCounter`, `BusinessHandler` và phần khởi tạo bootstrap được ứng dụng định nghĩa. Bộ đếm có thể là `AtomicLong` hoặc một metric recorder thread-safe, nhẹ.

### Listener chạy trên thread nào?

Netty thường thực thi callback của `ChannelFuture` qua executor gắn với channel, thường là event loop; nếu future đã hoàn tất lúc đăng ký listener, Netty có thể kích hoạt callback ngay hoặc sắp lịch thông báo tùy executor/ngữ cảnh.

Do đó cần coi callback như **đoạn công việc ngắn, không chặn**:

- Nên cập nhật counter, xóa một mục trong map có cấu trúc thread-safe hoặc phát tín hiệu cleanup.
- Không gọi JDBC đồng bộ, HTTP client blocking, `Thread.sleep()`, `Future.get()` hoặc ghi log đồng bộ nặng trực tiếp trong callback.
- Nếu cleanup phải chờ dịch vụ ngoài, chuyển sang executor có giới hạn và theo dõi kết quả riêng.
- Giả định callback có thể chạy đồng thời với những công việc ở thread khác; bảo vệ state chia sẻ hoặc đưa thao tác về đúng executor.

**Không nên để listener giữ reference lớn không cần thiết** (ví dụ tập hợp payload hay `ByteBuf`). Listener được giữ cho đến khi hoàn tất vòng đời của channel; nếu reference không được dọn đúng, nó kéo dài thời gian sống của tài nguyên.

## 6. Kết hợp channelInactive và closeFuture như thế nào?

Cả hai đều hữu ích, nhưng phục vụ những góc nhìn hơi khác:

| Tín hiệu | Phù hợp cho |
| --- | --- |
| `channelInactive(ChannelHandlerContext)` | Phản ứng từ **bên trong pipeline**: dừng công việc theo connection, xóa state, báo handler kế tiếp |
| `channelUnregistered(ChannelHandlerContext)` | Theo dõi việc rời event loop; phân biệt với sự kiện đóng nếu ứng dụng tự quản registration |
| `channel.closeFuture().addListener(...)` | Theo dõi kết thúc **từ bên ngoài handler**: registry, metric, supervisor hoặc quản lý vòng đời |
| `closeFuture().sync()` | Đợi một channel kết thúc trên **thread quản lý, không phải event loop** |
| `ChannelGroup` | Gom nhiều channel, quản lý danh sách và phát thao tác chung trong shutdown |

Ví dụ handler giữ trạng thái phiên:

~~~java
final class SessionHandler extends ChannelInboundHandlerAdapter {
    private SessionState state;

    @Override
    public void channelActive(ChannelHandlerContext ctx)
            throws Exception {
        state = new SessionState(ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (state != null) {
            state.cancelOutstandingTasks();
            state.releaseOwnedResources();
            state = null;
        }
        ctx.fireChannelInactive();
    }
}
~~~

Đây là khung code: `SessionState`, `cancelOutstandingTasks()` và `releaseOwnedResources()` là thành phần do ứng dụng cung cấp. Handler trên không tự biến công việc bất đồng bộ đang chạy thành “đã hủy xong”. Nếu có task hoặc callback đã được chuyển sang executor khác, chúng cần kiểm tra trạng thái hủy và quyền sở hữu tài nguyên.

**Không cleanup cùng một tài nguyên hai lần** khi bạn vừa dùng `channelInactive()`, vừa gắn `closeFuture()`. Chẳng hạn, để handler chịu trách nhiệm giải phóng `ByteBuf`/session theo connection, còn listener ở supervisor chỉ giảm metric hoặc xóa registry. Nếu hai bên đều có thể kích hoạt cleanup, thiết kế thao tác idempotent hoặc một cờ trạng thái an toàn.

## 7. Ví dụ Netty 4.x: server theo dõi kết nối và đóng sau phản hồi cuối

Ví dụ sau là TCP server theo dòng. Khi client gửi `PING\n`, server trả `PONG\n` và **giữ kết nối mở**. Khi client gửi `QUIT\n`, server gửi `BYE\n` rồi **đóng sau khi thao tác ghi kết thúc**. Mỗi child channel có listener `closeFuture()` để cập nhật metric. `ChannelGroup` lưu những kết nối đang được theo dõi và hỗ trợ dọn khi dừng server.

Cần có các module **Netty 4.x** tương ứng trong classpath.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class ConnectionLifecycleServer {
    private static final ChannelGroup CLIENTS =
        new DefaultChannelGroup("tcp-clients", GlobalEventExecutor.INSTANCE);
    private static final AtomicLong CLOSED_TOTAL = new AtomicLong();

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel server = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // Group tự loại child channel khỏi danh sách khi đóng.
                        CLIENTS.add(ch);

                        // Quan sát kết thúc của CHÍNH child channel.
                        ch.closeFuture().addListener(
                            (ChannelFutureListener) future ->
                                CLOSED_TOTAL.incrementAndGet()
                        );

                        ch.pipeline()
                            .addLast("idle", new IdleStateHandler(90, 0, 0))
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new RequestHandler());
                    }
                });

            // Chờ bind ở main, không chờ từ trong EventLoop.
            server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on " + server.localAddress());

            // Server tiếp tục chạy cho đến khi listener bị đóng.
            server.closeFuture().sync();
        } finally {
            if (server != null && server.isOpen()) {
                server.close().sync();
            }

            // Demo: đóng tất cả kết nối con còn tồn tại.
            // Đây là "force close", KHÔNG phải drain nghiệp vụ đầy đủ.
            CLIENTS.close().awaitUninterruptibly();

            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();

            System.out.println(
                "Observed child closures: " + CLOSED_TOTAL.get());
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            if ("QUIT".equals(request)) {
                // Chờ thao tác ghi cuối hoàn tất rồi đóng channel.
                ctx.writeAndFlush("BYE\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            String response = "PING".equals(request)
                ? "PONG\n" : "UNKNOWN\n";

            // Lỗi ghi thì đóng; ghi thành công thì vẫn mở kết nối.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) throws Exception {
            if (evt instanceof IdleStateEvent
                    && ((IdleStateEvent) evt).state()
                        == IdleState.READER_IDLE) {
                // Chính sách demo: ngắt kết nối nếu 90 giây không đọc.
                ctx.close();
                return;
            }
            super.userEventTriggered(ctx, evt);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: log có cấu trúc và không block EventLoop.
            ctx.close();
        }
    }
}
~~~

### Lần theo hai tình huống

**Tình huống A — client gửi PING:**

~~~text
Client                  Netty child Channel
  |                            |
  |------ PING\n ------------->| LineBasedFrameDecoder -> StringDecoder
  |                            | RequestHandler nhận "PING"
  |<----- PONG\n --------------| writeAndFlush + CLOSE_ON_FAILURE
  |                            |
  |                            | Channel vẫn active nếu ghi thành công
  |------ PING\n ------------->| Có thể tiếp tục trao đổi
~~~

**Tình huống B — client gửi QUIT:**

~~~text
Client                  Netty child Channel
  |                            |
  |------ QUIT\n ------------->| RequestHandler
  |                            | writeAndFlush("BYE\n")
  |<----- BYE\n ---------------| thao tác ghi hoàn tất
  |                            | ChannelFutureListener.CLOSE
  |                            v
  |                        channel đóng
  |                            |
  |                    closeFuture hoàn tất
  |                            |
  |                    CLIENTS tự loại child
  |                    CLOSED_TOTAL tăng
~~~

Lưu ý: việc ghi được Netty báo thành công và gọi close **không bảo đảm** ứng dụng ở phía client đã đọc hoặc xử lý `BYE`. Nếu giao thức đòi hỏi xác nhận nghiệp vụ cuối, cần thiết kế trao đổi có ACK riêng, timeout và trạng thái xử lý phù hợp.

### Các điểm kỹ thuật cần đọc đúng

1. `CLIENTS` chứa **child channels**, không chứa server listening channel. Khi child đóng, `ChannelGroup` tự bỏ nó khỏi tập theo dõi.
2. Listener `closeFuture()` cập nhật tổng số lần child channel đóng; nó không thực hiện DB cleanup hoặc log đồng bộ nặng trên event loop.
3. `IdleStateHandler` phát sự kiện idle. Chính `RequestHandler.userEventTriggered()` quyết định đóng; **IdleStateHandler không tự đóng kết nối chỉ vì phát idle event**.
4. `LineBasedFrameDecoder` xử lý ranh giới message của TCP stream. Một lần đọc socket không đồng nghĩa một request hoàn chỉnh.
5. `SimpleChannelInboundHandler<String>` nhận chuỗi đã giải mã; không cần tự release một `ByteBuf` inbound.
6. `server.closeFuture().sync()` chạy ở thread `main`. Không chuyển câu lệnh chờ này vào callback event loop.
7. Nhánh `finally` đóng những child còn tồn tại bằng `CLIENTS.close()`, rồi dừng group. Đó là ví dụ **dọn tài nguyên khi tắt**, không phải một quy trình drain request, đợi ACK hoặc hoàn tất giao dịch.

## 8. Khi nào nên đóng, và khi nào chỉ nên theo dõi?

Đóng kết nối là **quyết định giao thức và vận hành**, không phải việc cần làm vô điều kiện sau mỗi request:

| Tình huống | Hành động có thể phù hợp |
| --- | --- |
| Client gửi lệnh kết thúc phiên theo protocol | Gửi thông điệp cuối (nếu cần), gắn listener đóng sau khi write hoàn tất |
| Parser nhận frame vượt giới hạn | Báo lỗi hoặc đóng theo quy tắc giao thức; không giữ dữ liệu vô hạn |
| Không có dữ liệu trong thời gian dài | Dùng heartbeat/idle policy; quyết định đóng sau ngưỡng phù hợp |
| Lỗi transport không thể phục hồi | Ghi nhận lỗi, đóng channel và dọn state |
| Server chuẩn bị shutdown | Ngừng accept, drain công việc, đóng child và dừng EventLoopGroup |
| Yêu cầu thông thường trên kết nối TCP lâu dài | Trả response và tiếp tục nhận request, không tự đóng |
| Client tạm thời chậm đọc | Áp dụng backpressure; chưa chắc cần đóng ngay |
| TLS đang trao đổi qua kết nối | Tuân theo vòng đời bảo mật và chính sách đóng TLS phù hợp |

**`ChannelFutureListener.CLOSE_ON_FAILURE` khác `CLOSE`:** cái thứ nhất chỉ yêu cầu đóng khi future ghi lỗi; cái thứ hai yêu cầu đóng khi thao tác hoàn tất dù thành công hay thất bại. Không dùng `CLOSE` cho mọi response của một giao thức cho phép nhiều request trên cùng kết nối.

## 9. Phát hiện client biến mất: closeFuture chưa đủ cho kết nối im lặng

Một vấn đề phổ biến: thiết bị đột ngột mất điện hoặc mạng bị chia cắt, không gửi FIN/RST tới server. TCP stack phía server có thể **chưa biết** peer đã biến mất. Trong thời gian đó:

- `channel.isActive()` có thể vẫn là `true`.
- `closeFuture()` vẫn chưa hoàn tất.
- Có thể không có `channelInactive()`.
- Một lần `writeAndFlush()` không nhất thiết lập tức báo lỗi; dữ liệu có thể nằm trong buffer.

**Do đó `closeFuture()` là tín hiệu đóng khi Netty/transport đã biết channel đóng, không phải phép dò mạng bảo đảm phát hiện tức thời mọi sự cố.**

### IdleStateHandler và ứng dụng tự quyết định

Với kết nối yêu cầu nhận heartbeat mỗi 30 giây, có thể cấu hình `IdleStateHandler(readerIdleTimeSeconds, writerIdleTimeSeconds, allIdleTimeSeconds)`. Ví dụ:

~~~java
pipeline.addLast(new IdleStateHandler(60, 0, 0));
pipeline.addLast(new ChannelInboundHandlerAdapter() {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {
        if (evt instanceof IdleStateEvent
                && ((IdleStateEvent) evt).state()
                    == IdleState.READER_IDLE) {
            ctx.close(); // Chính sách ứng dụng: không nhận dữ liệu 60 giây.
            return;
        }
        super.userEventTriggered(ctx, evt);
    }
});
~~~

Nếu giao thức có heartbeat chủ động, server có thể gửi `PING` và chỉ đóng khi không nhận `PONG` hợp lệ sau deadline, thay vì đóng chỉ vì một chu kỳ đọc idle. Heartbeat cần chống trường hợp client có dữ liệu bất kỳ nhưng đã ngừng phản hồi handshake/application ping.

### TCP keepalive không thay thế timeout nghiệp vụ

Có thể bật `ChannelOption.SO_KEEPALIVE` cho accepted child channel. Tuy nhiên, ngưỡng phát hiện thường do OS quyết định và có thể rất dài, khác mục tiêu application heartbeat. Không kỳ vọng một cấu hình keepalive mặc định sẽ tự phát hiện tất cả peer chết trong vài giây.

### Khi cần phân biệt mất mạng và client đóng chủ động

Ứng dụng thường chỉ suy ra một tập tín hiệu:

- Client chủ động gửi message `QUIT`: server đã thấy yêu cầu kết thúc theo **giao thức ứng dụng**.
- Server nhận FIN: phía kia đã kết thúc luồng gửi TCP; không nhất thiết là ứng dụng client đã hoàn tất mọi công việc.
- Socket bị reset: có lỗi kết nối/đóng bất thường.
- Idle timeout: **không thấy hoạt động** trong khoảng quy định; đây chưa phải bằng chứng client đã chết.
- Connection close future hoàn tất: Netty đã đóng channel; không tự cung cấp đầy đủ “ai là bên gây lỗi” hay mã nguyên nhân nghiệp vụ.

Muốn thống kê nguyên nhân rõ ràng, có thể lưu **lý do đóng do ứng dụng xác định** trên một state per-channel hoặc attribute trước khi chủ động đóng, đồng thời ghi nhận exception/idle event. Không tự đoán nguyên nhân từ việc `closeFuture()` hoàn tất.

## 10. Dọn tài nguyên đúng sau khi connection đóng

Khi channel kết thúc, ứng dụng phải xác định những tài nguyên **thuộc sở hữu của connection** và tài nguyên **dùng chung toàn server**.

| Tài nguyên | Có cần cleanup theo connection? | Lưu ý |
| --- | --- | --- |
| Session state / attribute per-channel | Có, nếu giữ tài nguyên/tham chiếu lớn | Không giữ state đã hết hạn trong registry ngoài channel |
| Timer riêng cho session | Có | Hủy scheduled task và xử lý race với callback đã chạy |
| Request đang chờ kết quả nghiệp vụ | Có | Mark canceled/timeout, tránh phản hồi vào channel đã đóng |
| `ByteBuf` đã `retain()` cho xử lý về sau | Có | `release()` đúng số lần retain, không double release |
| Metrics active connections | Có | Đếm tăng/giảm tại điểm thống nhất, tránh double decrement |
| `EventLoopGroup` dùng chung | **Không** đóng khi chỉ một child đóng | Chỉ shutdown theo vòng đời server |
| Shared DB connection pool / HTTP client | **Không** đóng vì một child disconnect | Chỉ đóng theo vòng đời service, trừ tài nguyên dành riêng cho phiên |
| Pipeline handler dùng chung có state mutable | Thiết kế lại | Tránh giữ state theo client trong singleton handler không an toàn |

### ByteBuf và reference counting

Một `ByteBuf` inbound có thể là đối tượng reference-counted. Nếu handler đưa nó sang worker xử lý sau, phải quyết định ownership:

~~~java
// Khung minh họa bên trong handler nhận ByteBuf:
ByteBuf retained = incoming.retainedDuplicate();

try {
    workerExecutor.execute(() -> {
        try {
            processOnWorker(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException e) {
    retained.release();
    ctx.close();
}
~~~

Các thành phần `incoming`, `workerExecutor` và `processOnWorker` do ứng dụng định nghĩa. Với `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message gốc sau callback, giữ `retainedDuplicate()` để worker sử dụng sau đó là một cách chuyển quyền sở hữu; **tránh nhiều thread đồng thời sửa nội dung vùng nhớ được chia sẻ**. Nếu client đóng trước khi worker hoàn tất, worker vẫn phải giải phóng buffer của chính nó trong `finally`.

Đóng channel **không tự làm biến mất mọi `ByteBuf` mà ứng dụng đã giữ riêng**. Phải bảo đảm cleanup độc lập với việc network channel còn sống hay không.

### Idempotent cleanup

Có thể dùng một cờ nguyên tử nếu một cùng nguồn tài nguyên có thể được dọn từ nhiều callback:

~~~java
private final AtomicBoolean cleaned = new AtomicBoolean();

void cleanupOnce() {
    if (!cleaned.compareAndSet(false, true)) {
        return;
    }
    // Dọn những resource mà đối tượng này thực sự sở hữu.
    cancelTimers();
    releaseOwnedBuffers();
    removeSessionMapping();
}
~~~

Đây là khung code; tên hàm dọn do ứng dụng cung cấp. Thao tác dọn cần được thiết kế đúng ownership, không phụ thuộc việc trạng thái `isActive()` của channel có đổi trước hay sau callback khác.

## 11. Đóng có kiểm soát: send last response, drain và shutdown

Một server sản xuất thường cần quy trình shutdown rõ ràng hơn `clients.close()` ngay lập tức.

### 11.1. Ngừng nhận kết nối mới

Trước hết, đóng **server listening channel** để ngừng accept client mới:

~~~java
serverChannel.close().addListener(
    (ChannelFutureListener) f -> {
        // Tín hiệu: listener đã kết thúc. Không chặn tại callback này.
    }
);
~~~

Đóng listener **không buộc** mọi child channel ngừng ngay; những client đã được accept còn có thể cần hoàn tất công việc.

### 11.2. Ngừng nhận thêm request hoặc thông báo đóng dịch vụ

Theo hợp đồng ứng dụng, có thể:

- Đặt cờ server draining; từ chối hoặc ngừng nhận yêu cầu mới.
- Gửi thông báo như `SERVER_SHUTTING_DOWN` nếu giao thức hỗ trợ.
- Giới hạn thời gian drain và số request in-flight.
- Tạm ngừng đọc từ một số channel theo chiến lược backpressure có điều kiện; đừng tắt `AUTO_READ` mà không có cách khôi phục hoặc kết thúc.

### 11.3. Chờ công việc cần thiết, xử lý timeout

Chờ **ngoài I/O EventLoop** hoặc dùng callback bất đồng bộ. Nếu có deadline, khi hết hạn phải có chính sách rõ cho những request chưa hoàn thành. Đừng đợi mãi một task bên ngoài đã mất kết nối.

### 11.4. Đóng child và giải phóng event loop

Sau khi drain hoặc hết deadline, yêu cầu đóng những child còn lại. Dùng `ChannelGroup` để quản lý tập hợp và đóng theo nhóm:

~~~java
// Thực hiện trong thread điều phối shutdown, không trên I/O EventLoop:
ChannelGroupFuture result = clients.close();
result.awaitUninterruptibly();

// Chỉ sau khi đã quản lý vòng đời channel:
workerGroup.shutdownGracefully().sync();
bossGroup.shutdownGracefully().sync();
~~~

Đoạn này giả định `clients`, `workerGroup` và `bossGroup` do ứng dụng tạo; cần import `ChannelGroupFuture`. Lưu ý **`clients.close()` là yêu cầu đóng, không tự làm drain toàn bộ nghiệp vụ**; drain phải xảy ra trước nếu đó là yêu cầu.

`EventLoopGroup.shutdownGracefully()` có cơ chế shutdown các executor/task của Netty, nhưng không thay thế việc định nghĩa điều kiện nghiệp vụ đã xử lý hết, dữ liệu nào cần lưu và liệu client đã nhận response cuối hay chưa.

### TLS và close_notify

Với TLS, ngoài vòng đời TCP còn có vòng đời phiên mã hóa và quy tắc đóng bảo mật. `SslHandler` phụ trách xử lý TLS trong pipeline; một kết nối đóng có thể cần trao đổi TLS `close_notify` tùy cách khởi tạo/đóng và yêu cầu giao thức. **`closeFuture()` chỉ báo Netty Channel đã đóng**, không phải bằng chứng peer đã đọc thông điệp ứng dụng cuối hoặc TLS close_notify đã được phía kia xử lý đúng.

Khi cần đảm bảo hành vi TLS cụ thể, phải kiểm thử handshake, kết thúc TLS và lỗi mạng với channel thực; không dựa vào mỗi `isDone()`.

## 12. Kiểm thử closeFuture bằng EmbeddedChannel

`EmbeddedChannel` thích hợp để kiểm tra logic đóng, listener và một số callback của pipeline mà không cần TCP socket thật.

Ví dụ Netty 4.x:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.concurrent.atomic.AtomicInteger;

public final class CloseFutureCheck {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notifications = new AtomicInteger();

        try {
            ChannelFuture observedClose = channel.closeFuture();
            observedClose.addListener(
                (ChannelFutureListener) f ->
                    notifications.incrementAndGet());

            // Chỉ lấy closeFuture không đóng channel.
            if (observedClose.isDone()) {
                throw new AssertionError("Already closed unexpectedly");
            }

            // Yêu cầu đóng một lần.
            ChannelFuture closeOperation = channel.close();
            channel.runPendingTasks();

            if (!closeOperation.isSuccess()) {
                throw new AssertionError("Close operation failed");
            }
            if (!observedClose.isDone()) {
                throw new AssertionError("closeFuture not completed");
            }
            if (notifications.get() != 1) {
                throw new AssertionError("Close listener not observed");
            }

            System.out.println("PASS: closeFuture completed");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này kiểm tra rằng việc **đăng ký listener không tự đóng channel**, còn yêu cầu `close()` khiến `closeFuture()` hoàn tất trong môi trường EmbeddedChannel. Nó **không mô phỏng** chính xác FIN/RST, TCP half-close, TLS close_notify hoặc một peer mất mạng âm thầm.

Một test khác nên kiểm tra handler dùng `writeAndFlush("BYE\n").addListener(CLOSE)`: outbound response phải đúng, rồi channel được đóng sau completion. Khi kiểm thử `ByteBuf` outbound nhận từ `EmbeddedChannel.readOutbound()`, test phải `release()` buffer đã lấy ra.

### Kiểm thử bằng TCP socket thật

Để xác minh disconnect thực tế, nên có integration test:

1. Khởi động server trên cổng tạm do OS cấp, chẳng hạn bind địa chỉ `127.0.0.1:0`.
2. Kết nối bằng JDK `Socket` hoặc Netty client; nhận và kiểm tra response.
3. Đóng socket client bình thường; xác nhận server child `closeFuture()` hoàn tất trong timeout có kiểm soát.
4. Ngắt bất thường/RST trong test riêng nếu môi trường hỗ trợ; so sánh lý do lỗi mà handler quan sát được.
5. Kiểm tra server listener vẫn hoạt động khi một child đóng.
6. Đóng listener; xác nhận theo dõi được listener closeFuture, child channels được xử lý theo chính sách shutdown và event loop group được dừng.
7. Có test idle policy trên socket thật; đừng kỳ vọng mọi tình huống mất mạng được phát hiện tức thì.

**Tránh viết test chỉ sleep một khoảng rồi kết luận.** Dùng future/latch có timeout phù hợp **trên thread test**, kết hợp điều kiện và số đếm kết nối; không gọi `sync()` từ thread I/O đang phục vụ chính channel đó.

## 13. Ghi nhận số liệu và chẩn đoán

Nếu một service gặp rò rỉ session hoặc “kết nối vẫn active dù client đã biến mất”, nên ghi nhận các chỉ số:

| Chỉ số/sự kiện | Mục đích |
| --- | --- |
| Số accepted child channels | Xác định tốc độ kết nối mới |
| Số active child channels | Theo dõi tổng kết nối đang hoạt động |
| Tổng số child closeFuture hoàn tất | Đếm số connection lifecycle đã kết thúc |
| Nguyên nhân đóng do ứng dụng gắn nhãn | Phân biệt QUIT, idle, parser error, shutdown, write failure |
| Thời gian mỗi kết nối tồn tại | Phát hiện connection đóng quá nhanh hoặc sống quá lâu |
| Pending requests / session state còn giữ | Tìm tài nguyên chưa được dọn sau disconnect |
| `Channel.isWritable()` và write queue | Phát hiện client chậm và áp lực outbound |
| Event-loop lag và worker queue | Chẩn đoán callback cleanup/handler gây nghẽn |
| TLS handshake/close errors | Kiểm tra lỗi bảo mật và quá trình kết thúc phiên |

**Chọn một điểm thống nhất để tăng/giảm connection gauge.** Nếu tăng trong `channelActive()`, hãy giảm tương ứng trong `channelInactive()` có bảo vệ trạng thái, hoặc dùng registry mà chính sách thêm/bỏ rõ ràng. Không đồng thời giảm gauge trong cả `channelInactive()` và listener `closeFuture()` rồi vô tình đếm hai lần.

Một sai lầm khác là gắn label metric với mỗi `channel.id()`: số lượng kết nối rất lớn có thể khiến metric cardinality tăng mạnh. ID nên dùng trong log/trace cần thiết, còn metric tổng hợp nên theo transport, vai trò server/client, nguyên nhân đóng hoặc nhóm dịch vụ.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng cần nhớ |
| --- | --- |
| “Gọi `channel.closeFuture()` là đóng channel.” | Chỉ lấy future quan sát; muốn đóng phải gọi `close()` hoặc một thao tác tương ứng |
| “`channel.close()` luôn đóng tức thì trước khi hàm trả về.” | Đây là API bất đồng bộ, cần quan sát future khi cần xác nhận |
| “Listener của closeFuture có thể làm JDBC đồng bộ.” | Callback có thể chạy trên event loop; giữ ngắn, offload việc chặn |
| “`closeFuture().sync()` phù hợp trong bất kỳ handler nào.” | Đừng chờ đồng bộ trên I/O event loop của channel |
| “Server closeFuture hoàn tất nghĩa là mọi client đã đóng.” | Listener và accepted child có vòng đời khác nhau |
| “`channelInactive()` và `channelUnregistered()` là một sự kiện.” | Inactive phản ánh trạng thái active; unregistered phản ánh việc rời event loop |
| “TCP client im lặng thì closeFuture phải hoàn tất ngay.” | Peer chết âm thầm có thể chưa được TCP phát hiện |
| “`IdleStateHandler` tự đóng client khi idle.” | Nó phát idle event; ứng dụng quyết định phản ứng |
| “`CLOSE` và `CLOSE_ON_FAILURE` như nhau.” | CLOSE đóng khi write hoàn tất; CLOSE_ON_FAILURE chỉ đóng khi thất bại |
| “Viết xong response và đóng nghĩa là client đã xử lý.” | Future ghi không xác nhận xử lý của peer |
| “Đóng channel tự release mọi ByteBuf giữ ở worker.” | Buffer do ứng dụng retain vẫn cần release đúng ownership |
| “`EmbeddedChannel` đủ kiểm thử mất mạng và TLS close_notify.” | Cần integration test trên socket/TLS thật cho hành vi transport |
| “UDP channel closeFuture báo khi một thiết bị ngừng gửi.” | Nó báo chính UDP channel đóng, không phải từng peer |

## 15. Bài tập tình huống

**Tình huống 1.** Server gọi `channel.closeFuture().addListener(...)` để theo dõi client, nhưng không bao giờ gọi `close()`. Một client vẫn gửi request đều đặn.

**Kết luận:** listener sẽ tiếp tục chờ tới khi channel thật sự đóng. Việc gắn listener không can thiệp kết nối.

**Tình huống 2.** Server trả `PONG\n` bằng `ctx.writeAndFlush(response).addListener(CLOSE)`. Client muốn gửi nhiều `PING` trên cùng TCP connection.

**Vấn đề:** mỗi lần phản hồi sẽ đóng channel. Nếu giao thức cần kết nối lâu dài, dùng ghi thông thường và chỉ `CLOSE_ON_FAILURE` nếu muốn đóng khi ghi lỗi.

**Tình huống 3.** Khi đóng listening channel vì rolling deployment, một số client vẫn đang gửi dữ liệu. Vì sao?

**Giải thích:** server channel không phải các child channel. Cần thêm quy trình drain/close riêng cho accepted connections.

**Tình huống 4.** Thiết bị IoT rút điện, không gửi FIN/RST; server không có idle timeout. Sau 10 giây, `isActive()` vẫn true.

**Giải thích:** TCP chưa phát hiện peer đã biến mất. Sử dụng heartbeat/idle policy, deadline ứng dụng và, nếu phù hợp, TCP keepalive. Không dựa vào closeFuture làm bộ dò mất mạng tức thì.

**Tình huống 5.** Listener closeFuture giảm active connection gauge, còn `channelInactive()` cũng giảm gauge tương ứng.

**Vấn đề:** đếm hai lần. Phải chọn một cơ chế accounting hoặc bảo vệ cleanup idempotent.

**Tình huống 6.** Worker nhận `ByteBuf.retain()` rồi channel đóng trước khi worker xử lý xong. Ai release bộ đệm?

**Trả lời:** bên sở hữu reference đã retain phải release khi kết thúc/hủy công việc; closeFuture không thay thế việc đó.

**Tình huống 7.** Một server UDP bind cổng 9999 nhận datagram từ hai thiết bị. Thiết bị A ngừng gửi; `NioDatagramChannel.closeFuture()` có hoàn tất không?

**Không.** Channel UDP vẫn mở để nhận từ B; cần timeout/session logic theo peer nếu muốn theo dõi trạng thái thiết bị.

### Checklist triển khai

- [ ] Phân biệt future thao tác `close()` với future vòng đời `closeFuture()`.
- [ ] Biết server listener và từng child channel phải được theo dõi riêng.
- [ ] Gắn listener ngắn, không block event loop; dùng `channelInactive()` để cleanup trong pipeline.
- [ ] Gửi response cuối bằng `writeAndFlush(...).addListener(CLOSE)` khi giao thức yêu cầu đóng sau phản hồi.
- [ ] Không tự động đóng mọi connection chỉ vì một lần xử lý request hoàn tất.
- [ ] Dùng idle/heartbeat để phát hiện peer im lặng theo SLA thay vì chờ closeFuture vô hạn.
- [ ] Dọn session, timer, pending task và `ByteBuf` đúng ownership, tránh double cleanup.
- [ ] Có quy trình ngừng accept, drain, close children rồi shutdown EventLoopGroup.
- [ ] Có kiểm thử `EmbeddedChannel` cho logic callback và socket thật cho FIN/RST, timeout, TLS.
- [ ] Ghi số active/closed connections và nguyên nhân đóng ở nơi thống nhất.

**Ghi nhớ:** `close()` **yêu cầu đóng**, `closeFuture()` **thông báo khi channel đã đóng**, còn `channelInactive()` là **sự kiện lifecycle trong pipeline**. Ba công cụ bổ sung cho nhau. Để theo dõi kết thúc kết nối đúng trong Netty, phải phân biệt server/child channel, tránh blocking event loop, có chính sách idle/timeout và dọn tài nguyên theo ownership; khi shutdown còn phải quyết định cách xử lý các request chưa hoàn thành thay vì chỉ chờ một future.
