# Nhóm tiếp nhận và nhóm xử lý trong server TCP

Trong chương **Khởi tạo ứng dụng** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, bước thiết kế quan trọng khi xây TCP server là phân chia trách nhiệm giữa **nhóm tiếp nhận kết nối** (*boss group*) và **nhóm xử lý các kết nối đã tiếp nhận** (*worker group*). Hai nhóm đều thường là `EventLoopGroup`, nhưng chúng phục vụ **những Channel khác nhau**: boss quản lý Channel lắng nghe kết nối; worker quản lý các Channel TCP của từng client.

Hiểu cách phân chia này giúp cấu hình `ServerBootstrap` đúng, phân biệt `handler` với `childHandler`, đặt socket option ở đúng cấp và tránh những sai lầm về threading. Kiến trúc boss/worker cũng liên quan trực tiếp đến `ChannelPipeline`, codec, transport TCP, `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và nguyên tắc **không chặn EventLoop**.

> **Ý chính:** `bossGroup` thường phục vụ `ServerChannel` để chấp nhận kết nối mới; `workerGroup` phục vụ các `SocketChannel` đã được accept. **Một worker EventLoop có thể quản lý nhiều kết nối**, nên không có một worker thread riêng cho mỗi client.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của boss group, worker group, parent ServerChannel và child SocketChannel.
2. Mô tả quá trình một kết nối đi từ `accept` đến đăng ký EventLoop, khởi tạo pipeline, đọc và ghi dữ liệu.
3. Phân biệt `ServerBootstrap.handler(...)`, `childHandler(...)`, `option(...)` và `childOption(...)`.
4. Viết một TCP server NIO có hai EventLoopGroup, codec framing và handler echo không blocking.
5. Chọn số EventLoop phù hợp với workload và xác định nơi cần offload việc blocking.
6. Hiểu những điểm cần quản lý khi giới hạn kết nối, shutdown, đo latency, TLS và kiểm thử.

Các thuật ngữ “boss” và “worker” là tên theo vai trò trong mô hình thường dùng của Netty TCP server. **Cả hai vẫn là những nhóm EventLoop**, không phải hai kiểu thread có bản chất khác nhau.

## 2. Cấu trúc boss/worker trong một Netty TCP server

```mermaid
flowchart TB
    CL["Nhiều TCP clients"] --> LISTEN["Server socket lắng nghe IP:port"]
    subgraph BOSS["Boss EventLoopGroup"]
        BE["Boss EventLoop"]
        SC["Parent ServerChannel<br/>NioServerSocketChannel"]
        BE --- SC
    end
    LISTEN --> SC
    SC -->|"accept kết nối"| CHILD["Các accepted SocketChannel"]
    subgraph WORK["Worker EventLoopGroup"]
        W1["Worker EventLoop A"]
        W2["Worker EventLoop B"]
        W3["Worker EventLoop ..."]
    end
    CHILD -->|"register child Channel"| W1
    CHILD -->|"register child Channel"| W2
    CHILD -->|"register child Channel"| W3
    W1 --> P1["Child pipeline<br/>decoder → handler → encoder"]
    W2 --> P2["Child pipeline<br/>decoder → handler → encoder"]
```

**Parent ServerChannel** là Channel đại diện cho socket đang `bind` và `listen`. Nó có một pipeline riêng, thường phục vụ các sự kiện vòng đời server socket. **Child Channel** là socket của một kết nối TCP cụ thể vừa được accept; mỗi child có pipeline và trạng thái kết nối riêng.

| Thành phần | Đối tượng Netty điển hình với NIO | Chịu trách nhiệm chính |
| --- | --- | --- |
| Boss group | `NioEventLoopGroup(1)` | Đăng ký và phục vụ ServerChannel lắng nghe, xử lý sự kiện accept |
| Parent Channel | `NioServerSocketChannel` | Lắng nghe TCP tại một địa chỉ/cổng; tạo accepted child Channel |
| Worker group | `NioEventLoopGroup(n)` | Đăng ký và phục vụ nhiều child Channel |
| Child Channel | `NioSocketChannel` | Đọc/ghi byte cho một kết nối TCP đã accept |
| Parent pipeline | Cấu hình bởi `.handler(...)` | Xử lý sự kiện thuộc parent ServerChannel |
| Child pipeline | Cấu hình bởi `.childHandler(...)` | Framing, decode, logic, encode, TLS và sự kiện của từng kết nối |

**Đừng hiểu nhầm:** Boss không “đọc request rồi chuyển nguyên request cho worker”. Boss chủ yếu **tiếp nhận socket mới**; sau khi child Channel được đăng ký vào worker EventLoop, các sự kiện I/O trên kết nối đó đi qua **pipeline của child Channel**.

### 2.1. Số lượng Channel không đồng nghĩa số lượng EventLoop

Ví dụ có 10.000 kết nối TCP đang mở, một boss EventLoop và bốn worker EventLoop. Kiến trúc có thể là:

```text
TCP server
  Parent ServerChannel — boss EventLoop (1 thread)
      |
      +-- Child Channel #1  ──┐
      +-- Child Channel #5  ──┼── worker EventLoop 0 (1 thread)
      +-- Child Channel #9  ──┘
      |
      +-- Child Channel #2  ──┐
      +-- Child Channel #6  ──┼── worker EventLoop 1 (1 thread)
      +-- Child Channel #10 ──┘
      |
      +-- ... nhiều child Channels trên các worker EventLoop khác
