# Chặn bằng sleep, I/O đồng bộ hoặc chờ Future trên EventLoop

## 1. Vấn đề cốt lõi: một lời gọi chặn có thể làm chậm nhiều kết nối

Trong chương **EventLoop** của module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server bất đồng bộ với Netty và học cách tránh chặn `EventLoop`. Điều này đặc biệt quan trọng khi ứng dụng vừa xử lý TCP/UDP, vừa giải mã dữ liệu trong `ChannelPipeline`, sử dụng `ByteBuf`, TLS, backpressure và các thao tác nghiệp vụ khác.

**EventLoop** là vòng lặp xử lý các sự kiện I/O và công việc được giao cho một tập `Channel`. Với transport NIO phổ biến, một `EventLoop` gắn với một thread trong thời gian hoạt động; **nhiều channel có thể chia sẻ cùng thread đó**. Nếu một handler thực hiện thao tác chặn (blocking), thread không thể quay lại xử lý read/write, timer và callback của những channel khác đang chờ nó.

Ba nhóm lỗi bài này tập trung vào là:

1. **Ngủ trên EventLoop:** `Thread.sleep()`, `TimeUnit.sleep()` hoặc chờ không tạo giá trị trong callback.
2. **I/O đồng bộ trên EventLoop:** JDBC blocking, `InputStream.read()`, HTTP client đồng bộ, thao tác file hoặc một dependency phải đợi kết quả.
3. **Chờ Future trên EventLoop:** `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()`, `ChannelFuture.sync()/await()` khi kết quả chưa hoàn tất.

Hậu quả thường gặp: p99 latency tăng, các kênh khác cùng loop phản hồi chậm, timeout bất thường, outbound queue phình ra, TLS handshake và heartbeat trễ, đến mức hệ thống bị ngộ nhận là “mạng chậm”.

> **Nguyên tắc:** Handler chạy trên I/O EventLoop phải nhanh, không chờ các công việc chưa hoàn tất. Dùng callback/listener hoặc chuyển công việc blocking sang một executor có giới hạn, rồi xử lý kết quả bất đồng bộ.

## 2. EventLoop xử lý những công việc nào?

### 2.1. EventLoop không phải một thread dành riêng cho một client

Ở một TCP server Netty điển hình:

- `ServerBootstrap` dùng **boss EventLoopGroup** để quản lý listening channel và tiếp nhận kết nối.
- **Worker EventLoopGroup** xử lý I/O trên các TCP child channel được chấp nhận.
- Mỗi channel thường được đăng ký với **một** worker `EventLoop` trong vòng đời hoạt động của nó.
- Một worker EventLoop có thể phục vụ **nhiều** channel.
- `ChannelPipeline` chứa các handler; nhiều callback của handler sẽ thực thi trên EventLoop của channel **trừ khi** một handler được cấu hình với executor khác.

```mermaid
flowchart TB
    C1["TCP Channel A"] --> L["Worker EventLoop #1"]
    C2["TCP Channel B"] --> L
    C3["TCP Channel C"] --> L
    C4["TCP Channel D"] --> R["Worker EventLoop #2"]
    C5["TCP Channel E"] --> R
    L --> P["I/O readiness + task queue + scheduled tasks"]
    R --> Q["I/O readiness + task queue + scheduled tasks"]
    P --> H["Callback pipeline"]
    Q --> H2["Callback pipeline khác"]
```

Nếu `Channel A` làm `EventLoop #1` ngủ 500 ms, các channel B và C thường phải chờ vòng lặp tiếp tục, dù chúng **không liên quan về mặt nghiệp vụ**. Channel D và E có thể vẫn chạy trên EventLoop #2, nhưng các tài nguyên dùng chung như CPU, DB, allocator hoặc executor cũng có thể gây ảnh hưởng rộng hơn.

### 2.2. Vòng lặp thực thi công việc như thế nào?

Một mô hình khái niệm:

```text
loop:
  chọn socket có sự kiện sẵn sàng (read/write/accept)
  xử lý I/O và dispatch callback qua ChannelPipeline
  chạy các task đã submit và scheduled task đến hạn
  tiếp tục vòng lặp
```

Netty thực tế có chiến lược phân phối thời gian giữa I/O và task, có thể khác theo transport/version/cấu hình. Sơ đồ chỉ giải thích rằng các callback và nhiệm vụ **phải được trả quyền điều khiển** để loop tiếp tục.

Ví dụ một handler đọc TCP:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String message) {
    // Method này thường chạy trong EventLoop của Channel.
    // Không có chuyện Netty tự cấp một thread riêng cho mỗi message.
    handle(message);
}
```

Nếu `handle()` mất 20 ms CPU trong mỗi callback, một event loop phải xử lý nhiều message liên tiếp sẽ có latency cao dù `handle()` không gọi sleep. Vì thế **blocking I/O** và **CPU-bound work quá dài** đều có thể giữ EventLoop quá lâu; cách xử lý chúng không nhất thiết giống nhau.

## 3. Điều gì xảy ra khi một handler gọi sleep?

Giả sử 1.000 TCP connections được chia tương đối đều qua 4 worker EventLoop. Một handler trên một loop có đoạn:

```java
Thread.sleep(200); // Sai nếu callback đang chạy trên EventLoop.
```

Trong 200 ms, loop đó không thể phục vụ các callback khác. Nếu có khoảng 250 kết nối được gán vào loop, cả những kết nối không gọi sleep cũng có thể bị trì hoãn xử lý I/O hoặc callback.

```mermaid
sequenceDiagram
    participant A as Channel A
    participant EL as EventLoop #1
    participant B as Channel B
    participant T as Timer/heartbeat
    A->>EL: channelRead("A")
    Note over EL: Thread.sleep(200 ms): thread bị chặn
    B->>EL: READ ready (phải đợi)
    T->>EL: Timer đến hạn (phải đợi)
    Note over EL: 200 ms sau thread mới tiếp tục
    EL-->>B: channelRead("B")
    EL-->>T: Chạy tác vụ timer đã trễ
