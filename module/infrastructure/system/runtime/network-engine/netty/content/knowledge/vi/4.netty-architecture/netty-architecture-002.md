# EventLoop và phạm vi thực thi công việc của Channel

Trong chương **Kiến trúc Netty** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, hiểu đúng `EventLoop` là điều kiện quan trọng để xây dựng client/server TCP/UDP bất đồng bộ và sử dụng `Channel`, `ChannelPipeline`, codec, `ByteBuf`, backpressure hay TLS một cách an toàn. Câu hỏi trung tâm của bài này là: **một Channel được EventLoop nào quản lý, những công việc nào chạy ở đâu và điều gì xảy ra nếu có một công việc chiếm luồng quá lâu?**

Netty dùng một số lượng **EventLoop thread hữu hạn** để phục vụ nhiều kết nối. Sau khi được đăng ký với một EventLoop, một Channel thông thường được xử lý I/O và sự kiện pipeline trên EventLoop đó. **Một Channel không đồng nghĩa một thread**; nhiều Channel có thể dùng chung một EventLoop. Quy tắc này cho phép lập trình theo các sự kiện tuần tự tại một Channel, nhưng cũng khiến việc chặn EventLoop ảnh hưởng tới nhiều kết nối.

## 1. Mục tiêu học tập và thuật ngữ

Sau bài học, người học có thể:

1. Phân biệt `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, `ChannelHandler` và `EventExecutor`.
2. Giải thích việc đăng ký Channel với EventLoop, cách ánh xạ Channel–EventLoop và lý do nhiều Channel dùng chung một luồng I/O.
3. Xác định nơi thực thi `channelActive()`, `channelRead()`, `writeAndFlush()`, callback của Future, tác vụ `execute()` và `schedule()`.
4. Phân biệt **Channel EventLoop** với **executor được gán cho riêng một handler**.
5. Biết khi nào có thể thao tác trạng thái riêng của Channel mà không cần khóa, khi nào cần đồng bộ hóa và khi nào phải chuyển công việc khỏi EventLoop.
6. Nhận biết tác hại của blocking call, xử lý CPU quá lâu, queue không giới hạn và sử dụng `ByteBuf` sai vòng đời.

| Thành phần | Chức năng | Phạm vi quan trọng |
| --- | --- | --- |
| `EventLoopGroup` | Nhóm các EventLoop để đăng ký và quản lý Channel | Một nhóm có thể chứa nhiều EventLoop; server thường dùng boss group và worker group |
| `EventLoop` | Executor gắn với xử lý I/O, đồng thời thực thi task/timer | Một EventLoop có thể phục vụ nhiều Channel |
| `Channel` | Đại diện một kết nối TCP, server socket hoặc một endpoint/datagram channel | Một Channel được đăng ký với EventLoop để thực hiện I/O |
| `ChannelPipeline` | Chuỗi handler xử lý sự kiện inbound và outbound | Gắn với **một Channel** |
| `ChannelHandler` | Logic nhận/xử lý sự kiện hoặc biến đổi dữ liệu | Mặc định chạy trên executor của pipeline context; có thể được chỉ định executor khác |
| `ChannelHandlerContext` | Ngữ cảnh của handler trong pipeline | Cung cấp `executor()`, `channel()`, `fireChannelRead()`, `writeAndFlush()`, v.v. |
| `EventExecutorGroup` | Nhóm executor có thể cấp executor riêng cho handler | Dùng để tách tác vụ khỏi I/O EventLoop, với giới hạn và trade-off phù hợp |

**EventLoop không chỉ là “vòng lặp while” do ứng dụng viết.** Trong Netty, nó là một executor có khả năng tiếp nhận và chạy task, lên lịch timer và kết hợp với cơ chế I/O của transport, ví dụ NIO Selector đối với `NioEventLoop`.

## 2. Channel được gắn với EventLoop như thế nào?

### 2.1. Ánh xạ nhiều Channel vào một EventLoop

```mermaid
flowchart TB
    G["Worker EventLoopGroup"] --> E1["EventLoop 1<br/>một luồng thực thi I/O và task"]
    G --> E2["EventLoop 2<br/>một luồng thực thi I/O và task"]
    E1 --> C1["Channel A"]
    E1 --> C2["Channel B"]
    E1 --> C3["Channel C"]
    E2 --> C4["Channel D"]
    E2 --> C5["Channel E"]
    C1 --> P1["Pipeline A"]
    C2 --> P2["Pipeline B"]
    C4 --> P4["Pipeline D"]
```

Điều cần đọc đúng từ sơ đồ:

- **EventLoopGroup là tập hợp**, còn mỗi **EventLoop là đơn vị thực thi**. Số EventLoop và chính sách lựa chọn phụ thuộc cách tạo group/transport và cấu hình.
- Mỗi **Channel có pipeline riêng**. Những Channel cùng EventLoop không vì thế mà dùng chung pipeline, socket hay trạng thái phiên.
- Nhiều Channel có thể **dùng chung một EventLoop thread**. EventLoop lần lượt chạy các callback và task sẵn sàng; nó không cần tạo một thread đang chờ `read()` cho từng kết nối như mô hình blocking I/O truyền thống.
- Với Channel đã đăng ký, `channel.eventLoop()` cho biết EventLoop quản lý Channel ở thời điểm đó. Không nên gọi API này khi Channel chưa được đăng ký rồi giả định luôn có EventLoop hợp lệ.

Trong vòng đời thông thường của một kết nối, Channel giữ **affinity** với EventLoop đã đăng ký cho tới khi đóng hoặc bị deregister. Netty không tự động chuyển những Channel đang hoạt động qua EventLoop khác chỉ vì một EventLoop bận. Tái đăng ký sau deregistration là tình huống khác, cần tuân thủ hợp đồng của transport và vòng đời Channel; **không được xem việc chuyển EventLoop giữa chừng là cơ chế cân bằng tải thông thường**.

### 2.2. Boss group và worker group trong TCP server

Một cấu hình Netty TCP server phổ biến dùng hai nhóm:

```mermaid
flowchart LR
    L["TCP client mới"] --> S["ServerChannel<br/>đăng ký với boss EventLoop"]
    S -->|"accept"| A["SocketChannel mới"]
    A --> W["Worker EventLoopGroup<br/>chọn một worker EventLoop"]
    W --> C["Đăng ký child Channel"]
    C --> P["Chạy pipeline của child Channel"]