```

Mỗi child Channel thông thường giữ affinity với EventLoop mà nó được đăng ký trong suốt vòng đời kết nối. Nhưng một EventLoop phục vụ **nhiều child Channel**, nghĩa là callback trên các Channel cùng EventLoop được thực thi lần lượt trên cùng luồng I/O. Không giả định chính xác mỗi worker nhận cùng một số client; phân phối thực tế phụ thuộc cách chọn EventLoop, thời điểm kết nối và tình trạng hệ thống.

### 2.2. Hai nhóm có cần khác nhau không?

Có thể dùng **cùng một EventLoopGroup** cho parent và child thông qua API cấu hình thích hợp, chẳng hạn `ServerBootstrap.group(group)`, thay vì luôn phải tạo hai group độc lập. Tuy nhiên, cách dùng **`group(bossGroup, workerGroup)`** thể hiện ranh giới trách nhiệm rõ ràng hơn, đặc biệt khi server có nhiều kết nối.

Điều quan trọng không phải tên biến `boss` hay `worker` mà là **Channel nào được đăng ký vào EventLoop nào** và liệu nhóm đó có hỗ trợ đúng transport/channel class hay không. Khi chỉ dùng một group chung, tránh gọi `shutdownGracefully()` hai lần trên cùng object trong logic cleanup.

## 3. Kết nối mới đi qua server như thế nào?

Các bước dưới đây mô tả đường đi **khái quát** của một TCP client trong Netty NIO:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant OS as Kernel TCP stack
    participant B as Boss EventLoop
    participant P as Parent ServerChannel
    participant W as Worker EventLoop
    participant CH as Child Channel/Pipeline
    C->>OS: TCP connect (bắt tay TCP)
    OS-->>P: Socket lắng nghe sẵn sàng accept
    B->>P: Xử lý readiness / accept
    P-->>B: Tạo accepted SocketChannel
    B->>W: Yêu cầu đăng ký child Channel
    W->>CH: Đăng ký child, khởi tạo pipeline
    W->>CH: channelRegistered / channelActive
    C->>OS: Gửi dữ liệu TCP
    OS-->>W: Child socket có dữ liệu
    W->>CH: channelRead(ByteBuf / decoded message)
    CH-->>W: writeAndFlush(response)
    W->>OS: Ghi TCP response khi sẵn sàng
    OS-->>C: Dữ liệu phản hồi
```

Diễn giải từng giai đoạn:

1. Ứng dụng tạo boss/worker `EventLoopGroup` và cấu hình `ServerBootstrap`, chọn `NioServerSocketChannel` làm Channel lắng nghe.
2. `bind(...)` đăng ký và mở ServerChannel tại địa chỉ/cổng, với boss EventLoop chịu trách nhiệm phục vụ accept. Khi lắng nghe thành công, `ChannelFuture` của bind hoàn tất.
3. Khi client kết nối, kernel hoàn thành các bước của TCP và báo cho server socket có kết nối mới sẵn sàng để accept.
4. Boss xử lý accept và Netty tạo **child `NioSocketChannel`** cho kết nối đã nhận.
5. Netty áp dụng `childHandler`, `childOption` và các cấu hình child phù hợp; sau đó đăng ký child vào một EventLoop thuộc worker group. Chi tiết thứ tự callback khởi tạo pipeline/registration phụ thuộc implementation và lifecycle cụ thể; không nên viết logic dựa trên thứ tự nội bộ không được API cam kết.
6. Worker EventLoop của child chịu trách nhiệm xử lý đọc/ghi, sự kiện pipeline và những tác vụ liên quan đến kết nối. Khi byte đến, handler giải mã frame, thực hiện nghiệp vụ nhanh và tạo phản hồi.
7. Khi kết nối đóng, child phát sinh các sự kiện vòng đời như `channelInactive`; parent ServerChannel vẫn có thể tiếp tục accept client mới cho đến khi server dừng nhận.

**Điểm ranh giới cần nhớ:** Boss quản lý hành vi **chấp nhận kết nối**; worker quản lý hành vi **truyền dữ liệu trên những kết nối đã nhận**. Không coi một callback ở boss là nơi xử lý mọi message HTTP/TCP của client.

### 3.1. Một số sự kiện không đồng nghĩa với nhau

| Sự kiện/đối tượng | Ý nghĩa | Không nên suy diễn |
| --- | --- | --- |
| `bindFuture.isSuccess()` | Thao tác bind hoàn thành thành công ở tầng Netty | Tất cả client tương lai đều kết nối được |
| `parent.channelActive(...)` | ServerChannel đã active/bind theo lifecycle | Có một client mới hoặc có request |
| `child.channelRegistered(...)` | Child đã đăng ký với một EventLoop | Ứng dụng đã nhận request đầy đủ |
| `child.channelActive(...)` | Child đã active | Peer đã gửi dữ liệu |
| `child.channelRead(...)` | Pipeline nhận một message inbound | Một lần gọi tương ứng một TCP request hoàn chỉnh |
| `child.channelInactive(...)` | Kết nối không còn active | Tất cả task nghiệp vụ riêng đã tự hủy |

