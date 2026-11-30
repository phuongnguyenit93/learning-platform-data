# Tự kết nối lại với backoff, jitter và giới hạn trong Netty

> **Chương:** Kết nối và phục hồi  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Client Netty dùng `Bootstrap`, `Channel` và `EventLoop` để phục hồi kết nối TCP/TLS sau lỗi mạng, áp dụng giới hạn thử lại và điều tiết tải. Các ví dụ dựa trên phong cách API Netty 4.1.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao client không nên gọi `Bootstrap.connect()` liên tục ngay sau mỗi lỗi.
2. Phân biệt **retry delay**, **exponential backoff**, **jitter**, **timeout kết nối**, **ngân sách retry** và **điều kiện dừng**.
3. Xây dựng state machine chỉ cho phép **một lần kết nối đang tiến hành** cho một endpoint logic.
4. Sử dụng `ChannelFuture`, `EventLoop.schedule()`, `SslHandler.handshakeFuture()` và `closeFuture()` theo hướng hoàn toàn bất đồng bộ.
5. Chống các race khi attempt cũ hoàn tất sau khi đã stop, thay endpoint hoặc bắt đầu attempt mới.
6. Thiết kế tiêu chí reset backoff sau kết nối ổn định, tránh vòng lặp *connect-success-close* quá nhanh.
7. Phân loại lỗi nào nên thử lại, lỗi nào phải dừng; bảo vệ executor, queue outbound, `ByteBuf` và pending request trong thời gian mất kết nối.
8. Kiểm thử backoff, jitter, giới hạn số lần/độ dài outage, TLS handshake, stop/cancel, backpressure và phục hồi thực tế.

## 2. Vì sao reconnect liên tục nguy hiểm?

Một ứng dụng Netty liên tục gửi dữ liệu tới upstream có thể mất kết nối vì restart server, mạng đứt, DNS lỗi, proxy quá tải, firewall chặn hoặc TLS handshake thất bại. Một cách triển khai ngây thơ là gọi lại `connect()` ngay mỗi khi thất bại:

```java
// SAI: ví dụ ý tưởng, không phải một cơ chế reconnect an toàn.
void onConnectFailed() {
    bootstrap.connect(host, port); // thử ngay, không giới hạn
}
```

Nếu upstream chưa sẵn sàng, hàng nghìn client đồng loạt thử lại tạo ra:

- **Retry storm / thundering herd:** số lượng SYN, DNS lookup và handshake tăng vọt khi server đang phục hồi.
- **Tải CPU/TLS:** handshake mật mã tốn CPU và bộ nhớ ở cả hai phía.
- **Task/timer leak:** mỗi callback tự lên lịch attempt mới mà không kiểm soát số attempt còn sống.
- **Mất ổn định dây chuyền:** upstream vừa hồi phục lại bị dồn nhiều kết nối trong cùng thời điểm.
- **Tài nguyên ứng dụng phình ra:** request, message và `ByteBuf` vẫn được tạo trong lúc không có Channel sẵn sàng.

Reconnect đúng cần **giãn khoảng cách giữa các lần thử**, thêm tính ngẫu nhiên giữa client, và có **hạn mức rõ ràng**.

### 2.1. Kết nối TCP thành công chưa chắc đã sẵn sàng nghiệp vụ

Quy trình có thể gồm:

```text
TCP connect thành công
       ↓
TLS handshake thành công (nếu dùng TLS)
       ↓
Xác minh danh tính / ALPN / mTLS phù hợp
       ↓
Đăng nhập hoặc handshake giao thức ứng dụng (nếu cần)
       ↓
Connection READY để nhận request
```

`channelActive()` hoặc connect future thành công **chỉ phản ánh lớp transport TCP**. Với TLS, client không được coi kết nối sẵn sàng khi chưa có `SslHandler.handshakeFuture()` thành công và các kiểm tra danh tính cần thiết hoàn tất. Với WebSocket, còn có HTTP Upgrade handshake; với protocol riêng, có thể cần giai đoạn xác thực/login.

## 3. Những thuật ngữ và trạng thái quan trọng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Attempt** | Một lần thử thiết lập kết nối | TCP connect, có thể thêm TLS/app handshake |
| **Connect timeout** | Chờ TCP connect tối đa bao lâu | 5 giây |
| **Handshake timeout** | Chờ TLS/app handshake tối đa | 10 giây cho TLS trong ví dụ |
| **Backoff** | Tăng thời gian chờ sau lỗi liên tiếp | 250 ms, 500 ms, 1 s, 2 s... |
| **Jitter** | Ngẫu nhiên hóa thời gian chờ | Random trong khoảng 0 đến ceiling |
| **Backoff cap** | Giới hạn tối đa cho khoảng chờ | 30 giây |
| **Retry budget** | Giới hạn số lỗi hoặc thời gian của đợt phục hồi | Tối đa 12 lỗi liên tiếp hoặc 10 phút |
| **Connection generation** | Số/định danh mỗi attempt hoặc phiên | 51, 52, 53... |
| **Stable connection** | Kết nối đủ lâu để reset lịch sử lỗi | Ít nhất 30 giây READY |
| **Circuit breaker / terminal stop** | Ngừng tự thử thêm khi policy yêu cầu | Sai chứng chỉ hoặc vượt ngân sách |

Không có một bộ giá trị nào phù hợp mọi hệ thống. Thiết bị IoT qua mạng di động, ứng dụng desktop và service-to-service trong datacenter sẽ có SLA và ngân sách khác nhau.

