# isWritable và sự kiện channelWritabilityChanged

## 1. Khi ghi bất đồng bộ nhanh hơn mạng có thể gửi

Netty cho phép gọi `Channel.write(...)` hoặc `Channel.writeAndFlush(...)` mà không chờ hệ điều hành gửi xong toàn bộ dữ liệu. Đây là nền tảng của server/client non-blocking, nhưng cũng khiến một ứng dụng có thể **tạo dữ liệu nhanh hơn tốc độ peer nhận**.

Ví dụ: một server phát dữ liệu telemetry 5 MiB/s cho mỗi client, nhưng một client di động chỉ đọc được 100 KiB/s. Nếu producer tiếp tục tạo và write liên tục, những bytes chưa gửi sẽ tích lũy ở các tầng bộ đệm hoặc hàng đợi ứng dụng, có thể gây áp lực direct memory, GC, độ trễ, thậm chí OutOfMemoryError.

~~~text
Business producer
   | 5 MiB/s
   v
Channel.write(...) --> outbound pending writes
                             |
                             v
                        ChannelOutboundBuffer
                             |
                     Socket/TLS/network
                             | 100 KiB/s
                             v
                         Slow client

Nếu producer không điều tiết:
  lượng dữ liệu chờ tăng theo thời gian.
~~~

Trong chương **Kiểm soát tải** của module **RUNTIME_NETWORK_ENGINE_NETTY**, bài học này giải thích **`Channel.isWritable()` và sự kiện `channelWritabilityChanged()`** để điều phối producer, tránh chặn `EventLoop` và kết hợp đúng `ChannelOption.WRITE_BUFFER_WATER_MARK`, `ByteBuf` reference counting và backpressure theo từng Channel.

**Mục tiêu:** hiểu chính xác tín hiệu writable nghĩa là gì, cách nhận event khi trạng thái đổi, viết producer có thể pause/resume, tránh busy loop, quản lý hàng đợi hữu hạn và kiểm thử được quá trình chuyển trạng thái.

## 2. isWritable() trả lời câu hỏi nào?

`Channel.isWritable()` cho biết trạng thái **writability** của Channel theo các cơ chế quản lý outbound pending bytes và các cờ writability khác của Netty. Trong cấu hình thông dụng, tín hiệu này chịu ảnh hưởng từ **write buffer watermarks**.

~~~java
boolean canAcceptMoreWrites = channel.isWritable();
~~~

Khi `false`, ứng dụng nên **giảm hoặc tạm dừng phát thêm dữ liệu** tới Channel đó, thay vì tiếp tục bơm một lượng lớn messages vào outbound pipeline.

Khi `true`, ứng dụng có thể tiếp tục một lượng công việc có kiểm soát, nhưng không được coi đó là quyền ghi vô hạn.

### isWritable() không có nghĩa gì?

| Hiểu nhầm | Ý nghĩa đúng |
| --- | --- |
| `true` nghĩa là socket gửi tất cả bytes ngay lập tức | Chỉ là tín hiệu về khả năng nhận thêm writes theo trạng thái Netty |
| `true` nghĩa là peer đã đọc dữ liệu | Write completion không chứng minh peer application đã đọc |
| `true` nghĩa là server không quá tải | Inbound, CPU, database và các queues khác vẫn có thể đầy |
| `false` nghĩa là cấm gọi mọi lệnh write | Writes có thể vẫn được queue, nhưng làm vậy bừa bãi sẽ tăng áp lực |
| `false` nghĩa TCP connection bị đóng | Channel có thể active nhưng outbound buffer đang quá tải |
| `true` luôn bảo đảm write tiếp theo thành công | Connection có thể đóng/error sau lần kiểm tra |
| `isWritable()` áp dụng như nhau với mọi transport | Channel/codec/flow-control layer có cơ chế và chi phí khác nhau |

**Câu then chốt:** `isWritable()` là một **tín hiệu điều tiết**, không phải một bộ giới hạn bộ nhớ tuyệt đối, không phải acknowledgement và không thay thế quota ứng dụng.

## 3. Dữ liệu đi đâu sau Channel.write()?

Một pipeline điển hình:

~~~text
Application creates ByteBuf
          |
          v
ctx.write(payload) / channel.write(payload)
          |
          v
Outbound handlers (codec, TLS, ...)
          |
          v
Netty transport outbound buffer
          |
          v
Socket send buffer / operating system
          |
          v
TCP segments / network
          |
          v
Peer kernel -> peer application
~~~

Trước khi bytes được truyền, chúng có thể chờ trong **outbound message queue**, trong quá trình mã hóa, trong bộ đệm của transport, và có thể ở hàng đợi ứng dụng do bạn tự xây.

Với các transport thông dụng của Netty 4.x, **`ChannelOutboundBuffer`** quản lý các messages đã được chuyển đến outbound transport nhưng chưa hoàn tất ghi. Netty dùng kích thước pending ước tính để quyết định khi nào đạt watermark.

Một lưu ý quan trọng: **không phải mọi byte trong hệ thống đều nằm trong ChannelOutboundBuffer**. Ví dụ:

- `ArrayDeque<ByteBuf>` mà ứng dụng giữ để gửi sau.
- Outbound data đang được encoder/TLS xử lý ở tầng khác.
- Request/response objects đang được business worker giữ.
- TCP send buffer của hệ điều hành.
- Các queue trung gian trong proxy, HTTP/2 stream scheduler hoặc storage subsystem.

Do đó `isWritable()` không tự tính toàn bộ bộ nhớ bị giữ bên ngoài những thành phần áp dụng signal này.

### write() và flush() không đồng nghĩa

- `write(msg)` đưa outbound message vào pipeline và có thể tích lũy writes trước khi flush.
- `flush()` yêu cầu đẩy những writes đang chờ qua các outbound handlers/transport.
- `writeAndFlush(msg)` kết hợp hai thao tác.

Trong một số trường hợp cần **batch** nhiều writes rồi flush một lần để giảm syscall/callback overhead. Nhưng không được giữ một batch không giới hạn: pending bytes vẫn chiếm tài nguyên và có thể khiến `isWritable()` chuyển false trước khi flush.

## 4. High và low watermarks: cơ chế hysteresis

Netty có `WriteBufferWaterMark` gồm hai ngưỡng:

- **High watermark**: nếu tổng outbound pending size tăng qua ngưỡng cao, Channel trở thành **unwritable** theo cơ chế watermark.
- **Low watermark**: khi pending size giảm xuống dưới ngưỡng thấp, Channel có thể trở lại **writable** nếu không có lý do unwritable khác.

Ví dụ:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Với cấu hình trên, low = 32 KiB và high = 64 KiB. Hysteresis tạo một khoảng đệm để trạng thái không liên tục dao động khi pending bytes nằm gần một giá trị.

~~~text
Outbound pending bytes
  ^
  |               high = 64 KiB
  |     WRITE ---------> UNWRITABLE
  |           _____________
  |          /             \
  |         /               \
  |        /                 \      (pending giảm)
  |-------/-------------------\------- high
  |      /                     \
  |-----/-----------------------\----- low = 32 KiB
  |    /                         \____ -> WRITABLE
  +------------------------------------------> time
~~~

Sơ đồ chỉ diễn giải **trạng thái**, không phải waveform chính xác của một buffer thật. Trong một Netty implementation thông dụng, điều kiện so sánh là vượt high khi cộng pending, và giảm dưới low khi dọn pending; đừng viết logic phụ thuộc số byte đúng tại biên khi còn kích thước overhead và những cờ khác.

### Vì sao cần hai ngưỡng?

Nếu chỉ dùng một ngưỡng 64 KiB, sau một lần write nhỏ pending có thể lên 65 KiB (pause), một lần socket write giảm về 63 KiB (resume), rồi producer lại vượt 64 KiB (pause) liên tục.

Khoảng high–low giúp chuyển trạng thái ổn định hơn:

~~~text
Pending 20 KiB: writable
Pending 45 KiB: writable (nếu trước đó chưa bị pause)
Pending 70 KiB: unwritable
Pending 50 KiB: vẫn unwritable (chưa xuống low)
Pending 20 KiB: writable trở lại
~~~

Nếu một cờ writability khác vẫn báo false, pending giảm dưới low chưa chắc khiến `Channel.isWritable()` thành true.

