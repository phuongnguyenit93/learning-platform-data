# Hàng đợi gửi trước khi kết nối và giới hạn tích tụ

## 1. Vấn đề: yêu cầu đến nhanh hơn tốc độ thiết lập kết nối

Một TCP client Netty được dùng để gửi sự kiện tới dịch vụ khác. Khi ứng dụng khởi động, `Bootstrap.connect(...)` đang thực hiện thao tác kết nối bất đồng bộ, nhưng các thread nghiệp vụ đã bắt đầu tạo request. Nếu client nhận 5.000 message/s và phải mất 3 giây mới thiết lập được kết nối, lượng công việc cần giữ lại có thể lên tới **15.000 message** trước khi gửi được byte nào.

Giả sử mỗi message chứa 8 KiB payload:

\[
15.000 \times 8\ \text{KiB} \approx 117{,}2\ \text{MiB}
\]

Đó mới chỉ là payload, chưa tính `byte[]`, object queue, `Promise`, `ByteBuf`, metadata, headers, TLS hoặc các bản sao phát sinh trong encoder. Nếu không đặt giới hạn, client có thể cạn bộ nhớ **trước khi TCP connect hoàn tất**.

Tình huống cũng xuất hiện khi:

- Server chậm accept hoặc mạng mất ổn định làm connect kéo dài.
- TCP đã connected nhưng **TLS handshake** hoặc **application handshake** chưa xong.
- Client đang retry với exponential backoff trong khi producer vẫn sinh dữ liệu.
- Connection đã active nhưng peer đọc chậm; outbound buffer vẫn tích tụ.
- Nhiều thread gọi API gửi liên tục nhanh hơn EventLoop có thể xử lý.

Chủ đề **“Hàng đợi gửi trước khi kết nối và giới hạn tích tụ”** thuộc chương **TCP client** của module **`RUNTIME_NETWORK_ENGINE_NETTY`**. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu **EventLoop, Channel, ChannelPipeline, codec và transport TCP/UDP**, đồng thời rèn kỹ năng quản lý **ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel** và **không chặn EventLoop**. Bài này tập trung vào thiết kế một cơ chế **admission control + bounded queue + readiness gate** cho TCP client, kết nối các nguyên tắc đó với Netty.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu **chưa được nhận vào client**, dữ liệu **đang chờ connect**, dữ liệu **đã gửi vào outbound pipeline** và dữ liệu **đã được peer xác nhận ở tầng ứng dụng**.
2. Giải thích tại sao **`ChannelFuture` của `connect()`** và `writeFuture` không tự cung cấp chính sách giới hạn hàng đợi.
3. Thiết kế **giới hạn theo số message, số byte, payload đơn lẻ và thời gian chờ**, kể cả khi nhiều producer chạy đồng thời.
4. Quyết định **reject, drop, coalesce, persist hoặc retry** khi queue đầy, theo yêu cầu nghiệp vụ.
5. Xây dựng **bounded pre-connect sender** chỉ drain sau connect thành công, hoặc sau TLS/application readiness nếu giao thức yêu cầu.
6. Kết hợp `Channel.isWritable()`, `WriteBufferWaterMark` và giới hạn in-flight để tránh dồn toàn bộ backlog vào Netty outbound buffer.
7. Quản lý ownership của `ByteBuf`, write failures, close, retry và shutdown mà không chặn EventLoop.
8. Kiểm thử queue đầy, connect failure, buffer ownership và kết nối thực bằng JUnit 5.

## 2. Bốn nơi khác nhau có thể tích tụ dữ liệu

Khi phân tích memory của TCP client, cần tách bốn tầng:

~~~mermaid
flowchart LR
    A["Business producers"] --> B["Admission gate"]
    B --> C["Pre-connect / not-ready queue"]
    C --> D["Netty ChannelOutboundBuffer"]
    D --> E["OS TCP send buffer"]
    E --> F["Network / server"]
    B -. "Reject when full" .-> G["Caller receives backpressure"]
~~~

| Nơi giữ dữ liệu | Ai kiểm soát? | Dữ liệu có thể đang ở trạng thái nào? |
| --- | --- | --- |
| **Producer / caller** | Mã nghiệp vụ | Request chưa được client chấp nhận |
| **Hàng đợi ứng dụng** | Bounded sender của chúng ta | Đã được nhận, đang chờ connect/TLS/READY/writable |
| **Netty outbound buffer** | `Channel` và outbound handlers | Đã chuyển ownership cho Netty, đang chờ ghi/flush |
| **Socket/kernel buffers** | TCP stack của hệ điều hành | Byte đã được hệ thống chấp nhận gửi nhưng peer chưa chắc xử lý |

Ngoài ra còn có **task queue của EventLoop**. Nếu mỗi lệnh `send()` lập tức tạo một `byte[]` rồi gọi `eventLoop.execute(...)` mà không có admission control trước đó, hàng triệu Runnable có thể tích tụ *trước cả khi được đưa vào bounded queue*. Đây là bẫy quan trọng: **giới hạn mỗi `ArrayDeque` chưa đủ nếu đường đưa công việc vào EventLoop vẫn không giới hạn**.

### Không nhầm “sent” với “delivered”

Một message có thể đi qua các mốc:

~~~text
CREATED
  -> ADMITTED            được client nhận vào budget
  -> QUEUED              đợi kết nối hoặc khả năng gửi
  -> SUBMITTED           đã write vào Netty outbound pipeline
  -> LOCAL_WRITE_DONE    writeFuture success
  -> REMOTE_ACKED        ứng dụng peer xác nhận, nếu protocol có ACK
~~~

**`LOCAL_WRITE_DONE` không đồng nghĩa `REMOTE_ACKED`.** Nếu client rớt kết nối sau write success nhưng trước response, client không thể tự biết chắc server đã xử lý request. Trường hợp này cần **request ID**, timeout, tính idempotent hoặc idempotency key tùy nghiệp vụ.

## 3. Có nên gọi `channel.writeAndFlush` trước khi connect xong?

Ví dụ không an toàn:

~~~java
ChannelFuture connecting = bootstrap.connect(host, port);
Channel channel = connecting.channel();

// Sai về mặt thiết kế: chưa quan sát kết quả connect.
channel.writeAndFlush(request);
~~~

`connecting.channel()` có thể truy cập Channel liên quan đến thao tác connect, nhưng **không bảo đảm Channel đã active**. Các nhánh nội bộ của Netty có thể tạm giữ hoặc thất bại thao tác ghi tùy trạng thái Channel và đường pipeline; write có thể bị fail với lỗi kiểu `NotYetConnectedException`, `ClosedChannelException` hoặc lỗi khác theo thời điểm. **Không dựa vào hành vi tạm xếp hàng nội bộ ở một phiên bản Netty** để thiết kế hợp đồng gửi trước kết nối.

Mẫu đơn giản, khi không cần pre-connect queue:

~~~java
ChannelFuture connecting = bootstrap.connect(host, port);

connecting.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        failRequest(future.cause());
        return;
    }
    Channel ch = future.channel();
    ch.writeAndFlush(request)
      .addListener((ChannelFutureListener) written -> {
          if (!written.isSuccess()) {
              failRequest(written.cause());
          }
      });
});
~~~

`failRequest` và `request` trong đoạn trên là thành phần giả định của ứng dụng; nếu request là `ByteBuf`, cần xác định ownership ở nhánh connect failure để release đúng. Mẫu này ổn cho **một request** hoặc khi caller có thể chờ connectFuture. Nếu hàng trăm producer cần gửi trong lúc connect pending, **một hàng đợi có giới hạn** sẽ giúp tách producer khỏi lifecycle của Channel.

### Kết nối sẵn sàng có thể có nhiều tầng

| Trạng thái | Có thể làm gì? | Chưa đủ để làm gì? |
| --- | --- | --- |
| `CONNECTING` | Nhận request vào bounded queue nếu policy cho phép | Gửi application message |
| `TCP_CONNECTED` | Bắt đầu TLS/handshake ứng dụng | Gửi dữ liệu nhạy cảm trước khi TLS đã xác thực |
| `TLS_READY` | Dữ liệu đã có kênh TLS hợp lệ | Bỏ qua thương lượng version/capability nếu protocol yêu cầu |
| `APP_READY` | Drain những message hợp lệ vào outbound pipeline | Xem write success là ACK nghiệp vụ |
| `CLOSING/CLOSED/FAILED` | Fail hoặc xử lý dữ liệu chưa gửi theo policy | Tiếp tục tạo backlog vô hạn |

Trong ví dụ plaintext đơn giản ở phần code, `TCP_CONNECTED` cũng là `APP_READY`. Với TLS hoặc application handshake, **không gọi drain ở connect success**; đợi `SslHandler.handshakeFuture()` và kết quả thương lượng ứng dụng tương ứng.

## 4. “Bounded” phải giới hạn những thứ gì?

Một chính sách tốt không chỉ có `queue.size()`.

### 4.1. Số lượng message

~~~text
MAX_MESSAGES = 128
~~~

Giới hạn số object `Pending` / Future và chi phí metadata. Nhưng nếu mỗi message có thể lớn 20 MiB, 128 message vẫn là quá nhiều.

### 4.2. Tổng số byte đã chấp nhận

~~~text
MAX_HELD_BYTES = 256 KiB
~~~

Tổng này nên bao gồm cả:

- Message còn nằm trong pre-connect queue.
- Message đã được chuyển sang Netty nhưng `writeFuture` chưa hoàn tất.
- Protocol overhead có thể dự đoán được, ví dụ length prefix 4 byte.

