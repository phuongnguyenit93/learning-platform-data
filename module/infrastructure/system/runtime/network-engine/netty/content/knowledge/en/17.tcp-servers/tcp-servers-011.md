# Dừng tiếp nhận rồi xử lý các kết nối đang hoạt động

Khi triển khai phiên bản TCP server mới hoặc nhận tín hiệu dừng tiến trình, một lệnh `System.exit()` hay `EventLoopGroup.shutdownGracefully()` gọi ngay lập tức có thể làm mất phản hồi đang ghi, hủy tác vụ đang chạy và khiến client gặp lỗi bất ngờ. **Graceful shutdown** là quá trình có chủ đích: **ngừng nhận connection mới, từ chối công việc mới trên các connection cũ, cho công việc đã nhận hoàn tất trong giới hạn thời gian, rồi đóng các Channel còn lại và giải phóng tài nguyên**.

Netty không tự hiểu thế nào là “một request đã xử lý xong” đối với giao thức tự thiết kế. `Channel.close()` biết đóng kênh truyền; `ServerChannel.close()` biết ngừng lắng nghe; `EventLoopGroup.shutdownGracefully()` biết kết thúc event executor. Nhưng việc xác định request nào đã được chấp nhận, một phản hồi đã được xếp vào outbound pipeline hay một tác vụ backend còn chạy là **trách nhiệm của ứng dụng**.

Bài thuộc chương **TCP server** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng tới xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Nội dung tập trung vào **dừng tiếp nhận rồi xử lý các kết nối đang hoạt động** bằng một quy trình có deadline, quan sát được và có đường cleanup.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **listener/server Channel** và các **child Channels** đã accept.
2. Giải thích vì sao đóng listener không đồng nghĩa đóng ngay các client connection.
3. Thiết kế shutdown theo các trạng thái `RUNNING → QUIESCING → DRAINING → FORCING → STOPPED`.
4. Định nghĩa **in-flight request** và ranh giới chấp nhận công việc mới trong một protocol cụ thể.
5. Theo dõi active Channels bằng `ChannelGroup` và xử lý race khi client kết nối đúng lúc shutdown.
6. Cho các request đã được chấp nhận hoàn tất, gửi phản hồi theo đúng thứ tự, sau đó đóng Channel.
7. Hiểu khác biệt giữa `writeAndFlush`, `ChannelFuture`, `closeFuture` và application-level ACK.
8. Áp dụng **grace period**, deadline và bước cưỡng chế đóng connection còn treo.
9. Không chặn `EventLoop` khi chờ futures, task backend hoặc đóng nhóm executor.
10. Thu hồi `ByteBuf`, queue, timer và công việc bất đồng bộ khi bị cancel/timeout.
11. Viết test `EmbeddedChannel` cho drain không có request, drain khi có in-flight task và từ chối request mới.
12. Phối hợp Netty shutdown với SIGTERM, readiness và thời gian dừng của môi trường triển khai.

**Tiền đề:** `ServerBootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ChannelFuture`, `ByteBuf`/reference counting, TCP stream và event-loop confinement. Các ví dụ minh họa Netty 4.x và Java 11+; test dùng JUnit 5.

## 2. Hai loại Channel và hai thao tác đóng khác nhau

Một server Netty TCP điển hình gồm:

- **Server Channel (listener/parent)** được tạo bởi `ServerBootstrap.bind(...)`: quản lý socket đang lắng nghe địa chỉ/port.
- **Child Channel** được tạo cho từng client được accept: có pipeline riêng, kết nối TCP riêng và được gán cho một worker `EventLoop`.

~~~mermaid
flowchart TD
    ClientA["Client A"] --> Listener["Server Channel<br/>bind / listen / accept"]
    ClientB["Client B"] --> Listener
    Listener --> A["Child Channel A<br/>đang xử lý WORK"]
    Listener --> B["Child Channel B<br/>đang idle"]
    A --> WorkerA["Worker EventLoop"]
    B --> WorkerB["Worker EventLoop"]
~~~

Phân biệt chính xác các thao tác:

| Thao tác | Ảnh hưởng | Không bảo đảm |
| --- | --- | --- |
| `serverChannel.close()` | Đóng listener, ngừng nhận kết nối TCP mới qua socket lắng nghe đó | Không đợi request đã accept hoàn tất |
| `childChannel.close()` | Đóng một TCP connection đang hoạt động | Không tự hiểu request nào còn cần xử lý |
| `ChannelGroup.close()` | Yêu cầu đóng các Channel thuộc group | Không tự drain backend/in-flight tasks |
| `EventLoopGroup.shutdownGracefully()` | Bắt đầu chấm dứt executor/event loops | Không tự quản lý business-level draining |
| `serverChannel.closeFuture()` | Theo dõi khi **listener** đóng | Không đồng nghĩa **mọi child** đã đóng |
| `childChannel.closeFuture()` | Theo dõi khi một child đóng | Không chứng minh client đã xử lý phản hồi cuối |

**Cốt lõi:** Muốn ngừng accept nhưng cho client hiện tại tiếp tục, trước hết **đóng listener**, không gọi `ChannelGroup.close()` cho toàn bộ child connections ngay lúc đó.

### 2.1. Vì sao đóng listener trước?

Nếu tiếp tục mở listener trong lúc đang cố đợi các client cũ, lượng connection mới có thể tiếp tục tăng. Hệ thống không bao giờ đạt trạng thái “hết việc”. Đóng listener là bước cô lập nguồn công việc mới ở tầng TCP; sau đó còn phải xử lý **công việc mới trên các connection đã tồn tại**.

### 2.2. Đã đóng listener vẫn có thể có race với accept

Một socket có thể được accept ngay trước khi listener thực sự đóng, trong khi việc đăng ký child Channel vào worker EventLoop còn đang được xếp lịch. Do đó:

- Đặt **global shutdown flag** trước khi đóng listener.
- Kiểm tra flag khi child Channel được kích hoạt.
- Mọi child được chấp nhận đúng lúc shutdown phải bị từ chối/đóng theo policy.
- Không giả định “listener close future hoàn tất” nghĩa là mọi task đăng ký child đã từng được enqueue đều biến mất.

## 3. Shutdown là một state machine, không phải một lệnh duy nhất

Một mô hình thực dụng:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> QUIESCING: stop requested
    QUIESCING --> DRAINING: listener closed
    DRAINING --> STOPPED: all child channels closed
    DRAINING --> FORCING: grace deadline exceeded
    FORCING --> STOPPED: force close / executor shutdown
