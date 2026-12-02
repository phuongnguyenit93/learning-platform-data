# Xử lý request đang chờ và phản hồi của phiên kết nối cũ trong Netty

> **Chương:** Kết nối và phục hồi  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Client/server bất đồng bộ với Netty, sử dụng `Channel`, `EventLoop`, pipeline handler, codec, `ChannelFuture`, `ByteBuf`, backpressure và TLS khi một kết nối bị gián đoạn rồi thiết lập lại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kết nối TCP**, **phiên kết nối của ứng dụng**, **request đang chờ**, **request ID** và **idempotency key**.
2. Hiểu vì sao khi kết nối mất, client **không thể suy ra chắc chắn** request đã được server xử lý hay chưa chỉ từ trạng thái write/close.
3. Thiết kế vòng đời request pending: tạo, gửi, chờ response, timeout, lỗi ghi, đóng Channel, reconnect và dọn tài nguyên.
4. Phát hiện rồi bỏ qua **phản hồi đến muộn của phiên cũ**, kể cả khi request ID được tái sử dụng ở phiên mới.
5. Cô lập pending requests theo `Channel` hoặc connection epoch; bảo đảm một request chỉ được hoàn tất một lần.
6. Chọn chính sách retry theo tính idempotent của nghiệp vụ và khả năng deduplicate phía server.
7. Viết handler Netty không chặn EventLoop, giới hạn pending và kiểm thử các tình huống race, timeout, reconnect, TLS, ByteBuf.

## 2. Bài toán: request đã gửi nhưng kết nối bị mất

Giả sử client Netty gửi lệnh thanh toán và chờ phản hồi:

```text
Client                       Server
  | ---- request #42 -------> |
  |                           | xử lý nghiệp vụ
  |      mất kết nối TCP      X
  | <--- response #42? -------?  (client không thấy)
  |
  | ---- reconnect ---------> |  (Channel mới)
```

Tại thời điểm đứt kết nối, có ít nhất ba khả năng:

- Server **chưa nhận** đủ request.
- Server **đã nhận và xử lý**, nhưng chưa tạo hoặc chưa gửi phản hồi.
- Server **đã xử lý và gửi phản hồi**, nhưng client không nhận được hoặc không đưa phản hồi tới ứng dụng.

Ngay cả khi `channel.writeAndFlush(request)` có future thành công, điều đó cũng **không có nghĩa** server đã thực thi và commit thao tác nghiệp vụ. Một phản hồi không đến cũng không chứng minh yêu cầu chưa thực hiện.

Vấn đề phục hồi cần giải quyết đồng thời:

- Số phận của các `CompletableFuture`/promise đang chờ trên **Channel cũ**.
- Cách ngăn callback hoặc response cũ ảnh hưởng **Channel mới**.
- Cách ứng dụng quyết định retry, replay hoặc hỏi lại trạng thái từ hệ thống có thẩm quyền.

## 3. Phân biệt các khái niệm cần thiết

| Khái niệm | Phạm vi | Vai trò |
| --- | --- | --- |
| `Channel` | Một kết nối transport Netty cụ thể | Đối tượng I/O, pipeline, EventLoop và close lifecycle |
| **Connection epoch/generation** | Một lần kết nối logic được kích hoạt | Phân biệt phiên cũ và phiên mới dù cùng remote endpoint |
| **Request ID** | Duy nhất trong phạm vi correlation đã định | Ghép response với request pending |
| **Pending map** | Nên thuộc một phiên/Channel | Giữ lời hứa kết quả, timer, metadata |
| **Idempotency key** | Một thao tác nghiệp vụ qua nhiều lần thử | Cho phép server nhận diện yêu cầu lặp lại |
| **Application session** | Phiên xác thực/nghiệp vụ có thể qua nhiều kết nối | Không đồng nhất với TCP Channel |
| **Response/ACK** | Phản hồi theo giao thức ứng dụng | Xác định ý nghĩa đã nhận, đã xử lý hay đã commit theo hợp đồng |

**Request ID và idempotency key không cùng mục đích.** Sau reconnect, client có thể gửi lại thao tác với request ID mới để tương quan response, đồng thời giữ **cùng idempotency key** để server nhận ra đó là cùng một hành động nghiệp vụ.

### 3.1. Vì sao phải có epoch?

Giả sử mỗi kết nối đếm request ID từ 1:

```text
Phiên epoch=7, Channel A: requestId=1 → timeout/disconnect
Phiên epoch=8, Channel B: requestId=1 → đang chờ response

Callback muộn của phiên A: response requestId=1
```

Nếu client có **một map pending toàn cục chỉ keyed bởi requestId**, response cũ có thể hoàn tất nhầm request mới. Cách an toàn là:

- Mỗi phiên có một pending map riêng, handler response của phiên nào chỉ tra map phiên đó.
- Hoặc dùng correlation key đủ phạm vi, ví dụ `(epoch, requestId)`, đồng thời kiểm tra epoch của Channel nguồn.
- Với callback có thể chạy sau reconnect, so sánh **đúng identity của phiên** trước khi cập nhật state của kết nối hiện tại.

Epoch là dữ liệu do ứng dụng kiểm soát. Không mặc nhiên tin giá trị epoch do client không đáng tin cậy gửi lên mạng để làm căn cứ xác thực.