Nếu giảm bộ đếm ngay khi chuyển vào `ChannelOutboundBuffer`, producer có thể tiếp tục đẩy request mới làm tổng byte pending trong hệ thống tăng vượt dự toán. Vì vậy trong ví dụ, **một slot chỉ được trả khi local write hoàn tất, bị từ chối hoặc được fail trong lifecycle close**.

### 4.3. Kích thước một message

~~~text
MAX_PAYLOAD_BYTES = 4096
~~~

Kiểm tra trước khi copy hoặc allocate. Một message dài vài trăm MiB không nên được chấp nhận chỉ vì queue đang rỗng.

### 4.4. Budget riêng cho in-flight writes

~~~text
MAX_IN_FLIGHT_BYTES = 64 KiB
~~~

Ngay cả khi pre-connect queue giữ được 256 KiB, client không nên chuyển 256 KiB xuống Channel trong một lần chỉ vì connect vừa thành công. **In-flight cap** cùng `isWritable()` giúp giới hạn tốc độ drain. In-flight ở đây nghĩa là **đã submit write nhưng Future chưa hoàn tất**, không có nghĩa byte đang bay trên mạng theo TCP congestion-control window.

### 4.5. Deadline và tuổi message

Một request được nhận khi connect bắt đầu nhưng có thể chờ vài chục giây vì retry. Với message như **giá thị trường, trạng thái cảm biến tức thời, thao tác người dùng**, dữ liệu quá cũ có thể không còn hữu ích.

Mỗi item nên có:

- `acceptedAtNanos`.
- `deadlineNanos` hoặc maximum time-in-queue.
- Loại message hoặc mức ưu tiên theo hợp đồng.
- Completion promise để caller biết trạng thái.

Nếu hết hạn **trước khi submit**, có thể fail/drop theo policy. Nếu đã submit, hủy local promise không có nghĩa tự động thu hồi các byte đã được Netty nhận. Cần tách timeout gửi, timeout response và khả năng retry.

### 4.6. Giới hạn toàn hệ thống

Nếu có 1.000 TCP destinations và mỗi destination cho phép giữ 256 KiB, riêng phần request snapshots đã có thể đạt khoảng 250 MiB. Vì vậy ngoài per-Channel/per-destination budget nên có **global budget** hoặc scheduler fair-share ở cấp client service.

## 5. Tính budget: giới hạn hữu ích, không phải lời hứa RSS

Giả sử server protocol dùng 4 byte length prefix và payload UTF-8 hoặc binary.

\[
\text{cost}_i = \text{payloadBytes}_i + 4
\]

\[
\text{heldBytes} = \sum_{i\in\text{accepted, not settled}} \text{cost}_i
\]

Ứng dụng chấp nhận một message mới chỉ nếu:

\[
\begin{aligned}
&\text{payloadBytes} \le \text{MAX\_PAYLOAD}\\
&\text{heldMessages}+1 \le \text{MAX\_MESSAGES}\\
&\text{heldBytes}+\text{cost} \le \text{MAX\_HELD\_BYTES}
\end{aligned}
\]

Ví dụ, với `MAX_HELD_BYTES=256 KiB` và mỗi message payload 4.096 byte, một message chiếm **4.100 byte theo budget logic**. Khi đã nhận 63 message, budget dùng **258.300 byte**. Message tiếp theo cần thêm 4.100 byte, tổng **262.400 byte**, lớn hơn 262.144 byte (256 KiB); **phải reject**.

**Budget logic không phải tổng RSS thực tế.** Array header, Future, `ByteBuf` metadata, allocator pool, thread stacks và TLS overhead có thể làm RSS cao hơn. Có thể bổ sung một mức **headroom** và theo dõi memory thực, thay vì đặt memory limit container đúng bằng budget.

### Tránh tràn số trong phép cộng

Sai:

~~~java
if (heldBytes + nextBytes <= maxBytes) {
    // heldBytes + nextBytes có thể overflow khi dùng int.
}
~~~

Tốt hơn với số không âm:

~~~java
if (nextBytes <= maxBytes - heldBytes) {
    // Không cần cộng trước khi so sánh.
}
~~~

Phải bảo đảm `heldBytes <= maxBytes` như invariant và dùng `long` cho tổng byte.

## 6. Quyết định khi hàng đợi đầy

Không có một policy đúng cho mọi nghiệp vụ.

| Chính sách | Phù hợp | Nguy cơ |
| --- | --- | --- |
| **Reject ngay** | RPC cần latency rõ, producer có thể retry/backpressure | Caller phải xử lý thất bại |
| **Drop newest** | Telemetry tần suất cao, bỏ mẫu mới được phép | Có thể mất thông tin mới nhất |
| **Drop oldest** | Chỉ cần trạng thái mới nhất | Không phù hợp giao dịch cần thứ tự |
| **Coalesce theo key** | Trạng thái tài khoản/thiết bị chỉ cần giá trị mới | Phải giải quyết thứ tự và completion của item cũ |
| **Persist ngoài bộ nhớ** | Event quan trọng cần bền vững | Tốn disk/I/O; cần durability, replay và idempotency |
| **Chặn caller bên ngoài EventLoop** | Một số batch jobs có kiểm soát | Có thể làm nghẽn thread pool hoặc deadlock |
| **Gửi trả áp lực về upstream** | Reactive/streaming protocol có demand | Cần thiết kế signal xuyên các tầng |

Ví dụ RPC nghiệp vụ thường nên **reject nhanh** khi budget đầy; producer nhận `QueueFullException` (hoặc Future failed) và áp dụng retry/circuit breaker phù hợp. Với thông tin “nhiệt độ hiện tại của sensor X”, có thể coalesce theo sensor ID thay vì giữ 100 bản cập nhật cũ.

**Không bao giờ block EventLoop chờ queue có chỗ trống** bằng `wait()`, `Thread.sleep()`, `BlockingQueue.put()`, `Future.get()` hay vòng lặp spin.

## 7. State machine của bounded pre-connect sender

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: start()
    CONNECTING --> CONNECTED: connectFuture success
    CONNECTING --> FAILED: connectFuture failure / cancel
    CONNECTED --> READY: TCP-only protocol
    CONNECTED --> HANDSHAKING: TLS / application negotiation
    HANDSHAKING --> READY: handshake success
    HANDSHAKING --> FAILED: reject / timeout / close
    READY --> STOPPED: stop() / unexpected close
    FAILED --> STOPPED: fail queued and in-flight
    CONNECTING --> STOPPED: stop()
    NEW --> STOPPED: stop()
~~~

Quy tắc của controller:

1. **Admission trước allocation/copy**: caller được nhận hoặc reject trước khi tạo nhiều byte.
2. **Admission trước EventLoop scheduling**: không để queue Runnable vượt budget.
3. Mỗi Channel chỉ nhận outbound application data khi state **READY**.
4. **FIFO** với một queue đối với messages có cùng mức ưu tiên.
5. Khi `!channel.isWritable()` hoặc in-flight budget đầy, **tạm dừng drain**.
6. Khi write completion trả budget hoặc `channelWritabilityChanged`, **thử drain tiếp**.
7. Connect failure, stop hoặc unexpected close phải **kết thúc mọi Future chưa hoàn tất** và dọn queue.
8. Một message đã submit không được tự động resend khi reconnect nếu chưa có quy tắc idempotency.

### Phân biệt admission Future và write Future

API có thể trả hai loại kết quả:

~~~text
tryEnqueue(message) -> admission accepted/rejected
send(message)       -> Future hoàn tất khi local write xong/fail
~~~

Trong triển khai sau, `send(byte[])` **trả nhanh một `CompletableFuture<Void>`**:

- Nếu vượt budget, Future lập tức thất bại.
- Nếu được nhận, Future còn pending qua thời gian chờ connect.
- Khi local write thành công, Future complete thành công.
- Khi connect thất bại, channel đóng hoặc write thất bại, Future fail.

Vì `CompletableFuture` có callback chạy đồng bộ nếu đăng ký dạng `thenApply` hoặc `whenComplete` không có hậu tố Async, **không chạy xử lý nặng trong callback hoàn tất Future** trên EventLoop. Dùng `whenCompleteAsync(..., applicationExecutor)` nếu công việc không nhẹ.

## 8. Luồng xử lý thread-safe từ producer tới EventLoop

Một lỗi tinh vi:

~~~java
void send(byte[] payload) {
    // Sai: clone và tạo Runnable không giới hạn trước khi được admit.
    byte[] copy = payload.clone();
    eventLoop.execute(() -> {
        if (pending.size() < 128) {
            pending.add(copy);
        }
    });
}
~~~

Ngay cả khi `pending` chỉ chứa tối đa 128 item, trước khi EventLoop chạy, các Runnable và `byte[]` có thể đã tích tụ hàng trăm nghìn item. Vì vậy:

1. Reserve budget ở **thread gọi `send()`**, trước khi copy.
2. Copy để đảm bảo caller không sửa nội dung message sau khi gửi.
3. Lập lịch một nhiệm vụ lên EventLoop **chỉ sau khi reserve thành công**.
4. Nếu `eventLoop.execute(...)` bị từ chối do shutdown, trả lại reservation và fail Future.
5. Khi item hoàn tất, trả lại budget **đúng một lần**.

Một lock nhỏ cho **hai bộ đếm admission** là cách dễ chứng minh consistency. Logic socket, queue, drain và lifecycle chạy trên **EventLoop**; không khóa dài trong handler. Với payload giới hạn 4 KiB, copy trong critical section tương đối ngắn; nếu traffic cực lớn, cân nhắc cấu trúc admission tiên tiến hơn nhưng vẫn phải giữ cùng invariant.

