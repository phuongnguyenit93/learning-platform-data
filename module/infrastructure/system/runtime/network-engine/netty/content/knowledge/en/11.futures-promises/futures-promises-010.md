# Phân biệt timeout chờ kết quả với hủy tác vụ thực tế

> **Chương:** Future và Promise  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ với Netty, sử dụng EventLoop, Channel, pipeline handler, codec, TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, **hết thời gian chờ Future không đồng nghĩa tác vụ đã bị hủy**. Khi `future.await(100, TimeUnit.MILLISECONDS)` trả `false`, điều duy nhất được xác nhận là người gọi đã chờ tối đa 100 ms nhưng Future chưa hoàn tất trong thời gian đó. Socket vẫn có thể tiếp tục kết nối, worker vẫn có thể tính toán, backend vẫn có thể commit giao dịch và ByteBuf vẫn có thể đang nằm trong outbound pipeline.

Ngay cả `future.cancel(true)` cũng **không phải lệnh cưỡng chế dừng**: có Future không cho phép cancel, có tác vụ đã chạy và có những tác dụng phụ không thể đảo ngược. Cần phân biệt **timeout của người đợi**, **kết quả Future/Promise**, **yêu cầu hủy**, **tài nguyên thực sự đã dừng** và **phản hồi nghiệp vụ từ peer**.

