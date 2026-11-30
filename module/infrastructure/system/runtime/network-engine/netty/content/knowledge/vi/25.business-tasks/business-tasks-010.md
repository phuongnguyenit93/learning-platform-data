# Không dùng ThreadLocal như trạng thái cố định của một kết nối trong Netty

> **Chương:** Tác vụ nghiệp vụ  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Thiết kế trạng thái cho mỗi kết nối (`Channel`), mỗi request và mỗi tác vụ bất đồng bộ khi xây dựng client/server bằng Netty. Bài học liên hệ trực tiếp `EventLoop`, pipeline handler, executor nghiệp vụ, `ByteBuf`, reference counting, backpressure và kiểm thử `EmbeddedChannel`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **phạm vi của thread**, **phạm vi của Channel** và **phạm vi của request**.
2. Chứng minh vì sao `ThreadLocal<T>` và `FastThreadLocal<T>` **không phải nơi lưu trạng thái cố định cho một kết nối Netty**.
3. Nhận diện nguy cơ lẫn session, user identity, tracing context hoặc buffer giữa các client khi tái sử dụng thread.
4. Chọn giữa `Channel.attr(AttributeKey<T>)`, field của handler riêng cho mỗi Channel và request context bất biến.
5. Chuyển tác vụ nghiệp vụ sang executor mà vẫn truyền đúng context, giữ đúng vòng đời `ByteBuf` và không chặn `EventLoop`.
6. Dùng `ThreadLocal`/MDC đúng chỗ cho dữ liệu **tạm thời trong phạm vi một callback**, có dọn dẹp trong `finally`.
7. Viết kiểm thử chứng minh hai Channel dùng chung một thread vẫn giữ trạng thái độc lập và không rò context.

## 2. Ngộ nhận thường gặp: một kết nối tương ứng với một thread

Trong lập trình socket blocking truyền thống, người ta đôi khi dành riêng một thread cho mỗi connection. Từ đó dễ hình thành suy nghĩ rằng “trạng thái của thread chính là trạng thái của connection”.

**Netty không vận hành theo mô hình một thread cho mỗi Channel.** Một `EventLoop` có thể phục vụ nhiều `Channel`. Một Channel đã đăng ký thông thường được gắn với một EventLoop trong vòng đời đăng ký, nhưng nhiều Channel có thể dùng **cùng thread EventLoop**. Khi giao công việc cho executor, tác vụ còn có thể chạy trên thread khác với thread xử lý I/O.

```mermaid
flowchart TD
    A[Channel A] --> E[EventLoop-1 / Thread T1]
    B[Channel B] --> E
    C[Channel C] --> E
    D[Channel D] --> F[EventLoop-2 / Thread T2]
    E --> H[Handler + callback của A/B/C]
    H --> W[Business executor / Thread T3, T4...]
```

Ví dụ một chuỗi xử lý hợp lệ:

```text
Thread T1, EventLoop-1:
    channelRead(Channel A)  -> xử lý dữ liệu A
    channelRead(Channel B)  -> xử lý dữ liệu B
    channelRead(Channel A)  -> xử lý dữ liệu A tiếp theo

Thread T3, business worker:
    tính toán cho request A

Thread T4, business worker:
    tính toán cho request B
```

`ThreadLocal` của T1 chỉ có **một ô giá trị cho mỗi biến ThreadLocal** trên T1. Nó không tạo một ô riêng cho A và một ô riêng cho B. Ngược lại, một request A đi qua T1 rồi T3 cũng không tự chuyển giá trị ThreadLocal từ T1 sang T3.

## 3. ThreadLocal thực sự lưu gì?

`ThreadLocal<T>` là cơ chế gắn dữ liệu với **thread đang chạy**, không gắn dữ liệu với socket, Channel hoặc request. Khi gọi:

```java
private static final ThreadLocal<String> CURRENT_CONNECTION =
    new ThreadLocal<>();

CURRENT_CONNECTION.set("A");
String current = CURRENT_CONNECTION.get();
CURRENT_CONNECTION.remove();
```

Ý nghĩa là:

- `set("A")` ghi giá trị vào vùng ThreadLocal của **thread hiện tại**.
- `get()` đọc giá trị của **thread hiện tại**, không tự biết Channel nào đang xử lý.
- `remove()` loại binding của biến ThreadLocal khỏi thread hiện tại; nó không đóng Channel hay xóa session trong toàn hệ thống.
- Hai thread có thể có hai giá trị khác nhau; **hai Channel trên cùng thread lại nhìn cùng một giá trị** nếu sử dụng cùng biến ThreadLocal.

`InheritableThreadLocal` chỉ có cơ chế kế thừa giá trị khi tạo thread con theo quy tắc của JVM, không phải cơ chế truyền context đáng tin cậy giữa các tác vụ trong thread pool tái sử dụng. `FastThreadLocal` của Netty tối ưu một số truy cập dữ liệu theo thread, nhưng vẫn là **thread-scoped**, không phải Channel-scoped.

