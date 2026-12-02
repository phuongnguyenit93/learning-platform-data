# Tương quan phản hồi và xử lý phản hồi không còn người chờ

> **Chương: TCP client**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`.  
> **Trọng tâm:** Một TCP client gửi nhiều yêu cầu trên cùng kết nối phải ghép từng phản hồi với đúng người chờ, kể cả khi phản hồi **không đến theo thứ tự gửi**, đến sau timeout/cancellation, bị trùng hoặc xuất hiện sau reconnect. Không được để một phản hồi muộn hoàn tất nhầm request mới, giữ Future vô hạn, hay làm nghẽn EventLoop.

## 1. Bài toán: nhiều request, một kết nối TCP

TCP bảo đảm thứ tự **bytes** trên một kết nối, nhưng điều đó không có nghĩa server luôn xử lý xong các yêu cầu theo thứ tự nhận. Một server có thể gửi response theo thứ tự khác nếu nó xử lý yêu cầu song song.

Ví dụ client gửi:

~~~text
T0: gửi request #101 (truy vấn chậm)
T1: gửi request #102 (truy vấn nhanh)
T2: nhận response #102
T3: timeout request #101
T4: nhận response #101 (đã quá muộn)
~~~

Nếu client ghép response với “request đầu tiên trong queue”, nó có thể trả kết quả #102 cho caller đang đợi #101. Nếu vẫn giữ #101 trong map sau timeout, bộ nhớ có thể tăng vô hạn. Nếu dùng lại ID #101 cho một request khác, response muộn có thể được giao **nhầm người**.

Mô hình đúng sử dụng một **correlation ID** gắn với request và được server trả lại trong response:

~~~mermaid
sequenceDiagram
    participant A as Caller A
    participant C as Netty TCP Client
    participant S as TCP Server
    participant B as Caller B
    A->>C: send() tạo ID 101, Future A
    C->>S: 101|ECHO|slow
    B->>C: send() tạo ID 102, Future B
    C->>S: 102|ECHO|fast
    S-->>C: 102|OK|fast
    C-->>B: Complete Future B
    Note over C: Timeout ID 101; xóa pending
    C-->>A: Future A thất bại vì timeout
    S-->>C: 101|OK|slow
    Note over C: Không còn người chờ ID 101
    Note over C: Bỏ qua hoặc xử lý theo policy, KHÔNG giao lại
~~~

**Quy tắc quan trọng:** Response được ghép dựa trên ID, **không** dựa trên thứ tự `channelRead`, số lần đọc TCP hoặc thứ tự các `ChannelFuture`.

## 2. Tại sao TCP ordering chưa đủ?

TCP chỉ bảo đảm bytes gửi trên cùng một kết nối được nhận theo đúng thứ tự. Cần phân biệt ba thứ tự:

| Thứ tự | Ai quyết định | Có nhất thiết giống nhau? |
|---|---|---|
| Thứ tự request được client ghi vào stream | Client và thứ tự write thực tế | Không tự xác định thứ tự hoàn thành |
| Thứ tự server xử lý xong request | Executor/business service | Có thể khác thứ tự request |
| Thứ tự response được server ghi ra stream | Server application | Có thể khác thứ tự request nếu protocol cho phép |

Nếu protocol **bắt buộc response FIFO**, server phải giữ đúng thứ tự hoặc chỉ cho phép một outstanding request. Nhưng nếu protocol cho phép multiplexing, client cần correlation ID.

### 2.1. TCP framing khác correlation

Framing giải quyết:

> “Đâu là ranh giới của một message?”

Correlation giải quyết:

> “Message phản hồi này thuộc request nào, và còn ai đang chờ hay không?”

Ví dụ một response có bytes trên wire:

~~~text
[4-byte length][101|OK|done]
~~~

`LengthFieldBasedFrameDecoder` tách payload `101|OK|done`, `StringDecoder` chuyển bytes thành String, rồi **correlator** parse ID 101 và tìm request đang chờ.

Nếu không có framing, một `channelRead` có thể chứa nửa response hoặc nhiều response. Nếu có framing nhưng thiếu correlation, client vẫn có thể gán response sai Future khi server trả kết quả không theo thứ tự.

## 3. Hợp đồng giao thức mẫu

Bài dùng protocol text để làm rõ ID và ownership. Trên TCP:

~~~text
Frame = [4-byte payload length, big-endian][UTF-8 payload]
Max payload: 8192 bytes
~~~

Payload request:

~~~text
requestId|COMMAND|body
~~~

Payload response:

~~~text
requestId|STATUS|body
~~~

Ví dụ:

~~~text
Request:  42|ECHO|xin chào
Response: 42|OK|xin chào
~~~

Quy định:

- `requestId` là số nguyên dương dạng ASCII decimal, tối đa 19 chữ số, nằm trong miền `long` có dấu của Java.
- `COMMAND` là token chữ hoa, ví dụ `ECHO`, `LOOKUP`.
- `STATUS` là token chữ hoa, ví dụ `OK`, `FAILED`, `NOT_FOUND`.
- Phần `body` có thể chứa ký tự `|`; chỉ hai dấu phân cách đầu là cấu trúc header text.
- Length header đếm **bytes UTF-8**, không đếm `String.length()`.
- Mỗi response cho một request phải mang lại **đúng ID** do client gửi.
- Nếu giao thức có server push, phải có namespace/message type riêng; không xử lý nhầm push như response.

Đây là giao thức minh họa, **không** có authentication, version negotiation hoặc checksum. Trong hệ thống thật, định nghĩa thêm TLS, giới hạn và chính sách protocol rõ ràng.

### 3.1. Correlation ID không phải authentication

ID giúp ghép response và đo thời gian, nhưng không chứng minh quyền truy cập. Không dùng request ID hoặc địa chỉ IP làm danh tính người dùng; authorization thuộc tầng đã xác thực.

### 3.2. ID phải duy nhất trong khoảng thời gian nào?

Tối thiểu, ID phải duy nhất giữa các request **đang chờ** trên cùng kết nối. Để loại bỏ nguy cơ gán response muộn cho request mới, chính sách mạnh hơn là:

- ID **tăng đơn điệu, không tái sử dụng** trong toàn bộ vòng đời của một kết nối;
- Khi ID sắp tràn miền, **ngừng gửi/reconnect** thay vì quay về 1;
- Mỗi lần reconnect có một correlator mới và một bảng pending mới;
- Nếu protocol/gateway có thể chuyển response qua session mới, thêm `sessionId/epoch` vào wire contract để phân biệt các thế hệ kết nối.

Dùng `System.currentTimeMillis()` làm ID hoặc xoay vòng modulo một số nhỏ không bảo đảm uniqueness.

## 4. Bảng pending: ai đang chờ phản hồi?

Client thường giữ:

~~~text
Map<requestId, PendingRequest>

PendingRequest:
    CompletableFuture<Reply> result
    scheduled timeout task
    (có thể thêm deadline, trace, admission lease)
~~~

Luồng gửi:

1. Caller gọi `send(command, body, timeout)`.
2. Client kiểm tra Channel active, payload length, quota in-flight.
3. Tạo ID mới không trùng.
4. Đặt một entry vào bảng pending **trước khi write ra socket**.
5. Đăng ký timeout.
6. Encode và write request với ID.
7. Khi response đến, parse ID → tìm đúng entry → remove → cancel timer → complete đúng Future.

**Tại sao phải đăng ký pending trước write?** Với server loopback nhanh, phản hồi có thể về rất sớm. Nếu gửi trước, thêm pending sau, inbound handler có thể thấy một response hợp lệ nhưng không tìm thấy ai đang chờ.

### 4.1. State machine của request

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PENDING: Được admit, có ID và timer
    QUEUED --> TERMINAL: Cancel / deadline trước lúc gửi
    PENDING --> SUCCEEDED: Response matching ID
    PENDING --> TIMED_OUT: Deadline hết
    PENDING --> CANCELLED: Caller cancel
    PENDING --> FAILED: Write error / channel inactive
    SUCCEEDED --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
    TERMINAL --> [*]
~~~

Bất biến: mỗi request chỉ được chuyển sang **một trạng thái kết thúc**. Nếu timeout và response đến gần như đồng thời, sự kiện nào remove entry khỏi map trước sẽ quyết định kết quả cuối cùng.

### 4.2. Bảng xử lý các tình huống

| Sự kiện | Entry còn trong pending? | Hành động |
|---|---|---|
| Response matching ID, chưa timeout | Có | Remove, cancel timer, complete Future |
| Response sai ID | Không | Unmatched metric, drop hoặc đóng theo policy |
| Response đến sau timeout | Không | Không complete Future mới; xử lý như orphan |
| Response đến sau caller cancel | Không | Không phục hồi request đã cancel |
| Response trùng ID đã hoàn tất | Không | Duplicate/unmatched; không complete lần hai |
| Write thất bại | Có thể | Remove, cancel timer, fail đúng Future |
| Channel đóng | Nhiều entry | Fail toàn bộ pending, cancel timers |
| ID bị tái sử dụng | Có thể match nhầm | **Thiết kế tránh tái sử dụng**, không dựa vào may mắn |

## 5. Tại sao dùng EventLoop confinement?

`channelRead0`, `channelInactive`, write listener và các scheduled timeout task của Channel đều có thể được tổ chức trên EventLoop của Channel. Ta chọn mô hình:

> **Tất cả thao tác đọc/ghi `pending`, tăng ID và cập nhật bộ đếm correlation chạy trên cùng EventLoop của Channel.**

Nhờ vậy có thể dùng `HashMap` thông thường thay vì tự ghép nhiều lock:

~~~text
Caller thread A ─┐
Caller thread B ─┼→ ctx.executor().execute(...) → Channel EventLoop
Caller thread C ─┘                                 │
                                    HashMap pending, nextId
                                    │       │       │
                            write callback timeout inbound
                                    └── cùng EventLoop ──┘
~~~

Điều này **không** làm `CompletableFuture` tự động chỉ chạy callback trên EventLoop. User có thể gọi `cancel()` từ thread khác; callback completion cũng có thể chạy trong thread hoàn tất Future. Vì vậy mọi thao tác vào map từ ngoài phải được gửi qua EventLoop.

### 5.1. Nguy cơ khi complete CompletableFuture trên EventLoop

`CompletableFuture.complete(...)` có thể chạy các `thenApply`/`whenComplete` **không async** của caller ngay trên thread complete, tức EventLoop. Nếu callback user làm JDBC blocking hoặc xử lý CPU nặng, chính correlator có thể làm nghẽn toàn bộ I/O.

Caller nên viết:

~~~java
client.send("ECHO", "hello", Duration.ofSeconds(2))
    .whenCompleteAsync((reply, error) -> {
        // Xử lý ứng dụng, không chạy trên Netty EventLoop.
        consumeOnApplicationExecutor(reply, error);
    }, applicationCallbackExecutor);
~~~

`applicationCallbackExecutor` phải được quản lý, có giới hạn queue và xử lý rejection theo contract. Một thiết kế production chặt chẽ hơn có thể cung cấp API callback do adapter tự dispatch trên executor riêng, thay vì để người dùng tùy ý gắn callback đồng bộ nặng.

**Không gọi** `future.get()`, `join()` hoặc `sync()` trong `channelRead0` hay callback EventLoop để đợi business response.

## 6. Wire codec thuần Java cho response

Trước khi thiết kế handler, tách phần parse wire ra khỏi quản lý Channel.

~~~java
// Reply.java
import java.util.Objects;

public final class Reply {
    private final long id;
    private final String status;
    private final String body;

    public Reply(long id, String status, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id;
        this.status = Objects.requireNonNull(status);
        this.body = Objects.requireNonNull(body);
    }

    public long id() {
        return id;
    }

    public String status() {
        return status;
    }

    public String body() {
        return body;
    }
}
~~~

~~~java
// ReplyWire.java
public final class ReplyWire {
    private ReplyWire() {}

    public static Reply parse(String wire) {
        if (wire == null) {
            throw new IllegalArgumentException("null response");
        }

        int a = wire.indexOf('|');
        int b = a < 0 ? -1 : wire.indexOf('|', a + 1);

        if (a < 1 || a > 19 || b <= a + 1) {
            throw new IllegalArgumentException("bad response shape");
        }

        String idText = wire.substring(0, a);
        for (int i = 0; i < idText.length(); i++) {
            char c = idText.charAt(i);
            if (c < '0' || c > '9') {
                throw new IllegalArgumentException("non-decimal id");
            }
        }

        final long id;
        try {
            id = Long.parseLong(idText);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("id overflow", overflow);
        }
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        String status = wire.substring(a + 1, b);
        if (!status.matches("[A-Z_]{1,24}")) {
            throw new IllegalArgumentException("bad status");
        }

        return new Reply(id, status, wire.substring(b + 1));
    }
}
~~~

### 6.1. Bảo vệ trường ID và status

Parser giới hạn độ dài ID và chỉ chấp nhận ASCII decimal, không parse tự do một chuỗi hàng triệu ký tự. Framing decoder sẽ giới hạn payload tổng, nhưng từng trường quan trọng vẫn cần validation riêng.

Phần body được giữ nguyên kể cả dấu `|` sau dấu phân cách thứ hai, ví dụ `77|OK|a|b|c` trả `body() == "a|b|c"`.

### 6.2. Correlator không hiểu nghiệp vụ trong body

Correlator chỉ nên kiểm tra `requestId` và phân biệt response hợp lệ về mặt protocol. Việc `status == NOT_FOUND` có ý nghĩa gì thuộc contract ứng dụng; caller hoặc service adapter quyết định có coi là kết quả thành công hay lỗi nghiệp vụ. Không lấy `status` làm khóa tra pending.

## 7. ResponseCorrelationHandler: triển khai mẫu đầy đủ

Đây là handler cho **một** TCP Channel dùng Netty 4.1.x, Java 11+. Nó có:

- Bảng pending theo request ID;
- ID tăng không tái sử dụng trong connection;
- In-flight quota;
- Timeout dựa trên `System.nanoTime()`, tính từ lúc gọi API;
- Xử lý `ChannelFuture` write failure;
- Cancellation từ thread caller bằng cách dispatch về EventLoop;
- Phản hồi out-of-order, duplicate và orphan;
- Cleanup khi Channel inactive hoặc handler removed.

Đặt handler ở cuối child/client pipeline để inbound đã là String và outbound bắt đầu ở business context.

~~~java
// ResponseCorrelationHandler.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.channels.ClosedChannelException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ResponseCorrelationHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_PAYLOAD_BYTES = 8192;
    private static final Duration MAX_TIMEOUT =
        Duration.ofSeconds(60);

    private static final class Pending {
        final CompletableFuture<Reply> result;
        ScheduledFuture<?> timeout;

        Pending(CompletableFuture<Reply> result) {
            this.result = result;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final int maxInFlight;

    // Chỉ truy cập nextId và pending trên owner EventLoop.
    private long nextId = 1;
    private long unmatchedResponses;

    private volatile ChannelHandlerContext context;

    public ResponseCorrelationHandler(int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be >= 1");
        }
        this.maxInFlight = maxInFlight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.context = ctx;
    }

    /**
     * Thread-safe API để gọi từ ngoài EventLoop.
     * Future hoàn thành bất đồng bộ hoặc thất bại theo nguyên nhân.
     */
    public CompletableFuture<Reply> send(
            String command, String body, Duration timeout) {

        CompletableFuture<Reply> result = new CompletableFuture<>();

        final long timeoutNanos;
        try {
            Objects.requireNonNull(command, "command");
            Objects.requireNonNull(body, "body");
            Objects.requireNonNull(timeout, "timeout");

            if (!command.matches("[A-Z_]{1,16}")) {
                throw new IllegalArgumentException("invalid command");
            }
            if (timeout.isZero() || timeout.isNegative()
                    || timeout.compareTo(MAX_TIMEOUT) > 0) {
                throw new IllegalArgumentException("invalid timeout");
            }
            timeoutNanos = timeout.toNanos();
        } catch (RuntimeException invalid) {
            result.completeExceptionally(invalid);
            return result;
        }

        // Bắt đầu deadline trước khi enqueue vào EventLoop.
        final long started = System.nanoTime();
        ChannelHandlerContext ctx = context;

        if (ctx == null) {
            result.completeExceptionally(
                new IllegalStateException("Channel handler not ready"));
            return result;
        }

        try {
            ctx.executor().execute(
                () -> sendOnEventLoop(
                    ctx, command, body, timeoutNanos, started, result));
        } catch (RejectedExecutionException shuttingDown) {
            result.completeExceptionally(shuttingDown);
        }

        return result;
    }

    private void sendOnEventLoop(
            ChannelHandlerContext ctx,
            String command,
            String body,
            long timeoutNanos,
            long started,
            CompletableFuture<Reply> result) {

        // Caller có thể cancel trước khi task được chạy.
        if (result.isDone()) {
            return;
        }

        long remaining = timeoutNanos - (System.nanoTime() - started);
        if (remaining <= 0) {
            result.completeExceptionally(
                new TimeoutException("expired before write"));
            return;
        }

        if (!ctx.channel().isActive()) {
            result.completeExceptionally(new ClosedChannelException());
            return;
        }

        if (pending.size() >= maxInFlight) {
            result.completeExceptionally(
                new RejectedExecutionException(
                    "too many in-flight requests"));
            return;
        }

        // Không reuse ID trong vòng đời Channel.
        if (nextId <= 0) {
            result.completeExceptionally(
                new IllegalStateException(
                    "request ID exhausted; reconnect required"));
            return;
        }
        long id = nextId++;
        String wire = id + "|" + command + "|" + body;

        // Validate bytes (UTF-8), không dùng String.length().
        if (ByteBufUtil.utf8Bytes(wire) > MAX_PAYLOAD_BYTES) {
            result.completeExceptionally(
                new IllegalArgumentException("request frame too large"));
            return;
        }

        Pending entry = new Pending(result);

        // Đăng ký pending TRƯỚC write.
        pending.put(id, entry);

        try {
            entry.timeout = ctx.executor().schedule(
                () -> failPending(
                    id, new TimeoutException("request " + id + " timed out")),
                remaining,
                TimeUnit.NANOSECONDS
            );

            // cancel() có thể được gọi từ bất kỳ caller thread nào.
            // Không chạm HashMap trong callback đó.
            result.whenComplete((ignored, error) -> {
                if (result.isCancelled()) {
                    try {
                        ctx.executor().execute(
                            () -> removeIfSame(id, entry));
                    } catch (RejectedExecutionException shuttingDown) {
                        // Channel đang shutdown; channelInactive/
                        // handlerRemoved dọn pending theo lifecycle.
                    }
                }
            });

            if (result.isCancelled()) {
                removeIfSame(id, entry);
                return;
            }

            ctx.writeAndFlush(wire)
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       Throwable why = future.cause() != null
                           ? future.cause()
                           : new ClosedChannelException();
                       failPending(id, why);
                   }
               });

        } catch (RuntimeException submissionFailure) {
            failPending(id, submissionFailure);
        }
    }

    private void removeIfSame(long id, Pending expected) {
        if (pending.get(id) != expected) {
            return;
        }
        pending.remove(id);
        cancelTimer(expected);
        // Caller đã cancel CompletableFuture, không complete lại.
    }

    private void failPending(long id, Throwable failure) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            // Có thể response đã thắng, hoặc đã timeout/cancel.
            return;
        }
        cancelTimer(entry);
        entry.result.completeExceptionally(failure);
    }

    private static void cancelTimer(Pending entry) {
        if (entry.timeout != null) {
            entry.timeout.cancel(false);
        }
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String wire) {

        final Reply reply;
        try {
            reply = ReplyWire.parse(wire);
        } catch (IllegalArgumentException malformed) {
            // Protocol vi phạm: không đoán ID và không gán
            // một response malformed cho caller bất kỳ.
            ctx.close();
            return;
        }

        Pending entry = pending.remove(reply.id());
        if (entry == null) {
            // Không có người chờ: timeout/cancel/duplicate/unknown ID.
            unmatchedResponses++;
            // Policy demo: drop có metric. Có thể đóng sau ngưỡng
            // lỗi nếu giao thức nghiêm ngặt hoặc nghi bị tấn công.
            return;
        }

        cancelTimer(entry);
        entry.result.complete(reply);
    }

    private void failAll(Throwable reason) {
        if (pending.isEmpty()) {
            return;
        }
        ArrayList<Pending> abandoned =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending entry : abandoned) {
            cancelTimer(entry);
            entry.result.completeExceptionally(reason);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        this.context = null;
        failAll(new IllegalStateException("correlator removed"));
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    /**
     * Chỉ gọi từ owner EventLoop; dành cho diagnostics/unit tests.
     */
    public int pendingCountOnEventLoop() {
        return pending.size();
    }

    public long unmatchedCountOnEventLoop() {
        return unmatchedResponses;
    }
}
~~~

### 7.1. Vì sao pending được thêm trước ctx.writeAndFlush?

Nếu server trả lời rất nhanh, response có thể tới ngay sau khi outbound request được ghi. Map phải chứa ID trước khi `writeAndFlush`; nếu không, response trở thành unmatched dù không có lỗi trên server.

### 7.2. Vì sao deadline tính từ send() chứ không chỉ từ write?

Nếu EventLoop bị bận, task gửi request có thể nằm trong queue một lúc. Nếu timeout chỉ bắt đầu sau khi task được chạy, client có thể vượt thời hạn mà caller dự kiến.

Ví dụ mẫu đo `System.nanoTime()` khi API được gọi, sau đó tính `remaining` trên EventLoop. Nếu deadline đã hết trước khi được admit, Future thất bại **không ghi ra socket**. `System.nanoTime` là clock dùng cho **khoảng thời gian**, không dùng làm request ID.

### 7.3. Vì sao dùng một HashMap trên EventLoop?

Các đường remove:

- Response matching ID;
- Timer timeout;
- Cancellation;
- Write failure;
- Channel inactive;
- Handler removed;

đều được điều phối về EventLoop. Chúng không cần tranh lock của `HashMap`. Vì vậy, nếu timeout chạy trước response, response chỉ thấy missing ID. Nếu response thắng, timer bị cancel và timeout về sau không còn entry để fail.

### 7.4. Cancellation không thu hồi request đã gửi

`CompletableFuture.cancel(...)` chỉ cho caller biết không cần chờ nữa và khiến correlator bỏ entry. Nếu bytes đã lên socket, server **vẫn có thể xử lý và có side effect**. Muốn hủy phía server phải có một bản tin `CANCEL|requestId` và hợp đồng server hỗ trợ; kể cả vậy cancellation là best effort, không bảo đảm rollback một nghiệp vụ đã commit.

### 7.5. Vì sao không dùng ConcurrentHashMap vô điều kiện?

`ConcurrentHashMap` an toàn cho các thao tác map đơn lẻ, nhưng không tự giải quyết tính nhất quán của:

~~~text
Đăng ký pending
  + schedule timer
  + write Future
  + cancel
  + response
  + cleanup
~~~

Cần một **owner** quyết định atomic lifecycle. EventLoop confinement là lựa chọn tự nhiên cho một Channel. Nếu thiết kế dùng concurrent map, vẫn phải định nghĩa chính xác primitive `remove(id,expected)` và ai thắng khi timeout/cancel/response tranh chấp.

### 7.6. Giới hạn của ví dụ

Code minh họa quyền sở hữu và correlation. Một triển khai production còn cần retry policy, metrics không tăng cardinality, điều khiển callback executor, traffic quotas theo bytes, tracing, kiểm thử executor shutdown và chính sách orphan nghiêm ngặt. Mỗi Channel cần **một instance correlator mới**; handler có `pending` không được đánh dấu `@Sharable` hoặc tái sử dụng cho Channel khác.

## 8. Bootstrap TCP client hoàn chỉnh

Client kết nối tới server hỗ trợ cùng wire protocol. Trong Netty, `Bootstrap` dành cho client, `ServerBootstrap` dành cho server.

~~~java
// CorrelatedTcpClientDemo.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class CorrelatedTcpClientDemo {
    private static final int MAX_PAYLOAD = 8192;

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        ResponseCorrelationHandler correlator =
            new ResponseCorrelationHandler(128);

        Channel channel = null;
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("stringIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("correlator", correlator);
                    }
                });

            // Chờ kết nối tại main thread, không phải EventLoop.
            channel = bootstrap.connect("127.0.0.1", 9000)
                .sync().channel();

            CompletableFuture<Reply> first = correlator.send(
                "ECHO", "slow", Duration.ofSeconds(2));
            CompletableFuture<Reply> second = correlator.send(
                "ECHO", "fast", Duration.ofSeconds(2));

            // Đợi trong MAIN, không được gọi join/get ở channelRead0.
            CompletableFuture.allOf(first, second)
                .get(5, TimeUnit.SECONDS);

            System.out.println(first.getNow(null).body());
            System.out.println(second.getNow(null).body());

        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 8.1. Inbound pipeline

~~~text
Socket TCP bytes
  → LengthFieldBasedFrameDecoder:
      đủ frame -> payload ByteBuf, thiếu -> giữ cumulation
  → StringDecoder(UTF-8):
      payload ByteBuf -> String
  → ResponseCorrelationHandler:
      parse id -> pending.get/remove -> Future của caller
~~~

### 8.2. Outbound pipeline

~~~text
Correlator.ctx.writeAndFlush("id|COMMAND|body")
  → StringEncoder(UTF-8): String -> ByteBuf
  → LengthFieldPrepender(4): thêm byte length
  → NioSocketChannel transport
~~~

Trong danh sách `addLast`, `frameOut` đứng **trước** `stringOut` vì outbound đi từ context về phía head; `StringEncoder` phải chạy trước `LengthFieldPrepender`.

### 8.3. Không phụ thuộc số lần TCP read

Server có thể gửi ba response trong một lần write hoặc chia một response qua nhiều lần write. `LengthFieldBasedFrameDecoder` xử lý byte stream và phát từng String hoàn chỉnh. Correlator xử lý **theo ID của mỗi String**, không theo số lần `channelRead`.

### 8.4. Demo cần server hiểu protocol

Mã client trên giả định server tại `127.0.0.1:9000` nhận `id|COMMAND|body` và phản hồi `id|STATUS|body` trong frame length-prefix 4 byte. Không kết nối một server protocol khác rồi kỳ vọng payload được giải mã đúng.

## 9. Một response không còn người chờ là gì?

Một response được coi là **unmatched/orphan** khi nó hợp lệ về mặt framing/wire syntax nhưng không có `pending` entry ứng với ID.

Có nhiều nguyên nhân:

1. Request đã timeout rồi phản hồi mới đến.
2. Caller đã cancel Future.
3. Response đã được nhận một lần, server gửi trùng.
4. Server gửi ID chưa từng có trên kết nối.
5. Client đã cleanup entry vì write failure.
6. Bug ở server khiến response trả nhầm ID.
7. Có một server push nhưng giao thức không phân biệt push và response.
8. Kết nối/proxy/gateway ghép nhầm session hoặc reuse ID.

**Điểm tinh tế:** Chỉ nhìn thấy `pending.get(id)==null` thì **chưa đủ bằng chứng** để kết luận đó chắc chắn là “late response”. Đó cũng có thể là ID không hợp lệ hoặc duplicate. Muốn phân loại sâu cần thêm metadata về các ID vừa kết thúc.

### 9.1. Policy khi nhận unmatched response

| Chính sách | Khi phù hợp | Trade-off |
|---|---|---|
| Drop + metric | Late response được chấp nhận theo contract | Không phát hiện ngay một số protocol bugs |
| Bounded tombstones + metric | Cần phân biệt timeout/cancel/duplicate trong thời gian ngắn | Thêm memory/TTL management |
| Đóng Channel nếu ID chưa từng phát sinh | Protocol yêu cầu nghiêm ngặt, nguy cơ injection/misalignment | Có thể đóng kết nối vì response muộn nếu phân loại sai |
| Đóng sau ngưỡng unmatched trong khoảng thời gian | Muốn giới hạn peer có hành vi bất thường | Cần rate/window policy và false-positive control |
| Server push dispatch riêng | Protocol hỗ trợ unsolicited events | Phải có message type/namespace độc lập |

Ví dụ dùng **drop + unmatched counter**. Trong môi trường bảo mật cao, cần quyết định rõ liệu unmatched response có được phép hay phải xem là protocol violation.

### 9.2. Bounded tombstones để phân loại late/duplicate

Một hệ thống có thể giữ:

~~~text
recentTerminalIds:
    ID 101 -> TIMED_OUT, expiresAt=t+30s
    ID 102 -> COMPLETED, expiresAt=t+30s
    ID 103 -> CANCELLED, expiresAt=t+30s
~~~

Nếu response 101 đến: biết nó muộn. Nếu response 102 đến lần nữa: biết trùng. Nếu response 999 không hề được phát hành: nghi protocol violation.

Nhưng cache này cần **max entries, TTL và eviction**; không giữ tất cả ID lịch sử vô hạn, không để thuật toán diagnostic trở thành memory leak.

### 9.3. Không trả orphan vào queue “response tiếp theo”

Một cách sai:

~~~java
// SAI cho protocol cho phép out-of-order.
CompletableFuture<Reply> first = waitingQueue.poll();
first.complete(incomingReply);
~~~

Nếu request đầu đã timeout mà entry chưa loại bỏ, hoặc server xử lý out-of-order, ghép FIFO sẽ sai. Dù reply có ID hợp lệ, nó chỉ có thể hoàn tất Future **cùng ID**.

## 10. Race condition: response, timeout và cancel cùng lúc

Ba sự kiện có thể cạnh tranh:

~~~text
              ┌─ Response arrive: 101|OK|done
pending[101] ─┼─ Timeout at deadline
              └─ Caller.cancel()
~~~

### 10.1. Một EventLoop làm nơi phân xử

Mỗi sự kiện được đưa về EventLoop. EventLoop xử lý tuần tự các thao tác remove:

~~~java
Pending p = pending.remove(id);
if (p == null) {
    // Sự kiện khác đã thắng; không complete lần hai.
    return;
}
~~~

Nếu response thắng: Future success, timer cancel. Nếu timeout thắng: Future exception, response sau được đếm orphan. Nếu cancel thắng: Future đã cancelled, entry và timer bị dọn. Khi write failure đến muộn, handler thấy ID không còn trong map và không ghi đè kết quả.

### 10.2. Hủy không bảo đảm ngăn write đã bắt đầu

Caller có thể cancel ngay khi `sendOnEventLoop` đang chuẩn bị `writeAndFlush`. Việc check `result.isCancelled()` giảm khả năng gửi request không còn cần thiết, nhưng vẫn có một khoảng rất ngắn giữa kiểm tra và bàn giao cho Netty. Sau khi bytes đã gửi, cancel phía caller không thể thu hồi tác vụ ở server.

Cách đúng là coi cancellation như **điều kiện kết thúc chờ**, còn remote cancellation cần một protocol riêng và chỉ best effort.

### 10.3. Timeout không chứng minh server thất bại

Một timeout có thể xảy ra vì:

- Server chưa xử lý;
- Server xử lý lâu;
- Server đã commit nhưng chưa ghi response;
- Response bị chậm trên mạng;
- EventLoop client quá tải;
- Client đã nhận được bytes nhưng chưa decode xong;
- Deadline local quá chặt.

Vì thế, **không retry vô điều kiện các thao tác có side effect**. Client cần idempotency key và retry policy ở tầng ứng dụng.

### 10.4. Đếm response lỗi theo nguyên nhân

Các metric nên tách:

- `request_timeout_total`;
- `request_cancel_total`;
- `request_write_failed_total`;
- `pending_on_disconnect_total`;
- `response_unmatched_total`;
- `response_malformed_total`;
- `pending_requests_current`.

Không tạo label `requestId` cho mỗi metric, vì cardinality sẽ tăng không giới hạn.

## 11. Write Future khác response Future

Khi gửi yêu cầu, có hai Future với ý nghĩa khác nhau:

| Future | Nguồn | Thành công có nghĩa |
|---|---|---|
| `ChannelFuture` từ `writeAndFlush` | Netty outbound | Write hoàn tất theo contract I/O của Netty |
| `CompletableFuture<Reply>` của request | Client correlator | Nhận được response ứng với request ID trước hạn |

`writeAndFlush` thành công **không chứng minh** server đã xử lý, chưa nói đến business transaction đã commit. Ngược lại, một write Future báo lỗi có thể vẫn không cho biết chính xác peer đã nhận bao nhiêu bytes trước khi kết nối hỏng.

### 11.1. Xử lý write failure

Nếu Future write fail:

1. Tìm pending entry bằng ID;
2. Remove entry nếu vẫn còn;
3. Cancel timeout;
4. CompleteExceptionally đúng request Future;
5. Không complete các request khác nếu chúng vẫn hợp lệ — trừ khi Channel cũng đóng.

Nếu Channel inactive, cleanup **tất cả** pending vì không thể đợi response hợp lệ trên kết nối đó nữa.

### 11.2. Response có thể đến trước callback write completion

Trong một số đường xử lý rất nhanh, response callback có thể được xử lý sát thời điểm write completion. Vì pending đã được đăng ký từ trước, response vẫn tìm được đúng Future. Write failure listener về sau thấy entry không còn thì không ghi đè kết quả đã kết thúc.

Nguyên tắc là **first terminal event wins** theo chính sách của correlator, không phải mọi callback đều cố `complete(...)`.

## 12. Disconnect, reconnect và thế hệ kết nối

Khi một Channel chuyển sang inactive:

~~~text
ChannelInactive
  → failAll(new ClosedChannelException())
  → cancel tất cả scheduled timers
  → clear pending map
  → release app-owned resources nếu có
  → close/reconnect theo policy bên ngoài
~~~

### 12.1. Không chuyển pending sang kết nối mới một cách mù quáng

Một request đã ghi một phần hoặc toàn bộ bytes lên kết nối cũ có trạng thái **không xác định** từ góc nhìn client. Nếu tự chuyển cùng Future sang Channel mới và gửi lại, server có thể thực thi side effect hai lần.

Policy đúng phụ thuộc loại lệnh:

- **Read-only/idempotent:** có thể retry theo deadline chung và retry budget.
- **Có side effect:** chỉ retry an toàn khi server hỗ trợ idempotency key/deduplication theo contract.
- **Không thể xác định trạng thái:** trả lỗi ambiguous outcome cho caller hoặc cho phép caller điều tra trạng thái qua API khác.

### 12.2. Epoch/session token

Trên mỗi kết nối, có thể đặt:

~~~text
connectionEpoch = random/session-unique identifier
requestId = monotonically increasing within epoch
correlation key = (connectionEpoch, requestId)
~~~

Trong server/client point-to-point TCP thông thường, response cũ trên Channel đã đóng không tự chui vào Channel mới. Nhưng khi có proxy, multiplexing, retry gateway, rebind hoặc protocol routing qua session, epoch giúp chống gán nhầm kết quả từ phiên cũ.

Nếu wire contract hỗ trợ epoch, server phải echo cả epoch và ID. Không chỉ gắn epoch vào object client nhưng bỏ qua trên wire rồi cho rằng đã ngăn được mọi misrouting.

### 12.3. Đừng tạo mới ID trên mỗi send bằng timestamp ngắn

ID kiểu `System.currentTimeMillis() % 10000` sẽ lặp thường xuyên. Dưới tải cao, hai request có thể cùng timestamp; sau timeout, response muộn dễ trùng ID mới. Giữ counter per-session và dừng trước overflow đơn giản hơn.

## 13. Server push, streaming và nhiều response cho một request

Thiết kế `one request → one terminal response` là lựa chọn của **giao thức bài học**. Nếu server push hoặc streaming:

- Cần thêm message type: `RESPONSE`, `EVENT`, `CHUNK`, `END`;
- Correlator cần biết response nào là terminal;
- Một request có thể có nhiều chunk trước khi hoàn tất;
- Flow control, cancellation và quota phức tạp hơn;
- Không complete Future ngay khi nhận chunk đầu nếu contract yêu cầu toàn bộ stream.

Ví dụ:

~~~text
101|CHUNK|part-1
101|CHUNK|part-2
101|END|
~~~

Một `CompletableFuture<Reply>` không thể mô tả đúng streaming kết quả vô hạn. Khi đó cần `Publisher/Subscriber` hoặc API stream có backpressure và state machine riêng.

**Không** coi mọi message không có pending ID là response “rác” nếu protocol thực sự định nghĩa server push; phải phân loại loại message **trước** khi tra map.

## 14. Bounded in-flight, timeout và backpressure

Correlation map là một hàng đợi logic của các request đang chờ. Không đặt max sẽ tạo áp lực heap, timeout tasks và buffer khi server chậm.

### 14.1. Những giới hạn nên có

| Giới hạn | Nguy cơ nếu thiếu | Owner |
|---|---|---|
| Maximum frame payload | Dữ liệu đầu vào khổng lồ | Frame decoder |
| Maximum in-flight per Channel | `pending` tăng vô hạn | Correlator |
| Total requests across client pool | N Channel cộng dồn quá nhiều | Client pool/admission controller |
| Request timeout/deadline | Future chờ mãi | Correlator/application |
| Outbound write buffer watermarks | Remote peer đọc chậm | Netty Channel |
| Callback executor queue | User callbacks làm nghẽn EventLoop | Client API/application |
| Retry budget | Retry storm khi mạng lỗi | Application retry layer |
| Tombstone cache limit | Diagnostic history thành memory leak | Metrics/correlator |

### 14.2. In-flight quota không thay outbound quota

Một request có payload 8 KiB và limit 128 in-flight vẫn có thể tạo >1 MiB queued data trên một kết nối nếu gửi liên tục. `Channel.isWritable()` phản ánh outbound pending bytes theo watermarks, nhưng application queues còn phải được giới hạn riêng.

Ví dụ:

~~~java
if (!channel.isWritable()) {
    // Reject hoặc hoãn gửi theo bounded queue/admission policy.
}
~~~

Không dùng `Thread.sleep` hoặc chờ synchronous Future để đợi Channel writable; đó là cách chặn EventLoop.

### 14.3. Không dồn retry vào một EventLoop đang quá tải

Nếu client có nhiều pending timeouts cùng lúc, retry tự động có thể tạo một đợt gửi mới còn lớn hơn. Nên có jitter, exponential backoff, retry cap, global rate limit và circuit-breaker khi phù hợp. Retry policy thuộc application/client orchestration, không phải logic ghép ID thuần túy.

## 15. ByteBuf ownership: correlator nên nhận DTO/String

Pipeline khuyến nghị:

~~~text
TCP ByteBuf
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → ResponseCorrelationHandler (Reply parser)
  → CompletableFuture<Reply>
~~~

`StringDecoder` giải mã ByteBuf và xử lý input theo contract codec. Correlator nhận `String`, parse thành immutable `Reply` nên không giữ `ByteBuf` qua timeout/retry. Đường outbound đi từ String qua `StringEncoder` và `LengthFieldPrepender`; sau `ctx.writeAndFlush`, Netty quản lý buffer thuộc outbound pipeline.

### 15.1. Nếu protocol binary cần giữ ByteBuf

Nếu response phải được xử lý async nhưng decoder trả `ByteBuf`:

- `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau callback;
- Không giữ `msg` trong Future nếu không retain/copy;
- Tốt nhất parse metadata/body thành object bất biến khi payload đủ nhỏ;
- Nếu phải giữ retained buffer, gắn nó với Pending lease và release cả khi success, timeout, cancel, write failure và Channel close;
- `retainedSlice/retainedDuplicate` giữ lifetime nhưng không tạo bản sao bytes, không tự thread-safe;
- Không release lại message đã bàn giao qua `writeAndFlush`.

