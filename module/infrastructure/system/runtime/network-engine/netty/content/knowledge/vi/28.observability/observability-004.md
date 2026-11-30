# Thông lượng thông điệp, byte vào ra và độ trễ phản hồi trong Netty

> **Chương:** Quan sát hệ thống  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Đo lường client/server bất đồng bộ dùng `EventLoop`, `Channel`, pipeline handler, codec, `ByteBuf`, TCP/UDP, TLS và backpressure. Các ví dụ Java sử dụng phong cách Netty 4.1, không yêu cầu một thư viện metrics cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **message throughput** (thông điệp/giây) và **byte throughput** (byte/giây), cũng như phép đo theo kết nối và theo toàn dịch vụ.
2. Xác định rõ ranh giới đo **byte transport** so với **message ứng dụng** trong `ChannelPipeline`, kể cả khi có TLS và decoder.
3. Giải thích sự khác nhau giữa **độ trễ xử lý phía server**, **thời gian ghi outbound** và **round-trip time (RTT) phía client**.
4. Thiết kế Counter, Histogram, Gauge và các nhãn metric không làm phát sinh cardinality quá lớn.
5. Đặt handler đo lưu lượng inbound/outbound, liên kết request/response bằng correlation ID và dùng `System.nanoTime()` đúng cách.
6. Đọc kết quả p50, p95, p99, phát hiện giảm throughput do nghẽn `EventLoop`, queue nghiệp vụ, client chậm hoặc lỗi mạng.
7. Kiểm thử tính đúng đắn của phép đo bằng `EmbeddedChannel` và đo end-to-end với socket/TLS thực.
8. Tránh đo trùng, log dữ liệu nhạy cảm, đưa công việc blocking vào EventLoop hoặc hiểu sai trạng thái `ChannelFuture`.

## 2. Vì sao cần đo cả thông lượng và độ trễ?

Một Netty server có thể xử lý hàng chục nghìn kết nối bất đồng bộ nhưng vẫn gặp sự cố khi client tăng tốc gửi dữ liệu, handler nghiệp vụ chậm, downstream nghẽn hoặc client nhận dữ liệu quá chậm.

Chỉ nhìn một thông số dễ đưa đến kết luận sai:

- “Có 20.000 message/giây” không nói lên mỗi message có 100 byte hay 1 MiB.
- “Có 80 MiB/giây inbound” không cho biết bao nhiêu request hợp lệ đã giải mã.
- “`writeAndFlush()` thành công” không chứng minh peer đã nhận hoặc xử lý nghiệp vụ.
- “Độ trễ trung bình 12 ms” có thể che giấu 1% request phải chờ vài giây.
- “CPU thấp” không có nghĩa hệ thống không nghẽn: có thể đang chờ DB, TCP flow control hoặc queue.

Một bảng điều khiển hữu ích phải trả lời ba câu:

1. **Bao nhiêu dữ liệu đi vào và đi ra?**
2. **Mỗi request mất bao lâu để có phản hồi?**
3. **Khi throughput hoặc latency xấu đi, dữ liệu đang chờ ở đâu?**

```mermaid
flowchart TD
    A[TCP socket / Channel] --> B[Đếm byte transport]
    B --> C[TLS / codec / decoder]
    C --> D[Đếm message nghiệp vụ]
    D --> E[Business handler / executor]
    E --> F[Đo thời gian request → response]
    F --> G[Encoder / TLS / outbound]
    G --> H[Đếm byte outbound]
    D -. tương quan .-> F
    I[EventLoop lag / queue / writability] -. giải thích nghẽn .-> E
```

## 3. Ba nhóm số đo nền tảng

| Nhóm | Đơn vị | Ví dụ ý nghĩa | Không nên nhầm với |
| --- | --- | --- | --- |
| Message throughput | messages/s, requests/s, responses/s | Số message nghiệp vụ đã qua một ranh giới | Số packet TCP hoặc số callback `channelRead()` |
| Byte throughput | bytes/s, MiB/s | Lưu lượng ở vị trí pipeline đã chọn | Payload có thể khác kích thước trên dây |
| Response latency | ms, s; p50/p95/p99 | Thời gian hoàn thành một giao dịch theo định nghĩa cụ thể | `ChannelFuture` success không phải ACK nghiệp vụ |

Để so sánh môi trường hoặc phiên bản phần mềm, luôn ghi **định nghĩa và điểm bắt đầu/kết thúc**. Cùng tên “request latency” nhưng một hệ thống đo tới lúc gọi `write()`, hệ thống khác đo tới lúc client nhận response sẽ cho kết quả khác nhau.

### 3.1. Throughput là tốc độ tính trên một khoảng thời gian

Nếu trong 10 giây handler nhận 48.000 message hợp lệ:

\[
\text{message throughput} = \frac{48\,000}{10} = 4\,800\ \text{message/s}
\]

Nếu trong 10 giây transport nhận 80.000.000 byte:

\[
\text{byte throughput} = \frac{80\,000\,000}{10} = 8\,000\,000\ \text{B/s}
\]

Đây là **byte/giây** theo hệ thập phân; nếu hiển thị MiB/s thì chia cho `1\,048\,576`. Phân biệt **MB** (10^6 byte) và **MiB** (2^20 byte), và **Mb/s** (megabit/giây) với **MB/s** (megabyte/giây).

Thông lượng đo theo cửa sổ 1 giây nhạy với burst, còn cửa sổ 5 phút cho xu thế ổn định hơn. Nên dùng cả góc nhìn ngắn và dài để tránh bỏ lỡ nghẽn nhất thời hoặc kết luận từ một spike đơn lẻ.

### 3.2. Tính kích thước message trung bình

Ví dụ cùng khoảng đo có 60 MiB inbound và 120.000 message ứng dụng:

\[
\text{bytes/message} \approx \frac{60 \times 1\,048\,576}{120\,000} \approx 524{,}3\ \text{B/message}
\]

Nhưng cách chia này **chỉ có ý nghĩa nếu byte và message đo cùng một tập traffic**. Nếu byte counter có cả TLS handshake, Ping/Pong, retransmission trong hệ điều hành hoặc traffic khác mà message counter không có, tỷ số chỉ phản ánh xấp xỉ và không được diễn giải như “kích thước request trung bình chính xác”.

