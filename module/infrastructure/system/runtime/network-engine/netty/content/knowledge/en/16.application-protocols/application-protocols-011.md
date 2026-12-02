# Thiết kế timeout, hủy yêu cầu và thông điệp đến muộn

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chương **Giao thức ứng dụng** xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; đồng thời quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trong một giao thức thực tế, request không chỉ có lúc gửi và lúc nhận response. Nó còn có thể **hết hạn, bị hủy, hoàn tất ở server sau khi client bỏ cuộc, hoặc nhận response sau khi request đã timeout**.

Bài này tập trung vào ba tình huống phải thiết kế cùng nhau: **timeout**, **cancellation** và **late message**. Nếu chỉ đặt timer ở client, xóa request khỏi map khi timeout rồi bỏ qua phần còn lại, server có thể tiếp tục tốn CPU/DB/disk cho công việc không còn ai cần. Nếu coi hủy một Future là đã hủy tác vụ từ xa, hệ thống có thể xử lý sai nghiệp vụ. Nếu response đến muộn mà client không kiểm tra request ID, dữ liệu có thể bị ghép nhầm với request khác.

Thiết kế đúng cần một protocol contract rõ ràng: request ID, pending-request registry, deadline, thông điệp CANCEL nếu cần, quy tắc xử lý response đến muộn, cleanup khi Channel đóng, retry/idempotency và giới hạn tài nguyên. Các thao tác quản lý trạng thái per-Channel nên được điều phối trên EventLoop để tránh race.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt connect timeout, TLS handshake timeout, write timeout, response timeout, idle timeout và deadline toàn request.
2. Thiết kế request ID/correlation ID để ghép response với đúng request khi multiplex nhiều request trên một Channel.
3. Quản lý pending requests và timer trên EventLoop, không dùng sleep hoặc blocking wait.
4. Xử lý race giữa response, timeout, cancellation, write failure và Channel close.
5. Phân biệt hủy Promise/Future ở local với gửi thông điệp CANCEL tới server.
6. Xử lý response đến muộn, response trùng, unknown ID và request ID reuse.
7. Thiết kế server cancellation cooperative cho công việc đang chạy trên worker pool.
8. Truyền deadline/budget qua nhiều service mà không phụ thuộc tuyệt đối vào đồng hồ các máy.
9. Quyết định retry an toàn bằng idempotency key, deduplication và trạng thái nghiệp vụ.
10. Kiểm soát pending map, timer, queue, in-flight work và backpressure.
11. Kiểm thử timeout/cancel/late response/close bằng `EmbeddedChannel` và clock/scheduler có thể điều khiển.
12. Xây dựng TCP request-response demo có timeout và cleanup rõ ràng.

## 2. Vì sao timeout, cancellation và late response phải được thiết kế cùng nhau?

Một request mạng đi qua nhiều giai đoạn:

```text
Client tạo request
   |
   v
Đưa vào outbound pipeline / socket
   |
   v
Server nhận và bắt đầu xử lý
   |
   +---- Client timeout hoặc hủy
   |          |
   |          +---- Server chưa nhận request
   |          +---- Server đang xử lý
   |          +---- Server đã hoàn tất nhưng response chưa về
   |
   v
Server gửi response
   |
   v
Client nhận response đúng hạn hoặc nhận muộn
```

Khi client timeout, nó chỉ biết **không nhận được response trước deadline**. Client không thể kết luận server chưa xử lý, đã xử lý một phần hay đã commit nghiệp vụ. Vì vậy:

- Timeout là **quyết định cục bộ** về thời gian chờ.
- Cancellation là **yêu cầu dừng công việc**, có thể cần phối hợp cả client, network, server và worker.
- Late response là kết quả có thể xảy ra bình thường sau timeout/cancel.
- Retry có thể làm cùng một nghiệp vụ chạy nhiều lần nếu không có idempotency/deduplication.

Ví dụ: client gửi lệnh thanh toán, server đã commit giao dịch, nhưng response bị trễ. Client timeout rồi gửi lại một request mới. Nếu server không nhận ra hai request là cùng một thao tác nghiệp vụ, người dùng có thể bị trừ tiền hai lần.

**Timeout không đồng nghĩa thao tác thất bại ở server.** Hệ thống phải biểu diễn rõ trạng thái “kết quả chưa biết” nếu client mất kết nối trước khi nhận xác nhận.

## 3. Các loại timeout khác nhau

Không gom tất cả timeout vào một con số duy nhất. Mỗi timeout bảo vệ một giai đoạn khác nhau:

| Timeout | Bắt đầu/kết thúc | Bảo vệ điều gì |
|---|---|---|
| Connect timeout | Bắt đầu connect đến khi TCP connection thiết lập hoặc thất bại | Không chờ kết nối vô hạn |
| TLS handshake timeout | Khi TLS handshake bắt đầu đến khi xác thực/handshake xong | Tránh giữ connection trong handshake quá lâu |
| Write timeout | Khi outbound write được bắt đầu đến khi write hoàn tất theo transport | Phát hiện socket/peer không tiếp nhận dữ liệu đủ nhanh |
| Response timeout | Khi gửi request hoặc đăng ký chờ response đến khi response hợp lệ về | Giới hạn thời gian chờ một RPC |
| Read/idle timeout | Khoảng thời gian không có inbound data hoặc không hoạt động | Phát hiện connection im lặng theo policy |
| Server processing timeout | Khi server nhận request đến khi công việc phải kết thúc | Giới hạn thời gian xử lý phía server |
| End-to-end deadline | Từ lúc caller bắt đầu thao tác đến khi kết quả cuối cùng phải có | Ngân sách thời gian tổng qua nhiều service |

Ví dụ một request có budget 800 ms:

```text
Client queue/encode:      30 ms
Network + server queue:   70 ms
Server processing:       450 ms
Response network/decode:  80 ms
Remaining slack:         170 ms
Total:                    630 ms
```

Nếu mỗi service tự đặt timeout 800 ms từ lúc nhận request, chuỗi 4 service có thể kéo dài nhiều giây. **Deadline cần được truyền như một ngân sách còn lại**, không reset toàn bộ timeout ở từng hop.

### Response timeout khác write timeout

Write Future thành công chỉ cho biết thao tác ghi hoàn tất theo contract Netty/transport. Nó không xác nhận server đã xử lý request. Response timeout thường bao trùm cả thời gian chờ response nghiệp vụ; write timeout chỉ bao phủ bước ghi.

Nếu write thất bại, client nên kết thúc pending request bằng lỗi write. Nếu write thành công nhưng response không đến, response timer mới kết thúc bằng timeout. Đừng xem hai trạng thái này là một.

## 4. Request ID và correlation ID

Khi một Channel có nhiều request đang chờ, không thể ghép response theo thứ tự gửi nếu protocol cho phép xử lý song song hoặc trả response không theo thứ tự. Mỗi request cần một **request ID** duy nhất trong phạm vi được xác định; response phải echo đúng ID.

Ví dụ message contract:

```text
REQUEST:
  type       = REQUEST
  requestId  = 64-bit ID
  deadlineMs = remaining budget (optional)
  payload    = serialized request

RESPONSE:
  type       = RESPONSE
  requestId  = same ID
  status     = OK | ERROR
  payload    = result or error details

CANCEL:
  type       = CANCEL
  requestId  = ID to cancel
```

