# Client chậm, mạng chậm và sự tích tụ dữ liệu

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server bất đồng bộ với Netty, làm việc với `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời học quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Một vấn đề xuyên suốt các kỹ năng này là: **ứng dụng có thể tạo dữ liệu nhanh hơn tốc độ đường truyền hoặc phía nhận tiêu thụ dữ liệu**.

Bài học thuộc chương **Nền tảng mạng**. Ta sẽ giải thích điều gì xảy ra khi client đọc chậm, khi đường truyền giảm tốc độ, vì sao bộ đệm tích tụ, và cách thiết kế luồng gửi phù hợp trong Netty.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tốc độ sản xuất dữ liệu**, **tốc độ gửi được qua mạng**, và **tốc độ phía nhận xử lý**.
- Chỉ ra những vị trí dữ liệu có thể nằm chờ: hàng đợi ứng dụng, outbound buffer của Netty, bộ đệm socket của hệ điều hành, dữ liệu đang truyền và bộ đệm phía nhận.
- Hiểu quan hệ giữa TCP flow control, tình trạng nghẽn mạng, client chậm và tăng bộ nhớ phía server.
- Giải thích ý nghĩa của `Channel.isWritable()`, `ChannelOption.WRITE_BUFFER_WATER_MARK` và `channelWritabilityChanged()`.
- Tạo một bộ phát dữ liệu có giới hạn trong Netty; biết khi nào tạm ngừng sản xuất, tạm ngừng đọc nguồn, giảm tốc độ, bỏ dữ liệu hoặc đóng kết nối.
- Xác định đúng các dấu hiệu backpressure và tránh chặn `EventLoop`.

## 2. Tốc độ không cân bằng: dữ liệu phải chờ ở đâu đó

Giả sử một server đẩy thông báo tới client:

- Server tạo dữ liệu ở tốc độ **4 MiB/s**.
- Client và đường truyền chỉ tiêu thụ được **1 MiB/s** trong một khoảng thời gian.
- Chênh lệch **3 MiB/s** phải được lưu ở đâu đó, bị giới hạn lại hoặc bị loại bỏ.

Nếu ứng dụng vẫn cứ tạo và xếp dữ liệu mà không có giới hạn, mức tăng hàng đợi trong mô hình đơn giản là:

```text
Tốc độ tăng hàng đợi ≈ max(0, tốc độ dữ liệu đến - tốc độ dữ liệu đi)

4 MiB/s - 1 MiB/s = 3 MiB/s
Sau 60 giây: 3 MiB/s × 60 s = 180 MiB
```

Với **100 kết nối** có cùng chênh lệch tốc độ, lượng dữ liệu chờ theo mô hình trên đạt khoảng **17,6 GiB** sau một phút. Đây là phép tính minh họa cho **hàng đợi không giới hạn**; thực tế TCP và các giới hạn buffer có thể làm nghẽn hoặc buộc ứng dụng phải giảm tốc độ sớm hơn.

Một cách diễn đạt tổng quát:

```text
Nếu tốc độ tạo > tốc độ tiêu thụ trong thời gian dài:
    hàng đợi tăng liên tục, cho đến khi có cơ chế điều tiết hoặc gặp giới hạn.
Nếu tốc độ tạo < tốc độ tiêu thụ:
    phần dữ liệu đang chờ có cơ hội được giải phóng.
```

Tốc độ mạng không ổn định: client có thể đang tải tệp, chuyển Wi-Fi sang mạng di động, bị CPU bận, ngừng đọc socket, hoặc mạng có RTT cao và mất gói. Vì vậy, một kết nối được thiết lập thành công **không đồng nghĩa** nó luôn có đủ khả năng nhận dữ liệu.

## 3. “Client chậm” và “mạng chậm” có khác nhau không?

| Tình huống | Điều xảy ra | Tác động thường thấy |
|---|---|---|
| **Client đọc chậm** | Ứng dụng client không gọi đọc đủ nhanh hoặc xử lý message quá lâu | Receive buffer phía client đầy dần; TCP giới hạn lượng dữ liệu server được gửi |
| **Đường truyền chậm** | Băng thông nhỏ hơn tốc độ phát dữ liệu | Dữ liệu phía server chờ lâu hơn; thông lượng hoàn thành thấp |
| **RTT cao/mất gói** | ACK tới muộn, TCP truyền lại hoặc giảm congestion window | Nhiều dữ liệu đang truyền; thông lượng có thể giảm dù CPU hai phía rảnh |
| **Server sản xuất quá nhanh** | Bộ phát/handler tạo dữ liệu nhanh hơn khả năng outbound của channel | Hàng đợi ứng dụng hoặc outbound của Netty tăng |
| **Nhiều client chậm cùng lúc** | Mỗi channel có bộ đệm và trạng thái độc lập | Tổng bộ nhớ, file descriptor và tải event loop tăng theo số kết nối |

“Chậm” phải xét theo **hướng dữ liệu**. Với server gửi dữ liệu cho client, client chậm là phía **nhận chậm**, dẫn tới backpressure trên **outbound channel của server**. Với server nhận dữ liệu do client gửi lên, vấn đề tương tự có thể xuất hiện ở **inbound** nếu server không xử lý kịp.

### Sơ đồ đường đi của dữ liệu TCP

```mermaid
flowchart LR
    P["Bộ phát trong ứng dụng<br/>producer / handler"] --> A["Hàng đợi ứng dụng<br/>(nếu có)"]
    A --> N["Netty outbound buffer<br/>write / flush"]
    N --> K["Bộ đệm gửi TCP<br/>của hệ điều hành"]
    K --> W["Mạng: giới hạn<br/>băng thông, RTT, mất gói"]
    W --> R["Bộ đệm nhận TCP<br/>của client"]
    R --> C["Ứng dụng client<br/>đọc và xử lý"]
