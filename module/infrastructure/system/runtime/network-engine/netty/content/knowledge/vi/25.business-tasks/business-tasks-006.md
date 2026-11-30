# Trả kết quả về Channel và chọn ngữ cảnh thực thi

## 1. Bài toán: nhận nhanh, xử lý lâu, trả kết quả đúng kết nối

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, các kết nối TCP/UDP được phục vụ bất đồng bộ bằng `EventLoop`, `Channel` và `ChannelPipeline`. Handler có thể giải mã `ByteBuf`, kiểm soát backpressure, dùng TLS và kiểm thử qua `EmbeddedChannel`. Một phần quan trọng của kiến trúc này là **tách công việc nghiệp vụ có thể kéo dài khỏi luồng I/O**, rồi trả kết quả về chính xác `Channel` đã gửi yêu cầu.

Giả sử một TCP server nhận yêu cầu kiểm tra tồn kho:

1. Client gửi `GET_STOCK item-42`.
2. Netty đọc socket, decoder tạo request và handler nhận dữ liệu.
3. Tác vụ nghiệp vụ gọi cơ sở dữ liệu hoặc dịch vụ khác, có thể mất vài chục đến vài trăm mili giây.
4. Sau khi có kết quả, server gửi `STOCK item-42 15` về **đúng kết nối ban đầu**.

Nếu thực hiện truy vấn blocking ngay trong `channelRead0(...)`, ta giữ EventLoop không thể tiến hành các sự kiện I/O khác trong thời gian chờ. Nếu chuyển tác vụ sang một worker nhưng tùy tiện ghi từ callback, ứng dụng dễ gặp sai thứ tự, thiếu giới hạn hàng đợi, dùng `ByteBuf` đã release hoặc gửi kết quả cho Channel đã đóng.

Bài này tập trung vào hai câu hỏi gắn chặt với nhau:

- **Chọn ngữ cảnh thực thi:** bước nào nên chạy trên Channel EventLoop, bước nào dùng executor riêng hoặc API bất đồng bộ?
- **Trả kết quả về Channel:** giữ danh tính kết nối, quản lý vòng đời dữ liệu, lịch thực thi, thứ tự response, lỗi và backpressure ra sao?

Sau khi học, bạn có thể thiết kế đường xử lý nghiệp vụ có kiểm soát tải, không chặn EventLoop, kiểm thử được và có chính sách rõ khi kết nối đóng trước khi có kết quả.

## 2. Mô hình luồng thực thi trong Netty

### 2.1. EventLoop gắn với Channel

Thông thường, một `Channel` sau khi được đăng ký được gắn với một `EventLoop` trong thời gian hoạt động. EventLoop chạy các tác vụ I/O, sự kiện handler, timer và nhiều callback liên quan tới Channel. **Một EventLoop có thể phục vụ nhiều Channel**.

```text
EventLoop-1
 ├─ Channel A: TCP read, decode, handler, write...
 ├─ Channel B: TCP read, decode, handler, write...
 └─ Channel C: TLS handshake, timeout, write...

EventLoop-2
 ├─ Channel D
 └─ Channel E
```

Do đó, một lời gọi blocking kéo dài trên EventLoop-1 không chỉ làm chậm Channel A: nó có thể làm tăng độ trễ của B và C. Điều này ảnh hưởng đến đọc/ghi, TLS handshake, timeout và xử lý kết nối.

**Việc cần để lại trên EventLoop:** nhận frame đã decode, kiểm tra cơ bản, quản lý state theo Channel, gửi response qua pipeline, cập nhật trạng thái kết nối và thực hiện các tác vụ ngắn.

**Việc cần cân nhắc chuyển đi:** JDBC blocking, gọi HTTP đồng bộ, đọc file đĩa chậm, tính toán CPU nặng, gọi SDK bên ngoài có thể chờ, serialize dữ liệu rất lớn hoặc xử lý nghiệp vụ có thời lượng không kiểm soát.

Không có quy tắc "mọi nghiệp vụ đều phải offload". Kiểm tra vài field hoặc định tuyến nhẹ có thể thực hiện ngay trên EventLoop. Vấn đề là **thời gian, tính blocking và khả năng dự đoán**.

### 2.2. Sơ đồ trả kết quả đúng ngữ cảnh

```mermaid
sequenceDiagram
    participant C as Client
    participant EL as Channel EventLoop
    participant W as Bounded Worker Pool
    participant DB as Database
    C->>EL: Request frame
    Note over EL: Decode, validate, tạo immutable request
    EL->>W: Submit business task
    Note over EL: Trở lại xử lý I/O
    W->>DB: Blocking query
    DB-->>W: Result
    W->>EL: eventLoop.execute(response callback)
    Note over EL: Kiểm tra Channel còn active, flow control
    EL-->>C: writeAndFlush(response) qua encoder/TLS
    Note over EL: ChannelFuture listener, metrics
```

Đường mũi tên `Worker → EventLoop` là thao tác **lập lịch callback**. Worker không cần block cho đến khi I/O hoàn tất. Đây là bước giúp gom mọi cập nhật state của một Channel về một nơi và làm rõ thứ tự thực thi.

## 3. Phân biệt các executor và callback thường gặp

| Ngữ cảnh | Cách lấy hoặc tạo | Phù hợp với | Điều cần lưu ý |
|---|---|---|---|
| **Channel EventLoop** | `channel.eventLoop()` | I/O và state của Channel, dựng response, ghi/flush, timeout nhẹ | Không chạy tác vụ blocking |
| **Handler executor** | `ctx.executor()` | Thực thi callback gắn với một `ChannelHandlerContext` | Thường là EventLoop, **nhưng có thể khác** nếu handler được thêm cùng `EventExecutorGroup` |
| **DefaultEventExecutorGroup** | `pipeline.addLast(group, handler)` | Offload các callback của một handler sang executor group | Chọn giới hạn hợp lý; callback blocking vẫn chiếm thread và có thể làm tắc nhóm |
| **Worker pool riêng** | `ThreadPoolExecutor` có hàng đợi giới hạn | I/O đồng bộ, xử lý CPU hoặc thư viện blocking | Có quota, timeout, rejection policy; chia pool theo loại tải nếu cần |
| **Async I/O completion** | `CompletionStage`, callback của DB/HTTP async | Kết quả sẵn sàng từ API bất đồng bộ | Callback có thể chạy trên thread bất kỳ; cần xác định rõ nơi cập nhật Channel state |
| **Netty ChannelFuture listener** | `writeAndFlush(...).addListener(...)` | Theo dõi ghi thành công/thất bại, quyết định xử lý sau ghi | Không đồng nghĩa peer đã xử lý thông điệp |

