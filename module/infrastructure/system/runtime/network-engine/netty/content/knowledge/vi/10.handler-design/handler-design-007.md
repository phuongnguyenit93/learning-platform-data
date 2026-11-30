# Tránh lưu dữ liệu của kết nối vào trường static

## 1. Khi hai client vô tình dùng chung một phiên đăng nhập

Giả sử một TCP server Netty phục vụ hai client: Alice và Bob. Sau khi Alice đăng nhập, handler ghi tên tài khoản vào trường `static` để những method khác có thể truy cập:

```java
public final class LoginHandler extends SimpleChannelInboundHandler<String> {
    private static String currentUser; // SAI: trạng thái của mọi kết nối.

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        if (msg.startsWith("LOGIN ")) {
            currentUser = msg.substring(6);
            ctx.writeAndFlush("LOGIN OK\n");
        } else if ("WHOAMI".equals(msg)) {
            ctx.writeAndFlush("USER " + currentUser + "\n");
        }
    }
}
```

Khi Alice gửi `LOGIN alice`, `currentUser` là `"alice"`. Bob tiếp tục gửi `LOGIN bob` và thay cùng biến thành `"bob"`. Alice gửi `WHOAMI` sẽ nhận `USER bob` dù đang dùng **kết nối TCP khác**. Nếu quyền truy cập được quyết định dựa trên biến này, lỗi có thể trở thành **lỗ hổng phân tách phiên và lộ dữ liệu giữa người dùng**.

Vấn đề không nằm ở TCP, codec hay Netty chạy nhiều thread. Ngay cả trên một event loop duy nhất, các callback của hai channel vẫn dùng chung **một trường `static` của lớp**, nên giá trị bị ghi đè.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, kiến thức này hỗ trợ thiết kế client/server bất đồng bộ, quản lý `EventLoop`, `Channel` và handler pipeline an toàn, kết hợp TCP/UDP, TLS, `ByteBuf`, backpressure và kiểm thử `EmbeddedChannel`. Bài học tập trung vào **vị trí lưu state, vòng đời state và trách nhiệm cleanup**, không chỉ vào cách thêm khóa đồng bộ.

**Nguyên tắc:** dữ liệu thuộc riêng một kết nối hoặc phiên phải có **chủ sở hữu là chính kết nối/phiên ấy**. Trường `static` chỉ phù hợp với cấu hình hay dịch vụ dùng chung được thiết kế có chủ đích, không phải nơi cất `userId`, token, bộ đệm, counter hay trạng thái decoder của một client.

## 2. Phân biệt các phạm vi tồn tại của state

Trong ứng dụng Netty, một dữ liệu có thể thuộc một trong nhiều phạm vi:

| Phạm vi | Ví dụ | Nơi đặt phù hợp |
| --- | --- | --- |
| **Application-wide** | Cấu hình bất biến, metrics tổng, service registry dùng chung | Object được quản lý ở cấp ứng dụng; `static final` nếu thực sự thích hợp |
| **EventLoop-wide** | Tài nguyên điều phối của executor, lịch tác vụ của loop | Hạ tầng event loop hoặc đối tượng có owner rõ ràng |
| **Channel / connection** | User đã xác thực, session ID, số request đang chờ, trạng thái handshake | Instance handler riêng mỗi channel, `Channel.attr(...)`, hoặc session object gắn channel |
| **Message / request** | Request ID, payload, deadline cho một RPC, kết quả xử lý | Message object, entry pending request có cleanup |
| **Handler callback** | Biến trung gian để parse một frame hoàn chỉnh | Biến cục bộ trong callback, không giữ lâu hơn cần thiết |

Ví dụ, tổng số byte xử lý bởi **toàn bộ server** có thể là metric chung. Nhưng tổng số byte của **client A** phải được gắn vào A. Một cấu hình như `MAX_FRAME_LENGTH=8192` có thể dùng `static final`; còn `lastPartialFrame` của A không thể chia sẻ cho B.

### Vì sao static làm sai phân tách?

Trong Java:

- Trường **instance** thuộc một **đối tượng**; tạo hai `new Handler()` sẽ tạo hai bộ trường instance.
- Trường **static** thuộc về **lớp theo class loader**; các instance handler của lớp đó đều truy cập cùng trường static.
- `static final` ngăn thay thế **tham chiếu** sau khi khởi tạo, nhưng không tự làm đối tượng được tham chiếu trở thành immutable. Ví dụ `static final HashMap` vẫn cho phép sửa nội dung map.
- `volatile`, `synchronized` hay `AtomicReference` giúp một số vấn đề về **đồng thời**, nhưng **không tạo ra sự cô lập dữ liệu giữa kết nối**.

```java
// SAI: đồng bộ hóa không biến state chung thành state của mỗi client.
private static final AtomicReference<String> ACTIVE_USER =
    new AtomicReference<>();

// Alice và Bob vẫn gọi set(...) trên cùng một AtomicReference.
```

Đây là phân biệt giữa **thread safety** (đồng thời không gây race dữ liệu) và **session isolation** (kết nối A không đọc/ghi nhầm state của B). Một hệ thống có thể thread-safe mà vẫn hoàn toàn sai về phân tách phiên.

## 3. Một EventLoop quản lý nhiều Channel

Trong Netty, một `EventLoop` thường thực thi I/O cho nhiều channel. Mỗi channel có pipeline riêng; những handler trong pipeline được đăng ký dưới các `ChannelHandlerContext` tương ứng.

