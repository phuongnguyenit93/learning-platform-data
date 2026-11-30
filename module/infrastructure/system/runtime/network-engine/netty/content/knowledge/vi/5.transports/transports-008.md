# Level-triggered, edge-triggered và ý nghĩa khi dùng transport native

## 1. Bài toán: dữ liệu còn trong socket nhưng server không đọc tiếp

Một TCP client gửi 8 KiB dữ liệu. Server nhận thông báo socket **có thể đọc**, nhưng chỉ đọc 4 KiB rồi quay lại đợi sự kiện mới. Nếu cơ chế thông báo là **level-triggered (LT)**, hệ điều hành vẫn nhận thấy socket còn dữ liệu và thường tiếp tục báo có thể đọc. Nếu cơ chế thông báo là **edge-triggered (ET)**, chương trình có thể không nhận thêm thông báo chỉ vì 4 KiB cũ vẫn nằm trong buffer: nếu không có chuyển biến liên quan, việc đợi sự kiện mới có thể kéo dài vô thời hạn.

Sự khác biệt này ảnh hưởng trực tiếp tới thiết kế vòng lặp I/O của một hệ thống nhiều kết nối. Đây cũng là một lý do framework **Netty** phải quản lý thao tác đọc/ghi, đăng ký sự kiện và lịch xử lý thay cho business handler.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, người học xây dựng client/server bất đồng bộ với **EventLoop**, **Channel**, **ChannelPipeline**, codec và transport **TCP/UDP**, đồng thời quản lý **ByteBuf**, reference counting, backpressure, TLS và kiểm thử **EmbeddedChannel**. Bài này thuộc chương **Transport**, tập trung vào:

- Sự kiện **readiness** của socket được phát ra theo **mức trạng thái** hay **cạnh thay đổi**.
- Hệ quả khi dùng transport native **epoll** trên Linux và **kqueue** trên macOS/BSD.
- Vì sao thao tác đọc/ghi không chặn cần xử lý **partial I/O**, **EAGAIN/EWOULDBLOCK**, giới hạn công việc mỗi vòng và cơ chế đọc lại.
- Lý do **không nên tự áp dụng quy tắc đọc socket thô** vào một Netty business handler đã nhận dữ liệu qua pipeline.

**Phạm vi phiên bản:** Những đoạn cấu hình **EpollMode.EDGE_TRIGGERED / LEVEL_TRIGGERED** trong bài dùng API **Netty 4.1.x**. Ở **Netty 4.2.x**, tài liệu API ghi transport epoll dùng **level-triggered**, còn **EpollChannelOption.EPOLL_MODE** đã deprecated và không còn thay đổi chế độ. Đây là khác biệt có thể ảnh hưởng hành vi; phải đối chiếu đúng phiên bản đang triển khai.

### Mục tiêu học tập

Sau khi học, bạn có thể giải thích và thực hành:

1. Phân biệt **readiness**, **message boundary** và **completion** của thao tác I/O.
2. Mô phỏng được LT và ET khi socket chỉ được đọc một phần.
3. Viết được quy tắc **đọc đến khi hết dữ liệu sẵn có** đối với ET ở tầng native, đồng thời biết giữ tính công bằng giữa các Channel.
4. Xác định đúng cách Netty 4.1 cấu hình epoll mode trước khi Channel đăng ký với EventLoop.
5. Lựa chọn transport phù hợp, kiểm tra **AUTO_READ**, backpressure, codec và kết quả kiểm thử trên socket thật.

## 2. Readiness là gì?

Trong I/O không chặn (*non-blocking I/O*), socket có thể tạm thời không đọc hoặc ghi thêm được. Thay vì gọi **read()** rồi đứng chờ trong mỗi thread, EventLoop đăng ký với cơ chế thông báo của hệ điều hành để biết khi nào thao tác có khả năng tiến triển.

- **Read-ready**: socket có thể đọc mà không phải chờ theo cách blocking thông thường; với TCP, trạng thái này có thể xuất hiện khi có byte chờ đọc, có EOF hoặc có điều kiện lỗi cần xử lý.
- **Write-ready**: socket hiện có khả năng nhận thêm dữ liệu gửi; không có nghĩa một message đã được chuyển đến peer.
- **Accept-ready**: listening socket có kết nối mới chờ được chấp nhận; không có nghĩa handler nghiệp vụ đã xử lý một request.

**Một tín hiệu read-ready không đồng nghĩa một thông điệp ứng dụng hoàn chỉnh.** TCP là dòng byte; message có thể bị chia qua nhiều lần read hoặc nhiều message cùng nằm trong một lần read. UDP giữ ranh giới từng datagram đã được nhận, nhưng vẫn có thể bị drop hoặc truncation tùy kích thước buffer và transport.

Đối với Netty, **ChannelFuture** trả về từ **writeAndFlush(...)** thể hiện kết quả ghi theo ngữ nghĩa pipeline/transport; nó không phải read-ready, cũng không phải ACK nghiệp vụ. Ba khái niệm **sẵn sàng**, **hoàn tất ghi cục bộ** và **peer đã xử lý request** phải được tách riêng.

## 3. Level-triggered: tiếp tục thông báo khi điều kiện vẫn đúng