~~~

| Trạng thái | Listener | Child connections | Request mới | Request đã nhận |
| --- | --- | --- | --- | --- |
| `RUNNING` | Mở | Bình thường | Chấp nhận | Xử lý |
| `QUIESCING` | Đang đóng | Còn sống | Từ chối theo flag | Tiếp tục |
| `DRAINING` | Đã đóng | Chờ kết thúc | Không nhận thêm | Hoàn tất trong deadline |
| `FORCING` | Đã đóng | Cưỡng chế đóng phần còn lại | Không nhận | Cancel/fail/cleanup |
| `STOPPED` | Đóng | Đã đóng | Không nhận | Không còn tài nguyên sở hữu |

**Ranh giới quan trọng:** Một request được gọi là *in-flight* khi server đã nhận trách nhiệm xử lý nó theo giao thức, ví dụ đã parse xong frame, kiểm tra đủ điều kiện và đưa vào hàng xử lý. Bytes đang nằm trên socket hoặc một frame chưa đủ **không mặc nhiên là một request được chấp nhận**.

### 3.1. Chính sách tối thiểu nên được công bố

Ví dụ với line protocol:

- `WORK\r\n` được nhận **trước** shutdown flag: được hoàn tất hoặc báo thất bại có kiểm soát.
- `WORK\r\n` nhận **sau** shutdown flag: không nhận thêm; có thể gửi `SERVER_DRAINING\r\n` hoặc đóng theo policy.
- Server gửi `BYE\r\n` trước khi đóng connection sau khi hoàn tất các request đã nhận.
- Nếu quá deadline, server có quyền đóng connection dù còn công việc.
- Client phải hỗ trợ reconnect và retry an toàn khi connection đóng.

Đây là **giao thức ứng dụng minh họa**, không phải message Netty tự phát sẵn.

## 4. Hai tầng ngừng nhận công việc

Để shutdown thực sự có giới hạn, cần xử lý cả hai nguồn tạo công việc.

### 4.1. Tầng transport: ngừng accept socket mới

~~~java
ChannelFuture listenerClosed = serverChannel.close();

listenerClosed.addListener(future -> {
    if (future.isSuccess()) {
        // Listener đã đóng theo transport contract.
    } else {
        // Ghi metric/log nguyên nhân và kích hoạt phương án xử lý.
    }
});
~~~

`close()` trả về `ChannelFuture`, không cần chờ blocking trên EventLoop. Từ một **shutdown thread ngoài EventLoop**, có thể dùng `serverChannel.close().sync()` nếu cần trình tự đồng bộ.

### 4.2. Tầng ứng dụng: không nhận request mới trên child cũ

Một kết nối TCP được giữ mở có thể gửi thêm hàng nghìn request. Đóng listener không ngăn được điều này. Handler phải kiểm tra trạng thái `draining`/`stopping` **trước khi nhận trách nhiệm xử lý message mới**.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String command) {

    if (serverStopping.get() && !draining) {
        beginDrain(ctx);
    }

    if (draining) {
        // Không tạo thêm business task.
        // Đã hoặc sẽ báo SERVER_DRAINING cho peer.
        return;
    }

    acceptAndProcess(command);
}
~~~

`acceptAndProcess` là phương thức nghiệp vụ giả định. Policy này **không bảo đảm mọi request đã được peer gửi trước lúc shutdown đều được xử lý**. Phải định nghĩa rõ ranh giới chấp nhận ở server; các request chưa được server accept có thể cần client retry.

## 5. Theo dõi active child Channels bằng ChannelGroup

Netty `ChannelGroup` gom các Channel để theo dõi và thực hiện thao tác nhóm. `DefaultChannelGroup` có thể dùng để lưu các child Channels đang hoạt động:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

final ChannelGroup activeClients =
    new DefaultChannelGroup(
        "tcp-active-clients",
        GlobalEventExecutor.INSTANCE);
~~~

Đăng ký trong `ChannelInitializer` của mỗi child:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    activeClients.add(ch);

    ch.pipeline()
        .addLast("frame", new LineBasedFrameDecoder(1024))
        .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
        .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
        .addLast("business", new SessionHandler(...));
}
~~~

`ChannelGroup` có thể tự loại các Channel đã đóng theo cơ chế của nó. Tuy nhiên cần lưu ý:

- `ChannelGroup.size()` đo số Channel trong group tại một thời điểm, không phải số **request in-flight**.
- `ChannelGroup.close()` **đóng** các thành viên, nên dùng ở bước force, không dùng để bắt đầu drain.
- `ChannelGroup.newCloseFuture()` theo dõi việc đóng các Channel thuộc nhóm được ghi nhận tại thời điểm tạo future; nó không tự biến thành promise cho mọi child có thể được thêm vào tương lai.
- Kết hợp flag trong child initialization/channelActive để xử lý accepted-connection race trong lúc listener đóng.
- Nếu có **nhiều listener/port**, phải đóng tất cả listener trước khi cho rằng đã ngừng accept.

### 5.1. Vì sao không đếm active Channels bằng một int bình thường?

Các child Channel có thể thuộc nhiều EventLoop. Một biến `int active` được cộng/trừ ở các thread khác nhau có race. Có thể dùng `AtomicInteger`, metrics thread-safe hoặc `ChannelGroup.size()` tùy nhu cầu. Nhưng dù đếm thế nào, số connection vẫn **khác** số request đã được chấp nhận.

## 6. Drain connection: hoàn tất việc cũ, từ chối việc mới

Một child có thể đang xử lý nhiều request bất đồng bộ. Cần theo dõi **số công việc đã nhận nhưng chưa hoàn tất**:

~~~text
connection state:
  draining = false
  inFlight = 0
  closeQueued = false

On accepted WORK:
  inFlight++

On finished WORK:
  enqueue response
  inFlight--
  if draining && inFlight == 0:
      enqueue BYE
      close after BYE write completes

On beginDrain:
  draining = true
  enqueue SERVER_DRAINING
  if inFlight == 0:
      enqueue BYE
      close after write
~~~

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP server
    participant W as Async work
    C->>S: WORK
    S->>W: Start WORK, inFlight=1
    Note over S: Shutdown bắt đầu
    S->>S: Đóng listener / set draining
    S->>C: SERVER_DRAINING
    W-->>S: WORK_DONE
    S->>C: WORK_DONE
    S->>S: inFlight=0
    S->>C: BYE
    S->>S: close Child Channel
