# Xây dựng request–response có mã tương quan và timeout

Trong một kết nối Netty, client có thể gửi nhiều request mà không cần đợi response của request trước. Cách làm này tận dụng I/O bất đồng bộ và cho phép nhiều thao tác cùng tiến triển trên một `Channel`. Đổi lại, response có thể đến không đúng thứ tự gửi. Client cần một mã tương quan để biết response nào thuộc về request nào, cùng một cơ chế timeout để giải phóng thao tác không nhận được phản hồi.

Bài thực hành này xây dựng một giao thức request–response nhỏ trên TCP. Mỗi thông điệp mang `requestId`; client lưu các request đang chờ trong một bảng `pending`; response, lỗi ghi, timeout hoặc channel đóng sẽ kết thúc đúng `CompletableFuture` tương ứng. Các ví dụ dùng API Netty 4.1 và Java 17; có thể điều chỉnh cú pháp nhỏ nếu dự án dùng phiên bản Java khác.

## 1. Mục tiêu và tình huống cần giải quyết

Giả sử client gửi ba lệnh trên cùng một kết nối:

```text
Client                         Server
  |--- request #101: A ---------->|
  |--- request #102: B ---------->|
  |--- request #103: C ---------->|
  |<-- response #102: result B ---|
  |<-- response #103: result C ---|
  |<-- response #101: result A ---|
```

Thứ tự response phụ thuộc vào thời gian xử lý, hàng đợi công việc và tải của server. Nếu client chỉ ghép response theo thứ tự nhận, kết quả B có thể bị trả nhầm cho lời gọi A. Chờ từng response trước khi gửi request kế tiếp tránh được vấn đề ghép cặp nhưng làm giảm khả năng xử lý đồng thời.

Mỗi request vì vậy cần một định danh duy nhất trong phạm vi kết nối. Server phải sao chép định danh đó vào response tương ứng. Client tra định danh trong bảng các thao tác đang chờ để hoàn thành đúng future.

Sau bài này, bạn có thể:

- Thiết kế thông điệp request, response và error có `requestId`.
- Tách khung TCP khỏi thông điệp ứng dụng bằng length-prefix và codec.
- Quản lý bảng request đang chờ theo từng channel.
- Đặt timeout trên `EventLoop`, xử lý response đến muộn và lỗi đóng kết nối.
- Kiểm thử response đảo thứ tự và timeout bằng `EmbeddedChannel`.

## 2. Thiết kế giao thức tối thiểu

TCP là luồng byte, không bảo toàn ranh giới giữa các lần `write`. Một lần đọc có thể nhận một phần thông điệp, nhiều thông điệp hoặc dữ liệu ghép từ nhiều lần ghi. Vì vậy, trước khi giải mã thông điệp ứng dụng, ta cần xác định ranh giới frame.

Trong ví dụ, mỗi frame có cấu trúc:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| `length` | 4 byte | Độ dài phần payload phía sau, theo byte |
| `type` | 1 byte | `1` = request, `2` = response, `3` = error |
| `requestId` | 8 byte | Mã tương quan dạng số nguyên 64 bit |
| `body` | Còn lại | Nội dung UTF-8 của thông điệp |

Độ dài payload tối thiểu là 9 byte. Ví dụ này dùng `long` dương tăng dần cho `requestId`; định danh chỉ cần duy nhất trong phạm vi một kết nối client. Nếu cần ghép request qua nhiều kết nối, nhiều tiến trình hoặc lưu dấu vết xuyên dịch vụ, hãy dùng định danh rộng hơn như UUID hoặc kết hợp connection ID với sequence number.

Ba loại thông điệp có cùng cấu trúc. Server nhận `REQUEST` và trả `RESPONSE` hoặc `ERROR` với đúng `requestId` đã nhận. Mã tương quan không phải mã xác thực, không phải khóa idempotency và cũng không thay thế kiểm tra quyền truy cập.

