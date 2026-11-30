# Thread safety khi handler được gọi qua nhiều bộ thực thi

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Chương **Thiết kế Handler** đặt ra một câu hỏi quan trọng: **khi handler chạy ở EventLoop, ở một `EventExecutorGroup` riêng hoặc gửi việc sang thread pool, ai được phép đọc/ghi trạng thái và làm sao giữ kết quả đúng thứ tự?**

Nhiều ứng dụng Netty ít dùng khóa trong handler mà vẫn an toàn, vì các callback trên một EventLoop được thực thi tuần tự. Tuy nhiên, điều này **không có nghĩa mọi handler luôn chạy trên cùng một thread, mọi đối tượng trong pipeline đều thread-safe, hoặc việc chuyển sang executor khác tự động bảo toàn thứ tự hoàn thành**. Một handler có thể được chia sẻ giữa nhiều Channel; một Channel có thể có handler chạy trên executor khác EventLoop; callback của công việc bất đồng bộ có thể quay lại sau khi Channel đã đóng. Chúng ta cần thiết kế ranh giới sở hữu trạng thái rõ ràng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa `channel.eventLoop()`, `ctx.executor()`, `DefaultEventExecutorGroup` và thread pool do ứng dụng tự quản lý.
2. Xác định lúc nào state của handler có thể được truy cập tuần tự, lúc nào có nguy cơ data race, visibility bug hoặc lost update.
3. Chọn đúng giữa handler instance theo Channel, handler `@Sharable` không trạng thái, object immutable và trạng thái dùng chung có đồng bộ.
4. Bàn giao kết quả từ executor khác về executor sở hữu state bằng `execute(...)` mà không chặn EventLoop.
5. Phân biệt thứ tự byte TCP, thứ tự callback, thứ tự enqueue task và thứ tự hoàn tất của tác vụ bất đồng bộ.
6. Quản lý `ByteBuf`/reference counting an toàn khi gửi dữ liệu sang worker pool, kể cả lúc lỗi hoặc đóng kết nối.
7. Thiết kế giới hạn queue/in-flight và backpressure để thread safety không đánh đổi lấy rò rỉ bộ nhớ.
8. Xây dựng demo Netty TCP có xử lý ngoài EventLoop nhưng ghi phản hồi theo thứ tự request; kiểm thử bằng `EmbeddedChannel`.

## 2. Vì sao handler dễ gặp lỗi đồng thời?

Một pipeline có thể chứa decoder, auth handler, business handler, encoder, `SslHandler` và logger. Nếu mỗi handler chỉ sửa state riêng trong callback tuần tự, việc suy luận khá đơn giản. Vấn đề xuất hiện khi **cùng một object hoặc cùng một trạng thái** được truy cập từ nhiều execution context.

Các trường hợp điển hình:

- Dùng **cùng một handler instance** có field `int counter` cho mọi kết nối ở nhiều EventLoop.
- Trong `channelRead(...)`, gọi API bất đồng bộ; callback chạy trên thread pool và sửa trực tiếp state của Channel.
- Đặt business handler vào `DefaultEventExecutorGroup` nhưng handler trước/sau vẫn ở Channel EventLoop; cả hai cùng cập nhật một `ConnectionContext`.
- Giữ `ByteBuf` từ `SimpleChannelInboundHandler.channelRead0(...)` rồi dùng sau khi callback đã trả về và buffer bị release.
- Nhiều producer từ nhiều thread gọi `writeAndFlush(...)` và ngầm cho rằng thứ tự bắt đầu các lời gọi chính là thứ tự message trên mạng.
- Khi disconnect và reconnect, callback của Channel cũ đến muộn, xóa state hoặc gửi kết quả sang Channel mới.

Khi thấy một lỗi kiểu “đôi lúc mới xảy ra”, hãy xác định **Channel nào**, **handler instance nào**, **executor nào** và **state nào** đang bị truy cập, thay vì vội thêm `synchronized` quanh mọi thứ.

## 3. Execution model mặc định của Netty

Với Java NIO transport thường dùng, `NioEventLoopGroup` quản lý các `NioEventLoop`. Mỗi Channel đã đăng ký được gắn với một EventLoop; một EventLoop có thể quản lý nhiều Channel. Theo cấu hình pipeline mặc định, callback của handler không gắn executor khác sẽ chạy trên EventLoop của Channel.

```mermaid
flowchart TB
    Group["NioEventLoopGroup"]
    E1["EventLoop #1<br/>một thread xử lý lần lượt"]
    E2["EventLoop #2<br/>một thread xử lý lần lượt"]
    A["Channel A / pipeline A"]
    B["Channel B / pipeline B"]
    C["Channel C / pipeline C"]
    Group --> E1
    Group --> E2
    E1 --> A
    E1 --> B
    E2 --> C
```

**Bảo đảm hữu ích:** hai callback chạy **trên chính một EventLoop** không thực thi đồng thời trên hai thread của EventLoop đó. State chỉ được sửa trên EventLoop này có thể thiết kế theo mô hình *thread confinement*, thường không cần khóa nội bộ cho các phép cập nhật đơn giản.

**Giới hạn của bảo đảm:**

- Một EventLoop phục vụ nhiều Channel; handler xử lý quá lâu sẽ trì hoãn các Channel còn lại.
- Hai Channel có thể nằm trên hai EventLoop, nên callback có thể chạy đồng thời.
- Cùng một object handler dùng lại cho nhiều Channel không tự an toàn: các Channel khác nhau có thể gọi nó song song.
- Handler được gắn executor riêng có thể không chạy trên Channel EventLoop.
- Thread khác có thể gọi API của Channel; Netty điều phối I/O, **không tự đồng bộ mọi object nghiệp vụ** được bạn giữ trong handler/attribute.

### Cách kiểm tra context đang thực thi

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    System.out.println(
        "On channel EventLoop = " +
        ctx.channel().eventLoop().inEventLoop()
    );
    System.out.println(
        "On this handler executor = " +
        ctx.executor().inEventLoop()
    );

    ctx.fireChannelRead(message);
}
```

Trong pipeline NIO mặc định, cả hai thường là `true`. Nếu handler được gắn vào `DefaultEventExecutorGroup`, `ctx.executor().inEventLoop()` có thể là `true` trong khi `channel.eventLoop().inEventLoop()` là `false`.

Chỉ kiểm tra `Thread.currentThread().getName()` để log; **không dùng tên thread làm cơ chế xác định đúng executor**, vì tên có thể thay đổi.

## 4. EventLoop khác với executor của một handler

`ChannelHandlerContext` đại diện cho vị trí một handler trong pipeline và cung cấp `ctx.executor()`. Với `pipeline.addLast(handler)`, executor của handler thường là Channel EventLoop. Nhưng ta có thể chỉ định một nhóm executor riêng:

```java
EventExecutorGroup offloadGroup = new DefaultEventExecutorGroup(4);