Để đo payload size chính xác, hãy đo `readableBytes()` của frame/message ở đúng ranh giới ứng dụng và dùng Histogram riêng cho kích thước.

## 4. Chọn ranh giới đo trong ChannelPipeline

Netty inbound đi từ đầu pipeline đến các handler phía sau; outbound ghi theo chiều ngược lại. **Vị trí handler quyết định ý nghĩa metric.**

Giả sử TCP client/server dùng TLS và giao thức từng dòng:

```text
HEAD
  │
  ├─ wireByteMetrics       ← ByteBuf transport (trước giải mã TLS)
  ├─ SslHandler            ← decrypt inbound / encrypt outbound
  ├─ LineBasedFrameDecoder
  ├─ StringDecoder
  ├─ StringEncoder
  ├─ businessMetrics       ← request/response dạng String
  └─ businessHandler
TAIL
```

- **Inbound:** socket → `wireByteMetrics` → `SslHandler` → decoder → `businessMetrics` → business.
- **Outbound:** business → `businessMetrics` → encoder → `SslHandler` → `wireByteMetrics` → socket.
- Nếu `wireByteMetrics` đứng **trước `SslHandler` theo thứ tự pipeline**, nó có thể đếm `ByteBuf` TLS records đi qua handler, bao gồm overhead/handshake do Netty tạo. Đây là số byte ở ranh giới pipeline gần transport; **không** phải bộ đếm mọi byte thực sự phát trên card mạng hoặc mọi TCP retransmission.
- Nếu đặt byte metrics **sau `SslHandler`**, số byte đo thường là **plaintext application-side**. Số đó khác byte có TLS overhead.
- `businessMetrics` sau decoder đếm message đã được phân khung, không đếm các TCP fragment tùy ý.

Một `ByteBuf` nhận từ socket có thể chứa nhiều message; một message có thể cần nhiều lần `channelRead()` trước khi decoder tạo được frame. Vì vậy **không** coi mỗi sự kiện `channelRead()` ở đầu pipeline là một “request”.

### 4.1. Bảng định nghĩa chỉ số theo vị trí

| Vị trí | Đếm được | Không đếm hoặc không chứng minh |
| --- | --- | --- |
| Trước TLS inbound | ByteBuf chứa dữ liệu nhận từ transport, có thể là TLS record | Số request hợp lệ |
| Sau TLS, trước decoder | Byte plaintext sau giải mã | TLS overhead và số request đã hoàn tất |
| Sau decoder | Frame/message hợp lệ được phát xuống pipeline | Số packet TCP hoặc mọi request đã xử lý xong |
| Trước encoder outbound | Response/message ứng dụng được đưa vào pipeline | Peer thực sự đã nhận |
| Sau encoder, trước TLS outbound | Byte payload protocol đã encode | Overhead TLS |
| Sau TLS outbound, trước transport | ByteBuf đã mã hóa/được truyền xuống outbound | TCP ACK hay client đã xử lý |
| Trên phía client theo correlation ID | RTT/response latency theo hợp đồng giao thức | Phân rã chính xác từng thành phần mạng nếu không có tracing |

Với WebSocket, đếm `WebSocketFrame` không đồng nghĩa đếm **business message** nếu có fragmentation/continuation frames. Với HTTP/2, một TCP `Channel` chứa nhiều stream; cần metric theo request/stream, không chỉ theo Channel. Với UDP, một `DatagramPacket` là một datagram, nhưng việc gửi thành công không đảm bảo datagram được nhận.

## 5. Counter, Histogram và Gauge: dùng đúng loại

| Loại metric | Bản chất | Ví dụ Netty |
| --- | --- | --- |
| **Counter** | Giá trị chỉ tăng trong vòng đời tiến trình, reset khi process restart | `netty_wire_bytes_read_total`, `netty_app_requests_total` |
| **Histogram** | Phân bố quan sát theo bucket, count và sum | `netty_response_latency_seconds` |
| **Gauge** | Giá trị có thể tăng hoặc giảm | `netty_active_channels`, `netty_pending_requests` |
| **Rate từ Counter** | Suy ra tốc độ theo cửa sổ thời gian | `rate(netty_app_requests_total[5m])` |

Đơn vị nên rõ trong tên:

- `_total` cho bộ đếm đơn điệu.
- `_seconds` cho duration; convert ms/nanos sang seconds khi xuất metric.
- `_bytes` cho số byte; `_bytes_total` khi là Counter.
- `_in_flight` hoặc `_pending` cho Gauge số lượng đang chờ.
- `_ratio` khi là tỷ lệ (0 đến 1), nếu hệ thống đo metric kiểu này.

Không đo latency bằng Counter “tổng millisecond” rồi chỉ nhìn giá trị thô. Histogram cho phép quan sát phân bố, đặc biệt p95/p99 khi có tail latency.

### 5.1. Gợi ý bộ metric tối thiểu

| Metric | Loại | Ranh giới/ý nghĩa |
| --- | --- | --- |
| `netty_wire_bytes_read_total` | Counter | ByteBuf inbound tại wire handler |
| `netty_wire_bytes_write_attempted_total` | Counter | Byte outbound đã đưa vào pipeline tại wire handler |
| `netty_wire_bytes_write_success_total` | Counter | Byte có promise outbound hoàn tất thành công |
| `netty_app_requests_total` | Counter | Request hợp lệ đi qua business metrics handler |
| `netty_app_responses_attempted_total` | Counter | Response được gọi write vào pipeline ứng dụng |
| `netty_app_responses_write_failed_total` | Counter | Response write future lỗi |
| `netty_response_latency_seconds` | Histogram | Nhận request đã decode → response write future hoàn tất |
| `netty_response_timed_out_total` | Counter | Không có phản hồi trong deadline đo |
| `netty_active_channels` | Gauge | Connection đang tồn tại/active |
| `netty_pending_business_requests` | Gauge | Request ứng dụng đang chờ |
| `netty_unwritable_channels` | Gauge | Channel đang có outbound pressure |
| `netty_eventloop_task_lag_seconds` | Histogram | Độ trễ task chờ được EventLoop thực thi |

Trong tài liệu và dashboard hãy phân biệt rõ **write attempted** với **write future success**; không cộng chúng lại như hai nguồn traffic độc lập.

## 6. Code Netty: đếm byte inbound/outbound ở ranh giới transport

