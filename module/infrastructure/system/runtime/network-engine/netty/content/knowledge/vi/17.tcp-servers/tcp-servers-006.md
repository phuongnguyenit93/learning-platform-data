# Quản lý danh sách kết nối và phát thông điệp tới nhiều client

## 1. Bài toán: server phải biết những client nào đang kết nối

Một TCP server Netty thường phục vụ nhiều client đồng thời. Mỗi client có một Channel riêng, một pipeline riêng và được một EventLoop xử lý. Khi một client gửi thông báo, server có thể cần phát thông điệp đó tới tất cả client khác, chỉ một nhóm client hoặc một phòng chat.

Nếu tự giữ danh sách channel bằng một ArrayList dùng chung, code có thể gặp race khi client kết nối/ngắt kết nối trong lúc server đang broadcast. Nếu không xóa channel đã đóng, danh sách giữ lại các connection cũ. Nếu gửi dữ liệu mà không kiểm soát client đọc chậm, outbound queue có thể tăng cho tới khi cạn bộ nhớ.

Trong chương TCP server của module RUNTIME_NETWORK_ENGINE_NETTY, bài này tập trung vào ba việc:

- Theo dõi vòng đời các client đang kết nối.
- Phát một thông điệp tới nhiều client, có thể loại trừ người gửi hoặc giới hạn theo nhóm.
- Theo dõi lỗi ghi và kiểm soát client chậm để server không giữ dữ liệu vô hạn.

Netty cung cấp ChannelGroup cho bài toán quản lý tập hợp channel và thực hiện các thao tác hàng loạt. Đây thường là lựa chọn phù hợp hơn một danh sách tự đồng bộ hóa khi mục tiêu là broadcast, close hoặc thao tác chung trên nhiều channel.

~~~text
                         TCP Server
                             |
                      ServerChannel
                       (accept)
                             |
            +----------------+----------------+
            |                |                |
            v                v                v
         Client A         Client B         Client C
         Channel A        Channel B        Channel C
            |                |                |
            +----------------+----------------+
                             |
                       ChannelGroup
                      "all clients"
                             |
                    writeAndFlush(message)
                             |
                +------------+------------+
                |            |            |
                v            v            v
             Channel A    Channel B    Channel C
~~~

## 2. ChannelGroup là gì?

ChannelGroup là một tập hợp các Channel có thể thực hiện thao tác hàng loạt. Các thao tác thường dùng:

| API | Ý nghĩa |
| --- | --- |
| add(channel) | Thêm channel vào group |
| remove(channel) | Gỡ channel khỏi group |
| contains(channel) | Kiểm tra membership |
| size() / isEmpty() | Đếm hoặc kiểm tra group |
| write(message) | Ghi message tới các channel phù hợp |
| writeAndFlush(message) | Ghi và flush tới các channel phù hợp |
| writeAndFlush(message, matcher) | Chỉ ghi tới channel khớp điều kiện |
| close() | Đóng các channel trong group |
| disconnect() | Disconnect các channel trong group |
| newCloseFuture() | Tạo future theo dõi việc đóng các channel |

Một implementation phổ biến:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
~~~

DefaultChannelGroup được thiết kế để hỗ trợ truy cập đồng thời. Khi channel đóng, group tự loại bỏ channel đã đóng theo cơ chế của Netty. Code lifecycle vẫn có thể gọi remove() tường minh để thể hiện rõ thời điểm connection rời registry; thao tác remove lặp lại không làm channel sống lại.

GlobalEventExecutor.INSTANCE là executor dùng cho các thông báo/listener của group. Đây là singleton do Netty quản lý; ứng dụng không tự shutdown executor toàn cục này.

### ChannelGroup không phải session database

Group lưu tập hợp channel và hỗ trợ thao tác hàng loạt. Nó không thay thế kho session chứa principal, quyền, trạng thái protocol, subscription hoặc request đang chờ.

| Thành phần | Dữ liệu nên giữ |
| --- | --- |
| ChannelGroup | Tập channel đang thuộc một nhóm |
| Channel.attr(AttributeKey) | Metadata gắn với một channel cụ thể |
| ConcurrentMap<ChannelId, Session> | Session/application state cần tra cứu theo channel |
| ConcurrentMap<RoomId, ChannelGroup> | Membership của các phòng hoặc topic |
| Database/cache | Dữ liệu người dùng, quyền, lịch sử hoặc trạng thái cần tồn tại sau disconnect |

Không dùng một static ChannelGroup toàn cục nếu ứng dụng có nhiều server instance, tenant hoặc phạm vi bảo mật khác nhau. Registry nên thuộc đúng server/service/tenant để tránh phát dữ liệu nhầm phạm vi.

## 3. Đưa child Channel vào group và gỡ khi disconnect

Với ServerBootstrap, server channel dùng để accept kết nối; mỗi kết nối client tạo một child channel. Thông thường chỉ đưa child channel vào group client.

Một handler theo dõi vòng đời:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.group.ChannelGroup;

public final class ConnectionRegistryHandler
        extends ChannelInboundHandlerAdapter {

    private final ChannelGroup clients;

    public ConnectionRegistryHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        clients.add(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        clients.remove(ctx.channel());
        ctx.fireChannelInactive();
    }
}
~~~

