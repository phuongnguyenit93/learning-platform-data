# Listener, callback và kiểm tra nguyên nhân thất bại

> **Chương: Future và Promise**  
> **Phạm vi:** Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, nhiều thao tác mạng như `bind`, `connect`, `writeAndFlush` và `close` hoàn thành bất đồng bộ. Bài này hướng dẫn đăng ký listener/callback, đọc kết quả Future, phân biệt lỗi và hủy, dùng Promise đúng quyền sở hữu, giữ `EventLoop` không bị chặn và kiểm thử các đường thành công/thất bại. Các nguyên tắc áp dụng cho TCP/UDP, `ChannelPipeline`, codec, `ByteBuf`, TLS và backpressure.

## 1. Vấn đề: gọi một thao tác không đồng nghĩa thao tác đã hoàn thành

Xét một client TCP:

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
~~~

Lời gọi này **yêu cầu** Netty kết nối và trả ngay một `ChannelFuture`. Tại thời điểm trả về, kết nối có thể vẫn đang chờ, đã thành công, đã thất bại hoặc có thể bị hủy. Chương trình không được tự kết luận “đã kết nối” chỉ vì không có exception được ném ngay khi gọi `connect`.

Tương tự:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(message);
~~~

`writeAndFlush` không trả về ACK của ứng dụng bên kia. Nó trả về một đối tượng dùng để theo dõi **kết quả thao tác ghi theo hợp đồng của Netty/transport**. Để biết nghiệp vụ phía remote đã xử lý hay chưa, cần thiết kế ACK/response ở tầng giao thức.

**Một cách suy nghĩ đúng:**

1. Khởi phát thao tác bất đồng bộ.
2. Giữ đối tượng Future để quan sát kết quả.
3. Đăng ký listener được gọi khi thao tác hoàn tất.
4. Trong callback, phân biệt success, cancellation và failure.
5. Đọc `cause()` ở đường thất bại; phân loại và quyết định retry, close, ghi metric hoặc báo lỗi cho tầng gọi.
6. Không chặn I/O EventLoop để chờ Future hoàn thành.

~~~mermaid
flowchart TD
    A["Khởi phát bind/connect/write/close"] --> B["Nhận ChannelFuture"]
    B --> C["Đăng ký addListener(...)"]
    C --> D{"Future hoàn tất?"}
    D -->|Chưa| E["Netty xử lý I/O, luồng gọi tiếp tục"]
    E --> D
    D -->|Rồi| F{"isSuccess()?"}
    F -->|Có| G["Xử lý thành công, không blocking"]
    F -->|Không| H{"isCancelled()?"}
    H -->|Có| I["Xử lý hủy theo chính sách"]
    H -->|Không| J["Đọc cause(), phân loại lỗi"]
    J --> K["Metrics / cleanup / retry có kiểm soát"]
~~~

## 2. ChannelFuture, Future, ChannelPromise và Promise

Netty có hệ thống Future/Promise riêng trong các package `io.netty.channel` và `io.netty.util.concurrent`.

| Đối tượng | Mục đích | Ai thường sở hữu? |
|---|---|---|
| `io.netty.util.concurrent.Future<V>` | Quan sát kết quả bất đồng bộ kiểu `V`, dùng listener, `isSuccess()`, `cause()` | Bên gọi/thành phần theo dõi |
| `io.netty.util.concurrent.Promise<V>` | Vừa là Future vừa có quyền hoàn tất `trySuccess`/`tryFailure` | Thành phần thực hiện công việc |
| `io.netty.channel.ChannelFuture` | Future của thao tác liên quan `Channel`, có `channel()` | Caller của `bind/connect/write/close` |
| `io.netty.channel.ChannelPromise` | Promise dành cho thao tác Channel; được truyền qua outbound handler | Netty, custom outbound handler khi quản lý thao tác |
| `ChannelFutureListener` | Listener chuyên cho `ChannelFuture` | Mã xử lý connect/write/close |
| `GenericFutureListener` | Listener tổng quát của Netty Future | Mã xử lý các Future có giá trị |
| `java.util.concurrent.Future<V>` | Future của JDK | API/concurrency của JDK, **không mặc nhiên có** Netty `addListener` |

### 2.1. Future là mặt quan sát; Promise là mặt hoàn tất

Một Future trả lời:

- Đã xong chưa? `isDone()`.
- Thành công không? `isSuccess()`.
- Đã hủy không? `isCancelled()`.
- Nếu thất bại thì nguyên nhân gì? `cause()`.
- Có listener nào cần chạy sau completion? `addListener(...)`.

Một Promise bổ sung phương thức cho **bên thực hiện**:

~~~java
Promise<String> promise = ctx.executor().newPromise();

promise.trySuccess("ready");
// Hoặc ở đường lỗi:
promise.tryFailure(new IllegalStateException("not ready"));
~~~

Đây là minh họa API, **không** có ý nghĩa gọi cả `trySuccess` và `tryFailure` như hai bước của một công việc. Promise chỉ có **một** kết quả cuối cùng: thành công, lỗi hoặc hủy. `trySuccess`/`tryFailure` trả boolean khi cố hoàn tất; thao tác hoàn tất lần hai không được chấp nhận.

Khác biệt quan trọng: code caller thường nhận Future và **không có quyền tự tuyên bố I/O đã thành công**. Không biến `ChannelFuture` nhận từ `writeAndFlush` thành một Promise rồi tự `setSuccess` chỉ để kích hoạt business logic.

### 2.2. Đừng trộn Netty Future với CompletableFuture một cách máy móc

Netty Future có `addListener(...)` và executor gắn với thông báo completion. JDK `CompletableFuture` có các combinator như `thenApply`, `whenComplete`, `handle`. Hai họ API khác nhau:

~~~text
Netty: io.netty.util.concurrent.Future<T>
JDK:   java.util.concurrent.Future<T>
JDK:   java.util.concurrent.CompletableFuture<T>
~~~

Khi kết hợp, phải chủ động truyền kết quả/lỗi, lựa chọn executor cho callback và xử lý hủy/timeout. Không giả định `CompletableFuture.whenComplete` tự chạy trên I/O EventLoop hoặc `ChannelFuture` tự tham gia một chuỗi `thenCompose`.

## 3. Đọc trạng thái Future cho đúng

Một Future có thể chưa xong, thành công, thất bại hoặc bị hủy.