### Mô hình trao đổi

```mermaid
sequenceDiagram
    participant App as Ứng dụng client
    participant Client as ClientRequestHandler
    participant Server as Server handler
    App->>Client: request(body, timeout)
    Client->>Client: cấp requestId, đăng ký pending
    Client->>Server: REQUEST(requestId, body)
    Server->>Server: xử lý request
    Server-->>Client: RESPONSE hoặc ERROR cùng requestId
    Client->>Client: tìm pending, hủy timer
    Client-->>App: hoàn thành CompletableFuture
```

## 3. Định nghĩa thông điệp và codec

Đối tượng thông điệp giữ dữ liệu đã giải mã ở dạng Java. Nó không giữ `ByteBuf`, vì vậy handler có thể đọc các trường mà không phải quản lý reference count của buffer.

Các đoạn mã Java trong bài dùng những import nền sau; test dùng JUnit 5:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.*;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.*;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
```

```java
enum MessageType {
    REQUEST(1), RESPONSE(2), ERROR(3);

    private final int code;

    MessageType(int code) {
        this.code = code;
    }

    int code() {
        return code;
    }

    static MessageType fromCode(int code) {
        for (MessageType type : values()) {
            if (type.code == code) {
                return type;
            }
        }
        throw new CorruptedFrameException("Unknown message type: " + code);
    }
}

final class WireMessage {
    private final MessageType type;
    private final long requestId;
    private final String body;

    private WireMessage(MessageType type, long requestId, String body) {
        this.type = Objects.requireNonNull(type, "type");
        if (requestId <= 0) {
            throw new IllegalArgumentException("requestId must be positive");
        }
        this.requestId = requestId;
        this.body = Objects.requireNonNull(body, "body");
    }

    static WireMessage request(long id, String body) {
        return new WireMessage(MessageType.REQUEST, id, body);
    }

    static WireMessage response(long id, String body) {
        return new WireMessage(MessageType.RESPONSE, id, body);
    }

    static WireMessage error(long id, String body) {
        return new WireMessage(MessageType.ERROR, id, body);
    }

    static WireMessage decoded(MessageType type, long id, String body) {
        return new WireMessage(type, id, body);
    }

    MessageType type() { return type; }
    long requestId() { return requestId; }
    String body() { return body; }
}
```

Decoder nhận một frame đã đầy đủ từ `LengthFieldBasedFrameDecoder`. Nếu frame không có đủ byte cho `type` và `requestId`, nó bị xem là dữ liệu sai định dạng. Encoder ghi phần payload; `LengthFieldPrepender` thêm độ dài frame ở phía trước.

```java
final class WireMessageDecoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 9) {
            throw new CorruptedFrameException("Frame is shorter than its header");
        }

        int typeCode = in.readUnsignedByte();
        long requestId = in.readLong();
        String body = in.readCharSequence(
                in.readableBytes(), StandardCharsets.UTF_8).toString();

        out.add(WireMessage.decoded(
                MessageType.fromCode(typeCode), requestId, body));
    }
}

final class WireMessageEncoder extends MessageToByteEncoder<WireMessage> {
    @Override
    protected void encode(ChannelHandlerContext ctx, WireMessage message, ByteBuf out) {
        out.writeByte(message.type().code());
        out.writeLong(message.requestId());
        out.writeCharSequence(message.body(), StandardCharsets.UTF_8);
    }
}
```

Cấu hình pipeline cho client hoặc server:

```java
static final int MAX_FRAME_LENGTH = 1_048_576; // 1 MiB, tính cả length field

