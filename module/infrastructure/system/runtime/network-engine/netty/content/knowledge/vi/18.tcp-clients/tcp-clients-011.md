# Phân biệt kết nối khỏe với kết nối đáp ứng được giao thức

Trong một TCP client viết bằng Netty, `Channel.isActive() == true` là một tín hiệu tốt nhưng **không đủ để kết luận server ứng dụng đang đáp ứng yêu cầu**. Socket có thể vẫn mở trong khi peer bị kẹt ở một handler, backend đã hết kết nối, TLS hoặc handshake ứng dụng chưa hoàn tất, hoặc một request đã gửi nhưng không có response. Ngược lại, một lần không thấy `PONG` có thể do mạng chậm, EventLoop bị nghẽn, hàng đợi outbound đầy, hoặc server không xử lý được chứ không nhất thiết là máy chủ đã chết.

Bài này phân biệt ba câu hỏi:

- **Kết nối còn tồn tại không?** — trạng thái TCP/Channel, lỗi đọc/ghi, FIN/RST và tín hiệu của transport.
- **Peer có phản hồi theo giao thức không?** — nhận đúng `READY`, `PONG` hoặc message hợp lệ theo một deadline ứng dụng.
- **Dịch vụ có thực hiện nghiệp vụ không?** — request thật đạt SLA, backend trả kết quả đúng và có thể xác minh theo semantics ứng dụng.