| Trạng thái logic | `isDone()` | `isSuccess()` | `isCancelled()` | `cause()` |
|---|---|---|---|---|
| Pending | `false` | `false` | `false` | Chưa có nguyên nhân lỗi cuối cùng |
| Success | `true` | `true` | `false` | Thông thường `null` |
| Failure | `true` | `false` | `false` | Nguyên nhân thất bại để chẩn đoán |
| Cancelled | `true` | `false` | `true` | Không nên dùng như một failure cause thông thường |

Khi listener được thông báo completion, Future đã xong; không cần làm vòng lặp tự polling `isDone()`.

Mẫu xử lý rõ ba nhánh:

~~~java
future.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        onSuccess(completed.channel());
        return;
    }

    if (completed.isCancelled()) {
        onCancelled();
        return;
    }

    Throwable cause = completed.cause();
    onFailure(cause);
});
~~~

`onSuccess`, `onCancelled` và `onFailure` là các hàm ứng dụng cần định nghĩa. Không lấy `cause().getMessage()` trước khi kiểm tra thất bại: Future thành công hoặc chưa hoàn tất có thể trả `null`. Trong nhánh lỗi, nên giữ **kiểu exception và chuỗi cause**, thay vì chỉ log một message ngắn rồi mất thông tin.

### 3.1. isDone không có nghĩa thành công

Sai:

~~~java
if (future.isDone()) {
    // Sai: có thể đã thất bại hoặc bị hủy.
    sendApplicationRequest();
}
~~~

Đúng:

~~~java
future.addListener((ChannelFuture f) -> {
    if (f.isSuccess()) {
        sendApplicationRequest();
    } else if (f.isCancelled()) {
        recordCancelled();
    } else {
        handleFailure(f.cause());
    }
});
~~~

Các hàm ở đây là ví dụ ứng dụng. Việc gửi dữ liệu phải dùng **Channel thực sự đã kết nối** và tuân thủ TLS/auth readiness, không chỉ dựa trên connect future nếu còn các bước bắt tay bảo mật.

### 3.2. Có thể addListener sau khi Future đã hoàn tất

`addListener` không đòi đăng ký **trước** thời điểm completion; nếu Future đã xong, Netty vẫn sắp xếp thông báo listener theo cơ chế của executor. Tuy nhiên, **không giả định callback luôn được gọi ngay lập tức trên thread đang đăng ký** hoặc luôn bị trì hoãn một tick. Thiết kế callback phải chịu được việc completion diễn ra rất nhanh.

Một listener có thể được gọi trước khi code sau `addListener` hoàn tất các thay đổi state khác nếu điều kiện executor cho phép; vì vậy khởi tạo state mà callback cần **trước khi đăng ký listener**, hoặc dùng cơ chế đồng bộ/owner executor rõ ràng.

## 4. Viết listener và callback đúng cách

### 4.1. ChannelFutureListener

~~~java
ChannelFuture future = channel.writeAndFlush("HELLO\n");

future.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        writeSuccessCounter.increment();
    } else if (completed.isCancelled()) {
        writeCancelledCounter.increment();
    } else {
        writeFailureCounter.increment();
        Throwable error = completed.cause();
        classifyWriteFailure(error);
        completed.channel().close();
    }
});
~~~

Ví dụ giả định các counter và `classifyWriteFailure` thuộc ứng dụng. Các counter shared phải dùng primitive đồng thời phù hợp, chẳng hạn `LongAdder`, nếu nhiều EventLoop cùng cập nhật.

Netty có các listener tiện ích như:

~~~java
channel.writeAndFlush("OK\n")
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

`CLOSE_ON_FAILURE` đóng Channel nếu thao tác thất bại. Nó ngắn gọn, nhưng **không thay thế việc ghi metric hoặc chẩn đoán cause** khi production cần hiểu lý do lỗi.

### 4.2. GenericFutureListener với kết quả không phải Channel

Giả sử ứng dụng có một Future bất đồng bộ trả về String:

~~~java
Promise<String> operation = ctx.executor().newPromise();

operation.addListener(completed -> {
    if (completed.isSuccess()) {
        String value = operation.getNow();
        consumeValue(value);
    } else if (completed.isCancelled()) {
        onCancelled();
    } else {
        onFailure(completed.cause());
    }
});
~~~

`getNow()` đọc kết quả **không chặn**. Trong nhánh success, kết quả có thể là `null` nếu Promise được hoàn tất bằng `null`, vì vậy nếu cần phân biệt “chưa có kết quả” với “thành công nhưng kết quả null”, hãy dựa trên `isSuccess()` chứ không chỉ kiểm tra `getNow() != null`.

### 4.3. Listener có thể thực thi trên luồng nào?

Với I/O ChannelFuture thông thường, thông báo listener gắn với executor/EventLoop liên quan đến Channel. Netty cũng cho phép tạo Future/Promise với executor khác. Vì vậy, **không lấy thread name hoặc thứ tự callback ngẫu nhiên làm hợp đồng nghiệp vụ**.

Các quy tắc an toàn:

- Giữ listener **ngắn và không blocking**. Nếu chạy trên EventLoop, nó chia sẻ thời gian với nhiều Channel.
- Không thực hiện JDBC đồng bộ, `Thread.sleep(...)`, `Future.get()` hoặc công việc CPU rất lớn trong listener I/O.
- Khi callback của thư viện ngoài chạy trên thread khác, cập nhật state sở hữu bởi EventLoop qua `channel.eventLoop().execute(...)` hoặc executor của handler.
- Handler được thêm vào `DefaultEventExecutorGroup` có thể nhận callback trên executor riêng. Hãy xác định owner của state thay vì mặc định mọi callback đều cùng I/O thread.
- Xử lý exception trong callback. Một exception ném từ listener **không đồng nghĩa** Future gốc sẽ tự chuyển từ success sang failure hoặc tự retry thao tác.

### 4.4. Đăng ký nhiều listener

~~~java
ChannelFuture write = channel.writeAndFlush(response);

write.addListener((ChannelFuture f) -> updateWriteMetrics(f));
write.addListener((ChannelFuture f) -> notifyApplication(f));
~~~

Cả hai listener quan sát **cùng một kết quả**. Dù Netty quản lý việc thông báo listener, không nên thiết kế logic đúng-sai phụ thuộc vào thứ tự chi tiết giữa nhiều callback hoặc việc một callback chặn callback khác. Nếu có chuỗi hành động phụ thuộc nhau, hãy gom thành một listener ngắn hoặc mô hình hóa thành state machine rõ ràng.