~~~

### 6.1. In-flight và write completion khác nhau

Nếu giảm `inFlight` ngay sau khi **enqueue response** chứ chưa đợi write future thành công, vẫn có thể an toàn về **thứ tự gửi** nếu:

1. Mọi write trên cùng Channel được đưa vào pipeline theo đúng thứ tự.
2. `BYE` được enqueue **sau** các response của request đã nhận.
3. Chỉ đóng Channel khi **future của BYE** hoàn tất.

Nhưng điều đó chỉ bảo đảm sequencing của outbound pipeline theo Netty, **không phải client đã xử lý mọi response**. Nếu cần xác nhận end-to-end, phải có protocol-level ACK và timeout tương ứng.

### 6.2. Đừng đóng ngay khi có in-flight task

Sai:

~~~java
serverChannel.close();
for (Channel client : activeClients) {
    client.close(); // Đóng ngay cả khi response chưa được gửi.
}
~~~

Đây là **forced shutdown**, không phải graceful drain. Phương án đúng có giai đoạn chờ hữu hạn và chỉ force sau deadline.

## 7. Ví dụ TCP server hỗ trợ graceful shutdown

Ví dụ sau triển khai một line protocol tối giản:

- Khi client kết nối: server gửi `WELCOME\r\n`.
- `PING\r\n`: server trả `PONG\r\n` ngay.
- `WORK\r\n`: tạo công việc giả lập bất đồng bộ, trả `WORK_DONE\r\n` khi hoàn tất.
- `QUIT\r\n`: ngừng nhận lệnh mới trên Channel đó, chờ công việc cũ, gửi `BYE\r\n` rồi đóng.
- Khi server shutdown: listener đóng, mỗi child được thông báo `SERVER_DRAINING\r\n`; request mới bị bỏ qua, request đã nhận vẫn được hoàn tất trong grace period.
- Khi hết grace period: còn child nào chưa đóng sẽ bị cưỡng chế đóng.

**Giả định:** Đây là ứng dụng demo chạy ở `127.0.0.1:9000`, không phải triển khai load balancer/protocol production hoàn chỉnh. Delay trong `WORK` là task được schedule **không chặn EventLoop**, không phải truy vấn DB thật.