## 4. Vòng đời một request pending

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Registered: Có quota, lưu pending + timer
    Registered --> Sending: writeAndFlush bất đồng bộ
    Sending --> Awaiting: Write hoàn tất thành công
    Registered --> Failed: Không thể gửi
    Sending --> Failed: Write lỗi
    Awaiting --> Completed: Response hợp lệ cùng phiên
    Awaiting --> TimedOut: Quá deadline
    Registered --> Disconnected: Channel đóng
    Sending --> Disconnected: Channel đóng
    Awaiting --> Disconnected: Channel đóng
    Completed --> [*]
    Failed --> [*]
    TimedOut --> [*]
    Disconnected --> [*]
```

Trong thực tế response có thể đến nhanh tới mức listener write future và callback nhận response xen kẽ theo thứ tự khác dự kiến. Do đó pending entry phải được **đăng ký trước thao tác write**. Mọi đường kết thúc đều cần một thao tác “remove pending rồi complete” thống nhất.

### 4.1. Các trạng thái kết thúc

| Sự kiện | Xử lý promise | Có thể tự retry? |
| --- | --- | --- |
| Response hợp lệ từ đúng phiên | Complete thành công, hủy timeout | Không cần |
| Response báo lỗi nghiệp vụ | Complete theo lỗi nghiệp vụ | Theo hợp đồng của API |
| Write future thất bại | Complete exceptionally, dọn pending | Chưa chắc an toàn nếu protocol/transport đã gửi một phần |
| Deadline hết | Complete timeout, dọn pending | Không có nghĩa remote task tự dừng |
| `channelInactive()` | Fail tất cả pending của Channel đó | Chỉ retry khi có chính sách nghiệp vụ |
| Phiên bị thay bằng epoch mới | Retire session cũ, fail/dọn pending | Chính sách ứng dụng quyết định |
| Response không tìm thấy pending | Bỏ qua, ghi metric có kiểm soát | Không tạo pending mới để xử lý |
| Response của epoch cũ | Bỏ qua hoặc xử lý tại state cũ đã đóng | Không tác động state epoch mới |

Một request đã complete **không được complete lần hai** khi timeout và disconnect xảy ra gần nhau. Nếu tất cả thao tác map/timer chạy trên một EventLoop của Channel, logic `remove()` sẽ đơn giản và ít race hơn.

## 5. Thiết kế trách nhiệm theo tầng

```mermaid
flowchart TD
    U[Caller nghiệp vụ] --> G[Request Gateway]
    G --> A{Phiên active hiện tại}
    A --> S[Session epoch=N / Channel N]
    S --> P[Pending Map riêng của N]
    P --> W[Netty write + timeout]
    W --> R[Response handler của Channel N]
    R --> P
    S --> X[disconnect / retire]
    X --> F[Fail và dọn pending N]
    G --> N[Reconnect controller]
    N --> A2[Session epoch=N+1 / Channel mới]
    A2 --> P2[Pending Map mới]
```

Chia trách nhiệm như sau:

1. **Reconnect controller:** kết nối bất đồng bộ, backoff/jitter, TLS handshake, chọn kết nối nào được xem là “hiện tại”.
2. **Connection session:** một Channel, epoch, pending map, timer, giới hạn số request đang chờ.
3. **Inbound response handler:** parse frame, chỉ bàn giao response về đúng session của Channel đã nhận nó.
4. **Business caller:** biết hành động có được retry hay không, idempotency key, deadline tổng và nơi hỏi trạng thái cuối cùng.
5. **Observability:** ghi nhận pending, timeout, reconnect, stale response, failed writes và độ trễ theo epoch.

Không chuyển pending map cũ sang map mới một cách cơ học. Những request đó đã có trạng thái truyền không chắc chắn; cần kết thúc phiên cũ và quyết định lại tại tầng nghiệp vụ.

## 6. Gắn state với đúng Channel, không dùng ThreadLocal

Một `EventLoop` Netty có thể phục vụ nhiều Channel. `ThreadLocal` hoặc `FastThreadLocal` gắn với thread chứ không phải connection. Nếu lưu pending map vào ThreadLocal, các Channel có cùng EventLoop có thể nhìn chung map, còn callback ở executor khác lại không thấy map cũ.

Các lựa chọn hợp lý:

- Một `ConnectionSession` được tạo riêng cho mỗi Channel và được handler response của Channel đó giữ.
- `Channel.attr(AttributeKey<ConnectionSession>)` khi nhiều handler cùng Channel cần truy cập session.
- Field trong handler **instance riêng cho mỗi Channel**; không `@Sharable` nếu có state theo kết nối.

Với map mutable, thống nhất **EventLoop sở hữu việc thêm, xóa và complete pending**. Khi caller chạy ngoài EventLoop, đưa thao tác về `channel.eventLoop().execute(...)`. Object `AttributeKey` hay `ConcurrentHashMap` không thay thế đầy đủ thiết kế lifecycle request.

## 7. Ví dụ Java Netty: session có pending map riêng

Ví dụ dưới đây dùng một giao thức TCP dạng dòng để tập trung vào semantics. Mỗi request/response có dạng:

```text
requestId|payload\n
```

`LineBasedFrameDecoder` nhận frame hoàn chỉnh rồi `StringDecoder` chuyển thành `String`. Payload không được chứa ký tự xuống dòng, và code giả sử server echo/trả lời giữ nguyên `requestId`. Trong production phải giới hạn byte và xác thực định dạng, không nhận chuỗi không đáng tin cậy vô hạn.

### 7.1. Gateway quản lý phiên hiện tại

```java
import io.netty.channel.Channel;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