```

Không phải ứng dụng nào cũng tạo đủ mọi hàng đợi trong sơ đồ: một producer có thể ghi trực tiếp vào Netty và không dùng hàng đợi ứng dụng. Tuy nhiên, **đẩy áp lực sang lớp kế tiếp không làm mất đi chênh lệch tốc độ**.

Một số dữ liệu đã được TCP tiếp nhận vẫn có thể đang nằm trong send buffer của hệ điều hành hoặc đang truyền. Một số dữ liệu phía nhận đã được kernel nhận nhưng ứng dụng client vẫn chưa đọc. Các lớp này không được đo bởi một bộ đếm duy nhất.

## 4. TCP flow control và congestion control giới hạn tốc độ truyền

TCP giải quyết hai vấn đề khác nhau:

**Flow control (điều khiển luồng)** bảo vệ bộ đệm nhận của peer. Trong TCP, phía nhận quảng bá một **receive window** cho biết nó còn có thể tiếp nhận bao nhiêu dữ liệu chưa được xác nhận phù hợp với cơ chế TCP hiện tại. Nếu client ngừng đọc khiến receive buffer đầy, cửa sổ nhận có thể thu hẹp, thậm chí về **zero window**. Khi đó, TCP server không thể tiếp tục đẩy dữ liệu mới vô hạn qua đường truyền như bình thường.

**Congestion control (điều khiển tắc nghẽn)** điều chỉnh tốc độ theo dấu hiệu tắc nghẽn trên đường mạng; ví dụ ảnh hưởng của ACK, mất gói, RTT và thuật toán TCP trên hệ điều hành. Nó có thể hạn chế lượng dữ liệu chưa được xác nhận ngay cả khi client vẫn đọc nhanh.

Hai cơ chế này giúp **tránh làm ngập mạng hoặc bộ đệm TCP**, nhưng không tự quyết định ứng dụng nên làm gì với dữ liệu còn chờ ở cấp cao hơn. Nếu server tiếp tục gọi `writeAndFlush()` hàng triệu lần dù kết nối đang nghẽn, dữ liệu có thể tích tụ trong **outbound buffer của Netty** hoặc hàng đợi do ứng dụng tự tạo.

> **Điểm cốt lõi:** TCP flow control là cơ chế ở tầng vận chuyển. **Application backpressure** là quyết định của chương trình: ngừng tạo, giảm tốc độ, trì hoãn đọc nguồn hoặc xử lý dữ liệu theo chính sách. Hai lớp cần phối hợp.

### “Ghi thành công” không đồng nghĩa “client đã xử lý”

Với Netty, `channel.write(...)` xếp dữ liệu vào pipeline/outbound; `flush()` yêu cầu đẩy các bản ghi đang chờ tới transport. `writeAndFlush(msg)` kết hợp cả hai. Tất cả có thể hoạt động bất đồng bộ.

Một `ChannelFuture` của thao tác ghi thành công **không phải bằng chứng client đã đọc, giải mã hoặc xử lý dữ liệu**. Trong TCP thông thường, dữ liệu có thể chỉ vừa được bàn giao cho socket/send buffer theo khả năng vận chuyển. Cần một **ACK ở tầng ứng dụng** nếu nghiệp vụ yêu cầu xác nhận client thực sự đã xử lý message.

Ngược lại, socket TCP chưa đóng và future chưa báo lỗi **không bảo đảm** tiến độ gửi sẽ đủ nhanh.

## 5. Backpressure là gì?

**Backpressure** là cơ chế để phía tiêu thụ chậm khiến phía tạo dữ liệu phải điều chỉnh tốc độ hoặc lượng dữ liệu đang chờ. Với Netty server:

```text
Producer / upstream
       |
       v
  Netty TCP Channel -- outbound bị nghẽn --> client
       |
       +-- Channel trở thành không writable
               |
               +-- Ngừng phát thêm dữ liệu
               +-- Chờ dấu hiệu writable trở lại
               +-- Tiếp tục với số lượng có giới hạn
