# WriteBufferWaterMark với ngưỡng cao và ngưỡng thấp

## 1. Bối cảnh: khi bên gửi nhanh hơn bên nhận

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server bất đồng bộ với Netty qua TCP/UDP, sử dụng `EventLoop`, `Channel`, `ChannelPipeline`, codec, `ByteBuf` và reference counting. Một hệ thống gửi dữ liệu nhanh chưa chắc vận hành hiệu quả: nếu phía nhận hoặc mạng chậm, dữ liệu outbound có thể tích tụ trong bộ đệm của phía gửi.

Ví dụ, một server chat phát sự kiện tới 5.000 client. Phần lớn client đọc nhanh, nhưng một số kết nối di động có băng thông thấp. Nếu ứng dụng liên tục gọi `writeAndFlush(...)` cho các client chậm mà không giảm tốc, dữ liệu pending trên từng `Channel` tăng lên, gây áp lực lên heap/direct memory, làm tăng độ trễ, thậm chí dẫn tới `OutOfMemoryError`.

Netty cung cấp **`WriteBufferWaterMark`** để phát tín hiệu rằng lượng dữ liệu outbound đang chờ ghi đã vượt ngưỡng mong muốn. Cơ chế này nằm trong chủ đề **Kiểm soát tải** và là một phần quan trọng của backpressure. Nó giúp ứng dụng quyết định **tạm ngừng, làm chậm, xếp hàng có giới hạn hoặc từ chối** dữ liệu mới.

Sau bài học, người học có thể:

1. Phân biệt `WriteBufferWaterMark`, `ChannelOutboundBuffer`, bộ đệm kernel và khả năng tiêu thụ dữ liệu của peer.
2. Giải thích chính xác điều kiện chuyển trạng thái khi pending bytes vượt ngưỡng cao hoặc giảm dưới ngưỡng thấp.
3. Cấu hình watermark qua `ChannelOption.WRITE_BUFFER_WATER_MARK` và lắng nghe `channelWritabilityChanged(...)`.
4. Xây dựng producer có hàng đợi giới hạn, quản lý `ByteBuf` và xử lý viết bất đồng bộ.
5. Phối hợp `isWritable()` với `AUTO_READ` trong mô hình proxy/relay mà không tạo vòng lặp quá tải.
6. Kiểm thử chuyển trạng thái, giới hạn bộ nhớ và sự phục hồi sau khi socket có thể ghi tiếp.

## 2. WriteBufferWaterMark giải quyết vấn đề gì?

**`WriteBufferWaterMark`** gồm hai mức đo bằng byte:

- **Low watermark:** ngưỡng thấp, dưới đó `Channel` có thể trở lại trạng thái writable.
- **High watermark:** ngưỡng cao, trên đó `Channel` được đánh dấu unwritable để báo ứng dụng đang có quá nhiều dữ liệu outbound chờ xử lý.

Hãy xem ví dụ cấu hình:

```java
new WriteBufferWaterMark(32 * 1024, 64 * 1024);
```

Tức là đặt **low = 32 KiB**, **high = 64 KiB**. Khi pending outbound tăng **vượt 64 KiB**, Netty báo `isWritable() == false`; chỉ khi lượng pending giảm **xuống dưới 32 KiB**, trạng thái writable do watermark mới được phục hồi. Nếu pending nằm giữa hai ngưỡng, Netty duy trì trạng thái trước đó.

Hai ngưỡng tạo ra **hysteresis** (vùng trễ). Đây là cách tránh trạng thái writable/unwritable đổi liên tục quanh một ngưỡng duy nhất.

### 2.1. Watermark đo điều gì?

Ở mức TCP `Channel`, Netty theo dõi lượng byte ghi đang **pending trong outbound buffer** của Channel. Giá trị này dựa vào ước lượng kích thước message khi đưa vào pipeline outbound, có thể bao gồm phần overhead quản lý từng entry.

Watermark **không trực tiếp đo**:

- Tổng số byte đã được kernel nhận vào socket send buffer.
- Tổng số byte đang nằm trên mạng hoặc đã được peer nhận.
- Dữ liệu ứng dụng đang giữ trong `ArrayDeque`, broker, executor queue hoặc cache riêng.
- Tổng dữ liệu của tất cả `Channel` trong một server.
- Dung lượng còn trống của peer application.
- Chỉ số flow-control của HTTP/2 hoặc cửa sổ TCP phía bên kia.

Vì vậy, `isWritable() == true` là **tín hiệu về khả năng tiếp nhận thêm dữ liệu của outbound pipeline tại thời điểm quan sát**, không phải lời hứa rằng bên nhận đang xử lý tốt hoặc một lần `write(...)` sẽ hoàn tất ngay lập tức.

### 2.2. Dữ liệu di chuyển qua các vùng đệm

```text
Ứng dụng / producer
      │ (có thể có hàng đợi riêng)
      ▼
Encoder / các outbound handler
      │
      ▼
ChannelOutboundBuffer   <── WriteBufferWaterMark theo dõi pending bytes
      │
      ▼
Socket send buffer (kernel)
      │
      ▼
Mạng TCP / TLS records (nếu có)
      │
      ▼
Socket receive buffer phía client
      │
      ▼
Ứng dụng nhận
```