```

Đó là **head-of-line blocking ở tầng event loop**: một callback xử lý trước giữ đường thực thi dùng chung, làm các sự kiện phía sau phải đợi.

Ảnh hưởng có thể lan tiếp:

- **Latency p95/p99 tăng:** các request nhanh bị cộng thời gian chờ loop.
- **Heartbeat và timeout méo:** task được schedule đến hạn nhưng chưa chạy; phát hiện idle hoặc gửi ping bị trễ.
- **TLS handshake chậm:** callback xử lý I/O TLS và timeout liên quan có thể không được thực thi kịp.
- **Pending writes tích tụ:** producer khác hoặc ứng dụng đã xếp hàng write nhưng loop chậm đưa dữ liệu ra socket.
- **Backpressure xuất hiện:** watermark có thể bị vượt, `isWritable()` chuyển false; nếu queue ứng dụng không giới hạn, bộ nhớ có thể tăng.
- **Tải xấu dần:** retry do timeout làm lượng công việc đến nhiều hơn, tạo vòng lặp quá tải.

Không được suy ra chính xác “mọi request đều tăng đúng 200 ms”. Mức trễ phụ thuộc vị trí request trong queue, phân bố channel trên các loop, scheduler và các công việc khác. Nhưng **sleep trong callback không giải phóng I/O thread cho kênh khác**, đó là hệ quả chắc chắn của lời gọi blocking.

## 4. Ba kiểu mã sai: sleep, đồng bộ I/O và chờ Future

Ví dụ sau giả định một `SimpleChannelInboundHandler<String>` đã được thêm sau framing decoder và `StringDecoder`. Chúng là **anti-pattern để nhận diện lỗi**, không phải mã nên sử dụng trong server:

### 4.1. Ngủ trong callback

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    Thread.sleep(500); // EventLoop không xử lý channel khác trong 500 ms.
    ctx.writeAndFlush("ACK:" + request + "\n");
}
```

Ngay cả khi mục đích là “mô phỏng delay” hoặc “retry sau 500 ms”, sleep vẫn không đúng vì trì hoãn cả EventLoop.

### 4.2. Gọi database hoặc HTTP đồng bộ

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    String result = jdbcService.querySynchronously(request); // Có thể đợi DB.
    ctx.writeAndFlush("RESULT:" + result + "\n");
}
```

Lời gọi sync có thể mất 5 ms bình thường nhưng 3 giây khi DB nghẽn, pool cạn hoặc mạng mất gói. Điều quan trọng không phải thư viện đó “nhanh trong đa số tình huống”, mà là **EventLoop không kiểm soát được thời gian chờ tệ nhất**.

### 4.3. Tạo Future rồi chờ ngay trong EventLoop

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> blockingService(request));

    String result = future.get(); // Sai: đang chờ ngay trên EventLoop.
    ctx.writeAndFlush(result + "\n");
}
```

`supplyAsync()` đã chuyển phần xử lý sang executor khác nhưng `future.get()` đưa **việc chờ** về EventLoop. Nếu không chỉ định executor, `CompletableFuture.supplyAsync` thường dùng common pool; nó cũng không phải thiết kế kiểm soát tải phù hợp cho dịch vụ mạng nếu không có giới hạn riêng.

Các biến thể cần tránh trong callback I/O: `future.join()`, `latch.await()`, `Semaphore.acquire()` khi phải đợi, `Lock.lock()` khi có tranh chấp kéo dài, I/O đồng bộ từ driver/SDK, `ChannelFuture.sync()` và `await()` khi future chưa hoàn tất.

| Lời gọi | Bản chất | Nguy cơ trên EventLoop |
| --- | --- | --- |
| `Thread.sleep(500)` | Giữ thread ngủ ít nhất khoảng thời gian yêu cầu. | Mọi callback cùng loop phải đợi. |
| `JDBC executeQuery()` đồng bộ | Chờ kết quả DB/network hoặc pool. | Latency bất định theo downstream. |
| `HttpClient.send()` đồng bộ | Chờ phản hồi HTTP. | Chặn I/O của các Netty Channel khác. |
| `Future.get()` / `join()` | Chờ kết quả của công việc khác. | Có thể nghẽn hoặc deadlock; timeout không làm thao tác chờ thành non-blocking. |
| `ChannelFuture.sync()` / `await()` | Chờ một Netty future. | Có thể bị Netty phát hiện và ném `BlockingOperationException` khi đợi trên executor thực thi future; nếu không, vẫn có nguy cơ block. |
| CPU loop 200 ms | Không nhất thiết “block” theo API, nhưng độc chiếm thread. | Cùng hệ quả làm chậm các callback khác. |

**Phân biệt quan trọng:** `ChannelFuture.sync()` là hợp lệ trong thread khởi động/chạy CLI **bên ngoài** EventLoop khi có chủ đích chờ server bind hoặc đóng. Bản thân phương thức không “luôn sai”; **ngữ cảnh gọi** mới quyết định.

## 5. Cách đúng khi cần chờ một khoảng thời gian

Nếu ứng dụng muốn gửi phản hồi sau 500 ms, hãy **đăng ký một scheduled task** rồi trả ngay khỏi callback:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.TimeUnit;

