# Cấu hình Bootstrap cho client

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta học xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Ở chương **Khởi tạo ứng dụng**, `Bootstrap` là điểm bắt đầu để một **client tạo và thiết lập Channel** theo cấu hình mong muốn.

Một TCP client tối thiểu cần trả lời bốn câu hỏi: **EventLoop nào quản lý I/O? Dùng loại Channel nào? Dữ liệu được xử lý qua pipeline nào? Kết nối tới địa chỉ nào?** `Bootstrap` tập hợp những quyết định đó để Netty có thể tạo Channel mới và khởi động kết nối bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Bootstrap` dành cho client/endpoint với `ServerBootstrap` dành cho TCP listener.
2. Giải thích vai trò của `group(...)`, `channel(...)`, `handler(...)`, `option(...)`, `attr(...)`, `remoteAddress(...)` và `localAddress(...)`.
3. Tạo TCP client dùng `NioEventLoopGroup`, `NioSocketChannel`, framing và codec UTF-8.
4. Hiểu vòng đời `connect()`, `ChannelFuture`, `channelActive`, `closeFuture()` và thời điểm đóng `EventLoopGroup`.
5. Cấu hình timeout kết nối, xử lý lỗi, giới hạn tải và chính sách reconnect phù hợp.
6. Phân biệt kết nối TCP thành công với TLS handshake và với việc nhận được phản hồi nghiệp vụ.
7. Nhận diện giới hạn của `SO_KEEPALIVE`, `TCP_NODELAY`, `AUTO_READ` và write-buffer watermark.
8. Biết cách kiểm thử bằng `EmbeddedChannel` và integration test qua socket thật.

## 2. Bootstrap nằm ở đâu trong kiến trúc Netty?

`io.netty.bootstrap.Bootstrap` là lớp **cấu hình và khởi tạo Channel** cho các ứng dụng sử dụng một Channel tại mỗi lần khởi tạo, điển hình là **TCP client** hoặc **UDP endpoint**. Nó không phải một kết nối mạng đã được thiết lập, cũng không phải handler thực hiện nghiệp vụ.

```mermaid
flowchart TB
    App["Ứng dụng client"]
    Boot["Bootstrap<br/>group + channel + options + handler + remote"]
    EL["EventLoopGroup<br/>NioEventLoopGroup"]
    Ch["Channel<br/>NioSocketChannel"]
    Pipe["ChannelPipeline<br/>TLS / framing / codec / business"]
    OS["Java NIO + TCP socket"]
    Peer["TCP server"]
    App --> Boot
    Boot --> EL
    Boot -->|"connect()"| Ch
    EL -->|"register"| Ch
    Ch --> Pipe
    Ch --> OS --> Peer
```

Khi gọi `bootstrap.connect(...)`, Netty dựa vào cấu hình để:

1. Tạo một **Channel mới** bằng loại Channel đã chọn.
2. Áp dụng các tùy chọn `ChannelOption` và attribute.
3. Khởi tạo pipeline thông qua `handler(...)`.
4. Đăng ký Channel với một EventLoop của nhóm đã cấu hình.
5. Yêu cầu transport mở kết nối tới địa chỉ đích.
6. Trả về `ChannelFuture` để ứng dụng quan sát kết quả, thay vì bắt thread gọi phải đợi cho toàn bộ I/O kết thúc.

Trình tự chi tiết của các callback phụ thuộc transport và trạng thái thành công/thất bại; không nên dựa vào một thứ tự log giữa các thread không liên quan.

### Bootstrap và ServerBootstrap khác nhau như thế nào?

| Tiêu chí | `Bootstrap` | `ServerBootstrap` |
|---|---|---|
| Dùng chủ yếu cho | TCP client, UDP endpoint | TCP server lắng nghe kết nối mới |
| EventLoopGroup | Thường một nhóm `group(group)` | Thường `group(bossGroup, workerGroup)` |
| Channel điển hình | `NioSocketChannel`, `NioDatagramChannel` | `NioServerSocketChannel` |
| Pipeline nghiệp vụ | `handler(...)` | `childHandler(...)` cho từng accepted child |
| Thao tác chính | `connect(...)` với TCP client; `bind(...)` tùy transport | `bind(...)` để mở listener |
| Kết quả | Một Channel cho mỗi lần tạo/kết nối | Listener Channel, từ đó accept nhiều child Channel |

Đừng dùng `ServerBootstrap` để tạo một TCP client thông thường. Ngược lại, đừng chọn `NioServerSocketChannel` làm Channel của `Bootstrap` khi cần kết nối tới server.

## 3. Các bước cấu hình một TCP client

Cấu hình khung tối thiểu:

```java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyClientHandler());
        }
    })
    .remoteAddress("127.0.0.1", 8080);

