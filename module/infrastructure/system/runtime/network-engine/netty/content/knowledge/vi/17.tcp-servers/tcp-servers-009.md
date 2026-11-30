# Đặt giới hạn bộ nhớ và công việc theo kết nối

Trong chương **TCP server** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, server bất đồng bộ có thể phục vụ hàng nghìn `Channel` trên số lượng `EventLoop` nhỏ. Đây là lợi thế của Netty, nhưng cũng tạo ra một vấn đề vận hành: **mỗi kết nối không được phép giữ bộ nhớ hoặc tạo công việc không giới hạn**. Một peer đọc chậm, gửi request liên tục hoặc giữ frame chưa hoàn chỉnh có thể khiến tổng tài nguyên tăng nhanh dù code không hề có lỗi “quên release” rõ ràng.

Ví dụ, server có 10.000 kết nối; nếu mỗi kết nối giữ 100 request đang chờ, mỗi request mang 64 KiB payload, riêng dữ liệu payload đã lên tới khoảng 61 GiB. Nếu chuyển toàn bộ việc xử lý sang một executor có queue không giới hạn, server chỉ đổi từ nghẽn EventLoop sang nghẽn hàng đợi. Nếu chỉ kiểm tra `Channel.isWritable()`, server cũng chưa giới hạn được inbound cumulation, dữ liệu trong task hoặc bộ nhớ của TLS.

**Mục tiêu** của bài này là thiết kế một cơ chế giới hạn theo hai chiều:

- **Theo kết nối:** số request đang xử lý, tổng byte đang được application giữ, số byte response đang chờ ghi, tốc độ và thời gian hoàn thành mỗi request.
- **Toàn server:** số Channel đang mở, tổng request/byte inflight, số worker và độ dài hàng đợi business executor, tổng direct/heap memory và headroom.

> **Quy tắc quan trọng:** Đo byte ở ranh giới cấp phát hoặc chuyển ownership; giới hạn cả **số lượng** lẫn **dung lượng**; trả quota đúng lúc công việc kết thúc; dùng backpressure thay vì chặn EventLoop. `maxFrameLength`, `WriteBufferWaterMark` và `ReferenceCountUtil.release` đều cần thiết, nhưng **không cái nào một mình là hard limit cho toàn bộ memory**.

Bài sử dụng Java và Netty 4.1.x, giải thích cả TCP framing, `ByteBuf`, reference counting, bounded executor, `ChannelPipeline`, write futures và kiểm thử `EmbeddedChannel`. Đây là những thành phần cần thiết để xây server TCP có khả năng vận hành dưới tải bất đồng bộ, tránh giữ direct memory và tránh chạy blocking work trên EventLoop.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liệt kê các nguồn tiêu thụ bộ nhớ của một TCP connection, từ codec cumulation đến outbound write queue.
2. Phân biệt `maxFrameLength`, giới hạn byte đang xử lý, số task đang chạy và high/low write watermarks.
3. Thiết kế quota **per-Channel** và quota **global** có thứ tự kiểm tra rõ ràng.
4. Tránh executor có hàng đợi vô hạn và biết xử lý `RejectedExecutionException` an toàn.
5. Chuyển dữ liệu từ `ByteBuf` sang snapshot chỉ khi đã được admission; không dùng buffer sau auto-release.
6. Tạm dừng/khôi phục inbound read bằng `setAutoRead(false/true)` mà không block EventLoop.
7. Phân biệt backpressure inbound với `isWritable()` cho outbound.
8. Trả quota chính xác khi thành công, lỗi, từ chối, đóng Channel hoặc business task hoàn tất muộn.
9. Viết một TCP server có frame cap, per-connection job/byte limit, global budget và bounded worker pool.
10. Kiểm thử các đường success, reject, slow client, channel close và resource cleanup.

## 2. Hệ thống tài nguyên của một TCP connection

Một Netty `Channel` có thể đi qua nhiều tầng trước khi response thật sự rời hệ thống:

```mermaid
flowchart LR
    SOCKET["TCP socket / kernel buffers"] --> TLS["TLS record buffers<br/>nếu bật SslHandler"]
    TLS --> DEC["Framing decoder<br/>cumulation"]
    DEC --> APP["Business handler<br/>ByteBuf / DTO / snapshots"]
    APP --> QUEUE["Business executor<br/>bounded queue + running tasks"]
    QUEUE --> OUT["Outbound ByteBuf<br/>write buffer"]
    OUT --> SOCKET
    APP -. "admission/quota" .-> LIMIT["Per-Channel budget"]
    QUEUE -. "global reservation" .-> GLOBAL["Server-wide budget"]
    OUT -. "isWritable / watermarks" .-> FLOW["Read backpressure"]
```

Ngay cả khi mỗi handler cuối cùng đều gọi `release()`, memory vẫn có thể tăng vì quá nhiều message đang **được giữ hợp lệ** để chờ công việc. Vấn đề ở đây là **retention và độ sâu hàng đợi**, không chỉ memory leak.

### 2.1. Các nguồn bộ nhớ cần phân biệt

| Nguồn tài nguyên | Đo lường | Ai thường chịu trách nhiệm |
| --- | --- | --- |
| TCP/kernel receive/send buffers | Socket options, OS metrics | OS và cấu hình transport |
| TLS handshake/record buffers | TLS active sessions, direct memory, RSS | `SslHandler` / TLS engine |
| Framing decoder cumulation | Inbound frame size, incomplete frames, thời gian giữ | Decoder và connection timeout policy |
| Inbound `ByteBuf` đã decode | `readableBytes()`, `refCnt()` | Handler đang sở hữu frame |
| Application snapshot/DTO | Tổng byte đang giữ theo Channel | Business admission/owner |
| Pending business tasks | Số job và số byte nằm trong queue + đang chạy | Business executor + application |
| Outbound data chưa ghi xong | Bytes do handler đưa vào write, `isWritable()` | Outbound handler/Channel |
| Pooled allocator reserved memory | `PooledByteBufAllocatorMetric` | Netty allocator; có thể cache để tái dùng |
| Observability/metadata | Số map entry, timer, context và request | Session/application state |

Một con số như `readableBytes() == 20` không cho biết buffer có capacity 4 KiB hay đang giữ một `retainedSlice` từ backing allocation 4 MiB. Ngược lại, allocator pool giữ một chunk đã được release để tái dùng **không tự động** là leak.

### 2.2. Memory quota logic khác RSS hard cap

Giả sử bạn tự giới hạn snapshot của mỗi Channel không vượt 16 KiB. Đây là giới hạn **application-owned in-flight bytes**. Nó chưa bao gồm:

- Bộ nhớ allocator làm tròn theo size classes.
- `ByteToMessageDecoder` cumulation hoặc frame đã vào pipeline.
- Outbound message được ghi qua handler khác.
- JDK thread stacks và bộ nhớ native.
- Buffer TLS và buffer kernel.
- Java heap chứa queue entries, DTO, metadata.

Do vậy, quota ứng dụng là **một thành phần** của ngân sách memory. Kiểm tra tổng RSS/container limit vẫn bắt buộc; ngưỡng per-connection phải được chọn cùng admission limit toàn server.

## 3. Chọn những giới hạn cần có

Một server thực tế nên dùng **nhiều loại giới hạn kết hợp**, không chỉ một biến `MAX_BYTES`.

| Giới hạn | Ví dụ minh họa | Mục tiêu |
| --- | ---: | --- |
| Số Channel tối đa | Theo memory/FD capacity của host | Không mở vô hạn kết nối |
| Kích thước một frame | 4 KiB payload | Tránh request đơn lẻ quá lớn |
| Số job inflight mỗi Channel | 4 | Tránh một peer chiếm nhiều worker |
| Snapshot inflight mỗi Channel | 16 KiB | Tránh giữ tổng payload lớn |
| Tổng job inflight toàn server | 128 | Phân bổ công bằng giữa nhiều Channel |
| Tổng snapshot bytes toàn server | 1 MiB | Hard budget cho snapshot đã được ứng dụng reserve |
| Business executor threads | 4 | Không tạo thread theo connection |
| Business executor queue | 64 | Giới hạn công việc đang chờ |
| Pending response bytes mỗi Channel | 64 KiB | Không phát outbound vô hạn |
| Write buffer watermarks | Low 8 KiB / high 32 KiB | Hỗ trợ `isWritable()` và inbound pause |
| Deadline cho request | Tùy SLA, ví dụ 2 giây | Không giữ slot vô hạn |
| Max malformed/overload violations | Theo policy | Chặn peer lặp lại yêu cầu không hợp lệ |

