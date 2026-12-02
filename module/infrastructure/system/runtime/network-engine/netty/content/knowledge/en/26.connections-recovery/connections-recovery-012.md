# Dọn bộ hẹn giờ và callback khi đóng phiên

## 1. Tại sao đóng socket vẫn chưa kết thúc một phiên?

Trong Netty, mỗi `Channel` biểu diễn một kết nối hoặc một endpoint I/O. Khi kết nối bị đóng, Netty kết thúc hoạt động của channel, nhưng những công việc **do ứng dụng đã đăng ký** không tự động biến mất theo cùng một quy tắc. Một bộ hẹn giờ (`ScheduledFuture`), callback của request chờ phản hồi, listener trên `Future` hoặc tác vụ gọi dịch vụ bên ngoài có thể vẫn đang chờ hoặc hoàn thành sau khi phiên cũ không còn hợp lệ.

Xét một TCP client gửi yêu cầu tra cứu giao dịch:

1. Client gửi `REQ 17 STATUS` và đặt timeout 5 giây.
2. Mạng mất kết nối; `channelInactive()` được gọi.
3. Client tạo `Channel` mới và gửi request có ID 17 của phiên mới.
4. Callback hoặc timeout từ **phiên cũ** chạy muộn.

Nếu không quản lý vòng đời, callback cũ có thể ghi vào channel mới, làm sai kết quả của request mới, phát sinh lần reconnect thứ hai hoặc giữ tham chiếu đến đối tượng phiên đã đóng.

Mục tiêu của bài học thuộc chương **Kết nối và phục hồi** là tổ chức tài nguyên theo phạm vi phiên, dọn chúng một lần khi phiên kết thúc và cho phép callback đến muộn thoát ra an toàn. Những kỹ thuật này đặc biệt quan trọng với client/server bất đồng bộ dùng Netty, `EventLoop`, `ChannelPipeline`, heartbeat, timeout và cơ chế reconnect.

## 2. Những tài nguyên cần có chủ sở hữu rõ ràng

Không phải tài nguyên nào cũng cần `cancel()`. Hãy xác định **ai tạo**, **ai sở hữu** và **điều kiện kết thúc** của từng loại.

| Tài nguyên | Nơi thường được tạo | Dọn khi phiên đóng |
| --- | --- | --- |
| Timer heartbeat hoặc kiểm tra idle do ứng dụng tạo | `ctx.executor().scheduleAtFixedRate(...)` | `cancel(false)` và bỏ tham chiếu |
| Timer chờ PONG hoặc timeout một request | `ctx.executor().schedule(...)` | Hủy timer, đánh dấu request không còn chờ |
| Bảng request đang chờ kết quả | `Map<requestId, Pending>` | Gỡ từng entry, hoàn tất `Promise` với lỗi đóng phiên |
| Listener do ứng dụng gắn trên `ChannelFuture` | `writeFuture.addListener(listener)` | `removeListener(listener)` nếu listener không còn cần thiết và còn giữ handle |
| Callback của `CompletableFuture`/HTTP client/DB client | API bất đồng bộ bên ngoài | Hủy khi API hỗ trợ; chặn kết quả đến muộn bằng kiểm tra phiên |
| Buffer có reference count mà ứng dụng giữ thêm | `ByteBuf.retain()` hoặc `retainedDuplicate()` | `release()` đúng một lần sau khi bên giữ tham chiếu ngừng sử dụng |
| Listener `closeFuture` dùng để reconnect | Thành phần quản lý kết nối | Cho chạy một lần theo chủ sở hữu; kiểm tra cờ dừng và phiên hiện hành |
| `EventLoopGroup` dùng chung nhiều channel | Khởi tạo ở tầng server/client | Đóng trong vòng đời ứng dụng, **không shutdown cho mỗi channel** |