// MyClientHandler là handler do ứng dụng tự triển khai.
ChannelFuture connectFuture = bootstrap.connect();
```

Đây là **trích đoạn cấu hình**; trong chương trình hoàn chỉnh phải import các lớp liên quan, định nghĩa `MyClientHandler`, xử lý lỗi kết nối, đóng Channel và shutdown `group`.

Các thành phần quan trọng:

| API | Mục đích | Điều cần lưu ý |
|---|---|---|
| `group(EventLoopGroup)` | Chọn nhóm điều phối I/O và task | Phải tồn tại khi Channel hoạt động; cần shutdown có kiểm soát |
| `channel(ChannelClass)` | Chọn hiện thực transport | `NioSocketChannel` đi với nhóm NIO |
| `handler(ChannelHandler)` | Khởi tạo pipeline của Channel mới | Handler có state nên tạo riêng từng kết nối |
| `option(ChannelOption, value)` | Cấu hình tham số trên Channel mới | Loại Channel/OS có thể không hỗ trợ mọi option |
| `attr(AttributeKey, value)` | Gắn metadata ứng dụng theo Channel | Không phải TCP socket option và không tự đồng bộ state |
| `remoteAddress(host, port)` | Đặt địa chỉ đích mặc định | Có thể thay bằng tham số trực tiếp của `connect(...)` |
| `localAddress(host, port)` | Đặt endpoint nguồn được yêu cầu | Thường không cần; có thể gây lỗi nếu IP/port local không hợp lệ |
| `resolver(...)` | Chọn cách phân giải địa chỉ chưa resolved | Cần cân nhắc DNS/timeout và cách thực thi |
| `connect(...)` | Khởi tạo quá trình kết nối | Trả `ChannelFuture`, không chờ đồng bộ theo mặc định |

### `group(...)`: chọn bộ điều phối I/O

Với Java NIO transport:

```java
EventLoopGroup group = new NioEventLoopGroup();
bootstrap.group(group);
```

`NioEventLoopGroup` chứa một tập các EventLoop, có thể phục vụ **nhiều TCP Channel**. Một EventLoop có thể xử lý nhiều connection, không phải mỗi connection cần một Java thread. `new NioEventLoopGroup(1)` là lựa chọn gọn cho demo; hệ thống thật chọn số EventLoop theo CPU và đặc điểm tải, không suy rằng nhiều thread hơn luôn nhanh hơn.

**Quyền sở hữu lifecycle:** nhóm EventLoop thường tồn tại bằng hoặc dài hơn các Channel dùng nó. Không shutdown nhóm ngay sau khi gọi `connect()` nếu ứng dụng vẫn cần kết nối hoạt động.

### `channel(...)`: ghép đúng transport

```java
bootstrap.channel(NioSocketChannel.class);
```

Với TCP client NIO, `NioSocketChannel` là hiện thực phù hợp. Nếu chuyển sang native epoll/kqueue, cần chuyển **cả loại Channel và EventLoopGroup** sang cùng transport, đồng thời bảo đảm dependency và môi trường hỗ trợ. Ghép EventLoopGroup NIO với native Channel là sai cấu hình.

### `handler(...)`: tạo pipeline cho từng kết nối

`handler(...)` gắn một handler để cấu hình/đón sự kiện trên Channel mới. Cách thường dùng là `ChannelInitializer`:

```java
bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(1024))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new ClientBusinessHandler());
    }
});
```

Các import tương ứng: `ChannelInitializer`, `SocketChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và `StandardCharsets`; `ClientBusinessHandler` là handler của ứng dụng.

Một instance `Bootstrap` có thể được dùng để khởi tạo **nhiều kết nối theo thời gian**. Vì vậy, không nên đưa một handler có state thay đổi theo connection vào pipeline của mọi Channel mà không kiểm soát việc chia sẻ. Trong `initChannel`, tạo **handler riêng cho mỗi Channel**, hoặc dùng handler `@Sharable` chỉ khi thực sự an toàn.

## 4. Option và attr: cấu hình transport khác metadata nghiệp vụ

`Bootstrap.option(...)` đặt option áp dụng cho những Channel client mới được tạo. Một số tùy chọn thực tế:

| Option | Mục đích | Những giới hạn cần nhớ |
|---|---|---|
| `CONNECT_TIMEOUT_MILLIS` | Giới hạn thời gian Netty chờ thiết lập TCP connection | Không phải timeout chờ server trả lời hoặc TLS handshake |
| `TCP_NODELAY` | Điều chỉnh việc sử dụng thuật toán Nagle trên TCP | Không bảo đảm latency cố định; chỉ có ý nghĩa với TCP |
| `SO_KEEPALIVE` | Bật TCP keepalive theo hệ điều hành | Mốc thời gian probe phụ thuộc OS; không thay heartbeat/idle timeout ứng dụng |
| `SO_RCVBUF` | Gợi ý kích thước receive socket buffer | Hệ điều hành có thể điều chỉnh/giới hạn giá trị |
| `SO_SNDBUF` | Gợi ý kích thước send socket buffer | Khác với Netty outbound write buffer |
| `AUTO_READ` | Bật/tắt việc Netty chủ động đọc inbound | Tắt cần có logic gọi `read()` hoặc bật lại; dễ khiến client ngừng nhận |
| `WRITE_BUFFER_WATER_MARK` | Cấu hình ngưỡng low/high cho pending outbound write | Là tín hiệu backpressure, không phải giới hạn bộ nhớ cứng |

Ví dụ:

```java
bootstrap
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
```

Tùy chọn được kiểm tra/áp dụng theo hiện thực Channel và transport; đừng giả định mọi option đều được hỗ trợ trên UDP hoặc mọi OS. Khi cần chẩn đoán, kiểm tra kết quả cấu hình và log của Netty thay vì chỉ dựa vào việc lời gọi `option(...)` không ném lỗi.

### `attr(...)` dùng cho trạng thái liên quan một Channel

`AttributeKey<T>` cho phép lưu metadata gắn với một Channel, như mã client hoặc cấu hình logic của phiên:

```java
AttributeKey<String> labelKey =
    AttributeKey.valueOf("application.client.label");

bootstrap.attr(labelKey, "client-demo");

// Sau khi Channel được tạo:
String label = channel.attr(labelKey).get();
```

`attr` **không cấu hình kernel TCP**. Attribute phù hợp với dữ liệu nhỏ có vòng đời theo Channel; không nên dùng để giữ một hàng đợi vô hạn hoặc chia sẻ state nhiều luồng mà không có quy tắc sở hữu. Đặt tên `AttributeKey` nhất quán trong ứng dụng để tránh nhầm type hoặc trùng ý nghĩa.

## 5. Remote address, local address và DNS

Với TCP client, địa chỉ quan trọng nhất là **remote endpoint**, ví dụ `127.0.0.1:8080`. Có hai cách viết tương đương về ý định:

```java
// Cách 1: Đặt mặc định trên Bootstrap rồi connect().
bootstrap.remoteAddress("127.0.0.1", 8080);
ChannelFuture connectionA = bootstrap.connect();

// Cách 2: Truyền địa chỉ trực tiếp vào connect().
ChannelFuture connectionB = bootstrap.connect("127.0.0.1", 8080);
```

Hai lệnh `connect` ở đây là **hai kết nối riêng nếu đều được gọi**; khi thực hành hãy chọn một cách phù hợp. Địa chỉ chuyển trực tiếp vào `connect(...)` được dùng cho lần gọi đó.

`Bootstrap.localAddress(...)` là tùy chọn:

```java
bootstrap.localAddress("192.168.1.20", 0);
```

Ý nghĩa: yêu cầu sử dụng một IP local cụ thể và để hệ điều hành tự chọn port nguồn. Địa chỉ `192.168.1.20` là **ví dụ**; nó phải thực sự hợp lệ trên máy/network namespace đang chạy client. Đa số TCP client không cần đặt local address: routing và hệ điều hành sẽ chọn local IP/ephemeral port thích hợp.

| Khái niệm | Phía client TCP | Phía server TCP accepted child |
|---|---|---|
| `localAddress()` | Endpoint nguồn mà client dùng sau khi connect | Endpoint server nhận kết nối |
| `remoteAddress()` | Endpoint server mà client kết nối tới | Endpoint client mà server nhìn thấy |
| `parent()` | Thường `null` | Trỏ đến listening server Channel |

Nếu server nằm sau NAT, proxy hoặc load balancer, hai phía có thể nhìn thấy địa chỉ/cổng đã được dịch khác nhau. `remoteAddress()` phản ánh peer của socket hiện tại, không nhất thiết là danh tính người dùng cuối.

### `localhost`, IPv4, IPv6 và phân giải hostname

- `127.0.0.1` là IPv4 loopback; `::1` là IPv6 loopback. Chúng thường chỉ truy cập được trong **cùng network namespace**, chẳng hạn cùng máy hoặc cùng container tương ứng.
- `localhost` có thể phân giải thành IPv4 hoặc IPv6 tùy môi trường; test nên dùng IP family cụ thể nếu muốn kết quả xác định.
- `0.0.0.0` hoặc `::` dùng chủ yếu làm **địa chỉ bind wildcard**; không phải tên đích thông thường để client kết nối.
- Hostname thực như `api.example.test` cần được phân giải thành IP. `CONNECT_TIMEOUT_MILLIS` không phải một ngân sách bao trùm chắc chắn mọi bước DNS, TLS và request/response; ứng dụng nên thiết kế deadline tổng nếu cần.
- Netty có các resolver phù hợp từng nhu cầu, bao gồm những giải pháp DNS bất đồng bộ. Khi yêu cầu không chặn EventLoop, cần kiểm tra `resolver(...)`, cơ chế cache, timeout và hành vi khi DNS lỗi.

**Một TCP Channel đã kết nối chỉ tới một remote endpoint trong một thời điểm.** Nếu hostname trả nhiều IP và cần thử nhiều địa chỉ, failover hay load balancing, ứng dụng phải định nghĩa chính sách riêng (hoặc sử dụng thư viện client có hỗ trợ tương ứng).

## 6. Hiểu đúng vòng đời connect và ChannelFuture

`bootstrap.connect(...)` khởi tạo việc kết nối và **trả về ngay một `ChannelFuture`** theo mô hình Netty. Khi future hoàn tất, hãy kiểm tra:

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel ch = result.channel();
        System.out.println("TCP connected: " + ch.remoteAddress());
    } else {
        System.err.println("Connect failed: " + result.cause());
    }
});
```

Trong ví dụ này, `bootstrap` đã được cấu hình đủ `group`, `channel` và `handler`.

**`isSuccess()` và `cause()`** xác định kết quả của lần kết nối; nếu lỗi, ứng dụng phải quyết định dừng, báo lỗi hay thử lại. `connect()` không có nghĩa connection đã active ngay khi hàm trả về.

### Thứ tự và ý nghĩa của các mốc

```mermaid
sequenceDiagram
    participant App as Client app
    participant Boot as Bootstrap
    participant Loop as EventLoop
    participant Sock as TCP transport
    participant Peer as Server
    App->>Boot: connect(remote)
    Boot->>Loop: tạo & register Channel
    Loop->>Sock: non-blocking connect
    Boot-->>App: ChannelFuture
    Sock->>Peer: TCP handshake
    Peer-->>Sock: kết nối được thiết lập
    Sock-->>Loop: connect complete
    Loop-->>App: channelActive / future success
    App->>Loop: writeAndFlush(message)
    Loop->>Sock: flush dữ liệu khi có thể