final class RequestGateway {
    private final AtomicLong epochs = new AtomicLong();
    private final AtomicReference<ConnectionSession> active =
        new AtomicReference<>();

    // Chỉ attach Channel đã active và hoàn tất handshake cần thiết.
    ConnectionSession attach(Channel channel) {
        ConnectionSession next = new ConnectionSession(
            this, channel, epochs.incrementAndGet());

        ConnectionSession previous = active.getAndSet(next);
        if (previous != null) {
            previous.retire(); // Fail pending cũ và đóng Channel cũ.
        }
        return next;
    }

    CompletableFuture<String> request(String payload) {
        ConnectionSession snapshot = active.get();
        if (snapshot == null) {
            CompletableFuture<String> failed = new CompletableFuture<>();
            failed.completeExceptionally(
                new IOException("No active connection"));
            return failed;
        }
        return snapshot.send(payload);
    }

    boolean isCurrent(ConnectionSession session) {
        return active.get() == session;
    }

    void onSessionClosed(ConnectionSession session) {
        // Callback của phiên cũ không được xóa phiên mới.
        active.compareAndSet(session, null);
    }
}
```

`active.compareAndSet(session, null)` quan trọng: nếu Channel A đóng **sau khi** Channel B đã được cài làm phiên hiện tại, callback đóng A không thể xóa B khỏi gateway.

Với nhiều kết nối thử đồng thời, reconnect controller phải cấp **attempt token** và chỉ cài phiên của attempt vẫn được chọn. `attach` minh họa thay thế session đã được quyết định; không tự quản lý cuộc đua giữa các lần `Bootstrap.connect()`.

### 7.2. Pending request và timeout

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class ConnectionSession {
    private static final int MAX_PENDING = 128;
    private static final int MAX_BODY_BYTES = 4 * 1024;
    private static final long REQUEST_TIMEOUT_MS = 5_000;

    private final RequestGateway gateway;
    private final Channel channel;
    private final long epoch;

    // Chỉ được truy cập trên EventLoop của channel.
    private final Map<Long, Pending> pending = new HashMap<>();
    private long nextRequestId;
    private boolean closed;

    private static final class Pending {
        final CompletableFuture<String> result;
        final ScheduledFuture<?> timeout;

        Pending(CompletableFuture<String> result,
                ScheduledFuture<?> timeout) {
            this.result = result;
            this.timeout = timeout;
        }
    }

    ConnectionSession(RequestGateway gateway, Channel channel, long epoch) {
        this.gateway = gateway;
        this.channel = channel;
        this.epoch = epoch;
    }

    CompletableFuture<String> send(String payload) {
        CompletableFuture<String> result = new CompletableFuture<>();
        try {
            channel.eventLoop().execute(() -> beginSend(payload, result));
        } catch (RejectedExecutionException rejected) {
            result.completeExceptionally(rejected);
        }
        return result;
    }

    private void beginSend(
            String payload, CompletableFuture<String> result) {

        if (closed || !channel.isActive() || !gateway.isCurrent(this)) {
            result.completeExceptionally(
                new IOException("Connection is no longer current"));
            return;
        }
        if (payload == null || payload.indexOf('\n') >= 0
                || payload.indexOf('\r') >= 0
                || payload.getBytes(StandardCharsets.UTF_8).length
                        > MAX_BODY_BYTES) {
            result.completeExceptionally(
                new IllegalArgumentException("Invalid request payload"));
            return;
        }
        if (pending.size() >= MAX_PENDING || !channel.isWritable()) {
            result.completeExceptionally(
                new IOException("Too many pending requests"));
            return;
        }

        long id = ++nextRequestId;
        if (id <= 0) {
            // Không dùng lại ID trong cùng phiên nếu counter tràn.
            result.completeExceptionally(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        ScheduledFuture<?> timer = channel.eventLoop().schedule(
            () -> fail(id, new TimeoutException(
                "Request timed out, epoch=" + epoch + ", id=" + id)),
            REQUEST_TIMEOUT_MS, TimeUnit.MILLISECONDS
        );

        // Đăng ký trước khi write để response nhanh luôn có nơi ghép.
        pending.put(id, new Pending(result, timer));

        channel.writeAndFlush(id + "|" + payload + "\n")
            .addListener((ChannelFutureListener) f -> {
                if (!f.isSuccess()) {
                    fail(id, f.cause());
                }
            });
    }

    // Chỉ gọi trên EventLoop của đúng Channel sau decode.
    void onResponse(String wire) {
        if (closed || !gateway.isCurrent(this)) {
            return; // Response từ Channel đã bị thay thế.
        }

        int separator = wire.indexOf('|');
        if (separator <= 0) {
            channel.close(); // Lỗi framing/protocol.
            return;
        }

        final long id;
        try {
            id = Long.parseLong(wire.substring(0, separator));
        } catch (NumberFormatException invalidId) {
            channel.close();
            return;
        }

        Pending p = pending.remove(id);
        if (p == null) {
            // Response trễ, duplicate hoặc không biết request.
            // Chỉ tăng metric/sampled log; KHÔNG map sang phiên mới.
            return;
        }

        p.timeout.cancel(false);
        p.result.complete(wire.substring(separator + 1));
    }

    // Một request chỉ rời map một lần dù lỗi/timeout cùng xảy ra.
    private void fail(long id, Throwable cause) {
        Pending p = pending.remove(id);
        if (p == null) return;
        p.timeout.cancel(false);
        p.result.completeExceptionally(cause);
    }

    // Chỉ gọi trên EventLoop của đúng Channel.
    void onInactive(Throwable reason) {
        if (closed) return;
        closed = true;

        ArrayList<Pending> abandoned =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending p : abandoned) {
            p.timeout.cancel(false);
            p.result.completeExceptionally(reason);
        }
        gateway.onSessionClosed(this);
    }

    void retire() {
        try {
            channel.eventLoop().execute(() -> {
                onInactive(new IOException(
                    "Connection epoch " + epoch + " replaced"));
                channel.close();
            });
        } catch (RejectedExecutionException rejected) {
            channel.close();
            // Khi triển khai thật, bảo đảm shutdown cũng hoàn tất
            // tất cả promise bằng một cơ chế lifecycle có kiểm soát.
        }
    }
}
```