### Watermark không phải hard memory cap

Nếu high = 64 KiB và producer tạo **một** `ByteBuf` 4 MiB, Channel có thể nhận message đó rồi mới chuyển unwritable. Watermark không cắt payload về 64 KiB và không rollback một message lớn đã bàn giao.

Vì vậy cần giới hạn **message size**, **max bytes mỗi tick/burst**, **queue capacity** và **global memory budget** ngoài watermarks.

## 5. Cấu hình WRITE_BUFFER_WATER_MARK trong Bootstrap

Với một TCP server, cần thiết lập watermarks trên **child Channel** được tạo cho mỗi accepted client:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast("app", new MyProducerHandler());
        }
    });
~~~

`MyProducerHandler` là handler ứng dụng sẽ được xây dựng đầy đủ trong phần sau.

Phân biệt:

| API | Áp dụng |
| --- | --- |
| `ServerBootstrap.option(...)` | Listening/parent Channel |
| `ServerBootstrap.childOption(...)` | Accepted child Channel |
| `Bootstrap.option(...)` | Client Channel |
| `channel.config().setWriteBufferWaterMark(...)` | Thay đổi config Channel cụ thể ở runtime |

Với TCP client:

~~~java
Bootstrap client = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Các kích thước trên là **ví dụ lab**. Không có một bộ high/low phù hợp cho mọi workload. Một hệ thống phát video, chat và một TCP control protocol có kích thước messages, tốc độ, dung lượng memory và SLA khác nhau.

### Đừng đặt nhầm trên listening Channel

Nếu muốn điều tiết dữ liệu gửi trên từng connection mà chỉ đặt `ServerBootstrap.option(WRITE_BUFFER_WATER_MARK, ...)`, accepted SocketChannels có thể không nhận cấu hình như bạn kỳ vọng. Đây là lỗi cấu hình hay gặp khi chuyển từ một TCP client sang một TCP server.

## 6. channelWritabilityChanged() được gọi khi nào?

