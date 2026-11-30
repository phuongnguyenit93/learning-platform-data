# @Sharable và điều kiện an toàn khi dùng một handler cho nhiều Pipeline

> **Chương:** Thiết kế Handler  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một TCP server có thể phục vụ hàng nghìn Channel, mỗi Channel lại có `ChannelPipeline` riêng. Netty cho phép **cùng một instance `ChannelHandler` được gắn vào nhiều pipeline** khi handler đó được thiết kế để tái sử dụng an toàn. Cơ chế thể hiện ý định này là annotation **`@ChannelHandler.Sharable`**, thường được viết ngắn thành **`@Sharable`**.

Tuy nhiên, `@Sharable` **không biến mã có race condition thành mã thread-safe**. Nó là một hợp đồng do lập trình viên chịu trách nhiệm: một handler chia sẻ phải giữ đúng trạng thái của từng kết nối, bảo toàn thứ tự sự kiện, không truy cập bộ đệm sau khi giải phóng, và chịu được callback từ các EventLoop khác nhau. Bài học này chỉ ra lúc nào nên chia sẻ, lúc nào phải tạo instance mới, cùng cách chứng minh lựa chọn bằng kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dùng chung một instance handler** với **tạo handler riêng cho từng Channel**.
2. Giải thích ý nghĩa của `@ChannelHandler.Sharable`, `ChannelHandlerAdapter.isSharable()` và giới hạn của annotation.
3. Nhận diện state không an toàn: field mutable theo connection, `ByteBuf` dùng lại, `ChannelHandlerContext` lưu chung và collaborator không thread-safe.
4. Áp dụng ba kiểu thiết kế an toàn: **stateless**, **shared state thread-safe** và **per-Channel state**.
5. Hiểu vì sao `ChannelInitializer` có thể dùng chung, trong khi các decoder có trạng thái như `ByteToMessageDecoder` phải được tạo mới cho từng pipeline.
6. Thiết kế vòng đời `handlerAdded`/`handlerRemoved`, chuyển tiếp event và ownership của `ByteBuf` trong một handler chia sẻ.
7. Viết kiểm thử `EmbeddedChannel` với cùng handler trên hai pipeline, và biết vì sao test đó chưa thay thế stress test đa luồng.

## 2. @Sharable có nghĩa là gì?

Trong Netty 4.x, annotation được khai báo dưới dạng `ChannelHandler.Sharable`. Nó chỉ ra rằng **cùng một instance handler** có thể được thêm vào một hoặc nhiều `ChannelPipeline` mà không tạo race condition do việc chia sẻ đó.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable
final class TraceHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Active channel: " + ctx.channel().id());
        ctx.fireChannelActive();
    }
}
~~~

Handler trên **không lưu state của một Channel nào vào field**. Mỗi callback nhận `ctx` của đúng Channel đang được xử lý. Do đó cùng một `TraceHandler` có thể được gắn vào pipeline của nhiều Channel khi việc ghi log được sử dụng phù hợp với yêu cầu ứng dụng.

**Ba điều cần phân biệt:**

| Khái niệm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| `@Sharable` | Nhà phát triển tuyên bố instance handler có thể dùng trên nhiều pipeline an toàn. | Annotation **không tự đồng bộ hóa** field hay bảo vệ các đối tượng được tham chiếu. |
| `handler.isSharable()` (với `ChannelHandlerAdapter`) | Trả về trạng thái sharable dựa trên annotation của class. | `true` **không phải bằng chứng** mã không có race condition. |
| `ChannelHandlerContext` | Context đại diện cho **một vị trí handler trong một pipeline**. | Không thể lưu một `ctx` vào field chung rồi giả định nó đại diện cho mọi Channel. |

Javadoc mô tả annotation này như một **chỉ dấu/hợp đồng tài liệu**. Netty cũng có kiểm tra việc thêm lặp lại với những loại handler adapter nhất định: cùng instance **không được đánh dấu sharable** có thể bị từ chối khi thêm vào nhiều pipeline. Việc qua được kiểm tra của Netty chỉ nói rằng bạn đã khai báo chia sẻ, **không phải** hệ thống tự chứng minh thread safety.

### Vì sao lại cần chia sẻ handler?

Các ví dụ phù hợp là **logger không giữ state theo connection**, **metric tổng hợp an toàn luồng**, **rule validator chỉ đọc**, hoặc **handler nghiệp vụ thuần hàm** sử dụng các dependency immutable/thread-safe. Chia sẻ có thể giảm số object và đơn giản hóa cấu hình khi một server có nhiều kết nối.

Nhưng tạo mới một handler nhỏ cho từng Channel cũng thường rất rẻ so với chi phí kết nối và bộ đệm. **Đừng chọn `@Sharable` chỉ để tối ưu cấp phát trước khi đo.** Nếu handler sở hữu state riêng của từng kết nối, việc tạo instance mới thường đơn giản và an toàn hơn.

## 3. Vì sao một handler có thể bị gọi đồng thời?

Một `EventLoop` thường xử lý các callback I/O của những Channel được gán cho nó theo thứ tự, nhưng **nhiều EventLoop cùng hoạt động trên nhiều thread**. Khi một instance handler được gắn vào nhiều pipeline, các thread này có thể gọi **cùng object** gần như đồng thời.

~~~mermaid
flowchart TB
    S["SharedHandler instance<br/>@Sharable"]
    E1["EventLoop thread A"] --> C1["Channel A / Pipeline A"]
    E2["EventLoop thread B"] --> C2["Channel B / Pipeline B"]
    E3["EventLoop thread C"] --> C3["Channel C / Pipeline C"]
    C1 --> S
    C2 --> S
    C3 --> S
    S --> X["Mọi field và collaborator chung<br/>có thể được nhiều thread chạm tới"]
~~~

**Điểm mấu chốt:** `EventLoop` giúp tuần tự hóa các sự kiện **trong phạm vi Channel/handler executor tương ứng**; nó **không** đảm bảo callback trên mọi Channel dùng chung handler chạy trên cùng một thread. Ngoài ra, handler có thể được gán cho một `EventExecutorGroup` riêng, hoặc callback bất đồng bộ có thể chạy trong một executor ứng dụng.

