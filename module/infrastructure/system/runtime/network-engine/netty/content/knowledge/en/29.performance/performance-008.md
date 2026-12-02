# Số kết nối, giới hạn file descriptor và ephemeral port trong Netty

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao số kết nối TCP mà ứng dụng Netty xử lý được phụ thuộc vào nhiều tài nguyên, dù Netty sử dụng I/O bất đồng bộ và số lượng EventLoop tương đối nhỏ.
- Phân biệt giới hạn **file descriptor (FD)**, **ephemeral port**, hàng đợi kết nối và bộ nhớ trên mỗi kết nối.
- Tính ngân sách kết nối sơ bộ cho TCP server và TCP client; nhận biết khi nào số cổng nguồn có thể trở thành nút thắt.
- Kiểm tra dấu hiệu cạn FD, cạn cổng nguồn, tích tụ `TIME_WAIT` hoặc `CLOSE_WAIT` trên Linux; lựa chọn cách xử lý đúng nguyên nhân.
- Xây dựng cơ chế theo dõi và giới hạn kết nối đơn giản trong pipeline Netty, đồng thời kiểm thử dung lượng trước khi triển khai.

**Phạm vi:** Bài học tập trung vào Netty TCP client/server dùng `NioEventLoopGroup` và `Channel`. Những lệnh kiểm tra và phần lớn ví dụ hệ điều hành bên dưới áp dụng cho **Linux**; giới hạn, tên tham số và hành vi cấp phát cổng có thể khác trên Windows, macOS và giữa các phiên bản Linux.

## 2. Một kết nối Netty sử dụng những tài nguyên nào?

Netty có thể quản lý hàng chục nghìn kết nối TCP trên một số ít luồng EventLoop vì việc chờ socket có dữ liệu được thực hiện bằng cơ chế multiplexing (ví dụ: `epoll` trên Linux, `kqueue` trên một số hệ điều hành khác, hoặc Java NIO selector). Tuy nhiên, **I/O bất đồng bộ không làm cho mỗi kết nối trở nên miễn phí**.

Một kết nối TCP đã được `accept` thường tiêu thụ:

| Tài nguyên | Tác động |
| --- | --- |
| **FD/socket** | Thông thường một TCP socket đã chấp nhận chiếm một FD của tiến trình server. Socket lắng nghe, selector/epoll, file log và các tài nguyên khác cũng dùng FD. |
| **Bộ nhớ kernel** | Trạng thái TCP, bộ đệm gửi/nhận và cấu trúc socket; kích thước biến đổi theo hệ điều hành, điều chỉnh TCP và lưu lượng thực tế. |
| **Bộ nhớ trong JVM/Netty** | `Channel`, `ChannelPipeline`, handler, thuộc tính, tác vụ chờ xử lý, `ByteBuf`, hàng đợi ghi; TLS có thêm trạng thái và bộ đệm mã hóa. |
| **CPU/EventLoop** | Xử lý read/write, giải mã, mã hóa, TLS, callback, timeout và việc ứng dụng chuyển giao tác vụ cho nhóm luồng khác. |
| **Băng thông và buffer** | Nhiều client chậm có thể tích tụ dữ liệu trong outbound buffer, gây áp lực bộ nhớ dù tổng số socket chưa cao. |

Ví dụ một reverse proxy nhận kết nối từ client rồi mở kết nối TCP đến upstream có thể cần **hai socket/FD cho một phiên đang chuyển tiếp**, chưa tính listener và các FD khác. Một server Netty xử lý yêu cầu ngay trên socket nhận vào thường cần khoảng một socket/FD cho mỗi kết nối TCP đang mở.