channelActive() xảy ra khi child channel đã active. channelInactive() báo connection không còn active. Group cũng tự dọn channel đóng, nhưng remove() ở lifecycle handler làm rõ ý định và giúp registry được cập nhật tại điểm ứng dụng xử lý disconnect.

### Đừng quên gọi tiếp lifecycle event

Sau khi cập nhật registry, handler phải gọi ctx.fireChannelActive() hoặc ctx.fireChannelInactive() nếu pipeline phía sau còn cần nhận sự kiện. Nếu bỏ qua, handler sau có thể không biết connection đã được kích hoạt hoặc đóng.

### Có nên thêm server listening channel vào clients?

Thông thường không. ServerChannel chỉ accept child connections, không phải một client để nhận broadcast. Nếu đưa listening channel vào cùng group, broadcast có thể cố ghi message vào channel không có ý nghĩa như client. Dùng một group riêng nếu cần quản lý server channel hoặc nhiều listener.

## 4. Broadcast tới tất cả client

Khi nhận một message từ một client, server có thể phát thông điệp tới tất cả channel trong group:

~~~java
clients.writeAndFlush("SERVER: maintenance starts in 5 minutes\n");
~~~

writeAndFlush() trả về ChannelGroupFuture, đại diện cho kết quả thao tác ghi trên các channel phù hợp. Nó không có nghĩa tất cả client đã nhận hoặc xử lý message ở tầng ứng dụng.

Ví dụ handler text:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

public final class BroadcastHandler
        extends SimpleChannelInboundHandler<String> {

    private final ChannelGroup clients;

    public BroadcastHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        String outbound = "MESSAGE: " + line + "\n";

        ChannelGroupFuture writes = clients.writeAndFlush(outbound);
        writes.addListener((ChannelGroupFutureListener) future -> {
            if (!future.isSuccess()) {
                // Ghi metric/log tổng hợp; không block EventLoop.
                recordBroadcastFailure();
            }
        });
    }

    private static void recordBroadcastFailure() {
        // Thay bằng metric/logger không blocking của ứng dụng.
    }
}
~~~

Ví dụ dùng String, một kiểu immutable không reference-counted, để tập trung vào broadcast. Pipeline của từng channel cần có StringEncoder để chuyển chuỗi thành bytes.

### Broadcast có bao gồm người gửi?

Nếu người gửi cũng nằm trong group, writeAndFlush() không lọc nó ra. Có thể chọn một trong hai chính sách:

- Echo lại cho người gửi: broadcast tới cả group.
- Chỉ gửi cho client khác: dùng ChannelMatcher loại trừ sender.

~~~java
import io.netty.channel.group.ChannelMatchers;

clients.writeAndFlush(
    "MESSAGE: " + line + "\n",
    ChannelMatchers.isNot(ctx.channel())
);
~~~

ChannelMatchers.isNot(channel) tạo matcher không khớp channel được chỉ định. Điều này hữu ích cho chat, nơi server phát nội dung tới mọi người trừ người gửi.

## 5. ChannelGroupFuture: một broadcast có nhiều kết quả ghi

Một lần broadcast có thể thành công ở một số channel và thất bại ở channel khác. ChannelGroupFuture gom kết quả của các write thành một future.

~~~text
writeAndFlush(message)
         |
         v
    ChannelGroupFuture
         |
   +-----+-------+--------+
   |             |        |
   v             v        v
Channel A     Channel B  Channel C
 success       success    failure
   |             |        |
   +-------------+--------+
                 |
          aggregate result
       success / partial / failure
~~~

Các trạng thái cần hiểu:

- isSuccess(): tất cả thao tác ghi trong group thành công theo kết quả future.
- isPartialSuccess(): có thao tác thành công và có thao tác thất bại.
- isPartialFailure(): có một phần thao tác thất bại.
- isDone(): thao tác đã hoàn tất.
- find(channel): tra future tương ứng với channel cụ thể.

Có thể dùng listener để ghi nhận kết quả:

~~~java
ChannelGroupFuture future = clients.writeAndFlush(message);

future.addListener((ChannelGroupFutureListener) result -> {
    if (result.isSuccess()) {
        recordBroadcastSuccess();
    } else if (result.isPartialSuccess()) {
        recordPartialBroadcast();
    } else {
        recordBroadcastFailure();
    }
});
~~~

Các hàm record...() là metric/logger của ứng dụng. Không dùng await(), sync() hoặc get() trên I/O EventLoop để chờ group future; hãy dùng listener.

### Broadcast không phải giao dịch nguyên tử

Nếu A ghi thành công nhưng B ghi thất bại, Netty không tự rollback message đã gửi tới A. Group future báo kết quả tổng hợp, không biến broadcast thành một giao dịch all-or-nothing.

Nếu nghiệp vụ cần biết client đã xử lý message, phải có ACK ở tầng ứng dụng, correlation ID và timeout. Thành công của ChannelFuture thường chỉ xác nhận thao tác ghi của Netty đã hoàn tất theo hợp đồng transport, không chứng minh peer application đã nhận/commit.

## 6. Code TCP chat server ở mức khung

Ví dụ sau tạo server TCP với:

- Một ChannelGroup giữ các child channel.
- Framing theo dòng với giới hạn 8 KiB.
- UTF-8 decoder/encoder.
- Thêm client khi channel active và thông báo join.
- Broadcast message tới các client khác.
- Gỡ client và thông báo leave khi channel inactive.
- Giới hạn outbound write buffer bằng watermark.

### Handler của từng client

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;
import io.netty.channel.group.ChannelMatchers;

public final class ChatClientHandler
        extends SimpleChannelInboundHandler<String> {

    private final ChannelGroup clients;

    public ChatClientHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        clients.add(ctx.channel());

        String joined = "SERVER: " +
            ctx.channel().remoteAddress() + " joined\n";

        clients.writeAndFlush(
            joined, ChannelMatchers.isNot(ctx.channel()));

        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        String message = line.trim();
        if (message.isEmpty()) {
            return;
        }

        // Production phải gắn danh tính đã xác thực,
        // kiểm tra quyền, rate limit và giới hạn kích thước nội dung.
        String outbound = "MESSAGE: " + message + "\n";

        ChannelGroupFuture writes = clients.writeAndFlush(
            outbound, ChannelMatchers.isNot(ctx.channel()));

        writes.addListener((ChannelGroupFutureListener) result -> {
            if (!result.isSuccess()) {
                recordBroadcastFailure();
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        clients.remove(ctx.channel());

        String left = "SERVER: " +
            ctx.channel().remoteAddress() + " left\n";

        clients.writeAndFlush(left);
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Log có kiểm soát, tránh ghi payload nhạy cảm.
        ctx.close();
    }

    private static void recordBroadcastFailure() {
        // Metric/logger của ứng dụng.
    }
}
~~~

Trong ví dụ này SimpleChannelInboundHandler<String> nhận chuỗi không reference-counted nên không cần release thủ công. LineBasedFrameDecoder loại delimiter newline mặc định; server thêm newline lại khi encode response.

### Bootstrap và lifecycle server

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class ChatServer {

    private final EventLoopGroup bossGroup =
        new NioEventLoopGroup(1);

    private final EventLoopGroup workerGroup =
        new NioEventLoopGroup();

    private final ChannelGroup clients =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap();

        bootstrap.group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childOption(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(32 * 1024, 64 * 1024))
            .childHandler(new io.netty.channel.ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast("lineFrame",
                            new LineBasedFrameDecoder(8192))
                        .addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8))
                        .addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8))
                        .addLast("chat",
                            new ChatClientHandler(clients));
                }
            });

        serverChannel = bootstrap.bind(port).sync().channel();
    }

    // Gọi từ thread quản lý lifecycle, không gọi và chờ ngay trên EventLoop.
    public void shutdown() {
        if (serverChannel != null) {
            serverChannel.close().syncUninterruptibly();
        }

        // Đóng các child channels còn trong registry.
        clients.close().awaitUninterruptibly();

        bossGroup.shutdownGracefully().syncUninterruptibly();
        workerGroup.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

Đây là khung server cho Netty 4.x. Lớp gọi start() nên giữ thread quản lý sống theo vòng đời ứng dụng và gọi shutdown() khi nhận tín hiệu dừng. Trong ứng dụng thực, dùng lifecycle manager/framework của service thay vì gọi shutdown() từ một callback I/O.

SO_BACKLOG áp dụng cho hàng đợi accept ở tầng hệ điều hành; nó không phải giới hạn số client đang hoạt động. Muốn giới hạn connection cần admission control riêng.

### Thứ tự pipeline

Inbound đi từ HEAD xuống TAIL:

~~~text
Socket
  -> LineBasedFrameDecoder
  -> StringDecoder
  -> ChatClientHandler
~~~

Outbound từ handler đi ngược về HEAD:

~~~text
ChatClientHandler
  -> StringEncoder
  -> Socket
~~~

StringEncoder được đặt trước ChatClientHandler trong danh sách pipeline để write từ cuối pipeline đi ngược qua encoder.

## 7. Quản lý danh sách theo phòng hoặc topic

Một group duy nhất phù hợp khi mọi client nhận cùng một broadcast. Chat room, tenant hoặc topic cần nhiều group:

~~~text
Client registry
   |
   +-- allClients
   |
   +-- rooms["engineering"]
   |       +-- Channel A
   |       +-- Channel C
   |
   +-- rooms["support"]
           +-- Channel B
           +-- Channel C
~~~

Một cấu trúc có thể dùng:

~~~java
ConcurrentMap<String, ChannelGroup> rooms =
    new ConcurrentHashMap<>();

ChannelGroup room = rooms.computeIfAbsent(
    roomId,
    id -> new DefaultChannelGroup(GlobalEventExecutor.INSTANCE));

room.add(channel);
~~~

Khi client rời phòng:

~~~java
ChannelGroup room = rooms.get(roomId);
if (room != null) {
    room.remove(channel);
    if (room.isEmpty()) {
        rooms.remove(roomId, room);
    }
}
~~~

Đoạn cleanup đơn giản trên minh họa ý tưởng; trong hệ thống có join/leave đồng thời, việc xóa room rỗng cần được tuần tự hóa hoặc dùng compute()/membership lock phù hợp để tránh race: một thread thêm client vào group trong lúc thread khác xóa group khỏi map.

### Lưu membership per-channel

Có thể dùng AttributeKey để biết client đang tham gia phòng nào:

~~~java
private static final AttributeKey<String> ROOM_ID =
    AttributeKey.valueOf("chat.roomId");

ctx.channel().attr(ROOM_ID).set(roomId);
~~~

Khi channel inactive, lấy room ID, remove channel khỏi room group rồi xóa attribute. Nếu một channel tham gia nhiều room, dùng tập room ID per-channel và cập nhật hai chiều nhất quán.

**Bảo mật:** chỉ thêm channel vào room sau khi xác thực và kiểm tra quyền join. Không để client tự chọn room ID tùy ý rồi nhận broadcast riêng tư của tenant khác.

## 8. Lọc người nhận: ChannelMatcher và các chính sách broadcast

ChannelGroup hỗ trợ ChannelMatcher để chỉ chọn channel phù hợp. Các matcher thường dùng gồm:

- ChannelMatchers.is(channel): chỉ channel được chỉ định.
- ChannelMatchers.isNot(channel): tất cả trừ channel được chỉ định.
- ChannelMatchers.isInstanceOf(type): lọc theo loại channel.
- ChannelMatchers.isNonServerChannel(): chỉ child/client channel.
- Matcher tùy biến: kiểm tra thuộc tính hoặc policy của ứng dụng.

Ví dụ loại trừ sender:

~~~java
clients.writeAndFlush(message, ChannelMatchers.isNot(sender));
~~~

Ví dụ chỉ broadcast tới client channel (nếu group có thể chứa nhiều loại channel):

~~~java
clients.writeAndFlush(
    message, ChannelMatchers.isNonServerChannel());
~~~

Với room hoặc tenant, nên duy trì group riêng để membership rõ ràng thay vì viết matcher truy vấn database cho mỗi lần broadcast. Matcher cần nhanh và không blocking vì việc broadcast có thể được gọi thường xuyên.

## 9. ChannelGroup và thread safety: điều gì được bảo đảm?

Một DefaultChannelGroup hỗ trợ thao tác từ nhiều thread. Nhiều EventLoop có thể cùng thêm/xóa channel hoặc khởi phát broadcast. Điều này giúp registry an toàn hơn một ArrayList tự quản lý.

Tuy nhiên, **thread-safe collection không đồng nghĩa broadcast có thứ tự toàn cục**:

- Mỗi channel có EventLoop và outbound buffer riêng.
- Hai thread có thể phát hai broadcast gần như đồng thời.
- Channel A và B có thể quan sát thứ tự khác nhau nếu các thao tác được khởi phát đồng thời từ nhiều nguồn.
- Group future tổng hợp kết quả ghi, không tạo một thứ tự commit chung cho toàn hệ thống.

Nếu protocol cần cùng một thứ tự message trên mọi client, hãy tạo một luồng phát duy nhất (sequencer) hoặc cấp sequence number trước khi fan-out:

~~~text
Producer A ----+
               |
Producer B ----+--> Broadcast sequencer
               |        |
Producer C ----+        +--> seq=100 -> all recipients
                        +--> seq=101 -> all recipients
                        +--> seq=102 -> all recipients
~~~

Client có thể phát hiện gap hoặc reorder dựa trên sequence. Cần định nghĩa rõ điều gì xảy ra nếu một client bỏ lỡ sequence hoặc reconnect.

### Tránh state mutable dùng chung trong message

String và DTO immutable phù hợp để broadcast. Nếu phát một object mutable và tiếp tục sửa nó trong khi các channel đang encode, kết quả có thể khác nhau hoặc race. Tạo message immutable, hoặc tạo bản riêng cho mỗi recipient.

## 10. Reference counting khi broadcast ByteBuf

Với message là String, không có reference counting. Với ByteBuf hoặc ByteBufHolder, cần chú ý ownership.

ChannelGroup.write()/writeAndFlush() có hợp đồng riêng cho message reference-counted: Netty tạo các bản tham chiếu phù hợp cho các channel đích và giải phóng message gốc sau khi phân phối thao tác ghi theo API. Vì vậy, khi dùng trực tiếp API group, **không tự retain/release thêm một lần theo từng recipient**. Đọc Javadoc của đúng phiên bản Netty đang dùng nếu thay đổi overload hoặc cách phát message.

Ví dụ broadcast một buffer:

~~~java
ByteBuf notice = ctx.alloc().buffer();
notice.writeBytes(payloadBytes);

// ChannelGroup nhận message và quản lý fan-out/refcount theo hợp đồng API.
clients.writeAndFlush(notice);
~~~

Sau khi chuyển message cho ChannelGroup.writeAndFlush(), caller không được tiếp tục sửa hoặc release cùng reference gốc. Nếu cần giữ payload để dùng tiếp, tạo reference/copy riêng trước khi bàn giao.

### Nếu tự lặp qua từng channel

Khi tự triển khai fan-out để áp dụng policy riêng cho từng client, cần tạo reference hợp lệ cho mỗi write:

~~~java
try {
    for (Channel recipient : clients) {
        if (recipient == sender || !recipient.isActive()) {
            continue;
        }

        ByteBuf perRecipient = source.retainedDuplicate();
        boolean handedOff = false;
        try {
            recipient.writeAndFlush(perRecipient);
            handedOff = true; // Outbound pipeline nhận ownership.
        } finally {
            if (!handedOff) {
                perRecipient.release();
            }
        }
    }
} finally {
    // Caller release reference gốc dù quá trình fan-out kết thúc bằng lỗi.
    source.release();
}
~~~

Đây là khung minh họa ownership: mỗi retained duplicate được chuyển cho outbound pipeline của một channel; pipeline sẽ xử lý reference của write đó. Caller giải phóng reference gốc đúng một lần sau khi không còn dùng. Nếu bất kỳ thao tác tạo duplicate/ghi nào ném lỗi trước khi bàn giao, phải release duplicate chưa được chuyển và vẫn cleanup reference gốc. Với payload nhỏ, copy sang immutable DTO/String thường đơn giản hơn.

Không dùng chung một ByteBuf mutable cho nhiều channel mà không có quy tắc reference counting rõ. Đặc biệt, không ghi thêm byte vào source sau khi bắt đầu fan-out.

## 11. Slow clients và outbound backpressure

Một client có thể đọc rất chậm hoặc ngừng đọc. Server vẫn tiếp tục broadcast; dữ liệu ghi cho client đó tích lũy trong outbound buffer.

Channel.isWritable() phản ánh trạng thái write buffer so với watermark. Khi số byte chờ ghi vượt high watermark, channel có thể trở thành non-writable; khi giảm dưới low watermark, nó có thể writable lại.

~~~text
Broadcast liên tục
      |
      v
Client outbound buffer
      |
      +-- pending bytes < low watermark --> writable
      |
      +-- pending bytes > high watermark -> non-writable
                                            |
                                      slow consumer
~~~

Có thể cấu hình watermark:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
~~~

Giá trị thấp/cao ở đây chỉ là ví dụ. Chọn theo kích thước message, số client, bộ nhớ cho mỗi connection và tốc độ đọc thực tế.

### Theo dõi channelWritabilityChanged

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

pauseProducerFor() và resumeProducerFor() là logic ứng dụng. Với broadcast fan-out, producer có thể giảm tốc độ, tạm bỏ các thông báo không quan trọng hoặc chuyển sang một queue giới hạn theo client.

### Lọc client chậm khi broadcast

Nếu policy cho phép bỏ qua client đang non-writable, có thể kiểm tra từng channel:

~~~java
for (Channel recipient : clients) {
    if (recipient == sender || !recipient.isActive()) {
        continue;
    }

    if (!recipient.isWritable()) {
        recordSlowClient(recipient);
        continue; // Policy demo: bỏ thông báo này cho client chậm.
    }

    recipient.writeAndFlush(message);
}
~~~

isWritable() có thể đổi ngay sau khi kiểm tra; đây là tín hiệu admission gần đúng, không phải khóa bảo đảm queue sẽ không tăng. Nếu message bắt buộc phải giao, cần queue per-client có giới hạn, retry/ACK và policy disconnect khi vượt quota. Không giữ message vô hạn.

### Chính sách cho từng loại thông điệp

| Loại message | Khi client chậm |
| --- | --- |
| Presence/typing indicator | Có thể bỏ hoặc coalesce chỉ giữ trạng thái mới nhất |
| Telemetry cập nhật liên tục | Có thể lấy mẫu hoặc gộp batch |
| Chat/event bắt buộc | Queue giới hạn, sequence/ACK hoặc disconnect client quá chậm |
| Lệnh điều khiển quan trọng | Cần ACK ở tầng ứng dụng và retry có giới hạn |
| Snapshot trạng thái | Có thể bỏ snapshot cũ, gửi snapshot mới nhất |

Không phải mọi broadcast đều cần gửi mọi message. Policy nên theo semantics của dữ liệu.

### setAutoRead(false) không phải thuốc chữa chung

Tạm dừng inbound read có thể giảm lượng request client gửi vào server, nhưng nó không tự xóa bytes đã nằm trong outbound queue. Đối với client đọc chậm, cần xử lý write pressure ở chính channel đó. Chỉ dùng setAutoRead(false) khi có cơ chế resume đọc rõ ràng và đã cân nhắc ảnh hưởng hai chiều.

## 12. Broadcast lỗi và xử lý channel không còn hoạt động

Trong lúc group đang broadcast, một channel có thể đóng, reset hoặc write thất bại. Điều đó không nhất thiết làm các channel khác thất bại.

Listener trên ChannelGroupFuture cho biết kết quả tổng hợp; nếu cần điều tra từng channel, duyệt các future thành phần theo API ChannelGroupFuture của phiên bản Netty đang dùng và ghi lại ChannelId, nguyên nhân, thời điểm.

Không nên:
- Retry vô hạn cho channel đã đóng.
- Chặn EventLoop để đợi tất cả client.
- Đóng toàn bộ server chỉ vì một client write thất bại.
- Ghi log toàn bộ payload nhạy cảm khi write lỗi.

Có thể đóng riêng client lỗi nghiêm trọng hoặc để lifecycle handler dọn nó. Nếu broadcast là message quan trọng, thiết kế ACK/sequence/retry ở protocol, không suy luận delivery từ group future.

## 13. Graceful shutdown: dừng accept rồi đóng các client

Khi server shutdown, cần phân biệt:

- Listening channel: nhận kết nối mới.
- Child channels: các client hiện đang kết nối.
- Boss EventLoopGroup: xử lý accept.
- Worker EventLoopGroup: xử lý I/O của child channels.
- Các worker/service bên ngoài: có thể còn request đang chạy.

Trình tự thường dùng:

~~~text
Shutdown requested
       |
       v
Close server listening channel
       |
       v
Stop accepting new clients
       |
       v
Drain hoặc từ chối request mới
       |
       v
Close ChannelGroup (child channels)
       |
       v
Shutdown worker services
       |
       v
Shutdown boss/worker EventLoopGroups
~~~

Ví dụ:

~~~java
public void shutdown() {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }

    clients.close().awaitUninterruptibly();

    bossGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

Gọi hàm này từ thread quản lý ứng dụng, không gọi rồi chờ ngay trên EventLoop đang xử lý channel. Nếu cần graceful drain, trước khi clients.close() hãy ngừng admission, đợi request pending trong một deadline hữu hạn, sau đó đóng phần còn lại.

ChannelGroup.close() đóng các channel trong group; nó không tự hủy database transaction hoặc worker task mà ứng dụng đã chuyển ra executor khác. Các task đó cần cancellation/cleanup riêng.

## 14. Connection registry và metadata của từng client

Ngoài membership trong group, ứng dụng thường cần biết ai đang kết nối và thuộc room nào.

Có thể gắn metadata với channel:

~~~java
import io.netty.util.AttributeKey;

public final class ChannelAttributes {
    public static final AttributeKey<String> USER_ID =
        AttributeKey.valueOf("app.userId");

    public static final AttributeKey<String> ROOM_ID =
        AttributeKey.valueOf("app.roomId");

    private ChannelAttributes() { }
}
~~~

Sau khi authentication thành công:

~~~java
ctx.channel().attr(ChannelAttributes.USER_ID).set(principal.id());
~~~

Khi broadcast, có thể lấy ID đã xác thực để tạo prefix:

~~~java
String userId = ctx.channel().attr(ChannelAttributes.USER_ID).get();
String outbound = userId + ": " + message + "\n";
~~~

Không lấy username từ chuỗi client tự gửi rồi coi đó là danh tính. remoteAddress() chỉ là địa chỉ mạng, không phải principal đã xác thực. Nếu metadata thay đổi từ nhiều thread, hãy đưa update về EventLoop hoặc dùng cấu trúc thread-safe phù hợp.

Một ChannelGroup có thể chứa channel đã xác thực hoặc mọi channel đang mở. Hai cách có ý nghĩa khác nhau:

- allConnections: theo dõi mọi child channel, kể cả đang handshake.
- authenticatedClients: chỉ thêm sau khi auth thành công.
- roomGroup: chỉ chứa channel được phép nhận thông tin của room.

Đặt tên group theo policy giúp tránh gửi message riêng tư tới connection chưa xác thực.

## 15. Room membership: join, leave và broadcast đúng phạm vi

Với chat room, client không nên được thêm vào group trước khi kiểm tra quyền. Quy trình:

1. Xác thực session.
2. Validate room ID.
3. Kiểm tra quyền join.
4. Thêm channel vào room group.
5. Ghi room ID vào metadata per-channel.
6. Khi leave hoặc disconnect, remove khỏi room group và xóa metadata.
7. Broadcast chỉ trên group của room đó.

~~~text
Client A ---- join("engineering") ----+
                                      |
Client C ---- join("engineering") ----+--> rooms["engineering"]
                                      |          |
Client B ---- join("support") --------+          +--> broadcast only to A,C
                                                 |
                                      rooms["support"] --> B
~~~

Một client có thể tham gia nhiều room; khi đó metadata phải là tập hợp room ID thay vì một giá trị đơn. Cần đảm bảo thao tác join/leave đồng bộ giữa room group và metadata để disconnect không để membership mồ côi.

Không dùng ChannelGroup thay thế authorization. Group chỉ biểu diễn membership hiện tại; quyền join phải được kiểm tra tại thời điểm join và khi quyền bị thu hồi.

## 16. Kiểm thử broadcast bằng EmbeddedChannel

EmbeddedChannel giúp kiểm tra logic group và message outbound trong bộ nhớ. Test sau tạo ba channel: sender, client A và client B. Broadcast loại trừ sender; hai client còn lại phải nhận cùng nội dung.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelMatchers;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

public final class ChannelGroupBroadcastCheck {

    private static void assertEquals(Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual);
        }
    }

    private static void assertNoOutbound(EmbeddedChannel channel) {
        Object actual = channel.readOutbound();
        if (actual != null) {
            throw new AssertionError("Expected no outbound message: " + actual);
        }
    }

    public static void main(String[] args) {
        ChannelGroup clients =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

        EmbeddedChannel sender = new EmbeddedChannel();
        EmbeddedChannel clientA = new EmbeddedChannel();
        EmbeddedChannel clientB = new EmbeddedChannel();

        try {
            clients.add(sender);
            clients.add(clientA);
            clients.add(clientB);

            ChannelGroupFuture writes = clients.writeAndFlush(
                "hello clients",
                ChannelMatchers.isNot(sender));

            sender.runPendingTasks();
            clientA.runPendingTasks();
            clientB.runPendingTasks();

            writes.syncUninterruptibly();

            assertNoOutbound(sender);
            assertEquals("hello clients", clientA.readOutbound());
            assertEquals("hello clients", clientB.readOutbound());

            System.out.println("PASS: broadcast excludes sender");
        } finally {
            clients.close().awaitUninterruptibly();
            sender.finishAndReleaseAll();
            clientA.finishAndReleaseAll();
            clientB.finishAndReleaseAll();
        }
    }
}
~~~

