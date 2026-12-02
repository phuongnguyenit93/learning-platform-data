# Giới hạn hàng đợi nghiệp vụ và công việc đang xử lý

> **Chương:** Kiểm soát tải  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ với Netty, sử dụng `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, `ByteBuf`, backpressure và quản lý vòng đời.  
> **Trọng tâm:** Đặt giới hạn rõ ràng cho **số tác vụ đang thực thi**, **số tác vụ chờ**, và **số request đã nhận nhưng chưa hoàn tất**. Khi tải vượt khả năng xử lý, hệ thống phải làm chậm nguồn gửi hoặc từ chối có kiểm soát, thay vì tích lũy công việc vô hạn trong bộ nhớ.

## 1. Vì sao phải giới hạn cả hàng đợi lẫn công việc đang xử lý?

Netty có `EventLoop` làm việc bất đồng bộ, nhưng điều đó không khiến CPU, cơ sở dữ liệu hoặc dịch vụ downstream có năng lực vô hạn. Một `Channel` có thể nhận dữ liệu nhanh hơn tốc độ nghiệp vụ xử lý. Nếu ứng dụng lập tức đưa mọi request vào hàng đợi `ExecutorService` không giới hạn, lượng công việc chờ và thời gian đợi sẽ tăng theo tải.

Ví dụ một server xử lý đơn hàng có 8 worker. Mỗi request cần trung bình 100 ms trong một thao tác nghiệp vụ. Trong điều kiện lý tưởng mỗi worker xử lý khoảng 10 request/s, nên tổng năng lực chỉ khoảng **80 request/s**. Nếu client tạo 200 request/s liên tục, phần tải dư **120 request/s** sẽ bị đẩy vào hàng đợi, bất kể Netty đọc TCP nhanh đến đâu.

Một hàng đợi dài gây nhiều vấn đề đồng thời:

- **Tăng độ trễ đuôi:** request nằm trong queue hàng giây trước khi bắt đầu xử lý; SLA có thể hết hạn ngay trong lúc chờ.
- **Chiếm heap/native memory:** mỗi task giữ request, `ByteBuf`, object graph, callback, trace context hoặc tài nguyên liên quan.
- **Tạo quá tải dây chuyền:** retry và timeout từ phía client khiến lượng công việc mới càng tăng.
- **Che giấu trạng thái quá tải:** CPU có thể chưa chạm 100% nhưng hàng đợi và thời gian chờ đã tăng không ngừng.
- **Gây bất công giữa client:** một kết nối nhiều request có thể chiếm phần lớn slot chung, làm client khác bị chậm.
- **Làm sự cố kéo dài:** khi nguồn tải đã giảm, backlog khổng lồ vẫn cần rất lâu để xử lý hết.

Mục tiêu là quản lý **work in progress (WIP)**, gồm cả request đang chạy và request đã được chấp nhận nhưng còn chờ. Với một request đã có response nhưng chưa gửi xong do peer đọc chậm, tài nguyên liên quan cũng nên tiếp tục được tính trong ngân sách cho đến khi giải phóng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt hàng đợi inbound, hàng đợi nghiệp vụ, công việc đang chạy và bộ đệm outbound của Netty.
2. Thiết kế các hạn mức **global**, **theo Channel** và **theo tài nguyên downstream**.
3. Hiểu điểm khác nhau giữa `setAutoRead(false)`, `Channel.isWritable()`, `WriteBufferWaterMark` và cơ chế giới hạn số task trong `ThreadPoolExecutor`.
4. Lắp một pipeline Netty giới hạn task và queue, có chính sách từ chối khi đầy, không chặn `EventLoop`.
5. Giải phóng permit và `ByteBuf` đúng một lần ở đường thành công, lỗi, đóng kết nối và hủy.
6. Đo queue wait, WIP, rejection rate và kiểm thử hệ thống dưới tải vượt năng lực.

## 2. Những hàng đợi nào đang tồn tại?

Đừng gọi chung mọi dữ liệu chưa xử lý là “queue”. Từng lớp có giới hạn và dấu hiệu nghẽn riêng.

| Nơi tích lũy | Dữ liệu tồn tại | Cách điều khiển chính | Điều cần đo |
| --- | --- | --- | --- |
| TCP receive buffer / đầu vào của `Channel` | Byte đã đến kernel hoặc Netty | Tạm ngừng đọc, TCP receive window, giới hạn frame | Inbound bytes, tốc độ nhận, connections |
| Bộ giải mã giao thức | Byte/message chưa tạo thành frame hoàn chỉnh | `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, giới hạn body | Frame size, decode errors, bộ nhớ |
| **Business queue** | Task đã được chấp nhận nhưng chưa chạy | `ArrayBlockingQueue` hoặc queue bounded tương đương | Queue depth, thời gian chờ, rejection |
| **Active business work** | Task đang thực hiện CPU/I/O | Worker count, semaphore, downstream concurrency limit | Active count, execution duration |
| Pending request theo `Channel` | Request của client chưa có kết quả cuối | Per-channel WIP quota, `autoRead`, timeout | Outstanding/channel, fairness |
| Outbound write buffer | Response chưa được ghi xuống socket | `Channel.isWritable()`, write buffer watermarks | Pending outbound bytes, writability |
| Tài nguyên downstream | Query DB, RPC, connection-pool lease | Semaphore riêng, bounded DB pool, timeout | Active/queued downstream requests |

