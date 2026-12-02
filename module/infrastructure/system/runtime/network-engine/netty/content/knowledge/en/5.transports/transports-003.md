# Chọn EventLoopGroup và Channel class theo cùng transport

Trong chương **Transport** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, cấu hình transport là một trong những quyết định đầu tiên khi viết client/server bất đồng bộ. Netty tách API xử lý mạng (`Channel`, `EventLoop`, `ChannelPipeline`, `ChannelHandler`) khỏi cách hệ điều hành thực hiện I/O. Vì vậy, cùng một pipeline giải mã TCP có thể chạy với Java NIO hoặc native transport, nhưng **`EventLoopGroup` và lớp `Channel` phải tương thích với nhau**.

Quy tắc thực hành cốt lõi:

> **Chọn transport trước, rồi lấy EventLoopGroup và Channel class của cùng họ transport cho từng vai trò server, client hoặc UDP.** Không ghép một `EpollEventLoopGroup` với `NioSocketChannel`, hoặc một `NioEventLoopGroup` với `KQueueServerSocketChannel`.

Bài học này tập trung vào cách ghép đúng cặp, cách ra quyết định và cách phát hiện lỗi cấu hình. Các vấn đề như framing TCP, codec, `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel` vẫn giữ vai trò quan trọng, bất kể transport được chọn.

## 1. Hiểu đúng từ “transport” trong Netty

**Transport** ở đây là cách Netty tương tác với cơ chế I/O của Java và hệ điều hành. Ví dụ, **NIO** dựa trên Java NIO/`Selector`, còn **epoll** và **kqueue** là những native transport tích hợp với cơ chế I/O tương ứng trên các hệ điều hành được hỗ trợ.

Cần phân biệt ba trục lựa chọn:

| Trục | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Transport implementation** | Netty quản lý readiness/I/O thông qua cơ chế nào? | NIO, epoll, kqueue |
| **Loại Channel/socket** | Ứng dụng sử dụng dạng giao tiếp nào? | TCP server, TCP client, UDP datagram |
| **Giao thức ứng dụng và pipeline** | Byte được đóng khung, giải mã, bảo vệ và xử lý ra sao? | HTTP, length-prefixed TCP, line-based TCP, TLS |

**TCP không phải tên một EventLoopGroup.** TCP là giao thức vận chuyển dữ liệu; để dùng TCP trên Netty, ứng dụng vẫn phải chọn một implementation, chẳng hạn `NioSocketChannel` hoặc `EpollSocketChannel`.

Tương tự, **UDP không mặc nhiên đồng nghĩa non-blocking**. Trong Netty, UDP được biểu diễn bằng một `DatagramChannel` phù hợp với transport đã chọn. Việc giải mã payload, kiểm tra độ dài, xác thực và trả lời datagram là logic thuộc pipeline/application.

## 2. Ma trận ghép EventLoopGroup với Channel class

Các cặp phổ biến trong **Netty 4.1.x**:

| Transport | EventLoopGroup | TCP server | TCP client / accepted connection | UDP |
| --- | --- | --- | --- | --- |
| **Java NIO** | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` | `NioDatagramChannel` |
| **Linux epoll** | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` | `EpollDatagramChannel` |
| **kqueue** (macOS/BSD được hỗ trợ) | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` | `KQueueDatagramChannel` |

Nhớ theo bộ ba:

```text
NIO:
  NioEventLoopGroup
    ├── NioServerSocketChannel   (lắng nghe TCP)
    ├── NioSocketChannel         (TCP client / child socket)
    └── NioDatagramChannel       (UDP)

epoll:
  EpollEventLoopGroup
    ├── EpollServerSocketChannel
    ├── EpollSocketChannel
    └── EpollDatagramChannel

kqueue:
  KQueueEventLoopGroup
    ├── KQueueServerSocketChannel
    ├── KQueueSocketChannel
    └── KQueueDatagramChannel
