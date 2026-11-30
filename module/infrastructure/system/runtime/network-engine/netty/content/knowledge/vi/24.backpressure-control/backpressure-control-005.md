# Tính không writable không tự động ngăn ứng dụng tiếp tục write

> **Chương:** Kiểm soát tải  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Java Netty 4.1.x, TCP Channel, EventLoop, outbound write buffer, watermarks, ByteBuf và backpressure giữa nguồn dữ liệu với kết nối mạng.

**Một Channel không writable vẫn có thể được ứng dụng gọi write(...) hoặc writeAndFlush(...).** Trong Netty, **Channel.isWritable() == false** chủ yếu là **tín hiệu áp lực lên outbound buffer**, không phải công tắc tự động cấm mọi lời gọi write. Nếu producer cứ tiếp tục tạo ByteBuf và ghi bất chấp tín hiệu, dữ liệu có thể tiếp tục dồn vào hàng đợi, tăng direct/heap memory, gây độ trễ lớn, timeout hoặc OOM.

Bài học này trực tiếp phục vụ module **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server bất đồng bộ với EventLoop, Channel, pipeline handler, codec và TCP/UDP; quản lý ByteBuf/reference counting, backpressure, TLS và kiểm thử EmbeddedChannel mà không chặn EventLoop. Trọng tâm không chỉ là cách đọc một boolean, mà là **biến tín hiệu writability thành chính sách điều tiết nguồn sinh dữ liệu có giới hạn và có cơ chế cleanup**.

**Sau bài học, bạn có thể:**

1. Giải thích **isWritable()** báo điều gì và **không** đảm bảo điều gì.
2. Phân biệt **write**, **flush**, write Future và tín hiệu writable/unwritable.
3. Cấu hình **WriteBufferWaterMark(low, high)** và hiểu hysteresis.
4. Dùng **channelWritabilityChanged** để **pause/resume producer** thay vì đợi Netty tự dừng producer.
5. Dùng demand-driven producer hoặc bounded queue, không tích lũy ByteBuf vô hạn.
6. Tách backpressure inbound, outbound, EventLoop, executor, TLS và network transport.
7. Kiểm thử bằng EmbeddedChannel rằng **unwritable không đồng nghĩa reject write**, và kiểm tra reclaim/ByteBuf ownership.
8. Thiết kế metrics, failure policy và test slow consumer để phát hiện backlog tăng trước khi hết bộ nhớ.

## 1. Hiểu đúng Channel.isWritable()

Theo contract của Netty, **Channel.isWritable()** cho biết **trạng thái sẵn sàng ghi do Channel và outbound buffering quản lý**. Khi các byte pending vượt ngưỡng cao, Channel được báo **unwritable**. Sau khi backlog giảm dưới ngưỡng thấp, nó có thể được báo **writable** trở lại.

Điều đó **không có nghĩa**:

- API **channel.write(...)** hoặc **ctx.writeAndFlush(...)** sẽ luôn ném exception hoặc từ chối ngay nếu **isWritable()** là false.
- Kernel socket buffer đã được xả sạch khi **isWritable()** là true.
- Peer đã nhận, đọc, parse hoặc xử lý dữ liệu khi ChannelFuture thành công.
- Mọi queue của ứng dụng (executor queue, pending RPC map, cache, hàng đợi message) đều được Netty tính vào watermarks.
- Tất cả các Channel khác hoặc toàn process còn đủ bộ nhớ.
- Một Channel đóng/kết nối lỗi sẽ tự hồi phục nhờ **isWritable()**.

**Bất biến quan trọng:** **isWritable()** là tín hiệu **phối hợp backpressure**, còn ứng dụng chịu trách nhiệm **ngừng lấy/tạo thêm dữ liệu** hoặc từ chối/bỏ dữ liệu theo chính sách. Netty không thể tự dừng một database cursor, file reader, reactive source, timer hoặc vòng lặp while ở ứng dụng.

### Ví dụ gây sự cố

~~~java
// SAI: không có giới hạn source, mỗi lần gọi tạo thêm ByteBuf.
while (hasMoreData()) {
    ByteBuf payload = encodeNext();
    ctx.writeAndFlush(payload);
}
~~~

Nếu remote peer đọc chậm, mỗi lần writeAndFlush có thể đưa thêm bytes vào các buffer/queue mà Netty phải quản lý. Câu lệnh trả về ChannelFuture **không phải phép chờ peer consume**. Vòng lặp trên còn có thể **chiếm EventLoop quá lâu**, khiến chính quá trình flush, timeout và writability events bị trì hoãn.

### Mô hình đúng về trách nhiệm

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu: file, DB, timer, subscription"] --> B{"Ứng dụng có demand / quota?"}
    B -- "Không" --> P["Dừng đọc, giữ nguồn ở trạng thái pause hoặc reject"]
    B -- "Có" --> C["Encode message / ByteBuf"]
    C --> D["Channel.write / flush"]
    D --> E["Netty outbound pending bytes"]
    E --> F["OS socket / TLS / remote peer"]
    E --> G{"Watermark exceeded?"}
    G -- "Có" --> H["isWritable=false + writabilityChanged"]
    H --> P
    G -- "Backlog giảm" --> I["isWritable=true + writabilityChanged"]
    I --> B
~~~

Một **bounded queue** là hàng rào dự phòng, không phải lời giải duy nhất. Nếu queue đầy và producer vẫn tạo dữ liệu, ứng dụng phải **reject, drop theo policy hoặc backpressure ngược về upstream**.

## 2. Phân biệt write, flush và send completion

Với Netty:

| Thao tác | Ý nghĩa | Điều không nên suy diễn |
| --- | --- | --- |
| **ctx.write(msg)** | Đưa thông điệp outbound vào pipeline / outbound buffer; chưa bắt buộc flush | Chưa chắc bytes đã ra socket |
| **ctx.flush()** | Yêu cầu flush các write đang pending | Không đồng nghĩa remote đã xử lý |
| **ctx.writeAndFlush(msg)** | Write và flush trong một lời gọi | Không tự giới hạn tốc độ sinh message |
| **ChannelFuture** thành công | Write operation hoàn tất theo contract Netty/transport | Không phải ACK nghiệp vụ, không phải commit |
| **ChannelFuture** thất bại | Write không hoàn tất, cần cleanup/fail caller | Không có nghĩa nên retry vô hạn |
| **channel.isWritable()** | Tín hiệu về khả năng ghi và watermark | Không tự từ chối write mới |
| **channelWritabilityChanged** | Event khi trạng thái writability đổi | Không tự pause producer |

Ví dụ:

~~~java
ChannelFuture f = ctx.writeAndFlush(message);
f.addListener(future -> {
    if (!future.isSuccess()) {
        // Fail pending request / metric, cleanup và đóng nếu cần.
        ctx.close();
    }
});
~~~

Không gọi **f.sync()** ngay trong callback của EventLoop. Netty cần EventLoop tiếp tục chạy để xử lý write, flush, I/O events và completion. Khi cần giới hạn in-flight bytes/operations, dùng Future listener và quota thay vì chặn thread.

### Write Future không phải xác nhận nhận được dữ liệu

Ví dụ TCP write thành công vẫn không chứng minh **server ứng dụng phía bên kia đã xử lý request**. Nếu ứng dụng cần đảm bảo delivery, hãy định nghĩa **ACK theo protocol** (với requestId, timeout, duplicate policy) và tách riêng khỏi Future của Channel.writeAndFlush.

## 3. WriteBufferWaterMark là gì?

Netty có **WriteBufferWaterMark** với hai mức:

- **High watermark:** khi outbound pending bytes vượt ngưỡng này, Channel có thể chuyển thành **unwritable**.
- **Low watermark:** khi backlog giảm xuống dưới ngưỡng thấp, Channel có thể trở lại **writable**.

~~~text
Pending outbound bytes
      ^
high  |----------------------  isWritable có thể chuyển false
      |  UNWRITABLE ZONE
      |
low   |----------------------  isWritable có thể chuyển true
      |  WRITABLE ZONE
      +--------------------------------------------------> time
~~~

**Hysteresis** giữa high và low giúp trạng thái không nhấp nháy liên tục khi pending bytes dao động quanh một ngưỡng. Điều kiện biên chính xác và cách tính pending bytes phụ thuộc code Netty/version, vì vậy hãy kiểm thử theo phiên bản thực tế thay vì hard-code kỳ vọng ở đúng một byte biên.

### Cấu hình ví dụ

~~~java
import io.netty.channel.WriteBufferWaterMark;

channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(
        32 * 1024, // low watermark = 32 KiB
        64 * 1024  // high watermark = 64 KiB
    )
);
~~~

Đặt **low <= high**, và chọn ngưỡng dựa trên kích thước message, throughput, RTT, TLS/codec overhead và concurrency. Ví dụ 32/64 KiB chỉ để minh họa, **không phải cấu hình tối ưu cho mọi ứng dụng**.

