# Trạng thái writability và dữ liệu outbound tồn đọng

## 1. Vì sao cần quan sát khả năng ghi của Channel?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta dùng Netty để xây dựng client/server TCP/UDP bất đồng bộ, làm việc với `EventLoop`, `Channel`, `ChannelPipeline`, codec, `ByteBuf`, reference counting, TLS và backpressure. Khi server phát dữ liệu nhanh hơn tốc độ mạng hoặc tốc độ đọc của peer, dữ liệu outbound chưa gửi hết có thể tích tụ. Nếu thiếu quan sát, sự cố thường chỉ được phát hiện khi độ trễ tăng mạnh, direct memory cao hoặc kết nối bị ngắt.

Ví dụ: một hệ thống streaming có 20.000 kết nối WebSocket. Sau khi client chuyển từ Wi-Fi sang mạng di động chậm, server vẫn ghi liên tục. Một số `Channel` bị đánh dấu **unwritable**; các message chưa ghi hết giữ bộ nhớ và làm tăng thời gian chờ. Đội vận hành cần biết:

1. Bao nhiêu Channel đang writable hoặc unwritable?
2. Chúng bị unwritable bao lâu và có tự phục hồi không?
3. Bao nhiêu dữ liệu đang chờ trong *hàng đợi ứng dụng* so với phần *Netty outbound*?
4. Có phải network/client chậm, EventLoop bị nghẽn, encoder/TLS tốn CPU hay producer phát quá nhanh?
5. Khi nào cần giảm tốc, ngừng đọc từ nguồn, từ chối request hoặc đóng client chậm?

Bài học **“Trạng thái writability và dữ liệu outbound tồn đọng”** thuộc chương **Quan sát hệ thống**, tập trung vào cách **đo, diễn giải, ghi metric và cảnh báo**. Việc thiết lập watermark chỉ là một phần; quan sát đúng mới giúp kết luận nguyên nhân và kiểm chứng chính sách backpressure.

### Kết quả mong đợi

Sau bài học, bạn có thể:

- Giải thích `Channel.isWritable()`, `channelWritabilityChanged(...)` và cơ chế high/low watermark.
- Phân biệt các tầng chứa dữ liệu outbound và giới hạn chính xác của từng loại metric.
- Thiết kế bộ metric về số Channel đang nghẽn, thời gian nghẽn, khoảng cách tới ngưỡng, backlog ứng dụng, write failure và event-loop lag.
- Viết handler theo dõi writability không block EventLoop, không lưu `ByteBuf` và không làm sai luồng sự kiện.
- Kết hợp observability với chính sách gửi dữ liệu có giới hạn và kiểm thử bằng `EmbeddedChannel`.
- Tránh high-cardinality labels, log payload nhạy cảm và suy luận nhầm write future với ACK nghiệp vụ.

## 2. Đường đi của outbound data: dữ liệu tồn đọng ở đâu?

Một thông điệp có thể chờ ở nhiều nơi trước khi peer nhận được:

```text
Producer / business service
          │
          ▼
Hàng đợi ứng dụng (nếu có)     ← App queue bytes / messages
          │
          ▼
Outbound encoder / codec       ← Có thể đổi kích thước message
          │
          ▼
ChannelOutboundBuffer          ← WriteBufferWaterMark / isWritable()
          │
          ▼
Transport / socket send buffer ← Kernel queue, TCP send window
          │
          ▼
TCP network / TLS records
          │
          ▼
Socket nhận / client application
```

Đường này là sơ đồ khái quát: `SslHandler` và các outbound codec thực tế có thể giữ buffer hoặc thực hiện các bước mã hóa bổ sung trước khi dữ liệu tới transport. Một số giao thức còn có queue riêng ở tầng stream.

### 2.1. Hàng đợi ứng dụng

Một `ArrayDeque` hoặc message broker buffer do ứng dụng quản lý có thể giữ dữ liệu trước `channel.write(...)`. Phần này **không tự động được tính** vào watermark của Channel. Nếu hàng đợi này không giới hạn, Channel có thể vẫn writable trong khi ứng dụng đã giữ hàng gigabyte dữ liệu.

Cần tự ghi nhận `app_queued_messages`, `app_queued_bytes` và số lần reject/drop/coalesce. Đo từ **quyền sở hữu dữ liệu của ứng dụng**: cộng khi queue nhận message, trừ khi message được lấy ra để ghi, loại bỏ hoặc release.

### 2.2. Netty ChannelOutboundBuffer

`ChannelOutboundBuffer` quản lý các outbound message đang chờ ghi tại tầng transport, bao gồm message chưa flush và message đã flush nhưng chưa ghi xong. `WriteBufferWaterMark` theo dõi lượng pending outbound do Netty ước lượng tại đây. Byte count có thể bao gồm overhead kế toán và phụ thuộc cách ước lượng message/encoder.

Không nên coi chỉ số này là:

- Tổng số byte của mọi queue ứng dụng.
- Số byte chính xác đã được socket/kernel chấp nhận.
- Số byte thực sự ở trên đường truyền.
- Số byte mà client đã đọc hoặc xác nhận xử lý.

Các API công khai như `isWritable()` và `bytesBeforeUnwritable()`/`bytesBeforeWritable()` hữu ích cho việc giám sát **trạng thái và khoảng cách tới ngưỡng**, nhưng không phải API đo tổng backlog tuyệt đối cho mọi tầng. Truy cập các cấu trúc nội bộ qua `channel.unsafe()` chỉ để lấy pending bytes dễ làm instrumentation phụ thuộc chi tiết implementation; nên ưu tiên API ổn định và metric do ứng dụng sở hữu.

### 2.3. Socket send buffer, TCP và client

Sau khi Netty flush thành công một lượng byte xuống socket, kernel vẫn có thể giữ chúng chờ truyền hoặc chờ ACK TCP. Điều kiện mạng, RTT, congestion window và tốc độ đọc của client còn ảnh hưởng thời gian giao hàng. `ChannelFuture` ghi thành công **không chứng minh ứng dụng ở peer đã xử lý dữ liệu**.

