# Quan sát EventLoop và thứ tự sự kiện của nhiều kết nối

Bài thực hành này thuộc chương **Thực hành Netty** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module giúp xây dựng client và server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop.

Khi một server Netty phục vụ nhiều client, mỗi kết nối có một `Channel`, nhưng không nhất thiết có một thread riêng. Netty gán mỗi channel vào một `EventLoop`; một event loop có thể quản lý nhiều channel và xử lý sự kiện của chúng trên cùng một thread. Muốn hiểu thứ tự xử lý, ta cần quan sát đồng thời **channel nào**, **event loop nào**, **thread nào** và **sự kiện nào** đang chạy.

Sau bài này, bạn có thể:

- Giải thích quan hệ giữa `EventLoopGroup`, `EventLoop` và `Channel`.
- Phân biệt thứ tự sự kiện trong cùng một channel với thứ tự giữa nhiều channel.
- Đọc các sự kiện vòng đời, inbound và outbound trong `ChannelPipeline`.
- Ghi log để xác định nhiều kết nối đang dùng chung hay dùng các event loop khác nhau.
- Nhận ra tác động khi một handler chặn thread event loop.

## 1. Quan hệ giữa Channel và EventLoop

`EventLoopGroup` quản lý một nhóm event loop. Mỗi `EventLoop` là một bộ thực thi sự kiện đơn luồng: nó xử lý các tác vụ và I/O được đăng ký với nó. Trong một lần đăng ký thông thường, một `Channel` gắn với đúng một `EventLoop` cho đến khi channel bị deregister. Nhiều channel có thể cùng gắn với một event loop.

```mermaid
flowchart TB
    G[EventLoopGroup] --> L1[EventLoop 1\nthread 1]
    G --> L2[EventLoop 2\nthread 2]
    G --> L3[EventLoop 3\nthread 3]
    L1 --> C1[Channel A]
    L1 --> C2[Channel B]
    L2 --> C3[Channel C]
    L2 --> C4[Channel D]
    L3 --> C5[Channel E]
```

Sơ đồ minh họa cách phân công, không phải cam kết mỗi event loop sẽ nhận cùng một số channel. Việc chọn event loop do `EventLoopGroup` thực hiện; chính sách chọn cụ thể có thể phụ thuộc loại group và phiên bản Netty. Hãy quan sát kết quả thực tế thay vì giả định channel thứ nhất luôn vào loop thứ nhất, channel thứ hai luôn vào loop thứ hai.

Với server TCP dùng `ServerBootstrap`, thường có hai nhóm:

- **Boss group** quản lý server channel, nhận kết nối mới từ socket lắng nghe.
- **Worker group** quản lý các socket channel được tạo cho từng client sau khi accept.

Ví dụ `new NioEventLoopGroup(1)` cho boss và `new NioEventLoopGroup(2)` cho worker tạo một event loop phục vụ accept và hai event loop có thể xử lý các kết nối client. Các channel client sẽ được phân công vào worker group. Một worker event loop có thể xử lý nhiều kết nối cùng lúc theo kiểu luân phiên giữa các sự kiện sẵn sàng và các tác vụ đã được đưa vào hàng đợi.

Điều cần nhớ là **channel sở hữu pipeline riêng, còn event loop là nơi thực thi các callback của channel đó**. Channel không có một thread chuyên dụng. Nếu hai channel được gán vào cùng một event loop, callback mặc định của cả hai sẽ chạy lần lượt trên cùng thread. Nếu chúng được gán vào hai event loop khác nhau, callback có thể chạy song song trên hai thread.

## 2. Thứ tự sự kiện trong một channel

Với một kết nối TCP được thiết lập thành công, các sự kiện vòng đời thường xuất hiện theo trình tự khái quát sau:

```mermaid
sequenceDiagram
    participant C as Channel
    participant P as ChannelPipeline
    participant H as Handler
    C->>P: channelRegistered
    P->>H: channelRegistered
    C->>P: channelActive
    P->>H: channelActive
    loop Mỗi đợt dữ liệu đọc được
        C->>P: channelRead(message)
        P->>H: channelRead(message)
        C->>P: channelReadComplete
        P->>H: channelReadComplete
    end
    C->>P: channelInactive
    P->>H: channelInactive
    C->>P: channelUnregistered
    P->>H: channelUnregistered
```

