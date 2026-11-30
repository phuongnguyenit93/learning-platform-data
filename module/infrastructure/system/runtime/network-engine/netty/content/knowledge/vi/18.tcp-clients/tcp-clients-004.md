# Gửi request sau khi Channel đã sẵn sàng

Khi xây dựng TCP client với Netty, câu hỏi “**Khi nào được gửi request đầu tiên?**” có nhiều đáp án tùy giao thức. Một lần gọi `Bootstrap.connect(...)` chỉ **bắt đầu** quá trình kết nối bất đồng bộ. `ChannelFuture` của connect thành công cho biết kết nối ở tầng transport đã được thiết lập; `channelActive` cho biết Channel đã active. Tuy nhiên, nếu sử dụng TLS, client còn phải đợi **TLS handshake**. Ngay cả khi TLS đã hoàn tất, một giao thức tùy chỉnh có thể yêu cầu trao đổi `HELLO`/`READY`, xác thực hoặc chọn phiên bản trước khi gửi request nghiệp vụ.

Vì vậy, “Channel đã sẵn sàng” phải được hiểu là **đã đạt đúng mức readiness mà request yêu cầu**, chứ không chỉ là `channel.isActive()==true`. Một client tốt mô hình hóa các bước đó rõ ràng, gửi request khi precondition đã thỏa mãn, nhận biết lỗi và timeout, dọn tài nguyên khi đóng, đồng thời không chặn `EventLoop`.

Bài thuộc chương **TCP client** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf/reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn event loop. Trọng tâm bài này là **gửi request sau khi Channel đã sẵn sàng**.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt `Bootstrap.connect`, `ChannelFuture`, `channelActive`, `SslHandler.handshakeFuture()` và trạng thái ready của **giao thức ứng dụng**.
2. Giải thích vì sao `channel.isActive()` không chứng minh client đã xác thực, đã thương lượng phiên bản hoặc server đã sẵn sàng.
3. Cài pipeline client có framing, decoder, encoder và stateful business handler đúng thứ tự.
4. Gửi một message thương lượng `HELLO` sau transport/TLS readiness, rồi chỉ gửi request `PING` khi server trả `READY`.
5. Dùng `ChannelFutureListener`, `CompletableFuture` và timeout mà không gọi `sync()/await()` bên trong EventLoop.
6. Xử lý connect failure, TLS handshake failure, server đóng sớm, protocol mismatch, write failure, response timeout và cleanup.
7. Thiết kế bounded pending queue hoặc chính sách fail-fast khi request đến trước application readiness.
8. Hiểu `Channel.isWritable()` là tín hiệu **backpressure**, không phải tín hiệu xác thực/application readiness.
9. Tránh duplicate request khi reconnect, thiết kế idempotency và correlation ID.
10. Kiểm thử việc **không gửi PING trước READY**, thứ tự outbound, success/failure/close bằng `EmbeddedChannel`.

**Kiến thức nền:** Java, TCP, `Bootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ByteBuf`, `ChannelFuture` và codec Netty 4.x. Mã minh họa dùng Java 11+, Netty 4.1 và JUnit 5.

## 2. “Sẵn sàng” là nhiều mốc khác nhau

Một client TCP có thể đi qua chuỗi sau:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Bootstrap.connect
    CONNECTING --> TRANSPORT_CONNECTED: connectFuture success / channelActive
    CONNECTING --> FAILED: connect failed or timed out
    TRANSPORT_CONNECTED --> TLS_HANDSHAKING: TLS enabled
    TRANSPORT_CONNECTED --> APP_NEGOTIATING: plaintext transport
    TLS_HANDSHAKING --> APP_NEGOTIATING: handshakeFuture success
    TLS_HANDSHAKING --> FAILED: handshake failed
    APP_NEGOTIATING --> APPLICATION_READY: READY received and validated
    APP_NEGOTIATING --> FAILED: protocol error / timeout
    APPLICATION_READY --> REQUEST_IN_FLIGHT: send request
    REQUEST_IN_FLIGHT --> COMPLETED: valid response
    REQUEST_IN_FLIGHT --> FAILED: write error / timeout / connection lost
    COMPLETED --> CLOSED: close or reuse
    FAILED --> CLOSED: cleanup
~~~

| Mốc | Netty signal | Có thể khẳng định | **Chưa** thể khẳng định |
| --- | --- | --- | --- |
| Bắt đầu connect | `Bootstrap.connect(...)` trả `ChannelFuture` | Đã tạo một thao tác kết nối bất đồng bộ | TCP đã kết nối |
| TCP kết nối thành công | Connect future `isSuccess()` | Socket/transport connect thành công | TLS/ứng dụng đã ready |
| Channel active | `channelActive`, `Channel.isActive()` | Channel có trạng thái active tại tầng transport | Server đã gửi greeting hoặc xác thực xong |
| TLS sẵn sàng | `SslHandler.handshakeFuture().isSuccess()` | TLS handshake hoàn tất | Application protocol đã được thương lượng |
| Ứng dụng sẵn sàng | Nhận/kiểm tra `READY` hoặc tín hiệu protocol tương đương | Có thể gửi request được phép trong state hiện tại | Request chắc chắn thành công |
| Có thể ghi thêm theo outbound watermarks | `Channel.isWritable()` | Outbound buffer nằm dưới ngưỡng writable theo Netty | Giao thức ready hoặc peer đã đọc data |

**Một kết nối vừa active chưa chắc đã “ready để gửi request”.** Tùy protocol, request có thể được phép gửi ngay sau TCP connect, ngay sau TLS handshake, sau xác thực hoặc sau message server `READY`. Bài chọn loại cuối để chỉ rõ cách chặn gửi quá sớm.

### 2.1. Connect future và channelActive có vai trò riêng

~~~java
ChannelFuture connectFuture = bootstrap.connect(host, port);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        // Tầng TCP/transport đã kết nối.
        // KHÔNG tự suy luận application READY.
    } else {
        Throwable cause = future.cause();
        // Ghi nhận connect failure, retry theo policy nếu thích hợp.
    }
});
~~~

