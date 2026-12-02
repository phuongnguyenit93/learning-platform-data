# Dọn tài nguyên khi quá trình khởi tạo chỉ thành công một phần

> **Chương:** Khởi tạo ứng dụng  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Thu hồi đúng những tài nguyên đã cấp phát khi một bước khởi tạo client/server Netty bị lỗi, đồng thời tránh rò rỉ socket, luồng và bộ nhớ.

Khi khởi tạo một ứng dụng Netty, nhiều thao tác diễn ra nối tiếp hoặc bất đồng bộ: tạo EventLoopGroup, tạo executor nghiệp vụ, cấu hình ChannelPipeline, đăng ký Channel, bind cổng TCP/UDP, kết nối tới server khác, thực hiện TLS handshake và cuối cùng công bố dịch vụ đã sẵn sàng. Chỉ cần một bước ở giữa thất bại, các bước trước đó **có thể đã cấp phát tài nguyên thật**.

Ví dụ: server đã tạo 2 nhóm EventLoop và 1 thread pool, nhưng cổng TCP bị tiến trình khác chiếm giữ. Nếu chỉ bắt ngoại lệ rồi kết thúc phương thức mà không shutdown các nhóm luồng, ứng dụng có thể tiếp tục giữ thread nền. Ngược lại, nếu server đã bind thành công cổng thứ nhất rồi cấu hình cổng thứ hai thất bại, chỉ shutdown executor mà quên đóng cổng đầu tiên sẽ để lại một dịch vụ **khởi tạo dở dang**.

Bài này hướng dẫn xử lý **partial initialization** trong module **RUNTIME_NETWORK_ENGINE_NETTY**: ứng dụng bất đồng bộ dùng EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; các nguyên tắc tương tự còn áp dụng cho ByteBuf/reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Nội dung ưu tiên cơ chế khởi tạo và dọn tài nguyên; các bước kiểm tra học thuật chuyên sâu thuộc giai đoạn QA tiếp theo.

Sau bài học, bạn cần có khả năng:

1. Liệt kê tài nguyên nào đã được tạo ở mỗi bước khởi tạo và xác định **ai sở hữu trách nhiệm đóng**.
2. Phân biệt lỗi xảy ra **trước bind**, **trong lúc bind** và **sau khi bind thành công**.
3. Viết mã startup có **try/finally** để rollback cả khi exception xảy ra giữa các bước.
4. Dọn tài nguyên có thứ tự: **ngừng nhận kết nối → đóng Channel → xử lý kết nối con → dừng executor/EventLoopGroup**.
5. Xử lý khởi tạo bất đồng bộ mà không gọi **sync()/await()** trong callback EventLoop, đồng thời kiểm thử các điểm lỗi có chủ đích.

## 1. Partial initialization là gì và tại sao khó?

**Khởi tạo chỉ thành công một phần** xảy ra khi ít nhất một tài nguyên hoặc bước startup đã thành công nhưng ứng dụng chưa đạt điều kiện để phục vụ bình thường.

Một server Netty thường có luồng khởi tạo:

~~~mermaid
flowchart TD
    A[Đọc và kiểm tra cấu hình] --> B[Tạo boss EventLoopGroup]
    B --> C[Tạo worker EventLoopGroup]
    C --> D[Tạo executor và tài nguyên bổ trợ]
    D --> E[Chuẩn bị ServerBootstrap và pipeline]
    E --> F{bind TCP thành công?}
    F -- Không --> R[Rollback tài nguyên đã tạo]
    F -- Có --> G[Kiểm tra thêm readiness hoặc bind cổng khác]
    G --> H{Mọi điều kiện đã đạt?}
    H -- Không --> R
    H -- Có --> I[Đánh dấu READY]
    I --> J[Chạy và nhận request]
    J --> K[Shutdown có kiểm soát]
~~~

Các sự kiện lỗi có thể đến từ hai nơi:

- **Lỗi đồng bộ:** constructor ném exception, cấu hình sai, không đọc được file chứng chỉ, không thể cấp phát executor, một thao tác tạo tài nguyên thất bại ngay lúc gọi.
- **Lỗi bất đồng bộ:** **bootstrap.bind(...)**, **bootstrap.connect(...)**, **SslHandler.handshakeFuture()**, hoặc thao tác đăng ký/gửi dữ liệu trả về **Future** rồi hoàn tất thất bại sau đó.

Nếu chỉ bao **bootstrap.bind()** trong try/catch mà không xử lý Future, lỗi bất đồng bộ có thể bị bỏ sót. Nếu chỉ dùng listener Future mà quên quản lý các tài nguyên được tạo **trước** khi Future xuất hiện, startup lỗi vẫn có thể làm rò rỉ executor.

**Nguyên tắc:** Mỗi tài nguyên được cấp phát thành công phải được gắn ngay với một chủ sở hữu có đường dọn dẹp rõ ràng, kể cả khi bước kế tiếp ném exception.

## 2. Những tài nguyên nào thực sự cần dọn?