```

- **Boss EventLoop** thường theo dõi server socket và chấp nhận kết nối mới.
- **Worker EventLoop** phụ trách I/O của kết nối đã được chấp nhận, như đọc byte, ghi byte, pipeline events và task của child Channel.
- `ServerBootstrap.group(bossGroup, workerGroup)` xác định hai vai trò; `.childHandler(...)` cấu hình pipeline của các child Channel.
- Trong client Netty, `Bootstrap` cũng đăng ký client Channel vào một EventLoop thuộc group được cấu hình; không có yêu cầu mọi ứng dụng phải có hai group.

Đừng đồng nhất “boss xử lý accept” với “mỗi boss ứng với một worker”. Một boss có thể nhận nhiều kết nối, còn một worker có thể quản lý nhiều Channel. Số EventLoop là tham số kiến trúc cần chọn theo tải và quan sát thực tế, không suy ra trực tiếp từ số lượng kết nối.

## 3. EventLoop thực thi những loại công việc nào?

Một EventLoop của transport NIO thực hiện những việc có liên quan lẫn nhau:

1. **Phát hiện I/O sẵn sàng:** theo dõi những Channel đã đăng ký và chuyển các sự kiện đọc/ghi/kết nối tới cơ chế xử lý tương ứng.
2. **Gọi xử lý pipeline:** kích hoạt sự kiện như `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelInactive`, và một phần hành vi outbound như ghi/flush khi tới executor cần thiết.
3. **Thực thi các tác vụ đưa vào hàng đợi:** ví dụ `eventLoop.execute(runnable)` hoặc tác vụ nội bộ được đẩy vào EventLoop khi một lời gọi Channel đến từ thread khác.
4. **Chạy tác vụ có lịch:** `eventLoop.schedule(...)`, timer liên quan đến Channel, deadline hoặc tác vụ định kỳ.
5. **Cập nhật trạng thái kết nối:** hoàn thành/đóng Channel, thông báo future và xử lý những thay đổi I/O theo vòng đời.

```text
               EventLoop thread
                      │
           ┌──────────┴──────────┐
           │                     │
    I/O ready events       Task / timer queues
           │                     │
   Pipeline callbacks       execute / schedule
           │                     │
           └──────────┬──────────┘
                      │
           Thực thi lần lượt trên
          thread của EventLoop đó
```

Hình là mô hình khái niệm. **Không** diễn giải thành cam kết thứ tự tuyệt đối giữa mọi I/O callback, task thường và scheduled task. Netty có chiến lược lựa chọn/thực thi công việc tùy implementation; lịch thực tế còn bị ảnh hưởng bởi tính sẵn sàng của I/O, thời gian xử lý mỗi callback và số tác vụ đã xếp hàng.

### 3.1. Tính tuần tự không đồng nghĩa toàn bộ server chạy tuần tự

Khi các handler của một Channel dùng EventLoop mặc định, những callback của nó thường không bị chạy đồng thời trên nhiều I/O thread. Nhờ vậy, trạng thái riêng của Channel được truy cập **chỉ từ EventLoop đó** có thể cập nhật theo trình tự mà không cần khóa giữa các callback thuộc cùng executor.

Nhưng:

- **Channel A và Channel B cùng EventLoop** không được xử lý trên hai thread riêng; callback của A chạy lâu sẽ khiến B chờ.
- **Channel C trên EventLoop khác** có thể được xử lý đồng thời trên một thread khác.
- **Hai handler có executor khác nhau** trong cùng pipeline có thể có ranh giới thread khi sự kiện đi qua giữa chúng.
- **Ứng dụng tự tạo thread / CompletableFuture / scheduler** có thể truy cập trạng thái Channel ngoài EventLoop. Khi ấy không còn giả định rằng mọi lần truy cập đều tuần tự trên một luồng.

Vì vậy, câu nói chính xác nên là: **các callback dùng cùng một EventExecutor được tuần tự hóa trên executor đó**, chứ không phải “bất kỳ mã nguồn nào liên quan tới Channel đều tự động chạy trên EventLoop”.

### 3.2. `inEventLoop()` dùng để làm gì?

API cho phép kiểm tra thread hiện tại có thuộc executor hay không:

```java
EventLoop ioLoop = ctx.channel().eventLoop();

