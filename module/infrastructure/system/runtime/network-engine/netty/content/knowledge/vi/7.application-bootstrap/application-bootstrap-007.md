# handler và childHandler trong ServerBootstrap

> **Chương:** Khởi tạo ứng dụng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Khi khởi tạo TCP server bằng Netty, hai lời gọi dễ bị nhầm nhất là `ServerBootstrap.handler(...)` và `ServerBootstrap.childHandler(...)`. Chúng đều nhận `ChannelHandler`, nhưng **gắn handler vào hai loại Channel khác nhau**. Một bên là **server/listening Channel** phụ trách chấp nhận kết nối; bên còn lại là **child SocketChannel** đại diện cho từng kết nối TCP đã được chấp nhận.

Nhầm hai API này có thể khiến server vẫn bind thành công nhưng không decode được message của client, không phản hồi, hoặc xử lý sai vòng đời kết nối. Bài này giải thích chính xác trách nhiệm của mỗi bên, thứ tự khởi tạo, mối liên hệ với boss/worker EventLoop, cách cấu hình và kiểm thử thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **parent/server Channel** và **child/accepted Channel** trong Netty TCP server.
2. Giải thích `ServerBootstrap.handler(...)` gắn vào pipeline nào và `ServerBootstrap.childHandler(...)` gắn vào pipeline nào.
3. Mô tả quá trình `bind → accept → tạo child Channel → đăng ký EventLoop → chạy child pipeline`.
4. Chọn đúng `option(...)` hay `childOption(...)` cho các socket options điển hình.
5. Cấu hình `ServerBootstrap` gồm boss/worker `EventLoopGroup`, parent handler và child pipeline để tạo TCP echo server Netty 4.x.
6. Hiểu vì sao handler nghiệp vụ, decoder/encoder, `SslHandler` và cơ chế backpressure thường thuộc **child pipeline**.
7. Tránh lỗi chia sẻ `ChannelHandler` có mutable state giữa nhiều kết nối, block EventLoop hoặc giữ `ByteBuf` sai vòng đời.
8. Dùng `EmbeddedChannel` để kiểm thử child pipeline và biết lúc nào phải dùng integration test mở TCP socket thực.

## 2. Mô hình: một socket lắng nghe, nhiều socket kết nối

TCP server có **một socket lắng nghe** trên một địa chỉ/cổng. Khi có client kết nối, hệ điều hành và Netty **chấp nhận (accept)** kết nối, tạo ra một socket kết nối mới để trao đổi dữ liệu với riêng client đó.

```mermaid
flowchart TB
    B["ServerBootstrap"] --> P["Parent: NioServerSocketChannel<br/>lắng nghe TCP :9000"]
    B --> PH["handler(...)"]
    PH --> PP["Parent ChannelPipeline"]
    P --> A["accept kết nối"]
    A --> C1["Child SocketChannel A"]
    A --> C2["Child SocketChannel B"]
    A --> C3["Child SocketChannel C"]
    CH["childHandler(...)<br/>thường là ChannelInitializer"] --> C1
    CH --> C2
    CH --> C3
    C1 --> PL1["Pipeline A: codec → business"]
    C2 --> PL2["Pipeline B: codec → business"]
    C3 --> PL3["Pipeline C: codec → business"]
```

Mỗi child Channel có một `ChannelPipeline` riêng. `childHandler(...)` cung cấp logic **khởi tạo pipeline cho các kết nối mới**, không tạo một pipeline chung dùng cho toàn bộ client.

| Thành phần | Đại diện cho | Sự kiện thường quan tâm | Ví dụ handler phù hợp |
| --- | --- | --- | --- |
| **Parent `NioServerSocketChannel`** | Socket đang lắng nghe, nhận kết nối mới | Bind/active, accept, lỗi ở server socket | `LoggingHandler`, metrics kết nối ở phía parent |
| **Child `NioSocketChannel`** | Một kết nối TCP đã được accept | Active/inactive, đọc/ghi bytes, lỗi giao thức/kết nối | Frame decoder, `StringDecoder`, `StringEncoder`, `SslHandler`, business handler |
| **`ServerBootstrap`** | Đối tượng cấu hình cách khởi tạo server và child | Cấu hình trước bind | `group`, `channel`, `handler`, `childHandler`, `option`, `childOption` |
| **`ChannelInitializer<SocketChannel>`** | Handler đặc biệt xây pipeline của từng child | Khởi tạo Channel một lần | `pipeline.addLast(...)` các codec và nghiệp vụ |

**Điểm then chốt:** Parent và child là hai `Channel` khác nhau, có pipeline, vòng đời, socket options và EventLoop có thể khác nhau. Client gửi `PING\n` đến child SocketChannel, **không phải** trực tiếp đến parent server channel như một payload TCP ứng dụng.

## 3. `handler(...)` hoạt động trên parent server Channel

