# Chuyển tác vụ chặn khỏi EventLoop và giữ thứ tự kết quả

## Mục tiêu

Trong một ứng dụng Netty, mỗi `Channel` được phục vụ bởi một `EventLoop`. EventLoop xử lý các sự kiện I/O và các callback của pipeline theo thứ tự trên một luồng. Thiết kế này giúp Netty phục vụ nhiều kết nối mà không cần một luồng riêng cho từng kết nối, nhưng cũng tạo ra một quy tắc quan trọng: **không để công việc chậm hoặc chặn chạy trên EventLoop**.

Sau bài này, bạn có thể:

- Nhận biết những lời gọi có thể chặn EventLoop và giải thích hậu quả của chúng.
- Chuyển công việc chặn sang một executor có số luồng và hàng đợi giới hạn.
- Trả kết quả về đúng EventLoop để cập nhật trạng thái và ghi dữ liệu an toàn.
- Giữ thứ tự phản hồi theo thứ tự yêu cầu dù các tác vụ hoàn thành không theo thứ tự.
- Áp dụng backpressure khi số tác vụ đang xử lý tăng cao.
- Xử lý tình huống executor từ chối tác vụ, client ngắt kết nối và dữ liệu có reference counting.

Ví dụ dùng các kiểu `Request`, `Response` bất biến và `BlockingService` của tầng ứng dụng. Các kiểu này đại diện cho DTO đã được giải mã, không phải `ByteBuf`.

## 1. Vì sao không được chặn EventLoop?

Một EventLoop thường quản lý nhiều Channel. Trong một chu kỳ, nó có thể nhận dữ liệu từ socket, chạy decoder, gọi inbound handler, xử lý tác vụ đã được xếp lịch và ghi dữ liệu ra socket. Nếu một handler thực hiện thao tác chặn, EventLoop không thể tiếp tục phục vụ các Channel khác được giao cho nó trong khoảng thời gian đó.

Những thao tác dễ gây chặn gồm:

- Truy vấn JDBC hoặc chờ lấy connection từ connection pool.
- Đọc/ghi file đồng bộ.
- Gọi HTTP hoặc RPC bằng client đồng bộ.
- Chờ `Future.get()`, `CompletableFuture.join()`, `CountDownLatch.await()` hoặc `Thread.sleep()`.
- Gọi thư viện cũ có thời gian xử lý không dự đoán được.
- Thực hiện phép tính CPU nặng trong một callback I/O.

Giả sử một EventLoop đang phục vụ 80 kết nối. Một handler gọi dịch vụ lưu trữ đồng bộ và mất 300 ms. Trong 300 ms đó, EventLoop không thể xử lý kịp các sự kiện I/O khác thuộc các Channel của nó. Hàng đợi tác vụ tăng lên, độ trễ của các kết nối không liên quan cũng tăng, và một vài client có thể timeout dù bản thân request của chúng rất nhẹ.

Tăng số EventLoop không sửa được nguyên nhân. Nếu mỗi EventLoop đều có thể bị giữ lại bởi các lời gọi chặn, hệ thống chỉ chuyển vấn đề sang nhiều luồng hơn, tăng chuyển ngữ cảnh và áp lực lên database hoặc dịch vụ phụ thuộc.

CPU-bound và blocking I/O cũng cần được phân biệt. Tác vụ CPU nặng không nhất thiết chờ I/O, nhưng nếu chạy lâu trên EventLoop thì vẫn chiếm luồng xử lý sự kiện. Có thể đưa cả hai loại công việc ra khỏi EventLoop, song nên dùng pool và giới hạn tài nguyên phù hợp với từng loại.

## 2. Luồng xử lý sau khi offload

Handler trên EventLoop nên làm những việc ngắn và có thời gian dự đoán được: kiểm tra trạng thái, lấy dữ liệu cần thiết, cấp số thứ tự, gửi tác vụ đi và tiếp nhận kết quả. Worker thực hiện phần chặn. Khi có kết quả, worker lên lịch một callback trên EventLoop của Channel để cập nhật trạng thái và ghi phản hồi.