Ý nghĩa của các sự kiện chính:

| Sự kiện | Ý nghĩa khi quan sát |
|---|---|
| `channelRegistered` | Channel đã được đăng ký với một event loop. Tại đây có thể ghi lại `channel.eventLoop()`. |
| `channelActive` | Channel đã hoạt động; với socket client, kết nối đã hoàn tất. |
| `channelRead` | Pipeline nhận được một message. Một lần đọc có thể tạo ra nhiều lần gọi sự kiện này. |
| `channelReadComplete` | Một đợt đọc hiện tại đã hoàn tất. Sự kiện này không đồng nghĩa với một message ứng dụng. |
| `channelInactive` | Channel không còn hoạt động, thường do kết nối đã đóng. |
| `channelUnregistered` | Channel đã được gỡ khỏi event loop. |
| `exceptionCaught` | Một lỗi được truyền qua pipeline. Handler cần xử lý hoặc chuyển tiếp lỗi. |

Với một channel đang hoạt động, `channelRegistered` thường đến trước `channelActive`. Khi channel đóng, `channelInactive` thường đến trước `channelUnregistered`. Các lần `channelRead` có thể lặp lại nhiều lần trong suốt kết nối; không nên giả định mỗi message ứng dụng tương ứng đúng một lần đọc từ socket hoặc một lần `channelReadComplete`.

Netty thực thi các callback mặc định của cùng channel trên event loop đã đăng ký channel đó. Vì vậy các callback không chạy đồng thời trên hai thread khác nhau đối với cùng channel trong trường hợp pipeline thông thường. Điều này giúp handler quản lý trạng thái riêng của channel dễ hơn. Tuy nhiên, nếu bạn gắn handler với một `EventExecutorGroup` riêng bằng `pipeline.addLast(executorGroup, ...)`, handler đó có thể chạy trên executor được chỉ định; khi ấy cần xem xét lại thread safety và thứ tự xử lý của handler.

## 3. Thứ tự inbound và outbound trong pipeline

Pipeline có hai hướng lan truyền sự kiện:

- **Inbound** đi từ đầu pipeline về cuối pipeline. Các sự kiện như `channelRegistered`, `channelActive`, `channelRead` và `exceptionCaught` thường đi theo hướng này.
- **Outbound** đi từ cuối pipeline về đầu pipeline. Các thao tác như `bind`, `connect`, `write`, `flush` và `close` đi theo hướng ngược lại.

```mermaid
flowchart LR
    A[Head] -->|Inbound| B[Decoder]
    B --> C[Application Handler]
    C --> D[Tail]
    D -->|Outbound| C
    C --> B
    B --> A
```

Ví dụ, khi handler ứng dụng gọi `ctx.writeAndFlush("hello")`, thao tác outbound bắt đầu từ vị trí handler đó trong pipeline và đi ngược về phía head. `StringEncoder` có thể chuyển chuỗi thành `ByteBuf` trước khi dữ liệu đến transport. Ở chiều inbound, `ByteBuf` đi từ head qua frame decoder, string decoder rồi mới đến handler ứng dụng.

`write` và `flush` là hai bước khác nhau. `write` đưa message vào luồng ghi của pipeline; `flush` yêu cầu đẩy dữ liệu đã ghi xuống transport. `writeAndFlush` thực hiện cả hai thao tác. Việc một `ChannelFuture` ghi hoàn tất cho biết thao tác ghi cục bộ đã hoàn tất theo ngữ nghĩa của Netty, không chứng minh ứng dụng phía bên kia đã nhận hoặc xử lý message.

Thứ tự trong cùng một channel có thể được quan sát qua pipeline. Giữa hai channel khác nhau không có một thứ tự toàn cục do Netty bảo đảm. Hai kết nối có thể được xử lý xen kẽ trên cùng event loop hoặc chạy đồng thời trên hai event loop khác nhau. Vì thế, khi xem log của nhiều kết nối, không được suy ra rằng dòng log xuất hiện trước trên console đồng nghĩa message đó luôn được xử lý trước ở mọi channel.