Đối với `ServerBootstrap`:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LoggingHandler(LogLevel.INFO));
```

Lệnh `handler(...)` gắn một `ChannelHandler` vào **pipeline của parent/server Channel** được tạo khi server bind. Đây là handler liên quan đến kênh đang lắng nghe. Với TCP, parent không có phiên giao tiếp dữ liệu ứng dụng `PING/PONG` như child SocketChannel.

Các mục đích thường phù hợp:

- Theo dõi server Channel được đăng ký, active/inactive, khi bind thành công hoặc bị đóng.
- Ghi metrics và log liên quan vòng đời socket lắng nghe hoặc những sự kiện accept đi qua pipeline parent.
- Quan sát và xử lý sự cố tại tầng chấp nhận kết nối, tùy vị trí handler trong pipeline.

**`ServerBootstrap.handler(...)` là tùy chọn đối với một TCP server thông thường.** Nếu không có nhu cầu parent logging/customization, bạn có thể bỏ nó. Netty vẫn cài đặt cơ chế nội bộ cần thiết để accept các kết nối khi khởi tạo `ServerBootstrap` hợp lệ.

### Một inbound event của parent có thể chứa gì?

Đối với server transport TCP thường dùng, khi một client được accept, parent pipeline có thể nhận một sự kiện inbound `channelRead` mang **một child `Channel` vừa chấp nhận**, không phải `ByteBuf` chứa dòng lệnh của client.

Ví dụ parent handler có quan sát sự kiện accept:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof Channel) {
        Channel accepted = (Channel) msg;
        System.out.println("Accepted: " + accepted.remoteAddress());
    }
    // Cực kỳ quan trọng: chuyển tiếp để handler accept nội bộ
    // của Netty tiếp tục đăng ký và khởi tạo child Channel.
    ctx.fireChannelRead(msg);
}
```

Handler này **không được giữ lại, bỏ qua hoặc tự ý giải phóng** sự kiện accept nếu nó không chịu trách nhiệm đầy đủ cho vòng đời child. Nếu chỉ cần quan sát, hãy forward sự kiện. Các chi tiết về internal acceptor là chi tiết triển khai của Netty, không nên viết logic nghiệp vụ phụ thuộc vào class nội bộ của thư viện.

Lưu ý: `ctx.fireChannelRead(msg)` tiếp tục truyền sự kiện inbound từ context hiện tại. Handler đứng sau trong pipeline có thể là thành phần nội bộ xử lý accept; nuốt event có thể làm child không được đăng ký đúng cách.

## 4. `childHandler(...)` hoạt động trên từng accepted child Channel

Đây là phần cần thiết cho một server TCP có logic xử lý dữ liệu client:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame", new LineBasedFrameDecoder(8192))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("business", new EchoHandler());
        }
    });
```

Trong ví dụ:

1. `ServerBootstrap` cấu hình **một quy tắc khởi tạo child pipeline** bằng `childHandler`.
2. Mỗi kết nối mới được accept có **SocketChannel riêng**.
3. `ChannelInitializer` lắp các handler vào **pipeline của chính child SocketChannel ấy**.
4. `LineBasedFrameDecoder` xử lý ranh giới message trên TCP byte stream; `StringDecoder` chuyển `ByteBuf` thành `String`; `EchoHandler` nhận chuỗi hoàn chỉnh và tạo response.
5. `StringEncoder` biến response trở lại UTF-8 để transport gửi bytes qua socket của child.

**`childHandler(...)` là thành phần phải được thiết lập để `ServerBootstrap` khởi tạo các child channels.** Nó không yêu cầu mỗi child có một instance `ChannelInitializer` mới; initializer có thể được dùng để tạo các handler/codec mới phù hợp cho từng Channel. Lưu ý handler được tái sử dụng phải tuân thủ quy tắc thread safety và trạng thái.

### Tại sao có `ChannelInitializer`?

`ChannelInitializer` là một `ChannelInboundHandler` đặc biệt, dùng để cấu hình pipeline khi Channel được đưa vào hoạt động. Nó thường thêm các handler rồi tự loại bỏ khỏi pipeline sau khi khởi tạo; việc xử lý những message về sau do các handler đã thêm đảm nhiệm.

Ví dụ này **không thể chỉ dùng `childHandler(new EchoHandler())`** nếu `EchoHandler` chỉ nhận `String` mà không có decoder: transport TCP thường phát inbound `ByteBuf` thô. Khi không có `LineBasedFrameDecoder`/`StringDecoder`, kiểu message không khớp và protocol framing chưa được xử lý.

## 5. Luồng tạo Channel: từ `bind` đến handler nghiệp vụ

```mermaid
sequenceDiagram
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Parent as Parent ServerChannel
    participant Worker as Worker EventLoop
    participant Child as Child SocketChannel
    participant Client as TCP client

    Main->>Parent: ServerBootstrap.bind(:9000)
    Parent->>Boss: Đăng ký server channel
    Main-->>Main: Bind future hoàn tất
    Client->>Parent: TCP connect
    Boss->>Parent: Readiness / accept
    Parent-->>Boss: Một child Channel mới
    Boss->>Child: Gắn childHandler / tùy chọn child
    Boss->>Worker: Đăng ký child Channel
    Worker->>Child: Khởi tạo/đưa pipeline vào hoạt động
    Client->>Child: Gửi bytes TCP
    Child->>Worker: Sự kiện I/O
    Worker->>Child: Frame decoder → business handler
    Child-->>Client: Phản hồi qua outbound pipeline
