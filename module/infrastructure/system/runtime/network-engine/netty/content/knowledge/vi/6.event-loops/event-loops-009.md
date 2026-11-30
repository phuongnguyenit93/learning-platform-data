# Gửi công việc vào EventLoop từ luồng khác

> **Chương:** EventLoop  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline/handler, codec, transport TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`. Bài này tập trung vào việc **đưa công việc từ thread khác về đúng executor sở hữu Channel/handler**, không chặn vòng xử lý I/O.

Giả sử một TCP server Netty nhận lệnh, chuyển công việc nặng sang pool xử lý nghiệp vụ, rồi gửi kết quả qua socket. Công việc hoàn thành ở **worker thread**, trong khi các sự kiện I/O và trạng thái riêng của kết nối thường được xử lý trên **EventLoop**. Nếu cập nhật trạng thái phiên từ cả hai nơi tùy tiện, ứng dụng rất dễ gặp race condition, phản hồi sai thứ tự hoặc ghi vào Channel đã đóng.

Cách tiếp cận có chủ đích là: **offload công việc blocking ra khỏi EventLoop, sau đó lập lịch bước cần thao tác trạng thái kết nối về executor phù hợp**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một `EventLoop` thường phục vụ nhiều `Channel` và vì sao không nên giữ thread của nó để làm việc blocking.
2. Phân biệt `channel.eventLoop()`, `ctx.executor()`, `EventLoopGroup.next()` và `EventExecutorGroup` trong bài toán gửi task.
3. Dùng `execute(...)` để xếp công việc từ thread khác; dùng `schedule(...)` hoặc `scheduleAtFixedRate(...)` cho tác vụ có thời gian.
4. Thiết kế đường đi từ `channelRead0` → executor nghiệp vụ → EventLoop → `writeAndFlush` với kiểm tra vòng đời Channel.
5. Phân biệt **thread confinement** với **thread safety**, hiểu giới hạn bảo toàn thứ tự của nhiều kết quả bất đồng bộ.
6. Quản lý ownership của `ByteBuf`, hạn mức hàng đợi, `RejectedExecutionException` và backpressure khi chuyển thread.
7. Viết ví dụ TCP Netty 4.x và kiểm thử logic lập lịch bằng `EmbeddedChannel`.

## 2. Vì sao cần gửi việc từ thread khác?

Netty áp dụng mô hình event-driven: một nhóm `EventLoop` xử lý sự kiện I/O và các task liên quan đến các `Channel` được đăng ký. Trong cấu hình TCP NIO phổ biến, một child `SocketChannel` thường gắn với **một EventLoop** trong thời gian đăng ký; EventLoop đó có thể phục vụ **nhiều** Channel.

```mermaid
flowchart LR
    C1["Channel A"] --> EL["Worker EventLoop #1"]
    C2["Channel B"] --> EL
    C3["Channel C"] --> EL
    EL --> P["Pipeline callbacks / I/O events"]
    P --> W["Blocking worker pool"]
    W -->|submit completion| EL
```

Nếu một handler trên EventLoop gọi `Thread.sleep(500)`, một truy vấn JDBC đồng bộ mất 500 ms hoặc `Future.get()` để đợi kết quả, **các Channel khác cùng EventLoop cũng có thể phải chờ**. Chuyển công việc chậm sang executor khác giúp EventLoop quay lại xử lý socket.

Tuy nhiên, sau khi worker trả về, ứng dụng thường cần thực hiện bước gắn với Channel: kiểm tra kết nối còn sống, cập nhật state của phiên, ghi phản hồi, kết thúc request hay tiếp tục đọc. Thay vì để worker trực tiếp đụng mọi trạng thái, ta có thể **post một `Runnable` về executor sở hữu state đó**.

Ví dụ trình tự:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant P as Business worker pool
    C->>E: TCP request
    E->>E: Frame decode → command
    E->>P: Submit slow business task
    Note over E: EventLoop tiếp tục I/O của các Channel khác
    P-->>P: Business result
    P->>E: execute(() → xử lý completion)
    E->>E: Kiểm tra Channel còn active
    E->>E: Cập nhật session/ghi response
    E-->>C: TCP response
```

Đường mũi tên từ worker về EventLoop là **xếp tác vụ**, không phải một cuộc gọi đồng bộ chờ EventLoop xử lý xong.

## 3. Có thể gửi task vào đâu?

### 3.1. `channel.eventLoop()` — EventLoop gắn với Channel

Sau khi `Channel` đã đăng ký, `channel.eventLoop()` trả về `EventLoop` phục vụ Channel đó. Gửi task:

```java
EventLoop loop = channel.eventLoop();

loop.execute(() -> {
    // Thực thi bởi EventLoop của Channel.
    if (channel.isActive()) {
        channel.writeAndFlush(message);
    }
});
```

Đây là cách thể hiện rõ ý định **chuyển về luồng I/O của Channel**. Ví dụ giả định `channel` đang được đăng ký và `message` có ownership hợp lệ. `execute` xếp task để thực thi; nó **không hứa task đã chạy xong khi phương thức trả về**.

### 3.2. `ctx.executor()` — executor được gắn với handler context

