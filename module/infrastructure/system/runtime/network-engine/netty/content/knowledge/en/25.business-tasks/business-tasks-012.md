# Virtual thread trong tác vụ nghiệp vụ và giới hạn đối với EventLoop

## 1. Bài toán và mục tiêu

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server mạng bất đồng bộ bằng `EventLoop`, `Channel` và `ChannelPipeline`; xử lý TCP/UDP, codec, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Một đặc điểm nền tảng của Netty là **một EventLoop có thể phục vụ nhiều kết nối**, vì vậy tác vụ blocking trên EventLoop có thể làm chậm hàng loạt kết nối.

Java 21 đưa **virtual thread** vào nền tảng Java như một tính năng chính thức (JEP 444). Virtual thread cho phép viết mã nghiệp vụ theo phong cách đồng bộ, trực quan, đồng thời giảm chi phí phải dành riêng một platform thread cho nhiều tác vụ đang **chờ I/O**. Điều này đặc biệt hữu ích khi hệ thống vẫn phải dùng JDBC, SDK HTTP đồng bộ hoặc thư viện blocking.

Tuy nhiên, virtual thread **không tự biến callback EventLoop thành non-blocking**, cũng không thay thế chính sách giới hạn tải. Đối với Netty, mô hình thực dụng là:

- EventLoop nhận, giải mã và kiểm tra yêu cầu nhanh.
- Tác vụ nghiệp vụ có thể chờ được đưa sang virtual thread.
- Kết quả quay về đúng `Channel`/stream thông qua callback hoặc tác vụ chạy trên ngữ cảnh thích hợp.
- Ứng dụng giới hạn số tác vụ được nhận, số kết quả đang chờ, kích thước response và áp lực ghi.
- Khi Channel đóng, request hết hạn hoặc hệ thống shutdown, kết quả đến muộn được xử lý theo chính sách.

Sau bài học, bạn cần phân biệt được virtual thread với platform thread, hiểu giới hạn của EventLoop, triển khai offload đúng cách trong Netty và kiểm tra hệ thống dưới tải thay vì chỉ dựa trên số lượng thread tạo được.

## 2. EventLoop, platform thread và virtual thread

### 2.1. Vì sao EventLoop không nên chờ blocking?

Một `NioEventLoop` thường chạy trên một platform thread và lặp lại công việc I/O, sự kiện Channel, scheduled task và callback. Một EventLoop có thể phụ trách nhiều Channel.

```text
                  NioEventLoop (platform thread)
                    │
         ┌──────────┼──────────┐
         ▼          ▼          ▼
      Channel A  Channel B  Channel C
       đọc TCP    ghi TCP   TLS handshake
         │
         └── channelRead0() chờ JDBC 400 ms
                   │
                   └── Những Channel cùng EventLoop bị ảnh hưởng
```

Nếu `channelRead0()` gọi `Thread.sleep(...)`, `Future.get()`, JDBC đồng bộ hoặc I/O mạng blocking, thread đang chạy EventLoop bị giữ lại. Trong khoảng đó EventLoop khó xử lý những sự kiện khác đúng hạn. Hệ quả có thể là tăng latency, chậm flush, timeout TLS, mất nhịp heartbeat hoặc tích tụ `ByteBuf`.

Lỗi không nằm ở cú pháp đồng bộ, mà ở **việc chờ trong đúng thread cần tiến hành I/O cho nhiều kết nối**.

### 2.2. Virtual thread là gì?

Virtual thread là `java.lang.Thread` do JVM quản lý với chi phí nhỏ hơn platform thread trong nhiều tình huống. Khi virtual thread thực hiện **thao tác blocking được JVM hỗ trợ**, JVM thường có thể tạm dừng virtual thread và nhường platform thread đang chạy nó (carrier) cho công việc khác. Khi I/O sẵn sàng, virtual thread được lên lịch chạy tiếp.

```text
Platform thread / carrier pool
      │             │
      ├── VT-1: query DB → park (đang chờ)
      ├── VT-2: gọi API → park (đang chờ)
      ├── VT-3: xử lý ngắn → chạy
      └── VT-4: chờ tiếp → park
```

Virtual thread vẫn có call stack, exception, `ThreadLocal` và cách lập trình gần giống thread truyền thống. Nó phù hợp với **task-per-request**, nhất là tác vụ có nhiều thời gian chờ.

Nhưng virtual thread không làm CPU chạy nhanh hơn. Một phép nén 500 ms CPU vẫn tiêu tốn năng lực CPU tương ứng; tạo thêm 100.000 virtual thread chạy CPU không tạo thêm lõi xử lý.

### 2.3. Bảng so sánh trong ứng dụng Netty

| Thuộc tính | Netty EventLoop | Platform worker thread | Virtual worker thread |
|---|---|---|---|
| Vai trò chính | Quản lý nhiều kết nối I/O bất đồng bộ | Chạy tác vụ trong pool hữu hạn | Chạy một tác vụ kiểu blocking theo luồng nhẹ |
| Chờ I/O đồng bộ | Cần tránh | Có thể, nhưng chiếm một OS thread | Có thể hiệu quả nếu thao tác hỗ trợ parking/unmount |
| CPU-bound kéo dài | Cần tránh | Có thể với pool sizing thích hợp | Không tăng năng lực CPU; vẫn cần giới hạn |
| Số lượng | Thường tương ứng quy mô CPU/I/O | Hữu hạn, theo policy | Có thể nhiều, nhưng không được nhận việc vô hạn |
| State theo Channel | Vị trí thích hợp để tuần tự hóa | Cần phối hợp/đồng bộ | Cần chuyển kết quả về nơi quản lý state |
| Backpressure | Qua writability, read control, protocol | Do ứng dụng cấu hình | Do ứng dụng cấu hình; VT không tự tạo backpressure |

**Ý cần nhớ:** Netty đã sử dụng I/O không chặn thông qua event-driven model. Virtual thread phát huy giá trị ở **phần nghiệp vụ phụ thuộc API blocking**, không nhất thiết ở chính cơ chế socket I/O của Netty.

## 3. Ngữ cảnh thực thi nào nên chạy công việc gì?

Một đường xử lý request có thể có các giai đoạn:

| Công việc | Ngữ cảnh nên cân nhắc | Vì sao |
|---|---|---|
| Nhận socket bytes, TLS unwrap, decode frame | Netty EventLoop | Đây là công việc của I/O pipeline |
| Kiểm tra cú pháp ngắn, giới hạn kích thước, request ID | EventLoop | Ít CPU, cần thao tác nhanh với state kết nối |
| JDBC blocking, gọi HTTP client đồng bộ, chờ SDK | Virtual thread hoặc worker phù hợp | Có thể chờ lâu mà không giữ platform thread riêng nếu thư viện/JVM hỗ trợ |
| Mã hóa ảnh, tính toán mật mã nặng, xử lý CPU dài | CPU pool hữu hạn | Virtual thread không thay đổi số lõi CPU |
| Tạo phản hồi nhỏ, kiểm tra Channel còn sống | Channel EventLoop | Dễ bảo toàn state và thứ tự |
| Ghi/flush response về pipeline | Netty outbound trên đúng Channel | Đảm bảo đi qua encoder/TLS đúng vị trí |
| Quan sát kết quả ghi | `ChannelFuture` listener | Ghi bất đồng bộ; không block để đợi |
| Cleanup timeout và Channel lifecycle | EventLoop/tầng quản lý request | Tránh race và gửi response sau khi đã hủy |

Nguyên tắc thực hiện: **công việc có thể blocking đi ra ngoài EventLoop; việc điều khiển state của một Channel quay lại EventLoop**.

### 3.1. Sơ đồ xử lý đề xuất

```mermaid
sequenceDiagram
    participant Client
    participant EL as Netty EventLoop
    participant VT as Virtual Thread
    participant DB as Blocking database
    Client->>EL: Request bytes
    Note over EL: Decoder, validate, bounded admission
    EL->>VT: executor.execute(task)
    Note over EL: Tiếp tục I/O cho các Channel
    VT->>DB: JDBC query
    Note over VT: Park khi chờ I/O (nếu được hỗ trợ)
    DB-->>VT: Business result
    Note over VT: Release business permit
    VT->>EL: channel.eventLoop().execute(callback)
    Note over EL: Kiểm tra Channel/state/backpressure
    EL-->>Client: writeAndFlush(response) qua pipeline
    Note over EL: Theo dõi ChannelFuture
```

Mũi tên từ virtual thread về EventLoop là thao tác **lập lịch callback**, không phải chờ đồng bộ. Kết quả có thể đến sau khi client đã đóng kết nối, nên callback phải kiểm tra trạng thái ở thời điểm ghi.

## 4. Khởi tạo và sử dụng virtual thread trong Java 21+

Virtual thread là API của Java, không phải tính năng riêng của Netty. Hai cách phổ biến:

### 4.1. Tạo một virtual thread cho một công việc nhỏ

```java
Thread task = Thread.startVirtualThread(() -> {
    String result = blockingService.load("item-42");
    System.out.println(result);
});
```

`Thread.startVirtualThread(...)` tạo và bắt đầu một virtual thread. Đoạn mã chỉ minh họa API; trong Netty, việc gọi `System.out.println` trên đường nóng, không giới hạn số task hoặc không xử lý exception không phải kiến trúc sản xuất.

### 4.2. Dùng ExecutorService theo mô hình mỗi tác vụ một virtual thread

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService businessTasks =
        Executors.newVirtualThreadPerTaskExecutor();

businessTasks.execute(() -> {
    // Có thể chạy JDBC/SDK blocking đã được lựa chọn cẩn thận.
    processBusinessRequest();
});
```

Executor này tạo virtual thread mới cho từng task được nhận. Nó khác với `Executors.newFixedThreadPool(n)`: tham số giới hạn số worker **không tồn tại** trong `newVirtualThreadPerTaskExecutor()`. Vì thế, nếu 100.000 request đến cùng lúc và cứ gọi `execute(...)`, ứng dụng có thể tạo 100.000 tác vụ và gây quá tải database, connection pool, memory hoặc downstream.

**Không dùng số virtual thread làm cơ chế giới hạn tải.** Hãy giới hạn việc nhận công việc bằng semaphore, bounded queue, credit, rate limiter, số request in-flight hoặc chính sách reject.

### 4.3. Vòng đời executor

Tạo executor ở vòng đời ứng dụng/service và dùng chung giữa nhiều Channel. Khi shutdown, cần:

1. Ngừng nhận request mới.
2. Đặt thời hạn drain/cancel task còn lại.
3. Đóng Channel theo đúng giao thức.
4. Shutdown executor và tài nguyên downstream.

Trên Java 21+, `ExecutorService.close()` có thể **chờ các tác vụ còn chạy kết thúc**. Không gọi `close()` hoặc `awaitTermination()` ngay trong EventLoop. Việc shutdown/đợi nên được điều phối bởi luồng quản lý vòng đời ứng dụng.

## 5. Vì sao không thay Netty EventLoop bằng virtual thread?

Netty `EventLoop` điều phối readiness của socket, event dispatch, handler pipeline và scheduler trong một mô hình có tính nhất quán rõ. Virtual thread là một **đơn vị chạy tác vụ** theo API Java; hai cơ chế giải quyết những bài toán khác nhau.

Không nên thực hiện các suy luận sau:

- "Virtual thread nhẹ nên có thể `Thread.sleep(...)` trong `channelRead0()`." Callback vẫn đang chạy trên **EventLoop hiện tại**, không tự chuyển thành virtual thread.
- "Chỉ cần `Thread.ofVirtual()` cho toàn bộ EventLoopGroup." Cách này không tự biến pipeline thành task-per-request, và có thể đi ngược giả định vòng đời/thread của transport. Đừng thay EventLoop implementation của Netty tùy tiện.
- "Có virtual thread thì không cần `ChannelFuture`." Netty write vẫn là bất đồng bộ; future ghi và khả năng peer nhận/ACK là các vấn đề riêng.
- "Tạo một virtual thread cho mỗi `ByteBuf` inbound là luôn tối ưu." Cần xem framing, kích thước message, quota, ordering, flow control và chi phí task scheduling.

Có thể thiết kế một Netty handler được dispatch qua `EventExecutorGroup` riêng, nhưng `ctx.executor()` khi đó có thể **không phải Channel I/O EventLoop**. Virtual thread executor cho business task và `DefaultEventExecutorGroup` cho callback handler là hai mô hình khác nhau; cần hiểu rõ ngữ cảnh thực thi trước khi kết hợp.

## 6. Thiết kế luồng TCP request/response có giới hạn

Ta xây dựng ví dụ:

- Server nhận request text một dòng, ví dụ `LOOKUP item-42\n`.
- Decoder giới hạn tối đa 4 KiB mỗi request.
- Một `BlockingBusinessService` có thể thực hiện JDBC/HTTP đồng bộ.
- Mỗi Channel xử lý tối đa **một request đang chờ** trong ví dụ.
- Toàn service cho tối đa 64 tác vụ nghiệp vụ đồng thời.
- Kết quả được đưa về EventLoop, ghi qua `StringEncoder`.
- Nếu hệ thống bận, trả `BUSY\n`; nếu Channel đóng trước, bỏ kết quả.
- Khi write future hoàn tất, mới cho Channel nhận request tiếp.

**Đây là một policy single-flight cho giao thức TCP đơn giản.** HTTP/2, WebSocket và giao thức có pipelining cần cơ chế cấp quota riêng phù hợp với frame/control stream và request ID.

### 6.1. Khởi tạo tài nguyên ở mức server

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

// Khởi tạo một lần khi server bắt đầu.
ExecutorService virtualTasks =
        Executors.newVirtualThreadPerTaskExecutor();

Semaphore businessSlots = new Semaphore(64, true);

// Service dùng chung, phải thread-safe hoặc có concurrency contract riêng.
BlockingBusinessService service = new DatabaseLookupService();

// Khi shutdown: ngừng nhận request rồi shutdown executor có thời hạn.
// Không await hoặc close executor ngay trong Netty EventLoop.
```

