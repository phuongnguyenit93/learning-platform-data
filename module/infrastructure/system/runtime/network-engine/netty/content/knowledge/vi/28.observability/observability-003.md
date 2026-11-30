# Số kết nối đang mở, tốc độ tạo và tỷ lệ thất bại trong Netty

## 1. Vì sao cần đo ba tín hiệu này?

Một dịch vụ Netty có thể vẫn trả lời được một số yêu cầu trong khi khả năng nhận kết nối đang suy giảm. Ngược lại, số kết nối mở tăng rất nhanh có thể là tăng trưởng người dùng bình thường, nhưng cũng có thể là client không đóng kết nối, cơ chế reconnect bị lỗi, kết nối nhàn rỗi tồn tại quá lâu hoặc máy chủ đang chạm giới hạn tài nguyên.

Trong vận hành client/server bất đồng bộ, ba tín hiệu cần đọc cùng nhau là:

1. **Số kết nối đang mở (open/active connections):** tại thời điểm quan sát, có bao nhiêu kênh kết nối còn hoạt động?
2. **Tốc độ tạo kết nối (connection creation/accept rate):** mỗi giây có bao nhiêu kết nối mới được thiết lập hoặc được Netty tiếp nhận?
3. **Tỷ lệ thất bại (connection failure ratio):** trong một tập hợp các lần thử kết nối có thể quan sát được, bao nhiêu phần trăm kết thúc thất bại?

Các tín hiệu này bổ sung cho thông số về độ trễ, lượng dữ liệu, số tác vụ đang chờ, mức dùng CPU, bộ nhớ trực tiếp và trạng thái `EventLoop`. Chúng giúp xác định lỗi xảy ra ở đường vào TCP, lúc thiết lập TLS, lúc xác thực hay trong xử lý nghiệp vụ.

**Phạm vi đo phải được khai báo trước.** Một dịch vụ Netty vừa lắng nghe kết nối từ client vừa mở kết nối đến backend có hai chiều hoạt động khác nhau: inbound và outbound. Không nên cộng lẫn lượt accept thành công của server với lượt `Bootstrap.connect()` thất bại của client rồi gọi kết quả là “tỷ lệ kết nối thất bại”.

## 2. Định nghĩa chính xác từng metric

| Metric logic | Loại | Cập nhật khi nào? | Ý nghĩa và giới hạn |
|---|---|---|---|
| `netty.connections.open` | Gauge | Tăng khi `channelActive`, giảm khi `channelInactive` hoặc handler bị tháo trước khi kênh đóng | Số `Channel` đã được ghi nhận là active tại thời điểm lấy mẫu; không đồng nghĩa đã xác thực hoặc handshake TLS thành công |
| `netty.connections.accepted` | Counter | Kênh con của server phát `channelActive` | Số kết nối inbound đã đạt mốc active tại Netty, không đếm SYN bị từ chối trước khi tạo `Channel` |
| `netty.connect.attempts{result="success"}` | Counter | `ChannelFuture` của một lệnh `Bootstrap.connect()` thành công | Số lần thử outbound kết thúc thành công ở giai đoạn TCP |
| `netty.connect.attempts{result="failure"}` | Counter | `ChannelFuture` kết thúc lỗi hoặc lời gọi connect ném lỗi đồng bộ | Số lần thử outbound thất bại theo điểm đo đã định |
| `netty.tls.handshakes{result="success\|failure"}` | Counter | `SslHandshakeCompletionEvent` phát ra | Chất lượng giai đoạn TLS; khác với tỷ lệ lỗi kết nối TCP |
| `netty.connections.closed` | Counter, tùy chọn | Kênh đã đếm chuyển sang inactive | Phân tích churn và tuổi thọ kết nối; cần theo dõi lý do đóng bằng tín hiệu riêng nếu muốn phân loại |

**Gauge** có thể tăng hoặc giảm; **Counter** chỉ tăng và thường đặt lại về 0 khi tiến trình khởi động lại. Với cùng một thời điểm, một `Channel` chỉ được đóng góp **một đơn vị** vào gauge. Một lần thử outbound chỉ được đóng góp **một kết quả cuối cùng** vào tập counter `success/failure`.