```

Đừng ghép theo kiểu “tên gần giống nhau”. Đối với I/O, transport tương ứng yêu cầu EventLoop có khả năng đăng ký và phục vụ đúng loại Channel mà nó quản lý. Nếu ghép sai, thao tác `register()`/`bind()`/`connect()` có thể thất bại khi Netty kiểm tra sự tương thích giữa EventLoop và Channel.

### 2.1. TCP server có hai phía khác nhau

Trong `ServerBootstrap`, `.channel(...)` chỉ định **Channel dùng để lắng nghe kết nối**; nó không phải Channel cho từng client đã được chấp nhận.

```mermaid
flowchart LR
    B["ServerBootstrap<br/>.channel(NioServerSocketChannel.class)"] --> S["Server Channel<br/>đăng ký vào boss NioEventLoopGroup"]
    S -->|"accept()"| C["Accepted child Channel<br/>NioSocketChannel"]
    C --> W["worker NioEventLoopGroup"]
    W --> P["childHandler<br/>ChannelPipeline của client"]
```

Ví dụ:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(childInitializer);
```

Khi server dùng `NioServerSocketChannel`, child Channel TCP được tạo theo cơ chế NIO của server socket, thường là `NioSocketChannel`. `childHandler` cài pipeline cho các child Channel; không dùng `.channel(NioSocketChannel.class)` để cấu hình TCP server.

**Cả boss group và worker group phải phù hợp với Channel mà mỗi group sẽ đăng ký.** Cấu hình đơn giản và rõ ràng là chọn cùng một transport cho cả hai nhóm. Boss xử lý accept; worker xử lý I/O trên các kết nối đã được chấp nhận. Hai nhóm có thể có số thread khác nhau, nhưng số thread không quyết định họ transport.

### 2.2. TCP client dùng Bootstrap

Client chủ động kết nối, vì vậy dùng `Bootstrap` với một group và loại socket Channel của transport đã chọn:

```java
Bootstrap bootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(clientInitializer);
```

`NioSocketChannel` ở đây là Channel kết nối tới máy chủ. Một TCP client **không** dùng `NioServerSocketChannel`. Phía server và phía client có thể sử dụng **transport khác nhau trên những máy khác nhau** (ví dụ client NIO trên Windows, server epoll trên Linux): chúng vẫn nói chuyện qua TCP. Quy tắc tương thích áp dụng **giữa EventLoopGroup và Channel class trong cùng một tiến trình**, không đòi hai đầu mạng dùng cùng API Netty.

### 2.3. UDP dùng Bootstrap và DatagramChannel

UDP không cần `ServerBootstrap`/accept như TCP. Ứng dụng thường dùng `Bootstrap`, gắn một `DatagramChannel` tương ứng với group và gọi `bind(...)` để nhận datagram:

```java
Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(datagramHandler);

Channel channel = udp.bind("127.0.0.1", 9002).sync().channel();
```

`channel` đại diện socket UDP. Mỗi datagram inbound có địa chỉ người gửi (`sender()`) và nội dung (`content()`); không có một child TCP Channel mới cho từng người gửi.

## 3. Bảng chọn nhanh theo nền tảng và mục tiêu

| Môi trường / yêu cầu | Lựa chọn khởi đầu | Điều cần kiểm tra |
| --- | --- | --- |
| Học Netty, chạy đa nền tảng, ví dụ đầu tiên | **NIO** | JDK và các thành phần Netty NIO phù hợp; cấu hình Channel đúng |
| Server Linux cần thử native transport | **epoll** | Native dependency cho đúng hệ điều hành/kiến trúc; `Epoll.isAvailable()` |
| Server macOS hoặc hệ BSD được hỗ trợ cần native transport | **kqueue** | Native dependency đúng hệ điều hành/kiến trúc; `KQueue.isAvailable()` |
| Chạy ứng dụng trên nhiều OS hoặc đóng gói chung | **NIO mặc định hoặc fallback khi native không khả dụng** | Không tham chiếu class native khi dependency thực sự không có |
| Cần tính năng socket native riêng của Linux | **epoll** nếu tính năng được Netty/version hỗ trợ | Độ tương thích option, kernel, quyền hệ điều hành, native library |
| Không cần socket thật trong unit test handler/codec | **EmbeddedChannel** | Kiểm tra pipeline/ownership; không dùng để đo transport thật |

