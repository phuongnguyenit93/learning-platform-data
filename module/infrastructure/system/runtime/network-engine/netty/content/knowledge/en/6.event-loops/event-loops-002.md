# Gắn Channel với EventLoop và ý nghĩa đối với thứ tự xử lý

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server bất đồng bộ với Netty, sử dụng `Channel`, `EventLoop`, pipeline handler, codec và transport TCP/UDP; đồng thời quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Một câu hỏi then chốt của chương **EventLoop** là: **khi nhiều kết nối cùng hoạt động, callback của một Channel chạy trên thread nào và thứ tự xử lý được bảo đảm đến đâu?**

Netty tổ chức I/O theo mô hình **gắn (register) mỗi Channel vào một EventLoop**. Trong NIO transport phổ biến, một EventLoop xử lý sự kiện của nhiều Channel, nhưng các callback được thực thi theo từng lượt trên thread của EventLoop. Mô hình này giúp giảm nhu cầu tạo thread cho từng kết nối và đơn giản hóa việc quản lý trạng thái riêng của Channel. Đổi lại, ứng dụng phải phân biệt cẩn thận **thứ tự trong một Channel**, **thứ tự giữa nhiều Channel**, và **thứ tự sau khi xử lý bất đồng bộ ở hệ thống khác**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải quan hệ giữa `EventLoopGroup`, `EventLoop`, `Channel` và `ChannelPipeline` trong Netty.
2. Giải thích quá trình đăng ký Channel vào EventLoop và các callback `channelRegistered`, `channelActive`, `channelUnregistered`.
3. Phân biệt bảo đảm xử lý tuần tự trên một EventLoop với thứ tự byte của TCP và thứ tự hoàn thành nghiệp vụ.
4. Nhận ra vì sao hai Channel không có thứ tự tổng thể, kể cả khi chúng cùng được xử lý bởi một EventLoop.
5. Dùng `channel.eventLoop().execute(...)` hoặc `ctx.executor().execute(...)` đúng ngữ cảnh, xử lý trạng thái riêng Channel an toàn.
6. Biết khi nào việc chuyển handler sang `EventExecutorGroup` hoặc chạy `CompletableFuture` có thể làm thay đổi thứ tự kết quả.
7. Xây dựng và quan sát một demo TCP có nhiều client, bảo toàn thứ tự message trong từng kết nối mà không chặn EventLoop.
8. Thiết kế test cho sequence, close, write failure và backpressure bằng `EmbeddedChannel` kết hợp integration test.

## 2. EventLoop là gì và Channel được gắn vào đâu?

Trong Netty, `EventLoop` là bộ thực thi sự kiện I/O và tác vụ. `EventLoopGroup` quản lý một tập EventLoop và chọn EventLoop thích hợp khi Channel được đăng ký. Với `NioEventLoopGroup`, mỗi `NioEventLoop` sử dụng cơ chế Java NIO `Selector` để theo dõi các Channel đã đăng ký.

Hình dung mô hình sau:

```mermaid
flowchart TB
    B["ServerBootstrap"]
    Boss["boss NioEventLoopGroup"]
    Worker["worker NioEventLoopGroup"]
    Listen["NioServerSocketChannel<br/>TCP listener"]
    E1["NioEventLoop #1<br/>một thread"]
    E2["NioEventLoop #2<br/>một thread"]
    A["NioSocketChannel A<br/>pipeline A"]
    C["NioSocketChannel C<br/>pipeline C"]
    D["NioSocketChannel B<br/>pipeline B"]
    B --> Boss --> Listen
    B --> Worker
    Listen -. "accept child" .-> A
    Listen -. "accept child" .-> C
    Listen -. "accept child" .-> D
    Worker --> E1
    Worker --> E2
    E1 --> A
    E1 --> C
    E2 --> D
```

Sơ đồ chỉ là **một cách phân bố có thể xảy ra**. Netty không hứa Channel A và C luôn ở cùng EventLoop; việc chọn EventLoop do cấu hình nhóm và hiện thực thực tế quyết định.

Ba quan hệ cần nhớ:

- **Mỗi Channel đã đăng ký có một EventLoop hiện tại.** Trong một lần đăng ký thông thường, callback I/O của Channel gắn với EventLoop đó. Việc đổi EventLoop không phải hành động tùy tiện giữa hai callback: cần quy trình hủy đăng ký/đăng ký lại phù hợp và phụ thuộc transport.
- **Một EventLoop có thể phục vụ nhiều Channel.** Số TCP connection thường lớn hơn số EventLoop thread.
- **Mỗi Channel có pipeline riêng**, nhưng callback handler trên nhiều Channel có thể chạy trên cùng thread nếu các Channel cùng EventLoop.

Vì thế, “một Channel có EventLoop” **không có nghĩa** “một Channel có một thread chuyên dụng”; cũng không có nghĩa các callback từ mọi pipeline trong ứng dụng đều chạy trên một thread duy nhất.

## 3. Quá trình register Channel với EventLoop

Một TCP server thường bắt đầu từ cấu hình:

```java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

ServerBootstrap server = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyConnectionHandler());
        }
    });
```

`MyConnectionHandler` ở đây là tên lớp handler minh họa, cần được hiện thực trong ứng dụng.

Các bước khái niệm của vòng đời:

1. Netty tạo listening `Channel` và khởi tạo pipeline.
2. `ServerBootstrap` đăng ký listener vào một EventLoop của **boss group**.
3. Sau khi bind thành công, listener trở thành active; EventLoop của nó sẵn sàng xử lý sự kiện accept.
4. Mỗi khi accept một client, Netty tạo **child `NioSocketChannel`** riêng và đăng ký child vào một EventLoop của **worker group**.
5. Handler trong pipeline child nhận sự kiện vòng đời và dữ liệu của kết nối đó qua EventLoop đã gắn.
6. Khi hủy đăng ký/đóng, Netty phát các sự kiện thích hợp như `channelInactive` và `channelUnregistered`.