## 9. Ví dụ thực hành: `BoundedPreConnectSender`

Ví dụ dùng **Netty 4.1.x**, Java 8+ và một giao thức nhị phân đơn giản:

~~~text
TCP frame:
  4-byte big-endian length | N payload bytes

MAX_PAYLOAD_BYTES   = 4 KiB
MAX_HELD_MESSAGES   = 128
MAX_HELD_BYTES      = 256 KiB
MAX_IN_FLIGHT_BYTES = 64 KiB

send() trước khi connect -> bounded queue
connect success          -> READY nếu không cần TLS/app handshake
READY                    -> drain khi writable và còn in-flight quota
writeFuture complete     -> trả reservation, thử drain tiếp
connect failure / close  -> fail các request chưa settled
~~~

API chính:

~~~java
sender.start();                           // Khởi động connect.
CompletableFuture<Void> sent = sender.send(payload);
sender.onWritabilityChanged();            // Signal từ Channel.
sender.markProtocolReady();               // Chỉ sau handshake nếu có.
sender.stop();                            // Từ chối input mới, dọn Channel.
~~~

`send(byte[])` không block chờ connect. Nó trả Future **thất bại ngay** nếu vượt budget hoặc payload sai kích thước; Future thành công khi **writeFuture cục bộ** báo success. Code chọn FIFO và fail-fast, chưa hỗ trợ hủy từng item hay retry nghiệp vụ.

### 9.1. `BoundedPreConnectSender.java`

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;

import java.net.SocketAddress;
import java.nio.channels.ClosedChannelException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedPreConnectSender {
    public static final int MAX_PAYLOAD_BYTES = 4096;
    public static final int MAX_MESSAGES = 128;
    public static final int HEADER_BYTES = 4;
    public static final long MAX_HELD_BYTES = 256L * 1024;
    public static final long MAX_IN_FLIGHT_BYTES = 64L * 1024;

    private static final class Pending {
        final byte[] snapshot;
        final int cost;
        final CompletableFuture<Void> result;
        boolean settled;

        Pending(byte[] snapshot, int cost,
                CompletableFuture<Void> result) {
            this.snapshot = snapshot;
            this.cost = cost;
            this.result = result;
        }
    }

    private final Bootstrap bootstrap;
    private final EventLoop controlLoop;
    private final SocketAddress remote;
    private final boolean waitForExternalReady;

    // Các collections sau chỉ được truy cập trên controlLoop.
    private final ArrayDeque<Pending> waiting = new ArrayDeque<>();
    private final Set<Pending> inFlight = new HashSet<>();

    // Admission từ nhiều producer threads dùng cùng một lock ngắn.
    private final Object budgetLock = new Object();
    private int heldMessages;
    private long heldBytes;
    private boolean accepting = true;

    // Các state sau chỉ truy cập trên controlLoop.
    private boolean started;
    private boolean terminal;
    private boolean ready;
    private boolean externalReadySignal;
    private long inFlightBytes;
    private Throwable terminalCause;
    private ChannelFuture connectFuture;
    private Channel channel;

    public BoundedPreConnectSender(
            Bootstrap bootstrap,
            EventLoop controlLoop,
            SocketAddress remote,
            boolean waitForExternalReady) {
        this.bootstrap = bootstrap;
        this.controlLoop = controlLoop;
        this.remote = remote;
        this.waitForExternalReady = waitForExternalReady;
    }

    // Admission phải xảy ra trước cả copy lẫn execute().
    public CompletableFuture<Void> send(byte[] source) {
        CompletableFuture<Void> outcome = new CompletableFuture<>();
        if (source == null || source.length == 0
                || source.length > MAX_PAYLOAD_BYTES) {
            outcome.completeExceptionally(
                new IllegalArgumentException("Invalid payload size"));
            return outcome;
        }

        int cost = source.length + HEADER_BYTES;
        byte[] snapshot = null;
        Throwable rejection = null;

        synchronized (budgetLock) {
            if (!accepting) {
                rejection = new IllegalStateException(
                    "Sender stopped or failed");
            } else if (heldMessages >= MAX_MESSAGES
                    || cost > MAX_HELD_BYTES - heldBytes) {
                rejection = new RejectedExecutionException(
                    "Bounded outbound queue is full");
            } else {
                heldMessages++;
                heldBytes += cost;
                try {
                    // Snapshot: caller có thể sửa source sau send().
                    snapshot = Arrays.copyOf(source, source.length);
                } catch (RuntimeException | Error failure) {
                    heldMessages--;
                    heldBytes -= cost;
                    throw failure;
                }
            }
        }

        if (rejection != null) {
            outcome.completeExceptionally(rejection);
            return outcome;
        }

        final Pending pending = new Pending(snapshot, cost, outcome);
        try {
            controlLoop.execute(() -> enqueue(pending));
        } catch (RejectedExecutionException rejected) {
            releaseReservation(pending);
            outcome.completeExceptionally(rejected);
        }
        return outcome;
    }

    // Có thể gọi trước hoặc sau send(); một lần cho mỗi lifecycle.
    public void start() {
        controlLoop.execute(() -> {
            if (started || terminal) return;
            started = true;
            try {
                connectFuture = bootstrap.connect(remote);
            } catch (RuntimeException connectError) {
                failAll(connectError);
                return;
            }
            connectFuture.addListener((ChannelFutureListener) future ->
                controlLoop.execute(() -> onConnectResult(future)));
        });
    }

    private void onConnectResult(ChannelFuture future) {
        if (terminal) {
            future.channel().close();
            return;
        }
        if (!future.isSuccess()) {
            failAll(future.cause() != null
                ? future.cause()
                : new IllegalStateException("Connect cancelled"));
            return;
        }

        channel = future.channel();
        channel.closeFuture().addListener(
            (ChannelFutureListener) closed ->
                controlLoop.execute(() ->
                    failAll(new ClosedChannelException())));

        // TCP-only demo: connect success là application readiness.
        // Với TLS/app handshake: chỉ mở sau khi đã có signal
        // xác thực/handshake thành công từ session owner.
        if (!waitForExternalReady || externalReadySignal) {
            ready = true;
            drain();
        }
    }

    public void markProtocolReady() {
        controlLoop.execute(() -> {
            if (terminal) return;
            // Ghi nhớ signal: TLS callback có thể được dispatch
            // về controlLoop trước connectFuture listener.
            externalReadySignal = true;
            if (channel != null && channel.isActive()) {
                ready = true;
                drain();
            }
        });
    }

    // Gọi từ channelWritabilityChanged của Channel.
    public void onWritabilityChanged() {
        if (controlLoop.inEventLoop()) {
            drain();
        } else {
            controlLoop.execute(this::drain);
        }
    }

    private void enqueue(Pending pending) {
        if (terminal) {
            settle(pending, terminalCause);
            return;
        }
        waiting.addLast(pending);
        drain();
    }

    private void drain() {
        if (terminal || !ready || channel == null
                || !channel.isActive()) {
            return;
        }
        while (!waiting.isEmpty() && channel.isWritable()) {
            Pending next = waiting.peekFirst();
            if (next.cost > MAX_IN_FLIGHT_BYTES - inFlightBytes) {
                break;
            }
            waiting.removeFirst();
            inFlight.add(next);
            inFlightBytes += next.cost;

            ByteBuf msg = null;
            try {
                // Chỉ allocate khi connected/READY và còn quota.
                msg = channel.alloc().ioBuffer(next.snapshot.length);
                msg.writeBytes(next.snapshot);
            } catch (RuntimeException allocationFailure) {
                // Trước write: code này còn ownership của msg.
                if (msg != null) msg.release();
                failAll(allocationFailure);
                return;
            }

            // writeAndFlush nhận ownership của msg. Netty xử lý
            // release khi outbound hoàn tất hoặc thất bại.
            ChannelFuture write = channel.writeAndFlush(msg);
            write.addListener((ChannelFutureListener) finished ->
                controlLoop.execute(() -> onWriteResult(next, finished)));
        }
    }

    private void onWriteResult(Pending pending, ChannelFuture future) {
        // Khi stop/close đã settle item, listener đến muộn bỏ qua.
        if (!inFlight.remove(pending)) return;
        inFlightBytes -= pending.cost;

        if (future.isSuccess()) {
            settle(pending, null);
            drain();
        } else {
            Throwable error = future.cause() != null
                ? future.cause()
                : new IllegalStateException("Write cancelled");
            settle(pending, error);
            failAll(error);
        }
    }

    private void settle(Pending pending, Throwable failure) {
        if (pending.settled) return;
        pending.settled = true;
        releaseReservation(pending);
        if (failure == null) {
            pending.result.complete(null);
        } else {
            pending.result.completeExceptionally(failure);
        }
    }

    private void releaseReservation(Pending pending) {
        synchronized (budgetLock) {
            heldMessages--;
            heldBytes -= pending.cost;
        }
    }

    private void failAll(Throwable failure) {
        if (terminal) return;
        terminal = true;
        terminalCause = failure;
        ready = false;
        synchronized (budgetLock) {
            accepting = false;
        }

        if (channel != null) {
            channel.close();
        } else if (connectFuture != null) {
            connectFuture.channel().close();
        }
        while (!waiting.isEmpty()) {
            settle(waiting.removeFirst(), failure);
        }
        for (Pending pending : new ArrayList<>(inFlight)) {
            inFlight.remove(pending);
            inFlightBytes -= pending.cost;
            // Chỉ fail app promise; KHÔNG release ByteBuf đã write.
            settle(pending, failure);
        }
        // Runnable đã reserve nhưng chưa enqueue sau này sẽ
        // thấy terminal trong enqueue() và tự settle.
    }

    public void stop() {
        synchronized (budgetLock) {
            accepting = false;
        }
        controlLoop.execute(
            () -> failAll(new ClosedChannelException()));
    }
}
~~~