**Điểm chính của đoạn code:**

- Mỗi `ConnectionSession` có một `Map<Long, Pending>` riêng nên request ID có thể bắt đầu lại ở Channel mới mà không chồng pending map.
- `send` có thể được gọi từ thread ứng dụng bất kỳ; thao tác với map được đưa về EventLoop của Channel.
- Có giới hạn **128 request pending**, kiểm tra `channel.isWritable()`, giới hạn payload 4 KiB và timeout. `isWritable()` là tín hiệu điều tiết, **không phải hard cap** của toàn bộ outbound buffer.
- Timeout được đăng ký trước `writeAndFlush`; response, timeout, write failure và disconnect đều dùng thao tác remove để tránh complete hai lần.
- `onInactive()` xóa map, hủy timer và fail các request còn lại; code dùng `CompletableFuture` nên không giữ inbound `ByteBuf`.
- `retire()` đóng Channel cũ sau khi kết thúc pending. Callback đóng của Channel cũ chỉ `compareAndSet` session cũ; không xóa session mới.

**Giới hạn cần bổ sung khi đưa vào production:** timeout tổng theo nghiệp vụ, hủy request chủ động, giới hạn tổng payload/byte pending, xử lý `ScheduledFuture` khi executor shutdown, logging/metric, kiểm tra trạng thái TLS, policy khi caller gọi `CompletableFuture.cancel(...)` và giảm số callback nặng chạy trên EventLoop. Một caller cancel future không tự hủy xử lý ở server; ví dụ vẫn giữ entry cho tới timeout hoặc close.

### 7.3. Inbound handler gắn đúng phiên với đúng Channel

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.channels.ClosedChannelException;