`Semaphore(64, true)` là giới hạn **tác vụ nghiệp vụ đang chạy/đang được nhận**. Dùng `tryAcquire()` trước khi submit từ EventLoop để **không chặn EventLoop**. Tham số fairness chỉ ảnh hưởng cách cấp permit khi có người chờ; `tryAcquire()` không tạo queue chờ theo policy này.

Hạn mức 64 là ví dụ. Nếu JDBC connection pool chỉ có 16 connection, việc nhận 64 task có thể khiến 48 task chờ connection pool. Cần lựa chọn concurrency theo năng lực thực của downstream, không dựa vào khả năng tạo virtual thread của JVM.

### 6.2. Interface nghiệp vụ

```java
interface BlockingBusinessService {
    // Không chạy method blocking này trên EventLoop.
    String lookup(String key) throws Exception;
}
```

Trong ví dụ, `DatabaseLookupService` là implementation do ứng dụng cung cấp; việc truy vấn thực cần timeout và xử lý lỗi ở chính driver/client.

### 6.3. Cấu hình pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

final class BusinessInitializer extends ChannelInitializer<SocketChannel> {
    private final ExecutorService tasks;
    private final Semaphore slots;
    private final BlockingBusinessService service;

    BusinessInitializer(ExecutorService tasks,
                        Semaphore slots,
                        BlockingBusinessService service) {
        this.tasks = tasks;
        this.slots = slots;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Nếu dùng TLS, đặt SslHandler trước các decoder plaintext.
        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
        // Mỗi Channel nhận một handler có state riêng.
        p.addLast("business", new VirtualThreadBusinessHandler(
                tasks, slots, service));
    }
}
```

`LineBasedFrameDecoder` cung cấp framing dòng; `StringDecoder` chuyển `ByteBuf` thành `String` bất biến trước khi bàn giao cho nghiệp vụ. `StringEncoder` xử lý chiều outbound. Ví dụ tập trung vào luồng xử lý, không bao gồm `ServerBootstrap`, bind, TLS certificates hoặc DI framework.

### 6.4. Handler offload và gửi kết quả về đúng Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

final class VirtualThreadBusinessHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_RESPONSE_UTF8_BYTES = 1024;

    private final ExecutorService virtualTasks;
    private final Semaphore businessSlots;
    private final BlockingBusinessService service;

    // State riêng từng Channel, chỉ được truy cập trên EventLoop.
    private boolean requestInFlight;

    VirtualThreadBusinessHandler(
            ExecutorService virtualTasks,
            Semaphore businessSlots,
            BlockingBusinessService service) {
        this.virtualTasks = virtualTasks;
        this.businessSlots = businessSlots;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        if (requestInFlight) {
            // Protocol ví dụ không chấp nhận request pipelining.
            ch.close();
            return;
        }
        if (!ch.isActive()) {
            return;
        }

        // Không chặn EventLoop bằng acquire().
        if (!businessSlots.tryAcquire()) {
            ctx.writeAndFlush("BUSY\n");
            return;
        }

        requestInFlight = true;
        ch.config().setAutoRead(false); // Chính sách riêng cho TCP single-flight.

        final String immutableRequest = request.strip();
        try {
            virtualTasks.execute(() -> {
                final String response;

                try {
                    String value = service.lookup(immutableRequest);
                    if (value == null) {
                        response = "ERROR\n";
                    } else {
                        String safe = value.replace('\r', ' ')
                                           .replace('\n', ' ');
                        response = safe.getBytes(StandardCharsets.UTF_8).length
                                <= MAX_RESPONSE_UTF8_BYTES
                                ? "OK " + safe + "\n"
                                : "ERROR_TOO_LARGE\n";
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    response = "ERROR_INTERRUPTED\n";
                } catch (Exception failure) {
                    // Không trả stack trace hoặc chi tiết database về client.
                    response = "ERROR\n";
                } finally {
                    // Permit giới hạn concurrency của business task.
                    businessSlots.release();
                }

                try {
                    // Trở về EventLoop trước khi chạm Channel state.
                    ch.eventLoop().execute(() -> {
                        if (!ch.isActive()) {
                            // Kết quả đến muộn; chặn gửi trên Channel đã đóng.
                            return;
                        }
                        if (!ch.isWritable()) {
                            // Ví dụ chọn ngắt client bị nghẽn outbound.
                            ch.close();
                            return;
                        }

                        ctx.writeAndFlush(response).addListener(future -> {
                            if (!future.isSuccess()) {
                                ch.close();
                                return;
                            }
                            requestInFlight = false;
                            if (ch.isActive()) {
                                ch.config().setAutoRead(true);
                            }
                        });
                    });
                } catch (RejectedExecutionException eventLoopStopped) {
                    // EventLoop đang shutdown; response là String nên
                    // không có ByteBuf riêng cần giải phóng.
                }
            });
        } catch (RejectedExecutionException executorStopped) {
            // Task không được nhận: trả lại permit.
            businessSlots.release();
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                requestInFlight = false;
                if (!future.isSuccess()) {
                    ch.close();
                } else if (ch.isActive()) {
                    ch.config().setAutoRead(true);
                }
            });
        }
    }
}
```

### 6.5. Từng quyết định trong ví dụ

**A. Admission được quyết định trên EventLoop.** `businessSlots.tryAcquire()` thành công thì mới submit. Không có hàng nghìn virtual thread được tạo chỉ để đứng chờ `Semaphore.acquire()`; hệ thống từ chối sớm khi downstream đã đầy.

