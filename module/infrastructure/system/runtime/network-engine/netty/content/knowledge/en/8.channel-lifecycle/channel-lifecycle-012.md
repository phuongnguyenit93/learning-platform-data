# Quản lý nhiều Channel bằng ChannelGroup

Một TCP server Netty thường có **một listening `Channel`** và rất nhiều **child `Channel`**, mỗi child đại diện cho một kết nối client. Khi phải gửi thông báo cho tất cả client, ngắt một nhóm phiên hoặc dọn hàng nghìn kết nối khi shutdown, việc tự duy trì một danh sách `Channel` rồi lặp qua đó dễ sinh lỗi đồng bộ, quên xóa kết nối đã đóng và xử lý `ByteBuf` không đúng.

Netty cung cấp `ChannelGroup` (thường hiện thực bởi `DefaultChannelGroup`) để **quản lý tập hợp Channel**, thực hiện thao tác trên nhiều Channel và theo dõi kết quả bằng `ChannelGroupFuture`. Bài học thuộc chương **Channel và vòng đời** của module `RUNTIME_NETWORK_ENGINE_NETTY`: xây dựng client/server bất đồng bộ, hiểu `EventLoop` và pipeline, quản lý buffer và reference counting, xử lý backpressure và kiểm thử bằng `EmbeddedChannel` mà không chặn event loop.

> **Tư tưởng chính:** `ChannelGroup` quản lý **membership và thao tác hàng loạt** trên các `Channel`. Nó **không** tự định nghĩa ai được phép nhận dữ liệu, không tự giải quyết rate limiting, không đảm bảo client đã xử lý thông điệp và không thay thế việc quản lý trạng thái phiên nghiệp vụ.

## 1. Vì sao không nên tự giữ một danh sách Channel?

Một cách tiếp cận ban đầu có thể là thêm `Channel` vào `ArrayList<Channel>` mỗi khi client kết nối rồi duyệt danh sách để broadcast. Phương án đó có nhiều vấn đề:

- Client có thể đóng kết nối đột ngột; nếu không tự xóa kịp, danh sách chứa channel đã chết.
- Nhiều worker `EventLoop` có thể thêm/xóa/duyệt đồng thời; `ArrayList` không cung cấp cơ chế an toàn luồng.
- Một lời gọi gửi tới một client có thể thành công còn client khác thất bại; cần theo dõi kết quả riêng.
- Broadcast `ByteBuf` với reference counting không đơn giản như gửi cùng một object cho nhiều kết nối.
- Khi shutdown, server phải ngừng accept, đóng hàng loạt child channel và xử lý các kết nối đến trong lúc đóng.
- Một client nhận chậm có thể làm hàng đợi outbound tăng dù các kết nối khác vẫn hoạt động tốt.

`DefaultChannelGroup` giải quyết phần **tập hợp thread-safe, tự loại bỏ channel đã đóng và phát lệnh hàng loạt**. Phần **hạn mức tài nguyên, quyền truy cập, chính sách gửi/lỗi và graceful shutdown** vẫn thuộc ứng dụng.

## 2. ChannelGroup hoạt động ở vị trí nào trong kiến trúc Netty?

~~~text
                         ServerBootstrap
                                |
                       listening Channel
                        boss EventLoop
                             accept
                                |
                 +--------------+--------------+
                 |              |              |
             Child A         Child B        Child C
           worker loop 1   worker loop 2  worker loop 1
                 |              |              |
            pipeline A     pipeline B     pipeline C
                 |              |              |
                 +--------------+--------------+
                                |
                    DefaultChannelGroup
                    ("connected-clients")
                       /       |       \
                 Channel A  Channel B  Channel C
                                |
                         writeAndFlush(...)
                         close() / disconnect()
~~~

`ChannelGroup` **không phải một `EventLoopGroup`**:

| Khái niệm | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| `EventLoopGroup` | Cung cấp event loop và phân công thread xử lý I/O | `new NioEventLoopGroup()` |
| `EventLoop` | Điều phối I/O và callback cho nhiều channel | Worker EventLoop của child A và C |
| `Channel` | Một kết nối hoặc một transport endpoint | `SocketChannel` của client A |
| `ChannelPipeline` | Chuỗi handler riêng của một channel | Frame decoder → business handler |
| `ChannelGroup` | Tập hợp nhiều `Channel` để thao tác hàng loạt | Broadcast thông báo tới A/B/C |
| `ChannelGroupFuture` | Tập hợp future cho kết quả thao tác nhóm | Xem child nào ghi/đóng thành công |

