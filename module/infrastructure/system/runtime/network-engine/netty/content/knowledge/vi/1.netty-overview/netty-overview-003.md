# Framework I/O bất đồng bộ và hướng sự kiện trong Netty

> **Chương:** Tổng quan Netty  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Cách Netty tổ chức client/server mạng bất đồng bộ bằng EventLoop, Channel và các sự kiện I/O.

Netty là framework mạng hướng sự kiện dành cho Java, giúp xây dựng client/server có khả năng xử lý nhiều kết nối mà không cần cấp một luồng riêng cho mỗi kết nối. Trong phạm vi module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta sẽ đi từ cơ chế này đến EventLoop, Channel, pipeline handler, codec, TCP/UDP, quản lý ByteBuf, backpressure, TLS và kiểm thử bằng EmbeddedChannel. Bài này xây dựng mô hình tư duy chung làm nền cho các chủ đề đó.

Sau khi học, bạn cần giải thích được vì sao **I/O bất đồng bộ**, **I/O không chặn** và **lập trình hướng sự kiện** liên quan nhưng không đồng nghĩa; mô tả được luồng xử lý một kết nối TCP trong Netty; và nhận ra các thao tác có thể làm nghẽn EventLoop.

## 1. Vì sao cần một framework I/O hướng sự kiện?

Giả sử một máy chủ chat giữ 20.000 kết nối TCP. Phần lớn thời gian, mỗi kết nối chỉ chờ một thông điệp mới. Nếu mỗi kết nối sử dụng một luồng chặn ở thao tác đọc, ứng dụng phải chịu chi phí luồng hệ điều hành, bộ nhớ stack và chuyển ngữ cảnh, ngay cả khi không có dữ liệu.

Một mô hình thay thế là theo dõi **kết nối nào sẵn sàng đọc hoặc ghi** và chỉ gọi mã xử lý khi có sự kiện liên quan. Một số ít luồng có thể phục vụ nhiều kết nối trong lúc các kết nối còn lại đang nhàn rỗi.

| Khái niệm | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| **Blocking I/O** | Lời gọi đọc/ghi có thể giữ luồng chờ cho tới khi thao tác có thể tiến triển | Đơn giản nhưng khó mở rộng theo mô hình một luồng cho mỗi kết nối |
| **Non-blocking I/O** | Lời gọi I/O không bắt luồng chờ vô hạn khi chưa thể thực hiện ngay | Có thể nhận tín hiệu chưa sẵn sàng; cần cơ chế theo dõi và thử lại đúng lúc |
| **Asynchronous API** | Khởi động thao tác rồi nhận kết quả sau qua future/callback | Người gọi không cần đợi tại điểm gọi; không có nghĩa mọi phần bên dưới đều dùng kernel AIO |
| **Event-driven programming** | Cấu trúc chương trình quanh các sự kiện như nhận kết nối, nhận dữ liệu, hoàn tất ghi và lỗi | Handler được kích hoạt khi sự kiện xảy ra; thời gian xử lý callback quyết định độ trễ của các kết nối khác |

**Điểm phân biệt quan trọng:** Java NIO thường dùng các kênh không chặn và cơ chế thông báo *readiness* từ Selector. Netty xây dựng API bất đồng bộ và cơ chế phân phối sự kiện trên những khả năng này. Đừng suy luận rằng gọi một API bất đồng bộ của Netty đồng nghĩa hệ điều hành đang thực thi một thao tác I/O theo kiểu *completion-based AIO*.

Ví dụ, khi ứng dụng gọi **writeAndFlush**, phương thức trả về một **ChannelFuture** để quan sát kết quả ghi, thay vì đợi thao tác ghi hoàn tất ngay tại dòng lệnh đó. Future hoàn tất thành công **không chứng minh** ứng dụng phía nhận đã đọc hoặc xử lý thông điệp; muốn biết điều đó cần phản hồi ở tầng giao thức ứng dụng.