```

Đây là **sơ đồ khái niệm**, không phải thứ tự callback tuyệt đối cho mọi transport hay mọi lỗi. Đặc biệt, logic trong `channelActive` và listener của connect future đều chạy quanh thời điểm kết nối thành công; **đừng phụ thuộc vào thứ tự log giữa các callback nếu giao thức của bạn chưa định nghĩa rõ**.

| Mốc | Chứng minh | Chưa chứng minh |
|---|---|---|
| `connectFuture.isSuccess()` | TCP connect đã thành công theo transport | TLS handshake thành công hoặc server xử lý nghiệp vụ |
| `channelActive(...)` | Channel đã active theo transport | Peer đủ nhanh, có dữ liệu hoặc đã xác thực |
| `writeFuture.isSuccess()` | Netty hoàn thành thao tác ghi theo transport | Peer đã đọc, decode hay commit dữ liệu |
| `channelRead(...)` nhận phản hồi | Có bytes/message inbound đến pipeline | Phản hồi hợp lệ nếu chưa validate giao thức |
| `closeFuture()` hoàn tất | Channel đã đóng | Server đã nhận và lưu trữ mọi thông điệp trước khi đóng |

### Khi nào dùng `sync()`?

`connectFuture.sync()` **chặn thread gọi** cho tới khi future hoàn tất và báo lỗi bằng exception nếu cần. Cách này thích hợp trong ví dụ đơn giản khi gọi từ **`main` hoặc luồng quản lý riêng**, không phải callback EventLoop.

Trong `channelActive`, `channelRead`, `channelWritabilityChanged` và callback chạy trên EventLoop, dùng `addListener(...)` hoặc luồng điều khiển bất đồng bộ. Gọi `sync()`/`await()` trên future chưa hoàn thành trong chính EventLoop có thể làm tắc xử lý, thậm chí gây deadlock.

## 7. Ví dụ đầy đủ: Bootstrap TCP client gửi request và nhận phản hồi

Ứng dụng dưới đây sử dụng API **Netty 4.1.x** và giao thức thử nghiệm đơn giản: một dòng UTF-8 có ký tự kết thúc `\n`. Client:

1. Tạo một `NioEventLoopGroup`, cấu hình `NioSocketChannel`.
2. Cấu hình connect timeout, TCP_NODELAY, SO_KEEPALIVE và watermark.
3. Khởi tạo `ChannelPipeline` với `LineBasedFrameDecoder`, `StringDecoder` và `StringEncoder`.
4. Kết nối đến `127.0.0.1:8080`.
5. Khi Channel active, gửi `ping\n`, đợi phản hồi tối đa 10 giây.
6. Khi nhận một dòng phản hồi, in dữ liệu và đóng kết nối; dọn EventLoopGroup trong `finally`.

Lưu mã sau vào `BootstrapTcpClientDemo.java` của một dự án có dependency Netty:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class BootstrapTcpClientDemo {
    private BootstrapTcpClientDemo() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .option(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .remoteAddress("127.0.0.1", 8080)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new ReplyHandler());
                    }
                });

            // Chỉ chờ đồng bộ trong thread main của demo.
            ChannelFuture connect = bootstrap.connect().sync();
            Channel channel = connect.channel();

            System.out.println(
                "Connected: local=" + channel.localAddress() +
                ", remote=" + channel.remoteAddress()
            );

            // Handler đóng Channel khi nhận reply hoặc hết thời gian.
            channel.closeFuture().sync();
        } finally {
            // Không shutdown EventLoopGroup khi Channel còn cần hoạt động.
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        private ScheduledFuture<?> responseTimeout;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Timeout phản hồi, KHÁC với connect timeout.
            responseTimeout = ctx.executor().schedule(() -> {
                System.err.println("Timed out waiting for reply");
                ctx.close();
            }, 10, TimeUnit.SECONDS);

            // LineBasedFrameDecoder cần dấu kết thúc dòng từ peer.
            ctx.writeAndFlush("ping\n")
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        System.err.println("Write failed: " +
                            future.cause());
                        ctx.close();
                    }
                });

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Reply: " + response);
            ctx.close(); // Đóng sau một phản hồi trong demo.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (responseTimeout != null) {
                responseTimeout.cancel(false);
                responseTimeout = null;
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

**Điểm cần đọc trong mã:**

- `connect().sync()` chỉ đặt tại `main`; nếu kết nối lỗi, exception được ném ra và `finally` vẫn shutdown nhóm EventLoop.
- `ReplyHandler` được tạo mới trong `initChannel`, nên `responseTimeout` thuộc riêng Channel đó.
- `channelActive` gửi request ngay khi TCP Channel active. Nếu thêm TLS, phải điều chỉnh thời điểm gửi theo handshake và yêu cầu của giao thức.
- `LineBasedFrameDecoder` khôi phục một dòng dù TCP chia/gộp các lần nhận bytes. `StringDecoder` chuyển frame thành `String`; `StringEncoder` chuyển chuỗi outbound thành bytes.
- `ctx.writeAndFlush("ping\n")` đi ngược pipeline qua `StringEncoder` vì encoder đứng **trước** `ReplyHandler`.
- Timeout phản hồi dùng `ctx.executor().schedule(...)`, không dùng `Thread.sleep(...)` trong EventLoop.
- `SimpleChannelInboundHandler<String>` nhận message dạng String; không cần tự quản lý `ByteBuf` tại handler này vì decoder đã xử lý lớp byte.
- Watermark chỉ cung cấp tín hiệu backpressure; ví dụ gửi một request nhỏ nên chưa cần producer có cơ chế pause/resume.

### Bài test tự chứa: server Echo tối giản

Để chạy demo mà không cần dịch vụ bên ngoài, có thể mở một server Netty nhỏ trong **tiến trình riêng**. Lưu thành `BootstrapEchoFixture.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