public final class DelayedReplyHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // String là immutable, có thể giữ trong closure sau callback.
        ctx.executor().schedule(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("ACK:" + request + "\n");
            }
        }, 500, TimeUnit.MILLISECONDS);

        // Không đợi 500 ms ở đây: callback trả về ngay.
    }
}
```

Giải thích:

- `ctx.executor()` trả về executor gắn với context; với handler I/O thông thường, đó là EventLoop của channel.
- `schedule()` đưa task vào lịch chạy trong tương lai và **không ngủ trên thread EventLoop** trong lúc chờ.
- Khi đến hạn, callback scheduled **vẫn chạy trên executor đó**; nó phải nhẹ, tránh blocking.
- “Sau 500 ms” là thời điểm **sớm nhất đủ điều kiện để chạy**, không phải cam kết chính xác tuyệt đối: EventLoop đang bận thì task có thể đến muộn.
- Nếu channel đóng trước khi timer đến hạn, ví dụ kiểm tra `isActive()` rồi bỏ qua. Với hệ thống nhiều timer, cần quản lý hủy task khi request hết hạn hoặc channel đóng.

Nếu cần retry, dùng retry policy có backoff, jitter, giới hạn số lần và cancellation. Đừng dùng scheduled task không giới hạn khiến lượng công việc tồn đọng tăng theo tải.

### 5.1. Khi nào đặt scheduled task lên EventLoop, khi nào lên executor khác?

Phù hợp trên EventLoop: kiểm tra timeout nhanh, kích hoạt write nhỏ, cập nhật state của channel, gửi heartbeat nhỏ theo protocol. Không phù hợp: tính toán lâu, gọi DB, đọc file blocking, thực hiện vòng chờ chủ động (busy wait).

Một scheduled task **không biến công việc nặng thành an toàn**. `ctx.executor().schedule(() -> blockingJdbcCall(), 500, ...)` chỉ **dời thời điểm gây nghẽn** thêm 500 ms; bản chất vẫn là blocking trên EventLoop.

## 6. Cách đúng khi cần kết quả ChannelFuture

Các thao tác Netty như `bind()`, `connect()`, `writeAndFlush()` và `close()` thường trả về `ChannelFuture`. Future là kết quả của thao tác bất đồng bộ; muốn phản ứng khi hoàn tất, hãy **đăng ký listener**, không đợi trong callback I/O.

### 6.1. Ghi dữ liệu và xử lý lỗi bất đồng bộ

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    ctx.writeAndFlush("ACK:" + request + "\n")
       .addListener(future -> {
           if (!future.isSuccess()) {
               Throwable cause = future.cause();
               // Ghi log theo policy, không log vô hạn trên EventLoop.
               ctx.close();
           }
       });

    // Callback trả về trước khi socket chắc chắn gửi xong.
}
```

`ChannelFuture` hoàn tất thành công nói rằng thao tác write của Netty hoàn tất theo contract; **không phải bằng chứng peer đã nhận, xác thực hoặc commit nghiệp vụ**. Nếu ứng dụng cần xác nhận phía nhận đã xử lý, giao thức phải có ACK/response và timeout/request ID tương ứng.

### 6.2. Kết nối TCP client không chặn

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;

Bootstrap client = /* cấu hình EventLoopGroup, NioSocketChannel, pipeline */;
ChannelFuture connecting = client.connect("127.0.0.1", 9000);

connecting.addListener(future -> {
    if (future.isSuccess()) {
        ChannelFuture cf = (ChannelFuture) future;
        cf.channel().writeAndFlush("HELLO\n");
    } else {
        // Đưa kết quả kết nối thất bại vào luồng xử lý lỗi/retry.
        Throwable cause = future.cause();
    }
});
```

Snippet này chỉ minh họa phần `connect()`: phải cấu hình `Bootstrap` và encoder phù hợp trước đó. Nếu kết nối thất bại, lịch retry nên có backoff và giới hạn; đừng chạy vòng lặp `while (!connected) { connect().sync(); }` bên trong handler.

### 6.3. Không tạo vòng phụ thuộc giữa callback và chính EventLoop

Ví dụ một handler chờ `future.sync()` trong khi future cần EventLoop hiện tại chạy callback I/O để hoàn tất. Vòng phụ thuộc trở thành:

```text
EventLoop bị giữ trong sync()
             │
             └── đợi Future hoàn tất
                         │
                         └── Future cần EventLoop tiếp tục chạy
```

Netty có cơ chế bảo vệ ở một số đường `await/sync` và có thể ném `BlockingOperationException` thay vì treo vô hạn. Nhưng các future thuần Java hoặc lời gọi blocking khác có thể **không có bảo vệ này**. Cách đúng là chuyển flow nghiệp vụ thành callback, listener hoặc pipeline bất đồng bộ.

## 7. Cách đúng khi nghiệp vụ bắt buộc dùng I/O đồng bộ

Không phải thư viện nào cũng có API non-blocking. JDBC truyền thống hoặc một SDK blocking có thể vẫn là yêu cầu của dự án. Giải pháp là **chuyển công việc blocking sang executor riêng** và quản lý số task đang chạy/đang chờ.

### 7.1. Tách I/O EventLoop và business executor

```mermaid
flowchart LR
    N["Socket / Channel"] --> E["Netty EventLoop"]
    E --> D["Framing / decode nhanh"]
    D --> Q["Bounded queue / admission control"]
    Q --> W["Worker threads: blocking JDBC/SDK"]
    W --> R["Kết quả hoặc lỗi"]
    R --> E2["EventLoop: kiểm tra channel, encode, write"]
    E2 --> N
    Q -. "quá tải" .-> X["Từ chối / giảm tốc / timeout"]
