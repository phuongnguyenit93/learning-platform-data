# channelRegistered và channelUnregistered

> **Chương:** Channel và vòng đời  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, sử dụng EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, việc một `Channel` được **đăng ký với EventLoop** khác với việc kết nối TCP đã được thiết lập hoặc socket đã đóng. Hai callback `channelRegistered(ChannelHandlerContext)` và `channelUnregistered(ChannelHandlerContext)` đánh dấu **thay đổi quan hệ giữa Channel và EventLoop**. Nếu nhầm chúng với `channelActive` và `channelInactive`, ứng dụng có thể gửi dữ liệu trước khi kết nối sẵn sàng, giải phóng tài nguyên quá sớm, hoặc bỏ sót việc hủy các tác vụ gắn với một lần đăng ký.

Bài này tập trung vào chính hai callback đăng ký/hủy đăng ký. Các ví dụ áp dụng cho Netty 4.2 với Java NIO, đồng thời giải thích ý nghĩa tương tự trên các transport TCP/UDP khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu chính xác điều kiện phát sinh `channelRegistered` và `channelUnregistered`.
2. Phân biệt các trạng thái `isRegistered()`, `isActive()` và `isOpen()`.
3. Đọc đúng diễn tiến lifecycle của TCP client, TCP server listener, accepted child Channel và UDP Channel.
4. Chuyển tiếp hai sự kiện inbound bằng `ctx.fireChannelRegistered()` và `ctx.fireChannelUnregistered()`.
5. Phân biệt `register`, `deregister`, `close`, `disconnect` và shutdown `EventLoopGroup`; hiểu ý nghĩa của `ChannelFuture`.
6. Đặt công việc khởi tạo, theo dõi, cleanup và xử lý lỗi vào callback phù hợp, tránh chặn EventLoop hoặc làm hỏng reference counting của `ByteBuf`.
7. Viết test bằng `EmbeddedChannel` để kiểm chứng hai sự kiện và thứ tự tối thiểu của vòng đời.

## 2. Hai callback thực sự báo điều gì?

`ChannelInboundHandler` định nghĩa:

~~~java
void channelRegistered(ChannelHandlerContext ctx) throws Exception;
void channelUnregistered(ChannelHandlerContext ctx) throws Exception;
~~~

| Callback | Ý nghĩa chính xác | Sự kiện **không** được bảo đảm |
| --- | --- | --- |
| `channelRegistered(ctx)` | Channel đã đăng ký với một `EventLoop` và có thể được EventLoop quản lý I/O/tác vụ phù hợp. | TCP đã connect, listener đã bind, đã hoàn tất TLS handshake hoặc đã sẵn sàng xử lý request. |
| `channelUnregistered(ctx)` | Channel đã bị hủy đăng ký khỏi `EventLoop`. | Socket chắc chắn đã đóng, mọi ByteBuf đều đã release, ứng dụng đã flush hết dữ liệu hoặc group đã shutdown. |

Netty gọi các callback này qua **đường sự kiện inbound** của `ChannelPipeline`. `ChannelHandlerContext` cung cấp `ctx.channel()` để lấy Channel, `ctx.executor()` để lấy executor dành cho context và các phương thức `fire...` để chuyển tiếp sự kiện.

~~~mermaid
flowchart LR
    A["Channel được tạo"] --> B["Đăng ký vào EventLoop"]
    B --> C["channelRegistered"]
    C --> D["Có thể bind/connect và hoạt động I/O"]
    D --> E["Hủy đăng ký EventLoop"]
    E --> F["channelUnregistered"]
    F -. "Có thể đăng ký lại nếu Channel/transport cho phép" .-> B
~~~

Sơ đồ trình bày **vòng đời đăng ký**. Trong trường hợp đóng kết nối thông thường, bước `channelInactive` có thể xuất hiện trước `channelUnregistered`. Tuy nhiên, không nên coi mọi Channel hoặc đường lỗi đều đi qua một chuỗi callback cố định.

## 3. isRegistered, isActive và isOpen là ba trạng thái khác nhau

Ba phương thức trên `Channel` trả lời ba câu hỏi độc lập:

- `isRegistered()`: Channel **đang được đăng ký** với một EventLoop?
- `isActive()`: Channel đang **active** theo transport của nó? Ví dụ TCP client thường active khi đã connect; TCP listener/UDP socket thường active sau khi bind.
- `isOpen()`: Channel còn **mở** và có khả năng hoạt động sau này? Đây không phải cờ xác nhận kết nối đã sẵn sàng.

