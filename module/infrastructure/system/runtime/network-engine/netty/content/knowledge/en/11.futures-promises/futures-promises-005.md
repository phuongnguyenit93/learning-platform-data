# Không chờ Future từ chính EventLoop phải hoàn tất nó

## 1. Một dòng chờ có thể làm đứng cả kết nối

Netty cho phép gửi dữ liệu, kết nối, đóng channel hoặc thực hiện công việc bất đồng bộ và nhận một `Future` biểu diễn kết quả. Vì thấy future có phương thức `sync()` hoặc `await()`, người mới học đôi khi viết:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ChannelFuture result = ctx.writeAndFlush("HELLO\n");
    result.syncUninterruptibly(); // SAI: đang chạy trên EventLoop.
    ctx.fireChannelActive();
}
```

Vấn đề không phải ở lời gọi `writeAndFlush` mà ở thao tác **chờ đồng bộ trong callback của event loop**. Việc hoàn tất lời ghi có thể cần chính event loop tiếp tục xử lý outbound I/O, sự kiện socket và thông báo future. Nếu event loop đang bị chặn để chờ kết quả đó, công việc làm cho kết quả hoàn tất có thể không bao giờ được chạy.

Một số API Future/Promise của Netty có kiểm tra và có thể ném `BlockingOperationException` để cảnh báo deadlock. Nhưng không phải mọi cách chờ đều có cơ chế bảo vệ, đặc biệt khi dùng `CompletableFuture.join()`, `CountDownLatch.await()` hay `Thread.sleep()`. Khi đó chương trình có thể thực sự treo hoặc làm những kết nối khác trên cùng event loop chậm bất thường.

**Quy tắc trọng tâm: Không chờ bằng thao tác blocking trên EventLoop nếu Future có thể cần EventLoop đó để hoàn tất.** Trong thực hành, nên tránh mọi thao tác chờ blocking trên I/O event loop, kể cả khi future được hoàn tất từ thread khác, vì chờ vẫn làm chậm các channel và timer được event loop phục vụ.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, nguyên tắc này kết nối trực tiếp với `Channel`, `ChannelPipeline`, `Bootstrap`, codec, `ByteBuf`, reference counting, backpressure, TCP/UDP, TLS và kiểm thử `EmbeddedChannel`. Mục tiêu không chỉ tránh deadlock, mà còn biết **chuyển việc chờ thành callback/continuation**, xử lý thành công–thất bại–timeout, và quản lý vòng đời tài nguyên khi channel đóng.

## 2. EventLoop làm việc theo mô hình sự kiện

Một `EventLoop` thường điều phối nhiều channel. Trên một event loop thông thường, các callback I/O và task đã xếp hàng được thực thi lần lượt. Một callback phải hoàn thành để event loop có thể phục vụ các việc tiếp theo.

```mermaid
flowchart TB
    L["EventLoop thread"]
    A["channelRead của Channel A"]
    B["Task hoàn tất Future của A"]
    C["channelRead của Channel B"]
    D["Timer timeout của Channel C"]
    W["A gọi future.sync()/await()<br/>chờ B hoàn tất"]
    X["B chưa được chạy vì EventLoop đang ở A"]
    L --> A
    A --> W
    W --> X
    X -. "EventLoop không quay lại hàng đợi" .-> B
    L -. "Cũng bị chậm hoặc treo" .-> C
    L -. "Cũng bị chậm hoặc treo" .-> D
```

Nếu tác vụ B phải chạy trên cùng event loop để hoàn tất future, việc A chờ B tạo ra một **phụ thuộc vòng**:

```text
Callback A đang chiếm EventLoop
   -> A chờ Future F
      -> F chỉ hoàn tất khi EventLoop chạy task B
         -> EventLoop phải đợi A trả quyền điều khiển mới chạy B
            -> DEADLOCK
```

Ngay cả khi B sẽ chạy trên executor khác, chờ từ A vẫn chặn event loop xử lý I/O của A và các channel khác. Do đó, thay vì hỏi “liệu lần chờ này có deadlock không?”, nên hỏi **“có cách nào nhận kết quả khi nó sẵn sàng mà không chiếm EventLoop không?”**.

### 2.1. Một Channel thường gắn với một EventLoop

Trong Netty, một channel thường được đăng ký với một event loop và các thao tác của channel được điều phối qua nó. Một event loop có thể phục vụ nhiều channel; nó không phải một thread riêng cho mỗi client.

Các callback như `channelActive`, `channelRead`, `channelReadComplete` và `channelInactive` thường chạy trên executor của context tương ứng. Nếu pipeline sử dụng `EventExecutorGroup` riêng cho một handler, `ctx.executor()` có thể khác `ctx.channel().eventLoop()`. Điều đó làm việc phân tích **ai hoàn tất future** càng quan trọng.

### 2.2. Chờ và đăng ký callback là hai hành động khác nhau

| Hành động | EventLoop có được trả quyền điều khiển ngay? | Tình huống điển hình |
| --- | --- | --- |
| `future.sync()` | **Không** nếu future chưa hoàn tất | Chờ ở thread điều phối bên ngoài event loop |
| `future.await()` | **Không** nếu future chưa hoàn tất | Chờ kết quả có kiểm soát ở thread không phục vụ I/O |
| `future.get()` | **Không** nếu future chưa hoàn tất | Cần tránh trong callback Netty |
| `future.addListener(...)` | **Có**, lời đăng ký không chờ | Xử lý I/O bất đồng bộ trong handler |
| `future.isDone()` / `isSuccess()` | **Có**, chỉ đọc trạng thái hiện tại | Quan sát tức thời, không tự đợi hoàn tất |
| `ctx.executor().execute(task)` | Thông thường **có**, gửi task vào executor | Chuyển cập nhật state về executor sở hữu |
| `CompletableFuture.thenApply(...)` / `whenComplete(...)` | Bản thân việc đăng ký không chờ | Kết hợp công việc async; phải biết thread chạy callback |

Một lời gọi `isDone()` trả false không có nghĩa nên gọi `await()` ngay sau đó. Trong mô hình sự kiện, **đăng ký listener rồi trả quyền điều khiển** mới là hướng đi đúng.

## 3. Netty Future, Promise và ChannelFuture là gì?

Có ba loại cần hiểu đúng:

- `io.netty.util.concurrent.Future<V>`: đại diện kết quả công việc bất đồng bộ, cho phép quan sát trạng thái, lỗi, giá trị và đăng ký listener.
- `io.netty.util.concurrent.Promise<V>`: một Future **có khả năng được bên sản xuất kết quả hoàn tất** bằng `setSuccess/trySuccess` hoặc `setFailure/tryFailure`.
- `io.netty.channel.ChannelFuture`: Future liên quan một thao tác trên channel như `bind`, `connect`, `write` hoặc `close`. Nó cung cấp tham chiếu tới channel và báo hoàn tất tác vụ ở phía Netty.

`ChannelPromise` là biến thể promise dành cho thao tác channel. Trong nhiều API outbound, Netty tự cung cấp future/promise để người gọi không phải tự tạo.

| API | Mục đích | Có chờ blocking không? |
| --- | --- | --- |
| `future.addListener(listener)` | Đăng ký logic khi future hoàn tất | Không |
| `future.isDone()` | Kiểm tra đã terminal hay chưa | Không |
| `future.isSuccess()` | Kiểm tra đã thành công hay chưa | Không |
| `future.cause()` | Đọc nguyên nhân thất bại nếu có | Không |
| `future.getNow()` | Lấy kết quả hiện có mà không đợi | Không; chưa có kết quả có thể nhận null |
| `future.sync()` | Chờ hoàn tất, sau đó phản ánh lỗi theo contract | **Có** |
| `future.await()` | Chờ hoàn tất, không tự thay việc kiểm tra thành công | **Có** |
| `future.await(timeout)` | Chờ tối đa một khoảng thời gian | **Có**, dù có giới hạn |
| `promise.trySuccess(value)` | Thử đánh dấu thành công | Không chờ; trả false nếu đã terminal |
| `promise.tryFailure(cause)` | Thử đánh dấu thất bại | Không chờ; trả false nếu đã terminal |

`Future<V>` của Netty không hoàn toàn giống `java.util.concurrent.Future<V>` truyền thống: Netty bổ sung listener và API quan sát không chặn. Dù vậy, nó có những phương thức chờ nên phải sử dụng đúng thread.

### 3.1. Future chỉ quan sát; Promise quyết định hoàn tất

```java
import io.netty.util.concurrent.Promise;