## 5. Kiểm tra nguyên nhân thất bại bằng cause()

Một listener chỉ log `"future failed"` không giúp xác định lỗi ở đâu. Cần kiểm tra:

1. **Thao tác nào thất bại?** `bind`, `connect`, `write`, `close`, TLS handshake hay ứng dụng?
2. **Channel nào?** Địa chỉ local/remote, loại transport, mã kết nối (tránh lộ dữ liệu nhạy cảm).
3. **Kiểu exception gốc và cause chain là gì?**
4. **Lỗi thuộc diện retry được không?** Lỗi tạm thời khác lỗi cấu hình/giao thức.
5. **Cần cleanup gì?** Channel, timeout, pending request, `ByteBuf`, quota và metric.

Ví dụ dùng trình phân loại không phụ thuộc chuỗi message:

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.TimeoutException;

static String classify(Throwable error) {
    if (error == null) {
        return "unknown";
    }
    if (error instanceof ConnectException) {
        return "connection-refused-or-unreachable";
    }
    if (error instanceof ClosedChannelException) {
        return "channel-closed";
    }
    if (error instanceof SocketTimeoutException
            || error instanceof TimeoutException) {
        return "timeout";
    }
    return error.getClass().getSimpleName();
}
~~~

Đây là bộ phân loại **minh họa**, không phải danh mục toàn bộ Netty exceptions. `ConnectException` có nhiều hoàn cảnh khác nhau; xem message/cause và network diagnostics trước khi quyết định retry. Timeout trong Netty còn có loại riêng tùy handler, ví dụ `ReadTimeoutException`, và một số loại không kế thừa những exception JDK ở trên.

### 5.1. Bảng tình huống phổ biến

| Thao tác | Lỗi/triệu chứng | Hướng kiểm tra | Phản ứng gợi ý |
|---|---|---|---|
| `bind` | `BindException`, địa chỉ/port không dùng được | Cổng bị chiếm, quyền bind, địa chỉ, transport | Fail startup; không báo service ready |
| `connect` | `ConnectException` | Server đã listen chưa, firewall, DNS/route, cổng | Log cause; retry nếu phù hợp chính sách |
| `connect` | Timeout | `CONNECT_TIMEOUT_MILLIS`, mạng/downstream, địa chỉ | Backoff, giới hạn retry; không loop vô hạn |
| `writeAndFlush` | `ClosedChannelException` hoặc lỗi I/O | Channel đã close/peer reset, outbound pressure | Bỏ/đánh dấu request thất bại, cleanup |
| TLS handshake | `SSLException` hoặc handshake future thất bại | Trust, certificate, hostname, TLS version, timeouts | Không cho phép nghiệp vụ trước TLS-ready |
| Decoder | `DecoderException`, frame quá dài | Dữ liệu không hợp lệ hoặc cấu hình codec sai | Đóng child lỗi, không dừng mọi listener |
| Custom Promise | `IllegalStateException`, lỗi nghiệp vụ | Điều kiện state, task fail/rejected | Fail Promise bằng lỗi có ngữ cảnh |
| EventLoop shutdown | Task submit rejected | Lifecycle shutdown, executor state | Không enqueue thêm việc, cleanup local |

**Quan trọng:** bảng chỉ nói lỗi cần nghĩ tới; API Netty/transport và thời điểm phát hiện lỗi quyết định nơi exception được thông báo. Một lỗi TLS có thể đến từ `SslHandler.handshakeFuture()` hoặc `exceptionCaught` trên pipeline, chứ không nhất thiết từ Future của TCP connect.

### 5.2. Giữ root cause, không tạo một lỗi “mới tinh” làm mất nguồn

Sai:

~~~java
promise.tryFailure(new RuntimeException("Request failed"));
~~~

nếu đã có `Throwable original` chi tiết. Tốt hơn:

~~~java
promise.tryFailure(
    new IllegalStateException("Unable to produce response", original)
);
~~~

Đồng thời tránh trả nguyên văn stack trace hoặc đường dẫn nội bộ cho client. Chẩn đoán đầy đủ lưu ở logs/telemetry phía server, client chỉ nhận lỗi giao thức đã được chuẩn hóa và không chứa bí mật.

## 6. Kịch bản 1: bind server và listener kiểm tra thất bại

`ServerBootstrap.bind(...)` trả `ChannelFuture`. Ứng dụng cần chỉ báo readiness khi nó **thành công**.

~~~java
ChannelFuture bindFuture =
    serverBootstrap.bind("127.0.0.1", 9000);

bindFuture.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        // Đánh dấu listener đã bind; TLS/client auth là chuyện riêng.
        onServerBound(completed.channel().localAddress());
    } else if (completed.isCancelled()) {
        onBindCancelled();
    } else {
        onStartupFailure(completed.cause());
    }
});
~~~

Các hàm `onServerBound`, `onBindCancelled`, `onStartupFailure` là của ứng dụng. Khi startup thất bại phải đóng các `EventLoopGroup` đã tạo trong đúng đường cleanup. Không mở health/readiness ở trạng thái “healthy” chỉ vì đã gửi yêu cầu bind.

### 6.1. sync ở main thread khác sync trong handler

Ứng dụng console có thể dùng:

~~~java
try {
    Channel listener = serverBootstrap.bind(9000).sync().channel();
    listener.closeFuture().sync();
} finally {
    bossGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

Đây là cách **chặn thread main** để quản lý vòng đời process. Nó không phủ nhận đặc tính async của Netty, vì các I/O EventLoop tiếp tục chạy. Tuy nhiên, **không được** gọi `sync()` trong handler hoặc listener đang cần chính EventLoop thực hiện thao tác tương ứng.

Nếu ứng dụng được điều phối bởi framework, quản lý lifecycle bằng callback/future của framework thay vì tùy tiện chặn một thread quản lý.

## 7. Kịch bản 2: TCP client connect và đường retry

Một kết nối TCP có thể bị từ chối ngay, timeout, hoặc thành công rồi bị đóng rất sớm. Xử lý kết quả phải tách khỏi chính sách reconnect.

~~~java
ChannelFuture connection =
    bootstrap.connect("127.0.0.1", 9000);

connection.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        Channel ch = completed.channel();
        // TCP active; nếu có TLS/auth phải chờ mốc ready riêng.
        onTcpConnected(ch);
        return;
    }

    Throwable cause = completed.cause();

    if (completed.isCancelled()) {
        onAttemptCancelled();
    } else {
        onConnectFailure(cause);
    }

    completed.channel().close();
});
~~~

