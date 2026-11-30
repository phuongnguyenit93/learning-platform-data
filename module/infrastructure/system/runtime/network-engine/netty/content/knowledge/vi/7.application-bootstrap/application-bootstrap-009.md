# ChannelOption, AttributeKey và cấu hình theo kết nối

## 1. Cấu hình socket và trạng thái kết nối là hai việc khác nhau

Một TCP server Netty có thể phục vụ hàng nghìn client bằng cùng một `ServerBootstrap`. Các client dùng chung quy tắc xử lý giao thức nhưng có **socket**, **ChannelPipeline** và **trạng thái phiên** riêng. Vì vậy cần biết cấu hình nào thuộc về listener, cấu hình nào được áp dụng cho từng kết nối mới, và dữ liệu nào phải được lưu riêng theo kết nối.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, việc này liên quan trực tiếp tới xây dựng client/server bất đồng bộ, `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, quản lý `ByteBuf`, reference counting, backpressure, TLS và tránh chặn event loop.

Hai cơ chế hay gặp là:

- **`ChannelOption<T>`:** một khóa cấu hình có kiểu, dùng để thiết lập **hành vi I/O của channel** thông qua `Bootstrap`, `ServerBootstrap` hoặc `ChannelConfig`. Ví dụ: TCP keepalive, TCP no-delay, auto-read, giới hạn write-buffer watermark.
- **`AttributeKey<T>`:** khóa có kiểu cho phép gắn **giá trị do ứng dụng quản lý** vào một `Channel` thông qua `channel.attr(key)`. Ví dụ: ID phiên, trạng thái xác thực, tenant, bộ đếm request, thông tin tương quan.

**Khác biệt cốt lõi:** `ChannelOption` tác động tới cấu hình của channel/transport khi option được hỗ trợ; `AttributeKey` giúp ứng dụng giữ metadata riêng theo channel nhưng không tự làm thay đổi cách TCP/UDP hoạt động.

Ví dụ: đặt `ChannelOption.SO_KEEPALIVE` có thể bật cơ chế TCP keepalive của hệ điều hành; đặt `channel.attr(SESSION_KEY).set(session)` chỉ lưu đối tượng `session` để handler khác đọc, hoàn toàn không tự bật keepalive, TLS hoặc xác thực.

## 2. Sơ đồ phạm vi: server channel và child channel

Với một Netty TCP server sử dụng `ServerBootstrap`:

~~~text
                       ServerBootstrap
                      /       |       \
      .group(boss, worker)    |     .channel(NioServerSocketChannel)
                              |
                +-------------+------------------+
                |                                |
        .option(...) / .attr(...)     .childOption(...) / .childAttr(...)
                |                                |
                v                                v
        SERVER CHANNEL                        CHILD CHANNELS
       (lắng nghe port)              (mỗi client TCP có channel riêng)
                |                       /           |           \
         SO_BACKLOG ...                 A            B            C
                                    Pipeline A   Pipeline B   Pipeline C
                                    State A      State B      State C
                                      |            |            |
                                  EventLoop     EventLoop    EventLoop
~~~

Điều quan trọng:

1. `ServerBootstrap.option(...)` áp dụng cho **server/listening channel**.
2. `ServerBootstrap.childOption(...)` áp dụng cho **accepted child channel**, tức socket TCP của từng client.
3. `ServerBootstrap.attr(...)` gắn giá trị attribute vào **server channel**.
4. `ServerBootstrap.childAttr(...)` gắn giá trị attribute ban đầu vào **mỗi child channel**.
5. `ChannelInitializer` qua `childHandler(...)` cài đặt pipeline và có thể tạo **state mới cho từng channel**.

Cấu hình từ bootstrap được sử dụng trong quá trình tạo channel. Việc sửa cấu hình bootstrap sau khi những channel đã được tạo **không phải cơ chế tự động cập nhật ngược tất cả channel đang hoạt động**.

### Ví dụ về đặt option sai chỗ

~~~java
// Sai ý định: đây là option của server/listening channel,
// không phải cách cấu hình các socket TCP client đã accept.
bootstrap.option(ChannelOption.TCP_NODELAY, true);

// Đúng phạm vi: TCP_NODELAY cho mỗi accepted TCP child channel.
bootstrap.childOption(ChannelOption.TCP_NODELAY, true);
~~~

Tùy lớp channel, option không hỗ trợ có thể bị bỏ qua kèm cảnh báo trong quá trình áp dụng hoặc được báo không hỗ trợ khi thiết lập trực tiếp. Không nên dựa vào một cấu hình đặt sai chỗ rồi kết luận option đã có hiệu lực.

## 3. ChannelOption là gì?

`ChannelOption<T>` là khóa có kiểu được Netty dùng với `ChannelConfig`. Giá trị thường thiết lập trước khi bắt đầu xử lý I/O bằng `option(...)` hoặc `childOption(...)`; một số option cũng có thể chỉnh sau khi channel đã tạo bằng API cấu hình của chính channel.

Các option phổ biến:

| Option | Ý nghĩa | Nơi thường thiết lập |
| --- | --- | --- |
| `SO_BACKLOG` | Gợi ý độ dài hàng đợi kết nối chờ accept tại server socket, phụ thuộc OS | `ServerBootstrap.option(...)` |
| `SO_REUSEADDR` | Cho phép sử dụng lại địa chỉ socket theo quy tắc hệ điều hành | Server/client hoặc UDP channel phù hợp; phải kiểm tra hỗ trợ |
| `TCP_NODELAY` | Bật/tắt thuật toán Nagle trên socket TCP; `true` thường được dùng để giảm độ trễ gói nhỏ | `childOption(...)` cho TCP server; `Bootstrap.option(...)` cho TCP client |
| `SO_KEEPALIVE` | Bật TCP keepalive ở tầng hệ điều hành | TCP child/client channel |
| `SO_RCVBUF` | Gợi ý kích thước socket receive buffer | Channel/socket hỗ trợ |
| `SO_SNDBUF` | Gợi ý kích thước socket send buffer | Channel/socket hỗ trợ |
| `CONNECT_TIMEOUT_MILLIS` | Timeout cho quá trình thiết lập kết nối do Netty quản lý | `Bootstrap.option(...)` cho client |
| `AUTO_READ` | Điều khiển việc Netty tự động đọc dữ liệu inbound | Channel tương ứng |
| `WRITE_BUFFER_WATER_MARK` | Ngưỡng cao/thấp dùng để xác định tính writable của channel khi có dữ liệu ghi đang chờ | Thường `childOption(...)` cho TCP server |
| `ALLOCATOR` | Bộ cấp phát `ByteBuf` của channel | Channel có nhu cầu cấu hình cấp phát đặc biệt |

Không có option nào thay thế việc thiết kế giao thức. Ví dụ `TCP_NODELAY` không sửa sai framing; `SO_KEEPALIVE` không tự cung cấp heartbeat ứng dụng; `WRITE_BUFFER_WATER_MARK` không tự giới hạn số request đang xử lý ở database.

### 3.1. TCP_NODELAY và latency

Khi `TCP_NODELAY=true`, TCP socket có thể gửi các đoạn dữ liệu nhỏ mà không chờ cơ chế gom byte của Nagle. Lựa chọn này có thể hữu ích cho ứng dụng tương tác với thông điệp nhỏ, nhưng đánh đổi về kích thước/số lượng gói và overhead tùy workload. Không kết luận cứ bật lên là tốt nhất cho mọi giao thức.

~~~java
// Mỗi kết nối TCP con được accepted:
bootstrap.childOption(ChannelOption.TCP_NODELAY, true);
~~~

Trong ứng dụng khối lượng lớn, cần đo p95/p99 latency, throughput và CPU với payload/độ đồng thời thực tế.

### 3.2. SO_KEEPALIVE không tương đương heartbeat nghiệp vụ

`SO_KEEPALIVE=true` yêu cầu bật keepalive của TCP stack khi socket hỗ trợ. Thời điểm bắt đầu gửi probe, khoảng cách và số lần thử phụ thuộc hệ điều hành/cấu hình hệ thống; không thể chỉ đặt option này rồi bảo đảm phát hiện client hỏng sau đúng 10 giây.

Để phát hiện kết nối idle hoặc giao thức yêu cầu `PING/PONG`, Netty có thể dùng `IdleStateHandler` và logic ứng dụng xử lý timeout/heartbeat. Hai cơ chế có thể bổ sung cho nhau.

### 3.3. SO_BACKLOG không phải giới hạn active connection

`SO_BACKLOG` liên quan hàng đợi kết nối ở giai đoạn thiết lập/accept theo semantics của OS. Nó **không giới hạn số client đã kết nối**, số request in-flight hoặc dung lượng heap. Giới hạn kết nối và hạn mức nghiệp vụ cần thực hiện riêng.

### 3.4. WRITE_BUFFER_WATER_MARK và writable state

Ví dụ:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Với hai ngưỡng **low = 32 KiB**, **high = 64 KiB**, Netty sử dụng lượng byte đang chờ ghi vào channel để quyết định khi nào `Channel.isWritable()` chuyển trạng thái: thông thường thành không writable khi pending bytes vượt high watermark và trở lại writable khi giảm xuống dưới low watermark, cùng các điều kiện khác có thể ảnh hưởng writability.

Điều này là **tín hiệu backpressure outbound**, không phải ràng buộc cứng tuyệt đối rằng tổng byte trong bộ nhớ của ứng dụng không bao giờ vượt 64 KiB. Ứng dụng phải phản ứng bằng cách ngừng/tạm hoãn sinh message hoặc áp dụng chính sách giảm tải; việc liên tục gọi `writeAndFlush()` khi không writable vẫn có thể tích lũy nhiều dữ liệu.

## 4. AttributeKey lưu dữ liệu gì?

`AttributeKey<T>` xác định một khóa có kiểu để các handler đọc và ghi dữ liệu gắn với **một `Channel` cụ thể**. Ví dụ:

~~~java
import io.netty.util.AttributeKey;

public final class ConnectionKeys {
    public static final AttributeKey<String> CLIENT_ZONE =
        AttributeKey.valueOf(ConnectionKeys.class, "clientZone");

    public static final AttributeKey<SessionState> SESSION =
        AttributeKey.valueOf(ConnectionKeys.class, "session");

    private ConnectionKeys() {}

    public static final class SessionState {
        private final long connectionId;
        private long requestCount;

        public SessionState(long connectionId) {
            this.connectionId = connectionId;
        }

        public long connectionId() {
            return connectionId;
        }

        public long nextRequestCount() {
            return ++requestCount;
        }
    }
}
~~~

Khi có một channel, handler có thể truy cập:

~~~java
// Gắn hoặc thay giá trị attribute cho CHÍNH channel này.
channel.attr(ConnectionKeys.CLIENT_ZONE).set("public");

// Lấy giá trị; có thể là null khi chưa gán.
String zone = channel.attr(ConnectionKeys.CLIENT_ZONE).get();

// Xóa tham chiếu giá trị khi không còn cần.
channel.attr(ConnectionKeys.CLIENT_ZONE).set(null);
~~~

Lớp `AttributeKey` định danh khóa, còn **giá trị** được lưu riêng trên từng channel. Hai channel khác nhau cùng dùng `ConnectionKeys.SESSION` không có nghĩa chúng chia sẻ cùng một đối tượng session, **nếu từng channel được gán đối tượng riêng**.

### 4.1. Vì sao khai báo static final?

Các khóa attribute nên được khai báo ổn định, dùng lại theo chức năng:

- Tránh tạo key mới theo mỗi request, mỗi client hoặc mỗi tenant; khóa có identity trong hệ thống quản lý constant của Netty và việc tạo quá nhiều khóa động gây khó quản lý.
- Đặt tên có namespace rõ ràng. Dạng `AttributeKey.valueOf(MyClass.class, "session")` giúp tránh tên chung dễ trùng giữa các thành phần.
- Không gán cùng một khóa cho những kiểu giá trị khác nhau bằng raw type hoặc ép kiểu không an toàn.

**Phân biệt khóa với giá trị:** một khóa `static final` dùng chung là hợp lý; một đối tượng mutable state dùng chung cho mọi kết nối thường là lỗi.

### 4.2. Attribute có phải thread-safe?

Các thao tác đơn lẻ trên tham chiếu attribute có API hỗ trợ truy cập/đổi giá trị mang tính nguyên tử như `getAndSet(...)` hoặc `compareAndSet(...)` tùy phiên bản Netty. Tuy nhiên, **điều đó không tự làm cho toàn bộ đối tượng `SessionState` hoặc phép tăng `requestCount++` bên trong an toàn dưới truy cập đồng thời**.

Thông thường callback của một `Channel` chạy tuần tự trên event loop/executor tương ứng. Nếu state chỉ được thao tác trong đúng chuỗi callback đó, có thể dùng biến thông thường theo connection. Nhưng nếu worker thread khác, scheduled task khác hay callback từ client library đồng thời đọc/ghi state thì phải chọn cơ chế phối hợp rõ ràng:

- Chuyển các cập nhật liên quan về `channel.eventLoop().execute(...)` khi thích hợp và channel vẫn còn hoạt động/được đăng ký.
- Hoặc dùng kiểu dữ liệu đồng bộ/atomic, khóa hợp lý hay message passing giữa các thread.
- Không giữ tham chiếu đến state đã bị thu hồi sau khi channel đóng.

### 4.3. Attribute không phải session store bền vững

Dữ liệu trong `channel.attr(...)` gắn với vòng đời channel. Nếu TCP connection đóng rồi client reconnect, channel mới sẽ có attribute mới theo cấu hình/khởi tạo của nó. Không dùng attribute làm nguồn duy nhất cho dữ liệu cần sống qua reconnect, khởi động lại server hay chạy nhiều instance. Những dữ liệu ấy thuộc tầng session/application store với chính sách TTL, bảo mật và consistency phù hợp.

## 5. Cấu hình per-connection: childAttr và khởi tạo state riêng

Giả sử một server muốn mọi client mới có giá trị mặc định `CLIENT_ZONE = "public"`. Có thể dùng:

~~~java
bootstrap.childAttr(ConnectionKeys.CLIENT_ZONE, "public");
~~~

Giá trị kiểu `String` bất biến như `"public"` phù hợp để dùng chung mặc định.

Nhưng nếu mỗi client cần bộ đếm hoặc trạng thái xác thực **độc lập**, cách này dễ tạo lỗi:

~~~java
// SAI: cùng một instance mutable được gán mặc định cho nhiều child.
SessionState shared = new SessionState(0);
bootstrap.childAttr(ConnectionKeys.SESSION, shared);
~~~

Mỗi child có vị trí attribute riêng, nhưng **giá trị tham chiếu có thể cùng chỉ vào `shared`**. Khi một client cập nhật `requestCount`, các client khác có thể nhìn thấy thay đổi.

Giải pháp: tạo **new SessionState(...)** trong `ChannelInitializer.initChannel()` cho từng child:

~~~java
private static final AtomicLong NEXT_ID = new AtomicLong();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        long id = NEXT_ID.incrementAndGet();
        channel.attr(ConnectionKeys.SESSION)
            .set(new SessionState(id)); // Instance mới cho channel này.

        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(1024))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new SessionHandler());
    }
});
~~~

Các import, đối tượng `SessionHandler` và phần khởi tạo `bootstrap` sẽ được cung cấp ở ví dụ hoàn chỉnh tiếp theo. `AtomicLong` ở đây dùng để tạo ID cho ví dụ trong một JVM; ở hệ thống phân tán, ID cần một thiết kế phù hợp nếu phải duy nhất giữa nhiều process.

### Bảng quyết định nhanh

| Dữ liệu hoặc cấu hình | Chỗ đặt hợp lý |
| --- | --- |
| Kích thước backlog cho socket lắng nghe | `ServerBootstrap.option(SO_BACKLOG, ...)` |
| TCP_NODELAY cho mọi client được accept | `ServerBootstrap.childOption(TCP_NODELAY, ...)` |
| Timeout connect của TCP client Netty | `Bootstrap.option(CONNECT_TIMEOUT_MILLIS, ...)` |
| Region mặc định bất biến cho mọi accepted child | `ServerBootstrap.childAttr(REGION_KEY, "public")` |
| Auth/session mutable riêng cho một TCP connection | `ChannelInitializer` tạo object mới, gán bằng `channel.attr(SESSION_KEY)` |
| Giá trị metadata của server listening channel | `ServerBootstrap.attr(...)` |
| Bật/tắt đọc của **một** channel đang chạy | `channel.config().setAutoRead(...)` |
| Phân quyền dựa trên session, lưu qua reconnect | Logic nghiệp vụ và session store riêng, không chỉ `Channel.attr` |
| TLS cho kết nối | `SslHandler` trong pipeline cùng cấu hình `SslContext` phù hợp |

## 6. Ví dụ hoàn chỉnh: TCP server dùng option và attribute theo kết nối

Đoạn mã dưới đây dùng **API Netty 4.x**, với các module Netty cần thiết trong classpath. TCP server nhận message theo dòng; mỗi kết nối được gán ID riêng, bộ đếm request riêng và zone mặc định. Client gửi `PING\n` nhận lại phản hồi kèm thông tin của **chính** kết nối đó.

~~~java
import io.netty.bootstrap.ServerBootstrap;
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
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class PerConnectionServer {
    private static final AtomicLong NEXT_CONNECTION_ID =
        new AtomicLong();

    private static final AttributeKey<String> ZONE =
        AttributeKey.valueOf(PerConnectionServer.class, "zone");

    private static final AttributeKey<String> ROLE =
        AttributeKey.valueOf(PerConnectionServer.class, "role");

    private static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf(PerConnectionServer.class, "state");

    private static final class ConnectionState {
        final long connectionId;
        long requestCount;

        ConnectionState(long connectionId) {
            this.connectionId = connectionId;
        }

        long nextRequestCount() {
            return ++requestCount;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Cho server/listening channel:
                .option(ChannelOption.SO_BACKLOG, 128)
                .attr(ROLE, "listener")

                // Cho mỗi accepted TCP client channel:
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childAttr(ZONE, "public")

                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        long id =
                            NEXT_CONNECTION_ID.incrementAndGet();

                        // Không chia sẻ một instance mutable cho mọi client.
                        channel.attr(STATE)
                            .set(new ConnectionState(id));

                        channel.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new RequestHandler());
                    }
                });

            // Chờ kết quả khởi tạo ở thread main.
            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println(
                "TCP server listening on " +
                bound.channel().localAddress());

            bound.channel().closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            ConnectionState state = ctx.channel().attr(STATE).get();
            if (state == null) {
                ctx.close();
                return;
            }

            String zone = ctx.channel().attr(ZONE).get();
            long ordinal = state.nextRequestCount();

            String result = "PING".equals(request) ? "PONG" : "UNKNOWN";
            String response = "conn=" + state.connectionId +
                " zone=" + zone +
                " request=" + ordinal +
                " result=" + result + "\n";

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            // Tách tham chiếu state nghiệp vụ khi kết nối không còn hoạt động.
            ctx.channel().attr(STATE).set(null);
            super.channelInactive(ctx);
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

### Luồng thực hiện của hai client

~~~text
ServerBootstrap
  |-- .option(SO_BACKLOG, 128)        -> Listening channel
  |-- .attr(ROLE, "listener")         -> Listening channel
  |-- .childOption(TCP_NODELAY, true) -> Mỗi accepted client channel
  |-- .childAttr(ZONE, "public")      -> Mỗi accepted client channel
  |
  +-- Client A được accept:
  |     Channel A -> State A (connId=1, requestCount=0)
  |     "PING\n" -> State A count=1 -> "conn=1 ... request=1 result=PONG\n"
  |     "PING\n" -> State A count=2 -> "conn=1 ... request=2 result=PONG\n"
  |
  +-- Client B được accept:
        Channel B -> State B (connId=2, requestCount=0)
        "PING\n" -> State B count=1 -> "conn=2 ... request=1 result=PONG\n"
~~~

ID thực tế phụ thuộc thứ tự accept; sơ đồ minh họa hai kết nối đầu tiên. `ChannelPipeline`, `ConnectionState` và giá trị attribute gắn riêng với từng child channel. Hai channel **có thể chia sẻ EventLoop**, nhưng vẫn là hai kết nối có state độc lập.

### Chi tiết kỹ thuật trong ví dụ

1. `LineBasedFrameDecoder` xác định ranh giới thông điệp trên TCP byte stream; `StringDecoder` và `StringEncoder` dùng UTF-8.
2. `SimpleChannelInboundHandler<String>` nhận dữ liệu đã decode thành `String` nên không cần tự `release()` một `ByteBuf` inbound.
3. `RequestHandler` được tạo mới cho từng pipeline. Mặc dù handler không giữ counter, instance riêng giúp tránh những lỗi chia sẻ state khi mở rộng ví dụ.
4. Các callback inbound mặc định chạy trên event loop/executor của channel; việc tăng counter thông thường diễn ra tuần tự khi không offload sang executor khác.
5. `ctx.writeAndFlush(...)` được phát theo hướng outbound qua `StringEncoder` vì encoder đứng trước business handler trong pipeline.
6. `ChannelFutureListener.CLOSE_ON_FAILURE` xử lý lỗi thao tác ghi. Future thành công không có nghĩa peer đã xử lý thông điệp ở tầng nghiệp vụ.
7. Không thực hiện JDBC blocking, `Thread.sleep()` hay chờ `Future.get()` trong handler để tránh nghẽn I/O EventLoop.

Ví dụ nhằm minh họa cấu hình/attribute; hệ thống thật cần bổ sung TLS, authentication, xử lý client chậm, hạn mức message, connection limit, timeout và shutdown có kiểm soát.

## 7. Bootstrap cho TCP client: không có childOption

Với **TCP client**, `Bootstrap` tạo một channel outbound để kết nối tới server. Không có server channel nhận kết nối và không có `childOption(...)`:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

try {
    Bootstrap client = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .option(ChannelOption.TCP_NODELAY, true)
        .attr(CLIENT_ID_KEY, "outbound-client")
        .handler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(new ClientMessageHandler());
            }
        });

    ChannelFuture connected = client.connect("127.0.0.1", 9000).sync();
    try {
        // Dùng channel, pipeline, futures theo giao thức ứng dụng.
    } finally {
        connected.channel().close().sync();
    }
} finally {
    group.shutdownGracefully().sync();
}
~~~

Đây là **khung code**: cần khai báo/import `Bootstrap`, `NioSocketChannel`, `Channel`, `ChannelFuture`, `CLIENT_ID_KEY` và `ClientMessageHandler` phù hợp. `connect(...).sync()` được chờ ở thread ngoài event loop; không chờ đồng bộ một future của Netty ngay trong event loop.

`CONNECT_TIMEOUT_MILLIS` giới hạn giai đoạn connect, **không** tự áp timeout cho việc chờ response sau khi kết nối thành công. Để kiểm soát idle/read timeout hoặc deadline nghiệp vụ, cần cơ chế tương ứng ở pipeline và tầng ứng dụng.

**Quy tắc:** với `ServerBootstrap` thì dùng `option/attr` cho listener và `childOption/childAttr` cho accepted client; với `Bootstrap` của client thì dùng `option/attr` cho chính channel do client tạo.

## 8. Đọc lại hoặc thay cấu hình của một Channel đang chạy

Không phải mọi thay đổi đều yêu cầu dựng lại bootstrap. Sau khi có một `Channel`, ứng dụng có thể đọc cấu hình trực tiếp:

~~~java
// Trong ChannelHandlerContext của một TCP child channel:
Channel channel = ctx.channel();

Boolean noDelay =
    channel.config().getOption(ChannelOption.TCP_NODELAY);

boolean currentAutoRead = channel.config().isAutoRead();
boolean currentWritable = channel.isWritable();
~~~

Ở đây `getOption(...)` có thể trả về `null` nếu option không được hỗ trợ. Việc đọc trạng thái `isWritable()` cung cấp tín hiệu writability hiện tại của channel chứ không bảo đảm request đã xử lý xong.

Nếu cần thay option theo **một** connection:

~~~java
// Ví dụ: tạm dừng Netty tự đọc tiếp từ channel này.
channel.config().setAutoRead(false);

// Sau khi giải quyết áp lực và có điều kiện đọc lại:
channel.config().setAutoRead(true);
~~~

`setAutoRead(false)` không xóa các frame đã decode, không hủy request đã gửi đến worker pool và không tự giảm lượng công việc in-flight. Khi thiết kế backpressure cần quản lý **cả** số request đang xử lý và hàng đợi outbound, đồng thời có logic bật lại đọc để tránh kẹt vĩnh viễn.

Với option được áp dụng qua phương thức chung:

~~~java
boolean supported = channel.config().setOption(
    ChannelOption.TCP_NODELAY, true
);

if (!supported) {
    // Option không được channel/transport này hỗ trợ.
}
~~~

Không nên giả định mọi option đều thay đổi được lúc runtime hoặc có cùng hiệu lực trên mọi transport. Một số tùy chọn phải thiết lập trước bind/connect, hoặc do hệ điều hành quyết định mức hỗ trợ và giá trị hiệu dụng.

### Có thể thay AttributeKey sau khi handshake không?

Có. Ví dụ server gán `AUTH_STATE` ban đầu là `UNAUTHENTICATED`, sau khi xác thực thành công thì handler cập nhật attribute của chính channel:

~~~java
AttributeKey<String> authKey =
    AttributeKey.valueOf(AuthHandler.class, "authState");

channel.attr(authKey).set("UNAUTHENTICATED");

// Sau khi xác minh credential/token theo nghiệp vụ:
channel.attr(authKey).set("AUTHENTICATED");
~~~

Đây là đoạn minh họa: nên khai báo key ổn định ở phạm vi static của handler, có kiểu/trạng thái rõ ràng thay vì dùng chuỗi rời rạc trong chương trình thật. **Gắn cờ “AUTHENTICATED” không tự thực hiện xác thực**. Logic phân quyền phải kiểm tra dữ liệu đáng tin cậy, giới hạn thời hạn và không cho client tự chọn tùy ý attribute.

## 9. Tương tác với pipeline, EventLoop và ByteBuf

Attribute được gắn với `Channel`, còn code đọc/ghi attribute thường nằm trong `ChannelHandler`. Ví dụ pipeline:

~~~text
TCP Channel A
    |
    +-- Attr: SESSION -> SessionState(A)
    +-- Attr: ZONE    -> "public"
    |
    +-- SslHandler (nếu TLS)
    +-- FrameDecoder
    +-- MessageDecoder
    +-- AuthHandler       --> đọc/đổi SESSION của Channel A
    +-- BusinessHandler   --> dùng SESSION A để quyết định response
    +-- MessageEncoder

TCP Channel B
    |
    +-- Attr: SESSION -> SessionState(B) (đối tượng khác A)
    +-- Attr: ZONE    -> "public"
    +-- Pipeline B riêng
~~~

### 9.1. Không dùng AttributeKey để giữ ByteBuf không có ownership rõ ràng

Một `ByteBuf` inbound có thể sử dụng **reference counting**. Nếu handler giữ nó trong attribute để xử lý sau, phải hiểu ai đang sở hữu buffer và khi nào `retain()`/`release()`. Không được lưu một buffer rồi để `SimpleChannelInboundHandler<ByteBuf>` tự release ở cuối callback, sau đó tiếp tục đọc buffer đã bị giải phóng.

Có thể thay bằng:

- Parse dữ liệu cần thiết thành object Java bất biến rồi lưu object đó.
- Nếu cần giữ `ByteBuf`, `retain()` và `release()` theo đúng vòng đời, dọn khi channel đóng hoặc request bị hủy.
- Giới hạn dung lượng của dữ liệu được lưu trong attribute, tránh mỗi kết nối giữ lượng dữ liệu rất lớn.

Ví dụ `SessionState` trong bài chỉ lưu ID và counter, không giữ raw `ByteBuf`.

### 9.2. EventLoop tuần tự không đồng nghĩa mọi truy cập đều đơn luồng

Thông thường handler inbound của một channel chạy trên executor gắn với channel, giúp đơn giản hóa state theo kết nối. Tuy nhiên, việc sử dụng `DefaultEventExecutorGroup`, `CompletableFuture`, JDBC worker hoặc callback từ thư viện khác có thể đưa code ra những thread khác.

Khi đó:

- Đưa các cập nhật state cần tuần tự về đúng executor/`EventLoop` khi phù hợp.
- Hoặc dùng state thread-safe, tránh đọc/ghi đồng thời object mutable mà không phối hợp.
- Không chạy xử lý nặng/chặn trong `EventLoop.execute(...)` chỉ để tránh race; thao tác đưa về event loop phải ngắn.

### 9.3. TLS có phải ChannelOption không?

Không. Trong Netty, TLS thường được cung cấp bởi `SslHandler` trong pipeline với `SslContext` phù hợp. `ChannelOption` cấu hình transport và hành vi channel; `AttributeKey` có thể lưu thông tin phiên đã được ứng dụng xác minh, nhưng không thay thế handshake, chứng chỉ hay cơ chế bảo mật của TLS.

## 10. UDP: một Channel không nhất thiết tương ứng một peer

Với TCP server, mỗi client được accept có **child channel riêng**; lưu attribute theo channel thường là cách tự nhiên để giữ state gắn với kết nối ấy.

Với UDP server dùng `Bootstrap + NioDatagramChannel`, một datagram channel bind ở địa chỉ/cổng có thể nhận dữ liệu từ **nhiều địa chỉ peer**. Vì vậy:

- `Bootstrap.option(...)` cấu hình chính UDP datagram channel.
- `channel.attr(...)` gắn giá trị với **UDP channel**, không tự tạo một attribute namespace riêng cho từng sender.
- Nếu ứng dụng cần session theo từng thiết bị gửi UDP, phải thiết kế dữ liệu ánh xạ theo peer/session ID, quản lý TTL, giới hạn dung lượng, xác thực peer và tránh giả mạo địa chỉ.

~~~text
UDP channel bind(:9001)
    |
    +-- DatagramPacket(sender=A, payload=...)
    +-- DatagramPacket(sender=B, payload=...)
    +-- DatagramPacket(sender=C, payload=...)
    |
    +-- Channel.attr(STATE_KEY) -> state chung của UDP channel
    |
    +-- Session table do ứng dụng quản lý:
          A/sessionId1 -> state A
          B/sessionId2 -> state B
          C/sessionId3 -> state C
~~~

Không đưa `TCP_NODELAY` hoặc `SO_KEEPALIVE` của TCP vào UDP channel. UDP giữ ranh giới datagram nhưng không tự bảo đảm đến đích, thứ tự hoặc truyền lại; các yêu cầu tin cậy phải được xử lý ở tầng giao thức phù hợp.

## 11. Kiểm thử cấu hình và trạng thái theo kết nối

### 11.1. EmbeddedChannel để kiểm tra tính độc lập của attribute

`EmbeddedChannel` không cần socket thật và phù hợp kiểm tra logic handler, codec và state lưu trên channel. Ví dụ nhỏ sau kiểm tra cùng một khóa trên hai channel khác nhau:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;

public final class PerChannelAttributeCheck {
    private static final AttributeKey<String> SESSION =
        AttributeKey.valueOf(
            PerChannelAttributeCheck.class, "session");

    public static void main(String[] args) {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            a.attr(SESSION).set("A");
            b.attr(SESSION).set("B");

            if (!"A".equals(a.attr(SESSION).get())) {
                throw new AssertionError("State A incorrect");
            }
            if (!"B".equals(b.attr(SESSION).get())) {
                throw new AssertionError("State B incorrect");
            }

            a.attr(SESSION).set("A-updated");

            if (!"B".equals(b.attr(SESSION).get())) {
                throw new AssertionError(
                    "Attribute leaked across channels");
            }

            System.out.println("PASS: per-channel attributes");
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

Test chứng minh **giá trị attribute của hai channel độc lập** trong tình huống đã gán hai giá trị riêng. Nó không chứng minh `SO_KEEPALIVE` hoặc `TCP_NODELAY` đã được hệ điều hành thiết lập, cũng không đo hiệu năng của EventLoop thật.

Cần thêm một test dùng **cùng một mutable object** cho hai channel để minh họa trường hợp sai, nhưng không đưa cách lưu state chia sẻ đó vào ứng dụng thực.

### 11.2. Integration test cấu hình socket thật

Để xác nhận `ServerBootstrap.childOption(...)` được áp dụng, cần tạo server TCP thật, bind cổng `127.0.0.1:0` để hệ điều hành cấp cổng tạm, kết nối bằng client và kiểm tra option trên **accepted child channel**.

Ví dụ khung kiểm tra trong `ChannelInitializer.initChannel()`:

~~~java
Boolean childNoDelay = channel.config().getOption(
    ChannelOption.TCP_NODELAY);

if (!Boolean.TRUE.equals(childNoDelay)) {
    throw new IllegalStateException(
        "Expected TCP_NODELAY=true on accepted child channel");
}
~~~

Khung này chỉ phù hợp với transport/socket hỗ trợ `TCP_NODELAY` và bootstrap đã thiết lập child option tương ứng. Trong test hoàn chỉnh, cần gửi request qua socket, kiểm tra response, đóng client/server và shutdown event loop group.

### 11.3. Các kiểm tra cần có

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Hai client TCP có state request counter riêng | Counter không bị trộn giữa client |
| Cùng `AttributeKey` trên hai `Channel` | Giá trị độc lập khi gán instance riêng |
| `childAttr` với giá trị bất biến | Mỗi child đọc được cùng default hợp lệ |
| `childAttr` với object mutable dùng chung (negative test) | Chỉ ra lỗi chia sẻ tham chiếu và sửa bằng tạo state trong initializer |
| Cấu hình `TCP_NODELAY` hoặc `SO_KEEPALIVE` | Đọc lại config của accepted TCP channel, không chỉ config listener |
| `setAutoRead(false)` khi quá tải | Không đọc thêm không kiểm soát; bật đọc lại đúng lúc |
| Write buffer vượt high watermark | Chính sách tạm dừng/giảm tải hoạt động phù hợp |
| Reconnect tạo child channel mới | Không còn giữ nhầm attribute state của kết nối cũ |
| Channel đóng khi còn task bất đồng bộ | State/ByteBuf được dọn; callback đến muộn không dùng resource đã giải phóng |

Một số trạng thái outbound và hành vi socket rất khó kiểm chứng chỉ bằng `EmbeddedChannel`; nên kết hợp integration test với socket thật và load test có client chậm. Không khẳng định watermark “luôn chuyển ở đúng thời điểm” nếu chưa kiểm tra theo transport thực.

## 12. Những lỗi cấu hình thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng `option(TCP_NODELAY)` trên `ServerBootstrap` để cấu hình client | Option không nằm đúng phạm vi child TCP socket | Dùng `childOption(TCP_NODELAY, ...)` |
| Dùng `childOption(SO_BACKLOG)` | Lấy cấu hình hàng đợi accept áp cho child không phù hợp | Dùng `option(SO_BACKLOG, ...)` trên server channel |
| Tưởng `attr()` của listener cũng có trên accepted client | Child không có metadata mong muốn | Dùng `childAttr(...)` hoặc gán trong initializer |
| Dùng `childAttr(SESSION, new SessionState())` cho mutable state | Nhiều child có thể chia sẻ cùng tham chiếu state | Tạo instance mới trong `initChannel()` |
| Lấy `AttributeKey.valueOf(...)` với tên tùy biến theo request | Tạo nhiều key khó quản lý, tốn tài nguyên | Khóa ổn định static final |
| Cho rằng `AttributeKey` tự làm object thread-safe | Race trên counter/session khi nhiều thread cập nhật | Điều phối executor hoặc dùng đồng bộ phù hợp |
| Gắn `ByteBuf` vào attribute mà không giữ quyền sở hữu | Use-after-release hoặc memory leak | Copy/retain/release đúng vòng đời |
| Chỉ bật `SO_KEEPALIVE` để thay thế heartbeat | Timeout/khả năng phát hiện phụ thuộc OS | Dùng timeout/heartbeat cấp ứng dụng khi cần |
| Dùng `AUTO_READ=false` rồi không bao giờ bật lại | Kết nối không nhận thêm request | Thiết kế điều kiện đọc lại rõ ràng |
| Đặt `WRITE_BUFFER_WATER_MARK` rồi tiếp tục ghi vô hạn | Outbound queue vẫn có thể tăng | Theo dõi `isWritable()` và giới hạn tải |
| Dùng TCP `ChannelOption` cho UDP | Option không được hỗ trợ hoặc sai nghĩa | Kiểm tra đúng loại channel/transport |
| Thay cấu hình bootstrap rồi cho rằng client cũ đã cập nhật | Các channel đang chạy giữ config hiện tại của chúng | Thay từng channel có kiểm soát khi option hỗ trợ |
| Dùng attribute làm kho session bền vững | Mất state khi reconnect hoặc restart | Thiết kế session store riêng nếu cần |

## 13. Bài tập áp dụng

**Tình huống:** Một gateway Netty phục vụ 10.000 kết nối TCP. Mỗi kết nối cần tenant ID, trạng thái xác thực, số request đang xử lý và hạn mức hàng đợi ghi. Hệ thống có thêm một UDP socket nhận datagram từ nhiều thiết bị.

1. **Nên bật `TCP_NODELAY` ở đâu cho tất cả client TCP được accept?** Trong `ServerBootstrap.childOption(ChannelOption.TCP_NODELAY, true)`, không đặt vào option của listening channel.
2. **Tenant mặc định là một `String` bất biến giống nhau cho mọi client thì dùng gì?** `childAttr(TENANT_KEY, "public")` có thể phù hợp. Khi tenant được xác thực, chỉ cập nhật attribute của channel tương ứng.
3. **Có nên `childAttr(STATE_KEY, new MutableSessionState())` không?** Không nên nếu muốn state độc lập; object được truyền làm default là cùng một tham chiếu. Tạo state riêng trong `ChannelInitializer.initChannel()`.
4. **Nếu hai worker thread cùng tăng request counter bên trong attribute, có chắc an toàn không?** Không; atomic của attribute reference không bảo vệ phép tăng trong object mutable. Cần event-loop confinement hoặc primitive thread-safe.
5. **Cần dùng gì để đo áp lực outbound của TCP connection?** `Channel.isWritable()`, `channelWritabilityChanged()` và write-buffer watermarks, kết hợp giới hạn in-flight/queue ở tầng ứng dụng.
6. **`ChannelOption.SO_KEEPALIVE` có thay thế xác thực hoặc timeout ứng dụng không?** Không. Nó là tính năng TCP của OS; xác thực, idle timeout và heartbeat nghiệp vụ cần cơ chế riêng.
7. **Ở UDP socket nhận dữ liệu từ 500 sender, dùng `Channel.attr(SESSION_KEY)` có tạo 500 session riêng không?** Không. Attribute gắn với một UDP channel; cần state theo sender/session ID do ứng dụng quản lý.
8. **Một client reconnect có chắc giữ `AttributeKey.SESSION` cũ không?** Không. Channel mới có vòng đời và attribute state riêng; nếu cần tiếp tục phiên, thực hiện khôi phục từ nguồn tin cậy theo giao thức.

### Danh sách kiểm tra khi thiết kế Bootstrap

- [ ] Phân biệt `Bootstrap` client/UDP với `ServerBootstrap` TCP server.
- [ ] Đặt `option/attr` đúng server channel, `childOption/childAttr` đúng accepted child channel.
- [ ] Xác minh option hỗ trợ trên loại channel và transport thực tế.
- [ ] Khóa `AttributeKey` ổn định, có namespace và kiểu rõ ràng.
- [ ] Mỗi TCP connection có state mutable riêng, được giải phóng khi đóng.
- [ ] Có kế hoạch truy cập state an toàn khi xử lý bất đồng bộ trên executor khác.
- [ ] Có giới hạn frame, request in-flight, memory và outbound backpressure.
- [ ] Đã kiểm thử `EmbeddedChannel` cho state/handler và socket thật cho option của OS.
- [ ] Với UDP, không đánh đồng attribute của channel với session từng peer.
- [ ] TLS, xác thực và timeout được thiết kế ở đúng tầng thay vì trông chờ vào attribute/option.

**Ghi nhớ:** `ChannelOption` quyết định **cách một channel vận hành** ở mức cấu hình I/O; `AttributeKey` giúp **ghi nhớ dữ liệu ứng dụng** gắn với channel. Trong `ServerBootstrap`, `option/attr` dành cho listener, `childOption/childAttr` dành cho những TCP connection mới, còn `ChannelInitializer` là nơi phù hợp để tạo **state mutable thực sự riêng cho từng kết nối**. Chọn đúng phạm vi, hiểu ownership và kiểm thử bằng socket thật giúp tránh lỗi cấu hình ẩn, rò rỉ dữ liệu giữa client và nghẽn hệ thống khi tải lớn.
