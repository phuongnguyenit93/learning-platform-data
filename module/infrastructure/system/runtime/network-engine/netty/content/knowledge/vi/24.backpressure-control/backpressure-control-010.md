# Gom write và lựa chọn thời điểm flush

## 1. Vì sao gom write quan trọng trong Netty?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ứng dụng client/server được xây dựng trên `Channel`, `EventLoop`, `ChannelPipeline`, codec TCP/UDP, `ByteBuf` và các `ChannelFuture` bất đồng bộ. Một thao tác ghi có vẻ đơn giản — gửi một message tới client — thực tế phải đi qua các outbound handler, bộ đệm của Netty, hệ điều hành và mạng. Nếu mỗi message nhỏ đều kích hoạt flush ngay lập tức, hệ thống có thể tốn thêm CPU và I/O. Ngược lại, nếu chỉ gọi `write(...)` mà quên `flush()`, dữ liệu có thể nằm chờ trong Netty rất lâu.

**Gom write (write batching)** là việc gửi nhiều thông điệp qua `write(...)` trước khi chủ động gọi `flush()`. **Lựa chọn thời điểm flush** là cách cân bằng giữa thông lượng (throughput), độ trễ (latency), mức sử dụng CPU và lượng dữ liệu đang chờ (pending bytes).

Bài học thuộc chương **Kiểm soát tải** và tập trung vào các câu hỏi:

1. `write()`, `flush()` và `writeAndFlush()` khác nhau ra sao?
2. Vì sao nhiều `write` rồi một lần `flush` có thể giảm chi phí?
3. Flush theo số message, số byte, thời gian, sự kiện hay trước khi kết thúc phiên?
4. Làm thế nào để không giữ message vô hạn khi tải thấp hoặc client nhận chậm?
5. Làm sao phối hợp batching với `isWritable()`, watermark, TLS, HTTP/2 và vòng đời `ByteBuf`?
6. Kiểm thử thế nào để biết dữ liệu được flush đúng lúc, đúng thứ tự và không rò rỉ?

Mục tiêu là xây dựng một chính sách gửi **có giới hạn, không chặn EventLoop và có thời hạn tối đa để dữ liệu không bị giữ lại**.

## 2. Ba lời gọi outbound cơ bản

Netty có ba thao tác liên quan trực tiếp đến bài này:

| API | Ý nghĩa thực tế | Khi nào dùng |
|---|---|---|
| `channel.write(msg)` hoặc `ctx.write(msg)` | Đưa message vào đường outbound, chưa yêu cầu flush ngay | Đang gom các message |
| `channel.flush()` hoặc `ctx.flush()` | Yêu cầu đẩy các write chưa flush qua outbound pipeline tới transport | Kết thúc một batch, tới hạn timer hoặc cần phản hồi nhanh |
| `channel.writeAndFlush(msg)` hoặc `ctx.writeAndFlush(msg)` | Ghi một message **và** phát tín hiệu flush | Thông điệp cuối batch, ACK/control frame cần nhanh hoặc lưu lượng thưa |

Ví dụ: ứng dụng muốn gửi ba frame:

```java
// Giả sử ctx nằm trong handler ứng dụng WebSocket
// và phía trước ctx trong pipeline đã có WebSocket encoder.
ctx.write(new TextWebSocketFrame("A"));
ctx.write(new TextWebSocketFrame("B"));
ctx.writeAndFlush(new TextWebSocketFrame("C"));
```

Lệnh cuối gửi tín hiệu flush qua cùng đường outbound, vì vậy các frame `A`, `B`, `C` đã xếp trước đó được đưa vào đợt flush. **Điều này không có nghĩa ba frame bị gộp thành một WebSocket frame, một TLS record hay một gói TCP.** Mỗi tầng có quy tắc framing/buffering riêng.

Ngược lại, viết:

```java
ctx.write(new TextWebSocketFrame("A"));
ctx.write(new TextWebSocketFrame("B"));
// Không bao giờ gọi flush.
```

không bảo đảm hai frame được đẩy ra socket đúng lúc. Nếu không có handler/sự kiện khác thực hiện flush, dữ liệu có thể tiếp tục nằm ở khu vực chưa flush cho đến khi Channel đóng hoặc pipeline có hành động khác.

### 2.1. write và flush là những bước khác nhau

Ở mức ý tưởng, đường đi của một message outbound là:

```text
Ứng dụng
   |
   | write(message)
   v
Các outbound encoder/handler
   |
   v
ChannelOutboundBuffer: các write chưa flush
   |
   | flush()
   v
Dữ liệu đủ điều kiện được ghi ra transport
   |
   v
Socket send buffer của hệ điều hành
   |
   v
Mạng → peer
```

Trong Netty, `ChannelOutboundBuffer` giữ cả các entry chưa flush lẫn các entry đã flush nhưng chưa ghi xong. `flush()` làm những entry chưa flush đủ điều kiện được đưa xuống transport; **không** bảo đảm hệ điều hành nhận hết dữ liệu chỉ trong một lần gọi, và càng không bảo đảm peer đã đọc hoặc xử lý message.

`ChannelFuture` của write thể hiện hoàn tất hoặc thất bại của thao tác ghi theo mô hình Netty. Đó **không phải ACK nghiệp vụ**. Nếu cần biết peer đã xử lý đơn hàng hoặc đã lưu sự kiện, phải có protocol ACK riêng.

### 2.2. Điểm gọi write ảnh hưởng đường đi trong Pipeline