## 2. Netty hiện thực mô hình Reactor như thế nào?

Ở transport NIO dành cho TCP, Netty sử dụng các thành phần quen thuộc sau:

| Thành phần | Vai trò |
| --- | --- |
| **ServerBootstrap** | Cấu hình và khởi động phía server, bao gồm kênh lắng nghe, nhóm EventLoop và pipeline của kết nối mới |
| **Bootstrap** | Khởi tạo client hoặc các kênh khác |
| **EventLoopGroup** | Tập hợp các EventLoop; phân công kênh và quản lý vòng đời luồng xử lý I/O |
| **EventLoop** | Theo dõi sự kiện I/O, chạy callback và tác vụ đã được xếp lịch; thông thường gắn với một luồng xử lý |
| **Channel** | Đại diện cho một thực thể I/O, ví dụ kết nối TCP, socket lắng nghe hoặc kênh UDP |
| **ChannelPipeline** | Chuỗi handler xử lý các sự kiện inbound/outbound của từng Channel |
| **ChannelHandler** | Mã ứng dụng chạy khi sự kiện truyền qua pipeline: giải mã, xác thực, xử lý nghiệp vụ, mã hóa… |
| **ChannelFuture / ChannelPromise** | Biểu diễn kết quả của thao tác bất đồng bộ như connect, bind, write và close |

Với server TCP phổ biến, một **boss EventLoopGroup** phụ trách nhận kết nối trên kênh lắng nghe; một **worker EventLoopGroup** xử lý I/O của các kênh kết nối đã được chấp nhận. Mỗi Channel được đăng ký với một EventLoop, và thông thường giữ sự gắn kết đó trong suốt vòng đời. **Một EventLoop có thể phục vụ nhiều Channel**, còn các callback của **một Channel** thường được xử lý tuần tự trên EventLoop được gán cho nó.

~~~mermaid
flowchart LR
    C[Client TCP] --> L[ServerSocketChannel]
    L --> B[boss EventLoop: chấp nhận kết nối]
    B --> N[NioSocketChannel mới]
    N --> W[worker EventLoop: đọc, ghi, tác vụ]
    W --> P[ChannelPipeline của kết nối]
    P --> H[Codec và handler nghiệp vụ]
~~~

Với transport NIO, EventLoop dựa trên **Selector** để nhận biết kênh có thể tiến hành thao tác đọc/ghi. Trên một số hệ điều hành, Netty còn có transport native dùng epoll hoặc kqueue; chúng vẫn phục vụ mô hình xử lý sự kiện, nhưng có đặc điểm triển khai riêng. Việc chọn transport không làm mất nguyên tắc: mã trong callback phải hoàn thành nhanh để EventLoop trở lại phục vụ các kênh khác.

### Ví dụ vòng đời một yêu cầu TCP

1. Client tạo kết nối TCP; kênh lắng nghe có sự kiện chấp nhận kết nối.
2. Boss tiếp nhận kết nối và tạo Channel con; Channel con được đăng ký vào worker EventLoop.
3. Dữ liệu đến socket; worker đọc các byte sẵn có và chuyển chúng thành sự kiện **channelRead** trong pipeline.
4. Decoder xác định khung thông điệp; handler nghiệp vụ xử lý và có thể gọi **writeAndFlush** để trả lời.
5. Netty đưa dữ liệu ra đường ghi; **ChannelFutureListener** nhận thông báo thao tác ghi thành công hoặc thất bại.
6. Khi peer đóng, socket lỗi hoặc ứng dụng đóng Channel, các callback liên quan đến đóng kết nối được kích hoạt.

Các bước của nhiều kết nối sẽ đan xen trên EventLoop. Luồng không đứng đợi từng client gửi một thông điệp rồi mới chuyển sang client tiếp theo.

## 3. EventLoop và ChannelPipeline phối hợp ra sao?