`ChannelHandlerContext` có một `EventExecutor` trả về bởi `ctx.executor()`. Khi handler được thêm bình thường bằng `pipeline.addLast(handler)`, executor này thường chính là EventLoop của Channel. Tuy nhiên, Netty cho phép gắn handler với một `EventExecutorGroup` riêng:

```java
pipeline.addLast(businessGroup, "business", businessHandler);
```

Khi đó, `ctx.executor()` có thể là **executor thuộc `businessGroup`**, khác với `channel.eventLoop()`.

Điều này rất quan trọng:

- Muốn thao tác ở **EventLoop của Channel**, chọn `channel.eventLoop()`.
- Muốn tiếp tục công việc trên **cùng executor đang chạy callback của một handler**, thường chọn `ctx.executor()`.
- Khi handler có state riêng và đã được gắn custom executor, đưa kết quả về `channel.eventLoop()` không mặc nhiên bảo đảm serialization với các callback của handler trên executor kia.

Không dùng `ctx.executor()` và `channel.eventLoop()` như hai tên gọi luôn đồng nghĩa. Hãy biết handler được lắp pipeline với executor nào.

### 3.3. `eventLoopGroup.next()` không có nghĩa “EventLoop của Channel hiện tại”

`EventLoopGroup.next()` chọn một `EventLoop` từ group để đăng ký hoặc gửi công việc chung. Nó **không bảo đảm** trả về EventLoop đang quản lý một Channel cụ thể.

```java
EventLoop arbitrary = workerGroup.next(); // Có thể là loop khác.
EventLoop owner = channel.eventLoop();     // Loop gắn với Channel.
```

Nếu cần cập nhật state của Channel theo quy tắc thread confinement, dùng `owner` hoặc executor của handler đã thiết kế để sở hữu state ấy. Không lấy một EventLoop bất kỳ chỉ vì nó nằm trong cùng group.

### Bảng chọn executor

| Trường hợp | Nơi thích hợp | Lý do |
| --- | --- | --- |
| Tác vụ chạm state riêng của Channel trên I/O loop | `channel.eventLoop()` | Gắn đúng Channel |
| Tiếp tục callback của handler được gắn custom executor | `ctx.executor()` | Giữ cùng executor như handler callback |
| Tác vụ blocking JDBC/HTTP/file | Executor chuyên biệt có giới hạn | Tránh giữ EventLoop |
| Tác vụ không gắn Channel cụ thể | Executor nghiệp vụ hoặc group được chọn có chủ đích | Không cần affinity tới Channel |
| Đăng ký timeout gắn với một Channel | `ctx.executor().schedule(...)` hoặc `channel.eventLoop().schedule(...)` phù hợp ownership | Callback thời gian chạy trên executor đã chọn |

## 4. `execute(...)` hoạt động thế nào?

`EventLoop`/`EventExecutor` hỗ trợ `execute(Runnable)`. Khi được gọi từ một thread khác, executor có thể xếp task vào hàng đợi an toàn cho nhiều thread; EventLoop sẽ lấy task để chạy theo lịch xử lý I/O và task của nó.

```text
Business thread                         Channel EventLoop
----------------------------------      -------------------------------
create immutable result
loop.execute(task)
  └── enqueue task -------------------> task queue
return to business thread               process I/O / other tasks
                                       take task
                                       update Channel/session state
                                       write response
```

Điểm cần nhớ:

1. **`execute` không chờ kết quả.** Nó chỉ yêu cầu executor nhận task; nếu executor đang shutdown, lời gọi có thể bị từ chối.
2. **Task không có độ trễ hoàn thành cố định.** EventLoop còn xử lý I/O và những task khác. Không dùng nó như cơ chế realtime.
3. **Task nhỏ, không blocking.** Nếu chuyển một đoạn `Thread.sleep` vào EventLoop bằng `execute`, vấn đề blocking vẫn còn nguyên.
4. **Không tạo thread mới cho mỗi task.** Gửi `execute` là giao việc cho executor hiện có, không phải gọi `new Thread(...)`.
5. **Đối tượng truyền qua biên thread cần có ownership rõ ràng.** Ưu tiên dữ liệu đã decode và bất biến, ví dụ `String`, DTO immutable, thay vì giữ một `ByteBuf` sắp được auto-release.
6. **Không gọi `Future.get()` trên EventLoop để chờ task mình vừa gửi.** Điều đó có thể tạo deadlock hoặc làm tắc I/O.

### `inEventLoop()` giúp điều gì?

`EventLoop.inEventLoop()` cho biết code hiện đang chạy trên thread của EventLoop được hỏi hay không. Dùng để kiểm tra giả định:

```java
EventLoop owner = channel.eventLoop();

if (owner.inEventLoop()) {
    updateChannelState();    // Đã ở đúng thread.
} else {
    owner.execute(this::updateChannelState);
}
```

Đoạn này giả định `updateChannelState` là phương thức do ứng dụng định nghĩa, và trạng thái đó **thực sự thuộc EventLoop của Channel**. Một số hệ thống cố tình luôn enqueue để tránh reentrancy và thống nhất thứ tự; việc chọn chạy trực tiếp hay enqueue phải theo hợp đồng của handler.

`inEventLoop()` cũng hữu ích trong môi trường thử nghiệm để phát hiện code vô tình chạy ở worker thread.

## 5. Ví dụ tối thiểu: worker chuyển kết quả về đúng EventLoop