Không nên gọi `channelRegistered` là “kết nối được thiết lập”: registration chỉ cho biết `Channel` đã đăng ký với `EventLoop`. Tương tự, `channelActive` đánh dấu trạng thái giao vận hoạt động, chưa chứng minh người dùng đã hoàn tất TLS, đăng nhập hoặc trao đổi dữ liệu nghiệp vụ.

### 2.1. Quan sát ở những tầng nào?

```mermaid
flowchart LR
    A[Client gửi SYN] --> B[TCP kernel / accept queue]
    B --> C[Netty tạo và đăng ký child Channel]
    C --> D[channelActive: inbound accepted + open]
    D --> E[TLS handshake nếu có]
    E --> F[Xác thực / giao thức ứng dụng]
    F --> G[channelInactive: open - 1]
    B -. SYN drop / backlog overflow .-> H[Metric hệ điều hành / thiết bị mạng]
```

Netty nhận được các sự kiện kể từ khi socket/kênh xuất hiện trong runtime của nó. Nếu TCP handshake bị rơi vì backlog đầy, firewall hoặc mất gói trước bước accept thì listener Netty thông thường **không có `Channel` để phát sự kiện lỗi**. Muốn đo phần thất bại đó, cần kết hợp metric kernel, load balancer, reverse proxy hoặc phép đo kết nối chủ động từ phía client.

## 3. Cách tính và đọc số liệu

Gọi `O(t)` là số kết nối còn mở, `A(t)` là counter kết nối inbound đã đạt active và `C(t)` là counter kết nối đã đóng. Trong một khoảng đo từ `t1` đến `t2`:

\[
O(t_2) \approx O(t_1) + \Delta A - \Delta C
\]

Dấu xấp xỉ nhắc rằng các lần lấy mẫu không nhất thiết cùng thời điểm, kết nối có thể được đóng khi pipeline đang thay đổi và tiến trình có thể khởi động lại. Nếu hệ thống đếm đúng mọi vòng đời trên cùng một instance, đẳng thức sẽ đúng theo trình tự sự kiện.

**Tốc độ tạo inbound** trong cửa sổ `T` giây:

\[
r_{accept}(T) = \frac{A(t)-A(t-T)}{T}
\]

Đơn vị thường là **kết nối/giây**. Có thể nhân kết quả với 60 để hiển thị kết nối/phút. Đây là tốc độ *thiết lập thành công nhìn từ Netty*, không phải số lượt TCP SYN đến cổng.

Đối với outbound, sử dụng **các lần thử đã hoàn tất** trong cùng cửa sổ:

\[
failure\_ratio(T) =
\frac{F(T)}{S(T)+F(T)}
\times 100\%
\]

Trong đó `S(T)` là số kết quả connect thành công và `F(T)` là số kết quả thất bại. Lệnh connect đang chờ chưa thuộc mẫu số. Có thể tính riêng **tốc độ thất bại** là `F(T)/T` với đơn vị lỗi/giây; chỉ số này khác tỷ lệ thất bại tính theo phần trăm.

Ví dụ, một instance có 240 kết nối mở lúc đầu. Trong một phút, có 120 kênh inbound mới đạt active và 105 kênh cũ đóng. Cuối phút có khoảng **255 kết nối mở**; tốc độ accept trung bình là **2 kết nối/giây**. Cũng trong phút đó, client Netty thực hiện xong 200 lần outbound connect, gồm 188 thành công và 12 thất bại; tỷ lệ lỗi outbound là **6%**. Không dùng 120 lượt accept inbound làm mẫu số cho 12 lỗi outbound.

Ở hệ thống có ít lưu lượng, tỷ lệ 1 lỗi/2 lần thử = 50% rất dễ gây cảnh báo giả; luôn kiểm tra **mẫu số và thời gian đo**. Trong quá trình khởi động lại, counter reset nên phải dùng hàm xử lý counter như `rate()` hoặc `increase()`, tránh tự trừ hai sample thuộc hai vòng đời tiến trình.

## 4. Gắn metric vào vòng đời Netty

### 4.1. Vị trí đo inbound

Với `ServerBootstrap`, phải gắn handler vào **pipeline của child channel** qua `childHandler`. Kênh lắng nghe (`ServerChannel`) và từng kênh client được accept có vòng đời khác nhau. Gắn metric duy nhất vào pipeline của listening channel sẽ không cho biết số client đang kết nối.

Các mốc thường gặp:

- `channelActive`: ghi nhận kết nối inbound đã trở nên active.
- `channelInactive`: loại kết nối đó khỏi số đang mở.
- `exceptionCaught`: có lỗi trên pipeline; một exception sau nhiều phút hoạt động không có nghĩa là thử kết nối TCP đã thất bại.
- `SslHandshakeCompletionEvent`: ghi nhận kết quả TLS nếu có `SslHandler`.
- `IdleStateEvent`: báo thời gian nhàn rỗi theo cấu hình `IdleStateHandler`; không đồng nghĩa kết nối đã đóng cho đến khi có thao tác đóng và sự kiện lifecycle tương ứng.

Vì callback chạy trên nhiều `EventLoop` khác nhau, biến số tổng hợp dùng chung cần **thread-safe**. Không chặn `EventLoop` để ghi metric qua network hoặc I/O file; để backend metric thu thập bất đồng bộ.

### 4.2. Ví dụ Java với Netty và Micrometer

Ví dụ sau dùng Netty 4.x và Micrometer. Tên metric logic dùng dấu chấm; khi xuất qua Prometheus chúng thường có dạng `netty_connections_open`, `netty_connections_accepted_total` và `netty_connect_attempts_total`. Một đối tượng `ConnectionMetrics` được chia sẻ trong phạm vi **một instance ứng dụng**, còn mỗi inbound channel nhận **một handler riêng** để lưu trạng thái của chính nó.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.SocketAddress;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConnectionMetrics {
    private final AtomicInteger openConnections;
    private final Counter acceptedConnections;
    private final Counter connectSucceeded;
    private final Counter connectFailed;

    public ConnectionMetrics(MeterRegistry registry) {
        // Giữ strong reference tới đối tượng mà Gauge đọc.
        openConnections = registry.gauge(
            "netty.connections.open",
            Tags.of("listener", "public"),
            new AtomicInteger()
        );

        acceptedConnections = Counter.builder("netty.connections.accepted")
            .tag("listener", "public")
            .register(registry);

        connectSucceeded = Counter.builder("netty.connect.attempts")
            .tag("target_group", "backend")
            .tag("result", "success")
            .register(registry);

        connectFailed = Counter.builder("netty.connect.attempts")
            .tag("target_group", "backend")
            .tag("result", "failure")
            .register(registry);
    }

    // Tạo một handler MỚI cho từng child Channel của server.
    public ChannelInboundHandlerAdapter inboundHandler() {
        return new ChannelInboundHandlerAdapter() {
            private boolean counted;

            private void removeFromOpenGauge() {
                if (counted) {
                    counted = false;
                    openConnections.decrementAndGet();
                }
            }

            @Override
            public void channelActive(ChannelHandlerContext ctx) {
                if (!counted) {
                    counted = true;
                    openConnections.incrementAndGet();
                    acceptedConnections.increment();
                }
                ctx.fireChannelActive();
            }

            @Override
            public void channelInactive(ChannelHandlerContext ctx) {
                removeFromOpenGauge();
                ctx.fireChannelInactive();
            }

            @Override
            public void handlerRemoved(ChannelHandlerContext ctx)
                    throws Exception {
                // Bù số đếm nếu pipeline tháo handler khi Channel còn active.
                removeFromOpenGauge();
                super.handlerRemoved(ctx);
            }
        };
    }

    // Mọi lời gọi outbound connect được gom qua cùng điểm này.
    public ChannelFuture connect(Bootstrap bootstrap, SocketAddress remote) {
        final ChannelFuture future;
        try {
            future = bootstrap.connect(remote);
        } catch (RuntimeException e) {
            connectFailed.increment();
            throw e;
        }

        future.addListener((ChannelFutureListener) completed -> {
            if (completed.isSuccess()) {
                connectSucceeded.increment();
            } else {
                connectFailed.increment();
            }
        });
        return future;
    }
}
```

Gắn vào pipeline child của server, trước các handler xử lý nghiệp vụ:

```java
ConnectionMetrics metrics = new ConnectionMetrics(meterRegistry);

serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast("connectionMetrics", metrics.inboundHandler());

        // Các handler TLS, codec và xử lý nghiệp vụ được gắn tiếp ở đây.
        // Không chia sẻ cùng một instance inboundHandler() giữa nhiều Channel.
    }
});
```

Đoạn `ChannelInitializer` giả định `serverBootstrap` đã được cấu hình với các `EventLoopGroup`, channel class và `meterRegistry` do ứng dụng cung cấp. Với outbound, gọi `metrics.connect(bootstrap, remote)` ở tất cả đường tạo kết nối cần đo, gồm đường retry và reconnect; nếu có đường gọi trực tiếp `bootstrap.connect` khác thì counter sẽ thiếu.

Điểm quan trọng trong triển khai:

- `counted` nằm trên mỗi handler của một `Channel`, tránh trừ hai lần nếu `handlerRemoved` xảy ra sau `channelInactive`. Callback vòng đời của một kênh được Netty tuần tự hóa theo `EventLoop`; `AtomicInteger` bảo vệ số tổng khi nhiều kênh chạy đồng thời.
- `channelActive` được truyền tiếp bằng `ctx.fireChannelActive()`; nếu bỏ propagation, các handler phía sau có thể không nhận được lifecycle event.
- Gauge giữ tham chiếu mạnh tới `AtomicInteger`; nếu chỉ đăng ký một object tạm rồi để GC thu hồi, một số registry có thể xuất `NaN` hoặc ngừng cập nhật.
- Ví dụ giả định handler được lắp **trước khi child channel active** và không có nhiều lớp cùng tăng một gauge cho cùng một socket. Khi bổ sung instrumentation vào pipeline đang active, cần đồng bộ lại trạng thái ban đầu.
- Mỗi lần outbound connect có đúng một kết quả cuối cùng. Nếu `connect()` ném lỗi đồng bộ do cấu hình/đầu vào, ví dụ ghi đó vào nhóm failure; thực tế có thể thêm nhãn loại lỗi đã **chuẩn hóa** để phân biệt lỗi cấu hình và lỗi mạng, với tập giá trị giới hạn.

**Không nên cập nhật gauge theo `channelRead` hoặc mỗi lần nhận message.** Một kết nối có thể mang hàng triệu message; số kết nối mở là thuộc tính vòng đời kênh, không phải lưu lượng gói tin.

### 4.3. Nếu dùng TLS

TCP active và TLS handshake thành công là hai mốc riêng. Có thể đếm `SslHandshakeCompletionEvent` tại một handler **đặt sau `SslHandler`**:

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent handshake =
            (SslHandshakeCompletionEvent) event;
        if (handshake.isSuccess()) {
            tlsSucceeded.increment();
        } else {
            tlsFailed.increment();
        }
    }
    ctx.fireUserEventTriggered(event);
}
```

Trong snippet trên, `tlsSucceeded` và `tlsFailed` là hai `Counter` đã đăng ký trước đó; đây là phần mở rộng minh họa cho handler TLS. Đặt một handler đo TCP trước `SslHandler`, và handler đo kết quả TLS sau `SslHandler`, để có đủ hai loại sự kiện. Chỉ tính tỷ lệ lỗi handshake trên các handshake **đã hoàn tất có kết quả**; thời gian handshake quá hạn cần có timeout và xử lý đóng rõ ràng. Lỗi xác thực ứng dụng lại cần bộ counter riêng.

## 5. Truy vấn và biểu diễn trong Prometheus

Giả sử ứng dụng đã xuất metric qua Prometheus-compatible registry và có nhãn `job`, `instance` khi scrape. Các truy vấn sau sử dụng tên xuất phổ biến của Micrometer; kiểm tra tên thực tế trên endpoint `/metrics` khi đưa vào hệ thống.

**Số kết nối inbound đang mở trên toàn bộ instance:**

```promql
sum(netty_connections_open{listener="public"})
```

**Tốc độ chấp nhận kết nối inbound theo kết nối/giây trong 5 phút:**

```promql
sum(rate(netty_connections_accepted_total{listener="public"}[5m]))
```

**Tốc độ chấp nhận theo kết nối/phút:**

```promql
60 * sum(rate(netty_connections_accepted_total{listener="public"}[5m]))
```

**Tỷ lệ thất bại khi outbound connect đến nhóm backend (0–1):**

```promql
sum(rate(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[5m]))
/
sum(rate(netty_connect_attempts_total{
  target_group="backend", result=~"success|failure"
}[5m]))
```

Muốn xem phần trăm thì nhân 100. **Khi không có lần thử hoàn tất nào**, mẫu số bằng 0 hoặc không có dữ liệu: dashboard nên hiển thị “không đủ mẫu” thay vì biến thành 0% thành công tuyệt đối. Để cảnh báo tỷ lệ, thêm điều kiện số lần thử hoàn tất tối thiểu.

