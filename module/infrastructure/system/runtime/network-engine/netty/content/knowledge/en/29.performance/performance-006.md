# TCP_NODELAY, SO_KEEPALIVE và tùy chọn socket theo nhu cầu trong Netty

## 1. Vì sao cấu hình socket quan trọng với hiệu năng?

Khi xây dựng client/server mạng bất đồng bộ bằng **Netty**, độ trễ và độ ổn định của kết nối không chỉ phụ thuộc vào `EventLoop` hay codec. Hệ điều hành còn quản lý TCP send/receive buffer, ACK, retransmission, keepalive và hàng đợi kết nối. Netty cung cấp `ChannelOption` để cấu hình một phần hành vi đó trên `Channel`.

Hai tùy chọn dễ được đề xuất nhất là:

- `TCP_NODELAY`: quyết định có vô hiệu hóa thuật toán Nagle khi gửi các đoạn dữ liệu TCP nhỏ hay không.
- `SO_KEEPALIVE`: bật cơ chế TCP keepalive của hệ điều hành để thăm dò kết nối đã im lặng trong một khoảng thời gian.

Không có một bộ giá trị tối ưu chung cho mọi hệ thống. Một game server gửi gói nhỏ liên tục sẽ khác dịch vụ đồng bộ dữ liệu theo lô; kết nối HTTP ngắn sẽ khác kết nối MQTT/WebSocket tồn tại nhiều giờ. Việc chọn option phải bắt đầu bằng **mục tiêu latency, throughput, kết nối đồng thời và khả năng phát hiện kết nối chết**.

Bài học thuộc chương **Hiệu năng** của module `RUNTIME_NETWORK_ENGINE_NETTY`, gắn các lựa chọn socket với cách Netty vận hành `Channel`, `ChannelPipeline`, `ByteBuf`, backpressure, TLS và `EventLoop`.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích đúng tác dụng và giới hạn của `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_BACKLOG` và một số option liên quan.
2. Đặt option đúng trên server listener, channel được accept và client channel.
3. Phân biệt `TCP_NODELAY` với `flush()`, TCP keepalive với application heartbeat, socket buffer với buffer của Netty.
4. Thiết kế thử nghiệm đo p95/p99 latency, throughput và mức sử dụng tài nguyên trước khi thay đổi cấu hình.
5. Tránh lỗi cấu hình làm giảm throughput, làm đầy hàng đợi outbound hoặc che giấu kết nối đã chết.

## 2. Ba lớp tác động lên đường truyền

Một luồng ghi đơn giản có thể hình dung như sau:

~~~text
Business handler / encoder
          |
    ctx.write(msg)
          v
Netty outbound buffer (chờ flush / chờ writable)
          |
    ctx.flush() / writeAndFlush()
          v
Socket send buffer của hệ điều hành
          |
       TCP stack <------ ACK, congestion control, retransmission
          |
     Mạng / peer TCP
~~~

Ở chiều nhận:

~~~text
Mạng / TCP stack -> Socket receive buffer
                           |
                     Netty transport
                           |
                     ChannelPipeline
                           |
                 frame decoder / handler
~~~

Cần phân biệt:

| Tầng | Điều khiển | Không được hiểu nhầm là |
| --- | --- | --- |
| Netty `write` / `flush` | Khi nào một outbound message được đẩy tiếp xuống transport | TCP peer chắc chắn đã nhận và xử lý |
| `ChannelOption.TCP_NODELAY` | Cách TCP xử lý việc chờ gom dữ liệu nhỏ theo Nagle | Lệnh flush, hoặc tắt mọi cơ chế gom gói của TCP |
| `ChannelOption.SO_SNDBUF` / `SO_RCVBUF` | Kích thước buffer socket phía kernel | `ByteBuf` cấp phát trong JVM hay Netty outbound buffer |
| `WriteBufferWaterMark` | Ngưỡng để `Channel.isWritable()` phản ánh lượng outbound data còn chờ | Kích thước TCP receive window trên đường truyền |
| `SO_KEEPALIVE` | Thăm dò TCP kết nối idle ở kernel | Heartbeat của giao thức ứng dụng hoặc timeout request |