Ví dụ: API gateway đợi backend tối đa 200 ms, sau đó trả timeout cho client. Backend xử lý đến 800 ms mới hoàn tất và ghi database. Nếu gateway tự retry mà không có idempotency key, cùng một thao tác có thể được thực hiện hai lần. Việc chờ hết hạn không hề chứng minh backend đã dừng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Future<V>`, `Promise<V>`, `ChannelFuture` và `ChannelPromise` của Netty.
2. Hiểu chính xác `await(timeout)`, `get(timeout)`, `sync()`, listener và các trạng thái terminal.
3. Giải thích giới hạn của `cancel(boolean)` và `setUncancellable()` đối với task, socket và side effect.
4. Thiết kế timeout riêng cho connect, write, read, TLS handshake và kết quả nghiệp vụ.
5. Phân biệt hủy timer, hủy worker hợp tác, abort một Channel và ngừng chờ một request.
6. Bảo đảm chỉ một kết quả cuối khi timeout và completion xảy ra đồng thời.
7. Quản lý ByteBuf/reference counting, late response, retry, backpressure và không chặn EventLoop.
8. Thử các trường hợp timeout/cancel qua Java và `EmbeddedChannel`.

## 2. Năm lớp trạng thái không được đánh đồng

| Lớp | Điều được xác nhận | Điều **không** được xác nhận |
| --- | --- | --- |
| **Hết thời gian chờ** | Caller đã dừng chờ sau deadline. | Task hoặc I/O đã ngừng. |
| **Future đã complete** | Future ở success, failure hoặc cancelled. | Peer đã nhận và xử lý yêu cầu. |
| **Cancellation được chấp nhận** | Future có thể chuyển trạng thái cancelled hoặc request hủy đã được ghi nhận. | Worker đã dừng mọi bước, byte chưa ra mạng. |
| **Tài nguyên đã dừng** | Worker thoát; timer không còn chạy; Channel đóng hoặc stream reset. | Các side effect đã được rollback. |
| **Kết quả nghiệp vụ đã được xác nhận** | Protocol/application ACK hoặc giao dịch có trạng thái cuối rõ ràng. | Mọi hệ thống downstream đã đồng bộ ngay lập tức nếu protocol không bảo đảm điều đó. |

~~~mermaid
sequenceDiagram
    participant Caller
    participant Future
    participant Task
    participant Backend
    Caller->>Task: Start request
    Caller->>Future: await(100 ms)
    Note over Caller,Future: Hết 100 ms, Future còn pending
    Future-->>Caller: false
    Note over Task,Backend: Không có lệnh hủy tự động
    Task->>Backend: Tiếp tục xử lý
    Backend-->>Task: Hoàn thành
    Task->>Future: Complete success (nếu còn pending)
~~~

**Nguyên tắc:** **Một thread không còn đợi** khác với **một task ngừng chạy**; một Future đã failed khác với **một kết nối bị đóng**.

## 3. Future và Promise trong Netty

| API | Ai sử dụng? | Các phương thức chính |
| --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Consumer theo dõi kết quả bất đồng bộ. | `isDone()`, `isSuccess()`, `isCancelled()`, `cause()`, `getNow()`, `await(...)`, `sync()`, `addListener(...)`, `cancel(...)`. |
| `Promise<V>` | Producer hoàn tất Future. | `setSuccess`, `trySuccess`, `setFailure`, `tryFailure`, `setUncancellable`. |
| `ChannelFuture` | Theo dõi kết quả một thao tác Channel. | Kết quả bind/connect/write/close, `channel()`, listener. |
| `ChannelPromise` | Promise gắn với Channel, thường được outbound handler chuyển tiếp. | `trySuccess()`, `tryFailure(cause)`, `setUncancellable()`. |
| `io.netty.util.concurrent.ScheduledFuture<V>` | Theo dõi một tác vụ có lịch trên EventExecutor. | `cancel`, `isCancelled`, future completion. |

`Promise` đồng thời là `Future`: phía tạo kết quả có thêm quyền hoàn tất, phía tiêu thụ thường chỉ cần tham chiếu Future. Một `ChannelFuture` từ `ctx.writeAndFlush(msg)` phản ánh việc ghi mà **Netty quản lý**, không có nghĩa remote peer đã đọc, xác thực hoặc commit `msg`.

### Các trạng thái cuối của Future

~~~text
                      PENDING
                    /    |    \
                   v     v     v
               SUCCESS FAILURE CANCELLED
                      (terminal)
~~~

Sau khi Future terminal, không thể chuyển sang kết quả khác. Trong cuộc đua giữa timeout và completion, `trySuccess(...)` và `tryFailure(...)` trả boolean cho biết nhánh nào thắng. Ngược lại, `setSuccess(...)` hay `setFailure(...)` có thể ném lỗi nếu Promise đã complete. Không viết logic "nếu `!isDone()` thì `setSuccess()`" mà không kiểm soát race giữa hai hành động.

**Đặc biệt:** Future bị đánh dấu cancelled là **trạng thái của đối tượng Future**. Nó không chứng minh side effect đã được hủy ở kernel, worker, database hay một peer từ xa.

## 4. await(timeout), get(timeout), sync và listener

| API | Cách hoạt động | Khi hết hạn | Có hủy task không? |
| --- | --- | --- | --- |
| `future.await(timeout, unit)` | Chờ Future done tối đa một khoảng thời gian, có thể bị interrupt. | Trả `false` khi chưa done. | **Không**. |
| `future.awaitUninterruptibly(timeout, unit)` | Chờ có hạn mà không thoát vì interrupt. | Trả `false` khi chưa done. | **Không**. |
| `future.get(timeout, unit)` | Chờ nhận kết quả theo Java Future. | Ném `TimeoutException`; khi done có thể ném `ExecutionException`/`CancellationException`. | **Không**. |
| `future.await()` | Chờ cho đến khi done, không tự ném lại nguyên nhân fail. | Không có timeout. | **Không**. |
| `future.sync()` | Chờ done và ném lại lỗi nếu thất bại. | Không có timeout. | **Không**. |
| `future.addListener(...)` | Đăng ký callback khi done. | Không block người đăng ký. | **Không**, trừ khi listener chủ động yêu cầu hủy. |
| `future.isDone()` / `getNow()` | Kiểm tra không chờ. | Không áp dụng. | **Không**. |

Nếu `await(...)` trả `true`, Future chỉ được xác nhận **đã hoàn tất**, không nhất thiết thành công; kiểm tra `isSuccess()`, `isCancelled()` hoặc `cause()`. Nếu `await(...)` trả `false`, Future có thể hoàn tất ngay sau đó, vì việc chờ và việc thực thi ở hai luồng khác nhau.

### Ví dụ chạy độc lập: hết thời gian chờ, task vẫn tiếp tục

Ví dụ dùng Netty `DefaultEventExecutor`. Tất cả các lệnh chờ đều chạy trên **main thread**; không chờ bên trong EventLoop:

~~~java
import io.netty.util.concurrent.DefaultEventExecutor;
import io.netty.util.concurrent.Promise;
import java.util.concurrent.TimeUnit;

public final class WaitTimeoutIsNotCancel {
    public static void main(String[] args) throws InterruptedException {
        DefaultEventExecutor executor = new DefaultEventExecutor();
        try {
            Promise<String> result = executor.newPromise();
            executor.schedule(
                () -> result.trySuccess("Kết quả đến muộn"),
                250, TimeUnit.MILLISECONDS
            );

            boolean doneWithin30Ms = result.await(30, TimeUnit.MILLISECONDS);
            System.out.println("Done trong 30 ms? " + doneWithin30Ms);
            System.out.println("Future pending? " + !result.isDone());

            // Chờ lại chỉ ở main thread để minh họa kết quả muộn.
            result.sync();
            System.out.println("Kết quả cuối: " + result.getNow());
        } finally {
            executor.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Lần `await(30 ms)` thường trả `false` trong khi completion được lên lịch sau 250 ms. Sau đó Future vẫn có thể thành công. Đây là **timeout chờ**, không có `cancel()` nào được gọi. Độ chính xác của scheduler phụ thuộc tải máy; đây là ví dụ về **ngữ nghĩa**, không phải benchmark mili-giây.

## 5. cancel(boolean): yêu cầu hủy, không phải lệnh kill

Phương thức `cancel(boolean mayInterruptIfRunning)` trả kết quả theo hợp đồng cancellation của Future. Nó có thể chuyển Future sang cancelled nếu còn cho phép, nhưng **không đảm bảo** ngắt worker hoặc rollback thao tác I/O.

| Tình huống | Khả năng xảy ra |
| --- | --- |
| Future còn pending và có thể cancel | `cancel(...)` có thể trả `true`; listener được thông báo trạng thái cancelled. |
| Future đã success/failure/cancelled | Cancel thường không thay đổi trạng thái terminal; trả `false`. |
| Producer đã gọi `setUncancellable()` | Cancel bị từ chối. |
| Scheduled task chưa chạy | Hủy được có thể ngăn callback timer chạy. |
| Worker đã chạy | Cần worker hợp tác để dừng; một số side effect có thể đã diễn ra. |
| Connect/write đã vào transport | Cancel Future không bảo đảm thu hồi byte hoặc socket operation. |

`mayInterruptIfRunning=true` không có nghĩa “kill thread”. Với `java.util.concurrent.FutureTask`, nó có thể yêu cầu interrupt; code ứng dụng phải kiểm tra interruption hoặc cancellation token để thoát đúng. Với các Future/Promise của Netty, hành vi còn phụ thuộc executor và giai đoạn I/O; **không giả định event loop handler bị ngắt cưỡng bức**.

### Promise.setUncancellable

~~~java
// Minh họa trong lớp có EventExecutor executor:
Promise<String> p = executor.newPromise();
boolean accepted = p.setUncancellable();
if (accepted) {
    p.trySuccess("OK");
}
~~~

`setUncancellable()` bảo vệ **trạng thái kết quả** khỏi cancel, không bảo đảm worker chạy mãi hoặc tự tạo deadline. Một số ChannelPromise I/O trở nên uncancellable khi đã qua giai đoạn có thể hủy; do đó không viết code giả định `ChannelFuture.cancel(false)` lúc nào cũng trả `true`.

## 6. Đánh dấu Promise thất bại không hủy công việc gốc

~~~java
// Trong lớp điều phối bất đồng bộ:
boolean won = responsePromise.tryFailure(
    new java.util.concurrent.TimeoutException("Deadline expired")
);
if (won) {
    System.out.println("Đã công bố kết quả TIMEOUT");
}
~~~

Việc `won==true` chỉ chứng minh timeout thắng quyền hoàn tất **responsePromise**. Nếu worker vẫn đang tính toán hoặc backend vẫn đang commit, chúng có thể tiếp tục. Tùy ứng dụng, cần phát **cancellation signal riêng**, hủy scheduled task, hủy Future worker hoặc đóng Channel.

**Không tự ý fail `ChannelPromise` của thao tác ghi thật chỉ để biểu diễn timeout nghiệp vụ.** ChannelPromise được transport và outbound handler dùng để phối hợp ownership/message completion. Nếu deadline là của một HTTP/TCP request, hãy dùng **Promise hoặc state riêng cho request**, không tùy tiện đổi trạng thái Promise do I/O pipeline đang điều phối.

### Timeout và success chạy đua

~~~text
worker xong --------------+
                         +--> trySuccess(result) / tryFailure(timeout)
deadline đến ------------+    chỉ MỘT nhánh được quyền hoàn tất
~~~

Nếu worker thắng, timer phải được hủy và nhánh timeout không gửi thêm response. Nếu timer thắng, completion đến muộn phải bị bỏ qua và các tài nguyên liên quan phải được cleanup. `isDone()` + `setSuccess()` không thay thế phép cập nhật nguyên tử khi hai callback ở hai thread.

## 7. ScheduledFuture: hủy timer khác với hủy worker

Netty cho phép lên lịch tác vụ bằng `ctx.executor().schedule(...)`:

~~~java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Trong một callback có ChannelHandlerContext ctx:
ScheduledFuture<?> timeoutTask = ctx.executor().schedule(() -> {
    System.err.println("Đã tới deadline");
}, 500, TimeUnit.MILLISECONDS);

// Nếu request hoàn tất trước deadline:
timeoutTask.cancel(false);
~~~

Nếu cancel thành công **trước khi task bắt đầu**, timeout callback không còn được chạy. Nếu callback đã bắt đầu, cancel có thể đến quá muộn; không giả định `cancel(true)` có thể ngắt một handler đang chiếm EventLoop mà không có tác dụng phụ.

~~~text
timeoutTask.cancel(false)     -> Yêu cầu hủy TIMER
workerFuture.cancel(true)     -> Yêu cầu hủy WORKER (best effort)
channel.close()               -> Yêu cầu đóng SOCKET / CHANNEL
future.await(100 ms)          -> Chỉ chờ có hạn ở CALLER
~~~

Timer và worker là **hai tài nguyên độc lập**. Hủy timer sau khi worker hoàn tất không có nghĩa đã hủy worker; hủy worker khi timeout xảy ra không tự hủy timer nếu chưa tự làm việc đó.

## 8. Hủy worker thật phải có cơ chế hợp tác

Khi dùng một `ExecutorService` ngoài Netty, `Future.cancel(true)` có thể yêu cầu ngắt thread, nhưng worker cần hợp tác và phải dọn tài nguyên trong mọi nhánh.

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

// Minh họa trong lớp điều phối có ExecutorService workerPool và ctx:
AtomicBoolean stopRequested = new AtomicBoolean(false);

Future<?> work = workerPool.submit(() -> {
    for (int part = 0; part < 1000; part++) {
        if (stopRequested.get() || Thread.currentThread().isInterrupted()) {
            return; // Hợp tác dừng tại điểm kiểm tra.
        }
        processSmallPart(part); // Logic ứng dụng, không được block vô hạn.
    }
});

ctx.executor().schedule(() -> {
    stopRequested.set(true);
    boolean accepted = work.cancel(true);
    System.out.println("Future chấp nhận cancel? " + accepted);
}, 500, TimeUnit.MILLISECONDS);
~~~

`workerPool` và `processSmallPart(...)` là thành phần ứng dụng tự cung cấp. Đoạn mã minh họa cách phát tín hiệu hủy, **không phải** một class Java độc lập. Tác vụ phải kiểm tra token/interruption đủ thường xuyên; khi dùng thư viện blocking bên ngoài, còn phải hiểu API timeout và cancel **riêng của thư viện**.

Việc worker dừng sau khi database đã commit không undo bản ghi đó. Nếu có giao dịch, cần idempotency key, transaction boundary hoặc compensation phù hợp. **Không** gọi `workerPool.shutdownNow()` hoặc `EventLoopGroup.shutdownGracefully()` để hủy chỉ một request vì chúng có thể đang phục vụ nhiều Channel khác.

## 9. TCP connect: chờ có hạn khác với timeout connect của Netty

~~~java
Bootstrap client = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ClientInitializer());

ChannelFuture connectFuture = client.connect(remoteAddress);
connectFuture.addListener((ChannelFutureListener) f -> {
    if (f.isSuccess()) {
        System.out.println("TCP connected");
    } else {
        System.err.println("Connect failed/cancelled: " + f.cause());
        f.channel().close();
    }
});
~~~

Đây là **đoạn cấu hình**: `group`, `ClientInitializer` và `remoteAddress` cần được ứng dụng cung cấp. Phải phân biệt:

- `CONNECT_TIMEOUT_MILLIS` là **timeout thao tác connect** mà Netty quản lý, không phải timeout chờ của một thread gọi `await(...)`.
- Nếu caller chờ `connectFuture.await(100, MILLISECONDS)` rồi hết hạn, connect **có thể vẫn tiếp tục** và thành công sau đó.
- `connectFuture.cancel(false)` chỉ được chấp nhận nếu trạng thái I/O và Future còn cho phép. Không suy rằng trả `true` là mọi side effect đã biến mất.
- Nếu Channel chỉ phục vụ lần connect đó và muốn thực sự chấm dứt, **đóng Channel** theo chính sách và theo dõi close future. Việc đóng là bất đồng bộ, không rollback những dữ liệu đã đi trước.
- TCP connect thành công **không** chứng minh TLS handshake thành công. Dùng `SslHandler.handshakeFuture()`/timeout handshake riêng trước khi gửi dữ liệu yêu cầu TLS.

Không gọi `connectFuture.sync()/await()/get()` trong callback của EventLoop. Dùng listener và deadline task. Chờ có hạn ở thread main/lifecycle **có thể** hợp lệ nhưng không phải mô hình bất đồng bộ ưu tiên.

## 10. Ghi dữ liệu: Future timeout không thu hồi byte trên wire

~~~java
// Trong handler:
ChannelFuture writeFuture = ctx.writeAndFlush(payload);
writeFuture.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("Write error: " + f.cause());
    }
});
~~~

Sau `writeAndFlush`, dữ liệu có thể đã được chuyển cho outbound handler, kernel hoặc peer. Nếu người gọi hết hạn chờ:

1. `writeFuture.await(50 ms)` trả `false` không làm message biến mất.
2. `writeFuture.cancel(false)` không bảo đảm thu hồi byte đã gửi hoặc hủy được một phần I/O.
3. `ctx.close()` yêu cầu đóng Channel nhưng peer **vẫn có thể đã nhận** một phần/toàn bộ message.
4. `writeFuture.isSuccess()` không chứng minh peer đã decode, xác thực hay commit request.

**ByteBuf ownership:** sau khi chuyển một reference-counted `payload` cho `ctx.writeAndFlush(...)`, caller **không được tự ý `release()` lại chính reference đó** chỉ vì timeout. Ownership đã chuyển cho outbound pipeline. Nếu ứng dụng cần giữ dữ liệu riêng, copy hoặc `retain()` **trước khi giao**, rồi release reference riêng đúng quy tắc.

`WriteTimeoutHandler` của Netty có thể theo dõi write quá lâu và theo chính sách triển khai báo `WriteTimeoutException`, đóng Channel. Đây là **hành vi handler**, không phải semantics của `await(timeout)`. Tương tự, `ReadTimeoutHandler` có chính sách timeout đọc, còn `IdleStateHandler` chủ yếu phát `IdleStateEvent`; không xem tất cả chữ “timeout” là cùng một hình thức hủy.

## 11. Mẫu async có deadline: timeout phản hồi nhưng worker chưa bị hủy

Giả sử TCP server nhận một dòng `String` rồi offload tính toán sang `ExecutorService`. Yêu cầu: phản hồi trong **300 ms**, không block EventLoop và không gửi **hai response** nếu worker xong ngay khi deadline tới.

Ví dụ handler hoàn chỉnh dưới đây cố tình mô phỏng một worker chậm 500 ms để thấy rõ: **ứng dụng có thể báo timeout mà worker vẫn thực hiện đến hết**.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class TimedLineHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService workers;

    TimedLineHandler(ExecutorService workers) {
        this.workers = workers; // Executor dùng chung do ứng dụng sở hữu.
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        AtomicBoolean completed = new AtomicBoolean(false);

        ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
            if (completed.compareAndSet(false, true)
                    && ctx.channel().isActive()) {
                ctx.writeAndFlush("ERR:TIMEOUT\n");
            }
        }, 300, TimeUnit.MILLISECONDS);

        try {
            workers.execute(() -> {
                final String response;
                try {
                    // Chỉ giả lập I/O chậm trên WORKER, không phải EventLoop.
                    Thread.sleep(500);
                    response = "OK:" + request.toUpperCase(Locale.ROOT) + "\n";
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    post(ctx, timeout, completed, "ERR:INTERRUPTED\n");
                    return;
                } catch (RuntimeException failure) {
                    post(ctx, timeout, completed, "ERR:WORKER\n");
                    return;
                }
                post(ctx, timeout, completed, response);
            });
        } catch (RejectedExecutionException rejected) {
            if (completed.compareAndSet(false, true)) {
                timeout.cancel(false);
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("ERR:BUSY\n");
                }
            }
        }
    }

    private static void post(ChannelHandlerContext ctx,
                             ScheduledFuture<?> timeout,
                             AtomicBoolean completed,
                             String response) {
        try {
            ctx.executor().execute(() -> {
                if (completed.compareAndSet(false, true)) {
                    timeout.cancel(false);
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(response);
                    }
                }
                // Nhánh thua: result đến muộn => không gửi thêm response.
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop đã dừng: không thể gửi phản hồi.
            // String không cần release; ByteBuf thì phải có cleanup riêng.
        }
    }
}
~~~

Để dùng handler này, tạo `ExecutorService` **có giới hạn concurrency và queue** ở cấp ứng dụng, thêm `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và **một `TimedLineHandler` cho mỗi Channel** trong `ChannelInitializer`. Khi dừng ứng dụng, cần chặn request mới, drain/cancel công việc, rồi shutdown executor cùng các EventLoopGroup theo quyền sở hữu.

