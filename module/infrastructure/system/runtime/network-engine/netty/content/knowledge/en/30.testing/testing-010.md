# Kiểm thử tích hợp qua socket thật và cổng được cấp động

Kiểm thử tích hợp qua socket thật xác nhận rằng một ứng dụng Netty có thể mở socket, lắng nghe kết nối, chấp nhận client và trao đổi dữ liệu qua ngăn xếp mạng của hệ điều hành. Bài kiểm thử này bổ sung cho kiểm thử handler bằng `EmbeddedChannel`: nó đi qua transport TCP thực tế, nhưng vẫn chạy hoàn toàn trên loopback của máy kiểm thử, không cần máy chủ bên ngoài.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, kỹ năng này kết nối các phần đã học về `EventLoop`, `Channel`, pipeline và quản lý `ByteBuf` thành một luồng chạy có thể kiểm chứng. Một bài test tốt tự khởi động server, lấy cổng do hệ điều hành cấp, kết nối client, xác nhận dữ liệu nhận được và đóng toàn bộ tài nguyên kể cả khi assertion thất bại.

## Khi nào cần socket thật?

`EmbeddedChannel` rất phù hợp để kiểm tra một handler có biến đổi message đúng không, decoder có xử lý frame lỗi không, hoặc encoder có tạo đúng byte không. Tuy nhiên, nó không mở socket hệ điều hành. Vì vậy, nó không kiểm tra được các vấn đề phát sinh khi bind, connect, accept, đóng kết nối TCP hoặc phối hợp các channel qua transport NIO.

Hãy dùng kiểm thử socket thật khi cần xác nhận những hành vi như:

- Server bind được vào địa chỉ và cổng dự kiến, đồng thời client có thể kết nối đến server.
- Pipeline phía server và client được cài đặt đúng khi channel được khởi tạo.
- Dữ liệu thực sự đi qua TCP và đến được đầu bên kia.
- Lỗi kết nối, đóng channel và shutdown `EventLoopGroup` không làm bài test treo hoặc rò rỉ luồng.
- Cấu hình transport, timeout hoặc TLS của ứng dụng hoạt động trong môi trường gần với lúc chạy thật.

Không cần thay mọi bài test `EmbeddedChannel` bằng socket thật. Kiểm thử handler bằng channel nhúng thường nhanh và cô lập lỗi tốt hơn; kiểm thử socket thật nên tập trung vào ranh giới giữa ứng dụng và transport.

## Cấp cổng động bằng cách bind cổng 0

Không nên cố định cổng như `8080` trong test. Một tiến trình khác có thể đang dùng cổng đó, nhiều test có thể chạy song song, hoặc CI có thể chạy nhiều bản build trên cùng máy. Những tình huống này làm test thất bại ngẫu nhiên dù logic Netty vẫn đúng.

Với socket TCP, truyền cổng `0` vào địa chỉ bind để yêu cầu hệ điều hành chọn một cổng khả dụng:

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
InetSocketAddress address = new InetSocketAddress(loopback, 0);

Channel serverChannel = serverBootstrap.bind(address).sync().channel();
InetSocketAddress boundAddress =
    (InetSocketAddress) serverChannel.localAddress();