`channelWritabilityChanged()` là **inbound event** trong `ChannelPipeline`, được kích hoạt khi trạng thái writability của Channel thay đổi.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        resumeProducer();
    } else {
        pauseProducer();
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

Đoạn code mô tả ý tưởng; `resumeProducer()` và `pauseProducer()` là logic do ứng dụng cung cấp.

### Đường truyền của event

~~~text
Channel writability flips (true -> false hoặc false -> true)
       |
       v
Pipeline HEAD
       |
       v
Handler A: channelWritabilityChanged()
       | ctx.fireChannelWritabilityChanged()
       v
Handler B: channelWritabilityChanged()
       | ctx.fireChannelWritabilityChanged()
       v
Business producer
       |
       v
Pipeline TAIL
~~~

Đây là **inbound event** đi từ HEAD về TAIL. Đừng nhầm với outbound `write()` đi ngược từ TAIL về HEAD.

Nếu handler ghi đè callback nhưng không gọi `ctx.fireChannelWritabilityChanged()`, các handlers phía sau không nhận được event nữa. Có thể cố tình tiêu thụ event khi một handler chịu trách nhiệm độc quyền, nhưng cần quyết định rõ và tránh giấu sự thay đổi khỏi tầng cần điều tiết.

### Sự kiện không phải cứ mỗi write là phát

Callback chỉ được gọi khi **writability state chuyển đổi**, không phải mỗi khi pending bytes tăng/giảm. Nếu Channel đang unwritable và tiếp tục nhận 100 writes, không có lý do phải phát 100 sự kiện trạng thái giống nhau.

Vì thế producer cần kiểm tra `isWritable()` cả lúc bắt đầu hoặc resume; đừng chỉ đợi sự kiện để quyết định công việc đầu tiên.

### Callback chạy ở đâu?

Trong cấu hình Netty thông dụng, channel pipeline callbacks chạy trên `EventLoop` của Channel (hoặc executor được gán cho handler). Trên callback đó:

- Chỉ cập nhật trạng thái producer rất nhanh.
- Không gọi `Thread.sleep()`.
- Không bận vòng lặp chờ `isWritable()` thành true.
- Không gọi `future.sync()` hoặc `await()`.
- Không làm JSON/database/file processing nặng.
- Không tạo một queue khổng lồ trước khi trả quyền điều khiển cho EventLoop.

## 7. Các API phụ: bytesBeforeUnwritable và bytesBeforeWritable

Netty còn có:

~~~java
long beforeUnwritable = channel.bytesBeforeUnwritable();
long beforeWritable = channel.bytesBeforeWritable();
~~~

Ý nghĩa ở mức API:

- `bytesBeforeUnwritable()`: khoảng pending bytes còn có thể tăng trước khi Channel trở nên unwritable theo trạng thái hiện tại. Có ý nghĩa nhất khi Channel đang writable.
- `bytesBeforeWritable()`: khoảng pending bytes cần được giải phóng trước khi Channel có thể writable trở lại. Có ý nghĩa nhất khi Channel đang unwritable.

Chúng phản ánh trạng thái tức thời và quy tắc của Netty, **không phải một reservation/permit chắc chắn**. Kết quả có thể thay đổi sau một write, một flush, một callback hoặc do các cờ user-defined writability.

### Bài toán: có thể gửi thêm đúng beforeUnwritable bytes không?

Không được coi `bytesBeforeUnwritable()` như một hard limit tuyệt đối. Khi write một object, Netty có thể tính cả overhead của pending message, và một outbound encoder có thể tạo nhiều messages/buffers. Ngoài ra một producer khác trên cùng Channel cũng có thể gửi dữ liệu.

Một cách dùng có kiểm soát:

~~~java
if (channel.isActive() && channel.isWritable()) {
    long margin = channel.bytesBeforeUnwritable();

    // Chỉ dùng margin để ra quyết định điều tiết gần đúng.
    // Business maxChunkBytes và maxBurstBytes vẫn bắt buộc.
    int nextChunk = chooseBoundedChunkSize(margin);
    if (nextChunk > 0) {
        writeOneChunk(nextChunk);
    }
}
~~~

`chooseBoundedChunkSize` và `writeOneChunk` là logic ứng dụng, không phải hàm Netty. Trong thực tế, nhiều hệ thống chọn **fixed small chunks + kiểm tra lại tín hiệu sau từng lượng hữu hạn** thay vì cố tính chính xác toàn bộ pending bytes.

### isWritable có thể false vì nguyên nhân khác watermark

Một số transport/handlers sử dụng user-defined writability flags để phối hợp flow control. Khi đó chỉ nhìn số pending bytes hoặc `bytesBeforeWritable()` sẽ không giải thích hết nguyên nhân. Đừng dùng internal APIs để xóa cờ writability của một thành phần khác chỉ nhằm “ép send”.

## 8. Chọn một chính sách producer đúng: pause, resume, bounded work

Một producer an toàn cần:

1. **Không tạo payload mới khi Channel không writable**, trừ một lượng điều khiển được thiết kế và có hạn mức riêng.
2. Chỉ phát một lượng nhỏ, có giới hạn mỗi lần chạy, rồi trả EventLoop.
3. Dựa vào `channelWritabilityChanged()` để resume khi writable trở lại.
4. Khi Channel đóng, hủy timer, dừng producer, fail pending business tasks.
5. Không giữ vô hạn các message có sẵn trong queue khi peer chậm.
6. Có chính sách rõ cho overload: drop, coalesce, reject, disconnect hoặc bounded backlog.
7. Dùng `ChannelFutureListener` để xử lý lỗi ghi bất đồng bộ.
8. Giữ hợp đồng ownership: sau khi write, outbound pipeline sở hữu `ByteBuf`.

~~~text
PRODUCING (writable)
       |
       +-- send one bounded chunk
       +-- schedule next finite tick
       |
       v
  isWritable() == false?
       |
       +-- yes --> PAUSED (không tạo thêm payload)
       |              |
       |         channelWritabilityChanged()
       |              |
       |         isWritable() == true
       |              |
       |              v
       |           PRODUCING
       |
       +-- no --> tiếp tục theo pacing/quota

At any point: channelInactive -> STOPPED + cleanup.
~~~

Phần kế tiếp viết handler TCP hoàn chỉnh theo state machine này. Nó cố ý dùng **producer không giữ backlog**: khi peer chậm, dữ liệu mới chưa được tạo thay vì chèn vào một queue không giới hạn.

## 9. Ví dụ đầy đủ: PacedSendHandler tự pause/resume

Ví dụ dưới đây xây một TCP producer cho Netty 4.x. Mỗi tick tạo một `ByteBuf` 1 KiB và gửi tới peer. Nếu Channel không writable, handler **ngừng đặt lịch gửi tiếp**. Khi sự kiện `channelWritabilityChanged()` báo writable trở lại, handler tiếp tục từ một tick mới.

Đây là bộ phát **dữ liệu thử nghiệm**: nội dung payload là các byte 0 và TCP là byte stream, không có framing nghiệp vụ. Nếu dùng giao thức thực, hãy thay phần `writeZero` bằng encoder/protocol thích hợp và giữ nguyên nguyên tắc quota.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class PacedSendHandler
        extends ChannelInboundHandlerAdapter {

    private static final int CHUNK_BYTES = 1024;
    private static final long INTERVAL_MILLIS = 10;

    // Tạo một instance riêng cho từng Channel.
    // Các field này được sử dụng trên EventLoop của Channel.
    private ScheduledFuture<?> scheduledTick;
    private boolean stopped;

    @Override
    public void channelActive(ChannelHandlerContext ctx)
            throws Exception {

        stopped = false;
        scheduleNext(ctx, 0);
        ctx.fireChannelActive();
    }

    private void scheduleNext(
            ChannelHandlerContext ctx, long delayMillis) {

        if (stopped ||
                scheduledTick != null ||
                !ctx.channel().isActive() ||
                !ctx.channel().isWritable()) {
            return;
        }

        scheduledTick = ctx.executor().schedule(() -> {
            scheduledTick = null;

            if (stopped ||
                    !ctx.channel().isActive() ||
                    !ctx.channel().isWritable()) {
                return;
            }

            ByteBuf content = ctx.alloc().buffer(CHUNK_BYTES);
            content.writeZero(CHUNK_BYTES);

            // Sau writeAndFlush, outbound pipeline sở hữu content.
            ctx.writeAndFlush(content)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // Lên lịch đúng một tick tiếp theo, không while(true).
            scheduleNext(ctx, INTERVAL_MILLIS);

        }, delayMillis, TimeUnit.MILLISECONDS);
    }

    private void cancelTick() {
        ScheduledFuture<?> previous = scheduledTick;
        scheduledTick = null;

        if (previous != null) {
            previous.cancel(false);
        }
    }

    @Override
    public void channelWritabilityChanged(
            ChannelHandlerContext ctx) throws Exception {

        if (!ctx.channel().isWritable()) {
            // Hết capacity: đừng tiếp tục sinh dữ liệu mới.
            cancelTick();
        } else {
            // Nối lại khi buffer đã có khả năng nhận thêm writes.
            scheduleNext(ctx, 0);
        }

        // Chuyển sự kiện cho các handler downstream.
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        // Demo sender không sử dụng inbound data.
        // Đã nhận ownership nhưng không forward -> release.
        ReferenceCountUtil.release(msg);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {

        stopped = true;
        cancelTick();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {

        stopped = true;
        cancelTick();
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        stopped = true;
        cancelTick();
        ctx.close();
    }
}
~~~

### Vì sao handler không giữ một Queue<ByteBuf>?

Producer chỉ tạo chunk mới khi Channel đang writable và tick đến. Khi peer chậm, producer **không sinh dữ liệu** nên không cần cất backlog trong memory. Đây là trường hợp phù hợp với dữ liệu có thể giảm tần suất, tạo theo yêu cầu hoặc bỏ qua những trạng thái trung gian.

Nếu dữ liệu là transaction events bắt buộc giao, không được tự ý bỏ; cần bounded queue, backpressure ngược về upstream, persistence hoặc chính sách reject. Phần sau trình bày các lựa chọn.

### Tại sao không viết while(channel.isWritable())?

Dù `isWritable()` đang true, việc phát hàng nghìn messages trong một callback sẽ giữ EventLoop quá lâu. Producer có thể ngốn CPU để encode/allocate trước khi Netty cập nhật trạng thái, đồng thời khiến các Channel khác trên cùng EventLoop bị trễ.

Ở ví dụ, **mỗi tick chỉ phát tối đa một chunk**. Có thể phát một batch hữu hạn khi cần throughput, nhưng phải có giới hạn theo bytes/messages/time và kiểm tra lại writability sau một lượng công việc nhỏ.

### Sự kiện có thể xảy ra ngay trong lúc ghi

Khi `writeAndFlush(content)` thay đổi pending bytes, Netty có thể phát writability event trong quá trình xử lý. Vì `scheduledTick` đã được đặt null ở đầu tick, các nhánh `scheduleNext()` và `cancelTick()` không tạo song song nhiều timers theo điều kiện thông thường trên cùng EventLoop.

Nếu bạn thay thành đa luồng hoặc multi-producer, state machine phải được serial hóa về EventLoop hoặc dùng một bộ điều phối có concurrency contract rõ.

### Hai điều cần ghi nhớ về code mẫu

1. Nó phát **raw TCP bytes**, không phải protocol cho phép peer xác định ranh giới từng chunk. `CHUNK_BYTES = 1024` là lượng phát mỗi tick, TCP vẫn có thể hợp/gộp/chia reads.
2. Đây là demo sender liên tục khi Channel còn active. Production cần thêm admission policy, mục đích nghiệp vụ, authentication/TLS khi phù hợp và giới hạn tổng số accepted Channels.

## 10. ServerBootstrap: bật watermarks cho mỗi accepted Channel

Phần code sau ghép handler ở mục 9 thành một TCP server có thể khởi chạy khi có dependency Netty 4.1.x phù hợp.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class WatermarkDemoServer {

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            "paced-producer",
                            new PacedSendHandler());
                    }
                });

            Channel server = bootstrap.bind(9000)
                .sync().channel();

            System.out.println("Listening on TCP 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### Cách quan sát ví dụ

Một TCP client có thể kết nối và đọc chậm, rồi dừng đọc tạm thời để gây áp lực outbound. Tuy nhiên, demo phát 1 KiB mỗi 10 ms, tương đương khoảng 100 KiB/s, nên trên loopback hoặc mạng nhanh chưa chắc đạt high watermark. Đây là hành vi bình thường.

Để thử tải có kiểm soát, bạn có thể:

- Dùng một client test chủ động **không đọc** trong một thời gian ngắn.
- Giảm watermarks trong môi trường test hoặc tăng tốc độ phát có giới hạn.
- Quan sát số lần event writable → unwritable → writable.
- Kiểm tra direct memory, pending bytes, EventLoop latency.
- Kết thúc test theo deadline và đóng sockets.

Không tăng tốc gửi đến mức mất kiểm soát trên hệ thống production chỉ để “ép” event xảy ra.

### Vì sao closeFuture.sync() không mâu thuẫn quy tắc không blocking?

`main()` là thread quản lý vòng đời, không phải I/O EventLoop. Blocking chờ server đóng trên thread này là một mẫu phổ biến. Ngược lại, không gọi `sync()`/`await()` trong `channelActive()`, `channelWritabilityChanged()` hoặc callback write future.

## 11. Flow control trong ứng dụng: đừng tạo queue không giới hạn

Không phải producer nào cũng có thể không tạo dữ liệu. Với chat, billing, CDC hoặc outbound RPC replies, dữ liệu có thể đã tồn tại trước khi Channel tạm thời unwritable.

Một kiến trúc thực tế:

~~~text
Upstream event source
         |
         v
Admission / bounded queue
         |       |
         |       +-- overflow -> reject / drop / persist / retry policy
         v
Per-channel send scheduler
         |
         +-- channel.isWritable()?
                 |
                 +-- false -> pause, giữ backlog dưới quota
                 |
                 +-- true  -> drain có giới hạn số messages/bytes
                                  |
                                  v
                              Channel.write(...)
                                  |
                                flush()
~~~

### Những invariants nên bắt buộc

- `maxQueuedMessages` và `maxQueuedBytes` được thiết lập đồng thời.
- Một message bị reject/cancel không bị giữ lại vô hạn.
- Nếu queue lưu `ByteBuf`/`ByteBufHolder` thì queue có owner release rõ.
- Khi Channel chuyển writable trở lại, chỉ drain một **burst có hạn mức**; tránh monopolize EventLoop.
- Khi Channel đóng, fail hoặc chuyển giao các tasks chưa gửi theo policy, và release những buffers do queue sở hữu.
- Đừng để user callback blocking chạy trong `channelWritabilityChanged()`.
- Nếu upstream là nguồn không thể pause, cần load shedding, durable queue hoặc chấp nhận disconnect.

### Pseudocode kiểm soát backlog

~~~text
onOffer(message):
    if closing:
        rejectOrRelease(message)
        return
    if queuedBytes + messageSize > maxQueuedBytes:
        rejectOrRelease(message)
        return
    enqueueOwnedMessage(message)
    if channel.isWritable:
        scheduleDrain()

onChannelWritabilityChanged():
    if channel.isWritable:
        scheduleDrain()
    else:
        pauseDrain()
    propagateEvent()

drain():
    sentBytes = 0
    while channel.isWritable AND queue not empty:
        if sentBytes >= maxBurstBytes:
            scheduleLaterDrain()
            break

        message = dequeue()         // queue relinquishes ownership
        channel.write(message)      // outbound pipeline owns message
        sentBytes += messageSize

    channel.flush()

onChannelInactive():
    for message in queue:
        releaseOwnedMessage(message)
    failPendingApplicationFutures()
    cancelDrainTimer()
~~~

Đây là **pseudocode**, chưa phải Java API. Điểm tinh tế: với dữ liệu đã có sẵn, tạm dừng chỉ có nghĩa **ngừng chuyển thêm từ queue ứng dụng sang outbound buffer**, không tự trả ngược messages đã write cho producer.

### Tránh vòng lặp drain không giới hạn

Pseudocode có `while` nhưng nó bị giới hạn bằng `maxBurstBytes`. Nếu chuyển thành Java, bổ sung max số messages và max thời gian xử lý mỗi run; không để một hàng nghìn message 0-byte lách qua budget bytes và chặn EventLoop.

## 12. Batching: write nhiều lần, flush một lần

Một lệnh `writeAndFlush()` cho mỗi message nhỏ tạo overhead có thể đáng kể. Với data stream hiệu năng cao, có thể gom một số writes rồi flush:

~~~java
int sentBytes = 0;
int sentMessages = 0;

while (channel.isActive() &&
        channel.isWritable() &&
        sentBytes < MAX_BURST_BYTES &&
        sentMessages < MAX_BURST_MESSAGES &&
        !pendingQueue.isEmpty()) {

    OutboundMessage next = pendingQueue.poll();

    // Queue relinquishes ownership; encoder/pipeline nhận object.
    channel.write(next.message());

    sentBytes += next.estimatedBytes();
    sentMessages++;
}

channel.flush();
~~~

Đây là đoạn minh họa thuộc một class có `MAX_BURST_BYTES`, `MAX_BURST_MESSAGES`, `pendingQueue` và `OutboundMessage` do ứng dụng định nghĩa. Cần thêm try/finally/rejection cleanup theo ownership trong triển khai thật.

### Các giới hạn của batching

- Không giữ flush đến “khi nào đủ 1 MiB” nếu traffic thưa; đặt flush deadline.
- Không tạo queue vô hạn để cải thiện throughput.
- Không dùng `ChannelFuture.sync()` chờ từng write trong EventLoop.
- Không nghĩ `flush()` là peer ACK; nó chỉ thúc đẩy pipeline/transport write.
- Không dùng batching làm lý do bỏ qua `isWritable()` và per-message byte limits.

### Có thể gửi byte điều khiển khi Channel không writable?

Trong một số protocol, close/error/heartbeat/control messages vẫn cần cơ hội đi qua pipeline khi dữ liệu lớn đang chờ. Nhưng Netty watermarks không phân loại ưu tiên messages tự động. Nếu muốn ưu tiên, phải thiết kế queue policy và giới hạn cho control traffic; tiếp tục write vô hạn “vì là control” vẫn có thể làm memory exhaustion.

## 13. Số liệu quan sát: writability không phải chính xác số byte đang kẹt

Watermarks dựa trên **outbound pending size accounting**, có thể bao gồm overhead cho từng message và những ước lượng của Netty. Đây không phải tổng byte của toàn bộ socket/send path.

Ví dụ, nếu bạn enqueue 1.000 ByteBuf rất nhỏ, tổng pending size có thể lớn hơn nhiều so với chỉ 1.000 × readableBytes vì có overhead. Nếu encoder chuyển một object lớn thành nhiều buffers, số pending có thể thay đổi trong quá trình encode/write.

Do đó:

- Đừng viết assertion “64.000 bytes payload → `isWritable()` phải false chính xác tại byte 64.001”.
- Dùng high/low với khoảng đủ lớn và ngưỡng phù hợp message sizes.
- Test chuyển trạng thái bằng một write đủ lớn để vượt high rõ ràng.
- Nếu cần quota byte nghiệp vụ chính xác, duy trì counter riêng với định nghĩa byte rõ và giải phóng cùng lifecycle.

### Tương tác với socket send buffer

Kernel socket send buffer được quản lý bởi hệ điều hành. Channel có thể writable theo trạng thái Netty nhưng socket tạm thời không gửi hết dữ liệu; các writes tiếp theo sẽ được transport xử lý bất đồng bộ.

Ngược lại, kernel buffer có thể có chỗ trống nhưng một user-defined writability flag vẫn khiến `Channel.isWritable()` false.

`ChannelOption.SO_SNDBUF`, `WRITE_BUFFER_WATER_MARK` và application queue bytes là **ba cấu hình khác nhau**; tăng một cái không có nghĩa ba cái đều tăng an toàn.

## 14. ByteBuf ownership khi producer bị pause

Backpressure không thay đổi quy tắc reference counting.

### Tạo và viết ngay

~~~java
ByteBuf bytes = ctx.alloc().buffer(1024);
bytes.writeZero(1024);

ctx.writeAndFlush(bytes);

// Không bytes.release() ở đây:
// outbound pipeline đã nhận ownership.
~~~

### Tạo rồi quyết định không write

~~~java
ByteBuf bytes = ctx.alloc().buffer(1024);
bytes.writeZero(1024);

if (!ctx.channel().isActive() ||
        !ctx.channel().isWritable()) {

    bytes.release(); // Application chưa bàn giao message.
    return;
}

ctx.writeAndFlush(bytes); // Bàn giao ownership.
~~~

Cách tốt hơn là **kiểm tra Channel trước khi allocate** như ví dụ `PacedSendHandler`. Tuy nhiên, sau kiểm tra trạng thái có thể đổi; vì vậy mọi write failure vẫn phải được xử lý qua Future/close policy.

### Tạo rồi cất trong queue

Nếu một bounded queue giữ `ByteBuf` trong lúc Channel unwritable, **queue sở hữu reference đó** cho tới khi:

- Queue dequeue rồi bàn giao vào `channel.write(...)`.
- Message bị reject/cancel/expire → queue release.
- Channel close/handler removed → queue dọn mọi reference chưa bàn giao.

Đừng giữ `ByteBuf` trong queue rồi đồng thời để một `SimpleChannelInboundHandler` auto-release nó khi callback kết thúc mà không retain/copy. Ngoài ra, `duplicate()` hoặc `slice()` không tự tạo reference độc lập; dùng `retainedDuplicate()`, `retainedSlice()` hoặc `copy()` khi cần lưu qua callback.

### Sự kiện unwritable không có nghĩa release outbound bytes

Những messages đã được `channel.write()` bàn giao thuộc outbound pipeline. Application **không** được tự giải phóng chúng chỉ vì nhận event `isWritable() == false`; đó là double release/use-after-release. Application chỉ dọn references thuộc queue/callback mà mình còn sở hữu.

## 15. Inbound và outbound backpressure là hai vấn đề khác nhau

`isWritable()` chủ yếu giúp điều tiết **outbound**: dữ liệu ứng dụng đang muốn gửi ra Channel. Với **inbound**, ứng dụng có thể cần giảm lượng dữ liệu mà Channel đọc vào khi không đủ sức xử lý.

Trong Netty, một cơ chế liên quan là:

~~~java
channel.config().setAutoRead(false); // Tạm dừng tự động read.
channel.config().setAutoRead(true);  // Cho phép tự động read tiếp.
~~~

Hai lời gọi trên thay đổi cấu hình tương ứng với `ChannelOption.AUTO_READ` trên Channel. Tuy nhiên, **không** mặc định “cứ outbound unwritable thì luôn setAutoRead(false)” trên mọi server:

- Inbound có thể chứa ACK/heartbeat/command cần được xử lý để giải phóng áp lực.
- `setAutoRead(false)` ảnh hưởng nhận inbound bytes ở transport, không xóa queued outbound writes.
- Codec có thể đã giữ một phần inbound ByteBuf/HTTP body.
- Nếu không có đường resume, Channel có thể bị treo lâu.
- Một handler khác có thể đang tạm dừng đọc vì quota hoặc authorization; bật lại tự động sẽ phá chính sách đó.
- Những bytes đã được đọc/đang chờ dispatch vẫn có thể tới handler sau khi gọi `setAutoRead(false)`.

### Ví dụ hợp lý: proxy TCP relay giữa hai Channel

Một TCP proxy có upstream Channel (đọc từ client) và downstream Channel (gửi tới backend). Nếu downstream không writable, proxy nên tạm dừng đọc **upstream** để không tạo vô hạn dữ liệu phải chuyển tiếp:

~~~text
Client
   |
   v
Upstream Channel --read ByteBuf--> RelayHandler
                                      |
                                      v
                               Downstream Channel
                                      |
                                 isWritable?
                                /           \
                              true          false
                               |               |
                          tiếp tục đọc    pause upstream reads
                                               |
                                  downstream trở lại writable
                                               |
                                          resume upstream
~~~

Một phác thảo callback trên **downstream Channel**:

~~~java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    boolean downstreamWritable =
        ctx.channel().isActive() && ctx.channel().isWritable();

    // upstream có thể ở EventLoop khác.
    upstream.eventLoop().execute(() -> {
        if (!upstream.isActive()) {
            return;
        }

        // Chỉ resume khi toàn bộ điều kiện khác cũng đã thỏa.
        boolean allowRead =
            downstreamWritable && applicationAllowsRead();

        upstream.config().setAutoRead(allowRead);
    });

    ctx.fireChannelWritabilityChanged();
}
~~~