**Không dùng callback thất bại để gọi `bootstrap.connect(...)` liên tục không delay**. Khi server down, hàng nghìn client có thể tạo reconnect storm. Hãy dùng exponential backoff + jitter, retry budget, và một coordinator sở hữu state `CONNECTING/BACKING_OFF/CONNECTED/STOPPING`.

### 7.1. Connect future khác closeFuture

- `connect(...)` Future cho biết **attempt kết nối** hoàn tất thế nào.
- `channel.closeFuture()` cho biết Channel đó **đã đóng**.

Một TCP Channel có thể connect thành công rồi đóng sau vài mili giây. Vậy callback connect success và callback close cùng có thể chạy trong vòng đời một Channel.

~~~java
connection.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        handleConnectError(f.cause());
        return;
    }

    Channel ch = f.channel();
    ch.closeFuture().addListener((ChannelFuture closed) -> {
        // Đây là thông báo lifecycle; không suy ra lý do đóng
        // chỉ từ closed.isSuccess().
        onDisconnected(ch);
    });
});
~~~

`closeFuture` thường hoàn tất thành công khi Channel đã đóng, **kể cả khi lý do đóng là lỗi mạng**. Không sử dụng `closeFuture.cause()` như nguồn độc lập để biết lý do “peer reset”, “idle timeout” hay “server shutdown”. Muốn phân loại phải ghi sự kiện/lỗi từ các đường liên quan vào state/session.

### 7.2. Không để hai nhánh cùng schedule retry

Nếu cả connect-failure listener và `channelInactive` đều gọi `scheduleReconnect()`, một attempt lỗi có thể tạo hai lần retry. Nên có một coordinator hoặc cơ chế CAS trạng thái để mỗi disconnect/attempt chỉ dẫn đến **một** lịch reconnect hợp lệ.

## 8. Kịch bản 3: listener cho writeAndFlush và lỗi khi client đọc chậm

Một handler xử lý request nên gửi phản hồi bất đồng bộ:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {
    ChannelFuture write = ctx.writeAndFlush("PONG\n");

    write.addListener((ChannelFuture completed) -> {
        if (completed.isSuccess()) {
            writesSucceeded.increment();
            return;
        }

        if (completed.isCancelled()) {
            writesCancelled.increment();
        } else {
            writesFailed.increment();
            recordWriteFailure(completed.cause());
        }

        completed.channel().close();
    });
}
~~~

Các counter và hàm ghi lỗi minh họa phải được khai báo trong ứng dụng; listener cần nhẹ và thread-safe.

### 8.1. Write success không đồng nghĩa peer nhận và xử lý

Giả sử server ghi một response và Future báo success. Điều đó không chứng minh client đã:

- Đọc hết byte trên TCP socket;
- Parse đúng frame/codec;
- Xác minh chữ ký/tính toàn vẹn ở tầng ứng dụng;
- Ghi thông tin vào database;
- Gửi ACK nghiệp vụ.

Nếu protocol yêu cầu xác nhận, hãy lưu request ID, theo dõi deadline và chỉ đánh dấu “đã xử lý” khi nhận đúng ACK. Retry có thể gây gửi trùng nếu client đã xử lý nhưng ACK bị mất; cần idempotency key hoặc xử lý duplicate.

### 8.2. Write failure phải đi cùng chính sách backpressure

Lỗi write có thể xảy ra khi Channel đóng hoặc transport gặp sự cố. Nhưng **không chờ tới write failure mới xem xét quá tải**: dữ liệu có thể tích tụ trong outbound buffer khi client đọc chậm, trước khi future thất bại.

`Channel.isWritable()` và `channelWritabilityChanged(...)` cho tín hiệu về watermarks; ứng dụng còn phải có giới hạn queue riêng:

~~~java
if (!ctx.channel().isWritable()) {
    // Không tạo response/ByteBuf vô hạn.
    rejectOrDeferWithBoundedQueue(ctx.channel(), request);
    return;
}

ctx.writeAndFlush(encodeResponse(request))
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

`rejectOrDeferWithBoundedQueue` và `encodeResponse` là phần ứng dụng định nghĩa. Nếu nguồn dữ liệu bị tạm dừng đọc bằng `setAutoRead(false)`, phải thiết kế điều kiện bật đọc lại; không áp dụng vô điều kiện vì có giao thức sẽ bế tắc khi ngừng đọc.

## 9. ByteBuf và ownership trong nhánh thành công/thất bại

Future theo dõi kết quả ghi **không xóa bỏ trách nhiệm quản lý `ByteBuf`**.

Ví dụ **sai**:

~~~java
ByteBuf buf = ctx.alloc().buffer();
buf.writeBytes(payload);

ctx.writeAndFlush(buf);
buf.release(); // Có thể làm Netty dùng bộ nhớ đã release.
~~~

Khi bàn giao `ByteBuf` cho `writeAndFlush`, thông thường Netty/outbound pipeline sở hữu việc xử lý và giải phóng buffer khi không còn dùng. **Không release ngay sau khi API trả Future**.

Ví dụ cơ bản:

~~~java
ByteBuf buf = ctx.alloc().buffer(payload.length);
buf.writeBytes(payload);

ChannelFuture write = ctx.writeAndFlush(buf);
write.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Không gọi buf.release() sau khi đã bàn giao.
~~~

Nếu một outbound handler **chủ động loại bỏ message**, nó phải xử lý ownership riêng:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {

    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound quota exceeded")
        );
        return;
    }

    ctx.write(msg, promise); // Đã chuyển giao, không release lần nữa.
}
~~~

`shouldReject` là hàm ứng dụng; `ReferenceCountUtil` thuộc `io.netty.util`. Đoạn trên đặc biệt minh họa phối hợp **drop + release + promise failure**, tránh tương lai bị treo hoặc leak. Một encoder tùy biến dùng `MessageToMessageEncoder`/`MessageToByteEncoder` có hợp đồng release riêng của lớp cơ sở; đọc kỹ trước khi release input.

### 9.1. Callback muốn đọc dữ liệu sau write?