Một `ChannelGroup` có thể chứa channel đang được điều phối bởi **nhiều EventLoop khác nhau**. Nó không tạo thread I/O và không chuyển mọi callback của các channel thành một callback chung. Các thao tác `writeAndFlush` vẫn đi qua pipeline và cơ chế outbound của **từng channel**.

### Nhóm nào chứa parent, nhóm nào chứa child?

Có thể đưa cả `ServerChannel` (listening channel) và non-server `Channel` vào một `ChannelGroup`. Tuy nhiên, với tác vụ broadcast nghiệp vụ, thường nên:

- Giữ **listening channel** bằng biến/thành phần quản lý server riêng.
- Dùng một `ChannelGroup` cho **các child TCP channel** đang hoạt động.
- Nếu cần nhóm riêng theo tenant/phòng chat/loại kết nối, ứng dụng tự tổ chức membership sau khi xác thực; không lấy việc socket kết nối thành công làm bằng chứng đã có quyền.

Các thao tác ghi/broadcast của `ChannelGroup` dành cho **non-server channels**. Đóng `ChannelGroup` có chứa parent server channel có thể ảnh hưởng luôn socket lắng nghe; vì thế tránh trộn chúng nếu bạn muốn dừng nhận kết nối và drain client theo **hai giai đoạn độc lập**.

## 3. Tạo DefaultChannelGroup và quản lý membership

Một nhóm phổ biến:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients = new DefaultChannelGroup(
        "connected-clients",
        GlobalEventExecutor.INSTANCE,
        true); // stayClosed: group đã close thì child thêm vào sẽ bị đóng
~~~

Ba thành phần ở constructor:

- `"connected-clients"` là tên giúp phân biệt nhóm khi quan sát và debug; nó không tự biến thành metric hay policy.
- `GlobalEventExecutor.INSTANCE` là `EventExecutor` dùng để thông báo kết quả một số hoạt động của group. **Nó không thay thế worker EventLoop dùng để đọc/ghi TCP.** Nếu không muốn phụ thuộc executor chung, có thể truyền một executor do ứng dụng quản lý phù hợp.
- `stayClosed = true` là chính sách hữu ích khi shutdown: sau khi nhóm đã `close()`, một channel thêm vào nhóm sẽ được đóng thay vì sống sót qua quá trình dọn kết nối. Tùy chọn này **không** tự chặn việc accept ở listening socket; vẫn cần đóng parent.

### Thêm child khi channelActive

Khi kết nối được khởi tạo, bạn có thể đăng ký nó vào group trong handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.group.ChannelGroup;

final class MembershipHandler extends ChannelInboundHandlerAdapter {
    private final ChannelGroup clients;

    MembershipHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        clients.add(ctx.channel());
        ctx.fireChannelActive(); // Giữ luồng event cho handler inbound sau.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // DefaultChannelGroup tự loại channel khi closeFuture hoàn thành.
        ctx.fireChannelInactive();
    }
}
~~~

`DefaultChannelGroup` đăng ký listener trên `Channel.closeFuture()` và **tự loại channel khỏi group khi nó đóng**. Vì thế không cần duy trì một `HashSet` thứ hai chỉ để chống channel rác. Bạn vẫn có thể gọi `clients.remove(channel)` khi nghiệp vụ muốn loại khỏi nhóm **trước khi kết nối đóng** (ví dụ user rời phòng chat nhưng vẫn giữ TCP connection).

Điểm phân biệt quan trọng:

- `clients.add(channel)`: thêm membership; **không** tự gửi thông báo và không tự xác thực user.
- `clients.remove(channel)`: bỏ membership; **không** đồng nghĩa `channel.close()`.
- `channel.close()`: đóng connection; `DefaultChannelGroup` tự bỏ membership khi future đóng hoàn thành.
- `clients.close()`: yêu cầu **đóng các channel trong nhóm**, trả về tập future để theo dõi.

Một group đang được thêm/xóa bởi nhiều EventLoop cần coi `size()` và các lần duyệt là **quan sát tại một thời điểm**, không phải bản chụp giao dịch ổn định. Nếu cần thống kê chính xác theo tenant hoặc quota, ứng dụng cần cơ chế cập nhật đồng bộ phù hợp với nghiệp vụ.

## 4. Những thao tác quan trọng của ChannelGroup

