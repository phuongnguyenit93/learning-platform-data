# Trạng thái theo Channel và trạng thái dùng chung

> **Chương: Thiết kế Handler**  
> **Ngữ cảnh:** Module `RUNTIME_NETWORK_ENGINE_NETTY` xây client/server TCP/UDP bất đồng bộ, sử dụng `EventLoop`, `ChannelPipeline`, codec, `ByteBuf`, TLS và backpressure. Bài học này trả lời một câu hỏi thiết kế nền tảng: **dữ liệu nào thuộc riêng một kết nối, dữ liệu nào thuộc toàn ứng dụng, và Handler được phép truy cập chúng từ những luồng nào?**

## 1. Vì sao phải phân biệt hai loại trạng thái?

Một server TCP có thể phục vụ hàng nghìn thiết bị. Mỗi kết nối có bộ đếm message, trạng thái đã xác thực, bộ đệm parse và thời điểm hoạt động cuối cùng. Đồng thời, server cũng có những thông tin chung như tổng số kết nối, giới hạn tốc độ toàn hệ thống, registry thiết bị đang online hoặc bộ nhớ đệm metadata.

Nếu đặt nhầm những thông tin này vào cùng một đối tượng `ChannelHandler`, ta có thể gây:

- **Rò rỉ trạng thái giữa client:** client B dùng nhầm định danh, token hoặc frame chưa hoàn chỉnh của client A.
- **Race condition:** nhiều `EventLoop` cùng sửa một field trong handler dùng chung.
- **Rò tài nguyên:** giữ `Channel`, timer hoặc `ByteBuf` sau khi kết nối đã đóng.
- **Suy giảm hiệu năng:** khóa chung hoặc thao tác blocking làm chậm nhiều client.
- **Sai thứ tự xử lý:** công việc được offload trả về trên thread khác và sửa state mà event loop đang sở hữu.

Phân biệt hai nhóm:

| Loại state | Phạm vi sở hữu | Ví dụ | Cách quản lý thường dùng |
|---|---|---|---|
| **Per-Channel state** | Một kết nối/`Channel` cụ thể | Session, bộ đếm frame, trạng thái auth, parser, timer | Handler instance riêng, `Channel.attr(AttributeKey)`, state riêng trong decoder |
| **Shared state** | Nhiều Channel hoặc toàn dịch vụ | Tổng request, connection quota, registry online, cache | `AtomicInteger`, `LongAdder`, `ConcurrentHashMap`, immutable object, một executor sở hữu state |
| **Per-request state** | Một yêu cầu, có thể tồn tại ngắn hơn kết nối | Correlation ID, timeout, lời hứa trả kết quả | Request context/ID, queue có giới hạn, cleanup khi hoàn tất hoặc disconnect |

Một object có thể chứa nhiều loại state, nhưng mỗi field phải có **quy tắc sở hữu và quyền truy cập rõ ràng**.

## 2. Nền tảng: Channel, Pipeline, Handler và EventLoop

Mỗi `Channel` có một `ChannelPipeline`. Pipeline chứa những `ChannelHandlerContext` gắn với các handler và định hướng xử lý inbound/outbound. Một TCP server thường tạo child `SocketChannel` riêng cho mỗi client.

~~~mermaid
flowchart TB
    E1["Worker EventLoop 1"] --> A["Channel A / Pipeline A"]
    E1 --> B["Channel B / Pipeline B"]
    E2["Worker EventLoop 2"] --> C["Channel C / Pipeline C"]
    A --> PA["State A: session, auth, counter"]
    B --> PB["State B: session, auth, counter"]
    C --> PC["State C: session, auth, counter"]
    A --> S["Shared: metrics, registry, limits"]
    B --> S
    C --> S
~~~

Điểm cần nắm:

1. **Một EventLoop phục vụ nhiều Channel.** Điều này không đồng nghĩa state của những Channel đó được trộn với nhau.
2. **Một Channel thường gắn ổn định với một EventLoop trong thời gian đăng ký.** I/O callbacks mặc định của nó được tuần tự hóa trên loop đó.
3. **Các Channel trên các EventLoop khác nhau có thể được xử lý đồng thời.** Một field dùng chung giữa chúng phải có cơ chế an toàn đồng thời.
4. **Handler không phải luôn tương ứng một Channel.** Có thể tạo một handler mới cho mỗi pipeline, hoặc tái sử dụng một handler `@Sharable` ở nhiều pipeline.
5. **Ngoại lệ về executor:** nếu thêm handler với `EventExecutorGroup` riêng, callback của handler đó có thể chạy trên executor khác với `channel.eventLoop()`. Phải xác định chính xác luồng nào sở hữu state.

Lợi ích tuần tự của EventLoop chỉ bảo vệ state khi **mọi thao tác đọc/ghi state đó thực sự đi qua cùng cơ chế tuần tự**. Nó không biến mọi object được gắn vào Channel thành thread-safe.

## 3. Mô hình 1: Một Handler instance riêng cho từng Channel

Một cách dễ hiểu là tạo handler mới trong `ChannelInitializer` mỗi lần có client:

~~~java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(4096))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new PerConnectionHandler()); // Mới cho mỗi child.
    }
});
~~~