`requestId` là correlation key, không phải credential, session secret hoặc bằng chứng xác thực. Một peer không đáng tin cậy không được quyền hủy request của user khác chỉ bằng cách đoán ID; phạm vi ID phải gắn với Channel/session/principal đã xác thực.

### Request ID phải có phạm vi rõ

Một thiết kế thường gặp:

- ID duy nhất trong một Channel/session.
- Client tăng sequence number trên EventLoop.
- Server giữ map theo Channel/session, không dùng một global map thiếu partition.
- Không reuse ID khi request cũ vẫn pending.
- Khi reconnect, session/epoch mới giúp phân biệt response thuộc connection cũ hay mới.
- Nếu protocol có multiplex qua nhiều process hoặc lưu request lâu, dùng ID đủ rộng và thêm client/session epoch.

Nếu ID 64-bit tăng dần, overflow là rất hiếm nhưng contract vẫn cần xác định. Có thể bỏ qua ID 0, kiểm tra collision với pending map và dùng session epoch/UUID nếu response cũ có thể tồn tại lâu. **Không dựa vào việc “chắc không bao giờ wrap” để làm logic correctness.**

## 5. Pending-request registry

Client thường giữ một map:

```text
Map<RequestId, PendingRequest>

PendingRequest:
  Promise<Response>
  scheduled timeout
  request metadata / trace context
  optional cancellation state
```

Khi gửi request:

1. Tạo request ID.
2. Tạo Promise/Future cho caller.
3. Đưa pending entry vào map **trước khi ghi request**.
4. Đặt timer.
5. Ghi request qua outbound pipeline.
6. Nếu write thất bại, remove pending, cancel timer và fail Promise.
7. Nếu response hợp lệ về, remove pending, cancel timer và complete Promise.
8. Nếu timer chạy trước, remove pending, fail Promise timeout và có thể gửi CANCEL.
9. Khi Channel đóng, fail toàn bộ pending và cancel mọi timer.

Đăng ký pending **trước write** tránh race: server rất nhanh có thể phản hồi ngay sau khi bytes được gửi; nếu map chưa có entry, client sẽ coi response hợp lệ là unknown/late.

### State machine của một request

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> WriteFailed: write failure
    Registered --> Waiting: write accepted
    Waiting --> Completed: matching response
    Waiting --> TimedOut: deadline reached
    Waiting --> Cancelled: caller cancels
    Registered --> Cancelled: cancel before write
    TimedOut --> LateResponse: response arrives later
    Cancelled --> LateResponse: response arrives later
    Completed --> [*]
    WriteFailed --> [*]
    TimedOut --> [*]
    Cancelled --> [*]
```

Trạng thái terminal phải chỉ được hoàn tất một lần. Với map được truy cập độc quyền trên EventLoop, thao tác `remove(id, expectedEntry)` giúp callback cạnh tranh không cùng xử lý một pending entry. Promise cũng cung cấp `trySuccess`/`tryFailure` để hoàn tất an toàn khi trạng thái đã thay đổi.

## 6. EventLoop là owner của state per-Channel

Netty thường gán một Channel cho một EventLoop. Các callback inbound/outbound của Channel được điều phối trên EventLoop đó. Đây là nơi phù hợp để quản lý:

- Pending request map.
- Request sequence per Channel.
- Timer và trạng thái timeout.
- Cancel state.
- Response correlation.
- Cleanup khi `channelInactive`.

Nếu mọi mutation của map chạy trên EventLoop, ta có thể dùng `HashMap` đơn giản thay vì `ConcurrentHashMap`. Nhưng API công khai có thể được gọi từ thread khác; phải dispatch công việc về executor của Channel:

```java
ctx.executor().execute(() -> {
    // Mọi thay đổi pending state chạy trên EventLoop.
    registerRequest();
});
```

Không gọi `Thread.sleep()`, `Future.sync()` hoặc `CountDownLatch.await()` trong EventLoop. Một callback chờ timeout hoặc worker sẽ ngăn EventLoop xử lý response, cancel, read/write và timer của các Channel khác.

**Reference count đúng không thay thế thread confinement.** Nếu worker thread sửa pending map cùng lúc với EventLoop, vẫn có race dù mọi ByteBuf đều được retain/release đúng.

## 7. Deadline dùng đồng hồ monotonic

Để đo thời gian đã trôi qua, dùng **đồng hồ monotonic** như `System.nanoTime()` hoặc scheduler của Netty, không dùng wall clock `System.currentTimeMillis()` làm nguồn duy nhất cho timeout.

Wall clock có thể nhảy do NTP, người quản trị chỉnh giờ, VM suspend/resume hoặc timezone. Timeout tương đối cần đo elapsed duration, không cần ngày giờ lịch.

Netty EventLoop cung cấp scheduler:

```java
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> onTimeout(requestId),
    timeoutMillis,
    TimeUnit.MILLISECONDS
);
```

`ScheduledFuture` ở đây là `io.netty.util.concurrent.ScheduledFuture`. Khi response đến trước deadline, hủy timer:

```java
timeout.cancel(false);
```

`cancel(false)` yêu cầu hủy task nếu chưa chạy; nó không interrupt EventLoop task đang chạy. Timer callback vẫn phải kiểm tra pending entry còn tồn tại, vì response có thể đã thắng race và timer đã được đưa vào hàng đợi thực thi.

### Deadline tuyệt đối và budget qua nhiều service

Không gửi trực tiếp `System.nanoTime()` từ client sang server vì giá trị đó chỉ có ý nghĩa trong clock domain của process/máy hiện tại.

Hai cách phổ biến:

1. **Truyền remaining budget** (ví dụ timeout còn 450 ms) trong request. Server bắt đầu deadline monotonic khi nhận, rồi trừ thời gian queue/processing ở các hop tiếp theo.
2. **Truyền wall-clock deadline UTC** nếu hệ thống đồng bộ clock và có chính sách clock skew rõ ràng. Server phải clamp deadline vào giới hạn tối đa và tính sai lệch an toàn.

Budget tương đối dễ triển khai, nhưng network transit trước khi server nhận không được tự động trừ nếu client chỉ gửi con số lúc send; nếu cần chính xác end-to-end hơn, truyền deadline có đồng bộ clock hoặc cập nhật remaining budget ở gateway theo thời gian đã trôi qua.

Không cho peer gửi budget hàng ngày/hàng năm để giữ resource vô hạn. Server phải **clamp** vào maximum allowed timeout của service.
## 8. Cài đặt client PendingRequests

Một handler có thể quản lý pending map và Promise cho từng Channel. Ví dụ giả định:

- `Request`, `Response` và `CancelRequest` là POJO không reference-counted.
- Encoder/decoder tương ứng đã được đặt **trước `PendingRequests`** trong pipeline.
- `PendingRequests` nằm trước business handler: inbound Response đi qua decoder rồi tới tracker; outbound Request từ tracker đi ngược qua encoder.
- Mọi thao tác sửa map chạy trên EventLoop của Channel.

### Message model tối giản

```java
public final class Request {
    private final long requestId;
    private final String payload;
    private final long timeoutBudgetMillis;

    public Request(long requestId, String payload,
                   long timeoutBudgetMillis) {
        this.requestId = requestId;
        this.payload = payload;
        this.timeoutBudgetMillis = timeoutBudgetMillis;
    }

    public long requestId() { return requestId; }
    public String payload() { return payload; }
    public long timeoutBudgetMillis() { return timeoutBudgetMillis; }
}

public final class Response {
    private final long requestId;
    private final String payload;
    private final String error;