| API | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `add(channel)` | Thêm channel vào nhóm | Channel đã đóng sẽ tự được gỡ qua close future |
| `remove(channel)` | Loại một channel khỏi nhóm | Không tự đóng kết nối |
| `contains(channel)` / `size()` | Kiểm tra/tổng số phần tử hiện tại | Không thay thế điều kiện authorization hay snapshot nhất quán |
| `write(message)` | Gửi dữ liệu đến các non-server channel nhưng chưa yêu cầu flush ngay | Chỉ áp dụng khi bạn có chiến lược flush phù hợp |
| `flush()` | Yêu cầu flush dữ liệu đã xếp hàng trên các non-server channel | Không có nghĩa peer đã xử lý |
| `writeAndFlush(message)` | Viết và flush trên các non-server channel | Trả `ChannelGroupFuture` gồm nhiều write future |
| `writeAndFlush(msg, matcher)` | Viết tới các channel thỏa điều kiện | `ChannelMatcher` chọn recipient; không tự tạo authorization |
| `close()` | Đóng các channel trong group | Thường dùng ở pha đóng child khi shutdown |
| `disconnect()` / `deregister()` | Thao tác transport/lifecycle hàng loạt | Không dùng thay `close()` một cách máy móc |
| `newCloseFuture()` | Theo dõi thời điểm các channel đang nằm trong group đóng | Không tự ra lệnh đóng; cần hiểu tập channel được theo dõi |

`ChannelGroupFuture` là **kết quả tổng hợp**, không phải một connection chung. Các `ChannelFuture` bên trong gắn với từng channel và có thể thành công/thất bại khác nhau.

### Broadcast tới tất cả client

Với `StringEncoder` được đặt trong pipeline của từng child, ứng dụng có thể phát cùng chuỗi tới cả nhóm:

~~~java
ChannelGroupFuture writes =
        clients.writeAndFlush("SERVER: Xin chào!\n");

// Gửi không chặn; writes sẽ hoàn thành sau khi các write future
// tương ứng hoàn tất ở phạm vi Netty.
~~~

`String` là object không reference-counted, còn `StringEncoder` của từng child mã hóa thành `ByteBuf` outbound. Chuỗi này cần có delimiter `\n` vì giao thức ví dụ dùng bản tin theo dòng. Nếu giao thức dùng length-prefix, phải có encoder phù hợp ở pipeline của **từng client**.

**Không được suy ra `writeAndFlush` đã gửi một “TCP packet duy nhất”.** TCP là luồng byte; decoder ở đầu nhận vẫn phải tách thông điệp. Một `ChannelGroupFuture` thành công cũng không chứng minh mọi client đã hiển thị hoặc xử lý tin nhắn: đó phải là ACK của giao thức ứng dụng.

### Broadcast có chọn lọc: ChannelMatcher

Một use case của phòng chat là **gửi tới mọi client trừ người gửi**:

~~~java
import io.netty.channel.group.ChannelMatchers;

clients.writeAndFlush(
        "USER_A: hello\n",
        ChannelMatchers.isNot(senderChannel));
~~~

`ChannelMatchers.isNot(...)` lựa chọn theo **đối tượng Channel**. Nó không kiểm tra người gửi có quyền broadcast hay không. Nếu gửi theo quyền, hãy duy trì trạng thái danh tính đã xác thực và xây `ChannelMatcher` có điều kiện phù hợp với thiết kế authorization.

Ví dụ chọn những connection còn active và có khả năng nhận thêm outbound tại thời điểm kiểm tra:

~~~java
import io.netty.channel.group.ChannelMatcher;

ChannelMatcher currentlyWritable =
        ch -> ch.isActive() && ch.isWritable();

clients.writeAndFlush(
        "METRIC: sample\n",
        currentlyWritable);
~~~

Đây chỉ là chính sách **best-effort**: các client không writable bị **bỏ qua**, nên dữ liệu có thể bị mất ở góc độ nghiệp vụ. Tình trạng `isWritable()` cũng có thể thay đổi ngay sau khi chọn. Với notification cần giao bảo đảm, phải có hàng đợi có giới hạn, cơ chế ACK/retry và khả năng tiếp tục khi writable trở lại; không dùng matcher như một giao thức giao hàng đáng tin cậy.

## 5. Theo dõi kết quả hàng loạt bằng ChannelGroupFuture

Broadcast có thể gặp lỗi một phần: client A ghi được, B đã đóng, C có lỗi I/O. `ChannelGroupFuture` giúp quan sát **future cho từng Channel**, không gộp tất cả lỗi thành một thông tin mơ hồ.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

