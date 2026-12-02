# Xây dựng TCP client và theo dõi kết quả connect

## 1. Một TCP client Netty thực sự cần biết điều gì?

Giả sử một chương trình Java cần kết nối tới dịch vụ TCP ở `127.0.0.1:9000`, gửi `PING` và nhận `PONG`. Nếu dùng socket blocking truyền thống, người mới học thường gọi `Socket.connect(...)` rồi chờ hàm trả về. Với Netty, thao tác kết nối được khởi động bằng **`Bootstrap.connect(...)`**, trả về **`ChannelFuture`** để theo dõi kết quả bất đồng bộ.

Điểm quan trọng nhất của bài:

> **Việc `connect()` trả về một `ChannelFuture` không đồng nghĩa kết nối đã thành công.** Future là đối tượng đại diện cho một thao tác đang diễn ra hoặc đã hoàn tất; phải kiểm tra kết quả của chính future đó.

Một TCP client đúng không chỉ gọi được `connect()`. Nó còn phải trả lời được:

- Khi nào kết nối thành công và có thể bắt đầu ghi dữ liệu?
- Khi thất bại, lấy nguyên nhân lỗi ở đâu?
- Kết nối mất bao lâu; timeout nào được áp dụng?
- Khi đối tác đóng socket hoặc đang đọc chậm, client phản ứng thế nào?
- Có được gọi `sync()` hay `await()` trong callback của EventLoop không?
- Sau khi Channel đóng, thread, buffer, request pending và các timer được dọn dẹp ra sao?
- Nếu muốn kết nối lại, làm sao tránh retry liên tục gây quá tải?

Bài học này thuộc chương **TCP client** của module **`RUNTIME_NETWORK_ENGINE_NETTY`**. Module hướng tới việc xây dựng client/server mạng bất đồng bộ với **EventLoop, Channel, pipeline handler, codec và TCP/UDP**, đồng thời thực hành quản lý **ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel** và **tránh chặn EventLoop**. Trong bài này, trọng tâm là **khởi tạo TCP client và theo dõi kết quả connect**; các chủ đề còn lại được liên hệ ở những ranh giới cần thiết.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của `Bootstrap`, `EventLoopGroup`, `NioSocketChannel`, `ChannelPipeline` và `ChannelFuture`.
2. Tạo một TCP client dùng **`Bootstrap.connect(host, port)`** với handler phù hợp.
3. Sử dụng `ChannelFutureListener` để xử lý **connect success, failure và cancellation** mà không chặn EventLoop.
4. Biết khi nào được phép dùng `sync()` trong **main/test thread**, và khi nào tuyệt đối tránh blocking.
5. Phân biệt **connect timeout**, **read timeout**, **idle timeout**, **write completion** và **TLS/application readiness**.
6. Gửi request qua pipeline có framing đúng, quản lý `Channel` và shutdown sạch.
7. Thiết kế chính sách retry, observability và kiểm thử connect với socket thật.

## 2. Các thành phần tham gia một lần kết nối

Một TCP client Netty điển hình gồm:

| Thành phần | Trách nhiệm | Lưu ý |
| --- | --- | --- |
| `Bootstrap` | Cấu hình và khởi động kết nối client | Dùng cho client, khác `ServerBootstrap` |
| `EventLoopGroup` | Cung cấp EventLoop quản lý I/O và task | Có thể dùng `NioEventLoopGroup` |
| `NioSocketChannel` | Cài đặt TCP Channel dùng Java NIO | Mỗi lần connect thông thường tạo Channel mới |
| `ChannelInitializer<SocketChannel>` | Lắp các handler cho Channel mới | Mỗi Channel cần decoder có state riêng |
| `ChannelPipeline` | Xử lý sự kiện inbound/outbound | Thứ tự handler quyết định codec nào chạy |
| `ChannelFuture` | Trạng thái kết quả của một thao tác bất đồng bộ | Kết quả connect nằm ở future do `connect()` trả về |
| `ChannelFutureListener` | Callback khi Future hoàn tất | Xử lý nhanh, không block EventLoop |
| `Channel.closeFuture()` | Báo lúc Channel đóng | Không phải kết quả connect ban đầu |

Luồng chính:

~~~mermaid
sequenceDiagram
    participant M as Main / Caller
    participant B as Bootstrap
    participant E as EventLoop
    participant N as Network
    participant H as Channel handler
    M->>B: connect(host, port)
    B->>E: Đăng ký Channel + khởi động connect
    B-->>M: ChannelFuture ngay, có thể còn pending
    E->>N: TCP connect
    alt Kết nối thành công
        N-->>E: TCP established
        E->>H: channelActive
        E-->>M: ConnectFuture success / listener
        M->>E: writeAndFlush(request)
    else Kết nối thất bại
        N-->>E: Refused / timed out / unavailable
        E-->>M: ConnectFuture failure / listener
    end
~~~

Sơ đồ thể hiện quan hệ logic, không cam kết thứ tự thời điểm tuyệt đối giữa callback `channelActive` và callback listener theo mọi transport/cấu hình. **Nguồn sự thật để quyết định connect thành công là Future của thao tác connect**, không phải thời gian trôi qua hoặc giả định dựa trên log.

## 3. TCP connect bất đồng bộ khác gì một `Socket.connect` blocking?

Với Java Socket blocking:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 3000);
    // Hàm connect đã trả về thành công.
}
~~~

Với Netty:

~~~java
ChannelFuture connectFuture = bootstrap.connect(host, port);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        // TCP connection đã thành công tại thời điểm callback.
    } else {
        Throwable failure = future.cause();
        // Ghi nhận và xử lý lỗi.
    }
});
~~~

Netty khởi động kết nối và báo kết quả **sau** thông qua `ChannelFuture`. Phần lớn công việc I/O do EventLoop thực hiện, giúp một số lượng thread tương đối nhỏ phục vụ nhiều kết nối.

### Future là một trạng thái, không phải kết quả mặc định

| Trạng thái | Phương thức kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Chưa xong | `!future.isDone()` | Kết nối còn pending |
| Hoàn tất và thành công | `future.isSuccess()` | Connect operation success |
| Hoàn tất và thất bại | `future.isDone() && !future.isSuccess() && !future.isCancelled()` | Có thể xem `future.cause()` |
| Bị hủy | `future.isCancelled()` | Future bị cancel; cần xử lý cleanup |
| Channel vẫn hoạt động | `future.channel().isActive()` | Trạng thái Channel ở thời điểm được kiểm tra; có thể đổi ngay sau đó |

**Đừng viết**:

~~~java
ChannelFuture f = bootstrap.connect(host, port);
System.out.println("Connected!"); // SAI: chưa kiểm tra f.
f.channel().writeAndFlush(request); // Có thể write khi connect chưa xong.
~~~

Việc Netty có thể buffer một số write trong lúc Channel chưa active không biến đây thành mẫu thiết kế an toàn. Với client nghiệp vụ, nên **chỉ bắt đầu trao đổi application message sau connect success** và sau **TLS/handshake ứng dụng** nếu giao thức yêu cầu.

## 4. Cấu hình Bootstrap cho TCP client

Đoạn cấu hình cơ bản:

~~~java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ChannelPipeline p = ch.pipeline();
            p.addLast("frame", new LineBasedFrameDecoder(4096));
            p.addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8));
            p.addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8));
            p.addLast("business", new ClientMessageHandler());
        }
    });
~~~

Các class Java trong đoạn trích cần import tương ứng từ Netty. `ClientMessageHandler` là handler do ứng dụng tạo, không phải API dựng sẵn. Một triển khai đầy đủ sẽ xuất hiện ở mục tiếp theo.

### Giải thích chuỗi cấu hình