### 3.1. Bảng so sánh các phạm vi

| Phạm vi | Đơn vị sở hữu | Vòng đời thường gặp | Công cụ phù hợp |
| --- | --- | --- | --- |
| Thread | Thread thực thi callback/task | Có thể phục vụ nhiều Channel và nhiều task | `ThreadLocal` cho dữ liệu tạm hoặc cache theo thread |
| Connection | Một `Channel` cụ thể | Từ khi tạo/gắn vào pipeline đến khi đóng/gỡ | `Channel.attr`, field của handler riêng theo Channel |
| Request | Một message/yêu cầu nghiệp vụ | Nhận request → xử lý → trả kết quả/timeout | `RequestContext` được truyền tường minh |
| User session nghiệp vụ | Danh tính phiên đăng nhập, có thể qua reconnect | Có thể dài hoặc ngắn hơn một Channel | Session store/token và ràng buộc truy cập thích hợp |
| Process/application | Toàn bộ server instance | Từ startup đến shutdown | Service singleton, cache chung có đồng bộ, configuration |

**Một connection cũng không luôn bằng một user session.** Một người dùng có thể mở nhiều kết nối WebSocket; một connection có thể được xác thực lại hoặc ngắt rồi kết nối lại. Tránh để trạng thái xác thực chỉ tồn tại như một “tên người dùng” thiếu quy tắc xác minh, hết hạn và thu hồi.

## 4. Ví dụ lỗi: ThreadLocal khiến trạng thái hai kết nối bị trộn

Giả sử một handler muốn đếm số message đã nhận của **mỗi** client, nhưng lại dùng `ThreadLocal<Integer>`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class WrongCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private static final ThreadLocal<Integer> COUNT =
        ThreadLocal.withInitial(() -> 0);

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        int next = COUNT.get() + 1;
        COUNT.set(next);
        ctx.writeAndFlush("seen=" + next);
    }
}
```

Nếu Channel A và B dùng cùng EventLoop thread:

```text
A gửi "hello": COUNT(T1) từ 0 lên 1 → A thấy seen=1
B gửi "world": COUNT(T1) từ 1 lên 2 → B thấy seen=2
A gửi "again": COUNT(T1) từ 2 lên 3 → A thấy seen=3
```

Kết quả đúng theo từng connection phải là **A: 1, rồi 2; B: 1**. Nhưng handler đã đếm theo **thread**.

Nếu dữ liệu sai không chỉ là số đếm mà là `userId`, quyền hạn hoặc tenant, hậu quả có thể thành **lẫn context giữa các client**, dẫn đến kiểm soát truy cập sai hoặc ghi log gắn nhầm người dùng.

### 4.1. Tại sao gọi remove() sau mỗi message không sửa được bài toán?

Nếu gọi `COUNT.remove()` trong `finally` ở cuối mỗi `channelRead0()`, dữ liệu sẽ mất **sau mỗi callback**. Như vậy không còn đếm được message liên tiếp của **cùng Channel**.

- Không `remove()`: giá trị có thể bị tái sử dụng cho client khác trên cùng thread.
- Có `remove()` mỗi callback: trạng thái dài hạn của chính client cũng biến mất.

Điều đó cho thấy **kiểu lưu trữ đã sai phạm vi**. Giải pháp không phải là “dọn ThreadLocal khéo hơn”, mà là đưa dữ liệu về nơi thực sự đại diện cho connection.

## 5. Giải pháp 1: Channel.attr cho trạng thái theo kết nối

Netty cung cấp `Channel.attr(AttributeKey<T>)` để gắn dữ liệu có kiểu xác định với một `Channel`. Nếu A và B là hai Channel khác nhau, chúng có **hai tập attribute độc lập**, ngay cả khi cùng chạy trên một EventLoop.

```java
import io.netty.util.AttributeKey;

static final AttributeKey<ConnectionState> CONNECTION_STATE =
    AttributeKey.valueOf("example.netty.connection-state");
