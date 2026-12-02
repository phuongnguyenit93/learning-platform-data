# EventLoopGroup và phân phối nhiều Channel

> **Chương: Kiến trúc Netty**  
> **Phạm vi:** Cách `EventLoopGroup` tổ chức các `EventLoop`, gán các `Channel` TCP/UDP vào vòng lặp sự kiện và phối hợp boss/worker trong Netty. Đây là nền tảng để xây client/server mạng bất đồng bộ, tổ chức `ChannelPipeline`, codec, TLS, quản lý `ByteBuf`, backpressure và tránh chặn event loop trong module `RUNTIME_NETWORK_ENGINE_NETTY`.

## 1. Bài toán: nhiều kết nối, số luồng có giới hạn

Một server có thể phải giữ hàng nghìn kết nối TCP đồng thời. Nhiều kết nối ở trạng thái nhàn rỗi, thỉnh thoảng nhận vài byte; một số kết nối liên tục gửi hoặc nhận dữ liệu lớn. Nếu tạo một luồng Java riêng cho mỗi kết nối, hệ thống phải cân nhắc chi phí bộ nhớ, số luồng hoạt động và điều phối của hệ điều hành.

Netty giải quyết phần tổ chức I/O bằng **mô hình hướng sự kiện**. Các sự kiện như có kết nối mới, có byte đến, có thể ghi ra socket, đóng kết nối và hoàn thành thao tác bất đồng bộ được xử lý trên các vòng lặp sự kiện.

Điểm cốt lõi:

- **Một `EventLoopGroup` chứa nhiều `EventLoop`** (trong cách triển khai phổ biến như `NioEventLoopGroup`).
- **Một `EventLoop` có thể quản lý nhiều `Channel`.**
- **Một `Channel` sau khi được đăng ký thường gắn với một `EventLoop` trong suốt vòng đời đăng ký đó.**
- Các handler I/O mặc định của một channel thường thực thi trên event loop gắn với channel; không có một luồng mới cho mỗi kết nối.
- Không có bảo đảm rằng mọi channel có cùng mức tải. Phân phối channel là bước **gán sở hữu I/O**, không tự động cân bằng lại lượng CPU của từng kết nối.

Vì vậy, nên hình dung Netty là **một số luồng I/O phục vụ nhiều kết nối**, thay vì mô hình "mỗi Channel có một Thread".

~~~mermaid
flowchart TB
    S["TCP ServerSocketChannel"] --> B["Boss EventLoop"]
    B -->|"accept kết nối mới"| W["Worker EventLoopGroup"]
    W --> E1["EventLoop 1"]
    W --> E2["EventLoop 2"]
    W --> E3["EventLoop 3"]
    E1 --> C1["Channel A"]
    E1 --> C2["Channel D"]
    E2 --> C3["Channel B"]
    E2 --> C4["Channel E"]
    E3 --> C5["Channel C"]
    E3 --> C6["Channel F"]
~~~

Trong sơ đồ, sáu channel do ba event loop xử lý. Các handler của Channel A và Channel D có thể lần lượt chạy trên cùng luồng của EventLoop 1. Một handler của A xử lý quá lâu có thể khiến D phải đợi.

## 2. Phân biệt Channel, EventLoop và EventLoopGroup

| Thành phần | Trách nhiệm | Ví dụ sử dụng |
|---|---|---|
| `Channel` | Trừu tượng hóa một endpoint/đường I/O, lưu trạng thái mở/đóng và cung cấp thao tác bất đồng bộ | `NioSocketChannel`, `NioServerSocketChannel`, `NioDatagramChannel` |
| `EventLoop` | Theo dõi sự kiện I/O và thực thi các tác vụ/callback của một tập channel | `channel.eventLoop().execute(...)`, `schedule(...)` |
| `EventLoopGroup` | Quản lý tập event loop, cung cấp event loop phù hợp khi channel được đăng ký và quản lý vòng đời nhóm | `new NioEventLoopGroup(4)` |
| `ChannelPipeline` | Chuỗi các `ChannelHandler` xử lý inbound/outbound cho một channel | Framing decoder → codec → nghiệp vụ |
| `ChannelFuture` / `ChannelPromise` | Theo dõi kết quả thao tác bất đồng bộ, thông báo thành công/thất bại | `bind()`, `connect()`, `writeAndFlush()`, `close()` |

### 2.1. Channel không đồng nghĩa với connection trong mọi transport

Với TCP, mỗi socket đã accept thường được biểu diễn bằng một `SocketChannel` riêng; server lắng nghe có một `ServerSocketChannel` riêng. Với UDP, một `DatagramChannel` có thể gửi/nhận datagram từ **nhiều địa chỉ đối tác** mà không tạo channel mới cho mỗi thiết bị.

Vì thế, câu "một Channel được gắn với một EventLoop" không được hiểu thành "mỗi UDP client có một EventLoop". Channel là đơn vị đăng ký I/O và xử lý pipeline, không nhất thiết là đơn vị người dùng hay một request.

### 2.2. EventLoop vừa xử lý I/O vừa chạy task

Một `EventLoop` thường có một luồng chuyên trách. Với Netty NIO, vòng lặp đó điều phối những công việc như:

1. Chọn những channel có I/O sẵn sàng;
2. Chuyển sự kiện qua pipeline/handler tương ứng;
3. Chạy những task đã xếp hàng hoặc task đến hạn;
4. Quay lại chu trình khi vẫn còn việc hoặc chờ sự kiện tiếp theo.

