# Timeout từng request trên kết nối dùng chung

## 1. Tình huống: một TCP Channel xử lý nhiều yêu cầu

Một TCP client Netty gửi ba yêu cầu đồng thời trên một kết nối:

```text
t=0 ms     → REQUEST id=101, GET_STATUS, timeout=100 ms
t=5 ms     → REQUEST id=102, GET_REPORT, timeout=2000 ms
t=10 ms    → REQUEST id=103, PING, timeout=500 ms

t=30 ms    ← RESPONSE id=103, PONG
t=100 ms   → REQUEST id=101 hết hạn
t=600 ms   ← RESPONSE id=101, STATUS (đến muộn)
t=850 ms   ← RESPONSE id=102, REPORT
```

Kết quả đúng: request 103 và 102 thành công; request 101 timeout, response đến muộn bị bỏ qua; **không được đóng toàn bộ Channel chỉ vì một request chậm** nếu kết nối vẫn khỏe.

TCP là byte stream full-duplex. Một kết nối có thể phục vụ nhiều request và response xen kẽ, nhưng bản thân TCP không biết ranh giới message, request ID hay deadline. Ứng dụng phải tự định nghĩa giao thức và trạng thái.

Bài **“Timeout từng request trên kết nối dùng chung”** nằm trong chương **TCP client** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**. Nội dung gắn với mục tiêu xây dựng client/server bất đồng bộ bằng Netty, hiểu EventLoop, Channel, handler/pipeline, codec, transport TCP/UDP, quản lý ByteBuf, reference counting, backpressure, TLS, dùng EmbeddedChannel để kiểm thử và tránh chặn EventLoop.

**Mục tiêu:** quản lý timeout độc lập theo request ID; giải quyết race response–timeout–cancellation–write failure; cleanup khi đóng Channel; đặt quota/backpressure và retry an toàn.

## 2. Phân biệt các loại timeout

| Loại | Theo dõi | Phạm vi | Có gắn request ID? |
| --- | --- | --- | --- |
| CONNECT_TIMEOUT_MILLIS | Thiết lập kết nối TCP | Một connect attempt | Không |
| TLS handshake timeout | Bắt tay TLS | Một phiên | Không |
| ReadTimeoutHandler | Thời gian Channel không nhận inbound read | Một Channel | Không |
| IdleStateHandler | Thời gian idle read/write/all | Một Channel | Không |
| Per-request timeout | Deadline response của một request | Một request | **Có** |
| Operation deadline | Tổng thời gian nghiệp vụ qua nhiều attempt | Một operation | Theo operation |
| Write timeout | Write không hoàn tất trong hạn quy định | Một write | Không tự động |

Ví dụ server gửi heartbeat mỗi giây. ReadTimeoutHandler không báo lỗi vì Channel vẫn có inbound data; tuy nhiên request GET_REPORT có thể đã chờ 30 giây và cần timeout riêng.

TCP connect thành công không đồng nghĩa TLS handshake, authentication hay request–response sẽ thành công. Write future success cũng không xác nhận server đã xử lý request về mặt nghiệp vụ.

## 3. Vì sao multiplex cần request ID?

Server có thể xử lý yêu cầu bất đồng bộ và trả kết quả khác thứ tự đã nhận:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request id=11 (chậm)
    C->>S: Request id=12 (nhanh)
    C->>S: Request id=13 (trung bình)
    S-->>C: Response id=12
    S-->>C: Response id=13
    S-->>C: Response id=11
```

TCP giữ thứ tự byte trên connection, nhưng không bảo đảm thời gian hoàn tất các tác vụ nghiệp vụ. Nếu client chỉ dùng FIFO để ghép response, kết quả có thể bị gán nhầm.

Cần map pending:

```text
requestId → {
    Promise<Response>,
    ScheduledFuture<?> timeoutTask,
    deadline,
    metadata phục vụ metrics/tracing
}
```

Response chứa request ID để lookup chính xác. Một message server push phải có type/field riêng; không coi mọi inbound message là response của request đầu tiên.

### 3.1. Phạm vi duy nhất của ID

Giải pháp đơn giản: mỗi Channel có bộ cấp request ID tăng dần, không tái sử dụng ID trong vòng đời connection. Nếu cần correlation qua reconnect hoặc nhiều Channel, dùng key gồm connection/session epoch và request ID hoặc global ID được protocol quy định.

Không tái sử dụng ID ngay sau timeout. Response cũ có thể đến sau đó và hoàn tất nhầm promise của request mới.

### 3.2. Request ID không phải idempotency key

Request ID dùng để ghép response; idempotency key giúp server loại bỏ hiệu ứng nghiệp vụ trùng khi retry. Trace ID dùng cho observability. Ba mục đích khác nhau, dù một hệ thống có thể thiết kế ID kết hợp nếu contract rõ ràng.

## 4. Vòng đời một request

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Pending: Đăng ký ID và deadline
    Created --> Failed: Không hợp lệ/overload
    Pending --> Succeeded: Response đúng ID
    Pending --> TimedOut: Deadline hết
    Pending --> Failed: Write/Channel failure
    Pending --> Cancelled: Caller cancel
    Succeeded --> [*]
    TimedOut --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Một request chỉ được kết thúc **một lần**. Quy tắc thực hiện:

1. Tìm và **xóa pending entry** trước.
2. Hủy timeout task khi response/failure/cancel thắng.
3. Hoàn tất promise bằng trySuccess/tryFailure để chịu được race hợp lệ.
4. Timeout callback đến muộn thấy entry không tồn tại thì kết thúc không tác động.
5. Response đến sau timeout bị ghi nhận là late/unexpected, không hồi sinh promise.
6. ChannelInactive/handlerRemoved phải kết thúc toàn bộ pending.

Không nên setSuccess/setFailure mù tại hai callback cạnh tranh: có thể ném IllegalStateException khi promise đã được hoàn tất.

## 5. Request timeout được tính từ khi nào?

Một giá trị 500 ms chưa đủ; cần quy định mốc bắt đầu.

- **Từ lúc caller gọi API:** bao gồm thời gian chờ EventLoop, queueing, encode/write và đợi response. Thường hợp với SLA caller.
- **Từ lúc handler nhận yêu cầu:** loại trừ độ trễ schedule trước handler, cần metric queue riêng.
- **Từ lúc write thành công:** bỏ qua thời gian gửi/queueing, có thể che backlog.

Bài này chọn **từ lúc caller gọi API**, để quá tải queue không tự kéo dài deadline.

```java
long startedNanos = System.nanoTime();
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(500L);

