# Dọn yêu cầu đang chờ khi Channel bị đóng

## 1. Tại sao đóng TCP Channel chưa đủ để kết thúc request?

Một TCP client Netty có thể gửi nhiều request trên cùng một kết nối rồi nhận response bất đồng bộ. Để trả kết quả cho đúng caller, nó thường giữ một bảng các yêu cầu đang chờ (*pending requests*):

~~~text
TCP client Channel
    |
    +-- pending[101] -> Promise A
    +-- pending[102] -> Promise B
    +-- pending[103] -> Promise C
    |
    +-- outbound writes
    +-- response decoder
    +-- EventLoop
~~~

Giả sử server đã phản hồi request 101, sau đó TCP connection bị reset khi 102 và 103 vẫn chờ. Nếu code chỉ đóng socket:

- Hai Promise còn lại có thể chờ mãi, dù không còn cách nhận response từ kết nối cũ.
- Map giữ callback, timer, request metadata và có thể cả retained `ByteBuf`.
- Timer và write callback đến muộn có thể cố kết thúc một request đã hủy.
- Client reconnect nhưng vô tình dùng lại request ID, làm callback của phiên cũ ảnh hưởng phiên mới.
- Direct memory hoặc số pending requests có thể tăng dần qua nhiều lần disconnect.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chủ đề này nằm ở chương **TCP client**, kết nối các kiến thức `Bootstrap`, `Channel`, `EventLoop`, pipeline, codec/framing, `Future`/`Promise`, reference counting, backpressure và TLS.

**Nguyên tắc chính:** khi Channel đóng hoặc không còn khả năng nhận response, tất cả yêu cầu đang chờ gắn với Channel đó phải được kết thúc có kiểm soát. Code sở hữu registry phải xóa entry, hủy timer, hoàn tất Promise và giải phóng đúng tài nguyên thuộc sở hữu ứng dụng.

Điều này khác với việc Netty tự hoàn tất `ChannelFuture` của một lần write. `Promise<Reply>` do ứng dụng tạo để **chờ server phản hồi** không tự thất bại chỉ vì socket đã đóng.

## 2. Ba Future khác nhau thường bị nhầm

| Future | Đại diện cho | Khi nào hoàn tất? |
| --- | --- | --- |
| `connectFuture` | Kết quả thiết lập TCP connection | Connect thành công hoặc thất bại |
| `writeFuture` | Kết quả thao tác outbound write | Netty xử lý write thành công hoặc thất bại |
| `requestPromise` | Kết quả nghiệp vụ ứng với request ID | Nhận reply, timeout, caller cancel hoặc lỗi như channel close |

~~~text
connect()
   |
   +--> connectFuture SUCCESS
             |
             v
         write(request #7)
             |
             +--> writeFuture SUCCESS  (chưa phải reply)
                         |
                         v
              chờ reply có requestId=7
                         |
                   +-----+------+
                   |            |
                 reply        channel close
                   |            |
                   v            v
             Promise success  Promise failure
~~~

Write thành công không chứng minh server đã thực hiện nghiệp vụ. Ngược lại, write thất bại hoặc channel đóng cũng **không nhất thiết** chứng minh server chưa thực hiện side effect: kết nối có thể mất sau khi server xử lý nhưng trước khi client nhận được response.

### Một số tín hiệu lifecycle quan trọng

- `channelActive()`: transport channel được kích hoạt.
- `channelInactive()`: channel không còn active; thường là điểm chính để dọn pending per-channel.
- `handlerRemoved()`: handler bị tháo trong khi có thể còn pending.
- `exceptionCaught()`: lỗi pipeline, có thể khởi phát đóng và fail request.
- `channel.closeFuture()`: thành phần ngoài pipeline theo dõi khi channel đóng.
- `SslHandler.handshakeFuture()`: kết quả TLS handshake, không đồng nghĩa reply nghiệp vụ.

Không xây nhiều đường cleanup độc lập và không phối hợp tại cả `exceptionCaught()`, `channelInactive()` và `closeFuture()`. Các event này có thể cùng xuất hiện cho một sự cố.

## 3. Mô hình vòng đời của một Pending request

~~~text
NEW
 |
 v
REGISTERED --> SENT/WAITING ---------> SUCCEEDED
   |              |
   |              +-- timeout --------> TIMED_OUT
   |              +-- caller cancel --> CANCELLED
   |              +-- write failure -> FAILED
   |              +-- channel close -> FAILED_CLOSED
   |
   +-- cannot write/register -------> FAILED

Mỗi trạng thái kết thúc phải:
  remove đúng pending entry
  cancel timeout
  release reference do entry sở hữu (nếu có)
  complete Promise hoặc giữ trạng thái canceled của caller
~~~

Một Pending thường chứa:

| Trường | Vai trò | Cleanup |
| --- | --- | --- |
| `requestId` | Ghép reply với caller | Xóa key khỏi registry |
| `Promise<Reply>` | Kết quả cuối cho caller | Success, failure hoặc cancel |
| Scheduled timeout | Giới hạn thời gian chờ | `cancel(false)` |
| Metadata | Operation, deadline, trace | Bỏ tham chiếu khi kết thúc |
| Retained `ByteBuf` (nếu có) | Payload riêng để retry hoặc xử lý | `release()` một lần cho reference do Pending sở hữu |
| Token/generation | Chống callback cũ làm ảnh hưởng request mới | Kiểm tra identity trước cleanup |

### Sáu bất biến cần giữ

1. Mỗi request ID chỉ có **một Pending hiện hành** trong scope của một connection.
2. **Chỉ một nhánh hoàn tất thắng**: reply, timeout, cancellation, write failure hoặc close.
3. Xóa Pending khỏi map **trước** khi kích hoạt các listener của Promise.
4. Hủy timer khi kết thúc để không giữ request và tránh callback không cần thiết.
5. Mỗi retained reference của Pending phải được release **đúng một lần**, không release thay reference của outbound pipeline hoặc worker.
6. Sau khi client bắt đầu đóng, không tiếp nhận request mới vào registry thuộc Channel cũ.

Nếu handler nhận reply sau timeout, `pending.get(requestId)` đã không còn entry; reply phải được bỏ hoặc ghi metric, không thể hoàn tất một Promise khác.

## 4. Per-channel registry và EventLoop confinement

Mô hình đơn giản và dễ chứng minh là mỗi TCP client Channel có một Pending handler riêng và mọi thay đổi map diễn ra trên **EventLoop sở hữu Channel đó**:

~~~java
private final Map<Long, Pending> pending = new HashMap<>();
~~~

Khi caller ở thread khác muốn gửi request, nó schedule một task về `channel.eventLoop()` hoặc `ctx.executor()`. Tương tự, timeout task, write failure listener và response handler đều thay đổi map theo thứ tự của executor đó.

Điều này tránh việc phối hợp một tập các thao tác phức tạp trên `ConcurrentHashMap`. Một map thread-safe không tự bảo đảm cả chuỗi “tìm entry → xóa → cancel timer → release → complete Promise” là nguyên tử.

### Vì sao so sánh cả identity của Pending?

Chỉ tra theo ID có thể không đủ nếu ID được tái sử dụng hoặc callback giữ lại ID từ lần trước:

~~~text
Old request id=5 ---- timeout callback còn xếp hàng
            |
            +-- old request complete, remove
            |
New request id=5 ---- add vào map
            |
Old timeout chạy ---- nếu chỉ remove(5): xóa nhầm NEW request!
~~~

Một cách phòng vệ:

~~~java
if (pending.get(operation.id) != operation) {
    return; // Đây không còn là request hiện hành.
}
pending.remove(operation.id);
~~~

Ví dụ chính sẽ không tái dùng ID trong cùng một connection; identity guard vẫn làm các nhánh đua nhau hoàn tất dễ kiểm soát hơn. Khi reconnect, tạo registry/handler mới và coi connection generation là một phần định danh logic.

## 5. Pipeline TCP client: frame, reply DTO và handler Pending

Giả sử giao thức demo dùng:

~~~text
+----------------------+----------------------+----------------+
| length: 4 bytes      | requestId: 8 bytes   | UTF-8 body     |
+----------------------+----------------------+----------------+

length = 8 + số byte UTF-8
byte order = big-endian
body tối đa 4096 bytes
frame tối đa 4108 bytes
~~~

Dữ liệu TCP có thể phân mảnh hoặc gộp nhiều frame, nên phải decode framing trước khi ghép response vào Pending map.

~~~text
TCP inbound
  -> LengthFieldBasedFrameDecoder
  -> ReplyDecoder (ByteBuf frame -> ReplyPacket)
  -> PendingTcpClientHandler (requestId -> Promise)

TCP outbound
  <- RequestEncoder (RequestPacket -> ByteBuf)
  <- PendingTcpClientHandler.send()
~~~

Đừng dùng một lần `channelRead()` tương đương một reply; TCP chỉ cung cấp byte stream. `LengthFieldBasedFrameDecoder` đảm bảo handler sau nhận frame hoàn chỉnh.

### Hai DTO bất biến đơn giản

~~~java
final class RequestPacket {
    final long id;
    final String body;

    RequestPacket(long id, String body) {
        this.id = id;
        this.body = body;
    }
}

final class ReplyPacket {
    final long id;
    final String body;

    ReplyPacket(long id, String body) {
        this.id = id;
        this.body = body;
    }
}
~~~

Đây là DTO Java thường, không reference-counted. Việc copy dữ liệu vào String giúp Future phía caller không cần giữ pooled ByteBuf của decoder.

## 6. Codec ví dụ cho Netty 4.x

### RequestEncoder: ghi length, ID rồi payload

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import java.nio.charset.StandardCharsets;

final class RequestEncoder extends MessageToByteEncoder<RequestPacket> {
    static final int MAX_BODY_BYTES = 4096;

    @Override
    protected void encode(
            ChannelHandlerContext ctx, RequestPacket msg, ByteBuf out) {

        byte[] bytes = msg.body.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_BODY_BYTES) {
            throw new EncoderException("Request body too large");
        }

        out.writeInt(Long.BYTES + bytes.length);
        out.writeLong(msg.id);
        out.writeBytes(bytes);
    }
}
~~~