| Tình huống | Rủi ro |
| --- | --- |
| Hai Channel dùng cùng handler, nằm trên **hai EventLoop khác nhau** | Hai thread có thể đồng thời đọc/ghi field của handler. |
| Hai Channel cùng EventLoop | Có thể không chạy song song trên cùng thread, nhưng **state của hai kết nối vẫn bị trộn** nếu lưu vào field chung. |
| Callback handler được offload sang `EventExecutorGroup` | Cần xem executor thực tế và state được truy cập từ các thread nào. |
| Worker thread xử lý bất đồng bộ rồi cập nhật field handler | Truy cập đồng thời với EventLoop nếu không có cơ chế bảo vệ thích hợp. |
| Handler có field tham chiếu đến cache hoặc service chung | Đối tượng cộng tác cũng phải an toàn khi bị gọi đồng thời. |

Lỗi có thể là **data race** (đọc/ghi không an toàn), **logical race** (request của A dùng state của B), mất thứ tự xử lý, leak `ByteBuf` hoặc phản hồi gửi nhầm Channel. Việc chỉ thêm `volatile` hoặc `AtomicInteger` không thể giải quyết mọi lỗi logic này.

## 4. Anti-pattern: một field lưu state của mọi kết nối

Ví dụ nguy hiểm:

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable // SAI: class này không thực sự sharable.
final class UnsafeAuthHandler extends ChannelInboundHandlerAdapter {
    private String currentUser; // State đang thuộc về Channel nào?

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        currentUser = resolveUser(msg); // Giả định hàm do ứng dụng cung cấp.
        ctx.fireChannelRead(msg);
    }
}
~~~

Giả sử Channel A gửi message của Alice, rồi Channel B gửi message của Bob. Field `currentUser` bị ghi đè thành Bob; callback sau của A có thể nhìn thấy Bob dù không có race dữ liệu rõ ràng ở runtime. Nếu hai EventLoop chạy song song, còn có race trên việc đọc/ghi `currentUser`.

**Sai lầm tương tự:**

~~~java
@ChannelHandler.Sharable
final class UnsafeStatefulHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf pendingFrame;       // Buffer của client nào?
    private ChannelHandlerContext ctx;  // Context của Channel nào?
    private int requestSequence;        // Sequence của kết nối nào?
    private boolean authenticated;      // Trạng thái xác thực của ai?
}
~~~

Đây là đoạn minh họa **thiết kế sai**, không phải handler cần mang vào production. Cả `ByteBuf`, `ctx`, sequence và auth state đều nên thuộc **mỗi Channel** hoặc **mỗi request** nếu ngữ nghĩa của chúng mang tính kết nối/request.

### Sửa theo hướng đơn giản: mỗi Channel một instance

~~~java
final class PerChannelAuthHandler extends ChannelInboundHandlerAdapter {
    private boolean authenticated;
    private String currentUser;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Kiểm tra message, cập nhật state riêng cho Channel này.
        // Trong ứng dụng thật phải cài validate/authorization tương ứng.
        ctx.fireChannelRead(msg);
    }
}

// Trong ChannelInitializer cho MỖI child Channel:
ch.pipeline().addLast("auth", new PerChannelAuthHandler());
~~~

Class trên **không** đánh dấu `@Sharable`; mỗi pipeline tạo một instance, vì vậy các field có thể lưu state kết nối với điều kiện chỉ được cập nhật theo đúng executor và vòng đời handler. Nếu worker bên ngoài cũng cập nhật field, bạn vẫn phải xử lý đồng bộ hóa hoặc chuyển update về `ctx.executor()`.

## 5. Ba kiểu thiết kế có thể chia sẻ an toàn

| Mẫu | Ví dụ | Điều kiện |
| --- | --- | --- |
| **Stateless / immutable handler** | Quy tắc kiểm tra header chỉ đọc, handler uppercase `String`, router dùng config immutable. | Không lưu state request/channel trong field; mọi dependency có thể dùng chung an toàn. |
| **Shared aggregate state an toàn luồng** | Tổng số bản tin toàn server bằng `LongAdder`; bộ đếm lỗi bằng `AtomicLong`. | Mục tiêu thực sự là dữ liệu **toàn cục** và cập nhật đúng concurrency semantics. |
| **Per-Channel state tách khỏi shared instance** | `Channel.attr(AttributeKey<T>)`, state trong object thuộc từng Channel. | Mỗi Channel có state riêng, lifecycle cleanup rõ ràng, không trộn session. |

**Không có mẫu "cứ gắn annotation rồi Netty tự khóa lại".** Nếu chưa chứng minh được ba mẫu trên, tạo handler mới cho mỗi pipeline sẽ ít rủi ro hơn.

### Mẫu A — một handler stateless dùng chung

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.Locale;

@ChannelHandler.Sharable
final class SharedUppercaseHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        // Chỉ dùng biến local và ctx của callback hiện tại.
        String response = "ACK:" + line.toUpperCase(Locale.ROOT) + "\n";
        ctx.writeAndFlush(response);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Channel " + ctx.channel().id()
                + " failed: " + cause);
        ctx.close();
    }
}
~~~

`String` immutable; `line` và `response` chỉ tồn tại trong callback, còn `ctx` là tham số của context hiện tại. Handler không giữ bất kỳ mutable field dùng chung nào. Do đó cùng instance `SharedUppercaseHandler` có thể xử lý nhiều Channel đồng thời.

Lưu ý `SimpleChannelInboundHandler<I>` **tự giải phóng message inbound được chấp nhận theo mặc định** sau callback; với `String`, release không làm gì vì `String` không reference-counted. Nếu đổi `I` thành `ByteBuf`, phải xem lại ownership trước khi forward hoặc write.

### Mẫu B — tổng số message của toàn ứng dụng

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
final class SharedMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder messages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages.increment();
        ctx.fireChannelRead(msg);
    }

    long totalMessages() {
        return messages.sum();
    }
}
~~~

`LongAdder` hỗ trợ nhiều thread cập nhật hiệu quả trong trường hợp contention. Tuy nhiên, `sum()` là **ảnh chụp thống kê gần đúng trong lúc có cập nhật đồng thời**, không phải giao dịch tuyến tính hóa với tất cả callback đang chạy. Nếu cần đếm chính xác cùng một thời điểm với yêu cầu nghiệp vụ, cần cơ chế đồng bộ/đồng thuận phù hợp.