// Bên trong ChannelInitializer:
ch.pipeline()
    .addLast("decoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast(offloadGroup, "business", new BusinessHandler());
```

`BusinessHandler` ở đây là lớp minh họa do ứng dụng định nghĩa. `offloadGroup` cần được tạo bởi component sở hữu server, dùng lại phù hợp và shutdown khi ứng dụng kết thúc. Không tạo một nhóm thread mới cho mỗi message.

Sơ đồ pipeline trộn executor:

```mermaid
flowchart LR
    IO["Channel EventLoop<br/>transport/read"]
    D["Decoder<br/>EventLoop"]
    Q["Queue sự kiện tới executor khác"]
    H["BusinessHandler<br/>DefaultEventExecutorGroup"]
    R["Outbound/transport<br/>Channel EventLoop"]
    IO --> D --> Q --> H --> R
```

| Thành phần | Executor thường dùng | Trách nhiệm |
|---|---|---|
| `channel.eventLoop()` | EventLoop gắn với Channel | I/O, registration, task của Channel |
| `ctx.executor()` | EventExecutor gắn với **handler context** | Callback và task của context đó |
| `DefaultEventExecutorGroup` | Nhóm EventExecutor chuyên biệt | Chạy những handler được gắn với group |
| `ExecutorService` của ứng dụng | Thread pool do ứng dụng quản lý | Công việc CPU/blocking ngoài pipeline, nếu được giới hạn |
| `CompletableFuture` callback | Tùy dạng callback và executor đã cung cấp | Không mặc định là Channel EventLoop |

**Một Channel vẫn có một EventLoop transport** ngay cả khi có handler chạy trong executor khác. Do đó không được khẳng định “mỗi handler của một Channel đều chạy trên cùng một thread”.

### Sự kiện của handler trong DefaultEventExecutorGroup có còn theo thứ tự?

Khi dùng `DefaultEventExecutorGroup` theo cấu hình thông thường, Netty chọn executor cho handler context và tuần tự hóa các sự kiện được chuyển đến context đó. Điều này giúp bảo toàn thứ tự **các event đi vào cùng handler context** theo đường pipeline đã phát chúng.

Nhưng điều đó **không bảo đảm**:

- Kết quả `CompletableFuture`/DB/HTTP mà handler tự tạo sẽ hoàn tất theo thứ tự request.
- Hai handler ở hai executor khác nhau có thể sửa cùng một object mutable mà không có phối hợp.
- Hai Channel dùng chung một handler `@Sharable` được gọi tuần tự với nhau.
- Một `UnorderedThreadPoolEventExecutor` hoặc executor không có hợp đồng tuần tự giống `DefaultEventExecutorGroup` sẽ luôn giữ ordering mà giao thức cần.

Khi lựa chọn executor khác, phải kiểm tra **hợp đồng ordering của executor** và thiết kế bảo đảm ở tầng ứng dụng nếu cần.

## 5. Thread confinement: một nơi sở hữu state

Cách đơn giản nhất để tránh data race là thống nhất: **mọi thao tác đọc/sửa một object mutable thuộc Channel được thực hiện trên cùng execution context**.

Ví dụ state trong handler riêng cho mỗi Channel:

```java
public final class PerChannelCounter
        extends SimpleChannelInboundHandler<String> {

    private long messages; // instance này chỉ nằm trong một Channel.

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String value) {
        messages++;
        System.out.printf("channel=%s count=%d value=%s%n",
            ctx.channel().id().asShortText(), messages, value);
    }
}
```

Khi `new PerChannelCounter()` được tạo trong `ChannelInitializer.initChannel(...)` cho **từng child Channel**, và state chỉ được cập nhật qua callback chạy trên cùng context, phép tăng `messages++` không gặp cạnh tranh giữa callback của chính instance đó.

Ngược lại:

```java
// SAI: một handler mutable instance dùng lại cho mọi Channel.
PerChannelCounter oneHandler = new PerChannelCounter();

serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(oneHandler);
    }
});
```

Ngoài vấn đề race, Netty còn có ràng buộc một handler không được phép thêm vào nhiều pipeline trừ khi được thiết kế `@Sharable` phù hợp. Vì vậy, cách sửa không phải chỉ “đánh dấu `@Sharable`” mà là **tạo handler mới cho mỗi Channel** hoặc làm lại thiết kế thành stateless/thread-safe thật sự.

### State trong Channel attribute

`channel.attr(AttributeKey<T>)` là nơi lưu metadata theo Channel:

```java
static final AttributeKey<ConnectionState> STATE_KEY =
    AttributeKey.valueOf("lesson.netty.handler.connection-state");

// Trong channelActive của một handler:
ctx.channel().attr(STATE_KEY).set(new ConnectionState());

// Trong callback khác cùng Channel:
ConnectionState state = ctx.channel().attr(STATE_KEY).get();
```

Cùng một key dùng được ở nhiều Channel, nhưng **slot giá trị thuộc từng Channel**. Tuy nhiên, nếu bạn đặt cùng **một object `ConnectionState`** vào attr của nhiều Channel thì lại chia sẻ mutable state.

Các thao tác `Attribute.compareAndSet` hay `getAndSet` chỉ có tính nguyên tử ở **giá trị tham chiếu của slot**; chúng không làm các field bên trong `ConnectionState` tự an toàn khi nhiều thread cùng sửa.

## 6. Data race, visibility và lost update

Một ví dụ đơn giản:

```java
private int counter;

// Thread A:
counter++;

// Thread B:
counter++;
```

`counter++` gồm đọc, tăng và ghi. Hai thread có thể đọc cùng giá trị ban đầu rồi cùng ghi lại, khiến **mất một lần tăng** (*lost update*).

Ngoài ra, nếu một thread ghi field còn thread khác đọc mà không có quan hệ *happens-before* phù hợp, Java Memory Model không bảo đảm thread đọc thấy giá trị mới theo cách ứng dụng mong đợi.

Các giải pháp không thể hoán đổi tùy tiện:

| Kỹ thuật | Dùng khi nào | Giới hạn |
|---|---|---|
| **Thread confinement** | State theo Channel chỉ được chạm trên một EventLoop/executor | Phải bảo đảm mọi callback khác thread gửi command về owner |
| **Immutable message/DTO** | Truyền dữ liệu giữa executors không cần sửa lại | Object chứa tham chiếu đến mutable collection vẫn có thể không thật immutable |
| `volatile` | Cờ/state đơn giản cần visibility giữa thread | Không biến `counter++` thành nguyên tử |
| `AtomicInteger` / `AtomicLong` | Counter hoặc cập nhật nguyên tử đơn giản được chia sẻ | Không đảm bảo bất biến phối hợp giữa nhiều field |
| `synchronized` / `Lock` | State thực sự chia sẻ và nhiều bước phải nguyên tử | Không khóa lâu hoặc chờ I/O trên EventLoop |
| **Actor/queue/owner executor** | Nhiều nguồn gửi command tới một nơi tuần tự hóa | Phải giới hạn queue, xử lý lỗi và shutdown |
| DB transaction / distributed coordination | Bất biến trên nhiều process/node | Không giải quyết bằng khóa JVM hoặc EventLoop |

Ví dụ một metric tổng toàn server:

```java
private static final AtomicLong TOTAL_MESSAGES = new AtomicLong();