**Level-triggered (LT)** xem một socket là sẵn sàng **chừng nào điều kiện readiness vẫn tồn tại**. Ví dụ, khi còn byte chưa đọc trong buffer nhận, vòng chờ I/O tiếp theo có thể lại thấy socket read-ready, ngay cả khi chưa có byte mới đến từ mạng.

~~~text
Giả sử socket đã nhận 8 KiB dữ liệu.

Thời điểm      Buffer nhận còn lại          Kết quả quan sát trong LT
----------     ------------------------     ---------------------------
t0             8 KiB                         read-ready
t1             Server đọc 4 KiB               còn 4 KiB
t2             Server đợi sự kiện tiếp        vẫn có thể nhận read-ready
t3             Server đọc thêm 4 KiB          còn 0 KiB
t4             Server đợi sự kiện tiếp        không còn read-ready do byte cũ
~~~

Trong Linux **epoll**, hành vi mặc định của **epoll ở cấp hệ điều hành khi không đặt EPOLLET** là LT. Lúc này có thể hình dung bộ phân phối sự kiện đang theo dõi điều kiện **“socket hiện có thể đọc hay không?”**.

Ưu điểm của LT là dễ suy luận khi một vòng đọc dừng trước khi vét hết dữ liệu: còn dữ liệu sẵn có thì nguồn sự kiện có thể tiếp tục được báo. Đổi lại, nếu không điều tiết interest phù hợp, một socket luôn writable hoặc luôn còn dữ liệu có thể xuất hiện lặp đi lặp lại trong danh sách ready.

**LT không sửa được logic ứng dụng thiếu framing, không tự làm handler thread-safe và không cung cấp backpressure đầu cuối.** Nếu handler đọc một đoạn byte rồi giả định đó là trọn message TCP, logic vẫn sai.

## 4. Edge-triggered: ưu tiên thông báo khi trạng thái thay đổi

**Edge-triggered (ET)** tập trung vào **sự kiện chuyển biến** của trạng thái I/O. Với Linux epoll có **EPOLLET**, không thể dựa vào việc buffer vẫn còn dữ liệu để chắc chắn sẽ được báo read-ready thêm một lần nữa.

~~~text
Giả sử socket đã nhận 8 KiB dữ liệu.

Thời điểm      Buffer nhận còn lại          Kết quả quan sát trong ET
----------     ------------------------     ---------------------------
t0             8 KiB                         có notification read-ready
t1             Server đọc 4 KiB               còn 4 KiB
t2             Server đợi một edge mới        có thể không được đánh thức
t3             Không có dữ liệu mới đến       4 KiB cũ vẫn chờ đọc
~~~

Sự cố dễ mắc phải là **mất cơ hội xử lý**, không phải hệ điều hành đã “xóa” 4 KiB còn lại. Dữ liệu vẫn có thể đang ở socket buffer; chính ứng dụng đã quay lại chờ một sự kiện mà nó không được bảo đảm sẽ đến.

**Một lưu ý tinh tế:** ET **không có nghĩa chỉ được đúng một notification trong suốt thời gian socket đang ready**. Hệ điều hành có thể phát thêm các sự kiện trong nhiều tình huống, ví dụ khi byte mới đến. Lỗi nằm ở giả định **“nếu chưa đọc hết, lần sau chắc chắn sẽ có một notification khác”**. Không được dựa vào điều đó.

### Sơ đồ đối chiếu

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Kernel socket buffer
    participant L as Vòng chờ LT
    participant E as Vòng chờ ET
    C->>K: Gửi 8 KiB
    K-->>L: Read-ready
    L->>K: Read 4 KiB
    Note over K: Còn 4 KiB
    K-->>L: Có thể tiếp tục read-ready
    K-->>E: Edge báo read-ready
    E->>K: Read 4 KiB rồi dừng
    Note over E: Chờ edge khác có thể treo
    Note over K: 4 KiB còn lại chưa được đọc
~~~

Hai nhánh trong sơ đồ là **hai giả lập riêng biệt trên cùng dữ liệu đầu vào**, không phải hai EventLoop cùng đọc một socket trong chương trình thật.

## 5. Quy tắc quan trọng với ET: đọc/ghi đến khi không thể tiến triển

Khi trực tiếp dùng **EPOLLET** trong Linux, mô hình đáng tin cậy là:

1. Đặt file descriptor ở chế độ **non-blocking**.
2. Khi nhận read-ready, tiếp tục **read/recv** cho đến khi không còn dữ liệu sẵn có và thao tác trả **EAGAIN** hoặc **EWOULDBLOCK**, hoặc đạt một trạng thái kết thúc như EOF/lỗi.
3. Khi có dữ liệu chờ ghi, tiếp tục **write/send** cho đến khi đã ghi đủ hoặc thao tác trả EAGAIN/EWOULDBLOCK; giữ phần chưa ghi trong hàng đợi, có giới hạn bộ nhớ.
4. Chỉ quay lại ngủ đợi sự kiện tiếp theo khi đã xử lý trạng thái đọc/ghi chưa hoàn thành một cách an toàn, hoặc có cơ chế ghi nhớ và tự lên lịch xử lý phần việc còn lại.