Với TLS, một request ứng dụng có thể trở thành nhiều TLS records; với WebSocket/HTTP/2, còn có framing và flow-control riêng. Không cộng giản đơn byte count từ nhiều tầng rồi gọi đó là “số byte chưa được peer nhận”, vì các bộ đếm có thể nói về những giai đoạn khác nhau của cùng một payload.

## 3. isWritable, high watermark và low watermark

### 3.1. Ý nghĩa của Channel.isWritable()

`channel.isWritable()` cho biết Channel hiện được Netty đánh dấu là có khả năng tiếp nhận thêm outbound writes, theo watermark và các cờ writability khác. Đây là **tín hiệu backpressure tức thời**, không phải phép kiểm tra rằng peer đang đọc đủ nhanh.

Một `Channel` có thể chuyển unwritable khi pending outbound bytes vượt `highWaterMark`, rồi chỉ trở lại writable do watermark khi pending giảm xuống dưới `lowWaterMark`. Cơ chế có hai ngưỡng nhằm tạo **hysteresis** (vùng trễ), tránh đảo trạng thái liên tục.

Ví dụ:

```java
WriteBufferWaterMark mark =
        new WriteBufferWaterMark(32 * 1024, 64 * 1024);
```

Với cấu hình `low = 32 KiB` và `high = 64 KiB`:

| Pending bytes minh họa | Trạng thái theo watermark | Diễn giải |
|---:|---|---|
| 12 KiB | Writable | Chưa có áp lực lớn |
| 60 KiB | Writable | Vẫn dưới high |
| 70 KiB | **Unwritable** | Vượt high |
| 50 KiB | Unwritable | Chưa giảm xuống dưới low |
| 32 KiB | Unwritable | Bằng low, chưa nhỏ hơn low |
| 25 KiB | **Writable** | Giảm xuống dưới low |

Điều kiện chuyển ngưỡng là **`pending > high`** và **`pending < low`**. Ở giữa hai ngưỡng, trạng thái do watermark giữ nguyên. Ngoài ra, một cờ writability do thành phần khác thiết lập có thể khiến `isWritable() == false` dù pending bytes đã ít.

### 3.2. Không dùng isWritable làm hạn mức cứng

Khi `isWritable() == false`, Netty **không tự từ chối mọi write**. Nếu producer tiếp tục ghi, outbound buffer vẫn có thể tăng. Một message lớn cũng có thể đẩy buffer vượt high watermark trong một lần write duy nhất.

Do đó, khi theo dõi unwritable, cần kiểm chứng rằng ứng dụng **thực sự giảm tốc hoặc dừng nhận thêm việc**, có hàng đợi bounded và xử lý overload rõ ràng. Quan sát số Channel unwritable mà không đo phản ứng của producer mới chỉ giải quyết một nửa bài toán.

### 3.3. isWritable còn chịu ảnh hưởng từ các cờ khác

Một số handler hoặc ứng dụng có thể quản lý writability bổ sung. Vì vậy:

- `channelWritabilityChanged(...)` nói rằng **trạng thái writability đổi**, không cam kết nguyên nhân là high/low watermark.
- Không quy mọi lần unwritable thành “network chậm” khi chưa có thêm bằng chứng.
- Tránh ghi log “pending vượt high” chỉ dựa vào `isWritable()==false`.
- Nếu cần phân loại nguyên nhân, instrument những lớp biết rõ chính sách của chúng: hàng đợi ứng dụng, stream flow control, rate limiter, thông báo backpressure từ downstream.

## 4. Hai API đo khoảng cách tới chuyển trạng thái

Netty còn cung cấp:

- `channel.bytesBeforeUnwritable()`: ước lượng bao nhiêu byte có thể được đưa thêm vào outbound trước khi Channel trở thành unwritable; **trả 0 khi đã unwritable**.
- `channel.bytesBeforeWritable()`: ước lượng bao nhiêu byte cần được giải phóng khỏi outbound trước khi Channel có thể writable; **trả 0 khi đã writable**.

Các giá trị này phục vụ chẩn đoán và quyết định gửi có kiểm soát, nhưng **không phải số byte pending chính xác** và không thể thay cho giới hạn kích thước message.

```java
Channel channel = ctx.channel();

boolean writable = channel.isWritable();

long distanceToTransition = writable
        ? channel.bytesBeforeUnwritable()
        : channel.bytesBeforeWritable();

// Không coi distanceToTransition là tổng pending bytes.
```

**Giải thích thực tế:** giả sử Channel đang writable và `bytesBeforeUnwritable()` nhỏ; lượng message lớn tiếp theo có thể chuyển Channel sang unwritable. Nhưng con số này có thể thay đổi ngay sau khi quan sát do các write/flush khác và phụ thuộc ước lượng kích thước. Đừng dùng nó để “đặt chỗ chắc chắn” rồi cho nhiều producer ghi vô hạn.

Nếu Channel đã unwritable do một cờ khác chứ không chỉ watermark, `bytesBeforeWritable()` có thể không mô tả trực tiếp số byte cần drain để khôi phục. Thường nên hiển thị **trạng thái hiện tại cùng khoảng cách tới chuyển trạng thái**, không gán tên gây hiểu sai như `pending_bytes_exact`.

## 5. Lựa chọn bộ metric quan sát tối thiểu

Một bộ metric hữu ích phải trả lời ba câu hỏi: **mức độ** (bao nhiêu Channel), **độ bền** (nghẽn bao lâu) và **tác động** (ảnh hưởng tới queue/latency/lỗi nào).