Ví dụ dưới đây không phụ thuộc Prometheus hay Micrometer để giữ trọng tâm vào Netty. Một `MetricsRecorder` thật nên ghi nhận metric **nhanh, thread-safe, không blocking và không ném exception trong luồng I/O**.

```java
interface MetricsRecorder {
    void add(String metricName, long delta);
    void observeSeconds(String metricName, double seconds);
}
```

Handler dùng `ChannelDuplexHandler` để quan sát cả đọc lẫn ghi:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WireByteMetricsHandler extends ChannelDuplexHandler {
    private final MetricsRecorder metrics;

    WireByteMetricsHandler(MetricsRecorder metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            metrics.add("netty_wire_bytes_read_total", bytes);
        }

        // Chỉ quan sát; không thay đổi readerIndex, không release.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();

            metrics.add(
                "netty_wire_bytes_write_attempted_total", bytes);

            promise.addListener(done -> {
                if (done.isSuccess()) {
                    metrics.add(
                        "netty_wire_bytes_write_success_total", bytes);
                } else {
                    metrics.add(
                        "netty_wire_write_failure_total", 1L);
                }
            });
        }

        // Giữ nguyên promise và ownership của message.
        ctx.write(msg, promise);
    }
}
```

**Diễn giải chính xác:**

- `readableBytes()` không thay đổi chỉ số đọc; không nên gọi `readBytes(...)` chỉ để đếm.
- Inbound gọi `ctx.fireChannelRead(msg)`, outbound gọi `ctx.write(msg, promise)` để giữ nguyên luồng dữ liệu.
- Đăng ký listener **trước** khi forward write; callback cập nhật thành công/thất bại dựa trên `ChannelPromise`.
- Không `release()` buffer vì handler chỉ quan sát, không nhận quyền sở hữu lâu dài.
- “Write success” là thao tác ghi theo semantics của Netty/transport tại vị trí quan sát; **không tương đương ACK nghiệp vụ** hoặc client đã đọc.
- Handler ví dụ chỉ đếm `ByteBuf`. Nếu đặt ở vị trí nhận `ByteBufHolder`, `DatagramPacket`, `FileRegion` hoặc custom message, cần bộ đo tương ứng; không ép kiểu hoặc giả định mọi object đều là ByteBuf.
- Đếm trước `SslHandler` giúp thấy phần byte TLS record, kể cả control/handshake; nên tách kết nối có TLS và không TLS bằng một nhãn loại transport có **số giá trị hữu hạn**.

Nếu việc ghi metrics ném exception, nó có thể phá pipeline hoặc làm rò message khi handler không forward. Recorder production cần được thiết kế fail-safe và không thực hiện I/O blocking, network push hay xử lý histogram nặng trực tiếp trên EventLoop.

### 6.1. Đặt handler vào pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class ObservedServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tls; // null nếu dịch vụ TCP plaintext.
    private final MetricsRecorder metrics;

    ObservedServerInitializer(SslContext tls, MetricsRecorder metrics) {
        this.tls = tls;
        this.metrics = metrics;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        // Inbound: WireByteMetricsHandler chạy trước SslHandler.
        // Outbound: TLS encrypt xong mới đến WireByteMetricsHandler.
        ch.pipeline().addLast(
            "wireMetrics", new WireByteMetricsHandler(metrics));

        if (tls != null) {
            SslHandler ssl = tls.newHandler(ch.alloc());
            ch.pipeline().addLast("tls", ssl);
        }

        ch.pipeline().addLast("frame",
            new LineBasedFrameDecoder(8192));
        ch.pipeline().addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));

        ch.pipeline().addLast(
            "businessMetrics", new BusinessMetricsHandler(metrics));
        ch.pipeline().addLast(
            "business", new ExampleRequestHandler());
    }
}
```

`BusinessMetricsHandler` được triển khai ở mục 7. `ExampleRequestHandler` đại diện cho business logic và phải được thay bằng handler thực tế. Khi server sử dụng HTTPS/WebSocket/HTTP/2, cần thay codec và điểm đo “logical message” cho đúng protocol.

**Vị trí của `wireMetrics` được chọn có chủ đích.** Nếu đưa handler này sau TLS trong thứ tự pipeline, byte count đổi thành byte đã giải mã/chuẩn bị mã hóa ở tầng gần ứng dụng. Đừng thay đổi vị trí giữa các phiên bản triển khai mà vẫn so sánh biểu đồ như thể metric không đổi định nghĩa.

## 7. Code Netty: đếm thông điệp và đo độ trễ phản hồi

Ví dụ protocol TCP dạng dòng:

```text
Request:  requestId|command\n
Response: requestId|result\n
```

Giả định:

- `requestId` không rỗng, dài tối đa 64 ký tự, duy nhất trong số request còn pending **của một Channel**.
- `LineBasedFrameDecoder` đã giới hạn độ dài frame.
- Một request có tối đa một response tương quan bằng ID; response có thể hoàn tất khác thứ tự request.
- Timer theo dõi metric có timeout 5 giây; timeout đo đạc **không** tự hủy request nghiệp vụ.
- Handler metrics có state per-channel nên tạo **instance mới cho mỗi Channel** và **không** gắn `@Sharable`.

### 7.1. Handler đo request → write completion