```

Các cách ứng dụng đáp lại áp lực gồm:

1. **Tạm ngừng producer có thể điều khiển:** ngừng đọc tiếp file, ngừng yêu cầu bản ghi từ nguồn, giảm nhu cầu từ reactive stream.
2. **Giảm tốc độ hoặc gom lô:** gửi từng batch nhỏ, hạn chế dữ liệu mỗi tick, chỉ flush khi thích hợp.
3. **Hàng đợi có giới hạn:** đặt trần số message/byte và quy định cách xử lý khi đầy.
4. **Bỏ dữ liệu cũ/mới, gộp trạng thái:** phù hợp với cập nhật tiến độ, giá trị cảm biến hoặc snapshot có thể thay thế; **không phù hợp** với dữ liệu nghiệp vụ đòi hỏi giao đủ.
5. **Đóng kết nối chậm kéo dài:** khi SLA hoặc giới hạn tài nguyên bị vượt; cần quy tắc rõ ràng và thông báo/lưu vết phù hợp.

Phương án cụ thể phụ thuộc ngữ nghĩa: luồng telemetry có thể chấp nhận bỏ mẫu; chuyển tiền, đơn hàng hoặc dữ liệu audit thì thường phải dùng lưu trữ bền vững, xác nhận và cơ chế retry/idempotency thích hợp.

**Rate limiting** và **backpressure** liên quan nhưng khác nhau: rate limiting áp trần tốc độ theo chính sách; backpressure phản ứng với khả năng xử lý của phía dưới. Một hệ thống thực tế có thể dùng cả hai.

## 6. Netty xác định outbound đang có áp lực như thế nào?

Trong Netty 4.1.x, các API quan trọng trên TCP `Channel`:

| API | Ý nghĩa khi dùng để điều tiết |
|---|---|
| `channel.isWritable()` | Cho biết channel hiện được Netty coi là có thể nhận thêm ghi theo trạng thái writability |
| `ChannelOption.WRITE_BUFFER_WATER_MARK` | Cấu hình ngưỡng thấp/cao cho lượng dữ liệu outbound đang chờ trong buffer của channel |
| `channelWritabilityChanged(ctx)` | Sự kiện báo trạng thái writable của channel đã thay đổi |
| `channel.bytesBeforeUnwritable()` | Số byte ước tính còn có thể thêm trước khi channel trở thành không writable theo cơ chế của Netty |
| `channel.bytesBeforeWritable()` | Khi không writable, số byte pending ước tính phải giảm trước khi writable trở lại |
| `ChannelFuture` | Cho biết kết quả hoàn thành của một thao tác ghi cụ thể; không thay thế tín hiệu nhu cầu của consumer |

Một cấu hình ví dụ cho **mỗi accepted TCP child channel**:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        32 * 1024, // low watermark: 32 KiB
        64 * 1024  // high watermark: 64 KiB
    )
);
```

Đường đi trạng thái về mặt ý tưởng:

```text
pending outbound bytes tăng vượt high watermark
                      |
                      v
             isWritable() == false
                      |
                      | Netty tiếp tục đẩy dữ liệu cũ ra transport
                      v
pending outbound bytes giảm xuống dưới low watermark
                      |
                      v
             isWritable() == true
```

**Hai ngưỡng** tạo ra vùng đệm để tránh bật/tắt liên tục khi lượng pending dao động quanh một con số. Trong thực tế, còn có những lý do khác khiến channel không writable (chẳng hạn trạng thái writability do ứng dụng/handler đặt), nên đừng mặc định mọi lần đổi trạng thái đều do watermark.

Ba điều cần nhớ:

- **`isWritable() == false` không tự động từ chối lệnh `write`.** Nếu code tiếp tục ghi, buffer vẫn có thể tăng; **ứng dụng phải tự ngừng tạo dữ liệu**.
- **High watermark không phải giới hạn bộ nhớ cứng.** Một message lớn có thể làm pending vượt ngưỡng; còn có các queue khác và overhead của từng message.
- **Ngưỡng này không đo tổng bộ nhớ TCP, TLS hay ứng dụng.** `SO_SNDBUF` quản lý send buffer ở hệ điều hành, khác với write-buffer watermark ở Netty. Tăng hai thông số lên rất lớn thường chỉ trì hoãn việc áp lực lộ ra.