**Các giá trị trong bảng chỉ là ví dụ**, không phải khuyến nghị chung. Một hệ thống game real-time có thể cần giới hạn khác hệ thống upload file hoặc RPC. Đo distribution của payload, concurrency, latency và throughput trước khi chọn ngưỡng production.

### 3.1. Giới hạn số job và giới hạn byte không thay thế nhau

Nếu chỉ giới hạn **số job**, 4 job mỗi job 10 MiB vẫn giữ 40 MiB/connection. Nếu chỉ giới hạn **byte**, 100.000 request rỗng hoặc rất nhỏ vẫn có thể tạo hàng trăm nghìn task object và future.

Do đó, admission phải kiểm tra đồng thời:

```text
newJobCount      = currentJobs + 1
newSnapshotBytes = currentBytes + incomingPayloadBytes

ALLOW nếu:
    newJobCount <= MAX_JOBS_PER_CHANNEL
và newSnapshotBytes <= MAX_BYTES_PER_CHANNEL
và globalJobCount + 1 <= MAX_GLOBAL_JOBS
và globalBytes + incomingBytes <= MAX_GLOBAL_BYTES
và executor có khả năng nhận công việc
```

Với concurrency, một phép “kiểm tra rồi tăng counter” ở nhiều thread có thể bị race. Các trường per-Channel nên được sở hữu bởi EventLoop tương ứng; các counter toàn server cần primitive đồng bộ hoặc một budget coordinator rõ ràng.

### 3.2. Dùng phép trừ để tránh overflow

Thay vì tính:

```java
if (usedBytes + incomingBytes > maxBytes) {
    reject();
}
```

với dữ liệu không tin cậy và kiểu integer, biểu thức cộng có thể overflow. Khi đã xác nhận `incomingBytes >= 0` và `0 <= usedBytes <= maxBytes`, dùng:

```java
if (incomingBytes > maxBytes - usedBytes) {
    reject();
}
```

Các counter cũng phải được kiểm tra không âm trong test và release **đúng một lần** khi một reservation được hoàn tất.

## 4. Thiết kế admission theo từng giai đoạn

Một đường nhận request nên có thứ tự:

```mermaid
flowchart TD
    A["Inbound bytes"] --> B{"Framing đúng, dưới max?"}
    B -->|"Không"| X["Reject/close theo protocol"]
    B -->|"Có"| C{"Channel còn slot job và byte?"}
    C -->|"Không"| R["BUSY / pause / close"]
    C -->|"Có"| D{"Global budget còn?"}
    D -->|"Không"| R
    D -->|"Có"| E["Reserve quota"]
    E --> F["Copy snapshot hoặc retain có owner"]
    F --> G{"Bounded executor accept?"}
    G -->|"Không"| H["Rollback reservation + reject"]
    G -->|"Có"| I["Worker xử lý"]
    I --> J["Completion trên EventLoop"]
    J --> K["Trả quota, kiểm tra Channel và write có giới hạn"]
```

Đây là admission **nhiều lớp**:

1. **Framing:** giới hạn ngay tại decoder, trước khi message quá lớn được chuyển đến handler.
2. **Per-Channel:** một kết nối không được dùng hết tài nguyên business.
3. **Global:** 10.000 kết nối cùng đạt giới hạn riêng cũng không làm tổng vượt ngân sách cho task snapshots.
4. **Executor:** kể cả quota còn, queue/worker pool vẫn có thể từ chối; phải rollback.
5. **Completion:** trả quota một lần, kể cả lỗi nghiệp vụ hoặc Channel đã đóng.

### 4.1. Đặt quota ở đâu trong pipeline?

Một pipeline TCP length-prefixed có thể là:

```text
NioSocketChannel
  ├─ Optional SslHandler
  ├─ LengthFieldBasedFrameDecoder(MAX_FRAME)
  ├─ Quota-aware inbound handler
  └─ Other application handlers (nếu có)
```

Decoder chỉ bảo vệ **một frame**. Handler sau decoder chịu trách nhiệm admission theo tổng inflight. Nếu cần hard limit cả cumulation ngay từ các byte chưa thành frame, cần thêm deadline/rate policy và có thể custom decoder có hạch toán riêng.

### 4.2. Reserve trước khi tạo snapshot

Nếu payload dài 4 KiB, hãy kiểm tra các ngân sách và reserve **trước khi gọi** `new byte[4096]` hoặc `ByteBuf.copy()`. Nếu copy thất bại, trả reservation. Nếu executor reject, trả reservation. Nếu worker được nhận, owner của reservation chuyển cho đường completion/cancellation được định nghĩa rõ.

Không dùng quy tắc “tạo tất cả công việc trước, kiểm tra queue sau” vì spike có thể xảy ra ngay giữa hai bước đó.

## 5. Reference counting và ownership của công việc đang chờ

Với Netty, inbound `ByteBuf` thường có `refCnt()`. Nếu handler nhận frame rồi đưa nó sang worker thread, cần hiểu lifetime:

- `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau `channelRead0()`.
- Đưa trực tiếp `ByteBuf` vào lambda async mà không `retain()` hoặc copy sẽ tạo nguy cơ **use-after-release**.
- `retain()` giữ backing memory sống, nhưng không cô lập dữ liệu khỏi thread khác sửa.
- `copy()` hoặc snapshot `byte[]` độc lập về byte storage, giảm rủi ro race nhưng tăng allocation.
- `retainedSlice()` có thể pin backing allocation lớn chỉ để giữ một payload nhỏ.

### 5.1. Lựa chọn cho ví dụ chính: snapshot có giới hạn

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {
    int n = frame.readableBytes();

    // Đã kiểm tra quota trước khi làm việc này.
    byte[] snapshot = new byte[n];
    frame.getBytes(frame.readerIndex(), snapshot);

    // Sau callback, base class có thể release frame.
    // Worker chỉ dùng snapshot, không dùng frame.
    submitBounded(snapshot);
}
```

Đây là đoạn trích giải thích ownership, không phải handler đầy đủ; `submitBounded` phải kiểm tra reject và cleanup. Không giữ `frame` trong callback của executor. Nếu muốn zero-copy, phải thiết kế quyền sở hữu reference cho mọi nhánh success, reject, cancel, timeout và close.

### 5.2. Hạch toán đúng vòng đời snapshot

Một snapshot có thể ở một trong các trạng thái:

| Trạng thái | Memory vẫn được giữ? | Ai trả quota? |
| --- | --- | --- |
| Đã reserve, chưa tạo snapshot | Chỉ giữ reservation logic | Đường tạo snapshot nếu thất bại |
| Đã tạo snapshot, chưa submit | Có | Đường submit nếu reject |
| Đã vào executor queue | Có | Task/cancellation owner |
| Task đang chạy | Có | Completion owner sau khi task không còn dùng |
| Đã hoàn thành, callback trên EventLoop còn chờ | Có thể còn kết quả/state | Completion callback hoặc fallback khi EventLoop shutdown |
| Channel đã đóng, task vẫn chạy | Có đến khi worker xong | Không release sớm tại `channelInactive` |
| Đã release quota và không còn reference | Không còn application-owned snapshot hợp lệ | Không được release lần hai |

**Đóng Channel không tự hủy một Runnable đã được worker pool nhận.** Nếu muốn cancel tasks, ứng dụng phải quản lý cả task chưa chạy lẫn task đã chạy; không được release buffer trong lúc task đang dùng.

### 5.3. Quota release và memory thực tế