Test dùng String immutable nên không cần kiểm tra ByteBuf reference count. Nếu test đọc một ByteBuf bằng readOutbound(), test đã nhận ownership và phải release buffer đó.

### Test membership lifecycle

Có thể gắn ConnectionRegistryHandler vào EmbeddedChannel rồi kiểm tra:

- Sau khi channel active, clients.contains(channel) là true.
- Sau khi close và chạy pending tasks, channel không còn được xem là client hoạt động.
- Thêm/gỡ nhiều channel đồng thời không làm hỏng registry.
- Server listening channel không bị thêm vào group client.

Khi kiểm thử tự động việc auto-remove của group, cần đợi close future/task liên quan hoàn tất trước khi khẳng định size() vì lifecycle có thể được xử lý bất đồng bộ.

### Test broadcast partial failure

Dùng một channel giả lập write failure hoặc đóng một client trước khi broadcast để xác minh:

- Group future báo thất bại/partial failure phù hợp.
- Các channel khỏe vẫn nhận message.
- Server không đóng toàn bộ group chỉ vì một write lỗi.
- Metric lỗi ghi tăng đúng và không ghi payload nhạy cảm.

EmbeddedChannel kiểm tra pipeline logic; test socket thật mới xác minh hành vi reset TCP, client đọc chậm và network failure.