### 3.1. State machine

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> CONNECTING: start()
    CONNECTING --> HANDSHAKING: TCP thành công, có TLS
    CONNECTING --> READY: TCP thành công, không cần handshake thêm
    HANDSHAKING --> READY: handshake/xác thực thành công
    CONNECTING --> WAITING: lỗi có thể retry
    HANDSHAKING --> WAITING: lỗi có thể retry
    READY --> WAITING: Channel mất / chưa ổn định
    WAITING --> CONNECTING: hết delay, còn budget
    CONNECTING --> STOPPED: stop()/terminal error
    HANDSHAKING --> STOPPED: stop()/terminal error
    WAITING --> STOPPED: stop()/hết retry budget
    READY --> STOPPED: stop()
```

**Bất biến quan trọng:** cho một endpoint logic, chỉ có **tối đa một attempt được coi là hiện hành** và **tối đa một Channel READY**. Nếu cần nhiều kết nối song song, mỗi kết nối/slot phải có state machine riêng và giới hạn tổng.

## 4. Exponential backoff và giới hạn tối đa

Một công thức thường gặp:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Trong đó:

- `n` là số lần lỗi liên tiếp, bắt đầu từ 1.
- `d_0` là độ trễ nền, ví dụ 250 ms.
- `d_max` là trần delay, ví dụ 30.000 ms.

Nếu không jitter, lịch chờ sẽ như sau:

| Lỗi liên tiếp | Delay chưa jitter |
| ---: | ---: |
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1.000 ms |
| 4 | 2.000 ms |
| 5 | 4.000 ms |
| 6 | 8.000 ms |
| 7 | 16.000 ms |
| 8 trở đi | Tăng tới và giữ ở mức trần 30.000 ms |

**Quan trọng:** trần delay không giới hạn **số lần retry**. Nếu chỉ có `d_max` mà không có retry budget, client vẫn có thể thử lại mỗi vài chục giây vô hạn.

### 4.1. Tránh tràn số khi nhân exponential

Không làm điều này với `int` hoặc với `long` không có kiểm soát:

```java
// SAI khi n lớn: phép dịch có thể overflow hoặc dùng số bit không như mong đợi.
long delay = 250L * (1L << retries);
```

Một cách an toàn là **nhân rồi chặn trần từng bước**, hoặc dùng so sánh trước phép nhân. Ví dụ:

```java
static long cappedCeilingMillis(int consecutiveFailures) {
    long cap = 250L;
    for (int i = 1; i < consecutiveFailures; i++) {
        cap = Math.min(30_000L, cap * 2L);
    }
    return cap;
}
```

Trong ví dụ, sau khi đạt 30.000 ms, không tăng nữa nên phép nhân được kiểm soát. Với hệ thống khác có trần rất lớn, cần xử lý overflow một cách tổng quát.

## 5. Jitter: tránh hàng nghìn client reconnect cùng lúc

Nếu tất cả client nhận lỗi tại thời điểm T và áp cùng dãy 250, 500, 1.000, 2.000 ms, chúng có xu hướng thử lại **cùng thời điểm**. Jitter làm phân tán lịch.

Các biến thể thường gặp:

| Chiến lược | Cách chọn delay | Đặc điểm |
| --- | --- | --- |
| Không jitter | `d_n` | Dễ đồng bộ thành retry storm |
| Full jitter | Ngẫu nhiên từ 0 đến `d_n` | Phân tán mạnh, trung bình thấp hơn ceiling |
| Equal jitter | `d_n/2` cộng random từ 0 đến `d_n/2` | Tránh quá nhiều delay rất ngắn |
| Decorrelated jitter | Random dựa trên delay trước đó, có trần | Điều chỉnh ngẫu nhiên theo lịch trước, cần giữ state |

Ví dụ **full jitter**:

```java
import java.util.concurrent.ThreadLocalRandom;