Sự kiện inbound lan truyền từ đầu tới cuối pipeline. Outbound đi từ vị trí phát sinh lệnh theo chiều ngược lại về phía đầu pipeline:

```text
HEAD ← SslHandler ← FrameEncoder ← BatchingHandler ← BusinessHandler ← TAIL
          ^               ^                 ^
          |               |                 |
          +----- đường write/flush từ BusinessHandler
```

- `channel.write(...)` bắt đầu từ phía cuối pipeline, đi qua các outbound handler thích hợp.
- `ctx.write(...)` bắt đầu **từ trước vị trí của `ctx`** theo chiều outbound. Nếu gọi từ handler nằm trước encoder hoặc `SslHandler`, có thể bỏ qua những handler đó.
- `flush` cũng đi theo hướng outbound và có thể bị handler khác trì hoãn/hợp nhất.

Trong code ứng dụng, chọn vị trí gọi nhất quán để mọi message đi qua encoder, TLS và handler gom flush như thiết kế.

## 3. Tại sao gom write có thể tăng throughput?

Giả sử server tạo 1.000 thông điệp nhỏ cho một Channel. Hai cách xử lý:

**Cách A — flush sau từng message:**

```java
for (ByteBuf msg : messages) {
    channel.writeAndFlush(msg);
}
```

**Cách B — gom một batch hữu hạn:**

```java
for (ByteBuf msg : messages) {
    channel.write(msg);
}
channel.flush();
```

Cách B giảm số lần kích hoạt đường flush và có thể tạo điều kiện để Netty gom các thao tác ghi ở tầng transport. Trong nhiều workload, điều này giúp giảm overhead xử lý, số lần chuyển trạng thái và chi phí syscall. Tuy nhiên, **một batch 1.000 message cố định chưa chắc phù hợp**: nếu nguồn không kiểm soát kích thước, batch có thể chiếm quá nhiều bộ nhớ hoặc EventLoop quá lâu.

### 3.1. Ba loại chi phí cần phân biệt

1. **Chi phí encode/write:** tạo object, xử lý encoder, ước lượng kích thước, đưa message vào outbound buffer. Những chi phí này **vẫn tồn tại** cho mỗi `write`.
2. **Chi phí flush/transport:** đánh dấu dữ liệu đã flush, thử đẩy ra socket, kích hoạt nhiều công việc ghi. Gom flush có thể giảm phần chi phí này.
3. **Chi phí giao thức/mạng:** TCP segmentation, TLS record encryption, kiểm soát cửa sổ TCP và khả năng nhận của peer. Flush không quyết định chính xác số packet hoặc record cuối cùng.

Nếu message quá lớn, network đang nghẽn hoặc encoder chiếm CPU chủ yếu, gom flush có thể đem lại lợi ích nhỏ hơn kỳ vọng.

### 3.2. Đổi throughput lấy latency

Gom theo thời gian khiến một message phải đợi các message tiếp theo hoặc đến hạn timer. Ví dụ:

| Cách gửi | Khi nào dữ liệu được flush | Ưu điểm | Đổi lại |
|---|---|---|---|
| Mỗi message | Gần như ngay sau khi `write` | Độ trễ chờ tại ứng dụng thấp | Chi phí flush cao hơn nếu traffic dày |
| Mỗi 32 message | Đủ 32 message | Tốt cho burst lớn | Traffic thưa có thể đợi mãi nếu không có deadline |
| Mỗi 64 KiB | Tổng byte đạt ngưỡng | Kiểm soát kích thước batch | Message nhỏ tới chậm cũng có thể đợi lâu |
| Mỗi tối đa 2 ms | Timer hết hạn | Chặn trần thời gian chờ do batching | Thêm timer/scheduling, vẫn tăng latency tới mức deadline |
| Theo sự kiện `channelReadComplete` | Kết thúc đợt inbound read | Hữu ích cho server request/response | Outbound không phụ thuộc inbound vẫn cần chính sách flush |
| Hybrid | Đạt số message, số byte, deadline **hoặc** tín hiệu khẩn | Cân bằng thông lượng và độ trễ | Logic trạng thái phức tạp hơn |

**Batching tốt là batching có điểm dừng rõ ràng.** Cấu hình chỉ có ngưỡng số message mà không có deadline sẽ gây latency vô hạn khi tốc độ nguồn thấp.

## 4. Chọn trigger flush theo từng tình huống

### 4.1. Flush theo số lượng message

Cấu hình ví dụ: tối đa 32 message trước mỗi flush. Phù hợp với event stream có nhiều message nhỏ tương đối đồng đều. Tuy nhiên, 32 message có thể tương đương 2 KiB hoặc hàng megabyte nếu kích thước không đồng nhất.

Vì thế không nên chỉ giới hạn theo số phần tử.

### 4.2. Flush theo số byte

Cấu hình ví dụ: flush khi tổng kích thước message chưa flush vượt 64 KiB. Cách này giảm rủi ro gom quá nhiều byte, nhưng không thể coi đó là giới hạn bộ nhớ cứng: codec, TLS và buffer của Netty có thể thêm overhead, còn một message lớn có thể vượt ngưỡng trong một lần `write`.

Hãy kiểm tra kích thước tối đa của **từng message** trước khi nhận và kết hợp `WriteBufferWaterMark` để hạn chế pending outbound trên Channel.

### 4.3. Flush theo deadline

Nếu muốn mỗi message chỉ nằm trong giai đoạn batching khoảng tối đa 2 ms ở điều kiện EventLoop hoạt động bình thường:

1. Khi batch chuyển từ rỗng sang có dữ liệu, hẹn một timer.
2. Khi message/byte chạm ngưỡng thì flush ngay, hủy timer cũ.
3. Nếu chưa chạm ngưỡng và timer đến hạn, flush dữ liệu hiện có.
4. Nếu batch đã được flush do một lý do khác, callback timer cũ không được flush lặp một cách vô nghĩa.

**Deadline không phải cam kết thời gian thực cứng.** Nếu EventLoop đang bị chặn hoặc CPU quá tải, timer có thể chạy trễ. Điều này làm nổi bật yêu cầu không chặn EventLoop.

### 4.4. Flush theo sự kiện và thao tác điều khiển

Một số sự kiện thường cần flush kịp thời:

- Kết thúc một batch có giới hạn do ứng dụng vừa tạo.
- Kết thúc một đợt xử lý inbound read, sau khi đã xếp các response tương ứng.
- Chuẩn bị gửi thông điệp điều khiển yêu cầu độ trễ thấp, như ACK của giao thức ứng dụng, WebSocket Pong/Close hoặc frame thông báo trạng thái quan trọng.
- Phát hiện Channel đã trở thành unwritable trong khi còn dữ liệu **chưa flush**; cần flush những gì đã nhận để transport có cơ hội giảm pending bytes.
- Kết thúc phiên theo giao thức: flush message cuối và theo dõi `ChannelFuture` trước những bước đóng tiếp theo.

Không dùng một chính sách trì hoãn flush mù quáng cho mọi message. Một ACK cần phản hồi nhanh không nên bị giữ nhiều mili giây chỉ vì ứng dụng đang cố đạt ngưỡng batch.

## 5. Kết hợp write, flush và Watermark

`Channel.isWritable()` chịu ảnh hưởng từ các cờ writability của Netty, trong đó có `WriteBufferWaterMark`. Khi pending outbound vượt high watermark, Netty có thể đánh dấu Channel là unwritable; khi giảm xuống dưới low watermark, Channel có thể writable trở lại nếu không bị cờ khác chặn.

**Điểm cần hiểu:** pending bytes bao gồm dữ liệu đã write nhưng **chưa flush**, và cả dữ liệu đã flush mà transport chưa ghi xong. Vì vậy, nếu chỉ `write` nhiều lần không flush, Channel có thể chuyển thành unwritable do chính phần dữ liệu đang bị giữ lại.

```mermaid
flowchart TD
    A[Producer có message] --> B{Channel còn active<br/>và writable?}
    B -- Không --> C[Không nhận thêm; báo pause<br/>hoặc reject theo chính sách]
    B -- Có --> D[write message]
    D --> E{Đạt ngưỡng byte,<br/>count hoặc Channel đổi unwritable?}
    E -- Có --> F[flush batch]
    E -- Không --> G{Đến deadline?}
    G -- Có --> F
    G -- Chưa --> H[Đợi message mới / timer]
    F --> I[Theo dõi write future<br/>và writability]
    I --> A
```

### 5.1. Watermark không phải hard quota

- `isWritable() == true` không bảo đảm còn chỗ cho một message quá lớn.
- Một lần `write` có thể làm vượt high watermark trước khi ứng dụng kịp kiểm tra lại.
- `isWritable() == false` không khiến `write()` tự động từ chối hoặc giải phóng message.
- Flush không làm pending bytes giảm ngay nếu socket vẫn nghẽn.
- Queue ứng dụng, executor queue và hàng đợi upstream nằm **ngoài** phạm vi đo của Channel watermark.

Ứng dụng phải có admission control, giới hạn số byte đang chờ ở các tầng riêng và hành vi overload rõ ràng. Một timer flush thường xuyên không giải quyết được client không đọc dữ liệu.

### 5.2. Sự kiện channelWritabilityChanged

`channelWritabilityChanged(...)` cho biết trạng thái writability thay đổi. Nếu Channel unwritable, producer cần giảm hoặc ngừng cung cấp dữ liệu. Nếu writable trở lại, producer có thể thử cấp thêm theo quota.

Tránh vòng lặp:

```java
// Không được chặn EventLoop để chờ writable.
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

Việc block EventLoop có thể làm chậm chính hoạt động flush/write và các callback cần thiết để hệ thống phục hồi.

## 6. Ví dụ đơn giản: nhiều write, một flush

Xét một handler WebSocket cần phát ba frame liên tiếp:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

static void sendSnapshot(ChannelHandlerContext ctx) {
    ChannelFuture first = ctx.write(
            new TextWebSocketFrame("{\"part\":1}"));
    ChannelFuture second = ctx.write(
            new TextWebSocketFrame("{\"part\":2}"));
    ChannelFuture third = ctx.writeAndFlush(
            new TextWebSocketFrame("{\"part\":3,\"done\":true}"));

    first.addListener(f -> {
        if (!f.isSuccess()) {
            // Ghi metric / đóng theo chính sách.
            ctx.close();
        }
    });
    second.addListener(f -> {
        if (!f.isSuccess()) {
            ctx.close();
        }
    });
    third.addListener(f -> {
        if (!f.isSuccess()) {
            ctx.close();
        }
    });
}
```

Chỉ có **một lời gọi flush tường minh** sau ba lời gọi write. Mỗi frame có một future riêng để theo dõi lỗi ghi. Future của frame cuối **không thay thế** việc quan sát lỗi của các frame trước trong mọi pipeline/transport.

Cần chú ý:

- Mẫu này phù hợp khi ba frame đã được chuẩn bị sẵn và số lượng nhỏ, có giới hạn.
- `TextWebSocketFrame` được chuyển quyền sở hữu sang pipeline khi ghi. Không `release()` thủ công ngay sau `write(...)`.
- Thứ tự được bảo toàn khi các thao tác được xếp tuần tự trên cùng Channel và cùng đường outbound.
- Với nguồn liên tục, cần thêm cơ chế flush theo deadline và backpressure. Không được chờ đủ ba message khi chỉ có một message xuất hiện.

### 6.1. Không gom một batch vô hạn trên EventLoop

Một vòng lặp gửi hàng triệu message trong một callback có thể làm EventLoop bị chiếm quá lâu dù cuối cùng có flush. EventLoop còn phục vụ nhiều Channel, timeout và TLS handshake.

Thực hành phù hợp là chia công việc thành các batch hữu hạn rồi nhường quyền thực thi cho EventLoop để xử lý sự kiện khác. Nếu upstream tự sinh vô hạn, phải áp dụng quota trước khi tạo hàng triệu object.

## 7. Ví dụ thực hành: batcher với count, byte và deadline

Đoạn Java dưới đây minh họa một **helper dùng cho đúng một Channel TCP gửi `ByteBuf`**, gom các lời gọi `write` và phát `flush` khi:

- Đã gửi vào batch 32 message;
- Tổng payload đang gom đạt 64 KiB;
- Channel chuyển sang unwritable sau một lần write;
- Hoặc message đầu tiên của batch đã đợi khoảng 2 ms.

Helper **không chứa queue riêng**: nếu Channel không writable thì từ chối message và giữ quyền sở hữu cho caller. Upstream phải quyết định pause/reject/queue có giới hạn. Điều này giúp tránh âm thầm tạo queue mới không giới hạn.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class TimedWriteBatcher {
    private static final int MAX_MESSAGES_PER_BATCH = 32;
    private static final int MAX_BYTES_PER_BATCH = 64 * 1024;
    private static final int MAX_SINGLE_MESSAGE_BYTES = 16 * 1024;
    private static final long MAX_DELAY_MILLIS = 2;

    private final Channel channel;      // Một instance cho một Channel.
    private ScheduledFuture<?> flushTimer;
    private int unflushedMessages;
    private int unflushedBytes;
    private boolean closed;

    TimedWriteBatcher(Channel channel) {
        this.channel = channel;

        channel.closeFuture().addListener(f -> {
            closed = true;
            cancelTimer();
        });
    }

    /**
     * Chạy trên EventLoop của channel.
     * true  => đã chuyển ownership của ByteBuf cho Netty.
     * false => caller còn sở hữu ByteBuf, phải release hoặc xử lý.
     */
    boolean offer(ByteBuf data) {
        assertEventLoop();

        int size = data.readableBytes();
        if (closed || !channel.isActive()
                || size > MAX_SINGLE_MESSAGE_BYTES) {
            return false;
        }

        if (!channel.isWritable()) {
            // Nếu trước đó đã xếp write mà chưa flush, kích hoạt flush
            // để những byte đó có cơ hội đi xuống transport.
            flushNow();
            return false;
        }

        // Sau write, Netty sở hữu ByteBuf; không release thủ công.
        channel.write(data).addListener((ChannelFutureListener) future -> {
            if (!future.isSuccess()) {
                // Production: metric, log cause đã lọc và chính sách retry.
                future.channel().close();
            }
        });

        unflushedMessages++;
        unflushedBytes += size;

        if (unflushedMessages >= MAX_MESSAGES_PER_BATCH
                || unflushedBytes >= MAX_BYTES_PER_BATCH
                || !channel.isWritable()) {
            flushNow();
        } else if (flushTimer == null) {
            // Timer chỉ được tạo khi batch chuyển từ rỗng sang có dữ liệu.
            flushTimer = channel.eventLoop().schedule(
                    this::flushNow, MAX_DELAY_MILLIS, TimeUnit.MILLISECONDS);
        }

        return true;
    }

    void flushNow() {
        assertEventLoop();
        cancelTimer();

        if (unflushedMessages == 0) {
            return;
        }

        unflushedMessages = 0;
        unflushedBytes = 0;
        channel.flush();
    }

    private void cancelTimer() {
        if (flushTimer != null) {
            flushTimer.cancel(false);
            flushTimer = null;
        }
    }

    private void assertEventLoop() {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("Must run on Channel EventLoop");
        }
    }
}
```

Ví dụ sử dụng từ một handler nghiệp vụ (được tạo riêng cho Channel):

```java
// Giả sử sender là TimedWriteBatcher đã gắn với ctx.channel().
ByteBuf data = ctx.alloc().buffer();
data.writeBytes(payload);