Nếu listener cần dùng payload sau khi giao cho Netty, đừng giữ reference không còn quyền sở hữu. Giữ **một reference riêng** hoặc một immutable copy:

~~~java
ByteBuf original = ctx.alloc().buffer(payload.length);
original.writeBytes(payload);

ByteBuf retained = original.retainedDuplicate();
ChannelFuture future = ctx.writeAndFlush(original);

future.addListener((ChannelFuture completed) -> {
    try {
        recordBytes(completed.isSuccess(), retained.readableBytes());
    } finally {
        retained.release();
    }
});
~~~

`retainedDuplicate()` tăng reference count nhưng chia sẻ vùng nhớ nền; nó **không** copy dữ liệu độc lập. Với telemetry chỉ cần kích thước, có thể ghi số byte vào một biến kiểu `int` **trước khi write**, tránh việc giữ `ByteBuf` lâu không cần thiết.

### 9.2. Offload công việc bất đồng bộ

Nếu input đến qua `SimpleChannelInboundHandler<ByteBuf>` và callback cần xử lý sau, handler mặc định thường tự release inbound message sau `channelRead0`. Để dùng ở thread khác phải copy payload hoặc retain đúng cách trước khi callback kết thúc.

Promise kết thúc failure/cancel không tự động giải phóng mọi ByteBuf trong **queue riêng của ứng dụng**. Bên tạo queue cần tự giải phóng các message mà mình còn sở hữu khi timeout, hủy hoặc channel đóng.

## 10. Tạo Promise cho một tác vụ nghiệp vụ bất đồng bộ

Không phải mọi operation đều có `ChannelFuture`. Giả sử service nhận message TCP rồi phải gọi một API **blocking** từ pool riêng. Có thể tạo một `Promise<String>` để biểu diễn kết quả nghiệp vụ, tách khỏi future của thao tác gửi response.

Mẫu ý tưởng (Java 11+, Netty 4.1.x):

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.concurrent.Promise;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncBusinessBridge {
    private final ExecutorService workers;

    public AsyncBusinessBridge(ExecutorService workers) {
        this.workers = workers;
    }

    public void handle(ChannelHandlerContext ctx, String request) {
        // Promise dùng executor của handler: listener sẽ được
        // Netty thông báo thông qua executor đó.
        Promise<String> result = ctx.executor().newPromise();
        Channel channel = ctx.channel();

        result.addListener(done -> {
            if (!channel.isActive()) {
                return; // Bỏ kết quả cho kết nối đã đóng.
            }

            if (done.isSuccess()) {
                String reply = result.getNow();
                channel.writeAndFlush(reply + "\n");
            } else if (done.isCancelled()) {
                channel.close();
            } else {
                // Không hiển thị exception nội bộ cho client.
                recordFailure(done.cause());
                channel.writeAndFlush("ERROR\n");
            }
        });

        try {
            workers.execute(() -> {
                try {
                    // Có thể blocking, nhưng đang chạy trong worker pool.
                    String reply = performBlockingLookup(request);
                    result.trySuccess(reply);
                } catch (Throwable failure) {
                    result.tryFailure(failure);
                }
            });
        } catch (RejectedExecutionException overloaded) {
            result.tryFailure(overloaded);
        }
    }

    private String performBlockingLookup(String request) {
        // Giả lập API blocking; thay bằng client/DB thực tế.
        return request.toUpperCase();
    }

    private void recordFailure(Throwable failure) {
        // Metrics/log có kiểm soát, không block EventLoop.
    }
}
~~~

**Giải thích:**

- `workers` là executor nghiệp vụ, **không phải** nhóm I/O EventLoop; trong production dùng pool có queue giới hạn, timeout và cách shutdown rõ.
- Input là `String` bất biến đã decode. Nếu dùng `ByteBuf` phải xử lý ownership trước khi offload.
- `Promise` tạo qua `ctx.executor().newPromise()` nên gắn với executor được sử dụng cho handler. Listener xử lý state/ghi output phải tuân thủ nguyên tắc owner executor của ứng dụng.
- `trySuccess/tryFailure` chỉ cho phép một completion thắng; khi timeout khác chạy song song, nhánh đến sau phải chấp nhận việc try trả `false`.
- Ví dụ bắt `Throwable` nhằm bảo đảm worker không bỏ sót completion, nhưng trong production cần phân loại lỗi nghiêm trọng JVM, tránh “nuốt” lỗi hệ thống và quản lý chính sách shutdown thích hợp.
- `channel.isActive()` là một guard; nếu cùng Channel còn nhiều session nghiệp vụ, phải kiểm tra thêm **session/request identity** để không gửi response cho session đã bị thay thế.
- Completion business và completion write **là hai future khác nhau**. Nếu cần đảm bảo write đã hoàn tất, tiếp tục gắn listener lên `channel.writeAndFlush(...)`.

### 10.1. Khi nào không cần tự tạo Promise?

Nếu API bạn dùng đã trả về một Future có listener, thường nên gắn listener trực tiếp thay vì bọc lại chỉ để bọc. Promise tùy biến hữu ích khi **bạn chịu trách nhiệm hoàn thành** một tác vụ do chính ứng dụng tạo ra hoặc cần phối hợp nhiều nguồn kết quả.

Không lạm dụng Promise để biến mỗi lời gọi đồng bộ nhỏ trong EventLoop thành một đối tượng Future: tăng độ phức tạp mà không mang lại bất đồng bộ thực sự.

## 11. Timeout và cancellation: phải thiết kế riêng

Một thao tác async có thể chạy quá lâu. Netty Future không phải công tắc tự động hủy mọi việc phía dưới.

### 11.1. Timeout ở tầng nghiệp vụ

Có thể tạo Promise gắn với deadline:

~~~java
Promise<String> result = ctx.executor().newPromise();

ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> result.tryFailure(new TimeoutException("Request timed out")),
    2, TimeUnit.SECONDS
);

result.addListener(done -> {
    timeout.cancel(false);

    if (done.isSuccess()) {
        // Dùng result.getNow() mà không block.
    } else {
        // Chẩn đoán timeout/failure/cancel theo chính sách.
    }
});
~~~

`ScheduledFuture` và `TimeUnit` đến từ `java.util.concurrent`; `Promise` từ Netty. `TimeoutException` cũng là class của JDK. Chỉ hoàn tất Promise với timeout **không tự hủy** truy vấn DB/socket underlying, không tự release buffer trong queue, và không bảo đảm các tác vụ bên ngoài sẽ dừng.

