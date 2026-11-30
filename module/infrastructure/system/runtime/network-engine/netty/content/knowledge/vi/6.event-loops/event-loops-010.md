# Lập lịch tác vụ và quản lý thời điểm hủy

## 1. Bài toán: đặt một việc xảy ra sau, nhưng có thể phải hủy trước khi nó chạy

Một gateway TCP viết bằng Netty nhận kết nối từ hàng nghìn thiết bị. Mỗi thiết bị phải gửi dữ liệu ít nhất một lần mỗi 30 giây; nếu không, server sẽ đóng kết nối. Server còn gửi lệnh đến thiết bị và chỉ chờ tối đa 5 giây cho mỗi phản hồi. Khi thiết bị trả lời sớm, tác vụ timeout tương ứng **không còn cần chạy**.

Ta cần giải quyết đồng thời ba việc:

1. **Lập lịch:** thực hiện một hành động sau một khoảng thời gian hoặc lặp lại theo chu kỳ.
2. **Hủy:** ngừng một hành động chưa cần thiết nữa khi điều kiện thay đổi, ví dụ đã nhận phản hồi hoặc channel đóng.
3. **Giữ tính đúng đắn:** nếu phản hồi đến rất gần hạn timeout, kết quả xử lý phải nhất quán; không được vừa hoàn tất thành công vừa báo timeout cho cùng một request.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, đây là kiến thức cốt lõi khi xây dựng client/server bất đồng bộ dựa trên `EventLoop`, `Channel` và `ChannelPipeline`. Lập lịch và hủy timer liên quan tới codec, TCP/UDP, theo dõi `ByteBuf`, backpressure, TLS và kiểm thử với `EmbeddedChannel`. Một timer chạy trên event loop cũng phải tuân thủ nguyên tắc **không chặn event loop**.

## 2. EventLoop vừa xử lý I/O vừa thực thi tác vụ được lập lịch

`EventLoop` trong Netty là một `EventExecutor` có khả năng thực hiện tác vụ theo mô hình sự kiện. Ngoài đọc/ghi socket, nó có thể chạy tác vụ được gửi bằng `execute(...)` và tác vụ có thời điểm chạy được đăng ký bằng `schedule(...)`.

```mermaid
flowchart TD
    C["TCP Channel / EventLoop"]
    R["Sự kiện I/O<br/>channelRead, channelActive, write ..."]
    E["Tác vụ thông thường<br/>execute(...)"]
    T["Tác vụ hẹn giờ<br/>schedule(...), scheduleWithFixedDelay(...)"]
    L["Luồng EventLoop"]
    A["Handler nghiệp vụ / timeout / heartbeat"]
    R --> L
    E --> L
    T --> L
    L --> A
    C -.-> R
    C -.-> T
```

Với cấu hình Netty thông thường, một channel được gán cho một event loop trong vòng đời đăng ký, và các callback I/O trên cùng event loop được điều phối tuần tự. Vì vậy, nếu toàn bộ trạng thái của một request chỉ được truy cập trên **cùng event loop**, ta có thể xử lý sự kiện phản hồi và timeout như hai công việc được tuần tự hóa, giảm nhu cầu khóa bộ nhớ dùng chung.

Tuy nhiên, các điểm sau vẫn đúng:

- **Timer không phải một luồng riêng.** Đặt `schedule(runnable, 5, SECONDS)` không tạo thread riêng chỉ dành cho runnable đó.
- **Timer không có thời gian chạy chính xác tuyệt đối.** Event loop phải có cơ hội xử lý task; nếu một handler chiếm luồng 2 giây, timer đến hạn trong khoảng ấy có thể chạy trễ.
- **Đến hạn không đồng nghĩa tác vụ đã chạy.** Một tác vụ có thể đã đủ điều kiện chạy nhưng còn chờ trong hàng đợi.
- **Kết thúc channel không tự động bảo đảm mọi timer ứng dụng đã bị hủy.** Ứng dụng cần gắn quyền sở hữu timer vào vòng đời của request, handler hoặc channel.
- Nếu handler sử dụng một `EventExecutorGroup` riêng, `ctx.executor()` có thể khác `channel.eventLoop()`. Khi có trạng thái dùng chung, phải biết tác vụ đang chạy trên executor nào.

### Ngữ nghĩa thời gian

Khi tính *khoảng thời gian* và deadline, ưu tiên đồng hồ đơn điệu như `System.nanoTime()` thay vì thời gian lịch `System.currentTimeMillis()`. Đồng hồ thời gian lịch có thể thay đổi do đồng bộ giờ/NTP; một duration không nên nhảy theo các thay đổi đó.

Ví dụ:

```java
long startedNanos = System.nanoTime();
long elapsedNanos = System.nanoTime() - startedNanos;
if (elapsedNanos >= TimeUnit.SECONDS.toNanos(5)) {
    // Đã quá 5 giây tính theo khoảng thời gian trôi qua.
}
```

Các API lập lịch của Netty nhận một **khoảng trễ** cùng `TimeUnit`; không cần tự tính theo giờ hệ thống để tạo một timeout đơn giản.

## 3. Các API lập lịch quan trọng