`channelActive` thường là điểm handler bắt đầu cuộc hội thoại sau khi transport active; application handler tự quản lý handshake/readiness. Không nên viết một request song song ở cả connect listener lẫn `channelActive`, nếu không có thể tạo **duplicate send** và khó bảo đảm thứ tự.

### 2.2. channelActive không đồng nghĩa TLS active

Khi có `SslHandler`, TCP transport đã active nhưng TLS handshake còn phải diễn ra. TLS client cần:

- Kết nối TCP thành công.
- Xác minh chứng chỉ/trust chain và **hostname** phù hợp yêu cầu.
- Chờ `handshakeFuture` thành công.
- Sau đó thực hiện bước application negotiation nếu protocol yêu cầu.

Không bỏ xác thực chứng chỉ/hostname chỉ để ví dụ “dễ kết nối”. Nếu TLS handshake thất bại, client phải báo lỗi và đóng Channel, không gửi plaintext request thay thế âm thầm.

## 3. Protocol ví dụ: HELLO → READY → PING → PONG

Ta định nghĩa line protocol (UTF-8, mỗi record kết thúc `CRLF` hoặc `LF`; bài dùng `CRLF` để gửi):

~~~text
Client TCP connect
Client -> Server: HELLO 1\r\n
Server -> Client: READY\r\n
Client -> Server: PING\r\n
Server -> Client: PONG\r\n
Client closes (one-shot demo)
~~~

**Điều kiện gửi request nghiệp vụ `PING`:** chỉ sau khi client nhận đúng frame `READY` trong state `WAIT_READY`. `HELLO 1` là message thương lượng ứng dụng, **chưa phải request nghiệp vụ được bảo vệ bởi readiness gate**.

~~~mermaid
sequenceDiagram
    participant App as Client application
    participant N as Netty Client Handler
    participant S as TCP Server
    App->>N: Bootstrap.connect()
    N->>S: TCP SYN / connect
    S-->>N: TCP connected
    Note over N: channelActive != application READY
    N->>S: HELLO 1
    S-->>N: READY
    Note over N: Application readiness reached
    N->>S: PING
    S-->>N: PONG
    N-->>App: CompletableFuture complete("PONG")
    N->>S: close
~~~

### 3.1. Wire format và framing

Mỗi message là một dòng tối đa 1024 byte. TCP có thể chia một line thành nhiều lần read hoặc gộp nhiều line vào một lần read; vì vậy client cần `LineBasedFrameDecoder` **trước** `StringDecoder`.

~~~text
Inbound:
Socket bytes -> LineBasedFrameDecoder -> StringDecoder -> ReadyGatedClientHandler

Outbound:
ReadyGatedClientHandler -> StringEncoder -> Socket bytes
~~~

Netty outbound đi **ngược** pipeline. Để `ctx.writeAndFlush("PING\r\n")` của ReadyGatedClientHandler đi qua `StringEncoder`, đặt encoder **trước handler** trong pipeline.

## 4. Bootstrap cấu hình TCP client

`Bootstrap` dành cho client kết nối một remote address; khác `ServerBootstrap` vốn bind listener và dùng `childHandler`.

~~~java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame",
                    new LineBasedFrameDecoder(1024, true, true))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("readyClient",
                    new ReadyGatedClientHandler(result));
        }
    });

ChannelFuture connectFuture =
    bootstrap.connect("127.0.0.1", 9000);
~~~

`result` ở đây là một `CompletableFuture<String>` do caller tạo để nhận response. Đoạn code là trích xuất cấu hình, không phải class hoàn chỉnh; mục 6 có class đầy đủ.

### 4.1. Những option không tự giải quyết readiness

| Cấu hình | Giải quyết | Không giải quyết |
| --- | --- | --- |
| `CONNECT_TIMEOUT_MILLIS` | Connect TCP quá hạn | TLS/app negotiation timeout |
| `TCP_NODELAY` | Điều chỉnh Nagle theo TCP | Request có đúng protocol state không |
| `SO_KEEPALIVE` | Cơ chế TCP keepalive khi OS hỗ trợ | Application handshake/heartbeat |
| `WriteBufferWaterMark` | Writable backpressure | Server đã READY hay chưa |
| `AUTO_READ` | Chiến lược đọc Channel | Có thể gửi request trước xác thực không |
| `LineBasedFrameDecoder` | Ranh giới dòng, giới hạn kích thước | Ý nghĩa READY/PONG của giao thức |

**Connect timeout, TLS timeout, READY timeout và response timeout là các thời hạn khác nhau.** Đặt một timeout duy nhất cho mọi giai đoạn thường gây chẩn đoán sai hoặc giữ resources quá lâu.

## 5. Thiết kế state machine cho một client một request

Handler minh họa xử lý chính xác một `PING` và một `PONG` mỗi connection. Các state:

| State | Điều đã xảy ra | Điều cho phép |
| --- | --- | --- |
| `NEW` | Handler chưa nhận `channelActive` | Chưa gửi request |
| `WAIT_TLS` | Channel active, TLS có thể còn handshake | Chỉ tiếp tục khi handshake success |
| `WAIT_READY` | Đã gửi `HELLO 1`, đợi `READY` | Chưa gửi `PING` |
| `WAIT_PONG` | Đã nhận `READY` và enqueue `PING` | Đợi response `PONG` |
| `DONE` | Đã nhận response hợp lệ | Complete future, đóng one-shot Channel |
| `FAILED` | Lỗi connect/handshake/protocol/write/timeout/close | Complete exceptionally, cleanup |

**Invariants cần giữ:**

1. `PING` chỉ được write trong đường xử lý `READY` hợp lệ.
2. Mỗi Channel chỉ có **một** `PING` trong one-shot demo.
3. Mọi lỗi hoàn tất future bất thường; không để caller chờ vô hạn.
4. Timer bị cancel khi phase thay đổi hoặc Channel inactive.
5. Mọi cập nhật state nội bộ chạy trên EventLoop của Channel.
6. Không gọi `Future.get()`/`ChannelFuture.sync()` trong inbound handler.
7. String inbound được `SimpleChannelInboundHandler<String>` tiêu thụ; ByteBuf tạo bởi encoder được outbound pipeline quản lý.

