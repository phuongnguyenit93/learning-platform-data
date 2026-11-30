# Backpressure là gì và điểm dữ liệu có thể tích tụ trong Netty

> **Chương:** Kiểm soát tải  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Xây dựng client/server mạng bất đồng bộ với Netty, sử dụng `Channel`, `EventLoop`, pipeline, codec, `ByteBuf` và các giao thức TCP/UDP, HTTP, WebSocket hoặc TLS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **backpressure** bằng tương quan giữa tốc độ tạo và tốc độ tiêu thụ dữ liệu.
2. Chỉ ra những nơi dữ liệu, tác vụ hoặc yêu cầu có thể **tích tụ** trong toàn bộ đường đi của một hệ thống Netty.
3. Phân biệt **backpressure**, **buffering**, **rate limiting**, **load shedding** và **flow control**.
4. Sử dụng đúng ý nghĩa của `Channel.isWritable()`, `WriteBufferWaterMark`, `channelWritabilityChanged()` và `AUTO_READ`.
5. Thiết kế các điểm chặn tải có giới hạn, xử lý dữ liệu khi đầy, tránh chặn `EventLoop` và quản lý vòng đời `ByteBuf`.
6. Đặt metric và kịch bản kiểm thử để phát hiện nơi nghẽn, kiểm chứng rằng bộ nhớ và độ trễ không tăng vô hạn.

## 2. Backpressure là gì?

**Backpressure** là cơ chế để phía tiêu thụ chậm báo ngược về phía sản xuất hoặc thành phần trước nó rằng **không nên tiếp tục đẩy dữ liệu với nhịp hiện tại**. Mục đích là giữ mức dữ liệu đang chờ trong giới hạn có thể quản lý.

Ví dụ: server nhận 1.000 sự kiện/giây, nhưng dịch vụ xử lý phía sau chỉ hoàn tất 400 sự kiện/giây. Nếu tất cả sự kiện vẫn được đưa vào một queue không giới hạn, backlog tăng thêm khoảng 600 sự kiện/giây.

```text
Nguồn tạo:     1.000 sự kiện/giây ──────────┐
                                             ├── Queue tăng
Bên tiêu thụ:    400 sự kiện/giây ──────────┘

Tăng backlog: 1.000 − 400 = 600 sự kiện/giây

Sau 20 giây, nếu tốc độ không đổi và queue ban đầu trống:
600 × 20 = 12.000 sự kiện chờ
```

Nếu mỗi sự kiện chiếm 2 KiB payload, riêng lượng payload phát sinh thêm đã khoảng **23,4 MiB**, chưa tính metadata Java object, buffer, TLS, TCP và bộ nhớ khác.

Một cách biểu diễn gần đúng cho khoảng thời gian `Δt`:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Trong đó `Q` là lượng đang chờ, `λ` là tốc độ đầu vào và `μ` là tốc độ tiêu thụ. Khi `λ > μ` liên tục, queue không giới hạn sẽ tăng mãi. Khi tốc độ dao động theo thời gian, cần xét tích lũy theo từng khoảng và tác động của burst.

**Buffering** có thể hấp thụ burst ngắn. **Backpressure** là tín hiệu và hành động giúp hệ thống *điều chỉnh lượng dữ liệu được đưa vào*, tránh dùng buffer như nơi lưu giữ vô hạn.

### 2.1. Ba trạng thái cần phân biệt

| Tình huống | Biểu hiện | Hành động phù hợp |
| --- | --- | --- |
| Burst ngắn | Queue tăng rồi giảm nhanh | Dùng bộ đệm **hữu hạn** để hấp thụ |
| Quá tải kéo dài | Queue và độ trễ tăng liên tục | Điều tiết producer, từ chối tải hoặc giảm dữ liệu |
| Consumer dừng hẳn | Không còn tiến độ, dữ liệu tồn đọng | Timeout, cắt kết nối, failover hoặc chuyển hướng xử lý |

Nếu producer không thể giảm tốc, backpressure vẫn cần được kết hợp với một chính sách **khi đầy**: từ chối, bỏ dữ liệu không quan trọng, gộp cập nhật, chuyển sang nơi lưu bền vững hoặc ngắt kết nối theo yêu cầu nghiệp vụ.

## 3. Dữ liệu có thể tích tụ ở đâu trong một ứng dụng Netty?

Netty hoạt động bất đồng bộ, nhưng bất đồng bộ **không đồng nghĩa không dùng bộ đệm**. Dữ liệu có thể dồn lại ở nhiều tầng, kể cả ở nơi ứng dụng không trực tiếp nhìn thấy.