Mỗi lifecycle có hai tài nguyên cần theo dõi: **request Future** và **buffer/queue lease**. Xóa Future khỏi map không đồng nghĩa mọi pooled memory đã được giải phóng nếu application còn giữ buffer khác.

## 16. Mô phỏng server phản hồi khác thứ tự

Để quan sát out-of-order bằng một server Netty thử nghiệm, business handler có thể trì hoãn từng request khác nhau:

~~~java
// Minh họa một handler cho mock server dùng cùng frame/text codecs.
public final class ReorderingEchoHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {

        int first = request.indexOf('|');
        int second = first < 0 ? -1
            : request.indexOf('|', first + 1);

        if (first < 1 || second < 0) {
            ctx.close();
            return;
        }

        String id = request.substring(0, first);
        String body = request.substring(second + 1);
        long delayMs = "slow".equals(body) ? 150 : 10;

        ctx.executor().schedule(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(id + "|OK|" + body);
            }
        }, delayMs, TimeUnit.MILLISECONDS);
    }
}
~~~

Đây là mock handler học tập: import `SimpleChannelInboundHandler`, `ChannelHandlerContext` và `TimeUnit` từ Netty/Java tương ứng, đặt sau frame decoder và StringDecoder; đặt LengthFieldPrepender/StringEncoder trước nó trong outbound path.

