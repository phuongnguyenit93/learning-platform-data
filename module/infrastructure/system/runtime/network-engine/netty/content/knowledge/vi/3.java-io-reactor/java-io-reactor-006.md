# Một Reactor và nhiều Reactor

## 1. Mục tiêu và bối cảnh

Trong chương **Java I/O và Reactor**, câu hỏi “một Reactor hay nhiều Reactor?” liên quan trực tiếp đến cách ứng dụng mạng nhận kết nối, phát hiện socket sẵn sàng đọc/ghi và phân phối công việc cho các luồng. Với module `RUNTIME_NETWORK_ENGINE_NETTY`, kiến thức này giúp giải thích tại sao Netty có `EventLoop`, `EventLoopGroup`, `Channel`, `ServerBootstrap` và `ChannelPipeline`; từ đó xây dựng client/server bất đồng bộ, quản lý `ByteBuf`, backpressure, TLS và tránh chặn event loop.

Hai mô hình được so sánh ở đây là:

- **Một Reactor (single Reactor):** một vòng lặp sự kiện quản lý việc chấp nhận kết nối và các sự kiện I/O của các kết nối đó.
- **Nhiều Reactor (multi Reactor):** có từ hai vòng lặp sự kiện trở lên, thường phân vai một nhóm **acceptor/boss** nhận kết nối và nhóm **worker** xử lý I/O trên các kết nối đã chấp nhận.

**Reactor** là một **mẫu kiến trúc xử lý sự kiện**, không nhất thiết là một class cụ thể. Trong Java NIO, Reactor thường xây dựng trên `Selector`, `SelectableChannel` và `SelectionKey`. Trong Netty NIO transport, `NioEventLoop` hiện thực vai trò vòng lặp sự kiện cho các kênh thuộc nó. Một `EventLoopGroup` quản lý nhiều `EventLoop`; vì vậy đừng đồng nhất một group với một Reactor duy nhất.

Sau bài này, bạn cần phân biệt được **connection**, **event**, **handler**, **luồng**; vẽ luồng tiếp nhận/kích hoạt handler trong cả hai mô hình; cấu hình thử single/multi Reactor bằng Netty; và chọn mô hình dựa trên đo đạc thay vì chỉ nhìn số kết nối.

## 2. Reactor hoạt động như thế nào?

### 2.1. Bài toán của thread-per-connection

Trong mô hình blocking I/O đơn giản, server có thể dùng một luồng cho mỗi kết nối:

```text
ServerSocket.accept()
  ├── Connection A → Thread A → blocking read()
  ├── Connection B → Thread B → blocking read()
  └── Connection C → Thread C → blocking read()
```

Khi phần lớn client giữ kết nối nhưng ít trao đổi, nhiều thread nằm chờ I/O. Số lượng thread lớn gây chi phí stack memory, scheduling và chuyển ngữ cảnh; không vì vậy mà throughput ứng dụng tự tăng. Mô hình này vẫn có thể hợp lý với quy mô nhỏ hoặc nền tảng thread khác, nhưng giới hạn truyền thống của một thread hệ điều hành cho mỗi kết nối là lý do Reactor trở nên hữu ích.

Trong mô hình **non-blocking I/O**, server đăng ký các socket với một bộ phân kênh (multiplexer) rồi xử lý socket nào có sự kiện sẵn sàng. Một số lượng nhỏ thread có thể phục vụ nhiều kết nối.

### 2.2. Bốn thành phần khái niệm

| Thành phần | Trách nhiệm | Java NIO / Netty |
| --- | --- | --- |
| **Event demultiplexer** | Theo dõi nhiều socket và phát hiện sự kiện readiness. | `Selector`; Netty NIO transport tích hợp vào `NioEventLoop`. |
| **Reactor loop** | Đợi sự kiện, phân loại, gọi handler đã đăng ký. | Vòng `select()`/xử lý key; `EventLoop`. |
| **Handler** | Phản ứng với accept, read, write, exception; điều khiển logic protocol. | `ChannelHandler` trong `ChannelPipeline`. |
| **Channel / socket** | Đại diện kết nối hoặc endpoint dữ liệu. | `SocketChannel`, `ServerSocketChannel`; Netty `Channel`. |

Một vòng Reactor khái niệm:

```mermaid
flowchart LR
    A["Nhiều TCP socket"] --> B["Bộ chọn sự kiện (Selector)"]
    B --> C["Reactor / EventLoop"]
    C --> D{"Sự kiện?"}
    D -->|ACCEPT| E["Đăng ký socket mới"]
    D -->|READ| F["Đọc byte / decode"]
    D -->|WRITE| G["Ghi byte còn chờ"]
    E --> B
    F --> H["Handler nghiệp vụ"]
    G --> B
    H --> B
```

Một event loop NIO thực tế còn xử lý **tác vụ được schedule**, thay đổi đăng ký interest và các công việc nội bộ. Sự kiện *readable* nghĩa là socket hiện có thể đọc mà không chờ theo cơ chế blocking thông thường; **không đảm bảo đọc được một thông điệp ứng dụng hoàn chỉnh**. Một sự kiện *writable* cũng không đảm bảo toàn bộ payload lớn có thể ghi hết trong một lần.