```

**Hai quy tắc phải giữ cùng lúc:**

- EventLoop **không đợi worker**. Callback chỉ enqueue công việc hoặc từ chối ngay khi không còn dung lượng.
- Worker pool và queue **có giới hạn**, để downstream chậm không tạo vô hạn request chờ làm cạn heap/direct memory.

Có thể dùng thư viện async thật sự (ví dụ API HTTP bất đồng bộ hoặc driver database bất đồng bộ) nếu phù hợp. Tuy nhiên “trả về `CompletableFuture`” tự nó chưa chứng minh toàn bộ bên trong không blocking: xem implementation và executor nơi nó chạy.

### 7.2. Ví dụ handler offload đúng, có queue giới hạn

Ví dụ dùng `SimpleChannelInboundHandler<String>` để tránh phức tạp `ByteBuf` khi tập trung vào EventLoop. Giả sử pipeline đã có decoder tách message và `StringEncoder` cho response. `blockingLookup` là một interface ứng dụng gọi I/O đồng bộ, **chỉ được gọi trong worker thread**.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedBlockingHandler
        extends SimpleChannelInboundHandler<String> {

    public interface BlockingLookup {
        String load(String key) throws Exception; // Ví dụ: JDBC/SDK blocking.
    }

    // Executor nên được tạo DÙNG CHUNG ở vòng đời server và shutdown đúng lúc.
    private final ThreadPoolExecutor workers;
    private final BlockingLookup lookup;

    public BoundedBlockingHandler(ThreadPoolExecutor workers,
                                  BlockingLookup lookup) {
        this.workers = workers;
        this.lookup = lookup;
    }

    public static ThreadPoolExecutor newBoundedWorkers() {
        return new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // Chạy trên EventLoop: chỉ tạo task và enqueue nhanh.
        try {
            workers.execute(() -> {
                String answer;
                try {
                    answer = lookup.load(request); // Chỉ block worker này.
                } catch (Exception failure) {
                    // Xử lý theo protocol thay vì chờ hoặc throw lên EventLoop.
                    answer = "ERROR";
                }

                final String response = answer;
                // Chuyển xử lý kết quả về executor của Channel context.
                // Không sync() và không join().
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return; // Client đã đóng trước khi DB trả lời.
                        }
                        ctx.writeAndFlush(response + "\n")
                           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop có thể đang shutdown; không có buffer cần release
                    // vì response là String. Ghi metrics phù hợp ở production.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool và queue đã đầy. Chính sách minh họa: đóng kết nối.
            // Production có thể trả lỗi overload rồi close, đặt timeout, v.v.
            ctx.close();
        }
    }
}
```

**Lắp vào server:** tạo **một** `ThreadPoolExecutor` dùng chung khi khởi động; thêm handler sau framing + `StringDecoder` và cùng một `StringEncoder` outbound. Khi dừng server, ngừng nhận kết nối, chờ các request cần thiết hoàn tất có timeout, rồi shutdown worker pool có kiểm soát; không gọi `awaitTermination()` trong EventLoop.

Ví dụ trên minh họa cơ chế tránh chặn, **chưa** là thiết kế production đầy đủ:

- Vì mỗi request độc lập được xử lý trên worker, thứ tự kết quả **có thể khác** thứ tự nhận. Với protocol yêu cầu ordering, dùng request ID, serialize per-channel hoặc buffer kết quả theo sequence có giới hạn.
- Lỗi `lookup.load()` đang được đổi thành chuỗi `"ERROR"` cho dễ quan sát; production cần phân biệt lỗi/timeout và response format chuẩn.
- Queue 256 task là **giới hạn tổng**, chưa đặt quota per-client; một client gửi liên tục có thể chiếm tài nguyên của các client khác.
- Ngoài queue worker còn phải hạn chế **request in-flight**, outbound bytes và thời gian chờ. Trong một ứng dụng có `ChannelPipeline` lớn, tạo object/decoder trước khi đưa vào queue cũng tiêu thụ bộ nhớ.
- Worker vẫn phải có timeout I/O thực sự ở driver/SDK. Hủy task chưa chắc lập tức ngắt được thao tác blocking trên socket.
- `Channel.isActive()` là kiểm tra hữu ích trước khi write, **không bảo đảm** kết nối không thể đóng ngay sau đó; listener xử lý lỗi ghi vẫn cần thiết.

### 7.3. DefaultEventExecutorGroup có giúp không?

Netty cho phép gắn handler với một `EventExecutorGroup` khác:

```java
import io.netty.util.concurrent.DefaultEventExecutorGroup;

DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

// Trong ChannelInitializer:
// Framing, codec nhẹ vẫn chạy ở I/O EventLoop.
ch.pipeline().addLast(businessGroup, new BusinessHandler());
```

Cách này chuyển callback của `BusinessHandler` sang các executor được group quản lý, giúp tránh thực hiện công việc đó trên I/O EventLoop. Nhưng **không được mặc định xem đây là một hàng đợi bounded/admission control**. Nếu handler blocking và request đến quá nhanh, hàng đợi vẫn có thể phình to. Cần thiết kế giới hạn concurrency/queue, timeout, phản ứng khi quá tải và quản lý `businessGroup.shutdownGracefully()`.

Ngoài ra, khi handler chạy trên business executor, nó không còn chạy trên I/O thread như handler khác; quản lý trạng thái chia sẻ và thứ tự callback phải theo đúng executor/context thực tế.

