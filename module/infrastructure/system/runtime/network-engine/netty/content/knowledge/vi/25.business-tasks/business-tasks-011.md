# Giới hạn hệ thống phụ thuộc bằng semaphore hoặc pool hữu hạn trong Netty

## 1. Vì sao Netty không nên gửi vô hạn tác vụ xuống hệ thống phụ thuộc?

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, đồng thời luyện quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Một điểm quan trọng của tác vụ nghiệp vụ là: **server nhận request rất nhanh không có nghĩa database, API thanh toán hoặc dịch vụ nội bộ phía sau cũng xử lý được nhanh như vậy**.

Ví dụ, server WebSocket nhận 2.000 yêu cầu/giây, nhưng một API tra cứu bên ngoài chỉ có thể duy trì khoảng 80 yêu cầu đồng thời mà vẫn đáp ứng thời hạn. Nếu mỗi request được đẩy thẳng vào một `ExecutorService` có queue không giới hạn, số task chờ có thể tăng nhanh. Kết quả là:

- Dùng nhiều heap/direct memory để giữ request, buffer, callback và các object chờ.
- Tăng độ trễ p95/p99 vì request phải chờ trong queue trước khi thực sự chạy.
- Khi downstream chậm hơn, server tiếp tục nhận thêm request, kéo dài thời gian phục hồi.
- Retry đồng loạt có thể làm downstream quá tải nặng hơn.
- Một nhóm client hoặc một loại nghiệp vụ chiếm hết công suất của dịch vụ khác.

Giải pháp nền tảng là đặt một **giới hạn tài nguyên có kiểm soát (bulkhead/concurrency limit)** ngay trước khi truy cập hệ thống phụ thuộc:

1. Với API bất đồng bộ: dùng `Semaphore.tryAcquire()` để giới hạn số lời gọi thực sự đang diễn ra.
2. Với SDK blocking: đưa công việc sang **pool hữu hạn** với số thread, số task chờ và chính sách từ chối rõ ràng.
3. Với mọi phương án: có quota per-channel/global, timeout, cleanup, tín hiệu quá tải và metric.

**Mục tiêu bài học:** xây dựng các bất biến và cách triển khai để khi downstream chậm, Netty **giảm hoặc từ chối tải đúng lúc**, thay vì giữ bộ đệm/tác vụ tăng vô hạn hoặc chặn `EventLoop`.

## 2. Phân biệt concurrency limit, queue limit và rate limit

Ba giới hạn giải quyết các vấn đề khác nhau:

| Cơ chế | Giới hạn cái gì? | Ví dụ | Không tự giải quyết |
| --- | --- | --- | --- |
| **Concurrency limit** | Số thao tác đang chiếm tài nguyên downstream | Tối đa 16 lời gọi DB đồng thời | Tốc độ tạo request/giây và queue trước semaphore |
| **Queue limit** | Số request đã nhận nhưng chưa được xử lý | Chỉ cho tối đa 64 task chờ | Tổng lượng dữ liệu nếu mỗi request rất lớn |
| **Rate limit** | Số lần bắt đầu yêu cầu trong một cửa sổ thời gian | 200 request/giây | Số lời gọi đồng thời khi latency tăng |
| **Per-client/tenant quota** | Mức tải của một nguồn cụ thể | Mỗi channel tối đa 4 request in-flight | Tổng tải của nhiều channel |
| **Deadline/timeout** | Thời gian một request được phép tồn tại theo hợp đồng | 2 giây để phản hồi | Việc tác vụ phía sau đã thực sự dừng hay chưa |

Ví dụ: downstream xử lý 100 request/giây khi ổn định. Nếu thời gian xử lý tăng từ 100 ms lên 1 giây, cùng lưu lượng đầu vào tạo ra số request đồng thời lớn hơn nhiều. **Rate limit không đủ để bảo vệ concurrency** khi độ trễ biến động.

Công thức gần đúng theo định luật Little trong trạng thái ổn định:

```text
L ≈ λ × W

L = số request đang ở trong hệ thống trung bình
λ = thông lượng hoàn tất (request/giây)
W = thời gian lưu trong hệ thống trung bình (giây)

Ví dụ: 150 req/s × 0,20 s = khoảng 30 request đồng thời.
```

Đây là công cụ suy luận công suất, **không phải lý do để đặt semaphore bằng đúng giá trị tính được**. Cần tính dự phòng cho tải đột biến, phân bố latency dài đuôi, bão hòa downstream và các quota nội bộ. Phải đo với workload thực.

## 3. Con đường một request nghiệp vụ đi qua Netty

```mermaid
flowchart LR
    C["Client TCP/WSS"] --> N["Netty decoder<br/>Channel EventLoop"]
    N --> A{"Kiểm tra quota<br/>và admission"}
    A -->|"Hết chỗ"| R["BUSY / retry-later<br/>hoặc từ chối"]
    A -->|"Được nhận"| B["Tác vụ downstream<br/>async client / worker pool"]
    B --> D["DB / REST API / cache"]
    D --> B
    B --> E["Callback về EventLoop<br/>hoàn tất response"]
    E --> W{"Channel còn active<br/>và writable?"}
    W -->|Có| O["Gửi response"]
    W -->|Không| X["Đóng / bỏ response<br/>theo chính sách"]
```

Ranh giới quan trọng nằm ở **admission**: không nên tạo ra hàng nghìn future, task hay `ByteBuf` trước rồi mới kiểm tra semaphore. Khi tải vượt ngân sách, từ chối hoặc giảm nhu cầu **trước** khi cấp phát những tài nguyên đắt tiền.

Với request-response trên một TCP connection, hãy xác định liệu protocol có yêu cầu phản hồi **đúng thứ tự request** hay chấp nhận completion ngoài thứ tự kèm request ID. Mẫu trong bài này minh họa các request độc lập, response được ghép bằng ID ứng dụng nếu cần; nó **không mặc nhiên bảo toàn thứ tự response** khi downstream chạy song song.

## 4. Những điều tuyệt đối không làm trên EventLoop

Một `EventLoop` phục vụ I/O và handler của nhiều channel. Chặn một callback khiến mọi channel chia sẻ EventLoop chịu độ trễ.

```java
// SAI: chặn EventLoop để đợi một permit.
semaphore.acquire();
try {
    String response = blockingDatabase.fetch(request);
    ctx.writeAndFlush(encode(response));
} finally {
    semaphore.release();
}
```