```text
Tạo Channel
    |
    v
register vào EventLoop
    |  -> channelRegistered(...)
    v
bind/listen hoặc connect/accept thành công
    |  -> channelActive(...)
    v
channelRead(...), channelReadComplete(...), các sự kiện write/flush
    |
    v
ngừng active / đóng
    |  -> channelInactive(...) khi chuyển khỏi trạng thái active
    v
deregister khỏi EventLoop
       -> channelUnregistered(...)
```

Đây là **dòng sự kiện thường gặp**, không phải một hợp đồng rằng mọi thao tác thành công hay mỗi callback chỉ xuất hiện đúng một lần trong mọi trường hợp. Ví dụ một connect thất bại có thể chưa từng phát `channelActive`; việc deregister/re-register có thể làm vòng đời khác với close hoàn toàn.

### `channelRegistered` không giống `channelActive`

| Callback hoặc trạng thái | Cho biết điều gì? | Không được suy ra |
|---|---|---|
| `channelRegistered(ctx)` | Channel đã được đăng ký với một EventLoop | TCP đã kết nối thành công |
| `channelActive(ctx)` | Channel đã active theo định nghĩa của transport | Peer đã đọc hoặc xử lý dữ liệu |
| `channelInactive(ctx)` | Channel không còn active | Mọi dữ liệu nghiệp vụ đã được xác nhận |
| `channelUnregistered(ctx)` | Channel không còn đăng ký với EventLoop | Mọi callback/tác vụ ứng dụng đã được hủy tự động |
| `channel.isRegistered()` | Trạng thái registration tại thời điểm gọi | Channel đang writable hoặc kết nối tới peer |

Với TCP listener, `channelActive` thường đến sau bind thành công; với child TCP sau accept, khi child hoạt động. Với UDP, channel có thể active chỉ nhờ bind dù không có TCP handshake.

Để truy cập EventLoop của Channel, hãy chờ đến thời điểm Channel **đã đăng ký**; không giả định `channel.eventLoop()` hợp lệ từ lúc vừa tạo đối tượng nhưng chưa register.

## 4. Tính tuần tự của callback trên một EventLoop

Trong cấu hình NIO thông thường, một EventLoop có **một thread xử lý lần lượt** các tác vụ mà nó nhận. Điều này mang lại một tính chất thiết thực: hai callback cùng được thực thi **trên chính EventLoop đó** sẽ không đồng thời chạy trên hai thread khác nhau.

Ví dụ trong một handler có state theo kết nối:

```java
public final class CounterHandler
        extends SimpleChannelInboundHandler<String> {

    private long received; // state riêng theo Channel nếu tạo handler riêng

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        received++;
        System.out.printf("%s -> #%d %s%n",
            ctx.channel().id().asShortText(), received, message);
    }
}
```

Khi mỗi child Channel có **một `CounterHandler` instance riêng**, callback đọc vào handler của một Channel được thực thi lần lượt trên event executor của handler. Nếu handler không được offload sang executor khác, đó thường là EventLoop của Channel. Vì vậy việc cập nhật `received++` trong callback cùng EventLoop không đòi hỏi khóa riêng để chống hai callback của **cùng handler instance** thực thi đồng thời.

Nhưng lưu ý ba giới hạn:

1. **Không chia sẻ instance có state tùy tiện.** Nếu dùng cùng `CounterHandler` cho nhiều Channel, đặc biệt ở các EventLoop khác nhau, biến `received` sẽ không còn là state riêng theo kết nối và có thể xảy ra race. Muốn share phải thiết kế handler `@Sharable` phù hợp và bảo đảm đồng bộ.
2. **Không suy ra thứ tự của mọi tác vụ từ timestamp.** EventLoop còn thực thi I/O, task và scheduled task. Những callback khác nhau được lên lịch theo trạng thái và trình tự mà Netty quan sát; không có “thứ tự toàn hệ thống” tự nhiên.
3. **Rời khỏi callback là rời khỏi sự bảo vệ tuần tự đó.** Nếu handler tạo tác vụ ở thread pool khác rồi thay đổi trực tiếp `received` từ worker thread, lúc này state có thể bị truy cập đồng thời; cần chuyển kết quả về đúng event executor hoặc có cơ chế đồng bộ.

**Quy tắc thiết kế:** đặt state thuộc một TCP connection trong handler instance/attribute của Channel, và thay đổi nó trên cùng event executor theo một đường đi rõ ràng.

## 5. Ba khái niệm về thứ tự thường bị trộn lẫn

Cần tách ít nhất ba tầng:

| Tầng | Bảo đảm/đặc điểm | Giới hạn |
|---|---|---|
| **TCP byte stream** | TCP trình bày cho ứng dụng các byte theo đúng thứ tự trong từng kết nối | Không giữ ranh giới từng lần `write` hoặc message ứng dụng |
| **Callback trên một EventLoop** | Các callback/tác vụ được thực thi trên EventLoop đó không chạy đồng thời trên cùng EventLoop | Không tự bảo đảm thứ tự toàn cục giữa nhiều Channel hoặc thứ tự hoàn tất I/O ngoài |
| **Nghiệp vụ bất đồng bộ** | Ứng dụng tự định nghĩa thứ tự xử lý/commit/phản hồi | Hai future/DB call/HTTP call có thể hoàn tất ngược thứ tự bắt đầu |

Giả sử client gửi hai request theo thứ tự A rồi B **trên cùng một TCP connection**:

```text
TCP bytes:       A rồi B
Decoder frames:  frame A rồi frame B  (nếu framing đúng)
Handler calls:   onRead(A) rồi onRead(B) theo inbound pipeline tuần tự
Async work:      start task A, start task B
Completion:      task B xong trước task A (có thể)
Responses:       B trước A nếu ứng dụng ghi ngay khi từng task xong
```