## 17. Quan sát và metric cho connection registry

Một registry có ích khi cung cấp số liệu vận hành:

| Metric | Ý nghĩa |
| --- | --- |
| Active child channels | Số client đang kết nối |
| Authenticated channels | Số client đã xác thực |
| Channels per room | Phân bố thành viên từng room |
| Broadcast count | Số lượt phát |
| Broadcast recipients | Số channel được chọn |
| Broadcast success/failure | Kết quả write tổng hợp |
| Non-writable channels | Số client đang chậm |
| Pending outbound bytes | Áp lực ghi theo channel |
| Connection duration | Thời gian sống của kết nối |
| Disconnect reason | Lý do channel rời hệ thống |

ChannelGroup.size() có thể dùng làm số liệu gần thời gian thực, nhưng metric cần hiểu đây là snapshot của registry. Không dùng nó như một cơ chế quota tuyệt đối nếu nhiều channel đang connect/disconnect đồng thời; quota cần admission control có tính nguyên tử.

Dùng ChannelId hoặc ID đã xác thực cho trace; tránh đưa địa chỉ IP/username nhạy cảm vào metric label có cardinality cao.

## 18. Bảo mật khi phát thông điệp tới nhiều client

Broadcast có thể biến một lỗi phân quyền nhỏ thành rò rỉ dữ liệu cho nhiều người nhận.