Với server Netty, cấu hình `childOption(...)` áp dụng cho từng accepted child; `option(...)` trên server bootstrap có phạm vi khác. Khi điều tiết dữ liệu gửi cho một client, hãy quan sát **đúng child channel đang phục vụ client đó**.

## 7. Ví dụ Netty: producer phát từng batch và dừng khi không writable

Ví dụ dưới đây tạo một TCP server trên `127.0.0.1:8080`. Mỗi client được gắn một handler riêng với bộ phát dữ liệu giả lập:

- Mỗi lần phát nhiều nhất **16 frame**, mỗi frame **1024 byte**.
- Mỗi lần phát cách nhau ít nhất **20 ms** trong trạng thái bình thường, tương đương mức phát danh nghĩa tối đa khoảng **800 KiB/s** cho mỗi client.
- Khi `isWritable() == false`, không xếp thêm frame; khi có `channelWritabilityChanged` và writable trở lại, mới đặt lịch phát tiếp.
- Sau **30 giây**, server kết thúc demo.
- Dữ liệu giả lập có **frame cố định 1024 byte**, 8 byte đầu lưu sequence number. TCP chỉ cung cấp **dòng byte**, nên phía nhận phải tự giữ ranh giới frame nếu muốn giải mã.

Đây là ví dụ minh họa cho dự án Java đã khai báo dependency **Netty 4.1.x**.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class SlowClientBackpressureDemo {
    private static final int FRAME_BYTES = 1024;
    private static final int FRAMES_PER_BATCH = 16;
    private static final int TICK_MILLIS = 20;

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // Mỗi kết nối có producer và trạng thái riêng.
                        child.pipeline().addLast(new BoundedProducer());
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", 8080)
                .sync() // Chỉ chờ trong main, không chờ trong handler.
                .channel();

            System.out.println("Server listening: " + listener.localAddress());

            listener.eventLoop().schedule(
                () -> listener.close(), 30, TimeUnit.SECONDS
            );
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class BoundedProducer
            extends ChannelInboundHandlerAdapter {
        private ScheduledFuture<?> nextBatch;
        private long sequence;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            scheduleNext(ctx, 0);
            ctx.fireChannelActive();
        }

        private void scheduleNext(ChannelHandlerContext ctx, long delayMs) {
            Channel channel = ctx.channel();

            // Không bao giờ đặt nhiều lịch phát song song cho một channel.
            if (nextBatch != null || !channel.isActive()
                    || !channel.isWritable()) {
                return;
            }

            nextBatch = ctx.executor().schedule(() -> {
                nextBatch = null;
                produceBatch(ctx);
            }, delayMs, TimeUnit.MILLISECONDS);
        }

        private void produceBatch(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            if (!channel.isActive() || !channel.isWritable()) {
                return;
            }

            int produced = 0;

            // Giới hạn số frame trong mỗi lần chạy EventLoop.
            while (produced < FRAMES_PER_BATCH && channel.isWritable()) {
                ByteBuf frame = ctx.alloc().buffer(FRAME_BYTES);
                frame.writeLong(sequence++);
                frame.writeZero(FRAME_BYTES - Long.BYTES);

                // Sau write, quyền sở hữu message chuyển vào pipeline.
                // Không release thủ công chính frame này ở đây.
                ctx.write(frame).addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
                produced++;
            }

            // Flush một lần cho cả batch, thay vì mỗi frame một lần.
            if (produced > 0) {
                ctx.flush();
            }

            // Chỉ đặt lịch tiếp khi outbound vẫn có khả năng nhận dữ liệu.
            scheduleNext(ctx, TICK_MILLIS);
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            System.out.printf(
                "client=%s writable=%s beforeUnwritable=%d beforeWritable=%d%n",
                channel.remoteAddress(),
                channel.isWritable(),
                channel.bytesBeforeUnwritable(),
                channel.bytesBeforeWritable()
            );

            if (channel.isWritable()) {
                // Nếu bị tạm ngưng, writable trở lại sẽ đánh thức producer.
                scheduleNext(ctx, 0);
            }
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (nextBatch != null) {
                nextBatch.cancel(false);
                nextBatch = null;
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection failed: " + cause);
            ctx.close();
        }
    }
}
```

**Vì sao cấu trúc này không làm tràn producer nội bộ?**

1. `produceBatch()` chỉ tạo tối đa 16 frame, đồng thời kiểm tra `isWritable()` sau từng lần `write`. Không sinh ra danh sách hàng nghìn message rồi mới kiểm tra.
2. Producer **không tự lưu hàng đợi vô hạn**. Khi channel không writable, nó dừng và đợi tín hiệu thay đổi.
3. Chỉ có **một scheduled task đang chờ** cho mỗi channel; handler chạy tuần tự trên `EventLoop` của channel, không tạo thread riêng cho từng kết nối.
4. Khi kết nối đóng, tác vụ định kỳ đang chờ bị hủy. Lỗi bất đồng bộ từ write được chuyển về pipeline để handler xử lý.

Ví dụ cố ý tạo tải nhỏ theo batch để minh họa. Trong sản phẩm thực, nguồn dữ liệu có thể là file, DB, Kafka, message queue hoặc HTTP upstream; **phải tạm ngừng việc đọc/phát ở nguồn đó**, thay vì chỉ ngừng bước cuối rồi để queue phía trước tăng vô hạn.

**Lưu ý về tốc độ:** 800 KiB/s là **mức tạo dữ liệu danh nghĩa tối đa**, không phải thông lượng mạng được bảo đảm. Ghi log bằng `System.out.printf` ngay trên event loop chỉ nên dùng để học; hệ thống sản xuất nên dùng metrics/logging phù hợp để tránh I/O console làm chậm event loop.

## 8. Tạo client đọc chậm để quan sát

Đoạn sau là một chương trình Java socket thông thường, cố tình chỉ đọc tối đa 512 byte mỗi 200 ms. Chạy nó trong **tiến trình riêng**, sau khi đã mở server ở mục 7.

```java
import java.io.InputStream;
import java.net.Socket;
import java.util.concurrent.TimeUnit;