Do đó, kể cả khi `TCP_NODELAY=true`, gọi `ctx.write(msg)` mà không `flush()` vẫn có thể khiến dữ liệu chờ trong Netty. Ngược lại, gọi `writeAndFlush()` không có nghĩa mỗi message trở thành đúng một TCP packet: TCP vẫn có giới hạn MSS, congestion window, lịch chạy của hệ điều hành, TLS record và hành vi driver/NIC.

## 3. `TCP_NODELAY`: giảm chờ do thuật toán Nagle

### 3.1. Thuật toán Nagle giải quyết bài toán gì?

TCP truyền một **luồng bytes**, không giữ ranh giới message của ứng dụng. Nếu mỗi ký tự hoặc trạng thái nhỏ được gửi bằng một gói TCP riêng, tỉ lệ header/bytes hữu ích tăng, làm tăng tải network và CPU.

Khi Nagle được bật, TCP có thể trì hoãn việc gửi các đoạn nhỏ nếu còn dữ liệu trước đó chưa được ACK, nhằm gom chúng thành đoạn lớn hơn. Tác dụng phụ là **độ trễ không mong muốn** với ứng dụng tương tác, đặc biệt khi kết hợp delayed ACK ở peer và nhiều write nhỏ.

Ý nghĩa của `TCP_NODELAY`:

- `true`: tắt Nagle trên TCP socket; dữ liệu nhỏ đủ điều kiện gửi không cần chờ gom vì Nagle.
- `false`: cho phép Nagle; có thể giảm số đoạn TCP nhỏ nhưng đôi khi tăng độ trễ.

**Lưu ý:** `TCP_NODELAY=true` không tắt delayed ACK phía nhận, không vô hiệu hóa TCP congestion control, không cam kết zero latency và không thay thế chiến lược batch/flush hợp lý của ứng dụng.

### 3.2. Khi nào phù hợp?

| Workload | Gợi ý ban đầu | Điều phải đo |
| --- | --- | --- |
| RPC tương tác, game realtime, điều khiển thiết bị, thông điệp nhỏ | Thử `TCP_NODELAY=true` | p95/p99 latency, packets/s, CPU và retransmission |
| Gửi file/luồng dữ liệu lớn, encoder có batch tốt | Thử cả hai cấu hình | Throughput, bytes/packet, CPU, TCP send queue |
| Thông điệp nhỏ phát liên tục với khả năng gom ở tầng ứng dụng | Cân nhắc batch ở application rồi đo `TCP_NODELAY` | Số lần `write`/`flush`, độ trễ hàng đợi, mức sử dụng mạng |
| Hỗn hợp request ngắn và luồng dài | Chia phân nhóm workload để thử nghiệm | Tail latency và throughput của từng nhóm |

Trong nhiều ứng dụng Netty, `TCP_NODELAY=true` là một **điểm khởi đầu hợp lý** cho yêu cầu độ trễ thấp. Nhưng đừng suy ra điều đó là tối ưu tuyệt đối, và đừng dựa vào giả định về giá trị mặc định của mọi phiên bản Netty, JDK hay transport. Hãy **đặt rõ option hoặc đọc lại giá trị** khi cần tính nhất quán.

### 3.3. `TCP_NODELAY` không sửa lỗi flush

Ví dụ:

~~~java
// Chỉ xếp message vào outbound path; chưa yêu cầu flush.
ctx.write(encodedMessage);

// Flush khi batch sẵn sàng.
ctx.flush();

// Nếu cần đẩy ngay qua outbound pipeline:
ctx.writeAndFlush(otherMessage);
~~~

`ctx.writeAndFlush(...)` hoàn thành future thành công cho biết thao tác ghi đã được Netty/transport hoàn tất theo contract của channel; điều đó **không phải ACK ở tầng ứng dụng**. Đừng dùng nó để xác nhận remote business logic đã chạy.

Một encoder gửi 10.000 message nhỏ mỗi giây rồi `writeAndFlush` cho từng message vẫn có overhead lớn dù bật `TCP_NODELAY`. Có thể gom một batch có deadline ngắn phù hợp SLA, dùng `ByteBuf` gộp và flush theo nhịp hợp lý; phải đánh đổi latency với throughput bằng số đo.

## 4. `SO_KEEPALIVE`: thăm dò kết nối TCP idle