Chủ đề thuộc chương **TCP client** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Module học xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec, transport TCP/UDP; quản lý ByteBuf/reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và không chặn EventLoop. Bài tập trung vào **phân biệt kết nối khỏe với kết nối đáp ứng được giao thức**, thay vì chỉ dựa vào một cờ boolean `connected`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Channel.isOpen()`, `isActive()`, `isRegistered()` và `isWritable()`.
2. Giải thích vì sao TCP keepalive, TCP ACK và write future thành công không phải application-level health check.
3. Phân tách transport connectivity, TLS handshake, application readiness, protocol responsiveness và business responsiveness.
4. Thiết kế heartbeat `PING <id>` / `PONG <id>` với correlation ID, deadline và kiểm tra response đúng request.
5. Tính thời gian phản hồi bằng `System.nanoTime()` và hiểu giới hạn của phép đo RTT.
6. Lập lịch heartbeat bằng `EventLoop.schedule(...)`, không dùng `Thread.sleep()` trên EventLoop.
7. Chọn hành vi khi heartbeat quá hạn: `SUSPECT`/`UNRESPONSIVE`, đóng Channel, reconnect có giới hạn và fail pending requests.
8. Phân biệt liveness heartbeat với validation end-to-end của nghiệp vụ/health endpoint.
9. Thiết kế các ngưỡng timeout phù hợp khi EventLoop bị nghẽn, client/peer có backpressure hoặc mạng nhiều jitter.
10. Kiểm thử handshake, PONG đúng/sai sequence, timeout và cleanup bằng `EmbeddedChannel`.
11. Hiểu rõ giới hạn của heartbeat, TCP keepalive và ứng dụng TLS trong hệ thống production.

**Kiến thức nền:** `Bootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ChannelHandler`, TCP framing, `ChannelFuture` và reference counting. Code minh họa Netty 4.x, Java 11+ và JUnit 5.

## 2. Bốn mức “kết nối khỏe” cần tách bạch

Một ứng dụng có thể nhìn thấy những tín hiệu sau, nhưng chúng không tương đương:

| Cấp độ | Quan sát được | Kết luận hợp lệ | Chưa thể kết luận |
| --- | --- | --- | --- |
| **Transport tồn tại** | `channel.isOpen()`, `isActive()` | Channel/socket hiện ở trạng thái Netty nhận biết | Peer application còn xử lý |
| **Transport có thể ghi** | `channel.isWritable()` | Outbound buffer trong trạng thái writable theo watermarks | Peer đã nhận/đọc request |
| **Secure session sẵn sàng** | `SslHandler.handshakeFuture()` thành công | TLS handshake đã hoàn tất theo xác minh/cấu hình | Business backend đang khỏe |
| **Application protocol đáp ứng** | `READY` hợp lệ, `PONG(id)` đúng hạn | Peer có thể xử lý ít nhất đường protocol đó | Mọi chức năng nghiệp vụ đều đáp ứng |
| **Business operation đáp ứng** | Response đúng request/correlation ID trong SLA | Luồng nghiệp vụ kiểm tra đã hoàn thành | Mọi request tương lai sẽ thành công |

Một phép kiểm tra chỉ cho phép khẳng định **mức mà nó trực tiếp quan sát**. Ví dụ, `PONG` trả nhanh chứng minh server xử lý được heartbeat ở thời điểm đó, không chứng minh database/queue bên dưới vẫn khả dụng.

### 2.1. Sơ đồ từ kết nối tới nghiệp vụ

~~~mermaid
flowchart LR
    TCP["TCP connect thành công"] --> TLS["TLS handshake<br/>nếu dùng"]
    TLS --> Ready["Application READY"]
    Ready --> Probe["PING id → PONG id"]
    Probe --> Business["Request nghiệp vụ → response"]
    TCP -. "chưa chứng minh" .-> Business
~~~

Mỗi mũi tên bổ sung một điều kiện. Nếu protocol không dùng TLS hoặc `READY`, những bước đó có thể không cần; không tự đặt handshake mà server không hỗ trợ.

## 3. Ý nghĩa của isOpen, isActive, isRegistered, isWritable

`Channel` có nhiều thuộc tính khác nhau:

~~~java
Channel channel = ...;

boolean open = channel.isOpen();
boolean active = channel.isActive();
boolean registered = channel.isRegistered();
boolean writable = channel.isWritable();
~~~

| API | Ý nghĩa chính | Ngộ nhận phổ biến |
| --- | --- | --- |
| `isOpen()` | Channel chưa bị đóng | “Server vẫn sống” |
| `isActive()` | Channel đang active theo transport implementation | “Server đã nhận và xử lý request” |
| `isRegistered()` | Channel đã gắn với một EventLoop | “TCP đã connect” |
| `isWritable()` | Netty đang cho phép tăng ghi theo outbound buffering thresholds | “Peer đang đọc nhanh” |
| `closeFuture()` | Future hoàn tất khi Channel đóng | “Ứng dụng đã xử lý xong mọi request” |

Các API phản ánh **trạng thái local mà Netty biết**. Chúng không tự sinh một request/response qua peer, và không thay thế application deadline.

### 3.1. Half-open connection

Một client có thể giữ socket ở trạng thái local `ESTABLISHED`/`active` dù peer đã mất điện hoặc một thiết bị mạng trung gian làm đứt đường truyền nhưng chưa gửi FIN/RST. Cho tới khi hệ thống thử đọc/ghi và transport phát hiện lỗi/timeout, client có thể chưa biết.

~~~text
Client Netty                 Network                    Server
  isActive=true               X mất đường truyền          bị tắt
  no FIN/RST received          X
  write() queued               X
  |                            X
  +-- timeout/keepalive/probe --> eventually detects failure
~~~

Gửi một `PING` có deadline ứng dụng là một cách **phát hiện không có phản hồi**. Nó không xác định chắc chắn peer đã chết; network partition, backpressure hoặc EventLoop starvation cũng tạo triệu chứng tương tự.

## 4. TCP keepalive, TCP ACK và ứng dụng heartbeat

**TCP keepalive** và **heartbeat của giao thức ứng dụng** giải các bài toán khác nhau.

| Cơ chế | Lớp | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| TCP keepalive | OS/transport | Phát hiện một số dead peer/idle path | Chu kỳ OS thường dài/cần tuning, không hỏi application |
| TCP ACK | TCP transport | Xác nhận bytes TCP đã được nhận ở tầng TCP theo semantics TCP | Không chứng minh server handler đã xử lý |
| `ChannelFuture` của write | Netty local write | Cho biết operation được xử lý/xong theo hợp đồng Netty | Không phải ACK hoặc RPC response |
| `IdleStateHandler` | Netty I/O activity | Phát hiện khoảng thời gian không đọc/ghi | Bytes bất kỳ có thể reset idle; không kiểm tra semantic |
| `PING(id)/PONG(id)` | Application protocol | Kiểm tra peer xử lý một loại message và đối chiếu ID | Không bao phủ mọi backend/đường nghiệp vụ |
| Request tổng hợp/health endpoint | Nghiệp vụ | Kiểm tra đường đi cụ thể từ client tới service dependency | Đắt hơn, có thể gây tải/side effect nếu thiết kế sai |

### 4.1. Cấu hình TCP keepalive

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_KEEPALIVE, true);
~~~

`SO_KEEPALIVE` bật cơ chế keepalive của OS; các ngưỡng cụ thể tùy OS và transport. **Đây không phải deadline 5 giây cho request**. Không dựa vào TCP keepalive mặc định để phát hiện một service bận hoặc handler bị kẹt.

### 4.2. Ghi thành công không đồng nghĩa peer đã xử lý

~~~java
channel.writeAndFlush(request)
    .addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // Write hoàn tất theo hợp đồng local của Netty.
            // Chưa có business response/ACK từ peer.
        } else {
            // Xử lý lỗi write.
        }
    });
~~~

Với TCP, dữ liệu có thể nằm trong socket send buffers hoặc đang vận chuyển dù write future hoàn tất. Muốn chứng minh peer đã xử lý request, cần **message phản hồi với correlation ID**, và nếu có side effect, cần semantics commit/ACK ở tầng ứng dụng.

## 5. TLS handshake và application readiness

Khi TLS được bật, TCP connect có thể thành công trong khi TLS handshake còn đang diễn ra. Ngay cả sau TLS, peer có thể yêu cầu version negotiation hoặc authentication.

~~~text
CONNECTING
   |
   v
TCP_CONNECTED
   |
   v
TLS_HANDSHAKING    (nếu dùng TLS)
   |
   v
WAIT_APP_READY     (gửi HELLO, đợi READY)
   |
   v
APP_READY
   |
   v
PROBE_PENDING      (gửi PING id, đợi PONG id)
   |
   +--> PONG hợp lệ: APP_READY
   |
   +--> deadline/error: UNRESPONSIVE -> close
~~~

**TLS certificate/hostname validation:** TLS handshake thành công chỉ có ý nghĩa bảo mật khi client dùng trust store/chứng chỉ và xác minh danh tính máy chủ theo đúng yêu cầu. Không dùng trust-all hay bỏ hostname verification trong production để tránh lỗi cấu hình. Việc server có certificate hợp lệ cũng **không chứng minh ứng dụng đã READY**.

### 5.1. Readiness future không phải health metric liên tục

Một `CompletableFuture<Void> applicationReady` hoàn tất sau `READY` chỉ nói rằng *đã đạt readiness tại thời điểm đó*. Channel có thể mất phản hồi về sau, trong khi future vẫn completed. Với connection pool hoặc long-lived client cần thêm trạng thái **liveness/last successful probe**, request deadlines và health snapshots theo thời gian.

## 6. Protocol minh họa: HELLO, READY, PING và PONG

Ta định nghĩa một protocol dòng UTF-8 trên TCP (frame kết thúc `\r\n`):

~~~text
Client → Server: HELLO 1\r\n
Server → Client: READY\r\n

Client → Server: PING 1\r\n
Server → Client: PONG 1\r\n

Client → Server: PING 2\r\n
Server → Client: PONG 2\r\n
~~~

Ràng buộc:

1. Chỉ gửi `PING` sau khi nhận `READY` hợp lệ.
2. Mỗi Channel tối đa có **một probe chưa có phản hồi** trong demo.
3. `id` là số tăng dần trong lifetime của Channel, dùng để đối chiếu response; không phải credential.
4. `PONG id` chỉ hợp lệ với probe đang chờ mang cùng `id`.
5. PONG đến muộn, lặp hoặc không có probe không được tính thành bằng chứng health mới.
6. Khi quá hạn, handler đánh dấu không phản hồi, fail future phù hợp và đóng Channel.
7. Giới hạn chiều dài một line và timeout cho handshake/probe; không giữ bộ đệm vô hạn.
8. Mỗi Channel mới có state/sequence mới; không trộn PONG của connection cũ.

### 6.1. Kiểm tra correlation ID

Không nên chấp nhận mọi dòng bắt đầu bằng `PONG`:

~~~text
Outstanding PING 42
Received PONG 41  -> stale response, KHÔNG reset deadline của PING 42
Received PONG 999 -> không khớp, KHÔNG coi là healthy
Received PONG 42  -> probe đúng, có thể cập nhật lastSuccess
~~~

Một `PONG` không khớp được drop và ghi metric có giới hạn trong demo; protocol production có thể chọn đóng Channel nếu coi response sai sequence là vi phạm nghiêm trọng.

## 7. State machine và timeout của heartbeat

Đặt các phase:

| Phase | Điều kiện | Hành động |
| --- | --- | --- |
| `WAIT_READY` | Đã connect, đang thương lượng | Gửi HELLO và chờ READY có timeout |
| `READY` | Nhận READY hoặc PONG đúng trong phase trước | Cho phép request/probe theo policy |
| `PROBING` | Đã gửi PING với ID cụ thể | Đợi PONG đúng ID, không gửi probe thứ hai |
| `UNRESPONSIVE` | READY timeout, PONG timeout hoặc protocol error | Complete failures, close Channel |
| `CLOSED` | Channel inactive | Cancel timers, cleanup |

~~~mermaid
stateDiagram-v2
    [*] --> WAIT_READY
    WAIT_READY --> READY: READY validated
    WAIT_READY --> UNRESPONSIVE: timeout / wrong message
    READY --> PROBING: send PING id
    PROBING --> READY: PONG matching id
    PROBING --> UNRESPONSIVE: timeout / write failure
    READY --> CLOSED: connection lost
    PROBING --> CLOSED: connection lost
    UNRESPONSIVE --> CLOSED: close / inactive
    WAIT_READY --> CLOSED: connection lost
~~~

### 7.1. Tính RTT bằng đồng hồ monotonic

~~~java
long sentAtNanos = System.nanoTime();
// ... sau khi nhận PONG đúng ID:
long elapsedNanos = System.nanoTime() - sentAtNanos;
double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

`System.nanoTime()` phù hợp để đo *elapsed time*, không phải timestamp log. Phải rõ mốc bắt đầu: nếu đo từ lúc **enqueue write**, giá trị gồm queueing time, transport, xử lý ở server và chiều về; nó **không phải pure network RTT**.

### 7.2. Một timeout không chỉ có một nguyên nhân

Không nhận PONG đúng hạn có thể do:

- Peer/service không hoạt động.
- TLS/application handshake chưa sẵn sàng.
- Network partition/jitter.
- Write bị giữ ở outbound queue do Channel không writable.
- Server EventLoop bị block.
- Client EventLoop bị block và xử lý PONG muộn.
- Frame decoder sai hoặc message không khớp ID.
- Server chủ động rate-limit heartbeat.

Vì vậy nên ghi lý do `NO_PONG_WITHIN_DEADLINE` thay vì log chắc chắn “server dead”. Đó là **quan sát thiếu phản hồi trong ngân sách**, không phải chẩn đoán gốc rễ.

## 8. Cấu hình pipeline TCP client

Sử dụng `LineBasedFrameDecoder` để TCP split/coalesce không làm mất ranh giới:

~~~java
ch.pipeline()
    .addLast("line",
        new LineBasedFrameDecoder(128, true, true))
    .addLast("decode",
        new StringDecoder(StandardCharsets.US_ASCII))
    .addLast("encode",
        new StringEncoder(StandardCharsets.US_ASCII))
    .addLast("health",
        new ProtocolHealthHandler(
            Duration.ofSeconds(3),  // READY timeout
            Duration.ofSeconds(5),  // probe interval
            Duration.ofSeconds(2)   // PONG deadline
        ));
~~~

Inbound qua frame decoder → StringDecoder → health handler. Outbound từ health handler đi ngược về StringEncoder → socket. Nếu đặt StringEncoder **sau** health handler, `ctx.writeAndFlush("PING 1\r\n")` sẽ không đi qua encoder đó.

Với TLS, đặt `SslHandler` ở đầu inbound pipeline, trước framing, và chờ `handshakeFuture()` thành công rồi mới gửi `HELLO`.

## 9. Code hoàn chỉnh: ProtocolHealthHandler

Handler dưới đây minh họa client kiểm tra responsiveness theo protocol. Đây là demo một connection, một probe tại một thời điểm. Dữ liệu tới handler là String **đã được framing** bởi pipeline.

### 9.1. ProtocolHealthHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ProtocolHealthHandler
        extends SimpleChannelInboundHandler<String> {

    public enum State {
        WAIT_READY, READY, PROBING, UNRESPONSIVE, CLOSED
    }

    private final long readyTimeoutMs;
    private final long probeIntervalMs;
    private final long pongTimeoutMs;
    private final CompletableFuture<Void> readyFuture =
        new CompletableFuture<>();

    // Mọi state mutable dưới đây chỉ truy cập trên EventLoop.
    private State state = State.WAIT_READY;
    private boolean helloQueued;
    private long nextProbeId;
    private long awaitingId = -1;
    private long sentAtNanos;
    private long lastGoodAtNanos = -1;
    private long lastRttNanos = -1;
    private String lastFailureReason;

    private ScheduledFuture<?> readyTimer;
    private ScheduledFuture<?> nextProbeTimer;
    private ScheduledFuture<?> pongTimer;

    public ProtocolHealthHandler(
            Duration readyTimeout,
            Duration probeInterval,
            Duration pongTimeout) {

        this.readyTimeoutMs = positiveMillis(
            readyTimeout, "readyTimeout");
        this.probeIntervalMs = positiveMillis(
            probeInterval, "probeInterval");
        this.pongTimeoutMs = positiveMillis(
            pongTimeout, "pongTimeout");
    }

    private static long positiveMillis(
            Duration value, String name) {
        if (value == null || value.isNegative() || value.isZero()
                || value.toMillis() == 0) {
            throw new IllegalArgumentException(name + " must be > 0ms");
        }
        return value.toMillis();
    }

    public CompletableFuture<Void> readyFuture() {
        return readyFuture;
    }

    // Dùng getters này trên EventLoop hoặc trong unit test đồng bộ.
    State state() {
        return state;
    }

    long lastRttNanos() {
        return lastRttNanos;
    }

    String lastFailureReason() {
        return lastFailureReason;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SslHandler ssl = ctx.pipeline().get(SslHandler.class);

        if (ssl == null) {
            sendHello(ctx);
        } else {
            ssl.handshakeFuture().addListener(future -> {
                Runnable afterHandshake = () -> {
                    if (!future.isSuccess()) {
                        fail(ctx, "TLS_HANDSHAKE_FAILED", future.cause());
                    } else {
                        sendHello(ctx);
                    }
                };

                if (ctx.executor().inEventLoop()) {
                    afterHandshake.run();
                } else {
                    ctx.executor().execute(afterHandshake);
                }
            });
        }

        ctx.fireChannelActive();
    }

    private void sendHello(ChannelHandlerContext ctx) {
        if (helloQueued || state != State.WAIT_READY
                || !ctx.channel().isActive()) {
            return;
        }

        helloQueued = true;
        readyTimer = ctx.executor().schedule(
            () -> {
                if (state == State.WAIT_READY) {
                    fail(ctx, "READY_TIMEOUT",
                        new IOException("No READY within deadline"));
                }
            },
            readyTimeoutMs, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush("HELLO 1\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, "HELLO_WRITE_FAILED", future.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (state == State.WAIT_READY) {
            if (!"READY".equals(line)) {
                fail(ctx, "UNEXPECTED_GREETING",
                    new IOException("Expected READY"));
                return;
            }

            cancel(readyTimer);
            readyTimer = null;

            lastGoodAtNanos = System.nanoTime();
            state = State.READY;
            readyFuture.complete(null);
            scheduleNextProbe(ctx);
            return;
        }

        if (line.startsWith("PONG ")) {
            final long receivedId;
            try {
                receivedId = Long.parseLong(line.substring(5));
            } catch (NumberFormatException malformed) {
                fail(ctx, "MALFORMED_PONG", malformed);
                return;
            }

            // Unsolicited hoặc stale PONG không chứng minh
            // outstanding probe đã thành công.
            if (state != State.PROBING
                    || receivedId != awaitingId) {
                // Production: tăng metric stale_or_unsolicited_pong.
                return;
            }

            cancel(pongTimer);
            pongTimer = null;

            lastRttNanos = System.nanoTime() - sentAtNanos;
            lastGoodAtNanos = System.nanoTime();
            awaitingId = -1;

            state = State.READY;
            scheduleNextProbe(ctx);
            return;
        }

        // Demo chỉ nhận READY và PONG theo phase.
        fail(ctx, "UNEXPECTED_PROTOCOL_MESSAGE",
            new IOException("Unexpected message in " + state));
    }

    private void scheduleNextProbe(ChannelHandlerContext ctx) {
        cancel(nextProbeTimer);
        nextProbeTimer = null;

        if (state != State.READY || !ctx.channel().isActive()) {
            return;
        }

        nextProbeTimer = ctx.executor().schedule(
            () -> sendProbe(ctx),
            probeIntervalMs, TimeUnit.MILLISECONDS);
    }

    // package-private để unit test chủ động kích hoạt probe
    // mà không dùng Thread.sleep() để chờ timer.
    void sendProbe(ChannelHandlerContext ctx) {
        if (state != State.READY || !ctx.channel().isActive()) {
            return;
        }

        cancel(nextProbeTimer);
        nextProbeTimer = null;

        if (!ctx.channel().isWritable()) {
            // Đây là outbound pressure, chưa chứng minh peer dead.
            // Demo hoãn probe; production còn cần tổng deadline
            // cho writable stall và metrics tương ứng.
            scheduleNextProbe(ctx);
            return;
        }

        state = State.PROBING;
        awaitingId = ++nextProbeId;
        long id = awaitingId;
        sentAtNanos = System.nanoTime();

        // Deadline từ lúc enqueue, bao gồm cả queueing/wire delay.
        pongTimer = ctx.executor().schedule(
            () -> onProbeTimeout(ctx, id),
            pongTimeoutMs, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush("PING " + id + "\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, "PING_WRITE_FAILED", future.cause());
                }
            });
    }

    // package-private để test dễ kiểm soát timeout, không ngủ.
    void onProbeTimeout(ChannelHandlerContext ctx, long id) {
        if (state == State.PROBING && awaitingId == id) {
            fail(ctx, "PONG_TIMEOUT",
                new IOException("No matching PONG before deadline"));
        }
    }

    private static void cancel(ScheduledFuture<?> timer) {
        if (timer != null) {
            timer.cancel(false);
        }
    }

    private void cancelAllTimers() {
        cancel(readyTimer);
        cancel(nextProbeTimer);
        cancel(pongTimer);
        readyTimer = null;
        nextProbeTimer = null;
        pongTimer = null;
    }

    private void fail(
            ChannelHandlerContext ctx,
            String reason,
            Throwable cause) {
        if (state == State.UNRESPONSIVE || state == State.CLOSED) {
            return;
        }

        lastFailureReason = reason;
        state = State.UNRESPONSIVE;
        cancelAllTimers();

        if (!readyFuture.isDone()) {
            readyFuture.completeExceptionally(
                cause == null
                    ? new IOException(reason)
                    : cause);
        }

        // Các request business khác thuộc owner riêng:
        // tại đây production phải fail tất cả pending futures.
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelAllTimers();

        if (!readyFuture.isDone()) {
            lastFailureReason = "CLOSED_BEFORE_READY";
            readyFuture.completeExceptionally(
                new ClosedChannelException());
        }

        state = State.CLOSED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, "PIPELINE_EXCEPTION", cause);
    }
}
~~~

### 9.2. Những điểm có chủ đích trong code

1. `State.WAIT_READY` không đồng nghĩa TCP chưa connect; nó biểu thị **application negotiation** chưa xong.
2. `sendHello` được gọi sau `channelActive` đối với plaintext; khi có `SslHandler`, code đợi `handshakeFuture` rồi mới gửi.
3. `readyFuture` thành công sau `READY`; không được hiểu nó là health state mãi mãi.
4. `PING` chỉ được gửi sau `READY` hợp lệ và một probe mới không được khởi tạo khi còn probe đang chờ.
5. `awaitingId` phải khớp `PONG id`; response lặp/muộn không reset deadline.
6. `sentAtNanos` lấy lúc enqueue write, vì vậy RTT là **elapsed application probe latency**, có thể gồm thời gian chờ outbound.
7. `onProbeTimeout` xác thực ID và state trước khi fail để timer cũ không đóng một probe mới.
8. `fail` ghi lý do và đóng Channel. Sau `channelInactive`, state thành `CLOSED`, còn `lastFailureReason` giữ nguyên để chẩn đoán.
9. Toàn bộ mutable state của handler chỉ sửa trên EventLoop. Nếu callback chạy từ thread khác, phải đưa về `ctx.executor()`.
10. Timer được cancel khi chuyển trạng thái/kết thúc. Khi thực sự đóng connection, các futures nghiệp vụ khác cũng cần được fail/cancel ở component sở hữu chúng.

### 9.3. Tại sao không dùng boolean “healthy” duy nhất?

Một boolean duy nhất sẽ không diễn đạt được:

- Đã TCP connect nhưng chưa có READY.
- Đã READY nhưng đang đợi PONG.
- Đã nhận PONG gần đây nhưng business RPC timeout.
- Channel active nhưng write bị backpressure.
- Channel đã đóng do lỗi protocol khác với Channel đóng bình thường.

Dùng state tường minh và **một snapshot có timestamp** sẽ dễ đo và giám sát hơn.

## 10. TCP client thực hành với Bootstrap

### 10.1. ProtocolProbeClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class ProtocolProbeClient {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);

        ProtocolHealthHandler health =
            new ProtocolHealthHandler(
                Duration.ofSeconds(3),
                Duration.ofSeconds(5),
                Duration.ofSeconds(2));

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(
                                    128, true, true))
                            .addLast("decoder",
                                new StringDecoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("encoder",
                                new StringEncoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("health", health);
                    }
                });

            ChannelFuture connected =
                bootstrap.connect("127.0.0.1", 9000);

            connected.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    // Không có channelActive thành công:
                    // fail future cho người chờ READY.
                    health.readyFuture().completeExceptionally(
                        future.cause());
                }
            });

            Channel channel = connected.channel();

            try {
                // Chỉ chờ ở MAIN, tuyệt đối không ở EventLoop.
                health.readyFuture().get(8, TimeUnit.SECONDS);
                System.out.println(
                    "Application READY. Probe scheduled.");

                // Demo giữ client hoạt động 20 giây để quan sát probe.
                // Không Thread.sleep trong EventLoop.
                channel.closeFuture().await(20, TimeUnit.SECONDS);
            } finally {
                channel.close();
            }
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Giới hạn của ví dụ:** Để đơn giản, một instance `ProtocolHealthHandler` được tạo cho một Channel. Nếu bạn triển khai reconnect/connection pool, **tạo handler mới cho mỗi Channel**, không gắn một handler stateful có cùng mutable fields vào nhiều Channel. `health.readyFuture()` ở ví dụ là readiness một lần; đọc snapshot RTT/status nên thực hiện trên EventLoop hoặc qua bản sao bất biến an toàn.

### 10.2. Connect failure không phải protocol failure

Nếu connect thất bại, `channelActive` có thể chưa từng được gọi; do đó listener của connect future phải báo lỗi cho caller. Nếu TCP connect thành công nhưng READY không đến, timer trong handler báo `READY_TIMEOUT`. Hai trường hợp khác nhau về root cause và retry policy.

### 10.3. Một chương trình test server tối thiểu

~~~java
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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ProbeProtocolServer {

    static final class Handler
            extends SimpleChannelInboundHandler<String> {
        private boolean negotiated;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (!negotiated) {
                if (!"HELLO 1".equals(line)) {
                    ctx.writeAndFlush("ERR PROTOCOL\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                negotiated = true;
                ctx.writeAndFlush("READY\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            if (line.startsWith("PING ")) {
                String id = line.substring(5);

                // Chấp nhận unsigned decimal ID trong demo.
                if (!id.matches("[0-9]{1,18}")) {
                    ctx.writeAndFlush("ERR ID\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                ctx.writeAndFlush("PONG " + id + "\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            ctx.writeAndFlush("ERR COMMAND\r\n")
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(
                                    128, true, true))
                            .addLast("decoder",
                                new StringDecoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("encoder",
                                new StringEncoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("protocol", new Handler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync() // Main thread, không phải EventLoop.
                .channel();

            System.out.println("Probe server on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Server chỉ phản hồi heartbeat theo line protocol. Trong ứng dụng thật, handler xử lý backend, auth, DB và circuit breaker nằm ở các tầng khác; **server này trả PONG không chứng minh mọi dependency nghiệp vụ hoạt động**.

## 11. Readiness, liveness và business responsiveness

Một client có thể nhận `PONG` đúng hạn dù tác vụ truy vấn database bị treo. Vì vậy các mục tiêu kiểm tra nên khác nhau:

~~~mermaid
flowchart TD
    Connected["Transport connected?"] -->|"No"| Reconnect["Reconnect theo policy"]
    Connected -->|"Yes"| Negotiated{"Application READY?"}
    Negotiated -->|"No"| Handshake["Wait / timeout / fail"]
    Negotiated -->|"Yes"| Heartbeat{"PONG đúng ID đúng hạn?"}
    Heartbeat -->|"No"| Degraded["Mark UNRESPONSIVE"]
    Heartbeat -->|"Yes"| Rpc{"Business request trong SLA?"}
    Rpc -->|"No"| BusinessDegraded["Dependency / business degraded"]
    Rpc -->|"Yes"| Usable["Connection usable for tested operation"]
~~~

### 11.1. Heartbeat kiểu “event-loop ping” có thể quá dễ

Nếu server xử lý `PING` bằng một handler nhẹ trên EventLoop, `PONG` có thể được gửi dù worker pool xử lý request thật đã quá tải. Nó chứng minh network path và một phần application pipeline còn hoạt động, nhưng **không** bảo vệ backend execution.

Một chiến lược nhiều mức:

1. **Transport health:** connect failures, close/reset, writes và TCP keepalive.
2. **Protocol health:** READY/heartbeat PING-PONG có ID, deadlines.
3. **Business health:** request thật hoặc một synthetic request an toàn kiểm tra dependency được phép.
4. **SLO health:** tỷ lệ timeout, p95/p99, errors, queue length, saturation trong cửa sổ thời gian.

Đừng biến mọi heartbeat thành truy vấn DB đắt tiền; nó có thể tự tạo thêm tải khiến hệ thống suy giảm. Chọn những probes phản ánh mục tiêu, có rate limit và chi phí có kiểm soát.

### 11.2. Không nhầm “sẵn sàng xử lý request” với “đang sống”

- **Liveness:** tiến trình/connection có phản hồi một tín hiệu cơ bản không?
- **Readiness:** instance/connection có nên nhận request mới không, xét negotiation, auth, overload và draining?
- **Business responsiveness:** một operation cụ thể có trả kết quả đúng trong deadline không?

Ví dụ trong giai đoạn graceful shutdown, server vẫn có thể trả PONG nhưng readiness đã false và không còn nhận WORK mới.

## 12. Timeout, jitter, EventLoop lag và false positives

Heartbeat timeout quá ngắn tạo **false positive**: liên tục đóng kết nối khỏe do sự chậm trễ tạm thời. Timeout quá dài làm phát hiện sự cố chậm.

### 12.1. Phân bổ ngân sách

| Deadline | Bảo vệ | Thời gian minh họa |
| --- | --- | --- |
| TCP connect | Không kết nối được | 3 s |
| TLS handshake | Kết nối TCP có nhưng TLS không xong | 5 s |
| Application READY | Server chưa sẵn sàng protocol | 3 s |
| Probe interval | Khoảng giữa các lần kiểm tra khi khỏe | 5 s |
| PONG deadline | Tối đa chờ một response probe | 2 s |
| Business request | Operation cụ thể | Theo SLA, ví dụ 8 s |
| Overall operation | Toàn bộ chuỗi connect/handshake/request | Theo caller/deadline tổng |

Các giá trị trên chỉ là **ví dụ**, không phải defaults nên áp cho mọi dịch vụ. Cần đo RTT distribution, jitter, expected GC pauses, EventLoop lag và tải backend trước khi lựa chọn.

### 12.2. Đo EventLoop lag

Nếu EventLoop bị block 3 giây do database call đồng bộ hoặc `Thread.sleep`, một timer PONG 2 giây có thể chạy trước khi handler được xử lý response đã có trên socket. Đây là dấu hiệu cần **sửa blocking/lag**, không chỉ tăng timeout mãi.

Để chẩn đoán, quan sát đồng thời:

- Last PONG age và probe round-trip latency.
- EventLoop scheduling lag.
- Outbound pending bytes / `Channel.isWritable()`.
- TCP retransmission/reset metrics nếu có.
- Server request queue/worker pool saturation.
- TLS handshake duration và errors.

### 12.3. Timeout từ lúc enqueue hay lúc write completed?

Demo tính `PONG deadline` từ **lúc enqueue PING**. Cách này bảo vệ tổng thời gian request chiếm tài nguyên và gồm cả outbound queueing delay. Nếu muốn đo riêng thời gian server phản hồi sau khi write local hoàn tất, có thể theo dõi write future, đặt timer riêng:

- **Write deadline:** outbound message phải được ghi xong theo hợp đồng Netty.
- **Response deadline:** từ mốc write completion tới PONG đúng ID.
- **Overall probe deadline:** từ lúc bắt đầu cho tới khi PONG hoàn tất.

Dù chia thế nào, write future không phải server ACK và mỗi timeout cần có cơ chế cleanup.

## 13. Backpressure và connection health là hai trục khác nhau

`Channel.isWritable() == false` thường có nghĩa outbound buffer của Netty vượt high watermark hoặc bị đánh dấu không writable bởi các cơ chế của Channel. Không được lập tức kết luận peer application đã chết. Tuy nhiên, nếu trạng thái này kéo dài, service vẫn có thể **không đáp ứng SLA**.

~~~text
Channel transport active
       |
       +---- writable=true, PONG nhận đúng: protocol responsive
       |
       +---- writable=false: outbound pressure
                        |
                        +---- ngắn hạn: chờ / retry có giới hạn
                        |
                        +---- kéo dài: degraded / timeout theo policy
~~~

Trong code minh họa, `sendProbe` hoãn probe khi Channel không writable. **Production phải bổ sung giới hạn cho tổng thời gian hoãn**: nếu cứ hoãn vô hạn, connection có thể trông “khỏe” trên metric last PONG cũ. Theo dõi `lastGoodAtNanos`, thời gian đang non-writable và tổng silence budget, rồi fail/reconnect theo chính sách.

### 13.1. Ghi request không chặn nhưng vẫn cần queue bound

Ngay cả khi Channel active, `writeAndFlush` có thể enqueue outbound bytes. Client cần:

- Giới hạn kích thước request và số request in-flight.
- Bounded pending queue theo **số phần tử lẫn số byte**.
- Throttle producer khi `channelWritabilityChanged` báo non-writable.
- Timeout/cancel theo từng request.
- Cleanup `ByteBuf` của queue khi close/retry.

Không spin-wait trong EventLoop cho tới khi `isWritable()` đổi thành true.

## 14. Reconnect và circuit breaker

Khi protocol health không đạt, client có thể cần đóng Channel và mở kết nối mới. Nhưng thiết kế retry phải cân nhắc:

- **Transient failure:** reset, timeout có thể do jitter/overload.
- **Persistent misconfiguration:** TLS certificate invalid, unsupported protocol version, wrong auth.
- **Business failures:** backend timeout trong khi heartbeat còn khỏe.
- **Overload:** reconnect đồng loạt có thể tạo **reconnect storm**.

### 14.1. Retry với bounded backoff

~~~text
attempt 1: connect + handshake + READY
  failure: network reset
attempt 2 after 200ms ± jitter
attempt 3 after 400ms ± jitter
attempt 4 after 800ms ± jitter
...
maxDelay and maxAttempts enforced
~~~

Không loop reconnect liên tục trên EventLoop. Mỗi attempt nên tạo Channel/handler state riêng. Reuse cùng một handler với mutable state/`ScheduledFuture`/`awaitingId` trên hai Channel là sai; Netty cũng không cho phép dùng một non-`@Sharable` handler instance trong nhiều pipeline như thể nó stateless.

### 14.2. Circuit breaker không đồng nghĩa socket check

Circuit breaker có thể quan sát tỷ lệ lỗi business request và timeout trong một sliding window, thay vì chỉ dựa vào socket `isActive`. Nó giúp giảm tải khi upstream degraded; health probe có thể hỗ trợ trạng thái half-open theo chính sách. Không cho một PONG nhanh làm reset mọi business failure một cách mù quáng.

### 14.3. Retry không được gây side effect trùng

Nếu client gửi request ghi DB rồi mất kết nối trước khi nhận response, server có thể đã commit. Không retry mù vì heartbeat thất bại. Dùng idempotency key, correlation ID và server-side deduplication phù hợp.

## 15. TCP/TLS, proxy, load balancer và đường đi trung gian

Một connection có thể đi qua load balancer hoặc proxy. Khi đó:

- TCP có thể chỉ kết nối tới proxy, không phải trực tiếp service backend.
- Proxy có thể phản hồi health/keepalive ở lớp của nó, che giấu lỗi backend.
- TLS có thể kết thúc ở proxy hoặc end-to-end tùy kiến trúc.
- Application `PONG` chỉ có ý nghĩa nếu biết **bên nào** thực sự sinh response.
- Một health endpoint có thể không đi qua cùng worker/DB path với business request.

Để diễn giải probe chính xác, cần tài liệu hóa:

~~~text
Client → TCP/TLS endpoint → proxy/LB → app server → backend
          ^                  ^          ^         ^
          transport check    route      protocol  business
~~~

### 15.1. TLS handshake success không chứng minh backend healthy

TLS chỉ xác minh một bước trong luồng thiết lập kênh bảo mật. Một proxy TLS có certificate đúng vẫn có thể route tới một backend đang lỗi. Nếu mục tiêu là kiểm tra business operation, cần request thực hoặc synthetic check qua đúng route.

### 15.2. Health checks không nên vượt quyền

Probe nghiệp vụ cần permission tối thiểu và không thực hiện side effect nguy hiểm. Không dùng request “tạo đơn hàng thật” làm probe. Hãy thiết kế read-only/synthetic operation với dữ liệu được cô lập, giới hạn tần suất và quan sát lỗi.

## 16. Reference counting và lifecycle khi probe bằng ByteBuf

Demo dùng String nên `StringEncoder` tạo `ByteBuf` và outbound pipeline sở hữu output. Với binary protocol, heartbeat có thể là `ByteBuf` reference-counted:

~~~java
ByteBuf probe = ctx.alloc().buffer(12);
probe.writeInt(0x50494E47); // Magic "PING"
probe.writeLong(sequenceId);

ctx.writeAndFlush(probe)
    .addListener((ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            // Ghi metric/fail request.
            // Không release lại cùng probe đã giao outbound.
        }
    });
~~~

**Ownership:** khi handed off cho outbound pipeline, sender không được release thêm cùng reference. Nếu một heartbeat `ByteBuf` đang chờ trong queue của ứng dụng vì Channel chưa READY/writable, queue là owner và phải release khi timeout/cancel/close, hoặc chuyển ownership đúng một lần khi gửi.

### 16.1. Một timeout có thể làm tăng memory nếu cleanup sai

Giả sử client giữ 1000 request `ByteBuf` trong pending queue, nhưng heartbeat timeout chỉ gọi `channel.close()`. Netty không tự release ByteBuf đang nằm **ngoài pipeline** trong queue do ứng dụng giữ. Phải fail request futures, hủy timers và release buffers của queue. Tương tự task async bị cancel trước khi chạy có thể không thực hiện `finally` bên trong Runnable.

### 16.2. Không tái sử dụng buffer đã release khi reconnect

Mỗi reconnect attempt có lifetime riêng. Nếu request cần retry, tạo lại từ canonical/snapshot representation hoặc giữ ownership độc lập đúng hợp đồng. Không tự sử dụng lại ByteBuf đã chuyển cho một outbound pipeline ở connection cũ.

## 17. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra state machine và outbound/inbound logic mà không cần socket thật. Vì scheduler là bất đồng bộ, test có thể gọi trực tiếp helper package-private `sendProbe` và `onProbeTimeout` để kiểm chứng điều kiện/tác động; vẫn phải có integration test riêng cho timer scheduling, socket và TLS thực tế.

### 17.1. JUnit 5: test helper và baseline

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProtocolHealthHandlerTest {

    private static ProtocolHealthHandler handler() {
        return new ProtocolHealthHandler(
            Duration.ofSeconds(3),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));
    }

    private static EmbeddedChannel channel(
            ProtocolHealthHandler handler) {
        return new EmbeddedChannel(
            new StringEncoder(StandardCharsets.US_ASCII),
            handler);
    }

    private static String takeOutbound(EmbeddedChannel ch) {
        ByteBuf bytes = ch.readOutbound();
        assertNotNull(bytes);
        try {
            return bytes.toString(StandardCharsets.US_ASCII);
        } finally {
            bytes.release();
        }
    }

    @Test
    void transportActiveDoesNotMeanProtocolReady() {
        ProtocolHealthHandler h = handler();
        EmbeddedChannel ch = channel(h);

        try {
            assertTrue(ch.isActive());
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertEquals(ProtocolHealthHandler.State.WAIT_READY,
                h.state());
            assertFalse(h.readyFuture().isDone());
            assertNull(ch.readOutbound()); // Chưa có PING.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void readyFrameAllowsFirstProbe() {
        ProtocolHealthHandler h = handler();
        EmbeddedChannel ch = channel(h);

        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertFalse(ch.writeInbound("READY"));
            assertTrue(h.readyFuture().isDone());
            assertFalse(h.readyFuture().isCompletedExceptionally());
            assertEquals(ProtocolHealthHandler.State.READY, h.state());

            ChannelHandlerContext ctx = ch.pipeline().context(h);
            h.sendProbe(ctx);

            assertEquals("PING 1\r\n", takeOutbound(ch));
            assertEquals(ProtocolHealthHandler.State.PROBING, h.state());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

`writeInbound("READY")` trả `false` khi handler tiêu thụ message và không phát nó ra inbound queue. Đây không phải dấu hiệu request bị Netty từ chối ở tầng socket.

### 17.2. PONG khớp ID mới được tính là phản hồi

Các test sau đặt **trong cùng class `ProtocolHealthHandlerTest`** để dùng helpers ở mục 17.1:

~~~java
@Test
void stalePongDoesNotCompleteOutstandingProbe() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        // Không khớp ID: phải tiếp tục chờ PONG 1.
        assertFalse(ch.writeInbound("PONG 999"));
        assertEquals(ProtocolHealthHandler.State.PROBING, h.state());

        // PONG đúng ID mới cập nhật state.
        assertFalse(ch.writeInbound("PONG 1"));
        assertEquals(ProtocolHealthHandler.State.READY, h.state());
        assertTrue(h.lastRttNanos() >= 0);
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.3. Timeout đưa client vào trạng thái không phản hồi

~~~java
@Test
void pongTimeoutClosesChannelWithoutBlockingEventLoop() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        // Kích hoạt đúng timeout handler, không ngủ 2 giây.
        h.onProbeTimeout(ctx, 1);

        assertFalse(ch.isActive());
        assertEquals("PONG_TIMEOUT", h.lastFailureReason());
        assertEquals(ProtocolHealthHandler.State.CLOSED, h.state());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.4. READY sai hoặc đóng sớm không cho phép probe

~~~java
@Test
void unexpectedReadyMessageFailsNegotiation() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(ch));

        assertFalse(ch.writeInbound("PONG 1"));

        assertTrue(h.readyFuture().isCompletedExceptionally());
        assertFalse(ch.isActive());
        assertNull(ch.readOutbound()); // Chưa từng gửi PING.
    } finally {
        ch.finishAndReleaseAll();
    }
}

@Test
void closeBeforeReadyFailsReadyFuture() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(ch));
        ch.close();

        assertTrue(h.readyFuture().isCompletedExceptionally());
        assertEquals("CLOSED_BEFORE_READY",
            h.lastFailureReason());
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.5. Kiểm tra idempotency trên mỗi connection

~~~java
@Test
void secondProbeIsNotSentWhileFirstIsPending() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        h.sendProbe(ctx);
        assertNull(ch.readOutbound());

        ch.writeInbound("PONG 1");
        assertEquals(ProtocolHealthHandler.State.READY, h.state());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.6. EmbeddedChannel không phải bằng chứng TCP health ngoài đời

| Unit test kiểm chứng được | Cần socket/integration/observability |
| --- | --- |
| HELLO trước READY và PING | TCP connection establishment thực |
| PONG đối chiếu sequence ID | Network delay/loss, retransmission |
| Timeouts và state transitions được gọi đúng | Timer scheduling dưới EventLoop lag thật |
| Channel close khi timeout | SO_KEEPALIVE và TCP half-open behavior |
| Không có probe thứ hai khi đang chờ | Backpressure dưới tải |
| Output ByteBuf được release | TLS handshake và certificate validation |
| Inbound frames được xử lý đúng | Load balancer/proxy/backend availability |

Test thực tế nên bao gồm TCP peer không phản hồi, server đọc chậm, server trả PONG ID sai, client EventLoop quá tải, server chỉ trả heartbeat nhưng backend bị treo, TLS failure và reconnect storm.

## 18. Quan sát và cảnh báo health trong production

Một bảng metrics hữu ích:

| Metric | Diễn giải |
| --- | --- |
| `tcp_client_active_channels` | Số Channel local đang active |
| `connect_failures_total` | Không kết nối được ở transport |
| `tls_handshake_failures_total` | TLS không hoàn tất/xác thực thất bại |
| `app_ready_time_seconds` | Thời gian thương lượng ứng dụng |
| `heartbeat_sent_total` | Số probe đã enqueue |
| `heartbeat_pong_total` | Số PONG **đúng ID** |
| `heartbeat_timeout_total` | Số lần không có PONG trước deadline |
| `heartbeat_stale_pong_total` | PONG muộn/không khớp |
| `heartbeat_rtt_seconds` | Thời gian từ enqueue đến PONG đúng |
| `time_since_last_good_pong` | Tuổi của phản hồi hợp lệ gần nhất |
| `non_writable_duration_seconds` | Thời gian chịu outbound pressure |
| `event_loop_lag_seconds` | Chậm trễ callback/timer trên EventLoop |
| `business_rpc_latency_seconds` | Độ trễ thật của request nghiệp vụ |
| `business_rpc_timeout_total` | Business errors dù socket có thể active |
| `reconnect_attempts_total` | Số attempt, theo nguyên nhân |
| `pending_request_count/bytes` | Tải đang đợi trong app queue |

Không đưa remote address, user ID, request ID tùy ý vào **metric labels có cardinality cao**. Có thể log/sampling metadata đã lọc để điều tra, tránh ghi payload, credentials hoặc token.

### 18.1. Khi nào nên cảnh báo?

Không có một ngưỡng chung cho mọi dịch vụ. Có thể phối hợp:

- Không nhận PONG đúng ID quá một **ngân sách phản hồi**.
- Tỷ lệ lỗi business vượt SLO trong rolling window.
- READY handshake p99 tăng.
- EventLoop lag tăng đồng thời heartbeat timeout.
- Outbound pending bytes cao kéo dài.
- Reconnect rate tăng đột ngột.

**Một lần timeout không đủ để suy luận nguồn gốc lỗi**, dù policy có thể cần chủ động đóng Channel để retry nhanh. Alert production nên chú trọng xu hướng/tác động, tránh báo động vì một jitter nhỏ.

## 19. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `isActive()==true` nhưng request treo | TCP active không kiểm tra application | Request deadline, PING/PONG có ID |
| `SO_KEEPALIVE` bật nhưng phát hiện chậm | OS keepalive không phải SLA | Application heartbeat/timeout |
| Write future success nhưng server không phản hồi | Nhầm local write với business ACK | Đợi response đúng request |
| READY thành công nhưng backend lỗi | Probe chỉ kiểm tra protocol path | Business health/SLO riêng |
| Nhận PONG cũ mà vẫn đánh dấu khỏe | Không kiểm tra correlation ID | Chỉ accept PONG của outstanding probe |
| PONG trễ vì EventLoop block | Blocking handler/GC/event loop starvation | Profile event loop, offload blocking work |
| Timeout liên tục khi client không writable | Outbound queue pressure | Metric/deadline riêng, bounded queue |
| Heartbeat dồn dập dưới tải | Interval quá ngắn hoặc concurrent probes | Một probe outstanding, rate limit, jitter |
| Reconnect storm | Retry không giới hạn/không backoff | Exponential backoff + jitter + max attempts |
| TLS handshake thành công nhưng server không READY | TLS và app readiness khác nhau | READY timeout |
| PONG từ proxy nhưng DB backend chết | Probe không đi qua backend | Synthetic business check chọn lọc |
| Closed Channel nhưng pending futures vẫn chờ | Thiếu cleanup trong channelInactive | Fail mọi pending promise và release buffers |
| Heartbeat ByteBuf bị double release | Sender release sau khi chuyển outbound | Tuân hợp đồng ownership |
| Một handler tái sử dụng cho nhiều Channel | Mutable state chung/handler không Sharable | Instance handler riêng mỗi Channel |
| ReadTimeoutHandler không phát hiện treo | Peer vẫn gửi bytes không có response đúng | Absolute per-request/per-phase deadline |
| Chọn timeout theo một lần đo localhost | Không đại diện jitter ở production | Đo latency distribution thực tế |

## 20. Bài tập thực hành

**Bài A — phân loại tín hiệu.** Một Channel có `isOpen=true`, `isActive=true`, `isWritable=true` nhưng `PING 42` không được đáp. Những thuộc tính đó thực sự chứng minh gì? Đặt metric/timeout nào để phát hiện?

**Bài B — stale PONG.** Đã gửi `PING 7`; nhận `PONG 6` rồi `PONG 7`. Thiết kế state machine và test để chỉ PONG 7 cập nhật `lastGoodAtNanos`.

**Bài C — READY gate.** Server chưa gửi `READY` nhưng TCP connect và TLS handshake đều thành công. Client có được gửi business request không? Trường hợp protocol không yêu cầu READY thì sao?

**Bài D — half-open.** Mô tả mạng bị ngắt không có FIN/RST. So sánh thời điểm phát hiện bằng TCP keepalive, request timeout và heartbeat.

**Bài E — RTT.** Đo thời gian từ lúc enqueue PING tới PONG. Khi `Channel.isWritable=false` trong 1 giây trước write, số đo biểu thị điều gì? Làm sao tách queueing với response time?

**Bài F — false positive.** EventLoop bị chặn 3 giây, PONG deadline 2 giây. Vì sao timeout xuất hiện dù server có thể đã gửi response? Viết một kế hoạch đo event-loop lag.

**Bài G — business probe.** Server trả PONG ngay nhưng database query thất bại. Thiết kế synthetic read-only operation phản ánh DB health, tránh gây tải lớn hoặc side effects.

**Bài H — reconnect.** Viết retry có maxAttempts/backoff/jitter. Sau timeout khi request thanh toán có thể đã commit, làm sao tránh duplicate transaction?

**Bài I — ByteBuf.** Một pending queue giữ các binary requests trước READY. Cho biết owner của buffer ở mỗi trạng thái và cleanup khi timeout, cancel, close, retry.

**Bài J — test.** Mở rộng `EmbeddedChannel` tests: unsolicited PONG, wrong ID, timeout cũ không ảnh hưởng probe mới, protocol error, close before READY, hai Channel độc lập và case writable=false.

## 21. Checklist review protocol health trong TCP client

- [ ] Không dùng `isActive()` như bằng chứng duy nhất cho application responsiveness.
- [ ] Phân biệt `isOpen`, `isRegistered`, `isActive` và `isWritable`.
- [ ] TCP keepalive/write success không bị nhầm với application ACK.
- [ ] TLS handshake và hostname/certificate validation được xử lý riêng.
- [ ] Application READY được định nghĩa theo protocol, có timeout.
- [ ] Heartbeat có message format, sequence/correlation ID và response deadline.
- [ ] Một Channel không phát nhiều probe outstanding ngoài chủ đích.
- [ ] PONG stale/unsolicited không cập nhật lastGoodAt hoặc xóa timer mới.
- [ ] Last-good timestamp dùng monotonic clock cho elapsed time.
- [ ] Không chặn EventLoop bằng `sync/get/await/sleep`.
- [ ] Có metrics EventLoop lag và outbound backpressure.
- [ ] Hoãn probe khi non-writable không được kéo dài vô hạn không có deadline.
- [ ] Heartbeat health và business responsiveness được quan sát độc lập.
- [ ] Timeout/close fail pending futures và release ByteBuf sở hữu.
- [ ] Reconnect có backoff, jitter, deadline và giới hạn số lần.
- [ ] Không retry blind các operation có side effect.
- [ ] Stateful handler tạo riêng cho mỗi Channel; timer/state được cleanup.
- [ ] EmbeddedChannel test đúng READY/PING/PONG/timeout/close/wrong ID.
- [ ] Integration tests xác minh half-open, TCP/TLS, slow peer và proxy.
- [ ] Logs/metrics không lộ dữ liệu nhạy cảm hay tạo cardinality quá lớn.

## 22. Tài liệu tham khảo

- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `isOpen`, `isActive`, `isRegistered`, `isWritable`, `closeFuture`.
- [Netty Bootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html) — tạo TCP client, connect và options.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — kết quả bất đồng bộ của connect/write.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — handler callbacks và executor.
- [Netty IdleStateHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — I/O idle events.
- [Netty ReadTimeoutHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html) — timeout khi không có inbound reads.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS `handshakeFuture` và lifecycle.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — TCP line framing.
- [Netty StringDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) — decode bytes thành String.
- [Netty StringEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — encode String thành bytes.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — test pipeline/handlers.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — retain/release và ownership.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293) — TCP semantics.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake và bảo vệ record.

**Kết luận:** **Một kết nối TCP khỏe theo trạng thái local không đồng nghĩa ứng dụng phía bên kia đang đáp ứng giao thức hoặc nghiệp vụ.** `isActive`, `isWritable` và TCP keepalive chỉ cho biết những mảnh trạng thái transport; `READY` và `PONG(id)` đúng hạn xác nhận một đường protocol cụ thể còn hoạt động; request thực và SLO mới phản ánh khả năng phục vụ nghiệp vụ. Trong Netty, hãy dùng state machine, monotonic timing, deadline, correlation ID, backpressure và cleanup đúng ownership; tránh block EventLoop, retry vô hạn hoặc diễn giải một lần timeout như bằng chứng chắc chắn máy chủ đã chết. Ví dụ minh họa Netty 4.x; vòng Content QA chuyên môn và kiểm thử tích hợp thực tế thuộc các bước sau của quy trình.