// Có thể tạo Promise trên executor đang quản lý Channel/handler.
Promise<String> result = ctx.executor().newPromise();

result.addListener(future -> {
    if (future.isSuccess()) {
        String value = (String) future.getNow();
        System.out.println("Result = " + value);
    } else {
        System.err.println("Operation failed: " + future.cause());
    }
});

// Khi producer thực sự có kết quả:
result.trySuccess("READY");
```

Đoạn ví dụ chỉ mô tả hai phía của một Promise. Trong ứng dụng thật, việc gọi `trySuccess` sẽ đến từ một sự kiện I/O, timeout hoặc callback công việc khác, không phải luôn ngay sau khi đăng ký listener.

`Promise` **không phải cách “tự động chạy việc”**. Việc tạo `newPromise()` không lên lịch tác vụ sinh kết quả; nếu không ai hoàn tất promise, future sẽ mãi pending.

### 3.2. Kết quả của ChannelFuture không phải ACK nghiệp vụ

Khi code gọi:

```java
ChannelFuture writeFuture =
    ctx.writeAndFlush("PAYMENT REQUEST\n");
```

Nếu future thành công, Netty báo thao tác ghi **ở phía local** đã hoàn tất theo hợp đồng của nó. Điều đó **không chứng minh** phía bên kia đã nhận, giải mã, thực thi giao dịch hoặc ghi vào database.

Để biết request đã được server xử lý, giao thức cần response/ACK riêng, thường gắn `requestId` và deadline. **Không biến write future thành tín hiệu thành công của nghiệp vụ.**

## 4. Phản ví dụ: tự xếp task rồi chờ chính task ấy

Đây là trường hợp deadlock rõ ràng nhất:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Promise<String> promise = ctx.executor().newPromise();

    // Task chỉ chạy khi executor có cơ hội xử lý hàng đợi.
    ctx.executor().execute(() -> promise.trySuccess("OK"));

    // SAI: callback đang giữ quyền chạy trên chính executor đó.
    promise.syncUninterruptibly();

    // Không thể dựa vào việc dòng sau sẽ được thực thi.
    System.out.println("result=" + promise.getNow());

    ctx.fireChannelRead(msg);
}
```

Khi `channelRead` đang chạy trên `ctx.executor()`, một task mới được xếp hàng trên cùng executor sẽ không thể bắt đầu trước khi callback hiện tại kết thúc. Nhưng callback lại đang chờ kết quả của task ấy.

Với nhiều implementation Future/Promise của Netty, lời chờ có thể phát hiện `executor.inEventLoop()` và ném `BlockingOperationException` thay vì treo vô hạn. Đây là **cơ chế bảo vệ**, không phải lý do để thử chờ trong production.