boolean onIoLoop = ioLoop.inEventLoop();
boolean onHandlerExecutor = ctx.executor().inEventLoop();
```

Trong pipeline **không chỉ định executor riêng**, hai kết quả thường cùng là `true` khi đang ở callback của handler. Nếu handler được gán `EventExecutorGroup` riêng thì `ctx.executor()` là executor của handler, **có thể khác** `ctx.channel().eventLoop()`:

| Ngữ cảnh callback | `channel.eventLoop().inEventLoop()` | `ctx.executor().inEventLoop()` |
| --- | --- | --- |
| Handler mặc định đang chạy trên I/O EventLoop | `true` | `true` |
| Handler được offload và đang chạy trên executor riêng | Thường `false` | `true` |
| Một thread nghiệp vụ tùy ý đang đọc hai thuộc tính | Thường `false` | Thường `false` |

Bảng chỉ minh họa các trường hợp thông dụng. Không nên dựa trên tên thread để nhận biết thực thi đúng chỗ; hãy kiểm tra executor thực tế và thiết kế ranh giới truy cập trạng thái.

## 4. Vòng đời Channel và thời điểm chạy handler

Với một TCP connection sau khi được chấp nhận, các mốc thường gặp:

```mermaid
sequenceDiagram
    participant B as Boss EventLoop
    participant W as Worker EventLoop
    participant C as Child Channel
    participant P as Child Pipeline
    B->>C: accept tạo child Channel
    B->>W: đăng ký child Channel
    W->>P: channelRegistered
    W->>P: channelActive (khi kết nối active)
    loop Mỗi lượt dữ liệu
        W->>P: channelRead(message)
        W->>P: channelReadComplete
        P->>W: write / flush (nếu có phản hồi)
    end
    W->>P: channelInactive (khi kết nối inactive)
    W->>P: channelUnregistered (sau deregistration)
```

Đây là **thứ tự khái quát** khi handler sử dụng EventLoop mặc định; chi tiết có thể phụ thuộc transport, TLS, việc gán executor và thao tác đóng. Không nên dùng một callback nhất định làm bảo đảm rằng peer đã đọc dữ liệu ghi ở lượt trước.

Các mốc đáng nhớ:

- `ChannelInitializer.initChannel(...)` tạo pipeline cho Channel; phần cài đặt khởi tạo không phải nơi thực hiện I/O blocking.
- `channelRegistered` nghĩa là Channel đã được đăng ký với EventLoop; **chưa đồng nghĩa** kết nối TCP đã active.
- `channelActive` báo Channel đã chuyển sang trạng thái active; với TCP client có thể xảy ra sau khi kết nối thành công, với accepted child sau khi được khởi tạo/đăng ký.
- `channelRead` nhận đối tượng message (thường là `ByteBuf` hoặc message đã decode), không bảo đảm một callback tương ứng một TCP packet hay một thông điệp ứng dụng.
- `channelReadComplete` báo hoàn tất một đợt đọc, không có nghĩa bên gửi đã kết thúc frame/yêu cầu.
- `channelInactive` và `channelUnregistered` khác nhau về ý nghĩa: Channel không còn active so với không còn được đăng ký trên EventLoop.

Nếu handler dài và blocking ở `channelRead`, EventLoop trì hoãn không chỉ những sự kiện đọc khác mà cả write completion, task được lập lịch và timer của các Channel khác chia sẻ EventLoop.

## 5. Ví dụ TCP server: quan sát EventLoop của từng Channel

Chương trình sau dùng **Netty 4.x**, chỉ khởi động trên `127.0.0.1:9001` để thực hành. Nó nhận các dòng văn bản kết thúc bằng newline, phản hồi bằng `echo: <message>`, và in ra EventLoop/thread đang xử lý. Để dễ nhìn, ta dùng **hai worker EventLoop**; các client kết nối nhiều hơn số worker sẽ phải chia sẻ EventLoop.

Lưu ý: đây là ví dụ minh họa thread affinity, không phải giao thức phục vụ sản xuất. Một client bị giới hạn tối đa 4 KiB mỗi dòng bởi decoder; muốn vận hành thực tế cần thêm TLS nếu dùng mạng bên ngoài, giới hạn kết nối, timeout và giám sát.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class EventLoopScopeServer {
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
                            .addLast("framer", new LineBasedFrameDecoder(4096))
                            .addLast("decoder", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encoder", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("handler", new TraceHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9001)
                .sync()      // Chỉ chờ tại main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9001");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class TraceHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            show("ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            show("READ: " + message, ctx);

            // Chạy một tác vụ ngắn trên EventLoop của chính Channel.
            EventLoop ioLoop = ctx.channel().eventLoop();
            ioLoop.execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("echo: " + message + "\n");
                }
            });

            // Timer chạy trên cùng EventLoop khi đến lượt.
            ioLoop.schedule(() -> show("TIMER", ctx),
                200, TimeUnit.MILLISECONDS);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }

        private static void show(
                String event, ChannelHandlerContext ctx) {
            EventLoop ioLoop = ctx.channel().eventLoop();
            System.out.printf(
                "%-15s channel=%s, thread=%s, onIoLoop=%s%n",
                event,
                ctx.channel().id().asShortText(),
                Thread.currentThread().getName(),
                ioLoop.inEventLoop());
        }
    }
}
```

Dùng terminal hỗ trợ TCP text client để kết nối, ví dụ trên hệ điều hành có `nc`:

```bash
nc 127.0.0.1 9001
hello
another line
```

Mỗi dòng gõ rồi Enter tạo một frame. Server phản hồi `echo: hello` và `echo: another line` (client TCP có thể hiển thị thêm echo cục bộ tùy chương trình). Mở nhiều terminal client và quan sát tên thread: nhiều Channel có thể có **cùng tên worker thread**. Với chỉ hai worker EventLoop, không nên kỳ vọng mỗi client sẽ có một thread riêng.