Native transport **không luôn nhanh hơn NIO trong mọi workload**. Lợi ích phụ thuộc OS, phiên bản Netty, số kết nối, kích thước message, kiểu ghi/đọc, TLS, handler, allocator, cấu hình và tài nguyên máy. Hãy đo throughput, tail latency, CPU, số connection, lỗi I/O và bộ nhớ trên workload thực tế.

Nếu chỉ cần xây dựng TCP echo server ban đầu, **NIO là điểm khởi đầu hợp lý** vì giảm phụ thuộc vào thư viện native và thuận tiện khi học EventLoop, Channel và pipeline.

## 4. Ví dụ đầy đủ: TCP echo server dùng NIO

Ví dụ sử dụng Netty 4.x với line framing: một dòng nhận từ client là một message; server trả lại `echo: <message>`. Phần này cố ý dùng API Netty phổ biến để dễ thay transport ở phần sau.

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

public final class NioEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(2);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String message) {
                                        ctx.writeAndFlush(
                                            "echo: " + message + "\n");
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

            Channel server = bootstrap.bind("127.0.0.1", 9001)
                .sync()
                .channel();
            System.out.println("TCP listening: 127.0.0.1:9001");

            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Nếu môi trường có `nc`, chạy:

```bash
nc 127.0.0.1 9001
xin chao
```

Phản hồi từ server: `echo: xin chao`. Pipeline có `LineBasedFrameDecoder` để không nhầm một lần đọc TCP thành một message hoàn chỉnh. `StringDecoder`/`StringEncoder` biến đổi giữa byte và văn bản UTF-8. Handler nhận `String`, nên không phải tự `release()` một `ByteBuf` ở đoạn code này.

Ở ví dụ, `bind(...).sync()` và `closeFuture().sync()` chỉ chạy ở **luồng `main`**; không được gọi `sync()`/`await()` để chờ tác vụ I/O trên một callback chạy trong EventLoop.

**Điểm chính về transport:** `boss` và `worker` đều là `NioEventLoopGroup`, còn server Channel là `NioServerSocketChannel`. Các handler không cần biết group là NIO, epoll hay kqueue nếu logic ứng dụng và loại thông điệp giữ nguyên.

**Giới hạn ví dụ:** Mã chỉ bind loopback, phục vụ mục đích học tập; chưa triển khai TLS, quota kết nối, timeout, backpressure cho client chậm, metrics và xử lý shutdown theo tín hiệu hệ điều hành.

## 5. Đổi sang epoll hoặc kqueue ở đúng điểm cấu hình

Muốn giữ pipeline echo nhưng chạy trên **Linux epoll**, thay **cả hai group và server Channel class**:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;

// Chỉ dùng đoạn này khi ứng dụng có native epoll dependency phù hợp.
if (!Epoll.isAvailable()) {
    throw new IllegalStateException(
        "epoll unavailable", Epoll.unavailabilityCause());
}

EventLoopGroup boss = new EpollEventLoopGroup(1);
EventLoopGroup worker = new EpollEventLoopGroup(2);
try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, worker)
        .channel(EpollServerSocketChannel.class)
        .childHandler(echoChildInitializer);

    // bind, vận hành server và đóng server...
} finally {
    worker.shutdownGracefully().sync();
    boss.shutdownGracefully().sync();
}
```

Đây là **đoạn cấu hình minh họa**, giả định `echoChildInitializer` đã được định nghĩa theo phần 4, có import `ServerBootstrap`, và phần bind/vòng đời server được điền tương ứng. Không gọi nó là ví dụ độc lập có thể chạy ngay.

Với **kqueue** trên macOS hoặc BSD được hỗ trợ, chọn bộ tương ứng:

```java
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;

if (!KQueue.isAvailable()) {
    throw new IllegalStateException(
        "kqueue unavailable", KQueue.unavailabilityCause());
}

EventLoopGroup boss = new KQueueEventLoopGroup(1);
EventLoopGroup worker = new KQueueEventLoopGroup(2);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(boss, worker)
    .channel(KQueueServerSocketChannel.class)
    .childHandler(echoChildInitializer);