Đây là **đoạn method minh họa**, không phải class relay hoàn chỉnh. `upstream` và `applicationAllowsRead()` là state do ứng dụng quản lý; cần đồng bộ hóa update policy về đúng EventLoop của upstream, xử lý queue/cancellation và bảo đảm không có handler khác điều chỉnh `AUTO_READ` trái ngược.

### Ownership khi relay

Nếu relay nhận `ByteBuf` và đã bàn giao nó bằng `downstream.writeAndFlush(msg)`, outbound pipeline của downstream sở hữu reference đó. Relay không release thêm. Nếu downstream đã đóng và message bị drop **trước handoff**, relay phải `ReferenceCountUtil.release(msg)`.

Ngay cả khi tạm dừng inbound read, vẫn có thể có dữ liệu đến trong lúc tín hiệu pause được áp dụng; cần giới hạn lượng pending transfer/buffer hoặc thực hiện close/reject theo policy.

## 16. Các lớp giao thức phía trên TCP

Backpressure phải được áp dụng ở đúng ranh giới. Tín hiệu `Channel.isWritable()` rất hữu ích, nhưng không thay toàn bộ flow-control mechanisms của các giao thức cao hơn.

### TLS với SslHandler

~~~text
Business bytes
      |
      v
Application encoder
      |
      v
