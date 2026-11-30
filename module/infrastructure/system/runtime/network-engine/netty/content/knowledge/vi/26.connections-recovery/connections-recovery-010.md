# Connection storm khi nhiều client cùng phục hồi trong Netty

## 1. Bối cảnh: hệ thống hồi phục nhưng lưu lượng kết nối lại làm nó sập lần nữa

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và cách kiểm thử `EmbeddedChannel` mà không chặn EventLoop.

Một hệ thống đang phục vụ 100.000 client có thể hoạt động ổn định khi chỉ vài trăm kết nối mới xuất hiện mỗi giây. Nhưng nếu máy chủ, load balancer, DNS, đường mạng hoặc một cụm dịch vụ ngừng hoạt động trong thời gian ngắn, hàng chục nghìn client có thể mất kết nối gần như đồng thời. Khi endpoint mở lại, các client cùng cố kết nối ngay lập tức, rồi cùng thử lại ở các thời điểm cố định. Hiện tượng đó thường gọi là **connection storm**, **reconnect storm** hoặc một dạng **thundering herd**.

Vấn đề không nằm riêng ở TCP. Một client kết nối lại thường thực hiện nhiều công đoạn:

```text
DNS / lựa chọn endpoint
  → TCP connect
  → TLS handshake và kiểm tra chứng chỉ
  → xác thực/khôi phục session
  → WebSocket Upgrade hoặc bắt tay giao thức riêng
  → đăng ký lại topic/room/subscription
  → đồng bộ backlog / replay message chưa nhận
  → trở lại trạng thái hoạt động bình thường
```

Mỗi công đoạn tiêu tốn tài nguyên ở một hoặc nhiều hệ thống phụ thuộc. Cụm Netty có thể nhận TCP nhanh nhưng vẫn bị quá tải CPU vì TLS, mất kết nối DB vì auth, nghẽn message broker khi khôi phục subscription, hoặc hết memory khi đẩy lịch sử chưa nhận cho quá nhiều client.

**Mục tiêu:** thiết kế client phục hồi có phân tán thời điểm thử lại, server có giới hạn admission ở từng tầng, và cơ chế đồng bộ dữ liệu an toàn để khi số lượng lớn client quay trở lại, hệ thống **hồi phục dần dần** thay vì lặp lại outage.

Sau bài học, bạn có thể:

- Nhận diện nguyên nhân và dấu hiệu của reconnect storm.
- Giải thích vì sao retry cố định tạo các đỉnh tải đồng bộ và cách xử lý bằng exponential backoff kết hợp jitter.
- Xây dựng reconnect controller bất đồng bộ trên Netty với một nguồn đặt lịch, hủy timer và phân loại lỗi.
- Bảo vệ server bằng giới hạn handshake, authentication, session resumption và replay.
- Phân biệt TCP connect thành công với client thật sự **READY** để trao đổi dữ liệu.
- Kiểm thử bằng clock/transport điều khiển được và theo dõi chỉ số để điều chỉnh chính sách.

## 2. Thundering herd hình thành thế nào?

Giả sử 40.000 client mất kết nối tại cùng thời điểm và mỗi client thử lại sau đúng 5 giây:

```text
t = 0 giây     Server hoặc load balancer ngừng hoạt động.
t = 5 giây     40.000 lần thử TCP connect gần như đồng thời.
t = 10 giây    40.000 lần retry tiếp theo nếu vẫn lỗi.
t = 15 giây    40.000 lần retry tiếp theo.
                ...
```

Khi cụm server phục hồi lúc t = 15 giây, nó đột nhiên phải xử lý một đỉnh lớn gồm TCP handshakes, TLS handshakes, auth, session restore và subscriptions. Nếu quá tải khiến nhiều lần connect thất bại, client lại đồng bộ retry tạo thêm các đỉnh sau đó.

```mermaid
flowchart TD
    F["Outage: nhiều Channel cùng đóng"] --> C["Client phát hiện mất kết nối gần đồng thời"]
    C --> R["Retry cùng delay cố định"]
    R --> T["Đỉnh TCP/TLS/auth/replay khi endpoint sống lại"]
    T --> O{"Server còn capacity?"}
    O -->|Không| E["Timeout, reset, từ chối thêm kết nối"]
    E --> R
    O -->|Có| S["Phục hồi dần và ổn định"]
```

**Kết nối không phải đơn vị tải duy nhất.** Nếu mỗi kết nối mới phải đăng ký 20 topic và lấy 100 thông điệp tồn, 40.000 client có thể tạo 800.000 yêu cầu đăng ký và yêu cầu replay hàng triệu message. Việc giới hạn TCP accept nhưng bỏ qua subscription/replay vẫn có thể gây sự cố.

### 2.1. Những nguồn gây đồng bộ hóa ngoài retry cố định

- Toàn bộ thiết bị khởi động lại sau mất điện; tác vụ khởi động ứng dụng diễn ra gần cùng một thời điểm.
- Hàng loạt client chạy cùng cron hoặc có timer heartbeat với chu kỳ giống nhau.
- Một bản triển khai/load balancer chủ động đóng nhiều kết nối cùng lúc.
- DHCP, DNS, mạng di động, VPN hoặc NAT của một vùng mạng cùng phục hồi.
- Nhiều client có cùng cấu hình reconnect “0 ms, 1 s, 2 s, 4 s”.
- Circuit breaker hoặc retry policy trên nhiều tầng (mobile app, SDK, proxy, service) đồng loạt mở lại.

Vì vậy, một chiến lược tốt phải **phân tán cả lần kết nối đầu tiên sau khởi động**, không chỉ những lần thất bại.

## 3. Những tài nguyên nào bị tấn công bởi connection storm?

| Tầng | Tài nguyên/độ trễ | Rủi ro khi nhiều client quay lại |
| --- | --- | --- |
| DNS và discovery | DNS queries, cache, endpoint selection | DNS bị nghẽn hoặc tất cả client chọn cùng một node |
| TCP kernel | SYN backlog, file descriptors, accept queue, socket memory | Timeout/reset, tăng chi phí xử lý kết nối |
| Netty EventLoop | Nhiệm vụ đăng ký Channel, I/O, scheduled tasks | Event-loop lag, handshake timeout dù server còn sống |
| TLS | CPU mã hóa, chứng chỉ, native/JDK TLS buffers | Tăng CPU, direct memory và độ trễ handshake |
| Authentication | Token verification, session store, cache, database | Dependency bị quá tải khi login đồng loạt |
| WebSocket / protocol handshake | HTTP Upgrade, parser, pipeline state | Tăng channel chưa sẵn sàng, tốn memory |
| Subscription restore | Broker RPC, topic metadata, room membership | Broker bị thắt cổ chai |
| Replay dữ liệu | Disk/DB reads, network outbound, `ChannelOutboundBuffer` | Fan-out lớn và backpressure khi nhiều client còn chậm |