Việc triển khai nội bộ khác nhau tùy transport/phiên bản và không phải API để ứng dụng tự giả định thứ tự chi tiết. Điều ứng dụng phải nhớ là **thời gian CPU của event loop được chia sẻ giữa các channel cùng loop**.

Ngoài I/O callback, có thể gửi tác vụ đến loop:

~~~java
EventLoop ioLoop = channel.eventLoop();

ioLoop.execute(() -> {
    // Thao tác ngắn trên luồng EventLoop của channel.
    if (channel.isActive()) {
        channel.writeAndFlush(responseBuffer);
    }
});
~~~

Đoạn trên giả định `channel`, `responseBuffer` đã tồn tại và quyền sở hữu buffer được quản lý đúng. Task được **lên lịch**, không chạy ngay trên thread đang gọi khi được submit từ thread khác. Không giữ một `ByteBuf` mà handler trước đó đã giải phóng; muốn dùng sau callback phải có `retain()`/`release()` hoặc sao chép phù hợp.

### 2.3. EventLoopGroup không phải danh sách kết nối

Ví dụ:

~~~java
EventLoopGroup workers = new NioEventLoopGroup(4);
~~~

Trong cấu hình minh họa này, nhóm có bốn luồng/event loop phục vụ I/O. Nó **không** có nghĩa chỉ nhận được bốn kết nối. Mỗi loop có thể phục vụ nhiều channel. Ngược lại, việc tạo nhiều loop hơn số core không bảo đảm sẽ nhanh hơn.

Số luồng mặc định của constructor không truyền tham số phụ thuộc phiên bản, cấu hình và tài nguyên runtime; khi phân tích hiệu năng hãy ghi lại **số luồng thực tế**, không suy từ tên lớp hoặc một con số thuộc bài viết cũ.

## 3. Boss group và worker group hoạt động thế nào?

Trong mô hình TCP server thông thường, Netty tổ chức hai vai trò:

- **Boss/parent group:** theo dõi `ServerChannel`, nhận kết nối đến.
- **Worker/child group:** đăng ký các `SocketChannel` đã được accept và xử lý dữ liệu trên từng kết nối.

Cách đặt tên "boss" và "worker" là quy ước giải thích kiến trúc, không phải hai loại thread Java đặc biệt.

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant B as Boss EventLoop
    participant W as Worker EventLoopGroup
    participant E as EventLoop đã chọn
    participant P as ChannelPipeline

    C->>B: Thiết lập kết nối TCP
    B->>B: Accept SocketChannel
    B->>W: Đăng ký child Channel
    W->>E: Chọn EventLoop và register
    E->>P: channelRegistered / channelActive
    C->>E: Gửi bytes
    E->>P: channelRead...
    P->>E: writeAndFlush(reply)
    E-->>C: Gửi bytes phản hồi
    C-->>E: Đóng hoặc gặp lỗi
    E->>P: channelInactive / cleanup
~~~

Diễn tiến cần hiểu:

1. Server dùng `ServerBootstrap` để cấu hình parent và child group.
2. Parent channel bind vào địa chỉ/cổng rồi đăng ký với một boss event loop.
3. Khi kernel có kết nối cần accept, boss xử lý và chuyển child channel tới worker group.
4. Worker group lựa chọn một event loop để đăng ký child channel.
5. Các sự kiện đọc/ghi và pipeline của child channel sau đó chủ yếu xử lý trong worker event loop đó.
6. Khi kết nối đóng, channel bị deregister/close và các tài nguyên gắn với kết nối phải được dọn sạch.

### 3.1. Vì sao thường dùng một boss thread cho một cổng?

Accept kết nối thường là công việc ngắn; một boss event loop có thể đáp ứng đủ cho nhiều hệ thống. Tuy nhiên, điều này không tự động đúng ở mọi quy mô: có nhiều server channel, nhiều cổng, tỷ lệ kết nối đến rất lớn hoặc handshake tốn tài nguyên thì phải đo và điều chỉnh.

Cấu hình `new NioEventLoopGroup(1)` cho boss là **điểm khởi đầu hay gặp**, không phải quy tắc hiệu năng bắt buộc. Khả năng phục vụ phụ thuộc vào workload, socket backlog, mức tải worker, TLS và các giới hạn hệ điều hành.

### 3.2. Có thể dùng một group cho cả accept và I/O không?

Netty có các dạng API cho phép dùng chung một group trong một số mô hình bootstrap. Nhưng khi muốn phân tách tải accept và xử lý client, cách minh họa rõ ràng nhất là:

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup(4);

ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.group(bossGroup, workerGroup);
~~~

Cả hai group phải được shutdown đúng vòng đời; chúng không tự đóng chỉ vì server channel đã đóng.

## 4. Netty phân phối nhiều Channel lên các EventLoop ra sao?

### 4.1. Phân phối khi đăng ký, không tạo thread mới khi đọc

Với nhiều nhóm triển khai event loop của Netty, việc chọn một loop từ group thường sử dụng chiến lược tuần tự/vòng (round-robin) hoặc một `EventExecutorChooser` tương ứng. Nhưng đây là **chi tiết triển khai**, không phải cam kết mọi group/transport hay mọi phiên bản luôn sử dụng cùng một thuật toán.

Ví dụ minh họa với bốn worker event loop:

| Child Channel được đăng ký | Loop được chọn (minh họa) | Hậu quả |
|---|---|---|
| C1 | E1 | C1 xử lý I/O trên E1 |
| C2 | E2 | C2 xử lý I/O trên E2 |
| C3 | E3 | C3 xử lý I/O trên E3 |
| C4 | E4 | C4 xử lý I/O trên E4 |
| C5 | E1 | C5 dùng chung E1 với C1 |
| C6 | E2 | C6 dùng chung E2 với C2 |