**Không có một công tắc Netty duy nhất giới hạn được tất cả những hàng đợi này.** Ví dụ `WriteBufferWaterMark` quản lý ngưỡng trạng thái writable theo số byte outbound đang chờ trong `ChannelOutboundBuffer`; nó **không** giới hạn business queue hay số request đang chờ database. Ngược lại, giới hạn kích thước `ThreadPoolExecutor` không tự động ngăn Netty tiếp tục giải mã thêm hàng nghìn request trong cùng một lần đọc.

### 2.1. Các trạng thái của một request

```mermaid
flowchart LR
    A["TCP bytes"] --> B["Framing / decode"]
    B --> C{"Admission control"}
    C -->|"Còn ngân sách"| D["Business queue (bounded)"]
    D --> E["Worker đang xử lý"]
    E --> F["Response pending write"]
    F --> G["Hoàn tất / giải phóng slot"]
    C -->|"Hết ngân sách"| H["Từ chối / đóng hoặc tạm dừng"]
```

Có thể định nghĩa các đại lượng:

- `active_work`: số công việc thực sự đang thực thi nghiệp vụ.
- `queued_work`: số công việc đã chấp nhận nhưng chưa bắt đầu thực thi.
- `outstanding_work`: số request đã nhận mà chưa hoàn tất toàn bộ vòng đời, có thể gồm cả response đang chờ ghi.
- `rejected_work`: số request bị từ chối vì vượt capacity.
- `queue_wait`: thời gian từ lúc nhận vào queue đến lúc worker bắt đầu.
- `work_duration`: thời gian thực thi thực tế, không tính queue wait.

Nếu đếm `outstanding` tới lúc ghi response xong, thông thường **`outstanding >= active + queued`**; hai giá trị còn khác nhau bởi giai đoạn response/cleanup. Cần ghi rõ ngữ nghĩa metric để không hiểu sai số liệu.

## 3. Xác định ngân sách tải bằng con số

### 3.1. Chọn giới hạn theo năng lực thực

Sơ bộ có thể dùng định luật Little cho một hệ ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang có trong hệ thống, `λ` là tốc độ hoàn tất trung bình (request/s) và `W` là thời gian trung bình request ở trong hệ thống (giây). Công thức giúp nhận diện xu hướng: khi tốc độ tới cao hơn năng lực hoàn tất trong thời gian dài, hàng đợi không có giới hạn sẽ tăng mãi.

Chọn giới hạn phải dựa trên tải đo được, p95/p99 latency, yêu cầu SLA và năng lực DB/CPU của môi trường thật. Tăng queue length không thể tạo thêm năng lực xử lý; nó chủ yếu đổi tỷ lệ từ chối thành thời gian chờ.

Ví dụ minh họa có thể đặt:

| Hạn mức | Giá trị giả định | Ý nghĩa |
| --- | ---: | --- |
| Worker xử lý nghiệp vụ | 4 | Tối đa 4 task chạy trong pool demo |
| Hàng đợi trong pool | 64 | Tối đa 64 task đã được nhận và đang chờ worker |
| Tổng slot tiếp nhận toàn server | 68 | Giới hạn toàn cục, gồm chạy, chờ và có thể đang gửi response |
| Ngưỡng ngừng đọc của một `Channel` | 16 | Tạm dừng tiếp tục nhận khi pending đạt ngưỡng |
| Ngưỡng đọc lại của một `Channel` | 8 | Chỉ resume khi pending giảm đủ để tránh bật/tắt liên tục |
| Giới hạn cứng theo `Channel` | 24 | Chặn burst decoder vượt ngưỡng mềm |

Đây là **giá trị dạy học, không phải mặc định cho production**. Dùng hai ngưỡng `HIGH=16`, `LOW=8` tạo hysteresis: một Channel đang bị tạm dừng chỉ được đọc lại sau khi backlog giảm đáng kể, tránh dao động do mỗi task hoàn thành.

### 3.2. Hạn mức đa tầng

Một hệ thống thực tế nên nghĩ đến ngân sách ở các tầng riêng:

```text
Global accepted requests <= GLOBAL_MAX
  ├── Per-channel accepted requests <= CHANNEL_HARD_LIMIT
  ├── Business workers running <= WORKER_COUNT
  ├── Business queued <= QUEUE_CAPACITY
  └── Downstream concurrency <= DB/RPC_LIMIT
```

Các giới hạn cần phối hợp với nhau. Một Global semaphore không đủ bảo đảm công bằng giữa clients; per-channel quota giảm nguy cơ một kết nối độc chiếm; giới hạn downstream riêng ngăn nhiều worker cùng làm nghẽn DB.

**Theo số lượng và theo byte:** một request 10 KB và request 10 MB không có chi phí bộ nhớ tương đương. Khi payload có kích thước thay đổi mạnh, thêm ngân sách `queued_bytes`, giới hạn kích thước frame/body, hoặc tách queue theo loại tác vụ.

### 3.3. Chọn phản ứng khi đầy

Có ba lựa chọn thông dụng, phụ thuộc giao thức:

1. **Tạm dừng đọc** bằng `channel.config().setAutoRead(false)` để giảm tốc độ nạp vào ứng dụng. Khi áp lực giảm, bật lại theo điều kiện rõ ràng.
2. **Từ chối có kiểm soát** ở điểm admission: HTTP có thể trả 429 hoặc 503 và `Retry-After` theo chính sách; giao thức TCP riêng có thể trả một frame lỗi giới hạn ngắn hoặc đóng kênh.
3. **Giảm tốc độ phát từ nguồn**: trong một giao thức hai chiều có credit/window hoặc ACK, phía nhận quảng bá số request còn chấp nhận; phía gửi tự giới hạn inflight.

Không nên tạo hàng đợi vô hạn để thay thế quyết định từ chối. Khi outbound đang quá tải, việc gửi thêm quá nhiều response “busy” còn có thể tăng nghẽn; có thể phải đóng channel thay vì xếp thêm thông báo lỗi.

## 4. Phối hợp `autoRead`, `isWritable` và giới hạn business queue

### 4.1. `setAutoRead(false)` làm gì?

Khi `AUTO_READ` đang bật, Netty tự tạo các lượt đọc inbound. Gọi `channel.config().setAutoRead(false)` dừng việc **tiếp tục tự động lên lịch đọc từ transport**, không xóa byte đã đọc, không hủy frame đã decode và không bảo đảm request đang nằm trong pipeline sẽ biến mất. Vì vậy vẫn cần **giới hạn cứng ở admission**.

Khi điều kiện tốt trở lại, `setAutoRead(true)` có thể khôi phục tự động đọc; cần thống nhất ai sở hữu quyền bật/tắt cờ này. Nếu nhiều handler cùng điều khiển `AUTO_READ` mà không có cơ chế phối hợp, một handler có thể bật lại đọc trong khi handler khác vẫn đang quá tải.

### 4.2. `Channel.isWritable()` làm gì?

`Channel.isWritable()` phản ánh trạng thái Netty write buffer theo ngưỡng cấu hình và các user-defined writability flag nếu có. Có thể thiết lập:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
```

Khi lượng byte outbound pending tăng vượt ngưỡng cao, channel thường chuyển sang `!isWritable()`; khi giảm xuống dưới ngưỡng thấp, channel lại writable. Theo dõi `channelWritabilityChanged()` và giảm nguồn tạo response khi outbound tắc nghẽn.

**Không coi `isWritable() == true` là bằng chứng rằng có thể tạo vô hạn response.** Nó là tín hiệu hỗ trợ flow control cho bộ đệm outbound, không thay thế queue/permit limit. Các số byte trong write buffer không nhất thiết bằng lượng dữ liệu kernel chưa gửi hoặc lượng application payload đang giữ ở nơi khác.

### 4.3. Một chiến lược hợp lý

Khi request tới, handler kiểm tra quota per-channel và global, rồi mới gửi task vào worker pool bounded. Nếu pending tới ngưỡng mềm, tắt autoRead; khi công việc hoàn tất và writable trở lại, bật đọc. Nếu đã vượt giới hạn cứng hoặc không có global slot, từ chối/đóng kết nối. Response chỉ được ghi từ ngữ cảnh Netty thích hợp; không chặn EventLoop để đợi worker.

```mermaid
flowchart TD
    R["Nhận request đã được frame"] --> Q{"Per-channel hard limit còn?"}
    Q -->|"Không"| X["BUSY / đóng Channel"]
    Q -->|"Có"| P{"Global permit còn?"}
    P -->|"Không"| X
    P -->|"Có"| S["Tăng pending; submit vào bounded pool"]
    S --> T{"Executor chấp nhận task?"}
    T -->|"Không"| U["Trả permit + pending; từ chối"]
    T -->|"Có"| W["Worker xử lý"]
    W --> C["Đưa callback về EventLoop"]
    C --> O["writeAndFlush response"]
    O --> F["WriteFuture hoàn tất; trả permit"]
    F --> V{"pending <= LOW và Channel writable?"}
    V -->|"Có"| Y["Resume autoRead nếu chính mình pause"]
    V -->|"Không"| Z["Tiếp tục backpressure"]