```

Sơ đồ là mô hình khái quát theo TCP server Netty 4.x thường gặp, không phải hợp đồng bắt buộc về thứ tự mọi callback trong tất cả transport. Đặc biệt, việc **gắn initializer**, **đăng ký child** và **gọi `initChannel`** có các bước bất đồng bộ; không nên viết logic phụ thuộc vào một thread/timing khởi tạo cụ thể ngoài những bảo đảm của API.

### Phân biệt thời điểm

| Thời điểm | Channel nào? | Việc đang xảy ra |
| --- | --- | --- |
| `ServerBootstrap.bind(port)` | Parent | Tạo, đăng ký và bind server socket |
| Parent `channelActive` | Parent | Kênh lắng nghe chuyển active |
| Parent xử lý accept | Parent | Có kết nối mới từ kernel/transport |
| Child được tạo | Child | Xuất hiện kênh riêng cho peer TCP |
| `childHandler` khởi tạo | Child | Cài frame decoder, message codec và logic |
| Child `channelActive` | Child | Kết nối đã active, thường có thể bắt đầu trao đổi dữ liệu |
| Child `channelRead` / `channelRead0` | Child | Dữ liệu của đúng kết nối ấy vào pipeline |
| Child `channelInactive` | Child | Kết nối bị đóng/không còn active |
| Parent `channelInactive` | Parent | Socket lắng nghe không còn active; các kết nối còn lại cần được xử lý theo chính sách vận hành |

**Không xem parent `channelActive` là “mỗi client vừa kết nối”.** Nó là trạng thái của server listening Channel. Nếu cần theo dõi vòng đời *mỗi client*, đặt callback trong handler của child pipeline.

## 6. Liên hệ boss/worker EventLoopGroup

Cấu hình điển hình:

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class);
```

- **Boss group:** thường xử lý I/O accept của parent listening Channel; có thể chỉ cần một EventLoop ở ví dụ đơn giản.
- **Worker group:** quản lý nhiều child SocketChannel đã chấp nhận; EventLoop xử lý đọc/ghi và callbacks cho những Channel tương ứng.
- **Một EventLoop có thể phục vụ nhiều Channel.** Netty không yêu cầu mỗi client có một thread riêng.
- **`handler`/`childHandler` chọn pipeline, không tự tạo thread.** Nếu handler blocking, nó có thể làm chậm nhiều Channel dùng chung EventLoop.

Có thể cấu hình `group(singleGroup)` cho một số mục đích; khi đó Netty dùng chung group theo cấu hình, nhưng **khái niệm parent và child Channel vẫn khác nhau**.

### Thread ownership và trạng thái

Ở cấu hình phổ biến, child handler callback chạy trên EventLoop của child. Một handler có field `lastRequestId`, `sessionState` nên thuộc về từng Channel/phiên, hoặc bảo vệ state dùng chung phù hợp. Nếu offload nghiệp vụ sang executor khác, đừng tự ý sửa các field đó từ worker; post lại completion về executor sở hữu state trước khi cập nhật.

`channel.eventLoop()` trả về EventLoop của một Channel đã đăng ký; `ctx.executor()` thường là executor của callback handler hiện tại. Hai giá trị có thể khác nếu handler được gắn vào một `EventExecutorGroup` riêng.

**Không sử dụng `bossGroup.next()` để gửi response cho một child Channel bất kỳ**. Nếu cần thao tác state của child trên loop sở hữu, dùng `child.eventLoop()` hoặc `ctx.executor()` theo cách bạn đã bố trí handler.

## 7. `option(...)` và `childOption(...)` cũng phân chia parent/child

Bên cạnh `handler`/`childHandler`, `ServerBootstrap` có hai cách đặt cấu hình:

```java
bootstrap
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(64 * 1024, 128 * 1024));
```

| API | Áp dụng cho | Ví dụ phù hợp | Ý nghĩa |
| --- | --- | --- | --- |
| `option(...)` | **Parent/listening Channel** | `SO_BACKLOG`, tùy chọn lắng nghe của server | Cấu hình server socket |
| `childOption(...)` | **Accepted child Channels** | `TCP_NODELAY`, `SO_KEEPALIVE`, `WRITE_BUFFER_WATER_MARK` | Cấu hình socket kết nối và outbound của mỗi client |
| `handler(...)` | Pipeline của **parent** | Theo dõi accept/listening lifecycle | Nhận parent events |
| `childHandler(...)` | Pipeline của **child** | Decoder, TLS, business handler | Nhận/gửi message ứng dụng |