Giả sử một callback bất đồng bộ chạy trên thread ngoài Netty, trả kết quả dạng `String`:

```java
void onBusinessResult(ChannelHandlerContext ctx, String result) {
    EventLoop owner = ctx.channel().eventLoop();
    try {
        owner.execute(() -> {
            // Kết nối có thể đã đóng trong lúc task chờ.
            if (!ctx.channel().isActive()) {
                return;
            }
            ctx.writeAndFlush(result + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException stopped) {
        // EventLoop có thể đang tắt. Ghi metric/cancel task tùy chính sách.
        // Không lập lịch vô hạn hay block ở đây để "đợi loop sống lại".
    }
}
```

Những import chính:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import java.util.concurrent.RejectedExecutionException;
```

**Ý nghĩa của từng bước:**

- `owner.execute(...)` là ranh giới chuyển thread; worker không phải chờ ghi xong.
- Kiểm tra `isActive()` **trong task**, vì kết nối có thể đóng sau khi task được enqueue.
- `ctx.writeAndFlush(...)` đi qua pipeline outbound; encoder phải được đặt đúng thứ tự.
- Listener được gọi khi thao tác ghi hoàn tất hoặc thất bại theo Netty; **thành công không chứng minh peer đã xử lý** kết quả.
- `RejectedExecutionException` cần được xử lý, nhất là lúc shutdown hoặc executor từ chối task. Phải giải phóng tài nguyên worker còn sở hữu nếu có.
- `String` ở đây là dữ liệu không sử dụng reference counting; nếu đổi thành `ByteBuf`, phải quản lý release khi Channel đóng hoặc submit bị từ chối.

Nếu handler dùng custom executor, hãy xem lại mục 3.2 trước khi chọn owner: trạng thái của handler có thể thuộc `ctx.executor()`, còn EventLoop quản lý I/O của Channel.

## 6. Ví dụ TCP Netty 4.x: offload thao tác chậm rồi gửi về EventLoop

Ví dụ sau có thể đặt trong một file `OffloadedCommandServer.java`. Server nhận **mỗi dòng UTF-8 là một request**, chuyển xử lý mô phỏng blocking sang một pool có hàng đợi hữu hạn, rồi đưa bước ghi phản hồi về executor của handler. Pipeline của ví dụ **không gắn custom `EventExecutorGroup`**, nên `ctx.executor()` là EventLoop của child Channel.

Code này được thiết kế để minh họa ranh giới thread và xử lý cơ bản khi bị quá tải; chưa có cơ chế đảm bảo thứ tự phản hồi cho nhiều request đồng thời trên một kết nối.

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
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OffloadedCommandServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // Pool nghiệp vụ có giới hạn: tránh queue vô hạn gây tăng bộ nhớ.
        ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
            4,
            4,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new CommandHandler(businessPool));
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            // Chờ ngắn trên thread main, không block EventLoop callbacks.
            businessPool.shutdown();
            if (!businessPool.awaitTermination(10, TimeUnit.SECONDS)) {
                businessPool.shutdownNow();
            }
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Mỗi Channel có một instance handler; không có state mutable dùng chung.
    public static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        private final ThreadPoolExecutor businessPool;

        public CommandHandler(ThreadPoolExecutor businessPool) {
            this.businessPool = businessPool;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String command) {
            // command là String độc lập; không giữ ByteBuf inbound.
            try {
                CompletableFuture
                    .supplyAsync(() -> blockingWork(command), businessPool)
                    .whenComplete((result, failure) -> {
                        // Callback completion có thể chạy từ thread bất kỳ.
                        try {
                            ctx.executor().execute(() -> {
                                // Trong pipeline mặc định: ctx.executor()
                                // chính là EventLoop của Channel này.
                                if (!ctx.channel().isActive()) {
                                    return;
                                }

                                String response = failure == null
                                    ? result
                                    : "ERR processing_failed";

                                ctx.writeAndFlush(response + "\n")
                                   .addListener(
                                       ChannelFutureListener.CLOSE_ON_FAILURE);
                            });
                        } catch (RejectedExecutionException stopped) {
                            // EventLoop có thể đã dừng khi job hoàn tất.
                            // String không cần release; log/metric tại đây.
                        }
                    });
            } catch (RejectedExecutionException overloaded) {
                // Pool đã đầy. Phản hồi ở chính EventLoop của handler.
                ctx.writeAndFlush("ERR server_busy\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        private static String blockingWork(String command) {
            // MÔ PHỎNG độ trễ I/O chặn; tuyệt đối không gọi trong EventLoop.
            try {
                Thread.sleep(50);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Business task interrupted", interrupted);
            }

            if (command.equals("PING")) {
                return "PONG";
            }
            if (command.startsWith("ECHO ")) {
                return command.substring("ECHO ".length());
            }
            return "ERR unknown_command";
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Đọc ví dụ theo thời điểm

1. **Nhận request:** Transport TCP đọc byte, `LineBasedFrameDecoder` tách message theo `\n`, `StringDecoder` tạo `String`. `channelRead0` đang chạy trên EventLoop.
2. **Bàn giao việc:** `CompletableFuture.supplyAsync(..., businessPool)` xếp tác vụ `blockingWork` vào pool riêng. Callback `channelRead0` kết thúc nhanh để EventLoop phục vụ Channel khác.
3. **Xử lý trong worker:** `blockingWork` mô phỏng I/O chậm bằng `Thread.sleep`, nhưng **chỉ ở business pool**. Trong ứng dụng thực, thay bằng service nghiệp vụ; ưu tiên API bất đồng bộ khi có.
4. **Nhận completion:** `whenComplete` có thể chạy ở worker hoặc một thread hoàn thành future; nếu future đã hoàn tất khi callback được đăng ký, nó thậm chí có thể chạy ngay trong thread đăng ký. Vì vậy **không giả định thread của `whenComplete` là EventLoop**.
5. **Đưa kết quả về executor sở hữu handler:** `ctx.executor().execute(...)` xếp đoạn kiểm tra Channel/ghi phản hồi cho executor đã thiết kế; trong ví dụ chính là EventLoop của Channel.
6. **Ghi qua pipeline:** `StringEncoder` ở trước `CommandHandler` nên `ctx.writeAndFlush(String)` được chuyển thành UTF-8 trước khi ra socket. Ký tự `\n` của response giúp client tách message.
7. **Dọn tài nguyên:** Khi server kết thúc, `businessPool` được yêu cầu shutdown, sau đó các nhóm EventLoop shutdown. Không dùng `awaitTermination` hay `sync()` trong callback EventLoop.

### Các giới hạn cần nói rõ

- `Thread.sleep(50)` là mô phỏng blocking, **không phải kỹ thuật xử lý nghiệp vụ**.
- Pool có giới hạn tổng hàng đợi nhưng **chưa có giới hạn in-flight theo từng Channel**. Một client gửi quá nhanh có thể làm pool đầy và ảnh hưởng client khác.
- Các request chạy song song; **response có thể về khác thứ tự request**. Nếu protocol đòi phản hồi theo thứ tự, cần serial hóa việc xử lý/ghi hoặc dùng bộ đệm sắp thứ tự có giới hạn (xem mục 8).
- Ví dụ phản hồi `ERR server_busy` khi pool từ chối, nhưng không triển khai hạn mức, timeout, circuit breaker, phép đo hay graceful connection drain hoàn chỉnh.
- Nếu task worker còn chạy khi server ngừng, callback đưa kết quả về EventLoop có thể bị từ chối; ứng dụng production phải có chính sách hủy, dọn dẹp và shutdown thống nhất.
- Không gọi `ctx.executor().execute(...)` cho **mọi phép tính nhẹ** một cách máy móc; nếu code đã ở đúng executor thì thêm một vòng enqueue có thể không cần thiết.

## 7. Có thể gọi `writeAndFlush` trực tiếp từ worker không?

Các API ghi của Netty được thiết kế để có thể được gọi từ thread khác; Netty thường sẽ điều phối thao tác đến executor phù hợp của pipeline/Channel. Vì vậy cách viết sau có thể hoạt động:

```java
// Callback chạy ở worker thread:
ctx.channel().writeAndFlush("PONG\n");
```

Tuy nhiên, **khả năng gọi API ghi từ thread khác** không đồng nghĩa với **quyền sửa mọi trạng thái của handler ở thread đó**.

Ví dụ một handler lưu trường `pendingRequestCount` hoặc `lastResponseId` và cập nhật nó cả trong `channelRead0` lẫn callback worker có thể gặp race condition. Ghi trực tiếp bằng `channel.writeAndFlush` cũng bắt đầu xử lý outbound từ **đuôi pipeline**, khác với `ctx.writeAndFlush` bắt đầu từ context. Hai cách có thể đi qua những handler outbound khác nhau tùy pipeline.

Khi cần kiểm soát **state riêng của Channel**, quyết định outbound, timeout và ordering trong một đoạn logic thống nhất, việc post completion về executor sở hữu state giúp mã dễ phân tích hơn.

### Thread confinement không phải thread safety tuyệt đối

Một Channel xử lý tuần tự trên EventLoop giúp tránh cạnh tranh **nếu mọi lần truy cập trạng thái đó thực sự diễn ra ở cùng executor**. Quy tắc không bảo vệ những thứ sau:

- Mutable singleton dùng chung bởi nhiều Channel/EventLoop.
- Handler gắn với custom `EventExecutorGroup` trong khi code lại sửa state của handler từ EventLoop khác.
- Callback `CompletableFuture` hoặc timer của thư viện ngoài chạy trên thread riêng.
- Dữ liệu mutable truyền sang worker nhưng tiếp tục bị handler sửa.
- Task scheduling khi Channel đã đóng hoặc executor ngừng hoạt động.

Trạng thái dùng chung giữa nhiều Channel vẫn cần thiết kế thread-safe, partition theo key hoặc có quy tắc owner rõ ràng.

## 8. Thứ tự thực thi: FIFO có nghĩa gì, và không có nghĩa gì?

Giả sử server nhận hai request cùng một Channel:

```text
EventLoop nhận A → đưa A sang worker
EventLoop nhận B → đưa B sang worker