Lưu ý: Netty tự quản lý nhiều timer nội bộ của các handler như `IdleStateHandler` theo vòng đời handler/channel. Bảng trên tập trung vào **timer và callback do mã ứng dụng tự đăng ký**. Không giả định `channel.close()` sẽ hủy `ScheduledFuture` tùy biến hoặc hoàn tất đúng nghĩa tất cả `Promise` nghiệp vụ do ứng dụng tạo.

## 3. Các mốc lifecycle và vị trí cleanup

Các callback vòng đời thường dùng:

- `channelActive(ctx)`: channel đã active; bắt đầu công việc gắn với phiên như heartbeat hoặc đăng ký request.
- `channelInactive(ctx)`: channel không còn active; điểm thích hợp để giải phóng trạng thái của phiên đang đóng.
- `handlerRemoved(ctx)`: handler bị gỡ khỏi pipeline; phải dọn cả khi channel vẫn active.
- `exceptionCaught(ctx, cause)`: ghi nhận nguyên nhân và thường đóng channel; có thể bắt đầu cleanup ngay để không chờ callback khác.
- `channel.closeFuture()`: thông báo việc đóng channel đã hoàn tất; rất hữu ích cho **connection manager** quyết định reconnect hoặc kết thúc ứng dụng.

Không thể dựa vào mỗi `exceptionCaught()`: một lần đóng bình thường có thể không đi qua callback này. Cũng không nên đợi `handlerRemoved()` cho tất cả trường hợp, vì handler có thể vẫn nằm trong pipeline của channel đã đóng.

Nguyên tắc thực hành là cho cả `channelInactive()`, `handlerRemoved()` và đường lỗi gọi một hàm `cleanup(...)` **idempotent** — gọi nhiều lần vẫn chỉ thực hiện việc giải phóng một lần.

```mermaid
flowchart TD
    A["Channel active"] --> B["Heartbeat / timeout / request đang chờ"]
    B --> C{"Lý do kết thúc"}
    C -->|"Peer đóng, mất kết nối"| D["channelInactive"]
    C -->|"Handler bị gỡ"| E["handlerRemoved"]
    C -->|"Lỗi ứng dụng/pipeline"| F["exceptionCaught → close"]
    D --> G["cleanupOnce()"]
    E --> G
    F --> G
    G --> H["Đánh dấu phiên closed"]
    H --> I["Hủy timer, tháo listener, fail pending"]
    I --> J["Bỏ tham chiếu đến tài nguyên phiên"]
    J --> K["Callback đến muộn kiểm tra closed/epoch"]
    K --> L["Không tác động lên phiên mới"]
```

Trong cấu hình Netty thông thường, callback của một handler được tuần tự hóa qua executor thuộc `ChannelHandlerContext`. Vì vậy, nên đặt các thao tác trên `Map`, cờ `closed` và timer của handler **trên cùng `ctx.executor()`**. Khi handler được gắn `EventExecutorGroup` riêng, `ctx.executor()` có thể khác `ctx.channel().eventLoop()`; không sửa trạng thái handler tùy tiện từ cả hai luồng.

## 4. Quy tắc cleanup an toàn

Một quy trình đáng tin cậy thường gồm:

1. **Đánh dấu phiên đã đóng trước tiên** để callback mới hoặc callback đến muộn không phát sinh công việc tiếp.
2. **Hủy timer định kỳ và timer deadline** bằng `cancel(false)` rồi xóa các tham chiếu tương ứng.
3. **Gỡ các listener tùy biến không còn hữu ích** nếu ứng dụng còn nắm giữ future và listener đã đăng ký.
4. **Hoàn tất các `Promise` đang chờ** bằng `tryFailure(...)` thay vì để người gọi đợi vô thời hạn.
5. **Giải phóng tài nguyên sở hữu riêng** như bộ đệm đã `retain()`, subscription và handle của tác vụ bên ngoài theo hợp đồng API.
6. **Không cập nhật phiên mới từ callback cũ**; cần kiểm tra danh tính channel hoặc generation/epoch trước khi thực hiện hành động.