**Không nhầm backlog với số kết nối đang phục vụ.** `SO_BACKLOG` là tham số yêu cầu độ dài hàng đợi kết nối chờ accept theo semantics kernel, có thể bị hệ điều hành điều chỉnh; nó không giới hạn tổng số client đã accept hoặc độ dài queue task nghiệp vụ.

**Không nhầm `SO_KEEPALIVE` với heartbeat của giao thức ứng dụng.** TCP keepalive là cơ chế kernel với các khoảng thời gian/tùy chọn tùy nền tảng; ứng dụng vẫn có thể cần idle timeout và heartbeat riêng.

**`WRITE_BUFFER_WATER_MARK`** kiểm soát các ngưỡng pending bytes trong outbound của Netty, tạo tín hiệu qua `Channel.isWritable()`; nó không tự dừng producer và không phải `SO_SNDBUF` của kernel.

## 8. Ví dụ hoàn chỉnh: parent quan sát accept, child xử lý echo

Ví dụ dưới đây dùng **Netty 4.x và Java**, triển khai TCP server trên cổng 9000. Có thể lưu lớp ở `BootstrapHandlerDemo.java` trong dự án đã khai báo dependency Netty. Một parent handler chỉ ghi nhận sự kiện lắng nghe/accept; mỗi accepted child có pipeline xử lý một dòng UTF-8 và trả `ACK: <line>\n`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class BootstrapHandlerDemo {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)

                // Parent: kênh đang lắng nghe và chấp nhận kết nối.
                .handler(new ParentTraceHandler())
                .option(ChannelOption.SO_BACKLOG, 128)

                // Child: mỗi TCP connection đã được accept.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 128 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configureChildPipeline(ch.pipeline());
                    }
                });

            Channel listeningChannel =
                bootstrap.bind(9000).sync().channel();

            System.out.println("Listening on TCP port 9000");
            listeningChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    // Dùng chung hàm cấu hình giữa child initializer và bài test.
    // Mỗi lần gọi tạo handler mới cho pipeline được truyền vào.
    static void configureChildPipeline(ChannelPipeline pipeline) {
        pipeline
            .addLast("framing", new LineBasedFrameDecoder(8192))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new EchoHandler());
    }

    private static final class ParentTraceHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("[parent] listening channel active");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof Channel) {
                Channel child = (Channel) msg;
                System.out.println("[parent] accepted "
                    + child.remoteAddress());
            }

            // Không nuốt event accept: chuyển tới handler phía sau.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("[parent] " + cause);
            // Cho phần pipeline phía sau quyết định chính sách lỗi.
            ctx.fireExceptionCaught(cause);
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("[child] active "
                + ctx.channel().remoteAddress());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Chuỗi đã được tách frame và giải mã UTF-8.
            ctx.writeAndFlush("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("[child] inactive "
                + ctx.channel().remoteAddress());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("[child] " + cause);
            ctx.close(); // Đóng child, không đóng cả server listening socket.
        }
    }
}
```

### 8.1. Vì sao đây là hai handler khác nhau?

`ParentTraceHandler`:

- Nằm trong **parent pipeline** bởi `ServerBootstrap.handler(...)`.
- Thấy lifecycle của server channel và có thể quan sát child được accept.
- Chuyển tiếp `channelRead(msg)` để cơ chế accept tiếp tục; không giải mã `PING`.
- Không đóng toàn bộ server mỗi khi một client gặp lỗi. Chính sách xử lý parent error cần được quyết định riêng.

`EchoHandler`:

- Được thêm vào **child pipeline** từ `childHandler(...)`.
- Nhận `String` đã decode từ **một kết nối**.
- Gửi phản hồi qua `StringEncoder` ở cùng child pipeline.
- Khi lỗi riêng kết nối xảy ra, có thể đóng **child Channel** đó mà các kết nối khác và socket lắng nghe vẫn tiếp tục hoạt động.

### 8.2. Vì sao có `configureChildPipeline(...)`?

Đây là một hàm cấu hình tập trung để lắp cùng các handler cho từng child và thuận tiện kiểm thử. Mỗi lần gọi tạo một `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và `EchoHandler` mới.

Một số handler là **stateful**, ví dụ `ByteToMessageDecoder` có dữ liệu tích lũy từ các lần đọc. Không được tái sử dụng cùng instance decoder stateful cho nhiều Channel. Việc tạo handler mới trong mỗi lần `initChannel` giúp các kết nối độc lập.

### 8.3. Thử nghiệm bằng TCP client

Trên môi trường có công cụ dòng lệnh TCP client như `nc`, sau khi server chạy, kết nối đến cổng 9000 rồi gửi dòng:

```text
Client gửi: ping\n
Server trả: ACK: ping\n

Client gửi: hello\n
Server trả: ACK: hello\n
```