```

## 5. Ví dụ Java Netty: queue bounded và quota theo Channel

Ví dụ dùng **Netty 4.1.x** và **JDK 17**. Server TCP nhận từng dòng UTF-8 và trả `OK:<dữ liệu>`. Để minh họa nghiệp vụ chậm, worker gọi `Thread.sleep(75)`, nhưng đây chỉ là mô phỏng trong **business pool bounded**, tuyệt đối không làm trong `EventLoop`. Trong production, nếu downstream hỗ trợ API bất đồng bộ thực sự, nên dùng nó để giảm số thread bị chặn; vẫn phải giữ giới hạn WIP đến khi request kết thúc.

Tạo một file `BoundedWorkServer.java` với nội dung:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.channel.WriteBufferWaterMark;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedWorkServer {
    private static final int WORKERS = 4;
    private static final int QUEUE_LIMIT = 64;
    private static final int GLOBAL_LIMIT = WORKERS + QUEUE_LIMIT;

    // Một pool và queue dùng chung, được tạo cho toàn server.
    // AbortPolicy không chạy tác vụ nghiệp vụ trên EventLoop khi queue đầy.
    private static final ThreadPoolExecutor BUSINESS =
            new ThreadPoolExecutor(
                    WORKERS, WORKERS, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(QUEUE_LIMIT),
                    new ThreadPoolExecutor.AbortPolicy());

    // Đếm request đã nhận nhưng chưa hoàn tất (kể cả đang trả response).
    private static final Semaphore GLOBAL_SLOTS =
            new Semaphore(GLOBAL_LIMIT);

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .option(ChannelOption.SO_BACKLOG, 128)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("decoder",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encoder",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("business",
                                            new BoundedBusinessHandler());
                        }
                    });

            Channel listener = bootstrap.bind(9000).sync().channel();
            System.out.println("Bounded Netty server on :9000");
            listener.closeFuture().sync();
        } finally {
            // Chỉ thread main đợi shutdown; không chặn EventLoop.
            BUSINESS.shutdown();
            BUSINESS.awaitTermination(15, TimeUnit.SECONDS);
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    // Mỗi Channel tạo một instance riêng, không gắn @Sharable.
    private static final class BoundedBusinessHandler
            extends SimpleChannelInboundHandler<String> {

        private static final int HIGH = 16;
        private static final int LOW = 8;
        private static final int HARD_LIMIT = 24;

        // Các field này chỉ thay đổi trong EventLoop của Channel.
        private int outstanding;
        private boolean pausedByThisHandler;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            // Hard limit xử lý cả các frame đã lọt vào pipeline
            // sau khi autoRead chuyển sang false.
            if (outstanding >= HARD_LIMIT
                    || !GLOBAL_SLOTS.tryAcquire()) {
                overload(ctx);
                return;
            }

            outstanding++;
            pauseReadIfNeeded(ctx);

            // String là immutable; không giữ một ByteBuf auto-release.
            final String request = line;
            try {
                BUSINESS.execute(() -> {
                    String response;
                    try {
                        response = doBusinessWork(request);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        response = "ERROR: interrupted\n";
                    } catch (RuntimeException failure) {
                        response = "ERROR: processing failed\n";
                    }

                    final String wireResponse = response;
                    try {
                        // Chuyển lại về EventLoop trước khi sửa
                        // outstanding, autoRead và pipeline state.
                        ctx.executor().execute(
                                () -> deliverResponse(ctx, wireResponse));
                    } catch (RejectedExecutionException shuttingDown) {
                        // EventLoop đã dừng: Channel không thể phục vụ
                        // callback nữa, nhưng global slot vẫn phải trả.
                        GLOBAL_SLOTS.release();
                    }
                });
            } catch (RejectedExecutionException poolIsFull) {
                // Nếu executor từ chối, task chưa được nhận.
                outstanding--;
                GLOBAL_SLOTS.release();
                overload(ctx);
            }
        }

        private static String doBusinessWork(String request)
                throws InterruptedException {
            // Mô phỏng I/O blocking chỉ trên business worker.
            Thread.sleep(75);
            return "OK:" + request.toUpperCase(Locale.ROOT) + "\n";
        }

        private void deliverResponse(
                ChannelHandlerContext ctx, String response) {
            if (!ctx.channel().isActive()) {
                completeOne(ctx);
                return;
            }

            ctx.writeAndFlush(response)
                    .addListener((ChannelFutureListener) future -> {
                        // Chỉ trả slot sau khi write future hoàn tất.
                        // Với queue/window nghẽn, slot được giữ lâu hơn.
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                        completeOne(ctx);
                    });
        }

        private void completeOne(ChannelHandlerContext ctx) {
            outstanding--;
            GLOBAL_SLOTS.release();
            resumeReadIfAllowed(ctx);
        }

        private void pauseReadIfNeeded(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            if (outstanding >= HIGH || !ch.isWritable()) {
                if (!pausedByThisHandler
                        && ch.config().isAutoRead()) {
                    pausedByThisHandler = true;
                    ch.config().setAutoRead(false);
                }
            }
        }

        private void resumeReadIfAllowed(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            if (pausedByThisHandler
                    && ch.isActive()
                    && ch.isWritable()
                    && outstanding <= LOW) {
                pausedByThisHandler = false;
                ch.config().setAutoRead(true);
            }
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx)
                throws Exception {
            if (!ctx.channel().isWritable()) {
                pauseReadIfNeeded(ctx);
            } else {
                resumeReadIfAllowed(ctx);
            }
            ctx.fireChannelWritabilityChanged();
        }

        private void overload(ChannelHandlerContext ctx) {
            // Đây là protocol demo: một thông báo ngắn rồi đóng.
            // Nếu outbound đã nghẽn, không thêm vào write buffer.
            if (ctx.channel().isWritable()) {
                ctx.writeAndFlush("BUSY\n")
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.close();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel failure: " + cause);
            ctx.close();
        }
    }
}
```