```mermaid
flowchart TD
    A[Client / Producer] --> B[TCP receive buffer của OS]
    B --> C[Netty inbound - ByteBuf / decoder cumulation]
    C --> D[Handler / queue tác vụ EventLoop]
    D --> E[Queue worker / DB / broker]
    E --> F[Ứng dụng tạo phản hồi]
    F --> G[Queue outbound của ứng dụng]
    G --> H[Netty ChannelOutboundBuffer]
    H --> I[TLS và TCP send buffer]
    I --> J[Client tiêu thụ dữ liệu]
    K[Quá tải ở bất kỳ khâu nào] -. tăng lượng chờ upstream .-> C
    K -. tăng độ trễ upstream .-> G
```

Sơ đồ mô tả các *khả năng* có thể xảy ra. Không phải mọi dịch vụ đều có đầy đủ các queue, và TLS không phải lúc nào cũng tạo một queue tách biệt; vị trí đệm chính xác phụ thuộc pipeline, transport và cấu hình.

### 3.1. Bản đồ các điểm tích tụ

| Điểm tích tụ | Vì sao xuất hiện? | Dấu hiệu/giới hạn nên kiểm tra |
| --- | --- | --- |
| **TCP receive buffer của OS** | Ứng dụng đọc socket chậm | Tốc độ read, TCP receive window, socket buffer |
| **Inbound `ByteBuf`/decoder cumulation** | Chưa đủ byte để giải mã frame hoặc consumer xử lý chậm | Dung lượng cumulation, giới hạn frame/message |
| **Aggregator** (HTTP/WebSocket) | Ghép nhiều chunk/frame thành message | `maxContentLength`; số kết nối đang ghép |
| **EventLoop task queue** | Tạo tác vụ nhanh hơn EventLoop xử lý | Độ trễ task, số tác vụ chờ, thời gian EventLoop bị chiếm |
| **Executor/worker queue** | Công việc blocking/CPU nặng đẩy sang thread pool | Queue length, active threads, rejection count |
| **DB/broker/service phụ thuộc** | Phụ thuộc hoàn thành yêu cầu chậm | In-flight request, connection pool, timeout, retry backlog |
| **Queue ứng dụng theo channel** | Dữ liệu chờ được phép ghi | Byte count, item count, tuổi message, drop/reject |
| **Netty outbound buffer** | `write()` nhanh hơn transport có thể gửi | `isWritable()`, `bytesBeforeWritable()`, high/low watermarks |
| **TLS/encoder buffer** | Chuyển đổi dữ liệu có thể giữ thêm bộ nhớ | Áp lực bộ nhớ, kích thước bản ghi, cấu hình handler |
| **TCP send buffer của OS** | Mạng hoặc peer đọc chậm | Socket buffer, throughput, retransmission, RTT |
| **Client downstream** | Client render, lưu trữ hoặc đọc socket chậm | Client ACK, application lag, disconnect |

Một số queue trong bảng do **Netty** quản lý, một số do **ứng dụng**, hệ điều hành hoặc dịch vụ phụ thuộc quản lý. Không có một công tắc Netty duy nhất tự giới hạn tất cả.

### 3.2. Vì sao chỉ theo dõi heap là chưa đủ?

- `ByteBuf` có thể sử dụng **direct memory** ngoài Java heap.
- `ChannelOutboundBuffer` có thể giữ reference tới những object/`ByteBuf` đã được gửi qua `write()` nhưng chưa xử lý xong.
- SSL engine, allocator, socket buffer, worker queue và bộ nhớ của framework phụ thuộc có tiêu thụ tài nguyên riêng.
- Một hệ thống chưa tăng RAM mạnh vẫn có thể suy giảm vì **độ trễ queue** hoặc hàng nghìn task đang chờ.

Vì vậy hãy theo dõi **byte, số phần tử, tuổi phần tử và thời gian chờ** cho từng tầng, không chỉ đếm số request/giây.

## 4. Cơ chế backpressure khác nhau trên các tầng

| Cơ chế | Ai đưa tín hiệu? | Ai cần phản ứng? | Điều gì xảy ra nếu bỏ qua? |
| --- | --- | --- | --- |
| TCP flow control | Bên nhận TCP thông báo receive window | TCP sender | Hệ điều hành tiếp tục giới hạn cửa sổ, ứng dụng có thể tích tụ outbound |
| Netty outbound writability | `Channel.isWritable()` chuyển trạng thái | Producer/handler ghi vào channel | `write()` vẫn có thể được gọi, backlog Netty tăng |
| Netty inbound read control | Ứng dụng bật/tắt `AUTO_READ` hoặc gọi `read()` | Netty channel read loop | Khi giảm read, bytes vẫn có thể chờ trong TCP/OS và dữ liệu đã đọc |
| Demand của ứng dụng | Consumer cấp quota/credit/ACK | Producer upstream | Queue ứng dụng hoặc hệ thống trung gian phình ra |
| Queue bound + rejection | Ứng dụng áp giới hạn byte/count | Tầng nhận request/message | Nếu không có policy khi đầy, sinh lỗi hoặc mất dữ liệu không kiểm soát |