Với snapshot `byte[]`, trả quota chỉ có nghĩa ứng dụng không còn coi mảng là công việc đang xử lý. Java heap được thu hồi tùy GC, không nhất thiết giảm ngay. Với pooled `ByteBuf`, `release()` trả reference về allocator nhưng chunk có thể được cache để tái dùng. Đừng xem counter bằng 0 là bằng chứng RSS đã về 0.

## 6. EventLoop là chủ sở hữu trạng thái theo Channel

Một `Channel` của Netty được gắn với một `EventLoop`; những callback I/O và task được dispatch qua executor của Channel thường được tuần tự hóa trên EventLoop đó.

Có thể đặt trạng thái sau trong một handler **tạo riêng cho mỗi Channel**:

```java
private int inflightJobs;
private long inflightBytes;
private long pendingResponseBytes;
private boolean closing;
private int rejections;
```

Nếu mọi read callback, completion callback và writability callback cập nhật các biến trên cùng `ctx.executor()`, không cần dùng `synchronized` cho các biến đó trong ví dụ.

**Không chia sẻ cùng một handler có mutable per-Channel fields giữa nhiều Channel** trừ khi dùng `Channel.attr(...)` hoặc cơ chế state riêng. Không đánh dấu `@Sharable` cho handler có counter từng kết nối. Các global counters ngược lại cần synchronization vì nhiều EventLoop cùng sử dụng.

### 6.1. Completion từ worker phải quay về EventLoop

Sai:

```java
businessPool.execute(() -> {
    inflightJobs--;                  // Race: worker sửa state Channel.
    ctx.channel().config().setAutoRead(true);
});
```

Hợp đồng đơn giản hơn:

```java
businessPool.execute(() -> {
    String result = doBusinessWork(snapshot);

    ctx.executor().execute(() -> {
        inflightJobs--;
        inflightBytes -= snapshot.length;
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(result);
        }
        refreshReadState(ctx);
    });
});
```

Đoạn thứ hai là skeleton, chưa xử lý error, reject hoặc EventLoop đã shutdown; ví dụ đầy đủ ở phần 10 có các nhánh đó.

## 7. Bounded executor: giới hạn cả threads và queue

Chuyển blocking database/file/remote call khỏi EventLoop là đúng, nhưng **offload không đồng nghĩa tạo task vô hạn**.

Không nên dùng:

```java
ExecutorService pool = Executors.newCachedThreadPool();
```

cho business work không kiểm soát, vì số thread có thể tăng quá mức. Tương tự, `Executors.newFixedThreadPool(n)` có queue không giới hạn theo implementation JDK phổ biến, nên chỉ giới hạn số thread chưa đủ bảo vệ memory.

Một pool hữu hạn:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(64),
    new ThreadPoolExecutor.AbortPolicy()
);
```

- Tối đa 4 task đang chạy đồng thời trên 4 threads của pool.
- Queue nhận thêm tối đa 64 task chờ.
- Khi cả worker và queue đều đầy, `execute` ném `RejectedExecutionException`.
- Caller phải rollback mọi reservation đã tạo trước khi submit.
- Không dùng `CallerRunsPolicy` từ EventLoop cho công việc có thể blocking: policy này có thể khiến business task chạy ngay trên chính EventLoop, gây latency cho mọi Channel chia sẻ thread.

### 7.1. Executor queue phải đi cùng byte budget

64 job trong queue mỗi job 1 KiB khác rất xa 64 job mỗi job 10 MiB. Vì vậy global budget phải đếm **bytes** ngoài giới hạn queue slots.

Ngoài ra cần đo queue age và task duration. Một queue 64 task có thể vẫn gây độ trễ quá SLA nếu mỗi task chạy 2 giây. Khi thời gian chờ vượt deadline, việc retry/cancel phải nhất quán với idempotency của operation.

### 7.2. CPU-bound và blocking I/O

Với công việc CPU-bound, số worker phù hợp thường được benchmark theo CPU cores, per-task cost và contention. Với blocking I/O, cần hạn mức concurrency theo dependency (connection pool, QPS, timeout), không tăng threads tùy ý để che latency downstream.

Netty EventLoop chỉ nên làm framing, validation nhẹ, admission và gửi response bất đồng bộ; không chờ `Future.get()`, `Thread.sleep()`, JDBC blocking, disk I/O blocking hoặc remote SDK đồng bộ trong `channelRead0()`.

## 8. Outbound backpressure và giới hạn response

Inbound quota chưa bảo vệ khi peer **đọc chậm**. Netty có outbound write buffer và `Channel.isWritable()`; khi kích thước pending outbound vượt high watermark, Channel có thể trở nên unwritable cho đến khi lượng dữ liệu giảm xuống low watermark.

Ví dụ cấu hình:

```java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(
        8 * 1024, 32 * 1024
    )
)
```

**Watermark không phải hard cap.** Ứng dụng vẫn có thể gọi `writeAndFlush` tiếp tục khi Channel đang unwritable, làm pending bytes tăng hơn nữa. Vì vậy cần:

1. Kiểm tra `isWritable()` trước khi tạo thêm response lớn.
2. Đặt **pending outbound byte budget** theo Channel.
3. Tạm dừng producer/inbound đọc khi outbound bị áp lực.
4. Trả outbound budget khi write Future hoàn tất.
5. Đặt deadline và chính sách đóng cho peer đọc quá chậm.

### 8.1. Tự hạch toán số byte đã gửi nhưng Future chưa xong

```java
int responseBytes = 4 + body.length; // Header length + payload.
pendingResponseBytes += responseBytes;

ctx.writeAndFlush(encodedFrame)
    .addListener(future -> {
        pendingResponseBytes -= responseBytes;
        if (!future.isSuccess()) {
            ctx.close();
        }
        refreshReadState(ctx);
    });
```

Trong đó `encodedFrame` là `ByteBuf` đã chứa frame; sau `writeAndFlush`, ownership được bàn giao cho outbound pipeline, không `release()` lại ở caller. Số byte trong budget là **application estimate** cho message do handler này ghi, không phải số byte mà Netty/OS thực sự đã dành hoặc đã gửi cho peer.

### 8.2. Vì sao không dùng isWritable làm quota duy nhất?

`isWritable()` phản ánh điều kiện write-buffer/writability của Channel. Nó không đo:

- ByteBuf đang chờ trong business executor.
- Decoder cumulation.
- Memory của TLS.
- Dữ liệu trong queue của service khác.
- Số request đang chạy.
- Pooled memory đang cached.

Ngay cả outbound, hãy nhớ watermark báo áp lực và giúp điều tiết, **không ngăn được** mọi call write vượt ngân sách nếu ứng dụng không tự kiểm tra.

## 9. AutoRead, pause/resume và vấn đề fairness

`channel.config().setAutoRead(false)` là một cách giảm số đợt đọc tự động mới khi connection đang quá tải. Khi capacity trở lại, có thể `setAutoRead(true)` để tiếp tục.

```mermaid
stateDiagram-v2
    [*] --> READING
    READING --> PAUSED: inflight full / outbound unwritable
    PAUSED --> READING: completion + capacity restored
    READING --> CLOSING: fatal error / abuse threshold
    PAUSED --> CLOSING: timeout / transport failure
    CLOSING --> CLOSED: Channel close
    CLOSED --> [*]
```

### 9.1. AutoRead không xóa dữ liệu đã đến

Đặt `autoRead=false` không:

- Thu hồi những byte TCP đã nằm trong kernel socket receive buffer.
- Loại bỏ inbound messages đã được decoder phát trong batch hiện tại.
- Ngăn peer gửi tiếp ở ngay thời điểm đó.
- Giải phóng snapshot và task đang nằm trong executor.
- Thay thế protocol frame limit.

Khi nhiều frame đã có sẵn trong một lần read, callback xử lý có thể tiếp tục nhận thêm frame ngay cả sau khi bạn tắt auto-read. Vì vậy **mọi frame** vẫn phải qua admission và reject/close policy.

### 9.2. Nhiều lý do pause phải có owner chung

Nếu handler A pause do business quota và handler B pause do outbound pressure, handler A không được bật autoRead lại chỉ vì business slot đã trống khi Channel vẫn unwritable.

Một state function nên phối hợp tất cả lý do:

```java
boolean allowRead =
    !closing
    && inflightJobs < maxJobs
    && inflightBytes < maxInflightBytes
    && pendingResponseBytes < lowOutboundThreshold
    && ctx.channel().isWritable();