Thứ tự có ý nghĩa: đặt `closed=true` trước khi hoàn tất `Promise` vì listener của `Promise` có thể được kích hoạt ngay hoặc được xếp vào executor, dẫn tới mã ứng dụng gọi ngược lại vào handler. Các phương thức `trySuccess/tryFailure` cũng phù hợp hơn `setSuccess/setFailure` trong đường cleanup có thể bị callback khác hoàn tất trước.

`cancel(false)` báo scheduler rằng không cần chạy task nếu còn có thể hủy; nó **không bảo đảm** ngắt một task đang chạy hoặc thu hồi tác dụng phụ đã diễn ra. Không gọi `cancel(true)` như một cách mặc định để ngắt EventLoop: tác động interrupt lên luồng chia sẻ có thể gây hậu quả khó lường, và không thay thế cơ chế dừng hợp tác.

## 5. Ví dụ đầy đủ: quản lý heartbeat và request timeout theo phiên

Đoạn ví dụ dùng Netty 4.1 với giao thức TCP dạng dòng UTF-8. Peer tương thích cần hiểu:

```text
PING 42
PONG 42
REQ 7 STATUS
RES 7 OK
```

Mỗi dòng kết thúc bằng `\n` khi gửi trên socket. `LineBasedFrameDecoder` tách dòng trước khi chuyển vào handler. Ví dụ khởi tạo **một `SessionCleanupHandler` cho mỗi channel**; không chia sẻ cùng một instance chứa `Map` và timer giữa nhiều kết nối.

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SessionCleanupHandler
        extends SimpleChannelInboundHandler<String> {

    // Các field chỉ được truy cập trên executor của context.
    private final Map<Long, Pending> requests = new HashMap<>();
    private long requestSeq;
    private long pingSeq;
    private long waitingPing = -1;
    private boolean closed = true;

    private ScheduledFuture<?> heartbeatTicker;
    private ScheduledFuture<?> pongDeadline;
    private ChannelFuture pingWrite;
    private ChannelFutureListener pingWriteListener;

    public static ChannelInitializer<SocketChannel> initializer() {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast("frame", new LineBasedFrameDecoder(4096));
                ch.pipeline().addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8));
                ch.pipeline().addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8));
                ch.pipeline().addLast("session", new SessionCleanupHandler());
            }
        };
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        closed = false;

        // Một task định kỳ thuộc phiên; không tạo thêm trong mỗi lần tick.
        heartbeatTicker = ctx.executor().scheduleAtFixedRate(
            () -> sendPingIfNeeded(ctx), 20, 20, TimeUnit.SECONDS);

        // Minh họa một request nghiệp vụ có deadline riêng.
        request(ctx, "STATUS").addListener(done -> {
            if (done.isSuccess()) {
                System.out.println("Initial status: " + done.getNow());
            } else if (!done.isCancelled()) {
                System.err.println("Status request failed: " + done.cause());
            }
        });

        ctx.fireChannelActive();
    }

    // Chỉ gọi trên ctx.executor(); gọi từ thread khác cần dispatch tới đây.
    private Future<String> request(ChannelHandlerContext ctx, String command) {
        Promise<String> response = ctx.executor().newPromise();
        if (closed || !ctx.channel().isActive()) {
            response.tryFailure(new ClosedChannelException());
            return response;
        }
        if (requests.size() >= 128) {
            response.tryFailure(new IllegalStateException("Too many requests"));
            return response;
        }

        long id = ++requestSeq;
        Pending pending = new Pending(response);
        requests.put(id, pending);

        pending.deadline = ctx.executor().schedule(
            () -> completeRequest(
                id, null, new TimeoutException("Request timeout: " + id)),
            5, TimeUnit.SECONDS);

        pending.writeFuture = ctx.writeAndFlush(
            "REQ " + id + " " + command + "\n");
        pending.writeListener = (ChannelFutureListener) done -> {
            if (!done.isSuccess()) {
                Throwable cause = done.cause() != null
                    ? done.cause()
                    : new CancellationException("Request write cancelled");
                completeRequest(id, null, cause);
            }
        };
        pending.writeFuture.addListener(pending.writeListener);

        // Nếu caller hủy Promise, hủy cả deadline và gỡ entry.
        response.addListener(done -> {
            if (done.isCancelled()) {
                Pending abandoned = requests.remove(id);
                if (abandoned != null) {
                    stopPending(abandoned);
                }
            }
        });
        return response;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        String[] parts = line.split(" ", 3);
        if (parts.length == 2 && "PING".equals(parts[0])) {
            if (parts[1].matches("[0-9]{1,18}")) {
                ctx.writeAndFlush("PONG " + parts[1] + "\n");
            } else {
                ctx.close();
            }
            return;
        }

        if (parts.length == 2 && "PONG".equals(parts[0])) {
            if (!closed && waitingPing >= 0
                    && parts[1].equals(Long.toString(waitingPing))) {
                stopPing();
            }
            return;
        }

        if (parts.length == 3 && "RES".equals(parts[0])) {
            try {
                long id = Long.parseLong(parts[1]);
                completeRequest(id, parts[2], null);
            } catch (NumberFormatException malformed) {
                ctx.close();
            }
            return;
        }

        // Các bản tin không thuộc giao thức mẫu được bỏ qua.
    }

    private void sendPingIfNeeded(ChannelHandlerContext ctx) {
        if (closed || waitingPing != -1 || !ctx.channel().isActive()) {
            return;
        }
        final long id = ++pingSeq;
        waitingPing = id;

        pongDeadline = ctx.executor().schedule(() -> {
            if (!closed && waitingPing == id) {
                cleanup(new TimeoutException("PONG timeout: " + id));
                ctx.close();
            }
        }, 8, TimeUnit.SECONDS);

        pingWrite = ctx.writeAndFlush("PING " + id + "\n");
        pingWriteListener = (ChannelFutureListener) done -> {
            if (!done.isSuccess() && !closed) {
                Throwable cause = done.cause() != null
                    ? done.cause()
                    : new CancellationException("PING write cancelled");
                cleanup(cause);
                ctx.close();
            }
        };
        pingWrite.addListener(pingWriteListener);
    }

    private void completeRequest(long id, String value, Throwable error) {
        Pending pending = requests.remove(id);
        if (pending == null) {
            return; // Response, timeout hoặc callback của request đã kết thúc.
        }
        stopPending(pending);
        if (error == null) {
            pending.response.trySuccess(value);
        } else {
            pending.response.tryFailure(error);
        }
    }

    private void stopPending(Pending pending) {
        if (pending.deadline != null) {
            pending.deadline.cancel(false);
            pending.deadline = null;
        }
        if (pending.writeFuture != null && pending.writeListener != null) {
            pending.writeFuture.removeListener(pending.writeListener);
            pending.writeListener = null;
            pending.writeFuture = null;
        }
    }

    private void stopPing() {
        waitingPing = -1;
        if (pongDeadline != null) {
            pongDeadline.cancel(false);
            pongDeadline = null;
        }
        if (pingWrite != null && pingWriteListener != null) {
            pingWrite.removeListener(pingWriteListener);
        }
        pingWrite = null;
        pingWriteListener = null;
    }

    private void cleanup(Throwable reason) {
        if (closed) {
            return; // Có thể được gọi từ nhiều callback lifecycle.
        }
        closed = true; // Chặn callback/tác vụ mới trước khi hoàn tất Promise.

        if (heartbeatTicker != null) {
            heartbeatTicker.cancel(false);
            heartbeatTicker = null;
        }
        stopPing();

        for (Pending pending : requests.values()) {
            stopPending(pending);
            pending.response.tryFailure(reason);
        }
        requests.clear();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup(new IllegalStateException("Session handler removed"));
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cleanup(cause);
        ctx.close();
    }

    private static final class Pending {
        final Promise<String> response;
        ScheduledFuture<?> deadline;
        ChannelFuture writeFuture;
        ChannelFutureListener writeListener;

        Pending(Promise<String> response) {
            this.response = response;
        }
    }
}
```

Ví dụ là một handler hoàn chỉnh cho pipeline và cần được gắn vào `Bootstrap` hoặc `ServerBootstrap` thích hợp của ứng dụng. Nó không tạo server trả lời `REQ`: peer mẫu phải phản hồi `RES <id> <value>` và `PONG <id>`. Có thể thử nghiệm với một server test theo cùng protocol.

Điểm quan trọng là **mỗi request sở hữu deadline và listener ghi riêng**. Khi nhận `RES`, timeout, lỗi ghi hoặc đóng channel, `completeRequest()`/`cleanup()` gỡ entry, hủy deadline, tháo listener và hoàn tất promise đúng một lần. Khi peer gửi phản hồi muộn, `requests.remove(id)` trả về `null` và handler bỏ qua, nên không có lần hoàn tất thứ hai.

`ctx.executor()` trong ví dụ là EventLoop của channel vì handler được thêm trực tiếp, không có `EventExecutorGroup` riêng. Nếu handler được offload qua `pipeline.addLast(group, "session", handler)`, các callback từ future chạy trên executor khác phải được chuyển về `ctx.executor().execute(...)` trước khi đọc/ghi `requests` hoặc các field mutable khác; đừng mặc định một `ChannelFutureListener` luôn chạy trên luồng handler offload.

## 6. Phân biệt hủy task, gỡ listener và hoàn tất Promise

Ba thao tác này giải quyết ba vấn đề khác nhau:

```java
// Hủy tác vụ đã lên lịch và không dùng handle nữa.
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> onDeadline(), 5, TimeUnit.SECONDS);
timer.cancel(false);

