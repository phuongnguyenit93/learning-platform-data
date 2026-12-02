# Mô phỏng mạng chậm, mất kết nối và bên nhận ngừng đọc

Trong module RUNTIME_NETWORK_ENGINE_NETTY, client và server xử lý I/O bất đồng bộ qua Channel, EventLoop và pipeline handler. Các bài kiểm thử chỉ chạy trên mạng loopback thường không bộc lộ được lỗi xuất hiện khi RTT tăng, băng thông giảm, kết nối đứt giữa chừng hoặc peer vẫn kết nối nhưng ngừng đọc dữ liệu.

Bài học này xây dựng cách kiểm thử ba tình huống đó cho ứng dụng Netty. Mục tiêu là xác minh ứng dụng giới hạn bộ nhớ, phản ứng đúng với lỗi I/O, giải phóng tài nguyên và điều tiết tốc độ gửi khi đường truyền không theo kịp. Nội dung thuộc chương Kiểm thử của module xây dựng client/server mạng bất đồng bộ với Netty, bao gồm TCP, UDP, codec, quản lý ByteBuf và backpressure.

## 1. Phân biệt ba tình huống cần mô phỏng

Ba tình huống có thể tạo ra biểu hiện giống nhau ở tầng ứng dụng — dữ liệu đến chậm hoặc không đến — nhưng nguyên nhân và tín hiệu quan sát khác nhau.

| Tình huống | Điều xảy ra | Tín hiệu thường quan sát được | Điều cần xác minh |
|---|---|---|---|
| Mạng chậm | Gói tin vẫn được truyền nhưng có độ trễ cao, băng thông thấp hoặc mất gói | Request hoàn tất muộn, throughput giảm, write có thể chờ lâu | Timeout hợp lý, hàng đợi có giới hạn, hệ thống vẫn tiến triển |
| Mất kết nối | Peer đóng socket, reset kết nối hoặc đường truyền bị đứt | channelInactive, exceptionCaught, write thất bại hoặc timeout | Đóng và giải phóng đúng, thông báo lỗi đúng, retry có giới hạn |
| Bên nhận ngừng đọc | TCP connection vẫn tồn tại nhưng ứng dụng phía nhận không lấy dữ liệu khỏi socket | TCP receive window thu hẹp; phía gửi dần bị chặn; dữ liệu outbound tồn đọng | Backpressure hoạt động, bộ nhớ không tăng vô hạn, producer biết tạm dừng |

Sơ đồ dưới đây mô tả đường đi của backpressure khi server tạm dừng đọc:

~~~mermaid
flowchart LR
    P[Producer phía gửi] --> C[Netty client Channel]
    C --> T[TCP send buffer]
    T --> N[Đường truyền]
    N --> R[TCP receive buffer phía server]
    R --> S[Server đặt autoRead = false]
    S --> R
    R -. "Buffer đầy, receive window thu hẹp" .-> N
    N -. "Socket phía gửi ghi chậm lại" .-> C
    C --> W["Outbound pending bytes vượt high watermark"]
    W --> E["channelWritabilityChanged"]
    E --> P
~~~

Cần giữ rõ ranh giới giữa ba tầng:

- TCP điều tiết luồng byte giữa hai socket. Khi ứng dụng nhận ngừng đọc, receive buffer có thể đầy và TCP giảm hoặc đóng cửa sổ nhận.
- Netty theo dõi lượng dữ liệu outbound đang chờ xử lý trong ChannelOutboundBuffer. Khi lượng này vượt ngưỡng cấu hình, Channel.isWritable() có thể chuyển thành false.
- Ứng dụng quyết định sẽ tạm dừng producer, giữ một lượng công việc có giới hạn, từ chối dữ liệu mới hay đóng kết nối.

Channel.isWritable() là tín hiệu về hàng đợi outbound của Netty, không phải xác nhận peer đã đọc hoặc xử lý thông điệp. Tương tự, write future thành công không chứng minh ứng dụng bên kia đã nhận và xử lý dữ liệu.

## 2. Chọn đúng tầng kiểm thử

Không có một công cụ duy nhất mô phỏng chính xác mọi dạng lỗi mạng. Nên chọn tầng kiểm thử theo điều cần chứng minh.