static void addWireCodec(ChannelPipeline pipeline) {
    pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(MAX_FRAME_LENGTH, 0, 4, 0, 4));
    pipeline.addLast("frameEncoder", new LengthFieldPrepender(4));
    pipeline.addLast("messageDecoder", new WireMessageDecoder());
    pipeline.addLast("messageEncoder", new WireMessageEncoder());
}
```

Inbound event đi từ đầu pipeline đến cuối: frame decoder tách frame, message decoder tạo `WireMessage`, rồi handler ứng dụng xử lý. Outbound write đi theo chiều ngược lại: message encoder mã hóa payload trước, frame encoder thêm length-prefix sau. Giới hạn frame phải phù hợp với giao thức và tài nguyên thực tế; không nên tăng giới hạn tùy tiện vì peer có thể gửi frame rất lớn.

## 4. Client quản lý request đang chờ

Mỗi `ClientRequestHandler` được tạo riêng cho một channel. Bảng `pending` là `HashMap` vì mọi thao tác đọc, ghi và xóa bảng đều được thực hiện trên `EventLoop` của channel đó. Phương thức `request` có thể được gọi từ thread ứng dụng; nó chuyển phần đăng ký và gửi request vào EventLoop để tránh truy cập bảng đồng thời.

Một mục pending giữ future và timer. Khi nhận response, handler xóa mục khỏi bảng trước khi hoàn thành future. Khi timeout, handler cũng xóa mục trước khi báo lỗi. Nhờ vậy, response và timeout cạnh tranh sẽ có một kết quả duy nhất: sự kiện nào xử lý trước trên EventLoop sẽ thắng.

```java
final class ClientRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    private final Map<Long, PendingRequest> pending = new HashMap<>();
    private volatile ChannelHandlerContext ctx;
    private long nextRequestId = 1L;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        this.ctx = null;
    }

    public CompletableFuture<String> request(String body, Duration timeout) {
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(timeout, "timeout");

        CompletableFuture<String> result = new CompletableFuture<>();
        if (timeout.isZero() || timeout.isNegative()) {
            result.completeExceptionally(
                    new IllegalArgumentException("timeout must be positive"));
            return result;
        }

        final long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException tooLarge) {
            result.completeExceptionally(tooLarge);
            return result;
        }

        ChannelHandlerContext current = ctx;
        if (current == null) {
            result.completeExceptionally(
                    new IllegalStateException("handler is not installed"));
            return result;
        }

        try {
            current.executor().execute(() -> {
                if (result.isCancelled()) {
                    return;
                }
                if (ctx != current || !current.channel().isActive()) {
                    result.completeExceptionally(new ClosedChannelException());
                    return;
                }
                if (nextRequestId == Long.MAX_VALUE) {
                    result.completeExceptionally(
                            new IllegalStateException("requestId space exhausted"));
                    return;
                }

                long id = nextRequestId++;
                PendingRequest entry = new PendingRequest(result);
                pending.put(id, entry);

                entry.timeoutTask = current.executor().schedule(() -> {
                    PendingRequest expired = pending.remove(id);
                    if (expired != null) {
                        expired.fail(new TimeoutException(
                                "Request " + id + " timed out"));
                    }
                }, timeoutNanos, TimeUnit.NANOSECONDS);

                current.writeAndFlush(WireMessage.request(id, body))
                        .addListener((ChannelFutureListener) write -> {
                            if (!write.isSuccess()) {
                                PendingRequest failed = pending.remove(id);
                                if (failed != null) {
                                    failed.fail(write.cause());
                                }
                            }
                        });
            });
        } catch (RejectedExecutionException rejected) {
            result.completeExceptionally(rejected);
        }

        return result;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage message) {
        if (message.type() == MessageType.REQUEST) {
            throw new CorruptedFrameException("Client received a REQUEST message");
        }

        PendingRequest entry = pending.remove(message.requestId());
        if (entry == null) {
            // Response đến muộn, response trùng hoặc requestId không tồn tại.
            // Production nên ghi metric/log có giới hạn để theo dõi trường hợp này.
            return;
        }

        if (message.type() == MessageType.RESPONSE) {
            entry.complete(message.body());
        } else {
            entry.fail(new RemoteCallException(message.body()));
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    private void failAll(Throwable cause) {
        for (PendingRequest entry : pending.values()) {
            entry.fail(cause);
        }
        pending.clear();
    }

    private static final class PendingRequest {
        private final CompletableFuture<String> future;
        private ScheduledFuture<?> timeoutTask;

        private PendingRequest(CompletableFuture<String> future) {
            this.future = future;
        }

        private void complete(String value) {
            cancelTimeout();
            future.complete(value);
        }

        private void fail(Throwable cause) {
            cancelTimeout();
            future.completeExceptionally(cause);
        }

        private void cancelTimeout() {
            if (timeoutTask != null) {
                timeoutTask.cancel(false);
            }
        }
    }
}

final class RemoteCallException extends RuntimeException {
    RemoteCallException(String message) {
        super(message);
    }
}
```

Điểm quan trọng trong luồng `request`:

1. Tạo future và kiểm tra timeout trước khi xếp công việc vào EventLoop.
2. Trên EventLoop, kiểm tra channel còn hoạt động và cấp `requestId`.
3. Đưa entry vào `pending` trước khi gọi `writeAndFlush`. Nếu server phản hồi rất nhanh, entry đã tồn tại để nhận response.
4. Đặt timer trên chính executor của channel. Khi hết hạn, timer xóa entry rồi hoàn thành future bằng `TimeoutException`.
5. Nếu thao tác ghi thất bại, listener xóa entry, hủy timer và hoàn thành future bằng nguyên nhân ghi lỗi.

Không dùng `ConcurrentHashMap` để che giấu việc truy cập sai thread. Trong thiết kế này, `channelRead0`, timer, listener ghi và phần đăng ký request đều chạy trên cùng EventLoop. Nếu một phần code khác truy cập `pending` trực tiếp từ thread ứng dụng, giả định đó không còn đúng và cần thay đổi thiết kế.

`requestId` tăng dần trong phạm vi handler. Khi channel đóng, mọi future còn pending đều nhận `ClosedChannelException`; khi tạo kết nối mới, tạo handler mới và bảng pending mới. Không để request của kết nối cũ chờ vô thời hạn sau khi reconnect.

## 5. Server phải giữ nguyên mã tương quan

Server đọc `requestId` từ request và dùng chính giá trị đó khi tạo response. Ví dụ echo đồng bộ:

```java
final class EchoRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage request) {
        if (request.type() != MessageType.REQUEST) {
            throw new CorruptedFrameException("Server expected REQUEST");
        }

