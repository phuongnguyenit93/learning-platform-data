# Kiểm chứng không còn luồng, buffer và cổng bị giữ sau shutdown

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, một tiến trình chỉ được xem là dừng sạch khi mọi tài nguyên do ứng dụng sở hữu đã đi đến trạng thái kết thúc có thể kiểm chứng. Đóng socket nghe mới chỉ ngăn kết nối mới; thao tác đó chưa chứng minh các kết nối con, EventLoop, tác vụ đang chạy hay ByteBuf đã được giải phóng.

Bài học này xây dựng cách kiểm tra vòng đời dừng của một dịch vụ Netty TCP. Cùng nguyên tắc đó áp dụng cho client, UDP, transport native như epoll/kqueue và các nhóm executor phụ.

Sau bài học, bạn có thể:

- Xác định các tài nguyên cần đóng và chủ sở hữu của từng tài nguyên.
- Tổ chức shutdown theo thứ tự để ngừng nhận việc mới, hoàn tất công việc đang chạy và đóng Channel.
- Chờ EventLoopGroup kết thúc từ một luồng điều phối bên ngoài.
- Theo dõi quyền sở hữu ByteBuf và phát hiện nhánh retain/release bị bỏ sót.
- Viết kiểm thử chứng minh Channel đã đóng, cổng có thể bind lại và các nhóm luồng đã terminate.

## 1. Shutdown sạch nghĩa là gì?

Một dịch vụ Netty thường sở hữu nhiều loại tài nguyên có vòng đời khác nhau:

| Tài nguyên | Dấu hiệu còn bị giữ | Bằng chứng cần thu thập |
|---|---|---|
| Server Channel | Vẫn nhận kết nối hoặc socket nghe chưa đóng | Close future hoàn tất, **isOpen()** và **isActive()** đều false |
| Channel kết nối | Socket con vẫn hoạt động sau khi server ngừng nghe | Đã đóng toàn bộ Channel con được quản lý |
| EventLoopGroup | Luồng I/O vẫn chạy hoặc executor chưa kết thúc | **terminationFuture()** hoàn tất và **isTerminated()** là true |
| ByteBuf | Reference count còn lớn hơn 0 do quyền sở hữu bị bỏ quên | Mọi lease do ứng dụng quản lý đã được trả; leak detector không báo rò rỉ |
| Tác vụ nền và timer | Callback tiếp tục chạy hoặc giữ tham chiếu tới Channel/buffer | Đã ngừng lập lịch, hủy timer và hoàn tất tác vụ đang chạy |
| Executor do ứng dụng tạo | Worker thread vẫn sống sau khi Netty đã dừng | Executor riêng đã shutdown và termination future hoàn tất |

Cần phân biệt tài nguyên của Netty với tài nguyên do ứng dụng tạo thêm. **EventLoopGroup** không tự quản lý một **ExecutorService** riêng mà ứng dụng dùng để xử lý nghiệp vụ. Nếu pipeline gửi công việc sang business executor, scheduler hoặc hàng đợi nội bộ, ứng dụng phải dừng và chờ các thành phần đó theo vòng đời riêng.

Một lần shutdown có bằng chứng tốt thường thỏa mãn đồng thời các điều kiện sau:

1. Không còn nhận kết nối hoặc yêu cầu mới.
2. Các yêu cầu đang xử lý đã hoàn tất hoặc bị kết thúc theo deadline đã định.
3. Server Channel và mọi Channel con do dịch vụ quản lý đã đóng.
4. Các tác vụ nền, timer và executor do ứng dụng sở hữu đã dừng.
5. Các EventLoopGroup đã terminate.
6. Bộ đếm quyền sở hữu buffer của ứng dụng trở về 0; kiểm tra leak không ghi nhận rò rỉ.
7. Trong kiểm thử tích hợp, endpoint cũ có thể được bind lại với cùng cấu hình socket phù hợp.