Các nguyên tắc:

- Xác thực client trước khi thêm vào group dành cho người dùng.
- Phân tách group theo tenant, room hoặc topic có ranh giới bảo mật.
- Kiểm tra quyền publish và quyền subscribe độc lập.
- Không dùng chuỗi client tự khai báo làm principal.
- Giới hạn message size và tốc độ broadcast.
- Encode dữ liệu theo protocol, không ghép chuỗi tùy tiện với dữ liệu có thể tạo delimiter injection.
- Không broadcast token, credential hoặc thông tin nội bộ.
- Khi thu hồi quyền, remove channel khỏi group liên quan ngay trên luồng state được quản lý.
- Có policy cho client không đọc hoặc cố tình giữ outbound buffer.

Với TLS, mỗi child channel thường có SslHandler riêng trong pipeline. ChannelGroup chỉ quản lý channel và write message; nó không thay TLS handshake, certificate validation hoặc authorization.

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng ArrayList<Channel> chung không đồng bộ | Race khi connect/disconnect và broadcast | Dùng ChannelGroup hoặc registry concurrent |
| Không remove channel khi đóng | Danh sách giữ connection cũ | Theo dõi channelInactive và group lifecycle |
| Thêm listening ServerChannel vào group client | Broadcast tới channel không phải client | Chỉ thêm child channels |
| Dùng một group cho nhiều tenant | Rò rỉ message giữa tenant | Group riêng theo phạm vi bảo mật |
| Broadcast gồm cả sender ngoài ý muốn | Client nhận echo trùng | Dùng ChannelMatchers.isNot(sender) |
| Không kiểm tra ChannelGroupFuture | Không thấy partial write failure | Listener và metric theo kết quả |
| Coi write success là client đã xử lý | Mất bảo đảm ở tầng nghiệp vụ | ACK/correlation ID nếu cần |
| Chờ future bằng sync trên EventLoop | Chặn I/O | Dùng listener |
| Broadcast ByteBuf mutable dùng chung | Sai ownership hoặc dữ liệu bị sửa | Dùng ChannelGroup contract hoặc retained duplicate riêng |
| Release ByteBuf thêm sau ChannelGroup.writeAndFlush | Double release | Tuân thủ ownership của API group |
| Gửi vô hạn cho client non-writable | Outbound queue tăng, OOM | Watermark, queue cap, drop/coalesce/disconnect |
| Nghĩ isWritable là khóa tuyệt đối | Queue vẫn có thể tăng sau lần check | Xem là tín hiệu admission, vẫn cần quota |
| Dùng setAutoRead(false) để chữa outbound queue | Không giải quyết bytes đã chờ ghi | Xử lý slow consumer ở outbound |
| Dùng một broadcast mutable cho nhiều thread | Race và thứ tự không xác định | Immutable message và sequencer nếu cần |
| Xóa room khỏi map khi rỗng không đồng bộ | Race với thread join | Serialize membership update/compute |
| Shutdown EventLoop trước khi đóng client | Channel/task có thể không cleanup đúng | Dừng accept, đóng clients, rồi shutdown groups |
| Nghĩ ChannelGroup.close hủy worker task | Task ngoài Netty vẫn chạy | Cancellation và cleanup riêng |
| Ghi log toàn bộ payload khi write fail | Lộ dữ liệu nhạy cảm | Log metadata/correlation ID |