long ceilingMs = cappedCeilingMillis(consecutiveFailures);
long delayMs = ThreadLocalRandom.current().nextLong(ceilingMs + 1L);
```

Với ceiling 4 giây, mỗi client có thể chọn delay khác nhau trong khoảng 0–4 giây. Full jitter có thể chọn **0 ms**; vì vậy nó nên đi cùng retry budget và giới hạn tổng. Nếu hệ thống yêu cầu khoảng nghỉ tối thiểu, có thể thêm floor không bằng 0 theo policy.

**Không dùng `Thread.sleep()` trong `EventLoop` để tạo backoff.** Dùng scheduler bất đồng bộ của Netty.

## 6. Giới hạn retry phải nhiều chiều

Nên đặt **ba giới hạn riêng**:

1. **Số lần lỗi liên tiếp hoặc số attempt:** ví dụ dừng sau 12 lần thất bại liên tiếp.
2. **Thời gian tối đa của một đợt outage:** ví dụ 10 phút nếu không có phiên ổn định.
3. **Số attempt đang tồn tại và số timer:** thông thường một attempt và tối đa một retry timer cho một endpoint logic.

Có thể bổ sung hạn mức theo toàn service/cluster khi có hàng nghìn endpoint hoặc thiết bị. Việc giới hạn theo từng client không đủ nếu toàn bộ hệ thống cùng gặp sự cố.

### 6.1. Reset lịch sử lỗi khi nào?

Không nên **reset backoff ngay khi TCP connect thành công**. Một server có thể accept TCP rồi đóng ngay do quá tải hoặc cấu hình sai; client sẽ lặp dãy delay nhỏ mãi.

Một chính sách minh họa:

- Nếu kết nối đã **READY ổn định ít nhất 30 giây** trước khi mất, reset bộ đếm lỗi và bắt đầu outage episode mới.
- Nếu kết nối vừa READY rồi đóng sau 100 ms, xem đó là **flapping** và tiếp tục tăng backoff.
- Khi dừng chủ động, không xem đó là lỗi để tự retry.

Độ ổn định cần gắn với readiness thật của ứng dụng. Nếu yêu cầu heartbeat, có thể tính healthy khi heartbeat/readiness thành công, thay vì chỉ dùng thời gian Channel active.

### 6.2. Khi vượt retry budget

Chọn hành động rõ ràng:

- Chuyển client sang **OFFLINE/DEGRADED** và thông báo health status.
- Dừng reconnect timer, giải phóng Channel chưa hoàn tất và không nhận việc mới.
- Cho phép người vận hành hoặc circuit breaker mở lại sau khi điều kiện thay đổi.
- Với thiết bị cần luôn trực tuyến, có thể dùng các đợt retry mới theo lịch dài hơn, nhưng **phải có chính sách cấp cao** và giới hạn tổng; không biến hạn mức vừa định nghĩa thành retry vô hạn trá hình.

## 7. Phân loại lỗi trước khi retry

Không phải mọi lỗi kết nối đều có thể sửa bằng cách đợi thêm.

| Nhóm lỗi | Ví dụ | Phản ứng hợp lý |
| --- | --- | --- |
| Mạng tạm thời | Connection refused khi server restart, timeout, route tạm mất | Backoff + jitter và retry có giới hạn |
| Upstream quá tải | Server trả trạng thái tạm thời hoặc đóng vì quá tải | Backoff dài hơn, tôn trọng tín hiệu retry được tin cậy |
| DNS tạm lỗi | Resolver timeout, lỗi tạm thời | Retry có kiểm soát; lưu ý caching DNS |
| DNS/host cấu hình sai | Hostname không tồn tại bền vững, cấu hình nhầm | Báo cấu hình, hạn chế thử lại |
| TLS certificate/hostname invalid | CA không tin cậy, SAN không khớp, chứng chỉ hết hạn | **Dừng/fail closed**, không tắt xác minh để kết nối |
| TLS protocol/cipher mismatch | Không có tập thuật toán chung | Sửa chính sách tương thích có chủ đích; không bật lại cipher yếu |
| Sai thông tin xác thực | Credential bị thu hồi hoặc token hết hạn | Cập nhật credential theo luồng an toàn; tránh retry mù |
| Thoát chủ động | Người dùng stop, ứng dụng shutdown | Đóng và **không** reconnect |

Nếu không thể phân loại chính xác từ một exception, đặt policy thận trọng: cho phép retry tạm thời có hạn mức, ghi log đủ thông tin để chẩn đoán, và không tự nới bảo mật.

## 8. Ví dụ Netty: ReconnectSupervisor bất đồng bộ

Ví dụ Java sau thể hiện **một supervisor cho một endpoint**, được tuần tự hóa trạng thái trên **một EventLoop điều khiển** (`owner`). Kết nối I/O có thể thuộc EventLoop khác trong cùng `EventLoopGroup`, nên mọi callback từ Channel được đưa về `owner` trước khi sửa state.

Các tham số minh họa:

- TCP connect timeout: 5 giây (đặt trên Bootstrap).
- TLS handshake timeout: 10 giây (đặt trên `SslHandler`).
- Delay nền: 250 ms, backoff cap: 30 giây, full jitter.
- Dừng sau 12 lỗi liên tiếp hoặc một outage episode dài 10 phút.
- Chỉ reset bộ đếm khi Channel đã READY ít nhất 30 giây.

### 8.1. ReconnectSupervisor: kiểm soát một attempt và một timer

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

final class ReconnectSupervisor {
    private static final long BASE_MS = 250L;
    private static final long MAX_BACKOFF_MS = 30_000L;
    private static final int MAX_CONSECUTIVE_FAILURES = 12;
    private static final long MAX_OUTAGE_NS =
        TimeUnit.MINUTES.toNanos(10);
    private static final long STABLE_NS =
        TimeUnit.SECONDS.toNanos(30);

    private final Bootstrap bootstrap;
    private final EventLoop owner;
    private final String host;
    private final int port;

    // Tất cả field dưới đây chỉ đọc/ghi trên owner EventLoop.
    private boolean running;
    private boolean connecting;
    private Channel candidate;
    private Channel active;
    private ScheduledFuture<?> retryTimer;
    private long generation;
    private long readySinceNanos;
    private long outageSinceNanos;
    private int consecutiveFailures;

    ReconnectSupervisor(Bootstrap bootstrap, EventLoop owner,
                        String host, int port) {
        this.bootstrap = bootstrap;
        this.owner = owner;
        this.host = host;
        this.port = port;
    }

    void start() {
        owner.execute(() -> {
            if (running) return;
            running = true;
            connecting = false;
            consecutiveFailures = 0;
            outageSinceNanos = System.nanoTime();
            connectOnce();
        });
    }

    void stop() {
        // Phải gọi trước khi shutdown EventLoopGroup.
        owner.execute(() -> {
            running = false;
            generation++; // Vô hiệu hóa callback của attempt cũ.

            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }

            Channel oldActive = active;
            Channel oldCandidate = candidate;
            active = null;
            candidate = null;
            connecting = false;

            if (oldActive != null) oldActive.close();
            if (oldCandidate != null
                    && oldCandidate != oldActive) {
                oldCandidate.close();
            }
        });
    }

    // Chỉ chạy trên owner EventLoop.
    private void connectOnce() {
        if (!running || connecting
                || active != null || retryTimer != null) {
            return;
        }

        connecting = true;
        long token = ++generation;
        final ChannelFuture connectFuture;

        try {
            // Không sync()/await(); đây là thao tác bất đồng bộ.
            connectFuture = bootstrap.connect(host, port);
        } catch (RuntimeException setupFailure) {
            connecting = false;
            scheduleRetry();
            return;
        }

        Channel channel = connectFuture.channel();
        candidate = channel;

        channel.closeFuture().addListener(ignored ->
            owner.execute(() -> onClosed(token, channel)));

        connectFuture.addListener((ChannelFutureListener) future ->
            owner.execute(() -> onTcpConnect(token, future)));
    }

    private void onTcpConnect(long token, ChannelFuture future) {
        Channel channel = future.channel();

        if (!running || token != generation
                || candidate != channel) {
            channel.close(); // Callback từ attempt đã lỗi thời.
            return;
        }

        if (!future.isSuccess() || !channel.isActive()) {
            failedCandidate(channel);
            return;
        }

        SslHandler tls =
            channel.pipeline().get(SslHandler.class);

        if (tls == null) {
            activate(token, channel); // TCP thuần.
            return;
        }

        // TLS phải bắt tay và xác minh thành công trước READY.
        tls.handshakeFuture().addListener(handshake ->
            owner.execute(() -> {
                if (!running || token != generation
                        || candidate != channel) {
                    channel.close();
                    return;
                }

                if (handshake.isSuccess() && channel.isActive()) {
                    activate(token, channel);
                } else {
                    failedCandidate(channel);
                }
            }));
    }

    private void activate(long token, Channel channel) {
        if (!running || token != generation
                || candidate != channel) {
            channel.close();
            return;
        }

        candidate = null;
        connecting = false;
        active = channel;
        readySinceNanos = System.nanoTime();

        // Phát tín hiệu READY cho tầng ứng dụng ở đây.
        // Nếu protocol còn login/handshake riêng,
        // chỉ activate SAU khi bước đó thành công.
    }

    private void onClosed(long token, Channel channel) {
        if (!running || token != generation) {
            return;
        }

        if (candidate == channel) {
            // Đã đóng trước khi TCP/TLS handshake xong.
            failedCandidate(channel);
            return;
        }

        if (active != channel) {
            return; // Không được đóng/xóa phiên khác.
        }

        active = null;

        long readyDuration =
            System.nanoTime() - readySinceNanos;
        if (readyDuration >= STABLE_NS) {
            // Thành công ổn định: bắt đầu episode lỗi mới.
            consecutiveFailures = 0;
            outageSinceNanos = System.nanoTime();
        }

        scheduleRetry();
    }

    private void failedCandidate(Channel channel) {
        if (candidate != channel) return;

        candidate = null;
        connecting = false;
        channel.close();
        scheduleRetry();
    }

    private void scheduleRetry() {
        if (!running) return;

        consecutiveFailures++;
        long outageNanos =
            System.nanoTime() - outageSinceNanos;

        if (consecutiveFailures
                    >= MAX_CONSECUTIVE_FAILURES
                || outageNanos >= MAX_OUTAGE_NS) {
            // Terminal: phát metric/alert OFFLINE ở tầng cao.
            running = false;
            return;
        }

        long ceiling = BASE_MS;
        for (int i = 1; i < consecutiveFailures; i++) {
            ceiling = Math.min(MAX_BACKOFF_MS, ceiling * 2L);
        }

        long delayMs =
            ThreadLocalRandom.current().nextLong(ceiling + 1L);

        retryTimer = owner.schedule(() -> {
            retryTimer = null;
            connectOnce();
        }, delayMs, TimeUnit.MILLISECONDS);
    }
}
```