long remainingNanos =
    budgetNanos - (System.nanoTime() - startedNanos);

if (remainingNanos <= 0) {
    // Không gửi request đã quá hạn.
}
```

Dùng System.nanoTime để đo duration. Wall clock có thể bị chỉnh qua NTP hoặc thay đổi cấu hình, không phù hợp để đo timeout bằng hiệu số đồng hồ tường.

Timer có thể chạy trễ nếu EventLoop bận; deadline là chính sách thời gian chứ không phải cam kết callback đúng từng nanosecond.

## 6. Lên lịch timer trên EventLoop

Netty hỗ trợ schedule một tác vụ cho mỗi request bằng EventExecutor/EventLoop:

```java
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> onRequestTimeout(requestId),
    remainingNanos,
    TimeUnit.NANOSECONDS
);
```

Không tạo một Thread riêng cho mỗi request rồi sleep. EventLoop dùng chung khả năng schedule nhiều task và xử lý inbound callbacks.

Nếu toàn bộ pending map chỉ được truy cập từ EventLoop **của đúng Channel**, có thể dùng HashMap mà không cần lock:

- Response callback chạy trên EventLoop.
- Timeout callback được schedule trên cùng EventLoop.
- Caller từ thread khác gửi một Runnable vào EventLoop.
- Channel lifecycle callback dọn state trên cùng EventLoop.

Cần hủy timer khi entry đã kết thúc:

```java
timer.cancel(false);
```

Nhưng cancel(false) không nhất thiết ngăn callback đã bắt đầu. Do đó timeout callback vẫn phải kiểm tra map và ownership.

## 7. Giao thức ví dụ: length-prefix, request ID và response

Để minh họa, ta dùng wire protocol nhỏ chạy trên TCP:

```text
[4-byte big-endian payload length][UTF-8 payload]

Client → Server: REQ|101|GET_STATUS
Client → Server: REQ|102|GET_REPORT

Server → Client: RES|102|REPORT:OK
Server → Client: RES|101|STATUS:ONLINE
```

Hai dấu phân cách đầu chia message kind và request ID; phần còn lại là body. Body có thể chứa ký tự | vì decoder chỉ tìm hai dấu đầu. Production cần version, giới hạn payload và schema/grammar nghiêm ngặt hơn.

Java 17 records:

```java
public record Request(long requestId, String body) {}

public record Response(long requestId, String body) {}
```

Các record chỉ chứa primitive/String; không sở hữu ByteBuf nên business handler không cần release payload đã được decode.

### 7.1. ResponseDecoder

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class ResponseDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String wire,
            List<Object> out) {
        int first = wire.indexOf('|');
        int second = first < 0 ? -1 : wire.indexOf('|', first + 1);

        if (first < 0 || second < 0
                || !"RES".equals(wire.substring(0, first))) {
            throw new DecoderException("Malformed response envelope");
        }

        final long id;
        try {
            id = Long.parseLong(wire.substring(first + 1, second));
        } catch (NumberFormatException error) {
            throw new DecoderException("Invalid response requestId", error);
        }

        if (id <= 0) {
            throw new DecoderException("requestId must be positive");
        }

        out.add(new Response(id, wire.substring(second + 1)));
    }
}
```

MessageToMessageDecoder tự release input thuộc loại ReferenceCounted nếu input được chấp nhận; ở đây input String không reference-counted.

### 7.2. RequestEncoder

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class RequestEncoder
        extends MessageToMessageEncoder<Request> {

    private static final int MAX_WIRE_BYTES = 16 * 1024;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            Request request,
            List<Object> out) {

        if (request.requestId() <= 0 || request.body() == null) {
            throw new EncoderException("Invalid request");
        }

        String wire = "REQ|" + request.requestId() + "|" + request.body();
        if (wire.getBytes(StandardCharsets.UTF_8).length > MAX_WIRE_BYTES) {
            throw new EncoderException("Request payload too large");
        }

        out.add(wire);
        // StringEncoder sẽ chuyển String thành ByteBuf sau đó.
    }
}
```

Ví dụ tính giới hạn theo **byte UTF-8**, không theo String.length(). Đo byte length và encode qua StringEncoder có thể tạo bản copy thứ hai; chỉ tối ưu sau benchmark và vẫn phải giữ ownership đúng.

## 8. Thiết kế RequestTracker theo Channel

Mỗi Channel cần một tracker riêng:

- nextRequestId: tăng dần, không dùng lại.
- pending: Map<Long, Pending>.
- timeoutTask: ScheduledFuture riêng của từng entry.
- promise: kết quả bất đồng bộ cho caller.
- MAX_PENDING: quota tối đa.
- cleanup sau response, timeout, cancel, write failure, ChannelInactive và handlerRemoved.

Không dùng static pending map chung cho mọi client nếu không có khóa session/connection thích hợp.

### 8.1. Entry của map

```java
private static final class Pending {
    final Promise<Response> promise;
    final ScheduledFuture<?> timer;

