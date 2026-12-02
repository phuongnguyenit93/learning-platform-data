# Theo dõi handshake, DNS, connect và reconnect

## 1. Quan sát đúng một vòng đời kết nối Netty

Một client dùng Netty có thể báo “không kết nối được” dù nguyên nhân thực tế nằm ở nhiều giai đoạn khác nhau: DNS không phân giải được tên, TCP connect bị từ chối, TLS handshake thất bại vì chứng chỉ, hoặc kết nối đã sẵn sàng nhưng bị đóng liên tục và phải reconnect. Nếu chỉ log `channelActive()` và `channelInactive()`, kỹ sư khó xác định lỗi nằm ở đâu, kéo dài bao lâu và ảnh hưởng bao nhiêu phiên.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, Netty cung cấp các thành phần bất đồng bộ như `Bootstrap`, `EventLoop`, `Channel` và `ChannelPipeline`. Quan sát hệ thống cần đo riêng từng thao tác bất đồng bộ, xác định kết quả và lý do lỗi, rồi liên kết chúng thành một lần kết nối có thể truy vết. Đặc biệt, **TCP connect thành công không đồng nghĩa TLS handshake hoặc xác thực ứng dụng đã thành công**.

Một vòng đời phổ biến với TCP client có TLS:

```mermaid
flowchart LR
    A["Bắt đầu attempt"] --> B["DNS lookup"]
    B -->|"resolve OK"| C["TCP connect"]
    C -->|"connect OK"| D["TLS handshake"]
    D -->|"handshake OK"| E["Ứng dụng sẵn sàng"]
    E --> F["Mất mạng / peer close / shutdown"]
    B -->|"fail"| G["Phân loại lỗi"]
    C -->|"fail"| G
    D -->|"fail"| G
    F --> G
    G --> H["Backoff + jitter"]
    H --> I["Reconnect attempt mới"]
    I --> B
```

Nếu ứng dụng có bước đăng nhập, thương lượng protocol version hoặc gửi lời chào sau TLS, cần thêm **application handshake** thành pha độc lập. Chỉ đặt trạng thái `READY` sau khi hoàn tất tất cả những bước mà nghiệp vụ yêu cầu.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đo và diễn giải thời gian DNS, TCP connect, TLS handshake, thời gian tới `READY` và mỗi lần reconnect.
2. Gắn log, metric, trace vào đúng sự kiện Netty mà không chặn `EventLoop`.
3. Phân biệt lỗi DNS/TCP/TLS/application với mất kết nối sau khi đã `READY`.
4. Quản lý attempt ID, timer và callback trong quá trình reconnect để tránh đếm trùng.
5. Thiết kế dashboard, cảnh báo và phép thử cho toàn bộ chu trình kết nối.

## 2. Xác định ranh giới của từng pha

| Pha | Mốc bắt đầu | Mốc kết thúc quan sát được | Số đo nên ghi |
| --- | --- | --- | --- |
| DNS | Gọi API resolve async | DNS `Future` hoàn tất thành công/thất bại | `dns.lookup.duration`, outcome, loại lỗi |
| TCP connect | Gọi `Bootstrap.connect(...)` với địa chỉ đã resolve | `ChannelFuture` của connect hoàn tất | `tcp.connect.duration`, outcome |
| TLS handshake | TCP đã kết nối và `SslHandler` bắt đầu bắt tay | `SslHandler.handshakeFuture()` hoàn tất hoặc `SslHandshakeCompletionEvent` | `tls.handshake.duration`, outcome |
| Application handshake | Gửi/thực hiện thủ tục xác thực/thương lượng ứng dụng | Peer xác nhận đúng protocol | `app.handshake.duration`, outcome |
| Ready/session | Toàn bộ các pha bắt buộc đã hoàn tất | Channel đóng hoặc ứng dụng ngừng phục vụ | `session.duration`, số session active |
| Reconnect | Quyết định thử lại sau một lần lỗi/đóng | Attempt kế tiếp bắt đầu; hoặc đạt `READY` theo mục tiêu | `reconnect.delay`, attempts, time-to-recover |

Thời gian của một pha là **khoảng chênh lệch giữa hai sự kiện**; dùng `System.nanoTime()` để tính elapsed time vì đây là nguồn đo đơn điệu. Sử dụng thời gian UTC (ví dụ `Instant.now()`) cho timestamp của log để dễ ghép với hệ thống khác, nhưng không lấy hai timestamp đồng hồ tường trừ nhau để đo latency: đồng hồ có thể bị chỉnh bởi NTP.