```java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

final class BusinessMetricsHandler extends ChannelDuplexHandler {
    private static final int MAX_TRACKED = 128;
    private static final long TIMING_TIMEOUT_SECONDS = 5L;

    private final MetricsRecorder metrics;

    // Handler tạo riêng cho Channel; state chỉ đổi trên EventLoop.
    private final Map<String, PendingTiming> pending = new HashMap<>();

    private static final class PendingTiming {
        final long startNanos;
        ScheduledFuture<?> timer;

        PendingTiming(long startNanos) {
            this.startNanos = startNanos;
        }
    }

    BusinessMetricsHandler(MetricsRecorder metrics) {
        this.metrics = metrics;
    }

    private static String idOf(String line) {
        int p = line.indexOf('|');
        if (p <= 0 || p > 64) {
            return null;
        }
        return line.substring(0, p);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof String) {
            metrics.add("netty_app_requests_total", 1L);
            String id = idOf((String) msg);

            if (id == null) {
                metrics.add("netty_app_invalid_request_id_total", 1L);
            } else if (pending.containsKey(id)) {
                metrics.add("netty_app_duplicate_request_id_total", 1L);
            } else if (pending.size() >= MAX_TRACKED) {
                // Quan sát bị giới hạn, KHÔNG cấp thêm bộ nhớ vô hạn.
                metrics.add("netty_timing_tracking_overflow_total", 1L);
            } else {
                PendingTiming timing =
                    new PendingTiming(System.nanoTime());

                timing.timer = ctx.executor().schedule(() -> {
                    if (pending.remove(id, timing)) {
                        metrics.add(
                            "netty_response_timed_out_total", 1L);
                    }
                }, TIMING_TIMEOUT_SECONDS, TimeUnit.SECONDS);

                pending.put(id, timing);
            }
        }

        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        if (msg instanceof String) {
            metrics.add(
                "netty_app_responses_attempted_total", 1L);

            String id = idOf((String) msg);
            PendingTiming timing =
                id == null ? null : pending.remove(id);

            if (timing != null) {
                timing.timer.cancel(false);

                promise.addListener(done -> {
                    double elapsedSeconds =
                        (System.nanoTime() - timing.startNanos)
                            / 1_000_000_000.0;

                    metrics.observeSeconds(
                        "netty_response_latency_seconds",
                        elapsedSeconds);

                    if (!done.isSuccess()) {
                        metrics.add(
                            "netty_app_responses_write_failed_total",
                            1L);
                    }
                });
            } else {
                metrics.add(
                    "netty_app_unmatched_response_total", 1L);
            }
        }

        ctx.write(msg, promise);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        int abandoned = pending.size();
        for (PendingTiming timing : pending.values()) {
            timing.timer.cancel(false);
        }
        pending.clear();
        metrics.add("netty_response_aborted_total", abandoned);

        ctx.fireChannelInactive();
    }
}
```

### 7.2. Ý nghĩa metric trong ví dụ

- `netty_app_requests_total` tăng khi handler thấy một `String` inbound sau decoder. Điều này đo **đầu vào đã decode tới handler**, không có nghĩa request đã được nghiệp vụ chấp nhận hay xử lý thành công.
- `netty_app_responses_attempted_total` tăng khi một `String` response đi qua `write()` của metrics handler. Cần tránh gọi `write()` từ một vị trí pipeline khiến handler này bị bỏ qua nếu muốn đo đầy đủ.
- `netty_response_latency_seconds` ghi thời gian từ lúc request đã decode đến khi **outbound write promise** kết thúc, bao gồm thời gian chờ và xử lý ở các bước được thực thi giữa hai mốc.
- Đo tại cuối write promise có thể bao gồm thời gian chờ network write/backpressure; **không** xác nhận ứng dụng client đã đọc hoặc server bên kia đã xử lý.
- `netty_response_timed_out_total` chỉ là timeout **instrumentation** sau 5 giây. Nó không hủy request và không bảo đảm request không còn chạy.
- `netty_response_aborted_total` đếm entry đo đạc còn mở khi Channel đóng; tránh hiểu đó là số giao dịch nghiệp vụ chắc chắn thất bại.
- Khi hai response cùng ID hoặc response không có request tương ứng, metric cảnh báo **correlation** có vấn đề. Handler metrics không được tự sửa logic nghiệp vụ bằng cách ánh xạ response sang request khác.

**Lưu ý về ngưỡng:** `MAX_TRACKED=128` chỉ giới hạn bộ nhớ của *metrics handler*. Nó **không phải quota admission** cho business handler. Ứng dụng vẫn phải có giới hạn request in-flight, worker queue, payload bytes và outbound writes độc lập; khi quá tải có thể trả lỗi/đóng Channel theo hợp đồng.

### 7.3. Nối handler nghiệp vụ để thử nghiệm

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

// Chỉ là ví dụ response nhanh, không gọi database/blocking ở EventLoop.
final class ExampleRequestHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {
        int separator = line.indexOf('|');
        if (separator <= 0) {
            ctx.close();
            return;
        }

        String id = line.substring(0, separator);

        // ctx.writeAndFlush đi ngược qua businessMetrics handler.
        ctx.writeAndFlush(id + "|OK\n");
    }
}
```

Pipeline từ mục 6 dùng `StringEncoder` để chuyển response sang `ByteBuf` và `LineBasedFrameDecoder` để phân khung inbound. Nếu gọi `ctx.writeAndFlush(...)` **từ chính metrics handler** mà không điều chỉnh đường outbound, write có thể bắt đầu ở handler phía trước và không đi qua `BusinessMetricsHandler.write()` của nó. Điểm đặt handler và API ghi phải được kiểm chứng bằng test.

### 7.4. Đo phía client khác gì?

Nếu client muốn biết **RTT application**, lưu timestamp **trước khi gửi request** và dừng khi client decode được response tương quan; phạm vi bao gồm client queue/encoding, network, thời gian server, network chiều về và callback phía client.

```text
Client:
t0 = System.nanoTime() trước khi submit request
    -> write/encode/TLS/TCP
    -> network tới server
    -> server xử lý
    -> network về client
t1 = System.nanoTime() khi nhận response đúng requestId

