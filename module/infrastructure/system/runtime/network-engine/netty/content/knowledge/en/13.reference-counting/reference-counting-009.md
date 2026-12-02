# Truyền buffer sang tác vụ bất đồng bộ

> **Chương:** Quản lý tham chiếu  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.

Giả sử một server Netty nhận frame TCP, chuyển xử lý dữ liệu sang thread pool và ghi response khi tác vụ hoàn thành. Handler inbound đã return, nhưng worker có thể chưa được chạy vì hàng đợi đang đông. Nếu truyền thẳng tham chiếu `ByteBuf` từ handler sang worker mà không quản lý quyền sở hữu, worker có thể đọc **buffer đã bị release hoặc vùng nhớ đã được tái sử dụng**.

Với `ByteBuf` của Netty, “có biến Java trỏ tới object” **không đồng nghĩa còn quyền truy cập bytes**. Dữ liệu thường có **reference count (`refCnt`)** và vòng đời của nó phụ thuộc vào việc giữ/thả tham chiếu qua `retain()`, `release()` và các thao tác bàn giao ownership cho pipeline.

Bài học này tập trung vào **ranh giới bàn giao buffer từ EventLoop sang tác vụ bất đồng bộ**: khi nào cần `retain`, khi nào nên `copy`, ai release trong từng nhánh thành công/lỗi, và cách kiểm thử để không rò direct memory hoặc dùng lại dữ liệu đã giải phóng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `ReferenceCounted`, `refCnt()`, `retain()` và `release()` trong ngữ cảnh ByteBuf Netty.
2. Nhận diện lỗi khi truyền `ByteBuf` trực tiếp từ `SimpleChannelInboundHandler<ByteBuf>` sang worker thread.
3. Phân biệt **thêm reference (`retain`)**, **view có reference riêng (`retainedSlice`/`retainedDuplicate`)** và **copy bytes độc lập (`copy`)**.
4. Xác định rõ quyền sở hữu input, owner sau khi submit, nhánh reject, cancel, Channel close và shutdown.
5. Viết handler Netty 4.x dùng worker pool có giới hạn, giữ và release ByteBuf đúng số lần.
6. Đưa kết quả từ worker về executor sở hữu handler/Channel, không block EventLoop.
7. Đảm bảo không ghi/sửa chung ByteBuf qua nhiều thread mà không có quy tắc synchronization/ownership.
8. Quản lý sự khác nhau giữa release khi **worker hoàn tất xử lý** và release khi **Netty outbound nhận ownership**.
9. Thiết kế cancellation/cleanup cho các task đã enqueue nhưng chưa chạy, đặc biệt khi `shutdownNow()` trả về các `Runnable`.
10. Kiểm thử vòng đời `refCnt`, các nhánh rejection, shutdown và phản hồi bằng `EmbeddedChannel`; hiểu giới hạn của phép thử.

## 2. Vì sao giao việc sang thread khác dễ gây lỗi?

Trong Netty TCP server, `EventLoop` thường xử lý nhiều kết nối. Callback `channelRead0` cần kết thúc nhanh để EventLoop tiếp tục các I/O khác. Nếu request phải gọi database đồng bộ, xử lý file chậm hoặc tính toán CPU dài, có thể offload công việc sang một executor riêng có số thread và hàng đợi được giới hạn.

```mermaid
sequenceDiagram
    participant C as Client TCP
    participant E as Netty EventLoop
    participant H as Inbound handler
    participant Q as Bounded worker queue
    participant W as Business worker
    C->>E: Gửi bytes
    E->>H: channelRead0(ByteBuf)
    H->>Q: Submit job giữ tham chiếu
    H-->>E: channelRead0 return
    Note over H,E: Input có thể auto-release tại đây
    Q->>W: Worker được chạy muộn
    W->>W: Đọc bytes
    W->>E: Post completion
    E-->>C: Response outbound
```

Mốc nguy hiểm là **callback đã trả về nhưng worker chưa đọc buffer**. Một ví dụ sai:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerExecutor.execute(() -> {
        inspect(msg); // SAI nếu msg không còn reference hợp lệ.
    });
    // SimpleChannelInboundHandler<ByteBuf> mặc định auto-release msg.
}
```

Một lần thử trên máy phát triển có thể tình cờ chạy thành công khi worker xử lý cực nhanh; nhưng dưới tải, queue delay làm rủi ro lộ rõ. Không nên “sửa” bằng `Thread.sleep`, chờ worker bằng `Future.get()` hay ép worker chạy đồng bộ trên EventLoop: các cách đó làm mất lợi ích bất đồng bộ.

**Nguyên tắc:** Trước khi callback kết thúc, **phải bảo đảm job có ownership hợp lệ cho toàn bộ thời gian nó có thể dùng bytes**. Có hai hướng chính: giữ thêm reference hoặc tạo bản sao độc lập.

## 3. RefCnt là hợp đồng vòng đời, không phải Java GC

`ByteBuf` thường triển khai interface `ReferenceCounted`:

- `refCnt()`: số reference đang được tính cho vùng nhớ được quản lý.
- `retain()`: tăng số reference để giữ vùng nhớ sống cho một owner bổ sung.
- `release()`: giảm số reference; khi về 0, vùng nhớ có thể được giải phóng hoặc trả vào pool.
- `touch(hint)`: gắn hint phục vụ leak tracking ở những implementation hỗ trợ, không thay cho retain/release.

Mô hình minh họa:

```text
Lúc inbound sở hữu buffer:
    ByteBuf refCnt = 1

Handler muốn giao cho worker:
    retain()  -> refCnt = 2
    submit(worker)

Handler kết thúc callback:
    autoRelease -> refCnt = 1  (worker vẫn giữ 1 reference)

Worker dùng xong:
    release() -> refCnt = 0  (buffer hết vòng đời)
```

Sơ đồ chỉ mô tả kiểu buffer thông thường có một reference độc lập lúc đầu. Với derived/pooled buffer, việc truy cập `refCnt` qua nhiều wrapper có chi tiết implementation riêng, nhưng **phải giữ số reference và quyền sở hữu cân bằng**.

### Hai lỗi đối nghịch

- **Use-after-release / `IllegalReferenceCountException`:** Sử dụng vùng bytes sau khi reference cuối đã được giải phóng, hoặc double release.
- **Leak:** Không release reference còn sở hữu, khiến vùng nhớ chưa thể được thu hồi/tái sử dụng.

`release()` **không phải** thao tác xóa nội dung nhạy cảm khỏi RAM; với pooled memory, bytes có thể nằm trong vùng cấp phát được tái sử dụng. Nếu phải zeroize secrets, cần chính sách dữ liệu nhạy cảm riêng.

### `retain()` không đóng băng nội dung

Reference counting bảo đảm **lifetime**, không bảo đảm **immutability** hay **thread safety**. Nếu hai owner còn hợp lệ nhưng cùng sửa backing bytes, họ vẫn có race. Đối với worker chỉ đọc, cần cam kết rằng không owner khác ghi đè nội dung trong lúc worker đọc; nếu không bảo đảm được, phải tạo snapshot `copy()`.

## 4. Ai đang sở hữu inbound ByteBuf?

### 4.1. `SimpleChannelInboundHandler<ByteBuf>` auto-release

`SimpleChannelInboundHandler<I>` mặc định giải phóng message mà nó **chấp nhận xử lý** sau khi `channelRead0` kết thúc. Ví dụ:

```java
public final class FrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        processSynchronously(msg);
        // Không tự release msg ở đây; base handler sẽ auto-release.
    }
}
```

Nếu cần giữ input qua callback, `msg.retain()` hoặc `msg.copy()` **phải thực hiện khi buffer còn hợp lệ**.

### 4.2. `ChannelInboundHandlerAdapter` không có auto-release như trên

Một handler tự viết:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        try {
            process((ByteBuf) msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
        return; // Đã tiêu thụ, không forward.
    }

    ctx.fireChannelRead(msg); // Không sở hữu kiểu message khác.
}
```