// Có thể được gọi đồng thời bởi nhiều Channel.
TOTAL_MESSAGES.incrementAndGet();
```

Atomic counter phù hợp cho metric giản đơn. Nhưng nếu muốn bảo đảm bất biến “số dư không âm và tổng hai tài khoản nhất quán”, một `AtomicLong` ở mỗi field không đủ; cần giao thức cập nhật/transaction thích hợp.

**Quy tắc:** trước khi thêm khóa, thử trả lời “có thể đổi thiết kế để chỉ một executor sở hữu state này không?”. Khi có thể, cách đó thường dễ review và ít nguy cơ chặn EventLoop hơn.

## 7. `@Sharable` là hợp đồng của tác giả handler, không phải khóa tự động

Netty cho phép đánh dấu handler có thể thêm vào nhiều pipeline bằng annotation `@ChannelHandler.Sharable` (thường import là `@Sharable`).

Một handler stateless điển hình:

```java
import io.netty.channel.ChannelHandler.Sharable;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@Sharable
public final class StatelessLoggingHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Connected: " +
            ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }
}
```

Không có mutable instance field ở handler này; nó chỉ đọc thông tin của Channel hiện tại. Đó là một mô hình có thể chia sẻ.

Ngược lại, cách sau không an toàn:

```java
@Sharable
public final class UnsafeSharedCounter
        extends ChannelInboundHandlerAdapter {

    private long count;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        count++; // Hai Channel khác EventLoop có thể gọi đồng thời!
        ctx.fireChannelRead(msg);
    }
}
```

Việc ghi `@Sharable` **không tự biến `count++` thành thread-safe**. Nếu thật sự cần tổng số message, có thể dùng `AtomicLong` hoặc aggregator độc lập; nếu cần đếm **theo client**, giữ counter trong handler riêng/attribute theo Channel.

### Quy tắc quyết định có dùng @Sharable hay không

1. Handler không giữ mutable instance state, hoặc tất cả mutable state dùng chung đều được đồng bộ đúng cách?
2. Handler có giữ `ByteBuf`/`ChannelHandlerContext`/`Channel` của client trước trong field rồi ghi đè khi client mới đến?
3. Callback có thể chạy đồng thời từ nhiều Channel khác EventLoop?
4. Nếu handler có cache dùng chung, cache có giới hạn, có hợp đồng thread-safe và cleanup phù hợp?
5. Có giữ tài nguyên per-connection bên trong một singleton không?

Nếu chưa trả lời chắc chắn, **tạo handler instance mới cho mỗi Channel** là lựa chọn an toàn hơn.

## 8. Bàn giao từ EventLoop sang worker pool rồi quay lại

Một pattern phổ biến:

```mermaid
sequenceDiagram
    participant C as TCP Channel
    participant E as EventLoop
    participant P as Bounded worker pool
    C->>E: channelRead(request)
    E->>E: validate, assign requestId, check quota
    E->>P: submit immutable snapshot
    E-->>C: tiếp tục phục vụ I/O
    P->>P: tính toán / blocking API
    P-->>E: execute(result command)
    E->>E: check active/generation, update state
    E->>C: writeAndFlush(response)
```

Mấu chốt:

- **Trước khi offload**, đọc đủ dữ liệu cần dùng; nếu inbound là `ByteBuf` có reference counting thì copy hoặc `retain` đúng cách.
- **Worker thread** xử lý snapshot độc lập, không sửa trực tiếp handler state, `Channel.attr(...)` object mutable hay codec state.
- **Khi hoàn tất**, chuyển một command/immutable result về **executor sở hữu state**, ví dụ `ctx.executor().execute(...)` nếu chính context handler đó là owner, hoặc `channel.eventLoop().execute(...)` nếu state được quy ước thuộc Channel EventLoop.
- **Kiểm tra vòng đời**: Channel có thể đóng, request timeout, user logout hoặc reconnect khi worker đang chạy.
- **Không dùng executor không giới hạn**: queue và số task phải có quota, chính sách reject, deadline và hủy.
- **Không chờ future bằng `sync()`/`await()` trên EventLoop**. Worker pool có thể blocking khi thực sự cần, nhưng không được giữ khóa/đợi không giới hạn.

Ví dụ pseudocode về state ownership:

```java
// Trong handler chạy trên Channel EventLoop:
long requestId = nextRequestId++;
byte[] inputCopy = copyInputSafely(message);

try {
    boundedPool.execute(() -> {
        Result result = computeWithoutTouchingChannelState(inputCopy);

        // Completion về một owner executor thống nhất.
        ctx.channel().eventLoop().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (!requestIsStillCurrent(requestId)) {
                return;
            }

            applyResultAndWrite(ctx, requestId, result);
        });
    });
} catch (RejectedExecutionException overloaded) {
    rejectOrCloseConnection(ctx, overloaded);
}
```

`copyInputSafely`, `computeWithoutTouchingChannelState`, `requestIsStillCurrent`, `applyResultAndWrite` và `rejectOrCloseConnection` là **API giả lập của ứng dụng**. Không xem đoạn này là class Java độc lập. Trong mã thật, còn cần try/catch cho lỗi tính toán, xử lý executor đã shutdown, hủy task và cleanup.

### Nên chọn ctx.executor() hay channel.eventLoop()?

**Không có câu trả lời cố định cho mọi handler.** Phải chọn **owner của state**.

- Nếu handler không bị offload và state chỉ được sửa trong handler đó, hai executor thường trùng nhau.
- Nếu handler được thêm qua `pipeline.addLast(offloadGroup, handler)`, `ctx.executor()` là executor riêng của handler, còn `channel.eventLoop()` điều phối I/O. Khi chọn state thuộc handler executor, gửi completion về **`ctx.executor()`**.
- Nếu nhiều handler cần dùng state cùng một Channel và quy định state thuộc EventLoop, **không** sửa state đó trực tiếp từ handler offload; dùng `channel.eventLoop().execute(...)` hoặc interface message/callback nhất quán.

Điều quan trọng là **một object state mutable chỉ có một nơi được phép sửa** (hoặc phải có chiến lược đồng bộ đầy đủ), không phải chỉ lựa chọn một method theo thói quen.

## 9. Thứ tự callback khác với thứ tự hoàn tất của tác vụ

Giả sử client gửi request A rồi B trên cùng TCP connection:

```text
TCP stream:               A rồi B
Decoder phát frame:       A rồi B (nếu framing đúng)
Business handler:         bắt đầu A, bắt đầu B
Thread pool:              B xong trước A (có thể)
Completion callbacks:     B rồi A
Response ghi ngay:        B rồi A
```

TCP **bảo đảm thứ tự byte trong từng connection**, không bảo đảm phản hồi của ứng dụng phải giữ thứ tự request. EventLoop tuần tự hóa callback nhưng **không sắp xếp lại** những task hoàn tất không theo thứ tự.

Một số giao thức chấp nhận trả response ngoài thứ tự nhờ **correlation ID**; giao thức khác bắt buộc response theo thứ tự nhận. Nếu cần giữ thứ tự, phải thiết kế sequencer/reorder buffer hoặc chỉ xử lý tuần tự.

| Nhu cầu nghiệp vụ | Cách làm | Đánh đổi |
|---|---|---|
| Cho phép out-of-order response | Gắn request ID và client ghép response theo ID | Protocol phức tạp hơn, cần timeout/duplicate handling |
| Phải trả theo thứ tự request | Gán sequence khi nhận; giữ result cho đến khi mọi sequence trước hoàn tất | Dễ bị head-of-line blocking |
| Yêu cầu xử lý tuần tự tuyệt đối | Giới hạn mỗi Channel một in-flight request | Ít song song |
| Cần thứ tự giữa **nhiều Channel** | Partition owner, sequencer/transaction ở tầng nghiệp vụ | Tăng độ phức tạp, không tự có từ EventLoop |

**Reorder buffer phải hữu hạn:** nếu request số 1 bị treo, kết quả 2…N không thể được giữ trong RAM vô thời hạn. Cần trần in-flight/byte và deadline.

## 10. ByteBuf qua thread khác: ownership và reference counting

`ByteBuf` của Netty có thể sử dụng bộ nhớ direct/pooled và cơ chế reference counting. Thread safety và vòng đời bộ nhớ là **hai yêu cầu riêng**: ngay cả khi mọi truy cập đều nằm trên một thread, bạn vẫn có thể đọc sau release; ngược lại giữ reference count đúng chưa làm các phép sửa reader/writer index từ hai thread an toàn.

### Sai: giữ message tự release sau channelRead0

```java
// Trong SimpleChannelInboundHandler<ByteBuf>.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // SAI: msg có thể đã bị release ngay sau callback này.
        process(msg);
    });
}
```

`SimpleChannelInboundHandler<ByteBuf>` mặc định có `autoRelease=true`; khi `channelRead0` trả về, handler tự release inbound message đã xử lý. Worker có thể gặp `IllegalReferenceCountException` hoặc đọc dữ liệu không còn thuộc quyền sở hữu.

### Cách 1 — Copy sang object do ứng dụng sở hữu

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workerPool.execute(() -> {
            Result result = process(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    handleResult(ctx, result);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close();
    }
}
```