## 6. Mã client hoàn chỉnh: chỉ gửi PING sau READY

Đây là ví dụ Java Netty 4.x dùng protocol plaintext để dễ quan sát. Với TLS, handler có hỗ trợ phát hiện `SslHandler` và đợi `handshakeFuture` trước khi gửi `HELLO`, nhưng việc cấu hình trust/certificate sẽ được nói ở mục 9.

### 6.1. ReadyGatedClientHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ReadyGatedClientHandler
        extends SimpleChannelInboundHandler<String> {

    private enum Phase {
        NEW, WAIT_TLS, WAIT_READY, WAIT_PONG, DONE, FAILED
    }

    private final CompletableFuture<String> result;
    private Phase phase = Phase.NEW;

    private ScheduledFuture<?> readyTimeout;
    private ScheduledFuture<?> replyTimeout;

    public ReadyGatedClientHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        phase = Phase.WAIT_TLS;

        SslHandler ssl = ctx.pipeline().get(SslHandler.class);
        if (ssl == null) {
            // Plaintext: transport active là đủ để gửi HELLO,
            // nhưng CHƯA đủ để gửi request nghiệp vụ PING.
            startHello(ctx);
        } else {
            // TLS: đợi handshake, không gửi HELLO ứng dụng sớm.
            ssl.handshakeFuture().addListener(future -> {
                if (!future.isSuccess()) {
                    fail(ctx, future.cause());
                    return;
                }

                Runnable sendHello = () -> startHello(ctx);
                if (ctx.executor().inEventLoop()) {
                    sendHello.run();
                } else {
                    ctx.executor().execute(sendHello);
                }
            });
        }

        ctx.fireChannelActive();
    }

    private void startHello(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()
                || phase != Phase.WAIT_TLS
                || result.isDone()) {
            return;
        }

        phase = Phase.WAIT_READY;
        readyTimeout = ctx.executor().schedule(
            () -> fail(ctx, new IOException(
                "Application READY timeout")),
            5, TimeUnit.SECONDS);

        ctx.writeAndFlush("HELLO 1\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, future.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        switch (phase) {
            case WAIT_READY:
                if (!"READY".equals(line)) {
                    fail(ctx, new IOException(
                        "Expected READY, got: "
                            + safeProtocolToken(line)));
                    return;
                }

                cancel(readyTimeout);
                readyTimeout = null;

                phase = Phase.WAIT_PONG;
                replyTimeout = ctx.executor().schedule(
                    () -> fail(ctx, new IOException(
                        "PING response timeout")),
                    5, TimeUnit.SECONDS);

                // Chỉ gửi request sau khi READY hợp lệ.
                ctx.writeAndFlush("PING\r\n")
                    .addListener((ChannelFutureListener) future -> {
                        if (!future.isSuccess()) {
                            fail(ctx, future.cause());
                        }
                    });
                return;

            case WAIT_PONG:
                if (!"PONG".equals(line)) {
                    fail(ctx, new IOException(
                        "Unexpected PING response: "
                            + safeProtocolToken(line)));
                    return;
                }

                cancel(replyTimeout);
                replyTimeout = null;

                phase = Phase.DONE;
                result.complete("PONG");
                ctx.close();
                return;

            default:
                // Tránh nhận message ở state không hợp lệ.
                fail(ctx, new IOException(
                    "Message received in phase " + phase));
        }
    }

    private static String safeProtocolToken(String input) {
        // Không ghi raw payload hay dữ liệu nhạy cảm vào log.
        return input.length() <= 32
            ? input.replaceAll("[^A-Za-z0-9_-]", "?")
            : "(too long)";
    }

    private static void cancel(ScheduledFuture<?> future) {
        if (future != null) {
            future.cancel(false);
        }
    }

    private void cancelTimers() {
        cancel(readyTimeout);
        cancel(replyTimeout);
        readyTimeout = null;
        replyTimeout = null;
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable cause) {
        if (phase == Phase.DONE || phase == Phase.FAILED) {
            return;
        }

        phase = Phase.FAILED;
        cancelTimers();

        result.completeExceptionally(
            cause == null ? new IOException("Unknown client failure") : cause);

        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimers();

        if (!result.isDone()) {
            phase = Phase.FAILED;
            result.completeExceptionally(
                new ClosedChannelException());
        }

        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

**Tại sao handler này không dùng `connectFuture` để gửi PING?** Vì connectFuture chỉ phản ánh TCP connect. Handler tự định nghĩa điều kiện application ready là nhận `READY` sau `HELLO 1`, vì vậy việc gửi request đặt trực tiếp tại bước chuyển `WAIT_READY → WAIT_PONG`.

### 6.2. ReadyTcpClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ReadyTcpClient {

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            CompletableFuture<String> response =
                new CompletableFuture<>();

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("decode",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("request",
                                new ReadyGatedClientHandler(response));
                    }
                });

            ChannelFuture connecting =
                bootstrap.connect("127.0.0.1", 9000);

            connecting.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    response.completeExceptionally(future.cause());
                }
                // Connect success KHÔNG gửi PING.
                // Handler gửi request sau khi nhận READY.
            });

            try {
                // Chỉ chờ trên MAIN THREAD, không phải EventLoop.
                System.out.println(
                    "Result: " + response.get(
                        12, TimeUnit.SECONDS));
            } catch (TimeoutException timeout) {
                // Bảo vệ deadline tổng kể cả connect/TLS/app.
                connecting.channel().close();
                throw timeout;
            } finally {
                connecting.channel().close();
            }
        } finally {
            // Chỉ chờ trên main thread; không block EventLoop.
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### 6.3. Sơ đồ những lời gọi bất đồng bộ

~~~mermaid
sequenceDiagram
    participant Main as Main thread
    participant Loop as Netty EventLoop
    participant Server as Server
    Main->>Loop: bootstrap.connect()
    Main->>Main: response.get(timeout) (ngoài EventLoop)
    Loop->>Server: TCP connect
    Server-->>Loop: connected
    Note over Loop: channelActive -> start HELLO
    Loop->>Server: HELLO 1
    Server-->>Loop: READY
    Loop->>Server: PING
    Server-->>Loop: PONG
    Loop-->>Main: complete response future
    Loop->>Server: close()
    Main->>Loop: shutdownGracefully()
~~~

### 6.4. Các giới hạn của ví dụ

- Chỉ gửi **một request trên một connection**; không quản lý nhiều request đang bay song song.
- Phần `System.out.println` và `response.get` nằm trên **main**, không nằm trong EventLoop. Khi xây dựng thư viện async, nên trả `CompletionStage` cho caller thay vì bắt caller block.
- `response.complete(...)` có thể chạy các callback `thenApply` đăng ký trước **ngay trên EventLoop**; các callback đó phải nhẹ hoặc dùng `thenApplyAsync(..., executor)` có giới hạn nếu cần xử lý nặng.
- Thời hạn READY và PONG riêng là 5 giây; deadline tổng ở main là 12 giây. Cần lựa chọn lại theo tải và môi trường thực.
- Không có reconnect/retry tự động. Mục 11 sẽ giải thích các vấn đề trước khi thêm.
- Chưa xử lý authentication, message IDs, compression hay backpressure đa request.
- Chưa bật TLS; handler có đường đợi TLS nếu pipeline thêm `SslHandler` được cấu hình đúng.

## 7. Server tối thiểu để thử protocol

Client mẫu cần một server thực hiện `HELLO 1 → READY` rồi `PING → PONG`. Có thể dùng Netty server với pipeline dòng giống nhau:

### 7.1. ReadyTcpServer.java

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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ReadyTcpServer {

    private static final class ServerProtocolHandler
            extends SimpleChannelInboundHandler<String> {

        private boolean ready;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            if (!ready) {
                if (!"HELLO 1".equals(line)) {
                    ctx.writeAndFlush("ERR PROTOCOL\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                ready = true;
                ctx.writeAndFlush("READY\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            if ("PING".equals(line)) {
                ctx.writeAndFlush("PONG\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                ctx.writeAndFlush("ERR COMMAND\r\n")
                    .addListener(ChannelFutureListener.CLOSE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("decode",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("protocol",
                                new ServerProtocolHandler());
                    }
                });

            Channel listener = bootstrap
                .bind("127.0.0.1", 9000)
                .sync() // Main thread, không phải EventLoop.
                .channel();

            System.out.println(
                "Ready server listening on 127.0.0.1:9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Thử nghiệm thủ công

Chạy server và client trên hai tiến trình. Một phiên hợp lệ cho ra:

~~~text
CLIENT OUT: HELLO 1
SERVER OUT: READY
CLIENT OUT: PING
SERVER OUT: PONG
CLIENT:     Result: PONG
~~~

Nếu server gửi `READY` trước khi client phát `HELLO 1`, hoặc trả `PONG` ngay khi chưa có request, handler của client coi đó là protocol violation vì message xuất hiện ở state không mong đợi.

**Chú ý:** Java line protocol dễ quan sát nhưng không tự giải quyết xác thực, giới hạn lưu lượng, version negotiation phức tạp hoặc binary framing. Production cần protocol spec, limit size, strict decoding nếu yêu cầu và state transition rõ ràng.

## 8. Gửi request từ lớp ngoài handler: readiness future riêng

Không phải lúc nào handler cũng tự gửi `PING`. Với thư viện client đa request, lớp application có thể gọi `client.send(request)`. Khi đó cần một tín hiệu **applicationReady** khác với connectFuture.

Mô hình khái niệm:

~~~java
CompletableFuture<Channel> applicationReady =
    new CompletableFuture<>();

// Business handler hoàn tất future khi nhận READY hợp lệ.
// ConnectFuture listener chỉ hoàn tất exceptional khi TCP connect lỗi.

applicationReady.thenAccept(channel -> {
    // Callback của CompletableFuture có thể chạy trên thread bất kỳ.
    // Đưa thao tác write về EventLoop để giữ thứ tự state.
    channel.eventLoop().execute(() -> {
        if (channel.isActive()) {
            channel.writeAndFlush("PING\r\n")
                .addListener(future -> {
                    if (!future.isSuccess()) {
                        // Fail caller future/cleanup theo request.
                    }
                });
        }
    });
});
~~~

Đây là **pattern**, không phải class tự chạy: `applicationReady` phải được hoàn tất ở handler tại transition ứng dụng READY; cần thêm response future và timeout. Không được complete `applicationReady` chỉ vì `connectFuture.isSuccess()`.

### 8.1. Complete ready future ở đâu?

Trong inbound handler:

~~~java
if (phase == Phase.WAIT_READY && "READY".equals(line)) {
    phase = Phase.READY;
    applicationReady.complete(ctx.channel());
}
~~~

Từ thời điểm đó, các request được phép gửi theo protocol. Lưu ý `CompletableFuture.complete` có thể thực thi dependent callbacks inline, nên callback không được block EventLoop. Có thể dùng `whenCompleteAsync` với executor thích hợp cho công việc nặng, còn thao tác ghi Channel nên giữ thứ tự qua EventLoop.

### 8.2. Readiness future phải fail trên mọi đường lỗi

Nếu connect failed, TLS handshake failed, server gửi sai greeting, timeout hay Channel đóng trước READY thì phải `completeExceptionally`. Một future không bao giờ hoàn tất dẫn đến memory leak ở caller hoặc request queue treo.

## 9. TLS client: handshake trước application handshake

Khi cần TLS, pipeline khác ở đầu:

~~~text
Inbound:
socket ciphertext
 -> SslHandler
 -> LineBasedFrameDecoder
 -> StringDecoder
 -> ReadyGatedClientHandler

Outbound:
ReadyGatedClientHandler
 -> StringEncoder
 -> SslHandler
 -> socket ciphertext
~~~

### 9.1. Khởi tạo SslHandler có xác minh danh tính

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

// Tạo SslContext một lần khi khởi động client.
// Default trust manager dùng nguồn tin cậy của runtime,
// hoặc cấu hình trust store hợp lệ cho môi trường.
SslContext sslContext = SslContextBuilder.forClient().build();

// Bên trong initChannel(SocketChannel ch):
SslHandler ssl = sslContext.newHandler(
    ch.alloc(), remoteHost, remotePort);

// Ví dụ dùng HTTPS-style endpoint identification.
// Với protocol khác, phải định nghĩa chính xác chính sách
// đối chiếu danh tính DNS/certificate theo yêu cầu bảo mật.
SSLParameters params = ssl.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ssl.setHandshakeTimeoutMillis(5_000);

ch.pipeline().addLast("tls", ssl);
// Sau đó thêm frame, string decoder/encoder và business handler.
~~~

`remoteHost`/`remotePort` là server hostname/port được dùng trong client bootstrap. Sử dụng hostname đúng với certificate và SNI; không tắt certificate verification hoặc sử dụng trust-all manager trong production.

### 9.2. Phối hợp các deadline

| Giai đoạn | Tín hiệu hoàn tất | Timeout ví dụ |
| --- | --- | --- |
| TCP connect | Connect future | 3 s |
| TLS handshake | `SslHandler.handshakeFuture` | 5 s |
| App handshake | Message `READY` | 5 s |
| Business request | Response `PONG` | 5 s |
| Tổng operation | Deadline từ caller | Theo SLA |

Các timeout có thể nối tiếp hoặc chồng nhau; không nên cộng cứng khi tính SLA nếu thực tế có overlap. **Hạn chót tổng** bảo vệ cả trường hợp một giai đoạn không bao giờ phát tín hiệu do bug.

### 9.3. Khi server protocol cho phép gửi sớm

Không phải protocol nào cũng có `READY`. Ví dụ một số protocol cho phép gửi request ngay sau TCP hoặc TLS handshake. Khi đó gate chỉ cần đến mốc tương ứng. **Không thêm một bước READY tùy ý** nếu server không hỗ trợ; bài dùng một giao thức tự định nghĩa để minh họa việc readiness là quy tắc của application.

## 10. Timeout: đừng dùng sleep trên EventLoop

Ba lỗi cần phân biệt:

~~~text
Connect timeout:
    chưa thiết lập TCP socket

Handshake timeout:
    TCP đã active, TLS chưa hoàn tất

Application READY timeout:
    TLS/transport sẵn sàng, server chưa gửi READY hợp lệ

Response timeout:
    request đã gửi, chưa nhận response đúng hạn
~~~

Dùng `EventLoop.schedule` để kiểm tra hạn chót mà không chặn:

~~~java
ScheduledFuture<?> deadline =
    ctx.executor().schedule(() -> {
        if (!applicationReady) {
            ctx.close();
            // Fail readiness future với TimeoutException.
        }
    }, 5, TimeUnit.SECONDS);
~~~

`applicationReady` ở đây là boolean/state ví dụ; khi READY đến, hủy deadline bằng `deadline.cancel(false)`. Đặt timeout và hủy timer rõ ràng ở `channelInactive`/`handlerRemoved` khi state có thể kết thúc ở đó.

### 10.1. Vì sao ReadTimeoutHandler chưa chắc đủ?

`ReadTimeoutHandler` theo dõi việc không có inbound reads. Nhưng nếu peer gửi bytes rời rạc mà không bao giờ hoàn tất `READY` frame thì đường đọc có thể vẫn hoạt động và read timeout không kích hoạt. Với protocol negotiation, nên có **deadline tuyệt đối cho phase**, không chỉ idle timeout.

### 10.2. Không chặn EventLoop khi chờ connect/ready

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // SAI: block EventLoop.
    responseFuture.get();
    connectFuture.sync();
}
~~~

Đây có thể gây deadlock: chính EventLoop cần xử lý inbound `READY`/`PONG` để future hoàn tất. Dùng callback, state machine, timeout hoặc chuyển phần blocking hợp lệ sang thread khác.

## 11. Reconnect và retry: không gửi trùng request

Mạng có thể reset, DNS có thể đổi, server có thể restart. Khi kết nối thất bại, client có thể reconnect; nhưng **reconnect không đồng nghĩa được retry request cũ một cách an toàn**.

### 11.1. Tách connection attempt khỏi request attempt

~~~text
connect attempt #1
    -> TCP connected
    -> application READY
    -> request ID=42 sent
    -> connection lost before response

Client không biết chắc:
  request ID=42 chưa đến server?
  server đã nhận nhưng chưa xử lý?
  server đã commit rồi nhưng response bị mất?
~~~

Nếu retry request có side effect như thanh toán, ghi DB hoặc thay đổi trạng thái, có thể gây duplicate execution. Cần **idempotency key**, request ID và server-side deduplication/transaction policy. Với `PING` đơn giản, retry thường an toàn hơn, nhưng vẫn phải có giới hạn.

### 11.2. Backoff và jitter

Một retry policy có thể dùng exponential backoff với jitter:

~~~text
retry #1: 200ms ± jitter
retry #2: 400ms ± jitter
retry #3: 800ms ± jitter
retry #4: 1600ms ± jitter
...
maxDelay = 5s, maxAttempts = 5
~~~

Không chạy `while(true) { bootstrap.connect(...); }` trên EventLoop. Dùng scheduler, giới hạn số lần retry, reset state machine cho **Channel mới** và bảo đảm caller future không bị hoàn tất hai lần.

### 11.3. Reconnect sau TLS hoặc READY failure

Không chỉ retry TCP connection refusal. TLS certificate error hoặc server version mismatch thường là lỗi cấu hình/giao thức, **retry vô hạn sẽ không tự sửa được**. Phân loại lỗi:
- Tạm thời: connection reset, server overload, network unavailable → cân nhắc retry.
- Có thể không tạm thời: bad certificate, unsupported version, authentication failure → fail fast và cảnh báo.
- Timeout: retry tùy SLA/idempotency và khả năng server đã xử lý request.

## 12. Request đến trước readiness: reject hay queue?

Một API client thường được gọi từ nhiều thread, thậm chí trước khi connect hoàn tất:

~~~java
client.send("GET ...");  // Channel còn CONNECTING
~~~

Có ba chính sách chính:

| Chính sách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Fail fast / reject** | API đơn giản, không giữ dữ liệu lâu | Caller phải retry khi ready |
| **Bounded pending queue** | Client có thể nhận requests sớm | Cần giới hạn size, deadline, cleanup và ordering |
| **Return readiness future** | Caller chủ động compose future | Caller có thể bỏ quên timeout và xử lý error |

### 12.1. Mẫu pending queue có giới hạn

~~~text
State CONNECTING / WAIT_READY:
   send(request)
      |
      +---- queue còn chỗ -> enqueue + deadline
      |
      +---- queue đầy -> fail request (backpressure)

On READY:
   dequeue theo thứ tự
   write khi Channel active và writable
   giữ correlation ID cho từng response

On FAILED / channelInactive:
   fail all pending futures
   release owned buffers
   cancel scheduled deadlines
~~~

Cần giới hạn **số message**, **tổng pending bytes** và **số request in-flight**; giới hạn số phần tử đơn thuần không bảo vệ khi một request có payload rất lớn. Không giữ ByteBuf reference-counted qua callback trừ khi đã `retain`/copy đúng ownership; khi reject/timeout/cancel phải release owner của queue.

### 12.2. Channel.isWritable không đủ để flush queue

`Channel.isWritable()` phản ánh outbound buffering, **không** xác nhận protocol ready. Khi channel không writable, nên giảm producer/sắp xếp gửi sau `channelWritabilityChanged`, nhưng vẫn cần hạn chế backlog. Một client ready về protocol có thể đang **không writable** do peer đọc chậm.

### 12.3. Khi có nhiều request song song

Nếu protocol cho phép pipelining/multiplexing, thiết kế cần:

- Message ID hoặc correlation key.
- Map `requestId → CompletableFuture<Response>` có giới hạn.
- Timeout, cancellation và cleanup từng request.
- Response ordering: tuần tự hay out-of-order phải theo protocol.
- Quy tắc write queue khi Channel không writable.
- Xử lý Channel close: fail toàn bộ futures còn pending.
- Retry policy phù hợp với idempotency.

Không suy luận **mỗi `channelRead` tương ứng một response**; TCP có thể phân mảnh hoặc gộp bytes và codec cần framing.

## 13. ByteBuf ownership khi gửi request

Ví dụ `PING` dùng String, nên `StringEncoder` tạo ByteBuf và Netty outbound pipeline quản lý message được chuyển giao. Với binary protocol, chính app có thể tạo `ByteBuf`:

~~~java
ByteBuf request = ctx.alloc().buffer(8);
request.writeInt(4);
request.writeInt(1234);

// Khi writeAndFlush tiếp nhận request thành công,
// ownership được chuyển cho outbound pipeline.
ctx.writeAndFlush(request)
    .addListener((ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            // Theo dõi failure, KHÔNG release lại cùng buffer
            // đã được pipeline nhận và xử lý đúng hợp đồng.
        }
    });
~~~

### 13.1. Khi request chưa sẵn sàng để write

Nếu giữ ByteBuf trong pending queue, **queue trở thành owner**. Khi flush queue, quyền sở hữu chuyển cho outbound. Khi queue bị reject/cancel/close trước khi chuyển, queue phải release.

~~~text
allocate ByteBuf -> pending queue owns reference
                         |
                         +---- ready/write -> outbound owns reference
                         |
                         +---- timeout/cancel/fail -> queue releases
~~~

Không `release()` ngay sau `channel.writeAndFlush(buffer)` nếu đã giao ownership, vì có thể gây double-release hoặc use-after-release. Không bỏ quên ByteBuf đã tạo nhưng chưa write vì app còn ở WAIT_READY.

### 13.2. Không dùng một ByteBuf cho nhiều retries mà không tạo owner mới

Sau khi một ByteBuf được chuyển cho outbound pipeline, bạn không thể mặc định reuse nó cho reconnect attempt tiếp theo. Muốn retry, tạo message mới từ dữ liệu snapshot/canonical representation hoặc quản lý retained duplicate/copy và lifetime chính xác. Với payload lớn, có thể tốn memory; phải đo và giới hạn tổng in-flight bytes.

## 14. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kích hoạt lifecycle event và quan sát outbound/inbound mà không cần socket thật. Các test dưới đây dùng đúng handler ở mục 6, không yêu cầu server chạy thật.

### 14.1. Test class và helper đọc outbound

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReadyGatedClientHandlerTest {

    private static String takeOutbound(EmbeddedChannel channel) {
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            return encoded.toString(StandardCharsets.UTF_8);
        } finally {
            encoded.release();
        }
    }

    private static EmbeddedChannel makeChannel(
            CompletableFuture<String> result) {
        return new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ReadyGatedClientHandler(result));
    }

    @Test
    void channelActiveSendsHelloButNotPing() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertNull(ch.readOutbound()); // Chưa gửi PING.
            assertFalse(result.isDone());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void onlyReadyAllowsBusinessRequestToBeSent() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));

            // Handler tiêu thụ inbound String, nên không còn
            // message trong inbound queue của EmbeddedChannel.
            assertFalse(ch.writeInbound("READY"));
            assertEquals("PING\r\n", takeOutbound(ch));
            assertNull(ch.readOutbound());
            assertFalse(result.isDone());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void pongCompletesFutureAndClosesOneShotChannel() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertFalse(ch.writeInbound("READY"));
            assertEquals("PING\r\n", takeOutbound(ch));

            assertFalse(ch.writeInbound("PONG"));
            assertEquals("PONG", result.join());
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unexpectedGreetingFailsBeforeSendingPing() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));

            assertFalse(ch.writeInbound("PONG"));
            assertTrue(result.isCompletedExceptionally());
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closeBeforeReadyFailsFuture() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            ch.close();
            assertTrue(result.isCompletedExceptionally());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Giải thích:**

- `EmbeddedChannel` kích hoạt `channelActive` khi Channel được tạo; handler enqueue `HELLO 1`.
- Trước khi inbound `READY` đến, outbound queue **không có `PING`**.
- Sau `READY`, business request được enqueue đúng một lần.
- `PONG` hoàn tất caller future rồi đóng Channel.
- Protocol mismatch hoặc connection đóng trước READY làm caller future hoàn tất exceptional.
- ByteBuf lấy từ `readOutbound` được release trong test; `finishAndReleaseAll` dọn những message còn trong queue.

### 14.2. Kiểm thử nhiều connection độc lập

~~~java
@Test
void eachConnectionNegotiatesReadinessIndependently() {
    CompletableFuture<String> firstResult = new CompletableFuture<>();
    CompletableFuture<String> secondResult = new CompletableFuture<>();

    EmbeddedChannel first = makeChannel(firstResult);
    EmbeddedChannel second = makeChannel(secondResult);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(first));
        assertEquals("HELLO 1\r\n", takeOutbound(second));

        // Chỉ Channel đầu nhận READY.
        assertFalse(first.writeInbound("READY"));
        assertEquals("PING\r\n", takeOutbound(first));

        // Channel thứ hai chưa được ready.
        assertNull(second.readOutbound());
        assertFalse(secondResult.isDone());
    } finally {
        first.finishAndReleaseAll();
        second.finishAndReleaseAll();
    }
}
~~~