**EventLoop** là nơi thực thi công việc; **ChannelPipeline** xác định công việc nào được xử lý và theo thứ tự nào. Một EventLoop có thể có hàng nghìn Channel, nhưng mỗi Channel có pipeline của riêng mình.

Một pipeline TCP nhận thông điệp dạng dòng có thể tổ chức như sau:

~~~text
Socket -> [LineBasedFrameDecoder] -> [StringDecoder] -> [BusinessHandler]
                                               inbound: từ đầu tới cuối ->

Socket <- [StringEncoder] <- [BusinessHandler]
                             <- outbound: đi về phía đầu pipeline
~~~

Sự kiện **inbound** như **channelActive**, **channelRead** và **exceptionCaught** đi qua các handler có khả năng xử lý inbound. Sự kiện **outbound** như **write**, **flush**, **connect** và **close** đi qua các handler outbound theo chiều ngược lại. Vị trí bắt đầu duyệt cũng quan trọng: **channel.write(...)** bắt đầu từ cuối pipeline, còn **ctx.write(...)** bắt đầu từ vị trí của handler hiện tại để tìm handler outbound phía trước. Vì vậy thứ tự đặt codec và điểm phát lệnh ghi ảnh hưởng trực tiếp đến kết quả.

Một số callback thường gặp:

| Callback | Khi nào được gọi? | Sử dụng điển hình |
| --- | --- | --- |
| **channelRegistered** | Channel được đăng ký vào một EventLoop | Khởi tạo trạng thái gắn với đăng ký |
| **channelActive** | Channel chuyển sang trạng thái active | Bắt đầu trao đổi giao thức, gửi lời chào |
| **channelRead** | Dữ liệu hoặc thông điệp inbound đi vào handler | Đọc/giải mã/xử lý thông điệp |
| **channelReadComplete** | Kết thúc một lượt truyền các sự kiện đọc | Thời điểm cân nhắc flush nếu đã gom nhiều write |
| **channelWritabilityChanged** | Trạng thái khả năng ghi của Channel thay đổi | Điều chỉnh tốc độ phát dữ liệu |
| **channelInactive** | Channel không còn active | Dọn dẹp trạng thái kết nối |
| **exceptionCaught** | Ngoại lệ được lan truyền đến handler | Ghi nhận lỗi, quyết định đóng hoặc xử lý phục hồi |

Không phải callback nào cũng tự động gọi callback tiếp theo. Với **ChannelInboundHandlerAdapter**, khi muốn chuyển sự kiện cho handler kế tiếp, thường gọi **ctx.fireChannelRead(msg)** hoặc phương thức chuyển tiếp tương ứng. **SimpleChannelInboundHandler<T>** tiện cho việc nhận thông điệp đã được chuyển kiểu; mặc định nó tự giải phóng thông điệp đã xử lý nếu thông điệp dùng reference counting.

## 4. Ví dụ chạy được: server TCP echo theo dòng

Server dưới đây nhận nhiều kết nối TCP. Mỗi dòng UTF-8 client gửi sẽ được đáp lại bằng một dòng có tiền tố **echo:**. Ví dụ dùng API của **Netty 4.1.x**; trong dự án Maven/Gradle, thêm dependency Netty phiên bản 4.1.x còn được bảo trì và tương thích với JDK của bạn (có thể dùng **io.netty:netty-all** cho bài thực hành đơn giản).

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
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
import io.netty.util.concurrent.Future;

import java.nio.charset.StandardCharsets;

public final class NettyLineEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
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
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("echo: " + line + "\n")
                                       .addListener((ChannelFutureListener) future -> {
                                           if (!future.isSuccess()) {
                                               future.cause().printStackTrace();
                                               future.channel().close();
                                           }
                                       });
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

            // Chỉ đợi ở luồng main; không gọi sync() trong EventLoop handler.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync()
                                      .channel();
            System.out.println("TCP echo server đang nghe tại 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            Future<?> stopBoss = boss.shutdownGracefully();
            Future<?> stopWorkers = workers.shutdownGracefully();
            stopBoss.syncUninterruptibly();
            stopWorkers.syncUninterruptibly();
        }
    }
}
~~~