**Số lần outbound connect thất bại trong 10 phút:**

```promql
sum(increase(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[10m]))
```

**Tốc độ kết nối outbound thất bại theo lỗi/giây:**

```promql
sum(rate(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[5m]))
```

Với counter, `rate()` tính tốc độ trung bình, `increase()` ước tính số lượt tăng trong cửa sổ và xử lý reset counter. Với gauge số kết nối mở, đọc giá trị hiện tại, `max_over_time()` để tìm đỉnh hoặc `avg_over_time()` để lấy mức trung bình; không dùng `rate()` của counter như thể gauge.

Một dashboard có thể bố trí ba biểu đồ cạnh nhau: **Open channels** (gauge), **Accepted/s** (rate counter), **Outbound connect failure %** (ratio). Phân tách inbound và outbound bằng tên hoặc nhãn rõ ràng, so sánh thêm CPU, số file descriptor, direct memory, lỗi TLS và số reconnect.

## 6. Suy luận từ tương quan các metric

| Quan sát | Khả năng cần kiểm tra | Phép kiểm chứng tiếp theo |
|---|---|---|
| Open tăng, accepted/s tăng, lỗi thấp | Tăng tải hợp lệ hoặc nhiều kết nối ngắn hạn cùng lúc | So sánh số client thực, request/s, tài nguyên hệ điều hành |
| Open tăng liên tục, accepted/s thấp, ít đóng | Kết nối sống quá lâu, idle timeout thiếu hoặc client giữ socket | Xem tuổi thọ kết nối, idle-state, file descriptors, số close |
| Open gần như phẳng nhưng accepted/s rất cao | Churn: nhiều kênh mở rồi đóng nhanh | Đo closed/s, lifetime, retry/backoff phía client |
| Accepted/s tụt mạnh, lỗi kết nối client tăng | Server quá tải, accept queue đầy hoặc lỗi mạng phía trước Netty | Xem backlog, kernel TCP counters, LB và CPU/GC |
| Outbound failure % tăng, open inbound bình thường | Backend không sẵn sàng, DNS, định tuyến hoặc timeout | Phân nhóm target, loại lỗi, latency connect và trạng thái backend |
| Outbound failure thấp nhưng TLS failure cao | TCP vào được nhưng chứng chỉ, phiên bản TLS, SNI hoặc handshake lỗi | Kiểm tra `SslHandshakeCompletionEvent`, timeout, log đã lọc dữ liệu nhạy cảm |
| Open giảm đột ngột, counters reset về 0 | Tiến trình restart, deploy, mất scrape hoặc network flap | Đối chiếu uptime/process start, deploy events và trạng thái instance |

Một gauge ổn định không đảm bảo hệ thống khỏe: 5.000 kết nối mở có thể tương đương 50.000 lượt accept và 50.000 lượt close mỗi phút. Đây là lý do cần quan sát **churn** và độ dài vòng đời kết nối cùng với số kết nối hiện tại.

Khi có nhiều instance, trước tiên xem số liệu **theo `instance`** để phát hiện một nút bất thường, sau đó xem tổng theo cụm. Trung bình phần trăm lỗi của từng instance dễ sai lệch nếu lưu lượng giữa các nút khác nhau: tỷ lệ lỗi toàn cụm phải là **tổng lần thất bại / tổng lần hoàn tất**, không phải trung bình cộng các phần trăm theo instance.

## 7. Thiết lập cảnh báo gắn với tải thực tế

Ngưỡng phụ thuộc khả năng hệ thống, đặc điểm client và mục tiêu dịch vụ. Ví dụ một cảnh báo thử nghiệm cho nhóm backend: tỷ lệ thất bại outbound vượt **5%**, với ít nhất **100 lần connect đã hoàn tất trong 10 phút**, duy trì trong **5 phút**:

```yaml
groups:
  - name: netty-connectivity
    rules:
      - alert: NettyOutboundConnectFailureHigh
        expr: |
          (
            sum(increase(netty_connect_attempts_total{
              target_group="backend",result="failure"
            }[10m]))
            /
            sum(increase(netty_connect_attempts_total{
              target_group="backend",result=~"success|failure"
            }[10m]))
          ) > 0.05
          and
          sum(increase(netty_connect_attempts_total{
            target_group="backend",result=~"success|failure"
          }[10m])) >= 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ kết nối outbound tới backend tăng cao"
```

