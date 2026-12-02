# SO_BACKLOG, bộ đệm socket và giới hạn hệ điều hành trong Netty

## 1. Mục tiêu và bối cảnh

Trong dịch vụ TCP sử dụng Netty, một server có thể bị timeout kết nối dù pipeline vẫn xử lý tốt các client đang hoạt động. Nguyên nhân có thể ở hàng đợi TCP của kernel, tốc độ `accept()`, bộ đệm socket, giới hạn file descriptor (FD), bộ nhớ, hoặc cổng nguồn của phía client.

Bài thuộc chương **Hiệu năng** trong module `RUNTIME_NETWORK_ENGINE_NETTY`, tập trung vào:

1. **`SO_BACKLOG`:** số kết nối đã hoàn tất bắt tay TCP nhưng đang chờ ứng dụng nhận bằng `accept()`.
2. **`SO_RCVBUF` và `SO_SNDBUF`:** bộ đệm nhận/gửi của TCP do hệ điều hành quản lý.
3. **Giới hạn hệ điều hành:** kernel listen queues, FD, TCP memory, ephemeral ports và giới hạn process/container.
4. **Mối liên hệ với Netty:** parent/child channel, `EventLoop`, `ByteBuf`, write buffer watermark và backpressure.

Mục tiêu cuối cùng là biết **đo đúng tầng, chỉnh đúng tùy chọn và kiểm chứng tác động**. Backlog không phải giới hạn số client đang mở; socket buffer không đồng nghĩa với bộ đệm `ByteBuf` của Netty.

## 2. SO_BACKLOG và hàng đợi kết nối của kernel

### 2.1. Hai hàng đợi trên đường thiết lập TCP

```mermaid
flowchart LR
    C[Client connect] --> S[SYN đến TCP stack]
    S --> H[SYN queue: handshake chưa xong]
    H --> Q[Accept queue: TCP đã established]
    Q --> A[Boss EventLoop gọi accept]
    A --> N[Child SocketChannel]
    N --> P[Worker EventLoop và pipeline]
```

Trên Linux hiện đại, tham số `backlog` của `listen()` kiểm soát hàng đợi những socket **đã hoàn tất TCP handshake nhưng chưa được `accept()`**. Yêu cầu bắt tay chưa hoàn tất được xử lý qua cơ chế SYN queue riêng.

| Thành phần | Chứa gì? | Thông số liên quan (Linux) | Dấu hiệu nghẽn |
|---|---|---|---|
| SYN queue | Yêu cầu TCP chưa hoàn thành handshake | `net.ipv4.tcp_max_syn_backlog`; SYN cookies | Retransmission, SYN drops/cookies tùy trạng thái |
| Accept queue | TCP đã established, chờ ứng dụng accept | `listen(backlog)` và `net.core.somaxconn` | Queue gần đầy, overflow/drop, client timeout |
| Child channel | Socket đã được Netty accept và xử lý | FD, CPU, memory, giới hạn ứng dụng | Chậm đọc/ghi, backpressure, hết tài nguyên |

Một server có backlog 512 **vẫn có thể giữ 50.000 kết nối đã accept** nếu có đủ tài nguyên. Ngược lại, backlog lớn không bảo đảm accept nhanh nếu boss `EventLoop` bị chặn.

### 2.2. Đặt SO_BACKLOG đúng vị trí trong Netty

Với `ServerBootstrap` trong Netty 4.x, backlog là tùy chọn của **parent listening channel**:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 1024)
    .childHandler(childInitializer);