## 4. EventLoop xử lý I/O và tác vụ như thế nào?

Với transport NIO, một `NioEventLoop` quản lý selector và hàng đợi tác vụ. Ở mức khái niệm, vòng lặp sẽ chờ sự kiện I/O, xử lý các channel có sự kiện sẵn sàng, rồi thực thi các tác vụ đang chờ hoặc đã được lên lịch. Chi tiết tối ưu hóa và tỷ lệ thời gian dành cho I/O so với task có thể thay đổi theo phiên bản và cấu hình Netty; ứng dụng không nên phụ thuộc vào một thứ tự nội bộ cố định.

Các tác vụ chạy trên event loop không chỉ là callback đọc/ghi socket. Chúng còn có thể bao gồm:

- Tác vụ do ứng dụng gửi vào bằng `eventLoop.execute(...)`.
- Tác vụ được lên lịch bằng `eventLoop.schedule(...)`.
- Công việc hoàn tất của promise/future và các callback liên quan.
- Các sự kiện pipeline phát sinh từ thao tác I/O.

Vì một event loop có thể phục vụ nhiều channel, một handler chặn thread sẽ làm chậm tất cả channel được gán vào loop đó. Ví dụ, gọi `Thread.sleep`, truy vấn cơ sở dữ liệu đồng bộ, đọc file lớn hoặc thực hiện phép tính kéo dài ngay trong `channelRead` có thể khiến các kết nối khác cùng event loop phải chờ. Nếu công việc có thể chặn hoặc tiêu tốn CPU đáng kể, hãy chuyển nó sang executor phù hợp; sau khi có kết quả, đưa thao tác cập nhật channel trở lại executor của channel khi cần.

Khi chuyển dữ liệu sang thread khác, cần chú ý vòng đời `ByteBuf`. Nếu handler hiện tại sẽ giải phóng message sau callback, không được giữ một tham chiếu `ByteBuf` rồi dùng ở thread khác mà không quản lý reference count. Có thể chuyển dữ liệu sang đối tượng bất biến như `String` hoặc DTO trước khi offload; nếu cần chuyển chính `ByteBuf`, phải `retain()` và `release()` đúng một lần theo quyền sở hữu đã xác định.

## 5. Dựng server để quan sát nhiều kết nối

Ví dụ dưới đây tạo một TCP echo server. Server có một boss event loop và hai worker event loop. Mỗi socket client được thêm một `EventTraceHandler` riêng để ghi lại số thứ tự sự kiện, thread, channel ID và event loop. Handler trace chỉ đọc metadata của message rồi chuyển tiếp message nguyên vẹn; nó không đọc hoặc giải phóng `ByteBuf`.

Đặt mã trong một project đã có dependency Netty 4.1 tương thích:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