Đoạn trên có **hai lỗi nghiêm trọng**:

- `Semaphore.acquire()` đợi khi không còn permit: nếu gọi trên EventLoop, các channel khác không được phục vụ đúng hạn.
- `blockingDatabase.fetch()` chạy ngay trên EventLoop: dù đã lấy permit, thao tác database vẫn có thể chặn hàng trăm mili giây hoặc vài giây.

Một lỗi khác thường bị bỏ qua:

```java
// SAI trong EventLoop nếu executor dùng CallerRunsPolicy:
blockingPool.execute(() -> blockingDatabase.fetch(request));
// Khi queue của pool đầy, CallerRunsPolicy có thể chạy task ngay trên
// thread gọi execute() — chính là EventLoop!
```

**Quy tắc:**

- Trong handler Netty chỉ thực hiện thao tác nhanh: validate, `tryAcquire()`, enqueue có giới hạn, đặt listener.
- Dùng API async không blocking nếu có; với SDK blocking, dùng một pool chuyên biệt.
- Khi hết quota, **không đợi semaphore trên EventLoop**. Trả lỗi quá tải, tạm dừng nguồn phát, hoặc đưa vào một queue có giới hạn thật sự.
- Không gọi `future.get()`, `await()` hoặc `sync()` để đợi nghiệp vụ từ EventLoop.

## 5. Semaphore: giới hạn số lời gọi thực sự đồng thời

`java.util.concurrent.Semaphore` quản lý một số lượng **permit**. Với N permit, tối đa N công việc có thể chiếm permit đồng thời nếu mọi đường đi đều tuân thủ quy tắc acquire/release.

Ví dụ:

```java
import java.util.concurrent.Semaphore;

// Một limiter dùng chung cho các Channel gọi cùng downstream.
Semaphore paymentSlots = new Semaphore(16);

if (!paymentSlots.tryAcquire()) {
    // Không đợi, từ chối ngay hoặc báo server đang quá tải.
    return;
}

try {
    // Bắt đầu một lời gọi xuống payment service.
} finally {
    // Chỉ release sau khi lời gọi thật sự kết thúc.
    paymentSlots.release();
}
```

Đây là **mẫu tư duy**, không phải ví dụ hoàn chỉnh cho lời gọi bất đồng bộ: nếu đặt `release()` ngay sau khi khởi tạo asynchronous request trong `finally`, permit bị trả về quá sớm dù I/O phía sau vẫn đang chạy.

### 5.1. Định nghĩa rõ “một permit đang được giữ”

Một hợp đồng phù hợp cho downstream async:

```text
tryAcquire() thành công
  → bắt đầu hoặc tiếp nhận đúng một thao tác downstream
  → giữ permit trong toàn bộ thời gian thao tác thực tế còn hoạt động
  → completion/failure được xác nhận
  → release() đúng một lần
```

Nếu request bị timeout ở tầng ứng dụng sau 1 giây nhưng SDK tiếp tục chạy thêm 8 giây, **không được tự ý release permit ngay tại timeout** rồi cho bắt đầu lời gọi thứ N+1. Khi đó concurrency thực tế có thể vượt giới hạn N. Có hai lựa chọn:

1. Giữ permit đến khi lời gọi thực sự kết thúc, đồng thời cấu hình **transport/backend timeout độc lập** bảo đảm có kết cục cuối cùng.
2. Hủy lời gọi bằng API của client và chỉ trả permit khi có xác nhận tác vụ không còn chiếm tài nguyên được giới hạn.

Chỉ gọi `CompletableFuture.cancel(true)` không luôn đồng nghĩa kết nối HTTP, câu SQL hoặc tác vụ đang chạy đã chấm dứt. Hợp đồng cancellation của thư viện downstream phải được kiểm chứng trước.

### 5.2. Semaphore công bằng và không công bằng

`new Semaphore(16)` mặc định là dạng không công bằng. `new Semaphore(16, true)` bật thứ tự cấp phát công bằng đối với những thread đang xếp hàng **theo quy tắc của API**; nhưng:

- Với `tryAcquire()` không timeout, Java cho phép lấy permit ngay cả khi fairness bật (có thể vượt người đang chờ). Vì thế fairness flag không tạo hàng đợi request ứng dụng cho `tryAcquire()`.
- Không nên biến fairness thành lý do dùng `acquire()` chờ trên EventLoop.
- Công bằng giữa tenant, channel hoặc loại nghiệp vụ cần một scheduler/quota riêng, không chỉ một boolean của Semaphore.

Với mô hình **fail-fast admission**, semaphore mặc định cùng `tryAcquire()` thường dễ triển khai; điều quan trọng nhất là số permit và chính sách khi không lấy được.

## 6. Ví dụ hoàn chỉnh: Netty WebSocket gọi downstream bất đồng bộ

Giả sử client gửi một `TextWebSocketFrame` chứa mã tra cứu. Server gọi một HTTP client nội bộ đã có API asynchronous. Ta muốn:

- Giới hạn toàn server tối đa 16 lời gọi đang hoạt động tới API này.
- Giới hạn từng Channel tối đa 4 request đã nhận nhưng chưa hoàn tất downstream.
- Đặt hạn phản hồi nghiệp vụ, tránh client chờ vô hạn.
- Không block `EventLoop` và không giữ `WebSocketFrame` qua callback.
- Khi lời gọi hoàn tất thật, hoàn trả permit **chính xác một lần**.
- Nếu client đã rời mạng, bỏ response nhưng vẫn quản lý permit theo lifetime downstream.

Ví dụ dùng `CompletionStage<String>`. Hợp đồng của `AsyncCatalogClient.lookup(key)` là: **stage chỉ hoàn tất khi lời gọi downstream tương ứng thực sự đã kết thúc**, không đơn thuần khi timeout của một wrapper được bắn ra trong khi I/O bên dưới vẫn tiếp tục.

### 6.1. Interface của hệ thống phụ thuộc

```java
import java.util.concurrent.CompletionStage;

public interface AsyncCatalogClient {

    // Phải có connection/read/request timeout ở chính HTTP/DB client.
    // CompletionStage hoàn tất khi request thực sự ngừng chiếm tài nguyên.
    CompletionStage<String> lookup(String key);
}
```