ChannelFuture bound = server.bind(8080).sync();
```

Đoạn trích giả định `bossGroup`, `workerGroup` và `childInitializer` đã được tạo trong ứng dụng.

- `option(ChannelOption.SO_BACKLOG, ...)`: áp dụng cho socket lắng nghe khi `bind/listen`.
- `childHandler(...)`: cấu hình pipeline của từng socket client được chấp nhận.
- `childOption(...)`: dành cho các socket con; **không dùng `childOption(SO_BACKLOG)`** vì child không sở hữu accept queue.
- Khi `bind()` hoàn tất thành công, server mới ở trạng thái lắng nghe. Giá trị backlog yêu cầu còn chịu ràng buộc của OS.

Trên Linux, kernel giới hạn backlog yêu cầu bằng `net.core.somaxconn`. Mô hình hữu ích để đọc cấu hình:

```text
backlog_hieu_luc ~ min(SO_BACKLOG_yeu_cau, somaxconn)
```

Đây là ước lượng giới hạn, không phải phép đo chính xác từng slot hay hành vi tại từng phiên bản kernel. Ví dụ, `SO_BACKLOG=2048` với `somaxconn=256` sẽ không tạo hàng đợi accept 2048 slot chỉ vì Netty yêu cầu 2048.

### 2.3. Backlog có ích trong hoàn cảnh nào?

Backlog cho phép kernel giữ một lượng kết nối đã hoàn tất handshake trong **đợt tăng đột biến** để Netty accept dần. Nếu có 2.000 kết nối mới/giây trong 0,25 giây mà boss tạm thời không accept kịp, có thể có khoảng 500 kết nối cần xếp hàng. Ước tính này chỉ giúp xác định mức thử nghiệm ban đầu: tốc độ accept, diễn tiến handshake và profile lưu lượng thực tế mới quyết định mức cần thiết.

Nếu tốc độ kết nối đến **liên tục cao hơn** tốc độ accept, backlog càng lớn chỉ càng kéo dài thời gian trước khi hàng đợi đầy. Lúc này cần xử lý nguyên nhân: boss `EventLoop` bị chặn, CPU throttling, FD đã cạn, chi phí tạo channel quá lớn hoặc phần mềm/bộ phận mạng ở phía trước.

**Không nhầm** `net.core.netdev_max_backlog` (một hàng đợi nhận gói mạng ở tầng khác) với tham số `listen(backlog)`; chúng không thể thay thế nhau.

## 3. SO_RCVBUF, SO_SNDBUF và dữ liệu trong pipeline

### 3.1. Các vùng đệm khác nhau

```mermaid
flowchart LR
    NIC1[Card mạng vào] --> R[Kernel TCP receive buffer]
    R --> B[Netty ByteBuf]
    B --> H[Inbound/Business handlers]
    H --> W[Netty pending outbound writes]
    W --> S[Kernel TCP send buffer]
    S --> NIC2[Card mạng ra]
```

| Tham số | Lớp quản lý | Vai trò |
|---|---|---|
| `SO_RCVBUF` | Kernel TCP, mỗi socket | Bộ đệm dữ liệu TCP nhận từ mạng, liên quan receive window |
| `SO_SNDBUF` | Kernel TCP, mỗi socket | Bộ đệm dữ liệu TCP gửi đi và chờ xử lý truyền tin cậy |
| `RCVBUF_ALLOCATOR` | Netty | Chiến lược chọn kích thước `ByteBuf` cho các lần đọc |
| `ByteBufAllocator` | Netty | Cấp phát/tái sử dụng heap và direct `ByteBuf` |
| `WRITE_BUFFER_WATER_MARK` | Netty | Ngưỡng xác định `Channel.isWritable()` từ pending outbound data |
| `AUTO_READ` | Netty | Bật/tắt việc tự động yêu cầu đọc từ channel |
| `TCP_NODELAY` | TCP | Kiểm soát Nagle, không phải dung lượng buffer |

Dữ liệu có thể đồng thời tồn tại ở kernel và Netty. Tăng `SO_RCVBUF` không tự động tăng kích thước `ByteBuf`; tăng `WRITE_BUFFER_WATER_MARK` không thay đổi `SO_SNDBUF`.

### 3.2. Cấu hình buffer theo đúng loại channel

Server dùng `childOption` cho từng accepted connection:

```java
server.childOption(ChannelOption.SO_RCVBUF, 256 * 1024)
      .childOption(ChannelOption.SO_SNDBUF, 256 * 1024)
      .childOption(ChannelOption.TCP_NODELAY, true);
```

Netty client dùng `option` của `Bootstrap`:

```java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_RCVBUF, 256 * 1024)
    .option(ChannelOption.SO_SNDBUF, 256 * 1024)
    .handler(clientInitializer);
