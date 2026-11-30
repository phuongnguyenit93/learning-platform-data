# Giới hạn tốc độ với thành phần traffic shaping

Trong Netty, `writeAndFlush()` không đồng nghĩa dữ liệu đã đến thiết bị nhận, và `Channel.isWritable()` không phải bộ giới hạn băng thông. Nếu ứng dụng tạo response nhanh hơn mạng hoặc client tiêu thụ, bộ nhớ outbound có thể tăng; nếu client gửi nhanh hơn application xử lý, decoder và hàng đợi công việc có thể quá tải. **Traffic shaping** chủ động điều tiết *tốc độ byte đọc/ghi* trong `ChannelPipeline`. Tuy nhiên nó phải đi cùng **backpressure, quota, admission control, giới hạn hàng đợi và timeout**, không thay thế những cơ chế đó.

Bài thuộc chương **Kiểm soát tải**, dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu dịch vụ là xây dựng client/server Netty bất đồng bộ, hiểu `EventLoop`, `Channel`, pipeline/codec, TCP/UDP, quản lý `ByteBuf` và reference counting, backpressure, TLS, `EmbeddedChannel`, và không block EventLoop. Chủ đề bài này là **“Giới hạn tốc độ với thành phần traffic shaping”**. Không có `SPECIAL_NOTE` bổ sung. Ví dụ dựa trên Netty 4.1.x và Java 11+; giới hạn nêu trong bài là **giá trị lab**, không phải SLA production.

> **Cốt lõi:** Traffic shaping trì hoãn write hoặc điều tiết read để đưa throughput gần mục tiêu bytes/s. Nó **không** tạo giới hạn cứng cho mọi sliding window, không làm chậm mọi message theo cùng một khoảng thời gian, không giới hạn số request/s, không cho phép producer ghi vô hạn an toàn, và không thay thế ownership của `ByteBuf`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bandwidth shaping**, **backpressure**, request-rate limiting, concurrency limiting và admission control.
2. Chọn đúng `ChannelTrafficShapingHandler`, `GlobalTrafficShapingHandler` hoặc `GlobalChannelTrafficShapingHandler`.
3. Hiểu đơn vị `writeLimit`/`readLimit` là bytes/s, `checkInterval` là milliseconds và tác dụng của `maxTime`, `maxWriteDelay`, `maxWriteSize`.
4. Đặt traffic handler đúng vị trí pipeline, bao gồm trước/sau frame encoder, TLS và content compression.
5. Mô tả delayed outbound writes, inbound read suspension và tác động đến `Channel.isWritable()`.
6. Xây TCP server có length-field framing, global/per-channel shaping và bounded application pending bytes.
7. Quản lý scheduler, shared handler `release()` và shutdown.
8. Thay đổi limit động mà không giả định scheduled writes cũ lập tức đổi thời điểm.
9. Đọc `TrafficCounter` và phân biệt throughput ở vị trí handler với throughput đo trên NIC.
10. Kiểm thử `EmbeddedChannel`, integration bandwidth, queue growth, fairness, slow readers và cleanup.
11. Áp thêm quota theo user/tenant, timeout, rate limiting request/message và memory hard cap khi cần.
12. Tránh chặn EventLoop bằng `Thread.sleep` hay giữ `ByteBuf` sau auto-release.

## 2. Traffic shaping nằm ở đâu trong kiểm soát tải?

Các vấn đề có bề ngoài giống nhau nhưng cách khắc phục khác nhau.

| Vấn đề | Giải pháp chủ yếu | Điều không được suy diễn |
| --- | --- | --- |
| Một client gửi quá nhiều bytes/s | Inbound traffic shaping | Không phải cap message/s |
| Server gửi quá nhiều bytes/s | Outbound traffic shaping | Không phải hard pending-byte cap |
| Producer tiếp tục ghi dù socket chậm | Backpressure + producer pause | Writability flag không chặn lệnh write |
| Quá nhiều requests/giây | Token bucket theo principal | Shaping byte/s không đủ |
| Quá nhiều request xử lý song song | Semaphore/bounded queue | Bandwidth cap không giới hạn concurrency |
| Payload quá lớn | Frame/body max size | Chờ lâu không làm oversized message an toàn |
| OOM do hàng đợi | Hard reservation bytes + reject/pause | `setMaxWriteSize` chỉ best effort |
| Request quá deadline | Admission / timeout / cancellation | `maxTime` của shaper không phải application deadline |

### 2.1. Hai chiều của một pipeline

```mermaid
flowchart LR
    A["TCP inbound bytes"] --> B["Read traffic shaping"]
    B --> C["Frame/protocol decoder"]
    C --> D{"Admission + quotas"}
    D -->|"Reject"| X["Release / error / close"]
    D -->|"Accept"| E["Business handler / bounded worker"]
    E --> F{"Hard pending-write byte budget"}
    F -->|"Over limit"| Y["Pause producer / reject / close"]
    F -->|"Allowed"| G["Write traffic shaping"]
    G --> H["Channel outbound buffer"]
    H --> I["TCP / peer"]
```

Trong Netty, **một** handler traffic shaping là `ChannelDuplexHandler` có thể can thiệp cả chiều inbound và outbound; sơ đồ tách hai hướng để dễ hiểu.

### 2.2. Shaping không phải TCP congestion control

TCP có receive window, congestion control và retransmission ở transport. Netty shaping hoạt động tại pipeline, tính size của message đi qua handler và lên lịch write/read. Nó không điều khiển chính xác mỗi packet/NIC burst, không thay thuật toán TCP congestion control và không tạo QoS reservation bên ngoài process.

### 2.3. Shaping không phải application rate limiter

Một triệu message rỗng có thể có rất ít bytes nhưng vẫn gây một triệu lần callback, parse/header overhead và allocation. Cần message/request rate limit riêng. Ngược lại, vài request upload file lớn có thể quá tải băng thông dù requests/s rất thấp.

## 3. Ba loại traffic shaping handler chính

Các class nằm trong `io.netty.handler.traffic`. Chúng có phạm vi kế toán khác nhau.

| Handler | Phạm vi giới hạn | Cách cấp phát |
| --- | --- | --- |
| `ChannelTrafficShapingHandler` | Từng `Channel` | **Tạo một instance cho mỗi Channel** |
| `GlobalTrafficShapingHandler` | Tổng byte của các Channel cùng chia sẻ handler | **Tạo một instance shared** |
| `GlobalChannelTrafficShapingHandler` | Global **và** per-Channel cùng lúc | **Tạo một instance shared** |
| `AbstractTrafficShapingHandler` | Base API | Không tạo trực tiếp |
| `TrafficCounter` | Byte accounting và throughput | Gắn với handler, không phải limiter độc lập |

### 3.1. ChannelTrafficShapingHandler

```java
ChannelTrafficShapingHandler perChannel =
    new ChannelTrafficShapingHandler(
        64 * 1024L,  // writeLimit: bytes/s
        32 * 1024L,  // readLimit: bytes/s
        1000L);      // checkInterval: ms

ch.pipeline().addLast("traffic", perChannel);
```

Tạo trong `ChannelInitializer.initChannel(...)`. **Không** thêm cùng một instance `ChannelTrafficShapingHandler` vào nhiều ChannelPipeline. 100 connections mỗi kết nối 64 KiB/s có thể cùng tiêu thụ nhiều MiB/s; handler này không cap tổng server.

### 3.2. GlobalTrafficShapingHandler

```java
ScheduledExecutorService scheduler =
    Executors.newSingleThreadScheduledExecutor();

GlobalTrafficShapingHandler global =
    new GlobalTrafficShapingHandler(
        scheduler,
        512 * 1024L, // tổng write bytes/s
        256 * 1024L, // tổng read bytes/s
        1000L);

// Cùng instance global được add trong mỗi child pipeline.
ch.pipeline().addLast("traffic", global);
```

Một instance shared mới tổng hợp được traffic của các Channel trong cùng server instance. “Global” **không** có nghĩa giới hạn chung trên nhiều pods/JVM trong cluster. Đối với cluster cap cần coordinator/quota phân tán hoặc ingress/egress layer phù hợp.

### 3.3. GlobalChannelTrafficShapingHandler

```java
GlobalChannelTrafficShapingHandler shared =
    new GlobalChannelTrafficShapingHandler(
        scheduler,
        512 * 1024L, // writeGlobalLimit
        256 * 1024L, // readGlobalLimit
        64 * 1024L,  // writeChannelLimit
        32 * 1024L,  // readChannelLimit
        1000L);      // accounting interval

// Cùng instance shared cho mọi Channel.
ch.pipeline().addLast("traffic", shared);
```

Dùng khi muốn cả tổng server và mỗi client đều có giới hạn. Theo tài liệu Netty 4.1, **không đặt `GlobalChannelTrafficShapingHandler` cùng pipeline với các traffic shaping handler khác**. Các queues/counters và chế độ tạm ngừng đọc/ghi có thể tương tác khó đoán. Một pipeline nên có một chiến lược shaping được thiết kế rõ.

### 3.4. Bảng quyết định

```text
Mỗi client tối đa X bytes/s?
    → ChannelTrafficShapingHandler

Cả server tối đa Y bytes/s?
    → GlobalTrafficShapingHandler

Mỗi Channel ≤ X, toàn server ≤ Y?
    → GlobalChannelTrafficShapingHandler

20 requests/s cho một user?
    → Application token bucket / rate limiter

Trần 100 MiB in-flight application memory?
    → Hard byte reservation + bounded queues

Giới hạn cho toàn cluster?
    → Gateway/distributed quota, không chỉ one-JVM handler
```

## 4. Tham số và đơn vị đo