Ví dụ này dùng `io.netty.util.ReferenceCountUtil` và giả định `process` là synchronous, không giữ input. Nếu forward với `ctx.fireChannelRead(msg)`, handler **không được release thêm** message đã bàn giao cho handler sau.

### 4.3. Decoder và encoder có hợp đồng riêng

`ByteToMessageDecoder` có trạng thái tích lũy byte chưa đủ frame; `MessageToMessageDecoder<ByteBuf>` xử lý message khớp kiểu và thường tự giải phóng input theo hợp đồng base class. Không release thêm chỉ vì code tự chuyển frame thành DTO.

Inbound `ByteBuf` có thể là một `slice` hoặc buffer do decoder tạo; không mặc định nó là một mảng Java độc lập. Nếu giữ bằng `retain()`, có thể giữ vùng backing lớn sống lâu hơn. Hiểu phạm vi ownership trước khi tối ưu zero-copy.

## 5. Quy tắc bàn giao: mỗi reference phải có owner

Một bảng thực dụng:

| Thời điểm | Chủ thể đang có quyền | Điều cần làm |
| --- | --- | --- |
| Transport/decoder phát một frame | Pipeline/handler nhận | Xác định ai tiêu thụ và ai release input |
| Handler chuẩn bị offload cùng bytes | Handler | `retain` hoặc tạo snapshot `copy` |
| Executor chấp nhận job | Worker task | Nhận ownership của reference/bản copy đã chuẩn bị |
| Handler callback kết thúc | Base handler nếu autoRelease | Release reference inbound ban đầu |
| Worker sử dụng dữ liệu | Worker task | Chỉ truy cập khi reference hợp lệ; tránh concurrent mutation |
| Worker hoàn thành | Worker task | Release reference/bản copy trong `finally` |
| Executor từ chối submit | Handler (chưa bàn giao) | Release reference/bản copy ngay |
| Task nằm trong queue rồi bị hủy | Task/queue owner | Release tài nguyên của task chưa chạy |
| Channel đóng trước completion | Task vẫn có thể đang chạy | Dọn buffer độc lập với việc response còn cần hay không |
| Response được bàn giao outbound | Netty outbound | Không release message sau khi giao ownership thành công |

Đừng dùng `refCnt()` như bộ đếm số request hoặc số người dùng đang kết nối. Nó là **số reference theo hợp đồng vùng memory**, và các view có thể chia sẻ cùng vùng.

### Sơ đồ ownership cho retain

```mermaid
flowchart TB
    A["Inbound ByteBuf refCnt=1"] --> B["Handler gọi retain()"]
    B --> C["refCnt=2"]
    C --> D{"Executor nhận job?"}
    D -->|Có| E["Callback return → base release, refCnt=1"]
    E --> F["Worker đọc bytes"]
    F --> G["finally release, refCnt=0"]
    D -->|Không| H["Handler release phần vừa retain"]
    H --> I["Callback return → base release, refCnt=0"]
```

Ở nhánh exception, cancel, shutdown, hãy tìm cho được đường tới release cuối của **mọi** reference đã được giữ.

## 6. Hướng 1 — `retain()` để worker dùng buffer gốc

Khi worker chỉ đọc và không có writer đồng thời, giữ reference có thể tránh copy payload:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Tạo thêm một quyền sở hữu cho job.
    final ByteBuf owned = msg.retain();

    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Job không được accept; handler vẫn sở hữu phần vừa retain.
        owned.release();
        rejectOverload(ctx);
    }

    // SimpleChannelInboundHandler sẽ auto-release msg gốc.
}
```

Những tên `workerExecutor`, `processReadOnly` và `rejectOverload` là thành phần ứng dụng cần định nghĩa. Mẫu này **giả định executor dùng AbortPolicy hoặc reject trước khi nhận job**. Không dùng `CallerRunsPolicy` cho công việc blocking trong `channelRead0` vì nó có thể chạy ngay trên EventLoop, làm tắc I/O.

### Ưu điểm

- Không cần sao chép toàn bộ payload.
- Thích hợp payload lớn, worker chỉ đọc và ownership/lifetime được kiểm soát.
- Có thể tận dụng ByteBuf direct/pooled và xử lý bằng indexed getters.

### Nhược điểm

- Worker giữ **vùng nhớ nguồn** sống tới khi release.
- Nếu buffer là view của vùng backing lớn, giữ một frame nhỏ có thể giữ cả backing allocation.
- Không bảo đảm snapshot không đổi nếu owner khác còn sửa bytes.
- Shutdown/cancellation của worker queue phức tạp hơn vì từng task sở hữu reference phải giải phóng.

**Đừng gọi `msg.release()` thủ công ở cuối `channelRead0` nếu base handler đã auto-release**. Phần release bên worker là cho reference **được tạo bằng `retain()`**; đó không phải release reference ban đầu lần thứ hai.

## 7. Hướng 2 — `copy()` để worker có snapshot độc lập

Khi cần dữ liệu không bị thay đổi bởi các alias của nguồn, dùng:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final ByteBuf snapshot = msg.copy();

    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(snapshot);
            } finally {
                snapshot.release(); // Release bản copy riêng.
            }
        });
    } catch (RejectedExecutionException rejected) {
        snapshot.release(); // Worker chưa nhận ownership.
        rejectOverload(ctx);
    }

    // Input gốc vẫn được SimpleChannelInboundHandler auto-release.
}
```

Khác với retain:

- `copy()` tạo **vùng bytes độc lập**, thường bắt đầu `refCnt()==1` với bản copy thông thường.
- Source được release không làm copy mất hiệu lực.
- Mutation trên source không sửa bytes của copy, và ngược lại.
- Có thêm chi phí cấp phát + sao chép O(N); nếu queue chứa hàng chục nghìn snapshot vẫn có thể hết memory.

### Sao chép sang `byte[]` có thể đơn giản hơn

Nếu worker là thư viện Java thông thường, không cần API ByteBuf:

```java
byte[] payload = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), payload);

try {
    workerExecutor.execute(() -> process(payload));
} catch (RejectedExecutionException rejected) {
    rejectOverload(ctx);
}
```