Ký hiệu `\n` ở đây là **ký tự newline thật**, không phải hai ký tự gạch chéo ngược và `n`. Khi client kết nối, parent có thể ghi nhận accept; child log active, sau đó xử lý các dòng; client ngắt thì child log inactive. **Parent không phát một `channelActive` mới cho mỗi client**.

Các câu lệnh như `nc 127.0.0.1 9000` phù hợp ở những hệ điều hành đã cài netcat. Việc chạy, cổng lắng nghe và output cụ thể còn phụ thuộc môi trường.

## 9. Hướng inbound/outbound của child pipeline

Với child pipeline ví dụ:

```text
HEAD
   │ inbound từ transport
   ▼
[LineBasedFrameDecoder]    ByteBuf → frame ByteBuf
   ▼
[StringDecoder]            frame ByteBuf → String
   ▼
[StringEncoder]            handler outbound, inbound bỏ qua
   ▼
[EchoHandler]              nhận String, tạo "ACK: ..."
   ▼
TAIL
```

Outbound từ `EchoHandler` khi gọi `ctx.writeAndFlush(String)` sẽ đi **ngược từ vị trí context handler**:

```mermaid
flowchart LR
    B["EchoHandler: String ACK: ping"] --> E["StringEncoder: UTF-8 bytes"]
    E --> T["Child SocketChannel transport"]
    T --> C["TCP client"]
```

Vì vậy `StringEncoder` phải đứng **trước EchoHandler** trong thứ tự pipeline nếu handler gọi `ctx.writeAndFlush`. Nếu đặt encoder sau EchoHandler, đường outbound bắt đầu từ context sẽ bỏ qua encoder đó.

Cũng cần phân biệt:

- `ctx.writeAndFlush(msg)` bắt đầu lan truyền outbound từ **trước context hiện tại**.
- `ctx.channel().writeAndFlush(msg)` bắt đầu từ **đuôi pipeline**.
- `ctx.fireChannelRead(msg)` là forward **inbound** từ context.
- Thứ tự các inbound/outbound handler có thể được phối hợp trong một pipeline; không bắt buộc tách hai pipeline độc lập.

**Parent pipeline không đi vào đường codec của child.** Nếu bạn thêm `StringDecoder` vào `handler(...)` của parent, nó không tự xuất hiện ở mọi child và không giải mã được TCP payload của các child.

## 10. Những lỗi cấu hình thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đặt business handler vào `ServerBootstrap.handler(...)` | Handler ở listening Channel, không nhận request payload của client | Thêm business handler trong `childHandler(...)` |
| Chỉ thiết lập `handler(...)`, quên `childHandler(...)` | `ServerBootstrap` không có bộ khởi tạo child bắt buộc | Cung cấp `childHandler` với pipeline xử lý kết nối |
| Dùng `childHandler(new Handler())` nhưng handler cần codec và framing | Handler nhận kiểu không mong đợi hoặc không tách được message | Dùng `ChannelInitializer` để lắp đầy đủ pipeline |
| Đặt `StringEncoder` sau business rồi gọi `ctx.writeAndFlush(String)` | Outbound bỏ qua encoder, có thể lỗi kiểu dữ liệu khi ghi | Đặt encoder trước business handler |
| Nuốt `channelRead` trong parent handler | Sự kiện accept không đến thành phần nội bộ tiếp theo | Luôn forward nếu chỉ quan sát |
| Đặt `SO_BACKLOG` trong `childOption` | Tùy chọn không phù hợp accepted child | Đặt bằng `option(...)` của parent |
| Đặt `TCP_NODELAY` trong `option` cho listening server socket | Tùy chọn có thể không áp dụng đúng đối tượng socket | Dùng `childOption(...)` |
| Dùng chung một decoder có state giữa các child | Trộn/corrupt dữ liệu giữa kết nối; handler có thể không `@Sharable` | Tạo decoder mới cho từng child |
| Đóng parent khi một child gặp lỗi protocol | Mất khả năng accept client mới | Đóng child tương ứng; xử lý parent error riêng |
| Gọi DB blocking hoặc `Thread.sleep` trong child callback | Làm chậm các Channel cùng worker EventLoop | Dùng API async hoặc bounded business executor |
| Không giới hạn kích thước frame | Client chậm/lỗi có thể chiếm bộ nhớ | Giới hạn decoder, timeout và resource limits |
| Dùng `writeAndFlush` thành công như ACK nghiệp vụ | Có thể báo thành công trước khi client xử lý | Quy định ACK tầng ứng dụng nếu cần |

### Kết nối bị lỗi ảnh hưởng parent không?

Các vấn đề như client gửi frame quá dài, tắt kết nối đột ngột, TLS handshake không thành công thường được xử lý theo **child pipeline/vòng đời của child**. Đóng một child **không đồng nghĩa** đóng listening parent.