**Các bất biến kỹ thuật của ví dụ:**

- `running` phân biệt kết nối chủ động với hệ thống đã `stop()`. Không reconnect sau stop.
- `connecting` và `candidate` chặn việc tạo nhiều attempt đồng thời; `retryTimer` giúp chỉ có tối đa một retry đã được schedule.
- `generation` tăng ở mỗi attempt và khi stop. Callback TCP/TLS/close giữ token; callback cũ không được thay state của attempt hiện tại.
- `active` chỉ được gán sau khi kết nối đủ điều kiện READY. Khi có TLS, kết nối chưa đủ điều kiện nếu chỉ TCP connect thành công.
- `onClosed` chỉ xử lý Channel đúng phiên; `closeFuture` của Channel cũ không làm xóa active Channel mới.
- `failedCandidate` xóa candidate **trước** khi đóng Channel, nên sự kiện `closeFuture` tiếp theo không tạo retry lần hai.
- Lịch retry dùng `EventLoop.schedule(...)`; không có `Thread.sleep()`, `sync()` hoặc `await()` chặn EventLoop.
- Kết nối READY rồi đóng quá nhanh vẫn tăng `consecutiveFailures`, hạn chế flapping.
- Khi đã vượt ngân sách, chuyển sang terminal OFFLINE. Không âm thầm khởi động thêm attempt.

**Phạm vi mẫu:** đây là code học thuật tập trung vào chính sách reconnect. Trong production cần thêm callback trạng thái cho ứng dụng, phân loại lỗi terminal như chứng chỉ TLS sai, giám sát/trace, quản lý deadline kết nối và app handshake, kiểm soát retry budget ở cấp node, và shutdown có kiểm soát. Các lời gọi `owner.execute(...)` cũng có thể bị từ chối nếu EventLoopGroup đã shutdown; hãy thực hiện `stop()` và chờ đóng tài nguyên **trước** khi shutdown group, đồng thời có handler lỗi lifecycle ở cấp ứng dụng.

### 8.2. Khởi tạo Bootstrap và TLS client

Một cách thiết lập pipeline Netty 4.1 cho TCP dạng dòng qua TLS:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLParameters;
import java.nio.charset.StandardCharsets;

String host = "api.example.com";
int port = 443;

NioEventLoopGroup ioGroup = new NioEventLoopGroup(2);
SslContext tlsContext = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .build();

Bootstrap bootstrap = new Bootstrap()
    .group(ioGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            SslHandler ssl = tlsContext.newHandler(
                channel.alloc(), host, port);

            // JSSE: xác minh hostname/SAN của peer.
            SSLParameters params = ssl.engine().getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            ssl.engine().setSSLParameters(params);
            ssl.setHandshakeTimeoutMillis(10_000L);

            channel.pipeline().addLast("tls", ssl);
            channel.pipeline().addLast("frame",
                new LineBasedFrameDecoder(8 * 1024));
            channel.pipeline().addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8));
            channel.pipeline().addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8));

            // Thêm handler nghiệp vụ cho TỪNG Channel ở đây.
            // Handler không gửi request khi mới channelActive;
            // chờ supervisor phát READY sau TLS handshake.
        }
    });