`PerConnectionHandler` có thể giữ trực tiếp biến của riêng kết nối:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PerConnectionHandler
        extends SimpleChannelInboundHandler<String> {

    private long receivedMessages;
    private long connectedAtNanos;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        connectedAtNanos = System.nanoTime();
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        receivedMessages++;
        ctx.writeAndFlush("received=" + receivedMessages + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        try {
            long livedNanos = System.nanoTime() - connectedAtNanos;
            // Ghi metric với chi phí nhỏ, không block EventLoop.
            // Nếu channel chưa được active, cần guard trạng thái.
        } finally {
            ctx.fireChannelInactive();
        }
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

**Vì sao `long receivedMessages` không cần `AtomicLong` trong ví dụ?** Nếu instance này chỉ gắn cho một child, callback của handler xử lý trên cùng I/O EventLoop và không có thread ngoài truy cập field, việc tăng biến được tuần tự hóa. Điều kiện quan trọng là **không truy cập field từ executor khác**.

### 3.1. Khi nào mô hình này phù hợp?

- Handler có nhiều state và logic riêng cho mỗi kết nối, chẳng hạn parser với state machine, authentication flow, session protocol.
- Muốn code dễ đọc: trạng thái nằm cạnh callback xử lý nó.
- Không cần chia sẻ cùng instance cho các client.
- Muốn tránh phải quản lý `AttributeKey` cho mọi field.

### 3.2. Điểm hạn chế

Nếu mỗi kết nối có rất nhiều handler/state lớn, số lượng object tăng theo số client. Điều này **không mặc định là một vấn đề**: ưu tiên correctness trước, rồi đo heap/direct memory và đối tượng sống. Cũng không nên tái sử dụng parser có state chỉ để giảm một chút allocation.

**Cảnh báo:** không tạo một `PerConnectionHandler` duy nhất rồi gắn vào mọi client. Handler không đánh dấu `@Sharable` thường không được phép thêm lại vào nhiều pipeline; ngoài lỗi đăng ký, chính field `receivedMessages` sẽ bị trộn lẫn giữa các kết nối nếu cố tình chia sẻ.

## 4. Mô hình 2: State theo Channel bằng AttributeKey

Netty cung cấp vùng thuộc tính trên mỗi `Channel`:

~~~java
private static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf("demo.handler-design.session");
~~~

Gán state:

~~~java
Session session = new Session(System.nanoTime());
ctx.channel().attr(SESSION_KEY).set(session);
~~~

Truy cập:

~~~java
Session session = ctx.channel().attr(SESSION_KEY).get();
if (session != null) {
    session.recordMessage();
}
~~~

Xóa và thu hồi khi kết nối đóng:

~~~java
Session session = ctx.channel().attr(SESSION_KEY).getAndSet(null);
if (session != null) {
    session.cleanup();
}
~~~

Các thuộc tính này gắn với **Channel cụ thể**, dù cùng một handler instance được dùng ở nhiều Channel.

### 4.1. AttributeKey là khóa chung, không phải dữ liệu chung

~~~java
static final AttributeKey<Session> SESSION_KEY = ...;
~~~

`static final` ở đây chỉ có nghĩa nhiều Channel dùng cùng **định nghĩa khóa**. Giá trị `channelA.attr(SESSION_KEY).get()` và `channelB.attr(SESSION_KEY).get()` vẫn là các đối tượng khác nhau nếu được khởi tạo riêng.

Lưu ý chọn tên `AttributeKey` ổn định và đủ đặc trưng để tránh va chạm với module khác. Không tạo một khóa mới bằng tên ngẫu nhiên cho mỗi message; khóa dùng để định vị field, không phải content của field.

### 4.2. Attribute có atomic reference, nhưng Session không tự động thread-safe

Các thao tác trên thuộc tính như `getAndSet(null)` cho phép quản lý tham chiếu một cách nguyên tử. Tuy nhiên:

~~~java
final class Session {
    long messages;
}
~~~

Dòng `session.messages++` **không trở nên an toàn đồng thời** chỉ vì `session` được lấy từ `Channel.attr(...)`. Nếu một worker thread và một EventLoop cùng sửa `messages`, vẫn có data race hoặc vấn đề visibility.

Đối với mỗi field cần lựa chọn rõ:

- Mọi cập nhật chạy trên **một EventLoop/serialized executor**: có thể dùng biến thường.
- Có nhiều thread cập nhật: đưa việc sửa về owner executor hoặc dùng cấu trúc đồng thời phù hợp.
- Chỉ chia sẻ immutable snapshot: tạo object bất biến và publish an toàn.
- Hợp đồng phức tạp gồm nhiều field: một `AtomicInteger` không thể tự bảo đảm tính nhất quán của toàn phiên.

### 4.3. Khi nào nên dùng Channel.attr?

`Channel.attr(...)` phù hợp khi muốn handler **dùng chung instance** nhưng vẫn có session riêng, hoặc khi nhiều handler trong cùng pipeline cần tham chiếu một session chung.

Ví dụ pipeline gồm authentication handler, command handler và metrics handler đều truy cập state của kết nối qua một `AttributeKey<Session>`. Cần giữ ranh giới module: không biến một `Session` toàn cục thành nơi nhét mọi dữ liệu liên quan tới request, vì việc đổi state phức tạp sẽ khó bảo trì.

## 5. Mô hình 3: Dùng chung Handler instance với @Sharable

Netty cho phép một `ChannelHandler` có thể được thêm vào nhiều pipeline nếu handler được thiết kế để chia sẻ và đánh dấu `@ChannelHandler.Sharable`.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedCountingHandler
        extends SimpleChannelInboundHandler<String> {

    private final LongAdder globalMessageCount = new LongAdder();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        globalMessageCount.increment();
        ctx.writeAndFlush("OK\n");
    }

    public long messagesObserved() {
        return globalMessageCount.sum();
    }
}
~~~

Có thể tạo **một instance**:

~~~java
SharedCountingHandler shared = new SharedCountingHandler();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(4096))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(shared);
    }
});
~~~

Ở đây handler dùng chung không có mutable per-channel field. `LongAdder` là một accumulator dùng chung được thiết kế cho cập nhật đồng thời. Việc trả `sum()` phục vụ thống kê gần thời điểm đọc, **không** bảo đảm snapshot tuyến tính tuyệt đối trong lúc có nhiều update.

### 5.1. @Sharable là cam kết thiết kế, không phải phép màu

**Đánh dấu `@Sharable` không tự khiến handler thread-safe.** Nó thể hiện lời cam kết của người viết rằng instance có thể được thêm vào nhiều pipeline mà không làm sai state và concurrency.

Ví dụ nguy hiểm:

~~~java
@ChannelHandler.Sharable
public final class WrongHandler
        extends SimpleChannelInboundHandler<String> {

    private long messagesOfCurrentClient; // Không thuộc client cụ thể!
    private String currentUserId;         // Có thể trộn danh tính giữa client.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {
        messagesOfCurrentClient++;
        currentUserId = request;
        ctx.writeAndFlush(currentUserId + "\n");
    }
}
~~~

Giả sử Channel A chạy trên EventLoop E1, Channel B chạy trên EventLoop E2. Hai callback có thể thực thi đồng thời:

~~~text
E1 / Channel A: currentUserId = "alice"
E2 / Channel B: currentUserId = "bob"
E1 / Channel A: write(currentUserId)  → có thể gửi "bob"
~~~

Đây là lỗi **trộn state liên kết danh tính**, nghiêm trọng hơn việc đếm sai. Thêm `volatile` cho `currentUserId` cũng không sửa được việc field chỉ có **một slot cho mọi client**. Dùng `ConcurrentHashMap` cũng không tự sửa lỗi nếu business logic chưa phân biệt key theo channel/session.

### 5.2. Handler không có @Sharable thì sao?

Một `ChannelHandlerAdapter` không được thiết kế để share không nên thêm cùng một instance vào nhiều pipeline; Netty có cơ chế phát hiện nhiều trường hợp tái sử dụng handler không `@Sharable` và báo lỗi. Không nên giải quyết bằng cách **chỉ thêm annotation** nếu bên trong handler giữ state per-channel.

Quyết định đúng là một trong hai:

1. Tạo handler mới cho từng Channel; hoặc
2. Chuyển state riêng sang `Channel.attr(...)`, làm instance dùng chung chỉ giữ cấu hình bất biến và shared state thread-safe, sau đó mới đánh dấu `@Sharable`.

### 5.3. Codec có state không được dùng chung tùy tiện

Ngay cả khi một codec không khai báo nhiều field trong code bạn viết, lớp cha có thể giữ state như:

- Tích lũy bytes của frame chưa hoàn tất;
- Kết quả parse trung gian;
- Bộ đệm đang chờ;
- Context của một kết nối.

Chẳng hạn `ByteToMessageDecoder` thường là handler có state per-channel và không được thiết kế để share. Trong `ChannelInitializer`, nên tạo decoder mới cho từng Channel. `SslHandler` cũng là handler theo phiên TLS: tạo riêng qua `SslContext.newHandler(...)` cho mỗi kết nối; không chia sẻ một `SslHandler` giữa nhiều client.

Không suy ra tính share-safe của một handler chỉ từ tên lớp hoặc việc không thấy field mutable trong subclass.

## 6. EventLoop thread confinement: điều kiện để dùng state thường

Mô hình Netty phổ biến:

~~~mermaid
flowchart LR
    A["Channel A"] --> E1["EventLoop 1"]
    B["Channel B"] --> E1
    C["Channel C"] --> E2["EventLoop 2"]
    E1 --> HA["Callbacks A và B được điều phối trên E1"]
    E2 --> HC["Callbacks C trên E2"]
    HA --> SH["Shared metrics / registry"]
    HC --> SH
~~~

Với **một Channel** và handler chạy trên EventLoop mặc định, các callback được tuần tự hóa; handler có thể giữ `long sequence` trong state riêng mà không cần khóa nếu không thread nào khác truy cập nó.

Nhưng:

- Channel khác dùng EventLoop khác có thể thực thi song song.
- Ngay cả các Channel cùng loop, một handler blocking của A có thể gây chậm B.
- Truy cập `Session` từ pool ngoài event loop phá vỡ giả định về thread confinement.
- Nếu sử dụng `DefaultEventExecutorGroup` cho một handler, callback có thể chạy trên executor được gán, không phải I/O EventLoop. Phải định nghĩa lại owner của state và giao tiếp giữa các handler/executor.

### 6.1. Cách đưa cập nhật state trở về đúng owner

Khi state được sở hữu bởi I/O EventLoop, code chạy từ worker pool có thể gửi tác vụ về `channel.eventLoop()`:

~~~java
Channel channel = ctx.channel();
Session expected = channel.attr(SESSION_KEY).get();

// Một callback chạy ngoài I/O EventLoop:
try {
    channel.eventLoop().execute(() -> {
        Session current = channel.attr(SESSION_KEY).get();

        // Không cập nhật một session cũ sau khi kết nối đã đóng.
        if (channel.isActive() && current == expected && current != null) {
            current.recordResult();
            channel.writeAndFlush("DONE\n");
        }
    });
} catch (RejectedExecutionException shuttingDown) {
    // EventLoop đã từ chối task: cleanup kết quả ngoài luồng.
}
~~~

`Session` và `SESSION_KEY` là thành phần ứng dụng. Cần import `RejectedExecutionException` từ `java.util.concurrent`. Đoạn code minh họa **đưa thay đổi về đúng owner**, không có nghĩa mọi lời gọi từ thread bất kỳ đều an toàn cho mọi field.

Nếu chính handler đã được đăng ký với một executor riêng, hãy cân nhắc dùng `ctx.executor().execute(...)` để tiếp tục thao tác state sở hữu bởi **executor của handler đó**. Không chọn ngẫu nhiên giữa `ctx.executor()` và `channel.eventLoop()`; nhất quán về luồng sở hữu mới tạo được bảo đảm thực tế.

### 6.2. Đừng dùng synchronized để che blocking I/O

Đặt `synchronized` quanh toàn bộ `channelRead` của một handler chia sẻ có thể tránh một số race nhưng khiến các EventLoop khác phải chờ khóa. Nếu bên trong handler còn JDBC/HTTP blocking, các Channel khác bị đình trệ hàng loạt.

Ưu tiên:

- State riêng từng Channel → thao tác ngắn trên owner EventLoop;
- Aggregate counter → `LongAdder` hoặc `AtomicInteger`;
- Registry chung → concurrent collection và atomic method;
- Xử lý blocking → executor có queue giới hạn, timeout và chính sách từ chối;
- Cập nhật session sau xử lý → chuyển về owner executor, kiểm tra session còn hợp lệ.