### 6.2. Handler có semaphore và giới hạn theo Channel

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedCatalogHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    private static final int MAX_REQUEST_BYTES = 1024;
    private static final int MAX_RESPONSE_CHARS = 4096;
    private static final int PER_CHANNEL_LIMIT = 4;
    private static final long RESPONSE_DEADLINE_MS = 2500;

    // Chia sẻ toàn server cho các Channel dùng cùng downstream.
    private final Semaphore globalSlots;
    private final AsyncCatalogClient backend;

    // Các trường mutable chỉ được truy cập từ EventLoop của Channel này.
    private final Set<Call> active = new HashSet<>();
    private boolean stopped;

    private static final class Call {
        ScheduledFuture<?> deadline;
        boolean replied;
    }

    public LimitedCatalogHandler(
            Semaphore globalSlots, AsyncCatalogClient backend) {
        this.globalSlots = Objects.requireNonNull(globalSlots);
        this.backend = Objects.requireNonNull(backend);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        // Kiểm tra trước khi tạo String hoặc khởi tạo lời gọi downstream.
        if (frame.content().readableBytes() > MAX_REQUEST_BYTES) {
            respond(ctx, "ERROR|request_too_large");
            return;
        }

        if (active.size() >= PER_CHANNEL_LIMIT) {
            respond(ctx, "BUSY|channel_limit");
            return;
        }

        // Không được chờ permit trên EventLoop.
        if (!globalSlots.tryAcquire()) {
            respond(ctx, "BUSY|downstream_limit");
            return;
        }

        // Text sau đây tách khỏi ByteBuf inbound.
        // SimpleChannelInboundHandler sẽ auto-release frame.
        String key = frame.text();
        Call call = new Call();
        active.add(call);

        try {
            call.deadline = ctx.executor().schedule(
                    () -> onResponseDeadline(ctx, call),
                    RESPONSE_DEADLINE_MS, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException shuttingDown) {
            active.remove(call);
            globalSlots.release();
            ctx.close();
            return;
        }

        CompletionStage<String> stage;
        try {
            stage = Objects.requireNonNull(
                    backend.lookup(key), "backend stage");
        } catch (RuntimeException failure) {
            globalSlots.release();
            completeOnEventLoop(ctx, call, null, failure);
            return;
        }

        stage.whenComplete((value, failure) -> {
            // Completion thật của downstream là điểm giải phóng permit.
            // Callback chạy chính xác một lần cho stage này.
            globalSlots.release();

            // Stage có thể hoàn thành từ I/O thread/worker khác.
            // State per-channel chỉ được sửa trên EventLoop.
            try {
                ctx.executor().execute(
                        () -> completeOnEventLoop(
                                ctx, call, value, failure));
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop không còn nhận task: không tạo response.
                // Permit đã được trả, không còn ByteBuf nào được giữ.
                // Đường channelInactive/handlerRemoved dọn state.
            }
        });
    }

    // EventLoop: timeout phản hồi nhưng không khẳng định backend đã dừng.
    private void onResponseDeadline(
            ChannelHandlerContext ctx, Call call) {
        if (!stopped && active.contains(call) && !call.replied) {
            call.replied = true;
            respond(ctx, "ERROR|downstream_timeout");
        }
        // Không xóa call và KHÔNG release global permit tại đây:
        // downstream có thể vẫn đang chạy.
    }

    // Chạy trên EventLoop, không chạy trực tiếp trong worker callback.
    private void completeOnEventLoop(
            ChannelHandlerContext ctx, Call call,
            String value, Throwable failure) {

        if (!active.remove(call)) {
            return; // Channel đã dọn, hoặc response đã được xử lý.
        }
        if (call.deadline != null) {
            call.deadline.cancel(false);
        }
        if (stopped || call.replied || !ctx.channel().isActive()) {
            return; // Đã timeout phản hồi hoặc Channel đã đóng.
        }

        call.replied = true;
        if (failure != null) {
            respond(ctx, "ERROR|downstream_failed");
        } else if (value == null || value.length() > MAX_RESPONSE_CHARS) {
            respond(ctx, "ERROR|invalid_response");
        } else {
            respond(ctx, "OK|" + value);
        }
    }

    private void respond(ChannelHandlerContext ctx, String text) {
        if (!ctx.channel().isActive()) {
            return;
        }

        // Không tích tụ vô hạn response lỗi khi transport đã bão hòa.
        // Ví dụ chọn đóng nếu không writable.
        if (!ctx.channel().isWritable()) {
            ctx.close();
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame(text))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private void stop() {
        stopped = true;
        for (Call call : active) {
            if (call.deadline != null) {
                call.deadline.cancel(false);
            }
        }
        active.clear();
        // Không release globalSlots tại đây. Những lời gọi đã thực sự
        // được backend khởi động sẽ trả permit khi stage kết thúc.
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

Ở thời điểm tạo pipeline, dùng một `Semaphore` chia sẻ cho mọi Channel cùng phụ thuộc; **không tạo semaphore mới trong mỗi `channelRead0`**. Nếu tạo 16 permit riêng cho mỗi Channel, 1.000 Channel có thể cùng tạo 16.000 lời gọi, hoàn toàn không bảo vệ được downstream.

Một điểm triển khai quan trọng: mẫu dùng `active.size()` làm số lời gọi của Channel **chưa thực sự kết thúc**, kể cả khi response deadline đã trôi qua. Vì vậy request timeout không vô tình cho Channel tạo nhiều backend call mới khi các call trước vẫn đang chiếm capacity. Khi callback cuối cùng đến, entry được xóa.

Với ứng dụng thật cần thêm correlation ID, xác thực/ủy quyền, parsing protocol, tổng hạn response byte sau mã hóa, quan sát failure, circuit breaker và chính sách shutdown. Mẫu trả `BUSY/ERROR` dạng văn bản dành cho demo; hệ thống production cần một schema lỗi nhất quán.

### 6.3. Giới hạn timeout: đừng nhầm SLA response với timeout thật của backend

Mẫu có `RESPONSE_DEADLINE_MS = 2500`. Đây là **thời hạn phản hồi client**, không tự đảm bảo request HTTP/DB đã bị hủy. Hợp đồng vận hành phải bổ sung deadline phía backend, ví dụ:

```text
Client-facing response deadline   : 2,5 giây
Backend connection/read deadline  : giới hạn thích hợp theo hạ tầng
Global semaphore occupancy       : tới khi backend thật sự complete
Per-channel in-flight slot        : tới khi backend thật sự complete
```

Nếu SDK downstream có thể **treo mãi không hoàn tất stage**, permit cũng có thể bị giữ mãi. Đây là lỗi hợp đồng/lifecycle của client downstream, cần giải quyết bằng timeout ở tầng I/O, cancellation có xác nhận hoặc khởi tạo lại client khi cần; không “sửa” bằng cách release permit ngay khi trả response timeout.

Để tránh race ở đường lỗi đồng bộ, mẫu chỉ lấy permit sau khi đã kiểm tra quota; nếu `backend.lookup(key)` ném `RuntimeException` trước khi trả stage, code release ngay tại catch. Nếu phía backend có khả năng ném lỗi nghiêm trọng hoặc trả về stage không tuân thủ hợp đồng completion, cần xây dựng adapter/kiểm thử riêng, không suy đoán trạng thái I/O.

## 7. Khi client disconnect: permit phải sống đến lúc nào?

Một trường hợp dễ phát sinh lỗi:

```text
t=0 ms   Client A gửi request; server lấy permit.
t=10 ms  Backend bắt đầu truy vấn.
t=50 ms  Client A đóng WebSocket.
t=70 ms  Handler channelInactive được gọi.
t=900 ms Backend thật sự trả kết quả / kết thúc.
```

**Không tự release permit ở cả `channelInactive()` và `whenComplete()`.** Nếu làm vậy, một lời gọi sẽ trả permit hai lần, khiến semaphore tin rằng có nhiều capacity hơn thực tế. Ngược lại, nếu chỉ release trong callback được xếp lịch trên EventLoop thì EventLoop đã shutdown có thể từ chối callback, gây rò permit.

Mẫu ở mục 6 tách các trách nhiệm:

| Thời điểm | Handler per-channel | Permit global |
| --- | --- | --- |
| Admission thành công | Đưa `Call` vào `active` | Giảm 1 permit |
| Response deadline | Đánh dấu đã trả lỗi timeout; vẫn theo dõi call | **Vẫn giữ** |
| Client disconnect | Hủy timer, bỏ state phản hồi | **Vẫn giữ nếu backend còn chạy** |
| Backend complete thật | Có thể không cần gửi response | Tăng 1 permit **ngay trong completion callback** |
| EventLoop shutdown, callback không xếp lịch được | Không gửi response | Permit đã được trả trước bước xếp lịch |

Muốn ngừng tốn tài nguyên cho client đã đi, nên dùng API hủy request của SDK, có deadline hoặc hủy theo token. Nhưng phải hiểu lúc nào hủy có hiệu lực: một future bị đánh dấu cancelled **không nhất thiết** nghĩa câu truy vấn database/HTTP request đã dừng ở server bên kia.

## 8. Bounded ThreadPoolExecutor cho thư viện blocking

Không phải thư viện nào cũng hỗ trợ asynchronous I/O. Một JDBC client đồng bộ hoặc SDK legacy có thể chặn thread trong thời gian chờ response. Khi đó phải tách khỏi `EventLoop` và dùng một **pool hữu hạn**.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
        8,                     // corePoolSize
        8,                     // maximumPoolSize
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());
```

Ý nghĩa:

- Có tối đa 8 worker thread dùng cho thư viện blocking.
- Tối đa 32 task **đang chờ trong queue của pool**.
- Khi không còn thread/queue, `execute()` ném `RejectedExecutionException`, giúp ứng dụng **từ chối sớm**.
- `AbortPolicy` tránh biến EventLoop thành worker. **Không dùng `CallerRunsPolicy`** trong đường mà thread gọi submit có thể là EventLoop.

**Sự khác biệt:** 8 thread đang chạy + 32 task chờ có nghĩa tối đa khoảng 40 task đã được executor nhận. Nếu mỗi task giữ payload lớn, queue 32 task vẫn có thể là quá nhiều. Pool hữu hạn phải đi kèm giới hạn bytes/size per-request và quota per-channel.

### 8.1. Mẫu gửi task blocking an toàn từ EventLoop

Ví dụ một hàm helper khi có JDBC/SDK đồng bộ. Đây là ví dụ về lifecycle permit và thread; `blockingClient.query()` là API giả định của ứng dụng:

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BlockingCallBridge {
    public interface BlockingClient {
        String query(String key) throws Exception;
    }

    private final ExecutorService blockingPool;
    private final Semaphore admittedSlots;
    private final BlockingClient blockingClient;

    public BlockingCallBridge(
            ExecutorService blockingPool,
            Semaphore admittedSlots,
            BlockingClient blockingClient) {
        this.blockingPool = blockingPool;
        this.admittedSlots = admittedSlots;
        this.blockingClient = blockingClient;
    }

    // Gọi từ Channel EventLoop, sau khi WebSocket handshake thành công.
    public void submit(ChannelHandlerContext ctx, String key) {
        if (!admittedSlots.tryAcquire()) {
            reject(ctx);
            return;
        }

        try {
            blockingPool.execute(() -> {
                try {
                    String answer = blockingClient.query(key);
                    postBack(ctx, "OK|" + answer);
                } catch (Exception error) {
                    postBack(ctx, "ERROR|backend_failed");
                } finally {
                    // Task đã thực sự hoàn tất việc chiếm tài nguyên.
                    admittedSlots.release();
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool từ chối task nên worker không thể release hộ.
            admittedSlots.release();
            reject(ctx);
        }
    }

    private static void postBack(
            ChannelHandlerContext ctx, String response) {
        try {
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()
                        && ctx.channel().isWritable()) {
                    ctx.writeAndFlush(new TextWebSocketFrame(response))
                            .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE);
                } else {
                    ctx.close();
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop đã dừng; không xếp được response.
            // Permit được release bởi finally của worker.
        }
    }

    private static void reject(ChannelHandlerContext ctx) {
        if (ctx.channel().isActive() && ctx.channel().isWritable()) {
            ctx.writeAndFlush(new TextWebSocketFrame("BUSY|backend_limit"))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } else {
            ctx.close();
        }
    }
}
```

Trong mẫu trên, `admittedSlots` có thể được cấu hình giới hạn **tổng task đang chạy hoặc đã vào queue**. Đó là một budget về accepted work, không nhất thiết chỉ đếm active downstream calls. Ví dụ pool có 8 thread + 32 slot queue nhưng semaphore có 16 permit: các kết nối dùng bridge này nhận tối đa 16 task tổng cộng; một số task đang chờ queue vẫn giữ permit. Điều đó an toàn về memory nhưng có thể ít tận dụng khả năng queue hơn kỳ vọng.

Nếu muốn giới hạn **riêng số cuộc gọi downstream đồng thời** còn queue chỉ chờ với quota độc lập, phải lấy semaphore ở **worker ngay trước khi gọi backend**. Trường hợp đó tuyệt đối không chặn `EventLoop`, nhưng cần quản lý một bounded queue có deadline và số lượng task, cùng quy tắc hủy trước khi chạy. Không nên tạo hai cơ chế quota mâu thuẫn rồi cho rằng capacity tự được tối ưu.

**Giới hạn mẫu:** worker có thể hoàn thành truy vấn và xếp callback lên EventLoop trước khi callback thực sự gửi response; semaphore chỉ bảo vệ backend, không bảo vệ outbound response queue. Phải bổ sung backpressure và giới hạn callback/outbound phù hợp nếu payload response lớn hoặc peer chậm. Mẫu chỉ bắt `Exception`, không nuốt các lỗi nghiêm trọng kiểu `Error` của JVM.

### 8.2. Timeout và hủy task đang chờ trong pool

Một pool hữu hạn cũng có thể làm request phải chờ lâu trong queue. Hãy phân biệt:

1. **Queue wait timeout:** request chưa bắt đầu gọi backend mà đã quá hạn.
2. **Execution timeout:** đã chạy nhưng backend phản hồi chậm.
3. **Client deadline:** client đã chờ vượt SLA, có thể trả lỗi và không cần gửi kết quả nữa.

Cấu hình timeout của JDBC/HTTP client thực tế và timeout khi chờ connection từ connection pool; không chỉ hẹn giờ trả lỗi ở Netty.

Khi huỷ một task ở queue, phải đảm bảo queue/caller trả lại tài nguyên mà task đã giữ; khi huỷ một task đã chạy, phải xác minh backend/driver có hỗ trợ ngắt hay không. Tránh thiết kế vừa release trong nhánh hủy vừa release trong `finally` của worker, bởi đó là double-release.

## 9. Semaphore, thread pool và connection pool khác nhau thế nào?

| Thành phần | Bảo vệ gì? | Có thể đang đợi ở đâu? |
| --- | --- | --- |
| `Semaphore` cho downstream | Số lời gọi/đơn vị tài nguyên được nhận | Nếu dùng `acquire()` thì thread chờ; trong Netty nên `tryAcquire()` fail-fast |
| Bounded `ThreadPoolExecutor` | Số thread blocking và task xếp hàng | Queue hữu hạn của executor |
| HTTP connection pool | Số kết nối/socket tới backend | Queue chờ lấy connection trong HTTP client |
| JDBC connection pool | Số DB connection sẵn sàng | Chờ mượn connection, đôi khi chặn worker thread |
| Netty outbound watermark | Pending bytes đang chờ transport ghi | `ChannelOutboundBuffer` và các tầng pipeline |
| Circuit breaker | Tránh tiếp tục gọi phụ thuộc khi lỗi/latency vượt ngưỡng | Trạng thái đóng/mở của breaker; không phải capacity limit |

Chúng có thể phối hợp nhưng không phải thay thế nhau. Ví dụ JDBC pool có tối đa 8 connection và worker pool có 64 thread; nếu không điều tiết, nhiều worker có thể chỉ ngồi chờ lấy DB connection, tiêu tốn thread và tăng latency. Có thể đặt semaphore hoặc admission capacity gần với sức chứa DB pool để tránh xếp hàng vô ích.

Không nên đặt tất cả request của các phụ thuộc khác nhau vào **một pool chung** nếu cần cách ly lỗi. Một API báo cáo chậm có thể chiếm toàn bộ worker và khiến truy vấn kiểm tra trạng thái nhanh cũng bị chậm theo. Hãy dùng **bulkhead theo loại phụ thuộc/tác vụ** khi các SLA và mức ưu tiên khác nhau.

## 10. Ngân sách đồng thời và ngân sách bộ nhớ phải được tính cùng nhau

Ví dụ một node có:

```text
Tối đa 10.000 Channel active
Per Channel: tối đa 4 request đang gọi downstream
Global downstream semaphore: 32 permits
Request payload tối đa: 8 KiB
Response payload tối đa: 32 KiB
Worker pool: 8 threads + 32 queued tasks
```

Những giá trị trên là **ví dụ để minh họa**, không phải cấu hình mặc định nên áp dụng cho mọi dịch vụ.

Nếu server nhận rất nhiều request vào cùng một lúc:

- Quota per-channel không cho một client giữ toàn bộ tài nguyên.
- Semaphore toàn cục giới hạn tổng hoạt động tại downstream.
- Executor hữu hạn giới hạn số task chờ và worker blocking.
- Giới hạn kích thước payload giảm rủi ro một message chiếm lượng lớn bộ nhớ.
- Backpressure outbound bảo vệ khi client không đọc response.

Tuy nhiên, còn **queue của nguồn phát** và **queue EventLoop task**. Nếu thread khác liên tục gọi:

```java
// Nguy hiểm nếu không có bounded admission ở phía caller:
channel.eventLoop().execute(() -> submitBusinessRequest(message));
```

thì hàng triệu callback có thể được xếp trước khi `submitBusinessRequest()` chạy và kiểm tra quota. Cần kiểm soát input **trước ranh giới thread**, hoặc sử dụng bounded mailbox/credit theo session.

Một cơ chế quota chỉ hữu ích nếu đặt ở **đường đi bắt buộc** của mọi nguồn tải. Nếu có đường gọi backend khác bỏ qua semaphore, giới hạn toàn cục bị phá.

## 11. Gắn vào pipeline Netty, HTTP và WebSocket

Một pipeline WSS phổ biến:

```java
pipeline.addLast("tls", sslContext.newHandler(ch.alloc()));
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("httpAggregator", new HttpObjectAggregator(65536));
pipeline.addLast("ws", new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast("catalog", new LimitedCatalogHandler(globalSlots, backend));
```

Đoạn mã chỉ minh họa cách ghép trong `ChannelInitializer`; `pipeline`, `ch`, `sslContext`, `globalSlots` và `backend` phải được tạo/cấp từ ứng dụng. Cấu hình `WebSocketServerProtocolHandler` phù hợp và chỉ gửi frame nghiệp vụ sau khi HTTP Upgrade đã hoàn tất.

Các quy tắc cần giữ:

- `SslHandler` và WebSocket codec ở trước handler nghiệp vụ theo hướng inbound.
- `LimitedCatalogHandler` có **state per-channel**, nên tạo instance mới cho từng Channel và không đánh dấu `@Sharable`.
- Semaphore và async backend client nên được **chia sẻ theo phạm vi dependency** phù hợp; nếu mỗi Channel có semaphore riêng, giới hạn không còn là global.
- Khi handler trả lỗi quá tải, payload lỗi cũng có thể phải đi qua TLS/WebSocket encoder và outbound buffer; cần kiểm tra writability trước khi phát hàng loạt error.
- Nếu chạy nhiều process/nodes, semaphore trong JVM chỉ giới hạn **một process**, không phải tổng công suất toàn cụm. Cần chia budget theo node, autoscaling, hoặc admission control tập trung khi SLA yêu cầu giới hạn cụm.

Với Netty TCP thuần, thay `TextWebSocketFrame` bằng message đã được length-field decoder/codec giải mã. Không xử lý raw `ByteBuf` trong async callback nếu frame đã được `SimpleChannelInboundHandler` auto-release.

## 12. ByteBuf ownership và chi phí giữ request khi chờ downstream

`TextWebSocketFrame` chứa `ByteBuf` có reference counting. `SimpleChannelInboundHandler<TextWebSocketFrame>` tự giải phóng inbound frame sau khi `channelRead0()` kết thúc, nếu dùng thiết lập mặc định.

**Cách ưu tiên:** xác minh kích thước rồi chuyển payload thành đối tượng độc lập trước khi rời callback:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {
    if (frame.content().readableBytes() > 1024) {
        return;
    }
    String key = frame.text();
    startAsyncLookup(key); // Không giữ frame gốc.
}
```

Nếu thật sự cần dùng `ByteBuf` trực tiếp trong worker:

```java
frame.retain();
try {
    workerPool.execute(() -> {
        try {
            process(frame.content());
        } finally {
            frame.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    frame.release(); // Task chưa được nhận; trả reference tăng thêm.
    throw rejected;
}
// SimpleChannelInboundHandler tự release reference ban đầu.
```

Ví dụ giữ frame là cách minh họa lifecycle, **không phải khuyến nghị mặc định**: phải xử lý hủy task trước khi chạy, timeout, Channel đóng, ownership đa thread và giới hạn số buffer đang chờ. Nếu task có thể bị hủy khi chưa chạy, chỉ release trong `finally` của task là chưa đủ; cần một cơ chế cleanup đúng một lần cho entry đó.

**Lỗi quan trọng:** dùng semaphore giới hạn 16 lời gọi nhưng vẫn giữ 100.000 inbound `ByteBuf` trong queue đợi semaphore. Lúc đó concurrency được giới hạn, song memory vẫn tăng vô hạn. Đừng enqueue khi không có quota hoặc chỉ enqueue trong queue thực sự bounded với cleanup rõ ràng.

## 13. Kiểm thử bằng EmbeddedChannel: chứng minh không vượt số permit

Một unit test xác định được thứ tự hoàn tất không cần socket thật. Mô phỏng backend trả về `CompletableFuture` do test điều khiển:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import java.util.ArrayDeque;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;

import static org.junit.jupiter.api.Assertions.*;

class LimitedCatalogHandlerTest {

    @Test
    void semaphoreRejectsExcessRequestsAndIsReleasedOnCompletion() {
        Semaphore slots = new Semaphore(1);
        ArrayDeque<CompletableFuture<String>> calls = new ArrayDeque<>();

        AsyncCatalogClient fakeBackend = key -> {
            CompletableFuture<String> future = new CompletableFuture<>();
            calls.addLast(future);
            return future;
        };

        EmbeddedChannel ch = new EmbeddedChannel(
                new LimitedCatalogHandler(slots, fakeBackend));

        ch.writeInbound(new TextWebSocketFrame("item-1"));
        assertEquals(0, slots.availablePermits());
        assertEquals(1, calls.size());

        ch.writeInbound(new TextWebSocketFrame("item-2"));
        assertEquals(1, calls.size()); // Backend không nhận thêm.

        TextWebSocketFrame busy = ch.readOutbound();
        assertNotNull(busy);
        assertEquals("BUSY|downstream_limit", busy.text());
        busy.release();

        calls.removeFirst().complete("FOUND");
        ch.runPendingTasks();

        TextWebSocketFrame response = ch.readOutbound();
        assertNotNull(response);
        assertEquals("OK|FOUND", response.text());
        response.release();

        assertEquals(1, slots.availablePermits());
        ch.finishAndReleaseAll();
    }
}
```

Test kiểm tra hai bất biến quan trọng:

1. Trong lúc một lời gọi thực sự chưa hoàn tất, request thứ hai **không đi vào backend** khi không còn permit.
2. Sau completion, permit được trả đúng một lần và response được phát qua EventLoop.

`EmbeddedChannel` không thay thế kiểm thử thật với database, HTTP client hoặc TLS. Trong hệ thống thực, cần kiểm thử timeout ở tầng I/O và xác minh không release permit sớm khi wrapper future timeout nhưng request HTTP/DB vẫn còn chạy.

### 13.1. Ma trận kiểm thử cần có

| Tình huống | Bất biến mong đợi |
| --- | --- |
| Có permit, backend thành công | Nhận kết quả; permit trả đúng một lần |
| Không có permit | Từ chối sớm; không gọi backend |
| Quá quota per-channel | Một Channel không chiếm quá hạn mức của nó |
| `backend.lookup` ném lỗi đồng bộ | Permit được trả; không kẹt state |
| Backend stage hoàn tất thất bại | Permit được trả; response lỗi có kiểm soát |
| Client deadline hết nhưng backend còn chạy | Client nhận timeout; permit **vẫn giữ** |
| Backend hoàn tất sau client timeout | Permit được trả; không phát response thứ hai |
| Client đóng khi backend chưa xong | Hủy timer/state; permit giữ tới completion thật |
| EventLoop đã shutdown khi completion callback đến | Không mất permit dù không gửi response |
| Bounded pool từ chối task | Admission/permit được hoàn trả trong nhánh reject |
| Một worker block lâu | Không block EventLoop; thread pool không tăng vượt giới hạn |
| Nhiều Channel | Chia sẻ semaphore global, state từng Channel độc lập |
| Outbound Channel unwritable | Không giữ response vô hạn trong Netty |
| Thư viện backend không hoàn tất stage | Phát hiện qua metric/timeout thật, có đường hủy/khôi phục |

### 13.2. Kiểm thử trường hợp timeout nhưng lời gọi chưa ngừng

Sử dụng backend giả với một future chưa hoàn tất, cho timer phản hồi của handler chạy vượt deadline trong test có clock kiểm soát hoặc integration test có deadline ngắn. Sau timeout, kiểm tra:

```text
availablePermits() == 0   // Backend giả vẫn chưa complete.
Số response timeout = 1

Sau khi future hoàn tất:
availablePermits() == 1   // Permit trả về.
Không có response thành công/failed thứ hai.
```

Đây là ca kiểm thử phân biệt rõ **client-facing timeout** và **lifetime thật của downstream**. Nếu test giải phóng permit ngay khi hẹn giờ timeout, đó là dấu hiệu có khả năng oversubscribe backend trong thực tế.

## 14. Quan sát, cảnh báo và vận hành

Một giới hạn tốt cần đi kèm đo lường:

| Metric gợi ý | Câu hỏi nó trả lời |
| --- | --- |
| `downstream_inflight{dependency}` | Hiện có bao nhiêu lời gọi đang chiếm capacity? |
| `downstream_permits_available{dependency}` | Còn chỗ cho bao nhiêu lời gọi mới? |
| `downstream_rejected_total{reason}` | Có bao nhiêu request bị từ chối vì global/per-channel/pool? |
| `downstream_call_duration_seconds` | Downstream thực tế nhanh hay chậm? |
| `downstream_response_deadline_total` | Bao nhiêu client đã quá hạn phản hồi? |
| `downstream_late_completion_total` | Có bao nhiêu lời gọi kết thúc sau khi client timeout? |
| `worker_pool_active_threads` | Pool blocking đang chiếm bao nhiêu worker? |
| `worker_pool_queue_depth` | Có bao nhiêu task đang chờ worker? |
| `event_loop_lag_seconds` | Có thao tác blocking lọt vào EventLoop không? |
| `channel_unwritable_duration_seconds` | Bên nhận có đang gây backpressure outbound? |

Hãy dùng nhãn có cardinality thấp: tên dependency, loại nghiệp vụ, mã lỗi. Đừng biến request ID, session ID hoặc địa chỉ IP tùy ý thành label có cardinality cao trên mọi metric.

Khi tỷ lệ `BUSY` tăng, không vội tăng số permit. Cần kiểm tra:

- Downstream đang chậm do mạng, database lock, giới hạn connection hay CPU?
- Thời gian request thật sự ở backend hay chỉ nằm chờ queue?
- Có retry storm hoặc một nhóm tenant gửi quá nhiều request?
- Có giữ permit sau deadline do backend client thiếu timeout thật không?
- EventLoop có bị blocking khiến callback hoàn tất bị trì hoãn?
- Có thể giảm tải, cache, batch, circuit-breaker hoặc tách bulkhead thay vì tăng concurrency?

**Số permit quá cao có thể làm downstream sụp nhanh hơn**, kéo theo nhiều timeout và retry. Giới hạn nên được điều chỉnh theo khả năng xử lý bền vững và SLO của backend, không chỉ theo mức CPU của Netty server.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| `Semaphore.acquire()` trên EventLoop | Chặn I/O nhiều Channel | Dùng `tryAcquire()` và admission fail-fast |
| Tạo semaphore mới trong mỗi request | Không có giới hạn global thực tế | Dùng limiter chia sẻ theo dependency |
| Release permit ngay sau khi gọi API async | Downstream vẫn chạy nhưng capacity đã “trả” | Release tại completion thật |
| Release ở cả timeout và completion | Double-release, vượt concurrency cap | Định nghĩa ownership permit duy nhất |
| Release ở `channelInactive` dù backend chưa dừng | Vẫn có call đang chiếm tài nguyên | Chờ completion/hủy có xác nhận |
| Dùng `Executors.newFixedThreadPool()` không xét queue | Queue của factory này mặc định không bounded | Tự tạo `ThreadPoolExecutor` với bounded queue |
| Dùng `CallerRunsPolicy` để “giảm tải” | Task blocking có thể chạy ngay trên EventLoop | Dùng `AbortPolicy` hoặc từ chối có kiểm soát |
| Chỉ giới hạn pool, không giới hạn payload | Một vài task có thể giữ nhiều RAM | Per-message/response byte quota |
| Chỉ giới hạn per-channel | Nhiều Channel cộng lại vượt năng lực backend | Thêm global/per-dependency budget |
| Chỉ giới hạn số permit, vẫn enqueue request vô hạn | Không còn memory bounded | Admission trước queue; queue bounded |
| Dùng response timeout mà không đặt timeout backend | Permit có thể bị giữ mãi | Timeout I/O ở client/driver thực tế |
| Coi `ChannelFuture` success là downstream thành công | Nhầm outbound transport với nghiệp vụ | Theo dõi completion backend riêng |
| Một pool chung cho mọi dịch vụ phụ thuộc | Phụ thuộc chậm làm nghẽn phụ thuộc khỏe | Bulkhead riêng theo SLA/loại task |
| Retry ngay lập tức khi `BUSY` | Làm overload tệ hơn | Exponential backoff, jitter, retry budget |

## 16. Quy trình chọn tham số triển khai

Một cách thực tế để bắt đầu:

1. **Đo baseline**: thông lượng và latency downstream, nhất là p95/p99 và tỉ lệ lỗi khi có tải.
2. **Chọn budget đồng thời ban đầu** theo khả năng downstream thực tế, connection pool và nguyên tắc tải an toàn. Đừng lấy con số lớn vì “Netty rất nhanh”.
3. **Chọn per-channel/per-tenant quota** để một nguồn không monopolize global permits.
4. **Đặt giới hạn kích thước request/response**, deadline và bounded queue (nếu chấp nhận chờ).
5. **Đặt policy khi overload**: trả lỗi `BUSY`, HTTP 429/503 nếu ứng dụng HTTP phù hợp, hoặc tín hiệu WebSocket theo protocol; nêu rõ retry/backoff.
6. **Kiểm thử failure mode**: downstream chậm, timeouts, disconnect, pool reject, shutdown, event-loop lag và các race về permit.
7. **Giám sát và điều chỉnh** dựa trên latency, rejection rate, CPU, queue depth, throughput thành công và tải hệ thống phụ thuộc.

Với HTTP/REST, có thể cân nhắc phản hồi `503 Service Unavailable` và `Retry-After` khi có chính sách phù hợp. Với WebSocket đã upgrade, không thể gửi một HTTP status code cho từng message như HTTP request bình thường; phải định nghĩa một response lỗi ở tầng message hoặc đóng kết nối đúng giao thức.

### 16.1. Khi nào nên dùng cả semaphore và pool?

- **Async nonblocking client:** chỉ semaphore có thể đủ để giới hạn active calls, kèm chính sách admission và timeout; thêm một thread pool lớn không mang lại lợi ích nếu chỉ chờ I/O async.
- **Blocking client:** bounded worker pool là bắt buộc để không chặn EventLoop; semaphore có thể bổ sung để giới hạn số accepted/active calls theo capacity của một dependency, đặc biệt khi nhiều loại task dùng chung worker pool.
- **Connection pool downstream:** pool đã có hard cap cho số connection nhưng vẫn cần xem queue wait policy. Semaphore ở phía trước giúp từ chối nhanh thay vì tiêu tốn nhiều worker chỉ để chờ connection.
- **Nhiều loại dependency:** giới hạn riêng theo phụ thuộc và ngăn nguồn phát không kiểm soát tạo áp lực xuyên hệ thống.

Không có công thức “16 permit và 8 thread” luôn đúng. Hệ thống dùng I/O async có thể duy trì nhiều request đồng thời mà không cần một thread cho mỗi request, nhưng vẫn phải tôn trọng capacity và rate của downstream.

## 17. Bài tập thực hành

**Bài 1 — Semaphore bất đồng bộ.** Dùng `EmbeddedChannel` và một fake backend trả `CompletableFuture`, cấu hình 2 permit global, gửi 5 request từ 3 Channel. Xác minh chỉ 2 downstream call được bắt đầu, các request còn lại bị từ chối theo policy và permit được trả đúng sau completion.

**Bài 2 — Race timeout/disconnect.** Một request timeout phản hồi lúc 2 giây, client disconnect lúc 2,2 giây, backend complete lúc 3 giây. Lập bảng ownership của `Call`, timer, response và permit. Chứng minh không double-release và không phản hồi sau khi Channel đóng.

**Bài 3 — Pool blocking.** Dùng `ThreadPoolExecutor` 4 worker, queue 8, `AbortPolicy`. Tạo 100 request đồng thời và đo bao nhiêu task được nhận/từ chối. Xác minh tác vụ blocking không bao giờ chạy trên `EventLoop`.

**Bài 4 — Nhiều hệ thống phụ thuộc.** Một server gọi API thanh toán nhanh và API báo cáo chậm. Thiết kế hai bulkhead độc lập, timeout và metric. Mô phỏng báo cáo bị treo và chứng minh đường thanh toán vẫn có capacity.

**Bài 5 — Quota byte và request.** Mỗi request có thể giữ 64 KiB payload và mỗi client có 4 request in-flight. Với 10.000 client, hãy ước lượng rủi ro tổng bộ nhớ dù global limit được cấu hình. Thiết kế admission trước khi tạo task, không lưu request ngoài hạn mức.

**Bài 6 — Bảo đảm tính đúng đắn.** Request `debit(account)` timeout phía client nhưng backend có thể commit muộn. Giải thích vì sao retry cần idempotency key và phân biệt giới hạn concurrency với bảo đảm exactly-once của nghiệp vụ.

### Câu hỏi tự đánh giá

1. Vì sao `tryAcquire()` an toàn hơn `acquire()` trên EventLoop?
2. Vì sao một `ExecutorService` có 8 thread chưa chắc giữ được memory bounded?
3. Khi client deadline đã trôi qua, lúc nào có thể trả semaphore permit?
4. Vì sao timeout của `CompletableFuture` không luôn tương đương timeout của socket/database?
5. Tại sao phải giới hạn theo dependency thay vì một limiter riêng mỗi request?
6. Khi pool dùng `CallerRunsPolicy` và đầy queue, điều gì có thể xảy ra với Netty?
7. Nếu code release permit trong `finally` của worker và thêm một lần trong `channelInactive`, có lỗi gì?
8. Vì sao cần xét cả inbound admission, queue worker và outbound writability?

**Gợi ý:** (1) không chặn; (2) queue có thể vô hạn; (3) khi thao tác downstream thực sự kết thúc/hủy được xác nhận; (4) wrapper future có thể hoàn tất mà I/O vẫn chạy; (5) cần ngân sách chung; (6) blocking chạy trên EventLoop; (7) double-release; (8) tránh dồn dữ liệu/tác vụ ở tầng chưa được giới hạn.

## 18. Kết luận

Giới hạn hệ thống phụ thuộc trong Netty không đơn giản là tạo một thread pool hay thêm timeout. Điều cốt lõi là **quyết định có nhận thêm việc hay không trước khi tạo ra backlog**, xác định rõ lúc nào một lời gọi còn chiếm tài nguyên, và trả capacity đúng một lần khi lời gọi thật sự kết thúc.

Với client async, `Semaphore.tryAcquire()` và callback completion giúp bảo vệ số request đang chạy mà không block `EventLoop`. Với thư viện blocking, dùng `ThreadPoolExecutor` có worker/queue hữu hạn, chính sách từ chối rõ ràng và timeout ở chính backend. Kết hợp quota per-channel, per-dependency, byte limits, backpressure, cleanup `ByteBuf` và kiểm thử tình huống lỗi sẽ giúp server Netty chịu tải tốt hơn mà không đẩy sự cố từ một hệ thống phụ thuộc sang toàn bộ nền tảng.

### Tài liệu tham khảo

- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Java SE 17 — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html).
- [Java SE 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html).
- [Java SE 17 — CompletionStage](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletionStage.html).
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html).