Không nên dùng một dấu hiệu đơn lẻ để kết luận. Ví dụ, **serverChannel.isOpen() == false** không nói gì về các socket con; tiến trình không còn luồng mang tên **nioEventLoopGroup** cũng không chứng minh ByteBuf đã được release.

## 2. Xác định rõ ai sở hữu tài nguyên

Trước khi viết mã shutdown, hãy lập danh sách nơi tạo và nơi đóng tài nguyên:

- Thành phần khởi tạo **NioEventLoopGroup**, **EpollEventLoopGroup** hoặc **KQueueEventLoopGroup** chịu trách nhiệm gọi **shutdownGracefully()** và chờ kết thúc.
- Thành phần bind server chịu trách nhiệm đóng Channel nghe.
- Thành phần tạo kết nối client, datagram hoặc accepted child Channel phải đăng ký chúng vào bộ quản lý Channel của dịch vụ.
- Thành phần gọi **retain()**, **retainedSlice()** hoặc **readRetainedSlice()** phải xác định rõ nơi gọi **release()** tương ứng.
- Thành phần tạo scheduler hoặc business executor phải ngừng nhận tác vụ mới, hủy lịch và chờ tác vụ đang chạy.
- Mọi callback bất đồng bộ phải có quy tắc xử lý khi Channel đã đóng hoặc executor từ chối tác vụ.

Quyền sở hữu ByteBuf đặc biệt quan trọng. Một buffer có reference count ban đầu bằng 1. Mỗi lần tăng quyền sở hữu bằng **retain()** cần có một lần giảm tương ứng bằng **release()**. Các thao tác như **slice()** và **duplicate()** thông thường tạo view dùng chung reference count mà không tăng count; các biến thể **retainedSlice()** và **retainedDuplicate()** thì tăng count.

Một số handler đã có quy tắc giải phóng riêng:

- **SimpleChannelInboundHandler** tự release message sau khi **channelRead0** kết thúc theo cấu hình mặc định.
- **ChannelInboundHandlerAdapter** không tự release message. Handler phải release hoặc chuyển giao quyền sở hữu cho handler tiếp theo.
- Khi gọi **ctx.fireChannelRead(msg)**, handler chuyển quyền xử lý message sang bước kế tiếp. Nếu vẫn muốn dùng message sau khi chuyển tiếp, phải giữ thêm một reference trước đó.
- Khi chuyển ByteBuf sang tác vụ chạy ở executor khác, tác vụ đó phải giữ reference hợp lệ và release trong **finally**, kể cả khi xử lý phát sinh exception.

## 3. Dừng theo thứ tự có kiểm soát

Một quy trình phù hợp cho server thường có các giai đoạn sau:

1. **Ngừng nhận việc mới.** Đánh dấu instance không còn sẵn sàng nhận traffic, ngừng producer nội bộ và từ chối công việc mới theo chính sách của dịch vụ.
2. **Đóng Channel nghe.** Khi close future hoàn tất, server không còn nhận kết nối mới qua listener đó.
3. **Drain công việc đang chạy.** Chờ request, write hoặc tác vụ nghiệp vụ đang thực hiện đến một deadline hữu hạn. Nếu hết deadline, áp dụng chính sách hủy hoặc đóng kết nối đã định trước.
4. **Hủy timer và tác vụ định kỳ.** Giữ tham chiếu tới các **ScheduledFuture** do ứng dụng tạo để có thể cancel chúng; ngăn callback mới được lên lịch.
5. **Đóng mọi Channel còn lại.** Đóng cả accepted child Channel, client Channel và DatagramChannel thuộc dịch vụ. Đóng server Channel không tự động thay thế bước quản lý các Channel con.
6. **Dừng các executor phụ.** Ngừng business executor và scheduler do ứng dụng sở hữu, sau đó chờ chúng kết thúc.
7. **Dừng EventLoopGroup.** Gọi **shutdownGracefully()** cho các group và chờ termination future hoàn tất.
8. **Ghi nhận kết quả.** Chỉ báo shutdown hoàn tất khi các điều kiện kiểm chứng đã đạt; nếu timeout, ghi rõ thành phần chưa dừng.