### High/low watermark không phải memory cap cứng

Nếu một write mới rất lớn vượt thẳng qua high watermark, Netty có thể ghi nhận backlog lớn trước khi **isWritable()** thành false. Ứng dụng cũng có thể tiếp tục gọi write sau đó. Do đó:

**Pending bytes > high watermark vẫn có thể tiếp tục tăng** nếu producer không dừng. Watermark chủ yếu **thông báo áp lực**, không cắt gói và không bảo đảm upper bound.

### Tại sao totalPendingWriteBytes không bằng mọi byte trong process?

Số liệu pending bytes mà Channel dùng cho writability phản ánh các outbound messages/estimated sizes theo accounting nội bộ; nó không nhất thiết bao gồm:
- ByteBuf/objects còn nằm trong queue do ứng dụng tự tạo.
- Task encode chưa được chạy trong worker pool.
- Payload đang được giữ bởi HTTP/WebSocket aggregator.
- TLS buffers/native memory ngoài accounting của outbound queue.
- TCP receive buffer phía remote.
- Những dữ liệu chưa được đọc khỏi file, database hoặc message broker.

Đừng ước lượng tổng footprint của process chỉ từ **bytesBeforeWritable()**.

## 4. Tại sao isWritable=false vẫn có thể write?

Hãy xem một kịch bản TCP server push dữ liệu liên tục trong khi client đọc chậm:

~~~text
Time      App action                   Outbound state
 t0       write(A), write(B)           pending dưới low
 t1       write(C), write(D)           backlog vượt high
 t2       isWritable() = false         báo producer nên dừng
 t3       app vẫn gọi write(E)         E vẫn có thể được enqueue
 t4       app vẫn gọi write(F)         backlog tiếp tục tăng
 t5       app tiếp tục vòng lặp        memory pressure/latency
~~~

Netty quản lý việc khi nào có thể flush đến transport. Nó **không biết** nguồn dữ liệu của bạn có thể dừng hay cần drop một số telemetry packets. Vì vậy, **Channel.isWritable()** không được thiết kế như một cơ chế chặn thread hoặc exception mặc định cho mọi lần write.

### Những điều có thể xảy ra khi vẫn write

- Write được accept vào hàng đợi pending và chỉ hoàn thành sau.
- Future chưa hoàn thành trong lúc bytes vẫn chờ flush/transport.
- Future thất bại do connection đóng hoặc lỗi encoder/transport.
- Channel trở lại writable sau khi backlog giảm.
- Nếu write quá nhiều, queue và memory vẫn tăng bất chấp watermark.

**Không đoán rằng mỗi write khi isWritable=false chắc chắn thành công.** Trạng thái Channel, handler lỗi và transport vẫn có thể làm Future thất bại. Điểm cốt lõi: **không có điều kiện mặc định bắt buộc từ chối chỉ vì false**.

## 5. Writability event: tín hiệu để ngừng và tiếp tục nguồn

Một inbound handler có thể lắng nghe **channelWritabilityChanged**:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;