    Pending(Promise<Response> promise, ScheduledFuture<?> timer) {
        this.promise = promise;
        this.timer = timer;
    }
}
```

Một entry không cần giữ full request body nếu business không yêu cầu; giữ nhiều payload trong map sẽ gây memory pressure.

## 9. RequestTracker: triển khai một request, một timer

Đoạn code này giả định các lớp Request, Response và codec ở trên, sử dụng Netty 4.x và Java 17+. State của tracker thuộc **EventLoop của Channel**.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class RequestTracker
        extends SimpleChannelInboundHandler<Response> {

    private static final int MAX_PENDING = 128;
    private static final long MAX_TIMEOUT_MS = 300_000L;

    private static final class Pending {
        final Promise<Response> promise;
        final ScheduledFuture<?> timer;

        Pending(Promise<Response> promise, ScheduledFuture<?> timer) {
            this.promise = promise;
            this.timer = timer;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private ChannelHandlerContext ctx;
    private long nextId = 1L;
    private long unexpectedCount;

    @Override
    public void handlerAdded(ChannelHandlerContext context) {
        this.ctx = context;
    }

    public Future<Response> request(
            Channel channel, String body, long timeoutMs) {

        Promise<Response> promise = channel.eventLoop().newPromise();

        if (body == null || timeoutMs <= 0 || timeoutMs > MAX_TIMEOUT_MS) {
            promise.tryFailure(
                new IllegalArgumentException("Invalid request/timeout"));
            return promise;
        }

        long startedNanos = System.nanoTime();
        Runnable action = () ->
            startOnLoop(channel, body, timeoutMs, startedNanos, promise);

        try {
            if (channel.eventLoop().inEventLoop()) {
                action.run();
            } else {
                channel.eventLoop().execute(action);
            }
        } catch (RejectedExecutionException error) {
            promise.tryFailure(error);
        }

        return promise;
    }

    private void startOnLoop(
            Channel channel,
            String body,
            long timeoutMs,
            long startedNanos,
            Promise<Response> promise) {

        if (promise.isDone()) {
            return; // Caller có thể đã cancel trước khi vào EventLoop.
        }

        if (ctx == null || ctx.channel() != channel
                || !channel.isActive()) {
            promise.tryFailure(new ClosedChannelException());
            return;
        }

        long budget = TimeUnit.MILLISECONDS.toNanos(timeoutMs);
        long remaining = budget - (System.nanoTime() - startedNanos);
        if (remaining <= 0) {
            promise.tryFailure(
                new TimeoutException("Expired before sending"));
            return;
        }

        if (pending.size() >= MAX_PENDING) {
            promise.tryFailure(
                new RejectedExecutionException("Pending quota exceeded"));
            return;
        }

        if (nextId <= 0 || nextId == Long.MAX_VALUE) {
            promise.tryFailure(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        final long id = nextId++;
        final ScheduledFuture<?> timer;

        try {
            timer = channel.eventLoop().schedule(
                () -> onTimeout(id),
                remaining, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException error) {
            promise.tryFailure(error);
            return;
        }

        pending.put(id, new Pending(promise, timer));

        promise.addListener(done -> {
            if (done.isCancelled()) {
                Runnable cleanup = () -> cancelPending(id, promise);

                if (channel.eventLoop().inEventLoop()) {
                    cleanup.run();
                } else {
                    try {
                        channel.eventLoop().execute(cleanup);
                    } catch (RejectedExecutionException ignored) {
                        // Đường shutdown cần lifecycle manager dọn state.
                    }
                }
            }
        });

        if (promise.isDone()) {
            cancelPending(id, promise);
            return;
        }

        try {
            ChannelFuture write =
                ctx.writeAndFlush(new Request(id, body));

            write.addListener(result -> {
                if (!result.isSuccess()) {
                    failOne(id, result.cause());
                }
            });
        } catch (RuntimeException error) {
            failOne(id, error);
        }
    }

    private void onTimeout(long id) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            return;
        }

        entry.timer.cancel(false);
        entry.promise.tryFailure(
            new TimeoutException("requestId=" + id + " expired"));
    }

    private void failOne(long id, Throwable cause) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            return;
        }

        entry.timer.cancel(false);
        entry.promise.tryFailure(
            cause != null ? cause :
            new IllegalStateException("Unknown write failure"));
    }

    private void cancelPending(
            long id, Promise<Response> expected) {
        Pending entry = pending.get(id);
        if (entry != null && entry.promise == expected) {
            pending.remove(id);
            entry.timer.cancel(false);
        }
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context, Response response) {

        Pending entry = pending.remove(response.requestId());
        if (entry == null) {
            // Late, duplicate hoặc unknown response.
            unexpectedCount++;
            return;
        }

        entry.timer.cancel(false);
        entry.promise.trySuccess(response);
    }

    private void failAll(Throwable cause) {
        ArrayList<Pending> copy =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending entry : copy) {
            entry.timer.cancel(false);
            entry.promise.tryFailure(cause);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext context)
            throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(context);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext context)
            throws Exception {
        failAll(new ClosedChannelException());
        ctx = null;
        super.handlerRemoved(context);
    }

    public long unexpectedResponses() {
        // Chỉ đọc trên owning EventLoop hoặc test harness tương ứng.
        return unexpectedCount;
    }
}
```

### 9.1. Giải thích những điểm cần giữ nguyên