**Backpressure là end-to-end khi tín hiệu quay được tới nơi tạo ra tải.** Nếu bạn chỉ chặn đọc ở một channel nhưng producer upstream tiếp tục đẩy message vào executor không giới hạn, dữ liệu chỉ chuyển sang tích tụ ở vị trí khác.

### 4.1. Phân biệt các khái niệm dễ nhầm

- **Backpressure:** điều tiết theo **khả năng tiêu thụ hiện tại**. Ví dụ: tạm dừng cấp message mới khi queue đang đầy.
- **Rate limiting:** đặt ngưỡng cố định hoặc theo chính sách, ví dụ 200 request/giây cho mỗi API key; giúp bảo vệ tải nhưng không tự theo sát consumer lag.
- **Buffering:** giữ dữ liệu tạm thời để cân bằng burst; nếu không giới hạn thì nguy hiểm.
- **Load shedding:** cố ý từ chối hoặc bỏ một phần tải để bảo vệ hệ thống khi quá sức.
- **Flow control:** cơ chế quản lý lượng dữ liệu đang truyền hoặc cho phép gửi, như TCP receive window hoặc HTTP/2 flow-control window.

Các cơ chế bổ sung cho nhau: có thể dùng rate limit ở đầu vào, backpressure ở pipeline, queue hữu hạn và load shedding khi chạm giới hạn.

## 5. Backpressure hướng outbound: Netty ghi nhanh hơn mạng

Giả sử một `Channel` dùng `writeAndFlush()` liên tục gửi dữ liệu tới client có mạng yếu. Việc ghi có thể được đưa vào hàng đợi outbound của Netty; `ChannelFuture` là kết quả của write bất đồng bộ, **không phải ACK nghiệp vụ từ phía client**.

Netty dùng `WriteBufferWaterMark` để xác định khi nào channel được xem là writable. Hai mức high/low tạo hysteresis:

```text
Pending bytes
    ^
256K|           /─────  Channel báo unwritable
    |          /
    |         /
 64K|         \__________  Khi giảm dưới low, writable lại
    +----------------------------------------------> thời gian

High watermark: tín hiệu nên ngừng đưa thêm dữ liệu
Low watermark: tín hiệu có thể tiếp tục đưa dữ liệu
```

Hình chỉ minh họa hướng biến động, không thể hiện chính xác mọi trường hợp truyền thực tế.

### 5.1. Cấu hình watermarks

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Khi cấu hình ServerBootstrap:
ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);

// Các thành phần group/channel/childHandler cần được
// cấu hình tiếp theo trong chương trình server hoàn chỉnh.
```

`childOption` áp dụng cho các channel con được accept từ server; không nhầm với `option` của listening/server channel. Có thể cấu hình trên một `Channel` cụ thể bằng `channel.config().setWriteBufferWaterMark(...)`.

Nhớ rằng:

1. `Channel.isWritable()` phản ánh khả năng ghi vào outbound buffer, có xét tới các điều kiện writable khác nếu được cấu hình.
2. Khi vượt **high watermark**, Netty có thể đánh dấu channel **unwritable**; khi pending bytes giảm dưới **low watermark**, có thể writable lại.
3. **Watermark không phải hard cap.** Có thể tiếp tục gọi `write()` khi channel unwritable; một lần write lớn cũng có thể vượt ngưỡng.
4. Không nên giả định pending bytes đo **toàn bộ** RAM của một connection: dữ liệu ở queue ứng dụng, TLS, kernel hoặc client không được tính đầy đủ vào đây.

### 5.2. Nhận tín hiệu và điều tiết producer

Ví dụ một handler báo dừng/tiếp tục cho một nguồn phát gắn riêng với channel:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

interface MessageSource {
    void pause();
    void resume();
}

final class OutboundPressureHandler extends ChannelInboundHandlerAdapter {
    private final MessageSource source;

    OutboundPressureHandler(MessageSource source) {
        this.source = source;
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        if (ctx.channel().isWritable()) {
            source.resume();
        } else {
            source.pause();
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        source.pause();
        ctx.fireChannelInactive();
    }
}
```

