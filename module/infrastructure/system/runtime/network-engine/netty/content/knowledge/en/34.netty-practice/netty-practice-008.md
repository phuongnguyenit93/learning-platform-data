# Thử nghiệm client chậm và giới hạn dữ liệu outbound

Trong Netty, một lệnh `write()` thành công không có nghĩa client đã đọc dữ liệu. Khi ứng dụng tạo dữ liệu nhanh hơn tốc độ mạng hoặc tốc độ đọc của client, dữ liệu có thể tích tụ trong hàng đợi outbound của Netty, bộ đệm gửi của hệ điều hành và hàng đợi do chính ứng dụng quản lý. Nếu không giới hạn các hàng đợi này, một client chậm có thể làm tăng bộ nhớ sử dụng của server và ảnh hưởng đến các kết nối khác.

Bài học thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`, tập trung vào việc xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline, codec và transport TCP/UDP. Phần thực hành này sử dụng các khái niệm đó để quan sát backpressure, giới hạn dữ liệu outbound, quản lý `ByteBuf` và giữ cho event loop luôn phản hồi.

Sau bài học, bạn có thể:

- Giải thích dữ liệu outbound đi qua những hàng đợi nào và vì sao client chậm làm hàng đợi tăng.
- Cấu hình write buffer watermark và đọc trạng thái `Channel.isWritable()`.
- Tạm dừng hoặc giảm tốc độ producer khi channel không writable.
- Giới hạn hàng đợi ở tầng ứng dụng theo số byte và số message.
- Chọn chính sách khi vượt giới hạn, đồng thời giải phóng `ByteBuf` đúng cách.
- Kiểm thử logic hàng đợi bằng `EmbeddedChannel` và kiểm thử backpressure TCP bằng client đọc chậm.

## 1. Mô hình bài toán

Giả sử server phát một luồng sự kiện cho nhiều client. Producer tạo 4 MB dữ liệu mỗi giây, trong khi một client chỉ đọc được 20 KB mỗi giây. Phần chênh lệch không biến mất: dữ liệu chờ được gửi sẽ tích tụ. Một kết nối chậm có thể giữ lại nhiều `ByteBuf`, tăng áp lực heap/direct memory và tạo thêm công việc cho garbage collector hoặc bộ quản lý reference count.

Luồng dữ liệu điển hình:

```mermaid
flowchart LR
    P[Producer / ứng dụng] --> Q[Hàng đợi outbound của ứng dụng]
    Q --> N[Netty ChannelOutboundBuffer]
    N --> K[Bộ đệm gửi của hệ điều hành]
    K --> T[Mạng TCP]
    T --> C[Client đọc dữ liệu]
    N -. isWritable = false .-> B[Tạm dừng hoặc giảm tốc producer]
    B -. khi writable trở lại .-> Q
```

Trong luồng này có nhiều nơi giữ dữ liệu:

| Vị trí | Ai quản lý | Ý nghĩa khi client chậm |
|---|---|---|
| Hàng đợi của ứng dụng | Code của bạn | Có thể tăng không giới hạn nếu producer tiếp tục tạo message trước khi gọi Netty. |
| `ChannelOutboundBuffer` | Netty | Giữ các message outbound đang chờ được transport ghi đi. Watermark điều khiển trạng thái writable của channel. |
| Send buffer của socket | Hệ điều hành | Giữ dữ liệu TCP đã được giao xuống socket nhưng chưa được gửi/ACK hoàn tất. Kích thước chịu ảnh hưởng của cấu hình và cơ chế điều chỉnh của OS. |
| Bộ đệm của client | Hệ điều hành và ứng dụng client | Client có thể đã nhận dữ liệu ở tầng TCP nhưng ứng dụng client vẫn chưa xử lý kịp. |

Watermark của Netty chỉ theo dõi hàng đợi outbound mà Netty quản lý. Nó không phải hạn mức tổng bộ nhớ của một kết nối và cũng không giới hạn trực tiếp send buffer của hệ điều hành. Vì vậy, cần kết hợp tín hiệu writable với một giới hạn rõ ràng ở tầng ứng dụng.

## 2. `write()`, `flush()` và trạng thái writable

`channel.write(message)` đưa message vào pipeline outbound. `flush()` yêu cầu pipeline đẩy các message đã ghi xuống transport. `writeAndFlush(message)` thực hiện cả hai thao tác. Các lời gọi này không chờ client đọc message.

Netty dùng `WriteBufferWaterMark` với hai ngưỡng:

- **High watermark**: khi số byte đang chờ trong outbound buffer vượt ngưỡng cao, channel chuyển sang `isWritable() == false`.
- **Low watermark**: khi số byte đang chờ giảm xuống dưới ngưỡng thấp, channel có thể chuyển lại `isWritable() == true`.

Hai ngưỡng tạo ra hysteresis: channel không liên tục đổi trạng thái quanh một giá trị duy nhất. Low watermark phải nhỏ hơn high watermark.

Ví dụ cấu hình cho server:

```java
ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    )
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new OutboundFlowControlHandler());
        }
    });