**Cách đúng:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Promise<String> promise = ctx.executor().newPromise();

    promise.addListener(future -> {
        if (future.isSuccess()) {
            System.out.println("result=" + future.getNow());
        } else {
            ctx.fireExceptionCaught(future.cause());
        }
    });

    ctx.executor().execute(() -> promise.trySuccess("OK"));

    // Callback hiện tại kết thúc; executor có cơ hội chạy task hoàn tất.
    ctx.fireChannelRead(msg);
}
```

Đây chỉ là minh họa cơ chế; nếu không cần việc async thật, xử lý trực tiếp trong callback sẽ đơn giản hơn. Quan trọng là **future được hoàn tất thông qua task, không có lệnh chờ blocking chiếm executor**.

### 4.1. Vì sao một số lần sync “chạy được”?

Nếu future **đã hoàn tất trước khi gọi** `sync()`, lệnh chờ có thể trả về ngay. Một bài demo có thể tình cờ thành công vì write nhỏ hoặc trạng thái connection thuận lợi. Nhưng khi mạng chậm, outbound queue lớn hoặc event loop bận, future có thể chưa hoàn tất và cùng dòng code trở thành lỗi nghiêm trọng.

Không viết ứng dụng dựa trên giả định “future thường hoàn tất ngay” hoặc “máy dev chạy ổn nên production cũng ổn”.

## 5. Những cách chờ không an toàn khác

Không chỉ `ChannelFuture.sync()` mới có nguy cơ. Trong callback event loop, các thao tác sau đều cần tránh nếu chưa chắc kết quả đã có:

```java
// Các phản ví dụ trong callback EventLoop:
future.await();
future.awaitUninterruptibly();
future.sync();
future.syncUninterruptibly();
future.get();                   // java Future cũng có thể block
completableFuture.join();       // CompletableFuture có thể block
latch.await();                  // Chặn luồng
Thread.sleep(1000);             // Chặn luồng mà chẳng cần Future
while (!future.isDone()) { }    // Busy spin, làm task hoàn tất không chạy được
```

Một số method có timeout:

```java
future.await(5, TimeUnit.SECONDS);
latch.await(5, TimeUnit.SECONDS);
```

vẫn **chặn event loop trong thời gian đợi**. Timeout không làm một lời chờ blocking trở thành nonblocking; nó chỉ giới hạn thời gian bị chặn trong một số trường hợp.

### 5.1. Netty có thể cảnh báo bằng BlockingOperationException

Ở một số cơ chế Future/Promise của Netty, các method chờ kiểm tra liệu luồng hiện tại có phải executor dự kiến hoàn tất future hay không. Khi phát hiện nguy cơ, Netty có thể ném:

```text
io.netty.util.concurrent.BlockingOperationException
```

Tình huống này cần được hiểu là một **lỗi thiết kế luồng thực thi**. Không “sửa” bằng cách bắt exception rồi tiếp tục gọi `await()`, đổi sang `get()`, hoặc chuyển sang `CompletableFuture.join()`. Những cách đó chỉ làm mất hàng rào cảnh báo.

Với `CompletableFuture` của Java hoặc synchronization primitive thông thường, có thể **không có** cơ chế phát hiện deadlock gắn với EventLoop. Vì vậy absence của exception hoàn toàn không chứng minh code an toàn.

## 6. Mẫu đúng: dùng listener cho bind, connect và write

### 6.1. Kết nối TCP client bất đồng bộ

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

Bootstrap client = /* bootstrap được cấu hình sẵn */;
ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        System.err.println("Cannot connect: " + future.cause());
        return;
    }

    // Chỉ dùng channel sau khi kết nối đã thành công.
    future.channel().writeAndFlush(outboundMessage)
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
});
```

`outboundMessage` trong snippet là message hợp lệ với encoder của pipeline. Nếu đó là `ByteBuf` có reference counting, phải quyết định owner và release khi kết nối thất bại hoặc khi request bị hủy **trước khi đưa message vào outbound**.

Lời gọi `connect()` trả về future; callback xử lý kết quả sau, không giữ luồng điều phối bị chặn.