Đừng dùng riêng số lượng `channelActive()` như một thước đo client phục hồi thành công. Cần quan sát bao nhiêu client hoàn tất TLS, authentication, subscription và sẵn sàng nhận dữ liệu.

## 4. Retry policy: exponential backoff và jitter

### 4.1. Vì sao retry cố định thường không đủ?

Một policy “thử lại mỗi 2 giây” dễ lập trình nhưng khiến những client bị ngắt cùng lúc giữ nguyên pha đồng bộ. Exponential backoff giảm tần suất thử lại khi lỗi kéo dài:

```text
baseDelay = 500 ms
cap       = 30 s

Lần lỗi 1: tối đa 0,5 s
Lần lỗi 2: tối đa 1 s
Lần lỗi 3: tối đa 2 s
Lần lỗi 4: tối đa 4 s
...
Hạn trên   : 30 s
```

Tuy nhiên, nếu mọi client vẫn chờ chính xác các mốc 500 ms, 1 s, 2 s, 4 s, các đỉnh tải vẫn tồn tại. Cần bổ sung **jitter**: độ ngẫu nhiên riêng cho từng client/lần retry.

### 4.2. Full jitter

Một phương án đơn giản:

```text
upperBound(attempt) = min(cap, base × 2^(attempt - 1))
retryDelay          = random(0, upperBound)
```

Ví dụ, ở lần thất bại thứ 4, các client chọn ngẫu nhiên một delay trong khoảng từ 0 đến 4 giây, thay vì cùng retry đúng mốc 4 giây.

```java
import java.util.concurrent.ThreadLocalRandom;

public final class ReconnectDelay {
    private static final long BASE_MS = 500;
    private static final long CAP_MS = 30_000;

    private ReconnectDelay() {}

    // failedAttempts >= 1. Giới hạn shift để không overflow.
    public static long fullJitterMillis(int failedAttempts) {
        int exponent = Math.min(Math.max(failedAttempts - 1, 0), 6);
        long maxDelay = Math.min(CAP_MS, BASE_MS << exponent);
        return ThreadLocalRandom.current().nextLong(maxDelay + 1);
    }

    // Phân tán cả lượt mở kết nối lúc khởi động.
    public static long startupJitterMillis() {
        return ThreadLocalRandom.current().nextLong(0, 2_001);
    }
}
```

**Lưu ý:** `ThreadLocalRandom` dùng để trải thời điểm retry, không phải dùng cho khóa mật mã. Đừng tạo một generator có seed cố định giống hệt nhau trên tất cả client. Thời gian tối đa 30 giây và startup spread 2 giây chỉ là giá trị minh họa, không phải chuẩn bắt buộc.

Một số hệ thống dùng *equal jitter* hoặc *decorrelated jitter* thay cho full jitter. Chúng có đặc điểm phân bố khác nhau; điều quan trọng là tránh đồng bộ, có trần delay, quan sát được và không tạo retry vô hạn khi lỗi không thể tự phục hồi.

### 4.3. Jitter phải kết hợp deadline và retry budget

Một client không nên retry không giới hạn mọi lỗi:

- **Tạm thời:** connect timeout, reset, endpoint không sẵn sàng, quá tải có thể retry với backoff/jitter.
- **Không tạm thời:** chứng chỉ không được tin, hostname không khớp, token bị từ chối vĩnh viễn, protocol version không tương thích; cần sửa cấu hình hoặc cấp token mới.
- **Đã shutdown:** không được tiếp tục đặt lịch reconnect.
- **Đã đạt ngân sách:** giới hạn số lần retry trong một khoảng thời gian hoặc chuyển sang trạng thái ngừng chờ thao tác quản trị.

**Retry budget** giới hạn tỷ lệ retry so với traffic hữu ích hoặc tổng số retry theo thời gian. Không được để lưu lượng retry tăng gấp nhiều lần lưu lượng bình thường. Với mobile client, có thể thêm chế độ tiết kiệm pin và đánh thức khi trạng thái mạng thực sự thay đổi.

### 4.4. Thời gian connect timeout không phải thời gian phục hồi đầy đủ

`ChannelOption.CONNECT_TIMEOUT_MILLIS` chỉ giới hạn giai đoạn mở kết nối TCP, không bao gồm toàn bộ TLS, authentication, subscription và replay. Mỗi giai đoạn cần deadline của chính nó; một timeout tổng cho phiên phục hồi giúp tránh giữ trạng thái nửa chừng vô hạn.

## 5. State machine của một client Netty có reconnect

Một thiết kế tốt cần **một bộ điều phối duy nhất** chịu trách nhiệm gọi `connect()` và đặt lịch retry. Không để cả `channelInactive()`, `exceptionCaught()`, callback connect failure và heartbeat timeout đều tự tạo một timer riêng.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> WAITING: start + startup jitter
    WAITING --> CONNECTING: timer kích hoạt
    CONNECTING --> HANDSHAKING: TCP connect thành công
    CONNECTING --> WAITING: TCP connect thất bại + backoff
    HANDSHAKING --> RESTORING: TLS / protocol auth thành công
    HANDSHAKING --> WAITING: lỗi tạm thời + close + backoff
    RESTORING --> READY: khôi phục session/subscription xong
    RESTORING --> WAITING: lỗi tạm thời + close + backoff
    READY --> WAITING: channelInactive + backoff
    IDLE --> STOPPED: shutdown
    WAITING --> STOPPED: shutdown
    CONNECTING --> STOPPED: shutdown
    HANDSHAKING --> STOPPED: shutdown
    RESTORING --> STOPPED: shutdown
    READY --> STOPPED: shutdown
