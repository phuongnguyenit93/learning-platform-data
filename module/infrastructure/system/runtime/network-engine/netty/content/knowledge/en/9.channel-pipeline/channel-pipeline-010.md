# User event và giao tiếp điều khiển trong Pipeline

Trong chương **Pipeline** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, `ChannelPipeline` không chỉ vận chuyển byte và thông điệp dữ liệu. Nó còn truyền những **sự kiện điều khiển** (*user events*) giữa các `ChannelHandler`, chẳng hạn: một kết nối đã vượt qua bước khởi tạo giao thức, không nhận dữ liệu trong thời gian quy định, TLS handshake hoàn tất, input TCP đã shutdown hoặc một phiên cần chuyển sang chế độ draining.

User event có thể do **Netty hoặc handler của ứng dụng** tạo ra. Khi được phát qua pipeline, nó đến những inbound handler ở phía sau điểm phát thông qua `userEventTriggered(ChannelHandlerContext ctx, Object evt)`. Sự kiện này là tín hiệu **nội bộ trong pipeline của một Channel**; nó **không tự trở thành gói tin TCP/UDP gửi cho peer**.

Bài học tập trung vào ý nghĩa và hướng lan truyền của sự kiện, cách phát/tiếp nhận/forward event, cách dùng event có kiểu rõ ràng và những rủi ro về thứ tự, luồng thực thi, ownership của `ByteBuf`, backpressure và kiểm thử bằng `EmbeddedChannel`.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `channelRead(...)` (dữ liệu), `userEventTriggered(...)` (sự kiện điều khiển), `exceptionCaught(...)` (lỗi) và các lifecycle callbacks.
2. Giải thích **inbound propagation** từ head tới tail của pipeline, kể cả khi sự kiện bắt đầu ở giữa pipeline.
3. Dùng đúng `ctx.fireUserEventTriggered(evt)` so với `ctx.pipeline().fireUserEventTriggered(evt)`; biết vì sao gọi sai vị trí có thể làm handler chạy lại.
4. Viết custom event bất biến, nhận biết event theo loại và chuyển tiếp event cho handler kế tiếp.
5. Xử lý các sự kiện quen thuộc: `IdleStateEvent`, `SslHandshakeCompletionEvent` và `ChannelInputShutdownEvent`.
6. Xây một TCP server minh họa tín hiệu `READY`, `DRAINING` và idle timeout mà không biến event thành dữ liệu mạng.
7. Kiểm tra propagation, event bị chặn và thay đổi trạng thái bằng `EmbeddedChannel`; bảo vệ luồng EventLoop và tài nguyên tham chiếu.

## 2. User event là gì và không phải là gì?

Một `ChannelInboundHandler` có thể nhận nhiều nhóm callback khác nhau:

| Nhóm tín hiệu | API quan sát | Ví dụ | Ý nghĩa chính |
| --- | --- | --- | --- |
| **Dữ liệu inbound** | `channelRead(ctx, msg)` | `ByteBuf`, `DatagramPacket`, request đã decode | Thông điệp đi vào pipeline |
| **User event** | `userEventTriggered(ctx, evt)` | Idle, TLS handshake, input shutdown, custom control signal | Thông tin điều khiển liên quan Channel/pipeline |
| **Lỗi** | `exceptionCaught(ctx, cause)` | Decoder lỗi, I/O error, handler ném exception | Đường truyền thông báo lỗi |
| **Vòng đời** | `channelRegistered`, `channelActive`, `channelInactive` | Kết nối bắt đầu/kết thúc, Channel được đăng ký | Thay đổi trạng thái Channel |
| **Flow control** | `channelWritabilityChanged` | Write buffer quá ngưỡng rồi phục hồi | Tình trạng tiếp nhận outbound |
| **Hoàn thành thao tác I/O** | `ChannelFuture.addListener` | `writeAndFlush` thành công/thất bại | Kết quả một thao tác bất đồng bộ cụ thể |

**User event không phải kiểu đóng gói một TCP message mới.** Nếu client gửi chuỗi `HELLO\n`, Netty đầu tiên đọc byte rồi decoder sinh ra message (ví dụ `String`). Một handler có thể *quyết định* chuyển message `HELLO` thành custom event `SessionReadyEvent`. Việc chuyển đổi này thuộc logic ứng dụng; không có cơ chế TCP tự động phát sự kiện `READY` chỉ vì một chuỗi byte xuất hiện.

**User event cũng không phải cách duy nhất để truyền trạng thái.** Có thể dùng `Channel.attr(AttributeKey<T>)` để giữ trạng thái theo kết nối, hoặc biến của handler riêng từng Channel. Event thích hợp cho thông báo “đã có chuyển biến/điều kiện mới” để những handler phía sau phản ứng; attribute thích hợp cho dữ liệu có thể truy vấn tại nhiều thời điểm.

### 2.1. Ví dụ đời thực

Giả sử một server TCP có pipeline:

```text
Frame Decoder → Protocol Negotiator → Session Gate → Business Handler → Audit
```

- Decoder biến byte thành thông điệp hợp lệ.
- Negotiator phát hiện lệnh mở đầu và thông báo **`SessionReadyEvent`**.
- Session Gate nhận event, chuyển trạng thái phiên từ `INIT` sang `READY`.
- Business Handler xử lý dữ liệu bình thường sau khi phiên sẵn sàng.
- Audit Handler có thể nhận cùng event nếu các handler trước **forward** sự kiện.

Nếu Session Gate quyết định dừng propagation, Audit Handler đặt sau nó sẽ **không** thấy event đó. Đây là thiết kế có chủ đích được phép, nhưng khi vô tình quên forward sẽ tạo bug khó nhận ra.

## 3. User event đi theo hướng inbound của pipeline