```

**256 KiB chỉ là ví dụ API**, không phải giá trị mặc định khuyến nghị. Linux có thể nhân đôi số buffer ứng dụng yêu cầu thông qua `setsockopt(SO_RCVBUF/SO_SNDBUF)` để dự phòng overhead và áp dụng các giới hạn kernel, vì thế số đọc lại bằng `getsockopt` có thể khác số truyền trong Netty. Không suy rộng hành vi Linux cho mọi hệ điều hành.

### 3.3. Autotuning và Bandwidth-Delay Product

TCP muốn tận dụng đường truyền có RTT lớn cần đủ không gian chứa dữ liệu đang lưu chuyển. Có thể ước lượng sơ bộ bằng **Bandwidth-Delay Product (BDP)**:

```text
BDP (byte) = bandwidth (bit/giay) / 8 * RTT (giay)

Vi du: 200 Mbit/s * 0,04 giay / 8
       = 1.000.000 byte ~ 0,95 MiB
```

BDP không phải lệnh bắt buộc đặt `SO_RCVBUF` bằng 1 MB: TCP window scaling, tự điều chỉnh buffer, congestion control, mất gói và chiều truyền đều tác động đến thông lượng.

Các tham số Linux liên quan: `net.ipv4.tcp_rmem`, `net.ipv4.tcp_wmem`, `net.ipv4.tcp_moderate_rcvbuf`, `net.core.rmem_max`, `net.core.wmem_max` và `net.ipv4.tcp_window_scaling`. Ba giá trị min/default/max trong `tcp_rmem`, `tcp_wmem` phục vụ hành vi buffer TCP; `rmem_max/wmem_max` có vai trò giới hạn các yêu cầu đặt buffer từ ứng dụng. Không coi chúng là một loại trần duy nhất.

Đặc biệt, đặt `SO_RCVBUF` thủ công trên Linux có thể vô hiệu hóa receive autotuning cho socket đó. Hãy thử với workload và RTT thực, không tùy tiện khóa bộ đệm khi OS đang tự điều chỉnh tốt.

### 3.4. Chi phí bộ nhớ nhân theo số socket

Giả sử có 20.000 kết nối và mỗi socket có thể sử dụng 256 KiB receive buffer cộng 256 KiB send buffer:

```text
20.000 * (256 KiB + 256 KiB)
= 10.240.000 KiB ~ 9,77 GiB
```

Đây là **ước lượng dung lượng nếu tất cả socket đều dùng đủ mức giả định**, không phải lượng RAM kernel luôn cấp phát ngay từ lúc kết nối. Còn phải cộng metadata TCP, bộ nhớ direct của Netty, heap, TLS, write queues và dữ liệu nghiệp vụ. Một cấu hình tốt ở 100 kết nối có thể gây áp lực RAM lớn ở 100.000 kết nối.

## 4. Backpressure khác socket send buffer

Gọi `Channel.writeAndFlush()` không có nghĩa dữ liệu đã tới client. Khi đối tác đọc chậm, bytes có thể tích lũy ở hàng đợi ghi của Netty rồi chờ kernel TCP. `Channel.isWritable()` và `WriteBufferWaterMark` giúp ứng dụng nhận diện khi **pending writes phía Netty** vượt high watermark hoặc giảm xuống dưới low watermark.

```java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Một handler echo đơn giản có thể tạm ngừng đọc tự động khi outbound không còn writable:

```java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // SimpleChannelInboundHandler tự release msg sau callback.
        // retainedDuplicate giữ tham chiếu hợp lệ cho write bất đồng bộ.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        ctx.channel().config().setAutoRead(ctx.channel().isWritable());
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
```

Đây là ví dụ **backpressure tối giản**, không thay thế quản lý queue nghiệp vụ. `AUTO_READ=false` không xóa dữ liệu đã nhận hay các message còn đang xử lý; thực tế cần thiết kế đóng/mở đọc theo workload và bảo đảm `EventLoop` không bị chặn. Tăng `WRITE_BUFFER_WATER_MARK` đơn thuần có thể làm tăng memory pressure, chứ không tạo thêm băng thông TCP.

## 5. Ví dụ Netty 4.x: server có backlog và watermark