### 6.2. Gửi phản hồi trong inbound handler

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String command) {

    String response = "ACK:" + command + "\n";

    ctx.writeAndFlush(response).addListener(future -> {
        if (!future.isSuccess()) {
            System.err.println("Write failed: " + future.cause());
            ctx.close();
        }
    });
    // Trả quyền điều khiển ngay, không sync/await.
}
```

Listener ghi thường được xử lý trong cơ chế executor của future/channel. Giữ callback ngắn; không truy vấn database đồng bộ, chờ future khác hoặc chạy CPU-bound loop trong listener.

**Không giả định listener luôn được gọi vào một thời điểm tương lai tách biệt.** Nếu future đã hoàn tất, Netty có thể thông báo listener rất sớm theo cơ chế executor; code phải an toàn khi kết quả sẵn có ngay hoặc khi đến muộn.

### 6.3. Khởi động server: chờ trong main thread có thể hợp lệ

Trong chương trình console, pattern này được dùng phổ biến:

```java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();
try {
    Channel listener = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(serverInitializer)
        .bind(9000)
        .sync()          // Main thread chờ bind, KHÔNG phải EventLoop.
        .channel();

    listener.closeFuture().sync(); // Main chờ server đóng.
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

Snippet giả định các import và `serverInitializer` hợp lệ. Nó minh họa **thread nào đang gọi lời chờ**, không nói `sync()` luôn bị cấm ở mọi nơi. Khi `main` hoặc thread điều phối không phải event loop đang cần hoàn tất future, việc chờ có thể phù hợp với startup/shutdown.

Trong các framework có thread lifecycle riêng, thường nên gắn listener thay vì chặn thread khởi tạo tùy tiện. Đừng dùng pattern `.sync()` của main để biện minh cho `.sync()` bên trong `channelRead0`.

## 7. Ví dụ server TCP hoàn chỉnh: xử lý write future không chặn

Ví dụ sử dụng Netty 4.x, TCP NIO và giao thức **mỗi lệnh một dòng UTF-8**. Mỗi request có response nhưng không handler nào chờ blocking trên future.

```java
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

import java.nio.charset.StandardCharsets;

public final class NonBlockingEchoServer {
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
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String message) {
                                    ctx.writeAndFlush("ECHO:" + message + "\n")
                                       .addListener((ChannelFutureListener) future -> {
                                           if (!future.isSuccess()) {
                                               System.err.println(
                                                   "write error: " + future.cause());
                                               future.channel().close();
                                           }
                                       });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Dùng một TCP client có thể gửi dữ liệu dạng dòng, ví dụ `PING\n`, server phản hồi:

```text
ECHO:PING
```

**Vì sao code này tránh deadlock?** `channelRead0` không gọi `sync/await/get/join`. Nó gửi response, đăng ký listener để xử lý lỗi ghi và nhanh chóng trả quyền điều khiển cho event loop. Netty có thể tiếp tục thực hiện outbound I/O, xử lý nhiều connection và hoàn tất write future.

Đoạn ví dụ vẫn cần được vận hành với giới hạn frame, backpressure, timeout phù hợp và TLS khi dùng giao thức có dữ liệu nhạy cảm. Việc không block là **điều kiện cần**, không phải bảo đảm server luôn khỏe khi có client đọc chậm.

## 8. Promise: ai hoàn tất, ai quan sát?

Khi ứng dụng muốn đại diện một công việc nghiệp vụ kéo dài qua nhiều callback, ví dụ request–response có correlation ID, có thể tạo `Promise<T>`.

Một nguyên tắc cần ghi nhớ: **bên sở hữu state sẽ quyết định kết quả cuối cùng, các consumer chỉ đăng ký listener**.

```mermaid
sequenceDiagram
    participant H as Handler / EventLoop
    participant P as Promise
    participant R as Remote peer / external worker
    H->>P: Tạo Promise và đăng ký listener
    H->>R: Gửi request bất đồng bộ
    Note over H: Callback kết thúc ngay; không await
    R-->>H: Kết quả hoặc lỗi
    H->>P: trySuccess hoặc tryFailure
    P-->>H: Listener được thông báo
    H->>H: Cập nhật state / response tiếp
```

Các nguyên tắc bảo vệ Promise:

1. **Không chờ blocking trong event loop.** Đăng ký `addListener(...)` hoặc kết hợp callback bất đồng bộ.
2. **Một Promise chỉ hoàn tất một lần.** `trySuccess/tryFailure` trả false khi trạng thái đã terminal. Với timeout và response đến đồng thời, dùng `try...` thay vì giả định lần nào cũng là lần đầu.
3. **Đừng hoàn tất hai kết quả khác nhau cho cùng request.** Quản lý state pending có owner rõ ràng.
4. **Không để promise pending vĩnh viễn.** Cần failure khi timeout, channel inactive, shutdown, executor rejection hoặc yêu cầu bị hủy.
5. **Không giữ resource vô hạn qua listener.** Những lambda capture context, payload, token hay ByteBuf phải có lifecycle phù hợp.

### 8.1. Ví dụ Promise nhận kết quả từ scheduled task

```java
import io.netty.util.concurrent.Promise;
import java.util.concurrent.TimeUnit;

Promise<String> result = ctx.executor().newPromise();

result.addListener(done -> {
    if (done.isSuccess()) {
        ctx.writeAndFlush("RESULT:" + done.getNow() + "\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    } else {
        ctx.fireExceptionCaught(done.cause());
    }
});

ctx.executor().schedule(
    () -> result.trySuccess("READY"),
    100,
    TimeUnit.MILLISECONDS
);

// Không gọi result.sync(), result.await() hay result.get() ở đây.
```

Ở đây chính executor được dùng để hẹn giờ sẽ hoàn tất promise sau độ trễ. Chờ blocking trong callback trước khi task chạy sẽ tạo phụ thuộc vòng; dùng listener thì event loop được trả quyền để chạy task đúng hạn.

Chú ý: nếu channel đóng trước khi timer chạy, ứng dụng phải hủy timer hoặc kiểm tra vòng đời trước khi ghi, đồng thời fail/cancel promise theo chính sách. Ví dụ trên cố ý tập trung vào mô hình event-driven, chưa phải quản lý lifecycle đầy đủ.

## 9. Timeout và race giữa phản hồi, lỗi, hủy

Một RPC client có thể đặt deadline 5 giây cho request ID 42. Ba sự kiện có khả năng tới gần nhau: response thành công, timeout, hoặc channel bị đóng.

```text
Request #42 -> PENDING
   |                    |                     |
   v                    v                     v
Response               Timeout              Channel inactive
   |                    |                     |
   └────────────┬───────┴─────────────────────┘
                v
      Chỉ một nhánh được claim quyền hoàn tất
                v
           Promise terminal
```

Không nên chỉ dựa trên `timeoutTask.cancel(false)`. Nếu callback timeout đã được chọn để chạy, hủy không thể đảo ngược tác động nó đã thực hiện. Trạng thái request cần điều kiện terminal rõ ràng.

### 9.1. Ví dụ quản lý pending request trên một EventLoop

Đoạn class sau giữ các request pending theo ID. Các method được gọi trên một executor sở hữu để tránh nhiều thread cùng sửa `HashMap`.

```java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingResponses {
    private final EventExecutor owner;
    private final Map<Long, Pending> pending = new HashMap<>();

    public PendingResponses(EventExecutor owner) {
        this.owner = owner;
    }

    public Future<String> register(long id, long timeoutMillis) {
        requireOwner();
        if (timeoutMillis <= 0 || pending.containsKey(id)) {
            throw new IllegalArgumentException("Invalid timeout or duplicate id");
        }

        Pending entry = new Pending(owner.newPromise());
        pending.put(id, entry);

        try {
            entry.timeout = owner.schedule(() -> {
                // Bên nào remove entry đầu tiên nắm quyền hoàn tất.
                if (pending.remove(id, entry)) {
                    entry.result.tryFailure(
                        new TimeoutException("Request " + id + " timed out"));
                }
            }, timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException rejected) {
            pending.remove(id, entry);
            entry.result.tryFailure(rejected);
        }

        entry.result.addListener(done -> {
            if (entry.timeout != null) {
                entry.timeout.cancel(false);
            }
        });

        return entry.result;
    }

    public boolean receive(long id, String reply) {
        requireOwner();
        Pending entry = pending.remove(id);
        if (entry == null) {
            return false; // Đã timeout, đóng kênh hoặc ID không tồn tại.
        }
        return entry.result.trySuccess(reply);
    }

    public boolean fail(long id, Throwable cause) {
        requireOwner();
        Pending entry = pending.remove(id);
        if (entry == null) {
            return false;
        }
        return entry.result.tryFailure(cause);
    }

    public void closeAll() {
        requireOwner();
        for (Pending entry : pending.values()) {
            entry.timeout.cancel(false);
            entry.result.tryFailure(new ClosedChannelException());
        }
        pending.clear();
    }

    private void requireOwner() {
        if (!owner.inEventLoop()) {
            throw new IllegalStateException("Use owner EventExecutor");
        }
    }

    private static final class Pending {
        final Promise<String> result;
        ScheduledFuture<?> timeout;

        Pending(Promise<String> result) {
            this.result = result;
        }
    }
}
```

**Điểm quan trọng của ví dụ:**

- `register()` trả **Future**, không lộ `Promise` để code tùy ý hoàn tất. Chỉ tracker sở hữu kết quả.
- Callback timeout, `receive()`, `fail()` và `closeAll()` cùng chạy trên một executor, nên việc xóa entry tạo thứ tự terminal nhất quán.
- `trySuccess`/`tryFailure` tránh ném exception nếu một bên đã hoàn tất.
- Listener của kết quả hủy timer đã hết cần thiết; khi timeout xảy ra, cancellation của timer đang chạy không biến trạng thái timeout thành success.
- Khi channel đóng, caller phải thực sự gọi `closeAll()` từ context tương ứng, ví dụ trong `channelInactive`. Chỉ tạo class không tự gắn nó vào lifecycle.
- Với ứng dụng thật, cần thêm giới hạn số request pending, tránh tái sử dụng ID quá sớm, xác minh response ID và xử lý late responses.

### 9.2. Quy trình gọi đúng

Giả sử handler có `PendingResponses tracker` được tạo cho **một channel**, và callback chạy trên owner executor:

```java
Future<String> reply = tracker.register(requestId, 5000);

reply.addListener(done -> {
    if (done.isSuccess()) {
        String payload = (String) done.getNow();
        // Chỉ làm công việc ngắn, không await hay block.
        handleResponse(payload);
    } else {
        handleFailure(done.cause());
    }
});

// Gửi request bất đồng bộ, không chờ Future của write.
ChannelFuture sent = ctx.writeAndFlush(encodeRequest(requestId));

sent.addListener(write -> {
    if (!write.isSuccess()) {
        // Listener ChannelFuture thường dùng event loop của channel;
// nếu owner executor khác, hãy marshal về owner.
        tracker.fail(requestId, write.cause());
    }
});

// Khi decoder nhận reply hợp lệ cùng requestId:
// tracker.receive(requestId, decodedPayload);

// Trong channelInactive:
// tracker.closeAll();
```

Các tên `handleResponse`, `handleFailure`, `encodeRequest` và `decodedPayload` là thành phần ứng dụng tự định nghĩa; đây là **trích đoạn workflow**, không phải chương trình RPC đầy đủ. Nếu tracker được sở hữu bởi `ctx.executor()` khác channel event loop, listener write phải điều phối bằng `owner.execute(...)` thay vì sửa tracker trực tiếp.

**Write future và response future là hai tương lai khác nhau.** Write future báo kết quả ghi local; `reply` chỉ thành công khi có response hợp lệ từ peer.

### 9.3. Timeout không có nghĩa thao tác bên kia đã bị hủy

Khi timeout, peer vẫn có thể xử lý request hoặc đã commit nghiệp vụ. `tryFailure(new TimeoutException(...))` chỉ thay trạng thái chờ **ở client**. Nếu tự động retry, cần deadline tổng và idempotency/correlation ID để tránh nhân đôi side effect.

Với `ByteBuf` đang giữ cho request pending, cần biết khi nào ownership đã chuyển vào `writeAndFlush`; không release cùng buffer từ timeout nếu Netty đã nhận quyền sở hữu. Nếu giữ một bản copy riêng cho retry, cần giải phóng nó khi request terminal.

## 10. CompletableFuture và công việc blocking ở bên ngoài EventLoop

Một vấn đề thực tế: handler cần tra cứu database bằng JDBC đồng bộ. Làm thế này sẽ làm nghẽn toàn bộ event loop:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String key) {
    String value = jdbcRepository.findByKey(key); // SAI nếu blocking.
    ctx.writeAndFlush(value + "\n");
}
```

Cũng không đúng nếu dùng async API rồi **join** ngay trên event loop:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String key) {
    String value = CompletableFuture
        .supplyAsync(() -> jdbcRepository.findByKey(key), ioPool)
        .join(); // SAI: vẫn chờ blocking trên EventLoop.
    ctx.writeAndFlush(value + "\n");
}
```

Ở đây, công việc đã được chuyển sang thread pool nhưng event loop vẫn bị giữ lại chờ kết quả. Với `CompletableFuture.join()`, Netty không nhất thiết phát hiện blocking để ném `BlockingOperationException`.

### 10.1. Offload rồi đưa kết quả về executor sở hữu

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncLookupHandler
        extends SimpleChannelInboundHandler<String> {

    private final Executor blockingIoPool;
    private final LookupRepository repository;

    public AsyncLookupHandler(
            Executor blockingIoPool,
            LookupRepository repository) {
        this.blockingIoPool = blockingIoPool;
        this.repository = repository;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) {
        // Chỉ truyền String immutable ra thread pool, không giữ ByteBuf inbound.
        CompletableFuture<String> query;
        try {
            query = CompletableFuture.supplyAsync(
                () -> repository.findBlocking(key),
                blockingIoPool
            );
        } catch (RejectedExecutionException rejected) {
            ctx.fireExceptionCaught(rejected);
            return;
        }

        query.whenComplete((value, failure) -> {
            // Callback có thể đến từ thread khác; đưa về owner executor.
            try {
                ctx.executor().execute(() -> {
                    if (!ctx.channel().isActive()) {
                        return; // Kết nối đã đóng, bỏ kết quả đến muộn.
                    }

                    if (failure != null) {
                        ctx.fireExceptionCaught(failure);
                        return;
                    }

                    ctx.writeAndFlush(value + "\n")
                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // Dịch vụ đang dừng: log/metrics và cleanup ở tầng quản lý.
                // Không chờ executor được khởi động lại trong callback này.
            }
        });
    }

    public interface LookupRepository {
        String findBlocking(String key);
    }
}
```

**Vòng đời cần có ở ứng dụng thực tế:**

- `blockingIoPool` là một executor được quản lý cấp ứng dụng, với kích thước và hàng đợi có giới hạn; không tạo một thread pool mới cho mỗi kết nối.
- Kết quả có thể đến sau timeout hoặc sau `channelInactive`. Nếu nghiệp vụ có deadline, phải dùng trạng thái request/cancellation token để ngăn response muộn.
- Nếu inbound là `ByteBuf` thay vì `String`, không chuyển reference sang thread khác khi handler sẽ auto-release nó. Cần copy/retain và release có kiểm soát.
- Việc offload **không tự giải quyết** quá tải: đặt quota task, giới hạn outstanding work và kết hợp backpressure.
- Nếu executor bị từ chối task hoặc đang shutdown, phải có chính sách fail request và giải phóng resource; ví dụ trên chỉ minh họa nhánh callback.

### 10.2. Thread của CompletableFuture không mặc định là EventLoop

`thenApply`, `whenComplete` và các callback không có hậu tố `Async` có thể chạy trên thread hoàn tất future hoặc thread đăng ký khi future đã sẵn kết quả. Với các biến thể `thenApplyAsync`, công việc được gửi tới executor được chỉ định hoặc executor mặc định.

Do đó, **không sửa trực tiếp state per-channel từ một thread callback tùy ý**. Khi cần thay đổi pipeline, session, map pending do event loop sở hữu hoặc gửi kết quả, hãy marshal về `ctx.executor()` hoặc `channel.eventLoop()` phù hợp. Cũng không gọi `ctx.executor().execute(...)` vô hạn khi downstream chậm hoặc channel đã đóng.

## 11. Cancellation, shutdown và các tương lai còn pending

Hủy future, đóng channel và shutdown event loop là các thao tác liên quan nhưng **không đồng nhất**.

| Thao tác | Tác động cần hiểu | Không được giả định |
| --- | --- | --- |
| `scheduled.cancel(false)` | Yêu cầu hủy timer chưa cần thực thi/lượt sau | Hành động đã chạy được hoàn tác |
| `promise.tryFailure(cause)` | Kết thúc promise của một operation | Request đã gửi qua mạng bị thu hồi |
| `channel.close()` | Bắt đầu đóng channel | Peer đã nhận mọi byte pending |
| `group.shutdownGracefully()` | Bắt đầu dừng các executor trong group | Mọi pending request nghiệp vụ đã tự hoàn tất |
| `future.cancel(...)` | Yêu cầu hủy future nếu được hỗ trợ | Mọi thao tác hệ thống bên dưới được ngừng ngay |

### 11.1. Nếu Channel đóng trước khi Promise hoàn tất

Giả sử handler lưu nhiều request đang đợi response. Trong `channelInactive`, phải hoàn tất/fail những request còn pending theo chính sách, hủy timeout task tương ứng và xóa map. Không để những thread/callback khác tiếp tục chờ mãi.

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    pendingResponses.closeAll();
    ctx.fireChannelInactive();
}
```

Nếu một callback kết quả từ worker pool đến muộn, nó phải kiểm tra channel còn active và request còn pending, không ghi lên channel mới hoặc làm hoàn tất lại promise cũ.

### 11.2. Đừng chờ shutdown từ chính event loop đang shutdown

Một callback event loop không nên làm:

```java
group.shutdownGracefully().syncUninterruptibly(); // SAI trong EventLoop.
```

Việc shutdown cần event loop hoàn tất công việc và kết thúc; chờ kết quả shutdown ngay bên trong chính event loop có thể tạo deadlock. Thay vào đó, gọi shutdown và đăng ký listener nếu cần quan sát:

```java
group.shutdownGracefully().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Shutdown failed: " + future.cause());
    }
});
```

Trong thread điều phối **bên ngoài** group, chờ shutdown future có thể phù hợp nếu cần bảo đảm tiến trình đã dừng trước khi kết thúc. Nếu ứng dụng có nhiều group hoặc pool, thứ tự shutdown và drain I/O phải được thiết kế có chủ đích.

## 12. Backpressure, ByteBuf và TLS: khi Future chưa hoàn tất

Trên một TCP connection có client đọc chậm, `ctx.writeAndFlush(msg)` có thể trả về future chưa hoàn tất vì dữ liệu còn pending. **Chờ future bằng `sync()` trong handler không giúp write hoàn tất nhanh hơn**; nó cướp mất thời gian event loop cần dùng để ghi.

Thay vào đó:

- Theo dõi `channel.isWritable()` và `channelWritabilityChanged()`.
- Dùng `WRITE_BUFFER_WATER_MARK` để có tín hiệu về áp lực pending writes phía Netty.
- Giới hạn số message và byte chưa hoàn tất theo channel; giảm tốc hoặc ngừng producer khi vượt quota.
- Gắn listener vào future để cập nhật bộ đếm pending, xử lý lỗi, dọn request.
- Đừng giữ `ByteBuf` sau khi chuyển ownership vào đường outbound, trừ khi chủ động retain/copy với release tương ứng.

Ví dụ:

```java
ByteBuf outgoing = ctx.alloc().buffer();
outgoing.writeBytes(new byte[]{1, 2, 3});