// Trong ứng dụng thật, bind và shutdown cả hai group ở finally.
```

Trong chương trình thực tế, phải quản lý `shutdownGracefully()` cho cả các group được tạo. Không lấy đoạn trên rồi dùng group NIO đã tạo ở phần trước, bởi đó là thay đổi sai họ transport.

### 5.1. TCP client và UDP cũng phải đổi đồng bộ

| Trường hợp | NIO | epoll | kqueue |
| --- | --- | --- | --- |
| TCP client | `NioEventLoopGroup` + `NioSocketChannel` | `EpollEventLoopGroup` + `EpollSocketChannel` | `KQueueEventLoopGroup` + `KQueueSocketChannel` |
| TCP server | `NioEventLoopGroup` + `NioServerSocketChannel` | `EpollEventLoopGroup` + `EpollServerSocketChannel` | `KQueueEventLoopGroup` + `KQueueServerSocketChannel` |
| UDP endpoint | `NioEventLoopGroup` + `NioDatagramChannel` | `EpollEventLoopGroup` + `EpollDatagramChannel` | `KQueueEventLoopGroup` + `KQueueDatagramChannel` |

`Bootstrap.channel(...)` nhận class của loại Channel mà ứng dụng muốn khởi tạo. Khi thay transport, cần xem lại **đồng thời** nhóm EventLoop, class Channel, dependency và mọi option đặc thù native.

**Không** dùng `DefaultEventExecutorGroup` hoặc `DefaultEventLoopGroup` để thay trực tiếp một `NioEventLoopGroup` cho socket NIO. Những executor/group đó có vai trò khác, như thực thi task, offload handler hoặc phục vụ loại Channel tương ứng riêng; chúng không mặc nhiên hỗ trợ đăng ký socket NIO/epoll/kqueue.

## 6. Chọn native transport an toàn và có fallback

Có hai vấn đề tách biệt:

1. **Thư viện/class có mặt trong classpath hay không?** Code import `Epoll`/`KQueue` cần những module tương ứng để biên dịch và chạy.
2. **Native transport có thực sự dùng được trên máy hiện tại hay không?** Hệ điều hành, kiến trúc CPU, native library và các điều kiện hệ thống ảnh hưởng đến `isAvailable()`.

Nếu dự án **có module epoll phù hợp trên classpath**, đoạn kiểm tra sau có ý nghĩa:

```java
if (Epoll.isAvailable()) {
    System.out.println("Can use epoll transport");
} else {
    System.out.println("Fallback to NIO: "
        + Epoll.unavailabilityCause());
}
```

Tuy nhiên, nếu ứng dụng hoàn toàn không có class `io.netty.channel.epoll.Epoll`, một nhánh Java tham chiếu class đó vẫn có nguy cơ gặp lỗi class loading, kể cả ý định là “kiểm tra rồi fallback”. Hãy thiết kế packaging/build profiles đúng: **build chỉ dùng NIO không phụ thuộc class native**, còn build hỗ trợ native mới tham chiếu API native hoặc dùng cơ chế lựa chọn transport được cô lập.

### 6.1. Factory giúp không ghép nhầm group và Channel class

Một cách giảm lỗi là đóng gói lựa chọn transport thành một cấu hình thống nhất:

```java
// Java 17+: mô hình minh họa cấu hình bất biến.
// Những lớp native cần dependency tương ứng nếu được tham chiếu.
record TcpTransport(
        String name,
        java.util.function.IntFunction<EventLoopGroup> createLoops,
        Class<? extends io.netty.channel.ServerChannel> serverChannel,
        Class<? extends io.netty.channel.Channel> clientChannel) {
}

TcpTransport nio = new TcpTransport(
    "nio",
    NioEventLoopGroup::new,
    NioServerSocketChannel.class,
    NioSocketChannel.class);

// Khi bootstrap: dùng cùng một cấu hình nio.
EventLoopGroup boss = nio.createLoops().apply(1);
EventLoopGroup worker = nio.createLoops().apply(2);
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(boss, worker)
    .channel(nio.serverChannel())
    .childHandler(echoChildInitializer);