| Tài nguyên | Khi nào xuất hiện? | Ai dọn? | Hành vi dọn |
| --- | --- | --- | --- |
| **Boss EventLoopGroup** | Tạo server để accept TCP | Thành phần quản lý server | **shutdownGracefully()**, chờ termination theo chính sách |
| **Worker EventLoopGroup** | Xử lý I/O của Channel con | Thành phần quản lý server | Dừng sau khi đóng các Channel được phục vụ |
| **Executor nghiệp vụ / DefaultEventExecutorGroup** | Offload handler blocking hoặc CPU nặng | Thành phần đã tạo executor | Ngừng nhận việc mới, drain/hủy công việc, shutdown theo chính sách |
| **Server Channel** | Bootstrap bắt đầu bind/listen | Thành phần sở hữu server socket | **close()**, theo dõi **ChannelFuture** đóng |
| **Accepted child Channels** | Server đã accept kết nối TCP | Server / phiên kết nối theo hợp đồng | Đóng hoặc drain chủ động khi rollback/shutdown |
| **Client Channel** | Bootstrap connect; có thể có Channel ngay cả khi kết nối thất bại | Client/session manager | Đóng Channel, hủy pending request/timer |
| **DatagramChannel** | Bootstrap bind UDP | Thành phần sở hữu endpoint UDP | Đóng kênh và dọn handler |
| **SslContext và TLS state** | Chuẩn bị SSL context, tạo SslHandler | Thành phần tạo/quản lý TLS | Giải phóng theo hợp đồng provider/reference count, sau khi phiên dùng nó đã dừng |
| **Resolver, scheduler, file handle hoặc pool kết nối phụ trợ** | Tạo riêng trong startup | Thành phần tạo tài nguyên, trừ khi có chủ sở hữu khác | Gọi close/shutdown tương ứng, xử lý pending work |
| **ByteBuf có reference counting** | Tạo trong codec/handler hoặc giữ để gửi sau | Handler/đường xử lý đang sở hữu tham chiếu | **release()** đúng số lần, tránh double release |

**Không phải tài nguyên nào cũng do chính bài toán startup sở hữu.** Ví dụ nếu EventLoopGroup được truyền vào từ một thành phần quản lý chung, việc server con bind thất bại **không cho phép shutdown nhóm dùng chung đó**. Trước khi cleanup, xác định rõ tài nguyên thuộc nhóm:

- **Owned:** chính instance đang khởi tạo đã cấp phát; phải đóng trong rollback.
- **Borrowed/shared:** thành phần khác quản lý vòng đời; chỉ hoàn trả quyền dùng hoặc bỏ đăng ký phần mình.
- **Transferred:** quyền sở hữu đã được chuyển giao rõ ràng; phía nhận chịu trách nhiệm đóng.

Đây là lý do không nên đưa lời gọi **group.shutdownGracefully()** một cách mù quáng vào mọi handler lỗi: có thể vô tình giết nhiều dịch vụ khác đang chia sẻ cùng EventLoopGroup.

## 3. Xác định trạng thái startup và điểm có thể lỗi

Một cách tư duy an toàn là theo dõi **tài nguyên đã tạo được**, thay vì cố suy ra từ bước lẽ ra phải thực hiện tiếp theo.

| Điểm thất bại | Trạng thái có thể đã đạt | Cần thu hồi |
| --- | --- | --- |
| Validate cấu hình thất bại | Chưa tạo tài nguyên runtime | Không có Netty group để dọn |
| Tạo worker group thất bại sau khi boss đã tạo | Boss tồn tại; worker chưa chắc tồn tại | Shutdown boss; shutdown worker nếu đã cấp phát thành công |
| Khởi tạo TLS/executor thất bại | Các EventLoopGroup đã được tạo | Giải phóng tài nguyên vừa tạo và shutdown các group sở hữu |
| Cấu hình Bootstrap/handler thất bại trước bind | Group và phụ trợ đã tồn tại | Shutdown group, executor và tài nguyên phụ trợ |
| **bindFuture** thất bại | Server Channel có thể đã được tạo/đăng ký hoặc đã đóng bởi Netty | Đóng Channel nếu có; dọn phụ trợ và các nhóm EventLoop |
| Bind TCP thành công, bind cổng thứ hai thất bại | Cổng TCP thứ nhất đang lắng nghe | Đóng **mọi** Channel đã bind thành công trước khi shutdown |
| Startup thành công nhưng bước health/readiness tiếp theo lỗi | Có thể đã nhận kết nối con | Ngừng accept, đóng/drain child Channels, rồi dọn group |
| TLS handshake của một child Channel lỗi | Server tổng thể có thể vẫn hoạt động | Thường dọn **phiên đó**; chỉ rollback toàn server nếu chính sách startup yêu cầu |
| Ứng dụng bị yêu cầu dừng đúng lúc bind đang pending | Future bind chưa có kết quả cuối | Xử lý cạnh tranh STARTING/STOPPING, đóng Channel nếu bind thành công muộn |

Đừng đánh đồng **Channel đang active** với **dịch vụ READY**. Với server TCP, bind Future thành công có nghĩa socket đã bind/listen theo contract của transport; nó chưa chứng minh TLS, cơ sở dữ liệu, codec, downstream hay toàn bộ điều kiện readiness đã sẵn sàng.

