# Giải phóng dữ liệu trên nhánh lỗi, hủy và đóng kết nối

## 1. Vấn đề: đường thành công đúng nhưng đường lỗi vẫn rò rỉ bộ nhớ

Một ứng dụng Netty có thể hoạt động bình thường khi client gửi request hợp lệ, nhưng sau nhiều lần timeout, hủy request hoặc ngắt kết nối đột ngột thì **direct memory** tăng liên tục. Nguyên nhân điển hình là `ByteBuf` đã được giữ bằng `retain()` cho xử lý bất đồng bộ nhưng không được `release()` khi công việc thất bại.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chương **Quản lý tham chiếu** giúp xây client/server bất đồng bộ sử dụng `EventLoop`, `Channel`, pipeline, codec TCP/UDP, TLS và backpressure mà không làm thất thoát tài nguyên. Bài này tập trung vào câu hỏi:

> **Ai phải giải phóng dữ liệu khi một thao tác kết thúc bằng thành công, lỗi, hủy, timeout, đóng kết nối hoặc callback trả về quá muộn?**

Đây không chỉ là vấn đề nhớ gọi `release()`. Cần biết **ai sở hữu reference ở từng thời điểm**, quyền sở hữu đã được chuyển cho handler khác hay chưa, và điều gì xảy ra khi nhiều sự kiện hoàn tất tranh nhau dọn cùng một tài nguyên.

### Các kết quả có thể xảy ra

~~~text
        Channel nhận ByteBuf
                 |
                 v
         Handler kiểm tra
                 |
        +--------+---------+
        |                  |
      Reject              Accept
        |                  |
     Release?           Handoff async
                           |
                  +--------+---------+---------+---------+
                  |        |         |         |         |
               Success   Failure  Timeout   Cancel   Channel close
                  |        |         |         |         |
                  +--------+---------+---------+---------+
                           |
                    Cleanup exactly once
                           |
                    Không giữ ref thừa
~~~

“Exactly once” ở đây nghĩa là **mỗi reference do một chủ sở hữu nắm giữ phải được giải phóng đúng một lần**, không phải toàn hệ thống chỉ được gọi `release()` một lần. Nếu đã có ba reference hợp lệ, có thể cần ba lần release tương ứng.

## 2. Reference counting trong Netty: một mô hình tối thiểu

Nhiều đối tượng chứa dữ liệu của Netty triển khai `ReferenceCounted`, nổi bật là `ByteBuf` và các holder như `DatagramPacket`. Các API chính:

| API | Tác dụng |
| --- | --- |
| `refCnt()` | Xem số reference hiện còn theo mô hình của đối tượng |
| `retain()` | Tăng reference count để giữ quyền sử dụng thêm |
| `retain(n)` | Tăng thêm n reference |
| `release()` | Giảm một reference; có thể giải phóng storage khi về 0 |
| `release(n)` | Giảm n reference |
| `retainedSlice(...)` | Tạo view chia sẻ vùng nhớ kèm reference hợp lệ |
| `retainedDuplicate()` | Tạo view có indices riêng và giữ reference hợp lệ |
| `copy()` | Sao chép dữ liệu thành buffer độc lập |
| `touch(hint)` | Gắn gợi ý phục vụ chẩn đoán resource leak nếu cơ chế theo dõi hỗ trợ |

Một `ByteBuf` mới thường có `refCnt() == 1`. Ví dụ:

~~~java
ByteBuf buf = Unpooled.copiedBuffer(
    "PING", StandardCharsets.UTF_8);

System.out.println(buf.refCnt()); // Thường là 1.

buf.retain();
System.out.println(buf.refCnt()); // 2.

buf.release();
System.out.println(buf.refCnt()); // 1.

buf.release();
System.out.println(buf.refCnt()); // 0: reference cuối đã được giải phóng.
~~~

**Không đọc, ghi hoặc gọi phương thức phụ thuộc nội dung sau khi refcount đã về 0.** Netty có thể ném `IllegalReferenceCountException`; với pooled direct memory, việc dùng vùng nhớ cũ còn có thể tạo lỗi khó chẩn đoán hơn.

### Hai lỗi đối nghịch

- **Leak:** đã nhận thêm reference bằng `retain()`, nhưng một nhánh xử lý không gọi `release()`.
- **Use-after-release/double release:** một bên giải phóng reference đã chuyển cho bên khác, hoặc cố giảm refcount thêm sau khi về 0.

**GC không thay thế hợp đồng ownership.** Một số buffer dùng bộ nhớ direct/pooled do Netty quản lý; chờ Java GC không phải chiến lược giải phóng reference đúng lúc.

### Heap, direct, pooled đều phải tôn trọng ownership

Reference counting không chỉ dành cho `PooledDirectByteBuf`. Một `ByteBuf` unpooled hoặc heap cũng có hợp đồng vòng đời. Không viết logic “chỉ release nếu `isDirect()`” hoặc “chỉ release nếu dùng pooled allocator”.

## 3. Quy tắc bàn giao: tạo, chuyển tiếp, giữ lại và tiêu thụ

Có bốn tình huống cơ bản:

| Tình huống | Chủ sở hữu sau thao tác | Ai release? |
| --- | --- | --- |
| Handler tạo `ByteBuf` mới, chưa gửi đi | Handler/caller | Handler/caller |
| Handler chuyển inbound `msg` bằng `ctx.fireChannelRead(msg)` | Downstream | Handler nhận ở downstream theo hợp đồng |
| Handler đưa outbound `buf` vào `ctx.writeAndFlush(buf)` | Outbound pipeline sau khi nhận quyền | Pipeline/transport hoặc outbound handler tiêu thụ |
| Handler muốn dùng input sau callback | Handler/worker phải có reference riêng | Bên sở hữu reference được `retain()`/copy |

Hãy hình dung mỗi reference như một **thẻ quyền sở hữu**. Chuyển thẻ cho downstream thì phía trước không được hủy thẻ ấy; muốn tiếp tục sử dụng độc lập, phải có thẻ mới hoặc bản copy riêng.

~~~text
T0: Handler A nhận ByteBuf (ownership A)
          |
          +-- fireChannelRead(msg) --> B nhận ownership
          |                             A không release nữa
          |
          +-- retain() ------------> A có thêm 1 reference hợp lệ
                                        |
                                      worker
                                        |
                                      release()
~~~