```mermaid
flowchart TD
    A["Channel nhận Request"] --> B["EventLoop: giải mã, cấp sequence"]
    B --> C["Đưa tác vụ vào worker pool có giới hạn"]
    C --> D["Worker: gọi dịch vụ chặn"]
    D --> E["Đưa Completion về Channel EventLoop"]
    E --> F["Lưu Completion theo sequence"]
    F --> G{"Có sequence kế tiếp?"}
    G -- "Có" --> H["Ghi Response theo thứ tự"]
    H --> G
    G -- "Chưa có" --> I["Chờ Completion còn thiếu"]
```

Giả sử ba request có số thứ tự `0`, `1`, `2`. Worker xử lý song song và hoàn thành theo thứ tự `1`, `2`, `0`. Nếu ghi ngay khi worker xong, client nhận phản hồi theo thứ tự `1`, `2`, `0`. Nếu giao thức yêu cầu phản hồi FIFO, EventLoop phải giữ kết quả `1` và `2` trong bộ đệm, chờ kết quả `0`, sau đó ghi lần lượt `0`, `1`, `2`.

TCP bảo toàn thứ tự byte trên một kết nối. Tuy nhiên, TCP không tự bảo đảm thứ tự hoàn thành của các tác vụ ứng dụng. Khi ứng dụng chạy nhiều tác vụ đồng thời, chính tầng ứng dụng phải quyết định thứ tự phản hồi.

## 3. Chọn cách offload phù hợp

### 3.1. Dùng DefaultEventExecutorGroup cho handler đồng bộ

Nếu toàn bộ callback của một handler có thể chạy tuần tự và mỗi callback chỉ thực hiện một thao tác chặn rồi trả về, có thể gắn handler vào `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup blockingGroup =
        new DefaultEventExecutorGroup(8);

pipeline.addLast(blockingGroup, "legacyHandler",
        new LegacyBlockingHandler());
```

Netty chạy handler đó trên một `EventExecutor` thuộc group thay vì Channel EventLoop. Với cùng một handler context của một Channel, các sự kiện được xử lý tuần tự trên executor đã gắn với context đó. Cách này đơn giản và có thể giữ thứ tự gọi handler.

Đổi lại, một callback chặn vẫn chiếm worker thread trong suốt thời gian chờ. Những Channel được phân công cho cùng worker có thể phải chờ nhau. Cách này không tự giải quyết thứ tự hoàn thành nếu handler nhanh chóng gửi nhiều tác vụ bất đồng bộ sang một pool khác rồi nhận callback theo thứ tự ngẫu nhiên.

### 3.2. Dùng worker pool riêng khi cần xử lý song song

Khi muốn nhiều request của cùng một Channel được xử lý đồng thời, hãy giữ handler điều phối trên Channel EventLoop và gửi phần công việc chặn sang một executor riêng. Khi worker hoàn thành, đưa kết quả về EventLoop bằng `channel.eventLoop().execute(...)`.

Executor dùng chung cho các Channel, có số worker cố định hoặc giới hạn rõ ràng và hàng đợi hữu hạn. Không tạo một pool riêng cho từng Channel: số luồng sẽ tăng theo số kết nối và khó kiểm soát.

Ví dụ tạo pool:

```java
int workerCount = 8;
int queueCapacity = 256;

ThreadPoolExecutor blockingWorkers = new ThreadPoolExecutor(
        workerCount,
        workerCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new DefaultThreadFactory("netty-blocking"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Trong `ChannelInitializer`, đặt handler sau decoder và encoder:

```java
pipeline.addLast("frameDecoder", decoder);
pipeline.addLast("responseEncoder", encoder);
pipeline.addLast("orderedOffload",
        new OrderedOffloadHandler(blockingWorkers, service, 32));