**B. DTO trước worker.** `String` là bất biến, không có reference counting như `ByteBuf`. Worker được phép giữ `immutableRequest` sau khi callback inbound kết thúc.

**C. Worker xử lý blocking.** `service.lookup(...)` chạy trên virtual thread. Nếu JDBC driver hoặc SDK có thao tác chờ được hỗ trợ, JVM có thể park/unmount virtual thread. Việc này không làm cho truy vấn DB nhanh hơn, nên cần timeout và hạn mức connection pool.

**D. Permit luôn được trả.** Khối `finally` giải phóng quota nghiệp vụ kể cả khi service throw exception. Nếu executor từ chối task trước lúc chạy, nhánh `catch` bên ngoài giải phóng permit.

**E. Kết quả quay lại EventLoop.** State `requestInFlight` và việc bật lại đọc được thực hiện trên EventLoop, sau khi write future thông báo hoàn tất. Worker không trực tiếp sửa state của handler.

**F. Kiểm tra lifecycle và writability.** Trong thời gian worker chạy, client có thể đóng. Mẫu này bỏ kết quả nếu Channel không active; khi outbound unwritable thì đóng theo policy minh họa. Production có thể dùng bounded result queue và `channelWritabilityChanged(...)` thay cho việc đóng.

**G. Điều khiển inbound read.** `setAutoRead(false)` hạn chế đọc thêm request trong protocol TCP single-flight. Nó **không thu hồi** những request đã được decode hoặc inbound data đã sẵn có; nhánh `requestInFlight` xử lý trường hợp nhiều message đến trong cùng lượt read.

**H. Đường write đúng pipeline.** Từ `BusinessHandler` ở sau `StringEncoder`, `ctx.writeAndFlush(String)` đi ngược qua encoder. Nếu có TLS, `SslHandler` phải nằm trước decoder/encoder plaintext để outbound được mã hóa.

### 6.6. Những giới hạn quan trọng của ví dụ

Đoạn code chỉ minh họa đường đi end-to-end. Trước production cần hoàn thiện:

- Timeout tác vụ nghiệp vụ; nếu client đóng, vẫn cần hạn chế thời gian query và hủy khi API cho phép.
- Quota kết quả đã xử lý nhưng chưa ghi, tổng số Channel đang single-flight và pending outbound bytes.
- Chính sách retry, idempotency, error code và truy vết request ID.
- Timeout write, overload response, client đọc chậm và graceful shutdown.
- Kiểm soát quyền khi dùng `setAutoRead(false)`; với TLS/WebSocket/HTTP/2, việc dừng đọc có thể giữ cả control frame, không áp dụng nguyên mẫu.
- Tính thread-safe của service và mọi shared state. Virtual thread không biến object shared thành an toàn tự động.

## 7. Backpressure: virtual thread không làm biến mất nút nghẽn

Một hệ thống có thể tạo hàng chục nghìn virtual thread đang chờ I/O mà không cần hàng chục nghìn platform thread. Nhưng downstream vẫn có giới hạn: số kết nối database, tốc độ disk, số request API/giây và memory.

Nếu mọi request được nhận vô hạn, số tác vụ đang chờ vẫn có thể tăng khổng lồ.

### 7.1. Phân biệt ba loại giới hạn

| Nguồn áp lực | Ví dụ | Cơ chế nên dùng |
|---|---|---|
| **Admission** | 100.000 request chờ DB | `tryAcquire()`, bounded queue, rate limit, số in-flight tối đa |
| **Business resource** | JDBC pool chỉ có 16 connection | Connection pool limit, timeout, circuit breaker |
| **Outbound response** | Client TCP đọc chậm | `Channel.isWritable()`, `WriteBufferWaterMark`, bounded response buffer, timeout |

Có thể dùng `Semaphore` theo từng downstream, đồng thời giữ quota riêng cho mỗi Channel và quota tổng theo server. Không nên lấy `Thread.activeCount()` hoặc số virtual thread làm chỉ số duy nhất của áp lực hệ thống.

### 7.2. Lỗi phổ biến: chuyển chỗ hàng đợi

**Sai về mô hình:**

```java
// Tạo virtual thread vô hạn, rồi mới đứng chờ quota trong mỗi task.
virtualTasks.execute(() -> {
    semaphore.acquire(); // Hàng nghìn VT có thể đợi ở đây.
    try {
        callDatabase();
    } finally {
        semaphore.release();
    }
});
```

Đoạn mã minh họa có cả vấn đề `InterruptedException` chưa được xử lý để biên dịch; điều quan trọng hơn là **đặt quota sau submit** khiến lượng task đã tạo chưa được giới hạn.

**Thích hợp hơn trong handler Netty:**

```java
if (!semaphore.tryAcquire()) {
    rejectOrPauseProducer();
    return;
}
try {
    virtualTasks.execute(() -> {
        try {
            callDatabase();
        } finally {
            semaphore.release();
        }
    });
} catch (RejectedExecutionException e) {
    semaphore.release();
    rejectOrPauseProducer();
}
```

`rejectOrPauseProducer()` là hàm nghiệp vụ giả định. Quan trọng là **không dùng `acquire()` trên EventLoop**. Bản production vẫn cần giới hạn response chưa gửi, xử lý timeout và thread interruption.

### 7.3. Kết quả xếp hàng sau worker cũng cần giới hạn

Giới hạn chỉ tác vụ đang chạy chưa chắc chặn toàn bộ áp lực. Nếu EventLoop bị nghẽn và các virtual thread liên tục hoàn tất, callback kết quả có thể tích tụ trong hàng đợi task của EventLoop hoặc queue của ứng dụng.

Vì vậy:

1. Giữ response nhỏ hoặc kiểm tra kích thước trước khi tạo `ByteBuf`.
2. Hạn chế request in-flight theo Channel, theo người dùng và tổng service.
3. Nếu cần lưu response chờ write, dùng queue có giới hạn theo **số phần tử và số byte**.
4. Khi `Channel.isWritable() == false`, dừng hoặc giảm đầu vào; không busy-wait hay reschedule response vô hạn.
5. Theo dõi event-loop lag, callback queue, outbound pending bytes, số lượng virtual tasks và latency.

Virtual thread làm rẻ hơn việc **chờ trên thread**, nhưng không làm rẻ đi dung lượng dữ liệu phải giữ hay khả năng thực tế của peer.

## 8. ByteBuf và quyền sở hữu khi vượt ranh giới thread

### 8.1. Lỗi nguy hiểm khi giữ ByteBuf inbound