Thứ tự này giúp tránh tình huống một tác vụ mới tiếp tục tạo Channel hoặc gửi công việc vào EventLoop trong lúc group đang shutdown. Các deadline cần hữu hạn để shutdown không treo vô thời hạn.

## 4. Quản lý Channel và chờ EventLoopGroup

Có thể dùng **ChannelGroup** để gom listener và các Channel con. Ví dụ dưới đây dùng NIO transport; với epoll hoặc kqueue, thay lớp Channel và EventLoopGroup tương ứng nhưng vẫn giữ nguyên nguyên tắc vòng đời.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.ImmediateEventExecutor;

import java.util.concurrent.TimeUnit;

final class NettyServer implements AutoCloseable {
    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    // ImmediateEventExecutor không tạo một thread quản lý ChannelGroup riêng.
    private final ChannelGroup channels =
            new DefaultChannelGroup("service-channels", ImmediateEventExecutor.INSTANCE);

    private volatile Channel serverChannel;

    void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        channels.add(ch);
                        ch.pipeline().addLast(new ChannelInboundHandlerAdapter());
                    }
                });

        ChannelFuture bind = bootstrap.bind(port).sync();
        serverChannel = bind.channel();
        channels.add(serverChannel);
    }

    @Override
    public void close() throws InterruptedException {
        // Gọi close() từ lifecycle thread, tuyệt đối không gọi trên EventLoop.
        try {
            Channel listener = serverChannel;
            if (listener != null) {
                listener.close().sync();
            }

            // Bao gồm listener và mọi child Channel đã đăng ký.
            channels.close().await();
        } finally {
            // Luôn khởi động shutdown của cả hai group, kể cả khi đóng Channel lỗi.
            workerGroup.shutdownGracefully(0, 10, TimeUnit.SECONDS);
            bossGroup.shutdownGracefully(0, 10, TimeUnit.SECONDS);
        }

        // Chờ từ thread điều phối, không chặn EventLoop đang cần chạy task kết thúc.
        boolean workersDone =
                workerGroup.terminationFuture().await(12, TimeUnit.SECONDS);
        boolean bossDone =
                bossGroup.terminationFuture().await(12, TimeUnit.SECONDS);

        if (!workersDone || !bossDone
                || !workerGroup.isTerminated()
                || !bossGroup.isTerminated()) {
            throw new IllegalStateException("Netty EventLoopGroup chưa terminate đúng hạn");
        }
    }
}
```

Ví dụ tập trung vào việc đóng Channel và EventLoopGroup. Trong dịch vụ thực tế, hãy thực hiện bước ngừng nhận việc, drain request và hủy timer trước đoạn đóng Channel; đồng thời quản lý các executor nghiệp vụ riêng. Nếu server có client Channel hoặc DatagramChannel, hãy đăng ký chúng vào cùng bộ quản lý hoặc vào các nhóm có vòng đời được điều phối tương tự.

Tham số **quietPeriod** bằng 0 trong ví dụ giúp quá trình dừng mang tính trực tiếp, phù hợp với minh họa và một số bài kiểm thử. Trong production, có thể chọn quiet period lớn hơn để cho phép các tác vụ cuối cùng được submit trong khoảng yên lặng đã định. **timeout** là giới hạn cho quá trình shutdown của executor; ứng dụng vẫn cần deadline chờ và ghi nhận trường hợp timeout.

Không gọi **sync()**, **await()** hoặc chờ **terminationFuture()** từ chính EventLoop đang bị dừng. Nếu một handler gọi shutdown rồi chặn chờ group, EventLoop có thể không còn cơ hội xử lý các callback cần thiết để hoàn tất việc đóng. Hãy giao yêu cầu shutdown cho lifecycle thread hoặc một thành phần điều phối bên ngoài.

## 5. Kiểm soát vòng đời ByteBuf qua tác vụ bất đồng bộ

Lỗi thường gặp là handler chuyển ByteBuf sang business executor, sau đó Netty release message gốc khi handler kết thúc trong khi tác vụ nghiệp vụ vẫn đang đọc dữ liệu. Cách xử lý là giữ thêm reference cho tác vụ và release reference đó trong mọi đường thoát.

Ví dụ sau dùng **SimpleChannelInboundHandler**, vì vậy message đầu vào sẽ được handler tự release sau khi **channelRead0** kết thúc:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class AsyncBufferHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor businessExecutor;

    AsyncBufferHandler(Executor businessExecutor) {
        this.businessExecutor = businessExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // retainedDuplicate() tạo view và giữ thêm một reference.
        ByteBuf taskBuffer = msg.retainedDuplicate();

        try {
            businessExecutor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Executor từ chối task: task không chạy, nên handler phải trả reference.
            taskBuffer.release();
            throw rejected;
        }
    }

    private void process(ByteBuf buffer) {
        // Đọc dữ liệu đồng bộ trong thời gian task đang giữ reference.
    }
}
```