**EAGAIN/EWOULDBLOCK** thường biểu thị rằng một thao tác non-blocking hiện **không thể hoàn thành ngay**; bản thân chúng không phải lỗi mạng nghiêm trọng. **EINTR** (nếu gặp ở API native) có thể cần retry phù hợp. Với TCP, **read trả 0** không đồng nghĩa **EOF** trong Java NIO non-blocking; **read trả -1** mới là dấu hiệu đóng phía đọc theo quy ước Java NIO.

### Mã giả của một read loop native

~~~c
// Minh họa POSIX/Linux: fd đã ở chế độ O_NONBLOCK.
// Xử lý EPOLLIN; không phải mã có thể copy nguyên vào Java Netty.
for (;;) {
    ssize_t n = recv(fd, buffer, capacity, 0);

    if (n > 0) {
        process_bytes(buffer, (size_t) n);
        continue;                // Còn khả năng có dữ liệu chờ.
    }
    if (n == 0) {
        handle_peer_eof();       // Với TCP: peer đóng chiều ghi.
        break;
    }
    if (errno == EINTR) {
        continue;                // Syscall bị ngắt, thử lại.
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        break;                   // Tạm hết dữ liệu sẵn có.
    }

    handle_socket_error(errno);
    break;
}
~~~

**Không áp dụng nguyên xi mã giả TCP trên cho UDP:** với datagram socket, payload có thể dài **0 byte** và vẫn là một datagram hợp lệ; một lần **recv** thông thường nhận một datagram. Trong chế độ ET, cần xử lý các datagram chờ nhận cho đến khi chạm điều kiện không thể nhận tiếp, đồng thời tuân thủ chính sách kích thước datagram. Chỉ dừng vì nhận được một datagram rỗng sẽ là lỗi.

### Partial write và event ghi

Giả sử ứng dụng muốn ghi 64 KiB nhưng socket chỉ nhận được 12 KiB trong lần ghi đầu. **52 KiB còn lại phải được giữ** cùng offset đúng để ghi tiếp khi socket đủ khả năng. Trong ET, một lần thông báo write-ready không bảo đảm có thể gửi toàn bộ dữ liệu trong một syscall.

~~~text
Message cần gửi: [================================] 64 KiB
Lần write #1:   [======]                            12 KiB
Chưa gửi:               [==========================] 52 KiB
Lần tiếp theo:          tiếp tục từ offset 12 KiB
~~~

Đăng ký theo dõi writable liên tục dù **không còn dữ liệu chờ** có thể gây nhiều lần thức dậy không cần thiết, nhất là với LT vì socket thường xuyên writable. Trong chương trình dùng epoll trực tiếp, chỉ bật quan tâm sự kiện ghi khi cần thiết và tắt/điều chỉnh phù hợp sau khi gửi hết; để framework Netty quản lý nếu đang dùng API Channel.

### Accept cũng có quy tắc tương tự

Listening socket dùng EPOLLET có thể nhận nhiều kết nối chờ accept trong một lần báo ready. Vòng accept native phải tiếp nhận **đến khi tạm hết kết nối sẵn có** (thường được báo bằng EAGAIN/EWOULDBLOCK) hoặc lưu trạng thái và lên lịch xử lý tiếp đúng cách. Chỉ accept một kết nối rồi ngủ chờ edge mới có thể khiến kết nối khác còn đọng trong hàng đợi.

## 6. Bài toán thứ hai: drain đến EAGAIN có thể làm đói kết nối khác

Nếu một client liên tục gửi dữ liệu, việc cố đọc “đến khi hết” trên cùng socket có thể kéo dài và chiếm CPU EventLoop. Một server phục vụ nhiều Channel cần bảo đảm **fairness**: không để một kết nối bận rộn độc chiếm vòng lặp.

Hai mục tiêu phải đồng thời thỏa mãn:

- **Không bỏ quên dữ liệu trong ET:** khi dừng đọc trước EAGAIN, EventLoop hoặc framework phải **ghi nhớ Channel còn việc** và tự sắp lịch tiếp tục, hoặc dùng cơ chế điều chỉnh interest/re-arm hợp lệ.
- **Không giữ EventLoop quá lâu:** giới hạn thời gian, số lần đọc hoặc số byte xử lý mỗi lượt, rồi nhường CPU cho Channel/tác vụ khác.

Trong Netty, những phần này thuộc trách nhiệm của **transport, RecvByteBufAllocator, EventLoop và cơ chế read scheduling**. Business handler thường nhận **ByteBuf** hoặc **message đã decode** và không cần tự viết vòng epoll_wait/recv.

**Đừng đồng nhất “handler xử lý hết message đang có” với “kernel socket đã được drain tới EAGAIN”.** Handler đứng ở tầng pipeline; transport phía dưới đã nhận byte, chọn số lần đọc và chuyển inbound events lên trên theo chính sách của Netty.

## 7. Ba transport phổ biến trong Netty và khác biệt phiên bản

| Transport | Môi trường | Cơ chế nền | Điều ứng dụng cần nhớ |
| --- | --- | --- | --- |
| **NIO transport** | Java/JDK trên nhiều hệ điều hành | Java NIO **Selector**, SocketChannel, DatagramChannel | Portable; API ứng dụng không có công tắc trực tiếp chọn EPOLLET |
| **epoll native** | Linux, khi có native library tương thích | Native **epoll**, socket và thao tác I/O Linux | Hành vi LT/ET phụ thuộc phiên bản Netty và cấu hình |
| **kqueue native** | macOS/BSD được hỗ trợ, khi có native library tương thích | Native **kqueue/kevent** | Cơ chế filter/flag riêng như **EV_CLEAR**; không đồng nhất 1:1 với EpollMode |