### Cấu trúc trạng thái khi cần quản lý vòng đời

~~~text
NEW -> STARTING -> READY -> STOPPING -> STOPPED
         |           |
         +--> FAILED +--> FAILED/STOPPING

Tại mọi thời điểm:
  - Tài nguyên đã acquire phải thuộc một owner
  - STOPPING không nhận thêm request startup mới
  - Lỗi cũ hoặc callback đến muộn không được làm READY trở lại
  - cleanup có thể gọi lại an toàn (idempotent)
~~~

Nếu dùng startup bất đồng bộ và có nhiều request start/stop đồng thời, cần điều phối trạng thái qua **một executor quản lý vòng đời**, hoặc cơ chế đồng bộ rõ ràng. Chỉ đặt một biến boolean **started** chưa đủ cho các tình huống bind hoàn tất muộn sau khi stop được yêu cầu.

## 4. Thứ tự rollback và shutdown

Với server TCP có kết nối đang hoạt động, thứ tự dọn thường hợp lý là:

1. **Chặn khả năng READY/nhận công việc mới.** Cập nhật trạng thái stopping và bỏ endpoint khỏi readiness/discovery nếu hệ thống có cơ chế này.
2. **Đóng Channel lắng nghe.** Không nhận thêm kết nối mới qua socket đó.
3. **Đóng hoặc drain child Channels.** Khi có request đang chạy, quyết định cách hoàn tất, timeout và hủy pending response.
4. **Dừng các executor/handler phụ trợ do server sở hữu.** Chờ hoặc hủy công việc còn lại; release tài nguyên mà task đang giữ.
5. **Shutdown worker rồi boss EventLoopGroup** (hoặc theo phụ thuộc thực tế của ứng dụng), theo dõi các termination Future.
6. **Báo kết quả shutdown rõ ràng.** Nếu không hoàn tất trước thời hạn, phải ghi lại điều gì chưa dọn được; không coi là đã giải phóng tất cả.

~~~mermaid
flowchart LR
  A[Đặt STOPPING] --> B[Đóng listening Channel]
  B --> C[Đóng/drain child Channels]
  C --> D[Dừng handler executor]
  D --> E[Shutdown worker group]
  E --> F[Shutdown boss group]
  F --> G[Quan sát termination]
~~~

Thứ tự có thể thay đổi nếu hệ thống có protocol drain riêng hoặc executor được chia sẻ. Nguyên tắc cốt lõi là **không tắt executor mà các Channel còn cần để phát channelInactive, handlerRemoved, handshake/cleanup callback**. Đồng thời, tránh giữ một server socket tiếp tục nhận kết nối khi các worker đã dừng.

### Dọn resource an toàn khi lỗi tiếp tục xảy ra trong cleanup

Một lỗi dọn dẹp không nên khiến các tài nguyên còn lại bị bỏ qua. Chẳng hạn, nếu close server Channel thất bại hoặc timeout, vẫn cần thử shutdown group và ghi lại lỗi. Có thể viết helper **closeBestEffort** có timeout và lưu thông tin lỗi để báo cho hệ thống quản lý vòng đời.

**Lưu ý quan trọng về thread:** **ChannelFuture.sync()/await()** và **shutdownFuture.syncUninterruptibly()** có thể chặn. Chỉ gọi chúng trên một **luồng điều phối vòng đời được phép chờ**, ví dụ main của chương trình minh họa. Không được chờ các Future phụ thuộc chính EventLoop bên trong **channelRead**, **channelActive**, listener của bind Future hoặc callback TLS handshake.

## 5. Ví dụ Java: server TCP tự dọn nếu khởi tạo thất bại giữa chừng

Ví dụ dùng API **Netty 4.1.x**, chạy với các dependency Netty tương ứng trên classpath (đối với bài thực hành đơn giản có thể dùng **io.netty:netty-all** thuộc nhánh 4.1.x). Server nhận dòng UTF-8 và trả lời **echo:**. Nó tạo 3 nhóm tài nguyên do chính mình sở hữu:

- **bossGroup** để accept.
- **workerGroup** để xử lý I/O.
- **businessGroup** (DefaultEventExecutorGroup) làm executor riêng cho handler nghiệp vụ.