`byte[]` riêng không cần `release()` vì được quản lý bởi GC, nhưng **nó vẫn mutable**. Không thay đổi mảng đồng thời ở thread khác. Copy buffer hoặc copy mảng đều phải có giới hạn queue/in-flight để tránh giữ memory quá lâu.

## 8. `slice`, `duplicate` và các biến thể retained

`slice()`/`duplicate()` **không copy bytes**. Chúng tạo một view chia sẻ vùng lưu trữ; các chỉ số đọc/ghi có thể riêng nhưng contents vẫn alias.

| API | Bytes có độc lập? | Cần chú ý khi offload |
| --- | --- | --- |
| `msg.retain()` | Không | Giữ thêm reference cho cùng vùng; không ngăn mutation |
| `msg.slice(index,len)` | Không | Không tạo thêm quyền sống; không thể dùng sau source release nếu chưa giữ reference đúng |
| `msg.retainedSlice(index,len)` | Không | View được retain, cần release; có thể giữ backing buffer lớn |
| `msg.duplicate()` | Không | Chia sẻ contents; indices riêng, lifetime không tự độc lập |
| `msg.retainedDuplicate()` | Không | Kéo dài lifetime vùng chia sẻ; vẫn thấy các lần sửa bytes |
| `msg.copy()` | **Có** | Vùng mới, lifecycle riêng; phải release bản copy |
| `msg.copy(index,len)` | **Có** | Snapshot của đúng vùng chỉ định |
| `getBytes(index, byte[])` | Có nếu byte[] riêng | Không làm tăng readerIndex; array do GC quản lý |

Ví dụ một frame đã chứa header và payload:

```java
int payloadOffset = msg.readerIndex() + 4;
int payloadLen = msg.readableBytes() - 4;

ByteBuf view = msg.retainedSlice(payloadOffset, payloadLen);
// Worker nhận ownership của view nếu đã submit thành công.
// Sau khi dùng: view.release().
```

Đây là ví dụ về **tạo view** với giả định đã kiểm tra `msg.readableBytes() >= 4` và độ dài header hợp lệ. Không được coi retained view là bản sao bất biến. Nếu source còn bị code khác sửa bytes, chọn copy hoặc thiết kế chỉ một owner.

### Hai loại “độc lập” cần tách bạch

- **Lifetime độc lập về quyền sử dụng:** retain bảo vệ dữ liệu khỏi bị thu hồi trong lúc reference còn hợp lệ.
- **Nội dung độc lập:** copy tạo storage không alias với nguồn.

Retain đáp ứng yêu cầu thứ nhất; copy đáp ứng cả yêu cầu giữ dữ liệu sau callback lẫn không alias nội dung. Nhưng bản copy vẫn cần một owner và quy tắc không sửa đồng thời giữa nhiều thread cùng chia sẻ **chính bản copy đó**.

## 9. Bài toán thực tế: worker pool có giới hạn và callback về EventLoop

Ví dụ phía dưới xây server Netty 4.x nhận các dòng bytes UTF-8. Mỗi frame kết thúc bằng `\n`, `LineBasedFrameDecoder` phát payload `ByteBuf` đã bỏ delimiter. Server tính **tổng các giá trị byte không dấu của frame** trong business pool, trả `SUM:<number>\n` bằng `StringEncoder`.

Mục đích chính không phải thuật toán checksum mà là **hợp đồng ownership của ByteBuf khi offload**. Worker đọc bằng `getUnsignedByte(index)` (không thay readerIndex) và gọi `release()` trong `finally`. Khi xong, worker **post result trở về `ctx.executor()`**; handler chỉ ghi response nếu Channel còn active.

Mỗi child Channel có handler mới với giới hạn request in-flight; worker executor có thread count và queue hữu hạn. `AbortPolicy` từ chối ngay thay vì tự chạy blocking job trên EventLoop.

### 9.1. Ví dụ server Netty 4.x đầy đủ