ChannelGroupFuture broadcast =
        clients.writeAndFlush("SERVER: Maintenance soon\n");

broadcast.addListener((ChannelGroupFutureListener) result -> {
    if (!result.isSuccess()) {
        for (ChannelFuture one : result) {
            if (!one.isSuccess()) {
                // Ví dụ chỉ đếm lỗi, không in payload hoặc token.
                recordWriteFailure(one.channel(), one.cause());
            }
        }
    }
});
~~~

`recordWriteFailure` là hàm quan sát do ứng dụng xây dựng; đoạn trên minh họa cách đọc future. Khi nhóm không có recipient phù hợp, tập future có thể rỗng, nên không được suy luận “đã gửi thành công cho ít nhất một người” chỉ từ trạng thái chung.

**Lưu ý về callback và thread:** listener của group có thể chạy trên executor mà group được cấu hình, **không nhất thiết là EventLoop của mọi channel**. Nếu listener cập nhật trạng thái thuộc một channel, cần đưa phần thao tác đó về đúng `channel.eventLoop().execute(...)` hoặc áp dụng cơ chế thread-safe phù hợp. Đừng chặn callback bằng `await()`, `sync()`, JDBC blocking hoặc vòng lặp CPU dài.

Có thể dùng `isPartialSuccess()` và `isPartialFailure()` để mô tả kết quả trộn thành công/thất bại. Dù vậy, tiêu chí nghiệp vụ vẫn phải xét theo từng recipient: một broadcast “thành công một phần” cần quyết định retry, bỏ qua hay đánh dấu người nhận offline, và phải tránh gửi lặp không kiểm soát.

## 6. Ví dụ hoàn chỉnh: TCP broadcast server với ChannelGroup

Ví dụ dưới đây xây dựng server Netty 4.x phục vụ nhiều TCP client trên `127.0.0.1:9000`, giao thức **mỗi lệnh một dòng UTF-8**:

- `MSG <nội dung>`: broadcast tới mọi client **trừ người gửi**; người gửi nhận `QUEUED` (nghĩa là server đã chấp nhận xử lý lệnh, không phải tất cả người nhận đã ACK).
- `QUIT`: trả `BYE` rồi đóng connection đó.
- Lệnh khác: phản hồi `ERR:UNKNOWN_COMMAND`.