Ví dụ tập trung vào **tín hiệu**. `MessageSource.pause()/resume()` phải được triển khai không blocking, có khả năng giới hạn những message đã được chấp nhận, và tuân theo luồng sở hữu trạng thái. Một channel tạm unwritable **không có nghĩa** phải dừng tất cả client khác. Nếu nguồn phát dùng chung cho nhiều channel, cần điều phối nhu cầu trên từng subscriber.

Điểm thường bị quên: khi `pause()` được gọi, producer có thể đã gửi thêm một số task/message đang trên đường tới handler. Tín hiệu dừng không tự hủy các message đó. Ứng dụng phải có **quota ở bước tiếp nhận**, trước khi enqueue thêm tác vụ.

### 5.3. Hàng đợi riêng của ứng dụng vẫn cần giới hạn

Nếu channel đang unwritable, bạn có thể giữ message ở hàng đợi tạm của ứng dụng, nhưng đặt đồng thời:

- **Giới hạn byte:** ngăn vài message lớn làm đầy bộ nhớ.
- **Giới hạn số item:** ngăn hàng trăm nghìn message nhỏ tạo overhead object.
- **Giới hạn độ tuổi/độ trễ:** tránh gửi thông tin quá cũ, nhất là với dữ liệu trạng thái thời gian thực.
- **Chính sách đầy:** fail fast, đóng client chậm, drop hoặc coalesce theo **đơn vị message nghiệp vụ** nếu được phép, hoặc chuyển việc xử lý sang lưu trữ bền vững.

Đừng đặt queue vô hạn *trước* `EventLoop.execute(...)` rồi mới kiểm tra quota khi task chạy: EventLoop task queue đã có thể phình ra trước khi code kiểm tra được thực thi. Nếu nhận từ nhiều luồng, cần áp quota tại bước admission **trước khi schedule**, và trả quota khi hoàn tất/hủy.

## 6. Backpressure hướng inbound: ứng dụng xử lý chậm hơn dữ liệu đọc vào

Netty có chế độ `AUTO_READ` của `ChannelConfig`. Khi tự động đọc được bật, Netty tiếp tục chủ động đọc dữ liệu từ transport theo cơ chế của channel. Khi ứng dụng không còn chỗ xử lý inbound, có thể tạm ngừng auto-read.

```java
// Khi downstream quá tải:
ctx.channel().config().setAutoRead(false);

// Sau khi downstream đã hồi phục:
ctx.channel().config().setAutoRead(true);
```

**Hiểu đúng giới hạn của thao tác này:**

- `setAutoRead(false)` làm giảm hoặc ngừng **những lần read mới do Netty chủ động thực hiện**, không xóa những `ByteBuf` hoặc message đã được giải mã và đang nằm trong pipeline.
- Dữ liệu có thể tiếp tục đến và chờ trong **TCP receive buffer** của hệ điều hành; những lần read đang diễn ra cũng có thể hoàn tất.
- Các giao thức có heartbeat, control frame hoặc timeout vẫn cần chiến lược xử lý thích hợp, vì tắt đọc quá lâu có thể ảnh hưởng kết nối.
- Bật/tắt `AUTO_READ` cho inbound **không trực tiếp ngăn producer gửi outbound** ở kết nối đó.
- Với UDP, không có TCP receive window để tự làm chậm sender; receiver cần giới hạn lưu lượng hoặc thực hiện điều tiết ở giao thức ứng dụng khi có thể.

### 6.1. Minh họa với queue công việc

Giả sử một handler nhận các request, chuyển sang worker pool để xử lý. Khi số công việc đang chờ vượt ngưỡng cao, tạm ngừng đọc. Khi giảm xuống dưới ngưỡng thấp, tiếp tục:

```text
Inbound request
     |
     v
Kiểm tra quota / queue bounded
     |
     +-- nếu chờ >= HIGH -> setAutoRead(false)
     |
     v
Executor có số thread và queue hữu hạn
     |
     v
Xử lý xong -> trả quota
     |
     +-- nếu chờ <= LOW -> setAutoRead(true)
```

Hai mốc high/low giảm việc bật/tắt liên tục. Mọi cập nhật trạng thái channel nên được đưa về `EventLoop` của channel:

```java
void resumeReads(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            ctx.channel().config().setAutoRead(true);
        }
    });
}
```

Đây là ví dụ **một thao tác riêng lẻ**, không phải một bộ điều tiết hoàn chỉnh. Trong hệ thống thật, chỉ bật lại khi số công việc chờ đã giảm đủ và trạng thái được cập nhật đồng bộ. Nếu dùng `ctx.read()` để chủ động đọc từng đợt, cần duy trì logic cấp quyền đọc nhất quán, tránh gọi liên tục khi không còn quota.