Một số phân biệt quan trọng:

- `CONNECT_TIMEOUT_MILLIS` giới hạn một thao tác TCP connect; nó **không** tự giới hạn bước DNS trước đó hoặc bước TLS sau đó.
- Một `InetSocketAddress` đã được resolve không phải thực hiện DNS nữa trong lời gọi TCP connect. Nếu tạo một `InetSocketAddress(host, port)` theo cách đồng bộ ở sai vị trí, bước DNS có thể diễn ra trước lúc bắt đầu đo connect và dễ làm nghẽn luồng gọi.
- Thời gian `dns.resolve` có thể bao gồm cache hit hoặc xếp hàng nội bộ; **không phải mọi lần đo đều là một truy vấn DNS trên mạng**.
- `channelActive()` thường tương ứng channel TCP active. Khi dùng `SslHandler`, trạng thái này chưa bảo đảm phiên TLS đã được xác thực.
- TLS handshake hoàn tất cũng chưa cho biết dịch vụ nghiệp vụ sẵn sàng. Lỗi xác thực ứng dụng cần có nhãn lỗi riêng.

## 3. Chuẩn hóa tên sự kiện và danh tính

Một bản ghi quan sát nên có các trường:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `endpoint` | Tên logic của upstream, ít giá trị phân biệt | `orders-primary` |
| `attempt_id` | ID duy nhất trong phạm vi tiến trình/connection manager | `7642` |
| `channel_id` | ID của `Channel` khi đã được tạo | `8fd21a9e` |
| `phase` | `dns`, `tcp_connect`, `tls_handshake`, `ready`, `closed`, `reconnect` | `tls_handshake` |
| `outcome` | `success`, `failure`, `timeout`, `cancelled` | `timeout` |
| `duration_ms` | Elapsed time của pha, có đơn vị | `125` |
| `error_type` | Loại ngoại lệ hoặc loại lỗi đã chuẩn hóa | `ConnectTimeoutException` |
| `retry_index` | Số lần thử kể từ đợt mất kết nối hiện tại | `3` |
| `retry_delay_ms` | Thời gian trì hoãn được lên lịch | `2085` |
| `tls_protocol`, `tls_cipher` | Chi tiết TLS sau khi handshake thành công, nếu cần vận hành | `TLSv1.3` |

Ví dụ log cấu trúc từ một attempt thất bại:

```json
{
  "timestamp": "2026-11-30T04:00:00Z",
  "level": "WARN",
  "endpoint": "orders-primary",
  "attempt_id": 7642,
  "phase": "tcp_connect",
  "outcome": "timeout",
  "duration_ms": 5001,
  "error_type": "ConnectTimeoutException"
}
```

Đây là **ví dụ định dạng**, không phải kết quả đo thật. Một attempt có thể thất bại trước khi có channel hữu dụng (chẳng hạn DNS fail), vì vậy `attempt_id` phải được tạo **trước** bước resolve. `Channel.id()` có ích để đối chiếu log trong một phiên, nhưng không nên dùng làm danh tính xuyên nhiều lần reconnect.

**Giới hạn cardinality:** `attempt_id`, `channel_id`, IP, hostname động, request ID và exception message có thể có rất nhiều giá trị. Dùng chúng cho log hoặc thuộc tính trace khi phù hợp; **không** dùng làm label của metric Prometheus thông thường. Metric nên có các label có tập giá trị được kiểm soát như `endpoint_group`, `phase`, `outcome` và `error_category`.

## 4. Metric nào thực sự giúp chẩn đoán?

| Metric gợi ý | Loại | Ý nghĩa |
| --- | --- | --- |
| `netty_dns_lookup_duration_seconds` | Histogram | Phân bố thời gian DNS theo endpoint và outcome |
| `netty_tcp_connect_duration_seconds` | Histogram | Connect chậm hay bị timeout |
| `netty_tls_handshake_duration_seconds` | Histogram | TLS bắt tay chậm, thất bại theo nhóm lỗi |
| `netty_connection_attempts_total` | Counter | Số lần khởi tạo attempt, phân nhóm outcome |
| `netty_connection_ready_total` | Counter | Số lần chuyển thành `READY` |
| `netty_connection_active` | Gauge | Số phiên hiện đang ở trạng thái `READY` |
| `netty_connection_session_duration_seconds` | Histogram | Phiên hoạt động bao lâu trước khi đóng |
| `netty_reconnect_attempts_total` | Counter | Áp lực retry theo upstream và nguyên nhân |
| `netty_reconnect_delay_seconds` | Histogram | Backoff thực tế đã lên lịch |
| `netty_time_to_recover_seconds` | Histogram | Từ lúc mất `READY` đến khi `READY` trở lại |