Trong Netty, `userEventTriggered` là một **inbound event**. Pipeline có thứ tự handler, và các sự kiện inbound được chuyển **theo hướng từ head về tail**, bỏ qua những context không hỗ trợ inbound.

```mermaid
flowchart LR
    H["HEAD"] --> A["A<br/>FrameDecoder"]
    A --> B["B<br/>ProtocolHandler"]
    B --> C["C<br/>SessionHandler"]
    C --> D["D<br/>AuditHandler"]
    D --> T["TAIL"]
    B -->|"ctx.fireUserEventTriggered(evt)"| C
```

Giả sử handler B thực hiện:

```java
ctx.fireUserEventTriggered(new SessionReadyEvent("v1"));
```

Sự kiện sẽ được tìm và chuyển tới **inbound handler tiếp theo sau B**, có thể là C, rồi D nếu C tiếp tục forward. Nó **không tự quay ngược về A**. Nếu B nhận được event do một handler trước phát và muốn C/D xử lý, B thường phải gọi `ctx.fireUserEventTriggered(evt)`.

### 3.1. Callback nhận và forward event

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt instanceof SessionReadyEvent) {
        SessionReadyEvent ready = (SessionReadyEvent) evt;
        System.out.println("Session version: " + ready.version());
    }
    ctx.fireUserEventTriggered(evt);
}
```

Có hai điểm phải đọc đúng:

1. **Nhận và xử lý** sự kiện ở handler hiện tại không mặc nhiên có nghĩa những handler sau cũng phải được thông báo; trách nhiệm forward thuộc logic của handler.
2. `ctx.fireUserEventTriggered(evt)` chuyển tiếp từ **ngay sau context hiện tại**. Nếu cố ý “consume” event (ví dụ sự kiện riêng không nên phát tới những handler tiếp theo), có thể không forward, nhưng phải ghi rõ mục đích và dọn tài nguyên của event nếu ứng dụng sở hữu tài nguyên đó.

Đối với `ChannelInboundHandlerAdapter`, implementation mặc định của `userEventTriggered` **chuyển tiếp event**. Nếu override callback và không gọi `super.userEventTriggered(ctx, evt)` hoặc `ctx.fireUserEventTriggered(evt)`, bạn đã thay đổi hành vi mặc định và có thể chặn propagation.

**Tránh forward hai lần:** Chỉ dùng **một trong hai** cách `super.userEventTriggered(ctx, evt)` hoặc `ctx.fireUserEventTriggered(evt)` cho mỗi nhánh cần chuyển tiếp, không gọi cả hai với cùng event nếu không cố ý nhân đôi.

### 3.2. Event không tự broadcast tới toàn bộ Channel

`ctx.fireUserEventTriggered(evt)` chỉ chạy dọc **pipeline của cùng một Channel**, từ vị trí context đó trở đi. Nó không broadcast tới:

- Mọi Channel trong `EventLoopGroup`.
- Mọi client TCP đang kết nối.
- Các pipeline của những socket khác.
- Máy phía bên kia của kết nối mạng.

Nếu cần gửi một lệnh tới nhiều Channel, application phải có cơ chế quản lý danh sách kết nối, ví dụ `ChannelGroup`, và phân phối từng event/command có kiểm soát. Nếu cần peer nhận một lệnh, phải **mã hóa lệnh thành thông điệp giao thức** và ghi ra socket bằng đường outbound; không thể thay bằng một user event cục bộ.

## 4. `ctx.fireUserEventTriggered` khác gì `pipeline.fireUserEventTriggered`?

Hai API có cùng mục đích phát inbound user event nhưng **khác điểm bắt đầu**.

| API | Điểm bắt đầu tìm inbound handler | Trường hợp sử dụng |
| --- | --- | --- |
| `ctx.fireUserEventTriggered(evt)` | **Sau** handler context hiện tại | Một handler đã xử lý dữ liệu/sự kiện và muốn thông báo cho phần pipeline phía sau |
| `ctx.pipeline().fireUserEventTriggered(evt)` | **Đầu** pipeline (head) | Tác nhân bên ngoài pipeline hoặc thành phần điều phối cần đưa control signal đi qua toàn bộ chuỗi inbound |
| `channel.pipeline().fireUserEventTriggered(evt)` | Đầu pipeline của Channel được chỉ định | Phát một tín hiệu cho kết nối từ component quản lý Channel, thường quay về EventLoop trước khi thay đổi state |
| `ctx.fireChannelRead(msg)` | Sau context hiện tại, nhưng là **dữ liệu inbound** | Chuyển tiếp message, không phải custom user event |
| `ctx.writeAndFlush(msg)` | Outbound từ context hiện tại hướng về head | Gửi message qua codec outbound tới socket; không phải phát user event |

### 4.1. Vì sao phát từ đầu pipeline bên trong một handler có thể nguy hiểm?

Xem pipeline:

```text
HEAD → A → B → C → TAIL
```

B đang xử lý một event do A phát. Nếu B gọi `ctx.pipeline().fireUserEventTriggered(evt)`, event bắt đầu **lại từ HEAD**, đi qua A rồi B. Nếu B lặp lại cùng hành động, bạn có thể tạo vòng phát event vô hạn hoặc xử lý trùng.

```java
// BÊN TRONG handler B: nên chuyển tiếp theo hướng inbound.
ctx.fireUserEventTriggered(evt);       // Tiếp tục sau B.

// KHÔNG dùng cách sau chỉ để "forward" từ B:
ctx.pipeline().fireUserEventTriggered(evt); // Bắt đầu lại từ HEAD.
```

Ngược lại, khi một task quản lý bên ngoài pipeline chủ động gửi lệnh “đi vào pipeline từ đầu”, `pipeline.fireUserEventTriggered` có thể là lựa chọn đúng, miễn là không vô tình kích hoạt lại chính nguồn phát.

### 4.2. Event và inbound/outbound có hướng khác nhau

Một pipeline có thể được hình dung:

```text
Inbound events:       HEAD → Decoder → State → Audit → TAIL
                      channelRead / userEventTriggered