Dữ liệu có thể bị chậm ở bất kỳ vị trí nào. Watermark của Netty giúp kiểm soát một phần áp lực bộ nhớ **bên gửi**, nhưng cần kết hợp chính sách hàng đợi, timeout, chặn nguồn dữ liệu và giới hạn tổng tải.

> **Điểm mấu chốt:** Watermark không phải giới hạn cứng cho số byte có thể `write`. Netty vẫn cho phép mã ứng dụng tiếp tục ghi khi `Channel` đã unwritable; chính ứng dụng phải phản ứng với tín hiệu này.

## 3. Cơ chế ngưỡng cao và ngưỡng thấp

Giả sử gọi `P` là lượng outbound pending bytes mà Netty dùng để xét watermark, `L` là ngưỡng thấp và `H` là ngưỡng cao, với `L < H`.

- Khi **`P > H`**, Netty đặt cờ không writable do vượt high watermark.
- Khi **`P < L`**, Netty xóa cờ không writable do watermark và kết nối có thể writable trở lại.
- Khi **`L ≤ P ≤ H`**, Netty **giữ nguyên trạng thái watermark trước đó**.
- Tại chính xác `P = H` hoặc `P = L`, hai điều kiện chặt (`>` và `<`) chưa kích hoạt chuyển trạng thái.

Các cờ writability do handler/application khác thiết lập cũng có thể khiến `Channel.isWritable()` vẫn trả về `false` mặc dù lượng pending bytes đã giảm. Vì vậy, không nên suy luận chỉ từ số byte mà bỏ qua trạng thái thật của Channel.

### 3.1. Bảng diễn tiến minh họa

Với `L = 32 KiB`, `H = 64 KiB`:

| Thời điểm | Pending bytes (minh họa) | Trạng thái do watermark | Diễn giải |
|---|---:|---|---|
| t0 | 10 KiB | Writable | Buffer chưa chịu áp lực |
| t1 | 60 KiB | Writable | Chưa vượt high |
| t2 | 70 KiB | **Unwritable** | Đã vượt high = 64 KiB |
| t3 | 55 KiB | Unwritable | Mặc dù dưới high, chưa xuống dưới low |
| t4 | 32 KiB | Unwritable | Bằng low, chưa thỏa điều kiện nhỏ hơn |
| t5 | 28 KiB | **Writable** | Đã xuống dưới low |
| t6 | 50 KiB | Writable | Trong vùng trễ, giữ trạng thái |

*Các giá trị trên minh họa logic trạng thái; byte pending thực tế phụ thuộc vào estimator, kích thước message, overhead và thời điểm flush/write.*

```mermaid
stateDiagram-v2
    [*] --> Writable: Pending thấp / Channel mới
    Writable --> Unwritable: Pending > highWaterMark
    Unwritable --> Writable: Pending < lowWaterMark
    Writable --> Writable: Pending ≤ highWaterMark
    Unwritable --> Unwritable: Pending ≥ lowWaterMark
```

### 3.2. Vì sao chỉ một ngưỡng không đủ?

Nếu hệ thống chuyển writable/unwritable quanh cùng mốc 64 KiB, hàng loạt hành động ghi và giải phóng nhỏ có thể tạo nhiều sự kiện đổi trạng thái liên tiếp:

```text
63.9 KiB → writable
64.1 KiB → unwritable
63.8 KiB → writable
64.2 KiB → unwritable
...
```

Khi có vùng trễ `32–64 KiB`, ứng dụng chỉ được khuyến khích khởi động lại khi buffer đã thoát khỏi vùng áp lực đáng kể. Điều này giảm sự dao động liên tục của tín hiệu backpressure.

### 3.3. Đặt ngưỡng bao nhiêu là phù hợp?

Không có một cặp ngưỡng tốt cho mọi hệ thống. Cần cân nhắc:

- Số lượng Channel đồng thời: ngưỡng tương đối nhỏ nhân lên hàng chục nghìn Channel vẫn có thể đáng kể.
- Kích thước một message hoặc một batch: nếu một message đã lớn hơn high watermark, trạng thái có thể vượt ngưỡng ngay sau một lần write.
- Thời gian client chậm có thể chấp nhận: ứng dụng chat realtime thường ưu tiên độ trễ; truyền file có thể chấp nhận hàng đợi sâu hơn.
- Khả năng tạo dữ liệu phía upstream và chi phí giữ `ByteBuf`.
- TLS overhead, codec, các queue ngoài `ChannelOutboundBuffer` và hạn mức direct memory.

Trong Netty 4.1, cấu hình mặc định thường tương ứng **low 32 KiB / high 64 KiB**, nhưng nên xem đó là điểm tham khảo và kiểm tra phiên bản/cấu hình thực tế. Hãy bắt đầu bằng ngưỡng có ý nghĩa vận hành, đo độ trễ, số lần đổi writability và mức tiêu thụ bộ nhớ rồi điều chỉnh.

## 4. Cấu hình WriteBufferWaterMark trong Netty