ctx.channel().config().setAutoRead(allowRead);
```

Code chỉ minh họa khi **một handler duy nhất** quản lý autoRead. Production có nhiều quota/decoder cần một flow-control coordinator rõ ràng; không để nhiều handler bật/tắt autoRead độc lập mà không chia sẻ trạng thái.

### 9.3. Tránh starvation

Nếu một Channel gửi nhiều request nhỏ và server luôn ưu tiên nó, những Channel khác có thể không được xử lý công bằng. Per-Channel max jobs và bytes giúp hạn chế độc quyền, nhưng global scheduling còn cần:

- Quota theo client/account/tenant.
- Rate limiter và admission priority có kiểm soát.
- Deadline và giới hạn thời gian giữ slot.
- Fair queue hoặc weighted scheduling nếu workload yêu cầu.
- Metrics để phát hiện một nhóm nhỏ Channel dùng phần lớn capacity.

## 10. Ví dụ hoàn chỉnh: TCP server có per-connection quota

Ví dụ Netty 4.1 dưới đây triển khai protocol:

```text
Request:
[4-byte length big-endian][1..4096 byte payload]

Response:
[4-byte length big-endian][ASCII status payload]

Ví dụ response:
OK bytes=5 checksum=532\n
ERR EMPTY\n
ERR BUSY\n
```

**Chính sách minh họa:**

- Mỗi inbound frame tối đa 4096 byte payload.
- Mỗi kết nối có tối đa 4 job và 16 KiB snapshot inflight.
- Toàn server có tối đa 128 job và tổng 1 MiB snapshot inflight.
- Business executor có 4 worker và queue 64 job.
- Outbound do handler tạo có ngân sách pending 64 KiB mỗi Channel.
- Nếu tạm quá tải, trả `ERR BUSY`; sau ba lần reject trong một phiên, đóng sau khi gửi lỗi cuối.
- Nếu outbound không còn writable hoặc response budget không đủ, đóng thay vì xếp thêm response.
- Dữ liệu chuyển sang worker là `byte[]` copy **sau khi reserve thành công**.
- Mỗi child Channel có **một instance handler riêng**, không dùng `@Sharable`.
- Business task ví dụ chỉ tính checksum để không cần JDBC/file/network; ở production hãy thay bằng service có timeout, bounded concurrency và cancellation policy tương ứng.

### 10.1. Code Java Netty 4.x

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class BudgetedTcpServer {
    private static final int MAX_PAYLOAD = 4 * 1024;
    private static final int HEADER_BYTES = 4;
    private static final int MAX_FRAME = HEADER_BYTES + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        ThreadPoolExecutor business = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(64),
            new ThreadPoolExecutor.AbortPolicy()
        );

        GlobalReservations global =
            new GlobalReservations(128, 1024L * 1024);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        8 * 1024, 32 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME,
                                    0, HEADER_BYTES, 0, HEADER_BYTES,
                                    true))
                            .addLast("quota",
                                new ConnectionQuotaHandler(
                                    business, global));
                    }
                })
                .bind("127.0.0.1", 9103)
                .sync()  // Chỉ chờ ở main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9103");
            server.closeFuture().sync();
        } finally {
            // Chờ việc đã nhận hoàn tất trước khi tắt EventLoop.
            // Production cần deadline và chính sách drain rõ ràng.
            business.shutdown();
            if (!business.awaitTermination(
                    30, TimeUnit.SECONDS)) {
                System.err.println(
                    "Business tasks still running during shutdown");
            }
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Thread-safe global quota cho nhiều EventLoop.
    static final class GlobalReservations {
        private final int maxJobs;
        private final long maxBytes;
        private final AtomicInteger jobs = new AtomicInteger();
        private final AtomicLong bytes = new AtomicLong();

        GlobalReservations(int maxJobs, long maxBytes) {
            this.maxJobs = maxJobs;
            this.maxBytes = maxBytes;
        }

        boolean tryReserve(int n) {
            if (n < 0 || n > maxBytes) {
                return false;
            }

            // Đếm số job trước để tránh vô hạn tác vụ nhỏ.
            for (;;) {
                int current = jobs.get();
                if (current >= maxJobs) {
                    return false;
                }
                if (jobs.compareAndSet(current, current + 1)) {
                    break;
                }
            }

            for (;;) {
                long current = bytes.get();
                if (n > maxBytes - current) {
                    jobs.decrementAndGet(); // Rollback job slot.
                    return false;
                }
                if (bytes.compareAndSet(current, current + n)) {
                    return true;
                }
            }
        }

        void release(int n) {
            bytes.addAndGet(-n);
            jobs.decrementAndGet();
        }

        int activeJobs() {
            return jobs.get();
        }

        long activeBytes() {
            return bytes.get();
        }
    }

    // Một instance RIÊNG cho mỗi TCP child Channel.
    static final class ConnectionQuotaHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_JOBS_PER_CHANNEL = 4;
        private static final long MAX_JOB_BYTES = 16L * 1024;
        private static final long MAX_PENDING_OUT = 64L * 1024;
        private static final int MAX_REJECTIONS = 3;

        private final ThreadPoolExecutor business;
        private final GlobalReservations global;

        // Chỉ đọc/ghi trên EventLoop của Channel này.
        private int inflightJobs;
        private long inflightBytes;
        private long pendingOutBytes;
        private int rejections;
        private boolean closing;

        ConnectionQuotaHandler(
                ThreadPoolExecutor business,
                GlobalReservations global) {
            this.business = business;
            this.global = global;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (closing || !ctx.channel().isActive()) {
                return; // Base handler tự release inbound frame.
            }

            int n = frame.readableBytes();
            if (n == 0) {
                send(ctx, "ERR EMPTY\n", false);
                return;
            }

            if (inflightJobs >= MAX_JOBS_PER_CHANNEL
                    || n > MAX_JOB_BYTES - inflightBytes) {
                rejectBusy(ctx);
                refreshRead(ctx);
                return;
            }

            if (!global.tryReserve(n)) {
                rejectBusy(ctx);
                refreshRead(ctx);
                return;
            }

            // Chỉ cấp phát snapshot SAU KHI global reserve.
            byte[] snapshot;
            try {
                snapshot = new byte[n];
                frame.getBytes(frame.readerIndex(), snapshot);
            } catch (RuntimeException invalidRead) {
                global.release(n);
                throw invalidRead;
            }

            inflightJobs++;
            inflightBytes += n;

            try {
                // Tác vụ được chấp nhận thì worker/completion
                // sở hữu trách nhiệm trả reservation.
                business.execute(
                    () -> runBusiness(ctx, snapshot, n)
                );
            } catch (RejectedExecutionException fullQueue) {
                // Pool chưa nhận task: rollback ngay.
                inflightJobs--;
                inflightBytes -= n;
                global.release(n);
                rejectBusy(ctx);
            }

            refreshRead(ctx);
            // Base class auto-release frame khi callback kết thúc.
        }

        private void runBusiness(
                ChannelHandlerContext ctx,
                byte[] snapshot,
                int reservedBytes) {
            String result;
            try {
                // Thay bằng nghiệp vụ có timeout/giới hạn thật.
                int checksum = 0;
                for (byte b : snapshot) {
                    checksum = (checksum + (b & 0xff)) & 0xffff;
                }
                result = "OK bytes=" + snapshot.length
                    + " checksum=" + checksum + "\n";
            } catch (RuntimeException failure) {
                // Không trả exception nội bộ cho client.
                result = "ERR INTERNAL\n";
            }

            final String response = result;
            try {
                // Serialization về EventLoop để cập nhật
                // counters per-Channel và quyết định write.
                ctx.executor().execute(
                    () -> complete(ctx, reservedBytes, response)
                );
            } catch (RejectedExecutionException stopping) {
                // EventLoop đã shutdown: không còn callback.
                // Global reservation vẫn phải được trả.
                global.release(reservedBytes);
            }
        }

        private void complete(
                ChannelHandlerContext ctx,
                int reservedBytes,
                String response) {
            try {
                if (!closing && ctx.channel().isActive()) {
                    send(ctx, response, false);
                }
            } finally {
                inflightJobs--;
                inflightBytes -= reservedBytes;
                global.release(reservedBytes);
                refreshRead(ctx);
            }
        }

        private void rejectBusy(ChannelHandlerContext ctx) {
            rejections++;
            boolean closeAfter =
                rejections >= MAX_REJECTIONS;
            send(ctx, "ERR BUSY\n", closeAfter);
        }

        private void send(
                ChannelHandlerContext ctx,
                String response,
                boolean closeAfterWrite) {
            if (!ctx.channel().isActive()) {
                return;
            }

            byte[] payload =
                response.getBytes(StandardCharsets.US_ASCII);
            int wireBytes = HEADER_BYTES + payload.length;

            // Không xếp thêm response khi peer đọc chậm.
            if (!ctx.channel().isWritable()
                    || wireBytes > MAX_PENDING_OUT - pendingOutBytes) {
                closing = true;
                ctx.close();
                return;
            }

            ByteBuf out = ctx.alloc().buffer(
                wireBytes, wireBytes);
            out.writeInt(payload.length);
            out.writeBytes(payload);

            pendingOutBytes += wireBytes;
            if (closeAfterWrite) {
                closing = true;
                ctx.channel().config().setAutoRead(false);
            }

            // Chuyển ownership out cho Netty outbound pipeline.
            ChannelFuture future = ctx.writeAndFlush(out);
            future.addListener(done -> {
                pendingOutBytes -= wireBytes;

                if (closeAfterWrite || !done.isSuccess()) {
                    closing = true;
                    ctx.close();
                } else {
                    refreshRead(ctx);
                }
            });
            refreshRead(ctx);
        }

        private void refreshRead(ChannelHandlerContext ctx) {
            if (!ctx.channel().isActive()) {
                return;
            }

            // Chỉ handler này điều phối autoRead trong demo.
            boolean allowed = !closing
                && inflightJobs < MAX_JOBS_PER_CHANNEL
                && inflightBytes < MAX_JOB_BYTES
                && pendingOutBytes < MAX_PENDING_OUT / 2
                && ctx.channel().isWritable();

            if (ctx.channel().config().isAutoRead() != allowed) {
                ctx.channel().config().setAutoRead(allowed);
            }
        }

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) {
            refreshRead(ctx);
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(
                ChannelHandlerContext ctx) {
            // Không nhận request/response mới.
            closing = true;
            // Task đã vào pool vẫn cần tự hoàn tất,
            // hoặc đi qua cancellation owner đã thiết kế.
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Một lỗi framing/transport có thể làm stream
            // không đáng tin; demo chọn đóng.
            System.err.println(
                "TCP connection error: "
                    + cause.getClass().getSimpleName());
            closing = true;
            ctx.close();
        }
    }
}
```