Outbound operations:  HEAD ← Encoder ← State ← Audit ← TAIL
                      write / flush / writeAndFlush
```

Khi ở `StateHandler` và gọi `ctx.writeAndFlush("READY\n")`, Netty đi ngược về những **outbound handler đứng trước context hiện tại**, trong đó có `StringEncoder` nếu được đặt phù hợp. Nếu gọi `channel.writeAndFlush(...)` từ Channel, outbound traversal thường bắt đầu từ tail. Sự khác biệt về điểm bắt đầu cũng quan trọng khi thiết kế pipeline có nhiều outbound handler.

Không được “phát dữ liệu” bằng `fireUserEventTriggered` rồi mong `StringEncoder` hoạt động; encoder nhận outbound write, không phải inbound user event.

## 5. Event sẵn có của Netty cần nhận biết

Netty sử dụng user event để tách tín hiệu điều khiển khỏi dữ liệu thông thường. Các loại đáng gặp:

| Event | Nguồn phát thường gặp | Thông tin ứng dụng có thể xử lý |
| --- | --- | --- |
| `IdleStateEvent` | `IdleStateHandler` | Channel không có hoạt động đọc/ghi theo thời gian cấu hình; cân nhắc heartbeat hoặc timeout |
| `SslHandshakeCompletionEvent` | `SslHandler` | TLS handshake thành công hoặc thất bại, quyết định cho phép bước giao thức cần TLS |
| `ChannelInputShutdownEvent` | Transport socket với half-closure phù hợp | Chiều input TCP đã kết thúc nhưng chiều output có thể còn dùng được |
| `ChannelInputShutdownReadComplete` | Transport hỗ trợ half-close | Giai đoạn sau khi input đã shutdown và hoàn thành việc đọc theo transport |
| Custom event, ví dụ `SessionReadyEvent` | Handler của ứng dụng | Phiên đã sẵn sàng sau bước thương lượng ứng dụng |
| Custom event, ví dụ `DrainingEvent` | Logic vận hành/phiên | Ngừng nhận request mới hoặc chuyển chính sách xử lý |

Tên event không quyết định ý nghĩa bảo mật hoặc nghiệp vụ. Ví dụ `SslHandshakeCompletionEvent` thành công xác nhận bước TLS handshake, **không đồng nghĩa** người dùng đã được cấp quyền ở tầng ứng dụng. Tương tự, `IdleStateEvent` không chứng minh peer đã chết; nó chỉ mô tả việc **không quan sát được hoạt động** theo điều kiện timer cấu hình.

### 5.1. Nhận `IdleStateEvent`

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt instanceof IdleStateEvent) {
        IdleStateEvent idle = (IdleStateEvent) evt;
        if (idle.state() == IdleState.READER_IDLE) {
            // Ví dụ chính sách: đóng kết nối khi quá lâu không nhận dữ liệu.
            ctx.close();
        }
    }
    ctx.fireUserEventTriggered(evt);
}
```

Đoạn code minh họa cần import từ `io.netty.handler.timeout`. `IdleStateHandler` phải nằm trong inbound path **trước** handler quan sát sự kiện. Reader idle khác với tổng deadline request: một client cứ gửi một byte định kỳ vẫn có thể tránh idle timeout, nên giao thức sản xuất cần deadline và quota riêng.

### 5.2. Nhận kết quả TLS handshake

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent tls =
            (SslHandshakeCompletionEvent) evt;
        if (tls.isSuccess()) {
            // Giao thức có thể bắt đầu bước cần kênh TLS.
        } else {
            System.err.println("TLS handshake failed: " + tls.cause());
            ctx.close();
        }
    }
    ctx.fireUserEventTriggered(evt);
}
```

Đây chỉ là minh họa xử lý event. Muốn TLS an toàn còn cần cấu hình `SslContext`, certificate/trust, phiên bản giao thức, hostname validation ở client và các chính sách authorization thích hợp. Không đưa secret, token hoặc toàn bộ certificate vào log event.

### 5.3. Nhận input shutdown của TCP half-close

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt == ChannelInputShutdownEvent.INSTANCE) {
        // TCP input không còn dữ liệu mới; có thể tổng kết rồi gửi response.
        ctx.writeAndFlush("input completed\n");
    }
    ctx.fireUserEventTriggered(evt);
}
```

Với server TCP, muốn giữ output sau khi peer gửi FIN thường cần cấu hình `.childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)` cho accepted child Channel. Nếu không cho phép half-close, Netty thường đóng toàn bộ Channel khi đọc đến EOF. `channelReadComplete` **không** phải tín hiệu input EOF.

## 6. Thiết kế custom event có kiểu rõ ràng

Custom event có thể là một `enum` hoặc một object bất biến. Nên dùng **kiểu có tên rõ ràng** thay cho so sánh chuỗi mơ hồ trong mọi handler.

Ví dụ event dạng enum khi không cần payload:

```java
enum ControlSignal {
    READY,
    DRAINING
}
```

Nếu event mang thông tin, dùng lớp bất biến:

```java
final class SessionReadyEvent {
    private final String protocolVersion;

    SessionReadyEvent(String protocolVersion) {
        this.protocolVersion = protocolVersion;
    }

    String protocolVersion() {
        return protocolVersion;
    }
}
```

Ví dụ này tương thích với Java 8+. Trong chương trình thực tế, validate dữ liệu khi tạo event, dùng field `final`, tránh chia sẻ collection hoặc buffer mutable mà không có hợp đồng sở hữu. Nếu dùng Java record ở Java 17+, có thể biểu diễn một DTO đơn giản, nhưng vẫn cần chú ý tới các member mutable.