| Tên | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `writeLimit` | bytes/second | Tốc độ outbound mục tiêu; **0 = không áp limit** |
| `readLimit` | bytes/second | Tốc độ inbound mục tiêu; **0 = không áp limit** |
| `checkInterval` | milliseconds | Chu kỳ cập nhật throughput/accounting, thường 1000 ms |
| `maxTime`, `maxTimeToWait` | milliseconds | Giới hạn khoảng chờ shaping, mặc định thường 15 s |
| `maxWriteDelay` | milliseconds | Ngưỡng queued-write delay để kích hoạt writability pressure |
| `maxWriteSize` | bytes | Ngưỡng queue write khiến handler báo pressure; **best effort** |
| `maxGlobalWriteSize` | bytes | Ngưỡng tổng write queues của global handler; **best effort** |
| `queueSize()` | bytes | Kích thước pending write queue của per-channel handler |
| `queuesSize()` | bytes | Tổng queued bytes ở global handler |
| `TrafficCounter` | bytes, bytes/s | Counter và thống kê ở vị trí pipeline |

### 4.1. KiB/s không phải kilobits/s

```text
64 KiB/s = 64 × 1024 = 65_536 bytes/s
         = 524_288 bits/s ≈ 0.524 Mbit/s
```

Nếu thiết bị có capacity 10 Mbit/s, không truyền số 10 triệu vào tham số `writeLimit` rồi cho rằng đã đặt 10 Mbit/s: Netty nhận **bytes/s**. Cần quy đổi và dự trù TCP/IP/TLS/frame overhead.

### 4.2. Hướng read/write phụ thuộc Channel

Với Netty server, read là dữ liệu **nhận** từ client, write là dữ liệu **gửi** tới client. Với Netty client, read là nhận response, write là gửi request. Đừng dùng những tên “upload/download” nếu code được chia sẻ cho cả server lẫn client mà không nêu perspective.

### 4.3. checkInterval không bảo đảm cửa sổ strict

`checkInterval=1000` không có nghĩa mọi sliding window dài đúng một giây đều bị khóa không vượt limit. Scheduler granularity, event-loop load, message size và TCP batching có thể sinh burst. Muốn strict sliding-window/token bucket SLA phải có thuật toán quota theo contract và test riêng.

### 4.4. checkInterval=0 và khoảng chờ

Trong API Netty, `checkInterval=0` vô hiệu periodic accounting. Không xem đó là lựa chọn chuẩn cho việc quan sát throughput đều; độ chính xác/độ mượt phụ thuộc scheduling và check interval. `maxTime` giới hạn thời gian chờ shaping **không phải** timeout end-to-end của request, TLS handshake hay job nghiệp vụ.

### 4.5. Cấu hình có thể thay đổi khi chạy

```java
perChannel.configure(
    128 * 1024L, // write bytes/s mới
    64 * 1024L,  // read bytes/s mới
    1000L);      // check interval mới

perChannel.setMaxWriteDelay(2_000L);
perChannel.setMaxWriteSize(256 * 1024L);
```

Những thay đổi này được áp dụng **best effort**; các writes/read delays đã lên lịch trước đó không tự động được viết lại theo policy mới. Không đổi limit hàng mili-giây để cố lập kế hoạch chính xác từng packet.

## 5. Thuật toán nhìn từ application

Handler tính size của message, cập nhật counters rồi xác định wait time dựa trên limit. Phần lớn work điều tiết diễn ra qua **trì hoãn**, không chặn thread.

```mermaid
sequenceDiagram
    participant App as Application
    participant Shape as TrafficShapingHandler
    participant Queue as Delayed queue
    participant Sock as TCP socket pipeline
    App->>Shape: write(ByteBuf, promise)
    Shape->>Shape: calculate size + delay
    alt Có thể đi ngay
        Shape->>Sock: Forward write
    else Cần đợi
        Shape->>Queue: giữ ByteBuf + promise
        Note over Queue: Bộ nhớ vẫn được chiếm
        Queue-->>Shape: Đến lịch
        Shape->>Sock: Forward write
    end
    Sock-->>App: Write future success/failure
```

### 5.1. Outbound delayed writes

Khi write phải chờ, Netty giữ message và promise trong queue; write future có thể chưa complete. `ctx.writeAndFlush(...)` trả về một future **ngay**, không có nghĩa dữ liệu đã gửi, càng không có nghĩa client đã xử lý. Không tạo vô hạn writes chỉ vì API bất đồng bộ.

### 5.2. Inbound read suspension

Handler có thể tạm dừng/điều tiết việc đọc của Channel khi read bytes quá mức. Đây là cách điều tiết ở cấp read/Channel, **không** phải giữ mỗi application message trong một “read queue” riêng biệt theo thuật toán cứng. Bytes đã có trong kernel, TLS/decoder hoặc user buffers vẫn có thể tồn tại.

### 5.3. Chunk size ảnh hưởng burst

Một buffer 4 MiB trên đường 32 KiB/s có thể tạo delay lớn rồi được chuyển tiếp thành một đợt write theo buffer granularity; đừng kỳ vọng bytes ra đều đặn mỗi ms. Dùng chunk nhỏ hợp lý và streaming khi muốn tốc độ mượt, tránh tạo một `ByteBuf` rất lớn chỉ để traffic shaper giữ chờ.

### 5.4. Không Thread.sleep trên EventLoop

```java
// SAI: chặn mọi Channel chia sẻ EventLoop.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    Thread.sleep(500);
    ctx.fireChannelRead(msg);
}
```

Traffic shaping handlers sử dụng scheduler/Netty event mechanisms; không block I/O loop theo kiểu sleep. Bất kỳ database/file/network API blocking nào trong callback vẫn phải offload có giới hạn.

## 6. Handler đo kích thước message thế nào?

`AbstractTrafficShapingHandler.calculateSize(Object)` hỗ trợ `ByteBuf`, `ByteBufHolder` và `FileRegion`. Với một POJO hoặc DTO không được hỗ trợ, size có thể bằng `-1`, làm byte shaping không đúng nếu đặt handler **trước** encoder.

### 6.1. Đặt shaping ở vị trí thấy ByteBuf

```text
Pipeline theo chiều inbound:
  TrafficShapingHandler
    → LengthFieldBasedFrameDecoder
    → LengthFieldPrepender
    → Application

Inbound:
  socket → shaper(raw ByteBuf bytes)
         → frameDecoder → application

Outbound:
  application → lengthPrepender
              → shaper(framed ByteBuf bytes)
              → socket
```

Outbound handler chạy **ngược** thứ tự addLast. Nếu thêm shaper phía sau length prepender theo thứ tự inbound, outbound có thể đến shaper **trước khi** encoder tạo byte representation; khi đó accounting không có overhead length prefix hoặc không biết size của custom object.

### 6.2. TLS thay đổi nơi đo

```text
Pipeline TLS server:
  SslHandler
    → TrafficShapingHandler
    → HttpServerCodec / frame decoder
    → Application

Inbound: encrypted bytes → SslHandler decrypt
  → shaper thấy plaintext protocol bytes → codec

Outbound: app → HTTP/Frame encoder
  → shaper thấy plaintext bytes → SslHandler encrypt
```

Với cấu hình này, shaping đo bytes trước TLS encryption, **không** tính TLS record overhead. Nếu đặt shaper trước `SslHandler`, nó có thể ảnh hưởng TLS handshake, encrypted record scheduling và timeout; chỉ làm khi đã đánh giá đúng layer và thiết kế riêng. Với gzip/HTTP2, vị trí pipeline còn quyết định counter thấy compressed representation, decoded bytes hay connection bytes.

### 6.3. Message size trước/sau codec khác nhau

Khi một JSON string dài 1 MiB được gzip xuống 80 KiB, đặt shaping **sau compressor** có thể tính 80 KiB + framing; đặt sau decoder ở chiều read có thể tính 1 MiB decoded data. Không dùng cùng một số đo để gọi là “wire bytes” nếu chưa xác minh đó là vị trí thực sự quan sát NIC.

### 6.4. Không shape custom POJO một cách mù quáng

Nếu đặt `TrafficShapingHandler` ngay giữa business handler và một custom encoder ở vị trí outbound, nó có thể nhận `MyMessage` thay vì `ByteBuf`. Hoặc triển khai custom size policy có test, hoặc chuyển shaper tới vị trí sau byte encoder trên đường outbound. Không đếm message bằng `toString().length()`: UTF-8/mã hóa/framing bytes khác character count.

## 7. Quan hệ với Channel writability và backpressure

`Channel.isWritable()` phản ánh cả Netty outbound watermark và **user-defined writability** do handlers (bao gồm traffic shaping) đặt. Shaping có thể làm Channel unwritable khi queue/delay vượt ngưỡng; producer phải tôn trọng flag này.

### 7.1. setMaxWriteSize/setMaxWriteDelay chỉ là tín hiệu

```java
ChannelTrafficShapingHandler shape =
    new ChannelTrafficShapingHandler(64 * 1024L, 0, 1000L);

shape.setMaxWriteSize(256 * 1024L);
shape.setMaxWriteDelay(2_000L);
```

API giải thích `setMaxWriteSize` là biện pháp **best effort** báo writability, không phải hard memory cap. Nếu application vẫn cứ gọi `writeAndFlush`, queue có thể tăng không kiểm soát.

### 7.2. Producer phải pause và resume

```java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {
    if (ctx.channel().isWritable()) {
        resumeBoundedProducer(ctx); // App API cần triển khai.
    } else {
        pauseProducer(ctx);         // App API cần triển khai.
    }
    ctx.fireChannelWritabilityChanged();
}
```

Chỉ pause mà không resume thì stream bị kẹt; chỉ resume mà không cap pending bytes vẫn có thể OOM. Lưu ý `WriteBufferWaterMark` không tự chặn lệnh write, nó chỉ thay tín hiệu.

### 7.3. `AUTO_READ` có thể có nhiều “người sở hữu”