**Lưu ý:** bảng chỉ mô tả một cách phân phối đều có thể xảy ra; không nên viết business logic dựa trên số thứ tự hoặc dự đoán channel tiếp theo vào loop nào.

### 4.2. Gán ổn định theo channel

Trong sử dụng thông thường, khi `Channel` đã được đăng ký vào event loop, các I/O callback của nó được xử lý trên event loop đó cho đến khi channel đóng/deregister. Điều này mang lại lợi ích:

- Logic trạng thái của cùng một kết nối có thể được **tuần tự hóa** trên event loop.
- Ít phải dùng khóa để bảo vệ dữ liệu **chỉ được truy cập trên loop đó**.
- Dễ duy trì thứ tự xử lý nhiều event của cùng channel.

Tuy nhiên, **nhiều channel cùng loop không dùng chung state một cách an toàn mặc định**. Một handler đánh dấu `@Sharable` được gắn trên nhiều channel có thể được gọi từ nhiều loop khác nhau và phải bảo vệ trạng thái dùng chung. Ngoài ra, handler được thêm cùng `EventExecutorGroup` riêng có thể chạy trên executor khác với I/O loop.

### 4.3. Không tự cân bằng khi một Channel quá tải

Giả sử E1 có 100 kết nối nhàn rỗi cộng một kết nối gửi dữ liệu rất lớn; E2 có 101 kết nối gần như không hoạt động. Hai loop có số channel tương đương nhưng tải CPU rất khác.

Netty không mặc nhiên chuyển một TCP channel đang hoạt động qua event loop ít bận hơn để đạt cân bằng CPU. Số lượng channel chỉ là **một tín hiệu**, không phản ánh đầy đủ:

- Số byte/giây và số frame/giây;
- Thời gian xử lý handler, codec, TLS;
- Số callback/tác vụ chờ;
- Số lần ghi bị nghẽn và lượng byte đang chờ gửi.

Khi một kết nối tạo tải nặng, giải pháp thường là tối ưu codec/handler, đưa việc nặng sang executor phù hợp, áp dụng giới hạn tốc độ hoặc phân chia workload ở mức ứng dụng. Tăng số worker thread có thể hữu ích nhưng phải đo; nó không sửa được một handler chặn hoặc một kênh đơn độc chiếm CPU.

## 5. Bảo đảm thứ tự và an toàn luồng

### 5.1. Mỗi Channel có tính tuần tự hữu ích

Xem đoạn handler sau:

~~~java
public final class CounterHandler
        extends ChannelInboundHandlerAdapter {

    private long messages;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ++messages; // State riêng của handler trong pipeline một channel.
            // Xử lý rất ngắn.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

**Giả định:** tạo **một instance `CounterHandler` mới cho mỗi channel**, handler được thực thi trên event loop mặc định, và dữ liệu `messages` không được đọc/ghi từ thread khác. Khi đó, tuần tự hóa callback trên loop giúp tránh cạnh tranh với state nội bộ của handler.

Ví dụ này **chủ động tiêu thụ** message rồi `release`; nếu handler cần chuyển tiếp cho handler phía sau, phải gọi `ctx.fireChannelRead(msg)` và tuân theo hợp đồng ownership (không release message mà mình vừa chuyển giao). Không phải handler nào cũng nhận message có reference counting; `ReferenceCountUtil.release()` xử lý phù hợp với đối tượng hỗ trợ `ReferenceCounted`.

### 5.2. ChannelHandler dùng chung cần quy tắc concurrency

Với handler `@Sharable` gắn trên nhiều channel, callback có thể được gọi đồng thời trên **những event loop khác nhau**. Không thể dựa vào "một channel xử lý tuần tự" để bảo đảm an toàn cho một biến đếm hoặc `HashMap` chung trong handler đó.

Các lựa chọn:

1. Giữ state riêng cho từng channel bằng một handler mới hoặc `Channel.attr(AttributeKey)` khi phù hợp.
2. Với state chia sẻ, dùng cấu trúc dữ liệu concurrency đúng hoặc điều phối về một executor sở hữu state.
3. Tránh thực hiện synchronized/blocking kéo dài ngay trên I/O loop.

### 5.3. Tác vụ từ thread khác phải có hợp đồng sở hữu state

`Channel.writeAndFlush(...)` có thể được gọi từ thread ngoài; Netty cung cấp cơ chế điều phối I/O qua event loop phù hợp. Nhưng **không vì vậy mà state tùy ý của ứng dụng trở nên thread-safe**.

Một cách rõ ràng là gửi thao tác cập nhật state về đúng loop:

~~~java
Channel ch = ...;

// Callback của một worker thread:
ch.eventLoop().execute(() -> {
    if (!ch.isActive()) {
        return;
    }

    SessionState state = ch.attr(SESSION_KEY).get();
    if (state != null) {
        state.markReady();
        ch.writeAndFlush("READY\n");
    }
});
~~~

Đoạn này minh họa cấu trúc; `SessionState` và `SESSION_KEY` là thành phần ứng dụng tự định nghĩa. Trạng thái đó phải được quản lý theo cùng nguyên tắc thread ownership, kể cả lúc đóng channel.

**Không gọi `future.sync()`, `await()` hoặc `get()` để chờ cùng event loop ngay bên trong handler.** Tác vụ cần event loop thực thi có thể chưa chạy; chờ nó trên chính luồng loop gây deadlock hoặc bị Netty phát hiện và từ chối. Dùng `ChannelFuture.addListener(...)` để nhận kết quả bất đồng bộ.

## 6. Ví dụ đầy đủ: TCP server dùng boss và nhiều worker

Bài thực hành này dùng `ServerBootstrap`, một boss loop và bốn worker loop để phục vụ nhiều TCP client. Mỗi client dùng một pipeline gồm:

1. `LineBasedFrameDecoder`: tách frame kết thúc bằng ký tự xuống dòng và giới hạn kích thước;
2. `StringDecoder`: chuyển bytes sang chuỗi UTF-8;
3. `StringEncoder`: chuyển chuỗi phản hồi thành bytes;
4. `SimpleChannelInboundHandler<String>`: logic echo rất ngắn.

Đây là **TCP echo theo dòng**, nhằm tập trung vào cách group phân phối channel; chưa phải dịch vụ production. Ví dụ dùng API Netty 4.1.x.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

public final class MultiLoopEchoServer {
    private static final int PORT = 9000;
    private static final int WORKER_THREADS = 4;
    private static final int MAX_LINE_BYTES = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(WORKER_THREADS);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    // Callback chạy trên worker EventLoop.
                                    // Không gọi JDBC, sleep hay I/O blocking tại đây.
                                    ctx.writeAndFlush("echo: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Production: ghi nhận loại lỗi có kiểm soát.
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listening = bootstrap.bind(PORT).sync().channel();
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 6.1. Đọc kiến trúc từ đoạn code

- `boss = new NioEventLoopGroup(1)`: nhóm event loop theo dõi parent/listener channel.
- `workers = new NioEventLoopGroup(4)`: các event loop mà child `SocketChannel` được đăng ký khi có kết nối.
- `group(boss, workers)`: gắn nhóm parent và child cho `ServerBootstrap`.
- `channel(NioServerSocketChannel.class)`: chọn lớp channel TCP NIO cho listener; `childHandler(...)` áp dụng cho **kết nối con** đã accept.
- `ChannelInitializer<SocketChannel>`: thiết lập pipeline riêng cho mỗi child channel.
- `new SimpleChannelInboundHandler<String>()` bên trong initializer: mỗi child có handler instance riêng, tránh vô tình dùng chung state mutable giữa channel.
- `LineBasedFrameDecoder`: tránh coi một lần TCP read là một bản tin hoàn chỉnh; input quá dài vượt ngưỡng bị từ chối theo chính sách decoder.
- `writeAndFlush(...)` là bất đồng bộ; listener `CLOSE_ON_FAILURE` đóng channel nếu write thất bại. Việc viết phản hồi không ngầm xác nhận peer đã xử lý phản hồi.
- `bind(...).sync()` và `closeFuture().sync()` được gọi từ **main thread** để khởi động và chờ shutdown; không thực hiện chờ đồng bộ bên trong I/O handler.
- `shutdownGracefully()` đóng tài nguyên event loop khi server kết thúc. Trong production phải có chính sách graceful drain cho các request/kết nối đang hoạt động.

### 6.2. Quan sát những kết nối được gán vào worker loop nào

Có thể tạm thêm vào pipeline một handler chẩn đoán cho mục đích học:

~~~java
.addLast(new ChannelInboundHandlerAdapter() {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        EventLoop loop = ctx.channel().eventLoop();
        // Chỉ minh họa, thay bằng metrics/logger bất đồng bộ khi production.
        System.out.println(
            "channel=" + ctx.channel().id().asShortText()
            + " eventLoop=" + System.identityHashCode(loop)
            + " thread=" + Thread.currentThread().getName()
        );
        ctx.fireChannelActive();
    }
})
~~~

Đặt handler trên **trước codec** khi thử nghiệm. Cần import `ChannelInboundHandlerAdapter` và `EventLoop`. Khi chạy nhiều client cùng lúc, bạn sẽ thấy một số channel có cùng event loop identity. Tên thread và giá trị identity là dữ liệu quan sát, **không phải contract** để xử lý logic.

**Cảnh báo trong môi trường thật:** `System.out.println` có thể gây I/O chặn và làm nghẽn event loop; không dùng cách này làm logging mỗi message ở production. Nên thu metrics và log có mức độ, tránh ghi dữ liệu nhạy cảm.

### 6.3. Tự chạy thử

Mở server trên `127.0.0.1` hoặc cấu hình bind địa chỉ phù hợp và dùng một TCP client gửi:

~~~text
hello\n
another line\n
~~~

Dữ liệu thực cần chứa byte newline sau mỗi dòng. Server trả về các dòng:

~~~text
echo: hello
echo: another line
~~~

Để xác minh phân phối channel, kết nối đồng thời nhiều TCP client và kiểm tra event loop identity bằng chẩn đoán ở phần 6.2. Để kiểm tra tính an toàn khi quá tải, tạo client đọc chậm, gửi dòng quá dài và ngắt kết nối trong khi server đang phản hồi.

Không được dùng một lần chạy ít kết nối để kết luận thuật toán phân phối sẽ luôn giống nhau trên tất cả cấu hình/transport.

## 7. Handler làm việc nặng ảnh hưởng các Channel thế nào?

Giả sử E1 phục vụ Channel A, D và F. A gửi một request khiến handler thực hiện thao tác blocking mất 3 giây:

~~~text
EventLoop E1
A: channelRead ── [ JDBC đồng bộ 3 giây ] ── trả về
D:                           phải chờ
F:                           phải chờ

EventLoop E2
B, C: tiếp tục xử lý riêng
~~~

Khi E1 bị giữ trong callback của A, vòng lặp không thể kịp xử lý D và F; p95/p99 latency của các kết nối liên quan tăng. Không phải mọi channel trong toàn hệ thống đều dừng — các loop khác có thể tiếp tục — nhưng hiện tượng nghẽn cục bộ vẫn nguy hiểm.

Các hoạt động cần cân nhắc đưa khỏi I/O loop:

- JDBC hoặc HTTP client **đồng bộ**;
- `Thread.sleep(...)`, `Future.get()`, `CountDownLatch.await()`;
- Đọc/ghi file chặn hoặc thao tác thư viện không bảo đảm non-blocking;
- Parse/nén/mã hóa/transform dữ liệu quá lớn tiêu tốn CPU trong một callback;
- Ghi log đồng bộ quá nhiều.

Ngược lại, công việc nhỏ như kiểm tra header, decoder ngắn, cập nhật counter local và enqueue phản hồi thường phù hợp với I/O loop.

### 7.1. Có thể offload bằng executor riêng

Một cách triển khai là dùng worker pool riêng có giới hạn queue, rồi đưa việc cập nhật trạng thái/kết quả về event loop gốc.

~~~java
ExecutorService blockingPool = new ThreadPoolExecutor(
    4, 4, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(256),
    new ThreadPoolExecutor.AbortPolicy()
);

// Trong channelRead0; input đã được chuyển thành String:
try {
    blockingPool.execute(() -> {
        String reply;
        try {
            reply = slowBlockingLookup(request);
        } catch (Exception error) {
            reply = "ERROR";
        }

        final String completedReply = reply;
        ctx.channel().eventLoop().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(completedReply + "\n");
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Queue đã đầy; ứng dụng phải có chính sách quá tải.
    ctx.writeAndFlush("BUSY\n");
}
~~~

Đoạn này mô tả phần xử lý trong handler; giả định `slowBlockingLookup` là API do ứng dụng cung cấp, `request` là dữ liệu đã copy/giải mã an toàn và pool được quản lý khi server shutdown. Các lớp pool nằm trong `java.util.concurrent`. Ví dụ **chưa bảo đảm thứ tự phản hồi** nếu hai task xử lý một channel hoàn thành ngược thứ tự gửi đến; ứng dụng phải định nghĩa sequence/ordering hoặc chỉ cho phép một request đang xử lý cho mỗi channel khi protocol đòi hỏi.

Hạn chế quan trọng:

- Offload **không làm mất chi phí công việc**; CPU hoặc downstream vẫn là giới hạn.
- Queue có giới hạn có thể từ chối task. Cần xử lý `RejectedExecutionException` và chính sách đóng/trả lỗi/giảm tải.
- Không giữ `ByteBuf` đã bị handler giải phóng. Nếu cần dùng sau callback, copy payload hoặc quản lý reference count cẩn thận.
- Thời gian chờ, cancel, lỗi và thứ tự phản hồi vẫn là trách nhiệm ứng dụng.
- Pool cần shutdown cùng server; không tạo pool mới cho mỗi channel hoặc mỗi message.

### 7.2. DefaultEventExecutorGroup và sự khác biệt với EventLoop

Netty còn cho phép gắn một handler vào `DefaultEventExecutorGroup`:

~~~java
EventExecutorGroup businessExecutors = new DefaultEventExecutorGroup(8);

// Trong quá trình thiết lập pipeline:
ch.pipeline().addLast(
    businessExecutors,
    "blockingBusinessHandler",
    new BusinessHandler()
);
~~~

Với cách này, callback của handler được chỉ định chạy trên executor của group được cung cấp, giúp tránh trực tiếp chặn I/O event loop. Các handler **khác** trong pipeline có thể tiếp tục chạy trên event loop hoặc executor khác tùy cấu hình.

Tuy nhiên, đây không phải quyền miễn trừ mọi giới hạn: bạn phải đo queue/backlog, giới hạn tải, hiểu thứ tự callback của handler, tránh truy cập state từ nhiều executor và đóng `businessExecutors` khi dừng ứng dụng. Dùng nó hợp lý khi muốn offload một đoạn pipeline cụ thể; pool riêng có giới hạn và chiến lược lỗi rõ ràng có thể phù hợp hơn với các workload chặn nhiều.

## 8. Backpressure khi nhiều Channel chia sẻ EventLoop

Một event loop có thể đang khỏe về CPU nhưng các TCP client phía bên kia đọc rất chậm. Lúc đó, application tạo phản hồi nhanh hơn socket gửi đi; dữ liệu tích tụ trong outbound buffer và những hàng đợi do ứng dụng tự tạo.

Netty cung cấp tín hiệu **`Channel.isWritable()`** và callback **`channelWritabilityChanged()`**. Các ngưỡng high/low watermarks giúp phản ánh tình trạng buffer ghi của channel:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

Import `io.netty.channel.WriteBufferWaterMark`. Cấu hình mẫu này đặt low watermark là 32 KiB, high watermark 64 KiB; đây là **ngưỡng ví dụ**, không phải mặc định tối ưu cho mọi hệ thống. Tín hiệu writable không đồng nghĩa peer đã đọc xong dữ liệu hay mọi queue của ứng dụng đều đã trống.

Một handler có thể quan sát chuyển trạng thái:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWriteMore = ctx.channel().isWritable();

    // Cập nhật cờ điều tiết producer; không tạo thêm response vô hạn
    // khi channel không writable. Nếu có queue riêng, áp giới hạn.
    updateProducerPermission(ctx.channel(), canWriteMore);

    ctx.fireChannelWritabilityChanged();
}
~~~

Ở đây `updateProducerPermission` là phần chính sách do ứng dụng định nghĩa. Nếu nguồn dữ liệu đến từ phía TCP client, có thể cân nhắc tạm dừng đọc bằng `channel.config().setAutoRead(false)` và bật lại khi an toàn. **Không áp dụng máy móc**: một số protocol cần tiếp tục đọc để tiến triển; nếu cứ chặn đọc và đợi client tiêu thụ phản hồi, có thể gây bế tắc ở tầng giao thức. Phải tính đường resume, giới hạn toàn hệ thống và tác động tới các client khác.

### 8.1. Ba mức giới hạn cần phân biệt

| Mức | Điều đang được giới hạn | Ví dụ |
|---|---|---|
| Mỗi channel | Số byte chờ ghi, queue của một kết nối | Watermark, queue có dung lượng tối đa |
| Mỗi EventLoop | Thời gian CPU, số event/task phải xử lý trong một lượt | Handler ngắn, tránh blocking, kiểm soát batching |
| Toàn server | Tổng socket, heap/direct memory, TLS, bandwidth, downstream | Connection quota, rate limit, circuit breaker, bảo vệ quá tải |

Chỉ tăng số worker event loop **không** xử lý được client đọc quá chậm, queue không giới hạn hoặc thiếu memory budget.

### 8.2. ByteBuf và reference counting trong pipeline

Dữ liệu mạng thường đi qua `ByteBuf`. Netty có cơ chế reference counting; nếu handler giữ một `ByteBuf` sau callback, phải quản lý quyền sở hữu:

- `SimpleChannelInboundHandler<ByteBuf>` thường tự release message sau khi `channelRead0` kết thúc (mặc định `autoRelease=true`).
- Nếu chuyển buffer sang tác vụ bất đồng bộ và dùng nó sau callback, phải `retain()` trước, `release()` ở đúng đường hoàn tất hoặc lỗi; hoặc copy dữ liệu sang đối tượng riêng.
- Với `ChannelInboundHandlerAdapter`, handler tiêu thụ message phải tự release hoặc chuyển tiếp cho handler tiếp theo. Không vừa forward vừa release cùng message nếu không có retain/ownership thích hợp.

Ví dụ ý tưởng:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        someAsyncService.enqueue(retained, result -> {
            try {
                // Dùng retained theo hợp đồng của service.
                consume(result);
            } finally {
                retained.release();
            }
        });
    } catch (RuntimeException error) {
        retained.release();
        throw error;
    }
    // msg gốc sẽ được SimpleChannelInboundHandler tự release.
}
~~~

**Chú ý:** đây là pseudocode về ownership; `someAsyncService` và `consume` không phải API Netty. Phải xác định rõ callback nào chịu trách nhiệm release nếu enqueue thất bại, bị hủy hoặc có exception; không gọi callback hai lần. `retainedDuplicate()` chia sẻ vùng nhớ nền và tăng reference count, không phải bản sao độc lập của dữ liệu.

## 9. Các chi tiết khác của EventLoopGroup

### 9.1. Hẹn giờ và tác vụ định kỳ

Vì `EventLoop` cũng là scheduler, ta có thể hẹn công việc nhỏ:

~~~java
ScheduledFuture<?> timeout = channel.eventLoop().schedule(() -> {
    if (channel.isActive()) {
        channel.close();
    }
}, 30, TimeUnit.SECONDS);
~~~

`TimeUnit` từ `java.util.concurrent`; `ScheduledFuture` là API Netty/Java thích hợp tùy khai báo, và đoạn trên minh họa một timeout đơn giản. Trong thực tế cần **hủy timer** khi request hoàn tất hoặc channel đóng, nếu không có thể đóng một channel còn hoạt động một cách sai lệch. Netty có các handler timeout như `IdleStateHandler` cho nhiều bài toán idle.

Task được hẹn **chạy trên event loop**, nên vẫn phải ngắn và không được blocking. Nhiều timer trên nhiều channel cũng có chi phí bộ nhớ/điều phối cần đo.

### 9.2. ChannelFuture và listener

Nhiều thao tác I/O trả về `ChannelFuture` ngay, không trả kết quả gửi/nhận hoàn chỉnh tại thời điểm gọi:

~~~java
ChannelFuture future = channel.writeAndFlush(message);

future.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        Throwable error = f.cause();
        // Ghi metrics, xử lý thất bại theo chính sách.
        f.channel().close();
    }
});
~~~