int assignedPort = boundAddress.getPort();
```

Chỉ đọc `localAddress()` sau khi bind hoàn tất thành công. Khi đó, `assignedPort` là cổng thực tế mà socket server đang lắng nghe; client có thể dùng chính cổng này để kết nối. Server vẫn giữ socket mở trong suốt bài test, vì vậy không có khoảng trống giữa thao tác tìm cổng và thao tác bind.

Tránh cách tạo một `ServerSocket(0)` để hỏi cổng trống, đóng socket đó rồi mới yêu cầu Netty bind vào cổng vừa tìm. Một tiến trình khác có thể chiếm cổng trong khoảng thời gian giữa hai thao tác. Hãy để chính channel Netty bind cổng `0`, sau đó lấy cổng từ channel đã bind.

Nên bind vào loopback, chẳng hạn `InetAddress.getLoopbackAddress()`, để bài test chỉ nhận kết nối nội bộ. Dùng cùng địa chỉ loopback cho server và client; không cần mở server ra mọi giao diện mạng bằng `0.0.0.0`. Cổng động giải quyết xung đột cổng, còn loopback giới hạn phạm vi truy cập của test.

## Một bài test TCP end-to-end

Ví dụ dưới đây dùng JUnit 5 và Netty NIO. Server nhận `ByteBuf` rồi echo nội dung về client. Client gửi một mảng byte và chờ phản hồi trong thời gian giới hạn. Mã tạo một `EventLoopGroup` riêng cho từng vai trò để vòng đời tài nguyên của bài test rõ ràng.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.io.ByteArrayOutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NettySocketIntegrationTest {
    private static final byte[] REQUEST =
        "netty-socket-test".getBytes(StandardCharsets.UTF_8);

    private final InetAddress loopback = InetAddress.getLoopbackAddress();

    private EventLoopGroup bossGroup;
    private EventLoopGroup workerGroup;
    private EventLoopGroup clientGroup;
    private Channel serverChannel;

    @BeforeEach
    void startServer() throws Exception {
        bossGroup = new NioEventLoopGroup(1);
        workerGroup = new NioEventLoopGroup(1);

        ServerBootstrap serverBootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            @Override
                            protected void channelRead0(
                                ChannelHandlerContext context, ByteBuf message) {
                                // Handler này tự giải phóng message sau channelRead0.
                                // retainedDuplicate tạo một tham chiếu mà outbound sở hữu.
                                context.writeAndFlush(message.retainedDuplicate());
                            }
                        }
                    );
                }
            });

        // Cổng 0 yêu cầu hệ điều hành cấp một cổng khả dụng.
        serverChannel = serverBootstrap
            .bind(new InetSocketAddress(loopback, 0))
            .sync()
            .channel();
    }

    @AfterEach
    void stopServerAndEventLoops() throws InterruptedException {
        if (serverChannel != null) {
            serverChannel.close().sync();
        }
        shutdown(clientGroup);
        shutdown(workerGroup);
        shutdown(bossGroup);
    }

    private static void shutdown(EventLoopGroup group)
        throws InterruptedException {
        if (group != null) {
            group.shutdownGracefully(0, 5, TimeUnit.SECONDS).sync();
        }
    }

    @Test
    @Timeout(value = 10, unit = TimeUnit.SECONDS)
    void clientReceivesEchoFromRealTcpServer() throws Exception {
        InetSocketAddress boundAddress =
            (InetSocketAddress) serverChannel.localAddress();
        int assignedPort = boundAddress.getPort();
        assertTrue(assignedPort > 0, "Hệ điều hành phải cấp một cổng TCP hợp lệ");

        CompletableFuture<byte[]> response = new CompletableFuture<>();
        clientGroup = new NioEventLoopGroup(1);

        Channel clientChannel = new Bootstrap()
            .group(clientGroup)
            .channel(NioSocketChannel.class)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            private final ByteArrayOutputStream received =
                                new ByteArrayOutputStream();

                            @Override
                            protected void channelRead0(
                                ChannelHandlerContext context, ByteBuf message) {
                                byte[] chunk = new byte[message.readableBytes()];
                                message.readBytes(chunk);
                                received.write(chunk, 0, chunk.length);

                                // TCP là byte stream: một lần write không bảo đảm
                                // tương ứng với đúng một lần channelRead.
                                if (received.size() >= REQUEST.length) {
                                    response.complete(received.toByteArray());
                                }
                            }

                            @Override
                            public void exceptionCaught(
                                ChannelHandlerContext context, Throwable cause) {
                                response.completeExceptionally(cause);
                                context.close();
                            }
                        }
                    );
                }
            })
            .connect(new InetSocketAddress(loopback, assignedPort))
            .sync()
            .channel();

        try {
            // wrappedBuffer chuyển quyền sở hữu ByteBuf cho thao tác write.
            clientChannel.writeAndFlush(Unpooled.wrappedBuffer(REQUEST.clone()))
                .sync();

            byte[] actual = response.get(5, TimeUnit.SECONDS);
            assertArrayEquals(REQUEST, actual);
        } finally {
            clientChannel.close().sync();
        }
    }
}
```

Các điểm cần chú ý trong ví dụ:

1. Server bind trực tiếp vào loopback với cổng `0`, chờ `ChannelFuture` hoàn tất rồi mới lấy `serverChannel.localAddress()`.
2. Client kết nối tới đúng cổng đã được cấp. Không có cổng cố định nào cần cấu hình trong test.
3. Server dùng `SimpleChannelInboundHandler<ByteBuf>`, vì vậy Netty tự release message đầu vào sau `channelRead0`. `retainedDuplicate()` tạo một tham chiếu mới để thao tác ghi outbound sở hữu; nếu chỉ chuyển tiếp `message` mà không retain trong handler tự release, buffer có thể bị giải phóng trước khi ghi xong.
4. Client gom các byte nhận được cho đến khi đủ độ dài mong đợi. TCP cung cấp một luồng byte; ranh giới của lần `write` phía gửi không phải ranh giới message được bảo đảm ở phía nhận.
5. `response.get(5, TimeUnit.SECONDS)` và `@Timeout` đặt giới hạn chờ. Test không dùng `Thread.sleep()` để đoán khi nào dữ liệu đến.
6. Client được đóng trong `finally`; server channel và ba `EventLoopGroup` được đóng trong `@AfterEach`. Vì vậy, tài nguyên vẫn được thu hồi khi assertion hoặc thao tác kết nối ném lỗi.

Các lời gọi `sync()`, `get()` và chờ latch trong ví dụ chạy trên luồng test của JUnit. Không gọi các thao tác chặn này từ handler hoặc callback đang chạy trên event loop: event loop cần tiếp tục xử lý I/O và callback để hoàn tất chính thao tác mà luồng đó đang chờ.

## Tổ chức vòng đời và tránh test chập chờn

Một test socket đáng tin cậy cần kiểm soát cả lúc khởi động lẫn lúc dừng:

| Giai đoạn | Việc cần làm | Lý do |
|---|---|---|
| Khởi tạo | Tạo `EventLoopGroup`, cấu hình `ServerBootstrap`, bind loopback với cổng `0` | Mỗi test có transport và cổng riêng |
| Xác nhận server | Chờ bind thành công, đọc cổng từ `serverChannel.localAddress()` | Client chỉ kết nối sau khi server thực sự lắng nghe |
| Kết nối | Dùng `Bootstrap` và `NioSocketChannel` để kết nối đến cổng vừa cấp | Kiểm tra đường đi TCP thật qua hệ điều hành |
| Trao đổi dữ liệu | Gửi message, thu thập byte phản hồi và đặt timeout hữu hạn | Tránh phụ thuộc vào thời điểm lập lịch hoặc phân mảnh TCP |
| Dọn dẹp | Đóng client, server channel rồi shutdown các group | Tránh rò rỉ socket, event loop và thread giữa các test |

Một số nguyên tắc giúp giảm lỗi ngẫu nhiên:

- Không dùng `Thread.sleep()` để chờ server sẵn sàng hoặc chờ response. Dùng `ChannelFuture`, `CompletableFuture`, `CountDownLatch` hoặc cơ chế đồng bộ có timeout.
- Không chia sẻ `EventLoopGroup` hoặc handler có trạng thái mutable giữa các test chạy song song, trừ khi thiết kế test chủ động quản lý việc chia sẻ đó. Tạo handler trong `ChannelInitializer` giúp mỗi channel có instance riêng.
- Đặt timeout cho cả test và các thao tác chờ kết quả. Khi timeout xảy ra, vẫn phải chạy cleanup để đóng channel và group.
- Không giả định một lần gửi tạo ra một lần nhận. Với giao thức ứng dụng, hãy kiểm thử decoder/encoder và framing rõ ràng, ví dụ length field hoặc delimiter; bài echo trên chỉ gom byte theo độ dài đã biết để minh họa transport.
- Giữ bài test độc lập với mạng bên ngoài, DNS và dịch vụ dùng chung. Loopback giúp kết quả ổn định và không phụ thuộc kết nối Internet.
- Nếu test chạy song song, cổng `0` cho phép mỗi server được hệ điều hành cấp cổng riêng. Không cần tự quét dải cổng hoặc dùng chung một cổng cố định.

Nếu server chấp nhận nhiều client hoặc test tạo kết nối mà không đóng ngay, hãy theo dõi các child channel bằng `ChannelGroup` và đóng group đó trong cleanup. Đóng listening channel chỉ ngăn kết nối mới; nó không thay thế việc đóng những kết nối đã được accept.

## Mở rộng cho UDP và TLS