**Reactor khác với “mỗi sự kiện một thread”:** Reactor định tuyến sự kiện đến callback trên loop thread (hoặc executor theo cấu hình). Handler dài hoặc blocking có thể giữ loop bận và làm chậm các channel khác.

### 2.3. Pseudocode NIO để thấy bản chất

Đây là **mã giả**, không phải server Java đầy đủ (chưa có xử lý EOF, partial write, lỗi socket, close và quản lý buffer):

```java
// Selector selector = Selector.open();
// ServerSocketChannel listener = ServerSocketChannel.open();
// listener.configureBlocking(false);
// listener.register(selector, SelectionKey.OP_ACCEPT);

while (running) {
    selector.select(); // Đợi ít nhất một sự kiện hoặc được wakeup.

    Iterator<SelectionKey> it = selector.selectedKeys().iterator();
    while (it.hasNext()) {
        SelectionKey key = it.next();
        it.remove(); // Tránh xử lý lặp lại selected key cũ.

        if (!key.isValid()) continue;

        if (key.isAcceptable()) {
            // accept() socket mới, configureBlocking(false),
            // rồi register OP_READ với Selector.
        } else if (key.isReadable()) {
            // Đọc đến khi tạm hết dữ liệu/đã đủ quota.
            // Xử lý framing, không block loop.
        }

        if (key.isValid() && key.isWritable()) {
            // Ghi nốt buffer đang pending; nếu đã hết,
            // tắt OP_WRITE để tránh vòng lặp bận.
        }
    }
}
```

Điểm cần nhớ: với Java NIO, **readiness không đồng nghĩa hoàn tất I/O**. Ứng dụng phải xử lý đọc 0 byte, `read() == -1` (EOF), write chưa hết, đăng ký `OP_WRITE` hợp lý và bảo vệ dữ liệu giữa các callback. Netty đóng gói phần lớn vòng đời event loop, channel và thao tác I/O nền tảng để ứng dụng tập trung vào pipeline/handler.

## 3. Mô hình một Reactor

### 3.1. Luồng hoạt động

Một Reactor có **một vòng lặp sự kiện** nhận kết nối và xử lý sự kiện I/O cho tất cả channel đăng ký với nó:

```mermaid
flowchart TB
    C1["Client A"] --> L["Listening socket"]
    C2["Client B"] --> L
    C3["Client C"] --> L
    L --> R["Một Reactor / một EventLoop"]
    R --> A["ACCEPT: tạo Channel"]
    R --> D["READ: decode message"]
    R --> W["WRITE: gửi dữ liệu"]
    A --> R
    D --> P["Handler trong cùng EventLoop"]
    P --> W
```

Ví dụ trình tự:

1. Reactor nhận thông báo listening socket sẵn sàng `ACCEPT`.
2. Reactor gọi accept, cấu hình socket mới ở non-blocking mode, đăng ký socket với chính vòng lặp đó.
3. Khi client gửi dữ liệu, Reactor nhận sự kiện `READ`, đọc byte, chuyển qua decoder và handler.
4. Nếu có phản hồi, server xếp dữ liệu gửi, write/flush khi phù hợp.
5. Reactor quay lại vòng lặp và phục vụ các socket khác.

**Ưu điểm:** thiết kế dễ giải thích và debug; ít luồng, ít phối hợp đồng bộ; phù hợp demo, bài kiểm thử, hoặc dịch vụ nhỏ với callback I/O nhẹ.

**Hạn chế:** một loop thread là nút cổ chai khi tổng lượng công việc vượt năng lực xử lý; nếu handler chặn hoặc xử lý quá lâu, toàn bộ socket được loop này quản lý đều chịu ảnh hưởng. Một Reactor không có nghĩa server chỉ chấp nhận một client: **một thread có thể quản lý nhiều kết nối**.

### 3.2. Một Reactor vẫn có thể có worker nghiệp vụ riêng

“**Một Reactor**” mô tả số vòng lặp nhận/dispatch **I/O**, không khẳng định toàn tiến trình chỉ có một thread. Có thể tách công việc tốn CPU hoặc blocking sang một executor khác:

```text
N client ──> 1 Reactor (accept, read, write)
                     │
                     └──> bounded worker executor (logic nặng)
                                   │
                                   └──> kết quả để write về Channel
```

Đây vẫn là **một Reactor phụ trách I/O**, kết hợp các worker thread cho nghiệp vụ. Nếu mỗi tác vụ nặng đều được chuyển sang executor nhưng queue không giới hạn, hệ thống vẫn có thể quá tải và tăng tail latency. Phân biệt **Reactor thread** với **business executor thread** để chọn đúng nút cổ chai.

## 4. Mô hình nhiều Reactor

### 4.1. Một boss Reactor và nhiều worker Reactor

Mô hình phổ biến trong TCP server là **acceptor Reactor** và **worker Reactors**:

```mermaid
flowchart TB
    C["TCP client connections"] --> S["ServerSocketChannel"]
    S --> B["Boss Reactor: ACCEPT"]
    B --> R1["Worker Reactor 1"]
    B --> R2["Worker Reactor 2"]
    B --> R3["Worker Reactor 3"]
    R1 --> P1["Pipeline trên Channel A, D..."]
    R2 --> P2["Pipeline trên Channel B, E..."]
    R3 --> P3["Pipeline trên Channel C, F..."]
```

Trình tự:

1. **Boss** theo dõi listening socket, thực hiện accept và tạo child channel cho TCP connection.
2. **Worker group** chọn một worker EventLoop để đăng ký child channel.
3. Worker EventLoop được chọn xử lý **read/write readiness**, task và handler chạy trên loop đó (trừ handler được đưa sang executor riêng).
4. Khi channel bị đóng, event loop xử lý dọn dẹp liên quan; tài nguyên dùng chung như session registry có thể cần cơ chế đồng bộ.

Một connection **thường giữ cùng EventLoop trong vòng đời hoạt động**, giúp các callback của channel nối tiếp nhau và giảm nhu cầu khóa khi quản lý trạng thái riêng của channel. Tuy vậy, **nhiều channel khác nhau có thể chạy trên nhiều thread khác nhau**, nên shared map, global counter, cache... vẫn cần bảo vệ thread safety.

### 4.2. Nhiều Reactor chưa chắc có nhiều boss

Một server chỉ bind **một listening socket** thường chỉ có một `ServerChannel` đăng ký với một boss EventLoop. Tạo `bossGroup = new NioEventLoopGroup(8)` không có nghĩa cả 8 loop cùng accept từ **một** server channel. Nếu server bind nhiều listening channels hoặc dùng kiến trúc đặc biệt, có thể có các accept loop khác nhau, nhưng cần dựa trên thực tế cấu hình.

Với nhiều Reactor, thường bắt đầu bằng **boss group một thread** và **worker group nhiều thread**; số worker phụ thuộc CPU, số kết nối, lưu lượng, codec, TLS và profile thực tế. Không có quy tắc cố định “càng nhiều worker càng nhanh”: quá nhiều event loop thread có thể làm tăng tranh chấp CPU và context switching.

### 4.3. Biến thể nhiều Reactor

| Biến thể | Cách tổ chức | Lưu ý |
| --- | --- | --- |
| **Một Reactor duy nhất** | Một selector/event loop lo accept và read/write. | Đơn giản, giới hạn bởi một loop cho I/O. |
| **Một Reactor + business workers** | Một loop I/O, tác vụ nghiệp vụ nặng chạy riêng. | Có nhiều thread, nhưng vẫn chỉ một I/O Reactor. |
| **Một nhóm nhiều Reactor, dùng chung accept/read/write** | Nhiều EventLoop cùng thuộc một group, mỗi channel chỉ đăng ký với một loop. | Phân tải theo channel; không nhất thiết tách nhóm boss/worker. |
| **Boss + worker Reactors** | Nhóm boss nhận kết nối; nhóm worker quản lý I/O của accepted channels. | Cách tổ chức TCP server Netty điển hình. |
| **Nhiều pipeline stage/executor** | Xử lý codec/I/O trên event loop, xử lý nghiệp vụ trên executor riêng. | Không phải tự động thêm Reactor; cần kiểm soát queue và thứ tự. |

“**Multi Reactor**” nói về số vòng lặp I/O và cách phân công chúng, không nói rằng mỗi message được chia xử lý trên nhiều worker EventLoop cùng lúc. Trong Netty, một `Channel` cụ thể thường do một EventLoop xử lý, nên việc tăng worker count không giúp một connection đơn lẻ “trải” read/write lên nhiều core theo cách tự động.

## 5. So sánh một Reactor và nhiều Reactor

| Tiêu chí | Một Reactor | Nhiều Reactor |
| --- | --- | --- |
| Số vòng lặp I/O | Một. | Hai hoặc nhiều. |
| Mô hình thread thường gặp | Một I/O thread; có thể thêm executor nghiệp vụ. | Nhiều I/O thread, thường boss + worker. |
| Phân phối kết nối | Mọi channel vào cùng loop. | Các channel được phân cho các worker loop khác nhau. |
| Khả năng tận dụng nhiều core cho I/O/codec | Bị giới hạn bởi một loop; có thể offload nghiệp vụ. | Có thể tận dụng nhiều core thông qua nhiều channel. |
| Độ phức tạp | Dễ quan sát thứ tự callback. | Cần chú ý shared state, scheduling và phân phối tải. |
| Ảnh hưởng của handler chặn | Có thể tác động lên tất cả channel. | Tác động lên các channel chung loop; vẫn có rủi ro lan qua shared dependency. |
| Độ trễ khi tải thấp | Có thể thấp, ít chi phí điều phối. | Không nhất thiết nhanh hơn; phụ thuộc workload. |
| Khi phù hợp | Demo, dịch vụ nhỏ, ít CPU cho I/O. | Server nhiều kết nối có traffic đáng kể, nhiều core. |
| Điểm nghẽn còn tồn tại | CPU loop, queue, băng thông, DB, memory. | Cùng các giới hạn đó; thêm mất cân bằng tải/queue. |

**Không có số kết nối “ngưỡng chuyển mô hình” chung cho mọi ứng dụng.** Ví dụ 50.000 kết nối idle có thể tạo ít traffic hơn 2.000 kết nối gửi payload liên tục. Cần xem mức **read/write byte/s, message/s, callback duration, event loop lag, CPU, tail latency, memory và lỗi** để xác định cần bao nhiêu loop.

## 6. Ánh xạ mẫu Reactor sang Netty

### 6.1. Những lớp Netty quan trọng