Với TCP là dòng byte, **framing vẫn cần thiết**. Nếu client gọi `write()` một lần với 10 KiB, Netty có thể phát nhiều sự kiện đọc. Ngược lại, nhiều lần ghi nhỏ có thể được đọc cùng một lượt. Handler ứng dụng cần codec như `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder`.

## 4. Các API quan trọng trong ServerBootstrap

`ServerBootstrap` chuyên khởi tạo **server**. Nó khác `Bootstrap` dùng cho **client** hoặc các endpoint như UDP.

| API | Áp dụng cho | Vai trò |
| --- | --- | --- |
| `group(bossGroup, workerGroup)` | Cả hai nhóm | Chọn group cho parent server và group cho accepted child |
| `channel(NioServerSocketChannel.class)` | Parent | Chọn class ServerChannel TCP phù hợp với boss group |
| `handler(parentHandler)` | Parent pipeline | Lắp handler để theo dõi/xử lý sự kiện thuộc server socket |
| `childHandler(childInitializer)` | Mỗi child pipeline | Lắp codec, TLS, handler nghiệp vụ cho kết nối TCP |
| `option(ChannelOption.SO_BACKLOG, n)` | Parent server socket | Yêu cầu kích thước hàng đợi accept/backlog do OS kiểm soát |
| `childOption(ChannelOption.TCP_NODELAY, true)` | Accepted TCP socket | Điều chỉnh Nagle trên child sockets |
| `childOption(ChannelOption.SO_KEEPALIVE, true)` | Accepted TCP socket | Bật cơ chế TCP keepalive của OS, phụ thuộc hệ thống |
| `childAttr(attributeKey, value)` | Accepted child Channel | Gắn giá trị khởi tạo vào AttributeMap của child |
| `bind(host, port)` | Parent | Bắt đầu bind/listen, trả `ChannelFuture` |

### 4.1. `handler` khác `childHandler` như thế nào?

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(parentLifecycleHandler)
    .childHandler(childPipelineInitializer);
```

Đây là mã minh họa giả định các biến handler/group đã được khởi tạo.

- `handler(...)` áp dụng cho **parent ServerChannel**, hữu ích khi ghi log vòng đời server hoặc thêm logic parent cần thiết.
- `childHandler(...)` áp dụng cho **từng kết nối vừa được accept**. Đặt `StringDecoder`, `LengthFieldBasedFrameDecoder`, `SslHandler` và business handler TCP ở đây.
- `ChannelInitializer<SocketChannel>` thường được dùng ở `childHandler` để tạo pipeline cho mỗi child. Handler có trạng thái theo kết nối nên được tạo **mỗi lần init Channel**, trừ khi đã thiết kế an toàn để dùng chung.

**Sai lầm phổ biến:** Đưa business handler đọc TCP payload vào `.handler(...)` rồi thắc mắc vì sao không nhận được `channelRead` của client. Handler đó được lắp cho parent ServerChannel; các child có **pipeline riêng**.

### 4.2. `option` khác `childOption` như thế nào?

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(childPipelineInitializer);
```

- `SO_BACKLOG` là đề nghị về backlog khi lắng nghe; **không phải giới hạn số kết nối đang active** hay số task worker. Giá trị thực tế còn chịu chính sách và giới hạn của kernel.
- `TCP_NODELAY` điều chỉnh thuật toán Nagle ở TCP; nó không bảo đảm mỗi `writeAndFlush()` tạo một TCP packet riêng hoặc peer nhận tức thì.
- `SO_KEEPALIVE` bật cơ chế kiểm tra kết nối TCP ở tầng OS; nó không thay thế heartbeat/timeout ở **giao thức ứng dụng**, đặc biệt với yêu cầu phát hiện lỗi trong vài giây.
- Socket options có thể khác nhau theo transport và OS; cấu hình không được hỗ trợ có thể bị từ chối hoặc không đạt kỳ vọng. Kiểm tra hành vi với môi trường triển khai thực tế.

Chọn parent/child option đúng cấp quan trọng hơn việc “bật càng nhiều option càng tốt”.

## 5. Ví dụ hoàn chỉnh: Boss nhận kết nối, Worker trả TCP echo

Ví dụ Netty 4.x sau lắng nghe tại `127.0.0.1:9090`. Một boss EventLoop phục vụ ServerChannel, hai worker EventLoop phục vụ các kết nối đã accept. Server dùng giao thức text **mỗi dòng kết thúc bằng newline là một message**, rồi trả `echo: <message>`.

Mã chủ động ghi log `thread`, `Channel ID` và EventLoop để quan sát phạm vi thực thi. Các callback thực hiện thao tác ngắn, không gọi JDBC/file I/O blocking hay `Thread.sleep`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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