1. `group(group)` chỉ định EventLoopGroup quản lý client Channel.
2. `channel(NioSocketChannel.class)` chọn transport TCP dùng Java NIO.
3. `CONNECT_TIMEOUT_MILLIS` đặt ngưỡng timeout cho thao tác kết nối.
4. `TCP_NODELAY` yêu cầu socket hạn chế cơ chế gom các gói nhỏ do Nagle (không đồng nghĩa loại bỏ buffering của Netty hoặc TCP).
5. `SO_KEEPALIVE` bật TCP keepalive của hệ điều hành; không thay thế application heartbeat.
6. `handler(...)` khai báo cách lắp pipeline cho **mỗi Channel** mới.

### `Bootstrap` khác `ServerBootstrap`

| Client | Server |
| --- | --- |
| `new Bootstrap()` | `new ServerBootstrap()` |
| `group(clientEventLoops)` | `group(bossGroup, workerGroup)` |
| `channel(NioSocketChannel.class)` | `channel(NioServerSocketChannel.class)` |
| `handler(...)` | Thường dùng `childHandler(...)` |
| `connect(remoteAddress)` | `bind(localAddress)` |
| Future kết nối | Future bind/lắng nghe |

Client **không gọi `bind()` để tạo kết nối tới server**. Mặc định hệ điều hành chọn địa chỉ IP/port local phù hợp khi connect; nếu hệ thống nhiều network interface, có thể cân nhắc cấu hình local address tường minh nhưng phải hiểu routing và các giới hạn của môi trường.

## 5. Vì sao TCP client vẫn cần codec/framing?

TCP là **luồng byte**. Một lời gọi `writeAndFlush("PING\n")` không tương ứng chắc chắn với một `channelRead` ở server. Client cũng có thể nhận nhiều phản hồi trong cùng một raw ByteBuf, hoặc một phản hồi bị chia qua nhiều lần đọc.

Ví dụ giao thức học tập dùng **dòng kết thúc bằng LF (`\n`)**:

~~~text
Client gửi:  PING\n
Server trả: PONG\n

Inbound raw TCP bytes:
  read #1: P
  read #2: ON
  read #3: G\n

LineBasedFrameDecoder: phát một frame \"PONG\"
StringDecoder:         chuyển ByteBuf -> String \"PONG\"
ClientMessageHandler:  xử lý một response
~~~

### Thứ tự handler

~~~text
HEAD
   |
   v
LineBasedFrameDecoder       inbound ByteBuf raw -> 1 frame
   |
StringDecoder               inbound ByteBuf frame -> String
   |
StringEncoder               outbound String -> ByteBuf
   |
ClientMessageHandler        inbound String -> kết quả nghiệp vụ
   |
TAIL
~~~

**StringEncoder** nằm trên outbound path khi business gọi `ctx.writeAndFlush(String)` từ handler phía sau nó. **LineBasedFrameDecoder** và `StringDecoder` là inbound handlers; chúng không mã hóa request outbound.

Với protocol length-prefix hoặc nhị phân, thay line framing bằng `LengthFieldBasedFrameDecoder` và dùng `LengthFieldPrepender` hoặc encoder phù hợp. **Không coi một lần `channelRead` là một message**, kể cả khi chạy thử trên localhost.

## 6. Ví dụ hoàn chỉnh: `TcpPingClient`

Ví dụ bên dưới dùng **Netty 4.1.x** và Java 8+ với API phổ biến. Client:

- Khởi tạo `NioEventLoopGroup` và `Bootstrap`.
- Cài pipeline giải mã phản hồi theo dòng.
- Gọi `bootstrap.connect(host, port)` bất đồng bộ.
- Đăng ký listener để quan sát connect success/failure.
- Chỉ gửi `PING\n` sau khi connect thành công.
- Đọc `PONG`, ghi log rồi đóng Channel.
- Đóng khi có exception hoặc read timeout.
- Chờ close ở **main thread**, shutdown group sạch.

**TcpPingClient.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TcpPingClient {
    private static final int CONNECT_TIMEOUT_MS = 3000;
    private static final int MAX_LINE_BYTES = 4096;

    static final class ClientMessageHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            System.out.println("Response: " + message);
            // Demo xử lý đúng một phản hồi rồi đóng kết nối.
            ctx.close();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("Channel inactive");
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client pipeline error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0 ? args[0] : "127.0.0.1";
        int port = args.length > 1
            ? Integer.parseInt(args[1]) : 9000;

        // Một group có thể quản lý nhiều Channel; ví dụ này có một.
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        CONNECT_TIMEOUT_MS)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("readTimeout",
                            new ReadTimeoutHandler(5, TimeUnit.SECONDS));
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(MAX_LINE_BYTES));
                        p.addLast("textDecoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("textEncoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("responseHandler",
                            new ClientMessageHandler());
                    }
                });

            long startedAtNanos = System.nanoTime();
            ChannelFuture connectFuture = bootstrap.connect(host, port);

            // Đăng ký listener; callback không block EventLoop.
            connectFuture.addListener((ChannelFutureListener) future -> {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAtNanos);

                if (future.isCancelled()) {
                    System.err.println("Connect cancelled after "
                        + elapsedMs + " ms");
                    future.channel().close();
                    return;
                }

                if (!future.isSuccess()) {
                    System.err.println("Connect failed after "
                        + elapsedMs + " ms: " + future.cause());
                    future.channel().close();
                    return;
                }

                Channel channel = future.channel();
                System.out.println("TCP connected to "
                    + channel.remoteAddress() + " in "
                    + elapsedMs + " ms");

                // Chỉ gửi request SAU kết quả connect success.
                channel.writeAndFlush("PING\n")
                    .addListener((ChannelFutureListener) writeFuture -> {
                        if (!writeFuture.isSuccess()) {
                            System.err.println("Write failed: "
                                + writeFuture.cause());
                            writeFuture.channel().close();
                        }
                    });
            });

            // Đây là MAIN thread. Không gọi sync() từ EventLoop!
            connectFuture.channel().closeFuture().sync();
        } finally {
            // Chỉ MAIN thread chờ shutdown; không để leak EventLoop threads.
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### Chạy ví dụ thế nào?

Chạy một TCP server hiểu newline-delimited text trên localhost port 9000 trước, ví dụ một server Netty echo ứng dụng đơn giản trả `PONG\n` khi nhận `PING\n`.

Đảm bảo project Java có dependency Netty 4.1.x đồng bộ giữa các module. Tên artifact phổ biến cho demo nhỏ là **`io.netty:netty-all`** (chọn một phiên bản 4.1.x hiện có, không trộn các bản Netty khác nhau). Nếu dùng Gradle/Maven trong project thật, khai báo artifact/version theo dependency management hiện hành của project.

Khi kết nối và có phản hồi:

~~~text
TCP connected to /127.0.0.1:9000 in 6 ms
Response: PONG
Channel inactive
~~~

Các con số thời gian ở đây **chỉ minh họa**, không phải benchmark hay kết quả chạy đã được xác minh. Nếu không có process listen ở port 9000, listener phải đi vào nhánh **connect failure** với `future.cause()`; chương trình vẫn shutdown group.

### Bước qua từng callback

1. Main thread cấu hình Bootstrap và gọi `connect()`.
2. Netty tạo Channel, đăng ký EventLoop, khởi động TCP connect.
3. `connect()` trả ngay `ChannelFuture`; main thread đăng ký listener.
4. Khi connect hoàn tất, listener nhận **success/cancel/failure**.
5. Nếu success, callback gọi `channel.writeAndFlush("PING\n")`.
6. `StringEncoder` chuyển String thành ByteBuf; TCP transport ghi bytes.
7. `LineBasedFrameDecoder` giữ dữ liệu đến cho đến khi có newline, rồi phát một frame.
8. `StringDecoder` tạo String; business handler nhận một message và đóng Channel.
9. `closeFuture` hoàn tất; main thread tiếp tục và shutdown EventLoopGroup.

### Vì sao không dùng `connectFuture.sync()` ngay trong listener?

Listener đã được gọi **khi Future hoàn tất**, nên `sync()` ở đó không mang thêm giá trị. Nguy hiểm hơn, nếu listener chờ một **Future khác cần EventLoop hiện tại xử lý**, nó có thể gây deadlock hoặc kéo dài event-loop lag. Quy tắc an toàn: **trên EventLoop chỉ dùng listener/callback hoặc scheduling, không block**.

## 7. Theo dõi kết quả connect bằng ChannelFuture

### 7.1. Phân biệt `isDone()` và `isSuccess()`

~~~java
ChannelFuture future = bootstrap.connect(host, port);

future.addListener((ChannelFutureListener) f -> {
    // Tại đây, f đã hoàn tất.
    if (f.isSuccess()) {
        reportSuccess(f.channel());
    } else if (f.isCancelled()) {
        reportCancelled();
    } else {
        reportFailure(f.cause());
    }
});
~~~

`reportSuccess`, `reportCancelled` và `reportFailure` là hàm giả định của ứng dụng để minh họa cấu trúc callback.

**`isDone()` chỉ nói thao tác đã hoàn tất**, không phân biệt thành công, thất bại hay hủy. Chỉ dùng `isSuccess()` để kết luận kết nối thành công.

### 7.2. `cause()` cho biết lý do thất bại

Trong nhánh failure, `future.cause()` thường mang một `Throwable` có thể là `ConnectException`, `ConnectTimeoutException`, lỗi DNS hoặc lỗi transport khác tùy giai đoạn và môi trường.

~~~java
if (!future.isSuccess() && !future.isCancelled()) {
    Throwable cause = future.cause();
    System.err.println("Connect failure: "
        + (cause == null ? "unknown" : cause.toString()));
}
~~~

Không tự khẳng định mọi kết nối thất bại đều do server down. Các nguyên nhân có thể bao gồm **DNS, routing, firewall, connection refused, tài nguyên cục bộ, cấu hình socket hoặc timeout**.

### 7.3. Gắn nhiều listener trên cùng Future

Có thể tách phần metrics khỏi phần business:

~~~java
long started = System.nanoTime();
ChannelFuture f = bootstrap.connect(host, port);

f.addListener((ChannelFutureListener) done -> {
    long nanos = System.nanoTime() - started;
    recordConnectLatency(nanos, done.isSuccess());
});

f.addListener((ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        initializeSession(done.channel());
    } else {
        handleConnectFailure(done.cause());
    }
});
~~~