Tài nguyên được khai báo **null trước try**, chỉ gán sau khi constructor trả về thành công. Vì vậy nếu một constructor hoặc bind thất bại, **finally vẫn thấy và dọn được các thành phần đã cấp phát trước đó**. Server cũng quản lý các Channel con bằng **DefaultChannelGroup** để có thể đóng khi rollback sau bind.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;
import io.netty.util.concurrent.GlobalEventExecutor;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PartialBootstrapCleanupServer {
    private static final long CLOSE_WAIT_MS = 5_000;

    static final class EchoHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println("Write failed: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable error) {
            System.err.println("Handler error: " + error);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = null;
        EventLoopGroup workerGroup = null;
        DefaultEventExecutorGroup businessGroup = null;
        Channel serverChannel = null;

        // Nhóm Channel con chỉ là container theo dõi; nó không tự tạo
        // một EventLoopGroup thuộc vòng đời của server.
        ChannelGroup children =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        AtomicBoolean stopping = new AtomicBoolean(false);

        try {
            bossGroup = new NioEventLoopGroup(1);
            workerGroup = new NioEventLoopGroup();
            businessGroup = new DefaultEventExecutorGroup(4);
            final DefaultEventExecutorGroup handlerExecutor = businessGroup;

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // Có thể đang race với shutdown.
                        if (stopping.get()) {
                            child.close();
                            return;
                        }
                        children.add(child);
                        // Nếu STOPPING xảy ra ngay giữa hai thao tác,
                        // child vẫn được đóng kể cả khi snapshot group
                        // đã được chụp trước lúc child được thêm.
                        if (stopping.get()) {
                            child.close();
                            return;
                        }
                        child.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(handlerExecutor, "business",
                                new EchoHandler());
                    }
                });

            // bind() có thể trả future đang pending hoặc ném lỗi đồng bộ.
            ChannelFuture bindFuture =
                bootstrap.bind("127.0.0.1", 8080);

            // Giữ tham chiếu Channel TRƯỚC khi đợi future hoàn tất.
            // Như vậy finally vẫn xử lý được trường hợp bind thất bại.
            serverChannel = bindFuture.channel();

            // sync() chỉ ở main (luồng có quyền chờ), không ở EventLoop.
            bindFuture.sync();
            System.out.println("READY on 127.0.0.1:8080");
            serverChannel.closeFuture().sync();
        } finally {
            // Rollback cũng chạy nếu constructor, cấu hình hoặc bind lỗi.
            stopping.set(true);
            closeBestEffort(serverChannel);
            closeChildrenBestEffort(children);
            shutdownBestEffort(businessGroup, "business");
            shutdownBestEffort(workerGroup, "workers");
            shutdownBestEffort(bossGroup, "boss");
        }
    }

    private static void closeBestEffort(Channel channel) {
        if (channel == null) return;
        try {
            if (!channel.close().awaitUninterruptibly(CLOSE_WAIT_MS)) {
                System.err.println("Server Channel chưa đóng sau timeout");
            }
        } catch (RuntimeException error) {
            System.err.println("Không đóng được Server Channel: " + error);
        }
    }

    private static void closeChildrenBestEffort(ChannelGroup children) {
        try {
            if (!children.close().awaitUninterruptibly(CLOSE_WAIT_MS)) {
                System.err.println("Một số child Channel chưa đóng kịp");
            }
        } catch (RuntimeException error) {
            System.err.println("Không đóng hết child Channels: " + error);
        }
    }

    private static void shutdownBestEffort(
            EventExecutorGroup group, String name) {
        if (group == null) return;
        try {
            // Quiet period = 0 để rollback không đợi có khoảng nhàn rỗi;
            // timeoutGraceful = 5s; await tối đa 6s ở main.
            boolean done = group.shutdownGracefully(
                0, 5, TimeUnit.SECONDS
            ).awaitUninterruptibly(6, TimeUnit.SECONDS);
            if (!done) {
                System.err.println(name + " chưa terminate sau timeout");
            }
        } catch (RuntimeException error) {
            System.err.println("Shutdown group " + name + ": " + error);
        }
    }
}
~~~

Chạy server rồi dùng **nc 127.0.0.1 8080** (nếu đã cài netcat), nhập một dòng như **xin chao**; phản hồi dự kiến là **echo: xin chao**. Muốn quan sát lỗi bind, có thể cố ý để một tiến trình khác đang chiếm cổng 8080 và chạy server thêm lần nữa.

**Phân tích điểm quyết định trong ví dụ:**

1. **Try/finally bao phủ cả quá trình tạo group.** Nếu **workerGroup** hoặc **businessGroup** khởi tạo thất bại, các group đã tạo trước đó vẫn được shutdown.
2. **Channel được lưu ngay sau bind().** Khi **bindFuture.sync()** báo lỗi, đoạn **finally** vẫn có thể close Channel trả về, kể cả Netty đã tự đóng nó; close nhiều lần là thao tác được thiết kế an toàn ở mức Channel.
3. **Đóng listening Channel trước.** Server ngừng nhận kết nối mới rồi mới đóng các Channel con đã accept.
4. **ChannelGroup** theo dõi child Channels. Khi Channel đóng, Netty loại nó khỏi group; khi rollback, gọi **children.close()** cho những Channel còn ở trong group.
5. **Cờ stopping ngăn race khi shutdown.** Nếu có Channel vừa được accept đúng lúc bắt đầu cleanup, **initChannel** kiểm tra cờ trước/sau khi thêm vào group; những Channel đến muộn được đóng, tránh bỏ sót trong snapshot đóng nhóm.
6. **Không tắt executor của handler trước khi đóng child Channel.** Các callback vòng đời của handler vẫn có executor để chạy trong giai đoạn đóng.
7. **Cleanup dùng timeout và best effort.** Nếu một bước không hoàn tất, mã ghi lỗi rồi thử các bước còn lại; tránh bỏ qua toàn bộ cleanup vì một lỗi bất thường.
8. **Không chặn EventLoop.** Chờ bind, close và shutdown chỉ diễn ra trên main. **EchoHandler** dùng write Future listener.