Khi dùng overload lambda phù hợp, cần import `io.netty.channel.ChannelFuture`. Đừng coi một lời gọi `writeAndFlush` là cam kết dữ liệu đã được remote application xử lý. Nếu nghiệp vụ yêu cầu xác nhận, phải thiết kế ACK/timeout/retry ở tầng giao thức.

### 9.3. NIO, epoll, kqueue và transport

Ví dụ trên sử dụng `NioEventLoopGroup` và `NioServerSocketChannel`, phù hợp cách học Java NIO tổng quát. Trong môi trường hỗ trợ, Netty có thể dùng transport native như epoll (Linux) hoặc kqueue (BSD/macOS) cùng những nhóm event loop/channel tương ứng.

Không phối tùy ý class channel và event loop transport không tương thích. Chọn transport theo hệ điều hành/runtime thực tế và kết quả đo; native transport có thể có lợi ở một số workload nhưng không bảo đảm nhanh hơn trong mọi tình huống.

### 9.4. EventLoopGroup không thay thế toàn bộ thread pool

Không nên dùng worker event loop làm nơi thực hiện những request đòi hỏi nhiều CPU hoặc blocking. Một ứng dụng lớn có thể có:

~~~text
Netty boss EventLoopGroup        → accept TCP
Netty worker EventLoopGroup      → đọc/ghi, framing, codec ngắn
Business executor/worker pool    → xử lý blocking hoặc CPU nặng
Timer / scheduler / maintenance  → công việc quản lý có chính sách riêng
Database/client library          → thread và pool nội bộ theo driver
~~~