| Metric gợi ý | Kiểu | Ý nghĩa |
|---|---|---|
| `netty_channels_active` | Gauge | Số Channel đang active |
| `netty_channels_unwritable` | Gauge | Số Channel hiện unwritable |
| `netty_writability_to_unwritable_total` | Counter | Số lần chuyển writable → unwritable |
| `netty_writability_to_writable_total` | Counter | Số lần phục hồi writable |
| `netty_unwritable_duration_seconds` | Histogram | Thời gian mỗi đợt Channel liên tục unwritable |
| `netty_bytes_before_unwritable` | Sampled histogram/gauge tổng hợp | Khoảng cách đến ngưỡng khi đang writable |
| `netty_bytes_before_writable` | Sampled histogram/gauge tổng hợp | Khoảng cách phục hồi khi đang unwritable |
| `netty_app_outbound_queued_bytes` | Gauge | Byte đang nằm trong queue **của ứng dụng** |
| `netty_app_outbound_queued_messages` | Gauge | Message đang nằm trong queue của ứng dụng |
| `netty_outbound_rejected_total` | Counter | Số message bị từ chối vì quota/backpressure |
| `netty_outbound_dropped_total` | Counter | Số message bị loại theo chính sách có chủ đích |
| `netty_write_failures_total` | Counter | Số write future thất bại |
| `netty_write_completion_seconds` | Histogram | Thời gian từ lúc gọi write đến khi future hoàn tất |
| `netty_eventloop_lag_seconds` | Histogram | Độ trễ thực thi tác vụ/timer trên EventLoop |
| `netty_connections_closed_slow_client_total` | Counter | Số kết nối đóng theo chính sách slow consumer |

Tên metric chỉ là **quy ước minh họa**; hệ thống thực tế có thể dùng Micrometer/OpenTelemetry/Prometheus naming conventions khác. Điều quan trọng là mỗi metric có **định nghĩa rõ**, đơn vị và phạm vi đo.

### 5.1. Các chiều phân nhóm (labels) nên có

Các label ít giá trị khác nhau thường phù hợp:

- `service` / `module`: ví dụ `RUNTIME_NETWORK_ENGINE_NETTY`.
- `transport`: `tcp`, `websocket`, `http2`.
- `direction` hoặc `operation` khi metric thật sự có ý nghĩa theo chiều.
- `endpoint_group` hoặc `route_group` theo tập route cấu hình trước.
- `result`: `success`, `failure`, `rejected`, `timeout`.
- `region` / `instance` khi hệ thống quan sát đã có sẵn.

**Tránh dùng** `channelId`, `clientId`, địa chỉ IP, correlation ID, request ID hoặc URI/path động làm Prometheus label. Với hàng chục nghìn kết nối, chúng gây cardinality bùng nổ. Khi cần truy vết một Channel cụ thể, dùng **structured log có sampling** hoặc trace với quy định bảo vệ dữ liệu riêng, không tạo một time series mới cho mỗi kết nối.

### 5.2. Counter, gauge và histogram không thay thế nhau

- **Counter:** đo số lần xảy ra sự kiện; tăng đơn điệu trong vòng đời tiến trình. Dùng cho chuyển trạng thái và write failure.
- **Gauge:** phản ánh trạng thái hiện tại; phải giảm khi Channel phục hồi/đóng, nếu không sẽ “đếm ma”.
- **Histogram:** lưu phân phối, đặc biệt quan trọng với thời gian unwritable và write completion; tổng trung bình có thể che giấu tail latency.

Nếu dashboard chỉ đo số lần Channel chuyển unwritable, một Channel bị nghẽn liên tục 30 phút có thể trông “ít sự kiện” hơn một Channel nhấp nháy nhiều lần. Vì vậy **số Channel unwritable hiện tại và thời gian ở trạng thái đó** quan trọng không kém transition counter.

## 6. Theo dõi sự kiện channelWritabilityChanged an toàn

`ChannelInboundHandlerAdapter.channelWritabilityChanged(...)` là điểm mở rộng tự nhiên để nhận sự kiện. Handler quan sát phải **nhẹ, không blocking và truyền tiếp sự kiện** bằng `ctx.fireChannelWritabilityChanged()` để các handler backpressure khác không bị mất tín hiệu.

### 6.1. Hợp đồng metric collector

```java
interface WritabilityMetrics {
    void enteredUnwritable();
    void leftUnwritable(long durationNanos);
    void sampledDistance(boolean writable, long bytesBeforeChange);
}
```

Bộ thu thập thật có thể cập nhật `LongAdder`/histogram hoặc ghi metric qua thư viện quan sát. Các thao tác trong interface phải nhanh, không được xuất network request đồng bộ trong callback EventLoop.

### 6.2. Handler cho một Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class WritabilityProbe extends ChannelInboundHandlerAdapter {
    private final WritabilityMetrics metrics;

    // Handler được tạo riêng cho mỗi Channel; state thuộc EventLoop.
    private boolean inUnwritableState;
    private long unwritableSinceNanos;

    WritabilityProbe(WritabilityMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        sampleState(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        sampleState(ctx.channel());
        // Rất quan trọng: các handler phía sau còn cần tín hiệu này.
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        finishOutstandingInterval();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // Phòng trường hợp pipeline bỏ handler trước khi Channel đóng.
        finishOutstandingInterval();
        super.handlerRemoved(ctx);
    }

    private void sampleState(Channel channel) {
        boolean writable = channel.isWritable();
        long now = System.nanoTime();

        if (!writable && !inUnwritableState) {
            inUnwritableState = true;
            unwritableSinceNanos = now;
            metrics.enteredUnwritable();
        } else if (writable && inUnwritableState) {
            inUnwritableState = false;
            metrics.leftUnwritable(now - unwritableSinceNanos);
        }

        long distance = writable
                ? channel.bytesBeforeUnwritable()
                : channel.bytesBeforeWritable();

        metrics.sampledDistance(writable, distance);
    }

    private void finishOutstandingInterval() {
        if (inUnwritableState) {
            inUnwritableState = false;
            metrics.leftUnwritable(
                    System.nanoTime() - unwritableSinceNanos);
        }
    }
}
```

**Vì sao lưu thời điểm bằng `System.nanoTime()`?** Nó thích hợp tính **khoảng thời gian đã trôi qua**; không dùng `System.currentTimeMillis()` cho khoảng cách sub-second vì đồng hồ tường có thể bị điều chỉnh. Ghi timestamp UTC vào log/audit có thể dùng đồng hồ tường riêng.

**Vì sao phải dọn ở `channelInactive` và `handlerRemoved`?** Một Channel có thể đóng khi vẫn đang unwritable và không phát thêm sự kiện chuyển về writable. Nếu không trừ gauge và kết thúc khoảng thời gian, hệ thống sẽ báo có Channel bị nghẽn dù kết nối không còn tồn tại.

**Tính đúng đắn:** ví dụ giả định handler được chạy theo EventLoop mặc định và không bị thay đổi đồng thời từ executor khác. Với `EventExecutorGroup`, phải giữ mọi mutation của state trên một ngữ cảnh thực thi đã xác định.

### 6.3. Collector tổng hợp nhỏ để minh họa

```java
import java.util.concurrent.atomic.LongAdder;