Worker B hoàn thành trước → post completion(B)
Worker A hoàn thành sau  → post completion(A)
```

Khi hai worker gửi task theo thời gian hoàn tất, EventLoop có thể xử lý **completion B trước A**. Dù executor lấy các task theo thứ tự enqueue, điều đó **không bảo đảm thứ tự trả kết quả giống thứ tự request**.

### Các mức bảo đảm khác nhau

| Tình huống | Điều có thể tin cậy | Điều không nên suy ra |
| --- | --- | --- |
| Cùng thread enqueue A rồi B vào cùng executor | Hàng đợi EventLoop thông thường duy trì thứ tự enqueue A trước B | A và B đã chạy xong trước khi `execute` trả về |
| Hai worker đồng thời enqueue kết quả | Executor sẽ sắp thứ tự theo việc nhận task thực tế | Thứ tự enqueue phản ánh thứ tự request ban đầu |
| Hai request offload chạy song song | Mỗi công việc có thể hoàn tất độc lập | Phản hồi sẽ tự động cùng thứ tự request |
| `writeAndFlush` được gọi từ nhiều thread | Netty sẽ phối hợp outbound theo thứ tự thao tác được tiếp nhận | Hai worker tranh nhau ghi vẫn giữ đúng thứ tự business mong muốn |
| Task được lên lịch với `schedule` | Chạy khi đến hạn và executor có cơ hội thực thi | Thực thi chính xác tuyệt đối từng mili giây |

### Nếu protocol yêu cầu giữ thứ tự response

Có một số lựa chọn:

1. **Xử lý từng request theo thứ tự trên một Channel**: chỉ gửi request tiếp theo xuống worker khi request trước hoàn thành. Dễ giữ thứ tự, nhưng có head-of-line blocking.
2. **Gắn request ID trong protocol**: cho phép response hoàn thành ngoài thứ tự; client ghép kết quả đúng ID.
3. **Reorder tại Channel**: mỗi request nhận sequence number khi vào EventLoop; completion được post về cùng executor, lưu kết quả trong bản đồ có giới hạn, chỉ flush liên tiếp từ sequence nhỏ nhất chưa gửi.

Ví dụ ý tưởng cho lựa chọn thứ ba, chạy **toàn bộ phần dưới trên cùng executor sở hữu Channel**:

```java
// Per-Channel handler fields: nextSubmitted, nextToSend, completedMap.
// completedMap và hai counter chỉ được truy cập trên executor của handler.

