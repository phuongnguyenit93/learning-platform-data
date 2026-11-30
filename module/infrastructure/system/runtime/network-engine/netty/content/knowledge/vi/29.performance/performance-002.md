# Phân biệt benchmark thông lượng với benchmark độ trễ

## 1. Bài toán: thông lượng cao chưa chắc phản hồi nhanh

Netty xây dựng client/server bất đồng bộ dựa trên `EventLoop`, `Channel`, pipeline handler, codec, `ByteBuf` và các transport TCP/UDP. Một server có thể xử lý rất nhiều request trong một giây mà vẫn khiến một phần người dùng phải chờ lâu. Đó là lý do phải phân biệt **benchmark thông lượng (throughput)** với **benchmark độ trễ (latency)**.

Xét hai cấu hình server xử lý cùng loại request 1 KiB:

| Cấu hình | Response thành công/giây | Độ trễ p50 | Độ trễ p99 |
| --- | ---: | ---: | ---: |
| A: concurrency vừa đủ, queue ngắn | 7.500 | 3 ms | 18 ms |
| B: concurrency lớn, queue dài | 9.000 | 8 ms | 420 ms |

Đây là số liệu minh họa, không phải kết quả thử nghiệm thực tế. B có throughput cao hơn nhưng có thể **vi phạm SLO** nếu 99% request cần hoàn tất dưới 100 ms. Chỉ báo “Netty đạt 9.000 RPS” sẽ che khuất độ trễ đuôi (tail latency) và rủi ro timeout.

**Sau bài này**, người học có thể xác định đơn vị và mốc đo, xây dựng workload đại diện, chọn cách phát tải open-loop/closed-loop, nhận diện coordinated omission, tính và diễn giải p50/p95/p99, đo đúng trên pipeline Netty, và công bố năng lực bền vững đi kèm độ trễ/tỷ lệ lỗi.

## 2. Thông lượng đo điều gì?

**Throughput** là lượng công việc *hoàn tất* trong một khoảng thời gian. Với request/response:

\[
\text{Completed RPS}=\frac{\text{số response hoàn tất trong cửa sổ}}{\text{thời gian đo (giây)}}
\]

Ví dụ 600.000 request thành công trong 120 giây thì thông lượng thành công trung bình bằng 5.000 RPS. Nhưng nếu server còn phát 30.000 lỗi thì `responses/s` tính cả lỗi có thể cao hơn, trong khi **goodput** (công việc hữu ích) không tăng.

| Đơn vị | Phù hợp khi | Phải làm rõ |
| --- | --- | --- |
| RPS (requests/s) | RPC, HTTP, protocol request/response | Request thành công là gì, có tính response lỗi hay không |
| TPS (transactions/s) | Giao dịch gồm nhiều bước | Một transaction hoàn tất tại commit hay ACK nào |
| Messages/s | Chat, telemetry, TCP/UDP message | Đã nhận, đã xử lý hay đã được peer xác nhận |
| MiB/s, MB/s, Gbit/s | Payload lớn, streaming, truyền file | Đếm payload hay toàn bộ wire bytes; MiB khác MB |
| Goodput/s | Công việc thành công đúng cam kết | Deadline, status hợp lệ, dữ liệu hợp lệ và tỉ lệ mất |

Nên tách bốn số:

- **Offered rate:** tốc độ bộ phát tải *muốn* gửi, ví dụ 8.000 request/giây.
- **Attempted/admitted rate:** tốc độ request thực sự gửi/được server nhận theo định nghĩa phép đo.
- **Completed rate:** tốc độ request có kết quả (thành công hoặc lỗi) trong cửa sổ.
- **Goodput:** tốc độ request hoàn tất *đúng hạn và hợp lệ* theo định nghĩa SLO.

`writeAndFlush` thành công ở Netty chỉ phản ánh kết quả ghi của pipeline/transport; không đồng nghĩa client đã đọc, ứng dụng peer đã xử lý hoặc giao dịch đã commit. Với UDP, số datagram gửi ra còn khác số datagram nhận và xử lý hữu ích. Không nhầm các mốc đó với throughput nghiệp vụ.

## 3. Độ trễ đo điều gì?

Latency của request `i` là:

\[
L_i=t_{\mathrm{finish},i}-t_{\mathrm{start},i}
\]

Khó khăn nằm ở chỗ xác định `start` và `finish`:

| Phép đo | Mốc bắt đầu → kết thúc | Phạm vi |
| --- | --- | --- |
| TCP connect | `Bootstrap.connect` → connect future thành công/thất bại | Chỉ thiết lập TCP |
| TLS handshake | Bắt đầu handshake → `SslHandler.handshakeFuture` hoàn tất | Chỉ giai đoạn bảo mật |
| Queue wait tại server | Request được nhận → worker bắt đầu | Thời gian chờ trước nghiệp vụ |
| Business service time | Worker bắt đầu → xử lý nghiệp vụ xong | Không gồm network và queue bên ngoài |
| Write-promise latency | Gọi `ctx.write` → `ChannelFuture` hoàn tất | Ghi qua pipeline; không phải ACK nghiệp vụ |
| Client round trip | Trước khi gửi request → nhận đủ response tương ứng | Mạng + queue + service + phản hồi |
| Scheduled-to-response | Mốc *dự định* gửi → nhận response | Bao gồm cả trễ lịch của load generator |

Với API streaming còn cần **time-to-first-byte** và **time-to-last-byte**. Dùng từ “latency 10 ms” mà không nói là từ đâu đến đâu sẽ làm báo cáo khó so sánh.

### 3.1. Trung bình không đủ mô tả trải nghiệm

- **p50:** 50% mẫu không lớn hơn ngưỡng này (median).
- **p95/p99/p99.9:** lần lượt 95%, 99%, 99,9% mẫu không lớn hơn ngưỡng tương ứng.
- **Mean:** trung bình số học; hữu ích cho phân tích tải nhưng dễ che sự cố hiếm.
- **Max:** giá trị lớn nhất quan sát được, nhạy với số lượng mẫu và nhiễu.

Ví dụ 990 request mất 10 ms và 10 request mất 2.000 ms: mean xấp xỉ 29,9 ms, nhưng khoảng 1% request mất tới 2 giây. Bảng benchmark chỉ ghi mean sẽ không phơi bày trải nghiệm của nhóm người dùng chậm nhất.

Báo p99 phải đi cùng **số mẫu, thời lượng đo, timeout và lỗi**. p99.9 từ một lần chạy chỉ 1.000 request gần như phụ thuộc vào một mẫu duy nhất; nên lặp lại và dùng histogram/hệ thống thống kê nhất quán. Không lấy trung bình hai p99 từ các node để suy ra p99 của cụm; cần gộp mẫu hoặc histogram tương thích rồi tính lại.

### 3.2. Benchmark thông lượng so với benchmark độ trễ

| Tiêu chí | Thông lượng | Độ trễ |
| --- | --- | --- |
| Câu hỏi | Hoàn thành tối đa bao nhiêu công việc hữu ích mỗi giây? | Từng công việc phải chờ bao lâu tại một mức tải? |
| Điều chỉnh | Tăng concurrency hoặc offered RPS từng nấc | Giữ offered RPS/payload ở mức mục tiêu, quan sát phân phối |
| Metric trung tâm | Goodput RPS, MiB/s và sử dụng tài nguyên | p50/p95/p99/p99.9, deadline, timeout |
| Dấu hiệu giới hạn | Goodput ngừng tăng, CPU/queue/errors tăng | Tail latency và timeout tăng khi tiến gần bão hòa |
| Sai lầm phổ biến | Đếm cả lỗi là công việc hữu ích | Chỉ tính response thành công, bỏ mọi timeout |

Một bài test tốt luôn ghi **cả throughput và latency**; tên benchmark chỉ xác định mục tiêu tối ưu và tiêu chí quyết định.

## 4. Phát tải closed-loop và open-loop

### 4.1. Closed-loop: đợi xong rồi mới gửi tiếp

Một user ảo hoặc một slot concurrency gửi request mới khi request trước đã hoàn tất:

```text
send request → wait response → optional think time → send next request
```

Khi server chậm, bộ phát cũng tự giảm tốc. Cách này thích hợp mô phỏng user phụ thuộc response trước, hoặc khảo sát năng lực ở concurrency cố định. Nhưng nếu server ngừng đáp ứng 2 giây, client có thể ngừng phát thêm request trong 2 giây; histogram sẽ có rất ít request chậm.

### 4.2. Open-loop: lịch phát độc lập với kết quả