### 9.2. Tại sao ví dụ này kiểm soát được tích tụ?

- **Admission ngay ở caller:** reserve byte và message trước `Arrays.copyOf(...)`; Runnable chưa được tạo khi budget đầy.
- **Buffer chưa được tạo trước connect:** queue dùng snapshot `byte[]` có giới hạn, không chiếm `ByteBuf` direct memory sớm.
- **Budget bao gồm waiting + in-flight:** không thả quota ngay khi message được chuyển khỏi `ArrayDeque`.
- **Drain có hai chốt:** Channel phải writable và `inFlightBytes` còn chỗ.
- **EventLoop confinement:** state của queue, socket, in-flight và lifecycle chỉ được sửa trên một `controlLoop`.
- **Future được settled một lần:** kết nối lỗi, Channel đóng hoặc stop sẽ fail pending; listener write đến muộn không giải phóng budget thêm.

`writeAndFlush()` được Netty thiết kế để trả về Future, nhưng code minh họa không tự cài cơ chế phục hồi riêng cho ngoại lệ đồng bộ hiếm gặp khi pipeline bị cấu hình sai. Production nên bao các trường hợp lỗi ghi phát sinh **trước điểm chuyển ownership** bằng cleanup rõ ràng và tránh giải phóng trùng khi đã giao buffer cho Netty.

### 9.3. Phạm vi và các giới hạn của demo

1. `CompletableFuture.cancel()` ở caller **không loại request khỏi queue**. Muốn hỗ trợ hủy riêng từng item, cần API cancellation được serialize trên EventLoop.
2. `stop()` phải chạy **trước khi shutdown EventLoopGroup**; nếu loop đã dừng, không có executor để dọn state bình thường. Không gọi `send` khi group đang shutdown.
3. `markProtocolReady()` giả định caller đã kiểm tra TLS/app handshake. Signal được giữ nếu callback đến sớm hơn callback connect trên `controlLoop`, nhưng caller tuyệt đối không phát signal trước khi handshake thực sự thành công. Với `waitForExternalReady=true`, phải có **deadline handshake** và fail/close khi timeout, không chờ mãi.
4. `CompletableFuture.complete(...)` có thể kích hoạt callbacks **không Async trên EventLoop**. Đưa xử lý nặng sang `whenCompleteAsync(..., applicationExecutor)`.
5. Buffer ByteBuf được tạo từ snapshot lúc drain, nên có thể tạm tồn tại **hai bản payload**. Budget là con số logic, không bảo đảm RSS không tăng vượt số byte đó.
6. Chưa có **per-item TTL**, global budget nhiều connections, coalescing, priority, persistence hay retry an toàn với request không idempotent.
7. Nếu dùng nhiều Channel, cần xác định rõ owner của `controlLoop`, `Bootstrap`, EventLoopGroup và quota dùng chung.

Không dùng bản demo như một thư viện “đã kiểm chứng production”; hãy mở rộng test, rà mọi đường exception và đo dưới workload thực.

## 10. Lắp `Bootstrap` và thử gửi trước khi connect

Với protocol length-prefix, outbound pipeline đặt **`LengthFieldPrepender(4)`** để chuyển một payload ByteBuf thành frame TCP. Handler còn lại báo sự kiện writable cho sender để thử drain tiếp.