### 7.1. Mã Java đầy đủ

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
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
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainableTcpServer {
    private final AtomicBoolean stopping = new AtomicBoolean();

    private final EventLoopGroup bossGroup =
        new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup =
        new NioEventLoopGroup();

    private final ChannelGroup clients =
        new DefaultChannelGroup(
            "active-tcp-clients", GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start() throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    clients.add(ch);

                    ch.pipeline()
                        .addLast("line",
                            new LineBasedFrameDecoder(
                                1024, true, true))
                        .addLast("textDecoder",
                            new StringDecoder(
                                StandardCharsets.UTF_8))
                        .addLast("textEncoder",
                            new StringEncoder(
                                StandardCharsets.UTF_8))
                        .addLast("session",
                            new SessionHandler(stopping, ctx -> {
                                // Demo: kết quả bất đồng bộ sau 750ms.
                                // Không có blocking sleep trên EventLoop.
                                CompletableFuture<String> future =
                                    new CompletableFuture<>();

                                ctx.executor().schedule(
                                    () -> future.complete("WORK_DONE"),
                                    750,
                                    TimeUnit.MILLISECONDS);
                                return future;
                            }));
                }
            });

        serverChannel = bootstrap
            .bind("127.0.0.1", 9000)
            .sync() // Chỉ chờ trên thread khởi động, KHÔNG EventLoop.
            .channel();

        System.out.println(
            "Server listening at 127.0.0.1:9000");
    }

    /**
     * Chỉ gọi từ một shutdown thread NGOÀI EventLoop.
     * Grace period là thời gian chờ child channels tự drain.
     */
    public void stopGracefully(Duration grace)
            throws InterruptedException {

        // Tránh hai lời gọi shutdown cùng bắt đầu.
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        try {
            // Bước 1: chặn nguồn connection mới.
            if (serverChannel != null) {
                serverChannel.close().sync();
            }

            // Bước 2: bắt đầu drain child channels hiện có.
            for (Channel ch : clients) {
                ch.eventLoop().execute(() -> {
                    ChannelHandlerContext ctx =
                        ch.pipeline().context(SessionHandler.class);

                    if (ctx == null) {
                        ch.close();
                        return;
                    }

                    SessionHandler session =
                        (SessionHandler) ctx.handler();
                    session.beginDrain(ctx);
                });
            }

            // Bước 3: chờ các child tự đóng trong grace period.
            long millis = Math.max(0L, grace.toMillis());

            boolean drained =
                clients.newCloseFuture().await(millis);

            // Bước 4: hết hạn thì force close các child còn lại.
            if (!drained) {
                System.err.println(
                    "Drain deadline reached; forcing close");
                clients.close().await();
            }
        } finally {
            // Đảm bảo ngừng nhận và close các child khi có lỗi.
            clients.close();

            // Bước 5: kết thúc EventLoopGroup sau Channel cleanup.
            bossGroup.shutdownGracefully(
                0, 5, TimeUnit.SECONDS).sync();
            workerGroup.shutdownGracefully(
                0, 5, TimeUnit.SECONDS).sync();
        }
    }

    @FunctionalInterface
    interface WorkHandler {
        CompletionStage<String> start(ChannelHandlerContext ctx);
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {

        private final AtomicBoolean serverStopping;
        private final WorkHandler workHandler;

        // Chỉ truy cập các field này từ EventLoop của Channel.
        private boolean draining;
        private boolean closeQueued;
        private int inFlight;

        SessionHandler(
                AtomicBoolean serverStopping,
                WorkHandler workHandler) {
            this.serverStopping = serverStopping;
            this.workHandler = workHandler;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            if (serverStopping.get()) {
                // Accepted ngay sát shutdown: không nhận session mới.
                ctx.close();
                return;
            }

            ctx.writeAndFlush("WELCOME\r\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {

            // Flag global được bật trước khi listener đóng.
            if (serverStopping.get() && !draining) {
                beginDrain(ctx);
            }

            if (draining) {
                // Không chấp nhận thêm yêu cầu nghiệp vụ.
                return;
            }

            String normalized = command.trim();

            switch (normalized) {
                case "PING":
                    ctx.writeAndFlush("PONG\r\n")
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                    break;

                case "WORK":
                    startWork(ctx);
                    break;

                case "QUIT":
                    draining = true;
                    closeWhenDrained(ctx);
                    break;

                default:
                    ctx.writeAndFlush("ERR unknown command\r\n")
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        void beginDrain(ChannelHandlerContext ctx) {
            // Gọi trên EventLoop của Channel.
            if (draining || !ctx.channel().isActive()) {
                return;
            }

            draining = true;

            ctx.writeAndFlush("SERVER_DRAINING\r\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            closeWhenDrained(ctx);
        }

        private void startWork(ChannelHandlerContext ctx) {
            inFlight++;

            final CompletionStage<String> stage;
            try {
                stage = workHandler.start(ctx);
                if (stage == null) {
                    throw new IllegalStateException("Null work stage");
                }
            } catch (RuntimeException error) {
                inFlight--;
                ctx.writeAndFlush("ERR work\r\n")
                    .addListener(
                        ChannelFutureListener.CLOSE_ON_FAILURE);
                closeWhenDrained(ctx);
                return;
            }

            stage.whenComplete((reply, error) -> {
                Runnable finishOnEventLoop = () -> {
                    try {
                        if (ctx.channel().isActive()) {
                            String response =
                                error == null ? reply : "ERR work";

                            ctx.writeAndFlush(response + "\r\n")
                                .addListener(
                                    ChannelFutureListener
                                        .CLOSE_ON_FAILURE);
                        }
                    } finally {
                        inFlight--;
                        closeWhenDrained(ctx);
                    }
                };

                if (ctx.executor().inEventLoop()) {
                    finishOnEventLoop.run();
                } else {
                    ctx.executor().execute(finishOnEventLoop);
                }
            });
        }

        private void closeWhenDrained(ChannelHandlerContext ctx) {
            if (!draining || closeQueued || inFlight != 0) {
                return;
            }

            closeQueued = true;

            // Các response đã được enqueue trước BYE;
            // đóng khi write future của BYE hoàn tất.
            ctx.writeAndFlush("BYE\r\n")
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Trong production: metrics + log có giới hạn,
            // không log payload/secret.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        DrainableTcpServer server = new DrainableTcpServer();

        try {
            server.start();

            System.out.println(
                "Press Enter on MAIN thread to drain and stop...");
            System.in.read(); // Demo: block MAIN, không block EventLoop.
        } finally {
            server.stopGracefully(Duration.ofSeconds(10));
        }
    }
}
~~~

### 7.2. Điểm cần hiểu trong ví dụ

- `stopping.compareAndSet(false,true)` là ranh giới toàn cục: từ thời điểm này server từ chối nhận thêm công việc mới.
- `serverChannel.close().sync()` chỉ chạy trên **thread gọi stop** (main demo); **không gọi từ EventLoop**.
- `clients.add(ch)` theo dõi child đã accept.
- `channelActive` kiểm tra shutdown flag để đóng child mới đến đúng lúc race.
- Mỗi child có **SessionHandler instance riêng**, nên `draining` và `inFlight` không bị chia sẻ giữa Channel.
- `WORK` mô phỏng tác vụ bất đồng bộ bằng scheduler; không dùng `Thread.sleep`.
- `CompletionStage` có thể hoàn tất trên thread khác; callback cập nhật `inFlight` được đưa về EventLoop.
- `beginDrain` thông báo và ngừng nhận lệnh mới.
- `closeWhenDrained` chỉ enqueue `BYE` khi không còn công việc đã nhận.
- `ChannelFutureListener.CLOSE` đóng Channel sau khi write của `BYE` hoàn tất theo Netty.
- `ChannelGroup.newCloseFuture()` cho shutdown thread chờ các child trong group đóng.
- Hết deadline, `clients.close()` cưỡng chế đóng những Channel chưa tự drain.
- Cuối cùng, shutdown boss/worker EventLoopGroups.

### 7.3. Trách nhiệm chưa được triển khai trong demo

Demo không đại diện đầy đủ cho một service production:

- Không có database call/HTTP backend thật; `WORK` chỉ dùng scheduler để giữ ví dụ không blocking.
- Không có bounded executor hoặc giới hạn tổng số WORK in-flight, nên cần bổ sung quota khi phát triển thành server chịu tải.
- Không có auth/TLS, structured logging hay request ID.
- Không có công cụ hủy một tác vụ backend đang chạy thật. Khi forced close, phải có cancellation và cleanup riêng nếu task giữ tài nguyên.
- Không có cơ chế application ACK xác nhận client đã xử lý response cuối.
- Không có listener readiness/termination signal của orchestrator.
- `ChannelGroup.newCloseFuture()` theo dõi một tập Channel tại thời điểm tạo; production cần kiểm soát chặt accepted-connection races và mọi listener khác.

Ví dụ nhằm minh họa **trình tự shutdown và ownership**, không nên copy nguyên xi vào production mà bỏ qua những điều kiện trên.

## 8. Thử nghiệm bằng TCP client

Chạy server trong terminal rồi mở TCP client (ví dụ một chương trình socket nhỏ hoặc công cụ tương đương):

~~~text
Client kết nối:
  server -> WELCOME

Client gửi:
  PING

Server trả:
  PONG

Client gửi:
  WORK

Main console yêu cầu shutdown trong lúc WORK chưa hoàn tất:
  server -> SERVER_DRAINING

WORK hoàn tất:
  server -> WORK_DONE
  server -> BYE
  server đóng connection
~~~

Đây là trình tự mong muốn. Nếu không có WORK in-flight khi shutdown, server có thể gửi `SERVER_DRAINING` rồi `BYE` ngay.

### 8.1. Điều gì xảy ra nếu client tiếp tục gửi request?

Sau shutdown flag, `channelRead0` kích hoạt `beginDrain` rồi không tạo thêm business work. Trong demo, các command gửi sau điểm chuyển trạng thái bị bỏ qua (client đã hoặc sẽ nhận `SERVER_DRAINING`). Một protocol thực tế có thể trả `REJECTED\r\n` cho từng request mới, nhưng cần giới hạn phản hồi để tránh log/network amplification và giữ **thứ tự response**.

### 8.2. Điều gì xảy ra nếu client không đọc response?

Connection có thể tiếp tục giữ outbound bytes. Nếu write của `BYE` không hoàn tất trước deadline, shutdown thread sẽ force close. Vì vậy deadline là **giới hạn tối đa của thời gian chờ graceful drain**, không phải lời hứa mọi client sẽ nhận được toàn bộ response.

## 9. ChannelFuture, closeFuture và các điều kiện hoàn tất

### 9.1. Các loại Future thường gặp

| Future | Thời điểm hoàn tất | Không có nghĩa |
| --- | --- | --- |
| `serverChannel.close()` future | Listener đã đóng | Mọi child đã đóng |
| `serverChannel.closeFuture()` | Listener lifecycle kết thúc | Không còn backend task |
| `child.writeAndFlush(msg)` future | Write hoàn tất theo transport/pipeline | Client đã parse message |
| `child.closeFuture()` | TCP Channel đã đóng | Business transaction đã commit |
| `clients.newCloseFuture()` | Các Channel trong snapshot group đã đóng | Không có task/queue ngoài Netty |
| `EventLoopGroup.terminationFuture()` | EventLoopGroup đã kết thúc | Hệ thống bên ngoài không còn resource |

### 9.2. Gọi sync hoặc await ở đâu?

Được phép chờ trên thread khởi động/shutdown **ngoài EventLoop**:

~~~java
serverChannel.close().sync();
boolean drained = clients.newCloseFuture().await(10_000);
~~~

Không được gọi các phương thức blocking đó trong:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // SAI: chặn EventLoop đang phục vụ nhiều Channel.
    ctx.channel().closeFuture().sync();
}
~~~

Thay thế bằng listener hoặc callback bất đồng bộ:

~~~java
ctx.channel().closeFuture().addListener(future -> {
    // Ghi nhận connection đã đóng; callback phải nhẹ.
});
~~~

**Chặn EventLoop trong shutdown cũng nguy hiểm như chặn EventLoop khi xử lý request.** Nó có thể ngăn chính các future mà code đang chờ được hoàn tất.

## 10. Deadline, forced close và khả năng hủy tác vụ

Graceful shutdown phải có deadline; nếu không, một client hoặc backend bị treo có thể giữ tiến trình mãi.

~~~text
t0       t1                      t_deadline
|--------|---------------------------|
stop     listener closed
requested|
         |---- drain accepted work ----|
                                      |
                                      +---- force close remaining
                                      +---- cancel/cleanup outstanding
                                      +---- stop executors
~~~

### 10.1. Chọn grace period

Grace period nên dựa trên:

- p99 thời gian thực hiện request đã chấp nhận.
- Khả năng phản hồi của backend và timeout tối đa.
- Tổng số in-flight requests và quota.
- Tốc độ client nhận response.
- Timeout tổng của orchestrator, load balancer và shutdown hook.
- Thời gian cần cho close group, flush, release resources và process exit.

Ví dụ nếu orchestrator cưỡng chế kill sau 30 giây, không nên dành đủ 30 giây chỉ cho request drain: cần chừa **ngân sách** cho force close và giải phóng tài nguyên. Không xem `shutdownGracefully(timeout)` là hard real-time deadline; actual shutdown có thể chậm hơn do blocking code hoặc vấn đề runtime.

### 10.2. Task đã enqueue nhưng chưa chạy

Nếu backend dùng bounded executor thay cho scheduler demo:

- Không nhận thêm task sau shutdown flag.
- Task đã chạy có thể được cho hoàn tất trong grace period.
- Task còn trong queue có thể được hoàn tất, từ chối hoặc hủy theo policy.
- Nếu một task đã `retain()` ByteBuf và bị hủy **trước khi chạy**, `finally` trong Runnable không chạy. Phải có cleanup từ cancellation/queue-drain path.
- Cancellation có thể không dừng I/O hoặc side effect đã bắt đầu. Với ghi DB, cần idempotency key, transaction boundaries và retry policy rõ ràng.

**Force close socket không tự cancel query DB, HTTP call hoặc task đang chạy ở executor riêng.** Phải phối hợp lifecycle của các thành phần đó.

## 11. Tính idempotent và xử lý shutdown nhiều lần

Trong production, shutdown có thể được kích hoạt từ SIGTERM, admin API, health controller hoặc một lỗi hệ thống. Hai nguồn có thể gọi stop cùng lúc.

~~~java
private final AtomicBoolean stopping = new AtomicBoolean();

public void requestStop() {
    if (!stopping.compareAndSet(false, true)) {
        return; // Đã bắt đầu shutdown.
    }
    // Bắt đầu quiesce/drain.
}
~~~

Cờ nguyên tử bảo đảm chỉ một thread khởi động quy trình. Nhưng **idempotent không đồng nghĩa caller thứ hai đã chờ shutdown kết thúc**. Nếu API cần trả kết quả cho nhiều caller, có thể lưu một `CompletableFuture<Void> stopFuture`, để mọi caller cùng quan sát. Không chỉ trả `void` rồi báo “đã dừng hoàn toàn” khi quy trình còn đang chạy.

### 11.1. Không tạo deadlock ở listener

Nếu close listener callback chạy trên boss EventLoop rồi gọi `workers.terminationFuture().sync()`, bạn có thể chặn boss loop. Nếu một worker callback lại cần boss loop, cả hệ thống có thể mắc kẹt. Điều phối shutdown từ thread ngoài EventLoop hoặc dùng chuỗi futures bất đồng bộ.

## 12. Backpressure trong giai đoạn draining

Khi draining, server có thể nhận được nhiều phản hồi của công việc cũ. Những ByteBuf outbound vẫn phải nằm trong queue đến khi socket gửi được.

| Công cụ | Vai trò |
| --- | --- |
| `Channel.isWritable()` | Tín hiệu có/không thể ghi thêm hiệu quả theo outbound watermarks |
| `channelWritabilityChanged` | Event để giảm/tăng tốc producer |
| `WriteBufferWaterMark` | Ngưỡng bytes pending outbound |
| Bounded request queue | Giới hạn memory và số task trước khi accept work |
| In-flight counter | Phân biệt còn công việc đã nhận với client idle |
| Drain deadline | Tránh treo shutdown vì client đọc chậm |

Đừng chờ trong vòng `while (!channel.isWritable())` trên EventLoop. Dùng event/promise để phản ứng khi khả năng ghi thay đổi. Trong drain, có thể ưu tiên các response đã chấp nhận và chặn producer tạo request mới.

### 12.1. Tạm dừng đọc có đủ không?

`AUTO_READ=false` có thể tạm ngừng đọc thêm inbound bytes, nhưng không tự ngăn các frame đã nằm trong cumulation hoặc command đã parse tiếp tục chạy. Shutdown flag phải được kiểm tra ở tầng **business acceptance**. Nếu cần đọc thêm để giải phóng protocol state, phải có đường `read()` hoặc timeout; không bật/tắt AUTO_READ mà không thiết kế resume.

## 13. Trường hợp TLS và giao thức multiplexing

### 13.1. TCP/TLS

Với TLS, `SslHandler` nằm gần HEAD; application data đi qua TLS trước khi tới socket. Khi graceful shutdown:

- Ngừng accept TCP mới ở listener.
- Không chấp nhận application request mới trên các Channel đang tồn tại.
- Đợi request cũ hoàn tất rồi enqueue response và thông báo đóng theo protocol.
- Đóng Channel/cho TLS thực hiện close_notify theo khả năng và cấu hình `SslHandler`.
- Giới hạn thời gian chờ, không đợi peer gửi TLS close_notify vô hạn.
- Đừng kết luận `ChannelFuture` của plaintext response tương đương client đã nhận và xử lý.

Nếu Channel mới được accept nhưng TLS handshake chưa xong khi shutdown bắt đầu, có thể đóng sớm theo policy thay vì cho một session mới bước vào application phase.

### 13.2. HTTP/2 và multiplexed protocols

Không dùng `SERVER_DRAINING\r\n` cho HTTP/2 hoặc những protocol không phải line-based. Với HTTP/2 có cơ chế **GOAWAY**, thông báo không nhận stream mới nhưng cho stream đã mở tiếp tục trong những điều kiện nhất định. Các giao thức có nhiều stream trên một TCP connection cần đếm và drain **stream/request**, không chỉ đếm child TCP Channels.

Với WebSocket, có close handshake riêng; với custom binary protocol nên định nghĩa frame `SERVER_DRAINING`/`GOAWAY`, sequence number và policy retry. TCP FIN/RST không mang đủ thông tin ứng dụng để thay các message đó.

## 14. Phối hợp với orchestrator và load balancer

Shutdown từ bên ngoài không chỉ là một phương thức Java. Trong Kubernetes hoặc môi trường tương tự, thường có một **termination grace period** trước khi tiến trình bị kill. Load balancer có thể vẫn chuyển một số connection hoặc request trong khoảng trễ cập nhật endpoint.

Một trình tự vận hành thường dùng:

~~~mermaid
flowchart TD
    Term["SIGTERM / deploy / admin stop"] --> Flag["Set stopping flag"]
    Flag --> Ready["Readiness = false"]
    Ready --> Listener["Close listener / stop accepting"]
    Listener --> Drain["Drain child channels / old requests"]
    Drain --> Deadline{"All complete before deadline?"}
    Deadline -->|"Yes"| Shutdown["Close groups / resources"]
    Deadline -->|"No"| Force["Force close remaining"]
    Force --> Shutdown
    Shutdown --> Done["Process exit"]
~~~

### 14.1. Readiness và liveness không giống nhau

- **Readiness**: có nên gửi request/connection mới đến instance này không. Khi bắt đầu quiesce, readiness nên chuyển false.
- **Liveness**: tiến trình có đang hoạt động đúng để tồn tại không. Không tự động chuyển liveness false chỉ vì đang drain; điều đó có thể dẫn đến kill sớm, phá graceful shutdown.
- **Listener close**: một cơ chế transport cụ thể, độc lập với việc load balancer đã ngừng route hay chưa.

Việc readiness=false có hiệu lực ngay lập tức đối với mọi proxy **không được bảo đảm**; luôn cần server-side shutdown flag để chặn công việc mới.

### 14.2. Đừng ngủ trong EventLoop để “đợi load balancer”

Nếu cần chờ một propagation window ở orchestration layer, hãy để shutdown coordinator hoặc main/shutdown thread xử lý; không gọi `Thread.sleep` trong `channelActive`, `channelRead` hay callback EventLoop. Tốt hơn là đóng nguồn accept và reject new work theo policy, rồi sử dụng deadlines rõ ràng.

## 15. Quan sát quá trình shutdown

Một server có thể ghi nhận:

| Metric/log | Vai trò |
| --- | --- |
| `shutdown_state` | RUNNING, QUIESCING, DRAINING, FORCING, STOPPED |
| `listener_open` | Đã ngừng accept hay chưa |
| `active_child_channels` | Bao nhiêu connection còn sống |
| `in_flight_requests` | Bao nhiêu request đã nhận chưa xong |
| `pending_outbound_bytes` | Những client chậm đang giữ dữ liệu |
| `drain_duration_ms` | Thời gian drain thực tế |
| `forced_close_count` | Số Channel bị force sau deadline |
| `request_rejected_during_drain` | Request đến sau quiesce |
| `backend_cancelled_count` | Số task bị hủy hoặc timeout |
| `ref_count_leak_warnings` | Dấu hiệu ownership cleanup lỗi |

Khi log, tránh payload, token, nội dung cá nhân và stack trace vô hạn. Ghi mốc chuyển trạng thái và tổng số lượng thay vì log một dòng cho từng byte hoặc mỗi connection dưới tải lớn.

### 15.1. Định nghĩa tiêu chí thành công

Ví dụ:

- Sau khi quiesce: không có request mới được *accept*.
- Sau khi listener close: socket không còn accept client mới.
- Trước deadline: những request đã nhận được response hoặc trạng thái lỗi rõ ràng theo policy.
- Sau deadline: mọi Channel còn mở bị force close.
- Sau shutdown groups: không còn task/timer/ByteBuf do ứng dụng sở hữu mà chưa cleanup.
- Tiến trình kết thúc trong ngân sách của orchestrator.

**Một lần chạy không có exception không chứng minh đã graceful.** Cần đo forced closes, số in-flight cuối kỳ và response completion.

## 16. Kiểm thử graceful drain bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra logic một child Channel mà không cần socket thật. Đối với request in-flight, dùng một `CompletableFuture` do test điều khiển thay vì `Thread.sleep`, vì thời điểm hoàn tất được quyết định rõ ràng.

### 16.1. Test tạo Channel và đọc outbound String dưới dạng ByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DrainableTcpServerTest {

    private static String readLine(EmbeddedChannel ch) {
        ByteBuf msg = ch.readOutbound();
        assertNotNull(msg);
        try {
            return msg.toString(StandardCharsets.UTF_8);
        } finally {
            msg.release();
        }
    }

    @Test
    void drainWithoutWorkSendsNoticeAndByeThenCloses() {
        AtomicBoolean stopping = new AtomicBoolean();
        DrainableTcpServer.SessionHandler handler =
            new DrainableTcpServer.SessionHandler(
                stopping,
                ctx -> CompletableFuture.completedFuture("WORK_DONE"));

        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            handler);

        try {
            assertEquals("WELCOME\r\n", readLine(ch));

            ChannelHandlerContext ctx =
                ch.pipeline().context(handler);

            handler.beginDrain(ctx);
            ch.runPendingTasks();

            assertEquals("SERVER_DRAINING\r\n", readLine(ch));
            assertEquals("BYE\r\n", readLine(ch));
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test này khẳng định:

1. Channel được khởi tạo và có greeting.
2. Khi không có in-flight work, `beginDrain` gửi notice rồi `BYE`.
3. `BYE` write future hoàn tất làm Channel đóng.
4. Test release từng outbound ByteBuf mình đã lấy qua `readOutbound`.

### 16.2. Test giữ connection sống khi còn công việc

~~~java
@Test
void drainWaitsForAcceptedWorkBeforeBye() {
    AtomicBoolean stopping = new AtomicBoolean();
    CompletableFuture<String> backend = new CompletableFuture<>();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping, ctx -> backend);

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));

        // WORK được accept trước khi stopping=true.
        assertFalse(ch.writeInbound("WORK"));

        ChannelHandlerContext ctx = ch.pipeline().context(handler);
        handler.beginDrain(ctx);
        ch.runPendingTasks();

        assertEquals("SERVER_DRAINING\r\n", readLine(ch));
        assertTrue(ch.isActive());   // WORK còn in-flight.
        assertNull(ch.readOutbound());

        // Test điều khiển thời điểm backend hoàn tất.
        backend.complete("WORK_DONE");
        ch.runPendingTasks();

        assertEquals("WORK_DONE\r\n", readLine(ch));
        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

Test này là bằng chứng ở **mức application pipeline** rằng shutdown không đóng connection ngay khi đang có request đã được nhận. Nó không đo thời gian TCP ACK từ client.

### 16.3. Test từ chối yêu cầu mới sau shutdown flag

~~~java
@Test
void requestArrivingAfterStopDoesNotStartBackendWork() {
    AtomicBoolean stopping = new AtomicBoolean();
    java.util.concurrent.atomic.AtomicInteger started =
        new java.util.concurrent.atomic.AtomicInteger();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping, ctx -> {
                started.incrementAndGet();
                return CompletableFuture.completedFuture("WORK_DONE");
            });

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));

        stopping.set(true);
        assertFalse(ch.writeInbound("WORK"));
        ch.runPendingTasks();

        assertEquals(0, started.get());
        assertEquals("SERVER_DRAINING\r\n", readLine(ch));
        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

Trong các ví dụ, `writeInbound("WORK")` trả `false` vì handler đã tiêu thụ String và không phát inbound message nào cho queue test. Điều đó **không có nghĩa request bị Netty từ chối ở tầng socket**.

### 16.4. Test PING và QUIT

~~~java
@Test
void quitClosesOnlyAfterPendingResponsePath() {
    AtomicBoolean stopping = new AtomicBoolean();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping,
            ctx -> CompletableFuture.completedFuture("WORK_DONE"));

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));
        assertFalse(ch.writeInbound("PING"));
        assertEquals("PONG\r\n", readLine(ch));

        assertFalse(ch.writeInbound("QUIT"));
        ch.runPendingTasks();

        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 16.5. Những gì cần kiểm thử bằng socket thật