Vì vậy số luồng thực tế của JVM có thể lớn hơn số luồng mà bạn truyền cho `NioEventLoopGroup`. Quan sát thread dump, metrics và executor queue để nắm tổng chi phí.

## 10. Vận hành và điều chỉnh số EventLoop

Không có một con số worker threads chuẩn cho mọi hệ thống. Khi lựa chọn, cần xét:

- **CPU cores sẵn có:** giới hạn CPU thực, đặc biệt trong container; không dùng số core của máy vật lý nếu process chỉ được cấp một phần.
- **Workload:** frame nhỏ/nhiều kết nối khác với TLS nặng hoặc codec tốn CPU.
- **Số kết nối và tốc độ kết nối mới:** ảnh hưởng tới accept, số sự kiện, timeout, TLS.
- **Thời gian handler:** handler chặn hay đốt CPU khiến loop khác chờ.
- **Vùng nhớ:** số channel nhân với session state, inbound/outbound buffers và TLS.
- **Executor ngoài I/O:** nếu dùng pool xử lý nghiệp vụ, cần đo queue và giới hạn đồng thời.
- **Gói triển khai:** Netty version, transport NIO/native, OS và cấu hình socket.

Một quy trình thực nghiệm:

1. Xác định SLA (ví dụ p99 latency, lượng byte/giây, kết nối đồng thời, ngưỡng lỗi).
2. Bắt đầu với cấu hình worker có cơ sở từ CPU thực cấp cho ứng dụng; ghi rõ số thread.
3. Chạy tải đại diện: client rảnh, client gửi liên tục, client đọc chậm, reconnect burst, frame sai.
4. Đo p50/p95/p99 latency, throughput, CPU theo thread, event-loop/task queue, heap và direct memory, số pending bytes, GC và lỗi.
5. Thử điều chỉnh một tham số mỗi lần, giữ workload tương đương rồi so sánh. Nếu nghẽn chủ yếu ở DB hoặc downstream, tăng worker threads thường chỉ chuyển nghẽn sang nơi khác.