Handler này đếm **message sau vị trí được gắn**, không đếm chính xác số byte trên wire; codec phía trước có thể chia/gộp message. Không dùng một `long` thông thường với `++` nếu handler được chia sẻ qua nhiều EventLoop.

### Mẫu C — state thuộc mỗi Channel qua AttributeKey

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;

import java.util.concurrent.atomic.AtomicLong;

@ChannelHandler.Sharable
final class SharedPerChannelBytes extends ChannelInboundHandlerAdapter {
    private static final AttributeKey<AtomicLong> RECEIVED_BYTES =
        AttributeKey.valueOf(SharedPerChannelBytes.class, "receivedBytes");

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        // Mỗi Channel có một Attribute map riêng.
        ctx.channel().attr(RECEIVED_BYTES).set(new AtomicLong());
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            AtomicLong count = ctx.channel().attr(RECEIVED_BYTES).get();
            if (count != null) {
                count.addAndGet(((ByteBuf) msg).readableBytes());
            }
        }
        ctx.fireChannelRead(msg); // Không tiêu thụ hoặc release msg.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        AtomicLong count = ctx.channel().attr(RECEIVED_BYTES).get();
        System.out.println("Channel " + ctx.channel().id()
            + " received bytes = " + (count == null ? 0 : count.get()));
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        ctx.channel().attr(RECEIVED_BYTES).set(null);
    }
}
~~~

Ở đây **`RECEIVED_BYTES` là khóa chia sẻ**, còn **giá trị `AtomicLong` nằm trong từng Channel**. Hai Channel khác nhau không chia sẻ object bộ đếm. `handlerAdded` và `handlerRemoved` chạy cho từng vị trí context, nên là nơi thuận tiện để tạo và dọn state gắn với handler đó.

**Điều kiện của ví dụ:** chỉ đặt một `SharedPerChannelBytes` vào **một vị trí trong mỗi Channel**. Nếu cùng handler xuất hiện hai lần trên **cùng Channel** với cùng `AttributeKey`, hai context sẽ vô tình dùng chung và ghi đè state; khi đó cần một chiến lược lưu state theo context, hoặc tách thành hai handler khác nhau.

`Attribute` có API truy cập an toàn giữa các thread, nhưng **object mutable bên trong** vẫn cần chính sách đồng bộ riêng. Ví dụ dùng `AtomicLong` để việc cập nhật từ các thread khác nhau được an toàn; nếu lưu một `HashMap` rồi truy cập đồng thời, việc được đặt trong `Channel.attr(...)` không khiến HashMap tự thread-safe.

## 6. Cẩn thận với shared state được truyền qua constructor

Một handler có thể **không có mutable field trực tiếp** nhưng vẫn không sharable nếu dependency nó giữ không an toàn:

~~~java
// Không an toàn nếu cache là java.util.HashMap có nhiều thread cùng ghi.
@ChannelHandler.Sharable
final class UnsafeCacheHandler extends ChannelInboundHandlerAdapter {
    private final Map<String, Session> cache;

    UnsafeCacheHandler(Map<String, Session> cache) {
        this.cache = cache;
    }

    // Các callback gọi cache.put(...) từ nhiều EventLoop là không an toàn.
}
~~~

**`final` chỉ bảo vệ việc gán lại tham chiếu**, không biến đối tượng `cache` thành immutable. Khi cần dùng shared dependency, lựa chọn phù hợp gồm:

- Dependency thật sự **immutable**, chỉ đọc sau khi khởi tạo hoàn tất.
- Container/service đã cam kết **thread-safe** và hợp đồng sử dụng đúng mục đích.
- Cấu trúc concurrent như `ConcurrentHashMap` kết hợp các thao tác nguyên tử phù hợp.
- Một actor/executor chủ quản duy nhất nhận message và quản lý shared state, thay vì các handler sửa trực tiếp.

Ngay cả với `ConcurrentHashMap`, một chuỗi `get → kiểm tra → put` không tự là giao dịch nguyên tử; có thể phải dùng `computeIfAbsent` hoặc cơ chế khóa khi nhiều field phải thay đổi cùng nhau.

## 7. @Sharable không phải thuộc tính của Pipeline

Một `Channel` thường sở hữu một `ChannelPipeline` riêng. Khi reuse handler, chỉ có **instance handler** được chia sẻ; `ChannelPipeline` và `ChannelHandlerContext` vẫn khác nhau cho từng Channel.

~~~text
Channel A -> Pipeline A -> Context A1 -> SharedHandler instance X
                         Context A2 -> Decoder riêng của A

Channel B -> Pipeline B -> Context B1 -> SharedHandler instance X
                         Context B2 -> Decoder riêng của B
~~~

**Ba quy tắc thực tế:**

1. Không lưu `ctx` của Channel cuối cùng vào field của handler chia sẻ. Mỗi callback sử dụng `ctx` nhận được làm tham số.
2. Không lưu `ByteBuf`, chuỗi request đang decode, trạng thái auth hoặc outbound pending của một Channel vào field chung.
3. Không dùng cùng instance handler thiếu `@Sharable` trên nhiều pipeline, dù class có vẻ đơn giản: việc reuse này vi phạm hợp đồng mà Netty công bố và có thể bị kiểm tra multiplicity từ chối.

### Việc cùng instance nằm nhiều lần trong một pipeline

`@Sharable` cho phép tái sử dụng instance, nhưng **không bảo đảm** cùng một handler xuất hiện nhiều lần trong **một pipeline** sẽ có ngữ nghĩa ứng dụng đúng: hai context có thể cùng quan sát một event hoặc tranh chấp state theo Channel. Trường hợp đó cần thiết kế vị trí, thứ tự và ownership rất rõ; mặc định hãy **một vai trò handler ở một vị trí mỗi Channel**.

## 8. ChannelInitializer là ngoại lệ quan trọng

`ChannelInitializer<C>` trong Netty được đánh dấu **`@Sharable`** bởi framework và thường dùng làm `ServerBootstrap.childHandler(...)` để tạo pipeline cho từng accepted Channel. Việc **chia sẻ initializer** không có nghĩa mọi handler mà nó thêm cũng được phép chia sẻ.