```

Đây là ví dụ **tư duy cấu hình**, cần import các class Netty và định nghĩa `echoChildInitializer` như phần 4 để đưa vào chương trình đầy đủ. Khi triển khai factory hoàn chỉnh cho epoll/kqueue, nên trả các cặp tương ứng từ cùng một nhánh lựa chọn. Dùng factory giúp tránh truyền `EventLoopGroup` của một transport vào `Channel` của transport khác ở nhiều vị trí code.

Không nhất thiết phải dùng Java record; với Java 8/11 có thể dùng class cấu hình bình thường. Quan trọng là **không tách hai quyết định group và Channel thành những giá trị được chọn độc lập mà không kiểm tra tương thích**.

### 6.2. Một quy trình chọn có thể triển khai

```mermaid
flowchart TD
    A["Bắt đầu cấu hình transport"] --> B{"Cần native feature<br/>hay đã đo thấy lợi ích native?"}
    B -->|Không| N["Chọn NIO:<br/>NioEventLoopGroup + Nio...Channel"]
    B -->|Có| C{"OS/native dependency phù hợp?"}
    C -->|Không| N
    C -->|Có| D{"Native isAvailable()?"}
    D -->|Không| N
    D -->|Có, Linux| E["epoll group + Epoll...Channel"]
    D -->|Có, nền tảng kqueue| K["kqueue group + KQueue...Channel"]
    N --> T["Khởi tạo, bind/connect và kiểm thử"]
    E --> T
    K --> T
```

Các bước kiểm tra cần diễn ra **trước khi bind/connect**. Sau khi đã quyết định, dùng cấu hình thống nhất cho toàn bộ lifecycle của endpoint đó. Nếu môi trường không hỗ trợ native, fallback NIO là lựa chọn thông thường; một tính năng chỉ native có thể yêu cầu **fail fast** thay vì âm thầm giảm tính năng.

## 7. Thí nghiệm UDP: chọn DatagramChannel đúng transport

Ứng dụng UDP trong Netty có thể nhận `DatagramPacket` bằng `SimpleChannelInboundHandler`. Ví dụ echo UDP chạy NIO tại `127.0.0.1:9002`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class NioUdpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket request) {
                        // Tạo buffer độc lập trước khi inbound packet được release.
                        ByteBuf responseBytes = request.content().copy();
                        ctx.writeAndFlush(
                            new DatagramPacket(responseBytes,
                                request.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx,
                            Throwable cause) {
                        cause.printStackTrace();
                        ctx.close();
                    }
                });

            Channel channel = bootstrap.bind("127.0.0.1", 9002)
                .sync()
                .channel();
            System.out.println("UDP listening: 127.0.0.1:9002");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Điểm khác với TCP: không có `accept()` và không có child Channel cho từng người gửi. Datagrams mang địa chỉ nguồn/đích. `SimpleChannelInboundHandler<DatagramPacket>` mặc định giải phóng gói inbound sau callback; mã tạo một `copy()` độc lập cho outbound. Khi `writeAndFlush` nhận gói response thành công, ownership của message outbound chuyển cho pipeline; ứng dụng không được `release()` response buffer ngay sau lệnh ghi.

Muốn chuyển sang native Linux, thay **cả** `NioEventLoopGroup` → `EpollEventLoopGroup` và `NioDatagramChannel` → `EpollDatagramChannel`. Đối với kqueue, thay bằng hai lớp thuộc họ kqueue. Đừng nhầm `DatagramPacket` trong ví dụ (một **message chứa datagram**) với `DatagramChannel` (một **đối tượng I/O đại diện socket UDP**).

**Lưu ý UDP:** Có thể mất gói, lặp, sai thứ tự hoặc vượt giới hạn kích thước; ứng dụng cần xác định payload tối đa và tính tới MTU/fragmentation, rate limit, timeout và idempotency. Việc chọn transport không làm UDP tự có tính chất tin cậy như TCP.

## 8. Lỗi thực tế khi ghép sai transport

Ví dụ dưới đây là **sai**:

```java
EventLoopGroup group = new EpollEventLoopGroup();
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class);  // Sai họ: NIO Channel + epoll group.
```

Khi `connect()` cố đăng ký Channel, Netty có thể báo một lỗi tương tự `IllegalStateException: incompatible event loop type`. Hệ thống chưa tới giai đoạn định tuyến HTTP hay xử lý `channelRead()`; gốc lỗi nằm ở cấu hình I/O.

Tương tự:

```java
ServerBootstrap wrong = new ServerBootstrap()
    .group(new NioEventLoopGroup(1), new EpollEventLoopGroup())
    .channel(NioServerSocketChannel.class)
    .childHandler(childInitializer);