Server dùng một `ChannelGroup` cho các child channel, `LineBasedFrameDecoder` để tách đúng ranh giới dòng và `StringDecoder`/`StringEncoder` để chuyển byte ↔ text. Mỗi connection có pipeline riêng.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelMatchers;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class GroupBroadcastServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // stayClosed=true bảo vệ race giữa close() và child mới được thêm.
        ChannelGroup clients = new DefaultChannelGroup(
                "active-clients", GlobalEventExecutor.INSTANCE, true);

        Channel listening = null;
        try {
            listening = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast("frame",
                                    new LineBasedFrameDecoder(4096));
                            ch.pipeline().addLast("textIn",
                                    new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("textOut",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("chat",
                                    new BroadcastHandler(clients));
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Main thread, không phải callback EventLoop.
                    .channel();

            Channel server = listening;
            Runtime.getRuntime().addShutdownHook(
                    new Thread(server::close, "stop-listening"));

            System.out.println("Broadcast server at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }

            // Demo đóng mọi child ngay khi server dừng.
            // Production cần drain các thông điệp quan trọng trước khi close.
            clients.close().awaitUninterruptibly();

            bosses.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class BroadcastHandler
            extends SimpleChannelInboundHandler<String> {

        private final ChannelGroup clients;

        BroadcastHandler(ChannelGroup clients) {
            this.clients = clients;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            clients.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if ("QUIT".equals(command)) {
                ctx.writeAndFlush("BYE\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            if (command.startsWith("MSG ")) {
                // Đây chỉ là demo: production cần auth, quota,
                // giới hạn tốc độ gửi và kiểm tra nội dung.
                String text = command.substring(4);
                String from = ctx.channel().id().asShortText();
                String message = from + ": " + text + "\n";

                clients.writeAndFlush(
                        message, ChannelMatchers.isNot(ctx.channel()));
                ctx.writeAndFlush("QUEUED\n");
                return;
            }

            ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: ghi log có kiểm soát, đo metric.
            ctx.close();
        }
    }
}
~~~

### Vì sao mã ví dụ không tự duyệt Set?

- Khi client kết nối, `channelActive` thêm child vào `clients`. Những worker khác có thể thêm child cùng lúc; `DefaultChannelGroup` được thiết kế cho thao tác membership đồng thời.
- `clients.writeAndFlush(...)` chọn các child thỏa matcher, chuyển outbound event qua pipeline riêng của từng child. `StringEncoder` có mặt trong tất cả pipeline nên mọi tin nhắn dạng `String` được chuyển thành byte.
- Khi client `QUIT`, `ChannelFutureListener.CLOSE` đóng channel sau khi thao tác ghi phản hồi kết thúc. `DefaultChannelGroup` tự xóa channel đã đóng khỏi nhóm.
- Khi listening channel đóng, demo đi vào `finally` và đóng các child còn lại, sau đó shutdown `EventLoopGroup`. Không gọi `sync()`/`await()` trong handler.
- `ChannelGroup` chỉ chứa child trong ví dụ; listening channel không bị broadcast hoặc đóng nhầm thông qua một nhóm nghiệp vụ.

**Lưu ý về broadcast và race:** một channel có thể rời nhóm ngay sau khi matcher xét nó, nên một write future riêng lẻ vẫn có thể thất bại. Ngoài ra, `QUEUED` chỉ xác nhận nhánh xử lý của server đã xếp công việc gửi; muốn báo “tất cả thành viên nhận được” phải có cơ chế giao nhận/ACK riêng ở giao thức ứng dụng.

## 7. ByteBuf, reference counting và broadcast

Trường hợp gửi `String` qua `StringEncoder` như trên tránh việc người viết handler tự quản lý `ByteBuf` cho từng recipient. Nhưng giao thức nhị phân thường gửi `ByteBuf` trực tiếp. **Một `ByteBuf` được tham chiếu đếm không được ghi bừa cùng một instance đến nhiều Channel rồi release tùy tiện**.

Đối với triển khai `DefaultChannelGroup` trong Netty 4.x, các lời gọi `write(...)`/`writeAndFlush(...)` xử lý việc tạo bản sao thích hợp cho từng recipient và giải phóng reference ban đầu của message. Vì vậy, khi chuyển một `ByteBuf` cho group, **không tự release thêm** đối tượng gốc sau lời gọi:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf payload = Unpooled.copiedBuffer(
        "BROADCAST\n", StandardCharsets.UTF_8);

// Các channel nhận ByteBuf phải có pipeline outbound tương thích.
clients.writeAndFlush(payload);

// Không payload.release() ở đây: quyền sở hữu đã chuyển vào group.
// Không sửa/ghi lại payload sau khi đã truyền cho group.
~~~

Nếu cần gửi **các byte khác nhau** theo mỗi client, phải tạo message riêng hoặc quản lý `retainedDuplicate()/retain()/release()` đúng theo hợp đồng ownership. Nếu cần sử dụng lại dữ liệu sau broadcast, hãy sao chép dữ liệu hoặc giữ reference riêng **trước** khi chuyển quyền sở hữu; không tiếp tục đọc/ghi buffer đã được giao mà không kiểm soát vòng đời.

Với inbound, `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message sau `channelRead0()`. Nếu handler giữ buffer để gửi bất đồng bộ hoặc lưu lâu hơn callback, phải retain/copy phù hợp. Nếu dùng `ChannelInboundHandlerAdapter` và **tiêu thụ** một `ByteBuf` mà không forward, phải tự release. Leak và double-release có thể làm direct memory tăng hoặc gây `IllegalReferenceCountException`.

## 8. Broadcast không đồng nghĩa backpressure đã được giải quyết

Một ChannelGroup giúp **gửi một-to-many**, nhưng không giới hạn tổng lượng dữ liệu pending. Giả sử server có 5.000 client, mỗi client nhận chậm và server broadcast liên tục:

- Mỗi client có outbound buffer riêng; những write chưa ra được socket có thể tích lũy.
- `Channel.isWritable()` cùng `WriteBufferWaterMark` giúp nhận biết ngưỡng pending outbound; chúng không tự buộc một upstream message producer ngừng phát.
- Một lời gọi `clients.writeAndFlush(...)` có thể xếp thao tác đến nhiều channel, tạo tải CPU/memory lớn.
- Trạng thái `isWritable()` là tín hiệu về outbound capacity, **không** phải ACK rằng client đã xử lý message.

Các chính sách thường cần kết hợp:

| Yêu cầu giao hàng | Chính sách nên cân nhắc |
| --- | --- |
| Thông báo best-effort | Chỉ gửi tới những channel còn active/writable; chấp nhận bỏ qua và đo số lần bỏ |
| Thông báo phải nhận đủ | Có message ID, ACK ứng dụng, hàng đợi bền vững/có hạn và retry có idempotency |
| Peer nhận rất chậm | Pause producer, giới hạn queue hoặc chủ động đóng peer vi phạm chính sách |
| Dữ liệu nhạy cảm theo tenant | Tách nhóm/kiểm tra quyền trước khi gửi; không broadcast toàn hệ thống |
| Quá nhiều kết nối | Quota kết nối, admission control và quan sát Group size/traffic |
| Graceful shutdown | Ngừng accept, dừng producer, drain bounded in-flight, đóng child và shutdown groups |

Ví dụ phản ứng với thay đổi khả năng ghi ở **từng child handler**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canAcceptMore = ctx.channel().isWritable();

    // Ứng dụng tự hiện thực logic điều tiết producer.
    updateSubscriptionProducer(ctx.channel(), canAcceptMore);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateSubscriptionProducer` là hàm minh họa, không phải Netty API. Nếu chỉ tắt `AUTO_READ` ở một child, dữ liệu có thể vẫn nằm trong kernel buffer; việc quản lý inbound flow và outbound congestion cần được thiết kế theo từng giao thức, không dựa vào một thao tác duy nhất.

**Không chạy gửi hàng loạt kèm xử lý nặng trong EventLoop:** mã hóa mỗi message cho hàng nghìn recipient, truy vấn đồng bộ để lọc người nhận hoặc thống kê nặng có thể giữ thread I/O lâu. Hãy giảm công việc trên loop, cân nhắc partition recipient, batch/cadence và executor có giới hạn. Cũng không nên chuyển toàn bộ `writeAndFlush` của mỗi channel vào một hàng đợi ứng dụng vô hạn.

## 9. ChannelGroup không thay thế authentication, TLS và quản lý session

`ChannelGroup` chỉ biết các đối tượng `Channel`, không biết identity hay role của user.

- **Chỉ thêm vào nhóm có quyền sau khi xác thực.** `channelActive()` xác nhận kênh TCP hoạt động, không bảo đảm TLS handshake hoặc login hoàn tất.
- Với TLS, `SslHandler` phải được thêm vào pipeline đúng chỗ; sau handshake và application authentication, ứng dụng mới quyết định membership có quyền nhận dữ liệu.
- Một user có thể có **nhiều connection** (nhiều thiết bị) hoặc reconnect và nhận `ChannelId` mới. Vì vậy, `ChannelId` không phải user ID bền vững.
- Khi group quản lý membership theo tenant/phòng, phải kiểm tra permission ở cả bước join và khi publish. Tránh để client tự chọn tenant ID tùy ý mà không được xác thực.
- Nếu yêu cầu “mỗi user chỉ một phiên”, ứng dụng cần registry/logic thay thế phiên và xử lý race; `ChannelGroup` không tự áp đặt quy tắc này.

Ví dụ thứ tự sự kiện hợp lý:

~~~text
TCP accept
  ↓
child pipeline + SslHandler (nếu dùng TLS)
  ↓
TLS handshake OK
  ↓
authenticate application user
  ↓
authorize room / tenant
  ↓
ChannelGroup.add(channel) vào nhóm được phép
  ↓
nhận và broadcast message có giới hạn
  ↓
channelInactive / closeFuture → tự rời nhóm
~~~

**Tránh nhầm thứ tự:** mẫu `BroadcastHandler` phía trên thêm channel ngay khi active **chỉ để dạy membership**. Nó **không phải** mô hình an toàn cho server public vì chưa có authentication. Production phải đưa logic join xuống sau khi có danh tính và quyền hợp lệ.

## 10. Graceful shutdown với parent, child và ChannelGroup

Việc quản lý vòng đời thường cần **thứ tự** rõ ràng hơn một lời gọi `clients.close()`:

1. **Đánh dấu server đang shutdown** để từ chối connection/request mới theo chính sách.
2. **Đóng listening channel** để ngừng accept; vẫn có thể có child mới xuất hiện từ các accept gần đồng thời.
3. **Ngừng upstream producer**, gửi thông báo kết thúc phiên nếu giao thức yêu cầu và nếu còn writable.
4. **Chờ hoàn tất có deadline** cho message/ACK quan trọng; đừng đợi vô hạn trên EventLoop.
5. **Đóng toàn bộ child** qua `ChannelGroup.close()` (hoặc phân nhóm theo chính sách), quan sát future thất bại.
6. **Shutdown các EventLoopGroup** và executor nghiệp vụ sau khi không còn công việc phụ thuộc vào chúng.

`DefaultChannelGroup(..., true)` giúp xử lý race khi có channel đến sau `close()` của nhóm: channel mới thêm vào sẽ bị đóng. Tuy nhiên, nó **không đóng parent socket** và không tự drain các request nghiệp vụ.

Ví dụ đóng nhóm **bất đồng bộ** mà không chặn EventLoop:

~~~java
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

// Giả sử đã đóng parent và dừng producer.
// Không được kết luận message đã được peer xử lý chỉ vì future success.
ChannelGroupFuture closing = clients.close();
closing.addListener((ChannelGroupFutureListener) result -> {
    if (!result.isSuccess()) {
        recordCloseFailures(result); // Hàm quan sát do ứng dụng viết.
    }
    // Tiếp tục shutdown lifecycle trên coordinator thích hợp.
});
~~~

Trong ví dụ server hoàn chỉnh phía trên, `clients.close().awaitUninterruptibly()` chạy ở **main thread trong `finally`** chứ không chạy trong `channelRead0()`. Nếu cần graceful drain với deadline, phải xây lifecycle coordinator riêng thay vì biến listener thành một vòng `sync()` chặn EventLoop.

Sự khác nhau giữa `newCloseFuture()` và `close()` cũng quan trọng: `newCloseFuture()` giúp quan sát **các channel hiện có** được đóng, còn `close()` chủ động gửi lệnh đóng. Cả hai không tự giải quyết vấn đề “client mới vừa vào nhóm” hoặc “request vẫn còn đang xử lý” trừ khi ứng dụng đóng admission và điều phối vòng đời đúng cách.

## 11. Kiểm thử ChannelGroup bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra membership, outbound codec, broadcast và cleanup **không cần mở socket TCP thật**. Ví dụ JUnit 5 và Netty 4.x:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ChannelGroupTest {

    @Test
    void broadcastVaTuLoaiChannelDaDong() {
        ChannelGroup clients = new DefaultChannelGroup(
                "test-clients", GlobalEventExecutor.INSTANCE, true);

        EmbeddedChannel alice = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8));
        EmbeddedChannel bob = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8));

        try {
            assertTrue(clients.add(alice));
            assertTrue(clients.add(bob));
            assertEquals(2, clients.size());

            clients.writeAndFlush("HELLO\n");
            alice.runPendingTasks();
            bob.runPendingTasks();

            ByteBuf first = alice.readOutbound();
            ByteBuf second = bob.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("HELLO\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("HELLO\n",
                        second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }

            alice.close();
            alice.runPendingTasks();
            assertFalse(clients.contains(alice));

            clients.writeAndFlush("NEXT\n");
            bob.runPendingTasks();

            ByteBuf onlyBob = bob.readOutbound();
            assertNotNull(onlyBob);
            try {
                assertEquals("NEXT\n",
                        onlyBob.toString(StandardCharsets.UTF_8));
            } finally {
                onlyBob.release();
            }
            assertNull(alice.readOutbound());
        } finally {
            clients.close().awaitUninterruptibly();
            alice.finishAndReleaseAll();
            bob.finishAndReleaseAll();
        }
    }
}
~~~