Một nguồn tải đặt lịch chẳng hạn 5.000 request/giây, không chờ response trước khi lên lịch request mới:

```text
planned send: 0 ms | 0.2 ms | 0.4 ms | 0.6 ms | ...
response:           |     req1      | req2 ... req3 ...
```

Khi server chậm, số request đang chờ tăng và có thể dẫn đến queue, timeout/reject, phản ánh arrival rate từ bên ngoài tốt hơn. **Open-loop không có nghĩa cấp phát vô hạn**: load generator vẫn phải có `maxInFlight`/memory limit, và đếm số slot trễ hoặc bỏ khi quá tải. Phải báo cả target rate lẫn tốc độ phát thực tế.

### 4.3. Coordinated omission: mẫu bị mất vì người phát cũng chờ

Giả sử một hệ thống được kỳ vọng nhận một request mỗi 10 ms và đứng lại trong 1 giây. Closed-loop chỉ ghi một request treo trong một giây, vì không phát khoảng 100 request đáng lẽ đã đến trong khoảng đó. Kết quả có thể tạo ảo tưởng rằng chỉ một request bị ảnh hưởng.

Với open-loop, nếu load generator chính nó bị treo, đo từ **lúc thực gửi** vẫn che phần chờ lịch của những request bị trì hoãn. Vì vậy:

1. Ghi `plannedNanos` của từng lịch phát, `actualSendNanos`, và thời điểm nhận response.
2. Ghi số slot không thể phát (`missed/skipped slots`), số request bị từ chối và số timeout.
3. Tính hai phân phối `send-to-response` và `scheduled-to-response` khi thích hợp.
4. Không tự dồn hàng nghìn slot bị bỏ thành một burst khi scheduler hoạt động trở lại trừ khi mục tiêu test là burst.

Một số histogram hỗ trợ điều chỉnh coordinated omission theo giả định khoảng phát, nhưng hiệu chỉnh không thay thế thiết kế workload và báo cáo missed slots.

### 4.4. Quan hệ concurrency, throughput và latency

Khi hệ thống ở trạng thái ổn định và các phạm vi đo trùng khớp, định luật Little cho:

\[
\overline N \approx \lambda \cdot \overline W
\]

`\overline N` là số request trung bình trong hệ thống, `\lambda` là throughput hoàn tất trung bình (request/giây), `\overline W` là **mean** thời gian nằm trong hệ thống (giây). Ví dụ 8.000 RPS với mean latency 20 ms tương ứng khoảng 160 request in-flight. Không thay mean bằng p99 trong công thức này.

Đến khi offered load vượt công suất bền vững, queue tích lũy liên tục, hệ thống không còn ổn định và công thức không thể dùng để suy ra capacity dài hạn một cách đơn giản.

```mermaid
flowchart TD
    A[Offered RPS tăng] --> B{Còn năng lực phục vụ?}
    B -- Có --> C[Goodput tăng, p99 ít thay đổi]
    B -- Sắp bão hòa --> D[Queue wait và p99 tăng nhanh]
    B -- Không --> E[Timeout / reject / shedding]
    E --> F[Goodput chững hoặc giảm]
```
## 5. Chọn mốc đo đúng trong pipeline Netty

Một response đi qua nhiều tầng xử lý; đặt timestamp ở từng vị trí khác nhau sẽ tạo ra những metric khác nhau:

```text
CLIENT                                         SERVER
planned send
    |
actual send: nanoTime()
    | (encode + client outbound)
    v
Channel.writeAndFlush
    |                                         TCP / TLS receive
    |                                                |
    |                                    frame decoder / codec
    |                                                |
    |                                      admission / queue
    |                                                |
    |                                         worker / DB
    |                                                |
    |                                          write response
    |<------------------- response -------------------|
receive COMPLETE response: nanoTime()
    |
match request-id, record success / timeout / reject
```

### 5.1. Dùng đồng hồ đo duration và request-id