`Result`, `process` và `handleResult` là thành phần ứng dụng minh họa. `byte[]` là snapshot độc lập với reference count của Netty, đơn giản cho việc truyền qua executor khác. **Nhưng copy cũng tiêu thụ RAM:** đặt trần kích thước message và giới hạn số tác vụ đang giữ snapshot.

### Cách 2 — Retain và release có chủ đích

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate(); // Sở hữu thêm một reference.

    try {
        workerPool.execute(() -> {
            try {
                // Chỉ đọc khi worker là owner của reference này.
                processWithoutMutatingSharedIndexes(held);
            } finally {
                held.release(); // Cân bằng retain dù thành công hay lỗi.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        held.release(); // Task chưa nhận ownership.
        ctx.close();
    }
}
```

`processWithoutMutatingSharedIndexes` là hàm minh họa do ứng dụng định nghĩa. `retainedDuplicate()` cho view riêng về index nhưng **có thể chia sẻ nội dung bộ nhớ** với buffer gốc. Nếu bên khác có thể sửa vùng byte đó, không được coi là immutable snapshot; cần copy hoặc quy tắc ownership tránh ghi đồng thời.

Đối với thao tác `write/flush`, sau khi chuyển quyền sở hữu message vào outbound pipeline, **không release lại cùng reference một cách vô điều kiện**. Khi đóng Channel, những buffer **vẫn do queue ứng dụng giữ** phải được giải phóng theo chính sách cleanup, không trông chờ Netty tự giải phóng một queue mà nó không sở hữu.

## 11. Ví dụ hoàn chỉnh: TCP handler offload nhưng trả response theo thứ tự

Ví dụ này minh họa **worker pool riêng** thay vì gắn toàn bộ handler vào `DefaultEventExecutorGroup`: tất cả state per-connection nằm trên Channel EventLoop, công việc giả lập chậm được đẩy sang pool hữu hạn, kết quả được chuyển về EventLoop và xếp theo sequence.

**Giao thức demo:** mỗi request là một dòng UTF-8 (`slow`, `fast`, `medium`). Server có thể hoàn thành các công việc theo thứ tự **fast → medium → slow**, nhưng phản hồi cho một connection được phát theo thứ tự **seq=1 → seq=2 → seq=3**.

Đoạn mã dùng API **Netty 4.1.x**, chạy trong dự án có dependency Netty. Tạo `HandlerThreadSafetyDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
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
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class HandlerThreadSafetyDemo {
    private HandlerThreadSafetyDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup(2);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        // Hữu hạn: 2 worker threads và tối đa 16 task chờ.
        ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(16),
            new ThreadPoolExecutor.AbortPolicy()
        );

        CountDownLatch replies = new CountDownLatch(3);
        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, ioWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(128))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            // Mỗi child Channel có handler/state riêng.
                            .addLast(new OrderedReplyHandler(blockingPool));
                    }
                });

            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap clientBootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(128))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new PrintReplyHandler(replies));
                    }
                });

            client = clientBootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            // TCP byte stream, decoder sẽ tạo ba frame theo thứ tự.
            client.writeAndFlush("slow\nfast\nmedium\n").sync();

            // Chờ chỉ trên main, KHÔNG chờ trong EventLoop.
            if (!replies.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive all three responses"
                );
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            blockingPool.shutdownNow();
            blockingPool.awaitTermination(5, TimeUnit.SECONDS);

            clients.shutdownGracefully().syncUninterruptibly();
            ioWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class OrderedReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private static final int MAX_IN_FLIGHT = 8;
        private final ThreadPoolExecutor pool;

        // CHỈ được sửa từ Channel EventLoop.
        private final Map<Long, String> completed = new HashMap<>();
        private long nextAssigned = 1;
        private long nextToWrite = 1;
        private int inFlight;

        OrderedReplyHandler(ThreadPoolExecutor pool) {
            this.pool = pool;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            // Code này chạy trên Channel EventLoop theo cấu hình demo.
            if (!ctx.channel().isActive()) {
                return;
            }

            if (inFlight >= MAX_IN_FLIGHT ||
                    !ctx.channel().isWritable()) {
                System.err.println("Overloaded channel " +
                    ctx.channel().id().asShortText());
                ctx.close(); // Chính sách demo: đóng khi quá tải.
                return;
            }

            final long sequence = nextAssigned++;
            inFlight++;

            try {
                // request là String immutable, không giữ ByteBuf inbound.
                pool.execute(() -> {
                    String result;
                    try {
                        long delay = "slow".equals(request) ? 200 :
                            "medium".equals(request) ? 80 : 20;
                        // Chỉ ngủ ở WORKER POOL để minh họa latency.
                        TimeUnit.MILLISECONDS.sleep(delay);
                        result = request.toUpperCase(java.util.Locale.ROOT);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        result = "INTERRUPTED";
                    } catch (RuntimeException error) {
                        result = "ERROR";
                    }

                    final String response = result;
                    try {
                        // Trở về đúng owner EventLoop trước khi sửa state.
                        ctx.channel().eventLoop().execute(() ->
                            onCompleted(ctx, sequence, response)
                        );
                    } catch (RejectedExecutionException stopping) {
                        // EventLoop đang tắt; không còn ByteBuf giữ lại.
                    }
                });
            } catch (RejectedExecutionException overloaded) {
                // Pool chung đã hết chỗ: không block EventLoop.
                ctx.close();
            }
        }

        private void onCompleted(ChannelHandlerContext ctx,
                                 long sequence,
                                 String response) {
            // Hàm này chỉ chạy trên owner EventLoop.
            if (!ctx.channel().isActive()) {
                return;
            }

            completed.put(sequence, response);

            boolean wrote = false;
            while (completed.containsKey(nextToWrite)) {
                String ready = completed.remove(nextToWrite);
                ctx.write("seq=" + nextToWrite + " " + ready + "\n")
                    .addListener(
                        ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                    );
                nextToWrite++;
                inFlight--;
                wrote = true;
            }
            if (wrote) {
                ctx.flush(); // Gom flush cho các kết quả liên tiếp.
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Các worker chưa xong có thể trả về sau khi Channel đóng;
            // onCompleted kiểm tra isActive() trước khi chạm state.
            completed.clear();
            inFlight = 0;
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server child failed: " + cause);
            ctx.close();
        }
    }

    private static final class PrintReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private final CountDownLatch received;

        PrintReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Client got: " + response);
            received.countDown();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client failed: " + cause);
            ctx.close();
        }
    }
}
```

Đầu ra minh họa:

```text
Client got: seq=1 SLOW
Client got: seq=2 FAST
Client got: seq=3 MEDIUM
```

**Tại sao bài demo này an toàn hơn cách sửa state trên worker thread?**

1. `nextAssigned`, `nextToWrite`, `inFlight` và `completed` là mutable state **của một instance handler per-Channel**. Chỉ callback trên EventLoop chạm các biến đó.
2. Worker pool nhận `String request` không thay đổi; không giữ `ByteBuf` có thể bị auto-release.
3. Worker **không sửa** map/bộ đếm; nó chỉ gửi một command chứa `sequence` và `response` về `channel.eventLoop()`.
4. `onCompleted` chỉ xử lý nếu Channel còn active. Nếu job trả kết quả muộn sau close, state đã được dọn và callback không phát response.
5. `MAX_IN_FLIGHT` giới hạn số request đang làm việc/chờ thứ tự trên **một Channel**; `ArrayBlockingQueue` giới hạn backlog của worker pool dùng chung. Khi quá tải, demo **đóng kết nối** thay vì queue vô hạn.
6. Các phản hồi được đưa vào outbound theo sequence mặc dù worker hoàn tất khác thứ tự. TCP tiếp tục vận chuyển **byte stream có thứ tự**, còn `LineBasedFrameDecoder` bên client khôi phục ranh giới từng dòng.
7. `TimeUnit.MILLISECONDS.sleep(...)` chỉ chạy trên worker pool trong ví dụ mô phỏng, **không được đặt trong EventLoop callback**.

**Giới hạn cần lưu ý:** Đây là demo dạy **ownership/ordering**, không phải implementation overload/retry hoàn chỉnh. Trong sản phẩm, cần chính sách giới hạn **bytes** ngoài số in-flight, timeout từng request, xử lý task bị hủy, write failure, lỗi tính toán, log/metric thích hợp, và cân nhắc tạm dừng producer/`AUTO_READ` thay vì đóng ngay. Việc giảm `inFlight` khi xếp response vào outbound **không** có nghĩa peer đã xử lý response; còn phải quan sát `isWritable()` và các lớp buffer khác.

## 12. Handler offload trực tiếp bằng DefaultEventExecutorGroup

Một cách thiết kế khác là đặt **toàn bộ callback của business handler** vào một nhóm executor có thứ tự:

```java
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// Trong ServerBootstrap.childHandler -> ChannelInitializer:
ch.pipeline()
    .addLast("frameDecoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder", new StringDecoder(CharsetUtil.UTF_8))
    .addLast(businessExecutors, "businessHandler",
             new BusinessHandler());