Đặt test này **trong cùng class test ở mục 14.1**, vì nó dùng helper `makeChannel`/`takeOutbound`. Mỗi client Channel cần một instance handler riêng hoặc state keyed theo Channel; không dùng một field `ready` trong shared handler cho toàn bộ clients.

### 14.3. Test timeout không dùng Thread.sleep

`EmbeddedChannel` có các API hỗ trợ chạy scheduled tasks, ví dụ `runScheduledPendingTasks()`. Tùy Netty version, có thể dùng điều khiển clock của EmbeddedChannel hoặc kiểm thử timer riêng với scheduler/test clock. Tránh những unit test dựa vào `Thread.sleep(5000)` rồi hy vọng task chạy đúng thứ tự; chúng chậm và dễ flaky.

Test timeout nên xác minh cả:
- `result.isCompletedExceptionally()` khi READY không đến đúng hạn.
- Channel đã đóng.
- Timer không còn gây completion lần thứ hai sau khi response đã thành công.
- ByteBuf của pending requests được release khi timeout.

### 14.4. Điều EmbeddedChannel không chứng minh

| EmbeddedChannel kiểm tra được | Cần integration test/socket thật |
| --- | --- |
| HELLO trước PING, chỉ gửi sau READY | Connect timeout thực tế, DNS errors |
| Protocol state transitions | TLS certificate validation và handshake |
| Unexpected message/close handling | TCP packet fragmentation trên OS cụ thể |
| ByteBuf outbound ownership | Client/Server tương tác qua NIC |
| Future completion local | Peer thực sự đã nhận và xử lý message |
| Request rejection/queue logic | Load balancer, reconnect, failover |

