# Phân biệt TCP flow control với kiểm soát tải ở ứng dụng

> **Chương:** Kiểm soát tải  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel` mà không chặn EventLoop.

Một TCP connection đang hoạt động không đồng nghĩa ứng dụng hai đầu có thể tiêu thụ dữ liệu nhanh như nhau. Client có thể đọc chậm, server có thể tạo response nhanh hơn tốc độ socket truyền, database có thể quá tải dù TCP vẫn nhận dữ liệu bình thường, hoặc một producer trong ứng dụng tạo ra vô số đối tượng `ByteBuf` **trước cả khi Netty gọi `write()`**.

Khi tìm cách giải quyết, người học dễ mắc một trong hai sai lầm:

1. **“TCP đã có flow control nên ứng dụng không cần giới hạn queue.”** Sai: TCP chỉ điều khiển luồng bytes giữa hai TCP endpoints, không giới hạn mọi queue, mọi task, mọi object ở ứng dụng.
2. **“Chỉ cần nhìn `Channel.isWritable()` là biết client còn chịu được tải.”** Sai: Netty dùng các điều kiện writability của Channel (đặc biệt pending outbound bytes), không xác thực rằng client đã đọc/xử lý request hoặc toàn bộ hệ thống có đủ năng lực CPU/database.

Chủ đề này phân biệt **TCP receive-window flow control**, **TCP congestion control**, **Netty I/O backpressure** và **application-level admission/load control**; sau đó xây dựng cách phối hợp chúng thành một thiết kế có hạn mức bộ nhớ, công việc và thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải TCP `rwnd` (receive window) và phân biệt với `cwnd` (congestion window).
2. Giải thích vì sao TCP flow control bảo vệ socket receive buffer nhưng không thay thế giới hạn queue và concurrency của ứng dụng.
3. Phân tích chuỗi producer → application queue → Netty outbound queue → kernel send buffer → network → receive buffer → consumer.
4. Sử dụng `ChannelOption.AUTO_READ`, `ctx.read()` và `channelReadComplete()` để điều tiết inbound demand mà không block EventLoop.
5. Dùng `WriteBufferWaterMark`, `channel.isWritable()` và `channelWritabilityChanged()` để dừng/tiếp tục outbound producer.
6. Thiết kế queue bounded theo bytes, task queue bounded, concurrency cap, deadline và overload policy rõ ràng.
7. Quản lý đúng ownership của `ByteBuf` khi tạm dừng, hủy request, drop, close và retry.
8. Phân biệt write Future success, TCP ACK và application-level ACK.
9. Kiểm thử hành vi khi peer đọc chậm, khi worker pool quá tải và khi connection đóng.
10. Chọn metric cho từng tầng để không kết luận sai nguyên nhân nghẽn.

## 2. Bốn cơ chế khác nhau, cùng xuất hiện trên một connection

| Cơ chế | Câu hỏi mà nó giải quyết | Tín hiệu chính | Phạm vi không bao phủ |
| --- | --- | --- | --- |
| **TCP flow control** | *Bên nhận có còn đủ receive-buffer space để nhận bytes không?* | Advertised receive window (`rwnd`), ACK/window updates | Queue trong business app, DB pool, task executor; chưa chắc client đã parse dữ liệu. |
| **TCP congestion control** | *Đường mạng có thể nhận bao nhiêu bytes đang in flight trước khi gây congestion?* | Congestion window (`cwnd`), RTT, ACK/loss/ECN | DB/CPU và yêu cầu nghiệp vụ, memory của application queue. |
| **Netty transport backpressure** | *Outbound pending bytes/read demand trên Channel đã vượt ngưỡng cục bộ chưa?* | `isWritable()`, `WriteBufferWaterMark`, `AUTO_READ`, `channelWritabilityChanged()` | Tổng tất cả queue ngoài Netty, tài nguyên backend, remote application ACK. |
| **Application-level load control** | *Ứng dụng có đủ CPU, worker, RAM, DB connections và thời gian để xử lý thêm công việc không?* | Queue length/bytes, in-flight cap, token bucket, deadlines, rejections | Không thay thế TCP retransmission, receive window hay congestion control. |

**Đây là các lớp bổ sung, không phải lựa chọn loại trừ.** Một server làm tốt Netty watermark nhưng vẫn OOM vì producer tạo `byte[]` không giới hạn; ngược lại, một server giới hạn task chặt vẫn gặp TCP slow receiver ở phía response nếu không phối hợp outbound backpressure.

~~~mermaid
flowchart LR
    A["Client application"] --> B["Kernel TCP send buffer"]
    B --> C["TCP network<br/>rwnd + cwnd"]
    C --> D["Server kernel receive buffer"]
    D --> E["Netty Channel inbound"]
    E --> F["Application queue / worker pool"]
    F --> G["Response producer"]
    G --> H["Application outbound queue"]
    H --> I["Netty outbound buffer"]
    I --> J["Server kernel send buffer"]
    J --> K["Client TCP receiver"]
    K --> L["Client application"]
~~~

Flow control ở chiều **client → server** và **server → client** là hai luồng TCP độc lập trong cùng một connection full-duplex. Nếu một phía đọc chậm, điều đó không tự động làm CPU/worker pool của phía còn lại ngừng tạo dữ liệu.

## 3. TCP receive window (rwnd) thực sự hoạt động thế nào?

TCP gửi **bytes**, không biết ranh giới request, protobuf message hay Java object. Mỗi endpoint có receive buffer ở kernel. Bên nhận quảng bá *available receive window* trong TCP header để bên gửi biết lượng dữ liệu chưa ACK có thể tiếp tục gửi theo khả năng bộ đệm của bên nhận.

~~~text
Client TCP sender                     Server TCP receiver
     | SEND DATA bytes 0..N                   |
     |--------------------------------------->|
     |                            receive buffer fills
     |<---- ACK + advertised window (rwnd) ---|
     | SEND within permitted window           |
     |--------------------------------------->|
     |                            application reads slowly
     |<---- ACK + smaller/zero rwnd ----------|
     | pause new data when window exhausted   |
     |<---- window update --------------------|
     | continue as permitted                  |
~~~

### Điều gì xảy ra khi application không đọc?

Nếu server không tiêu thụ dữ liệu từ kernel receive buffer, chỗ trống giảm; TCP có thể quảng bá window nhỏ đi hoặc bằng 0. Bên gửi hợp lệ sẽ giảm/dừng phát **bytes mới** theo cơ chế receiver-side flow control và tiếp tục kiểm tra window khi cần. Đây là **hệ quả gián tiếp**: Netty tạm đọc ít hơn → kernel receive buffer ít được rút → `rwnd` có thể thu hẹp → TCP sender bị giới hạn.

Nhưng không thể suy ra “tắt `AUTO_READ` thì peer ngừng gửi ngay lập tức” vì:

- Bytes đã trên đường đi hoặc đã nằm trong send/receive buffers.
- Kernel và TCP window update hoạt động bất đồng bộ.
- Network latency, ACK, window scaling và socket buffers ảnh hưởng độ trễ phản hồi.
- Pipeline/decoder có thể đã giữ inbound bytes hoặc đã phát ra nhiều frames.
- Một số transport có prefetch, batching hoặc frame đã được đọc nhưng business chưa xử lý.

**TCP flow control bảo vệ receive buffer theo cơ chế của TCP**, không đặt hard limit cho `ArrayDeque<Request>`, `ExecutorService` queue, pending `CompletableFuture` hay `ByteBuf` của ứng dụng.

### Zero window có đồng nghĩa connection hỏng không?

Không. Zero window có thể là trạng thái bình thường khi receiver tạm không có chỗ nhận thêm; TCP dùng cơ chế kiểm tra tiến độ/window probes để phát hiện khi cửa sổ mở lại. Tuy nhiên zero-window kéo dài có thể báo rằng application đang kẹt, không đọc, hoặc không đủ khả năng xử lý. Cần đo từ OS/TCP metrics và quan sát request processing, không tự quy mọi trường hợp là packet loss.

## 4. Congestion window (cwnd) là chuyện của mạng, không phải application queue

TCP congestion control phản ứng với trạng thái đường truyền (RTT, loss, ECN, ACK dynamics và thuật toán như CUBIC/BBR tùy OS). Sender thường chịu đồng thời hai giới hạn:

\[
\text{bytes in flight} \ \lesssim \ \min(\text{rwnd},\ \text{cwnd})
\]

Đây là cách nhìn khái niệm: implementation và thuật toán có chi tiết phức tạp hơn, nhưng **`rwnd` đến từ receiver**, còn **`cwnd` do sender duy trì để kiểm soát congestion**. Cả hai khác với số job đang chạy trong application.

| Quan sát | Có thể liên quan cơ chế nào? | Không được kết luận vội |
| --- | --- | --- |
| Client đọc chậm, kernel receive buffer đầy | `rwnd` nhỏ/zero | “Network bị packet loss.” |
| Đường mạng nhiều loss, RTT tăng | `cwnd`/congestion control | “Client business code bị chậm.” |
| DB pool hết connection | Application overload | “TCP rwnd sẽ tự bảo vệ DB.” |
| `Channel.isWritable()==false` | Netty outbound pending bytes hoặc user-defined writability | “TCP receiver đã quảng bá window bằng 0.” |
| Write Future success | Local outbound write operation hoàn tất theo transport | “Peer đã xử lý response trong ứng dụng.” |

### Ví dụ bandwidth-delay product

Một đường truyền lý tưởng 100 Mbit/s với RTT 100 ms có bandwidth-delay product khoảng 1,25 MB. Con số này giúp hình dung lượng bytes đang in flight để tận dụng đường truyền, **không phải** khuyến nghị đặt queue ứng dụng bằng 1,25 MB hay ngưỡng watermark Netty đúng bằng BDP.

Trong vận hành, nhu cầu memory và latency phải được tính theo số connection, kích thước message, số request đồng thời, TLS overhead và khả năng consumer; không lấy một phép tính TCP để quyết định toàn bộ load policy.

## 5. Bản đồ các queue: bytes đang nằm ở đâu?

~~~text
APPLICATION (server)
  Producers / DB / file / scheduler
       |
       v
  [A] Queue ứng dụng: byte[], DTO, ByteBuf chưa write
       |  Giới hạn bởi APP_QUEUE_MAX_BYTES + task budget
       v
  ctx.write(...) / ctx.writeAndFlush(...)
       |
       v
  [B] Netty outbound pipeline / ChannelOutboundBuffer
       |  WriteBufferWaterMark, Channel.isWritable()
       v
  [C] Kernel socket send buffer
       |  TCP cwnd/rwnd + retransmission
       v
  [D] Network / remote kernel receive buffer
       |
       v
  [E] Remote app input queue / decoder / processing
~~~

| Vùng | Ai quản lý? | Tín hiệu liên quan | Trách nhiệm ứng dụng |
| --- | --- | --- | --- |
| A | Ứng dụng | Queue count/bytes, work admission, deadlines | Tự giới hạn, hủy và release buffers khi drop/close. |
| B | Netty/Channel outbound | `WRITE_BUFFER_WATER_MARK`, `isWritable()`, write Future | Tôn trọng backpressure; **không release lại** message đã handoff. |
| C | Kernel TCP | `SO_SNDBUF`, socket/TCP telemetry | Không giả định Netty pending bytes bao gồm mọi bytes kernel đã nhận. |
| D | TCP/network | `rwnd`/`cwnd`, RTT, loss, retransmits | Quan sát theo OS/network; không điều khiển trực tiếp bằng Java queue. |
| E | Remote app | Application ACK hoặc protocol feedback | Nếu cần xác nhận xử lý, thiết kế ACK riêng. |

Khi application gọi `ctx.writeAndFlush(buffer)`, nó đã **bàn giao reference** cho outbound pipeline, nhưng chưa thể coi bytes đã được peer nhận. Khi write Future thành công, Netty/transport hoàn thành thao tác ghi theo contract; peer có thể chưa đọc bytes, thậm chí có thể reset ngay sau đó.

## 6. Backpressure khác rate limiting và load shedding

Các từ này liên quan nhưng không đồng nghĩa:

| Kỹ thuật | Hành động | Thời điểm phù hợp |
| --- | --- | --- |
| **Backpressure** | Producer giảm/tạm dừng theo khả năng downstream, sau đó resume. | Có giao thức demand, queue bounded, tín hiệu writable/capacity. |
| **Admission control** | Không cho công việc mới bắt đầu khi capacity không đủ. | DB/worker pool đạt ngưỡng; mỗi tenant có quota. |
| **Rate limiting** | Giới hạn số request/bytes theo thời gian. | Fair use, bảo vệ tenant/API, tránh burst kéo dài. |
| **Concurrency limiting** | Giới hạn số request đồng thời. | Backend latency cao, memory mỗi request lớn. |
| **Load shedding** | Drop/reject yêu cầu để giữ hệ thống sống. | Không thể đợi, backlog đã đạt giới hạn. |
| **Deadline/timeout** | Hủy công việc quá hạn. | Không để task treo vô thời hạn hoặc retry kéo dài. |
| **Circuit breaker** | Ngừng gọi dependency khi nó lỗi/overload. | Bảo vệ backend và tránh failure amplification. |

Đặt `AUTO_READ=false` có thể tạo **backpressure inbound** thông qua việc giảm mức đọc từ TCP, nhưng nếu request đã nằm trong application queue quá lớn, bạn vẫn cần admission, giới hạn memory và load shedding. Các biện pháp phải có **overflow policy** minh bạch: trả BUSY/429/503 khi protocol cho phép, gửi application error, hoặc đóng Channel; tuyệt đối không drop ngầm một request yêu cầu tính đúng đắn rồi giả vờ đã xử lý.

## 7. Inbound Netty: AUTO_READ và read() là điều khiển demand

`ChannelOption.AUTO_READ` cho biết Netty có tự tiếp tục đọc khi có thể hay không. Với giá trị mặc định thường là `true`, I/O được đọc tự động theo lifecycle. Khi đặt `false`, ứng dụng cần phát lệnh `ctx.read()` hoặc `channel.read()` để yêu cầu các lần đọc kế tiếp.

~~~java
// Áp dụng trên child socket Channel, không phải chỉ listener:
server.childOption(ChannelOption.AUTO_READ, false);

// Hoặc thay đổi tại runtime trên EventLoop của Channel:
ctx.channel().config().setAutoRead(false);
ctx.read(); // Yêu cầu một vòng đọc khi capacity cho phép.
~~~

### Một lần read() KHÔNG đồng nghĩa một request

TCP là byte stream. Một socket read có thể chứa:

- Một phần frame cần tiếp tục cumulation.
- Một frame hoàn chỉnh.
- Nhiều frame hoàn chỉnh dính liền.

Ví dụ một lần đọc socket đưa vào `LineBasedFrameDecoder` chuỗi `A\nB\nC\n`; decoder có thể phát **ba** inbound messages trong cùng vòng `channelRead`, trước `channelReadComplete()`. Do đó ứng dụng không được viết `AUTO_READ=false; ctx.read(); xử lý đúng một request` rồi không đặt giới hạn queue còn lại.

### Điều khiển vòng đọc

~~~java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    if (hasInputCapacity()) {
        ctx.read(); // Tiếp tục đọc khi application còn chỗ.
    }
    ctx.fireChannelReadComplete();
}
~~~

`hasInputCapacity()` là điều kiện ứng dụng: queue bytes, in-flight task, deadline và server global limits; không chỉ hỏi `isWritable()`. Ví dụ này giả định `AUTO_READ=false` đã được đặt và mọi lời gọi thay đổi state trên EventLoop.

**Lưu ý:** Tắt `AUTO_READ` trên parent Channel trong HTTP/2 có thể tác động **mọi stream** của connection đó, trong khi HTTP/2 flow control còn có stream windows riêng. Không áp dụng máy móc mô hình một TCP connection = một request lên multiplexing.

## 8. Outbound Netty: write() và flush() không phải gửi ngay đến peer

`ctx.write(msg)` đưa outbound message qua pipeline và thường được đưa vào pending outbound buffer, **chưa yêu cầu flush ngay**. `ctx.flush()` kích hoạt bước flush; `ctx.writeAndFlush(msg)` kết hợp cả hai. Thời gian thực sự gửi phụ thuộc EventLoop, kernel buffers, network và TLS/codec.

~~~java
ctx.write(responsePart1);
ctx.write(responsePart2);
ctx.flush(); // Gửi batch, tránh flush mỗi byte/message quá nhỏ.

// Hoặc một response:
ChannelFuture future = ctx.writeAndFlush(response);
future.addListener(done -> {
    if (!done.isSuccess()) {
        // Lỗi ghi: phân loại, dừng producer, cleanup queue ứng dụng.
        ctx.close();
    }
});
~~~

Write Future liên quan thao tác ghi, không phải **TCP ACK từ peer** hay application ACK. Không chờ `future.sync()` hoặc `future.await()` từ EventLoop; listener giúp xử lý bất đồng bộ.

### WriteBufferWaterMark là tín hiệu cục bộ

`ChannelOption.WRITE_BUFFER_WATER_MARK` có ngưỡng low/high:

~~~java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

- Pending outbound bytes **vượt high watermark**: Channel có thể chuyển sang not writable.
- Pending bytes **giảm xuống dưới low watermark**: Channel có thể trở lại writable.
- Khoảng giữa hai ngưỡng tạo **hysteresis**, giảm bật/tắt producer liên tục.
- Giá trị đo là **estimated pending bytes theo Netty**, không phải tổng RAM của process, không tính đầy đủ app queue hay kernel send buffer.
- `isWritable()` cũng có thể bị ảnh hưởng bởi user-defined writability flags/transport. Không suy luận “false luôn do high watermark”.

`channelWritabilityChanged()` thông báo sự thay đổi trạng thái; producer nên **ngừng phát**, rồi **tiếp tục một lượng giới hạn** khi writable trở lại:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeBoundedProducer(ctx);
    } else {
        pauseProducer(ctx);
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

`resumeBoundedProducer` và `pauseProducer` là logic ứng dụng, không phải API có sẵn. **Đừng coi isWritable là phép giữ chỗ nguyên tử:** nó là trạng thái tại một thời điểm; sau kiểm tra, Channel có thể đóng hoặc trở nên unwritable.

## 9. Ba câu hỏi phải trả lời trước khi giới hạn tải

Một thiết kế backpressure tốt không bắt đầu từ việc chọn `64 KiB` hay `AUTO_READ=false` theo cảm tính. Hãy xác định:

1. **Tài nguyên nào khan hiếm?** RAM trực tiếp/off-heap, CPU, DB connections, disk IOPS, outbound bandwidth hay hạn mức downstream?
2. **Producer nào có thể giảm tốc?** TCP peer, file reader, Kafka consumer, reactive Publisher, subscription/broadcast loop hay worker queue?
3. **Nếu không thể giảm tốc thì làm gì?** Reject request, trả lỗi retryable, drop theo policy, hủy stream, đóng connection hay lưu durable backlog?

Một sơ đồ quyết định:

~~~mermaid
flowchart TD
    P["Có dữ liệu/công việc mới"] --> C{"Có quota RAM + work capacity?"}
    C -->|Có| Q["Cho vào bounded queue / xử lý"]
    C -->|Không| S{"Producer hỗ trợ pause/demand?"}
    S -->|Có| PAUSE["Tạm dừng producer, nhớ điểm resume"]
    S -->|Không| POL["Reject / shed / drop theo protocol"]
    Q --> W{"Outbound Channel writable?"}
    W -->|Có| WRITE["Write bounded batch + observe Future"]
    W -->|Không| PAUSE
    WRITE --> END["Hoàn tất/hủy và trả lại capacity"]
    PAUSE --> RESUME{"Capacity phục hồi?"}
    RESUME -->|Có| Q
    RESUME -->|Không| TIME{"Deadline/queue cap hết?"}
    TIME -->|Có| POL
    TIME -->|Không| RESUME
~~~

### Bất biến cần giữ

- Không queue vô hạn chỉ vì "sẽ gửi sau".
- Có hard cap của **app-owned bytes**, không chỉ giới hạn số object.
- Có cap của số request/job in flight trên toàn dịch vụ.
- Dữ liệu bị reject/drop/timeout có kết quả nghiệp vụ xác định.
- Có tín hiệu **resume**, tránh pause mà không bao giờ đọc/ghi tiếp.
- Không block EventLoop để đợi capacity.
- Khi Channel đóng, ứng dụng hủy công việc và release dữ liệu **chưa giao cho Netty**.

## 10. Ví dụ 1: inbound demand theo capacity của worker pool

Ví dụ minh họa server TCP text theo dòng. Mỗi Channel chỉ có **một tác vụ business đang chạy**; decoder có thể phát nhiều dòng từ một lần socket read, nên handler vẫn duy trì `ArrayDeque<String>` với tối đa 16 request pending mỗi Channel. `AUTO_READ=false` ngăn yêu cầu đọc **mới** khi đang busy, không giả vờ rằng nó hạn chế đúng một message đã decode.

Worker pool là tài nguyên chung có queue bounded. Mọi thay đổi state của `ChannelInboundHandler` chạy trên EventLoop; worker chỉ tính result dạng `String`, post callback về EventLoop.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;

final class DemandDrivenRequestHandler
        extends SimpleChannelInboundHandler<String> {
    private static final int MAX_QUEUED_REQUESTS = 16;
    private final ExecutorService workers; // Shared bounded pool.
    private final Deque<String> pending = new ArrayDeque<>();

    // Các field này CHỈ được đọc/ghi trên EventLoop của Channel.
    private Future<?> currentTask;
    private boolean busy;
    private boolean closed;
    private boolean readOutstanding;

    DemandDrivenRequestHandler(ExecutorService workers) {
        this.workers = workers;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        requestReadIfReady(ctx); // Initial explicit read.
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed) {
            return;
        }
        if (pending.size() >= MAX_QUEUED_REQUESTS) {
            // Một lần socket read có thể phát nhiều dòng ngay cả khi
            // AUTO_READ=false. Không cho queue tăng vô hạn.
            stopAndClose(ctx);
            return;
        }
        pending.addLast(request);
        pump(ctx);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Vòng socket read trước đã kết thúc; có thể cấp demand mới.
        readOutstanding = false;
        requestReadIfReady(ctx);
        ctx.fireChannelReadComplete();
    }

    private void pump(ChannelHandlerContext ctx) {
        if (closed || busy) return;
        String request = pending.pollFirst();
        if (request == null) {
            requestReadIfReady(ctx);
            return;
        }

        busy = true; // Bao gồm worker work và response write Future.
        try {
            currentTask = workers.submit(() -> {
                String response;
                try {
                    response = doBusinessWork(request);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    postFailure(ctx);
                    return;
                } catch (RuntimeException failure) {
                    postFailure(ctx);
                    return;
                }

                try {
                    ctx.executor().execute(() -> {
                        if (closed || !ctx.channel().isActive()) {
                            return; // Bỏ kết quả đến muộn, không write.
                        }
                        ChannelFuture write = ctx.writeAndFlush(response);
                        write.addListener(done -> {
                            busy = false;
                            currentTask = null;
                            if (!done.isSuccess()) {
                                stopAndClose(ctx);
                            } else {
                                pump(ctx); // Request kế tiếp hoặc đọc lại.
                            }
                        });
                    });
                } catch (RejectedExecutionException loopStopping) {
                    // EventLoop đã shutdown: response là String nên GC.
                }
            });
        } catch (RejectedExecutionException poolFull) {
            // Pool queue đầy: overload policy của demo là đóng Channel.
            stopAndClose(ctx);
        }
    }

    private static String doBusinessWork(String request)
            throws InterruptedException {
        // Giả lập một thao tác blocking CHỈ chạy trong worker pool.
        // Production: gọi backend với timeout và cancellation.
        Thread.sleep(20);
        return "ACK:" + request + "\n";
    }

    private void postFailure(ChannelHandlerContext ctx) {
        try {
            ctx.executor().execute(() -> stopAndClose(ctx));
        } catch (RejectedExecutionException loopStopping) {
            // Channel/EventLoop đang shutdown; không còn Netty state cần cập nhật.
        }
    }

    private void requestReadIfReady(ChannelHandlerContext ctx) {
        if (!closed && ctx.channel().isActive()
                && !busy && pending.isEmpty() && !readOutstanding) {
            readOutstanding = true;
            ctx.read();
        }
    }

    private void cleanup() {
        if (closed) return;
        closed = true;
        readOutstanding = false;
        pending.clear(); // String không reference-counted.
        Future<?> task = currentTask;
        currentTask = null;
        if (task != null) task.cancel(true);
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        cleanup();
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndClose(ctx);
    }
}
~~~

### Lắp pipeline và shared worker pool (Netty 4.2)

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

// Tạo một lần trong lifecycle của server, không tạo pool mỗi Channel.
ThreadPoolExecutor workers = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy());

EventLoopGroup bossGroup =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workerGroup =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("framing", new LineBasedFrameDecoder(1024))
                .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
                .addLast("demand", new DemandDrivenRequestHandler(workers));
        }
    });

// Bổ sung bind + graceful shutdown worker và hai EventLoopGroup
// trong lifecycle server. Không block EventLoop bằng sync()/await().
~~~

Ví dụ cấu hình này trình bày **phần pipeline**, không phải chương trình có `main` và shutdown hoàn chỉnh. Ứng dụng thực giữ các `EventLoopGroup` ở biến có lifecycle rõ, đóng listening/child Channels rồi `shutdownGracefully()` cả hai group và `workers.shutdown()` trong `finally` hoặc application lifecycle manager; không chờ shutdown đồng bộ trong EventLoop.

### Phân tích ưu và nhược của ví dụ

- `MAX_QUEUED_REQUESTS=16` bảo vệ khi decoder phát nhiều dòng trong cùng một read cycle; response chỉ được tính lần lượt theo Channel.
- `ArrayBlockingQueue<>(128)` bảo vệ backlog worker **toàn server**; `AbortPolicy` phát tín hiệu từ chối rõ ràng.
- Handler không gọi JDBC/blocking method trên EventLoop, chỉ post Future completion về `ctx.executor()`.
- `busy` giữ true cho tới khi write Future kết thúc, hạn chế mỗi Channel đẩy response không kiểm soát.
- `requestReadIfReady` chỉ cấp demand mới khi không có task và không còn request đã decode trong queue.
- Khi Channel đóng, task bị yêu cầu hủy; output `String` đến muộn bị bỏ, không giữ `ByteBuf` off-loop.
- Worker cancellation cần sự hợp tác: `cancel(true)` không bảo đảm đóng được mọi blocking API ngay; phải đặt deadline/timeout ở client DB/HTTP.

**Giới hạn của ví dụ:** Một Channel đọc ít không có nghĩa client không thể gửi data đã buffered; queue cap vẫn bắt buộc. Một task đã có side effect không được hủy bằng cách coi như chưa bao giờ thực thi. Khi pool đầy, demo chọn close; production có thể trả `BUSY` theo protocol, nhưng phải tránh tạo backlog mới để gửi lỗi.

## 11. Chọn ngưỡng ở ứng dụng: bytes, không chỉ số messages

Chỉ giới hạn số lượng messages có thể thất bại nếu mỗi message có kích thước rất khác nhau. Ví dụ 100 messages × 1 KiB là 100 KiB, nhưng 100 messages × 2 MiB là 200 MiB. Đặc biệt với `ByteBuf` pooled/direct, kích thước memory footprint có thể không trùng với readable bytes và còn có overhead allocator.

Một quota ứng dụng mẫu:

| Quota | Giá trị minh họa | Vì sao |
| --- | ---: | --- |
| Max request frame | 1 KiB | Giới hạn decode trước khi đưa business. |
| Per-Channel pending request count | 16 | Giới hạn frames phát nhiều trong một read. |
| Shared worker queue | 128 tasks | Bảo vệ khi backend chậm. |
| Max concurrent workers | 4 | Bảo vệ CPU/DB connections. |
| Per-Channel outbound application queue | 256 KiB | Tránh client đọc chậm khiến server giữ RAM vô hạn. |
| Netty outbound low/high watermark | 32/64 KiB | Tín hiệu local cho outbound producer. |
| Request deadline | Theo latency SLO | Không để work treo hoặc retry vô hạn. |
| Global active connections | Theo capacity/OS | Giới hạn tài nguyên per-connection. |

Các con số là **ví dụ hướng dẫn, không phải default hoặc khuyến nghị cố định**. Chọn bằng load test với kích thước request/response thực, đo latency p95/p99, GC/direct memory, EventLoop delay, worker saturation và khả năng phục hồi sau overload.

### Ngân sách memory gần đúng

\[
M_{\text{app}} \approx
\sum_{\text{channels}} M_{\text{pending app-owned}} +
\sum_{\text{tasks}} M_{\text{task state}} +
M_{\text{shared caches}}
\]

Nếu có 10.000 connections và mỗi connection được phép queue 256 KiB, **chỉ phần queue tối đa danh nghĩa** đã có thể gần 2,5 GiB, chưa tính Netty/kernels/TLS/allocator/requests. Vì vậy ngoài cap theo Channel còn cần **global budget**.

Một global budget nên được duy trì bằng semaphore/weighted permits hoặc atomic accounting theo bytes, được trả lại chính xác khi message hoàn tất, reject, timeout hay Channel đóng. Nếu mỗi Channel tự có quota mà không có tổng budget, số Channel lớn vẫn có thể gây OOM.

## 12. Ví dụ 2: outbound producer có bounded ByteBuf queue

Giả sử một server đẩy thông báo tới client qua TCP, còn client đọc chậm. Producer không nên gọi `writeAndFlush` cho mọi notification bất kể trạng thái outbound; cũng không nên giữ `ByteBuf` vô hạn khi `isWritable()==false`.

Handler sau có hai tín hiệu để tạm dừng:

- **Netty not writable:** chờ `channelWritabilityChanged` rồi drain trở lại.
- **Application paused:** ví dụ downstream quota hoặc tenant policy; có thể resume bằng một lệnh điều khiển riêng.

Queue do handler sở hữu có quota 256 KiB và mỗi chunk tối đa 8 KiB. Mọi method thao tác queue chạy **trên EventLoop của Channel**; handler tiêu thụ `ByteBuf` khi nhận lời gọi `offerOnEventLoop` (kể cả khi reject).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedOutboundHandler extends ChannelInboundHandlerAdapter {
    private static final int MAX_CHUNK_BYTES = 8 * 1024;
    private static final long MAX_PENDING_BYTES = 256L * 1024;
    private static final int MAX_PENDING_MESSAGES = 64;

    // Chỉ EventLoop của Channel được đọc/ghi các field này.
    private final Deque<ByteBuf> pending = new ArrayDeque<>();
    private long pendingBytes;
    private boolean draining;
    private boolean applicationPaused;
    private boolean closed;

    // Hợp đồng: caller phải đang ở EventLoop.
    // Handler nhận ownership của buf nếu lời gọi hợp lệ về thread.
    void offerOnEventLoop(ChannelHandlerContext ctx, ByteBuf buf) {
        ensureEventLoop(ctx);
        int bytes = buf.readableBytes();

        if (closed || !ctx.channel().isActive()
                || bytes > MAX_CHUNK_BYTES
                || pending.size() >= MAX_PENDING_MESSAGES
                || pendingBytes + bytes > MAX_PENDING_BYTES) {
            buf.release(); // Chưa handoff; handler đang sở hữu.
            stopAndClose(ctx); // Demo: close khi không thể nhận thêm.
            return;
        }

        pending.addLast(buf);
        pendingBytes += bytes;
        drain(ctx);
    }

    void setApplicationPaused(
            ChannelHandlerContext ctx, boolean pause) {
        ensureEventLoop(ctx);
        if (closed) return;
        applicationPaused = pause;
        if (!pause) drain(ctx);
    }

    long pendingApplicationBytes() {
        return pendingBytes;
    }

    private void drain(ChannelHandlerContext ctx) {
        if (closed || draining || applicationPaused
                || !ctx.channel().isActive()) {
            return;
        }
        draining = true;
        boolean wrote = false;
        try {
            while (!closed && !applicationPaused
                    && ctx.channel().isActive()
                    && ctx.channel().isWritable()) {
                ByteBuf next = pending.pollFirst();
                if (next == null) break;

                pendingBytes -= next.readableBytes();
                // Sau ctx.write: ownership sang outbound pipeline/Netty.
                ChannelFuture future = ctx.write(next);
                wrote = true;
                future.addListener(done -> {
                    if (!done.isSuccess()) {
                        // Không next.release(): đã bàn giao cho Netty.
                        stopAndClose(ctx);
                    }
                });
            }
        } finally {
            draining = false;
            if (wrote) {
                // Gộp flush cho những write của đợt drain này.
                ctx.flush();
            }
        }
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private static void ensureEventLoop(ChannelHandlerContext ctx) {
        if (!ctx.executor().inEventLoop()) {
            // Caller vẫn sở hữu ByteBuf nếu vi phạm contract này.
            throw new IllegalStateException("Call on Channel EventLoop");
        }
    }

    private void cleanup() {
        if (closed) return;
        closed = true;
        ByteBuf buf;
        while ((buf = pending.pollFirst()) != null) {
            buf.release(); // CHỈ queue chưa handoff.
        }
        pendingBytes = 0L;
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        cleanup();
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndClose(ctx);
    }
}
~~~

### Sử dụng handler đúng hợp đồng ownership

Khi một handler khác trên EventLoop có thông báo gửi đi:

~~~java
BoundedOutboundHandler limiter =
    (BoundedOutboundHandler) channel.pipeline().get("outbound-limiter");
ChannelHandlerContext limiterCtx =
    channel.pipeline().context(limiter);

ByteBuf payload = channel.alloc().buffer();
try {
    payload.writeCharSequence("notification\n",
        StandardCharsets.UTF_8);
} catch (RuntimeException | Error error) {
    payload.release(); // Chưa bàn giao ownership.
    throw error;
}
limiter.offerOnEventLoop(limiterCtx, payload);
// Không release payload nữa; limiter đã nhận ownership.
~~~

Đoạn trên dùng `Channel`/`ByteBuf`/`StandardCharsets` và giả định handler đã được gắn vào pipeline dưới tên `"outbound-limiter"`, lời gọi diễn ra trên **EventLoop**. Nếu producer là worker thread, không đưa `ByteBuf` qua một hàng đợi EventLoop **không giới hạn** rồi mới áp quota: như vậy overload chỉ chuyển sang task queue. Hãy giới hạn số nhiệm vụ/bytes **trước khi enqueue sang EventLoop**, hoặc giữ một mailbox bounded được đồng bộ hóa; tốt nhất worker post một kết quả immutable nhỏ (`byte[]` có giới hạn) và **chỉ cấp phát ByteBuf trên EventLoop** khi có capacity.

### Những bảo đảm và giới hạn

1. `pendingBytes` chỉ tính bytes trong queue **ứng dụng**, không tính các messages đã chuyển sang Netty outbound.
2. `isWritable()` giảm số writes tiếp theo khi Netty high watermark vượt ngưỡng; nó không phải hard cap memory.
3. Khi Channel bị close hoặc handler bị remove, `cleanup()` release chỉ những buffer vẫn còn nằm trong `pending`.
4. Sau `ctx.write(next)`, Netty quản lý reference; write listener không release `next` dù Future thất bại.
5. `setApplicationPaused` minh họa **tín hiệu capacity của ứng dụng** độc lập với TCP flow control.
6. Một caller từ worker phải tự xử lý thread boundary và overflow; snippet cố ý fail-fast nếu gọi `offerOnEventLoop` ngoài EventLoop.
7. Demo chọn đóng connection khi queue vượt cap; hệ thống thật có thể reject/downgrade quality hoặc drop notifications có thứ tự theo loại protocol, **không được drop dữ liệu quan trọng âm thầm**.

### Đừng chỉ dựa vào Channel.isWritable

Trong một số transport hoặc setup, outbound writes có thể được flush nhanh vào kernel send buffer và Channel trở lại writable trước khi peer xử lý. Ngược lại, application có thể cạn DB connections dù outbound hoàn toàn writable. Muốn quản lý **tổng memory**, phải có global bytes cap, producer admission và quy tắc release permits nhất quán.

## 13. Ownership của ByteBuf qua các ngưỡng backpressure

Nguyên tắc quyết định là **ai đang sở hữu reference?**

| Thời điểm | Owner | Khi đóng/drop/overflow |
| --- | --- | --- |
| Đã `alloc().buffer()`, chưa giao ai | Caller | Caller `release()` nếu không gửi. |
| Đã gọi `offerOnEventLoop(ctx, buf)` hợp lệ, còn ở `pending` | Handler ứng dụng | Handler tự release khi discard/close. |
| Handler poll ra khỏi queue, gọi `ctx.write(buf)` | Outbound pipeline | Không release thêm trong app handler/listener. |
| Decoder giữ `ByteBuf` cumulation | Decoder/framework | Không truy cập/release nội bộ decoder. |
| Offload inbound `ByteBuf` sang worker | Worker nếu đã `retain()`/copy | Release reference bổ sung trên mọi nhánh, kể cả cancel. |
| Message đã nhận vào `SimpleChannelInboundHandler<ByteBuf>` | Handler tự auto-release sau callback (theo cấu hình) | Không double-release; nếu giữ qua callback phải retain/copy. |

Ví dụ **sai**:

~~~java
ChannelFuture f = ctx.writeAndFlush(buf);
f.addListener(done -> {
    if (!done.isSuccess()) {
        buf.release(); // SAI: outbound pipeline đã nhận ownership!
    }
});
~~~

Ví dụ đúng:

~~~java
ctx.writeAndFlush(buf).addListener(done -> {
    if (!done.isSuccess()) {
        recordWriteFailure(done.cause()); // Metric/log + policy.
        ctx.close(); // Cleanup app queue được xử lý ở channelInactive.
    }
});
// Không release buf sau write.
~~~

`recordWriteFailure` là hook ứng dụng. Đừng coi every write failure là server bug nghiêm trọng: peer reset/disconnect là một tình huống bình thường. Nếu muốn retry, dùng copy/retained reference riêng **trước handoff** và quản lý theo protocol; không dùng lại reference của Netty sau khi write.

## 14. Vì sao outbound pressure và inbound pressure không đối xứng?

TCP full-duplex cho phép mỗi phía gửi và nhận độc lập, nhưng application-level pipeline có thể phụ thuộc lẫn nhau:

~~~text
Server đọc inbound nhanh -> tạo responses -> outbound tăng
                           |
                           v
               outbound not writable
                           |
             Có thể cần giảm inbound reads
                           |
               Channel.config.setAutoRead(false)
                           |
             Khi outbound còn writable / có capacity
                           |
               setAutoRead(true) hoặc ctx.read()
~~~

Thật ra có ít nhất **hai** giới hạn độc lập:

- **Inbound overload:** request đến nhanh hơn worker/DB xử lý. Cần giảm read demand, queue bounded, concurrency limits, 429/503/BUSY nếu protocol cho phép.
- **Outbound overload:** response/notifications tạo nhanh hơn network/client nhận. Cần pause producer, outbound queue bounded, write watermarks, deadline/cancel.

Một service có thể bị cả hai cùng lúc. Ví dụ client gửi 100 requests rất nhanh nhưng đọc response rất chậm: chỉ giới hạn worker count chưa đủ nếu mỗi response quá lớn; chỉ giới hạn outbound cũng chưa đủ nếu database đã nhận hàng nghìn request.

### Có nên set AUTO_READ theo isWritable?

Đây là **một heuristic**, không phải quy tắc đúng cho mọi giao thức. Ví dụ echo đơn giản có thể tạm ngừng đọc request khi outbound unwritable để tránh tiếp tục tạo response:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canRead = ctx.channel().isWritable()
        && applicationHasInputCapacity();
    ctx.channel().config().setAutoRead(canRead);
    ctx.fireChannelWritabilityChanged();
}
~~~

`applicationHasInputCapacity` là policy của service. Khi capacity phục hồi nhưng **writability không thay đổi lần nữa**, cần một cơ chế resume độc lập từ worker completion/timer/capacity callback; nếu không Channel có thể bị pause mãi mãi. Nếu bạn chủ động quản lý `ctx.read()` với `AUTO_READ=false` như ví dụ trước, **đừng đồng thời bật/tắt autoRead tùy tiện ở handler khác**; một Channel nên có coordinator rõ ràng cho read demand.

### Tránh deadlock do backpressure vòng tròn

Một protocol cần đọc control/ACK frames mới có thể giải phóng outbound state. Nếu bạn **tắt đọc toàn bộ Channel** khi outbound unwritable, có thể chặn chính các ACK/control messages sẽ làm producer được resume. Các giao thức như HTTP/2 (WINDOW_UPDATE), WebSocket Ping/Pong hoặc custom credit protocol cần cơ chế xử lý control traffic riêng. Không dùng một công thức `!isWritable ⇒ AUTO_READ=false` cho mọi protocol.

## 15. Một ví dụ throughput: TCP vẫn khỏe nhưng application đang quá tải

Giả sử:

- Server nhận 5.000 requests/giây qua các TCP connections.
- Một request cần trung bình 50 ms xử lý DB/CPU.
- Worker pool chỉ cho tối đa 100 requests in flight.
- Client gửi request nhỏ, TCP `rwnd` và `cwnd` đều còn đủ.

Với throughput arrival `λ` và thời gian phục vụ `W`, **Little's Law** cho ta cách ước lượng concurrency cần thiết ở trạng thái ổn định:

\[
L \approx \lambda W = 5{,}000 \times 0.050 = 250 \text{ requests in flight}
\]

Nếu hệ thống chỉ có năng lực xử lý thực tế khoảng 100 requests đồng thời với latency tương đương, **lượng arrival vượt khả năng phục vụ**; việc TCP vẫn ACK bytes không giúp DB xử lý nhanh hơn. Queue công việc sẽ tăng cho đến khi hết memory/timeout nếu không có admission/backpressure/load shedding.

Giải pháp không phải tùy ý tăng `SO_RCVBUF`; tăng receive buffer có thể cho phép peer gửi được **nhiều bytes hơn trước khi bị chặn**, trong khi bottleneck DB vẫn không đổi. Cần:

1. Đặt queue work bounded và concurrency cap theo capacity DB.
2. Bắt đầu giảm inbound `ctx.read()` khi queue gần đầy.
3. Reject sớm khi không thể đợi, kèm status/error theo protocol.
4. Thiết lập request deadlines và cancellation.
5. Theo dõi latency và queue wait time, không chỉ network throughput.

Little's Law chỉ là **quan hệ trung bình ở trạng thái ổn định**; không tự chứng minh thông lượng cực đại hay giúp chọn worker count chính xác nếu service-time distribution, retries và priority phức tạp.

## 16. Slow consumer: khi server tạo dữ liệu nhanh hơn client đọc

Một server đẩy event đến 1.000 clients. Nếu một client treo UI hoặc mạng chậm, producer vẫn có thể tiếp tục tạo notification mỗi giây. TCP cố gắng điều tiết bytes trên socket, nhưng phía server có thể gặp:

~~~text
App producer:       10 MiB/s
Client reads:        100 KiB/s
Net growth:        ~9.9 MiB/s, nếu app tự queue vô hạn

Sau 60 giây:
  > 500 MiB bị tích lũy cho MỘT slow client trong thiết kế tệ.
~~~

Ngay cả khi `Channel.isWritable()` chuyển false, producer chưa chắc tự dừng. Ứng dụng phải liên kết writability với sản xuất dữ liệu, queue có hạn và deadline disconnect.

### Chiến lược theo loại dữ liệu

| Dữ liệu | Khi client chậm | Điều tuyệt đối tránh |
| --- | --- | --- |
| Số dư/tác vụ tài chính, transactional command | Bảo đảm thứ tự, idempotency/replay, reject hoặc kết thúc session an toàn. | Drop âm thầm message bắt buộc. |
| Giá thị trường/telemetry có state mới nhất | Có thể coalesce “giá trị mới nhất” theo key nếu protocol cho phép. | Queue mọi bản cũ tới vô hạn. |
| Log streaming có checkpoint | Tạm dừng upstream hoặc gửi checkpoint/offset resume. | Mất offset rồi coi là đã giao thành công. |
| Video/live updates | Có thể drop frame ít quan trọng/adapt bitrate. | Bắt buộc mọi client nhận mọi frame bằng queue vô hạn. |
| File transfer | Tạm dừng đọc file khi outbound unwritable, giới hạn chunk window. | Đọc cả file vào RAM trước khi bắt đầu gửi. |
| WebSocket feed | Per-session queue cap; chậm quá thì application Close (ví dụ 1008/1013 theo policy). | Gửi mã close đặc biệt 1006 lên wire hoặc reset socket tùy tiện. |

**Không một chiến lược chung nào phù hợp mọi thông điệp.** Hệ thống cần quy định message có thể drop, coalesce, retry hay phải giao chính xác, và cơ chế ACK nếu cần xác nhận processing ở peer.

## 17. HTTP/2, WebSocket, TLS và UDP: cùng nguyên tắc, tín hiệu khác nhau

### HTTP/2 có thêm flow control ở tầng protocol

HTTP/2 multiplex nhiều stream trên một TCP connection. Ngoài TCP `rwnd/cwnd`, HTTP/2 còn có **flow-control windows cấp stream và connection** cho DATA frames. `Http2StreamChannel.isWritable()` liên quan stream-level writability theo Netty; nó không thay thế kiểm soát connection/global buffers.

~~~text
HTTP/2 Stream A DATA ── stream flow-control A ──┐
HTTP/2 Stream B DATA ── stream flow-control B ──┼─ connection window
HTTP/2 Stream C DATA ── stream flow-control C ──┘        |
                                                  TCP socket
                                            TCP rwnd/cwnd
~~~

Nếu pause `AUTO_READ` ở **parent TCP Channel**, bạn có thể ngăn cả WINDOW_UPDATE/HEADERS/control frames đi vào decoder, gây vòng đợi không mong muốn. Với HTTP/2 nên dựa vào flow control/queue/quota đúng stream/connection, xử lý WINDOW_UPDATE theo API và giữ control traffic tiến triển.

### WebSocket nằm trên một TCP connection

WebSocket frame không cung cấp sẵn message demand/credit rõ ràng như một reactive stream. Nếu client nhận chậm, phía server vẫn cần per-session outbound queue bounded. Tắt đọc toàn Channel có thể làm ứng dụng bỏ lỡ Close/Ping/Pong hoặc ACK logic, nên cần cân nhắc fairness và timeout. Khi ngắt session do overload, thực hiện WebSocket Close handshake nếu transport còn có thể sử dụng, không cố gửi Close tới socket đã hỏng.

### TLS thêm một lớp buffer và handshake

`SslHandler` mã hóa/giải mã và có thể giữ dữ liệu handshake/encrypted bytes pending. `Channel.isWritable()` ở application không phải toàn bộ memory budget của `SslHandler`, OpenSSL/native allocator hoặc kernel send buffer.

Trong TLS handshake, peer cần gửi/nhận handshake records. Nếu application pause inbound trước khi handshake hoàn tất do một trạng thái quota sai, có thể tạo timeout không cần thiết. Đặt `SslHandler` ở đầu pipeline, quản lý handshake timeout riêng, và điều tiết application data **sau khi** TLS/session state hợp lệ.

### UDP khác TCP

UDP không có TCP `rwnd`, retransmission hoặc stream ordering mặc định. Nếu UDP receiver không đọc kịp, OS có thể **drop datagram**, không tạo backpressure TCP về sender. Với Netty `DatagramChannel` phải tự thiết kế rate limiting, bounded queues, loss policy hoặc application-level feedback nếu protocol yêu cầu. Không copy giải pháp TCP `AUTO_READ=false ⇒ peer tự chậm lại` sang UDP.

## 18. Điểm nghẽn từng tầng và câu hỏi chẩn đoán

| Biểu hiện | Điều nên xem trước | Cách khắc phục có khả năng phù hợp |
| --- | --- | --- |
| Kernel `rwnd` thường bằng 0 | App có đọc? EventLoop có block? Receive buffer? | Dừng blocking, đọc khi có capacity; điều tra consumer, không chỉ tăng buffers. |
| RTT/loss/retransmit tăng | Network, cwnd, path congestion, NIC/drop | Phân tích TCP metrics/packet capture, congestion, route. |
| `isWritable()==false` kéo dài | Netty outbound pending bytes, peer đọc chậm, flush policy | Pause producer, queue cap, batch flush, slow-client timeout. |
| `isWritable()==true` nhưng RAM tăng | Queue **trước** Netty, workers, caches, large DTOs | Đặt cap ứng dụng theo bytes và global budget. |
| Worker queue đầy | Service/backend quá chậm hoặc arrival quá cao | Admission/concurrency, scaling phù hợp, giảm work, shed. |
| EventLoop CPU 100% | Blocking handler, encode/decode nặng, too many callbacks | Profile EventLoop, offload bounded, tránh busy loop. |
| `AUTO_READ=false` nhưng request vẫn được phát | Frames đã có trong decoder cumulation hoặc một read sinh nhiều frames | Giới hạn queue/frames và không giả định 1 read = 1 message. |
| Sau khi pause, kết nối treo mãi | Không có resume event hoặc tạo control-plane deadlock | Bảo đảm tín hiệu resume từ worker/writability/timeout. |
| TLS handshake timeout tăng | Pause đọc sai tầng, TLS CPU, key exchange, transport | Không block handshake; timeout và canary. |
| HTTP/2 stream không tiến triển | WINDOW_UPDATE/flow-control/window exhausted | Kiểm tra stream/connection windows và read policy. |
| Disconnect khi backlog cao gây leak | App giữ ByteBuf chưa handoff | Cleanup trong `channelInactive`/`handlerRemoved`/cancellation. |
| CPU thấp nhưng throughput thấp | Worker concurrency cap quá nhỏ, waiting I/O/network | Đo queue wait, DB latency, socket metrics trước khi đổi cap. |

### Không tối ưu "watermark thấp nhất là tốt nhất"

Watermark quá thấp có thể làm producer bật/tắt liên tục, giảm throughput và tăng overhead; watermark quá cao có thể tăng latency, memory và thời gian drain. Chọn ngưỡng bằng thử nghiệm dựa trên **số active connections, avg/p99 message size, bitrate và memory budget**.

`SO_SNDBUF` và `SO_RCVBUF` là cấu hình socket buffers chịu ảnh hưởng OS; tăng chúng không thay thế load shedding, và có thể làm latency/backlog tăng. `TCP_NODELAY` chủ yếu tác động Nagle/latency gói nhỏ; `SO_KEEPALIVE` hỗ trợ phát hiện dead peers theo OS, **không** thay CPU/DB admission control.

## 19. Các phản mẫu dễ dẫn đến memory leak hoặc latency cao

### Phản mẫu 1 — tạo queue không giới hạn khi not writable

~~~java
if (!ctx.channel().isWritable()) {
    pending.add(response); // SAI nếu ArrayDeque không có cap.
}
~~~

Thêm `MAX_PENDING_BYTES`, policy reject/coalesce/close và giải phóng khi Channel inactive. Nếu response là `ByteBuf`, phải quản lý reference của buffer này cho tới khi handoff/release.

### Phản mẫu 2 — chờ TCP/window bằng Thread.sleep trên EventLoop

~~~java
while (!ctx.channel().isWritable()) {
    Thread.sleep(10); // SAI: chặn EventLoop, không thể xử lý I/O.
}
~~~

Đúng hướng: ghi nhận trạng thái pause và tiếp tục trên `channelWritabilityChanged` hoặc callback capacity; không spin/busy-wait.

### Phản mẫu 3 — để ThreadPoolExecutor dùng queue vô hạn

~~~java
ExecutorService workers = Executors.newFixedThreadPool(8);
// newFixedThreadPool dùng unbounded queue cho các task chờ.
~~~

Với workload chưa được admission kiểm soát, backlog tasks vẫn tăng. Dùng bounded `ThreadPoolExecutor` hoặc hệ thống semaphore/rate limiting phía trước và xử lý `RejectedExecutionException` có ý thức.

### Phản mẫu 4 — chỉ set AUTO_READ=false và kỳ vọng queue rỗng

~~~java
ctx.channel().config().setAutoRead(false);
// SAI nếu handler vẫn nhận nhiều frames đã decode rồi push
// tất cả vào application queue không giới hạn.
~~~

Đúng hướng: giới hạn per-channel decoded messages, per-frame size, global queue/task cap; kiểm tra xử lý trong cùng read loop.

### Phản mẫu 5 — release lại ByteBuf sau write failure

~~~java
ctx.writeAndFlush(buf).addListener(f -> {
    if (!f.isSuccess()) {
        buf.release(); // SAI: đã chuyển ownership cho Netty.
    }
});
~~~

Đúng hướng: cleanup **chỉ app-owned pending buffers**; buffer đã handoff do outbound pipeline quản lý.

### Phản mẫu 6 — khóa read cho mọi HTTP/2 stream

Một stream chậm làm parent `AUTO_READ=false`; các stream khác mất WINDOW_UPDATE/HEADERS nên cũng không tiến triển. Giải pháp: quota per stream, connection total budget, flow control đúng tầng và ưu tiên xử lý control traffic.

### Phản mẫu 7 — xem write Future success là “peer đã xử lý”

TCP write Future success không bảo đảm client parse hoặc commit response. Nếu nghiệp vụ yêu cầu xác nhận, hãy thiết kế application ACK, sequence number, checkpoint/idempotency và timeout riêng.

## 20. Kiểm thử inbound: một read có thể tạo nhiều messages

`EmbeddedChannel` cho phép kiểm tra decoder/handler logic mà không mở socket thật. Test này cố tình đưa ba dòng vào cùng một inbound `ByteBuf`, chứng minh không được dựa trên giả định **một lần đọc = một request**.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public final class MultipleFramesInOneReadTest {
    public static void main(String[] args) {
        List<String> seen = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String message) {
                    seen.add(message);
                }
            });

        try {
            channel.config().setAutoRead(false);
            channel.writeInbound(Unpooled.copiedBuffer(
                "one\ntwo\nthree\n", StandardCharsets.UTF_8));

            if (!seen.equals(List.of("one", "two", "three"))) {
                throw new AssertionError("Expected 3 decoded frames: " + seen);
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Multiple frames from one buffer: PASS");
    }
}
~~~

**Giới hạn kiểm thử:** `EmbeddedChannel.writeInbound(...)` là **injection vào pipeline**, không mô phỏng chính xác thời điểm OS/netty tự kích hoạt socket read khi `AUTO_READ=false`. Test này khẳng định decoder có thể sinh nhiều messages từ **một input buffer**; cơ chế demand và TCP receive-window phải được kiểm tra bằng integration test trên `NioSocketChannel` thật.

## 21. Kiểm thử outbound: buffer còn trong app queue phải được release

Test sau pause **ở cấp ứng dụng** để chắc chắn còn buffer trong `pending`, rồi đóng Channel. Nó kiểm tra nguyên tắc ownership và cleanup, không phụ thuộc vào timing OS hoặc việc `EmbeddedChannel` có làm writable chuyển false hay không.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;

public final class BoundedOutboundCleanupTest {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void closesAndReleasesUnsent() {
        BoundedOutboundHandler writer = new BoundedOutboundHandler();
        EmbeddedChannel channel = new EmbeddedChannel(writer);
        try {
            ChannelHandlerContext ctx = channel.pipeline().context(writer);
            writer.setApplicationPaused(ctx, true);

            ByteBuf queued = Unpooled.copiedBuffer(
                "pending\n", StandardCharsets.UTF_8);
            writer.offerOnEventLoop(ctx, queued);
            check(writer.pendingApplicationBytes() == 8,
                "Phải có 8 bytes còn trong app queue");
            check(queued.refCnt() == 1, "Handler vẫn sở hữu queued buffer");

            channel.close();
            channel.runPendingTasks();
            check(writer.pendingApplicationBytes() == 0,
                "App queue phải về 0 khi Channel đóng");
            check(queued.refCnt() == 0,
                "Buffer chưa handoff phải được release");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    static void resumesAndHandsOff() {
        BoundedOutboundHandler writer = new BoundedOutboundHandler();
        EmbeddedChannel channel = new EmbeddedChannel(writer);
        try {
            ChannelHandlerContext ctx = channel.pipeline().context(writer);
            writer.setApplicationPaused(ctx, true);
            ByteBuf queued = Unpooled.copiedBuffer(
                "ready\n", StandardCharsets.UTF_8);
            writer.offerOnEventLoop(ctx, queued);
            writer.setApplicationPaused(ctx, false);
            channel.runPendingTasks();

            Object sent = channel.readOutbound();
            try {
                check(sent instanceof ByteBuf, "Expected outbound ByteBuf");
                check(((ByteBuf) sent).toString(StandardCharsets.UTF_8)
                    .equals("ready\n"), "Unexpected payload");
            } finally {
                ReferenceCountUtil.release(sent);
            }
            check(writer.pendingApplicationBytes() == 0,
                "Queue phải rỗng sau handoff");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        closesAndReleasesUnsent();
        resumesAndHandsOff();
        System.out.println("Bounded outbound ownership: PASS");
    }
}
~~~

Ở test thứ hai, sau khi `readOutbound()` trả `ByteBuf`, **test** trở thành owner và phải release trong `finally`. Đừng release buffer đó ở write listener của handler. `finishAndReleaseAll()` dọn mọi inbound/outbound message vẫn nằm trong `EmbeddedChannel`.

### Nếu muốn kiểm tra watermark thật

Một `EmbeddedChannel` có thể chuyển outbound message ngay vào queue nội bộ mà không trải qua socket send buffer như NIO thực, vì vậy không nên viết test với giả định cứ đặt high watermark = 1 byte thì `isWritable()` chắc chắn false trong mọi lần chạy. Dùng test riêng với NIO server/client thật và một client đọc chậm, kèm **deadline** và metrics.

## 22. Integration test: client gửi nhanh, nhận chậm

Thiết lập NIO server và client trên loopback, sau đó thực hiện hai kịch bản:

### Kịch bản A — inbound flood khi worker chậm

1. Khởi chạy server với `LineBasedFrameDecoder`, `AUTO_READ=false`, worker pool bounded và handler ở phần 10.
2. Client gửi nhiều dòng ngắn liên tiếp, không đợi response.
3. Quan sát queue/worker utilization, số request bị từ chối và latency.
4. Xác nhận app không giữ vô hạn messages: per-channel queue không quá cap, worker queue không vượt mức cấu hình.
5. Khi worker giải phóng capacity, server tiếp tục đọc và xử lý nếu connection vẫn open.
6. Nếu overflow xảy ra, kết quả theo chính sách close/error, không OOM.

### Kịch bản B — slow reader khi server push data

1. Server đẩy các chunk có kích thước giới hạn vào `BoundedOutboundHandler`.
2. Client cố tình **không gọi read()** hoặc đọc rất chậm trong một khoảng có deadline.
3. Quan sát `Channel.isWritable()` và sự kiện `channelWritabilityChanged()` theo thời gian.
4. Xác nhận app `pendingBytes` không vượt quota; nếu queue đầy, policy reject/close được thực thi.
5. Client bắt đầu đọc trở lại; kiểm tra queue dần drain nếu Channel vẫn active.
6. Đóng client đột ngột; xác nhận pending buffers/worker state được cleanup.
7. Lặp dưới nhiều connection để xem global memory budget, không chỉ per-Channel.

**Chú ý kết quả không tất định:** Loopback kernel buffer lớn có thể nhận hết response nhỏ ngay cả khi client không đọc, nên test có thể **không thấy writable=false** nếu dữ liệu chưa đủ nhiều. Không ép test phải có một số write failure hay TCP zero-window đúng một thời điểm. Đo backlog, bytes, RTT/window qua công cụ OS và dùng fixture có thể tạo pressure đủ lớn.

### Quan sát TCP bằng công cụ hệ điều hành

Trên môi trường được phép, có thể dùng `ss -tin` (Linux), `netstat`/công cụ hệ điều hành, `tcpdump`/Wireshark để quan sát receive window, send queue, retransmits và RTT. Những metrics này **khác tầng** với `Channel.isWritable()` hoặc `pendingApplicationBytes()`. Nếu capture traffic có TLS, không cố suy đoán DATA plaintext chỉ từ TCP capture.

## 23. Metric: cần phân biệt đúng bottleneck

Gợi ý dashboard theo từng lớp:

| Nhóm | Metric | Câu hỏi vận hành |
| --- | --- | --- |
| TCP receiver | Advertised receive window, zero-window events, receive buffer | Receiver có ngừng rút kernel buffer không? |
| TCP sender/network | RTT, retransmits, cwnd, send queue | Đường mạng có congestion/loss không? |
| Netty inbound | `AUTO_READ` state, read demand rate, decoder over-limit errors | Có đang đọc quá khả năng xử lý không? |
| Netty outbound | `isWritable` state, outbound pending bytes, time not-writable | Client/network có làm pending writes bị dồn không? |
| Application per Channel | Pending app bytes, pending request count, oldest queued age | Slow clients có làm queue tăng không? |
| Application global | Total queued bytes, worker queue depth, active tasks, rejected tasks | Server có vượt memory/CPU/DB budget không? |
| Latency | Queue wait p95/p99, processing p95/p99, response latency | Quá tải đang tăng trễ ở bước nào? |
| Cancellation | Task cancels, deadline exceeded, buffer releases, channel closes | Việc hủy/cleanup có hoàn tất không? |
| Correctness | Retry count, application ACK/sequence gaps | Có drop/duplicate/mất thứ tự message không? |

### Cảnh báo nên dựa trên nhiều tín hiệu

`isWritable=false` trong vài milliseconds có thể là trạng thái bình thường khi có burst; đừng alert ERROR cho mỗi chuyển trạng thái. Ngược lại, nếu app queue tăng đều, p99 latency tăng và worker queue gần đầy, đó là overload **dù Netty writable=true**.

Tăng độ chính xác bằng correlation giữa TCP stats, Netty pending bytes, worker pool và request latency. Không tạo metrics labels theo request ID, raw SNI/URI, user ID hay exception message tự do làm bùng nổ cardinality.

## 24. Runbook xử lý tình trạng nghẽn trong production

### Bước 1 — phân loại trước khi chỉnh cấu hình

Đặt một trong các giả thuyết:

- **Network congestion**: RTT/retransmits/cwnd cho thấy path đang chậm.
- **Slow receiver**: TCP `rwnd` thu hẹp, client không đọc, outbound backlog tăng.
- **Application backend overload**: worker/DB queue đầy, request wait time tăng.
- **EventLoop starvation**: callback/handler block, decoder quá nặng, event loop delay tăng.
- **Memory pressure trước Netty**: nhiều DTO/ByteBuf/tasks đang chờ ở app queue.
- **Protocol-level flow-control blockage**: HTTP/2 stream/connection window hoặc custom credit không tiến triển.

Không tăng tất cả socket buffers và watermarks như một cách khắc phục mặc định; điều đó có thể **che giấu bottleneck** và đẩy OOM đến muộn hơn.

### Bước 2 — giảm sinh tải nhanh, không chặn EventLoop

1. Giảm concurrency phía ingress bằng admission/semaphore nếu overload.
2. Đặt deadline cho requests; hủy queued/expired work.
3. Pause/batch outbound producers theo writability, stop broadcast lớn tới slow consumers.
4. Với request có thể từ chối, trả lỗi nhất quán với retry/backoff và idempotency policy.
5. Với long-lived connections, tạm giảm batch size hoặc áp quota; slow clients quá lâu thì terminate theo giao thức.
6. Giữ control traffic quan trọng đi qua khi có thể, tránh deadlock.

### Bước 3 — bảo toàn memory và ownership

Kiểm tra **ba** loại backlog: app pending bytes, Netty pending outbound bytes và worker task queue. Đảm bảo mỗi queue có cap; mỗi buffer được release đúng một lần; canceled tasks không giữ references quá lâu; global budget vẫn có hiệu lực khi số Channel tăng.

### Bước 4 — khôi phục có kiểm soát

Khi queue giảm xuống ngưỡng an toàn, cho producer resume theo batch, không mở toàn bộ flood gate cùng lúc. Nếu có nhiều tenants/channels, áp dụng fair scheduling hoặc per-tenant quotas để một client nhanh không chiếm hết capacity. Theo dõi throughput và p99 latency **sau khi** resume, không chỉ số Connection alive.

### Bước 5 — ngăn tái diễn

Tìm nguyên nhân gốc: client lỗi/không đọc, backend timeouts, retry storm, data burst, frame size không giới hạn, socket buffer tuning thiếu căn cứ hoặc bug EventLoop blocking. Sau đó thêm regression test và alert cho tình huống tương ứng.

## 25. Bài tập thực hành

1. **Phân biệt rwnd và cwnd:** mô tả ai duy trì mỗi window và điều kiện nào làm chúng giảm, dùng sơ đồ client → server.
2. **Queue budget:** với 5.000 connections, mỗi connection có queue 128 KiB và 2.000 shared tasks × 32 KiB, ước tính memory của **chỉ hai loại queue**, chưa tính TLS/Netty/OS.
3. **AUTO_READ:** tạo một Netty line server với `AUTO_READ=false`, sử dụng `ctx.read()` khi queue rỗng và đo số read cycles.
4. **Một read nhiều request:** chạy `MultipleFramesInOneReadTest`, giải thích vì sao giới hạn request queue vẫn cần thiết.
5. **Bounded worker pool:** cố tình tạo backend 200 ms/task; giới hạn 4 worker, 128 waiting tasks và quan sát overload policy.
6. **Rate limit khác backpressure:** áp token bucket theo tenant nhưng vẫn giữ queue bounded; giải thích vì sao cả hai đều cần.
7. **Slow reader:** viết client không đọc response một thời gian, theo dõi `isWritable`, app pending bytes và TCP send queue nếu OS hỗ trợ.
8. **Ownership:** chạy `BoundedOutboundCleanupTest`; thử xóa `cleanup()` và dùng leak detector để quan sát vấn đề, sau đó phục hồi.
9. **Application pause:** dùng `setApplicationPaused(ctx, true)` trong handler outbound; xác nhận buffer chưa được handoff và có thể resume.
10. **Global quota:** mở hàng nghìn connections cùng lúc; thêm global bytes semaphore để tổng pending memory không vượt ngân sách.
11. **Cancel:** đóng Channel giữa lúc worker xử lý, đảm bảo task cancel được yêu cầu và output đến muộn không gửi lại.
12. **HTTP/2:** mở hai streams trên cùng TCP connection; làm một stream chậm và kiểm tra flow control/window/worker quotas của stream còn lại.
13. **WebSocket:** gửi broadcast 10.000 messages/giây, giới hạn queue cho mỗi session và thiết kế policy coalesce/drop/close.
14. **UDP:** so sánh phản ứng khi receiver chậm giữa TCP và UDP; đề xuất cơ chế feedback phù hợp nếu message không được phép mất.
15. **Incident drill:** tạo worker saturation rồi lần lượt giảm arrival, thay quota, resume; ghi dashboard before/after và lựa chọn tradeoff.

## 26. Câu hỏi tự đánh giá

1. **TCP `rwnd` dùng để bảo vệ điều gì?** Không gian nhận bytes của TCP receiver, chủ yếu là khả năng buffer ở kernel.
2. **TCP `cwnd` do ai quản lý?** Sender/congestion-control algorithm dựa vào trạng thái đường truyền.
3. **`rwnd` nhỏ có chứng minh DB server quá tải không?** Không; cần metric application/backend riêng.
4. **Vì sao flow control TCP không bảo vệ app queue?** TCP không biết object/task đã tạo, queue trong Java hoặc hạn mức DB.
5. **`AUTO_READ=false` có đảm bảo mỗi `ctx.read()` chỉ phát một message không?** Không; một read có thể tạo nhiều decoded frames.
6. **Tại sao cần queue cap ngay cả khi tắt AUTO_READ?** Frames có thể đã nằm trong kernel/decoder hoặc được phát nhiều trong cùng một vòng đọc.
7. **`Channel.isWritable()` phản ánh gì?** Trạng thái writability cục bộ Netty/transport, đặc biệt outbound pending buffer và user-defined flags.
8. **WriteBufferWaterMark có hard cap toàn bộ memory không?** Không; không bao gồm mọi app queue/worker objects và kernel buffers.
9. **Đặt low/high watermark khác nhau để làm gì?** Tạo hysteresis, tránh bật/tắt producer liên tục.
10. **Write Future success đồng nghĩa peer application đã xử lý không?** Không; nếu cần chứng nhận xử lý phải có application ACK.
11. **Có được gọi `Future.sync()` trong EventLoop không?** Không; chặn EventLoop, có thể gây deadlock/latency cao.
12. **Khi nào application release outbound ByteBuf?** Trước handoff nếu bị reject/drop/close; sau `ctx.write` Netty quản lý reference đã bàn giao.
13. **Lý do chỉ giới hạn số messages chưa đủ?** Message sizes khác nhau và có thể có buffer rất lớn.
14. **Vì sao cần cả per-Channel và global budget?** Nhiều Channel × queue cap có thể vượt tổng memory của server.
15. **Sự khác nhau giữa backpressure và load shedding?** Backpressure yêu cầu producer chậm lại; shedding bỏ/từ chối công việc khi không thể xử lý.
16. **Khi worker pool queue đầy nên làm gì?** Reject theo policy, giảm ingress/read demand và không tạo queue thay thế vô hạn.
17. **Vì sao tắt read theo isWritable có thể gây deadlock?** Có thể chặn control/ACK frames cần để tiếp tục gửi, nhất là HTTP/2.
18. **HTTP/2 có flow control riêng không?** Có, cho DATA theo stream và connection, ngoài TCP flow control.
19. **WebSocket tự đảm bảo client xử lý kịp messages không?** Không; cần per-session queue cap và application policy.
20. **UDP receiver chậm có TCP-style rwnd không?** Không; có thể drop datagrams, cần giao thức feedback nếu muốn reliability.
21. **Cần đo gì khi `isWritable=true` nhưng heap vẫn tăng?** Application queues, worker payload, caches, allocations và global budgets.
22. **Vì sao `Thread.sleep()` trong `channelRead` là sai?** Chặn EventLoop đang phục vụ nhiều Channels, kéo dài latency/I/O backlog.
23. **Giới hạn flow-control nào giải quyết service DB quá tải?** TCP rwnd không đủ; cần application admission, concurrency cap và bounded queue.
24. **Cơ chế resume đến từ đâu?** `channelWritabilityChanged`, worker completion, quota release, timer/credit update hoặc tín hiệu protocol phù hợp.

## 27. Checklist áp dụng vào hệ thống Netty

- [ ] Phân biệt rõ `rwnd`, `cwnd`, Netty writability và app capacity.
- [ ] Đã xác định bottleneck chính: network, remote reader, EventLoop, DB/CPU hoặc application queue.
- [ ] Decoder có maximum frame/message size hợp lý.
- [ ] Inbound queue có giới hạn **count và bytes**, không giả định một read = một message.
- [ ] Outbound application queue có giới hạn **bytes và count**.
- [ ] Có global queued-bytes và in-flight-request budget, không chỉ per-Channel.
- [ ] Worker executors có queue bounded và rejection/cancellation policy.
- [ ] Không làm blocking I/O, busy-wait hoặc `Future.sync()` trong EventLoop.
- [ ] `AUTO_READ`/`ctx.read()` được điều phối ở một nơi; không có hai handlers trái ngược tự bật/tắt.
- [ ] Khi pause có tín hiệu resume rõ ràng, không cần spin.
- [ ] Có policy bảo đảm control/ACK traffic vẫn tiến triển ở protocol cần nó.
- [ ] `WRITE_BUFFER_WATER_MARK` được chọn qua load test và quan sát, không copy mù quáng.
- [ ] `isWritable()` là tín hiệu scheduling, không phải chứng nhận remote processing.
- [ ] Đã phân biệt `write`, `flush` và write Future thành công.
- [ ] `ByteBuf` chưa handoff được release khi reject/drop/cancel/close.
- [ ] `ByteBuf` đã handoff không bị release lần hai trong write listener.
- [ ] Có deadline và cancel cho công việc backend.
- [ ] Có overload status/close/drop policy phù hợp tính đúng đắn của protocol.
- [ ] Có metrics TCP/Netty/app theo đúng tầng.
- [ ] Có integration test với slow reader và inbound flood, không chỉ `EmbeddedChannel`.
- [ ] Hệ thống vẫn ổn định khi số connections tăng và khi peer disconnect đột ngột.

## 28. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ChannelConfig`](https://netty.io/4.2/api/io/netty/channel/ChannelConfig.html): `setAutoRead`, `isAutoRead`, buffer/watermark configuration.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `AUTO_READ`, `WRITE_BUFFER_WATER_MARK`, socket buffer options.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): `read`, `isWritable`, `bytesBeforeUnwritable`, `bytesBeforeWritable` và lifecycle.
- [Netty 4.2 — `ChannelOutboundBuffer`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundBuffer.html): pending outbound messages và writability (thành phần nội bộ transport, không dùng trực tiếp trong business code).
- [Netty 4.2 — `WriteBufferWaterMark`](https://netty.io/4.2/api/io/netty/channel/WriteBufferWaterMark.html): low/high watermark semantics.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html) và [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `channelRead`, `channelReadComplete`, `read` và pipeline events.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): kết quả write bất đồng bộ, listeners và tránh blocking.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) và [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): retain, release và ownership.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html): TCP framing và maximum frame size.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): unit test pipeline trong bộ nhớ.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): receive window, flow control và TCP behavior.
- [RFC 5681 — TCP Congestion Control](https://www.rfc-editor.org/rfc/rfc5681): congestion window và congestion control cổ điển; thuật toán thực tế có thể khác.
- [RFC 7323 — TCP Extensions for High Performance](https://www.rfc-editor.org/rfc/rfc7323): window scaling và TCP timestamps.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): stream/connection flow control và WINDOW_UPDATE.

> **Ghi nhớ:** **TCP `rwnd` hạn chế bytes theo bộ đệm bên nhận; TCP `cwnd` hạn chế gửi theo tình trạng mạng; Netty writability phản ánh outbound queue cục bộ; application backpressure/admission quản lý RAM, CPU, backend và deadline.** Không lớp nào thay được lớp khác. Muốn server Netty sống sót khi slow consumers và traffic burst, hãy dùng queue **bounded**, pause/resume có tín hiệu, ownership `ByteBuf` rõ ràng và xử lý toàn bộ control flow mà không block EventLoop.