### 6.2. Tích tụ bên trong decoder và aggregator

Một TCP read có thể chỉ chứa **một phần** của frame. `ByteToMessageDecoder` và các codec tương tự có thể giữ byte chưa đủ điều kiện giải mã ở một vùng cumulation. Nếu peer gửi dữ liệu không hoàn chỉnh hoặc cố tình kéo dài một frame, vùng này và số connection đang chờ có thể trở thành gánh nặng.

Các biện pháp cần cân nhắc theo giao thức:

- Giới hạn **frame length**, kích thước message và số byte tối đa trước khi hoàn tất decode.
- Đặt timeout cho handshake/đọc message nếu giao thức và nhu cầu cho phép.
- Với HTTP/WebSocket, phân biệt giới hạn **mỗi frame** với giới hạn **message sau aggregation**.
- Đừng tự xây decoder giữ toàn bộ byte đến vô hạn chỉ vì chưa thấy delimiter.
- Xử lý lỗi khung dữ liệu không hợp lệ, dữ liệu vượt giới hạn và connection bị đóng giữa chừng; dọn các buffer còn giữ.

Không có một giá trị “max frame” phù hợp cho mọi dịch vụ: lệnh điều khiển 2 KiB và truyền file 100 MiB cần chính sách khác nhau.

## 7. EventLoop và thread pool: nơi backlog dễ bị bỏ sót

Một `EventLoop` thường phục vụ nhiều channel. Nếu handler thực hiện thao tác blocking như đọc file, truy vấn DB đồng bộ, `Thread.sleep()` hoặc chờ `Future.sync()`, các channel khác cùng EventLoop cũng bị chậm.

```mermaid
flowchart LR
    A[Channel A] --> EL[EventLoop]
    B[Channel B] --> EL
    C[Channel C] --> EL
    EL --> H[Handler xử lý lâu]
    H --> Q[Task mới phải chờ]
    Q --> L[Độ trễ cho nhiều channel]
```

**Lỗi điển hình:** “Đã đưa xử lý nặng sang executor nên Netty không bị chặn nữa”. Nếu executor có queue vô hạn, backlog chỉ chuyển từ EventLoop sang executor, tiếp tục tăng RAM và latency.

Với worker pool, cần:

1. Số worker tối đa hợp lý và **queue hữu hạn**.
2. Giới hạn in-flight theo channel, theo tenant hoặc toàn service.
3. Chính sách `RejectedExecutionException`: phản hồi quá tải, tạm ngừng đọc hoặc từ chối yêu cầu theo giao thức.
4. Ghi nhận thời gian chờ queue, thời gian xử lý, tỷ lệ timeout và số yêu cầu bị từ chối.
5. Trả tín hiệu hoàn tất về `EventLoop` mà không truy cập trạng thái channel dùng chung theo cách thiếu đồng bộ.

Các cuộc gọi bất đồng bộ tới database, cache hoặc HTTP service khác cũng có thể tạo **in-flight requests** vô hạn nếu liên tục khởi tạo khi downstream chưa trả lời. “Async” chỉ tránh chặn thread; nó không tự giới hạn số request đang bay.

## 8. Quyền sở hữu ByteBuf khi dữ liệu phải chờ

`ByteBuf` của Netty thường sử dụng **reference counting**. Backpressure làm message sống lâu hơn, nên lỗi sở hữu bộ nhớ dễ lộ ra.