Không tự tạo một thread mới cho mỗi request hoặc mỗi Channel nếu mục tiêu là server nhiều kết nối có chi phí được kiểm soát.

## 7. Shared state: chọn đúng primitive cho đúng phép toán

| Nhu cầu | Lựa chọn thường gặp | Hạn chế cần nhớ |
|---|---|---|
| Tổng request/byte nhiều luồng cập nhật | `LongAdder` | `sum()` là snapshot thống kê, không phải điểm đồng bộ tuyến tính |
| Số kết nối active chính xác cho thao tác update đơn lẻ | `AtomicInteger` | Một phép đọc rồi so sánh rồi tăng riêng rẽ vẫn có race |
| Registry `deviceId → Channel` | `ConcurrentHashMap` | Giá trị `Channel`/`Session` bên trong không tự động thread-safe |
| Cấu hình shared không đổi | `final` + immutable object | Không được chứa mutable object bị đổi ngầm |
| Quota cố định dưới cạnh tranh | CAS/atomic update hoặc semaphore | Cần release đúng một lần, xử lý timeout/failed registration |
| Cache metadata dùng chung | Concurrent cache có expiry/size policy | Không được biến thành cache vô hạn |
| Nhiều field bắt buộc cập nhật nhất quán | Owner executor hoặc thao tác nguyên tử phù hợp | Chỉ thêm `volatile` không bảo đảm bất biến giữa nhiều field |

### 7.1. Ví dụ shared counter đúng

~~~java
final class GlobalStats {
    final LongAdder totalMessages = new LongAdder();
    final AtomicInteger activeConnections = new AtomicInteger();
}

GlobalStats stats = new GlobalStats();

// Mỗi Channel active (được đếm đúng một lần):
stats.activeConnections.incrementAndGet();

// Mỗi message được xử lý:
stats.totalMessages.increment();

// Mỗi Channel đã được đếm chuyển inactive:
stats.activeConnections.decrementAndGet();
~~~

Hai bộ đếm là **state toàn dịch vụ**; nhiều EventLoop có thể cập nhật an toàn. Nhưng phải biết **Channel nào đã được đếm**, nếu không callback kết thúc nhiều nhánh có thể làm active counter âm.

### 7.2. Registry shared và reconnect: tránh xóa nhầm session mới

Giả sử chỉ cho phép một kết nối TCP active trên mỗi `deviceId`:

~~~java
ConcurrentMap<String, Channel> online = new ConcurrentHashMap<>();

// Sau khi deviceId đã được xác thực:
Channel newChannel = ctx.channel();
Channel oldChannel = online.put(deviceId, newChannel);

if (oldChannel != null && oldChannel != newChannel) {
    oldChannel.close(); // Chính sách: đóng kết nối cũ.
}

// Khi Channel này đóng:
online.remove(deviceId, ctx.channel());
~~~

`remove(deviceId, channel)` chỉ xóa entry nếu key **đang trỏ đúng Channel này**. Nếu device reconnect tạo Channel mới trước khi Channel cũ nhận `channelInactive`, lệnh `online.remove(deviceId)` vô điều kiện của Channel cũ có thể vô tình xóa thông tin của **kết nối mới**.

Ví dụ trên mô tả một chính sách registry, không tự hoàn thiện giao thức đăng nhập. Cần kiểm tra `deviceId` đã xác thực, xử lý race giữa nhiều login/close và định nghĩa thứ tự khi hai attempt cùng đến. Nếu nghiệp vụ cho phép nhiều phiên cho một người dùng, cấu trúc dữ liệu phải khác.

### 7.3. Shared map không biến mọi thao tác thành nguyên tử

~~~java
if (!online.containsKey(deviceId)) {
    online.put(deviceId, channel);
}
~~~

Hai thread có thể cùng thấy chưa có rồi cùng `put`. Với điều kiện "chỉ ghi khi chưa có", dùng `putIfAbsent` hoặc `compute` phù hợp, kèm chính sách xử lý kết quả. Với quy tắc quota cần phối hợp nhiều biến, có thể cần state machine/owner executor; một `ConcurrentHashMap` đơn lẻ chưa chắc đủ.

## 8. Ví dụ hoàn chỉnh: shared handler, per-Channel session và shared metrics

Ví dụ dùng Netty 4.1.x, Java 11+ và TCP NIO. Server:

- Tạo **một instance handler `@Sharable`** cho nhiều kết nối;
- Giữ `Session` riêng trong `Channel.attr(...)`;
- Đếm request riêng của mỗi session trên owner EventLoop;
- Cập nhật shared metrics bằng `AtomicInteger` và `LongAdder`;
- Cleanup session idempotent khi `channelInactive`;
- Dùng `LineBasedFrameDecoder` và String codec **mới trên từng Channel**;
- Tránh công việc blocking trong callbacks;
- Echo text kèm thống kê số request của **chính kết nối đó**.