**Những gì ví dụ chứng minh:**

- `channelActive` và `channelRead0` dùng EventLoop đã đăng ký cho Channel khi không có `EventExecutorGroup` riêng.
- `eventLoop.execute(...)` đặt công việc ngắn vào executor của Channel. Việc gọi `execute` **không tạo thread mới** và không làm nhiệm vụ được chạy song song với các callback khác trên cùng EventLoop.
- `eventLoop.schedule(...)` cũng sử dụng EventLoop; timer chỉ chạy khi EventLoop có thời gian phục vụ, nên trễ thực tế có thể lớn hơn 200 ms nếu EventLoop bận.
- `SimpleChannelInboundHandler<String>` nhận message đã giải mã thành String. Ở đây không phải tự quản lý `ByteBuf`; với handler trực tiếp nhận `ByteBuf`, quy tắc reference counting và ownership sẽ quan trọng hơn.
- `.sync()` chỉ được dùng ở **luồng main** để khởi động và chờ server đóng. Không đưa `sync()` vào `channelRead0` hoặc callback EventLoop.

**Điểm tinh tế về thứ tự:** Trong ví dụ, phản hồi được đưa vào task queue bằng `ioLoop.execute`. Cách này nhằm minh họa cơ chế queue, không có lợi ích rõ ràng cho một phép ghi echo ngắn vốn đã đang ở EventLoop. Trong ứng dụng thực tế, có thể gọi trực tiếp `ctx.writeAndFlush("echo: " + message + "\n")`. Đừng suy luận rằng việc đặt task luôn bảo đảm thứ tự tuyệt đối giữa những callback, các task do thread khác gửi và timer.

## 6. Lời gọi từ thread khác tới Channel đi qua đâu?

Trong thực tế, dữ liệu đến không phải nguồn duy nhất tạo việc. Một tác vụ nghiệp vụ hoặc callback của dịch vụ khác cũng có thể muốn gửi dữ liệu qua Channel. Netty cung cấp API bất đồng bộ cho Channel, và khi thao tác cần thực hiện trên đúng executor, framework có thể **chuyển thực thi qua hàng đợi executor liên quan**.

Ví dụ minh họa từ một thread ngoài EventLoop:

```java
// "ctx" là ChannelHandlerContext đang còn hiệu lực.
// Đoạn code này chạy trên một thread nghiệp vụ.
String reply = "completed\n";

ctx.channel().eventLoop().execute(() -> {
    if (ctx.channel().isActive()) {
        ctx.writeAndFlush(reply);
    }
});
```

Với `String` bất biến, giá trị trả lời có thể được truyền qua ranh giới thread an toàn trong ví dụ này. Nếu truyền một `ByteBuf`, phải xác định **ai còn sở hữu buffer, có cần `retain()` hoặc copy và khi nào `release()`**. Không giữ một reference tới buffer inbound đã được handler tự giải phóng rồi đọc nó trong một task chạy sau đó.

### 6.1. API thread-safe không biến code tự viết thành thread-safe

Có thể gọi nhiều thao tác Channel như `writeAndFlush(...)` từ các thread khác nhau theo cơ chế của Netty, nhưng điều đó **không** bảo đảm trạng thái mutable do ứng dụng tự tạo được bảo vệ, hoặc các phép ghi phát sinh đồng thời từ nhiều thread sẽ đúng thứ tự giao thức mong muốn.

Giả sử hai thread cùng gửi frame A và B. Thứ tự thực tế mà các tác vụ được đưa vào executor có thể khác kỳ vọng của nghiệp vụ nếu ứng dụng không tự tuần tự hóa nguồn lệnh. Giao thức cần thứ tự phải có cơ chế sequencing/queue phù hợp tại một điểm sở hữu duy nhất.

Nếu biến `nextSequence` được đọc/ghi ở nhiều thread, không thể dựa vào “đây là trạng thái của Channel” để bỏ qua đồng bộ hóa. Cách đơn giản là đưa **mọi cập nhật của biến này** về cùng EventLoop:

```java
// Chỉ cập nhật sessionState trong tác vụ chạy trên ioLoop.
ioLoop.execute(() -> {
    sessionState.nextSequence++;
    // Sử dụng trạng thái được sở hữu bởi ioLoop tại đây.
});
```

Ví dụ giả định `ioLoop` là EventLoop của Channel và `sessionState` là trạng thái riêng được tạo từ trước. Trạng thái dùng chung giữa nhiều Channel/handler cần thiết kế sở hữu hoặc đồng bộ hóa phù hợp.

### 6.2. Future và callback completion

`Channel.writeAndFlush(...)` trả về `ChannelFuture`. Future báo **kết quả thao tác bất đồng bộ trong Netty**, không cam kết remote application đã đọc hay xử lý dữ liệu. Muốn biết nghiệp vụ hoàn tất ở đầu bên kia cần cơ chế xác nhận ở giao thức ứng dụng.

```java
ctx.writeAndFlush("response\n").addListener(future -> {
    if (!future.isSuccess()) {
        Throwable error = future.cause();
        System.err.println("Write failed: " + error);
        future.channel().close();
    }
});
```

Listener thường được thông báo qua executor gắn với Future/Channel; đừng mặc định mọi listener của mọi thư viện bên ngoài sẽ được chạy đúng trên Channel EventLoop. Kiểm tra ngữ cảnh thực thi khi callback cập nhật state dùng chung.

