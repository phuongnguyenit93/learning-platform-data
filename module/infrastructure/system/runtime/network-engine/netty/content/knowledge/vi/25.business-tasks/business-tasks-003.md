# EventExecutorGroup gắn với handler

## 1. Bài toán: tác vụ nghiệp vụ làm nghẽn EventLoop

Trong Netty, một `Channel` được đăng ký với một `EventLoop`. EventLoop đảm nhiệm các công việc mạng như nhận sự kiện đọc/ghi, kích hoạt các handler trong `ChannelPipeline` và xử lý các tác vụ được gửi về chính nó. Nhiều channel có thể dùng chung một EventLoop, vì vậy một handler chạy lâu sẽ khiến các channel khác trên cùng luồng phải chờ.

Ví dụ, một TCP server nhận yêu cầu tra cứu đơn hàng. Việc phân khung và giải mã thông điệp thường nhanh, nhưng gọi JDBC đồng bộ hoặc một SDK bên ngoài có thể mất hàng chục đến hàng trăm mili giây. Nếu gọi trực tiếp trong `channelRead()` trên EventLoop, thời gian chờ đó đồng thời trì hoãn đọc/ghi và các sự kiện mạng khác.

Netty cho phép **gắn một `EventExecutorGroup` với một handler trong pipeline**:

````java
pipeline.addLast(businessGroup, "businessHandler", new BusinessHandler());
````

Khi đó, Netty chuyển việc gọi các callback của **handler này** sang một executor thuộc `businessGroup`. Các handler khác vẫn chạy trên executor đã được gán cho chúng; việc gắn group không đổi EventLoop sở hữu socket.

Sau bài học, bạn cần giải thích được cơ chế chuyển luồng, viết pipeline có offload, chọn phạm vi chia sẻ group, nhận biết rủi ro hàng đợi và quản lý vòng đời executor.

## 2. Phân biệt EventLoopGroup và EventExecutorGroup

| Thành phần | Vai trò trong ví dụ | Chạy công việc gì? |
| --- | --- | --- |
| `NioEventLoopGroup` của worker | Quản lý channel TCP | Nhận sự kiện mạng, đọc/ghi socket và chạy handler chưa gắn executor riêng |
| `EventExecutorGroup` | Giao diện của nhóm executor có thể cấp cho handler | Cung cấp executor để thực thi callback của handler được gắn group |
| `DefaultEventExecutorGroup` | Một triển khai phù hợp để offload xử lý thông thường | Gồm nhiều executor đơn luồng; mỗi context dùng executor được chọn cho nó |
| `ChannelHandlerContext` (`ctx`) | Vị trí của một handler cụ thể trong pipeline | Cho biết executor qua `ctx.executor()` và cho phép truyền sự kiện/ghi dữ liệu |

`DefaultEventExecutorGroup` có các luồng riêng, không phải luồng I/O. Một nhóm có thể được **chia sẻ giữa nhiều channel**; không cần tạo một nhóm cho mỗi kết nối. Gắn group vào một handler không tự động chuyển toàn bộ pipeline sang nhóm đó.

````mermaid
flowchart LR
    A["TCP socket"] --> B["NioEventLoop<br/>đọc dữ liệu"]
    B --> C["Frame decoder<br/>và String decoder"]
    C -->|"gửi sự kiện vào hàng đợi"| D["DefaultEventExecutorGroup<br/>BusinessHandler"]
    D -->|"ctx.writeAndFlush(...)"| E["Outbound encoder"]
    E --> F["NioEventLoop<br/>ghi ra socket"]
````

Mũi tên chuyển sang `BusinessHandler` biểu diễn một lần chuyển executor. Lệnh `ctx.writeAndFlush(...)` an toàn khi gọi từ luồng nghiệp vụ; Netty sẽ điều phối thao tác qua các outbound handler và luồng phụ trách I/O theo pipeline.

## 3. Gắn group đúng vị trí trong pipeline

Cách dùng phổ biến với Netty 4.1:

````java
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

// Trong ChannelInitializer.initChannel(...)
ChannelPipeline p = ch.pipeline();
p.addLast("frameDecoder", frameDecoder);
p.addLast("messageDecoder", messageDecoder);
p.addLast(businessGroup, "businessHandler", new BusinessHandler());
````

Chữ ký quan trọng là `addLast(EventExecutorGroup group, String name, ChannelHandler handler)`. Netty chọn một `EventExecutor` từ group cho `ChannelHandlerContext` khi thêm handler. Các callback vào context này được thực thi trên executor tương ứng, nên với `DefaultEventExecutorGroup`, chúng được tuần tự hóa trên một luồng executor.