**Giới hạn có chủ đích của ví dụ:**

- `completed` bảo đảm timer và worker chỉ có **một nhánh thắng** quyền phản hồi; kiểm tra `ctx.channel().isActive()` tránh ghi trên Channel đã đóng.
- Sau 300 ms, timeout được gửi nhưng `Thread.sleep(500)` **vẫn tiếp tục** trong worker. Code **chưa cancel Future của worker**, để minh họa sự khác biệt.
- Nếu Channel đóng trước deadline, timer vẫn có thể chạy đến hạn nhưng không ghi. Production nên **theo dõi và hủy timer, worker** tại `channelInactive` để không giữ hàng nghìn công việc vô ích.
- Nếu worker pool dùng queue không giới hạn, timeout response không ngăn queue phình ra. Phải có admission control, backpressure và metric worker còn hoạt động sau timeout.
- Code chỉ dùng `String`, tránh giữ `ByteBuf` quá callback; khi làm async trên `ByteBuf` phải copy/retain trước rồi release ở mọi nhánh.
- Nếu một Channel nhận nhiều request song song, kết quả bất đồng bộ có thể đến **khác thứ tự** request. Khi giao thức yêu cầu phản hồi theo thứ tự, cần thêm sequence/request ID và cơ chế sắp thứ tự, không chỉ dựa vào terminal flag của từng request.