// Gỡ callback đã đăng ký trên một Future còn tồn tại.
ChannelFuture write = ctx.writeAndFlush(data);
ChannelFutureListener listener = future -> onWriteDone(future);
write.addListener(listener);
write.removeListener(listener);

// Đánh thức caller đang chờ kết quả nghiệp vụ khi phiên đóng.
Promise<String> response = ctx.executor().newPromise();
response.tryFailure(new ClosedChannelException());
```

Đây là **ba đoạn minh họa độc lập**, không phải một khối mã có thể biên dịch đứng riêng vì `ctx`, `onDeadline`, `data` và `onWriteDone` đại diện cho các thành phần trong ứng dụng.

- Hủy timer không tự fail `Promise` đang chờ. Nếu caller chỉ nhận một promise chưa hoàn tất, họ vẫn có thể chờ mãi.
- Gỡ `FutureListener` chỉ ngăn **callback đó** chạy về sau khi việc gỡ còn hiệu lực; nó không hủy thao tác I/O và không đảo ngược việc ghi đã xảy ra.
- `tryFailure()` hoàn tất phía người chờ, nhưng không hủy task hoặc thao tác mạng liên quan. Listener của promise có thể tiếp tục chạy dù channel đóng; listener phải xử lý tình trạng phiên không còn dùng được.
- `Future.cancel(false)` trả về `boolean` thể hiện yêu cầu hủy có được chấp nhận; điều đó không đồng nghĩa mọi tài nguyên bên dưới đã dừng ngay. Cần tuân theo hợp đồng của thư viện đang được dùng.

Trường hợp request hoàn tất, timer hết hạn và channel đóng gần như đồng thời, cách thao tác `remove(...)` trước, dùng `trySuccess/tryFailure` sau giúp tránh trả kết quả lặp. Khi trạng thái chỉ được xử lý trên một executor, các sự kiện đến sẽ lần lượt quan sát entry còn hay đã bị xóa.

## 7. Callback đến muộn sau reconnect: danh tính phiên quan trọng hơn ID request

Không phải mọi callback đều chạy trên executor của channel. Ví dụ API HTTP bất đồng bộ hoặc `CompletableFuture` có thể gọi callback trên thread khác sau khi channel cũ đóng và channel mới đã được tạo.

Một cách an toàn là gán **epoch/generation** cho từng lần kết nối. Trước khi callback bên ngoài ghi kết quả, nó cần quay lại executor phụ trách trạng thái phiên rồi kiểm tra epoch và đúng channel.

```java
// Minh họa logic thuộc connection manager; không phải API Netty có sẵn.
long capturedEpoch = connectionEpoch;
Channel capturedChannel = activeChannel;