Có ba giới hạn cần hiểu đúng:

1. **Phạm vi offload là handler được gắn group.** Decoder đứng trước vẫn chạy trên EventLoop nếu không được gắn group. Công việc nặng đặt trong decoder vẫn có thể chặn I/O.
2. **Các channel chia sẻ tài nguyên của group.** Một executor đơn luồng có thể nhận nhiều context từ nhiều channel. Một tác vụ chặn lâu vẫn làm chậm những context dùng chung executor đó, dù EventLoop đã được giải phóng.
3. **Thứ tự của handler không đồng nghĩa thứ tự hoàn tất của mọi tác vụ bất đồng bộ.** Các callback của cùng một context được xếp và thực thi lần lượt theo cơ chế executor thông thường. Nếu bên trong handler khởi chạy nhiều lời gọi async song song, các kết quả có thể hoàn thành theo thứ tự khác.

Không nên giả định mỗi channel được cấp một luồng nghiệp vụ riêng, hoặc tất cả handler gắn cùng group sẽ luôn chạy trên cùng một luồng.

## 4. Ví dụ đầy đủ: TCP tra cứu đơn hàng

Ví dụ dưới đây sử dụng một giao thức đơn giản: mỗi thông điệp gồm **4 byte độ dài big-endian** và phần nội dung UTF-8. Yêu cầu có dạng `GET A100`, phản hồi có dạng `OK A100 CREATED`. Dùng length-field decoder để bảo đảm một lần đọc TCP chứa thiếu, đủ hoặc nhiều thông điệp đều được xử lý đúng.

Ở đây `lookupBlocking()` cố ý chờ 40 ms để **mô phỏng** lời gọi cơ sở dữ liệu đồng bộ. Trong hệ thống thực tế, hãy thay bằng repository/SDK thật có timeout và giới hạn đồng thời, hoặc dùng API bất đồng bộ khi có thể.

````java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class BusinessTaskServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();
        EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        // Inbound: cắt khung dài tối đa 64 KiB rồi giải mã UTF-8.
                        p.addLast("frameDecoder",
                            new LengthFieldBasedFrameDecoder(
                                64 * 1024, 0, 4, 0, 4));
                        p.addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8));

                        // Outbound chạy từ handler về phía đầu pipeline:
                        // StringEncoder trước, LengthFieldPrepender sau.
                        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
                        p.addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8));

                        // Chỉ OrderHandler được chạy trên businessGroup.
                        p.addLast(businessGroup, "orderHandler", new OrderHandler());
                    }
                });

            Channel server = bootstrap.bind(8080).sync().channel();
            System.out.println("Listening on TCP port 8080");
            server.closeFuture().sync();
        } finally {
            // Ví dụ đóng tài nguyên; production cần ngừng nhận request
            // và chờ tác vụ đang xử lý hoàn tất theo chính sách shutdown.
            businessGroup.shutdownGracefully().syncUninterruptibly();
            workerGroup.shutdownGracefully().syncUninterruptibly();
            bossGroup.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class OrderHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String raw)
                throws Exception {
            // Đang chạy trên executor của handler, không phải I/O EventLoop.
            assert ctx.executor().inEventLoop();
            assert !ctx.channel().eventLoop().inEventLoop();

            if (!raw.startsWith("GET ")) {
                ctx.writeAndFlush("ERR expected GET <id>");
                return;
            }
            String id = raw.substring(4).trim();
            if (!id.matches("[A-Za-z0-9_-]{1,32}")) {
                ctx.writeAndFlush("ERR invalid id");
                return;
            }

            String status = lookupBlocking(id);
            ctx.writeAndFlush("OK " + id + " " + status);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    private static String lookupBlocking(String id)
            throws InterruptedException {
        TimeUnit.MILLISECONDS.sleep(40); // Chỉ mô phỏng I/O chặn trong bài học.
        return "CREATED";
    }
}
````

Ví dụ dùng các lớp trong Netty 4.1 và Java. Muốn kiểm tra bằng client, cần gửi khung nhị phân có 4 byte độ dài; gửi chữ trực tiếp bằng `telnet` sẽ không đúng giao thức. Chẳng hạn chuỗi UTF-8 `GET A100` dài 8 byte và có prefix `00 00 00 08` (hex). Phản hồi `OK A100 CREATED` cũng được thêm prefix độ dài 4 byte.