SslHandler (TLS records / encryption)
      |
      v
TCP outbound transport
~~~

TLS có thêm overhead, buffer và handshake state. App payload 16 KiB không nhất thiết tạo ra đúng 16 KiB pending transport bytes. Khi kết nối TLS chưa handshake xong, không dùng `isWritable() == true` làm bằng chứng gửi secret data an toàn. Phải chờ `SslHandler.handshakeFuture()` và xác thực/authorization phù hợp.

Ngoài ra, một `ChannelFuture` báo write success không đồng nghĩa peer đã xử lý một request hoặc ghi dữ liệu xuống storage.

### HTTP/1.1 streaming

Một server trả response 100 MiB không nên dựng `FullHttpResponse` 100 MiB rồi gọi writeAndFlush một lần chỉ vì Channel đang writable. Nên streaming bằng các `HttpContent` chunks, có max chunk size, write buffer watermarks và producer resume policy.

Nếu dùng `ChunkedWriteHandler`/`ChunkedInput`, cần hiểu cơ chế ghi/tiếp tục của handler theo Netty version, không thêm producer song song không giới hạn.

### HTTP/2 multiplexing

HTTP/2 có flow-control windows ở **stream** và **connection**. Một parent TCP Channel writable không chứng minh mọi HTTP/2 stream đều có room trong flow-control window. Nếu dùng `Http2MultiplexHandler` và child stream Channels, kiểm tra writability của **Channel nơi ghi stream data** và các tín hiệu flow-control phù hợp; không suy ra chỉ từ parent SocketChannel.

~~~text
Multiple HTTP/2 streams
  stream A -----\
  stream B ------> HTTP/2 connection flow control
  stream C -----/                |
                               TCP Channel outbound buffer
                                      |
                                  Network
~~~

Tương tự, một stream non-writable có thể do cơ chế stream scheduling/window, không chỉ TCP high watermark. Các cờ user-defined writability có thể làm Channel false mà `bytesBeforeWritable()` không phản ánh đầy đủ nguyên nhân.

### WebSocket lâu dài

Với WebSocket, server có thể tiếp tục tạo `TextWebSocketFrame`/`BinaryWebSocketFrame` rất nhanh. Dùng `isWritable()` để pause outbound producer hoặc áp dụng slow-client policy. Nhưng cần thêm:

- Max frame/message size, fragmentation policy và compression limits.
- Per-Channel queued-message quota.
- Ping/Pong/close behavior đúng RFC.
- Rate limit và deadline.
- App-level ACK nếu cần đảm bảo xử lý message.

Không coi watermark là quota của inbound WebSocket fragments; hai hướng dữ liệu khác nhau.

### UDP và DatagramChannel

UDP không cung cấp TCP-style reliable byte stream. Dù Netty Channel có writability signals theo transport, nó không tự cung cấp cơ chế điều tiết đáng tin kiểu TCP acknowledgement hay một flow-controlled stream. Khi ứng dụng gửi UDP datagrams, vẫn cần rate limiting, queue budget, handling loss và policy retry/ACK nếu giao thức ứng dụng yêu cầu.

## 17. Mối liên hệ giữa writability event và write Future

Một producer thường cần cả **tín hiệu tổng thể** và **kết quả từng thao tác ghi**:

| Thành phần | Câu hỏi trả lời |
| --- | --- |
| `channel.isWritable()` | Hiện có nên tạo thêm outbound load không? |
| `channelWritabilityChanged()` | Khi nào nên điều chỉnh producer do state thay đổi? |
| `ChannelFuture` của `write()` | Thao tác write riêng lẻ thành công hay thất bại? |
| `Channel.closeFuture()` | Channel đã đóng chưa? |
| Application ACK/response | Peer đã xử lý nghiệp vụ chưa? |

Ví dụ xử lý lỗi write:

~~~java
ctx.writeAndFlush(payload).addListener(
    (ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            recordWriteFailure(future.cause());
            ctx.close();
        }
    });
~~~

`recordWriteFailure(...)` là hàm metrics/logging không blocking do ứng dụng cung cấp. Nếu `payload` đã bàn giao cho Netty, không release lại trong listener này.

### Write futures có thể hoàn tất khi socket chưa được peer đọc

Ví dụ kernel chấp nhận bytes từ Netty nhưng peer application vẫn chưa đọc hoặc đã gặp lỗi sau đó. Future thành công không phải **end-to-end delivery guarantee**.

Nếu nghiệp vụ yêu cầu “đã ghi order” hoặc “đã nhận event”, phải có response/ACK, timeout, idempotency và replay/retry policy riêng.

### Tránh gắn quá nhiều listeners nặng

Mỗi write future có callback chạy trên executor liên quan, thường là EventLoop. Nếu một handler ghi 1 triệu messages và gắn listeners làm JSON/log/blocking I/O, EventLoop có thể bị nghẽn ngay cả khi `isWritable()` điều tiết outbound buffer. Nên aggregate metrics hoặc offload các việc nặng.