Các tên hàm `recordConnectLatency`, `initializeSession` và `handleConnectFailure` là API do ứng dụng tự định nghĩa. Việc tách listener là hợp lệ, nhưng **không dựa vào một thứ tự callback mơ hồ để thiết lập phụ thuộc nghiệp vụ**. Nếu bước B cần kết quả bước A, gọi B từ cuối A hoặc chuỗi Future một cách tường minh.

### 7.4. Future của connect khác Future của write và close

~~~java
ChannelFuture connect = bootstrap.connect(host, port);

connect.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) return;

    Channel ch = f.channel();

    ChannelFuture write = ch.writeAndFlush("PING\n");
    write.addListener((ChannelFutureListener) wf -> {
        if (!wf.isSuccess()) {
            wf.channel().close();
        }
    });

    ch.closeFuture().addListener(
        (ChannelFutureListener) closed ->
            System.out.println("Channel closed"));
});
~~~

Ba Future này trả lời **ba câu hỏi khác nhau**:

| Future | Khi nào hoàn tất? | Không chứng minh điều gì? |
| --- | --- | --- |
| `connectFuture` | TCP connect thành công hoặc thất bại/hủy | Không chứng minh TLS/app handshake hoặc response |
| `writeFuture` | Thao tác ghi của Netty hoàn tất hoặc lỗi | Không chứng minh peer đã xử lý request |
| `closeFuture` | Channel đã đóng | Không nói kết nối ban đầu có thành công hay không |

Ngay cả khi `writeFuture.isSuccess()`, peer có thể đóng connection trước khi parse/ACK; nếu cần xác nhận nghiệp vụ, client phải đợi **response tương ứng** với request ID và timeout riêng.

## 8. `channelActive` có thay thế connect listener không?

**`channelActive(ChannelHandlerContext)`** là inbound callback thông báo Channel trở nên active. Trong một TCP client, nó thường xuất hiện khi kết nối được thiết lập.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    System.out.println("Channel active: " + ctx.channel().remoteAddress());
    ctx.fireChannelActive();
}
~~~

Đây là điểm thích hợp để bắt đầu những hành vi **gắn với lifecycle Channel** nếu protocol không cần chờ một handshake khác. Tuy nhiên, **kết quả của một lần gọi connect cụ thể vẫn nên được theo dõi bằng ChannelFuture trả về từ connect**.

| `connectFuture` listener | `channelActive` |
| --- | --- |
| Quan sát operation success/failure của `connect(...)` | Quan sát lifecycle active của Channel |
| Có nhánh failure và `cause()` | Không nhận callback active nếu connect thất bại |
| Hữu ích cho caller, metrics, retry | Hữu ích cho handler, hoạt động mỗi Channel |
| Không tự bảo đảm protocol readiness | Cũng không tự bảo đảm TLS/handshake readiness |

**Tránh gửi request trùng**: nếu `channelActive()` đã gửi PING và listener connect success cũng gửi PING, server sẽ nhận hai request. Nên chọn **một nơi duy nhất** khởi tạo application traffic, hoặc có state gate/idempotency rõ ràng.

## 9. Timeout của một TCP client

Có nhiều timeout phục vụ các giai đoạn khác nhau. Không thể dùng duy nhất `CONNECT_TIMEOUT_MILLIS` để bảo vệ toàn bộ request.

| Timeout | Bắt đầu và kết thúc | Cách triển khai điển hình |
| --- | --- | --- |
| **DNS resolution** | Lúc phân giải hostname đến khi có địa chỉ/kết quả lỗi | Resolver và timeout riêng nếu cần |
| **TCP connect** | Khởi động connect tới khi established hoặc lỗi | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| **TLS handshake** | Bắt đầu TLS đến khi TLS handshake complete/fail | `SslHandler` và handshake timeout |
| **Application handshake** | HELLO đến khi protocol sẵn sàng | Scheduled task/`Promise` của ứng dụng |
| **Read timeout** | Không có inbound read trong khoảng giới hạn | `ReadTimeoutHandler` |
| **Idle timeout** | Không có inbound/outbound I/O theo chính sách | `IdleStateHandler` |
| **Per-request deadline** | Gửi request đến khi có response/ACK tương ứng | Timer theo request ID |
| **Shutdown grace** | Bắt đầu đóng ứng dụng đến khi sạch tài nguyên | Quản lý Channel và EventLoopGroup |

### 9.1. CONNECT_TIMEOUT_MILLIS

~~~java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000);
~~~

Nếu TCP connect không hoàn tất trước ngưỡng, Future có thể thất bại với `ConnectTimeoutException`. Nhưng **connection refused** thường xảy ra nhanh hơn, không cần chờ hết timeout. Đây là timeout cho **connect operation**, không có nghĩa read cũng tự timeout sau 3000 ms.

### 9.2. ReadTimeoutHandler

~~~java
pipeline.addLast("readTimeout",
    new ReadTimeoutHandler(5, TimeUnit.SECONDS));
~~~

Handler theo dõi khoảng thời gian **không có inbound read activity**. Nó hữu ích để phát hiện một kết nối im lặng, nhưng khác với deadline của request cụ thể.