Không nên dùng một biến Java vẫn còn trong scope làm bằng chứng rằng caller còn được sở hữu buffer. **Reference tới object** và **reference count ownership** là hai khái niệm khác nhau.

## 4. Adapter và SimpleChannelInboundHandler có hợp đồng khác nhau

### 4.1. ChannelInboundHandlerAdapter: tự chịu trách nhiệm

Nếu override `channelRead()` trong `ChannelInboundHandlerAdapter`, cần quyết định rõ forward hay consume:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (allowed(msg)) {
        ctx.fireChannelRead(msg); // Chuyển quyền cho downstream.
        return;
    }

    // Không chuyển tiếp: chính handler phải release nếu đang sở hữu.
    ReferenceCountUtil.release(msg);
}
~~~

`allowed(...)` là hàm do ứng dụng định nghĩa. `ReferenceCountUtil.release(Object)` giảm reference cho đối tượng `ReferenceCounted`, còn đối tượng không reference-counted không cần release theo cơ chế này.

**Đừng làm thế này:**

~~~java
ctx.fireChannelRead(msg);
ReferenceCountUtil.release(msg); // SAI: đã forward mà vẫn release.
~~~

Downstream có thể nhận `ByteBuf` với refcount không hợp lệ hoặc bị giải phóng trong lúc đang xử lý.

### 4.2. SimpleChannelInboundHandler: auto-release mặc định

`SimpleChannelInboundHandler<ByteBuf>` mặc định **tự release message được chấp nhận** sau khi `channelRead0()` trả về, kể cả khi callback kết thúc bất thường theo luồng xử lý của lớp.

~~~java
final class DropHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Consume: không forward.
        recordSize(msg.readableBytes());
        // Không gọi msg.release() thêm: autoRelease đang bật.
    }
}
~~~

Nếu muốn forward chính buffer ấy:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());

    // Auto-release của SimpleChannelInboundHandler sẽ giảm reference
    // của callback hiện tại. Downstream vẫn có reference hợp lệ.
}
~~~

Hoặc sử dụng constructor `SimpleChannelInboundHandler<ByteBuf>(false)` và **tự thiết kế toàn bộ việc chuyển/gỡ reference**, khi đó không được quên cleanup trên mọi nhánh lỗi.

**Quan trọng:** `SimpleChannelInboundHandler<I>` chỉ auto-release các message mà nó chấp nhận theo `I`. Những kiểu message không phù hợp được lớp chuyển tiếp theo cơ chế riêng, không phải tùy ý xóa dữ liệu.

## 5. Sơ đồ ownership khi đưa công việc ra worker

Một handler thường muốn tách việc xử lý tốn CPU hoặc I/O blocking khỏi EventLoop:

~~~text
I/O EventLoop
    |
    +-- channelRead0(msg refCnt=1)
           |
           +-- retainedDuplicate() -> refCnt=2
           |                              |
           |                              v
           |                         Worker / pending request
           |
           +-- kết thúc callback
                  |
                  +-- SimpleChannelInboundHandler autoRelease
                         refCnt=1 (worker vẫn còn quyền sử dụng)

Worker xử lý xong / fail / timeout / bị hủy
    |
    +-- release retained view
           refCnt=0, vùng nhớ có thể được thu hồi
~~~

Mẫu này chỉ đúng khi worker thực sự nhận và sở hữu reference mới. Nếu `Executor.execute(...)` từ chối, phải release ngay trên nhánh **chưa bàn giao thành công**.

### Chọn copy hay retain?

| Phương án | Ưu điểm | Điểm phải kiểm soát |
| --- | --- | --- |
| `buf.retain()` | Không copy, dùng cùng ByteBuf object và chỉ số | Không chia sẻ reader/writer indices giữa thread không phối hợp |
| `buf.retainedDuplicate()` | Không copy nội dung, indices của view độc lập | Vẫn chia sẻ vùng byte nền và reference counting |
| `buf.retainedSlice(...)` | Chỉ giữ vùng byte cần thiết ở view | Có thể giữ sống cả allocation lớn bên dưới |
| `buf.copy()` | Vùng nhớ/refcount độc lập | Có chi phí copy và cần release bản copy |
| Copy sang `byte[]` hoặc DTO bất biến | Dễ chuyển giữa thread, không phụ thuộc ByteBuf | Cấp phát/copy dữ liệu |

**Một retained view không mặc nhiên thread-safe.** Hai thread không nên đồng thời sửa nội dung vùng byte chia sẻ mà không có cơ chế phối hợp. Với xử lý nghiệp vụ nhỏ và độc lập, DTO bất biến thường là cách đơn giản để tránh lỗi ownership.

## 6. Nhánh lỗi ngay trong handler: release cả khi validate ném exception

Giả sử handler dùng `ChannelInboundHandlerAdapter` phải kiểm tra một `ByteBuf` rồi chuyển tiếp nếu hợp lệ:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean handedOff = false;
    try {
        validate(msg);            // Có thể throw.
        handedOff = true;         // Từ đây giao trách nhiệm cho downstream.
        ctx.fireChannelRead(msg);
    } finally {
        if (!handedOff) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

Đây là **mẫu minh họa điểm chuyển quyền**, không phải một protocol validator hoàn chỉnh. Nếu downstream xử lý đồng bộ rồi ném exception, upstream **không** được tự release lần nữa một message đã được bàn giao. Logic `exceptionCaught` ở pipeline phải xác định chính sách lỗi, báo response hay đóng connection.

Đối với `SimpleChannelInboundHandler<ByteBuf>` auto-release, pattern `try/finally { msg.release(); }` quanh `channelRead0()` thường **sai**, vì sẽ double release khi lớp cha kết thúc callback.

### Không giấu lỗi bằng safeRelease()

`ReferenceCountUtil.safeRelease(msg)` có thể hữu ích trong cleanup best-effort khi ứng dụng không muốn một lỗi release làm che phần dọn tài nguyên còn lại, tùy thiết kế. Nhưng không nên lạm dụng nó để “sửa” double release: cảnh báo bị nuốt không làm ownership đúng hơn.

Ưu tiên mã có **chủ sở hữu rõ và một đường giải phóng có thể chứng minh**, rồi sử dụng leak detection/test để phát hiện sai lệch.

## 7. Nhánh executor từ chối task: giữ quyền sở hữu cho đúng bên

Sai lầm thường gặp:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();
    workerPool.execute(() -> process(held)); // Có thể reject.
    // Nếu bị reject, held không có worker nào release.
}
~~~