Client RTT = (t1 - t0) / 1_000_000.0 ms
```

Một client có thể đo thêm `write_completion_latency` từ t0 đến write future success. Giá trị này **khác** RTT request-response. Nếu request bị timeout hoặc reconnect, dừng phép đo theo quy tắc kết thúc của attempt; không trộn response từ Channel cũ vào request mới.

Nếu client và server không đồng bộ clock, không lấy timestamp t0 ở client trừ timestamp t1 ở server để suy ra latency. Có thể dùng monotonic clock ở **cùng một process**; đối với phân rã xuyên dịch vụ, dùng tracing spans và hiểu giới hạn đồng bộ đồng hồ.

## 8. Kiến trúc metrics và ảnh hưởng lên EventLoop

Một event loop có thể phục vụ nhiều Channel. Mỗi callback metrics nằm trên hot path: dù chỉ thêm vài microsecond, chi phí tích lũy qua hàng triệu message.

Một hệ thống đo đạc nên có:

- Counter/Gauge/Histogram được cập nhật qua cấu trúc thread-safe, không cần I/O mạng mỗi message.
- Exporter hoặc scraper thu thập theo lịch độc lập; không `HTTP POST` metrics trực tiếp trong `channelRead()`.
- Không giữ toàn bộ payload/request/response trong cấu trúc metric.
- Không tạo metric mới theo `channelId` hoặc `requestId`.
- Không khóa toàn cục trong mỗi callback nếu có thể tránh.
- Có cơ chế giám sát độ trễ/tràn queue của **chính hệ thống telemetry**.

### 8.1. Tách đo ở từng cấp

| Cấp | Cách đo | Giá trị |
| --- | --- | --- |
| Channel | Attribute hoặc handler state riêng, aggregate khi close | Dễ hiểu đặc điểm per-connection |
| EventLoop | Task lag, task runtime, số Channel được phục vụ | Phát hiện callback blocking |
| Server process | Counter/Histogram toàn node | Theo dõi năng lực/hiệu năng |
| Upstream/tenant/route | Tập nhãn hữu hạn và có ý nghĩa | Tìm nhóm gây quá tải |
| Cluster | Tổng hợp từ nhiều instance | Đánh giá capacity và SLO |

**Không nên xuất mọi Channel làm một time series độc lập.** 100.000 Channel với nhiều nhãn mỗi Channel sẽ tạo cardinality cực lớn. Khi cần phân tích một kết nối riêng, dùng log/tracing có lấy mẫu hoặc debug theo quyền truy cập.

### 8.2. Các nhãn nên và không nên dùng

Nhãn có số lượng giá trị hữu hạn:

```text
service="netty-gateway"
direction="inbound"
protocol="tcp"
transport_security="tls"
result="success"
operation="publish"
```

Nhãn có thể tạo cardinality rất cao, nên tránh:

```text
channel_id="... từng connection ..."
request_id="... từng request ..."
client_ip="... mỗi client ..."
user_id="... mỗi người dùng ..."
raw_exception_message="... biến đổi liên tục ..."
```

Không nên để thông tin bí mật, token hoặc payload trong metric label hay log. Lỗi TLS, exception và endpoint cần được phân nhóm có kiểm soát, không dùng chuỗi exception tùy ý làm label.

## 9. Histogram và tail latency: vì sao p99 quan trọng?

Giả sử 990 request hoàn tất trong 10 ms, còn 10 request mất 2 giây.

Trung bình:

\[
\frac{990 \times 10 + 10 \times 2\,000}{1\,000}
= 29{,}9\ \text{ms}
\]

Mức trung bình 29,9 ms có thể trông “ổn”, nhưng 1% request thực sự mất **2.000 ms**. Người dùng/đối tác quan tâm nhiều đến tail latency vì một thao tác có thể gọi liên tiếp nhiều dịch vụ.

Theo định nghĩa percentile phổ biến:

- **p50:** khoảng một nửa quan sát không vượt giá trị này.
- **p95:** khoảng 95% quan sát không vượt giá trị này.
- **p99:** khoảng 99% quan sát không vượt giá trị này.
- Percentile có ý nghĩa khi đủ mẫu; p99 trên 10 request ít giá trị hơn p99 trên hàng chục nghìn request.

Đối với histogram có bucket cố định, percentile được **ước lượng** từ bucket; bucket quá thưa có thể làm p99 thiếu chính xác.

### 9.1. Chọn bucket theo SLO

Giả sử mục tiêu “95% response dưới 200 ms”. Histogram nên có bucket bao quanh ngưỡng:

```text
5 ms, 10 ms, 25 ms, 50 ms, 100 ms,
200 ms, 400 ms, 800 ms, 1.6 s, 3.2 s, ...
```

Cụ thể với Prometheus, base unit của duration nên là **seconds**, ví dụ 0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.4, ...

Bucket cần được kiểm thử với đặc tính workload để tránh chi phí không cần thiết hoặc thiếu độ phân giải ở vùng quan trọng.

## 10. Truy vấn Prometheus/PromQL tham khảo

Các biểu thức sau **giả định** ứng dụng export Counter và classic Histogram với đúng tên đã nêu. Nếu dùng Micrometer, OpenTelemetry hoặc native histogram, tên series và cách truy vấn có thể khác.

**Thông lượng request toàn service, theo trung bình 5 phút:**

```promql
sum(rate(netty_app_requests_total[5m]))
```

**Thông lượng byte inbound/outbound thành MiB/s:**

```promql
sum(rate(netty_wire_bytes_read_total[5m])) / 1048576

sum(rate(netty_wire_bytes_write_success_total[5m])) / 1048576
```

**p95 response latency theo histogram bucket:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(netty_response_latency_seconds_bucket[5m])
  )
)
```

**p99 theo service/operation nếu bộ nhãn ổn định:**

```promql
histogram_quantile(
  0.99,
  sum by (le, service, operation) (
    rate(netty_response_latency_seconds_bucket[5m])
  )
)
```

**Tỷ lệ lỗi write gần đây so với số response attempted:**

```promql
sum(rate(netty_app_responses_write_failed_total[5m]))
/
clamp_min(
  sum(rate(netty_app_responses_attempted_total[5m])),
  1
)
```

Biểu thức cuối chỉ ước lượng theo số lỗi đã đo được ở handler tương ứng và dùng mẫu số được chặn để tránh chia cho 0; không đại diện cho **tỷ lệ lỗi nghiệp vụ**. Nếu traffic thấp hoặc các metric không quan sát cùng phạm vi, cần thiết kế numerator/denominator phù hợp thay vì dựa vào tỷ lệ này.

### 10.1. Counter reset và rate window

Counter về 0 khi process restart. `rate(...)` được thiết kế để xử lý reset trong cửa sổ quan sát phù hợp; không tính tốc độ bằng cách lấy số cuối trừ số đầu thủ công mà không xét restart.

Cửa sổ 1 phút phản ứng nhanh nhưng dễ nhiễu; cửa sổ 5 hoặc 15 phút ổn định hơn. Cho alert, cần kết hợp lượng mẫu tối thiểu và độ bền của vấn đề để tránh alert khi traffic gần 0.

## 11. Đọc chung throughput, latency và backlog

Throughput giảm không tự động có nghĩa server “nhàn hơn”. Có thể downstream đã chậm, khiến backpressure giảm lượng request được tiếp nhận.