```

Các bất biến cần giữ:

1. Tại một thời điểm, client có tối đa **một kết nối đang được mở** và **một timer reconnect**.
2. Callback từ một lần connect cũ không được ghi đè trạng thái của phiên mới.
3. Khi dừng ứng dụng, hủy timer, đóng channel và bỏ các completion cũ.
4. Chỉ reset đếm backoff sau khi client thật sự đạt **READY**, không reset ngay tại `channelActive()` nếu TLS/auth liên tục thất bại.
5. Mọi cập nhật state reconnect nằm trên một `EventLoop` điều phối, không sửa trực tiếp từ worker tùy ý.
6. Giai đoạn RESTORING và các lời gọi replay có quota riêng; việc connect thành công chưa có nghĩa có thể flood broker.

## 6. Ví dụ: ReconnectController bất đồng bộ với Netty 4.1

Đoạn mã dưới đây minh họa phần **điều phối kết nối và retry**, không thay thế pipeline TLS/protocol của ứng dụng. `Bootstrap` phải được cấu hình `group(...)`, `channel(...)`, `handler(...)` và các tùy chọn cần thiết **trước** khi `start()`. Một `EventLoop` được chọn làm nơi duy nhất quản lý state của controller.

### 6.1. Controller có startup jitter, backoff, deadline và shutdown

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.ScheduledFuture;

import java.net.SocketAddress;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class ReconnectController {
    private static final long READY_TIMEOUT_MS = 12_000;

    private final EventLoop control;
    private final Bootstrap bootstrap;
    private final SocketAddress remote;

    // Chỉ được truy cập trên EventLoop "control".
    private ScheduledFuture<?> retryTimer;
    private ScheduledFuture<?> readyTimer;
    private ChannelFuture pendingDial;
    private Channel current;
    private long epoch;
    private int failedAttempts;
    private boolean started;
    private boolean connecting;
    private boolean ready;
    private boolean stopped;

    public ReconnectController(
            EventLoop control, Bootstrap bootstrap, SocketAddress remote) {
        this.control = Objects.requireNonNull(control);
        this.bootstrap = Objects.requireNonNull(bootstrap);
        this.remote = Objects.requireNonNull(remote);
    }

    public void start() {
        onControl(() -> {
            if (started || stopped) return;
            started = true;
            scheduleConnect(ReconnectDelay.startupJitterMillis());
        });
    }

    public void stop() {
        onControl(() -> {
            if (stopped) return;
            stopped = true;
            epoch++; // Vô hiệu hóa callback connect cũ.
            cancelRetryTimer();
            cancelReadyTimer();
            if (pendingDial != null) {
                pendingDial.cancel(false);
                pendingDial.channel().close();
                pendingDial = null;
            }
            if (current != null) {
                current.close();
                current = null;
            }
            connecting = false;
            ready = false;
        });
    }

    // Gọi từ handler khi Channel đã đóng.
    public void onChannelInactive(Channel closedChannel) {
        onControl(() -> {
            if (stopped || current != closedChannel) return;
            current = null;
            ready = false;
            cancelReadyTimer();
            scheduleRetry();
        });
    }

    // Chỉ gọi sau TLS + authentication + subscription restore thành công.
    public void onReady(Channel establishedChannel) {
        onControl(() -> {
            if (stopped || current != establishedChannel
                    || !establishedChannel.isActive()) return;
            ready = true;
            failedAttempts = 0;
            cancelReadyTimer();
        });
    }

    // Lỗi cấu hình/chứng chỉ/token không thể tự phục hồi:
    // dùng policy dừng thay vì cứ lặp retry.
    public void onPermanentFailure() {
        stop();
    }

    private void scheduleConnect(long delayMillis) {
        if (stopped || retryTimer != null || connecting
                || current != null) return;

        retryTimer = control.schedule(() -> {
            retryTimer = null;
            connectNow();
        }, delayMillis, TimeUnit.MILLISECONDS);
    }

    private void connectNow() {
        if (stopped || connecting || current != null) return;
        connecting = true;
        long attemptId = ++epoch;

        ChannelFuture connectFuture;
        try {
            connectFuture = bootstrap.connect(remote);
            pendingDial = connectFuture;
        } catch (RuntimeException failure) {
            connecting = false;
            scheduleRetry();
            return;
        }

        connectFuture.addListener((ChannelFutureListener) future -> {
            onControl(() -> onConnectResult(attemptId, future));
        });
    }

    private void onConnectResult(
            long attemptId, ChannelFuture result) {
        if (stopped || attemptId != epoch) {
            result.channel().close();
            return; // Completion cũ không làm đổi state phiên hiện tại.
        }
        connecting = false;
        pendingDial = null;

        Channel ch = result.channel();
        if (!result.isSuccess() || !ch.isActive()) {
            ch.close();
            scheduleRetry();
            return;
        }

        // TCP đã connected; vẫn đang chờ TLS/auth/restore.
        current = ch;
        ready = false;
        readyTimer = control.schedule(() -> {
            if (!stopped && current == ch && !ready) {
                ch.close(); // channelInactive sẽ quyết định retry.
            }
        }, READY_TIMEOUT_MS, TimeUnit.MILLISECONDS);
    }

    private void scheduleRetry() {
        if (stopped || !started) return;
        failedAttempts = Math.min(failedAttempts + 1, 1000);
        scheduleConnect(ReconnectDelay.fullJitterMillis(failedAttempts));
    }

    private void cancelRetryTimer() {
        if (retryTimer != null) {
            retryTimer.cancel(false);
            retryTimer = null;
        }
    }

    private void cancelReadyTimer() {
        if (readyTimer != null) {
            readyTimer.cancel(false);
            readyTimer = null;
        }
    }

    private void onControl(Runnable action) {
        try {
            if (control.inEventLoop()) {
                action.run();
            } else {
                control.execute(action);
            }
        } catch (RejectedExecutionException stopping) {
            // Khi EventLoopGroup đã shutdown, không tạo thêm retry.
            // Shutdown owner phải đóng cả các tài nguyên còn lại.
        }
    }
}
```

### 6.2. Liên kết controller với Bootstrap và pipeline

Ví dụ khởi tạo, dùng `NioEventLoopGroup` và `NioSocketChannel` cho một TCP client:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoop;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.net.InetSocketAddress;

NioEventLoopGroup group = new NioEventLoopGroup(2);
EventLoop coordinator = group.next();

Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 4_000);

ReconnectController reconnect = new ReconnectController(
        coordinator,
        bootstrap,
        new InetSocketAddress("gateway.example.com", 443));

bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast("lifecycle", new ChannelInboundHandlerAdapter() {
            @Override
            public void channelInactive(ChannelHandlerContext ctx)
                    throws Exception {
                reconnect.onChannelInactive(ctx.channel());
                super.channelInactive(ctx);
            }
        });
        // Trong ứng dụng thật, thêm SslHandler/HTTP/WebSocket hoặc codec
        // đúng thứ tự; sau khi TLS + auth + restore thành công thì gọi:
        // reconnect.onReady(ch).
    }
});