| Tầng | Công cụ | Phù hợp để kiểm tra | Giới hạn |
|---|---|---|---|
| Unit test handler | EmbeddedChannel | Decoder, encoder, state machine, xử lý exception, logic tạm dừng producer | Không tạo TCP socket, không mô phỏng TCP window hoặc packet loss |
| Integration test | ServerBootstrap và Bootstrap trên NIO loopback | Connect, close, read pause, write backlog, channelInactive | Buffer và lịch xử lý phụ thuộc hệ điều hành |
| Network fault test | Toxiproxy hoặc proxy kiểm thử tương đương | Latency, jitter, giới hạn bandwidth, timeout, reset peer | Cần quản lý tiến trình proxy và cấu hình toxic |
| OS network test | tc netem trên Linux | Delay, jitter, loss, reorder ở tầng mạng | Cần quyền cấu hình network; cách triển khai phụ thuộc môi trường |

### 2.1. Dùng EmbeddedChannel cho logic của handler

EmbeddedChannel hữu ích để kiểm tra dữ liệu đi qua pipeline mà không cần mở socket:

- Đưa một ByteBuf vào inbound bằng writeInbound và kiểm tra message đầu ra.
- Gửi message qua outbound bằng writeOutbound và xác minh bytes được encode.
- Đưa exception vào pipeline để kiểm tra handler chuyển trạng thái hoặc phát thông báo lỗi.
- Kết thúc test bằng finishAndReleaseAll() để giải phóng message còn nằm trong channel.

Ví dụ khung kiểm thử decoder:

~~~java
@Test
void decoderRejectsIncompleteFrame() {
    EmbeddedChannel channel = new EmbeddedChannel(new FrameDecoder());

    try {
        ByteBuf input = Unpooled.buffer();
        input.writeShort(20);
        input.writeByte(1);

        assertFalse(channel.writeInbound(input));
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Ví dụ chỉ minh họa cách tổ chức test; điều kiện frame cụ thể phải khớp với giao thức của ứng dụng. Không dùng EmbeddedChannel để kết luận TCP backpressure đã hoạt động. writeInbound đưa message trực tiếp vào pipeline, bỏ qua socket receive buffer và cơ chế đọc của hệ điều hành. Đặt autoRead=false trong test kiểu này cũng không chứng minh peer ở xa đã ngừng gửi.

### 2.2. Dùng socket thật để kiểm tra transport

Với TCP, tạo server và client trên 127.0.0.1 bằng NioServerSocketChannel và NioSocketChannel. Test có thể điều khiển thời điểm:

1. Server chấp nhận kết nối.
2. Server tắt tự động đọc bằng channel.config().setAutoRead(false).
3. Client gửi dữ liệu theo từng khối có giới hạn.
4. Test quan sát channelWritabilityChanged và trạng thái isWritable().
5. Server bật đọc trở lại, hoặc test đóng kết nối để kiểm tra đường dọn dẹp.

Socket thật giúp kiểm tra TCP flow control và vòng đời channel. Tuy nhiên, kích thước socket buffer có thể bị hệ điều hành điều chỉnh; không nên khẳng định một số byte cố định sẽ luôn làm channel chuyển sang non-writable trên mọi máy.

### 2.3. Dùng proxy để tạo điều kiện mạng có thể lặp lại

Toxiproxy cho phép đặt giới hạn bandwidth, latency, jitter, timeout hoặc reset ở giữa client và server. Ví dụ, để kiểm tra request/response dưới RTT cao, thêm latency vào đúng hướng truyền dữ liệu mà test cần làm chậm. Nếu kiểm tra cả request lẫn response, cấu hình cả hai hướng.

Trên Linux, tc netem có thể thêm delay và packet loss vào interface kiểm thử. Ví dụ sau thêm độ trễ trung bình 200 ms, jitter 50 ms và loss 1% trên loopback:

~~~bash
sudo tc qdisc add dev lo root netem delay 200ms 50ms loss 1%
~~~

Sau test, xóa cấu hình để không ảnh hưởng các lần chạy sau:

~~~bash
sudo tc qdisc del dev lo root
~~~

Các lệnh trên dành cho Linux và cần quyền phù hợp. Trên Windows hoặc môi trường CI không hỗ trợ tc netem, dùng proxy kiểm thử hoặc một network emulator được quản lý cùng test fixture.

## 3. Kiểm thử mạng chậm

“Mạng chậm” cần được tách thành các đặc tính riêng vì mỗi đặc tính tạo ra áp lực khác nhau:

- **Latency cao:** mỗi lượt request/response mất nhiều thời gian hơn, kể cả khi tổng lượng dữ liệu nhỏ.
- **Bandwidth thấp:** dữ liệu vẫn đến đều nhưng tốc độ truyền bị giới hạn; hàng đợi outbound có thể tích lũy nếu producer gửi nhanh hơn tốc độ truyền.
- **Jitter:** thời gian truyền thay đổi giữa các gói hoặc các request, khiến độ trễ không ổn định.
- **Packet loss:** TCP phải truyền lại segment bị mất; ứng dụng thường thấy thời gian hoàn tất tăng thay vì nhận được một sự kiện “mất gói” trực tiếp.

Một test hữu ích nên ghi nhận cả thời gian hoàn tất lẫn tài nguyên tiêu thụ. Chỉ kiểm tra request cuối cùng có thành công hay không sẽ bỏ sót trường hợp hệ thống giữ quá nhiều message trong bộ nhớ trong suốt thời gian chờ.

### 3.1. Các hành vi cần xác minh

Với một luồng request/response, kiểm tra:

- Deadline của request được áp dụng và trả lỗi khi quá hạn.
- Số request đang chờ và số byte trong hàng đợi có giới hạn.
- Producer giảm tốc hoặc tạm dừng khi channel không writable.
- Khi mạng hồi phục, dữ liệu còn hợp lệ tiếp tục được xử lý.
- Một request hết hạn không làm callback của request khác bị hoàn tất nhầm.
- ByteBuf và các tài nguyên gắn với request được giải phóng cả ở nhánh thành công lẫn nhánh timeout.

Có thể dùng CONNECT_TIMEOUT_MILLIS để giới hạn thời gian thiết lập kết nối. Với thời gian chờ phản hồi, dùng deadline ở tầng giao thức hoặc ReadTimeoutHandler nếu hợp đồng của kết nối thực sự yêu cầu phải có dữ liệu đọc trong một khoảng thời gian. WriteTimeoutHandler hữu ích khi cần giới hạn thời gian một write operation chưa hoàn tất. IdleStateHandler phát sự kiện idle để ứng dụng tự quyết định cách xử lý.

Timeout đọc không đồng nghĩa với việc TCP chắc chắn đã mất kết nối. Một peer hợp lệ có thể đang xử lý lâu hoặc giao thức không yêu cầu gửi dữ liệu thường xuyên. Chọn timeout theo SLA và giao thức; tránh dùng một ngưỡng quá ngắn cho mọi loại request.

### 3.2. Không chặn EventLoop để chờ mạng

Không gọi Thread.sleep, chờ CountDownLatch.await() hoặc gọi thao tác I/O blocking trên EventLoop của channel. Nếu một handler chặn event loop, các channel khác dùng chung event loop cũng có thể ngừng xử lý I/O, khiến test tạo ra hiện tượng nghẽn giả.

Trong test, chờ điều kiện từ thread điều phối của test với deadline hữu hạn. Trong mã ứng dụng, dùng listener, future hoặc callback:

~~~java
channel.writeAndFlush(message).addListener(future -> {
    if (!future.isSuccess()) {
        handleWriteFailure(future.cause());
    }
});
~~~

Listener thường được gọi trên executor gắn với operation. Nếu phần xử lý tiếp theo tốn CPU hoặc block, chuyển công việc sang executor phù hợp; không giữ event loop bận.

## 4. Kiểm thử mất kết nối

Không gom mọi kiểu mất kết nối thành một test duy nhất. Ít nhất cần phân biệt các trường hợp sau:

| Kiểu ngắt | Cách tạo trong test | Hành vi mong đợi |
|---|---|---|
| Đóng bình thường | Peer gọi close() | Channel phía còn lại nhận EOF và đi vào trạng thái inactive |
| Reset kết nối | Proxy hoặc peer chủ động reset socket | I/O có thể thất bại với exception; channel được đóng và tài nguyên được dọn |
| Mất gói im lặng | Proxy bỏ gói hoặc network emulator blackhole traffic | Request không được treo vô hạn; deadline hoặc chính sách liveness kích hoạt |
| Ngắt khi đang ghi | Đóng/reset peer trong lúc outbound còn dữ liệu | Write future đang chờ được hoàn tất theo kết quả transport; buffer được giải phóng |

### 4.1. Quan sát vòng đời channel

Handler nên xử lý nhất quán các sự kiện liên quan:

- channelInactive báo channel không còn active.
- exceptionCaught nhận lỗi pipeline; handler phải quyết định ghi log, đóng channel hoặc chuyển lỗi lên tầng quản lý kết nối.
- Listener của ChannelFuture báo kết quả của connect, write hoặc close operation.

Không giả định mọi hệ điều hành sẽ phát cùng một loại exception cho cùng một kiểu ngắt. Test nên xác minh trạng thái cuối cùng, việc giải phóng tài nguyên và thông báo ở tầng ứng dụng; chỉ kiểm tra tên exception cụ thể khi hợp đồng của nền tảng thực sự yêu cầu.

Ví dụ handler tối thiểu:

~~~java
final class ConnectionLifecycleHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        notifyConnectionClosed();
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        reportTransportFailure(cause);
        ctx.close();
    }
}
~~~