Khi công việc thật sau đó trả về, `trySuccess` có thể trả `false` vì Promise đã timeout. Phải tự xử lý kết quả muộn và tài nguyên liên quan.

### 11.2. cancel() không phải rollback

`future.cancel(...)` có thể yêu cầu hủy một tác vụ khi loại Future cho phép, nhưng:

- Không bảo đảm byte đã ghi được rút khỏi kernel hoặc peer chưa nhận.
- Không bảo đảm một tác vụ blocking ở thư viện ngoài sẽ ngừng.
- Không tự đảo ngược side effect, ví dụ một lệnh đã ghi vào database.
- Không thay thế protocol ACK, idempotency key hoặc cancellation token của ứng dụng.

Với Channel I/O, nhiều operation có trạng thái không còn hủy được theo một thời điểm nhất định; hãy luôn kiểm tra kết quả cancel và trạng thái cuối cùng thay vì giả định.

### 11.3. Đừng retry khi chưa hiểu tính idempotent

Một write Future thất bại **không luôn chứng minh remote application chưa xử lý request**. Nếu tự retry lệnh chuyển tiền hay ghi đơn hàng mà không có idempotency key, có nguy cơ thao tác lặp. Chính sách retry cần phân biệt:

1. Kết nối chưa thiết lập được;
2. Chưa bắt đầu ghi;
3. Có thể đã gửi một phần hoặc toàn bộ frame;
4. Đã nhận ACK nghiệp vụ;
5. Trạng thái request không thể xác định.

## 12. TLS handshake và listener: TCP connect success chưa đủ

Khi dùng `SslHandler` trong pipeline, thành công của TCP connect Future chỉ chứng minh **TCP connection** đã được thiết lập. TLS handshake có Future riêng:

~~~java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);

if (ssl != null) {
    ssl.handshakeFuture().addListener(done -> {
        if (done.isSuccess()) {
            // TLS ready; tiếp tục xác thực cấp ứng dụng.
            onTlsReady(ctx.channel());
        } else {
            recordTlsFailure(done.cause());
            ctx.close();
        }
    });
}
~~~

`onTlsReady` và `recordTlsFailure` là hàm minh họa. Đăng ký listener khi `SslHandler` đã được thêm đúng vào pipeline; một số giao thức có mốc handshake khác nhau khi client/server hoặc StartTLS. Không được gửi thông tin nhạy cảm chỉ dựa trên `channelActive` hay TCP connect success.

TLS handshake failure có thể được Netty phát qua `SslHandshakeCompletionEvent` trong `userEventTriggered` và qua `handshakeFuture()`. Các tín hiệu có thể liên hệ cùng một lỗi; đừng đếm chúng thành hai phiên thất bại nếu chỉ có một handshake.

## 13. Ví dụ TCP server: theo dõi write failure theo từng Channel

Ví dụ Netty 4.1.x và Java 11+ sau đây có pipeline theo dòng UTF-8. Mỗi client gửi một dòng, server phản hồi. Khi ghi thất bại, listener ghi metric rồi đóng **child Channel lỗi**, không dừng parent listener.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class FutureAwareEchoServer {
    private static final int PORT = 9000;

    private static final LongAdder WRITES_OK = new LongAdder();
    private static final LongAdder WRITES_FAILED = new LongAdder();
    private static final LongAdder CONNECTIONS_CLOSED = new LongAdder();

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.closeFuture().addListener(
                            (ChannelFuture f) -> CONNECTIONS_CLOSED.increment()
                        );

                        child.pipeline()
                            .addLast(new LineBasedFrameDecoder(4096))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {

                                    ChannelFuture write =
                                        ctx.writeAndFlush(
                                            "echo: " + line + "\n"
                                        );

                                    write.addListener((ChannelFuture done) -> {
                                        if (done.isSuccess()) {
                                            WRITES_OK.increment();
                                            return;
                                        }

                                        WRITES_FAILED.increment();

                                        if (!done.isCancelled()) {
                                            Throwable cause = done.cause();
                                            // Production: log/metric nguyên nhân
                                            // có kiểm soát, không log payload.
                                            if (cause != null) {
                                                recordFailureType(cause);
                                            }
                                        }

                                        done.channel().close();
                                    });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Lỗi của một child không cần đóng listener.
                                    recordFailureType(cause);
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bind = bootstrap.bind("127.0.0.1", PORT);

            // main thread có thể dùng sync() để quản lý startup.
            Channel listening = bind.sync().channel();

            System.out.println("Listening at " + listening.localAddress());
            listening.closeFuture().sync();

        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Chỉ in từ thread quản lý sau khi dừng loops.
            System.out.println(
                "writeOk=" + WRITES_OK.sum()
                + ", writeFailed=" + WRITES_FAILED.sum()
                + ", connectionsClosed=" + CONNECTIONS_CLOSED.sum()
            );
        }
    }

    private static void recordFailureType(Throwable cause) {
        // Ví dụ demo: cập nhật metrics nhóm theo class exception.
        // Không ghi log đồng bộ hoặc stack trace lớn trên EventLoop.
    }
}
~~~

### 13.1. Luồng xử lý trong ví dụ

1. `ServerBootstrap.bind(...)` tạo Future cho listener; `sync()` chỉ được gọi từ main thread.
2. Mỗi accepted child có pipeline riêng và một listener gắn với `child.closeFuture()`.
3. `LineBasedFrameDecoder` giới hạn frame 4096 byte để TCP fragmentation không bị nhầm với ranh giới message.
4. Handler nhận String và gọi `writeAndFlush`, không chờ `sync()`.
5. Listener của write Future phân biệt success và failure/cancel, cập nhật metric và đóng child lỗi.
6. Lỗi ở child được phân loại qua `exceptionCaught` hoặc listener phù hợp; **không** mặc định đóng toàn server.
7. Khi child đóng, closeFuture listener ghi nhận số kết nối đã đóng. Không suy ra nguyên nhân đóng chỉ từ Future này.

### 13.2. Quan hệ với pipeline và ChannelPromise

Trong ví dụ, business handler gọi `ctx.writeAndFlush(...)`. Vì outbound đi về head bắt đầu **trước context hiện tại**, `StringEncoder` phải được thêm **trước business handler** trong pipeline. Nếu một custom outbound handler từ chối String/`ByteBuf` mà không forward/fail Promise, listener của write Future có thể không bao giờ được thông báo.