Ví dụ này minh họa cấu hình cùng vòng đời server TCP, không đại diện cho cấu hình tối ưu của mọi hệ thống. Giả sử ứng dụng đã khai báo dependency Netty 4.x và muốn xây dựng echo server đơn giản ở cổng 8080.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SocketTuningServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap();
            server.group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 1024)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                // Giá trị RCVBUF/SNDBUF là ví dụ: cần đo trước khi ép.
                .childOption(ChannelOption.SO_RCVBUF, 256 * 1024)
                .childOption(ChannelOption.SO_SNDBUF, 256 * 1024)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    ctx.writeAndFlush(msg.retainedDuplicate());
                                }

                                @Override
                                public void channelWritabilityChanged(
                                        ChannelHandlerContext ctx) {
                                    ctx.channel().config().setAutoRead(
                                        ctx.channel().isWritable());
                                    ctx.fireChannelWritabilityChanged();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Production cần metric/log phù hợp.
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bindFuture = server.bind(8080).sync();
            Channel listeningChannel = bindFuture.channel();
            listeningChannel.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

Trong ví dụ:

- `SO_BACKLOG` là tùy chọn parent listening socket; buffer TCP và watermark áp dụng **riêng cho child channels**.
- `NioEventLoopGroup(1)` dành một event loop cho boss; worker group xử lý child channels. Không đưa tác vụ blocking vào `EventLoop`.
- `SO_KEEPALIVE` bật TCP keepalive theo chính sách hệ điều hành, **không thay thế** heartbeat hoặc `IdleStateHandler` cho timeout ứng dụng.
- `SimpleChannelInboundHandler` tự release `ByteBuf` đầu vào; `retainedDuplicate()` giữ reference hợp lệ cho thao tác gửi bất đồng bộ. Nếu ứng dụng đưa message vào queue riêng, phải giải phóng reference khi gửi xong/hủy.
- `channelWritabilityChanged` phản ánh cơ chế watermark của Netty; ứng dụng thật phải quản lý producer, queue và việc phục hồi đọc sau thay đổi trạng thái.
- Khi handler xử lý nghiệp vụ tốn thời gian, chuyển công việc blocking sang executor phù hợp thay vì làm nghẽn `EventLoop`.

## 6. Giới hạn của hệ điều hành và tiến trình

### 6.1. File descriptor (FD)

Trên Linux, mỗi TCP socket đang mở thường cần một file descriptor. Process cũng dùng FD cho log, pipe, epoll và tài nguyên khác. Khi chạm giới hạn FD, `accept()` có thể thất bại với `EMFILE` hoặc lỗi tài nguyên liên quan, dù backlog đã cấu hình lớn.

| Tên | Phạm vi | Ý nghĩa |
|---|---|---|
| `RLIMIT_NOFILE` soft/hard | Process | Giới hạn số FD của tiến trình |
| `ulimit -n` | Shell hiện tại và process kế thừa | Không chắc bằng giới hạn service đang chạy |
| `LimitNOFILE` | systemd service | Giới hạn FD mà systemd cấp cho service |
| `fs.file-max` | Hệ thống Linux | Trần tài nguyên file handle của toàn hệ thống |
| `fs.nr_open` | Linux | Trần có thể thiết lập cho `RLIMIT_NOFILE` |
| Memory limit cgroup/container | Process/cgroup | Rủi ro OOM khi socket memory và direct memory tăng |

Kiểm tra **process thực tế**, không chỉ terminal SSH (thay PID và tên service theo môi trường):

```bash
ulimit -n
cat /proc/12345/limits
ls /proc/12345/fd | wc -l
systemctl show my-netty.service -p LimitNOFILE
sysctl fs.file-max fs.nr_open
```

Nếu log báo `Too many open files`, đo FD usage, kiểm tra vòng đời kết nối và khả năng rò tài nguyên. Sau đó mới nâng giới hạn phù hợp với RAM, CPU và lượng socket mong muốn. Tăng limit không sửa được kết nối không được đóng đúng cách.

### 6.2. Giới hạn các hàng đợi TCP ở Linux

Tham số cần đối chiếu:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_syncookies
```

- `somaxconn` giới hạn backlog listening socket.
- `tcp_max_syn_backlog` ảnh hưởng quy mô yêu cầu TCP chưa hoàn tất handshake mà kernel ghi nhớ.
- `tcp_syncookies` bảo vệ trước áp lực SYN queue; không thay thế năng lực phục vụ hoặc xử lý lưu lượng bất thường.

Với socket `LISTEN` trên Linux, `ss -lnt` thường thể hiện `Recv-Q` là số kết nối established đang chờ accept; `Send-Q` là giới hạn backlog accept được kernel phản ánh:

```bash
ss -lnt '( sport = :8080 )'
```

Ví dụ đầu ra **giả định**:

```text
State  Recv-Q  Send-Q  Local Address:Port
LISTEN 390     512     0.0.0.0:8080
```

Nếu `Recv-Q` liên tục sát `Send-Q` và client connect chậm, kiểm tra tốc độ accept, boss `EventLoop`, FD và kernel counters. Snapshot bình thường không loại trừ hàng đợi đã đầy trong burst ngắn giữa hai lần đọc.

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|SyncookiesSent'
ss -s
```

`nstat` thường thuộc bộ iproute2. Xem **mức tăng counter trong cùng khoảng đo**, không chỉ tổng tích lũy. Tên và cách diễn giải bộ đếm phụ thuộc kernel; đối chiếu với lỗi từ client hoặc load balancer.

### 6.3. Bộ đệm TCP và giới hạn kernel

Các thông số Linux nên đọc trước khi can thiệp:

```bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_moderate_rcvbuf
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.ipv4.tcp_window_scaling
```

Giá trị buffer thực tế phụ thuộc autotuning, `setsockopt` của ứng dụng và trạng thái TCP. Có thể dùng `ss -ti` để xem thông tin TCP chi tiết khi kernel hỗ trợ. Đối với thông lượng cao/RTT lớn, so sánh throughput và memory giữa mặc định và giá trị thử nghiệm; không gán mọi hiện tượng chậm cho buffer nhỏ.

### 6.4. Ephemeral ports và kết nối outbound

Netty client tạo nhiều kết nối đến cùng backend có thể hết tài nguyên ở **máy phát kết nối**: FD, source ports tạm, bộ nhớ hoặc NAT mapping. Linux cung cấp:

```bash
sysctl net.ipv4.ip_local_port_range
ss -tan state established
ss -tan state time-wait
```

Giới hạn nguồn cổng còn phụ thuộc bộ bốn địa chỉ IP/port nguồn và đích, giao thức và quy tắc sử dụng cổng. `TIME_WAIT` có thể còn tồn tại sau khi ứng dụng đã đóng socket; lượng `TIME_WAIT` cao không tương đương số FD Java đang giữ.

Nếu lỗi xuất hiện khi retry/reconnect liên tục, ưu tiên thiết kế pooling, kết nối dài hợp lý, exponential backoff và giới hạn concurrent connects. Kiểm tra cả client, NAT và load balancer trước khi kết luận backend không chịu tải được.

### 6.5. CPU, memory, kernel và container

FD và backlog đủ vẫn có thể đi kèm hiệu năng thấp nếu boss/worker `EventLoop` bận tác vụ blocking, CPU bị throttle, GC pause kéo dài hoặc network packet drop tăng. Tổng bộ nhớ có thể gồm kernel socket buffers, direct `ByteBuf`, heap, TLS và outbound queues.

Với môi trường container, giá trị process limit, cgroup và network namespace có thể khác kỳ vọng về host. Cần kiểm tra **giới hạn thực tế của process chạy Netty**, không chỉ file cấu hình mong muốn.

## 7. Chẩn đoán theo triệu chứng

| Hiện tượng | Giả thuyết cần kiểm tra | Dữ liệu xác minh |
|---|---|---|
| Client timeout khi burst connect, request trên kết nối cũ vẫn chạy | Accept queue nhỏ hoặc tốc độ accept giảm | `ss -lnt`, `ListenOverflows`, `ListenDrops`, accepted/s, boss latency |
| `accept()` lỗi `EMFILE` | FD process cạn | `/proc/PID/limits`, FD usage, vòng đời channel |
| Throughput thấp với RTT lớn nhưng CPU thấp | TCP window/buffer giới hạn | BDP, `ss -ti`, autotuning, packet loss, RTT |
| `isWritable()` thường false, direct memory tăng | Pending outbound bytes quá nhiều | Watermark, producer rate, queue, ByteBuf leak |
| Accepted/s giảm, boss CPU bão hòa | EventLoop bị chặn/nặng | CPU profile, blocking handlers, task queue |
| Outbound connect lỗi khi reconnect liên tục | Thiếu FD/source ports, NAT/backend lỗi | Connect exceptions, ephemeral ports, `TIME_WAIT` |
| TCP connect thành công nhưng request thất bại | Lỗi TLS hoặc pipeline ứng dụng | Handshake metrics, handler latency, logs/traces |

Không lấy số client đã accept để suy ra chính xác số SYN bị drop trước khi Netty có `Channel`. Cũng không xem `Bootstrap.connect()` thành công là bằng chứng TLS hoặc nghiệp vụ đã thành công.

## 8. Quy trình đo hiệu năng trước và sau khi chỉnh

### 8.1. Bộ metric nên có

Đối với Netty server chịu nhiều kết nối, nên đồng thời theo dõi:

- **Kết nối:** số child `Channel` active, accepted/s, closed/s, TCP connect failures quan sát từ client.
- **Kernel TCP:** `Recv-Q/Send-Q` của socket LISTEN, `ListenOverflows`, `ListenDrops`, retransmissions và SYN cookies khi có.
- **Bộ nhớ:** RSS, heap, direct memory, pending outbound bytes và socket memory nếu công cụ hỗ trợ.
- **Tài nguyên:** FD hiện tại/giới hạn, CPU, container throttling, GC pause và ephemeral ports ở máy phát tải.
- **Trải nghiệm:** p50/p95/p99 connect latency, TLS handshake latency, request latency, throughput và error rate.

Số child channel có thể lớn trong khi accept queue bằng 0 vì server đang nhận kịp. Ngược lại, chỉ ít kết nối đang hoạt động nhưng một burst mới có thể làm queue đầy. Phải quan sát **trạng thái tại thời điểm** và **tốc độ thay đổi** đồng thời.

### 8.2. Thử nghiệm có kiểm soát

1. **Lấy baseline:** ghi `SO_BACKLOG`, `somaxconn`, FD limit, kernel buffer defaults, p99 connect latency, throughput và memory.
2. **Tạo burst tăng dần:** dùng client load generator ở máy khác, tăng số kết nối đồng thời để tránh nhầm giới hạn phát tải với lỗi server.
3. **Theo dõi queue:** ghi `ss -lnt`, delta `ListenOverflows/ListenDrops`, CPU boss, accepted/s và số FD.
4. **Chỉnh từng biến:** ví dụ backlog từ 256 lên 1024, đồng thời xác nhận `somaxconn` không thấp hơn giá trị muốn thử.
5. **Lặp cùng workload:** so sánh tỷ lệ lỗi và phân vị connect latency; quan sát memory và CPU khi chạy dài hơn.
6. **Đo buffer riêng:** với lưu lượng, RTT và độ đồng thời cụ thể, so sánh autotuning với cấu hình `SO_RCVBUF/SO_SNDBUF` thử nghiệm.
7. **Kiểm tra cận tài nguyên:** xác định tải gần giới hạn FD/RAM/cổng nguồn của cả client và server trong môi trường kiểm thử riêng.

Một bài test chạy toàn bộ client trên cùng máy có thể cạn source ports hoặc FD của **load generator** trước khi server Netty gặp giới hạn. Thu thập lỗi ở cả hai đầu để tránh chẩn đoán sai.

### 8.3. Ví dụ phân tích số liệu

Giả sử một bài thử 800 kết nối mới mỗi giây trong 20 giây có hai cấu hình sau:

| Quan sát | Cấu hình A | Cấu hình B |
|---|---:|---:|
| `SO_BACKLOG` trong Netty | 128 | 1024 |
| `somaxconn` của Linux | 4096 | 4096 |
| Connect failures phía client | 90 | 5 |
| `ListenOverflows` tăng | 70 | 0 |
| p99 connect latency | 900 ms | 140 ms |
| FD peak phía server | 6.200 | 6.300 |

Đây là **số liệu giả định minh họa**, không phải benchmark thực tế. Có dấu hiệu cấu hình B hấp thụ burst tốt hơn, nhưng không chứng minh mọi dịch vụ nên chọn 1024. Vẫn phải kiểm tra throughput ổn định, CPU và bộ nhớ.

Nếu `somaxconn=128`, tăng `SO_BACKLOG` từ 128 lên 1024 có thể không thay đổi năng lực queue vì giới hạn kernel thấp hơn. Nếu lỗi do FD cạn, chỉnh cả backlog lẫn `somaxconn` cũng không xử lý nguyên nhân.

## 9. Những sai lầm thường gặp

1. **Xem backlog là số kết nối tối đa:** backlog chỉ là hàng đợi chờ `accept`.
2. **Đặt `SO_BACKLOG` bằng `childOption`:** child socket không có accept queue.
3. **Chỉ tăng backlog mà bỏ qua `somaxconn`:** kernel có thể giới hạn mức yêu cầu.
4. **Tăng queue khi boss EventLoop bị chặn:** hàng đợi cuối cùng vẫn đầy nếu tốc độ accept kém.
5. **Ép socket buffer rất lớn trên mọi kết nối:** lượng socket memory có thể trở thành vấn đề khi số client tăng.
6. **Nhầm `SO_SNDBUF` với Netty outbound watermark:** hai buffer thuộc hai tầng khác nhau.
7. **Tăng watermark nhưng không có backpressure:** cho phép ứng dụng tích lũy thêm bytes mà chưa chắc gửi nhanh hơn.
8. **Đồng nhất TCP keepalive với timeout ứng dụng:** mục tiêu và thời gian kích hoạt khác nhau.
9. **Xem `ulimit -n` của terminal là giới hạn service:** systemd/container có thể áp giá trị khác.
10. **Quy mọi lỗi connect cho server:** client, NAT, cổng tạm, firewall và load balancer cũng có thể là điểm nghẽn.
11. **Dùng số accepted để ước lượng chính xác số SYN thất bại:** kernel có thể drop trước khi Netty biết tới.
12. **Bỏ qua quản lý `ByteBuf`:** tăng bộ đệm không cứu được memory leak do reference counting sai.

## 10. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập 1 — Tìm giới hạn backlog.** Netty yêu cầu `SO_BACKLOG=2048`, Linux có `somaxconn=256` và khách hàng báo timeout khi mở 1.000 kết nối cùng lúc. Hãy ước lượng giới hạn backlog, đề xuất ba tín hiệu để kiểm chứng accept queue bị nghẽn và giải thích vì sao tăng backlog chưa chắc giải quyết được vấn đề.

**Bài tập 2 — Tính ngân sách bộ nhớ.** Hệ thống có 40.000 socket. Một nhóm muốn đặt `SO_RCVBUF` và `SO_SNDBUF` cùng bằng 512 KiB. Tổng hai buffer sẽ là bao nhiêu nếu mọi socket thực sự sử dụng đủ mức giả định? Giải thích vì sao con số này không phản ánh lượng RAM cấp phát tức thời và kể thêm ít nhất ba loại bộ nhớ cần theo dõi.

**Bài tập 3 — Xem triệu chứng.** Accepted/s giảm, `ListenOverflows` tăng, FD chỉ chiếm 20% giới hạn nhưng boss CPU đạt 100%. Bạn sẽ kiểm tra gì trước? Chỉnh `SO_SNDBUF` có giải quyết trực tiếp việc accept queue đầy không?

**Bài tập 4 — Hai lớp buffer.** Handler Netty sinh output nhanh hơn client đọc. Hãy phân biệt `Channel.isWritable()`, `WRITE_BUFFER_WATER_MARK`, `SO_SNDBUF` và lý do cần làm backpressure ở pipeline.

Câu hỏi nhanh:

- `SO_BACKLOG` đặt ở `ServerBootstrap.option` hay `childOption`?
- `Recv-Q` và `Send-Q` trên socket LISTEN của Linux thường thể hiện điều gì?
- Vì sao TCP autotuning có thể tốt hơn giá trị buffer cố định?
- Làm sao backlog 512 vẫn phục vụ được hàng chục nghìn kết nối đã accept?
- Vì sao load generator có thể làm sai lệch kết luận benchmark server?

## 11. Ghi nhớ

`SO_BACKLOG` kiểm soát hàng đợi **kết nối đã hoàn tất TCP handshake nhưng chưa accept**, chịu giới hạn của `somaxconn` trên Linux. `SO_RCVBUF` và `SO_SNDBUF` là bộ đệm TCP của kernel, độc lập với `ByteBuf` và Netty write watermark. Giới hạn FD, memory, CPU, ephemeral ports, NAT và load balancer có thể quyết định điểm nghẽn trước cả pipeline xử lý.

Tối ưu Netty đòi hỏi **đo đúng tầng**, từ SYN/accept queue tới child channel, `EventLoop`, TCP buffers và backpressure. Chỉ chỉnh thông số sau khi đã đo baseline, xác nhận giới hạn hiệu lực và so sánh trên cùng workload.