### 4.1. Cấu hình cho Channel server được chấp nhận

Với `ServerBootstrap`, sử dụng `childOption(...)` để cấu hình các kết nối client TCP được accept:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.socket.nio.NioServerSocketChannel;

// Giả định bossGroup, workerGroup, childInitializer đã được tạo.
WriteBufferWaterMark mark = new WriteBufferWaterMark(
        32 * 1024, // low = 32 KiB
        64 * 1024  // high = 64 KiB
);

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, mark)
        .childHandler(childInitializer);
```

`childOption` áp dụng cho **accepted child Channels**; đây mới là các kết nối thực sự gửi dữ liệu tới từng client. Không nhầm với `option(...)` trên Channel lắng nghe (`ServerChannel`).

### 4.2. Cấu hình cho client Bootstrap

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Giả định group, channelClass, initializer đã được tạo.
Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(channelClass)
        .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(16 * 1024, 48 * 1024))
        .handler(initializer);
```

### 4.3. Cấu hình trực tiếp theo Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.WriteBufferWaterMark;

Channel ch = /* Channel đang sở hữu kết nối */;

ch.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

Nên thiết lập khi tạo Channel và trước khi có nhiều write. Nếu muốn thay đổi động theo loại client, hãy dùng EventLoop của Channel để tuần tự hóa quyết định và trạng thái nghiệp vụ.

**Chú ý về thứ tự tham số:** constructor nhận `(low, high)`, không phải `(high, low)`. Với chiến lược hysteresis, chọn `0 ≤ low < high`. Nên dùng option kết hợp `WRITE_BUFFER_WATER_MARK` để tránh trạng thái cấu hình trung gian không hợp lệ khi cập nhật riêng lẻ high và low.

## 5. Quan sát trạng thái qua isWritable và sự kiện

Hai API sử dụng trực tiếp nhất:

- `channel.isWritable()`: quan sát nhanh trạng thái cho phép tiếp tục viết theo tín hiệu backpressure.
- `channelWritabilityChanged(ctx)`: callback xuất hiện khi trạng thái writability thay đổi; phù hợp để **tạm ngừng/khôi phục producer**.

Ngoài ra, `channel.bytesBeforeUnwritable()` và `channel.bytesBeforeWritable()` có thể giúp ước lượng khoảng cách tới ngưỡng chuyển trạng thái trong những trường hợp phù hợp; các giá trị này là tín hiệu chẩn đoán, **không phải quota ghi cứng**.