| Tình huống phổ biến | `isOpen()` | `isRegistered()` | `isActive()` |
| --- | --- | --- | --- |
| Socket TCP mới tạo, chưa đăng ký/chưa connect | `true` | `false` | `false` |
| TCP client đã đăng ký EventLoop nhưng chưa connect | `true` | `true` | `false` |
| TCP client đã connect và còn đăng ký | `true` | `true` | `true` |
| TCP listener đã bind, còn đăng ký | `true` | `true` | `true` |
| Channel đang active nhưng được **deregister** riêng, transport vẫn cho phép giữ socket mở | Có thể `true` | `false` | Có thể `true` |
| Channel đã đóng hoàn toàn và hoàn tất deregistration | `false` | `false` | `false` |

Các hàng là **ảnh chụp trạng thái điển hình**, không phải toàn bộ tổ hợp hợp lệ. Chẳng hạn, khi đóng bất đồng bộ, trong một khoảng ngắn có thể thấy trạng thái trung gian; transport native hoặc local Channel cũng có thể có quy tắc active khác TCP.

**Ví dụ quan trọng:** Một TCP client có thể nhận `channelRegistered` khi socket đã được Netty gán cho EventLoop nhưng lời gọi `connect(...)` chưa hoàn tất. Nếu gửi request ứng dụng ngay trong callback này, có thể gặp `NotYetConnectedException`, thao tác ghi bị trì hoãn hoặc lỗi tùy đường thực thi. Hãy đợi `channelActive`, future của `Bootstrap.connect(...)` thành công và, nếu dùng TLS, đợi cả kết quả handshake trước khi gửi dữ liệu yêu cầu bảo mật.

## 4. Thứ tự lifecycle thường gặp

### TCP client kết nối thành công và đóng bình thường

~~~text
Tạo Channel và pipeline
    |
    v
handlerAdded(...)                 (handler được đưa vào pipeline)
    |
    v
channelRegistered(...)           (đã đăng ký EventLoop)
    |
    v
channelActive(...)               (TCP connect thành công)
    |
    v
channelRead(...) / write(...)    (truyền dữ liệu)
    |
    v
channelInactive(...)             (kết nối không còn active)
    |
    v
channelUnregistered(...)         (không còn đăng ký EventLoop)
    |
    v
handlerRemoved(...)              (nếu handler được gỡ khỏi pipeline)
~~~

Đây là **thứ tự minh họa phổ biến**. `handlerAdded`/`handlerRemoved` mô tả vòng đời **handler trong pipeline**, không phải vòng đời socket. Một handler có thể được thêm sau khi Channel đã active hoặc bị gỡ trong lúc Channel vẫn hoạt động; callback của nó không nhất thiết hiện diện ở mọi thời điểm trong sơ đồ.

### Kết nối TCP thất bại

Khi Netty đăng ký socket vào EventLoop rồi thao tác `connect` thất bại, callback `channelRegistered` **có thể đã xảy ra** dù `channelActive` chưa bao giờ xảy ra. Tùy đường xử lý lỗi, Channel có thể bị đóng, phát `channelUnregistered` và `exceptionCaught` liên quan. Không bắt ứng dụng đếm đủ một cặp `channelActive/channelInactive` mới cho phép cleanup một lần đăng ký.

### TCP server: parent và child có vòng đời riêng

~~~mermaid
flowchart TB
    SB["ServerBootstrap"] --> P["Parent listener<br/>NioServerSocketChannel"]
    P --> PR["parent: channelRegistered"]
    PR --> PA["parent: channelActive sau bind"]
    PA --> AC["accept kết nối"]
    AC --> CH["Child TCP Channel"]
    CH --> CR["child: channelRegistered"]
    CR --> CA["child: channelActive"]
    CA --> CI["child: channelInactive khi đóng kết nối"]
    CI --> CU["child: channelUnregistered"]
    PA --> PI["parent: channelInactive khi listener đóng"]
    PI --> PU["parent: channelUnregistered"]
~~~

Parent listener thường được đăng ký vào **boss EventLoopGroup**, trong khi accepted child Channel được đăng ký vào **worker EventLoopGroup**. Một sự kiện `channelUnregistered` của một child **không có nghĩa** listener hoặc các child khác đã ngừng hoạt động.

### UDP Channel

UDP không có TCP handshake và không có child Channel sau mỗi datagram. `NioDatagramChannel` có thể được đăng ký vào EventLoop trước khi bind; sau khi bind nó thường active, rồi nhận nhiều `DatagramPacket` qua cùng Channel. Một peer ngừng gửi UDP **không** tự động tạo `channelUnregistered`. Hủy đăng ký liên quan đến Channel UDP và EventLoop, không đại diện việc một peer logic bị timeout.

## 5. Đăng ký không đồng nghĩa kết nối: Bootstrap.register()

`Bootstrap.register()` là cách minh họa trực tiếp nhất. Nó tạo và **đăng ký** một Channel theo cấu hình của Bootstrap nhưng **không tự connect** đến server nào.

Ví dụ Netty 4.2, Java 17:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.nio.NioSocketChannel;