```

Các nguyên tắc quan trọng:

- Dùng `AttributeKey` được khai báo **ổn định**, thường `static final`. Không tạo key với tên mới ngẫu nhiên trong mỗi callback.
- `ctx.channel().attr(KEY).get()` đọc object thuộc Channel hiện tại.
- `setIfAbsent(...)` hữu ích để tránh ghi đè trạng thái do một handler khác đã gắn.
- Attribute container hỗ trợ thao tác liên quan đến tham chiếu một cách thread-safe theo API Netty; **đối tượng mutable được lưu bên trong không tự động thread-safe**.
- Khi Channel đóng/gỡ handler, dọn state có tài nguyên riêng và tránh giữ tham chiếu không cần thiết.

### 5.1. Ví dụ đầy đủ: đếm theo từng Channel

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.AttributeKey;

import java.util.UUID;

final class ConnectionCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("lesson.connection-counter-state");

    static final class ConnectionState {
        final String connectionId = UUID.randomUUID().toString();
        int receivedMessages; // Chỉ thao tác trên EventLoop của Channel
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        ConnectionState previous = ctx.channel().attr(STATE)
            .setIfAbsent(new ConnectionState());
        if (previous != null) {
            throw new IllegalStateException("Connection state already present");
        }
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        ConnectionState state = ctx.channel().attr(STATE).get();
        if (state == null) {
            ctx.close();
            return;
        }

        state.receivedMessages++;
        ctx.writeAndFlush("seen=" + state.receivedMessages);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        ctx.channel().attr(STATE).set(null);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        ctx.channel().attr(STATE).set(null);
    }
}
```

Ở ví dụ này, `handlerAdded` tạo state khi handler được thêm vào pipeline. Cách đó cũng phù hợp trường hợp handler được thêm **sau khi Channel đã active**, ví dụ sau một bước handshake. Không dựa riêng vào `channelActive()` nếu kiến trúc có thể gắn handler muộn.

Mỗi Channel giữ một `ConnectionState`. Handler tăng `receivedMessages` trên EventLoop của Channel; sau khi channelInactive hoặc handlerRemoved, attribute được giải phóng tham chiếu. Nếu state còn giữ resource như `ByteBuf` có retain, file handle hay subscription, phải **đóng/release chúng** trước khi bỏ tham chiếu.

Đoạn code là phần logic; để chạy trên TCP thật cần pipeline có codec phân khung và chuyển byte thành `String`. Trong `EmbeddedChannel` có thể đưa `String` trực tiếp vào handler để kiểm thử trạng thái.

### 5.2. AttributeKey không phải bản đồ dữ liệu dùng vô hạn

Không dùng `Channel.attr` để giữ toàn bộ các yêu cầu đã nhận hoặc một danh sách `ByteBuf` không giới hạn. Attribute chỉ xác định **đúng chủ sở hữu**; giới hạn memory/backpressure vẫn là trách nhiệm ứng dụng.

Trạng thái connection nên nhỏ, ví dụ:

- Connection ID và thời điểm thiết lập.
- Metadata sau khi xác thực hợp lệ, ví dụ principal/tenant, phiên bản hoặc quyền đã được kiểm chứng.
- Bộ đếm pending requests / pending bytes có giới hạn.
- Trạng thái protocol/handshake/subscribe.
- Tham chiếu đến tài nguyên cần dọn, với lifecycle rõ ràng.

Nếu cần cache nhiều dữ liệu dài hạn, lưu trong một thành phần chuyên trách có giới hạn và chiến lược hết hạn, thay vì đặt vào mỗi Channel.

## 6. Giải pháp 2: field trong handler riêng cho mỗi Channel

Nếu state chỉ phục vụ **một handler duy nhất**, lưu trực tiếp trong field của handler cũng là một thiết kế đơn giản:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class StatefulCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private int receivedMessages;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        receivedMessages++;
        ctx.writeAndFlush("seen=" + receivedMessages);
    }
}
```

Với điều kiện **mỗi Channel được tạo một instance**:

```java
// Trong ChannelInitializer.initChannel(...)
pipeline.addLast(new StatefulCounterHandler());
```

Mỗi instance có field `receivedMessages` của riêng nó. Đây là nơi phù hợp khi state không cần chia sẻ với handler khác.

**Không đánh dấu handler có mutable state theo connection là `@Sharable`.** Một instance mutable dùng chung qua nhiều Channel sẽ tạo lỗi tương tự, cho dù hoàn toàn không sử dụng ThreadLocal. Ngược lại, một handler thật sự stateless có thể được chia sẻ nếu được thiết kế đúng quy tắc Netty.

### 6.1. Channel attribute hay field handler?

| Tiêu chí | `Channel.attr` | Field của handler riêng |
| --- | --- | --- |
| Nhiều handler trên cùng Channel cần đọc state | Thuận tiện hơn | Cần tham chiếu/điều phối riêng |
| State thuộc riêng một handler | Có thể dùng | Rất phù hợp |
| Cần tránh shared mutable instance | Vẫn phải bảo đảm state đúng Channel | Tạo handler mới cho từng Channel |
| Cleanup | Xóa attribute, dọn resource của state | Dọn tại `channelInactive`/`handlerRemoved` |
| Truy cập từ worker khác thread | Cần đồng bộ hoặc snapshot/đưa về EventLoop | Cũng cần đồng bộ hoặc snapshot/đưa về EventLoop |
| Trạng thái lớn, queue không giới hạn | Không phù hợp | Không phù hợp |

Cả hai phương án đều tách khỏi phạm vi thread. Chúng cũng **không tự làm dữ liệu an toàn khi nhiều thread sửa cùng lúc**: cần quy ước một owner executor/EventLoop hoặc dùng primitive đồng bộ thích hợp.

## 7. Giải pháp 3: truyền RequestContext tường minh qua async boundary

Một công việc nghiệp vụ có thể rời EventLoop để chạy trên `ThreadPoolExecutor`, DB client hoặc một pipeline async. Lúc này trạng thái của **request** nên được đóng gói thành một object rõ ràng và được **truyền như tham số**.

Ví dụ một request được sinh từ Channel đang xử lý, có connection ID và request ID:

```java
final class RequestContext {
    final String connectionId;
    final String requestId;
    final String command;