Test trên minh họa ba hợp đồng: **thêm hai channel vào nhóm**, **broadcast đến đúng từng pipeline outbound**, và **tự loại channel đã đóng**. Các `ByteBuf` lấy từ `readOutbound()` thuộc ownership của test và phải được `release()` sau assert. `finishAndReleaseAll()` dọn message còn lại trong `EmbeddedChannel`.

**Giới hạn kiểm thử:** `EmbeddedChannel` không chạy TCP `Selector` thật, không chứng minh `ChannelGroupFuture` tương ứng một peer đã nhận được data, cũng không đo hiệu năng broadcast tới hàng nghìn client. Các bài test tích hợp cần kiểm tra client disconnect/reconnect, race khi server shutdown, write failure, client đọc chậm, TLS handshake và quyền truy cập ở môi trường mạng thực.

### Bộ tình huống nên bổ sung

| Test | Điều cần xác nhận |
| --- | --- |
| Gửi đến nhóm rỗng | Không leak buffer và không coi là “đã giao cho người nhận” |
| Client đóng giữa lúc broadcast | Có future thất bại/đường dọn hợp lệ, không gây crash vòng lặp |
| Thêm channel sau `close()` với `stayClosed=true` | Channel thêm muộn bị đóng, không sống vượt shutdown |
| `ChannelMatchers.isNot(sender)` | Người gửi không nhận lại broadcast nếu hợp đồng quy định |
| Đóng 1 child | Child khác và listening server tiếp tục hoạt động |
| Broadcast `ByteBuf` | Không leak hoặc double release ở mọi recipient |
| Client nhận rất chậm | Bounded queue và chính sách pause/drop/close đúng |
| Reconnect với danh tính đã xác thực | Membership cũ sạch và quyền nhóm mới được cấp đúng |