Lưu vào `AsyncRetainedBufferServer.java` trong dự án có Netty 4.x. Ví dụ dùng Java 8+.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AsyncRetainedBufferServer {
    private static final int MAX_FRAME_BYTES = 4096;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup();

        ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, ioWorkers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline(), businessPool);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Async buffer server on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            // Bắt đầu graceful shutdown từ thread main, không block EventLoop.
            businessPool.shutdown();

            if (!businessPool.awaitTermination(10, TimeUnit.SECONDS)) {
                // shutdownNow trả lại các Runnable đang CHỜ trong queue.
                // Những task này đã giữ ByteBuf và sẽ không được run.
                List<Runnable> abandoned = businessPool.shutdownNow();
                for (Runnable task : abandoned) {
                    if (task instanceof BufferJob) {
                        ((BufferJob) task).abandon();
                    }
                }
                businessPool.awaitTermination(5, TimeUnit.SECONDS);
            }

            boss.shutdownGracefully().sync();
            ioWorkers.shutdownGracefully().sync();
        }
    }

    // Shared configuration để tái sử dụng cho EmbeddedChannel test.
    static void installChildPipeline(ChannelPipeline p,
                                     Executor businessExecutor) {
        p.addLast("frame", new LineBasedFrameDecoder(MAX_FRAME_BYTES))
         .addLast("responseEncoder",
                  new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business",
                  new RetainedChecksumHandler(businessExecutor));
    }

    // Mỗi Channel có một instance; inFlight chỉ sửa trên ctx.executor().
    static final class RetainedChecksumHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_IN_FLIGHT = 8;
        private final Executor businessExecutor;
        private int inFlight;

        RetainedChecksumHandler(Executor businessExecutor) {
            this.businessExecutor = businessExecutor;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf frame) {
            if (inFlight >= MAX_IN_FLIGHT) {
                ctx.writeAndFlush("ERR busy\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return; // Base handler auto-release frame.
            }

            // Chỉ handler/EventLoop này tăng bộ đếm và tạo reference.
            inFlight++;
            ByteBuf workerOwned = frame.retain();
            BufferJob job = new BufferJob(ctx, this, workerOwned);

            try {
                businessExecutor.execute(job);
            } catch (RejectedExecutionException saturated) {
                // AbortPolicy: không được enqueue. Hoàn trả ownership.
                job.abandon();
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("ERR busy\n")
                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                }
            }
            // Base SimpleChannelInboundHandler release frame gốc.
            // Job giữ reference workerOwned riêng.
        }

        // Chỉ được gọi trên executor sở hữu handler state.
        void onJobFinished(ChannelHandlerContext ctx, String reply) {
            if (inFlight > 0) {
                inFlight--;
            }

            if (reply != null
                    && ctx.channel().isActive()
                    && !ctx.isRemoved()) {
                ctx.writeAndFlush(reply)
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Child failure: " + cause);
            ctx.close();
        }
    }

    // Một task có thể chạy HOẶC bị abandon, nhưng không cả hai.
    // AtomicBoolean chặn double-release khi shutdown/cancel tranh chấp.
    static final class BufferJob implements Runnable {
        private final ChannelHandlerContext ctx;
        private final RetainedChecksumHandler handler;
        private final ByteBuf owned;
        private final AtomicBoolean claimed = new AtomicBoolean();

        BufferJob(ChannelHandlerContext ctx,
                  RetainedChecksumHandler handler,
                  ByteBuf owned) {
            this.ctx = ctx;
            this.handler = handler;
            this.owned = owned;
        }

        @Override
        public void run() {
            if (!claimed.compareAndSet(false, true)) {
                return; // Đã bị abandon trước đó.
            }

            String reply = null;
            try {
                long sum = 0;
                int start = owned.readerIndex();
                int size = owned.readableBytes();

                // Chỉ đọc, không thay đổi bytes/readerIndex của buffer.
                for (int i = 0; i < size; i++) {
                    sum += owned.getUnsignedByte(start + i);
                }

                reply = "SUM:" + sum + "\n";
            } catch (RuntimeException failure) {
                reply = "ERR processing_failed\n";
            } finally {
                // Giải phóng reference worker đã nhận từ retain().
                // Kể cả Throwable ngoài RuntimeException, cleanup vẫn chạy.
                owned.release();
                postCompletion(reply);
            }
        }

        // Dùng cho task bị từ chối/chưa chạy sau shutdownNow.
        void abandon() {
            if (claimed.compareAndSet(false, true)) {
                owned.release();
                postCompletion(null); // Không gửi response cho job bị bỏ.
            }
        }

        private void postCompletion(String reply) {
            try {
                ctx.executor().execute(
                    () -> handler.onJobFinished(ctx, reply));
            } catch (RejectedExecutionException stopping) {
                // Executor đã shutdown; ByteBuf đã được release.
                // State per-Channel không còn sử dụng nữa.
            }
        }
    }
}
```

### 9.2. Đọc ví dụ theo từng chủ sở hữu

1. `LineBasedFrameDecoder` nhận TCP bytes, tách frame hoàn chỉnh thành `ByteBuf`.
2. `RetainedChecksumHandler.channelRead0` đang chạy trên executor của child handler (cấu hình thông thường là EventLoop).
3. Nếu `inFlight` quá ngưỡng, handler trả `ERR busy`, không giữ thêm reference; base handler auto-release frame.
4. Nếu còn quota, gọi `frame.retain()` trước khi submit. Giờ có một reference dành cho job.
5. Nếu executor chấp nhận, job sở hữu reference đó; callback return, base handler release **reference inbound ban đầu**, job vẫn đọc được.
6. Nếu executor từ chối, `job.abandon()` release reference vừa retain và post completion để giảm `inFlight`; base handler vẫn release input ban đầu.
7. Worker chỉ đọc bytes bằng getter theo index, tạo `String` phản hồi.
8. Dù worker thành công hay có exception, `finally` release reference của job và post kết quả về `ctx.executor()`.
9. Callback completion giảm `inFlight`; chỉ write nếu child vẫn active và context chưa bị gỡ.
10. Response `String` đi ngược qua `StringEncoder` thành bytes TCP, không có ByteBuf riêng mà handler phải release sau write.

**Giới hạn quan trọng:** Ví dụ dùng retain và worker chỉ đọc; nó giả định không có thành phần khác sửa backing bytes trong khi job chạy. Nếu payload có thể bị sửa, hoặc cần snapshot bất biến, thay `frame.retain()` bằng `frame.copy()` và giữ nguyên nguyên tắc cleanup **một owner cho bản copy**.

### 9.3. Vì sao không gọi `release` ở handler sau khi enqueue?

Giả sử lúc nhận input có `refCnt=1`:

```text
frame.retain():             2
callback returns:
  SimpleChannelInboundHandler autoRelease: 1
worker done:
  owned.release():          0
```

Nếu handler tự thêm `frame.release()` sau enqueue, rồi base handler lại auto-release, worker có thể gặp buffer đã hết reference. Không sửa bằng cách retain hai lần không cần thiết; hãy sửa đúng **bảng ownership**.

### 9.4. Vì sao `shutdownNow()` phải xử lý queued tasks?

`ThreadPoolExecutor.shutdownNow()` cố ngắt các task đang chạy và trả về các `Runnable` còn trong queue **chưa bắt đầu thực thi**. Nếu mỗi queued `Runnable` giữ một `ByteBuf` đã retain, những reference đó sẽ bị leak nếu chỉ bỏ danh sách returned tasks.

Ví dụ có `BufferJob.abandon()` để release quyền sở hữu của những queued tasks này. `AtomicBoolean claimed` bảo đảm một job chỉ được claim để chạy **hoặc** abandon. Worker đang chạy sẽ cleanup bằng `finally` của `run()`; shutdownNow không tự release buffer của worker đã bắt đầu.

Trong production còn cần: cancellation token/deadline, xử lý worker bỏ qua interruption, metric task bị drop, đóng/thoát connection, và kết thúc EventLoopGroup sau khi completion đã được xử lý hoặc được bỏ có chủ ý. Đây là chính sách shutdown cho demo, không phải cam kết drain không mất dữ liệu.

**Chi tiết cần lưu ý:** Ví dụ dùng `execute(new BufferJob(...))` nên các `Runnable` trong queue là chính `BufferJob`. Nếu đổi thành `submit(...)`, executor có thể bọc job trong `FutureTask`; khi đó không thể chỉ kiểm tra `instanceof BufferJob` trên danh sách `shutdownNow()` rồi giả định đã cleanup. Hãy thiết kế một lớp task/cancellation có ownership riêng hoặc một registry theo dõi tài nguyên để release cả các job được bọc.

## 10. Không đồng nhất `retain` với đồng bộ đa luồng

Một `ByteBuf` được retain vẫn là một đối tượng dữ liệu **có thể thay đổi**. Nếu worker đọc trong lúc handler khác gọi `setByte` trên cùng backing memory, xảy ra race. Bản thân reference count an toàn cho việc quản lý lifetime theo hợp đồng Netty, **không biến việc đọc/ghi nội dung buffer thành atomic hoặc bất biến**.

### Ví dụ sai dù đã retain

```java
ByteBuf shared = msg.retain();

workerExecutor.execute(() -> {
    try {
        verifySignature(shared); // Worker đang đọc.
    } finally {
        shared.release();
    }
});

