# Cấu hình socket theo phạm vi hỗ trợ của từng transport

> **Chương:** Transport  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, làm việc với EventLoop, Channel, pipeline handler, codec, TCP/UDP, ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel.

Khi chuyển một server Netty từ Java NIO sang Linux epoll hoặc macOS kqueue, chỉ thay lớp `Channel` và `EventLoop` vẫn chưa đủ. Các lựa chọn như `SO_BACKLOG`, `TCP_NODELAY`, `SO_REUSEPORT`, `TCP_CORK` hay `IP_MULTICAST_TTL` có **phạm vi áp dụng khác nhau**: có tùy chọn dành cho socket lắng nghe, có tùy chọn dành cho TCP connection, UDP socket hoặc riêng native transport. Một số tùy chọn có tên trong `ChannelOption` nhưng **không được mọi loại Channel hỗ trợ**.

Lựa chọn đúng cần trả lời đồng thời bốn câu hỏi: **Đang dùng TCP hay UDP? Đây là socket server, socket đã accept hay socket client? Đang dùng NIO, epoll, kqueue hay io_uring? Hệ điều hành và bản Netty chạy thực tế có hỗ trợ tính năng đó không?**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `ServerBootstrap.option(...)`, `ServerBootstrap.childOption(...)` và `Bootstrap.option(...)`.
2. Chọn các cấu hình socket TCP/UDP phù hợp với `Nio*Channel`, `Epoll*Channel`, `KQueue*Channel` và `IoUring*Channel`.
3. Hiểu chức năng và giới hạn của `SO_BACKLOG`, `SO_REUSEADDR`, `SO_REUSEPORT`, `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `AUTO_READ` và `WRITE_BUFFER_WATER_MARK`.
4. Sử dụng có điều kiện các tùy chọn native như `TCP_CORK`, `TCP_QUICKACK`, `TCP_NOPUSH` và tính năng `io_uring`.
5. Xác minh cấu hình đã áp dụng trên Channel và điều chỉnh theo kết quả kiểm thử, thay vì giả định mọi kernel hỗ trợ giống nhau.

## 2. Bốn lớp quyết định cấu hình

~~~mermaid
flowchart TD
    A["Yêu cầu ứng dụng"] --> B{"Giao thức?"}
    B -->|TCP| C["Listening socket / accepted child / client"]
    B -->|UDP| D["DatagramChannel"]
    C --> E{"Transport?"}
    D --> E
    E -->|Java NIO| F["Nio*Channel + JDK/OS socket options"]
    E -->|Linux epoll| G["Epoll*Channel + Linux native options"]
    E -->|BSD/macOS kqueue| H["KQueue*Channel + BSD native options"]
    E -->|Linux io_uring| I["IoUring*Channel + kernel/native features"]
    F --> J["Áp dụng đúng ChannelOption / ChannelConfig"]
    G --> J
    H --> J
    I --> J
    J --> K["Đọc lại cấu hình và kiểm thử hành vi"]
~~~

Một `ChannelOption<T>` là **khóa cấu hình có kiểu**; đối tượng quyết định nhận khóa đó là `ChannelConfig` thực tế của Channel. `ChannelOption.SO_KEEPALIVE` tồn tại trong API nhưng vô nghĩa đối với một listening socket chưa có kết nối TCP; ngược lại, `SO_BACKLOG` chỉ liên quan đến listening socket và không điều chỉnh hàng đợi ghi của client.

Phân biệt ba tầng dưới đây:

| Tầng | Ví dụ | Điều cần hiểu |
| --- | --- | --- |
| **Socket/kernel** | `SO_SNDBUF`, `SO_RCVBUF`, `TCP_NODELAY`, `SO_KEEPALIVE` | Cấu hình cơ chế TCP/IP và bộ đệm ở hệ điều hành. |
| **Netty Channel** | `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`, `CONNECT_TIMEOUT_MILLIS` | Cấu hình vòng đời I/O, hàng đợi Netty và cách gọi đọc/ghi. Không nhất thiết tương ứng trực tiếp với một `setsockopt`. |
| **Ứng dụng/protocol** | Kích thước frame, heartbeat, read timeout, TLS handshake timeout, queue nghiệp vụ | Phải cài bằng handler/codec/chính sách ứng dụng; không thể thay bằng một socket option. |

**Quy tắc quan trọng:** Tùy chọn được khai báo trong một class không có nghĩa **mọi** socket thuộc transport đó đều chấp nhận nó. Cần kiểm tra cả **loại Channel** và **hỗ trợ của kernel**.

## 3. Phân biệt option, childOption và Bootstrap

### TCP server: hai loại Channel khác nhau

Khi dùng `ServerBootstrap`, Netty quản lý **parent Channel** để `bind/listen/accept` và các **child Channel** được tạo sau mỗi lần accept:

~~~mermaid
flowchart LR
    SB["ServerBootstrap"] --> P["Parent: NioServerSocketChannel<br/>bind/listen/accept"]
    P --> C1["Child: NioSocketChannel<br/>TCP connection A"]
    P --> C2["Child: NioSocketChannel<br/>TCP connection B"]
    P --> C3["Child: NioSocketChannel<br/>TCP connection C"]
    O["option(...)"] -.-> P
    CO["childOption(...)"] -.-> C1
    CO -.-> C2
    CO -.-> C3
~~~

| Phương thức | Áp dụng | Ví dụ |
| --- | --- | --- |
| `ServerBootstrap.option(...)` | **Parent/listening Channel**, trước khi bind. | `SO_BACKLOG`, `SO_REUSEADDR`, `SO_RCVBUF`; một số native option dành cho socket listener. |
| `ServerBootstrap.childOption(...)` | **Mỗi TCP Channel được accept**. | `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`. |
| `Bootstrap.option(...)` | **Channel mà Bootstrap tạo ra**, ví dụ TCP client hay UDP socket. | TCP client: `CONNECT_TIMEOUT_MILLIS`, `TCP_NODELAY`. UDP: `SO_BROADCAST`, `SO_RCVBUF`. |

**Ví dụ lỗi phổ biến:**

~~~java
// Sai phạm vi: SO_BACKLOG thuộc listening socket, không phải TCP child.
server.childOption(ChannelOption.SO_BACKLOG, 512);

// Đúng: áp dụng trước khi parent bind.
server.option(ChannelOption.SO_BACKLOG, 512);

// TCP_NODELAY áp dụng cho từng kết nối được accept.
server.childOption(ChannelOption.TCP_NODELAY, true);
~~~

Khi option không phù hợp, Netty có thể báo cảnh báo rằng option không được hỗ trợ, bỏ qua hoặc gặp lỗi trong quá trình thiết lập tùy theo Channel/transport/bản Netty. **Không dựa vào việc chương trình không ném exception để kết luận option đã có hiệu lực.**

### TCP client

~~~java
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ClientInitializer());
~~~

Đây là đoạn cấu hình minh họa; `group` và `ClientInitializer` do ứng dụng cung cấp. `CONNECT_TIMEOUT_MILLIS` là timeout thiết lập kết nối do Netty theo dõi, **không phải** timeout nhận dữ liệu sau khi đã kết nối. Muốn kiểm soát đọc/ghi rảnh hoặc timeout nghiệp vụ, dùng các handler phù hợp như `ReadTimeoutHandler`, `IdleStateHandler` và cơ chế timeout của ứng dụng.

## 4. Ma trận các tùy chọn thông dụng theo loại socket

| Tùy chọn | TCP listener (parent) | TCP accepted/client | UDP socket | Ý nghĩa / giới hạn |
| --- | --- | --- | --- | --- |
| `SO_BACKLOG` | **Có** | Không | Không | Độ dài hàng chờ kết nối ở socket listen, chịu giới hạn kernel. Không phải số kết nối đồng thời tối đa. |
| `SO_REUSEADDR` | Có | Có thể áp dụng tùy socket/hệ điều hành | Có | Điều chỉnh quy tắc bind/reuse địa chỉ theo OS. **Không thay thế `SO_REUSEPORT`**. |
| `SO_REUSEPORT` | Có khi transport/OS hỗ trợ | Không phải lựa chọn mặc định cho socket kết nối | Có khi transport/OS hỗ trợ | Cho phép nhiều socket bind cùng address/port theo quy tắc OS. Kiểm tra native hoặc NIO/JDK cụ thể. |
| `SO_RCVBUF` | Có | Có | Có | Kích thước receive buffer của socket, kernel có thể điều chỉnh/giới hạn. |
| `SO_SNDBUF` | Không phải tùy chọn listen điển hình | Có | Có | Kích thước send buffer của socket; **khác** hàng đợi outbound của Netty. |
| `TCP_NODELAY` | Không | Có | Không | Tắt Nagle để giảm độ trễ của các ghi nhỏ; có thể tăng số segment. |
| `SO_KEEPALIVE` | Không | Có | Không | Bật cơ chế TCP keepalive của OS; không thay thế heartbeat nghiệp vụ. |
| `ALLOW_HALF_CLOSURE` | Không | Có | Không | Chính sách Netty khi peer đóng chiều gửi của TCP mà chiều còn lại vẫn cần hoạt động. |
| `CONNECT_TIMEOUT_MILLIS` | Không dùng cho việc accept | **TCP client trước connect** | Thường không phù hợp cho UDP không kết nối | Timeout của thao tác connect Netty, không phải read timeout. |
| `SO_BROADCAST` | Không | Không | Có | Cho phép gửi IPv4 broadcast; OS và mạng có thể hạn chế. |
| `IP_MULTICAST_TTL`, `IP_MULTICAST_IF`, `IP_MULTICAST_LOOP_DISABLED` | Không | Không | Có, khi stack hỗ trợ | Tùy chọn multicast; cần thao tác join/leave group riêng. |
| `AUTO_READ` | Có nhưng cần cân nhắc với accept | Có | Có | Netty tự tiếp tục đọc; tắt để điều tiết đầu vào. |
| `WRITE_BUFFER_WATER_MARK` | Ít ý nghĩa với listener | Có | Có với Channel có outbound buffer tương ứng | Ngưỡng phản ánh writable của **Netty outbound buffer**, không tự hạn chế mọi queue của ứng dụng. |

Các ô "Có" nghĩa là **đúng mục tiêu sử dụng**, không phải lời bảo đảm tính năng được tất cả phiên bản kernel, JDK và ChannelConfig hỗ trợ. Ví dụ `SO_REUSEADDR` trên TCP client tồn tại ở mức socket nhưng hiếm khi cần chỉnh; TCP listener và UDP bind mới là các tình huống điển hình.

### SO_BACKLOG không giới hạn kết nối đang hoạt động

~~~java
server.option(ChannelOption.SO_BACKLOG, 512);
~~~

Tùy chọn này ảnh hưởng đến hàng đợi kết nối chưa được accept, còn kết nối đã accept là các child Channel riêng. Giá trị hiệu lực có thể bị kernel giới hạn bởi thiết lập hệ thống (ví dụ `somaxconn` trên Linux). Nếu ứng dụng không xử lý `accept` kịp, tăng backlog có thể giúp hấp thụ một đợt kết nối ngắn, nhưng không giải quyết EventLoop bị chặn hoặc quá tải lâu dài.

### SO_REUSEADDR khác SO_REUSEPORT

- `SO_REUSEADDR` chủ yếu liên quan đến quy tắc bind và tái sử dụng địa chỉ khi socket được đóng/mở lại; hành vi phụ thuộc hệ điều hành.
- `SO_REUSEPORT` (khi được hỗ trợ) cho phép nhiều socket cùng bind địa chỉ/port theo các quy tắc của OS; được dùng trong một số kiến trúc nhiều listener để phân phối lưu lượng.
- Không bật `SO_REUSEPORT` mặc định chỉ vì muốn triển khai lại server nhanh. Cần xác minh cách kernel phân phối kết nối, quyền/process ownership và cơ chế giám sát nhiều socket.

## 5. Các transport trong Netty và khả năng hỗ trợ

| Transport | Nền tảng điển hình | TCP/UDP channels | Mở rộng option |
| --- | --- | --- | --- |
| **Java NIO** | JVM trên Windows, Linux, macOS và các OS được hỗ trợ | `NioServerSocketChannel`, `NioSocketChannel`, `NioDatagramChannel` | `ChannelOption` chung; `NioChannelOption.of(SocketOption)` nếu JDK/`NetworkChannel` thực tế hỗ trợ. |
| **epoll** | Linux, có JAR native đúng OS/CPU/libc | `EpollServerSocketChannel`, `EpollSocketChannel`, `EpollDatagramChannel` | `EpollChannelOption` / `UnixChannelOption`: ví dụ `SO_REUSEPORT`, `TCP_CORK`, `TCP_QUICKACK`, `TCP_KEEPIDLE`. |
| **kqueue** | macOS/BSD tương thích, có native JAR | `KQueueServerSocketChannel`, `KQueueSocketChannel`, `KQueueDatagramChannel` | `KQueueChannelOption` / `UnixChannelOption`: ví dụ `TCP_NOPUSH`, `SO_SNDLOWAT`, `SO_REUSEPORT` khi được OS hỗ trợ. |
| **io_uring** | Linux/kernel phù hợp, **Java 9+**, Netty **4.2** native transport | `IoUringServerSocketChannel`, `IoUringSocketChannel`, `IoUringDatagramChannel` | `IoUringChannelOption`: ví dụ write zero-copy threshold, buffer group, cùng các tùy chọn Linux được triển khai; không tương đương 1:1 với epoll. |

Netty 4.2 có API `MultiThreadIoEventLoopGroup` kết hợp `NioIoHandler`, `EpollIoHandler`, `KQueueIoHandler` hoặc `IoUringIoHandler`. Các class `NioEventLoopGroup` / `EpollEventLoopGroup` xuất hiện trong nhiều ví dụ Netty 4.1, nhưng với Netty 4.2 nên đối chiếu API hiện hành và khuyến nghị migration.

**Bộ ba phải khớp nhau:** **native library** + **IoHandler/EventLoopGroup** + **Channel class**. Không dùng `EpollServerSocketChannel` với NIO IoHandler rồi kỳ vọng nó tự chuyển qua NIO. Native transport có thể không khả dụng vì classifier CPU sai, libc không phù hợp, kernel/feature bị giới hạn trong container hoặc thư viện nạp thất bại.

### Kiểm tra khả dụng trước khi tạo Channel

~~~java
boolean linuxEpollReady = Epoll.isAvailable();
if (!linuxEpollReady) {
    System.err.println("epoll unavailable: " + Epoll.unavailabilityCause());
}

// Tương tự:
// KQueue.isAvailable(), KQueue.unavailabilityCause()
// IoUring.isAvailable(), IoUring.unavailabilityCause()  [Netty 4.2]
~~~

Việc có class `Epoll` trên classpath chỉ chứng minh dependency hiện diện, **không chứng minh** native transport đang dùng được. Cần kiểm tra trên chính OS/container được triển khai. Với io_uring, `IoUring.featureString()` giúp quan sát các tính năng khả dụng; không tự giả định mọi hệ thống Linux đều có zero-copy hoặc multishot giống nhau.

## 6. Ví dụ Netty 4.2: cấu hình TCP server bằng NIO

Ví dụ chạy trên Java 17 và Netty 4.2, dùng Java NIO làm transport để hoạt động đa nền tảng. Phần cấu hình socket nhắm đúng **parent** và **child**; handler đơn giản echo byte để quan sát hành vi:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class NioConfiguredTcpServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Parent: listener, đặt trước bind().
                .option(ChannelOption.SO_BACKLOG, 256)
                .option(ChannelOption.SO_REUSEADDR, true)

                // Child: áp dụng riêng cho mỗi TCP connection vừa accept.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.SO_RCVBUF, 64 * 1024)
                .childOption(ChannelOption.SO_SNDBUF, 64 * 1024)
                .childOption(ChannelOption.AUTO_READ, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Inbound tự release sau callback.
                                    // Outbound giữ thêm reference qua retain().
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("TCP listening on port 9000");
            server.closeFuture().sync(); // Chỉ chờ ở main thread.
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
~~~

**Quan sát quan trọng:**

- `SO_BACKLOG` thuộc parent; `TCP_NODELAY`/`SO_KEEPALIVE` thuộc child. Di chuyển một option sang sai phía có thể làm nó mất hiệu lực.
- Kích thước `SO_RCVBUF` và `SO_SNDBUF` là **đề nghị cho OS**: kernel có thể thay đổi hoặc giới hạn; sau bind/accept hãy đọc lại giá trị nếu cấu hình có ảnh hưởng đến hiệu năng.
- `WRITE_BUFFER_WATER_MARK` 32/64 KiB phản ánh lượng dữ liệu pending trong Netty: khi vượt high watermark, `Channel.isWritable()` có thể chuyển sang `false`; khi giảm xuống dưới low watermark, có thể trở lại `true`. Điều này **không làm kernel send buffer bằng 64 KiB**.
- Server echo raw `ByteBuf` là một **byte stream**, không có framing. Trong giao thức có thông điệp, phải thêm codec (ví dụ `LengthFieldBasedFrameDecoder`) trước handler nghiệp vụ.
- Handler sử dụng `SimpleChannelInboundHandler<ByteBuf>` có auto-release; `retain()` là cần thiết khi chuyển chính `msg` sang outbound. Việc không quản lý reference count đúng có thể gây leak hoặc `IllegalReferenceCountException`.

**Kiểm tra nhanh:** chạy server, dùng client TCP (ví dụ `nc 127.0.0.1 9000`) gửi một dòng và quan sát byte được echo. Không dùng việc echo thành công để kết luận các thiết lập kernel đạt đúng giá trị yêu cầu; phải xác minh readback và các thí nghiệm tải tương ứng.

## 7. Native-only options: Linux epoll

Linux epoll cung cấp các option không có trong `ChannelOption` chung hoặc không có semantics tương đương trên NIO:

| Option | Đặt cho Channel | Công dụng / chú ý |
| --- | --- | --- |
| `EpollChannelOption.SO_REUSEPORT` (kế thừa từ `UnixChannelOption`) | Thường là **parent/listener**, có thể dùng cho UDP socket tùy môi trường | Cho phép nhiều socket bind cùng port; phải áp dụng **trước bind**. |
| `EpollChannelOption.TCP_CORK` | TCP client/child | Hoãn phát một số segment nhỏ để gộp dữ liệu; tương tác với `TCP_NODELAY` và flush, phải đo độ trễ. |
| `EpollChannelOption.TCP_QUICKACK` | TCP client/child | Điều chỉnh chính sách ACK của Linux; kernel có thể thay đổi lại sau một số sự kiện. |
| `EpollChannelOption.TCP_KEEPIDLE`, `TCP_KEEPINTVL`, `TCP_KEEPCNT` | TCP client/child | Điều chỉnh keepalive Linux, chỉ có ý nghĩa khi `SO_KEEPALIVE` bật. |
| `EpollChannelOption.TCP_USER_TIMEOUT` | TCP client/child | Giới hạn thời gian dữ liệu chưa được xác nhận theo TCP/kernel; **không thay** deadline nghiệp vụ. |
| `EpollChannelOption.TCP_DEFER_ACCEPT` | Parent/listener | Tùy chọn Linux tác động cách accept kết nối đến khi có dữ liệu/điều kiện phù hợp. |
| `EpollChannelOption.UDP_GRO` và `MAX_DATAGRAM_PAYLOAD_SIZE` | UDP epoll khi tính năng có sẵn | Tối ưu thu datagram; cần xử lý đúng kích thước và khả năng gộp gói. |

Ví dụ chỉ bật một native option trên **Linux epoll**:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.epoll.EpollChannelOption;

ServerBootstrap linuxServer = new ServerBootstrap()
    .group(epollBoss, epollWorkers)
    .channel(EpollServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)
    .option(EpollChannelOption.SO_REUSEPORT, true) // Chỉ khi thực sự cần.
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(EpollChannelOption.TCP_KEEPIDLE, 60)
    .childHandler(childInitializer);
~~~

Đoạn mã sử dụng các biến đã được tạo ở nơi khác: `epollBoss` và `epollWorkers` là `MultiThreadIoEventLoopGroup` dùng `EpollIoHandler.newFactory()`, còn `childInitializer` là `ChannelInitializer` của ứng dụng. Cần dependency native epoll với classifier đúng Linux/CPU và kiểm tra `Epoll.isAvailable()` **trước** khi chọn nhánh. `SO_REUSEPORT` chỉ giúp nhiều listener phối hợp bind port khi điều kiện OS cho phép; một listener đơn lẻ thường không cần nó.

**Không đồng nhất mọi option với các flags trong Linux `man 7 tcp`.** Netty có thể triển khai một tập con khác nhau giữa các phiên bản, và một số flag như `EPOLL_MODE` trong Netty 4.2 đã deprecated/no-op theo Javadoc. Luôn kiểm tra class `EpollChannelOption` thực tế đang đóng gói.

## 8. Native-only options: macOS/BSD kqueue

Với kqueue, cách chọn Channel và EventLoop tương tự nhưng **không dùng `EpollChannelOption`**:

~~~java
// Giả định KQueue.isAvailable() == true và đã tạo nhóm event loop kqueue.
ServerBootstrap macServer = new ServerBootstrap()
    .group(kqueueBoss, kqueueWorkers)
    .channel(KQueueServerSocketChannel.class)
    .option(ChannelOption.SO_REUSEADDR, true)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childHandler(childInitializer);
~~~

`kqueueBoss`/`kqueueWorkers` phải sử dụng `KQueueIoHandler.newFactory()`. Khi thật sự cần và được kernel hỗ trợ, kqueue có các thiết lập như `KQueueChannelOption.TCP_NOPUSH`, `SO_SNDLOWAT`, `SO_ACCEPTFILTER` và `SO_REUSEPORT` từ `UnixChannelOption`. `TCP_NOPUSH` tương tự ý tưởng gộp gói nhưng không nên giả định semantics trùng hoàn toàn `TCP_CORK` trên Linux.

Nếu một tùy chọn chỉ có epoll mà không có kqueue, hãy thiết kế **profile cấu hình theo transport** thay vì cố thêm cùng option vào mọi pipeline. Việc cùng tên `SO_REUSEPORT` không có nghĩa quy tắc chia kết nối của Linux và macOS giống nhau; phải kiểm thử hành vi trên chính nền tảng triển khai.

## 9. io_uring trên Netty 4.2: kiểm tra tính năng trước khi dùng

`netty-transport-native-io_uring` là native transport chính thức của **Netty 4.2**; không dùng lại class `IOUring*` thuộc incubator ở các bản cũ. Nó yêu cầu **Java 9+**, Linux/kernel có io_uring và thư viện native phù hợp. Chọn:

~~~java
// Khi IoUring.isAvailable() đã được xác nhận:
EventLoopGroup uringGroup = new MultiThreadIoEventLoopGroup(
    IoUringIoHandler.newFactory());

// TCP client:  IoUringSocketChannel.class
// TCP server:  IoUringServerSocketChannel.class
// UDP:         IoUringDatagramChannel.class
~~~

Các tùy chọn riêng có thể gồm `IoUringChannelOption.IO_URING_WRITE_ZERO_COPY_THRESHOLD` hoặc `IO_URING_BUFFER_GROUP_ID`. Chúng liên quan trực tiếp đến cách io_uring sử dụng buffer/zero-copy, có yêu cầu tính năng kernel và cơ chế quản lý buffer tương ứng. **Không đặt giá trị chỉ vì thấy tên option trong Javadoc**; cần chứng minh ứng dụng có benefit và xử lý đúng fallback khi kernel không hỗ trợ.

`IoUring.featureString()` có thể cung cấp thông tin các feature được transport phát hiện. Kiểm tra `IoUring.isAvailable()`, `unavailabilityCause()`, kernel/container và tùy chọn thực được ChannelConfig chấp nhận; không suy rằng mọi máy Linux đều hỗ trợ cùng một tập option với epoll.

## 10. NIO và SocketOption của JDK

Netty NIO có `NioChannelOption.of(SocketOption)` để ánh xạ một số tùy chọn `java.net.SocketOption` mà Java NIO channel hỗ trợ:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.nio.NioChannelOption;
import java.net.StandardSocketOptions;

ChannelOption<Boolean> jdkReusePort =
    NioChannelOption.of(StandardSocketOptions.SO_REUSEPORT);

// Chỉ áp dụng trên NIO Channel và JDK/OS thực sự hỗ trợ.
// Ví dụ listening socket; phải cấu hình trước bind:
ServerBootstrap nioServer = new ServerBootstrap()
    .group(nioBoss, nioWorkers)
    .channel(NioServerSocketChannel.class)
    .option(jdkReusePort, true)
    .childHandler(childInitializer);
~~~

Vì `StandardSocketOptions.SO_REUSEPORT` không bảo đảm có hiệu lực trên mọi nền tảng/JDK, đây là **ví dụ có điều kiện**, không phải cấu hình portable. Nếu không bắt buộc phải dùng SO_REUSEPORT, có thể giữ NIO profile đơn giản với các option chung. Khi áp dụng tùy chọn qua JDK, phạm vi hỗ trợ cuối cùng vẫn do `NetworkChannel.supportedOptions()` và hệ điều hành quyết định.

Đừng dùng tên class làm điều kiện duy nhất. **Quy tắc đủ chặt** là: type Channel phù hợp + option được config chấp nhận + kernel/JDK thực tế hỗ trợ + hành vi ứng dụng được kiểm thử.

## 11. UDP: cấu hình datagram khác TCP stream

UDP không có `ServerSocketChannel.accept()`, không có Nagle và không có TCP keepalive. Netty sử dụng một `DatagramChannel` để bind cổng nhận/gửi datagram. Mỗi inbound `DatagramPacket` mang nội dung và địa chỉ peer; ứng dụng cần xử lý timeout, retry, reorder hoặc mất gói theo giao thức riêng.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class NioUdpEcho {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .option(ChannelOption.SO_REUSEADDR, true)
                .option(ChannelOption.SO_BROADCAST, false)
                .option(ChannelOption.SO_RCVBUF, 256 * 1024)
                .option(ChannelOption.SO_SNDBUF, 256 * 1024)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx, DatagramPacket packet) {
                        // packet sẽ auto-release sau callback.
                        // Retain content để chuyển ownership cho outbound.
                        ByteBuf response = packet.content().retain();
                        ctx.writeAndFlush(
                            new DatagramPacket(response, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        cause.printStackTrace();
                    }
                });

            Channel channel = bootstrap.bind(9002).sync().channel();
            System.out.println("UDP listening on port 9002");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
~~~

**Ý nghĩa:**

- `SO_BROADCAST` chỉ cần bật khi ứng dụng **gửi broadcast** và mạng cho phép; UDP unicast thông thường không cần.
- `SO_RCVBUF` quyết định một phần khả năng kernel giữ datagram khi ứng dụng chưa đọc kịp, **không** quyết định giới hạn kích thước bản tin nghiệp vụ.
- Datagrams giữ **ranh giới gói** khác TCP. Datagram quá lớn có thể bị phân mảnh ở IP hoặc bị cắt/bỏ tùy cấu hình nhận; nên kiểm thử MTU, kích thước payload và chính sách xử lý mất gói.
- `SO_KEEPALIVE`, `TCP_NODELAY`, `SO_BACKLOG` và `TCP_FASTOPEN` là khái niệm TCP, không phải tùy chọn UDP.
- Nếu dùng multicast, cần chọn interface/multicast TTL, có thể bật/ tắt loopback theo yêu cầu, và **join/leave group** thông qua API `DatagramChannel`; việc chỉ đặt `IP_MULTICAST_IF` không tự gia nhập nhóm.

### UDP multicast và native UDP

Đối với multicast, kiểm tra `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP_DISABLED` và `DatagramChannel.joinGroup(...)` trên transport cụ thể. Nếu chuyển sang epoll/kqueue/io_uring, phải kiểm tra chức năng **multicast, broadcast, datagram size, GRO/GSO** của chính transport; không mặc định rằng tính năng tồn tại trong NIO là có cùng behavior và API trên native transport.

## 12. Phân biệt buffer kernel, buffer Netty và backpressure

Ba lớp buffer thường bị nhầm:

~~~text
Ứng dụng / codec / queue nghiệp vụ
                |
                v
Netty outbound buffer
  -> WRITE_BUFFER_WATER_MARK / Channel.isWritable()
                |
                v
Kernel socket send buffer
  -> SO_SNDBUF
                |
                v
Network / peer

Chiều nhận: Network -> SO_RCVBUF (kernel) -> ByteBuf Netty
           -> decoder/pipeline -> ứng dụng
~~~

| Cấu hình | Điều khiển | Không điều khiển |
| --- | --- | --- |
| `SO_SNDBUF` | Dung lượng send buffer tại socket theo quy tắc OS. | Tổng số byte ứng dụng tự giữ trong các queue, tốc độ peer xử lý. |
| `SO_RCVBUF` | Receive buffer tại socket; có thể bị kernel giới hạn hoặc điều chỉnh. | Giới hạn frame của decoder, bộ nhớ mà handler giữ lại. |
| `WRITE_BUFFER_WATER_MARK` | Các mốc high/low đánh dấu writable của Netty Channel. | Dung lượng kernel TCP buffer, toàn bộ queue bên ngoài Netty. |
| `AUTO_READ` | Netty tự gọi đọc khi sẵn sàng; có thể tạm dừng đầu vào. | Các byte đã tới socket trước khi tắt đọc, dữ liệu peer đã gửi. |

Ví dụ handler điều tiết đọc theo khả năng ghi:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWrite = ctx.channel().isWritable();
    ctx.channel().config().setAutoRead(canWrite);
    ctx.fireChannelWritabilityChanged();
}
~~~

Đây là một **chính sách mẫu có giới hạn**: nếu giao thức yêu cầu vẫn nhận ACK/control message để thoát nghẽn, tắt toàn bộ đọc có thể gây deadlock tầng ứng dụng. Hệ thống production thường đặt high/low thresholds rõ ràng, giới hạn queue nghiệp vụ, timeouts và một chính sách ưu tiên control frames. Cần kiểm tra trường hợp Channel đóng khi đang tắt `AUTO_READ`.

`WRITE_SPIN_COUNT` chỉ ảnh hưởng số vòng thử write trước khi Netty tiếp tục cơ chế I/O của transport; tăng nó không có nghĩa throughput luôn tăng. Phải đo CPU, latency và fairness giữa các Channel trước khi tuning.

## 13. TCP_NODELAY, TLS và các thiết lập timeout

### TCP_NODELAY khi nào phù hợp?

`TCP_NODELAY=true` vô hiệu hóa thuật toán Nagle, thường phù hợp với request/response nhỏ, tương tác thời gian thực và các giao thức cần latency thấp. Đổi lại, mạng có thể phải truyền nhiều TCP segment nhỏ hơn. Với bulk transfer hoặc batching, hãy benchmark thay vì bật/tắt theo cảm tính.

**`TCP_CORK`/`TCP_NOPUSH` là tối ưu riêng native/OS**, có thể ảnh hưởng cách gộp hoặc trì hoãn gửi segment. Chúng không thay thế `flush()` của Netty và phải xem xét cùng `TCP_NODELAY`. Không nên bật nhiều tùy chọn xung đột/chồng lấn nếu chưa hiểu ngữ nghĩa của hệ điều hành.

### Keepalive, idle timeout và TLS khác nhau

| Mục tiêu | Cơ chế |
| --- | --- |
| Phát hiện TCP peer không còn phản hồi ở mức kernel | `SO_KEEPALIVE`, kết hợp các ngưỡng cụ thể của OS nếu cần. |
| Đóng kết nối ứng dụng không gửi/nhận dữ liệu trong khoảng thời gian quy định | `IdleStateHandler`/`ReadTimeoutHandler` và logic ứng dụng. |
| Tránh TCP connect bị kéo dài | `CONNECT_TIMEOUT_MILLIS` ở client. |
| Giới hạn TLS handshake | `SslHandler.setHandshakeTimeoutMillis(...)` hoặc cách cấu hình TLS handler tương đương. |
| Kiểm tra chứng chỉ, SNI, ALPN và giao thức bảo mật | `SslContext`, `SslHandler` và cấu hình TLS/JDK/native provider. |

Các cấu hình TLS nằm trên **pipeline/security layer**, không thay thành TCP socket options. Khi đổi transport, một `SslHandler` vẫn yêu cầu kiểm thử handshake, cipher, hostname verification và ALPN; native epoll không tự biến TCP socket thành TLS socket.

## 14. Xác minh một option thực sự được áp dụng

Sau khi Channel đã được tạo, có thể đọc option bằng `Channel.config()`:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;

static void logTcpOptions(Channel ch) {
    Integer sndBuf = ch.config().getOption(ChannelOption.SO_SNDBUF);
    Integer rcvBuf = ch.config().getOption(ChannelOption.SO_RCVBUF);
    Boolean noDelay = ch.config().getOption(ChannelOption.TCP_NODELAY);

    System.out.println("channel = " + ch.getClass().getSimpleName());
    System.out.println("SO_SNDBUF = " + sndBuf);
    System.out.println("SO_RCVBUF = " + rcvBuf);
    System.out.println("TCP_NODELAY = " + noDelay);
}
~~~

Hàm chỉ có ý nghĩa với **TCP child/client Channel**; trên listener hoặc UDP, một số giá trị có thể là `null` vì không được hỗ trợ. Không ép kiểu hoặc dùng chúng như chắc chắn khác null.

Ở code tạo Channel hoặc trong handler kiểm soát riêng:

~~~java
boolean accepted = ch.config().setOption(ChannelOption.AUTO_READ, false);
if (!accepted) {
    throw new IllegalStateException("Channel không hỗ trợ AUTO_READ");
}
Boolean actual = ch.config().getOption(ChannelOption.AUTO_READ);
if (!Boolean.FALSE.equals(actual)) {
    throw new IllegalStateException("AUTO_READ không đạt giá trị yêu cầu");
}
~~~

`ChannelConfig.setOption(...)` trả `boolean` để cho biết config có tiếp nhận option hay không. **Nhưng readback bằng giá trị mong muốn cũng chưa đủ để xác nhận hiệu năng và hành vi kernel**: một vài setting có điều kiện hệ điều hành, phải đặt trước bind, hoặc bị kernel giới hạn/điều chỉnh. Các setting như `TCP_FASTOPEN` phải được kiểm thử trên kết nối thật với cấu hình server/client tương ứng.

### Quy trình kiểm tra có thể lặp lại

1. **Nhận diện Channel:** log class thực tế (NIO/epoll/kqueue/io_uring), version Netty, Java và kernel/OS/kiến trúc.
2. **Kiểm tra availability:** native `isAvailable()` và nguyên nhân nếu `false`; xác minh dependencies/classifier khớp môi trường.
3. **Đặt đúng thời điểm:** listener options trước `bind()`; TCP client options trước `connect()`; child options lúc accepted Channel được tạo.
4. **Đọc lại:** gọi `Channel.config().getOption(...)` ở đúng parent/child/client; ghi giá trị hiệu lực, không suy từ file cấu hình.
5. **Đo hành vi:** thử restart/bind, kết nối đồng thời, timeout, TCP small writes, UDP drops, TLS handshake và queue growth.
6. **Kiểm tra fallback:** transport native không khả dụng thì chọn NIO **cùng nhóm EventLoop và Channel tương ứng**, đồng thời bỏ native-only options.

**Trên Linux**, có thể bổ sung `ss -tin`/`ss -lun` và các công cụ quan sát kernel để đối chiếu trạng thái TCP/UDP. Trên Windows/macOS dùng công cụ mạng tương đương. Đây là phép xác minh vận hành, không phải thay thế readback Netty.

## 15. Thiết kế profile cấu hình theo transport

Thay vì rải điều kiện OS trong nhiều lớp bootstrap, có thể gom lựa chọn vào một profile:

~~~text
TCP_PORTABLE_NIO:
  parent: SO_BACKLOG, SO_REUSEADDR
  child:  TCP_NODELAY, SO_KEEPALIVE, WRITE_BUFFER_WATER_MARK

TCP_LINUX_EPOLL:
  base:   TCP_PORTABLE_NIO tương thích về mục tiêu
  extra:  SO_REUSEPORT (chỉ khi cần nhiều listener)
          TCP_KEEPIDLE/TCP_KEEPINTVL/TCP_KEEPCNT (khi SO_KEEPALIVE=true)

TCP_MACOS_KQUEUE:
  base:   TCP_PORTABLE_NIO tương thích về mục tiêu
  extra:  TCP_NOPUSH (chỉ khi đã kiểm chứng)

TCP_LINUX_IO_URING:
  base:   TCP_PORTABLE_NIO tương thích về mục tiêu
  extra:  tính năng io_uring chỉ khi feature check đạt

UDP_PORTABLE:
  socket: SO_REUSEADDR, SO_RCVBUF, SO_SNDBUF
  extra:  SO_BROADCAST hoặc MULTICAST chỉ theo giao thức cần dùng
~~~

**Profile là chính sách**, không có nghĩa cứ bê nguyên object `ChannelOption` của epoll sang NIO hoặc io_uring. Cần một hàm xây dựng `Bootstrap/ServerBootstrap` tương ứng để chọn IoHandler/Channel và chỉ thêm những option mà config đó hỗ trợ.

### Pseudocode cho chiến lược fallback

~~~java
// Ví dụ ý tưởng chọn transport cho TCP server Netty 4.2.
// Phần khởi tạo boss/workers và cleanup được triển khai ở ứng dụng thật.
if (preferEpoll && Epoll.isAvailable()) {
    boss = new MultiThreadIoEventLoopGroup(1, EpollIoHandler.newFactory());
    workers = new MultiThreadIoEventLoopGroup(EpollIoHandler.newFactory());
    serverChannelClass = EpollServerSocketChannel.class;
    // Chỉ ở nhánh này mới thêm EpollChannelOption.*
} else {
    boss = new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
    workers = new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());
    serverChannelClass = NioServerSocketChannel.class;
    // Chỉ dùng các option portable mà NIO ChannelConfig hỗ trợ.
}
~~~

Khi dùng nhiều transport trong cùng tiến trình, cũng có thể có nhiều nhóm EventLoop khác nhau, nhưng phải thiết kế rõ ownership và đóng đúng từng nhóm lúc shutdown. Không giữ ngầm một biến `Channel` dùng cho transport cũ sau khi fallback.

## 16. Lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Cảnh báo option không hỗ trợ, cấu hình không có hiệu lực | Đặt option sai parent/child hoặc transport/ChannelConfig không nhận. | Kiểm tra `ServerBootstrap.option` vs `childOption`, đọc lại bằng `getOption`. |
| `SO_BACKLOG=1024` nhưng vẫn từ chối kết nối khi tăng tải | Kernel giới hạn backlog, listener không accept kịp, EventLoop bị chặn hoặc tài nguyên cạn. | Kiểm tra accept rate, OS limits, thời gian callback và tải thực. |
| Hai tiến trình không bind được cùng port dù đã `SO_REUSEADDR=true` | Nhầm `SO_REUSEADDR` với `SO_REUSEPORT` hoặc OS không hỗ trợ. | Dùng đúng socket/transport/OS, chỉ cấu hình `SO_REUSEPORT` khi có chủ đích. |
| `UnsatisfiedLinkError` hoặc native `isAvailable()==false` | Sai classifier/CPU, thiếu glibc, không phù hợp kernel hoặc library native. | Kiểm tra nguyên nhân, image đích và thử fallback NIO. |
| `TCP_NODELAY` có trên UDP config nhưng không có tác dụng | TCP-only option được áp cho `DatagramChannel`. | Gỡ option; dùng các UDP options cần thiết. |
| Client idle bị disconnect dù `SO_KEEPALIVE=true` | Keepalive kernel có thời gian mặc định khác yêu cầu, proxy hoặc application timeout. | Dùng heartbeat/idle policy rõ ràng, đối chiếu cấu hình OS. |
| Outbound queue tăng vô hạn dù `SO_SNDBUF` lớn | Bên nhận chậm, thiếu ứng dụng backpressure, producer phát nhanh hơn khả năng gửi. | Theo dõi `isWritable()`, watermarks, giới hạn queue nghiệp vụ. |
| UDP mất gói khi tải cao | Receive buffer nhỏ, ứng dụng đọc chậm, datagram size/MTU hoặc OS drop. | Đo OS UDP drops, kiểm tra `SO_RCVBUF` và tốc độ EventLoop. |
| Chỉ lỗi khi chuyển NIO → epoll | Channel class/IoHandler không cùng transport; native-only option khác semantics. | Kiểm tra cả ba: native JAR, group/IoHandler và Channel; test trên Linux thật. |
| Bật `TCP_CORK` rồi latency tăng | Gộp segment trì hoãn phát hoặc tương tác không mong muốn với Nagle/flush. | Thử từng thay đổi một, đo latency/throughput theo workload. |
| TLS handshake lỗi sau chuyển transport | Cấu hình pipeline, certificate, SNI hoặc ALPN khác runtime. | Kiểm tra `SslHandler`, TLS provider và integration test; socket option không giải quyết TLS. |

## 17. Tình huống thực hành

**Tình huống A — TCP gateway đa nền tảng.** Dịch vụ phát triển trên Windows và deploy Linux. Chọn NIO làm baseline, cấu hình `SO_BACKLOG` cho listener, `TCP_NODELAY`/`SO_KEEPALIVE` cho accepted channels, `WRITE_BUFFER_WATER_MARK` cho backpressure. Sau khi có benchmark, thêm profile epoll dành riêng Linux và bảo đảm fallback không chứa bất kỳ `EpollChannelOption` nào.

**Tình huống B — nhiều TCP listener Linux cùng một cổng.** Cần xác minh OS cho phép `SO_REUSEPORT` và cách kernel phân phối accept. Chỉ đặt option trên **parent `EpollServerSocketChannel`** trước bind; đo sự phân phối, session stickiness và cơ chế shutdown/rolling deploy.

**Tình huống C — UDP telemetry bị drop khi burst.** Kiểm tra `SO_RCVBUF`, giới hạn datagram, tốc độ đọc và xử lý trong EventLoop. Đưa xử lý nặng sang executor phù hợp nhưng phải đặt giới hạn hàng đợi; tăng kernel receive buffer đơn thuần chỉ làm chậm thời điểm phát sinh drop khi tốc độ nhận luôn vượt tốc độ xử lý.

**Tình huống D — Java 17/Linux thử io_uring.** Trước khi chuyển, xác minh Netty 4.2, `IoUring.isAvailable()`, khả năng của kernel/container và những IO_URING options dự kiến. Đo end-to-end latency, CPU, p99 và memory theo cùng workload; sẵn sàng quay về NIO hoặc epoll bằng profile phù hợp nếu việc triển khai không đạt điều kiện.

### Bài tập

1. **Phân loại option:** lập bảng parent/child/client/UDP cho `SO_BACKLOG`, `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_BROADCAST`, `AUTO_READ`, `SO_RCVBUF`, `SO_REUSEPORT` và giải thích ít nhất hai option không thể áp dụng ở nơi sai.
2. **Readback:** sửa `NioConfiguredTcpServer` để log `SO_RCVBUF` và `TCP_NODELAY` từ **accepted Channel**. So sánh cấu hình yêu cầu với giá trị đọc lại trên Windows/Linux/macOS nếu có môi trường.
3. **Khả dụng native:** trên Linux, kiểm tra `Epoll.isAvailable()` và `unavailabilityCause()`. Dùng hai cấu hình bootstrap NIO/epoll đúng cặp IoHandler/Channel, không thêm native option vào nhánh NIO.
4. **UDP:** chạy `NioUdpEcho` và kiểm tra cùng payload được echo, sau đó gửi datagram lớn để quan sát giới hạn payload, lỗi hoặc mất gói của môi trường.
5. **Backpressure:** đặt write-buffer watermarks nhỏ, tạo client đọc chậm và quan sát `channelWritabilityChanged()`; giải thích tại sao tăng `SO_SNDBUF` không thể thay cho giới hạn hàng đợi ứng dụng.

### Câu hỏi kiểm tra

1. **Vì sao `ServerBootstrap.option(TCP_NODELAY, true)` thường không đúng?** Vì option áp cho parent listening Channel, trong khi `TCP_NODELAY` là thuộc tính của TCP connection; dùng `childOption`.
2. **`SO_REUSEADDR` có bảo đảm chạy nhiều TCP listener cùng cổng không?** Không; cần `SO_REUSEPORT` và OS/transport phù hợp nếu thiết kế yêu cầu nhiều listener.
3. **`WRITE_BUFFER_WATER_MARK` có làm giới hạn kernel `SO_SNDBUF` không?** Không; nó phản ánh lượng byte pending ở outbound buffer Netty và phải kết hợp backpressure.
4. **Tại sao `Epoll.isAvailable()` quan trọng?** Vì dependency hiện diện chưa chứng minh native library/kernel/container có thể sử dụng epoll.
5. **Đặt một tùy chọn io_uring lên Channel epoll có đúng không?** Không; phải dùng đúng ChannelConfig và tính năng tương ứng với io_uring.
6. **Muốn UDP multicast chỉ cần `IP_MULTICAST_IF` là đủ?** Không; còn cần cấu hình địa chỉ/interface theo giao thức và thực hiện `joinGroup(...)` trên Channel hỗ trợ.
7. **`SO_KEEPALIVE` có thay thế ứng dụng ping/pong không?** Không; nó là TCP keepalive của OS với ngưỡng thời gian khác chính sách ứng dụng.

**Tiêu chí hoàn thành:** Bạn chọn được bộ **giao thức + Channel + IoHandler/EventLoopGroup + ChannelOption + OS/kernel**, giải thích đúng phạm vi parent/child/client/UDP, đọc lại option sau tạo Channel, và có ít nhất một phép kiểm thử thực tế xác nhận hành vi thay vì dựa vào file cấu hình.

## 18. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html), [`ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html): các khóa cấu hình và điều kiện hỗ trợ theo ChannelConfig.
- [Netty 4.2 — `ServerBootstrap`](https://netty.io/4.2/api/io/netty/bootstrap/ServerBootstrap.html): `option` cho parent, `childOption` cho accepted Channel.
- [Netty 4.2 — `EpollChannelOption`](https://netty.io/4.2/api/io/netty/channel/epoll/EpollChannelOption.html), [`KQueueChannelOption`](https://netty.io/4.2/api/io/netty/channel/kqueue/KQueueChannelOption.html), [`IoUringChannelOption`](https://netty.io/4.2/api/io/netty/channel/uring/IoUringChannelOption.html).
- [Netty 4.2 — `NioChannelOption`](https://netty.io/4.2/api/io/netty/channel/socket/nio/NioChannelOption.html) và [`DatagramChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/DatagramChannelConfig.html).
- [Netty — Native Transports](https://netty.io/wiki/native-transports.html): dependency/classifier cho các nền tảng; [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): io_uring và thay đổi API.
- [Linux `socket(7)`](https://man7.org/linux/man-pages/man7/socket.7.html), [`tcp(7)`](https://man7.org/linux/man-pages/man7/tcp.7.html), [`udp(7)`](https://man7.org/linux/man-pages/man7/udp.7.html): semantics kernel của các socket options trên Linux.

> **Nguyên tắc dùng lâu dài:** Trước khi thay transport hoặc nâng Netty, đọc Javadoc của **bản đang dùng**, kiểm tra class ChannelConfig thực tế, thử trên OS đích và đo lại kết quả. Chỉ điều chỉnh socket options khi hiểu chức năng, thời điểm áp dụng và ảnh hưởng đến tính đúng đắn của ứng dụng.