Trong ví dụ này, reference ban đầu thuộc message đầu vào được **SimpleChannelInboundHandler** release khi handler kết thúc. Reference được tạo bởi **retainedDuplicate()** thuộc tác vụ nghiệp vụ và được release trong **finally**. Nếu executor từ chối tác vụ, nhánh **catch** release reference vì lambda sẽ không được thực thi.

Nếu executor có thể ném một loại exception khác trong lúc submit, hãy bảo đảm mọi nhánh submit thất bại đều trả reference. Nếu tác vụ được đưa vào hàng đợi có khả năng bị hủy trước khi chạy, logic hủy cũng phải release buffer. Khi task đã chạy, chỉ task đó mới nên kết thúc lease của nó; tránh release đồng thời từ cả callback hủy và **finally** nếu không có cơ chế ownership chống double-release.

Đối với **ChannelInboundHandlerAdapter**, hãy tự quyết định message được release hay chuyển tiếp. Không sao chép ví dụ trên rồi quên rằng handler loại này không tự release message đầu vào. Một quy tắc ownership rõ ràng ở mỗi ranh giới pipeline giúp việc shutdown có thể kiểm chứng.

## 6. Đo lường buffer và tác vụ còn tồn tại

Netty không cung cấp một con số tổng quát đáng tin cậy để hỏi rằng toàn bộ ByteBuf của ứng dụng còn bao nhiêu reference đang bị giữ. Vì vậy, hãy đặt instrumentation tại các điểm ứng dụng cấp phát, retain, chuyển giao và release buffer.

Một bộ đếm hữu ích nên đại diện cho **ownership lease** mà ứng dụng chịu trách nhiệm. Khi tạo thêm một reference cho tác vụ hoặc hàng đợi, tăng số lease; khi lease được release hoặc hủy, giảm số lease. Chỉ tăng ở nơi allocate nhưng bỏ qua **retain()** sẽ khiến số liệu thấp hơn thực tế. Ngược lại, giảm bộ đếm ở nhiều nhánh cho cùng một reference sẽ làm số liệu sai hoặc âm.

Có thể theo dõi các số liệu sau:

| Metric | Ý nghĩa | Điều kiện mong đợi khi dừng |
|---|---|---|
| **netty_active_channels** | Số Channel còn mở do dịch vụ quản lý | 0 |
| **netty_inflight_requests** | Request nghiệp vụ đang xử lý | 0 hoặc đã kết thúc theo chính sách timeout |
| **netty_outstanding_buffer_leases** | Reference lease mà ứng dụng còn trách nhiệm release | 0 |
| **netty_scheduled_jobs** | Timer hoặc tác vụ định kỳ còn được đăng ký | 0 tác vụ do dịch vụ sở hữu |
| **netty_eventloop_terminated** | Trạng thái kết thúc của từng EventLoopGroup | Tất cả group đều true |
| **netty_shutdown_duration_seconds** | Thời gian từ lúc bắt đầu đến lúc xác nhận dừng | Nằm trong ngân sách shutdown |
| **netty_shutdown_timeouts_total** | Số lần một thành phần không dừng đúng hạn | Không tăng trong vận hành bình thường |