**Giới hạn:** Đây là server echo minh họa, chưa hỗ trợ readiness nhiều điều kiện, TLS, authentication, graceful draining ở tầng giao thức, công cụ quan sát shutdown hoặc chính sách ứng dụng cho yêu cầu đang thực thi. Cần kiểm tra tài nguyên nào là shared trước khi mang mẫu này vào hệ thống lớn: **chỉ shutdown group mà chính thành phần server đã tạo**.

## 6. Điểm quan trọng: Future của bind có thể hoàn tất sau khi gọi API

Trong Netty, **bootstrap.bind(...)** thường trả về **ChannelFuture** đại diện cho một thao tác bất đồng bộ. Code sau không đủ để xác nhận server đã khởi động thành công:

~~~java
// SAI nếu kết luận "READY" ngay sau lời gọi bind.
ChannelFuture bindFuture = bootstrap.bind(8080);
System.out.println("Server READY"); // bindFuture có thể chưa hoàn tất.
~~~

Lúc này Future có thể đang pending hoặc đã thất bại. Không nên tự cho rằng cổng đã được bind chỉ vì **bind(...)** trả về một object Future. Phải dựa trên kết quả Future:

~~~java
// Hợp lý trong thread main của chương trình khởi tạo:
ChannelFuture bindFuture = bootstrap.bind(8080);
Channel listeningChannel = bindFuture.channel();
try {
    bindFuture.sync();  // Nếu bind thất bại, ném ra nguyên nhân thích hợp.
    System.out.println("Bind thành công");
} finally {
    listeningChannel.close().syncUninterruptibly();
}
~~~

Đây là ví dụ cục bộ về vòng đời Channel; EventLoopGroup và tài nguyên khác vẫn phải được dọn trong **finally** ở phạm vi bên ngoài như mục 5. Nếu **bind() tự ném exception trước khi trả Future**, biến Channel có thể chưa được gán; outer finally vẫn dọn group.

### Nếu không muốn chặn thread điều phối?

Bạn có thể dùng **bindFuture.addListener** thay vì **sync**. Tuy nhiên, listener của Future gắn với Channel có thể chạy trên EventLoop. Vì vậy **không thực hiện cleanup có chờ đồng bộ trực tiếp trong listener**.

~~~java
// Phác thảo tích hợp vào lifecycle manager; các đối tượng được tạo trước.
ChannelFuture bindFuture = bootstrap.bind(address);
Channel candidate = bindFuture.channel();

bindFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        candidate.close();  // Không chờ trong listener.
        // Báo lỗi và lên lịch rollback trên executor quản lý vòng đời.
        lifecycleCoordinator.execute(() -> rollbackOnce(result.cause()));
    } else if (stopping.get()) {
        // Lệnh stop có thể xuất hiện trước khi bind trả kết quả.
        candidate.close();
        lifecycleCoordinator.execute(() -> rollbackOnce(null));
    } else {
        lifecycleCoordinator.execute(() -> validateThenPublishReady(candidate));
    }
});
~~~

Các tên **address**, **lifecycleCoordinator**, **stopping**, **rollbackOnce** và **validateThenPublishReady** đại diện cho thành phần do ứng dụng triển khai; đoạn phác thảo tập trung vào cách dispatch sự kiện, **không phải lớp có thể chạy độc lập**. Trong một lifecycle manager hoàn chỉnh, bước kiểm tra readiness cuối cùng và các lệnh start/stop phải được tuần tự hóa trên coordinator để tránh trường hợp **STOPPING** đã xảy ra nhưng một callback đến muộn lại xuất bản trạng thái READY.

Điều kiện vận hành của coordinator: nó cần còn sống đủ lâu để thực hiện rollback; nếu chính coordinator đã shutdown và từ chối task, phải có đường xử lý fallback và báo lỗi rõ. Không để mất tài nguyên vì một tác vụ rollback không được enqueue.

### Phân biệt lỗi cục bộ với kết quả từ máy bên kia

Với **Bootstrap.connect(...)**, một connect Future thất bại có nghĩa kết nối lần này không thiết lập được. Với **writeAndFlush(...)**, write Future thất bại có thể xảy ra sau khi một phần dữ liệu đã được hệ điều hành hoặc peer nhận. Nếu request nghiệp vụ đã được gửi, trạng thái thực thi phía server có thể **chưa xác định**. Cleanup Channel không tự biến timeout thành bằng chứng thất bại nghiệp vụ; cần correlation ID, idempotency và đối soát theo giao thức.

## 7. Một bước thành công, bước sau thất bại: rollback nhiều cổng

Một hệ thống có thể khởi động cả cổng API, cổng quản trị và UDP endpoint. Nếu quy tắc là **mọi endpoint phải sẵn sàng thì mới công bố READY**, việc bind thành công cổng đầu tiên chỉ là thành công tạm thời.