| API | Khi nào chạy? | Kết quả / cách sử dụng |
| --- | --- | --- |
| `eventLoop.execute(task)` | Sớm nhất khi executor có thể xử lý | Giao công việc chạy trên executor, không tự có delay |
| `eventLoop.submit(task)` | Tương tự execute, nhưng có future cho công việc | Quan sát hoàn tất/thất bại |
| `eventLoop.schedule(task, delay, unit)` | Một lần sau khoảng trễ tối thiểu được yêu cầu | Trả `ScheduledFuture<?>` để quan sát/hủy |
| `eventLoop.scheduleAtFixedRate(task, initialDelay, period, unit)` | Lặp theo các mốc thời gian bắt đầu dự kiến | Trả future của tác vụ định kỳ, cần hủy khi không dùng |
| `eventLoop.scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Đợi một khoảng sau khi lần chạy trước kết thúc rồi chạy tiếp | Trả future của tác vụ định kỳ |
| `future.cancel(false)` | Yêu cầu hủy tác vụ, đặc biệt khi nó chưa bắt đầu chạy | Trả boolean về kết quả hủy theo trạng thái future |

Trong Netty 4.x, kiểu future được dùng phổ biến là `io.netty.util.concurrent.ScheduledFuture<?>`, tương thích với hợp đồng `java.util.concurrent.ScheduledFuture`. Nếu sử dụng overload `Callable<T>`, future có thể biểu diễn kết quả trả về của lần chạy.

Ví dụ lập lịch một lần:

```java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

ScheduledFuture<?> timeout = channel.eventLoop().schedule(
    () -> {
        if (channel.isActive()) {
            channel.close();
        }
    },
    30,
    TimeUnit.SECONDS
);
```

Tác vụ này sẽ **được thử chạy sau khoảng 30 giây hoặc trễ hơn** tùy độ bận của event loop. Nó không đóng channel ngay khi lời gọi `schedule()` trả về.

### Lịch chạy và kết quả lỗi

Với tác vụ một lần, exception có thể khiến future hoàn tất thất bại; không nên bỏ qua mã lỗi hay thông tin chẩn đoán. Với tác vụ định kỳ, exception không được xử lý có thể ngăn các lượt chạy tiếp theo theo hợp đồng của scheduler. Những task vận hành như heartbeat, metrics hay cleanup nên bắt exception thích hợp, ghi log và quyết định rõ có tiếp tục lên lịch hay không.

Khi shutdown executor hoặc event loop group, thao tác lập lịch mới có thể bị từ chối. Ứng dụng cần quản lý vòng đời, không tiếp tục tạo timer sau khi thành phần sở hữu chúng đã dừng.

## 4. ScheduledFuture: quyền hủy và trạng thái

`ScheduledFuture` là **handle của một tác vụ được lập lịch**, không phải đối tượng đại diện cho kết nối TCP, frame dữ liệu hay lời gọi I/O.

Một chu trình cơ bản:

```mermaid
stateDiagram-v2
    [*] --> Scheduled: schedule()
    Scheduled --> Running: Đến hạn và executor bắt đầu chạy
    Scheduled --> Cancelled: cancel() thành công
    Running --> Completed: Runnable kết thúc
    Running --> Failed: Runnable ném lỗi
    Running --> Running: Lượt định kỳ tiếp theo, nếu còn hiệu lực
    Running --> Cancelled: Hủy lịch các lượt sau (tùy trạng thái)
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Sơ đồ chỉ diễn tả **trạng thái khái niệm**. Từng API future có thể báo `isDone()`/`isCancelled()` theo hợp đồng thực thi; không dùng sơ đồ này để giả định một tác vụ đang chạy chắc chắn bị dừng ngay khi gọi `cancel()`.

### 4.1. `cancel(false)` có ý nghĩa gì?

```java
ScheduledFuture<?> task =
    channel.eventLoop().schedule(this::expireRequest, 5, TimeUnit.SECONDS);

// Khi nhận được kết quả sớm:
boolean cancelled = task.cancel(false);
```

- Nếu hủy thành công khi tác vụ chưa chạy, callback được lập lịch sẽ không còn được thực thi như kế hoạch.
- Nếu tác vụ đã chạy xong, không thể lấy lại tác động mà nó đã tạo ra.
- Nếu tác vụ **đang chạy**, không nên giả định `cancel()` sẽ dừng nó hoặc khôi phục trạng thái.
- Tham số `mayInterruptIfRunning` trong `cancel(true)` **không phải cơ chế nghiệp vụ đáng tin cậy** để buộc một handler/event loop đang chạy phải dừng. Không thiết kế hệ thống dựa trên việc ngắt event loop.
- Với tác vụ định kỳ, hủy future là bước cần thiết để tránh tiếp tục chạy các lượt sau.

Kết quả `cancel(false)` trả về có thể giúp chẩn đoán nhưng **không được dùng làm nguồn sự thật duy nhất** cho trạng thái request. Trạng thái nghiệp vụ phải được xác định độc lập: đang chờ, hoàn tất thành công, đã timeout, bị hủy bởi người dùng hoặc channel đã đóng.

### 4.2. Hủy timeout không hủy thao tác mạng đang diễn ra

Một request timeout sau 5 giây có thể vẫn đã được gửi qua TCP; lời gọi `timeoutFuture.cancel(false)` chỉ tác động đến **timer**, không thu hồi byte đã gửi hoặc tự ngăn peer xử lý request.

Tương tự:

- `ChannelFuture.cancel(...)` và `ScheduledFuture.cancel(...)` không nên bị đánh đồng. Một cái đại diện cho một thao tác channel, một cái đại diện cho task hẹn giờ; khả năng hủy và tác động thực tế khác nhau.
- Đóng `Channel` có thể làm các thao tác ghi pending thất bại, nhưng không chứng minh ứng dụng peer chưa nhận dữ liệu.
- Nếu một RPC timeout, client có thể cần request ID, cơ chế hủy ở **tầng giao thức ứng dụng**, retry có kiểm soát và idempotency để tránh tác động nghiệp vụ trùng lặp.

## 5. Race condition: phản hồi tới sát hạn timeout

Giả sử client gửi request ID 42 lúc 10:00:00 và lập lịch timeout sau 5 giây.

```text
10:00:00.000  register request 42 + schedule timeout
10:00:04.999  Response 42 đến gần hạn
10:00:05.000  Timeout task đủ thời gian chạy
                    |
       Sự kiện nào được EventLoop xử lý trước?
```

Không thể dựa vào thời gian quan sát ở socket để đoán event nào được xử lý trước. Timeout đã đến hạn có thể đang chờ; response có thể đang ở kernel buffer hoặc đã được decoder chuyển vào pipeline. Kết quả phải dựa vào **state transition có thứ tự rõ ràng**.

### Quy tắc: chỉ một nhánh được hoàn tất request

```mermaid
flowchart TD
    P["PENDING request 42"]
    R{"Sự kiện đầu tiên được xử lý<br/>trên owner EventLoop"}
    OK["Nhận response hợp lệ<br/>xóa pending, cancel timer"]
    TO["Timeout callback<br/>xóa pending, báo TimeoutException"]
    CL["Channel đóng<br/>xóa pending, cancel timer, báo lỗi"]
    D["TERMINAL: hoàn tất đúng một lần"]
    P --> R
    R -->|response| OK --> D
    R -->|timeout| TO --> D
    R -->|close| CL --> D
```

Nếu cả ba hành động cập nhật cùng bảng pending trên **một event loop**, chúng sẽ được tuần tự hóa. Mỗi nhánh phải thử *claim* quyền hoàn tất bằng cách lấy/xóa entry khỏi bảng. Nhánh đến sau thấy entry không còn thì bỏ qua.

Nếu trạng thái được truy cập từ nhiều thread độc lập, cần chuyển mọi thao tác về executor sở hữu hoặc dùng cơ chế đồng bộ/atomic phù hợp. Một lệnh `cancel(false)` riêng lẻ không thay thế nguyên tắc này.

## 6. Ví dụ 1: timeout khi không có dữ liệu và hủy khi channel đóng

Đây là một handler mô phỏng chính sách **đóng channel nếu không có inbound event trong 30 giây**. Mỗi `channelRead` sẽ lên lịch lại timer. Khi nhận dữ liệu, timer cũ được hủy; khi channel đóng hoặc handler bị gỡ, timer đang giữ sẽ bị hủy.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

public final class ReadIdleCloseHandler extends ChannelInboundHandlerAdapter {
    private final long idleNanos;

    // State này thuộc về một handler instance của một channel.
    private ScheduledFuture<?> scheduled;
    private long generation;
    private boolean active;

    public ReadIdleCloseHandler(long idleTime, TimeUnit unit) {
        if (unit == null || idleTime <= 0) {
            throw new IllegalArgumentException("idleTime must be positive");
        }
        long nanos = unit.toNanos(idleTime);
        if (nanos <= 0) {
            throw new IllegalArgumentException("idleTime too small");
        }
        this.idleNanos = nanos;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        active = true;
        reschedule(ctx);
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Chính sách minh họa: mỗi inbound event đều là hoạt động.
        reschedule(ctx);
        ctx.fireChannelRead(msg); // Truyền tiếp, không nuốt message.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stop();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stop();
    }

    private void reschedule(ChannelHandlerContext ctx) {
        if (!active) {
            return;
        }

        long myGeneration = ++generation;

        if (scheduled != null) {
            scheduled.cancel(false);
        }

        scheduled = ctx.executor().schedule(() -> {
            if (active
                    && myGeneration == generation
                    && ctx.channel().isActive()) {
                ctx.close();
            }
        }, idleNanos, TimeUnit.NANOSECONDS);
    }