### 10.2. Đường xử lý một frame trong code

1. `LengthFieldBasedFrameDecoder` xác minh frame không vượt `MAX_FRAME`. Handler nhận `ByteBuf` chỉ chứa payload.
2. `channelRead0` kiểm tra dữ liệu rỗng, per-Channel job count và inflight bytes.
3. `GlobalReservations.tryReserve` dùng atomics để reserve cả số job và tổng byte. Nếu một điều kiện thất bại, rollback phần đã lấy.
4. Sau khi reserve, handler tạo snapshot `byte[]` rồi giao cho `ThreadPoolExecutor`.
5. Nếu pool reject, handler trừ counters per-Channel, trả global reservation và gửi `ERR BUSY` theo policy.
6. Worker tính checksum trên snapshot, không truy cập inbound `ByteBuf` đã được auto-release.
7. Worker dispatch một completion nhỏ về `ctx.executor()`. Nếu EventLoop đã dừng và không nhận task mới, worker trả global reservation ở nhánh fallback.
8. Completion giảm counters, trả reservation và chỉ gửi response khi Channel còn mở, chưa closing.
9. Khi outbound `writeAndFlush` hoàn tất, listener trả pending outbound byte budget; không release lại `out` đã bàn giao Netty.
10. Khi Channel đóng, task đã được nhận **không được giải phóng snapshot sớm** trong `channelInactive`. Nó hoàn tất/cleanup độc lập, nên không có use-after-release với inbound buffer.

Đối với snapshot `byte[]`, worker không cần gọi `ReferenceCountUtil.release`; mảng được Java GC thu hồi khi không còn reference. Với `ByteBuf` retained thay cho snapshot, phải có đường `release` đúng một lần cho mọi success, reject, cancel và shutdown.

### 10.3. Những giới hạn còn lại của bản demo

Bản demo dành cho việc học ownership và admission, **không phải cơ chế hard cap RSS hoàn chỉnh**:

- Decoder cumulation, allocator chunks, TLS, JVM và kernel socket buffers nằm ngoài counters `GlobalReservations`.
- Mọi byte payload được copy một lần; với payload lớn, cần so sánh streaming/retained buffer và áp ngân sách khác.
- Worker pool thực hiện checksum nhanh; nếu thay bằng blocking I/O không có deadline, các job có thể giữ reservation lâu.
- `refreshRead` giả định một handler sở hữu autoRead. Pipeline nhiều flow-control owners cần bộ điều phối chung.
- Lệnh gửi error khi outbound bị nghẽn chọn **đóng Channel**, vì gửi thêm response sẽ làm queue nặng hơn.
- Trong một batch inbound, decoder có thể đã phát thêm frame trước khi autoRead tắt; từng frame vẫn phải qua admission.
- `ThreadPoolExecutor.shutdown()` ở ví dụ cố đợi work đã nhận, nhưng production cần shutdown/drain/cancel theo deadline và cơ chế giám sát tác vụ không hợp tác.
- Nếu runtime gặp `OutOfMemoryError` hoặc fatal JVM error, cơ chế recovery phải do cấp vận hành quyết định; một quota cho snapshots không bảo vệ được mọi allocation.
- Code giả định các hoạt động Netty thành công theo hợp đồng bất đồng bộ thông thường. Với encoder/handler tùy biến, cần kiểm thử thêm synchronous failure và ownership đường lỗi.

## 11. Java client kiểm tra protocol