Trong Java NIO, **Selector** cung cấp mức trừu tượng portable. JDK có thể dùng cơ chế kernel khác nhau theo nền tảng, nhưng ứng dụng dùng **NioEventLoopGroup** không tự quyết định thông qua **EpollChannelOption.EPOLL_MODE**.

### 7.1. Netty 4.1.x: epoll native mặc định EDGE_TRIGGERED

Trong API **Netty 4.1.x**:

- **EpollMode.EDGE_TRIGGERED** tương ứng dùng **EPOLLET**.
- **EpollMode.LEVEL_TRIGGERED** tương ứng không dùng **EPOLLET**.
- **EpollChannelConfig** mô tả mặc định là **EDGE_TRIGGERED**.
- Tài liệu API khuyến nghị **LEVEL_TRIGGERED** nếu muốn sử dụng **AUTO_READ=false** hoặc giới hạn số message đọc mỗi lượt với hành vi chính xác theo các cơ chế được tài liệu nêu.
- Mode của Channel phải được cấu hình **trước khi Channel được đăng ký**; không nên đổi mode tùy tiện sau khi server chạy.

Điểm này đặc biệt quan trọng khi triển khai **backpressure inbound**: nếu dừng đọc khi buffer kernel còn dữ liệu, không được giả định bật đọc lại hoặc chờ thêm edge sẽ có hành vi giống LT trên mọi cấu hình. Netty có logic nội bộ xử lý readiness, nhưng yêu cầu về mode và cấu hình đọc vẫn phải theo đúng tài liệu phiên bản đang sử dụng.

### 7.2. Netty 4.2.x: tài liệu hiện hành nêu epoll luôn LEVEL_TRIGGERED

Ở nhánh **Netty 4.2.x**, tài liệu API **EpollChannelConfig** và **EpollChannelOption** ghi:

- Mặc định **LEVEL_TRIGGERED**.
- **EpollMode** và **EPOLL_MODE** đã deprecated; việc đặt tùy chọn này không thay đổi mode.

Vì vậy, không nên mang nguyên một đoạn hướng dẫn “đổi từ ET sang LT bằng EPOLL_MODE” của Netty 4.1 sang Netty 4.2 và tưởng nó vẫn tác động tới runtime. **Hãy kiểm tra version thực tế và Javadoc đúng nhánh** khi dùng native transport.

### 7.3. kqueue và EV_CLEAR

**kqueue** trên các nền tảng BSD/macOS sử dụng bộ lọc sự kiện (**EVFILT_READ**, **EVFILT_WRITE**) cùng những cờ riêng. **EV_CLEAR** đặt lại trạng thái sự kiện sau khi ứng dụng lấy sự kiện ra, có tính chất gần với một số cách suy luận của ET; **EV_ONESHOT** chỉ trả một lần rồi gỡ đăng ký. Tuy nhiên, ngữ nghĩa cụ thể còn phụ thuộc filter và hệ điều hành.

Netty **KQueueEventLoopGroup** quản lý phần này bên dưới **Channel**; API kqueue của Netty 4.1 không có cặp **EpollMode.EDGE_TRIGGERED/LEVEL_TRIGGERED** tương đương để ứng dụng bật/tắt như epoll. Không lấy quy tắc **EPOLLET** áp cứng cho **mọi** filter kqueue.

### 7.4. Native không tự động nhanh hơn trong mọi workload

Transport native có thể có lợi từ tích hợp sâu với hệ điều hành, các tùy chọn socket riêng và giảm một số overhead. Dù vậy, hiệu năng phụ thuộc message size, traffic pattern, số Channel đang hoạt động, codec, TLS, GC, allocator, tốc độ client và cấu hình kernel. **Không suy ra “ET luôn nhanh hơn LT” chỉ vì ET có thể giảm số lần notification lặp lại.**

## 8. Ví dụ Netty 4.1: chọn level-triggered cho epoll TCP server

Ví dụ sau dành cho **Linux có Netty 4.1.x** và module native epoll cùng classifier đúng kiến trúc hệ thống. Nó chọn **LEVEL_TRIGGERED** rõ ràng cho cả listening Channel và child Channel, sau đó xử lý giao thức TCP có khung **4 byte chiều dài (big-endian) + payload**.

Nhờ framing, **handler nhận trọn một frame** ngay cả khi TCP read của transport chỉ đưa vào một phần dữ liệu mỗi lượt. Đặt **write buffer watermark** giúp thấy tín hiệu điều tiết outbound, nhưng hệ thống triển khai thật vẫn cần giới hạn số lượng công việc/bộ nhớ ở tầng ứng dụng.

**EpollLevelEchoServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollChannelOption;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollMode;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import java.net.InetSocketAddress;