ReconnectSupervisor reconnect =
    new ReconnectSupervisor(bootstrap, ioGroup.next(), host, port);
reconnect.start();

// Trong shutdown của ứng dụng:
// 1. reconnect.stop();
// 2. Chờ thao tác stop/đóng Channel hoàn tất theo lifecycle;
// 3. ioGroup.shutdownGracefully() và chờ từ thread ngoài EventLoop.
```

Ví dụ endpoint `api.example.com:443` chỉ là tên minh họa; giao thức thực tế phải tương thích server. Phần `LineBasedFrameDecoder` dành cho **protocol dòng tự định nghĩa**, không phải HTTP mặc định chỉ vì dùng cổng 443. Với HTTP/2 hoặc WebSocket, thay pipeline/handshake tương ứng.

Không sử dụng `InsecureTrustManagerFactory` hoặc tắt hostname verification để xử lý lỗi TLS. Nếu dùng CA nội bộ, hãy cấp đúng trust store và triển khai chính sách xác minh danh tính. Với provider khác JDK, kiểm tra cơ chế endpoint identification mà engine thực sự hỗ trợ.

### 8.3. Hai giới hạn code mẫu không tự bảo đảm

**Một:** code tập trung vào kết nối; nó **không cung cấp API gửi dữ liệu offline**. Tầng ứng dụng phải quyết định fail fast hoặc dùng queue hữu hạn khi chưa READY. Không tự đưa hàng nghìn `Channel.write(...)` vào một Channel chưa handshake.

**Hai:** trạng thái controller được cập nhật trên `owner`, nhưng `ChannelFuture` của connect và `SslHandler.handshakeFuture()` có thể hoàn tất trên EventLoop khác. Chuyển callback về `owner` tránh data race. Nếu EventLoopGroup đang shutdown, cần thiết kế vòng đời riêng để xử lý các callback bị từ chối.

## 9. Vì sao single-flight và generation guard quan trọng?

Không chỉ cần delay ngẫu nhiên. Một lỗi thường thấy:

```text
Attempt A được bắt đầu, TCP connect đang chờ.
Timeout ứng dụng kích hoạt attempt B.
Attempt B thành công, cài Channel B làm active.
Attempt A hoàn thành muộn và ghi đè Channel B.
Channel A lại đóng, callback xóa active bất kể owner.
```

Đây là race **stale callback**.

### 9.1. Cách chống

- Mỗi attempt nhận một `generation/token` tăng đơn điệu.
- Chỉ callback của attempt hiện hành mới được mutate controller.
- Mọi callback giữ tham chiếu tới **đúng Channel** và không tự truy cập một biến global “latest channel” để đóng bừa.
- `stop()` tăng generation, hủy timer và đóng cả candidate/active.
- Khi kết nối có TLS/app handshake, attempt vẫn đang **CONNECTING/HANDSHAKING**, chưa được active cho đến khi sẵn sàng.
- Sau khi reconnect, pending request của Channel cũ phải thuộc session cũ; không chuyển response cũ vào pending map mới chỉ vì cùng request ID.

Generation không thay thế auth, session hoặc idempotency. Nó chỉ bảo vệ **ownership của lifecycle** phía client.

## 10. Heartbeat và phát hiện kết nối nửa mở

Khi dây mạng bị đứt âm thầm, Channel có thể vẫn báo active trong một thời gian. Reconnect chỉ bắt đầu khi ứng dụng **phát hiện** lỗi.

Cơ chế phát hiện có thể gồm:

- TCP keepalive (thường có chu kỳ dài; tùy OS).
- `IdleStateHandler` của Netty để phát hiện thời gian không đọc/ghi.
- Ping/Pong theo protocol (ví dụ WebSocket control frames).
- Heartbeat ứng dụng có sequence/timeout rõ ràng.
- Request deadline, write timeout và kết quả health check.

`IdleStateHandler` phát ra các sự kiện idle theo thời gian, **không tự chứng minh peer đã chết**. Cần quy tắc: gửi Ping ở một thời điểm, đợi Pong hợp lệ trong deadline, rồi đóng Channel nếu không hồi đáp. Khi close xảy ra, `closeFuture` kích hoạt state machine reconnect.

Ví dụ khung cấu hình:

```java
import io.netty.handler.timeout.IdleStateHandler;
import java.util.concurrent.TimeUnit;