if (!sender.offer(data)) {
    // Batcher chưa nhận quyền sở hữu: caller phải xử lý.
    data.release();
    // Thông báo upstream tạm ngừng hoặc trả lỗi quá tải.
}
```

### 7.1. Giải thích từng quyết định

**Giữ toàn bộ trạng thái trên EventLoop.** Các trường `unflushedMessages`, `unflushedBytes` và `flushTimer` không được bảo vệ bằng lock; do đó mọi lời gọi `offer` và `flushNow` phải chạy trên đúng EventLoop của Channel. Timer cũng chạy qua EventLoop này.

**Giới hạn message đơn lẻ.** Một lần `write` có thể vượt high watermark; do đó phải kiểm tra tối đa 16 KiB cho từng payload trong ví dụ. Hạn mức 16 KiB chỉ là lựa chọn minh họa, không thay thế giới hạn ở codec hay application.

**Timer chỉ tạo khi cần.** Sau khi batch đã được flush, timer cũ bị hủy. Nếu traffic thưa, message sẽ không bị giữ vô hạn chờ đủ 32 message. Timer có thể trễ nếu EventLoop quá tải; cần đo thực tế.

**Kiểm tra lại writability sau write.** Một write có thể đẩy pending outbound vượt high watermark. Nếu điều đó xảy ra, `flushNow()` được gọi ngay để tránh giữ các byte chưa flush làm Channel tiếp tục nghẽn.

**Không giấu queue.** Khi `offer` trả `false`, caller vẫn sở hữu `ByteBuf` và phải release, retry có kiểm soát hoặc thông báo lỗi. Không schedule tất cả message vào EventLoop qua `execute(...)` một cách vô hạn; điều đó chỉ chuyển chỗ tích tụ sang executor queue.

**Không kết luận giao hàng từ future.** Listener chỉ xử lý kết quả write; ứng dụng muốn exactly-once hoặc durable delivery phải xây dựng acknowledgment, deduplication và retry ở tầng nghiệp vụ.

### 7.2. Giới hạn và các điểm cần hoàn thiện cho production

Ví dụ minh họa cơ chế write/flush. Trong hệ thống thực cần bổ sung:

- Chính sách bounded queue/credit của producer trước khi gọi `offer` và giới hạn tổng byte trên mọi Channel.
- Xử lý lifecycle khi Channel đóng, outbound handler lỗi, timer chưa chạy hoặc có nhiều đường ghi cùng sử dụng Channel.
- Flush tường minh trước thông điệp điều khiển hoặc graceful shutdown và theo dõi write future.
- Nếu nhiều tác vụ application cùng gửi qua một Channel, bảo đảm batching state không bị cập nhật từ các thread khác.
- Việc tạo nhiều timer cho hàng chục nghìn Channel có chi phí; đo overhead hoặc xem xét gom flush theo các read loop ở mục tiếp theo.

**Điểm khác biệt quan trọng:** batcher này chỉ nhận `ByteBuf` đã phù hợp với đường outbound. Với HTTP/WebSocket, truyền đúng object giao thức (chẳng hạn `TextWebSocketFrame`) tới bộ encoder, hoặc thiết kế adapter batcher tổng quát có kiểm soát ownership; không gửi byte thô làm sai framing.

## 8. Gom flush tự động với FlushConsolidationHandler

Netty 4.1 có `FlushConsolidationHandler` trong gói `io.netty.handler.flush`. Handler này hợp nhất nhiều tín hiệu `flush` trong một số tình huống để giảm chi phí flush liên tiếp.

Ví dụ tích hợp trong một TCP server:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.flush.FlushConsolidationHandler;

final class MyInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Nếu kết nối có TLS hoặc outbound codec,
        // lắp các handler transport/codec tương ứng trước đây.
        p.addLast("flushConsolidation",
                new FlushConsolidationHandler(256, true));
        p.addLast("business", new BusinessHandler());
    }
}
```

Trong pipeline này, tín hiệu outbound `flush` từ `BusinessHandler` đi qua `FlushConsolidationHandler`. Hai tham số minh họa:

- `256`: số flush tối đa được hợp nhất trước khi handler buộc thực hiện một flush.
- `true`: cho phép hợp nhất flush ngay cả khi hiện không ở trong vòng đọc inbound, bằng cách sử dụng cơ chế lập lịch của handler.

Khi đang xử lý một đợt inbound read, handler có thể dồn các flush và thực hiện khi đợt đọc hoàn tất (`channelReadComplete`), trừ khi đã tới ngưỡng. Hành vi cụ thể phụ thuộc cấu hình và phiên bản Netty, nên cần kiểm thử đường đi latency-sensitive.

### 8.1. Khi nào chọn FlushConsolidationHandler?

Phù hợp khi ứng dụng đã có nhiều đoạn code gọi `writeAndFlush(...)`, nhưng một đợt xử lý inbound có thể phát sinh rất nhiều flush nhỏ. Thêm handler có thể giảm số lần flush mà không phải sửa toàn bộ caller.

Không nên coi đây là bộ điều tốc hoàn chỉnh:

- Handler hợp nhất **tín hiệu flush**, không tự giới hạn số message/byte mà ứng dụng đang tạo.
- Nếu producer luôn nhanh hơn network, vẫn cần `isWritable()`, watermark và queue có giới hạn.
- Với message cần flush tức thời (control/ACK), một handler đang gom flush có thể làm tăng độ trễ; cần thiết kế đường xử lý hoặc chính sách phù hợp.
- Handler phải nằm trên đúng đường outbound của các lời gọi `flush`. Nếu caller gọi từ vị trí bỏ qua handler, không có tác dụng hợp nhất.
- Không nên giả định một cấu hình phù hợp với mọi nhóm Channel; đo hiệu năng và tail latency trước/sau.

## 9. Lựa chọn khi nào flush trong các giao thức khác nhau

### 9.1. TCP tự thiết kế

Một protocol TCP có framing theo length field có thể gom nhiều message vào một lần flush, miễn là thứ tự được giữ và decoder phía nhận xử lý đúng ranh giới message. TCP là **byte stream**, không có khái niệm "mỗi lần flush tương ứng một bản tin phía nhận".

Với codec như `LengthFieldPrepender` và `LengthFieldBasedFrameDecoder`, frame boundaries phụ thuộc vào length field trong payload, không phụ thuộc `flush` hoặc số packet TCP. Không dùng flush như dấu phân cách message.

### 9.2. WebSocket