        String reply = "received: " + request.body();
        ctx.writeAndFlush(WireMessage.response(request.requestId(), reply));
    }
}
```

Trong server thực tế, xử lý nghiệp vụ có thể bất đồng bộ. Khi đó cần sao chép các trường cần dùng trước khi rời `channelRead0`, vì `SimpleChannelInboundHandler` tự giải phóng message sau khi callback kết thúc. Không giữ `ByteBuf` hoặc tham chiếu message để dùng trong callback bất đồng bộ nếu chưa chủ động quản lý reference count.

```java
interface BusinessService {
    CompletionStage<String> handle(String requestBody);
}

final class AsyncRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    private final BusinessService service;

    AsyncRequestHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage request) {
        if (request.type() != MessageType.REQUEST) {
            throw new CorruptedFrameException("Server expected REQUEST");
        }

        long requestId = request.requestId();
        String body = request.body();

        service.handle(body).whenComplete((reply, error) -> {
            Runnable writeResponse = () -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                WireMessage response = error == null
                        ? WireMessage.response(requestId, reply == null ? "" : reply)
                        : WireMessage.error(requestId, "REQUEST_FAILED");
                ctx.writeAndFlush(response);
            };

            try {
                // CompletionStage có thể hoàn tất trên một thread bất kỳ.
                // Đưa thao tác ghi trở lại EventLoop của channel.
                ctx.executor().execute(writeResponse);
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop đã dừng; channel không còn nơi an toàn để ghi response.
            }
        });
    }
}
```

Trong hệ thống thật, hãy ánh xạ lỗi nội bộ sang mã lỗi công khai ổn định; tránh gửi stack trace, câu SQL, đường dẫn nội bộ hoặc thông tin nhạy cảm về client. Nếu nghiệp vụ có thể chặn hoặc tiêu tốn nhiều CPU, chuyển nó sang executor phù hợp. Không gọi `Future.get()`, `CompletableFuture.join()`, truy vấn đồng bộ hoặc thao tác I/O chặn trên EventLoop.

## 6. Gọi client và hiểu timeout

Sau khi kết nối thành công và pipeline đã cài `ClientRequestHandler`, ứng dụng có thể gửi nhiều request mà không chờ từng future:

```java
ClientRequestHandler requests =
        channel.pipeline().get(ClientRequestHandler.class);