Không có mâu thuẫn: TCP vẫn bảo đảm **thứ tự byte đã gửi**, còn logic bất đồng bộ của ứng dụng đã **tạo response theo thứ tự khác**.

### TCP cần framing trước khi nói đến “thứ tự message”

Một `channelRead` có thể nhận **một phần**, **một message** hoặc **nhiều message gộp** ở dạng bytes; TCP không cung cấp boundary cho message. Nếu giao thức là các dòng kết thúc bằng `\n`, hãy dùng `LineBasedFrameDecoder` trước handler. Nếu có length header, dùng `LengthFieldBasedFrameDecoder` hoặc decoder tương ứng.

Sau khi decoder phát các frame A, B theo thứ tự byte, handler tuần tự có thể gán số thứ tự A=1, B=2. Nhưng nếu **xử lý phần thân** chạy parallel, kết quả vẫn có thể hoàn thành B trước A.

## 6. EventLoop có bảo đảm thứ tự giữa hai Channel không?

**Không có bảo đảm thứ tự toàn cục mang ý nghĩa nghiệp vụ.**

Hai client A và B gửi message gần như cùng lúc:

```text
Client A ── send X ──> Channel A ──┐
                                  ├─ EventLoop #1 (có thể)
Client B ── send Y ──> Channel B ──┘

Log có thể là X rồi Y hoặc Y rồi X.
```

Trường hợp các channel trên **hai EventLoop khác nhau**, callback có thể chạy thật sự song song. Ngay cả khi cả hai ở **một EventLoop**, thứ tự socket nào được selector báo sẵn sàng và thứ tự xử lý giữa các lần poll không phải tiêu chuẩn nghiệp vụ mà ứng dụng được dựa vào.

Điều này ảnh hưởng trực tiếp tới:

- **Đánh số đơn hàng:** không dùng “request nào handler chạy trước thì giao dịch nào xảy ra trước” nếu request đến từ các client khác nhau.
- **Chat room:** nếu cần tất cả client thấy một thứ tự phát sự kiện nhất quán, phải có bộ sequencer/topic partition/log thứ tự ở tầng ứng dụng.
- **Ví điện tử/tài khoản chung:** state dùng chung cần cơ chế serialization, transaction hoặc coordination phù hợp, không trông chờ mọi Channel cùng EventLoop.
- **Log phân tán:** timestamp cục bộ, thread name và `Channel.id()` không tạo ra thứ tự nhân quả liên tiến trình. Cần correlation ID, sequence/offset hoặc protocol xác nhận.

Nếu **trật tự toàn cục** thật sự cần thiết, hãy định nghĩa rõ phạm vi (theo tài khoản, theo partition, theo phiên hay toàn bộ hệ thống) và thiết kế cơ chế ở cấp nghiệp vụ.

## 7. Gắn EventLoop với pipeline và handler executor

`ChannelPipeline` thuộc về Channel. Trong cấu hình mặc định, callback của handlers được thực thi trên EventLoop của Channel. Tuy nhiên, Netty cho phép gắn một handler vào `EventExecutorGroup` riêng:

```java
EventExecutorGroup blockingGroup = new DefaultEventExecutorGroup(4);

// Trong ChannelInitializer:
ch.pipeline().addLast(blockingGroup, "blockingHandler", new BlockingHandler());
```

Các tên `BlockingHandler` và `blockingGroup` minh họa; ứng dụng phải tự hiện thực handler, giới hạn tải, và shutdown executor group khi kết thúc.

Với handler được gắn executor riêng:

- `ctx.executor()` là **executor của context handler đó** và có thể **khác** `ctx.channel().eventLoop()`.
- Handler có thể thực thi trên thread thuộc nhóm executor, trong khi I/O Channel vẫn do EventLoop quản lý.
- Các sự kiện chuyển giữa những context dùng executor khác nhau có thể được **xếp hàng**, làm thay đổi thời điểm chúng đến handler; không được dùng suy đoán “toàn pipeline trên cùng một thread”.
- Một executor riêng không tự sửa mọi vấn đề blocking. Nếu số request vượt khả năng worker pool, **queue của executor có thể tăng**, khiến latency và bộ nhớ tăng.
- Trong cấu hình executor của Netty, thứ tự các event được enqueue tới cùng context thường được duy trì bởi cơ chế thực thi có thứ tự; điều này **không đồng nghĩa** các công việc bất đồng bộ mới do handler phát ra sẽ hoàn thành theo thứ tự request.

