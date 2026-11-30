# Bảo toàn thứ tự thông điệp khi xử lý song song trong Netty

## 1. Bài toán: nhận đúng thứ tự nhưng phản hồi bị đảo

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta học xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; đồng thời tránh chặn event loop, quản lý `ByteBuf`, reference counting và backpressure. Một vấn đề thực tế xuất hiện khi đưa nghiệp vụ nặng sang worker pool: **thông điệp được nhận theo thứ tự nhưng kết quả xử lý song song có thể hoàn thành theo thứ tự khác**.

Giả sử client gửi ba yêu cầu liên tiếp trên một kết nối TCP hoặc WebSocket:

```text
Thứ tự nhận:       A       B       C
Thời gian xử lý:   80 ms   10 ms   25 ms
Thứ tự hoàn tất:   B       C       A
```

Nếu mỗi worker hoàn thành là gọi `channel.writeAndFlush(...)` ngay, client có thể nhìn thấy phản hồi `B, C, A`. Đối với chức năng tra cứu độc lập, có thể chấp nhận nếu protocol hỗ trợ correlation ID. Nhưng với giao thức yêu cầu **response đúng thứ tự request**, hoặc với cập nhật trạng thái phụ thuộc nhau, đây là lỗi tính đúng đắn.

Ví dụ tác vụ nghiệp vụ: client gửi lần lượt `setLimit(100)` rồi `increaseLimit(20)`. Nếu hai lệnh cùng sửa một bản ghi nhưng chạy song song và commit đảo thứ tự, kết quả sai có thể xảy ra **ngay cả khi server sắp xếp lại response trước khi gửi**. Vì vậy phải phân biệt thứ tự nhận, thứ tự thực thi, thứ tự commit và thứ tự phát kết quả.

Mục tiêu của bài học:

- Hiểu các bảo đảm về thứ tự của TCP, `EventLoop` và `ChannelPipeline`, cũng như những điều chúng **không** bảo đảm.
- Phân biệt xử lý tuần tự theo kết nối/khóa nghiệp vụ với xử lý song song nhưng phát kết quả có thứ tự.
- Thiết kế bộ đánh số thứ tự, vùng đệm kết quả có giới hạn, timeout và backpressure.
- Quản lý an toàn vòng đời `ByteBuf` khi bàn giao tác vụ cho worker thread.
- Kiểm thử tình huống worker hoàn tất đảo thứ tự bằng `EmbeddedChannel` mà không phụ thuộc vào `Thread.sleep()`.

## 2. Có những loại “thứ tự” nào?

| Loại thứ tự | Ví dụ | Ai cần bảo đảm? |
| --- | --- | --- |
| **Thứ tự byte trên một TCP stream** | Byte của A đi trước byte của B | TCP bảo đảm thứ tự byte đã giao; codec xác định ranh giới message |
| **Thứ tự inbound message** | Decoder phát A, B, C | Pipeline của cùng Channel trong mô hình EventLoop tuần tự và codec đúng |
| **Thứ tự bắt đầu xử lý** | Worker nhận A rồi B | Cơ chế dispatch; không tự quyết định thời điểm hoàn tất |
| **Thứ tự hoàn tất tính toán** | B xong trước A | Không có bảo đảm khi task chạy song song |
| **Thứ tự side effect/commit** | Ghi database A rồi B | Transaction, serial executor, phân vùng theo key hoặc giao thức nghiệp vụ |
| **Thứ tự outbound response** | Client nhận response A, B, C | Bộ điều phối gửi và pipeline outbound |
| **Thứ tự xuyên kết nối** | Hai client cùng sửa một tài khoản | Cơ chế phối hợp chung theo entity/key; một EventLoop riêng không giải quyết |

**TCP là byte stream có thứ tự**, không mang ranh giới “message A”. Nếu ứng dụng dùng length-field protocol, HTTP hay WebSocket, decoder phải dựng message đúng quy tắc. Khi đã nhận ra A/B/C, mã xử lý vẫn có thể làm đảo thứ tự nếu đưa chúng sang thread pool.

Ví dụ đơn giản:

```java
// Ý tưởng minh họa; đừng gọi write trực tiếp từ worker tùy tiện.
workerPool.execute(() -> {
    Result result = calculate(request);
    channel.writeAndFlush(encode(result));
});
```

Worker của B có thể đến lệnh `writeAndFlush` trước worker của A. Netty sẽ xử lý các thao tác write theo thứ tự chúng đến pipeline, **không có cách nào suy ra thứ tự request ban đầu từ các task độc lập**.

## 3. EventLoop có bảo đảm điều gì?

Thông thường, một `Channel` được gắn với một `EventLoop`. Các callback I/O và handler không được chuyển ra ngoài được thực hiện tuần tự trên executor của Channel đó. Trong pipeline inbound thông thường, khi Netty giải mã A rồi B, handler sẽ nhận callback cho A trước B.

Điều này đem lại ba lợi ích:

1. State gắn với một Channel (chẳng hạn `nextSequence`, bộ đếm hoặc map kết quả) có thể được sửa trên EventLoop mà không cần khóa giữa các callback cùng executor.
2. Các write được **phát theo một thứ tự duy nhất trên EventLoop** sẽ có thứ tự đưa vào outbound pipeline rõ ràng.
3. Khi worker hoàn tất, có thể quay về `ctx.executor().execute(...)` để hợp nhất kết quả theo thứ tự trong một nơi.

Tuy nhiên, cần hiểu giới hạn:

- Một `Channel` không có nghĩa mọi công việc của ứng dụng đều chạy trên EventLoop. `CompletableFuture`, thread pool, callback từ broker hoặc database có thể chạy ở thread khác.
- Những task được nhiều worker khác nhau submit vào EventLoop có thứ tự **theo thời điểm submit/được xếp lịch**, không theo request ID gốc.
- Hai `Channel` khác nhau có thể nằm trên các EventLoop khác nhau; thứ tự xuyên Channel không tự được bảo đảm.
- Khi gắn `EventExecutorGroup` vào handler, cần xem callback thực tế chạy trên executor nào và đường bàn giao asynchronous. Không suy luận rằng một worker pool bất kỳ sẽ giữ thứ tự hoàn tất.
- Trong HTTP/2, mỗi stream có thứ tự riêng; không nên tự giả định các message của nhiều stream có thứ tự tổng thể. Với UDP, datagram có thể mất hoặc đến đảo thứ tự ngay từ mạng.

Vì vậy, giải pháp đúng phụ thuộc **phạm vi thứ tự mà protocol cam kết**: theo connection, theo session, theo stream, theo room, theo tài khoản hay theo một entity nghiệp vụ.

## 4. Ba chiến lược thiết kế

### 4.1. Chiến lược A: xử lý hoàn toàn tuần tự trên EventLoop

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    String request = frame.text();
    String response = fastNonBlockingLogic(request);
    ctx.writeAndFlush(new TextWebSocketFrame(response));
}
```

Đây là lựa chọn đơn giản nhất nếu logic **nhanh, không chặn**: không có worker song song để làm đảo thứ tự. Không gọi JDBC blocking, HTTP client đồng bộ, sleep, disk I/O hoặc CPU task dài trong callback; những tác vụ đó sẽ chặn nhiều Channel dùng chung EventLoop.

### 4.2. Chiến lược B: tuần tự theo khóa hoặc theo kết nối ở worker

Nếu A và B cùng sửa một thực thể, có thể đưa mọi tác vụ của cùng khóa nghiệp vụ vào **hàng đợi xử lý tuần tự** và chạy các khóa khác nhau song song. Ví dụ:

```text
Khóa customer-17: A1 → A2 → A3 (tuần tự)
Khóa customer-42: B1 → B2 → B3 (tuần tự)

Hai hàng đợi khóa khác nhau được chạy song song.
```

Điều quan trọng là **chỉ có một tác vụ cùng khóa đang được commit** tại mỗi thời điểm. Có thể hiện thực bằng actor, partition nhất quán theo key, một executor tuần tự trên mỗi phân vùng, hoặc cơ chế transaction/locking thích hợp. Không tạo vô hạn thread/executor theo từng connection hay entity.

Nếu task có side effect phụ thuộc thứ tự, đây thường là lựa chọn an toàn hơn so với chỉ sắp xếp lại response.

### 4.3. Chiến lược C: tính toán song song, phát kết quả theo thứ tự

Nếu từng request là tính toán **độc lập, không làm biến đổi shared state** (ví dụ chuyển đổi ảnh, parse, tìm kiếm độc lập), có thể cho worker tính song song rồi giữ kết quả hoàn tất trong buffer đến lượt phát.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Channel EventLoop
    participant W as Worker pool
    C->>E: Request A
    C->>E: Request B
    C->>E: Request C
    E->>W: Task A (seq=1)
    E->>W: Task B (seq=2)
    E->>W: Task C (seq=3)
    W-->>E: Result B (seq=2)
    Note over E: Giữ B chờ seq=1
    W-->>E: Result C (seq=3)
    Note over E: Giữ C chờ seq=1
    W-->>E: Result A (seq=1)
    E-->>C: Response A
    E-->>C: Response B
    E-->>C: Response C
```

Tư tưởng cốt lõi: **gắn sequence khi nhận, thực hiện song song, commit đầu ra tuần tự**.

| Cách làm | Bảo toàn thứ tự response? | Bảo toàn thứ tự side effect? | Giá phải trả |
| --- | --- | --- | --- |
| Xử lý tuần tự | Có | Có, trong phạm vi pipeline xử lý đã chọn | Throughput cho cùng luồng bị giới hạn |
| Song song rồi write ngay | Không | Không | Latency tốt cho kết quả độc lập, cần protocol cho out-of-order |
| Song song + reorder buffer | Có | **Không**, nếu tác vụ tự commit side effect | Tăng state, khả năng head-of-line blocking |
| Tính song song + commit tuần tự | Có thể có | Có trong phạm vi bộ điều phối commit | Commit có thể trở thành nút thắt |

## 5. Bộ điều phối sequence cần giữ những bất biến nào?

Thiết kế một bộ reorder trên **mỗi Channel**:

```text
nextAssigned = 1    // Sequence được cấp cho request mới
nextToWrite = 1     // Sequence tiếp theo được phép gửi response

Worker result(seq=3):  ready[3] = result3
Worker result(seq=2):  ready[2] = result2
Không phát vì chưa có seq=1.

Worker result(seq=1):  ready[1] = result1
Phát 1, sau đó 2, rồi 3; tăng nextToWrite lên 4.
```

Cần duy trì các bất biến:

1. **Mỗi request được chấp nhận có đúng một sequence** cấp trong thứ tự inbound.
2. **Mỗi sequence có đúng một kết cục** (thành công, thất bại hoặc timeout). Kết quả đến muộn không được ghi thêm response thứ hai.
3. **Chỉ EventLoop sở hữu state**: map kết quả, counters, deadline và quyết định outbound.
4. **Chỉ phát sequence đúng `nextToWrite`**; sau đó mới tăng con trỏ.
5. **Số request đã nhận nhưng chưa được phát kết quả phải có giới hạn**.
6. **Dung lượng kết quả lưu tạm phải có giới hạn byte**, không chỉ giới hạn số message.
7. **Không chờ vô hạn một lỗ hổng sequence**: task treo cần timeout/cancel hoặc policy đóng phiên.