Nếu nhận `1|ECHO|slow` trước `2|ECHO|fast`, server có thể trả `2|OK|fast` trước. Client vẫn hoàn tất đúng Future nhờ response ID.

### 16.1. Scheduler không phải nơi chạy blocking work

Ví dụ dùng `EventLoop.schedule` chỉ để trì hoãn một callback nhẹ. Không đặt database query blocking trong callback đã schedule. Dùng async service hoặc worker executor có giới hạn nếu nghiệp vụ thực sự tốn thời gian.

## 17. Unit test ReplyWire trước khi mở Channel

Tách parser giúp kiểm tra những lỗi nội dung không cần Netty:

~~~java
// ReplyWireTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class ReplyWireTest {
    @Test
    void preservesBodyContainingPipe() {
        Reply r = ReplyWire.parse("42|OK|hello|netty");
        assertEquals(42, r.id());
        assertEquals("OK", r.status());
        assertEquals("hello|netty", r.body());
    }

    @Test
    void rejectsInvalidAndOverflowingIds() {
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("abc|OK|x"));
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("0|OK|x"));
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse(
                "9999999999999999999|OK|x"));
    }

    @Test
    void rejectsMissingStatusSeparator() {
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("42|OK"));
    }

    @Test
    void allowsEmptyResponseBody() {
        Reply r = ReplyWire.parse("7|OK|");
        assertEquals("", r.body());
    }
}
~~~