    public Response(long requestId, String payload, String error) {
        this.requestId = requestId;
        this.payload = payload;
        this.error = error;
    }

    public long requestId() { return requestId; }
    public String payload() { return payload; }
    public String error() { return error; }
}

public final class CancelRequest {
    private final long requestId;

    public CancelRequest(long requestId) {
        this.requestId = requestId;
    }

    public long requestId() { return requestId; }
}
```

Trong protocol thật, các class này cần serializer/deserializer có version, length limit, authentication context và status code rõ ràng.

### PendingRequests handler

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingRequests extends ChannelInboundHandlerAdapter {
    private static final class Pending {
        final Promise<Response> promise;
        ScheduledFuture<?> timeout;

        Pending(Promise<Response> promise) {
            this.promise = promise;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private ChannelHandlerContext ctx;
    private long nextId = 1L;
    private long lateResponses;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    // Gọi method này từ EventLoop của Channel.
    public io.netty.util.concurrent.Future<Response> send(
            String payload, long timeoutMillis) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "send must run on the Channel EventLoop"
            );
        }
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException(
                "timeoutMillis must be positive"
            );
        }

        Promise<Response> promise = ctx.executor().newPromise();

        if (!ctx.channel().isActive()) {
            promise.tryFailure(new ClosedChannelException());
            return promise;
        }

        long id = nextRequestId();
        Pending entry = new Pending(promise);

        // Đăng ký trước write để không mất response đến nhanh.
        pending.put(id, entry);

        entry.timeout = ctx.executor().schedule(
            () -> onTimeout(id, entry),
            timeoutMillis,
            TimeUnit.MILLISECONDS
        );

        promise.addListener(result -> {
            if (result.isCancelled()) {
                cancelLocal(id, entry, true);
            }
        });

        ChannelFuture write = ctx.writeAndFlush(
            new Request(id, payload, timeoutMillis)
        );

        write.addListener((ChannelFutureListener) result -> {
            if (!result.isSuccess() && pending.remove(id, entry)) {
                cancelTimer(entry);
                promise.tryFailure(result.cause());
            }
        });

        return promise;
    }

    private long nextRequestId() {
        for (;;) {
            long candidate = nextId++;
            if (candidate != 0L && !pending.containsKey(candidate)) {
                return candidate;
            }
        }
    }

    private void onTimeout(long id, Pending entry) {
        if (!pending.remove(id, entry)) {
            return;
        }

        entry.timeout = null;
        entry.promise.tryFailure(
            new TimeoutException("Request " + id + " timed out")
        );

        // CANCEL là best-effort; timeout cục bộ vẫn đã kết thúc.
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(new CancelRequest(id));
        }
    }

    private void cancelLocal(long id, Pending entry,
                             boolean notifyPeer) {
        if (!pending.remove(id, entry)) {
            return;
        }

        cancelTimer(entry);

        if (notifyPeer && ctx.channel().isActive()) {
            ctx.writeAndFlush(new CancelRequest(id));
        }
    }

    private static void cancelTimer(Pending entry) {
        if (entry.timeout != null) {
            entry.timeout.cancel(false);
            entry.timeout = null;
        }
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (message instanceof Response) {
            Response response = (Response) message;
            Pending entry = pending.remove(response.requestId());

            if (entry == null) {
                // Unknown, duplicate hoặc late response.
                lateResponses++;
                return;
            }

            cancelTimer(entry);
            entry.promise.trySuccess(response);
            return;
        }

        ctx.fireChannelRead(message);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        failAll(new IllegalStateException(
            "PendingRequests handler removed"
        ));
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        failAll(cause);
        ctx.fireExceptionCaught(cause);
    }

    private void failAll(Throwable cause) {
        Map<Long, Pending> remaining = new HashMap<>(pending);
        pending.clear();

        for (Pending entry : remaining.values()) {
            cancelTimer(entry);
            entry.promise.tryFailure(cause);
        }
    }

    public int pendingCount() {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Read pending state on the EventLoop"
            );
        }
        return pending.size();
    }

    public long lateResponseCount() {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Read metrics on the EventLoop"
            );
        }
        return lateResponses;
    }
}
```

Đây là ví dụ tập trung vào ownership/state per-Channel. Encoder outbound phải hỗ trợ cả `Request` và `CancelRequest`; decoder inbound phải phát `Response`. Nếu response là message reference-counted, nhánh late/unknown phải release nó trước khi drop; ví dụ Response là POJO nên không cần.

`send` yêu cầu được gọi trên EventLoop. API công khai được gọi từ thread khác phải dispatch về `ctx.executor().execute(...)` trước khi sửa map; không truy cập `HashMap` từ nhiều thread.

## 9. Vì sao phải đăng ký trước write?

Giả sử client làm sai thứ tự:

```text
1. write request
2. server xử lý rất nhanh
3. response về client
4. client tìm pending map -> chưa có entry
5. client bỏ response
6. client mới thêm entry và đợi timeout
```

Đây là race dù TCP đảm bảo thứ tự bytes trong một connection. Response có thể được xử lý ngay sau khi outbound write được flush, trong khi code caller chưa kịp đăng ký Promise.

Trình tự đúng:

```text
1. tạo ID + Promise
2. pending.put(ID, entry)
3. schedule timeout
4. write request
5. response/timeout/write-failure cạnh tranh trên EventLoop
6. chỉ nhánh remove(ID, sameEntry) thành công được hoàn tất request
```

Đăng ký timer trước write cũng giúp response timeout bao gồm thời gian chờ outbound queue. Nếu protocol muốn timer chỉ bắt đầu sau khi write hoàn tất, có thể schedule trong write listener; nhưng khi đó cần write deadline riêng để request không nằm trong queue vô hạn.

## 10. Race giữa response, timeout, cancellation và write failure

Bốn sự kiện có thể xảy ra gần nhau:

- Response được decode và đi tới tracker.
- Timer được EventLoop thực thi.
- Caller gọi Promise.cancel từ thread khác.
- Write Future báo lỗi.

Cách giải quyết không phải thêm nhiều boolean tùy tiện. Ta xác định **một nơi sở hữu state** (EventLoop) và dùng thao tác remove có điều kiện.

| Sự kiện thắng trước | Hành động | Sự kiện đến sau |
|---|---|---|
| Response | Remove pending, cancel timer, trySuccess | Timeout/cancel/write failure thấy entry không còn, không làm gì |
| Timeout | Remove pending, tryFailure timeout, gửi CANCEL best-effort | Response thành late/unknown và bị drop |
| Caller cancel | Listener chạy trên EventLoop, remove pending, cancel timer, gửi CANCEL | Response muộn bị drop |
| Write failure | Remove pending, cancel timer, tryFailure write cause | Timer/response không còn entry để complete |
| Channel close | Clear map, cancel timer, fail mọi Promise | Callback còn lại thấy entry không tồn tại |

Một điểm quan trọng: `Promise.cancel()` có thể được gọi từ thread khác; Netty Promise bảo đảm trạng thái hoàn tất an toàn, còn listener được dispatch theo executor. Mọi mutation của pending map vẫn phải diễn ra trên EventLoop.

### Vì sao cần remove có expected entry?

Nếu ID được tái sử dụng hoặc callback cũ vẫn đang nằm trong queue, callback cũ có thể xóa nhầm request mới dùng cùng ID. Mẫu `remove(id, entry)` bảo vệ khỏi trường hợp đó. Response chỉ mang ID nên còn cần session epoch/generation nếu protocol cho phép ID reuse.