```

Đoạn này rất dễ sai: server Channel dùng NIO với boss NIO, nhưng child Channel mà NIO server chấp nhận là NIO, trong khi worker lại là epoll. Vì vậy cấu hình có thể bind thành công rồi **thất bại lúc đăng ký kết nối con**. Ở đây còn bỏ qua shutdown groups vì đoạn được đưa ra để nhận diện lỗi, **không** để sao chép chạy thực tế.

Các tình huống khác:

| Triệu chứng | Điều cần kiểm tra trước | Cách sửa |
| --- | --- | --- |
| `incompatible event loop type` khi register/bind/connect | Group và Channel class có cùng họ transport không? | Dùng cặp NIO–NIO, epoll–epoll hoặc kqueue–kqueue |
| Server bind được nhưng accepted clients lỗi | Worker group có hỗ trợ loại child Channel do server Channel tạo ra không? | Dùng worker group tương thích với child Channel |
| `NoClassDefFoundError` cho `Epoll`/`KQueue` | Module native API có trong classpath không? | Sửa dependency/build profile hoặc dùng NIO-only |
| Native transport không available | `isAvailable()` và `unavailabilityCause()` trả gì? | Dùng native library/classifier đúng OS/CPU hoặc fallback |
| Native option không áp dụng được | Tùy chọn có thuộc Channel/transport đã chọn không? | Chỉ đặt option phù hợp với channel và phiên bản Netty |
| Hiệu năng thấp dù đã chọn epoll | Handler có chặn EventLoop, buffer/timer/queue có tăng không? | Profile và đo tải trước khi điều chỉnh transport |
| UDP server “không nhận TCP client” | Đang dùng `DatagramChannel` hay `SocketChannel`? | Chọn đúng giao thức và bootstrap |

**Lưu ý về lỗi:** thông báo cụ thể phụ thuộc phiên bản Netty và nơi lỗi xuất hiện. Không nên bắt đúng một chuỗi exception rồi coi đó là bằng chứng duy nhất; hãy kiểm tra kiểu EventLoop và Channel thực tế được tạo.

## 9. Vì sao đổi transport không có nghĩa đổi pipeline?

Netty cố gắng giữ API pipeline tương đối thống nhất giữa những transport cùng loại I/O. Ví dụ, TCP echo server phần 4 có thể tái sử dụng:

- `LineBasedFrameDecoder` để phân ranh giới dòng trên TCP stream.
- `StringDecoder`/`StringEncoder` để chuyển đổi dữ liệu.
- `ChannelInboundHandler` để kiểm tra request và tạo response.
- `SslHandler` nếu thiết lập TLS cho TCP, cùng với cấu hình TLS/khóa/chứng chỉ đúng.
- `IdleStateHandler` để phát hiện tình huống ít hoạt động khi phù hợp.
- Kiểm soát outbound bằng `Channel.isWritable()`, `channelWritabilityChanged()` và `WriteBufferWaterMark`.

Những tầng này vận hành **trên** Channel được transport cung cấp. Khi đổi NIO sang epoll, pipeline vẫn xử lý thông điệp ứng dụng theo cùng quy tắc, nhưng **không bảo đảm** mọi channel option/behavior ở OS giống hệt nhau. Các tính năng như Unix domain sockets, native socket options hoặc một số cấu hình đặc thù có thể yêu cầu Channel class và option riêng.

### 9.1. Đổi transport không giải quyết blocking handler

Một `EpollEventLoopGroup` vẫn là nhóm EventLoop phục vụ nhiều Channel; nó không biến công việc đồng bộ thành bất đồng bộ. Nếu trong `channelRead()` có `Thread.sleep()`, chờ `Future.get()`, truy cập JDBC blocking hoặc phép tính CPU quá lâu, callback vẫn có thể giữ EventLoop thread và làm chậm Channel khác.

```text
Client A ─┐
Client B ─┼─> EventLoop ──> pipeline handler ──> xử lý I/O nhanh
Client C ─┘                      │
                                └── blocking call lâu
                                        │
                                 EventLoop bị giữ
                                        │
                                 B và C cũng bị trễ