**PreConnectClientDemo.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class PreConnectClientDemo {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        BoundedPreConnectSender sender = null;
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024));

            // false: demo plaintext, không có TLS/app handshake.
            sender = new BoundedPreConnectSender(
                bootstrap, group.next(),
                new InetSocketAddress("127.0.0.1", 9000), false);

            final BoundedPreConnectSender activeSender = sender;
            bootstrap.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast("length",
                        new LengthFieldPrepender(4));
                    ch.pipeline().addLast("writableSignal",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelWritabilityChanged(
                                    ChannelHandlerContext ctx) {
                                activeSender.onWritabilityChanged();
                                ctx.fireChannelWritabilityChanged();
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx,
                                    Throwable cause) {
                                ctx.close();
                            }
                        });
                }
            });

            byte[] ping = "PING".getBytes(StandardCharsets.UTF_8);
            // Cố ý gửi trước start(): bounded admission vẫn hoạt động.
            CompletableFuture<Void> sent = sender.send(ping);

            sender.start();

            // Main thread được chờ; EventLoop không được gọi get().
            sent.get(10, TimeUnit.SECONDS);
            System.out.println("Local write completed");
            // Đây KHÔNG phải ACK hoặc response của server.
        } finally {
            if (sender != null) {
                sender.stop();
            }
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### Diễn giải thứ tự thực thi

1. `send(ping)` xác thực kích thước, reserve budget và copy bốn byte **trước khi Channel tồn tại**.
2. `send` đặt `enqueue(pending)` vào `controlLoop`.
3. `start()` đặt logic kết nối vào cùng `controlLoop`.
4. Khi `bootstrap.connect(...)` hoàn tất, listener chuyển kết quả về `controlLoop`.
5. Nếu connect thành công, sender đặt `ready=true` (vì demo là plaintext).
6. `drain()` lấy message theo FIFO, tạo `ByteBuf` và gọi `writeAndFlush`.
7. `LengthFieldPrepender` tạo header 4 byte; client gửi frame `00 00 00 04 | PING`.
8. `writeFuture` hoàn tất; slot được trả, `sent` complete theo kết quả local write.
9. Main thread dừng sender rồi shutdown EventLoopGroup.

**Không coi `sent.get(...)` là một bước được phép thực hiện trên EventLoop.** Nó chỉ được dùng ở main/test thread trong demo. Với ứng dụng server lâu dài, dùng `sent.whenCompleteAsync(..., applicationExecutor)` hoặc xây API async end-to-end.

### Nếu dùng nhiều kết nối

Không tạo một `NioEventLoopGroup` mỗi message. Có thể chia sẻ group cho nhiều TCP connections, nhưng **mỗi Channel có decoder và state riêng**. Nếu tạo nhiều `BoundedPreConnectSender`, tổng budget phải được theo dõi ở cấp service; per-sender quota không tự tạo global quota.

## 11. TCP server nhỏ để quan sát dữ liệu được drain

Server thử nghiệm dưới đây bind `127.0.0.1:9000`, decode frame length-prefix và in nội dung payload. Nó không xác thực và không trả ACK nghiệp vụ, nên **chỉ phù hợp với bài học/local integration test**.

**PreConnectTestServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class PreConnectTestServer {
    static final class PayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Inbound ByteBuf được SimpleChannelInboundHandler auto-release.
            String text = msg.toString(StandardCharsets.UTF_8);
            System.out.println("Received: " + text);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("frame",
                            new LengthFieldBasedFrameDecoder(
                                4 + 4096, 0, 4, 0, 4));
                        p.addLast("payload", new PayloadHandler());
                    }
                });

            Channel listening = server.bind("127.0.0.1", 9000)
                .sync() // Chỉ main thread được chờ.
                .channel();
            System.out.println("Listening on localhost:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Chạy thử

Chạy server trước, sau đó chạy `PreConnectClientDemo`. Log minh họa:

~~~text
Server: Listening on localhost:9000
Server: Received: PING
Client: Local write completed
~~~

Thứ tự in log từ hai process không được bảo đảm chính xác. Những dòng trên là **kết quả kỳ vọng minh họa, không phải kết quả đã chạy**. Nếu server không chạy, `connectFuture` thất bại và `CompletableFuture<Void>` của item sẽ thất bại; `sender.stop()` và EventLoopGroup vẫn phải được dọn.

### Giới hạn của server demo

- Không có TLS, authentication, rate limit hay admission control inbound.
- Không gửi ACK nên client không thể chứng minh remote business completion.
- Một kết nối có thể gửi nhiều frame, nhưng server chỉ in nội dung và không có protocol versioning.
- Trên production, không log payload bí mật và không thực hiện công việc nặng trên EventLoop.

## 12. WriteBufferWaterMark không thay thế bounded admission

Nhiều người nhầm `ChannelOption.WRITE_BUFFER_WATER_MARK` là giới hạn tuyệt đối số byte mà client có thể ghi:

~~~java
bootstrap.option(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

**Đây là tín hiệu writable theo ngưỡng cao/thấp**, không phải hard cap. Khi lượng byte pending theo accounting của Netty vượt ngưỡng cao, Channel có thể trở thành **unwritable**; khi lượng pending giảm xuống dưới ngưỡng thấp, nó có thể trở lại writable. Caller vẫn có thể tiếp tục `writeAndFlush(...)` bất chấp `isWritable=false`, làm outbound buffer lớn thêm.

### Hai tầng bảo vệ bổ sung nhau

| Tầng | Tín hiệu | Trách nhiệm |
| --- | --- | --- |
| Admission của ứng dụng | `heldBytes`, `heldMessages` | Không nhận thêm message khi vượt budget tổng |
| Bộ điều khiển drain | `inFlightBytes`, `channel.isWritable()` | Không đẩy backlog ồ ạt vào outbound |
| Netty outbound accounting | `WriteBufferWaterMark`, `channelWritabilityChanged()` | Phản ánh áp lực pending writes trong Channel |
| Deadline/slow-client policy | Thời gian chờ, lỗi write, status kết nối | Xử lý áp lực kéo dài và đối tác không tiến triển |

Watermark không tính mọi object còn nằm trong queue ứng dụng, còn application byte budget không phản ánh chính xác overhead nội bộ của Netty. Cả hai cần được quan sát và điều chỉnh cùng nhau.

### Tín hiệu `isWritable()` có thể đổi ngay sau khi kiểm tra

Đây là một **hint về khả năng nhận thêm outbound data**, không phải lời hứa future writes chắc chắn thành công. Client vẫn phải theo dõi `ChannelFuture` mỗi write. Khi thấy unwritable, dừng producer hoặc dừng drain, **không sleep/spin chờ**.

### Head-of-line blocking và fairness

Ví dụ FIFO có một item 4 KiB ở đầu queue, nhưng in-flight budget chỉ còn 2 KiB. Nó sẽ chờ khi slot đủ 4 KiB. Những item nhỏ ở sau không chen lên. Đây là **FIFO head-of-line blocking** có chủ đích để giữ thứ tự.

Nếu ứng dụng có nhiều lớp ưu tiên, có thể dùng nhiều hàng đợi có trọng số, nhưng phải:

- Giữ ordering của những message có phụ thuộc lẫn nhau.
- Không để low-priority message bị đói mãi.
- Đặt byte budget chung cho mọi mức ưu tiên.
- Xác định rõ khi nào được reorder theo protocol.

## 13. TLS và application handshake: đừng drain quá sớm

Một TCP connect thành công chưa chắc được phép gửi application payload. Với TLS, có thể phải chờ `SslHandler.handshakeFuture()`. Với protocol tự định nghĩa, có thể còn phải trao đổi HELLO/WELCOME/READY và xác thực session.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as TCP Channel
    participant T as TLS / App handshake
    P->>Q: send(payload) - reserve slot
    C->>C: connectFuture success
    C->>T: start TLS / app handshake
    Note over Q,C: Queue chưa được drain
    T-->>Q: handshake success, markProtocolReady
    Q->>C: writeAndFlush(payload)
    C-->>Q: writeFuture complete, release budget
~~~

**Cách mở rộng demo:** tạo sender với `waitForExternalReady=true`. Sau khi `connectFuture` thành công, thành phần quản lý session đợi TLS và/hoặc application handshake thành công mới gọi:

~~~java
sender.markProtocolReady();
~~~

Không gọi phương thức này từ `channelActive()` nếu vẫn còn handshake bắt buộc. Nếu handshake thất bại hoặc timeout, thành phần quản lý session phải **đóng Channel**, khiến sender fail queue. Đồng thời phải đặt deadline để tránh tình huống TCP connected nhưng ứng dụng chờ vô hạn không có `ProtocolReady`.

### Không trộn control message và application payload

HELLO/TLS handshake có thể cần gửi dữ liệu **trước** khi application gate mở. Nếu mọi outbound write đều bị chặn, client không bao giờ hoàn tất handshake. Cần tách:

- **Control path:** TLS và handshake messages do pipeline/session handler quản lý theo contract riêng.
- **Application path:** business messages đi qua bounded sender sau readiness.

Trong code mẫu, sender chỉ quản lý business payload và không trực tiếp phụ trách TLS/control exchange. Nếu dùng một queue chung cho cả hai, phải dành budget và quyền ưu tiên riêng cho control message để tránh deadlock.

### Xác thực TLS

Không đánh đồng TCP_CONNECTED với TLS_AUTHENTICATED. Khi xây TLS client, phải cấu hình certificate-chain và hostname verification phù hợp. **Không tắt xác thực chứng chỉ** chỉ để làm hàng đợi được drain sớm.

## 14. Khi connect thất bại, queue và Future phải ra sao?

Một thao tác `Bootstrap.connect(...)` có thể thất bại vì `ConnectException`, connect timeout, DNS resolution hoặc cấu hình không hợp lệ. Các item đang chờ phải có một **kết quả xác định**, không được treo không thời hạn.

| Sự kiện | Pending queue | In-flight | Hướng xử lý |
| --- | --- | --- | --- |
| Connect success, plaintext | Giữ FIFO rồi drain | Bắt đầu từ 0 | Chỉ gửi khi writable và trong budget |
| Connect success, TLS chưa hoàn tất | Tiếp tục giữ bounded | Không có business write | Chờ readiness/timeout |
| Connect failure | Fail tất cả item chưa gửi | Thông thường chưa có | Trả reservation, không retry mù |
| Connect cancelled | Fail queue | Thông thường chưa có | Đóng Channel nếu cần, cleanup |
| TLS/app handshake failure | Fail queue | Không có business write theo policy | Đóng Channel, trả budget |
| Write success | Item tương ứng hoàn tất local | Giảm in-flight | Trả slot, drain tiếp |
| Write failure | Fail hoặc fail-all theo policy | Có thể có | Close/fail; không tự resend |
| Remote close bất ngờ | Fail waiting và pending write | Có thể đang có | Cleanup; report uncertain outcomes |
| `stop()` | Không nhận mới; fail waiting | Fail pending app futures | Đóng Channel, dọn sau khi Netty xử lý |
| EventLoopGroup shutdown | Không được schedule thêm | Tùy cleanup | Stop sender **trước** shutdown group |

### Phân biệt message chưa submit và đã submit

Một item **chưa bao giờ vào Channel** chắc chắn không được client này gửi qua Channel hiện tại. Nhưng một item đã `writeAndFlush` có thể có kết quả *không chắc chắn* nếu mất connection đúng thời điểm. Do đó cần metadata:

~~~text
queueState = WAITING       -> chưa submit vào outbound
queueState = SUBMITTED     -> đã giao cho Netty
writeFuture = SUCCESS      -> local write hoàn tất
businessAck = RECEIVED    -> peer đã xác nhận nghiệp vụ
~~~

Chính sách retry chỉ nên tự động gửi lại item khi có bảo đảm phù hợp:

- **Idempotent operations:** lặp lại vẫn cho kết quả chấp nhận được.
- **Idempotency keys:** server loại trùng theo khóa ổn định.
- **Sequence/request IDs:** client có thể correlate ACK và truy vấn lại trạng thái.
- **Transactional/outbox protocol:** message cần durability và exactly-once effect được xử lý ở tầng nghiệp vụ.

**TCP không cung cấp exactly-once application processing.** Một Future thành công, thất bại hay timeout riêng lẻ không giải quyết toàn bộ bài toán gửi lặp hoặc mất ACK.

## 15. Retry và queue: hai bài toán phải thiết kế cùng nhau

Nếu client retry connect sau 200 ms, 400 ms, 800 ms…, producer vẫn tạo request. Có hai cách:

1. **Fail hết queue khi connect failure** rồi để caller quyết định gửi lại (cách của demo).
2. **Giữ lại những item chưa submit** qua các lần reconnect, nếu nghiệp vụ cho phép và còn budget/TTL.

Trường hợp 2 khó hơn vì phải trả lời:

- Message cũ có còn hợp lệ sau vài giây?
- Hàng đợi có được giữ trên RAM khi server unavailable 30 phút?
- Message đã submit nhưng chưa ACK có được resend không?
- Khi endpoint đổi địa chỉ, sequence number có bị trùng không?
- Có cần giữ thứ tự theo key hoặc partition không?
- Khi stop, còn durable data ở đâu?

### Policy thử lại có giới hạn

Một cách phổ biến là **exponential backoff + jitter + max attempts/deadline**:

\[
\text{delay}_n =
\min(\text{maxDelay},\ \text{baseDelay}\cdot 2^{n-1})
\]

Sau đó chọn jitter để hàng nghìn client không retry cùng lúc. Ví dụ `baseDelay=200 ms`, `maxDelay=5 s`, tối đa 5 attempts. Các thông số là ví dụ; production cần dựa trên SLO và tải thực.

**Không spawn một connect mới cho mỗi message** khi queue bắt đầu đầy. Một endpoint nên có state điều phối kết nối và số attempt in-flight có giới hạn. Tránh retry storm khi server hồi phục.

### TTL cho item chưa được gửi

Giả sử mỗi item có `acceptedAtNanos` và `queueTimeoutNanos`. Khi item tới đầu queue:

~~~java
if (System.nanoTime() - pending.acceptedAtNanos
        >= queueTimeoutNanos) {
    // Không submit vào Channel nữa.
    // Fail app promise và trả lại reservation.
    expirePending(pending);
    return;
}
~~~

Đây là mã giả: `pending` và `expirePending` thuộc một phiên bản sender mở rộng. **Chỉ kiểm tra TTL lúc drain là chưa đủ** nếu connect không bao giờ hoàn tất; còn cần timer/scheduled expiry để giải phóng item đúng hạn ngay cả khi không có sự kiện I/O.

Không dùng `System.currentTimeMillis` trừ nhau để đo thời lượng khi đồng hồ hệ thống có thể thay đổi. Dùng `System.nanoTime()` để tính elapsed time, nhưng nhớ xử lý khoảng thời gian hợp lệ và không lưu mốc này cho dữ liệu bền vững qua restart.

## 16. Kiểm thử admission và overflow bằng JUnit 5

Test đầu tiên không cần TCP socket. Chúng ta tạo sender nhưng **chưa gọi `start()`**, sau đó gửi liên tiếp những payload có kích thước tối đa. Vì chưa có connect, tất cả item được nhận sẽ nằm trong bounded queue.

### 16.1. Test giới hạn byte trước connect

**PreConnectQueueAdmissionTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectQueueAdmissionTest {
    @Test
    void rejectsWhenByteBudgetWouldBeExceededBeforeConnect() {
        EventLoopGroup group = new NioEventLoopGroup(1);
        BoundedPreConnectSender sender = new BoundedPreConnectSender(
            new Bootstrap().group(group).channel(NioSocketChannel.class),
            group.next(), new InetSocketAddress("127.0.0.1", 9000),
            false);

        List<CompletableFuture<Void>> admitted = new ArrayList<>();
        try {
            // Mỗi item: 4096 payload + 4 length-prefix = 4100 byte.
            // 63 * 4100 = 258300 <= 262144.
            for (int i = 0; i < 63; i++) {
                CompletableFuture<Void> f = sender.send(new byte[4096]);
                assertFalse(f.isCompletedExceptionally());
                admitted.add(f);
            }

            // 64 * 4100 = 262400 > 262144; reject ngay.
            CompletableFuture<Void> overflow =
                sender.send(new byte[4096]);
            assertTrue(overflow.isCompletedExceptionally());
        } finally {
            sender.stop();
            group.shutdownGracefully().syncUninterruptibly();
        }

        // Vì chưa start/connect, các item được admit
        // đều phải fail khi stop; không có write giả.
        for (CompletableFuture<Void> f : admitted) {
            assertTrue(f.isCompletedExceptionally());
        }
    }
}
~~~

**Điểm cần hiểu:** Việc test dùng `new byte[4096]` cho từng lần gọi có nghĩa test tự cấp phát dữ liệu đầu vào; sender chỉ kiểm soát **bản copy mà chính sender sở hữu**. Một ứng dụng production muốn giới hạn cả bộ nhớ upstream phải áp dụng backpressure ngay ở producer và không cho tạo vô hạn payload trước khi gửi.

### 16.2. Test giới hạn số message

Giả sử mỗi payload chỉ có 1 byte. Giới hạn byte 256 KiB chưa đáng kể, nhưng metadata của hàng trăm nghìn Future sẽ là vấn đề nếu không có `MAX_MESSAGES`.

~~~java
@Test
void rejectsByMessageCountEvenWhenPayloadsAreTiny() {
    EventLoopGroup group = new NioEventLoopGroup(1);
    BoundedPreConnectSender sender = new BoundedPreConnectSender(
        new Bootstrap().group(group).channel(NioSocketChannel.class),
        group.next(), new InetSocketAddress("127.0.0.1", 9000),
        false);
    try {
        for (int i = 0; i < BoundedPreConnectSender.MAX_MESSAGES; i++) {
            assertFalse(sender.send(new byte[]{1})
                .isCompletedExceptionally());
        }
        assertTrue(sender.send(new byte[]{1})
            .isCompletedExceptionally());
    } finally {
        sender.stop();
        group.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

Đây là method test có thể đặt **trong cùng class test ở mục 16.1**, dùng các imports đã khai báo ở đó. Không cần gọi `start()`; mục tiêu chỉ là kiểm tra admission.

### 16.3. Test nhiều producer đồng thời

Một test bổ sung nên có:

1. Dùng `ExecutorService` với 8 producer threads.
2. Cho mỗi thread gọi `sender.send(new byte[]{42})` nhiều lần.
3. Đếm số Future được chấp nhận trước connect; kết quả không được vượt `MAX_MESSAGES`.
4. Xác minh những Future bị từ chối đã hoàn tất lỗi.
5. Gọi `stop()` và kiểm tra các Future còn pending đều thất bại.

Test này đặc biệt quan trọng để phát hiện lỗi **kiểm tra queue size sau khi đã schedule nhiều Runnable**. Các phép kiểm tra hai counters phải nhất quán khi có concurrent callers.

## 17. Kiểm thử thật: connect thành công rồi flush backlog

Chỉ **TCP integration test** mới xác minh được `Bootstrap.connect(...)` sử dụng socket thực. Test sau khởi tạo server Netty ở địa chỉ loopback với port 0 (OS chọn port trống), nhận một frame PING, rồi kiểm tra:

- `sender.send("PING")` được nhận **trước `sender.start()`**.
- Khi server đã listen, `start()` tạo TCP connection.
- `CompletableFuture` của send thành công sau local write.
- Server thực sự decode được PING, xác nhận bằng `CountDownLatch`.
- Các `EventLoopGroup`, Channel và sender được dọn cuối test.

**PreConnectQueueIntegrationTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectQueueIntegrationTest {
    @Test
    void queuedPayloadIsWrittenAfterConnectAndReceivedByServer()
            throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clientGroup = new NioEventLoopGroup(1);

        CountDownLatch received = new CountDownLatch(1);
        Channel listening = null;
        BoundedPreConnectSender sender = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                4100, 0, 4, 0, 4));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    String value = msg.toString(
                                        StandardCharsets.UTF_8);
                                    if ("PING".equals(value)) {
                                        received.countDown();
                                    }
                                }
                            });
                    }
                });

            listening = server.bind("127.0.0.1", 0)
                .sync() // Chỉ JUnit test thread chờ.
                .channel();

            InetSocketAddress remote =
                (InetSocketAddress) listening.localAddress();

            Bootstrap client = new Bootstrap()
                .group(clientGroup)
                .channel(NioSocketChannel.class);
            sender = new BoundedPreConnectSender(
                client, clientGroup.next(), remote, false);

            final BoundedPreConnectSender boundedSender = sender;
            client.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(
                        new LengthFieldPrepender(4));
                    ch.pipeline().addLast(
                        new io.netty.channel.ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelWritabilityChanged(
                                    ChannelHandlerContext ctx) {
                                boundedSender.onWritabilityChanged();
                                ctx.fireChannelWritabilityChanged();
                            }
                        });
                }
            });

            CompletableFuture<Void> sent = sender.send(
                "PING".getBytes(StandardCharsets.UTF_8));
            assertFalse(sent.isDone());

            sender.start();
            sent.get(5, TimeUnit.SECONDS);

            // Đây mới là bằng chứng remote decoder đã thấy PING;
            // writeFuture success riêng lẻ không đủ.
            assertTrue(received.await(5, TimeUnit.SECONDS));
        } finally {
            if (sender != null) sender.stop();
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }
            clientGroup.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### Vì sao cần cả `sent.get(...)` và `received.await(...)`?