```

Tạo một `OrderedOffloadHandler` cho mỗi Channel. Các trường sequence và reorder buffer thuộc về một kết nối, vì vậy handler này không được đánh dấu `@Sharable` hoặc dùng chung một instance cho nhiều pipeline. Executor `blockingWorkers` thì được chia sẻ ở cấp server.

`ArrayBlockingQueue` giới hạn số tác vụ đang chờ. Khi cả worker lẫn hàng đợi đều đầy, `AbortPolicy` ném `RejectedExecutionException` để ứng dụng xử lý tình trạng quá tải. Tránh `CallerRunsPolicy` cho pool này: khi pool đầy, policy đó có thể chạy tác vụ chặn ngay trên luồng gọi `execute()`, tức là EventLoop đang gửi request.

Kích thước pool cần dựa trên thời gian chờ, thông lượng, giới hạn connection pool và năng lực của dịch vụ phụ thuộc. Tăng worker không làm database xử lý nhanh hơn nếu database chỉ cho phép một số lượng connection nhỏ.

## 4. Giữ thứ tự phản hồi bằng sequence và reorder buffer

Ta cần ba thành phần cho mỗi Channel:

1. `nextSubmitted`: sequence tiếp theo sẽ cấp cho request mới.
2. `nextToWrite`: sequence tiếp theo được phép ghi ra Channel.
3. `ready`: map chứa các kết quả đã hoàn thành nhưng có thể đang phải chờ kết quả trước đó.

Các biến này chỉ được truy cập trên Channel EventLoop. EventLoop cấp sequence khi nhận request; worker không tự cấp số. Khi worker xong, nó gửi `Completion` về EventLoop. EventLoop đưa kết quả vào `ready`, sau đó lấy liên tiếp từ `nextToWrite` trở đi cho đến khi gặp một sequence chưa có kết quả.

### 4.1. Handler minh họa

Đoạn mã sau minh họa phần điều phối. `Request` phải là DTO bất biến, `Response` là kiểu phản hồi của ứng dụng và `BlockingService.process()` thực hiện thao tác có thể chặn. Handler được thêm vào pipeline theo cách thông thường, không gắn nó vào `DefaultEventExecutorGroup`, để phần trạng thái và callback của handler luôn chạy trên Channel EventLoop.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.DefaultThreadFactory;

import java.util.NavigableMap;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderedOffloadHandler
        extends SimpleChannelInboundHandler<Request> {

    private final Executor workers;
    private final BlockingService service;
    private final int maxInFlight;

    // Chỉ đọc/ghi các trường dưới đây trên Channel EventLoop.
    private final NavigableMap<Long, Completion> ready = new TreeMap<>();
    private long nextSubmitted;
    private long nextToWrite;
    private int inFlight;
    private boolean pausedByThisHandler;

    public OrderedOffloadHandler(
            Executor workers,
            BlockingService service,
            int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.workers = workers;
        this.service = service;
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Request request) {

        // Bảo vệ giới hạn cứng nếu một frame đã được đọc trong cùng
        // chu kỳ trước khi autoRead=false có hiệu lực.
        if (inFlight >= maxInFlight) {
            ctx.close();
            return;
        }

        final long sequence = nextSubmitted++;
        final String requestId = request.getId();
        inFlight++;

        if (inFlight == maxInFlight
                && ctx.channel().config().isAutoRead()) {
            pausedByThisHandler = true;
            ctx.channel().config().setAutoRead(false);
        }

        try {
            workers.execute(() -> {
                final Completion result;
                try {
                    result = Completion.success(service.process(request));
                } catch (Exception cause) {
                    result = Completion.failure(requestId, cause);
                }

                // Worker không ghi Channel trực tiếp và không sửa ready.
                try {
                    ctx.channel().eventLoop().execute(
                            () -> writeCompletedInOrder(ctx, sequence, result));
                } catch (RejectedExecutionException shuttingDown) {
                    // EventLoop đã dừng; không còn nơi an toàn để ghi kết quả.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // execute() bị từ chối trên EventLoop: vẫn hoàn tất sequence này
            // để không tạo khoảng trống làm kẹt các response phía sau.
            writeCompletedInOrder(
                    ctx, sequence, Completion.failure(requestId, overloaded));
        }
    }

    private void writeCompletedInOrder(
            ChannelHandlerContext ctx,
            long sequence,
            Completion completion) {

        // Phương thức này chỉ được gọi trên Channel EventLoop.
        if (!ctx.channel().isActive()) {
            return;
        }

        ready.put(sequence, completion);
        boolean wroteAny = false;

        for (;;) {
            Completion next = ready.remove(nextToWrite);
            if (next == null) {
                break;
            }

            Response response = next.failure == null
                    ? next.response
                    : Response.error(next.requestId, "INTERNAL_ERROR");

            ctx.write(response).addListener(writeFuture -> {
                if (!writeFuture.isSuccess()) {
                    ctx.close();
                }
            });

            nextToWrite++;
            inFlight--;
            wroteAny = true;
        }

        if (wroteAny) {
            ctx.flush();
        }

        if (pausedByThisHandler
                && inFlight < maxInFlight
                && ctx.channel().isActive()) {
            pausedByThisHandler = false;
            ctx.channel().config().setAutoRead(true);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        ready.clear();
        inFlight = 0;
        super.channelInactive(ctx);
    }

    private static final class Completion {
        final String requestId;
        final Response response;
        final Throwable failure;

        private Completion(
                String requestId,
                Response response,
                Throwable failure) {
            this.requestId = requestId;
            this.response = response;
            this.failure = failure;
        }

        static Completion success(Response response) {
            return new Completion(response.getRequestId(), response, null);
        }

        static Completion failure(String requestId, Throwable cause) {
            return new Completion(requestId, null, cause);
        }
    }
}
```