## 11. Local Future cancellation không tự hủy remote work

Có ba hành động khác nhau:

1. **Caller hủy Future/Promise:** caller không còn muốn đợi kết quả ở local.
2. **Client gửi CANCEL message:** protocol yêu cầu server dừng hoặc bỏ kết quả của request tương ứng.
3. **Server thực sự dừng công việc:** worker/database/external service phải hỗ trợ cancellation và có thể dừng an toàn.

`promise.cancel(false)` chỉ tác động đến Promise ở local. Nó **không tự phát một gói TCP CANCEL** và không thể thu hồi bytes đã gửi. Vì vậy cần explicit protocol message nếu server có thể dừng công việc.

Ngay cả khi server nhận CANCEL, không thể đảm bảo tác vụ đã dừng ngay:

- Request có thể chưa tới server.
- Server có thể đã xử lý xong và gửi response.
- Worker có thể đang ở một API không hỗ trợ interrupt/cancel.
- Transaction có thể đã commit và không thể rollback chỉ vì client đổi ý.
- Cancel message có thể đến sau response hoặc khi connection đã đóng.

**Cancellation là best-effort và cooperative.** API nên diễn đạt trạng thái như “cancel requested”, “cancelled before commit”, “already completed” nếu nghiệp vụ cần phân biệt.

## 12. CancellationToken và điểm dừng an toàn ở server

Server cần truyền một cancellation token tới các bước xử lý có thể dừng an toàn:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (isCancelled() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException();
        }
    }
}
```

Worker kiểm tra token tại các điểm phù hợp:

```java
Result process(Request request, CancellationToken token) {
    token.throwIfCancelled();

    Data data = loadData(request.payload());

    token.throwIfCancelled();

    Result result = calculate(data);

    token.throwIfCancelled();
    return result;
}
```

`loadData` và `calculate` là hàm nghiệp vụ minh họa. Nếu một bước blocking không hỗ trợ interruption, cancellation chỉ được nhận ra khi bước đó trả về; hãy đặt timeout ở tầng database/HTTP/file I/O tương ứng.

Với transaction, xác định **điểm commit**: trước commit có thể abort/rollback; sau commit cần trả kết quả đã hoàn tất hoặc cung cấp API tra cứu trạng thái. Không được giả định token có thể đảo ngược side effect đã xảy ra.
## 13. Server task registry và xử lý CANCEL

Server cần một registry cho công việc đang chạy. Registry thường nằm trong handler per-Channel, còn worker pool được chia sẻ và có giới hạn. EventLoop sở hữu map; worker chỉ đọc request immutable, kiểm tra token và gửi kết quả về EventLoop.

Một cấu trúc đơn giản:

```text
Map<RequestId, RunningRequest>

RunningRequest:
  CancellationToken token
  Future<?> workerFuture
  deadline / task metadata
```

Ví dụ handler rút gọn:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;

public final class ServerRequestHandler
        extends ChannelInboundHandlerAdapter {

    private static final class Running {
        final CancellationToken token = new CancellationToken();
        Future<?> workerFuture;

        void cancel() {
            token.cancel();
            if (workerFuture != null) {
                workerFuture.cancel(true);
            }
        }
    }

    private final ExecutorService workerPool;
    private final int maxInFlight;
    private final Map<Long, Running> running = new HashMap<>();

    public ServerRequestHandler(ExecutorService workerPool,
                                int maxInFlight) {
        this.workerPool = workerPool;
        this.maxInFlight = maxInFlight;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (message instanceof CancelRequest) {
            cancel(ctx, ((CancelRequest) message).requestId());
            return;
        }

        if (message instanceof Request) {
            start(ctx, (Request) message);
            return;
        }

        ctx.fireChannelRead(message);
    }

    private void start(ChannelHandlerContext ctx, Request request) {
        long id = request.requestId();

        if (running.containsKey(id)) {
            ctx.writeAndFlush(errorResponse(id, "DUPLICATE_REQUEST_ID"));
            return;
        }

        if (running.size() >= maxInFlight) {
            ctx.writeAndFlush(errorResponse(id, "OVERLOADED"));
            return;
        }

        Running task = new Running();
        running.put(id, task);

        try {
            task.workerFuture = workerPool.submit(() -> {
                Response response;

                try {
                    task.token.throwIfCancelled();

                    String value = processRequest(
                        request.payload(), task.token
                    );

                    task.token.throwIfCancelled();
                    response = successResponse(id, value);
                } catch (CancellationException cancelled) {
                    return;
                } catch (Exception failure) {
                    response = errorResponse(
                        id, safeErrorCode(failure)
                    );
                }

                Response completed = response;
                ctx.executor().execute(() -> {
                    boolean stillCurrent = running.remove(id, task);
                    if (stillCurrent &&
                            !task.token.isCancelled() &&
                            ctx.channel().isActive()) {
                        ctx.writeAndFlush(completed);
                    }
                });
            });
        } catch (RejectedExecutionException rejected) {
            running.remove(id, task);
            ctx.writeAndFlush(errorResponse(id, "OVERLOADED"));
        }
    }

    private void cancel(ChannelHandlerContext ctx, long id) {
        Running task = running.remove(id);
        if (task == null) {
            // CANCEL có thể đến muộn sau khi response đã gửi.
            return;
        }

        task.cancel();
        // Future.cancel(true) không bảo đảm mọi I/O/DB dừng ngay.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelAll();
    }

    private void cancelAll() {
        for (Running task : running.values()) {
            task.cancel();
        }
        running.clear();
    }

    private String processRequest(String payload,
                                  CancellationToken token) {
        token.throwIfCancelled();
        return "processed:" + payload;
    }

    private Response successResponse(long id, String value) {
        return new Response(id, value, null);
    }

    private Response errorResponse(long id, String code) {
        return new Response(id, null, code);
    }

    private String safeErrorCode(Throwable failure) {
        return "PROCESSING_FAILED";
    }
}
```

Các hàm `processRequest`, `successResponse`, `errorResponse` và `safeErrorCode` là phần minh họa cần điều chỉnh cho protocol cụ thể. `workerPool` nên là executor **bounded**; không dùng unbounded queue cho request từ mạng.

### Vì sao worker completion phải quay về EventLoop?

Worker không được sửa `running` hoặc gọi business pipeline trực tiếp từ thread của nó. Nó gửi kết quả về:

```java
ctx.executor().execute(() -> {
    // Kiểm tra task còn là current và Channel còn active.
    // Sau đó mới write response.
});
```

Nếu CANCEL đến trước callback completion, task đã bị remove và response bị bỏ. Nếu completion chạy trước CANCEL, response có thể đã được gửi; CANCEL đến sau chỉ là thông điệp đến muộn và không thể thu hồi bytes đã gửi.



## 14. Deadline phía server và deadline propagation

Client có thể gửi budget còn lại trong request. Server:

1. Kiểm tra budget có hợp lệ và không âm.
2. Clamp vào max timeout của service.
3. Tạo deadline monotonic tại thời điểm nhận.
4. Tính remaining budget trước khi gọi dependency.
5. Truyền budget nhỏ hơn cho service tiếp theo.
6. Dừng hoặc bỏ kết quả nếu deadline hết trước khi commit/gửi response.

Ví dụ tính deadline trong process:

```java
long budgetMillis = Math.min(
    request.timeoutBudgetMillis(),
    MAX_SERVER_BUDGET_MILLIS
);

long budgetNanos = TimeUnit.MILLISECONDS.toNanos(budgetMillis);
long deadlineNanos = System.nanoTime() + budgetNanos;

// Trước mỗi bước xử lý:
long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Server deadline exceeded");
}
```

Ví dụ giả định budget đã được validate và clamp; trong code production cần xử lý overflow khi cộng deadline và chuyển đơn vị. Có thể dùng helper saturating arithmetic hoặc giới hạn budget tối đa đủ nhỏ.

Khi gọi service downstream, chỉ truyền **remaining budget**, không reset về timeout mặc định:

```java
long remaining = deadlineNanos - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException();
}

downstreamClient.call(
    request,
    Math.max(1L, TimeUnit.NANOSECONDS.toMillis(remaining))
);
```

Đây là minh họa cho API client nhận timeout tương đối. Nếu chuyển milliseconds bị làm tròn xuống 0, hãy quy định rõ cách xử lý; ví dụ trên clamp tối thiểu 1 ms nhưng không được hiểu là gia hạn deadline tùy ý. Service downstream vẫn phải giới hạn tổng deadline theo policy.

### Deadline và cancellation có liên hệ nhưng không giống nhau

Deadline hết hạn là một lý do để **yêu cầu hủy**; caller cancel là một lý do khác. Server cũng có thể từ chối request do quota hoặc policy dù deadline còn nhiều. Hãy giữ trạng thái nguyên nhân riêng để metrics và error response có ý nghĩa.
## 15. Xử lý response đến muộn

Response đến sau khi pending entry đã bị remove là **late hoặc unknown response**. Không ghép nó với request khác, không tự đưa nó vào business handler như một response mới.

Trong `PendingRequests`, nhánh response không tìm thấy entry đã tăng `lateResponses` và drop response. Với protocol thực tế, có thể phân loại thêm:

- **Late response:** ID thuộc request từng pending nhưng đã timeout/cancel.
- **Duplicate response:** cùng ID đã được hoàn tất trước đó.
- **Unknown ID:** ID chưa từng được đăng ký trên session hiện tại.
- **Stale session:** response thuộc connection/epoch cũ.
- **Malformed response:** ID/metadata sai schema hoặc thiếu trường.

### Tombstone cho request đã hết hạn

Nếu cần phân biệt late với unknown, có thể giữ một **tombstone cache** có giới hạn và TTL:

```text
recentlyExpired:
  requestId -> terminal reason + expiry time

On timeout/cancel:
  remove pending
  add bounded tombstone

On response:
  if pending exists: complete
  else if tombstone exists: count as late/duplicate
  else: count as unknown
```

Không giữ tombstone vô thời hạn. Nếu có hàng triệu request/giây, cache không giới hạn sẽ trở thành memory leak mới. Dùng TTL, maximum entries, eviction và metric aggregate; không lưu payload/secret trong tombstone.

### Nếu response mang ByteBuf thì phải release khi drop

Trong ví dụ response là POJO. Nếu decoder phát message reference-counted như `ByteBuf`, `ByteBufHolder` hoặc object wrapper có ownership, khi tracker quyết định drop late response thì phải release đúng ownership:

```java
ReferenceCountUtil.release(lateMessage);
```

Nếu message không reference-counted, helper này không làm gì. Không release một message đã chuyển ownership cho downstream hoặc release lần nữa sau khi base handler đã auto-release.

## 16. Không tái sử dụng request ID quá sớm

Giả sử request ID 42 timeout, rồi client tái sử dụng ID 42 cho request mới. Một response cũ đến muộn cũng mang ID 42; client có thể ghép nhầm response cũ với request mới. Đây là lỗi correctness nghiêm trọng.

Cách tránh:

- Sequence ID tăng đơn điệu trong session, không reuse ID khi connection còn sống.
- Kết hợp session/connection epoch với sequence ID.
- Dùng UUID/128-bit correlation ID nếu cần qua nhiều connection/process.
- Với wraparound, kiểm tra collision và generation.
- Không dùng request ID đơn lẻ làm idempotency key cho nghiệp vụ.

Một protocol có thể biểu diễn correlation ID thành `(sessionEpoch, sequence)`. Response phải echo cả hai phần. Khi reconnect, epoch mới khiến response từ session cũ không thể match request mới.

## 17. CANCEL message là best-effort và có race riêng

Gửi `CancelRequest(requestId)` không đảm bảo server nhận được trước khi hoàn tất. Các trường hợp:

```text
A. CANCEL đến server trước REQUEST
   - Server có thể chưa biết ID.
   - Khi REQUEST tới sau, nếu protocol không ghi nhớ cancel, server vẫn chạy.

B. REQUEST đến trước, CANCEL đến khi worker đang chạy
   - Server đánh dấu token cancelled.
   - Worker dừng ở điểm an toàn.

C. Server hoàn tất và gửi RESPONSE trước CANCEL
   - Response có thể đã về client hoặc đang trên mạng.
   - CANCEL đến muộn; server không thể thu hồi kết quả đã gửi.

D. Channel đóng trước khi CANCEL được ghi
   - Không có bảo đảm server nhận cancel.
   - Server phải có deadline riêng để tránh task tồn tại vô hạn.
```

Trong cùng một TCP connection, bytes được nhận theo thứ tự gửi, nhưng cancellation có thể được gửi trên connection khác, qua proxy hoặc qua một control plane riêng; lúc đó thứ tự không còn được bảo đảm giữa các đường. Nếu protocol yêu cầu CANCEL đến trước REQUEST phải được ghi nhớ, server cần tombstone/sequence state bounded; nếu không, quy định CANCEL chỉ có tác dụng với request đã được server nhận.

### Có cần CANCEL_ACK?

Với nghiệp vụ cần biết kết quả cancellation, có thể định nghĩa:

```text
CANCEL_ACK:
  requestId
  status = CANCEL_ACCEPTED
         | ALREADY_COMPLETED
         | UNKNOWN_REQUEST
         | CANNOT_CANCEL
```

CANCEL_ACK chỉ xác nhận trạng thái server biết tại thời điểm trả lời. Nếu server báo `CANCEL_ACCEPTED`, cần định nghĩa rõ là đã đánh dấu yêu cầu, đã dừng worker hay đã rollback side effect. Không dùng một từ “cancelled” mơ hồ cho mọi giai đoạn.

## 18. Retry sau timeout và idempotency

Timeout làm kết quả trở nên **không chắc chắn**, không tự chứng minh request chưa chạy. Vì vậy retry phải dựa trên semantics nghiệp vụ.

| Loại thao tác | Retry sau timeout |
|---|---|
| Đọc dữ liệu idempotent | Thường có thể retry, nhưng cần giới hạn deadline/load |
| Ghi trạng thái đặt cùng giá trị | Có thể idempotent nếu contract bảo đảm |
| Tạo đơn hàng/thanh toán/chuyển tiền | Không retry mù; cần idempotency key và deduplication |
| Gửi email/notification | Có thể tạo side effect trùng; cần event ID/dedup |
| Tăng counter hoặc append event | Không idempotent nếu không có operation key |
| Transaction đã commit nhưng response mất | Tra cứu trạng thái theo operation ID |

**Request ID và idempotency key khác nhau:**