Traffic shaping có thể tạm ngừng Channel reads; application cũng có thể tắt `AUTO_READ` vì business queue đầy. Không bật `AUTO_READ=true` vô điều kiện từ callback của một controller trong khi controller khác còn yêu cầu dừng. Dùng một state coordinator/owned reasons hoặc cách tích hợp với shaper đã được test, để tránh bypass read suspension hoặc ngắt đọc mãi mãi.

### 7.4. Rate limit nhỏ có thể khiến timeout

Ví dụ response 8 MiB ở 64 KiB/s lý tưởng cần khoảng hai phút trước overhead/queue. Nếu client deadline chỉ 5 giây, hệ thống nên **reject/đổi class dịch vụ/chunk thành job khác**, không tự tăng timeout vô hạn và để request giữ memory mãi.

### 7.5. Cancellation, closing và reference counts

Nếu Channel close khi còn queued writes, handler/pipeline phải giải phóng messages và hoàn tất promises theo contract. Ứng dụng phải xử lý failed future, trả reservations/cleanup và không giữ `ByteBuf` đã transfer ownership trong một danh sách riêng vô hạn. `SimpleChannelInboundHandler` thường auto-release inbound; muốn forward outbound cần `retain()`/copy đúng cách.


## 8. Thiết kế budget global và per-Channel

Giả sử server demo phục vụ nhiều client TCP và muốn giữ tổng lưu lượng nằm trong giới hạn học tập:

| Tham số | Giá trị lab | Mục đích |
| --- | --- | --- |
| Global write | 512 KiB/s | Tổng response bandwidth mục tiêu |
| Global read | 256 KiB/s | Tổng inbound bandwidth mục tiêu |
| Channel write | 64 KiB/s | Không một client chiếm hết egress |
| Channel read | 32 KiB/s | Hạn chế một client gửi quá nhanh |
| checkInterval | 1000 ms | Có throughput samples |
| Framed payload tối đa | 64 KiB | Chặn frame quá lớn |
| Application pending writes | 128 KiB/Channel | **Hard** app-side reservation |
| Shaper max write size | 256 KiB | Writability pressure, không hard cap |
| Shaper max global queued | 2 MiB | Global pressure signal, không hard cap |
| Watermark outbound | Low 64 KiB / high 256 KiB | Netty socket write buffer signal |
| Concurrent business jobs | Bounded | Giảm nguy cơ queue không giới hạn |

### 8.1. Per-channel và global không tương đương

```text
Chỉ per-channel:
  100 clients × 64 KiB/s = đến khoảng 6.25 MiB/s tổng

Global + per-channel:
  100 clients, mỗi client tối đa ~64 KiB/s
  Toàn JVM/server instance mục tiêu ~512 KiB/s

Không có khẳng định 512/100 KiB/s đều đặn
cho từng client hoặc mọi cửa sổ 1 giây.
```

Không coi traffic shaping là bandwidth scheduler có cơ chế guaranteed minimum share. Nếu một user mở nhiều Channels, per-Channel limit **không** giới hạn tổng lưu lượng theo user. Với tenant/user quota, cần grouping/limiter ở application hoặc gateway theo identity.

### 8.2. Tác động tới deadline

Một response 128 KiB ở write limit 64 KiB/s mất khoảng 2 giây trong điều kiện lý tưởng, trước khi tính scheduling, queue, TCP/TLS và mạng. Một response 8 MiB cùng tốc độ cần khoảng 128 giây. Phải xem đây là một phần của SLO và timeout budget, không đơn thuần tăng timeout để bỏ qua latency.

### 8.3. Ngân sách bytes thực, không chỉ writability

Ứng dụng nên reserve bytes **trước khi** tạo hoặc chuyển ownership của outbound message:

```text
if size > (MAX_PENDING - pending):
    reject, pause hoặc close
else:
    pending += size
    write(message)
    onFutureDone:
        pending -= size  (kể cả error/cancellation)
```

Các pending reservations này bao gồm data mà application **đã chấp nhận phát**. Nếu còn queue ngoài Netty như reactive subscription/worker results, phải tính riêng. `GlobalChannelTrafficShapingHandler.queuesSize()` chỉ nhìn vào queued bytes **trong handler**, không cộng mọi Java object, TLS record, allocator cache hay kernel buffers.

## 9. Scheduler, counter và vòng đời shared handler

`GlobalTrafficShapingHandler` và `GlobalChannelTrafficShapingHandler` cần một executor/scheduler cho `TrafficCounter`. Có thể truyền `ScheduledExecutorService` mà application sở hữu. Theo tài liệu Netty, khi shared handler không còn dùng phải gọi `release()`, và **release không shutdown executor đã cung cấp**.

### 9.1. Thứ tự shutdown an toàn

```text
1. Dừng accept connections mới.
2. Ngừng producers, cancel jobs và drain connections trong deadline.
3. Đóng child Channels, để queued writes fail/cleanup nếu cần.
4. Sau khi không còn Channel sử dụng shared shaper:
      shaper.release()
5. Shutdown scheduler do ứng dụng tạo.
6. Shutdown EventLoopGroups, giải phóng tài nguyên còn lại.
```

Không gọi `release()` trong `channelInactive()` của **một** client khi shaper còn dùng chung cho nhiều client khác. Không tạo `ScheduledExecutorService` riêng cho mỗi connection khi chỉ cần một global shaper: có thể tạo quá nhiều threads.

### 9.2. Chia sẻ state đúng phạm vi

- `ChannelTrafficShapingHandler`: tạo mới per Channel.
- `GlobalTrafficShapingHandler`: một instance dùng cho toàn tập Channels cần global limit.
- `GlobalChannelTrafficShapingHandler`: một instance dùng cho toàn tập Channels cần cả global/per-Channel limit.
- `EchoHandler` có field `pendingBytes`: tạo mới per Channel; không đánh dấu sharable.
- Nếu server có nhiều workers, shared shaper hỗ trợ đồng thời; app không tự chia sẻ mutable per-client variables thiếu synchronization.

## 10. Ví dụ server TCP: giới hạn tổng và từng connection

Ví dụ đầy đủ xây một **TCP length-prefixed echo server** chạy trên `127.0.0.1:9111`. Mỗi frame bắt đầu bằng 4 byte độ dài unsigned-ish do `LengthFieldBasedFrameDecoder` diễn giải; length frame tối đa được cap. Application trả nguyên payload và transfer ownership của `ByteBuf` outbound đúng cách.

Các điểm chủ ý:

- Sử dụng **một** `GlobalChannelTrafficShapingHandler` shared qua mọi child Channel.
- Đặt traffic handler gần head để thấy raw `ByteBuf` inbound và framed `ByteBuf` outbound.
- Có `LengthFieldBasedFrameDecoder`/`LengthFieldPrepender`, giới hạn payload và decoder length.
- Mỗi connection tạo `EchoHandler` riêng, có hard pending outbound bytes budget.
- Khi Channel unwritable hoặc hard pending cap vượt, demo **đóng connection** thay vì nhận vô hạn data (production có thể pause upstream theo policy).
- Dùng `retainedDuplicate()` để response tham chiếu inbound buffer mà vẫn an toàn trước auto-release.
- Cleanup group, shared shaper, scheduler và EventLoopGroups trong `finally`.
- Không gọi blocking `sync()` bên trong EventLoop; việc chờ ở `main` được phép.

### 10.1. Pipeline

```text
NioSocketChannel:
  GlobalChannelTrafficShapingHandler(shared)
     → LengthFieldBasedFrameDecoder
     → LengthFieldPrepender
     → EchoHandler(per-Channel)

Inbound:
  raw socket ByteBuf
    → traffic shaping
    → length-field decode
    → EchoHandler(ByteBuf payload)

Outbound:
  EchoHandler(ByteBuf payload)
    → length-field prepender
    → traffic shaping (ByteBuf có 4-byte header)
    → raw socket
```

### 10.2. Mã ShapedFramedTcpServer.java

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
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.traffic.GlobalChannelTrafficShapingHandler;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;

public final class ShapedFramedTcpServer {
    private static final int PORT = 9111;
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final long MAX_PENDING = 128 * 1024L;

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        ScheduledExecutorService accounting =
            Executors.newSingleThreadScheduledExecutor(r -> {
                Thread t = new Thread(r, "netty-traffic-accounting");
                t.setDaemon(true);
                return t;
            });

        // Một instance chung, không tạo trong initChannel.
        GlobalChannelTrafficShapingHandler traffic =
            new GlobalChannelTrafficShapingHandler(
                accounting,
                512 * 1024L, // global write bytes/s
                256 * 1024L, // global read bytes/s
                64 * 1024L,  // channel write bytes/s
                32 * 1024L,  // channel read bytes/s
                1000L);      // check interval ms

        // Chỉ là ngưỡng writability, không phải hard caps.
        traffic.setMaxWriteSize(256 * 1024L);
        traffic.setMaxGlobalWriteSize(2 * 1024 * 1024L);
        traffic.setMaxWriteDelay(2_000L);

        ChannelGroup clients =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listening = null;