```

Ưu điểm:

- Handler nghiệp vụ có execution context riêng, không chạy trực tiếp phần xử lý của nó trên Channel EventLoop.
- Callback chuyển vào context handler được Netty điều phối qua executor tương ứng; khi dùng `DefaultEventExecutorGroup` thông thường, các event trên **cùng context** được thực thi tuần tự.
- Có thể dùng cho một số API blocking hiện có, nếu thread và queue được tính toán phù hợp.

Nhưng cần tránh hiểu nhầm:

- **Không phải một worker thread cho mỗi Channel**; nhóm executor có thể phục vụ nhiều handler/Channel, nên callback dài sẽ làm chậm những context chung executor.
- `ctx.executor()` tại handler offload **không nhất thiết là** `ctx.channel().eventLoop()`.
- Handler trước/sau trong pipeline có thể được xử lý trên executor khác. Không tự chia sẻ mutable state trực tiếp giữa chúng.
- Nếu handler lại gọi `CompletableFuture.supplyAsync(...)`, kết quả vẫn có thể hoàn tất đảo thứ tự; việc dùng `DefaultEventExecutorGroup` không giải quyết vấn đề ordering của công việc tự phát sinh.
- Queue task của executor và bộ nhớ phải có chính sách giới hạn. Đừng chỉ tăng số thread để che việc xử lý quá tải.
- Cần shutdown `businessExecutors` đúng thời điểm **sau khi các Channel không còn cần nó**, và không chờ blocking future shutdown trên EventLoop.

### Không mix offloaded handler với state EventLoop một cách vô ý

Một trường hợp sai:

```text
Decoder (Channel EventLoop) -> BusinessHandler (DefaultEventExecutorGroup)
                                  |
                                  +-- sửa ConnectionContext.sharedCounter
EventLoop timer callback ---------+-- cũng sửa sharedCounter
```

Nếu không có serialization hoặc synchronization, đó là data race. Hai hướng sửa:

1. **State owned by business executor:** cả callback timer và công việc khác gửi command đến `ctx.executor()`.
2. **State owned by Channel EventLoop:** business handler chỉ tạo immutable result/command và giao cho `channel.eventLoop().execute(...)` để sửa state.

Chọn một hướng, ghi rõ trong tài liệu thiết kế handler và thực thi nhất quán. Khi shutdown/cancel, tránh task đến muộn sửa object state đã mất hiệu lực.

## 13. Backpressure khi có nhiều executor

Thêm thread pool không làm producer chậm lại. Nếu dữ liệu đến nhanh hơn tốc độ worker xử lý, bạn chỉ chuyển nút nghẽn từ EventLoop sang **worker queue**.

```mermaid
flowchart LR
    A["TCP client gửi liên tục"] --> B["Netty EventLoop"]
    B --> C["Worker queue<br/>phải có giới hạn"]
    C --> D["Blocking/CPU workers"]
    D --> E["Completion queue về EventLoop"]
    E --> F["Netty outbound buffer<br/>isWritable()"]
    F --> G["TCP client nhận"]