| Quan sát | Giả thuyết cần kiểm chứng |
| --- | --- |
| Requests/s tăng, p95/p99 ổn định | Hệ thống còn headroom hoặc workload nhỏ hơn |
| Requests/s tăng, p99 tăng mạnh | Queue, CPU, GC, DB, TLS hoặc outbound gần bão hòa |
| Requests/s giảm, inbound bytes/s vẫn cao | Payload to hơn, traffic protocol/control, decode lỗi hoặc drop |
| Inbound messages/s cao, outbound responses/s thấp | Work pending, timeout, queue đầy hoặc giao thức bất đối xứng |
| Bytes write attempted tăng, write success thấp | Channel unwritable, peer chậm, write failure hoặc buffer |
| p99 cao nhưng CPU thấp | Blocking I/O, DB pool, timer, flow control hoặc network |
| EventLoop task lag cao, nhiều Channel chậm | Handler blocking, task queue hoặc pressure GC |
| Wire bytes tăng nhưng app messages không tăng | TLS handshake, frame không hoàn chỉnh, traffic lỗi hoặc khác ranh giới đo |
| Response latency thấp nhưng client RTT cao | Đường mạng, client queue, client decoder hoặc điểm dừng metric khác |

Một cách phân tích theo pipeline:

```mermaid
flowchart LR
    A[Ingress bytes/s] --> B[Decoded messages/s]
    B --> C[Accepted in-flight]
    C --> D[Business completions/s]
    D --> E[Outbound responses/s]
    E --> F[Wire bytes/s]
    G[Queue wait / EventLoop lag / DB timeout] -. điều tra .-> C
    H[Channel writability / TCP RTT] -. điều tra .-> F
```

Cần đo **bắt đầu chờ queue**, **bắt đầu xử lý**, **xử lý xong**, **ghi response** nếu muốn xác định nguyên nhân latency chi tiết. Một số đo end-to-end duy nhất không giải thích được bottleneck.

### 11.1. Dùng Little's Law để kiểm chứng

Trong trạng thái tương đối ổn định:

\[
L = \lambda W
\]

Với `L` là số request in-flight trung bình, `λ` là throughput và `W` là thời gian một request tồn tại trong hệ thống.

Ví dụ throughput 500 request/s và thời gian trung bình 0,2 s → khoảng 100 request in-flight. Nếu thực tế thấy hàng nghìn request pending liên tục, có thể có những request timeout không được dọn, backlog lớn hoặc cách định nghĩa metric không đồng nhất.

Little's Law không có nghĩa mọi queue đều được phép tăng vô hạn; nó cần áp đúng phạm vi và khoảng quan sát đủ ổn định.

## 12. Liên hệ với backpressure của Netty

`WriteBufferWaterMark` và `Channel.isWritable()` giúp ứng dụng biết outbound buffer có đang chịu áp lực hay không. Để hiểu điều này cùng throughput/latency, theo dõi:

- Số Channel đang unwritable, thời gian ở trạng thái unwritable.
- Outbound pending bytes, ứng dụng queue size và oldest-message age.
- Tốc độ byte `write attempted` so với byte `write success`.
- Số request in-flight và thời gian chờ trước khi business executor nhận việc.
- Số lần `AUTO_READ` bị tắt/bật vì inbound overload.
- EventLoop lag để phát hiện task dài.

**Watermark là tín hiệu, không phải hard cap.** Nếu handler vẫn tiếp tục `writeAndFlush()` vô hạn khi `isWritable=false`, memory pressure có thể tăng. Hàng đợi ứng dụng phải có giới hạn byte/count, và metrics phải giúp chứng minh rằng chúng **không tăng không giới hạn dưới tải kéo dài**.

Khi quan sát throughput giảm sau khi backpressure có hiệu lực, đó có thể là **tác động mong đợi của cơ chế bảo vệ** chứ không phải lỗi. Đánh giá cùng thời gian chờ, error rate, latency SLO và tốc độ hồi phục khi downstream nhanh trở lại.

### 12.1. Quản lý `ByteBuf` khi đo đạc

Handler đo ByteBuf phải:

1. Không gọi `release()` với message chỉ đi qua.
2. Không giữ message reference trong một collection không giới hạn để “phân tích sau”.
3. Chỉ đo `readableBytes()` mà không thay đổi `readerIndex`/`writerIndex`.
4. Nếu tạo bản sao hoặc `retain()` để xử lý ngoài callback, phải có quota và release đúng một lần.
5. Nếu instrumentation gặp lỗi, cô lập lỗi của telemetry để không gây leak hoặc làm hỏng dữ liệu ứng dụng.

Direct memory ngoài Java heap cũng cần được quan sát bên cạnh message throughput; một lượng lớn `ByteBuf` pending có thể làm RSS tăng dù heap chưa tăng tương ứng.

## 13. Tránh đo trùng và đếm nhầm

Một thông điệp đi qua nhiều handler. Nếu mọi handler đều tăng `requests_total`, một request sẽ bị đếm nhiều lần. Cần định nghĩa **một điểm đo chuẩn** cho mỗi metric.

Ví dụ:

- `received_frames_total`: tăng sau frame decoder, có thể tính cả control frame tùy protocol.
- `requests_accepted_total`: tăng sau validation/admission thành công.
- `requests_completed_total`: tăng sau xử lý nghiệp vụ hoàn tất theo hợp đồng.
- `responses_write_success_total`: tăng sau write future thành công.
- `client_responses_observed_total`: tăng khi client decode response tương quan.

Những Counter này đo **các giai đoạn khác nhau**; không so sánh chênh lệch một cách máy móc khi có request streaming, fire-and-forget hoặc response nhiều phần.

### 13.1. Các trường hợp đặc thù

| Giao thức/tình huống | Điểm cần chú ý |
| --- | --- |
| TCP stream | Không có ranh giới message ở tầng TCP; cần frame decoder |
| UDP | Đếm datagram size và drop; send success không bảo đảm delivered |
| WebSocket | Text/Binary frame, continuation, Ping/Pong, Close phải được định nghĩa riêng |
| HTTP/1.1 | Request/response có thể có body chia chunk; cần phân biệt head, content, full message |
| HTTP/2 | Nhiều stream trên một Channel; đo theo stream/request, không theo `channelRead` |
| TLS | Wire bytes chứa handshake và record overhead; plaintext bytes khác |
| Compression | Compressed wire byte có thể nhỏ hơn payload byte |
| Reconnect/retry | Attempt khác logical operation; cần tách request attempt và idempotent operation |
| Batch processing | Một batch có nhiều business events; phải chọn “message” hoặc “event” làm đơn vị |