Ngược lại, parent gặp sự cố bind, socket bị đóng hoặc không accept được kết nối có thể ảnh hưởng khả năng nhận client mới. Khi điều tra, hãy phân biệt log **server listening Channel** với log **child SocketChannel**.

## 11. Handler instance, `@Sharable` và trạng thái từng kết nối

Một sai lầm nguy hiểm là tạo **một handler stateful** rồi sử dụng chung cho tất cả child channels:

```java
// Sai nếu StatefulHandler chứa trạng thái thay đổi theo từng client:
StatefulHandler shared = new StatefulHandler();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(shared); // Không nên làm như vậy.
    }
});
```

Với stateful handler, việc tái sử dụng có thể gây:

- Netty không cho thêm cùng một instance handler không `@Sharable` vào nhiều pipeline.
- Nếu cưỡng ép dùng chung mutable state mà không có đồng bộ, dữ liệu của các client có thể lẫn nhau.
- Handler không thể duy trì riêng từng phiên, ví dụ bộ đếm message, trạng thái đăng nhập hoặc frame chưa hoàn chỉnh.

Phương án thông thường:

```java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new StatefulHandler());
    }
});
```

Chỉ dùng `@ChannelHandler.Sharable` khi handler **thực sự có thể dùng chung** theo hợp đồng của nó; tránh đánh dấu `@Sharable` chỉ để loại bỏ lỗi cấu hình. Với state phiên, có thể dùng handler riêng, `Channel.attr(AttributeKey<T>)` hoặc đối tượng session liên kết với Channel.

**Đặc biệt:** các decoder tích lũy byte như `ByteToMessageDecoder` hoặc `LineBasedFrameDecoder` là thành phần phụ thuộc trạng thái từng stream, phải tạo mới cho mỗi child pipeline.

### Có thể dùng lại ChannelInitializer không?

Có. Một initializer không giữ trạng thái session riêng thường có thể được cấu hình một lần qua `childHandler` rồi thực hiện khởi tạo cho nhiều child. Điều cần kiểm soát là **những handler được initializer thêm vào**, không phải số lần tạo initializer.

## 12. TLS và bảo mật: thường nằm ở childHandler

Đối với một TCP service cần TLS, mỗi kết nối có handshake và trạng thái mã hóa riêng. Vì vậy `SslHandler` thường được tạo **cho từng child Channel** và đặt trước application codec:

```java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("tls", sslContext.newHandler(ch.alloc()))
            .addLast("frame", new LineBasedFrameDecoder(8192))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new SecureCommandHandler());
    }
});
```

Đoạn này là **minh họa vị trí handler**, giả định `sslContext` là `SslContext` đã được cấu hình hợp lệ và `SecureCommandHandler` đã được định nghĩa. Nó không phải một chương trình độc lập.

Với inbound: **encrypted TCP bytes → `SslHandler` giải mã → frame decoder → message decoder → business**. Chiều outbound đi ngược: **business → encoder → `SslHandler` mã hóa → transport**.

Không thêm **một `SslHandler` instance dùng chung** cho tất cả client. Mỗi child cần SSL engine/trạng thái handshake phù hợp. Khi handshake thất bại, đóng **child** theo chính sách; không đóng parent listening Channel vì lỗi bảo mật của một client.

Ở production còn cần chính sách chứng chỉ, trust, hostname verification (đối với client), phiên bản TLS/cipher, timeout handshake và xử lý closure rõ ràng. Các yếu tố này vượt phạm vi ví dụ echo không có TLS ở mục 8.

## 13. Backpressure và ByteBuf thuộc kết nối nào?

Với TCP, `ByteBuf` chứa dữ liệu inbound thường được phát vào **child pipeline**, không phải parent. Codec và business handler nhận/giải phóng buffer theo quy tắc reference counting của Netty.

- Nếu `SimpleChannelInboundHandler<ByteBuf>` mặc định tiêu thụ message, nó auto-release sau `channelRead0`; không giữ buffer đó để dùng về sau nếu chưa `retain` hoặc copy.
- Nếu một `ChannelInboundHandlerAdapter` tiêu thụ `ByteBuf` mà không forward, phải release theo ownership của handler.
- Nếu handler gọi `ctx.fireChannelRead(msg)`, nó chuyển message cho handler phía sau, không được release sớm.
- Mỗi decoder tích lũy buffer theo **child**; giới hạn frame cần áp dụng trên **từng kết nối**.
- `ChannelOption.WRITE_BUFFER_WATER_MARK` trong `childOption` ảnh hưởng đến outbound pending của **mỗi child Channel**; `isWritable()` và `channelWritabilityChanged` là tín hiệu để điều tiết nguồn phát.

Ví dụ một child stream tạo dữ liệu nhanh hơn peer đọc:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeBoundedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Đây là **mã giả**: `producer` do ứng dụng định nghĩa và phải thật sự tuân thủ pause/resume. Watermark chỉ báo trạng thái, không tự giảm tải producer. Cũng không nên lấy một child `isWritable()==false` rồi tạm dừng **cả parent server** nếu chính sách không yêu cầu; những client khác có thể vẫn khỏe.