Client sau dùng JDK socket blocking **chỉ để minh họa wire format**, không chạy bên trong Netty EventLoop. Nó gửi length field big-endian và đọc response cùng định dạng.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class BudgetedTcpClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9103);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                 new DataInputStream(socket.getInputStream())) {

            socket.setSoTimeout(5000);

            for (String message : new String[]{
                    "hello", "world", "Netty"}) {
                byte[] body =
                    message.getBytes(StandardCharsets.US_ASCII);

                out.writeInt(body.length);
                out.write(body);
                out.flush();

                int n = in.readInt();
                if (n < 0 || n > 1024) {
                    throw new IllegalStateException(
                        "Invalid response length: " + n);
                }

                byte[] response = new byte[n];
                in.readFully(response);
                System.out.print(
                    new String(response, StandardCharsets.US_ASCII));
            }
        }
    }
}
```

Output ví dụ:

```text
OK bytes=5 checksum=532
OK bytes=5 checksum=552
OK bytes=5 checksum=532
```

Các số checksum là tổng các byte ASCII modulo 65536. Client kiểm tra response length trước khi allocate array. Vì client gửi một request rồi chờ response, nó thường **không chạm quota inflight**; để thử overload cần thêm client gửi nhiều frame liên tiếp mà không đợi, hoặc sử dụng `EmbeddedChannel` và executor bị từ chối.

### 11.1. Thử một peer gửi nhanh hoặc đọc chậm

Hai load pattern khác nhau cần được đo:

- **Sender nhanh:** Client gửi hàng trăm frame pipelined. Quan sát số job mỗi Channel không vượt 4, snapshot inflight không vượt 16 KiB, executor có reject hay không và inbound `autoRead` có pause.
- **Receiver chậm:** Client ngừng đọc response. Quan sát `isWritable`, pending response bytes, thời gian write Future và số Channel bị đóng theo timeout/policy.

Để tạo áp lực thật, cần nhiều kết nối và tốc độ phù hợp; với checksum cực nhanh và response nhỏ trong demo, có thể khó đạt watermark trong môi trường loopback. Không suy kết luận “quota không hoạt động” chỉ vì một bài test đơn lẻ không tạo được backlog.

## 12. Thời gian xử lý và deadline theo kết nối

Quota giới hạn **số lượng** công việc, nhưng một task có thể giữ slot rất lâu. Nếu mỗi Channel có 4 job bị treo, server vẫn có thể giữ hàng nghìn snapshot hợp lệ và không tiến triển.

Nên đặt:

- Deadline tổng cho từng request.
- Timeout riêng cho database/remote dependency.
- Giới hạn thời gian đứng trong executor queue.
- Connection idle/read timeout và giới hạn thời gian hoàn thành frame.
- Deadline drain khi shutdown.

### 12.1. Timeout không tự giải phóng memory

Một `Future.cancel(true)` có thể đặt interrupt flag, nhưng không bảo đảm blocking I/O tùy thư viện sẽ dừng ngay. Nếu task đang đọc `ByteBuf` được retain, release ngay ở timeout handler có thể tạo use-after-release. Vì vậy:

1. Tách trạng thái request đã timeout với trạng thái worker thật sự kết thúc.
2. Không gửi response thành công tới Channel sau khi deadline hết.
3. Giữ reservation/buffer đến khi consumer ngừng sử dụng và hoàn tất cleanup.
4. Nếu pending task bị loại khỏi queue trước khi chạy, có owner phải trả quota; `finally` bên trong Runnable **không chạy**.
5. Dùng request ID/idempotency khi retry có thể gây tác dụng phụ.

Bản demo không tự cancel task trong `channelInactive`, nên task đã nhận có thể chạy xong rồi trả quota dù connection đã đóng. Đây là trade-off đơn giản và có thể kiểm tra. Production nên có cancellation state machine nếu job nặng hoặc lâu.

### 12.2. Không đặt deadline chỉ bằng ReadTimeoutHandler

Một peer gửi vài byte đều đặn có thể tránh timeout “không có read activity” nhưng vẫn giữ một frame chưa hoàn chỉnh. Nếu protocol chấp nhận upload lớn, cần **deadline hoàn thành frame** hoặc minimum progress rate, không chỉ idle timeout. Chỉ khi framing và quota đều được kiểm soát, mới có thể ước lượng memory residency hợp lý.

## 13. Giới hạn toàn server và tenant fairness

Per-Channel quota chưa đủ khi attacker có thể mở nhiều kết nối.

Giả sử:

```text
MAX_JOBS_PER_CHANNEL = 4
MAX_JOB_BYTES_PER_CHANNEL = 16 KiB
ACTIVE_CHANNELS = 10.000

Worst-case per-Channel tổng:
10.000 × 16 KiB = 156,25 MiB
```

Nếu từng Channel được phép giữ outbound 64 KiB:

```text
10.000 × 64 KiB = 625 MiB
```

Và nếu có khoảng 4 KiB decoder cumulation/connection:

```text
10.000 × 4 KiB ≈ 39,1 MiB
```

Tổng ba khoản logic trong kịch bản đồng thời lên tới khoảng **820 MiB**, chưa tính allocator/heap/TLS/kernel. Trong demo, global budget 1 MiB giới hạn snapshot đang chạy, nên không phải toàn bộ 156 MiB snapshot có thể cùng xảy ra; nhưng nó **không giảm** các nguồn khác.

### 13.1. Hai cấp budget

Một hệ thống thực tế có thể dùng:

```text
Channel-level:
  maxFrameBytes
  maxJobsPerChannel
  maxInflightBytesPerChannel
  maxPendingOutboundBytesPerChannel

Server-level:
  maxConnections
  maxGlobalJobs
  maxGlobalInflightBytes
  maxExecutorQueueSize
  maxWorkerThreads
  maxGlobalOutboundBytes
  CPU / memory headroom
```

Bổ sung quota theo **account/tenant/IP** nếu một người dùng có thể mở nhiều Channel. Chỉ giới hạn per-Channel không ngăn một attacker dùng hàng nghìn kết nối để chiếm tổng quota.

### 13.2. Thiết kế quota toàn cục không tạo bottleneck

Một `AtomicLong` hoặc `AtomicInteger` phù hợp cho ví dụ nhỏ. Với traffic cực cao, CAS contention có thể tăng; có thể dùng sharded budgets, admission coordinator hoặc token allocation theo EventLoop. Nhưng trước khi tối ưu, phải chứng minh atomic counter là bottleneck bằng profiling và bảo toàn invariant không vượt quota.

Đừng chọn `LongAdder` cho thao tác check-then-reserve cần **giới hạn cứng**, vì nó tối ưu cho thống kê chứ không tạo reservation nguyên tử theo điều kiện.

## 14. Tài nguyên khi kết nối đóng

Đóng socket không đồng nghĩa mọi thứ trong ứng dụng tự biến mất. Có thể còn:

- Task đã submit nhưng chưa chạy.
- Task đang chạy trên business executor.
- ByteBuf retained dùng bởi async task.
- Timer và scheduled retry.
- Outbound response đang chờ write.
- Session map, pending request futures và callbacks.
- Các reservation toàn server.

Một quy trình cleanup:

```mermaid
flowchart TD
    CLOSE["Channel inactive / close requested"] --> STOP["Stop admission"]
    STOP --> TIMERS["Cancel timers / mark requests cancelled"]
    TIMERS --> TASKS["Accepted business tasks finish or cancel safely"]
    TASKS --> RELEASE["Owner releases snapshots/ByteBuf and quotas"]
    RELEASE --> LATE["Drop late response, never write closed Channel"]
    LATE --> METRIC["Assert active jobs/bytes converge toward zero"]
```

### 14.1. Release đúng một lần, không release sớm

Nếu worker đang dùng `snapshot` là `byte[]`, không có `refCnt`, nhưng quota vẫn chỉ được trả khi ownership hoàn tất. Nếu worker giữ `retainedDuplicate()`, cần release đúng một lần sau consumer ngừng dùng. Nếu worker bị cancel trước khi thực sự chạy, phải có đường cleanup riêng.

**Không đặt `global.release(n)` vô điều kiện trong cả `channelInactive` và completion callback**, vì có thể trừ cùng reservation hai lần. Hãy chỉ định một owner duy nhất hoặc dùng state machine idempotent có kiểm thử race.

### 14.2. Close-after-flush cho lỗi giao thức

Với một response lỗi cuối, có thể:

```java
ctx.writeAndFlush(errorFrame)
    .addListener(ChannelFutureListener.CLOSE);