1. Caller có thể gọi request từ thread khác; mọi mutation pending map được đưa về EventLoop.
2. Deadline bắt đầu ở API invocation và tính thời gian còn lại khi lên EventLoop.
3. Timer và promise thuộc một request ID.
4. MAX_PENDING chống bùng nổ map và số scheduled tasks.
5. Response được ghép bằng ID, không theo thứ tự về.
6. Timeout một request không đóng toàn Channel.
7. Write failure chỉ fail entry tương ứng; channelInactive sẽ xử lý nếu transport thực sự đóng.
8. Cancellation cleanup map nhưng không bảo đảm dừng server.
9. Handler removal/Channel inactive fail mọi pending promise.
10. Handler có state nên **không được đánh dấu @Sharable**.

### 9.2. Ranh giới của code mẫu

Đây là khung học tập. Client production còn cần kiểm tra quota theo toàn pool, callback bị từ chối sau shutdown, các failure của codec, request cancellation khi write đang pending, version/authorization, tracing, replay và reconnect. Nếu API `request()` có thể gọi trong lúc connection chưa READY, phải định nghĩa reject hoặc bounded queue riêng, bao gồm thời gian chờ đó vào overall deadline.

## 10. Lắp pipeline cho hai chiều

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class ClientPipeline
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new LengthFieldBasedFrameDecoder(
                65_540, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ResponseDecoder(),
            new RequestEncoder(),
            new RequestTracker()
        );
    }
}
```

Inbound (HEAD → TAIL):

```text
TCP byte stream
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → ResponseDecoder
  → RequestTracker
```

Outbound từ ctx.writeAndFlush(Request) tại tracker (đi ngược về HEAD):

```text
Request
  → RequestEncoder (String)
  → StringEncoder (ByteBuf)
  → LengthFieldPrepender (4-byte length + payload)
  → TCP socket
```

Đặt LengthFieldPrepender **trước** StringEncoder trong danh sách addLast để đường outbound đi ngược qua StringEncoder rồi mới tới prepender.

### 10.1. Response frame không tương đương socket read

Hai response có thể đến cùng một lần read, hoặc một response chia ra nhiều read. Decoder length prefix tách từng frame hoàn chỉnh trước khi parse request ID.

### 10.2. Error response vẫn cần correlation

Nếu server trả lỗi nghiệp vụ:

```text
ERR|101|NOT_FOUND
```

Phải mở rộng decoder/envelope để nhận ERR, ghép theo request ID rồi fail đúng promise bằng lỗi nghiệp vụ. Ví dụ ResponseDecoder tối giản ở trên chỉ xử lý RES; production không nên dùng một loại exception Channel cho mọi lỗi nghiệp vụ.

## 11. Bootstrap và gọi API bất đồng bộ

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.concurrent.Future;

public final class ClientMain {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .handler(new ClientPipeline());

            ChannelFuture connect =
                bootstrap.connect("127.0.0.1", 9000);

            connect.addListener(result -> {
                if (!result.isSuccess()) {
                    System.err.println(
                        "Connect failed: " + result.cause());
                    return;
                }

                RequestTracker tracker =
                    result.channel().pipeline().get(RequestTracker.class);

                Future<Response> shortRequest =
                    tracker.request(result.channel(), "PING", 500);
                Future<Response> longRequest =
                    tracker.request(result.channel(), "GET_STATUS", 2_000);

                shortRequest.addListener(done ->
                    report("PING", done));
                longRequest.addListener(done ->
                    report("STATUS", done));
            });

            // Main thread có thể đợi; không chờ blocking trên EventLoop.
            connect.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    private static void report(
            String name, Future<Response> future) {
        if (future.isSuccess()) {
            System.out.println(name + ": " + future.getNow());
        } else if (future.isCancelled()) {
            System.out.println(name + ": cancelled");
        } else {
            System.err.println(name + ": " + future.cause());
        }
    }
}
```

Netty Future listener chạy bất đồng bộ; không gọi blocking get()/sync() trong handler vì có thể block EventLoop vốn cần xử lý chính response đang được đợi.

Với TLS, chỉ cho request sau khi SslHandler.handshakeFuture và authentication/protocol negotiation thành công theo readiness contract.

## 12. Bốn cuộc đua quan trọng

### 12.1. Response thắng timeout

```text
pending[55] tồn tại
→ Response(55) đến
→ remove(55)
→ cancel timer
→ promise.trySuccess
→ timeout callback chạy muộn: không còn entry, no-op
```

### 12.2. Timeout thắng response

```text
pending[55] tồn tại
→ onTimeout(55)
→ remove(55)
→ promise.tryFailure(TimeoutException)
→ Response(55) tới sau
→ không có pending[55], tăng unexpectedResponses
```

### 12.3. Write failure cạnh tranh với timeout

Nếu write future fail trước, failOne xóa entry trước khi timeout callback tới. Nếu timeout thắng trước, write listener đến sau không đổi kết quả.

Một client SDK có thể cần ưu tiên lỗi transport khi hai event sát nhau, nhưng phải định nghĩa chính sách. Ví dụ ở đây chọn first terminal outcome wins.

### 12.4. Cancellation từ caller

Caller gọi future.cancel(false). Cleanup xóa entry và hủy timer. Nếu request đã được gửi, server có thể vẫn xử lý; cancellation local **không phải** application-level CANCEL.

Nếu protocol hỗ trợ CANCEL, phải có request ID và quy tắc xử lý race với commit hoặc response đã phát.

## 13. Một request timeout có nên đóng Channel?

**Mặc định không**: đóng Channel sẽ fail mọi request khác còn trong hạn.

```text
request A timeout=100 ms
request B timeout=5000 ms

A hết hạn:
  Đúng: fail A, B tiếp tục.
  Sai: tự động đóng socket, fail luôn B.
```