Ví dụ với `SimpleChannelInboundHandler<ByteBuf>` (chế độ tự release mặc định), inbound buffer được tự release khi `channelRead0()` kết thúc. Nếu muốn chuyển dữ liệu cho một tác vụ bất đồng bộ, bạn phải sao chép hoặc **retain** đúng cách:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class AsyncByteBufHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor workerPool;

    AsyncByteBufHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
        ByteBuf retained = buf.retainedDuplicate();

        try {
            workerPool.execute(() -> {
                try {
                    // Consume data without modifying channel state directly.
                    process(retained);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Nếu task chưa được nhận, phải trả reference này.
            retained.release();
            throw rejected;
        }
    }

    private static void process(ByteBuf bytes) {
        // Xử lý dữ liệu minh họa; production cần giới hạn queue.
        int n = bytes.readableBytes();
        if (n < 0) throw new AssertionError();
    }
}
```

Mã trên chỉ minh họa nguyên tắc **retain trước khi bàn giao, release đúng một lần khi bên nhận xong**. Đối với `ByteBuf` chia sẻ underlying memory, `retainedDuplicate()` vẫn dùng chung dữ liệu vật lý: không sửa dữ liệu gốc sau khi giao. Ngoài ra, ví dụ chưa xây dựng quota cho executor; phải có bounded admission trước khi sử dụng trong hệ thống thật. Tránh chính sách `CallerRunsPolicy` khi công việc nặng có thể bị chạy ngay trên EventLoop.

Nếu thay bằng `ByteBuf.copy()` hoặc byte array được sao chép, bên nhận giữ bản sao độc lập nhưng trả thêm chi phí bộ nhớ. Khi gửi `ByteBuf` ra outbound, quyền sở hữu chuyển sang Netty sau `write()`; không tự `release()` đối tượng đã giao nếu Netty đang sở hữu nó.

## 9. Từ backpressure cục bộ đến điều tiết đầu cuối

Một chuỗi dịch vụ thường có nhiều tầng:

```text
Thiết bị IoT → Netty Gateway → Message Broker → Consumer → Database
                              └──────────────→ WebSocket clients
```

Nếu database chậm, worker queue dài lên. Nếu chỉ dừng consumer broker nhưng gateway vẫn publish với tốc độ cũ, broker có thể tích tụ dữ liệu. Nếu chỉ bật `AUTO_READ=false` ở gateway, thiết bị có thể bị giới hạn qua TCP, nhưng với UDP hoặc các thiết bị không hỗ trợ retry thì có thể mất dữ liệu.

Muốn có backpressure đầu cuối, cần xác định:

- **Ai có quyền giảm tải?** Client TCP, producer nội bộ, broker consumer hay một nguồn dữ liệu ngoài?
- **Tín hiệu gì truyền ngược?** `isWritable`, queue quota, credit, HTTP `429/503`, ACK ứng dụng, tạm ngừng consumer hoặc TCP flow control.
- **Giới hạn đến đâu?** Theo connection, theo người dùng, theo queue partition, theo node hay toàn cluster.
- **Khi nguồn không thể giảm?** Dùng bounded buffer, shedding, lưu bền vững hoặc đóng theo yêu cầu nghiệp vụ.
- **Khi hệ thống hồi phục?** Có ngưỡng low, cơ chế resume, kiểm tra thứ tự/duplicate, tránh bùng lại thành burst mới.

Với giao thức ứng dụng có ACK và sequence number, có thể cho producer giữ tối đa `N` message chưa được ACK. Tuy nhiên, ACK nghiệp vụ phải được định nghĩa rõ: xác nhận **đã nhận** không nhất thiết là **đã xử lý bền vững**.

### 9.1. Backpressure không giống nhau giữa TCP và UDP

| TCP | UDP |
| --- | --- |
| Có flow control dựa trên receive window | Không có flow control cấp transport tương đương |
| Bên gửi có thể bị chậm lại bởi peer/network | Datagram có thể bị drop khi receiver/OS quá tải |
| Cần giữ giới hạn outbound buffer của ứng dụng | Cần rate limiting, ứng dụng tự thiết kế ACK/credit nếu cần |
| Dòng byte liên tục, cần codec phân khung | Datagram có ranh giới gói, nhưng có giới hạn kích thước và nguy cơ mất gói |

Một server UDP không nên giả định rằng gọi `setAutoRead(false)` sẽ khiến bên gửi “tự giảm tốc”; sender có thể tiếp tục phát và datagram sẽ bị drop.

## 10. Quyết định policy theo loại dữ liệu

| Loại workload | Có được bỏ dữ liệu? | Chính sách khi nghẽn |
| --- | --- | --- |
| Chat, giao dịch, thao tác thay đổi trạng thái | Thường không được mất âm thầm | Queue hữu hạn, từ chối rõ ràng, lưu bền vững/ACK/replay nếu cần |
| Giá cổ phiếu, dashboard latest-state | Có thể gộp bản cũ | Coalesce theo key, gửi trạng thái mới nhất |
| Telemetry best-effort | Có thể lấy mẫu theo SLA | Sample/drop có metric; không làm đầy RAM |
| Truyền file, streaming có yêu cầu đầy đủ | Cần bảo toàn byte/thứ tự | Điều tiết chunk, giới hạn in-flight và timeout |
| Request API | Có thể từ chối khi quá tải | Hàng đợi hữu hạn, trả `429` hoặc `503` theo chính sách |

Không tự ý **drop một mảnh WebSocket continuation** trong message đang phân mảnh: hành động này có thể làm hỏng thông điệp. Chỉ drop/coalesce ở mức message ứng dụng theo quy tắc giao thức.

## 11. Quan sát nơi dữ liệu đang dồn

Metric phải giúp trả lời ba câu: **queue nào đang tăng, tăng bao lâu, và thành phần nào là nút thắt?**

| Nhóm metric | Ví dụ |
| --- | --- |
| Tốc độ | messages/sec, bytes/sec đầu vào và đầu ra |
| Queue | pending count, pending bytes, oldest item age, p95/p99 queue wait |
| Netty outbound | số channel unwritable, thời gian ở trạng thái unwritable, bytesBeforeWritable |
| Inbound/decoder | frame/message quá kích thước, channel tạm ngừng auto-read, read latency |
| EventLoop | task execution delay, task duration, CPU, event loop stall |
| Thread pool | active threads, queue length, rejection count |
| Dịch vụ phụ thuộc | in-flight requests, timeout, retry volume, connection pool saturation |
| Hệ thống | Java heap, direct memory, GC, RSS, TCP retransmission/RTT |
| Hành động điều tiết | pause/resume, drop/coalesce, slow-client disconnect, `429/503` |

Thay vì log liên tục mỗi message, nên gộp metric theo service, loại đường truyền hoặc nhóm client phù hợp để không tạo quá nhiều nhãn metric (cardinality).

### 11.1. Đọc dấu hiệu để tìm đúng điểm nghẽn

| Quan sát | Khả năng cần điều tra |
| --- | --- |
| Số channel unwritable tăng, queue outbound tăng | Mạng/peer chậm hoặc quá nhiều write |
| EventLoop delay tăng, throughput giảm | Handler blocking, CPU nặng, quá nhiều task |
| Worker queue dài, EventLoop bình thường | Worker pool hoặc dependency chậm |
| Decoder cumulation lớn, không phát sinh message | Khung dữ liệu chưa đủ, cấu hình frame length, slow sender |
| Hàng đợi broker tăng, Netty ingress bình thường | Consumer hoặc database phía sau chậm |
| Heap bình thường nhưng RSS/direct memory tăng | `ByteBuf` direct, native TLS/allocator hoặc resource leak |

Một metric riêng lẻ không đủ kết luận nguyên nhân. Kết hợp tốc độ vào/ra, queue depth và thời gian xử lý để phân biệt nguyên nhân và hậu quả.

## 12. Kiểm thử backpressure

`EmbeddedChannel` phù hợp để kiểm tra logic handler, thông điệp, `ByteBuf` ownership và tín hiệu writability trong phạm vi unit test. Tuy nhiên, tác động của TCP, socket send/receive buffer, TLS và đường mạng cần integration test bằng socket thật.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Consumer xử lý nhanh | Không pause bất thường, queue nhanh chóng về 0 |
| Consumer chậm liên tục | Queue chạm giới hạn và policy được kích hoạt |
| Burst đầu vào ngắn | Buffer hữu hạn hấp thụ rồi giảm sau burst |
| Channel chuyển `writable→unwritable→writable` | Producer pause/resume đúng, không tiếp tục tạo backlog vô hạn |
| `AUTO_READ=false` khi queue cao | Ứng dụng ngừng chủ động nhận thêm; đã nhận trước đó vẫn được xử lý/dọn |
| Task đang chờ rồi connection đóng | Hủy hoặc hoàn tất có kiểm soát, không rò `ByteBuf` |
| Executor từ chối task | Release reference/quota, trả lỗi hoặc load shedding phù hợp |
| Nhiều channel dùng một EventLoop | Một client chậm không làm tất cả channel ngừng tiến độ |
| Rút mạng hoặc peer dừng đọc | Outbound buffer/queue bị chặn bởi policy và có timeout/cleanup |
| Producer gửi nhanh hơn consumer hàng phút | Heap/direct memory và latency không tăng vô hạn |

Các kiểm thử nên có ít nhất một ca **quá tải kéo dài**; chỉ chạy một burst ngắn thường không bộc lộ queue không giới hạn.

## 13. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Async nên không tắc” | Queue bất đồng bộ vẫn phình to | Đặt quota in-flight và đo pending |
| Cứ gọi `writeAndFlush()` bất kể `isWritable()` | Backlog Netty tăng | Kiểm tra writable, pause producer và có queue bound |
| Chỉ đặt `WriteBufferWaterMark` | App queue vẫn vô hạn | Thêm giới hạn ở bước tiếp nhận |
| Tắt `AUTO_READ` để giải quyết outbound | Không trực tiếp giảm write từ producer khác | Điều tiết đúng nguồn phát outbound |
| Đẩy xử lý nặng sang thread pool không giới hạn | Backlog dời từ EventLoop sang worker queue | Queue hữu hạn, rejection policy |
| Không giới hạn decoder/aggregator | Client xấu hoặc frame rất lớn có thể dùng nhiều RAM | Giới hạn frame/message, timeout |
| Giữ `ByteBuf` mà không `retain()` | Use-after-release, lỗi reference count | Rõ ownership, retain/copy khi cần |
| `retain()` rồi không `release()` | Rò direct memory | Release trong mọi nhánh hoàn tất/hủy |
| Dùng queue vô hạn cho mỗi client | Một client chậm tiêu thụ RAM của toàn node | Limit per-client và global, drop/close/replay theo policy |
| Coi write future là ACK nghiệp vụ | Hiểu sai về giao hàng đáng tin cậy | Sequence và ACK ở tầng ứng dụng khi cần |

## 14. Quy trình thiết kế backpressure thực tế

1. **Vẽ đường đi của dữ liệu:** từ transport, decoder, handler, worker, dependency tới outbound. Ghi rõ mỗi queue và ai sở hữu nó.
2. **Đo tốc độ và trễ:** dữ liệu vào, ra, kích thước từng item, burst, độ trễ tối đa chấp nhận được.
3. **Đặt giới hạn ở mỗi điểm tiếp nhận:** byte, item, số request đang xử lý và, nếu cần, tuổi message.
4. **Định nghĩa phản ứng khi đầy:** pause, trả lỗi, drop/coalesce, store-and-forward, close; bảo đảm phù hợp semantics của dữ liệu.
5. **Truyền tín hiệu ngược càng xa càng tốt:** từ consumer về producer; dùng `isWritable`/`AUTO_READ` đúng hướng.
6. **Bảo vệ EventLoop và bộ nhớ:** không blocking; xử lý `ByteBuf`, task cancellation và cleanup đúng vòng đời.
7. **Kiểm thử quá tải và hồi phục:** xác minh không tích tụ vô hạn, dữ liệu quan trọng không mất âm thầm và hệ thống phục hồi bình thường.

Một cách tính ngân sách sơ bộ: nếu 10.000 kết nối đều có queue outbound ứng dụng tối đa 256 KiB, riêng phần quota lý thuyết đã khoảng **2,44 GiB**. Đây chưa phải mức trần tổng bộ nhớ, vì còn pending writes của Netty, object overhead, TLS, TCP và những buffer khác. Do đó phải giới hạn theo **từng connection** và theo **toàn node**.

## 15. Câu hỏi ôn tập

1. Nếu producer tạo 900 message/giây còn consumer xử lý 500 message/giây, queue sẽ tăng bao nhiêu message sau 30 giây khi chưa có điều tiết?
2. Vì sao giới hạn outbound bằng `WriteBufferWaterMark` không giới hạn được queue ứng dụng?
3. `Channel.isWritable() == false` có tự khiến mọi lệnh `write()` bị từ chối không?
4. Vì sao tắt `AUTO_READ` không giải quyết được một producer khác đang liên tục ghi outbound?
5. Khi chuyển `ByteBuf` từ `channelRead0()` sang executor, cần tuân thủ nguyên tắc sở hữu nào?
6. Khi EventLoop không bận nhưng worker queue đang tăng, nên kiểm tra thành phần nào?
7. Với dashboard chỉ cần trạng thái mới nhất, bạn có thể dùng chính sách nào khác với hệ thống giao dịch?
8. Vì sao phải thử nghiệm **quá tải kéo dài** ngoài kiểm thử burst ngắn?

## 16. Tài liệu tham khảo

- **Netty 4.1 API:** `Channel`, `ChannelConfig`, `ChannelOption`, `WriteBufferWaterMark`, `ChannelInboundHandler.channelWritabilityChanged`.
- **Netty 4.1 API:** `ByteBuf`, `ReferenceCountUtil`, `ByteToMessageDecoder`, `SimpleChannelInboundHandler`, `EmbeddedChannel`.
- **Reactive Streams specification:** cách consumer yêu cầu số phần tử có thể nhận qua cơ chế demand.
- **TCP flow control:** cơ chế receive window trong TCP; cần phân biệt giới hạn của transport và giới hạn queue ứng dụng.

> **Ghi nhớ:** Backpressure không phải là “queue lớn hơn”. Đây là thiết kế nhằm giữ **mỗi điểm tích tụ có giới hạn**, cung cấp tín hiệu giảm tải trở về upstream và có cách xử lý xác định khi consumer chậm hơn producer trong thời gian dài.