`EmbeddedChannel` không tạo listener thật. Để xác nhận **ngừng accept** và **drain hiện hữu**, cần thêm integration tests trên TCP socket:

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Một client đã kết nối, không có request | Nhận `SERVER_DRAINING`, `BYE` rồi EOF |
| Client có WORK in-flight | Nhận notice; WORK response trước BYE; đóng sau |
| Client cố mở kết nối sau listener close | Connect thất bại hoặc được từ chối theo race/policy |
| Client gửi WORK sau khi quiesce | Không được accept thành work mới |
| Client không đọc response | Đến deadline bị force close |
| Backend quá chậm | Hết deadline, Channel đóng và task được cancel/cleanup theo policy |
| Client disconnect giữa drain | State/timers/ByteBuf được dọn |
| Nhiều kết nối trên nhiều worker EventLoops | Không deadlock, không mất state của Channel khác |
| TLS handshake chưa hoàn tất | Không có session mới được accept sau quiesce |
| Shutdown được gọi hai lần | Không khởi động thêm một quy trình xung đột |

Không dựa vào `Thread.sleep` cố định để kết luận sự kiện nào xảy ra trước. Sử dụng barrier, futures và timeout hữu hạn trong test.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Server không accept mới nhưng client cũ bị ngắt ngay | Gọi `clients.close()` ngay khi listener đóng | Drain child trước, force sau deadline |
| Listener đóng nhưng client cũ vẫn gửi request mới | Chỉ đóng listener, không có global acceptance flag | Chặn request ở business handler |
| Shutdown treo vĩnh viễn | Không có deadline hoặc backend/client chậm | Grace period + forced close |
| Không còn child Channel nhưng còn task backend | Chỉ đếm sockets, không đếm in-flight/task | Theo dõi và cancel task ownership |
| Deadlock khi stop | Gọi `sync/await` trong EventLoop | Dùng listener hoặc shutdown thread ngoài loop |
| BYE đến trước WORK_DONE | Response sequencing sai hoặc đóng quá sớm | Enqueue response trước BYE, close future sau BYE |
| Client cho rằng WORK_DONE đã được commit | Nhầm write success với application ACK/transaction commit | Thiết kế idempotency/ACK |
| New connection lọt trong lúc shutdown | Race listener close/child registration | Set flag trước; kiểm tra trong child lifecycle |
| Force close làm leak ByteBuf | Task giữ retained ByteBuf mà không cleanup | Release khi cancel/reject/shutdown |
| ChannelGroup future hoàn tất nhưng còn logic khác | Future chỉ theo dõi group Channel snapshot | Theo dõi queue/tasks và late-registration |
| Shutdown group trước khi flush | EventLoop termination được gọi quá sớm | Drain/force child rồi mới stop groups |
| Kubernetes kill khi drain chưa xong | Grace period lớn hơn termination budget | Chừa thời gian cho cleanup và exit |
| Readiness false nhưng vẫn có request đến | Load balancer cập nhật chậm/keep-alive | Server-side reject new work |
| Chặn AUTO_READ rồi không resume | Không có chính sách read/resume | Thiết kế backpressure và timeout |
| Log quá nhiều khi hàng nghìn client đóng | Synchronous logging trên EventLoop | Aggregate metrics và log rate limit |