**Khi sử dụng TLS**, lớp mã hóa có thêm buffer/trạng thái riêng; dữ liệu `ByteBuf` của application và byte ghi xuống kernel có thể khác nhau về kích thước.

## 14. `Bootstrap.handler(...)` của client khác gì `ServerBootstrap`?

Netty có hai lớp cấu hình dễ nhầm tên:

| Vai trò | API | Mục tiêu |
| --- | --- | --- |
| TCP server | `ServerBootstrap` | Tạo **parent server Channel** nhận kết nối và nhiều **child SocketChannel** |
| TCP client | `Bootstrap` | Khởi tạo **một Channel kết nối ra** (hoặc loại Channel phù hợp transport) |

Ở TCP client:

```java
Bootstrap client = new Bootstrap()
    .group(clientEventLoopGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ClientProtocolHandler());
        }
    });
```

`Bootstrap.handler(...)` trên client là **handler cho chính Channel kết nối ra**; không có mô hình parent accept/childHandler như TCP server. Vì vậy không được suy luận rằng cứ gọi `handler(...)` thì luôn là “server listening handler” — phải xem đối tượng đang là **`ServerBootstrap` hay `Bootstrap`**.

Ở UDP, server thường dùng `Bootstrap` với `NioDatagramChannel` vì UDP gửi/nhận datagram, không tạo accepted child SocketChannel cho từng datagram như TCP. Không áp dụng nguyên xi `ServerBootstrap.childHandler` của TCP vào một UDP service.

## 15. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra codec/handler của **child pipeline** mà không cần bind TCP socket. Ví dụ dưới sử dụng đúng hàm `configureChildPipeline(...)` từ server ở mục 8, nên test thực sự kiểm tra cùng bộ handler được khởi tạo cho kết nối.