`Response.error(...)` là factory của tầng ứng dụng để tạo phản hồi lỗi an toàn. Hãy ghi log `Completion.failure` ở phía server với request ID và thông tin chẩn đoán phù hợp; không gửi thông tin exception, câu SQL hoặc chi tiết nội bộ cho client.

### 4.2. Vì sao đoạn mã giữ được thứ tự?

Giả sử EventLoop cấp `0`, `1`, `2`. Worker hoàn thành `1` trước, nên map có `{1}`. `nextToWrite` vẫn bằng `0`, do đó chưa ghi gì. Khi `2` hoàn thành, map có `{1, 2}` và vẫn chưa ghi gì. Khi `0` hoàn thành, EventLoop lấy được `0`, sau đó tiếp tục lấy `1` và `2` trong cùng vòng lặp. Các lệnh `ctx.write()` đều được gọi trên EventLoop theo thứ tự đó.

Điểm quan trọng là **thứ tự được khôi phục tại nơi ghi**, không phải bằng cách ép worker hoàn thành tuần tự. Worker vẫn có thể xử lý song song.

`inFlight` giảm khi một response được lấy ra theo thứ tự để ghi, không giảm ngay khi worker hoàn thành. Nhờ vậy, các kết quả đã xong nhưng đang chờ sequence trước vẫn chiếm hạn mức. Nếu giảm bộ đếm ngay khi worker xong, một request chậm ở đầu hàng có thể khiến map `ready` tích lũy rất nhiều kết quả phía sau.

### 4.3. Phạm vi bảo đảm thứ tự

Sequence trong ví dụ thuộc về một Channel, vì thứ tự request được xác định theo luồng request của kết nối đó. Không dùng một bộ đếm toàn cục để buộc các Channel độc lập chờ nhau.

Chỉ cần reorder response khi giao thức yêu cầu phản hồi FIFO. Nếu giao thức có request ID và cho phép phản hồi out-of-order, server có thể ghi response ngay khi sẵn sàng; client dùng request ID để ghép response với request tương ứng. Khi đó không cần giữ các response phía sau chỉ vì một request trước đó chậm.

Reorder buffer tạo ra head-of-line blocking ở tầng ứng dụng: một request chậm có thể giữ lại các response đã hoàn thành phía sau nó. Đây là chi phí cần chấp nhận khi giao thức yêu cầu FIFO. Hạn mức in-flight, timeout và giới hạn thời gian xử lý giúp kiểm soát chi phí này.