public final class SlowReaderClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 8080);
             InputStream input = socket.getInputStream()) {

            byte[] chunk = new byte[512];
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(20);
            long totalRead = 0;

            while (System.nanoTime() < deadline) {
                int bytes = input.read(chunk);
                if (bytes == -1) {
                    break;
                }
                totalRead += bytes;
                Thread.sleep(200); // Chỉ trong test client, KHÔNG trong Netty EventLoop.
            }

            System.out.println("Client read bytes = " + totalRead);
        }
    }
}
```

Tốc độ đọc ứng dụng của client ở đây xấp xỉ **2,5 KiB/s** khi các lần đọc nhận đủ 512 byte. Tuy nhiên, kernel client có thể tiếp nhận và đệm dữ liệu **nhanh hơn** tốc độ ứng dụng đọc trong một giai đoạn đầu. Do đó, thời điểm xuất hiện `writable=false` phụ thuộc kích thước socket buffer, hệ điều hành và tiến độ truyền; **không nên kỳ vọng log đổi trạng thái ở một mốc thời gian cố định**.

Cần quan sát:

- Lúc mới kết nối, channel có thể writable và producer phát bình thường.
- Khi các buffer ở phía nhận/đường truyền không tiêu thụ kịp, Netty có thể tích tụ pending outbound rồi báo không writable.
- Trong thời gian không writable, code **không sản xuất thêm frame** cho channel đó.
- Khi dữ liệu cũ được đẩy đi đủ để pending xuống dưới low watermark, producer được phép tiếp tục.

Client đọc từng khối 512 byte **không có nghĩa** server đã gửi “message 512 byte”. TCP là byte stream: ranh giới các lần `read` không giữ nguyên ranh giới các lần `write`. Để xử lý frame 1024 byte trong Netty client, có thể dùng `FixedLengthFrameDecoder(1024)` hoặc tự xây bộ giải mã tương đương.

## 9. Khi nguồn dữ liệu nằm ở một Channel khác: cần lan truyền backpressure ngược dòng

Trong TCP proxy hoặc gateway có hai kết nối:

```text
upstream TCP Channel  -- đọc dữ liệu -->  ứng dụng Netty
                                             |
                                             v
                                      downstream TCP Channel
                                             |
                                             v
                                        client chậm
```

Chỉ kiểm tra `downstream.isWritable()` rồi lưu mọi message nhận từ upstream vào `ArrayDeque` vô hạn **không giải quyết được áp lực**. Khi downstream không writable, ứng dụng cần **tạm ngừng đọc thêm upstream** (hoặc gửi tín hiệu giảm nhu cầu tới nguồn). Với TCP, việc tạm dừng đọc dần làm TCP receive window phía upstream thu hẹp, giúp áp lực đi ngược dòng.

Định hướng thiết kế (pseudocode, không phải handler Java hoàn chỉnh):

```text
on_upstream_data(message):
    downstream.writeAndFlush(message)  // chuyển quyền sở hữu message
    if !downstream.isWritable():
        upstream.config().setAutoRead(false)

on_downstream_writability_changed():
    if downstream.isWritable():
        upstream.config().setAutoRead(true)

on_channel_closed_or_write_failed():
    kết thúc/giải phóng tài nguyên cả hai hướng theo chính sách