Cần Netty 4.x và JUnit Jupiter; đặt test trong cùng package với `BootstrapHandlerDemo` để gọi hàm cấu hình package-private.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BootstrapHandlerDemoTest {
    @Test
    void childPipelineDecodesFragmentedLineAndEncodesResponse() {
        EmbeddedChannel ch = new EmbeddedChannel();
        BootstrapHandlerDemo.configureChildPipeline(ch.pipeline());

        try {
            // Mảnh đầu chưa có newline: decoder chưa phát String.
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Mảnh tiếp theo kết thúc dòng: business handler xử lý.
            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ACK: ping\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Bài test xác minh **framing + decode + business + encode**: TCP bytes bị chia làm hai mảnh vẫn tạo một phản hồi hợp lệ. Buffer outbound đọc bởi test được release để không rò rỉ reference count.

**Giới hạn quan trọng:** `EmbeddedChannel` không thật sự chạy `ServerBootstrap.bind/accept`, không có listening server socket và không kiểm tra sự khác biệt của `handler`/`childHandler` khi Netty đăng ký Channel thật. Muốn xác nhận wiring parent/child, cần **integration test** với TCP socket.

### Kịch bản integration test cần có

1. Bind server vào cổng khả dụng, ưu tiên cổng tạm `0` trong test; đọc địa chỉ thực tế từ listening Channel.
2. Tạo hai TCP client riêng, kết nối và gửi `"a\n"` / `"b\n"`.
3. Xác nhận mỗi client nhận `"ACK: a\n"` / `"ACK: b\n"`, không lẫn dữ liệu.
4. Xác nhận parent handler ghi nhận việc accept mà business handler được tạo cho hai child.
5. Đóng client A; xác nhận client B còn có thể gửi/nhận và parent vẫn lắng nghe.
6. Gửi một dòng dài vượt giới hạn decoder ở một child; xác nhận chính sách lỗi chỉ tác động tới child phù hợp.
7. Đóng listening Channel và shutdown EventLoopGroups sau test, kiểm tra không treo thread/buffer.

Những kiểm thử tiếp theo nên mô phỏng client đọc chậm (backpressure), handshake TLS, timeout, lỗi decode và shutdown theo kế hoạch.

## 16. Cách debug khi server bind thành công nhưng client không có response

Tách chẩn đoán thành ba lớp:

| Triệu chứng | Điểm kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Bind báo lỗi | Parent, port, `SO_BACKLOG`, quyền và địa chỉ | Server chưa lắng nghe thành công |
| Bind thành công nhưng không accept | Network/firewall, listener, boss EventLoop, parent pipeline | Client chưa tới tầng child |
| Accept có log nhưng child không active | Đăng ký child, worker EventLoop, `childHandler`, ngoại lệ khởi tạo | Child chưa vào vòng đời I/O đúng |
| Child active nhưng `channelRead0` không chạy | Child framing/codec và kiểu message | TCP bytes chưa thành String/message |
| `channelRead0` chạy nhưng client nhận bytes sai | Outbound encoder, vị trí handler, flush | Đường outbound chưa đúng |
| Một client lỗi làm mọi client ngừng | Đóng nhầm parent hoặc blocking boss/worker | Phân biệt phạm vi lỗi parent/child |
| Chỉ chậm ở tải cao | Blocking handler, outbound backlog, worker saturation | Đo EventLoop/task latency, `isWritable()` và queue |
| Chỉ hỏng khi bật TLS | Thứ tự `SslHandler`, handshake, certificate, codec trên plaintext | Kiểm tra child pipeline/TLS policy |

Trong thực tế, thứ tự điều tra thường hiệu quả là: **đã bind chưa → đã accept chưa → child đã active chưa → frame decoder đã phát message chưa → handler đã tạo response chưa → outbound encoder có chuyển đúng byte chưa**.

Không bật log cho từng byte hoặc gọi `System.out.println` trên EventLoop ở môi trường tải cao; logging đồng bộ có thể trở thành nguyên nhân làm chậm hệ thống mà bạn đang chẩn đoán.

## 17. Bài tập thực hành

### Bài A — Xác định đúng pipeline

Cho hai dòng cấu hình:

```java
.handler(new MyHandler())
.childHandler(new ChannelInitializer<SocketChannel>() { /* ... */ })
```

Trả lời: handler nào gắn với Channel lắng nghe? Handler nào tạo codec cho mỗi kết nối? Nếu client gửi `PING`, handler nào thực sự đọc dữ liệu ứng dụng?

### Bài B — Thêm child connection metrics

Thêm vào child pipeline một handler cập nhật số kết nối active bằng một bộ đếm thread-safe. Đảm bảo việc tăng/giảm không bị trùng khi kết nối đóng bất thường. So sánh với metric “số sự kiện accept” quan sát tại parent và giải thích vì sao hai số có thể khác tại một thời điểm.

### Bài C — Thêm TLS cho mỗi child

Dùng `SslContext` hợp lệ và thêm `SslHandler` đầu child pipeline. Xác định thứ tự inbound/outbound mới, thử client TLS hợp lệ và client handshake lỗi. Kiểm tra rằng lỗi TLS một client không làm đóng listening Channel.

### Bài D — Sửa lỗi chia sẻ handler

Tạo `StatefulHandler` có bộ đếm request riêng của kết nối. Thử đặt một instance vào nhiều child pipeline và quan sát lỗi hoặc race. Sau đó sửa bằng cách tạo handler riêng trong `initChannel`; kiểm tra mỗi client có số đếm độc lập.

### Bài E — Kiểm thử ghi nhận accept và phản hồi

Viết integration test lắng nghe cổng `0`, tạo hai client TCP và gửi các dòng khác nhau. Dùng latch/metrics ở parent để xác nhận số connection được accept và theo dõi child lifecycle. Nhớ đóng từng child, parent và hai EventLoopGroup khi test kết thúc.

### Câu hỏi tự đánh giá

1. `ServerBootstrap.handler(...)` và `childHandler(...)` gắn vào những Channel nào?
2. Tại sao `LineBasedFrameDecoder` cần nằm trong child pipeline?
3. Parent `channelActive` có được gọi một lần mỗi khi client mới kết nối không?
4. Vì sao parent `channelRead` chỉ quan sát accept nên phải forward message?
5. `option(SO_BACKLOG)` và `childOption(TCP_NODELAY)` thuộc hai loại socket nào?
6. `ChannelInitializer` tồn tại trong pipeline mãi không?
7. Có thể gắn một instance `ByteToMessageDecoder` vào nhiều child pipeline không?
8. Khi handler gọi `ctx.writeAndFlush(String)`, vì sao encoder phải nằm trước nó?
9. Khi một child gặp exception và bị close, parent có bắt buộc phải close không?
10. `Bootstrap.handler(...)` ở client có ý nghĩa giống `ServerBootstrap.handler(...)` ở server không?
11. Vì sao `EmbeddedChannel` không kiểm tra được wiring accept của `ServerBootstrap`?
12. Nếu child business handler gọi JDBC đồng bộ, client nào khác có thể bị ảnh hưởng?

## 18. Ghi nhớ

**`ServerBootstrap.handler(...)` cấu hình handler cho parent listening Channel; `ServerBootstrap.childHandler(...)` cấu hình handler/initializer cho từng accepted child SocketChannel.** Parent thường phục vụ bind/accept và được quản lý bởi boss EventLoop; child trao đổi bytes, giải mã message, chạy business handler và phát phản hồi trên worker EventLoop. `option` tương ứng parent, `childOption` tương ứng child. Phân chia đúng hai pipeline giúp kiểm soát vòng đời từng kết nối, xử lý lỗi đúng phạm vi, đặt TLS/codec/backpressure đúng nơi, quản lý `ByteBuf` an toàn và kiểm thử hiệu quả bằng EmbeddedChannel kết hợp integration test TCP thật.