reconnect.start();

// Khi chủ động shutdown:
// reconnect.stop();
// Sau đó đóng các Channel và shutdown group theo lifecycle ứng dụng.
```

Ví dụ dùng cổng 443 để minh họa một endpoint có thể bật TLS; đoạn initializer trên **chưa thêm `SslHandler`** nên chưa phải client HTTPS/WSS hoàn chỉnh. Không được kết nối plaintext tới một cổng TLS ở production. Khi tích hợp thật, cấu hình TLS trust store, hostname verification, SNI, deadline handshake, codec và protocol handler trước khi cho client được đánh dấu READY.

### 6.3. Những giới hạn cần hiểu về ví dụ

- `ReconnectController` điều phối kết nối trên **một control EventLoop**, còn Channel được đăng ký với EventLoop của group. Callback từ Channel được chuyển về control để cập nhật state.
- Một kết nối TCP thất bại được xử lý trong connect future; một kết nối đã được chấp nhận rồi đóng được xử lý trong `onChannelInactive()`. Việc so `current == closedChannel` ngăn inactive của Channel cũ lên lịch retry chồng.
- `epoch` vô hiệu hóa completion của attempt đã bị thay thế hoặc khi stop. Không dùng timestamp hệ thống làm generation ID.
- `readyTimer` bảo đảm Channel ở trạng thái TCP connected nhưng TLS/auth/restore không hoàn tất sẽ không giữ vô hạn. Mốc 12 giây là minh họa; các thao tác replay lớn thường cần deadline riêng sau READY.
- Chỉ reset `failedAttempts` khi nhận tín hiệu READY đáng tin. Nếu TLS certificate bị từ chối nhiều lần, hãy chuyển sang lỗi cấu hình không retry hoặc chờ thay credential.
- Không để `ChannelInboundHandlerAdapter` trong initializer tự mở kết nối khác. Nó chỉ **báo sự kiện**; một controller duy nhất quyết định retry.
- Đây là mẫu giáo dục cho lifecycle và backoff. Production cần thêm metric, endpoint failover, phân loại lỗi handshake, retry budget, timeout/tracing và shutdown ordering; không dùng nguyên mẫu mà bỏ qua các chính sách này.

## 7. Retry đồng bộ còn có thể đến từ heartbeat

Một số client phát hiện “mất kết nối” bằng Ping/Pong hoặc idle timer. Nếu tất cả client đặt heartbeat đúng 30 giây từ thời điểm server gửi thông báo, chúng có thể cùng đóng rồi thử lại trong một đỉnh mới.

Thiết kế tốt cần:

1. Đặt deadline heartbeat phù hợp với RTT, tình trạng mạng và đặc điểm TCP; không đóng ngay khi chậm một nhịp duy nhất nếu policy không yêu cầu.
2. Phân tán lịch Ping/health-check giữa các client khi phù hợp.
3. Khi heartbeat timeout, chuyển qua **một** reconnect controller, không tạo một retry loop thứ hai.
4. Hủy timer cũ khi Channel đóng hoặc controller chuyển thế hệ; callback cũ không được đóng Channel mới.
5. Trên server, tránh gửi Ping/Pong hoặc ứng dụng heartbeat theo burst đồng bộ lớn.

Với `IdleStateHandler` trong Netty, sự kiện idle chỉ cho biết không có read/write trong khoảng đã cấu hình, **không chứng minh peer chắc chắn chết**. Ping/Pong của WebSocket và business heartbeat cần được dùng cùng chính sách timeout, backpressure và lifecycle.

## 8. Server-side admission: không để mọi client cùng vượt vào TLS/auth

Client backoff là tuyến phòng thủ đầu tiên; server cũng phải có cơ chế từ chối hoặc làm chậm quá trình phục hồi khi vượt capacity.

Một mô hình theo từng giai đoạn:

```mermaid
flowchart TD
    TCP["TCP accepted"] --> G1{"Tốc độ kết nối /<br/>FD budget còn?"}
    G1 -->|Không| D1["Đóng sớm hoặc bảo vệ ở LB"]
    G1 -->|Có| TLS["TLS handshake"]
    TLS --> G2{"Quota concurrent<br/>TLS handshake?"}
    G2 -->|Không| D2["Đóng, metric overload"]
    G2 -->|Có| AUTH["Authentication"]
    AUTH --> G3{"Quota auth / session store?"}
    G3 -->|Không| D3["Từ chối theo protocol"]
    G3 -->|Có| RESYNC["Subscription restore / replay"]
    RESYNC --> G4{"Quota replay và outbound?"}
    G4 -->|Không| WAIT["Queue bounded / credit<br/>hoặc hoãn restore"]
    G4 -->|Có| READY["READY"]
```

Các giới hạn nên thiết kế riêng:

- **TCP accept rate / connection cap:** kiểm soát ở load balancer, proxy, network policy hoặc phía server tương ứng. `SO_BACKLOG` chỉ liên quan hàng đợi kết nối kernel, không thay thế admission rate limiting.
- **TLS handshake concurrency:** cap số handshake đang chạy để bảo vệ CPU, memory và TLS provider.
- **Authentication concurrency:** cap lời gọi tới DB, JWT verifier có khóa/remote introspection, session store hoặc dịch vụ cấp token.
- **Session restore rate:** số phiên có thể đăng ký lại topic/room mỗi giây, giới hạn in-flight.
- **Replay throughput:** ngân sách byte/giây, số message và số `Channel` đang gửi lịch sử; dùng `Channel.isWritable()`, quota queue và checkpoint.

Giới hạn cục bộ trong JVM **không phải** giới hạn toàn cụm. Cần chia capacity theo node hoặc kết hợp limiter ở load balancer/discovery nếu một backend có tổng công suất cố định.

### 8.1. Một ví dụ giới hạn số TLS handshake đồng thời

Sử dụng semaphore chia sẻ giữa các Channel trong một server process; bảo đảm permit được trả khi handshake xong **hoặc** Channel đóng trước khi xong:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;

public final class HandshakeLimitedInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext sslContext;
    private final Semaphore handshakeSlots;

    public HandshakeLimitedInitializer(
            SslContext sslContext, Semaphore handshakeSlots) {
        this.sslContext = sslContext;
        this.handshakeSlots = handshakeSlots;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        if (!handshakeSlots.tryAcquire()) {
            ch.close();
            return;
        }

        AtomicBoolean released = new AtomicBoolean(false);
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                handshakeSlots.release();
            }
        };

        try {
            SslHandler tls = sslContext.newHandler(ch.alloc());
            tls.setHandshakeTimeoutMillis(8_000);
            ch.pipeline().addLast("tls", tls);

            tls.handshakeFuture().addListener(f -> {
                releaseOnce.run();
                if (!f.isSuccess()) {
                    ch.close();
                }
            });
            ch.closeFuture().addListener(f -> releaseOnce.run());

            // Thêm authentication/codec nghiệp vụ sau TLS.
            // Mỗi giai đoạn đó cần admission policy của riêng nó.
        } catch (RuntimeException unexpected) {
            releaseOnce.run();
            ch.close();
            throw unexpected;
        }
    }
}
```