    RequestContext(String connectionId, String requestId, String command) {
        this.connectionId = connectionId;
        this.requestId = requestId;
        this.command = command;
    }
}
```

Tạo snapshot trên EventLoop:

```java
ConnectionState state = ctx.channel().attr(STATE).get();

// Tạo requestId do ứng dụng kiểm soát; command đã được parse,
// validate và giới hạn kích thước trước khi gọi worker.
RequestContext request = new RequestContext(
    state.connectionId,
    requestId,
    command
);

businessExecutor.execute(() -> service.process(request));
```

Đoạn này minh họa **truyền context**, chưa có quota/rejection. Trong ứng dụng thật phải giới hạn số task trước khi submit, quy định timeout, quản lý kết quả và đưa thao tác cập nhật Channel về EventLoop phù hợp.

Các trường `final` khiến object không thể đổi tham chiếu sau khi khởi tạo; nếu field chứa object mutable, cần tạo snapshot bất biến hoặc đảm bảo ownership rõ ràng. Tránh đặt thẳng `ChannelHandlerContext`, `ByteBuf` hoặc object session mutable trong request context rồi để worker tự ý sửa.

### 7.1. Vì sao không dựa vào ThreadLocal trong CompletableFuture?

`CompletableFuture.supplyAsync(...)` có thể chạy trên thread của một pool. Các stage `thenApply`/`whenComplete` có hoặc không có hậu tố `Async` còn phụ thuộc cách đăng ký và luồng hoàn tất. **Không giả định** toàn bộ pipeline async sẽ chạy trên EventLoop ban đầu.

Ví dụ sai:

```java
static final ThreadLocal<String> USER = new ThreadLocal<>();

void handle(String input) {
    USER.set("alice"); // Đang ở EventLoop
    CompletableFuture.supplyAsync(() -> USER.get())
        .thenAccept(user -> useUser(user)); // user có thể null/sai
}
```

Nếu thread trong pool đã xử lý request khác và quên dọn ThreadLocal, `USER.get()` còn có thể trả về dữ liệu **của một người dùng khác**. Giao context bằng tham số của task sẽ rõ ràng hơn:

```java
String verifiedUserId = /* nhận từ state đã được xác thực */;
CompletableFuture.supplyAsync(
    () -> service.loadProfile(verifiedUserId),
    businessExecutor
);
```

Lưu ý: kết quả xác thực cần được kiểm chứng qua cơ chế an toàn của ứng dụng; việc truyền một chuỗi `verifiedUserId` không tự tạo hoặc gia hạn quyền truy cập. Nếu quyền có thể bị thu hồi khi task đang chạy, hãy xác định thời điểm revalidate.

## 8. Ví dụ tích hợp: giao business work nhưng không đưa state lên worker

Mẫu sau mô tả một bước xử lý nghiệp vụ qua executor giới hạn, cập nhật kết quả trở lại Channel. Giả sử đã có `ConnectionState` theo Channel và parser tạo `requestId` cùng `command` hợp lệ.

### 8.1. Executor bounded và quota

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessDispatcher {
    // Ví dụ: 4 task chạy và tối đa 28 task chờ.
    private final ThreadPoolExecutor workers = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(28),
        new ThreadPoolExecutor.AbortPolicy()
    );

    // Bao gồm cả task đang chờ callback hoàn tất ở EventLoop.
    private final Semaphore inFlight = new Semaphore(32);

    boolean tryReserve() {
        return inFlight.tryAcquire(); // Không block EventLoop
    }

    void execute(Runnable task) throws RejectedExecutionException {
        workers.execute(task);
    }

    void release() {
        inFlight.release();
    }

    void shutdown() {
        workers.shutdown();
    }
}
```

Quy tắc quan trọng là **đặt quota trước khi schedule**. Nếu chỉ kiểm tra queue size sau khi submit, các task đã có thể tích tụ. Mỗi Channel cần thêm quota riêng để một client không chiếm hết 32 suất của toàn server; quota trên chỉ bảo vệ toàn dịch vụ theo **số lượng task**, chưa giới hạn payload byte hay pending outbound.