Điểm tinh tế nhất:

```java
ctx.executor().execute(task);
```

không phải lúc nào cũng có nghĩa `task` chạy trên **I/O EventLoop**. Nếu handler này được thêm vào pipeline cùng `DefaultEventExecutorGroup`, `ctx.executor()` là executor của handler. Khi yêu cầu rõ ràng là "trở về luồng quản lý Channel", dùng:

```java
ctx.channel().eventLoop().execute(task);
```

và giữ các biến state được bảo vệ bằng quy tắc chạy trên chính EventLoop đó.

### 3.1. ctx.write, channel.write và vị trí trong pipeline

`ChannelPipeline` cho sự kiện inbound đi từ đầu tới cuối; sự kiện outbound được truyền ngược từ vị trí phát sinh:

```text
HEAD ← SslHandler ← StringEncoder ← BusinessHandler ← TAIL
           ^                ^
           |                |
           +--- đường outbound từ BusinessHandler
```

- `ctx.writeAndFlush(msg)` khởi phát outbound **từ vị trí `ctx`**, đi ngược về đầu pipeline.
- `channel.writeAndFlush(msg)` khởi phát từ phía cuối pipeline, đi qua các outbound handler thích hợp.
- Nếu một handler nằm **trước** encoder hoặc `SslHandler` mà tự gọi `ctx.write(...)`, nó có thể bỏ qua encoder/TLS cần thiết.

Bởi vậy, khi đưa kết quả về Channel, phải biết **kiểu dữ liệu response**, vị trí encoder và nơi lời gọi outbound được phát ra. Một `String` chỉ trở thành byte mạng nếu pipeline có encoder xử lý `String`; một `ByteBuf` thô không thay được `TextWebSocketFrame` trong pipeline WebSocket yêu cầu frame.

### 3.2. Netty cho phép thao tác thread-safe nhưng thứ tự nghiệp vụ vẫn cần thiết kế

Netty hỗ trợ việc gọi các thao tác outbound từ thread ngoài EventLoop: nó có thể lập lịch công việc phù hợp. Tuy nhiên, **khả năng gọi API an toàn giữa thread** không tự giải quyết thứ tự của nhiều kết quả nghiệp vụ, giới hạn công việc đang chờ hoặc tranh chấp state do ứng dụng tự viết.

Khuyến nghị thực hành trong bài: giữ request ID và trạng thái Channel trên EventLoop, làm tác vụ lâu ở nơi khác, rồi chủ động schedule callback về `channel.eventLoop()` để kiểm tra trạng thái và gửi response.

## 4. Ba chiến lược thực thi nghiệp vụ

### 4.1. Xử lý nhẹ ngay trong EventLoop

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    String response = request.trim().toUpperCase(Locale.ROOT);
    ctx.writeAndFlush(response + "\n");
}
```

Phù hợp khi thao tác ngắn và không blocking. Ví dụ chỉ kiểm tra cú pháp lệnh, ánh xạ mã, đọc trạng thái đơn giản đã có sẵn trong bộ nhớ. Cần tránh biến một bước "nhẹ" thành truy vấn database ngầm bên trong hàm tiện ích.

### 4.2. Đưa tác vụ blocking sang worker pool riêng

```text
channelRead() trên EventLoop
     │
     ├─ tạo DTO bất biến + kiểm tra quota
     │
     └─ workerPool.execute(() -> service.callBlocking(dto))
                              │
                              └─ Channel.eventLoop().execute(sendResult)
```

Ưu điểm: chính sách số thread/hàng đợi/quota rõ, tránh chặn EventLoop. Nhược điểm: thread blocking vẫn tiêu tốn tài nguyên; tăng worker vô hạn không khiến database nhanh hơn. Cần timeout và admission control.

### 4.3. Dùng API nghiệp vụ bất đồng bộ thật sự

Nếu client database/HTTP trả `CompletionStage<Result>` và không chặn thread trong lúc chờ network, thường không cần bọc thêm bằng `supplyAsync(...)`. Gắn callback để xử lý completion, rồi đưa thao tác Channel về EventLoop.

```java
CompletionStage<Result> stage = asyncService.fetch(request);

stage.whenComplete((result, error) -> {
    // Thread hiện tại chưa chắc là EventLoop.
    Channel ch = ctx.channel();
    try {
        ch.eventLoop().execute(() -> {
            if (!ch.isActive()) {
                return; // Kết nối đã đóng; bỏ kết quả.
            }

            String wire = (error == null)
                    ? formatResponse(result)
                    : "ERROR\n";
            ctx.writeAndFlush(wire);
        });
    } catch (RejectedExecutionException rejected) {
        // EventLoop đang shutdown; ghi metric / dọn tài nguyên nếu cần.
    }
});
```

*Đoạn mã trên minh họa luồng callback; `Result`, `request`, `asyncService` và `formatResponse(...)` là thành phần nghiệp vụ giả định.* Handler thực phải có giới hạn số request đang xử lý, kiểm tra đúng pipeline encoder, lỗi ghi, kích thước response và timeout. Không cho rằng callback của `whenComplete(...)` luôn chạy ở worker hoặc EventLoop: nó có thể chạy trên thread hoàn tất future, thậm chí ngay tại lúc đăng ký nếu future đã hoàn tất.

**Tránh dùng `CompletableFuture.supplyAsync(...)` không có executor tường minh** cho tác vụ blocking có thể nhiều và lâu; đường mặc định có thể sử dụng common pool, khiến khó quản lý mức tải và cô lập tài nguyên.

## 5. Ví dụ đầy đủ: TCP request/response dùng worker pool có giới hạn

Xây dựng server dòng lệnh đơn giản: client gửi một dòng kết thúc bằng `\n`, handler trả về một dòng `OK ...\n` hoặc `ERROR\n`. Dịch vụ nghiệp vụ có thể gọi database **đồng bộ** và được chạy ngoài EventLoop.

Để ví dụ gọn nhưng có thể đánh giá an toàn, giao thức quy định **tối đa một request đang xử lý trên mỗi kết nối**. Khi đang xử lý, server tạm dừng đọc tự động và chỉ resume sau khi write response hoàn tất. Nếu client vi phạm bằng cách pipeline nhiều request ngay trong một lượt đọc, handler đóng kết nối. Đây là một chính sách có chủ đích của ví dụ, không phải giới hạn của Netty.

### 5.1. Tạo pool với hàng đợi và rejection policy hữu hạn

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor workers = new ThreadPoolExecutor(
        4,                         // corePoolSize
        4,                         // maximumPoolSize
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy()
);

// Tạo workers ở vòng đời server và chia sẻ với nhiều Channel.
// Khi dừng ứng dụng, shutdown/shutdownNow theo chính sách graceful shutdown.
```