~~~java
// Tạo đúng MỘT handler nghiệp vụ stateless, có @Sharable.
final SharedUppercaseHandler sharedBusiness = new SharedUppercaseHandler();

ChannelInitializer<SocketChannel> initializer =
    new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                // Frame decoder tích lũy dữ liệu => MỚI cho mỗi Channel.
                .addLast("frame", new LineBasedFrameDecoder(4096))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                // Cùng instance business trên MỌI Channel.
                .addLast("business", sharedBusiness);
        }
    };

ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(initializer);
~~~

Đoạn này là phần cấu hình: cần import các class Netty và `StandardCharsets`, khởi tạo `bossGroup`/`workerGroup` tương thích transport, rồi bind trong ứng dụng. Bản thân `initializer` dùng chung, nhưng mỗi lần `initChannel` chạy, **một `LineBasedFrameDecoder` mới** và các codec khác được tạo cho Channel mới; riêng `sharedBusiness` stateless mới được tái sử dụng.

**Nguy hiểm:** ghi một field `currentChannel` hoặc `currentPipeline` vào subclass `ChannelInitializer` rồi tham chiếu nó ở lần khởi tạo khác. Initializer được gọi cho nhiều Channel; mọi mutable field tùy biến trong initializer cũng cần an toàn khi callback concurrent.

## 9. Các handler/codec không nên chia sẻ

Không quyết định theo việc handler thuộc nhóm inbound hay outbound. Hãy xem **nó lưu state gì** và **Javadoc của class cụ thể**.

| Thành phần | Có nên dùng cùng instance nhiều Channel? | Giải thích |
| --- | --- | --- |
| `SharedUppercaseHandler` trong bài | **Có** | Stateless, xử lý `String` immutable, chỉ dùng biến local và `ctx` hiện tại. |
| `SharedMetricsHandler` trong bài | **Có** | Tổng số message là shared aggregate; dùng `LongAdder` thread-safe. |
| `SharedPerChannelBytes` trong bài | **Có, theo điều kiện đã nêu** | Handler stateless đối với kết nối; state nằm trên mỗi Channel. |
| `ChannelInitializer` | **Có**, theo hợp đồng của Netty | Framework thiết kế để initializer được dùng cho nhiều Channel; `initChannel` vẫn phải an toàn. |
| `ByteToMessageDecoder` và các subclass như `LineBasedFrameDecoder` | **Không** | Có bộ đệm tích lũy và trạng thái giải mã theo luồng byte; Javadoc nói rõ **không đánh dấu subclass là `@Sharable`**. |
| `ReplayingDecoder` | **Không** | Là decoder có trạng thái replay/cumulation; không dùng chung các luồng byte khác nhau. |
| `SslHandler` | **Không chia sẻ giữa các kết nối** | Trạng thái handshake/TLS engine, session và I/O thuộc từng Channel; tạo từ `SslContext` cho Channel tương ứng. |
| Handler xác thực giữ field `currentUser` | **Không** | Session/auth state thuộc từng kết nối. |
| Handler giữ `ByteBuf` chờ đủ frame | **Không**, trừ khi được viết lại để cô lập state từng Channel và chứng minh an toàn | Dễ trộn byte của A/B và sai reference count. |
| Handler third-party bất kỳ | **Chỉ khi tài liệu/thiết kế xác nhận** | Đừng đoán từ tên class, interface hoặc việc chạy ổn trong một test. |

Đặc biệt, constructor `ByteToMessageDecoder` trong Netty có bảo vệ chống subclass bị đánh dấu sharable. **Đừng thêm annotation để né lỗi “handler không sharable”**; phải **tạo decoder mới cho mỗi Channel** như ví dụ ở phần trước.

Đối với TLS, thứ thường chia sẻ là **`SslContext`** hoặc cấu hình TLS bất biến, còn `SslHandler`/`SSLEngine` được tạo riêng cho từng kết nối theo chính sách server/client. Không nhầm TLS context factory với handler giữ trạng thái handshake.

## 10. ByteBuf, reference counting và async callback

`@Sharable` không thay đổi hợp đồng ownership của `ByteBuf`. Một shared handler vẫn có thể leak hoặc dùng buffer đã release nếu giữ sai tham chiếu.

| Tình huống | Cách xử lý đúng |
| --- | --- |
| Handler chỉ quan sát rồi forward `ByteBuf` | `ctx.fireChannelRead(msg)`; không release sau khi đã giao message cho handler tiếp. |
| Handler tiêu thụ `ByteBuf` và không forward | Release chính xác một lần trong `finally` hoặc dùng handler tự release phù hợp. |
| `SimpleChannelInboundHandler<ByteBuf>` echo lại chính buffer | `ctx.writeAndFlush(msg.retain())` để outbound giữ một reference khi inbound auto-release. |
| Async worker cần dùng dữ liệu sau callback | Sao chép dữ liệu hoặc `retain` có chủ đích, rồi release trong mọi nhánh thành công/lỗi/hủy. |
| Outbound handler từ chối message | Release message còn sở hữu và hoàn tất `ChannelPromise` thất bại, không để future treo. |

Ví dụ shared handler echo `ByteBuf` đúng ownership:

~~~java
@ChannelHandler.Sharable
final class SharedByteBufEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Đang nhận một ByteBuf của đúng Channel, không giữ trong field.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

`SimpleChannelInboundHandler` mặc định auto-release inbound message sau `channelRead0`. `retain()` cấp một reference cho đường outbound. Handler không giữ `msg` trong field, vì vậy việc cùng instance xử lý nhiều Channel không tự làm lẫn ownership, nhưng bạn vẫn phải thiết kế error path và kiểm tra write failure.

**Anti-pattern async:**

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> process(msg)); // SAI nếu không retain/copy.
    // Sau callback, auto-release có thể khiến worker dùng ByteBuf đã giải phóng.
}
~~~

**Một phiên bản an toàn hơn cho dữ liệu nhỏ, có giới hạn kích thước:**

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 8192) {
        ctx.close();
        return;
    }
    byte[] input = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), input); // Bản sao độc lập.

    try {
        workerPool.execute(() -> {
            String answer = calculate(input); // Do ứng dụng tự cài.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(answer); // Cần outbound StringEncoder.
                }
            });
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.fireExceptionCaught(rejected);
    }
}
~~~