Tên trên là một **schema minh họa**; nếu hệ thống đã có convention riêng, cần thống nhất prefix, đơn vị, loại metric và label trước khi triển khai. Thời gian đo có thể dùng histogram để tính p50/p95/p99 hoặc SLO; counter dùng để tính tỷ lệ lỗi trong khoảng thời gian; gauge thể hiện số kết nối hiện tại.

Đừng chỉ đo trung bình. DNS p50 10 ms nhưng p99 4 giây có thể giải thích nhiều đợt timeout. Một tỷ lệ thất bại 1% trên lưu lượng rất lớn có thể nghiêm trọng hơn 50% trên 2 lần thử. Luôn xem **số mẫu, tỷ lệ và độ trễ cùng nhau**.

## 5. Ví dụ Java Netty 4.1: instrument DNS, connect, TLS và retry

Ví dụ dưới đây tạo client TLS kết nối tới upstream. Nó minh họa rõ các pha:

- Resolve tên bằng `DnsNameResolver` bất đồng bộ trên một `EventLoop`.
- Dùng địa chỉ IP đã resolve để đo riêng thao tác `Bootstrap.connect(...)`.
- Theo dõi `SslHandler.handshakeFuture()` cho TLS.
- Đăng ký một listener `closeFuture` để lên lịch reconnect khi channel đóng.
- Dùng `attempt_id` và bảo vệ trạng thái để một attempt không lên lịch retry hai lần.
- Ghi log theo pha, giữ toàn bộ việc thay đổi trạng thái manager trên cùng một `EventLoop`.

Mã yêu cầu các module Netty 4.1 phù hợp cho transport, handler, resolver DNS và TLS (ví dụ các thành phần có trong bộ phụ thuộc Netty). Upstream phải hỗ trợ TLS trên cổng được cấu hình; ví dụ `example.org:443` chỉ minh họa kết nối và handshake, không gửi HTTP request.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.resolver.dns.DnsNameResolver;
import io.netty.resolver.dns.DnsNameResolverBuilder;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.ScheduledFuture;