ctx.writeAndFlush(outgoing).addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("write failed: " + future.cause());
        ctx.close();
    }
});

// Không outgoing.release() ở đây sau khi đã giao ownership cho Netty.
// Không future.sync() để đợi buffer được ghi.
```

Nếu `SimpleChannelInboundHandler<ByteBuf>` muốn gửi lại buffer inbound, cần `retain()`/`retainedDuplicate()` đúng cách trước khi callback auto-release message. Listener không tự biến một buffer đã release thành hợp lệ.

### TLS và future khác nhau

Với `SslHandler`, future liên quan **TLS handshake** và future liên quan **write message** là hai loại kết quả có ý nghĩa khác nhau. Trên TLS client, phải kiểm tra handshake thành công và xác minh chứng chỉ/hostname theo chính sách; một write future thành công không chứng minh handshake hoặc xác thực ứng dụng đã đạt yêu cầu.

Khi pipeline có TLS, vẫn không gọi `handshakeFuture().sync()` từ event loop; dùng listener:

```java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);
if (ssl != null) {
    ssl.handshakeFuture().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
```

Code minh họa. Khi cần gửi ứng dụng **chỉ sau khi handshake thành công**, đặt hành động gửi trong listener thành công và xử lý timeout/failure; đừng dùng một lượt `sleep()` để “đợi TLS ổn định”.

## 13. TCP và UDP: Future thành công không phải xác nhận đầu xa

Với TCP, `ChannelFuture` của `writeAndFlush` phản ánh thao tác ghi ở phía local, không phải response của ứng dụng peer.

Với UDP, `writeAndFlush(DatagramPacket)` trả về future cũng chỉ quan sát thao tác gửi datagram ở phía local. UDP **không có bảo đảm giao gói**, và một datagram đã được gửi vẫn có thể mất, trùng hoặc đến sai thứ tự.

Do đó, cả TCP và UDP đều có thể cần **Promise riêng cho ACK ứng dụng** nếu protocol đòi hỏi xác nhận xử lý. Đặc biệt với UDP, retry và timer không được nhầm với Netty write future.

| Sự kiện | TCP | UDP |
| --- | --- | --- |
| Write future thành công | Ghi local hoàn tất theo Netty | Gửi datagram local hoàn tất theo Netty |
| Có ranh giới message transport | Không; byte stream | Có; từng datagram |
| Đầu xa đã xử lý nghiệp vụ | Chỉ kết luận nếu có response/ACK phù hợp | Tương tự |
| Có thể chờ blocking trên EventLoop không? | **Không** | **Không** |
| Khi có deadline ACK | Dùng Promise/state per-request | Dùng Promise/state per-datagram hoặc transaction |

## 14. Kiểm thử không chặn EventLoop với EmbeddedChannel

Một bài test có thể chứng minh logic listener chạy sau khi task hoàn tất mà **không gọi `sync()`/`await()`**. Không nên viết test “cố tình deadlock thật” làm treo test runner; thay vào đó xác minh việc điều phối bằng task queue và future.

### 14.1. Test Promise completion không chặn

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class PromiseEventLoopTest {
    @Test
    void listenerObservesResultAfterEventLoopRunsTask() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicReference<String> observed = new AtomicReference<>();

        try {
            Promise<String> promise = channel.eventLoop().newPromise();

            promise.addListener(done -> {
                if (done.isSuccess()) {
                    observed.set((String) done.getNow());
                }
            });

            channel.eventLoop().execute(
                () -> promise.trySuccess("READY"));

            // Không gọi promise.sync()/await()/get() trên EventLoop.
            channel.runPendingTasks();

            assertTrue(promise.isSuccess());
            assertEquals("READY", observed.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Trong ví dụ, `runPendingTasks()` là API hỗ trợ của `EmbeddedChannel` để kích hoạt xử lý task trong bộ kiểm thử; **không phải thao tác chờ blocking cần đưa vào production handler**.

### 14.2. Test lỗi Promise với listener

```java
@Test
void listenerObservesFailureWithoutAwait() {
    EmbeddedChannel channel = new EmbeddedChannel();
    AtomicReference<Throwable> failure = new AtomicReference<>();

    try {
        Promise<String> promise = channel.eventLoop().newPromise();
        promise.addListener(done -> {
            if (!done.isSuccess()) {
                failure.set(done.cause());
            }
        });

        IllegalStateException expected =
            new IllegalStateException("demo failure");

        channel.eventLoop().execute(
            () -> promise.tryFailure(expected));

        channel.runPendingTasks();

        assertTrue(promise.isDone());
        assertFalse(promise.isSuccess());
        assertSame(expected, failure.get());
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Snippet thứ hai là một method bổ sung trong cùng class test, sử dụng các import từ ví dụ trước.

### 14.3. Test inbound và outbound bằng listener

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class NonBlockingWriteTest {
    @Test
    void writeFutureUsesListenerWithoutSync() {
        AtomicBoolean writeCompleted = new AtomicBoolean();

        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ctx.writeAndFlush("ACK\n").addListener(done -> {
                        if (done.isSuccess()) {
                            writeCompleted.set(true);
                        }
                    });
                    ctx.fireChannelRead(msg);
                }
            }
        );

        try {
            channel.writeInbound("PING");
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            try {
                assertNotNull(outbound);
                assertEquals("ACK\n",
                    outbound.toString(StandardCharsets.UTF_8));
                assertTrue(writeCompleted.get());
            } finally {
                if (outbound != null) {
                    outbound.release();
                }
            }

            // Inbound message được forward nên test lấy ra để tiêu thụ.
            assertEquals("PING", channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Đoạn test này xác minh pipeline và future listener; **không chứng minh socket TCP trên kernel đã gửi/nhận đúng thời gian**. Với TLS, backpressure và mạng thật, cần kiểm thử tích hợp và đo tải riêng.

### 14.4. Ma trận test đề xuất

| Tình huống | Kỳ vọng |
| --- | --- |
| Promise được hoàn tất bởi task cùng EventLoop | Listener quan sát kết quả, không có blocking |
| Promise thất bại | Listener nhận `cause()`, request không treo |
| Response đến trước timeout | Chỉ success, timeout được hủy/không gây tác động |
| Timeout đến trước response | Chỉ failure, response muộn bị bỏ qua đúng cách |
| Channel đóng khi còn pending | Tất cả request được fail/cancel theo policy |
| Write future thất bại | Listener xử lý lỗi và giải phóng resource |
| Executor ngoài trả kết quả sau khi channel đóng | Không ghi vào channel cũ, không revive session |
| Executor ngoài bị từ chối task | Không rò rỉ promise, queue hay ByteBuf |
| Client đọc chậm | Không block event loop, pending write có giới hạn |
| Nhiều Channel trên một EventLoop | Một request chậm không làm treo callback của channel khác |
| TLS handshake thất bại | Listener nhận lỗi, không gửi nghiệp vụ sai trạng thái |
| UDP datagram send thành công | Không đánh đồng với ACK của peer |

## 15. Chẩn đoán BlockingOperationException và event-loop starvation

Khi thấy stack trace có `BlockingOperationException` hoặc request “đứng im” sau `channelRead`, nên tìm các call path:

- `ChannelFuture.sync()`, `await()`, `get()` bên trong handler hoặc listener.
- `Promise.syncUninterruptibly()` khi producer cũng chạy trên cùng executor.
- `CompletableFuture.join()`, `FutureTask.get()`, `CountDownLatch.await()`, `Thread.sleep()`.
- Đoạn code gọi JDBC/HTTP đồng bộ hoặc lock gây chờ dài.
- Busy spin kiểm tra `isDone()` cho tới khi future hoàn tất.
- Callback muốn `shutdownGracefully().sync()` ngay từ event loop cần shutdown.

### 15.1. Một phương pháp điều tra có hệ thống

1. **Xác định thread đang bị giữ:** log tên thread, channel ID và callback đang chạy, không log payload nhạy cảm.
2. **Xác định Future thuộc về ai:** future từ bind/connect/write/TLS, Promise nghiệp vụ hay future của executor khác?
3. **Xác định người hoàn tất:** event loop hiện tại, event loop khác, worker pool hay callback từ peer?
4. **Vẽ phụ thuộc:** nếu callback đang giữ EventLoop A nhưng kết quả cần task cũng chạy trên A, đó là vòng chờ.
5. **Thay chờ bằng listener:** kiểm tra nhánh success/failure/timeout và logic cleanup.
6. **Đo event-loop lag:** theo dõi callback duration, queue delay, số task pending và thời gian timeout thực tế.
7. **Kiểm thử nhiều kết nối:** mô phỏng peer chậm, request muộn, đóng channel giữa chừng và executor rejection.

Ví dụ log hữu ích trong một handler:

```java
boolean onOwnerExecutor = ctx.executor().inEventLoop();
System.out.println("handler executor thread=" +
    Thread.currentThread().getName() +
    ", inEventLoop=" + onOwnerExecutor);
```

Đây là kiểm tra ngữ cảnh; **không phải** giải pháp để bỏ qua deadlock bằng cách gọi `sync()` nếu `inEventLoop()` đang false. Thread hiện tại có thể vẫn đang phục vụ request hoặc resource quan trọng khác và không phù hợp bị block.

### 15.2. Đừng “sửa” bằng cách tạo một Thread mới cho mỗi request

Tạo một thread chỉ để chờ Future rồi báo lại có thể tránh block event loop ngay lập tức, nhưng làm ứng dụng tiêu tốn nhiều thread, stack memory và khó kiểm soát khi số request lớn. Nên ưu tiên continuation/listener. Nếu buộc tích hợp thư viện blocking, dùng executor **được quản lý và có giới hạn**, cùng chính sách timeout, backpressure và shutdown.

## 16. Nguyên tắc thiết kế có thể đưa vào code review

| Câu hỏi review | Thiết kế tốt |
| --- | --- |
| Callback có gọi `sync/await/get/join` không? | Không chờ blocking trên EventLoop |
| Future sẽ do executor nào hoàn tất? | Xác định owner, không tạo vòng chờ |
| Có xử lý cả failure và cancellation không? | Có, không chỉ nhánh success |
| Request có deadline và cleanup không? | Có timeout/close handling và single terminal state |
| Listener có làm việc blocking không? | Không; callback ngắn và chuyển việc nặng ra executor phù hợp |
| Callback từ worker pool có sửa channel/session trực tiếp không? | Marshal về owner executor và kiểm tra session còn hợp lệ |
| Write future bị hiểu nhầm là ACK không? | Phân biệt kết quả local write và response nghiệp vụ |
| ByteBuf được giữ qua async boundary không? | Có retain/copy/release/ownership rõ ràng |
| Khi channel không writable thì producer xử lý thế nào? | Có quota, backpressure và chính sách quá tải |
| Khi channel đóng thì Promise còn pending ra sao? | Fail/cancel, giải phóng timer và resource |
| Có test completion order/timeout race không? | Test cả success-before-timeout và timeout-before-success |

### Bốn quy tắc ngắn gọn

1. **EventLoop xử lý sự kiện, không ngồi chờ Future.**
2. **Listener/continuation xử lý kết quả; Promise biểu diễn trạng thái hoàn tất một lần.**
3. **Tác vụ blocking chạy ở executor phù hợp, kết quả quay lại owner executor đúng vòng đời.**
4. **Write future không phải ACK; timeout/cancellation không xóa tác động đã xảy ra ở peer.**

## 17. Câu hỏi tự kiểm tra và bài tập

1. Vì sao gọi `promise.sync()` ngay sau `ctx.executor().execute(() -> promise.trySuccess(...))` trong cùng `channelRead` có thể deadlock?
2. `BlockingOperationException` chứng minh điều gì, và tại sao đổi sang `CompletableFuture.join()` không khắc phục được lỗi thiết kế?
3. `future.isDone()` khác `future.await()` ở chỗ nào?
4. Trong một TCP server, khi nào `bootstrap.bind(...).sync()` là hợp lý và khi nào nó nguy hiểm?
5. Vì sao một write future thành công không chứng minh phía server đã xử lý request?
6. Nếu Promise bị timeout cùng lúc response tới, bạn nên dùng `setSuccess` hay `trySuccess`? Cần trạng thái pending như thế nào?
7. Nếu callback `CompletableFuture.whenComplete` chạy trên worker thread, phải làm gì trước khi sửa session của channel?
8. Trong `SimpleChannelInboundHandler<ByteBuf>`, vì sao không nên giữ trực tiếp buffer inbound qua `CompletableFuture` mà không retain/copy?
9. Khi một handler cần JDBC blocking, vì sao `supplyAsync(...).join()` vẫn không an toàn?
10. Nếu peer đọc chậm và write future chưa hoàn tất, tại sao việc gọi `sync()` làm tình hình xấu hơn?
11. Khi channel inactive, tracker Promise cần xử lý timer và request còn pending thế nào?
12. Vì sao một Promise hoàn tất thất bại ở client không đồng nghĩa giao dịch phía server đã bị rollback?
13. Khi shutdown group, có nên gọi `shutdownGracefully().syncUninterruptibly()` từ callback của chính group đó không? Vì sao?
14. Test `EmbeddedChannel` có thể xác minh điều gì về listener và queue task, và điều gì vẫn cần socket integration test?
15. Với một UDP request có ACK do ứng dụng định nghĩa, tại sao không sử dụng future của `writeAndFlush(DatagramPacket)` làm Future hoàn tất giao dịch?

**Thực hành:** tạo một `EmbeddedChannel` có handler nhận `PING`, lên lịch task hoàn tất Promise và đăng ký listener gửi `PONG` mà không gọi bất kỳ method chờ blocking nào trong handler. Viết test cho nhánh thành công, nhánh thất bại và channel đóng trước khi task hoàn tất. Tiếp theo, thêm tracker theo request ID với timeout; chạy test theo hai thứ tự *response trước timeout* và *timeout trước response*, xác nhận chỉ có một kết quả terminal. Cuối cùng, tích hợp một repository blocking giả lập trên bounded executor, đưa kết quả về event loop, rồi kiểm thử tình huống executor quá tải và client đọc chậm.

## 18. Ghi nhớ

**Không chờ Future bằng thao tác blocking trong chính EventLoop phải thực thi công việc hoàn tất Future đó.** Một lời `sync/await/get/join` có thể làm event loop không còn cơ hội xử lý I/O, task, timer hoặc callback cần thiết; Netty có thể phát hiện và báo `BlockingOperationException`, nhưng các cách chờ khác vẫn có thể treo thật. Trong handler, hãy sử dụng `addListener`, Promise hoàn tất một lần, timeout có state rõ ràng và continuation bất đồng bộ. Khi cần tích hợp thao tác blocking, offload sang executor có giới hạn và chuyển kết quả về đúng owner executor. Luôn phân biệt Future của write/bind/connect với ACK nghiệp vụ, quản lý `ByteBuf`, backpressure và cleanup khi channel đóng. Khả năng xử lý đúng kết quả **mà không chiếm EventLoop** là nền tảng để server Netty phục vụ nhiều kết nối ổn định.