```

Cần đưa tác vụ blocking/CPU dài sang executor nghiệp vụ có **giới hạn** hoặc dùng API non-blocking phù hợp, không thay transport rồi kỳ vọng hết nghẽn.

### 9.2. ByteBuf/reference counting không phụ thuộc họ transport

`ByteBuf` có thể được cấp phát ngoài heap hoặc trên heap tùy allocator/cấu hình. Những quy tắc sở hữu buffer vẫn phải tuân thủ:

- Tránh giữ tham chiếu `ByteBuf` inbound sau khi `SimpleChannelInboundHandler` đã tự giải phóng.
- Nếu chuyển buffer sang tác vụ bất đồng bộ hoặc giữ sau callback, xác định rõ `retain()`, `copy()` và `release()` trên mọi đường hoàn thành/lỗi/hủy.
- Nếu message đã được chuyển quyền sở hữu cho outbound pipeline, không giải phóng sớm.
- Thực hiện giới hạn frame và backpressure phù hợp để tránh queue/buffer tăng vô hạn.

Transport native không tự khắc phục leak hoặc double-release; ngược lại, leak trên vùng nhớ trực tiếp có thể khó phát hiện nếu chỉ quan sát heap.

## 10. Kiểm thử quyết định transport

### 10.1. Kiểm thử đúng tầng

**Unit test handler/codec:** Dùng `EmbeddedChannel` để đẩy inbound message, kiểm tra outbound message và giải phóng `ByteBuf` còn lại. `EmbeddedChannel` chủ yếu kiểm thử logic pipeline, **không đại diện cho việc epoll/kqueue/NIO hoạt động thật trên socket OS**.

**Integration test transport:** Dùng `Bootstrap`/`ServerBootstrap` đúng pair, bind loopback/cổng do hệ điều hành chọn khi thích hợp, thực hiện connect/read/write, xác nhận đóng kết nối, timeout, backpressure và lifecycle. Nếu có native transport, chỉ chạy ca tương ứng khi máy thử hỗ trợ và dependency có mặt.

Ví dụ kiểm tra khởi tạo:

```java
// Trên một nhánh cấu hình có module epoll:
if (Epoll.isAvailable()) {
    // Tạo EpollEventLoopGroup và Epoll...Channel,
    // bind/connect thật rồi kiểm thử trao đổi dữ liệu.
} else {
    // Ghi rõ lý do không chạy thử native;
    // bài test NIO riêng vẫn phải được thực hiện.
    System.out.println(Epoll.unavailabilityCause());
}
```

Đây là mã định hướng kiểm thử; không thay một phép thử socket đầy đủ.

### 10.2. Danh sách kiểm tra khi review cấu hình

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Group và server/client/datagram Channel có cùng họ transport? | Tránh lỗi register/bind/connect |
| Boss và worker có đăng ký đúng loại server/child Channel? | Tránh lỗi chỉ xuất hiện khi có client đầu tiên |
| Có kiểm tra `isAvailable()` và native dependency đúng OS/CPU? | Tránh chỉ chạy được trên máy tác giả |
| Cần fail fast hay fallback NIO khi native không khả dụng? | Giữ hành vi triển khai có thể dự đoán |
| Có `shutdownGracefully()` cho tất cả group đã tạo? | Tránh rò thread/tài nguyên I/O |
| Có bảo vệ EventLoop khỏi blocking task? | Giữ độ trễ cho nhiều Channel |
| Có kiểm soát buffer, frame, quota và timeout? | Tránh tài nguyên tăng không kiểm soát |
| Có test thực tế trên đúng transport dự kiến triển khai? | Phát hiện khác biệt môi trường hoặc native option |

## 11. Bài thực hành

**Bài 1 — Chọn cặp đúng.** Cho các cấu hình sau và chỉ ra dòng sai, lý do, cách sửa:

```java
// A — đúng
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(NioSocketChannel.class);