Lưu thành `SharedStateEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandler;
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
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class SharedStateEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    private static final class Session {
        final long createdAtNanos = System.nanoTime();

        // Chỉ handler trên owner EventLoop được sửa field này.
        long requests;

        void recordRequest() {
            requests++;
        }

        void cleanup() {
            // Hủy timer / giải phóng state riêng nếu có.
            // Không gọi database đồng bộ tại đây.
        }
    }

    private static final class Stats {
        final AtomicInteger active = new AtomicInteger();
        final LongAdder opened = new LongAdder();
        final LongAdder closed = new LongAdder();
        final LongAdder messages = new LongAdder();
    }

    @ChannelHandler.Sharable
    private static final class SharedSessionHandler
            extends SimpleChannelInboundHandler<String> {

        private static final AttributeKey<Session> SESSION_KEY =
            AttributeKey.valueOf("demo.shared-state.session");

        // Chỉ chứa shared metrics với primitive concurrent.
        private final Stats stats;

        SharedSessionHandler(Stats stats) {
            this.stats = stats;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Trong demo, Channel chỉ thêm handler này một lần,
            // và callback chạy tuần tự trên worker EventLoop.
            Session old = ctx.channel()
                .attr(SESSION_KEY).get();

            if (old == null) {
                ctx.channel().attr(SESSION_KEY).set(new Session());
                stats.active.incrementAndGet();
                stats.opened.increment();
            }

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            Session session = ctx.channel()
                .attr(SESSION_KEY).get();

            if (session == null) {
                // Chưa có session hợp lệ thì không xử lý nghiệp vụ.
                ctx.close();
                return;
            }

            // Field này chỉ được update trên owner EventLoop.
            session.recordRequest();
            stats.messages.increment();

            String reply = "echo #" + session.requests + ": "
                + request + "\n";

            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            try {
                // Chỉ bên lấy được Session mới làm cleanup/countdown.
                Session removed = ctx.channel()
                    .attr(SESSION_KEY).getAndSet(null);

                if (removed != null) {
                    removed.cleanup();
                    stats.active.decrementAndGet();
                    stats.closed.increment();
                }
            } finally {
                ctx.fireChannelInactive();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: log/metrics có giới hạn, không log token.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Stats stats = new Stats();
        SharedSessionHandler shared =
            new SharedSessionHandler(stats); // Một instance dùng chung.

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("shared", shared);
                    }
                });

            Channel listening = server.bind("127.0.0.1", PORT)
                .sync().channel();

            // Chỉ in từ main thread, không block worker EventLoop.
            System.out.println("Listening: " + listening.localAddress());

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            System.out.println(
                "opened=" + stats.opened.sum()
                + ", active=" + stats.active.get()
                + ", closed=" + stats.closed.sum()
                + ", messages=" + stats.messages.sum()
            );
        }
    }
}
~~~

### 8.1. Đọc ví dụ theo từng phạm vi

**Phạm vi mỗi Channel:**

~~~java
Session session = ctx.channel().attr(SESSION_KEY).get();
session.recordRequest();
~~~

Channel A có `Session A`, Channel B có `Session B`, dù hai Channel cùng dùng một instance `SharedSessionHandler`. Vì Session chỉ được cập nhật trong callbacks của một handler trên owner EventLoop, field `requests` có thể dùng kiểu `long` trong thiết kế này.

**Phạm vi toàn server:**

~~~java
stats.messages.increment();
stats.active.incrementAndGet();
stats.opened.increment();
~~~

Các counter nằm trong một `Stats` được tất cả Channel dùng chung; `AtomicInteger` và `LongAdder` giải quyết việc nhiều EventLoop cùng cập nhật. Không đặt số `requests` của từng client vào `Stats` chỉ để tiện dùng chung.

**Phạm vi lifecycle:**

~~~java
Session removed = ctx.channel()
    .attr(SESSION_KEY).getAndSet(null);

if (removed != null) {
    removed.cleanup();
    stats.active.decrementAndGet();
    stats.closed.increment();
}
~~~

Xóa attribute trước khi cleanup giúp tránh giữ lại Session qua Channel cũ. Trong ví dụ, mỗi Channel chỉ được cộng active khi thực sự tạo session; đường đóng chỉ giảm khi có session. Nếu khởi tạo thất bại **trước khi `channelActive`**, không tự động giảm active.

### 8.2. Thử nghiệm với hai client

Hai client mở TCP connections độc lập tới `127.0.0.1:9000`:

~~~text
Client A gửi:
hello\n
again\n

Client A nhận:
echo #1: hello\n
echo #2: again\n

Client B gửi:
world\n

Client B nhận:
echo #1: world\n
~~~

Đây là **kết quả kỳ vọng theo logic code**, không phải log của lần chạy thực tế. Mỗi Channel có số request riêng; tổng `stats.messages` tăng cho cả ba message. Nếu thay `Session requests` bằng một field `long requests` trong shared handler, kết quả sẽ bị trộn.

### 8.3. Giới hạn của bản demo

Ví dụ chưa triển khai:

- TLS/`SslHandler` và quá trình xác thực client;
- Idle timeout, connection quota, backpressure và queue nghiệp vụ;
- Registry/đóng tất cả accepted child trong quá trình graceful drain;
- Metrics exporter hoặc structured logging;
- Chính sách khi handler error hoặc session cleanup phát sinh exception.

`listen.closeFuture().sync()` trong main thread không phải là lời gọi chặn trong I/O EventLoop. Khi production shutdown, cần dừng accept, drain/close accepted children, dừng worker/business executors và giải phóng buffer/timer. Bản demo minh họa ownership của state, không phải một gateway production hoàn chỉnh.

## 9. Quản lý vòng đời và cleanup

Per-Channel state tồn tại cùng kết nối, nhưng không phải **mọi request** đều sống đúng bằng thời gian Channel. Khi Channel đóng, cần chủ động xử lý những tài nguyên đang gắn với session:

| Tài nguyên | Cleanup phù hợp |
|---|---|
| `Channel.attr(SESSION_KEY)` | `getAndSet(null)` và cleanup một lần |
| Timer/heartbeat | Hủy scheduled task, tránh callback sử dụng Channel đã đóng |
| Pending application requests | Cancel hoặc đánh dấu kết quả đến muộn không hợp lệ |
| Queue chứa `ByteBuf` do ứng dụng giữ | Release/cancel đúng quyền sở hữu |
| Registry `deviceId → Channel` | `remove(deviceId, channel)` để không xóa session mới |
| Gauge active connections | Chỉ giảm nếu Channel đã được đếm khi active |
| TLS/auth state | Không tái sử dụng session bảo mật từ kết nối cũ |
| Executor task đang chạy | Không chờ blocking trên EventLoop; áp chính sách hủy/timeout |

### 9.1. Cleanup phải idempotent

Một kết nối có thể nhận đồng thời nhiều lý do đóng: timeout, write failure, peer disconnect và server shutdown. Không giảm counter ở mọi nhánh `exceptionCaught`, timeout và `channelInactive`.

Một hướng thống nhất:

~~~java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    ctx.close(); // Không tự giảm active ở đây.
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    try {
        Session session = ctx.channel()
            .attr(SESSION_KEY).getAndSet(null);

        if (session != null) {
            cleanupOwnedResources(session);
        }
    } finally {
        ctx.fireChannelInactive();
    }
}
~~~

`cleanupOwnedResources` do ứng dụng xây dựng, nên ngắn, chịu được lỗi và không chặn I/O. `channelInactive` là đường cleanup phù hợp khi kết nối **đã active rồi chuyển inactive**; các lỗi xảy ra trước active vẫn phải được xử lý theo đường bootstrap/connect future hoặc callback quản lý việc tạo tài nguyên.

### 9.2. Session đóng rồi nhưng async task còn chạy

~~~text
T0: Channel A active, Session A được tạo
T1: channelRead → gửi việc nặng sang worker pool
T2: Channel A inactive, Session A bị xóa khỏi attribute
T3: Worker pool hoàn thành, cố ghi vào Channel A hoặc sửa Session A
~~~

Khi offload, cần sao chép input hoặc giữ reference hợp lệ, đồng thời kiểm tra **session identity** trước khi apply kết quả:

~~~java
Channel channel = ctx.channel();
Session expected = channel.attr(SESSION_KEY).get();
String safeInput = request; // String đã decode, bất biến.

try {
    workerPool.execute(() -> {
        Result result = runBlockingTask(safeInput);

        channel.eventLoop().execute(() -> {
            Session current = channel.attr(SESSION_KEY).get();

            if (!channel.isActive()
                    || current == null
                    || current != expected) {
                return; // Bỏ kết quả của phiên đã kết thúc.
            }

            current.recordResult();
            channel.writeAndFlush(encode(result));
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Queue đầy: từ chối/giảm tải theo protocol.
}
~~~

`workerPool`, `Result`, `runBlockingTask` và `encode` là ví dụ ứng dụng; đoạn này cần thêm xử lý exception, timeout, cancel, rejected task khi event loop shutdown và thứ tự phản hồi. Nếu công việc được offload dùng `ByteBuf`, không giữ trực tiếp input sau callback của `SimpleChannelInboundHandler<ByteBuf>` mà chưa `retain()` hoặc copy.

## 10. ByteBuf và codec: phân biệt state và tài nguyên tham chiếu

`ByteBuf` thường có reference counting. Dữ liệu nhận vào cũng có thể là một phần state đang chờ xử lý. Cần phân biệt:

- **Session metadata:** định danh/đếm request, thời gian, auth; thường là object Java.
- **Parser state:** buffer/chỉ số đang tích lũy một frame; thường thuộc **decoder theo Channel**.
- **Inbound message `ByteBuf`:** đối tượng payload được chuyển qua pipeline, có hợp đồng release.
- **Outbound `ByteBuf`:** message được chuyển giao cho Netty khi write, không release ngay sau `writeAndFlush`.

Ví dụ với `SimpleChannelInboundHandler<ByteBuf>`:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    // Nếu cần dùng payload sau callback, tạo bản copy độc lập
    // hoặc retain có hợp đồng ownership rõ.
    byte[] payload = ByteBufUtil.getBytes(msg);
    submitWork(payload);

    // Không release msg thủ công:
    // SimpleChannelInboundHandler auto-release theo mặc định.
}
~~~

`submitWork` là hàm ứng dụng. Với `ChannelInboundHandlerAdapter.channelRead(...)`, nếu handler **tiêu thụ** message thì phải release phù hợp, hoặc nếu chuyển tiếp thì gọi `ctx.fireChannelRead(msg)` để chuyển ownership theo pipeline.

### 10.1. Vì sao không share decoder state giữa Channel?

Giả sử decoder của giao thức length-prefix phải giữ 2 byte header của client A chờ 2 byte còn lại. Nếu dùng cùng một mutable buffer cho client A và B, có thể nối header A với payload B. Do đó, các decoder có cumulation/state như `ByteToMessageDecoder` cần instance riêng theo Channel; đừng đánh dấu `@Sharable` một cách tùy tiện.

Ngay cả khi native transport khác NIO, quy tắc state/ByteBuf ownership và reference counting vẫn như vậy.

## 11. Shared registry, quotas và backpressure

Shared state thường bao gồm quota hoặc tín hiệu nghẽn, không chỉ bộ đếm.

### 11.1. Giới hạn kết nối

Nếu dùng `AtomicInteger active` để giới hạn tổng kết nối:

~~~java
// Ví dụ atomic reservation giới hạn MAX_CONNECTIONS.
// Có thể dùng Semaphore hoặc CAS loop thích hợp.
while (true) {
    int current = active.get();

    if (current >= MAX_CONNECTIONS) {
        ctx.close();
        return;
    }

    if (active.compareAndSet(current, current + 1)) {
        break; // Đã giữ một quota slot.
    }
}
~~~

Tại đường đóng/khởi tạo thất bại, phải **release slot đúng một lần**. Không dùng:

~~~java
if (active.get() < MAX_CONNECTIONS) {
    active.incrementAndGet();
}
~~~

để bảo đảm quota, vì hai EventLoop có thể cùng đọc mức chưa chạm ngưỡng rồi cùng tăng vượt giới hạn.

Trong hệ thống thật, cần phân biệt **slot đã reserve** với **Channel đã active/authenticated**, quản lý cả quá trình chờ đăng ký và client chưa xác thực. Kết nối rất ngắn hoặc lỗi giữa chừng không được làm rò slot.

### 11.2. Backpressure: per-Channel và toàn hệ thống

`Channel.isWritable()` và `channelWritabilityChanged(...)` phản ánh trạng thái outbound theo cơ chế watermark. Đây là **state của từng Channel**, không phải cờ chung “toàn server có thể gửi”.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Cập nhật chính sách producer của Channel này.
    updateProducerForChannel(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerForChannel` là phương thức ứng dụng. Bên cạnh đó, toàn hệ thống cần giới hạn hàng đợi, memory, CPU, kết nối và tải database. Một client đọc chậm không nên khiến hàng đợi ứng dụng tăng vô hạn hoặc khóa mọi Channel khác.