### 10.1. Cần theo dõi chỉ số nào?

| Chỉ số | Phát hiện điều gì? |
|---|---|
| Thời gian xử lý trên event loop hoặc độ trễ task được xếp hàng | Loop bị chiếm CPU hoặc có callback blocking |
| Số channel đang mở trên từng loop | Phân bổ số lượng kết nối, không phản ánh toàn bộ tải |
| Bytes/giây, messages/giây theo loại kết nối | Hot channels và workload lệch |
| `isWritable()` và thời gian channel không writable | Outbound buffer có dấu hiệu nghẽn |
| Queue nghiệp vụ, task reject, thời gian chờ downstream | Backpressure ngoài transport |
| Heap, direct memory, GC, TLS memory | Rủi ro tích tụ buffer hoặc thiếu bộ nhớ |
| Số lỗi framing, timeout, disconnect, reconnect | Tác động của client/mạng/giao thức |

Một số chỉ số phải do ứng dụng tự instrument; Netty không tự cung cấp toàn bộ dashboard sẵn dùng. Không tự động kết luận một event loop có nhiều channel nhất là event loop tải cao nhất.

### 10.2. Dừng EventLoopGroup đúng cách

Nên dừng nhận kết nối, xử lý nốt hoặc hủy request theo chính sách, đóng các channel và shutdown group:

~~~java
Channel server = ...;
EventLoopGroup boss = ...;
EventLoopGroup workers = ...;

// Ở luồng quản trị/shutdown, không chặn EventLoop:
server.close().syncUninterruptibly();
// Nếu còn các client channel độc lập, đóng/drain theo chính sách.
boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

Đoạn minh họa là bước dừng cơ bản. `server.close()` đóng listener, **không tự động bảo đảm** tất cả accepted child channels đã đóng và phản hồi đang chờ đã được flush. Hệ thống thực cần quản lý một `ChannelGroup` hoặc registry để chủ động drain/close client, hủy timer, đóng pool nghiệp vụ và xác nhận shutdown hoàn tất.

Việc chờ `syncUninterruptibly()` chỉ phù hợp với thread điều khiển shutdown, không gọi trên một event loop cần xử lý chính future đó.

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Điều thực sự xảy ra |
|---|---|
| "Một Channel tương ứng một thread." | Nhiều Channel có thể dùng chung một EventLoop/thread. |
| "Bốn worker threads thì chỉ phục vụ được bốn client." | Một worker có thể phục vụ nhiều Channel. |
| "Boss xử lý mọi message TCP." | Boss thường nhận kết nối; worker xử lý I/O của child channel. |
| "Nhiều worker threads luôn làm server nhanh hơn." | Cần xét CPU, blocking, memory, downstream và kết quả benchmark. |
| "Round-robin nghĩa là tải CPU giữa các EventLoop luôn đều." | Phân phối channel không cân bằng theo mức xử lý thực tế. |
| "State ở mọi ChannelHandler tự động thread-safe." | Chỉ có lợi ích tuần tự trong phạm vi handler/channel/executor phù hợp; shared state vẫn cần đồng bộ. |
| "writeAndFlush đã xong khi hàm trả về." | Kết quả bất đồng bộ nằm trong ChannelFuture. |
| "Chỉ cần isWritable là đã có backpressure toàn hệ thống." | Đó là một tín hiệu; queue riêng và giới hạn bộ nhớ vẫn phải thiết kế. |
| "Có EventLoop là được gọi API blocking thoải mái." | Callback blocking có thể làm chậm tất cả channel trên loop đó. |
| "Đóng server channel là đã đóng mọi socket và thread." | Cần quản lý child channels và shutdown các group/executor. |