## 8. CompletableFuture: dùng callback thay vì join

Với một API thật sự trả về `CompletionStage`/`CompletableFuture`, có thể nối kết quả bằng callback:

```java
import java.util.concurrent.CompletionStage;

@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    CompletionStage<String> stage = asyncService.fetch(request);

    stage.whenComplete((value, error) -> {
        // CompletableFuture không bảo đảm callback này chạy trên EventLoop.
        // Chuyển về executor của context để thao tác với state per-channel.
        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) return;

                if (error != null) {
                    ctx.writeAndFlush("ERROR\n");
                } else {
                    ctx.writeAndFlush("OK:" + value + "\n");
                }
            });
        } catch (java.util.concurrent.RejectedExecutionException ignored) {
            // Kênh/executor có thể đang shutdown.
        }
    });
}
```

Snippet giả định `asyncService.fetch(request)` có sẵn, trả về `CompletionStage<String>`, và outbound pipeline có encoder cho `String`.

**Vì sao cần chuyển về context executor?** `whenComplete` không mang hậu tố `Async` có thể chạy ngay trong thread hoàn tất future hoặc ngay trong thread gọi khi future đã hoàn tất. Vì vậy không nên giả định callback có đúng thread của `Channel`. Truy cập state per-channel và phát response trên executor tương ứng sẽ dễ kiểm soát ordering/thời gian thực thi hơn. Dù vậy, bản thân `ctx.writeAndFlush(...)` từ thread khác được Netty điều phối phù hợp; đây là lựa chọn thiết kế để tập trung các thay đổi trạng thái, không phải tuyên bố “gọi Netty từ thread khác luôn sai”.

**Lưu ý:** `whenComplete` chạy code callback; nếu callback đó làm việc blocking, nó có thể chặn thread hoàn tất future (đôi khi chính EventLoop nếu future hoàn tất ở đó). Khi cần biến đổi dữ liệu CPU nặng, chỉ định executor thích hợp hoặc offload riêng; mọi executor đều cần giới hạn tải.

## 9. ByteBuf và reference counting khi xử lý ngoài EventLoop

Trong pipeline TCP, inbound message sau decoder có thể vẫn là `ByteBuf`. Đây là đối tượng có vòng đời quan trọng: `SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release input sau khi `channelRead0` trả về**.

Đoạn **sai**:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> process(msg)); // Sai: msg có thể đã release.
}
```

Task có thể chạy sau khi handler đã trả về; Netty giảm ref count của input, khiến `process(msg)` gặp `IllegalReferenceCountException` hoặc đọc dữ liệu không còn hợp lệ.

### 9.1. Cách đơn giản: copy sang kiểu dữ liệu có lifetime riêng

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;