Chạy lớp trên và dùng một TCP client có thể gửi dòng, chẳng hạn **nc 127.0.0.1 8080** nếu máy đã cài netcat. Nhập **xin chao** rồi nhấn Enter; server sẽ phản hồi **echo: xin chao**. Mở thêm cửa sổ client để thấy các kết nối được phục vụ đồng thời.

**Phân tích luồng xử lý:**

1. **ServerBootstrap** tạo kênh lắng nghe và gắn boss/worker EventLoopGroup.
2. **ChannelInitializer** tạo pipeline riêng cho mỗi kết nối TCP.
3. TCP chỉ bảo đảm **dòng byte có thứ tự**, không có ranh giới thông điệp: một dòng có thể bị chia thành nhiều lần đọc hoặc nhiều dòng nằm trong cùng một lần đọc. **LineBasedFrameDecoder(8192)** gom byte đến dấu xuống dòng và giới hạn độ dài frame để tránh tích lũy vô hạn.
4. **StringDecoder** chuyển frame ByteBuf thành String; **SimpleChannelInboundHandler<String>** nhận từng dòng, không cần tự làm việc với byte thô.
5. **writeAndFlush** yêu cầu ghi phản hồi và trả về ngay một ChannelFuture. **StringEncoder** biến String trả lời thành byte trước khi chuyển tới socket.
6. **ChannelFutureListener** xử lý kết quả ghi mà không chặn EventLoop; **sync()** khi bind và chờ server đóng chỉ được gọi ở luồng **main**.
7. **shutdownGracefully** giúp dừng nhóm EventLoop có kiểm soát khi server kết thúc.

Đây là ví dụ học tập: một hệ thống triển khai thực tế còn phải cấu hình xác thực, giới hạn tài nguyên/kết nối, timeout, giám sát lỗi, TLS khi cần và quy tắc đóng kết nối phù hợp giao thức.

## 5. Vì sao không được chặn EventLoop?

Giả sử cùng một worker EventLoop đang quản lý kết nối A, B và C. Callback của A gọi truy vấn cơ sở dữ liệu đồng bộ và đợi 2 giây. Trong hai giây đó, cùng EventLoop khó có thể tiếp tục xử lý đọc/ghi cho B và C dù dữ liệu đã sẵn sàng. Mức độ chậm trễ có thể lan sang nhiều kết nối.

Những thao tác cần tránh thực hiện trực tiếp trong handler I/O gồm:

- **Thread.sleep**, chờ khóa hoặc chờ một future bằng **get/await/sync**.
- Truy vấn cơ sở dữ liệu kiểu blocking, gọi HTTP đồng bộ, thao tác file chặn lâu.
- Tính toán CPU nặng, vòng lặp không giới hạn hoặc giải mã dữ liệu quá lớn trong một callback.
- Ghi log đồng bộ tốn thời gian trên đường xử lý nóng.

Với nghiệp vụ buộc phải chặn, chuyển phần đó sang một **executor chuyên dụng, có giới hạn luồng và hàng đợi**; khi xong, đưa kết quả trở lại Channel bằng API bất đồng bộ của Netty. Có thể gắn một **DefaultEventExecutorGroup** vào handler phù hợp để offload, nhưng cần thiết kế giới hạn công việc, thứ tự xử lý và áp lực hàng đợi. Chuyển tác vụ ra executor không tự giải quyết quá tải nếu vẫn nhận yêu cầu nhanh hơn năng lực xử lý.

Hãy phân biệt hai kiểu chờ: **server.closeFuture().sync()** ở luồng **main** là cách hợp lý để giữ server chạy; gọi **sync()** trong callback EventLoop có thể gây nghẽn, và chờ một future phụ thuộc chính EventLoop còn có nguy cơ deadlock.

## 6. Các vấn đề xuất hiện cùng I/O bất đồng bộ