`SimpleChannelInboundHandler<ByteBuf>` thường tự release inbound buffer khi `channelRead0(...)` kết thúc. Nếu chỉ chuyền tham chiếu đến virtual thread, callback có thể truy cập dữ liệu đã được giải phóng:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    virtualTasks.execute(() -> {
        // SAI: input có thể đã auto-release.
        consume(input);
    });
}
```

Đây là lỗi reference counting, hoàn toàn không liên quan tới việc virtual thread có nhẹ hay không.

### 8.2. Cách khuyến nghị: tạo dữ liệu nghiệp vụ độc lập

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    if (input.readableBytes() > 4096) {
        ctx.close();
        return;
    }

    byte[] copy = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), copy);

    // Tạo DTO bất biến từ copy trên EventLoop nếu bước parse ngắn;
    // hoặc giao copy cho worker nếu parse tốn CPU nhưng có quota.
    submitBoundedBusinessWork(ctx.channel(), copy);
}
```

Bản sao thuộc quyền sở hữu của ứng dụng, không bị ảnh hưởng bởi auto-release của inbound `ByteBuf`. Cần hạn chế kích thước trước khi cấp phát để tránh payload khổng lồ.

### 8.3. Khi cần retain buffer

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf retained = input.retainedDuplicate();
    if (!businessSlots.tryAcquire()) {
        retained.release();
        return;
    }

    try {
        virtualTasks.execute(() -> {
            try {
                readOnlyProcess(retained);
            } finally {
                retained.release();
                businessSlots.release();
            }
        });
    } catch (RejectedExecutionException e) {
        retained.release();
        businessSlots.release();
    }
}
```

`retainedDuplicate()` cho phép giữ view có reference count phù hợp, nhưng vùng nhớ bên dưới vẫn có thể được chia sẻ. Không đồng thời sửa/đọc cùng vùng memory mà thiếu quy tắc ownership. Nếu nhiệm vụ bất đồng bộ có thể kéo dài, giữ direct buffer lâu cũng có chi phí; copy DTO nhỏ đôi khi dễ dự đoán hơn.

**Quy tắc chung:** caller chỉ được `release()` buffer vẫn do mình sở hữu. Khi chuyển buffer vào `ctx.write(...)`, pipeline nhận quyền sở hữu. Nếu kết quả không được gửi do Channel đã đóng, ứng dụng phải giải phóng buffer được tạo trước đó mà chưa chuyển vào pipeline. Tạo response buffer sau bước kiểm tra `isActive()` trên EventLoop là cách đơn giản hơn để giảm nhánh dọn dẹp.

## 9. Kết quả đến muộn, timeout và cancellation

Một virtual thread không gắn với vòng đời của `Channel` nếu ứng dụng không thiết kế quan hệ đó.

```mermaid
sequenceDiagram
    participant Client
    participant EL as Channel EventLoop
    participant VT as Virtual Thread
    participant DB as Database
    Client->>EL: LOOKUP item-42
    EL->>VT: submit
    VT->>DB: Blocking query
    Client-xEL: Disconnect
    Note over EL: channelInactive
    DB-->>VT: Result đến muộn
    VT->>EL: Schedule callback
    Note over EL: channel.isActive() == false
    Note over EL: Drop result + cleanup/metric
```

Các trường hợp cần xử lý:

- **Client disconnect:** kết quả không còn đích, nhưng nghiệp vụ đã gửi có thể vẫn đang chạy.
- **Request deadline:** kết quả hoàn tất sau hạn không nên gửi như response thành công.
- **Cancellation:** `Future.cancel(true)` có thể interrupt virtual thread, nhưng JDBC/SDK chưa chắc hỗ trợ hủy tức thời. Đặt timeout trong thư viện downstream.
- **Server shutdown:** ngừng admission, quản lý task còn chạy, tránh đóng executor blocking trên EventLoop.
- **Business side effect:** ví dụ đặt vé hoặc thanh toán có thể đã commit trước khi client ngắt; retry cần idempotency key, không thể lấy trạng thái Channel làm bằng chứng giao dịch chưa diễn ra.

### 9.1. Deadline an toàn với state theo Channel

Một request có thể mang `requestId`, `deadlineNanos` và cờ `completed/cancelled`. Những cờ ảnh hưởng Channel state nên được cập nhật nhất quán trên EventLoop.

```java
// Pseudocode: chạy trên Channel EventLoop.
if (!channel.isActive()
        || requestState.cancelled
        || System.nanoTime() > requestState.deadlineNanos) {
    discardLateResult();
    return;
}

writeResponse(result);
```

Nếu deadline được quản lý bởi scheduled task, nên đặt timer trên EventLoop hoặc đồng bộ state đúng cách. Không chỉ dựa vào `isActive()`: Channel vẫn active nhưng request có thể đã timeout/cancel.

### 9.2. Đừng chờ Future đồng bộ trên EventLoop

```java
// SAI trong channelRead0() / callback EventLoop:
Future<String> future = virtualTasks.submit(() -> service.lookup("item"));
String result = future.get();    // Chặn EventLoop!
ctx.writeAndFlush(result);
```

Việc gọi task bằng virtual thread **không giải quyết được blocking** nếu EventLoop vẫn `get()` để chờ. Cách đúng là dùng completion callback, một virtual thread gửi kết quả về EventLoop hoặc một cơ chế request state bất đồng bộ.

## 10. CompletableFuture và cách chọn completion executor

Không phải service nào cũng cần virtual thread. Nếu downstream có API non-blocking thật sự, hãy sử dụng trực tiếp API đó.

```java
CompletionStage<String> stage = asyncService.lookup(request);