        try {
            listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        64 * 1024, 256 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        clients.add(ch);
                        ch.pipeline()
                            .addLast("traffic", traffic)
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                })
                .bind("127.0.0.1", PORT)
                .sync() // Main thread được chờ.
                .channel();

            System.out.println("Shaped TCP listening: 127.0.0.1:"
                + PORT);
            listening.closeFuture().sync();
        } finally {
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }

            // Đóng toàn bộ child Channels trước khi release
            // handler shared có queued writes/counters.
            clients.close().awaitUninterruptibly();
            traffic.release();

            // Handler.release() không tự shutdown executor.
            accounting.shutdown();

            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private long pendingBytes;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                ByteBuf msg) {
            int size = msg.readableBytes();

            // Hard reservation của ứng dụng; đóng thay
            // vì cho kết nối vượt budget hoặc unwritable.
            if (size > MAX_PAYLOAD
                    || size > MAX_PENDING - pendingBytes
                    || !ctx.channel().isWritable()) {
                ctx.close();
                return; // Inbound msg auto-release.
            }

            pendingBytes += size;
            // retainedDuplicate có một reference riêng
            // cho outbound; msg inbound sẽ auto-release.
            ByteBuf response = msg.retainedDuplicate();

            ChannelFuture future = ctx.writeAndFlush(response);
            future.addListener(done -> {
                // Cùng Channel EventLoop sẽ xử lý callbacks.
                pendingBytes -= size;
                if (!done.isSuccess()) {
                    done.channel().close();
                }
            });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.3. Tại sao không dùng cùng GlobalChannel + Channel handler?

`GlobalChannelTrafficShapingHandler` đã có hai tập limit và tracking per Channel. Đặt thêm `ChannelTrafficShapingHandler` trong cùng pipeline sẽ làm hai tầng quyết định delay/writability, khó kiểm soát thứ tự và tăng queues. Tài liệu Netty khuyến nghị không xếp chồng những handler traffic shaping kiểu này trong cùng pipeline.

### 10.4. Hard budget được áp **trước** write

`pendingBytes` là số bytes response mà application đã accepted nhưng write future chưa hoàn tất. Nó được tăng trước khi gọi `writeAndFlush`, giảm trong listener khi future **success hoặc failure**. Chức năng này không cần dựa vào việc shaper có báo `Channel.isWritable()` hay chưa. Khi input bị từ chối, `SimpleChannelInboundHandler` tự giải phóng inbound `ByteBuf`.

Ví dụ dùng chính sách đóng kết nối khi không thể nhận thêm. Một streaming server thực tế có thể tạm dừng producer, trả status phù hợp hoặc đẩy job về bounded queue; điều quan trọng là **không nhận công việc/bytes vô hạn trước khi cấp quota**.

### 10.5. ByteBuf ownership trong echo

Ở `channelRead0`, inbound `msg` sẽ bị auto-release sau callback. `msg.retainedDuplicate()` tạo một view outbound có reference count được tăng; nó dùng chung underlying memory nhưng có reader/writer indexes riêng. Ownership chuyển cho Netty khi write. Không gọi `response.release()` lại sau `ctx.writeAndFlush(response)`.

Một retained view nhỏ có thể giữ backing allocation lớn sống lâu; trong ứng dụng nhiều pending writes/pooled direct buffers, áp quota và cân nhắc copy khi cần lifetime isolation. `queueSize()` không đo mọi backing allocation hay pooled allocator cache.

### 10.6. Shutdown đúng và không block EventLoop

`sync()` trong `main` dùng để giữ server sống đến khi listening Channel đóng. Trong handler, mọi write dùng future listener, không `sync()`, `get()` hoặc `sleep()`. Khi shutdown, server đóng child Channels trước khi gọi `traffic.release()`, và tự shutdown `ScheduledExecutorService`.

### 10.7. Giới hạn ví dụ

Đây là lab: chưa có authentication, tenant quota, handshake TLS, idle timeout, parser schema hoặc application protocol version. Length framing chỉ cho thấy ByteBuf throttling rõ ràng. Trước production, cần global admission cap across connections, failure response policy, timeouts, resource monitoring và transport/TLS policy.

## 11. Ví dụ Netty client gửi từng frame để quan sát tốc độ

Một client đơn giản có thể gửi một frame mới **sau khi** nhận echo của frame cũ. Điều này tránh tự tạo hàng nghìn in-flight writes khi muốn đo bandwidth, và giúp thấy shaping làm thời gian round trip tăng.

### 11.1. Mã ShapingLoadClient.java

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ShapingLoadClient {
    private static final int PAYLOAD = 16 * 1024;
    private static final int COUNT = 20;

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<Long> result =
            new CompletableFuture<>();
        Channel channel = null;

        try {
            channel = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("bench",
                                new SequentialEchoClient(result));
                    }
                })
                .connect("127.0.0.1", 9111)
                .sync() // Main thread.
                .channel();

            long elapsedNanos =
                result.get(60, TimeUnit.SECONDS);
            System.out.println("Echo count: " + COUNT);
            System.out.println("Elapsed seconds: "
                + elapsedNanos / 1_000_000_000.0);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class SequentialEchoClient
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final CompletableFuture<Long> result;
        private long startedNanos;
        private int responses;

        SequentialEchoClient(CompletableFuture<Long> result) {
            this.result = result;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            startedNanos = System.nanoTime();
            sendNext(ctx);
            ctx.fireChannelActive();
        }

        private void sendNext(ChannelHandlerContext ctx) {
            ByteBuf data = ctx.alloc().buffer(PAYLOAD);
            data.writeZero(PAYLOAD);

            ctx.writeAndFlush(data)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf response) {
            if (response.readableBytes() != PAYLOAD) {
                result.completeExceptionally(
                    new IllegalStateException(
                        "Unexpected echo payload size"));
                ctx.close();
                return;
            }

            responses++;
            if (responses >= COUNT) {
                result.complete(
                    System.nanoTime() - startedNanos);
                ctx.close();
            } else {
                sendNext(ctx);
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (!result.isDone()) {
                result.completeExceptionally(
                    new java.nio.channels.ClosedChannelException());
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            result.completeExceptionally(cause);
            ctx.close();
        }
    }
}
```

### 11.2. Cách thử

1. Chạy `ShapedFramedTcpServer` trên loopback.
2. Chạy `ShapingLoadClient` một lần, quan sát thời gian và không có lỗi.
3. Chạy nhiều process client hoặc tạo nhiều Channel client để xem global cap bắt đầu chi phối.
4. Thay giới hạn **trong môi trường thử nghiệm** rồi đo throughput sau warm-up.
5. Dùng payload dài/ngắn khác nhau và ghi p95/p99 latency.
6. Test client dừng đọc hoặc đóng giữa quá trình để quan sát write future errors/cleanup.
7. Test 100–1.000 connections **chỉ trên môi trường có kiểm soát**, không đưa flood vào dịch vụ production.

Do client gửi một frame sau khi nhận response trước, throughput không phải phép đo trực tiếp tối đa egress do cả readLimit, writeLimit và round-trip latency ảnh hưởng. Để đo throughput thuần, thiết kế benchmark streaming với số bytes in flight có giới hạn và kiểm soát fairness, nhưng vẫn không chặn EventLoop.

## 12. TrafficCounter: đo throughput và trạng thái queue

`TrafficCounter` giúp quan sát tốc độ bytes mà handler accounting, ví dụ:

```java
TrafficCounter counter = traffic.trafficCounter();

if (counter != null) {
    long inboundBps = counter.lastReadThroughput();
    long outboundBps = counter.lastWriteThroughput();
    long readTotal = counter.cumulativeReadBytes();
    long writeTotal = counter.cumulativeWrittenBytes();

    // Chỉ xuất metrics được aggregate; đừng log liên tục
    // trên mọi channelRead/write trong EventLoop.
}
long queued = traffic.queuesSize(); // GlobalChannel handler.
```

Imports trong một class Java sử dụng counter:

```java
import io.netty.handler.traffic.TrafficCounter;
import io.netty.handler.traffic.GlobalChannelTrafficShapingHandler;
```

### 12.1. Throughput được tính ở interval, không phải đo trực tiếp NIC

`lastReadThroughput()` và `lastWriteThroughput()` là bytes/second ước lượng từ counter theo `checkInterval`. Chúng có thể khác TCP packet counters, TLS on-wire bytes, retransmission và NIC throughput. Trong bài server trên, shaper nằm **trước framing decoder** inbound và **sau length prepend** outbound, nên các counters gần framed TCP payload bytes, chưa tính TCP/IP overhead.

### 12.2. Written bytes có thể tính theo logic, không hoàn toàn trùng real write

`TrafficCounter` còn có các phép đo như `getRealWriteThroughput()` ở những bản Netty hỗ trợ. Cần hiểu sự khác biệt giữa byte được accounting/đã submit và byte thực tế được write theo thuật toán/position, đồng thời đối chiếu với OS/network metrics khi kiểm thử. Không đặt tên metrics là `wire_nic_bps` nếu thực sự lấy từ application shaper counter.

### 12.3. Trạng thái queue lớn mới là dấu hiệu quan trọng

Một service có `lastWriteThroughput` bằng limit nhưng `queuesSize()` tăng liên tục đang **tạo dữ liệu quá nhanh**. Traffic shaping đang làm đúng vai trò kìm tốc độ, nhưng application chưa có backpressure đủ mạnh. Đây là tình huống cần throttle producer, admission limit hoặc giảm lượng dữ liệu được chấp nhận.

## 13. Thay đổi limit runtime

Netty cung cấp các setter và `configure(...)` để thay đổi limit, interval. Với global+channel:

```java
// Đây là hai trục limit riêng:
traffic.configure(
    256 * 1024L, // global write mới, bytes/s
    128 * 1024L, // global read mới, bytes/s
    1000L);      // interval mới