Đây là **đoạn callback minh họa**, với `workerPool`, `calculate(...)`, encoder và chính sách giới hạn queue do ứng dụng cung cấp. Sao chép loại bỏ nhu cầu giữ reference `ByteBuf` trên worker, **không** loại bỏ rủi ro hàng đợi tác vụ phình ra. Khi callback bất đồng bộ hoàn tất, phải kiểm tra Channel còn hợp lệ, xử lý lỗi và tôn trọng giới hạn outbound/backpressure.

## 11. Không bao giờ cache ChannelHandlerContext toàn cục theo kiểu "last ctx"

Ví dụ sai khi chia sẻ handler:

~~~java
@ChannelHandler.Sharable
final class UnsafeBroadcastHandler extends ChannelInboundHandlerAdapter {
    private ChannelHandlerContext lastCtx;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        lastCtx = ctx; // Mỗi client mới ghi đè context trước.
        ctx.fireChannelActive();
    }

    void sendToLast(String text) {
        lastCtx.writeAndFlush(text); // Gửi nhầm Channel, có thể đã đóng.
    }
}
~~~

Trong một shared handler, field `lastCtx` không có ý nghĩa ổn định: nếu client B đến sau client A, response của A có thể bị gửi sang B. Dùng các cách sau tùy bài toán:

- **Response theo request:** sử dụng chính `ctx` nhận ở callback; nếu async, giữ `ctx` **trong closure của riêng request**, không trong field singleton, và kiểm tra lifecycle lúc hoàn tất.
- **Broadcast có chủ đích:** quản lý `ChannelGroup` chứa những Channel đã đăng ký và thuộc phạm vi ứng dụng, gửi tới các Channel phù hợp, xử lý write failures.
- **Route theo session:** quản lý registry dùng cấu trúc concurrent/actor với khóa session và lifecycle cleanup rõ ràng, không dùng một field “ctx cuối cùng”.

`ChannelHandlerContext` không phải lỗi tự thân khi giữ tham chiếu; vấn đề là **phạm vi sở hữu và vòng đời**. Closure của một request có thể giữ đúng ctx đến khi hoàn thành, nhưng phải ngừng hoặc cancel công việc khi Channel đóng, tránh giữ hàng nghìn Channel đã chết trong queue.

## 12. Vòng đời handlerAdded và handlerRemoved khi dùng chung

`handlerAdded(ctx)` và `handlerRemoved(ctx)` là callback cho **mỗi vị trí handler trong mỗi pipeline**, không phải constructor/destructor của shared handler instance. Một shared instance có thể nhận nhiều lần `handlerAdded` từ nhiều Channel trong suốt vòng đời của nó.

~~~mermaid
flowchart LR
    S["Một SharedHandler instance"]
    S --> A["Pipeline A: handlerAdded(ctxA)"]
    S --> B["Pipeline B: handlerAdded(ctxB)"]
    A --> AC["A nhận events"]
    B --> BC["B nhận events"]
    AC --> AR["Pipeline A: handlerRemoved(ctxA)"]
    BC --> BR["Pipeline B: handlerRemoved(ctxB)"]
    AR --> R["SharedHandler instance vẫn sống<br/>cho các pipeline khác"]
    BR --> R
~~~

**Không làm việc sau trong `handlerRemoved(ctxA)`:** đóng một shared database client, đóng global metrics exporter, hủy scheduler dùng chung của tất cả Channel hoặc gán trạng thái `closed=true` khiến callback từ B bị từ chối. Nếu tài nguyên thuộc **instance chia sẻ**, quản lý nó bằng owner ứng dụng và shutdown riêng sau khi mọi consumer ngừng dùng.

Ngược lại, nếu handler tạo state/timer **riêng cho ctxA**, phải dọn đúng phần đó khi ctxA bị remove hoặc Channel tương ứng đóng. Cleanup nên **idempotent** để hai đường `channelInactive`/`handlerRemoved` không giải phóng cùng ByteBuf hoặc hủy hai lần một tài nguyên không cho phép.

Với callback `channelRegistered`, `channelUnregistered`, `channelActive`, `channelInactive`, `userEventTriggered` và `channelWritabilityChanged`, một handler dùng adapter nên forward bằng `ctx.fire...` khi chưa xử lý triệt để. Việc gắn `@Sharable` **không thay đổi** hướng inbound/outbound.

## 13. Chia sẻ handler và backpressure

Khi nhiều client dùng chung một handler nghiệp vụ, **mọi client vẫn có outbound buffer và trạng thái writable riêng**. Không dùng field `private boolean paused` trong singleton để điều tiết tất cả kết nối nếu chính sách là **theo từng Channel**.

~~~java
@ChannelHandler.Sharable
final class PerChannelFlowGate extends ChannelInboundHandlerAdapter {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        boolean writable = ctx.channel().isWritable();
        ctx.channel().config().setAutoRead(writable);
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

Đây là **chính sách minh họa**, không phải backpressure hoàn chỉnh: tắt toàn bộ đọc có thể làm giao thức không nhận được ACK/control message cần thiết và gây deadlock ở tầng ứng dụng. Trong hệ thống thực, cần chọn ngưỡng, ưu tiên control frames, giới hạn queue nghiệp vụ, timeout và cơ chế bật lại phù hợp.

**Không chia sẻ những bộ đệm pending giữa các Channel.** `Channel.isWritable()` mô tả khả năng ghi **của Channel tương ứng**, không phải tổng lượng tải của shared handler. Các giới hạn toàn cục (memory budget, số request đang xử lý) có thể tồn tại ở một component dùng chung nhưng chúng phải được thiết kế thread-safe và có chính sách fairness.

## 14. Ví dụ hoàn chỉnh: một business handler cho nhiều TCP Pipeline

Đoạn sau dùng **Netty 4.2, Java 17 và transport NIO**. Nó tạo đúng một instance `SharedUppercaseHandler`, nhưng mỗi accepted Channel có `LineBasedFrameDecoder` mới để giữ trạng thái frame tách biệt.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class SharableTcpServer {
    @ChannelHandler.Sharable
    static final class Business extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK:" + line.toUpperCase(Locale.ROOT) + "\n");
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel failed: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());
        Business sharedBusiness = new Business(); // TẠO MỘT LẦN.

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", sharedBusiness);
                    }
                });

            // Chờ chỉ ở main/lifecycle thread, không trong EventLoop callback.
            Channel listener = bootstrap.bind(9003)
                .syncUninterruptibly().channel();
            System.out.println("TCP server listening on :9003");
            listener.closeFuture().syncUninterruptibly();
        } finally {
            io.netty.util.concurrent.Future<?> workerDone =
                workers.shutdownGracefully();
            io.netty.util.concurrent.Future<?> bossDone =
                boss.shutdownGracefully();
            try {
                workerDone.syncUninterruptibly();
            } finally {
                bossDone.syncUninterruptibly();
            }
        }
    }
}
~~~