**Đặt tên theo sự kiện đã xảy ra hoặc yêu cầu có ý nghĩa:** `SessionReadyEvent` diễn đạt trạng thái đã đạt được, còn `BeginDrainCommand` diễn đạt yêu cầu chuyển trạng thái. Phân biệt **notification** với **command** giúp quyết định ai có thẩm quyền chuyển state và ai chỉ quan sát, đặc biệt khi hệ thống có nhiều handler.

### 6.1. Custom event không phải cơ chế phân quyền

Một handler bất kỳ có thể phát custom event trong pipeline nếu nó được lập trình làm vậy. Vì thế không nên xem “đã nhận `AuthenticatedEvent`” là bằng chứng đáng tin cậy độc lập với quy trình xác thực.

Ví dụ việc chuyển từ `HELLO` sang `READY` ở phần thực hành chỉ là **giao thức chào hỏi đồ chơi**. Trong sản phẩm thật, các lệnh điều khiển nhạy cảm như `DRAIN`, shutdown, thay đổi hạn mức hoặc cấp quyền phải được kiểm soát bởi nguồn tin cậy và chính sách authorization. Không cho client gửi một chuỗi bất kỳ rồi tự nâng trạng thái bảo mật.

### 6.2. Sở hữu payload và chi phí event

Sự kiện là một object được chuyển qua các handler theo cùng Channel. Nếu payload chỉ gồm primitive, `String` bất biến hoặc DTO nhỏ, việc forward thường đơn giản. Nếu event giữ `ByteBuf` hoặc đối tượng reference-counted, bạn phải thiết kế rõ:

- Ai tạo và giữ reference?
- Ai được phép chuyển tiếp, giữ lại hoặc sử dụng sau callback?
- Khi event bị consume hoặc Channel đóng, ai `release()`?
- Khi event sang executor khác, object có được truy cập đồng thời an toàn không?

`fireUserEventTriggered(evt)` không tự biến custom event thành một hệ thống quản lý ownership. Cách an toàn nhất cho **control events** là giữ payload gọn, bất biến và không mang buffer mạng nếu không thật sự cần.

## 7. Ví dụ hoàn chỉnh: TCP server dùng user event làm control signal

Ví dụ **Netty 4.x với Java NIO** bên dưới mở server tại `127.0.0.1:9095`. Giao thức chỉ để minh họa propagation:

- Client gửi `HELLO\n`; `CommandRouter` đổi message này thành user event `ControlSignal.READY`.
- `SessionHandler` nhận `READY`, đánh dấu phiên sẵn sàng và trả `READY\n` ra TCP.
- Những dòng tiếp theo được xem là dữ liệu thông thường; server trả `DATA: ...` khi phiên ready.
- Sau 15 giây kể từ khi Channel active, một timer **nội bộ** phát `ControlSignal.DRAINING` từ đầu pipeline. Handler chuyển sang chế độ từ chối dữ liệu mới, trả `DRAINING\n`.
- `IdleStateHandler` phát `IdleStateEvent` nếu không nhận dữ liệu trong 30 giây; handler xử lý timeout và đóng kết nối.
- `AuditHandler` nằm phía sau quan sát custom event nếu những handler trước đã forward.

Ở đây `DRAINING` được sinh từ **timer của server**, không phải một “lệnh quản trị” mà client có quyền gửi. Toàn bộ ví dụ dùng loopback, **không có xác thực và không dành cho production**.

```mermaid
flowchart LR
    TCP["TCP bytes"] --> FRAME["LineBasedFrameDecoder"]
    FRAME --> DEC["StringDecoder"]
    DEC --> ROUTER["CommandRouter"]
    ROUTER -->|"HELLO → fireUserEventTriggered(READY)"| STATE["SessionHandler"]
    ROUTER -->|"message khác → fireChannelRead"| STATE
    STATE -->|"fireUserEventTriggered"| AUDIT["AuditHandler"]
    TIMER["Server timer"] -->|"pipeline.fireUserEventTriggered(DRAINING)"| STATE
    STATE -->|"writeAndFlush"| ENC["StringEncoder / outbound"]
    ENC --> NET["TCP response"]
```

Sơ đồ giản lược hướng xử lý. Trên pipeline thật, outbound write bắt đầu từ context hiện tại và đi ngược về head qua encoder; event phát từ `pipeline.fireUserEventTriggered` đi qua các inbound handler theo thứ tự của pipeline.