## 18. Bài tập thực hành

**Bài A — phân biệt listener và child.** Với server có 500 child connections, mô tả điều gì xảy ra khi chỉ gọi `serverChannel.close()`. Vì sao `serverChannel.closeFuture()` không đủ để kết luận shutdown đã hoàn tất?

**Bài B — in-flight request.** Một client đã gửi ba frame nhưng server mới accept hai request. Shutdown bắt đầu trước khi frame thứ ba được xử lý. Xác định request nào phải được drain và vì sao client cần retry/idempotency.

**Bài C — state machine.** Vẽ các chuyển trạng thái RUNNING, QUIESCING, DRAINING, FORCING, STOPPED. Định nghĩa metrics và điều kiện chuyển trạng thái chính xác.

**Bài D — ChannelGroup.** Viết server gắn mọi accepted child vào ChannelGroup. Đóng listener, gọi beginDrain trên từng child và chỉ force group.close khi quá deadline. Xử lý child vừa được accept trong race.

**Bài E — CompletableFuture.** Một WORK chưa hoàn tất khi bắt đầu drain. Test chứng minh response `WORK_DONE` được enqueue trước `BYE` và Channel không đóng sớm.

**Bài F — slow consumer.** Client không đọc response trong 10 giây. Thiết kế deadline, write watermarks, giới hạn pending bytes và policy forced close.