### 13.3. Các phần cần bổ sung cho production

- Theo dõi child channels để drain/close trong graceful shutdown; đóng listener không tự bảo đảm các child đã hoàn tất response.
- Giới hạn kết nối, authentication/TLS, idle timeout, `ByteBuf` ownership và quota bộ nhớ.
- Kiểm tra `channel.isWritable()`, queue length, high/low watermarks để phát hiện client đọc chậm.
- Sử dụng metrics/logging phi blocking, tránh độ trễ từ listener.
- Với protocol cần ACK nghiệp vụ, theo dõi request ID và timeout riêng.
- Dùng integration test thực với connect, frame sai, client đóng giữa chừng, slow-reader và TLS failure.

## 14. Kiểm thử listener và cause() bằng EmbeddedChannel

`EmbeddedChannel` giúp mô phỏng pipeline Netty không cần mở socket. Nó rất phù hợp để xác minh một custom outbound handler **thành công, từ chối message, hoàn tất Promise và giải phóng ByteBuf**.

### 14.1. Test thành công

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

final class FutureSuccessTest {
    @Test
    void successfulWriteNotifiesListener() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notifications = new AtomicInteger();

        try {
            ChannelFuture write = channel.writeAndFlush("hello");

            write.addListener((ChannelFuture done) -> {
                if (done.isSuccess()) {
                    notifications.incrementAndGet();
                }
            });

            channel.runPendingTasks();

            assertTrue(write.isDone());
            assertTrue(write.isSuccess());
            assertEquals(1, notifications.get());
            assertEquals("hello", channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` giữ message outbound trong hàng đợi test. Việc Future thành công ở đây chỉ xác minh **đường xử lý giả lập**, không chứng minh bytes đã qua kernel TCP hoặc peer nhận chúng.

### 14.2. Test thất bại và kiểm tra cause

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

final class FutureFailureTest {
    @Test
    void failedWriteNotifiesCauseAndReleasesBuffer() {
        IllegalStateException expected =
            new IllegalStateException("quota exceeded");

        ChannelOutboundHandlerAdapter reject =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg,
                        ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(expected);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(reject);
        AtomicReference<Throwable> observed = new AtomicReference<>();

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});

        try {
            ChannelFuture write = channel.writeAndFlush(input);

            write.addListener((ChannelFuture done) -> {
                if (!done.isSuccess() && !done.isCancelled()) {
                    observed.set(done.cause());
                }
            });

            channel.runPendingTasks();

            assertTrue(write.isDone());
            assertFalse(write.isSuccess());
            assertFalse(write.isCancelled());
            assertSame(expected, observed.get());
            assertEquals(0, input.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này cố tình **không forward** message; handler tự release buffer và `promise.tryFailure(expected)`. Bên gọi quan sát đúng **cùng một exception object** trong `cause()`. Nếu bỏ `promise.tryFailure`, listener có thể không thấy completion; nếu bỏ release, `ByteBuf` bị leak trên đường reject.

### 14.3. Những thứ EmbeddedChannel không chứng minh

`EmbeddedChannel` không thay thế integration test cho:

- TCP connect/bind với socket thật;
- DNS, routing, kernel send buffer;
- Socket reset và peer disconnect;
- TLS handshake end-to-end;
- Slow-reader, reconnect storm và backpressure thực tế;
- Thread scheduling của nhiều EventLoop ở production.

Nên dùng test giả lập để kiểm tra **logic callback**, còn integration test với loopback để kiểm tra kết nối thực và timeout/retry.

## 15. Observability: biết thao tác nào thất bại, không chỉ biết có lỗi

Một dịch vụ Netty production cần nhận diện những Future thất bại theo **operation và nhóm cause**, thay vì chỉ đếm tổng error.

| Metric / log field | Giá trị sử dụng |
|---|---|
| `operation=bind/connect/write/close/tls-handshake` | Phân biệt tầng khởi tạo, I/O, bảo mật |
| `outcome=success/failure/cancelled` | Tránh gộp hủy thành lỗi mạng |
| `exceptionClass` hoặc nhóm lỗi | Theo dõi timeout, refused, closed, protocol error |
| Transport (`nio/epoll/kqueue`) | Tìm vấn đề theo môi trường chạy |
| Độ trễ Future completion | Phát hiện connect/write chậm hoặc queue backlog |
| `Channel.isWritable()` / pending bytes | Quan sát outbound backpressure |
| TCP connections / reconnect attempts | Phát hiện retry storm hoặc kết nối rớt |
| TLS handshake failures | Phân biệt TCP success với bảo mật thất bại |

Không dùng `ChannelId`, request ID hoặc IP của từng client làm label cho mọi metric series: cardinality có thể tăng rất lớn. Dùng các định danh đó trong log có kiểm soát khi cần truy vết, và không log token, payload bí mật hoặc nguyên văn thông tin xác thực.

### 15.1. Tránh duplicate metrics

Một lỗi ghi có thể xuất hiện ở write Future listener và được xử lý tiếp trong `exceptionCaught`. Khi metric cần thống kê “một request thất bại đúng một lần”, hãy gắn request/operation state hoặc idempotent completion guard thay vì tăng cùng một bộ đếm ở mọi callback mà không kiểm soát.

### 15.2. Lưu lại root cause chain

Trong log nội bộ, ghi tên exception và các cause liên quan. Chẳng hạn `DecoderException` có thể bọc một lỗi parse cụ thể; `SSLException` có thể bọc lỗi chứng thư. Khi chuyển sang client, chuẩn hóa mã lỗi ở tầng protocol thay vì in stack trace cho người dùng.

## 16. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “`writeAndFlush` trả về nghĩa là gửi thành công.” | Phải quan sát `ChannelFuture`; thành công không có nghĩa ACK nghiệp vụ. |
| “`isDone() == true` nghĩa là success.” | Done bao gồm thành công, lỗi và hủy. |
| “`cause()` lúc nào cũng có exception.” | Dùng trong nhánh failure; success/pending không có failure cause. |
| “Future đã xong thì addListener không chạy.” | Listener đăng ký muộn vẫn được thông báo theo executor. |
| “Listener luôn chạy ở thread gọi addListener.” | Thực thi phụ thuộc executor/Netty; không giả định thread tùy tiện. |
| “Callback là chỗ thuận tiện để chờ JDBC.” | Blocking trong callback/EventLoop có thể làm chậm nhiều Channel. |
| “`closeFuture` nói lý do socket đóng.” | Chủ yếu là tín hiệu đóng, cần ghi lỗi/close reason từ nơi khác. |
| “TCP connect success = TLS handshake success.” | TLS có Future/sự kiện riêng. |
| “`cancel()` thu hồi request đã gửi.” | Không bảo đảm đảo ngược side effect hoặc bytes đã gửi. |
| “Promise có thể setSuccess nhiều lần.” | Một terminal outcome; dùng `trySuccess/tryFailure` và kiểm tra khi có race. |
| “Future failure sẽ tự giải phóng mọi queue và ByteBuf.” | Ứng dụng phải quản lý tài nguyên thuộc quyền sở hữu riêng. |
| “`sync()` chỉ chờ một chút, gọi trong handler không sao.” | Có thể deadlock hoặc bị Netty phát hiện và từ chối. |
| “Mỗi failure cứ retry ngay.” | Cần phân loại lỗi, backoff và xét tính idempotent. |

## 17. Bài tập vận dụng

### Bài tập 1 — Trạng thái và cause

Một `ChannelFuture` lần lượt ở các trạng thái pending, success, cancelled và failed. Hãy điền giá trị kỳ vọng của `isDone`, `isSuccess`, `isCancelled` và xác định khi nào được sử dụng `cause()` để chẩn đoán. Giải thích tại sao chỉ kiểm tra `isDone()` là sai.

### Bài tập 2 — Sửa handler chặn EventLoop

Đoạn code:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    ctx.writeAndFlush(process(request)).sync();
}
~~~

Hãy tìm ít nhất hai vấn đề (ví dụ `process` blocking và `sync` trong callback). Viết cách thay bằng xử lý ngắn, listener bất đồng bộ, hoặc offload qua executor có queue giới hạn.

### Bài tập 3 — Kết nối thất bại và reconnect

Client kết nối tới máy chủ đang tắt cổng TCP. Thiết kế logic với `ChannelFutureListener`: ghi lỗi, phân biệt cancellation, đóng Channel attempt cũ, hẹn retry có exponential backoff/jitter và ngừng retry lúc shutdown. Giải thích cách tránh schedule hai lần từ connect failure và `channelInactive`.

### Bài tập 4 — Phân biệt hai tầng completion

Một service gửi request tạo đơn hàng và `writeFuture.isSuccess() == true`. Sau đó mất kết nối trước khi client nhận ACK nghiệp vụ. Hãy giải thích vì sao không được kết luận đơn hàng chưa được xử lý; đề xuất correlation ID, idempotency key, retry và timeout.

### Bài tập 5 — Custom outbound handler

Viết `ChannelOutboundHandlerAdapter` từ chối message vượt quota. Handler phải:

1. Kiểm tra điều kiện quota.
2. Release `ByteBuf` nếu tự drop.
3. `promise.tryFailure(...)` ở nhánh reject.
4. `ctx.write(msg, promise)` ở nhánh hợp lệ.
5. Không tự `setSuccess` sớm và không release message đã forward.

Dùng `EmbeddedChannel` để xác nhận listener thấy đúng cause và buffer không leak.

### Bài tập 6 — Promise và timeout race

Hai task cùng muốn hoàn tất một `Promise<String>`: worker pool trả success và timer báo timeout. Hãy chứng minh chỉ một trong hai `trySuccess/tryFailure` có thể thắng; thiết kế cleanup cho kết quả tới muộn và hủy timer khi đã có kết quả.

### Bài tập 7 — TLS handshake

Một TCP client connect thành công nhưng chứng thư server không hợp lệ. Hãy mô tả trạng thái `connectFuture`, `SslHandler.handshakeFuture()`, `channelActive` và cách tránh xử lý message nghiệp vụ trước handshake thành công.

### Bài tập 8 — Bảng lỗi vận hành

Với `BindException`, `ConnectException`, `ClosedChannelException`, `DecoderException` và `SSLException`, chỉ ra operation/layer nơi cần quan sát, dấu hiệu nên thu, lỗi nào có thể retry và lỗi nào phải fail fast. Không trả lời “mọi IOException đều retry được” nếu chưa xét giao thức và side effect.

## 18. Checklist áp dụng vào Netty thực tế

- [ ] Phân biệt Future dùng quan sát và Promise dùng hoàn tất.
- [ ] Với `bind/connect/write/close`, lưu Future và gắn listener khi cần.
- [ ] Kiểm tra `isSuccess`, `isCancelled` và `cause` theo thứ tự hợp lý.
- [ ] Không dùng `isDone` làm điều kiện kết nối thành công.
- [ ] Không blocking `sync/await/get` trong I/O EventLoop hoặc callback phụ thuộc nó.
- [ ] Listener ngắn; công việc nặng/đồng bộ đưa sang executor có giới hạn.
- [ ] Xử lý connect failure khác với closeFuture của Channel đã kết nối.
- [ ] Không suy từ TCP connect success rằng TLS hoặc auth đã hoàn tất.
- [ ] Không tự hoàn tất `ChannelPromise` khi thao tác đang được Netty xử lý.
- [ ] Custom outbound handler phải forward hoặc fail Promise và release message khi drop.
- [ ] Không release `ByteBuf` đã bàn giao cho `writeAndFlush`.
- [ ] Có timeout/cancellation policy, xử lý kết quả muộn và tránh retry không idempotent.
- [ ] Có backpressure, watermarks, giới hạn queue, metrics theo operation/cause.
- [ ] Kiểm thử cả Future success và failure bằng `EmbeddedChannel`, kiểm thử socket/TLS thật bằng integration test.

**Kết luận:** Listener và callback biến Netty Future thành cơ chế quan sát kết quả I/O **không chặn luồng**. `ChannelFuture` cho biết thao tác đã thành công, thất bại hay bị hủy; `cause()` giúp chẩn đoán lỗi thực sự, trong khi `ChannelPromise`/`Promise` chỉ nên được hoàn tất bởi thành phần có trách nhiệm với thao tác. Thiết kế đúng còn đòi hỏi callback ngắn trên `EventLoop`, quản lý `ByteBuf` và queue đúng ownership, phân biệt TCP/TLS/business readiness và thử đủ đường lỗi trước khi triển khai.