**Thử bằng TCP client:**

~~~bash
# Chạy server sau khi cấu hình Netty dependencies thích hợp.
# Tại terminal khác:
printf 'alice\n' | nc 127.0.0.1 9003
# Kết quả kỳ vọng: ACK:ALICE
~~~

Tùy phiên bản `nc`, client có thể tiếp tục chờ sau khi hiển thị phản hồi. Ứng dụng thật cần chính sách timeout, quản lý số kết nối, xử lý TLS và graceful drain trước khi dừng group. Việc chia sẻ handler **không** tự làm thay đổi những yêu cầu đó.

### Diễn giải vì sao mã trên an toàn để chia sẻ

1. `Business` không có field mutable dùng chung; mỗi callback chỉ có `String line`, `String response` và `ctx` của Channel hiện tại.
2. `SharedBusiness` được thêm vào nhiều child pipeline nhưng luôn tạo **context riêng** theo từng Channel.
3. `LineBasedFrameDecoder` tạo **mới mỗi Channel**, vì nó tích lũy byte đang chờ dấu kết thúc dòng và không được chia sẻ.
4. `StringEncoder` nằm **trước business** để outbound từ `ctx.writeAndFlush(String)` đi ngược qua encoder; mỗi child được cấu hình codec riêng cho sự đơn giản.
5. `SimpleChannelInboundHandler<String>` tiêu thụ inbound String; không cần giữ reference của `ByteBuf` qua callback vì decoder đã xử lý chuyển đổi.
6. Owner của ứng dụng shutdown EventLoopGroup sau khi listener ngừng hoạt động; business handler không tự shutdown group dùng chung.

## 15. Kiểm thử hai Pipeline với cùng handler qua EmbeddedChannel