public final class RegistrationOnlyDemo {
    static final class TraceHandler extends ChannelInboundHandlerAdapter {
        private void log(String name, ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            System.out.printf(
                "%s: id=%s, open=%s, registered=%s, active=%s, inExecutor=%s%n",
                name,
                ch.id().asShortText(),
                ch.isOpen(),
                ch.isRegistered(),
                ch.isActive(),
                ctx.executor().inEventLoop()
            );
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            log("channelRegistered", ctx);
            ctx.fireChannelRegistered(); // Chuyển tiếp inbound event.
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            log("channelActive", ctx);
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            log("channelInactive", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            log("channelUnregistered", ctx);
            ctx.fireChannelUnregistered(); // Không được nuốt event.
        }
    }

    public static void main(String[] args) {
        EventLoopGroup group = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new TraceHandler());

            // Chờ ở main thread, không phải trong handler/EventLoop.
            ChannelFuture registered = client.register().syncUninterruptibly();
            Channel ch = registered.channel();

            System.out.println("Đã đăng ký: " + ch.isRegistered());
            System.out.println("Đã kết nối: " + ch.isActive());

            // Chưa hề gọi connect(...); Channel vẫn chưa active.
            ch.close().syncUninterruptibly();
        } finally {
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Điểm quan sát kỳ vọng: `channelRegistered` xảy ra, `isRegistered()==true` trong callback; `channelActive` không xảy ra vì ví dụ **không connect**. Khi đóng Channel, `channelUnregistered` được phát với `isRegistered()==false`. Một Channel chưa từng active không cần phải phát `channelInactive` như một kết nối TCP từng hoạt động.

Đây là ví dụ về **vòng đời đăng ký**, không phải TCP client đầy đủ; không cần server chạy hay cổng mạng được mở. Với client thực tế, gọi `Bootstrap.connect(host, port)` và dùng `ChannelFuture` để biết kết quả connect.

## 6. Truyền sự kiện đúng trong ChannelPipeline

Hai sự kiện thuộc **inbound direction**, lan từ đầu pipeline về cuối. Khi override `ChannelInboundHandlerAdapter`, nếu không có lý do chặn có chủ đích, hãy forward:

~~~java
final class RegistrationObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRegistered(ChannelHandlerContext ctx) throws Exception {
        System.out.println("registered: " + ctx.channel().id());
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelUnregistered(ChannelHandlerContext ctx) throws Exception {
        System.out.println("unregistered: " + ctx.channel().id());
        ctx.fireChannelUnregistered();
    }
}
~~~

Giả sử pipeline có ba inbound handler:

~~~text
HEAD → [A: metrics] → [B: authentication] → [C: business] → TAIL

channelRegistered:   HEAD → A → B → C → TAIL
channelUnregistered: HEAD → A → B → C → TAIL
~~~

Nếu A override `channelRegistered` nhưng quên `ctx.fireChannelRegistered()`, B và C sẽ không nhận event đó. Điều này có thể gây thiếu bước khởi tạo, sai metrics hoặc task nền không được đánh dấu trạng thái đúng.

`ChannelInboundHandlerAdapter` mặc định **đã forward** `channelRegistered` và `channelUnregistered`; chỉ cần override khi thực sự có logic bổ sung. Không gọi đồng thời `super.channelRegistered(ctx)` **và** `ctx.fireChannelRegistered()`, bởi adapter mặc định đã gọi fire: làm như vậy có thể phát **trùng** sự kiện tới handler phía sau.

**Đừng gọi `ctx.pipeline().fireChannelRegistered()` từ giữa một handler** để chuyển tiếp thông thường. Lời gọi ở cấp pipeline bắt đầu từ head và có nguy cơ chạy lại handler A, tạo vòng lặp hoặc đếm sự kiện nhiều lần. Dùng `ctx.fireChannelRegistered()` để đi tiếp từ context hiện tại. Nguyên tắc tương tự áp dụng cho `channelUnregistered`.

### Sự khác biệt giữa event và outbound operation

| API | Hướng / tác dụng | Lưu ý |
| --- | --- | --- |
| `ctx.fireChannelRegistered()` | Tiếp tục sự kiện đăng ký **inbound** đến handler sau. | Gọi khi đang xử lý `channelRegistered` và muốn cho downstream biết. |
| `ctx.fireChannelUnregistered()` | Tiếp tục sự kiện hủy đăng ký **inbound**. | Không làm Channel được deregister; chỉ **lan truyền event**. |
| `channel.deregister()` hoặc `ctx.deregister()` | Yêu cầu hủy đăng ký Channel khỏi EventLoop theo **đường outbound**. | Trả về `ChannelFuture`; là thao tác khác với việc fire event. |
| `channel.close()` hoặc `ctx.close()` | Yêu cầu đóng Channel. | Sau khi đóng sẽ không thể tái sử dụng Channel; thường dẫn tới hủy đăng ký. |
| `EventLoopGroup.shutdownGracefully()` | Yêu cầu dừng **cả group**. | Ảnh hưởng nhiều Channel và task; không phải thao tác đóng một client. |

## 7. Deregister khác close và disconnect

`Channel.deregister()` yêu cầu hủy liên kết giữa Channel và EventLoop hiện tại. `Channel.close()` yêu cầu đóng Channel. `Channel.disconnect()` chỉ phù hợp với những transport hỗ trợ ngắt kết nối riêng; với một số transport, disconnect có thể tương đương close.

~~~java
// Ví dụ quan sát thao tác bất đồng bộ:
channel.deregister().addListener(future -> {
    if (future.isSuccess()) {
        System.out.println(
            "Deregister xong, registered=" + future.channel().isRegistered());
    } else {
        System.err.println("Deregister lỗi: " + future.cause());
    }
});
~~~

Một Channel **có thể vẫn mở hoặc active** sau khi deregister trong transport cho phép. Trong Netty 4.2, khi Channel được deregister rồi đăng ký lại hợp lệ, `channelRegistered` có thể xảy ra **nhiều lần** cho cùng Channel, còn `channelActive` không nhất thiết phát lại nếu Channel vốn đã active. Vì vậy:

- Không dùng số lần `channelRegistered` làm **số kết nối TCP mới**.
- Không dựa vào `channelUnregistered` để kết luận peer đã rời mạng.
- Không dùng `deregister()` làm cơ chế backpressure thông thường. Hãy dùng `AUTO_READ`, `ctx.read()` hoặc chính sách giới hạn lượng công việc đang chờ nếu cần tạm ngừng nhận dữ liệu.
- Không tự đăng ký lại Channel trên EventLoop khác trong code ứng dụng nếu chưa xác minh transport hỗ trợ chuyển đổi, thứ tự tác vụ và quy tắc an toàn luồng.

Để biết Channel đã **đóng thật sự**, theo dõi `closeFuture()`; để biết thao tác deregister thành công, theo dõi future của `deregister()`. Hai future phản ánh **hai hợp đồng khác nhau**.

## 8. Nên làm gì trong channelRegistered?

`channelRegistered` là nơi hợp lý để thực hiện việc **phụ thuộc vào sự tồn tại của EventLoop registration**, ví dụ:

1. Ghi metrics số Channel đang được đăng ký, log ID và transport.
2. Tạo hoặc kích hoạt một tác vụ theo dõi **phạm vi đăng ký**, có thể hủy khi `channelUnregistered`.
3. Thiết lập state ghi nhận EventLoop/Channel registration, nếu state này có thể khởi tạo nhiều lần hoặc reset khi đăng ký lại.
4. Phát tiếp event để các handler khác quan sát cùng thay đổi vòng đời.

Các công việc **không nên tự động khởi chạy chỉ vì đã registered**:

- Gửi TCP request nghiệp vụ khi kết nối chưa active.
- Ghi dữ liệu đòi hỏi TLS trong lúc handshake chưa hoàn tất.
- Đánh dấu client đã xác thực, subscribe topic hoặc tham gia cluster khi giao thức chưa thương lượng xong.
- Thực hiện JDBC, HTTP blocking, đọc file lớn, `Thread.sleep` hoặc đợi `ChannelFuture.sync()` trong callback.

Với những thao tác cần kết nối thật, dùng `channelActive` hoặc future connect tương ứng. Với TLS, dùng `SslHandshakeCompletionEvent`/`SslHandler.handshakeFuture()` và kiểm tra thành công trước khi gửi dữ liệu nhạy cảm.

### Tác vụ gắn với một lần đăng ký

Ví dụ một handler theo dõi định kỳ **chỉ khi Channel đã được đăng ký**, và hủy đúng lúc hủy đăng ký:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

final class RegistrationHeartbeat extends ChannelInboundHandlerAdapter {
    // Handler này phải được tạo mới cho mỗi Channel.
    private ScheduledFuture<?> observationTask;

    @Override
    public void channelRegistered(ChannelHandlerContext ctx) {
        cancelTask();
        observationTask = ctx.executor().scheduleAtFixedRate(() -> {
            if (ctx.channel().isRegistered()) {
                System.out.println("Watching " + ctx.channel().id());
            }
        }, 5, 5, TimeUnit.SECONDS);
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelUnregistered(ChannelHandlerContext ctx) {
        cancelTask();
        ctx.fireChannelUnregistered();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTask();
    }

    private void cancelTask() {
        if (observationTask != null) {
            observationTask.cancel(false);
            observationTask = null;
        }
    }
}
~~~

Đây là **minh họa quản lý lifecycle của scheduled task**, không phải TCP heartbeat thực sự. Một heartbeat ở tầng giao thức chỉ nên chạy khi kết nối active và, nếu cần, TLS đã bắt tay xong. Trong ứng dụng lớn, không nên đặt mỗi Channel một task log định kỳ nếu số kết nối rất lớn; cân nhắc metrics aggregator và kiểm soát chi phí scheduling.

Handler trên giữ state trong field, nên **không** thêm cùng một instance vào nhiều Channel. Nếu muốn dùng `@Sharable`, state theo mỗi kết nối phải được tách sang `Channel.attr(AttributeKey)` hoặc cấu trúc an toàn tương đương.

## 9. Nên làm gì trong channelUnregistered?

Đây là điểm thích hợp để **kết thúc mọi công việc chỉ hợp lệ khi còn registration**:

- Hủy `ScheduledFuture`, polling/retry task và subscription gắn với lần đăng ký.
- Ngừng thu thập thông tin I/O của registration cũ; cập nhật metrics/tracing.
- Đánh dấu lại state để đăng ký lần sau (nếu transport cho phép) không bị dùng trạng thái cũ.
- Forward event bằng `ctx.fireChannelUnregistered()` để handler phía sau cũng cleanup phần việc của mình.

Không nên giả định luôn có thể ghi response cuối trong callback này; Channel đã không còn gắn với EventLoop như trước, thao tác I/O có thể không còn được scheduling theo cách bình thường. Nếu ứng dụng cần flush trả lời, hãy làm điều đó khi Channel còn active và trước bước close/deregister theo **quy trình drain** đã thiết kế.

### Cleanup nên đặt ở callback nào?

| Việc cần làm | Callback/future phù hợp | Vì sao |
| --- | --- | --- |
| Khởi tạo state phụ thuộc **một lần registration** | `channelRegistered` | Chưa cần TCP connect. |
| Khởi tạo tác vụ nghiệp vụ cần kết nối TCP | `channelActive`, connect future thành công | Channel mới có thể dùng cho protocol tương ứng. |
| Bắt đầu trao đổi dữ liệu bắt buộc dùng TLS | `SslHandshakeCompletionEvent`/handshake future thành công | TCP active chưa đủ để bảo đảm TLS đã sẵn sàng. |
| Giải phóng state khi kết nối **không còn active** | `channelInactive` | Thể hiện thay đổi trạng thái kết nối/transport. |
| Hủy task chỉ có ý nghĩa khi **đang registered** | `channelUnregistered` | Cho phép đăng ký lại sạch sẽ, không để task cũ tiếp tục. |
| Dọn state gắn với **instance handler** bị tháo | `handlerRemoved` | Handler có thể bị remove trong khi Channel vẫn hoạt động. |
| Xác nhận đóng socket hoàn tất | `Channel.closeFuture()` | Đây là future dành cho thao tác đóng Channel. |
| Dừng thread/event loop dùng chung | Owner gọi `EventLoopGroup.shutdownGracefully()` | Tránh một handler đóng group đang phục vụ Channel khác. |

Các đường lỗi có thể không đi qua toàn bộ callback như luồng thành công. Dọn tài nguyên cần **idempotent**: hủy nhiều lần vẫn an toàn; không release cùng `ByteBuf` hai lần. Nếu một tài nguyên có thể được giải phóng ở `channelInactive`, `channelUnregistered` và `handlerRemoved`, hãy có một phương thức cleanup thống nhất kèm trạng thái bảo vệ.

## 10. ChannelInitializer có liên quan gì?

`ChannelInitializer<C>` thường được dùng trong `Bootstrap.handler(...)` hoặc `ServerBootstrap.childHandler(...)` để thêm codec, TLS handler và business handler cho Channel mới. Nó có logic đặc biệt để cài pipeline đúng lúc đăng ký, và thường **tự gỡ khỏi pipeline sau khi khởi tạo**.

~~~java
// Minh họa cài handler riêng cho mỗi accepted TCP Channel.
new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("lifecycle", new RegistrationHeartbeat())
            .addLast("business", new BusinessHandler());
    }
}
~~~

`BusinessHandler` ở đây là lớp do ứng dụng viết. `ChannelInitializer` có thể đã bị gỡ khỏi pipeline sau khi hoàn tất cài đặt handler, nên không dùng sự kiện `handlerRemoved` của initializer để suy ra Channel đã đóng hoặc deregister. Các handler được cài đúng thời điểm sẽ nhận lifecycle events phù hợp khi Channel được đăng ký và hoạt động.

Khi cần quan sát cả listener và child của TCP server, đặt handler thích hợp ở **hai vị trí**:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(new LifecycleTrace("parent-listener"))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel child) {
            child.pipeline()
                .addLast(new LifecycleTrace("accepted-child"));
        }
    });