Có tối đa bốn task đang chạy và 128 task chờ ở executor tại cùng thời điểm minh họa. Khi pool bận, `execute(...)` ném `RejectedExecutionException` và ứng dụng xử lý overload. **Không chọn `CallerRunsPolicy` một cách vô ý:** trong Netty, caller có thể là EventLoop, nên policy này có thể khiến công việc blocking bị chạy ngược về EventLoop.

Hạn mức thực tế phụ thuộc số Channel, độ trễ database, kích thước request và mức song song được downstream chịu đựng. Một pool duy nhất cho mọi thao tác có thể khiến tác vụ dài chiếm hết thread; có thể tách pool theo loại công việc nếu có bằng chứng về nhu cầu.

### 5.2. Định nghĩa service có thể blocking

```java
interface BlockingBusinessService {
    // Có thể chờ JDBC, RPC đồng bộ hoặc gọi SDK blocking.
    String process(String request) throws Exception;
}
```

Đây là hợp đồng về **tác vụ blocking**; việc triển khai thật cần giới hạn thời gian truy vấn, bảo vệ tài nguyên kết nối và trả dữ liệu đã được phép công khai.

### 5.3. Pipeline có framing và encoder

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ThreadPoolExecutor;

final class BusinessChannelInitializer
        extends ChannelInitializer<SocketChannel> {
    private final ThreadPoolExecutor workers;
    private final BlockingBusinessService service;

    BusinessChannelInitializer(ThreadPoolExecutor workers,
                               BlockingBusinessService service) {
        this.workers = workers;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Nếu dùng TLS, thêm SslHandler trước các decoder plaintext.
        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));

        // Tạo handler mới cho mỗi Channel vì có state riêng.
        p.addLast("business", new BusinessHandler(workers, service));
    }
}
```

`LineBasedFrameDecoder` giữ message theo ranh giới dòng, bảo vệ giới hạn một frame đầu vào (4.096 byte trong ví dụ). `StringDecoder` tạo `String`, là dữ liệu bất biến có thể chuyển sang worker mà không cần `retain()`. `StringEncoder` chuyển response String thành `ByteBuf` khi đi outbound.

Nếu triển khai trên `wss://`, HTTP/2 hoặc giao thức binary khác, phải thay codec và dữ liệu message cho đúng giao thức. Việc đổi executor không cho phép bỏ qua framing hay xác thực TLS.

### 5.4. Handler quản lý state trên EventLoop và trả kết quả về Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

final class BusinessHandler extends SimpleChannelInboundHandler<String> {
    private static final int MAX_RESULT_BYTES = 4096;

    private final ThreadPoolExecutor workers;
    private final BlockingBusinessService service;
    private boolean processing; // Chỉ đọc/ghi trên Channel EventLoop.