Một cấu hình minh họa:

```text
MAX_IN_FLIGHT_PER_CHANNEL = 32
RESUME_READ_AT           = 16
MAX_REQUEST_BYTES        = 8 KiB
MAX_REPLY_BYTES          = 8 KiB
MAX_READY_BYTES          = 256 KiB
MAX_WRITE_BATCH          = 16 responses
TASK_DEADLINE            = 3 seconds (ví dụ)
```

Đây là ví dụ cho bài học, cần điều chỉnh theo payload thật, latency p99, memory budget và tổng số kết nối. Ngay cả với quota per-channel, phải có giới hạn tổng node và hàng đợi worker executor có giới hạn.

## 6. Ví dụ triển khai: xử lý song song nhưng gửi response đúng thứ tự

Đoạn code sau dùng **Netty 4.1** và `CompletableFuture` của Java. Mỗi `OrderedReplyHandler` thuộc về **một Channel**. Mỗi request văn bản được đánh số ngay trong callback inbound, sau đó tính toán trên worker pool. Worker chỉ bàn giao kết quả về EventLoop; code trên EventLoop ghép sequence, giới hạn số kết quả và gửi response theo thứ tự.

Để ví dụ tự chứa, nghiệp vụ minh họa là chuyển văn bản thành chữ hoa. Khi thay bằng tác vụ thật, chỉ nên xử lý song song các công việc độc lập và không có side effect phụ thuộc thứ tự; phần thực thi ở worker **không được thao tác trực tiếp với buffer inbound đã tự giải phóng**.