## 20. Bài tập vận dụng

**Tình huống:** một chat server có 5.000 TCP client. Mỗi client thuộc một room; một số client đọc chậm. Người dùng A gửi message vào room engineering, server phải phát tới mọi thành viên room trừ A.

1. **Dùng cấu trúc nào để giữ danh sách client?** Một ChannelGroup cho toàn bộ child channels và một ChannelGroup cho mỗi room cần broadcast.
2. **Khi nào thêm channel vào allClients?** Khi child channel active; nếu cần group authenticated thì chỉ thêm sau khi auth thành công.
3. **Làm sao loại trừ A?** Dùng ChannelMatchers.isNot(channelA) khi ghi vào room group.
4. **Nếu channel B disconnect trong lúc broadcast?** Write của B có thể thất bại; group future tổng hợp kết quả, các client khác vẫn có thể nhận.
5. **Nếu B không writable?** Áp dụng policy slow-client: bỏ/coalesce message, queue giới hạn hoặc disconnect khi vượt quota.
6. **ChannelGroupFuture.isSuccess() có chứng minh B đã xử lý message không?** Không. Nó phản ánh kết quả thao tác ghi của Netty; cần ACK tầng ứng dụng nếu phải biết xử lý.
7. **Nếu broadcast một ByteBuf tới 100 client, ai quản lý reference?** ChannelGroup.writeAndFlush() có hợp đồng fan-out/refcount riêng; không tự retain/release lặp lại theo từng client. Nếu tự lặp, tạo retained view riêng cho mỗi write.
8. **Khi A rời room, cập nhật gì?** Remove channel khỏi room group và cập nhật metadata per-channel.
9. **Khi server shutdown, đóng gì trước?** Listening channel trước để ngừng accept, sau đó child channels trong group, rồi EventLoopGroups.
10. **Nếu cần mọi client thấy cùng thứ tự event?** Dùng broadcast sequencer/sequence number; thread-safe ChannelGroup không đảm bảo thứ tự toàn cục giữa nhiều producer.