Hãy kiểm tra context thực thi trong handler:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("channel EventLoop thread? " +
        ctx.channel().eventLoop().inEventLoop());
    System.out.println("this handler executor thread? " +
        ctx.executor().inEventLoop());
    ctx.fireChannelRead(msg);
}
```

Nếu gọi từ callback handler bình thường, `ctx.executor().inEventLoop()` thường trả về `true`; nhưng `ctx.channel().eventLoop().inEventLoop()` có thể là `false` khi handler được offload.

**Khi thao tác state dùng chung với handler khác**, cần chọn một nơi tuần tự hóa rõ ràng: EventLoop của Channel, executor riêng nhất quán, hoặc giao thức truyền message giữa hai nơi. Tránh sửa cùng một biến từ cả handler offload và handler trên EventLoop mà không có phối hợp.

## 8. Từ thread ngoài EventLoop muốn thao tác Channel thì sao?

Netty cho phép nhiều API thao tác Channel được gọi từ thread khác; Netty sẽ điều phối công việc I/O về executor phù hợp. Tuy nhiên, **sự an toàn của lệnh `writeAndFlush` không làm state tùy ý của ứng dụng trở thành thread-safe**.

Khi cần cập nhật trạng thái riêng của Channel theo cùng thứ tự với callback I/O, có thể đặt tác vụ trên EventLoop:

```java
Channel channel = /* Channel đã registered */;
channel.eventLoop().execute(() -> {
    if (!channel.isActive()) {
        return;
    }

    // Đọc/sửa state đã quy ước chỉ sở hữu bởi EventLoop này.
    // Ví dụ: tăng sequence, kiểm tra quota, gửi một message.
    // state.sequence++;
    // channel.writeAndFlush(encodedMessage);
});
```

Ý nghĩa:

- Runnable được đưa vào queue của EventLoop và chạy trên thread của EventLoop khi được lấy ra.
- Nếu Runnable truy cập state chỉ được chỉnh sửa ở EventLoop đó, ta tránh được nhiều race về thread.
- **Không bảo đảm tác vụ sẽ chạy “ngay”**: còn tùy I/O và các tác vụ khác.
- Nếu hai thread khác nhau cùng gửi Runnable, **đừng đặt giả định về thứ tự giữa hai lần gửi đồng thời**. Chỉ khi có một quan hệ thứ tự rõ ràng của thao tác enqueue mới có cơ sở suy luận thứ tự thực thi.
- Các tác vụ `schedule(...)` có thể xen vào cùng I/O/task; deadline là thời điểm sớm nhất phù hợp để chạy, **không phải cam kết chính xác tuyệt đối**.

Đặc biệt, tránh xây logic nghiệp vụ dựa trên `Thread.currentThread().getName()`. Dùng `channel.eventLoop().inEventLoop()` / `ctx.executor().inEventLoop()` để kiểm tra context, vì tên thread chỉ phục vụ logging.

## 9. Demo hoàn chỉnh: hai client, thứ tự riêng cho từng Channel

Ví dụ sau minh họa:

1. TCP server dùng `NioServerSocketChannel`, boss group một EventLoop và worker group hai EventLoop.
2. Mỗi accepted child có pipeline riêng và một `SequenceHandler` riêng.
3. Hai TCP client gửi mỗi người hai dòng.
4. Trong **từng child Channel**, handler đánh số message theo thứ tự decoder đọc được.
5. Hai client có thể có log xen kẽ khác nhau mà không làm sai thứ tự **nội bộ mỗi kết nối**.

Đây là mã Java dành cho API **Netty 4.1.x**. Tạo file `EventLoopAffinityDemo.java` trong dự án đã khai báo dependency Netty phù hợp:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class EventLoopAffinityDemo {
    private EventLoopAffinityDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        EventLoopGroup clients = new NioEventLoopGroup(2);

        Channel listener = null;
        Channel clientA = null;
        Channel clientB = null;
        CountDownLatch received = new CountDownLatch(4);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(256))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            // Một instance xử lý sequence cho MỖI child.
                            .addLast(new SequenceHandler());
                    }
                });

            // Port 0 để hệ điều hành chọn cổng trống.
            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress) listener.localAddress()).getPort();
            System.out.println("Server port = " + port);

            clientA = connectClient(clients, port, "A", received);
            clientB = connectClient(clients, port, "B", received);

            // Cùng một TCP Channel: bytes xuất hiện đúng thứ tự đã gửi.
            // Decoder phân tách thành hai dòng riêng.
            ChannelFuture writeA =
                clientA.writeAndFlush("mot\nhai\n");
            ChannelFuture writeB =
                clientB.writeAndFlush("alpha\nbeta\n");

            // Chờ ở main để đơn giản hóa demo; KHÔNG chờ trong handler.
            writeA.sync();
            writeB.sync();

            if (!received.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive all four responses in time"
                );
            }
        } finally {
            if (clientA != null) {
                clientA.close().syncUninterruptibly();
            }
            if (clientB != null) {
                clientB.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static Channel connectClient(EventLoopGroup group,
                                         int port,
                                         String name,
                                         CountDownLatch received)
            throws InterruptedException {

        Bootstrap bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast(new LineBasedFrameDecoder(256))
                        .addLast(new StringDecoder(CharsetUtil.UTF_8))
                        .addLast(new StringEncoder(CharsetUtil.UTF_8))
                        .addLast(new ClientReplyHandler(name, received));
                }
            });

        return bootstrap.connect("127.0.0.1", port).sync().channel();
    }

    private static final class SequenceHandler
            extends SimpleChannelInboundHandler<String> {
        private long nextSequence; // Một counter riêng cho một child.

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            System.out.printf(
                "REGISTER id=%s thread=%s onChannelLoop=%s%n",
                ctx.channel().id().asShortText(),
                Thread.currentThread().getName(),
                ctx.channel().eventLoop().inEventLoop()
            );
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("ACTIVE remote=" +
                ctx.channel().remoteAddress());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            long sequence = ++nextSequence;

            System.out.printf(
                "READ channel=%s seq=%d value=%s thread=%s%n",
                ctx.channel().id().asShortText(),
                sequence,
                message,
                Thread.currentThread().getName()
            );

            ctx.writeAndFlush("seq=" + sequence + " " + message + "\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server child error: " + cause);
            ctx.close();
        }
    }

    private static final class ClientReplyHandler
            extends SimpleChannelInboundHandler<String> {

        private final String name;
        private final CountDownLatch received;

        ClientReplyHandler(String name, CountDownLatch received) {
            this.name = name;
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            System.out.printf("CLIENT %s got: %s%n", name, message);
            received.countDown();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

Một kết quả **minh họa** (ID/thread khác nhau theo lần chạy; dòng giữa hai client có thể đổi chỗ):

```text
Server port = 49531
REGISTER id=5fa230c0 thread=nioEventLoopGroup-3-1 onChannelLoop=true
ACTIVE remote=/127.0.0.1:54112
REGISTER id=be1862a1 thread=nioEventLoopGroup-3-2 onChannelLoop=true
ACTIVE remote=/127.0.0.1:54113
READ channel=5fa230c0 seq=1 value=mot thread=nioEventLoopGroup-3-1
READ channel=be1862a1 seq=1 value=alpha thread=nioEventLoopGroup-3-2
READ channel=5fa230c0 seq=2 value=hai thread=nioEventLoopGroup-3-1
READ channel=be1862a1 seq=2 value=beta thread=nioEventLoopGroup-3-2
CLIENT A got: seq=1 mot
CLIENT A got: seq=2 hai
CLIENT B got: seq=1 alpha
CLIENT B got: seq=2 beta
```

Điều cần rút ra:

- Cùng một child Channel, chuỗi `mot` rồi `hai` được decoder phát theo thứ tự dòng; `SequenceHandler` đánh số `1` rồi `2`.
- Child phục vụ client A và child phục vụ client B có **state `nextSequence` độc lập**. Sequence không phải bộ đếm toàn server.
- Trong một child, callback handler chạy trên EventLoop của child; hai child **có thể** chạy trên hai EventLoop khác nhau. Không hứa kết quả A sẽ xuất hiện trước B trong log tổng hợp.
- `channelRegistered` cho biết thời điểm registration. `channelActive` cho biết transport active; một client chưa hề gửi message cũng có thể active.
- `StringEncoder` đứng trước `SequenceHandler` để outbound `ctx.writeAndFlush(String)` đi ngược pipeline và được encode.
- `sync()`/`CountDownLatch.await(...)` nằm trong `main` của demo, **không** nằm trong event-loop callback. Trong ứng dụng thực, nên dùng callback/future bất đồng bộ và timeout phù hợp.

**Giới hạn demo:** Nó minh họa thứ tự **các dòng trên một TCP connection** và sự độc lập của state; không kiểm tra tắc nghẽn mạng thực, độ bền của message, ordering giữa các client hoặc một thứ tự commit toàn hệ thống.

## 10. Nếu ứng dụng gọi write từ nhiều thread: thứ tự nào được giữ?

Netty xử lý `channel.write(...)` và `writeAndFlush(...)` theo mô hình bất đồng bộ. Lệnh ghi có thể được gọi từ thread ngoài EventLoop; Netty điều phối để gửi theo pipeline/transport. Tuy vậy:

- Các ghi được **xếp theo thứ tự rõ ràng trên cùng execution path** sẽ có cơ sở để bảo toàn thứ tự byte trên cùng kết nối TCP.
- Nếu **hai thread đồng thời** gọi `writeAndFlush` vào cùng một Channel, thứ tự ghi được đưa vào pipeline phụ thuộc thứ tự cạnh tranh thực tế. Không dựa vào thời điểm “thread A bắt đầu sớm hơn” để khẳng định message A lên mạng trước.
- `ChannelFuture` báo kết quả hoàn thành **của thao tác ghi cụ thể**, không phải xác nhận remote handler đã thực thi.
- Việc gọi `flush` không tạo ranh giới message trên TCP. Client vẫn cần framing.

Nếu giao thức yêu cầu **sequence chính xác**, hãy đặt một sequencer duy nhất (thường trong handler/state của Channel hoặc actor/partition owner), phân phát sequence **trước khi ghi** và có quy tắc xử lý gửi lại.

Ví dụ không nên làm:

```java
// Pseudocode: hai producer cùng ghi, thứ tự không xác định.
producerThreadA -> channel.writeAndFlush("A\n");
producerThreadB -> channel.writeAndFlush("B\n");
```

Giải pháp khi cần tuần tự hóa:

```java
// Producer khác thread chỉ gửi command; sequence được gán tại EventLoop.
channel.eventLoop().execute(() -> {
    if (channel.isActive()) {
        long sequence = state.nextSequence(); // state do EventLoop sở hữu
        channel.writeAndFlush(sequence + ":A\n");
    }
});
```

`state` trong đoạn này là đối tượng trạng thái do ứng dụng tự định nghĩa; ví dụ **không phải Java độc lập có thể biên dịch**. Nếu thứ tự yêu cầu đến từ nhiều nguồn cần xác định trước, dùng một queue/dispatcher có trật tự nghiệp vụ rõ ràng trước khi enqueue vào EventLoop.

## 11. Offload công việc bất đồng bộ có thể làm đảo thứ tự phản hồi

Giả sử request A cần gọi database 200 ms, request B chỉ cần 10 ms. Cả hai được nhận trên cùng TCP Channel:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as EventLoop/Handler
    participant P as Worker pool
    C->>E: Request A
    E->>P: Async task A
    C->>E: Request B
    E->>P: Async task B
    P-->>E: Kết quả B hoàn tất sớm
    E-->>C: Response B
    P-->>E: Kết quả A hoàn tất muộn
    E-->>C: Response A
```