**Vì sao thứ tự outbound encoder như trên?** Lệnh `ctx.writeAndFlush("OK ...")` tại `OrderHandler` duyệt ngược các outbound handler nằm *trước* nó trong pipeline: `StringEncoder` đổi `String` thành `ByteBuf`, rồi `LengthFieldPrepender` thêm prefix độ dài. Nếu đặt hoặc gọi ghi sai vị trí, phần mã hóa có thể bị bỏ qua.

**Vì sao không có `retain()` trong ví dụ?** `StringDecoder` đã tạo đối tượng `String` độc lập. `SimpleChannelInboundHandler<String>` xử lý kiểu dữ liệu này mà không cần quản lý reference count như `ByteBuf`.

## 5. Đường đi của một sự kiện và bảo đảm thứ tự

Với một request hợp lệ, chuỗi xử lý là:

1. `NioEventLoop` nhận byte từ socket rồi gọi `LengthFieldBasedFrameDecoder`.
2. `StringDecoder` tạo chuỗi Java và gọi chuyển tiếp bằng cơ chế inbound pipeline.
3. Khi sự kiện đến context của `OrderHandler`, Netty xếp công việc sang executor đã gán từ `businessGroup`.
4. Executor nghiệp vụ gọi `channelRead0()`, đợi hoạt động tra cứu, rồi gọi `ctx.writeAndFlush()`.
5. Dữ liệu phản hồi được encoder xử lý và chuyển đến transport để ghi socket.

Trong handler có thể quan sát:

````java
boolean onHandlerExecutor = ctx.executor().inEventLoop(); // true
boolean onIoEventLoop = ctx.channel().eventLoop().inEventLoop(); // false
````

Tên phương thức `inEventLoop()` có thể gây nhầm: đối với `ctx.executor()`, nó kiểm tra có đang chạy trên **luồng của executor gắn với context** hay không, dù executor ấy không quản lý socket.

Với `DefaultEventExecutorGroup`, một context thực thi callback tuần tự trên executor được chọn; hai request liên tiếp vào cùng handler không chạy đồng thời ngay trong `channelRead0()`. Tuy vậy, một request chặn 500 ms có thể khiến request sau phải xếp hàng. Với nhiều channel, độ trễ còn phụ thuộc cách các context được chia lên số executor của group.

Nếu handler khởi tạo `CompletableFuture` rồi thoát ngay, các future có thể hoàn thành ngoài thứ tự. Khi giao thức yêu cầu phản hồi tuần tự, cần quản lý thứ tự theo request ID/sequence hoặc chuỗi xử lý, chứ không chỉ dựa vào cơ chế xếp hàng callback của Netty.

## 6. Kết hợp tác vụ nghiệp vụ bất đồng bộ

Nếu repository cung cấp API async thực sự, không cần tạo blocking call trên `DefaultEventExecutorGroup` chỉ để đợi kết quả. Có thể hoàn tất trên thread callback và đưa việc cập nhật trạng thái riêng của handler về `ctx.executor()`:

````java
// Bên trong một handler có orderService.fetchAsync(id).
orderService.fetchAsync(id).whenComplete((result, error) -> {
    // Callback có thể chạy trên một thread bất kỳ.
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.writeAndFlush("ERR lookup failed");
        } else {
            // Cũng là nơi an toàn để cập nhật state thuộc handler.
            ctx.writeAndFlush("OK " + id + " " + result.status());
        }
    });
});
````

Đoạn trên minh họa cách chuyển về đúng executor; `orderService` và `result.status()` là API giả định của ứng dụng, không phải API Netty. `writeAndFlush()` bản thân có thể gọi xuyên luồng, nhưng đưa callback trở lại `ctx.executor()` giúp giữ an toàn cho dữ liệu mutable của handler. Vẫn phải tính đến cancellation, timeout, channel đã đóng và lỗi từ chối task khi shutdown.

Một cách khác là sử dụng `ctx.channel().eventLoop().execute(...)` khi thật sự cần thao tác thuộc EventLoop của channel; đây là executor **khác** với `ctx.executor()` khi handler đã được offload. Không trộn hai loại luồng để sửa cùng một trạng thái mà không có quy tắc đồng bộ.

## 7. Reference counting và vòng đời thông điệp

Khi xử lý `ByteBuf` hoặc `ByteBufHolder`, quyền sở hữu bộ nhớ cần được theo dõi:

| Tình huống | Cách xử lý |
| --- | --- |
| Chuyển thông điệp tiếp trong pipeline bằng `ctx.fireChannelRead(msg)` | Chuyển quyền xử lý cho handler kế tiếp; đừng `release()` sớm |
| `SimpleChannelInboundHandler<ByteBuf>` dùng xong trong `channelRead0()` | Mặc định Netty tự release sau callback |
| Giữ `ByteBuf` cho một tác vụ async tiếp tục chạy **sau khi callback trả về** | `retain()` trước khi giao việc, và `release()` đúng một lần trong `finally` khi tác vụ xong |
| Đổi `ByteBuf` sang `String` hay DTO độc lập rồi truyền cho xử lý async | Có thể quản lý đối tượng Java thông thường; vẫn cần giới hạn kích thước dữ liệu |

**Gắn group qua `pipeline.addLast(group, ...)` không đồng nghĩa phải tự `retain()` cho mỗi sự kiện.** Netty điều phối thông điệp đến handler như một phần của pipeline. Yêu cầu `retain/release` phát sinh khi chính ứng dụng giữ thêm tham chiếu vượt quá vòng đời callback hoặc chia sẻ dữ liệu có reference count.

Đừng tạo `new Thread(...)` trong `channelRead()` để xử lý `ByteBuf` mà quên vòng đời bộ đệm: cách làm đó vừa khó kiểm soát số luồng, vừa dễ rò rỉ hoặc truy cập bộ nhớ đã giải phóng.

## 8. Backpressure: dời công việc không làm biến mất tải

`DefaultEventExecutorGroup(8)` chỉ có tối đa 8 executor xử lý callback tại cùng một thời điểm. Nếu request đến nhanh hơn tốc độ hoàn tất, tác vụ đang chờ sẽ tích lại. Với một kết nối liên tục gửi thông điệp, EventLoop vẫn có thể đọc và đưa thêm sự kiện vào hàng đợi group ngay cả khi `OrderHandler` chưa xử lý xong.

Các biện pháp vận hành thường phải phối hợp:

- **Giới hạn đầu vào:** khống chế độ dài frame, số request đang xử lý và số kết nối; đặt giới hạn cho công việc nghiệp vụ, có chính sách từ chối/quá tải rõ ràng.
- **Điều tiết đọc:** khi backlog vượt ngưỡng, có thể tạm ngưng đọc bằng `channel.config().setAutoRead(false)` và bật lại bằng `setAutoRead(true)` khi đã giảm tải. Phải thiết kế chắc chắn đường bật lại, xử lý đóng kết nối và tránh bị kẹt vĩnh viễn.
- **Giới hạn downstream:** cấu hình timeout cho DB/HTTP, connection pool và circuit breaker phù hợp; đừng để tất cả executor bị giữ bởi lời gọi treo.
- **Theo dõi độ nghẽn:** đo thời gian chờ trước khi vào handler, thời gian thực thi, số task chờ, số request đang xử lý, tỷ lệ từ chối, p95/p99 latency, số thread và bộ nhớ.
- **Kiểm soát outbound:** `Channel.isWritable()` và `WriteBufferWaterMark` giúp nhận biết áp lực ghi; chúng **không tự giới hạn** hàng đợi tác vụ của `businessGroup`.

Nếu mỗi thao tác đồng bộ chờ trung bình 40 ms, 8 executor chỉ có thể xử lý xấp xỉ 200 thao tác/giây trong điều kiện lý tưởng, trước khi tính overhead và biến động độ trễ. Đây là ước lượng năng lực, không phải cam kết throughput. Việc tăng số luồng vô hạn thường làm nghẽn database, tăng chuyển ngữ cảnh và làm tăng p99 latency.

## 9. Chọn chiến lược theo loại công việc

| Công việc | Cách bố trí phù hợp | Lý do |
| --- | --- | --- |
| Kiểm tra header nhỏ, decode nhẹ, chuyển tiếp frame | Handler trên EventLoop | Hạn chế chi phí đổi luồng |
| JDBC/SDK đồng bộ có độ trễ rõ rệt | Gắn `DefaultEventExecutorGroup` cho handler chuyên trách, kèm timeout và admission control | Tránh giữ luồng mạng trong khi đợi I/O |
| HTTP/DB client async hoàn toàn | Dùng callback/future, tránh `join()` hoặc `get()` trên EventLoop | Không cần một luồng chỉ để chờ |
| Tính toán CPU nặng | Executor chuyên dụng được giới hạn theo tài nguyên CPU | Cách ly tải xử lý với I/O |
| Công việc rất dài như xuất báo cáo hoặc batch | Đưa sang hàng đợi/job service có giám sát | Không giữ pipeline và kết nối trong nhiều phút |