notifyConnectionClosed() và reportTransportFailure() đại diện cho logic của ứng dụng. Các hàm này cần an toàn khi được gọi từ event loop, không thực hiện I/O blocking và không giả định callback chỉ xảy ra đúng một lần ở mọi tầng. Nếu nhiều sự kiện cùng dẫn đến đóng kết nối, dùng state transition có tính idempotent để không hoàn tất request hoặc phát thông báo đóng nhiều lần.

### 4.2. Kiểm tra retry có giới hạn

Retry là chính sách của tầng ứng dụng, không phải trách nhiệm tự động của Channel. Khi kiểm thử reconnect, xác minh:

- Có số lần thử tối đa và khoảng chờ tăng dần, kèm jitter để tránh nhiều client reconnect đồng thời.
- Không thực hiện thao tác chờ bằng cách block event loop.
- Channel cũ và các request gắn với channel cũ được kết thúc hoặc chuyển trạng thái rõ ràng.
- Chỉ retry thao tác an toàn. Nếu kết nối đứt sau khi gửi lệnh nhưng trước khi nhận phản hồi, client có thể không biết server đã xử lý lệnh hay chưa. Với thao tác không idempotent, cần idempotency key hoặc cơ chế đối soát ở giao thức.

Một write future thành công chỉ cho biết Netty/transport đã xử lý write operation theo hợp đồng của nó. Nó không xác nhận server đã đọc message, decode message hoặc commit nghiệp vụ.

## 5. Kiểm thử bên nhận ngừng đọc và backpressure

Đây là tình huống quan trọng khi server vẫn giữ TCP connection nhưng ứng dụng không tiêu thụ dữ liệu. Ví dụ, tầng xử lý phía server đang quá tải và muốn tạm dừng nhận thêm bytes.

### 5.1. Tạm dừng inbound read bằng autoRead

Mặc định, Netty thường tự yêu cầu đọc dữ liệu khi channel active. Khi ứng dụng cần dừng nhận tạm thời, có thể tắt auto-read:

~~~java
channel.config().setAutoRead(false);
~~~

Khi tầng xử lý đã có khả năng nhận thêm dữ liệu, bật lại:

~~~java
channel.config().setAutoRead(true);
~~~

Có thể dùng chế độ manual read và gọi channel.read() khi muốn yêu cầu một lượt đọc tiếp theo. Chính sách này hữu ích khi ứng dụng gắn việc đọc socket với sức chứa của hàng đợi xử lý.

autoRead=false chỉ dừng Netty chủ động đọc inbound từ socket. Nó không tự động dừng producer phía gửi. Khi receive buffer phía server đầy, TCP mới truyền áp lực ngược về socket gửi. Đó là lý do cần kiểm thử cả hai đầu của kết nối.

### 5.2. Theo dõi outbound writability

Cấu hình WriteBufferWaterMark với hai ngưỡng:

- **High watermark:** khi số byte outbound đang chờ vượt ngưỡng này, channel chuyển sang non-writable.
- **Low watermark:** channel trở lại writable khi số byte chờ giảm xuống dưới ngưỡng này.