### 8.2. Bàn giao kết quả và cập nhật state trên EventLoop

```java
import io.netty.channel.ChannelHandlerContext;
import java.util.concurrent.RejectedExecutionException;

void submitBusinessWork(
        ChannelHandlerContext ctx,
        BusinessDispatcher dispatcher,
        RequestContext request,
        BusinessService service) {

    if (!dispatcher.tryReserve()) {
        rejectBusy(ctx);
        return;
    }

    try {
        dispatcher.execute(() -> {
            String result;
            try {
                result = service.process(request);
            } catch (Exception failure) {
                result = "ERROR";
            }

            final String safeResult = result;
            boolean callbackScheduled = false;
            try {
                ctx.executor().execute(() -> {
                    try {
                        if (ctx.channel().isActive()) {
                            // Chỉ xử lý Channel state trên EventLoop.
                            ctx.writeAndFlush(
                                request.requestId + "|" + safeResult + "\n");
                        }
                    } finally {
                        dispatcher.release();
                    }
                });
                callbackScheduled = true;
            } finally {
                if (!callbackScheduled) {
                    // EventLoop đang đóng/không nhận callback nữa.
                    dispatcher.release();
                    ctx.close();
                }
            }
        });
    } catch (RejectedExecutionException rejected) {
        dispatcher.release();
        rejectBusy(ctx);
    }
}

// BusinessService là interface do ứng dụng triển khai,
// service.process(...) chỉ nhận RequestContext tường minh.
// rejectBusy(...) phải không blocking và có policy rõ ràng.
```

Ví dụ giữ quota đến khi callback được thực thi, tránh việc task tính xong nhưng kết quả **chất đống trong hàng đợi EventLoop** mà quota đã bị trả sớm.

**Giới hạn của mẫu:** chưa giới hạn theo Channel, chưa có deadline/cancel, chưa bắt mọi lỗi nghiêm trọng của worker và chưa điều tiết client nhận phản hồi chậm. Trong production cần xử lý ngoại lệ và shutdown có kiểm soát, trả quota đúng một lần trên mọi nhánh. Nếu các task cùng Channel chạy song song, kết quả có thể hoàn tất **khác thứ tự nhận**; dùng `requestId` hoặc cơ chế reorder phù hợp.

### 8.3. Không chia sẻ mutable ConnectionState qua nhiều thread

Giả sử `ConnectionState` có `pendingRequests`, `lastSeenAt` và `authenticatedPrincipal`. Nếu worker truy cập trực tiếp:

```java
// Không nên: worker có thể chạy khác EventLoop và sửa state
// trong lúc EventLoop đang đọc/ghi cùng object.
workers.execute(() -> {
    state.pendingRequests--;
    state.lastSeenAt = System.nanoTime();
});
```

Có nguy cơ data race và thiếu nhất quán. Cách phù hợp là:

- Worker xử lý một `RequestContext` bất biến.
- Callback về `ctx.executor()` để giảm `pendingRequests`, ghi trạng thái Channel và gửi response.
- Nếu thật sự cần truy cập đồng thời từ nhiều thread, định nghĩa rõ đồng bộ/atomic và lifecycle; **`AttributeKey` không tự đồng bộ các field bên trong state**.

## 9. ThreadLocal vẫn có chỗ dùng: context tạm của một callback

`ThreadLocal` không phải API “xấu” tuyệt đối. Nó phù hợp với một số dữ liệu thuộc **thread** hoặc **phạm vi thực thi ngắn**, ví dụ một tiện ích theo thread hoặc MDC dùng để gắn request ID vào log **trong lúc callback chạy**.

Điều kiện then chốt:

1. Thiết lập context ngay trước đoạn xử lý thực sự cần nó.
2. Dọn hoặc khôi phục context ngay sau đoạn xử lý bằng `try/finally`.
3. Khi chuyển sang executor khác, **truyền snapshot rõ ràng** và cài context riêng trong callback mới nếu cần.
4. Không dùng MDC/ThreadLocal làm nguồn sự thật cho authentication/authorization hoặc state dài hạn của connection.

### 9.1. Ví dụ MDC có lưu/khôi phục giá trị trước đó

MDC của nhiều logging backend được triển khai theo thread. Để tránh request mới thừa hưởng context log cũ:

```java
import org.slf4j.MDC;

void handleWithLogContext(RequestContext request) {
    String previousConnection = MDC.get("connectionId");
    String previousRequest = MDC.get("requestId");

    try {
        MDC.put("connectionId", request.connectionId);
        MDC.put("requestId", request.requestId);

        // Công việc thực thi đồng bộ trong chính callback hiện tại.
        doWork();
    } finally {
        restore("connectionId", previousConnection);
        restore("requestId", previousRequest);
    }
}

private static void restore(String key, String previous) {
    if (previous == null) {
        MDC.remove(key);
    } else {
        MDC.put(key, previous);
    }
}
```