Các bộ đếm nên được cập nhật bằng wrapper hoặc API quản lý ownership thống nhất. Không nên cho nhiều lớp tùy ý gọi **retain()** và **release()** mà không có cách quan sát tương ứng.

## 7. Dùng ResourceLeakDetector đúng mục đích

Netty có **ResourceLeakDetector** để tìm các đối tượng reference-counted bị bỏ quên. Khi điều tra trong môi trường kiểm thử, có thể bật mức **PARANOID** bằng tham số JVM:

```text
-Dio.netty.leakDetection.level=paranoid
```

Hoặc cấu hình trước khi tạo các buffer cần kiểm tra:

```java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

Mức **PARANOID** kiểm tra mọi allocation và tạo overhead đáng kể, vì vậy phù hợp với test hoặc phiên điều tra có kiểm soát hơn là mặc định cho production. Có thể dùng **touch("...")** trên buffer để thêm dấu mốc giúp xác định nơi buffer được chuyển giao.

Leak detector là bằng chứng hỗ trợ, không phải phép chứng minh tức thời rằng mọi buffer đã được release. Việc phát hiện leak phụ thuộc vào vòng đời đối tượng và quá trình garbage collection; một test kết thúc ngay sau **release** hoặc shutdown có thể chưa quan sát được log. Hãy kết hợp leak detector với bộ đếm ownership do ứng dụng quản lý, kiểm tra các nhánh exception/rejection và đọc log sau khi test hoàn tất.

Khi thấy leak report, lần theo các điểm retain, retained slice, queue và callback bất đồng bộ. Kiểm tra cả đường chạy thành công lẫn đường lỗi, timeout, hủy task và executor từ chối công việc.

## 8. Kiểm thử shutdown bằng nhiều lớp bằng chứng

Không một loại test nào kiểm tra được toàn bộ vòng đời. Hãy chia kiểm thử theo tài nguyên:

### 8.1. Kiểm thử handler và ByteBuf bằng EmbeddedChannel

**EmbeddedChannel** phù hợp để kiểm tra logic pipeline mà không cần mở socket thật. Sau khi gửi message qua handler, test phải đọc hoặc release các message đầu ra còn trong queue và gọi **finishAndReleaseAll()** khi kết thúc.

Ví dụ về thao tác dọn dẹp:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.util.ReferenceCountUtil;

EmbeddedChannel channel = new EmbeddedChannel(new YourHandler());

try {
    channel.writeInbound(Unpooled.wrappedBuffer(new byte[] {1, 2, 3}));

    // Đọc và kiểm tra message đầu ra nếu handler có phát sinh.
    Object outbound;
    while ((outbound = channel.readOutbound()) != null) {
        ReferenceCountUtil.release(outbound);
    }
} finally {
    channel.finishAndReleaseAll();
}
```

Nếu test lấy message từ inbound queue, test cũng phải xác định rõ ai release message đó. Không được giả định **EmbeddedChannel** tự release mọi message mà test đã lấy ra khỏi queue. Có thể dùng **ReferenceCountUtil.release()** để dọn các message reference-counted mà test sở hữu.

### 8.2. Kiểm thử EventLoopGroup

Tạo server bằng group riêng cho test, thực hiện shutdown và chờ **terminationFuture()** với timeout. Sau khi future hoàn tất, kiểm tra **isTerminated()** cho cả boss và worker group. Nếu test có business executor hoặc scheduler riêng, kiểm tra termination của chúng độc lập.