final class ClientResponseHandler
        extends SimpleChannelInboundHandler<String> {

    private final RequestGateway gateway;
    private ConnectionSession session;

    ClientResponseHandler(RequestGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        // Ví dụ raw TCP: Channel active nghĩa là transport đã kết nối.
        session = gateway.attach(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String frame) {

        if (session == null) {
            ctx.close();
            return;
        }
        session.onResponse(frame);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (session != null) {
            session.onInactive(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }
}
```

Handler này **không được `@Sharable`**, vì giữ field `session` của từng Channel. Khi Channel A đóng, nó gọi `onInactive` của session A; Channel B có handler/session khác.

Với kết nối dùng TLS, `channelActive()` chỉ xác nhận TCP đã kết nối, **không bảo đảm TLS handshake thành công**. Thay việc `gateway.attach` ở `channelActive()` bằng thao tác sau khi `SslHandler.handshakeFuture()` hoàn tất thành công hoặc sau sự kiện handshake thành công của pipeline. Trường hợp mTLS/ALPN/ủy quyền kết nối còn cần các kiểm tra riêng trước khi nhận request.

### 7.4. Cấu hình framing trong pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class ClientInitializer extends ChannelInitializer<SocketChannel> {
    private final RequestGateway gateway;

    ClientInitializer(RequestGateway gateway) {
        this.gateway = gateway;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new ClientResponseHandler(gateway));
    }
}
```

`LineBasedFrameDecoder` giải quyết ranh giới message; TCP có thể chia một frame thành nhiều lần read hoặc gom nhiều frame trong một lần read. Không ghép response bằng số lần `channelRead()` hay gán “write số 1” với “read số 1”.

Ví dụ trên là **client TCP dạng dòng**, không phải pipeline WebSocket. Với WebSocket, thay codec/handler phù hợp (`WebSocketFrame`, fragmentation, Ping/Pong, Close), nhưng quy tắc correlation theo **phiên** vẫn không đổi.

## 8. Phản hồi của phiên cũ có thể “đến muộn” ở đâu?

Khi đã reconnect, có vài loại sự kiện cũ vẫn có thể hoàn tất:

1. Một inbound handler cũ đã decode response và đang trong callback trước khi đóng.
2. Một worker xử lý request của Channel A trả kết quả muộn, sau khi Gateway chọn Channel B.
3. Một callback `ChannelFuture` hoặc timer cũ chạy sau khi đã thay active session.
4. Một connect/handshake attempt cũ hoàn tất sau attempt mới.
5. Một event business từ session cũ được dispatch qua queue trung gian chưa được hủy.

**Cách xử lý:** gắn mọi task và callback với **session identity cụ thể**. Trước khi đụng vào current state hoặc gửi outbound, kiểm tra session vẫn là session được phép; callback cũ chỉ cleanup tài nguyên của chính nó hoặc trả kết quả “stale” vào metric.

### 8.1. Sơ đồ race điển hình

```mermaid
sequenceDiagram
    participant A as Channel A / epoch 3
    participant G as RequestGateway
    participant B as Channel B / epoch 4
    participant W as Business worker
    A->>W: request id=9
    A--xG: disconnect
    G->>B: chọn phiên mới epoch 4
    B->>G: request id=9 (mới)
    W-->>A: hoàn tất response id=9 (cũ)
    A-->>G: callback phiên cũ
    Note over G: Phải bỏ qua callback epoch 3
    B-->>G: response id=9 của epoch 4
    Note over G: Chỉ complete pending của epoch 4
```

Nếu response cũ đã tới handler của Channel cũ, sự cô lập map per-session cộng kiểm tra `gateway.isCurrent(this)` giúp bỏ qua. Nếu response được đưa qua một message bus chung, event phải mang **session identity tin cậy** do backend gắn, không chỉ có request ID.

### 8.2. Đừng “chuyển” response cũ vào Channel mới

Một lập trình viên có thể thấy request ID trùng và nghĩ nên chuyển response về phiên hiện tại. Điều đó chỉ đúng nếu **giao thức nghiệp vụ đã định nghĩa correlation ổn định qua reconnect** và có xác minh phù hợp. Đối với request ID local của từng Channel, đó là hành vi sai.

Một response từ kết nối cũ **không phải response của request mới** chỉ vì chúng có cùng số ID.

## 9. Phân biệt timeout, disconnect và cancel

| Sự kiện | Có nghĩa remote task đã dừng? | Cần làm gì? |
| --- | --- | --- |
| Pending request timeout | **Không** | Hoàn tất timeout, dọn timer/map, áp retry/status policy |
| Caller gọi `future.cancel(true)` | **Không** | Hủy chờ local, gửi cancel command nếu giao thức hỗ trợ |
| Channel đóng | **Không** | Fail pending, đóng tài nguyên transport, có thể truy vấn kết quả nghiệp vụ |
| `writeAndFlush()` thành công | **Không** chứng minh task đã chạy | Tiếp tục chờ ACK/result theo protocol |
| Response thành công theo hợp đồng | Phụ thuộc ý nghĩa response | Đối chiếu semantics “accepted”, “processed”, “committed” |
| Server hỗ trợ idempotency và status query | Có thể xác định/tra cứu | Dùng operation ID ổn định qua nhiều attempt |

Cần phân biệt **deadline của từng attempt** (ví dụ 5 giây) với **deadline tổng của yêu cầu nghiệp vụ** (ví dụ 30 giây cho toàn bộ reconnect/retry). Nếu mỗi lần retry lại cấp 30 giây không giới hạn số lần thử, thời gian treo thực tế có thể kéo dài vô hạn.

Khi request hết deadline, hãy kiểm tra xem response sau đó có được bỏ qua đúng cách; không để timer chưa hủy “đánh thức” một request ID đã được tái sử dụng.

## 10. Retry an toàn: idempotency là điều kiện nghiệp vụ

Netty chỉ xử lý transport. Quyết định có gửi lại request phải dựa trên **ngữ nghĩa thao tác**.

| Loại thao tác | Ví dụ | Chính sách sau disconnect |
| --- | --- | --- |
| Đọc dữ liệu không tạo side effect | Truy vấn trạng thái thiết bị | Có thể retry có giới hạn nếu policy cho phép |
| Cập nhật idempotent | `PUT` thiết lập trạng thái xác định | Có thể retry khi cùng điều kiện nghiệp vụ được giữ |
| Thay đổi trạng thái không idempotent | Chuyển tiền, tạo đơn, tăng counter | Không retry mù; dùng idempotency key và trạng thái giao dịch |
| Streaming có offset | Tiêu thụ sự kiện | Replay từ offset/checkpoint đã xác nhận |
| Fire-and-forget | Telemetry best-effort | Có thể chấp nhận drop; đo đạc theo SLA |

Ví dụ gửi thao tác tạo đơn:

```text
logicalOperationId = "order-c573"     // Ổn định qua retry

Attempt 1, epoch 20, requestId 6:
    create-order(operationId="order-c573", data=...)
    Kết nối mất trước khi nhận response.

Attempt 2, epoch 21, requestId 1:
    create-order(operationId="order-c573", data=...)
    Server tra dedup store, trả lại kết quả của cùng operation.
```

Server cần lưu kết quả/trạng thái theo idempotency key đủ bền vững và có thời hạn hợp lý; xác nhận quyền/tenant của người gọi; xử lý cạnh tranh đồng thời; và có quy tắc với cùng key nhưng payload khác. **Gửi cùng key từ client không tự tạo bảo đảm exactly-once** nếu phía server không hỗ trợ.

Nếu không có idempotency/status endpoint, khi mất response của thao tác tạo side effect, trạng thái đúng là **không xác định**, phải tra cứu/đối soát hoặc xử lý bằng quy trình nghiệp vụ trước khi retry.

## 11. Phía server: worker hoàn tất sau khi Channel cũ đóng

Vấn đề không chỉ xuất hiện ở client. Một Netty server có thể đưa request sang executor xử lý nghiệp vụ. Khi worker hoàn tất, client đã reconnect và có Channel mới.

Không được gửi kết quả bằng cách tra `currentChannelByUserId` rồi ghi vào kết nối mới nếu message response thuộc **transport request của Channel cũ** mà protocol chưa hỗ trợ chuyển phiên.

Ví dụ nguyên tắc:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;

void handleBusinessAsync(ChannelHandlerContext ctx,
                         RequestContext request,
                         BusinessExecutor business) {

    Channel origin = ctx.channel();
    ConnectionState sessionAtReceive = request.connectionState();

    business.execute(() -> {
        // Worker chỉ tính toán, không sửa state của Channel.
        BusinessResult outcome = process(request);

        origin.eventLoop().execute(() -> {
            ConnectionState stillAttached =
                origin.attr(ConnectionState.KEY).get();

            if (!origin.isActive()
                    || stillAttached != sessionAtReceive) {
                // Kết quả này thuộc phiên cũ: dọn và ghi metric.
                return;
            }

            // Chỉ tạo outbound frame sau khi xác minh owner.
            origin.writeAndFlush(
                encodeResponse(request.requestId(), outcome));
        });
    });
}
```

Các class `RequestContext`, `ConnectionState`, `BusinessExecutor` và `BusinessResult` là thành phần ứng dụng minh họa. Bản production phải giới hạn executor queue và in-flight tasks, timeout/cancellation, xử lý task scheduler từ chối, lỗi nghiệp vụ và kết quả bất đồng bộ khi Channel đóng.

Quan trọng hơn, **không bỏ kết quả nghiệp vụ đã commit** chỉ vì không còn Channel để gửi. Kết quả side effect phải nằm trong hệ thống nghiệp vụ đáng tin cậy và được truy vấn/replay bằng operation ID, nếu yêu cầu sản phẩm cần phục hồi qua reconnect.

## 12. ByteBuf và quản lý tài nguyên khi có callback muộn

Với `SimpleChannelInboundHandler<ByteBuf>` hoặc handler nhận `WebSocketFrame`, inbound message thường có reference counting. Khi task được offload ra khỏi callback:

- `retain()` hoặc tạo bản sao trước khi callback kết thúc nếu dữ liệu cần sống lâu hơn.
- Release một lần trong mọi đường hoàn tất: thành công, lỗi, timeout, cancel, stale epoch, shutdown.
- Không giữ reference tới `ChannelHandlerContext`/Channel cũ trong queue vô hạn.
- Nếu tạo outbound `ByteBuf`/frame rồi quyết định không gửi vì Channel đã đóng, phải release chính đối tượng đó; đơn giản hơn là **kiểm tra epoch và trạng thái Channel trước khi tạo frame**.
- Nếu đã giao ownership cho Netty bằng `write()`, không release lần hai.

Ví dụ loại bỏ frame lỗi thời đã được tạo trước:

```java
import io.netty.buffer.ByteBuf;
import io.netty.util.ReferenceCountUtil;

void dropStalePayload(ByteBuf payload) {
    try {
        // Không dùng payload nếu epoch/Channel không còn hợp lệ.
        recordStaleDrop();
    } finally {
        ReferenceCountUtil.release(payload);
    }
}
```

Đây là một ví dụ ownership ngắn. Không cố “tận dụng” `ByteBuf` của phiên cũ cho Channel mới mà không có hợp đồng giao thức, giới hạn tài nguyên và chiến lược reference counting rõ ràng.

### 12.1. Chú ý listener và CompletableFuture

`CompletableFuture.complete(...)` có thể chạy các callback non-async phụ thuộc **ngay trên thread gọi complete**, ở ví dụ là EventLoop. Vì vậy code người gọi cần dùng callback nhẹ hoặc `thenApplyAsync/whenCompleteAsync` với executor hữu hạn cho nghiệp vụ chậm. Không `join()`/`get()` blocking trên EventLoop.

`ChannelFutureListener` cũng không được làm I/O blocking hoặc xử lý CPU dài; chỉ cập nhật state/metric ngắn và bàn giao việc khác sang executor phù hợp.

## 13. Giới hạn pending và bảo vệ backpressure

Request pending giữ promise, timer, metadata và đôi khi cả payload. Nếu mất kết nối hoặc server không trả response, không giới hạn pending sẽ gây rò tài nguyên.

Các giới hạn nên có:

| Hạng mục | Chính sách |
| --- | --- |
| Số pending theo Channel | Hạn mức rõ ràng, ví dụ 128 |
| Tổng số pending trên node | Hạn mức bổ sung để nhiều Channel không làm hết RAM |
| Kích thước request/response | Giới hạn theo **byte**, kiểm tra ở decoder |
| Deadline | Timeout cho mỗi attempt và toàn yêu cầu |
| Queue reconnect/retry | Bounded, có backoff/jitter và số lần thử tối đa |
| Outbound pressure | Tôn trọng `isWritable()` và `WriteBufferWaterMark` |
| Worker pool | Bounded executor, không gọi blocking trong EventLoop |
| Metrics | Pending count, oldest age, stale responses, failed writes, reconnects |

`setAutoRead(false)` điều tiết inbound; nó không giải quyết outbound pending của request đang gửi. `Channel.isWritable() == false` không có nghĩa Netty sẽ tự từ chối `write()`; application cần tự chặn nhận thêm request.

Khi reconnect liên tục, không tạo vô hạn pending futures và task đợi kết nối. Thiết kế gateway **fail fast** khi không có phiên active hoặc sử dụng hàng đợi offline hữu hạn với deadline/semantics rõ ràng.

## 14. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra logic pending, handler và close lifecycle mà không cần mở socket. Vì ví dụ dùng `Channel.eventLoop().execute` và timeout scheduled, test cần chạy pending tasks/scheduled tasks theo khả năng của EmbeddedChannel và dùng cách điều khiển thời gian có tính xác định.

### 14.1. Ma trận kiểm thử quan trọng

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Send và response đúng request ID | Promise được complete một lần; timer bị hủy |
| Response nhanh trước khi write listener được quan sát | Pending đã đăng ký trước write, không mất response |
| Hai response đến sai thứ tự | Ghép đúng theo request ID |
| Response không có pending | Bỏ qua và đo stale/unknown response |
| Timeout rồi response mới đến | Future vẫn timeout; không complete lại |
| Disconnect khi có nhiều pending | Tất cả future của session cũ lỗi; map/timer được dọn |
| Reconnect, request ID mới bằng ID cũ | Response của Channel cũ không complete request mới |
| Callback close của A đến sau khi B active | `compareAndSet(A, null)` không xóa B |
| Attempt kết nối cũ hoàn tất muộn | Không chiếm lại vai trò active của attempt mới |
| `writeAndFlush()` báo lỗi | Pending được fail, không giữ timer |
| 129 request với giới hạn 128 | Request vượt hạn bị từ chối, không giữ queue vô hạn |
| Client cancel future | Chính sách local cleanup và remote cancellation rõ |
| Worker hoàn tất sau khi client disconnect | Không gửi vào Channel mới, không giữ `ByteBuf` |
| TLS handshake thất bại | Session chưa được kích hoạt để gửi request |
| Nhiều Channel chung EventLoop | Pending map không bị trộn |
| Server thực thi thao tác nhưng response mất | Retry có idempotency key không nhân đôi side effect |

### 14.2. Trình tự thử nghiệm mô phỏng reconnect

```text
1. Tạo EmbeddedChannel A và cài response handler với gateway.
2. Gửi request id=1 qua A, giữ future F_A đang chờ.
3. Tạo EmbeddedChannel B và cài cùng gateway.
4. Gateway chọn B: A bị retire, F_A phải lỗi theo policy.
5. Gửi request mới qua B, cũng có id=1, giữ F_B.
6. Tiêm "1|old-result" vào Channel A.
7. Xác nhận F_B vẫn chưa complete.
8. Tiêm "1|new-result" vào Channel B.
9. Xác nhận F_B = new-result; không có pending/timer còn giữ.
10. Đóng cả A/B bằng finishAndReleaseAll(), dọn các task còn lại.
```

Thực tế khi retire đóng A, `EmbeddedChannel.writeInbound` vào Channel đã đóng có thể không còn hoạt động theo kỳ vọng. Để kiểm tra **callback stale** một cách xác định, có thể gọi phương thức xử lý response của session cũ trong mô hình test, hoặc đưa callback đã capture trước khi đóng và giải phóng nó sau khi B active. Mục tiêu test là chứng minh **session identity guard**, không phụ thuộc việc có thể gửi một frame mới qua TCP socket đã đóng.

### 14.3. Integration test cần thêm

Ngoài unit test, tạo kết nối TCP/TLS thật và mô phỏng các điều kiện:

- Rút mạng giữa lúc server đã xử lý nhưng client chưa nhận response.
- Server xử lý rất chậm, client timeout rồi reconnect.
- Client gửi burst nhiều request, phần lớn đang pending.
- TLS handshake thất bại hoặc certificate không hợp lệ.
- Server reset TCP đột ngột, không có graceful close.
- Mất gói và RTT lớn, reconnection backoff/jitter.
- Kết nối cũ ngắt đúng lúc kết nối mới được chọn.

Theo dõi cả kết quả nghiệp vụ ở server để xác minh retry không vô tình thực thi side effect hai lần.

## 15. Metric và logging phục vụ điều tra

| Metric | Điều cần biết |
| --- | --- |
| `active_connection_epoch` theo client logical group | Phiên nào đang active (giữ cardinality hợp lý) |
| `pending_requests` theo phiên / phân phối | Có request nào bị kẹt không |
| `pending_request_age_ms` p95/p99 | Độ trễ đang chờ |
| `request_timeout_total` | Tần suất request quá deadline |
| `pending_failed_disconnect_total` | Số request bị fail khi mất kết nối |
| `stale_response_total` | Response từ phiên không còn active |
| `unknown_response_id_total` | Response không có pending hợp lệ |
| `write_failure_total` | Lỗi outbound |
| `reconnect_attempt_total`, `reconnect_success_total` | Chất lượng reconnect |
| `idempotency_hit_total` trên server | Retry trùng đã được deduplicate |
| `eventloop_lag_ms`, direct memory, heap | Tải và nguy cơ tài nguyên |

Log cần có correlation: `connectionEpoch`, `channelId` (chỉ trong log/tracing thích hợp), `requestId`, `operationId` và nguyên nhân kết thúc. Không đưa token, khóa riêng, thông tin thanh toán nhạy cảm hoặc nội dung payload bí mật vào log.

Cẩn trọng: gắn mọi `connectionEpoch`/`requestId` làm **metric label** có thể gây cardinality cao. Dùng metric tổng hợp; giữ ID chi tiết trong log/tracing có kiểm soát.

## 16. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Một pending map toàn cục chỉ keyed request ID | Response cũ hoàn tất request mới | Map theo session hoặc key `(epoch, id)` |
| Reconnect nhưng giữ nguyên pending map cũ | Lẫn trạng thái và timer | Fail/dọn phiên cũ, ứng dụng quyết định retry |
| Dùng `ThreadLocal` cho pending session | Nhiều Channel có thể dùng cùng EventLoop | Dùng session theo Channel hoặc `Channel.attr` |
| Có write future thành công nên khẳng định đã xử lý | Nhầm transport với commit nghiệp vụ | Cần ACK/result/status endpoint |
| Tự retry thao tác không idempotent | Có thể tạo đơn/chuyển tiền hai lần | Idempotency key và dedup server |
| Callback cũ gọi `active.set(null)` | Xóa nhầm session mới | Dùng `compareAndSet(old, null)` |
| Response parse theo thứ tự arrival | Sai khi nhiều request in-flight | Correlation theo ID và phiên |
| Không hủy timer khi response hoàn tất | Timeout muộn và giữ reference | Remove pending, cancel timer |
| `CompletableFuture.complete` nhiều nơi không đồng bộ lifecycle | Race/cleanup không nhất quán | Chỉ mutate map trên EventLoop và remove-once |
| Không giới hạn số pending hoặc offline queue | Hết RAM trong outage | Quota và deadline rõ ràng |
| Callback business cũ ghi vào Channel mới theo userId | Response sai phiên | Kiểm tra owner/epoch trước write |
| Đưa `ByteBuf` qua worker mà không retain/copy | Use-after-release | Ownership rõ và release đúng |
| Chặn EventLoop để đợi reconnect | Giảm tiến độ mọi Channel | `Bootstrap.connect` async, không `sync()` trong handler |
| Cài session trước khi TLS handshake xong | Gửi dữ liệu ứng dụng trên phiên chưa xác thực | Attach sau handshake thành công |

## 17. Quy trình áp dụng trong hệ thống thật

1. **Xác định semantics:** response xác nhận điều gì; có idempotency key, status query hoặc replay offset không.
2. **Thiết kế correlation:** request ID, connection epoch và phạm vi unique; phân biệt operation ID xuyên reconnect.
3. **Cô lập state:** mỗi Channel một session và pending map; các callback chỉ cập nhật đúng owner.
4. **Giới hạn tài nguyên:** max pending count/bytes, request deadline, executor và offline/retry queue.
5. **Xử lý kết thúc:** success, lỗi business, timeout, write failure, close và retire đều dọn timer/map/promise.
6. **Phục hồi:** reconnect async với backoff/jitter, chọn attempt mới nhất, attach khi handshake đã hoàn tất.
7. **Retry có điều kiện:** đánh giá trạng thái nghiệp vụ không xác định; retry chỉ khi có bảo đảm cần thiết.
8. **Kiểm thử race:** trả lời trễ, request ID tái sử dụng, callback cũ sau reconnect, ngắt mạng và duplicate.
9. **Quan sát vận hành:** theo dõi pending lâu, stale response, retry storm, write failure và side effect bị nhân đôi.

## 18. Câu hỏi tự kiểm tra

1. Vì sao `writeAndFlush()` thành công không chứng minh server đã commit request?
2. Khi Channel A và B đều có `requestId=1`, bạn dùng thông tin nào để tránh phản hồi A hoàn tất future của B?
3. Vì sao callback đóng Channel cũ nên gọi `compareAndSet(oldSession, null)`?
4. Khi một request timeout, có thể khẳng định server không xử lý request đó không?
5. Khi gửi lại thao tác tạo đơn, `requestId` mới và `idempotencyKey` cũ khác nhau thế nào?
6. Vì sao pending map nên được cập nhật trên EventLoop của Channel?
7. Sau `channelInactive()`, phải xử lý các timer và promise đang chờ ra sao?
8. Điều gì xảy ra nếu một connect attempt cũ hoàn thành sau attempt mới?
9. `CompletableFuture.cancel(true)` có tự gửi lệnh cancel tới server không?
10. Tại sao không nên dời result của worker thuộc Channel A sang Channel B chỉ bằng cách tra user ID?
11. Khi nào cần `retain()` hoặc copy `ByteBuf` trong callback nghiệp vụ bất đồng bộ?
12. Bạn sẽ dùng kiểm thử nào để tái hiện lỗi response đến muộn sau reconnect?

## 19. Tài liệu tham khảo

- **Netty 4.1 API:** `Channel`, `ChannelFuture`, `ChannelFutureListener`, `ChannelInboundHandler.channelInactive`, `EventLoop`, `Channel.attr`.
- **Netty 4.1 API:** `Bootstrap.connect`, `SslHandler.handshakeFuture`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `EmbeddedChannel`.
- **Java SE:** `CompletableFuture`, `ScheduledFuture`, `AtomicReference.compareAndSet`, `TimeoutException`, `RejectedExecutionException`.
- **Giao thức ứng dụng:** nguyên tắc correlation ID, idempotency key, deduplication, deadline và replay khi xử lý request qua các kết nối không ổn định.

> **Ghi nhớ:** Khi kết nối mất, những request đang chờ có **kết quả chưa chắc chắn**, còn các callback của phiên cũ vẫn có thể đến muộn. Cô lập pending theo Channel/epoch, kết thúc promise đúng một lần, bỏ response stale và để **nghiệp vụ** quyết định retry/replay theo idempotency thay vì dựa vào trạng thái TCP.