~~~java
// Đoạn minh họa nằm trong try/finally bao trùm cả EventLoopGroup.
List<Channel> listeners = new ArrayList<>();
try {
    ChannelFuture api = bootstrap.bind(9000);
    listeners.add(api.channel());
    api.sync();

    ChannelFuture admin = bootstrap.bind(9001);
    listeners.add(admin.channel());
    admin.sync();

    // Chỉ công bố READY khi các endpoint bắt buộc đã thành công.
    System.out.println("READY: API + ADMIN");
} finally {
    // Rollback cả endpoint đã bind trước đó nếu endpoint sau lỗi.
    for (Channel channel : listeners) {
        channel.close().syncUninterruptibly();
    }
}
~~~

Đây là đoạn mô tả **vòng đời nhiều Channel**, yêu cầu **bootstrap**, **List**, **ArrayList** và các group đã được tạo trong phạm vi bên ngoài. Trong sản phẩm, tách việc **khởi tạo** khỏi giai đoạn **phục vụ** để tránh đóng endpoint ngay sau khi đánh dấu READY; khi chạy bình thường, vòng đời phục vụ sẽ kéo dài tới lúc có yêu cầu stop. Dù đoạn mã minh họa đơn giản dùng try/finally, nguyên tắc thực tế là:

- Giữ tham chiếu **ngay sau mỗi bind() trả về**, trước khi chờ kết quả.
- Nếu bind thứ hai thất bại, đóng Channel thứ nhất và thứ hai (nếu Channel thứ hai đã được tạo).
- Nếu nhiều Future bind chạy song song, chờ/quan sát tất cả Future liên quan, dừng chấp nhận endpoint đã thành công nhưng không còn cần thiết, và xử lý kết quả đến muộn.
- Không đánh dấu READY cho cả dịch vụ khi mới có một subset endpoint hợp lệ, trừ khi thiết kế cho phép **degraded mode** được định nghĩa rõ.

Với UDP, bạn dùng **Bootstrap + NioDatagramChannel/EpollDatagramChannel/KQueueDatagramChannel** phù hợp, nhưng logic rollback vẫn tương tự: lưu Channel, quan sát bind Future, đóng endpoint và shutdown những EventLoopGroup đã cấp phát. DatagramChannel không có tập child TCP Channels riêng như server TCP.

## 8. Nếu khởi tạo pipeline của một kết nối con bị lỗi?

Server có thể đã READY và tiếp tục nhận các kết nối hợp lệ, nhưng **ChannelInitializer.initChannel** của một kết nối cụ thể gặp ngoại lệ: thiếu thành phần codec, tùy chọn handler không hợp lệ hoặc thất bại khi tạo trạng thái phiên.

Không nên shutdown toàn bộ server cho mọi lỗi này. Thường cần:

1. Ghi nhận sự cố của **Channel con** và đóng Channel bị ảnh hưởng.
2. Giải phóng các object do khởi tạo phiên đã cấp phát trước điểm lỗi.
3. Hủy timer, tác vụ pending và listener còn gắn với phiên đó.
4. Bảo đảm các ByteBuf đã tạo mà **chưa bàn giao quyền sở hữu cho Netty** được release.
5. Nếu tỷ lệ lỗi tăng, chuyển hệ thống sang chế độ unhealthy hoặc dừng server theo **chính sách vận hành**, thay vì để một handler tự shutdown EventLoopGroup chia sẻ.

Netty có cơ chế xử lý ngoại lệ trong **ChannelInitializer** và thường đóng Channel khi khởi tạo pipeline thất bại. Dù vậy, Netty **không biết** về mọi tài nguyên ngoài Netty do code của bạn đã tạo, ví dụ một file handle, timer riêng, repository session hoặc kết nối phụ trợ. Chúng phải được quản lý ở phạm vi session.

### Ví dụ handler sở hữu một timeout

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class SessionTimeoutHandler extends ChannelInboundHandlerAdapter {
    private ScheduledFuture<?> timeout;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        timeout = ctx.executor().schedule(
            ctx::close, 10, TimeUnit.SECONDS);
        ctx.fireChannelActive();
    }

    private void cancelTimeout() {
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTimeout();  // Cả trường hợp handler bị remove riêng.
    }
}
~~~

Timer được tạo trên executor của context, nên callback xử lý timeout cũng ở executor tương ứng; không phải luồng mới tạo riêng cho mỗi kết nối. Đây là timer ví dụ đóng kết nối sau 10 giây từ khi active; để triển khai **idle timeout thực sự**, cần reset lịch khi có dữ liệu hoặc dùng **IdleStateHandler**. **cancelTimeout()** được gọi ở nhiều callback nhưng thực chất chỉ hủy một timer còn tồn tại, thể hiện nguyên tắc cleanup idempotent.

Nếu một handler giữ ByteBuf đã **retain()**, nó phải **release()** trong mọi đường hoàn tất/timeout/đóng Channel theo đúng số tham chiếu đang sở hữu. Không release Buffer mà handler đã chuyển giao cho downstream hoặc outbound.