public final class BootstrapEchoFixture {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);

        try {
            Channel listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String value) {
                                        ctx.writeAndFlush(
                                            "echo: " + value + "\n"
                                        );
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable error) {
                                        error.printStackTrace();
                                        ctx.close();
                                    }
                                }
                            );
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()
                .channel();

            System.out.println("Server: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Chạy `BootstrapEchoFixture` trước, sau đó chạy `BootstrapTcpClientDemo`. Một đầu ra **minh họa** của client:

```text
Connected: local=/127.0.0.1:53000, remote=/127.0.0.1:8080
Reply: echo: ping
```

Port local `53000` do hệ điều hành cấp trong ví dụ, có thể thay đổi ở mỗi lần chạy. Server sẽ tiếp tục lắng nghe cho đến khi được dừng. Đoạn code fixture chỉ phục vụ học tập trên loopback; chưa cấu hình TLS, auth, quotas hoặc graceful shutdown theo tín hiệu dừng.

## 8. Đọc chiều outbound đúng với vị trí handler

Trong Netty, các handler nằm trong `ChannelPipeline` theo thứ tự khai báo. Với pipeline của demo:

```text
Inbound (bytes từ socket):
HEAD -> LineBasedFrameDecoder -> StringDecoder -> StringEncoder
     -> ReplyHandler -> TAIL

Outbound từ ReplyHandler:
ReplyHandler -> StringEncoder -> ... -> HEAD -> socket
```

`StringEncoder` là outbound handler; nó được bỏ qua ở đường inbound, còn `LineBasedFrameDecoder`/`StringDecoder` là inbound handlers.

**`channel.writeAndFlush(msg)`** bắt đầu outbound từ **đuôi pipeline**, trong khi **`ctx.writeAndFlush(msg)`** bắt đầu từ **context đang gọi**. Nếu đặt encoder **sau** handler nghiệp vụ rồi gọi `ctx.writeAndFlush(String)`, outbound có thể không đi qua encoder, dẫn đến lỗi kiểu message hoặc không gửi được.

Một cách bố trí dễ kiểm soát:

```java
ch.pipeline()
    .addLast(new LineBasedFrameDecoder(1024))
    .addLast(new StringDecoder(StandardCharsets.UTF_8))
    .addLast(new StringEncoder(StandardCharsets.UTF_8))
    .addLast(new ReplyHandler());
```

Đừng nhầm `write` và `flush`: `write(msg)` đưa message vào outbound pipeline, còn `flush()` yêu cầu transport đẩy các write đang chờ theo khả năng hiện tại. `writeAndFlush(msg)` là tiện ích kết hợp. Ghi thành công **không đồng nghĩa** server đã xử lý yêu cầu nghiệp vụ; cần ACK tầng ứng dụng nếu nghiệp vụ yêu cầu xác nhận.

## 9. Timeout phải đặt theo từng giai đoạn

Một client TCP đáng tin cậy thường cần nhiều loại giới hạn thời gian:

| Timeout | Bắt đầu/kết thúc theo sự kiện nào? | Ví dụ công cụ |
|---|---|---|
| DNS resolution | Bắt đầu tra cứu hostname, chờ kết quả | Cấu hình DNS resolver, deadline tổng |
| TCP connect | Bắt đầu connect, chờ establish hoặc lỗi | `CONNECT_TIMEOUT_MILLIS` |
| TLS handshake | TCP đã kết nối, chờ xác thực/bắt tay TLS | `SslHandler` handshake future, handshake timeout |
| Response timeout | Đã gửi request, chờ phản hồi nghiệp vụ | `schedule(...)`, handler hoặc request tracker |
| Read idle / write idle | Không có hoạt động đọc/ghi trong một khoảng thời gian | `IdleStateHandler` và chính sách xử lý event |
| Deadline tổng | Kết thúc toàn bộ một thao tác logic | Tính thời gian còn lại qua DNS/connect/TLS/request |

Các giai đoạn có thể chồng lấp tùy giao thức nhưng **không nên dùng connect timeout để thay thế response timeout**. Khi hết hạn, phải quyết định hủy, đóng Channel, đánh dấu request thất bại và giải phóng pending state.

### SO_KEEPALIVE không phải heartbeat nghiệp vụ

`SO_KEEPALIVE` bật cơ chế keepalive TCP của OS, thường có chu kỳ mặc định dài và khác nhau giữa môi trường. Nó không chứng minh server vẫn xử lý request đúng và không phải sự thay thế cho deadline/heartbeat ứng dụng.

Nếu ứng dụng cần phát hiện kết nối nhàn rỗi trong 30 giây, hãy thiết kế thời gian và hành vi ở tầng ứng dụng, ví dụ dùng `IdleStateHandler` phát sự kiện `IdleStateEvent` và đóng hoặc gửi ping, tùy giao thức.

## 10. Kết nối lỗi, ngắt mạng và reconnect

Kết nối có thể thất bại vì server không lắng nghe, firewall, DNS lỗi, timeout hoặc mất mạng. `ChannelFuture.cause()` cho biết nguyên nhân ở tầng Netty/transport tại thời điểm lỗi.

**Không biến mọi lỗi thành vòng lặp reconnect vô hạn.** Một chính sách retry hợp lý cần:

- Chỉ thử lại khi lỗi có khả năng tạm thời; phân biệt lỗi cấu hình, chứng chỉ TLS sai hoặc thông tin xác thực sai.
- Tạo **Channel mới cho lần connect mới**; không cố `connect` lại một TCP Channel đã đóng.
- Đặt giới hạn số lần thử hoặc deadline tổng, dùng exponential backoff có jitter để tránh nhiều client dồn reconnect cùng lúc.
- Chỉ có **một lần reconnect đang được lên lịch** cho mỗi client logic; hủy khi ứng dụng shutdown.
- Không lưu vô hạn request đang chờ trong thời gian offline. Phải quy định queue size, TTL, idempotency và cách thông báo lỗi cho người gọi.
- Khi reconnect thành công, xác định lại session/auth/subscription theo giao thức; TCP connection mới không có nghĩa session cũ còn hợp lệ.

Giả mã minh họa:

```text
attempt = 0

connect():
    if application is stopping: return
    bootstrap.connect().addListener(future -> {
        if future.success:
            attempt = 0
            register close listener according to policy
        else:
            attempt++
            if attempt <= MAX_RETRIES:
                delay = min(BASE * 2^(attempt-1), MAX_DELAY) + jitter
                schedule one retry on a live executor
            else:
                report terminal failure
    })

shutdown():
    mark stopping
    cancel scheduled retry
    close all active channels
    shutdown EventLoopGroup gracefully
```

Đây là **pseudocode**, không phải Java đầy đủ. Khi triển khai, xử lý thêm race giữa reconnect, timeout, đóng channel, callback đến muộn và shutdown EventLoopGroup. Không gọi `Thread.sleep()` ngay trong EventLoop để trì hoãn retry.

## 11. TLS client: TCP connected chưa phải phiên bảo mật sẵn sàng

Để dùng TLS, thêm `SslHandler` đúng vị trí pipeline (thường **trước** framing/codec và business handler theo chiều inbound). Có thể xây dựng `SslContext` với `SslContextBuilder.forClient()` và tạo handler với peer hostname/port phù hợp:

```java
// Minh họa bên trong ChannelInitializer.
// sslContext đã được xây dựng bằng SslContextBuilder.forClient().
// host là hostname thực của server, port là cổng TLS.
SslHandler ssl = sslContext.newHandler(ch.alloc(), host, port);

ch.pipeline()
    .addLast("tls", ssl)
    .addLast("frameDecoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new ClientBusinessHandler());
```

Đoạn này là **trích đoạn**, cần import `SslHandler` và các thành phần liên quan, định nghĩa `sslContext`, `host`, `port` và `ClientBusinessHandler`. Với TLS trong thực tế, cần cấu hình kiểm tra **chuỗi chứng chỉ, tên hostname (endpoint identification), trust roots, SNI, giao thức và cipher** theo chính sách bảo mật; không nên dùng trust manager bỏ qua xác thực trong sản phẩm.

Quan trọng:

- `connectFuture.isSuccess()` cho biết **TCP connect thành công**, chưa chắc TLS handshake đã thành công.
- Để chỉ gửi request nghiệp vụ khi TLS sẵn sàng, lắng nghe `ssl.handshakeFuture()` hoặc sự kiện handshake phù hợp. Phải xử lý trường hợp handshake lỗi/timeout và đóng channel.
- Nếu ứng dụng cần giới hạn thời gian từ bắt đầu đến khi TLS và request hoàn tất, phải áp dụng **deadline tổng** thay vì chỉ trông chờ `CONNECT_TIMEOUT_MILLIS`.
- `SslHandler` và codec có thể giữ bộ đệm riêng; cân nhắc backpressure, giới hạn kích thước frame và bộ nhớ trên mỗi connection.

Không chuyển sang TLS bằng cách chỉ bật một `ChannelOption`: TLS là giao thức và handler trong pipeline, cùng với chính sách xác thực chứng chỉ/hostname.

## 12. ByteBuf và quyền sở hữu khi client gửi/nhận dữ liệu

Demo dùng `StringDecoder`/`StringEncoder` để tránh quản lý buffer trực tiếp trong handler nghiệp vụ. Nhưng nhiều client thực sử dụng `ByteBuf` vì xử lý giao thức nhị phân:

```java
ByteBuf payload = channel.alloc().buffer();
payload.writeInt(12345);

channel.writeAndFlush(payload).addListener(
    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
);

// Sau writeAndFlush, không tự release payload ở đây:
// quyền sở hữu thường đã chuyển cho outbound pipeline.
```

Khi thao tác với `ByteBuf`:

- Sau khi chuyển message cho `write`/`writeAndFlush`, **không tự release lần nữa** cùng quyền sở hữu.
- Nếu cần giữ dữ liệu cho retry hoặc gửi tới nơi khác, tạo bản copy hoặc `retain()` đúng lúc, và `release()` cân bằng khi không còn cần. Không tái dùng một `ByteBuf` đã bị giải phóng.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định giải phóng inbound message nó xử lý sau `channelRead0`; muốn đưa buffer sang tác vụ async phải copy/retain trước khi callback kết thúc.
- `ChannelInboundHandlerAdapter` không tự release message; handler phải chuyển tiếp, bàn giao ownership hoặc giải phóng khi tiêu thụ xong.
- Không giữ hàng nghìn `ByteBuf` trong queue không giới hạn khi chưa kết nối hoặc remote chậm. Reference counting đúng vẫn không ngăn ứng dụng chiếm quá nhiều RAM.

## 13. Backpressure: client cũng có thể gửi nhanh hơn mạng

Một client stream dữ liệu lớn có thể ghi nhanh hơn server đọc hoặc nhanh hơn đường truyền. Nếu producer cứ gọi `writeAndFlush(...)` liên tục, outbound pending data có thể tăng.

Netty cung cấp:

```java
boolean writable = channel.isWritable();

long bytesUntilUnwritable = channel.bytesBeforeUnwritable();
long bytesUntilWritable = channel.bytesBeforeWritable();
```

Để quan sát thay đổi:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducing();
    } else {
        pauseProducing();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducing()` và `pauseProducing()` trong ví dụ là **hàm ứng dụng tự định nghĩa**, không phải API Netty có sẵn.

**`isWritable() == false` không tự cấm `write`.** Ứng dụng phải tạm dừng nguồn hoặc giảm tốc độ tạo message, giới hạn số byte/request chờ; khi writable trở lại, tiếp tục theo batch nhỏ. `WRITE_BUFFER_WATER_MARK` chỉ theo dõi một phần outbound pending trong Netty, không đại diện cho toàn bộ buffer ở TLS, ứng dụng hoặc kernel socket.

Với chiều inbound, `ChannelOption.AUTO_READ=false` tạm ngừng việc Netty tự chủ động đọc, có thể giúp kiểm soát lượng request tiếp nhận. Nhưng nếu bật cấu hình này mà không có logic `channel.read()` hoặc bật lại auto-read, client có thể ngừng xử lý phản hồi và chờ vô hạn.

## 14. Có thể dùng Bootstrap cho UDP client không?

Có. `Bootstrap` không giới hạn ở TCP. Với UDP, có thể cấu hình `NioDatagramChannel`:

```java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    DatagramPacket packet) {
            System.out.println("From: " + packet.sender());
            System.out.println("Bytes: " +
                packet.content().readableBytes());
        }
    });