- `sent.get(...)` kiểm tra sender đã được drain và **local writeFuture** thành công.
- `received.await(...)` xác minh server đã thực sự nhận và decode PING trong test.

Một client production cần phản hồi nghiệp vụ có thể có **response frame và request ID**, thay vì chỉ dựa vào latch của test.

### Các hạn chế của integration test

- Nó yêu cầu localhost socket/network stack hoạt động; không thể chạy chỉ bằng EmbeddedChannel.
- Nó không mô phỏng kết nối rất chậm, packet loss, DNS fail hoặc TLS validation.
- Nó chỉ gửi một message; chưa chứng minh queue cap khi load lớn.
- Test chờ Future và latch trong **JUnit thread**, không block Netty EventLoop.
- Không suy ra throughput/p99 từ một test chạy ngắn.

## 18. EmbeddedChannel: kiểm tra codec và ownership, không kiểm tra connect

Một test nhỏ với **LengthFieldPrepender** chứng minh outbound bytes đúng format. Trong Netty 4.1, prepender có thể phát **hai ByteBuf outbound riêng**: một header và một payload.

**PreConnectFramingTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PreConnectFramingTest {
    @Test
    void outboundPayloadGetsFourByteLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4));
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            channel.writeOutbound(Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8));

            header = channel.readOutbound();
            payload = channel.readOutbound();
            assertNotNull(header);
            assertNotNull(payload);
            assertEquals(4, header.readInt());
            assertEquals("PING",
                payload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Quy tắc ownership:** Test sở hữu các ByteBuf lấy qua `readOutbound()` nên phải release chúng. `channel.writeOutbound(...)` chuyển ownership input cho pipeline; không release input thêm lần nữa.

### EmbeddedChannel không mô phỏng cái gì?

Nó không tự thực hiện một TCP connect thật, không mô phỏng kernel send buffer, congestion control, DNS, TLS handshake thực hoặc tải dài hạn. Đừng kết luận “pre-connect queue đã an toàn trên network thật” chỉ từ codec unit test; phải có integration/load/soak test riêng.

### Test matrix khuyến nghị

| Test | Cấp độ | Mục đích |
| --- | --- | --- |
| Payload rỗng hoặc lớn hơn MAX_PAYLOAD | Unit admission | Reject trước copy |
| 63 payload 4096 byte, item 64 bị reject | Unit admission | Byte budget hoạt động |
| 128 payload nhỏ, item 129 bị reject | Unit admission | Message count cap hoạt động |
| 8 producer threads gửi đồng thời | Concurrency unit | Không oversubscribe budget |
| Gọi `send()` trước `start()` | Unit + TCP integration | Pending được giữ rồi drain |
| Connect success | TCP integration | Drain và writeFuture success |
| Connect failure | TCP integration có kiểm soát | Fail queue, trả reservation |
| Không hoàn tất TLS handshake | TLS integration | Queue vẫn bounded, timeout/close |
| Channel close trước local write completion | Lifecycle test | Fail pending một lần, không leak |
| `isWritable=false` | Controlled transport/load | Drain tạm dừng và phục hồi đúng |
| Server nhận nhiều frames gộp | Decoder unit/integration | Framing đúng; không mất ordering |
| Sender stop khi queue có item | Lifecycle unit | Không nhận mới, Future pending fail |
| EventLoop shutdown | Lifecycle test | Không còn Runnable hoặc data bị giữ |
| Retry với queue đầy | Fault/load test | Không tạo runaway memory |
| Slow receiver | Load/soak | Memory/queue/p99 được kiểm soát |

## 19. Quan sát hàng đợi trong vận hành

Khi TCP client giữ data trước khi connected, chỉ số **connect success rate** chưa đủ. Cần biết queue đang giữ bao nhiêu dữ liệu, đang chờ bao lâu và kết quả local write ra sao.

### Những metric nên có

| Metric gợi ý | Loại | Câu hỏi |
| --- | --- | --- |
| `client_preconnect_queued_messages` | Gauge | Bao nhiêu item chưa được submit? |
| `client_preconnect_queued_bytes` | Gauge | Bao nhiêu byte còn trong waiting queue? |
| `client_outbound_reserved_messages` | Gauge | Bao nhiêu item accepted nhưng chưa settled? |
| `client_outbound_reserved_bytes` | Gauge | Bao nhiêu byte logic waiting + in-flight? |
| `client_outbound_inflight_bytes` | Gauge | Bao nhiêu byte đã submit nhưng Future chưa xong? |
| `client_outbound_rejected_total{reason}` | Counter | Bị reject vì byte limit, item limit hay stopped? |
| `client_queue_wait_seconds` | Histogram | Item chờ từ admit đến submit bao lâu? |
| `client_write_completion_seconds` | Histogram | Từ submit đến local write completion bao lâu? |
| `client_tcp_connect_duration_seconds` | Histogram | Connect mất bao lâu? |
| `client_connect_failures_total{type}` | Counter | Connect lỗi loại nào? |
| `client_channel_writability_changes_total` | Counter | Channel bị writable/unwritable thường xuyên không? |
| `client_queue_expired_total` | Counter | Bao nhiêu message hết TTL trước khi gửi? |
| `client_channel_closes_total{reason}` | Counter | Đóng do remote, timeout, stop hay lỗi write? |

Đây là các **tên metric gợi ý**, không phải API built-in mặc định của Netty. Có thể triển khai bằng Micrometer, OpenTelemetry Metrics hoặc hệ metric phù hợp của dự án. Chú ý **label cardinality**: không đặt request ID, unique Channel ID hoặc ephemeral port làm label cho từng time-series.

### Các biểu đồ cần xem cùng nhau

- Connect latency và tỉ lệ connect failure.
- Queue messages/bytes theo thời gian.
- In-flight bytes và `Channel.isWritable()`/pending outbound bytes.
- Local write completion p95/p99.
- Heap, direct memory, process RSS và GC pause.
- Application response timeout/ACK latency.
- Producer request rate và tỉ lệ reject.

Khi connect failure tăng, backlog tăng và process RSS tăng, cần phân biệt **queue ứng dụng** đang giữ dữ liệu với **Netty allocator memory** và **socket memory**. Một metric `usedDirectMemory()` cao sau tải chưa tự chứng minh ByteBuf leak vì pool có thể giữ vùng nhớ để reuse.

### Ví dụ phân tích sự cố

~~~text
T0: Client bắt đầu connect, queue=0.
T1: Server không phản hồi, connect vẫn pending.
T2: Producer đẩy 500 request/s, queue tăng.
T3: Queue đạt MAX_HELD_BYTES.
T4: Các send() mới bị reject; memory của sender không tăng vô hạn.
T5: Connect timeout, toàn bộ pending Future thất bại.
T6: Caller hoặc supervisor quyết định retry theo backoff.
~~~

Nếu tại T4 queue vẫn tăng không giới hạn, nhiều khả năng admission đang áp dụng **quá muộn** (ví dụ sau khi copy và `eventLoop.execute`), bị bypass ở đường gửi khác hoặc còn một queue bên ngoài sender chưa có budget.

## 20. Giới hạn memory: đừng tối ưu nhầm lớp

### PooledByteBufAllocator không chữa queue vô hạn

Netty có `PooledByteBufAllocator` để tái sử dụng vùng nhớ ByteBuf. Nhưng nếu producer liên tục tạo message đang sống và queue giữ tham chiếu đến chúng, pooling **không thể giải phóng** dữ liệu còn được sở hữu hợp lệ.

Tương tự, chuyển từ direct sang heap ByteBuf không loại bỏ tăng trưởng vô hạn của request queue; nó chỉ thay đổi nơi áp lực bộ nhớ xuất hiện.

### ByteBuf ownership của item chưa gửi

Nếu pre-connect queue chứa trực tiếp `ByteBuf` thì:

~~~text
Caller allocates ByteBuf
       |
       v
Bounded queue takes ownership  <- phải định nghĩa ở thời điểm admit
       |
       +-- rejected before transfer -> caller vẫn sở hữu, phải release
       |
       +-- accepted but connect fails -> queue phải release
       |
       +-- submitted via write -> outbound pipeline sở hữu
~~~

Đây là lý do ví dụ chọn **`byte[]` copy** thay vì nhận trực tiếp ByteBuf. Copy giúp tách lifetime của caller khỏi queue và tránh phải xử lý retain/release cho dữ liệu chờ connect. Đổi lại, copy có chi phí CPU và heap. Với workload throughput cao có thể thiết kế zero-copy ownership handoff, nhưng cần hợp đồng cực rõ:

1. Caller còn quyền sửa buffer sau admit không?
2. Item bị reject ai release?
3. Item hết TTL hoặc connect thất bại ai release?
4. Buffer đã submit mà writeFuture thất bại có cần caller release thêm không? **Không**, nếu outbound đã nhận ownership.
5. Cả encoder và queue có giữ thêm reference không?
6. Derived buffers `slice`/`duplicate` có cần `retain` không?

### Không reset readerIndex để “gửi lại cùng buffer” thiếu kiểm soát

Một `ByteBuf` đã được chuyển cho Netty có thể bị release và vùng nhớ có thể được pool tái sử dụng. Không giữ lại object đó để retry rồi chỉ `readerIndex(0)`. Nếu cần retry, giữ **nguồn dữ liệu thuộc ownership riêng** hoặc tạo bản copy hợp lệ và tuân thủ idempotency.

### Giới hạn trực tiếp và giới hạn gián tiếp

| Ngân sách | Cần thiết để |
| --- | --- |
| Queue bytes | Giới hạn payload memory đang chờ connect |
| Queue item count | Giới hạn object/Future overhead |
| In-flight bytes | Giảm lượng data chuyển xuống outbound đột ngột |
| Channel writability | Thích nghi với tốc độ write thực tế |
| Max frame/payload | Chặn một request cực lớn |
| TTL/deadline | Không giữ message lỗi thời vô hạn |
| Per-destination/global quota | Không nhân budget lên quá mức khi nhiều Channel |
| Process/container memory | Bảo vệ tổng bộ nhớ vượt ngoài phần sender sở hữu |

## 21. Các anti-pattern cần tránh

| Anti-pattern | Điều gì có thể xảy ra? | Cách thay thế |
| --- | --- | --- |
| Gọi `connect()` rồi `writeAndFlush()` ngay, không kiểm tra Future | Write khi Channel chưa active hoặc connect đã fail | Gate theo connect success và protocol readiness |
| Clone payload trước khi kiểm tra budget | Tích tụ heap ngay cả khi queue đầy | Reserve trước copy |
| `eventLoop.execute` trước khi admission | Runnable queue có thể không giới hạn | Admission ở producer trước schedule |
| Chỉ giới hạn số message | Một vài message cực lớn vẫn gây OOM | Thêm max payload và tổng byte |
| Chỉ giới hạn số byte | Hàng triệu message rất nhỏ làm metadata tăng | Thêm max message count |
| Trả quota ngay lúc submit | Netty outbound vẫn giữ data trong khi producer gửi thêm | Giữ quota tới local write completion |
| Coi `WriteBufferWaterMark` là hard cap | Caller vẫn có thể enqueue tiếp | Check `isWritable` và giới hạn app queue/in-flight |
| Drain toàn queue khi connect success | Burst memory/latency, peer quá tải | Drain theo writable và in-flight budget |
| Drain khi mới TCP connected dù TLS chưa xong | Gửi dữ liệu sai phase hoặc trước xác thực | Đợi TLS/application readiness |
| Không tách handshake control và app queue | Handshake bị chính gate chặn | Control path riêng/budget riêng |
| Block EventLoop khi queue đầy | Latency của nhiều Channel tăng, có thể deadlock | Fail-fast hoặc flow control async |
| Giữ `ByteBuf` chờ mà không định nghĩa owner | Leak/double release | Copy snapshot hoặc ownership contract rõ |
| Release ByteBuf sau `writeAndFlush` | Double release/use-after-release | Outbound nhận ownership |
| Retry mọi message khi disconnect | Có thể thực hiện nghiệp vụ trùng | Request ID/idempotency/ACK |
| Nhiều connect attempts song song khi backlog tăng | Connection storm, thêm tài nguyên | Một connection state machine/endpoint |
| Stop rồi không fail pending futures | Caller chờ vô hạn | Fail-all/cleanup terminal |
| Gọi shutdown group trước stop sender | Không schedule được cleanup | Stop và drain/fail state trước shutdown |
| Gọi `CompletableFuture.get()` trong EventLoop | Block event loop, deadlock | `whenCompleteAsync` hoặc callback nhẹ |
| Chỉ đo heap mà bỏ qua direct memory | Không tìm thấy nguồn tăng RSS | Đo cả heap/direct/RSS/OS |
| Tưởng writeFuture success là remote ACK | Mất hoặc lặp request nghiệp vụ | Response/ACK riêng |

## 22. Checklist review trước khi triển khai

Một pre-connect queue đáng tin cậy cần trả lời rõ:

1. **Owner:** thành phần nào chịu trách nhiệm giữ request trước connect?
2. **Admission:** budget được reserve trước hay sau copy, allocate và schedule?
3. **Count:** có giới hạn số message lẫn tổng byte chưa settled?
4. **Single message:** có `MAX_PAYLOAD` và validation trước cấp phát?
5. **Threading:** state queue có được confined trên một EventLoop hoặc đồng bộ đúng?
6. **Connect:** chỉ mở drain khi connectFuture thành công?
7. **TLS/app handshake:** nếu có, drain có đợi readiness phù hợp?
8. **Control path:** handshake data có bị app queue chặn không?
9. **Backpressure:** có check writable và giới hạn in-flight?
10. **Ordering:** FIFO có đúng với protocol và yêu cầu nghiệp vụ?
11. **Failure:** connect failure/cancel, write failure và close có fail toàn bộ pending?
12. **Cancellation:** nếu public API cho cancel, có đúng semantics chưa?
13. **TTL:** những item hết hạn được dọn ngay cả khi không có I/O?
14. **Retry:** không tự resend item có outcome không chắc chắn thiếu idempotency?
15. **Shutdown:** stop sender trước EventLoopGroup, không giữ thread/timer?
16. **Metrics:** có gauge, reject counters, queue age và p99?
17. **Global budget:** nhiều Channel có thể cộng quota vượt memory limit?
18. **Tests:** đã test pre-connect overflow, connect success/failure, slow receiver và lifecycle?
19. **Security:** không log credential, không gửi app data trước TLS/authentication?
20. **Ownership:** không release trùng ByteBuf sau outbound write và không leak khi drop?

## 23. Bài tập thực hành

### Bài A — Tính dung lượng hàng đợi

Một client nhận 1.500 message/s trong 4 giây trước khi connect thành công. Mỗi payload dài 2 KiB và length prefix 4 byte.

1. Có bao nhiêu message được tạo trước connect?
2. Tổng payload bytes và tổng `cost_i` là bao nhiêu?
3. Nếu `MAX_MESSAGES=2.000`, `MAX_HELD_BYTES=2 MiB`, giới hạn nào bị chạm trước?
4. Caller cần nhận backpressure như thế nào khi queue đầy?

### Bài B — Tìm lỗi “queue đã bounded”

Code:

~~~java
void send(byte[] payload) {
    ByteBuf copy = Unpooled.copiedBuffer(payload);
    eventLoop.execute(() -> {
        if (queue.size() < 100) {
            queue.addLast(copy);
        } else {
            copy.release();
        }
    });
}
~~~

Hãy giải thích tại sao memory vẫn có thể tăng trước khi `queue.size()==100`. Sửa bằng admission theo message và byte **trước copy và trước `eventLoop.execute`**. Nếu `execute` bị từ chối, ai chịu trách nhiệm release?

### Bài C — Admission đồng thời

Tạo 16 producer threads cùng gọi `send` trước `start`. Kiểm tra tổng accepted không vượt giới hạn, kể cả khi các threads race. So sánh việc dùng một lock cho hai counters với hai counter nguyên tử độc lập.

### Bài D — Không drain quá sớm

Một client bật TLS và phải xác thực certificate. Sau TCP connect success, code lập tức drain queue. Hãy tìm lỗi. Thêm `markProtocolReady()` chỉ sau TLS handshake và application HELLO/WELCOME/READY, và timeout cho handshake.

### Bài E — Slow server

Một server nhận connection nhưng rất chậm đọc. Client có queue 256 KiB và in-flight cap 64 KiB. Theo dõi `channel.isWritable`, số pending writes, queued bytes và local write latency. Chỉ ra vì sao **watermark không phải hard cap** và làm thế nào để không tạo thêm byte khi Channel unwritable.

### Bài F — Hủy request đang chờ

Mở rộng `Pending` với trạng thái `WAITING/SUBMITTED/SETTLED`. Khi caller hủy một message còn WAITING, loại nó khỏi queue trên EventLoop, trả quota và fail promise. Khi đã SUBMITTED, giải thích vì sao hủy Future ở caller **không có nghĩa byte đã được thu hồi từ TCP**.

### Bài G — TTL và deadline

Một telemetry message chỉ hữu ích trong 2 giây. Client mất 10 giây để connect. Thiết kế timer hủy item đã quá hạn trước khi gửi, ngay cả khi connect còn pending. Xác minh reservation luôn được trả đúng một lần.

### Bài H — Reconnect và idempotency

Client submit lệnh tạo hóa đơn, writeFuture thành công nhưng connection mất trước ACK. Có được tự gửi lại? Thiết kế request ID, idempotency key, retry policy và cơ chế tra cứu trạng thái. Phân biệt “chưa submit” với “đã submit nhưng outcome không chắc chắn”.

### Bài I — Global budget

Một process kết nối 200 endpoints, mỗi endpoint giữ tối đa 256 KiB. Tính budget tổng. Thiết kế thêm một global limiter để không vượt 16 MiB chấp nhận dữ liệu đang chờ. Nêu cách xử lý fairness giữa các endpoints.

### Bài J — Kiểm thử hai loại Future

Viết test có một message được nhận trước connect. Xác minh `sendFuture` còn pending, sau khi connect và local write thì complete. Tiếp tục dùng server ACK thực để chứng minh `writeFuture` và `businessAck` là hai kết quả khác nhau.

### Bài K — Sửa double release

Cho code:

~~~java
ByteBuf bytes = ctx.alloc().ioBuffer(128);
bytes.writeBytes(payload);
ctx.writeAndFlush(bytes)
   .addListener(f -> bytes.release());
~~~

Tìm lỗi ownership. Viết lại để Netty quản lý buffer đã submit; nếu một lỗi validation xảy ra **trước** `writeAndFlush`, giải phóng buffer ở nhánh đó.

### Bài L — Sizing theo SLO

Một service có SLO p99 latency 100 ms và producer rate 20.000 req/s. Connect có thể mất 5 giây khi failover. Bạn có nên giữ toàn bộ 100.000 request trong RAM? Trình bày các lựa chọn reject nhanh, durable queue, batching, coalescing và idempotency. Giải thích vì sao cấu hình không thể chỉ dựa trên dung lượng RAM còn trống.

## 24. Câu hỏi tự đánh giá

1. Vì sao `Bootstrap.connect()` trả Future không có nghĩa Channel đã ready?
2. Những dữ liệu nào có thể nằm trong queue ứng dụng trước connect?
3. `ChannelOutboundBuffer` khác pre-connect queue như thế nào?
4. Tại sao cần admission trước `eventLoop.execute()`?
5. Vì sao chỉ kiểm tra `queue.size()` chưa đủ chống OOM?
6. `MAX_HELD_BYTES` nên tính cả message đang in-flight không?
7. Nếu `writeFuture` thành công, peer đã xử lý message chưa?
8. `WriteBufferWaterMark` là hard cap hay tín hiệu writable?
9. `isWritable=false` có ngăn caller tự gọi `writeAndFlush` không?
10. Vì sao không nên đẩy hết backlog vào Channel ngay sau connect?
11. Khi TLS được bật, khi nào mới nên drain application message?
12. Control handshake có thể bị deadlock với app queue ra sao?
13. `byte[]` snapshot giải quyết ownership ở pre-connect queue như thế nào?
14. Nếu queued item là `ByteBuf`, ai release khi connect failure?
15. Tại sao `release` sau `writeAndFlush` có thể là double release?
16. Deadline của queued item khác request response timeout thế nào?
17. Vì sao `CompletableFuture.cancel` không tự ngăn data đã submit?
18. Tại sao reconnect phải đi kèm idempotency semantics?
19. Một client có nhiều Channel cần giới hạn global budget không?
20. Vì sao `EmbeddedChannel` không chứng minh TCP connect?
21. Khi stop sender cần xử lý pending futures và EventLoop ra sao?
22. Những metric nào giúp phân biệt producer overload với slow receiver?
23. Khi nào nên coalesce trạng thái thay vì giữ FIFO tất cả update?
24. Nếu server không thể nhận data trong nhiều phút, khi nào phải chuyển sang durable queue?

**Tiêu chí hoàn thành:** Người học có thể giải thích và triển khai cơ chế **pre-connect admission → bounded waiting queue → readiness gate → writable/in-flight-controlled drain → writeFuture settlement**, với giới hạn message/byte ngay từ producer, bảo đảm không tích tụ vô hạn trước khi EventLoop kịp chạy, phân biệt kết quả ghi cục bộ với ACK nghiệp vụ và kiểm thử được cả overflow lẫn TCP connect thật.

## 25. Tài liệu tham khảo

- **Netty 4.1 — Bootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html — khởi động TCP client và `connect()`.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — kết quả bất đồng bộ của connect/write/close.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — callback không blocking khi Future hoàn tất.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — `writeAndFlush`, `isActive`, `isWritable` và `closeFuture`.
- **Netty 4.1 — ChannelOutboundBuffer:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html — pending outbound writes và memory accounting.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — `CONNECT_TIMEOUT_MILLIS`, `WRITE_BUFFER_WATER_MARK`.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html — low/high watermark và writability.
- **Netty 4.1 — EventLoop:** https://netty.io/4.1/api/io/netty/channel/EventLoop.html — thực thi task theo EventLoop.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html — TCP client Channel NIO.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — thêm length-prefix cho outbound message.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — tách TCP frame ở server.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — auto-release inbound ByteBuf.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshake và readiness.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử pipeline trong bộ nhớ.
- **Netty — Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership và `retain/release` của ByteBuf.