// Một owner khác sửa msg trong lúc worker đọc:
msg.setByte(msg.readerIndex(), 0); // Có thể làm kết quả sai.
```

Không nên tin rằng `retain()` tạo bản sao hoặc một “snapshot” bảo vệ khỏi ghi đè.

### Các cách đúng tùy hợp đồng

- **Chuyển ownership và cam kết không sửa:** Sau submit, owner cũ không truy cập/mutate bytes nữa; worker đọc rồi release.
- **Snapshot `copy()`:** Worker có dữ liệu độc lập, thuận tiện khi nhiều owner khác còn sửa source.
- **DTO bất biến:** Parse dữ liệu thành `String` hoặc object immutable trước khi offload, giúp worker không cần giữ ByteBuf.
- **Read-only shared view:** Nhiều thread chỉ đọc được nếu đảm bảo không bên nào sửa nội dung hoặc release trước hạn.
- **Synchronization:** Chỉ dùng nếu cấu trúc dữ liệu/thuật toán thật sự đòi hỏi; không nên giữ lock chặn EventLoop vì buffer mutable đơn giản.

`asReadOnly()` hạn chế ghi **qua một view**, không chặn một alias khác ghi vùng backing. Nếu cần ổn định dữ liệu theo thời điểm, dùng copy hoặc thiết kế ownership độc quyền.

## 11. Kết quả bất đồng bộ quay về EventLoop: không quên vòng đời Channel

Sau khi worker xử lý xong, ta thường muốn ghi response. Callback worker có thể chạy từ thread không phải EventLoop; trạng thái riêng của Channel/handler nên được cập nhật trên executor sở hữu nó:

```java
void onWorkerFinished(ChannelHandlerContext ctx, String reply) {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive() || ctx.isRemoved()) {
                return;
            }
            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException shutdown) {
        // EventExecutor có thể đã đóng.
        // Đừng giữ ByteBuf trong callback mà không release.
    }
}
```

`ctx.executor()` thường bằng `channel.eventLoop()` nếu handler được thêm bằng `pipeline.addLast(handler)`; nếu handler dùng custom `EventExecutorGroup`, hai giá trị có thể khác. Cần cập nhật mutable state trên **executor thật sự sở hữu handler**, không chọn `EventLoopGroup.next()` ngẫu nhiên.

### Nhớ phân biệt hai ownership

**Input buffer:** Worker release khi **không còn đọc bytes**, bất kể Channel sống hay chết.

**Output buffer:** Nếu job tạo một `ByteBuf` response, worker hoặc EventLoop còn sở hữu nó cho tới khi **bàn giao** cho Netty outbound. Khi `ctx.writeAndFlush(output)` được Netty chấp nhận, quyền sở hữu chuyển cho pipeline; không release thêm theo đường đó. Nếu kết nối đã đóng hoặc enqueue completion bị từ chối **trước khi bàn giao**, phải release buffer output do ứng dụng còn sở hữu.

### Mẫu dùng String/DTO giảm rủi ro

Ví dụ chính tính ra `String` rồi release input, sau đó mới post completion. Nếu EventLoop từ chối task, không còn ByteBuf cần cleanup. Đây thường là hướng dễ kiểm soát hơn so với capture một input ByteBuf trong lambda completion và tiếp tục giữ reference đến khi write xong.

## 12. `ChannelFuture`, `ChannelPromise` và outbound ownership

`ctx.writeAndFlush(ByteBuf)` trả về `ChannelFuture`. Future giúp biết thao tác write ở Netty thành công hay thất bại; nó **không bảo đảm peer đã đọc hoặc xử lý message**.

```java
ByteBuf response = ctx.alloc().buffer(8);
response.writeLong(42L);

// Đã bàn giao response vào pipeline outbound.
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// KHÔNG response.release() ngay sau lời gọi trên.
```

Listener có thể dùng để ghi metrics, fail/close connection; không dùng để release thêm một reference đã bàn giao nếu pipeline/transport chính là owner.

### Khi bạn cố tình giữ một reference riêng

Nếu ứng dụng `retain()` thêm **một reference độc lập của chính nó** để dùng sau write, nó vẫn chịu trách nhiệm release reference đó khi xong. Cần tính rõ số lần retain/release; không dùng listener để đoán sở hữu chung rồi release tùy tiện.

### Promise khi handler chặn outbound

Một outbound handler chủ động **nuốt/từ chối** `ByteBuf` phải release message mình còn sở hữu và làm `ChannelPromise` thất bại. Handler chỉ quan sát phải forward nguyên `ctx.write(msg, promise)`. Không tự báo success trước transport hoặc drop message làm future treo.

Việc retain input để xử lý worker và việc outbound promise hoàn tất là **hai vòng đời khác nhau**. Nếu worker đã release input sau decode thành DTO, future ghi response chưa hoàn tất không có lý do gì giữ input buffer thêm.

## 13. Rejection, timeout, cancellation và disconnect

Lỗi offload thường xuất hiện ở **các nhánh không bình thường**, không phải luồng thành công.

### 13.1. Executor từ chối trước khi nhận job

Nếu `execute` ném `RejectedExecutionException` dưới `AbortPolicy`, job chưa nhận ownership. Handler phải release reference nó vừa retain/copy. Nếu quên, dù client không nhận được response, direct memory vẫn có thể tăng.

### 13.2. Job đã enqueue nhưng chưa chạy

Nếu xóa job khỏi queue, cancel một future trước khi job bắt đầu hoặc `shutdownNow()` trả về queued tasks, **run() sẽ không được gọi nên `finally` trong run không chạy**. Phải có cleanup path cho tài nguyên job giữ. Với `FutureTask`/`CompletableFuture`, đừng tự coi `cancel()` là callback release buffer; cần thiết kế cancellation-aware task riêng.

### 13.3. Job đã chạy khi bị cancel

Cancellation không bảo đảm worker dừng tức thì; đặc biệt với I/O blocking không hỗ trợ interruption. Buffer phải được release trong `finally` khi worker thật sự kết thúc sử dụng, **không** release sớm từ cancellation thread trong lúc worker đang đọc.

### 13.4. Channel đóng trước khi worker hoàn tất

Sự kiện `channelInactive` không tự làm mất refCnt của buffer mà worker đã retain. Worker vẫn cần release reference đúng cách; completion nên kiểm tra `isActive()`/request deadline rồi bỏ response trễ.

### 13.5. EventLoop từ chối completion

Khi executor đang shutdown, `ctx.executor().execute(...)` có thể ném `RejectedExecutionException`. Nếu job chỉ capture một `String` kết quả thì cleanup đơn giản; nếu capture `ByteBuf` còn sở hữu, nhánh rejection phải release nó.

### Ma trận trách nhiệm

| Tình huống | Ai release buffer đã giữ? | Response nên làm gì? |
| --- | --- | --- |
| Submit thành công, worker hoàn thành | Worker trong `finally` | Post về EventLoop rồi ghi nếu Channel hợp lệ |
| Submit bị từ chối | Handler/task chưa bàn giao | Trả overload hoặc đóng theo protocol |
| Job chưa chạy bị hủy khỏi queue | Queue/task cancellation path | Không gửi response; dọn permit và buffer |
| Job đang chạy bị interrupt | Worker khi thực sự ngừng dùng buffer | Bỏ/ghi lỗi theo deadline nếu còn kết nối |
| Channel đóng | Worker/owner của buffer vẫn release | Không gửi response trễ |
| Executor completion shutdown | Buffer đã release trước khi post, hoặc callback cleanup output | Không cố ghi vào Channel đã shutdown |
| Handler removed | Task hoàn thành/cleanup bình thường | Không dùng context đã remove để ghi |

## 14. Backpressure: giữ reference hợp lệ vẫn có thể hết memory

Reference counting đúng bảo đảm buffer không bị release sớm, **nhưng không ngăn queue giữ quá nhiều buffer**.

Giả sử mỗi frame 4 KiB và 20.000 job đang chờ worker, riêng payload danh nghĩa đã là khoảng 80.000 KiB (~78 MiB), chưa kể object, queue, allocator và vùng backing có thể lớn hơn. Nếu dùng `retainedSlice` từ các cumulation lớn, memory retention có thể còn cao hơn.

```mermaid
flowchart LR
    T["TCP inbound"] --> F["Frame decoder"]
    F --> R["retain()/copy()"]
    R --> Q["Business executor queue"]
    Q --> W["Workers"]
    W --> E["EventLoop completion"]
    E --> O["Outbound buffer"]
    O --> C["Slow client"]