Giữ `try/finally` ở **mỗi đoạn thực thi** mà bạn tự thiết lập MDC. Một callback async chạy sau trên thread khác phải nhận request context tường minh và tự thiết lập MDC cho khoảng thời gian của nó. `MDC.put(...)` ở EventLoop **không tự truyền** tới worker.

Đừng để token truy cập, private key, mật khẩu hoặc dữ liệu nhạy cảm trong MDC/log. Logging context không phải nơi lưu state có tính bảo mật.

### 9.2. Tại sao InheritableThreadLocal và FastThreadLocal không giải quyết?

| Cơ chế | Bản chất | Có thể dùng làm trạng thái cố định của Channel? |
| --- | --- | --- |
| `ThreadLocal` | Mỗi thread giữ một binding | **Không** |
| `InheritableThreadLocal` | Có cơ chế kế thừa khi tạo thread con | **Không**: pool tái sử dụng thread, context có thể cũ |
| Netty `FastThreadLocal` | Thread-local tối ưu cho một số thread của Netty | **Không**: vẫn theo thread |
| SLF4J MDC | Context log thường theo thread | **Không**: chỉ gắn ngắn hạn rồi cleanup |
| `Channel.attr` | State gắn với Channel | **Có**, khi thiết kế lifecycle và thread-safety |
| Handler instance per Channel | State thuộc handler được tạo riêng | **Có**, nếu không chia sẻ instance mutable |
| `RequestContext` bất biến | State được truyền tường minh với task | **Có** cho phạm vi request, không tự đại diện kết nối |

## 10. Bảo mật: đừng dùng ThreadLocal làm danh tính client

Trong server đa kết nối, sai phạm vi state có thể trở thành lỗi bảo mật nghiêm trọng.

Ví dụ nguy hiểm:

```text
Channel A (user Alice) → EventLoop T1 đặt CURRENT_USER = Alice
Channel B (user Bob)   → EventLoop T1 đọc CURRENT_USER
                       → nhận "Alice" nếu chưa reset đúng
```

Nếu bước phân quyền của B dựa trên giá trị này, request của B có thể bị kiểm tra dưới danh tính sai.

Thiết kế tốt:

- Sau quá trình xác thực hợp lệ, lưu **principal/session state có phạm vi rõ** cho Channel hoặc session store.
- Mỗi request có `RequestContext` được tạo từ dữ liệu đã xác minh, không nhận `userId` từ payload rồi tự coi là đáng tin cậy.
- Xác thực lại theo chính sách khi thông tin xác thực hết hạn, đổi quyền hoặc bị thu hồi.
- Không dùng `remoteAddress` hoặc một thread ID làm khóa duy nhất cho session; IP/port có thể thay đổi hoặc tái sử dụng.
- Khi disconnect/reconnect, Channel mới có identity/lifecycle riêng; không mặc nhiên kế thừa object cũ.
- Không giữ state nhạy cảm trong `ThreadLocal` hoặc MDC sau khi callback hoàn tất.

Với WebSocket, có thể cùng một Channel nhận nhiều message qua thời gian; với HTTP/2, một kết nối có nhiều stream/request đồng thời. **Trạng thái theo Channel không thay thế trạng thái theo request/stream**. Cần đặt state đúng tầng giao thức.

## 11. ByteBuf và dữ liệu do connection sở hữu

`ByteBuf` của Netty thường có reference counting. Nếu lưu một `ByteBuf` vào `Channel.attr` hay field của handler và giữ sau callback, cần xác định rõ quyền sở hữu.

| Tình huống | Quy tắc |
| --- | --- |
| Chỉ đọc inbound trong callback của `SimpleChannelInboundHandler` | Thường được auto-release sau callback |
| Lưu `ByteBuf` để xử lý sau | `retain()` hoặc copy trước khi callback kết thúc |
| Worker cần buffer | Giao quyền sở hữu rõ, release trong `finally` kể cả lỗi/hủy |
| State giữ nhiều buffer | Đặt quota byte/count và release tất cả khi channelInactive/handlerRemoved |
| Frame/ByteBuf đã giao cho outbound qua `write()` | Không tự release lần hai nếu Netty đã sở hữu |
| Channel đóng khi có task chờ | Hủy/dọn reference còn do ứng dụng sở hữu |

Lưu vào đúng `Channel.attr` chỉ giải quyết **scope**, không tự xử lý ownership của `ByteBuf`.