Ví dụ cấu hình trên client:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
~~~

Trong ví dụ, low watermark là 32 KiB và high watermark là 64 KiB. Đây là giá trị minh họa; hãy chọn ngưỡng dựa trên kích thước message, số channel đồng thời và ngân sách bộ nhớ của tiến trình.

Producer nên dừng phát sinh write mới khi channel non-writable, sau đó tiếp tục khi channel writable trở lại:

~~~java
final class ProducerFlowHandler extends ChannelDuplexHandler {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        if (ctx.channel().isWritable()) {
            resumeProducer();
        } else {
            pauseProducer();
        }

        ctx.fireChannelWritabilityChanged();
    }
}
~~~

pauseProducer() và resumeProducer() phải điều khiển nguồn phát dữ liệu hoặc hàng đợi của ứng dụng. Không chỉ kiểm tra isWritable() rồi tiếp tục thêm vô hạn message vào một queue khác; như vậy chỉ chuyển điểm phình bộ nhớ từ Netty sang ứng dụng.

Thiết kế producer nên có giới hạn rõ ràng theo số message và tổng số byte. Khi đạt giới hạn, chọn chính sách phù hợp với nghiệp vụ: từ chối request mới, trả lỗi quá tải, bỏ dữ liệu có thể bỏ, ghi tạm vào storage hoặc đóng kết nối. Không có một chính sách chung đúng cho mọi giao thức.

### 5.3. Kiểm thử integration khi server không đọc

Ví dụ JUnit 5 dưới đây tạo TCP server thật trên loopback. Server tắt autoRead ngay trong initChannel; client gửi từng khối nhỏ và chờ channel chuyển sang non-writable.