    private void stop() {
        active = false;
        generation++;
        if (scheduled != null) {
            scheduled.cancel(false);
            scheduled = null;
        }
    }
}
```

Áp dụng cho mỗi child channel:

```java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new ReadIdleCloseHandler(30, TimeUnit.SECONDS),
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new BusinessHandler() // Handler ứng dụng tự định nghĩa.
        );
    }
});
```

**Bốn điểm quan trọng trong ví dụ:**

1. `ReadIdleCloseHandler` được tạo **mới cho mỗi channel** vì nó có các field `scheduled`, `generation` và `active`. Không đánh dấu `@Sharable` cho instance này.
2. `ctx.executor().schedule(...)` dùng executor gắn với handler context; khi không offload handler sang executor riêng, nó là event loop xử lý channel. Các thay đổi state của handler chạy tuần tự theo context executor.
3. Biến `generation` giúp một callback hẹn giờ cũ, nếu đã đến lượt xử lý trước lúc yêu cầu hủy được quan sát, biết nó đã **hết hiệu lực**. Việc tăng generation và kiểm tra `active`/`isActive()` bổ sung cho `cancel(false)`; không dựa vào cancellation như cơ chế xác định trạng thái duy nhất.
4. `channelInactive` và `handlerRemoved` đều dọn timer. Callback đóng kết nối an toàn hơn khi kiểm tra channel còn active.

### Handler này đo loại idle nào?

Nếu đặt trước frame decoder, mỗi lần nhận một đoạn byte TCP sẽ reset timer, kể cả frame chưa hoàn chỉnh. Nếu yêu cầu là **“không có message hợp lệ trong 30 giây”**, nên đặt handler quan sát *sau* bước framing/validation thích hợp hoặc cập nhật đồng hồ từ sự kiện nghiệp vụ đã xác nhận.

Với chính sách idle phổ biến, Netty đã có `IdleStateHandler`, `ReadTimeoutHandler` và các handler timeout chuyên dụng. Hãy ưu tiên chúng khi ngữ nghĩa phù hợp; đoạn code tự viết trên nhằm minh họa **vòng đời timer và hủy**, không phải yêu cầu tự thay thế thư viện chuẩn.

Trong pipeline có `ByteBuf`, đoạn handler dùng `ctx.fireChannelRead(msg)` sẽ chuyển quyền xử lý message tiếp theo và **không tự release**. Handler cuối/decoder phải quản lý ownership đúng quy ước Netty.

### Nếu handler được thêm động sau khi channel đã active?

Ví dụ khởi tạo handler trong `ChannelInitializer` trước khi channel hoạt động. Khi thêm handler vào một channel **đã active**, không nên mặc định `channelActive()` sẽ được gọi lại như lần kết nối ban đầu. Nếu cần hỗ trợ trường hợp đó, phải thiết kế bước khởi tạo timer thích hợp trong `handlerAdded()` hoặc logic quản lý vòng đời bổ sung. Tránh tự bắn giả sự kiện `channelActive` một cách tùy tiện khiến handler khác nhận sự kiện hai lần.

## 7. Ví dụ 2: quản lý timeout cho nhiều request cùng một channel

Một kết nối TCP có thể mang hàng trăm request chờ phản hồi cùng lúc. Nếu mỗi request có deadline khác nhau, trạng thái nên được lưu theo request ID và mỗi timer gắn đúng entry.

Dưới đây là class quản lý đơn giản cho một channel. **Mọi phương thức quản lý trạng thái phải được gọi trên cùng `EventExecutor` sở hữu chúng**. Điều này được kiểm tra bằng `inEventLoop()`.

```java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class PendingRequests {
    private final EventExecutor owner;
    private final Map<Long, Entry> pending = new HashMap<>();

    public PendingRequests(EventExecutor owner) {
        this.owner = owner;
    }

    public void register(
            long requestId,
            long timeout,
            TimeUnit unit,
            Runnable onTimeout) {
        requireOwner();
        if (timeout <= 0 || unit == null || onTimeout == null) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        if (pending.containsKey(requestId)) {
            throw new IllegalStateException("Duplicate request ID");
        }

        Entry entry = new Entry(onTimeout);
        pending.put(requestId, entry);

        try {
            entry.timer = owner.schedule(() -> {
                // Chỉ entry còn thực sự pending mới được timeout.
                if (pending.remove(requestId, entry)) {
                    entry.onTimeout.run();
                }
            }, timeout, unit);
        } catch (RejectedExecutionException e) {
            pending.remove(requestId, entry);
            throw e;
        }
    }

    // Gọi khi decoder nhận response với requestId hợp lệ.
    public boolean complete(long requestId) {
        requireOwner();
        Entry entry = pending.remove(requestId);
        if (entry == null) {
            return false; // Đã timeout, đã hủy hoặc ID không tồn tại.
        }

        entry.timer.cancel(false);
        return true; // Caller có quyền hoàn tất business promise.
    }

    // Gọi trong channelInactive / teardown.
    public void cancelAll() {
        requireOwner();
        for (Entry entry : pending.values()) {
            entry.timer.cancel(false);
        }
        pending.clear();
        // Bên sử dụng còn phải hoàn tất/fail các promise đang chờ.
    }

    private void requireOwner() {
        if (!owner.inEventLoop()) {
            throw new IllegalStateException("Must run on owner executor");
        }
    }

    private static final class Entry {
        final Runnable onTimeout;
        ScheduledFuture<?> timer;

        Entry(Runnable onTimeout) {
            this.onTimeout = onTimeout;
        }
    }
}
```

### Kết hợp với Promise

Netty cung cấp `Promise`/`Future` để biểu diễn kết quả bất đồng bộ. Khi đăng ký request, có thể dùng callback timeout để đánh dấu thất bại:

```java
// Các dòng sau chạy trên event loop sở hữu PendingRequests.
Promise<String> result = channel.eventLoop().newPromise();

pendingRequests.register(
    requestId,
    5,
    TimeUnit.SECONDS,
    () -> result.tryFailure(
        new TimeoutException("Request " + requestId + " timed out"))
);

// Khi giải mã response:
if (pendingRequests.complete(requestId)) {
    result.trySuccess(responsePayload);
}