`EmbeddedChannel` phù hợp để chứng minh **một handler cùng instance có thể gắn và xử lý dữ liệu độc lập trên hai pipeline** mà không cần mở TCP socket. Nó cũng giúp phát hiện lỗi encoder đặt sai hướng hoặc reference counting sai.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class SharableHandlerSmokeTest {
    @ChannelHandler.Sharable
    static final class Uppercase extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK:" + line.toUpperCase(Locale.ROOT) + "\n");
        }
    }

    static EmbeddedChannel newChannel(Uppercase shared) {
        return new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            shared // CHÍNH CÙNG MỘT INSTANCE ở cả hai pipeline.
        );
    }

    static void send(EmbeddedChannel ch, String text) {
        ch.writeInbound(Unpooled.copiedBuffer(text, StandardCharsets.UTF_8));
    }

    static void expect(EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        if (out == null) throw new AssertionError("Missing outbound");
        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError("Expected " + expected + ", got " + actual);
            }
        } finally {
            out.release(); // Test sở hữu ByteBuf do readOutbound() trả về.
        }
    }

    public static void main(String[] args) {
        Uppercase shared = new Uppercase();
        EmbeddedChannel a = newChannel(shared);
        EmbeddedChannel b = newChannel(shared);

        try {
            send(a, "al");     // Frame của A chưa đủ.
            send(b, "bob\n");  // B đã có frame hoàn chỉnh.
            expect(b, "ACK:BOB\n");

            Object premature = a.readOutbound();
            if (premature != null) {
                ReferenceCountUtil.release(premature);
                throw new AssertionError("A đã phản hồi khi chưa đủ frame");
            }
            send(a, "ice\n");  // A mới hoàn tất.
            expect(a, "ACK:ALICE\n");

            send(b, "carol\n");
            expect(b, "ACK:CAROL\n");
            System.out.println("Hai Pipeline dùng chung handler: PASS");
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Ý nghĩa test:** hai Channel có decoder riêng và handler business chung; B gửi dữ liệu hoàn chỉnh khi A mới gửi một nửa frame, nhưng kết quả vẫn đúng theo từng Channel. Mỗi outbound `ByteBuf` được test `release()` trong `finally`.

**Giới hạn:** `EmbeddedChannel` kiểm thử hành vi pipeline trong bộ nhớ, **không tạo concurrency thật trên nhiều EventLoop thread**. Test đạt chứng tỏ logic không lẫn state trong tình huống mô phỏng; nó chưa chứng minh mọi dependency được truy cập đồng thời an toàn.

## 16. Kiểm thử thread safety và lifecycle ngoài EmbeddedChannel

Để tự tin dùng `@Sharable` trong production, cần kết hợp:

| Nhóm test | Cách thực hiện | Kết quả cần xác minh |
| --- | --- | --- |
| **Pipeline behavior** | Hai hoặc nhiều `EmbeddedChannel` cùng dùng một handler instance. | Message/response độc lập, không lỗi framing, release đúng. |
| **Concurrent live channels** | TCP server thật có worker group nhiều EventLoop; nhiều client gửi request song song. | Không lẫn session, không gửi nhầm response, không race trên shared state. |
| **Stress test / load test** | Tăng số Channel và tốc độ request, làm mới kết nối liên tục. | Throughput/p99 ổn định, CPU và bộ nhớ không tăng vô hạn. |
| **Handler removal** | Tháo handler khỏi Channel A khi B vẫn chạy. | B không bị mất tài nguyên dùng chung; state của A được cleanup đúng. |
| **Reconnect / shutdown** | Kết nối thất bại, ngắt mạng, đóng Channel, dừng EventLoopGroup. | Task của Channel cũ không còn chạy, shared component chỉ dừng khi owner yêu cầu. |
| **Leak detection** | Dùng Netty leak detector trong test cùng assertions refCnt. | Không leak hoặc double-release `ByteBuf` khi forward/async/close. |
| **Fault injection** | Ném exception trong handler, từ chối task, client đọc chậm. | Promise/future thất bại rõ ràng, không treo, queue có giới hạn. |

### Vì sao kiểm thử đồng thời dễ bỏ sót lỗi?

Race condition thường phụ thuộc vào thời điểm scheduling. Một bộ test chạy tuần tự có thể không kích hoạt. Hãy quan sát Channel ID cùng thread name, tăng số EventLoop, buộc nhiều Channel gửi đồng thời và so sánh response với request ID. Đồng thời thực hiện code review cho **mọi field mutable**, collaborator, callback đã offload, listener của `ChannelFuture` và closure async.

Một `ConcurrentHashMap` hay `AtomicLong` chỉ giải quyết một lớp race; những bất biến liên quan đến nhiều field/Channel vẫn có thể cần serialization qua executor, khóa hoặc thiết kế lại luồng dữ liệu.

## 17. Checklist quyết định có dùng @Sharable hay không

Trước khi đánh dấu handler, hãy trả lời:

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Handler có lưu `ByteBuf`, frame chưa hoàn chỉnh, user/session hoặc request ID vào field không? | **Không**, trừ khi state đã được tách riêng theo Channel/request. |
| Handler có lưu `ctx` hoặc `Channel` vào field chung không? | **Không**, trừ registry được thiết kế riêng, thread-safe và dọn đúng vòng đời. |
| Các field mutable chia sẻ có thật sự mang nghĩa **toàn cục** không? | Có, và các thao tác cập nhật/đọc có concurrency semantics rõ ràng. |
| Dependency được tiêm vào có an toàn khi nhiều EventLoop cùng gọi không? | Có, đã kiểm tra cả bên trong dependency. |
| Callback có gọi JDBC/HTTP blocking, `sync()` hay sleep trên EventLoop không? | **Không**; offload hoặc dùng API async với queue bounded. |
| Cách xử lý `ByteBuf` và outbound promise có chính xác không? | Có, forward/consume/release và success/failure future rõ ràng. |
| State per Channel có lifecycle setup/cleanup đúng không? | Có, `handlerAdded/Removed`, `channelInactive` hoặc timeout được phối hợp idempotent. |
| Một Channel đóng có làm ảnh hưởng shared resource của Channel khác không? | Không; owner chung quản lý tài nguyên chung. |
| Code có được test với từ hai Channel trở lên và tải đồng thời không? | Có, bao gồm trường hợp lỗi, reconnect và shutdown. |
| Javadoc của base class có cho phép sharing không? | Có; **`ByteToMessageDecoder` là ví dụ cấm sharing**. |

**Quy tắc bảo thủ:** Nếu một hàng quan trọng chưa đạt hoặc chưa kiểm chứng, **không gắn `@Sharable`**; tạo handler riêng cho từng pipeline và đo trước khi tối ưu.

## 18. Những lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| `ChannelPipelineException`: handler không sharable | Đang reuse cùng instance không đánh dấu `@Sharable`. | Tạo instance mới mỗi pipeline hoặc chứng minh handler thật sự stateless/thread-safe trước khi đánh dấu. |
| Channel A nhận response của Channel B | Shared handler lưu `ctx`, `Channel` hoặc user/session trong field chung. | Dùng ctx của callback hiện tại; state theo Channel hoặc theo request. |
| Decode sai khi hai client gửi xen kẽ | Chia sẻ decoder tích lũy buffer, ví dụ `ByteToMessageDecoder`. | Tạo decoder mới cho từng Channel. |
| Race/đếm thiếu message | Dùng `int++` trên shared handler nhiều EventLoop. | `LongAdder`/`AtomicLong` hoặc kiến trúc tuần tự hóa thích hợp. |
| `ConcurrentModificationException`, state không nhất quán | Dùng `HashMap`/`ArrayList` mutable chung trong nhiều callback. | Xem xét immutable data, concurrent collection và thao tác nguyên tử. |
| Leak `ByteBuf` | Handler giữ buffer nhưng không release, hoặc task async bị hủy. | Quy ước ownership, release trong `finally`, test leak detector. |
| `IllegalReferenceCountException` | Auto-release xong mới dùng buffer hoặc double-release sau forward. | Copy/retain đúng lúc; không release message đã giao cho downstream. |
| Handler B ngừng sau khi A bị remove | `handlerRemoved(ctxA)` đóng shared resource dùng chung cho B. | Tách per-context cleanup khỏi shutdown tài nguyên chung thuộc owner. |
| TLS session lỗi hoặc lẫn state | Dùng chung `SslHandler` thay vì tạo từng connection. | Share `SslContext`; tạo `SslHandler` riêng mỗi Channel. |
| CPU/latency tăng dù ít request | Shared handler thực hiện blocking call trên EventLoop. | Tách công việc blocking sang executor bounded, có backpressure. |
| `isWritable()` của B bị ảnh hưởng bởi A | Lưu một field `paused` chung cho chính sách flow control theo Channel. | Dùng `ctx.channel().isWritable()` và state per Channel. |
| Test `EmbeddedChannel` pass nhưng production lỗi | Test không kích hoạt concurrent scheduling hoặc error paths. | Thêm integration/stress test trên nhiều EventLoop và theo dõi thread/race. |
| `@Sharable` trên subclass không an toàn | Annotation có tính kế thừa; subclass thêm mutable state mà không xét lại hợp đồng. | Review toàn bộ kế thừa/base class và field mới; không mặc định subtype vẫn an toàn. |

## 19. Tình huống và bài tập thực hành

**Tình huống A — API gateway có 100.000 kết nối:** Có một handler làm routing dựa trên bảng rule immutable, không giữ session trong field. Đây là ứng viên cho `@Sharable`, nhưng decoder/SSL/handler auth state vẫn nên tạo riêng mỗi Channel. Việc dùng chung một handler không có nghĩa có một thread cho mọi Channel.

**Tình huống B — chat server lưu user hiện tại:** Một handler `@Sharable` chứa `String currentUser`. Khi Alice và Bob gửi xen kẽ, logic authentication/routing có thể gắn sai session. Sửa bằng handler riêng cho mỗi Channel hoặc `Channel.attr(AttributeKey<UserSession>)`, và xóa state khi Channel đóng.

**Tình huống C — telemetry global counter:** Một handler muốn đếm tổng số request qua mọi Channel. Dùng `LongAdder` chia sẻ phù hợp, nhưng cần mô tả ý nghĩa của số liệu: trước/sau codec, mỗi frame, mỗi request hoặc mỗi byte là các chỉ số khác nhau.

**Tình huống D — TLS server:** Chia sẻ `SslContext` được cấu hình sẵn, còn `SslHandler`/TLS engine cho từng Channel. Khi handshake thất bại, đóng Channel đó; không shutdown shared EventLoopGroup hoặc TLS context cho toàn server ngay trong handler.

**Tình huống E — handler chậm và queue phình to:** Đánh dấu `@Sharable` không làm giảm thời gian xử lý trong `channelRead`. Nếu cần offload, giới hạn số task và memory, đặt timeout, backpressure, đồng thời giữ thứ tự response theo từng Channel khi protocol yêu cầu.

### Bài tập

1. Viết `StatelessValidationHandler` có `@Sharable` chỉ kiểm tra một `String` bằng cấu hình immutable; dùng cùng instance trên ba `EmbeddedChannel` và so sánh kết quả.
2. Viết một handler có `private int counter` và cố gắn cùng instance vào hai pipeline. Quan sát điều kiện Netty từ chối khi thiếu `@Sharable`; sau đó **không** chữa bằng cách thêm annotation, mà chuyển sang per-channel counter hoặc `LongAdder` khi muốn đếm toàn cục.
3. Dùng `Channel.attr(...)` lưu trạng thái authenticated theo Channel, thử hai client xen kẽ và xác nhận client chưa đăng nhập không dùng được state của client đã đăng nhập.
4. Dùng hai `EmbeddedChannel` và một `SharedUppercaseHandler`; thử gửi một nửa frame ở A, hai frame đầy đủ ở B, rồi nửa còn lại ở A. Kiểm tra không trộn các message và giải phóng mọi outbound `ByteBuf`.
5. Cố tạo một subclass `ByteToMessageDecoder` rồi đánh dấu `@Sharable`; đọc Javadoc và giải thích tại sao hành động đó vi phạm hợp đồng, kể cả khi chỉ một Channel hoạt động trong test.
6. Thiết kế handler dùng async worker pool nhưng không giữ `ByteBuf` đã auto-release. Bổ sung chính sách từ chối task, hủy khi Channel đóng và không giữ `ctx` của request trong field singleton.
7. Tạo một test TCP thật với worker group nhiều EventLoop, chạy 100 client song song và đối chiếu ID của từng request/response, đo p95 latency và số byte pending trước/sau khi bật chia sẻ handler.

### Câu hỏi nhanh

1. **`@Sharable` có tự làm code thread-safe không?** Không; tác giả phải bảo đảm tính an toàn khi cùng instance dùng trên nhiều pipeline.
2. **Một EventLoop xử lý callback tuần tự thì shared handler có an toàn không?** Không suy ra được; các Channel có thể chạy trên nhiều EventLoop và state có thể bị trộn dù cùng một thread.
3. **`private final HashMap` có nghĩa handler immutable không?** Không; chỉ tham chiếu không đổi, nội dung HashMap vẫn mutable.
4. **Có thể dùng chung một `ByteToMessageDecoder` cho nhiều TCP Channel không?** Không; decoder giữ state tích lũy theo stream và Javadoc cấm gắn `@Sharable`.
5. **Tại sao `ChannelInitializer` lại khác decoder?** Initializer được framework thiết kế để dùng chung cho nhiều Channel và tạo handler con mới mỗi lần `initChannel`.
6. **Muốn lưu số byte của từng kết nối trong shared handler thì làm gì?** Dùng per-Channel state, ví dụ `Channel.attr(...)` với key tĩnh và giá trị riêng theo Channel.
7. **Khi shared handler nhận `ByteBuf` rồi forward, có release ngay không?** Không, vì ownership đã chuyển cho handler tiếp.
8. **Dùng một shared `SslHandler` cho nhiều client TLS có đúng không?** Không; tạo TLS handler riêng mỗi Channel, có thể chia sẻ cấu hình `SslContext`.
9. **`EmbeddedChannel` có chứng minh handler an toàn khi nhiều thread chạy song song không?** Không; cần integration/stress test đồng thời cùng với code review.
10. **Handler có thể chia sẻ nhưng handlerRemoved của A được đóng global service không?** Không; global service có owner và vòng đời riêng, không phụ thuộc vào một context A.

**Tiêu chí hoàn thành:** Bạn giải thích đúng ý nghĩa `@Sharable`, chỉ ra rủi ro của field mutable và các dependency được chia sẻ, chọn được stateless/global-thread-safe/per-Channel state, đặt decoder/SSL handler đúng vòng đời, và có kiểm thử chứng minh hai pipeline dùng cùng business handler mà không lẫn dữ liệu hay leak `ByteBuf`.

## 20. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ChannelHandler.Sharable`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.Sharable.html): hợp đồng chia sẻ instance giữa nhiều pipeline.
- [Netty 4.2 — `ChannelHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerAdapter.html): `isSharable()` và `ensureNotSharable()`.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html): initializer được đánh dấu sharable và triển khai `initChannel` cho từng Channel.
- [Netty 4.2 — `ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): decoder theo stream, cumulation và cảnh báo cấm `@Sharable`.
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html), [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html): ownership và auto-release.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html), [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): context per pipeline và event propagation.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html) và [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): xây dựng và kiểm thử handler.

> **Nguyên tắc cốt lõi:** Chỉ thêm `@Sharable` sau khi đã chứng minh **instance handler không có state bị trộn giữa các Channel và mọi tài nguyên dùng chung được truy cập an toàn**. Với decoder tích lũy, TLS session, authentication state và buffer theo kết nối, hãy chọn handler riêng từng pipeline hoặc lưu state theo Channel; sự đúng đắn quan trọng hơn việc tiết kiệm một object.