## 14. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` có ích để xác nhận handler metrics đếm đúng, không mutate buffer và không làm hỏng pipeline. Không nên chỉ test rằng một Counter tăng; cần kiểm tra **ý nghĩa** tăng trong từng trường hợp.

### 14.1. Ma trận kiểm thử

| Tình huống | Điều kỳ vọng |
| --- | --- |
| Inbound 3 `ByteBuf` lần lượt 10, 20, 30 byte | `wire_bytes_read_total` tăng 60 byte |
| Một frame TCP chia thành nhiều ByteBuf | App request count chỉ tăng sau khi decoder tạo đủ frame |
| Một ByteBuf chứa hai dòng request | App request count tăng 2, wire read chỉ đo byte thực nhận |
| Một request và một response cùng ID | Có một latency observation |
| Hai request hoàn tất đảo thứ tự | Correlation ID cho phép đo đúng từng request |
| Response không có pending ID | Tăng unmatched, không sửa thời gian của request khác |
| Request quá 5 giây | Timeout đo đạc tăng, pending timing được dọn |
| Kênh đóng với nhiều pending | Timer hủy, pending clear, aborted tăng |
| Outbound write promise thất bại | Tăng failure; không tính là write success |
| TLS handshake xảy ra | Wire byte metric có thể bao gồm handshake nếu handler trước TLS |
| Channel không writable | Byte attempted có thể tăng nếu ứng dụng vẫn gửi; qua đó phát hiện thiết kế thiếu backpressure |
| Instrumentation dùng cùng handler cho nhiều Channel | Cần test phát hiện sai scope; handler per-Channel |
| Ngắt/reconnect rồi request ID lặp lại | Metric timing không ghép nhầm phiên |
| Inbound ByteBuf release | Handler metrics không double release hoặc leak |

Để test timer với EmbeddedChannel, dùng các API chạy pending/scheduled tasks của test channel một cách xác định. Những số đo latency dựa vào thời gian thực chỉ nên assert phạm vi/đơn điệu, không đòi kết quả nano giây chính xác; có thể inject clock/ticker để kiểm thử riêng logic tính duration.

### 14.2. Ví dụ unit test đơn giản cho byte count

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

final class TestMetricsRecorder implements MetricsRecorder {
    private final ConcurrentHashMap<String, LongAdder> counters =
        new ConcurrentHashMap<>();

    @Override
    public void add(String name, long delta) {
        counters.computeIfAbsent(name, ignored -> new LongAdder())
            .add(delta);
    }

    @Override
    public void observeSeconds(String name, double seconds) {
        // Trong unit test này chỉ kiểm tra bộ đếm byte.
    }

    long total(String name) {
        LongAdder adder = counters.get(name);
        return adder == null ? 0 : adder.sum();
    }
}