**Không gọi `future.sync()` hoặc `future.await()` từ EventLoop để chờ chính một thao tác cần EventLoop hoàn tất.** Điều đó có thể gây deadlock hoặc kích hoạt cơ chế phát hiện blocking của Netty. Thay vào đó, dùng listener hoặc tiếp tục công việc theo sự kiện.

## 7. Ranh giới quan trọng: executor riêng cho một handler

Mặc định, handler thuộc pipeline của Channel chạy trên executor của pipeline context gắn với I/O EventLoop. Netty cũng cho phép đăng ký handler với một `EventExecutorGroup` khác:

```java
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

// Tạo khi khởi động server; tái sử dụng giữa các Channel.
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(4);

// Bên trong ChannelInitializer.initChannel(SocketChannel ch):
ch.pipeline()
    .addLast("framer", new LineBasedFrameDecoder(4096))
    .addLast("decoder", new StringDecoder(
        StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(
        StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BusinessHandler());

// Khi dừng server, shutdown businessGroup một cách có kiểm soát.
```

Đoạn mã mô tả một phần pipeline; các class/import liên quan đến `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `BusinessHandler` và `StandardCharsets` cần được định nghĩa/nhập khẩu như ở ví dụ hoàn chỉnh.

Khi sự kiện inbound đi qua các handler decode rồi tới `business`, Netty có thể chuyển việc sang executor mà `businessGroup` cấp cho context đó. Như vậy, logic trong `BusinessHandler` chạy ở **executor của handler**, thường khác thread I/O của Channel. Đây là một trường hợp quan trọng phải phân biệt:

```text
     Channel I/O EventLoop
                │
           framer/decoder
                │
       chuyển ranh giới thread
                ▼
    businessGroup EventExecutor
                │
       BusinessHandler callback
                │
       outbound/ghi qua pipeline
                ▼
     Channel I/O EventLoop
       khi cần thực thi I/O
```

**Lợi ích:** Giúp những công việc của business handler không chiếm trực tiếp I/O EventLoop. Các EventExecutor trong group có thể phục vụ nhiều handler/Channel, nên vẫn phải quản lý thời lượng và lượng công việc.

**Giới hạn và trade-off:**

- Tách executor **không làm thao tác blocking trở thành non-blocking**. Nó chỉ chuyển việc chờ sang tài nguyên thực thi khác.
- Nếu handler block lâu, worker thread của `businessGroup` sẽ bị giữ và những handler dùng chung executor đó bị chậm.
- Hàng đợi công việc tăng nhanh có thể gây tăng độ trễ và bộ nhớ; đừng tạo các hàng đợi hoặc phép song song hóa không giới hạn.
- Sự kiện được tuần tự hóa trong executor của cùng handler context theo thiết kế mặc định, nhưng **không đồng nghĩa** mọi handler trong pipeline hay mọi Channel dùng cùng một thread.
- Nếu tự thực hiện các lệnh bất đồng bộ độc lập và kết quả có thể hoàn thành khác thứ tự, phải khôi phục thứ tự ở tầng nghiệp vụ nếu giao thức yêu cầu.
- Khi server shutdown, phải quản lý vòng đời của `businessGroup` cùng boss/worker groups; ví dụ `businessGroup.shutdownGracefully()` khi ngừng nhận và xử lý việc mới.

Với đoạn code chạy bên trong `BusinessHandler.channelRead0` đã được offload, giá trị `ctx.executor().inEventLoop()` có thể là `true` (đang ở đúng executor của handler) còn `ctx.channel().eventLoop().inEventLoop()` thường là `false`. Tên hàm `inEventLoop()` vì vậy phải được hiểu theo **executor đang được kiểm tra**.

### 7.1. Cách chọn nơi xử lý việc lâu

| Công việc | Vị trí phù hợp | Lý do |
| --- | --- | --- |
| Decode frame nhỏ, cập nhật trạng thái kết nối nhẹ | EventLoop/pipeline mặc định | Thực thi ngắn, giữ luồng đọc/ghi phản hồi nhanh |
| Kiểm tra header, routing đơn giản, xử lý giá trị nhỏ | Thường ngay trên EventLoop | Ít chi phí chuyển thread; phải đo khi tải tăng |
| Gọi JDBC/JPA blocking, truy cập file blocking, API legacy lâu | Executor nghiệp vụ có giới hạn hoặc thay bằng API non-blocking | Tránh chiếm EventLoop và kiểm soát concurrency |
| Mã hóa/tính toán CPU lớn trên payload lớn | Pool CPU có giới hạn hoặc thiết kế tách worker | Ngăn một Channel chiếm EventLoop quá lâu |
| Ghi Channel sau khi nhận kết quả từ pool ngoài | Channel API bất đồng bộ / chuyển về EventLoop khi đụng state | Giữ ranh giới ownership và thứ tự nghiệp vụ |
| Timer ngắn, timeout, heartbeat nhẹ | `eventLoop.schedule(...)` hoặc handler timeout của Netty | Timer không cần một thread chờ riêng; callback phải nhanh |
| Heartbeat/scan lớn trên toàn bộ kết nối | Thiết kế phân tán tải và giới hạn mỗi lượt | Không quét/duyệt nặng toàn bộ Channel trên một EventLoop |

Không có một ngưỡng thời gian cố định áp dụng cho tất cả handler. Độ trễ cho phép, tốc độ request, kích thước payload và số Channel trên mỗi EventLoop quyết định ngân sách xử lý phù hợp.

## 8. Vì sao tuyệt đối tránh chặn EventLoop?

Giả sử EventLoop 1 đang quản lý 3.000 kết nối, trong đó Channel A gọi một phương thức blocking và đợi **500 ms** ngay trong `channelRead()`:

```mermaid
sequenceDiagram
    participant A as Channel A
    participant E as EventLoop 1
    participant B as Channel B
    participant T as Timer C
    A->>E: channelRead (bắt đầu công việc blocking)
    Note over E: Chặn 500 ms
    B-->>E: Có dữ liệu cần đọc (phải chờ)
    T-->>E: Timer đến hạn (phải chờ)
    E->>A: Blocking call trả về
    E->>B: Xử lý đọc khi được phục vụ
    E->>T: Thực thi timer bị trễ