traffic.configureChannel(
    48 * 1024L, // write cap từng Channel
    24 * 1024L  // read cap từng Channel
);
```

### 13.1. Không đổi config quá thường xuyên

Các writes đã schedule trước khi đổi vẫn có thể giữ lịch cũ. Vì vậy giới hạn mới **không có hiệu lực tức thời tuyệt đối** trên toàn queue. Đừng dùng `configure` mỗi 10 ms để tạo per-packet QoS, vì sẽ tăng overhead và khó test.

### 13.2. Config theo hạng người dùng khác nhau

`GlobalChannelTrafficShapingHandler` áp cùng channel limit cho nhiều Channels theo config chung. Nếu gói free/premium khác nhau, không đơn giản đổi `configureChannel(...)` sau khi user premium đăng nhập: điều này có thể làm **mọi Channel** dùng chung handler đổi hạn mức. Cần một policy/limiter theo principal riêng hoặc partition handlers/ports rõ ràng, có release/concurrency/cross-tenant isolation.

### 13.3. Operational control plane

Áp config mới từ admin/control-plane nên:

- Validate limit không âm, hợp lý về units và lớn hơn minimum cần cho heartbeat.
- Có config version, audit và feature flag.
- Thực hiện trên thread/context thích hợp; tránh race với shutdown.
- Chờ và quan sát độ trễ hiệu lực cùng queued writes trước đó.
- Rollback khi timeout/queue pressure/latency vượt SLO.
- Không để unauthenticated user tự quyết định global limit qua một message tùy ý.

## 14. Những loại traffic không nên shape mù quáng

### 14.1. HTTP/1.1 và WebSocket

Nếu đặt traffic handler gần TCP head, nó đo raw HTTP/WebSocket bytes (hoặc TLS plaintext frames khi sau `SslHandler`), không tự hiểu một request/user hay frame message boundary. Với HTTP keep-alive, một Channel có thể chứa nhiều requests cùng identity hoặc khác session tùy thiết kế. Với WebSocket, một Channel có thể tồn tại hàng giờ. Application vẫn phải kiểm soát message rate, size, authorization và queue per user.

Đối với WebSocket PING/PONG và Close handshake, bandwidth quá thấp hoặc queue quá dài có thể làm heartbeat timeout. Cần control-message priority hoặc separate policy nếu protocol yêu cầu, không để mọi control frames bị starvation vì một upload lớn.

### 14.2. HTTP/2 multiplexing

HTTP/2 có nhiều streams trên một TCP connection. Channel-level shaping ở parent connection giới hạn **tổng bytes** của mọi streams nhưng không phân biệt từng HTTP/2 stream, tenant hay request. Bắt buộc kết hợp HTTP/2 flow-control windows, `MAX_CONCURRENT_STREAMS`, per-stream quotas và application demand.

```text
Một TLS/TCP HTTP/2 connection:
  Stream 1: file download lớn
  Stream 3: request latency-sensitive
  Stream 5: gRPC messages
TrafficShapingHandler parent Channel:
  nhìn tổng bytes, không biết SLA riêng từng stream.
```

Không ép một tầng traffic shaping phụ trách thay toàn bộ per-stream fairness.

### 14.3. TLS handshake

Đặt shaper **trước** `SslHandler` có thể trì hoãn ClientHello/handshake messages/records và tương tác timeout. Đặt **sau** `SslHandler` thường thích hợp hơn khi mục tiêu là giới hạn application protocol bytes đã giải TLS. Dù thế TCP-level bandwidth vẫn có overhead mã hóa; giới hạn egress vật lý phải đo ở layer/network phù hợp.

### 14.4. UDP không phải streaming TCP

Netty có datagram transports, nhưng generic read suspension/write scheduling có semantics khác: giữ packet lâu, packet có thể drop ở network/OS, không có TCP receive window. Nếu mục tiêu là giới hạn packets/s hoặc bytes/s UDP, hãy thiết kế queue/drop policies theo datagram boundaries và real-time requirements, không tự giả định TCP shaper giải quyết công bằng loss/retransmission.

### 14.5. FileRegion và zero-copy

`FileRegion` có thể được size-accounted, nhưng một vùng file rất lớn có thể gây delay/burst; hơn nữa `SslHandler` và `FileRegion` có trade-off vì dữ liệu cần được mã hóa. Chunk/`ChunkedWriteHandler`, buffer ownership, streaming limits và write completion vẫn cần được quản lý.

## 15. Kết hợp với rate limiting ở tầng ứng dụng

Một tổ chức cần ba ngân sách đồng thời:

| Loại | Ví dụ | Enforce ở đâu |
| --- | --- | --- |
| Connection-level | Tối đa 10 Channels/user | Admission/auth layer |
| Message-level | Tối đa 30 messages/s/user | Application token bucket |
| Byte bandwidth | Tối đa 64 KiB/s/Channel | Traffic shaping |
| Global bandwidth | Tổng 512 KiB/s/server | Shared global+channel shaper |
| In-flight bytes | Tối đa 128 KiB pending write/Channel | Hard reservation |
| Concurrent jobs | Tối đa 4 in-flight operations/user | Semaphore/bounded executor |

Khi user mở mười Channels, mỗi Channel được 64 KiB/s có thể tạo tổng 640 KiB/s nếu không có per-user bandwidth limit. Khi nhiều pods cùng phục vụ user, chỉ dùng shared handler trong từng pod chưa tạo quota cluster-wide. Nên xác định scope chính xác trong hợp đồng sản phẩm.

### 15.1. Policy khi quota bị vượt

- **Pause/backpressure:** phù hợp producer streaming có thể tạm dừng.
- **Reject/HTTP 429 hoặc 503:** phù hợp khi chặn request trước khi làm việc; đừng ghi response status sau khi HTTP stream đã đóng.
- **Close connection:** phù hợp abuse và demo đơn giản, nhưng cần cân nhắc ảnh hưởng các streams khác trong HTTP/2.
- **Drop thấp ưu tiên:** chỉ khi application protocol cho phép, ví dụ telemetry best effort; không drop tùy tiện dữ liệu tài chính hoặc command semantics.
- **Bounded retry:** client retry với backoff/jitter, nhưng tránh retry storm khi nhiều clients bị throttle.


## 16. Kiểm thử shaping bằng EmbeddedChannel

`EmbeddedChannel` giúp tạo pipeline và chạy scheduled tasks mà không mở socket TCP. Nó phù hợp để kiểm tra **handler wiring, ownership, queue và futures**, nhưng **không phải** benchmark throughput NIC/TCP thực. Không nên so sánh chính xác từng ms của traffic shaping giữa các JVM/Netty releases.

### 16.1. Time-controlled test thay vì Thread.sleep

Netty `EmbeddedChannel` có `freezeTime()`, `advanceTimeBy(...)` và `runScheduledPendingTasks()` để điều khiển thời gian của embedded event loop. Khi dùng handler per-Channel, ta có thể thử một buffer lớn bị trì hoãn và kiểm tra nó đến outbound queue sau khi cho scheduled tasks chạy.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.traffic.ChannelTrafficShapingHandler;

import java.util.concurrent.TimeUnit;

public final class TrafficShapingEmbeddedTest {
    public static void main(String[] args) {
        ChannelTrafficShapingHandler shape =
            new ChannelTrafficShapingHandler(
                1024L, // write 1 KiB/s
                0L,    // inbound unlimited
                1000L);

        EmbeddedChannel ch = new EmbeddedChannel(shape);
        try {
            ch.freezeTime();

            ByteBuf input = Unpooled.buffer(8 * 1024);
            input.writeZero(8 * 1024);

            // Future có thể đang pending do shaper delay.
            ChannelFuture future = ch.writeAndFlush(input);

            // Không sleep trên EventLoop. Điều khiển
            // đồng hồ của EmbeddedChannel cho test.
            ch.advanceTimeBy(20, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            ch.runPendingTasks();

            ByteBuf delivered = ch.readOutbound();
            if (delivered == null) {
                throw new AssertionError(
                    "Expected shaped outbound buffer");
            }
            try {
                if (delivered.readableBytes() != 8 * 1024) {
                    throw new AssertionError("Payload corrupted");
                }
            } finally {
                // readOutbound chuyển ownership cho test.
                delivered.release();
            }

            if (!future.isDone() || !future.isSuccess()) {
                throw new AssertionError("Write future not completed");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Giới hạn:** Đây là ví dụ điều khiển clock của `EmbeddedChannel`; thuật toán scheduling cụ thể có thể thay đổi giữa các phiên bản Netty, và các task có thể cần được chạy qua `runScheduledPendingTasks`/`runPendingTasks` theo nhiều chu kỳ tùy kịch bản. Không khẳng định delay chính xác 8.000 ms; thời gian truyền đi thực tế còn phụ thuộc maxTime, burst handling và event-loop scheduling.

### 16.2. Kiểm tra release khi Channel đóng sớm

Thêm một ca test: gửi một `ByteBuf` lớn làm shaper queue, đóng `EmbeddedChannel` **trước khi** scheduled write chạy, sau đó gọi `finishAndReleaseAll`; kiểm tra future failure/completion và không còn retained buffers. Không release input `ByteBuf` hai lần sau `ch.writeAndFlush(input)`: ownership đã chuyển cho pipeline.

### 16.3. Không dùng một instance ChannelTrafficShapingHandler cho hai EmbeddedChannels

Đây là misuse:

```java
ChannelTrafficShapingHandler perChannel =
    new ChannelTrafficShapingHandler(1024L, 1024L, 1000L);

// SAI: perChannel giữ state theo một Channel.
EmbeddedChannel a = new EmbeddedChannel(perChannel);
EmbeddedChannel b = new EmbeddedChannel(perChannel);
```

Đúng là tạo **hai handler instances** hoặc dùng loại global đã thiết kế sharable. Dùng test để bảo vệ convention này trong factory/initializer, không chờ production mới phát hiện state/counter bất thường.

### 16.4. Kiểm tra zero limit

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new ChannelTrafficShapingHandler(
        0L, 0L, 1000L));
```

Kiểm tra read/write vẫn được chuyển tiếp với dữ liệu nguyên vẹn. Giá trị 0 ở read/write limit có nghĩa **không giới hạn**, không phải “cho phép 0 bytes”. Đây là test cấu hình quan trọng để tránh vô tình khóa traffic khi disable feature.

### 16.5. Test tổng server: dùng nhiều Channels chia sẻ một handler

Với `GlobalChannelTrafficShapingHandler`, khởi tạo đúng **một shared instance** rồi gắn vào nhiều `EmbeddedChannel`; scheduler của global counter cần được tạo/cleanup riêng. Kiểm tra counters/queues và lifecycle khi Channels close, nhưng **không** suy từ thời gian ảo của từng EmbeddedChannel thành bandwidth tổng trên network thực. Integration test vẫn cần socket, tải đồng thời và đồng hồ thực.