public final class EpollLevelEchoServer {
    static final int MAX_FRAME_BYTES = 16 * 1024 + 4;

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Inbound handler mặc định auto-release msg sau callback.
            // retain() giữ một tham chiếu cho lần ghi outbound.
            ctx.writeAndFlush(msg.retain())
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Không chạy được epoll native", Epoll.unavailabilityCause());
        }

        EventLoopGroup boss = new EpollEventLoopGroup(1);
        EventLoopGroup workers = new EpollEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(EpollServerSocketChannel.class)
                // Listening Channel: mode được đặt trước đăng ký.
                .option(EpollChannelOption.EPOLL_MODE,
                    EpollMode.LEVEL_TRIGGERED)
                // Mỗi accepted Channel: cũng cấu hình trước đăng ký.
                .childOption(EpollChannelOption.EPOLL_MODE,
                    EpollMode.LEVEL_TRIGGERED)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<EpollSocketChannel>() {
                    @Override
                    protected void initChannel(EpollSocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_BYTES, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();
            System.out.println("Epoll LT echo tại 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Giải thích những điểm dễ nhầm

1. **Epoll.isAvailable()** kiểm tra native transport có thể sử dụng ở runtime hiện tại. Muốn chạy, dependency phải bao gồm **netty-transport-native-epoll** đúng phiên bản và native classifier thích hợp; chỉ thêm Netty NIO core không đủ.
2. **.option(...)** áp dụng cho listening Channel; **.childOption(...)** áp dụng cho socket Channel sau khi accept. Muốn kiểm soát mode cả hai nơi trong Netty 4.1, cần đặt ở hai cấp như ví dụ.
3. **EpollMode.LEVEL_TRIGGERED** phải có trước lúc Channel đăng ký. Không nên đổi mode sau khi Channel đã active rồi kỳ vọng API cho phép.
4. **LengthFieldBasedFrameDecoder** giải mã khung TCP theo trường độ dài; việc một frame bị chia qua nhiều read không làm handler nhận message thiếu. Ngưỡng **MAX_FRAME_BYTES** bao gồm 4 byte header.
5. **SimpleChannelInboundHandler<ByteBuf>** mặc định tự release inbound message. Vì echo dùng lại cùng ByteBuf làm phản hồi, phải gọi **retain()** trước khi gửi và để outbound pipeline tiếp quản reference ấy.
6. **bind(...).sync()** chỉ chạy trong **main thread**, không nằm trong handler trên EventLoop. Trong **channelRead0** không gọi **sync()/await()**, truy vấn DB đồng bộ hoặc sleep dài.
7. **WriteBufferWaterMark** khiến **Channel.isWritable()** có thể chuyển sang false/true theo mức byte chờ ghi, nhưng không tự giới hạn mọi queue ở tầng business. Đây là tín hiệu để ứng dụng điều tiết nguồn phát.

**Đây là ví dụ riêng cho Netty 4.1.x.** Nếu chạy Netty 4.2.x, hãy bỏ cách chọn mode qua **EPOLL_MODE** và dùng API của phiên bản đó; theo Javadoc 4.2, epoll vận hành LT. Nếu chạy Windows hoặc hệ điều hành không có epoll, dùng **NioEventLoopGroup + NioServerSocketChannel** hoặc transport native tương ứng nếu được hỗ trợ.

## 9. AUTO_READ, giới hạn số lần đọc và backpressure

### 9.1. AUTO_READ điều khiển việc Netty chủ động tiếp tục đọc

Trong Netty, **ChannelConfig.isAutoRead()** thường mặc định là **true**: framework chủ động lên lịch đọc dữ liệu từ Channel. Khi đặt **AUTO_READ=false**, ứng dụng có thể điều khiển bằng **ctx.read()** hoặc **channel.read()** ở những thời điểm thích hợp.

~~~java
// Mã minh họa trong một handler; dùng trên EventLoop của Channel.
ctx.channel().config().setAutoRead(false);
// ... chờ năng lực xử lý của ứng dụng hồi phục ...
ctx.channel().config().setAutoRead(true);
~~~

Ở Netty 4.1 native epoll, Javadoc khuyến nghị **LEVEL_TRIGGERED** nếu muốn **AUTO_READ=false** hoặc giới hạn số message đọc mỗi lượt có hành vi chính xác như mô tả. Vì thế, nếu bạn muốn điều tiết đọc có chủ đích, hãy thống nhất **mode, phiên bản và policy đọc**, thay vì chỉ tắt AUTO_READ rồi giả định luôn có một edge mới để tiếp tục.

Khi chuyển từ true sang false, các byte **đã vào socket buffer** không biến mất; chúng vẫn có thể chờ ở kernel. Nhưng nếu ứng dụng chặn quá lâu, kernel receive buffer có thể đầy; TCP có cơ chế điều khiển luồng, còn UDP có thể **drop datagram** khi hàng đợi nhận quá tải. **AUTO_READ không phải công tắc điều khiển nghẽn ở đầu nhận của mọi giao thức.**

### 9.2. Không chặn EventLoop để đợi buffer

Đây là anti-pattern:

~~~java
// SAI: không bao giờ quay vòng kiểu này trong ChannelHandler.
while (!ctx.channel().isWritable()) {
    // Chờ bận, chiếm EventLoop và chặn các Channel khác.
}
~~~

Thay vào đó, quan sát **channelWritabilityChanged(...)**, dừng/giảm nguồn phát, giới hạn số byte/message đang pending, rồi **chủ động khởi động lại** khi có khả năng gửi tiếp. Không tạo queue vô hạn hoặc giữ vô hạn **ChannelFuture/ByteBuf** để “đợi vận chuyển rảnh”.

### 9.3. Phân biệt readiness của kernel với isWritable của Netty

| Tín hiệu | Phát sinh tại đâu? | Không nên kết luận điều gì? |
| --- | --- | --- |
| **EPOLLIN / EVFILT_READ** | Kernel thông báo khả năng đọc | Đã nhận một frame ứng dụng trọn vẹn |
| **EPOLLOUT / EVFILT_WRITE** | Kernel thông báo khả năng ghi | Peer đã nhận và xử lý dữ liệu |
| **Channel.isWritable()** | Netty dựa trên điều kiện writability/hàng đợi outbound | Socket chắc chắn gửi hết payload ngay lập tức |
| **ChannelFuture success** | Netty hoàn tất một thao tác I/O | Có ACK nghiệp vụ từ phía nhận |
| **AUTO_READ=false** | Cấu hình điều tiết đọc của Channel | Dữ liệu đã được loại bỏ hoặc upstream đã dừng gửi |

Một ứng dụng cần backpressure phải điều tiết **từ nguồn tạo message tới đường gửi**. Việc bật/tắt OP_WRITE hoặc chọn LT/ET chỉ giải quyết một khía cạnh của I/O loop; nó không thay thế giới hạn queue, timeout, drop/reject policy và đo tải.

## 10. UDP, TLS và ByteBuf có phụ thuộc LT/ET không?

### UDP: một receive tương ứng với một datagram, nhưng có thể còn nhiều datagram chờ

Đối với **NioDatagramChannel**, **EpollDatagramChannel** hoặc **KQueueDatagramChannel**, tầng Netty giao dữ liệu đã nhận cho pipeline dưới dạng **DatagramPacket**. Một UDP datagram được nhận có ranh giới riêng; hai datagram độc lập không phải được tự động ghép thành một message ứng dụng.

Trong native ET, nếu hàng đợi có **nhiều datagram**, read loop cần tiếp tục xử lý đến khi không còn datagram sẵn có hoặc ghi nhớ việc còn chờ. Không thể nói “đã đọc một datagram nên đã drain xong socket”. Với UDP, cũng cần lưu ý **zero-length datagram**, cắt ngắn khi buffer không đủ, mất gói và tốc độ sender cao.

### TLS: muốn giải mã hoàn chỉnh phải nhận đủ ciphertext

**SslHandler** trong pipeline xử lý mã hóa/giải mã TLS và handshake. Dưới tầng TLS vẫn là TCP byte stream; ET/LT là cơ chế thông báo readiness của socket, **không phải cơ chế xác định ranh giới TLS record**.

Nếu transport đọc thiếu dữ liệu rồi không tiếp tục, **SslHandler** có thể chưa nhận đủ bytes để giải mã hoặc hoàn thành handshake. Tuy nhiên, trong ứng dụng Netty bình thường, framework quản lý vòng đọc; handler nghiệp vụ không nên trực tiếp thao tác epoll để “đẩy TLS chạy tiếp”.

### ByteBuf: reference counting không thay đổi theo LT/ET

**ByteBuf** của Netty có thể dùng heap/direct memory và có **reference counting**. Chọn ET hay LT **không thay đổi** quy tắc ownership: handler inbound có thể tự release message; khi giữ hoặc chuyển message sang tác vụ khác, phải **retain/copy** phù hợp; khi hết sở hữu thì **release** đúng một lần cho mỗi tham chiếu.

Những lỗi như **Double release**, **IllegalReferenceCountException** hoặc **direct memory leak** là lỗi quản lý buffer, không được chữa bằng cách đổi trigger mode. Giới hạn bộ nhớ và tình trạng quá tải cần xử lý độc lập.

## 11. Kiểm thử: EmbeddedChannel kiểm thử pipeline, socket thật kiểm thử readiness

**EmbeddedChannel** rất hữu ích để kiểm thử **decoder/encoder/handler** mà không cần hệ điều hành mở socket. Nhưng nó **không sử dụng epoll_wait/kevent** để nhận dữ liệu nên **không kiểm chứng trực tiếp LT hay ET**. Vì vậy cần phân biệt hai cấp kiểm thử.

### 11.1. Unit test framing bằng EmbeddedChannel

Test JUnit 5 dưới đây đặt cùng package với **EpollLevelEchoServer** để truy cập **EchoHandler**. Nó kiểm tra một TCP frame bị chia thành nhiều lần chuyển byte vào pipeline vẫn được phản hồi đúng:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EpollLevelEchoServerTest {
    @Test
    void splitTcpFrameProducesOneReply() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                EpollLevelEchoServer.MAX_FRAME_BYTES, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new EpollLevelEchoServer.EchoHandler());

        ByteBuf reply = null;
        try {
            // Frame khai báo payload 5 byte: HELLO.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 5, 'H'}));
            assertNull(ch.readOutbound()); // Chưa đủ frame.

            ch.writeInbound(Unpooled.copiedBuffer(
                "ELLO", StandardCharsets.UTF_8));

            reply = ch.readOutbound();
            assertNotNull(reply);
            assertEquals(5, reply.readInt());
            assertEquals("HELLO",
                reply.toString(StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());
        } finally {
            if (reply != null) {
                reply.release(); // Test sở hữu outbound buffer.
            }
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test này chứng minh **framing và ByteBuf ownership**, không chứng minh một socket native đang dùng LT/ET. Cần thêm test cho frame quá dài, nhiều frame trong một lần read và lỗi decoder.

### 11.2. Integration test trên Linux native epoll

Để kiểm tra vấn đề readiness thực tế, chạy TCP server trên **Linux**, chọn đúng phiên bản Netty và native library, rồi dùng client socket thật. Một ma trận kiểm thử có thể gồm:

| Ca kiểm thử | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Burst nhiều frame | Gửi nhiều frame nhỏ liên tiếp, có thể gộp trong một lần send | Không mất frame, mỗi frame có phản hồi đúng |
| Một frame bị chia nhỏ | Gửi header và payload qua nhiều lần send | Decoder chỉ phát message khi đủ byte |
| Dừng đọc rồi khôi phục | Với bản test có AUTO_READ=false, cấp lại quyền đọc sau một khoảng | Không bỏ sót dữ liệu đã tồn tại trong socket buffer |
| Client đọc chậm | Client ngừng đọc response một thời gian | Queue, isWritable, memory và latency không tăng vô hạn |
| Chuyển LT/ET ở Netty 4.1 | Hai cấu hình riêng ngay lúc khởi tạo Channel | Hành vi phù hợp policy đọc; không tự coi ET là mặc định mọi phiên bản |
| TLS handshake | Lặp lại với SslHandler và client TLS | Handshake thành công, timeout được xử lý rõ |
| Đa kết nối | Tăng dần số Channel đang hoạt động và traffic rate | P95/p99 latency, CPU, GC, lỗi và fairness |

Không có phép đo nào cho phép tuyên bố “LT/ET nhanh hơn” một cách tuyệt đối. Cần **cùng workload**, **cùng JVM/config/codec/TLS**, môi trường kernel tương đương, warmup và số liệu **throughput, p95/p99 latency, CPU, GC, memory, retransmit/drop**. Với ET, cần đặc biệt theo dõi tình huống **kẹt đọc dù socket còn dữ liệu**.

### 11.3. Giới hạn của phép đo qua metric ứng dụng

Số lần callback **channelRead(...)** không bằng số lần kernel báo **EPOLLIN** hoặc **kevent**. Netty có thể đọc nhiều lần, gộp/sắp lịch xử lý và decoder có thể phát nhiều message từ một ByteBuf. Muốn khảo sát chính xác sự kiện kernel cần công cụ đo tại transport/kernel phù hợp và hiểu ảnh hưởng của chính công cụ quan sát đến hiệu năng.

## 12. Những hiểu lầm thường gặp

**“ET nghĩa là kernel sẽ chỉ báo đúng một sự kiện cho mỗi kết nối.”** Sai. Có thể có nhiều edge/event khác nhau; điều quan trọng là **không được trông chờ có thêm notification cho dữ liệu đã tồn tại nhưng chưa drain**.

**“LT đảm bảo ứng dụng không bao giờ mất dữ liệu.”** Sai. LT chỉ mô tả readiness notification; ứng dụng vẫn có thể sai framing, đầy buffer, bị timeout, mất UDP datagram hoặc đóng Channel sai.

**“EAGAIN là kết nối bị lỗi.”** Sai. Trong thao tác non-blocking, nó thường báo hiện chưa thể đọc/ghi thêm, để EventLoop thử lại vào thời điểm hợp lý.

**“Đọc đến EAGAIN nghĩa là xử lý hết mọi message trong handler nghiệp vụ.”** Sai. Kernel read loop và application-level decoding/processing là hai tầng khác nhau. Tải nghiệp vụ phải được giới hạn để tránh chặn EventLoop.

**“Dùng epoll nghĩa là mặc định ET ở mọi phiên bản Netty.”** Sai. **Netty 4.1.x** mô tả default EDGE_TRIGGERED; **Netty 4.2.x** mô tả epoll LEVEL_TRIGGERED và tùy chọn EPOLL_MODE không còn tác dụng.

**“kqueue chỉ là epoll đổi tên.”** Sai. kqueue có filter và flag riêng, chẳng hạn **EV_CLEAR**; Netty quản lý khác biệt native ở tầng transport.

**“Bật AUTO_READ=false là backpressure toàn diện.”** Sai. Cần xác định khi nào bật lại, giới hạn queue và bộ nhớ, và hiểu khác biệt TCP/UDP.

**“writeAndFlush thành công nghĩa là peer đã xử lý thông điệp.”** Sai. Future phản ánh thao tác ghi cục bộ theo ngữ nghĩa Netty; ACK nghiệp vụ phải được định nghĩa riêng.

**“ET luôn có throughput cao hơn LT.”** Sai. Workload, công bằng lịch xử lý, allocator, TLS, kernel, JVM và mức quá tải quyết định kết quả thực tế.

## 13. Bài tập và câu hỏi tự đánh giá

### Bài tập A — Giải thích hiện tượng kẹt đọc

Một server EPOLLET nhận 10 KiB, đọc đúng 4 KiB rồi gọi **epoll_wait**. Không có dữ liệu mới đến. Hãy:

1. Nêu trạng thái 6 KiB còn lại.
2. Giải thích vì sao server có thể tiếp tục ngủ dù socket còn dữ liệu.
3. Sửa thuật toán bằng cách đọc đến EAGAIN hoặc ghi nhớ công việc còn lại và tự lên lịch.
4. Giải thích vì sao cách sửa phải cân nhắc fairness khi một client luôn gửi nhanh.

### Bài tập B — Cấu hình Netty 4.1

Tạo server **EpollServerSocketChannel** có một boss EventLoop, nhiều worker EventLoop và dùng **EpollMode.LEVEL_TRIGGERED**. Giải thích nơi dùng **option** và **childOption**. Thay **AUTO_READ** bằng điều khiển thủ công trong một thí nghiệm có giới hạn; xác minh kênh được đọc lại đúng và không giữ dữ liệu mãi trong socket buffer.

### Bài tập C — Phân biệt khác biệt phiên bản

Đọc tài liệu API epoll của **Netty 4.1** và **4.2**. Lập bảng nhỏ cho **mặc định**, **EpollMode**, **EPOLL_MODE** và **quy định về thay đổi mode sau đăng ký**. Trình bày vì sao không nên sao chép nguyên cấu hình tối ưu hóa từ một nhánh Netty sang nhánh khác.

### Bài tập D — TCP vs UDP

Với TCP, giải thích vì sao một lần read có thể chỉ là một phần frame. Với UDP, giải thích vì sao mỗi datagram là một ranh giới độc lập, nhưng ở ET có thể còn **nhiều datagram đang chờ** trong socket. Nêu hệ quả nếu UDP receiver dừng sau một datagram mà không có cơ chế xử lý tiếp.

### Bài tập E — Bảo vệ EventLoop dưới tải

Thiết kế một sơ đồ có **Channel.isWritable**, queue giới hạn, **channelWritabilityChanged** và **ByteBuf.release/retain**. Cho tình huống client đọc rất chậm; nêu cách giảm nguồn phát và khi nào được đọc lại. Giải thích vì sao không nên dùng **Thread.sleep**, **sync/await** hoặc busy-spin trong handler.

### Câu hỏi ngắn

1. **Readiness** khác **ChannelFuture completion** ở điểm nào?
2. LT có thể báo lại khi byte cũ vẫn còn trong receive buffer không?
3. Với ET, khi nào một non-blocking read loop nên ngừng đọc?
4. **EAGAIN/EWOULDBLOCK** có phải luôn là lỗi gây đóng kết nối không?
5. Vì sao chỉ đọc một kết nối mới trong một lần accept-ready có thể gây vấn đề với ET?
6. Nếu server luôn đọc đến EAGAIN, rủi ro fairness nào có thể xuất hiện?
7. Cấu hình **EPOLL_MODE** của Netty 4.1 khác 4.2 ra sao?
8. Vì sao **EmbeddedChannel** không thể chứng minh sự khác biệt LT/ET ở kernel?
9. **AUTO_READ**, **WriteBufferWaterMark** và **ChannelFuture** phục vụ ba trách nhiệm khác nhau thế nào?
10. Tại sao thay đổi LT/ET không thể sửa lỗi reference counting của ByteBuf?

**Tiêu chí hoàn thành:** Người học mô tả chính xác **LT báo theo điều kiện còn tồn tại**, **ET không bảo đảm báo lại dữ liệu chưa drain**, biết yêu cầu đọc/ghi không chặn tới trạng thái tạm hết khả năng I/O hoặc có cơ chế lên lịch tiếp, và chỉ áp dụng cấu hình **epoll native** đúng **phiên bản Netty**, đồng thời giữ đúng nguyên tắc backpressure và giới hạn công việc EventLoop.

## 14. Tài liệu tham khảo

- **Linux man-pages — epoll(7):** https://man7.org/linux/man-pages/man7/epoll.7.html — mô tả LT/ET, EPOLLET, nonblocking và EAGAIN.
- **Netty 4.1 — EpollChannelConfig:** https://netty.io/4.1/api/io/netty/channel/epoll/EpollChannelConfig.html — default EDGE_TRIGGERED, khuyến nghị LEVEL_TRIGGERED với AUTO_READ=false và quy định đặt mode trước đăng ký.
- **Netty 4.1 — EpollMode:** https://netty.io/4.1/api/io/netty/channel/epoll/EpollMode.html — hai giá trị EDGE_TRIGGERED và LEVEL_TRIGGERED.
- **Netty 4.2 — EpollChannelConfig:** https://netty.io/4.2/api/io/netty/channel/epoll/EpollChannelConfig.html — epoll dùng LEVEL_TRIGGERED, tùy chọn thay mode deprecated/no-op.
- **Netty — Native transports:** https://netty.io/wiki/native-transports.html — cách chọn epoll/kqueue và dependency native theo nền tảng.
- **Netty 4.1 — KQueueChannelConfig:** https://netty.io/4.1/api/io/netty/channel/kqueue/KQueueChannelConfig.html — cấu hình native kqueue được Netty cung cấp.
- **FreeBSD — kqueue(2):** https://man.freebsd.org/cgi/man.cgi?query=kqueue&sektion=2 — tham khảo bộ lọc và các cờ như EV_CLEAR, EV_ONESHOT.