TCP không tự sắp xếp response theo thứ tự request. Nó chỉ gửi byte theo thứ tự **ứng dụng đã ghi response**.

Ví dụ sau mô tả cách đưa completion về event executor mà **chưa ép thứ tự**:

```java
// Pseudocode bên trong handler; blockingPool là executor riêng có giới hạn.
long requestId = nextId++;
CompletableFuture.supplyAsync(() -> lookupInDatabase(request), blockingPool)
    .whenComplete((result, error) -> {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                handleFailure(requestId, error);
            } else {
                ctx.writeAndFlush(encodeResponse(requestId, result));
            }
        });
    });
```

`lookupInDatabase`, `handleFailure`, `encodeResponse`, `request`, `blockingPool` và `nextId` là thành phần nghiệp vụ **được giả định đã định nghĩa**. Việc chuyển completion về `ctx.executor()` giúp tuần tự hóa truy cập state của handler, nhưng **không tự phục hồi thứ tự A/B**: completion nào được enqueue trước thì có thể được ghi trước.

Có ba thiết kế phổ biến:

| Yêu cầu | Cách giải quyết | Đánh đổi |
|---|---|---|
| Giao thức cho phép response bất kỳ thứ tự | Mỗi request/response có correlation ID | Client phải ghép ID, xử lý timeout và duplicate |
| Giao thức bắt buộc trả theo thứ tự nhận | Gán sequence, lưu completion theo ID, chỉ flush các response liên tiếp từ sequence kế tiếp | Có thể bị head-of-line blocking nếu request sớm chậm |
| Nghiệp vụ yêu cầu xử lý lần lượt | Chỉ bắt đầu request tiếp theo khi request trước kết thúc; truyền backpressure về inbound | Giảm song song nhưng dễ bảo đảm thứ tự |