```

Các điểm bắt buộc khi triển khai thực:

- `AUTO_READ=false` **không xóa** dữ liệu đã đến hoặc đã được đọc/buffering; việc giảm đọc cần thời gian để ảnh hưởng tới cửa sổ nhận TCP.
- Trong proxy **hai chiều**, mỗi hướng đọc/ghi và mỗi channel có trạng thái riêng. Không dùng nhầm `isWritable()` của upstream để quyết định khả năng gửi của downstream.
- Nếu hai channel chạy trên **hai EventLoop khác nhau**, cập nhật state và thao tác điều khiển channel phải được tổ chức an toàn theo execution context, thường lên lịch qua `channel.eventLoop().execute(...)` để dễ bảo đảm thứ tự.
- Chuyển một `ByteBuf` sang write bất đồng bộ đòi hỏi **quyền sở hữu/reference count** chính xác. Không tự `release` quá sớm; nếu cần giữ thêm tham chiếu phải `retain` và cân bằng `release`.
- Cần xử lý lỗi `ChannelFuture`, half-close, hủy, timeout và đóng peer; bật lại `AUTO_READ` không thể tự khôi phục kết nối đã mất.
- Nếu upstream là Kafka, database cursor, reactive stream hoặc nguồn ứng dụng, phải điều khiển **nhu cầu đọc của chính nguồn đó**; `AUTO_READ` chỉ tác động lên inbound socket của Netty.

Trong ứng dụng phân tầng, backpressure hiệu quả nhất khi có **đường truyền tín hiệu từ consumer về producer**. Nếu producer tiếp tục đổ dữ liệu vào một hàng đợi riêng không giới hạn, writable của TCP channel chỉ phản ánh một phần nguy cơ.

## 10. Vì sao `writeAndFlush` trong vòng lặp vô hạn là nguy hiểm?

Xét mã sau:

```java
// SAI: không có giới hạn sản xuất, không xét isWritable.
while (channel.isActive()) {
    ByteBuf msg = createMessage();
    channel.writeAndFlush(msg);
}
```

Nếu peer không đọc kịp, vòng lặp vẫn tạo message; `writeAndFlush` không phải lời gọi “chờ cho client đọc xong”. Kết quả có thể là:

- Bộ nhớ heap/direct memory tăng, GC tăng hoặc `OutOfMemoryError`.
- Nhiều write futures còn pending, độ trễ tăng.
- Nếu chạy ngay trên `EventLoop`, vòng lặp không nhường quyền xử lý cho I/O và các channel khác; các sự kiện flush/writability/close có thể không được xử lý kịp.
- Nếu chuyển sang thread pool mà vẫn ghi vô hạn, áp lực bị dịch sang queue của thread pool hoặc outbound buffer.

Một số lỗi tương tự:

| Anti-pattern | Vấn đề | Hướng sửa |
|---|---|---|
| Gọi `writeAndFlush` liên tục không giới hạn | Netty không tự giảm tốc độ producer | Kiểm tra writable, phát batch nhỏ, quản lý nhu cầu |
| Gọi `sync()`, `await()` trên write future trong handler | Có thể chặn hoặc gây deadlock trên event loop | Dùng `addListener(...)`/callback |
| `Thread.sleep(...)` trong handler | Chặn mọi channel dùng chung event loop | Dùng `ctx.executor().schedule(...)` hoặc tác vụ phù hợp |
| Tự xếp `ByteBuf` vào queue không giới hạn | Áp lực nằm ở queue ngoài Netty; khó quản lý release | Giới hạn queue và vòng đời reference count |
| Chỉ tăng `SO_SNDBUF`/watermark | Trì hoãn điểm bị nghẽn, tăng mức bộ nhớ có thể chiếm | Tính toán tổng ngân sách bộ nhớ và chính sách khi quá tải |
| Tắt `AUTO_READ` trên outbound channel rồi cho producer chạy tiếp | Nhầm hướng của cơ chế đọc | Điều tiết producer hoặc tạm ngừng inbound nguồn |
| Coi `writeFuture.isSuccess()` là “client đã xử lý” | Sai về bảo đảm nghiệp vụ | Dùng ACK ở tầng ứng dụng khi cần |

Đặc biệt: **đừng dùng `writeAndFlush` trên cùng một message sau khi đã giao quyền sở hữu của `ByteBuf` cho pipeline**, trừ khi xử lý reference counting đúng cách.

## 11. Hàng đợi hữu hạn và lựa chọn chính sách quá tải

Backpressure không chỉ là một câu lệnh `if (!channel.isWritable())`. Ở quy mô lớn, mỗi kết nối cần **ngân sách tài nguyên**, và hệ thống cần chính sách khi producer không thể dừng ngay.

| Loại dữ liệu | Hướng xử lý khi client chậm | Điều cần thận trọng |
|---|---|---|
| Cập nhật trạng thái mới nhất (ví dụ vị trí, tiến độ) | Giữ snapshot mới nhất, bỏ snapshot cũ | Chỉ áp dụng nếu trạng thái mới thay thế được trạng thái cũ |
| Telemetry thời gian thực có thể lấy mẫu | Sampling, coalescing, rate limiting | Ghi rõ dữ liệu nào có thể mất và tác động phân tích |
| Tệp tải xuống | Tạm ngừng đọc tệp/chunk mới khi outbound nghẽn | Không giữ cả tệp trong RAM |
| Event nghiệp vụ cần giao đủ | Queue hữu hạn, lưu bền vững hoặc cơ chế delivery/ACK | Xử lý duplicate, retry, thứ tự và idempotency |
| Client không phản hồi kéo dài | Timeout/giới hạn thời gian writable=false, đóng kết nối | Cần tránh đóng nhầm client chỉ chậm tạm thời |

Khi thiết kế quota, hãy tính theo **tổng các lớp đang giữ dữ liệu**, chẳng hạn:

```text
Memory budget ≈
    application queues
  + Netty outbound pending data và metadata
  + TLS/codec buffers
  + các vùng nhớ khác của tiến trình