```

Kết quả có thể xuất hiện đồng thời ở nhiều chỉ số: tăng latency p95/p99, xử lý heartbeat trễ, timeouts không chính xác thời điểm, write/flush chậm, task queue dài và mất khả năng đáp ứng của nhiều Channel cùng EventLoop. Bản thân Channel B không gọi phương thức blocking, nhưng vẫn chịu ảnh hưởng do chia sẻ tài nguyên thực thi.

Những ví dụ cần tránh **trên I/O EventLoop**:

```java
Thread.sleep(500);              // Chặn thread.
someFuture.get();               // Đợi đồng bộ kết quả.
legacyJdbcCall();               // Có thể chờ database.
Files.readAllBytes(largePath);  // I/O file đồng bộ.
heavyCompression(payload);      // CPU dài, chiếm EventLoop.
ctx.writeAndFlush(data).sync(); // Đợi future trên EventLoop.
```

Ở đây `someFuture`, `legacyJdbcCall`, `largePath`, `heavyCompression` và `data` chỉ là tên minh họa, không phải chương trình độc lập. Đừng suy luận rằng đưa những lời gọi này vào `execute(...)` của **cùng** EventLoop sẽ giải quyết vấn đề: chúng vẫn chạy trên chính EventLoop đó.

### 8.1. Offload mà vẫn kiểm soát tải

Nếu hệ thống cần xử lý blocking, có thể chuyển việc sang executor riêng với mức concurrency và queue được kiểm soát. Ví dụ thiết kế:

```text
Netty EventLoop:
  decode/validate frame (nhanh)
       │
       ├─ kiểm tra quota / inflight limit
       │
       └─ gửi việc sang bounded business executor
                │
                └─ blocking call / tính toán tốn thời gian
                              │
                              ▼
                        completion
                              │
                 đưa kết quả về EventLoop
                              │
                   kiểm tra Channel active
                              │
                     writeAndFlush