// B — sai
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(EpollSocketChannel.class);

// C — đúng trên môi trường kqueue hợp lệ
new Bootstrap()
    .group(new KQueueEventLoopGroup())
    .channel(KQueueDatagramChannel.class);
```

Đây là đoạn code dùng để phân tích; chương trình thực tế vẫn phải gắn handler, kết nối/bind, và shutdown group. Với C, class kqueue cần dependency và hệ điều hành tương ứng.

**Bài 2 — Chuyển TCP server.** Lấy pipeline echo trong phần 4, chuyển nhóm EventLoop và server Channel sang epoll trên Linux có dependency phù hợp. Trước khi bind, gọi `Epoll.isAvailable()`; khi không available, giải thích nguyên nhân và chuyển về cấu hình NIO tương ứng.

**Bài 3 — TCP client.** Viết client `Bootstrap` dùng `NioSocketChannel` gửi `ping\n` tới echo server. Thử thay thành `EpollSocketChannel` nhưng giữ `NioEventLoopGroup`, ghi nhận lỗi trên môi trường có đủ native dependency, rồi sửa bằng cặp transport đồng nhất.

**Bài 4 — UDP.** Chạy ví dụ UDP echo, gửi nhiều datagram với payload có độ dài khác nhau. Kiểm tra mỗi phản hồi giữ nguyên nội dung. Giải thích vì sao không có `accept()` hay `childHandler`.

**Bài 5 — Thiết kế factory.** Tạo `TransportConfig` trả về cùng lúc group factory, server/channel/datagram class theo NIO, epoll, kqueue. Nêu rõ cách giải quyết khi class native không có trong classpath và khi `isAvailable()` là false. Không dùng riêng cấu hình `eventLoopType` và `channelType` không được kiểm tra.

**Bài 6 — Đo trước khi tối ưu.** Trên cùng máy và cùng pipeline, đo NIO và native transport với workload hợp lệ: kết nối đồng thời, throughput, latency p50/p95/p99, CPU, memory và lỗi. Báo rõ phiên bản JVM/Netty, OS, kiến trúc, handler có blocking hay không; chỉ kết luận nếu dữ liệu đo hỗ trợ.

## 12. Tự kiểm tra

1. Vì sao `EpollEventLoopGroup` không phải cặp mặc định của `NioSocketChannel`?
2. `NioServerSocketChannel` và `NioSocketChannel` khác nhau ở vai trò gì?
3. Vì sao TCP client ở Windows dùng NIO vẫn kết nối được tới TCP server Linux dùng epoll?
4. UDP echo server phải dùng `Bootstrap` hay `ServerBootstrap`, và Channel class nào nếu transport là NIO?
5. Nếu class epoll đã có nhưng `Epoll.isAvailable()` trả false, nên kiểm tra gì trước?
6. Đổi từ NIO sang epoll có tự làm `Thread.sleep()` trong `channelRead()` trở nên an toàn không?
7. Vì sao `EmbeddedChannel` không đủ để kết luận native transport hoạt động trên production OS?
8. Ai chịu trách nhiệm giải phóng một `ByteBuf` sau khi chuyển nó vào outbound pipeline?

**Điểm phải nhớ:** với từng endpoint TCP/UDP trong Netty, lựa chọn transport luôn bao gồm **cả lớp quản lý I/O (`EventLoopGroup`) lẫn lớp Channel tương ứng**. NIO–NIO, epoll–epoll và kqueue–kqueue là các bộ ghép chuẩn; phần xử lý giao thức nằm ở pipeline, còn việc không chặn EventLoop và quản lý `ByteBuf` đúng vẫn là trách nhiệm của ứng dụng.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty — Native transports](https://netty.io/wiki/native-transports.html)
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 API — NioServerSocketChannel](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html)
- [Netty 4.1 API — Epoll](https://netty.io/4.1/api/io/netty/channel/epoll/Epoll.html)
- [Netty 4.1 API — KQueue](https://netty.io/4.1/api/io/netty/channel/kqueue/KQueue.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