Cách xử lý cần bao cả success/error/rejection:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                processBlocking(held);
            } catch (Exception error) {
                reportWorkerFailure(error);
            } finally {
                held.release(); // Reference do worker sở hữu.
            }
        });
        // execute thành công: đã bàn giao held cho task.
    } catch (RejectedExecutionException rejected) {
        held.release();         // Task không nhận được reference.
        ctx.close();            // Một policy giảm tải minh họa.
    }
}
~~~

Đây là **khung mã**: `workerPool`, `processBlocking()` và `reportWorkerFailure()` do ứng dụng cung cấp. Trong hệ thống thực, cần phân biệt executor tự chạy task trên thread caller (ví dụ `CallerRunsPolicy`) với executor có chính sách rejection. `CallerRunsPolicy` nguy hiểm khi caller là I/O EventLoop, vì blocking work có thể quay lại chạy ngay trên loop.

### Nếu worker đã bắt đầu rồi client đóng?

Việc `channel.close()` **không tự giải phóng** reference mà worker đã nhận. Worker phải release trong `finally` dù không thể gửi phản hồi nữa.

Nếu cần hủy công việc, phải có policy cụ thể: báo cancel, cho phép task kiểm tra trạng thái bị hủy, hoặc để task kết thúc và cleanup. Không gọi release ngay trên channel close nếu worker vẫn có thể đọc cùng reference mà không có ownership/đồng bộ phù hợp.

## 8. Nhánh timeout và cancellation: future xong không đồng nghĩa buffer đã được dọn

Một `Future`/`Promise` có thể hoàn tất theo success, failure, timeout hoặc cancelled. Những tín hiệu này **không tự hủy các biến Java và reference** mà mã ứng dụng đang giữ.

~~~text
Pending request
  |
  +-- Future success ------+
  +-- Future failure ------+
  +-- Timeout -------------+--> completion winner
  +-- Caller cancel -------+      |
  +-- Channel inactive ----+      v
                              cleanup exactly once
                               |
                       late callback? Ignore safely
~~~

Hai mốc quan trọng:

1. **Hoàn tất Future**: quyết định kết quả cuối cùng người gọi quan sát.
2. **Giải phóng tài nguyên**: hủy timer, bỏ registry entry, release reference/giải phóng payload trong mọi nhánh.

Với một `Promise` do ứng dụng sở hữu, các callback có thể tranh nhau báo kết quả bằng `trySuccess()` và `tryFailure()`:

~~~java
// Hai đoạn minh họa cho hai callback khác nhau của cùng operation.
if (completion.tryFailure(new TimeoutException("deadline exceeded"))) {
    markOperationTimedOut();  // Nhánh timeout thắng completion.
}

if (completion.trySuccess(null)) {
    markOperationSuccessful(); // Nhánh thành công thắng completion.
}
~~~

`completion`, `markOperationTimedOut()` và `markOperationSuccessful()` do ứng dụng định nghĩa. Chỉ một nhánh có thể thắng; **việc Promise hoàn tất không tự giải phóng ByteBuf**. Cleanup phải thuộc state machine/owner đã xác định và không được release reference mà worker vẫn đang sử dụng.

Một callback backend có thể trả về **sau khi timeout đã thắng**. Nếu nó còn giữ một retained ByteBuf riêng, nó vẫn phải release reference ấy. Nếu không giữ reference riêng mà chỉ dùng buffer của trạng thái đã bị cleanup, đó là lỗi use-after-release.

### Không chỉ dùng boolean thường khi nhiều thread đua nhau

Nếu timeout callback và worker callback thực sự chạy đồng thời, một biến `boolean cleaned` không có đồng bộ là không đủ. Có hai mô hình chính:

- **EventLoop confinement:** mọi cập nhật trạng thái pending/cancel/close được đưa về **một executor** của channel; dùng token/identity để nhận biết callback cũ.
- **Atomic state machine:** dùng `AtomicBoolean.compareAndSet(false, true)` hoặc `AtomicReference<State>` để chỉ một nhánh chịu trách nhiệm dọn, và phải xác định điểm chuyển ownership sao cho không có bên còn đang dùng dữ liệu.

Không nên kết hợp nửa vời hai mô hình: chỉ thêm `AtomicBoolean` không khiến việc đọc/sửa `ByteBuf` đồng thời từ nhiều thread an toàn.

## 9. Một mô hình state machine theo từng kết nối

Giả sử mỗi TCP channel chỉ cho phép **một request in-flight**. Ta định nghĩa:

~~~text
IDLE
  |
  +-- receive ByteBuf --> PENDING(token, retained view)
                              |
              +---------------+---------------+----------------+
              |               |               |                |
           SUCCESS         FAILURE          CANCEL           CLOSED
              |               |               |                |
              +---------------+---------------+----------------+
                              |
                      release pending view
                              |
                            IDLE*
                    (*trừ CLOSED connection)
~~~

Khi một callback hoàn tất về muộn:

- Nếu token không còn là pending hiện tại, **không chạm vào buffer hay phản hồi**.
- Nếu token còn hiện hành, chuyển pending về null **trước** khi release.
- Nếu channel đã inactive, không phát response mới.
- Nếu đã nhận request mới sau một lần hủy, callback của request cũ **không được phép hoàn tất nhầm request mới**.

Token identity giải quyết một bẫy thường bị bỏ qua: chỉ dùng `pending != null` không đủ nếu callback cũ trở về sau khi request mới đã tạo pending mới.

### Vì sao cần release-before-visibility?

Khi xử lý trên đúng một EventLoop, các thay đổi state ngắn có thể được tuần tự hóa. Đặt `pending = null` trước khi xử lý cleanup cho phép callback khác nhìn thấy state đã rời trạng thái pending, giảm rủi ro cleanup hai lần.

Nếu cleanup có thể ném exception, đặt release trong `finally` theo ownership và ghi nhận lỗi rõ ràng. Không để một exception trong callback làm kẹt state pending vô hạn.

## 10. Ví dụ Netty 4.x: giữ một buffer và giải phóng trên mọi kết quả

Ví dụ dưới đây là một handler độc lập để **kiểm thử quyết định ownership**. Nó nhận một `ByteBuf`, tạo `retainedDuplicate()` cho request đang chờ; chỉ một kết quả thành công, thất bại hoặc hủy được xử lý. Khi client đóng hoặc handler bị gỡ, phần dữ liệu còn giữ được release.