// Trong pipeline; handler nghiệp vụ phải xử lý IdleStateEvent
// và gửi heartbeat/đóng theo protocol.
channel.pipeline().addLast(
    "idle",
    new IdleStateHandler(60, 20, 0, TimeUnit.SECONDS)
);
```

Không gửi Ping liên tục vô hạn khi upstream quá tải. Heartbeat cũng cần giới hạn in-flight và timeout; nếu qua TLS/WebSocket, dùng control frame thích hợp theo giao thức.

## 11. Xử lý request đang chờ và dữ liệu khi offline

Vấn đề lớn nhất không chỉ là “kết nối lại”, mà là **việc gì xảy ra với các yêu cầu đã gửi nhưng chưa có phản hồi**.

| Loại dữ liệu/yêu cầu | Chính sách gợi ý |
| --- | --- |
| Truy vấn đọc idempotent | Fail request cũ rồi retry có giới hạn nếu còn deadline |
| Lệnh tạo đơn/chuyển tiền | Không retry mù; dùng idempotency key, status lookup hoặc reconciliation |
| Telemetry best-effort | Cho phép drop/coalesce có metric; bounded queue |
| Event log bắt buộc giao đủ | Lưu bền vững, sequence/offset, ACK và replay |
| Dashboard latest-state | Giữ trạng thái mới nhất, thay các cập nhật cũ |
| Subscription WebSocket | Sau reconnect, subscribe lại; đối chiếu offset/snapshot để tránh khoảng trống |

### 11.1. Không nhầm ba sự kiện

- `writeAndFlush` complete thành công: Netty/transport đã hoàn tất thao tác ghi tương ứng; **không** chứng minh server đã xử lý nghiệp vụ.
- Kết nối đứt: không chứng minh request chưa được thực thi.
- Kết nối mới READY: không có nghĩa request đang chờ ở kết nối cũ tự chuyển sang kết nối mới.

Trong RPC/client có correlation ID, mỗi ConnectionSession cần pending map riêng hoặc correlation key `(epoch, requestId)`. Khi Channel cũ đóng, fail và dọn pending/timer theo policy. Phản hồi đến muộn của phiên cũ không được hoàn tất request mới.

### 11.2. Hàng đợi offline phải hữu hạn

Nếu chọn buffer offline, cần đặt:

1. Max item và max bytes, tính cả payload đã schedule nhưng chưa vào queue.
2. Tuổi tối đa/deadline để loại request đã quá hạn.
3. Chính sách khi đầy: reject, coalesce, drop hoặc store-and-forward phù hợp nghiệp vụ.
4. Thứ tự và retry semantics sau reconnect; không đẩy toàn bộ queue trong một vòng EventLoop.
5. Điều tiết outbound theo `Channel.isWritable()`, `WriteBufferWaterMark` và các quota còn lại.

**Sai:** tạo `ByteBuf` cho 100.000 message trong lúc offline và giữ vô thời hạn. Ngoài heap, direct memory và reference count có thể làm quá tải node.

## 12. Kết hợp reconnect với backpressure

Một Channel vừa kết nối lại có thể nhận rất nhiều message offline cùng lúc. Nếu ứng dụng gọi `writeAndFlush()` không kiểm tra tải, outbound buffer có thể phình ra ngay sau READY.

```mermaid
flowchart LR
    A[Offline queue bounded] --> B{Channel READY?}
    B -->|Không| C[Fail fast hoặc giữ theo TTL]
    B -->|Có| D{isWritable + quota còn?}
    D -->|Có| E[Gửi một batch hữu hạn]
    D -->|Không| F[Đợi writability/credit]
    E --> G[Write futures + ACK ứng dụng]
    G --> H[Cập nhật quota, drain tiếp]
```

- `WriteBufferWaterMark` đánh dấu channel có/không writable khi pending outbound byte thay đổi; **không** phải hard cap bộ nhớ.
- `channelWritabilityChanged` cho phép tiếp tục drain queue một cách event-driven.
- Nếu dùng `EventLoop.schedule` hoặc `execute` để đưa hàng loạt task mới, phải đặt quota **trước khi schedule**; task queue cũng có thể tích tụ.
- Nếu phía server vừa hồi phục, nên tránh cùng lúc gửi burst retry lớn làm server lại quá tải. Có thể điều tiết batch, token bucket hoặc gửi theo ACK/credit.
- Chọn policy cho `ByteBuf`: retained/copy/release đúng vòng đời; không dùng lại buffer đã giao ownership cho Netty.

## 13. Timeout, backoff và deadline phải độc lập

Ba loại timeout dễ bị nhầm:

| Thành phần | Mục đích |
| --- | --- |
| Connect timeout | Một attempt không chờ TCP connect mãi |
| Handshake/application readiness timeout | Không treo vô hạn khi TLS/login chưa hoàn tất |
| Request deadline | Một yêu cầu nghiệp vụ không kéo dài qua nhiều reconnect vô hạn |

Thêm **retry backoff delay** là thời gian chờ giữa các attempt. Không coi delay đó là thay thế timeout.

Ví dụ timeline:

```text
T0      Bắt đầu connect attempt #1
T0+5s   TCP connect timeout
        Chọn full jitter từ ceiling=250 ms
T0+...  Attempt #2 bắt đầu
        TCP OK, TLS handshake chờ tối đa 10 s
        TLS fail vì lỗi mạng tạm thời
        Chọn full jitter từ ceiling=500 ms