```mermaid
flowchart TB
    EL["Worker EventLoop"]
    A["Channel A<br/>Alice"]
    B["Channel B<br/>Bob"]
    C["Channel C<br/>Guest"]
    PA["Pipeline A → Session A"]
    PB["Pipeline B → Session B"]
    PC["Pipeline C → Session C"]
    G["static currentUser<br/>một biến chung"]
    EL --> A
    EL --> B
    EL --> C
    A --> PA
    B --> PB
    C --> PC
    PA -.-> G
    PB -.-> G
    PC -.-> G
```

Với trường static, mọi kết nối truy cập cùng dữ liệu. Ngay cả khi callback của A, B và C **chạy tuần tự trên một event loop**, thao tác `LOGIN bob` vẫn thay giá trị mà A đọc ở lần sau. Khi có nhiều worker event loop chạy song song, hệ thống vừa có lỗi phân tách phiên vừa có thể phát sinh data race.

**Không dùng `ThreadLocal` thay cho state per-connection.** Một event loop thread có thể luân phiên xử lý nhiều channel; ThreadLocal lưu **theo thread**, không phải theo channel. Ngoài ra, callback có thể được offload sang executor khác, khiến giá trị ThreadLocal không còn tương ứng với session ban đầu.

## 4. Cách 1: tạo handler có trạng thái riêng cho từng Channel

Nếu state chỉ dùng trong **một handler**, giải pháp đơn giản nhất là biến instance và `new` handler cho từng kết nối trong `ChannelInitializer.initChannel`.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PerChannelCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private long messagesSeen; // Không static: mỗi handler có counter riêng.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        messagesSeen++;
        ctx.writeAndFlush("COUNT " + messagesSeen + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Dọn timer, pending request hoặc resource nếu handler sở hữu.
        ctx.fireChannelInactive();
    }
}
```

Lắp pipeline:

```java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new PerChannelCounterHandler() // MỖI client một instance.
        );
    }
});
```

Ở đây, lần accept mới tạo một `SocketChannel` mới, rồi `ChannelInitializer` tạo `PerChannelCounterHandler` mới. Do đó:

```text
Channel A ── PerChannelCounterHandler@A ── messagesSeen = 3
Channel B ── PerChannelCounterHandler@B ── messagesSeen = 1
Channel C ── PerChannelCounterHandler@C ── messagesSeen = 0
```

**Cảnh báo:** không tạo một `new PerChannelCounterHandler()` ở ngoài initializer rồi đưa **cùng instance** vào mọi child pipeline. Vì `SimpleChannelInboundHandler` không được thiết kế để chia sẻ tùy ý, Netty có thể từ chối thêm handler vào nhiều pipeline; nếu một handler custom khác tình cờ cho phép chia sẻ, state vẫn bị lẫn.

### Khi nào per-handler instance là đủ?

Dùng phương án này khi state chỉ một handler cần biết: counter, parser state tự viết, một session nhỏ, timer riêng hoặc số byte mà handler đã nhận. Nếu nhiều handler trong pipeline cùng cần trạng thái kết nối như `userId` và vai trò xác thực, nên dùng session object gắn với channel.

## 5. Cách 2: Channel.attr và AttributeKey

`Channel.attr(AttributeKey<T>)` cho phép gắn một giá trị vào **chính Channel cụ thể**. Một `AttributeKey` được dùng để tra cứu, còn **giá trị** được lưu riêng trên từng channel.

Đây là điểm dễ nhầm nhất của bài:

```java
public static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf("myapp.session");

// Hoàn toàn HỢP LỆ: key static final chỉ là định danh.
channelA.attr(SESSION_KEY).set(new Session("alice"));
channelB.attr(SESSION_KEY).set(new Session("bob"));

// Hai channel có cùng AttributeKey nhưng giá trị KHÁC NHAU.
Session alice = channelA.attr(SESSION_KEY).get();
Session bob   = channelB.attr(SESSION_KEY).get();
```

**`static final AttributeKey` không phải trường static chứa dữ liệu phiên.** Nó giống một “tên thuộc tính” dùng chung. State thực tế nằm trong kho attribute riêng của mỗi channel.

Để tránh xung đột tên key, có thể sử dụng tên namespace rõ ràng hoặc overload gắn với class:

```java
private static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf(SessionHandler.class, "session");
```

Lưu ý: chỉ tạo **một key định danh thống nhất** để các handler truy cập cùng thuộc tính. Không tạo lại một `AttributeKey.newInstance(...)` trong từng callback, và không lưu session vào một trường `static Session` song song với key.

### Session object nên chứa gì?

```java
public final class Session {
    private String userId;
    private long receivedMessages;

    public String userId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public long incrementMessages() {
        return ++receivedMessages;
    }
}
```

Ví dụ này cố ý dùng state mutable **chỉ dưới sự điều phối của executor sở hữu channel**. Không cho thread tùy ý truy cập `Session` chỉ vì `Channel.attr(...)` có thể lấy được từ nhiều nơi; bản thân các field trong `Session` không tự thread-safe.

## 6. Ví dụ hoàn chỉnh: session riêng cho mỗi kết nối TCP

Dưới đây là server Netty 4.x theo giao thức mỗi lệnh một dòng UTF-8. Client có thể gửi:

```text
LOGIN alice
WHOAMI
COUNT
```

Với hai kết nối TCP, `LOGIN alice` ở A **không được thay đổi** `WHOAMI` của B.

### 6.1. Session và key dùng chung đúng cách

```java
import io.netty.util.AttributeKey;

public final class SessionKeys {
    // Dùng chung KEY, không dùng chung Session value.
    public static final AttributeKey<ConnectionSession> SESSION =
        AttributeKey.valueOf(SessionKeys.class, "session");

    private SessionKeys() {}