## 12. Nâng cấp: cancellation thực tế cần state và cleanup

Nếu muốn worker thật sự giảm công việc sau deadline, mỗi request cần thêm:

1. Một **token hủy** có thể quan sát từ worker, ví dụ `AtomicBoolean stopRequested`.
2. Một `java.util.concurrent.Future<?>` nhận được từ `ExecutorService.submit(...)`, để có thể yêu cầu `cancel(true)`.
3. Một trạng thái terminal cho response, không để completion muộn gửi thêm kết quả.
4. Một `ScheduledFuture<?>` timeout để cancel khi kết quả đến kịp.
5. Cleanup khi Channel đóng, handler bị remove, task bị reject hoặc worker kết thúc.

~~~java
// Minh họa nâng cấp ở lớp điều phối request:
AtomicBoolean stopped = new AtomicBoolean(false);
AtomicBoolean completed = new AtomicBoolean(false);

java.util.concurrent.Future<?> worker = workers.submit(() -> {
    while (hasMoreWork()) {
        if (stopped.get() || Thread.currentThread().isInterrupted()) {
            return;
        }
        processSmallPart(); // Công việc phải có điểm kiểm tra hủy.
    }
    // Đưa kết quả về ctx.executor() và chỉ complete khi thắng completed.
});

ScheduledFuture<?> timer = ctx.executor().schedule(() -> {
    if (completed.compareAndSet(false, true)) {
        stopped.set(true);
        worker.cancel(true); // Best effort.
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("ERR:TIMEOUT\n");
        }
    }
}, 300, TimeUnit.MILLISECONDS);
~~~