// Khi channelInactive:
// pendingRequests.cancelAll();
// đồng thời fail các result còn pending theo chính sách đóng.
```

Đoạn này giả định ứng dụng có map từ request ID tới Promise, hoặc object chứa Promise cùng entry; `responsePayload` và `requestId` là dữ liệu do giao thức cung cấp. Code minh họa cách **gắn kết kết quả và timeout**, chưa phải một RPC client đầy đủ.

Cần chú ý:

- Nhánh hoàn tất và nhánh timeout đều thao tác trên **cùng bảng pending**. Ai xóa entry trước thì giành quyền hoàn tất. Dùng `trySuccess/tryFailure` giúp tránh ném lỗi khi promise đã ở trạng thái terminal.
- `cancelAll()` chỉ hủy timer/xóa bảng; trong ứng dụng thực, mỗi request còn chờ phải được fail với nguyên nhân thích hợp, ví dụ `ClosedChannelException`. Không để future nghiệp vụ chờ vĩnh viễn.
- Nếu một worker thread khác muốn xử lý response hoặc hủy request, nó phải giao việc về owner executor, ví dụ `channel.eventLoop().execute(() -> ...)`. Không đọc/ghi trực tiếp `HashMap` ở nhiều thread.
- Nếu một request ID được tái sử dụng quá sớm, phản hồi muộn của request cũ có thể bị hiểu nhầm là phản hồi mới. Dùng request ID đủ phân biệt, quản lý vòng đời và chính sách xử lý response đến trễ.

### Thời điểm bắt đầu đếm timeout

Một quyết định thiết kế quan trọng là timeout bắt đầu khi nào:

| Điểm bắt đầu | Ý nghĩa | Tác động |
| --- | --- | --- |
| Ngay khi thêm request vào queue | Giới hạn độ trễ tổng, kể cả thời gian chờ ghi | Bao gồm cả backpressure và queue |
| Khi gọi `writeAndFlush()` | Giới hạn từ lúc đã yêu cầu ghi | Chưa chắc socket đã ghi xong |
| Khi write future thành công | Giới hạn thời gian chờ response sau khi local write hoàn tất | Không tính thời gian chờ write ở phía trước |
| Khi nhận ACK nghiệp vụ | Deadline cho bước xử lý tiếp theo | Phụ thuộc hợp đồng giao thức |

Không có một lựa chọn đúng cho mọi hệ thống. Trong RPC, thường cần **deadline end-to-end** để bao gồm cả queueing, network và xử lý downstream. Với gateway, có thể tách timeout ghi, timeout nhận ACK và timeout toàn bộ giao dịch.

## 8. Tác vụ định kỳ: fixed rate và fixed delay

Ngoài timeout một lần, ứng dụng có thể cần heartbeat, kiểm tra kết nối hoặc cập nhật metric định kỳ.

```java
ScheduledFuture<?> fixedRate =
    channel.eventLoop().scheduleAtFixedRate(
        this::sendHeartbeat,
        1,
        5,
        TimeUnit.SECONDS
    );

ScheduledFuture<?> fixedDelay =
    channel.eventLoop().scheduleWithFixedDelay(
        this::collectStats,
        1,
        5,
        TimeUnit.SECONDS
    );
```

Hai lịch này khác nhau:

| Thuộc tính | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Mốc tính lượt sau | Theo lịch bắt đầu: ban đầu + `n × period` | Sau khi lượt trước kết thúc + `delay` |
| Khi tác vụ chạy lâu | Có thể bị trễ lịch; các lượt sau có thể trở nên đến hạn sát nhau | Giữ khoảng nghỉ sau lần chạy trước |
| Khi phù hợp | Việc cần nhịp lịch ổn định và thực thi rất nhanh | Heartbeat/cleanup muốn có khoảng nghỉ giữa các lượt |
| Nguy cơ | Tăng áp lực nếu event loop bận hoặc task tốn thời gian | Nhịp thực tế chậm hơn khi task xử lý lâu |

Các lượt của cùng một periodic task trên một event loop **không chạy song song trên chính event loop đó**. Tuy nhiên, một task chiếm luồng lâu vẫn ảnh hưởng các channel khác và các timer khác.

**Không dùng lịch định kỳ để tạo vô hạn I/O.** Dù một heartbeat chạy đúng mỗi 5 giây, nếu peer không đọc và outbound queue lớn, tiếp tục `writeAndFlush()` vẫn tạo áp lực. Hãy kiểm tra `channel.isActive()`, `channel.isWritable()` và cân nhắc giới hạn pending writes.

Ví dụ mẫu quản lý heartbeat có hủy rõ ràng:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class HeartbeatHandler extends ChannelInboundHandlerAdapter {
    private ScheduledFuture<?> heartbeat;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        heartbeat = ctx.executor().scheduleWithFixedDelay(() -> {
            if (!ctx.channel().isActive()) {
                cancelHeartbeat();
                return;
            }

            // Backpressure tối thiểu: chưa writable thì bỏ qua lượt này.
            if (!ctx.channel().isWritable()) {
                return;
            }

            ctx.writeAndFlush(Unpooled.copiedBuffer(
                    "PING\n", StandardCharsets.US_ASCII))
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }, 5, 5, TimeUnit.SECONDS);

        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelHeartbeat();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelHeartbeat();
    }

    private void cancelHeartbeat() {
        if (heartbeat != null) {
            heartbeat.cancel(false);
            heartbeat = null;
        }
    }
}
```

Trong ví dụ, `PING\n` là **quy ước ứng dụng minh họa**; server/client phía kia phải hiểu nó. Nếu dùng giao thức nhị phân, thay payload này bằng encoder tương ứng. `Unpooled.copiedBuffer(...)` tạo `ByteBuf` mới; khi ghi qua Netty, ownership chuyển cho đường outbound. Nếu ứng dụng giữ buffer cho tác vụ khác, cần quy tắc `retain()/release()` riêng.