## 9. TLS, executor dùng chung và cleanup theo quyền sở hữu

### TLS handshake thất bại

**SslHandler** thường nằm gần đầu pipeline, được thêm vào mỗi Channel từ cấu hình **SslContext**. Socket **channelActive** không bảo đảm TLS đã handshake xong; handshake có Future riêng. Nếu handshake của một client thất bại, chính sách thường là đóng **Channel của client đó** và hủy trạng thái phiên. Không tự động rollback cả listener TCP nếu các kết nối khác vẫn phục vụ được.

Nếu bước **xây dựng SslContext chung** thất bại trong startup do file chứng chỉ không tồn tại hoặc cấu hình TLS sai, server có thể chưa nên bind/READY. Khi đó phải rollback các EventLoopGroup/executor đã tạo trước đó.

**Lưu ý về SslContext:** Một số implementation/provider native của Netty có vòng đời **reference-counted**. Khi ứng dụng tự sở hữu context kiểu này, phải giải phóng theo hợp đồng API, **sau khi các Channel/SslHandler còn dùng nó đã kết thúc**. Tránh gọi release tùy tiện vào context được quản lý bởi thư viện khác hoặc đang được chia sẻ với server khác.

### Executor và pool tài nguyên dùng chung

Hai server cùng chạy trong một tiến trình có thể chia sẻ worker EventLoopGroup hoặc executor nghiệp vụ. Nếu Server B startup thất bại, chỉ thu hồi Channel và tài nguyên **do B sở hữu**. Việc shutdown executor chung sẽ khiến Server A ngừng hoạt động.

Một bảng quản lý ownership đơn giản giúp tránh lỗi:

| Thành phần | Owner | Khi Server B startup lỗi |
| --- | --- | --- |
| Server B listening Channel | Server B | Close |
| Child Channels của Server B | Server B/session | Close hoặc drain theo chính sách |
| Worker EventLoopGroup do B tạo | Server B | Shutdown |
| EventLoopGroup được ứng dụng cha chia sẻ | Application lifecycle manager | B **không** shutdown |
| Business executor riêng B | Server B | Shutdown |
| SslContext dùng chung A+B | TLS lifecycle manager | B chỉ bỏ quyền sử dụng; manager quyết định thời điểm giải phóng |

**Một tài nguyên được đóng đúng một lần theo owner** là mục tiêu về mặt thiết kế. Hàm cleanup có thể được gọi lại, nhưng phải an toàn khi chạy nhiều lần, không release hai lần ByteBuf và không thông báo READY sau khi trạng thái STOPPING đã xuất hiện.

## 10. Kiểm thử partial startup bằng fault injection

Viết test cho đường **thành công** là chưa đủ. Với cleanup, giá trị lớn nhất thường đến từ việc cố tình tạo lỗi sau mỗi mốc cấp phát và kiểm tra tài nguyên còn sống:

| Tình huống tiêm lỗi | Cách mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Cấu hình không hợp lệ | Port sai, thiếu tham số bắt buộc | Chưa tạo group; báo lỗi sớm |
| Lỗi sau khi tạo boss | Ném exception thử nghiệm trước khi tạo worker | Boss được shutdown; không còn thread giữ tiến trình |
| Lỗi sau khi tạo cả hai group | Ném exception khi tạo business executor hoặc TLS setup | Tất cả group do ứng dụng sở hữu được dọn |
| Cổng TCP bị chiếm | Giữ cổng 8080 bằng tiến trình/socket khác trước khi bind | Bind Future thất bại; listening Channel và group được đóng |
| Cổng quản trị thứ hai bị chiếm | Bind cổng đầu thành công rồi cố tình gây lỗi cổng thứ hai | Đóng cả endpoint đã bind thành công |
| Lỗi initChannel | Handler constructor/handlerAdded ném exception có kiểm soát | Child Channel đóng; timer/buffer phiên được dọn |
| Stop đúng lúc bind pending | Điều phối stop khi Future bind chưa hoàn tất | Channel thành công muộn vẫn bị đóng; không xuất bản READY |
| Child vừa accept khi shutdown | Tạo client liên tục trong lúc stop | Không để lọt Channel mới ngoài danh sách cleanup |
| Handler đang giữ ByteBuf | Tạo payload và hủy phiên trước khi gửi | Reference count được release đúng, không leak hoặc double release |
| Executor không terminate đúng hạn | Mô phỏng task blocking lâu hơn timeout shutdown | Log kết quả shutdown chưa hoàn tất; hệ thống không báo dọn sạch giả |
| TLS handshake thất bại | Client dùng handshake sai hoặc cert không hợp lệ | Đóng phiên bị lỗi, listener khác vẫn hoạt động theo policy |

**Kiểm thử cấp độ nào?**