- Request ID dùng ghép một lần request-response trên connection/session.
- Idempotency key định danh **một thao tác nghiệp vụ** qua nhiều lần thử/reconnect.
- Khi retry, thường tạo request ID mới nhưng giữ nguyên idempotency key.
- Server lưu kết quả hoặc trạng thái theo principal + idempotency key với retention phù hợp.
- Nếu cùng key nhưng payload khác, reject conflict thay vì chạy thao tác mới.

Không hứa “exactly once delivery” chỉ bằng TCP, retry hay request ID. Hãy thiết kế **at-most-once effect** thông qua deduplication/transactional state khi nghiệp vụ yêu cầu, và cung cấp API query trạng thái khi client không biết kết quả.

## 19. Channel close và cleanup toàn bộ pending state

Khi Channel đóng, mọi pending request trên Channel đó không thể tiếp tục chờ response qua connection cũ. Handler phải:

1. Clear pending map.
2. Cancel tất cả timer.
3. Fail mọi Promise bằng lỗi connection/closed.
4. Gỡ cancellation callback/metadata không còn cần.
5. Hủy hoặc gửi cancellation best-effort cho các task local còn sở hữu.
6. Release ByteBuf/holder còn trong application queue.
7. Không write response/request mới trên Channel đã đóng.
8. Ghi metrics cho số request bị ảnh hưởng.

Ví dụ `PendingRequests.failAll(...)` clear map trước rồi mới complete Promise. Điều này tránh listener callback nhìn thấy entry cũ và thực hiện cleanup lần thứ hai.

### Reconnect tạo session mới

Không chuyển pending request cũ sang Channel mới một cách tự động. Với từng request:

- Nếu chắc chắn chưa write ra network, có thể tạo attempt mới theo policy.
- Nếu đã write nhưng chưa nhận response, trạng thái remote là **unknown**.
- Nếu operation idempotent, retry có cùng idempotency key.
- Nếu operation không idempotent, query trạng thái trước khi thử lại.
- Nếu reconnect, tạo session epoch/request correlation mới.

## 20. Timeout timer ở quy mô lớn

Mỗi request có một scheduled task là cách dễ triển khai và phù hợp nhiều ứng dụng. Nhưng nếu có hàng triệu request đồng thời, timer task và callback cancellation cũng tiêu thụ memory/CPU.

Các biện pháp:

- Đặt maximum in-flight requests per Channel và per service.
- Cancel timer ngay khi response/write failure/cancel/close hoàn tất.
- Không tạo một `HashedWheelTimer` mới cho mỗi request hoặc mỗi Channel.
- Chỉ dùng shared timer wheel/scheduler nếu profiling chứng minh EventLoop scheduled tasks là bottleneck.
- Với deadline rất nhiều, có thể gom theo bucket/time wheel hoặc deadline heap bounded.
- Không scan toàn bộ pending map trên mỗi event loop tick.
- Đặt metric cho pending count, scheduled timers, timeout rate và late response rate.
- Khi quá tải, reject sớm thay vì giữ hàng đợi không giới hạn.

`IdleStateHandler` phù hợp cho idle/read/write inactivity ở cấp Channel; nó **không thay thế per-request response timeout**, vì một Channel có thể vẫn có traffic của request khác trong khi một request cụ thể bị treo.

## 21. Backpressure và giới hạn pending requests

Client có thể gửi nhanh hơn server xử lý. Pending map tăng liên tục; mỗi entry giữ Promise, timer, trace context và metadata. Nếu giữ cả payload ByteBuf, memory tăng mạnh hơn.

Giới hạn nên có:

- `maxPendingRequestsPerChannel`.
- `maxPendingRequestsPerClient` hoặc per tenant.
- `maxPendingBytes` cho request chưa được ghi/đang chờ.
- Bounded worker queue phía server.
- `channel.isWritable()` và write-buffer watermark để điều tiết outbound.
- Request admission control và reject với status overload.
- Deadline tính từ lúc submit, bao gồm thời gian chờ queue.
- Hủy timer và cleanup khi request bị reject/cancel.

Không để request nằm trong queue lâu hơn deadline rồi mới gửi. Trước khi worker bắt đầu, kiểm tra remaining budget; nếu đã hết, bỏ task và trả deadline-exceeded.

### Write watermarks không phải hard memory cap

`Channel.isWritable()` phản ánh trạng thái outbound pending theo watermark của Channel. Nó không đo toàn bộ application queue, worker queue hoặc số bytes đã giữ trong object nghiệp vụ. Hệ thống vẫn cần quota riêng theo số request và bytes.

Nếu Channel không writable, producer có thể tạm dừng, giữ request trong bounded queue hoặc reject sớm. Khi writability thay đổi, `channelWritabilityChanged` là nơi tiếp tục producer theo policy. Không tạo thêm timer/ByteBuf vô hạn để chờ Channel writable.

## 22. Các timeout của Netty và vị trí cấu hình

Một số cơ chế có sẵn:

| Cơ chế | API | Phạm vi |
|---|---|---|
| TCP connect timeout | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Thời gian thiết lập kết nối |
| TLS handshake timeout | `SslHandler.setHandshakeTimeoutMillis` | Quá trình handshake TLS |
| Write timeout | `WriteTimeoutHandler` | Một outbound write chưa hoàn tất |
| Idle timeout | `IdleStateHandler` | Inbound/read/write inactivity ở Channel |
| Response timeout | Promise + `EventExecutor.schedule` | Một request cụ thể |
| End-to-end deadline | Application protocol | Ngân sách tổng qua nhiều hop |

Ví dụ cấu hình client:

```java
Bootstrap bootstrap = new Bootstrap()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(
                new WriteTimeoutHandler(5, TimeUnit.SECONDS)
            );
            ch.pipeline().addLast(
                new IdleStateHandler(
                    30, 0, 0, TimeUnit.SECONDS
                )
            );
            // Thêm TLS và protocol codecs theo đúng thứ tự.
        }
    });
```

Các giá trị chỉ là ví dụ. `IdleStateHandler(30,0,0)` theo dõi reader-idle; một Channel vẫn có thể nhận traffic của request khác trong khi một request cụ thể bị treo, vì vậy response timeout vẫn cần riêng. Write timeout không xác nhận server xử lý request.

Với `SslHandler`, đặt handshake timeout phù hợp qua API của phiên bản Netty đang dùng và đóng connection khi handshake thất bại/hết hạn. Đừng chờ handshake bằng `sync()` trong EventLoop.

## 23. EmbeddedChannel: kiểm thử response và cancellation

`EmbeddedChannel` cho phép kiểm thử pending state và outbound messages mà không cần socket. Trong test dưới đây không cài encoder/decoder; `Request` và `CancelRequest` đi qua outbound dưới dạng POJO, còn `Response` được bơm trực tiếp vào pipeline.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;