## 15. Phân tích lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Request gửi nhưng server từ chối | Chỉ đợi `connectFuture`, server chưa ready | Đợi application READY/negotiation |
| Request plaintext đi trước TLS | Chỉ dựa vào `channelActive` | Chờ `handshakeFuture` success |
| Client treo vô hạn | Ready/response future không có timeout | Phase deadline + failure completion |
| Gửi PING hai lần | Cả connect listener và channelActive đều write | Một state machine owner request |
| String outbound không được encode | StringEncoder nằm sau handler writer | Đặt StringEncoder trước handler |
| `isWritable()==true` nhưng server từ chối request | Nhầm backpressure với app readiness | Readiness flag riêng |
| EventLoop deadlock | `sync/get/await` trong callback Netty | Async listener/callback |
| App callback làm EventLoop lag | Heavy future callback chạy inline | Offload có giới hạn |
| Retry làm giao dịch trùng | Không có idempotency key | Request ID + dedup/transaction policy |
| Reconnect vẫn dùng buffer cũ | Buffer đã giao outbound/release | Snapshot hoặc tạo message mới |
| Cạn RAM khi server chưa READY | Pending queue không giới hạn | Bounded queue và deadline |
| Close Channel nhưng caller vẫn chờ | Không fail pending futures trong inactive | Cleanup và completeExceptionally |
| READY frame bị chia đôi không đọc được | Không có framing decoder | Length/delimiter framing |
| Server gửi dữ liệu lạ trước READY | Không kiểm tra đúng protocol state | Fail protocol và đóng Channel |
| TLS certificate error bị retry vô hạn | Coi lỗi security là transient | Fail fast và xử lý cấu hình |
| Client phân biệt sai write completion | Coi write future success là server ACK | Đợi response/ACK nghiệp vụ |