Group nên được khởi tạo theo vòng đời server hoặc thành phần ứng dụng và dùng lại cho các kết nối. Tạo `new DefaultEventExecutorGroup(...)` trong `initChannel()` cho mỗi client sẽ khiến số luồng tăng theo số kết nối và khó shutdown. Tương tự, tránh chia sẻ cùng **instance handler có state** qua nhiều channel trừ khi handler được thiết kế an toàn (ví dụ handler không có state và dùng `@Sharable` đúng quy tắc).

Việc tắt server cần ngừng nhận yêu cầu mới, xử lý hoặc hủy có kiểm soát các tác vụ đang chạy, đóng channel và gọi `shutdownGracefully()` cho cả nhóm I/O và nhóm nghiệp vụ. Nếu đóng executor quá sớm, callback async và outbound response có thể bị từ chối hoặc bỏ dở.

## 10. Các lỗi thường gặp và cách tự kiểm tra

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| EventLoop vẫn bị chặn | Tác vụ nặng nằm trước handler offload, hoặc có `get()/join()` trong decoder | Lấy thread dump, đo thời gian từng handler, kiểm tra vị trí `addLast(group, ...)` |
| Độ trễ tăng mạnh khi traffic cao | Hàng đợi group tăng, một executor bị tác vụ chậm chiếm | Đo queue wait, p99, timeout downstream, giới hạn đồng thời |
| Response không đúng khung | Thứ tự encoder hoặc context ghi sai | Kiểm tra hướng duyệt outbound và wire format 4-byte length |
| `IllegalReferenceCountException` hoặc memory leak | Sử dụng `ByteBuf` sau khi release, thiếu `retain/release` khi giữ async | Kiểm tra ownership, bật công cụ phát hiện leak khi thử nghiệm |
| Nhiều thread bất thường | Tạo group cho mỗi channel hoặc tạo thread thủ công | Đếm group/threads và chuyển sang group chia sẻ có vòng đời rõ ràng |
| Response bị đảo thứ tự | Nhiều future độc lập hoàn thành khác nhau | Dùng sequence/request ID và chính sách sắp thứ tự khi giao thức yêu cầu |

Để xác minh một triển khai, hãy chạy server trên cổng thử nghiệm và kiểm tra:

1. Gửi hai frame hợp lệ trong cùng một kết nối; mỗi frame phải được giải mã và có phản hồi đúng độ dài.
2. Ghi lại tên thread ở decoder và business handler; decoder thuộc EventLoop, business handler thuộc `DefaultEventExecutor`; ở business handler, `ctx.executor().inEventLoop()` là `true`.
3. Cho một truy vấn giả lập chậm và mở thêm kết nối; quan sát EventLoop vẫn có thể đọc socket nhưng backlog nghiệp vụ có thể tăng khi group hết executor.
4. Thử frame vượt 64 KiB, đóng kết nối giữa chừng và tắt server khi đang xử lý; kiểm tra giới hạn payload, cleanup và hành vi shutdown.

`EmbeddedChannel` hữu ích để kiểm thử decoder, encoder và logic pipeline, nhưng khi có executor ngoài, việc gọi `runPendingTasks()` trên `EmbeddedChannel` **không thay thế** việc chờ và xác minh công việc của `DefaultEventExecutorGroup`. Các phép thử chuyển thread và xử lý đồng thời nên dùng đồng bộ hóa có timeout (chẳng hạn `CountDownLatch`) hoặc bài kiểm thử tích hợp với channel thực.

## 11. Câu hỏi tự đánh giá

1. Vì sao `businessGroup` được gắn ở `OrderHandler` mà vẫn có thể còn tác vụ chặn EventLoop ở `StringDecoder` hoặc handler trước nó?
2. Nếu có 10.000 kết nối, tạo 10.000 `DefaultEventExecutorGroup` có hợp lý không? Một group 8 executor chia sẻ sẽ có loại giới hạn nào?
3. `ctx.executor()` khác gì `ctx.channel().eventLoop()` trong handler đã offload?
4. Khi giữ `ByteBuf` để xử lý sau khi `channelRead0()` trả về, cần thực hiện những thao tác reference counting nào?
5. Nếu cơ sở dữ liệu chậm gấp 10 lần, tăng số executor có đủ giải quyết vấn đề? Bạn sẽ đo và giới hạn tải ở những điểm nào?

**Điểm cốt lõi:** `EventExecutorGroup` là công cụ gắn ranh giới thực thi vào **một handler** trong Netty pipeline. Sử dụng nó đúng cách giúp EventLoop tập trung vào I/O, nhưng vẫn phải quản lý độ trễ downstream, hàng đợi, thứ tự xử lý, quyền sở hữu bộ nhớ và vòng đời group để hệ thống duy trì ổn định dưới tải.