Đây là ví dụ ngưỡng để minh họa cách tránh báo động khi mẫu quá nhỏ, không phải SLO áp dụng cho mọi dịch vụ. Các hướng cảnh báo khác:

- Open channels đạt một tỷ lệ đáng kể so với giới hạn tài nguyên đã kiểm chứng (file descriptor, direct memory, socket), đồng thời tiếp tục tăng.
- Accepted/s giảm bất thường so với đường cơ sở, **kèm** tín hiệu client lỗi hoặc drop tại load balancer; không tự coi lưu lượng người dùng ít đi là sự cố.
- Churn tăng đột biến, độ trễ hoặc số lần retry tăng, dù open gauge gần như không đổi.
- TLS handshake failure tăng với đủ lượng mẫu, được báo riêng khỏi TCP connect failure.

Cảnh báo nên có cửa sổ thời gian, ngưỡng số mẫu, nhãn nhóm kết nối và liên kết dashboard/traces/log liên quan. Cân nhắc cấu hình thời gian nghỉ sau deploy và tự động loại bỏ một instance đã dừng khỏi tổng số kết nối đang mở.

## 8. Những sai sót đo lường thường gặp

### 8.1. Sai mẫu số

Không lấy `exceptionCaught` chia cho `channelActive`: exception có thể phát sinh trong khi xử lý một kết nối đã hoạt động lâu hoặc có nhiều exception trên cùng một channel. Không lấy lỗi TLS chia cho số SYN TCP vì đây là hai tập sự kiện khác nhau. Định nghĩa success/failure tại **cùng một giai đoạn và cùng một tập thử** trước khi tính ratio.

### 8.2. Đếm trùng hoặc bỏ sót kênh

Nếu vừa tăng gauge trong `channelRegistered` vừa tăng trong `channelActive`, kết quả sai. Nếu giảm trong `exceptionCaught` rồi lại giảm trong `channelInactive`, gauge có thể âm. Handler được thêm sau khi channel đã active có thể không nhận `channelActive` ban đầu; handler bị tháo động mà không bù số sẽ làm rò metric. Hãy chọn đúng điểm đo, bảo vệ đường giảm và kiểm tra thay đổi pipeline.

### 8.3. Gắn nhãn có độ biến thiên quá lớn

Đừng thêm `channelId`, IP/port client ngẫu nhiên, session ID hoặc user ID làm label Prometheus: mỗi giá trị tạo thêm chuỗi thời gian, tốn nhiều RAM và dung lượng lưu trữ. Dùng nhóm giá trị hữu hạn như `listener`, `direction`, `target_group`, `result`, `protocol`; giữ thông tin chi tiết của lỗi ở log/trace có sampling và kiểm soát riêng tư.

### 8.4. Nhầm reconnect với lưu lượng mới

Một client có thể thử kết nối 10 lần trong 2 giây vì không có exponential backoff. Tốc độ tạo và lỗi tăng mạnh chưa chắc có thêm người dùng. Kết hợp metric retry count, backoff, connect latency và trạng thái circuit breaker. Đối với các kết nối dài như WebSocket, số kết nối mở thường phản ánh số phiên hiện diện tốt hơn accepted/s; đối với RPC ngắn hạn, accepted/s và churn có thể hữu ích hơn.

### 8.5. Nhầm tín hiệu Netty với tình trạng socket của hệ điều hành

Số `Channel` active không đại diện hoàn toàn cho TCP `TIME_WAIT`, `CLOSE_WAIT`, backlog, SYN drops và tổng số file descriptor trên host. Khi điều tra lỗi nhận kết nối, đối chiếu metric ứng dụng với `ss -s`, `ss -tan`, `/proc/net/netstat` (trên Linux), thống kê LB và giới hạn `ulimit -n`. Các công cụ/lệnh và tên trường thay đổi theo hệ điều hành; cần đọc đúng môi trường đang chạy.

## 9. Kiểm chứng instrumentation

Thực hiện ở môi trường thử nghiệm với hai hoặc nhiều EventLoop và lưu lượng điều khiển được:

1. **Một kết nối inbound:** mở một client TCP; gauge tăng 1, counter accepted tăng 1. Client đóng; gauge trở về giá trị cũ.
2. **Nhiều kết nối song song:** tạo `N` client cùng lúc; gauge đạt xấp xỉ `N` khi tất cả đang mở và trở về 0 sau khi đóng toàn bộ (nếu không còn kết nối khác).
3. **Đóng vì lỗi hoặc timeout:** đóng `Channel` sau `IdleStateEvent` hoặc exception; gauge giảm đúng một lần, không âm.
4. **Outbound thành công và thất bại:** gọi một endpoint lắng nghe và một endpoint từ chối connect; mỗi kết quả chỉ tăng đúng một counter `success` hoặc `failure`.
5. **TLS thất bại:** dùng client test có cấu hình handshake không tương thích; xác minh lỗi TLS tăng nhưng không bị gán nhầm thành TCP connect failure.
6. **Đường hủy/tháo pipeline:** thử thay đổi handler trong khi channel đang active; số open không bị “kẹt” hoặc trừ hai lần.
7. **Khởi động lại process:** counter bắt đầu lại từ 0; biểu đồ dùng `rate`/`increase` không thể hiện reset thành lưu lượng âm hoặc một đỉnh bất thường.

Có thể dùng `EmbeddedChannel` để kiểm thử handler vòng đời và propagation sự kiện, nhưng phải kiểm soát việc `EmbeddedChannel` tự register/active khi khởi tạo; tránh tự phát `channelActive` lần thứ hai rồi coi đó là hai lần mở socket thật. Kiểm thử tích hợp với socket thật cần thiết để đánh giá thời điểm `ChannelFuture` hoàn tất, lỗi kết nối TCP và TLS.

## 10. Bài thực hành vận hành

Giả sử một Netty gateway vận hành 3 instance, mỗi instance nhận kết nối TCP từ người dùng và duy trì một số kết nối outbound đến dịch vụ backend.

**Bước 1 — Định nghĩa phạm vi:** đặt tên cho ba metric chính, chỉ rõ inbound hay outbound, mốc lifecycle tương ứng và tập nhãn được phép.

**Bước 2 — Instrument:** gắn handler ở child pipeline để đo kết nối inbound, thêm listener cho tất cả lời gọi outbound `Bootstrap.connect()` và tách metric TLS nếu dùng TLS.

**Bước 3 — Dashboard:** hiển thị open theo instance, accepted/s toàn cụm và outbound connect failure % kèm mẫu số. Bổ sung số lần close/giây và biểu đồ file descriptors khi cần.

**Bước 4 — Tạo tình huống:** tăng đồng thời số kết nối đang mở, tạo chuỗi đóng/mở nhanh, tạm ngắt backend và thử lỗi TLS. Quan sát xem tín hiệu nào thay đổi, tín hiệu nào không.

**Bước 5 — Viết runbook:** khi outbound failure % tăng, kiểm tra nhóm backend và mẫu số, rồi xem timeout/DNS/LB; khi open tăng lâu, kiểm tra idle timeout và tài nguyên; khi accepted/s giảm bất thường, đối chiếu thông số kernel và kết nối từ client.

Câu hỏi tự kiểm tra:

1. Vì sao `channelActive` không đủ để đo số kết nối TCP bị từ chối trước bước accept?
2. Tại sao 20 lỗi trên 40 lần outbound connect không nên gộp với 1.000 lượt accept inbound?
3. Vì sao open gauge giữ nguyên trong khi accepted/s tăng gấp 10 lần vẫn có thể là sự cố?
4. Khi tất cả counter quay về 0 vì deploy mới, truy vấn nào phù hợp để tính tốc độ?
5. Nếu muốn tính “tỷ lệ kết nối TLS thất bại”, cần những event và mẫu số nào?

## 11. Ghi nhớ

Ba chỉ số mô tả ba góc nhìn khác nhau: **open** là trạng thái tại một thời điểm, **accepted/s** là lưu lượng thiết lập inbound, còn **failure ratio** là chất lượng của các lần thử outbound hoặc một giai đoạn bắt tay đã định nghĩa. Đo đúng lifecycle Netty, bảo vệ phép đếm khỏi trùng/lọt sự kiện, thống nhất mẫu số và xem dữ liệu theo instance lẫn toàn cụm sẽ tạo nền tảng quan sát đáng tin cậy cho dịch vụ mạng bất đồng bộ.