@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    byte[] snapshot = ByteBufUtil.getBytes(
        input, input.readerIndex(), input.readableBytes(), true
    );

    try {
        workers.execute(() -> {
            // snapshot thuộc task này, không cần release như ByteBuf.
            byte[] result = blockingService(snapshot);

            try {
                ctx.executor().execute(() -> {
                    if (!ctx.channel().isActive()) return;
                    ByteBuf response = ctx.alloc().buffer(result.length);
                    response.writeBytes(result);
                    ctx.writeAndFlush(response);
                    // Ownership của outbound buffer được chuyển cho pipeline.
                });
            } catch (java.util.concurrent.RejectedExecutionException ignored) {
                // Không tạo response ByteBuf nếu executor không nhận task.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close(); // Chính sách overload minh họa.
    }
}
```

Ví dụ giả định `workers` là executor có giới hạn, `blockingService(byte[])` xử lý kết quả đồng bộ và pipeline có encoder/framing phù hợp với `ByteBuf`. Ứng dụng thực phải xử lý lỗi từ `blockingService`, bảo đảm outbound theo protocol, hạn chế kích thước `snapshot` và quản lý tình huống shutdown. Thao tác copy tiêu thụ CPU/bộ nhớ nên không phù hợp mọi workload.

### 9.2. Cách khác: retain và release có chủ sở hữu rõ ràng

Nếu tránh copy vì payload lớn, có thể tăng reference count trước khi chuyển giao và giảm đúng một lần khi consumer hoàn tất:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate(); // Ref riêng, chia sẻ dữ liệu.
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release(); // Task chưa được chấp nhận.
        ctx.close();
    }
}
```

`retainedDuplicate()` chia sẻ vùng byte backing; các bên không được ghi đồng thời làm hỏng dữ liệu. Với mọi nhánh exception, timeout, cancel và executor rejection, phải xác định ai release. Nếu gửi `ByteBuf` outbound, **không vừa chuyển quyền sở hữu cho pipeline vừa tự release cùng reference**.

### 9.3. Phòng thủ trước payload không giới hạn

Đừng đọc một luồng TCP mà không có frame limit rồi copy toàn bộ dữ liệu vào heap. Dùng framing như `LengthFieldBasedFrameDecoder` hoặc `LineBasedFrameDecoder` với giới hạn được chọn theo protocol, từ chối frame quá lớn trước khi tạo task nghiệp vụ. Lưu lượng cao có thể làm direct memory, heap, pooled allocator và queue cùng tăng; giới hạn ở một lớp không thay thế lớp còn lại.

## 10. Backpressure: tránh biến việc offload thành queue vô hạn

Giả sử một service nhận 12.000 request/s nhưng pool blocking chỉ xử lý được 8.000 request/s. Chênh lệch xấp xỉ **4.000 request/s** sẽ tích tụ nếu không có cơ chế từ chối/giảm tốc. Sau 30 giây, backlog lý tưởng hóa tăng thêm khoảng **120.000 request**, chưa tính timeout hoặc retry. EventLoop không bị block vẫn có thể chịu **out-of-memory** do queue quá lớn.

Dùng nhiều lớp bảo vệ:

| Lớp | Cơ chế | Mục đích |
| --- | --- | --- |
| Inbound protocol | Giới hạn frame/body, tốc độ nhận, request in-flight | Chặn payload hoặc số yêu cầu vượt khả năng. |
| Worker executor | Worker count hữu hạn, **bounded queue**, policy khi bị từ chối | Chặn backlog tăng vô hạn. |
| Downstream | Connection pool/timeout, circuit breaker, bulkhead | Hạn chế ảnh hưởng khi DB/API chậm. |
| Outbound Channel | `WriteBufferWaterMark`, `isWritable()`, `channelWritabilityChanged()` | Giảm sản xuất response khi peer đọc chậm. |
| TCP read control | `ChannelConfig.setAutoRead(false/true)` | Điều tiết đọc socket trong điều kiện có thể bật lại. |
| Giám sát | In-flight count, queue depth, EventLoop lag, p99, error/timeout | Phát hiện nghẽn và xác định lớp gây ra. |

```mermaid
flowchart LR
    C["Client requests"] --> F["Framing có giới hạn"]
    F --> E["EventLoop callback ngắn"]
    E --> B{"Bounded queue còn chỗ?"}
    B -->|Có| W["Worker / async downstream"]
    B -->|Không| O["Throttling / overload response"]
    W --> P{"Channel writable?"}
    P -->|Có| R["Response → outbound"]
    P -->|Không| T["Giảm tốc / giới hạn pending"]
```

`WriteBufferWaterMark` chỉ là **ngưỡng tín hiệu cho pending outbound**, không phải hard cap của toàn bộ bộ nhớ. `ctx.writeAndFlush()` thành công cũng không bảo đảm peer đã xử lý response. Với TCP, `AUTO_READ=false` có thể giúp giảm tốc dữ liệu nhận theo flow control nhưng cần chính sách bật lại. Với UDP, không có flow control tin cậy như TCP: phải cân nhắc drop/rate limit/feedback ở tầng ứng dụng.

**Đừng xử lý overload bằng sleep** trong I/O thread. Nếu cần chờ dung lượng, hãy chuyển cơ chế admission control thành không chặn, hoặc từ chối sớm với chính sách cụ thể.

## 11. Deadline, timeout, cancellation và vòng đời Channel

Offload được công việc không có nghĩa server an toàn nếu yêu cầu chờ quá lâu. Mỗi request nên có deadline hoặc timeout phù hợp, đặc biệt khi gọi DB/HTTP bên ngoài.

Ví dụ luồng:

1. Nhận request với một `requestId` và deadline.
2. Kiểm tra quota in-flight rồi submit task.
3. Lập lịch timeout nhẹ bằng `ctx.executor().schedule(...)`.
4. Khi kết quả trả về, xử lý nếu request vẫn còn hiệu lực và channel còn hoạt động.
5. Nếu timeout đến trước, đánh dấu request thất bại, giải phóng quota và bỏ qua kết quả đến muộn.
6. Hủy timer hoặc task ở nơi phù hợp; cleanup phải chỉ diễn ra **một lần** dù timeout, disconnect và success cạnh tranh nhau.

Một cài đặt thực tế cần state machine/atomic guard cho các trường hợp race: task xong đúng lúc timeout, connection đóng giữa chừng, callback bị executor từ chối hoặc write thất bại. Chỉ dùng `ctx.channel().isActive()` **không thay thế** quản lý deadline và in-flight quota.

Các handler và công cụ Netty có thể giúp:

- `IdleStateHandler`: phát sự kiện khi channel idle theo điều kiện đọc/ghi đã cấu hình; không tự tạo response nghiệp vụ.
- `ReadTimeoutHandler` / `WriteTimeoutHandler`: hỗ trợ chính sách timeout I/O; không giới hạn thời gian JDBC/SDK ở executor.
- `ChannelOption.CONNECT_TIMEOUT_MILLIS`: kiểm soát thời gian thiết lập kết nối TCP.
- `SslHandler` và handshake future/timeout cấu hình: kiểm soát giai đoạn thiết lập TLS.
- Deadline ứng dụng: kiểm soát **toàn bộ request** qua worker, downstream, response và cleanup.

Timer vẫn cần EventLoop hoặc executor chạy để phát sự kiện đúng lúc. Nếu EventLoop đã bị chặn, chính timer timeout trên loop ấy cũng bị trễ. Đây là lý do timeout **không thay thế** việc loại bỏ blocking I/O trên EventLoop.

## 12. TLS, TCP/UDP và những nơi dễ vô tình chặn EventLoop

### 12.1. TLS

`SslHandler` biến đổi encrypted/decrypted `ByteBuf` theo pipeline. TLS handshake có chi phí CPU và I/O nhưng không nên bị handler ứng dụng làm chậm do chờ JDBC hay sleep. Không gọi `SslHandler.handshakeFuture().sync()` trong callback; dùng listener khi cần phản ứng với handshake success/failure. Client TLS phải xác minh chứng chỉ và hostname theo chính sách phù hợp, không bỏ TLS để che độ trễ do handler blocking.

### 12.2. TCP

TCP là luồng byte, có thể chia/gộp message. Codec framing như `LengthFieldBasedFrameDecoder` nên xử lý byte thành frame **trước** khi đưa business logic ra worker. Nếu mỗi chunk được gửi vào worker ngay, ứng dụng có thể tạo task quá nhiều, sai ranh giới message và làm quá tải queue.

Một Channel dùng một EventLoop không đồng nghĩa xử lý nhiều request song song trên một connection là tự động. Khi offload, các worker có thể hoàn tất sai thứ tự; nếu giao thức yêu cầu thứ tự, dùng request ID hoặc cơ chế serialize/reorder.

### 12.3. UDP

`NioDatagramChannel` có thể nhận nhiều `DatagramPacket` từ nhiều peer trên một channel. Không có TCP accept theo từng client, và UDP không bảo đảm packet tới nơi hay đúng thứ tự. Nếu handler cho một datagram gọi blocking SDK, mọi datagram khác đi qua cùng EventLoop có thể bị chậm hoặc drop khi buffer hệ điều hành đầy.

Với `SimpleChannelInboundHandler<DatagramPacket>`, input packet thường được auto-release sau callback. Nếu đưa payload đi xử lý ngoài loop, phải **copy/retain** và release đúng lifetime. Bên cạnh timeout, cần tính đến datagram size, packet loss, rate limiting và khả năng drop khi overload.

## 13. Làm sao biết EventLoop đang bị chặn?

Không thể chỉ dựa vào CPU: thread nằm trong `Thread.sleep()` hoặc chờ socket có thể tiêu tốn ít CPU, nhưng vẫn làm chậm tất cả channel dùng chung loop.

### 13.1. Các tín hiệu chẩn đoán

| Dấu hiệu | Khả năng | Cách xác nhận |
| --- | --- | --- |
| p99 tăng nhưng CPU chưa bão hòa | Blocking call, lock contention hoặc downstream wait trên EventLoop. | Thread dump, profiler wall-clock, stack trace EventLoop thread. |
| Nhiều channel cùng chậm trong từng đợt | Một worker EventLoop bị giữ quá lâu. | Gắn metric theo EventLoop, đo callback duration và task delay. |
| `channelRead()` nhanh nhưng phản hồi chậm | Có thời gian chờ trước callback hoặc trong queue/outbound. | Đo end-to-end, queue latency và write completion riêng. |
| Heartbeat/idle timeout đến muộn | Scheduled tasks không được dispatch kịp. | Đo scheduler lag so với hạn đã đặt. |
| Queue business và in-flight tăng | Downstream chậm hơn tốc độ nhận. | Queue depth, worker active count, DB latency, rejection rate. |
| `isWritable()` thường false | Peer đọc chậm hoặc producer tạo response quá nhanh. | Pending outbound bytes, NIC, read rate phía client. |
| Leak detector hoặc direct memory tăng | Ownership `ByteBuf` sai hoặc hàng đợi giữ dữ liệu quá lâu. | Rà soát retain/release và pool/allocator metrics. |

### 13.2. Kiểm tra nhanh thread hiện tại

```java
boolean onEventLoop = ctx.channel().eventLoop().inEventLoop();
String thread = Thread.currentThread().getName();

// Chỉ ghi log có kiểm soát, tránh blocking logger trên đường nóng.
System.out.println("onEventLoop=" + onEventLoop + ", thread=" + thread);
```

`inEventLoop()` phản ánh liệu thread hiện tại có phải EventLoop của channel. Nếu handler được đặt vào `DefaultEventExecutorGroup`, callback có thể chạy trên một business executor nên biểu thức sẽ trả false, dù callback vẫn thuộc pipeline của channel đó.

Đừng đo hiệu năng bằng cách `System.out.println()` mọi message trong benchmark: console I/O/logging đồng bộ có thể **tự trở thành** nút cổ chai.

### 13.3. Đo scheduling delay

Để phát hiện loop bị giữ lâu, có thể schedule một task nhẹ định kỳ và đo chênh lệch giữa thời điểm thực tế chạy với thời điểm dự kiến bằng `System.nanoTime()` (đồng hồ monotonic trong tiến trình). Tập trung vào histogram p95/p99 của độ trễ chạy task.

Cần phân biệt EventLoop lag với **request latency**: lag là chỉ báo sức khỏe loop, còn request latency bao gồm mạng, queue, downstream, encode, write và xử lý client. Không dùng một metric thay cho metric khác.

Dùng thread dump lúc p99 tăng để tìm stack như `Thread.sleep`, `SocketInputStream.read`, `java.sql`, `CompletableFuture.waitingGet` hoặc lock wait trên các thread EventLoop; đối chiếu theo đúng tên thread và đoạn code liên quan. Bản dump chỉ là ảnh chụp tại một thời điểm, nên nếu vấn đề ngắt quãng cần lấy nhiều mẫu hoặc profiler.

## 14. Kiểm thử tính bất đồng bộ với EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra handler, propagation, framing và phản hồi mà không cần mở cổng mạng. Kiểm thử logic “trả response khi một future hoàn tất” có thể tách riêng khỏi I/O thật. Ví dụ sau dùng một `CompletableFuture` do test điều khiển: handler **không chờ future** trong callback.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

public class AsyncHandlerTest {
    @Test
    void respondsOnlyAfterAsyncCompletion() {
        CompletableFuture<String> remoteResult = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    remoteResult.whenComplete((value, failure) -> {
                        // Giữ callback xử lý state ở context executor.
                        ctx.executor().execute(() -> {
                            if (!ctx.channel().isActive()) return;
                            if (failure == null) {
                                ctx.writeAndFlush("ACK:" + value);
                            } else {
                                ctx.writeAndFlush("ERROR");
                            }
                        });
                    });
                }
            }
        );

        channel.writeInbound("request");
        assertNull(channel.readOutbound()); // Không tự chờ kết quả.

        remoteResult.complete("done");
        channel.runPendingTasks(); // Chạy task đã được enqueue trong test.
        assertEquals("ACK:done", channel.readOutbound());
        channel.finishAndReleaseAll();
    }
}
```

Test mô tả hợp đồng xử lý async, không đo delay hay khả năng parallel của OS. Với implementation thực, cần kiểm tra thêm:

1. Future kết thúc lỗi.
2. Channel đóng **trước** khi result xuất hiện.
3. Worker queue đầy và task bị từ chối.
4. Hai request hoàn tất **khác thứ tự**, đúng với quy định protocol.
5. Timeout cạnh tranh với success, quota in-flight chỉ được giải phóng một lần.
6. `ByteBuf` còn hợp lệ qua callback và được release đúng.
7. Handler không gọi blocking wait trên EventLoop.

**Giới hạn của EmbeddedChannel:** không tái hiện đầy đủ selector, TCP retransmission, kernel scheduler, TLS handshake thật hoặc hành vi khi 10.000 kết nối. Cần có **integration test với socket thật** và benchmark để xác định EventLoop starvation và tail latency ở tải thực.

## 15. Bài thực hành: tạo lỗi, đo và sửa

Dựng TCP echo server Netty 4.1.x theo cấu trúc:

```text
ServerBootstrap
  ├── bossGroup: NioEventLoopGroup(1)
  └── workerGroup: NioEventLoopGroup(2)
        └── child ChannelPipeline:
            LengthFieldBasedFrameDecoder (giới hạn 64 KiB)
            LengthFieldPrepender
            ByteBuf handler / business handler