## 12. Tình huống thực tế: thông báo bảo trì tới nhiều phiên

Giả sử một nền tảng có 12.000 kết nối WebSocket/TCP sử dụng Netty, chia theo tenant. Bộ phận vận hành cần gửi thông báo “bảo trì sau 5 phút” tới **những phiên có quyền**.

Cách thiết kế hợp lý:

1. Client hoàn tất TLS và authentication, ứng dụng xác định tenant/role rồi thêm `Channel` vào nhóm phù hợp hoặc lưu metadata đi kèm để filter.
2. Khi publish, kiểm tra quyền của **người phát**, chuẩn hóa message và giới hạn số lượng/kích thước recipient.
3. Broadcast qua `ChannelGroup.writeAndFlush(...)` hoặc gửi theo lô phù hợp với backpressure; mỗi child dùng codec/protocol đúng của mình.
4. Quan sát `ChannelGroupFuture` và các failure; nếu thông báo bắt buộc nhận, dùng message ID/ACK tầng ứng dụng và cơ chế lưu trữ/retry có kiểm soát.
5. Khi client disconnect, `DefaultChannelGroup` tự gỡ channel. Khi server dừng, ngừng accept, drain message quan trọng, đóng child rồi shutdown các EventLoop.

Nếu một tenant có 10.000 kết nối nhưng chỉ 5.000 `Channel` còn writable, **không** được tuyên bố “10.000 thiết bị đã nhận thông báo” chỉ vì `writeAndFlush` được gọi một lần. Tình trạng socket, write future và xác nhận nghiệp vụ là **ba mức độ khác nhau**.