```

Các giới hạn cần có:

1. **Max frame length**: chặn message quá lớn trước khi tạo job.
2. **Max in-flight theo Channel/user**: giảm tác động client gửi nhiều request.
3. **Bounded global executor queue**: tránh vô hạn queued references.
4. **Memory budget**: đôi khi giới hạn **tổng bytes** quan trọng hơn số lượng tasks.
5. **Deadline/timeout**: tránh giữ buffer vô hạn khi dependency treo.
6. **Backpressure inbound**: tạm ngừng `AUTO_READ` hoặc chỉ gọi `read()` khi còn quota, nhưng nhớ một đợt đọc có thể phát nhiều frames.
7. **Backpressure outbound**: theo dõi `Channel.isWritable()`/`WRITE_BUFFER_WATER_MARK`, giới hạn producer, không coi write future success là application ACK.
8. **Metrics**: ref-count leaks, job queue wait, in-flight bytes, rejected tasks, p95/p99 latency, direct memory.

Một queue có hạn mức **256 task** trong ví dụ vẫn chỉ là ví dụ; giới hạn thực tế phải dựa trên kích thước frame, bộ nhớ và thời gian worker.

## 15. `EmbeddedChannel`: kiểm thử retain sống qua callback

`EmbeddedChannel` cho phép kiểm thử handler/pipeline trong bộ nhớ. Thay vì tạo thread thật và dùng `Thread.sleep()` để đợi, có thể dùng một executor giả lập chỉ **giữ Runnable** để điều khiển chính xác thời điểm job chạy.

Đặt các test sau cùng package với `AsyncRetainedBufferServer`, yêu cầu Netty 4.x + JUnit Jupiter.

### 15.1. Executor có thể chủ động chạy task

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    final Deque<Runnable> jobs = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        jobs.addLast(task); // Chưa chạy ngay.
    }

    Runnable takeNext() {
        return jobs.removeFirst();
    }
}
```

Executor này chỉ dùng trong test trên một thread; nó không tự bảo đảm thread safety cho queue và không mô phỏng scheduler production.