**Không để reorder buffer tăng vô hạn.** Nếu A treo và B, C, D… hoàn tất liên tục, số response chờ A phải có trần byte/số request và chính sách timeout, cancel hoặc đóng channel.

## 12. Khi cần giữ thứ tự completion: bộ đệm có sequence

Một state machine tối giản cho **mỗi Channel** có thể là:

```text
onRequest(frame):
    id = nextAssigned++
    if inFlight >= MAX_IN_FLIGHT:
        pause accepting more requests from this source
    start asynchronous work(frame, id)

onResult(id, result):
    enqueue completion to the Channel's owning executor
    completed[id] = result
    while completed contains nextToWrite:
        write completed[nextToWrite]
        remove completed[nextToWrite]
        nextToWrite++
    flush if at least one response was written

onClose():
    cancel pending operations where possible
    release retained buffers
    clear state and completion map
```

Đây là **pseudocode thiết kế**, không phải mã Java hoàn chỉnh. Điểm chính:

- `nextAssigned` và `nextToWrite` phải thuộc state riêng từng Channel nếu thứ tự chỉ cần trong connection.
- Truy cập `completed` và các bộ đếm nên được tuần tự hóa trên một executor nhất quán.
- `MAX_IN_FLIGHT` giới hạn lượng request làm việc song song. Cần thêm trần byte vì một response có thể rất lớn.
- `write` có thể hoàn tất lỗi; cần định nghĩa cách xử lý khi phát hiện lỗi/close giữa chừng.
- Nếu ứng dụng dùng request-response có **correlation ID** và cho phép out-of-order, không nhất thiết phải dùng reorder map; hãy chọn cơ chế ít phức tạp hơn phù hợp protocol.

Trong HTTP/1.1 pipelining, đáp ứng phải giữ đúng thứ tự request của connection; ngược lại một số giao thức multiplexing có request ID/stream ID độc lập. Tính đúng phụ thuộc **giao thức lớp ứng dụng**, không phụ thuộc chỉ vào `EventLoop`.

## 13. Writability và thứ tự: backpressure nằm ở đâu?

Khi peer đọc chậm, outbound buffer của Channel có thể tích tụ. Netty cung cấp `isWritable()` và `channelWritabilityChanged(...)` để ứng dụng phản ứng với áp lực:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducerIfPaused();
    } else {
        pauseProducer();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Hai hàm `pauseProducer` và `resumeProducerIfPaused` ở đây là **điểm mở rộng của ứng dụng**, chưa có hiện thực đầy đủ.

Một cấu hình ví dụ cho accepted TCP Channel:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Phải hiểu đúng:

- `isWritable() == false` **không tự ngăn** các lần gọi `write` mới, nên producer phải chủ động dừng/giảm tốc.
- Watermark là **tín hiệu**, không phải giới hạn bộ nhớ cứng hay lượng dữ liệu đang nằm trong TCP kernel send buffer.
- Nếu producer tạo dữ liệu ở thread khác, cần phối hợp dừng nguồn; chỉ tạm dừng ở khâu cuối mà vẫn đưa request vào queue vô hạn thì không giải quyết áp lực.
- **Thứ tự và backpressure liên quan nhau:** khi giữ response theo sequence, phải tính cả buffer đang đợi thứ tự lẫn outbound pending của Channel.
- Một `ChannelFuture` của write báo thành công không thay thế ACK từ client khi nghiệp vụ cần xác nhận nhận/xử lý.

Tại callback `channelWritabilityChanged`, thực hiện logic nhỏ và đặt lịch/đánh thức producer; tránh viết vòng lặp dài chiếm EventLoop trong lúc chính EventLoop cần đẩy dữ liệu đi.

## 14. ByteBuf, reference counting và callback bất đồng bộ

Thứ tự và vòng đời dữ liệu là hai bài toán liên quan. Nhiều `ByteBuf` trong Netty có **reference counting**; một handler không được giữ buffer vượt thời hạn sở hữu nếu chưa copy hoặc retain.

Ví dụ sai:

```java
// Trong SimpleChannelInboundHandler<ByteBuf>:
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    blockingPool.execute(() -> {
        // NGUY HIỂM: SimpleChannelInboundHandler có thể đã release msg.
        useBytes(msg);
    });
}
```

`blockingPool` và `useBytes` là các thành phần minh họa. Khi callback `channelRead0` trả về, `SimpleChannelInboundHandler` mặc định tự release message đã xử lý. Tác vụ async có thể nhìn thấy buffer bị release.

Một cách xử lý an toàn hơn:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Copy dữ liệu cần sử dụng sang một byte[] do ứng dụng sở hữu.
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    blockingPool.execute(() -> {
        // Chỉ thao tác trên snapshot. Khi cần ghi trả, quay về ctx.executor().
        processSnapshot(snapshot);
    });
}
```

Trong ví dụ này `blockingPool` là executor đã được cấp phát/giới hạn từ bên ngoài, `processSnapshot` là hàm nghiệp vụ minh họa. Nếu mục tiêu là zero-copy và dùng `retain()`, **phải release cân bằng trong mọi nhánh**, kể cả lỗi, hủy và timeout. Khi truyền buffer sang outbound pipeline bằng `ctx.write(...)`/`writeAndFlush(...)`, quyền sở hữu thường được chuyển đi; không release lại cùng tham chiếu một cách tùy tiện.

**Đừng quên giới hạn số tác vụ đang giữ snapshot.** Copy bảo vệ reference count nhưng không ngăn memory tăng nếu queue async không giới hạn.

## 15. TLS, codec và việc giữ thứ tự ở pipeline

Một Channel có thể chứa nhiều handler như:

```text
Inbound:
Socket -> SslHandler -> LengthFieldBasedFrameDecoder -> BusinessHandler