### 8.3. Kiểm thử Channel và cổng

Trong integration test:

1. Bind server vào cổng 0 để hệ điều hành cấp cổng trống.
2. Lưu địa chỉ thực tế từ **serverChannel.localAddress()**.
3. Tạo ít nhất một client để server có accepted child Channel.
4. Gọi quy trình shutdown của dịch vụ.
5. Xác nhận listener và các Channel con đã đóng.
6. Tạo một server mới với cấu hình socket tương thích và bind lại cùng địa chỉ.
7. Đóng server kiểm thử mới và dừng group của nó.

Bước bind lại cung cấp bằng chứng thực tế rằng listener cũ đã nhả endpoint trong điều kiện của môi trường test. Nếu bind lại thất bại, kiểm tra xem Channel nào còn mở, cấu hình **SO_REUSEADDR** có giống nhau không và hệ điều hành có chính sách socket nào ảnh hưởng đến phép thử hay không.

### 8.4. Kiểm thử deadline và lỗi

Cần có test cho các tình huống dễ làm shutdown bị kẹt:

- Một request nghiệp vụ chạy lâu hơn thời gian drain.
- Executor từ chối task sau khi bắt đầu shutdown.
- Một timer định kỳ đang chờ chạy.
- Handler phát sinh exception sau khi đã retain buffer.
- Một Channel đóng bất thường trong lúc đang ghi.
- Một tác vụ cố submit công việc mới sau khi hệ thống đã ngừng nhận việc.

Mỗi test cần xác định chính sách kết thúc: chờ, cancel, đóng Channel hay báo timeout. Kiểm tra cả trạng thái cuối cùng và log/metric giải thích nguyên nhân.

**EmbeddedChannel** không chứng minh được cổng TCP đã nhả hoặc EventLoopGroup thật đã terminate. Ngược lại, integration test bind socket không thay thế được kiểm tra ownership ByteBuf trong từng handler. Kết hợp các lớp test sẽ tạo ra bằng chứng đầy đủ hơn.

## 9. Quan sát tiến trình khi shutdown trong môi trường thật

Ghi một log có cấu trúc tại lúc bắt đầu và kết thúc shutdown. Log nên có mã instance, lý do dừng, thời gian bắt đầu, số Channel đang mở, số request đang chạy, số buffer lease, trạng thái từng EventLoopGroup và thành phần nào timeout. Không ghi nội dung payload hoặc dữ liệu nhạy cảm của kết nối.

Nếu group không terminate đúng hạn:

- Kiểm tra thread dump để tìm EventLoop đang chạy tác vụ chặn hoặc vòng lặp dài.
- Kiểm tra handler có gọi thao tác I/O đồng bộ hoặc chờ business executor trên EventLoop hay không.
- Kiểm tra timer có liên tục submit công việc mới trong thời gian shutdown hay không.
- Kiểm tra accepted Channel, client Channel và DatagramChannel có được đăng ký vào bộ quản lý vòng đời hay không.
- Kiểm tra tác vụ nghiệp vụ có giữ ByteBuf hoặc Channel trong queue sau khi executor ngừng nhận task hay không.

Tên thread như **nioEventLoopGroup**-* hữu ích khi đọc thread dump, nhưng không nên là assertion duy nhất trong test vì tên thread phụ thuộc transport và cấu hình. Bằng chứng chính vẫn là termination future của đúng group mà ứng dụng tạo và sở hữu.

Nếu tiến trình dùng nhiều transport hoặc nhiều server, hãy ghi trạng thái theo từng group. Một group đã terminate không chứng minh group khác, scheduler riêng hoặc executor nghiệp vụ đã dừng.