```

Trong ví dụ, low watermark là 32 KiB và high watermark là 64 KiB. Đây là giá trị minh họa để bắt đầu thử nghiệm, không phải cấu hình tối ưu cho mọi hệ thống. Với `Bootstrap` của client, dùng `option(...)`; với `ServerBootstrap`, cấu hình cho socket của từng kết nối bằng `childOption(...)`.

Có thể thử thêm `ChannelOption.SO_SNDBUF` để điều chỉnh send buffer của socket, chẳng hạn:

```java
.childOption(ChannelOption.SO_SNDBUF, 64 * 1024)
```

`SO_SNDBUF` thuộc tầng socket của hệ điều hành. Giá trị thực tế có thể chịu ảnh hưởng của OS, TCP autotuning và giới hạn hệ thống. Không dùng nó thay cho watermark hoặc hạn mức hàng đợi của ứng dụng.

### Đọc tín hiệu writable

`Channel.isWritable()` cho biết Netty có đang xem channel là writable hay không. `channelWritabilityChanged` được gọi khi trạng thái này thay đổi. Handler có thể dùng sự kiện để tạm dừng producer và tiếp tục gửi dữ liệu đã xếp hàng khi channel writable trở lại.

```java
public final class OutboundFlowControlHandler extends ChannelDuplexHandler {

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        Channel channel = ctx.channel();

        if (channel.isWritable()) {
            // Tiếp tục rút dữ liệu từ hàng đợi ứng dụng theo từng batch.
            resumeProducerAndDrainQueue(channel);
        } else {
            // Ngừng tạo hoặc ngừng chuyển thêm dữ liệu cho channel này.
            pauseProducer();
        }