```

Hãy định nghĩa rõ **giới hạn việc đang chạy**, **giới hạn việc đang xếp hàng**, **timeout**, **hủy khi Channel đóng**, và **cách khôi phục thứ tự message** (nếu cần). Tách một blocking task sang pool không giải quyết cạn tài nguyên nếu server tiếp tục chấp nhận task vô hạn.

Nếu ứng dụng muốn dùng `DefaultEventExecutorGroup`, cần nhớ executor đó vẫn có giới hạn số thread; thiết kế backpressure/quota ở tầng nhận dữ liệu là phần không thể thiếu. Nếu chọn một executor riêng dùng `CompletableFuture`, mọi cập nhật session state nên quy tụ về đúng executor sở hữu state, hoặc có đồng bộ hóa rõ ràng.

## 9. EventLoop, trạng thái Channel và tính an toàn luồng

### 9.1. Trạng thái riêng của Channel

Một handler mới cho **mỗi Channel** có thể lưu trạng thái giải mã hoặc biến đếm riêng:

```java
final class CounterHandler
        extends SimpleChannelInboundHandler<String> {
    private long messagesSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        messagesSeen++; // An toàn khi handler chỉ được truy cập tuần tự
                        // trên cùng executor và mỗi Channel có instance riêng.
        ctx.writeAndFlush("count=" + messagesSeen + "\n");
    }
}
```

Trong `ChannelInitializer`, dùng `new CounterHandler()` cho mỗi pipeline. Nếu tất cả callback/đọc ghi `messagesSeen` chỉ diễn ra trên **một EventExecutor**, không có truy cập đồng thời tới biến đó, nên không cần khóa chỉ để bảo vệ lần tăng đếm trên cùng handler.

Nhưng một biến đếm trong handler dùng chung toàn server có thể bị nhiều EventLoop truy cập đồng thời. Ví dụ một handler đánh dấu `@ChannelHandler.Sharable` để dùng lại trên nhiều Channel cần được thiết kế thread-safe nếu giữ trạng thái chung. `@Sharable` là tuyên bố về khả năng dùng chung handler, **không tự làm state trở nên an toàn**.

Một lựa chọn khác để lưu dữ liệu theo kết nối là `Channel.attr(AttributeKey<T>)`. Dữ liệu gắn vào Channel sẽ có phạm vi riêng, nhưng điều đó **không tự đồng bộ hóa các thao tác nhiều bước trên giá trị mutable** nếu được truy cập từ nhiều thread.

### 9.2. Không dùng ThreadLocal thay Channel state

Một EventLoop thread có thể phục vụ nhiều Channel; do đó `ThreadLocal` chứa dữ liệu “client hiện tại” có thể bị dùng nhầm giữa nhiều Channel cùng thread nếu không quản lý chính xác. Đối với trạng thái của một session, ưu tiên state thuộc handler của Channel hoặc `Channel.attr(...)` thay vì giả định một thread đồng nghĩa một kết nối.

### 9.3. Cẩn thận với ByteBuf và callback chạy sau

Xem tình huống handler `SimpleChannelInboundHandler<ByteBuf>` nhận một `ByteBuf` inbound. Mặc định handler này tự giải phóng reference khi kết thúc `channelRead0`. Nếu capture buffer rồi dùng trong `eventLoop.execute(...)` hoặc executor khác **sau khi callback trả về**, đó là use-after-release trừ khi đã xử lý ownership đúng.

Các cách an toàn cần cân nhắc:

1. **Xử lý byte ngay trong callback** rồi chỉ chuyển kiểu dữ liệu độc lập (như một `String`/mảng byte mới được copy hợp lệ) cho công việc sau.
2. Nếu cần giữ buffer, **`retain()` trước khi callback hoàn tất** và **`release()` đúng một lần cho reference được giữ** khi tác vụ sau dùng xong, kể cả khi lỗi/hủy.
3. Khi gửi `ByteBuf` ra outbound, xác định rõ buffer đã được chuyển quyền sở hữu cho pipeline hay ứng dụng vẫn chịu trách nhiệm; không giải phóng trước khi Netty dùng xong.
4. Hạn chế đưa buffer mutable cho nhiều thread. Reference counting quản lý vòng đời vùng nhớ, **không tự bảo đảm dữ liệu trong buffer được truy cập đồng thời an toàn**.

Đây là ví dụ lý do kiến trúc EventLoop luôn gắn với **ByteBuf ownership** và **reference counting** trong kiến thức Netty.

## 10. Backpressure và fairness giữa các Channel

EventLoop nhanh chỉ khi công việc nó được giao ngắn và lượng công việc có thể kiểm soát. Một Channel gửi quá nhiều dữ liệu có thể chiếm CPU qua decode/handler, tạo nhiều outbound messages hoặc khiến write buffer tăng. Khi ấy cần kiểm soát cả inbound và outbound:

- **Outbound:** dùng `Channel.isWritable()` và sự kiện `channelWritabilityChanged()` để quan sát áp lực write buffer; đặt `WriteBufferWaterMark` phù hợp và tạm giảm nguồn tạo dữ liệu. `isWritable()` phản ánh khả năng ghi theo ngưỡng buffer của Netty, không cam kết socket đã gửi hết hoặc peer đang xử lý kịp.
- **Inbound:** `ChannelConfig.setAutoRead(false)` có thể tạm ngừng đọc tự động; gọi `channel.read()` hoặc bật lại `autoRead` khi sẵn sàng. Việc dừng đọc không hủy mọi dữ liệu đang di chuyển từ peer; vẫn cần tính đến kernel/socket buffers và giới hạn ứng dụng.
- **Task queues:** không đẩy hàng triệu `Runnable` vào `eventLoop.execute(...)` rồi chờ EventLoop tự điều tiết. Đặt giới hạn inflight, tốc độ nhận, dung lượng queue và chính sách từ chối.
- **Tác vụ định kỳ:** tránh chạy quét/báo cáo lớn trong một callback timer trên EventLoop; chia nhỏ hoặc chuyển phần nặng sang nơi khác.

```text
Không giới hạn:
Inbound messages → long handler → EventLoop queue tăng → latency tăng
                                      │
                                     timer trễ
                                      │
                             nhiều Channel ảnh hưởng

Có điều tiết:
Inbound / quota → handler ngắn → bounded work → kết quả/ghi có kiểm soát
```

**Fairness** không có nghĩa mỗi Channel được hứa một lát cắt CPU bằng nhau. Trong ứng dụng, cần làm handler ngắn và tránh nguồn dữ liệu một Channel tạo quá nhiều task/flush; đồng thời đo và giới hạn tải, vì EventLoop không thể tự sửa logic nghiệp vụ blocking.

## 11. Quan sát, chẩn đoán và kiểm thử phạm vi thực thi

Khi cần kiểm tra hệ thống có đang dùng EventLoop đúng mục đích, hãy phân biệt triệu chứng và nguyên nhân:

| Hiện tượng | Khả năng cần điều tra | Cách kiểm tra |
| --- | --- | --- |
| Nhiều kết nối trễ cùng lúc, CPU của một worker cao | Một handler nặng/loop xử lý lâu | Thread dump, profiling theo EventLoop thread, đo thời gian handler |
| Nhiều request chờ dù CPU thấp | Blocking call/JDBC/Future chờ trên EventLoop hoặc pool đang cạn | Thread dump, metrics executor, độ dài queue và số request inflight |
| Timer/heartbeat bị trễ | EventLoop đang bị chiếm bởi callback hoặc task queue dài | Ghi log thời gian thực thi timer, đo event loop lag |
| Bộ nhớ tăng khi downstream chậm | Outbound buffer/queue hoặc inbound aggregation tích lũy | ByteBuf leak detection, write buffer, queue, số kết nối |
| Message xuất hiện sai thứ tự | Nhiều thread tự gửi, offload song song hoặc xử lý bất đồng bộ | Log sequence per Channel, kiểm tra điểm tuần tự hóa |
| Bị race dù “mỗi Channel một EventLoop” | Shared handler/global state hoặc thread ngoài EventLoop | Kiểm tra `@Sharable`, `Channel.attr`, `ctx.executor()` và callback ngoài |

### 11.1. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm thử logic pipeline mà không cần mở socket thật:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

EmbeddedChannel channel = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new CounterHandler()
);

channel.writeInbound("first");
channel.runPendingTasks();

Object outbound = channel.readOutbound();
// Kiểm tra outbound (ở đây là ByteBuf do StringEncoder tạo).
// Khi dùng ByteBuf, test phải giải phóng reference sau khi kiểm tra.

channel.finishAndReleaseAll();
```