### 11.3. Shared cache cần chính sách hết hạn và phân quyền

Nếu dùng cache chung để giảm chi phí lookup metadata thiết bị, không nên đặt token/session secret dạng mutable trong map mà nhiều client có thể truy cập sai key. Cache nên có giới hạn kích thước, TTL, phân quyền truy cập rõ, và không chứa trạng thái chỉ hợp lệ với một TCP/TLS connection nếu không chủ động xác lập semantics.

## 12. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử handler và state mà không cần socket thật. Mục tiêu quan trọng của bài là chứng minh **một handler dùng chung không làm state của các Channel bị trộn**, đồng thời các counter shared nhận đủ cập nhật.

Ví dụ JUnit 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.LongAdder;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class SharedHandlerStateTest {
    @ChannelHandler.Sharable
    static final class CountingHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        static final AttributeKey<Integer> PER_CHANNEL =
            AttributeKey.valueOf("test.shared-handler.per-channel-count");

        final LongAdder total = new LongAdder();

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.channel().attr(PER_CHANNEL).set(0);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            Integer previous = ctx.channel().attr(PER_CHANNEL).get();
            ctx.channel().attr(PER_CHANNEL).set(previous + 1);
            total.increment();

            // ByteBuf đầu vào tự release khi channelRead0 trả về.
        }
    }

    @Test
    void oneSharedHandlerKeepsIndependentChannelState() {
        CountingHandler shared = new CountingHandler();

        EmbeddedChannel first = new EmbeddedChannel(shared);
        EmbeddedChannel second = new EmbeddedChannel(shared);

        try {
            first.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {1})
            );
            first.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {2})
            );
            second.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {3})
            );

            assertEquals(
                2,
                first.attr(CountingHandler.PER_CHANNEL).get()
            );
            assertEquals(
                1,
                second.attr(CountingHandler.PER_CHANNEL).get()
            );
            assertEquals(3, shared.total.sum());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