~~~

`bossGroup`, `workerGroup` và `LifecycleTrace` cần được tạo bởi ứng dụng; đoạn này minh họa vị trí đặt handler trong bootstrap. Nếu chỉ đặt handler ở `childHandler`, bạn sẽ **không** quan sát callback của parent listener. Nếu chỉ dùng `handler`, bạn sẽ thiếu callback riêng của accepted child Channel.

## 11. Sự kiện theo EventLoop, an toàn luồng và backpressure

Đa số handler Netty chạy trên EventLoop của Channel. Khi `channelRegistered`/`channelUnregistered` được dispatch qua pipeline, handler nên xử lý ngắn và trả về nhanh để EventLoop còn phục vụ các Channel khác. Với handler được thêm qua `EventExecutorGroup` riêng, `ctx.executor()` có thể **khác** `ctx.channel().eventLoop()`, nên chọn executor theo đúng state cần bảo vệ.

~~~java
@Override
public void channelRegistered(ChannelHandlerContext ctx) {
    System.out.println("Callback in executor = " + ctx.executor().inEventLoop());
    ctx.fireChannelRegistered();
}
~~~

Không dùng callback này để làm công việc CPU nặng, khởi tạo chứng chỉ bằng I/O chặn hoặc đọc cấu hình từ cơ sở dữ liệu đồng bộ. Có thể chuẩn bị cấu hình trước khi tạo Channel hoặc offload công việc có giới hạn sang executor riêng, rồi phản hồi về context khi cần. Task được nộp đúng lúc Channel đang deregister/shutdown có thể bị từ chối; xử lý trường hợp lifecycle thay đổi thay vì mặc định sẽ luôn chạy.