### 15.2. Test nguồn đã auto-release, job vẫn giữ buffer

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class AsyncRetainedBufferServerTest {
    @Test
    void retainedInputSurvivesHandlerCallbackAndIsReleased() {
        QueuedExecutor queue = new QueuedExecutor();
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(queue)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);

        try {
            channel.writeInbound(input);

            // Handler đã return, base auto-release reference inbound.
            // Nhưng job còn một reference do retain().
            assertEquals(1, input.refCnt());
            assertNull(channel.readOutbound());

            // Chạy job có kiểm soát, không cần network/thread thật.
            queue.takeNext().run();
            channel.runPendingTasks();

            // Worker đã release reference nó giữ.
            assertEquals(0, input.refCnt());

            ByteBuf response = channel.readOutbound();
            try {
                assertNotNull(response);
                // 'A'=65, 'B'=66, 'C'=67 => tổng 198.
                assertEquals("SUM:198\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            // Không release input lần nữa khi refCnt đã về 0.
            channel.finishAndReleaseAll();
        }
    }
}
```

Test dùng raw `ByteBuf` thay cho frame decoder để cô lập ownership của business handler. Với server thật, `LineBasedFrameDecoder` đứng trước handler; nếu bạn thay pipeline test, cần hiểu rằng decoder có thể tạo view/buffer khác với input ban đầu.

### 15.3. Test executor reject và giải phóng buffer

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import static org.junit.jupiter.api.Assertions.*;

class RejectedBufferJobTest {
    @Test
    void rejectionReleasesRetainedReference() {
        Executor rejectAll = task -> {
            throw new RejectedExecutionException("full");
        };

        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(rejectAll)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "X", StandardCharsets.US_ASCII);

        try {
            ch.writeInbound(input);
            ch.runPendingTasks();

            // Abandon release retained reference và base release input.
            assertEquals(0, input.refCnt());

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ERR busy\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Bộ test này bảo đảm nhánh `RejectedExecutionException` không để lại một reference của worker không bao giờ chạy.

### 15.4. Test job bị abandon trước khi chạy

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class AbandonedBufferJobTest {
    @Test
    void discardedQueuedJobReleasesExactlyOnce() {
        QueuedExecutor queue = new QueuedExecutor();
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(queue)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);

        try {
            ch.writeInbound(input);
            Runnable queued = queue.takeNext();
            assertEquals(1, input.refCnt());

            AsyncRetainedBufferServer.BufferJob task =
                (AsyncRetainedBufferServer.BufferJob) queued;

            task.abandon();
            task.run(); // Đã abandon: no-op, không double-release.
            ch.runPendingTasks();

            assertEquals(0, input.refCnt());
            assertNull(ch.readOutbound()); // Job đã hủy không có response.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này tập trung vào quyền sở hữu khi **job chưa được run**; có thể mở rộng bằng test nhiều task cùng shutdownNow, job đang chạy khi interrupt hoặc kết nối đóng trước completion.

### EmbeddedChannel không chứng minh điều gì?

- Không có socket TCP, kernel send/receive buffer, epoll/kqueue hoặc tương tác selector thực.
- Không kiểm chứng đầy đủ concurrent scheduling, thời điểm race giữa worker và close trong production.
- Không đo throughput, CPU, GC/direct memory khi hàng ngàn job giữ reference.
- Không kiểm tra TLS handshake thực tế hoặc UDP packet loss.
- Không thể thay integration test với client/server TCP thật khi cần kiểm tra backpressure, disconnect và shutdown.

## 16. Khi dùng `CompletableFuture` và callback của thư viện ngoài

Không phải task nào cũng được đưa vào `ThreadPoolExecutor.execute`. Có thể dùng `CompletableFuture` hoặc API async của database/HTTP client.

Ví dụ **sai**:

```java
CompletableFuture.supplyAsync(() -> process(msg))
    .whenComplete((result, error) -> writeResponse(ctx, result));
// Nếu msg đã auto-release, future có thể truy cập buffer hỏng.
```

Mẫu đúng về ownership:

```java
ByteBuf snapshot = msg.copy();

try {
    CompletableFuture.supplyAsync(() -> {
        try {
            return process(snapshot);
        } finally {
            snapshot.release();
        }
    }, boundedExecutor).whenComplete((result, failure) -> {
        postResultToOwnerExecutor(ctx, result, failure);
    });
} catch (RejectedExecutionException rejected) {
    snapshot.release();
    rejectOverload(ctx);
}
```

`process`, `postResultToOwnerExecutor`, `rejectOverload` là thành phần minh họa; code còn cần xử lý trường hợp future/task bị **cancel trước khi chạy** hoặc executor shutdown khiến job không được thực thi. `whenComplete` không tự tạo quyền sống cho input ByteBuf. Callback có thể chạy ở worker hoặc thread hoàn tất future, **không luôn là EventLoop**.

Với API async nhận request DTO, cách dễ nhất thường là decode/copy input thành DTO riêng trước khi gọi service và không capture ByteBuf gốc. Thêm timeout/cancellation cũng phải bao gồm cleanup tài nguyên, không chỉ đánh dấu future canceled.

## 17. Debug leak, use-after-release và kiểm soát chất lượng

### Dấu hiệu thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| `IllegalReferenceCountException: refCnt: 0` trong worker | Không retain/copy input qua callback | Xem hợp đồng auto-release và thời điểm submit |
| `refCnt` mãi lớn hơn 0 sau test | Quên release job/copy hoặc task chưa chạy bị bỏ | Kiểm tra từng nhánh reject/cancel/shutdown |
| Direct memory tăng dù heap ổn | Buffer pooled/direct còn được giữ | Quan sát queue, in-flight bytes, leak detection |
| Dữ liệu worker bị “đổi” bất thường | Shared backing bytes bị mutation | Kiểm tra retain/view vs copy và thread ownership |
| Lỗi chỉ xuất hiện khi load cao | Queue delay lộ race/lifetime bug | Dùng executor có thể điều khiển thứ tự trong test |
| Server ngừng đọc dù job đã xong | In-flight permit không trả hoặc quên resume | Kiểm tra callback post về EventLoop |
| Close client rồi vẫn giữ nhiều buffers | Pending tasks không hủy/drain | Theo dõi task ownership khi channelInactive |
| Chạy `shutdownNow` rồi tăng memory | Queued jobs bị bỏ không gọi `finally` | Release tài nguyên của Runnable trả về |
| Worker release input sau `ctx.writeAndFlush(input)` | Đã bàn giao outbound, double-release | Không release sau transfer ownership |
| Leak detector không báo nhưng vẫn OOM | Task giữ reference hợp lệ quá lâu | Giới hạn queue/bytes và timeout |

### Leak detection của Netty

Netty có `ResourceLeakDetector` để hỗ trợ phát hiện các đối tượng reference-counted bị bỏ mà chưa release. Với môi trường kiểm thử có thể cân nhắc mức `ADVANCED` hoặc `PARANOID` theo nhu cầu; mức càng cao thường càng tốn overhead. Không bật logging/leak detector quá nặng ở tải production mà chưa đo ảnh hưởng.

Gợi ý khi debug:

- Đếm số `retain`/`release` theo đường ownership, không dựa vào “biến đã ra khỏi scope”.
- Tạo unit test với executor **không chạy job ngay** để ép callback return trước worker.
- Kiểm tra `refCnt()` trước và sau nhưng **không truy cập nội dung buffer khi refCnt==0**.
- Quan sát allocator, heap/direct memory, queue wait và số task bị drop.
- Dùng `touch("queued for business")` ở vị trí phù hợp nếu leak tracker hỗ trợ ghi nhận hint.
- Khi dùng `ByteToMessageDecoder` hoặc retained view, điều tra reference của backing/cumulation thay vì chỉ nhìn lớp wrapper.
- Ưu tiên thiết kế cleanup theo owner thay vì cố chữa bằng release rải rác.

### Phân biệt leak với retention

**Leak:** Reference lẽ ra phải release nhưng bị bỏ quên.

**Retention hợp lệ nhưng quá lâu:** Buffer vẫn được task đang chờ dùng một cách hợp lệ; refCnt không sai, nhưng queue sâu làm giữ bộ nhớ quá nhiều. Cả hai có thể gây OOM, nhưng giải pháp khác nhau: leak cần cân bằng release; retention cần hạn mức, timeout và backpressure.

## 18. TLS, UDP và dữ liệu nhạy cảm

### TLS trên TCP

`SslHandler` xử lý handshake, mã hóa/giải mã; application handler thường nhận **plaintext ByteBuf** sau TLS và framing. Nếu retain buffer để worker xử lý, worker đang sở hữu dữ liệu plaintext đó. Nếu copy snapshot, bản sao có thể chứa token, mật khẩu hoặc nội dung nhạy cảm.

- Không log payload tùy tiện.
- Không cho telemetry/audit queue giữ snapshot vô hạn.
- Release buffer đúng không tương đương zeroize byte nhạy cảm.
- TLS records không trùng với application frame; vẫn dùng frame decoder.
- Khi handshake lỗi/Channel đóng, job đã offload vẫn cần cleanup reference.

### UDP `DatagramPacket`

UDP Netty thường dùng `DatagramChannel`, inbound message là `DatagramPacket` có content `ByteBuf` và metadata địa chỉ. Nếu worker cần giữ payload:

```java
DatagramPacket packet = ...; // Inbound message.
ByteBuf independent = packet.content().copy();
// Cần lưu sender/recipient riêng nếu worker cần thông tin địa chỉ.
```

`copy` giữ bytes độc lập, không tự sao chép đầy đủ thông tin địa chỉ hoặc tạo datagram packet mới. Nếu giữ `packet.retain()`, worker còn sở hữu message reference-counted và phải release packet đúng cách khi xử lý xong. Không đồng thời release cả packet đã transfer và content mà packet quản lý như hai reference độc lập nếu chưa retain thêm.

UDP không có TCP receive-window flow control; khi không đọc kịp, datagram có thể bị drop. Worker queue nên có hạn mức và chính sách quá tải rõ ràng.

## 19. Sai lầm phổ biến và cách sửa

1. **“Có biến Java trỏ tới ByteBuf thì bytes còn sống.”** Sai: khi `refCnt` về 0, quyền truy cập không còn hợp lệ.
2. **“SimpleChannelInboundHandler không release input.”** Sai với message khớp kiểu và autoRelease mặc định.
3. **“Gọi `retain` xong có thể release ở bất kỳ thread nào, ngay lập tức.”** Sai: reference phải còn sống tới khi owner cuối thật sự dùng xong.
4. **“`retain()` biến buffer thành immutable.”** Sai: chỉ kéo dài lifetime, không chống mutation.
5. **“`retainedSlice` là bản copy.”** Sai: nó chia sẻ backing bytes.
6. **“Cứ submit job xong thì release reference đã retain trong handler.”** Sai: job cần reference đó tới khi xử lý xong.
7. **“Executor reject thì job sẽ tự chạy `finally`.”** Sai: job chưa chạy nên handler phải cleanup.
8. **“`shutdownNow()` sẽ release ByteBuf trong các Runnable bị bỏ.”** Sai: phải xử lý queued tasks trả về.
9. **“Cancel future là có thể release input ngay, kể cả worker đang đọc.”** Sai: tránh use-after-release.
10. **“Channel đóng sẽ tự release mọi ByteBuf đang nằm trong business queue.”** Sai: queue/application giữ ownership riêng.
11. **“`ByteBuf.copy()` không cần release.”** Sai: bản copy vẫn thường dùng reference counting.
12. **“Không thấy leak detector báo tức không có vấn đề bộ nhớ.”** Sai: retention hợp lệ vẫn có thể quá lớn.
13. **“Bật `AUTO_READ=false` thì không cần giới hạn in-flight.”** Sai: một read cycle có thể phát nhiều messages.
14. **“Gọi `EventLoop.execute` để chạy JDBC blocking.”** Sai: vẫn block EventLoop; cần worker pool riêng.
15. **“Worker được phép sửa mọi state handler vì nó sở hữu ByteBuf.”** Sai: quyền sở hữu buffer và state của Channel là hai vấn đề khác nhau.
16. **“Forward ByteBuf outbound rồi release trong worker cho chắc.”** Sai nếu ownership đã chuyển cho Netty.
17. **“Write future success nghĩa là client đã xử lý request.”** Sai: cần ACK ứng dụng nếu có yêu cầu đó.
18. **“Nhánh thành công không leak thì cancellation chắc cũng an toàn.”** Sai: phải test từng nhánh bất đồng bộ.
19. **“Retain một view nhỏ không ảnh hưởng memory lớn.”** Sai: nó có thể giữ backing allocation lớn.
20. **“ByteBuf direct là thread-safe.”** Sai: vị trí vùng nhớ không quyết định an toàn concurrent mutation.

## 20. Bài tập thực hành

### Bài A — Lập bảng refCnt theo thời điểm

Một `SimpleChannelInboundHandler<ByteBuf>` nhận `msg` refCnt=1, gọi `msg.retain()` rồi submit worker. Viết ra refCnt sau:

1. Sau retain;
2. Sau handler return/auto-release;
3. Khi worker bắt đầu;
4. Sau worker release.

Giải thích thay đổi nếu executor reject trước khi enqueue.

### Bài B — So sánh retain và copy

Cho `ByteBuf` ban đầu chứa `"HELLO"`. Tạo một reference `retain()` và một bản `copy()`. Khi còn hợp lệ, sửa một byte trong original rồi quan sát:

- Retained reference nhìn thấy gì?
- Copied snapshot nhìn thấy gì?
- Ai release mỗi reference?
- Nếu original chứa 1 MiB nhưng worker chỉ cần 16 byte, lựa chọn nào giúp hạn chế giữ backing allocation?

### Bài C — Kiểm thử queue chưa chạy

Dùng `QueuedExecutor` trong mục 15, submit một job rồi **không chạy ngay**. Xác minh refCnt=1 sau callback auto-release. Gọi `abandon()` và kiểm tra refCnt về 0, sau đó gọi `run()` để chứng minh không double-release.

### Bài D — Thêm giới hạn tổng bytes in-flight

Mở rộng `RetainedChecksumHandler` bằng memory budget, không chỉ đếm số requests. Với payload kích thước khác nhau, giới hạn tổng `readableBytes` của các jobs đang giữ trong worker queue. Khi job finish/reject/cancel, trả lại đúng lượng bytes. Đảm bảo tất cả thao tác state diễn ra trên owner executor.

### Bài E — Hoàn thiện shutdown

Mô phỏng ba job: một đang chạy, hai đang queue. Gọi shutdownNow; sử dụng danh sách `Runnable` được trả về để abandon hai job chưa chạy. Xác nhận worker đang chạy release trong `finally` sau khi hoàn tất hoặc bị interrupt, và queued jobs không bao giờ trở thành memory leak.

### Bài F — Kết nối đóng giữa xử lý

Dùng `EmbeddedChannel`, submit job chứa buffer đã retain, đóng Channel trước khi job chạy; sau đó cho job chạy. Xác nhận response không được ghi, reference được release và in-flight không tăng mãi. Bổ sung integration test TCP thật cho trường hợp disconnect chậm.

### Bài G — TLS và dữ liệu nhạy cảm

Thiết kế pipeline `SslHandler → framing → protocol → business`. Worker cần đối chiếu một token. So sánh cách truyền ByteBuf plaintext, `copy()`, mảng bytes riêng và DTO chứa chỉ dữ liệu cần thiết. Xác định chính sách logging, retention và cleanup phù hợp.

### Câu hỏi ôn tập

1. Vì sao GC của Java không bảo đảm ByteBuf ref-counted còn sử dụng được?
2. `retain()` và `release()` làm gì với `refCnt`?
3. `SimpleChannelInboundHandler<ByteBuf>` auto-release lúc nào?
4. Một worker đọc buffer sau callback thì phải giữ ownership thế nào?
5. `retain()` có tạo bản sao bytes không?
6. `retainedSlice()` khác `copy(index,len)` thế nào?
7. Vì sao gọi `msg.release()` ở cuối handler sau khi đã retain cho worker có thể sai?
8. Điều gì phải làm khi `ThreadPoolExecutor.execute(...)` từ chối?
9. Vì sao `shutdownNow()` có thể làm leak queued ByteBuf jobs?
10. Làm sao tránh release buffer khi worker vẫn đang sử dụng?
11. Vì sao job hoàn thành sau Channel close vẫn phải release input?
12. Khi nào nên post completion về `ctx.executor()`?
13. Nếu kết quả là ByteBuf, ai release sau khi gọi `ctx.writeAndFlush(output)`?
14. `ByteBuf.copy()` có cần release không?
15. Vì sao một retained slice nhỏ có thể giữ bộ nhớ backing lớn?
16. Có thể dùng `EmbeddedChannel` kiểm thử leak/timing nào, và còn cần TCP integration test ở đâu?
17. `AUTO_READ=false` có tự bảo đảm hard limit một request không?
18. Nếu callback nghiệp vụ ném exception, cleanup buffer nên đặt ở đâu?
19. TLS plaintext snapshot cần thêm chính sách nào?
20. Reference count đúng có đủ ngăn OOM khi queue quá sâu không?

## 21. Ghi nhớ

**Truyền `ByteBuf` sang tác vụ bất đồng bộ là chuyển quyền sở hữu dữ liệu qua ranh giới thời gian và thread.** Trước khi inbound handler trả về, phải **`retain()` hoặc tạo snapshot `copy()`/`byte[]`** nếu worker cần dùng dữ liệu về sau. Với retain, reference của worker được release **một lần khi worker thật sự dùng xong**; với copy, bản copy có vòng đời riêng và cũng phải release. Nếu submit bị từ chối hoặc queued job bị hủy trước khi chạy, owner của task phải cleanup vì `finally` trong `run` không được gọi. Đóng Channel, timeout hay shutdown không miễn trách nhiệm release. Đưa phần completion về executor sở hữu Channel/handler, giới hạn số request và số bytes trong queue, xử lý backpressure, và kiểm thử success/reject/cancel/close bằng `EmbeddedChannel` rồi bổ sung integration test TCP/TLS thực.