    BusinessHandler(ThreadPoolExecutor workers,
                    BlockingBusinessService service) {
        this.workers = workers;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        if (processing) {
            // Protocol ví dụ không hỗ trợ request pipelining.
            ch.close();
            return;
        }
        if (!ch.isActive() || !ch.isWritable()) {
            // Chính sách minh họa cho client đang bị nghẽn outbound.
            ch.close();
            return;
        }

        processing = true;
        // Chỉ dùng cho protocol TCP đơn giản, một request tại một thời điểm.
        ch.config().setAutoRead(false);

        try {
            workers.execute(() -> {
                final String response;

                try {
                    String value = service.process(request);
                    if (value == null
                            || value.getBytes(StandardCharsets.UTF_8).length
                                    > MAX_RESULT_BYTES) {
                        response = "ERROR\n";
                    } else {
                        // Tránh chèn newline trái phép vào protocol dòng.
                        response = "OK "
                                + value.replace('\r', ' ')
                                       .replace('\n', ' ')
                                + "\n";
                    }
                } catch (Exception e) {
                    // Không gửi chi tiết DB/stack trace tới client.
                    response = "ERROR\n";
                }

                try {
                    ch.eventLoop().execute(() -> {
                        if (!ch.isActive()) {
                            // Client đóng trong khi worker đang chạy.
                            return;
                        }
                        if (!ch.isWritable()) {
                            // Chính sách bảo vệ bộ đệm outbound.
                            ch.close();
                            return;
                        }

                        // Chạy trên EventLoop, qua StringEncoder và transport.
                        ctx.writeAndFlush(response).addListener(future -> {
                            processing = false;

                            if (!future.isSuccess()) {
                                ch.close();
                                return;
                            }
                            if (ch.isActive()) {
                                ch.config().setAutoRead(true);
                            }
                        });
                    });
                } catch (RejectedExecutionException stopped) {
                    // EventLoop đã shutdown; response là String nên
                    // không giữ ByteBuf cần giải phóng.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Không để AbortPolicy biến thành exception I/O không xử lý.
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                processing = false;
                if (future.isSuccess() && ch.isActive()) {
                    ch.config().setAutoRead(true);
                } else {
                    ch.close();
                }
            });
        }
    }
}
```

### 5.5. Vì sao ví dụ được tổ chức như vậy?

**Bước 1 — Nhận yêu cầu trên EventLoop.** `channelRead0(...)` nhận `String` đã decode, không truy vấn database và không đợi future. Flag `processing` là state riêng cho mỗi Channel nên dễ bảo toàn khi chỉ thay đổi trên EventLoop.

**Bước 2 — Kiểm soát số task đang chạy.** Mỗi Channel nhận tối đa một request chờ; executor dùng hàng đợi bounded. Nếu đã quá tải, gửi response `BUSY` thay vì âm thầm tạo task không giới hạn. Trên production, có thể bổ sung rate limit theo tài khoản/địa chỉ, global in-flight count và circuit breaker.

**Bước 3 — Xử lý bên ngoài EventLoop.** `service.process(request)` chạy trên thread worker. Nó phải có timeout riêng vì `Channel` có thể đóng trong lúc downstream vẫn chờ; thời gian chờ business task không nên phụ thuộc hoàn toàn vào TCP timeout.

**Bước 4 — Quay về đúng Channel.** Worker giữ tham chiếu `Channel` đã nhận request và gọi `ch.eventLoop().execute(...)`. Không tìm Channel bằng "client gần nhất", không dùng một biến `static Channel currentChannel` cho nhiều kết nối.

**Bước 5 — Kiểm tra lại khả năng gửi.** Tại thời điểm kết quả về, Channel có thể đã bị đóng hoặc outbound đang nghẽn. Việc kiểm tra ở thời điểm submit **không thay thế** kiểm tra trước write.

**Bước 6 — Theo dõi write future.** Chỉ sau khi thao tác ghi kết thúc thành công, ví dụ mới cho đọc request tiếp bằng `setAutoRead(true)`. Điều này duy trì hợp đồng single-flight. Nếu ghi thất bại, Channel được đóng và không cố tiếp tục xử lý.

### 5.6. Giới hạn của ví dụ và lựa chọn triển khai khác

- `setAutoRead(false)` là chính sách phù hợp với **protocol TCP request/response một lượt** trong ví dụ. Nó tạm ngừng đọc tự động ở Channel; không nên áp dụng máy móc cho WebSocket, HTTP/2 hoặc khi tầng protocol cần tiếp tục nhận control frame/TLS để tiến triển.
- Với giao thức hỗ trợ pipelining, cần request ID, hàng đợi yêu cầu có giới hạn hoặc reordering buffer; không được đóng Channel chỉ vì có nhiều request.
- `isWritable()` là tín hiệu backpressure, **không phải quota ghi cứng**. Khi response lớn hoặc cần giữ dữ liệu chính xác, dùng hạn mức byte, queue bounded và chính sách trả lỗi/đóng phù hợp.
- Một task worker đã được nhận có thể vẫn chạy sau khi Channel đóng. Production nên hỗ trợ timeout, cancellation nếu API cho phép, và bỏ kết quả đến muộn.
- Cấu hình thread pool `4/128`, kích thước frame, maximum response và hành vi đóng là thông số minh họa; cần đo độ trễ và tải thực tế.

## 6. Trả kết quả sau khi Channel đã đóng

Đây là tình huống rất phổ biến:

```mermaid
sequenceDiagram
    participant C as Client
    participant EL as EventLoop
    participant W as Worker
    C->>EL: Request
    EL->>W: Submit task
    C-xEL: TCP disconnect
    Note over EL: channelInactive, Channel không còn active
    W-->>EL: Kết quả đến muộn
    Note over EL: Kiểm tra isActive == false
    Note over EL: Bỏ kết quả, cleanup/metric
```

Quy tắc:

1. **Không có bảo đảm Channel còn sống** trong suốt thời gian tác vụ chạy.
2. Lúc hoàn thành, trước khi viết, kiểm tra `channel.isActive()` và trạng thái ứng dụng; nếu phiên không còn hợp lệ thì bỏ kết quả.
3. Nếu đã tạo `ByteBuf` response bên ngoài EventLoop, nhánh bỏ kết quả phải `release()` đúng quyền sở hữu. Cách dễ kiểm soát là chỉ tạo `ByteBuf` **sau khi** xác nhận Channel còn active trên EventLoop.
4. Timeout hoặc cancellation nên được gắn với request, không chỉ với Channel. Đóng kết nối không luôn hủy ngay một truy vấn JDBC đã gửi.
5. Nếu response đã được `write(...)`, quyền sở hữu chuyển sang outbound pipeline; lỗi đóng Channel được báo qua future và lifecycle tương ứng.

Nếu cần gửi kết quả sau khi client ngắt kết nối, đó là yêu cầu **nghiệp vụ bền vững**: lưu trạng thái vào database/queue, cung cấp resume token hoặc idempotency key. Không thể giữ tham chiếu `Channel` cũ rồi hy vọng kết nối mới nhận được dữ liệu tự động.

## 7. Lifetime của ByteBuf khi chuyển task sang worker

`SimpleChannelInboundHandler<T>` mặc định tự giải phóng inbound message thuộc loại quản lý reference count sau khi `channelRead0(...)` kết thúc. Vì vậy, chuyển một `ByteBuf` inbound sang worker bằng cách chỉ giữ tham chiếu là lỗi phổ biến.

### 7.1. Đoạn mã sai

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    workers.execute(() -> {
        // SAI: input có thể đã auto-release sau channelRead0().
        int firstByte = input.getUnsignedByte(input.readerIndex());
        // ... xử lý
    });
}
```

Kết quả có thể là `IllegalReferenceCountException` hoặc hành vi truy cập bộ nhớ không hợp lệ. Dữ liệu cũng có thể bị thay đổi nếu một buffer được chia sẻ và sử dụng đồng thời không đúng hợp đồng.

### 7.2. Cách 1: copy thành DTO hoặc byte[] bất biến

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    byte[] requestBytes = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), requestBytes);

    workers.execute(() -> {
        // Chỉ dùng requestBytes; không đụng lại input.
        BusinessDto dto = decodeRequest(requestBytes);
        // ... xử lý và schedule kết quả về Channel ...
    });
}
```

**Lợi ích:** ownership rõ, không phải `retain()` inbound. **Đổi lại:** tốn chi phí copy; phải giới hạn kích thước input trước khi cấp phát array lớn. DTO lý tưởng là immutable và chỉ chứa dữ liệu nghiệp vụ cần dùng.

### 7.3. Cách 2: retain khi cần chuyển quyền sở hữu buffer

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf retained = input.retainedDuplicate();

    try {
        workers.execute(() -> {
            try {
                // Worker sở hữu tham chiếu retained ở đây.
                inspectRequest(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Task chưa được nhận; caller phải release retained.
        retained.release();
        // Xử lý overload.
    }
}
```