### 6.1. Handler có reorder buffer, timeout và backpressure

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class OrderedReplyHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private static final int MAX_INPUT_BYTES = 8 * 1024;
    private static final int MAX_REPLY_BYTES = 8 * 1024;
    private static final long MAX_READY_BYTES = 256L * 1024;
    private static final int MAX_IN_FLIGHT = 32;
    private static final int RESUME_AT = 16;
    private static final int MAX_WRITE_BATCH = 16;
    private static final int TASK_TIMEOUT_SECONDS = 3;

    private final Executor workerPool;

    // Tất cả state bên dưới chỉ được truy cập trên EventLoop của Channel.
    private final Map<Long, CompletableFuture<String>> running =
            new HashMap<>();
    private final Map<Long, ScheduledFuture<?>> deadlines =
            new HashMap<>();
    private final TreeMap<Long, byte[]> ready = new TreeMap<>();

    private ChannelHandlerContext ctx;
    private long nextAssigned = 1;
    private long nextToWrite = 1;
    private long readyBytes;
    private int inFlight;
    private boolean readPaused;
    private boolean drainScheduled;
    private boolean stopped;

    public OrderedReplyHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }
        if (frame.content().readableBytes() > MAX_INPUT_BYTES
                || inFlight >= MAX_IN_FLIGHT) {
            // Lỗi protocol/quota: phiên này cần đóng hoặc replay theo policy.
            stopAndClose();
            return;
        }

        // Sao chép payload thành String khi frame inbound còn hợp lệ.
        // SimpleChannelInboundHandler sẽ auto-release frame sau callback.
        String request = frame.text();
        long sequence = nextAssigned++;
        inFlight++;

        CompletableFuture<String> work;
        try {
            work = CompletableFuture.supplyAsync(
                    () -> calculateIndependent(request), workerPool);
        } catch (RejectedExecutionException overloaded) {
            // Worker pool cũng phải có queue bounded và policy khi quá tải.
            stopAndClose();
            return;
        }

        running.put(sequence, work);
        try {
            ScheduledFuture<?> timer = ctx.executor().schedule(
                    () -> settle(sequence, null, new TimeoutException()),
                    TASK_TIMEOUT_SECONDS, TimeUnit.SECONDS);
            deadlines.put(sequence, timer);
        } catch (RejectedExecutionException shuttingDown) {
            stopAndClose();
            return;
        }

        // whenComplete có thể được gọi từ bất kỳ worker thread nào.
        // Không trực tiếp sửa ready/nextToWrite trên worker.
        work.whenComplete((result, failure) -> {
            try {
                ctx.executor().execute(
                        () -> settle(sequence, result, failure));
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop đang shutdown; handler cleanup ở vòng đời Channel.
                // Không giữ ByteBuf trong callback này.
            }
        });

        if (inFlight >= MAX_IN_FLIGHT) {
            pauseReads();
        }
    }

    // Chạy trên EventLoop, bất kể work xong hay timeout xảy ra trước.
    private void settle(long sequence, String result, Throwable failure) {
        if (stopped) {
            return;
        }
        CompletableFuture<String> work = running.remove(sequence);
        if (work == null) {
            return; // Đã xử lý timeout/completion: bỏ kết quả đến muộn.
        }

        ScheduledFuture<?> timer = deadlines.remove(sequence);
        if (timer != null) {
            timer.cancel(false);
        }
        if (failure instanceof TimeoutException) {
            work.cancel(true); // Best effort; không bảo đảm ngắt tác vụ CPU.
        }

        String reply = failure == null
                ? "OK|" + sequence + "|" + result
                : "ERROR|" + sequence + "|task_failed";
        byte[] data = reply.getBytes(StandardCharsets.UTF_8);

        if (data.length > MAX_REPLY_BYTES) {
            data = ("ERROR|" + sequence + "|reply_too_large")
                    .getBytes(StandardCharsets.UTF_8);
        }
        if (readyBytes + data.length > MAX_READY_BYTES) {
            stopAndClose();
            return;
        }

        ready.put(sequence, data);
        readyBytes += data.length;
        scheduleDrain();
    }

    private static String calculateIndependent(String request) {
        // Minh họa nghiệp vụ không có side effect phụ thuộc thứ tự.
        // Thay bằng xử lý CPU độc lập, không gọi blocking I/O trên EventLoop.
        return request.toUpperCase(Locale.ROOT);
    }

    // Chỉ xếp một drain task trên EventLoop tại một thời điểm.
    private void scheduleDrain() {
        if (stopped || drainScheduled || ctx == null
                || !ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || !ready.containsKey(nextToWrite)) {
            return;
        }

        drainScheduled = true;
        try {
            ctx.executor().execute(() -> {
                drainScheduled = false;
                drainOrdered();
            });
        } catch (RejectedExecutionException shuttingDown) {
            drainScheduled = false;
            stopAndClose();
        }
    }

    private void drainOrdered() {
        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        int written = 0;
        while (written < MAX_WRITE_BATCH
                && ctx.channel().isWritable()) {
            byte[] data = ready.remove(nextToWrite);
            if (data == null) {
                break; // Còn thiếu sequence này; chờ worker/timeout.
            }

            readyBytes -= data.length;
            nextToWrite++;
            inFlight--;

            // Chuyển ownership frame cho Netty outbound pipeline.
            ctx.write(new TextWebSocketFrame(Unpooled.wrappedBuffer(data)))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            written++;
        }
        if (written > 0) {
            ctx.flush(); // Flush batch, tránh flush riêng từng response.
        }

        resumeReadsIfPossible();
        scheduleDrain(); // Còn response liền kề thì xử lý ở lượt tiếp theo.
    }

    private void pauseReads() {
        if (!readPaused) {
            readPaused = true;
            ctx.channel().config().setAutoRead(false);
        }
    }

    private void resumeReadsIfPossible() {
        if (readPaused && !stopped
                && inFlight <= RESUME_AT
                && ctx.channel().isActive()
                && ctx.channel().isWritable()) {
            readPaused = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (!ctx.channel().isWritable()) {
            pauseReads();
        } else {
            scheduleDrain();
            resumeReadsIfPossible();
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void stop() {
        if (stopped) {
            return;
        }
        stopped = true;
        for (ScheduledFuture<?> timer : deadlines.values()) {
            timer.cancel(false);
        }
        deadlines.clear();
        for (CompletableFuture<String> work : running.values()) {
            work.cancel(true); // Bỏ kết quả; task đang chạy có thể vẫn tiếp tục.
        }
        running.clear();
        ready.clear(); // Chỉ chứa byte[] do handler còn sở hữu.
        readyBytes = 0;
        inFlight = 0;
    }

    private void stopAndClose() {
        stop();
        if (ctx != null) {
            ctx.close();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        stop();
        super.handlerRemoved(ctx);
    }
}
```

Trong ví dụ, mỗi request được phép chiếm một slot `inFlight` cho đến khi **response của nó được phát theo đúng thứ tự**, thay vì trả slot ngay khi worker tính xong. Điều này ngăn trường hợp A bị treo nhưng B/C/D/… hoàn thành không ngừng và làm vùng chờ thứ tự phình vô hạn.

**Chính sách overload:** ví dụ đóng Channel nếu có frame vượt hạn mức, worker pool từ chối hoặc không thể giữ thêm kết quả. Trong ứng dụng cần delivery guarantee, phải thay quyết định này bằng cơ chế ngừng demand, trả mã lỗi phù hợp và/hoặc replay từ nguồn bền vững. Đóng Channel không tự bảo đảm message nghiệp vụ đã được xử lý.

### 6.2. Tạo worker pool có giới hạn

Không dùng một executor có queue vô hạn cho hàng chục nghìn Channel. Ví dụ tạo một pool chung khi khởi động ứng dụng:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        4, 4,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

// Mỗi Channel tạo new OrderedReplyHandler(businessPool).
// Đóng pool có kiểm soát khi shutdown server.
```

Hai lớp quota bổ sung cho nhau:

- `MAX_IN_FLIGHT` hạn chế số công việc đang chờ trên **một Channel**.
- Worker pool và queue bounded hạn chế số task đang chạy/chờ cho **toàn tiến trình**.

Không gửi hàng triệu `eventLoop.execute(...)` từ upstream rồi chỉ kiểm tra quota bên trong callback, vì EventLoop task queue đã phình trước khi admission được kiểm tra. Với producer ngoài EventLoop, cần cơ chế cấp credit hoặc bounded mailbox ngay ở ranh giới gửi.

### 6.3. Thứ tự pipeline WebSocket

Một server WSS có thể dùng cấu trúc:

```java
channel.pipeline()
       .addLast("tls", sslContext.newHandler(channel.alloc()))
       .addLast("http", new HttpServerCodec())
       .addLast("httpAggregator", new HttpObjectAggregator(65536))
       .addLast("websocket", new WebSocketServerProtocolHandler("/ws"))
       .addLast("frameAggregator", new WebSocketFrameAggregator(8192))
       .addLast("orderedReply", new OrderedReplyHandler(businessPool));
```

Đoạn trên là phần minh họa pipeline bên trong initializer; các biến `sslContext`, `channel`, `businessPool` và import các handler tương ứng phải được khai báo trong chương trình. `WebSocketFrameAggregator` gộp frame phân mảnh thành message hoàn chỉnh trong giới hạn kích thước. Nếu bỏ nó, một message có thể được chia thành `TextWebSocketFrame` ban đầu và các `ContinuationWebSocketFrame`; handler chỉ nhận Text frame sẽ **không xử lý toàn bộ message**.

Chỉ phát WebSocket response sau khi handshake HTTP Upgrade thành công. Đối với giao thức TCP tùy biến, thay WebSocket codec bằng decoder xác định ranh giới message (chẳng hạn length-field framing) và dùng response type tương ứng.

## 7. Vì sao phải trở lại EventLoop để hợp nhất kết quả?

Một task xử lý song song có thể hoàn tất trên bất kỳ worker thread nào. Nếu worker trực tiếp sửa `TreeMap`, `nextToWrite` hay `inFlight`, các thread có thể làm mất kết quả, phát trùng hoặc phát sai thứ tự do race condition.

Trong mẫu trên:

```text
Worker thread:
  compute(request)
  -> whenComplete(...)
  -> ctx.executor().execute(onCompletion)

EventLoop:
  onCompletion
  -> kiểm tra sequence còn hợp lệ
  -> đưa kết quả vào ready
  -> drain các response liên tiếp bắt đầu từ nextToWrite
```

Việc `ctx.executor().execute(...)` không tự bảo toàn thứ tự **giữa các completion**. Nó chỉ giúp mọi thao tác đối với state của một Channel trở về một executor tuần tự. Chính điều kiện `sequence == nextToWrite` và bản đồ `ready` mới khôi phục thứ tự yêu cầu.

**Lưu ý về Java memory visibility:** đưa tác vụ vào executor theo cơ chế thread-safe giúp chuyển giao dữ liệu kết quả giữa worker và EventLoop theo hợp đồng của executor tương ứng. Nhưng không được biến cấu trúc `HashMap` đang dùng trong handler thành tài nguyên chia sẻ cho mọi thread; giữ một chủ sở hữu rõ ràng vẫn dễ chứng minh tính đúng đắn hơn.

## 8. Head-of-line blocking và giới hạn reorder buffer

Khi A mất 10 giây còn B/C xong sau 10 ms, một protocol bắt buộc trả kết quả theo thứ tự sẽ phải đợi A trước khi phát B và C. Đây là **head-of-line blocking ở tầng ứng dụng**.

```text
t = 0 ms      A, B, C được nhận và dispatch.
t = 10 ms     B hoàn tất → ready[2].
t = 20 ms     C hoàn tất → ready[3].
t = 3.000 ms  A timeout → ready[1] = ERROR.
t ≈ 3.000 ms  Phát ERROR(A), rồi B, rồi C.
```

Nếu không có deadline, A có thể giữ B/C trong buffer vô hạn. Nếu liên tục nhận thêm request sau khi B/C hoàn tất mà không giới hạn in-flight, vùng nhớ có thể tăng theo lượng request.

Các biện pháp cần kết hợp:

| Biện pháp | Giúp giải quyết gì? |
| --- | --- |
| `MAX_IN_FLIGHT` | Giới hạn tổng request đã chấp nhận nhưng chưa phát kết quả |
| `MAX_READY_BYTES` | Giới hạn bộ nhớ kết quả đã hoàn thành nhưng đang chờ |
| `TASK_TIMEOUT` | Thay tác vụ treo bằng outcome kết thúc hoặc đóng phiên theo policy |
| `MAX_WRITE_BATCH` | Giữ EventLoop công bằng giữa nhiều Channel |
| `Channel.isWritable()` | Không tiếp tục đẩy kết quả khi outbound transport đang chịu áp lực |
| `AUTO_READ=false` | Làm chậm luồng request inbound từ socket khi quá nhiều kết quả chưa phát |
| Bounded worker pool | Ngăn queue task toàn process tăng vô hạn |

**Timeout không có nghĩa là side effect đã bị hủy.** `CompletableFuture.cancel(true)` không bảo đảm đã ngắt một supplier đang chạy. Mẫu phù hợp nhất cho timeout tạo error là công việc **không có side effect**, hoặc công việc có token hủy và bảo đảm idempotency/transaction riêng.

Nếu yêu cầu protocol cho phép trả kết quả ngoài thứ tự, gửi kèm correlation ID/sequence và cho client tự ghép có thể loại bỏ head-of-line blocking tại server. Nhưng đó là một **thay đổi hợp đồng giao thức**; không nên tự ý áp dụng khi client đang đòi response theo thứ tự.

## 9. Thứ tự response và thứ tự cập nhật database là hai bài toán

Giả sử client gửi:

```text
seq=10: setBalance(100)
seq=11: withdraw(30)
```

Nếu hai worker sửa cùng bản ghi song song, có thể xảy ra:

1. Worker 11 đọc số dư cũ và trừ 30.
2. Worker 10 ghi số dư thành 100 sau đó.
3. Server sắp xếp output `response10` trước `response11`.

Client thấy response “đúng thứ tự” nhưng số dư cuối cùng sai hoặc kết quả không nhất quán. **Reorder buffer chỉ kiểm soát thứ tự phát kết quả; nó không điều phối giao dịch.**

Các cách giải quyết đúng tùy mô hình dữ liệu:

- **Serial executor theo entity key:** mọi lệnh tác động cùng tài khoản đi qua một actor/partition và commit tuần tự; những tài khoản khác xử lý song song.
- **Transaction và optimistic concurrency:** gắn version, kiểm tra expected version, xử lý retry/conflict có chính sách, bảo đảm không mất cập nhật.
- **Tính toán song song, commit tuần tự:** phần CPU độc lập chạy song song, sau đó áp dụng thay đổi vào state bằng một coordinator theo sequence. Không được để worker tự commit trước coordinator.
- **Event sourcing:** append event vào log có thứ tự cho từng aggregate/partition; consumers xử lý theo offset với bảo đảm idempotency.

Một ví dụ bố trí theo khóa:

```mermaid
flowchart TD
    I["Inbound commands"] --> K{"Business key?"}
    K -->|account-1| P1["Partition / Actor 1<br/>xử lý tuần tự"]
    K -->|account-2| P2["Partition / Actor 2<br/>xử lý tuần tự"]
    K -->|account-3| P3["Partition / Actor 3<br/>xử lý tuần tự"]
    P1 --> DB["State / transactional store"]
    P2 --> DB
    P3 --> DB
```

Đặt route theo key chưa đủ nếu nhiều process cùng ghi một đối tượng mà không có phối hợp/transaction nhất quán. Cần xác định **một nơi có quyền quyết định thứ tự commit** hoặc quy tắc concurrency control ở storage.

## 10. Bảo toàn thứ tự qua reconnect và nhiều Channel

Các sequence số `1, 2, 3...` trong mẫu handler chỉ có ý nghĩa trong **vòng đời một Channel**. Khi TCP/WSS kết nối lại, Channel mới có handler mới và counter mới. Nếu protocol yêu cầu duy trì thứ tự xuyên reconnect, cần sequence ở tầng session hoặc business event.

Ví dụ protocol:

```json
{"session":"s-42","sequence":105,"command":"increase","amount":20}
```

Server xác nhận:

```json
{"session":"s-42","sequence":105,"status":"committed"}
```

Các trường hợp phải thiết kế:

- **Duplicate:** client retry cùng sequence vì mất ACK; server không thực thi side effect lần hai nếu lệnh đã commit.
- **Gap:** đã nhận seq=107 nhưng chưa có 106; server phải đợi có hạn mức, yêu cầu retransmit hoặc từ chối theo protocol.
- **Reconnect:** client thông báo offset/sequence đã được xác nhận; server phục hồi từ state bền vững.
- **Nhiều device/connection:** cần định nghĩa có một thứ tự chung hay thứ tự độc lập cho từng stream.
- **Failover giữa node:** sequence và kết quả commit quan trọng cần tồn tại ở nơi có thể phục hồi, không chỉ trong bộ nhớ EventLoop cũ.

Không dùng timestamp máy client làm thứ tự tuyệt đối: đồng hồ có thể lệch, bị sửa và không phân giải được hai event cùng thời điểm. Dùng sequence/offset do một coordinator hoặc nguồn log có thẩm quyền cấp khi cần tổng thứ tự.

## 11. Thứ tự outbound khi có nhiều producer

Ngay cả khi handler request-response đã reorder đúng, một hệ thống có thể có **notification producer**, heartbeat, scheduler hoặc admin command đồng thời gọi `channel.writeAndFlush()`. Khi các nguồn này không dùng cùng bộ điều phối, thứ tự giữa response và notification không được xác định bởi bộ đếm request.

Ví dụ:

```text
Request response stream : response(seq=1), response(seq=2)
Notification stream     : notification(state=updated)

Nếu notification đi thẳng vào Channel từ một callback khác,
client có thể nhận nó xen giữa hai response.
```

Nếu hợp đồng chỉ yêu cầu các response cùng loại theo sequence thì việc xen thông báo có thể hợp lệ. Nếu cần **một thứ tự tổng thể** cho mọi outbound message, tất cả producer phải đưa thông điệp vào **một outbound sequencer** hoặc một log chung có thứ tự, cùng admission quota và chính sách flush.

Chỉ “gọi `writeAndFlush()` từ EventLoop” không đủ để xác định thứ tự giữa các nguồn độc lập nếu chúng đưa lệnh vào EventLoop ở các thời điểm không có quan hệ trước-sau được thiết kế.

## 12. Quản lý ByteBuf và reference counting khi xử lý song song

`TextWebSocketFrame`, `BinaryWebSocketFrame` và các lớp `WebSocketFrame` khác giữ `ByteBuf` có reference counting. `SimpleChannelInboundHandler` mặc định **auto-release message** được xử lý sau khi `channelRead0()` trả về.

**Cách đơn giản nhất:** trích dữ liệu thành đối tượng độc lập trước khi dispatch:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String command = frame.text(); // Nội dung độc lập với ByteBuf gốc.
    workerPool.execute(() -> {
        String result = calculate(command);
        ctx.executor().execute(() -> publish(result));
    });

    // Inbound frame được SimpleChannelInboundHandler auto-release.
}
```

Các phương thức `calculate`, `publish` minh họa API nghiệp vụ do ứng dụng định nghĩa; code production phải quản lý overload, shutdown và sequence như phần trước.

**Nếu thật sự phải giữ chính frame/buffer qua callback:**

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    frame.retain(); // Một reference riêng cho task async.
    try {
        workerPool.execute(() -> {
            try {
                consumeBytes(frame.content());
            } finally {
                frame.release(); // Trả reference của task.
            }
        });
    } catch (RejectedExecutionException rejected) {
        frame.release(); // Task chưa nhận ownership.
        throw rejected;
    }

    // Lớp cha vẫn auto-release reference inbound ban đầu.
}
```

Với cách thứ hai, worker phải biết chính xác ownership; việc `ByteBuf` không thread-safe cho ghi đồng thời cũng cần được tôn trọng. Nếu task bị hủy trước khi chạy, cleanup reference không thể dựa duy nhất vào `finally` trong task: cần cơ chế hủy gắn với release đúng một lần. Khi payload lớn, `retain()` có thể khiến vùng nhớ nền bị giữ lâu; cân nhắc copy vùng cần dùng hoặc dùng cơ chế streaming/chunking có hạn mức.

**Không làm thế này:**

```java
// SAI nếu nằm trong SimpleChannelInboundHandler.channelRead0:
workerPool.execute(() -> parse(frame.content()));
// Callback có thể return và frame bị auto-release trước khi worker đọc.
```

Sau khi gọi `ctx.write(...)` với một frame outbound, quyền sở hữu frame đã chuyển vào pipeline; không tự `release()` lần nữa trong listener. Nếu giữ frame chờ trong một queue ứng dụng, phải giải phóng nó khi timeout/đóng/hủy trước lúc chuyển giao.

## 13. Kiểm thử thứ tự bằng EmbeddedChannel, không dùng sleep

Kịch bản kiểm thử giá trị nhất là **chủ động điều khiển thứ tự hoàn tất của các worker**. Dùng một executor thủ công nhận task vào deque; test có thể chạy task thứ hai trước task thứ nhất một cách xác định.

### 13.1. Executor kiểm soát tiến độ

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Deque<Runnable> pending = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        pending.addLast(task);
    }

    void runFirst() {
        pending.removeFirst().run();
    }

    void runLast() {
        pending.removeLast().run();
    }

    int pendingTasks() {
        return pending.size();
    }
}
```

### 13.2. Test result 2 hoàn tất trước result 1

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderedReplyHandlerTest {

    @Test
    void workerFinishesOutOfOrderButResponsesRemainOrdered() {
        ManualExecutor workers = new ManualExecutor();
        EmbeddedChannel ch =
                new EmbeddedChannel(new OrderedReplyHandler(workers));

        ch.writeInbound(new TextWebSocketFrame("first"));
        ch.writeInbound(new TextWebSocketFrame("second"));
        assertEquals(2, workers.pendingTasks());

        // Worker của request thứ hai hoàn tất trước.
        workers.runLast();
        ch.runPendingTasks();
        assertNull(ch.readOutbound()); // seq=2 đang đợi seq=1.

        workers.runFirst();
        ch.runPendingTasks();

        TextWebSocketFrame one = ch.readOutbound();
        TextWebSocketFrame two = ch.readOutbound();
        assertNotNull(one);
        assertNotNull(two);
        assertEquals("OK|1|FIRST", one.text());
        assertEquals("OK|2|SECOND", two.text());

        one.release(); // Test sở hữu outbound message đọc ra.
        two.release();
        ch.finishAndReleaseAll();
    }
}
```