final class InMemoryWritabilityMetrics implements WritabilityMetrics {
    private final LongAdder activeUnwritable = new LongAdder();
    private final LongAdder enteredTotal = new LongAdder();
    private final LongAdder completedTotal = new LongAdder();
    private final LongAdder completedUnwritableNanos = new LongAdder();

    @Override
    public void enteredUnwritable() {
        activeUnwritable.increment();
        enteredTotal.increment();
    }

    @Override
    public void leftUnwritable(long durationNanos) {
        activeUnwritable.decrement();
        completedTotal.increment();
        completedUnwritableNanos.add(Math.max(0L, durationNanos));
    }

    @Override
    public void sampledDistance(boolean writable, long bytesBeforeChange) {
        // Sản phẩm thực: ghi vào histogram hoặc sampler có giới hạn.
        // Không tạo một label riêng cho mỗi Channel.
    }

    long activeUnwritable() {
        return activeUnwritable.sum();
    }

    long transitionsToUnwritable() {
        return enteredTotal.sum();
    }

    long completedIntervals() {
        return completedTotal.sum();
    }

    long totalBlockedNanos() {
        return completedUnwritableNanos.sum();
    }
}
```

Collector dùng chung giữa các Channel, còn `WritabilityProbe` **riêng từng Channel**. `LongAdder` phù hợp với cập nhật đồng thời thường xuyên nhưng snapshot giữa các biến không nhất thiết nguyên tử tuyệt đối; dashboard quan sát thường chấp nhận tính nhất quán cuối cùng. Để xem p95/p99 của thời gian nghẽn, cần histogram ở metric backend chứ không chỉ tổng thời gian như mã minh họa.

## 7. Đặt probe ở đâu trong ChannelPipeline?

Với TCP/TLS và một codec ví dụ:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;

final class ObservedInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext tlsContext;
    private final WritabilityMetrics metrics;

    ObservedInitializer(SslContext tlsContext,
                        WritabilityMetrics metrics) {
        this.tlsContext = tlsContext;
        this.metrics = metrics;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        p.addLast("tls", tlsContext.newHandler(ch.alloc()));

        // Phát hiện và ghi nhận thay đổi writability của Channel.
        p.addLast("writabilityProbe", new WritabilityProbe(metrics));

        p.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        64 * 1024, 0, 4, 0, 4));
        p.addLast("frameEncoder", new LengthFieldPrepender(4));

        p.addLast("business", new BusinessHandler());
    }
}
```

`BusinessHandler` ở đây là handler nghiệp vụ do ứng dụng cung cấp, chưa được định nghĩa trong ví dụ. `SslContext` được cấu hình trước với chứng chỉ/trust phù hợp và tái sử dụng; `SslHandler` tạo mới cho mỗi Channel.

`channelWritabilityChanged` là inbound user event và truyền từ đầu pipeline về sau; đặt probe phía sau TLS và trước business handler giúp cả probe lẫn business handler nhận sự kiện. Quan trọng hơn vị trí chính xác là **không chặn/nuốt sự kiện**, **không bypass outbound encoder/TLS** và **không để handler giám sát thao túng state của nghiệp vụ**.

**Lưu ý:** ví dụ dùng framing có length field để nhấn mạnh rằng TCP là byte stream; ranh giới message không phụ thuộc `flush()` hay `isWritable()`.

## 8. Đo backlog ứng dụng một cách trung thực

`Channel.isWritable()` không biết một producer đang giữ bao nhiêu message ở queue ngoài Channel. Vì vậy cần instrument queue do ứng dụng sở hữu.

### 8.1. Quy tắc đếm byte với ByteBuf

Giả sử một queue `Deque<ByteBuf>`:

- Khi chấp nhận buffer vào queue: tăng `queuedMessages` và `queuedBytes` bằng `readableBytes()`.
- Khi lấy buffer khỏi queue để `ctx.write(...)`: giảm các bộ đếm **ngay lúc chuyển ownership**.
- Khi drop/timeout/Channel close: giảm bộ đếm rồi `release()` nếu queue còn sở hữu buffer.
- Khi reject trước khi queue nhận: **không** tăng queue gauge; caller phải release hoặc giữ buffer theo hợp đồng.

```java
// Pseudocode minh họa state chỉ chạy trên Channel EventLoop.
boolean enqueue(ByteBuf data) {
    int size = data.readableBytes();

    if (size > MAX_MESSAGE_BYTES ||
            size > MAX_QUEUE_BYTES - queuedBytes) {
        rejectedTotal++;
        return false; // Caller vẫn sở hữu data.
    }

    queue.addLast(data);
    queuedBytes += size;
    queuedMessages++;
    return true;
}

void handOffOne(ChannelHandlerContext ctx) {
    ByteBuf next = queue.removeFirst();
    queuedBytes -= next.readableBytes();
    queuedMessages--;

    // Sau write, outbound pipeline sở hữu ByteBuf.
    ctx.write(next);
}
```

Đây là một đoạn **minh họa ownership**, không phải class queue hoàn chỉnh. `MAX_MESSAGE_BYTES`/`MAX_QUEUE_BYTES` và các trường counter phải được khai báo trong implementation thực. Cần kiểm tra `channel.isWritable()`, có giới hạn số message mỗi lần drain và gọi `flush()` đúng thời điểm.

### 8.2. Tránh cộng đúp