public final class EventLoopObservationServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel serverChannel = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("trace", new EventTraceHandler())
                            .addLast("lineFrame", new LineBasedFrameDecoder(8192))
                            .addLast("stringDecoder", new StringDecoder(CharsetUtil.UTF_8))
                            .addLast("stringEncoder", new StringEncoder(CharsetUtil.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                })
                .bind(8080)
                .sync()
                .channel();

            System.out.println("Echo server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class EventTraceHandler extends ChannelDuplexHandler {
        private final AtomicLong sequence = new AtomicLong();

        private void log(ChannelHandlerContext ctx, String event) {
            Channel channel = ctx.channel();
            EventLoop loop = channel.eventLoop();
            String loopName = loop == null ? "not-registered" : loop.toString();
            boolean inEventLoop = loop != null && loop.inEventLoop();

            System.out.printf(
                "%s seq=%d thread=%s channel=%s remote=%s eventLoop=%s inEventLoop=%s event=%s%n",
                Instant.now(),
                sequence.incrementAndGet(),
                Thread.currentThread().getName(),
                channel.id().asShortText(),
                channel.remoteAddress(),
                loopName,
                inEventLoop,
                event
            );
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelRegistered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelActive");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object message) throws Exception {
            String type = message.getClass().getSimpleName();
            if (message instanceof ByteBuf) {
                type += "(bytes=" + ((ByteBuf) message).readableBytes() + ")";
            }
            log(ctx, "channelRead " + type);
            ctx.fireChannelRead(message);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelReadComplete");
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object message, ChannelPromise promise)
                throws Exception {
            log(ctx, "write " + message.getClass().getSimpleName());
            ctx.write(message, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "flush");
            ctx.flush();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelInactive");
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelUnregistered");
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) throws Exception {
            log(ctx, "exceptionCaught " + cause.getClass().getSimpleName()
                + ": " + cause.getMessage());
            ctx.fireExceptionCaught(cause);
        }
    }

    private static final class EchoHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String message) {
            System.out.printf(
                "APP thread=%s channel=%s message=%s%n",
                Thread.currentThread().getName(),
                ctx.channel().id().asShortText(),
                message
            );
            ctx.writeAndFlush("echo: " + message + "\n");
        }
    }
}
```

Một số điểm trong ví dụ:

- `EventTraceHandler` được tạo mới cho từng socket channel, vì vậy bộ đếm `sequence` là bộ đếm riêng của từng kết nối.
- `channel.eventLoop()` cho biết event loop được gán cho channel; `inEventLoop()` cho biết callback hiện tại có chạy trên event loop đó hay không.
- `EventTraceHandler` đặt trước decoder nên `channelRead` thường thấy `ByteBuf` thô. Khi ghi outbound, sự kiện đi ngược pipeline; `StringEncoder` chuyển chuỗi thành `ByteBuf` trước khi trace handler ghi log.
- `readableBytes()` chỉ đọc số byte còn đọc được, không thay đổi `readerIndex`. Handler chuyển tiếp đúng message bằng `ctx.fireChannelRead(message)` và không tự release message.
- `EchoHandler` nhận `String` sau decoder. `SimpleChannelInboundHandler` tự quản lý việc release message inbound có reference count; trong ví dụ này message đã là `String`.

## 6. Chạy và tạo nhiều kết nối

Khởi chạy `EventLoopObservationServer`. Sau đó mở ba terminal riêng và kết nối đến cùng server:

```bash
ncat 127.0.0.1 8080
```

Nếu máy có `nc` thay vì `ncat`, dùng:

```bash
nc 127.0.0.1 8080
```

Trong mỗi terminal, gửi vài dòng văn bản, chẳng hạn `client-A-1`, `client-B-1` và `client-C-1`. Mỗi dòng kết thúc bằng Enter để `LineBasedFrameDecoder` tạo một frame. Server trả về dòng `echo:` tương ứng. Trên Windows, `ncat` thường được cài cùng Nmap; trên Linux hoặc macOS có thể dùng `nc` nếu đã cài.

Quan sát log server và ghi lại bảng ánh xạ sau. Điền giá trị thực từ log của lần chạy, vì phân công channel phụ thuộc group và cấu hình đang dùng.

| Kết nối | Channel ID | Thread | EventLoop |
|---|---|---|---|
| Client A | Giá trị trong log | Giá trị trong log | Giá trị trong log |
| Client B | Giá trị trong log | Giá trị trong log | Giá trị trong log |
| Client C | Giá trị trong log | Giá trị trong log | Giá trị trong log |

Nếu hai channel có cùng thread/event loop, chúng dùng chung một event loop. Callback của chúng sẽ được xử lý lần lượt trên thread đó. Nếu channel có thread/event loop khác nhau, chúng có thể được xử lý đồng thời. Với hai worker event loop và ba client, bạn có thể thấy một loop nhận nhiều channel; không nên kỳ vọng mỗi client sẽ được chia đều hoặc được gán theo một thứ tự cố định.

Đóng từng terminal bằng Ctrl+C. Tìm các dòng `channelInactive` và `channelUnregistered` theo từng channel ID để quan sát quá trình đóng kết nối. Bộ đếm `seq` giúp đọc thứ tự sự kiện của riêng một channel ngay cả khi log của nhiều channel xen kẽ nhau.

## 7. Cách đọc log chính xác

Một dòng log có các trường sau:

| Trường | Cách sử dụng |
|---|---|
| Thời gian (`Instant`) | Cho biết thời điểm tường hồ của log; hữu ích để đối chiếu các kết nối. |
| `seq` | Số thứ tự tăng dần trong một `EventTraceHandler`, tức trong một channel ở ví dụ này. |
| `thread` | Thread đang thực thi callback. Nhiều channel cùng tên thread thường đang dùng chung event loop. |
| `channel` | ID ngắn giúp nhóm các dòng log thuộc cùng một kết nối. |
| `remote` | Địa chỉ socket phía client, hỗ trợ nhận diện kết nối. |
| `eventLoop` | Đối tượng event loop được gán cho channel. |
| `inEventLoop` | Kết quả kiểm tra callback hiện tại có ở trong event loop của channel hay không. |
| `event` | Tên sự kiện và thông tin bổ sung như kiểu message hoặc số byte. |

Ví dụ rút gọn dưới đây chỉ minh họa hình thức log; tên thread, ID channel và thứ tự xen kẽ thực tế sẽ khác:

```text
12:00:00.100 seq=1 thread=... channel=1a2b event=channelRegistered
12:00:00.101 seq=2 thread=... channel=1a2b event=channelActive
12:00:01.010 seq=3 thread=... channel=1a2b event=channelRead ByteBuf(bytes=12)
12:00:01.011 seq=4 thread=... channel=1a2b event=channelReadComplete
12:00:01.012 seq=5 thread=... channel=1a2b event=write ByteBuf
12:00:01.012 seq=6 thread=... channel=1a2b event=flush
```

Hãy áp dụng ba quy tắc khi phân tích:

1. **Nhóm theo channel ID trước.** Đọc `seq` của từng channel để xác định trình tự cục bộ.
2. **So sánh thread và event loop sau đó.** Việc nhiều channel có cùng thread cho biết chúng chia sẻ một event loop trong pipeline mặc định.
3. **Không tạo thứ tự toàn cục từ log.** Hai channel khác nhau có thể xen kẽ sự kiện; hai event loop khác nhau có thể chạy đồng thời. Timestamp chỉ hỗ trợ đối chiếu, không biến các callback của nhiều channel thành một chuỗi tuần tự do Netty bảo đảm.

Ngoài ra, `channelReadComplete` đánh dấu kết thúc một đợt đọc ở tầng transport. TCP là luồng byte, vì vậy một lần đọc có thể chứa một phần message, một message hoặc nhiều message. Frame decoder mới chịu trách nhiệm tách luồng byte thành frame theo giao thức ứng dụng.

## 8. Thử nghiệm để hiểu tác động của EventLoop

**Thử nghiệm A — Hai channel cùng event loop.** Tạo nhiều kết nối cho đến khi log cho thấy ít nhất hai channel có cùng thread/event loop. Gửi luân phiên các dòng từ hai client. Bạn sẽ thấy callback của chúng cùng xuất hiện trên thread đó, nhưng mỗi channel vẫn có chuỗi `seq` riêng.

**Thử nghiệm B — Hai channel ở hai event loop.** Tìm hai channel có thread khác nhau rồi gửi liên tục từ cả hai. Log có thể xen kẽ theo nhiều cách giữa các lần chạy. Điều này cho thấy mỗi event loop tiến triển độc lập và không có thứ tự toàn cục giữa hai kết nối.

**Thử nghiệm C — Quan sát handler chặn event loop.** Trong môi trường thử nghiệm cục bộ, tạm thêm `Thread.sleep(2000)` vào `channelRead0` rồi gửi một dòng từ client. Nếu một client khác đang dùng cùng worker event loop, phản hồi của client đó có thể bị trì hoãn trong khoảng handler đang ngủ. Channel nằm trên event loop khác thường vẫn tiến triển. Xóa đoạn sleep sau khi quan sát; tuyệt đối không dùng cách chặn này trong handler thực tế.

**Thử nghiệm D — Đối chiếu inbound và outbound.** Gửi một dòng văn bản và tìm các sự kiện `channelRead`, `channelReadComplete`, `write` và `flush`. Trace handler nằm trước decoder nên log inbound ở tầng byte; log outbound xuất hiện sau khi encoder đã chuyển chuỗi thành `ByteBuf`. Điều này giúp xác định vị trí handler trong pipeline ảnh hưởng đến kiểu message được quan sát như thế nào.

Khi cần xử lý công việc blocking, hãy dùng executor chuyên biệt. Mẫu luồng xử lý có thể là: chuyển dữ liệu cần thiết sang đối tượng an toàn để chia sẻ, gửi tác vụ blocking sang worker executor, rồi dùng `ctx.executor().execute(...)` để đưa thao tác ghi kết quả về executor của channel. `ctx.executor()` ở đây dùng để quay lại executor xử lý channel, không phải để offload công việc blocking. Nếu tác vụ nền giữ `ByteBuf`, hãy quản lý `retain()`/`release()` rõ ràng; cách đơn giản hơn thường là chuyển nội dung cần thiết sang `String` hoặc DTO trước khi gửi đi.

## 9. Lỗi quan sát thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhiều channel có cùng thread | Chúng được gán vào cùng một event loop; đây là hoạt động bình thường. | So sánh channel ID, thread và `channel.eventLoop()`. |
| Một channel có nhiều `channelRead` trước một `channelReadComplete` | Một đợt đọc có thể tạo nhiều message hoặc frame. | So sánh log ở tầng `ByteBuf` với log sau decoder. |
| Không thấy `channelActive` | Kết nối chưa thành công, channel đã đóng sớm hoặc trace handler được thêm sau thời điểm sự kiện. | Kiểm tra lỗi connect/bind và vị trí cài handler. |
| Các dòng log của hai client xen kẽ | Nhiều channel cùng loop hoặc chạy trên các loop khác nhau. | Nhóm theo channel ID; không suy ra thứ tự toàn cục. |
| Client khác bị chậm khi một client gửi dữ liệu | Handler có thể đang chặn event loop dùng chung. | So sánh mapping event loop và thời gian xử lý callback. |
| Không thấy `write` trong trace | Handler trace không nằm trên đường outbound của thao tác write, hoặc thao tác không đi qua pipeline dự kiến. | Kiểm tra vị trí gọi `write` và thứ tự handler trong pipeline. |

Một lưu ý quan trọng khi dùng log: đừng gọi các thao tác đồng bộ có thể chờ kết quả I/O, chẳng hạn `future.sync()` hoặc `await()` trên chính event loop đang xử lý callback. Việc chờ như vậy có thể làm event loop không thể tiếp tục xử lý sự kiện cần thiết để hoàn tất future, dẫn đến treo hoặc deadlock. Trong handler, ưu tiên nối callback/listener bất đồng bộ và để event loop tiếp tục chạy.

## 10. Bài tập củng cố

1. Chạy server với một worker event loop, mở ba client và ghi lại channel ID cùng thread. Vì sao cả ba kết nối có thể dùng chung một thread mà vẫn phục vụ bất đồng bộ?
2. Đổi worker group thành `new NioEventLoopGroup(4)`, chạy lại nhiều lần và so sánh cách phân công channel. Kết quả nào ổn định, kết quả nào có thể thay đổi?
3. Gửi nhiều dòng liên tiếp trên một kết nối. Giải thích vì sao số lần `channelRead` và `channelReadComplete` không nhất thiết bằng số dòng đã gửi.
4. Mô tả đường đi của message `String` từ `EchoHandler` ra socket và đường đi của byte nhận được từ socket đến `EchoHandler`.
5. Thực hiện thử nghiệm handler chặn event loop. Dùng log để chứng minh client nào bị ảnh hưởng và giải thích mối liên hệ với việc chia sẻ event loop.
6. Thêm log `channelWritabilityChanged` và trạng thái `channel.isWritable()` để quan sát khi hàng đợi ghi vượt các ngưỡng watermark. Vì sao một event loop khỏe mạnh vẫn cần kiểm soát lượng dữ liệu ghi ra?

Bạn đã hoàn thành bài khi có thể dùng log để ánh xạ mỗi channel vào event loop/thread, giải thích đúng thứ tự sự kiện trong một channel, phân biệt hai hướng inbound/outbound và chỉ ra vì sao một handler blocking có thể ảnh hưởng nhiều kết nối cùng event loop.