- Trong **cùng JVM**, dùng `System.nanoTime()` để lấy hiệu hai mốc thời gian. Không dùng giờ wall clock để tính elapsed time vì đồng hồ có thể bị chỉnh.
- Ở client, đo round trip từ trước `writeAndFlush` đến sau khi decoder nhận **đủ** response tương ứng. Timestamp tại server chỉ cho biết các bước trong server.
- Khi multiplex nhiều request trên cùng `Channel`, gắn `request-id` và ghép đúng response; đừng suy luận rằng thứ tự callback luôn giống thứ tự gửi nếu giao thức cho phép thực thi song song.
- `ChannelFuture` của write được hoàn tất không có nghĩa bên nhận đã xử lý. Nếu yêu cầu application ACK hoặc commit, phải đo đến mốc đó.
- Không truyền giá trị `System.nanoTime()` của máy này cho máy khác rồi trực tiếp trừ: mốc đồng hồ đơn điệu không chung giữa các process/máy.

### 5.2. Thu thập thời gian queue, nghiệp vụ và outbound

Ví dụ các mốc trong server:

```java
long acceptedAt = System.nanoTime();

// Được chạy trên worker thực sự, sau khi rời queue:
long startedAt = System.nanoTime();
long queueWaitNanos = startedAt - acceptedAt;

// Sau khi hoàn tất xử lý nghiệp vụ:
long finishedAt = System.nanoTime();
long businessNanos = finishedAt - startedAt;

// Ghi riêng write-promise duration ở listener của ChannelFuture.
// Không gọi .sync() hoặc .await() trên EventLoop.
```

Metric cần thu cùng throughput/latency: `inFlight`, `workerQueueDepth`, `workerActive`, backlog, `Channel.isWritable()`, byte outbound chưa gửi, độ trễ scheduling của `EventLoop`, CPU, GC pause, heap/direct memory và số `ByteBuf` chưa được giải phóng. Server có thể ghi business 3 ms nhưng request chờ queue 250 ms hoặc bị client chậm đọc kéo dài write.

`ReadTimeoutHandler` theo dõi khoảng **không có inbound activity** mà handler thấy; `WriteTimeoutHandler` theo dõi một write còn pending quá lâu. Chúng không thay thế deadline theo từng request; thiếu deadline có thể làm bộ đo latency bỏ các request treo vĩnh viễn.

## 6. Ví dụ Netty 4.x: benchmark echo có framing rõ ràng

Ví dụ server TCP dưới đây echo lại payload có prefix độ dài 4 byte. Mỗi payload tối đa 4 KiB, client cần đặt request-id trong 8 byte đầu và đối chiếu response khi nhận. Server minh họa chi phí mạng/codec/scheduling, **chưa bao gồm DB, xác thực hay nghiệp vụ thực tế**.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class EchoBenchmarkServer {
    private static final int MAX_PAYLOAD = 4096;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("frame",
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4));
                        p.addLast("length",
                            new LengthFieldPrepender(4));
                        p.addLast("echo",
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, ByteBuf msg) {
                                    if (!ctx.channel().isWritable()) {
                                        ctx.close();
                                        return;
                                    }
                                    // auto-release input; retain 1 reference cho write
                                    ctx.writeAndFlush(msg.retainedDuplicate())
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    ctx.close();
                                }
                            });
                    }
                })
                .bind(9000).sync().channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

Handler xử lý trên `EventLoop` và không chạy việc nặng. `LengthFieldBasedFrameDecoder` ráp những mảnh TCP thành frame; `LengthFieldPrepender` thêm prefix 4 byte vào phản hồi. `SimpleChannelInboundHandler<ByteBuf>` tự release message inbound sau `channelRead0`; `retainedDuplicate()` giữ reference cho outbound write, tránh `IllegalReferenceCountException` khi message gốc được release. Cần bổ sung kiểm soát lỗi, auth, rate limit và bảo vệ client chậm ở sản phẩm thực tế.

### 6.1. Handler đo latency ở client

Client có thể dùng cùng cặp `LengthFieldBasedFrameDecoder(MAX_PAYLOAD + 4, 0, 4, 0, 4)` và `LengthFieldPrepender(4)` trước `ProbeHandler`. Mỗi request có 8 byte request-id và một payload cố định. `Recorder` là giao diện của bộ thu metric/histogram riêng, vì việc lựa chọn thư viện ghi percentile không thuộc logic giao thức.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.*;
import java.util.HashMap;
import java.util.Map;

interface Recorder {
    void sent();
    void skipped();
    void success(long sendToResponseNanos, long scheduledToResponseNanos);
    void failed();
    void unmatched();
}

final class ProbeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    static final class Pending {
        final long actualSentNanos;
        final long plannedNanos;