    public static final class ConnectionSession {
        String username; // Chỉ thay đổi trên executor sở hữu handler.
        long messageCount;
    }
}
```

### 6.2. Handler xử lý kết nối

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import static your.package.SessionKeys.SESSION;
import static your.package.SessionKeys.ConnectionSession;

public final class SessionHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Cấp mới state theo CHANNEL, không gán vào static Session.
        ctx.channel().attr(SESSION).set(new ConnectionSession());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        ConnectionSession session = ctx.channel().attr(SESSION).get();
        if (session == null) {
            ctx.close(); // Bất thường trong vòng đời session.
            return;
        }

        session.messageCount++;

        if (line.startsWith("LOGIN ")) {
            String username = line.substring("LOGIN ".length()).trim();

            // Demo minh họa, KHÔNG phải xác thực bảo mật thực tế.
            if (username.isEmpty() || username.length() > 64) {
                ctx.writeAndFlush("ERR bad username\n");
                return;
            }
            session.username = username;
            ctx.writeAndFlush("OK LOGIN\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("WHOAMI".equals(line)) {
            String username = session.username != null
                ? session.username : "anonymous";
            ctx.writeAndFlush("USER " + username + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("COUNT".equals(line)) {
            ctx.writeAndFlush("COUNT " + session.messageCount + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        ctx.writeAndFlush("ERR unknown command\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Bỏ tham chiếu đến session khi kết nối chấm dứt.
        ctx.channel().attr(SESSION).set(null);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        // Handler có thể bị gỡ trước khi channel đóng.
        ctx.channel().attr(SESSION).set(null);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
```

**Ghi chú tích hợp:** thay `your.package` bằng package thực tế, hoặc bỏ static import và dùng `SessionKeys.SESSION`/`SessionKeys.ConnectionSession` cùng package. Hai class ở trên là các tệp Java minh họa *bên trong nội dung bài*, không yêu cầu tạo file Java trong workspace.

Trong ứng dụng production, `LOGIN <username>` không được coi là bằng chứng xác thực. Tên và thông tin phiên cần lấy sau khi **xác thực thật** trên kết nối bảo mật (TLS nếu thích hợp), áp dụng authorization và không lưu token bí mật dạng log. Ví dụ chỉ minh họa cách lưu state đúng phạm vi.

### 6.3. ServerBootstrap với childHandler

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class SessionServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SessionHandler() // Per-channel instance.
                        );
                    }
                });

            Channel listener = server.bind(9000).sync().channel();
            System.out.println("Session server listening on port 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Đoạn server sử dụng `NioEventLoopGroup`/`NioServerSocketChannel` cho TCP trên Java NIO. Khi chọn native epoll/kqueue thì cần đổi đồng bộ loại event loop và server channel, **không đổi nguyên tắc cô lập state theo child channel**.

### 6.4. Hai client độc lập

Giả sử client A và B kết nối đồng thời:

```text
Client A -> LOGIN alice
Server A <- OK LOGIN

Client B -> WHOAMI
Server B <- USER anonymous

Client B -> LOGIN bob
Server B <- OK LOGIN

Client A -> WHOAMI
Server A <- USER alice

Client B -> WHOAMI
Server B <- USER bob
```

Kết quả không phụ thuộc vào việc A và B được worker event loop khác nhau hay cùng một event loop điều phối. Vì mỗi `Channel.attr(SESSION)` là riêng, thao tác trên B không thay session của A.

## 7. Hai cách lưu state: handler field hay Channel.attr?

| Tiêu chí | Instance field của handler per-channel | Channel attribute |
| --- | --- | --- |
| Phạm vi mặc định | Một instance handler | Một channel |
| Điều kiện để per-channel | Tạo handler mới trong `initChannel` | Dùng key chung, set value riêng trên từng channel |
| Handler khác cùng pipeline truy cập | Cần tham chiếu hoặc lookup handler | Có thể dùng cùng `AttributeKey` |
| Dọn state | Trong `channelInactive`/`handlerRemoved` hoặc khi handler GC | Xóa attribute, hủy resource của session |
| Nguy cơ | Dùng lại instance handler, nhầm `@Sharable` | Để object mutable bị truy cập đa thread; quên clear |
| Phù hợp | Decoder/counter/state machine chỉ một handler dùng | Authenticated principal, correlation state, session dùng bởi nhiều handler |

**Không cần dùng cả hai cách cho mọi dữ liệu.** Chọn nơi lưu đơn giản nhất đáp ứng đúng owner và thời gian sống. Có thể đặt state trong một `ConnectionSession` gắn channel rồi mọi handler đọc qua key, thay vì tạo cùng thông tin ở nhiều field.

### Không tạo thuộc tính như cache toàn cục

Đây là lỗi sai:

```java
private static ConnectionSession lastSession;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    lastSession = ctx.channel().attr(SessionKeys.SESSION).get();
    // Các kết nối vẫn cùng thay một trường lastSession.
    ctx.fireChannelRead(msg);
}
```

Lấy dữ liệu từ attribute đúng không có nghĩa bạn có thể **copy tham chiếu vào một trường static** rồi sử dụng nó cho request khác. Phạm vi của reference mới quan trọng không kém nơi dữ liệu được tạo.

## 8. @Sharable: chia sẻ handler, không có nghĩa chia sẻ state của client

Netty cho phép một số `ChannelHandler` được chia sẻ giữa nhiều pipeline khi handler được thiết kế phù hợp. Annotation `@ChannelHandler.Sharable` thể hiện handler có thể được thêm vào nhiều pipeline. Nhưng đây là **cam kết thiết kế** từ tác giả handler, không phải “bùa thread-safe” do runtime áp đặt.

### 8.1. Handler dùng chung an toàn khi stateless

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable
public final class TraceTypeHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Không lưu userId, ByteBuf hoặc Channel trong field instance.
        System.out.println(msg.getClass().getSimpleName());
        ctx.fireChannelRead(msg);
    }
}
```

Handler này chỉ quan sát kiểu dữ liệu và forward, không lưu state per-channel. Một instance có thể được dùng ở nhiều channel **nếu hành vi còn lại thực sự an toàn khi concurrent**.

### 8.2. Handler dùng chung có metrics tổng

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class GlobalMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder receivedMessages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        receivedMessages.increment(); // Tổng count của nhiều kết nối.
        ctx.fireChannelRead(msg);
    }

    public long totalMessages() {
        return receivedMessages.sum(); // Snapshot thống kê, không tuyệt đối tức thời.
    }
}
```