`TextWebSocketFrame` và `BinaryWebSocketFrame` vẫn là các frame riêng biệt dù được flush cùng một đợt. Gom frame phù hợp khi broadcast hoặc gửi snapshot nhiều phần; tuy nhiên, Ping/Pong, Close và tín hiệu tương tác cần được flush kịp thời theo yêu cầu giao thức.

Với `wss://`, dữ liệu đi qua `SslHandler` trước khi rời socket. Số TLS record được phát ra không có quan hệ một-một với số frame hoặc số lần flush. Khi graceful close, phải hoàn tất thứ tự close của WebSocket và TLS/transport; không đóng Channel quá sớm làm mất frame cuối.

### 9.3. HTTP/1.1

Một HTTP response nhỏ có thể dùng `writeAndFlush(response)` để giảm latency. Với HTTP chunked/streaming, có thể `write` nhiều `HttpContent` rồi flush theo batch có deadline. Nhưng phải đảm bảo client có thể nhận dữ liệu đủ thường xuyên theo SLA.

Không được trì hoãn mãi phần cuối `LastHttpContent`. Nếu response đang được truyền theo stream dài, flush theo byte/time giúp client bắt đầu xử lý sớm thay vì chờ toàn bộ body.

### 9.4. HTTP/2

HTTP/2 multiplex nhiều stream trên cùng một Channel TCP/TLS. Batching ở parent Channel ảnh hưởng **tất cả stream**. Ngoài writability của Channel còn có HTTP/2 flow-control window ở cấp stream/connection. Một stream đang bị flow control chặn không nhất thiết làm toàn bộ parent Channel bị unwritable.

Cần phối hợp quản lý stream priority/fairness, hạn mức buffer và flush theo thời hạn để tránh một stream lớn khiến frame điều khiển hoặc stream nhỏ bị trễ bất hợp lý. Đừng giả định `Channel.isWritable()` là toàn bộ trạng thái flow control của HTTP/2.

### 9.5. TLS

TLS có quá trình wrap plaintext thành ciphertext; một batch plaintext không đảm bảo trở thành một TLS record. Dồn flush có thể ảnh hưởng độ trễ của application data và đôi khi tác động tới tiến trình handshake/shutdown nếu handler cấu hình sai vị trí.

Không giữ các bản tin TLS điều khiển hoặc ứng dụng cần tiến triển nhanh chỉ vì đang tối ưu batching. Một batcher nên giới hạn thời gian chờ và có điểm flush rõ ràng khi chuyển trạng thái phiên.

## 10. Flush không giống TCP_NODELAY hoặc TCP_CORK

Ba khái niệm dễ bị nhầm:

| Cơ chế | Tầng | Tác dụng |
|---|---|---|
| Netty `write` / `flush` | User-space pipeline Netty | Quyết định khi nào yêu cầu đưa outbound messages qua transport |
| `TCP_NODELAY` | TCP socket | Tắt thuật toán Nagle khi bật; ảnh hưởng cách TCP gom segment nhỏ |
| TCP packetization / send buffer | Kernel/network | Quyết định byte được gửi và phân mảnh trên mạng theo điều kiện TCP |

Bật `TCP_NODELAY` **không thay thế** `flush()`. Nếu ứng dụng mới `write` mà chưa `flush`, dữ liệu vẫn có thể nằm tại lớp Netty, bất kể cờ TCP_NODELAY.

Ví dụ cấu hình Netty:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;

// Giả sử bootstrap đã có EventLoopGroup, channel class, handler.
bootstrap.option(ChannelOption.TCP_NODELAY, true);
```

Với server, `TCP_NODELAY` thường đặt qua `childOption(...)` trên accepted TCP Channels.

Lựa chọn bật/tắt `TCP_NODELAY` phụ thuộc latency, kích thước message, hành vi ghi và hệ điều hành. Không kết luận "TCP_NODELAY=true luôn nhanh hơn" nếu chưa đo workload thực tế.

## 11. Quản lý ByteBuf và write future khi gom batch

Gom write thường khiến nhiều `ByteBuf` cùng nằm trong pipeline hoặc ở queue của ứng dụng. Vì vậy, cần một hợp đồng ownership rõ ràng:

| Trạng thái | Ai sở hữu `ByteBuf`? | Điều cần làm |
|---|---|---|
| Message vừa tạo, chưa `write` | Caller / producer | Giữ hoặc release nếu không gửi |
| Batcher **từ chối** message | Caller / producer | Release hoặc retry có giới hạn |
| Message đã chuyển vào `Channel.write(...)` | Outbound pipeline/Netty | Không release thủ công sau write |
| Message còn trong queue **riêng** của ứng dụng | Ứng dụng/queue | Release khi bỏ queue hoặc Channel đóng |
| Message đã hoàn tất write thành công/thất bại | Pipeline/Netty xử lý tài nguyên đã sở hữu | Quan sát future, cập nhật trạng thái nghiệp vụ |

Nếu một `ByteBuf` còn được dùng ở nơi khác, phải `retain()` có mục đích và release đúng số lần; không lưu tham chiếu thô đến buffer mà `SimpleChannelInboundHandler` đã auto-release ở cuối callback.

### 11.1. Gắn listener vào từng future cần theo dõi

```java
ChannelFuture f1 = channel.write(buf1);
ChannelFuture f2 = channel.write(buf2);
ChannelFuture f3 = channel.write(buf3);

channel.flush();