Để test xác định được kết quả mà không phải dựa vào thời gian của OS, các callback hoàn tất được gọi **thủ công**. Trong server thật, backend async sẽ gọi lại và ứng dụng cần đưa thao tác cập nhật về executor của channel.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;

public final class PendingBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public enum Outcome {
        SUCCESS, FAILURE, CANCEL
    }

    public static final class Operation {
        private final ByteBuf retained;

        private Operation(ByteBuf retained) {
            this.retained = retained;
        }
    }

    private ChannelHandlerContext context;
    private Operation pending;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf incoming) {

        if (pending != null) {
            // Chỉ cho phép một pending request / connection.
            // incoming được SimpleChannelInboundHandler auto-release.
            ctx.writeAndFlush(Unpooled.copiedBuffer(
                "BUSY\n", StandardCharsets.UTF_8));
            return;
        }

        if (!incoming.isReadable()) {
            // Consume; auto-release inbound buffer khi callback kết thúc.
            return;
        }

        // Một reference cho pending operation, sống sau callback.
        pending = new Operation(incoming.retainedDuplicate());
        // Lớp cha tự release reference inbound ban đầu.
    }

    // Chỉ gọi các method dưới đây trên executor quản lý Channel state.
    public Operation current() {
        return pending;
    }

    public void finish(Operation token, Outcome result) {
        if (token == null || pending != token) {
            // Callback muộn, operation đã bị cancel/close/replaced.
            return;
        }

        pending = null; // Nhánh này chiếm quyền hoàn tất và cleanup.
        try {
            ChannelHandlerContext ctx = context;
            if (ctx == null || !ctx.channel().isActive()) {
                return;
            }
            if (result == Outcome.CANCEL) {
                return; // Không trả response khi caller đã hủy.
            }

            String reply = result == Outcome.SUCCESS
                ? "OK:" + token.retained.readableBytes() + "\n"
                : "ERROR\n";

            ctx.writeAndFlush(Unpooled.copiedBuffer(
                    reply, StandardCharsets.UTF_8))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } finally {
            // Release reference do Operation sở hữu, kể cả khi
            // callback xây response/ghi thất bại.
            token.retained.release();
        }
    }

    private void discardPending() {
        Operation old = pending;
        pending = null;

        if (old != null) {
            old.retained.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        discardPending(); // Kết nối không còn sử dụng pending data.
        super.channelInactive(ctx); // Forward lifecycle event.
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        discardPending(); // Handler bị tháo khi connection còn active.
        context = null;
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        discardPending(); // Nhánh lỗi trong pipeline.
        ctx.close();
    }
}
~~~

### Những tính chất được cố ý thiết kế

- `SimpleChannelInboundHandler<ByteBuf>` auto-release **reference inbound ban đầu** sau `channelRead0()`.
- `incoming.retainedDuplicate()` cấp quyền sở hữu một reference mới cho `Operation`, có indices độc lập nhưng chia sẻ vùng byte.
- `pending` được giữ **trong handler per-channel**, không phải biến `static` dùng chung cho mọi kết nối.
- `finish(token, ...)` so sánh **identity** để tránh callback cũ hoàn tất nhầm request mới.
- `pending = null` trước `release()` đảm bảo nhánh tiếp theo thấy operation đã rời pending.
- `CANCEL` không tạo response, nhưng vẫn release.
- `channelInactive()` và `handlerRemoved()` đều gọi cleanup; nhờ xóa `pending` trước, đường dọn này **idempotent ở cấp state của handler**.
- `exceptionCaught()` chọn policy đóng kết nối; nó không cố dùng lại buffer đã dọn.
- Response outbound là `ByteBuf` mới; sau `writeAndFlush()` ownership thuộc outbound pipeline, không release trực tiếp trong handler.

**Giới hạn mẫu:** các lời gọi `current()` và `finish()` được giả định thực hiện tuần tự trên cùng executor của channel. Đây **không** phải lớp nhận callback backend trực tiếp từ nhiều thread. Nếu một worker cần đọc payload, worker phải sở hữu một reference riêng hoặc dùng bản copy; không chỉ giữ token rồi dùng `token.retained` sau khi `finish()` đã release.

### Đưa kết quả từ worker về EventLoop

Trong ứng dụng thực, khi callback chạy ở thread không phải EventLoop, đưa cập nhật state trở lại executor:

~~~java
// Khi nhận request, ghi nhớ Operation token đúng request:
PendingBytesHandler.Operation token = handler.current();

// Khi backend trả kết quả từ worker thread:
try {
    channel.eventLoop().execute(() -> {
        handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
    });
} catch (RejectedExecutionException stopped) {
    // EventLoop đang shutdown.
    // Handler phải có đường cleanup khi inactive/remove;
    // nếu worker sở hữu tài nguyên riêng, worker vẫn phải release.
}
~~~

Đoạn này là khung tích hợp. `handler`, `channel` và `token` cần được quản lý trong một service thật, và việc lấy token cũng phải nằm trong trình tự đồng bộ hợp lệ. Một callback bị từ chối vì executor shutdown không phải bằng chứng worker đã giải phóng hết các reference mà nó giữ.

## 11. EmbeddedChannel: kiểm tra success, failure, cancel và close