Khi queue lấy message ra để write, message đó có thể chuyển từ `app_queued_bytes` sang outbound buffer của Netty. Nếu cộng cả hai metric vào một con số “total unsent” mà không làm rõ thời điểm và encoding overhead, kết quả có thể sai do cùng dữ liệu được đếm ở hai tầng gần nhau.

Tốt nhất hiển thị các biểu đồ **theo tầng**:

```text
Application queue bytes ──► Netty writability/bytes-to-threshold
          │                           │
          │                           ▼
          └────────────► Transport write completion latency
                                      │
                                      ▼
                              Peer ACK/business latency
```

Với mỗi metric, document chính xác “bắt đầu tính ở đâu, kết thúc khi nào, đối tượng nào sở hữu”.

## 9. Theo dõi write future và thời gian chờ ghi

`Channel.write(...)` và `writeAndFlush(...)` trả `ChannelFuture`. Listener giúp ghi nhận:

- Có lỗi ghi không?
- Ghi mất bao lâu theo định nghĩa của Netty?
- Những khoảng thời gian latency bất thường có trùng với lúc Channel unwritable không?

Ví dụ helper:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

static ChannelFuture observedWrite(
        Channel channel, Object response, WriteMetrics metrics) {

    long startedNanos = System.nanoTime();
    ChannelFuture future = channel.writeAndFlush(response);

    future.addListener((ChannelFutureListener) completed -> {
        long elapsed = Math.max(0L, System.nanoTime() - startedNanos);

        metrics.observeWriteCompletion(elapsed, completed.isSuccess());
        if (!completed.isSuccess()) {
            metrics.incrementWriteFailure();
        }
    });

    return future;
}

interface WriteMetrics {
    void observeWriteCompletion(long durationNanos, boolean success);
    void incrementWriteFailure();
}
```

*Đoạn code tập trung vào instrumentation; chọn đúng nơi gọi write để response đi qua encoder và `SslHandler` của protocol. `response` phải có kiểu message mà pipeline hiểu.*

**Điều không được suy luận:** khi write future thành công, Netty đã hoàn thành thao tác ghi theo transport semantics, **chưa chắc dữ liệu đã được peer xử lý**. Với yêu cầu bảo đảm giao hàng, cần ACK ở tầng ứng dụng, correlation ID và timeout tương ứng.

**Hiệu năng instrumentation:** gắn listener cho mọi write nhỏ có thể tạo overhead đáng kể. Có thể đo theo batch, sampling hoặc metric ở một outbound handler dùng chung; đánh giá overhead của chính công cụ quan sát. Không log nội dung `ByteBuf` trong write listener.

## 10. Phân biệt nghẽn socket với EventLoop bị chặn

Một Channel unwritable lâu chưa đủ chứng minh mạng chậm. Cũng có thể EventLoop không có thời gian xử lý write, codec nặng, queue producer phình to hoặc TLS mã hóa tốn CPU.

| Hiện tượng quan sát | Các khả năng cần kiểm tra |
|---|---|
| Unwritable tăng, event-loop lag bình thường, peer chậm | Mạng hoặc client đọc chậm, outbound backlog |
| Unwritable tăng **cùng** event-loop lag | Có thể EventLoop đang bận/chặn, write không được tiến hành đúng hạn |
| App queue tăng nhưng ít Channel unwritable | Producer queue hoặc logic drain không hoạt động; chưa handoff xuống Channel |
| Write future latency tăng nhưng outbound backlog không cao | Kiểm tra executor, codec, flush policy và thời điểm đo |
| Pending sau flush không giảm | Network/socket congested, peer chậm, hoặc ghi không tiến triển |
| Nhiều Channel bị nghẽn đồng thời trên một EventLoop | Điều tra tác vụ blocking/CPU trên EventLoop và các bottleneck chung |
| Chỉ một tenant/route có reject cao | Rate limit, burst hoặc chính sách quota theo tenant/route |
| HTTP/2 stream chậm nhưng parent Channel vẫn writable | Flow control ở cấp stream/connection; cần thêm metric protocol |

### 10.1. Đo event-loop lag

Một cách là schedule một task định kỳ trên EventLoop và so sánh thời điểm thực chạy với thời điểm dự kiến. Nếu callback bị trì hoãn, event-loop lag tăng. Cần đo bằng đồng hồ đơn điệu và hẹn lịch tiếp có giới hạn; **không tạo thêm timer trên mỗi packet hoặc mỗi write**.

Pseudo-code:

```java
// Chạy qua một công cụ/handler được kiểm soát, không blocking.
long scheduledFor = System.nanoTime() + intervalNanos;