Với UDP, nguyên tắc cấp cổng động vẫn tương tự: bind `NioDatagramChannel` vào `new InetSocketAddress(loopback, 0)`, chờ bind thành công rồi lấy cổng từ `channel.localAddress()`. Tuy nhiên, UDP truyền từng datagram qua `DatagramPacket`; test cần xác nhận ranh giới và địa chỉ của datagram, không gom byte như luồng TCP. Khi gửi, dùng địa chỉ đích lấy từ socket server đã bind.

Nếu ứng dụng dùng TLS, một bài test TCP thuần chỉ chứng minh kết nối và truyền byte qua socket. Hãy cài `SslHandler` trong pipeline test bằng cấu hình chứng thư phù hợp, chờ `handshakeFuture()` hoàn tất với timeout rồi mới gửi dữ liệu ứng dụng. Khi đó test mới xác nhận được cả handshake và luồng dữ liệu sau TLS.

Ví dụ trên dùng transport NIO của Netty (`NioServerSocketChannel`, `NioSocketChannel`). Nếu môi trường production dùng transport native như epoll hoặc kqueue, có thể bổ sung một nhóm integration test tương ứng khi thư viện native khả dụng. Không nên để test NIO được hiểu nhầm là đã xác nhận mọi transport native.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Bind thất bại | Địa chỉ không hợp lệ, group đã shutdown hoặc lỗi hệ điều hành | Kiểm tra nguyên nhân của `ChannelFuture`; xác nhận group còn hoạt động và địa chỉ loopback được hỗ trợ |
| Client kết nối sai cổng | Đọc cổng trước khi bind hoàn tất hoặc dùng nhầm cổng cấu hình cố định | Chỉ lấy cổng từ `serverChannel.localAddress()` sau `bind().sync()` |
| Test thỉnh thoảng báo cổng đã được dùng | Test dùng cổng cố định hoặc tự dò cổng rồi mới bind | Bind trực tiếp với cổng `0` trong từng test |
| Test chờ response đến timeout | Server chưa accept, pipeline không được cài đúng, hai bên dùng sai địa chỉ hoặc handler không phản hồi | Kiểm tra connect future, pipeline hai phía và exception; ghi lại local/remote address khi cần |
| Test pass cục bộ nhưng treo ở CI | Thiếu timeout hoặc không cleanup khi test lỗi | Đặt timeout hữu hạn và đóng mọi channel/group trong `finally` hoặc lifecycle hook |
| Có cảnh báo leak `ByteBuf` | Handler giữ buffer nhưng không release, hoặc chuyển buffer qua handler tự release mà không retain | Xác định quyền sở hữu ở từng bước; dùng `retainedDuplicate()` khi chuyển tiếp từ `SimpleChannelInboundHandler` |

Khi cần chẩn đoán, ghi lại địa chỉ local và remote, trạng thái `ChannelFuture` và nguyên nhân exception. Không ghi payload nhạy cảm vào log chỉ để làm test dễ debug.

## Checklist hoàn thành

- [ ] Server bind loopback bằng cổng `0` và chỉ công bố cổng sau khi bind thành công.
- [ ] Client kết nối bằng cổng đọc từ server channel đang hoạt động.
- [ ] Test xác nhận dữ liệu nhận được bằng nội dung hoặc byte mong đợi, không chỉ xác nhận connect thành công.
- [ ] Các thao tác chờ đều có timeout và không chặn event loop.
- [ ] Quyền sở hữu `ByteBuf` được giữ đúng khi handler đọc, chuyển tiếp hoặc ghi dữ liệu.
- [ ] Client channel, server channel và mọi `EventLoopGroup` được đóng kể cả khi test thất bại.
- [ ] Test không phụ thuộc cổng cố định, dịch vụ bên ngoài hoặc thời gian chờ bằng `sleep`.

Khi các điều kiện này được đáp ứng, kiểm thử socket thật cung cấp bằng chứng rằng cấu hình Netty có thể hoạt động qua transport của hệ điều hành trong một kịch bản tích hợp có thể lặp lại. Các bài test `EmbeddedChannel` vẫn đảm nhiệm việc kiểm tra chi tiết từng handler và codec; hai lớp kiểm thử bổ sung cho nhau để bao phủ pipeline lẫn kết nối mạng thực tế.