## 18. EmbeddedChannel: kiểm tra writable → unwritable → writable

Một cách kiểm thử có tính quyết định hơn việc “đợi client chậm” là dùng `EmbeddedChannel` và **giữ một write chưa flush**. Khi outbound pending bytes vượt high watermark, trạng thái Channel chuyển unwritable. Sau khi flush được xử lý, pending bytes giảm và Channel trở lại writable.

### Test Java không cần socket

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.ArrayList;
import java.util.List;

public final class WritabilityTransitionEmbeddedTest {

    private static final class Probe
            extends ChannelInboundHandlerAdapter {

        final List<Boolean> changes = new ArrayList<>();

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) throws Exception {

            changes.add(ctx.channel().isWritable());

            // Không nuốt event; cho handler downstream nhận.
            ctx.fireChannelWritabilityChanged();
        }
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Probe probe = new Probe();
        EmbeddedChannel channel = new EmbeddedChannel(probe);

        channel.config().setWriteBufferWaterMark(
            new WriteBufferWaterMark(256, 512));

        try {
            check(channel.isWritable(), "Initially writable");

            ByteBuf big = Unpooled.buffer(4096);
            big.writeZero(4096);

            // write KHÔNG flush: pending bytes được giữ lại.
            channel.write(big);
            channel.runPendingTasks();

            check(!channel.isWritable(),
                "Expected unwritable after pending > high");
            check(probe.changes.contains(Boolean.FALSE),
                "Expected writability-changed(false) event");

            // EmbeddedChannel xử lý outbound queue khi flush.
            channel.flush();
            channel.runPendingTasks();

            check(channel.isWritable(),
                "Expected writable after pending drained");
            check(probe.changes.contains(Boolean.TRUE),
                "Expected writability-changed(true) event");

            // Test sở hữu outbound bytes sau readOutbound.
            Object sent;
            int buffers = 0;

            while ((sent = channel.readOutbound()) != null) {
                check(sent instanceof ByteBuf,
                    "Expected outbound ByteBuf");

                ByteBuf bytes = (ByteBuf) sent;
                try {
                    check(bytes.readableBytes() > 0,
                        "Empty outbound buffer");
                    buffers++;
                } finally {
                    bytes.release();
                }
            }

            check(buffers > 0, "Expected encoded output");
        } finally {
            channel.finishAndReleaseAll();
        }

        System.out.println(
            "PASS: writable -> unwritable -> writable");
    }
}
~~~

### Điều test này thực sự chứng minh

- Watermark 256/512 khiến một unflushed 4 KiB pending message vượt high rõ ràng.
- `Channel.isWritable()` chuyển false và callback được phát.
- Flush qua EmbeddedChannel làm pending outbound writes được xử lý.
- `Channel.isWritable()` trở lại true và callback được phát lần nữa.
- Test dọn các outbound `ByteBuf` sau `readOutbound()`.

**Lưu ý:** Test này dựa trên hành vi `EmbeddedChannel` của Netty 4.x khi `write()` được gọi nhưng chưa `flush()`. Nếu chỉ dùng `writeOutbound(...)` (có thể flush trong helper) rồi kiểm tra ngay, không chắc bắt được trạng thái unwritable trung gian vì pending bytes đã được dọn quá nhanh.

Test không chứng minh một TCP peer thật bị nghẽn hoặc xử lý backpressure đúng dưới tải; cần integration/load tests riêng.

### Không assert đúng số pending bytes từ ByteBuf payload

Netty có thể cộng overhead cho pending message; test cố tình gửi 4 KiB với high 512 bytes thay vì tính chính xác từng byte ở ngưỡng. Điều cần test là **state transition** và callback, không phải giả định internal accounting không thay đổi qua versions.

## 19. Các kiểm thử biên khác cần có

Unit test trong phần 18 là một bước khởi đầu. Để bảo đảm ứng dụng phản ứng đúng với quá tải, cần kiểm thử **producer state machine** và **queue lifecycle**, không chỉ kiểm tra flag.

| Trường hợp | Kỳ vọng |
| --- | --- |
| Channel ban đầu writable | Producer tạo tối đa một bounded tick như thiết kế |
| Pending outbound vượt high | `isWritable() == false`; producer ngừng sinh dữ liệu |
| Pending giảm nhưng còn trên low | Không resume chỉ vì đã thấp hơn high |
| Pending giảm dưới low | Event writable trở lại, producer tiếp tục |
| Event được một handler nhận | Handler downstream vẫn nhận nếu event được propagate |
| Hai writability callbacks liên tiếp | Không tạo hai timers/worker loops song song |
| Channel inactive khi timer đã lên lịch | Timer bị cancel; không write sau close |
| Handler bị gỡ giữa callback | Cleanup không giữ nguồn phát còn chạy |
| Một write future fail | Log/metrics và close/retry policy phù hợp |
| Channel writable nhưng queue nghiệp vụ đã đầy | Admission vẫn reject/throttle |
| Queue chứa ByteBuf rồi Channel close | Release toàn bộ retained/owned ByteBuf chưa handoff |
| Queue chứa message đã write | Không release reference đã bàn giao lần hai |
| Client ngừng đọc trên TCP thật | Không tăng pending app queue/direct memory vô hạn |
| Nhiều connections cùng chậm | Global capacity/lifetime/rate policy còn hiệu lực |
| HTTP/2 một stream bị nghẽn | Không đồng nhất child stream với parent TCP Channel |
| TLS handshake chưa xong | Không gửi secret data chỉ vì Channel writable |
| AUTO_READ bị policy khác pause | Writability event không bật read trái policy |

### Kiểm tra hysteresis chứ không chỉ một lần đảo trạng thái

Một test nâng cao có thể đặt low = 1 KiB, high = 4 KiB, rồi tạo các writes chưa flush với số bytes đủ lớn để vượt high. Sau đó, kiểm soát việc flush/drain theo bước. Bảo đảm Channel không dao động state bất thường khi pending còn trong vùng high–low.

Khi test Netty internals, đừng hardcode exact pending byte counts nếu version có accounting overhead. Với `EmbeddedChannel`, flush thường dọn rất nhanh, nên test hysteresis chi tiết có thể cần một transport/test harness kiểm soát partial writes thay vì chỉ một EmbeddedChannel.writeOutbound.

### Test fairness của nhiều producer

Nếu một Channel có nhiều nguồn write khác nhau:

- Producer A dùng isWritable để pause.
- Producer B tiếp tục write mà không giới hạn.
- Kết quả có thể vẫn OOM hoặc Channel liên tục unwritable.

Điều tiết phải áp dụng cho **tất cả outbound producers** hoặc đi qua một shared outbound scheduler per Channel. Đừng coi việc sửa một handler là đủ nếu handler khác vẫn bơm vô hạn.

## 20. Thử nghiệm thực tế với slow consumer

Watermark hoạt động tốt nhất khi được quan sát trong điều kiện một peer đọc chậm thật. Một thí nghiệm có kiểm soát:

1. Chạy TCP server có watermark và metrics trong môi trường test.
2. Kết nối một client đã được phép kiểm thử.
3. Cho client đọc ổn định trong vài giây.
4. Tạm thời làm client ngừng đọc mà **không** đóng socket.
5. Quan sát `isWritable()` chuyển false khi outbound pending vượt high.
6. Xác minh tốc độ tạo payload/queue size của producer giảm hoặc dừng.
7. Cho client tiếp tục đọc.
8. Quan sát event writable trở lại và producer resume.
9. Kiểm tra pending memory giảm, write futures/requests được xử lý.
10. Đóng cả hai đầu và xác minh timers, retained buffers, queues đã dọn.

Nếu loopback quá nhanh và không tạo áp lực, có thể dùng proxy/network emulator trong môi trường test để giới hạn băng thông/RTT hoặc client có recv buffer hạn chế. Không suy ra hành vi production từ một test loopback với độ trễ gần bằng 0.

### Những phép đo nên lấy