service.fetchAsync(requestKey).whenComplete((result, error) -> {
    try {
        managerExecutor.execute(() -> {
            if (capturedEpoch != connectionEpoch
                    || capturedChannel != activeChannel
                    || !capturedChannel.isActive()) {
                return; // Kết quả của phiên cũ; không tác động phiên mới.
            }

            if (error != null) {
                failCurrentRequest(error);
            } else {
                deliverToCurrentSession(result);
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException stopping) {
        // Executor đang shutdown; xử lý phần tài nguyên bên ngoài
        // theo hợp đồng API, không ghi ngược vào phiên đã kết thúc.
    }
});
```

Các tên `connectionEpoch`, `activeChannel`, `managerExecutor`, `service` và các hàm nghiệp vụ trong đoạn này là thành phần giả định. **Mọi phép đọc/ghi epoch và activeChannel phải được tuần tự hóa hoặc đồng bộ hóa nhất quán**; ví dụ đang giả định tất cả truy cập state của manager diễn ra trên `managerExecutor`, trừ việc tạo bản chụp đã được thực hiện trên executor đó.

Kiểm tra riêng `channel.isActive()` chưa đủ: một channel mới có thể cũng active trong lúc callback của channel cũ chạy. Kiểm tra riêng request ID chưa đủ vì ID có thể được dùng lại giữa các phiên. Epoch và danh tính channel là hàng rào ngăn callback cũ cập nhật state mới.

Một `closeFuture().addListener(...)` do **connection manager** đăng ký để lên lịch reconnect là trường hợp cần cho phép listener kết thúc khi channel đóng. Trong callback đó, kiểm tra cờ `running`, epoch và channel đang quản lý để tránh kết nối lại sau shutdown hoặc tạo nhiều lần reconnect. Không dọn nhầm listener reconnect duy nhất trước khi nó xử lý sự kiện cần thiết.

## 8. Async API bên ngoài và bộ nhớ ByteBuf

Khi phiên đóng, `CompletableFuture.cancel(...)` hoặc `Future.cancel(...)` của dịch vụ bên ngoài có thể không dừng được tác vụ đã chạy, và tác vụ vẫn có thể hoàn thành. Vì vậy, xử lý đúng gồm **hai phần**:

1. Phát tín hiệu hủy, ngắt subscription hoặc release handle khi API hỗ trợ.
2. Giữ callback có kiểm tra phiên và tài nguyên, để kết quả đến muộn không làm thay đổi phiên đã đóng.

Với dữ liệu Netty có reference count, lỗi dễ gặp là giữ `ByteBuf` ngoài callback `channelRead0()` nhưng không quản lý vòng đời:

```java
// Trong SimpleChannelInboundHandler<ByteBuf> với autoRelease=true:
ByteBuf retained = msg.retain(); // Giữ thêm đúng một tham chiếu.

try {
    externalOperation(retained).whenComplete((value, error) -> {
        try {
            // Chỉ dùng kết quả nếu phiên còn hợp lệ.
            // Không tự động ghi về channel cũ từ thread ngoài.
            handleCompletionIfSessionValid(value, error);
        } finally {
            retained.release(); // Nhả đúng tham chiếu đã retain ở trên.
        }
    });
} catch (RuntimeException submissionFailed) {
    retained.release(); // Callback chưa được đăng ký.
    throw submissionFailed;
}
```

Đoạn trên minh họa hợp đồng sở hữu; `externalOperation` và `handleCompletionIfSessionValid` là API giả định. Nếu `externalOperation` có thể **vừa đăng ký callback vừa ném lỗi**, không được release ở cả hai đường; cần làm rõ hợp đồng của API để tránh double-release. Với công việc async thực tế, thường an toàn và dễ quản lý hơn nếu sao chép dữ liệu cần dùng sang DTO hoặc `byte[]` có giới hạn kích thước trước khi trả khỏi callback Netty.

Điểm đặc biệt: **cleanup phiên không tự ý `release()` một buffer mà tác vụ async vẫn đang đọc**. Mỗi tham chiếu `retain()` phải có một chủ sở hữu nhả đúng một lần, kể cả trong đường lỗi, hủy hoặc callback đến muộn. Không đọc/ghi đồng thời vùng nhớ mutable của `ByteBuf` từ nhiều luồng nếu không có thiết kế đồng bộ rõ ràng.

## 9. Dọn theo từng pha shutdown

Khi tắt cả client/server, cần phân biệt dọn một phiên và shutdown hạ tầng dùng chung:

| Pha | Hành động |
| --- | --- |
| Bắt đầu dừng | Đặt cờ `running=false` ở connection manager; ngừng tạo request và lần reconnect mới |
| Đóng các channel | Gọi `close()` rồi nhận `channelInactive()` hoặc `closeFuture` tùy trách nhiệm |
| Dọn phiên | Hủy heartbeat, timeout, listener ứng dụng; fail pending; release buffer do phiên sở hữu |
| Xử lý tác vụ async ngoài Netty | Yêu cầu hủy hoặc chờ có timeout theo hợp đồng dịch vụ; chặn callback cũ |
| Kết thúc hạ tầng | `shutdownGracefully()` cho `EventLoopGroup` và executor dùng chung, đợi completion ở luồng quản lý |

Không gọi `closeFuture().sync()`, `shutdownGracefully().sync()` hay `CompletableFuture.join()` ngay trong callback của EventLoop: thao tác chờ đồng bộ có thể gây deadlock hoặc làm nghẽn xử lý I/O. Việc đóng nên được điều phối bất đồng bộ và chỉ chờ ở luồng điều phối ngoài EventLoop.

`Channel.close()` là một hành động bất đồng bộ; không nên coi mọi tài nguyên đã giải phóng tại đúng thời điểm vừa gọi hàm. Nếu có quy định phải gửi khung `GOODBYE` hoặc kết thúc TLS, cần lập trình thứ tự flush/close với timeout phù hợp, không giữ vô hạn một phiên đang đóng.

## 10. Kiểm thử các tình huống dễ gây rò rỉ và chạy callback sai

Nên kiểm tra cả đường thành công và race giữa phản hồi, timeout, đóng kết nối:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| `RES` về trước deadline | Promise thành công một lần; entry và timer được hủy/gỡ |
| Timeout xảy ra trước `RES` | Promise thất bại một lần; `RES` muộn bị bỏ qua |
| Peer đóng giữa lúc nhiều request đang chờ | Tất cả pending bị fail; map rỗng; không còn heartbeat và deadline của phiên |
| `channelInactive()` rồi `handlerRemoved()` | `cleanup()` idempotent, không double-release/double-fail |
| Listener ghi được gọi sau cleanup | Không làm sống lại request hoặc khởi tạo reconnect trùng |
| Callback HTTP/DB của phiên A đến sau khi đã có phiên B | Kết quả của A bị bỏ qua; không ghi vào B |
| Caller hủy Promise đang chờ | Gỡ entry và deadline tương ứng |
| Shutdown khi đang có retry timer | Không tạo thêm channel sau `running=false` |
| Handler dùng `DefaultEventExecutorGroup` riêng | Mọi cập nhật map/timer được marshal về đúng `ctx.executor()` |
| `ByteBuf` đã retain đưa sang async | Có đúng một lần release cho mỗi retain, kể cả lỗi và close |

`EmbeddedChannel` hỗ trợ kiểm tra tương tác pipeline, `channelInactive()`, `handlerRemoved()` và phản hồi muộn. Với các timer chạy trên `EventLoop`, có thể gọi `runPendingTasks()`, `runScheduledPendingTasks()` khi phù hợp. Tuy nhiên, **không được giả định chúng tự làm thời gian trôi đi**; test timeout cần điều khiển clock hoặc chờ có giới hạn trong môi trường kiểm thử. Nếu handler được gắn executor bên ngoài, chỉ chạy pending task của `EmbeddedChannel` không đồng nghĩa đã chạy hết tác vụ của executor đó.

Những chỉ số hữu ích khi vận hành gồm: số pending request theo channel, số timer còn chờ sau close, số callback bị từ chối vì epoch cũ, tỷ lệ timeout, thời gian request, số channel inactive, số listener/Promise bất thường, event-loop lag và leak report của `ResourceLeakDetector`. Khi log, nên ghi `ChannelId`, request ID và epoch; tránh ghi token hoặc dữ liệu nhạy cảm.

## 11. Các lỗi thường gặp

| Cách viết dễ lỗi | Tác hại | Cách sửa |
| --- | --- | --- |
| Tạo `scheduleAtFixedRate` mỗi lần nhận PING mà không hủy cũ | Nhiều heartbeat song song, tăng tải và bộ nhớ | Một task định kỳ theo phiên, hủy ở cleanup |
| Chỉ đóng channel rồi bỏ mặc `Promise` | Caller đợi đến timeout hoặc vô hạn | Fail toàn bộ pending khi phiên kết thúc |
| Chỉ dùng `exceptionCaught()` để cleanup | Bỏ sót đóng bình thường và gỡ handler | Dùng `channelInactive()`, `handlerRemoved()` và cleanup idempotent |
| Dùng `setSuccess()` khi response và timeout cạnh tranh | Có thể ném `IllegalStateException` do hoàn tất hai lần | Xóa entry trước, dùng `trySuccess/tryFailure` |
| Callback cũ đọc biến `currentChannel` toàn cục rồi ghi ngay | Kết quả phiên cũ đi vào phiên mới | Bắt giữ channel/epoch và kiểm tra trên executor |
| `cancel(true)` hàng loạt trên EventLoop | Dựa vào interrupt làm mất kiểm soát luồng chia sẻ | `cancel(false)` và dừng hợp tác |
| Gọi `sync()/join()` trong handler | Nghẽn EventLoop hoặc deadlock | Chuyển sang listener/callback không chặn |
| Release `ByteBuf` ở cleanup và cả callback async | Double-release, `IllegalReferenceCountException` | Phân quyền sở hữu rõ ràng, release một lần |

## 12. Câu hỏi tự đánh giá

1. Vì sao `Channel.close()` không đủ để kết thúc tất cả timer và callback ứng dụng?
2. Một request vừa timeout vừa nhận phản hồi: thứ tự xóa entry, hủy timer và hoàn tất Promise cần như thế nào?
3. Tại sao cần xử lý cả `channelInactive()` lẫn `handlerRemoved()`, và vì sao `cleanup()` phải idempotent?
4. `cancel(false)`, `removeListener(...)` và `tryFailure(...)` khác nhau ở điểm nào?
5. Sau reconnect, vì sao callback có request ID hợp lệ vẫn phải kiểm tra channel/epoch?
6. Nếu một tác vụ async dùng `ByteBuf.retain()` chưa kết thúc khi channel đóng, ai chịu trách nhiệm gọi `release()`?

**Điểm cốt lõi:** Một phiên Netty chỉ thực sự được dọn sạch khi ứng dụng xử lý cả **timer, pending request, listener, callback đến muộn và quyền sở hữu bộ nhớ**. Hãy gắn tài nguyên với đúng phiên, cleanup một lần trên executor phù hợp và dùng danh tính channel/epoch để ngăn công việc của phiên cũ ảnh hưởng đến quá trình phục hồi kết nối.