## 16. Chính sách client production

Một client sử dụng thực tế cần thêm các điều kiện sau:

### 16.1. Readiness và lỗi có thể quan sát được

- Dùng enum state rõ ràng: CONNECTING, TLS_HANDSHAKE, APP_NEGOTIATING, READY, DRAINING, CLOSED.
- Thống kê timeout theo từng phase thay vì một metric `client_failed` chung chung.
- Log metadata không nhạy cảm: remote endpoint, Channel ID, phase, error category.
- Không log password, token hoặc raw request body.
- Nếu cần call site tracing, có request ID/trace ID với lifecycle riêng.

### 16.2. Pool nhiều kết nối

Khi có connection pool, không cho một Channel được đưa vào **pool ready** ngay khi TCP connect thành công nếu application handshake chưa hoàn tất. Channel không ready phải nằm trong connecting/negotiating pool và không được cấp cho request nghiệp vụ. Khi TLS/session hết hạn hoặc Channel inactive, remove khỏi pool và fail pending requests.

### 16.3. Heartbeat và kết nối stale

`Channel.isActive()` là tín hiệu transport hiện tại, không phải bằng chứng server ứng dụng còn đáp ứng đúng. Với kết nối tồn tại lâu, có thể cần heartbeat `PING/PONG`, idle timeout và request deadline. Chỉ gửi heartbeat ở state protocol cho phép; đừng nhầm heartbeat với request nghiệp vụ đang có cùng tên nếu protocol khác.