### ReplyDecoder: chuyển một ByteBuf frame thành ReplyPacket

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.nio.charset.StandardCharsets;
import java.util.List;

final class ReplyDecoder extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {

        if (frame.readableBytes() < Long.BYTES) {
            throw new CorruptedFrameException("Missing requestId");
        }

        long id = frame.readLong();
        if (id <= 0) {
            throw new CorruptedFrameException("Invalid requestId");
        }

        String body = frame.toString(
            frame.readerIndex(), frame.readableBytes(),
            StandardCharsets.UTF_8);
        out.add(new ReplyPacket(id, body));
        // MessageToMessageDecoder auto-release input ByteBuf.
    }
}
~~~

`ReplyDecoder` copy dữ liệu sang String, nhờ vậy không chuyển ownership ByteBuf sang tầng caller. Nếu một decoder phát `ByteBufHolder` hoặc retained slice thay vì DTO, Pending handler phải có hợp đồng rõ để release khi response không còn người nhận.

**Phạm vi ví dụ:** đây là protocol học tập, không bao gồm authentication, checksum, message type, version negotiation hay retry. Những yếu tố đó phải được thêm theo giao thức ứng dụng thực tế.

## 7. PendingTcpClientHandler: triển khai một registry per-channel

Đây là đoạn code trung tâm của bài. Handler nhận `ReplyPacket` đã decode, đăng ký mỗi outbound request vào Map, theo dõi timeout và fail tất cả khi Channel không còn active. API `send()` có thể được caller gọi từ thread ngoài EventLoop: code sẽ schedule thao tác thay đổi map và write về executor của Channel.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;