Đoạn mã chỉ minh họa hướng kiểm tra, chưa có các assertion cụ thể. `EmbeddedChannel` có executor mô phỏng để điều khiển tác vụ chờ và scheduled tasks; `runPendingTasks()`, `runScheduledPendingTasks()` giúp kiểm tra các callback được lên lịch. Khi thử code có `DefaultEventExecutorGroup` hoặc external thread, phải quản lý thêm vòng đời và phối hợp executor tương ứng; test EmbeddedChannel đơn lẻ không thay thế kiểm thử race, tải, TLS hay I/O socket thật.

Từ ví dụ này có thể xây test assert message thứ nhất trả `count=1` và message thứ hai trả `count=2`, đồng thời xác minh handler phản hồi đúng thứ tự. Hãy nhớ giải phóng outbound `ByteBuf` trong test để tránh kết luận sai về leak.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Mỗi Channel có một thread riêng” | Nhiều Channel thường được đăng ký vào cùng một EventLoop thread |
| “Một EventLoop chỉ chạy I/O” | EventLoop còn thực thi task, timer và các việc liên quan đến Channel |
| “Thêm `execute()` là đã đưa việc nặng sang thread khác” | `channel.eventLoop().execute` vẫn chạy trên chính EventLoop của Channel |
| “Mọi ChannelHandler luôn chạy trên Channel EventLoop” | Handler được gán `EventExecutorGroup` riêng sẽ chạy trên executor của handler |
| “Số EventLoop tăng theo số client” | Số EventLoop do cấu hình group/transport quyết định, không tự thêm một thread mỗi client |
| “Một Channel luôn có một EventLoop từ lúc tạo object” | Trước khi đăng ký, Channel có thể chưa có EventLoop hợp lệ |
| “Single-threaded EventLoop bảo vệ mọi biến state” | Chỉ an toàn với state được truy cập tuần tự từ cùng executor; shared state/outside-thread phải xử lý riêng |
| “Future hoàn tất nghĩa là peer đã xử lý message” | Future I/O báo kết quả thao tác ở tầng Netty; ACK nghiệp vụ là việc khác |
| “Timer 200 ms chắc chắn chạy chính xác sau 200 ms” | EventLoop bận có thể khiến timer trễ |
| “Thêm nhiều worker luôn tăng throughput” | Phụ thuộc CPU, tải I/O, handler, contention, số connection và backlog; cần đo |

## 13. Bài tập thực hành

1. **Quan sát mapping:** Chạy `EventLoopScopeServer` với hai worker EventLoop, mở sáu TCP client. Ghi lại `channelId` và thread name từ mỗi sự kiện `ACTIVE`/`READ`. Có bao nhiêu Channel trên cùng một thread? Cùng Channel có đổi thread trong quá trình hoạt động bình thường không?
2. **Chứng minh tác hại của blocking:** Trên môi trường thử nghiệm, thêm `Thread.sleep(500)` vào `channelRead0` của một Channel. Gửi message từ những client dùng chung worker; đo độ trễ trước và sau. Khôi phục code không blocking khi kết thúc thí nghiệm.
3. **Phân biệt hai executor:** Đăng ký handler nghiệp vụ với `DefaultEventExecutorGroup`, in ra kết quả của `ctx.executor().inEventLoop()` và `ctx.channel().eventLoop().inEventLoop()` ngay trong handler. Giải thích vì sao hai giá trị có thể khác nhau.
4. **Điều khiển timer:** Lập lịch hai task `schedule(...)` cùng EventLoop, sau đó tạo handler có công việc CPU dài. Quan sát thời điểm timer chạy thực tế. Rút ra nguyên tắc khi làm heartbeat/timeout.
5. **Bảo vệ ByteBuf:** Thay `StringDecoder` bằng handler nhận `ByteBuf`. Thiết kế một tác vụ xử lý sau callback và ghi rõ ai `retain()`, ai `release()` trong cả đường thành công, lỗi, hủy; chạy test với `EmbeddedChannel` để kiểm tra.
6. **Thiết kế backpressure:** Cho một client gửi rất nhanh trong khi phía xử lý phải gọi API blocking. Vẽ hai hàng đợi: inbound/điều tiết Channel và bounded business executor; xác định ngưỡng từ chối, đo event loop lag và chọn cách giữ thứ tự phản hồi.

Tự kiểm tra cuối bài: **EventLoop của Channel trả lời “ai chịu trách nhiệm phục vụ I/O của Channel này?”, còn `ctx.executor()` trả lời “callback của handler cụ thể này được chạy trên executor nào?”**. Với pipeline mặc định, câu trả lời thường cùng một EventLoop; khi offload, chúng có thể khác nhau. Phân biệt rõ hai phạm vi thực thi là nền tảng để vừa giữ tính tuần tự của Channel, vừa tránh chặn EventLoop.

## Tài liệu tham khảo

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [EventLoop — Netty API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [EventLoopGroup — Netty API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html)
- [ChannelHandlerContext — Netty API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [ChannelPipeline — Netty API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [DefaultEventExecutorGroup — Netty API](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultEventExecutorGroup.html)
- [Netty Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