CompletableFuture<String> userFuture =
        requests.request("load-user:42", Duration.ofSeconds(2));
CompletableFuture<String> orderFuture =
        requests.request("load-orders:42", Duration.ofSeconds(5));

userFuture.whenCompleteAsync((value, error) -> {
    if (error != null) {
        // Xử lý lỗi ở executor ứng dụng.
        return;
    }
    System.out.println("user = " + value);
}, applicationExecutor);
```

Timeout trong ví dụ bắt đầu khi request được đăng ký trên EventLoop, ngay trước lúc gửi. Vì vậy, nó bao gồm thời gian chờ ghi, truyền mạng, xử lý phía server và nhận response. Đây là deadline phía client; timeout không tự động dừng công việc server đang thực hiện. Nếu server cần hủy công việc khi client bỏ cuộc, giao thức phải có thêm thông điệp `CANCEL` và server phải hỗ trợ hủy một cách an toàn.

Khi timeout xảy ra, entry bị xóa khỏi `pending`. Nếu response đến sau đó, handler không tìm thấy `requestId` và bỏ qua response. Trường hợp này nên được đo bằng metric hoặc log có giới hạn, vì tỷ lệ response muộn cao có thể chỉ ra timeout quá ngắn, server quá tải hoặc mạng không ổn định.

`CompletableFuture` được hoàn thành trên EventLoop trong các nhánh response, timeout và đóng channel. Callback không có hậu tố `Async` có thể chạy ngay trên thread hoàn thành future. Vì vậy, callback chỉ nên làm việc ngắn và không chặn; dùng `whenCompleteAsync`, `thenApplyAsync` hoặc executor ứng dụng cho công việc nặng.

Nếu ứng dụng cho phép gọi `future.cancel`, cần bổ sung đường hủy để xóa entry và timer trên EventLoop. Nếu không, entry vẫn tồn tại đến khi response hoặc timeout xảy ra. Việc hủy future phía client cũng không đồng nghĩa server đã dừng xử lý.

## 7. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy pipeline trong bộ nhớ, không cần mở socket thật. Ta kiểm tra hai thuộc tính cốt lõi: codec giữ nguyên `requestId`, và client ghép đúng response ngay cả khi server trả lời đảo thứ tự.

### Kiểm tra codec và ranh giới frame

```java
@Test
void codecPreservesRequestIdAndBody() {
    EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new WireMessageDecoder(),
            new WireMessageEncoder());

    WireMessage expected = WireMessage.request(71L, "hello netty");
    assertTrue(channel.writeOutbound(expected));

    ByteBuf frame = channel.readOutbound();
    assertTrue(channel.writeInbound(frame));
    WireMessage actual = channel.readInbound();

    assertEquals(expected.type(), actual.type());
    assertEquals(expected.requestId(), actual.requestId());
    assertEquals(expected.body(), actual.body());
    channel.finishAndReleaseAll();
}
```

### Kiểm tra response đến không theo thứ tự

```java
@Test
void responsesAreMatchedByRequestId() {
    ClientRequestHandler handler = new ClientRequestHandler();
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    CompletableFuture<String> first =
            handler.request("first", Duration.ofSeconds(5));
    CompletableFuture<String> second =
            handler.request("second", Duration.ofSeconds(5));

    channel.runPendingTasks();
    WireMessage firstRequest = channel.readOutbound();
    WireMessage secondRequest = channel.readOutbound();

    // Server trả lời request thứ hai trước request thứ nhất.
    channel.writeInbound(WireMessage.response(secondRequest.requestId(), "reply-2"));
    channel.writeInbound(WireMessage.response(firstRequest.requestId(), "reply-1"));

    assertEquals("reply-1", first.join());
    assertEquals("reply-2", second.join());
    channel.finishAndReleaseAll();
}
```

### Kiểm tra timeout và response đến muộn

```java
@Test
void timeoutFailsFutureAndLateResponseIsIgnored() {
    ClientRequestHandler handler = new ClientRequestHandler();
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    CompletableFuture<String> result =
            handler.request("slow operation", Duration.ofMillis(10));
    channel.runPendingTasks();
    WireMessage request = channel.readOutbound();

    channel.advanceTimeBy(11, TimeUnit.MILLISECONDS);
    channel.runScheduledPendingTasks();

    CompletionException failure =
            assertThrows(CompletionException.class, result::join);
    assertTrue(failure.getCause() instanceof TimeoutException);

    // Response này không còn pending entry nên không được hoàn thành lần nữa.
    channel.writeInbound(WireMessage.response(request.requestId(), "too late"));
    assertTrue(result.isCompletedExceptionally());
    channel.finishAndReleaseAll();
}
```

Khi chạy test, dùng đúng phiên bản Netty mà dự án đang khai báo; các API điều khiển thời gian của `EmbeddedChannel` có thể khác giữa các phiên bản cũ. Ngoài ba ca trên, nên bổ sung ca server trả `ERROR`, write thất bại, channel đóng khi còn nhiều pending request, frame thiếu header và frame vượt `MAX_FRAME_LENGTH`.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghép response theo thứ tự nhận | Trả nhầm kết quả khi response đảo thứ tự | Tra cứu bằng `requestId` |
| Đăng ký pending sau khi gửi | Response nhanh có thể đến trước khi entry tồn tại | Đưa entry vào map trước `writeAndFlush` |
| Không xóa entry khi timeout | Bảng pending tăng dần và giữ future không cần thiết | Xóa entry trong timer và hủy timer ở mọi nhánh kết thúc |
| Không xử lý `channelInactive` | Future treo đến timeout dù kết nối đã mất | Hoàn thành toàn bộ pending bằng lỗi đóng channel |
| Dùng một handler có state cho nhiều channel | Các request khác kết nối có thể va chạm hoặc dùng sai EventLoop | Tạo handler riêng cho từng channel; không đánh dấu `@Sharable` |
| Truy cập `HashMap` từ thread ứng dụng | Race condition và lỗi cấu trúc dữ liệu | Chuyển mọi thao tác map về EventLoop |
| Chặn EventLoop khi chờ future | Làm chậm đọc/ghi, timer và mọi channel dùng EventLoop đó | Dùng API bất đồng bộ và executor ứng dụng |
| Bỏ qua response không nhận diện mà không đo lường | Khó phát hiện response muộn, trùng hoặc sai giao thức | Ghi metric/log có giới hạn, tránh log vô hạn |
| Retry bằng request mới mà không xét idempotency | Có thể thực hiện nghiệp vụ hai lần nếu lần đầu đã chạy | Thiết kế idempotency key ở tầng nghiệp vụ |

Timeout chỉ giới hạn thời gian client chờ. Nó không chứng minh server chưa thực hiện thao tác. Ví dụ, client gửi lệnh thanh toán, hết timeout rồi gửi lại; server có thể đã xử lý lệnh đầu nhưng response bị trễ. Với thao tác tạo dữ liệu hoặc giao dịch, cần idempotency key ổn định theo ý định nghiệp vụ và cơ chế chống xử lý trùng ở server.

## 9. Giới hạn tải và vận hành

Correlation ID và timeout giải quyết việc ghép response và kết thúc lời gọi đang chờ, nhưng không tự giới hạn số request đồng thời. Nếu producer gửi nhanh hơn tốc độ server xử lý, `pending` vẫn có thể tăng rất lớn. Hãy đặt giới hạn số request in-flight theo channel hoặc theo client, từ chối/backpressure khi đạt ngưỡng, và quan sát các chỉ số sau:

- Số entry đang có trong `pending` và số request đồng thời tối đa.
- Tỷ lệ timeout, lỗi ghi, lỗi từ server và response không có pending entry.
- Độ trễ từ lúc đăng ký request đến lúc nhận response, theo percentile.
- Số lần channel đóng khi vẫn còn request đang chờ.
- Kích thước frame, số frame bị từ chối và mức sử dụng bộ nhớ.

Khi dùng `Channel.isWritable()` và watermark của outbound buffer, có thể tạm dừng producer hoặc giảm tốc độ gửi. Không coi `isWritable()` là giới hạn số request đang chờ phản hồi: outbound buffer có thể đã ghi xong trong khi server vẫn đang xử lý nhiều request. Hai giới hạn này cần được theo dõi riêng.

Nếu cần retry, đặt deadline tổng cho toàn bộ thao tác và giới hạn số lần thử. Mỗi lần gửi trên cùng kết nối có thể dùng request ID mới; idempotency key ở tầng nghiệp vụ vẫn giữ nguyên cho cùng một ý định. Tránh retry vô hạn hoặc retry mọi lỗi như nhau: lỗi validation không nên retry, còn lỗi kết nối có thể có kết quả xử lý chưa xác định.

Trong triển khai có TLS, correlation ID vẫn nằm trong payload ứng dụng và được bảo vệ bởi TLS khi truyền. TLS không thay thế xác thực ở tầng ứng dụng, kiểm tra quyền hoặc giới hạn kích thước frame. Với giao thức công khai, cần xác thực peer, giới hạn body, kiểm tra dữ liệu đầu vào và chỉ trả lỗi đã được chuẩn hóa.

## 10. Bài tập thực hành

1. Mở rộng `WireMessage` để có trường `deadlineEpochMillis` hoặc thời gian còn lại. So sánh ưu nhược điểm giữa deadline tuyệt đối và timeout tính từ lúc client gửi.
2. Bổ sung giới hạn 100 request in-flight trên mỗi channel. Khi đạt giới hạn, trả lỗi `TooManyRequestsException` hoặc xếp hàng có giới hạn; không để hàng đợi tăng không kiểm soát.
3. Bổ sung thông điệp `CANCEL`. Khi client hủy future hoặc timeout, server tìm công việc theo `requestId` và thử hủy nếu nghiệp vụ hỗ trợ.
4. Viết test cho channel đóng khi có ít nhất hai request pending và xác nhận cả hai future đều kết thúc bằng `ClosedChannelException`.
5. Mô phỏng server xử lý request lâu hơn timeout, sau đó trả response. Xác nhận client bỏ qua response muộn và metric phản ánh sự kiện này.
6. Thêm idempotency key cho một thao tác cập nhật có side effect, rồi kiểm thử hai request có cùng key chỉ tạo ra một kết quả nghiệp vụ.

Khi hoàn thành, hãy có thể giải thích vì sao request ID phải được echo trong response, vì sao pending phải được đăng ký trước khi gửi, và vì sao mọi nhánh kết thúc cần xóa entry cùng timer. Đây là ba điều kiện nền tảng để một client Netty xử lý nhiều request bất đồng bộ trên cùng channel mà vẫn ghép kết quả chính xác và giải phóng tài nguyên khi có timeout hoặc lỗi kết nối.