### 6.1. ByteBuf và quyền sở hữu bộ nhớ

Netty dùng **ByteBuf** để quản lý dữ liệu nhị phân hiệu quả, có thể dùng bộ nhớ direct/pooled. Nhiều ByteBuf được quản lý bằng **reference counting**: tạo/giữ thêm tham chiếu bằng **retain**, giải phóng bằng **release** khi không còn ai sở hữu.

- **SimpleChannelInboundHandler<ByteBuf>** mặc định tự release thông điệp sau **channelRead0**. Nếu định chuyển chính dữ liệu đó sang thao tác ghi bất đồng bộ, cần chuyển giao đúng một tham chiếu còn sống, ví dụ gọi **msg.retainedDuplicate()** trước khi ghi.
- Với **ChannelInboundHandlerAdapter**, nếu handler tiêu thụ ByteBuf và không chuyển tiếp/không bàn giao cho Netty, phải tự release. Nếu chuyển tiếp bằng **ctx.fireChannelRead(msg)** hoặc bàn giao cho **ctx.writeAndFlush(msg)** thì không tự release cùng tham chiếu ấy lần nữa.
- Tránh truy cập ByteBuf sau khi tham chiếu đã được release; tránh giữ buffer trong cấu trúc chia sẻ nhiều luồng mà không có quy ước quyền sở hữu rõ ràng.

Ví dụ với handler nhận byte thô và phản hồi lại chính dữ liệu đó:

~~~java
new SimpleChannelInboundHandler<io.netty.buffer.ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                io.netty.buffer.ByteBuf msg) {
        // Handler tự release msg sau callback, nên giữ một tham chiếu
        // riêng cho đường ghi bất đồng bộ.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }
};
~~~

Khác với ví dụ ByteBuf này, server echo phía trên nhận **String** sau khi codec đã xử lý phần buffer. Khi cần chẩn đoán rò rỉ bộ nhớ, dùng công cụ theo dõi allocation/leak của Netty và lần theo nơi bàn giao quyền sở hữu buffer.

### 6.2. Backpressure: ghi nhanh hơn phía nhận đọc

Không chặn khi ghi không có nghĩa có thể ghi vô hạn. Nếu client chậm hoặc mạng tắc, các thông điệp chờ gửi sẽ tích tụ trong hàng đợi outbound, làm tăng bộ nhớ. Kiểm tra **Channel.isWritable()**, quan sát **channelWritabilityChanged**, cấu hình **WriteBufferWaterMark** và điều tiết nguồn sinh dữ liệu.

Một chiến lược là tạm giảm tốc độ sinh bản tin hoặc ngừng đọc nguồn vào khi kênh chưa writable, sau đó khôi phục khi hàng đợi được xả bớt. Việc bật/tắt **AUTO_READ** cần được thiết kế cùng logic đọc thủ công, timeout và giao thức; chỉ kiểm tra **isWritable()** một lần mà không có chiến lược giới hạn hàng đợi là chưa đủ.

### 6.3. Codec, khung thông điệp và kích thước dữ liệu

Các lần gọi **channelRead** không tương ứng một-một với lệnh **send** bên client. Với TCP, cần quy ước ranh giới bản tin như dấu xuống dòng, độ dài cố định, tiền tố độ dài hoặc giao thức định dạng sẵn. Decoder phải giới hạn kích thước frame và xử lý payload sai định dạng. UDP thì truyền datagram, có ranh giới gói ở tầng transport nhưng vẫn có giới hạn kích thước, mất gói và đảo thứ tự cần được giao thức ứng dụng xử lý.

### 6.4. TLS và trạng thái kết nối

Khi cần TLS, thường đặt **SslHandler** ở đầu inbound pipeline để giải mã dữ liệu mã hóa trước khi chuyển cho decoder ứng dụng; khi ghi, dữ liệu được mã hóa theo chiều outbound. Handshake, xác thực chứng chỉ, timeout và lỗi kênh cũng là các sự kiện cần xử lý bất đồng bộ. Đừng đặt thao tác gọi mạng/chặn luồng trong callback handshake hoặc handler nghiệp vụ.