~~~

Trong test:

- `CountingHandler shared` là **một instance**, được phép thêm vào hai pipeline nhờ `@Sharable`.
- `PER_CHANNEL` là một khóa chung nhưng giá trị được lưu riêng trên từng EmbeddedChannel.
- `LongAdder total` là shared state nên tổng được cập nhật cho cả ba message.
- Input là `ByteBuf` nhưng `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release; không thêm `msg.release()` trong `channelRead0`.
- Test sử dụng `EmbeddedChannel` để kiểm tra logic, **không** khẳng định đã kiểm thử đồng thời thật trên nhiều I/O thread.

### 12.1. Kiểm thử concurrency và lifecycle cần bổ sung

Một bộ test tốt nên có cả:

1. **Hai Channel cùng handler:** xác minh per-channel state không trộn.
2. **Nhiều EventLoop:** integration test nhiều TCP client đồng thời, kiểm tra shared counters và race.
3. **Đóng một Channel:** xóa state của Channel đó mà không xóa state của Channel khác.
4. **Task hoàn thành sau disconnect:** bỏ kết quả đến muộn, không write vào Channel đã đóng.
5. **Từ chối quá quota:** không vượt connection limit và không rò slot khi bind/registration/auth thất bại.
6. **Codec/ByteBuf:** frame chia mảnh, decode errors, reference count và leak trong đường exception.
7. **TLS:** không coi TCP active là authenticated; state chỉ chuyển sau handshake và xác thực thành công.

Kiểm thử bằng `EmbeddedChannel` phù hợp cho handler logic. Muốn chứng minh thread affinity, registration, accept, TCP half-close hoặc TLS end-to-end, cần thêm integration test với socket thật.

## 13. Ma trận lựa chọn mô hình state

| Tình huống | Cách bắt đầu phù hợp | Lý do |
|---|---|---|
| TCP protocol có parser/session phức tạp | Handler mới mỗi Channel | State dễ hiểu, vòng đời gắn chặt với kết nối |
| Một handler stateless xử lý message chung | `@Sharable` handler | Giảm instance thừa, cấu hình tập trung |
| Nhiều handler cần dùng cùng session | `Channel.attr(AttributeKey<Session>)` | Chia sẻ state **trong một Channel**, không trộn giữa Channel |
| Tổng số request toàn server | `LongAdder` | Nhiều EventLoop cập nhật đồng thời |
| Active connection count | `AtomicInteger` + lifecycle marker | Tăng/giảm đồng thời và tránh double cleanup |
| Registry thiết bị đang online | `ConcurrentHashMap` + conditional remove | Cần truy cập liên Channel và tránh reconnect race |
| Một device chỉ có một session online | Atomic map operation + policy | Bảo đảm semantics nhất quán khi nhiều login đồng thời |
| Tác vụ truy vấn DB blocking | Bounded worker pool, trả kết quả về owner | Tránh chặn EventLoop, kiểm soát queue |
| Parser tích lũy bytes | Decoder instance riêng mỗi Channel | Không trộn các đoạn frame giữa client |
| Buffer ngoài vòng callback | `retain/release` hoặc copy | Bảo toàn ownership và tránh leak |

## 14. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Thay đổi cần làm |
|---|---|---|
| Handler dùng chung chứa `String currentUserId` | Lẫn định danh giữa client, race | Đưa user ID vào Session theo Channel |
| Thêm `@Sharable` để ép handler được tái sử dụng | Không sửa được logic state không thread-safe | Thiết kế lại state/ownership trước khi annotate |
| Cùng một `ByteToMessageDecoder` cho nhiều Channel | Trộn state parse, cấu hình sai | Tạo decoder mới trong `ChannelInitializer` |
| `Session` đặt trong AttributeKey rồi coi mọi field thread-safe | Data race khi worker pool cùng sửa | Quy định owner executor hoặc dùng đồng bộ phù hợp |
| Shared `HashMap` không bảo vệ | Concurrent modification/lost update | `ConcurrentHashMap` và atomic operations |
| `check-then-increment` trên quota | Vượt giới hạn dưới tải đồng thời | CAS loop/semaphore và release đúng một lần |
| Mọi nhánh lỗi đều `active.decrementAndGet()` | Counter âm/double cleanup | Lifecycle marker, cleanup idempotent |
| Registry `remove(deviceId)` khi Channel cũ đóng | Xóa nhầm session mới | `remove(deviceId, oldChannel)` |
| `synchronized` quanh JDBC trong shared handler | Khóa chéo EventLoop, p99 cao | Offload và queue giới hạn |
| Callback của worker viết vào Session cũ | Race, use-after-close, lỗi nghiệp vụ | Check session identity trên owner executor |
| Giữ `ByteBuf` sau callback không retain | `IllegalReferenceCountException` hoặc leak | Copy/retain/release đúng hợp đồng |
| Cấu hình TLS handler dùng chung nhiều Channel | Sai state handshake | Tạo `SslHandler` riêng từng Channel |
| Dùng `volatile` cho cả trạng thái nhiều field | Không bảo đảm bất biến đa field | State machine/owner executor/atomic compound update |

## 15. Bài tập vận dụng

### Bài tập 1 — Phân loại state

Một gateway TCP có thông tin: `deviceId` đã xác thực, bộ đếm heartbeat của từng kết nối, tổng số request, registry online, cache cấu hình cảm biến, timeout request, decoder length-prefix. Hãy phân loại mỗi giá trị vào per-Channel, per-request hoặc shared; chọn nơi lưu và cách cleanup.

### Bài tập 2 — Sửa lỗi @Sharable

Cho code:

~~~java
@ChannelHandler.Sharable
final class BrokenHandler extends SimpleChannelInboundHandler<String> {
    String currentDevice;
    long requests;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        currentDevice = msg;
        requests++;
    }
}
~~~

Hãy đề xuất hai cách sửa:

1. **Không chia sẻ handler**: tạo mới mỗi Channel, đưa state vào field instance;
2. **Giữ handler dùng chung**: đưa `currentDevice` và per-Channel `requests` sang `Channel.attr(...)`, chỉ giữ shared metrics bằng `LongAdder` nếu thật sự cần.

Chỉ ra tại sao `volatile` không giải quyết việc một field được dùng cho nhiều thiết bị.

### Bài tập 3 — Race khi reconnect

Một client cũ của device X chưa xử lý `channelInactive` thì client mới đã đăng nhập và thay thế registry. Hãy phân tích sai sót của `online.remove("X")` và sửa bằng `online.remove("X", oldChannel)`. Nêu thêm yêu cầu xác thực và chính sách một hay nhiều kết nối cho cùng device.

### Bài tập 4 — Offload an toàn

Một handler nhận `ByteBuf` rồi chuyển truy vấn database sang worker pool. Client đóng kết nối trước khi DB phản hồi. Hãy viết pseudocode bảo đảm:

- Payload được copy hoặc retain đúng;
- DB queue có giới hạn và timeout;
- Kết quả được trả về owner executor;
- Session identity vẫn còn hợp lệ trước khi update;
- Mọi reference được release và mọi pending request được cleanup.

### Bài tập 5 — Kiểm thử nhiều Channel

Mở rộng test `SharedHandlerStateTest` để thêm 10 EmbeddedChannel, mỗi Channel nhận số message khác nhau. Xác minh tổng shared counter bằng tổng các per-channel counters; khi đóng một Channel, dữ liệu của Channel khác vẫn không thay đổi.

### Bài tập 6 — Quota toàn server

Thiết kế một giới hạn 1.000 kết nối active, chịu được nhiều boss/worker EventLoop cập nhật đồng thời. So sánh CAS-based counter với semaphore; trình bày cách đánh dấu slot đã reserve và bảo đảm release slot đúng một lần khi connect bị từ chối, auth timeout, Channel inactive hoặc shutdown.

## 16. Checklist thiết kế và tổng kết

- [ ] Đã xác định field nào thuộc per-Channel, per-request và shared state.
- [ ] Handler có mutable per-Channel fields được tạo mới cho từng Channel, trừ khi đã thiết kế state khác rõ ràng.
- [ ] Chỉ đánh dấu `@Sharable` cho handler thực sự an toàn khi dùng cùng instance ở nhiều pipeline.
- [ ] Không share decoder/parser/`SslHandler` có state của từng kết nối.
- [ ] Dùng `Channel.attr(AttributeKey)` khi cần gắn Session riêng nhưng chia sẻ handler hoặc chia sẻ state giữa các handler trong một Channel.
- [ ] Hiểu attribute atomic reference không tự biến nội dung Session thành thread-safe.
- [ ] Đã xác định owner EventLoop/executor cho mọi mutable state.
- [ ] Shared counters/maps/quotas dùng primitive đồng thời phù hợp; không check-then-act thiếu atomicity.
- [ ] Cleanup state, timer, queue, registry và connection slot theo đường idempotent.
- [ ] Bỏ kết quả async đến muộn nếu Channel/session đã inactive hoặc bị thay thế.
- [ ] Quản lý `ByteBuf` ownership, `retain()`/`release()` trong cả đường thành công và lỗi.
- [ ] Kiểm thử nhiều Channel bằng `EmbeddedChannel`, kiểm thử race/lifecycle bằng integration test.
- [ ] Không thực hiện blocking I/O trên `EventLoop`; có giới hạn queue, timeout và backpressure.

**Kết luận:** Trong Netty, **một Channel có state riêng** dù nhiều Channel có thể dùng chung `EventLoop` và thậm chí chung một `@Sharable` handler. Hãy đặt state phiên vào handler riêng hoặc `Channel.attr(...)`, đặt state toàn ứng dụng vào cấu trúc đồng thời phù hợp, và định nghĩa rõ luồng sở hữu cùng vòng đời cleanup. `@Sharable` chỉ đúng khi thiết kế đã an toàn; nó không bảo vệ state thay bạn. Quy tắc này giúp tránh trộn dữ liệu client, race condition, leak `ByteBuf` và nghẽn `EventLoop` khi hệ thống mở rộng.