### 7.1. Mã Java

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class PipelineUserEventServer {

    enum ControlSignal {
        READY,
        DRAINING
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("idle",
                                new IdleStateHandler(
                                    30, 0, 0, TimeUnit.SECONDS))
                            .addLast("router", new CommandRouter())
                            .addLast("state", new SessionHandler())
                            .addLast("audit", new AuditHandler());
                    }
                })
                .bind("127.0.0.1", 9095)
                .sync() // Chờ ở main thread, không chặn EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9095");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Chuyển một lệnh text thành event nội bộ.
    private static final class CommandRouter
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            if ("HELLO".equals(msg)) {
                // Bắt đầu sau context router, không quay lại đầu pipeline.
                ctx.fireUserEventTriggered(ControlSignal.READY);
            } else {
                // Đây là data message bình thường; tiếp tục channelRead.
                ctx.fireChannelRead(msg);
            }
        }
    }

    private static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {
        private boolean ready;
        private boolean draining;
        private ScheduledFuture<?> drainTask;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Timer nội bộ: phát control event bắt đầu từ HEAD.
            drainTask = ctx.executor().schedule(() -> {
                if (ctx.channel().isActive()) {
                    ctx.pipeline().fireUserEventTriggered(
                        ControlSignal.DRAINING);
                }
            }, 15, TimeUnit.SECONDS);

            ctx.fireChannelActive();
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt == ControlSignal.READY) {
                if (!draining) {
                    ready = true;
                    ctx.writeAndFlush("READY\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            } else if (evt == ControlSignal.DRAINING) {
                draining = true;
                ctx.writeAndFlush("DRAINING\n")
                    .addListener(
                        ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
            } else if (evt instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) evt;
                if (idle.state() == IdleState.READER_IDLE) {
                    ctx.writeAndFlush("IDLE_TIMEOUT\n")
                        .addListener(ChannelFutureListener.CLOSE);
                }
            }

            // AuditHandler phía sau cũng được thông báo.
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (!ready) {
                ctx.writeAndFlush("ERROR: send HELLO first\n");
            } else if (draining) {
                ctx.writeAndFlush("REJECT: draining\n");
            } else {
                ctx.writeAndFlush("DATA: " + line + "\n");
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (drainTask != null) {
                drainTask.cancel(false);
                drainTask = null;
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }

    private static final class AuditHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            // Ghi loại event, tránh log toàn bộ dữ liệu nhạy cảm.
            System.out.println("channel="
                + ctx.channel().id().asShortText()
                + " event=" + evt.getClass().getSimpleName()
                + " value=" + (evt instanceof ControlSignal ? evt : ""));
            ctx.fireUserEventTriggered(evt);
        }
    }
}
```

**Giải thích kỹ thuật:**

1. `LineBasedFrameDecoder` và `StringDecoder` chuyển TCP byte stream thành `String`. `StringEncoder` đứng **trước `SessionHandler`** trong pipeline, nên `ctx.writeAndFlush(String)` từ `SessionHandler` đi ngược qua encoder để ghi byte.
2. `CommandRouter` dùng `channelRead` để nhận text. Với `HELLO`, nó phát **user event**; các chuỗi khác là data message và được chuyển tiếp bằng `fireChannelRead`.
3. `SessionHandler` xử lý cả **control event** và **data message** nhưng ở hai callback khác nhau. `READY` chỉ là trạng thái giao thức minh họa, không phải xác thực.
4. `SessionHandler.channelActive` dùng `schedule` tạo timer nội bộ. Timer chạy trên executor của handler mặc định, rồi dùng `pipeline.fireUserEventTriggered` để gửi `DRAINING` từ đầu. Event đi qua router đến state và audit.
5. `IdleStateHandler` phát `IdleStateEvent` khi reader idle; state handler gửi thông báo và đóng sau completion của thao tác ghi.
6. `AuditHandler` chỉ thấy những event mà handler trước đã chuyển tiếp. Nó không nhận message `DATA` vì `SessionHandler` tiêu thụ `String` ở `channelRead0` theo thiết kế.
7. `drainTask.cancel(false)` khi Channel inactive nhằm tránh một timer giữ tham chiếu tới Channel không còn dùng được. `false` không yêu cầu interrupt một task đang chạy.
8. Những callback trong pipeline mặc định của một child Channel thường chạy trên cùng worker EventLoop, nên các biến `ready` và `draining` của handler theo Channel được cập nhật tuần tự.

`CommandRouter` dùng `ChannelInboundHandlerAdapter` và forward `String` bằng `ctx.fireChannelRead(msg)`. Vì `String` không phải đối tượng reference-counted, cách chuyển tiếp này không gây double-release. **Không sao chép nguyên mẫu cho `ByteBuf` mà thiếu kế hoạch ownership**. Trong ví dụ, handler `SimpleChannelInboundHandler<String>` ở phía sau tiêu thụ message, không cần tự giải phóng `ByteBuf` đã decode ở tầng trước.

### 7.2. Chạy trên loopback

Với client TCP text như `nc`:

```bash
nc 127.0.0.1 9095
HELLO
first
second
```

Phản hồi khi gửi nhanh trước timer:

```text
READY
DATA: first
DATA: second
```

Sau khoảng 15 giây kể từ khi Channel active, server có thể phát thêm:

```text
DRAINING
```

Từ đó dữ liệu mới được phản hồi bằng `REJECT: draining`. Nếu không có inbound data trong 30 giây liên tục, ứng dụng có thể nhận `IDLE_TIMEOUT` rồi đóng Channel. Thứ tự giữa thông báo timeout, timer DRAINING và dữ liệu phụ thuộc thời điểm gửi, executor và trạng thái kết nối; **không** xem output minh họa là lời hứa về lịch đến mili-giây.

**Giới hạn của demo:** Chỉ bind loopback; chưa có TLS, xác thực, giới hạn kết nối, quota, write backpressure đầy đủ, deadline toàn phiên, shutdown có drain thực sự hoặc metrics production. Một server thật phải xác định chính sách khi client gửi quá nhanh, khi outbound buffer đầy và khi timer đến đúng lúc Channel đóng.

## 8. Event, Channel state và giao tiếp giữa các handler

### 8.1. User event là tín hiệu, state mới quyết định hành vi sau đó

Event `READY` chỉ được phát một lần hay nhiều lần tùy producer. Handler nên có chính sách **idempotent** nếu event có thể bị lặp, ví dụ chỉ chuyển `INIT → READY` một lần. Trong demo, nhận nhiều `READY` có thể sinh nhiều dòng trả lời `READY`, vì mã tối giản để quan sát. Production nên chặn sự kiện không hợp lệ theo trạng thái và ghi lại reason.

Một state machine rõ ràng có thể là:

```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> READY: SessionReadyEvent
    READY --> DRAINING: BeginDrainEvent
    INIT --> DRAINING: BeginDrainEvent
    READY --> CLOSED: channelInactive
    DRAINING --> CLOSED: channelInactive
    INIT --> CLOSED: channelInactive