Outbound:
BusinessHandler -> Encoder -> SslHandler -> Socket
```

Những điểm cần cân nhắc:

- TLS trên TCP yêu cầu dòng byte được diễn giải theo đúng giao thức; `SslHandler` tích hợp với pipeline và xử lý handshake/record. `channelActive` của TCP **không tự đồng nghĩa** TLS handshake đã thành công; muốn chờ phiên TLS sẵn sàng, quan sát handshake future/user event phù hợp.
- Decoder phải bảo toàn thứ tự frame theo dòng byte mà nó nhận. Đặt handler decode/framing đúng vị trí trước logic xử lý message.
- `ctx.writeAndFlush(...)` bắt đầu từ vị trí context hiện tại và đi ngược qua các outbound handler phía trước. `channel.writeAndFlush(...)` bắt đầu từ đuôi pipeline. Bố trí encoder sai có thể khiến một số message đi vòng qua bước encode.
- Những tác vụ bất đồng bộ riêng do business handler phát ra có thể hoàn tất khác thứ tự nhận frame. TLS hay TCP **không biết** thứ tự nghiệp vụ mà bạn mong muốn.
- Handler offload hoặc codec giữ buffer riêng có thể làm trễ sự kiện; cần giới hạn queue, pending bytes và quản lý reference count.

## 16. Kiểm thử: phân biệt EventLoop logic với hành vi mạng thực

### 16.1. Kiểm thử trình tự xử lý của handler bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa message vào pipeline mà không mở socket thật. Ví dụ:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.ArrayList;
import java.util.List;

public final class HandlerOrderingCheck {
    public static void main(String[] args) {
        List<String> observed = new ArrayList<>();

        EmbeddedChannel channel =
            new EmbeddedChannel(new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx, Object msg) {
                    observed.add((String) msg);
                    ctx.fireChannelRead(msg);
                }
            });

        try {
            channel.writeInbound("A", "B", "C");
            channel.runPendingTasks();

            String a = channel.readInbound();
            String b = channel.readInbound();
            String c = channel.readInbound();

            if (!observed.equals(List.of("A", "B", "C"))
                    || !"A".equals(a)
                    || !"B".equals(b)
                    || !"C".equals(c)) {
                throw new AssertionError("Unexpected handler order");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Đoạn này dùng `List.of` (Java 9 trở lên); nếu dự án chạy Java 8, thay bằng `Arrays.asList("A", "B", "C")`.

Kiểm thử giúp xác minh **trình tự xử lý logic của handler đối với các message đã đưa vào**. Nó không chứng minh selector của OS, TCP packet ordering thực tế, kết nối mạng hoặc race giữa các executor. Khi handler tạo scheduled task, có thể cần điều khiển thời gian của `EmbeddedChannel` và gọi `runScheduledPendingTasks()` theo API Netty đang dùng.

### 16.2. Integration test với TCP thật

Sử dụng demo ở mục 9 rồi thêm các tình huống:

1. Một client gửi nhiều dòng trong **một** `writeAndFlush`; xác minh decoder cho frame và sequence tăng đúng.
2. Hai client gửi đồng thời; quan sát thứ tự log giữa client A/B có thể thay đổi.
3. Chèn xử lý bất đồng bộ với thời gian hoàn tất khác nhau; xác minh điều gì xảy ra khi không có reorder buffer.
4. Thêm một handler cố tình xử lý CPU lâu trong môi trường thử nghiệm; đo thời gian phản hồi của những Channel dùng chung EventLoop.
5. Cho client đọc chậm; quan sát `isWritable()` và kiểm tra producer dừng đúng khi không writable.
6. Đóng client giữa chừng; bảo đảm callback/future, timeout, tác vụ async và buffer còn chờ được xử lý theo chính sách.

Một số trạng thái được quyết định bởi kernel, băng thông, CPU và scheduler, do đó **không ép** kết quả kiểm thử phải có một thứ tự log liên Channel cụ thể hay chuyển writable tại cùng mili-giây trên mọi máy.

## 17. Các lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng **một Channel = một thread** | Tạo quá nhiều thread hoặc hiểu sai cách chia sẻ CPU | Một EventLoop phục vụ nhiều Channel; đo tải trước khi chọn số nhóm/thread |
| Cho rằng **cùng EventLoop = thứ tự toàn server** | Ordering giữa client phụ thuộc timing, sinh lỗi logic nghiệp vụ | Dùng sequencer/transaction/partition owner nếu cần thứ tự chung |
| Dùng handler instance có mutable state cho mọi child | Race hoặc trộn sequence giữa client | Tạo handler riêng mỗi child, chỉ share khi an toàn |
| Chờ `future.sync()` ngay trong `channelRead` | Có thể deadlock/chặn EventLoop | Dùng listener/callback bất đồng bộ |
| Gọi DB/blocking I/O trên EventLoop | Làm chậm mọi Channel chung EventLoop | Offload sang executor có giới hạn, quản lý backpressure |
| Offload song song rồi cho rằng response theo thứ tự request | Result B có thể về trước A | Gắn correlation ID hoặc reorder theo sequence |
| Viết trực tiếp state handler từ thread pool khác | Race, visibility bug, thứ tự khó dự đoán | Đưa cập nhật về đúng executor hoặc đồng bộ phù hợp |
| Dùng `ctx.executor()` và `channel.eventLoop()` như từ đồng nghĩa tuyệt đối | Sai khi handler gắn EventExecutorGroup riêng | Kiểm tra context và chọn owner state nhất quán |
| Giữ `ByteBuf` sau `SimpleChannelInboundHandler.channelRead0` | Use-after-release/`IllegalReferenceCountException` | Copy/retain trước khi callback kết thúc, release cân bằng |
| Gửi vô hạn khi `isWritable() == false` | Outbound pending/queue tăng, OOM | Dừng/giảm producer, giới hạn queue/bytes |
| Coi `channelActive` là TLS ready | Gửi dữ liệu nghiệp vụ trước handshake phù hợp | Chờ trạng thái handshake TLS thành công khi giao thức yêu cầu |
| Không xử lý lỗi/close trong tác vụ async | Viết lên Channel đã đóng, giữ tài nguyên quá lâu | Kiểm tra active, cancel/timeouts và dọn resource |

## 18. Bài tập thực hành

### Bài A — Theo dõi mapping Channel → EventLoop

Trong demo ở mục 9, bổ sung log:

```java
System.out.printf(
    "id=%s eventLoop=%s executorThread=%s%n",
    ctx.channel().id().asShortText(),
    ctx.channel().eventLoop(),
    Thread.currentThread().getName()
);
```

Chạy server với `workers = new NioEventLoopGroup(1)` rồi thử `new NioEventLoopGroup(2)`, mở nhiều client. Hãy giải thích điều gì thay đổi về thread thực thi callback; đặc biệt phân biệt **số connection** và **số event loop**.

### Bài B — Tạo response hoàn tất đảo thứ tự

Thay `SequenceHandler` bằng handler bắt đầu hai công việc ngoài EventLoop: request `"slow"` mất lâu hơn `"fast"`. Dùng executor có giới hạn; **không `Thread.sleep` trên EventLoop**. Đưa completion về `ctx.executor().execute` và gửi response ngay khi xong. Quan sát thứ tự phản hồi.

Sau đó chọn một trong hai yêu cầu nghiệp vụ và hiện thực cho đúng:

- Cho phép out-of-order: gửi kèm request ID, client ghép kết quả theo ID.
- Bắt buộc in-order: giữ kết quả trong map theo sequence, flush từ ID liên tiếp kế tiếp, giới hạn map và số in-flight.

### Bài C — Giữ quyền sở hữu ByteBuf

Viết handler nhận `ByteBuf`, trích một snapshot và gửi nó sang worker pool. Chứng minh rằng không đọc buffer đã bị giải phóng. Kiểm thử trường hợp worker bị lỗi và Channel đóng trước khi completion quay lại; không để buffer hoặc task tồn đọng.

### Bài D — Kiểm tra hiểu biết

1. **Channel A và B cùng EventLoop, liệu mọi request của A luôn xử lý trước B?** Không. EventLoop tuần tự hóa công việc của nó nhưng không thiết lập thứ tự nghiệp vụ giữa các Channel.
2. **Hai frame A rồi B trên cùng TCP connection có luôn tạo hai lần `channelRead` đúng một frame/lần?** Không. Phải có framing/decoder; TCP chỉ bảo đảm thứ tự byte stream.
3. **Handler được gắn `DefaultEventExecutorGroup` thì `ctx.executor()` có nhất thiết là `channel.eventLoop()`?** Không.
4. **Đưa completion về EventLoop có tự động khiến kết quả trả đúng thứ tự nhận?** Không. Nó tuần tự hóa lúc ghi state/response; completion A/B có thể đến đảo.
5. **Gọi `sync()` trên EventLoop có an toàn vì ChannelFuture cũng “bất đồng bộ” không?** Không. Chờ blocking có thể deadlock hoặc khiến EventLoop mất khả năng phục vụ I/O.
6. **Vì sao phải hạn chế reorder buffer?** Request đầu chậm có thể giữ hàng loạt kết quả về sau trong RAM.
7. **`channelActive` nghĩa là TLS đã bắt tay xong?** Không. TCP hoạt động và trạng thái TLS là hai điều khác nhau.

## 19. Ghi nhớ khi thiết kế hệ thống Netty

Trong transport NIO thông thường, **một Channel được gắn với một EventLoop** khi đăng ký, và **một EventLoop xử lý nhiều Channel**. Mô hình này giúp callback/state riêng của Channel được xử lý tuần tự trên execution context phù hợp, nhờ đó tránh nhiều khóa không cần thiết trong luồng xử lý kết nối.

Tuy nhiên, cần phân biệt bốn phạm vi:

- **Thứ tự byte trên một kết nối TCP:** do TCP đảm bảo, nhưng phải có codec/framing để có message.
- **Thứ tự callback trên execution context của handler:** được tuần tự hóa trong điều kiện thực thi phù hợp, còn pipeline có thể có handler chạy ở executor khác.
- **Thứ tự giữa nhiều Channel:** không có thứ tự tổng thể mặc định cho nghiệp vụ.
- **Thứ tự hoàn tất của các tác vụ bất đồng bộ:** phụ thuộc công việc, cần correlation ID hoặc sequencer/reorder nếu giao thức yêu cầu.

Khi phát triển client/server Netty, hãy luôn chỉ rõ **Channel nào sở hữu trạng thái, executor nào được quyền sửa trạng thái, lúc nào cần bảo toàn thứ tự và lúc nào phải phát tín hiệu backpressure**. Nhờ đó ứng dụng có thể kết hợp `EventLoop`, codec, `ByteBuf`, TLS, TCP/UDP và các dịch vụ bất đồng bộ mà không đánh đổi tính đúng hoặc làm nghẽn event loop.