## 17. Kiểm thử tốc độ qua socket thật

Để đánh giá bytes/s, cần đo trên **TCP loopback hoặc môi trường mạng thực**. `EmbeddedChannel` không mô phỏng congestion window, kernel buffers, TLS records hay slow reader.

### 17.1. Chuẩn bị phép đo

1. Xác định rõ tầng muốn đo: application payload, Netty shaper bytes, TCP payload hay NIC bytes.
2. Sử dụng kích thước payload nhất quán và có giới hạn, ví dụ 16 KiB, 64 KiB, 256 KiB.
3. Dùng một client, sau đó nhiều clients đồng thời; ghi conn count, memory, CPU và latency.
4. Warm up JVM/allocator và thống kê đủ lâu; một giây đầu có thể có burst.
5. Thử cả readLimit, writeLimit, global cap, channel cap và disabled mode.
6. Đặt timeout có quan hệ hợp lý với bandwidth limit; tránh measurement kết thúc vì timeout quá sớm.
7. Đo byte thực ở phía **nhận**, không chỉ số lần `writeAndFlush` được gọi.
8. Chạy test ở môi trường được phép và có quota, không flood production.

### 17.2. Công thức đo

```text
throughputBytesPerSec =
    bytesReceivedByPeer / elapsedSeconds

throughputBitsPerSec =
    throughputBytesPerSec * 8

shaperQueueGrowth =
    queuedBytesAtEnd - queuedBytesAtStart
```

Nếu 64 KiB/s per-Channel được cấu hình mà peer nhìn thấy burst ngắn cao hơn, chưa chắc handler sai: xem kỳ đo, kích thước buffer, maxTime, scheduling và lượng dữ liệu đã nằm trong queue/OS. Đánh giá trung bình theo nhiều giây cùng giới hạn memory, không chỉ một thời điểm.

### 17.3. Ma trận tải

| Kịch bản | Điều muốn kiểm tra |
| --- | --- |
| 1 Channel, payload nhỏ | Không overhead/latency quá mức |
| 1 Channel, payload 64 KiB | Per-channel write cap tác động |
| 10 Channels, nhỏ đều | Global cap xuất hiện |
| 100 Channels, client nhanh/chậm lẫn nhau | Fairness, memory, queue growth |
| Bật read-only limit | Inbound slowdown, business vẫn đúng |
| Bật write-only limit | Outbound slowdown, pending bytes được cap |
| Limit = 0 | Không shape chiều tương ứng |
| Thay config runtime | Lịch cũ best effort, traffic mới gần limit mới |
| Producer không tôn trọng isWritable | Queue có thể tăng, phải có hard cap |
| Client đóng giữa delayed write | Futures fail/cleanup, không leak |
| TLS và gzip | Counter đo tầng đã chọn, không nhầm wire bytes |
| Max frame và tiny packets | Decoder/CPU/rate limiting không bị bỏ qua |

### 17.4. Số đo phụ thuộc môi trường

Linux native Epoll, Java NIO, TLS provider, OS TCP buffers, JVM GC, allocator và MTU có thể làm throughput/latency khác nhau. Không chọn một giá trị limit bằng mắt rồi coi “pass” chỉ từ một lần thử loopback. Nên có baseline trước/sau shaping và mục tiêu SLO rõ.

## 18. Các tình huống bất thường phải xử lý

### 18.1. Slow receiver

Client ngừng đọc trong khi server vẫn ghi. Traffic shaping có thể trì hoãn writes, còn kernel/TCP buffers cũng đầy. Nếu producer cứ tạo `ByteBuf` và `writeAndFlush`, memory áp lực tăng. Phải dừng ở **hard pending-byte cap**, kết hợp `isWritable`/channelWritabilityChanged và deadline. Khi vượt policy, đóng/dừng stream phù hợp, release data và không retry vô hạn.

### 18.2. Slow sender

Client gửi byte đầu của length field rồi dừng lâu. Read shaping không ngăn slowloris/slow sender giữ connection; cần read timeout, max frame size, header/body deadline và connection cap. Nếu rate limit quá thấp, server có thể tạo ra slow-client behavior **do chính nó**; phải điều chỉnh timeout theo bandwidth tier.

### 18.3. Burst sau một khoảng idle

Sau khi nhàn rỗi, counter/độ chênh thời gian có thể khiến write đầu tiên dễ đi nhanh hơn các writes tiếp theo. Không tuyên bố traffic shaping có strict smoothing theo từng millisecond. Nếu hệ thống yêu cầu pace đều, chia chunk và quản lý production demand theo lịch/hard budgets.

### 18.4. Hàng đợi có hàng nghìn promises

Mỗi pending write thường giữ message và future/listener metadata. Dù tổng payload bytes chưa quá lớn, hàng nghìn đối tượng nhỏ có thể tạo GC pressure. Giới hạn cả **pending message count** và **pending bytes**. Request-rate limiter vẫn cần thiết khi payload rất nhỏ.

### 18.5. Executor bị shutdown trước handler

Nếu scheduler bị shutdown trong khi shared global shaper còn hoạt động, periodic counters có thể không chạy; scheduled tasks hoặc cleanup behavior có thể không như dự kiến. Đóng Channels, release handler rồi shutdown scheduler mà ứng dụng sở hữu, và kiểm tra shutdown/timeout paths.

### 18.6. Hai Controllers cùng pause reads

Một traffic shaper có thể suspend reads trong khi business queue cũng yêu cầu `AUTO_READ=false`. Nếu business code bật `AUTO_READ=true` khi queue rỗng nhưng shaper vẫn cần dừng, có thể bypass quota hoặc tạo đọc không đúng nhịp. Thiết kế coordinator cho read reasons và test concurrency/ordering.

### 18.7. HTTP/2 hoặc WebSocket multiplexing/streams

Một TLS/TCP connection có thể mang nhiều logical requests/streams. Per-Channel shaping giới hạn tổng bytes của parent Channel chứ không tạo fairness cho từng HTTP/2 stream. Với WebSocket, một user có thể mở nhiều Channels để cộng dồn per-channel limits. Cần per-principal/stream traffic policy riêng và hạn chế connection count.

## 19. Security và chống resource abuse

Traffic shaping có thể trở thành nguồn DoS **nếu được bật mà thiếu giới hạn memory/deadline**: attacker gửi data không quan trọng, server xếp write lớn và giữ ByteBuf lâu hơn bình thường.

### 19.1. Defense in depth

```text
Admission controls:
  max connections + max handshakes + rate limit
        ↓
Protocol validation:
  frame/header/body max + content checks
        ↓
Application quotas:
  principal/tenant requests per second
  bounded concurrent jobs
        ↓
Traffic shaping:
  read/write bytes per second
        ↓
Output memory:
  per-Channel pending bytes + global hard budget
        ↓
Deadlines and cancellation:
  close/release/hard timeout
```

### 19.2. Read shaping không thay max decoded size

Dữ liệu nén trên wire có thể nhỏ nhưng giải nén ra rất lớn. Nếu shaper đếm compressed bytes, nó không ngăn JSON gzip bomb hoặc HTTP content decompression CPU pressure. Cần decoded body size cap, compression ratio/time budget và parser limits theo application.

### 19.3. Không dùng raw Channel ID/user input làm metrics label

Một attacker có thể mở rất nhiều connections, khiến metric per-Channel label cardinality tăng vô hạn. Thu thập histograms/aggregates theo service, protocol, traffic tier/tenant class (low cardinality); tránh labels từng connection ID, IP, request ID hoặc raw URL. Đo message-size distribution và queue pressure nhưng không log payload hay credential nhạy cảm.

### 19.4. Fairness giữa user khác nhau

Nếu user A mở 20 Channels còn user B có 1, mỗi Channel 64 KiB/s không đảm bảo fairness theo user. Có thể giới hạn connection count/user, quota theo user/tenant và policy priority. Không đưa lệnh đổi shared global cap trực tiếp cho client như một config message không được xác thực.

## 20. Metrics và observability

| Metric | Ý nghĩa |
| --- | --- |
| `traffic_shaping_read_bytes_total` | Bytes được accounting inbound tại shaper |
| `traffic_shaping_write_bytes_total` | Bytes được accounting outbound tại shaper |
| `traffic_shaping_read_throughput_bytes_per_second` | Tốc độ đọc tại counter |
| `traffic_shaping_write_throughput_bytes_per_second` | Tốc độ ghi tại counter |
| `traffic_shaping_queued_bytes` | Bytes đang chờ trong shaper |
| `traffic_shaping_writable_channels` | Số Channel writable |
| `traffic_shaping_unwritable_duration_seconds` | Độ dài trạng thái pressure |
| `app_pending_write_bytes` | Hard pending bytes do application quản lý |
| `app_pending_messages` | Số queued business messages |
| `netty_write_future_latency_seconds` | Thời gian write future pending |
| `netty_direct_memory_bytes` | Direct memory/allocator pressure |
| `eventloop_task_delay_seconds` | EventLoop lag |
| `server_connections_active` | Số active Channels |
| `requests_rejected_total{reason=...}` | Admission/limit rejects |
| `response_latency_seconds` | p95/p99 response latency |
| `traffic_config_version` | Phiên bản policy được áp |

Những tên metrics này là **đề xuất telemetry**, không phải API Netty tự tạo. `TrafficCounter` hỗ trợ `lastReadThroughput()`, `lastWriteThroughput()`, `cumulativeReadBytes()` và `cumulativeWrittenBytes()`; muốn có Prometheus/Micrometer metrics phải tự thu thập/publish.

### 20.1. Chỉ đạt bytes/s limit chưa chắc là khỏe

```text
lastWriteThroughput ≈ configuredLimit
queuesSize() tăng liên tục
appPendingBytes tăng liên tục
responseLatency p99 tăng
→ traffic shaping đang phát huy hiệu lực,
  nhưng producer/admission đang đẩy nhanh quá khả năng.
```