stage.whenComplete((value, error) -> {
    // Callback có thể chạy ngay trên thread hoàn tất future.
    Channel ch = ctx.channel();
    try {
        ch.eventLoop().execute(() -> {
            if (!ch.isActive()) {
                return;
            }
            String response = error == null
                    ? "OK " + value + "\n"
                    : "ERROR\n";
            ctx.writeAndFlush(response);
        });
    } catch (RejectedExecutionException shuttingDown) {
        // EventLoop không nhận thêm task; cleanup nếu cần.
    }
});
```

*`asyncService`, `request` và `ctx` ở đây là thành phần giả định của ứng dụng.* Mẫu chỉ minh họa vị trí callback; production cần thêm quota, giới hạn response, xử lý lỗi ghi và timeout.

Với API nghiệp vụ blocking, có thể dùng virtual thread trong `CompletableFuture.supplyAsync(..., virtualTasks)`. Nhưng điều này **chỉ chuyển thao tác blocking sang virtual thread**; nếu gọi `join()` sau đó từ EventLoop thì vẫn là lỗi.

Một số điểm cần nhớ:

- `whenComplete(...)` không cam kết callback chạy trên một thread cụ thể.
- `whenCompleteAsync(..., executor)` dùng executor chỉ định; không tự suy ra đó là Channel EventLoop trừ khi truyền đúng executor.
- `ctx.executor()` có thể khác `channel.eventLoop()` nếu handler được gắn với `EventExecutorGroup`.
- Khi state theo Channel cần nhất quán, đưa callback về `channel.eventLoop()` hoặc cùng một ngữ cảnh đã được định nghĩa trong kiến trúc.
- Nếu cần đảm bảo thứ tự response, không chỉ dựa vào thứ tự các future hoàn tất.

## 11. Thứ tự phản hồi và mô hình concurrency

Giả sử Channel nhận ba yêu cầu liên tiếp:

| Request | Thời gian business task | Thời điểm hoàn thành |
|---|---:|---|
| A | 300 ms | Cuối cùng |
| B | 20 ms | Đầu tiên |
| C | 70 ms | Thứ hai |

Ba virtual thread có thể xử lý song song và trả kết quả theo thứ tự **B, C, A**. Lập lịch callback về cùng EventLoop làm việc cập nhật Channel state có thứ tự, nhưng không tự phục hồi thứ tự request A, B, C.

Có ba lựa chọn thường dùng:

1. **Single-flight:** tối đa một tác vụ đang xử lý trên Channel như ví dụ ở mục 6, đơn giản và giữ thứ tự.
2. **Correlation ID:** mỗi response mang request ID để client ghép lại, cho phép hoàn tất đảo thứ tự.
3. **Ordered emission:** gán sequence khi nhận; giữ kết quả đến sớm trong map/queue bounded và gửi khi mọi sequence trước đã sẵn.

Khi dùng ordered emission, một request A bị kẹt có thể giữ hàng loạt response B/C trong memory; cần deadline và policy khi một sequence không hoàn tất.

Với HTTP/2, các request thuộc **stream** khác nhau; thứ tự và flow control chủ yếu được quản lý theo stream/connection. Không áp đặt một hàng đợi thứ tự chung cho mọi stream nếu giao thức không yêu cầu.

## 12. Giới hạn tài nguyên và các tình huống pinning

### 12.1. Virtual thread có thể bị pin hoặc không nhường carrier khi chờ

Virtual thread hoạt động hiệu quả nhất khi thao tác blocking cho phép JVM park và nhường carrier. Tuy vậy, có những tình huống không thể unmount như mong đợi, chẳng hạn một số thao tác native/foreign-function hoặc đoạn code phụ thuộc runtime và thư viện.

**Khác biệt theo phiên bản JDK:**

- Trên **JDK 21–23**, virtual thread có thể bị pin vào carrier khi thực hiện blocking trong phạm vi một số đoạn `synchronized`, nên cần đánh giá JFR/diagnostics và thư viện có liên quan.
- **JDK 24** đưa cải tiến *Synchronize Virtual Threads without Pinning* (JEP 491), giảm nguyên nhân pinning liên quan tới monitor. Điều này **không xóa mọi nguyên nhân pinning hoặc mọi loại contention**.
- Dù dùng phiên bản nào, giữ lock quá lâu, I/O native blocking, callback CPU nặng hoặc contention cao vẫn có thể gây nghẽn hệ thống. Không khẳng định mọi hàm blocking đều nhường carrier.

Ví dụ trên JDK cũ cần đặc biệt để ý:

```java
synchronized (sharedLock) {
    // Không nên thực hiện I/O blocking dài khi giữ lock chung.
    remoteSdk.callBlocking();
}
```

Ngay cả khi JDK đã cải thiện unmount, đoạn mã vẫn giữ lock suốt thời gian chờ, làm các tác vụ khác phải chờ lock. Giải pháp là giảm phạm vi lock, tách I/O khỏi critical section và kiểm tra hành vi thực tế của thư viện.

### 12.2. Không pool virtual thread theo kiểu cũ

Virtual thread rẻ hơn cho tác vụ chờ I/O nên mô hình thường là **một virtual thread cho một task**; pooling một lượng nhỏ virtual thread để "tái sử dụng" thường không mang lại lợi ích như pooling platform thread.

Tuy nhiên, điều này không đồng nghĩa **không cần giới hạn concurrency**. Chọn semaphore hoặc quota theo resource để chỉ cho phép số lượng business task thích hợp. Ví dụ: 16 JDBC connections, 32 concurrent queries, 1.000 request in-flight tổng cộng là những quyết định khác nhau cần được đo/thiết kế rõ.

### 12.3. ThreadLocal và tracing

Virtual thread vẫn hỗ trợ `ThreadLocal`, nhưng nhiều virtual thread cùng giữ dữ liệu lớn trong ThreadLocal có thể gây áp lực memory. Ngữ cảnh MDC, bảo mật và tracing **không tự động** được truyền đúng giữa EventLoop và virtual thread trong mọi thư viện.

Hãy truyền context bất biến và rõ ràng:

```java
record RequestContext(
        String requestId,
        String principalId,
        long deadlineNanos
) {}
```

Khi dùng logging MDC trong virtual task, khôi phục/xóa context trong `finally`. Không sao chép token, private key hoặc dữ liệu nhạy cảm vào log và không dùng ThreadLocal cũ của EventLoop như bằng chứng danh tính request.

`record` là cú pháp Java hiện đại, tương thích với bài dùng Java 21+. Nếu module chạy trên JDK cũ hơn, cần lớp immutable tương đương và không thể dùng trực tiếp API virtual thread chuẩn của Java 21.

## 13. Virtual thread và các giao thức Netty

### 13.1. TCP

TCP là byte stream. Dù business task chạy trong virtual thread, ứng dụng vẫn phải dùng decoder/framing (`LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`...) để xác định ranh giới request. Không lấy số lần `writeAndFlush()` làm bằng chứng số TCP packet hay message nhận được.

### 13.2. TLS

`SslHandler` thực hiện TLS handshake/mã hóa/giải mã trong pipeline. Virtual thread không thay thế `SslHandler`, cũng không tự xác thực certificate. Trước khi gửi response, phải bảo đảm pipeline outbound đi qua TLS đúng cách.

Đừng đưa TLS handshake vào virtual task rồi block `handshakeFuture().sync()` trên EventLoop. Dùng event/future của Netty theo cơ chế bất đồng bộ.

### 13.3. WebSocket

Dữ liệu ứng dụng được đóng trong `TextWebSocketFrame`/`BinaryWebSocketFrame`; response tạo từ worker cần gửi đúng đối tượng frame. Giữ WebSocket Ping/Pong/Close và các control frame theo quy tắc. Tắt `AUTO_READ` vì một business task chậm có thể làm chậm tiếp nhận control frames; thường cần in-flight quota ở mức message trong khi vẫn để pipeline xử lý control frame.

### 13.4. HTTP/1.1 và HTTP/2

Với HTTP/1.1, phải hiểu keep-alive, request pipelining và response ordering. Với HTTP/2, một Channel có nhiều stream; virtual task có thể gắn với mỗi stream nhưng phải trả kết quả về **đúng stream context**. HTTP/2 flow control có thể chặn một stream ngay khi parent Channel còn writable.

### 13.5. UDP

UDP là datagram, không có TCP connection lifecycle giống `SocketChannel`. Khi offload xử lý một `DatagramPacket`, phải copy hoặc retain dữ liệu theo ownership rõ ràng và lưu đúng `sender()` để gửi phản hồi về địa chỉ nguồn. Virtual thread không cung cấp delivery guarantee hoặc ordering cho UDP.

## 14. Quan sát hiệu năng: đo cái gì?

Thay platform worker bằng virtual thread có thể cải thiện mức sử dụng thread và throughput trong workload I/O chờ lâu, nhưng nếu bottleneck là database thì việc tạo thêm task không tăng năng lực xử lý.

Các metric nên theo dõi:

| Metric | Giá trị cần hiểu |
|---|---|
| `event_loop_lag_ms` | EventLoop có bị block/bận không |
| `business_tasks_in_flight` | Số business task đã được nhận và chưa hoàn tất |
| `business_rejected_total` | Số lần admission bị từ chối do quá tải |
| `business_wait_ms` / `business_exec_ms` | Thời gian chờ quota/connection pool và chạy nghiệp vụ |
| `database_pool_active` / `database_pool_pending` | Downstream thực sự có đủ capacity không |
| `virtual_thread_count` (qua công cụ/JFR thích hợp) | Lượng virtual task đang tồn tại, không dùng làm quota duy nhất |
| `jdk.VirtualThreadPinned` / JFR events khi runtime hỗ trợ | Dấu hiệu pinning cần điều tra theo phiên bản JDK |
| `channel_unwritable_ms` | Đầu ra client chậm hoặc outbound queue nghẽn |
| `late_results_dropped` | Response đến sau Channel close/timeout |
| `write_failures_total` | Lỗi ghi response qua pipeline |
| `direct_memory_used` / GC | Áp lực từ buffer/response/task |

Khi benchmark, nên so sánh trên **cùng workload và giới hạn downstream**:

- Platform worker pool hữu hạn.
- Virtual-thread-per-task + bounded admission.
- Async database/HTTP client thực sự non-blocking (nếu có).

Đo throughput, p50/p95/p99 latency, CPU, memory, tail latency khi downstream chậm, error/rejection rate và khả năng recovery. Không chỉ đo "số thread có thể tạo".

## 15. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` là công cụ tốt để kiểm tra **đường bất đồng bộ từ completion về outbound pipeline**, nhưng một `EmbeddedChannel` không mô phỏng chi phí carrier/parking của virtual thread hoặc socket thật. Nên kiểm thử logic handler bằng future điều khiển được, sau đó dùng integration/load test với virtual executor và downstream blocking giả lập.