Nhưng vẫn có những lý do hợp lệ để evict connection:

- Nhiều request liên tiếp timeout chứng tỏ peer không khỏe.
- Heartbeat/read inactivity kéo dài.
- Framing/codec mất đồng bộ.
- TLS/authentication lỗi.
- Outbound pending bytes vượt giới hạn.
- Server gửi dữ liệu sai protocol hoặc session không còn đáng tin.

**Request timeout** và **connection health** là hai tầng chính sách. Request timeout có thể đóng góp tín hiệu cho circuit breaker nhưng không đồng nghĩa connection failure.

## 14. Overall operation deadline và retry

Một nghiệp vụ có thể retry trên các Channel khác nhau:

```text
Operation deadline: 3000 ms
Attempt #1: request timeout sau 500 ms
Backoff: 200 ms
Attempt #2: request timeout sau 800 ms
Backoff: 500 ms
Attempt #3: chỉ được dùng phần ngân sách còn lại
```

Không cấp lại đủ 3000 ms mỗi attempt rồi vô tình vượt SLA. Giữ timestamp monotonic từ đầu operation:

```java
long opStarted = System.nanoTime();
long opBudget = TimeUnit.SECONDS.toNanos(3);

// Trước mỗi retry:
long remaining = opBudget - (System.nanoTime() - opStarted);
if (remaining <= 0) {
    // Không retry tiếp.
}
```

Per-attempt timeout nên nhỏ hơn hoặc bằng ngân sách còn lại sau khi tính connect/TLS/backoff. Idempotency key có thể giữ nguyên qua retry của cùng thao tác nghiệp vụ; request ID thường được cấp mới theo connection/attempt.

## 15. ID reuse và response đến muộn

Một race nguy hiểm:

```text
t=0    gửi request A id=7
t=100  A timeout
t=110  dùng lại id=7 cho B
t=120  response cũ của A tới với id=7
```

Nếu pending map đã có B ở key 7, nó có thể bị hoàn tất nhầm.

Phòng ngừa:

- Không tái sử dụng ID trong suốt vòng đời Channel.
- Nếu ID space cạn, fail/đổi session theo policy thay vì wrap.
- Gắn connection epoch/session token khi message có thể đi qua nhiều connection.
- Không chuyển raw response của Channel cũ vào tracker của Channel mới.
- Nếu ID space bắt buộc nhỏ, cần tombstone/cooldown và protocol chống collision, phức tạp hơn.

## 16. ChannelInactive và handlerRemoved

Một Channel đóng thì pending response không thể đến thêm qua connection đó. Cần:

1. Chép danh sách pending entry đang chờ.
2. Xóa map trước khi notify caller.
3. Hủy từng timer.
4. Fail từng promise bằng ClosedChannelException hoặc lỗi đóng phiên cụ thể.
5. Cleanup queue/retained buffer do ứng dụng sở hữu.
6. Ghi metric cuối session theo policy.

Handler có thể bị remove khi Channel vẫn active; nếu tracker bị remove, pending map của nó không còn nơi nhận response, nên cũng phải failAll. Không shutdown EventLoopGroup chỉ vì một Channel hay một request failed: group có thể đang phục vụ các Channel khác.

## 17. ByteBuf ownership và memory leak

Trong bài, Request/Response là object Java với String; framing/codec tạo ByteBuf và quản lý ownership trên pipeline.

Nếu client giữ ByteBuf để retry:

- Không giữ một ByteBuf đã release về refCnt=0.
- Nếu buffer chưa được chuyển cho Netty, application vẫn chịu trách nhiệm release khi timeout/cancel.
- Nếu buffer đã được đưa vào writeAndFlush, không tự release lần nữa chỉ vì caller timeout; ownership thuộc outbound pipeline theo contract.
- Nếu giữ retainedSlice/copy trong queue riêng, cần cleanup mỗi nhánh success/failure/cancel/close.
- Với request retry, có thể serialize lại từ object nghiệp vụ immutable thay vì giữ pooled buffer lâu.

Pending map càng lớn càng giữ nhiều promise, timer, captured lambda và metadata. Ngay cả khi không leak ByteBuf, một map không có giới hạn vẫn có thể gây OutOfMemoryError.

## 18. Backpressure, write watermark và quota

Giới hạn MAX_PENDING theo Channel chưa đủ nếu producer ghi nhanh hơn khả năng socket/server tiêu thụ.

Cần theo dõi:

- Pending request count.
- Pending outbound bytes.
- Channel writability.
- Số write futures chưa terminal.
- EventLoop lag và timer queue.
- Tổng outstanding trên toàn connection pool.

Ví dụ:

```java
bootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

Nếu channel.isWritable() trả false, ứng dụng có thể reject request mới, pause producer hoặc dùng bounded queue với deadline không bị reset. Không block EventLoop chờ writable.

Timer per-request hợp lý với concurrency được giới hạn; hàng triệu scheduled tasks vẫn tạo áp lực memory và CPU. Quota cần đặt ở cả Channel và toàn service.

## 19. Connection pool, reconnect và TLS

### 19.1. Một tracker cho mỗi Channel

```text
Channel A: requestId=1 → Promise A1
Channel A: requestId=2 → Promise A2