## 10. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đóng server Channel | Accepted child Channel có thể vẫn mở | Quản lý và đóng toàn bộ Channel con |
| Gọi **shutdownGracefully()** nhưng không chờ | Ứng dụng báo dừng trước khi luồng kết thúc | Chờ **terminationFuture()** với deadline |
| Chờ termination ngay trên EventLoop | Có thể deadlock hoặc ngăn callback kết thúc chạy | Chuyển việc chờ sang lifecycle thread |
| Quên cancel timer | Callback tiếp tục giữ tham chiếu hoặc submit task | Lưu **ScheduledFuture**, cancel và chờ tác vụ đang chạy |
| Retain ByteBuf rồi bỏ quên release | Buffer bị giữ, có thể gây tăng bộ nhớ | Gắn mỗi retain với một ownership lease và release trong mọi nhánh |
| Executor từ chối task nhưng không release buffer | Reference bị rò rỉ vì task không bao giờ chạy | Release ngay tại nhánh submit thất bại |
| Chỉ dựa vào leak detector | Có thể bỏ sót leak chưa được quan sát tại thời điểm test | Kết hợp leak detector với ownership counter và test nhánh lỗi |
| Chỉ kiểm tra số thread của tiến trình | Dễ nhầm thread dùng chung hoặc thread của thành phần khác | Kiểm tra đúng EventLoopGroup và executor do dịch vụ sở hữu |
| Không đặt deadline shutdown | Một tác vụ lỗi có thể giữ tiến trình dừng vô hạn | Đặt deadline cho drain, close và termination; ghi nhận timeout |

## 11. Quy trình kiểm chứng trước khi phát hành

Có thể dùng checklist sau trong runbook hoặc kiểm thử triển khai:

- [ ] Readiness đã chuyển sang trạng thái không nhận traffic mới.
- [ ] Listener Channel đã đóng và close future hoàn tất.
- [ ] Công việc đang chạy đã drain hoặc kết thúc theo deadline.
- [ ] Timer và tác vụ định kỳ do dịch vụ sở hữu đã bị hủy.
- [ ] Mọi Channel con, client Channel và DatagramChannel đã đóng.
- [ ] Business executor và scheduler riêng đã terminate.
- [ ] Boss và worker EventLoopGroup đã terminate.
- [ ] **netty_active_channels** bằng 0.
- [ ] **netty_outstanding_buffer_leases** bằng 0.
- [ ] Leak detector không ghi nhận leak trong lần chạy kiểm thử.
- [ ] Integration test bind lại được endpoint cũ với cấu hình phù hợp.
- [ ] Log shutdown ghi rõ thời gian, số liệu cuối và mọi timeout.

Nếu một điều kiện không đạt, trạng thái nên là **shutdown_incomplete** hoặc tương đương và kèm tên tài nguyên chưa kết thúc. Không ghi nhận thành công chỉ vì phương thức đóng đã được gọi.

## 12. Bài tập thực hành

Xây dựng một Netty TCP server có một boss group, một worker group, một ChannelGroup quản lý listener và child Channel, cùng một business executor để xử lý message.

1. Cho server nhận ít nhất một client và gửi một message được xử lý bất đồng bộ.
2. Dùng **retainedDuplicate()** để chuyển buffer sang business executor; bảo đảm release cả khi xử lý lỗi hoặc executor từ chối task.
3. Bổ sung cơ chế ngừng nhận request mới và drain request đang chạy với deadline.
4. Viết hàm shutdown đóng listener, các Channel còn lại, executor riêng và hai EventLoopGroup.
5. Viết test kiểm tra các Channel đóng, group terminate, số buffer lease bằng 0 và endpoint có thể bind lại.
6. Bật leak detector ở mức **PARANOID** trong test, cố ý tạo một nhánh thiếu release để quan sát báo cáo, sau đó sửa lỗi và chạy lại.

Kết quả cần nộp là mã shutdown, các test chứng minh từng loại tài nguyên đã kết thúc và một log tổng kết chứa trạng thái cuối. Khi có timeout, log phải chỉ ra group, Channel, executor hoặc ownership counter còn tồn tại để người vận hành biết cần điều tra ở đâu.