Giả sử có một request đang đợi trong 10 giây, server liên tục gửi heartbeat nhỏ mỗi giây. Read timeout có thể không kích hoạt vì vẫn có inbound data, trong khi request thực tế đã vượt deadline. Bởi vậy **per-request timeout** nên được kiểm soát độc lập khi giao thức có request ID.

### 9.3. Timeout của DNS

Nếu truyền hostname thay vì IP, thao tác kết nối có thể bao gồm bước **phân giải DNS** trước khi có socket address. DNS resolution không nhất thiết chịu cùng giới hạn thời gian với TCP connect, tùy resolver và API sử dụng. Theo dõi riêng **DNS latency** và **TCP connect latency** khi yêu cầu SLO chính xác.

### 9.4. Không dùng Thread.sleep trong EventLoop để làm timeout

Sai:

~~~java
connectFuture.addListener((ChannelFutureListener) f -> {
    Thread.sleep(3000); // SAI: có thể chặn EventLoop.
});
~~~

Đúng là lập lịch hoặc listener:

~~~java
ScheduledFuture<?> deadline = group.next().schedule(
    () -> onTimeout(),
    3, TimeUnit.SECONDS);
~~~

`onTimeout()` là callback ứng dụng; nó phải kiểm tra state hiện tại và hủy/đóng thao tác theo policy. **Không thể chỉ schedule timeout mà quên cancel timer sau success/failure**, vì timer muộn có thể đóng nhầm connection tốt.

## 10. Từ TCP connect tới application readiness

Trong hệ thống thực tế, trạng thái **TCP_CONNECTED** chỉ là một bước:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: bootstrap.connect()
    CONNECTING --> TCP_CONNECTED: connectFuture success
    CONNECTING --> FAILED: connectFuture failure / cancel
    TCP_CONNECTED --> TLS_HANDSHAKING: TLS enabled
    TCP_CONNECTED --> APP_HANDSHAKING: plaintext protocol
    TLS_HANDSHAKING --> APP_HANDSHAKING: TLS handshake success
    TLS_HANDSHAKING --> FAILED: handshake failure
    APP_HANDSHAKING --> READY: protocol negotiation success
    APP_HANDSHAKING --> FAILED: reject / timeout
    READY --> CLOSED: remote close / local close
    FAILED --> CLOSED: cleanup
~~~

Nếu protocol không dùng TLS hoặc application handshake, có thể chuyển trực tiếp từ TCP_CONNECTED sang READY theo quy tắc của ứng dụng. **Không gửi credentials, application command nhạy cảm hoặc request đòi hỏi session readiness khi chỉ mới TCP_CONNECTED**.

### EventLoop và memory visibility

Những callback I/O trên một Channel thường chạy trên EventLoop được gán cho Channel; không nên chia sẻ mutable session state không đồng bộ giữa nhiều thread. Khi một worker thread khác muốn gửi data:

~~~java
channel.eventLoop().execute(() -> {
    if (channel.isActive() && sessionIsReady()) {
        channel.writeAndFlush(message);
    }
});
~~~

`sessionIsReady()` và `message` là state/object của ứng dụng. Scheduling lên EventLoop giúp quản lý state nhất quán, nhưng **không làm biến mất mọi race**: Channel có thể đóng sau check, nên vẫn phải theo dõi **writeFuture**.

Khi chuyển xử lý sang executor ngoài EventLoop, không giữ `ByteBuf` qua thread boundary mà không quản lý reference. Nếu có thể, decode thành POJO bất biến rồi chuyển POJO để giảm rủi ro ownership.

## 11. Đóng Channel, shutdown EventLoopGroup và xử lý lỗi vòng đời

### 11.1. Ai sở hữu tài nguyên nào?

| Tài nguyên | Được tạo khi nào? | Ai cần dọn? |
| --- | --- | --- |
| `EventLoopGroup` | Khi tạo TCP client runtime | Thành phần sở hữu runtime; gọi `shutdownGracefully()` |
| `Bootstrap` | Khi cấu hình client | Là object cấu hình, không có `close()` riêng |
| `Channel` | Khi `connect()` tạo Channel | Đóng khi hoàn tất, thất bại, stop hoặc timeout theo policy |
| `ByteBuf` outbound | Khi encoder hoặc caller cấp phát | Ownership chuyển sang Netty khi write; không release trùng |
| Timer retry/request | Khi schedule | Hủy khi không còn cần hoặc khi stop |
| Pending request Promise | Khi gửi request có response | Hoàn tất thành công hoặc thất bại trên close/timeout |
| Session/Authentication state | Sau TCP/TLS/app handshake | Dọn khi Channel inactive |

`shutdownGracefully()` là **bất đồng bộ**: nó trả Future đại diện cho kết quả shutdown. Trong CLI demo, có thể gọi `.sync()` ở main thread để không thoát chương trình khi vẫn còn thread Netty. Trong server/service dài hạn, shutdown theo lifecycle của ứng dụng và đợi ở thread quản lý phù hợp.

### 11.2. Đóng Channel không giống shutdown Group

~~~java
Channel channel = connectFuture.channel();
channel.close();              // Đóng một Channel.

group.shutdownGracefully();   // Dừng toàn bộ group khi không còn cần.
~~~

Trong connection pool hoặc nhiều outbound TCP connections, **không shutdown EventLoopGroup sau mỗi Channel close**. Nên dùng một group chia sẻ phù hợp, đóng từng Channel khi cần, và shutdown group một lần ở giai đoạn dừng toàn bộ client service.

### 11.3. Không gọi `closeFuture().sync()` bên trong EventLoop

Sai:

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // SAI: chặn thread xử lý I/O của Channel.
    ctx.channel().closeFuture().syncUninterruptibly();
}
~~~

Đúng:

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.channel().closeFuture().addListener(
        (ChannelFutureListener) closed ->
            System.out.println("Closed: " + closed.channel().id()));
    ctx.fireChannelActive();
}
~~~

Lưu ý: callback close dùng để ghi nhận và dọn state **không blocking**. Chỉ có một thread quản lý riêng ngoài EventLoop mới nên chờ bằng `.sync()` nếu ứng dụng cần điểm đồng bộ.

### 11.4. Failure trong pipeline khác failure của connect

Một TCP connect đã thành công vẫn có thể gặp:

- Peer chủ động đóng connection.
- Read timeout vì không có response.
- Protocol decoder gặp frame sai.
- TLS handshake thất bại.
- Outbound write thất bại.
- Application request timeout hoặc session hết hạn.

**Không ghi mọi lỗi này thành `connect_failed`**. Nên phân loại giai đoạn phát sinh và dùng `channelInactive`, `exceptionCaught`, writeFuture hoặc request deadline để ghi nhận chính xác.

## 12. Retry kết nối: khi nào nên và không nên?

Một client production thường cần kết nối lại nếu server restart hoặc mạng gián đoạn. Tuy nhiên retry thiếu giới hạn có thể khiến nhiều client đồng thời đập vào một server đang quá tải.

### 12.1. Phân loại lỗi trước khi retry

| Tình huống | Có nên retry? | Giải thích |
| --- | --- | --- |
| TCP connection refused do server tạm ngừng | Có, với backoff và giới hạn | Server có thể quay lại |
| Connect timeout hoặc route tạm thời lỗi | Có thể | Giới hạn tổng thời gian, tránh retry storm |
| DNS lookup thất bại tạm thời | Có thể | Phân biệt lỗi tạm thời và hostname cấu hình sai |
| Hostname/port sai do configuration | Không nên retry vô hạn | Cần sửa cấu hình |
| TLS certificate validation thất bại | Không tự hạ bảo mật để retry | Cần sửa trust/identity hoặc cấu hình |
| Application handshake reject version | Không retry y nguyên vô hạn | Client/server không tương thích |
| Authentication bị từ chối | Không spam retry | Cần refresh token/credential theo chính sách |
| Server trả overload/retry-after | Retry theo policy server | Tôn trọng backoff/retry-after, circuit breaker |