~~~text
Client A --TCP--> [FD #101, Channel A] --+
Client B --TCP--> [FD #102, Channel B] --+--> Netty EventLoop(s)
Client C --TCP--> [FD #103, Channel C] --+
                     |
                  JVM + kernel socket memory

Server còn sử dụng FD cho listener, file log, selector/eventfd...
~~~

**Phân biệt quan trọng:** Số kết nối không đồng nghĩa với số luồng, số request hoặc số cổng lắng nghe. Một kết nối có thể phục vụ nhiều request tuần tự (HTTP/1.1 keep-alive) hoặc nhiều luồng đồng thời (HTTP/2); nhiều kết nối cùng chia sẻ cổng lắng nghe của server.

## 3. File descriptor: giới hạn thực tế đối với server

### 3.1. Giới hạn mềm và giới hạn cứng

Trên Linux, FD là số nguyên mà một tiến trình dùng để tham chiếu tài nguyên đang mở: socket, file, pipe, epoll instance, v.v. Giới hạn `RLIMIT_NOFILE` có hai giá trị:

- **Soft limit:** Ngưỡng đang được áp dụng cho tiến trình; cấp thêm FD đến hoặc vượt ngưỡng này có thể thất bại.
- **Hard limit:** Mức trần mà tiến trình không có quyền đặc biệt thường không thể nâng soft limit vượt qua.

Lệnh `ulimit -n` trong shell chỉ phản ánh **shell hiện tại và tiến trình con kế thừa nó**. Nó không nhất thiết phản ánh giới hạn của dịch vụ Netty đã chạy qua systemd, container runtime hoặc công cụ triển khai.

~~~bash
# Giới hạn của phiên shell hiện tại
ulimit -Sn
ulimit -Hn

# Thay <PID> bằng PID Java đang chạy; lệnh bên dưới dùng Linux /proc
grep 'Max open files' /proc/<PID>/limits

# Tổng FD đang mở trong tiến trình tại thời điểm đo
ls -1 /proc/<PID>/fd | wc -l

# Có thể dùng nếu hệ thống cài prlimit
prlimit --pid <PID> --nofile
~~~

Khi một tiến trình đạt giới hạn, thao tác `accept()`, `socket()` hoặc mở file có thể báo `EMFILE` (**Too many open files**). Nếu toàn hệ thống cạn bảng file kernel, có thể gặp `ENFILE`. Không nên giả định mọi lỗi kết nối đều do ephemeral port.

### 3.2. Ước lượng ngân sách FD

Có thể dùng công thức sơ bộ:

\[
N_{\text{FD}} \approx \left\lfloor \frac{L_{\text{soft}}-F_{\text{base}}-F_{\text{reserve}}}{F_{\text{per-conn}}}\right\rfloor
\]

Trong đó:

- `L_soft`: Giới hạn FD mềm thực tế của tiến trình.
- `F_base`: Số FD nền (listener, log, selector, thư viện, kết nối nội bộ...).
- `F_reserve`: Phần dự phòng cho biến động và quản trị sự cố.
- `F_per-conn`: Số FD trung bình do **một kết nối nghiệp vụ** làm tăng; thường xấp xỉ 1 với server TCP đơn giản, nhưng có thể lớn hơn với proxy.

**Ví dụ minh họa:** Tiến trình có `L_soft = 65.536`, dùng 600 FD nền và dành 6.553 FD dự phòng; mỗi kết nối thêm một FD:

\[
N_{\text{FD}} \approx 65.536-600-6.553=58.383
\]

Đây **chưa phải** giới hạn an toàn để đặt cấu hình 58.383 kết nối. Phải xét thêm bộ nhớ, CPU, throughput, phụ tải TLS và mức FD tiêu thụ trong thời điểm quá tải; bộ nhớ có thể đạt trần sớm hơn.

### 3.3. Những giới hạn liên quan

| Thành phần | Ý nghĩa |
| --- | --- |
| `RLIMIT_NOFILE` | Trần FD của từng tiến trình; thường là điều kiện cần kiểm tra đầu tiên khi gặp `EMFILE`. |
| `fs.file-max` và `/proc/sys/fs/file-nr` | Tham số và thông tin cấp phát file handle toàn hệ thống Linux; phục vụ phân tích khi nghi `ENFILE`. |
| `fs.nr_open` | Trần kernel đối với mức `RLIMIT_NOFILE` có thể đặt, không phải số kết nối đang được mở. |
| systemd `LimitNOFILE=` | Cấu hình giới hạn FD cho service được khởi chạy bởi systemd. |
| Giới hạn container/host | Phụ thuộc cấu hình runtime, quyền, user namespace và tài nguyên host; cần kiểm tra trực tiếp PID chạy Netty. |

Việc tăng `LimitNOFILE` hoặc `ulimit` có thể cần thiết nhưng không tự động cấp thêm bộ nhớ hay năng lực CPU. Khi tăng một giới hạn, phải đo lại toàn bộ hệ thống.

## 4. Ephemeral port: giới hạn cần hiểu đúng

### 4.1. Cổng nguồn tạm thời là gì?

TCP phân biệt một kết nối theo bộ bốn thành phần (4-tuple):

~~~text
(source IP, source port, destination IP, destination port)
~~~

Khi **TCP client chủ động kết nối ra ngoài** mà không chỉ định local port, hệ điều hành thường tự chọn một **ephemeral port** làm cổng nguồn. Trên Linux, có thể xem dải được cấu hình:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/ipv4/ip_local_reserved_ports
~~~

Ví dụ, nếu dải là `32768 60999` thì có:

\[
60.999-32.768+1=28.232\ \text{giá trị cổng}
\]

Đây là **số giá trị port trong dải ví dụ**, không phải cam kết có thể mở đúng 28.232 kết nối: một số cổng có thể bị loại trừ, đang được sử dụng hoặc không khả dụng do quy tắc cấp phát và trạng thái TCP. Các hệ thống có thể dùng dải khác.

### 4.2. Vì sao server vẫn nhận hơn 28.232 kết nối?

Giả sử Netty server lắng nghe `0.0.0.0:8080`. Các client khác nhau có thể kết nối đến cùng cổng 8080:

~~~text
192.0.2.10:51001  -> 203.0.113.20:8080
192.0.2.10:51002  -> 203.0.113.20:8080
198.51.100.8:62001 -> 203.0.113.20:8080
~~~

Các 4-tuple khác nhau nên không xung đột. **Dải ephemeral port của máy server không đặt trần 28.232 kết nối inbound đến cổng 8080.** Socket server có local port cố định; bộ tứ phân biệt các phiên đến. Khi đó FD, bộ nhớ, CPU, cấu hình network và các giới hạn khác thường mới là nút thắt.

Ngược lại, **một Netty client hoặc proxy mở rất nhiều kết nối outbound đến cùng một đích IP:port từ cùng một IP nguồn** có thể cạn cổng nguồn khả dụng. Khi dùng nhiều IP nguồn, nhiều đích hoặc cơ chế tái sử dụng port phù hợp, giới hạn thực tế thay đổi. Không lấy `số ephemeral port × số đích` làm công thức bảo đảm vì quy tắc bind/connect, NAT và chính sách kernel có thể hạn chế tái sử dụng.

### 4.3. Tác động của TIME_WAIT và NAT

Khi đóng một kết nối TCP bình thường, phía **chủ động đóng** thường đi qua trạng thái `TIME_WAIT` để bảo vệ kết nối cũ khỏi những segment đến muộn. Trong một ứng dụng liên tục mở rồi đóng outbound TCP đến cùng đích, các 4-tuple vẫn còn ở `TIME_WAIT` có thể làm giảm tốc độ tạo kết nối mới. Thời gian giữ trạng thái phụ thuộc TCP stack và cấu hình.

Ví dụ một client tạo 1.000 kết nối mới/giây đến cùng backend, mỗi lần chỉ gửi một request rồi đóng. Nếu thời gian giữ các tuple không khả dụng đủ lâu, số kết nối đã đóng nhưng chưa thể tái sử dụng có thể lớn hơn số kết nối đang `ESTABLISHED`; vì vậy chỉ nhìn active connection count sẽ bỏ sót vấn đề. **Connection pooling** và giữ kết nối lâu hơn thường hiệu quả hơn việc liên tục mở socket mới.

Nếu hàng nghìn client đi qua một NAT gateway cùng sử dụng ít IP công cộng, bảng NAT, dải port ánh xạ và timeout của gateway cũng có thể cạn; điều này khác với FD của tiến trình Netty. Khi phân tích, phải xác định **thiết bị nào** đang hết tài nguyên.

Lưu ý: HTTP keep-alive/connection pooling giúp tái sử dụng kết nối ở tầng ứng dụng. `SO_KEEPALIVE` là TCP keepalive probe để phát hiện kết nối hỏng sau thời gian nhàn rỗi; bật `SO_KEEPALIVE` **không** tự tạo HTTP connection pool.

## 5. Kết hợp các giới hạn để lập kế hoạch dung lượng

Với server TCP xử lý request trên kết nối inbound, một ước lượng thực dụng là:

\[
N_{\text{server}} \le \min(N_{\text{FD}}, N_{\text{memory}}, N_{\text{CPU}}, N_{\text{application}})
\]

Các ngưỡng này **phải được xác nhận bằng tải thực tế**; chúng không độc lập hoàn toàn. Bộ nhớ trên mỗi connection gồm heap, direct memory, buffer kernel và các hàng đợi phát sinh dưới tải. Nếu một phần bộ nhớ đã được JVM/kernel dùng, không thể tính nó hai lần.

Ví dụ tiếp theo trường hợp có ngân sách FD khoảng **58.383**:

- Giả sử phần bộ nhớ còn dành riêng cho kết nối và các buffer biến động là **2 GiB**.
- Đo được mức tăng bộ nhớ tổng cộng trung bình **48 KiB/kết nối** ở một mức tải đại diện.
- Khi đó `N_memory ≈ 2 GiB / 48 KiB ≈ 43.690 kết nối`.

Giới hạn nhỏ hơn hiện tại là khoảng **43 nghìn kết nối theo bộ nhớ**, dù FD cho phép gần 58 nghìn. Nếu kịch bản TLS, client chậm hoặc queue ghi làm bộ nhớ tăng, phải giảm mức chấp nhận. Ngược lại, một ứng dụng chủ yếu giữ socket nhàn rỗi có thể chịu số kết nối khác hẳn ứng dụng trao đổi gói nhỏ với tần suất cao.

Với một thành phần vừa nhận TCP vừa mở TCP đi:

\[
N_{\text{outbound}} \le \min(N_{\text{FD,out}},N_{\text{memory,out}},N_{\text{CPU,out}},N_{\text{ports/4-tuple}})
\]

Khi đối mặt với giới hạn port, xác định riêng từng tổ hợp **IP nguồn / IP đích / port đích / protocol**, số kết nối đang sống, số kết nối mới mỗi giây và trạng thái sau đóng. Không áp dụng một công thức port cho mọi kết nối inbound.

## 6. Đo lường và nhận diện nút thắt trên Linux

Các lệnh sau dùng để quan sát. `ss` thường hiển thị socket trong network namespace đang chạy lệnh; trong container, namespace có thể khác host. Một số thông tin tiến trình cần quyền phù hợp.

~~~bash
# Tổng quan socket TCP và các trạng thái
ss -s

# Kết nối ESTABLISHED có local TCP port 8080 trong namespace hiện tại
ss -Htan state established '( sport = :8080 )' | wc -l

# Tổng số TCP socket trong TIME_WAIT (không chỉ của ứng dụng)
ss -Htan state time-wait | wc -l

# Những TCP socket có trạng thái CLOSE_WAIT
ss -Htan state close-wait | wc -l

# Giới hạn và mức FD của một tiến trình cụ thể
grep 'Max open files' /proc/<PID>/limits
ls -1 /proc/<PID>/fd | wc -l

# Dải ephemeral port trên Linux
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

| Dấu hiệu | Khả năng cần kiểm tra | Cách xác minh tiếp |
| --- | --- | --- |
| `Too many open files` / `EMFILE` khi accept, connect hoặc mở file | FD của tiến trình chạm soft limit | So sánh số FD trong `/proc/<PID>/fd` với `Max open files` và kiểm tra tăng trưởng theo thời gian. |
| `ENFILE` / system-wide file table overflow | Tài nguyên FD/file handle cấp kernel | Kiểm tra `/proc/sys/fs/file-nr`, `fs.file-max` và tải toàn host. |
| `Cannot assign requested address` (`EADDRNOTAVAIL`) khi connect | Một khả năng là cạn cổng/địa chỉ nguồn có thể dùng cho đích | Kiểm tra local IP, ephemeral range, tập 4-tuple, trạng thái TCP, NAT và tốc độ tạo kết nối. |
| Nhiều `TIME_WAIT` sau request ngắn | Churn kết nối, bên chủ động đóng, áp lực tái sử dụng tuple | Đo connection-open rate, pooling, số đích và lỗi kết nối; không kết luận lỗi chỉ từ `TIME_WAIT` cao. |
| `CLOSE_WAIT` tăng liên tục và không giảm | Peer đã đóng nhưng ứng dụng chưa đóng socket tương ứng | Kiểm tra vòng đời channel, handler lỗi, đường đi exception và `close()`. |
| FD chưa cao nhưng latency/heap/direct memory tăng | Buffer, TLS, queue ghi, xử lý chậm trên EventLoop | Theo dõi allocator, outbound pending bytes, GC, CPU và event-loop lag. |
| Tăng `SO_BACKLOG` nhưng số kết nối sống không tăng | Hiểu nhầm accept backlog với connection capacity | Phân biệt hàng đợi chờ `accept`, kết nối đã accept và các giới hạn tài nguyên khác. |

**Cần đối chiếu metrics ở nhiều tầng:** Netty `channelActive/channelInactive`, FD của PID, trạng thái TCP tại OS, connection errors, CPU, heap và direct memory, latency, queue, tốc độ accept/connect, lỗi handshake TLS, NAT/proxy nếu có. Bộ đếm Channel trong ứng dụng chỉ phản ánh đối tượng đã đi qua handler đó; nó không thay thế số liệu hệ điều hành.

## 7. Ví dụ Netty: đếm và giới hạn số channel inbound

Đoạn mã sau sử dụng **một handler chia sẻ** giữa các channel với `@Sharable` và các bộ đếm nguyên tử. Mỗi channel được chấp nhận làm tăng `active`; khi channel đó đóng thì giảm đúng một lần. Nếu vượt `maxActive`, handler đóng kết nối mới và ghi nhận số lần từ chối.

Đây là một server minh họa nhận dữ liệu rồi giải phóng `ByteBuf`; để xây ứng dụng thực tế, hãy thay handler cuối bằng codec và nghiệp vụ tương ứng. Mã này giới hạn số **channel đang được admission**, không bảo đảm tiến trình không bao giờ nhận thêm FD trong khoảng rất ngắn trước khi xử lý `channelActive`.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class LimitedNettyServer {
    @ChannelHandler.Sharable
    static final class ConnectionLimitHandler
            extends ChannelInboundHandlerAdapter {
        private static final AttributeKey<Boolean> ADMITTED =
                AttributeKey.valueOf("example.connection.admitted");

        private final int maxActive;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicLong rejected = new AtomicLong();

        ConnectionLimitHandler(int maxActive) {
            if (maxActive <= 0) {
                throw new IllegalArgumentException("maxActive must be positive");
            }
            this.maxActive = maxActive;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            int count = active.incrementAndGet();
            if (count > maxActive) {
                active.decrementAndGet();
                rejected.incrementAndGet();
                ctx.close();
                return;
            }
            ctx.channel().attr(ADMITTED).set(Boolean.TRUE);
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            Boolean admitted = ctx.channel().attr(ADMITTED).getAndSet(null);
            if (Boolean.TRUE.equals(admitted)) {
                active.decrementAndGet();
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Minh hoa: ghi log trong ung dung that va dong channel khi loi.
            cause.printStackTrace();
            ctx.close();
        }

        int activeConnections() {
            return active.get();
        }

        long rejectedConnections() {
            return rejected.get();
        }
    }

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();
        ConnectionLimitHandler limiter = new ConnectionLimitHandler(20_000);

        try {
            new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 1024)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast("connectionLimit", limiter);
                        ch.pipeline().addLast("discardInbound",
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelRead(ChannelHandlerContext ctx,
                                                        Object msg) {
                                    ReferenceCountUtil.release(msg);
                                }
                            });
                    }
                })
                .bind(8080).sync()
                .channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Giải thích các quyết định trong mã:**

1. `AtomicInteger` bảo đảm các EventLoop khác nhau tăng/giảm bộ đếm nhất quán. Mỗi pipeline chứa cùng một instance `limiter`, vì vậy handler phải an toàn cho nhiều channel.
2. `ADMITTED` ghi dấu những channel đã được tính vào bộ đếm. Channel bị từ chối có thể vẫn phát sinh `channelInactive`, nhưng không bị trừ lần thứ hai.
3. `ctx.close()` làm Netty xử lý đóng socket bất đồng bộ. Connection limit là lớp bảo vệ ứng dụng, không thay thế ngân sách FD của OS; nhiều kết nối mới đồng thời vẫn có thể tạm tiêu thụ FD trước khi bị đóng.
4. `SO_BACKLOG` gợi ý kích thước hàng đợi kết nối **chờ accept**, chịu ảnh hưởng giới hạn OS (chẳng hạn `somaxconn` trên Linux). Nó không giới hạn số kết nối đã active.
5. `SO_KEEPALIVE` bật TCP keepalive; ứng dụng vẫn phải có chính sách timeout/idle và kiểm soát hàng đợi ghi riêng. Handler cuối chỉ minh họa giải phóng đúng reference của dữ liệu nhận; khi xây protocol thật, xử lý hoặc chuyển tiếp message theo quy tắc reference counting.
6. Dùng `activeConnections()` và `rejectedConnections()` để xuất metric (ví dụ qua hệ thống metrics hiện có); không liên tục gọi blocking log trong EventLoop. Nếu triển khai TLS, cần tính cả chi phí handshake, nên đưa admission control vào sớm trong pipeline và đo rejection ở nhiều tầng.

Để tránh lỗi khi kết nối tràn ngập, server thực tế còn cần kiểm soát thời gian giữ kết nối nhàn rỗi (`IdleStateHandler`), giới hạn kích thước frame/request, timeout xử lý, backpressure và graceful shutdown. Với client Netty, áp dụng connection pool có giới hạn theo backend; tránh phát sinh một TCP connect mới cho mỗi request.

## 8. Chọn biện pháp xử lý theo nguyên nhân

| Vấn đề đã xác nhận | Hướng xử lý |
| --- | --- |
| Chạm `RLIMIT_NOFILE` | Đánh giá nâng giới hạn ở đúng service/container và host, giảm FD rò rỉ, đóng channel/tài nguyên đúng vòng đời, có dự phòng khi tải đột biến. |
| Cạn ephemeral port khi client/proxy kết nối outbound | Ưu tiên tái sử dụng kết nối, giảm connection churn, giới hạn đồng thời, phân tán kết nối theo backend/IP nguồn khi kiến trúc cho phép; đánh giá dải port và NAT trong điều kiện thực tế. |
| Tăng `TIME_WAIT` | Xác định bên chủ động đóng, đo tốc độ tạo kết nối và ảnh hưởng thực tế; dùng keep-alive/pooling thay vì điều chỉnh TCP timer một cách mù quáng. |
| Tăng `CLOSE_WAIT` | Sửa nhánh xử lý chưa đóng `Channel` sau khi peer đóng hoặc khi tác vụ lỗi; kiểm tra propagation và resource ownership. |
| Hết bộ nhớ khi nhiều kết nối | Đo heap, direct memory và kernel socket memory; hạn chế outbound pending bytes, xử lý backpressure, giảm kết nối idle, kiểm soát TLS buffer và công việc bất đồng bộ. |
| CPU/EventLoop quá tải | Tránh blocking operation trong handler, profile thời gian xử lý, phân bổ việc nặng sang executor phù hợp; thử tăng EventLoop worker khi đo lường cho thấy cần. |
| Hàng đợi accept quá tải | Xem tốc độ accept, `SO_BACKLOG`, `somaxconn`, SYN queue và khả năng server xử lý kết nối đến; phân biệt với số connection active. |

**Không nên** bật bừa `SO_REUSEADDR`/`SO_REUSEPORT` hoặc chỉnh `net.ipv4.tcp_tw_reuse` với kỳ vọng xóa giới hạn cổng nguồn. Những tùy chọn này có mục đích, điều kiện và khác biệt theo OS/phiên bản kernel; cần có kiểm thử và hiểu chính xác tác động trước khi thay đổi. `SO_REUSEPORT` thường phục vụ nhiều socket cùng bind một địa chỉ lắng nghe trên OS hỗ trợ; nó không tự tạo thêm ephemeral port cho outbound TCP.

## 9. Quy trình kiểm thử dung lượng

Một bài kiểm thử có ý nghĩa nên đi theo trình tự sau:

1. **Xác định đặc tính traffic:** Số kết nối inbound/outbound, IP nguồn và đích, request/giây, kích thước payload, TLS hay plaintext, thời gian sống kết nối và tỷ lệ client chậm.
2. **Ghi nhận baseline:** `RLIMIT_NOFILE` của PID, FD đang dùng, dải ephemeral port và NAT liên quan; heap, direct memory, RSS, CPU, số Channel active, latency p95/p99, rejection/error rate.
3. **Tăng tải có kiểm soát:** Tách thử nghiệm nhiều socket nhàn rỗi với thử nghiệm throughput cao. Theo dõi cả hệ thống phát tải; nó cũng có thể cạn FD hoặc ephemeral port trước server.
4. **Tạo tình huống chạm ngưỡng:** Đẩy số kết nối vượt ngưỡng admission; xác nhận server tiếp tục phục vụ connection đã nhận, từ chối channel mới đúng cách, bộ đếm không âm và FD quay về gần baseline sau khi giảm tải.
5. **Kiểm tra tải dài hạn và phục hồi:** Theo dõi leak, `CLOSE_WAIT`, `TIME_WAIT`, outbound pending bytes, direct memory và hành vi khi peer đóng đột ngột hoặc backend chậm.
6. **Thiết lập ngưỡng vận hành:** Chọn giới hạn kết nối và mức cảnh báo dựa vào điểm bắt đầu mất SLA có khoảng dự phòng, thay vì chọn đúng trần FD lý thuyết.

Một bảng kết quả tối thiểu nên ghi lại: số kết nối đồng thời, open/close mỗi giây, số FD, memory RSS/heap/direct, CPU, latency p99, error/reject rate, thời gian phục hồi và phiên bản OS/Netty. Chỉ so sánh thử nghiệm khi các điều kiện tải và môi trường tương đồng.

## 10. Bài tập ứng dụng

**Tình huống A — TCP server:** Một Netty server có soft limit 32.768 FD, sử dụng 500 FD nền, giữ 2.000 FD dự phòng và mỗi client mới tiêu thụ một FD. Ngân sách xấp xỉ:

\[
32.768 - 500 - 2.000 = 30.268\ \text{kết nối}
\]

Nếu bộ nhớ hoặc CPU chỉ chịu được 18.000 kết nối tại SLA mục tiêu, cấu hình giới hạn chấp nhận nên thấp hơn mức 18.000 theo khoảng dự phòng được kiểm thử. Không kết luận server chỉ chịu 28.232 kết nối vì ví dụ ephemeral port ở phần trước.

**Tình huống B — Netty gateway:** Gateway giữ 8.000 client inbound và tạo một outbound TCP connection riêng cho mỗi client tới cùng IP:port backend. Hãy kiểm tra đồng thời tổng FD (có thể tăng khoảng 16.000 socket chỉ cho các phiên này), bộ nhớ, cổng nguồn khả dụng của gateway, số connection outbound đang hoạt động và `TIME_WAIT`. Sau đó thiết kế lại bằng upstream pool hoặc multiplexing nếu giao thức cho phép.

**Tự kiểm tra:**

1. Vì sao hai client cùng nối đến địa chỉ `203.0.113.20:8080` không tranh chấp cùng một server port?
2. Khi tăng `ulimit -n` nhưng số kết nối chịu tải vẫn không tăng, bạn sẽ đo những tài nguyên nào?
3. Sự khác nhau giữa `EMFILE`, `EADDRNOTAVAIL` và `CLOSE_WAIT` là gì?
4. Vì sao tăng `SO_BACKLOG` không giải quyết được cạn FD?
5. Nếu bộ tạo tải cạn ephemeral port, bạn phân biệt nó với sự cố ở Netty server như thế nào?

**Gợi ý đáp án:** (1) 4-tuple của các kết nối khác nhau. (2) Bộ nhớ kernel/JVM, CPU/EventLoop, buffer, TLS, latency, NAT, tốc độ accept và các ngưỡng ứng dụng. (3) Cạn FD tiến trình; lỗi gán địa chỉ/cổng nguồn khi kết nối; trạng thái peer đã đóng nhưng local chưa hoàn tất đóng. (4) Backlog chứa kết nối đang chờ accept, không làm tăng số FD. (5) Đối chiếu lỗi ở phía generator, dải port và `TIME_WAIT` của nó với FD/Channel/latency thực tế trên server; thử nhiều IP nguồn hoặc tái sử dụng kết nối.

## 11. Ghi nhớ

- **FD thường là ràng buộc trực tiếp với số TCP socket đang mở trong một tiến trình Netty.** Luôn kiểm tra limit của PID chạy service, không chỉ phiên shell.
- **Ephemeral port chủ yếu là tài nguyên cho kết nối outbound** dùng cổng nguồn do OS chọn; không phải trần chung cho mọi kết nối inbound đến một port lắng nghe.
- **TIME_WAIT, NAT và connection churn** có thể khiến client/proxy thất bại khi connect trước khi FD chạm trần; dùng pooling và đo 4-tuple để tìm đúng nguyên nhân.
- **Dung lượng an toàn** phụ thuộc giá trị nhỏ nhất trong các giới hạn FD, bộ nhớ, CPU, yêu cầu nghiệp vụ và tài nguyên mạng; chốt giới hạn bằng số liệu kiểm thử tải và dự phòng sự cố.