**Tại sao cần `AtomicBoolean`?** Handshake có thể thất bại đồng thời với việc Channel bị đóng. Cả hai future có thể hoàn tất, nhưng một request chỉ được trả đúng **một** permit. Nếu release hai lần, giới hạn semaphore sẽ bị phá.

Đây là giới hạn **concurrency** tại bước TLS, không trực tiếp giới hạn **số handshake bắt đầu mỗi giây**. Tùy khả năng CPU và tiêu thụ memory, server có thể cần thêm token bucket hoặc limiter ở LB. Nếu quota hết trước TLS, server không thể gửi một HTTP 503 hợp lệ qua một phiên TLS chưa thiết lập; việc đóng sớm phải được client diễn giải bằng retry policy có backoff.

### 8.2. Không dùng semaphore.acquire() trên EventLoop

```java
// KHÔNG làm như sau trong initChannel/channelRead:
handshakeSlots.acquire(); // Chặn EventLoop khi hết permit.
```

Với Netty, dùng `tryAcquire()` không chặn; nếu hết quota thì đóng hoặc áp dụng đường admission khác có giới hạn. Không dùng `Future.sync()`, `Thread.sleep()` hoặc retry vòng lặp bận để “chờ một slot” trên EventLoop.

## 9. Khôi phục session không được biến thành replay storm

Sau khi TLS và authentication thành công, client có thể phải khôi phục:

- Quyền truy cập/phiên đăng nhập.
- Danh sách subscription hoặc room membership.
- Các thông điệp bị bỏ lỡ từ lần xác nhận gần nhất.
- State snapshot mới nhất cho UI hoặc các cache theo session.

**Sai lầm:** lập tức trả toàn bộ lịch sử của hàng chục nghìn client ngay khi connection mở. Mỗi Channel có thể tạo lượng lớn outbound pending trong khi client vẫn đang ổn định mạng, khiến `ChannelOutboundBuffer`, TLS buffers và broker/DB reads tăng đột biến.

### 9.1. Dùng checkpoint và incremental replay

Một giao thức ứng dụng có thể trao đổi:

```json
{"type":"resume","session":"s-42","lastAckedSequence":1370}
```

Server trả:

```json
{"type":"resumeAccepted","nextSequence":1371}
```

Sau đó server phát theo các batch có giới hạn và client ACK các sequence đã **xử lý**:

```json
{"type":"ack","lastProcessedSequence":1395}
```

Các nguyên tắc:

1. **Checkpoint phải đáng tin và đúng phạm vi:** theo stream/partition/room hoặc session; không dùng một sequence tổng nếu giao thức không có thứ tự tổng.
2. **ACK ứng dụng khác write future:** `ChannelFuture` thành công không chứng minh client đã xử lý dữ liệu; tránh xóa dữ liệu cần bền vững chỉ dựa trên TCP write.
3. **Giới hạn replay window:** tối đa N message in-flight và M bytes pending; chỉ lấy batch tiếp khi được ACK/credit.
4. **Idempotency:** client reconnect có thể nhận lại message đã xử lý nhưng ACK thất lạc; message cần ID/sequence để bỏ trùng.
5. **Retention:** nếu dữ liệu cũ đã hết hạn, gửi snapshot hoặc yêu cầu full resync theo protocol, không vòng lặp replay vô hạn.
6. **Ưu tiên phục hồi:** khi dịch vụ quá tải, có thể chia độ ưu tiên giữa kết nối mới, người dùng đang hoạt động và replay lịch sử, nhưng phải theo chính sách công bằng/SLA.

### 9.2. Server slow receiver sau reconnect

Client vừa reconnect chưa chắc đã nhận nhanh. Bản đồ backpressure cần xét:

| Tầng | Giới hạn |
| --- | --- |
| Replay DB/broker | Số truy vấn concurrent và byte/giây |
| Queue per-session | Số message + tổng bytes tối đa |
| Channel Netty | `WriteBufferWaterMark` và `Channel.isWritable()` |
| TLS/codec | Chi phí tạo frame và TLS records; không pre-encode vô hạn |
| Client application | Cửa sổ ACK / credit cho số message đã xử lý |

Nếu Channel không writable, dừng drain outbound; khi writable lại, phát batch tiếp. Không cứ gọi `writeAndFlush()` rồi hy vọng Netty tự giữ memory bounded: watermark báo áp lực chứ không đặt hard cap cho ứng dụng.

## 10. Hạn chế auth storm và dependency overload

Một lần reconnect thường kéo theo DB/Redis/session store, JWT verification, token introspection và broker metadata. Những dịch vụ này có khả năng chịu tải khác TCP.

Ví dụ server có tối đa 500 concurrent TCP handshakes nhưng auth store chỉ xử lý an toàn 50 request đồng thời. Nếu để cả 500 client đi thẳng tới auth store, downstream có thể sập, khiến các client lại retry và tạo vòng lặp.

Biện pháp:

1. Dùng một `Semaphore.tryAcquire()` riêng cho authentication, không chặn EventLoop.
2. Dùng HTTP/DB client async có connection pool và timeout thật; với SDK blocking, offload sang bounded worker pool.
3. Nếu không có quota, từ chối hoặc trả lỗi overload ở tầng giao thức **sau khi kênh an toàn đã sẵn sàng**, thay vì xếp hàng vô hạn.
4. Tránh một client giữ quá nhiều in-flight auth/restoration call; thêm quota per-client và per-tenant.
5. Dùng cache có chính sách bảo mật phù hợp để giảm gọi identity service; không bỏ qua xác thực token hoặc hostname chỉ để phục hồi nhanh.
6. Phân loại lỗi credentials vĩnh viễn với lỗi backend tạm thời để client không retry sai cách.