`retainedDuplicate()` tạo view chia sẻ dữ liệu nhưng có tham chiếu hợp lệ riêng cho vòng đời dùng. **Không được sửa/đọc đồng thời vùng dữ liệu chia sẻ nếu không có quy tắc an toàn**; và phải release ở đúng mọi nhánh (success, exception, rejected). Khi handler nghiệp vụ làm nhiều việc với input, copy thành object bất biến thường dễ kiểm soát hơn.

Không thực hiện `input.release()` thủ công trong `SimpleChannelInboundHandler` nếu auto-release vẫn bật, vì sẽ double-release. Nếu tự quản lý release, hãy cấu hình handler có chủ đích và ghi lại hợp đồng ownership.

## 8. Thứ tự response khi nhiều task hoàn thành không theo thứ tự

Đưa callback về một EventLoop giúp tránh cập nhật đồng thời state Channel, nhưng **không tự khôi phục thứ tự request** nếu nhiều worker chạy song song.

Ví dụ:

| Request | Lúc nhận | Thời gian xử lý | Lúc hoàn thành |
|---|---:|---:|---:|
| A | t=0 ms | 300 ms | t=300 ms |
| B | t=10 ms | 20 ms | t=30 ms |
| C | t=20 ms | 50 ms | t=70 ms |

Nếu gửi response khi hoàn thành, thứ tự outbound có thể là **B, C, A**. Đây là hậu quả tự nhiên của concurrency, không phải lỗi của `Channel.writeAndFlush`.

Ba chiến lược phổ biến:

| Chiến lược | Cách hoạt động | Đánh đổi |
|---|---|---|
| **Single-flight** | Mỗi Channel một request đang xử lý, tạm dừng/giới hạn tiếp nhận | Đơn giản, giữ thứ tự; throughput per-connection thấp hơn |
| **Correlation ID** | Response mang request ID; client tự đối chiếu | Cho phép out-of-order; protocol/client phải hỗ trợ |
| **Ordered emission** | Gán sequence khi nhận, buffer kết quả đến sớm, chỉ gửi khi các sequence trước đã sẵn | Giữ thứ tự trên wire nhưng cần queue bounded và chịu head-of-line blocking |

Ví dụ khái niệm ordered emission:

```java
// Pseudocode: toàn bộ state này chỉ cập nhật trên Channel EventLoop.
long sequence = nextRequestSequence++;
submitToWorker(sequence, immutableRequest);

// Khi worker hoàn tất:
channel.eventLoop().execute(() -> {
    completed.put(sequence, result);       // Map có giới hạn!
    while (completed.containsKey(nextToWrite)) {
        Result ready = completed.remove(nextToWrite++);
        writeResponse(ready);
    }
    flushIfNeeded();
});
```

Trong triển khai thực, `completed` phải có giới hạn byte/count và timeout. Một request chậm hoặc treo có thể khiến toàn bộ response sau đó bị giữ lại; cần chính sách fail/timeout/close rõ ràng. Với HTTP/2, response thuộc các stream riêng và có quy tắc ordering/flow control ở mỗi stream, không thể áp dụng máy móc cách gom toàn bộ Channel vào một thứ tự phản hồi chung.

**Nguyên tắc:** chạy trên cùng EventLoop giúp nhất quán thứ tự **thực thi các callback đã được schedule**, nhưng không quyết định callback của task nghiệp vụ nào sẽ được schedule trước.

## 9. Chọn giữa ctx.executor(), EventLoop và DefaultEventExecutorGroup

### 9.1. ctx.executor() có thể chạy ở đâu?

Mặc định, handler không được gắn executor group riêng sẽ chạy trên EventLoop của Channel. Tuy nhiên, khi thêm handler như sau:

```java
import io.netty.util.concurrent.DefaultEventExecutorGroup;

DefaultEventExecutorGroup businessGroup =
        new DefaultEventExecutorGroup(8);

pipeline.addLast(businessGroup, "business",
        new SomeBusinessHandler());
```

các callback của `SomeBusinessHandler` được dispatch qua executor thuộc group. Khi đó `ctx.executor()` của handler thường là executor thuộc nhóm này, **không phải Channel I/O EventLoop**.

Điều này hữu ích khi cần chuyển một phần xử lý ra khỏi EventLoop mà vẫn theo cơ chế handler của Netty. Tuy nhiên:

- Một handler đang xử lý tác vụ blocking dài có thể làm các callback khác **trong cùng executor** bị chậm; nhóm thread hữu hạn vẫn có nguy cơ cạn.
- Handler có state riêng phải nhất quán với ngữ cảnh thực thi đã chọn. Không vừa cập nhật cùng một state từ handler executor vừa cập nhật từ Channel EventLoop mà không có quy tắc đồng bộ.
- Nếu phần nghiệp vụ tự tạo future và callback có thể chạy nơi khác, cần chủ động quyết định callback nào chạm state và nơi gửi response.
- Không giả định việc thêm group tự động áp dụng bounded queue, rate limit hoặc timeout phù hợp với SLA của service.

### 9.2. Quy tắc ra quyết định

**Chọn Channel EventLoop** khi tác vụ là kiểm tra nhẹ, codec/protocol state, mutation trạng thái theo Channel, write/flush, timeout hoặc callback kết quả ngắn.

**Chọn worker pool bounded** khi phải dùng thư viện blocking hoặc CPU-bound đáng kể. Với blocking I/O, điều chỉnh số worker theo thời gian chờ và hạn mức downstream; với CPU-bound, tránh tạo số thread khổng lồ vượt khả năng CPU.

**Chọn async API** khi downstream cung cấp client non-blocking thật sự. Callback có thể lấy kết quả mà không giữ một worker thread chờ network, nhưng vẫn phải giới hạn số request in-flight.

**Chọn DefaultEventExecutorGroup** khi muốn offload trọn callback của handler và hiểu rõ semantics của executor gắn với `ChannelHandlerContext`; nó không thay thế mọi cơ chế chuyên biệt cho business task.