- **Unit test**: tách lifecycle manager và fake factory để bơm lỗi theo từng giai đoạn; assert đã gọi cleanup đúng tài nguyên, đúng số lần và đúng thứ tự.
- **EmbeddedChannel**: phù hợp kiểm tra **ChannelHandler/ChannelInitializer**, timer cleanup, inbound/outbound, ByteBuf ownership; không thay thế được bind cổng thật.
- **Integration test**: dùng socket TCP/UDP thật để kiểm tra bind failure, đóng listening Channel, các child Channel, TLS handshake và khả năng group termination.
- **Load/shutdown test**: nhiều client đang kết nối, request đang xử lý hoặc outbound buffer còn dữ liệu; kiểm tra số thread, số Channel và memory sau shutdown.

Khi kiểm thử, đừng chỉ dựa vào việc phương thức **shutdownGracefully()** đã được gọi. **Future termination** phải hoàn tất theo kỳ vọng; nếu hết timeout hoặc Future thất bại, kết quả kiểm thử cần phát hiện.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Tại sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Tạo group trước try/finally | Exception giữa các constructor bỏ qua cleanup | Đưa từng bước acquire vào phạm vi có finally, dùng biến null theo dõi |
| Chỉ shutdown khi bind đã thành công | Lỗi bind vẫn để lại EventLoopGroup | Cleanup dù Future thành công hay thất bại |
| Đánh dấu READY ngay sau bind() | Future có thể còn pending hoặc các bước khác chưa sẵn sàng | Chỉ READY sau khi mọi điều kiện bắt buộc hoàn tất |
| Tắt worker group trước khi đóng Channel | Handler và close callback có thể không còn executor để hoàn tất | Ngừng accept, đóng Channel, sau đó shutdown groups |
| Cleanup gọi sync() trong Future listener | Listener có thể chạy trên EventLoop và gây block/deadlock | Dùng nonblocking Future chain hoặc lifecycle coordinator bên ngoài |
| Một ngoại lệ trong cleanup ngăn dọn các resource khác | Rò rỉ thêm tài nguyên không liên quan | Thử từng cleanup độc lập, gom/log lỗi |
| Shutdown EventLoopGroup được chia sẻ | Dịch vụ khác bị ảnh hưởng | Phân định rõ owned và borrowed |
| Quên đóng cổng đã bind trước khi cổng khác lỗi | Tiến trình vẫn nghe một phần cổng | Theo dõi danh sách Channel đã tạo |
| Không xét bind/stop race | Callback đến muộn có thể đưa server trở lại READY | Cờ STOPPING + state machine, kiểm tra ở coordinator |
| Quên hủy timer hoặc release ByteBuf | Rò rỉ tác vụ/bộ nhớ ngoài GC heap | Dọn theo vòng đời session và ownership |
| Chờ shutdown vô thời hạn | Tiến trình dừng không dự đoán được | Timeout, quan sát trạng thái chưa terminate và xử lý escalation |

## 12. Câu hỏi tự đánh giá và bài thực hành

1. Server tạo **bossGroup** thành công rồi tạo **workerGroup** bị exception. Vì sao **finally** phải nằm bao quanh cả quá trình tạo resource?
2. Nếu **bootstrap.bind(...)** trả Future nhưng **bindFuture.sync()** thất bại, biến **serverChannel** nên được gán vào thời điểm nào để cleanup có thể xử lý nó?
3. Vì sao phải đóng listening Channel trước khi shutdown EventLoopGroup? Các child Channels đang tồn tại cần được xử lý thế nào?
4. Server B dùng worker group chia sẻ từ ứng dụng cha. Server B bind lỗi. Tài nguyên nào B được tự shutdown, tài nguyên nào phải để ứng dụng cha quản lý?
5. Hai endpoint 9000 và 9001 đều bắt buộc. Endpoint 9000 thành công, 9001 thất bại. Điều kiện READY và rollback nên hoạt động thế nào?
6. Một callback **bindFuture.addListener** nhận lỗi. Vì sao không nên gọi **group.shutdownGracefully().syncUninterruptibly()** ngay trong listener đó?
7. Cách phòng ngừa race khi Channel con được accept ngay lúc server bắt đầu shutdown là gì?
8. Handler tạo timer rồi bị remove trước khi kết nối đóng. Callback nào cần hủy timer để không giữ state không cần thiết?
9. Khi **SslHandler.handshakeFuture()** của một client thất bại, vì sao thường chỉ đóng phiên đó mà chưa nhất thiết shutdown toàn server?
10. Thiết kế một test cố tình ném exception sau mỗi bước cấp phát và kiểm tra các Future shutdown để xác nhận không rò rỉ thread, Channel hoặc ByteBuf.

**Ghi nhớ:** Khởi tạo một phần vẫn tạo ra trách nhiệm dọn dẹp đầy đủ. Hãy xác định **owner của từng tài nguyên**, ghi nhận tài nguyên ngay khi acquire thành công, đánh giá kết quả bất đồng bộ qua **Future**, rollback những gì đã tạo theo thứ tự phụ thuộc và để cleanup **idempotent, có timeout, không chặn EventLoop**. Dịch vụ chỉ nên báo READY khi toàn bộ điều kiện bắt buộc đã hoàn tất; nếu startup thất bại, không để sót socket lắng nghe, child Channel, EventLoopGroup, timer hay ByteBuf.