**Circuit breaker không thay thế concurrency limit.** Circuit breaker hạn chế gọi dependency đang lỗi; semaphore/pool hữu hạn giới hạn số công việc đồng thời ngay cả khi dependency chưa báo lỗi. Hai cơ chế có thể kết hợp với retry budget để giảm tải khi outage.

## 11. Điều phối lại lưu lượng giữa nhiều node

Connection storm có thể tập trung vào một node ngay cả khi toàn cụm còn capacity:

- DNS cache của client giữ endpoint cũ.
- Load balancer dùng thuật toán phân phối chưa phù hợp với connection dài.
- Một node khởi động sớm, những node khác chưa READY.
- Mọi client cùng lấy một endpoint đầu tiên từ danh sách service discovery.

Các biện pháp cần có trong kiến trúc:

- **Readiness gate:** chỉ đưa node vào nhận lưu lượng khi TLS, auth dependencies, broker và các tài nguyên bắt buộc đã đủ khả năng xử lý.
- **Slow start / ramp-up:** tăng dần lưu lượng của node vừa trở lại thay vì mở ngay toàn bộ công suất.
- **Endpoint jitter/failover:** chọn endpoint thay thế theo chính sách phân phối, tránh mọi client lập tức dồn sang cùng một node mới.
- **Connection draining:** lúc deploy nên đóng kết nối theo batch và phân tán theo thời gian, thay vì ngắt hàng chục nghìn kết nối cùng lúc.
- **Retry-After/backpressure signal:** nếu protocol đã được thiết lập và server có thể báo quá tải, client nên tôn trọng thời hạn hợp lý. Không có một cơ chế Retry-After chuẩn chung cho mọi giao thức TCP tùy biến.
- **Global admission budget:** khi nhiều process chia sẻ một backend giới hạn, phân chia quota hoặc dùng điều phối cấp cụm phù hợp, không tin rằng semaphore trong một JVM bảo vệ được cả cụm.

Nếu dùng DNS load balancing, cần phân biệt DNS TTL thực tế và cache của runtime/OS. Việc đổi DNS record không bảo đảm mọi client nhìn thấy endpoint mới ngay lập tức.

## 12. TCP, TLS và WebSocket có những deadline khác nhau

| Mốc | Netty/giao thức | Biện pháp |
| --- | --- | --- |
| TCP connect | `Bootstrap.connect()` và `CONNECT_TIMEOUT_MILLIS` | Backoff khi thất bại, không tạo connect song song vô hạn |
| TLS handshake | `SslHandler.handshakeFuture()` | `setHandshakeTimeoutMillis`; xác minh certificate/hostname |
| HTTP/WebSocket Upgrade | HTTP codec / `WebSocketClientProtocolHandler` | Deadline riêng; nhận diện handshake thành công |
| Authentication | Handler và downstream auth | Quota, deadline, lỗi transient/permanent |
| Session restore | Subscription/checkpoint/replay | Rate limit, bounded queue và deadline |
| Liveness sau READY | Read idle, Ping/Pong, app heartbeat | Phát hiện failure có kiểm soát, một controller retry |
| Đóng kết nối | `Channel.closeFuture()`, TLS `close_notify` | Cancel timeout, cleanup và tránh callback cũ |

**Không reset backoff khi TCP connect thành công rồi TLS luôn fail.** Điều đó khiến client lặp connect rất nhanh và tạo authentication/certificate retry storm. Chỉ khi đi qua đủ các bước đã định nghĩa cho trạng thái READY mới xem lần phục hồi thành công.

Với TLS, hostname verification và trust chain là yêu cầu bảo mật; không dùng `InsecureTrustManagerFactory` để “sửa lỗi storm”. Chứng chỉ sai thường là lỗi cấu hình cần khắc phục, không phải nguyên nhân để tăng retry rate.

## 13. Capacity planning: cần đo tốc độ phục hồi, không chỉ số kết nối

Xét một node Netty có thể xử lý ổn định 200 phiên khôi phục/giây trong điều kiện tổng TLS/auth/restore hoàn chỉnh. Nếu có 50.000 client cần quay lại, thời gian phục hồi lý tưởng tối thiểu theo công suất bình quân xấp xỉ:

```text
50.000 phiên / 200 phiên mỗi giây = 250 giây.
```

Con số trên không bao gồm điều kiện tải khác, mạng client chậm, retry, failover hoặc replay lớn; trong thực tế thời gian có thể dài hơn. Vì vậy không thể hứa mọi client kết nối lại trong 5 giây chỉ bằng cách giảm retry delay.

Một cách ước lượng concurrency theo Little's Law:

```text
L ≈ λ × W

λ: tốc độ bắt đầu/hoàn tất công việc trong trạng thái ổn định
W: thời gian trung bình chiếm tài nguyên
L: số công việc đồng thời bình quân

Nếu TLS handshake ổn định ở 150 lượt/giây, trung bình 0,2 giây:
L ≈ 150 × 0,2 = 30 handshake đang thực hiện.
```

Không lấy phép tính bình quân để bỏ qua đuôi latency hoặc traffic burst. Chọn ngưỡng từ load test với tải thực tế và tính thêm headroom, đặc biệt khi CPU/TLS provider và authentication backend đã gần bão hòa.

### 13.1. Một bảng ngân sách theo giai đoạn

| Stage | Giới hạn minh họa | Dấu hiệu cần quan sát |
| --- | --- | --- |
| TCP accepted mới | 300 lượt/giây/node | Accept latency, FD usage, reset/connect timeout |
| TLS handshake | 64 concurrent/node | p95/p99 handshake, CPU, handshake timeout |
| Auth backend | 24 concurrent/node | auth latency, rejected/429/503 theo protocol |
| Session restore | 40 concurrent/node | broker calls, session READY latency |
| Replay | 16 MiB/giây/node | pending outbound, queue memory, ACK lag |

Các giới hạn này chỉ là mô hình ví dụ. Mỗi hệ thống phải đo công suất bền vững, mức dự phòng, giới hạn DB/broker, đồng thời kiểm tra tác động của nhiều replica khi một phần cụm bị lỗi.

## 14. Quan sát và cảnh báo khi storm xảy ra