public final class WritabilityObserver extends ChannelDuplexHandler {
    @Override
    public void channelWritabilityChanged(
            ChannelHandlerContext ctx) throws Exception {

        boolean writable = ctx.channel().isWritable();

        if (writable) {
            // Nguồn được phép xem xét resume, tùy quota khác.
        } else {
            // Ngừng request thêm dữ liệu từ upstream.
        }

        // Đừng nuốt event; những handler khác có thể cần nhận nó.
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

Đây chỉ là **observer**, không tạo backpressure thực sự. Nếu không gọi API pause/resume của nguồn dữ liệu thì producer vẫn tiếp tục viết.

### Cần làm gì trong nhánh unwritable?

1. **Không request thêm** phần tử từ reactive source hoặc broker.
2. **Không mở đọc chunk tiếp theo** từ file/disk khi pipeline đã backlog.
3. **Không tạo trước** ByteBuf/JSON/protobuf vô hạn để đưa vào một queue khác.
4. Đặt paused=true hoặc state machine tương tự cho nguồn.
5. Nếu source không thể pause, áp dụng **bounded queue + drop/reject/coalesce policy**.
6. Đo thời gian paused và backlog để nhận biết downstream chậm.

### Cần làm gì khi trở lại writable?

1. Kiểm tra Channel vẫn active, chưa shutdown/cancel.
2. Kiểm tra thêm giới hạn in-flight requests/bytes và worker capacity.
3. Resume **có giới hạn**, tránh một burst viết lại lập tức vượt high watermark.
4. Tôn trọng thứ tự message và điều kiện giao thức.
5. Cập nhật metrics và xử lý pending timers.

## 6. Hysteresis và bytesBeforeWritable / bytesBeforeUnwritable

Một số API hữu ích trên Channel:

~~~java
boolean writable = channel.isWritable();

long beforeUnwritable = channel.bytesBeforeUnwritable();
long beforeWritable = channel.bytesBeforeWritable();
~~~

- Khi đang writable, **bytesBeforeUnwritable()** có thể giúp **ước lượng** số byte còn có thể enqueue trước khi chạm ngưỡng.
- Khi đang unwritable, **bytesBeforeWritable()** có thể cho thấy backlog cần giảm để Channel trở lại writable.
- Các phương thức này phản ánh trạng thái **tại thời điểm đọc**, không phải reservation, không phải đồng bộ với nguồn ngoài EventLoop.
- Một số cơ chế Netty có thể đặt **user-defined writability flags**; vì vậy trạng thái false không phải lúc nào cũng được giải thích chỉ bằng số byte tại high watermark. Tìm nguyên nhân trong các handler/transport thực tế.

**Đừng dùng giá trị đó như cam kết tuyệt đối** rằng một write N byte chắc chắn không đổi trạng thái. Netty accounting có per-message overhead, encoder có thể đổi số bytes, và những thao tác write khác vẫn đang tiến triển.

~~~java
if (channel.isWritable()) {
    // Đây là tín hiệu tốt để xem xét viết,
    // NHƯNG vẫn phải giới hạn producer in-flight và message size.
    channel.writeAndFlush(nextMessage);
}
~~~

Điều kiện kiểm tra đơn lẻ trên chỉ **giảm áp lực**, không tạo bảo đảm an toàn bộ nhớ nếu producer đã tạo sẵn nhiều message hoặc nguồn khác vẫn ghi song song.

## 7. Backpressure phải truyền ngược đến nguồn sinh dữ liệu

Một thiết kế hiệu quả không chỉ “thấy false thì skip write”; nó phải **thay đổi lượng dữ liệu được sản xuất**.

~~~mermaid
sequenceDiagram
    participant S as Source / Producer
    participant A as App Handler
    participant C as Netty Channel
    participant R as Slow Receiver
    S->>A: Emit chunks
    A->>C: writeAndFlush(batch)
    C->>R: Socket writes
    R-->>C: Reads slowly
    C-->>A: channelWritabilityChanged(false)
    A-->>S: PAUSE / stop requesting more
    Note over S,A: No unbounded prefetch
    R-->>C: Receiver reads; backlog drains
    C-->>A: channelWritabilityChanged(true)
    A-->>S: REQUEST bounded next chunk/batch
    S->>A: Emit only approved demand
~~~

Nếu nguồn là **Flow.Publisher / Reactive Streams**, downstream phải điều chỉnh số lượng **subscription.request(n)** và quản lý demand/acknowledgment. Nếu nguồn là file, chỉ đọc chunk tiếp theo khi có credit. Nếu nguồn là timer/telemetry, có thể drop/coalesce dữ liệu cũ theo policy. Với RPC quan trọng, thay vì drop, fail backpressure rõ ràng hoặc lưu trữ vào hệ thống bền vững có giới hạn.

**Đừng coi ctx.channel().config().setAutoRead(false) là giải pháp outbound phổ quát.** AUTO_READ chủ yếu điều khiển Netty có chủ động đọc dữ liệu **inbound** từ transport hay không, không tự dừng file reader hoặc event source đang gọi writeAndFlush.

## 8. Mẫu an toàn: producer hữu hạn, tối đa một write in-flight

Mẫu đầu tiên **không tạo một đống ByteBuf từ trước**. Nó chỉ tạo chunk tiếp theo khi:
- Channel còn active.
- Channel đang writable.
- Chưa có write operation của producer này chờ hoàn tất.
- Vẫn còn dữ liệu theo mục tiêu hữu hạn.

Dùng một write in-flight hy sinh một phần throughput để dễ hiểu và dễ chứng minh bound. Khi tối ưu sau này, có thể mở rộng thành **bounded window** gồm nhiều bytes/messages in-flight, nhưng tuyệt đối không xóa giới hạn đó.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.concurrent.RejectedExecutionException;

public final class GatedFiniteSender extends ChannelInboundHandlerAdapter {
    private static final int CHUNK_BYTES = 1024;

    private final int totalChunks;
    private int nextChunk;
    private boolean writeInFlight;
    private boolean stopped;

    public GatedFiniteSender(int totalChunks) {
        if (totalChunks < 0) {
            throw new IllegalArgumentException("Negative chunk count");
        }
        this.totalChunks = totalChunks;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ctx.fireChannelActive();
        pump(ctx);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            pump(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void pump(ChannelHandlerContext ctx) {
        // Instance handler thuộc một EventLoop/Channel, không @Sharable.
        if (stopped || writeInFlight
                || !ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || nextChunk == totalChunks) {
            return;
        }

        // Chỉ allocate khi đã có credit: không prefetch vô hạn.
        ByteBuf message = ctx.alloc().buffer(CHUNK_BYTES);
        message.writeInt(nextChunk);
        message.writeZero(CHUNK_BYTES - Integer.BYTES);

        nextChunk++;
        writeInFlight = true;

        // Khi writeAndFlush nhận message, ownership chuyển cho Netty.
        ctx.writeAndFlush(message).addListener(future -> {
            writeInFlight = false;
            if (!future.isSuccess()) {
                stopped = true;
                ctx.close();
                return;
            }

            // Không gọi pump đệ quy trong listener nếu Future
            // đã hoàn thành đồng bộ (như với EmbeddedChannel).
            if (!stopped && ctx.channel().isActive()
                    && nextChunk != totalChunks) {
                try {
                    ctx.executor().execute(() -> pump(ctx));
                } catch (RejectedExecutionException shuttingDown) {
                    stopped = true;
                    ctx.close();
                }
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopped = true;
        ctx.fireChannelInactive();
    }
}
~~~

### Cách gắn vào pipeline

~~~java
channel.pipeline().addLast("sender", new GatedFiniteSender(100));
~~~

Đây là ví dụ **raw TCP**: mỗi chunk chứa 4 byte số thứ tự rồi 1.020 byte zero. Nó không tự tạo frame length-prefix để bên nhận phân biệt message; ở ứng dụng thực, cần codec và framing phù hợp. Handler được tạo **riêng cho mỗi Channel**, vì các field nextChunk/writeInFlight/stopped là state của kết nối.

**Giải thích vòng đời:**

1. Channel active → gọi pump.
2. Nếu writable và không có write in-flight → cấp phát đúng một ByteBuf 1 KiB.
3. Gọi writeAndFlush và chờ Future qua listener bất đồng bộ.
4. Khi write thành công → lên lịch một lượt pump tiếp theo trên EventLoop.
5. Nếu ở giữa Channel chuyển unwritable → pump không cấp phát chunk; chờ writabilityChanged hoặc write completion.
6. Khi Channel đóng/write thất bại → stopped=true; không tiếp tục sinh dữ liệu.

**Giới hạn của ví dụ:** Mỗi thời điểm chỉ có một write operation đang pending theo producer này; các handler khác trên cùng Channel vẫn có thể write và làm Channel unwritable. Một write thành công không phải ACK nghiệp vụ. Để gửi nhiều message hiệu quả, mở rộng window với giới hạn **bytes và số Future in-flight**, không chỉ dựa vào Channel.isWritable.

### Vì sao không chạy while liên tục?

Nếu chỉ viết vòng while cho đến khi Channel thành false, EventLoop có thể bị chiếm lâu khi transport flush nhanh; trong trường hợp Netty không tạo đủ backlog để vượt high watermark, vòng lặp có thể tạo lượng công việc lớn trước khi xử lý những sự kiện khác. Mẫu dùng callback và EventLoop task để **nhường lượt chạy**, bảo vệ độ công bằng giữa Channel.

## 9. Khi upstream có demand: request theo credit, không prefetch vô hạn

Giả sử nguồn dữ liệu là một publisher hoặc event stream có khả năng nhận **request(n)**. Để producer thực sự dừng:
- Chỉ yêu cầu phần tử mới khi còn writable **và** còn credit nội bộ.
- Không gọi request(Long.MAX_VALUE) nếu không có giới hạn memory.
- Khi nguồn gửi một item, trừ credit; encode và write.
- Khi Future hoàn tất hoặc Channel writable trở lại, cấp thêm credit **có giới hạn**.
- Khi source hoàn tất/error/cancel, hủy pending credits và cleanup.

Sơ đồ logic:

~~~text
Producer demand window: tối đa 4 message / 32 KiB
    |
    +-- Channel writable, inFlight < window: request thêm ≤ 1 item
    +-- Channel unwritable: request thêm = 0
    +-- Source gửi item: debit credit, write
    +-- Write Future success: release inFlight credit
    +-- Write Future failure: fail/cancel/close
    +-- Channel closed: subscription.cancel(), release outstanding
~~~

**Quan trọng với Reactive Streams:** Một request(n) đã gửi không thể đơn giản rút lại; nguồn có thể còn phát số item được cấp phép trước khi Channel đổi writable=false. Vì vậy cần **bounded outstanding demand** và một vùng đệm dự phòng hữu hạn.

### Không nhầm source request với Network write Future

Nếu một publisher gửi một object 5 MiB nhưng quota còn 32 KiB, việc request(1) vẫn vượt ngân sách byte. Credit đếm số message chỉ an toàn khi **có giới hạn max message bytes**. Với payload biến thiên, dùng credit theo **byte budget** hoặc giới hạn item size trước khi nhận.

Đối với Kafka, DB cursor, file reader hoặc RPC stream, semantics của pause/resume và replay khác nhau. Nếu nguồn không thể pause trong thời gian cần thiết, phải quyết định rõ: **bounded buffer, trả lỗi backpressure, drop/coalesce, hoặc chuyển sang storage bền vững**. Không im lặng tăng heap queue.

## 10. Khi nguồn không pause được: bounded application outbox

Một số nguồn như callback từ SDK, telemetry burst hoặc thread pool khác vẫn có thể tạo message trong lúc Channel unwritable. Khi đó, có thể dùng một **bounded outbox** với giới hạn tổng ByteBuf bytes và số item.

Lưu ý: queue này **không nằm trong accounting của ChannelOutboundBuffer** khi message chưa được chuyển qua ctx.write. Vì vậy, Channel.isWritable có thể vẫn true trong lúc application queue đang đầy.

### Nguyên tắc ownership

Một phương thức **offer** nên có contract rõ:
- Khi trả true, **outbox nhận ownership** của ByteBuf.
- Khi trả false, chính outbox **release message** đã bị từ chối; caller không được release lần hai.
- Mọi message còn nằm trong queue phải được release khi Channel inactive hoặc handler removed.
- Sau khi outbox gọi ctx.write(message), ownership đã được **chuyển sang Netty**; không release lại khi Future hoàn tất.
- Callers ngoài EventLoop phải gửi yêu cầu qua executor của Channel theo cách có **giới hạn nhiệm vụ đang chờ**, nếu không queue task cross-thread lại có thể vô hạn.

### Mã Netty: outbox giới hạn bytes và số item

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedOutbox extends ChannelDuplexHandler {
    private static final int MAX_ITEMS = 64;
    private static final int MAX_QUEUE_BYTES = 64 * 1024;
    private static final int MAX_DRAIN_BATCH = 16;

    private final ArrayDeque<ByteBuf> queue = new ArrayDeque<>();
    private long queuedBytes;
    private boolean draining;
    private boolean scheduled;
    private boolean closed;

    // Chỉ gọi trong EventLoop, sau khi handler được add vào Channel.
    // Trả true nếu đã nhận ownership. Khi false, outbox release buf.
    public boolean offer(ChannelHandlerContext ctx, ByteBuf buf) {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException("EventLoop only");
        }

        int size = buf.readableBytes();
        if (closed || !ctx.channel().isActive()
                || queue.size() >= MAX_ITEMS
                || size > MAX_QUEUE_BYTES
                || queuedBytes > MAX_QUEUE_BYTES - size) {
            ReferenceCountUtil.release(buf);
            return false;
        }

        queue.addLast(buf);
        queuedBytes += size;
        drain(ctx);
        return true;
    }

    private void drain(ChannelHandlerContext ctx) {
        if (draining || closed || !ctx.channel().isActive()) {
            return;
        }
        draining = true;
        int sent = 0;
        try {
            while (sent < MAX_DRAIN_BATCH && !queue.isEmpty()
                    && ctx.channel().isWritable()
                    && ctx.channel().isActive()) {
                ByteBuf next = queue.removeFirst();
                queuedBytes -= next.readableBytes();

                // Netty sở hữu next kể từ lúc được chuyển cho ctx.write.
                ctx.write(next).addListener(future -> {
                    if (!future.isSuccess()) {
                        ctx.close();
                    }
                });
                sent++;
            }
            if (sent > 0) {
                ctx.flush();
            }
        } finally {
            draining = false;
        }

        // Nếu đợt này dừng vì batch cap nhưng Channel vẫn writable,
        // nhường EventLoop rồi drain tiếp, không spin trong một callback.
        if (!queue.isEmpty() && ctx.channel().isWritable()) {
            scheduleDrain(ctx);
        }
    }

    private void scheduleDrain(ChannelHandlerContext ctx) {
        if (scheduled || closed) {
            return;
        }
        scheduled = true;
        try {
            ctx.executor().execute(() -> {
                scheduled = false;
                drain(ctx);
            });
        } catch (RejectedExecutionException stopping) {
            scheduled = false;
            closeAndRelease(ctx);
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        releaseQueued();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        releaseQueued();
    }

    private void closeAndRelease(ChannelHandlerContext ctx) {
        releaseQueued();
        if (ctx.channel().isActive()) {
            ctx.close();
        }
    }

    private void releaseQueued() {
        closed = true;
        ByteBuf value;
        while ((value = queue.pollFirst()) != null) {
            ReferenceCountUtil.release(value);
        }
        queuedBytes = 0;
    }
}
~~~

**Phạm vi:** Mẫu chỉ minh họa outbound queue chứa **ByteBuf**, được thao tác trên **một EventLoop**. Nó không thay thế admission control trước khi encode, cũng không giới hạn các task đang chờ ở EventLoop từ nhiều thread khác. Các caller ngoài EventLoop không được gọi offer trực tiếp; phải dùng cầu nối có bounded pending tasks/bytes hoặc áp dụng backpressure tại nguồn.

Mẫu nhận và release luôn message bị reject như một lựa chọn API; với message nghiệp vụ quan trọng, tốt hơn là **không tạo ByteBuf trước khi còn slot**, hoặc trả lỗi backpressure cho upstream mà không mất dữ liệu. Phải định nghĩa semantics reject/cancel cho bên gửi.

### Chú ý drain và writabilityChanged

Nếu queue không còn dữ liệu để drain thì không cần wake. Nếu Channel unwritable, outbox giữ lại **tối đa 64 item / 64 KiB** và chờ sự kiện writable. Nếu Channel writable nhưng batch cap dừng ở 16, nó lên lịch tiếp một task EventLoop thay vì viết hàng nghìn item trong một lượt.

**Không hứa thứ tự giữa nhiều producer ngoài EventLoop nếu không có cơ chế serialize riêng.** Thứ tự đưa item vào queue là thứ tự thực tế mà EventLoop nhận được, không nhất thiết bằng timestamp phát sinh ở thread khác.

## 11. Inbound AUTO_READ khác outbound backpressure

Cấu hình Netty thường có **ChannelConfig.setAutoRead(false)**. Đây là cơ chế điều tiết inbound:
- Khi autoRead=false, Netty có thể ngừng chủ động đọc dữ liệu mới từ socket theo transport.
- Nó **không** tự dừng một app producer đang phát outbound writes.
- Nó **không** hủy những ByteBuf đã được ứng dụng hoặc codec giữ trong memory.
- Nó không thay thế hạn mức frame/message hoặc slow client deadline.

Ví dụ:

~~~java
if (!ctx.channel().isWritable()) {
    // Chỉ dùng nếu ứng dụng thực sự muốn giảm cả inbound load.
    ctx.channel().config().setAutoRead(false);
}

// Khi các điều kiện về queue/quota cho phép đọc tiếp:
if (ctx.channel().isActive() && canResumeInbound()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

**canResumeInbound() là policy của ứng dụng**, không phải phương thức có sẵn của Netty. Với HTTP request đang nhận hoặc một protocol cần Ping/Pong/ACK để tiến triển, pause inbound quá lâu có thể gây deadlock logic hoặc timeout. Backpressure phải được thiết kế theo giao thức, không chỉ bật/tắt AUTO_READ mỗi khi output bị chậm.

## 12. Write batching và flush policy để giảm overhead

Gọi writeAndFlush cho từng thông điệp nhỏ có thể tạo thêm overhead syscall, TLS record/flush và context processing. Nếu có batch nhỏ hợp lệ:
1. Gọi **ctx.write(msg)** cho một số message.
2. Gọi **ctx.flush()** một lần ở cuối batch.
3. Không tạo batch vô hạn; giới hạn số message và tổng byte.
4. Nếu Channel chuyển unwritable giữa batch, dừng lấy thêm nguồn, flush những message đã nhận.
5. Đặt flush deadline để không giữ message chờ mãi khi batch ít traffic.

~~~java
int sent = 0;
while (sent < MAX_BATCH && channel.isWritable() && hasNext()) {
    ByteBuf next = encodeNextBounded();
    ctx.write(next);
    sent++;
}
if (sent > 0) {
    ctx.flush();
}
~~~

Ví dụ trên chỉ hợp lý khi **hasNext()** và **encodeNextBounded()** không chặn EventLoop, giới hạn kích thước từng message, và source không prefetch vô hạn. Với write futures, nên lấy/ghép completion theo policy nếu cần phản hồi caller thay vì chỉ flush.

**Đừng dùng flush batching để che một hàng đợi vô hạn.** Giảm syscall không giải quyết memory growth khi remote đọc chậm. Flush đều đặn nhưng producer không dừng vẫn có thể overload.

## 13. EmbeddedChannel: chứng minh unwritable vẫn có thể write

Điểm quan trọng nhất cần **test trực tiếp**: khi Channel chuyển sang false, một lời gọi write khác vẫn có thể enqueue message. Không nên chỉ dựa vào mô tả khái niệm.

Với **EmbeddedChannel**, dùng **channel.write(message)** mà **chưa flush** để tạo các outbound entries chưa hoàn tất. Nếu dùng ngay **writeOutbound(...)** hoặc writeAndFlush trong test, EmbeddedChannel có thể xả ngay sang outbound test queue, khiến backlog biến mất quá nhanh để quan sát high watermark.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class UnwritableStillAcceptsWriteTest {

    private static ByteBuf payload() {
        return Unpooled.buffer(128).writeZero(128);
    }

    @Test
    void writeAfterUnwritableIsNotAutomaticallyRejected() {
        AtomicInteger becameUnwritable = new AtomicInteger();
        AtomicInteger becameWritable = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelWritabilityChanged(
                        ChannelHandlerContext ctx) {
                    if (ctx.channel().isWritable()) {
                        becameWritable.incrementAndGet();
                    } else {
                        becameUnwritable.incrementAndGet();
                    }
                    ctx.fireChannelWritabilityChanged();
                }
            });

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(128, 256));

        try {
            int writtenBeforeFalse = 0;
            while (channel.isWritable() && writtenBeforeFalse < 32) {
                // write KHÔNG flush; ChannelOutboundBuffer tăng backlog.
                channel.write(payload());
                writtenBeforeFalse++;
            }

            assertFalse(channel.isWritable(),
                "Pending writes should pass high watermark");
            assertTrue(writtenBeforeFalse > 0);
            assertTrue(becameUnwritable.get() >= 1);

            // Đây chính là hành vi trọng tâm bài học:
            // write vẫn được gọi và thông điệp chưa bị auto-reject.
            ChannelFuture extra = channel.write(payload());
            assertFalse(extra.isDone(),
                "Unflushed write remains pending");

            // Flush cả những message đã tạo trước khi false và extra.
            channel.flush();
            assertTrue(extra.isSuccess());
            assertTrue(channel.isWritable());
            assertTrue(becameWritable.get() >= 1);

            int outboundCount = 0;
            ByteBuf next;
            while ((next = channel.readOutbound()) != null) {
                try {
                    assertEquals(128, next.readableBytes());
                    outboundCount++;
                } finally {
                    next.release();
                }
            }
            assertEquals(writtenBeforeFalse + 1, outboundCount);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Vì sao không hard-code đúng số lần write để chuyển false?

Netty có thể cộng cả per-message overhead và dùng **MessageSizeEstimator**; số message cần thiết để vượt high watermark có thể phụ thuộc phiên bản hoặc loại message. Test chỉ yêu cầu trạng thái **cuối cùng false trong số lần thử hữu hạn**, thay vì đoán chính xác pending bytes sau mỗi write.

### Điều test chứng minh và không chứng minh

**Chứng minh:** false không tự gây rejection; pending writes có thể tiếp tục được enqueue; sau flush, backlog giảm và trạng thái có thể trở lại true.

**Chưa chứng minh:** remote peer thật đã nhận các bytes, kernel TCP send buffer đã xả hết, TLS encrypted buffers đã trở lại bình thường hoặc ứng dụng chịu được slow client lâu dài. Các phần đó cần integration/load test với socket thực.

## 14. EmbeddedChannel: writeAndFlush vẫn không phải cơ chế tự throttle

Một thay đổi dễ khiến người đọc hiểu sai là thay write(...) bằng writeAndFlush(...). **Flush không có nghĩa drop hoặc block producer khi unwritable**.

### Thêm test cho trường hợp gọi writeAndFlush khi đang false

~~~java
@Test
void writeAndFlushCanDrainEvenWhenPreviousStateWasUnwritable() {
    EmbeddedChannel channel = new EmbeddedChannel();
    channel.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(128, 256));

    try {
        int before = 0;
        while (channel.isWritable() && before < 32) {
            channel.write(Unpooled.buffer(128).writeZero(128));
            before++;
        }

        assertFalse(channel.isWritable());

        // Không có điều kiện if (channel.isWritable()) tại đây.
        ChannelFuture future = channel.writeAndFlush(
            Unpooled.buffer(128).writeZero(128));

        assertTrue(future.isSuccess());

        int count = 0;
        ByteBuf buf;
        while ((buf = channel.readOutbound()) != null) {
            buf.release();
            count++;
        }
        assertEquals(before + 1, count);
        assertTrue(channel.isWritable());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đoạn test này dùng cùng các imports JUnit/Netty như class ở mục 13; có thể đặt thành method trong cùng class. **EmbeddedChannel xử lý transport giả lập trong memory**, vì thế Future có thể hoàn tất ngay. Trong socket thật, write Future thường phụ thuộc khả năng gửi dữ liệu qua transport và có thể pending hoặc fail.

**Không dùng kết quả test này làm lý do tiếp tục write khi Channel false**. Nó chứng minh behavior API, không chứng minh rằng tiếp tục write là an toàn về memory. Chính sách production thường phải dừng nguồn mới khi false.

## 15. EmbeddedChannel: producer hữu hạn không sinh vô hạn ByteBuf

Với **GatedFiniteSender**, các chunks có kích thước cố định và số lượng xác định trước. Test sau xác minh số chunks được phát đúng và mỗi ByteBuf outbound được release bởi test.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class GatedFiniteSenderTest {

    @Test
    void producesFourSequentialChunksAndStops() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new GatedFiniteSender(4));

        try {
            // Task next-chunk được schedule trên EmbeddedEventLoop.
            channel.runPendingTasks();

            for (int index = 0; index < 4; index++) {
                ByteBuf outbound = channel.readOutbound();
                assertNotNull(outbound);
                try {
                    assertEquals(1024, outbound.readableBytes());
                    assertEquals(index, outbound.readInt());
                } finally {
                    outbound.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Mẫu chỉ có một write pending theo producer: logic **writeInFlight** chặn cấp phát chunk mới cho tới khi Future hoàn tất. Đây là cách dễ chứng minh upper bound per producer trong bài; hiệu năng tối đa có thể thấp nếu latency của transport lớn, khi đó hãy dùng window bytes/messages có giới hạn thay vì một write.

## 16. EmbeddedChannel: bounded outbox reject và release

Test một outbox cần cố ý làm Channel **unwritable trước**, để outbox không thể drain ngay và lộ ra giới hạn nội bộ. Có thể tạo pending ChannelOutboundBuffer entries bằng write chưa flush, sau đó submit 64 ByteBuf 1 KiB vào outbox:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class BoundedOutboxTest {

    @Test
    void rejectsAndReleasesWhenQueueIsFull() {
        BoundedOutbox outbox = new BoundedOutbox();
        EmbeddedChannel channel = new EmbeddedChannel(outbox);

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(128, 256));

        try {
            // Tạo pending writes ở ChannelOutboundBuffer; chưa flush.
            for (int i = 0; i < 32 && channel.isWritable(); i++) {
                channel.write(Unpooled.buffer(128).writeZero(128));
            }
            assertFalse(channel.isWritable());

            ChannelHandlerContext ctx =
                channel.pipeline().context(outbox);
            assertNotNull(ctx);

            List<ByteBuf> accepted = new ArrayList<>();
            for (int i = 0; i < 64; i++) {
                ByteBuf oneKiB =
                    Unpooled.buffer(1024).writeZero(1024);
                assertTrue(outbox.offer(ctx, oneKiB));
                accepted.add(oneKiB);
            }

            ByteBuf rejected = Unpooled.buffer(1).writeByte(1);
            assertFalse(outbox.offer(ctx, rejected));
            assertEquals(0, rejected.refCnt(),
                "Rejected buffer is released by outbox");

            // Kết nối đóng: outbox sở hữu và release 64 queued ByteBuf.
            channel.close();
            for (ByteBuf queued : accepted) {
                assertEquals(0, queued.refCnt());
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này chứng minh **app queue bounded** và việc release khi inactive. Nó không chứng minh hàng đợi từ worker threads đã bounded, vì offer chỉ được phép chạy trong EventLoop và producer chưa có trong test. Khi triển khai cầu nối cross-thread, cần test riêng rằng **task queue, message size và tổng outstanding bytes** cũng không vượt budget.

### Những invariant phải giữ

| Điều kiện | Bất biến |
| --- | --- |
| Outbox nhận message | Quota được ghi nhận đúng một lần |
| Outbox reject | ByteBuf bị release, caller nhận tín hiệu từ chối |
| Outbox drain | Trừ quota app queue, chuyển ownership cho Netty |
| Write Future fail | Fail/finalize request, không release lại buffer đã bàn giao |
| Channel inactive | Release toàn bộ remaining queue |
| Handler removed | Cleanup remaining queue; không để refCnt leak |
| EventLoop shutdown | Scheduled tasks không tiếp tục sinh dữ liệu |
| Nhiều producer | Có bounded bridge vào EventLoop, không chỉ bounded outbox |

## 17. Chỉ kiểm tra isWritable trước mỗi write vẫn chưa đủ

Một cách viết thường thấy:

~~~java
if (ctx.channel().isWritable()) {
    ctx.writeAndFlush(makeNextMessage());
}
~~~

Nó có ích nhưng **chưa phải admission control đầy đủ**, vì:

- Một message đơn lẻ có thể lớn hơn toàn bộ high watermark.
- Vài producer khác có thể viết đồng thời lên cùng Channel.
- Các EventLoop tasks đã được schedule trước đó có thể chứa rất nhiều payload.
- Source có thể đã prefetch hàng nghìn message trước khi false.
- Một callback không được gọi lại nếu bạn chỉ return mà không có **resume path**.
- Nếu producer vẫn giữ data mà không có quota, backlog chỉ **dịch** từ Netty sang heap queue.

Một thiết kế đúng hơn gắn ba điều kiện:

~~~text
Admit new work only if:
  Channel active
  AND Channel writable (or reserved control-message credit)
  AND application in-flight bytes/messages below bound
  AND upstream source can be paused / has bounded prefetch
  AND request/session deadline has not expired
~~~

**Hai mức backpressure cần có:** (1) tín hiệu pressure từ Netty outbound Channel và (2) quota từ ứng dụng **trước khi tạo hoặc nhận ByteBuf**. Chỉ có mức (1) vẫn có thể OOM vì app queue không được watermark quan sát.

## 18. Kết nối từ nhiều thread: Channel.writeAndFlush không tự tạo backpressure

Netty cho phép gọi nhiều API write từ thread khác; công việc cần thiết được chuyển tới EventLoop tương ứng. Nhưng nếu 100 thread mỗi thread liên tục post task, hàng đợi tác vụ có thể phát triển trước khi Channel outbound accounting kịp phản ánh đầy đủ.

~~~text
Worker Thread 1 --\
Worker Thread 2 ---+--> EventLoop task queue --> Netty outbound buffer --> TCP
Worker Thread 3 --/
      |                        |
      +---- Bounded admission -+---- Watermark / isWritable
~~~

Cần:
- Một **bounded queue / semaphore / byte budget** ở phía thread gửi.
- Từ chối hoặc chờ **ngoài EventLoop**, với timeout/cancellation rõ ràng.
- Không allocate hoặc retain vô hạn ByteBuf trước khi được cấp credit.
- Đưa completion về logic caller khi write Future success/failure.
- Chuyển dữ liệu cần được sắp thứ tự qua một executor/serializing boundary nếu protocol yêu cầu.
- Tránh kiểm tra **isWritable()** ở worker như một **reservation atomic**; trạng thái có thể thay đổi ngay sau khi đọc.

### Bẫy: dùng queue để che lỗi không writable

~~~java
// SAI: không giới hạn app queue, không stop upstream.
if (!channel.isWritable()) {
    pendingMessages.add(message); // unbounded ArrayDeque
    return;
}
channel.writeAndFlush(message);
~~~

Đây không phải giải pháp; nó chỉ chuyển pressure từ ChannelOutboundBuffer sang pendingMessages. Đổi sang bounded queue với giới hạn **count, byte length, age/deadline**, policy xử lý full và nguồn phát tín hiệu stop/resume.

## 19. TLS, HTTP, WebSocket và codec có thể tạo thêm backlog

Netty pipeline có nhiều handler. Một ByteBuf outbound ở tầng ứng dụng có thể đi qua encoder, compression hoặc TLS trước khi trở thành bytes ghi ra socket.

~~~text
App source
  -> App queue / pending Future
  -> HTTP / WS / binary frame encoder
  -> SslHandler (TLS records, crypto/native buffers)
  -> ChannelOutboundBuffer / OS socket
  -> Network
  -> Remote receive buffer
  -> Remote application
~~~

Vì vậy, nếu bạn chỉ đo một metric ở cuối pipeline:
- App queue có thể đầy dù Channel còn writable.
- Payload có thể nở ra khi encode, compression hoặc TLS framing.
- Một phản hồi lớn có thể bị chia thành nhiều ByteBuf/records.
- Remote application có thể ngừng đọc mà Channel phải mất một thời gian mới phản ánh pressure.
- Có nhiều cấp flow control, với ý nghĩa và chính sách khác nhau.

### HTTP/1.1 streaming response

Khi server gửi response body bằng các **HttpContent** chunks:
- Không đọc/cấp phát toàn bộ file 2 GiB vào memory trước khi bắt đầu.
- Cấp phát/đọc một chunk có kích thước cố định khi còn outbound credit.
- Dừng file source khi Channel unwritable hoặc hạn mức in-flight đã hết.
- Không quên gửi **LastHttpContent** khi body đã hoàn tất bình thường.
- Nếu Channel đóng giữa stream, hủy file reading, release ByteBuf và completion promises.

**HTTP chunked transfer encoding không phải cơ chế backpressure tự động**. Nó cung cấp framing để stream body có độ dài chưa biết; nó không giới hạn số HttpContent mà ứng dụng có thể tạo.

### WebSocket push

WebSocket thường giữ kết nối nhiều phút/giờ. Nếu client đọc chậm:
- Frame payload limit chỉ giới hạn **một message**.
- Application vẫn có thể tạo vô hạn messages.
- Queue outbound có thể tăng dù mỗi message hợp lệ.
- Cần bounded messages/bytes outstanding và policy drop/coalesce cho telemetry.
- Không coi **Ping/Pong** là application ACK.
- Khi Channel đang closing, ngừng tạo data frames, giải phóng pending.

### TLS và handshake

Nếu dùng **SslHandler**, tránh bắt đầu các tác vụ tạo application data lớn trước khi handshake hoàn tất và server identity được xác minh. TLS có thể giữ/điều phối outbound data trong lúc handshake, khiến source tạo trước quá nhiều payload.

~~~java
tls.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        failPendingAndClose(ctx);
        return;
    }
    // Bắt đầu producer có demand gate ở đây, không phải trước TLS ready.
    startBoundedProducer(ctx);
});
~~~

**failPendingAndClose** và **startBoundedProducer** là callbacks do ứng dụng định nghĩa; ví dụ chỉ minh họa **thời điểm bật producer**. Với handshake failure, không retry bằng cách bỏ TLS hoặc bỏ hostname verification.

## 20. UDP và các transport khác có semantics khác TCP

**DatagramChannel** gửi các UDP datagrams; UDP không có một luồng byte đáng tin cậy, ACK tự động hoặc cơ chế congestion control tương đương TCP. Khi write Future thành công, không thể suy ra remote peer đã nhận datagram. Nhiều datagram vẫn có thể bị drop bởi network/kernel/receiver.

| Tiêu chí | TCP | UDP |
| --- | --- | --- |
| Transport | Byte stream có thứ tự | Datagram có ranh giới |
| Đảm bảo delivery | TCP thực hiện retransmission trong kết nối còn hoạt động | Không bảo đảm giao hàng |
| Remote đọc chậm | TCP receive window và socket buffers tác động throughput | Datagram có thể bị drop |
| Write Future | Hoàn thành thao tác ghi theo Netty/transport | Không phải remote delivery ACK |
| isWritable/watermarks | Áp lực outbound buffer của Channel | Phụ thuộc loại Channel/transport implementation |
| Chính sách ứng dụng | Pause source/credit, timeout, backpressure | Rate limit, bounded queue, drop/retry protocol tùy use case |

Không dùng isWritable làm **bằng chứng datagram đến đích**. Nếu ứng dụng UDP cần rate control, retry, dedup hoặc congestion avoidance, hãy thiết kế thêm ở tầng ứng dụng hoặc chọn protocol phù hợp.

### HTTP/2 flow control khác Channel.isWritable

Với HTTP/2, còn có **connection/stream flow-control windows** theo protocol. Một TCP Channel có thể writable nhưng HTTP/2 stream không còn window để gửi DATA. Ngược lại, stream window còn credit nhưng TCP outbound đã vượt high watermark. Vì vậy, cần kết hợp **cả protocol credit và Channel-level writability**; không dùng một boolean thay toàn bộ flow-control state.

## 21. Failure và cancellation: ai giải phóng pending data?

Mọi hàng đợi cần có lifecycle cho success, failure, cancellation và Channel close.

| Sự kiện | Việc bắt buộc |
| --- | --- |
| Write Future thành công | Giảm in-flight quota; có thể cấp credit mới |
| Write Future thất bại | Fail caller, quyết định retry/fail-fast, cleanup |
| ChannelInactive | Hủy producer/subscription, release app queue |
| HandlerRemoved | Release retained data; không giữ references |
| Timeout | Hủy pending request/task, trả quota, loại item cũ |
| Upstream cancel | Dừng source, release item đã accept nhưng chưa gửi |
| EventLoop shutdown | Ngừng schedule công việc mới, cleanup |
| Outbox reject | Release hoặc trả ownership theo contract đã công bố |
| Remote ACK timeout | Xử lý theo semantics nghiệp vụ, không tự resend vô hạn |

### Quy tắc chuyển ownership của ByteBuf

~~~text
Producer tạo ByteBuf
     |
     +-- Chưa gọi write/offer -> producer sở hữu; phải release nếu bỏ
     |
     +-- Outbox.offer true    -> outbox sở hữu
     |                         -> release khi abort/close
     |                         -> chuyển Netty khi ctx.write
     |
     +-- Outbox.offer false   -> policy ví dụ: outbox release
     |
     +-- ctx.write(msg)       -> outbound Netty sở hữu message
     |                         -> caller không release lại
     |
     +-- Consumer readOutbound() từ EmbeddedChannel
                               -> test sở hữu, phải release
~~~

**Double release** và **use-after-release** thường xuất hiện khi một callback vừa forward/release data, hoặc khi worker giữ ByteBuf sau callback autoRelease mà không retain. **Leak** xuất hiện khi queue vẫn giữ ByteBuf sau ChannelInactive, hoặc nguồn đã allocate nhưng nhánh reject không release.

### Không retry không giới hạn

Nếu write fail hoặc Channel unwritable quá lâu, retry ngay vô hạn chỉ tăng pressure. Dùng:
- Deadline theo request/message.
- Bounded retry count và exponential backoff ngoài EventLoop blocking.
- Circuit breaker/bulkhead khi downstream liên tục quá tải.
- Idempotency key hoặc dedup khi application-level replay có thể làm thao tác lặp.
- Drop/coalesce policy rõ cho dữ liệu có thể mất.
- Cleanup task/Promise/ByteBuf ở tất cả đường thoát.

## 22. Timeout và fairness của EventLoop

**Backpressure có hai chiều:** bảo vệ bộ nhớ và bảo vệ **thời gian chạy EventLoop**. Một producer có thể chỉ giữ 1 KiB trong ChannelOutboundBuffer nhưng chạy vòng xử lý CPU vài trăm nghìn iterations, khiến các Channel khác không được phục vụ kịp.

### Các giới hạn nên phối hợp

| Giới hạn | Mục tiêu |
| --- | --- |
| MAX_BATCH_ITEMS | Giới hạn số message được tạo/ghi trong một callback |
| MAX_BATCH_BYTES | Giới hạn số bytes encode trong một lượt |
| MAX_IN_FLIGHT_WRITES | Không có quá nhiều Futures chờ |
| MAX_APP_QUEUE_BYTES | Hạn chế ByteBuf chưa chuyển vào Netty |
| PRODUCER_DEADLINE | Không giữ request/source vô hạn |
| PER_CHANNEL_RATE | Tránh một Channel chiếm throughput |
| GLOBAL_IN_FLIGHT_BYTES | Tránh hàng nghìn Channel cùng dùng tối đa memory |
| EVENTLOOP_TASK_BUDGET | Tránh một producer chiếm EventLoop quá lâu |
| WRITE_TIMEOUT / ACK_TIMEOUT | Phân biệt stalled write với nghiệp vụ không ACK |

**ctx.executor().execute(...)** cho phép nhường lượt, nhưng bản thân **event loop task queue không nhất thiết có bound phù hợp** với workload. Không gửi vô hạn các execute tasks để mô phỏng backpressure. Nếu một task encode có thể chặn lâu, chuyển phần blocking/CPU-intensive sang executor có **queue và concurrency giới hạn**, rồi đưa kết quả về EventLoop an toàn.

### Chống deadlock khi pause inbound

Nếu ứng dụng pause AUTO_READ trong khi cần đọc thêm **ACK/Pong/control message** để giải phóng credit, có thể tạo deadlock logic. Khi thiết kế:
- Xác định đường control message nào vẫn phải tiến triển.
- Có timeout đóng kết nối nếu không thể tiến triển.
- Không block EventLoop chờ write Future hoặc ACK.
- Ưu tiên điều tiết **producer tại nguồn** thay vì ngừng toàn bộ giao thức một cách mù quáng.

## 23. Slow receiver integration test: tiêu chí thay vì thời gian đo cứng

EmbeddedChannel chứng minh mechanics của Netty trong memory, nhưng không mô phỏng toàn bộ TCP kernel buffers hoặc receiver thật đọc chậm. Cần thêm integration test trên loopback hoặc testbed:

~~~text
Server:
  - WriteBufferWaterMark(low=32 KiB, high=64 KiB)
  - Producer sinh chunks 1–4 KiB theo bounded demand
  - Metrics: isWritable transitions, appQueueBytes, inFlightBytes
  - Không blocking EventLoop

Client:
  - Kết nối TCP nhưng cố tình đọc rất chậm
  - Sau một khoảng, tăng tốc đọc lại
  - Có thể điều chỉnh receive buffer nếu transport hỗ trợ

Expected:
  - Khi network chậm, producer dừng/tạm dừng theo policy
  - App queue/in-flight bytes không vượt hard limits
  - Không tăng trực tuyến theo tổng message đã định gửi
  - Khi client đọc tiếp, progress resume và eventual completion
  - Channel close giữa stream -> cleanup, không leak ByteBuf
~~~

### Tại sao không assert một mốc thời gian cố định?

OS send/receive buffers, TCP autotuning, loopback performance, VM scheduler, TLS và Netty transport ảnh hưởng thời điểm Channel chuyển unwritable. Một test kỳ vọng “sau đúng 3 write, đúng 10 ms isWritable=false” dễ flaky.

**Thay vào đó, assert safety invariants:**
- Backlog ứng dụng không vượt quota, bất kể tốc độ mạng.
- Không allocation vô hạn.
- Progress khi receiver resume.
- Thời gian pause có giới hạn/deadline.
- Dọn hết ByteBuf và task khi cancel/close.
- Một Channel chậm không làm starvation những Channel khác.

Với production load test, giám sát **RSS/direct memory, heap GC, pending write metrics, EventLoop latency, queue depth và retransmits**. Không đo mỗi throughput mà bỏ qua memory và tail latency.

## 24. Observability: đo đúng trạng thái và queue

Để biết producer có thực sự tuân thủ backpressure, cần đo **cả hai phía**: Netty Channel và upstream.

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| netty_channel_unwritable_transitions_total | Số lần Channel chuyển writable→false |
| netty_channel_writable_transitions_total | Số lần Channel trở lại true |
| netty_channel_unwritable_duration_seconds | Thời gian producer phải pause do Channel |
| app_outbox_items | Số item còn nằm trong outbox |
| app_outbox_bytes | Tổng readableBytes trong app queue |
| app_outbox_rejections_total | Số request/message bị từ chối do queue full |
| app_producer_paused_total | Số lần producer pause |
| app_producer_resumed_total | Số lần producer resume |
| app_in_flight_write_bytes | Byte credit được giữ bởi Futures pending |
| app_write_latency_seconds | Độ trễ giữa write và Future completion |
| app_write_failures_total | Việc write thất bại |
| eventloop_task_queue_depth | Áp lực task queue nếu có metric tương thích |
| eventloop_latency_seconds | Độ trễ xử lý EventLoop |
| process_direct_memory_bytes | Áp lực direct/native memory theo allocator/JVM |

Không giả định Netty public API luôn cung cấp chính xác mọi metric trên. Một số metric phải được **ứng dụng tự đếm**, hoặc lấy từ allocator/JVM/transport instrumentation tương ứng. Không gọi internal ChannelOutboundBuffer API trong production chỉ để làm metrics nếu không có contract hỗ trợ và test version.

### Log nguyên nhân thay đổi trạng thái, không flood

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Metric counter / trace sampling; không log mỗi write từng byte.
    recordWritabilityTransition(ctx.channel().id().asShortText(),
                                writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

**recordWritabilityTransition** là API ví dụ của ứng dụng. Nếu metrics dùng Channel ID làm label cho mọi connection, cardinality có thể tăng rất nhanh; ưu tiên aggregate theo service/route/transport, còn Channel ID chỉ để debug có sampling.

### Chỉ số cảnh báo quan trọng

- **Unwritable kéo dài** dù receiver được kỳ vọng đang hoạt động.
- **App outbox bytes gần hard limit** thường xuyên.
- **Outbox rejects** tăng.
- **Pending write latency** tăng cùng với RTT hoặc peer read lag.
- **EventLoop latency** tăng trong lúc producer busy-loop.
- **Direct memory** tiếp tục tăng dù write traffic đã giảm.
- **Channel close cleanup** không đưa ByteBuf/refCnt về mức kỳ vọng.

## 25. Những anti-pattern dễ gây OOM hoặc nghẽn EventLoop

| Anti-pattern | Vì sao sai? | Phương án thay thế |
| --- | --- | --- |
| Gọi writeAndFlush trong vòng while không giới hạn | Không chờ peer, có thể lấp outbound buffer | Demand-driven producer + bounded batch |
| Tiếp tục ghi khi isWritable=false vì API không ném lỗi | Backlog tăng vượt high watermark | Pause source, bounded outstanding |
| Nếu false thì đưa mọi message vào ArrayDeque không giới hạn | Chuyển backlog từ Netty sang heap | Bounded queue theo count/bytes/time |
| Chỉ có low/high watermark, không có app quota | Chỉ báo áp lực, không tạo hard cap | Global/per-Channel byte budget |
| Khai báo maxFrameLength rồi không giới hạn số frames | Message stream vẫn vô hạn | Message/request-level budget |
| Dùng isWritable làm phép reserve atomic giữa nhiều threads | State có thể đổi trước write | Admission semaphore/serializing EventLoop |
| Đặt AUTO_READ=false rồi cho rằng outbound producer dừng | AUTO_READ quản lý inbound | Pause file/broker/publisher cụ thể |
| Gọi Future.sync trong EventLoop | Chặn chính thread phải xử lý I/O | Async listener/Promise |
| Flush từng message cực nhỏ | Tăng overhead flush/record/syscall | Batching có cap và flush deadline |
| Batch hàng triệu writes không nhường EventLoop | Starvation các Channel khác | MAX_BATCH + schedule tiếp |
| Bỏ qua Future failure | Giữ pending state/credits, retry sai | Fail pending, release reservations, close |
| Release ByteBuf sau khi đã ctx.write | Double release/use-after-free | Ownership chuyển đúng một lần |
| Không release ByteBuf còn trong app queue khi ChannelInactive | Direct memory leak | Idempotent cleanup |
| Chỉ đo pending Netty, không đo app queue | Không thấy backlog ngoài watermark | Metrics tất cả queue/credits |
| Retry vô hạn mọi failed write | Tăng pressure và trùng nghiệp vụ | Bounded retry, deadline/idempotency |
| Producer tự phát trước TLS handshake | Có thể buffer nhiều dữ liệu khi TLS chưa sẵn sàng | Chỉ start sau handshake success |
| Coi TCP write success là ACK nghiệp vụ | Có thể mất response/đúp thao tác | Application-level correlation/ACK |

### Câu hỏi khi review một đoạn write loop

Trước khi chấp nhận một vòng ghi outbound:
1. Mỗi vòng lặp có upper bound bao nhiêu bytes/messages?
2. Làm sao producer biết cần dừng?
3. Khi Channel unwritable, ai dừng file/DB/broker?
4. Khi writable trở lại, ai phát tín hiệu resume?
5. Nếu không có sự kiện resume, có đường timeout/retry hợp lệ không?
6. Buffer đang nằm ở Netty hay queue khác? Có cap ở cả hai không?
7. Trên failure/cancel, ai release ByteBuf và trả credits?
8. Một write Future thành công xác nhận điều gì?
9. Có nguy cơ nhiều Channel chậm cùng sử dụng hết global memory không?
10. Đã có test slow consumer, ChannelInactive và queue-full chưa?

## 26. Thiết kế policy theo loại dữ liệu

Không phải dữ liệu nào cũng nên xử lý backlog giống nhau:

| Workload | Policy khi unwritable kéo dài | Ràng buộc |
| --- | --- | --- |
| Dashboard telemetry có thể mất mẫu | Drop old/coalesce theo key | Đảm bảo latest-state semantics |
| Event command cần bảo đảm xử lý | Pause upstream hoặc bounded durable queue | Application ACK, deadline, dedup |
| File download | Ngừng đọc chunk tiếp theo | Backpressure nguồn I/O, release buffers |
| HTTP response streaming | Pause body producer | Vẫn tôn trọng framing, timeout |
| WebSocket live updates | Giữ bounded latest snapshot | Không queue vô hạn updates cũ |
| Game realtime snapshots | Drop stale snapshots theo policy | Không drop control messages tùy tiện |
| Audit logs cần durability | Đưa sang storage có quota/backoff | Không giữ tất cả trên heap |
| Message broker consumer | Pause partitions / giảm prefetch | Commit/ack semantics của broker |
| UDP realtime voice | Rate control/drop frames stale | Chấp nhận khả năng packet loss |

### Chính sách từ chối phải được công bố cho caller

Nếu outbox **offer() == false**, caller phải hiểu:
- Message đã bị release hay ownership vẫn ở caller?
- Có nên retry không? Retry sau tín hiệu nào?
- Có giới hạn retries/deadline không?
- Dữ liệu có thể bị drop không?
- Nếu đây là request, response lỗi nào được trả cho user?
- Nếu cần durability, ai chịu trách nhiệm ghi vào storage?

**Không dùng throw exception ngay trong EventLoop như cơ chế backpressure mặc định** nếu điều đó chỉ làm exception handler ném thêm response, tạo log flood hoặc làm sập connection ngoài policy. Ưu tiên giao diện explicit admission result và accounting.

## 27. Bài tập thực hành: chứng minh đúng và sai bằng số liệu

### Bài A — Channel unwritable vẫn nhận write

Tạo EmbeddedChannel, cấu hình watermarks nhỏ, gọi channel.write mà chưa flush cho tới khi Channel false. Tiếp tục một write nữa. Kiểm tra:
- false **không tự gây rejection**.
- Write Future của message thêm chưa complete trước flush.
- Sau flush, outbound message xuất hiện và caller test release ByteBuf.
- Khi backlog giảm, Channel có thể trở lại writable.

### Bài B — So sánh nguồn liên tục và nguồn bounded

Thiết lập một server raw TCP ở loopback với client đọc chậm. Lần 1 dùng producer writeAndFlush liên tục; lần 2 dùng GatedFiniteSender hoặc một producer window 64 KiB. Đo:
- Pending writes và app queue length.
- Heap/direct memory và EventLoop latency.
- Thời gian hoàn tất khi client resume.
- Số bytes thực nhận và lỗi write.
- Tình trạng cleanup khi client disconnect.

**Không chạy bài thử không giới hạn trên production.** Đặt max data volume, deadline và kill switch trong môi trường thử nghiệm.

### Bài C — Outbox reject và release

Dùng BoundedOutbox trong EmbeddedChannel, giữ Channel unwritable, enqueue đủ 64 KiB rồi thử thêm message. Assert offer=false, rejected.refCnt=0; đóng Channel, assert queued buffers refCnt=0. Thử lại khi một message lớn hơn MAX_QUEUE_BYTES.

### Bài D — Byte budget trước khi encode

Thay vì encode trước rồi mới hỏi isWritable, thiết kế API:
1. Source chỉ xin một ticket chứa tối đa N bytes.
2. Admission controller kiểm tra quota per-Channel và global.
3. Source chỉ encode khi đã nhận ticket.
4. Khi write Future hoàn tất, trả ticket.
5. Nếu Channel close, tất cả ticket chưa giải phóng bị thu hồi idempotent.
6. Test source cố gắng vượt quota liên tục không làm memory tăng vượt bound.

### Bài E — TLS và nhiều nguồn ngoài EventLoop

Cho 8 producer workers phát dữ liệu tới một Netty client qua SslHandler, handshake không thành công. Bắt buộc:
- Không có worker nào sinh data vô hạn trước TLS ready.
- Không gửi sensitive payload khi hostname verification fail.
- Pending promises fail, ByteBuf/credits được cleanup.
- Không có fallback plaintext/trust-all.
- Queue outside EventLoop cũng có hard limit.

## 28. Câu hỏi tự đánh giá

1. Vì sao **Channel.isWritable()==false** không thể được hiểu là write sẽ ném exception?
2. High watermark và low watermark đóng vai trò gì? Tại sao cần hysteresis?
3. Một writeAndFlush Future thành công chứng minh peer đã parse message chưa?
4. Khi Channel vẫn writable nhưng app queue dài hàng triệu item, hệ thống đã có backpressure đúng chưa?
5. Vì sao **bytesBeforeUnwritable()** không phải phép reserve chính xác?
6. Một message lớn hơn high watermark có thể được enqueue không?
7. Nếu producer đang chạy trong while và không bao giờ yield, EventLoop gặp vấn đề gì?
8. Tại sao MAX_BATCH_ITEMS vẫn cần khi Channel rất nhanh?
9. AUTO_READ=false giúp gì, và không giúp gì cho outbound?
10. Khi dùng WebSocketFrameAggregator, vì sao max message length không giới hạn số outbound messages?
11. Vì sao cần quota theo **bytes** ngoài quota theo số items?
12. App muốn ưu tiên control frame, có thể ngừng mọi write khi false không?
13. Làm thế nào phát hiện leak ByteBuf trong app outbox?
14. Netty có tự tính phần ByteBuf được giữ trong worker queue vào write watermarks không?
15. Khi ChannelInactive, những nguồn và tài nguyên nào cần cleanup?
16. Lý do phải dùng EventLoop task để tiếp tục pump thay vì đệ quy trực tiếp từ completed Future?
17. Vì sao HTTP/2 stream window khác Channel writability?
18. UDP write Future có phải ACK datagram đã tới peer không?
19. Với TLS handshake đang pending, khi nào bắt đầu application producer?
20. Nên thiết kế integration test slow receiver như thế nào để tránh flaky?
21. Tại sao drop telemetry stale có thể hợp lý nhưng drop transaction command tùy tiện là sai?
22. Nếu outbox đầy nhưng caller vẫn tiếp tục tạo ByteBuf rồi retry vô hạn, giới hạn đã có tác dụng chưa?
23. Nếu một bounded queue chứa 64 item nhưng mỗi item có kích thước tùy ý, nó có thể vẫn OOM không?
24. Nếu nhiều Channel cùng giữ 64 KiB, cần giới hạn gì ở phạm vi service?
25. Những metric nào chứng minh producer **thực sự dừng phát** thay vì chỉ chuyển backlog sang queue khác?

### Đáp án định hướng

- **1–6:** Writability là **tín hiệu**, watermarks không phải hard limit; write vẫn có thể được enqueue.
- **7–10:** Producer cần batch budget, pause/resume thực tế; EventLoop và AUTO_READ không tự xử lý mọi nguồn.
- **11–16:** Bounded byte admission và ByteBuf ownership/cleanup quan trọng hơn một check boolean.
- **17–20:** Flow control cấp protocol/transport, TLS readiness và integration tests là các ranh giới riêng.
- **21–25:** Policy phụ thuộc nghiệp vụ; muốn an toàn phải có quota global và đo mọi queue.

## 29. Tài liệu tham khảo và kết luận

- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html): isWritable, bytesBeforeWritable, bytesBeforeUnwritable, write và flush.
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html): write-buffer watermark và AUTO_READ.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): low/high pending write thresholds.
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html): channelWritabilityChanged.
- [Netty 4.1 — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html): outbound message accounting trong Netty.
- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): bất đồng bộ write completion.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử pending writes, write/flush và ByteBuf ownership.
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): reference counting và readableBytes.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): quyền sở hữu, retain/release và leak diagnosis.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS handshake và outbound pipeline.
- [Reactive Streams specification](https://www.reactive-streams.org/): demand, request(n), cancellation và bất đồng bộ backpressure.

**Giới hạn ví dụ:** Các đoạn Java minh họa dùng API Netty 4.1.x và JUnit Jupiter. Tests trong bài chưa được thực thi hoặc xác minh bằng Gradle trong bước viết kiến thức STEP 4; khi áp dụng cần chạy với đúng phiên bản Netty/Java/transport, thêm integration/load tests và vòng Content QA chuyên môn riêng. Các số watermarks/quotas mang tính minh họa, cần benchmark theo workload.

**Ghi nhớ:** **Channel không writable không đồng nghĩa Netty tự chặn ứng dụng write.** False chỉ báo rằng outbound Channel đã có áp lực; ứng dụng vẫn có thể enqueue dữ liệu và làm backlog lớn thêm. Để thực sự kiểm soát tải, hãy kết hợp **WriteBufferWaterMark + channelWritabilityChanged + bounded in-flight bytes/messages + pause/resume ngay tại nguồn**, đồng thời thiết kế **failure/timeout/cancellation/ByteBuf ownership** và **global memory budget**. Một hệ thống chỉ tránh OOM khi dữ liệu không thể tiếp tục được sản xuất vô hạn trong lúc peer đọc chậm, chứ không phải chỉ vì code đã gọi isWritable().