`hasMoreWork` và `processSmallPart` là logic ứng dụng. Đoạn mã thứ hai **chưa phải handler độc lập**: còn phải lưu `timer` trong state để nhánh success hủy timer, xử lý race giữa submit và schedule, cleanup khi Channel đóng và xử lý mọi exception. Hai kết quả success/timeout phải đi qua cùng một cơ chế atomic/serialized state.

**Không gọi `workerPool.shutdownNow()` hoặc `EventLoopGroup.shutdownGracefully()` để hủy một request.** Đây là tài nguyên dùng chung; hành động đó có thể làm toàn bộ các kết nối khác lỗi.

### Vì sao Future cancelled vẫn chưa đủ?

Với Java executor, `cancel(true)` có thể khiến Future hiển thị `isCancelled()==true` ngay cả khi worker **vẫn chưa thực sự thoát**. Worker cần kiểm tra interruption/token và đi qua `finally` trước khi tài nguyên được thu hồi. Với database/client bên ngoài, phải biết API của bên đó có hỗ trợ cancel truy vấn, hủy RPC hay không; cancellation Java không tự truyền đi hết chuỗi phụ thuộc.

## 13. Deadline tổng và timeout cho từng giai đoạn

Một request mạng có thể gồm:

~~~text
client → TCP connect → TLS handshake → encode/write
       → chờ backend → read/decode → business ACK
~~~

Không nên cho mỗi giai đoạn và mỗi lần retry **một timeout đầy đủ** rồi cộng dồn vô hạn. Ví dụ SLA tổng 1.000 ms, hãy xem xét ngân sách 200 ms connect, 200 ms TLS, 500 ms phản hồi và phần còn lại cho cleanup; giới hạn từng giai đoạn phải phù hợp với **deadline còn lại**.

Để đo khoảng thời gian trong cùng tiến trình, ưu tiên đồng hồ đơn điệu `System.nanoTime()` thay cho giờ lịch:

~~~java
long startNanos = System.nanoTime();
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(1000);

// Trước mỗi bước (cùng tiến trình):
long elapsed = System.nanoTime() - startNanos;
long remaining = budgetNanos - elapsed;
if (remaining <= 0) {
    // Không tiếp tục chờ; áp chính sách timeout và cancellation.
}
~~~

Trong hệ thống phân tán, phải xét sai khác đồng hồ giữa các host khi truyền deadline. Có thể truyền **remaining budget** và/hoặc deadline hợp đồng phù hợp protocol. Dù deadline được tính đúng, nó vẫn không rollback việc backend đã thực hiện trước khi nhận cancellation.

## 14. Đóng Channel không luôn là cách hủy đúng cho một request

| Kiến trúc | Phản ứng với một request timeout |
| --- | --- |
| TCP Channel chuyên phục vụ **một** request | Có thể đóng Channel để abort kết nối nếu chính sách cho phép; vẫn không đảo ngược side effect đã gửi. |
| TCP connection có nhiều request liên tiếp | Cần xét trạng thái protocol và các request còn pending; close ảnh hưởng toàn connection. |
| HTTP/2 multiplexing nhiều stream | Ưu tiên hủy/reset **stream cụ thể** theo protocol/API khi khả thi; close Channel có thể ảnh hưởng nhiều stream khác. |
| UDP DatagramChannel chung cho nhiều request | Hủy pending request và registry entry; không nhất thiết đóng socket UDP. |
| Shared EventLoopGroup / ExecutorService | Hủy token/Future **của request**; owner quản lý shutdown group/pool. |

Với giao thức không có thông điệp hủy, cách đúng có thể là **ngừng chờ và bỏ qua kết quả muộn**, phối hợp timeout registry, request ID và idempotency. Không giả định `ChannelFuture.cancel(...)` tự phát lệnh hủy nghiệp vụ mà peer hiểu.

### Late response và request ID

Ví dụ một request có ID `42`:

1. Client đăng ký `42 → PendingRequest` với deadline.
2. Khi timeout thắng, registry xóa `42`, Future của request kết thúc TIMEOUT và worker được yêu cầu dừng (nếu hỗ trợ).
3. Backend vẫn có thể gửi `response(42)` đến sau.
4. Handler nhận late response nhưng không còn pending request; phải **bỏ qua/ghi metric và giải phóng payload** an toàn, không hoàn tất Future lần thứ hai.
5. Nếu retry, dùng correlation ID và idempotency key để tránh nhầm kết quả hay commit hai lần.

Không tái sử dụng ID quá sớm nếu response cũ vẫn có thể đang đi trên kết nối; xác định đúng phạm vi và vòng đời của ID.

## 15. ByteBuf: timeout không thay đổi quyền sở hữu

~~~text
Inbound ByteBuf vào pipeline
    |
    +-- forward -> handler kế tiếp sở hữu việc xử lý
    +-- consume -> handler tiêu thụ phải release
    +-- async   -> copy hoặc retain TRƯỚC khi callback trả về
                  rồi release reference của worker ở mọi nhánh

Outbound ByteBuf được truyền vào ctx.writeAndFlush(...)
    |
    +-- outbound pipeline/transport nhận ownership
    +-- caller await timeout -> KHÔNG release lại reference đã giao
    +-- close Channel -> tài nguyên I/O được xử lý theo lifecycle;
                         ứng dụng vẫn chịu trách nhiệm các buffer tự giữ
~~~

**Trước khi yêu cầu hủy**, hỏi rõ: task đã được submit chưa, ai giữ reference của `ByteBuf`, `finally` nào release khi worker bị interrupt, kết quả muộn có còn payload cần giải phóng không, và Channel có còn được phép ghi không.

`SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound sau `channelRead0`. Nếu worker cần dùng sau callback, phải `retain()`/copy trước khi callback kết thúc. Với `String` sau codec, không có reference-counted ByteBuf cần giữ, nhưng bộ nhớ do hàng đợi công việc async chiếm dụng vẫn cần kiểm soát.

## 16. EmbeddedChannel: Promise thất bại không tự đóng Channel

`EmbeddedChannel` cho phép kiểm chứng logic Future/Promise, pipeline và scheduled tasks mà không cần socket thật. Ví dụ này phân biệt **fail một Promise ứng dụng** với **close Channel**, đồng thời chứng minh một scheduled task chưa chạy có thể bị cancel:

~~~java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TimeoutVersusCancellationTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        try {
            // Promise nhân tạo mô tả kết quả request của ứng dụng,
            // KHÔNG gắn với một write thật do transport quản lý.
            ChannelPromise result = channel.newPromise();
            if (result.isDone()) {
                throw new AssertionError("Promise mới phải pending");
            }

            boolean changed = result.tryFailure(
                new TimeoutException("Application deadline"));
            if (!changed || result.isSuccess() || !result.isDone()) {
                throw new AssertionError("Future không báo timeout");
            }
            if (!channel.isOpen()) {
                throw new AssertionError(
                    "Fail Promise không được tự close Channel");
            }

            AtomicBoolean ran = new AtomicBoolean(false);
            ScheduledFuture<?> timer = channel.eventLoop().schedule(
                () -> ran.set(true), 1, TimeUnit.HOURS);
            boolean cancelled = timer.cancel(false);

            channel.runScheduledPendingTasks();
            if (!cancelled || !timer.isCancelled() || ran.get()) {
                throw new AssertionError("Timer cancellation thất bại");
            }
            System.out.println("Promise failure != Channel close: PASS");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test cố tình **không dùng chờ blocking** từ một EventLoop. `tryFailure` công bố lỗi của Promise ứng dụng nhưng không có I/O nào để cancel; `timer.cancel(false)` hủy một scheduled task còn đang chờ. Điều này **không chứng minh** có thể abort connect/write ở kernel, ngắt ngay worker blocking, hủy database transaction hay rollback peer. Những nội dung đó cần integration test trên transport/backend thật.

### Bộ test nên bổ sung

1. Future bị timeout chờ, sau đó vẫn được hoàn tất thành công.
2. Worker trả kết quả trước deadline: timer bị hủy, response success duy nhất.
3. Deadline đến trước worker: response TIMEOUT duy nhất, late result bị bỏ qua.
4. Timer và worker đến gần cùng lúc: không double-complete hoặc double-release.
5. Worker bị `RejectedExecutionException` hoặc EventLoop shutdown trước khi callback hoàn thành.
6. Cancel task trước/sau khi bắt đầu: đo tài nguyên thực tế được giải phóng, không chỉ `isCancelled()`.
7. Channel close khi vẫn còn outbound ByteBuf; kiểm tra refCnt, leak detector và các request pending.

## 17. Những lỗi hay gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Caller timeout nhưng worker vẫn ngốn CPU | Chỉ `await/get` timeout hoặc fail Promise, không yêu cầu worker dừng. | Dùng cancellation token, giới hạn pool/queue và đo active workers sau timeout. |
| `cancel(true)` trả `true` nhưng side effect vẫn xảy ra | Task đã commit trước đó, không kiểm tra interruption hoặc I/O không thể rollback. | Hợp tác hủy, idempotency key và chính sách giao dịch. |
| `cancel(...)` trả `false` | Future đã terminal hoặc không còn cancellable. | Kiểm tra `isDone/isCancelled/isSuccess/cause` và chính sách fallback. |
| Timeout và success đều trả response | Timer/worker hoàn tất độc lập không có terminal state. | `trySuccess/tryFailure` hoặc `AtomicBoolean.compareAndSet`. |
| `IllegalStateException` khi success Promise | Dùng `setSuccess` sau khi timeout đã `setFailure`. | Dùng `try...` và cleanup nhánh thua. |
| `BlockingOperationException` hoặc EventLoop bị nghẽn | Gọi `await/sync/get` trong callback EventLoop. | Listener, scheduler và offload blocking I/O. |
| `ByteBuf` leak khi task bị cancel | Đã retain buffer nhưng quên release khi exception/rejection. | Ownership rõ ràng, release trong `finally`/cleanup cancellation. |
| `IllegalReferenceCountException` sau timeout write | Caller tự release buffer đã giao cho `writeAndFlush`. | Không thu hồi ownership tùy ý; copy/retain trước khi ghi nếu cần. |
| Timeout một request làm mọi kết nối đóng | Handler đóng shared Channel/group/pool không đúng phạm vi. | Chọn mức hủy theo request, stream, connection và owner. |
| Retry làm ghi trùng | Caller timeout nhưng backend vẫn commit. | Idempotency, deduplication và correlation ID. |
| Late response làm sai request kế tiếp | Tái dùng request ID, không dọn registry pending. | ID đủ phạm vi, state terminal, xử lý late response. |
| Tổng timeout vượt SLA | Reset toàn bộ timeout sau mỗi giai đoạn/retry. | Deadline end-to-end với remaining budget. |
| TCP connect thành công nhưng TLS timeout | Trộn connect timeout với handshake timeout. | Deadline riêng cho TCP và `SslHandler`. |
| Task bị reject sau shutdown | Completion tiếp tục post vào EventLoop đã dừng. | Theo dõi lifecycle, catch rejection, cleanup response/buffer. |

## 18. Checklist thiết kế và vận hành

Trước khi triển khai timeout cho Future/Promise, hãy xác định:

1. **Deadline của ai?** Caller, connect, TLS, write hay business request? Có deadline tổng không?
2. **Producer nào hoàn tất Promise?** Bao nhiêu nguồn completion có thể chạy đua và ai giữ quyền terminal?
3. **Timeout công bố điều gì?** Trả response lỗi, đánh dấu Promise failed, cancel task hay đóng socket?
4. **Công việc gốc có thể dừng không?** Timer, worker, database, HTTP/2 stream và TCP socket có cơ chế khác nhau.
5. **Side effect đã tới đâu?** Đã gửi byte, đã commit, đã publish event, có thể retry idempotent không?
6. **Ai cleanup?** ScheduledFuture, worker token, pending registry, ByteBuf, Channel và executor có owner riêng.
7. **Result đến muộn được xử lý thế nào?** Không hoàn tất Future lần hai; giải phóng payload và đo late response.
8. **Cần metric gì?** Timeout rate, số worker còn chạy sau timeout, pending queue, p99 latency, leak detector và trạng thái Channel.

| Chỉ số | Ý nghĩa |
| --- | --- |
| Timeout count theo giai đoạn | Giai đoạn nào đang sử dụng hết ngân sách? |
| Worker still active after deadline | Timeout chỉ công bố lỗi hay task thực sự được dừng? |
| Late response / double-completion attempts | Có race hoặc registry không được dọn? |
| p95/p99 connect, TLS, write và response | Xác định bottleneck và phân bổ deadline. |
| `Channel.isWritable()`, pending outbound | Phát hiện backpressure và queue tăng khi client đọc chậm. |
| Direct memory / ByteBuf leak reports | Xác nhận cleanup khi timeout/rejection/close. |

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập A — timeout không hủy:** Chạy `WaitTimeoutIsNotCancel`, so sánh `await(30 ms)` và `await(500 ms)`. Đăng ký listener để quan sát khi Promise thực sự success.

**Bài tập B — cancel timer:** Lên lịch một tác vụ trên `DefaultEventExecutor` hoặc `EmbeddedChannel`, hủy trước deadline rồi xác nhận không chạy. Thử hủy khi callback đã bắt đầu để giải thích giới hạn cancellation.

**Bài tập C — worker hợp tác:** Viết worker tính toán qua nhiều khối nhỏ. Khi deadline đến, set `AtomicBoolean` và `Future.cancel(true)`. Đo **số khối thực sự đã chạy** thay vì chỉ `isCancelled()`.

**Bài tập D — completion race:** Mô phỏng worker hoàn tất trước, đúng sát và sau deadline. Dùng `trySuccess/tryFailure` hoặc terminal flag để chứng minh có đúng một kết quả và cleanup đầy đủ.

**Bài tập E — connect:** Đặt `CONNECT_TIMEOUT_MILLIS` lớn hơn thời hạn chờ của caller. Xác minh caller hết hạn không tự cancel connect; thử close Channel dành riêng cho attempt đó, quan sát close future.

**Bài tập F — ByteBuf write:** Cho client TCP đọc chậm, giữ write Future ở một thread **ngoài EventLoop** và chờ có thời hạn. Không release lại buffer đã giao cho write; quan sát future, watermarks và ByteBuf leak detector.

**Bài tập G — retry idempotent:** Backend commit sau khi gateway timeout. Thêm correlation ID và idempotency key để bảo đảm retry không tạo side effect trùng; định nghĩa chính sách cho late response.

### Câu hỏi nhanh

1. **`await(timeout)==false` có nghĩa task đã bị hủy?** Không, chỉ người chờ hết hạn.
2. **`get(timeout)` tự gọi `cancel` khi ném TimeoutException?** Không.
3. **`cancel(true)` bảo đảm worker dừng ngay?** Không, cần task hợp tác và xác nhận cleanup.
4. **`tryFailure(new TimeoutException())` có hủy backend RPC?** Không, nó chỉ hoàn tất Promise tương ứng.
5. **Khi timer và worker đua hoàn tất, dùng gì?** `trySuccess/tryFailure` hoặc terminal state nguyên tử.
6. **Vì sao không gọi `await/sync/get` trong EventLoop?** Có thể chặn luồng thực thi I/O, gây deadlock hoặc `BlockingOperationException`.
7. **Cancel timer có cancel worker không?** Không, chúng là Future/tài nguyên khác nhau.
8. **`ChannelFuture` ghi success có nghĩa peer đã commit?** Không, cần ACK nghiệp vụ.
9. **Một HTTP/2 stream timeout có luôn được đóng cả TCP Channel không?** Không, tùy protocol; nên ưu tiên cancel stream nếu thích hợp.
10. **Caller timeout write có được tự release lại ByteBuf đã giao cho Netty?** Không.
11. **TCP connect success có nghĩa TLS handshake success?** Không; theo dõi `SslHandler` riêng.
12. **Backend đã commit rồi thì retry an toàn bằng cách nào?** Idempotency key/correlation và chính sách retry phù hợp.

**Tiêu chí hoàn thành:** Bạn phân biệt được caller timeout, Future cancellation, worker thực sự dừng, Channel đóng và business ACK; viết được cơ chế deadline không block EventLoop, không gửi kết quả trùng và có cleanup ByteBuf/timer/worker ở các nhánh timeout, completion và shutdown.

## 20. Tài liệu tham khảo

- [Netty 4.2 — `Future<V>`](https://netty.io/4.2/api/io/netty/util/concurrent/Future.html): `await`, `sync`, `addListener`, `cancel`, `isSuccess`, `isCancelled` và `getNow`.
- [Netty 4.2 — `Promise<V>`](https://netty.io/4.2/api/io/netty/util/concurrent/Promise.html): `trySuccess/tryFailure`, `setUncancellable`.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html), [`ChannelPromise`](https://netty.io/4.2/api/io/netty/channel/ChannelPromise.html): kết quả I/O và listener.
- [Netty 4.2 — `EventExecutor`](https://netty.io/4.2/api/io/netty/util/concurrent/EventExecutor.html) và [`ScheduledFuture`](https://netty.io/4.2/api/io/netty/util/concurrent/ScheduledFuture.html): lên lịch/hủy tác vụ.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `CONNECT_TIMEOUT_MILLIS`.
- [Netty 4.2 — `WriteTimeoutHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/WriteTimeoutHandler.html), [`ReadTimeoutHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/ReadTimeoutHandler.html), [`IdleStateHandler`](https://netty.io/4.2/api/io/netty/handler/timeout/IdleStateHandler.html): deadline/timeout trong pipeline.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử pipeline và scheduling.
- [Java 17 — `java.util.concurrent.Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get(timeout)`, `cancel`, `isCancelled`.

> **Nguyên tắc cần nhớ:** **Timeout chờ kết quả không tự hủy tác vụ; Future cancelled không chứng minh I/O hay nghiệp vụ đã dừng.** Khi cần dừng thật, phải chọn cơ chế đúng đối tượng (timer, worker, Channel, stream hoặc request), phối hợp terminal state, dọn ByteBuf và bảo đảm retry không tạo tác dụng phụ trùng.