        ctx.fireChannelWritabilityChanged();
    }

    private void pauseProducer() {
        // Gọi API pause của publisher, consumer hoặc nguồn dữ liệu tương ứng.
    }

    private void resumeProducerAndDrainQueue(Channel channel) {
        // Rút dữ liệu đã chờ; chỉ gửi khi channel còn writable.
    }
}
```

Các phương thức điều khiển producer phải nhanh và không chặn event loop. Nếu producer chạy trên thread khác, hãy gửi tín hiệu điều khiển qua executor phù hợp. Không gọi `Thread.sleep()`, chờ `Future.sync()` hoặc thực hiện I/O đồng bộ trong handler.

**Điểm cần nhớ:** watermark phát tín hiệu backpressure; nó không từ chối lời gọi `write()` tiếp theo và không tự dừng producer. Nếu ứng dụng vẫn liên tục gọi `writeAndFlush()` khi `isWritable()` là `false`, outbound buffer vẫn có thể tiếp tục tăng.

## 3. Giới hạn hàng đợi ở tầng ứng dụng

Một hệ thống thực tế thường cần hàng đợi riêng cho từng client. Hàng đợi đó phải có ít nhất hai giới hạn:

- Tổng số byte đang chờ, để một vài message lớn không chiếm quá nhiều bộ nhớ.
- Tổng số message đang chờ, để nhiều message nhỏ cũng không tạo ra quá nhiều object và overhead quản lý.

Đồng thời, nên có giới hạn kích thước tối đa của một frame/message trước khi đưa nó vào hàng đợi. Nếu chỉ giới hạn số byte mà không giới hạn số message, hàng nghìn message nhỏ vẫn có thể gây áp lực lớn lên heap.

Ví dụ dưới đây là một hàng đợi giới hạn theo byte và số message. Mọi thao tác với hàng đợi phải được gọi trên event loop của channel để tránh phải đồng bộ hóa nhiều thread. `offer()` nhận quyền sở hữu một reference của `ByteBuf`; nếu hàng đợi từ chối message, nó giải phóng reference đó ngay.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;

final class BoundedOutboundQueue {

    private static final int MAX_BATCH_MESSAGES = 64;

    private static final class Entry {
        final ByteBuf buffer;
        final int bytes;

        Entry(ByteBuf buffer, int bytes) {
            this.buffer = buffer;
            this.bytes = bytes;
        }
    }

    private final ArrayDeque<Entry> queue = new ArrayDeque<>();
    private final long maxBytes;
    private final int maxMessages;
    private long queuedBytes;

    BoundedOutboundQueue(long maxBytes, int maxMessages) {
        if (maxBytes <= 0 || maxMessages <= 0) {
            throw new IllegalArgumentException("Queue limits must be positive");
        }
        this.maxBytes = maxBytes;
        this.maxMessages = maxMessages;
    }

    // Chỉ gọi trên EventLoop. Phương thức nhận quyền sở hữu buffer.
    boolean offer(ByteBuf buffer) {
        int size = buffer.readableBytes();

        if (queue.size() >= maxMessages || size > maxBytes - queuedBytes) {
            ReferenceCountUtil.release(buffer);
            return false;
        }

        queue.addLast(new Entry(buffer, size));
        queuedBytes += size;
        return true;
    }

    // Chỉ gọi trên EventLoop của channel tương ứng.
    void drain(Channel channel) {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("drain must run on the channel EventLoop");
        }

        if (!channel.isActive()) {
            releaseAll();
            return;
        }

        if (!channel.isWritable()) {
            return;
        }

        int sent = 0;
        while (channel.isWritable()
                && !queue.isEmpty()
                && sent < MAX_BATCH_MESSAGES) {
            Entry entry = queue.removeFirst();
            queuedBytes -= entry.bytes;

            channel.write(entry.buffer).addListener(future -> {
                if (!future.isSuccess()) {
                    // Ghi nhận lỗi gửi và áp dụng chính sách đóng/kết thúc phiên.
                }
            });
            sent++;
        }

        if (sent > 0) {
            channel.flush();
        }

        // Không để một batch lớn chiếm event loop quá lâu.
        if (!queue.isEmpty() && channel.isWritable()) {
            channel.eventLoop().execute(() -> drain(channel));
        }
    }

    void releaseAll() {
        Entry entry;
        while ((entry = queue.pollFirst()) != null) {
            ReferenceCountUtil.release(entry.buffer);
        }
        queuedBytes = 0;
    }

    long queuedBytes() {
        return queuedBytes;
    }

    int queuedMessages() {
        return queue.size();
    }
}
```

Khi nhận dữ liệu mới, handler có thể đưa dữ liệu vào queue rồi gọi `drain()`:

```java
if (!outboundQueue.offer(frame)) {
    // offer() đã giải phóng frame khi từ chối.
    // Ví dụ: đóng kết nối client vượt hạn mức.
    channel.close();
} else {
    outboundQueue.drain(channel);
}
```

Khi channel chuyển từ unwritable sang writable, gọi lại `drain()`. Khi channel đóng, gọi `releaseAll()` để giải phóng mọi `ByteBuf` còn nằm trong hàng đợi. Trong code thực tế, cần bảo đảm các thao tác `offer`, `drain` và `releaseAll` chạy tuần tự trên đúng event loop.

`channel.write()` chuyển message vào pipeline outbound của Netty. Sau khi chuyển quyền sở hữu cho pipeline, code ứng dụng không được giải phóng thêm cùng reference đó. Ngược lại, các buffer vẫn còn nằm trong queue của ứng dụng phải được giải phóng khi bị loại bỏ hoặc khi channel đóng. Nếu cần giữ một reference để dùng ở nơi khác, phải quản lý `retain()`/`release()` tương ứng.

Giới hạn theo từng channel vẫn chưa đủ cho hệ thống có rất nhiều kết nối. Ví dụ, 10.000 client với hạn mức 256 KiB mỗi client có thể tạo ra ngân sách lý thuyết khoảng 2,5 GiB. Vì vậy, hệ thống thường cần thêm ngân sách outbound toàn cục, hạn mức số kết nối và chính sách loại bỏ client chậm.

## 4. Chọn chính sách khi client không theo kịp

Khi queue chạm giới hạn, ứng dụng phải quyết định dữ liệu nào được giữ lại và phiên nào cần kết thúc. Chính sách phụ thuộc ý nghĩa của dữ liệu:

| Loại dữ liệu | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Kết quả giao dịch hoặc message phải được xử lý đầy đủ | Tạm dừng nguồn phát; nếu không thể backpressure thì từ chối hoặc đóng phiên theo giao thức | Bỏ message có thể làm sai trạng thái nghiệp vụ. |
| Telemetry trạng thái mới nhất | Gộp theo khóa hoặc giữ giá trị mới nhất | Giá trị cũ thường mất ích lợi khi giá trị mới đã xuất hiện. |
| Cập nhật giao diện tần suất cao | Gộp, giảm tần suất hoặc bỏ frame cũ | Client cần trạng thái gần nhất hơn là mọi trạng thái trung gian. |
| Luồng tải xuống lớn | Chia chunk và chỉ đọc chunk tiếp theo khi có ngân sách | Tránh tạo một `ByteBuf` rất lớn và giữ toàn bộ dữ liệu trong bộ nhớ. |

Không nên âm thầm bỏ message nếu giao thức hoặc nghiệp vụ yêu cầu giao đủ. Với chính sách đóng client chậm, hãy ghi metric và log có định danh kết nối, số byte chờ, thời gian ở trạng thái unwritable và nguyên nhân đóng. Tránh ghi toàn bộ payload nhạy cảm vào log.

Một queue giới hạn nên có cả giới hạn byte, giới hạn message, giới hạn kích thước message đơn lẻ và giới hạn thời gian chờ. Nếu client không đọc trong một khoảng thời gian dài, việc giữ kết nối mãi mãi có thể làm cạn ngân sách toàn cục ngay cả khi từng queue đã có giới hạn.

## 5. Backpressure trong kết nối proxy

Với server phát dữ liệu do ứng dụng tạo ra, cần tạm dừng publisher hoặc producer khi channel đích unwritable. Với proxy chuyển dữ liệu từ một socket sang socket khác, có thể truyền tín hiệu ngược về socket nguồn.

Giả sử `source` nhận dữ liệu và `downstream` là kết nối đích đang chậm. Khi `downstream` không writable, tạm dừng đọc từ `source`; khi downstream writable trở lại, bật đọc tiếp:

```java
private static void setSourceReadEnabled(Channel source, boolean enabled) {
    source.eventLoop().execute(() -> source.config().setAutoRead(enabled));
}

// Được gọi khi downstream đổi trạng thái writable.
private static void updateProxyBackpressure(Channel source, Channel downstream) {
    setSourceReadEnabled(source, downstream.isWritable());
}
```

Trong handler thực tế, đặt logic này trong `channelWritabilityChanged` của `downstream` và khởi tạo trạng thái đọc của `source` ngay khi thiết lập cặp channel. `AUTO_READ` điều khiển việc Netty tự động đọc dữ liệu inbound từ socket; nó không dừng các lời gọi outbound `write()` trên channel. Vì vậy, không dùng `source.config().setAutoRead(false)` để xử lý một producer ứng dụng đang chủ động tạo dữ liệu outbound.

Tạm dừng đọc giúp giảm lượng dữ liệu mới đi vào proxy, nhưng không thu hồi dữ liệu đã đọc hoặc đã xếp hàng. Vẫn cần giới hạn queue ở tầng ứng dụng nếu có buffer trung gian. Cũng cần xem xét heartbeat, thông điệp điều khiển và timeout của giao thức: dừng toàn bộ inbound read có thể làm chậm cả những message cần thiết để duy trì phiên.

## 6. Thử nghiệm với client đọc chậm

Để quan sát backpressure TCP, cần một kết nối socket thật. `EmbeddedChannel` hữu ích cho kiểm thử handler và quản lý `ByteBuf`, nhưng nó không mô phỏng send buffer của hệ điều hành, cửa sổ nhận TCP, độ trễ mạng hoặc tốc độ đọc của một tiến trình client thật.

### 6.1. Tạo client đọc chậm

Trong integration test, client có thể đọc một lượng nhỏ dữ liệu rồi nghỉ một khoảng ngắn. Đoạn code sau chạy trong thread của test client; `Thread.sleep()` ở đây không nằm trên event loop của Netty:

```java
try (Socket socket = new Socket()) {
    socket.setReceiveBufferSize(8 * 1024);
    socket.connect(new InetSocketAddress("127.0.0.1", serverPort));

    InputStream input = socket.getInputStream();
    byte[] chunk = new byte[512];
    int read;

    while ((read = input.read(chunk)) != -1) {
        // Giả lập ứng dụng client xử lý dữ liệu chậm.
        Thread.sleep(50);
    }
}
```