### Câu hỏi tự kiểm tra

1. **`ChannelGroup` có tạo EventLoop riêng cho từng client không?** Không. Nó quản lý tập membership, còn `EventLoopGroup` điều phối I/O.
2. **`DefaultChannelGroup` có tự loại child sau khi đóng không?** Có; nó theo dõi `closeFuture()` để tự xóa membership.
3. **`remove(channel)` có làm socket bị đóng không?** Không; đó chỉ là loại khỏi nhóm.
4. **`ChannelGroupFuture.isSuccess()` có chứng minh mọi client đã xử lý bản tin không?** Không; nếu cần xác nhận nghiệp vụ phải có ACK ứng dụng.
5. **Có thể broadcast `ByteBuf` rồi luôn gọi `release()` lên buffer gốc không?** Không; khi chuyển message cho `DefaultChannelGroup.writeAndFlush`, quyền sở hữu đã được chuyển theo hợp đồng API.
6. **`isWritable()` false có tự dừng producer bên ngoài Netty không?** Không. Ứng dụng phải điều tiết nguồn và giới hạn hàng đợi.
7. **Nên thêm channel vào nhóm có quyền ngay trong `channelActive()` không?** Chỉ khi chính sách đã đảm bảo channel có quyền; với dịch vụ public cần chờ xác thực/TLS theo yêu cầu.
8. **`clients.close()` thay thế cho đóng listening channel không?** Không, nếu listening channel không nằm trong `clients`.
9. **Có thể đợi `ChannelGroupFuture.await()` trong `channelRead0()` không?** Không nên: chặn EventLoop có thể làm các write/close cần nó không tiến triển.

**Ghi nhớ:** `ChannelGroup` là công cụ thuận tiện và an toàn hơn để **theo dõi tập Channel, broadcast, áp dụng matcher và đóng hàng loạt**. `DefaultChannelGroup` tự gỡ channel đã đóng; `ChannelGroupFuture` hỗ trợ theo dõi kết quả riêng từng recipient. Ứng dụng vẫn phải định nghĩa authentication, membership nghiệp vụ, giới hạn tài nguyên, ByteBuf ownership, backpressure, ACK và trình tự shutdown — không chặn `EventLoop` chỉ để chờ các thao tác nhóm.