// Ví dụ bind local UDP endpoint để có cổng nhận datagram.
Channel datagramChannel =
    udp.bind("127.0.0.1", 0).sync().channel();

// Ví dụ gửi đến một UDP peer xác định:
ByteBuf bytes = datagramChannel.alloc().buffer(1);
bytes.writeByte(42);
datagramChannel.writeAndFlush(
    new DatagramPacket(bytes,
        new InetSocketAddress("127.0.0.1", 9999))
);

// Cần đóng Channel và group khi ngừng ứng dụng.
```

Đây là **trích đoạn**, yêu cầu import `Bootstrap`, `EventLoopGroup`, `NioEventLoopGroup`, `NioDatagramChannel`, `SimpleChannelInboundHandler`, `DatagramPacket`, `ByteBuf`, `Channel`, `ChannelHandlerContext`, `InetSocketAddress` và xử lý lỗi/đóng tài nguyên. `sync()` nằm ở thread khởi động, không dùng trong handler.

Khác biệt lớn:

- UDP là **datagram**, không phải byte stream; mỗi packet có `sender()`/`recipient()`.
- Một UDP Channel có thể nhận dữ liệu từ nhiều peer; không có accepted child Channel cho mỗi peer như TCP server.
- `udp.connect(remote)` chọn peer mặc định trong ngữ nghĩa UDP; nó **không** tạo TCP handshake và không chứng minh remote đã nhận dữ liệu.
- `CONNECT_TIMEOUT_MILLIS` của TCP **không được dùng như một bảo đảm tìm thấy UDP peer**.
- UDP không có TCP receive window, tự truyền lại hay bảo đảm thứ tự; ứng dụng phải tự định nghĩa reliability/rate limit nếu cần.

Hãy luôn chọn loại `Channel` và operation (`bind`/`connect`) theo transport thực tế, rồi mới đưa business handler vào pipeline.

## 15. Sử dụng Bootstrap cho nhiều client connection

`Bootstrap` chứa **cấu hình để tạo Channel mới**, không phải một singleton connection. Một ứng dụng có thể tái sử dụng cấu hình Bootstrap cho nhiều lần `connect(...)`, ví dụ kết nối đến nhiều endpoint hoặc tạo các phiên độc lập.

```java
// Một Bootstrap đã cấu hình group/channel/handler.
ChannelFuture first = bootstrap.connect("127.0.0.1", 8080);
ChannelFuture second = bootstrap.connect("127.0.0.1", 8081);