Đây cũng chỉ là **giới hạn backpressure tối thiểu**. `isWritable() == true` không cam kết đủ chỗ cho một chuỗi response bất kỳ; hệ thống còn cần byte quota, chính sách pending message, timeout và giới hạn memory.

## 9. Hủy đúng thời điểm theo vòng đời channel

Một timer thường bị quên vì người viết code chỉ nghĩ tới “khi nào nó chạy” mà không định nghĩa “ai sở hữu và khi nào nó hết hiệu lực”.

| Timer | Ai thường sở hữu? | Phải hủy khi nào? |
| --- | --- | --- |
| Connect timeout riêng của ứng dụng | Một attempt kết nối | Kết nối thành công/thất bại, attempt bị hủy, dịch vụ dừng |
| Read idle timeout | Handler hoặc channel | Có hoạt động mới theo chính sách; channel đóng; handler bị gỡ |
| Request/response timeout | Entry theo request ID | Có phản hồi hợp lệ, request thất bại/hủy, channel đóng |
| Heartbeat định kỳ | Channel/handler | Channel inactive, handler bị gỡ, shutdown |
| Timeout xác thực/TLS handshake | Một handshake/session | Handshake thành công/thất bại hoặc channel đóng |
| Hẹn giờ retry | Một workflow/operation | Thành công, hết số lần retry, user hủy, shutdown |

### Lỗi giữ reference sau khi channel đóng

Một `Runnable` có thể capture `ChannelHandlerContext`, `Channel`, object request, payload hoặc `ByteBuf`. Nếu periodic task còn trong scheduler, các reference ấy có thể tiếp tục giữ tài nguyên sống dù socket đã đóng.

Do đó, teardown phải thực hiện có thứ tự: đánh dấu operation/channel không còn active, hủy các future đang giữ, xóa pending entry, hoàn tất/fail promise nghiệp vụ, giải phóng resource thuộc sở hữu ứng dụng. Từ góc độ quản lý tài nguyên, **hủy timer là một phần của cleanup**, không chỉ là tối ưu CPU.

### Tránh dùng timer để sửa ngược trạng thái đã hoàn tất

Ví dụ một request đã trả kết quả thành công lúc 4,9 giây, nhưng callback timeout cũ đã vào hàng đợi. Nếu callback không kiểm tra trạng thái hiện tại, nó có thể đóng một channel đang phục vụ các request khác. Luôn kiểm tra **generation token** hoặc trạng thái request còn pending ngay trước hành động có tác động.

```text
schedule timeout A (generation=7)
   |
response đến -> cancel(A), generation=8
   |
A vẫn có thể đã bắt đầu ở một thời điểm cạnh tranh
   |
kiểm tra generation==7? KHÔNG
   |
không đóng channel, không báo timeout
```

Nếu toàn bộ trạng thái nằm trên một executor, thứ tự sự kiện sẽ có thể dự đoán hơn. Nếu nhiều executor cùng tham gia, token thường phải được kết hợp với điều phối/atomic state thay vì một biến `long` thường dùng chung không đồng bộ.

## 10. Hẹn giờ không phải cách chờ kết quả bất đồng bộ

Một sai lầm phổ biến:

```java
// SAI: chặn event loop và hy vọng response sớm xuất hiện.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        Thread.sleep(5000);
    } catch (InterruptedException ignored) {
        Thread.currentThread().interrupt();
    }
    ctx.fireChannelRead(msg);
}
```

Trong khoảng đó, event loop có thể phục vụ rất nhiều channel khác nhưng bị chặn, đồng thời làm trễ chính các timer khác trên loop.

Cách đúng là **đăng ký callback/future và trả quyền điều khiển**:

```java
// Trong handler, không chờ chặn:
ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        // Kiểm tra trạng thái request trước khi timeout.
    }
}, 5, TimeUnit.SECONDS);
```

Tương tự, không gọi `future.sync()` hoặc `future.await()` trong handler event loop để chờ network I/O. Dùng `addListener(...)` hoặc phối hợp future không chặn.

### Scheduled callback cũng không được làm việc blocking

Một `Runnable` được scheduler gọi trên event loop vẫn phải ngắn: kiểm tra state, hoàn tất promise, đóng channel hoặc phát một thông điệp nhỏ. Không truy vấn JDBC đồng bộ, ngủ, tính toán nặng CPU hoặc chạy vòng quét hàng triệu request trong callback.

Nếu cần công việc nặng, offload sang nhóm thực thi phù hợp; khi xong, đưa thay đổi trạng thái channel về executor sở hữu. Đồng thời đặt giới hạn số tác vụ đang đợi để tránh chuyển tắc nghẽn từ event loop sang một queue khác.

## 11. Kiểm thử thời gian và việc hủy với EmbeddedChannel

Kiểm thử timer bằng cách ngủ thật 30 giây sẽ làm test chậm và dễ không ổn định. Với các phiên bản Netty 4.x có hỗ trợ đồng hồ mô phỏng của `EmbeddedChannel`, có thể dùng:

- `advanceTimeBy(duration, unit)` để dịch chuyển thời gian mô phỏng.
- `runScheduledPendingTasks()` để xử lý những scheduled tasks đã đến hạn.
- `runPendingTasks()` để chạy các task thông thường khi cần.
- `finishAndReleaseAll()` để đóng channel thử nghiệm và giải phóng thông điệp tồn đọng.