Không dùng `ctx.executor().submit(...).sync()` hoặc `future.get()` ngay trong callback của EventLoop để "đảm bảo kết quả". Đó là đợi blocking có thể làm chết tiến trình của chính công việc đang cần EventLoop.

## 10. Kiểm soát tải từ lúc nhận request tới lúc gửi response

Một thiết kế trả kết quả về Channel cần backpressure **cả chiều input lẫn output**.

### 10.1. Phía input: đừng tạo task vô hạn

Nếu một Channel nhận 5.000 request/s nhưng worker chỉ xử lý được 100 request/s, việc gọi `executor.execute(...)` vô hạn sẽ làm tăng hàng đợi hoặc số rejection liên tục. Cần phối hợp:

- Giới hạn số request in-flight **theo Channel** và **toàn dịch vụ**.
- Dùng queue bounded; quy định rõ overflow là reject, đóng connection, retry-after hay pause nguồn.
- Với API được phép, giảm `AUTO_READ` hoặc credit ở tầng ứng dụng khi hết khả năng xử lý.
- Phân biệt task đã được nhận với task bị từ chối; không chiếm quota rồi quên trả trong nhánh lỗi.
- Đặt timeout/cancellation và rate limit trước khi gọi downstream.

### 10.2. Phía output: Channel writable chưa phải đủ điều kiện duy nhất

`Channel.isWritable()` phản ánh áp lực ghi ở Netty theo `WriteBufferWaterMark` và các cờ writability, không phải bảo đảm có thể ghi vô hạn. Một response lớn vẫn có thể đẩy pending outbound vượt high watermark.

Ví dụ chính sách:

```text
Worker hoàn tất
      |
      v
EventLoop callback
      |
      +-- Channel closed? ----------> Drop + cleanup
      |
      +-- Result quá lớn? ----------> Reject/limit output
      |
      +-- Channel unwritable? ------> Queue bounded / pause / close
      |
      +-- Có quota? ----------------> Encode + writeAndFlush
                                           |
                                           v
                                      ChannelFuture listener
```

Khi Channel unwritable, **không lập lịch lại cùng response liên tục** bằng một vòng `eventLoop.execute(...)` vô hạn. Điều đó chỉ tăng CPU và event-loop task queue. Nếu cần đợi, hãy giữ kết quả trong queue có giới hạn và resume qua `channelWritabilityChanged(...)`, hoặc chủ động đóng kết nối chậm theo chính sách.

### 10.3. Kết hợp với protocol cụ thể

- **TCP tự thiết kế:** dùng framing như `LengthFieldBasedFrameDecoder` hoặc `LineBasedFrameDecoder`; không coi một lần `write` là một packet/message ở phía nhận.
- **WebSocket:** sử dụng `TextWebSocketFrame`/`BinaryWebSocketFrame` và tôn trọng Ping/Pong/Close. Không dừng đọc control frames tùy tiện nếu giao thức yêu cầu vẫn nhận.
- **HTTP/1.1:** quản lý keep-alive, pipelining và thứ tự response. Với `FullHttpRequest` phải copy DTO hoặc retain đúng cách trước khi rời handler.
- **HTTP/2:** mỗi stream có state và flow-control riêng. Quota cả stream lẫn parent connection.
- **TLS:** response phải đi qua `SslHandler`; completion của TLS handshake và trạng thái closing ảnh hưởng thời điểm có thể gửi.
- **UDP:** không có TCP stream/writability giống hệt; response cần giữ đúng địa chỉ `sender` khi xử lý `DatagramPacket` và quản lý timeout/idempotency riêng.

## 11. Lifecycle, timeout và hủy tác vụ

Một Channel có thể bị đóng vì client tự ngắt, read timeout, TLS failure, server shutdown hoặc overload. Kết quả nghiệp vụ đến muộn phải được xử lý có chủ đích.

### 11.1. Các mốc cần quan sát

| Mốc | Ý nghĩa | Hành động |
|---|---|---|
| Request được parse | Dữ liệu hợp lệ, thuộc Channel cụ thể | Tạo request ID/DTO, xác minh quota |
| Task accepted | Executor/async service nhận công việc | Bắt đầu deadline, theo dõi in-flight |
| Task timeout | Quá hạn nghiệp vụ | Ghi metrics, cancel nếu được, tránh ghi late result |
| Channel inactive | Socket đóng | Hủy timer/queue, đánh dấu session không còn hợp lệ |
| Task completed | Worker/async service hoàn tất | Schedule callback về EventLoop nếu còn khả thi |
| Write completed | ChannelFuture thành công/thất bại | Cập nhật state/metrics; lỗi thì cleanup |
| Server shutdown | Không nhận thêm công việc mới | Drain có thời hạn, shutdown executor và Channel |

### 11.2. Hủy không phải lúc nào cũng tức thời

`Future.cancel(true)` có thể ngắt một task đang chờ hoặc thread làm việc, nhưng không phải mọi JDBC driver, SDK hay RPC blocking đều phản ứng ngay với interruption. Vì thế, cần timeout **ở chính downstream** và tài nguyên truy vấn có thể đóng/hủy theo API của nó.

Một mô hình an toàn dùng request ID cùng token trạng thái:

```java
// Mọi mutation của requestState và Channel diễn ra trên EventLoop.
if (requestState.cancelled || !channel.isActive()) {
    discardResult();
    return;
}
writeResponse(result);
```

Đối với request đã timeout, callback đến muộn không được làm sống lại trạng thái hay gửi response thứ hai. Nếu có timer khác cập nhật state, hẹn timer trên EventLoop để tránh race.

### 11.3. Shutdown worker pool đúng vòng đời

Executor là tài nguyên của ứng dụng/server. Không gọi `shutdown()` mỗi lần một `Channel` đóng nếu executor được dùng chung. Khi server shutdown:

1. Ngừng chấp nhận request mới.
2. Chờ/cancel task theo deadline.
3. Gửi hoặc hoàn tất các response còn được phép.
4. Đóng Channel/graceful protocol close.
5. Shutdown executor chung và giải phóng tài nguyên.

Trong môi trường có nhiều loại job (DB read, ghi audit, xử lý ảnh), nên xét khả năng dùng pool riêng để tránh một loại tác vụ gây đói tài nguyên cho loại khác.