eventLoop.schedule(() -> {
    long lag = Math.max(0L, System.nanoTime() - scheduledFor);
    metrics.observeEventLoopLag(lag);
    // Lập lịch vòng sau nếu còn chạy.
}, intervalNanos, TimeUnit.NANOSECONDS);
```

Lag thể hiện độ trễ của scheduler, không tự cho biết nguyên nhân. Khi nghi ngờ EventLoop bị block, kiểm tra flame graph, thread dump, profiling/JFR, số task đang pending và những đoạn code dùng `sleep()`, `sync()`, JDBC blocking hoặc thao tác CPU nặng.

### 10.2. Flush policy ảnh hưởng quan sát

`write(...)` có thể đưa message vào outbound nhưng chưa yêu cầu flush; `flush()` cho phép Netty thử ghi xuống transport. Nếu ứng dụng gom write theo batch mà **không có deadline**, pending bytes có thể lớn dù mạng khỏe.

Khi chẩn đoán, thu thập cả **thời gian từ lúc write đến lúc flush**, số lần flush, kích thước batch và write future latency. Không cố sửa bằng cách flush liên tục trong busy loop khi Channel unwritable.

## 11. Tính đặc thù của TLS, HTTP/2, WebSocket và UDP

### 11.1. TLS

`SslHandler` mã hóa plaintext thành TLS records và có state handshake/shutdown riêng. TLS encryption có thể thay đổi kích thước dữ liệu và số buffer. Đừng dùng độ dài payload ứng dụng làm ước lượng chính xác ciphertext pending trên wire.

Nên theo dõi TLS handshake latency/failures, channel active-but-not-ready và độ trễ ghi trên TLS path. Một kết nối TCP đã active nhưng TLS handshake chưa xong không nên bị gộp vào nhóm “đã sẵn sàng nhận message nghiệp vụ”.

### 11.2. HTTP/2

HTTP/2 multiplex nhiều stream trên một TCP/TLS Channel. `Channel.isWritable()` phản ánh tình trạng parent Channel; một stream có thể bị hạn chế bởi **HTTP/2 flow-control window**, kể cả khi parent vẫn writable.

Cần bổ sung quan sát:

- Active streams và thời gian stream chờ ghi.
- Flow-control window/bytes đang chờ theo stream và connection, ở mức tổng hợp.
- Hàng đợi response trên từng stream nếu ứng dụng có queue riêng.
- Lỗi protocol/stream reset, response timeout.

Đừng tạo nhãn metric cho từng stream ID vì cardinality rất cao; dùng trace có sampling để điều tra từng request cụ thể.

### 11.3. WebSocket

Kết nối WebSocket lâu dài dễ gặp slow consumer. Sau khi TLS và HTTP Upgrade thành công, frame `TextWebSocketFrame`/`BinaryWebSocketFrame` được gửi qua outbound pipeline; writability đo ở mức Channel. Một client nhận chậm có thể làm nhiều frame tồn đọng.

Cần chính sách:

- Giới hạn queue outbound theo client.
- Có ngưỡng cảnh báo thời gian unwritable liên tục.
- Với sự kiện có thể thay thế, coalesce/drop theo quy tắc nghiệp vụ.
- Với message phải bảo đảm giao hàng, không âm thầm drop; chuyển sang durable queue/ACK hoặc ngắt kết nối có trạng thái rõ.
- Đảm bảo control frames, Ping/Pong/Close và graceful shutdown không bị queue dữ liệu nghiệp vụ giữ vô thời hạn.

### 11.4. UDP

UDP không có mô hình stream TCP và kernel send buffer semantics giống nhau. `DatagramChannel` vẫn có các API outbound của Netty, nhưng **không được diễn giải writability của UDP giống hoàn toàn TCP slow-consumer detection**. UDP datagram có thể mất, đổi thứ tự hoặc bị drop do mạng/kernel; cần metric send failures, datagram rate, kích thước packet, retry/loss/ACK ứng dụng (nếu protocol có) thay vì dựa riêng trên `isWritable()`.

## 12. Dashboard và cảnh báo có ý nghĩa

Một dashboard gợi ý cho Netty server:

| Hàng dashboard | Biểu đồ | Câu hỏi |
|---|---|---|
| Tổng quan kết nối | Active Channels; số/tỷ lệ unwritable | Tác động rộng hay cục bộ? |
| Thời gian nghẽn | p50/p95/p99 duration; số đợt đang mở | Nghẽn ngắn hay kéo dài? |
| Dữ liệu ứng dụng chờ | Queue bytes/messages, rejects/drops | Có queue không giới hạn đang tăng không? |
| Ghi ra transport | Write failures, completion latency, flush rate | Ghi có tiến triển không? |
| EventLoop | Lag, thread CPU và busy/blocking diagnostics | Nghẽn do I/O hay thread? |
| TLS và protocol | Handshake failures; HTTP/2 stream waits; WebSocket slow clients | Nút nghẽn đặc thù protocol ở đâu? |
| Tài nguyên | Heap/direct memory, GC, open connections | Hệ thống có gần ngân sách tài nguyên không? |

Ví dụ quy tắc cảnh báo **tham khảo để hiệu chỉnh**, không phải ngưỡng tuyệt đối:

1. Tỷ lệ Channel unwritable tăng đồng thời với p99 write completion latency trong nhiều phút.
2. `app_queued_bytes` tăng liên tục và reject rate bắt đầu tăng.
3. Một tỷ lệ đáng kể Channel unwritable kéo dài quá SLA gửi message.
4. Event-loop lag vượt ngân sách latency kèm hàng đợi outbound tăng.
5. Direct memory tăng trong khi lượng message xử lý không tăng tương ứng.

Khi thiết kế cảnh báo, dùng **cửa sổ thời gian** và ngưỡng tối thiểu về lưu lượng để tránh nhiễu. Không alert chỉ vì một Channel chuyển unwritable trong vài mili giây: đây có thể là tín hiệu backpressure hoàn toàn bình thường.

### 12.1. Ví dụ truy vấn Prometheus

Giả sử exporter cung cấp các metric ví dụ ở mục 5, các biểu thức **minh họa**:

```promql
# Tổng Channel đang unwritable
sum(netty_channels_unwritable)

# Tỷ lệ Channel unwritable, bảo vệ trường hợp mẫu số bằng 0
sum(netty_channels_unwritable)
/
clamp_min(sum(netty_channels_active), 1)

# Tốc độ chuyển sang unwritable trong 5 phút
sum(rate(netty_writability_to_unwritable_total[5m]))

# Tốc độ lỗi ghi trong 5 phút
sum(rate(netty_write_failures_total[5m]))
```

Nếu xuất histogram thời gian unwritable theo dạng Prometheus classic histogram:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(netty_unwritable_duration_seconds_bucket[5m])
  )
)
```

Cần lưu ý histogram dựa trên **những đợt nghẽn đã kết thúc**. Một Channel đang nghẽn suốt 30 phút chưa hoàn tất interval nên chưa xuất hiện trong histogram completion; phải bổ sung gauge số phiên đang nghẽn và, nếu cần, thống kê **tuổi của các interval đang mở**. Nếu công cụ xuất native histogram hoặc metric khác định dạng, truy vấn cần điều chỉnh cho đúng.

## 13. Bảo mật và chi phí của instrumentation

Observability bản thân nó cũng có thể gây rủi ro:

- **Không log payload:** dữ liệu `ByteBuf` outbound có thể chứa token, thông tin cá nhân hoặc thông điệp đã giải mã TLS. Instrumentation chỉ ghi độ dài, trạng thái, thời gian và mã lỗi đã chuẩn hóa.
- **Không dùng log sync trong EventLoop:** gọi mạng, ghi file đồng bộ hoặc format stack trace cho mọi write có thể làm chậm chính loop đang đo.
- **Không giữ Channel/ByteBuf vô hạn:** registry metric keyed bằng Channel object mà không cleanup khi close gây memory leak.
- **Không high-cardinality metrics:** mỗi Channel một label làm tăng RAM của metric backend và chi phí scrape.
- **Không sampling gây thiên lệch nghiêm trọng:** nếu chỉ lấy mẫu các message thành công, sẽ bỏ qua tail latency/lỗi của những client chậm.
- **Đảm bảo accounting idempotent:** nếu handler bị remove/Channel close, trừ gauge một lần; đừng để âm.
- **Tách nghiệp vụ khỏi metric:** lỗi metrics exporter không được làm mất phản hồi cho client, trừ khi hệ thống có yêu cầu audit bắt buộc được thiết kế rõ.

Nếu muốn điều tra một kết nối cụ thể, ghi một **correlation ID** được quản lý có thời hạn trong log có sampling và quyền truy cập; tránh dùng ID đó làm label metric toàn cục.

## 14. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra logic handler và tín hiệu writability mà không cần socket thật. Với test watermark, ta có thể đưa outbound message vào hàng đợi chưa flush để làm pending bytes vượt ngưỡng, rồi flush để quan sát khả năng phục hồi.