### Checklist triển khai

- [ ] Dùng ChannelGroup hoặc registry concurrent phù hợp với mục tiêu quản lý.
- [ ] Chỉ thêm child client channels, không nhầm listening ServerChannel.
- [ ] Cập nhật membership khi active/inactive và cleanup room khi disconnect.
- [ ] Tách group theo tenant/room/topic và kiểm tra quyền join/publish.
- [ ] Dùng ChannelMatchers để loại trừ sender hoặc lọc recipients.
- [ ] Theo dõi ChannelGroupFuture, xử lý partial failure không blocking.
- [ ] Hiểu write success khác với application ACK.
- [ ] Dùng message immutable; tuân thủ reference counting khi broadcast ByteBuf.
- [ ] Cấu hình write buffer watermarks và policy slow-client rõ ràng.
- [ ] Không để per-client queue hoặc room registry tăng vô hạn.
- [ ] Serialize broadcast nếu protocol cần thứ tự toàn cục.
- [ ] Shutdown theo thứ tự: stop accept, close/drain clients, shutdown EventLoopGroups.
- [ ] Test broadcast, exclude sender, membership lifecycle, write failure và slow consumer.

**Ghi nhớ:** ChannelGroup giúp server quản lý tập hợp connection và phát message tới nhiều client bằng một API. Hãy cập nhật membership theo vòng đời child channel, tách group theo phạm vi bảo mật, kiểm tra kết quả qua ChannelGroupFuture, hiểu ownership khi broadcast ByteBuf và áp dụng backpressure cho client chậm. Broadcast chỉ hoàn thành thao tác ghi ở transport; nếu cần bảo đảm client đã xử lý, protocol phải có ACK, correlation ID và chính sách retry riêng.