`EmbeddedChannel` giúp chủ động đưa message vào pipeline, kiểm tra refcount và phản hồi mà không phụ thuộc mạng thật. Đoạn test sau sử dụng lớp `PendingBytesHandler` ở trên.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class ReferenceCountingBranchesCheck {

    private static void verify(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static void expectOutbound(
            EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        verify(out != null, "Missing outbound " + expected);

        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            verify(expected.equals(actual),
                "Expected " + expected + ", got " + actual);
        } finally {
            out.release(); // Test sở hữu outbound buffer đã đọc ra.
        }
    }

    private static void expectNoOutbound(EmbeddedChannel ch) {
        Object unexpected = ch.readOutbound();
        if (unexpected != null) {
            io.netty.util.ReferenceCountUtil.release(unexpected);
            throw new AssertionError("Unexpected outbound message");
        }
    }

    private static void runOutcome(
            PendingBytesHandler.Outcome outcome, String reply) {

        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "DATA", StandardCharsets.UTF_8);

            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();
            verify(token != null, "Pending operation missing");

            // autoRelease gốc: 2 -> 1;
            // retained view của pending vẫn giữ vùng nhớ sống.
            verify(inbound.refCnt() == 1,
                "Expected one retained reference");

            handler.finish(token, outcome);
            verify(inbound.refCnt() == 0,
                "Pending reference was not released");

            if (reply == null) {
                expectNoOutbound(ch);
            } else {
                expectOutbound(ch, reply);
            }

            // Callback muộn không được giải phóng lại buffer.
            handler.finish(token, outcome);
            verify(inbound.refCnt() == 0,
                "Late completion touched released data");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testClose() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "CLOSE", StandardCharsets.UTF_8);
            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();

            ch.close();
            ch.runPendingTasks();

            verify(inbound.refCnt() == 0,
                "channelInactive did not release pending buffer");

            // Backend callback về sau khi channel đã đóng.
            handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
            expectNoOutbound(ch);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testBusy() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf first = Unpooled.copiedBuffer(
                "ONE", StandardCharsets.UTF_8);
            ByteBuf second = Unpooled.copiedBuffer(
                "TWO", StandardCharsets.UTF_8);

            ch.writeInbound(first);
            PendingBytesHandler.Operation token = handler.current();
            ch.writeInbound(second); // Pending đang bận nên reject.

            verify(second.refCnt() == 0,
                "Rejected inbound buffer leaked");
            expectOutbound(ch, "BUSY\n");

            handler.finish(token, PendingBytesHandler.Outcome.CANCEL);
            verify(first.refCnt() == 0,
                "First pending buffer leaked");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testHandlerRemoved() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "REMOVE", StandardCharsets.UTF_8);
            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();

            ch.pipeline().remove(handler);
            verify(inbound.refCnt() == 0,
                "handlerRemoved did not release pending buffer");

            // Stale callback phải vô tác dụng.
            handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
            expectNoOutbound(ch);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        runOutcome(PendingBytesHandler.Outcome.SUCCESS, "OK:4\n");
        runOutcome(PendingBytesHandler.Outcome.FAILURE, "ERROR\n");
        runOutcome(PendingBytesHandler.Outcome.CANCEL, null);

        testClose();
        testBusy();
        testHandlerRemoved();

        System.out.println("PASS: all reference ownership branches");
    }
}
~~~

### Cách đọc refcount trong test

Trước khi đưa input vào handler, `inbound.refCnt()` thường là 1. Khi tạo `retainedDuplicate()`, refcount chung tăng lên 2; sau khi `SimpleChannelInboundHandler` auto-release reference ban đầu, refcount còn 1. Khi nhánh hoàn tất gọi `token.retained.release()`, refcount về 0.

Ở thời điểm `inbound.refCnt() == 1`, test chỉ dùng nó để **quan sát refcount**, không được coi tham chiếu `inbound` còn quyền đọc/sửa nội dung sau khi đã giao cho pipeline.

Test tạo các trường hợp tách biệt để phát hiện leak và double-release:

| Test | Đường đi | Kết quả phải đúng |
| --- | --- | --- |
| SUCCESS | Giữ view → phản hồi OK → release | `refCnt == 0`, đúng một phản hồi |
| FAILURE | Giữ view → phản hồi ERROR → release | `refCnt == 0`, đúng một phản hồi |
| CANCEL | Giữ view → không phản hồi → release | `refCnt == 0`, không có outbound |
| CLOSE | Channel inactive trước callback | Buffer được release, callback muộn không làm gì |
| BUSY | Một request đang pending, input thứ hai bị từ chối | Input bị reject được auto-release |
| HANDLER REMOVED | Handler bị tháo khi còn giữ pending | Dọn đúng resource, callback muộn an toàn |

**Giới hạn:** `EmbeddedChannel` kiểm tra logic trong bộ nhớ, không bảo đảm hành vi TCP FIN/RST, TLS handshake, scheduling dưới tải hoặc một worker thread thực sự chạy đồng thời. Với sản phẩm thật cần bổ sung socket integration test, stress test, leak detector và test race condition.

## 12. Khi timeout và callback hoàn tất đồng thời: cleanup an toàn

Trong ví dụ trên, `finish(token, ...)` được gọi tuần tự trên EventLoop. Có thể mô hình hóa timeout cũng bằng một task trên cùng executor:

~~~java
ScheduledFuture<?> deadline = channel.eventLoop().schedule(
    () -> handler.finish(
        token, PendingBytesHandler.Outcome.CANCEL),
    500, TimeUnit.MILLISECONDS);
~~~

Khi backend có kết quả:

~~~java
channel.eventLoop().execute(() -> {
    deadline.cancel(false);
    handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
});
~~~

Nếu timeout task chạy trước, nó xóa pending và release; callback success về sau thấy token cũ và không làm gì. Nếu success chạy trước, nó hủy timer và release; timeout muộn (nếu đã nằm trong queue) cũng không làm gì.

Đây là **khung tích hợp** với `ScheduledFuture`, `TimeUnit` và các biến của service. Production cần xử lý trường hợp EventLoop từ chối task trong lúc shutdown và đảm bảo callback backend có cleanup riêng cho dữ liệu nó sở hữu.

### Phân biệt hủy operation với hủy task đang chạy

- **Cancel token của kết quả:** không còn cho phép tạo response từ request ấy.
- **Cancel Future của task:** yêu cầu executor hủy nếu có thể, nhưng task đã chạy có thể không dừng ngay.
- **Release ByteBuf:** chỉ an toàn khi không còn bên nào sử dụng chính reference đó trái ownership.

Nếu một worker vẫn đang đọc retained view, không để EventLoop release **reference cuối cùng mà worker đang dựa vào**. Worker phải có ref riêng và release riêng hoặc thực hiện handoff/cleanup đúng trình tự; một flag `cancelled` không tự bảo vệ bộ nhớ.

## 13. Đóng kết nối: channelInactive, closeFuture và shutdown

`channel.close()` yêu cầu đóng Channel; `channel.closeFuture()` cho biết khi Channel đóng. Hai thao tác này **không tự giải phóng** những `ByteBuf` mà ứng dụng đã retain độc lập bên ngoài pipeline.

Ví dụ một ứng dụng có:

~~~text
Netty Channel
   |
   +-- Outbound pending writes       -> Netty quản lý các message đã nhận
   |
   +-- Application pending Map       -> Ứng dụng sở hữu retained buffers
   |
   +-- Worker task đang chạy         -> Worker sở hữu retained/copy riêng
   |
   +-- Scheduled timeout             -> Ứng dụng cần cancel khi xong