Socket send/receive buffers nằm ở kernel và cũng tiêu thụ tài nguyên
hệ thống, dù không nhất thiết xuất hiện trong heap/direct memory của JVM.
```

Bản thân watermark **không thay thế** các giới hạn tổng: số kết nối tối đa, kích thước message, số request đang xử lý, thời gian chờ và quota theo client.

## 12. TLS, codec và ByteBuf làm bài toán nhiều lớp hơn

Trong một pipeline Netty có `SslHandler`, encoder, compressor hoặc aggregator:

- Một message ứng dụng có thể biến thành nhiều mảnh dữ liệu mạng, hoặc nhiều message được gom thành một frame.
- TLS/codec có thể giữ buffer riêng hoặc làm thay đổi số byte cần gửi so với payload ban đầu.
- `WriteBufferWaterMark` đo trạng thái outbound của channel theo cơ chế Netty, **không đo toàn bộ dữ liệu chờ ở mọi handler hoặc hệ thống bên ngoài**.
- Khi giữ dữ liệu `ByteBuf` chờ xử lý, mỗi tham chiếu phải có vòng đời rõ ràng. Handler như `SimpleChannelInboundHandler` thường tự release inbound message sau callback theo mặc định; giữ dữ liệu cho công việc bất đồng bộ cần `retain` hoặc copy có chủ đích và release đúng lúc.

Nếu áp dụng `Channel.isWritable()` sau pipeline TLS/codec, hãy coi đó là **một tín hiệu quan trọng**, nhưng vẫn cần quan sát queue phía ứng dụng, thời gian xử lý của handler và dung lượng pending ở các tầng khác.

## 13. TCP và UDP phản ứng khác nhau trước client chậm

Netty hỗ trợ cả TCP (`NioSocketChannel`) và UDP (`NioDatagramChannel`), nhưng bản chất điều tiết khác nhau.

| Thuộc tính | TCP | UDP |
|---|---|---|
| Kết nối | Có luồng byte hướng kết nối | Datagrams, không bắt buộc kết nối |
| Flow control tới peer | Có receive window của TCP | Không có cơ chế tương đương được UDP bảo đảm |
| Congestion/retransmission | TCP tích hợp cơ chế tắc nghẽn, truyền lại | UDP thuần không tự truyền lại hay bảo đảm giao gói |
| Phía gửi phát quá nhanh | Có thể gây pending writes/buffer và backpressure | Có thể làm đầy socket buffer, mất datagram ở mạng/receiver |
| Cách ứng dụng xử lý | Quan sát writable, điều tiết producer, tạm ngừng upstream | Tự pacing/rate limit, giới hạn queue, đo loss; thêm ACK/congestion control ở ứng dụng nếu cần |

Không nên áp dụng máy móc kết luận “peer sẽ đọc hết nếu đợi đủ lâu” của TCP sang UDP. Với UDP, một lệnh gửi thành công **không chứng minh** datagram đã đến nơi, và không có receive window TCP để tự buộc producer giảm tốc. Nếu nghiệp vụ cần độ tin cậy, hãy chọn giao thức ứng dụng có các bảo đảm tương ứng hoặc dùng TCP/giao thức transport phù hợp.

## 14. Quan sát và kiểm thử backpressure

Hãy đo **diễn biến theo thời gian**, không chỉ trạng thái kết nối:

- **Thông lượng đến/đi**: byte/s được producer tạo, byte/s hoàn thành ở tầng ghi, và nếu có thể, byte/s phía peer xác nhận xử lý.
- **Tình trạng writable**: số lần chuyển sang không writable, tổng thời gian không writable, thời gian chờ write future.
- **Tài nguyên**: heap, direct memory, GC, số kết nối, chiều dài và dung lượng queue riêng của ứng dụng.
- **Chất lượng mạng**: RTT, retransmission, nhận/gửi socket buffer, packet loss, thông số hệ điều hành phù hợp.
- **Hành vi tải**: client đóng bất thường, timeout, tốc độ phục hồi sau khi client đọc trở lại.

Có thể chia kiểm thử thành ba tình huống:

**Tình huống A — Client đọc bình thường.** Producer phát đều. Quan sát thông lượng ổn định, writable thường là true, không có queue lớn kéo dài.

**Tình huống B — Client đọc rất chậm hoặc tạm ngừng đọc.** Producer ban đầu vẫn có thể phát được vì kernel còn buffer. Sau đó, writable có thể chuyển false. Xác minh producer dừng xếp dữ liệu mới cho channel đó; bộ nhớ không tăng không giới hạn do queue ứng dụng của chính producer.

**Tình huống C — Client đọc trở lại.** Khi outbound drain xuống dưới low watermark, sự kiện writable có thể trở lại true. Xác minh producer tiếp tục mà không mất tính nhất quán của sequence/payload.

Với Netty, `EmbeddedChannel` có ích để **kiểm thử logic handler, codec và vòng đời `ByteBuf` một cách xác định**. Tuy nhiên, nó không mô phỏng đầy đủ kernel TCP send buffer, RTT hay receive window của client thật. Do đó:

- Dùng unit test/`EmbeddedChannel` để kiểm tra state machine, việc không sinh batch mới khi có tín hiệu unwritable, xử lý đóng channel và quản lý reference count.
- Dùng integration test qua TCP thật cùng client đọc chậm để thấy cơ chế backlog, network/OS buffers và các thay đổi writable xảy ra trong điều kiện thực.
- Tránh viết assertion phụ thuộc một thời điểm chính xác mà `isWritable()` phải đổi; sự kiện đó phụ thuộc hệ điều hành và cấu hình mạng.

## 15. Bài tập củng cố

1. **Tính backlog:** Server tạo 6 MiB/s, client tiêu thụ 2 MiB/s trong 45 giây. Trong mô hình không giới hạn, dữ liệu chờ tăng thêm bao nhiêu? (**Đáp án:** 180 MiB.)
2. **Đọc trạng thái:** `isWritable() == false` có khiến các lần `writeAndFlush()` tiếp theo tự động bị từ chối không? (**Không.** Ứng dụng phải chủ động giảm hoặc dừng ghi.)
3. **Phân biệt lớp:** Vì sao write future thành công chưa đủ để xác nhận client đã xử lý một đơn hàng? (**Vì write future phản ánh thao tác ghi của transport, không phải ACK nghiệp vụ từ client.**)
4. **Đọc code:** Nếu bỏ điều kiện `channel.isWritable()` và giới hạn `FRAMES_PER_BATCH` trong ví dụ, điều gì có thể xảy ra khi client ngừng đọc? (**Pending writes/bộ nhớ tăng; event loop có nguy cơ bị chiếm quá lâu.**)
5. **Thiết kế proxy:** Downstream của TCP proxy không writable. Tại sao chỉ tăng `SO_SNDBUF` không giải quyết vấn đề gốc? (**Nguồn còn tạo dữ liệu nhanh hơn khả năng tiêu thụ; cần lan truyền backpressure hoặc giới hạn dữ liệu.**)
6. **Đánh giá tính đúng:** Telemetry có thể bỏ dữ liệu cũ nhưng log giao dịch không được mất. Hãy chọn chính sách queue/ACK/retry khác nhau và giải thích lý do.
7. **Thực nghiệm:** Chạy demo với client đọc nhanh và client đọc chậm, ghi nhận trạng thái writable, pending/timeouts và thời điểm hồi phục; giải thích vì sao kết quả giữa các máy có thể khác nhau.

Khi xây dựng hệ thống Netty, **tốc độ tạo dữ liệu phải được gắn với khả năng tiêu thụ thực tế**. Sự kiện bất đồng bộ, `ChannelFuture` và event loop giúp tránh chặn thread nhưng không tự bảo đảm bộ nhớ hữu hạn. Thiết kế đúng cần quản lý dữ liệu đang chờ, truyền tín hiệu backpressure về nguồn, giữ vòng đời `ByteBuf` chính xác và kiểm thử cả trường hợp phía nhận trở nên chậm.