Test này kiểm chứng **logic thứ tự tại handler**, chưa kiểm thử TCP, WebSocket handshake hoặc TLS. `EmbeddedChannel` có event loop tích hợp và hàng đợi task; gọi `runPendingTasks()` ở những điểm hoàn tất để callback đã được xếp lịch chạy. Với phiên bản Netty cụ thể, nếu còn task nối tiếp được lên lịch trong lúc drain, có thể cần chạy thêm pending tasks đến khi ổn định. Không sử dụng delay thời gian thật để hy vọng “worker 2 nhanh hơn” vì test dễ flake.

### 13.3. Những kịch bản kiểm thử bắt buộc

| Kịch bản | Kỳ vọng |
| --- | --- |
| A/B/C cùng hoàn thành đúng thứ tự | Phát response A/B/C |
| B/C hoàn tất trước A | Chưa phát B/C; khi A xong phát A/B/C |
| A timeout, B thành công | Phát lỗi A rồi kết quả B; bỏ kết quả A đến muộn |
| Worker trả lỗi | Tạo một outcome lỗi cho đúng sequence, không kẹt con trỏ |
| Đạt MAX_IN_FLIGHT | Tạm dừng auto-read; nếu vẫn nhận vượt hạn thì theo overload policy |
| Channel trở thành unwritable | Không đẩy thêm response; chờ event writable |
| Channel đóng khi có task đang chạy | Hủy timer, bỏ callback muộn, dọn state/buffer |
| Worker pool từ chối task | Fail/close có kiểm soát; không leak reference |
| Result vượt MAX_REPLY_BYTES | Không giữ dữ liệu không giới hạn; trả lỗi giới hạn |
| Nhiều Channel | Mỗi handler có state và sequence độc lập |
| Hai request cùng sửa một entity | Test transaction/serial executor riêng; reorder response không đủ |
| Reconnect/duplicate sequence | Test protocol idempotency và replay ngoài bộ đếm Channel |