### 16.4. TLS và identity

TLS handshake success vẫn phải đi kèm trust/hostname validation phù hợp. Một số protocol cần thêm authentication token hoặc challenge-response trước khi READY. Khi application handshake thất bại, close Channel và fail caller futures. Không fallback sang plaintext nếu TLS thất bại.

### 16.5. Backpressure và overload

- Bounded pending queue trước readiness.
- Hạn chế số request in-flight sau readiness.
- Giới hạn frame length và tổng payload bytes.
- Theo dõi `Channel.isWritable()` và `channelWritabilityChanged`.
- Fail fast hoặc shed load khi queue đầy.
- Cancel timer và release buffers khi close/reconnect.
- Không block EventLoop để chờ writable/readiness.

## 17. Bài tập thực hành

**Bài A — phân biệt các loại ready.** Vẽ state transitions của client plaintext và client TLS. Khi nào `connectFuture.isSuccess()` có thể true nhưng `applicationReady` vẫn false?

**Bài B — protocol.** Thay `HELLO 1` bằng `HELLO version=2 capabilities=...`. Server có thể từ chối version. Thiết kế response failure và policy reconnect.

**Bài C — EmbeddedChannel.** Viết test chứng minh PING chưa được gửi trước READY, kể cả khi `channelActive` đã xảy ra và `Channel.isWritable()==true`.