...
T0+...  Nếu đủ 12 lỗi hoặc outage >10 phút: dừng
```

Một request có deadline 15 giây không nên bị giữ đợi đến 10 phút chỉ vì controller chưa kết luận hết retry budget. Request deadline **cấp ứng dụng** phải được thực thi độc lập.

Nếu connect handshake thất bại do chứng chỉ không tin cậy, không đợi hết 12 attempt rồi mới công nhận lỗi cấu hình. Lớp phân loại lỗi nên cho phép **terminal fail ngay**, đồng thời phát thông tin chẩn đoán không chứa secret.

## 14. Thay đổi endpoint và failover

Trong môi trường có nhiều upstream, có thể dùng:

- DNS/service discovery cập nhật endpoint.
- Load balancer hoặc danh sách server thay thế.
- Circuit breaker theo endpoint riêng.
- Chính sách tránh endpoint vừa thất bại khi còn endpoint khác khỏe.

Không reset retry budget bằng cách chuyển qua lại vô hạn giữa nhiều endpoint. Nếu có danh sách endpoint, cần limit **tổng số attempt**, số concurrent connects và thời gian outage toàn client.

Khi đổi endpoint trong lúc attempt cũ đang kết nối:

1. Tăng generation hoặc thay token epoch.
2. Cancel retry timer, đóng candidate và Channel active không còn hợp lệ nếu policy yêu cầu.
3. Chọn target mới và tạo attempt mới theo budget.
4. Bỏ qua callback cũ khi chúng đến muộn.
5. Với TLS, xác minh hostname của **endpoint thực sự được chọn** và SNI tương ứng; không dùng trust-all.

Trường hợp các upstream cùng làm việc với trạng thái nghiệp vụ, failover cần tính cả khả năng dữ liệu replica chưa đồng bộ. TCP reconnect thành công không tự bảo đảm consistency hoặc quyền truy cập dữ liệu.

## 15. Giám sát và vận hành

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `reconnect_attempt_total` | Tần suất thử lại theo loại lỗi? |
| `reconnect_success_total` | Bao nhiêu attempt đạt READY? |
| `reconnect_terminal_total` | Bao nhiêu client hết budget hoặc gặp lỗi không retry? |
| `connect_latency_ms` | TCP connect mất bao lâu? |
| `tls_handshake_latency_ms` | TLS handshake có bất thường không? |
| `reconnect_delay_ms` histogram | Backoff/jitter thực tế phân bố ra sao? |
| `connection_uptime_ms` | Có hiện tượng flapping không? |
| `active_channels`, `connecting_channels` | Có rò Channel hoặc nhiều attempt cùng lúc không? |
| `offline_queue_bytes`, `offline_queue_items` | Dữ liệu tích tụ trong outage? |
| `pending_requests` và deadline exceeded | Request cũ có bị kẹt? |
| `channels_unwritable` | Backpressure ngay sau reconnect? |
| `eventloop_lag_ms`, heap/direct memory/RSS | Retry có làm nghẽn I/O hoặc hết RAM? |

Ghi log có phân loại attempt, endpoint, generation và nguyên nhân lỗi ở mức phù hợp. Tránh dùng ID attempt hoặc Channel làm nhãn metric cardinality cao; giữ thông tin chi tiết trong log/tracing có kiểm soát.

Khi một cụm upstream đồng loạt phục hồi, theo dõi tải TLS, số accept, latency và lỗi từ chối để đánh giá hiệu quả jitter ở cấp toàn hệ thống.

## 16. Kiểm thử reconnect với Netty

`EmbeddedChannel` hữu ích để kiểm tra pipeline, handler và lifecycle của logic gần Channel. Tuy nhiên, nó **không thay thế** integration test thực cho DNS, connect timeout, TLS handshake, TCP half-open, routing và network partition.

### 16.1. Các ca kiểm thử cốt lõi

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| TCP connect lỗi một lần rồi thành công | Có delay đã schedule; không busy loop |
| Lỗi liên tiếp | Ceiling tăng theo exponential, không vượt cap |
| Nhiều client lỗi cùng lúc | Jitter tạo lịch thử lại phân tán |
| Đạt 12 lỗi liên tiếp | Dừng tạo attempt mới |
| Quá 10 phút không phục hồi ổn định | Chuyển OFFLINE theo budget |
| Kết nối READY hơn 30 giây rồi mất | Bộ đếm được reset cho outage episode mới |
| READY rồi đóng sau 100 ms lặp lại | Backoff tăng, không reset sau mỗi TCP connect |
| Gọi `start()` hai lần | Vẫn chỉ có một attempt hiện hành |
| Gọi `stop()` khi retry timer đang chờ | Timer hủy, không có connect mới |
| Gọi `stop()` khi TCP connect đang chờ | Callback cũ không activate được Channel |
| TLS handshake thất bại | Không thông báo READY hoặc gửi request |
| Chứng chỉ TLS sai danh tính | Fail closed; không tắt xác minh |
| Attempt A hoàn thành sau attempt B | Generation guard loại callback A |
| Channel cũ đóng sau khi B READY | Không xóa nhầm Channel B |
| Mạng hồi phục nhưng client gửi burst offline | Quota/writability chặn backlog vô hạn |
| Pending request thuộc phiên cũ | Future timeout/fail đúng, không ghép response sang phiên mới |

### 16.2. Cách kiểm thử thời gian và jitter

Không nên viết unit test phụ thuộc `Thread.sleep(500)` rồi suy luận delay đúng. Với controller production, có thể tách:

- `BackoffPolicy`: hàm thuần tính ceiling/delay từ số lỗi.
- `RandomSource`: generator có thể cố định giá trị cho test.
- `Clock/Ticker`: nguồn monotonic time để kiểm thử thời gian ổn định.
- `Scheduler`: giao diện đặt lịch có thể ghi nhận delay mà chưa đợi thời gian thực.

Các bất biến để assert:

```text
0 <= delay <= cappedCeiling(failureCount)
cappedCeiling(n+1) >= cappedCeiling(n)
cappedCeiling(n) <= maxBackoff
activeAttemptCount <= 1
scheduledRetryTimerCount <= 1
stop() => no further reconnect attempts
staleGeneration => no modification of active Channel
```

Code `ReconnectSupervisor` ở trên dùng `System.nanoTime()`, `ThreadLocalRandom` và Netty scheduler trực tiếp cho dễ đọc. Với test cần deterministic, hãy **inject clock, jitter và scheduler** thay vì cố điều khiển thời gian bằng sleep.

### 16.3. Integration test bằng socket thật

1. Dùng server TCP/TLS thử nghiệm trên cổng có thể bật/tắt.
2. Bắt đầu client khi server chưa chạy; quan sát các attempt, delay và giới hạn.
3. Mở server; xác nhận client đạt READY một lần.
4. Đóng server đột ngột, rồi khởi động lại nhiều lần để kiểm tra flapping.
5. Mô phỏng drop network thay vì TCP close, kiểm tra heartbeat phát hiện lỗi.
6. Thử TLS certificate sai/đổi CA rồi xác nhận cơ chế fail closed.
7. Gửi dữ liệu vào offline queue bounded, kiểm tra lúc reconnect không có write burst gây OOM.
8. Dừng client trong lúc đang connect và trong lúc đang chờ timer; xác nhận không còn reconnect ngoài ý muốn.

Cần kiểm tra cả **phục hồi sau lỗi** và **hệ thống không phục hồi**. Trường hợp sau đặc biệt quan trọng để phát hiện vòng lặp vô hạn, timer leak và queue không giới hạn.

## 17. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Sửa thế nào? |
| --- | --- | --- |
| Retry ngay lập tức sau mỗi lỗi | Busy loop và retry storm | Backoff + jitter |
| Chỉ có max delay, không có max attempt | Retry vô hạn | Ngân sách số lỗi/thời gian |
| Dùng `Thread.sleep()` trên EventLoop | Chặn I/O của nhiều Channel | `EventLoop.schedule()` |
| Gọi `connect().sync()` trong callback Netty | Có thể block/deadlock | `ChannelFutureListener` |
| Không giới hạn số attempt đồng thời | Nhiều kết nối cùng sống, race | Single-flight state machine |
| Chỉ dùng boolean `connected` | Callback cũ ghi đè state mới | Generation/token + owner Channel |
| Đánh dấu READY ngay khi TCP connect xong | TLS/login có thể chưa hoàn thành | Gating theo handshake |
| Reset failures ngay khi connect TCP thành công | Hot reconnect khi server accept rồi close | Reset sau healthy/stable interval |
| Retry TLS khi CA không tin cậy bằng trust-all | Mất an toàn MITM | Fail closed, sửa chứng chỉ/trust store |
| Không hủy timer khi stop | Kết nối tự mọc lại sau shutdown | Cancel timer, tăng generation |
| Không giới hạn offline queue | RAM và direct memory tăng | Quota byte/count và deadline |
| Gửi toàn bộ queue ngay khi reconnect | Outbound buffer tăng, server quá tải | Batch bounded, `isWritable()` |
| Retry request giao dịch bất kể side effect | Trùng giao dịch/đơn hàng | Idempotency key, ACK/status query |
| Quên xử lý request pending của Channel cũ | Future treo, response stale | Session theo Channel/epoch, cleanup |
| Dùng EventLoop shutdown trước stop | Timer/callback bị từ chối, khó dọn tài nguyên | Shutdown theo thứ tự lifecycle |
| Không có metric về flapping | Khó phát hiện kết nối “thành công” nhưng đóng ngay | Uptime, reason, delay histogram |

## 18. Checklist triển khai

Trước khi đưa reconnect vào production, bảo đảm:

1. Mỗi endpoint logic có một controller với state machine và **single-flight attempt**.
2. TCP connect, TLS và application handshake có timeout, xác minh danh tính và readiness riêng.
3. Backoff exponential được cap, có jitter và **ngân sách số lần lẫn thời gian outage**.
4. Reset lỗi sau kết nối đủ ổn định, không reset ngay mỗi lần TCP connect.
5. Callback từ attempt/Channel cũ bị loại bởi generation/identity guard.
6. `stop()` hủy timer, đóng candidate/active và ngăn reconnect sau shutdown.
7. Pending request/offline queue có giới hạn, cleanup và retry theo đúng semantics nghiệp vụ.
8. Outbound drain có quota, tôn trọng writability và không blocking EventLoop.
9. Có log/metric phân loại lỗi kết nối, TLS, flapping, retry budget exhausted.
10. Có unit test thời gian deterministic và integration test mạng/TLS thật.

## 19. Câu hỏi tự kiểm tra

1. Vì sao giới hạn backoff ở 30 giây không đủ để ngăn retry vô hạn?
2. Full jitter khác equal jitter thế nào? Khi nào muốn thêm delay floor?
3. Tại sao cần giữ cả connect timeout lẫn handshake timeout?
4. Vì sao TCP connect thành công chưa đủ để chuyển state sang READY nếu dùng TLS?
5. Nếu Channel vừa active rồi đóng ngay, vì sao không nên reset backoff?
6. Vai trò của `generation` là gì khi attempt A hoàn thành sau khi attempt B đã được chọn?
7. Khi client `stop()` trong lúc timer đang chờ, cần làm gì để callback cũ không tạo kết nối mới?
8. Phân biệt lỗi mạng có thể retry với lỗi CA/hostname certificate invalid.
9. Khi một request chuyển tiền không nhận response rồi client reconnect, có nên gửi lại ngay không?
10. Nếu offline queue có giới hạn nhưng EventLoop task queue đang vô hạn, còn nguy cơ memory pressure không?
11. Dùng `IdleStateHandler` có tự chứng minh peer đã chết không?
12. Vì sao phải đo cả uptime của Channel lẫn số lần connect thành công?
13. Làm sao viết test cho jitter và retry budget mà không dùng `Thread.sleep()`?
14. Điều gì cần bổ sung nếu protocol cho phép nhiều upstream endpoint để failover?

## 20. Tài liệu tham khảo

- **Netty 4.1 API:** `Bootstrap`, `ChannelFuture`, `ChannelFutureListener`, `Channel.closeFuture()`, `EventLoop.schedule()`, `ChannelOption.CONNECT_TIMEOUT_MILLIS`.
- **Netty 4.1 API:** `SslHandler.handshakeFuture()`, `IdleStateHandler`, `Channel.isWritable()`, `WriteBufferWaterMark`, `EmbeddedChannel`.
- **Java concurrency:** `ScheduledFuture`, `ThreadLocalRandom`, `TimeUnit` và monotonic clock qua `System.nanoTime()`.
- **Mô hình retry:** exponential backoff, full/equal/decorrelated jitter, retry budget, circuit breaker, single-flight và idempotency.
- **TLS:** nguyên tắc kiểm tra chứng chỉ, hostname và không hạ cấu hình bảo mật để “chữa” lỗi handshake.

> **Ghi nhớ:** Reconnect an toàn không phải là “gọi `connect()` thêm lần nữa”. Nó là một **vòng đời bất đồng bộ có kiểm soát**: đúng thời điểm thử lại, ngẫu nhiên hóa lịch, giới hạn số lần/thời gian, xác minh readiness, loại callback lỗi thời và không để dữ liệu tiếp tục tích tụ khi đường truyền chưa hồi phục.