Ví dụ JUnit 5 kiểm thử `ReadIdleCloseHandler`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class ReadIdleCloseHandlerTest {
    @Test
    void resetsDeadlineOnReadAndClosesOnlyAfterIdleTime() {
        EmbeddedChannel channel =
            new EmbeddedChannel(
                new ReadIdleCloseHandler(10, TimeUnit.SECONDS));

        try {
            channel.advanceTimeBy(9, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertTrue(channel.isActive());

            channel.writeInbound(Unpooled.copiedBuffer(
                "some bytes", StandardCharsets.UTF_8));

            // Handler chuyển tiếp inbound ByteBuf, test phải release.
            ByteBuf inbound = channel.readInbound();
            if (inbound != null) {
                inbound.release();
            }

            // Đã trôi 9 giây kể từ lần đọc mới nhất.
            channel.advanceTimeBy(9, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertTrue(channel.isActive());

            // Đủ 10 giây kể từ lần đọc mới nhất.
            channel.advanceTimeBy(1, TimeUnit.SECONDS);
            channel.runScheduledPendingTasks();
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Mã test giả định phiên bản Netty đang dùng cung cấp `advanceTimeBy` và timer được đăng ký qua executor của `EmbeddedChannel`. Nếu phiên bản có API khác, cần điều chỉnh cách điều khiển thời gian trong test cho phù hợp; không thay bằng `Thread.sleep()` trong event loop. Test này xác minh **callback và vòng đời**, không mô phỏng đầy đủ mạng TCP/TLS hay độ trễ kernel thật.

### Bộ tình huống nên có trong test suite

| Tình huống | Kỳ vọng |
| --- | --- |
| Chưa đủ delay | Timer chưa được chạy, channel vẫn active |
| Đủ delay và không có hoạt động mới | Timeout thực thi đúng hành động đã định |
| Có inbound ngay trước timeout | Timer cũ hết hiệu lực, hạn mới được tính lại |
| Có response sát deadline | Chỉ một nhánh success/timeout hoàn tất request |
| Timer đã hủy rồi tới hạn cũ | Không còn tác động nghiệp vụ của timer cũ |
| Channel inactive trước khi timer tới hạn | Timer bị hủy; callback không tác động lên channel đã đóng |
| Handler bị remove khi channel còn active | Timer của handler được dọn và không chạy về sau |
| Hai request cùng channel có deadline khác nhau | Timer của request này không hủy nhầm request kia |
| Periodic heartbeat đang chạy rồi đóng channel | Không lên lịch thêm heartbeat sau teardown |
| Event loop bị chiếm bởi callback tốn thời gian | Đo được độ trễ thực thi timer; không cam kết hard real-time |

Để test race condition có tính quyết định, thiết kế theo trạng thái có thể điều khiển thứ tự callback thay vì hy vọng hệ điều hành tạo đúng timing. Ví dụ lần lượt chạy nhánh response trước timeout, rồi timeout trước response và xác minh Promise chỉ hoàn tất một lần trong cả hai kịch bản.

## 12. Quan sát khi chạy production

Khi sự cố xảy ra, phân biệt **timer hết hạn muộn**, **timer đã hủy nhưng tác động cũ còn hiệu lực**, và **tác vụ chưa bao giờ được hủy**.

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Timeout 5 giây thực tế mất 7 giây | Event loop bận hoặc có handler blocking | Theo dõi thời gian chiếm event loop và drift `actual - deadline` |
| Một request vừa thành công vừa bị báo timeout | Race khi hoàn tất trạng thái request | Xem request ID, transition và điều kiện xóa pending |
| Sau khi client đóng vẫn thấy heartbeat | Quên `cancel()` hoặc thiếu `channelInactive`/`handlerRemoved` cleanup | Theo dõi số periodic tasks theo channel |
| Heap/direct memory tăng sau khi đóng kết nối | Timer capture context/request/`ByteBuf` và giữ reference | Kiểm tra owner/lifetime và retain/release |
| Nhiều timer tạo nhưng không chạy | Executor đã shutdown, task bị từ chối hoặc không có cơ hội thực thi | Ghi nhận scheduling failure và event loop starvation |
| CPU cao dù traffic thấp | Periodic task quá dày hoặc callback tốn CPU | Đo task count, tần suất và thời gian chạy |
| Pending writes tăng dù heartbeat thành công | Client nhận chậm, thiếu backpressure | Theo dõi `isWritable()`, pending bytes, tốc độ ghi |
| Sau khi reconnect có timeout đóng kết nối mới | Callback của session cũ tác động sai channel/session | Gắn generation/session ID và xác minh ownership |

Những chỉ số hữu ích: số request pending, số timer được tạo/hủy, số timeout thật, độ trễ timer, số task định kỳ còn sống theo channel, thời gian callback, event loop latency và lỗi khi schedule/cancel. Khi log, dùng request ID/channel ID; tránh giữ hoặc ghi payload nhạy cảm chỉ để gỡ lỗi timer.

### Số lượng timer lớn

Lập một timer riêng cho mỗi request có thể phù hợp ở mức tải vừa phải, nhưng hàng triệu deadline ngắn có thể tạo áp lực lên hàng đợi scheduler, bộ nhớ và công tác cleanup. Trước khi tối ưu, hãy đo số timer pending và phân phối timeout. Có thể cân nhắc chia theo deadline buckets, quản lý deadline tập trung hoặc một timer wheel trong bài toán rất lớn, nhưng phương án thay thế cũng cần chính sách accuracy, ownership và hủy rõ ràng. Đừng thay đổi kiến trúc chỉ vì giả định timer nào cũng gây tốn tài nguyên lớn.

## 13. Những nhầm lẫn cần tránh

**Nhầm lẫn 1 — `schedule()` chạy trên thread riêng.** Tác vụ lập lịch trên event loop vẫn chia sẻ thời gian với I/O. Callback phải ngắn và không blocking.

**Nhầm lẫn 2 — `cancel(false)` chắc chắn xóa mọi hậu quả.** Hủy là yêu cầu đối với future. Một tác vụ đã thực thi không thể được “hoàn tác” bằng cancel; cần guard trạng thái nghiệp vụ.

**Nhầm lẫn 3 — Channel đóng thì mọi task tự biến mất.** Không phải mọi timer ứng dụng đều tự gắn với việc đóng channel. Hủy trong `channelInactive`/`handlerRemoved`/teardown.

**Nhầm lẫn 4 — Đặt một timer 5 giây là timeout chắc chắn đúng 5 giây.** Scheduler không cung cấp hard real-time; event loop bận có thể làm callback chạy trễ.

**Nhầm lẫn 5 — Timer của request giống timeout kết nối.** Connect timeout, read idle, write timeout và request deadline đo **các giai đoạn khác nhau**. Chọn đúng khởi điểm và điều kiện hủy.

**Nhầm lẫn 6 — Heartbeat mỗi 1 giây luôn là an toàn.** Nếu mạng/client chậm, heartbeat có thể tích lũy trong hàng đợi outbound. Phải kết hợp trạng thái writable và quota.

**Nhầm lẫn 7 — Dùng `System.currentTimeMillis()` để tính duration.** Nếu đồng hồ hệ thống điều chỉnh, một deadline logic có thể bị lệch. Dùng đồng hồ đơn điệu cho thời gian trôi qua.

**Nhầm lẫn 8 — Một `ScheduledFuture` được dùng cho mọi kết nối.** Tác vụ theo channel phải có ownership riêng; chia sẻ future/field giữa các channel dễ hủy nhầm và giữ trạng thái lẫn lộn.

## 14. Câu hỏi tự kiểm tra

1. Khi gọi `channel.eventLoop().schedule(task, 5, SECONDS)`, task có chạy trên một thread mới không? Nếu handler khác chặn event loop 2 giây thì deadline bị ảnh hưởng thế nào?
2. Tác vụ timeout đến hạn đúng lúc response được decode. Vì sao `cancel(false)` chưa đủ để bảo đảm request chỉ hoàn tất một lần?
3. Giữa `scheduleAtFixedRate` và `scheduleWithFixedDelay`, cách nào giữ khoảng nghỉ sau khi một tác vụ chạy xong? Lựa chọn nào phù hợp hơn cho heartbeat có logic cần giới hạn tải?
4. Nếu channel đóng, những timer nào cần cleanup? Nếu một timer capture `ByteBuf` thì có thể phát sinh vấn đề gì về bộ nhớ?
5. `ctx.executor()` và `ctx.channel().eventLoop()` có luôn là cùng executor không? Điều gì xảy ra nếu handler được gắn với executor riêng?
6. Vì sao `ChannelFuture` ghi thành công chưa phải bằng chứng một RPC đã nhận phản hồi? Request timeout nên bắt đầu đếm từ thời điểm nào?
7. Để kiểm thử việc reset idle timeout ở giây thứ 9, bạn sẽ điều khiển `EmbeddedChannel` như thế nào?
8. Nếu deadline 5 giây nhưng callback thực tế chạy ở giây thứ 8, cần đo chỉ số gì để biết nguyên nhân?
9. Tại sao phải xóa entry khỏi bảng pending trước khi gọi logic hoàn tất success/timeout?
10. Khi một request bị timeout nhưng server phía kia vẫn có thể đang xử lý, retry có thể gây hậu quả gì nếu nghiệp vụ không idempotent?

**Bài thực hành:** tạo `ReadIdleCloseHandler`, viết test `EmbeddedChannel` cho ba trường hợp không có hoạt động, reset timer do inbound và đóng channel trước hạn. Sau đó xây dựng một RPC client giả lập với hai request ID khác nhau và các `Promise` độc lập. Cho response của một request đến trước hạn và request còn lại timeout, rồi đảo thứ tự sự kiện ở sát deadline để chứng minh mỗi request chỉ có một kết quả cuối cùng. Cuối cùng, thêm heartbeat định kỳ và kiểm tra timer được hủy khi channel inactive.

## 15. Ghi nhớ

Netty cho phép lập lịch công việc ngay trên `EventLoop` bằng `schedule()`, `scheduleAtFixedRate()` và `scheduleWithFixedDelay()`. Các task này cùng chia sẻ thời gian với I/O, nên phải **ngắn và không chặn event loop**. `ScheduledFuture.cancel(false)` giúp hủy công việc chưa cần chạy, nhưng tính đúng đắn cần dựa vào **trạng thái request/channel**, quyền sở hữu task và kiểm tra chống callback cũ. Mỗi timer phải có thời điểm tạo, điều kiện hủy và hành động teardown rõ ràng. Dùng `EmbeddedChannel` để kiểm thử timeout và thứ tự callback có kiểm soát; khi triển khai thật vẫn phải đo latency, backlog, backpressure và bảo vệ vòng đời tài nguyên.