**Lưu ý:** Tests này chỉ kiểm tra String wire format, không kiểm tra framing TCP. Phân mảnh/gộp bytes được kiểm thử ở `EmbeddedChannel` với decoder.

## 18. EmbeddedChannel kiểm thử correlation và orphan

`EmbeddedChannel` chạy pipeline không cần socket thật. Chúng ta cần kiểm tra **response out-of-order**, timeout, cancel, disconnect, malformed response, duplicate và multi-frame read.

### 18.1. Helper dựng pipeline giống client thật

~~~java
// CorrelatorEmbeddedTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

final class CorrelatorEmbeddedTest {
    private static final int MAX = 8192;

    private static EmbeddedChannel channel(
            ResponseCorrelationHandler handler) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX + 4, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            handler
        );
    }

    private static ByteBuf wire(String response) {
        byte[] b = response.getBytes(StandardCharsets.UTF_8);
        ByteBuf out = Unpooled.buffer(4 + b.length);
        out.writeInt(b.length);
        out.writeBytes(b);
        return out;
    }

    private static List<Long> takeWrittenIds(EmbeddedChannel channel) {
        // LengthFieldPrepender có thể sinh hai ByteBuf
        // (header và payload) cho mỗi request.
        ByteBuf joined = Unpooled.buffer();
        try {
            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    joined.writeBytes(
                        part, part.readerIndex(), part.readableBytes());
                } finally {
                    part.release();
                }
            }

            List<Long> ids = new ArrayList<>();
            while (joined.isReadable()) {
                assertTrue(joined.readableBytes() >= 4);
                int length = joined.readInt();
                assertTrue(length > 0 && length <= MAX);
                assertTrue(joined.readableBytes() >= length);

                String request = joined.readCharSequence(
                    length, StandardCharsets.UTF_8).toString();

                int sep = request.indexOf('|');
                assertTrue(sep > 0);
                ids.add(Long.parseLong(request.substring(0, sep)));
            }
            return ids;
        } finally {
            joined.release();
        }
    }

    @Test
    void outOfOrderRepliesCompleteTheirOwnFutures() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> slow = handler.send(
                "ECHO", "slow", Duration.ofSeconds(5));
            CompletableFuture<Reply> fast = handler.send(
                "ECHO", "fast", Duration.ofSeconds(5));
            ch.runPendingTasks();

            List<Long> ids = takeWrittenIds(ch);
            assertEquals(2, ids.size());
            assertNotEquals(ids.get(0), ids.get(1));

            // Response thứ hai đến trước.
            ch.writeInbound(wire(ids.get(1) + "|OK|fast"));
            ch.writeInbound(wire(ids.get(0) + "|OK|slow"));

            assertEquals("fast", fast.join().body());
            assertEquals("slow", slow.join().body());
            assertEquals(0, handler.pendingCountOnEventLoop());
            assertEquals(0, handler.unmatchedCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void lateReplyAfterTimeoutIsUnmatched() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "slow", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);

            // EmbeddedChannel hỗ trợ clock test cho scheduled tasks.
            ch.advanceTimeBy(6, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            ch.runPendingTasks();

            assertTrue(waiting.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());

            // Đây là orphan, không được phục hồi Future cũ.
            ch.writeInbound(wire(id + "|OK|late"));
            assertEquals(1, handler.unmatchedCountOnEventLoop());
            assertTrue(waiting.isCompletedExceptionally());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void callerCancellationReleasesPendingEntry() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "cancel-me", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);
            assertEquals(1, handler.pendingCountOnEventLoop());

            assertTrue(waiting.cancel(false));
            ch.runPendingTasks();

            assertEquals(0, handler.pendingCountOnEventLoop());
            ch.writeInbound(wire(id + "|OK|too-late"));
            assertEquals(1, handler.unmatchedCountOnEventLoop());
            assertTrue(waiting.isCancelled());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void disconnectFailsEveryOutstandingRequest() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> a = handler.send(
                "ECHO", "a", Duration.ofSeconds(5));
            CompletableFuture<Reply> b = handler.send(
                "ECHO", "b", Duration.ofSeconds(5));
            ch.runPendingTasks();

            takeWrittenIds(ch); // Giải phóng outbound test buffers.
            assertEquals(2, handler.pendingCountOnEventLoop());

            ch.close();
            ch.runPendingTasks();

            assertTrue(a.isCompletedExceptionally());
            assertTrue(b.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownIdNeverCompletesAnotherFuture() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "wanted", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);
            ch.writeInbound(wire((id + 1000) + "|OK|intruder"));

            assertFalse(waiting.isDone());
            assertEquals(1, handler.unmatchedCountOnEventLoop());

            ch.writeInbound(wire(id + "|OK|wanted"));
            assertEquals("wanted", waiting.join().body());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void malformedReplyClosesChannelAndFailsPending() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "x", Duration.ofSeconds(5));
            ch.runPendingTasks();
            takeWrittenIds(ch);

            ch.writeInbound(wire("not-a-valid-reply"));
            ch.runPendingTasks();

            assertFalse(ch.isActive());
            assertTrue(waiting.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 18.2. Vì sao drain outbound bytes trong test?

`LengthFieldPrepender` có thể phát header và payload thành **nhiều ByteBuf**. TCP cũng không bảo đảm một frame bằng một packet. Helper `takeWrittenIds` ghép bytes theo thứ tự, đọc length-prefix rồi parse ID. Mỗi `readOutbound()` bàn giao quyền sở hữu buffer cho test; helper release từng part và buffer `joined`.

### 18.3. Test virtual time thay vì sleep

`EmbeddedChannel.advanceTimeBy(...)` (trên các phiên bản 4.1.x hỗ trợ API này) cho phép thúc clock của scheduled tasks để test timeout, không cần `Thread.sleep`. Với môi trường dùng phiên bản khác, phải dùng cơ chế điều khiển scheduler phù hợp với chính phiên bản đó; không biến unit test thành bài test dựa trên timing thực thiếu ổn định.

### 18.4. Test một chunk chứa nhiều response

Để kiểm tra TCP coalescing, tạo hai frame response và nối bytes vào cùng một `ByteBuf`:

~~~java
ByteBuf combined = Unpooled.buffer();
ByteBuf first = wire(id1 + "|OK|first");
ByteBuf second = wire(id2 + "|OK|second");

try {
    combined.writeBytes(first);
    combined.writeBytes(second);
} finally {
    first.release();
    second.release();
}

// Bàn giao combined cho pipeline, không release lại.
ch.writeInbound(combined);
~~~

Framing decoder phát hai String; correlator hoàn tất đúng hai Future. Đừng chỉ test từng response một `writeInbound`, vì thực tế TCP có thể gộp hoặc phân mảnh tùy ý.

### 18.5. Những test cần thêm ở production

- Timeout gần sát response: bảo đảm chỉ một terminal outcome;
- Cancel giữa bước đăng ký pending và write;
- Write Future thất bại trong lúc timeout đồng thời;
- `handlerRemoved` khi Channel chưa inactive;
- Reconnect: correlator cũ không complete Future ở Channel mới;
- Request ID gần `Long.MAX_VALUE`: không wrap/reuse;
- Quá `maxInFlight`: request mới fail nhanh, không giữ pending;
- Payload outbound > 8192 UTF-8 bytes: fail trước write;
- Duplicated response: orphan counter, không complete lần hai;
- EmbeddedChannel inbound fragmented header/payload;
- Callback user chạy trên executor riêng và không block EventLoop;
- Socket/TLS integration, slow reader, drop connection và circuit breaker.

## 19. Quan sát, troubleshooting và postmortem

| Triệu chứng | Gợi ý nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Future A nhận body của request B | Ghép FIFO, không dùng request ID | Correlation ID echo và pending map |
| Pending map tăng dần | Quên remove trên timeout/cancel/disconnect | Terminal cleanup cho mọi nhánh |
| Response tới sau timeout bị coi là reply request mới | Reuse ID quá sớm | Không tái sử dụng ID trong session |
| Future mãi không hoàn thành dù write success | Nhầm write success với business response | Timeout + response parsing + ID |
| Client mất response khi server trả khác thứ tự | Giả định FIFO | Test out-of-order |
| Số orphan tăng đột biến | Server chậm, timeout ngắn, duplicate hoặc protocol bug | Phân loại tombstones/rate, latency |
| EventLoop lag khi nhận response | Callback `thenApply` làm nặng ngay trên thread complete | `thenApplyAsync` với bounded executor |
| Reconnect làm request bị xử lý hai lần | Retry sau lỗi trạng thái không chắc chắn | Idempotency keys, dedupe, retry budget |
| Unknown ID dẫn đến đóng socket liên tục | Policy quá nghiêm với late response | Tách late/unknown, bounded history |
| Request timeout quá sớm | Deadline không tính queueing hoặc quá ngắn | Monotonic deadline, metrics queue lag |
| `IllegalReferenceCountException` | Retained ByteBuf sử dụng sai lifetime | Parse DTO/copy, audit auto-release |
| `TooLongFrameException` | Length vượt cấu hình hoặc parser sai layout | MaxFrameLength, byte order và header |
| In-flight quota đầy liên tục | Downstream chậm hoặc leak pending | p95 latency, cleanup, backpressure |
| Client chậm đọc reply stream | Pending response queue tăng | Channel writeability, watermarks |

### 19.1. Metrics có giá trị

Nên quan sát số request đang chờ, timeout rate, thời gian từ send đến response, số response unmatched, write errors, disconnect count và độ trễ của EventLoop. Cần phân biệt `matchedResponseLatency` với `writeCompletionLatency`.

Không dùng request ID, toàn bộ payload hoặc remote address với cardinality cao làm label metrics. Log chi tiết chỉ khi cần, có sampling/rate limit và không ghi credential/PII thô.

### 19.2. Dùng tracing mà không làm sai correlation

Trace/span ID có thể được chuyển theo application context, nhưng không tự thay request ID của wire protocol. Correlation ID phục vụ ghép Future; trace ID phục vụ observability, và idempotency key phục vụ an toàn nghiệp vụ khi retry. Ba loại ID có mục đích riêng và có thể cùng tồn tại.

## 20. Bài tập thực hành

### Bài tập 1 — Trace hai request đảo thứ tự

Client gửi ID 21 rồi ID 22. Server trả 22 trước 21. Vẽ map pending trước/sau từng response và xác định Future nào được complete.

### Bài tập 2 — Timeout rồi phản hồi muộn

ID 42 hết hạn ở T=100 ms, server trả response ở T=150 ms. Hãy mô tả remove entry, timer, Future, metric và lý do không được cấp lại ID 42 cho một request mới.

### Bài tập 3 — Cancellation race

Caller cancel ngay khi Netty chuẩn bị write. Vẽ ba khả năng: chưa gửi, đã bàn giao cho outbound, server đã xử lý. Giải thích vì sao `cancel()` không hoàn tác side effect.

### Bài tập 4 — Viết ResponseWire parser

Thử `0|OK|x`, `abc|OK|x`, số vượt `Long.MAX_VALUE`, `99|bad-status|x`, `88|OK|body|with|pipes`. Xác định input hợp lệ và lý do reject.

### Bài tập 5 — Thiết kế terminal state

Liệt kê mọi nhánh phải remove pending entry: success, timeout, cancel, write failure, disconnect và handler removal. Giải thích vì sao mỗi nhánh cần cancel timer hoặc dọn quota.

### Bài tập 6 — Thêm tombstones có giới hạn

Thiết kế cache 10.000 ID vừa kết thúc và TTL 30 giây để phân loại late vs duplicate vs truly unknown. Trình bày chính sách eviction, memory cap và metric; không làm chậm EventLoop.

### Bài tập 7 — Request ID gần overflow

Giả sử `nextId=Long.MAX_VALUE-1`. Hãy tính hai ID được cấp tiếp theo và thời điểm client phải từ chối request/reconnect. Giải thích vì sao dùng lại 1 là không an toàn trên kết nối cũ.

### Bài tập 8 — Reconnect và side effect

Một request `TRANSFER` đã gửi nhưng Channel mất trước response. Client không biết server đã commit hay chưa. Đề xuất idempotency key, retry budget và API tra cứu trạng thái để tránh thực thi hai lần.

### Bài tập 9 — CompletionStage và EventLoop

Một caller gắn `future.thenApply(reply -> blockingJdbc(reply))`. Giải thích thread có thể chạy callback đó và sửa bằng `thenApplyAsync(..., boundedExecutor)`. Nếu callback executor đầy, cần làm gì để không chặn EventLoop?

### Bài tập 10 — Bounded client pool

Mỗi Channel cho phép 128 in-flight, pool có 50 Channels. Tính giới hạn lý thuyết tổng pending; vì sao vẫn phải có global quota, timeout và control pending outbound bytes?

### Bài tập 11 — EmbeddedChannel tests

Viết unit tests cho: response đảo thứ tự, response trùng, ID không tồn tại, timeout, cancellation, disconnect, malformed reply, hai response gộp trong một TCP chunk và header chia qua nhiều chunks.

### Bài tập 12 — Streaming protocol

Mở rộng frame có `TYPE` là `CHUNK` hoặc `END`. Xác định vì sao `CompletableFuture<Reply>` chỉ đủ cho một terminal response và cần Publisher/stream API khi một request có nhiều response.

## 21. Checklist và kết luận

- [ ] Protocol có request/response ID rõ ràng, server echo đúng ID.
- [ ] Phân biệt framing TCP với correlation của message.
- [ ] Không ghép response theo FIFO nếu server có thể trả out-of-order.
- [ ] `pending` được đăng ký **trước** outbound write.
- [ ] ID duy nhất và không tái sử dụng trong vòng đời kết nối.
- [ ] Không wrap ID khi overflow; reconnect/đổi epoch theo protocol.
- [ ] Map, timer và state per-Channel được quản lý trên EventLoop.
- [ ] Mọi request có deadline/timeout và quota in-flight.
- [ ] Response matching remove entry, cancel timer rồi complete Future.
- [ ] Timeout/cancel/write failure/disconnect đều dọn pending entry.
- [ ] Orphan/late/duplicate/unknown response được xử lý theo policy đã định.
- [ ] Không complete request mới bằng response của ID đã kết thúc.
- [ ] Caller cancellation không được coi là remote transaction rollback.
- [ ] Write Future success khác business response success.
- [ ] Không retry side effect khi outcome không chắc chắn nếu thiếu idempotency.
- [ ] Callback Future nặng không chạy trực tiếp trên EventLoop.
- [ ] `LengthFieldBasedFrameDecoder`, charset và max payload được cấu hình đúng.
- [ ] Không giữ `ByteBuf` trong pending nếu không có retain/copy/cleanup rõ.
- [ ] Có giới hạn callback queue, pending map, retries và outbound bytes.
- [ ] Unit test parser và `EmbeddedChannel` cho out-of-order, timeout, cancel, disconnect.
- [ ] Integration test TCP/TLS thật cho reconnect và phản hồi trễ.

**Kết luận:** Một TCP client bất đồng bộ cần quản lý **hai vòng đời riêng**: lifecycle của Channel/socket và lifecycle của từng request đang đợi response. Correlation ID cùng bảng pending giúp ghép đúng response, kể cả khi server trả kết quả khác thứ tự. Khi request timeout, bị cancel hoặc Channel đóng, client phải xóa entry và giải phóng tài nguyên; response đến muộn trở thành **unmatched** và không được tái sử dụng để complete một Future mới. EventLoop confinement, timeout deadline, ID không tái sử dụng, bounded in-flight, callback executor phù hợp và kiểm thử `EmbeddedChannel` là nền tảng để xử lý chính xác phản hồi không còn người chờ.