### 12.2. Exponential backoff có jitter

Một chính sách đơn giản:

\[
\text{baseDelay}(n)
= \min(\text{maxDelay},\ \text{initialDelay}\times 2^{n-1})
\]

Sau đó chọn delay ngẫu nhiên trong một khoảng quanh baseDelay để nhiều client không retry cùng lúc.

Ví dụ:

| Lần thất bại | Base delay | Jitter ví dụ |
| ---: | ---: | --- |
| 1 | 200 ms | 100–200 ms |
| 2 | 400 ms | 200–400 ms |
| 3 | 800 ms | 400–800 ms |
| 4 | 1.600 ms | 800–1.600 ms |
| 5 | 3.200 ms | 1.600–3.200 ms |

Các delay này **minh họa cấu hình**, không phải giá trị bắt buộc. Production chọn theo SLO, tải server, giới hạn timeout và kiểu lỗi. Giữ tổng số attempts hoặc tổng deadline có giới hạn.

### 12.3. Một triển khai retry không blocking

Để tránh state race, đoạn ví dụ đưa mọi thay đổi state của retry controller về **một EventLoop điều phối**. `Bootstrap` và `EventLoopGroup` được tạo bên ngoài; controller không tự shutdown group nếu đó là tài nguyên dùng chung.

**RetryingConnector.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;

import java.net.SocketAddress;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

final class RetryingConnector {
    private static final int MAX_ATTEMPTS = 5;

    private final Bootstrap bootstrap;
    private final EventLoop controlLoop;
    private final SocketAddress remote;
    private final Consumer<Channel> onConnected;
    private final Consumer<Throwable> onFailed;

    // Các field này chỉ được đọc/ghi trên controlLoop.
    private int attempts;
    private boolean stopped;
    private ChannelFuture currentConnect;
    private ScheduledFuture<?> retryTimer;

    RetryingConnector(Bootstrap bootstrap, EventLoopGroup group,
                      SocketAddress remote,
                      Consumer<Channel> onConnected,
                      Consumer<Throwable> onFailed) {
        this.bootstrap = bootstrap;
        this.controlLoop = group.next();
        this.remote = remote;
        this.onConnected = onConnected;
        this.onFailed = onFailed;
    }

    void start() {
        controlLoop.execute(this::attemptConnect);
    }

    void stop() {
        controlLoop.execute(() -> {
            stopped = true;
            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }
            if (currentConnect != null) {
                // Không dùng sync(): chỉ khởi động close bất đồng bộ.
                currentConnect.channel().close();
            }
        });
    }

    private void attemptConnect() {
        if (stopped) return;

        attempts++;
        final int attemptNumber = attempts;
        ChannelFuture f = bootstrap.connect(remote);
        currentConnect = f;

        f.addListener((ChannelFutureListener) done -> {
            // Listener có thể chạy trên EventLoop khác controlLoop.
            controlLoop.execute(
                () -> handleResult(done, attemptNumber));
        });
    }

    private void handleResult(ChannelFuture result, int attemptNumber) {
        if (stopped) {
            result.channel().close();
            return;
        }

        if (result.isSuccess()) {
            onConnected.accept(result.channel());
            return;
        }

        Throwable cause = result.cause();
        if (result.isCancelled() || attemptNumber >= MAX_ATTEMPTS) {
            onFailed.accept(cause != null
                ? cause
                : new IllegalStateException("Connect cancelled"));
            return;
        }

        long exponential = 200L << Math.min(attemptNumber - 1, 4);
        long baseDelayMs = Math.min(exponential, 5000L);
        long delayMs = ThreadLocalRandom.current().nextLong(
            baseDelayMs / 2, baseDelayMs + 1);

        retryTimer = controlLoop.schedule(
            this::attemptConnect, delayMs, TimeUnit.MILLISECONDS);
    }
}
~~~

**Điều kiện sử dụng:** Không shutdown `EventLoopGroup` trong khi controller còn retry timer; gọi `stop()` và phối hợp dừng group đúng lifecycle. Nếu một lần `bootstrap.connect(...)` ném lỗi đồng bộ do cấu hình sai trước khi trả future, caller cần bắt/đóng và báo lỗi thay vì retry mù. Hàm callback `onConnected/onFailed` phải nhanh, không block và cần policy xử lý exception của chính callback.

Đây là **retry khi chưa kết nối được**, không phải tự động retry mọi business request sau khi connection đứt. Một request như “chuyển tiền” có thể đã được server xử lý nhưng client mất response; gửi lại nguyên request mà không có idempotency key có thể gây thực hiện trùng.

### 12.4. Sau khi kết nối đã thành công

Đoạn controller trên hoàn thành nhiệm vụ khi `onConnected` được gọi. Nếu cần reconnect khi **Channel đã từng active rồi bị đóng**, hãy thiết kế lớp quản lý session riêng để:

1. Theo dõi `channel.closeFuture()`.
2. Phân biệt intentional shutdown với unexpected close.
3. Không để một Channel có nhiều reconnect timer trùng nhau.
4. Cấp Channel mới mỗi lần connect; không cố gọi `connect()` lại trên một Channel đã đóng.
5. Tạo mới decoder có state, TLS handler và per-connection application state.
6. Không gửi lại pending request nếu chưa có chính sách idempotency/correlation.

## 13. Quan sát connect: logs, metrics và tracing

### 13.1. Đo latency theo đúng giai đoạn

~~~java
long startNanos = System.nanoTime();
ChannelFuture future = bootstrap.connect(host, port);

future.addListener((ChannelFutureListener) result -> {
    long elapsedNanos = System.nanoTime() - startNanos;
    long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

    if (result.isSuccess()) {
        System.out.println("connect_success duration_ms=" + elapsedMillis);
    } else if (result.isCancelled()) {
        System.out.println("connect_cancelled duration_ms=" + elapsedMillis);
    } else {
        System.out.println("connect_failed duration_ms=" + elapsedMillis
            + " error_type=" + classify(result.cause()));
    }
});
~~~

`classify(Throwable)` là hàm do ứng dụng viết để nhóm nguyên nhân lỗi. Nên lấy **`System.nanoTime()`** cho đo khoảng thời gian, không trừ trực tiếp `System.currentTimeMillis()` nếu cần tránh ảnh hưởng đồng hồ hệ thống thay đổi.

### 13.2. Những metric có ích

| Metric | Loại | Mục đích |
| --- | --- | --- |
| `tcp_connect_attempts_total` | Counter | Số lần khởi động connect |
| `tcp_connect_success_total` | Counter | Số connect thành công |
| `tcp_connect_failures_total{reason}` | Counter | Phân tích refused/timeout/DNS/other |
| `tcp_connect_duration_seconds` | Histogram | p50/p95/p99 connect latency |
| `tcp_connections_active` | Gauge | Số Channel hiện active |
| `tcp_connects_inflight` | Gauge | Số connect chưa hoàn tất |
| `tcp_connection_retries_total` | Counter | Tần suất reconnect |
| `tcp_channel_lifetime_seconds` | Histogram | Tuổi thọ kết nối |
| `tcp_write_failures_total` | Counter | Lỗi outbound write |
| `tcp_read_timeouts_total` | Counter | Kết nối active nhưng không đọc được dữ liệu |
| `eventloop_pending_tasks` | Gauge nếu metric phù hợp | Backlog công việc EventLoop |

Đặt tag theo **service/cluster/target-group**, không gắn mỗi ephemeral port, request ID hoặc từng raw IP làm label nếu gây **high cardinality**. Trong logs, có thể ghi Channel ID và remote address theo policy bảo mật, nhưng tránh ghi credential/token hoặc payload nhạy cảm.