void testReadBytes() {
    TestMetricsRecorder stats = new TestMetricsRecorder();

    EmbeddedChannel channel =
        new EmbeddedChannel(new WireByteMetricsHandler(stats));

    try {
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[10]));
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[20]));

        if (stats.total("netty_wire_bytes_read_total") != 30) {
            throw new AssertionError("Expected 30 inbound bytes");
        }
    } finally {
        // ByteBuf vẫn đi qua pipeline; test giải phóng chúng.
        channel.finishAndReleaseAll();
    }
}
```

Bài test cần được đặt trong một class test hoàn chỉnh với JUnit nếu muốn chạy tự động. Ví dụ tập trung vào nguyên tắc số liệu và ownership; chỉ số thực tế còn phụ thuộc thứ tự handler khi ghép cùng TLS/encoder.

### 14.3. Integration/load test với socket thật

- Đo TCP plaintext và TLS bằng cùng payload; kiểm chứng wire bytes có thể khác vì TLS overhead.
- Thử message lớn, message rất nhỏ và fragmentation.
- Cho client nhận chậm để quan sát `isWritable`, outbound bytes và p99 response latency.
- Cho business executor bị nghẽn để so sánh queue wait và EventLoop task lag.
- Tạo burst ngắn rồi tải kéo dài; histogram/throughput phải phản ánh cả hai.
- Khởi động lại server, kiểm tra Counter reset nhưng rate query không báo spike giả.
- Mô phỏng lỗi mạng, reconnect và response đến muộn; correlation không nhầm request mới.
- Đảm bảo instrumentation không tự tạo bottleneck khi tăng số kết nối.
- So sánh metric với traffic generator và network capture phù hợp (có xét TLS, kernel retransmission và đoạn mạng đang đo).

## 15. Xây dựng dashboard và cảnh báo

Một dashboard Netty tối thiểu nên trình bày cùng nhau:

1. **Ingress messages/s và bytes/s:** lượng request/message đầu vào và byte gần transport.
2. **Egress responses/s và bytes/s:** lượng response bắt đầu ghi, bytes outbound hoàn tất.
3. **p50/p95/p99 response latency:** phân biệt mốc server và RTT client.
4. **Pending/in-flight requests:** tải đang chờ.
5. **Channel active, new, closed, unwritable:** mức sử dụng kết nối và pressure.
6. **EventLoop lag và worker queue wait:** nút thắt thực thi.
7. **Timeout, write failures, decoder failures, TLS failures:** các nhóm lỗi.
8. **Heap/direct memory/RSS, GC, CPU:** tài nguyên liên quan.

Ví dụ định nghĩa SLO:

> Trong cửa sổ 30 phút, ít nhất 99% request được **hoàn tất nghiệp vụ thành công** trong tối đa 200 ms từ lúc server chấp nhận request.

Đây là mục tiêu ví dụ, **khác** phép đo latency kết thúc ở write promise và **khác** success của write. Nếu muốn SLO nghiệp vụ như trên, phải đo từ đúng thời điểm **accepted** đến đúng thời điểm **business success**, và có Counter riêng cho lỗi nghiệp vụ.

Cảnh báo nên kết hợp điều kiện:

- p99 cao **và** số lượng request đủ lớn.
- Throughput giảm **đồng thời** queue pending/timeout tăng.
- Unwritable channels tăng lâu, outbound bytes pending không giảm.
- EventLoop task lag vượt ngưỡng liên tục.
- Tỷ lệ lỗi decoder, TLS hoặc write tăng đột biến theo baseline.

Không cảnh báo chỉ vì bytes/s giảm khi traffic đầu vào cũng giảm.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đếm mỗi `channelRead()` như một business message | Sai khi TCP phân mảnh/gom frame | Đếm sau decoder |
| Dùng cùng Counter cho byte encrypted và plaintext | Dashboard không nhất quán | Đặt tên theo ranh giới pipeline |
| Coi `writeAndFlush()` success là peer ACK | Diễn giải sai delivery | Dùng ACK/result ở tầng ứng dụng |
| Dùng `System.currentTimeMillis()` để đo khoảng thời gian ngắn | Đồng hồ wall-clock có thể điều chỉnh | Dùng `System.nanoTime()` để đo duration cùng process |
| Chỉ báo latency trung bình | Che tail latency | Histogram p95/p99 và phân bố |
| Tạo label `requestId`, `channelId` | Cardinality lớn, telemetry có thể quá tải | Aggregate metric, dùng trace/log chi tiết có chọn lọc |
| Ghi log payload trong handler đo | Rủi ro dữ liệu nhạy cảm, chi phí I/O | Chỉ ghi metadata đã kiểm soát |
| Push metrics HTTP trong `channelRead()` | Chặn EventLoop | Recorder nonblocking, scrape/export độc lập |
| Đếm outbound attempted như bytes đã nhận | Thống kê lạc quan | Phân biệt attempted, write completion, app ACK |
| Không hủy timer của request đã xong | Giữ state/rò bộ nhớ | Cancel timer, clear khi Channel đóng |
| Dùng một `BusinessMetricsHandler` mutable cho nhiều Channel | Correlation lẫn client | Handler instance riêng mỗi Channel |
| Không có hard cap pending chỉ vì đã có metrics | OOM/latency tăng vô hạn | Quota per-channel/global, backpressure |
| So sánh p99 từ hai workload hoặc bucket khác nhau như tuyệt đối | Kết luận sai | Chuẩn hóa scope/labels/bucket |
| Không đo lỗi/cancel/timeout | Chỉ thấy phần request “may mắn” hoàn tất | Đo cả outcomes và số pending còn mở |

## 17. Quy trình áp dụng vào một dịch vụ Netty

1. **Định nghĩa “message” và “response”:** frame, request, logical event hay stream; nêu rõ semantics.
2. **Vẽ pipeline:** đánh dấu điểm đo byte encrypted/plaintext, message đã decode và response đã encode.
3. **Chọn Counter/Histogram/Gauge:** đặt tên chứa đơn vị, phân biệt attempted/success/failure.
4. **Đặt timer theo correlation ID:** lưu timestamp trên EventLoop hoặc request context; timeout và cleanup khi Channel đóng.
5. **Giữ chi phí thấp:** recorder thread-safe, nonblocking, không lưu payload và không tạo label vô hạn.
6. **Bổ sung metric để giải thích nguyên nhân:** EventLoop lag, worker queue, inbound/outbound pressure, memory.
7. **Kiểm thử với EmbeddedChannel:** byte count, fragmentation, message count, write promise, timeout, close và ByteBuf lifecycle.
8. **Kiểm thử với socket/TLS thật:** so sánh byte wire với byte ứng dụng, tạo peer chậm và burst.
9. **Xây dashboard/SLO rõ semantics:** chọn đúng mốc đo latency và ranh giới accepted/success.
10. **Quan sát và điều chỉnh:** dùng traffic, tail latency và error rate cùng nhau để quyết định capacity hoặc backpressure.

## 18. Câu hỏi tự kiểm tra

1. Một lần `channelRead()` nhận 100 byte có nhất thiết là một request không? Vì sao?
2. Nếu đặt byte metrics sau `SslHandler`, metric đó có thể khác byte metrics trước TLS ở điểm nào?
3. Sự khác biệt giữa message throughput và byte throughput là gì khi payload size biến thiên?
4. Vì sao cần phân biệt `write_attempted`, `write_success` và ACK nghiệp vụ?
5. Đo response latency từ request đã decode tới write future hoàn tất khác RTT phía client như thế nào?
6. Tại sao dùng `System.nanoTime()` thay cho `System.currentTimeMillis()` khi đo khoảng thời gian?
7. Nếu một request timeout rồi response đến muộn, nên xử lý timer và metric ra sao?
8. Vì sao một handler đo response theo request ID cần instance riêng cho từng Channel hoặc key session?
9. Những nhãn nào không nên đưa vào Counter hoặc Histogram khi có hàng trăm nghìn Channel?
10. Cùng một lượng request/giây, vì sao traffic TLS byte/giây có thể khác traffic plaintext?
11. Khi p99 tăng và outbound unwritable channels tăng, bạn cần kiểm tra thêm những metric nào?
12. Tại sao cần kiểm thử bằng cả `EmbeddedChannel` và socket thật?
13. Nếu metric báo thời gian response thấp nhưng client thấy RTT cao, hãy nêu ba giả thuyết.
14. Một dịch vụ WebSocket phân mảnh message cần đếm logical message ở vị trí nào?

## 19. Tài liệu tham khảo

- **Netty 4.1 API:** `ChannelPipeline`, `ChannelDuplexHandler`, `ChannelHandlerContext`, `ChannelPromise`, `ChannelFuture`, `ByteBuf`.
- **Netty 4.1 API:** `SslHandler`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `EmbeddedChannel`, `WriteBufferWaterMark`.
- **Micrometer / OpenTelemetry Metrics / Prometheus:** khái niệm Counter, Gauge, Histogram, aggregation, units, label cardinality và telemetry overhead.
- **PromQL:** `rate(...)`, `histogram_quantile(...)`, cách tổng hợp Histogram theo nhãn `le`.
- **Java SE:** `System.nanoTime()` và các nguyên tắc đo thời gian bằng monotonic clock.
- **Lý thuyết hàng đợi:** Little's Law, throughput, in-flight count và latency trong hệ thống bất đồng bộ.

> **Ghi nhớ:** Một metric chỉ hữu ích khi **đã định nghĩa rõ ranh giới đo**. Trong Netty, byte ở transport, message sau decoder và thời gian request–response là ba góc nhìn khác nhau; hãy đo đúng điểm pipeline, bảo vệ EventLoop và đối chiếu thông lượng với độ trễ cùng backlog để hiểu trạng thái thực của hệ thống.