~~~

Khi Channel đóng, cần phân loại tài nguyên:

- **Pipeline-owned inbound/outbound:** Netty/handler tương ứng xử lý theo hợp đồng.
- **Ứng dụng giữ trong `Map<requestId, Pending>`:** chủ sở hữu Map phải xóa và release những ref còn giữ.
- **Worker đã nhận reference riêng:** worker release trong `finally` hoặc được xử lý bởi cơ chế hủy an toàn.
- **Timer:** hủy timer để tránh callback không cần thiết, và bảo vệ callback muộn bằng token/state.
- **Session metadata:** dọn theo vòng đời connection, tránh dùng lại state của client mới.

### Chọn một nguồn quyết định dọn tài nguyên

Thông thường:

- `channelInactive()` là nơi thuận tiện cho handler cleanup per-connection.
- `handlerRemoved()` xử lý trường hợp handler bị thay/gỡ khi connection vẫn sống.
- Listener trên `closeFuture()` phù hợp giám sát từ bên ngoài handler (registry, metric, supervisor).
- `ChannelGroup.close()` hỗ trợ đóng nhóm channel, **không thay việc dọn Map hoặc worker-owned buffers**.

Nếu cùng một resource có thể được dọn trong cả `channelInactive()`, `handlerRemoved()` và timeout callback, phải bảo đảm **idempotent cleanup**. Không giảm active-connection gauge hai lần hoặc release một reference hai lần chỉ vì nhận hai callback lifecycle.

### Server listening Channel khác child Channel

`serverChannel.closeFuture()` báo listener đã ngừng; không có nghĩa toàn bộ TCP child connections hoặc các worker task đã kết thúc. Quy trình shutdown có kiểm soát thường là:

1. Ngừng accept kết nối mới.
2. Ngừng tiếp nhận request mới hoặc áp dụng admission control.
3. Drain các request đang chạy trong deadline.
4. Hủy/cancel những request còn tồn đọng; dọn retained buffers đúng owner.
5. Đóng child channels còn lại.
6. Dừng worker executors và Netty `EventLoopGroup` theo thứ tự phù hợp.

Không chờ `closeFuture().sync()` trong chính I/O EventLoop; sử dụng listener hoặc thread quản lý vòng đời.

## 14. Outbound write failure: ai sở hữu buffer đã gửi đi?

Một trường hợp phổ biến:

~~~java
ByteBuf response = Unpooled.copiedBuffer(
    "PONG\n", StandardCharsets.UTF_8);

ChannelFuture write = ctx.writeAndFlush(response);

write.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        recordWriteFailure(f.cause());
    }
});
~~~

Sau khi `writeAndFlush(response)` nhận message theo hợp đồng bình thường, **ownership được chuyển cho outbound pipeline**. Caller không được release `response` ngay sau lời gọi, cũng không tự động release lần nữa trong listener thất bại; Netty hoặc outbound handler nhận responsibility tương ứng.

**Vẫn cần quản lý nhánh chưa bàn giao:** nếu ứng dụng tạo buffer nhưng quyết định không gửi vì timeout, channel đã đóng hoặc thiếu quyền, caller vẫn sở hữu buffer và phải release.

~~~java
ByteBuf response = makeResponse();

if (!ctx.channel().isActive()) {
    response.release(); // Chưa chuyển cho outbound pipeline.
    return;
}

ctx.writeAndFlush(response); // Chuyển quyền theo hợp đồng ghi.
~~~

`makeResponse()` là hàm ứng dụng; trong code thực phải xử lý exception trước điểm chuyển ownership theo hợp đồng của API và không release hai lần trong trường hợp thao tác gửi đã nhận message.

### Nếu outbound handler chủ động từ chối một message

Khi override `ChannelOutboundHandlerAdapter.write(...)`, handler phải xử lý message **và** `ChannelPromise`:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {

    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound rejected"));
        return;
    }

    ctx.write(msg, promise); // Chuyển quyền + cùng promise.
}
~~~

`shouldReject(...)` là chính sách ứng dụng. Nếu chặn message mà không release, sẽ leak; nếu không hoàn tất promise, bên gọi có thể đợi vô hạn. Không báo `promise.setSuccess()` giả khi message bị từ chối.

## 15. CompositeByteBuf, ByteBufHolder và DatagramPacket

Không chỉ một `ByteBuf` đơn mới cần quản lý reference.

### CompositeByteBuf

`CompositeByteBuf` gom nhiều component. Khi `addComponents(...)` **nhận ownership** của các thành phần, composite chịu trách nhiệm giải phóng chúng theo vòng đời của nó.

~~~java
ByteBuf header = Unpooled.buffer(4).writeInt(3);
ByteBuf body = Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII);

CompositeByteBuf composite = Unpooled.compositeBuffer(2);
composite.addComponents(true, header, body);

// KHÔNG release header và body riêng sau khi đã bàn giao thành công.
composite.release(); // Giải phóng những component composite sở hữu.
~~~

Nếu composite đã được đưa vào outbound pipeline, caller cũng không release composite ngay sau đó. Nếu muốn giữ component độc lập, tạo retained view/copy theo ownership rõ ràng từ trước.

### ByteBufHolder và UDP DatagramPacket

`DatagramPacket` của Netty là một loại holder chứa `ByteBuf content()` và thông tin sender/recipient. Khi một `SimpleChannelInboundHandler<DatagramPacket>` với auto-release nhận packet, **packet sẽ được release sau callback**, bao gồm reference content theo cơ chế holder.