### 13.3. Trace tách connect và request

~~~text
client.operation
  |
  +-- dns.resolve (nếu hostname)
  +-- tcp.connect
  +-- tls.handshake (nếu bật TLS)
  +-- application.handshake (nếu cần)
  +-- request.write
  +-- response.wait
  +-- response.decode
~~~

Một trace “request timeout 30 giây” chỉ ghi `tcp.connect=5 ms` sẽ không đủ để điều tra nếu phần còn lại bị chậm do server hoặc queue. Nên có các mốc riêng.

### 13.4. Sự kiện quan trọng khi điều tra lỗi

Trong listener và pipeline, log:

- `connect_start`, `connect_success` hoặc `connect_failed`.
- Channel ID, target group, attempt number và latency.
- Exception class và thông báo đã lọc thông tin nhạy cảm.
- TLS handshake success/failure riêng.
- `channelInactive` và thời điểm close.
- Connect retry policy đang dùng và lý do dừng retry.
- Số request outstanding khi Channel đóng.

Không thực hiện logging đồng bộ có khối lượng lớn trong EventLoop; ưu tiên logging mức phù hợp, sampling và async appender nếu lưu lượng cao.

## 14. TLS: TCP connected chưa đồng nghĩa đường truyền an toàn đã sẵn sàng

Nếu server yêu cầu TLS, **TCP connect success mới chỉ nói socket đã kết nối**. Client còn phải chờ TLS handshake thành công trước khi gửi dữ liệu ứng dụng có yêu cầu bảo mật.

Một pipeline cơ bản:

~~~java
SslContext tlsContext = SslContextBuilder.forClient().build();

bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        SslHandler ssl = tlsContext.newHandler(ch.alloc(), host, port);
        ch.pipeline().addLast("tls", ssl);
        ch.pipeline().addLast("frame",
            new LineBasedFrameDecoder(4096));
        ch.pipeline().addLast("decoder",
            new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("encoder",
            new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("business",
            new ClientMessageHandler());
    }
});
~~~

Ở đây cần imports `SslContext`, `SslContextBuilder`, `SslHandler` từ `io.netty.handler.ssl.*` và codec/channel classes đã thấy. Khởi tạo TLS context trước khi tạo Channels; `SslHandler` là **instance riêng từng Channel**, không chia sẻ một SslHandler có state.

Listener connect và TLS:

~~~java
ChannelFuture connect = bootstrap.connect(host, port);