Đây là một state **application-wide** có chủ đích, không phải state một phiên. Dùng `LongAdder` cho throughput metrics có thể phù hợp; không dùng tổng counter này để quyết định quyền hạn của một user.

### 8.3. Handler không nên Sharable khi có state riêng

```java
// SAI nếu cùng instance được đưa vào nhiều pipeline.
@ChannelHandler.Sharable
public final class BrokenUserHandler
        extends ChannelInboundHandlerAdapter {
    private String userId;         // Biến dùng chung giữa các kết nối.
    private ByteBuf partialFrame;  // Nguy cơ state lẫn + rò rỉ bộ nhớ.
}
```

Bỏ `@Sharable` và tạo instance mới trong initializer, hoặc chuyển thông tin theo channel vào `Channel.attr`. Đặc biệt, các decoder có state tích lũy như `ByteToMessageDecoder` và `SslHandler` có trạng thái phiên riêng; không dùng một instance của chúng cho mọi channel.

**Quy tắc kiểm tra:** mỗi field của một handler được đánh dấu `@Sharable` cần trả lời: “Dữ liệu này thuộc phạm vi nào? Nhiều event loop truy cập cùng lúc có an toàn không? Có giữ tham chiếu tới channel/message cụ thể không?”

## 9. Không lưu Channel, ChannelHandlerContext hoặc ByteBuf static

State per-connection không chỉ là `userId`. Những tham chiếu sau cũng thường tạo vấn đề khi đưa vào biến static:

```java
// Các phản ví dụ: KHÔNG đặt như thế này.
private static Channel currentChannel;
private static ChannelHandlerContext lastContext;
private static ByteBuf lastPacket;
private static ScheduledFuture<?> heartbeatTask;
private static SslHandler sslHandler;
```

### 9.1. Tại sao đặc biệt nguy hiểm với ByteBuf?

`ByteBuf` thường được quản lý bằng reference counting. Nếu lưu một inbound `ByteBuf` vào `static` rồi handler khác auto-release sau callback, lần dùng sau có thể gặp `IllegalReferenceCountException`. Nếu `retain()` mà không có cơ chế release lúc session đóng, buffer (đặc biệt direct memory) có thể bị giữ vô hạn.

Ví dụ sai:

```java
private static ByteBuf lastReceived;

@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    lastReceived = msg; // SAI: shared reference, auto-release ở cuối callback.
}
```

### 9.2. Nếu phải giữ buffer tạm cho riêng một channel

Ưu tiên giữ **dữ liệu đã giải mã** hoặc một bản sao nhỏ có giới hạn. Nếu thật sự cần giữ `ByteBuf`, đặt nó vào field của handler per-channel và giải phóng đúng vòng đời:

```java
public final class LastPayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf lastPayload; // Instance riêng một channel.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // copy() tạo buffer mới do handler sở hữu, không lệ thuộc
        // auto-release của inbound msg sau callback.
        ByteBuf replacement = msg.copy();

        ByteBuf old = lastPayload;
        lastPayload = replacement;
        if (old != null) {
            old.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        releaseLast();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        releaseLast();
    }

    private void releaseLast() {
        if (lastPayload != null) {
            lastPayload.release();
            lastPayload = null;
        }
    }
}
```

Đoạn code chỉ nhằm minh họa ownership; **không khuyến nghị lưu payload tùy tiện**. Một hệ thống production phải giới hạn `msg.readableBytes()`/frame size trước khi copy, kiểm tra nhu cầu lưu, tránh giữ thông tin nhạy cảm và có chính sách quá tải. Nếu retain thay vì copy, cần kiểm tra tính chia sẻ vùng nhớ và release cho mọi nhánh.

**Không giữ một `ByteBuf` qua nhiều yêu cầu bằng static chỉ vì muốn “tiết kiệm cấp phát”.** Dùng allocator, pooling và codec đúng mục đích thay vì tạo shared mutable message.

## 10. Channel.attr dùng chung giữa nhiều handler ra sao?

Một lợi ích của attribute là các handler khác nhau có thể cùng truy cập session của **chính channel**.

Ví dụ pipeline:

```text
SslHandler
   → FrameDecoder
   → AuthenticationHandler   [ghi SESSION]
   → AuthorizationHandler    [đọc SESSION]
   → BusinessHandler         [đọc SESSION]
   → AuditHandler            [đọc session metadata]
```

`AuthenticationHandler`, sau khi xác thực thành công:

```java
ConnectionSession session = new ConnectionSession();
session.username = verifiedPrincipalName;
ctx.channel().attr(SessionKeys.SESSION).set(session);
ctx.fireChannelRead(authenticatedMessage);
```

`AuthorizationHandler`:

```java
ConnectionSession session =
    ctx.channel().attr(SessionKeys.SESSION).get();

if (session == null || session.username == null) {
    ReferenceCountUtil.release(msg);
    ctx.close();
    return;
}
ctx.fireChannelRead(msg);
```

Cả hai ví dụ là **mảnh code định hướng**, không phải flow xác thực hoàn chỉnh: `verifiedPrincipalName` phải đến từ kết quả xác thực thật; `authenticatedMessage`/`msg` phải theo hợp đồng ownership và kiểu dữ liệu cụ thể.

Không gắn cùng một `ConnectionSession` instance vào cả `channelA` và `channelB`. `Channel.attr` chỉ đảm bảo vị trí lưu riêng, **không tự nhân bản object được truyền vào**.

### Một key static final là hợp lệ — một value static là sai

| Khai báo | Đánh giá | Vì sao |
| --- | --- | --- |
| `static final AttributeKey<Session> KEY` | **Đúng** | Dùng chung định danh, giá trị nằm ở mỗi channel |
| `static final int MAX_FRAME_SIZE` | **Đúng** | Cấu hình bất biến, không chứa state client |
| `static final Logger LOG` | **Đúng** | Tài nguyên logging dùng chung |
| `static Session currentSession` | **Sai** | Mọi client dùng chung session |
| `static ByteBuf currentBuffer` | **Sai** | Mọi client dùng chung vùng dữ liệu/reference count |
| `static final Session SHARED_SESSION` | **Sai nếu mutable/per-client** | `final` không làm đối tượng Session thành immutable hoặc per-channel |
| `static final ConcurrentHashMap<Id, Session> REGISTRY` | **Chỉ hợp lệ nếu có lý do toàn cục, owner và cleanup** | Thread-safe map chưa đảm bảo quota, identity và vòng đời |

## 11. Global registry khi thật sự cần định tuyến qua các kết nối

Một hệ thống chat hoặc gateway có thể cần tìm channel theo user ID để gửi notification. Đây là nhu cầu **application-wide hợp lệ**. Nhưng thay vì lưu `static Channel lastChannel` hoặc `static Session currentSession`, hãy xây dựng một registry có chủ sở hữu, giới hạn và chính sách hủy đăng ký rõ ràng.

Ví dụ Netty có `ChannelGroup` để quản lý tập channel, giúp thực hiện broadcast:

```java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

// Ví dụ: registry cấp ứng dụng, được tạo một lần khi khởi động.
ChannelGroup activeChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Khi một child channel active:
activeChannels.add(ctx.channel());

// Khi gửi broadcast, ChannelGroup tự xử lý lệnh write tới các channel
// trong group; cần chọn loại message thích hợp và quan sát future.
```

Thông thường, `DefaultChannelGroup` quản lý việc bỏ channel đã đóng khỏi group. Nếu cần ánh xạ `userId → channel` hoặc `deviceId → nhiều channel`, phải xác định:

- Một user có thể đăng nhập đồng thời trên nhiều thiết bị không?
- Khi reconnect và tạo channel mới, mapping cũ được thay thế thế nào?
- Ai có quyền đăng ký mapping (sau xác thực nào)?
- Khi `channelInactive`/lỗi/timeout, entry nào được xóa và làm sao tránh xóa nhầm mapping của kết nối mới?
- Registry có giới hạn kích thước, TTL, metrics và shutdown cleanup không?
- Gửi dữ liệu tới một `Channel` thuộc event loop khác được điều phối thế nào, và khi channel không writable thì sao?

**Bẫy stale mapping:** A cũ có ID `device-1`, sau đó reconnect thành A mới. Nếu callback đóng của A cũ gọi đơn giản `registry.remove("device-1")`, nó có thể xóa cả mapping mới. Nếu registry là `ConcurrentMap<String, Channel>`, nên cân nhắc `remove(deviceId, oldChannel)` để chỉ xóa khi value còn đúng channel cũ.

Ví dụ ý tưởng:

```java
ConcurrentMap<String, Channel> channelsByDevice =
    new ConcurrentHashMap<>();

// Sau khi xác thực device trên một Channel:
channelsByDevice.put(deviceId, ctx.channel());

// Khi channel này đóng:
channelsByDevice.remove(deviceId, ctx.channel());
// Không xóa nhầm mapping của một connection khác cùng deviceId.
```

Đây là một registry được thiết kế **toàn cục có chủ đích**, không phải nơi tùy tiện chứa session dữ liệu mutable của từng kết nối. Trong ứng dụng nhiều instance/process, registry trong JVM chỉ nhìn thấy channel trên tiến trình đó; cần tầng điều phối phân tán nếu muốn định tuyến toàn cluster.

## 12. EventLoop, executor và an toàn đồng thời

### 12.1. Khi nào có thể dùng field thường?

Trong pipeline Netty thông thường, callback của một handler trên channel được thực thi tuần tự bởi executor quản lý context. Với handler per-channel, code dạng:

```java
private long messagesSeen;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    messagesSeen++;
    ctx.fireChannelRead(msg);
}
```

thường hợp lý **khi tất cả truy cập state đều xảy ra trên executor sở hữu handler**. Nhưng nếu một thread HTTP quản trị hoặc thread pool xử lý nghiệp vụ đọc/ghi `messagesSeen` trực tiếp, cần đồng bộ hoặc điều phối lại.

### 12.2. Chuyển cập nhật state về đúng executor

Một cách an toàn khi tác vụ từ thread khác cần thay đổi session:

```java
// 'ctx' là context sở hữu SessionHandler.
// Callback hoàn thành ở executor khác không sửa Session trực tiếp.
externalFuture.whenComplete((userName, failure) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }

        ConnectionSession s =
            ctx.channel().attr(SessionKeys.SESSION).get();
        if (s == null) {
            return; // Channel đã đóng, state đã cleanup.
        }

        if (failure != null) {
            ctx.close();
            return;
        }

        s.username = userName;
        ctx.writeAndFlush("PROFILE READY\n");
    });
});
```

Đây là mẫu minh họa, cần kiểm soát thêm **executor shutdown/rejection**, timeout, kết quả đến trễ của phiên cũ, và backpressure. Nếu handler được đặt vào `EventExecutorGroup` riêng, sử dụng `ctx.executor()` tương ứng để đảm bảo cùng owner; không mặc định mọi handler đều chạy trên `channel.eventLoop()`.

### 12.3. Đừng lấy ThreadLocal làm session context

```java
// SAI: một event loop thread phục vụ nhiều channel.
private static final ThreadLocal<String> USER = new ThreadLocal<>();

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // USER.get() có thể là giá trị từ callback của kết nối khác.
}
```

Ngay cả khi xóa ThreadLocal trong `finally`, cách này vẫn không phù hợp để duy trì state phiên giữa nhiều callback vì **callback tiếp theo có thể chạy trong bối cảnh khác** và việc xóa mất luôn dữ liệu. Dùng per-channel state và truyền context nghiệp vụ rõ ràng.

## 13. Vòng đời state: active, inactive và handlerRemoved

Tạo đúng state vẫn chưa đủ; phải dọn đúng lúc. Những thứ gắn với phiên có thể gồm token tạm, timer heartbeat, danh sách request pending, kết quả bất đồng bộ, subscriptions và `ByteBuf`.

```mermaid
stateDiagram-v2
    [*] --> Created: Channel được tạo
    Created --> Active: channelActive
    Active --> Authenticated: xác thực hợp lệ
    Active --> Closing: lỗi / timeout / peer đóng
    Authenticated --> Closing: logout / EOF / policy
    Closing --> Inactive: channelInactive
    Inactive --> Cleaned: hủy timer + fail pending + clear attr
    Cleaned --> [*]
```

Sơ đồ phản ánh **trạng thái nghiệp vụ**; lifecycle thực tế có thể có callback `handlerRemoved`, `channelUnregistered` hoặc lỗi đăng ký/khởi tạo, nên cleanup cần an toàn nếu được gọi nhiều lần.

Ví dụ skeleton:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cleanup(ctx);
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cleanup(ctx);
}

private void cleanup(ChannelHandlerContext ctx) {
    ConnectionSession old =
        ctx.channel().attr(SessionKeys.SESSION).getAndSet(null);
    if (old != null) {
        // Nếu Session chứa ScheduledFuture: cancel(false).
        // Nếu chứa ByteBuf sở hữu: release đúng reference.
        // Nếu chứa Promise pending: fail với nguyên nhân đóng channel.
        // Nếu có registry toàn cục: unregister có điều kiện.
    }
}
```

Sử dụng `getAndSet(null)` giúp cleanup theo hướng idempotent: lần gọi đầu lấy session và clear, lần sau thấy null nên không lặp release cùng tài nguyên.

**Chú ý:** việc đặt thuộc tính về null chỉ bỏ reference trong channel; nếu session vẫn được registry, static queue hoặc scheduled task tham chiếu tới thì nó vẫn có thể tồn tại. Trách nhiệm hủy các reference ngoài channel và dừng tác vụ đang chờ thuộc về thành phần đã tạo chúng.

### Một session không nên giữ thông tin nhạy cảm lâu hơn cần thiết

Nếu session lưu credential, access token, nội dung request hay dữ liệu riêng tư, phải xác định thời gian sống và phạm vi quyền truy cập. Trong log/metrics, ưu tiên ID định danh kỹ thuật được che/mã hóa phù hợp thay vì in token/secret.

## 14. Khi kết nối chậm: state và backpressure liên quan nhau

Một connection có thể có hàng trăm response chưa ghi xong vì client đọc chậm. Nếu ứng dụng dùng trường static cho pending writes hoặc request queue, dữ liệu của client này có thể bị gửi nhầm sang client khác hoặc chặn mọi client do chung một queue không được phân vùng.

Đúng hơn:

- Pending outbound được Netty quản lý **theo channel**.
- Request correlation map nên được quản lý **theo channel/session** hoặc có khóa phân biệt connection + request ID phù hợp.
- Backpressure dùng `channel.isWritable()` và `channelWritabilityChanged()` theo từng channel.
- Bộ giới hạn toàn hệ thống có thể tồn tại ở phạm vi application, nhưng không làm mất quota per-connection.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    ConnectionSession session =
        ctx.channel().attr(SessionKeys.SESSION).get();

    if (session != null) {
        boolean canSend = ctx.channel().isWritable();
        // Điều tiết producer tương ứng với channel này.
        updateProducerForChannel(ctx.channel(), canSend);
    }

    ctx.fireChannelWritabilityChanged();
}
```

`updateProducerForChannel` là hàm ứng dụng tự định nghĩa. **Không đơn thuần dừng producer toàn server** khi một client chậm, trừ khi có policy hệ thống được thiết kế rõ ràng.

Các giá trị watermark như `WRITE_BUFFER_WATER_MARK` chỉ là tín hiệu, không tự chặn application tạo dữ liệu. Một per-channel state object có thể theo dõi quota/budget của client cụ thể, giúp tránh hiện tượng một kết nối chiếm hết bộ nhớ.

## 15. State trong TCP, UDP và TLS

### TCP

Một child `SocketChannel` đại diện một kết nối TCP đã accept và có pipeline riêng. State login, parser, timeout hay request pending nên thuộc child channel đó. Nếu server listening channel dùng `ServerBootstrap.handler(...)`, không đặt state của từng client vào handler của **server channel**.