```

Ví dụ main chọn đóng ngay nếu outbound đã unwritable, thay vì cố đưa thêm error frame vào queue. Nếu framing hoặc TLS đã hỏng, cũng cần cân nhắc không gửi application response để tránh làm tình hình tệ hơn.

### 14.3. Shutdown server

Shutdown có thứ tự tốt là dừng nhận connection mới, đánh dấu draining, từ chối admission mới, chờ accepted work trong deadline, đóng Channel còn lại và tắt EventLoop/workers. Nếu buộc phải stop đột ngột, phải có cleanup path cho tasks chưa chạy và resources đang được giữ. Bản demo shutdown pool với `shutdown()` để các task đã accept có cơ hội chạy, thay vì `shutdownNow()` xóa queue khi chưa có owner trả quota.

## 15. Đo lường và kiểm tra invariant

Cần metrics của **ứng dụng**, không chỉ metrics JVM:

| Metric | Tác dụng |
| --- | --- |
| Active Channels | Phát hiện connection growth/leak |
| Inflight jobs per Channel (histogram) | Kiểm tra fairness và job cap |
| Inflight bytes per Channel | Đo payload snapshots còn được giữ |
| Global active jobs/bytes | Kiểm tra tổng admission budget |
| Executor active threads / queue depth | Xác định worker bottleneck |
| Executor rejected count | Đo quá tải và policy |
| Pending outbound bytes | Phát hiện peer đọc chậm |
| Channel writability / pause duration | Đo thời gian bị backpressure |
| Frame too large / malformed count | Phân biệt traffic lỗi và abuse |
| Request queue wait / execution latency | Xác định tail latency và deadline |
| Late completions after close | Phát hiện timeout và cleanup logic |
| Direct/heap allocator memory | Đánh giá memory pressure thật |
| JVM RSS / native memory / GC | Quan sát footprint toàn tiến trình |

Các invariant quan trọng:

```text
0 <= inflightJobs <= MAX_JOBS_PER_CHANNEL
0 <= inflightBytes <= MAX_JOB_BYTES_PER_CHANNEL
0 <= globalJobs <= MAX_GLOBAL_JOBS
0 <= globalBytes <= MAX_GLOBAL_BYTES
0 <= pendingOutBytes <= MAX_PENDING_OUT (của handler demo)

Sau khi không còn Channel/task và đã drain:
  globalJobs == 0
  globalBytes == 0
```

Những invariant này áp dụng cho counters mà code chủ động quản lý. Không khẳng định `globalBytes == 0` nghĩa là direct memory hoặc RSS bằng 0.

### 15.1. Tránh telemetry có cardinality cao

Không dùng mỗi Channel ID, request ID hoặc user ID làm label time-series metrics. Nên lưu aggregates/histogram theo service/operation/tenant class. Khi debug sự cố cụ thể, dùng structured log với correlation ID đã được kiểm soát và không ghi raw payload nhạy cảm.

## 16. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` phù hợp kiểm thử handler admission, rejection và ownership mà không mở socket thật. Nó không tái hiện chính xác kernel receive buffer, TCP congestion, TLS latency hoặc direct memory fragmentation trên host.

### 16.1. Test executor từ chối công việc