| Khái niệm Reactor | Netty 4.1.x | Ý nghĩa |
| --- | --- | --- |
| Listening socket | `NioServerSocketChannel` | TCP server channel chấp nhận kết nối. |
| Client TCP socket | `NioSocketChannel` | Channel cho một TCP connection. |
| Reactor loop | `NioEventLoop` | Quản lý selection và task; thuộc một thread khi hoạt động. |
| Nhóm Reactor | `NioEventLoopGroup` | Tạo, chọn và điều phối các EventLoop. |
| Gắn channel với Reactor | `EventLoopGroup.register(...)` (qua bootstrap) | Channel được đăng ký với một EventLoop. |
| Callback / protocol processing | `ChannelPipeline` và `ChannelHandler` | Xử lý inbound/outbound events theo pipeline. |
| Khởi tạo TCP server | `ServerBootstrap` | Cấu hình listener và pipeline cho accepted channel. |
| Khởi tạo TCP client | `Bootstrap` | Kết nối client và cấu hình channel pipeline. |

Về nguyên tắc, server sử dụng:

```java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Pipeline riêng cho từng kết nối đã được chấp nhận.
        }
    });
```

`ServerBootstrap.group(bossGroup, workerGroup)` thiết lập nhóm cho **parent server channel** và **child accepted channels**. `handler(...)` gắn với server channel; `childHandler(...)` gắn với **các TCP channel của client**. Cần phân biệt rõ khi thêm codec hoặc logic phản hồi: thường chúng thuộc `childHandler(...)`.

### 6.2. Một ví dụ Java có thể đổi giữa single và multi Reactor