## 7. Kiểm thử sự kiện mà không mở socket thật

**EmbeddedChannel** cho phép chạy pipeline trong bộ nhớ để kiểm tra cách codec và handler nhận các phần dữ liệu. Đoạn sau dùng **JUnit 5** và Netty 4.1.x để xác minh rằng một dòng TCP chưa có dấu xuống dòng sẽ chưa được đẩy tới handler tiếp theo:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LineDecoderTest {
    @Test
    void emitsOnlyCompleteLine() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertTrue(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));
            assertEquals("xin chao", channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Kiểm thử này giúp phát hiện giả định sai về ranh giới thông điệp, nhưng không thay thế được bài kiểm thử TCP thực tế về tải, timeout, mất kết nối, TLS hoặc tốc độ đọc chậm của client.

## 8. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Bất đồng bộ” nghĩa là tất cả I/O hoàn thành trên luồng nền riêng | API được gọi và quan sát kết quả theo kiểu bất đồng bộ; Netty thường dựa vào non-blocking readiness và EventLoop |
| Một kết nối có một EventLoop/luồng riêng | Một Channel gắn với một EventLoop; một EventLoop có thể quản lý nhiều Channel |
| TCP đọc một lần sẽ có đúng một thông điệp | TCP là dòng byte; phải tự xác định ranh giới thông điệp |
| Future ghi thành công nghĩa là đối tác đã xử lý yêu cầu | Nó báo trạng thái thao tác ghi của Netty, không thay thế xác nhận ở tầng ứng dụng |
| Callback nhanh là đủ để hệ thống luôn nhanh | Cần kiểm soát tải, bộ nhớ, hàng đợi outbound, giới hạn frame và downstream chậm |
| Dùng ByteBuf như byte[] thông thường | ByteBuf có vòng đời và có thể phải release/retain chính xác |
| Handler có thể dùng chung cho mọi Channel mà không cần xem xét | Handler có trạng thái phải được tạo theo kết nối hoặc bảo đảm an toàn khi chia sẻ; chỉ đánh dấu **@Sharable** khi thực sự an toàn |

## 9. Câu hỏi tự kiểm tra và bài thực hành

1. Trong mô hình một luồng cho mỗi kết nối, luồng làm gì khi client chưa gửi dữ liệu? EventLoop thay đổi cách xử lý đó như thế nào?
2. Vì sao **writeAndFlush** không nên được hiểu là “client đã nhận và xử lý phản hồi”?
3. Nếu cùng EventLoop phục vụ hàng trăm Channel, một handler dùng **Thread.sleep(2000)** sẽ gây tác động gì?
4. Khi client gửi **hello** và dấu xuống dòng thành hai lần ghi TCP, **LineBasedFrameDecoder** phải xuất ra bao nhiêu thông điệp?
5. Trong **SimpleChannelInboundHandler<ByteBuf>**, vì sao ví dụ echo byte cần **retainedDuplicate()**?
6. Thay phần echo bằng xử lý chậm có giới hạn hàng đợi, mô phỏng client đọc chậm và quan sát **isWritable()**. Nêu cách bạn sẽ điều tiết lượng dữ liệu outbound mà vẫn bảo toàn thứ tự thông điệp.

**Kết luận kỹ thuật:** Netty tạo ra khả năng mở rộng nhờ tách **thời điểm sự kiện I/O sẵn sàng** khỏi **cách ứng dụng xử lý sự kiện**, dùng EventLoop để dùng chung luồng giữa nhiều Channel và pipeline để tổ chức codec/handler. Hiệu quả của mô hình phụ thuộc vào các callback ngắn, giao thức đóng khung rõ ràng, quản lý ByteBuf đúng quyền sở hữu và kiểm soát backpressure.