```

Mỗi đoạn giữa các thành phần có thể giữ dữ liệu. Một thiết kế thực tế cần:

- **Trần in-flight theo Channel:** tránh một kết nối chiếm toàn bộ worker pool.
- **Queue worker hữu hạn:** khi `execute(...)` bị reject, xử lý có chủ ý (trả lỗi, tạm ngừng nguồn, đóng connection hoặc điều tiết).
- **Giới hạn pending response bytes:** một response lớn không nên chiếm toàn bộ direct memory/heap.
- **Tín hiệu outbound:** kiểm tra `channel.isWritable()`, dùng `channelWritabilityChanged` để đánh thức producer.
- **Điều tiết inbound:** nếu request phát sinh từ socket, có thể tạm ngừng `AUTO_READ`/`read()` theo chính sách; cần bật lại đúng lúc và hiểu rằng kernel vẫn có thể giữ bytes.
- **Deadline và cancellation:** công việc xong quá muộn có thể không còn được gửi; dọn snapshot/`ByteBuf`.
- **Quotas toàn hệ thống:** số Channel, tổng task, connection rate và memory budget.

**`isWritable() == false` không tự cấm `write`**. `WRITE_BUFFER_WATER_MARK` là tín hiệu về pending outbound của Netty chứ không phải trần cứng cho toàn bộ queue/TLS/kernel. Một bộ phát tiếp tục tạo message có thể làm bộ nhớ tăng dù lời gọi write là bất đồng bộ.

### Một lỗi thiết kế khó thấy: chặn EventLoop để nạp vào pool

```java
// Không dùng hàng đợi không giới hạn rồi chỉ nhìn số worker thread.
// Cũng không chặn EventLoop đợi queue worker có chỗ trống.
workerPool.execute(blockingTask);
```

Trong thiết kế với bounded queue và `AbortPolicy`, `execute` có thể ném `RejectedExecutionException` nhanh. Đó là lúc ứng dụng áp dụng overload policy. Không sửa bằng `queue.put(...)` blocking trên EventLoop: chính EventLoop cần chạy để đọc dữ liệu cũ, đẩy response và phục hồi tải.

## 14. Callback, ChannelFuture và vòng đời kết nối

Ngay cả khi xử lý state tuần tự, Channel có thể đóng trong khi tác vụ còn chạy:

```text
t0: Channel A nhận request 17
t1: EventLoop gửi task 17 sang worker pool
t2: Client ngắt kết nối; channelInactive dọn state A
t3: Client reconnect -> Channel B, session mới/generation mới
t4: Task 17 hoàn tất sau
```

Nếu callback ở t4 ghi vào “Channel hiện tại của user” mà không kiểm tra phiên/generation, response của request cũ có thể gửi sai kết nối. Cần:

- Giữ **Channel hoặc generation** gắn với request ban đầu và kiểm tra trạng thái hợp lệ.
- Không tự chuyển response cũ sang Channel mới chỉ vì cùng user ID. Nếu nghiệp vụ cần phát lại, phải có giao thức request ID, timeout, idempotency và xác thực.
- Dọn state, timer, subscriptions và queue khi `channelInactive`, `closeFuture()` hoặc request deadline xảy ra, theo một quy trình **idempotent**.
- Đừng cho rằng `writeFuture.isSuccess()` có nghĩa peer đã đọc, xử lý hoặc commit request; nếu cần, dùng ACK tầng ứng dụng.

### ChannelFuture listener có thể chạy trên executor nào?

Các future/promise của Netty gắn với executor liên quan; callback không nhất thiết chạy trên một thread tùy ý mà bạn mong muốn. `CompletableFuture.whenComplete(...)` có quy tắc khác và có thể chạy trên thread hoàn tất hoặc thread caller; `whenCompleteAsync(...)` dùng executor theo cấu hình.

**Không suy từ tên API “future” rằng callback tự vào đúng owner EventLoop của state.** Nếu callback chạm mutable state, chuyển nó về owner executor được thiết kế. Nếu callback được Netty gọi trên chính executor phù hợp thì tránh enqueue thêm không cần thiết, nhưng vẫn phải quản lý trạng thái/ordering nhất quán.

Ví dụ pattern:

```java
writeFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        Channel channel = result.channel();
        channel.eventLoop().execute(() -> {
            // Đây là owner của connection state theo thiết kế.
            markWriteFailedAndClose(channel, result.cause());
        });
    }
});
```

`markWriteFailedAndClose` là hàm ứng dụng minh họa. Chỉ dựa vào `eventLoop()` sau khi Channel đã registered và còn executor hoạt động; khi shutdown, thao tác `execute` có thể bị từ chối và cần xử lý.

## 15. TLS, codec, TCP và UDP tác động đến thread safety thế nào?

### Codec

`ByteToMessageDecoder` thường có **cumulative state** theo luồng bytes nhận được và không phải handler nên chia sẻ tùy tiện giữa nhiều Channel. Với TCP, các lần `channelRead` có thể trả nửa frame hoặc nhiều frame; decoder ghép bytes theo protocol. Nếu chia sẻ decoder có state trên nhiều Channel, bạn sẽ trộn dữ liệu giao thức giữa các connection.

Trong `ChannelInitializer`, nên tạo decoder/encoder/handler chứa state **riêng cho từng Channel** nếu lớp đó không công bố và thực hiện hợp đồng chia sẻ an toàn:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast(new LengthFieldBasedFrameDecoder(
            1024 * 1024, 0, 4, 0, 4
        ))
        .addLast(new BusinessHandler()); // Mỗi Channel instance riêng.
}
```

`LengthFieldBasedFrameDecoder` có constructor với `maxFrameLength, lengthFieldOffset, lengthFieldLength, lengthAdjustment, initialBytesToStrip`; ví dụ giả định header 4-byte độ dài theo cấu hình phù hợp. Tính đúng framing vẫn phải dựa trên specification của protocol.

### TLS

`SslHandler` giữ trạng thái TLS/handshake và buffer theo connection; gắn **SslHandler mới cho từng Channel** dựa trên `SslContext` phù hợp. `SslContext` có thể được tái sử dụng theo hợp đồng của API; không dùng **một `SslHandler` instance** cho mọi connection.

TCP `channelActive` chưa đồng nghĩa TLS handshake hoàn tất. Khi task ngoài EventLoop phụ thuộc trạng thái xác thực TLS, theo dõi handshake future/event đúng cách và đưa kết quả về owner context.