Channel B: requestId=1 → Promise B1
Channel B: requestId=2 → Promise B2
```

ID 1 ở Channel A không phải ID 1 ở Channel B. Mỗi pipeline phải tạo tracker riêng. Nếu dùng tracker toàn client, khóa cần chứa session/connection identity hoặc global ID theo protocol.

### 19.2. Reconnect không hồi sinh pending của session cũ

Khi Channel A đóng, fail tất cả pending attempt của A. Operation layer mới quyết định retry trên Channel B sau backoff; không âm thầm chuyển promise/ID cũ sang tracker khác nếu protocol không hỗ trợ.

### 19.3. TLS readiness

TCP connect success chưa đủ để gửi request có bảo mật. Cần đợi TLS handshake, xác thực và protocol negotiation. Nếu API nhận request khi chưa READY, ứng dụng phải reject hoặc có bounded queue và tính thời gian chờ vào deadline operation.

### 19.4. Client và server phải thống nhất tính timeout

Client định deadline response, nhưng server có thể có timeout xử lý riêng. Một server response đến sau deadline client là response late dù server coi tác vụ thành công. Giao thức cancellation/idempotency cần xử lý sự khác biệt này.


## 20. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` kiểm thử codec, correlation, scheduled timeout và cleanup mà không mở socket thật. Nó không mô phỏng đủ DNS/TCP connect, packet loss, congestion hay TLS handshake qua mạng.