Kích thước receive buffer là một gợi ý cho hệ điều hành, không bảo đảm chính xác tốc độ hoặc thời điểm channel chuyển sang unwritable. Hãy chạy test đủ lâu và gửi lượng dữ liệu có giới hạn để quan sát xu hướng, không dùng một vòng lặp vô hạn có thể làm cạn bộ nhớ của môi trường test.

### 6.2. Tạo tải outbound có giới hạn

Trên server, tạo các frame có kích thước cố định theo lịch của event loop. Ví dụ, gửi frame 4 KiB mỗi mili giây trong một số lượng hữu hạn:

```java
long[] sequence = {0};
int[] remaining = {10_000};
Runnable[] sendNext = new Runnable[1];

sendNext[0] = () -> {
    if (!channel.isActive() || remaining[0] == 0) {
        return;
    }
    remaining[0]--;

    ByteBuf frame = channel.alloc().buffer(4 * 1024);
    frame.writeLong(sequence[0]++);
    frame.writeZero(4 * 1024 - Long.BYTES);

    // Lần đo baseline có thể ghi nhận isWritable nhưng vẫn gửi để thấy
    // hàng đợi thay đổi ra sao. Sau đó bật cơ chế backpressure để so sánh.
    boolean writable = channel.isWritable();
    recordWritableSample(writable);
    channel.writeAndFlush(frame);

    if (remaining[0] > 0 && channel.isActive()) {
        channel.eventLoop().schedule(sendNext[0], 1, TimeUnit.MILLISECONDS);
    }
};

channel.eventLoop().execute(sendNext[0]);
```

Đây là tải baseline có chủ ý để quan sát tác động khi producer không tuân theo tín hiệu writable. Tác vụ tự dừng khi channel đóng hoặc đã phát đủ 10.000 frame. Khi chuyển sang phiên bản có backpressure, chỉ đưa message vào hàng đợi giới hạn và gọi `drain()` khi channel writable. `recordWritableSample` đại diện cho hàm ghi metric của test harness.

### 6.3. Những điều cần quan sát

Ghi nhận các chỉ số sau theo từng channel:

- Số lần `isWritable()` chuyển sang `false` và thời gian channel ở trạng thái đó.
- `bytesBeforeUnwritable()` và `bytesBeforeWritable()` tại thời điểm lấy mẫu.
- Số byte và số message đang chờ trong queue của ứng dụng.
- Số message bị gộp, bỏ hoặc từ chối; số client bị đóng do vượt hạn mức.
- Số lần write thất bại, độ trễ xử lý và mức sử dụng heap/direct memory.
- Độ trễ của event loop và thời gian phản hồi của các client khác.

Không nên khẳng định queue phải đạt đúng một con số tại một thời điểm cố định. Kết quả phụ thuộc kernel, socket buffer, tốc độ đọc, kích thước frame và tải máy. Tiêu chí quan trọng là queue ứng dụng có giới hạn, producer phản ứng với tín hiệu backpressure và một client chậm không làm bộ nhớ tăng không giới hạn.

## 7. Kiểm thử logic bằng `EmbeddedChannel`

`EmbeddedChannel` phù hợp để kiểm tra các nhánh logic có tính quyết định:

1. Queue nhận message khi còn đủ byte và message budget.
2. Queue từ chối message vượt giới hạn và giải phóng `ByteBuf` bị từ chối.
3. `drain()` chuyển message sang outbound pipeline và cập nhật đúng số byte đang chờ.
4. `releaseAll()` giải phóng toàn bộ message còn lại khi channel đóng.
5. Handler phát tín hiệu pause/resume đúng khi trạng thái writable thay đổi trong test harness.

Ví dụ kiểm tra giới hạn byte và reference count bằng JUnit:

```java
@Test
void rejectsMessageWhenByteBudgetIsExceeded() {
    BoundedOutboundQueue queue = new BoundedOutboundQueue(64, 4);

    ByteBuf accepted = Unpooled.buffer(48).writeZero(48);
    ByteBuf rejected = Unpooled.buffer(32).writeZero(32);

    assertTrue(queue.offer(accepted));
    assertFalse(queue.offer(rejected));
    assertEquals(0, rejected.refCnt());
    assertEquals(48, queue.queuedBytes());

    queue.releaseAll();
    assertEquals(0, accepted.refCnt());
    assertEquals(0, queue.queuedBytes());
}
```