Một bảng dashboard cần phân biệt **nỗ lực kết nối**, **kết nối thành công** và **phục hồi phiên hoàn tất**:

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `reconnect_attempt_total{result}` | Tổng số lượt connect, thành công/thất bại theo nhóm |
| `reconnect_backoff_delay_seconds` | Phân bố delay đã lên lịch, phát hiện client đồng bộ |
| `reconnect_inflight` | Số nỗ lực TCP đang diễn ra |
| `tcp_connected_current` | Channel TCP đang hoạt động, chưa chắc READY |
| `tls_handshake_inflight` | Số handshake đang chiếm capacity |
| `tls_handshake_failed_total{reason}` | Nhóm lỗi handshake; phân biệt timeout/cert/protocol |
| `auth_inflight` và `auth_rejected_total` | Áp lực authentication backend |
| `sessions_restoring_current` | Số session đang khôi phục subscription/checkpoint |
| `sessions_ready_current` | Số client thực sự READY |
| `session_restore_duration_seconds` | Latency end-to-end từ connect đến READY |
| `replay_pending_bytes` | Dữ liệu đồng bộ đang chờ; áp lực memory |
| `channel_unwritable_current` | Client chậm hoặc outbound pressure |
| `event_loop_lag_seconds` | EventLoop chậm do CPU/bị chặn |
| `retry_budget_exhausted_total` | Client/nghiệp vụ đã đạt giới hạn retry |

Sử dụng nhãn có cardinality thấp như vùng mạng, nhóm phiên bản client, kiểu lỗi và cụm. Không dùng toàn bộ connection ID, user ID hoặc địa chỉ IP tùy ý làm nhãn Prometheus.

### 14.1. Nhìn vào đồ thị để phân biệt các tình huống

- **Nhiều đỉnh connect cách nhau đúng 5 giây:** retry có thể đang dùng delay cố định hoặc timer quá đồng bộ.
- **Connect success tăng nhưng READY thấp:** bottleneck nằm ở TLS, authentication, WebSocket handshake hoặc restore.
- **READY tăng nhưng outbound pending/memory tăng mạnh:** replay hoặc server push chưa có quota.
- **TLS handshakes thất bại cùng một loại certificate error:** có thể cần sửa certificate chain/SNI/trust store thay vì cứ retry.
- **EventLoop lag tăng và timers hoạt động trễ:** kiểm tra handler blocking, CPU, TLS pressure hoặc một số callback drain quá lớn.
- **Một node bị ngập trong khi các node khác rảnh:** xem LB, discovery, endpoint affinity và startup routing.

Khi điều tra, ghi cả **thời điểm outage bắt đầu**, **thời điểm backend READY**, **tốc độ reconnect thử lại** và **thời gian đến phiên READY**. Không chỉ dùng tổng số Channel active để kết luận sự cố đã hết.

## 15. Kiểm thử connection storm theo từng tầng

### 15.1. Unit test reconnect controller

Một bài kiểm thử reconnect tốt nên điều khiển được thứ tự sự kiện, không phụ thuộc `Thread.sleep()` để “chờ đủ giây”.

Kịch bản cần kiểm chứng:

1. `start()` nhiều lần vẫn chỉ có **một timer** kết nối ban đầu.
2. Connect thất bại, backoff tăng theo trần; delay có jitter nằm trong miền hợp lệ.
3. TCP success nhưng chưa READY không reset bộ đếm lỗi; khi auth/TLS fail, lần thử sau không được quay về retry quá nhanh.
4. Khi `channelInactive()` và connect callback cũ cùng xảy ra, chỉ có **một** lần retry mới.
5. Khi `stop()`, callback cũ đến muộn không thể tạo Channel mới.
6. Sau khi READY rồi mất kết nối, bộ đếm backoff bắt đầu lại theo chính sách đã định.
7. Lỗi certificate/token vĩnh viễn khiến controller dừng hoặc chờ sự kiện cấu hình thay đổi, không retry vô hạn.
8. Khi EventLoopGroup shutdown, không được giữ scheduled task hoặc future/channel không dọn.

`EmbeddedChannel` và cơ chế chạy scheduled tasks/điều khiển thời gian trong bản Netty sử dụng có thể giúp kiểm thử handler và một số timer. Tuy nhiên, ví dụ `ReconnectController` dùng `Bootstrap.connect()` và TCP thật, nên cần thêm fake transport/clock qua interface hoặc integration test loopback để kiểm chứng đầy đủ đường connect. Không được coi việc tạo `EmbeddedChannel` đơn lẻ là đã mô phỏng toàn bộ TCP/TLS reconnect.

### 15.2. Test tải nhiều client đồng thời

Thiết lập môi trường test có một client simulator hoặc tập các Netty client:

| Kịch bản | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Outage ngắn | Ngắt backend trong 10 giây | Lượt retry được trải theo thời gian, không thành các đỉnh cố định |
| Backend phục hồi | Mở lại endpoint | Số session READY tăng dần theo quota, không sập lại |
| TLS bị nghẽn | Hạn chế CPU/handshake slots | Server từ chối có kiểm soát, client backoff |
| Auth backend chậm | Tăng độ trễ session store | Auth quota bảo vệ downstream, connect success không bị nhầm là READY |
| Replay lớn | Mỗi client có hàng trăm event tồn | Memory/backpressure bounded, ACK/credit hoạt động |
| Half-open connection | Chặn một chiều mạng | Heartbeat timeout và retry dùng cùng controller |
| Shutdown client khi đang retry | Đóng ứng dụng giữa một lần connect | Không còn timer/future/channels bị bỏ quên |
| Chứng chỉ không hợp lệ | Server gửi chain/SAN không phù hợp | Không tắt xác thực, không retry vô hạn lỗi cấu hình |
| Một node lên trước | Chỉ bật một phần cluster | Slow-start và LB tránh dồn toàn bộ traffic vào node đầu |
| Nhiều lần outage liên tiếp | Toggle endpoint với khoảng ngắn | Không có duplicate reconnect loop hay memory leak |

Nên đo tốc độ connect theo giây, handshake latency, sessions READY theo giây, percentile thời gian phục hồi, số active connections, CPU, FD, direct memory, queue replay, reject rate và số retry. Tránh thử nghiệm phá mạng production không có giới hạn hoặc thời gian rollback.

### 15.3. Một kiểm thử tính toán đơn giản cho backoff

