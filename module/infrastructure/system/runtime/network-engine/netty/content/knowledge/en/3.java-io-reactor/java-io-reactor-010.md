# Đọc sơ đồ xử lý một kết nối qua các luồng

Sơ đồ server mạng thường có các ô **main**, **boss**, **worker**, **Channel**, **pipeline**, **handler** và **executor**. Sai lầm dễ gặp là tưởng mỗi ô tương ứng với một thread riêng, hoặc mỗi kết nối đều cần một thread chuyên trách. Trong mô hình Reactor của Java NIO và Netty, một luồng I/O có thể phục vụ nhiều kết nối, còn các handler là những bước xử lý sự kiện trên luồng được gán.

Bài học thuộc chương **Java I/O và Reactor** của module `RUNTIME_NETWORK_ENGINE_NETTY`, phục vụ mục tiêu xây dựng client/server bất đồng bộ bằng Netty. Việc đọc đúng sơ đồ giúp bạn đặt `EventLoop`, `Channel`, pipeline và codec TCP/UDP đúng vai trò; nhận biết ranh giới chuyển giao `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và đặc biệt là **tránh chặn event loop**.

## 1. Học xong cần đọc được điều gì?

Sau bài này, bạn có thể:

1. Tách **sơ đồ luồng dữ liệu** khỏi **sơ đồ luồng thực thi** và **sơ đồ sự kiện I/O**.
2. Giải thích luồng nào thường thực hiện khởi động server, accept, xử lý dữ liệu TCP, codec, handler nghiệp vụ và callback ghi.
3. Chú giải mũi tên chuyển giao từ boss sang worker, từ worker sang executor nghiệp vụ và từ executor quay lại Channel.
4. Theo dõi một kết nối bằng **Channel ID** cùng **thread name**, không suy luận số thread từ số handler hoặc số socket.
5. Xác định các callback nguy hiểm nếu chặn; giải thích vì sao một Channel chậm có thể kéo theo Channel khác cùng EventLoop.
6. Phân biệt việc nhận đủ frame, xử lý xong nghiệp vụ, ghi xong vào transport và client xác nhận đã xử lý.

Kiến thức nên có trước: Java thread và executor, TCP là dòng byte, Java NIO `Selector`, `SocketChannel` và khái niệm non-blocking I/O.

## 2. Quy ước đọc hộp và mũi tên

| Thành phần sơ đồ | Vai trò | Có phải thread? |
| --- | --- | --- |
| `main` | Khởi tạo cấu hình, bind, chờ vòng đời server và shutdown | **Có**, nhưng không chạy mọi request |
| `NioEventLoopGroup` boss | Nhóm EventLoop phụ trách server socket và accept | **Nhóm** các EventLoop, mỗi EventLoop có thread |
| `NioEventLoopGroup` worker | Nhóm EventLoop phục vụ kết nối TCP đã accept | **Nhóm**; nhiều Channel có thể dùng chung một EventLoop |
| `EventLoop` | Chạy I/O readiness, callback, task và scheduled task | Gắn với một thread xử lý sự kiện |
| `NioServerSocketChannel` | Socket lắng nghe, đại diện cho cổng bind của server | **Không** |
| `NioSocketChannel` | Socket của một kết nối TCP đã accept | **Không** |
| `ChannelPipeline` | Chuỗi handler gắn với một Channel | **Không** |
| `ChannelHandler` / `ctx` | Mã nhận/chuyển sự kiện; vị trí của handler trong pipeline | **Không mặc định** |
| `DefaultEventExecutorGroup` | Nhóm executor có thể tách xử lý khỏi I/O EventLoop | **Có** các thread thực thi |
| `ChannelFuture` | Đối tượng thể hiện kết quả sẽ có của thao tác I/O | **Không** |

**Mẹo đọc sơ đồ:** Với mỗi mũi tên, hỏi đó là **byte truyền qua**, **sự kiện được chuyển tiếp**, **task được lên lịch** hay **quyền quản lý Channel được chuyển giao**. Không phải mũi tên nào cũng là lời gọi đồng bộ giữa hai thread.

## 3. Sơ đồ tổng thể: main, boss và worker

Giả sử server TCP dùng một boss EventLoop và hai worker EventLoop. Client kết nối đến cổng 9000, gửi văn bản kết thúc bằng newline và nhận lại chính văn bản ấy.

~~~mermaid
flowchart TB
    Main["Main thread<br/>ServerBootstrap / bind"] --> Server["NioServerSocketChannel<br/>server socket"]
    Server --> Accept
    subgraph Boss["Boss EventLoop"]
        Accept["Selector / ACCEPT<br/>nhận kết nối"]
    end
    Accept -->|"đăng ký child Channel"| Child["NioSocketChannel<br/>TCP connection"]
    subgraph Workers["Worker EventLoopGroup"]
        W1["Worker EventLoop #1<br/>phục vụ nhiều Channel"]
        W2["Worker EventLoop #2<br/>phục vụ nhiều Channel"]
    end
    Child -. "chọn một worker" .-> W1
    Child -. "hoặc worker kia" .-> W2
    W1 --> Pipe["Pipeline của child Channel"]
    W2 --> Pipe
    Pipe --> Frame["Frame decoder"]
    Frame --> Handler["Business handler"]
    Handler --> Encode["Outbound encoder"]
    Encode --> Network["TCP socket / client"]
~~~

Hai mũi tên nét đứt từ child Channel mô tả **hai khả năng phân công**, không có nghĩa cùng một kết nối chạy đồng thời trên cả hai worker. Trong cấu hình Netty thông thường, một Channel được đăng ký với **một EventLoop**, xử lý các sự kiện I/O của chính nó trên EventLoop ấy. Một EventLoop có thể phục vụ nhiều Channel.

### 3.1. Tách server Channel khỏi child Channel

- **Server Channel**: `NioServerSocketChannel` dùng để lắng nghe kết nối mới. Nó không trực tiếp chứa các request của từng client. Các handler gắn bằng `ServerBootstrap.handler(...)` thuộc server Channel.
- **Child Channel**: `NioSocketChannel` tạo ra sau accept, gắn với một kết nối TCP cụ thể. Đây là nơi diễn ra `channelRead`, giải mã frame và trao đổi thông điệp ứng dụng. Các handler gắn bằng `ServerBootstrap.childHandler(...)` thuộc child Channel.

Đọc sai hai loại Channel sẽ kéo theo sơ đồ sai về nơi chạy decoder, TLS và logic nghiệp vụ. Một ứng dụng TCP echo bình thường đặt `LineBasedFrameDecoder` và `StringDecoder` vào **pipeline của child Channel**.

### 3.2. Một worker phục vụ nhiều kết nối

Bảng sau minh họa **một cách phân phối có thể xảy ra**, không phải thứ tự bắt buộc của Netty:

| Client | Channel | Worker EventLoop | Handler nghiệp vụ mặc định |
| --- | --- | --- | --- |
| A | `ch-A` | Worker-1 | Callback của A chạy trên Worker-1 |
| B | `ch-B` | Worker-2 | Callback của B chạy trên Worker-2 |
| C | `ch-C` | Worker-1 | Callback của C chạy trên Worker-1 |

Nếu handler của A gọi `Thread.sleep(5000)`, Worker-1 bị chặn, khiến **C có thể bị trễ tới nhiều giây** dù A và C là hai Channel khác nhau. B có thể tiếp tục trên Worker-2 nếu các tài nguyên khác vẫn sẵn sàng. Mô hình Reactor giảm việc giữ một thread cho mỗi socket đang chờ, nhưng nó không làm biến mất thời gian CPU mà callback tiêu thụ.

## 4. Đọc sơ đồ trình tự cho một kết nối TCP

~~~mermaid
sequenceDiagram
    autonumber
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Worker as Worker EventLoop
    participant Pipe as Child pipeline
    participant Client as TCP client
    Main->>Boss: bind(9000) được khởi tạo bất đồng bộ
    Boss-->>Main: Bind ChannelFuture hoàn tất
    Note over Main: Có thể sync() tại main để chờ bind
    Client->>Boss: Kết nối TCP sẵn để accept
    Boss->>Boss: Accept, tạo child Channel
    Boss->>Worker: Enqueue/register child Channel
    Worker->>Pipe: channelRegistered, channelActive
    Client->>Worker: Có TCP bytes để đọc
    Worker->>Pipe: channelRead(ByteBuf) qua inbound handlers
    Note over Pipe: Framer chờ đủ byte<br/>decoder tạo message
    Pipe->>Pipe: Business handler xử lý
    Pipe->>Worker: writeAndFlush(reply)
    Worker->>Client: Gửi bytes qua transport
    Worker-->>Pipe: Write ChannelFuture hoàn tất
    Client->>Worker: Kết nối đóng
    Worker->>Pipe: channelInactive / cleanup
~~~

**Mũi tên trong sequence diagram là quan hệ sự kiện**, không tương ứng bắt buộc với đúng một syscall, một gói TCP, một lần chuyển CPU hoặc một lời gọi hàm. Ví dụ Client gửi một dòng nhưng worker có thể cần nhiều lần đọc; ngược lại một lần đọc có thể chứa nhiều frame.

| Mốc | Luồng/đối tượng chịu trách nhiệm chính | Diễn giải đúng |
| --- | --- | --- |
| **T0: Khởi tạo** | Main | Tạo boss/worker group và cấu hình `ServerBootstrap`. |
| **T1: Bind** | EventLoop phục vụ server Channel; main có thể chờ | `bind(port)` trả future. `sync()` ở main chặn main để quan sát kết quả bind, không bắt worker chờ request. |
| **T2: Accept** | Kernel và boss EventLoop | Kết nối TCP đã tới trạng thái có thể accept; Netty tạo child Channel. |
| **T3: Register child** | Boss bàn giao sang worker | Worker EventLoop đăng ký Channel, điều phối vòng đời và I/O của kết nối đó. |
| **T4: Active** | Worker EventLoop | Các handler nhận sự kiện như `channelRegistered`, `channelActive`. |
| **T5: Read** | Worker EventLoop | Transport đọc byte, phát inbound event vào pipeline. |
| **T6: Decode** | Thường vẫn worker | Frame decoder chờ đủ ranh giới thông điệp; decoder tiếp theo tạo đối tượng ứng dụng. |
| **T7: Business** | Worker theo mặc định hoặc executor riêng | Handler xử lý message; tác vụ nặng/chặn cần được offload có chủ đích. |
| **T8: Write** | Outbound pipeline và transport | `writeAndFlush()` yêu cầu ghi, trả future để theo dõi kết quả. |
| **T9: Close** | Worker và các handler vòng đời | Nhận `channelInactive`, giải phóng tài nguyên và dọn trạng thái. |

**Độ chính xác khi đọc sơ đồ:** Constructor hoặc `handlerAdded` có thể chạy ở thời điểm/luồng khác với callback I/O, tùy cách khởi tạo và đăng ký handler. Hãy phân biệt việc **tạo handler** với việc **xử lý một sự kiện kết nối**; không nên khẳng định mọi lời gọi liên quan pipeline đều luôn ở worker.

## 5. Vì sao một EventLoop có thể xử lý nhiều kết nối?

### 5.1. Mô hình blocking kiểu đơn giản

~~~text
Accept thread
    |
    +-- Client A --> Thread A: read() đang chặn --> parse --> write()
    +-- Client B --> Thread B: read() đang chặn --> parse --> write()
    +-- Client C --> Thread C: read() đang chặn --> parse --> write()
~~~

Một mô hình truyền thống có thể cấp thread riêng cho mỗi kết nối. Khi `read()` chặn vì chưa có dữ liệu, thread vẫn chiếm tài nguyên hệ điều hành.

### 5.2. Mô hình Reactor với Java NIO

`Selector` của Java NIO theo dõi nhiều socket non-blocking; `SelectionKey` báo sẵn sàng theo loại thao tác. EventLoop xử lý sự kiện và task theo lượt:

~~~text
Worker EventLoop (một luồng)
    |
    +-- Selector: Channel A readable --> đọc byte A, gọi inbound callback
    +-- Task queue: xử lý một runnable đã enqueue
    +-- Selector: Channel C readable --> đọc byte C, gọi inbound callback
    +-- Scheduled task: xử lý timer / timeout
    +-- Selector: Channel B writable --> tiếp tục flush bytes
    +-- ... vòng tiếp theo
~~~

Các thao tác quen thuộc:

| Java NIO readiness | Ý nghĩa |
| --- | --- |
| `OP_ACCEPT` | Server socket có kết nối có thể accept |
| `OP_CONNECT` | Kết nối non-blocking có thể hoàn tất qua `finishConnect()` |
| `OP_READ` | Socket có thể đọc; **không bảo đảm** đủ một request |
| `OP_WRITE` | Socket có thể nhận thêm dữ liệu để gửi; **không bảo đảm** client đã nhận hoặc xử lý |

**Readiness không phải thông điệp nghiệp vụ.** TCP là dòng byte; phải tách frame rõ ràng. Nếu Client gửi `HELLO\n`:

~~~text
read lượt 1: "HE"       -> frame decoder giữ lại, chưa phát String
read lượt 2: "LL"       -> vẫn chưa gặp newline
read lượt 3: "O\n"      -> decoder phát message "HELLO"
~~~

Handler nghiệp vụ không nên chạy chỉ vì `ByteBuf.readableBytes() > 0`. Khi frame còn thiếu, decoder trả quyền điều khiển cho EventLoop để tiếp tục phục vụ các socket khác. Dùng `while` bận hoặc `Thread.sleep()` trong callback để đợi đủ frame vừa sai về I/O readiness, vừa làm nghẽn các Channel chung EventLoop.

## 6. Mã ví dụ: quan sát thread trên một TCP line-echo server

Đoạn mã đầy đủ sau dùng Netty 4.x, tạo **1 boss và 2 worker**, lắng nghe cổng 9000, ghi lại tên thread và ID của child Channel ở các mốc quan trọng. Nó phục vụ mục đích học tập: `System.out` trong callback có thể chặn khi tải lớn, vì thế hệ thống thực tế nên dùng logging có giới hạn và quan sát phù hợp.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ThreadFlowEchoServer {
    private static void trace(ChannelHandlerContext ctx, String stage) {
        System.out.printf(
            "stage=%s thread=%s channel=%s inChannelEventLoop=%s%n",
            stage,
            Thread.currentThread().getName(),
            ctx.channel().id().asShortText(),
            ctx.channel().eventLoop().inEventLoop());
    }

    static final class WireTrace extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            trace(ctx, "registered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace(ctx, "active");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                trace(ctx, "raw-bytes=" + ((ByteBuf) msg).readableBytes());
            }
            // Chuyển quyền sở hữu message cho handler tiếp theo.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            trace(ctx, "read-complete");
            ctx.fireChannelReadComplete();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            trace(ctx, "inactive");
            ctx.fireChannelInactive();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            trace(ctx, "business-message=" + line);
            // Outbound đi ngược qua StringEncoder phía trước handler.
            ctx.writeAndFlush(line + "\n")
                .addListener((ChannelFutureListener) future -> {
                    trace(ctx, "write-finished=" + future.isSuccess());
                    if (!future.isSuccess()) {
                        future.cause().printStackTrace();
                    }
                });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            trace(ctx, "exception=" + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("wire-trace", new WireTrace())
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new EchoHandler());
                    }
                });

            ChannelFuture bindFuture = bootstrap.bind(9000);
            Channel listening = bindFuture.sync().channel();
            // sync() chỉ chạy ở main, KHÔNG chạy trong I/O callback.
            System.out.println("Listening on port 9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 6.1. Cách quan sát và diễn giải

Khởi động server trong dự án Java có dependency Netty 4.x phù hợp. Dùng TCP client gửi dòng đến `127.0.0.1:9000`; nếu có Netcat, có thể dùng `nc 127.0.0.1 9000`, nhập `xin chao` rồi Enter. Mở thêm hai phiên client khác và quan sát log.

Ví dụ **minh họa** (không phải output đã đo):

~~~text
stage=registered        thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=active            thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=raw-bytes=9       thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=business-message=xin chao thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=write-finished=true thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=read-complete     thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
~~~

Tên thread, thứ tự log và số byte mỗi đợt đọc có thể thay đổi. **Channel ID** giúp nhóm các callback cùng kết nối; `ctx.channel().eventLoop().inEventLoop()` cho biết callback hiện tại có đang chạy đúng EventLoop của Channel hay không. Kết quả này đáng tin cậy hơn việc suy đoán dựa vào phần số trong thread name.

**Điều quan sát được:** `WireTrace`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và `EchoHandler` **không tự tạo thread**. Chúng tham gia pipeline và callback thường chạy trong executor đã được gán. `ctx.fireChannelRead(msg)` chuyển inbound event đến handler phù hợp tiếp theo, không đồng nghĩa tạo một worker mới.

### 6.2. Tại sao `WireTrace` không release `ByteBuf`?

Handler `WireTrace` nhận `ByteBuf` rồi gọi `ctx.fireChannelRead(msg)`: nó **bàn giao ownership** cho handler tiếp theo. Nếu vừa chuyển tiếp vừa gọi `release()` trên tham chiếu đó, decoder sau có thể gặp `IllegalReferenceCountException` hoặc đọc vùng nhớ đã giải phóng.

Ngược lại, handler **tiêu thụ hẳn** một `ByteBuf` reference-counted phải giải phóng tham chiếu do mình sở hữu. Khi chuyển tham chiếu qua executor để dùng sau callback, cân nhắc `retain()` trước khi bàn giao và `release()` ở nhánh kết thúc tương ứng, kể cả lỗi hoặc hủy. Trong ví dụ trên, `StringDecoder` tạo `String` và `SimpleChannelInboundHandler<String>` xử lý String; handler không cần tự giải phóng ByteBuf của decoder.

## 7. Tô đậm những ranh giới chuyển luồng

### 7.1. Main → boss: khởi động và future

`bootstrap.bind(9000)` tạo thao tác bất đồng bộ và trả `ChannelFuture`. Main có thể gọi `bindFuture.sync()` để đợi server bind xong, nhưng **không gọi `sync()`, `await()` hay `Thread.sleep()` bên trong callback I/O**. Chờ một future phụ thuộc vào chính EventLoop có thể gây deadlock hoặc bị Netty phát hiện blocking operation.

### 7.2. Boss → worker: chuyển giao child Channel

~~~text
Boss EventLoop                              Worker EventLoop
--------------                              ----------------
ACCEPT socket -> tạo child Channel ------> register child Channel
                                            channelRegistered
                                            channelActive
                                            read ByteBuf -> codec -> handler
                                            outbound / close / channelInactive
~~~

Boss tiếp tục nhận kết nối mới; nó không đợi toàn bộ nghiệp vụ của child Channel xử lý xong. Trong cấu hình Netty phổ biến, child Channel được gán một EventLoop để xử lý sự kiện I/O, nên các callback trong pipeline của Channel đó chạy tuần tự trên EventLoop khi không gắn executor riêng.

### 7.3. Worker → executor nghiệp vụ: offload có chủ đích

Handler gọi database đồng bộ, file I/O blocking hoặc thực hiện tác vụ CPU nặng sẽ giữ worker lâu, ảnh hưởng các Channel khác cùng EventLoop. Một cách tách xử lý là cấu hình `DefaultEventExecutorGroup` cho handler nghiệp vụ:

~~~java
// Khởi tạo MỘT LẦN khi khởi động và dùng chung cho các child pipelines.
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(4);

// Trong ChannelInitializer của child Channel:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BusinessHandler());

// Khi shutdown server, gọi businessGroup.shutdownGracefully().
// Import EventExecutorGroup, DefaultEventExecutorGroup từ
// io.netty.util.concurrent và các handler Netty tương ứng.
~~~

Trong `BusinessHandler` có thể so sánh:

~~~java
boolean onChannelIoThread = ctx.channel().eventLoop().inEventLoop();
boolean onHandlerExecutor = ctx.executor().inEventLoop();
// Handler offload: onChannelIoThread thường false,
// onHandlerExecutor thường true.
~~~

Đây là **mẫu cấu hình**: `BusinessHandler` là handler bạn tự định nghĩa. Callback của nó được lên lịch trên executor đã gắn; codec ở trước, khi không cấu hình executor riêng, vẫn hoạt động trên EventLoop của Channel.

**Giới hạn cần chú ý:** executor nghiệp vụ vẫn có số thread và hàng đợi hữu hạn; chuyển tất cả request vào một hàng đợi không giới hạn chỉ dời điểm nghẽn. Đặt giới hạn concurrency, queue, deadline, timeout và cách từ chối khi quá tải. `DefaultEventExecutorGroup` giúp tách callback chặn khỏi worker, nhưng không tự bảo đảm khả năng chịu tải hay thứ tự kết quả của mọi tác vụ ngoài executor.

### 7.4. Executor ngoài → Channel: trả kết quả về đúng ngữ cảnh

Ví dụ minh họa dùng `CompletableFuture`, giả sử `externalPool` là executor có giới hạn, `blockingLookup` là hàm nghiệp vụ do bạn định nghĩa:

~~~java
String safeRequest = request; // String immutable, không giữ ByteBuf cũ.
CompletableFuture
    .supplyAsync(() -> blockingLookup(safeRequest), externalPool)
    .whenComplete((result, error) -> {
        ctx.channel().eventLoop().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(result + "\n");
            }
        });
    });
~~~

Đoạn này mô tả **chuyển giao công việc**, không phải ví dụ server hoàn chỉnh. Pipeline cần outbound encoder cho kiểu được gửi; ứng dụng còn phải quản lý timeout, hủy, tài nguyên và phản hồi khi Channel đóng. Nếu handler dùng `DefaultEventExecutorGroup` và có **trạng thái riêng chỉ được truy cập tuần tự trên executor của handler**, hãy quay về `ctx.executor()` cho phần cập nhật trạng thái đó, tránh tùy tiện chuyển sang EventLoop của Channel rồi sửa cùng một state.

**Thứ tự kết quả:** A và B đến theo thứ tự trên một Channel nhưng tác vụ bất đồng bộ B có thể hoàn thành trước A. Nếu giao thức yêu cầu phản hồi theo thứ tự, phải có request ID, hàng đợi trả kết quả hoặc cơ chế sắp xếp lại. Trật tự inbound trên EventLoop không tự bảo đảm kết quả executor ngoài cũng hoàn tất theo trật tự.

## 8. Đọc chiều outbound: ghi xong nghĩa là gì?

Một mũi tên `BusinessHandler → writeAndFlush → Client` thường che giấu nhiều trạng thái:

1. **Ứng dụng yêu cầu gửi:** `ctx.writeAndFlush(reply)` phát outbound event từ vị trí handler hiện tại, qua outbound handlers thích hợp.
2. **Netty hoàn tất thao tác ghi:** `ChannelFuture` báo thành công/thất bại theo hợp đồng của lệnh ghi; không phải xác nhận client đã đọc hoặc xử lý message.
3. **Client hoàn tất nghiệp vụ:** chỉ có thể biết qua **ACK/phản hồi ở tầng ứng dụng** khi giao thức định nghĩa điều đó.

~~~mermaid
flowchart LR
    A["BusinessHandler<br/>writeAndFlush"] --> B["Outbound encoder"]
    B --> C["Netty Channel<br/>outbound buffer"]
    C --> D["OS send buffer"]
    D --> E["TCP network"]
    E --> F["Client decode"]
    F --> G["Client business"]
    C -. "write future" .-> H["Completion listener"]
    G -. "ACK nếu giao thức có" .-> A
~~~

`ctx.writeAndFlush(...)` bắt đầu đi ngược từ **handler hiện tại** về các outbound handler phía trước trong pipeline; `channel.writeAndFlush(...)` bắt đầu từ cuối pipeline. Vì vậy thứ tự encoder và handler ảnh hưởng đến thông điệp có được mã hóa hay không.

### 8.1. Thêm backpressure vào sơ đồ

`Channel.isWritable()` phản ánh trạng thái có thể ghi theo Channel và hàng đợi outbound, trong đó có cơ chế `WriteBufferWaterMark`. Nó **khác** `ByteBuf.isWritable()`, vốn hỏi buffer còn chỗ ghi byte. Khi client đọc chậm, nguồn sinh message có thể đẩy hàng đợi tăng vô hạn nếu không kiểm soát.

~~~text
business producer -> bounded app queue -> Netty outbound queue -> socket
        ^                                      |
        |                                      v
        +------ pause/resume <- channelWritabilityChanged()
~~~

Trong callback `channelWritabilityChanged()`, ứng dụng có thể tiếp tục hoặc tạm ngừng nguồn dữ liệu dựa trên `Channel.isWritable()`. Không chờ bằng vòng `while (!channel.isWritable())` trên EventLoop. Nếu tắt `AUTO_READ` để giảm áp lực inbound, phải thiết kế lúc bật đọc trở lại.

## 9. Khi thêm TLS hoặc chuyển sang UDP, sơ đồ thay đổi ở đâu?

### 9.1. TCP với TLS

~~~text
worker EventLoop đọc TCP ciphertext
    |
    v
SslHandler: TLS handshake / decrypt
    |
    v
frame decoder -> message decoder -> auth -> business handler
~~~

TCP `channelActive()` không đồng nghĩa TLS handshake thành công. Theo dõi `SslHandler.handshakeFuture()` hoặc sự kiện TLS tương ứng; handshake hoàn tất vẫn không nói rằng đã có đủ frame, request hợp lệ hoặc người dùng được phép. `SslHandler` thường được đặt để byte inbound/outbound đi qua TLS trước/sau các codec ứng dụng.

### 9.2. UDP

`NioDatagramChannel` xử lý `DatagramPacket` có ranh giới datagram và địa chỉ nguồn/đích. Nó **không có bước accept tạo child TCP Channel cho mỗi client** như sơ đồ TCP server. Tín hiệu readable chỉ nói có khả năng nhận datagram, không bảo đảm toàn bộ giao dịch nghiệp vụ đã đủ gói. UDP có thể mất, trùng hoặc đảo thứ tự gói; nếu cần tin cậy, giao thức ứng dụng phải xử lý.

## 10. Các lỗi đọc sơ đồ thường gặp

| Nhầm lẫn | Vì sao sai? | Cách đọc đúng |
| --- | --- | --- |
| “Một Channel là một thread.” | Channel là đối tượng I/O, nhiều Channel chia sẻ EventLoop. | Xem số EventLoop và Channel được đăng ký vào EventLoop nào. |
| “Mỗi handler có thread riêng.” | Pipeline là chuỗi callback. | Tìm nơi gắn `EventExecutorGroup` riêng nếu có. |
| “Boss xử lý nội dung request.” | Boss chủ yếu accept; child Channel thuộc worker. | Tách server Channel và child Channel. |
| “Có `channelRead()` nghĩa là đã đủ request.” | TCP không giữ ranh giới ứng dụng. | Dùng frame decoder, chờ đến khi đủ frame. |
| “Ghi future thành công nghĩa là client đã xác nhận.” | Future không phải ACK nghiệp vụ. | Dùng request ID và phản hồi của giao thức nếu cần. |
| “Async thì không thể block.” | Callback vẫn có thể chặn bởi DB, `sleep()`, `sync()`. | Giữ I/O callback ngắn; offload phù hợp. |
| “Offload luôn giữ thứ tự hoàn tất.” | Các job ngoài EventLoop có thể kết thúc đảo thứ tự. | Quy định semantics, correlation ID và tái sắp xếp khi cần. |
| “ByteBuf gửi qua executor có thể dùng mãi.” | Reference counting quyết định vòng đời. | Quản lý rõ retain/release và ownership khi chuyển giao. |
| “EmbeddedChannel kiểm tra được boss/worker.” | Đây là Channel giả lập để test pipeline. | Dùng integration test với socket thật để quan sát thread mapping. |

## 11. Bài thực hành tự kiểm tra

**Bài A — Gán luồng.** Cho 1 boss, 2 worker và ba kết nối A/B/C. Giả sử A và C cùng Worker-1, B thuộc Worker-2. Hãy xác định luồng cho các sự kiện sau: (a) main gọi `bind(9000)`, (b) accept A, (c) `channelRead0()` cho A, (d) `channelRead0()` cho C, (e) A gọi `Thread.sleep(2000)`, (f) A offload truy vấn đến executor khác. Ghi rõ bước nào là **gọi API** và bước nào là **xử lý thực tế**.

Gợi ý: (a) main gọi API, bind được Netty điều phối bất đồng bộ; (b) boss; (c) và (d) Worker-1; (e) A và C có nguy cơ cùng bị chậm; (f) Worker-1 giao task rồi tiếp tục xử lý sự kiện khác.

**Bài B — Đọc sơ đồ pipeline.** Đặt `LineBasedFrameDecoder`, `StringDecoder`, `BusinessHandler`, `StringEncoder` trong pipeline. Client gửi `HEL` rồi một giây sau mới gửi `LO\n`. Hãy giải thích vì sao handler nghiệp vụ chỉ nhận **một** String `HELLO`, dù `channelRead` thô có thể chạy hai lần. Nếu một lần đọc có hai dòng, có thể phát bao nhiêu String?

**Bài C — Đổi thread.** Gắn `BusinessHandler` vào `DefaultEventExecutorGroup`. Ghi lại `Thread.currentThread().getName()`, `ctx.executor().inEventLoop()` và `ctx.channel().eventLoop().inEventLoop()` ở decoder và business handler. Xác định handler nào chạy trên worker, handler nào có executor khác và tại sao không thể truy cập shared mutable state tùy ý giữa các executor.

**Bài D — Dùng công cụ phù hợp.** Dùng `EmbeddedChannel` để test decoder với byte bị chia/gộp và kiểm tra reference counting. Dùng TCP client/server thật cùng log Channel ID và thread name để quan sát boss/worker. `EmbeddedChannel` **không chứng minh** Netty phân bổ kết nối thật vào worker nào.

Để tự đánh giá, hãy trả lời thêm: Vì sao `ChannelFuture` ghi thành công chưa đủ làm bằng chứng client đã xử lý? Vì sao `channelReadComplete()` không phải kết thúc request TCP? Khi nào phải `retain()` `ByteBuf` trước khi giao cho callback bất đồng bộ?

## 12. Checklist khi đọc một sơ đồ bất kỳ

- Server Channel nằm ở đâu, child Channel nằm ở đâu và ai accept?
- Mỗi child Channel được gắn với EventLoop nào? Có Channel khác dùng chung EventLoop không?
- Đoạn nào còn xử lý byte thô, đoạn nào có frame/message hoàn chỉnh?
- Handler nào chạy trên EventLoop và handler nào có executor riêng?
- Có task blocking, queue không giới hạn, timeout hoặc tranh chấp state trên ranh giới thread không?
- Message được chuyển quyền sở hữu và release ở đâu, đặc biệt với `ByteBuf`?
- Outbound encoder và write future nằm chỗ nào, có cần ACK nghiệp vụ không?
- TLS hoặc UDP có làm thay đổi pipeline/accept path không?
- Sơ đồ có vòng pause/resume theo backpressure và lối shutdown hợp lệ không?

Một kết nối có thể đi qua **nhiều thành phần xử lý** mà phần I/O vẫn được một worker EventLoop điều phối. Đọc sơ đồ chính xác nghĩa là tách bạch **thread thực thi**, **sự kiện kích hoạt** và **dòng byte/message**; từ đó quyết định nơi nào dùng codec, nơi nào offload nghiệp vụ và nơi nào phải giới hạn tài nguyên.

## 13. Tài liệu tham khảo

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): EventLoopGroup, Channel, pipeline, TCP server.
- [`ServerBootstrap` API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html): phân biệt handler và childHandler.
- [`EventLoop` API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html): quan hệ EventLoop với Channel.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html): inbound/outbound propagation và thứ tự handler.
- [`ChannelFuture` API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): future, listener và chờ blocking.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): `ByteBuf` ownership.
- [Java NIO `Selector` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Selector.html): I/O multiplexing.

*Phạm vi:* ví dụ dùng API thuộc dòng Netty 4.x. Tên thread và thuật toán phân phối Channel là chi tiết triển khai; khi đo hệ thống thật cần đối chiếu phiên bản, cấu hình executor và log của chính ứng dụng.