Một hệ thống tốt phải ổn định ở **cả** throughput, queue size, memory, latency, error rate và resource cleanup. Tự giảm bandwidth khi CPU/network overload không giải quyết tất cả các dạng quá tải.

### 20.2. Thêm alert theo queue growth và unwritable time

Nếu queue grows trong nhiều intervals liên tiếp, nên cảnh báo hoặc kích hoạt admission control trước khi chạm hard cap. Một Channel unwritable lâu bất thường có thể là slow client/blocked network. Không đợi OOM mới biết producer thiếu backpressure.

### 20.3. Đo chênh lệch giữa counter và NIC

TrafficCounter tại một vị trí pipeline có thể không bao gồm TLS record overhead, retransmissions, TCP ACKs, Ethernet framing. Để quyết định giới hạn link thật, đối chiếu với kernel/socket metrics hoặc network monitoring. Không dùng `lastWriteThroughput()` như throughput card mạng tuyệt đối.

## 21. Tối ưu và cân bằng fairness

### 21.1. Độ lớn chunk

- Quá nhỏ: callback/object/scheduler overhead và TCP overhead tăng.
- Quá lớn: delay lớn, burst sau chờ, memory retention, latency tail tăng.
- Hợp lý: chọn chunk phù hợp latency target và bytes/s; benchmark 4 KiB, 16 KiB, 64 KiB, 256 KiB trên workload đại diện.

### 21.2. checkInterval

Interval quá ngắn làm nhiều accounting updates; quá dài khiến samples thưa và traffic pacing kém mượt trong một số workload. Dùng một khoảng dương và đo hiệu quả trên release/transport thật; 1000 ms chỉ là baseline dễ quan sát.

### 21.3. Global cap và channel cap

Nếu global cap quá thấp so với số active channels, nhiều client phải chờ lâu dù mỗi Channel chưa tới trần. Nếu per-channel cap quá cao, một client có thể chiếm phần lớn global budget. Chọn cả hai dựa trên concurrency/workload, không giả định thuật toán mang tính fairness tuyệt đối.

### 21.4. Không tối ưu chỉ theo tổng Mbps

Một dịch vụ RPC nhỏ/latency-sensitive thường không phù hợp nếu mọi frame bị xếp sau file download lớn. Cần traffic classes/priority hoặc tách Channels/endpoints, nhưng phải tránh stack nhiều shaping handlers trong cùng pipeline mà không hiểu ngữ nghĩa. Đo p95/p99 của các loại request khác nhau.

### 21.5. Tác động đến CPU và GC

Per-Channel shaping tạo counters/tasks/queue state cho mỗi Channel, global shaping tạo shared accounting. Khi số connections lớn, theo dõi scheduling overhead, heap/direct memory, GC pause, EventLoop lag. Đừng tăng concurrent connections vô hạn chỉ vì byte throughput đã được cap.


## 22. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Limit đặt 64 KiB/s mà thấy 64 MiB/s | Nhầm đơn vị/handler không đo đúng ByteBuf | bytes/s, pipeline order, size accounting |
| Giới hạn từng Channel có tác dụng nhưng tổng vượt rất cao | Chỉ dùng ChannelTrafficShapingHandler | Dùng Global/GlobalChannel shared |
| “Global” không có tác dụng chung | Mỗi Channel tạo Global handler riêng | Một instance sharable cho mọi Channels |
| Lỗi share handler hoặc state lẫn giữa clients | Reuse ChannelTrafficShapingHandler | New handler per Channel |
| GlobalChannel xếp cùng ChannelTraffic | Nhiều lớp shaping tương tác | Một chiến lược mỗi pipeline |
| Shaping không tác dụng với DTO | Handler thấy type chưa encode, size=-1 | Đặt sau outbound byte encoder |
| TrafficCounter thấp hơn NIC | TLS/TCP overhead/retransmission | Xác định layer đo và OS metrics |
| Counter cao nhưng client nhận ít | Write queue, kernel/socket hoặc disconnect | Peer throughput, queue, failed writes |
| Tốc độ đo có burst ngắn | Chunk lớn/check interval/maxTime | Benchmark khoảng dài, chia chunk |
| Latency p99 tăng sau bật shaping | Queueing/delay có chủ ý hoặc overload | Queue wait, response SLA, bandwidth tier |
| OOM dù đã bật writeLimit | Producer vẫn write vô hạn | Hard quota + isWritable/resume |
| Channel luôn unwritable | Queue lớn, shaper delay hoặc watermark | Outstanding writes, queueSize, futures |
| Channel không đọc nữa | AUTO_READ pause bị giữ | Điều phối pause reasons/resume |
| Client timeout dù server không lỗi | Bandwidth quá thấp so với deadline | Tính transfer time, điều chỉnh SLA |
| ByteBuf leak sau client disconnect | Retain chưa release/cancel fail | Future cleanup, leak detector |
| FileRegion rất lớn làm bursts | Granularity quá thô | Chunk streaming và size budget |
| Traffic shaping bị bỏ qua bởi gzip/HTTP2 | Shape ở sai tầng | Pipeline order/codec composition |
| 429/503 vẫn không ngăn flood | Chỉ cap bytes, không cap request rate | Per-principal request limiter |
| Một user chiếm cả global cap bằng nhiều Channels | Per-Channel không phải per-user | Admission/identity quota |
| Executor không dừng sau shutdown | Quên scheduler.shutdown() | Shared handler lifecycle |
| Runtime đổi limit mà queue cũ vẫn chậm | Existing scheduled tasks best effort | Quan sát drain/độ trễ hiệu lực |
| CPU tăng mạnh vì accounting | Interval quá thấp, quá nhiều channels | Profile scheduler/task overhead |
| HTTP/2 stream khác bị chậm theo | Parent connection shaping, shared queue | Per-stream flow control/priority |
| Slow client vẫn giữ connection mãi | Thiếu idle/deadline timeout | End-to-end timeout |
| Test EmbeddedChannel PASS nhưng mạng thật FAIL | Không có TCP/TLS/kernel/peer | Integration tests, real timing |

### 22.1. Phân biệt ba nhóm nguyên nhân

```text
Không shape được:
  wrong handler scope, wrong pipeline position,
  msg size unknown, zero limit, wrong units

Shape được nhưng hệ thống quá tải:
  unbounded producer, queues, pending writes,
  missing admission/timeout, too many connections

Shape được nhưng latency quá cao:
  bandwidth quá thấp, chunk quá lớn,
  checkInterval/maxTime, fairness/queueing
```

Đừng “sửa” throughput quá thấp bằng cách vô hiệu traffic shaping ngay lập tức nếu nguyên nhân là user quota bị cấu hình quá chặt. Ngược lại, đừng chỉ tăng `setMaxWriteSize` khi queue đã tràn vì producer không tôn trọng backpressure; đó là cách làm OOM đến muộn hơn.

## 23. Checklist trước khi triển khai production

Bảng sau là mẫu review cần được điền bằng cấu hình thực và kết quả test.

| Kiểm tra | PASS khi | Bằng chứng |
| --- | --- | --- |
| Traffic scope | Biết rõ per Channel/global/per user | ADR/config |
| Units | bytes/s và milliseconds được quy đổi đúng | Unit tests/config validation |
| Handler instance | Per-channel tạo riêng, global shared | Pipeline inspection |
| Pipeline order | Shaper nhìn thấy bytes ở layer mong muốn | ByteBuf tests |
| TLS/compression | Counter layer được mô tả đúng | Integration metrics |
| Memory hard cap | Có admission/reservation trước enqueue | Load/overload test |
| Writability | Producers pause/resume đúng | channelWritabilityChanged test |
| AUTO_READ | Không có controller bật đọc trái policy | Pause reason tests |
| Read/Write limits | Hai chiều độc lập và có thể disable | Functional tests |
| Chunk sizes | Không gây bursts/latency quá mức | Benchmark |
| Global fairness | Nhiều connections không phá SLO | Multi-client test |
| User fairness | Một user nhiều Channels không bypass | Per-user quota test |
| Frame/body limit | Reject oversized input | Negative tests |
| CPU | Không chặn EventLoop, accounting bounded | Profiling |
| Scheduler lifecycle | release rồi shutdown executor đúng | Shutdown test |
| ByteBuf ownership | Không leak/double-release | Leak detector/EmbeddedChannel |
| Timeout | SLA phù hợp thời gian shaping | Latency tests |
| Retries/cancellation | Không tạo retry storm/queue leak | Fault injection |
| Observability | Đo queue, bytes/s, p99, memory, errors | Dashboard/alerts |
| Rollback | Có feature flag và rollback plan | Canary drill |

### 23.1. Mẫu cấu hình có thể review

```yaml
# VÍ DỤ TÀI LIỆU: không phải file cấu hình sẵn của Netty.
trafficShaping:
  mode: GLOBAL_CHANNEL
  writeGlobalBytesPerSecond: 524288
  readGlobalBytesPerSecond: 262144
  writeChannelBytesPerSecond: 65536
  readChannelBytesPerSecond: 32768
  checkIntervalMillis: 1000
  maxWriteDelayMillis: 2000
  maxQueuedWriteSignalBytes: 262144
  maxGlobalQueuedWriteSignalBytes: 2097152

applicationLimits:
  maxFrameBytes: 65536
  maxPendingOutboundBytesPerChannel: 131072
  maxInflightJobsPerChannel: 4
  maxConcurrentChannels: 1000
  requestDeadlineMillis: 30000
```

Những tên YAML này là tên **ứng dụng tự định nghĩa**, không phải config key của Netty. Phải viết code đọc/validate và áp vào handler; không được giả định chỉ tạo file này là Netty đã bật shaping.

### 23.2. Rollout và rollback