~~~java
@Test
void senderBecomesNonWritableWhenPeerStopsReading() throws Exception {
    NioEventLoopGroup boss = new NioEventLoopGroup(1);
    NioEventLoopGroup workers = new NioEventLoopGroup(1);
    NioEventLoopGroup clients = new NioEventLoopGroup(1);

    CountDownLatch accepted = new CountDownLatch(1);
    CountDownLatch becameNonWritable = new CountDownLatch(1);
    AtomicInteger receivedMessages = new AtomicInteger();
    AtomicReference<Channel> serverPeer = new AtomicReference<>();

    Channel server = null;
    Channel client = null;

    try {
        server = new ServerBootstrap()
            .group(boss, workers)
            .channel(NioServerSocketChannel.class)
            .childOption(ChannelOption.SO_RCVBUF, 4 * 1024)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    // Tắt đọc trước khi channel được đăng ký và bắt đầu đọc.
                    ch.config().setAutoRead(false);
                    ch.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                        @Override
                        public void channelActive(ChannelHandlerContext ctx)
                                throws Exception {
                            serverPeer.set(ctx.channel());
                            accepted.countDown();
                            ctx.fireChannelActive();
                        }

                        @Override
                        public void channelRead(
                                ChannelHandlerContext ctx, Object msg) {
                            receivedMessages.incrementAndGet();
                            ReferenceCountUtil.release(msg);
                        }
                    });
                }
            })
            .bind(new InetSocketAddress("127.0.0.1", 0))
            .sync()
            .channel();

        client = new Bootstrap()
            .group(clients)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.SO_SNDBUF, 4 * 1024)
            .option(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(16 * 1024, 32 * 1024)
            )
            .handler(new ChannelDuplexHandler() {
                @Override
                public void channelWritabilityChanged(ChannelHandlerContext ctx)
                        throws Exception {
                    if (!ctx.channel().isWritable()) {
                        becameNonWritable.countDown();
                    }
                    ctx.fireChannelWritabilityChanged();
                }
            })
            .connect(server.localAddress())
            .sync()
            .channel();

        assertTrue(accepted.await(3, TimeUnit.SECONDS));

        byte[] chunk = new byte[4 * 1024];

        // Giới hạn tổng dữ liệu test để tránh tạo một hàng đợi vô hạn.
        for (int i = 0; i < 2048 && becameNonWritable.getCount() > 0; i++) {
            client.writeAndFlush(Unpooled.wrappedBuffer(chunk.clone()));
        }

        assertTrue(
            becameNonWritable.await(10, TimeUnit.SECONDS),
            "Client không chuyển sang non-writable trong thời hạn kiểm thử"
        );
        assertEquals(0, receivedMessages.get());
    } finally {
        if (client != null) {
            client.close().syncUninterruptibly();
        }

        Channel peer = serverPeer.get();
        if (peer != null) {
            peer.close().syncUninterruptibly();
        }

        if (server != null) {
            server.close().syncUninterruptibly();
        }

        clients.shutdownGracefully().syncUninterruptibly();
        workers.shutdownGracefully().syncUninterruptibly();
        boss.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

Test này minh họa cách tạo áp lực lên TCP socket và quan sát writability. SO_SNDBUF, SO_RCVBUF là gợi ý cấu hình cho hệ điều hành, không phải cam kết về kích thước buffer thực tế. Vì vậy:

- Nếu test chạy trên nhiều hệ điều hành, có thể cần điều chỉnh tổng lượng dữ liệu hoặc dùng proxy giới hạn bandwidth để ổn định điều kiện.
- Không khẳng định high watermark là ngưỡng TCP hay là số byte peer chưa đọc. Nó chỉ là ngưỡng hàng đợi outbound mà Netty theo dõi.
- Test không nên chờ vô hạn. Khi điều kiện không xuất hiện trong deadline, báo lỗi cùng thông tin cấu hình socket và môi trường.
- Dọn cả client, server child channel, server listening channel và các event loop group trong finally.

Để kiểm tra khả năng phục hồi, có thể mở lại đọc ở server bằng serverPeer.get().config().setAutoRead(true), sau đó xác minh client trở lại writable khi dữ liệu outbound được xử lý. Test phục hồi nên có deadline riêng và kiểm tra producer tiếp tục đúng từ vị trí đã tạm dừng.

### 5.4. Không nhầm inbound pause với outbound backpressure

Hai cơ chế có liên quan nhưng điều khiển hai hướng khác nhau:

| Cơ chế | Hướng tác động | Mục đích |
|---|---|---|
| setAutoRead(false) | Inbound ở channel nhận | Tạm dừng Netty đọc bytes từ socket |
| isWritable() | Outbound ở channel gửi | Báo hàng đợi ghi của Netty đang vượt ngưỡng |
| WriteBufferWaterMark | Outbound ở channel gửi | Định nghĩa ngưỡng chuyển writable/non-writable |
| Hàng đợi có giới hạn của ứng dụng | Tầng producer/consumer | Giới hạn tổng công việc và bộ nhớ mà ứng dụng giữ |

Một thiết kế có thể tạm dừng inbound khi hàng đợi xử lý đầy, đồng thời theo dõi outbound writability cho các phản hồi hoặc message gửi ngược. Cần kiểm thử từng hướng riêng và cả tình huống hai chiều cùng bị chậm.

## 6. Quản lý ByteBuf và tài nguyên khi test lỗi

Mạng chậm và mất kết nối thường làm thời gian sống của message dài hơn dự kiến. Điều đó khiến lỗi reference counting hoặc giữ buffer trong hàng đợi dễ xuất hiện.

- Khi inbound handler tiêu thụ ByteBuf và không chuyển tiếp message, handler phải release buffer.
- Khi chuyển message sang một hàng đợi bất đồng bộ ngoài pipeline, phải giữ quyền sở hữu rõ ràng; dùng retain() khi cần và release đúng một lần sau khi xử lý.
- Khi gọi writeAndFlush(msg), quyền sở hữu message outbound được chuyển cho pipeline. Không tiếp tục truy cập hoặc release buffer như thể ứng dụng vẫn sở hữu nó.
- Khi đóng channel hoặc write thất bại, Netty xử lý việc giải phóng các message còn nằm trong outbound buffer; ứng dụng vẫn phải giải phóng những buffer mà ứng dụng tự giữ trong queue riêng.
- Test nên kiểm tra cả nhánh timeout, exception, cancel và close để phát hiện buffer bị giữ lại.

Không dùng một queue không giới hạn để “đợi mạng nhanh trở lại”. Nếu producer tạo dữ liệu nhanh hơn tốc độ truyền trong thời gian dài, queue sẽ tăng cho đến khi tiến trình cạn bộ nhớ. Backpressure chỉ có tác dụng khi tín hiệu từ channel được nối với một giới hạn thực tế ở tầng ứng dụng.

## 7. TCP và UDP có hành vi khác nhau

Các bài kiểm thử bên nhận ngừng đọc ở trên tập trung vào TCP. TCP có luồng byte có thứ tự, retransmission và flow control. Khi receiver không đọc, receive window có thể thu hẹp và điều tiết tốc độ gửi.

UDP không có cơ chế flow control tương đương:

- DatagramChannel có thể gửi datagram trong khi phía nhận không đọc; datagram có thể bị drop khi buffer đầy.
- isWritable() vẫn có ý nghĩa đối với hàng đợi outbound cục bộ của Netty, nhưng không phản ánh khả năng nhận datagram của peer.
- UDP không tự retransmit hoặc bảo đảm thứ tự. Nếu giao thức cần xác nhận, retry hoặc giới hạn tốc độ, ứng dụng phải tự định nghĩa ACK, sequence number, timeout và chính sách bỏ gói.
- Kiểm thử UDP nên mô phỏng packet loss, reorder, duplication và receiver overload; không dùng kết quả TCP backpressure để kết luận UDP đã được bảo vệ.

## 8. Ma trận test đề xuất

Một bộ integration test có thể tổ chức theo ma trận sau. Mỗi test cần có deadline, giới hạn dữ liệu và cleanup rõ ràng.

| Kịch bản | Cách tạo lỗi | Assertion chính |
|---|---|---|
| RTT cao | Proxy thêm latency và jitter | Request không vượt deadline; không block event loop |
| Bandwidth thấp | Proxy giới hạn tốc độ | Queue có giới hạn; producer giảm tốc |
| Packet loss | Proxy hoặc tc netem thêm loss | Request có kết quả trong deadline; retry không tạo lặp nghiệp vụ |
| Peer đóng bình thường | Server gọi close | Client nhận trạng thái inactive và kết thúc request đang chờ |
| Peer reset | Proxy reset kết nối | Exception được xử lý; channel và buffer được dọn |
| Traffic bị blackhole | Proxy bỏ traffic | Timeout kích hoạt; không giữ request vô hạn |
| Receiver tạm dừng đọc | Server đặt auto-read false | Client cuối cùng chuyển non-writable khi đủ áp lực |
| Receiver đọc trở lại | Server bật auto-read | Outbound backlog giảm và producer tiếp tục |
| Receiver quá tải kéo dài | Dừng đọc vượt giới hạn queue | Ứng dụng từ chối hoặc xử lý theo chính sách overload |
| UDP receiver không đọc | Không consume datagram hoặc giới hạn receive buffer | Packet loss được xử lý theo giao thức; không giả định có TCP flow control |

Nên chạy unit test của handler thường xuyên, integration test TCP trên loopback trong CI, và network fault test ở một job riêng có proxy hoặc môi trường mạng được kiểm soát. Ghi lại loại fault, hướng truyền, cấu hình delay/bandwidth, số byte đã gửi, thời gian chờ và trạng thái channel để có thể tái hiện lỗi.

## 9. Checklist khi viết một test mạng có lỗi

Trước khi hoàn tất test, xác minh các điểm sau:

- Test mô tả rõ đang làm chậm chiều client-to-server hay server-to-client.
- Test phân biệt latency, bandwidth, packet loss, close, reset và blackhole.
- Mọi thao tác chờ đều có deadline hữu hạn.
- Không có thao tác blocking trong handler hoặc event loop.
- Số message và tổng byte được tạo trong test có giới hạn.
- Assertion tập trung vào hợp đồng của ứng dụng: trạng thái request, queue, channel, retry và giải phóng tài nguyên.
- Không phụ thuộc vào một kích thước socket buffer hoặc thời gian chuyển trạng thái cố định trên mọi hệ điều hành.
- Tất cả channel, proxy, event loop group và cấu hình network được dọn sau test.
- Với UDP, test có chính sách riêng cho mất gói và overload; không suy diễn từ TCP.

Khi các test này chạy ổn định, nhóm phát triển có bằng chứng rằng Netty client/server có thể phản ứng trước đường truyền chậm, kết nối bị ngắt và peer ngừng đọc mà không làm event loop bị chặn hoặc để hàng đợi bộ nhớ tăng vô hạn.