```

**Không dùng user event như kho trạng thái**. Nếu handler thêm vào pipeline sau khi `READY` đã được phát, handler mới không tự nhận lại sự kiện trong quá khứ. Nếu cần đọc trạng thái hiện tại, hãy dùng attribute hoặc session object có vòng đời phù hợp. Event mô tả một **chuyển biến**, còn state object lưu **tình trạng hiện tại**.

### 8.2. Event có thể đi qua nhiều executor

Mặc định inbound callbacks của pipeline chạy trên EventLoop của Channel. Nhưng nếu một handler được gán `DefaultEventExecutorGroup`:

```java
pipeline.addLast(businessExecutorGroup, "business",
    new BusinessHandler());
```

Khi propagation đi qua ranh giới executor, Netty có thể enqueue callback cho executor khác. Vì vậy **không** dựa vào giả định rằng mọi handler đều chạy trên cùng thread hoặc `fireUserEventTriggered` đã xử lý xong toàn bộ chuỗi trước khi trả về.

Nếu event mang trạng thái mutable dùng chung giữa nhiều executor, phải có thread confinement, immutable DTO, synchronization hoặc một ownership contract rõ ràng. `ctx.executor().inEventLoop()` và `ctx.channel().eventLoop().inEventLoop()` có thể trả kết quả khác nhau bên trong handler đã offload.

### 8.3. Phát lệnh từ thread quản lý bên ngoài

Một thành phần vận hành có thể có reference tới Channel và muốn đưa sự kiện điều khiển vào pipeline. Nếu sự kiện liên quan trạng thái sở hữu bởi Channel EventLoop, cách rõ ràng là đưa lệnh về đúng EventLoop:

```java
// Được gọi từ thread quản lý ngoài pipeline.
channel.eventLoop().execute(() -> {
    if (channel.isActive()) {
        channel.pipeline().fireUserEventTriggered(
            ControlSignal.DRAINING);
    }
});
```

Đoạn mã này là **mẫu minh họa**, chỉ dùng khi Channel đã được đăng ký với EventLoop; cần xử lý rejection khi executor đang shutdown và phân quyền cho nguồn gửi. Nó chỉ phát event trên **một Channel**; muốn drain toàn bộ server phải có cơ chế điều phối tới nhiều Channel.

Đừng để lệnh nội bộ kiểu `DRAINING` bị ánh xạ trực tiếp từ input do client không đáng tin cậy gửi. Quyền quản trị server phải được bảo vệ ở tầng control plane/authorization riêng.

## 9. Truyền sự kiện và dữ liệu không nên làm mất ownership của ByteBuf

Với `SimpleChannelInboundHandler<ByteBuf>`, inbound `ByteBuf` có thể được tự giải phóng sau `channelRead0`. Nếu handler bọc chính `ByteBuf` đó vào custom event rồi forward, downstream có thể giữ một buffer đã hết reference khi callback nguồn trả về.

Ví dụ nguy hiểm:

```java
// Ví dụ SAI nếu input bị auto-release sau channelRead0.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.fireUserEventTriggered(new PayloadEvent(input));
}
```

Nếu chỉ cần một số thông tin điều khiển, hãy **trích xuất dữ liệu nhỏ và bất biến** trong thời gian buffer còn hợp lệ:

```java
// Minh họa giả định input có ít nhất một byte.
int messageType = input.getUnsignedByte(input.readerIndex());
ctx.fireUserEventTriggered(new MessageTypeEvent(messageType));
```

Nếu event cần giữ toàn bộ payload, có thể dùng `copy()` hoặc `retain()` với hợp đồng giải phóng rõ ràng, nhưng phải cân nhắc race và lifetime:

- `copy()` tạo buffer có vùng dữ liệu độc lập, cần giải phóng đúng khi không còn dùng.
- `retain()` tăng reference count trên cùng vùng nhớ, **không** tạo bản sao và không tự biến buffer thành thread-safe.
- Nếu event được forward, ai ở downstream nhận ownership và ai release khi event bị consume?
- Nếu task bị từ chối, Channel đóng hay exception xảy ra trước khi event được xử lý, phải thu hồi reference đã giữ ở đâu?
- Với event có thể bị nhiều handler quan sát, không để nhiều nơi cùng nghĩ mình sở hữu một reference duy nhất.

Với control signals đơn giản, **không đặt `ByteBuf` vào event** nếu hoàn toàn có thể dùng enum, id, boolean, số đếm hoặc DTO nhỏ. Điều này giảm đáng kể rủi ro `IllegalReferenceCountException` và memory leak.

## 10. Event propagation và backpressure

Một user event nhỏ có thể phát rất nhanh, nhưng **không nên coi user-event bus là queue không giới hạn**. Nếu producer liên tục tạo event trong khi handler downstream thực hiện công việc chậm hoặc bị offload, task queues và những closure giữ state có thể tăng.

| Tình huống | Hậu quả | Biện pháp |
| --- | --- | --- |
| Handler phát cùng event mỗi lần nhận byte | Log/handler chạy quá nhiều, CPU tăng | Chỉ phát khi **trạng thái thực sự thay đổi**; coalesce sự kiện |
| Handler xử lý event bằng JDBC blocking trên EventLoop | Làm chậm nhiều Channel cùng EventLoop | Offload có giới hạn hoặc dùng API non-blocking |
| Event phát từ nhiều thread mang state mutable | Race và quan sát state không nhất quán | Đưa cập nhật về một executor hoặc dùng immutable event |
| Event bị chặn do quên forward | Handler cuối không biết thay đổi trạng thái | Kiểm tra propagation; gọi `ctx.fireUserEventTriggered(evt)` khi cần |
| Event lặp dẫn đến phản hồi lặp | State chuyển nhiều lần, gửi message thừa | Dùng state machine và idempotency |
| Chuyển event thành outbound data không giới hạn | Write buffer tăng, peer đọc chậm | `Channel.isWritable()`, watermarks, quota, timeout |
| Timer phát event sau khi Channel đóng | Giữ reference, log lỗi, thao tác lên Channel cũ | Giữ `ScheduledFuture` và hủy khi `channelInactive` |

**Inbound user event không tự có backpressure theo nghĩa Reactive Streams.** Nếu công việc downstream chậm, bạn cần kiểm soát nguồn phát, queue, concurrency và thời hạn riêng. `isWritable()` là tín hiệu outbound, không đo trực tiếp độ dài hàng đợi custom user events.

Một ví dụ hay gặp là `IdleStateEvent`: timer chỉ nên kiểm tra và điều phối công việc ngắn. Không dùng callback idle để thực hiện synchronous database query dài, quét tất cả Channel hoặc chờ `future.sync()` trên EventLoop.

## 11. Kiểm thử user events bằng EmbeddedChannel

`EmbeddedChannel` cho phép tạo pipeline nội bộ, chủ động phát sự kiện và kiểm tra handler nào nhận được sự kiện mà không cần mở socket TCP.

### 11.1. Unit test đơn giản: sự kiện có được forward?

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicInteger;

public final class UserEventPropagationTest {
    enum Signal { READY }

    public static void main(String[] args) {
        AtomicInteger seen = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void userEventTriggered(
                        ChannelHandlerContext ctx, Object evt) {
                    // Nguồn phát event ở giữa pipeline.
                    ctx.fireUserEventTriggered(evt);
                }
            },
            new ChannelInboundHandlerAdapter() {
                @Override
                public void userEventTriggered(
                        ChannelHandlerContext ctx, Object evt) {
                    if (evt == Signal.READY) {
                        seen.incrementAndGet();
                    }
                    ctx.fireUserEventTriggered(evt);
                }
            }
        );

        try {
            channel.pipeline().fireUserEventTriggered(Signal.READY);
            channel.runPendingTasks();

            if (seen.get() != 1) {
                throw new AssertionError("READY not propagated exactly once");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Đây là **một chương trình kiểm tra độc lập** với Netty trong classpath. Nó chứng minh rằng event từ pipeline head đã đi qua handler đầu và được handler sau quan sát đúng một lần. Nếu xóa dòng `ctx.fireUserEventTriggered(evt)` ở handler đầu, `seen` sẽ bằng 0 và assertion thất bại.

Để kiểm tra **`ctx.fireUserEventTriggered` bắt đầu sau context phát**, hãy xây pipeline gồm ba handler A, B, C; tạo event ở B khi nhận `channelRead`, sau đó assert A không nhận event được tạo ở B, còn C nhận. Một test khác dùng `pipeline.fireUserEventTriggered` từ bên ngoài và assert A/B/C đều nhận khi mọi handler forward.

### 11.2. Unit test cho server demo

Khi kiểm thử `CommandRouter` và `SessionHandler` trong cùng project:

- Đưa `"HELLO"` vào pipeline và kiểm tra một phản hồi `"READY\n"`.
- Đưa data trước `HELLO` và xác nhận response báo cần bắt tay giao thức.
- Phát `ControlSignal.DRAINING` bằng `pipeline.fireUserEventTriggered` và kiểm tra handler chuyển state, từ chối data tiếp theo.
- Kiểm tra `AuditHandler` nhận `READY` và `DRAINING` nếu `SessionHandler` forward.
- Đóng `EmbeddedChannel` và bảo đảm scheduled `drainTask` được hủy.
- Dùng các API xử lý pending/scheduled tasks của EmbeddedChannel phù hợp để kiểm tra timer, thay vì dựa vào `Thread.sleep` trong unit test.

Với ví dụ đầy đủ phần 7, `SessionHandler` và các handler là nested classes riêng trong server demo. Khi tách thành unit test thực tế, hãy thay access modifier/đặt test trong cùng package thích hợp. Nếu test không cài `StringEncoder`, outbound `String` có thể được đọc trực tiếp; nếu cài encoder, outbound là `ByteBuf` và test **phải giải phóng sau khi kiểm tra**.

### 11.3. Integration test vẫn cần khi có I/O thật

`EmbeddedChannel` xác minh logic propagation, state và cleanup, nhưng không chứng minh:

- TCP framing trên socket thật luôn tới đúng thời điểm.
- `SslHandler` handshake thành công với peer thật.
- FIN TCP được chuyển đúng thành `ChannelInputShutdownEvent` khi half-closure được bật.
- Backpressure/write watermark dưới điều kiện kernel socket buffer và peer đọc chậm.
- Offload qua nhiều executor không tạo race trong tải thực tế.

Vì vậy nên bổ sung integration tests với TCP loopback, bind port `0` khi chạy tự động, deadline/cleanup cho Channel và EventLoopGroup, và quan sát lỗi/timeout có kiểm soát.

## 12. Những lỗi thường gặp khi dùng user event

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Dùng `fireUserEventTriggered` để “gửi message tới client” | Client không nhận dữ liệu vì event chỉ ở pipeline | Mã hóa message và dùng `writeAndFlush` |
| Override `userEventTriggered` nhưng quên forward | Downstream không thấy event | `ctx.fireUserEventTriggered(evt)` hoặc `super.userEventTriggered(...)` |
| Gọi `pipeline.fireUserEventTriggered` để forward từ giữa pipeline | Event quay lại đầu, có thể chạy lặp/vòng lặp | Dùng `ctx.fireUserEventTriggered` |
| Đặt handler nghe event **trước** nơi phát | Handler không nhận event được phát từ context phía sau | Đổi vị trí hoặc phát từ đầu có chủ ý |
| Nhầm `channelReadComplete` với event EOF | Tổng kết request quá sớm | Dùng framing hoặc `ChannelInputShutdownEvent` đúng cấu hình |
| Coi TLS handshake thành công là user đã đăng nhập | Lỗi phân quyền | Phân biệt TLS transport với authentication/authorization |
| Custom event giữ `ByteBuf` đã auto-release | Use-after-release, lỗi reference count | Copy/retain và release theo hợp đồng |
| Event mutable đi qua executor khác | Race, state bị thay đổi ngoài dự kiến | Immutable DTO, confinement hoặc synchronization |
| Lặp event không có kiểm tra state | Lệnh/response trùng, resource leak | Idempotency và state machine |
| Gửi event quản trị từ input client tùy ý | Client có thể gây drain/đổi chính sách | Phân quyền nguồn phát, tách control plane |
| Timer không hủy khi Channel đóng | Công việc thừa, giữ reference | `ScheduledFuture.cancel(false)` ở lifecycle phù hợp |
| Xử lý event blocking trên EventLoop | Nhiều Channel cùng trễ | Offload bounded executor, callback ngắn |

## 13. Bài tập thực hành

**Bài 1 — Vẽ hướng lan truyền.** Với pipeline `A → B → C → D`, B phát `ctx.fireUserEventTriggered(X)`. Xác định handler nào có thể nhận X. Thử đổi thành `pipeline.fireUserEventTriggered(X)` và giải thích nguy cơ khi B đang nhận chính X.

**Bài 2 — Event không phải message.** Trong server demo, gửi `HELLO` rồi quan sát log của `AuditHandler` và phản hồi TCP `READY`. Xác định thao tác nào phát user event và thao tác nào tạo byte trả về client.

**Bài 3 — Event bị chặn.** Bỏ `ctx.fireUserEventTriggered(evt)` khỏi `SessionHandler`. Kiểm tra xem `AuditHandler` còn nhận `READY` hay không. Nếu cố ý chặn event, mô tả vì sao.

**Bài 4 — State machine.** Thay hai biến boolean `ready`/`draining` bằng enum `INIT/READY/DRAINING/CLOSED`. Chặn `READY` trùng, không cho quay từ `DRAINING` về `READY`. Kiểm thử event tới sai thứ tự.

**Bài 5 — Nguồn quản trị tin cậy.** Thêm một API nội bộ có quyền phát `DRAINING` vào nhiều Channel. Giải thích vì sao client không được gửi lệnh text để kích hoạt drain server. Gắn quota và audit theo nguồn phát.

**Bài 6 — Idle và TLS.** Thêm `SslHandler` vào pipeline và nhận `SslHandshakeCompletionEvent`. Cho phép business data chỉ sau khi TLS thành công và bước xác thực ứng dụng riêng đã hoàn tất; mô tả logic lỗi/timeout.

**Bài 7 — ByteBuf ownership.** Viết một custom event chỉ chứa message type (không giữ ByteBuf), sau đó thử phiên bản giữ payload `ByteBuf` với `retain()/release()` rõ ràng. Kiểm tra mọi nhánh thành công/lỗi/cancel.

**Bài 8 — Executor boundary.** Gán handler audit vào `DefaultEventExecutorGroup`, log `ctx.executor().inEventLoop()` và `ctx.channel().eventLoop().inEventLoop()`. Nêu vì sao không được dùng một DTO mutable không đồng bộ giữa những callback.

**Bài 9 — Bài test EmbeddedChannel.** Viết assertion phân biệt `ctx.fireUserEventTriggered` và `pipeline.fireUserEventTriggered`, case quên forward, case consume có chủ ý, và giải phóng outbound `ByteBuf` nếu dùng encoder.

### Câu hỏi tự kiểm tra

1. `userEventTriggered` là inbound hay outbound event?
2. Khi một handler gọi `ctx.fireUserEventTriggered(evt)`, những handler đứng trước nó có nhận event không?
3. `pipeline.fireUserEventTriggered(evt)` bắt đầu truyền sự kiện từ đâu?
4. Vì sao dùng `fireUserEventTriggered` không làm peer TCP nhận được byte?
5. `IdleStateEvent` nói điều gì, và có chứng minh kết nối đã chết không?
6. `SslHandshakeCompletionEvent.isSuccess()` có đồng nghĩa user đã được cấp quyền không?
7. `ChannelInputShutdownEvent` khác `channelInactive` ra sao khi TCP half-close được bật?
8. Điều gì xảy ra nếu handler override `userEventTriggered` rồi không forward?
9. Nếu event giữ `ByteBuf` từ `SimpleChannelInboundHandler`, cần quan tâm đến quyền sở hữu nào?
10. Custom event `READY` có thể thay thế trạng thái phiên được lưu lâu dài không?
11. Một event từ client có được quyền bắt server chuyển sang draining không?
12. Khi event đi qua handler có executor riêng, cần chú ý điều gì về concurrency và thứ tự?

**Kết luận:** User event là **kênh truyền tín hiệu điều khiển nội bộ của ChannelPipeline**, đi theo **hướng inbound**. `ctx.fireUserEventTriggered(evt)` tiếp tục sự kiện **sau context hiện tại**, còn `pipeline.fireUserEventTriggered(evt)` phát **từ đầu pipeline**. Muốn ứng dụng an toàn, cần xác định nguồn event đáng tin cậy, nơi event được consume hay forward, trạng thái mà event cập nhật, luồng thực thi, thời hạn và ownership của payload. Khi dùng đúng, user events giúp tách rõ **dữ liệu mạng**, **điều khiển phiên** và **vòng đời Channel** mà không làm chặn EventLoop.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 API — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html)
- [Netty 4.1 API — IdleStateEvent](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateEvent.html)
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html)
- [Netty 4.1 API — ChannelInputShutdownEvent](https://netty.io/4.1/api/io/netty/channel/socket/ChannelInputShutdownEvent.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