public final class BossWorkerEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)

                // Handler của parent server socket (boss EventLoop).
                .handler(new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelActive(ChannelHandlerContext ctx) {
                        log("PARENT ACTIVE", ctx);
                        ctx.fireChannelActive();
                    }
                })

                // Handler của TỪNG accepted child socket (worker EventLoop).
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9090)
                .sync()   // Chờ bind tại main thread, không tại EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9090");
            server.closeFuture().sync(); // Demo chạy đến khi server đóng.
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            log("CHILD ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            log("CHILD READ " + message, ctx);
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            log("CHILD INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }

    private static void log(
            String label, ChannelHandlerContext ctx) {
        System.out.printf(
            "%-22s id=%s thread=%s ioLoop=%s%n",
            label,
            ctx.channel().id().asShortText(),
            Thread.currentThread().getName(),
            ctx.channel().eventLoop().inEventLoop());
    }
}
```

### 5.1. Chạy và quan sát

Khi đã khai báo dependency Netty phù hợp trong project, chạy `BossWorkerEchoServer`. Có thể mở nhiều terminal với `nc` (nếu hệ điều hành có công cụ này):

```bash
nc 127.0.0.1 9090
hello
another request
```

Ví dụ phản hồi:

```text
echo: hello
echo: another request
```

Quan sát log của server:

- `PARENT ACTIVE` thường xuất hiện một lần cho **ServerChannel đang lắng nghe**, trên thread thuộc boss group.
- Mỗi kết nối mới có một `CHILD ACTIVE` trên worker EventLoop mà child Channel được đăng ký.
- `CHILD READ` cho client đến sau chạy trên worker EventLoop, **không** chạy trên boss thread.
- Nhiều Channel ID khác nhau có thể hiển thị **cùng tên worker thread**, chứng minh một worker EventLoop quản lý nhiều kết nối.
- `CHILD INACTIVE` xuất hiện khi kết nối của client đóng, trong khi parent vẫn có thể lắng nghe kết nối tiếp theo.
- `ioLoop=true` trong ví dụ mặc định cho biết callback đang chạy trên EventLoop quản lý Channel đó.

Đây là **kiểm tra quan sát**, không phải cam kết chia đều client vào đúng hai worker hoặc bảo đảm thứ tự log giữa các kết nối.

### 5.2. Vì sao ví dụ có LineBasedFrameDecoder?

TCP chuyển dữ liệu theo **dòng byte**; một lần `channelRead()` ở tầng ByteBuf không tương đương một dòng logic. `LineBasedFrameDecoder(4096)` gom byte tới dấu kết thúc dòng và giới hạn độ dài frame, trước khi `StringDecoder` đổi sang text UTF-8. `StringEncoder` làm chiều ngược lại với phản hồi của ứng dụng.

`SimpleChannelInboundHandler<String>` xử lý `String`, vì vậy ví dụ không yêu cầu lập trình viên tự `release()` các inbound `ByteBuf` trong handler echo. Nếu chuyển sang handler xử lý `ByteBuf` trực tiếp, phải hiểu hợp đồng **reference counting**, quyền sở hữu dữ liệu và `retain()/release()`. Không giữ một `ByteBuf` được handler tự giải phóng để dùng trong callback bất đồng bộ sau đó.

### 5.3. Những gì ví dụ chưa bao gồm

Để đơn giản cho mục tiêu quan sát boss/worker, ví dụ chỉ bind **loopback**, giới hạn độ dài mỗi dòng và dùng echo. Khi xây server sản xuất, cần xem thêm TLS, giới hạn số kết nối, idle/read timeout, rate limit, backpressure, quản lý kết nối đang hoạt động, metrics, shutdown có drain và chính sách lỗi. Phần `finally` bảo đảm các EventLoopGroup được yêu cầu shutdown khi vòng đời server kết thúc, nhưng một chiến lược graceful drain đúng nghĩa còn cần điều phối các child Channel và công việc nghiệp vụ đang chạy.

## 6. Sizing: chọn bao nhiêu boss và worker EventLoop?

Không nên lấy số TCP client để nhân với số thread. Trong Netty, **nhiều Channel được multiplex trên một EventLoop**. Một boss EventLoop thường đã đủ cho nhiều TCP server thông thường; worker EventLoop được chọn theo khả năng CPU, I/O load, tần suất callback, số kết nối và các hạn chế tài nguyên.

| Tham số | Điểm khởi đầu thường dùng | Cần đo và điều chỉnh khi |
| --- | --- | --- |
| `bossGroup` | Một EventLoop cho server đơn giản | Tốc độ chấp nhận kết nối rất cao, nhiều listening sockets hoặc accept trở thành nút thắt đã đo được |
| `workerGroup` | Số luồng hữu hạn, ví dụ theo số lõi CPU và workload | Worker CPU cao, event-loop lag, lượng công việc I/O lớn và tail latency tăng |
| Số kết nối | Có thể lớn hơn nhiều số worker thread | File descriptor, memory, kernel buffers, quota và lỗi mạng tăng |
| Business executor | Một pool riêng có giới hạn nếu dùng thư viện blocking | Worker đang chờ DB/file/network blocking hoặc CPU quá lâu |
| Kích thước task queue | Bị giới hạn và có chính sách quá tải | Pending tasks/độ trễ tăng liên tục |

`NioEventLoopGroup()` có mặc định số EventLoop do Netty/version/cấu hình quyết định; `NioEventLoopGroup(n)` đặt số lượng cụ thể. Ví dụ chủ động dùng `NioEventLoopGroup(2)` để dễ quan sát, **không** phải khuyến nghị dùng hai worker cho mọi production server.

### 6.1. Tăng boss thread có làm xử lý request nhanh hơn?

Thông thường **không**, nếu phần chậm nằm ở read/parse/business handler trên worker. Tăng boss threads chỉ hợp lý khi đã chứng minh accept trở thành nút thắt và transport/cấu hình thực tế có thể khai thác thêm capacity. Một ServerChannel có vòng đời EventLoop riêng; không nên giả định cứ tạo thêm boss thread thì một listening socket tự động được mọi boss thread xử lý song song.

### 6.2. Tăng worker thread có làm mọi handler nhanh hơn?

Cũng **không tự động**. Nếu worker EventLoop chạy nhiều callback ngắn và CPU có dư capacity, tăng worker có thể giúp phân bố tải. Nếu handler liên tục gọi JDBC blocking, `Thread.sleep` hoặc thực hiện mã hóa nặng, tăng số EventLoop thường chỉ che nút thắt một phần và có thể tăng contention. Công việc chậm cần được thiết kế phù hợp hoặc chuyển sang executor nghiệp vụ có giới hạn.

Nếu số thread vượt xa số CPU hữu dụng, overhead lịch thực thi và chia sẻ cache cũng có thể tăng. Luôn đo throughput, CPU theo thread, p95/p99 latency, event-loop lag, số kết nối, lỗi và bộ nhớ.

## 7. Ba ranh giới thực thi cần phân biệt

```text
                 Boss EventLoop
                (parent channel)
                       │
               ACCEPT child socket
                       │
                       ▼
                Worker EventLoop
                 (child channel)
                       │
               decoder / handler
                       │
              ┌────────┴─────────┐
              │                  │
      I/O work nhanh        Business call chậm
      trên worker           đưa ra bounded executor
              │                  │
              │            completion callback
              │                  │
              └──────────┬───────┘
                         │
                Gửi response qua Channel
```

**Ranh giới 1 — Boss → Worker.** Việc accept và đăng ký child thuộc quá trình khởi tạo kết nối. Các request bình thường của child sẽ qua worker, không qua boss.

**Ranh giới 2 — Worker → Handler executor riêng.** Trong pipeline mặc định, handler chạy trên worker EventLoop của child. Nếu đăng ký một handler bằng `DefaultEventExecutorGroup`, `ctx.executor()` của handler đó có thể khác `ctx.channel().eventLoop()`. Thao tác này chuyển phần callback được gán sang executor riêng, nhưng **không làm thư viện blocking thành non-blocking**.

**Ranh giới 3 — Worker → Business pool → Worker.** Khi phải gọi JDBC/JPA, HTTP client blocking, thao tác file chậm hoặc CPU-intensive, nên cô lập phần nặng vào executor có giới hạn. Completion có thể quay về worker EventLoop để cập nhật session state, tạo reply hoặc kiểm tra kết nối còn active; cần quản lý ordering, cancellation và ownership.

### 7.1. Vì sao một worker EventLoop bị chặn làm nhiều client chậm?

Giả sử một worker EventLoop quản lý 2.000 child Channel. `channelRead()` của client A thực hiện `Thread.sleep(800)`. Trong lúc đó, các child Channel khác cùng worker có thể không được phục vụ I/O callback, write completion, timeout và task đến hạn cho tới khi EventLoop có thể chạy tiếp.

```mermaid
sequenceDiagram
    participant A as Child Channel A
    participant W as Worker EventLoop
    participant B as Child Channel B
    participant T as Timer của Child C
    A->>W: channelRead() thực hiện blocking 800 ms
    Note over W: EventLoop bị chiếm
    B-->>W: Byte đến, cần read
    T-->>W: Timeout đến hạn
    W->>W: Callback A kết thúc
    W->>B: Read/handler tiếp tục khi tới lượt
    W->>T: Timer xử lý muộn
```

Hậu quả có thể là response trễ hàng loạt, heartbeat trễ, request timeout, write buffer dồn lại và event-loop lag. Dùng `ctx.channel().eventLoop().execute(() -> blockingCall())` **không giải quyết vấn đề**, vì task vẫn chạy trên chính worker đó.

### 7.2. Cách offload đúng mức

Một mô hình thích hợp là nhận dữ liệu nhanh trên worker, kiểm tra quota rồi gửi tác vụ sang **bounded business executor**, sau đó đưa kết quả về worker khi cần cập nhật state hoặc ghi reply. Nếu executor đầy, phải có chính sách từ chối/giảm tải; nếu request hết hạn, phải bỏ kết quả cũ và giải phóng tài nguyên.

```java
// Đoạn code minh họa: giả định businessPool là bounded Executor,
// request là object bất biến và service.query(request) có thể blocking.
try {
    businessPool.execute(() -> {
        String result = service.query(request);
        ctx.channel().eventLoop().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("result: " + result + "\n");
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Từ chối có kiểm soát hoặc tạm giảm tốc độ nhận request.
}
```

Đoạn này **chưa phải code production hoàn chỉnh**: phải bổ sung try/catch cho `service.query`, timeout, cancellation, quota, đảm bảo ordering khi nhiều request cùng Channel, xử lý task bị từ chối khi EventLoop shutdown và đường giải phóng buffer. Nếu bắt buộc xử lý `ByteBuf` ngoài callback inbound, sao chép hoặc `retain()/release()` đúng hợp đồng.

## 8. Backpressure: boss và worker có những giới hạn khác nhau

Nhóm tiếp nhận và nhóm xử lý có thể chịu áp lực ở các giai đoạn khác nhau:

| Giai đoạn | Biểu hiện quá tải | Công cụ/phương án |
| --- | --- | --- |
| **Trước accept** | Tốc độ kết nối mới cao, backlog bị áp lực, connect timeout/refused | Backlog/OS tuning, connection rate limit, capacity planning |
| **Khi accept/đăng ký child** | Nhiều child mới, số FD và memory tăng, đăng ký/khởi tạo chậm | Connection quotas, logging/metrics, từ chối/đóng có kiểm soát |
| **Inbound trên worker** | Decode tốn CPU, client gửi quá nhanh, request queue tăng | Framing limit, quota, `autoRead`, giới hạn inflight và business queue |
| **Outbound trên worker** | Client đọc chậm, write buffer tích tụ | `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` |
| **Business pool** | DB/API blocking làm cạn worker nghiệp vụ | Bounded pool/queue, timeout, load shedding/circuit breaker |

**`SO_BACKLOG` không thay cho backpressure của business logic.** Một child Channel đã được accept không còn “nằm trong backlog” theo nghĩa hàng đợi socket chưa được accept. Với hàng nghìn kết nối active, cần kiểm soát tài nguyên trên child/pipeline và hệ thống downstream.

### 8.1. AutoRead và write-buffer watermark

Với những kết nối đọc nhanh hơn tốc độ xử lý, có thể dùng `channel.config().setAutoRead(false)` để tạm dừng đọc tự động rồi bật lại hoặc gọi `read()` khi có capacity. Cách này **không** ngăn peer ngừng gửi ngay lập tức và không xóa dữ liệu đã nằm trong bộ đệm kernel.

Với phía ghi, `channel.isWritable()` dựa trên trạng thái buffer/watermark của Channel, không phải xác nhận remote application đã nhận dữ liệu. Khi writable thay đổi, handler có thể tạm giảm tốc độ tạo outbound message. Tránh queue và timer không giới hạn: chính task queue cũng có thể trở thành nguồn tiêu thụ bộ nhớ.

## 9. TLS và phân chia trách nhiệm giữa hai nhóm

TLS thông thường được xử lý theo **mỗi child connection**, vì mỗi client có phiên/handshake và trạng thái mật mã riêng. Trong Netty, `SslHandler` thường được thêm vào **child pipeline** thông qua `childHandler(ChannelInitializer)`.

```java
// Minh họa bên trong ChannelInitializer<SocketChannel>.initChannel(...)
// Giả định sslContext đã được tạo phù hợp ở bước cấu hình.
ch.pipeline().addLast(
    "tls", sslContext.newHandler(ch.alloc()));
ch.pipeline().addLast(
    "frame", new LineBasedFrameDecoder(4096));
ch.pipeline().addLast(
    "decode", new StringDecoder(StandardCharsets.UTF_8));
// ... business handler, encoder/outbound handlers theo pipeline cần thiết.
```

Đoạn mã chỉ minh họa vị trí TLS, cần cấu hình certificate/trust/SSL context và các handler còn lại cho hệ thống thực tế. `SslHandler` phải nằm đúng vị trí để giải mã bản ghi TLS **trước** khi giải mã application protocol inbound. Thứ tự handler outbound cũng phải đảm bảo dữ liệu ứng dụng được mã hóa trước khi ra socket.

Một TCP server lắng nghe TLS **không** đơn giản thêm `SslHandler` vào parent ServerChannel rồi mong mọi child tự được mã hóa. TLS handshake là công việc trên từng kết nối đã accept, thường phục vụ qua worker EventLoop. Nếu handshake rất nặng hoặc chứa operation blocking, cần xem tài liệu Netty cho cách offload phù hợp và đo tải, không thay đổi boss thread một cách cảm tính.

## 10. Vòng đời server, đóng kết nối và shutdown

Khi application shutdown, có ít nhất **ba phạm vi tài nguyên** cần nghĩ đến:

1. **Parent ServerChannel:** đóng Channel lắng nghe để ngừng accept kết nối mới.
2. **Active child Channels:** kết nối đang truyền dữ liệu hoặc có request chưa hoàn tất. Việc đóng parent **không tự có nghĩa** mọi child đã xử lý xong.
3. **Boss/worker EventLoopGroups và executors nghiệp vụ:** shutdown có kiểm soát để giải phóng thread và I/O resources; quản lý task còn chờ.

Ví dụ tối thiểu trong phần 5 dùng `server.closeFuture().sync()` để giữ chương trình chạy và `shutdownGracefully().sync()` ở `finally`. Đó là lifecycle phù hợp để học cách khởi động/đóng cơ bản, chưa thiết kế quy trình zero-downtime.

Một quy trình graceful shutdown production thường là:

```text
Nhận tín hiệu dừng
    ↓
Ngừng nhận kết nối mới (close parent)
    ↓
Không nhận thêm request mới / thông báo drain
    ↓
Cho request đang chạy hoàn tất trong deadline
    ↓
Đóng các active child Channels còn lại
    ↓
Shutdown worker group, boss group, business pools
    ↓
Đợi hoàn tất với giới hạn thời gian và báo lỗi nếu cần
```

Có thể dùng `ChannelGroup` để theo dõi nhiều child Channel cần đóng, kết hợp với trạng thái “draining” và deadline. `shutdownGracefully()` là API điều phối dừng executor; không thay thế ứng dụng kiểm soát trạng thái nghiệp vụ, xác nhận hoàn tất và giải phóng mọi tài nguyên.

**Không chờ đồng bộ trên EventLoop:** `bind(...).sync()`, `closeFuture().sync()` và `shutdownGracefully().sync()` trong ví dụ chạy ở main thread. Nếu gọi `future.sync()`/`await()` trên EventLoop và công việc cần EventLoop hoàn tất, có nguy cơ deadlock hoặc exception do Netty phát hiện chờ sai ngữ cảnh. Trong handler hãy dùng listener/future hoặc callback bất đồng bộ.

## 11. Transport nào có thể dùng boss/worker?

Boss/worker là **mô hình trách nhiệm**, không khóa chặt vào NIO. Tuy nhiên, mỗi group phải tương thích với Channel được đăng ký vào nó:

| Transport | Boss group + parent Channel | Worker group + accepted child Channel |
| --- | --- | --- |
| **NIO** | `NioEventLoopGroup` + `NioServerSocketChannel` | `NioEventLoopGroup` + `NioSocketChannel` |
| **Linux epoll** | `EpollEventLoopGroup` + `EpollServerSocketChannel` | `EpollEventLoopGroup` + `EpollSocketChannel` |
| **kqueue** (hệ điều hành hỗ trợ) | `KQueueEventLoopGroup` + `KQueueServerSocketChannel` | `KQueueEventLoopGroup` + `KQueueSocketChannel` |

Không cấu hình parent `NioServerSocketChannel` bằng boss NIO nhưng worker `EpollEventLoopGroup` rồi giả định accepted `NioSocketChannel` có thể đăng ký với epoll. Lỗi có thể chỉ bộc lộ **khi có client đầu tiên**, dù bước bind thành công.

Sử dụng native transport đòi dependency và availability phù hợp với OS/CPU; `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` giúp xác minh khi module native có mặt. Native transport không tự xử lý blocking handler hay memory leak; lựa chọn nên dựa trên nhu cầu và số liệu đo thay vì tên transport.

## 12. Quan sát và kiểm thử phân công boss/worker

### 12.1. Quan sát runtime

Trong pipeline, kiểm tra thread và executor tại đúng ngữ cảnh:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    boolean onChannelIoLoop =
        ctx.channel().eventLoop().inEventLoop();
    boolean onHandlerExecutor =
        ctx.executor().inEventLoop();

    System.out.printf(
        "channel=%s thread=%s io=%s handler=%s%n",
        ctx.channel().id().asShortText(),
        Thread.currentThread().getName(),
        onChannelIoLoop, onHandlerExecutor);

    ctx.fireChannelActive();
}
```

Nếu handler mặc định của child chạy trên worker EventLoop, cả hai kết quả thường là `true`. Nếu handler được gán `DefaultEventExecutorGroup` riêng, `ctx.executor()` có thể không trùng với `channel.eventLoop()`, dù Channel vẫn thuộc worker group cho I/O.

Các dấu hiệu vận hành nên thu thập gồm: connection accept rate, active child count, tốc độ read/write, event-loop lag, queue/task pressure, latency p95/p99, số request inflight, write buffer pressure, số lần TLS handshake fail và lỗi đóng kết nối. Một server có accept rate tốt vẫn có thể chậm nếu worker hoặc business pool bị nghẽn.

### 12.2. Unit test handler và integration test parent/child

**`EmbeddedChannel`** hữu ích để thử `LineBasedFrameDecoder`, `StringDecoder`, business handler và `StringEncoder` mà không mở TCP socket thật. Ví dụ unit test một phần:

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(4096),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new EchoHandler()
);

// Trong bài test thật, cung cấp ByteBuf inbound chứa "hello\n",
// kiểm tra outbound ByteBuf chứa "echo: hello\n", rồi release buffers.
channel.finishAndReleaseAll();
```

Đây là đoạn định hướng, chưa cung cấp import/assertion/buffer input nên **không phải bài test hoàn chỉnh**. Nó cũng không chứng minh boss/worker đã tạo đúng luồng accept, bởi `EmbeddedChannel` mô phỏng pipeline.

Để kiểm tra **phân công boss/worker thật**, cần một integration test `ServerBootstrap` trên loopback, kết nối từ `Bootstrap`/socket client, chờ bind/connect future hoàn tất và ghi nhận thread/`EventLoop` của parent so với child. Khi viết test tự động, dùng cổng hệ điều hành cấp động (ví dụ bind port `0`) và đọc địa chỉ bind thực tế để tránh xung đột.

### 12.3. Định vị lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng khắc phục |
| --- | --- | --- |
| Bind thất bại, port in use | Địa chỉ/cổng đã bị chiếm, permission hoặc cấu hình | Kiểm tra địa chỉ, quyền, lifecycle và lỗi trên bind future |
| Server bind được nhưng client mới lỗi | Worker group không tương thích child Channel; child initializer ném lỗi | Kiểm tra transport pair và lỗi khi register child |
| `handler` trên parent không nhận request | Business handler bị lắp ở parent pipeline | Chuyển sang `childHandler(...)` |
| Mỗi client mới làm số thread tăng theo | Ứng dụng tự `new Thread` bên ngoài worker model | Dùng EventLoop và executor nghiệp vụ có giới hạn |
| Nhiều client cũ cùng chậm | Blocking/CPU lâu trên worker EventLoop | Profile callback, offload và giới hạn tải |
| Nhiều kết nối mới bị từ chối | Backlog/FD/connection quota hoặc server quá tải | Đo accept rate, OS limits, connection policy |
| Memory/direct memory tăng | Inbound/outbound buffer tích lũy, `ByteBuf` leak | Framing/backpressure, ownership và leak detection |
| TLS handshake treo hoặc fail | Cấu hình `SslContext`/pipeline/timeout hoặc peer protocol | Kiểm tra child pipeline và handshake metrics |
| Đóng server mà client còn mở | Parent đóng nhưng child chưa được drain/close | Theo dõi active Channel và quy trình shutdown |

## 13. Bài tập thực hành

**Bài 1 — Quan sát thread.** Chạy `BossWorkerEchoServer` với `NioEventLoopGroup(1)` cho boss và `NioEventLoopGroup(2)` cho worker. Mở sáu client TCP, ghi Channel ID và tên thread của log `PARENT ACTIVE`, `CHILD ACTIVE` và `CHILD READ`. Vẽ sơ đồ ánh xạ các child Channel vào hai worker.

**Bài 2 — Nhận diện pipeline.** Cố ý chuyển `EchoHandler` từ `childHandler` sang `handler` trong một bản sao thử nghiệm. Giải thích vì sao bạn không còn xử lý text message của từng client như kỳ vọng. Khôi phục vị trí đúng, phân biệt parent và child pipeline.

**Bài 3 — Phân biệt socket option.** Đặt `SO_BACKLOG` qua `option` và `TCP_NODELAY` qua `childOption`. Giải thích công dụng từng lựa chọn. Vì sao backlog 128 không tương đương chỉ cho 128 client active?

**Bài 4 — Quan sát blocking.** Trong môi trường thử nghiệm, thêm `Thread.sleep(500)` ở `EchoHandler.channelRead0`. Gửi request đồng thời từ hai client dùng chung worker. Đo độ trễ và giải thích tác động; sau đó gỡ đoạn blocking.

**Bài 5 — Xử lý chậm có giới hạn.** Phác thảo hoặc triển khai một bounded business executor cho logic chậm. Chỉ rõ vị trí queue, quota, từ chối khi quá tải, completion trả về worker, giữ thứ tự phản hồi và huỷ khi client đóng.

**Bài 6 — TLS và kiểm thử.** Vẽ child pipeline cho một TCP text protocol chạy TLS. Chỉ ra vị trí của `SslHandler`, decoder, handler nghiệp vụ và encoder. Thiết kế một unit test `EmbeddedChannel` cho echo và một integration test cho accept/child registration.

**Bài 7 — Graceful shutdown.** Mô tả cách ngừng accept kết nối mới nhưng vẫn cho một số client đang xử lý hoàn thành trong deadline. Phân biệt thời điểm đóng parent ServerChannel, child Channels, business pool và EventLoopGroups.

## 14. Tự kiểm tra kiến thức

1. Parent `NioServerSocketChannel` có pipeline riêng không? Tại sao?
2. Tại sao `.handler(...)` trên ServerBootstrap không phải nơi thường đặt TCP business handler cho client?
3. `bossGroup` có tiếp nhận mọi nội dung byte mà client gửi sau khi kết nối không?
4. Một worker EventLoop có thể phục vụ bao nhiêu child Channel? Số lượng thực tế bị giới hạn bởi những tài nguyên nào?
5. `SO_BACKLOG` và số lượng active child connections khác nhau như thế nào?
6. Tại sao tăng boss thread không chắc tăng tốc xử lý request?
7. Nếu client A gọi JDBC blocking trên worker, client B cùng worker chịu ảnh hưởng gì?
8. Tại sao `SslHandler` thường được cấu hình ở child pipeline?
9. Khi đóng parent Channel, vì sao vẫn phải xử lý các child Channel?
10. `EmbeddedChannel` kiểm thử được điều gì và không kiểm thử được điều gì về boss/worker?

**Kết luận kỹ thuật:** một Netty TCP server phân công **boss EventLoopGroup** quản lý kết nối mới ở parent ServerChannel và **worker EventLoopGroup** quản lý các child SocketChannel đã accept. Phân chia trách nhiệm này chỉ phát huy hiệu quả khi các handler trên worker **ngắn, không blocking**, dùng codec phù hợp, quản lý `ByteBuf` đúng vòng đời và kiểm soát tài nguyên mỗi kết nối.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 — ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html)
- [Netty 4.1 — EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html)
- [Netty 4.1 — NioEventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 — NioServerSocketChannel API](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html)
- [Netty 4.1 — ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 — ChannelOption API](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