## 5. Backpressure và giới hạn tài nguyên

Offload không giới hạn số tác vụ chỉ chuyển điểm nghẽn từ EventLoop sang worker pool. Nếu request đến nhanh hơn tốc độ xử lý, hàng đợi sẽ tăng, bộ nhớ bị chiếm dụng và độ trễ tăng theo.

Trong ví dụ, `maxInFlight` giới hạn số request của một Channel đang chờ được ghi theo thứ tự. Khi đạt ngưỡng, handler tắt `autoRead`; khi số lượng giảm xuống dưới ngưỡng, handler bật lại. Việc tắt đọc giúp giảm tốc độ nhận dữ liệu từ socket và để TCP receive window tham gia điều tiết luồng.

Có ba lớp giới hạn nên được xem xét cùng nhau:

| Lớp | Giới hạn | Mục đích |
|---|---|---|
| Mỗi Channel | `maxInFlight` | Không để một client chiếm quá nhiều tác vụ hoặc kết quả đang chờ |
| Toàn server | Số worker và queue capacity | Giới hạn tổng tài nguyên xử lý và bộ nhớ chờ |
| Dịch vụ phụ thuộc | Connection pool, quota, timeout | Không gửi nhiều công việc hơn năng lực database hoặc dịch vụ bên ngoài |

Một số điểm cần chú ý khi đưa backpressure vào hệ thống thật:

- `autoRead` là cấu hình của Channel. Nếu nhiều handler cùng bật/tắt nó, chúng có thể ghi đè quyết định của nhau. Nên có một nơi sở hữu chính sách đọc hoặc một cơ chế phối hợp chung.
- Trong một chu kỳ đọc, Netty có thể đã giải mã thêm frame trước khi thay đổi `autoRead` ngăn được lần đọc kế tiếp. Ví dụ đóng Channel nếu frame vượt hạn mức cứng. Ứng dụng có thể chọn chính sách khác, nhưng phải giữ giới hạn cho hàng đợi chờ và vẫn bảo toàn sequence.
- Queue của worker phải hữu hạn. Queue vô hạn che giấu tình trạng quá tải và làm độ trễ tăng mà không có điểm dừng rõ ràng.
- Khi executor từ chối tác vụ, phải hoàn tất sequence tương ứng bằng một kết quả lỗi có thể ghi theo đúng thứ tự, hoặc chủ động đóng Channel. Bỏ mất sequence mà không có chính sách thay thế sẽ làm `nextToWrite` chờ mãi.
- Timeout ở tầng ứng dụng nên giới hạn cả thời gian chờ worker lẫn thời gian gọi dịch vụ phụ thuộc. Việc client ngắt kết nối không tự động hủy một lời gọi JDBC hoặc HTTP đang chạy.

Ví dụ trên dùng `AbortPolicy`, nên khi pool đầy, handler tạo completion lỗi cho sequence vừa cấp. Nếu hệ thống cần trả mã lỗi quá tải riêng, hãy ánh xạ `RejectedExecutionException` thành mã như `OVERLOADED` thay vì `INTERNAL_ERROR`.

## 6. Quyền sở hữu ByteBuf khi chuyển sang worker

`SimpleChannelInboundHandler` thường tự giải phóng message có reference counting sau khi `channelRead0()` kết thúc. Vì thế không được giữ một `ByteBuf` hoặc `ByteBufHolder` trong lambda của worker rồi truy cập sau khi handler đã trả về.

Cách an toàn thường là giải mã và sao chép dữ liệu cần thiết thành DTO bất biến trước khi submit:

```java
protected void channelRead0(
        ChannelHandlerContext ctx,
        Request request) {
    // Request là DTO bất biến, không chứa ByteBuf hay buffer có vòng đời
    // phụ thuộc vào inbound message.
    workers.execute(() -> service.process(request));
}
```

Nếu bắt buộc chuyển một buffer sang worker, phải xác định rõ ai giữ quyền sở hữu và ai giải phóng. Ví dụ, `retain()` trước khi rời handler và `release()` trong `finally` của worker:

```java
ByteBuf retained = message.content().retain();
try {
    workers.execute(() -> {
        try {
            processBuffer(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    // Hoàn tất sequence hoặc xử lý quá tải trên EventLoop.
}
```

Đoạn mã này chỉ đúng khi quyền sở hữu được chuyển duy nhất cho worker sau `retain()`. Không giải phóng buffer ở cả handler lẫn worker sau khi đã chuyển quyền, và không truy cập buffer sau lần `release()` cuối cùng. Với dữ liệu nhỏ, DTO bất biến thường đơn giản và dễ kiểm tra hơn.

## 7. Xử lý vòng đời và lỗi

Offload tạo ra khoảng thời gian mà Channel có thể đóng trước khi worker hoàn thành. Callback được gửi về EventLoop cần kiểm tra Channel còn active trước khi ghi. `channelInactive()` xóa reorder buffer để không giữ các response không còn nơi nhận.

Việc đóng Channel không nhất thiết dừng công việc đang chạy. Nếu thao tác phụ thuộc hỗ trợ hủy, có thể lưu `Future` hoặc cancellation token theo request và yêu cầu hủy khi Channel đóng. Với JDBC hoặc HTTP client, cần cấu hình timeout ở chính client hoặc driver; gọi `Future.cancel(true)` không bảo đảm mọi thư viện sẽ dừng ngay.

Khi shutdown server, dừng nhận request mới, đóng hoặc drain các Channel theo chính sách của ứng dụng, rồi shutdown worker pool từ luồng quản lý vòng đời. Không gọi `awaitTermination()` trên EventLoop vì thao tác chờ đó lại chặn EventLoop.

Ví dụ, phần chờ kết thúc pool phải chạy trên luồng quản lý shutdown của ứng dụng:

```java
blockingWorkers.shutdown();
if (!blockingWorkers.awaitTermination(10, TimeUnit.SECONDS)) {
    blockingWorkers.shutdownNow();
}
```

Mỗi đường đi sau khi cấp sequence phải có kết thúc xác định:

- Worker thành công: gửi completion thành công về EventLoop.
- Worker ném exception nghiệp vụ hoặc kỹ thuật: gửi completion lỗi.
- Executor từ chối: tạo completion lỗi ngay trên EventLoop.
- Channel đóng: bỏ kết quả không còn nơi nhận và giải phóng tài nguyên đã giữ.
- EventLoop đã shutdown: không thể ghi completion; ghi nhận tình trạng này trong log/metric nếu cần chẩn đoán.

Không nên chuyển mọi `Throwable` thành response lỗi thông thường. Các lỗi nghiêm trọng của JVM cần được xử lý theo chính sách dừng hoặc phục hồi của tiến trình. Với lỗi ứng dụng thông thường, hãy bảo đảm mỗi sequence đã cấp được hoàn tất hoặc Channel được đóng rõ ràng.

## 8. Kiểm thử với EmbeddedChannel

Mục tiêu quan trọng nhất của bài kiểm thử là chứng minh kết quả được ghi đúng thứ tự khi worker hoàn thành sai thứ tự. Có thể dùng một executor điều khiển thủ công trong test để quyết định thời điểm chạy từng tác vụ:

1. Tạo `EmbeddedChannel` với encoder và `OrderedOffloadHandler`.
2. Gửi ba request có ID lần lượt `A`, `B`, `C`.
3. Xác nhận ba tác vụ được submit và EventLoop không phải chờ worker chạy.
4. Chạy tác vụ `B`, sau đó `C`; kiểm tra outbound chưa có response nếu `A` vẫn chưa hoàn thành.
5. Chạy tác vụ `A`, gọi các tác vụ pending của EmbeddedChannel và kiểm tra outbound lần lượt là `A`, `B`, `C`.
6. Lặp lại với một tác vụ bị lỗi và một lần executor từ chối; xác nhận sequence không bị kẹt.

Các tình huống nên có trong bộ kiểm thử:

| Tình huống | Điều cần xác nhận |
|---|---|
| Worker hoàn thành theo thứ tự ngược | Response vẫn được ghi theo sequence |
| Request đầu tiên xử lý rất lâu | Kết quả sau được giữ trong giới hạn in-flight |
| Worker ném exception | Có response lỗi đúng vị trí trong chuỗi |
| Executor từ chối task | Không tạo khoảng trống sequence |
| Đạt `maxInFlight` | Tạm dừng đọc; tiếp tục đọc khi đã giảm tải |
| Channel đóng trước khi worker xong | Không ghi response vào Channel đã đóng |
| Buffer được chuyển sang worker | Không truy cập sau release và không rò rỉ reference |
| Nhiều Channel cùng hoạt động | Sequence của Channel này không ảnh hưởng Channel khác |

`EmbeddedChannel` phù hợp để kiểm tra logic handler và thứ tự callback. Nó không mô phỏng đầy đủ socket TCP, áp lực mạng hoặc hành vi backpressure ngoài hệ điều hành; các đặc tính đó cần được kiểm tra thêm bằng integration test.

## 9. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi `Future.get()` hoặc `join()` trên EventLoop | Chặn xử lý I/O | Đăng ký callback và đưa kết quả về EventLoop |
| Worker gọi `writeAndFlush()` trực tiếp từ nhiều luồng | Thứ tự ghi phụ thuộc thời điểm các luồng tranh quyền gửi | Đưa completion về EventLoop và ghi tại một điểm điều phối |
| Dùng pool có queue vô hạn | Bộ nhớ và độ trễ tăng khi quá tải | Dùng queue hữu hạn, hạn mức in-flight và chính sách từ chối |
| Dùng `CallerRunsPolicy` cho tác vụ chặn | Tác vụ có thể chạy ngay trên EventLoop | Dùng `AbortPolicy` hoặc chính sách từ chối không chạy trên caller |
| Chỉ sắp xếp response sau khi ghi | Client đã nhận dữ liệu sai thứ tự | Sắp xếp completion trước khi gọi `write()` |
| Giảm `inFlight` ngay khi worker xong | Kết quả chờ sequence trước không được tính vào hạn mức | Giảm khi lấy kết quả theo thứ tự để ghi |
| Giữ `ByteBuf` sau khi inbound handler trả về | Có thể gặp `IllegalReferenceCountException` hoặc đọc dữ liệu không hợp lệ | Sao chép sang DTO hoặc retain/release đúng vòng đời |
| Bật `autoRead` từ nhiều handler độc lập | Một handler có thể phá trạng thái backpressure của handler khác | Tập trung quyền điều khiển đọc tại một nơi |

## 10. Checklist áp dụng

Trước khi đưa handler offload vào production, hãy kiểm tra:

- Handler điều phối và mọi thao tác với trạng thái sequence đều chạy trên Channel EventLoop.
- Worker pool có giới hạn số luồng, hàng đợi và chính sách từ chối rõ ràng.
- Không dùng `CallerRunsPolicy` cho tác vụ có thể chặn.
- Request gửi sang worker là DTO bất biến hoặc có quy tắc retain/release cụ thể.
- Mọi sequence đều có completion thành công, completion lỗi hoặc kết thúc bằng việc đóng Channel.
- Reorder buffer và số request in-flight có giới hạn.
- Chính sách FIFO phù hợp với giao thức; nếu dùng request ID và cho phép out-of-order thì không cần reorder không cần thiết.
- Có timeout cho thao tác phụ thuộc và có chính sách khi client ngắt kết nối.
- Có metric cho số tác vụ đang chạy, độ sâu queue, số lần bị từ chối, thời gian xử lý và thời gian chờ trong reorder buffer.
- Có kiểm thử hoàn thành sai thứ tự, lỗi, quá tải, đóng Channel và nhiều Channel đồng thời.

Khi các điều kiện này được đáp ứng, EventLoop chỉ làm công việc điều phối ngắn, worker đảm nhận phần chặn, và tầng ghi phản hồi vẫn giữ đúng quy tắc thứ tự mà giao thức yêu cầu.