### 15.1. Handler tối giản để test completion về EventLoop

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

final class CompletionBridgeHandler
        extends SimpleChannelInboundHandler<String> {
    private final Function<String, CompletionStage<String>> service;

    CompletionBridgeHandler(
            Function<String, CompletionStage<String>> service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        service.apply(request).whenComplete((value, error) -> {
            try {
                ch.eventLoop().execute(() -> {
                    if (!ch.isActive()) {
                        return;
                    }
                    String reply = error == null
                            ? value + "\n" : "ERROR\n";
                    ctx.writeAndFlush(reply);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop không còn nhận callback.
            }
        });
    }
}
```

Đây là helper **dành riêng cho test luồng callback**, chưa có admission control, giới hạn response, ordering hay timeout như handler ở mục 6.

### 15.2. Kiểm tra không gửi trước khi business task hoàn tất

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class CompletionBridgeHandlerTest {
    @Test
    void writesAfterCompletion() {
        CompletableFuture<String> pending = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8),
                new CompletionBridgeHandler(req -> pending));

        try {
            channel.writeInbound("ping");
            assertNull(channel.readOutbound());

            pending.complete("pong");
            channel.runPendingTasks();

            ByteBuf output = channel.readOutbound();
            assertNotNull(output);
            try {
                assertEquals("pong\n",
                        output.toString(StandardCharsets.UTF_8));
            } finally {
                output.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test khẳng định response chỉ xuất hiện sau completion và đi qua `StringEncoder` thành `ByteBuf` outbound. `readOutbound()` chuyển ownership cho test; phải release đối tượng nhận được. Với worker pool thật, cần thêm cơ chế đồng bộ test có timeout; không sử dụng sleep tùy tiện để "hy vọng" task đã xong.

### 15.3. Ma trận kiểm thử vận hành

| Kịch bản | Kết quả mong đợi |
|---|---|
| Business task ngắn | Response về đúng Channel, EventLoop không chờ đồng bộ |
| Service blocking 500 ms | Các Channel khác trên cùng EventLoop vẫn có thể tiến hành I/O |
| Đủ 64 permit | Task mới bị từ chối/điều tiết theo policy, không tạo virtual thread vô hạn |
| Executor shutdown lúc submit | Permit được trả, state Channel được xử lý |
| Client ngắt trước completion | Không gửi vào Channel đóng, không leak response buffer |
| Một request timeout nhưng business hoàn tất sau | Bỏ late result, không phát response trùng |
| Worker ném exception | Gửi lỗi chuẩn hóa, không lộ exception nội bộ |
| Inbound `ByteBuf` auto-release | Copy hoặc retain/release đúng trong mọi nhánh |
| Nhiều request hoàn tất đảo thứ tự | Thứ tự hoặc correlation ID theo policy |
| Client đọc chậm | `isWritable` và bounded queue làm backpressure thực sự |
| JDBC pool nhỏ hơn concurrency limit | Đo pending connection, điều chỉnh quota và timeout |
| JDK khác nhau | Quan sát pinning/monitor behavior và latency bằng JFR khi hỗ trợ |
| TLS / WebSocket / HTTP/2 | Response đi qua đúng encoder/stream và TLS |
| Graceful shutdown | Không block EventLoop khi đóng executor, không bỏ sót cleanup |

### 15.4. Kiểm thử tải cần chứng minh điều gì?

Một benchmark có ý nghĩa phải chứng minh **Netty EventLoop vẫn phản hồi** khi hàng nghìn business task đang chờ I/O, rằng số tác vụ đã được nhận có giới hạn, và rằng deadline, error rate, tail latency và memory vẫn trong ngân sách.

Nếu p99 tăng, phân rã theo: thời gian chờ admission, JDBC connection pool wait, query latency, độ trễ callback về EventLoop, outbound writability và thời gian ghi. Chỉ thấy số carrier thread ít không đủ để kết luận kiến trúc tốt.

## 16. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gọi JDBC đồng bộ ngay trong `channelRead0` | Block EventLoop và những Channel khác | Offload task sang VT hoặc API async |
| Tạo virtual thread rồi `future.get()` trên EventLoop | EventLoop vẫn block | Completion callback, schedule về EventLoop |
| Tạo VT vô hạn rồi mới `Semaphore.acquire()` | Hàng đợi VT/task lớn, áp lực bộ nhớ | `tryAcquire()` trước khi submit, reject khi hết quota |
| Tưởng VT thay thế `WriteBufferWaterMark` | Client chậm vẫn làm outbound pending tăng | Quản lý writability, queue bounded, timeout |
| Dùng chung một `Channel` biến toàn cục cho nhiều request | Response nhầm client | Giữ Channel/stream context của request |
| Thay I/O EventLoopGroup bằng VT tùy tiện | Sai mô hình event-driven, khó bảo đảm thread semantics | Giữ Netty I/O EventLoop; VT cho business work |
| Dùng `ByteBuf` sau auto-release | `IllegalReferenceCountException` | Copy DTO hoặc retain/release |
| Trả response theo thứ tự hoàn thành khi protocol yêu cầu thứ tự nhận | Response sai pairing | Single-flight, ID hoặc ordered emission |
| Không kiểm tra timeout/lifecycle khi worker xong | Gửi kết quả muộn hoặc trùng | Request state, deadline, cancellation |
| Ghi ByteBuf thô vào WebSocket/HTTP/2 | Sai framing/protocol | Ghi đúng frame/object stream |
| Dùng shared mutable service thiếu synchronization | Race và data corruption | Thiết kế service thread-safe/isolated |
| Dùng ThreadLocal lớn trên lượng VT khổng lồ | Tăng memory, context sai | Truyền immutable request context, cleanup |
| Bỏ qua pinning/native blocking khi benchmark | Tắc carrier/throughput thấp ở runtime nhất định | Quan sát JFR và behavior theo JDK |
| Đóng ExecutorService trên EventLoop | Có thể giữ I/O thread chờ task hoàn tất | Điều phối shutdown ở application lifecycle |

## 17. Bài tập thiết kế

**Tình huống:** server Netty phục vụ 30.000 thiết bị IoT kết nối TCP/TLS. Mỗi thiết bị gửi lệnh tra cứu hoặc cập nhật trạng thái, một số tác vụ gọi JDBC đồng bộ (thường 20 ms, đôi khi 1 giây). Dịch vụ có pool 24 database connections và cần bảo đảm không làm chậm TLS heartbeat của những thiết bị khác. Một số client gửi liên tục, một số ngắt kết nối khi request vẫn chạy.

Hãy thực hiện:

1. Vẽ sơ đồ từ `SslHandler`, framing/decoder, handler, admission quota, virtual-thread executor tới database và đường response quay về EventLoop.
2. Chọn giới hạn số business task đồng thời có cân nhắc pool 24 connections. Nêu hành vi khi hết quota: `BUSY`, delay có hạn hoặc close.
3. Xác định công việc nào được chạy trên EventLoop và công việc nào trên virtual thread, vì sao.
4. Thiết kế request ID, immutable DTO và deadline; chỉ rõ ai sở hữu mỗi `ByteBuf`.
5. Đặt chính sách khi client ngắt, worker hoàn tất quá hạn hoặc executor bị shutdown; tránh gửi response thứ hai.
6. Nếu cần cho nhiều request/Channel, chọn correlation ID hoặc ordered emission và giải thích giới hạn bộ nhớ.
7. Thiết kế HTTP/2 hoặc WebSocket adaptation, lưu ý control frame và flow control.
8. Viết `EmbeddedChannel` test chứng minh callback chỉ ghi sau completion và response đi qua encoder.
9. Đề xuất benchmark so sánh platform worker, virtual thread và async client; đo JFR/pinning, event-loop lag, DB pool wait, p99 và rejection.

**Tiêu chí đạt:** không có blocking wait trên EventLoop, không có task/queue vô hạn, result đi đúng Channel/stream, ByteBuf không bị dùng sau release, request timeout và disconnect được xử lý, tài nguyên shutdown đúng vòng đời.

## 18. Kết luận và ghi nhớ

- **Virtual thread** phù hợp với tác vụ nghiệp vụ có nhiều thời gian chờ blocking khi dùng Java 21+; không tăng sức mạnh CPU hoặc capacity của database.
- **Netty EventLoop** vẫn giữ vai trò I/O và state theo Channel; không đợi task virtual thread đồng bộ trong callback EventLoop.
- **Bounded admission trước khi submit** quyết định hệ thống có kiểm soát quá tải hay không. `newVirtualThreadPerTaskExecutor()` không tự đặt giới hạn số tác vụ.
- **Gửi kết quả về đúng ngữ cảnh** bằng `channel.eventLoop().execute(...)` khi state theo Channel cần tuần tự hóa; luôn kiểm tra lifecycle/deadline trước khi write.
- **ByteBuf ownership** phải rõ khi vượt ranh giới callback và thread, đặc biệt với `SimpleChannelInboundHandler` auto-release.
- **Backpressure** phải được kiểm soát ở đầu vào, downstream và outbound Channel; virtual thread không làm biến mất `WriteBufferWaterMark` hoặc hàng đợi ứng dụng.
- **JDK/runtime và thư viện quyết định hành vi parking/pinning**; đo trên phiên bản thực tế với JFR và workload tương ứng.
- Hoàn thành `ChannelFuture` chỉ phản ánh kết quả write theo Netty, không phải bằng chứng peer đã xử lý nghiệp vụ.

### Tài liệu tham khảo

- [JEP 444 — Virtual Threads (Java 21)](https://openjdk.org/jeps/444)
- [JEP 491 — Synchronize Virtual Threads without Pinning (Java 24)](https://openjdk.org/jeps/491)
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 — Executors.newVirtualThreadPerTaskExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html#newVirtualThreadPerTaskExecutor())
- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