// Mỗi connect tạo một Channel riêng, có pipeline và state riêng.
```

Điều cần quản lý:

- **Không thay đổi cấu hình Bootstrap tùy tiện trong khi nhiều thread đang sử dụng cùng đối tượng**; tốt nhất hoàn tất cấu hình trước, sau đó tái sử dụng cho việc tạo kết nối.
- `ChannelInitializer` phải tạo handler có state riêng cho mỗi Channel; handler `@Sharable` cần thật sự được thiết kế cho chia sẻ.
- Quản lý số connection tối đa, tổng request đang chờ, timeout, DNS, TLS, tài nguyên `ByteBuf` và giới hạn hàng đợi.
- Nếu nhiều endpoint cần cấu hình khác nhau, có thể dùng `bootstrap.clone()` rồi điều chỉnh bản sao trước khi connect.
- Lớp quản lý client (connection manager) cần nắm vòng đời của các Channel và `EventLoopGroup`; shutdown nhóm chung khi một kết nối đơn lẻ đóng sẽ ảnh hưởng các kết nối khác.

Một TCP `Channel` đơn lẻ có thể gửi nhiều request tuần tự, hoặc multiplex nếu giao thức hỗ trợ; `Bootstrap` chỉ tạo connection và pipeline, **không tự cung cấp connection pool hay request multiplexing**.

## 16. Kiểm thử Bootstrap: cái gì cần socket thật?

### Unit test handler bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra framing, codec và handler mà **không mở TCP connection thật**:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ClientDecoderCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "first\nsecond\n", StandardCharsets.UTF_8
            ));

            String first = ch.readInbound();
            String second = ch.readInbound();

            if (!"first".equals(first) || !"second".equals(second)) {
                throw new AssertionError("Incorrect line framing");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Kiểm thử này xác nhận **framing của decoder**; không kiểm tra DNS, `connectFuture`, socket options, TCP retransmission hoặc TLS handshake thực.

### Integration test Bootstrap qua TCP thật

Bài client/server demo có thể mở rộng bằng các tình huống:

1. **Đường hạnh phúc:** server Echo đang chạy, client nhận một dòng và đóng sạch.
2. **Không có server:** tắt fixture rồi chạy client, xác minh connect future lỗi và group được shutdown.
3. **Server im lặng:** mở server chỉ accept nhưng không trả lời, xác minh response timeout đóng kết nối.
4. **Server đóng đột ngột:** kiểm tra `channelInactive`, write failure, pending request được giải phóng.
5. **Phản hồi dài quá giới hạn:** thử frame dài hơn mức `LineBasedFrameDecoder`, xác minh pipeline nhận lỗi và đóng kết nối theo chính sách.
6. **Nhiều connection:** tạo nhiều lần `bootstrap.connect(...)`, bảo đảm handler/state riêng, không rò rỉ Channel khi shutdown.
7. **TLS:** test hostname/certificate hợp lệ và không hợp lệ, handshake timeout, xử lý kết nối thất bại.
8. **Client gửi nhanh/server đọc chậm:** quan sát writability và giới hạn queue, không để producer tạo vô hạn.

Khi kiểm thử, chọn port `0` cho server test để tránh xung đột port, rồi lấy địa chỉ listener đã bind thay vì giả định một port cố định. Các khác biệt thời điểm TCP, DNS và scheduler phụ thuộc hệ điều hành nên tránh assertion về thứ tự log liên thread hay thời gian hoàn thành chính xác tới mili-giây.

## 17. Các lỗi thường gặp khi cấu hình client

| Triệu chứng hoặc sai lầm | Nguyên nhân cần xem xét | Cách xử lý |
|---|---|---|
| `IllegalStateException` khi gọi `connect` | Chưa cấu hình `group`, `channel` hoặc `handler` đầy đủ | Kiểm tra cấu hình Bootstrap trước lần connect |
| Chọn `NioServerSocketChannel` cho TCP client | Nhầm listener với connected Channel | Dùng `NioSocketChannel` |
| Dùng `EpollSocketChannel` cùng `NioEventLoopGroup` | Ghép transport không tương thích | Chọn đúng cặp EventLoopGroup/Channel |
| `Connection refused` | TCP server không lắng nghe tại endpoint đã chọn | Kiểm tra server, địa chỉ và port |
| `ConnectTimeoutException` hoặc kết nối rất lâu | Routing, firewall, DNS, môi trường mạng | Kiểm tra DNS, connect timeout và deadline tổng |
| Connect thành công nhưng client không nhận reply | Thiếu framing, peer không phản hồi, `AUTO_READ` bị tắt hoặc sai pipeline | Kiểm tra codec, read path và response timeout |
| `writeAndFlush(String)` báo lỗi kiểu message | Chưa gắn `StringEncoder` đúng vị trí outbound | Kiểm tra pipeline và dùng đúng write context |
| `sync()`/`await()` trong handler | Chặn EventLoop và các Channel khác | Dùng `ChannelFutureListener` hoặc callback |
| Client tiếp tục gửi khi server đọc chậm | Producer bỏ qua writability và queue limit | Pause/resume, batch và giới hạn in-flight |
| TCP active nhưng TLS chưa sẵn sàng | Nhầm connect future với TLS handshake | Quan sát handshake future, xác thực hostname/chứng chỉ |
| Reconnect làm rò tài nguyên | Không đóng Channel cũ, task retry, pending buffer | Một retry được lên lịch, cleanup và shutdown có kiểm soát |
| Client tự giữ `ByteBuf` đã gửi rồi gửi lại | Quyền sở hữu chuyển vào outbound pipeline | Copy/retain/release đúng cách trước khi reuse |
| Chạy được trên host nhưng lỗi trong container | Sai loopback, DNS, network namespace, port mapping | Kiểm tra địa chỉ/route từ chính môi trường client |

## 18. Bài tập củng cố

**Bài 1 — Chỉ ra từng vai trò.** Từ demo `BootstrapTcpClientDemo`, hãy xác định dòng code chọn EventLoopGroup, transport Channel, TCP remote address, connect timeout, pipeline và handler logic. Sau đó giải thích vì sao `Bootstrap` chỉ là cấu hình tạo connection, còn `Channel` mới là kết nối I/O đang hoạt động.

**Bài 2 — Không chặn EventLoop.** Viết lại phần `connect().sync()` của `main` thành `connect().addListener(...)` để xử lý thành công/thất bại bất đồng bộ. Bảo đảm shutdown `EventLoopGroup` khi ứng dụng thực sự kết thúc, kể cả khi connect lỗi.

**Bài 3 — Phân biệt ba loại timeout.** Dịch vụ có DNS chậm, server TCP chưa mở, hoặc server đã connect nhưng không trả lời. Hãy chỉ ra loại timeout/deadline nào xử lý từng tình huống và thông tin lỗi nào cần log.

**Bài 4 — Quản lý nhiều kết nối.** Dùng một Bootstrap cấu hình hoàn chỉnh để tạo hai Channel tới cùng Echo server. Gắn label riêng cho từng Channel qua attribute hoặc handler state. Kiểm tra hai Channel có `id()`, `localAddress()`, pipeline và vòng đời riêng.

**Bài 5 — Đặt codec đúng vị trí.** Thử đưa `StringEncoder` phía sau handler nghiệp vụ nhưng vẫn gọi `ctx.writeAndFlush(String)`. Giải thích vì sao có thể không qua encoder. Đặt lại pipeline đúng và kiểm tra phản hồi.

**Bài 6 — Client chậm hoặc server chậm.** Thay `ping` bằng producer tạo nhiều message lớn, giới hạn số in-flight và dừng khi `channel.isWritable() == false`. Đặt watermark thấp để quan sát sự kiện writability, không dùng vòng lặp liên tục trên EventLoop.

**Bài 7 — Từ TCP sang TLS.** Mô tả những thay đổi cần thiết để kết nối tới server TLS: `SslContext`, `SslHandler`, xác thực chứng chỉ/hostname, handshake future và thời điểm gửi message nghiệp vụ. Giải thích vì sao tăng `CONNECT_TIMEOUT_MILLIS` không thay thế timeout TLS.

**Câu hỏi nhanh:** (a) `Bootstrap.group(...)` có tự tạo một thread mới cho mỗi kết nối không? **Không.** (b) `ChannelFuture` connect thành công đã bảo đảm có phản hồi chưa? **Chưa.** (c) `SO_KEEPALIVE` có phải timeout response không? **Không.** (d) Có cần `ServerBootstrap` cho UDP client không? **Không, thường dùng `Bootstrap` với `NioDatagramChannel`.** (e) `isWritable() == false` có tự cấm mọi write không? **Không, producer phải điều tiết.**

## 19. Ghi nhớ khi sử dụng Bootstrap trong ứng dụng Netty

**`Bootstrap` mô tả cách tạo một client Channel**, thông qua nhóm EventLoop, loại transport, pipeline, option, metadata và địa chỉ kết nối. `connect(...)` khởi động quá trình thiết lập kết nối bất đồng bộ, trả về `ChannelFuture` để ứng dụng quyết định bước tiếp theo.

Khi triển khai client thực tế, hãy bảo đảm năm điều: **chọn đúng transport, khởi tạo pipeline/codec theo giao thức, phân biệt connect với TLS và phản hồi nghiệp vụ, xử lý timeout/lỗi/đóng tài nguyên đầy đủ, và không chặn EventLoop**. Với luồng dữ liệu lớn, bổ sung backpressure và quản lý `ByteBuf` chính xác; với nhiều kết nối, quản lý lifecycle và quota ở tầng ứng dụng. Những nguyên tắc này giúp sử dụng Netty để xây dựng client mạng bất đồng bộ có thể mở rộng mà vẫn kiểm soát được tính đúng và tài nguyên.