TCP không tự động báo ngay khi một peer mất điện, mạng bị ngắt im lặng hoặc NAT/firewall xóa state. Nếu không có traffic, server có thể giữ một kết nối “trông còn sống” trong thời gian dài.

`SO_KEEPALIVE=true` yêu cầu **kernel bật cơ chế TCP keepalive** trên socket đã kết nối. Sau một thời gian không trao đổi dữ liệu theo tiêu chí của TCP stack, kernel có thể gửi keepalive probe và báo lỗi/đóng kết nối nếu peer không phản hồi theo chính sách hệ điều hành.

Điều này khác với yêu cầu “server phải biết sau 30 giây nếu client ngừng phản hồi”:

- Thời gian chờ trước probe, khoảng cách probe và số lần thử chịu ảnh hưởng hệ điều hành, cấu hình sysctl/socket và transport.
- Giá trị mặc định ở một số hệ thống có thể dài **hàng giờ**; `SO_KEEPALIVE=true` tự nó không áp đặt timeout ngắn.
- Probe kiểm tra **đầu cuối TCP**, không kiểm tra ứng dụng phía kia đã xử lý request hay service đang khỏe.
- Một kết nối còn mở và phản hồi TCP keepalive vẫn có thể bị kẹt business handler hoặc sai protocol.
- Ngay cả với keepalive, kết quả đóng kết nối có thể trễ, phụ thuộc mạng và trạng thái kernel.

### 4.1. So với heartbeat ứng dụng và timeout

| Cơ chế | Phát hiện điều gì? | Ví dụ ứng dụng |
| --- | --- | --- |
| `SO_KEEPALIVE` | Peer TCP không phản hồi probe sau thời gian idle và số lần thử của OS | Dọn kết nối TCP mất liên lạc lâu ngày |
| `IdleStateHandler` | Không có read/write hoặc cả hai trong khoảng do ứng dụng đặt trên Netty channel | Phát hiện channel im lặng, kích hoạt logic kiểm tra |
| Ping/Pong tầng giao thức | Peer application có khả năng nhận và trả lời message kiểm tra | WebSocket/MQTT/protocol tùy biến |
| Request deadline / timeout | Một nghiệp vụ không kết thúc trong hạn định | RPC timeout, retry/cancel theo chính sách |

`IdleStateHandler` chỉ phát **sự kiện idle** dựa trên hoạt động mà nó quan sát trong pipeline. Nó **không tự gửi heartbeat**, không tự xác nhận peer còn sống và không tự đóng kết nối nếu ứng dụng chưa xử lý `IdleStateEvent`. Để xác minh application liveness, cần gửi ping hợp lệ và chờ pong theo đúng protocol; sau đó mới cân nhắc đóng channel. Nếu `EventLoop` bị block, cả lịch kiểm tra idle cũng có thể chậm.

### 4.2. Khi nào bật?

`SO_KEEPALIVE` phù hợp cho kết nối TCP sống lâu, có thể idle nhiều phút/giờ và cần dọn socket đã đứt đường truyền. Với kết nối ngắn, request-response có deadline rõ ràng, lợi ích thường nhỏ hơn.

Không áp thời gian keepalive quá ngắn theo cảm tính: nhiều kết nối đồng thời tạo thêm probe; NAT, thiết bị di động và mạng không ổn định có thể gây false positive hoặc hao pin. Hãy đối chiếu SLA phát hiện peer chết, giới hạn idle của load balancer/NAT, số lượng kết nối và chính sách heartbeat ứng dụng.

**Tùy chọn điều chỉnh thời gian:** `ChannelOption.SO_KEEPALIVE` là một giá trị boolean, không cung cấp thời gian idle/interval/count. Trên Linux với native epoll transport, Netty có một số tùy chọn riêng như `EpollChannelOption.TCP_KEEPIDLE`, `TCP_KEEPINTVL`, `TCP_KEEPCNT`; tính khả dụng phụ thuộc phiên bản Netty, kernel và transport. Không sử dụng chúng trên `NioSocketChannel` rồi cho rằng đã có hiệu lực. Ở môi trường khác, có thể phải dùng cấu hình hệ điều hành hoặc API tương ứng và kiểm tra hỗ trợ thực tế.

## 5. Đặt option đúng vào loại channel

Netty có ba vị trí cấu hình phổ biến:

~~~text
ServerBootstrap
  .option(...)       -> listening server channel (ví dụ NioServerSocketChannel)
  .childOption(...)  -> từng accepted SocketChannel
  .childHandler(...) -> pipeline cho accepted channel

Bootstrap
  .option(...)       -> outgoing client SocketChannel
  .handler(...)      -> pipeline client
~~~

Bảng lựa chọn:

| Option | Vị trí điển hình | Tác động chính |
| --- | --- | --- |
| `TCP_NODELAY` | `childOption` server; `option` client | Bật/tắt Nagle trên TCP connected socket |
| `SO_KEEPALIVE` | `childOption` server; `option` client | Bật TCP keepalive trên TCP connected socket |
| `SO_SNDBUF` | `childOption` server; `option` client | Kích thước socket send buffer ở kernel |
| `SO_RCVBUF` | `childOption` server; `option` client | Kích thước socket receive buffer ở kernel |
| `SO_BACKLOG` | `option` của `ServerBootstrap` | Hàng đợi kết nối chờ accept; chịu giới hạn OS |
| `SO_REUSEADDR` | Thường `option` của server trước `bind` (theo khả năng transport/OS) | Cho phép một số cách tái sử dụng địa chỉ/port khi bind |
| `CONNECT_TIMEOUT_MILLIS` | `option` client | Giới hạn thời gian thao tác connect do Netty quản lý |
| `WRITE_BUFFER_WATER_MARK` | `childOption` server; `option` client | Ngưỡng outbound buffer của Netty để báo writable/unwritable |

Đặt `TCP_NODELAY` vào `ServerBootstrap.option(...)` của listening `NioServerSocketChannel` là sai đối tượng: listener không phải TCP data socket đã kết nối. Tùy version, Netty có thể cảnh báo option không được hỗ trợ; đừng xem lời gọi cấu hình xuất hiện trong mã là bằng chứng đã áp dụng.

Với `SO_RCVBUF`, một số OS có quy tắc riêng về kích thước receive buffer của listener và socket con. Nếu sizing ảnh hưởng TCP window scaling hoặc connection setup, cần xác minh behavior thực tế từ transport và socket ở máy đích, thay vì giả định `childOption` giải quyết mọi trường hợp.

## 6. Ví dụ Netty server: cấu hình có chủ đích