long sequence = nextSubmitted++; // Khi nhận request, trước khi offload.

// Khi worker hoàn tất:
ctx.executor().execute(() -> {
    completedMap.put(sequence, response);

    while (completedMap.containsKey(nextToSend)) {
        String next = completedMap.remove(nextToSend);
        ctx.write(next + "\n");
        nextToSend++;
    }

    ctx.flush();
});
```

Đây là **pseudocode tích hợp**, không phải class tự biên dịch: các field, giới hạn queue, timeout và xử lý exception cần được cài đặt. **Reordering có thể làm tồn đọng kết quả** nếu request đầu chậm, do đó phải giới hạn số request chưa hoàn tất và dung lượng bản đồ; không để một connection tích tụ vô hạn.

## 9. `schedule(...)`: trì hoãn tác vụ mà không chặn EventLoop

`EventExecutor` hỗ trợ lập lịch task trễ hoặc định kỳ. Nếu cần timeout 5 giây, thay vì `Thread.sleep(5000)` trong handler, hãy dùng:

```java
ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        ctx.close();
    }
}, 5, TimeUnit.SECONDS);

// Nếu request hoàn thành trước hạn:
timeout.cancel(false);
```

Các import:

```java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
```

Trong handler mặc định, callback timeout chạy trên EventLoop của Channel. Nó không chiếm dụng EventLoop trong khoảng thời gian chờ 5 giây; executor chỉ chạy callback khi task đến lượt.

**Lưu ý thiết kế timeout:**

- Dùng timeout có phạm vi đúng: kết nối, request, handshake, idle read/write hoặc nghiệp vụ là các khái niệm khác nhau.
- Hủy timeout khi yêu cầu kết thúc và khi Channel đóng để giảm task còn tồn đọng.
- Kiểm tra state/request ID trong callback trước khi đóng Channel; nếu timer của request cũ vẫn chạy, không được vô tình đóng phiên đang xử lý request mới.
- `schedule` không bảo đảm chạy đúng đến nanô giây; callback có thể trễ khi EventLoop quá tải.
- `scheduleAtFixedRate(...)` và `scheduleWithFixedDelay(...)` phù hợp một số nhiệm vụ định kỳ, nhưng callback phải ngắn, có chính sách dừng/hủy và không để tác vụ định kỳ lấn át I/O.
- Nếu nhiệm vụ timer rất nặng, timer chỉ nên kích hoạt việc offload, **không làm công việc nặng trên EventLoop**.

## 10. ByteBuf khi vượt biên thread: tránh use-after-release và leak

Netty thường chuyển inbound bytes trong `ByteBuf` có **reference counting**. Với `SimpleChannelInboundHandler<ByteBuf>`, message được auto-release theo mặc định sau `channelRead0`. Nếu bạn giao buffer đó cho worker rồi return ngay, worker có thể truy cập **buffer đã release**.

### 10.1. Cách dễ an toàn nhất: chuyển dữ liệu sang object độc lập

Nếu frame tương đối nhỏ, parse `ByteBuf` thành `String`, DTO bất biến hoặc sao chép sang `byte[]` trước khi offload.

```java
// Ví dụ trong channelRead0 của SimpleChannelInboundHandler<ByteBuf>:
byte[] payload = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), payload);