| Metric | Tác dụng |
| --- | --- |
| Writability transitions false/true | Có thực sự chạm high/low? |
| Tổng thời gian Channel unwritable | Client chậm trong bao lâu? |
| App pending queue bytes/messages | Có tích lũy ngoài Netty buffer không? |
| Bytes scheduled/sent per Channel | Producer giảm tốc đúng không? |
| Write future latency/errors | Việc gửi bị trì hoãn hoặc thất bại thế nào? |
| Channel active count | Bao nhiêu clients đang tạo tải đồng thời? |
| EventLoop lag | Producer/handlers có chặn EventLoop không? |
| Allocated direct/heap memory | Áp lực allocator trên toàn process |
| Dropped/coalesced/rejected messages | Policy overload có được thực thi? |
| Client disconnects/idle timeouts | Slow consumer có bị đóng đúng chính sách? |

Không nên ghi cả payload/tenant ID có cardinality không giới hạn vào metric labels. Có thể log channel ID hoặc correlation ID có kiểm soát cho phân tích sự cố.

### Direct memory không giảm ngay sau release chưa chắc là leak

Netty pooled allocator có thể giữ memory để tái sử dụng. Kết luận leak phải dựa vào ownership/refcount, pending queue growth, leak detector và thời gian sử dụng thực tế, không chỉ nhìn RSS/direct memory một lần.

## 21. Backpressure, rate limit và load shedding: ba lớp bảo vệ khác nhau

**Backpressure** là phản ứng khi downstream hiện không đủ khả năng nhận thêm dữ liệu.

**Rate limiting** chủ động giới hạn tốc độ, ví dụ tối đa 100 messages/s, ngay cả khi Channel vẫn writable.

**Load shedding** chủ động từ chối/giảm tải khi hệ thống vượt capacity, ví dụ server đang quá nhiều connections hoặc worker queue gần đầy.

| Bảo vệ | Tín hiệu | Ví dụ hành động |
| --- | --- | --- |
| Outbound backpressure | `!channel.isWritable()` | Pause producer, không drain backlog |
| Rate limit | Bytes/s hoặc messages/s quá quota | Delay/reject/coalesce messages |
| Queue admission | App queued bytes vượt cap | Reject/dead-letter/persist |
| Backend overload | Executor/database saturated | Shed load, trả lỗi, giảm concurrency |
| Global memory budget | Pending buffers nhiều Channels quá lớn | Hạn chế connections/in-flight |
| Read-side backpressure | Consumer không kịp xử lý inbound | Bounded queue, điều phối AUTO_READ |

### Ví dụ capacity theo số connections

Giả sử có 10.000 client Channels và mỗi Channel đặt high watermark **64 KiB**. Chỉ riêng phép nhân 10.000 × 64 KiB đã tương đương khoảng **625 MiB**. Nhưng watermark **không phải hard cap**, nên bộ nhớ thực có thể cao hơn do messages lớn, overhead, TLS, buffers trong OS và queues của application.

Do đó một watermark có vẻ nhỏ trên mỗi Channel có thể tạo tổng áp lực lớn khi số clients tăng. Cần tính **global budget** và đo ở workload thật.

### Chọn chính sách overflow theo loại dữ liệu

| Dữ liệu | Khi queue đầy |
| --- | --- |
| Live telemetry | Có thể sample/drop/coalesce |
| Presence/typing | Giữ trạng thái mới nhất |
| Thông báo không cần đảm bảo giao | Drop có metrics |
| Transaction event bắt buộc xử lý | Durable queue hoặc reject upstream |
| RPC response | Fail/timeout request hoặc đóng connection theo policy |
| Audit/security event | Không bỏ âm thầm; dùng storage/channel có capacity rõ |

Một response của giao dịch không được tự drop chỉ vì producer nhận `isWritable() == false`. Điều tiết có thể đồng nghĩa làm chậm request intake, trả overload error hoặc đóng kết nối khi không còn khả năng phục vụ, tùy SLA.

## 22. Những sai lầm thường gặp với isWritable và writabilityChanged

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra `isWritable()` một lần khi connect | Không phản ứng lúc áp lực thay đổi | Kiểm tra mỗi bounded tick và callback event |
| Chỉ đợi event trước khi gửi lần đầu | Không có event nếu trạng thái ban đầu writable | Khởi động producer trong channelActive/READY |
| Không gọi `ctx.fireChannelWritabilityChanged()` | Handler downstream không nhận event | Propagate khi không cố tình consume |
| Dùng `while(!channel.isWritable()) {}` | Busy-spin EventLoop | Pause và chờ callback |
| Dùng `Thread.sleep()` để đợi writable | Chặn mọi Channel chia sẻ EventLoop | Schedule async, return callback |
| Gọi `writeAndFlush()` vô hạn dù false | Buffer/direct memory tiếp tục tăng | Ngừng tạo/drain, áp dụng quota |
| Nghĩ `isWritable() == true` có nghĩa peer ACK | Retry/commit logic sai | Application ACK/response riêng |
| Nghĩ high watermark là hard memory cap | Một message khổng lồ vẫn vượt cap | Max frame/message/burst/queue bytes |
| High và low bằng nhau hoặc gần nhau | Trạng thái dễ dao động | Chọn hysteresis hợp workload |
| Dùng exact readableBytes để đo pending internal | Assertions sai do overhead/codec | Test transitions, đo quota riêng |
| Đặt `option(...)` trên parent thay vì `childOption(...)` | Accepted Channels không được cấu hình như ý | Cấu hình childOption |
| Đặt watermarks quá lớn cho hàng chục nghìn peers | Tổng pending memory quá cao | Global memory budget và tuning |
| Bật `AUTO_READ=false` mà quên bật lại | Kết nối không tiến triển | Policy resume rõ, kiểm thử |
| Bật AUTO_READ=true bất chấp policy khác | Bypass auth/quota/inbound protection | Phối hợp các điều kiện read |
| Mỗi handler giữ một queue riêng không giới hạn | Memory tăng dù transport false | Shared bounded scheduler/admission |
| Dùng `duplicate()` cho buffer lưu async | Use-after-release | copy/retainedDuplicate |
| Release ByteBuf sau `writeAndFlush` | Double release | Outbound pipeline sở hữu |
| Không dọn queued ByteBuf khi Channel close | Memory leak | Cleanup theo owner và lifecycle |
| Gọi blocking backend trong event callback | EventLoop lag | Async worker/DTO, bounded queue |
| Bỏ qua write future failures | Silently lost messages | Listener + error policy |
| Xử lý parent HTTP/2 writable như mọi stream đều writable | Bỏ qua stream flow control | Kiểm tra per-stream/connection signals |
| Đo `EmbeddedChannel.writeOutbound` rồi thấy luôn true | Flush quá nhanh, bỏ lỡ trạng thái | Dùng unflushed write hoặc controlled transport |
| Gửi raw ByteBuf nhưng quên protocol framing | Peer không tách được messages | Thiết kế decoder/encoder ứng dụng |
| Không đo thời gian unwritable | Khó phân biệt slow client và bug producer | Emit transition/duration metrics |

## 23. Tình huống thiết kế: server live dashboard nhiều clients

**Bối cảnh:** một service Netty phát số liệu realtime cho 20.000 kết nối. Có clients trên LAN đọc nhanh và clients mạng di động có nhiều thời điểm đọc rất chậm. Mỗi client hiển thị **snapshot trạng thái mới nhất**, không yêu cầu nhận mọi snapshot lịch sử.

### Thiết kế nên chọn

- Không enqueue một snapshot mới cho mọi client bất kể `isWritable()`.
- Mỗi client chỉ giữ **snapshot mới nhất chưa gửi** hoặc lưu ID để tái tạo snapshot khi có capacity.
- Đặt watermark low/high phù hợp kích thước frame/snapshot.
- Khi unwritable, pause producer dành cho client đó; những clients khác vẫn phục vụ.
- Khi writable trở lại, phát snapshot mới nhất theo bounded budget.
- Đặt maximum pending seconds; peer quá chậm có thể bị disconnect.
- Áp dụng hạn mức global connections, CPU encode, per-tenant bytes/s và tổng outbound memory.
- Nếu dùng WebSocket, còn cần max frame/message length và proper close/control handling.

### Tại sao không lưu toàn bộ lịch sử vào memory của Channel?

Nếu mỗi client nhận 100 snapshots/s và phải lưu chờ trong một phút, đó là 6.000 snapshots trên một Channel. Với 20.000 clients, backlog có thể lên đến hàng trăm triệu objects. Trong khi dashboard chỉ cần **giá trị hiện tại**, lịch sử được lưu ở hệ thống dữ liệu riêng nếu sản phẩm yêu cầu.