Một test đáng giá nữa là dùng `EmbeddedChannel.advanceTimeBy(...)` hoặc cơ chế thời gian ảo tương ứng **nếu phiên bản Netty đang dùng hỗ trợ**, chạy scheduled tasks và xác nhận timeout của sequence bị treo. Với socket thực, bổ sung integration test cho codec/framing, pipelined requests, WebSocket fragmentation và backpressure.

## 14. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| “TCP đúng thứ tự nên worker pool cũng đúng thứ tự” | Response đảo | Cấp sequence và điều phối completion |
| Gọi `writeAndFlush` trực tiếp từ các worker | Thứ tự write phụ thuộc worker hoàn tất | Trở về EventLoop, dùng ordered drain |
| Dùng `synchronized` quanh thao tác thêm kết quả rồi write ngay | Không giải quyết gap sequence | Chỉ phát `nextToWrite`, giữ kết quả đến sớm |
| Dùng map không giới hạn để đợi A | OOM khi A chậm/treo | Giới hạn in-flight, bytes và deadline |
| Giảm in-flight ngay khi task xong | Tiếp tục nhận vô hạn B/C trong khi A kẹt | Giữ slot tới khi response được phát theo thứ tự |
| Chỉ reorder response, không quản lý database commit | Side effect có thể đảo/lost update | Serial theo key hoặc transaction có kiểm soát |
| Dùng chung một sequencer cho mọi Channel không có chủ đích | Các client chặn nhau | Phân phạm vi sequence theo hợp đồng |
| Giả định `cancel(true)` chắc chắn dừng task | Side effect muộn vẫn có thể xảy ra | Idempotency, transaction, cooperative cancellation |
| Giữ `ByteBuf` sau callback mà không retain | Use-after-release | Copy dữ liệu hoặc retain/release rõ ràng |
| Không dọn timers/ready khi Channel đóng | Memory leak, callback trễ ghi vào Channel cũ | Cleanup ở `channelInactive`/`handlerRemoved` |
| Tiếp tục drain khi Channel unwritable | Outbound buffer tăng | Kết hợp `isWritable()` và bounded batch |
| Gọi blocking `Future.get()` trên EventLoop để “đợi theo thứ tự” | Chặn I/O nhiều Channel, nguy cơ deadlock | Dùng callback, reorder buffer, timeout |