// payload là mảng độc lập, worker có thể sử dụng sau callback.
// Không sửa payload đồng thời từ EventLoop và worker.
businessExecutor.execute(() -> process(payload));
```

`businessExecutor` và `process` là thành phần ứng dụng định nghĩa. Nếu submit bị từ chối, phải xử lý nhánh từ chối theo chính sách. Dù đã copy, không được sửa cùng `byte[]` ở hai thread mà không có quy tắc đồng bộ.

### 10.2. Nếu cần giữ ByteBuf: ownership phải rõ

Trong một số ứng dụng truyền dữ liệu lớn, copy có thể tốn chi phí. Có thể `retain()`/`retainedDuplicate()` để kéo dài vòng đời buffer, nhưng phải release đúng số lần và xử lý cả trường hợp worker pool từ chối task.

```java
// Đoạn trong SimpleChannelInboundHandler<ByteBuf>:
ByteBuf retained = msg.retainedDuplicate();

try {
    businessExecutor.execute(() -> {
        try {
            consumeReadOnly(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    handleOverload();
}

// SimpleChannelInboundHandler tiếp tục auto-release msg gốc.
```

`consumeReadOnly` và `handleOverload` là hàm minh họa. `retainedDuplicate()` có chỉ số đọc/ghi độc lập nhưng **chia sẻ vùng nhớ dữ liệu**; không nên sửa backing data đồng thời từ nhiều thread. Nếu truyền buffer cho một API outbound của Netty, **quyền sở hữu có thể được chuyển tiếp** và không được release thêm trên cùng đường bàn giao. Hãy đọc hợp đồng ownership của từng decoder/encoder và handler.

### 10.3. Cái gì có thể bị giữ trong task queue?

Một `Runnable`/lambda không chỉ chiếm kích thước code. Nó còn có thể capture:

- `ByteBuf` lớn hoặc `byte[]`;
- `ChannelHandlerContext` / Channel / session object;
- request DTO, trace context hoặc tham chiếu tới dịch vụ;
- future và callback chain.

Nếu một hàng đợi có hàng chục nghìn task đang chờ, dữ liệu capture có thể giữ nhiều bộ nhớ dù mỗi task được tạo rất nhanh. **Giới hạn queue, kích thước task và số request in-flight** là phần bắt buộc của thiết kế chuyển thread.

## 11. Backpressure ở ba nơi: inbound, business pool và outbound

Gửi task về EventLoop đúng cách chưa đủ để tránh quá tải. Một request có thể phải đi qua ba hàng đợi:

```mermaid
flowchart LR
    T["TCP input / decoder"] --> A["Business executor queue"]
    A --> E["EventLoop task queue"]
    E --> O["Netty outbound queue"]
    O --> K["Kernel send buffer / TCP peer"]
```

| Điểm nghẽn | Dấu hiệu | Điều tiết nên cân nhắc |
| --- | --- | --- |
| Inbound đến nhanh | Nhiều request chưa xử lý, tăng allocation | Giới hạn request/connections, rate limit, pause/resume đọc |
| Business pool đầy | `RejectedExecutionException`, queue wait lớn | Executor có giới hạn, overload response, timeout, giảm nguồn |
| Completion post dồn vào EventLoop | EventLoop task latency tăng | Batch các completion nhỏ có kiểm soát, giới hạn in-flight |
| Outbound Netty đầy | `channel.isWritable() == false`, pending bytes tăng | Giảm phản hồi/producer, theo dõi watermarks |
| Client đọc chậm | TCP send buffer chậm thoát, RTT/queue tăng | Backpressure end-to-end, giới hạn kích thước response |

### Phân biệt ba kiểu “khả năng tiếp nhận”

- **Pool có chỗ** không có nghĩa Channel có chỗ ghi.
- **EventLoop chấp nhận `execute`** không có nghĩa task sẽ chạy ngay.
- **`isWritable() == true`** chủ yếu phản ánh trạng thái writable của Netty ở thời điểm đó, không chứng minh client đã nhận/xử lý.

Khi producer có thể phát hàng loạt dữ liệu, nên kiểm tra `isWritable()` và phản ứng với `channelWritabilityChanged`. `WRITE_BUFFER_WATER_MARK` giúp báo tín hiệu nhưng **không tự làm chậm producer**.

Đối với request/response, việc `AUTO_READ=false` có thể hữu ích để chuyển áp lực về TCP receive window, nhưng phải có sự kiện/kế hoạch bật đọc lại. Dừng đọc trong khi đang cần request tiếp theo để kết thúc một quy trình có thể tạo bế tắc ở tầng ứng dụng.

## 12. Shutdown, cancellation và rejected tasks

Trong khoảng thời gian từ khi worker nhận request tới khi post completion:

1. Client có thể đóng kết nối.
2. Handler có thể bị remove khỏi pipeline.
3. Timeout có thể đã kích hoạt.
4. EventLoop hoặc custom executor có thể đã shutdown.
5. Worker pool có thể bị từ chối thêm task.
6. Hệ thống có thể đang drain các kết nối cũ để deploy.

Vì vậy **không coi việc enqueue là bảo đảm task chắc chắn được chạy**.

### Quy tắc xử lý

- **Trước khi submit vào business pool:** kiểm tra hạn mức in-flight; nếu pool từ chối, trả lỗi rõ hoặc đóng theo protocol.
- **Sau khi worker hoàn thành:** bọc `execute(...)` bằng xử lý `RejectedExecutionException`.
- **Khi task thực sự chạy:** kiểm tra `channel.isActive()`, phiên/request còn hợp lệ và deadline. Chỉ gửi khi chính sách cho phép.
- **Khi Channel đóng:** hủy timeout, đánh dấu request không còn cần, giải phóng mọi ByteBuf thuộc quyền sở hữu và có thể cancel công việc nếu dịch vụ hỗ trợ.
- **Khi shutdown ứng dụng:** dừng nhận request mới, drain/hủy công việc hữu hạn, shutdown business pool và EventLoopGroups theo thứ tự phù hợp. Không block EventLoop để chờ pool kết thúc.
- **Khi completion bị bỏ qua:** vẫn phải giải phóng buffer, permit/semaphore hoặc tài nguyên ngoài Channel; không chỉ `return` rồi làm rò tài nguyên.

### `Future.cancel(...)` không phải phép màu

Hủy một future không bảo đảm công việc đang chạy thực tế dừng ngay. Một tác vụ blocking có thể không hỗ trợ interruption, hoặc kết quả đã được post vào EventLoop. Cần xử lý idempotency, kiểm tra deadline/request ID và cleanup trong các nhánh completion trễ.

### Tránh race condition với token vòng đời

Một kỹ thuật là gắn **request ID** hoặc **generation token** cho mỗi phiên. Worker mang token bất biến; khi completion vào executor sở hữu Channel, kiểm tra token còn là phiên/request đang hoạt động rồi mới cập nhật state. Điều này đặc biệt quan trọng với protocol có re-authentication, reconnect hoặc nhiều request song song.

## 13. `EmbeddedChannel`: kiểm thử task được post và pipeline ghi dữ liệu

`EmbeddedChannel` cho phép kiểm thử handler/pipeline mà không mở TCP socket. Nó có cơ chế chạy task đang pending, hữu ích để kiểm thử một callback được enqueue thay vì thực thi ngay.

### Kiểm thử một thread gửi task vào event loop mô phỏng

Ví dụ JUnit Jupiter + Netty 4.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class EventLoopPostingTest {
    @Test
    void postedResponseIsEncodedAfterPendingTasksRun()
            throws InterruptedException {
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8)
        );

        AtomicReference<Throwable> workerFailure = new AtomicReference<>();

        try {
            Thread worker = new Thread(() -> {
                try {
                    ch.eventLoop().execute(
                        () -> ch.writeAndFlush("PONG\n")
                    );
                } catch (Throwable failure) {
                    workerFailure.set(failure);
                }
            }, "test-business-worker");

            worker.start();
            worker.join();

            assertNull(workerFailure.get());

            // Chạy các Runnable đã post vào EmbeddedEventLoop.
            ch.runPendingTasks();

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("PONG\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Điều mà test này chứng minh:

- Một thread khác có thể gửi một task vào executor của `EmbeddedChannel`.
- Khi test chủ động chạy các pending tasks, task gọi `writeAndFlush` và dữ liệu đi qua outbound `StringEncoder`.
- Đối tượng `ByteBuf` đọc từ outbound thuộc quyền sở hữu test và phải được release.

**Giới hạn:** `EmbeddedChannel` không tạo socket TCP thật, không khẳng định hai thread chạy đồng thời giống môi trường production, không đo selector/epoll, CPU scheduling, TCP backpressure hay thứ tự callback của một provider bên ngoài. Kiểm thử thực tế cần bổ sung integration test với server/client mạng thật và executor được điều phối có kiểm soát.

### Các trường hợp test cần bổ sung

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Callback worker hoàn thành sau khi Channel đóng | Không ghi response trễ, không leak buffer |
| Worker pool từ chối task | Trả `ERR server_busy` hoặc chính sách lỗi rõ ràng |
| EventLoop không nhận thêm task lúc shutdown | Bắt rejection, cleanup tài nguyên |
| Hai request hoàn thành ngược thứ tự | Giữ đúng semantics protocol (request ID hoặc reorder) |
| Một request timeout trước completion | Không cập nhật trạng thái/đóng sai phiên |
| Handler dùng custom EventExecutorGroup | Completion được đưa về executor thực sự sở hữu handler state |
| Inbound là ByteBuf auto-release | Worker không dùng buffer sau release |
| Client nhận chậm | Không tăng vô hạn hàng đợi business/EventLoop/outbound |

## 14. Những lỗi thường gặp khi gửi việc giữa các luồng

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi JDBC blocking trên EventLoop | Nhiều Channel trên cùng loop bị chậm | Đưa tác vụ blocking sang pool giới hạn hoặc dùng client async |
| Dùng `workerGroup.next()` để cập nhật một Channel bất kỳ | Task có thể chạy trên EventLoop khác | Lấy `channel.eventLoop()` hoặc `ctx.executor()` đúng ownership |
| Cho rằng `ctx.executor()` luôn là Channel EventLoop | Sai khi handler gắn custom `EventExecutorGroup` | Kiểm tra executor gắn với context |
| Gọi `execute` rồi lập tức coi task đã hoàn thành | Race và đọc state quá sớm | Dùng completion/future riêng hoặc callback trên executor |
| Completion của request B về trước A mà vẫn giả định FIFO nghiệp vụ | Phản hồi lệch thứ tự | Request ID, serial execution hoặc reorder có hạn mức |
| Capture `ByteBuf` auto-release rồi cho worker xử lý | Use-after-release | Copy sang dữ liệu độc lập hoặc retain/release rõ |
| Không giới hạn queue offload | Tăng heap/direct memory, queue latency | Bounded executor, in-flight limits, overload policy |
| Không kiểm tra Channel lúc task chạy | Ghi vào Channel đã đóng; xử lý request hết hạn | Kiểm tra active/session/deadline trong callback |
| Không xử lý `RejectedExecutionException` | Rơi response hoặc rò permit/buffer | Xử lý cả lúc submit worker và post về loop |
| Gọi `Thread.sleep` trong task gửi về EventLoop | Vẫn block EventLoop, không giải quyết vấn đề | Dùng `schedule` hoặc offload |
| Gọi `get()`/`join()` để chờ ngay trên EventLoop | Deadlock hoặc tắc I/O | Tiếp tục bằng callback bất đồng bộ |
| Cho rằng write future thành công là client đã xử lý | Xác nhận nghiệp vụ quá sớm | Thiết kế application ACK nếu cần |

## 15. Bài tập thực hành

### Bài A — Tự vẽ thread ownership

Một Channel được đăng ký với `EventLoop#2`, handler `H` được thêm bằng `pipeline.addLast(H)`, worker pool hoàn thành phép tính trên thread `business-3`. Hãy mô tả:

1. `channelRead0` chạy ở đâu?
2. `CompletableFuture.whenComplete` có bảo đảm chạy ở `business-3` không?
3. Lệnh `ctx.executor().execute(...)` đặt completion vào đâu?
4. Nếu H được thêm bằng `pipeline.addLast(customGroup, H)`, điều gì thay đổi?
5. Vì sao `workerEventLoopGroup.next()` không thay thế được `channel.eventLoop()` trong yêu cầu thread affinity?

### Bài B — Xử lý response sai thứ tự

Sửa `OffloadedCommandServer` để hỗ trợ hai request:

```text
SLOW
FAST
```

Cho `SLOW` tốn thời gian hơn `FAST` trong business pool. So sánh:

- Giao thức cho phép response ngoài thứ tự nếu có request ID.
- Giao thức bắt buộc thứ tự request/response.
- Memory và latency khi phải giữ FAST chờ SLOW.

Thêm số request in-flight tối đa trên từng Channel; quan sát trạng thái khi vượt giới hạn.

### Bài C — Chống leak trên nhánh shutdown

Tạo test trong đó worker sở hữu một `ByteBuf` đã `retain`, nhưng trước khi post completion thì Channel đóng hoặc executor từ chối. Kiểm tra rằng buffer/permit được giải phóng dù response bị bỏ qua. Sau đó chuyển sang phương án copy sang `byte[]` và so sánh độ phức tạp ownership.

### Bài D — Timeout không dùng sleep trong EventLoop

Dùng `ctx.executor().schedule(...)` đặt timeout cho request. Khi worker hoàn thành sớm, cancel timer. Khi kết quả về muộn, token/request ID giúp bỏ qua response. Viết test kiểm tra timeout và completed-before-timeout trong môi trường có lịch chạy được kiểm soát.

### Câu hỏi ôn tập

1. `EventLoop.execute` khác gì với `new Thread(...).start()`?
2. `channel.eventLoop()` và `ctx.executor()` khi nào có thể khác nhau?
3. Vì sao `EventLoopGroup.next()` không bảo đảm về đúng Channel owner?
4. Vì sao `whenComplete` không tự bảo đảm callback chạy trên EventLoop?
5. Khi nào không cần post một task mới vì đã ở đúng executor?
6. Điều kiện nào khiến `execute` có thể bị từ chối?
7. FIFO của task queue có bảo đảm thứ tự phản hồi cho hai tác vụ nghiệp vụ song song không?
8. Nếu giữ `ByteBuf` sau khi `SimpleChannelInboundHandler` trả về, cần làm gì?
9. `Channel.isWritable()` giải quyết phần nào của backpressure, và còn hàng đợi nào khác cần giới hạn?
10. `EmbeddedChannel.runPendingTasks()` xác minh được điều gì và không xác minh điều gì?

## 16. Ghi nhớ

Trong Netty, **Channel có EventLoop xử lý I/O**, và mỗi handler context có executor điều phối callback của nó. Khi công việc nặng kết thúc trên thread khác, hãy **post phần xử lý trạng thái kết nối về executor sở hữu state**, dùng `execute(...)` hoặc `schedule(...)`, giữ task ngắn và kiểm tra lại vòng đời Channel khi task được chạy. Giao công việc sang worker phải đi cùng **hạn mức queue/in-flight**, ownership của `ByteBuf`, xử lý shutdown/rejection, timeout và thiết kế **thứ tự phản hồi**. Mục tiêu là để EventLoop tiếp tục xử lý nhiều kết nối ổn định, trong khi nghiệp vụ vẫn có khả năng mở rộng và dễ kiểm thử.