### 20.1. Fixture tạo và đọc length-prefixed frame

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class TestWire {
    static EmbeddedChannel open(RequestTracker tracker) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ResponseDecoder(),
            new RequestEncoder(),
            tracker
        );
    }

    static ByteBuf inbound(String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        return Unpooled.buffer(4 + bytes.length)
            .writeInt(bytes.length)
            .writeBytes(bytes);
    }

    static String outboundText(ByteBuf buffer) {
        int length = buffer.readInt();
        if (length < 0 || length != buffer.readableBytes()) {
            throw new AssertionError("Unexpected frame length");
        }

        byte[] bytes = new byte[length];
        buffer.readBytes(bytes);
        return new String(bytes, StandardCharsets.UTF_8);
    }

    private TestWire() {}
}
```

Test đưa buffer vào `writeInbound` thì giao ownership cho pipeline. Khi test lấy `ByteBuf` khỏi outbound queue bằng `readOutbound`, test là consumer và phải release sau khi kiểm tra.

### 20.2. Ghép đúng response khi server trả khác thứ tự

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import static org.junit.jupiter.api.Assertions.*;

class RequestTrackerTest {
    @Test
    void responsesMayArriveOutOfOrder() {
        RequestTracker tracker = new RequestTracker();
        EmbeddedChannel ch = TestWire.open(tracker);

        try {
            Future<Response> first =
                tracker.request(ch, "SLOW", 10_000);
            Future<Response> second =
                tracker.request(ch, "FAST", 10_000);

            ByteBuf out1 = ch.readOutbound();
            ByteBuf out2 = ch.readOutbound();
            assertNotNull(out1);
            assertNotNull(out2);

            try {
                assertEquals("REQ|1|SLOW",
                    TestWire.outboundText(out1));
                assertEquals("REQ|2|FAST",
                    TestWire.outboundText(out2));
            } finally {
                out1.release();
                out2.release();
            }

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|2|fast-result")));
            assertTrue(second.isSuccess());
            assertFalse(first.isDone());

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|1|slow-result")));
            assertTrue(first.isSuccess());
            assertEquals("slow-result", first.getNow().body());
            assertEquals("fast-result", second.getNow().body());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void timeoutAffectsOnlyItsOwnPromise() {
        RequestTracker tracker = new RequestTracker();
        EmbeddedChannel ch = TestWire.open(tracker);

        try {
            Future<Response> shortDeadline =
                tracker.request(ch, "A", 100);
            Future<Response> longDeadline =
                tracker.request(ch, "B", 5_000);

            ByteBuf out1 = ch.readOutbound();
            ByteBuf out2 = ch.readOutbound();
            assertNotNull(out1);
            assertNotNull(out2);
            out1.release();
            out2.release();

            // Netty 4.1 bản có hỗ trợ virtual-time API:
            ch.advanceTimeBy(150, TimeUnit.MILLISECONDS);
            ch.runScheduledPendingTasks();

            assertTrue(shortDeadline.isDone());
            assertTrue(shortDeadline.cause() instanceof TimeoutException);
            assertFalse(longDeadline.isDone());
            assertTrue(ch.isActive());

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|2|success")));
            assertTrue(longDeadline.isSuccess());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Ở một số phiên bản Netty 4.1, `EmbeddedChannel.advanceTimeBy(...)` hỗ trợ tiến thời gian mô phỏng. Nếu API không có trong phiên bản đang dùng, thay bằng clock/scheduler giả phù hợp; không viết test phụ thuộc sleep chính xác từng mili giây. Trong thực tế test cần kiểm tra phiên bản và scheduler implementation.

### 20.3. Response đến muộn không được gán sang request khác

Hai test method dưới đây có thể bổ sung vào class RequestTrackerTest ở trên:

```java
@Test
void cancelledRequestDoesNotCaptureLateResponse() {
    RequestTracker tracker = new RequestTracker();
    EmbeddedChannel ch = TestWire.open(tracker);

    try {
        Future<Response> old =
            tracker.request(ch, "OLD", 10_000);
        Future<Response> current =
            tracker.request(ch, "CURRENT", 10_000);

        ByteBuf a = ch.readOutbound();
        ByteBuf b = ch.readOutbound();
        assertNotNull(a);
        assertNotNull(b);
        a.release();
        b.release();

        assertTrue(old.cancel(false));
        ch.runPendingTasks();

        assertFalse(ch.writeInbound(TestWire.inbound("RES|1|late")));
        assertEquals(1L, tracker.unexpectedResponses());
        assertFalse(current.isDone());

        assertFalse(ch.writeInbound(TestWire.inbound("RES|2|current")));
        assertTrue(current.isSuccess());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Test dùng cancellation để tạo pending entry đã kết thúc; response đến sau cancellation và sau timeout đều không được hoàn tất promise khác.

### 20.4. Đóng Channel phải fail mọi request chưa hoàn tất

```java
@Test
void closeCompletesAllPendingAsFailure() {
    RequestTracker tracker = new RequestTracker();
    EmbeddedChannel ch = TestWire.open(tracker);

    try {
        Future<Response> a = tracker.request(ch, "A", 5_000);
        Future<Response> b = tracker.request(ch, "B", 5_000);

        ch.close();
        ch.runPendingTasks();

        assertTrue(a.isDone());
        assertTrue(b.isDone());
        assertFalse(a.isSuccess());
        assertFalse(b.isSuccess());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Trong test này `finishAndReleaseAll` cleanup các output còn trong EmbeddedChannel. Test thực tế nên kiểm tra thêm `cause()`, handlerRemoved, canceled timers và không còn retained messages.

### 20.5. Test timeout từ thời điểm caller gọi

Cần thêm test khi request được gọi từ thread khác, nhưng EventLoop task đợi một lúc mới chạy. Nếu deadline đã hết trước khi EventLoop nhận tác vụ, request phải fail mà không phát outbound bytes. Nên inject một monotonic clock và executor có thể điều khiển được thời gian, thay vì cố block EventLoop bằng sleep.

## 21. Race, concurrency và cancellation

Dù mỗi Channel có một EventLoop, caller có thể chạy trên thread khác; completion listener có thể gọi callback để gửi thêm request; shutdown có thể diễn ra gần timeout.

Quy tắc quan trọng:

- **Chỉ owning EventLoop** được mutate pending map.
- Request API từ thread khác schedule task thay vì sửa HashMap trực tiếp.
- Check `promise.isDone()` trước khi gửi để tránh request caller đã hủy.
- Completion/cancel callback xóa pending entry nếu đúng promise.
- Timer callback phải kiểm tra map vì cancel(false) không tuyệt đối ngăn callback đang chạy.
- Không tái sử dụng request ID; tránh late callback tác động tới request mới.
- Không chạy logic blocking trong response listener, timer hoặc handler.
- Khi executor shutdown, phải fail pending và từ chối request mới theo lifecycle policy.

### 21.1. Khi write thất bại gần thời điểm response

Nếu writeFuture failure và timeout callback cùng cạnh tranh, nhánh nào xóa entry trước sẽ quyết định kết quả. Nếu một response hợp lệ đã tới, completion callback tiếp theo không được đảo kết quả. Đây là chính sách *first terminal outcome wins*.

### 21.2. Không dùng synchronized để chữa thiết kế sai

Khóa quanh HashMap có thể loại bỏ data race nhưng không giải quyết ordering, lifecycle, timeout deadline và reentrancy. Ràng buộc state vào EventLoop giúp mô hình đơn giản và dễ kiểm thử hơn.

### 21.3. Timeout không xóa được tác vụ đã đến server

Caller cancel chỉ dừng việc chờ ở client. Nếu nghiệp vụ yêu cầu remote cancellation, thêm message CANCEL với request ID và quy định cách xử lý khi server đã commit, response đang bay hoặc CANCEL đến quá muộn.

## 22. Observability: đo từng request, không chỉ socket

| Metric | Ý nghĩa |
| --- | --- |
| tcp_client_requests_started_total | Request được chấp nhận |
| tcp_client_request_outcomes_total | Success/business error/timeout/cancel/write failure |
| tcp_client_request_duration_seconds | Từ API invocation đến terminal outcome |
| tcp_client_pending_requests | Pending entry count |
| tcp_client_unexpected_responses_total | Late, duplicate và unknown response |
| tcp_client_outbound_pending_bytes | Byte đang chờ ghi |
| tcp_client_request_rejected_total | Vượt quota hoặc chưa READY |
| tcp_client_connections_active | Số Channel active |
| tcp_client_connection_closes_total | Các lý do đóng connection |
| event_loop_lag_seconds | Delay của EventLoop, có thể làm timer trễ |

Dùng low-cardinality labels như request type, endpoint group hoặc outcome. Không đưa request ID, token, payload hay raw exception message vào metric labels. Log và trace có thể chứa correlation ID theo chính sách bảo mật.

Cách chẩn đoán:

- Chỉ GET_REPORT timeout → xem handler hoặc dependency xử lý REPORT.
- Tất cả request cùng Channel timeout → xem peer, network, writability và EventLoop lag.
- Heartbeat vẫn về nhưng request chậm → ReadTimeoutHandler không thay per-request deadline.
- Outbound pending tăng trước timeout → xem backpressure và server tiêu thụ chậm.
- Unexpected response tăng → deadline quá ngắn, server trả chậm, duplicate hoặc correlation lỗi.
- Pending không về 0 sau close → lifecycle cleanup thiếu.

## 23. Retry và idempotency của thao tác có side effect

Ví dụ client gửi:

```text
CREATE_ORDER requestId=12
idempotencyKey=order-create-abc
```

Server có thể commit đơn nhưng response tới sau deadline. Nếu client retry như một operation mới với key khác, có thể tạo đơn trùng.

Chính sách an toàn:

1. Giữ overall operation deadline.
2. Phân biệt request read-only và request có side effect.
3. Retry cùng operation với idempotency key ổn định nếu server hỗ trợ.
4. Cấp request ID mới cho từng attempt nếu cần.
5. Exponential backoff/jitter với retry budget.
6. Không retry khi không còn deadline.
7. Không retry mù toàn bộ pending sau channelInactive.

Tách trách nhiệm:

| Component | Trách nhiệm |
| --- | --- |
| RequestTracker | Một attempt: correlation, timer, promise, cleanup |
| ConnectionManager | TCP/TLS, readiness, health, Channel pool, reconnect |
| OperationClient | Overall deadline, idempotency, retry, business semantics |

Một tracker không thể quyết định an toàn retry CREATE_ORDER nếu nó không biết server đã commit hay chưa.

## 24. Những lỗi triển khai thường gặp

**Lỗi 1 — Dùng ReadTimeoutHandler để timeout một request.** Heartbeat hoặc response khác vẫn làm Channel không idle.

**Lỗi 2 — Dùng một timer cho toàn Channel.** Request có deadline khác nhau.

**Lỗi 3 — Ghép response theo FIFO.** Server xử lý async có thể trả out-of-order.

**Lỗi 4 — Mutate HashMap pending từ nhiều thread.** Phải ràng buộc vào EventLoop hoặc đồng bộ có chủ đích.

**Lỗi 5 — Đóng Channel ngay khi một request timeout.** Làm hỏng những request khác còn hợp lệ.

**Lỗi 6 — Không remove pending sau success.** Leak timer và promise.

**Lỗi 7 — Quên cancel timer sau response.** Callback không cần thiết và nguy cơ double-completion.

**Lỗi 8 — Dùng setSuccess/setFailure mù trong race.** Dùng trySuccess/tryFailure và remove-before-complete.

**Lỗi 9 — Tái sử dụng request ID sau timeout.** Response cũ có thể hoàn tất request mới.

**Lỗi 10 — Reset timeout khi request cuối cùng được schedule lên EventLoop.** Queueing delay bị che khỏi SLA.

**Lỗi 11 — Không failAll khi Channel đóng hoặc handler bị remove.** Caller có thể treo.

**Lỗi 12 — Coi local cancel là remote rollback.** Cần CANCEL protocol.

**Lỗi 13 — Không đặt MAX_PENDING hoặc global quota.** Có thể OOM dù không leak ByteBuf.

**Lỗi 14 — Block EventLoop để đợi future.** Gây chậm chính response và timer.

**Lỗi 15 — Retry thao tác tạo side effect mà không idempotency.** Có thể tạo dữ liệu trùng.

**Lỗi 16 — Lẫn lộn TLS/connect timeout với request deadline.** Chúng theo dõi các giai đoạn khác nhau.

**Lỗi 17 — Dùng một static tracker trên nhiều Channel.** Dễ collision và cleanup sai scope.

**Lỗi 18 — Log payload nhạy cảm để chẩn đoán.** Dùng trace ID và error category thay vì token hoặc thông tin riêng tư.

## 25. Câu hỏi tự kiểm tra và bài tập

1. Vì sao ReadTimeoutHandler không thể thay thế timeout từng request?
2. TCP giữ thứ tự byte; tại sao response vẫn có thể về khác thứ tự request?
3. Request ID phải duy nhất trong phạm vi nào?
4. Request ID khác idempotency key thế nào?
5. Một pending Promise có những terminal outcome nào?
6. Vì sao xóa pending trước khi hoàn tất promise?
7. Deadline từ API invocation khác deadline từ write success ra sao?
8. Vì sao System.nanoTime phù hợp với timeout?
9. Vì sao timer callback cần kiểm tra map dù timer đã bị cancel(false)?
10. Caller cancel sau khi write có buộc server dừng không?
11. Khi một request timeout, khi nào nên giữ hoặc đóng Channel?
12. Làm sao phòng tránh response cũ hoàn tất một request ID tái sử dụng?
13. ChannelInactive cần cleanup những gì?
14. HandlerRemoved có cần fail pending không?
15. Vì sao quota MAX_PENDING quan trọng dù request nhỏ?
16. TLS readiness ảnh hưởng overall operation deadline ra sao?
17. Connection pool có nhiều Channel nên tổ chức pending map thế nào?
18. Retry attempt mới có reset deadline của operation không?
19. EmbeddedChannel kiểm thử được những tình huống nào?
20. Những trường hợp nào cần socket/TLS integration test?

**Bài tập A — Multiplex:** gửi ba request, trả response theo thứ tự 3–1–2 và xác minh đúng ba promise.

**Bài tập B — Independent deadline:** một request timeout 100 ms và request khác timeout 5 giây; chỉ request đầu thất bại.

**Bài tập C — Race:** mô phỏng timeout, response và cancellation xảy ra gần nhau; không được double-complete.

**Bài tập D — Cleanup:** đóng Channel khi có năm pending request; tất cả promise kết thúc và timer được hủy.

**Bài tập E — Quota:** gửi hơn 128 request pending, kiểm tra request vượt quota bị reject nhanh, không tích tụ vô hạn.

**Bài tập F — Idempotency:** CREATE_ORDER đã commit nhưng response trễ; retry với idempotency key cũ nhưng request ID mới và kiểm tra không tạo đơn trùng.

## 26. Ghi nhớ

**Timeout từng request trên TCP connection dùng chung cần request ID, pending entry, promise và deadline riêng.** Connect timeout, TLS handshake timeout và Channel read idle không thay thế timeout nghiệp vụ theo request. Trong Netty, nên quản lý map và timer trên owning EventLoop, dùng monotonic clock, ScheduledFuture, remove-before-complete và trySuccess/tryFailure để xử lý race. Response đến muộn phải bị bỏ qua; request khác vẫn hoạt động nếu Channel khỏe. Khi write failure, cancellation, handlerRemoved hoặc channelInactive, cleanup đầy đủ; khi retry, giữ overall operation deadline và idempotency contract. Phân biệt **vòng đời request** với **vòng đời connection** là nền tảng để xây TCP client Netty multiplex an toàn, tránh memory leak và backpressure.