Code dưới đây không kiểm tra phân phối thống kê tổng thể; nó kiểm tra **bất biến miền giá trị** và tính chặn trên:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReconnectDelayTest {
    @Test
    void fullJitterNeverExceedsCapAndNeverIsNegative() {
        for (int attempt = 1; attempt <= 100; attempt++) {
            for (int sample = 0; sample < 100; sample++) {
                long delay = ReconnectDelay.fullJitterMillis(attempt);
                assertTrue(delay >= 0);
                assertTrue(delay <= 30_000);
            }
        }
    }
}
```

Không viết test mong rằng hai lần gọi random **bắt buộc** trả giá trị khác nhau; kết quả ngẫu nhiên có thể trùng. Khi cần test chính xác lịch retry, nên inject nguồn random có seed được kiểm soát hoặc một chiến lược `DelayPolicy` giả để test deterministic.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Tất cả client retry sau đúng 5 giây | Tạo những đỉnh tải đồng bộ | Exponential backoff + jitter, startup jitter |
| Retry ngay trong mọi callback lỗi | Một Channel có nhiều timer reconnect | Một controller sở hữu lifecycle, timer và generation |
| Reset retry count ngay khi TCP connect | TLS/auth lỗi liên tục tạo vòng lặp nhanh | Chỉ reset khi phiên READY theo hợp đồng |
| Retry mọi lỗi certificate | Không tự khắc phục lỗi trust/hostname | Phân loại permanent/transient; giữ nguyên kiểm tra TLS |
| Connect timeout thay thế mọi timeout | TLS/auth/restore vẫn có thể treo | Deadline theo stage và deadline end-to-end |
| Server nhận tất cả rồi mới kiểm tra quota | Tốn CPU/memory trước admission | Giới hạn sớm ở TCP/TLS/auth/replay |
| `Semaphore.acquire()` trên EventLoop | Chặn I/O của nhiều Channel | Dùng `tryAcquire()`, fail-fast/queue bounded |
| Chỉ giới hạn số Channel, không giới hạn replay | Memory/outbound tăng sau reconnect | Batch/credit/ACK và bounded queue |
| Giữ replay trong một `ArrayDeque` vô hạn | OOM khi client chậm | Quota bytes + message count + retention |
| ACK ở mức write future để xóa dữ liệu | Peer chưa chắc đã xử lý | ACK tầng ứng dụng và idempotent replay |
| Retry ở cả SDK, proxy và app không có ngân sách chung | Nhân bội số request | Chính sách retry theo lớp, tổng budget rõ ràng |
| Đóng toàn bộ socket khi deploy | Chính deploy tạo storm | Graceful draining theo batch và jitter |
| Tăng số handshake slots vô hạn | CPU/TLS/auth backend dễ sụp | Chọn quota qua load testing và headroom |
| Dùng `Thread.sleep()` để backoff trong handler | Chặn EventLoop | `EventLoop.schedule()` bất đồng bộ |
| Quên cancel timer khi shutdown | Socket phát sinh sau stop, task leak | Stop state, epoch, cancel task và close channel |

## 17. Bài tập thực hành

**Bài 1 — Phân tích đồ thị.** Một cụm có 60.000 WebSocket client, mỗi client retry mỗi 3 giây. Vẽ phân bố connect attempts theo giây trong 15 giây mất mạng, rồi mô tả sự khác nhau nếu dùng full jitter có trần 30 giây.

**Bài 2 — Implement controller.** Bổ sung interface `DelayPolicy` và giả lập clock để kiểm thử `ReconnectController` trong mục 6. Chứng minh tại một thời điểm chỉ có một timer và một kết nối đang mở; callback attempt cũ không ảnh hưởng phiên mới.

**Bài 3 — Phân biệt lỗi.** Thiết kế bảng chính sách cho `ConnectTimeoutException`, `SSLHandshakeException` do chain không tin cậy, server quá tải, token hết hạn và DNS tạm không phân giải. Xác định lúc nào retry, lúc nào refresh credential, lúc nào cần hành động người vận hành.

**Bài 4 — Admission phân tầng.** Server có 5.000 TCP connection/giây nhưng chỉ xử lý được 100 TLS handshake/giây và 50 authentication/giây. Đề xuất quota, metric và policy overload để một đỉnh 20.000 reconnect không đẩy auth store sập.

**Bài 5 — Replay storm.** Mỗi client có 1.000 message chưa ACK. Viết cơ chế resume theo checkpoint, giới hạn 64 message in-flight hoặc 256 KiB per-client, kết hợp `Channel.isWritable()` và ACK. Giải thích cách tránh duplicate khi ACK cuối cùng bị mất.

**Bài 6 — Deploy không gây storm.** Đề xuất cách drain 30.000 Channel khỏi một node trước khi restart, dùng batch, trạng thái readiness và khả năng nhận của node thay thế. Giải thích lý do “đóng càng nhanh càng tốt” không phải lúc nào cũng giúp giảm thời gian deploy.

### Gợi ý trả lời

- Bài 1: retry cố định dễ tạo các đỉnh cùng pha; jitter trải lượt retry, còn số lần thử tổng thể phụ thuộc backoff và budget.
- Bài 2: một state owner trên EventLoop, cancel timer, epoch và kết quả stale cần được vô hiệu hóa.
- Bài 3: lỗi trust/cấu hình không nên retry mù; transient retry với deadline và budget, token cần refresh có kiểm soát.
- Bài 4: đặt admission trước TLS và auth, giữ concurrency hữu hạn, thử lại có jitter, metric theo stage.
- Bài 5: checkpoint và ACK phía ứng dụng; client phải xử lý duplicate theo sequence và chỉ yêu cầu batch tiếp khi có credit.
- Bài 6: phân tán thời điểm đóng và điều chỉnh khả năng tiếp nhận của node thay thế, tránh tạo một đỉnh kết nối mới.

## 18. Kết luận

Connection storm không chỉ là nhiều TCP connect cùng lúc mà là **làn sóng phục hồi toàn bộ phiên**, bao gồm TLS, xác thực, đăng ký lại và đồng bộ dữ liệu. Một vòng lặp retry cố định hoặc retry ngay khi lỗi có thể biến một outage ngắn thành sự cố lặp đi lặp lại.

Trong Netty, cần một reconnect controller bất đồng bộ có state rõ ràng, exponential backoff và jitter, deadline, retry budget và cleanup đúng vòng đời `Channel`. Ở server, phối hợp admission theo từng stage, hạn chế concurrency auth/replay, sử dụng backpressure và ACK ở tầng ứng dụng. Quan sát số phiên thật sự READY, không chỉ TCP active, mới phản ánh chất lượng phục hồi.

Khi những cơ chế này được kiểm thử bằng lỗi mạng và khôi phục đồng loạt có kiểm soát, hệ thống có thể chịu các đợt reconnect lớn mà không giữ buffer vô hạn, không block EventLoop và không biến quá trình hồi phục thành nguyên nhân gây sự cố tiếp theo.

### Tài liệu tham khảo

- [Netty 4.1 API — Bootstrap](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html).
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Java SE — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html).
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