**Bài G — backend cancellation.** Một request giữ `retainedSlice` trong executor queue rồi bị hủy trước khi task chạy. Thiết kế cleanup đúng một lần, kể cả reject, cancel và shutdown.

**Bài H — SIGTERM.** Orchestrator cho 30 giây để dừng. Phân chia ngân sách cho readiness propagation, drain, force close và executor shutdown. Vì sao không nên đặt grace=30 giây rồi mới bắt đầu cleanup?

**Bài I — protocol.** Thay line protocol bằng HTTP/2 hoặc WebSocket. Thiết kế thông báo quiesce phù hợp (GOAWAY/close handshake), xác định đơn vị in-flight và khi nào đóng TCP connection.

**Bài J — kiểm thử.** Viết test gọi stop hai lần; test tiếp nhận connection ngay sát listener close; test không còn task/ByteBuf sau forced close; test graceful exit với nhiều Channel trên nhiều EventLoops.

## 19. Checklist review graceful TCP shutdown

- [ ] Server có trạng thái RUNNING/QUIESCING/DRAINING/FORCING/STOPPED rõ ràng.
- [ ] Set global stopping flag **trước** khi đóng listener.
- [ ] Đóng tất cả listener/port để ngừng accept.
- [ ] Accepted-child race có guard khi channelActive/init.
- [ ] Child Channels được theo dõi và xóa khỏi registry khi close.
- [ ] Business handler không accept request mới khi draining.
- [ ] Ranh giới accepted/in-flight request được định nghĩa theo protocol.
- [ ] Mỗi child có state drain riêng, không dùng shared mutable field sai.
- [ ] Response của in-flight work được enqueue trước BYE/close.
- [ ] Không gọi blocking `sync/await/sleep` trong EventLoop.
- [ ] Có grace deadline và forced-close policy.
- [ ] Không nhầm `serverChannel.closeFuture` với completion của mọi child.
- [ ] Không nhầm write future success với client ACK hoặc DB commit.
- [ ] Backend task/queue/timer có cleanup khi cancel/shutdown.
- [ ] Retained ByteBuf/CompositeByteBuf có owner và release đúng.
- [ ] Backpressure và write watermarks được quan sát trong drain.
- [ ] TLS/protocol-specific GOAWAY/close semantics được xét tới.
- [ ] Readiness chuyển false mà không kích hoạt liveness kill sớm.
- [ ] Tổng thời gian shutdown nằm trong ngân sách orchestrator.
- [ ] Có metrics active clients, in-flight requests, drain time, forced closes.
- [ ] EmbeddedChannel tests cho drain, in-flight, reject, QUIT và outbound ownership.
- [ ] Integration tests kiểm chứng listener close, socket EOF, slow reader và SIGTERM.