## 15. Quan sát vận hành và điều chỉnh

Nếu protocol cần thứ tự tuyệt đối ở một session, nên đo ít nhất:

| Metric | Ý nghĩa |
| --- | --- |
| `business_inflight_per_channel` | Số request đã chấp nhận chưa phát kết quả |
| `business_reorder_ready_bytes` | Dung lượng kết quả chờ thiếu sequence |
| `business_reorder_gap_age_seconds` | Thời gian sequence đầu hàng bị thiếu |
| `business_task_duration_seconds` | Latency của worker, nên theo phân vị |
| `business_task_timeout_total` | Số request không hoàn tất trước deadline |
| `business_worker_rejected_total` | Pool/queue chung đã quá tải |
| `business_ordered_response_delay_seconds` | Độ trễ do chờ kết quả trước dù task đã hoàn tất |
| `channel_unwritable_duration_seconds` | Áp lực outbound làm chậm ordered drain |
| `event_loop_lag_seconds` | Phát hiện blocking/starvation trên EventLoop |
| `business_duplicate_or_late_result_total` | Các callback muộn bị bỏ sau timeout/close |

Tách hai nguồn chậm: **worker xử lý lâu** và **transport không ghi kịp**. Nếu kết quả đã hoàn tất nhưng không phát được vì `nextToWrite` đang thiếu, cần xem gap age và deadline. Nếu tất cả kết quả liền kề nhưng Channel unwritable, cần xem outbound pending và backpressure của client.