### TCP và UDP

- **TCP server:** mỗi accepted child thường có pipeline, handler state và EventLoop của riêng nó. Nhiều child có thể chia sẻ **cùng EventLoop**, nhưng vẫn là những Channel riêng.
- **UDP:** một `NioDatagramChannel` thường nhận datagram của nhiều peer. Nếu handler giữ field `lastUser` hoặc `currentSession` và ghi đè theo `packet.sender()`, bạn sẽ trộn state giữa các peer mặc dù callback trên một EventLoop có thể tuần tự.
- Với UDP, phải thiết kế session per-peer/per-token ở tầng ứng dụng, giới hạn số entry/TTL và xác thực; chỉ dựa vào IP:port nguồn không tự chứng minh danh tính.

**Một vấn đề logic sai có thể tồn tại ngay cả khi không có data race.** Ví dụ UDP handler cập nhật một field `currentPeer` tuần tự nhưng dùng nó để trả lời một tác vụ async đến muộn vẫn có thể gửi sai người nhận.

## 16. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` chạy pipeline mà không mở TCP socket, phù hợp để kiểm tra state theo Channel, framing, xử lý event và ownership của message.

### Ví dụ tự chứa: handler instance riêng không trộn bộ đếm

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;

public final class PerChannelStateCheck {
    private static final class CountHandler
            extends SimpleChannelInboundHandler<String> {

        private int count; // Mỗi EmbeddedChannel có instance riêng.

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String value) {
            count++;
            ctx.writeAndFlush("count=" + count);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel a = new EmbeddedChannel(new CountHandler());
        EmbeddedChannel b = new EmbeddedChannel(new CountHandler());

        try {
            a.writeInbound("A1", "A2");
            b.writeInbound("B1");

            String a1 = a.readOutbound();
            String a2 = a.readOutbound();
            String b1 = b.readOutbound();

            if (!"count=1".equals(a1)
                    || !"count=2".equals(a2)
                    || !"count=1".equals(b1)) {
                throw new AssertionError(
                    "Per-channel counter was not isolated"
                );
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

Ở đây `EmbeddedChannel` giữ `String` outbound để kiểm tra; với TCP socket thật, cần encoder chuyển `String` thành `ByteBuf`. `EmbeddedChannel` không mô phỏng đầy đủ Java NIO Selector, OS buffers, độ trễ mạng và thread contention thực.

### Kiểm thử race và thứ tự bằng cách nào?

| Loại test | Điều xác minh | Giới hạn |
|---|---|---|
| `EmbeddedChannel` một handler | Logic xử lý message, state, pipeline, release | Thường chạy có kiểm soát, không chứng minh thread safety dưới concurrent access |
| Nhiều `EmbeddedChannel` | Per-channel state không bị trộn | Không tự tạo nhiều thread hay network thật |
| Unit test với executor giả lập/manual | Result A/B hoàn tất đảo, xử lý timeout/close | Phải kiểm soát thứ tự task rõ ràng |
| Integration test Netty TCP nhiều client | Nhiều EventLoop thật, pipeline và callback thực tế | Timing phụ thuộc OS/JDK/CI |
| Stress test với worker pool | Queue limits, shutdown races, shared-handler concurrency | Không chứng minh “không bao giờ race” chỉ bằng một lần chạy |
| Leak detection/tooling | Quản lý `ByteBuf` và rò rỉ direct memory | Cần thiết lập/diễn giải đúng; không thay code review ownership |

Nếu muốn thực sự phát hiện race, **cố tình tạo lịch xen kẽ**: hai client, hai EventLoop, worker trả completion theo thứ tự ngược, đóng Channel giữa chừng, pool reject khi queue đầy, hủy future và reconnect. Đừng dùng `Thread.sleep` như một bảo đảm đồng bộ hay kỳ vọng log luôn xuất hiện một thứ tự chính xác.

## 17. Chẩn đoán production

Khi thấy state sai hoặc response “về nhầm client”, log đủ để trả lời:

- `Channel.id()` và loại Channel; `localAddress()`/`remoteAddress()` khi có.
- Handler name/context, `ctx.executor()`, `channel.eventLoop()` và tên thread khi cần.
- Request ID, sequence number, session generation/connection attempt.
- State transition: accepted, authenticated, started work, completed work, timeout, inactive, close.
- Queue depth, in-flight count, số lần reject, thời gian worker processing, pending outbound bytes/writable state.
- Số `ByteBuf` còn sở hữu ở tầng ứng dụng và thời điểm release.
- Số lỗi `RejectedExecutionException`, write failures, cancelled tasks và late completions.

Không dùng `ChannelId` làm định danh người dùng hoặc khóa xác thực. Không đưa ChannelId thành **metric label per connection** trong hệ thống có số kết nối lớn vì cardinality có thể tăng không kiểm soát; nó phù hợp hơn với log/trace. Không log raw token, password hay payload nhạy cảm.

Một sơ đồ chẩn đoán nhanh:

```mermaid
flowchart TD
    A["State sai / response sai thứ tự"] --> B{"State bị dùng bởi nhiều context?"}
    B -- "Có" --> C["Chọn owner executor hoặc đồng bộ rõ ràng"]
    B -- "Không" --> D{"Async result hoàn tất đảo?"}
    D -- "Có" --> E["Correlation ID hoặc reorder theo sequence"]
    D -- "Không" --> F{"ByteBuf bị release / stale callback?"}
    F -- "Có" --> G["Copy/retain đúng, check active/generation"]
    F -- "Không" --> H["Kiểm tra protocol framing, TLS và write failure"]
```

## 18. Anti-pattern và cách sửa

| Anti-pattern | Rủi ro | Cách tiếp cận |
|---|---|---|
| `@Sharable` trên handler có mutable field không đồng bộ | Race và state trộn giữa các Channel | Handler per-Channel hoặc state đồng bộ thật sự |
| Cho rằng mọi handler cùng Channel chạy cùng EventLoop | Sai khi `DefaultEventExecutorGroup` được dùng | Kiểm tra `ctx.executor()`, xác định owner state |
| Worker thread sửa trực tiếp `ConnectionState` mà EventLoop cũng sửa | Data race, visibility và lost update | Trả immutable result về owner executor |
| Dùng `volatile int count` rồi gọi `count++` từ hai thread | Lost update dù visibility được cải thiện | `AtomicInteger` hoặc confinement/lock đúng |
| Gọi `future.sync()` hoặc blocking DB trong EventLoop | Chặn I/O nhiều Channel | Listener hoặc offload có giới hạn |
| Offload async rồi mặc định response in-order | Response B có thể hoàn tất trước A | Correlation ID hoặc reorder hữu hạn |
| Chuyển `ByteBuf` cho worker mà không retain/copy | Use-after-release | Copy hoặc retain/release có ownership rõ |
| Chia sẻ `ByteBuf` rồi sửa readerIndex cùng lúc | Data race trên trạng thái buffer | Tách view/index hoặc copy và tránh ghi đè payload |
| Queue `ExecutorService` không giới hạn | OOM khi tải tăng | Bounded queue, rejection và backpressure |
| `queue.put` để chờ chỗ trên EventLoop | Chặn EventLoop | Non-blocking reject/pause source |
| Tăng worker threads không đo tải | Scheduler/CPU contention và latency | Benchmark đúng workload và resource budget |
| Reconnect rồi callback cũ ghi vào Channel mới | Kết quả sai phiên | Channel generation/epoch, request ID |
| Không shutdown `EventExecutorGroup` riêng | Rò thread/resource | Owner quản lý vòng đời và shutdown |
| Giữ cache chung trong handler mà không giới hạn | Tăng memory và ảnh hưởng mọi connection | Cache bounded với hợp đồng concurrent phù hợp |
| Coi `writeFuture` thành công là ACK của peer | Sai về delivery semantics | ACK ở tầng ứng dụng khi cần |

## 19. Thực hành củng cố

### Bài tập A — Biến handler thành stateless hoặc per-Channel

Cho handler có field `long count` được thêm vào mọi child Channel. Thực hiện hai phiên bản: tạo instance riêng trong `ChannelInitializer`; hoặc dùng handler `@Sharable` với một `AtomicLong` là tổng số request toàn server và state theo Channel nằm trong attr. Giải thích hai loại bộ đếm khác nghĩa nhau.

### Bài tập B — Thay đổi executor

Gắn `DefaultEventExecutorGroup` cho một handler trong pipeline TCP Echo. In `ctx.executor().inEventLoop()` và `ctx.channel().eventLoop().inEventLoop()`; so sánh với handler trước/sau không offload. Chứng minh code không được dựa vào assumption tất cả cùng thread.

### Bài tập C — Response hoàn tất đảo thứ tự

Từ `HandlerThreadSafetyDemo`, bỏ reorder map để quan sát response B có thể về trước A. Sau đó chọn một trong hai chính sách: cho phép out-of-order kèm request ID, hoặc buộc in-order theo sequence. Giải thích tác động head-of-line blocking và giới hạn bộ đệm.

### Bài tập D — ByteBuf và cancellation

Chuyển demo sang request nhị phân `ByteBuf`. Cài bản dùng copy và bản dùng `retainedDuplicate`; test khi worker thành công, worker ném exception, pool reject và Channel đóng trước completion. Xác minh không double release hoặc leak, và không giữ snapshot vượt quota.

### Bài tập E — Backpressure liên executor

Giảm queue pool xuống 1, tăng số client gửi nhanh. Đặt policy overload (ví dụ đóng Channel hoặc trả `BUSY` tùy protocol) thay vì chặn EventLoop. Đo số lần reject, in-flight và độ trễ của connection không bị quá tải.

### Bài tập F — Session generation

Cho Channel A đang thực hiện request, sau đó đóng và reconnect thành Channel B. Giả lập completion từ A đến sau B; viết kiểm tra generation/request deadline để không gửi kết quả cũ vào phiên mới.

### Câu hỏi tự kiểm tra

1. **EventLoop tuần tự callback trên một Channel thì handler luôn thread-safe?** Không; handler có thể dùng executor khác, chia sẻ object với Channel khác hoặc offload async.
2. **`@Sharable` tự đồng bộ mutable state?** Không; annotation chỉ biểu đạt hợp đồng handler được dùng ở nhiều pipeline.
3. **`ctx.executor()` có luôn bằng `channel.eventLoop()`?** Không khi handler được gắn executor riêng.
4. **`volatile` làm `count++` nguyên tử?** Không; cần atomic/lock hoặc confinement.
5. **ByteBuf inbound từ `SimpleChannelInboundHandler` có thể giữ nguyên trong worker sau callback?** Không nếu chưa copy/retain và quản lý vòng đời.
6. **Đưa completion từ worker về EventLoop có tự khôi phục thứ tự request?** Không; completion có thể enqueue đảo thứ tự, cần correlation/reorder nếu protocol bắt buộc.
7. **Queue worker vô hạn có tránh blocking EventLoop không?** Có thể tránh chặn tức thời nhưng gây tích tụ bộ nhớ, tăng độ trễ và OOM.
8. **Một Channel close có làm task worker tự hủy?** Không; ứng dụng phải tự định nghĩa cancel, stale result check và cleanup.
9. **TCP có tự giữ ranh giới message không?** Không, cần framing/codec để suy luận thứ tự message.
10. **Khi nào dùng `AtomicLong`?** Khi cần counter nguyên tử thực sự chia sẻ giữa thread; không thay thế thiết kế transaction cho bất biến phức tạp.

## 20. Checklist thiết kế handler an toàn

Trước khi đưa một handler Netty vào hệ thống, hãy tự kiểm tra:

- [ ] **Phạm vi state rõ:** per-Channel, per-handler, per-session hay toàn server?
- [ ] **Owner rõ:** Channel EventLoop, handler `ctx.executor()`, actor, hay synchronized/transaction?
- [ ] **Không giả định sai về `@Sharable`:** có mutable field nào có thể bị nhiều Channel chạm?
- [ ] **Ranh giới executor rõ:** dữ liệu chuyển sang worker immutable/copy hoặc retain có ownership; kết quả quay về đúng owner.
- [ ] **Ordering rõ:** giao thức cho phép out-of-order hay cần sequencer/reorder?
- [ ] **Queue hữu hạn:** giới hạn worker tasks, in-flight per-Channel, pending response bytes và tổng memory.
- [ ] **Failure path đầy đủ:** submit reject, worker error, executor shutdown, write fail, timeout, cancel và close.
- [ ] **Không blocking EventLoop:** không `sync()/await()/Thread.sleep()` hoặc I/O blocking trong callback.
- [ ] **Cleanup idempotent:** timer, task, subscription, queue, ByteBuf và session mapping được giải phóng đúng.
- [ ] **Kiểm thử nhiều context:** chạy stress/integration đa Channel, tiêm lịch hoàn tất đảo và lỗi shutdown.

## 21. Tổng kết

**Thread safety trong Netty là bài toán sở hữu trạng thái và thứ tự thực thi, không phải chỉ là việc thêm `synchronized`.** Một EventLoop có thể xử lý tuần tự nhiều Channel; nhưng một handler `@Sharable`, một `EventExecutorGroup` riêng hoặc một worker pool có thể tạo ra nhiều execution context truy cập cùng dữ liệu.

Khi thiết kế handler, hãy chỉ rõ **state thuộc Channel/phiên nào, executor nào được phép sửa nó, message nào chuyển quyền sở hữu, completion nào còn hợp lệ, thứ tự nào giao thức yêu cầu và giới hạn hàng đợi ở đâu**. Kết hợp confinement, immutable message, điều phối callback về đúng executor, quản lý `ByteBuf`/reference counting, backpressure và kiểm thử `EmbeddedChannel` lẫn TCP thật sẽ giúp hệ thống Netty bất đồng bộ tránh race, memory leak và phản hồi sai thứ tự mà không chặn event loop.