### 11.1. Ví dụ copy dữ liệu trước khi offload

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class PayloadHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor boundedExecutor;

    PayloadHandler(Executor boundedExecutor) {
        this.boundedExecutor = boundedExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        // Ví dụ giới hạn payload trước đó ở decoder/admission.
        byte[] snapshot = new byte[input.readableBytes()];
        input.getBytes(input.readerIndex(), snapshot);

        try {
            boundedExecutor.execute(() -> {
                process(snapshot); // Không cần giữ inbound ByteBuf.
            });
        } catch (RejectedExecutionException rejected) {
            ctx.close(); // Policy ví dụ; không tích tụ task vô hạn.
        }
    }

    private void process(byte[] bytes) {
        // Business logic. Trong hệ thống thật vẫn cần quota/timeout.
    }
}
```

Một bản sao `byte[]` giúp worker không phụ thuộc lifetime của inbound buffer, nhưng vẫn dùng RAM. Cần giới hạn frame length **trước khi** copy và áp quota **trước khi** nhận thêm workload. Nếu dùng `retainedDuplicate()` để giảm copy, phải release đúng một lần ở worker và khi bị từ chối; dữ liệu có thể vẫn chia sẻ underlying memory.

## 12. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` rất phù hợp để chứng minh lỗi phạm vi trạng thái. Ta tạo hai Channel chạy kiểm thử trên cùng test thread rồi đưa các message theo thứ tự xen kẽ.