## 20. Tài liệu tham khảo

- [Netty ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — bind listener, childHandler, boss/worker groups.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `close`, `closeFuture`, `isActive`, `isWritable`.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — kết quả I/O bất đồng bộ.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — `CLOSE` và `CLOSE_ON_FAILURE`.
- [Netty ChannelGroup API](https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html) — nhóm Channel, `close` và `newCloseFuture`.
- [Netty DefaultChannelGroup API](https://netty.io/4.1/api/io/netty/channel/group/DefaultChannelGroup.html) — theo dõi active connections.
- [Netty EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html) — vòng đời worker/boss executors.
- [Netty EventExecutorGroup API](https://netty.io/4.1/api/io/netty/util/concurrent/EventExecutorGroup.html) — `shutdownGracefully`, `terminationFuture`.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — framing và dữ liệu chưa đủ.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử lifecycle và outbound.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ByteBuf ownership khi cancel/close.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS close/handshake semantics.

**Kết luận:** Shutdown TCP server đúng nghĩa phải tách **ngừng tiếp nhận** khỏi **kết thúc các kết nối đang hoạt động**. Đặt stopping flag, đóng listener, không accept business request mới trên child cũ, cho in-flight work hoàn tất và gửi response theo thứ tự, chỉ đóng Channel sau thông điệp kết thúc hoặc khi quá deadline. Sau đó cưỡng chế đóng phần còn lại và dừng các EventLoopGroups, đồng thời cleanup task, timer, ByteBuf và resource của ứng dụng. `ChannelGroup` và `ChannelFuture` hỗ trợ quản lý lifecycle, nhưng không thay thế việc định nghĩa request acceptance/ACK ở tầng ứng dụng. Các ví dụ dùng Netty 4.x; Content QA chuyên môn và integration tests thuộc bước tiếp theo trong quy trình.