**Backpressure không đồng nghĩa deregister.** Để giảm đọc vào khi outbound buffer đầy, ứng dụng có thể dùng `Channel.config().setAutoRead(false)`, `ctx.read()` và `channelWritabilityChanged` phù hợp. Dùng `deregister` để tạm dừng nhận dữ liệu có thể làm thay đổi lifecycle, task scheduling và khả năng vận chuyển, dẫn tới lỗi khó khôi phục.

**Reference counting cũng độc lập với registration.** `ByteBuf` được sở hữu theo đường pipeline; nếu handler đã forward buffer thì không được release thêm, nếu tự tiêu thụ thì release theo hợp đồng, nếu chuyển sang tác vụ bất đồng bộ thì copy/retain và release đúng lúc. `channelUnregistered` **không** tự chứng minh mọi buffer của ứng dụng đã giải phóng.

## 12. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra callback lifecycle trong bộ nhớ. Constructor có tham số `register` cho phép **không đăng ký ngay**, sau đó gọi `register()` thủ công để quan sát chính xác thời điểm phát `channelRegistered`.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.ArrayList;
import java.util.List;

public final class RegistrationLifecycleTest {
    static final class Collector extends ChannelInboundHandlerAdapter {
        private final List<String> events;

        Collector(List<String> events) {
            this.events = events;
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            events.add("registered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            events.add("unregistered");
            ctx.fireChannelUnregistered();
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> events = new ArrayList<>();
        // register=false, hasDisconnect=false.
        EmbeddedChannel ch = new EmbeddedChannel(
            false, false, new Collector(events));

        if (ch.isRegistered()) {
            throw new AssertionError("Chưa được register");
        }

        try {
            ch.register(); // Chủ động phát quá trình đăng ký.
            ch.runPendingTasks();
            if (!ch.isRegistered()) {
                throw new AssertionError("Register không thành công");
            }
            if (!events.contains("registered")) {
                throw new AssertionError("Không thấy channelRegistered");
            }
        } finally {
            // Đóng Channel và giải phóng message còn trong test.
            ch.finishAndReleaseAll();
            ch.runPendingTasks();
        }

        int first = events.indexOf("registered");
        int last = events.indexOf("unregistered");
        if (first < 0 || last <= first) {
            throw new AssertionError("Sai vòng đời: " + events);
        }
        if (ch.isRegistered()) {
            throw new AssertionError("Channel vẫn đang registered");
        }
        System.out.println(events);
    }
}
~~~

Test xác nhận các điều kiện **quan trọng và ổn định**: trước `register()` chưa registered; sau khi đăng ký có `channelRegistered`; khi hoàn tất đóng, có `channelUnregistered` sau đó. Nó không cần giả định số lần `channelActive` hay sự xuất hiện của các message TCP. Dùng `finishAndReleaseAll()` để không giữ message `ByteBuf` test còn nằm trong inbound/outbound queues.

**Giới hạn:** `EmbeddedChannel` mô phỏng pipeline và EventLoop trong bộ nhớ, **không kiểm tra** Java NIO Selector thực, epoll/kqueue/io_uring, TCP handshake, TLS handshake hoặc lỗi kernel. Với integration test, nên bind/connect socket thật rồi kiểm tra callback ở cả listener và child, đồng thời xác nhận close/deregister future.

### Những ca test nên bổ sung

1. Hai handler inbound nối tiếp: mỗi handler ghi lại `registered/unregistered`; kiểm tra sự kiện được forward đến cả hai.
2. Cố tình bỏ `ctx.fireChannelRegistered()` ở handler đầu: chứng minh handler sau không nhận event; sau đó sửa và chạy lại.
3. Khởi tạo một Channel chưa connect bằng `Bootstrap.register()`: xác nhận đã registered nhưng chưa active.
4. Đóng một child TCP Channel: listener vẫn registered và các child khác không bị ảnh hưởng.
5. Đăng ký/hủy đăng ký theo API/transport hỗ trợ: đo số callback và kiểm tra tài nguyên theo registration được hủy đúng; không yêu cầu `channelActive` phải phát lại.
6. Hủy một scheduled task khi `channelUnregistered` và xác nhận nó không tiếp tục tạo công việc nền.

## 13. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra / xử lý |
| --- | --- | --- |
| `channelRegistered` có log nhưng client vẫn chưa gửi được request | Channel đã đăng ký nhưng TCP chưa active, hoặc TLS chưa handshake. | Theo dõi `channelActive`, connect future và TLS handshake future. |
| Handler cuối không nhận `channelRegistered` | Handler trước không forward `ctx.fireChannelRegistered()`. | Kiểm tra thứ tự pipeline, override của inbound handler và lệnh fire. |
| Một lần đăng ký bị đếm nhiều lần | Gọi cả `super.channelRegistered(ctx)` và `ctx.fireChannelRegistered()`, hoặc bắn lại event từ `pipeline`. | Chỉ forward **một** lần từ context đang xử lý. |
| Counters tăng khi Channel deregister/register lại | Đếm registrations như kết nối TCP mới. | Theo dõi Channel ID và chuyển trạng thái; tách số registration khỏi số connection active. |
| Dừng một client làm hàng loạt client lỗi | Handler gọi shutdown `EventLoopGroup` dùng chung. | Chỉ đóng Channel của client; owner cấp ứng dụng mới dừng group. |
| Leak task sau khi Channel không còn registered | `ScheduledFuture` không được cancel ở `channelUnregistered`/`handlerRemoved`. | Quản lý task theo registration và cleanup idempotent. |
| `RejectedExecutionException` sau khi đóng group | Task vẫn được nộp sau shutdown hoặc code cố re-register trên group đã dừng. | Ngừng nguồn task trước shutdown, theo dõi lifecycle và dùng group còn sống. |
| `channelUnregistered` xảy ra nhưng socket còn mở | Có thao tác `deregister` độc lập với `close` hoặc transport giữ Channel mở. | Kiểm tra `isOpen`, `isActive` và `closeFuture` trước khi kết luận kết nối kết thúc. |
| Xử lý TCP business ngay trong `channelRegistered` thất bại | Chưa có TCP connect, state/codec hoặc TLS chưa sẵn sàng. | Chuyển sang `channelActive` hoặc sau TLS handshake. |
| `IllegalReferenceCountException` trong lúc cleanup | Release cùng `ByteBuf` ở nhiều callback hoặc task khác. | Xác định ownership, dùng flag cleanup idempotent, kiểm thử leak. |
| Handler bị remove nhưng không thấy `channelUnregistered` | Gỡ handler khỏi pipeline là vòng đời **handler**, Channel vẫn registered. | Dọn state của handler ở `handlerRemoved` và theo dõi registration riêng. |
| Test `EmbeddedChannel` khác thứ tự một vài callback của socket thật | Transport hoặc thời điểm đăng ký/đóng khác nhau; callback không bao phủ cùng điều kiện. | Chỉ assert các invariant đã công bố, thêm integration test trên transport đích. |

## 14. Tình huống áp dụng thực tế

**Tình huống A — TCP client pool:** Một pool có nhiều Channel đăng ký vào chung `EventLoopGroup`. Khi một client Channel đóng, callback `channelUnregistered` của nó sẽ giúp hủy task theo registration, nhưng không được shutdown cả group. Pool có thể mở Channel mới cho lần reconnect; đó là **Channel khác** với ID/vòng đời riêng.

**Tình huống B — proxy TCP có TLS:** Channel có thể registered trước khi active, và active trước khi TLS handshake thành công. Chỉ đưa Channel vào danh sách backend **sẵn sàng bảo mật** sau khi handshake hoàn tất; dùng `channelUnregistered` để ngừng các task giám sát registration và `channelInactive` để cleanup state kết nối.

**Tình huống C — UDP telemetry:** UDP socket đã bind và active vẫn có thể không nhận datagram nào trong nhiều phút; không có nghĩa cần deregister. Kiểm tra idleness và giới hạn queue bằng logic ứng dụng. Khi shutdown, đóng socket, chờ future và dừng group theo quyền sở hữu.

**Tình huống D — triển khai lại listener:** Có thể đóng listening Channel trong khi các accepted child Channel còn xử lý kết nối trên worker group. `channelUnregistered` của listener **không** đồng nghĩa tất cả child đã hoàn tất; ứng dụng phải theo dõi và drain chúng riêng.

**Tình huống E — chuyển Channel giữa EventLoop:** Một hệ thống đặc biệt muốn deregister rồi register lại Channel trên executor khác. Trước khi thử, phải xác minh chính transport hỗ trợ và hiểu khả năng `channelRegistered` phát lại khi `channelActive` không phát lại. Xử lý state, scheduled tasks và ownership; không dùng cách này chỉ để tạm ngưng đọc.

## 15. Bài tập và câu hỏi tự kiểm tra

**Bài tập thực hành:**

1. Chạy `RegistrationOnlyDemo`, viết lại thứ tự log, giải thích vì sao không có `channelActive` dù đã có `channelRegistered`.
2. Viết một `ChannelInboundHandlerAdapter` in ID, `isRegistered`, `isActive`, `isOpen` ở cả bốn callback `channelRegistered`, `channelActive`, `channelInactive`, `channelUnregistered`. Thử TCP client kết nối thành công, lỗi connect và đóng chủ động.
3. Thêm cùng kiểu trace handler cho `ServerBootstrap.handler(...)` và `childHandler(...)`; minh họa việc đóng child A không ảnh hưởng parent listener và child B.
4. Bổ sung `RegistrationHeartbeat`, kiểm tra scheduled task bị hủy sau `channelUnregistered`; thử tháo handler khi Channel vẫn active và xác nhận `handlerRemoved` cleanup riêng.
5. Dùng `EmbeddedChannel` tạo chuỗi hai handler. Thử bỏ forward ở handler đầu, rồi sửa; giải thích vì sao handler cuối nhận/không nhận event.
6. Thiết kế phương án drain khi dừng dịch vụ TCP/TLS: phân biệt thời điểm dừng nhận request, flush outbound, đóng Channel, hủy đăng ký và shutdown EventLoopGroup.

**Câu hỏi kiểm tra nhanh:**

1. **`channelRegistered` có bảo đảm TCP đã connect không?** Không; nó chỉ báo Channel đã đăng ký EventLoop.
2. **`channelUnregistered` có đồng nghĩa socket đã đóng không?** Không; deregister riêng có thể xảy ra khi socket còn mở.
3. **`channelUnregistered` là event inbound hay outbound?** Callback là **inbound**; thao tác yêu cầu `deregister()` đi theo đường **outbound**.
4. **Tại sao dùng `ctx.fireChannelRegistered()` thay cho `pipeline.fireChannelRegistered()` trong handler?** Vì cần tiếp tục từ context hiện tại, không khởi động lại từ đầu pipeline.
5. **Tại sao gọi cả `super.channelUnregistered(ctx)` và `ctx.fireChannelUnregistered()` lại sai?** Adapter mặc định đã forward; gọi thêm sẽ tạo sự kiện trùng.
6. **Một Channel có thể nhận `channelRegistered` nhiều lần không?** Có, nếu nó được deregister rồi đăng ký lại theo transport cho phép.
7. **Đăng ký lại Channel có buộc `channelActive` phải được phát lại không?** Không; registration và active là hai trạng thái riêng.
8. **Khi nào bắt đầu request sau TLS?** Sau kết nối active **và** handshake TLS thành công.
9. **Một accepted child Channel unregistered có làm boss group dừng không?** Không; EventLoopGroup là tài nguyên dùng chung có owner riêng.
10. **`EmbeddedChannel` chứng minh điều gì?** Lifecycle và propagation của pipeline trong bộ nhớ; không thay thế kiểm thử socket và kernel thật.

**Tiêu chí hoàn thành:** Bạn giải thích chính xác hai callback mà không nhầm với connect/close, đọc được ba trạng thái Channel, phân biệt listener và accepted child, viết handler forward sự kiện một lần, quản lý task theo registration và chứng minh diễn tiến bằng `EmbeddedChannel`.

## 16. Tài liệu tham khảo chính thức

- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html): định nghĩa `channelRegistered` và `channelUnregistered`.
- [Netty 4.2 — `ChannelInboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandlerAdapter.html): callback mặc định và quy tắc forward event.
- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): `isRegistered`, `isOpen`, `isActive`, `deregister` và `closeFuture`.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html) và [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): hướng lan truyền sự kiện và vòng đời handler.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html): thời điểm cài các handler vào pipeline.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử đăng ký và đóng Channel trong bộ nhớ.
- [Netty 4.2 — `AbstractChannel` source](https://netty.io/4.2/xref/io/netty/channel/AbstractChannel.html): logic thực thi đăng ký, hủy đăng ký và phát các sự kiện vòng đời.

> **Điểm cần nhớ:** `channelRegistered`/`channelUnregistered` nói về **đăng ký EventLoop**, còn `channelActive`/`channelInactive` nói về **trạng thái hoạt động**. Mỗi callback có nhiệm vụ riêng; chuyển tiếp event chính xác và phân chia ownership là chìa khóa để client/server Netty ổn định khi reconnect, scale và shutdown.