### 5.1. Handler ghi log và cập nhật producer

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class WritabilityObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        boolean writable = ctx.channel().isWritable();

        if (writable) {
            // Báo producer có thể thử tiếp tục đẩy dữ liệu.
            // Không đồng nghĩa có thể ghi vô hạn trong một vòng lặp.
        } else {
            // Báo producer ngừng phát sinh thêm outbound data.
            // Hoặc giảm tốc, tạm dừng lấy dữ liệu từ nguồn.
        }

        // Cho các handler khác biết writability đã đổi.
        ctx.fireChannelWritabilityChanged();
    }
}
```

Callback chạy trong luồng xử lý sự kiện của Channel, nên không gọi `Thread.sleep(...)`, `Future.sync()`, truy vấn database đồng bộ hay vòng lặp vô hạn để "đợi writable trở lại". Mọi tác vụ blocking trong EventLoop ảnh hưởng nhiều kết nối cùng chia sẻ EventLoop đó.

### 5.2. Chỉ đọc cờ một lần ở đầu vòng gửi là chưa đủ

Một vòng gửi sau đây có lỗi logic:

```java
if (channel.isWritable()) {
    for (ByteBuf msg : batch) {
        channel.write(msg);
    }
    channel.flush();
}
```

Giả sử ban đầu Channel writable nhưng batch có hàng nghìn message. Sau vài lần `write`, pending bytes có thể vượt high watermark; code vẫn tiếp tục ghi toàn bộ batch vì chỉ kiểm tra `isWritable()` ở đầu.

Cách tốt hơn là kiểm tra lại sau mỗi lần đưa message vào outbound buffer, giới hạn số message/byte trong mỗi lần drain và giữ phần còn lại trong **hàng đợi do ứng dụng quản lý với giới hạn rõ ràng**.

## 6. WriteBufferWaterMark không tự làm backpressure toàn hệ thống

Watermark là **tín hiệu**, không phải bộ điều tốc hoàn chỉnh. Nếu ứng dụng tiếp tục ghi bất chấp `isWritable() == false`, Netty không tự từ chối mọi message mới. Tình trạng pending vẫn có thể tăng lên.

Có ba lớp cần kiểm soát phối hợp:

| Lớp | Ví dụ | Trách nhiệm |
|---|---|---|
| Nguồn tạo dữ liệu | Kafka consumer, job scheduler, timer, HTTP request producer | Tạm dừng hoặc giảm lượng công việc mới |
| Hàng đợi ứng dụng | `ArrayDeque`, task queue, message buffer | Giới hạn số phần tử và tổng byte; drop/reject theo chính sách |
| Outbound Channel | `ChannelOutboundBuffer`, `isWritable()` | Phát tín hiệu khi pending bytes cao và khi được tiêu thoát |

Nếu chỉ thêm một `ArrayDeque` không giới hạn để "giữ data cho tới khi Netty writable", ứng dụng chỉ chuyển vị trí của vấn đề từ outbound buffer sang heap/direct memory.

### 6.1. Những chính sách khi không còn khả năng nhận dữ liệu

- **Pause upstream:** tạm dừng đọc/lấy dữ liệu từ nguồn có hỗ trợ flow control.
- **Bounded queue:** giữ tối đa N message hoặc M byte; khi đầy, từ chối hoặc áp dụng chính sách rơi message.
- **Drop/coalesce:** với các cập nhật realtime có trạng thái mới nhất, có thể thay nhiều sự kiện cũ bằng một trạng thái mới, nếu nghiệp vụ cho phép.
- **Fail fast:** trả lỗi quá tải hoặc ngắt client quá chậm khi vi phạm SLA.
- **Credit/request-based:** producer chỉ gửi khi consumer còn credit; phù hợp stream/reactive protocol.

Chính sách phải xuất phát từ tính chất dữ liệu: giao dịch tài chính thường không thể tùy tiện drop; dữ liệu telemetry có thể được lấy mẫu; ứng dụng chat có thể ưu tiên disconnect client chậm để bảo vệ hệ thống.

## 7. Ví dụ producer có hàng đợi outbound giới hạn

Sau đây là một handler minh họa cho **TCP ByteBuf outbound**. Nó giới hạn lượng ByteBuf ứng dụng đang giữ, chỉ đẩy xuống Netty khi `Channel.isWritable()` và thử drain tiếp khi `channelWritabilityChanged` báo có thể ghi.

Ví dụ dành cho pipeline TCP trực tiếp hoặc plaintext ByteBuf đặt **sau các handler transport/TLS cần thiết**. Khi dùng HTTP/WebSocket, hãy thay kiểu message và encoder tương ứng; đừng tự ghi `ByteBuf` thô thay cho WebSocket frame khi pipeline yêu cầu frame đúng giao thức.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedOutboundProducer extends ChannelDuplexHandler {
    private static final long MAX_PENDING_APP_BYTES = 512L * 1024;
    private static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private final Deque<ByteBuf> queue = new ArrayDeque<>();
    private long queuedBytes;
    private ChannelHandlerContext ctx;
    private boolean draining;
    private boolean stopped;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    /**
     * Gọi từ EventLoop của Channel.
     * true: đã nhận quyền sở hữu ByteBuf.
     * false: caller vẫn sở hữu ByteBuf và phải xử lý/release.
     */
    public boolean offer(ByteBuf data) {
        if (ctx == null || !ctx.executor().inEventLoop()) {
            throw new IllegalStateException("offer must run on Channel EventLoop");
        }

        int bytes = data.readableBytes();
        if (stopped || !ctx.channel().isActive()
                || bytes > MAX_MESSAGE_BYTES
                || bytes > MAX_PENDING_APP_BYTES - queuedBytes) {
            return false;
        }

        // Từ đây queue sở hữu data, caller không được release nữa.
        queue.addLast(data);
        queuedBytes += bytes;
        drain();
        return true;
    }

    private void drain() {
        if (stopped || draining || ctx == null) {
            return;
        }

        draining = true;
        boolean wrote = false;

        try {
            while (ctx.channel().isActive()
                    && ctx.channel().isWritable()
                    && !queue.isEmpty()) {

                ByteBuf data = queue.removeFirst();
                queuedBytes -= data.readableBytes();

                // Quyền sở hữu data chuyển cho Netty outbound pipeline.
                ctx.write(data).addListener(
                        (ChannelFutureListener) future -> {
                            if (!future.isSuccess()) {
                                future.channel().close();
                            }
                        });
                wrote = true;
            }
        } finally {
            draining = false;
            if (wrote) {
                ctx.flush();
            }
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            drain();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        stopped = true;
        while (!queue.isEmpty()) {
            ReferenceCountUtil.release(queue.removeFirst());
        }
        queuedBytes = 0;
        super.channelInactive(ctx);
    }
}
```

**Cách gọi và xử lý từ chối:**

```java
// Chạy trên EventLoop; producer là instance gắn với Channel đó.
ByteBuf msg = ctx.alloc().buffer();
msg.writeBytes(payloadBytes);

if (!producer.offer(msg)) {
    // Producer chưa nhận sở hữu msg.
    msg.release();

    // Áp dụng chính sách quá tải: pause nguồn, báo lỗi hoặc disconnect.
}
```

Giải thích:

1. `offer` nhận ByteBuf **chỉ khi** còn chỗ trong hàng đợi ứng dụng; khi từ chối, quyền sở hữu vẫn thuộc caller.
2. Khi đã nhận, hàng đợi ứng dụng giữ ByteBuf; `drain()` chuyển dần quyền sở hữu cho Netty bằng `ctx.write(...)`.
3. Sau mỗi lần `write`, vòng lặp **kiểm tra lại** `channel.isWritable()` ở lần lặp kế tiếp.
4. `channelWritabilityChanged` gọi lại `drain` để tiếp tục khi Netty thông báo khả năng ghi hồi phục.
5. `draining` tránh thực thi lồng nhau nếu writability event xảy ra ngay trong lúc gọi `write(...)`.
6. `channelInactive` release tất cả ByteBuf còn trong **hàng đợi riêng**. Những ByteBuf đã chuyển cho outbound pipeline sẽ do pipeline/Channel quản lý.
7. `MAX_MESSAGE_BYTES` giới hạn kích thước một lần viết; `MAX_PENDING_APP_BYTES` giới hạn hàng đợi của producer. Đây là lựa chọn minh họa, không thay thế quota tổng trên toàn server.

**Giới hạn của ví dụ:** `offer(...)` phải chạy trên EventLoop. Nếu dữ liệu đến từ thread khác, hãy thiết kế hàng đợi/credit **có giới hạn ở nguồn** rồi chuyển công việc vào EventLoop có kiểm soát. Chỉ gọi `ctx.executor().execute(...)` vô hạn cho mọi message sẽ tạo thêm một hàng đợi không giới hạn trước `offer` và đánh bại backpressure. Production cũng cần đóng gói logic write-failure, metrics, admission control và timeout phù hợp với ứng dụng.

### 7.1. Vì sao dùng write rồi flush?

Trong ví dụ, vòng `drain()` gọi nhiều `ctx.write(...)` rồi `ctx.flush()` một lần. Đây thường là cách tiết kiệm hơn so với `writeAndFlush(...)` cho từng message nhỏ. Dù vậy:

- `write()` và `writeAndFlush()` trả về `ChannelFuture`; chúng không bảo đảm peer đã nhận dữ liệu.
- Cần flush đúng thời điểm; nếu không flush, dữ liệu có thể tiếp tục nằm trong outbound buffer.
- Khi Channel không writable, **không** dùng vòng busy-wait để chờ `isWritable()` thành true.
- Nếu ứng dụng cần bảo đảm thông điệp đã được xử lý, phải dùng acknowledgment ở **tầng ứng dụng**, không suy luận chỉ từ write future.

## 8. Phối hợp inbound backpressure và AUTO_READ

Với một TCP proxy/relay, dữ liệu đi từ **upstream Channel A** sang **downstream Channel B**. Khi B không thể ghi nhanh, nếu A tiếp tục đọc và chuyển mọi ByteBuf sang B, lượng dữ liệu pending ở B sẽ tăng.

Một hướng xử lý là tạm dừng **đọc từ A** khi **B không writable**, rồi tiếp tục đọc A khi B writable trở lại:

```text
A (upstream source)                       B (downstream target)
    |                                            |
    |---- đọc ByteBuf ----> write vào B -------->|
    |                                            |
    |                             B.isWritable() == false
    |<-------- A.config().setAutoRead(false) -----|
    |                                            |
    |                           B pending giảm dưới low
    |                             B.isWritable() == true
    |<-------- A.config().setAutoRead(true) ------|
    |---- tiếp tục đọc -------------------------->|
```

Ý tưởng cốt lõi:

```java
// Pseudocode trên EventLoop, đã có source và target.
void updateReadPressure(Channel source, Channel target) {
    boolean shouldRead = target.isActive() && target.isWritable();

    // Với app có nhiều lý do pause, không được ghi đè lý do khác.
    source.config().setAutoRead(shouldRead);
}
```

Để hiện thực relay hai chiều, mỗi bên cần theo dõi **writability của Channel đích** và điều khiển read của phía nguồn. Nếu hai Channel thuộc các EventLoop khác nhau, điều phối thay đổi trạng thái qua `source.eventLoop().execute(...)` để tránh race ở state của ứng dụng.

### 8.1. Hiểu đúng setAutoRead(false)

`AUTO_READ=false` tắt các yêu cầu đọc tự động tiếp theo; nó **không**:

- Thu hồi các dữ liệu đã đọc, đã nằm trong inbound handler hoặc đang xử lý.
- Làm dữ liệu đang pending ở target biến mất ngay.
- Buộc peer ngừng gửi ngay lập tức; TCP flow control cần thời gian để phản ánh áp lực.
- Thay thế queue bounded, vì các message đã được schedule hay frame lớn vẫn có thể gây áp lực.

Khi khôi phục `AUTO_READ=true`, Netty có thể tiếp tục đọc. Nếu ứng dụng dùng `AUTO_READ=false` thường xuyên theo thiết kế, có thể chủ động gọi `ctx.read()` để cấp từng lượt đọc; khi đó cần quy tắc rõ ràng tránh đọc quá nhiều.

### 8.2. Thận trọng với TLS và HTTP/2

Với `SslHandler`, TCP bytes được giải mã thành dữ liệu ứng dụng; handshake và thông điệp điều khiển có thể cần I/O để tiến triển. Không dừng đọc tùy tiện giữa handshake TLS chỉ vì một queue nghiệp vụ đang bận. Tầng protocol và tầng nghiệp vụ cần phân tách trạng thái.