### UDP

`NioDatagramChannel` nhận datagram từ nhiều remote peers trên **một channel**, nên channel attribute **không tự tương đương một session cho mỗi UDP peer**. Nếu giao thức UDP cần state riêng theo thiết bị, phải dùng key theo peer identity/session protocol với cơ chế xác thực, expiration, giới hạn bộ nhớ và xử lý IP/port thay đổi phù hợp.

Ví dụ:

```text
Một UDP Channel:
  Datagram A từ 192.0.2.10:42000 -> PeerSession A
  Datagram B từ 192.0.2.20:43000 -> PeerSession B

Không lưu currentPeer static.
Không dùng một Channel.attr(Session) duy nhất nếu channel nhận nhiều peer
và giao thức yêu cầu session riêng cho mỗi peer.
```

UDP địa chỉ nguồn có thể bị NAT thay đổi hoặc giả mạo trong một số bối cảnh. Không xem IP/port là xác thực danh tính nếu chưa có cơ chế bảo vệ thích hợp.

### TLS

Một TLS connection có trạng thái handshake và mật mã riêng; `SslHandler` phải được cấu hình đúng cho từng channel. Không dùng một instance `SslHandler` hoặc dữ liệu phiên TLS per-connection làm trường static. Cấu hình `SslContext` có thể được tạo và **chia sẻ ở cấp ứng dụng** khi phù hợp; phân biệt context cấu hình với session/engine riêng của kết nối.

## 16. Kiểm thử bằng EmbeddedChannel: chứng minh hai client độc lập

`EmbeddedChannel` giúp kiểm thử pipeline và vòng đời handler trong bộ nhớ, không cần mở TCP socket. Đây là cách tốt để bắt lỗi static state vì ta có thể tạo **hai channel trong cùng một JVM** rồi gửi thông điệp đan xen.

### 16.1. Test handler counter theo instance

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PerChannelCounterTest {

    private static final class Counter
            extends SimpleChannelInboundHandler<String> {
        private int count; // Instance field, mỗi channel có Handler riêng.

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String msg) {
            count++;
            ctx.writeAndFlush("COUNT " + count);
        }
    }

    @Test
    void interleavedMessagesDoNotShareCounter() {
        EmbeddedChannel alice = new EmbeddedChannel(new Counter());
        EmbeddedChannel bob = new EmbeddedChannel(new Counter());
        try {
            alice.writeInbound("first");
            bob.writeInbound("first");
            alice.writeInbound("second");

            assertEquals("COUNT 1", alice.readOutbound());
            assertEquals("COUNT 2", alice.readOutbound());
            assertEquals("COUNT 1", bob.readOutbound());
        } finally {
            alice.finishAndReleaseAll();
            bob.finishAndReleaseAll();
        }
    }
}
```

Nếu `count` bị đổi thành `static int count`, trong cùng JVM và khi Alice/Bob gửi message đan xen, kết quả Bob dự kiến `COUNT 1` không còn đúng. Đó là test đơn giản phơi bày lỗi isolation ngay cả khi không có nhiều thread.

### 16.2. Test Channel.attr có cùng key nhưng value riêng

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelAttributeIsolationTest {
    private static final AttributeKey<String> USER =
        AttributeKey.valueOf(
            ChannelAttributeIsolationTest.class, "user");

    @Test
    void sameStaticKeyStoresIndependentValues() {
        EmbeddedChannel first = new EmbeddedChannel();
        EmbeddedChannel second = new EmbeddedChannel();

        try {
            first.attr(USER).set("alice");
            second.attr(USER).set("bob");

            assertEquals("alice", first.attr(USER).get());
            assertEquals("bob", second.attr(USER).get());

            first.attr(USER).set(null);
            assertNull(first.attr(USER).get());
            assertEquals("bob", second.attr(USER).get());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
```

Bài test cho thấy `AttributeKey` **static** là hợp lệ, vì state thật nằm trong mỗi `Channel`. Đây là lý do quy tắc đúng không phải “cấm mọi trường static”, mà là **không lưu dữ liệu riêng của một kết nối trong field static dùng chung**.

### 16.3. Bảng kiểm thử nên có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai client LOGIN khác nhau | `WHOAMI` của từng client không bị lẫn |
| Hai channel chia sẻ một static AttributeKey | Giá trị attribute vẫn độc lập |
| Counter per-handler được tạo trong initializer | Mỗi channel tăng counter riêng |
| Cố ý đổi counter thành static | Test isolation thất bại có thể tái hiện |
| Channel A đóng, B vẫn active | Cleanup A không xóa session B |
| A reconnect thành channel mới | Timer/registry cũ không xóa state channel mới |
| SimpleChannelInboundHandler giữ ByteBuf | Retain/copy/release cân bằng, không leak |
| Producer gửi nhiều message tới client chậm | Queue và quota chỉ ảnh hưởng channel đó đúng policy |
| Handler @Sharable chạy từ nhiều event loop | Không có mutable state per-channel trong field chung |
| UDP nhiều peer cùng một DatagramChannel | Peer state được phân biệt theo protocol, không gộp tất cả thành một session |
| TLS hai kết nối cùng SslContext | Mỗi kết nối có handler/engine/session riêng |

**Giới hạn:** `EmbeddedChannel` kiểm thử pipeline, handler và reference counting; nó không xác minh packetization TCP thật, TCP/UDP reachability, TLS handshake qua mạng hoặc hành vi kernel dưới tải. Cần bổ sung socket integration test cho các tầng đó.