### 5.1. Luồng xử lý ví dụ

1. `LineBasedFrameDecoder(4096)` giới hạn kích thước một frame trước khi tạo `String`; không chấp nhận dòng dài vô hạn. `StringDecoder` trả chuỗi ứng dụng, nên handler không giữ `ByteBuf` chưa release.
2. `outstanding` theo từng `Channel` được kiểm soát trên `EventLoop`. Hạn mức cứng 24 ngăn một client vượt quá một số request chưa hoàn tất, kể cả khi một lượt đọc đã giải mã thêm nhiều frame.
3. `GLOBAL_SLOTS.tryAcquire()` là admission control không chặn. Nếu thất bại, handler từ chối ngay thay vì `acquire()` rồi kẹt `EventLoop`.
4. `BUSINESS.execute()` gửi task tới tối đa 4 worker và queue tối đa 64. `AbortPolicy` tạo `RejectedExecutionException` khi executor không thể tiếp nhận; nhánh lỗi trả permit.
5. Khi `outstanding` đạt `HIGH` hoặc outbound unwritable, handler tắt tự động đọc. Với lượng request chưa hoàn tất giảm đến `LOW` và channel writable, handler bật đọc lại.
6. Worker hoàn thành sẽ đưa kết quả về `ctx.executor()` trước khi gọi `writeAndFlush` và sửa state của handler. Permit chỉ trả khi write future hoàn tất hoặc connection đã đóng và kết quả không gửi.
7. Khi Channel đóng trong lúc worker còn xử lý, task có thể tiếp tục chạy đến callback; callback nhận ra `!isActive()` và trả slot. Tránh trả slot một lần ở `channelInactive` và một lần nữa ở callback.

**Cần phân biệt hai ngưỡng:** `HARD_LIMIT=24` là hàng rào an toàn trong tình huống decoder đã tạo sẵn nhiều frame; `HIGH=16` là ngưỡng mềm để **tạm dừng nguồn dữ liệu mới** trước khi chạm hard limit. Nếu nguồn gửi tiếp tục đẩy dữ liệu quá nhanh, ứng dụng có thể từ chối vì tổng ngân sách đã cạn.

### 5.2. Bảo đảm gì và chưa bảo đảm gì?

Ví dụ cố ý giới hạn đơn giản để làm rõ backpressure, nhưng có các điều kiện cần thiết khi triển khai:

- **Thứ tự phản hồi:** 4 worker có thể hoàn tất request trên cùng Channel **khác thứ tự nhận**. Giao thức thật cần request ID/correlation ID, hoặc serial executor/giới hạn outstanding bằng 1 nếu yêu cầu thứ tự.
- **Outbound memory:** nhờ giữ slot tới khi write future hoàn tất, mỗi request chưa phát response xong vẫn chiếm ngân sách. Tuy vậy còn cần giới hạn kích thước response, queued bytes, số kết nối và tổng native memory.
- **Đóng kết nối/huỷ công việc:** ví dụ không hủy task đang chạy khi client đóng. Production cần cơ chế cancellation, timeout, idempotent release và bảo đảm mỗi permit chỉ trả một lần, kể cả khi request bị cancel trong queue.
- **Global fairness:** semaphore chung chỉ hạn chế tổng số request, không tự cung cấp công bằng theo tenant hoặc IP. Có thể thêm hạn mức per-tenant và scheduler/queue phân lớp.
- **Pool lifecycle:** server thật nên ngừng nhận traffic, drain các kết nối và nghiệp vụ đang xử lý trong ngân sách thời gian, rồi mới đóng executor/EventLoop. Nếu ép dừng executor và làm rơi các task queued, phải trả slot còn giữ và dọn tài nguyên tương ứng.
- **Sản phẩm async:** nếu nghiệp vụ là RPC/DB non-blocking, thường không cần tạo một thread chờ cho từng request; nhưng vẫn cần quota cho số `CompletionStage`/downstream operations chưa hoàn thành.
- **Backpressure từ socket:** `setAutoRead(false)` không lập tức ép peer dừng gửi; dữ liệu có thể còn trong kernel và trong pipeline. TCP receive window sẽ phản hồi dần cho peer; bên gửi cũng nên có cơ chế credit/ACK phù hợp.
- **Control của `AUTO_READ`:** ví dụ giả định handler này là chủ sở hữu duy nhất việc thay đổi `AUTO_READ`. Với nhiều lý do tạm dừng, nên quản lý các cờ pause độc lập, và chỉ resume khi **mọi** lý do đã được giải quyết.

### 5.3. Khi có `ByteBuf` thay vì `String`

Nếu `SimpleChannelInboundHandler<ByteBuf>` xử lý một buffer và đưa việc dùng buffer sang worker khác, chú ý Netty **tự release inbound `ByteBuf`** khi `channelRead0` trả về. Không giữ reference như sau:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf in) {
    workerPool.execute(() -> use(in)); // SAI: in có thể đã release.
}
```

Có hai phương án hợp lệ tùy kích thước và chính sách:

```java
// Phương án A: copy dữ liệu cần thiết thành object độc lập
byte[] payload = ByteBufUtil.getBytes(in);
workerPool.execute(() -> process(payload));