import javax.net.ssl.SSLParameters;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ObservableTlsClient {
    private final EventLoopGroup group = new NioEventLoopGroup(1);
    private final EventLoop loop = group.next();
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final String host;
    private final int port;
    private final DnsNameResolver dns;
    private final SslContext tlsContext;
    private final Bootstrap bootstrap;

    // Các trường sau chỉ thay đổi trên loop.
    private long nextAttemptId;
    private int consecutiveFailures;
    private Attempt current;
    private ScheduledFuture<?> retryTimer;

    public ObservableTlsClient(String host, int port) throws Exception {
        this.host = host;
        this.port = port;
        this.dns = new DnsNameResolverBuilder(loop)
            .channelType(NioDatagramChannel.class)
            .queryTimeoutMillis(3_000)
            .build();
        this.tlsContext = SslContextBuilder.forClient().build();

        this.bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    SslHandler ssl = tlsContext.newHandler(ch.alloc(), host, port);

                    // Bật kiểm tra hostname của certificate.
                    SSLParameters params = ssl.engine().getSSLParameters();
                    params.setEndpointIdentificationAlgorithm("HTTPS");
                    ssl.engine().setSSLParameters(params);
                    ssl.setHandshakeTimeoutMillis(8_000);

                    ch.pipeline().addLast("tls", ssl);
                    ch.pipeline().addLast("transportErrors",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                System.err.println(
                                    "transport_error=" + cause.getClass().getSimpleName());
                                ctx.close();
                            }
                        });
                }
            });
    }

    public void start() {
        loop.execute(this::beginAttempt);
    }

    private void beginAttempt() {
        if (!running.get()) {
            return;
        }

        final Attempt attempt = new Attempt(++nextAttemptId);
        current = attempt;
        final long dnsStart = System.nanoTime();

        Future<InetAddress> resolution = dns.resolve(host);
        resolution.addListener(resolved -> {
            if (current != attempt || !running.get()) {
                return; // Kết quả của attempt cũ hoặc shutdown.
            }

            logDuration(attempt, "dns", dnsStart, resolved.cause());
            if (!resolved.isSuccess()) {
                scheduleRetry(attempt, "dns_failed");
                return;
            }

            InetAddress ip = (InetAddress) resolved.getNow();
            connectTcp(attempt, ip);
        });
    }

    private void connectTcp(Attempt attempt, InetAddress ip) {
        final long connectStart = System.nanoTime();
        // Địa chỉ đã resolve: connect không gộp độ trễ DNS.
        ChannelFuture connect = bootstrap.connect(new InetSocketAddress(ip, port));

        connect.addListener((ChannelFutureListener) established -> {
            if (current != attempt || !running.get()) {
                if (established.isSuccess()) {
                    established.channel().close();
                }
                return;
            }

            logDuration(attempt, "tcp_connect", connectStart,
                established.cause());
            if (!established.isSuccess()) {
                scheduleRetry(attempt, "tcp_connect_failed");
                return;
            }

            Channel channel = established.channel();
            attempt.channel = channel;

            // Tập trung reconnect tại một callback của channel đóng.
            channel.closeFuture().addListener((ChannelFutureListener) closed -> {
                if (attempt.ready) {
                    logDuration(attempt, "session", attempt.readyNanos, null);
                }
                scheduleRetry(attempt, "channel_closed");
            });

            // TCP đã sẵn sàng; TLS có thể đang bắt đầu bất đồng bộ.
            final long tlsStart = System.nanoTime();
            SslHandler ssl = channel.pipeline().get(SslHandler.class);
            ssl.handshakeFuture().addListener(handshake -> {
                if (current != attempt || !running.get()) {
                    channel.close();
                    return;
                }

                logDuration(attempt, "tls_handshake",
                    tlsStart, handshake.cause());
                if (!handshake.isSuccess()) {
                    channel.close(); // closeFuture lên lịch retry một lần.
                    return;
                }

                // Không báo READY nếu phiên đã đóng/lên lịch retry
                // trong lúc callback TLS hoàn tất.
                if (attempt.retryScheduled || !channel.isActive()) {
                    return;
                }

                attempt.ready = true;
                attempt.readyNanos = System.nanoTime();
                consecutiveFailures = 0;
                logDuration(attempt, "attempt_to_ready",
                    attempt.startedNanos, null);
                System.out.printf("attempt=%d phase=ready outcome=success%n",
                    attempt.id);
            });
        });
    }

    private void scheduleRetry(Attempt attempt, String reason) {
        if (!running.get() || current != attempt || attempt.retryScheduled) {
            return;
        }

        attempt.retryScheduled = true;
        consecutiveFailures = Math.min(consecutiveFailures + 1, 6);
        long baseMs = Math.min(30_000L,
            1_000L << Math.min(consecutiveFailures - 1, 5));
        long delayMs = ThreadLocalRandom.current()
            .nextLong(baseMs / 2, baseMs + 1);

        System.out.printf(
            "attempt=%d phase=reconnect reason=%s retry=%d delay_ms=%d%n",
            attempt.id, reason, consecutiveFailures, delayMs);

        retryTimer = loop.schedule(
            this::beginAttempt, delayMs, TimeUnit.MILLISECONDS);
    }

    private static void logDuration(
            Attempt attempt, String phase, long startNanos, Throwable error) {
        long durationMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startNanos);
        String outcome = error == null ? "success" : "failure";
        String errorType = error == null ? "none"
            : error.getClass().getSimpleName();

        System.out.printf(
            "attempt=%d phase=%s outcome=%s duration_ms=%d error_type=%s%n",
            attempt.id, phase, outcome, durationMs, errorType);
    }

    // Chỉ gọi từ luồng quản lý/main, không gọi từ EventLoop.
    public void stop() {
        running.set(false);
        loop.submit(() -> {
            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }
            if (current != null && current.channel != null) {
                current.channel.close();
            }
            dns.close();
        }).syncUninterruptibly();

        group.shutdownGracefully().syncUninterruptibly();
    }

    private static final class Attempt {
        final long id;
        final long startedNanos = System.nanoTime();
        Channel channel;
        boolean ready;
        boolean retryScheduled;
        long readyNanos;

        Attempt(long id) {
            this.id = id;
        }
    }

    public static void main(String[] args) throws Exception {
        ObservableTlsClient client = new ObservableTlsClient("example.org", 443);
        try {
            client.start();
            System.out.println("Press Enter to stop.");
            new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8))
                .readLine();
        } finally {
            client.stop();
        }
    }
}
```

### Đọc ví dụ đúng phạm vi

Đây là mẫu instrumentation tối giản dùng `System.out.printf` để người học nhìn được thời điểm và quan hệ giữa các pha; trong hệ thống thật, thay bằng structured logger, histogram/counter và tracing. Không xuất raw payload, token hay stack trace quá dài trên mỗi lần retry. Đừng gọi thao tác logging đồng bộ nặng trên EventLoop khi lưu lượng cao.

**DNS riêng biệt:** `DnsNameResolver` chạy bất đồng bộ, callback resolve thành công mới gọi `connectTcp`. Demo chọn một `InetAddress`; ứng dụng sản xuất có thể cần hỗ trợ nhiều bản ghi A/AAAA, thử địa chỉ dự phòng, IPv6/IPv4, DNS caching/TTL và chính sách kết nối đa địa chỉ. Một lần lookup thành công không bảo đảm TCP tới IP đó sẽ thành công.

**TLS được xác thực:** `SslContextBuilder.forClient()` dùng trust configuration mặc định của môi trường. Ví dụ còn bật `HTTPS` endpoint identification cho `SSLEngine` để kiểm tra hostname so với chứng chỉ, và tạo handler với tên host cho thông tin SNI khi thích hợp. Không tắt xác thực chứng chỉ chỉ để “sửa” metric handshake failure. Nếu upstream dùng mTLS, cần cấu hình client certificate riêng và quan sát lỗi bằng nhóm nguyên nhân.

**Mốc TLS:** Demo bắt đầu đếm sau khi `connectFuture` báo thành công. TLS có thể đã khởi động rất gần thời điểm đó; số đo là *khoảng từ connect-complete đến handshake-complete*, phù hợp ví dụ. Với số đo handshake chuẩn xác hơn, ghi mốc ở lúc thật sự bắt đầu bắt tay của `SslHandler` và kết thúc ở `handshakeFuture` hoặc `SslHandshakeCompletionEvent`. Không đo cả DNS+connect vào `tls_handshake_duration`.

**Retry đúng một lần:** DNS fail hoặc TCP connect fail gọi `scheduleRetry()` trực tiếp. Khi TCP đã kết nối, mọi đường TLS fail/peer close đều đóng channel và để `closeFuture` gọi `scheduleRetry()`. Cờ `retryScheduled` chặn gọi trùng. `current != attempt` và `running=false` chặn callback đến muộn của phiên cũ sau shutdown. `group` chỉ có một `EventLoop` để tuần tự hóa các field của connection manager; nếu mở rộng sang nhiều EventLoop, cần một executor quản lý riêng hoặc đồng bộ hóa nhất quán.

**Giới hạn quan trọng:** Ví dụ reconnect cho cả TLS failure nhằm minh họa quan sát pha, nhưng trong môi trường sản xuất phải **phân loại lỗi vĩnh viễn** như chứng chỉ không hợp lệ, hostname sai hoặc cấu hình xác thực sai. Các lỗi này cần dừng hoặc chuyển chính sách retry theo vận hành. Ngoài ra, demo chưa đo thời gian hồi phục của một sự cố liên tục và chưa thực hiện application handshake hay health check; phải bổ sung nếu ứng dụng cần `READY` sâu hơn TLS.

## 6. Khi nào dùng sự kiện pipeline, Future và callback?

Netty có nhiều hook quan sát cùng một kết nối, nhưng chúng phục vụ những câu hỏi khác nhau:

| Hook | Trả lời câu hỏi | Cạm bẫy |
| --- | --- | --- |
| `Bootstrap.connect(...).addListener(...)` | TCP connect thành công hay thất bại? | Không chứa thời gian DNS nếu DNS đo tách biệt |
| `channelActive()` | Channel có active ở tầng transport chưa? | Có thể active trước khi TLS xác thực xong |
| `SslHandler.handshakeFuture()` | TLS handshake hoàn tất hay gặp lỗi? | Không phải kết quả request nghiệp vụ |
| `SslHandshakeCompletionEvent` | Quan sát sự kiện bắt tay trong pipeline | Đặt vị trí handler phù hợp và tránh đếm trùng với handshake future |
| `channelInactive()` | Channel không còn active? | Không luôn cho biết nguyên nhân gốc |
| `channel.closeFuture()` | Channel đã đóng và connection manager có thể thử lại? | Đừng để nhiều nơi cùng lên lịch retry |
| `exceptionCaught(ctx, cause)` | Pipeline ghi nhận ngoại lệ nào? | Không phải mọi lần đóng đều đi qua callback này |
| `IdleStateHandler` / `IdleStateEvent` | Bao lâu không có hoạt động đọc/ghi? | Idle chưa chứng minh peer đã chết; cần heartbeat/timeout khi phù hợp |

**Không đếm một lỗi hai lần.** Nếu một kết nối TLS bị lỗi, ta có thể thấy `handshakeFuture` failed, `exceptionCaught` và `channelInactive`. Tất cả đều là sự kiện hữu ích, nhưng counter “TLS handshake failure” chỉ nên tăng **một lần trên attempt**, trong khi close là một transition riêng. Có thể dùng state machine (DNS → TCP → TLS → READY → CLOSED) và một nơi ghi metric kết quả cho mỗi pha.

Nếu dùng `SslHandshakeCompletionEvent`, đừng đặt handler ở vị trí không nhận được `userEventTriggered()` do sự kiện đã bị chặn hoặc chuyển tiếp sai. Một handler quan sát nên gọi `ctx.fireUserEventTriggered(evt)` sau khi xử lý, trừ khi giao thức có lý do rõ ràng để tiêu thụ sự kiện.

## 7. Phân loại lỗi giúp tìm đúng nơi sửa

| Biểu hiện | Nhóm lỗi có thể | Hướng xác minh |
| --- | --- | --- |
| `UnknownHostException`, NXDOMAIN, DNS query timeout | DNS, cấu hình tên, resolver, cache | Kiểm tra hostname, DNS server, TTL và tình trạng truy vấn |
| `ConnectTimeoutException` | TCP không hoàn tất trước deadline | Kiểm tra routing, firewall, upstream load, packet loss |
| `ConnectException: Connection refused` | Không có listener, port đóng hoặc peer từ chối | Kiểm tra port, deployment, readiness của upstream |
| TLS `SSLHandshakeException` | Certificate chain, trust, hostname, protocol hoặc cipher không tương thích | Kiểm tra chain, expiry, hostname, SNI, mTLS, TLS policy |
| TCP thành công, TLS timeout | Peer không phản hồi handshake, network/CPU/overload | Quan sát TLS stage và trạng thái peer, event-loop lag |
| TLS thành công, app handshake fail | Authentication, version, protocol framing | Ghi rõ mã lỗi ứng dụng, timeout và correlation ID |
| `channelInactive` sau nhiều phút `READY` | Peer đóng, idle, mất mạng, timeout ứng dụng | Đối chiếu heartbeat, read/write, timeout, error trước khi close |
| Reconnect liên tục thành công rồi đóng | Upstream không ổn định, policy idle, auth/health fail | Quan sát session lifetime và reconnect rate |

Ngoại lệ là tín hiệu để **phân loại**, không tự chứng minh nguyên nhân cuối cùng. Ví dụ timeout TCP có thể do firewall, route, upstream overload hoặc chính EventLoop bị nghẽn. Một `SSLHandshakeException` có thể bao nhiều nguyên nhân bên trong; ghi lại nhóm lỗi phù hợp và correlation với server log, nhưng tránh đưa certificate riêng, private key hoặc nội dung nhạy cảm vào log.

Một hệ thống có nhiều upstream nên có dashboard phân tách **lỗi trước READY** và **đóng sau READY**. Điều này giúp phân biệt sự cố triển khai/chứng chỉ với mạng biến động khi hoạt động.

## 8. Tracing một attempt và một vòng reconnect

Metric cho biết xu hướng; log giúp điều tra một sự kiện; distributed trace cho biết đường đi giữa các thành phần. Với client Netty, có thể tổ chức span như sau:

```text
connection.attempt  [attempt_id=7642, endpoint=orders-primary]
  dns.resolve       [status=OK, duration=12ms]
  tcp.connect       [status=OK, duration=38ms]
  tls.handshake     [status=OK, duration=71ms]
  app.handshake     [status=OK, duration=25ms]
  ready             [event]