Ví dụ TCP echo server nhỏ để minh họa cách gắn option; đây là demo vận hành trong môi trường thử nghiệm, chưa bao gồm framing, authentication, rate limiting và chính sách timeout cho production.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SocketOptionServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128) // Listener
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Handler tự giải phóng inbound msg;
                                    // retain để chuyển quyền sở hữu sang outbound.
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx,
                                    Throwable cause) {
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            bootstrap.bind(9000).sync().channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Các điểm phải hiểu:

1. `SO_BACKLOG` áp lên server listener trước `bind`; giá trị hiệu dụng còn tùy OS và kernel backlog limit.
2. `TCP_NODELAY` và `SO_KEEPALIVE` áp lên **accepted socket** qua `childOption`.
3. `WriteBufferWaterMark(32 KiB, 64 KiB)` là ngưỡng thấp/cao của **Netty outbound buffer**, không phải `SO_SNDBUF` kernel. Nó ảnh hưởng `isWritable()`, không tự điều tiết lượng dữ liệu ứng dụng sinh ra.
4. `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message inbound sau callback. `msg.retain()` trong echo demo là cần thiết để buffer còn sống khi được ghi outbound; nếu app thật dùng handler sở hữu khác, cần quản lý reference counting theo contract riêng.
5. Echo server không phân biệt request/frame vì TCP là luồng bytes. Ứng dụng thật nên thêm `LengthFieldBasedFrameDecoder` hoặc codec tương ứng, tránh dựa vào một lần `channelRead` là một thông điệp hoàn chỉnh.
6. Không có xử lý nặng/blocking trong callback trên `EventLoop`; chuyển tác vụ blocking sang executor phù hợp nếu business logic yêu cầu.

Ví dụ client ngắn gọn:

~~~java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
    .handler(clientInitializer);

// Sau khi clientGroup và clientInitializer được tạo phù hợp:
// ChannelFuture connect = client.connect("127.0.0.1", 9000);
~~~

Trong đoạn client, `CONNECT_TIMEOUT_MILLIS=5000` giới hạn việc thiết lập kết nối; nó không phải timeout đọc response hay cơ chế phát hiện idle. Ví dụ dùng biến `clientGroup` và `clientInitializer` đã được khởi tạo trong ứng dụng, không phải chương trình Java độc lập hoàn chỉnh.

### 6.1. Kiểm tra option có được áp dụng

Sau khi channel được tạo, có thể đọc option từ config của **channel thực**:

~~~java
Boolean noDelay = channel.config().getOption(ChannelOption.TCP_NODELAY);
Boolean keepAlive = channel.config().getOption(ChannelOption.SO_KEEPALIVE);
Integer sendBuffer = channel.config().getOption(ChannelOption.SO_SNDBUF);
~~~

Ví dụ trên giả định `channel` là TCP `SocketChannel`, không phải server listener. `getOption` có thể trả về `null` đối với option không được hỗ trợ; giá trị buffer quan sát có thể khác số yêu cầu vì kernel điều chỉnh, giới hạn hoặc nhân hệ số theo nền tảng. Kết quả thật cần đối chiếu với OS và runtime, đặc biệt khi triển khai nhiều transport.

## 7. `SO_SNDBUF`, `SO_RCVBUF`: đừng nhầm kích thước buffer

`SO_SNDBUF` và `SO_RCVBUF` điều khiển cấu hình socket buffer ở hệ điều hành. Chúng có thể ảnh hưởng throughput và lượng dữ liệu outstanding; nhưng tăng buffer không tự động làm mạng nhanh hơn.

Một chỉ dẫn sơ bộ khi phân tích đường truyền có bandwidth-delay product (BDP):

`BDP (bytes) = bandwidth (bits/s) × RTT (s) / 8`

Ví dụ đường truyền `100 Mbit/s`, `RTT = 40 ms`:

`100.000.000 × 0,04 / 8 = 500.000 bytes`, xấp xỉ `488 KiB` dữ liệu in-flight để có thể lấp đầy đường truyền theo mô hình đơn giản.

BDP **không phải** công thức cứng để đặt `SO_SNDBUF/SO_RCVBUF`. Kernel TCP có window scaling, congestion control, autotuning, giới hạn tài nguyên, overhead bộ nhớ và ảnh hưởng từ ứng dụng. Giá trị OS báo lại cũng có thể khác giá trị cấu hình. Cần kiểm tra effective buffer, throughput và TCP window trước khi tối ưu.

| Triệu chứng | Hướng kiểm tra | Không nên vội làm |
| --- | --- | --- |
| Throughput kém trên đường truyền RTT cao | Bandwidth, RTT, congestion window, receive window, socket buffer, application flush | Tăng buffer thật lớn ngay |
| RAM tăng theo số kết nối | Số socket, kernel buffer, Netty outbound queue, pooled `ByteBuf` | Cấp buffer tối đa cho mọi socket |
| Ghi dồn khi peer chậm | `Channel.isWritable()`, outbound pending bytes, application queue, backpressure | Chỉ tăng `SO_SNDBUF` để che tình trạng kẹt |
| Nhận message trễ | Frame decoder, `AUTO_READ`, handler blocking, EventLoop lag, TCP behavior | Quy hết cho `SO_RCVBUF` |

**Phân biệt ba khái niệm:**

- Socket send/receive buffer là tài nguyên trong kernel TCP.
- `ByteBuf` và allocator (pool/direct memory) thuộc hệ sinh thái Netty/JVM.
- `ChannelOutboundBuffer` và watermarks phản ánh dữ liệu đang chờ ghi ở pipeline Netty.

Chúng tương tác nhưng không cùng một bộ nhớ, và không thể tùy tiện thay thế nhau.

## 8. Một số option hữu ích khác

### 8.1. `SO_BACKLOG`

`SO_BACKLOG` là gợi ý về độ dài hàng đợi kết nối chờ accept của listening socket; kernel có thể giới hạn hoặc diễn giải theo mô hình hàng đợi riêng. Nó hữu ích khi có burst kết nối, nhưng không bù được boss `EventLoop` bị block, giới hạn file descriptor, SYN flood hay tài nguyên xử lý không đủ.

Quan sát kết nối bị từ chối, accept rate và saturation trước khi tăng backlog. Tránh kết luận backlog càng lớn càng tốt, vì nó có thể giữ kết nối chờ lâu hơn mà không cải thiện thời gian xử lý thật.

### 8.2. `SO_REUSEADDR`

`SO_REUSEADDR` có thể hỗ trợ bind lại địa chỉ/port trong một số trạng thái socket hoặc xử lý phát triển/restart service, nhưng ý nghĩa chính xác khác nhau giữa Linux, Windows và transport. Không coi đây là cách chắc chắn để hai server độc lập cùng listen một địa chỉ/port. `SO_REUSEPORT` (nếu môi trường hỗ trợ) là cơ chế khác và cần đánh giá riêng.

### 8.3. `SO_LINGER` và đóng kết nối

`SO_LINGER` liên quan cách kernel xử lý dữ liệu chưa gửi khi close socket; một số chế độ có thể làm close chặn hoặc dẫn đến reset thay vì graceful close, tùy OS và thời điểm. Không dùng `SO_LINGER` như một cách “tăng tốc” chung. Muốn shutdown chuẩn: ngừng nhận việc mới, xử lý outbound pending, chờ promise hoặc deadline hợp lý rồi đóng channel theo protocol.

### 8.4. `AUTO_READ` và `WRITE_BUFFER_WATER_MARK`

Đây là option/cấu hình **Netty**, không phải thuật toán Nagle hay buffer TCP:

- `AUTO_READ=false` yêu cầu ứng dụng chủ động `ctx.read()`/`channel.read()` theo cơ chế của transport để nhận tiếp các sự kiện read; có thể dùng trong backpressure nếu thiết kế đúng.
- `WRITE_BUFFER_WATER_MARK` chỉ báo `isWritable()` dựa trên số bytes pending của Netty. Khi cao hơn high watermark, channel thường chuyển sang unwritable; khi giảm xuống dưới low watermark, trở lại writable.

Cả hai không tự ngăn code nghiệp vụ tiếp tục đưa vô hạn message vào queue. Ví dụ tại `channelWritabilityChanged`, nhà sản xuất dữ liệu có thể tạm dừng/resume theo `isWritable()` và cần tránh tạo thêm message khi upstream vẫn đang bị chặn.

## 9. Các anti-pattern phổ biến

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| `ServerBootstrap.option(TCP_NODELAY, true)` để cấu hình client accepted | Option sai loại channel, có thể bị bỏ qua | Dùng `childOption` và đọc lại effective config |
| Bật `SO_KEEPALIVE` rồi mong thấy peer chết sau 15 giây | Kết nối hỏng có thể tồn tại rất lâu | Dùng protocol ping/pong, deadline và tuning OS khi phù hợp |
| Đặt `TCP_NODELAY=true` để thay `flush()` | Bytes vẫn có thể chờ trong outbound buffer của Netty | Lựa chọn rõ `write`/`flush`/`writeAndFlush` theo batch và SLA |
| `writeAndFlush` từng byte rồi coi là tối ưu latency | Nhiều syscall, tiny packets, CPU tăng | Batch hợp lý, đo p99 latency cùng throughput |
| Tăng `SO_SNDBUF`/`SO_RCVBUF` cho mọi socket | Kernel memory tăng mạnh theo số kết nối | Đo workload và giới hạn tài nguyên tổng thể |
| Đo mỗi throughput trung bình | Bỏ qua tail latency và hàng đợi | Theo dõi p50/p95/p99, lỗi, timeouts, resource saturation |
| Chỉ đo ở localhost | Không thấy RTT, packet loss, NAT, load balancer, TCP congestion | Kiểm thử thêm mạng có RTT/jitter/loss gần production |
| Chỉ nhìn kết quả `ChannelFuture` write | Không biết peer application đã xử lý | Dùng ACK/response ở tầng giao thức |

## 10. Tình huống thực tế: chọn option theo workload

### Tình huống A — Game server cập nhật vị trí 20 lần/giây

Thông điệp thường nhỏ; thời gian từ input đến update quan trọng. Bắt đầu thử với `TCP_NODELAY=true`, flush theo mỗi tick/batch phù hợp; đo p99 latency và packets/s ở mạng có RTT thực tế. Chỉ bật `SO_KEEPALIVE` khi cần dọn socket idle lâu; để phát hiện người chơi ngắt kết nối nhanh, dùng heartbeat/deadline ở protocol.

### Tình huống B — Dịch vụ upload khối dữ liệu lớn

Thông điệp lớn hoặc streaming, throughput/CPU thường đáng quan tâm hơn vài mili giây của từng write. Thử kích thước chunk, write batching và flow control trước; đánh giá `SO_SNDBUF`/`SO_RCVBUF` theo RTT, bandwidth và kernel autotuning. `TCP_NODELAY` vẫn có thể dùng nhưng lợi ích với large writes phải chứng minh bằng đo đạc.

### Tình huống C — Kết nối IoT lâu dài nhưng rất ít gửi dữ liệu

`SO_KEEPALIVE` hỗ trợ phát hiện những socket TCP mất đường truyền sau khoảng idle theo OS. Nếu gateway/load balancer cắt kết nối idle sớm, cần tìm hiểu chính sách trung gian và thiết kế heartbeat có giới hạn, tránh đánh thức thiết bị quá thường xuyên. `IdleStateHandler` có thể lên lịch phát ping và theo dõi pong theo protocol; không phải mọi thiết bị đều hỗ trợ ping giống nhau.

## 11. Quy trình benchmark trước khi thay option

Một quy trình đánh giá có thể lặp lại:

1. **Ghi baseline.** Xác nhận Netty version, transport (NIO/epoll/kqueue), JDK, kernel, network RTT, TLS on/off, số connections, message size, request rate, codec, loại flush và cấu hình socket đang có hiệu lực.
2. **Xác định SLO.** Ví dụ p99 end-to-end latency ở mức tải mục tiêu; error/timeout rate; throughput tối thiểu; ngân sách CPU/RAM. Không chỉ tối ưu một con số.
3. **Đổi một biến mỗi lần.** Chạy bộ A/B với `TCP_NODELAY=true/false` và cố định các biến còn lại; tiếp tục với keepalive/timeout và socket buffers nếu có lý do cụ thể.
4. **Tạo tải đại diện.** Dùng nhiều kết nối, message nhỏ/lớn, burst, client chậm và mạng có delay/loss. Làm warm-up JVM; lặp lại nhiều lần và loại trừ nhiễu hệ thống.
5. **Đo nhiều lớp.** Theo dõi request p50/p95/p99, timeout, throughput, packets/s, retransmission, send/receive queue, CPU, GC, direct memory, `EventLoop` lag, `isWritable()` và số pending writes.
6. **Kiểm tra kết quả và rollback.** Chỉ giữ thay đổi nếu mục tiêu cải thiện nhất quán mà không gây regressions quan trọng; ghi rõ hoàn cảnh hiệu lực và giám sát sau triển khai.

Ví dụ ma trận thử nghiệm:

| Case | `TCP_NODELAY` | Payload | RTT giả lập | Chỉ số trọng tâm |
| --- | --- | --- | --- | --- |
| A | false | 64 bytes | 1 ms | Baseline p99, packets/s |
| B | true | 64 bytes | 1 ms | Thay đổi p99 và CPU |
| C | false | 64 bytes | 60 ms | Ảnh hưởng Nagle/delayed ACK |
| D | true | 64 bytes | 60 ms | Độ trễ, packets/s, retransmission |
| E | true/false | 64 KiB | 60 ms | Throughput, CPU, queue và TCP window |

Giữ nguyên thuật toán flush giữa A và B nếu đang muốn tách riêng tác động của Nagle. Sau đó mới thử thay đổi chính sách batch/flush. Với keepalive, một phép thử riêng phải tạo **idle TCP connections** rồi mô phỏng mất đường truyền im lặng và đo thời gian phát hiện; đóng graceful bằng FIN không kiểm tra được kịch bản đó.

**Dụng cụ hỗ trợ:** metrics ứng dụng, Netty `ChannelFuture` và `channelWritabilityChanged`, profiler/JFR, OS counters (ví dụ `ss -ti` trên Linux), packet capture với dữ liệu giả lập và traffic shaping trong môi trường thử nghiệm. Không suy luận về behavior chỉ từ log `WRITE`.

## 12. Bài tập thực hành

### Bài tập 1 — Đọc option chính xác

Tạo một server với `SO_BACKLOG=128`, `TCP_NODELAY=true` và `SO_KEEPALIVE=true` trên accepted channels. Trong `channelActive` của accepted channel, gọi `config().getOption(...)` để xác nhận hai option client socket. Đặt sai `TCP_NODELAY` bằng `ServerBootstrap.option(...)` ở một thí nghiệm riêng và so sánh warning/giá trị thực với cách đúng. Không dùng giả định từ câu lệnh cấu hình.

### Bài tập 2 — Nagle và flush

Tạo client gửi 100 message giả lập, mỗi message 16–64 bytes, với deadline và cùng mẫu tải. Đo p99 end-to-end response time cho bốn trường hợp: `TCP_NODELAY=false/true` × `writeAndFlush từng message`/`batch nhỏ + flush`. Lặp lại trên mạng có RTT khác nhau. Giải thích vì sao kết quả có thể khác với trực giác “bật NODELAY luôn tốt hơn”.

### Bài tập 3 — Keepalive so với heartbeat

Tạo kết nối idle với `SO_KEEPALIVE=true`, đo thời gian phát hiện khi đường truyền bị ngắt im lặng (dùng mô phỏng mạng). Sau đó áp dụng `IdleStateHandler` và cơ chế ping/pong phù hợp protocol, đo latency phát hiện theo SLA. So sánh tác động đến overhead và số false positives.

### Bài tập 4 — Backpressure và socket buffer

Cho client đọc chậm, server phát dữ liệu đều. Theo dõi `isWritable()` và pending outbound data khi thay `SO_SNDBUF`, `WriteBufferWaterMark` và quy tắc dừng nguồn phát. Trả lời: tùy chọn nào là buffer của kernel, tùy chọn nào giới hạn tín hiệu writable của Netty, và khi nào ứng dụng phải chủ động giảm tốc độ?

## 13. Checklist trước khi triển khai

- [ ] Đã xác định workload, SLO và transport sẽ chạy?
- [ ] `TCP_NODELAY` cấu hình trên **connected socket** đúng vị trí?
- [ ] `write`/`flush` có batch policy phù hợp với độ trễ mục tiêu?
- [ ] `SO_KEEPALIVE` chỉ được dùng để hỗ trợ TCP liveness, có heartbeat/deadline nghiệp vụ nếu cần?
- [ ] Đã kiểm tra kernel default, khả năng hỗ trợ option và giá trị hiệu dụng?
- [ ] `SO_SNDBUF`/`SO_RCVBUF` được xem xét cùng RTT, window, autotuning và RAM tổng thể?
- [ ] `WRITE_BUFFER_WATER_MARK` đi kèm cách xử lý `isWritable()`/backpressure?
- [ ] Thử nghiệm có traffic thực tế, tail latency, packet metrics và trường hợp client chậm?
- [ ] Có đường rollback khi option gây tăng timeout, CPU hoặc queue?

## 14. Ghi nhớ

- `TCP_NODELAY=true` **tắt Nagle**: có thể cải thiện latency cho message nhỏ nhưng tăng packets/s và overhead; không thay `flush`.
- `SO_KEEPALIVE=true` bật **TCP keepalive của OS**, không đảm bảo phát hiện peer chết nhanh hoặc xác nhận ứng dụng còn xử lý.
- Server Netty dùng `option` cho listener, `childOption` cho accepted sockets; client dùng `Bootstrap.option`.
- `SO_SNDBUF`/`SO_RCVBUF` là socket buffer **kernel**; `ByteBuf` và `WRITE_BUFFER_WATER_MARK` là vấn đề ở tầng Netty/JVM.
- Benchmark thực tế theo SLO và đo p99/throughput/tài nguyên đáng tin hơn áp dụng các cấu hình “tối ưu” theo truyền miệng.

## Tài liệu tham khảo

- Netty 4.1 API: `ChannelOption` — https://netty.io/4.1/api/io/netty/channel/ChannelOption.html
- Netty 4.1 API: `ServerBootstrap` — https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html
- Netty 4.1 API: `Bootstrap` — https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html
- Netty 4.1 API: `WriteBufferWaterMark` — https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html
- Netty 4.1 API: `IdleStateHandler` — https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Linux manual: `tcp(7)` — https://man7.org/linux/man-pages/man7/tcp.7.html
- Linux manual: `socket(7)` — https://man7.org/linux/man-pages/man7/socket.7.html