Đoạn JUnit trên kiểm tra queue cô lập theo một thread; khi dùng queue trong handler, mọi thao tác phải chạy trên event loop của channel. Trong test đầy đủ, tạo `EmbeddedChannel`, gọi `drain()` trên event loop của channel, lấy message bằng `readOutbound()` và giải phóng message sau khi assertion hoàn tất. Có thể kiểm tra thêm giới hạn số message bằng nhiều buffer nhỏ. Để kiểm tra trạng thái writable do TCP thực sự gây ra, dùng integration test với socket và client đọc chậm; không suy ra hành vi kernel từ riêng `EmbeddedChannel`.

## 8. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `isWritable()` luôn là `true` | Tải chưa đủ lớn, client đọc đủ nhanh, flush thường xuyên hoặc watermark quá cao | Tăng thời gian test/tốc độ phát, giảm tốc độ đọc client và ghi nhận số byte chờ. |
| Channel `unwritable` trong thời gian dài | Client ngừng đọc, mạng lỗi hoặc tốc độ đọc thấp hơn tốc độ phát | Áp dụng timeout, giới hạn queue và chính sách đóng/gộp message. |
| Heap vẫn tăng dù channel đã unwritable | Producer vẫn tạo dữ liệu; queue ứng dụng không giới hạn; nhiều channel cùng giữ buffer | Kiểm tra queue trước Netty, ngân sách toàn cục, kích thước message và nơi giữ reference. |
| Client nhanh cũng bị chậm | Event loop bị chặn hoặc một handler xử lý batch quá lâu | Loại bỏ blocking I/O, sleep và chờ đồng bộ; giới hạn kích thước batch; offload công việc blocking/CPU nặng. |
| Rò rỉ direct memory hoặc lỗi reference count | Buffer bị giữ lại sau khi queue bị loại bỏ hoặc release sai số lần | Xác định rõ quyền sở hữu từng `ByteBuf`; release khi drop/close; không release sau khi đã chuyển quyền sở hữu cho pipeline. |
| Queue nhỏ nhưng số lượng kết nối lớn vẫn làm cạn bộ nhớ | Chỉ có giới hạn theo từng channel | Thêm ngân sách tổng, giới hạn kết nối và metric tổng byte đang chờ. |

Một write future hoàn tất thành công chỉ cho biết thao tác ghi ở phía local đã hoàn tất theo transport của Netty. Nó không chứng minh ứng dụng client đã xử lý message. Nếu nghiệp vụ cần xác nhận xử lý, giao thức phải có acknowledgement ở tầng ứng dụng.

## 9. Bài thực hành

Hãy xây dựng một server phát frame 4 KiB cho hai client: một client đọc nhanh và một client đọc chậm. Dùng watermark low 32 KiB/high 64 KiB để bắt đầu quan sát, sau đó điều chỉnh theo kết quả đo.

Thực hiện lần lượt:

1. Chạy baseline: producer gửi theo lịch mà không dừng khi `isWritable()` là `false`. Ghi nhận thời điểm chuyển trạng thái, lượng dữ liệu chờ và bộ nhớ sử dụng.
2. Thêm queue riêng cho từng client, giới hạn cả byte và số message. Chọn hạn mức ban đầu 256 KiB và 256 message để có điểm xuất phát cho thử nghiệm.
3. Chỉ drain khi channel writable; xử lý `channelWritabilityChanged` để tiếp tục drain khi channel phục hồi. Giới hạn số message trong mỗi batch để event loop còn thời gian xử lý channel khác.
4. Khi queue đầy, thử hai chính sách phù hợp với hai loại dữ liệu: gộp trạng thái mới nhất cho client cập nhật giao diện và đóng client đối với luồng dữ liệu yêu cầu đầy đủ.
5. Đóng client khi queue còn dữ liệu và xác minh mọi `ByteBuf` đang chờ được giải phóng.
6. Chạy lại với nhiều client và bổ sung ngân sách outbound toàn cục. So sánh độ trễ của client nhanh trước và sau khi thêm backpressure.

Hoàn thành khi bạn chứng minh được rằng queue ứng dụng không vượt hạn mức, client chậm được xử lý theo chính sách đã chọn, buffer được giải phóng khi drop/close, và event loop vẫn phản hồi trong lúc một kết nối bị nghẽn. Ghi lại watermark, hạn mức queue, tốc độ producer/consumer và số liệu đo để người khác có thể lặp lại thử nghiệm.