import java.nio.channels.ClosedChannelException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingTcpClientHandler
        extends SimpleChannelInboundHandler<ReplyPacket> {

    private static final class Pending {
        final long id;
        final Promise<ReplyPacket> result;
        ScheduledFuture<?> timer;

        Pending(long id, Promise<ReplyPacket> result) {
            this.id = id;
            this.result = result;
        }

        void cancelTimer() {
            if (timer != null) {
                timer.cancel(false);
                timer = null;
            }
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final int maxInflight;
    private volatile ChannelHandlerContext context;

    // Chỉ các task trên channel EventLoop được sửa các field này.
    private long nextId;
    private boolean stopped;

    public PendingTcpClientHandler(int maxInflight) {
        if (maxInflight <= 0) {
            throw new IllegalArgumentException("maxInflight must be > 0");
        }
        this.maxInflight = maxInflight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    /**
     * Trả Netty Future của response, KHÔNG trả ChannelFuture của write.
     * Caller không được sync()/await() trên I/O EventLoop.
     */
    public Future<ReplyPacket> send(String body, long timeoutMillis) {
        ChannelHandlerContext ctx = context;
        if (ctx == null) {
            throw new IllegalStateException("Handler not installed");
        }

        Promise<ReplyPacket> completion = ctx.executor().newPromise();
        if (body == null || timeoutMillis <= 0) {
            completion.tryFailure(new IllegalArgumentException(
                "body must be non-null; timeout must be positive"));
            return completion;
        }

        Runnable task =
            () -> registerAndWrite(ctx, body, timeoutMillis, completion);

        if (ctx.executor().inEventLoop()) {
            task.run();
        } else {
            try {
                ctx.executor().execute(task);
            } catch (RejectedExecutionException stoppedExecutor) {
                // Chưa register Pending và chưa tạo outbound ByteBuf.
                completion.tryFailure(stoppedExecutor);
            }
        }

        return completion;
    }

    private void registerAndWrite(
            ChannelHandlerContext ctx,
            String body,
            long timeoutMillis,
            Promise<ReplyPacket> completion) {

        // Caller có thể cancel khi task còn nằm trong EventLoop queue.
        if (completion.isDone()) {
            return;
        }

        if (stopped || context != ctx || !ctx.channel().isActive()) {
            completion.tryFailure(new ClosedChannelException());
            return;
        }

        if (pending.size() >= maxInflight) {
            completion.tryFailure(
                new RejectedExecutionException("In-flight limit reached"));
            return;
        }

        if (nextId == Long.MAX_VALUE) {
            completion.tryFailure(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        Pending operation = new Pending(++nextId, completion);
        pending.put(operation.id, operation);

        try {
            operation.timer = ctx.executor().schedule(
                () -> failIfCurrent(operation,
                    new TimeoutException("Request " + operation.id +
                        " timed out")),
                timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException stoppedExecutor) {
            failIfCurrent(operation, stoppedExecutor);
            return;
        }

        // Caller hủy Promise: dọn entry/timer trong cùng EventLoop.
        completion.addListener(future -> {
            if (!future.isCancelled()) {
                return;
            }

            if (ctx.executor().inEventLoop()) {
                removeIfCurrent(operation);
            } else {
                try {
                    ctx.executor().execute(
                        () -> removeIfCurrent(operation));
                } catch (RejectedExecutionException ignored) {
                    // Close/handlerRemoved là fallback cleanup;
                    // khi shutdown hãy close Channel trước executor.
                }
            }
        });

        // Cancel có thể xảy ra giữa registration và thao tác write.
        if (completion.isDone()) {
            removeIfCurrent(operation);
            return;
        }

        try {
            ChannelFuture writeFuture = ctx.writeAndFlush(
                new RequestPacket(operation.id, body));

            writeFuture.addListener(future -> {
                if (future.isSuccess()) {
                    return; // Write OK nhưng vẫn đang chờ reply.
                }

                Throwable cause = future.cause();
                if (cause == null) {
                    cause = new IllegalStateException("Write failed");
                }
                final Throwable failure = cause;

                if (ctx.executor().inEventLoop()) {
                    failIfCurrent(operation, failure);
                } else {
                    try {
                        ctx.executor().execute(
                            () -> failIfCurrent(operation, failure));
                    } catch (RejectedExecutionException ignored) {
                        // Shutdown/close path sẽ dọn registry.
                    }
                }
            });
        } catch (RuntimeException writeError) {
            // RequestPacket là DTO thường, không giữ ByteBuf riêng.
            failIfCurrent(operation, writeError);
        }
    }

    // Chỉ chạy trên EventLoop.
    private void removeIfCurrent(Pending operation) {
        if (pending.get(operation.id) != operation) {
            return;
        }

        pending.remove(operation.id);
        operation.cancelTimer();
    }

    // Chỉ chạy trên EventLoop.
    private void failIfCurrent(Pending operation, Throwable cause) {
        if (pending.get(operation.id) != operation) {
            return;
        }

        removeIfCurrent(operation);
        operation.result.tryFailure(cause);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ReplyPacket reply) {

        Pending operation = pending.remove(reply.id);
        if (operation == null) {
            // Reply muộn, trùng, không có request chờ hay ID sai.
            // Ghi metric và bỏ qua, không kết thúc Promise khác.
            return;
        }

        operation.cancelTimer();
        operation.result.trySuccess(reply);
    }

    private void failAll(Throwable cause) {
        stopped = true;

        // Clear trước khi kích hoạt listener của bất kỳ Promise nào.
        List<Pending> snapshot = new ArrayList<>(pending.values());
        pending.clear();

        for (Pending operation : snapshot) {
            operation.cancelTimer();
            operation.result.tryFailure(cause);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        failAll(new ClosedChannelException());
        context = null;
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    // Chỉ gọi trên EventLoop, hoặc từ test không có I/O chạy song song.
    public int pendingCount() {
        return pending.size();
    }
}
~~~

### Đọc logic của handler

| Method | Đường đi | Tác dụng |
| --- | --- | --- |
| `send()` | API của caller | Tạo Promise và đưa việc register sang EventLoop |
| `registerAndWrite()` | EventLoop | Kiểm tra quota/active, cấp ID, đăng ký, timer rồi write |
| `channelRead0()` | Response inbound | Xóa Pending, hủy timer, complete success |
| `failIfCurrent()` | Timeout hoặc write failure | Kết thúc đúng entry nếu còn hiện hành |
| `removeIfCurrent()` | Caller cancellation | Xóa entry và timer, không ghi đè trạng thái canceled |
| `failAll()` | Channel close, fatal error, handler removal | Clear registry; fail mọi request chưa hoàn tất |
| `channelInactive()` | TCP Channel không active | Fail-all, rồi forward lifecycle |
| `handlerRemoved()` | Pipeline thay/gỡ handler | Dọn Pending dù Channel chưa đóng |

**Phạm vi thread:** các method thay đổi map phải chạy trên executor của Channel. `context` được khai báo volatile để API của caller từ thread khác có thể nhìn thấy context đã được gắn; nó **không** biến Map thành cấu trúc concurrent.

**Phạm vi ownership:** code dùng `RequestPacket` và `ReplyPacket` là DTO bất biến theo quy ước nên không cần release trong Pending. Nếu sửa API để giữ `ByteBuf`/holder, phải thêm cleanup reference riêng vào mỗi đường kết thúc.

## 8. Tại sao clear map trước khi fail Promise?

Một đoạn cleanup sai thứ tự có thể gây reentrancy:

~~~java
// Không nên: Promise listener có thể truy cập registry
// khi entry cũ vẫn còn trong map.
for (Pending operation : pending.values()) {
    operation.result.tryFailure(new ClosedChannelException());
}
pending.clear();
~~~

Mẫu an toàn hơn:

~~~java
List<Pending> snapshot = new ArrayList<>(pending.values());
pending.clear();

for (Pending operation : snapshot) {
    operation.cancelTimer();
    operation.result.tryFailure(new ClosedChannelException());
}
~~~

Giả sử listener của Promise A chạy ngay và query `pendingCount()`, nó sẽ thấy map đã rỗng. Nếu listener cố gửi request mới trên Channel đã đóng, `stopped` hoặc `isActive()` ngăn đăng ký.

### Dọn lặp phải an toàn

Một lỗi có thể tạo chuỗi:

~~~text
exceptionCaught()
   -> failAll(error)
   -> ctx.close()
   -> channelInactive()
   -> failAll(ClosedChannelException)
   -> handlerRemoved()
   -> failAll(ClosedChannelException)
~~~

Nhờ snapshot và `pending.clear()` ngay từ lần đầu, những lần sau không còn Pending để fail lại. `tryFailure()` cũng tránh ném exception nếu Promise đã completed/canceled. Nhưng nó không thay thế việc dọn timer và reference đúng owner.

Nếu mỗi Pending có retained ByteBuf, hãy tập trung cleanup trong một method được gọi **chỉ khi entry đã bị xóa khỏi registry**. Đừng release buffer trực tiếp ở cả `exceptionCaught()` và `channelInactive()` theo hai đường không phối hợp.

## 9. Race: response, timeout, cancel và close cùng đến

Vì các thay đổi Pending được serialize trên EventLoop, hành vi sẽ phụ thuộc task nào được xử lý trước.

~~~text
EventLoop queue: [reply #17] [channelInactive] [timeout #17]

Reply #17:
  pending.remove(17) -> promise.trySuccess(reply)
channelInactive:
  failAll() -> chỉ fail các entry còn lại
Timeout #17:
  pending.get(17) == null -> bỏ qua
~~~

Hoặc:

~~~text
EventLoop queue: [channelInactive] [reply #17] [timeout #17]

channelInactive:
  pending.clear(); promise.tryFailure(ClosedChannelException)
Reply #17:
  không có pending -> bỏ qua
Timeout #17:
  identity guard không khớp -> bỏ qua
~~~

Lưu ý `Promise.cancel(false)` có thể được gọi từ thread khác và khiến Future hoàn tất ở thời điểm bất kỳ. Listener cancellation chỉ schedule dọn map lên EventLoop; mọi nhánh còn lại phải dùng `trySuccess()`/`tryFailure()` và chấp nhận có thể trả false nếu caller đã cancel.

### Cancellation không có nghĩa server đã hủy

~~~java
Future<ReplyPacket> result = clientHandler.send("charge", 5000);
result.cancel(false);
~~~

Local Future trở thành canceled. Nếu request đã ra socket, server vẫn có thể xử lý lệnh `charge`. Muốn yêu cầu server dừng, protocol cần message riêng như `CANCEL(requestId)`; ngay cả vậy, cancellation vẫn có thể đến sau khi server hoàn thành.

Do đó đừng tự suy ra rằng request chưa gây side effect chỉ vì client đã cancel hoặc kết nối đã ngắt.

## 10. Write failure không phải response failure của toàn bộ connection

Nếu outbound write không thực hiện được, Netty hoàn tất `ChannelFuture` của thao tác ghi đó với lỗi. Pending handler phải fail **đúng** request tương ứng:

~~~java
ChannelFuture write = ctx.writeAndFlush(
    new RequestPacket(operation.id, body));

write.addListener(f -> {
    if (!f.isSuccess()) {
        failIfCurrent(operation, f.cause());
    }
});
~~~

Trong ví dụ toàn diện, listener đưa việc cập nhật registry về EventLoop khi cần. Lỗi write có thể do encoder từ chối payload, Channel đã đóng, transport lỗi hoặc một outbound handler từ chối message.

**Write thành công không được complete request Promise success.** Client vẫn phải chờ response ứng dụng hoặc deadline. Nếu chỉ `ChannelFuture.isSuccess()` đã được coi là request success thì một packet được chấp nhận để ghi nhưng server chưa hề trả lời cũng được báo thành công sai.

### Một write fail có luôn đồng nghĩa server chưa làm việc?

Không. TCP không cung cấp một cơ chế xác nhận rằng server đã **thực hiện side effect nghiệp vụ**. Một packet có thể được server nhận và xử lý trước khi client phát hiện connection reset.

Vì thế, lỗi `ClosedChannelException` hay `IOException` **không tự cho phép retry không giới hạn**. Với các operation không idempotent (tạo đơn, trừ tiền, ghi audit), cần idempotency key và policy chống thực hiện trùng ở server.

### Nếu outbound handler tự drop message

Một `ChannelOutboundHandlerAdapter.write(...)` khi quyết định bỏ message phải hoàn tất `ChannelPromise` bằng failure và release message nếu message reference-counted mà handler đã nhận ownership:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {
    if (overloaded()) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new RejectedExecutionException("Client outbound overloaded"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

Các thành phần `overloaded()` và admission policy do ứng dụng định nghĩa. Nếu drop mà không fail promise, pending handler có thể không biết write thất bại.

## 11. Pending giữ ByteBuf: phải dọn đúng reference mình sở hữu

Trong ví dụ chính, Pending chỉ giữ Promise, ID và timer. Với binary protocol, registry có thể giữ payload để retry hoặc tái mã hóa. Khi đó cần tách hai quyền sở hữu:

~~~text
              request ByteBuf được tạo
                      |
            +---------+---------+
            |                   |
  outbound pipeline        pending registry
   sở hữu ref ghi         sở hữu ref được retain/copy
            |                   |
 Netty/handler release   response / failure / timeout / cancel / close
                                |
                           release owned ref
~~~

**Tuyệt đối không release lại ByteBuf gốc đã bàn giao cho `ctx.writeAndFlush()`** chỉ vì request Promise thất bại. Pipeline quản lý outbound message đã nhận. Nếu Pending muốn giữ dữ liệu riêng, phải acquire reference riêng trước khi chuyển quyền outbound.

### Ví dụ class Pending có retained snapshot

~~~java
final class PendingBinary {
    final Promise<ReplyPacket> result;
    final ByteBuf savedPayload;
    ScheduledFuture<?> timeout;

    PendingBinary(Promise<ReplyPacket> result, ByteBuf original) {
        this.result = result;
        // Tạo thêm một reference cho registry.
        this.savedPayload = original.retainedDuplicate();
    }

    void cleanupOwnedResources() {
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
        savedPayload.release();
    }
}
~~~

Đây là **khung ownership**, không phải replacement trực tiếp cho ví dụ handler. Chỉ gọi `cleanupOwnedResources()` đúng một lần sau khi entry đã bị lấy khỏi map. `retainedDuplicate()` chia sẻ backing storage với original; không sửa dữ liệu dùng chung sau khi chuyển sang outbound pipeline. Nếu có race đọc/ghi ở nhiều thread, cân nhắc copy thành DTO bất biến.

### Nếu Future trả trực tiếp ByteBuf

Giả sử inbound decoder phát retained `ByteBuf` cho `SimpleChannelInboundHandler<ByteBuf>`. Lớp này mặc định auto-release input sau callback. Không được làm:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf response) {
    operation.result.trySuccess(response); // SAI nếu không retain/copy.
    // Callback kết thúc, framework auto-release response.
}
~~~

Nếu caller cần dùng response sau callback, nó phải nhận reference hợp lệ riêng hoặc bản copy; sau đó API phải quy định **caller chịu trách nhiệm release**. Với payload nhỏ, chuyển thành DTO/String độc lập như `ReplyPacket` thường giúp tránh lỗi.

### Worker đã sở hữu reference riêng

Nếu dữ liệu được `retain()` cho worker xử lý bất đồng bộ, việc Channel đóng không tự dừng worker. Worker phải release reference của chính nó trong `finally`. Handler cleanup không được release **reference cuối mà worker đang dùng** nếu chưa có hợp đồng ownership/đồng bộ phù hợp.

## 12. Timeout và callback đến muộn

Per-request timeout xử lý tình huống server im lặng nhưng TCP socket vẫn active. Một deadline cần được đặt ngay sau khi Pending đăng ký.

~~~java
operation.timer = ctx.executor().schedule(
    () -> failIfCurrent(
        operation,
        new TimeoutException("Response deadline exceeded")),
    timeoutMillis,
    TimeUnit.MILLISECONDS);
~~~

Nếu response đến trước deadline, Pending bị xóa và timer bị cancel. Nếu timeout đến trước response, Promise fail, registry xóa entry, và response đến muộn bị bỏ qua.

Không giữ operation trong `Map` đến hết hạn timeout nếu caller đã cancel; như vậy các Future canceled vẫn chiếm quota và giữ tài nguyên. Listener cancellation phải remove entry ngay khi EventLoop xử lý sự kiện hủy.

### Vì sao timer.cancel(false) không giải quyết mọi race?

`cancel(false)` yêu cầu hủy timer nếu nó còn có thể bị hủy. Một timeout callback có thể đã được xếp hàng hoặc đang chạy. Vì vậy callback **vẫn cần identity guard**; không dùng cancel timer làm bằng chứng duy nhất rằng cleanup sẽ không xảy ra lần nữa.

### Per-request deadline khác reader idle timeout

- **Request deadline:** yêu cầu cụ thể chưa có response trong thời gian cho phép.
- **Reader idle:** channel không có inbound bytes trong khoảng cấu hình.
- **Connect timeout:** chưa kết nối được đến server.
- **TLS handshake timeout:** TLS chưa hoàn thành.
- **Application session timeout:** phiên đã mở nhưng không còn hợp lệ.

Một channel vẫn nhận heartbeat đều đặn nhưng request nghiệp vụ vẫn có thể chờ quá deadline. Do đó không nên thay request timeout bằng `IdleStateHandler`.

## 13. Reconnect: không chuyển Pending của Channel cũ sang Channel mới

Khi TCP connection mất, connection manager có thể mở Channel mới. Mỗi Channel mới phải có Pending registry và handler riêng:

~~~text
Generation 1
  Channel A
  pending {id=1, id=2, id=3}
        |
        +-- channelInactive() -> fail 1,2,3
        |
        v
Generation 2
  Channel B
  pending {id=1, id=2,...}  // registry MỚI
~~~

Việc trùng request ID giữa hai Channel không nhất thiết sai khi ID có scope per-connection. Điều nguy hiểm là giữ callback cũ của Channel A rồi dùng nó để tra map của Channel B.

### Phân biệt ba loại định danh

| Định danh | Dùng để |
| --- | --- |
| `requestId` | Ghép một response với request trong một protocol session |
| Connection generation/epoch | Phân biệt vòng đời của các Channel |
| Idempotency key | Giảm rủi ro thực hiện side effect hai lần qua retry/reconnect |

Tầng retry có thể tạo request mới trên Channel B, nhưng phải làm theo quyết định nghiệp vụ: có được retry không, retry bao nhiêu lần, deadline tổng bao lâu, và server có hỗ trợ deduplication không.

**Không tự retry mọi Pending vừa fail vì closed channel.** Nếu server đã thực hiện operation nhưng reply mất trên mạng, retry không có idempotency key có thể tạo side effect trùng.

### Callback từ phiên cũ

Một tác vụ backend, timer hoặc write listener của Channel A có thể trả về sau khi B đã active. Nó chỉ được thao tác với owner/token của A và không được publish kết quả vào pending registry của B trừ khi tầng retry đã thiết lập một quan hệ mới có kiểm soát.

Nếu dùng global map thay vì per-channel handler, key ít nhất phải phân biệt connection generation và request ID, đồng thời dọn entry của generation cũ khi close.

## 14. Backpressure: dọn khi close không thay cho giới hạn khi đang mở

Ngay cả khi tất cả Pending đều được cleanup đúng lúc, server chậm có thể làm số yêu cầu chờ tăng quá lớn:

~~~text
1000 requests/giây
  x 10 giây backend không phản hồi
  = khoảng 10.000 Pending đang tồn tại
~~~

Mỗi Pending có Promise, timer, metadata và có thể payload. Bộ nhớ có thể tăng mạnh dù không có leak sau khi close.

Cần đặt **ít nhất hai loại giới hạn**:

| Giới hạn | Bảo vệ |
| --- | --- |
| `maxInflight` | Số request đang chờ response và Promise/timer/metadata |
| `Channel.isWritable()`, write watermarks | Lượng dữ liệu outbound đang chờ ghi trên Channel |

`isWritable()` là tín hiệu về outbound buffer, không phản ánh đầy đủ số request backend chưa hoàn tất. Có thể outbound queue rỗng nhưng pending map vẫn đầy vì server đã nhận toàn bộ request và đang xử lý chậm.

Một policy fail-fast:

~~~java
if (pending.size() >= maxInflight) {
    completion.tryFailure(
        new RejectedExecutionException("Too many in-flight requests"));
    return;
}

if (!ctx.channel().isWritable()) {
    completion.tryFailure(
        new RejectedExecutionException("Outbound not writable"));
    return;
}
~~~

Thêm kiểm tra `isWritable()` trước điểm register/write nếu ứng dụng muốn áp dụng fail-fast; code ví dụ chính minh họa giới hạn pending, còn kiểm tra writability là một policy mở rộng.

### Queue đang chờ connect nằm ở đâu?

Nếu caller có thể gửi request khi chưa READY, connection manager có thể giữ một bounded queue chờ connect. Queue này **không nằm trong pending map của handler**, vì chưa có Channel để gửi.

Khi connect fail, shutdown hoặc client bị vô hiệu hóa, connection manager cũng phải fail/cancel mọi Future trong waiting queue, hủy timer và release payload mà queue sở hữu.

Không có một callback `channelInactive()` nào có thể tự khám phá mọi queue do các tầng khác tạo ra.

## 15. Không chặn EventLoop trong cleanup

Những cách làm sau là sai khi chạy trên I/O EventLoop:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx)
        throws Exception {
    for (Pending p : pending.values()) {
        p.result.awaitUninterruptibly(); // SAI: chờ kết quả không thể tới.
    }
    super.channelInactive(ctx);
}
~~~

Kết nối đã đóng, nên chờ reply trong chính callback đóng Channel có thể khiến EventLoop treo. Nhiều connection khác được EventLoop đó quản lý cũng sẽ bị ảnh hưởng.

Cách đúng là **complete failure** nhanh:

~~~java
List<Pending> snapshot = new ArrayList<>(pending.values());
pending.clear();

for (Pending p : snapshot) {
    p.cancelTimer();
    p.result.tryFailure(new ClosedChannelException());
}
~~~

Một listener của Future cũng không nên làm JDBC, HTTP blocking, file I/O hoặc xử lý CPU nặng ngay trên EventLoop. Hãy chuyển phần việc nặng sang bounded worker executor; khi executor từ chối task, phải dọn resource do caller còn sở hữu.

### Cleanup hàng loạt có thể tốn thời gian

Nếu một Channel có hàng trăm nghìn Pending, việc tạo snapshot và fail tất cả trên EventLoop vẫn gây lag. Đó là thêm một lý do để có `maxInflight` hữu hạn, hạn mức payload và deadline. Nếu cần thiết kế batching cleanup, phải bảo đảm Channel đã stopped, không cho register mới và có owner rõ cho phần Pending chưa được fail.

## 16. Half-close, TLS và lỗi transport không phát hiện tức thì

### TCP half-close

TCP có thể đóng riêng chiều gửi hoặc chiều nhận. Nếu cấu hình cho phép half-closure, việc peer đóng chiều gửi có thể khiến client không thể nhận reply mới dù Channel chưa hoàn toàn inactive.

Tùy giao thức, client có thể xử lý `ChannelInputShutdownEvent` để fail các Pending ngay khi chiều đọc bị đóng, thay vì đợi `channelInactive()`. Nếu giao thức có semantics đặc biệt cho half-close, phải định nghĩa rõ request nào vẫn có thể hoàn tất.

### TLS

Với TLS, `SslHandler.handshakeFuture()` cần hoàn tất và xác minh peer trước khi client gửi message nhạy cảm. TCP `channelActive()` chưa đồng nghĩa TLS và application protocol sẵn sàng.

Nếu handshake fail, đóng Channel và dọn cả pending map lẫn waiting queue ngoài handler. Khi TLS bị đóng trong lúc đang chờ response, `SslHandler` không tự fail Promise của application; owner của pending registry vẫn chịu trách nhiệm.

### Mất mạng im lặng

Peer mất điện hoặc mạng mất đường truyền có thể không kích hoạt `channelInactive()` ngay. Vì vậy request deadline vẫn bắt buộc nếu không muốn Future chờ vô hạn. Heartbeat/reader idle và TCP keepalive có thể giúp phát hiện connection chết, nhưng không thay per-request timeout.

## 17. Bootstrap: chỉ tạo request sau khi kết nối sẵn sàng

Một TCP client tạo kết nối bằng `Bootstrap`:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

Bootstrap bootstrap = new Bootstrap()
    .group(clientEventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame", new LengthFieldBasedFrameDecoder(
                    4108, 0, 4, 0, 4))
                .addLast("reply", new ReplyDecoder())
                .addLast("requestEncoder", new RequestEncoder())
                .addLast("pending", new PendingTcpClientHandler(256));
        }
    });

bootstrap.connect(host, port).addListener(future -> {
    if (!future.isSuccess()) {
        // Connection manager xử lý connect failure và backoff.
        recordConnectFailure(future.cause());
    }
});
~~~

`clientEventLoopGroup`, `host`, `port` và `recordConnectFailure()` do ứng dụng cung cấp. Giá trị 4108 là **header length 4 + requestId 8 + payload tối đa 4096**. Decoder strip 4 byte length trước khi đưa phần còn lại tới `ReplyDecoder`.

Thứ tự handler outbound cũng quan trọng: `ctx.writeAndFlush(RequestPacket)` từ Pending handler đi ngược qua RequestEncoder ở phía HEAD, nơi RequestPacket được encode thành ByteBuf.

Connection manager có thể có state:

~~~text
DISCONNECTED -> CONNECTING -> TLS_HANDSHAKING -> READY -> CLOSING
      ^                                                 |
      +-------------------------------------------------+
~~~

Chỉ khi READY mới cho send mới vào Pending. Nếu muốn queue trước READY, đó là bounded waiting queue với owner cleanup và deadline riêng.

**Connect future lỗi chưa chắc có một pending request đã được đăng ký.** Khi connect fail, manager phải fail những Future nằm trong waiting queue; khi Channel đã active rồi sau đó đóng, Pending handler dọn các request đã gửi.

### Graceful shutdown

Trình tự khuyến nghị:

1. Ngừng admission request mới.
2. Nếu có drain policy, chờ request đang chạy trong deadline hữu hạn.
3. Đóng TCP Channel, để `channelInactive()` fail Pending còn lại.
4. Dọn queue chờ connect/retry thuộc connection manager.
5. Shutdown `EventLoopGroup` và worker executors theo thứ tự phù hợp.

~~~java
// Chạy từ thread lifecycle, KHÔNG block trên I/O EventLoop.
channel.close().syncUninterruptibly();
clientEventLoopGroup.shutdownGracefully().syncUninterruptibly();
~~~

Đừng shutdown EventLoopGroup trước khi close Channel rồi hy vọng mọi callback cleanup đều có thể schedule thành công.

## 18. EmbeddedChannel: kiểm tra fail-all khi Channel đóng

`EmbeddedChannel` mô phỏng pipeline trong bộ nhớ. Ta có thể đưa trực tiếp `ReplyPacket` vào handler và đọc các `RequestPacket` outbound mà không cần server/socket thật.

Bộ test sau dùng các lớp DTO và `PendingTcpClientHandler` đã trình bày. Đây là một test dạng chương trình Java; trong dự án có thể chuyển thành JUnit tương ứng.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import java.nio.channels.ClosedChannelException;

public final class PendingClientCloseCheck {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static RequestPacket takeRequest(EmbeddedChannel channel) {
        channel.runPendingTasks();
        RequestPacket outbound = channel.readOutbound();
        check(outbound != null, "Expected outbound request");
        return outbound;
    }

    private static void closeFailsAll() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> first = handler.send("A", 10000);
            Future<ReplyPacket> second = handler.send("B", 10000);

            RequestPacket requestA = takeRequest(channel);
            RequestPacket requestB = takeRequest(channel);
            check(requestA.id != requestB.id, "Duplicate request IDs");
            check(handler.pendingCount() == 2, "Expected two Pending");

            channel.close();
            channel.runPendingTasks();

            check(handler.pendingCount() == 0,
                "Close must clear registry");
            check(first.isDone() && !first.isSuccess(),
                "First request should fail");
            check(second.isDone() && !second.isSuccess(),
                "Second request should fail");
            check(first.cause() instanceof ClosedChannelException,
                "Wrong failure type for first");
            check(second.cause() instanceof ClosedChannelException,
                "Wrong failure type for second");

            // Dọn lặp không tạo Double completion hoặc resource leak.
            channel.close();
            channel.runPendingTasks();
            check(handler.pendingCount() == 0,
                "Cleanup must be idempotent");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void successThenClose() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> first = handler.send("one", 10000);
            Future<ReplyPacket> second = handler.send("two", 10000);

            RequestPacket requestOne = takeRequest(channel);
            takeRequest(channel); // Request thứ hai vẫn chờ reply.

            channel.writeInbound(new ReplyPacket(requestOne.id, "OK"));
            channel.runPendingTasks();

            check(first.isSuccess(), "First request should succeed");
            check(handler.pendingCount() == 1,
                "Only second request should be pending");

            channel.close();
            channel.runPendingTasks();

            check(first.isSuccess(),
                "Close must not overwrite completed success");
            check(second.isDone() && !second.isSuccess(),
                "Second request should fail on close");
            check(handler.pendingCount() == 0,
                "No pending after close");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void cancelThenLateReply() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> result = handler.send("cancel-me", 10000);
            RequestPacket request = takeRequest(channel);

            check(result.cancel(false), "Cancel should succeed");
            channel.runPendingTasks();
            check(handler.pendingCount() == 0,
                "Canceled request still in map");

            // Chỉ mô phỏng callback reply muộn khi Channel còn active.
            channel.writeInbound(new ReplyPacket(request.id, "TOO_LATE"));
            channel.runPendingTasks();

            check(result.isCancelled(),
                "Late reply must not complete canceled Promise");
            check(handler.pendingCount() == 0,
                "Late reply must not resurrect Pending");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        closeFailsAll();
        successThenClose();
        cancelThenLateReply();
        System.out.println("PASS: close / success / cancellation");
    }
}
~~~

### Các bất biến đã kiểm tra

| Trường hợp | Kết quả |
| --- | --- |
| Hai request pending rồi close | Cả hai failed, map rỗng |
| Một response success trước close | Success được giữ, request còn chờ bị fail |
| Cancel rồi response đến muộn | Future vẫn canceled, Pending không được tái tạo |
| Close gọi hai lần | Cleanup idempotent |
| Hai request liên tiếp | Có ID riêng, không hoàn tất nhầm |

Test dùng `RequestPacket` và `ReplyPacket` là DTO thường, nên không phải release những object đó. Nếu thay bằng `ByteBuf` trong test, `EmbeddedChannel.readOutbound()` hoặc `readInbound()` chuyển quyền sở hữu cho test; test phải release buffer đã đọc.

**Giới hạn:** EmbeddedChannel không mô phỏng đầy đủ TCP FIN/RST, điều kiện kernel send buffer, TLS handshake hay mất kết nối không được phát hiện. Cần thêm integration test trên loopback và fault injection.

## 19. Kiểm thử write failure, timeout và handler removal

Một outbound handler giả lập lỗi write có thể được đặt **về phía HEAD** của Pending handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;

final class FailingWriter extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg,
            ChannelPromise promise) {

        // Không forward message: outbound handler tự chịu trách nhiệm.
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IOException("synthetic write failure"));
    }
}
~~~

Với pipeline `new EmbeddedChannel(new FailingWriter(), handler)`, yêu cầu đi từ Pending handler ngược qua FailingWriter. Kiểm tra rằng request Future failed và registry không còn entry, thay vì chờ timeout.

### Các đường bất thường cần phủ

| Tình huống | Kết quả cần chứng minh |
| --- | --- |
| Write failure trước response | Chỉ Pending tương ứng fail, timer được cancel |
| Close trước response | Tất cả Pending chưa xong fail |
| Response trước close | Success không bị ghi đè |
| Timeout trước response | Late reply bị bỏ qua |
| Timeout task chạy sau close | Identity guard ngăn double cleanup |
| Caller cancel trước task register | Không có Pending được thêm sau cancel |
| Caller cancel sau write | Pending bị xóa, không giả định server ngừng xử lý |
| Handler bị remove | Fail-all ngay cả khi Channel còn active |
| exceptionCaught rồi channelInactive | Không fail/release hai lần |
| Reconnect sau close | Registry mới độc lập |
| Worker callback trả về trễ | Không dùng lại Channel cũ |
| Pipeline decoder trả ByteBufHolder | Đảm bảo auto-release hoặc retained view hợp lệ |
| Pending giữ ByteBuf riêng | Release reference của Pending trên mọi nhánh |
| Channel TLS handshake fail | Dọn pending/queue theo owner |
| Quota maxInflight | Fail-fast/queue hữu hạn, không có tăng vô hạn |

Đối với timeout test, nên dùng scheduler/virtual clock hoặc cơ chế chạy scheduled tasks của `EmbeddedChannel` phù hợp phiên bản Netty. Tránh `Thread.sleep()` trong handler hoặc EventLoop để “đợi timeout”. Có thể bổ sung socket integration test gửi nhiều request rồi chủ động đóng peer sau một số response.

## 20. Quan sát và tìm lỗi trong production

Nếu Pending registry không trở về 0 sau mỗi disconnect, cần có số liệu thay vì chỉ nhìn vào memory heap.

| Metric | Điều muốn biết |
| --- | --- |
| `pending_requests` theo Channel | Có request nào còn sót sau close? |
| `pending_age_ms` | Có entry tồn tại quá deadline? |
| Success/failure/timeout/cancel count | Tỉ lệ kết thúc theo nguyên nhân |
| `failed_on_close_total` | Mỗi lần close dọn bao nhiêu request? |
| Late/unknown response count | Có reply đến sau timeout/cancel? |
| Connect failure/reconnect count | Client có flap liên tục? |
| Write failure/encoder error | Outbound lỗi hay transport lỗi? |
| Outbound pending bytes, `isWritable()` | Có backpressure không? |
| EventLoop lag | Có listener/blocking work làm chậm cleanup? |
| Direct memory, leak detector | Có retained buffer nào không được release? |

Không đưa từng request ID, token hoặc payload riêng tư vào metric label có cardinality cao; sử dụng correlation ID có kiểm soát trong trace/log.

### Một quy trình chẩn đoán

1. Bắt đầu từ request Promise nào vẫn chưa hoàn tất sau khi `channelInactive()`.
2. Xác định Pending đó nằm trong map của handler hay queue của connection manager.
3. Tìm mọi chỗ `retain()`, tạo timer, đăng ký callback và điểm bàn giao ownership.
4. Kiểm tra đã cancel timer và xóa map **trước** khi complete Promise chưa.
5. Tìm sự kiện close/exception/handler removal nào đã xảy ra và có cleanup trùng không.
6. Đối chiếu write future, response correlation ID, timeout và connection generation.
7. Dùng `EmbeddedChannel` gây close đúng lúc nhiều Pending đang chờ; thêm test socket thật.
8. Phân biệt direct memory nằm trong pooled allocator để tái sử dụng với reference bị leak.

## 21. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chỉ close Channel, bỏ quên Promise ứng dụng | Caller treo vô hạn | Fail-all Pending trong lifecycle handler |
| Chỉ fail request gần nhất | Các request khác vẫn tồn tại | Snapshot/clear toàn bộ registry |
| Complete request khi writeFuture success | Báo success trước response | Tách write future và reply future |
| Xóa map sau khi gọi Promise listener | Reentrancy thấy state lỗi thời | Clear map trước completion |
| Cleanup ở closeFuture và channelInactive độc lập | Double release hoặc double completion | Một owner cleanup có guard |
| Dùng shared map qua reconnect | Callback cũ làm hỏng request mới | Per-channel handler/generation |
| Timeout chỉ remove theo requestId | Callback cũ xóa entry mới | So sánh Pending identity/token |
| Caller cancel nhưng map vẫn giữ entry | Memory/timer leak | Cancellation listener dọn trên EventLoop |
| Dùng ConcurrentHashMap nhưng không có state machine | Race giữa nhiều bước cleanup | EventLoop confinement hoặc atomic transition thực sự |
| Release lại ByteBuf outbound trong fail-all | Double release/use-after-release | Chỉ release reference do Pending sở hữu |
| Future trả ByteBuf từ autoRelease callback | Caller đọc buffer đã giải phóng | Copy/retain đúng ownership |
| Shutdown EventLoop trước khi close | Task cleanup có thể bị từ chối | Close Channel trước, shutdown sau |
| Nghĩ lỗi disconnect nghĩa server chưa làm việc | Retry side effect trùng | Idempotency key/server deduplication |
| Không đặt timeout | Mất mạng im lặng giữ Promise vô hạn | Deadline cho từng request |
| Không có maxInflight | OOM dù cleanup sau close đúng | Limit request, queue, outbound bytes |
| Chặn EventLoop để await Promise | Deadlock/lag trên nhiều Channel | Async listeners và nonblocking cleanup |

## 22. Bài tập vận dụng

**Tình huống:** TCP client Netty gửi 2.000 request mỗi giây, mỗi request có Promise và deadline 3 giây. Server phản hồi chậm; kết nối bị reset khi còn 800 Pending. Connection manager reconnect và có thể retry một số yêu cầu.

1. **Channel reset có tự fail 800 Promise nghiệp vụ không?** Không. Handler phải fail mọi Pending còn thuộc Channel vừa đóng.
2. **Vì sao pending.clear() cần chạy trước tryFailure()?** Listener của Future có thể truy cập registry hoặc khởi tạo thao tác tiếp theo; cleanup state phải là bước trước.
3. **Một request đã success trước close có bị chuyển sang failed không?** Không. Entry đã rời map và Promise đã hoàn tất.
4. **Timeout đến sau close phải làm gì?** Kiểm tra identity; nếu entry không còn hiện hành, bỏ qua.
5. **Caller cancel từ thread khác có được sửa HashMap trực tiếp không?** Không trong mô hình EventLoop confinement; schedule removal lên EventLoop.
6. **Sau reconnect có nên dùng lại Pending map cũ không?** Không. Tạo registry mới; retry ở tầng trên có policy riêng.
7. **Vì sao không retry mọi request do ClosedChannelException?** Server có thể đã thực hiện side effect nhưng response bị mất.
8. **Write future success có đủ để complete Promise request không?** Không. Phải đợi reply đúng correlation ID.
9. **Pending giữ một retained ByteBuf có phải release lúc close không?** Có, với reference do Pending sở hữu; không release thay pipeline hoặc worker.
10. **Nếu TCP vẫn active nhưng server không trả reply?** Per-request timeout phải kết thúc Pending, không chờ channelInactive.
11. **Nếu outbound buffer rỗng nhưng pending map đầy thì sao?** Server có thể xử lý rất chậm; cần maxInflight riêng.
12. **Reply đến sau khi caller cancel?** Không hoàn tất lại Promise; bỏ và dọn dữ liệu response nếu có reference counting.

### Checklist trước khi dùng TCP client trong production

- [ ] Mỗi Channel/connection generation có Pending registry riêng.
- [ ] Request ID unique trong scope, có deadline và correlation rõ.
- [ ] Đăng ký Pending trước khi write để không bỏ lỡ reply nhanh.
- [ ] Mọi thay đổi Map chạy trên EventLoop hoặc atomic state machine được chứng minh.
- [ ] Write failure fail đúng Pending; write success không phải reply success.
- [ ] Response xóa entry và hủy timer trước khi complete Promise.
- [ ] Caller cancel cũng remove entry và hủy deadline.
- [ ] `channelInactive()` fail-all, clear map và dọn owned buffers.
- [ ] `handlerRemoved()` cũng cleanup nếu handler bị gỡ giữa chừng.
- [ ] Cleanup idempotent khi exception, close và handler removal cùng xảy ra.
- [ ] Timer/callback muộn dùng identity token để không đụng entry mới.
- [ ] ByteBuf outbound và buffer Pending có owner/reference riêng.
- [ ] Connection manager dọn cả queue chờ connect/retry nằm ngoài handler.
- [ ] Có giới hạn in-flight, bounded queue và outbound backpressure.
- [ ] Không blocking I/O EventLoop trong listener hoặc cleanup.
- [ ] Graceful shutdown đóng Channel trước khi dừng EventLoopGroup.
- [ ] Retry có idempotency key và deadline tổng khi nghiệp vụ yêu cầu.
- [ ] Kiểm thử bằng EmbeddedChannel, fault injection và socket/TLS thực.

**Ghi nhớ:** khi **Channel bị đóng**, request đang chờ cần một kết quả cuối, thông thường là `ClosedChannelException` hoặc một lỗi shutdown có ý nghĩa tương đương. Quản lý Pending theo từng TCP Channel, xóa registry và hủy timer trước khi hoàn tất Promise, release đúng reference do ứng dụng nắm giữ và bỏ qua callback đến muộn. Đó là nền tảng để TCP client Netty bất đồng bộ không treo Future, không rò rỉ tài nguyên và không làm nghẽn EventLoop.