### 14.1. Kiểm thử chuyển trạng thái và cleanup

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WritabilityProbeTest {
    @Test
    void recordsUnwritableInterval() {
        InMemoryWritabilityMetrics metrics =
                new InMemoryWritabilityMetrics();
        EmbeddedChannel ch = new EmbeddedChannel(
                new WritabilityProbe(metrics));

        ch.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(128, 256));

        try {
            // write chưa flush: outbound pending vượt high watermark.
            ByteBuf data = Unpooled.buffer(512).writeZero(512);
            ch.write(data);
            ch.runPendingTasks();

            assertFalse(ch.isWritable());
            assertEquals(1L, metrics.activeUnwritable());
            assertEquals(1L, metrics.transitionsToUnwritable());

            // Flush làm EmbeddedChannel nhận outbound, pending giảm.
            ch.flush();
            ch.runPendingTasks();

            assertTrue(ch.isWritable());
            assertEquals(0L, metrics.activeUnwritable());
            assertEquals(1L, metrics.completedIntervals());

            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            outbound.release();
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Giới hạn phép thử:** ở `EmbeddedChannel`, transport được mô phỏng và thường tiêu thụ outbound ngay sau flush, khác socket thật. Các assertion chứng minh wiring của sự kiện/state trong mô hình test tối giản; chưa chứng minh hành vi khi kernel send buffer đầy, TLS overhead hay mạng thật có jitter.

Các giá trị pending Netty còn phụ thuộc estimator và overhead mỗi entry. Chọn payload lớn hơn high đủ rõ để tránh phụ thuộc một số byte lẻ.

### 14.2. Kiểm thử Channel đóng khi vẫn unwritable

Cần thêm test:

1. Ghi outbound dữ liệu vượt high.
2. Xác nhận gauge `activeUnwritable == 1`.
3. Đóng Channel trước khi flush (hoặc remove handler theo mô hình test).
4. Xác nhận gauge trở lại 0 và interval được kết thúc **một lần**.
5. Giải phóng `ByteBuf` còn lại bằng `finishAndReleaseAll()`.

Nếu dùng `readOutbound()`, test đã nhận ownership của `ByteBuf`, nên phải `release()`. Không release buffer ngay sau `ch.write(buf)` nếu chưa chuyển quyền lại cho test.

### 14.3. Ma trận kiểm thử observability

| Kịch bản | Điều cần xác minh |
|---|---|
| Writable ban đầu | Gauge unwritable = 0 |
| Vượt high watermark | Counter enter tăng và gauge unwritable tăng |
| Pending giảm nhưng chưa dưới low | Chưa phát phục hồi sớm |
| Pending dưới low | Counter recover và duration được ghi |
| Channel đóng khi đang unwritable | Gauge không còn giá trị ma; interval kết thúc một lần |
| Handler bị remove khi đang unwritable | Cleanup idempotent, không double-decrement |
| Callback ở ngoài EventLoop | Có quy tắc schedule/đồng bộ phù hợp |
| Queue app đầy | `queued_bytes` ổn định dưới quota, reject counter tăng |
| Write future lỗi | `write_failures_total` tăng; không log raw payload |
| Chỉ write mà không flush | Không gọi đó là network failure nếu chưa có flush |
| HTTP/2 stream blocked | Metric stream-level chỉ ra vấn đề dù parent writable |
| Nhiều Channel đồng thời | Không tạo label riêng từng client; metrics tổng hợp đúng |

## 15. Kiểm thử tích hợp và điều tra một slow consumer

Trong môi trường tích hợp có socket TCP thật, tạo một server Netty phát dữ liệu theo nhịp và một client đọc rất chậm. Các bước:

1. **Baseline:** peer đọc nhanh, gửi message đều, đo Channel writable, throughput, write completion latency và queue app.
2. **Throttled client:** client chủ động đọc chậm; tăng lượng outbound có giới hạn đến khi writability chuyển false.
3. **Backpressure activation:** khi Channel unwritable, producer dừng/giảm tốc, ứng dụng không tiếp tục đưa message mới vô hạn.
4. **Stable pressure:** quan sát pending và queue app không vượt ngân sách, event-loop lag không tăng mất kiểm soát, không có leak.
5. **Recovery:** client đọc lại; Channel phục hồi writable, producer tiếp tục theo hạn mức và không gửi trùng/sai thứ tự.
6. **Timeout:** một client hoàn toàn không đọc; xác minh chiến lược đóng slow client và dọn metric/state.
7. **Concurrent load:** hàng nghìn Channel, chỉ một nhóm slow; xem nhóm nhanh có bị ảnh hưởng bởi tài nguyên dùng chung hay không.

Khi gặp cảnh báo, có thể phân tích theo chuỗi:

```text
Channel unwritable tăng?
       │
       ├── Có: ứng dụng có ngừng ghi và queue bounded?
       │          │
       │          ├── Không: sửa backpressure/admission
       │          └── Có: kiểm tra peer/network, flush và EventLoop lag
       │
       └── Không: app queue vẫn tăng?
                  │
                  ├── Có: producer/queue/drain chưa liên kết đúng
                  └── Không: điều tra codec, downstream/ACK và metrics
```

Không nên khắc phục theo phản xạ bằng cách tăng `highWaterMark`. Tăng watermark thường chỉ cho phép giữ nhiều dữ liệu hơn, có thể làm tăng độ trễ và direct memory. Hãy xác định nút nghẽn trước, rồi đo lại bằng workload đại diện.

## 16. Những hiểu lầm thường gặp

| Nhận định sai | Giải thích đúng |
|---|---|
| “`isWritable() == true` nghĩa là peer đã nhận xong” | Chỉ phản ánh trạng thái writable của Channel, không phải ACK |
| “Unwritable luôn do mạng chậm” | Cũng có thể do EventLoop bị bận, encoder/TLS, cờ writability khác hoặc flush policy |
| “High watermark là bộ giới hạn cứng” | Netty vẫn có thể nhận write vượt ngưỡng; producer phải dừng |
| “`bytesBeforeWritable()` là backlog tuyệt đối” | Đây là khoảng cách tới chuyển trạng thái, không phải toàn bộ pending data |
| “Watermark đo cả queue ứng dụng” | Queue tự quản lý phải có metric riêng |
| “Một write = một gói TCP” | TCP là byte stream; flush/packet/ACK không tương ứng một-một |
| “Counter chuyển unwritable đủ để đo nghẽn” | Cần thêm gauge hiện tại và duration |
| “Histogram interval cho thấy mọi Channel đang kẹt” | Interval chưa kết thúc không xuất hiện trong histogram hoàn thành |
| “Mọi write nên log byte payload để debug” | Rò dữ liệu nhạy cảm và gây overhead |
| “Gắn channelId làm Prometheus label là tiện” | Cardinality bùng nổ, tăng RAM/chi phí |
| “Đóng Channel thì gauge tự giảm” | Instrumentation phải cleanup ở lifecycle phù hợp |
| “Flush liên tục sẽ giải quyết nghẽn outbound” | Nếu peer/network chậm thì flush không tạo thêm capacity |
| “Parent HTTP/2 writable thì mọi stream đều writable” | HTTP/2 có flow control riêng theo stream |

## 17. Bài tập vận dụng

**Tình huống:** một gateway Netty phục vụ 15.000 kết nối WSS truyền telemetry. Mỗi client có queue outbound có giới hạn, TLS được xử lý bởi `SslHandler`, một số client di động chậm. Dịch vụ bắt đầu có hiện tượng p99 latency tăng và direct memory cao. Dashboard hiện chỉ có metric `active_connections` nên không xác định được nguyên nhân.

Yêu cầu thiết kế:

1. Vẽ đường đi outbound từ queue ứng dụng đến `SslHandler`, transport và peer. Nêu ở đâu có thể lưu dữ liệu chờ và vì sao không cộng các giá trị tùy tiện.
2. Định nghĩa sáu đến mười metric trọng yếu với tên, đơn vị, kiểu, điểm tăng/giảm và giới hạn label cardinality.
3. Viết `ChannelInboundHandlerAdapter` theo dõi `channelWritabilityChanged` và duration; giải thích cleanup khi Channel đóng.
4. Chọn low/high watermark phù hợp với số kết nối và message size, đồng thời bảo vệ queue ứng dụng bằng quota byte/message.
5. Khi một client unwritable lâu, mô tả policy dừng producer, drop/coalesce khi được phép hoặc disconnect có kiểm soát.
6. Đề xuất cách đo write future latency và giải thích vì sao chưa phải application ACK.
7. Thêm kiểm tra event-loop lag và flush frequency để phân biệt network slow consumer với handler blocking.
8. Viết test `EmbeddedChannel` cho chuyển trạng thái và đóng Channel khi unwritable.
9. Thiết kế load test với peer đọc chậm, phục hồi, ngắt kết nối và so sánh hiệu quả trước/sau tuning.
10. Phác thảo dashboard cùng hai alert, giải thích cách tránh cảnh báo nhiễu khi Channel chỉ unwritable vài mili giây.

**Tiêu chí đạt:** metric có định nghĩa trung thực; không tạo nhãn theo từng client; không block EventLoop; không leak `ByteBuf`; khi client chậm, lượng queue có giới hạn và hệ thống còn phục vụ được client nhanh; có thể chứng minh recovery bằng test.

## 18. Tổng kết

- `Channel.isWritable()` là **tín hiệu backpressure hiện tại** của Channel; không đồng nghĩa peer nhận/ACK xong.
- `channelWritabilityChanged(...)` giúp instrument **chuyển trạng thái**; cần ghi cả gauge hiện tại và **thời gian unwritable**, đồng thời dọn gauge khi Channel đóng hoặc handler bị remove.
- `bytesBeforeUnwritable()` và `bytesBeforeWritable()` là **khoảng cách tới chuyển trạng thái**, không phải số byte tồn đọng tuyệt đối.
- Dữ liệu outbound có thể chờ ở queue ứng dụng, Netty outbound buffer, encoder/TLS, kernel hoặc protocol stream; **đo từng tầng đúng hợp đồng**, tránh cộng đúp.
- Kết hợp metric Channel với queue bytes, write future latency, flush policy, EventLoop lag, direct memory và protocol flow control để tìm nguyên nhân.
- Watermark không tự chặn write; cần bounded queue, admission control, điều tiết producer và chính sách slow consumer rõ ràng.
- Hạn chế overhead instrumentation và cardinality; không log dữ liệu nhạy cảm hoặc chặn EventLoop.
- Dùng `EmbeddedChannel` để chứng minh state/callback; dùng kiểm thử TCP/TLS thật để chứng minh hành vi tải và mạng.

### Tài liệu tham khảo

- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