## 17. Một phương pháp review thiết kế Handler

Khi đọc một handler Netty mới, hãy kiểm tra theo thứ tự:

1. **Ownership:** object nào sở hữu session, message hoặc timer này? Một channel, một request, hay toàn ứng dụng?
2. **Scope:** field này là static, instance hay local? Nếu instance, handler có được tạo mới cho từng channel không?
3. **Sharability:** có `@Sharable` không? Mọi mutable field trong handler chia sẻ có thread-safe và không chứa dữ liệu phiên không?
4. **Lifecycle:** data được tạo lúc nào; xóa khi `channelInactive`, `handlerRemoved`, timeout hoặc shutdown như thế nào?
5. **Concurrency:** ai được ghi state? Callback đã offload sang thread khác chưa? Có quy tắc điều phối trên owner executor không?
6. **ByteBuf:** ai retain, copy, release? Có giữ buffer sau callback hoặc trong static map không?
7. **Security:** liệu state của client A có thể ảnh hưởng kết quả xác thực/phân quyền của client B không?
8. **Resource limits:** bao nhiêu pending request, timer và byte được giữ cho mỗi connection? Có quota chung và quota riêng không?
9. **Testing:** có bài test hai channel gửi thông điệp đan xen và đóng một channel rồi kiểm tra channel còn lại không?
10. **Observability:** log/metric có chỉ rõ channel ID hoặc request ID mà không làm lộ payload/token không?

### Những dấu hiệu cần sửa ngay

```java
static String userId;
static Channel currentChannel;
static ByteBuf lastFrame;
static Map<String, Session> sessions = new HashMap<>();
@Sharable
class UserHandler { String username; }
```

Không phải mọi global map đều sai, nhưng với registry thật cần concurrent policy, quyền đăng ký, cleanup, quota và thiết kế theo nhiều kết nối. Nếu mục tiêu chỉ là nhớ tên người dùng của client hiện tại, một `Channel.attr` hoặc handler per-channel đơn giản và an toàn hơn.

## 18. Câu hỏi tự kiểm tra

1. Vì sao `static String currentUser` bị sai ngay cả khi toàn bộ channel chạy trên một event loop duy nhất?
2. Sự khác nhau giữa **thread safety** và **session isolation** là gì? Dùng `AtomicReference<String>` có sửa được lỗi user bị lẫn không?
3. Tại sao `ThreadLocal<User>` không đại diện cho state của một TCP channel trong Netty?
4. Khi nào đặt state vào instance field của handler là đủ? Khi nào nên dùng `Channel.attr`?
5. Vì sao `static final AttributeKey<Session>` có thể đúng, nhưng `static final Session` lại thường sai?
6. Nếu gắn cùng một object `Session` vào hai channel khác nhau bằng attribute, kết quả có thực sự độc lập không?
7. Một handler có `@Sharable` nhưng có `private String username`. Cần thay đổi thiết kế thế nào?
8. Sự khác nhau giữa `SslContext` có thể dùng chung và `SslHandler` theo kết nối là gì?
9. Vì sao không nên lưu một inbound `ByteBuf` vào field static sau callback của `SimpleChannelInboundHandler`?
10. Khi A reconnect thành một channel mới, vì sao callback `channelInactive` của A cũ có thể xóa nhầm registry entry của A mới?
11. Khi nào `ConcurrentHashMap<Id, Channel>` ở cấp ứng dụng là hợp lý? Ngoài thread safety, cần những bảo đảm gì?
12. Tại sao `Channel.attr` chưa đủ để tách phiên người dùng trong một UDP `DatagramChannel` nhận nhiều peer?
13. Khi một worker thread khác nhận kết quả xác thực, nên cập nhật session Netty bằng cách nào?
14. Nếu client đọc chậm, hệ thống nên áp dụng backpressure per-channel hay dùng một biến static `isSlowClient`?
15. Để kiểm tra lỗi lẫn phiên, vì sao nên tạo hai `EmbeddedChannel` và gửi message đan xen thay vì chỉ test từng channel riêng rẽ?

**Bài thực hành:** chạy ví dụ `SessionServer`, mở hai kết nối client và kiểm tra lệnh `LOGIN/WHOAMI/COUNT`. Sau đó cố tình đổi username thành static, viết test hai `EmbeddedChannel` để phát hiện Alice nhận danh tính Bob. Sửa bằng `Channel.attr`, bổ sung cleanup trong `channelInactive` và kiểm tra đóng một connection không làm ảnh hưởng connection còn lại. Mở rộng với một `@Sharable GlobalMetricsHandler` để so sánh *metric tổng hợp* và *state riêng kết nối*. Cuối cùng, thử `ByteBuf` có reference counting, timer theo channel và viết test giải phóng resource khi channel đóng.

## 19. Ghi nhớ

**Không đặt dữ liệu riêng của một kết nối vào trường `static`.** Một trường static của Java được dùng chung giữa các instance của lớp, nên dễ làm lẫn user, request, buffer, channel hoặc timeout giữa nhiều client. Tùy nhu cầu, hãy tạo **handler instance riêng trong `ChannelInitializer`** hoặc lưu session trong **`Channel.attr(static final AttributeKey)`**; key được chia sẻ nhưng value phải gắn với từng channel. Chỉ chia sẻ handler qua `@Sharable` khi field/state thực sự phù hợp, thread-safe và không giữ dữ liệu phiên. Dọn state, timer, buffer và registry khi channel đóng; xử lý executor và backpressure theo owner rõ ràng. Dùng `EmbeddedChannel` với nhiều channel để chứng minh isolation và kết hợp kiểm thử TCP/UDP/TLS thực tế khi triển khai.