public final class PendingRequestEmbeddedCheck {
    public static void main(String[] args) {
        PendingRequests tracker = new PendingRequests();
        EmbeddedChannel channel = new EmbeddedChannel(tracker);

        try {
            Future<Response> result =
                tracker.send("lookup", 10_000);

            Object outbound = channel.readOutbound();
            if (!(outbound instanceof Request)) {
                throw new AssertionError("Expected Request outbound");
            }

            Request request = (Request) outbound;

            channel.pipeline().fireChannelRead(
                new Response(request.requestId(), "found", null)
            );
            channel.runPendingTasks();

            if (!result.isSuccess() ||
                    !"found".equals(result.getNow().payload())) {
                throw new AssertionError("Response not correlated");
            }

            if (tracker.pendingCount() != 0) {
                throw new AssertionError("Pending entry remains");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

### Test cancellation

```java
PendingRequests tracker = new PendingRequests();
EmbeddedChannel channel = new EmbeddedChannel(tracker);

try {
    Future<Response> future =
        tracker.send("slow-operation", 10_000);

    Object request = channel.readOutbound();
    if (!(request instanceof Request)) {
        throw new AssertionError("Request missing");
    }

    future.cancel(false);
    channel.runPendingTasks();

    Object cancel = channel.readOutbound();
    if (!(cancel instanceof CancelRequest)) {
        throw new AssertionError("Expected protocol CANCEL");
    }

    if (tracker.pendingCount() != 0) {
        throw new AssertionError("Cancelled request still pending");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

Test xác minh local state và ý định phát CANCEL; **không chứng minh server nhận hoặc dừng công việc**. Trong pipeline thật, encoder sẽ serialize CancelRequest thành bytes.

### Test Channel close

Tạo một hoặc nhiều pending requests, đóng EmbeddedChannel và xác minh:

- Promise fail với lỗi connection closed.
- Pending map về 0.
- Scheduled timeout đã bị cancel.
- Không có CANCEL/response được gửi trên Channel đã đóng trừ khi policy có một control channel riêng.
- Các ByteBuf còn do application sở hữu được release.

## 24. Kiểm thử timeout và race một cách ổn định

Không nên dựa vào `Thread.sleep` ngẫu nhiên để test timeout. Unit test cần điều khiển được thời gian.

Một hướng là trừu tượng hóa scheduler:

```java
public interface TimeoutScheduler {
    Cancellable schedule(Runnable task, long delayNanos);
}

public interface Cancellable {
    boolean cancel();
}
```

Production implementation bọc `ctx.executor().schedule(...)`. Test implementation giữ callback trong priority queue và chỉ chạy khi test gọi `advanceBy(...)`. Nhờ đó có thể kích hoạt chính xác:

- Timeout trước response.
- Response trước timeout.
- Cancel trước cả hai.
- Write failure sau khi timeout đã thắng.
- Channel close trong khi timer đang chờ.

`EmbeddedChannel.runScheduledPendingTasks()` chạy các scheduled task đã đến hạn theo clock thực của embedded event loop; không nên coi đây là API virtual-time tùy ý nếu test không điều khiển clock. Có thể giữ một integration test ngắn để xác minh wiring thực, nhưng unit test race nên dùng fake scheduler.

### Ma trận race cần có

| Race | Kết quả cần xác minh |
|---|---|
| Response và timeout cùng sẵn sàng | Chỉ một nhánh remove/complete thành công |
| Caller cancel ngay khi response tới | Promise chỉ có một terminal outcome |
| Write failure sau timeout | Không ghi đè timeout bằng lỗi write |
| Response sau cancel | Drop late response, không làm sống lại Promise |
| Channel close khi nhiều request pending | Tất cả Promise fail, timer cancel |
| CANCEL đến server sau response | Không đổi kết quả đã hoàn tất |
| Worker hoàn tất sau server CANCEL | Callback kiểm tra task identity/token rồi drop |
| Worker submit bị reject | Remove task và trả overload/failure |
| ID trùng request đang chạy | Reject duplicate, không ghi đè task cũ |
| Retry cùng idempotency key | Không tạo side effect trùng |
| Reconnect rồi response session cũ | Không match vào pending map session mới |
| Request timeout trong server queue | Bỏ task trước khi bắt đầu nếu deadline hết |

Với race khó tái hiện, dùng fake scheduler/executor và barrier có kiểm soát; không polling vòng lặp hoặc sleep kéo dài.

## 25. Quan sát và vận hành

Metrics/log nên phân biệt timeout, cancellation và late response:

| Metric | Mục đích |
|---|---|
| Pending requests gauge | Phát hiện request bị giữ lâu |
| Request timeout count/rate | Đo deadline breach |
| Caller cancellation count | Đo nhu cầu hủy từ client |
| Remote CANCEL sent/received/accepted | Phân biệt yêu cầu hủy và server xử lý |
| Late/unknown/duplicate response count | Phát hiện server chậm hoặc protocol mismatch |
| Write failure count | Phân biệt lỗi outbound với response timeout |
| Channel-close pending count | Đo request bị ảnh hưởng bởi disconnect |
| Server task queue depth/rejections | Phát hiện worker overload |
| Cancellation latency | Thời gian từ CANCEL đến khi worker dừng |
| Deadline remaining at each hop | Phát hiện downstream tiêu hết budget |
| Idempotency duplicate count | Theo dõi retry và dedupe |

Log nên có request ID, session epoch, operation name, timeout budget, terminal reason và trace ID. Không đưa payload, token hoặc dữ liệu nhạy cảm vào log. Tránh dùng request ID/Channel ID làm metric label có cardinality cao; dùng chúng trong log/trace.

Khi điều tra một timeout, hãy hỏi:

- Request đã được ghi ra Channel chưa?
- Write future hoàn tất hay thất bại?
- Server đã nhận request chưa?
- Server queue/worker bắt đầu và kết thúc lúc nào?
- CANCEL có được gửi/nhận không?
- Server đã commit side effect chưa?
- Response có đến muộn hay bị mất?
- Retry có dùng cùng idempotency key không?

## 26. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Coi timeout là server chưa xử lý | Retry có thể lặp side effect | Trạng thái unknown, idempotency/query status |
| Chỉ hủy local Future | Server vẫn chạy | Protocol CANCEL + cooperative token |
| Nghĩ CANCEL bảo đảm worker dừng ngay | Side effect vẫn có thể hoàn tất | Cancellation point và transaction boundary |
| Đăng ký pending sau write | Response nhanh bị coi là unknown | Register trước write |
| Ghép response theo thứ tự gửi | Sai khi multiplex/out-of-order | Correlation ID |
| Tái sử dụng request ID sớm | Late response ghép nhầm request mới | Session epoch/sequence không reuse |
| Dùng wall clock cho elapsed timeout | Clock jump làm timeout sai | Monotonic clock/scheduler |
| Reset timeout ở mỗi service | End-to-end latency vượt budget | Propagate remaining deadline |
| Timer không bị cancel sau response | Giữ task/metadata thừa | Cancel timer trên mọi terminal path |
| Không cleanup khi Channel close | Promise/timer/pending state leak | Fail all và cancel timers |
| Dùng unbounded pending map/worker queue | OOM khi overload | Admission control và bounded queues |
| Gửi CANCEL rồi coi đã hoàn tất | Nhầm requested với accepted/completed | CANCEL_ACK có semantics rõ |
| Retry non-idempotent request mù | Duplicate payment/order/event | Idempotency key + deduplication |
| Gọi sync/await trong EventLoop | Chặn I/O của nhiều Channel | Listener và scheduled callback |
| Worker sửa pending map trực tiếp | Data race | Dispatch completion về EventLoop |
| Bỏ qua response đến muộn | Có thể rò ByteBuf hoặc xử lý nhầm | Drop có metric và release đúng |
| Giữ tombstone vô hạn | Memory tăng | TTL và bounded cache |
| Timeout chỉ bắt đầu sau write nhưng không có write deadline | Request nằm outbound queue vô hạn | End-to-end deadline + write timeout |
| Dùng request ID như authentication | Peer có thể giả mạo/cancel request | Bind session/principal và authorize |
| Coi Future.cancel(true) là rollback | Side effect đã commit vẫn tồn tại | Transaction semantics và status query |

## 27. Bài tập thực hành

### Bài A — Phân biệt timeout

Với một RPC qua TLS, đặt connect timeout, handshake timeout, write timeout, response timeout và end-to-end deadline. Giải thích timer nào bắt đầu trước, timer nào có thể hết hạn trong khi timer khác vẫn còn.

### Bài B — Pending map

Cài đặt PendingRequests với 100 request đồng thời trên một Channel. Cho response trả về theo thứ tự ngẫu nhiên. Xác minh mỗi Promise nhận đúng response theo request ID.

### Bài C — Race response/timeout

Inject fake scheduler để kích hoạt timeout ngay trước và ngay sau khi response được đưa vào pipeline. Đảm bảo chỉ một terminal result và map không còn entry.

### Bài D — Local cancel và protocol CANCEL

Hủy Promise từ một thread ngoài EventLoop. Kiểm tra listener được dispatch về EventLoop, pending entry bị xóa và CancelRequest được ghi outbound. Giải thích vì sao điều này chưa chứng minh server đã dừng.

### Bài E — Server cooperative cancellation

Tạo worker có nhiều cancellation checkpoints. Gửi CANCEL trước khi worker bắt đầu, trong khi đang tính toán và sau khi transaction commit. Định nghĩa kết quả protocol cho từng trường hợp.

### Bài F — Late response

Cho request timeout rồi phát response với cùng ID. Xác minh client drop response, tăng late metric và không complete một request khác. Nếu response chứa ByteBuf, kiểm tra release đúng.

### Bài G — Channel close

Tạo nhiều pending request rồi đóng EmbeddedChannel. Xác minh Promise đều fail, scheduled tasks được cancel và pending count về 0.

### Bài H — Retry/idempotency

Giả lập server commit operation nhưng response bị drop. Client retry với request ID mới và idempotency key cũ. Xác minh server trả lại kết quả đã lưu thay vì tạo side effect thứ hai.

### Bài I — Deadline propagation

Tạo service A → B → C. Mỗi service tiêu thụ một phần budget và truyền remaining budget cho downstream. Xác minh tổng thời gian không được reset thành timeout mới ở mỗi hop.

### Câu hỏi nhanh và đáp án

1. **Timeout có chứng minh server chưa chạy?** Không.
2. **Request ID dùng làm gì?** Ghép response với request.
3. **Có thể ghép response theo thứ tự gửi?** Chỉ khi protocol bảo đảm tuần tự; multiplex thường cần ID.
4. **Vì sao register pending trước write?** Tránh response nhanh đến trước entry.
5. **Local Future.cancel có gửi CANCEL không?** Không tự động.
6. **CANCEL bảo đảm worker dừng ngay?** Không, cancellation cooperative.
7. **Timeout nên dùng clock nào?** Monotonic clock.
8. **Có gửi System.nanoTime sang máy khác?** Không, clock domain khác nhau.
9. **Deadline propagation dùng gì?** Remaining budget hoặc wall-clock deadline với clock-skew policy.
10. **Write Future success có phải response nghiệp vụ?** Không.
11. **Response đến sau timeout xử lý thế nào?** Drop/record late, không ghép vào request mới.
12. **Có thể reuse ID ngay sau timeout?** Không an toàn nếu late response còn có thể đến.
13. **Tombstone có cần giới hạn?** Có, dùng TTL/maximum size.
14. **Channel đóng cần làm gì?** Fail pending, cancel timers và cleanup task/resource.
15. **Future.cancel(true) có rollback DB?** Không.
16. **Retry thanh toán sau timeout có an toàn?** Chỉ với idempotency/dedup semantics phù hợp.
17. **CANCEL_ACK có nghĩa gì?** Theo contract; phải phân biệt accepted, stopped và already completed.
18. **Worker có được sửa pending map?** Không; gửi completion về EventLoop.
19. **IdleStateHandler thay response timeout?** Không, nó theo dõi inactivity cấp Channel.
20. **Pending map vô hạn có sao?** Có thể làm tăng memory; cần admission control.
21. **Timeout bắt đầu sau write có rủi ro gì?** Outbound queue có thể giữ request quá lâu nếu không có write deadline.
22. **Response và timeout cùng chạy có thể complete hai lần?** Không nếu state transition/remove/Promise completion được bảo vệ.
23. **EmbeddedChannel chứng minh remote cancellation?** Không; chỉ test local pipeline/state.
24. **Kết quả timeout nên được diễn đạt thế nào với side effect chưa rõ?** Outcome unknown, cần query status hoặc retry idempotent.

## 28. Checklist thiết kế timeout và cancellation

- [ ] Phân biệt connect, TLS handshake, write, response, idle và end-to-end deadline.
- [ ] Protocol có request ID/correlation ID và session scope rõ.
- [ ] Pending entry được đăng ký trước khi write.
- [ ] Pending map và timer được quản lý trên EventLoop.
- [ ] Timeout dùng scheduler/monotonic time, không dùng wall clock để đo elapsed.
- [ ] Mọi terminal path remove đúng entry và complete Promise một lần.
- [ ] Response đến muộn/unknown/duplicate được drop, đo metric và release nếu reference-counted.
- [ ] Request ID không reuse sớm; có epoch/generation khi cần.
- [ ] Local cancellation được phân biệt với protocol CANCEL và remote work cancellation.
- [ ] Server có task registry per-Channel/session, bounded worker pool và cooperative token.
- [ ] Worker completion quay về EventLoop và kiểm tra task identity/Channel state.
- [ ] Deadline/budget được clamp và propagate qua downstream.
- [ ] Retry dùng idempotency key/deduplication cho side effect không idempotent.
- [ ] Channel close fail pending promises, cancel timers và cleanup retained resources.
- [ ] Pending requests, worker queue, timers và tombstones đều có giới hạn.
- [ ] Backpressure và overload policy reject sớm thay vì queue vô hạn.
- [ ] Không blocking EventLoop bằng sleep/sync/await.
- [ ] EmbeddedChannel tests bao phủ response, cancel, timeout, late response và close.
- [ ] Integration tests bao phủ disconnect, retry, server cancellation và deadline propagation.
- [ ] Metrics phân biệt timeout, write failure, cancellation, late response và server overload.

## 29. Tổng kết

**Timeout giới hạn thời gian caller chờ; cancellation yêu cầu dừng công việc; late response là kết quả có thể đến sau khi caller đã kết thúc request.** Ba khái niệm này cần một protocol contract thống nhất với request ID, pending map, deadline, CANCEL semantics, cleanup và idempotency.

Trong Netty, hãy để EventLoop sở hữu state per-Channel, đăng ký pending trước write, dùng scheduler monotonic, và bảo đảm chỉ một terminal transition thắng giữa response/timeout/cancel/write failure/close. Local Future cancellation không tự hủy remote work; server cần cancellation cooperative và deadline riêng. Response đến muộn phải được nhận diện và drop đúng cách. Với nghiệp vụ có side effect, timeout có thể để lại outcome chưa biết, nên retry cần idempotency key và cơ chế tra cứu trạng thái. Kết hợp giới hạn in-flight, backpressure, cleanup và kiểm thử race bằng `EmbeddedChannel` giúp giao thức Netty hoạt động ổn định khi mạng chậm, client ngắt kết nối hoặc server hoàn tất công việc muộn.