f1.addListener(f -> {
    if (!f.isSuccess()) {
        // Report lỗi của buf1.
    }
});
f2.addListener(f -> {
    if (!f.isSuccess()) {
        // Report lỗi của buf2.
    }
});
f3.addListener(f -> {
    if (!f.isSuccess()) {
        // Report lỗi của buf3.
    }
});
```

Trong ví dụ này, các buffer phải là object mới và caller nhường quyền sở hữu khi ghi. Với một batch lớn, có thể gom thông tin kết quả vào bộ đếm hoặc `PromiseCombiner` nếu ứng dụng cần biết **toàn bộ tập write** hoàn tất. `PromiseCombiner` liên quan đến sự hoàn tất của các future, không biến chúng thành peer ACK.

### 11.2. Flush khi lỗi và đóng phiên

Lưu ý khi Channel đóng trong lúc còn message chưa flush:

- Những write chưa hoàn thành có thể thất bại khi Channel đóng.
- Việc gọi `close()` ngay sau `write()` mà không flush/đợi kết quả có thể làm mất dữ liệu.
- Với graceful shutdown, dừng nhận message mới, flush các message đang chờ, đợi future hoặc ACK theo SLA, sau đó đóng theo đúng giao thức (WebSocket Close, TLS shutdown...).
- Luôn có timeout nếu peer mất kết nối hoặc không phản hồi. Không chờ vô thời hạn.

Gọi `flush()` nhiều lần không bảo đảm khắc phục được socket nghẽn. Đặc biệt, **không tăng tốc bằng cách vòng lặp flush liên tục khi Channel unwritable**; điều đó chỉ tiêu tốn CPU.

## 12. Các lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Message nhỏ không bao giờ tới peer | Chỉ `write`, không có flush deadline | Có timer, end-of-batch flush hoặc `writeAndFlush` |
| CPU tăng khi burst dày | `writeAndFlush` cho từng message | Gom write, cân nhắc `FlushConsolidationHandler` |
| P99 latency tăng sau tối ưu | Batch size lớn hoặc timer quá dài | Giảm deadline, bypass cho control/ACK cần nhanh |
| Channel unwritable dù chưa flush | Pending unflushed bytes đã vượt watermark | Flush batch hiện tại, tạm dừng producer, kiểm soát hàng đợi |
| Flush thường xuyên nhưng pending không giảm | Peer/mạng chậm hoặc socket send buffer đầy | Backpressure, timeout, giới hạn queue, kiểm tra network |
| `IllegalReferenceCountException` | Double-release buffer đã giao cho Netty | Làm rõ ownership khi write/reject |
| Direct memory tăng | Queue riêng hoặc task queue không giới hạn | Giới hạn byte/entry; release khi hủy |
| HTTP/2 stream bị đói | Flush theo batch lớn, thiếu fairness/flow-control | Flush có deadline, giới hạn per-stream |
| WebSocket Close bị trì hoãn | Control frame đi qua batcher giữ quá lâu | Flush tại ranh giới chuyển trạng thái close |
| Timer rất nhiều | Một timer cho từng message/Channel | Một timer cho mỗi batch/Channel; thử event-driven consolidation |
| Latency vẫn cao dù `TCP_NODELAY=true` | Ứng dụng chưa flush hoặc EventLoop đang nghẽn | Kiểm tra pipeline, timer, backpressure và EventLoop |
| Test outbound nhận null | Dữ liệu mới write chưa flush | Gọi `flush` trong test khi muốn quan sát output |

## 13. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra logic batching mà không cần mở socket thật, đặc biệt là **sự khác biệt giữa `write` và `flush`**. Với code có timer và ngưỡng, cần kiểm thử điều kiện trigger cùng lifecycle.

### 13.1. Test cơ bản: chưa flush thì chưa có outbound message

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel ch = new EmbeddedChannel();

try {
    // Ghi vào pipeline nhưng chưa flush:
    ByteBuf one = Unpooled.wrappedBuffer(new byte[] {1, 2});
    ByteBuf two = Unpooled.wrappedBuffer(new byte[] {3, 4});

    ch.pipeline().write(one);
    ch.pipeline().write(two);

    assert ch.readOutbound() == null;

    ch.pipeline().flush();

    ByteBuf out1 = ch.readOutbound();
    ByteBuf out2 = ch.readOutbound();
    try {
        assert out1.readableBytes() == 2;
        assert out2.readableBytes() == 2;
    } finally {
        out1.release();
        out2.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

Kiểm thử trên minh họa rằng `EmbeddedChannel` không đưa các write ra hàng đợi outbound để quan sát trước khi flush. Trong dự án dùng JUnit, nên thay Java `assert` bằng assertion của test framework để không phụ thuộc cờ `-ea` của JVM.

### 13.2. Test chính sách batcher

Với helper `TimedWriteBatcher` ở mục 7, cần xác minh các trường hợp:

1. **Nhỏ hơn cả ngưỡng:** một message không xuất outbound ngay; sau deadline, flush và quan sát được.
2. **Đạt count:** nhiều message nhỏ làm tới `MAX_MESSAGES_PER_BATCH`; flush trước deadline.
3. **Đạt byte:** ít message lớn đẩy tổng byte tới `MAX_BYTES_PER_BATCH`; flush ngay.
4. **Kết nối unwritable:** `offer` từ chối message mới; caller vẫn sở hữu buffer và phải release.
5. **Chuyển unwritable sau write:** batcher phát flush để dữ liệu đang giữ có cơ hội ra transport.
6. **Timer cũ bị hủy:** flush do count/byte xong không tạo thêm hành vi sai khi timer cũ tới hạn.
7. **Đóng Channel:** không có timer làm phát dữ liệu sau khi Channel đã đóng; các write future hoàn tất/thất bại đúng cách.
8. **Sai EventLoop:** helper từ chối đường gọi phá vỡ quy tắc tuần tự hóa.
9. **Ownership:** không double-release và không leak buffer sau rejected/accepted messages.
10. **Traffic thưa:** message đầu tiên không bị treo vô hạn chỉ vì chưa đủ count/byte.

Với test theo thời gian, dùng khả năng điều khiển scheduled tasks của `EmbeddedChannel` phù hợp với phiên bản Netty hoặc fake clock/test scheduler. Khi cần kiểm tra delay thực tế tới kernel/peer, phải dùng kiểm thử tích hợp TCP thật.

### 13.3. Integration test và benchmark

Một bài benchmark có ý nghĩa cần chạy các chế độ trên **cùng workload**:

| Chính sách | Tập trung đo |
|---|---|
| `writeAndFlush` từng message | Latency thấp khi lưu lượng thưa, CPU khi burst |
| Batch count=32, deadline=2 ms | Throughput, p50/p95/p99 latency, số flush |
| Batch byte=64 KiB, deadline=2 ms | Hiệu quả với message kích thước không đồng đều |
| `FlushConsolidationHandler` | Tác động khi một read loop phát nhiều response |
| Không kiểm soát pending | Chứng minh rủi ro queue/memory khi peer chậm — chỉ trong môi trường test giới hạn tải |

Đo trên peer nhanh **và** peer đọc chậm, nhiều Channel đồng thời, cả TCP thường lẫn TLS nếu ứng dụng cần. Thu thập: throughput (msg/s, byte/s), p50/p95/p99 latency, CPU, GC, direct memory, số lần flush, pending bytes, thời gian unwritable, số lỗi write, queue bytes và thời gian hoàn tất future.

Tách rõ latency từ khi **ứng dụng tạo message tới khi gọi flush**, latency write future và latency ACK thực tế phía peer. Ba đại lượng này trả lời các câu hỏi khác nhau.

## 14. Bài tập thiết kế

**Tình huống:** server Netty nhận telemetry từ 4.000 cảm biến, xử lý rồi đẩy sự kiện tổng hợp tới 2.000 dashboard qua TCP hoặc WebSocket. Mỗi dashboard thường nhận 5–10 message/s, nhưng khi hệ thống có sự kiện lớn có thể nhận 500 message/s. Một số dashboard sử dụng mạng di động chậm. Đội phát triển muốn giảm CPU do `writeAndFlush` quá thường xuyên mà không để p99 latency của thông báo quan trọng tăng quá nhiều.

Yêu cầu:

1. Thiết kế chính sách flush hybrid theo **count + byte + deadline**; giải thích vì sao phải có deadline khi traffic thấp.
2. Chọn các ranh giới khi cần flush sớm cho thông điệp quan trọng, WebSocket Ping/Pong/Close hoặc graceful shutdown.
3. Sử dụng `WriteBufferWaterMark` và `channelWritabilityChanged` để ngừng producer cho dashboard chậm; nêu cách xử lý queue riêng khi đầy.
4. Chứng minh ownership của `ByteBuf` khi message được nhận, bị từ chối hoặc đã chuyển sang outbound pipeline.
5. So sánh việc dùng helper `TimedWriteBatcher` với `FlushConsolidationHandler` theo đặc điểm source traffic.
6. Thiết kế test `EmbeddedChannel` cho `write` chưa flush, count/byte threshold, deadline, Channel close.
7. Xây dựng benchmark có p99 latency, throughput, flush frequency, direct memory và số Channel unwritable.
8. Giải thích vì sao không dùng `TCP_NODELAY` như một sự thay thế cho `flush`, và vì sao một lần flush không đồng nghĩa một TCP packet.

**Tiêu chí đạt:** không giữ message vô hạn; có giới hạn số message và byte; biết dừng khi Channel unwritable; không blocking EventLoop; xử lý đúng future và ownership; không lấy hiệu năng throughput làm lý do bỏ qua tail latency hoặc tài nguyên của client chậm.

## 15. Tổng kết

- `write(msg)` đưa dữ liệu vào outbound pipeline; `flush()` yêu cầu đưa các write chưa flush xuống transport; `writeAndFlush(msg)` kết hợp hai bước.
- **Nhiều write + một flush** có thể giảm overhead, nhưng batch quá lớn hoặc không có deadline làm tăng latency và memory pressure.
- Chọn **count + byte + thời hạn + tín hiệu khẩn** là một chính sách cân bằng cho nhiều workload.
- `isWritable()`/`WriteBufferWaterMark` phát tín hiệu backpressure; flush không tự chữa được nghẽn mạng và không giới hạn queue thay ứng dụng.
- Giữ mỗi bộ đếm và timer batching trên **EventLoop của Channel**, tránh chờ đồng bộ và queue/task không giới hạn.
- Gọi `write`/`flush` đúng vị trí trong pipeline để không bỏ qua encoder hoặc `SslHandler`.
- `FlushConsolidationHandler` có thể hợp nhất flush từ các caller, nhưng vẫn cần chính sách overload, ownership `ByteBuf` và đo tail latency.
- Kiểm thử cả bằng `EmbeddedChannel` lẫn tải TCP/TLS thật; `write future` không phải acknowledgment từ peer.

### Tài liệu tham khảo

- [Netty 4.1 API — ChannelOutboundInvoker](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundInvoker.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — FlushConsolidationHandler](https://netty.io/4.1/api/io/netty/handler/flush/FlushConsolidationHandler.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