```

Tiến hành tuần tự:

1. **Baseline:** handler chỉ echo payload; đo success message/s, client latency p50/p95/p99, lỗi, EventLoop lag, CPU và direct memory.
2. **Gây nghẽn có kiểm soát trong môi trường thử nghiệm:** thêm `Thread.sleep(100)` trong callback của một nhóm request. Dùng nhiều TCP connections và quan sát các request **không sleep** nhưng cùng EventLoop vẫn bị chậm.
3. **Thay bằng schedule:** nếu delay chỉ để chờ thời gian, thay sleep bằng `ctx.executor().schedule()`. Kiểm chứng latency của channel khác giảm và timer response không tạo blocking.
4. **Mô phỏng JDBC blocking:** thay thao tác blocking bằng một worker pool có queue bounded. Đo queue depth, rejection rate, p99; tránh gọi `get()/join()/sync()` trong callback.
5. **Thử hai request cùng connection:** cố ý làm request A chậm hơn B; xác định protocol có cho phép response B về trước A không. Nếu không, thêm request ID/reordering hoặc xử lý tuần tự.
6. **Đo backpressure:** cho client đọc response chậm. Quan sát `isWritable()`, pending writes và bộ nhớ; đặt giới hạn request in-flight/queue.
7. **Bổ sung timer/timeout:** hủy request hết hạn và bảo đảm cleanup một lần, kể cả channel đóng trước result.
8. **Kiểm thử buffer lifetime:** dùng `EmbeddedChannel` cho handler/codec và cố tình thử trường hợp giữ `ByteBuf` qua callback (trong test), sau đó sửa bằng copy hoặc retain/release.

Khi so kết quả, phải giữ cùng workload, kích thước payload, số connection, máy chạy, JVM/Netty version, thread count và cách phát tải. Một cải thiện p99 chỉ có ý nghĩa khi **tỷ lệ lỗi/timeout không xấu đi** và load generator vẫn phát đủ offered traffic.

### Câu hỏi tự kiểm tra

1. Vì sao một `Thread.sleep(200)` ở handler có thể làm nhiều TCP connections khác bị chậm?
2. `ctx.executor().schedule()` khác `Thread.sleep()` ở điểm nào? Scheduled task có được phép gọi JDBC blocking không?
3. Tại sao `CompletableFuture.supplyAsync(...).get()` vẫn sai nếu `get()` được gọi từ EventLoop?
4. Trong trường hợp nào `ChannelFuture.sync()` là lựa chọn hợp lệ?
5. Vì sao Netty có thể ném `BlockingOperationException` khi chờ một future trên event loop?
6. `whenComplete()` có bảo đảm callback chạy trên EventLoop không? Cần điều phối thread thế nào nếu thay đổi state của channel?
7. Khi chuyển `ByteBuf` sang worker task, lỗi nào xảy ra nếu `SimpleChannelInboundHandler` auto-release trước khi worker đọc?
8. Vì sao thêm worker pool mà không giới hạn queue vẫn gây nguy hiểm?
9. Cần metric nào để chứng minh p99 tăng do EventLoop starvation thay vì mạng hoặc DB?
10. Vì sao timer timeout cũng có thể đến muộn nếu EventLoop đang bị block?
11. `Channel.isWritable() == false` liên quan thế nào đến outbound buffer, và điều gì nó **không** bảo đảm?
12. Tại sao test `EmbeddedChannel` phải được bổ sung bằng integration/benchmark trên socket thật?

**Kết luận:** Netty giúp nhiều kết nối chia sẻ một số ít EventLoop thread hiệu quả **khi mỗi callback trả quyền điều khiển nhanh**. Sleep, I/O đồng bộ và chờ Future ngay trên EventLoop làm mất lợi thế đó. Hãy dùng scheduling cho thời gian chờ, listener/callback cho future, executor có giới hạn cho API blocking, quản lý `ByteBuf` đúng ownership và kiểm soát backpressure để giữ latency, throughput và tính ổn định của client/server mạng.