**Bài D — timeout.** Thêm READY deadline 3 giây. Không dùng `Thread.sleep`; kiểm tra failure, Channel close, timer cancellation và future completion.

**Bài E — TLS.** Cấu hình `SslHandler`, xác minh certificate và hostname, chỉ gửi HELLO sau `handshakeFuture`. Test handshake failure đóng Channel mà không enqueue application request.

**Bài F — request queue.** Thiết kế pending queue tối đa 100 requests và 1 MiB bytes trước readiness. Khi queue đầy, fail request mới. Khi Channel đóng, release mọi ByteBuf còn trong queue.

**Bài G — reconnect.** Giả sử request ghi DB đã được gửi nhưng connection reset trước response. Vì sao không retry mù? Thiết kế idempotency key/sequence number và server dedup.

**Bài H — response correlation.** Chuyển client từ one-shot PING sang nhiều request song song. Thêm request ID, map futures và deadline độc lập; xử lý response out-of-order.

**Bài I — backpressure.** Channel READY nhưng không writable. So sánh ba chính sách: queue có giới hạn, fail-fast và pause producer. Vì sao tăng queue vô hạn không phải giải pháp?

**Bài J — lifecycle.** Server đóng connection ngay sau `HELLO` trước READY. Đảm bảo caller future fail, không gửi PING và không còn retained ByteBuf/timer sau close.

## 18. Checklist review gửi request sau Channel ready

- [ ] Readiness được định nghĩa theo protocol, không suy diễn từ tên biến.
- [ ] Phân biệt TCP connect, Channel active, TLS handshake và application ready.
- [ ] Connect success không tự gửi request nếu app handshake chưa hoàn tất.
- [ ] Chỉ một owner gửi request, tránh gửi trùng từ nhiều callback.
- [ ] Framing decoder xử lý TCP split/coalesce và giới hạn max frame.
- [ ] StringEncoder/binary encoder nằm đúng chiều outbound.
- [ ] Không gọi `sync/await/get/sleep` trong EventLoop.
- [ ] Có connect/TLS/READY/response timeout theo yêu cầu.
- [ ] Mọi lỗi và Channel inactive hoàn tất caller future, dọn timer.
- [ ] TLS có trust/hostname verification đúng policy.
- [ ] Protocol mismatch làm fail rõ ràng, không fallback mù.
- [ ] Pending requests trước READY có bounded queue hoặc fail-fast.
- [ ] Channel.isWritable là backpressure, không phải ứng dụng đã READY.
- [ ] Reconnect tạo Channel/state mới, không reuse reference-counted message sai ownership.
- [ ] Retry request có idempotency hoặc phân loại side effects.
- [ ] Multi-request client có correlation ID và map in-flight bounded.
- [ ] Test PING không xuất hiện trước READY, READY đúng, PONG success, close/error.
- [ ] Test nhiều Channel giữ state độc lập.
- [ ] Có integration test cho TCP connect failure và TLS handshake.
- [ ] Không nhầm write future success với peer đã xử lý request.

## 19. Tài liệu tham khảo

- [Netty Bootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html) — tạo client Channel và `connect()`.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `isActive`, `isWritable`, `writeAndFlush` và lifecycle.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — completion/failure của kết nối và I/O.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — callback bất đồng bộ.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — write từ context, executor và sự kiện.
- [Netty ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — thứ tự inbound/outbound.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS `handshakeFuture` và timeout.
- [Netty SslContextBuilder API](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html) — cấu hình TLS client.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — giới hạn và tách dòng.
- [Netty StringDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) — chuyển ByteBuf sang String.
- [Netty StringEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — chuyển String sang ByteBuf.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử pipeline và event.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — quản lý ownership ByteBuf.
- [Java CompletableFuture API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — compose kết quả bất đồng bộ và error handling.

**Kết luận:** Gửi request đúng thời điểm trong Netty đòi hỏi xác định **mốc readiness của giao thức**, không chỉ kiểm tra `Channel.isActive()` hoặc connect future thành công. Với protocol minh họa, TCP kết nối → (TLS handshake nếu có) → `HELLO 1` → `READY` → mới gửi `PING`. State machine, asynchronous future, timeout, framing, ownership và bounded queue bảo đảm request không bị gửi quá sớm, không treo vô hạn và không làm nghẽn EventLoop. Các ví dụ dùng Netty 4.x; Content QA chuyên môn và kiểm thử tích hợp thực tế thuộc các bước tiếp theo của quy trình.