## 12. Bài tập vận dụng

### Bài tập 1 — Phân phối Channel

Một server có **hai worker event loop** E1 và E2. E1 phục vụ C1, C3, C5; E2 phục vụ C2, C4, C6. C3 có handler blocking trong 2 giây khi nhận message.

Hãy trả lời:

1. Những channel nào có thể bị ảnh hưởng trực tiếp bởi handler blocking trên E1?
2. Tại sao C2 có thể vẫn tiếp tục phản hồi bình thường?
3. Nếu tăng worker count lên bốn, C3 có tự động chuyển sang loop khác không?
4. Có những phương án nào để tránh handler blocking làm nghẽn E1?

**Hướng giải:** E1 bị trì hoãn nên C1/C5 cũng có thể chậm; E2 xử lý độc lập; channel đã đăng ký không tự được chuyển đi; giải pháp ở handler, executor, giới hạn tải và đo workload.

### Bài tập 2 — Chọn nơi đặt nhiệm vụ

Phân loại các tác vụ sau vào **I/O EventLoop** hoặc **executor nghiệp vụ/luồng phù hợp**:

- Kiểm tra 4 byte độ dài frame, từ chối frame vượt giới hạn;
- Gọi JDBC đồng bộ để truy vấn bảng lớn;
- Cập nhật một counter nhỏ chỉ thuộc channel;
- Nén payload 50 MiB bằng thuật toán CPU nặng;
- Gửi response đã chuẩn bị bằng `writeAndFlush`;
- Chờ `Future.get()` cho một HTTP client đồng bộ.

Giải thích thêm vì sao việc "chạy ngoài loop" không tự giải quyết thứ tự phản hồi và queue backlog.

### Bài tập 3 — Thực nghiệm nhiều kết nối

Thay `WORKER_THREADS` trong ví dụ giữa 1, 2 và 4. Tạo nhiều TCP client gửi dòng ngắn với tốc độ đều và một vài client đọc chậm. Quan sát:

- Event loop identity của từng channel khi kết nối;
- Độ trễ phản hồi p95/p99 ở cùng mức tải;
- CPU, số kết nối và lượng dữ liệu chờ;
- Hành vi khi tăng số client và khi gửi dòng vượt `MAX_LINE_BYTES`.

Viết kết luận dựa trên số liệu thực, không chọn cấu hình chỉ vì có nhiều thread hơn.

### Bài tập 4 — Sửa handler dùng chung

Một `@Sharable` handler có field `int totalMessages` và tăng `totalMessages++` mỗi `channelRead`. Giải thích vì sao nhiều event loop có thể gây race condition. Đề xuất hai cách sửa: dùng metric/counter thread-safe nếu cần thống kê toàn cục; hoặc giữ counter riêng mỗi channel nếu chỉ quan tâm thống kê kết nối.

### Bài tập 5 — Thiết kế gateway TCP/UDP

Một gateway nhận dữ liệu TCP từ nhiều cảm biến, đồng thời nhận telemetry UDP. Hãy phác thảo sơ đồ:

- TCP listener và các accepted child channels được gắn vào group nào?
- Một UDP `DatagramChannel` có nhất thiết sinh một channel cho mỗi cảm biến không?
- Đặt codec, TLS cho TCP (nếu yêu cầu), xác thực và nghiệp vụ ở đâu?
- Làm thế nào bảo vệ I/O loop khỏi downstream chậm và dữ liệu đến quá nhanh?

Nêu thêm giới hạn số kết nối, chiều dài frame, queue, timeout, direct memory và cách kiểm thử.

## 13. Tự kiểm tra nhanh

Sau bài này, bạn nên tự trả lời được:

1. `EventLoopGroup` khác `EventLoop` như thế nào?
2. Vì sao số `Channel` có thể lớn hơn nhiều lần số worker threads?
3. Boss xử lý gì và worker xử lý gì trong một TCP server?
4. Vì sao một channel thường ổn định trên một event loop nhưng shared handler vẫn có thể race?
5. Tại sao một channel quá tải có thể làm các channel cùng loop bị chậm?
6. Khi nào dùng `channel.eventLoop().execute(...)` và khi nào cần executor ngoài I/O loop?
7. `ChannelFuture`, `isWritable()` và `shutdownGracefully()` giúp giải quyết vấn đề nào?
8. Vì sao cần chính sách với `ByteBuf` và backpressure khi số kết nối lớn?

**Điểm mấu chốt:** `EventLoopGroup` phân phối **quyền xử lý I/O** của nhiều `Channel` lên một tập `EventLoop`. Kiến trúc này mang lại khả năng phục vụ nhiều kết nối với số luồng có kiểm soát, nhưng buộc ứng dụng giữ handler ngắn, quản lý buffer và queue, xử lý thao tác bất đồng bộ đúng cách, đo tải thực tế và chủ động dừng tài nguyên.