Để không quá tải hệ thống giám sát, dùng nhãn có cardinality thấp (service, loại tác vụ, trạng thái lỗi) và theo dõi ID connection/request trong trace có kiểm soát; không biến mỗi sequence thành nhãn Prometheus.

## 16. Bài tập vận dụng

**Bài 1 — Thứ tự request/response.** Client gửi A/B/C, worker hoàn tất C/A/B. Hãy tự điền `ready` và `nextToWrite` sau từng completion. Giải thích tại sao response cuối vẫn A/B/C.

**Bài 2 — Lỗ hổng sequence.** Task seq=1 bị treo, seq=2..50 hoàn thành. Thiết kế quota per-Channel, timeout và overflow policy để không giữ dữ liệu vô hạn; nêu những message nào có thể được replay.

**Bài 3 — Side effect.** Hai request `setQuantity(10)` và `decreaseQuantity(3)` được gửi trên cùng session. Viết hai thiết kế: một serial executor theo SKU và một phương án transaction/version. Chứng minh reorder response đơn thuần chưa đủ.

**Bài 4 — Nhiều kết nối.** Hai client cùng cập nhật một tài khoản trên hai Channel thuộc các EventLoop khác nhau. Xác định nơi phải quyết định thứ tự commit và chính sách xử lý duplicate.

**Bài 5 — Kiểm thử ngẫu nhiên.** Dùng `ManualExecutor` của mục 13, mô phỏng mọi hoán vị thứ tự hoàn tất của ba request, cùng các kết quả lỗi/timeout. Tập trung kiểm tra invariants: không phát trùng, không vượt quota, và sequence outbound tăng liên tục.

**Bài 6 — Memory safety.** Thay `String request = frame.text()` bằng việc giữ `frame.content()` trong worker. Giải thích khi nào phải `retain()`, ai `release()`, và hậu quả của việc hủy task trước khi callback chạy.

### Gợi ý đáp án trọng tâm

- Bài 1: `ready` giữ kết quả C, rồi A; khi A đến có thể phát A nhưng phải đợi B; khi B đến phát B rồi C.
- Bài 2: in-flight và ready bytes đều giới hạn; task 1 cần timeout hoặc đóng session; replay dùng sequence được xác nhận bởi protocol, không chỉ Netty write future.
- Bài 3: dữ liệu phụ thuộc thứ tự phải có điểm commit tuần tự hoặc concurrency control; ghép response sau commit không sửa được state đã sai.
- Bài 4: chọn coordinator/partition theo account key hoặc transaction ở storage; EventLoop riêng không tạo tổng thứ tự.
- Bài 5: kiểm tra từng message được cấp đúng một outcome; không gửi message nào trước con trỏ phát.
- Bài 6: giữ borrowed buffer sau callback sẽ use-after-release; retain cần đối ứng release cả success, error, cancel và shutdown.

## 17. Kết luận

Netty có thể giữ thứ tự **xử lý callback trên một EventLoop**, nhưng đưa tác vụ nghiệp vụ sang worker pool làm **thứ tự hoàn tất không còn gắn với thứ tự inbound**. Giải pháp cần dựa trên hợp đồng của dữ liệu: xử lý tuần tự theo kết nối hoặc entity khi thứ tự side effect quan trọng; với tính toán độc lập, có thể xử lý song song rồi phát response theo sequence bằng một reorder buffer có hạn mức và deadline.

Thiết kế đúng phải kết hợp **sequence, ownership trên EventLoop, kết quả lỗi/timeout, backpressure, quota bộ nhớ, cleanup ByteBuf và kiểm thử thứ tự hoàn tất đảo ngược**. Khi phạm vi thứ tự vượt ra ngoài một Channel (nhiều client, reconnect, nhiều node), hãy đưa sequence và idempotency vào giao thức hoặc nơi commit có thẩm quyền, thay vì kỳ vọng một thread pool hay TCP tự cung cấp thứ tự nghiệp vụ.

### Tài liệu tham khảo

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
- [Java SE — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html).
- [Java SE — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