### Nếu dữ liệu là tài chính bắt buộc không được mất?

Lúc đó chọn kiến trúc khác: data phải có journal/durable queue và consumer offsets, còn Channel chỉ là một delivery path. Khi Channel unwritable, source có thể pause hoặc disconnect; tiến độ phải được lưu để client reconnect/resume. Không nhầm TCP write future success với financial event đã được client xử lý.

## 24. Bài tập vận dụng

1. **`Channel.isWritable() == true` có nghĩa peer đã đọc mọi byte chưa?** Không. Nó là tín hiệu về outbound writability của Netty, không phải ACK của peer application.
2. **Vì sao cần high và low?** Để tạo hysteresis, tránh pause/resume dao động liên tục gần một ngưỡng.
3. **Một message 4 MiB được write khi high watermark 64 KiB. Có bị tự động cắt còn 64 KiB?** Không. Watermark không phải giới hạn kích thước message.
4. **Khi Channel từ writable chuyển unwritable, callback nào phát?** `channelWritabilityChanged()`; handler nên pause producer và propagate event khi thích hợp.
5. **Nếu handler không gọi `ctx.fireChannelWritabilityChanged()` thì sao?** Handlers downstream có thể không được thông báo thay đổi writability.
6. **Tại sao không đợi writable bằng Thread.sleep?** Nó chặn EventLoop và ngăn I/O của những Channel khác tiến triển.
7. **Khi Channel unwritable, có nên release những ByteBuf đã write vào outbound pipeline không?** Không. Chúng đã được bàn giao. Chỉ cleanup references mà application/queue còn sở hữu.
8. **Queue lưu ByteBuf nhưng Channel đóng trước khi dequeue. Ai release?** Queue/owner ứng dụng phải release.
9. **Producer chỉ hoạt động nếu có event writable lần đầu. Có sai không?** Có thể sai: trạng thái ban đầu đã writable nhưng không có event chuyển trạng thái. Khởi động ở channelActive/READY.
10. **`bytesBeforeUnwritable()` có phải số byte chính xác có thể write an toàn?** Không, chỉ là snapshot/ước lượng liên quan pending buffer và writability.
11. **`flush()` có đồng nghĩa peer xử lý dữ liệu không?** Không. Phải có application ACK/response nếu cần.
12. **Đặt childOption và option khác nhau ở đâu?** childOption dùng cho accepted child Channels; option áp dụng listening Channel.
13. **Nếu downstream proxy không writable, upstream nên làm gì?** Tạm dừng/giảm đọc upstream có kiểm soát, quota pending messages và resume khi downstream có capacity.
14. **Nếu client không đọc nhưng server vẫn tạo dữ liệu vào LinkedList vô hạn, watermark có cứu được không?** Không. Application queue không tự bị giới hạn bởi outbound watermark.
15. **Một HTTP/2 parent TCP Channel writable có nghĩa mọi stream đều gửi được không?** Không. HTTP/2 flow control ở stream và connection có thể giới hạn.
16. **Một WebSocket client chậm có thể nhận mọi notifications nếu server cứ writeAndFlush không?** Không được đảm bảo; cần bounded outbound queue và slow-client policy.
17. **Một EmbeddedChannel test gọi writeOutbound và luôn thấy writable. Tại sao?** Helper có thể flush và dọn pending bytes trước thời điểm kiểm tra; dùng unflushed write để quan sát state.
18. **Backpressure và rate limiting có giống nhau không?** Không. Backpressure phản ứng với downstream saturation; rate limit áp dụng quota tốc độ.
19. **Channel active nhưng writability false có phải đã đóng?** Không. Channel có thể đang chờ pending writes giảm.
20. **Nếu write future thành công, có thể xóa một transaction khỏi durable queue ngay không?** Chỉ khi business protocol/contract cho phép; thường cần application ACK/idempotency.

### Bài tập lập trình

**Bài A:** thay `PacedSendHandler` thành producer gửi frame định dạng length-prefixed 4 byte + payload. Vẫn giữ max 1 chunk/tick, không blocking và có cleanup timer.

**Bài B:** thêm metrics `writabilityTransitionsToFalse`, `writabilityTransitionsToTrue`, `totalPausedNanos`; kiểm tra không log mỗi tick làm EventLoop chậm.

**Bài C:** viết một `EmbeddedChannel` test dùng unflushed write để ép Channel unwritable và xác nhận hai handlers liên tiếp đều nhận event khi handler đầu propagate.

**Bài D:** triển khai bounded queue có `maxQueuedBytes` và `maxQueuedMessages`. Kiểm tra các trường hợp queue reject, Channel close và cancel một message trước write để không leak ByteBuf.

**Bài E:** triển khai proxy relay và xác minh `AUTO_READ` của upstream chỉ được resume khi downstream writable **và** policy ứng dụng cho phép.

## 25. Checklist triển khai isWritable và channelWritabilityChanged

- [ ] Cấu hình `WRITE_BUFFER_WATER_MARK` low/high phù hợp workload.
- [ ] Với server, đặt `childOption(...)` đúng cho accepted Channels.
- [ ] Hiểu high/low tạo hysteresis, watermark không phải hard cap.
- [ ] Khởi động producer ở trạng thái READY, không chỉ trông đợi event lần đầu.
- [ ] Trước mỗi bounded burst/tick, kiểm tra `isActive()` và `isWritable()`.
- [ ] Pause producer khi `isWritable() == false`.
- [ ] Resume producer khi writability event báo true và policy khác cũng cho phép.
- [ ] Propagate `ctx.fireChannelWritabilityChanged()` nếu handler không độc quyền consume.
- [ ] Không spin/sleep/await/sync trong EventLoop.
- [ ] Giới hạn messages/bytes/time trên mỗi drain burst.
- [ ] Dùng bounded queue có max bytes và max item count.
- [ ] Có reject/drop/coalesce/persist policy theo semantics nghiệp vụ.
- [ ] Release ByteBuf chưa write khi queue reject/cancel/close.
- [ ] Không release ByteBuf đã bàn giao vào write pipeline.
- [ ] Ghi nhận write future failures và cleanup pending app requests.
- [ ] Có handlerRemoved/channelInactive cleanup cho timer và producer.
- [ ] Không dùng `isWritable()` thay cho TLS handshake/authorization hoặc peer ACK.
- [ ] Nếu dùng `AUTO_READ`, có state controller chung và resume policy.
- [ ] Phân biệt inbound flow control, outbound backpressure và rate limiting.
- [ ] Kiểm tra per-stream flow control nếu sử dụng HTTP/2.
- [ ] Đặt riêng WebSocket frame/message limits và outbound queue budget.
- [ ] Theo dõi writability transitions, thời gian pause, queue bytes và EventLoop lag.
- [ ] Test EmbeddedChannel unflushed write/flush và cleanup ByteBuf.
- [ ] Chạy slow-consumer integration test, multi-client load test và shutdown test.

## 26. Tổng kết

`Channel.isWritable()` cho ứng dụng biết **tại thời điểm hiện tại**, Channel có thể tiếp nhận thêm outbound writes theo tín hiệu writability của Netty hay không. Khi lượng pending outbound writes vượt high watermark, Channel có thể chuyển unwritable. Sau khi pending giảm xuống dưới low watermark, Channel có thể writable trở lại; `channelWritabilityChanged()` thông báo sự chuyển trạng thái đó cho pipeline.

Tuy vậy, một ứng dụng an toàn không dừng ở việc kiểm tra boolean. Nó phải **ngừng tạo thêm dữ liệu khi bị nghẽn**, resume bằng callback, giới hạn burst/queue, xử lý write futures và quản lý vòng đời `ByteBuf`. Với nhiều connections, TLS, HTTP/2, WebSocket hoặc TCP relay, cần thêm per-stream flow control, inbound admission, memory budget và business semantics.

**Ghi nhớ:** **`isWritable()` là tín hiệu backpressure, không phải xác nhận peer đã nhận và không phải giới hạn bộ nhớ cứng.** Dùng `WRITE_BUFFER_WATER_MARK` để đặt high/low, `channelWritabilityChanged()` để pause/resume producer, và bounded queues cùng kiểm thử slow consumer để một kết nối chậm không làm nghẽn `EventLoop` hay cạn bộ nhớ của cả Netty service.