Không forward `packet.content()` vào worker rồi chỉ hy vọng holder vẫn sống:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf copiedPayload = packet.content().copy();
    java.net.InetSocketAddress sender = packet.sender();

    try {
        // Ứng dụng nhận ownership của bản copy.
        workerPool.execute(() -> {
            try {
                processDatagram(copiedPayload, sender);
            } finally {
                copiedPayload.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        copiedPayload.release();
    }
}
~~~

**Chú ý ví dụ:** đây là khung minh họa. Địa chỉ `sender` đã được **lấy ra trước khi scheduling**, để worker không cần truy cập `packet` sau khi nó bị auto-release. Nếu dự án cần giữ nội dung datagram qua callback, copy/retain cho worker với quy tắc cụ thể.

TLS `SslHandler` cũng xử lý buffer nội bộ, nhưng không giải phóng giúp những `ByteBuf` mà code nghiệp vụ đã giữ riêng. Không coi close TLS là signal “mọi buffer trong app đều đã free”.

## 16. Leak detector và cách tìm lỗi trên đường bất thường

Netty cung cấp cơ chế **ResourceLeakDetector** để phát hiện một số buffer không được release theo đúng vòng đời. Có thể tăng mức kiểm tra trong **môi trường test/điều tra** phù hợp (ví dụ qua cấu hình leak detection của Netty) và dùng `touch(hint)` để làm rõ luồng ownership.

~~~java
ByteBuf held = incoming.retainedDuplicate();
held.touch("queued for async request");

// Sau khi completion hợp lệ:
held.release();
~~~

Cần hiểu:

- Leak detector có thể dùng sampling tùy cấu hình; **không thấy cảnh báo không có nghĩa là không leak**.
- Mức theo dõi chi tiết có overhead; không bật mức nặng mà không xét tải.
- `touch()` giúp chẩn đoán, **không** tăng/giảm refcount và không thay thế release.
- `refCnt()` là công cụ quan sát hữu ích trong unit test; production không nên xây toàn bộ ownership dựa vào polling refcount của object người khác sở hữu.
- Một `IllegalReferenceCountException` là tín hiệu cần điều tra **double release hoặc dùng sau release**, không nên chỉ catch rồi bỏ qua.

### Gợi ý khoanh vùng khi memory tăng sau timeout

1. Xác định loại request/endpoint và nhánh timeout hoặc cancel.
2. Tìm nơi tạo `ByteBuf` hoặc gọi `retain()/retainedSlice()/retainedDuplicate()`.
3. Tìm chỗ bàn giao: `fireChannelRead()`, `writeAndFlush()`, worker task, queue, `CompositeByteBuf.addComponents()`.
4. Lập bảng mỗi chủ sở hữu và các đường exit.
5. Kiểm tra `channelInactive()`, `handlerRemoved()`, Future failure và `RejectedExecutionException`.
6. Thêm test chủ động gây lỗi/cancel/close rồi kiểm tra refcount cuối.
7. Đối chiếu direct memory, số pending request, event-loop lag, worker queue và outbound backlog.

Không kết luận “Netty tự leak” chỉ vì direct memory cao: pooled allocator có thể giữ bộ nhớ để tái sử dụng. Cần phân biệt **allocation giữ trong pool** với **reference bị bỏ quên** bằng bằng chứng trong test và các metric phù hợp.

## 17. Backpressure: giải phóng đúng vẫn chưa đủ khi số pending quá lớn

Một hệ thống có thể **không leak** nhưng vẫn hết bộ nhớ vì có quá nhiều request hợp lệ đang chờ:

~~~text
20.000 inbound request/giây
        |
        +-- mỗi request retain 64 KiB
        |
        +-- backend xử lý chậm 5 giây
        |
        v
~100.000 pending request * 64 KiB
= khoảng 6,1 GiB chỉ riêng phần payload giữ tạm
~~~

Đây là ví dụ số học minh họa, chưa tính object overhead, duplication, queue và allocator.

Cần phối hợp:

- Giới hạn **in-flight request** theo từng channel và toàn hệ thống.
- Worker executor có hàng đợi hữu hạn; từ chối sớm khi đầy và release input chưa bàn giao.
- Timeout/deadline để không giữ request mãi.
- Hạn mức kích thước frame qua `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` hoặc codec phù hợp.
- `Channel.isWritable()` và `channelWritabilityChanged()` cho áp lực outbound.
- `channel.config().setAutoRead(false)` khi cần dừng nhận thêm dữ liệu, với điều kiện bật đọc lại rõ.
- Quan sát direct memory, số retained buffers, queue wait, throughput và EventLoop lag.

`Channel.isWritable()` **không đo số task nghiệp vụ đang pending**. Một server có outbound queue nhỏ vẫn có thể giữ hàng GB payload trong worker queue. Vì thế cần hạn mức nghiệp vụ độc lập với watermark của channel.

## 18. Ma trận kiểm thử lỗi, hủy và đóng kết nối

| Tình huống | Bất biến cần xác minh |
| --- | --- |
| Validator từ chối input trong adapter | Message được release, không đi tiếp xuống pipeline |
| SimpleChannelInboundHandler consume | Không double release input |
| Adapter forward cùng ByteBuf | Downstream nhận reference hợp lệ, upstream không release thêm |
| SimpleChannelInboundHandler forward | Dùng retain phù hợp, downstream không use-after-release |
| Worker execute được chấp nhận | Worker/chủ sở hữu mới release trong finally |
| Worker execute bị từ chối | Caller release reference chưa bàn giao |
| Business callback thành công | Dọn pending, phản hồi đúng, release một lần |
| Business callback thất bại | Dọn pending, policy lỗi rõ, release một lần |
| Timeout thắng trước backend | Không gửi response muộn, không double-release |
| Caller cancel | Không giữ buffer trong Map/queue vô hạn |
| Channel inactive khi pending | Cleanup per-connection, không để retained view mồ côi |
| Handler bị remove/replace | Cleanup resource handler sở hữu |
| Callback cũ tới sau request mới | Token cũ không hoàn tất nhầm request mới |
| Outbound write thất bại | Không release lại message đã giao cho Netty |
| Outbound handler tự reject | Release message + fail promise |
| CompositeByteBuf bị hủy trước khi gửi | Release composite, không release riêng component đã bàn giao |
| DatagramPacket bị drop | Content/holder được auto-release hoặc release theo ownership |
| TLS/channel shutdown | App pending data được cleanup độc lập với TLS internal buffers |
| Hai worker cùng truy cập một retained view | Không race trên mutable content/indices; dùng copy/coordination |

**EmbeddedChannel** kiểm tra logic reference counting và trạng thái pipeline trong bộ nhớ. Để đánh giá peer disconnect thực, TCP FIN/RST, TLS, write failure hoặc áp lực backpressure, cần test socket thật và load test; không coi một lần unit test PASS là chứng minh đầy đủ hành vi vận hành.

## 19. Những sai lầm lặp lại trong code production

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng `SimpleChannelInboundHandler<ByteBuf>` rồi tự release trong callback | Double release | Hiểu autoRelease của handler |
| Forward `ByteBuf` từ adapter rồi release luôn | Downstream thấy buffer không hợp lệ | Chuyển ownership một lần |
| Retain để xử lý async nhưng quên nhánh error | Leak lâu dài | `finally`/cleanup mỗi completion path |
| Không xử lý `RejectedExecutionException` | Reference chưa bàn giao không ai release | Release ngay ở nhánh reject |
| Gọi `Future.cancel()` rồi mặc nhiên buffer được giải phóng | Leak hoặc worker dùng ref đã hủy | Cooperative cancellation + ownership rõ |
| Channel close thì release ref worker đang đọc | Use-after-release | Mỗi worker sở hữu reference riêng hoặc phối hợp kết thúc |
| Dọn cùng pending ở cả timeout và close mà không có guard | Double release | EventLoop confinement/token hoặc atomic state |
| Callback muộn hoàn tất request tiếp theo | Response sai, corruption | Token/generation theo operation |
| Giữ `ByteBuf` trong Map không xóa khi timeout | Leak/direct memory retention | Remove + release theo state machine |
| Gửi outbound rồi release ngay trong caller | Buffer có thể chưa được Netty ghi | Chuyển quyền cho pipeline |
| Write failed thì release buffer đã giao một lần nữa | Double release | Chỉ release phần chưa bàn giao |
| Outbound handler drop mà không fail promise | Future của caller có thể treo | Release + hoàn tất promise |
| Ghép vào Composite rồi release từng component | Double release | Composite sở hữu các component |
| `retainedSlice()` nhỏ từ buffer rất lớn giữ lâu | Có thể giữ cả backing storage lớn | Cân nhắc copy phần nhỏ |
| Dùng `safeRelease()` để che mọi lỗi | Khó phát hiện sai ownership | Sửa state machine và test |
| Chỉ test happy path | Leak thường xuất hiện khi fail/cancel/close | Fault injection trên mọi đường exit |
| Không giới hạn số pending | OOM dù mỗi ref được release đúng lúc | Backpressure, queue cap và deadline |

## 20. Bài tập vận dụng

**Tình huống:** một TCP gateway Netty nhận payload 64 KiB. Handler tạo `retainedDuplicate()` rồi chuyển tới pool xử lý nghiệp vụ. Client có thể gửi nhiều request, timeout sau 500 ms hoặc ngắt kết nối khi worker chưa xong.

1. **Tại sao không giữ trực tiếp `ByteBuf` inbound từ `SimpleChannelInboundHandler`?** Vì handler mặc định auto-release sau callback; nếu cần dùng sau phải copy/retain theo ownership.
2. **Nếu pool đầy và `execute()` ném `RejectedExecutionException`, ai release retained view?** Thread gọi/caller vẫn sở hữu vì chưa bàn giao, nên phải release ngay.
3. **Nếu timeout xảy ra trong khi worker đang đọc, có được release reference worker đang dùng không?** Không. Worker cần có reference riêng và release sau khi dừng/hoàn tất; timeout chỉ quyết định kết quả ứng dụng theo policy.
4. **Nếu kết quả worker tới sau khi channel đóng, xử lý thế nào?** Không viết vào channel đã đóng; vẫn cleanup mọi buffer/task riêng và bỏ callback không còn hợp lệ dựa trên token.
5. **Nếu callback cũ tới khi request kế tiếp đang pending, chỉ kiểm tra `pending != null` có đủ không?** Không. Phải so token/identity hoặc generation.
6. **Nếu write phản hồi thất bại, có được release lại buffer đã truyền cho Netty không?** Không mặc định. Đã bàn giao outbound ownership cho pipeline; listener ghi chỉ theo dõi lỗi/chính sách đóng.
7. **Với UDP `DatagramPacket`, có được giữ `packet.content()` mà không retain/copy sau `channelRead0()` không?** Không khi handler auto-release packet; payload cần reference hoặc bản copy hợp lệ.
8. **Nếu composite có hai component và đã release composite, có nên release hai component lần nữa không?** Không, khi composite đã nhận ownership thành công.
9. **Một test thấy `refCnt() == 0` sau success nhưng không test timeout: đã chứng minh không leak chưa?** Chưa. Cần kiểm thử từng nhánh failure, cancel, close, reject, stale callback và race.
10. **Nếu mỗi request đều release đúng cuối cùng nhưng hệ thống vẫn OOM khi backend chậm, vì sao?** Do số pending/in-flight tăng quá lớn, không nhất thiết leak. Cần limit, timeout và backpressure.

### Checklist trước khi đưa vào production

- [ ] Với mỗi `ByteBuf`/`ByteBufHolder`, biết ai sở hữu reference tại mọi giai đoạn.
- [ ] Phân biệt `ChannelInboundHandlerAdapter` với auto-release của `SimpleChannelInboundHandler`.
- [ ] Không vừa forward vừa release cùng reference, không release hai lần.
- [ ] Với task async, quyết định copy/retain rõ và xử lý executor reject.
- [ ] Có cleanup khi business success/failure, timeout, cancel, channel inactive và handler removed.
- [ ] Có token/state để callback muộn không hoàn tất nhầm request mới.
- [ ] Mọi worker sở hữu reference riêng phải release trong `finally` dù client đã ngắt.
- [ ] Không release lại outbound buffer sau khi đã chuyển ownership cho Netty.
- [ ] Nếu outbound handler drop, release message và hoàn tất `ChannelPromise` đúng.
- [ ] Nếu CompositeByteBuf nhận component, không release component riêng sau đó.
- [ ] Có hạn mức in-flight, queue, kích thước frame, outbound watermark và deadline.
- [ ] Unit test bằng `EmbeddedChannel` bao phủ cả đường lỗi/hủy/đóng, thêm test socket và leak detection khi cần.

**Ghi nhớ:** quản lý reference counting trong Netty là **thiết kế đường đi của quyền sở hữu**, không chỉ đặt `release()` ở cuối hàm. Mỗi lần `retain()` phải có bên chịu trách nhiệm release; mỗi lần `fireChannelRead()` hoặc `writeAndFlush()` phải xác định điểm bàn giao; mọi nhánh lỗi, hủy, timeout và đóng kết nối phải cleanup **mà không phá dữ liệu vẫn được bên khác sử dụng**. Khi kết hợp state machine, token cho callback muộn, kiểm thử refcount và backpressure, hệ thống sẽ tránh được cả memory leak lẫn use-after-release.