1. Đo baseline trước khi bật: throughput, latency, queues, direct memory.
2. Bật chỉ trên staging và một canary nhỏ.
3. Kiểm tra một client, nhiều client, slow reader, disconnect giữa delayed write.
4. Chú ý p99 latency và request deadline, không chỉ aggregate bytes/s.
5. Đặt alert khi queue growth, writability pressure và write future delays kéo dài.
6. Tăng dần traffic nếu không có regression về memory/CPU.
7. Nếu cần rollback, đổi config theo policy; nhớ các scheduled writes cũ có thể còn delay, không xóa queue/buffers vô điều kiện.
8. Khi tắt service, drain/close Channels rồi release shared handler và shutdown executor.

## 24. Bài tập thực hành

**Bài 1 — Phân biệt cơ chế.** Cho bốn yêu cầu: 20 requests/s/user, 64 KiB/s/connection, 10 connections/user và 128 KiB pending output. Chọn đúng rate limiter, traffic shaping, admission và byte reservation cho từng yêu cầu.

**Bài 2 — Chọn handler.** Một TCP server có 100 clients, mong tổng ≤ 1 MiB/s và từng client ≤ 128 KiB/s. Chọn một Netty traffic shaping handler thích hợp và giải thích tại sao không dùng một trăm global handlers.

**Bài 3 — Units.** Chuyển 10 Mbit/s sang bytes/s và MiB/s, làm rõ overhead TCP/TLS khiến NIC throughput không trùng Netty payload counter.

**Bài 4 — Zero limit.** Dùng `ChannelTrafficShapingHandler(writeLimit=0,readLimit=0)` và xác minh không có giới hạn tốc độ nhưng framing/echo vẫn đúng.

**Bài 5 — Pipeline order.** Vẽ inbound/outbound paths của `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender` và shaper để đếm framed ByteBuf bytes. Giải thích vì sao outbound handler order ngược với inbound.

**Bài 6 — Netty server.** Chạy `ShapedFramedTcpServer`, thêm metrics `traffic.queuesSize()` và `lastWriteThroughput()`, quan sát khi client gửi tuần tự.

**Bài 7 — Multi-client.** Tạo 2, 10, 100 clients vào cùng server; so sánh per-channel throughput, total throughput, queue và latency.

**Bài 8 — Slow receiver.** Cho client đọc chậm hoặc tạm dừng đọc; xác nhận producer không vượt hard pending byte cap, write futures fail/cleanup khi Channel đóng.

**Bài 9 — TrafficCounter.** So sánh `lastWriteThroughput()` với byte thật peer nhận được; lý giải sai khác do TCP/TLS/framing và checkInterval.

**Bài 10 — Best effort config.** Trong khi có queued writes, thay `configure(...)` và `configureChannel(...)`. Quan sát thời gian hiệu lực và chứng minh scheduled writes cũ có thể giữ delay trước đó.

**Bài 11 — Buffer size.** So sánh shaping cho 1 KiB, 16 KiB, 256 KiB, 4 MiB message ở cùng byte/s. Đo burst, queue delay và p99.

**Bài 12 — ByteBuf ownership.** Thay `msg.retainedDuplicate()` bằng `msg` không retain trong `SimpleChannelInboundHandler`, dùng test/leak detector tìm lỗi, sau đó sửa đúng.

**Bài 13 — Overload policy.** Khi Channel unwritable, so sánh ba giải pháp: pause producer, trả lỗi/close, drop best-effort telemetry. Chỉ dùng giải pháp phù hợp semantics.

**Bài 14 — AUTO_READ.** Viết một coordinator cho hai reasons: traffic shaping read suspension và application queue full. Bảo đảm không bật đọc khi một reason còn active.

**Bài 15 — HTTP/2.** Một connection có ba HTTP/2 streams với deadline khác nhau; mô tả vì sao parent channel bandwidth cap không bảo đảm fairness và cách thêm stream-level policy.

**Bài 16 — WebSocket.** Một user mở nhiều connections và gửi message nhỏ liên tục. Chứng minh per-Channel bytes/s không đủ để chống message-rate flood.

**Bài 17 — TLS và compression.** Đặt shaper trước/sau `SslHandler` trong lab; phân tích counter thấy dữ liệu nào và risk khi delay handshake. Thử response gzip và so sánh bytes sau nén.

**Bài 18 — Global across pods.** Có ba server instances mỗi instance 1 MiB/s global cap. Thiết kế quota server- hoặc gateway-wide khi yêu cầu tổng cluster chỉ 1 MiB/s.

**Bài 19 — Cleanup.** Đóng Channel giữa delayed write; xác nhận future completion, ByteBuf release, không còn task leak. Shutdown global handler và scheduler đúng thứ tự.

**Bài 20 — Dịch vụ có SLA.** Với response 2 MiB, per-Channel limit 64 KiB/s và deadline 10 giây, giải thích vì sao không thể đáp ứng SLA và đề xuất policy khác.

**Bài 21 — Security.** Thiết kế limits cho tiny-message flood, compressed body expansion, many-connections attack và slow client; chỉ ra shaping giải quyết được phần nào.

**Bài 22 — Dashboard.** Thu thập throughput, queues, pending bytes, active channels, unwritable duration, memory, p99 latency và rejects; định nghĩa cảnh báo queue growth trước OOM.

## 25. Câu hỏi tự kiểm tra

1. Traffic shaping khác backpressure ở điểm gì?
2. `Channel.isWritable()` có phải hard bandwidth limiter không?
3. `writeLimit` và `readLimit` đo theo bytes/s hay bits/s?
4. `checkInterval` là chu kỳ thống kê hay sliding-window hard limit?
5. `maxTime` có giống application request timeout không?
6. `writeLimit=0` có nghĩa dừng hoàn toàn write không?
7. Khi nào chọn `ChannelTrafficShapingHandler`?
8. Vì sao một `ChannelTrafficShapingHandler` không được chia sẻ cho nhiều Channels?
9. `GlobalTrafficShapingHandler` giới hạn một JVM hay toàn cluster?
10. Khi nào nên dùng `GlobalChannelTrafficShapingHandler`?
11. Vì sao không nên stack thêm per-Channel handler trong pipeline GlobalChannel?
12. Vì sao shaper phải nhìn thấy `ByteBuf` thay vì POJO chưa encode?
13. `ByteBufHolder` và `FileRegion` có được tính size không?
14. LengthFieldPrepender đi trước hay sau shaper trên outbound để tính frame header bytes?
15. Vì sao TCP payload bytes khác TLS on-wire bytes?
16. `setMaxWriteSize` có ngăn application write thêm một cách cứng không?
17. Vì sao một server vẫn OOM dù đã có writeLimit nhỏ?
18. `channelWritabilityChanged` cần làm gì với streaming producer?
19. Điều gì xảy ra nếu producer không resume khi Channel writable trở lại?
20. Vì sao tắt/bật `AUTO_READ` cần phối hợp giữa nhiều controllers?
21. Tại sao read shaping không thay frame/body size limit?
22. Write future thành công có chứng minh peer xử lý message không?
23. Vì sao phải retain inbound ByteBuf trước khi chuyển outbound qua async pipeline?
24. Khi nào gọi `release()` trên global shaping handler?
25. Handler `release()` có tự shutdown scheduler không?
26. `TrafficCounter.lastWriteThroughput()` đo chính xác byte nào?
27. Vì sao nên đo queued bytes, pending messages và memory cùng throughput?
28. Tại sao hai client có cùng per-channel cap vẫn không chắc được công bằng?
29. Một user có 20 Channels có thể vượt per-user quota như thế nào?
30. EmbeddedChannel có thể chứng minh bandwidth đạt chính xác 64 KiB/s trên NIC không?
31. Khi nào cần giữ error/reject thay vì tiếp tục delay dữ liệu?
32. HTTP/2 stream flow control khác parent Channel shaping như thế nào?
33. Đặt shaper trước TLS handshake có rủi ro gì?
34. Với response 8 MiB và limit 64 KiB/s, timeout 5 giây có khả thi không?
35. Những phép thử cleanup nào phải PASS trước khi production enable?

**Kết luận:** Các thành phần `ChannelTrafficShapingHandler`, `GlobalTrafficShapingHandler` và `GlobalChannelTrafficShapingHandler` cho phép Netty điều tiết **tốc độ byte đọc/ghi** ở scope connection hoặc global. Chọn handler và pipeline đúng, dùng đơn vị bytes/s, dự trù delay/burst và kiểm tra `TrafficCounter`. Quan trọng hơn, hãy phối hợp **hard application pending-byte budget**, `isWritable()`, read pause/resume, request/message rate limiting, concurrency caps, timeout và ByteBuf ownership. Một hệ thống chỉ đạt throughput limit nhưng queue/memory/latency tăng vô hạn vẫn là một hệ thống quá tải. Kiểm thử bằng `EmbeddedChannel` để xác minh wiring/timers/ownership, rồi dùng TCP/TLS integration tests và benchmark thực tế để đánh giá hiệu quả cuối cùng.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Traffic shaping package](https://netty.io/4.1/api/io/netty/handler/traffic/package-summary.html)
- [Netty 4.1 API — AbstractTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/AbstractTrafficShapingHandler.html)
- [Netty 4.1 API — ChannelTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/ChannelTrafficShapingHandler.html)
- [Netty 4.1 API — GlobalTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/GlobalTrafficShapingHandler.html)
- [Netty 4.1 API — GlobalChannelTrafficShapingHandler](https://netty.io/4.1/api/io/netty/handler/traffic/GlobalChannelTrafficShapingHandler.html)
- [Netty 4.1 API — TrafficCounter](https://netty.io/4.1/api/io/netty/handler/traffic/TrafficCounter.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelOutboundBuffer](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — LengthFieldPrepender](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Netty — New and noteworthy in 4.0](https://netty.io/wiki/new-and-noteworthy-in-4.0.html)