        Pending(long actualSentNanos, long plannedNanos) {
            this.actualSentNanos = actualSentNanos;
            this.plannedNanos = plannedNanos;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final Recorder recorder;
    private final int maxInflight;
    private ChannelHandlerContext ctx;

    ProbeHandler(Recorder recorder, int maxInflight) {
        if (maxInflight <= 0) {
            throw new IllegalArgumentException("maxInflight must be positive");
        }
        this.recorder = recorder;
        this.maxInflight = maxInflight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext context) {
        ctx = context;
    }

    // Sender chỉ gọi từ EventLoop sở hữu Channel.
    void send(long id, long plannedNanos, int extraPayloadBytes) {
        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException("Must run on EventLoop");
        }
        if (extraPayloadBytes < 0 || extraPayloadBytes > 4096 - 8) {
            throw new IllegalArgumentException("Invalid payload size");
        }
        if (!ctx.channel().isActive()
                || !ctx.channel().isWritable()
                || pending.size() >= maxInflight) {
            recorder.skipped(); // Đếm slot không phát được.
            return;
        }
        if (pending.containsKey(id)) {
            throw new IllegalArgumentException("Duplicate request-id");
        }

        ByteBuf msg = ctx.alloc().buffer(8 + extraPayloadBytes);
        msg.writeLong(id).writeZero(extraPayloadBytes);

        long actual = System.nanoTime();
        pending.put(id, new Pending(actual, plannedNanos));
        recorder.sent();

        ctx.writeAndFlush(msg).addListener((ChannelFutureListener) f -> {
            if (!f.isSuccess() && pending.remove(id) != null) {
                recorder.failed();
            }
        });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        if (msg.readableBytes() < 8) {
            recorder.unmatched();
            ctx.close();
            return;
        }
        long id = msg.readLong();
        Pending p = pending.remove(id);
        if (p == null) {
            recorder.unmatched();
            return;
        }
        long now = System.nanoTime();
        recorder.success(now - p.actualSentNanos, now - p.plannedNanos);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        for (int i = 0; i < pending.size(); i++) {
            recorder.failed();
        }
        pending.clear();
        super.channelInactive(ctx);
    }
}
```

**Phạm vi đoạn mã:** đây là handler minh họa cách tương quan response với request-id, đặt timestamp và giới hạn `pending`, chưa phải chương trình benchmark có thể khởi chạy độc lập. Sender phải quản lý `Bootstrap`/connection, gọi `send` trên `EventLoop` và khởi tạo `Recorder`. Để đo đúng cần **thêm deadline theo từng request**, timeout callback giải phóng `pending` đúng một lần, tổng kết response muộn và drain những request chưa xong ở cuối cửa sổ; xác minh response đúng loại/trạng thái trước khi ghi `success`. Không lưu vô hạn toàn bộ latency trong một `ArrayList`; dùng histogram có giới hạn bộ nhớ và độ phân giải phù hợp, chẳng hạn HDR Histogram.

Khi client nhận response bình thường, `SimpleChannelInboundHandler` tự release `ByteBuf`. Khi truyền buffer bất đồng bộ sang worker, phải `retain()` hoặc copy trước khi rời handler và `release()` đúng một lần khi dùng xong. Không để code đo tự chặn `EventLoop` bằng `System.out.println` cho từng request.

### 6.2. Pseudocode tạo tải open-loop

```text
targetRate = 5_000 requests/second
intervalNanos = 1 second / targetRate
nextDue = nowMonotonic()

onTick():
    now = nowMonotonic()

    while nextDue + intervalNanos <= now:
        countMissedSlot(nextDue)
        nextDue += intervalNanos

    if inFlight >= maxInFlight or channelNotWritable:
        countSkippedSlot(nextDue)
    else:
        sendRequest(plannedTime=nextDue)
        // Lưu cả actual-send và planned-send time.

    nextDue += intervalNanos
    scheduleNextTick(delay=max(0, nextDue - nowMonotonic()))