... session active ...
connection.closed   [event, reason=peer_close]
reconnect.delay     [retry_index=1, delay_ms=850]
connection.attempt  [attempt_id=7643, ...]
```

Đoạn trên chỉ minh họa cấu trúc. Có thể chọn mỗi attempt là một span mới và dùng **span link** hoặc thuộc tính `recovery_group_id` để nối các lần thử trong cùng một đợt mất kết nối, thay vì giữ một span mở vô hạn qua nhiều ngày. Các request ứng dụng đi trên kết nối đã `READY` cần có trace context của riêng chúng; không được coi mọi request chung một TCP connection là cùng một trace nghiệp vụ.

Đặc biệt:

- Bắt đầu một attempt span **trước DNS**; kết thúc khi READY hoặc thất bại. Ghi retry delay như metric/log/event riêng.
- Với hệ thống có TLS + application auth, ghi hai bước xác thực khác nhau.
- Sampling: giữ những attempt lỗi/chậm ở tỷ lệ hợp lý; không tạo log/trace khổng lồ khi một upstream gây retry storm.
- Không đưa toàn bộ IP, hostname ngẫu nhiên, token, thông tin xác thực hoặc nội dung certificate nhạy cảm vào span attribute.
- Nếu context bắt đầu từ thread khác, chuyển nó qua callback bất đồng bộ bằng cơ chế context propagation của thư viện tracing; không kỳ vọng `ThreadLocal` tự đi theo callback trên một `EventLoop` khác.

## 9. Dashboard và cảnh báo thực tế

Một dashboard hữu ích có thể gồm các hàng sau:

| Nhóm | Biểu đồ/câu hỏi | Hành động khi bất thường |
| --- | --- | --- |
| DNS | Query count, failure rate, p95/p99 latency | Xem resolver, cache miss, upstream DNS và tên miền |
| TCP | Connect success rate, refused/timeout, latency | Xem mạng, port, deploy, upstream saturation |
| TLS | Handshake success rate, latency, error category | Kiểm tra chứng chỉ, SNI, phiên bản TLS, mTLS |
| Session | `READY` gauge, session lifetime, close causes | Xem mất mạng, idle policy, restart, churn |
| Recovery | Reconnect rate, retry index, delay, time-to-recover | Kiểm tra retry storm, backoff, outage và circuit breaker |
| Runtime | Event-loop lag, task queue, direct memory, pending writes | Phát hiện nghẽn nội bộ trước khi đổ lỗi cho mạng |

Ngưỡng cảnh báo cần căn cứ vào SLA và lưu lượng. Một ví dụ *giả định* là cảnh báo khi tỷ lệ thất bại TCP connect vượt 5% trong 5 phút **và** có tối thiểu 100 attempts, hoặc p99 TLS handshake tăng vượt ngưỡng SLO đã xác định. Đặt điều kiện số mẫu giúp giảm báo động giả khi hệ thống chỉ có vài kết nối.

Với client duy trì một kết nối dài hạn, “tỷ lệ connect thành công” có thể không có đủ mẫu để đại diện mức độ sẵn sàng. Khi đó cần theo dõi **thời gian ở READY**, **thời gian offline**, **time-to-recover** và tác động lên request thực tế. Ngoài ra, khi một endpoint hỏng, quá nhiều client đồng loạt reconnect có thể tạo tải thứ cấp; hãy đo jitter/backoff và cân nhắc giới hạn reconnect trên toàn hệ thống.

## 10. Kiểm thử instrumentation và trường hợp lỗi

| Kịch bản | Sự kiện/metric cần thấy |
| --- | --- |
| DNS resolve thành công | `dns` success, thời gian DNS; tiếp tục `tcp_connect` |
| DNS fail/timeout | `dns` failure/timeout một lần, không có TCP success giả, retry được lên lịch |
| Port bị từ chối | `tcp_connect` failure, error category phù hợp, không ghi TLS success |
| TCP timeout | Connect duration gần timeout cấu hình; retry có backoff |
| Chứng chỉ không đáng tin hoặc hostname sai | `tls_handshake` failure; không chuyển `READY` |
| TLS server phản hồi chậm | TLS timeout được ghi riêng; không nhập vào DNS hay TCP latency |
| TLS thành công | Một transition `READY`, metric attempt-to-ready |
| Peer đóng sau READY | Session duration và close event, retry chỉ lên lịch một lần |
| Callback TLS và close cùng đến | Không đếm trùng retry hoặc handshake failure |
| Đổi DNS A/AAAA, cache hit/miss | Metric không ngộ nhận mọi lookup là truy vấn trên mạng |
| Gọi `stop()` khi đang retry | Timer bị hủy, không có attempt mới, `EventLoopGroup` được đóng |
| 100 client cùng rớt mạng | Reconnect delay phân bố bằng jitter, tránh dồn đồng loạt |
| EventLoop bị nghẽn bởi handler blocking | Event-loop lag tăng, latency đo theo pha cũng có thể tăng |

Với đơn vị nhỏ, có thể kiểm tra state machine và logic retry bằng fake resolver/connect future hoặc `EmbeddedChannel` cho các sự kiện pipeline như `SslHandshakeCompletionEvent`. Tuy nhiên, `EmbeddedChannel` không mô phỏng đầy đủ DNS/TCP/TLS thật, không tự làm đồng hồ trôi tới deadline; cần integration test với server TLS thử nghiệm, chứng chỉ test hợp lệ/sai và mạng lỗi có kiểm soát để xác nhận thứ tự pha, timeout và cleanup.

Trong bài test, không chỉ kiểm tra có log dòng “connect failed”, mà còn kiểm tra **mỗi attempt chỉ được đếm một lần ở mỗi pha**, callback trễ không viết sang attempt mới, listener/timer không bị giữ sau `stop()`, và không có `sync()/await()/Thread.sleep()` trong callback của EventLoop.

## 11. Các lỗi quan sát thường gặp

| Lỗi triển khai | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đo từ `connect()` đến `channelActive()` | Bỏ qua DNS, TLS, app handshake | Định nghĩa và đo từng pha |
| Dùng `currentTimeMillis()` trừ nhau để tính latency | Đồng hồ hệ thống đổi làm sai thời gian | Dùng `System.nanoTime()` cho khoảng thời gian |
| Đưa `attempt_id`, IP hoặc channel ID vào metric labels | Cardinality bùng nổ, tốn bộ nhớ/chi phí | Đưa vào log/trace, metric dùng nhãn bounded |
| Đếm exception, TLS failure và close chung thành 3 lỗi kết nối | Tỷ lệ lỗi bị thổi phồng | Counter theo pha và state transition nhất quán |
| Coi `channelActive()` là đã kết nối bảo mật | Có thể báo READY trước khi TLS xác thực | Dùng `handshakeFuture()` và app handshake |
| Tự retry trong cả `exceptionCaught` và `closeFuture` | Nhiều connect đồng thời, retry storm | Một connection manager sở hữu reconnect |
| Reconnect ngay không backoff | Gây tải đột biến lên upstream đang lỗi | Exponential backoff có jitter và trần |
| Log toàn bộ stack trace cho mỗi retry | Tắc EventLoop và flood hệ thống log | Phân loại lỗi, rate limit log, giữ dấu vết có mẫu |
| Không đo thời gian offline | Đánh giá tốt giả khi client retry nhanh nhưng chưa READY | Đo ready availability và time-to-recover |

## 12. Câu hỏi tự đánh giá

1. Vì sao `ChannelFuture` của `Bootstrap.connect(...)` thành công vẫn chưa chứng minh TLS handshake hoàn tất?
2. Nếu DNS mất 2 giây, TCP connect mất 10 ms và TLS mất 200 ms, cần tổ chức mốc thời gian nào để không gộp nhầm DNS vào TCP latency?
3. Khi `SslHandler.handshakeFuture()` failed rồi `channelInactive()` cũng chạy, nên tăng những metric nào và làm sao tránh đếm trùng?
4. Tại sao `attempt_id` nên nằm trong log/trace nhưng không nên thành label của histogram?
5. Vì sao cần đo `time-to-recover` và thời gian ở `READY` cho client có kết nối sống lâu?
6. Làm thế nào để xác nhận backoff và jitter thực sự giảm retry storm khi nhiều client cùng mất mạng?
7. Một application handshake sau TLS nên được quan sát như pha riêng trong những trường hợp nào?

**Ghi nhớ:** Quan sát kết nối Netty hiệu quả là đo từng bước **DNS → TCP connect → TLS handshake → application READY → session close → reconnect**, liên kết các sự kiện bằng danh tính attempt và quản lý callback nhất quán. Metric cho biết xu hướng, log mô tả lỗi cụ thể, trace nối các pha; tất cả phải dùng thời gian đo phù hợp, tránh cardinality cao và không làm nghẽn EventLoop.