## 12. Bối cảnh nghiệp vụ: security, tracing và ThreadLocal

Ngữ cảnh thực thi có thể thay đổi khi chuyển từ EventLoop sang worker và ngược lại. Những dữ liệu chỉ gắn với thread, như logging MDC, `ThreadLocal` hay security context tự viết, **không tự động đi cùng request**.

Không nên dựa vào:

```java
// SAI nếu coi ThreadLocal từ EventLoop luôn có trên worker:
UserContext current = CURRENT_USER.get();
workers.execute(() -> audit(current, CURRENT_USER.get()));
```

Giải pháp thích hợp là tạo **request context bất biến** chứa những thông tin tối thiểu cần thiết:

```java
record RequestContext(
        String correlationId,
        String principalId,
        long deadlineNanos
) {}
```

Truyền context tường minh vào task. Khi cài MDC tạm trên worker, phải xóa trong `finally` vì worker thread được tái sử dụng. Không đưa raw access token/secret vào log hoặc response. Thực hiện authorization dựa trên principal/permission đã được kiểm chứng, không dựa vào chỉ số thread hoặc một Channel được tái dùng khác.

Cần lưu ý **Netty 4.1 có thể chạy trên các phiên bản Java khác nhau**: `record` là cú pháp Java hiện đại; nếu môi trường dự án dùng Java cũ hơn, thay bằng class immutable tương đương.

## 13. Quan sát và chẩn đoán hệ thống

Để xác minh việc trả kết quả về Channel thực sự không làm nghẽn hệ thống, thu thập tối thiểu:

| Metric | Diễn giải |
|---|---|
| `request_received` | Tốc độ request đến trên mỗi Channel/route |
| `business_in_flight` | Số business task đang chờ/chạy, tách theo loại |
| `worker_queue_depth` | Số task đang xếp hàng ở executor bounded |
| `worker_rejections` | Số lần từ chối vì quá tải |
| `business_latency_ms` | Thời gian xử lý downstream; tách queue wait/execute nếu có |
| `event_loop_lag_ms` | Độ trễ thực thi task/timer trên EventLoop |
| `late_result_dropped` | Kết quả tới sau timeout hoặc Channel đã đóng |
| `channel_unwritable_duration` | Thời gian Channel bị backpressure |
| `write_failure` | Tỷ lệ write future thất bại |
| `response_latency_ms` | Thời gian từ request tới khi enqueue/ghi xong; tách ACK nghiệp vụ |
| `bytebuf_leak_signals` | Chỉ dấu leak/direct memory tăng bất thường |

Đối với correlation ID, nên log cùng request ở những điểm quan trọng: **received, admitted, started, completed, scheduled, written, failed/dropped**. Đừng in toàn bộ body chứa dữ liệu nhạy cảm chỉ vì cần debug.

Một triệu chứng thường gặp: CPU EventLoop không cao nhưng p99 latency tăng mạnh. Có thể nguyên nhân là worker pool queue chờ lâu, database quá tải hoặc callback kết quả được schedule chậm. Cần đo nhiều giai đoạn thay vì chỉ xem thời gian `channelRead0(...)`.

## 14. Kiểm thử với EmbeddedChannel và executor có thể điều khiển

`EmbeddedChannel` thích hợp để kiểm tra handler không block, kết quả được gửi qua outbound pipeline, close/late response được xử lý và ownership đúng. Với worker thực chạy song song, unit test có thể không ổn định do thời điểm hoàn thành task khó dự đoán. Một **fake async service** trả `CompletableFuture` do test chủ động hoàn tất giúp kiểm tra đường callback một cách xác định.

### 14.1. Handler tối giản cho async completion

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

final class AsyncResultHandler extends SimpleChannelInboundHandler<String> {
    private final Function<String, CompletionStage<String>> service;