Đoạn chương trình dưới đây dùng Netty 4.1.x, triển khai TCP echo theo **frame kết thúc bằng ký tự newline**. Chạy với tham số `single` để dùng một `NioEventLoopGroup(1)` cho cả boss và worker; chạy với `multi` để dùng một boss EventLoop và bốn worker EventLoop.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ReactorEchoServer {

    public static void main(String[] args) throws InterruptedException {
        boolean multi = args.length > 0
                && "multi".equalsIgnoreCase(args[0]);

        // 1 boss EventLoop nhận kết nối.
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);

        // Single: cả accept và I/O cùng một loop.
        // Multi : 1 accept loop + 4 I/O worker loops.
        NioEventLoopGroup workerGroup = multi
                ? new NioEventLoopGroup(4)
                : bossGroup;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String request) {
                                    // Chỉ minh họa: callback rất ngắn.
                                    // Không gọi sleep(), JDBC, sync() ở đây.
                                    String threadName =
                                        Thread.currentThread().getName();
                                    ctx.writeAndFlush(
                                        "from=" + threadName
                                        + " echo=" + request + "\n"
                                    );
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bindFuture = bootstrap.bind(8080).sync();
            System.out.println("Mode: " + (multi ? "multi" : "single"));
            System.out.println("Listening at TCP port 8080");
            bindFuture.channel().closeFuture().sync();
        } finally {
            if (workerGroup != bossGroup) {
                workerGroup.shutdownGracefully().sync();
            }
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

**Ghi chú triển khai:**

1. Chương trình cần dependency Netty 4.1.x phù hợp. Mã dùng các import đầy đủ và khai báo class riêng; lưu thành `ReactorEchoServer.java` trong project đã có cấu hình Netty.
2. Trong cấu hình `single`, chỉ có **một I/O EventLoop**. Listening channel và mọi accepted channel cùng được đăng ký trên group đó, nên accept và read/write tranh nhau cùng một loop thread.
3. Trong cấu hình `multi`, server dùng một boss EventLoop để accept, bốn worker EventLoop xử lý các TCP child channel. Mỗi child channel được gắn với một worker loop, không phải một worker thread mới.
4. Codec `LineBasedFrameDecoder` xử lý TCP stream có thể chia/gộp dữ liệu. Payload tối đa **8.192 byte cho một line-based frame** theo chính sách decoder; `StringDecoder` chuyển frame sang `String`; `StringEncoder` mã hóa response.
5. `SimpleChannelInboundHandler<String>` xử lý message đã decode. Ở đây dữ liệu là `String` nên không phải tự giải phóng `ByteBuf`; nếu giữ reference-counted message qua callback, phải nắm rõ quyền sở hữu.
6. `bind(...).sync()` và `closeFuture().sync()` chạy trong **main thread**, không chạy bên trong event loop. Code production nên thêm idle timeout, connection limits, xác thực, TLS và kiểm soát lỗi.
7. Chương trình chỉ chạy một phiên trên cổng 8080 mỗi lần; muốn so sánh, dừng server rồi chạy lại với chế độ khác (hoặc cấu hình cổng riêng).

Ví dụ lệnh chạy sau khi đã build classpath chứa Netty và class demo:

```text
java ReactorEchoServer single
java ReactorEchoServer multi
```

Mở terminal khác và dùng TCP client gửi các dòng kết thúc bằng `\n`. Có thể dùng `nc 127.0.0.1 8080` trên môi trường có netcat. Nhiều client có thể thấy tên worker thread khác nhau khi chạy chế độ `multi`; cùng một connection thường tiếp tục được xử lý trên cùng worker loop. Tên thread là chi tiết giúp quan sát demo, **không phải API để định tuyến hoặc bảo đảm tính đúng đắn**.

### 6.3. Vì sao một worker loop không đồng nghĩa một socket?

Trong Netty, các channel đăng ký vào worker group được phân phối qua các EventLoop; mỗi EventLoop có thể quản lý nhiều channel. Ví dụ worker group có bốn loop và server đang mở 10.000 kết nối: việc phân công có thể làm mỗi loop quản lý khoảng vài nghìn connection, nhưng **không bảo đảm số byte, message hoặc CPU được phân đều**. Một số connection có thể gửi dữ liệu liên tục trong khi nhiều connection khác nhàn rỗi.

Số boss thread, số worker thread và số client connection vì vậy là **ba thông số khác nhau**. Cần profile các loop để phát hiện worker bị “nóng” do kênh có traffic lớn hoặc handler làm nhiều việc.

## 7. Mô hình Reactor với client, UDP và giao thức khác

### 7.1. TCP client

TCP client Netty thường dùng `Bootstrap`, không dùng `ServerBootstrap`:

```java
NioEventLoopGroup clientGroup = new NioEventLoopGroup(1);

Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Decoder, encoder và handler của giao thức client.
        }
    });

// connect() trả về ChannelFuture.
// Không gọi sync() bên trong callback EventLoop.
```

Một client có thể giữ một hoặc nhiều connection. Với ứng dụng client mở nhiều connection, có thể cấp nhiều worker EventLoop để phân chia các channel; không có “boss” riêng vì không làm thao tác server-side accept. Không cần dùng group nhiều thread chỉ vì có nhiều request trên **một** connection.

### 7.2. UDP khác TCP ở bước accept

Với UDP, Netty có `NioDatagramChannel` và xử lý `DatagramPacket` qua `Bootstrap.bind()`. Không có bước TCP accept tạo child channel cho mỗi peer. Một UDP channel có thể nhận datagram từ nhiều địa chỉ. Vì vậy mô hình boss/worker của TCP server **không chuyển nguyên xi** sang UDP.

Nếu một UDP socket cần xử lý hàng trăm nghìn datagram/giây, lựa chọn chiến lược mở rộng phụ thuộc socket, OS, hệ thống queue, workload và cách xử lý packet; không thể kết luận tăng `NioEventLoopGroup` lên N thread sẽ tự khiến **một channel** được nhiều loop cùng đọc song song.

### 7.3. HTTP, WebSocket, HTTP/2 và TLS

HTTP/1.1, WebSocket và HTTP/2 trên Netty đều tận dụng event loop để đọc/ghi byte, nhưng pipeline codec và trạng thái protocol khác nhau. Trong HTTP/2, một TCP connection có thể chứa nhiều logical stream; các stream **không mặc định biến một socket thành nhiều physical Reactor**. WebSocket giữ kết nối lâu dài và có thể có rất nhiều client idle.

`SslHandler` thêm mã hóa/giải mã TLS lên pipeline và tiêu tốn CPU/bộ nhớ; một event loop còn xử lý công việc liên quan đến TLS theo cơ chế của transport/provider. Đừng cho rằng tăng worker chỉ vì có TLS luôn tốt hơn. Client phải kiểm tra chứng chỉ và hostname đúng cách; dùng TLS ở server còn cần giới hạn handshake và tài nguyên.

## 8. Rủi ro khi dùng nhiều Reactor: thread safety và thứ tự

### 8.1. Trạng thái riêng của Channel và trạng thái dùng chung

Trong Netty, phần lớn callback handler của một channel chạy theo luồng thực thi của EventLoop được gán (trừ khi được đăng ký với executor khác). Có thể giữ state riêng theo connection trong handler **không chia sẻ giữa các channel**, hoặc dùng `AttributeKey` để gắn dữ liệu vào channel khi phù hợp.

Ngược lại, dữ liệu dùng chung cho mọi connection như registry người dùng, bộ đếm, cache hoặc map session có thể được truy cập từ **nhiều EventLoop thread**. Nếu tự dùng `HashMap` mà không đồng bộ cho shared mutable state, có thể gặp race condition. Cân nhắc `ConcurrentHashMap`, immutable state, atomic counters hoặc phân vùng sở hữu state; chọn theo semantics thực tế.

**Cảnh báo về `@Sharable`:** một handler đánh dấu `@ChannelHandler.Sharable` có thể được thêm vào nhiều pipeline, nhưng bạn phải bảo đảm logic và mutable fields bên trong an toàn khi chạy đồng thời. Không gắn `@Sharable` chỉ để tiết kiệm object nếu handler giữ buffer/session state riêng.

### 8.2. Ordering khi offload

Ngay cả khi một channel thuộc một event loop, xử lý nghiệp vụ đưa sang pool có thể hoàn tất **khác thứ tự nhận**:

```text
Channel nhận:  REQUEST A → REQUEST B
Pool xử lý:    A (120 ms) | B (10 ms)
Hoàn thành:              B → A
```

Nếu protocol yêu cầu trả response đúng thứ tự, thiết kế phải bảo đảm ordering (ví dụ serialize công việc theo channel, sequence ID hoặc reorder kết quả). Không suy luận thứ tự hoàn tất từ thứ tự Netty nhận request sau khi đã đưa công việc ra executor xử lý song song.

### 8.3. ByteBuf và reference counting xuyên thread

Dữ liệu inbound Netty có thể là `ByteBuf` dùng reference counting. `SimpleChannelInboundHandler<ByteBuf>` mặc định **tự release message inbound** sau khi `channelRead0()` kết thúc. Nếu đưa buffer vào task khác để xử lý sau, cần **retain/copy trước khi thoát callback**, và release đúng một lần khi consumer hoàn tất.

Ví dụ mang tính nguyên tắc:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf incoming) {
    // Tách dữ liệu độc lập cho task ngoài EventLoop.
    ByteBuf copy = incoming.copy();
    try {
        workerExecutor.execute(() -> {
            try {
                // Xử lý copy; phản hồi bất đồng bộ nếu còn cần.
                // Không block EventLoop ở bước này.
            } finally {
                copy.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        copy.release(); // Task chưa được executor nhận.
        ctx.close();    // Ví dụ chính sách overload.
    }
}
```

Snippet giả định class handler mở rộng `SimpleChannelInboundHandler<ByteBuf>` và có `workerExecutor` (`Executor`) giới hạn queue; cần import `ByteBuf`, `ChannelHandlerContext`, `RejectedExecutionException`. Việc `copy()` phát sinh cấp phát/copy byte nên không phù hợp mọi workload. Có thể dùng `retain()`/`retainedDuplicate()` khi ownership rõ ràng, nhưng phải bảo đảm không có writer đồng thời sửa cùng vùng nhớ. Lưu reference mà không quản lý lifetime dễ gây leak hoặc lỗi sau giải phóng.

## 9. Những giới hạn hiệu năng và backpressure

### 9.1. Đo điều gì thay vì đếm thread?

| Metric | Khi có vấn đề | Hướng điều tra |
| --- | --- | --- |
| `p50/p95/p99` request latency | p99 tăng khi tải lên, có thể do queue hoặc loop lag. | Đo từng đoạn từ decode, business đến encode/write. |
| EventLoop task delay/lag | Handler hoặc task chiếm loop quá lâu. | Profile handler, kiểm tra blocking call. |
| Message/s, byte/s theo connection/loop | Một số channel rất “nóng”. | Theo dõi hot connection, frame size, phân phối tải. |
| CPU per core, GC pauses | CPU hoặc memory là nút cổ chai. | Profile codec/TLS, giảm copy, quản lý buffer. |
| Số connection và request in-flight | Kết nối idle nhiều hoặc queue request tăng. | Giới hạn concurrent work, timeout, admission control. |
| Pending outbound bytes, `isWritable()` | Producer nhanh hơn peer hoặc mạng. | Áp dụng backpressure, bounded queue. |
| Lỗi, timeout, disconnect | Quá tải hoặc protocol không ổn định. | Đối chiếu success RPS và latency. |

**Little’s Law** giúp liên hệ request in-flight trung bình với thông lượng và thời gian trong hệ thống khi hệ thống ở trạng thái ổn định:

\[
L = \lambda \cdot W
\]

Ví dụ server hoàn thành 4.000 request/s với thời gian lưu trong hệ thống **trung bình** 0,1 s thì có khoảng 400 request in-flight trung bình. `L` ở đây là **request**, không phải số TCP channel. Tăng worker Reactor có thể giảm queue ở I/O nếu đó là nút cổ chai, nhưng nếu DB vẫn xử lý tối đa 2.000 request/s thì không giúp đạt 4.000 request/s ổn định.

### 9.2. Không được block EventLoop

Các thao tác dễ gây vấn đề:

- `Thread.sleep()`, `Future.get()`, `ChannelFuture.sync()` bên trong handler.
- JDBC hoặc HTTP client đồng bộ, lời gọi mạng synchronous, I/O file lớn.
- Loop xử lý CPU dài, nén/giải nén nặng, mã hóa nhiều dữ liệu trên một callback.
- Logging synchronous quá nhiều hoặc khóa tranh chấp kéo dài.

Cách giảm tác động là dùng API bất đồng bộ hoặc tách công việc blocking vào executor **có giới hạn số task đang chờ**. Netty có thể thêm handler vào `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

// Trong ChannelInitializer:
// Framing/codec nhẹ vẫn ở I/O EventLoop.
ch.pipeline().addLast(new LengthFieldBasedFrameDecoder(
    1_048_576, 0, 4, 0, 4
));
ch.pipeline().addLast(businessGroup, new BusinessHandler());
```

Ví dụ cần import `DefaultEventExecutorGroup` và `LengthFieldBasedFrameDecoder`; `BusinessHandler` là handler ứng dụng phải tự triển khai. Quản lý vòng đời `businessGroup.shutdownGracefully()` khi tắt server. Bản thân việc thêm executor **không** tự giới hạn hàng đợi nghiệp vụ hoặc bảo đảm mọi callback chạy song song; phải có admission control, timeout và backpressure phù hợp.

### 9.3. Backpressure đi qua inbound và outbound

Netty cung cấp tín hiệu `Channel.isWritable()` và `channelWritabilityChanged()` dựa trên watermark của outbound buffer. Khi peer đọc chậm, lệnh `writeAndFlush()` liên tục có thể làm pending bytes tăng. Ứng dụng nên giảm sản xuất dữ liệu, giới hạn pending request, cân nhắc tạm ngừng `AUTO_READ` và bảo đảm sẽ bật lại đúng lúc.

`WriteBufferWaterMark` là **ngưỡng tín hiệu**, không phải hard limit cho toàn bộ heap/direct memory. Phải giới hạn thêm queue trong ứng dụng và không được dùng `isWritable() == true` như giấy phép ghi vô hạn.

Từ góc nhìn single/multi Reactor, nếu một worker bị dồn backlog thì **các channel cùng worker** dễ chịu tail latency tăng. Tăng số worker đôi khi phân tán áp lực, nhưng cần sửa hành vi phát dữ liệu và giới hạn queue tại nguồn để hệ thống ổn định. Với UDP không có TCP flow control đáng tin cậy, cần chính sách rate limit/drop/retry ở mức protocol.

## 10. Làm thí nghiệm để chọn single hay multi Reactor

Một thí nghiệm có thể dùng server ở mục 6.2, kết hợp client phát tải và thu thập metric:

1. **Chuẩn bị môi trường:** cố định máy, CPU quota, JVM/Netty version, cấu hình OS, kích thước payload và giới hạn kết nối.
2. **Baseline một Reactor:** chạy `single` với 1.000 kết nối giữ mở, trong đó một phần client gửi message. Đo success message/s, p50/p95/p99, error rate, CPU và event loop lag.
3. **Thay đổi số kết nối:** tăng từ 1.000 lên 5.000 rồi 20.000 với cùng message arrival rate. Điều này chủ yếu kiểm tra chi phí giữ kết nối, không đồng nghĩa tăng tải CPU theo cùng tỷ lệ.
4. **Thay đổi tốc độ message:** giữ số connection, tăng message/s đến khi p99/timeout/queue tăng mạnh; ghi lại điểm bão hòa.
5. **Chạy nhiều Reactor:** dùng cấu hình `multi` bốn worker, lặp lại workload tương đương, so kết quả; có thể thử thêm cấu hình worker 2/8 dựa trên máy.
6. **Thử blocking handler:** tạo tác vụ đồng bộ có độ trễ có kiểm soát trong môi trường thử nghiệm, quan sát tác động đến các connection chung loop; sau đó thử offload với queue có giới hạn. Không đưa tác vụ cố ý block vào môi trường production.
7. **Thêm TLS và payload lớn:** so riêng thời gian handshake, codec, CPU, throughput và direct memory để hiểu chi phí thật.

Bảng dưới đây chỉ là **kỳ vọng mang tính giả thuyết** để định hướng quan sát, không phải số benchmark Netty:

| Workload | Một Reactor có thể cho thấy | Nhiều Reactor có thể cho thấy |
| --- | --- | --- |
| Ít connection, I/O và xử lý nhẹ | Hiệu năng tốt, dễ cấu hình. | Lợi ích nhỏ, có thêm thread quản lý. |
| Nhiều connection idle | Vẫn có thể vận hành tốt nếu giới hạn tài nguyên cho phép. | Không đương nhiên lợi hơn. |
| Nhiều connection hoạt động, codec/TLS dùng CPU | Một loop sớm chạm trần CPU. | Có cơ hội chia I/O/codec qua nhiều core. |
| Nghiệp vụ blocking trong handler | Tất cả channel chờ khi loop bị chặn. | Chỉ giảm phạm vi ảnh hưởng; vẫn phải loại bỏ blocking. |
| Database downstream bão hòa | Tăng queue và tail latency. | Tăng số loop không giải quyết giới hạn database. |
| Outbound queue phình to | Có thể hết bộ nhớ. | Vẫn có thể hết bộ nhớ nếu thiếu backpressure. |

**Cẩn thận với benchmark closed-loop:** nếu client luôn đợi response mới gửi request tiếp, khi server chậm thì tốc độ yêu cầu tự giảm. Điều này có thể che mất tail latency trong lúc bão hòa (coordinated omission). Cần công bố arrival rate, số request lỗi/timeout và cách lấy mẫu latency. Phân tích trong khoảng đo ổn định, sau warm-up và nhiều lượt chạy.

## 11. Lỗi thiết kế thường gặp

### Lỗi 1: Dùng một Reactor rồi xử lý toàn bộ nghiệp vụ ngay trong loop

**Hậu quả:** một handler chậm làm mọi socket khác cùng loop chậm. **Cách sửa:** đo thời gian callback; tách blocking work và đặt giới hạn số task chờ.

### Lỗi 2: Tăng boss thread để mong accept nhanh hơn trên một listener

**Hậu quả:** một listening channel chỉ gắn với một EventLoop tại một thời điểm; các boss loop bổ sung không nhất thiết làm tăng accept throughput. **Cách sửa:** profile accept, worker, backlog và hệ điều hành trước khi đổi cấu hình.

### Lỗi 3: Tăng worker thread vô hạn

**Hậu quả:** context switch, CPU contention, bộ nhớ và queue có thể tăng; latency không chắc giảm. **Cách sửa:** đo với vài cấu hình thực tế, gắn SLO và profile bottleneck.

### Lỗi 4: Chia sẻ handler có mutable state giữa mọi channel

**Hậu quả:** race condition, dữ liệu session lẫn nhau. **Cách sửa:** per-channel state, immutable data, đồng bộ thích hợp và `@Sharable` chỉ khi an toàn.

### Lỗi 5: Hiểu “bất đồng bộ” là “viết không bao giờ đầy”

**Hậu quả:** pending writes và hàng đợi tăng không giới hạn; OutOfMemory hoặc timeout. **Cách sửa:** backpressure, watermarks, bounded queues, giới hạn inflight, dừng đọc/giảm tốc khi cần.

### Lỗi 6: Giữ ByteBuf sau khi handler auto-release

**Hậu quả:** truy cập buffer đã giải phóng hoặc leak do retain/release không cân. **Cách sửa:** xác định ownership, copy/retain an toàn và release đúng vòng đời.

### Lỗi 7: Gọi `sync()` trong event loop để chờ kết quả ghi

**Hậu quả:** chặn hoặc gây deadlock/exception. **Cách sửa:** dùng `ChannelFutureListener`; chỉ dùng blocking wait từ luồng khởi động hoặc thread độc lập khi thực sự cần.

## 12. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` kiểm tra handler/codec **không cần socket**, rất phù hợp để xác thực framing, thứ tự xử lý và quản lý `ByteBuf` trước khi benchmark. Ví dụ hai đoạn TCP inbound tạo thành một frame:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Đặt trong một phương thức @Test của JUnit 5.
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128)
);

channel.writeInbound(
    Unpooled.copiedBuffer("one ", StandardCharsets.UTF_8)
);
assertNull(channel.readInbound()); // Chưa có '\n'.

channel.writeInbound(
    Unpooled.copiedBuffer("message\n", StandardCharsets.UTF_8)
);

ByteBuf frame = channel.readInbound();
try {
    assertEquals(
        "one message", frame.toString(StandardCharsets.UTF_8)
    );
} finally {
    frame.release();              // Caller nhận quyền sở hữu.
    channel.finishAndReleaseAll();
}
```

Kiểm thử nên mở rộng sang frame quá dài, decoder exception, partial write ở logic ứng dụng, handler nhận lỗi, luồng nhiệm vụ ngoài EventLoop và đóng channel. **EmbeddedChannel không dùng để đo khả năng multi-core, tốc độ mạng, TCP retransmission hay TLS handshake thực tế**, vì nó không chạy qua socket và selector thật; chọn số Reactor phải có benchmark client/server thực.

## 13. Câu hỏi ôn tập và bài thực hành

1. **Một Reactor có thể phục vụ 10.000 kết nối TCP không?** Có thể, nếu tài nguyên và lượng công việc mỗi callback cho phép; không bắt buộc mỗi kết nối một thread.
2. **Một Reactor có thể có thêm business worker thread không?** Có. Số Reactor tính theo vòng lặp điều phối I/O, không phải tổng số thread của tiến trình.
3. **Boss và worker group khác nhau như thế nào?** Boss nhận kết nối TCP, worker xử lý I/O của các accepted channel sau khi được đăng ký.
4. **Một accepted Channel có đồng thời được nhiều worker EventLoop xử lý hay không?** Trong mô hình Netty thông thường, nó gắn với một EventLoop, giúp callback I/O theo kênh được tuần tự.
5. **Thêm boss từ 1 lên 8 có luôn làm accept nhanh 8 lần không?** Không. Với một listening channel, chỉ một loop trực tiếp quản lý channel đó.
6. **Vì sao nhiều Reactor vẫn có thể nghẽn?** Vì vẫn có giới hạn CPU, network, TLS, hàng đợi, DB và lỗi thiết kế handler blocking.
7. **Khi thêm executor cho business logic, điều gì có thể mất?** Thứ tự hoàn thành mặc định nếu cho phép xử lý song song; phải quản lý ordering và ownership buffer.
8. **ByteBuf cần xử lý thế nào khi task chạy ngoài EventLoop?** Copy hoặc retain trước khi callback kết thúc, release khi task xong và kiểm soát race.
9. **Số channel và số request in-flight khác nhau thế nào?** Một channel có thể idle hoặc có nhiều request theo giao thức; không suy ra nhau trực tiếp.
10. **Vì sao không dùng `EmbeddedChannel` để kết luận 4 Reactor nhanh hơn 1 Reactor?** Vì đó là công cụ test pipeline logic, không phải network benchmark thực.

**Bài thực hành:** xây dựng cùng một giao thức TCP echo có length-prefixed frame và giới hạn 64 KiB; triển khai ba chế độ: (a) một Reactor, (b) một Reactor + executor nghiệp vụ bounded, (c) boss + nhiều worker Reactors. Dùng client duy trì 2.000 kết nối, tăng tải message/s trong từng cấu hình và ghi p50/p95/p99, RPS thành công, CPU theo core, lag của EventLoop, memory và queue depth. Sau đó thêm một tác vụ nghiệp vụ tốn 20 ms, quan sát tail latency của các connection dùng chung loop; cuối cùng bổ sung backpressure và mô tả điều kiện hệ thống bắt đầu từ chối request.

**Kết luận học thuật:** một Reactor và nhiều Reactor đều theo nguyên tắc xử lý I/O dựa trên sự kiện, khác nhau ở **số vòng lặp, cách nhận/phân công kết nối và khả năng song song xử lý I/O trên nhiều core**. Trong Netty, lựa chọn nằm ở cấu hình `EventLoopGroup`/`ServerBootstrap`, thiết kế pipeline và executor, rồi được xác nhận bằng số đo **latency, throughput, concurrency, lỗi và bộ nhớ**.