### 12.1. Kiểm thử hai Channel độc lập

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConnectionStateTest {

    @Test
    void keepsCounterSeparateForEachChannel() {
        EmbeddedChannel a =
            new EmbeddedChannel(new ConnectionCounterHandler());
        EmbeddedChannel b =
            new EmbeddedChannel(new ConnectionCounterHandler());

        try {
            a.writeInbound("A-one");
            b.writeInbound("B-one");
            a.writeInbound("A-two");

            assertEquals("seen=1", a.readOutbound());
            assertEquals("seen=1", b.readOutbound());
            assertEquals("seen=2", a.readOutbound());
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

Với `ConnectionCounterHandler` dùng `Channel.attr`, kiểm thử này phản ánh state độc lập. Nếu thay bằng `WrongCounterHandler` dùng `ThreadLocal`, cùng chuỗi request có thể khiến B nhận `seen=2` và A nhận `seen=3` trên test thread chung.

Đối với production, nên có thêm integration test nhiều Channel được đăng ký trên cùng EventLoop và test khác nơi xử lý nghiệp vụ được chuyển sang executor thật.

### 12.2. Ma trận kiểm thử nên có

| Tình huống | Điều cần xác minh |
| --- | --- |
| Hai Channel cùng EventLoop | State không bị trộn |
| Một Channel nhận nhiều message | State giữ đúng qua các callback của Channel đó |
| Handler được gắn sau handshake | State khởi tạo dù `channelActive()` đã xảy ra |
| Hai worker xử lý hai request từ cùng Channel | Không dựa vào ThreadLocal của EventLoop; request context đúng |
| Worker được tái sử dụng cho người dùng khác | Không còn MDC/ThreadLocal của request trước |
| Channel đóng khi task còn chạy | Không ghi vào Channel cũ; dọn state và quota |
| Handler bị gỡ trước khi Channel đóng | Cleanup chạy đúng |
| Request context chứa object mutable | Có snapshot hoặc đồng bộ hợp lệ |
| `ByteBuf` được giữ sau callback | Không use-after-release, không leak |
| Pool executor đầy | Không chặn EventLoop, không giữ task vô hạn |
| WebSocket reconnect | Channel mới có state mới; session nghiệp vụ xử lý riêng |
| Kết quả task ngoài thứ tự | Correlation ID/ordering policy đúng |

Muốn kiểm tra tác vụ bất đồng bộ bằng `EmbeddedChannel`, nên điều khiển worker completion bằng latch/future có giới hạn và chạy pending tasks của channel theo cách xác định. Không dựa trên `Thread.sleep()` ngẫu nhiên hoặc giả định callback hoàn tất ngay.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lưu `userId` vào `ThreadLocal` trong `channelActive()` | Nhiều Channel cùng thread có thể đọc nhầm user | Lưu state ở `Channel.attr` hoặc handler riêng |
| Đặt `ThreadLocal` rồi không `remove()` | Context tồn tại trên thread tái sử dụng | Khôi phục trong `finally` đối với context tạm |
| `remove()` cuối mỗi callback để “giữ session sạch” | Mất state của chính connection sau callback | Dùng nơi lưu đúng scope |
| Dùng `FastThreadLocal` thay cho `ThreadLocal` | Không sửa được nhầm phạm vi | Vẫn dùng Channel/request state |
| Dùng `InheritableThreadLocal` để truyền request vào pool | Giá trị không bám theo task; dễ cũ | Truyền `RequestContext` tường minh |
| Một instance handler mutable gắn vào nhiều Channel | State giữa các client bị trộn | Mỗi Channel một handler instance |
| Xem `Channel.attr` là tự động thread-safe cho object bên trong | Data race trên mutable fields | Giữ owner EventLoop hoặc đồng bộ |
| Worker đọc/sửa state trực tiếp | Race với EventLoop, lifecycle mơ hồ | Snapshot input; callback về EventLoop |
| Đưa trực tiếp `ByteBuf` vào worker không retain/copy | Use-after-release | Sao chép hoặc retain/release đúng |
| Lưu request/response vô hạn trong attribute | Tăng heap/direct memory | Quota byte/count, backpressure |
| Coi MDC là dữ liệu xác thực | Authorization phụ thuộc context dễ nhiễm | Principal được xác minh theo Channel/request |
| Không cleanup khi disconnect | Reference và subscription còn giữ | Dọn ở lifecycle Channel/handler |
| Bắt đầu async task mà không hạn chế queue | Backlog lớn dù state đã đúng Channel | Bounded executor và quota admission |

## 14. Quy trình thiết kế state đúng phạm vi

1. **Xác định state thuộc ai:** một thread, một connection, một user session, một request hay toàn application.
2. **Chọn owner:** `Channel.attr`/handler instance cho connection; object bất biến cho request; store chuyên dụng cho session dài hạn.
3. **Xác định thread có quyền sửa:** thông thường thao tác mutable connection state trên EventLoop của Channel.
4. **Phân tách khi offload:** snapshot thông tin cần thiết, truyền theo tham số; không dựa vào ThreadLocal tự lan sang worker.
5. **Giới hạn tài nguyên:** byte/count/in-flight/timeout cho mọi queue hoặc buffer có thể tích tụ.
6. **Thiết kế lifecycle:** handlerAdded, handshake, channelInactive, handlerRemoved, disconnect/reconnect và shutdown.
7. **Dọn context tạm:** MDC/ThreadLocal được khôi phục trong `finally`; dữ liệu nhạy cảm không vào log.
8. **Kiểm thử xen kẽ:** nhiều Channel chung EventLoop, executor dùng lại thread, task hoàn tất khác thứ tự và đóng giữa chừng.

## 15. Câu hỏi tự kiểm tra

1. Tại sao hai Channel trên cùng một EventLoop có thể cùng đọc một giá trị `ThreadLocal`?
2. `ThreadLocal.remove()` cuối `channelRead0()` có lưu được trạng thái nhiều message của một connection không?
3. Nếu handler được gắn sau khi WebSocket handshake hoàn tất, tại sao `handlerAdded()` có thể phù hợp để khởi tạo state hơn việc chỉ dựa vào `channelActive()`?
4. Khi nào nên chọn `Channel.attr`, khi nào nên dùng field trong handler riêng theo Channel?
5. Một `AttributeKey<ConnectionState>` có bảo đảm mọi field bên trong `ConnectionState` đều an toàn khi worker sửa từ thread khác không?
6. Vì sao `InheritableThreadLocal` và `FastThreadLocal` không tạo state theo connection?
7. Context nào nên truyền vào `CompletableFuture.supplyAsync(...)` để tránh mất hoặc nhiễm danh tính?
8. Tại sao MDC phải được khôi phục trong `finally` dù EventLoop thread không kết thúc?
9. Khi worker cần `ByteBuf` sau `channelRead0()`, lựa chọn ownership nào phải được thực hiện?
10. Một ứng dụng dùng HTTP/2 multiplexing có thể coi mọi request trên một Channel là một request duy nhất không?
11. Làm sao xây dựng `EmbeddedChannel` test khiến một bug dùng ThreadLocal lộ ra?
12. Khi client reconnect, state của Channel cũ có nên được tái sử dụng nguyên vẹn cho Channel mới không?

## 16. Tài liệu tham khảo

- **Netty 4.1 API:** `Channel`, `Channel.attr(AttributeKey)`, `AttributeKey`, `ChannelHandlerContext`, `ChannelInitializer`, `EventLoop`.
- **Netty 4.1 API:** `ChannelInboundHandlerAdapter`, `SimpleChannelInboundHandler`, `EmbeddedChannel`, `ByteBuf` và reference counting.
- **Netty utility API:** `FastThreadLocal`; cần phân biệt tối ưu lưu dữ liệu theo thread với lưu state của connection.
- **Java SE:** `ThreadLocal`, `InheritableThreadLocal`, `CompletableFuture`, `Executor`, `ThreadPoolExecutor`.
- **SLF4J:** `MDC`, cách gắn ngữ cảnh log trong một phạm vi thực thi và cleanup đúng vòng đời.

> **Ghi nhớ:** `ThreadLocal` trả lời câu hỏi **“thread nào đang chạy?”**, không trả lời câu hỏi **“Channel hoặc request nào đang được phục vụ?”**. Trong Netty, hãy đặt trạng thái dài hạn vào đúng chủ sở hữu và truyền context tường minh khi đi qua ranh giới bất đồng bộ.