    AsyncResultHandler(
            Function<String, CompletionStage<String>> service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        service.apply(request).whenComplete((reply, error) -> {
            try {
                ch.eventLoop().execute(() -> {
                    if (!ch.isActive()) {
                        return;
                    }
                    String response = (error == null ? reply : "ERROR") + "\n";
                    ctx.writeAndFlush(response).addListener(f -> {
                        if (!f.isSuccess()) {
                            ch.close();
                        }
                    });
                });
            } catch (RejectedExecutionException shutdown) {
                // EventLoop không còn nhận task.
            }
        });
    }
}
```

Handler này chỉ dùng để **test cơ chế quay lại EventLoop**. Nó chưa giới hạn số request in-flight, response size hoặc thứ tự nếu nhiều request hoàn thành khác nhau; các giới hạn đó được giải thích ở các phần trước.

### 14.2. Unit test đường phản hồi

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class AsyncResultHandlerTest {
    @Test
    void sendsResultOnlyAfterAsyncCompletion() {
        CompletableFuture<String> pending = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8),
                new AsyncResultHandler(req -> pending));

        try {
            channel.writeInbound("ping");

            // Service chưa hoàn tất nên chưa có outbound response.
            assertNull(channel.readOutbound());

            pending.complete("pong");
            channel.runPendingTasks();

            ByteBuf written = channel.readOutbound();
            assertNotNull(written);
            try {
                assertEquals("pong\n",
                        written.toString(StandardCharsets.UTF_8));
            } finally {
                written.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Giải thích:

- `EmbeddedChannel` không cần mở socket TCP thật.
- `CompletableFuture` cho phép test quyết định chính xác lúc nghiệp vụ hoàn thành.
- `runPendingTasks()` chạy các task đã được schedule vào EventLoop giả lập khi cần.
- `StringEncoder` minh họa response đi qua outbound pipeline, được quan sát như `ByteBuf`.
- `readOutbound()` chuyển quyền sở hữu buffer cho test; phải `release()` sau khi kiểm tra.
- `finishAndReleaseAll()` dọn các message còn trong EmbeddedChannel.

### 14.3. Ma trận kiểm thử tối thiểu

| Kịch bản | Điều cần xác minh |
|---|---|
| Task hoàn tất thành công | Chỉ một response được đưa vào đúng Channel |
| Task phát sinh exception | Gửi lỗi đã chuẩn hóa, không lộ stack trace |
| Client đóng trước completion | Không write vào Channel đã đóng, không leak |
| Worker pool đầy | Có phản hồi overload hoặc chính sách đóng, không chạy blocking trên EventLoop |
| Request chứa ByteBuf inbound | DTO copy/retain đúng; không truy cập buffer đã release |
| Hai request hoàn thành đảo thứ tự | Correlation ID hoặc ordered emission hoạt động đúng policy |
| Channel unwritable | Không queue vô hạn, biết pause/drop/close |
| Response quá lớn | Bị giới hạn trước khi cấp phát/ghi vượt ngân sách |
| EventLoop shutdown | Callback schedule bị từ chối được xử lý |
| Shutdown server | Worker pool, timers, Channel đều được giải phóng đúng lifecycle |
| HTTP/2 hai stream | Response trả về đúng stream, không lẫn state parent/child |
| TLS hoặc WebSocket | Response đi qua encoder và TLS đúng cấu hình |

Cần bổ sung **integration test TCP thật** để kiểm tra framing, flush, TLS handshake, peer disconnect và độ trễ khi có nhiều Channel. Test `EmbeddedChannel` một mình không chứng minh hệ thống chịu tải hay downstream blocking đã có timeout đúng.

## 15. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi JDBC ngay trong `channelRead0` | Block EventLoop, làm chậm nhiều Channel | Worker bounded hoặc async driver |
| Dùng `Future.get()`, `sync()`, `join()` trong I/O callback | Chặn hoặc có thể gây deadlock | Listener/completion callback |
| Gọi `CompletableFuture.supplyAsync` không chỉ định executor cho blocking job | Khó kiểm soát tải và pool chia sẻ | Executor chuyên dụng có giới hạn |
| Dùng `CallerRunsPolicy` cho task blocking | Khi quá tải, task có thể chạy trên EventLoop | Dùng `AbortPolicy` và xử lý rejection |
| Giữ `ByteBuf` inbound trong worker không `retain` | Truy cập buffer đã release | Copy DTO hoặc retained reference có release |
| Gửi về một biến Channel toàn cục | Trả response nhầm client | Giữ Channel/stream context của request |
| Tin rằng task xong là Channel còn active | Write fail hoặc giữ kết quả thừa | Kiểm tra active/state khi callback về |
| Dùng `ctx.executor()` mặc định coi là I/O EventLoop | State bị cập nhật ở thread khác | Hiểu executor gắn handler; dùng `channel.eventLoop()` khi cần |
| Trả response theo completion nhưng yêu cầu thứ tự | Response B tới trước A | Single-flight, sequence ID hoặc reorder bounded |
| Schedule callback vô hạn khi unwritable | EventLoop task queue tăng, OOM | Bounded queue, flow control, overload policy |
| Không chờ/quan sát write future | Mất lỗi ghi, resume quá sớm | Listener kiểm tra success/failure |
| Quên context tracing/authorization khi đổi thread | Log thiếu correlation, xử lý sai danh tính | Truyền request context immutable, dọn MDC |

## 16. Bài tập thực hành

**Tình huống:** dịch vụ đặt vé chạy Netty. Mỗi kết nối TCP gửi yêu cầu `CHECK seat-42` hoặc `RESERVE seat-42`, server truy vấn database có lúc mất 500 ms. Hệ thống có 20.000 kết nối đồng thời; một số client gửi nhiều request liên tiếp, một số thoát trước khi DB trả kết quả. Mạng có thể chậm; server phải bảo toàn ý nghĩa "đặt vé đúng một lần" khi client retry.

Thiết kế:

1. Chỉ ra ranh giới giữa decoder, EventLoop, worker pool/async client, business service và outbound encoder.
2. Quyết định single-flight, correlation ID hay ordered emission theo tính chất `CHECK` và `RESERVE`. Giải thích thứ tự response mong muốn.
3. Thiết kế executor bounded, xử lý queue đầy và timeout ở database.
4. Mô tả cách tạo DTO trước khi `SimpleChannelInboundHandler` auto-release dữ liệu inbound.
5. Khi kết quả về, kiểm tra Channel, request deadline, quyền gửi response, writability và xử lý write future.
6. Quy định hành vi khi client đóng trước khi `RESERVE` hoàn tất: kết quả nghiệp vụ có cần được lưu bền vững, tra cứu theo idempotency key hay không?
7. Thiết kế kiểm thử `EmbeddedChannel` cho success/failure/late completion, cùng kiểm thử tích hợp khi socket đọc chậm.
8. Xây dựng metrics cho queue, rejection, timeout, event-loop lag, late result và response latency.

**Tiêu chí đạt:** không gọi blocking DB trên EventLoop; không schedule task vô hạn; không dùng `ByteBuf` đã release; response đến đúng Channel; xử lý được out-of-order, disconnect, overload và retry nghiệp vụ.

## 17. Ghi nhớ

- **EventLoop** dành cho I/O, trạng thái Channel và callback ngắn; tác vụ blocking hoặc CPU nặng cần chiến lược thực thi khác.
- **`ctx.executor()` không luôn đồng nghĩa `channel.eventLoop()`** khi handler được cấu hình với `EventExecutorGroup`.
- Chuyển kết quả từ worker về Channel qua `channel.eventLoop().execute(...)` giúp quản lý state và outbound tại một nơi; vẫn phải kiểm soát thứ tự nghiệp vụ.
- Khi xử lý bất đồng bộ, hãy truyền **DTO/byte[] bất biến**, hoặc `retain/release` `ByteBuf` rõ ràng.
- **Mỗi request gắn với đúng Channel/stream và request ID**; khi callback về phải kiểm tra lifecycle, timeout và khả năng ghi.
- Pool, queue, số in-flight và pending outbound phải có **giới hạn**; không chặn EventLoop bằng `get()`, `join()`, `sync()` hay busy-wait.
- Ghi thành công theo `ChannelFuture` **không đồng nghĩa peer đã xử lý nghiệp vụ**. Những thao tác quan trọng cần ACK, idempotency và lưu trữ trạng thái riêng.
- Kiểm thử callback completion, client disconnect, overload, ownership và protocol ordering trước khi đưa vào production.

### Tài liệu tham khảo

- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 — DefaultEventExecutorGroup](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultEventExecutorGroup.html)
- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