HTTP/2 có **flow control ở từng stream và connection**, khác với writability ở TCP Channel. Một parent Channel có thể writable trong khi một stream hết flow-control window. Backpressure hiệu quả cần phối hợp cửa sổ HTTP/2, nhu cầu của stream và Netty writability, thay vì chỉ dựa vào một `AUTO_READ` chung.

## 9. Tương tác với ChannelPipeline, ByteBuf và Future

### 9.1. Codec có thể làm kích thước buffer thay đổi

Một application message có thể đi qua decoder/encoder, compress hoặc TLS. Dữ liệu thực tế được ước lượng và đưa vào `ChannelOutboundBuffer` ở tầng outbound. Watermark không thể được dùng để khẳng định chính xác số byte của message nghiệp vụ hay số TLS record đã gửi.

Ví dụ, một payload JSON 50 KiB sau encoder có thể thành một hoặc nhiều buffer; TLS tạo thêm overhead. Không đặt watermark như giới hạn kích thước message. Giới hạn kích thước phải được kiểm tra **trước hoặc tại codec/protocol layer** tương ứng.

### 9.2. Reference counting và ownership

`ByteBuf` là đối tượng có reference counting. Khi gọi `ctx.write(buf)` thành công theo hợp đồng pipeline, quyền sở hữu của buffer được chuyển sang outbound pipeline. Không `release()` thủ công ngay sau write, vì Netty còn cần buffer để ghi.

Nếu ứng dụng giữ message trong queue riêng:

- Khi **accept** vào queue, queue chịu trách nhiệm release khi hủy, hoặc chuyển quyền sở hữu cho Netty khi `write`.
- Khi **reject**, caller vẫn giữ và phải release hoặc xử lý lại theo quy tắc rõ ràng.
- Nếu cần dùng buffer sau khi đã chuyển quyền, phải `retain()` hoặc tạo bản sao khi phù hợp.
- Khi Channel đóng, giải phóng các buffer chưa chuyển từ queue riêng để tránh leak.

Đừng xóa queue bằng `queue.clear()` trên các `ByteBuf` đang giữ mà bỏ qua `release()`.

### 9.3. WriteFuture không tương đương acknowledgment

`ChannelFuture` thành công thường cho biết thao tác ghi đã hoàn thành theo mô hình transport của Netty, không chứng minh peer đã deserialize hoặc xử lý thông điệp. Đặc biệt với TCP, dữ liệu có thể ở kernel/network buffer; với TLS còn thêm bước mã hóa/đóng record; với HTTP/2 có thêm flow control. Nếu ứng dụng cần "đã xử lý", phải xây dựng ACK nghiệp vụ.

### 9.4. Tránh thao tác blocking trên EventLoop

Sự kiện `channelWritabilityChanged` có thể xuất hiện nhiều lần trong thời gian tải cao. Không chạy đồng bộ:

```java
// KHÔNG LÀM trong callback EventLoop:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

Vòng chờ này chiếm EventLoop, làm chậm chính các hoạt động cần thiết để pending bytes giảm và writability phục hồi. Thay vào đó, khi không writable, **dừng producer**, lưu có giới hạn, và đợi sự kiện chuyển trạng thái.

## 10. Ví dụ tình huống thực tế

### 10.1. Chat server với client chậm

Server cần gửi sự kiện tới 20.000 client. Một client chậm bị backlog kéo dài:

1. `ChannelOutboundBuffer` của client bắt đầu tích tụ do socket ghi chậm.
2. Khi vượt high watermark, Netty đánh dấu Channel unwritable.
3. Handler phát hiện sự kiện, ngừng ghi thêm và yêu cầu nguồn cấp dữ liệu tạm dừng **cho client đó**.
4. Nếu queue riêng đã đầy, ứng dụng có thể drop sự kiện không thiết yếu hoặc ngắt client quá chậm theo chính sách.
5. Khi lượng pending giảm dưới low watermark, producer được đánh thức và tiếp tục gửi dần.

Điều quan trọng là **backpressure được tách theo client/Channel**. Một client chậm không nên kéo cả 19.999 client còn lại vào hàng đợi chung vô hạn.

### 10.2. TCP relay và nguy cơ áp lực lan truyền

Một relay A→B phải kiểm tra **B.isWritable()**, không chỉ **A.isWritable()**, vì bottleneck là outbound của đích B. Nếu B đang unwritable mà A vẫn đọc và chuyển tiếp, relay có thể tiêu thụ nhiều memory để chứa dữ liệu.

Khi điều khiển `AUTO_READ` của A, cần tính đến các nguồn pause khác (ví dụ bảo trì, rate limit hoặc thiếu quyền), để việc B writable trở lại không vô tình bật read khi một thành phần khác vẫn yêu cầu dừng.

### 10.3. Streaming file lớn

Một API trả file 2 GiB sẽ sai nếu đọc toàn bộ file vào RAM rồi đưa một `ByteBuf` khổng lồ vào Channel. Watermark không thể biến thao tác đó thành streaming an toàn. Cần đọc từng chunk có kích thước vừa phải, chỉ tạo chunk tiếp theo khi Channel còn writable và quota ứng dụng cho phép.

Trong một số trường hợp, Netty hỗ trợ `ChunkedWriteHandler` và truyền theo chunk, hoặc dùng `FileRegion`/zero-copy ở transport không có TLS tùy môi trường. Với TLS, lộ trình zero-copy có giới hạn riêng; cần kiểm tra chính sách và pipeline cụ thể.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| "High watermark là giới hạn cứng 64 KiB" | Một lần write lớn hoặc mã vẫn ghi khi unwritable có thể vượt xa high |
| "Khi pending về dưới high, Channel lập tức writable" | Phải giảm xuống **dưới low** nếu đã unwritable do watermark |
| "isWritable=true nghĩa là peer đã xử lý xong dữ liệu" | Đây chỉ là tín hiệu liên quan outbound buffer, không phải ACK từ peer |
| "channelWritabilityChanged chỉ do high/low watermark" | Writability có thể do các cờ khác; luôn quan sát trạng thái thật |
| "Tăng high watermark sẽ xử lý được client chậm" | Chỉ tăng dung lượng đệm/độ trễ và rủi ro memory, không tăng tốc client |
| "writeAndFlush luôn an toàn hơn write/flush" | Ghi/flush quá nhỏ và liên tục có thể tăng chi phí; cần batching có giới hạn |
| "AUTO_READ=false tức là peer dừng gửi ngay" | Nó chỉ dừng yêu cầu đọc tự động; vẫn có dữ liệu in-flight hoặc trong kernel |
| "Chỉ cần queue thêm dữ liệu khi unwritable" | Queue riêng phải có giới hạn và chính sách quá tải |
| "ByteBuf tự được release khi xóa queue riêng" | Ứng dụng phải release buffer mà nó vẫn sở hữu |
| "Cứ đợi bằng sleep tới khi writable trở lại" | Blocking EventLoop khiến hệ thống khó phục hồi và giảm throughput |

## 12. Kiểm thử cơ chế watermark

Nên kiểm tra hai lớp khác nhau:

1. **Unit test/`EmbeddedChannel`:** trạng thái writability, sự kiện và logic queue khi pending bytes tăng/giảm.
2. **Integration/load test bằng TCP thật:** peer đọc chậm, độ trễ, số kết nối lớn, TLS, ứng dụng upstream và khả năng phục hồi.

### 12.1. Kiểm thử trạng thái với EmbeddedChannel

`EmbeddedChannel` có thể được dùng để tạo pending outbound bằng `write(...)` trước khi `flush()`, rồi xác minh tín hiệu writability. Ví dụ minh họa:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel ch = new EmbeddedChannel();
ch.config().setWriteBufferWaterMark(
        new WriteBufferWaterMark(256, 512));

try {
    ByteBuf payload = Unpooled.buffer(1024).writeZero(1024);

    ch.write(payload); // Chưa flush, pending bytes vượt high.
    assert !ch.isWritable();

    ch.flush();
    ch.runPendingTasks();

    // EmbeddedChannel nhận outbound ngay; pending giảm xuống dưới low.
    assert ch.isWritable();

    ByteBuf outbound = ch.readOutbound();
    if (outbound != null) {
        outbound.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

Trong một pipeline có encoder, timer hoặc nhiều handler, pending bytes có thể được tính theo thời điểm khác nhau. Các assertion trên nhằm kiểm tra ý tưởng trong một pipeline tối giản; test thực cần xét kích thước ước lượng, event delivery và việc release tất cả message đã đọc ra từ `readOutbound()`.

### 12.2. Ma trận ca kiểm thử

| Ca kiểm thử | Thao tác | Điều cần xác minh |
|---|---|---|
| Pending dưới low | Ghi ít dữ liệu | Channel vẫn writable |
| Pending vượt high | Nhiều `write` trước `flush` | Channel chuyển unwritable; event được phát |
| Pending giảm nhưng vẫn ≥ low | Drain một phần | Channel tiếp tục unwritable |
| Pending giảm xuống dưới low | Flush/drain đủ dữ liệu | Channel writable trở lại; producer được resume |
| Một message lớn hơn high | Write message lớn | Watermark không áp giới hạn cứng; logic producer phải giới hạn |
| Queue ứng dụng đầy | `offer` nhiều lần | Có reject/drop; ByteBuf bị từ chối được release đúng |
| Channel đóng khi queue còn ByteBuf | Đóng trước khi drain xong | Queue release hết; không rò rỉ direct memory |
| Write thất bại | Mô phỏng đóng socket hoặc lỗi encoder | Future failure được xử lý, tài nguyên được giải phóng |
| Producer từ thread khác | Lượng message tăng đột ngột | Không schedule vô hạn; có quota/credit ở nguồn |
| Hai client, một client chậm | Peer A đọc chậm, B đọc nhanh | Áp lực của A không làm B mất khả năng phục vụ |

### 12.3. Kiểm thử tích hợp với peer đọc chậm

Ở bài test thực tế:

1. Khởi chạy TCP server và nhiều client trên loopback hoặc môi trường test kiểm soát được.
2. Một client chủ động đọc rất chậm; server phát message có tần suất đủ lớn.
3. Đo `channel.isWritable()`, số lần `channelWritabilityChanged`, pending queue riêng, độ trễ write future và số connection bị ngắt.
4. Đảm bảo hệ thống **giảm/tạm ngừng producer** khi client chậm và tự phục hồi khi client đọc lại.
5. Quan sát heap, direct memory, GC, throughput, độ trễ tail latency và số lượng Channel đồng thời.

Không dùng chỉ số "không bị OOM trong vài giây" để kết luận thiết kế đã có backpressure đầy đủ. Cần thử burst, client im lặng dài, phục hồi đột ngột, network jitter và tải nhiều kết nối.

## 13. Metrics và cách chọn chính sách vận hành

Các chỉ số nên thu thập ở mức Channel và tổng hệ thống:

- Tỷ lệ/tần suất Channel chuyển sang `unwritable` và trở lại `writable`.
- Thời gian một Channel nằm trong trạng thái `unwritable`.
- Số message/byte trong **queue riêng** của từng kết nối và tổng số queue bytes.
- Số lượng reject/drop/coalesce và nguyên nhân đóng client chậm.
- Thời gian hoàn tất write future, số lỗi write và số kết nối bị đóng khi chưa drain.
- Direct memory, heap, GC pause, tổng số active Channels và throughput thực tế.
- Nếu dùng HTTP/2: stream-level flow control, kích thước queue theo stream và connection.

Ví dụ policy đơn giản cho chat realtime:

| Tình huống | Hành vi đề xuất |
|---|---|
| Channel writable, queue nhỏ | Cho phép ghi theo batch vừa phải |
| Channel vừa unwritable | Tạm dừng producer cho client đó |
| Queue ở mức cảnh báo | Gộp cập nhật trạng thái, giảm tần suất tin không thiết yếu |
| Queue chạm giới hạn | Từ chối message mới hoặc ngắt client chậm theo chính sách |
| Channel writable trở lại | Drain có giới hạn, tiếp tục sản xuất từ từ |
| Unwritable kéo dài bất thường | Timeout hoặc cảnh báo vận hành |

Đừng chỉ tăng high/low watermark để loại bỏ warning trong dashboard. Cần xác định vì sao outbound chậm: mạng, peer, codec nặng, EventLoop bị blocking, TLS, traffic burst hay giới hạn kernel.

## 14. Bài tập vận dụng

**Tình huống:** bạn viết server Netty truyền telemetry tới 10.000 thiết bị. Mỗi thiết bị có một `Channel` riêng. Một thiết bị có kết nối di động yếu khiến server chờ ghi lâu. Nguồn telemetry có thể tạo 100 message/giây, mỗi message tối đa 8 KiB. Hệ thống phải giữ tổng bộ nhớ ổn định và không để một client chậm ảnh hưởng client khác.

**Yêu cầu:**

1. Chọn `WriteBufferWaterMark` với low < high và giải thích ý nghĩa của vùng trễ.
2. Thiết kế logic nhận `channelWritabilityChanged` để tạm ngừng/khôi phục nguồn cấp dữ liệu.
3. Đề xuất giới hạn queue riêng theo **byte** và **số message**, cùng chính sách khi queue đầy.
4. Giải thích ai chịu trách nhiệm `release()` khi một `ByteBuf` bị từ chối, đang nằm trong queue hoặc đã được `write(...)`.
5. Viết logic tránh một batch lớn ghi vượt xa high watermark trước khi kiểm tra lại `isWritable()`.
6. Thiết kế kịch bản kiểm thử một client chậm và client nhanh, cùng các metric để phát hiện pressure lan truyền.
7. Phân tích thay đổi cần thiết nếu dữ liệu đi qua TLS hoặc nhiều stream HTTP/2.

**Tiêu chí đạt:** không ghi vô hạn khi Channel unwritable; không tạo queue không giới hạn trước EventLoop; không rò rỉ `ByteBuf`; không dùng busy-wait; phân biệt chính xác high/low watermark; và có chiến lược overload quan sát được bằng metrics.

## 15. Ghi nhớ

- `WriteBufferWaterMark(low, high)` tạo vùng trễ: **vượt high → unwritable**, **xuống dưới low → có thể writable lại**.
- `Channel.isWritable()` và `channelWritabilityChanged(...)` là tín hiệu **để ứng dụng điều tiết việc ghi**.
- Watermark theo dõi **pending outbound bytes của Channel**, không phải kích thước toàn bộ queue, dung lượng kernel hay tốc độ peer.
- Khi Channel unwritable, **dừng hoặc giảm producer**, giữ queue có giới hạn và xử lý overload có chủ đích.
- Với relay, điều khiển **đọc từ nguồn** dựa trên khả năng ghi của **đích**, có xử lý EventLoop và các lý do pause độc lập.
- Luôn quản lý vòng đời `ByteBuf`, xử lý lỗi `ChannelFuture`, tránh blocking EventLoop và kiểm thử với client đọc chậm.
- Chọn watermark theo đặc điểm workload; mục tiêu là giới hạn áp lực bộ nhớ và độ trễ trong toàn hệ thống.

### Tài liệu tham khảo

- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