connect.addListener((ChannelFutureListener) tcp -> {
    if (!tcp.isSuccess()) {
        reportTcpConnectFailure(tcp.cause());
        return;
    }

    Channel ch = tcp.channel();
    SslHandler ssl = ch.pipeline().get(SslHandler.class);

    ssl.handshakeFuture().addListener(tls -> {
        if (tls.isSuccess()) {
            // Nếu protocol cần application handshake, chờ tiếp.
            ch.writeAndFlush("PING\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } else {
            reportTlsHandshakeFailure(tls.cause());
            ch.close();
        }
    });
});
~~~

`reportTcpConnectFailure` và `reportTlsHandshakeFailure` là hàm ứng dụng. **Không thay trust manager bằng kiểu “tin mọi certificate” cho production**. Client phải thực hiện **xác minh certificate chain và định danh hostname** theo yêu cầu bảo mật; dùng hostname đúng khi tạo TLS handler và xác minh cấu hình endpoint identification. Đối với JDK SSLEngine, có thể cấu hình `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` khi phù hợp; chi tiết phụ thuộc `SslProvider` được triển khai.

### ALPN và handshake ứng dụng

Nếu server hỗ trợ nhiều protocol trên một TLS port, ALPN có thể chọn protocol identifier trong TLS handshake. Nếu protocol còn thương lượng version/capability ở tầng ứng dụng, chỉ chuyển sang application READY sau khi cả **TLS handshake** và **application handshake** hoàn tất.

Không tái sử dụng `connectFuture.isSuccess()` làm trạng thái “đã xác thực TLS”.

## 15. Backpressure, ByteBuf và ghi dữ liệu sau connect

### 15.1. Gửi thành công không đồng nghĩa server đã xử lý

Sau connect:

~~~java
channel.writeAndFlush("PING\n")
    .addListener((ChannelFutureListener) write -> {
        if (!write.isSuccess()) {
            System.err.println("Write failed: " + write.cause());
            write.channel().close();
        }
    });
~~~

Nếu writeFuture success, thao tác ghi ở phía Netty đã hoàn tất theo contract, nhưng ứng dụng vẫn cần **response/ACK** nếu muốn biết server nhận và xử lý PING.

### 15.2. Khi client gửi nhanh hơn mạng nhận

Một Channel có **outbound buffer**. Nếu ứng dụng đưa message vào buffer nhanh hơn transport đẩy đi, số byte pending có thể tăng.

~~~java
bootstrap.option(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Theo dõi `channel.isWritable()` và `channelWritabilityChanged(...)` để điều tiết nguồn phát. Watermark **không phải hard cap tuyệt đối cho memory**, vì producer vẫn có thể tiếp tục enqueue vô hạn. Cần thêm giới hạn số request/byte outstanding và queue bounded ở tầng ứng dụng.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    updateProducerDemand(writable);
    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerDemand` là hàm ứng dụng. Không dùng vòng lặp `while (!channel.isWritable())` hoặc `Thread.sleep(...)` trong EventLoop để chờ.

### 15.3. Ownership khi tự gửi ByteBuf

Nếu gọi:

~~~java
ByteBuf payload = Unpooled.copiedBuffer(
    "PING\n", StandardCharsets.UTF_8);
channel.writeAndFlush(payload)
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

ownership của buffer đã được chuyển cho outbound pipeline. **Không gọi `payload.release()` ngay sau writeAndFlush** và không release lại trong write listener chỉ vì write đã hoàn tất. Netty quản lý đường outbound và release theo contract.

Nếu chưa chuyển ownership do lỗi phát sinh trước `writeAndFlush`, code cấp phát buffer phải cleanup buffer trong nhánh đó. Nếu lấy ByteBuf từ `EmbeddedChannel.readOutbound()`, **test nhận ownership** và phải release.

### 15.4. Client cũng có thể bị chậm ở inbound

Nếu client không đọc/giải mã kịp response, server có thể chịu backpressure và buffer bên gửi tăng. Với Netty, có thể dùng `AUTO_READ`, `channel.read()` và downstream demand theo một chính sách đầy đủ. Không tắt `AUTO_READ` mà quên kích hoạt lại: kết nối có thể rơi vào trạng thái chờ vĩnh viễn.

## 16. Một TCP server nhỏ để thử kết nối cục bộ

Ví dụ server chỉ phục vụ mục đích học **connect và exchange một request**. Đặt trong project Java dùng cùng Netty 4.1.x.

**TcpPingServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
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

import java.nio.charset.StandardCharsets;

public final class TcpPingServer {
    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            if ("PING".equals(request)) {
                ctx.writeAndFlush("PONG\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                ctx.writeAndFlush("ERR\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(4096));
                        p.addLast("decoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("business", new RequestHandler());
                    }
                });

            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync() // Chỉ main thread chờ.
                .channel();
            System.out.println("TCP server listening on 9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Thử hai trường hợp

**Trường hợp 1 — Có server:** chạy `TcpPingServer` rồi chạy `TcpPingClient`. Client phải báo connect success, nhận `PONG` rồi đóng.

**Trường hợp 2 — Không có server:** dừng server, sau đó chạy lại client. Listener phải báo **connect failure**. Trên localhost, lỗi thường là `ConnectException: Connection refused`, nhưng loại lỗi/timing thực tế phụ thuộc hệ điều hành và môi trường.

**Không áp dụng ví dụ này nguyên xi cho public service**: chưa có authentication/TLS, rate limiting, version negotiation, health probes và các chính sách triển khai sản phẩm.

## 17. Kiểm thử: EmbeddedChannel khác TCP integration test

### 17.1. EmbeddedChannel kiểm thử pipeline, không tạo TCP connect

`EmbeddedChannel` là Channel chạy trong bộ nhớ. Nó phù hợp để xác minh logic `LineBasedFrameDecoder`, `StringDecoder`, handler và ownership; **không chứng minh kết quả của `Bootstrap.connect(...)` qua TCP socket thật**.

Ví dụ test dữ liệu inbound bị chia nhỏ:

**TcpClientFramingTest.java**

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TcpClientFramingTest {
    @Test
    void fragmentedResponseBecomesOneMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8));

        try {
            channel.writeInbound(
                Unpooled.copiedBuffer("PO", StandardCharsets.UTF_8));
            assertNull(channel.readInbound()); // Thiếu newline.

            channel.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));
            assertEquals("PONG", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoResponsesInOneReadBecomeTwoMessages() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PONG\nOK\n", StandardCharsets.UTF_8));

            assertEquals("PONG", channel.readInbound());
            assertEquals("OK", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Các test chứng minh client decode đúng **logical responses**, không dựa vào ranh giới từng raw read.

### 17.2. TCP integration test: tạo listener thật trên port ngẫu nhiên

Test tiếp theo tạo TCP server cục bộ ở **port 0** để hệ điều hành chọn một port trống. Client connect đến địa chỉ thực, chờ connectFuture trong **JUnit test thread**, kiểm tra `isSuccess()` và đóng tài nguyên trong `finally`.

**TcpConnectIntegrationTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectIntegrationTest {
    @Test
    void connectFutureReportsSuccessForListeningServer() throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel clientChannel = null;
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // Một handler riêng cho từng accepted Channel.
                        child.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // JUnit test thread, không phải EventLoop.
                .channel();

            InetSocketAddress address =
                (InetSocketAddress) listener.localAddress();

            Bootstrap client = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                });

            ChannelFuture connect = client.connect(address);
            clientChannel = connect.channel();

            assertTrue(connect.await(5, TimeUnit.SECONDS),
                "Connect Future did not finish");
            assertTrue(connect.isSuccess(),
                () -> "Connect failure: " + connect.cause());
            assertTrue(clientChannel.isActive());
        } finally {
            if (clientChannel != null) {
                clientChannel.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Khi gọi `await`/`sync` trong JUnit test ở đây, luồng JUnit tách khỏi EventLoop nên có thể chờ. Trong **Netty handler/listener**, không sao chép thói quen chờ này. Test chỉ xác minh TCP connect thành công khi có listener; nó không xác minh codec, TLS handshake hoặc request/response.

### 17.3. Kiểm thử failure listener không cần socket

Để test **nhánh logic kiểm tra `ChannelFuture` failure**, có thể sử dụng `DefaultChannelPromise` trên `EmbeddedChannel`, đặt một cause mô phỏng và kiểm tra listener đã quan sát lỗi:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.DefaultChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.net.ConnectException;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectFailureListenerTest {
    @Test
    void failureFutureHasCauseAndDoesNotReportSuccess() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicBoolean observed = new AtomicBoolean(false);
        try {
            DefaultChannelPromise promise =
                new DefaultChannelPromise(channel);

            promise.addListener((ChannelFutureListener) future -> {
                assertFalse(future.isSuccess());
                assertNotNull(future.cause());
                assertTrue(future.cause() instanceof ConnectException);
                observed.set(true);
            });

            promise.setFailure(new ConnectException("Simulated refused"));
            channel.runPendingTasks();
            assertTrue(observed.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Giới hạn:** đây là test cho **Future/listener logic**, không phải connect failure thật. Muốn thử connect timeout, refused hoặc DNS failure ở cấp transport, dùng môi trường integration có kiểm soát. Không nên viết một test kết nối tới “port chắc chắn đang đóng” rồi coi đó là deterministic ở mọi máy; port có thể bị tiến trình khác chiếm và firewall có thể thay đổi lỗi thực tế.

### 17.4. Ma trận test nên có

| Scenario | Mức kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Server lắng nghe trên localhost | TCP integration | ConnectFuture success |
| Không có listener tại port đích | TCP integration có kiểm soát | ConnectFuture failure, `cause` khác null |
| Đích không phản hồi SYN | Network test có kiểm soát | Connect timeout và cleanup |
| DNS name không phân giải được | DNS integration | Failure được phân loại |
| Frame phản hồi bị chia nhiều lần | EmbeddedChannel | Một String hoàn chỉnh |
| Hai response trong một raw ByteBuf | EmbeddedChannel | Hai String riêng |
| Server đóng ngay sau connect | TCP integration | `channelInactive`, pending request fail |
| Server trả response quá chậm | Timeout integration | Request/read deadline áp dụng |
| TLS certificate không hợp lệ | TLS integration | Handshake failure, không gửi data nhạy cảm |
| Outbound buffer bị chặn/slow reader | Load/integration | Backpressure và bounded queue |
| EventLoopGroup shutdown khi retry đang chờ | Lifecycle integration | Timer bị hủy, không spawn connect mới |

## 18. Các anti-pattern hay gặp

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Gọi `bootstrap.connect(...)` rồi in ngay “Connected” | Báo success giả | Ghi nhận qua connectFuture success |
| Chỉ kiểm tra `future.isDone()` | Coi failure/cancel là success | Dùng `isSuccess`, `isCancelled`, `cause` |
| Gọi `connectFuture.sync()` trên EventLoop | Có thể deadlock/block | Listener và callback |
| Gửi request cả ở `channelActive` lẫn connect listener | Gửi trùng | Một điểm khởi tạo traffic |
| Gửi credential ngay khi TCP connected | TLS/app handshake có thể chưa xong | Gating theo protocol readiness |
| Coi mỗi `channelRead` là một response | Mất dữ liệu, parser sai | Framing decoder |
| Chỉ có connect timeout | Kết nối treo khi server không trả data | Read/request deadline riêng |
| Mọi lỗi đều ghi `connect_failed` | Metrics không phản ánh vấn đề | Phân loại DNS/TCP/TLS/read/write/app |
| Retry liên tục không delay | Retry storm, CPU/network tăng | Bounded exponential backoff + jitter |
| Reuse Channel đã đóng để connect lại | Channel lifecycle sai | Mỗi attempt tạo Channel mới |
| Shutdown group sau mỗi Channel close | Các kết nối khác bị ảnh hưởng | Group dùng chung, shutdown theo service |
| Không shutdown EventLoopGroup | Rò rỉ Netty threads | ShutdownGracefully theo lifecycle |
| Không xử lý pending request khi channelInactive | Promise/timeout treo | Fail pending requests và cleanup |
| Coi writeFuture success là server đã xử lý | Mất/lặp giao dịch | Response/ACK + request ID |
| Release ByteBuf sau writeAndFlush | Double release/use-after-free | Chuyển ownership cho outbound pipeline |
| Buffer data vô hạn khi `!isWritable()` | Direct memory tăng | Bounded queue, demand/backpressure |
| Dùng `SO_KEEPALIVE` thay heartbeat | Detect peer fail quá chậm theo OS | Application heartbeat/read timeout theo yêu cầu |
| Logging payload/token trong connect error | Rò rỉ dữ liệu nhạy cảm | Log metadata và error class an toàn |

## 19. Checklist triển khai TCP client production

Trước khi triển khai một client Netty, xác nhận:

1. **Bootstrap:** transport, group, remote address, socket options được cấu hình có chủ đích.
2. **Future:** mọi connect attempt có success/failure/cancel handling, metrics và nguyên nhân lỗi.
3. **Timeout:** DNS/TCP connect/TLS/app handshake/request deadlines được phân biệt.
4. **Readiness:** không gửi request nghiệp vụ quá sớm.
5. **Protocol framing:** inbound decoder xử lý partial/coalesced bytes.
6. **Threading:** không blocking trên EventLoop; offload việc nặng tới bounded executor.
7. **Ownership:** ByteBuf được release đúng một lần theo ownership, không drop/leak.
8. **Retry:** có max attempts hoặc tổng deadline, jitter, dừng theo lỗi không thể phục hồi.
9. **Lifecycle:** Channel close và Group shutdown đúng cấp sở hữu.
10. **Pending requests:** closed Channel làm các request chờ phản hồi thất bại đúng cách.
11. **Observability:** connect latency, failure reason, active channel, retry và event-loop lag.
12. **Security:** TLS trust + hostname validation, auth và version negotiation phù hợp.
13. **Tests:** EmbeddedChannel cho decoder, TCP integration cho connect, TLS integration nếu bật TLS.
14. **Backpressure:** bounded outstanding bytes/requests và policy khi client/server đọc chậm.

## 20. Bài tập thực hành

### Bài tập A — Quan sát kết quả của connect

Chạy `TcpPingServer` và `TcpPingClient`. In thời điểm trước khi `bootstrap.connect()` và trong `ChannelFutureListener`. Giải thích vì sao hàm `connect()` có thể trả về trước khi listener chạy.

### Bài tập B — Nhận diện nhánh thất bại

Dừng server rồi chạy client. Kiểm tra `future.isSuccess`, `future.isDone`, `future.isCancelled`, `future.cause`. Thử một địa chỉ sai trong môi trường an toàn có kiểm soát và ghi lại sự khác nhau giữa refusal, timeout và lỗi DNS. Không giả định mọi môi trường phát sinh cùng loại lỗi.

### Bài tập C — Không chặn EventLoop

Một developer viết:

~~~java
connectFuture.addListener((ChannelFutureListener) f -> {
    f.channel().closeFuture().syncUninterruptibly();
});
~~~

Giải thích vấn đề. Viết lại bằng closeFuture listener hoặc chờ ở một thread điều phối ngoài EventLoop.

### Bài tập D — Read timeout khác connect timeout

Sửa server để chấp nhận connection nhưng không phản hồi PING. Client phải connect thành công nhưng sau đó gặp read/request timeout. Giải thích vì sao không nên báo lỗi này thành `tcp_connect_failed`.

### Bài tập E — Reconnect có giới hạn

Thêm tối đa năm attempts, exponential backoff và jitter. Xác minh:

- Không có hai connect attempt overlap ngoài ý muốn.
- Mỗi attempt có Channel riêng.
- Sau success, retry timer dừng.
- Sau stop, timer không tạo attempt mới.
- Không retry vô hạn khi TLS certificate hoặc application version không tương thích.

### Bài tập F — Framing

Feed inbound `PO`, rồi `NG\n` vào EmbeddedChannel. Xác minh chỉ có một message `PONG`. Sau đó feed `PONG\nOK\n` trong một ByteBuf và xác minh hai messages. Giải thích vì sao test này không cần TCP socket thật.

### Bài tập G — TLS readiness

Thêm `SslHandler` vào client pipeline, chỉ gửi PING khi `handshakeFuture` thành công. Mô tả những gì xảy ra khi TLS certificate không hợp lệ và vì sao không được tắt certificate validation chỉ để “cho client kết nối được”.

### Bài tập H — Mất phản hồi sau write success

Giả sử client gửi lệnh không idempotent; writeFuture success nhưng server đóng trước khi trả response. Client có biết server đã xử lý lệnh chưa? Thiết kế request ID, idempotency key và cơ chế tra cứu trạng thái để xử lý trường hợp không chắc chắn.

### Bài tập I — Connection pool và lifecycle

Một process có 500 TCP connections đến nhiều endpoint. Đề xuất cách sở hữu EventLoopGroup và Channel pool. Giải thích vì sao không nên tạo một EventLoopGroup mới rồi shutdown ngay sau từng request.

### Bài tập J — Observability

Thiết kế dashboard gồm connect attempts, success rate, p95/p99 latency, TLS handshake failures, active channels, retry rate, write failures và request timeouts. Nêu ngưỡng cảnh báo cần dựa trên **baseline/SLO thực tế**, không lấy một con số cố định cho mọi hệ thống.

## 21. Câu hỏi tự đánh giá

1. `Bootstrap` khác `ServerBootstrap` ở điểm nào?
2. `Bootstrap.connect()` trả về kiểu gì và khi nào nó thành công?
3. `future.isDone()` khác `future.isSuccess()` ra sao?
4. Vì sao `future.cause()` quan trọng khi connect failed?
5. Nếu connectFuture bị cancel, có nên coi là thành công không?
6. `NioEventLoopGroup` và `NioSocketChannel` đóng vai trò gì?
7. `ChannelInitializer` được dùng khi nào?
8. `channelActive` và connect listener khác nhau thế nào?
9. Vì sao không gửi PING cả ở `channelActive` và connect listener?
10. `CONNECT_TIMEOUT_MILLIS` có bảo vệ việc chờ response không?
11. Vì sao cần timeout riêng cho DNS/TLS/application handshake?
12. `ReadTimeoutHandler` khác request deadline như thế nào?
13. `writeFuture.isSuccess()` có chứng minh server đã xử lý request không?
14. `closeFuture()` đại diện cho sự kiện nào?
15. Vì sao `sync()` được phép ở main/test thread nhưng nguy hiểm trên EventLoop?
16. Khi nào phải gọi `shutdownGracefully()`?
17. Vì sao retry cần backoff, jitter và giới hạn số lần?
18. Tại sao không nên resend tự động một request không idempotent sau disconnect?
19. Một ByteBuf outbound được release bởi ai sau writeAndFlush?
20. `EmbeddedChannel` có kiểm thử TCP connect thật không?
21. Vì sao client vẫn cần frame decoder dù chỉ nhận một dòng PONG?
22. TLS handshake failure có đồng nghĩa TCP connect failure không?
23. Client nên làm gì khi outbound buffer không writable?
24. Những metric quan trọng nào giúp chẩn đoán connect instability?

**Tiêu chí hoàn thành:** Người học tự tạo được một Netty TCP client dùng **`Bootstrap + NioSocketChannel`**, theo dõi kết quả thực qua **`ChannelFutureListener`**, xử lý thành công/thất bại/hủy đúng cách, chỉ gửi request khi protocol sẵn sàng, đóng Channel và shutdown EventLoopGroup an toàn, đồng thời kiểm thử riêng **codec với EmbeddedChannel** và **connect qua TCP socket thật**.

## 22. Tài liệu tham khảo

- **Netty 4.1 — Bootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html — cấu hình và khởi động kết nối client.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — kết quả I/O bất đồng bộ, listeners, sync và await.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — callback khi Future hoàn tất.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — active, writable, closeFuture, writeAndFlush.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — CONNECT_TIMEOUT_MILLIS, TCP_NODELAY, SO_KEEPALIVE và write buffer options.
- **Netty 4.1 — NioEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html — EventLoopGroup dùng NIO.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html — TCP client Channel.
- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — thứ tự inbound/outbound handler.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — framing theo newline.
- **Netty 4.1 — ReadTimeoutHandler:** https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html — inbound read timeout.
- **Netty 4.1 — IdleStateHandler:** https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html — idle events để theo dõi kết nối.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshakeFuture và TLS events.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — test pipeline không cần network socket.
- **Netty — Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — retain/release và ownership khi xử lý ByteBuf.