```

Pseudocode này minh họa bộ phát có lịch độc lập và không dồn toàn bộ slot trễ thành burst. Trong implementation, scheduler cần tránh vòng lặp quá lâu ngay trên `EventLoop` nếu bỏ lỡ quá nhiều slot (có thể tính số slot trễ bằng phép chia), và phải báo lỗi load generator khi không theo kịp target. Không gán latency bằng 0 cho slot bỏ qua; cần thống kê bỏ tải riêng.
## 7. Quy trình benchmark thông lượng

Để tìm giới hạn năng lực của một server Netty có ý nghĩa trong thực tế, thực hiện theo thứ tự:

1. **Định nghĩa workload:** xác định TCP hay HTTP/WebSocket, payload size/mix, có TLS hay không, codec, tỷ lệ đọc/ghi, business work, số channel, số worker và môi trường mạng. Cần phân biệt một kết nối có nhiều request đồng thời với nhiều kết nối độc lập.
2. **Cố định môi trường:** phiên bản JDK/Netty, CPU, RAM, heap/direct memory, cấu hình GC, event loop thread, `TCP_NODELAY`, kernel tuning và cấu hình downstream. Không thay nhiều biến cùng lúc.
3. **Warm-up riêng:** để JIT, class loading, allocator pools và cache ổn định; không đưa warm-up vào histogram kết quả.
4. **Tăng tải theo nấc:** ví dụ target 2.000 → 4.000 → 6.000 → 8.000 → 10.000 RPS; mỗi nấc giữ đủ lâu để backlog, p99, timeout và CPU ổn định. Số nấc và thời lượng phải điều chỉnh theo thực nghiệm.
5. **Đo cùng lúc:** offered/attempted/admitted, completed, goodput, rejected, timeout, percentile latency và tài nguyên. Khi generator không theo kịp, đánh dấu run không hợp lệ cho mục tiêu target.
6. **Kết thúc có drain:** ngừng phát, cho pending hoàn tất trong deadline hợp lý; báo phần còn lại là timeout/cancel, không cắt bỏ khỏi mẫu số.
7. **Lặp lại:** chạy nhiều lần ở cùng điều kiện, công bố phân tán kết quả. Kiểm tra điểm nghẽn nằm ở server hay máy phát tải.

Tốc độ **đỉnh** trong một cửa sổ rất ngắn ít giá trị hơn tốc độ **bền vững với error/latency trong SLO**. Ví dụ hệ thống đạt 12.000 RPS trong 5 giây rồi queue tăng không ngừng thì không thể gọi 12.000 RPS là capacity ổn định.

### 7.1. Khi nào phải dùng TPS hoặc byte throughput?

Một request có thể trả 100 byte hoặc 10 MiB, hoặc có thể chứa một batch gồm 100 lệnh. Vì vậy 5.000 RPS ở workload 100 byte không thể so trực tiếp với 5.000 RPS ở workload 1 MiB. Với truyền file, nên báo MiB/s và latency phản hồi đầu/đuôi; với nghiệp vụ batch, nên báo cả TPS/goodput theo số giao dịch hợp lệ.

Nếu dùng TLS, ghi rõ có tính chi phí handshake, session reuse, mã hóa/giải mã và connection establishment vào benchmark hay không. Benchmark chỉ qua loopback trên một máy không đại diện cho network RTT, packet loss và congestion của production.

## 8. Quy trình benchmark độ trễ

Chọn một **mức tải mục tiêu**, ví dụ 6.000 request/giây và SLO p99 ≤ 80 ms, timeout ≤ 0,1%, rồi thiết kế phép đo từ góc nhìn client:

1. Đặt mốc `plannedSend` và `actualSend` rõ ràng; đo đến khi nhận **đủ response** và xác thực request-id/status.
2. Sử dụng nguồn tải độc lập, có rate và phân phối arrival đại diện thực tế; nếu sử dụng burst thì phải công bố burst profile.
3. Ghi p50/p95/p99/p99.9, mean, max, sample count, timeout/reject, dropped/missed slots. Không loại bỏ timeout chỉ để làm histogram đẹp.
4. Khảo sát nhiều nấc tải, chẳng hạn 30%, 50%, 70%, 90% và 110% mức capacity ước lượng, để tìm ngưỡng tail latency bắt đầu tăng nhanh.
5. Đo server-side queue wait, business execution, downstream, `ChannelFuture` write-pending, GC, EventLoop lag và số byte outbound pending để giải thích các đỉnh chậm.
6. Chạy đủ lâu, có lặp lại và công bố khác biệt giữa các run. Nếu phép đo chỉ 30 giây nhưng gặp GC pause mỗi vài phút, kết luận về tail latency sẽ thiếu tin cậy.

Điểm đặc biệt quan trọng: **p99 trên những response thành công không chứng minh SLO p99 toàn bộ request**. Nếu 100.000 request có 2.000 timeout, tỷ lệ không đáp ứng deadline đã là 2% ngay cả khi latency của 98.000 success chỉ vài millisecond.

### 8.1. Phân tích latency theo giai đoạn

Giả sử p99 RTT là 300 ms trong khi p99 business execution chỉ 8 ms. Chưa thể nói Netty network chậm: phần còn lại có thể ở queue worker, TCP retransmission, ghi socket bị backpressure, client decoder, hoặc GC. Quan sát từng giai đoạn để khoanh vùng. **Không cộng các percentile p99 của từng giai đoạn** rồi coi là p99 end-to-end, vì các mẫu chậm của từng giai đoạn có thể đến từ request khác nhau.

Một benchmark latency hữu ích sẽ có biểu đồ thời gian cho p99 cùng queue depth, CPU, GC pause, connection count và outbound writability. Khi p99 tăng đồng thời với queue wait và `inFlight`, cần xem admission control và giới hạn worker. Khi p99 tăng cùng write pending và số channel không writable, cần xem client đọc chậm hoặc giới hạn mạng.

## 9. Đọc kết quả: phân biệt đỉnh RPS và vùng đạt SLO

Bảng sau là **số liệu giả định** cho cùng một service, payload và thời gian đo, không phải kết quả benchmark thực tế:

| Offered RPS | Goodput RPS | Không đúng hạn/từ chối | p99 của response thành công | Đánh giá |
| ---: | ---: | ---: | ---: | --- |
| 3.000 | 3.000 | 0% | 12 ms | Còn dư năng lực |
| 6.000 | 6.000 | 0% | 26 ms | Đạt SLO p99 ≤ 100 ms |
| 9.000 | 8.820 | 2% | 180 ms | Goodput cao hơn nhưng SLO bị vi phạm |
| 12.000 | 8.400 | 30% | 700 ms | Quá tải, goodput giảm |

Ở ví dụ này, offered rate là số slot phát đúng theo cấu hình và toàn bộ kết quả được phân loại; với số liệu thật còn phải ghi rõ request đang pending/drain hoặc lỗi của load generator để các tỷ lệ nhất quán. Cấu hình tối ưu cho **đỉnh thông lượng** chưa chắc là cấu hình tối ưu cho **SLO latency**. Mức công bố nên là goodput bền vững **khi cả tail latency và tỷ lệ không đúng hạn đều đạt mục tiêu**.

Tăng kích thước queue hoặc `WRITE_BUFFER_WATER_MARK` đôi khi làm `completed RPS` tăng trong một khoảng đo nhưng đồng thời kéo dài thời gian chờ và tăng memory. Giới hạn concurrency, shedding và backpressure có thể làm RPS *được chấp nhận* giảm nhưng bảo vệ goodput đúng hạn và ngăn hệ thống sụp đổ khi quá tải.

## 10. Những sai lệch khiến benchmark Netty thiếu tin cậy

| Sai lệch | Cách phát hiện/khắc phục |
| --- | --- |
| Load generator hết CPU hoặc scheduler trễ | Ghi target, actual attempts, missed slots, CPU generator; dùng thêm máy phát nếu cần |
| Chỉ đo thành công, bỏ timeout | Đếm success, failed, rejected, timed-out, late và pending riêng |
| Dừng test ngay khi còn backlog | Có chính sách drain, deadline và tổng kết pending |
| Khác payload hoặc logic nghiệp vụ | Công bố mix kích thước, tính nén, auth, downstream, TLS và kết nối |
| Server/driver cùng máy cạnh tranh CPU | Tách host hoặc phân tích CPU contention và băng thông |
| Thiếu warm-up JVM, GC, JIT | Chạy warm-up, kiểm tra pause và allocation; công bố JDK/GC |
| Viết log mỗi request trên EventLoop | Chỉ ghi bộ đếm/histogram nhẹ, xuất/log ở luồng khác |
| `ByteBuf` bị retain nhưng không release | Theo dõi direct memory, reference leak, test chạy dài |
| `CallerRunsPolicy` chạy business trên EventLoop | Dùng executor queue hữu hạn và rejection rõ; không chặn I/O |
| p99 của các node bị lấy trung bình | Gộp histogram/samples tương thích rồi tính lại |
| Tập trung vào RPS mà bỏ client chậm | Đo `isWritable`, write pending bytes, `WriteTimeoutHandler` và latency ACK |
| Thay nhiều tham số cùng lúc | Ghi cấu hình và thay từng biến có kiểm soát; lặp lại run |

### 10.1. JMH và benchmark đầu-cuối có vai trò khác nhau

**JMH** đo các đoạn mã JVM nhỏ, ví dụ encode/decode một frame, checksum hoặc copy `ByteBuf`. Nó có cơ chế warm-up, đo và chống tối ưu hóa sai lệch của microbenchmark. JMH **không** đo toàn bộ đường đi TCP/TLS, EventLoop, kernel, scheduling, queue, downstream và client RTT.

Benchmark end-to-end mô tả hành vi người dùng và SLO nhưng khó xác định nguyên nhân nếu thiếu metric từng tầng. Dùng JMH khi muốn tối ưu một codec, rồi đo lại end-to-end để biết tối ưu đó có thực sự cải thiện throughput/latency nghiệp vụ hay không.

### 10.2. Checklist kết quả để có thể tái lập

Trước khi chấp nhận tuyên bố “Netty đạt X RPS và Y ms”, hãy hỏi:

- Request có nội dung gì, payload bao nhiêu, dùng TLS hay plaintext, số connection/stream bao nhiêu?
- `Y ms` là server execution, write promise, client RTT hay scheduled-to-response?
- Target offered rate và actual attempts có trùng không; load generator có bỏ slot?
- Goodput, timeout, rejection, failed response và incomplete requests được tính vào đâu?
- Histogram p50/p95/p99, sample count, thời lượng đo, warm-up, drain và số lần lặp có đủ rõ?
- Máy phát và server có CPU, heap/direct memory, GC, event loop lag, queue depth và network metrics để giải thích điểm nghẽn?
- Giá trị công bố là đỉnh từng thời điểm hay năng lực ổn định đạt SLO?

## 11. Bài tập ứng dụng

Một gateway Netty nhận request TCP có TLS, payload trung bình 2 KiB, sử dụng 16 worker nghiệp vụ và gọi downstream có thể chậm đột ngột. SLO của hệ thống: **p99 client round trip ≤ 100 ms**, **không quá 0,1% request không đúng hạn** ở mức tải mục tiêu **7.000 RPS**.

Hãy thiết kế hai chương trình:

1. **Throughput benchmark:** tăng offered rate theo nấc để tìm goodput tối đa bền vững, xác định vùng vẫn đạt SLO và công bố lỗi/timeout ở mỗi nấc.
2. **Latency benchmark:** giữ offered rate 3.000, 5.000, 7.000, 9.000 RPS và ghi p50/p95/p99, `scheduled-to-response`, queue wait, downstream wait, write pending, GC/EventLoop lag.
3. Giải thích vì sao closed-loop với 100 kết nối có thể che một đợt downstream ngưng đáp ứng trong 2 giây, và cách bộ phát open-loop công bố missed slots.
4. Nếu tăng `WRITE_BUFFER_WATER_MARK` trong khi nhiều client ngừng đọc phản hồi, dự đoán diễn biến memory, p99, goodput và thời điểm server từ chối.
5. Nếu p99 của *response thành công* bằng 40 ms nhưng 3% request timeout, gateway đã đạt SLO chưa? Cần bổ sung metric nào để báo cáo không gây hiểu nhầm?

Một lời giải đạt yêu cầu phải định nghĩa mốc đo rõ ràng, giữ điều kiện thử nghiệm nhất quán, thống kê toàn bộ request trong mẫu số, tách lỗi của load generator khỏi lỗi server và công bố **vùng goodput đạt SLO**. Chỉ khi đó benchmark mới hỗ trợ quyết định số EventLoop/worker, chính sách backpressure và capacity của hệ thống.

## Tài liệu tra cứu

- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): hoàn tất thao tác I/O bất đồng bộ.
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): mô hình buffer và reference counting.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): tín hiệu áp lực ghi của Channel.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/): microbenchmark cho đoạn mã JVM.
- [Gil Tene — How NOT to Measure Latency](https://www.youtube.com/watch?v=lJ8ydIuPFeU): giải thích các sai lệch đo latency, bao gồm coordinated omission.