Một cách tạo nhánh reject **deterministic** là dùng `ThreadPoolExecutor` đã shutdown: `execute` sẽ ném `RejectedExecutionException`. Test dưới đây dùng các nested class từ `BudgetedTcpServer`; đặt cùng package hoặc chỉnh visibility cho test.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BudgetedTcpEmbeddedTest {
    public static void main(String[] args) {
        ThreadPoolExecutor rejectedPool = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1));
        rejectedPool.shutdown(); // Bất kỳ submit mới đều bị reject.

        BudgetedTcpServer.GlobalReservations global =
            new BudgetedTcpServer.GlobalReservations(
                8, 1024 * 1024);

        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 4096, 0, 4, 0, 4, true),
            new BudgetedTcpServer.ConnectionQuotaHandler(
                rejectedPool, global)
        );

        try {
            ByteBuf input = Unpooled.buffer(9);
            input.writeInt(5);
            input.writeBytes(
                "hello".getBytes(StandardCharsets.US_ASCII));

            ch.writeInbound(input);
            ch.runPendingTasks();

            ByteBuf output = ch.readOutbound();
            if (output == null) {
                throw new AssertionError("Missing BUSY response");
            }

            try {
                int length = output.readInt();
                String body = output.toString(
                    StandardCharsets.US_ASCII);
                if (length != body.length()
                        || !"ERR BUSY\n".equals(body)) {
                    throw new AssertionError(
                        "Unexpected response: " + body);
                }
            } finally {
                output.release();
            }

            if (global.activeJobs() != 0
                    || global.activeBytes() != 0) {
                throw new AssertionError(
                    "Reservation leak after executor reject");
            }
            if (!ch.isActive()) {
                throw new AssertionError(
                    "First BUSY rejection must keep Channel open");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Vì sao test này quan trọng?** Đường code reserve quota rồi tạo snapshot nhưng pool reject. Nếu quên rollback, dù request chưa được xử lý, counters sẽ tăng vĩnh viễn làm Channel hoặc server báo quá tải giả. Test cũng giải phóng outbound `ByteBuf` sau khi lấy bằng `readOutbound()`.

### 16.2. Test per-Channel limit

Để test khi đã có 4 job inflight, cần một business executor được kiểm soát để giữ task chưa hoàn tất. Với implementation production, nên inject một `Executor` hoặc scheduler fake có thể chạy task thủ công. Không dựa vào `Thread.sleep` ngẫu nhiên vì test dễ flaky.

Test cần chứng minh:

1. Khi 4 job đang giữ slot, request thứ năm không được submit.
2. Inflight bytes không vượt `16 KiB`.
3. Global budget không tăng do request bị từ chối.
4. Sau một completion, slot được trả và Channel có thể nhận request mới.
5. Nếu Channel đóng trước completion, task vẫn trả quota và không write response.

### 16.3. Test tổng byte

Cấp global budget nhỏ và tạo nhiều `EmbeddedChannel` dùng chung `GlobalReservations`. Tạo các frame mỗi frame gần max rồi giữ task đang chờ, xác nhận một Channel mới không được vượt tổng budget dù bản thân nó còn local quota.

Thử cả hai đường:

- Không đủ global bytes.
- Đủ global bytes nhưng hết global job slots.

Hai trường hợp phải từ chối và không tạo reservation âm hoặc vượt giới hạn.

### 16.4. Test inbound framing và ByteBuf lifecycle

Một bộ test nên kiểm tra:

| Test | Điều cần assert |
| --- | --- |
| Header length chưa đủ | Decoder không phát frame sớm |
| Body chưa đủ | Decoder giữ cumulation trong giới hạn |
| Frame vượt max | `TooLongFrameException` và close policy |
| Frame hợp lệ | Business handler nhận đúng payload |
| Inbound auto-release | Không giữ `ByteBuf` sau callback |
| Business snapshot | Worker không đọc buffer đã release |
| Executor reject | Cả local/global reservation được rollback |
| Worker completion | Quota trả đúng một lần |
| Close trước completion | Late result bị bỏ, global quota trở về 0 |
| Outbound full/unwritable | Không queue response vô hạn |
| autoRead paused | Không nhận đợt read mới cho đến khi resume |
| Nhiều Channel | Quota riêng độc lập, global quota dùng chung |
| Scheduler shutdown | Completion không làm leak global reservation |
| Double completion/cancel | Không trả quota hai lần |

Đối với `EmbeddedChannel`, sau mỗi case nên gọi `finishAndReleaseAll()`, và release riêng mọi outbound/inbound `ByteBuf` đã được test lấy ra. Không dùng một pass leak detector làm bằng chứng duy nhất rằng tất cả ownership paths đều đúng.

### 16.5. Integration test và tải thật

Sau unit test, chạy integration test trên loopback với nhiều client:

- Một client gửi frame lớn đúng giới hạn; một client gửi oversized header.
- Một client gửi thật chậm và không hoàn thành frame.
- Nhiều client pipelining request liên tục.
- Một số client không đọc responses.
- Ngắt kết nối khi task đang chạy.
- Simulate dependency latency tăng đột biến.
- Shutdown trong lúc queue có request.
- Bật TLS và lặp lại để đo TLS-specific memory.

Đo p95/p99 latency, worker queue age, RSS/direct memory, rejections, active Channel và thời gian pause. Thử nghiệm nên có giới hạn tài nguyên thực tế, không dùng host production để tạo memory exhaustion.

## 17. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ giới hạn frame size | Nhiều frame/task vẫn tích tụ | Thêm inflight bytes/jobs theo Channel và global |
| Chỉ giới hạn số task | Một vài task giữ payload cực lớn | Kết hợp per-job và aggregate byte quota |
| Chỉ giới hạn byte | Rất nhiều request nhỏ/rỗng chiếm queue | Thêm job count |
| Executor dùng queue vô hạn | OOM và latency khó đoán | Dùng bounded queue + reject policy |
| `CallerRunsPolicy` chạy blocking task trên EventLoop | Toàn bộ Channel trên EventLoop chậm | Dùng AbortPolicy/rejection control |
| Copy payload trước khi reserve | Memory spike trước admission | Reserve trước allocation |
| Retain ByteBuf rồi quên release khi cancel | Direct memory retention/leak | Owner rõ và cleanup mọi trạng thái |
| Release ByteBuf tại channelInactive khi worker còn dùng | Use-after-release | Chờ consumer hoàn tất hoặc snapshot |
| Counter global không atomic | Hai Channel cùng vượt quota | Dùng CAS/reservation đồng bộ |
| Dùng `LongAdder.sum()` như reservation hard-limit | Race vượt giới hạn | CAS/atomic permit acquisition |
| Trừ quota ở cả close và completion | Counters âm, admit sai | Một completion owner hoặc state machine idempotent |
| Không rollback khi pool reject | Capacity bị giữ dù không có task | Rollback local + global |
| Gọi `sync()` trong handler để chờ worker | Block EventLoop | Callback/Future bất đồng bộ |
| Chỉ kiểm tra `isWritable()` | Inbound/task memory vẫn tăng | Giới hạn từng tầng |
| Xem watermark là hard cap | Vẫn có thể write quá nhiều | Pending response budget và producer control |
| Pause autoRead ở nhiều handler độc lập | Resume sai lúc, leak pressure | Flow-control owner duy nhất |
| Không giới hạn connection count | Nhiều Channel rỗng vẫn tốn memory/FD | Server-level admission |
| Chỉ dùng idle timeout | Slow sender giữ frame bằng dữ liệu nhỏ giọt | Deadline tổng/rate floor |
| Chỉ test success | Không thấy leak khi reject/cancel/shutdown | Test fault paths và invariants |
| Đọc pool metric như direct memory “đang dùng” tuyệt đối | Chẩn đoán fragmentation sai | Kết hợp allocator, application và OS metrics |

## 18. Bài tập thực hành

**Bài 1 — Thiết kế ngân sách.** Với 20.000 Channel, mỗi Channel có 8 KiB decoder cumulation, 32 KiB inflight business snapshots và 64 KiB pending outbound, tính worst-case memory logic. Thêm headroom cho TLS, allocator, JVM và kernel.

**Bài 2 — Job limit.** Viết per-Channel counter tối đa 4 request chưa hoàn tất. Khi job thứ năm đến, trả BUSY hoặc pause theo policy. Đảm bảo job count không âm.

**Bài 3 — Byte limit.** Giữ tối đa 16 KiB snapshot trên mỗi Channel. Gửi lần lượt bốn frame 4 KiB và một frame 1 KiB trong khi các task chưa hoàn tất. Kiểm tra frame nào được nhận, frame nào bị từ chối.

**Bài 4 — Global quota.** Dùng `AtomicLong` với CAS để reserve/release tổng snapshot bytes. Tạo nhiều EventLoop/Channel giả lập và kiểm tra tổng không vượt cap.

**Bài 5 — Executor rejection.** Thay pool bằng executor có queue 1 và worker cố ý giữ lâu. Xác nhận `RejectedExecutionException` không làm giữ slot hoặc byte reservation.

**Bài 6 — Copy so với retain.** Thay snapshot `byte[]` bằng `retainedDuplicate()`. Lập bảng ownership cho success, reject, Channel close, timeout và shutdown. Khi nào việc zero-copy khiến direct memory giữ lâu hơn?

**Bài 7 — Outbound backpressure.** Tạo client không đọc response. Ghi lại `isWritable()`, pendingOutboundBytes, thời gian write Future và việc autoRead pause/resume.

**Bài 8 — Inbound backpressure.** Cho một handler pause do job quota và một handler pause do outbound pressure. Thiết kế coordinator để chỉ resume khi **cả hai** điều kiện đã được giải quyết.

**Bài 9 — Slow sender.** Client gửi 4-byte header khai báo 4096 byte, sau đó mỗi giây gửi thêm một byte. Bổ sung frame deadline để kết nối không giữ cumulation mãi.

**Bài 10 — Channel close giữa chừng.** Đóng Channel ngay sau khi executor nhận task. Xác nhận không có late response và global reservation trả về 0 sau task hoàn tất.

**Bài 11 — Fairness nhiều tenant.** Một tenant có 1.000 Channel, tenant khác có 10. Thiết kế quota per-tenant ngoài quota per-Channel để tránh độc quyền global worker pool.

**Bài 12 — Shutdown.** Thử gọi shutdown khi worker pool còn 64 queued tasks. Trình bày vì sao `shutdownNow()` làm mất Runnable chưa chạy có thể khiến các reservation không được trả nếu ứng dụng không có cancellation owner.

**Bài 13 — Fault injection.** Làm cho worker ném exception; làm EventLoop reject completion khi shutdown; kiểm tra counters không âm và bytes không bị leak.

**Bài 14 — Metrics.** Xây dashboard đơn giản gồm active channels, in-flight jobs/bytes, queue depth, rejections, channel pause time, direct memory, RSS và p99 latency. Nêu tín hiệu nào giúp phân biệt leak với overload.

**Bài 15 — Production budget.** Chọn giới hạn theo throughput thực tế của hệ thống học tập, giải thích cách đo max connections, frame sizes, tail latency và memory headroom thay vì dùng số cấu hình từ một blog.

### Câu hỏi tự kiểm tra

1. Vì sao một frame cap không giới hạn được tổng memory của TCP server?
2. Vì sao phải giới hạn cả số task lẫn tổng byte task đang giữ?
3. Nên reserve quota trước hay sau khi copy payload?
4. Trong Netty, sự khác nhau giữa inbound buffer ownership và snapshot `byte[]` là gì?
5. `SimpleChannelInboundHandler<ByteBuf>` auto-release vào thời điểm nào?
6. Nếu executor reject, những counter nào cần rollback?
7. Vì sao `CallerRunsPolicy` nguy hiểm trên EventLoop khi task có thể blocking?
8. `isWritable()` phản ánh tài nguyên nào, và không phản ánh tài nguyên nào?
9. `WriteBufferWaterMark` có ngăn gọi thêm `writeAndFlush()` không?
10. Đặt `autoRead=false` có làm biến mất inbound frame đã trong decoder không?
11. Vì sao per-Channel counters có thể chỉ cần EventLoop serialization, còn global counters cần synchronization?
12. Nếu Channel đóng trong lúc task chạy, có nên release buffer mà task đang dùng ngay không?
13. Vì sao `LongAdder` không phù hợp làm bộ cấp quota hard-limit?
14. Một queue hữu hạn nhưng task latency tăng cao có thể gây hệ quả gì?
15. Deadline khác read-idle timeout ở điểm nào?
16. Vì sao quota global không thay thế quota per-tenant?
17. Khi worker hoàn tất nhưng EventLoop đã shutdown, cần xử lý reservation như thế nào?
18. Những hạn chế nào của `EmbeddedChannel` khi kiểm thử backpressure TCP thật?
19. Tại sao `PooledByteBufAllocator` vẫn có thể giữ memory sau `release()`?
20. Khi shutdown có queued work, vì sao không thể chỉ gọi `shutdownNow()` rồi xem như mọi resource đã được cleanup?

**Kết luận:** Một TCP server Netty đáng tin cậy phải quản lý **bộ nhớ và công việc theo vòng đời kết nối**, không chỉ dựa vào việc release ByteBuf đúng. Giới hạn từng frame, số job, snapshot bytes, outbound pending bytes và thời gian xử lý cần được phối hợp với quota toàn server, executor có hàng đợi hữu hạn, backpressure và cleanup có ownership rõ. Server nên làm admission nhẹ trên EventLoop, chuyển công việc chậm ra worker, gửi kết quả bằng callback bất đồng bộ và kiểm tra đóng kết nối trước khi trả lời. Đo đủ application counters, allocator metrics và RSS để biết hệ thống đang quá tải, giữ bộ nhớ hợp lệ hay thực sự rò rỉ.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ServerBootstrap](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html)
- [Netty 4.1 API — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 21 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