// Phương án B: retain nếu cần giữ ByteBuf, release đúng một lần
ByteBuf retained = in.retainedDuplicate();
try {
    workerPool.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release(); // Chưa có worker nhận ownership.
    throw rejected;
}
```

Đoạn này minh họa riêng **ownership của buffer**; quota, timeout và luồng response cần kết hợp thêm như ví dụ chính. Không gọi `retain()` để “sửa” leak mà không thiết kế rõ ai release khi task bị cancel, timeout hoặc hàng đợi đầy.

## 6. Chọn chính sách overload theo giao thức và SLA

Bộ xử lý cần quyết định **điều gì xảy ra với request không thể tiếp nhận**.

| Chính sách | Khi nào nên dùng | Lưu ý |
| --- | --- | --- |
| Fail fast, trả lỗi có cấu trúc | HTTP/API có mã lỗi và client biết retry | HTTP thường dùng 429 (giới hạn người gửi) hoặc 503 (server quá tải); cân nhắc `Retry-After` |
| Trả `BUSY` rồi đóng TCP | Giao thức dòng đơn giản, kết nối quá nhiều công việc | Giới hạn kích thước response; không cố ghi khi outbound đã nghẽn |
| Pause inbound | Backlog tạm thời; client có thể tự chờ TCP/credit | Cần high/low watermark và hard limit; không giả định pause tuyệt đối |
| Giảm số request đang gửi từ client | Giao thức do hai phía thiết kế/kiểm soát | Credit/window/token có thể phản hồi khả năng nhận thực |
| Drop message theo chính sách | Telemetry best-effort có thể mất dữ liệu | Không áp dụng tùy tiện cho nghiệp vụ giao dịch, audit hoặc thanh toán |
| Ưu tiên/queue riêng theo nhóm | Nhiều tenant hoặc lớp dịch vụ | Tránh starvation, định nghĩa ưu tiên và phần ngân sách dự trữ |

**Không dùng `CallerRunsPolicy` một cách vô thức trong pipeline Netty.** Khi pool đầy, chính sách này có thể chạy business task ngay trên luồng gọi `execute()` — chính là `EventLoop` — khiến toàn bộ Channels dùng EventLoop đó bị chặn. Cũng không dùng `newFixedThreadPool(n)` mặc định nếu không nhận ra queue mặc định của nó là `LinkedBlockingQueue` gần như không giới hạn theo `Integer.MAX_VALUE`.

Với nghiệp vụ không được phép mất dữ liệu, cần thiết kế tầng tiếp nhận bền vững: xác nhận request đã được ghi chắc chắn vào hệ thống lưu trữ/queue bền vững trước khi ACK, giới hạn producer theo khả năng tiêu thụ, idempotency và cơ chế retry có giới hạn. **Queue RAM của worker không thay thế message broker có bảo đảm lưu trữ.**

## 7. Đo đạc và kiểm thử overload

### 7.1. Nhóm metric tối thiểu

| Metric | Ý nghĩa | Cảnh báo nên xét |
| --- | --- | --- |
| `business.queue.depth` | Task đang chờ trong `ThreadPoolExecutor` | Tăng đều, đứng gần giới hạn |
| `business.active` | Worker đang thực thi | Luôn sát số worker tối đa |
| `business.outstanding.global` | Permit đã chiếm, gồm pending response | Sát hạn mức kéo dài |
| `business.outstanding.per_channel` | Request chưa kết thúc của một kết nối | Một số Channel liên tục chạm HIGH/HARD |
| `business.queue.wait.p95/p99` | Chờ trước khi worker bắt đầu | Vượt ngân sách latency |
| `business.exec.duration.p95/p99` | Thời gian nghiệp vụ | Thay đổi do downstream chậm |
| `business.rejected.count` | Request bị từ chối khi quá tải | Spike hoặc tỷ lệ tăng lâu |
| `netty.channel.unwritable.time` | Thời gian write buffer nghẽn | Client đọc chậm / outbound bottleneck |
| `event_loop.lag` và CPU | EventLoop có được chạy đúng hạn không | Callback bị trì hoãn, code blocking |
| `heap.used`, direct memory, GC | Bộ nhớ thực tế và áp lực cấp phát | Tăng bất thường theo queue |

Giá trị `BUSINESS.getQueue().size()` và `BUSINESS.getActiveCount()` hữu ích để quan sát nhưng chỉ là **ảnh chụp biến đổi liên tục**, không phải con số dùng để quyết định tiếp nhận một cách nguyên tử. Admission phải dùng queue bounded, permit và thao tác `tryAcquire`/`execute` có xử lý cạnh tranh.

Thêm tag theo service, loại request, kết quả, tenant (trong giới hạn cardinality), **không** gắn user ID/request ID vào mọi metric histogram. Nên giữ trace/log cho sample lỗi để phân tích, tránh log cả payload nhạy cảm.

### 7.2. Kịch bản kiểm thử

1. **Tải dưới capacity:** client gửi ít request; queue gần 0, response đúng, không reject.
2. **Burst ngắn:** nhiều client gửi nhanh trong thời gian ngắn; tổng outstanding không vượt giới hạn, queue không quá 64, p99 có thể tăng tạm thời rồi giảm.
3. **Tải vượt capacity kéo dài:** queue lấp đầy; tỷ lệ `BUSY`/đóng channel tăng có kiểm soát; không xuất hiện tăng heap không giới hạn.
4. **Một client chiếm tải:** một Channel gửi rất nhiều dòng; xác minh pending theo Channel không vượt HARD và client khác vẫn có cơ hội phục vụ.
5. **Client không đọc response:** outbound trở nên unwritable; đọc được tạm dừng; response pending không tăng vô hạn.
6. **Business chậm bất thường:** tăng thời gian xử lý, xem queue wait, saturation, timeout và tải xuống downstream.
7. **Đóng kết nối giữa chừng:** client đóng socket khi worker đang xử lý; khi callback hoàn tất, global permit được trả, không bị double-release.
8. **Executor từ chối task:** cấu hình pool nhỏ để dễ bão hòa; kiểm tra `RejectedExecutionException` được xử lý và không chạy công việc blocking trên EventLoop.
9. **ByteBuf ownership:** với pipeline xử lý `ByteBuf`, chạy leak detection phù hợp test và kiểm tra đường từ chối/timeout không leak/refcount sai.
10. **Recovery:** sau khi burst kết thúc, queue giảm, `AUTO_READ` được bật lại đúng điều kiện và latency phục hồi.

**Bất biến (invariants) cần xác minh:**

```text
0 <= global_outstanding <= GLOBAL_LIMIT
0 <= channel_outstanding <= HARD_LIMIT
0 <= executor_queue_depth <= QUEUE_LIMIT
active_workers <= WORKERS
rejected_request => không bị gửi vào xử lý nghiệp vụ
accepted_request => permit trả đúng một lần khi kết thúc vòng đời
blocked_channel => chỉ resume khi hết các nguyên nhân phải pause
```

Với hệ thống có retry, cần đo thêm số lần retry/duplicate, thời gian xếp hàng và cơ chế deadline. Không để request đã hết hạn tiếp tục chiếm worker hàng giây mà không có giá trị nghiệp vụ.

## 8. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có khả năng | Hướng khắc phục |
| --- | --- | --- |
| Heap tăng khi CPU chưa cao | Unbounded queue, payload lớn hoặc giữ callback lâu | Bounded queue + byte budget + giới hạn frame |
| Sau khi pool đầy, mọi TCP connection đều đứng | `CallerRunsPolicy` chạy việc blocking trên EventLoop | Dùng reject policy và worker pool thích hợp |
| Đã `setAutoRead(false)` nhưng vẫn thấy `channelRead0` | Frame/byte đã vào pipeline trước khi dừng đọc | Thêm hard admission limit |
| `isWritable()` luôn true nhưng DB quá tải | Write buffer không liên quan DB concurrency | Thêm downstream semaphore và timeout |
| Ngừng đọc rồi không phục hồi | Không có low watermark/resume callback hoặc pause flag sai | Đồng bộ lý do pause và điều kiện resume |
| Một tenant chiếm hết công suất | Chỉ có global limit, thiếu fairness | Per-tenant quotas, phân lớp hoặc fair scheduler |
| Response không đúng thứ tự request | Nhiều worker cùng chạy trên một Channel | Request ID hoặc serial processing |
| Direct memory leak khi overload | `ByteBuf.retain()` không release ở reject/cancel | Xác định ownership, release đúng một lần |
| Ghi nhiều response rồi tiếp tục enqueue | Outbound bị nghẽn, không theo dõi writability | Dừng phát/đọc theo watermark và tổng pending |
| Đã giảm traffic nhưng p99 vẫn cao | Backlog cũ chưa được xử lý hết | Queue time budget, reject sớm, deadline-aware queue |
| `Semaphore.acquire()` làm EventLoop đứng | Chặn chờ permit ngay trong handler | Dùng `tryAcquire()` và từ chối/pause |
| Nhiều request bị xử lý lại sau retry | Client retry thiếu idempotency | Request ID, deduplication và retry budget |

## 9. Bài tập áp dụng

### Bài tập 1: Giới hạn công việc đang xử lý

Server nhận tối đa 5.000 connections, mỗi connection có thể gửi 100 request liên tục. Nghiệp vụ dùng 16 worker và một database pool 20 connections. Hãy đề xuất `GLOBAL_LIMIT`, `QUEUE_LIMIT`, per-channel `HIGH/LOW/HARD` và DB concurrency limit, rồi nêu **bằng chứng đo tải** cần có để chấp nhận lựa chọn. Không chọn giới hạn chỉ dựa vào số connection tối đa.

### Bài tập 2: Tối ưu chính sách khi client đọc chậm

Thử client gửi 50 dòng nhưng không đọc response. Đo `Channel.isWritable()`, pending outbound bytes, `outstanding`, queue depth. Xác định thời điểm cần pause inbound và khi nào có thể resume. Giải thích vì sao quota business và watermarks outbound phải phối hợp.

### Bài tập 3: Sửa lỗi resource leak

Giả sử handler giữ một `ByteBuf` bằng `retainedDuplicate()` để đưa vào worker nhưng nhánh `RejectedExecutionException` không release. Mô tả vòng đời đúng của buffer trong ba trường hợp: task chạy thành công, task bị từ chối, task bị hủy khi channel đóng.

### Bài tập 4: Bảo đảm thứ tự response

Điều chỉnh thiết kế mẫu để request được trả đúng thứ tự nhận vào trên mỗi Channel, dù thời gian thực thi khác nhau. So sánh hai phương án: chỉ cho phép một request active mỗi Channel hoặc dùng request IDs với bộ sắp kết quả có giới hạn. Cần hạn mức riêng cho số response đang chờ sắp thứ tự.

### Câu hỏi tự kiểm tra

- Vì sao tăng số phần tử hàng đợi không làm tăng throughput lâu dài?
- Vì sao `Channel.isWritable()` không đủ để giới hạn business queue?
- Khi nào `setAutoRead(false)` còn cho phép vài `channelRead0` tiếp tục xảy ra?
- Lý do nào khiến `CallerRunsPolicy` đặc biệt nguy hiểm với `EventLoop`?
- Cần giải phóng permit và `ByteBuf` tại những đường kết thúc nào?
- Một bounded queue dùng chung có bảo đảm công bằng giữa các client không?

**Điểm cốt lõi:** Backpressure trong Netty phải kiểm soát **lượng công việc đã được nhận nhưng chưa kết thúc**. Giới hạn số worker và hàng đợi, đặt quota global/per-channel, dừng đọc theo ngưỡng, theo dõi writable outbound, giải phóng tài nguyên chính xác, và từ chối sớm khi capacity không còn. Đây là nền tảng để server giữ được độ trễ và độ ổn định khi tải vượt năng lực.

