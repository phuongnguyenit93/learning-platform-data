# Tài nguyên dùng chung và tài nguyên theo instance

Một ứng dụng Netty thường phục vụ nhiều kết nối, nhiều cổng lắng nghe hoặc nhiều client logic trong cùng một tiến trình. Nếu mỗi client tự tạo thread pool, ứng dụng có thể tăng số luồng rất nhanh. Nếu tất cả cùng dùng một pool nhưng bất kỳ client nào cũng được phép đóng pool đó, việc dừng một client có thể làm mất kết nối của mọi client còn lại.

Vì vậy, thiết kế vòng đời cần trả lời riêng hai câu hỏi: **tài nguyên có được dùng chung không** và **thành phần nào có quyền kết thúc tài nguyên đó**. Hai câu hỏi liên quan nhưng không đồng nhất. Một `EventLoopGroup` có thể được nhiều instance sử dụng, trong khi chỉ thành phần khởi động ứng dụng sở hữu quyền shutdown.

Trong bài này, **instance** là một đối tượng hoặc đơn vị nghiệp vụ có vòng đời độc lập, chẳng hạn một client kết nối tới dịch vụ ngoài, một server lắng nghe trên một cổng, hoặc một kết nối đang hoạt động. Khi đọc thiết kế, cần nói rõ đang dùng nghĩa nào; một server instance có thể sở hữu hàng nghìn connection instance.

## 1. Mô hình sở hữu trước khi chọn cách chia sẻ

Với mỗi tài nguyên, hãy xác định bốn điều:

1. **Phạm vi sử dụng:** một thao tác, một channel, một client/server instance hay toàn ứng dụng.
2. **Chủ sở hữu vòng đời:** ai tạo và bảo đảm cleanup sau cùng.
3. **Người mượn:** ai được dùng nhưng không được tự shutdown hoặc giải phóng quyền sở hữu của người khác.
4. **Điều kiện kết thúc:** tài nguyên phụ thuộc nào phải ngừng sử dụng trước khi tài nguyên này được đóng.

Ví dụ, ứng dụng tạo một `EventLoopGroup`, rồi truyền nó cho hai client A và B. A và B mượn group, nhưng sở hữu các channel do chúng tạo. Dừng A nghĩa là chặn các yêu cầu mới của A, hủy reconnect của A và đóng channel của A. Group vẫn phải hoạt động để phục vụ B.

```mermaid
flowchart TD
    APP[Application runtime: sở hữu vòng đời] --> ELG[EventLoopGroup dùng chung]
    APP --> A[Client instance A]
    APP --> B[Client instance B]
    A --> CA[Channel của A]
    B --> CB[Channel của B]
    CA -. sử dụng .-> ELG
    CB -. sử dụng .-> ELG
    CA --> PA[Pipeline và trạng thái kết nối A]
    CB --> PB[Pipeline và trạng thái kết nối B]
```

Mũi tên sử dụng không tự động trao quyền đóng. API và tên biến nên thể hiện điều này, ví dụ `borrowedEventLoops`, `ownedChannels` hoặc một lớp `SharedTransport` do application runtime quản lý.

### Chia sẻ, an toàn luồng và sở hữu là ba thuộc tính khác nhau

- **Có thể dùng chung:** thiết kế cho phép nhiều đối tượng sử dụng cùng một tài nguyên.
- **An toàn luồng:** thao tác đồng thời không gây lỗi trạng thái theo hợp đồng của tài nguyên.
- **Sở hữu:** có trách nhiệm cleanup, hoặc đang giữ một đơn vị reference cần giải phóng.

Một allocator có thể được dùng chung giữa nhiều channel, nhưng điều đó không biến mọi `ByteBuf` do allocator tạo ra thành dữ liệu an toàn cho truy cập đồng thời. Một handler có annotation `@Sharable` vẫn có thể sai nếu tác giả để trạng thái mutable không được bảo vệ trong nó.

## 2. Bản đồ tài nguyên trong một ứng dụng Netty

| Tài nguyên | Phạm vi thường gặp | Trách nhiệm kết thúc |
|---|---|---|
| `EventLoopGroup` | Một runtime hoặc nhóm dịch vụ có chính sách vận hành chung | Chủ sở hữu group gọi `shutdownGracefully()` sau khi các bên mượn đã dừng |
| Boss/acceptor group của TCP server | Có thể phục vụ nhiều listener | Thành phần tạo group; dừng một listener không đồng nghĩa shutdown group |
| `ByteBufAllocator` | Dùng chung rộng rãi nếu cấu hình phù hợp | Quản lý vòng đời allocator theo cách triển khai; từng buffer vẫn có nghĩa vụ release riêng |
| `Bootstrap` / `ServerBootstrap` | Cấu hình khởi tạo cho một loại client/server | Không phải thread pool; channel và group tham chiếu bên trong có vòng đời riêng |
| `Channel` TCP hoặc UDP | Một kết nối, một listener hoặc một socket datagram | Instance sở hữu channel gọi `close()` và theo dõi hoàn tất |
| `ChannelPipeline` và handler có trạng thái | Theo channel | Channel/pipeline quản lý việc gắn, gỡ handler; tài nguyên ngoài của handler cần cleanup rõ ràng |
| `ChannelGroup` | Tập channel thuộc một server/client instance | Instance đóng các channel trong tập; group không thay thế ownership của event loop |
| `SslContext` | Thường dùng chung giữa các channel có cùng chính sách TLS | Thành phần tạo context, theo quy tắc của TLS provider |
| `SslHandler` và `SSLEngine` | Một kết nối TLS | Theo kết nối; không chia sẻ một handler/engine cho nhiều channel |
| Executor xử lý nghiệp vụ | Theo ứng dụng hoặc một miền cần cách ly | Chủ sở hữu executor dừng sau khi các tác vụ phụ thuộc đã kết thúc |
| Reconnect timer, heartbeat và request đang chờ | Theo instance hoặc channel | Instance/channel phải hủy, hoàn tất hoặc thất bại hóa khi dừng |

Đây là các lựa chọn thông thường, không phải luật rằng mọi group hay executor đều phải là singleton. Phạm vi chia sẻ cần phù hợp với mức cách ly, loại transport và ngân sách tài nguyên.

## 3. EventLoopGroup: chia sẻ luồng, giữ riêng vòng đời instance

`EventLoopGroup` quản lý các event loop. Một channel đã đăng ký được gắn với một event loop; một event loop có thể phục vụ nhiều channel. Việc mở thêm một kết nối vì vậy không yêu cầu tạo thêm một group.

Tạo một `NioEventLoopGroup` cho từng request hoặc từng connection thường là lựa chọn tốn kém. Group có luồng, hàng đợi tác vụ và các cấu trúc phục vụ transport. Khi số client instance tăng, mô hình này có thể kéo theo nhiều luồng, tăng chuyển ngữ cảnh và làm khó việc giới hạn tổng tài nguyên.

### Khi nên chia sẻ group

Chia sẻ hợp lý khi các instance:

- Dùng loại channel tương thích với group, ví dụ `NioSocketChannel` với `NioEventLoopGroup`.
- Có yêu cầu về độ trễ và mức tin cậy đủ gần nhau.
- Đều tuân thủ nguyên tắc không chặn event loop.
- Có cơ chế giới hạn công việc riêng để một instance không tạo lượng tác vụ vô hạn.

Không thể thay `NioEventLoopGroup` bằng group của transport khác mà vẫn mặc nhiên giữ nguyên channel class. Ví dụ, cấu hình native epoll cần bộ channel và group tương thích, đồng thời môi trường phải hỗ trợ transport đó.

### Khi nên tách group

Tách group có thể cần thiết khi một nhóm kết nối cần cách ly về độ trễ, có đặc tính tải rất khác, cần transport khác, hoặc cần được shutdown độc lập. Tuy nhiên, group riêng chỉ tách một phần tài nguyên. Hai group vẫn có thể dùng chung CPU, direct memory, executor nghiệp vụ hoặc kết nối cơ sở dữ liệu.

Dù chia sẻ hay tách, không thực hiện thao tác chặn như truy vấn JDBC đồng bộ, đọc file lớn, `Thread.sleep()` hay chờ `Future.get()` trên event loop. Khi một event loop bị chặn, nhiều channel gắn với nó có thể cùng bị trì hoãn.

### Server có nhiều lớp ownership

Một TCP server thường có:

- Listener channel để nhận kết nối mới.
- Các accepted channel để trao đổi dữ liệu với client.
- Boss group phục vụ accept và worker group phục vụ I/O của accepted channel.

Đóng listener chỉ ngừng nhận kết nối mới; các accepted channel đang tồn tại có vòng đời riêng. Nếu server instance cần dừng hoàn toàn, phải quản lý cả hai loại channel. Nếu boss/worker group được nhiều server dùng chung, chúng chỉ được shutdown khi tất cả server mượn chúng đã dừng.

Với UDP, một datagram channel không đại diện cho một TCP connection. Nếu nhiều bên sử dụng cùng một UDP socket, đóng channel đó ảnh hưởng đến toàn bộ bên dùng socket. Bảng ánh xạ peer hoặc phiên logic theo địa chỉ từ xa cần có vòng đời riêng và giới hạn kích thước.

## 4. Bootstrap là cấu hình; clone không tạo tài nguyên độc lập

`Bootstrap` và `ServerBootstrap` mô tả cách tạo channel: loại channel, group, option, handler, địa chỉ và các thuộc tính ban đầu. Chúng không phải chính connection, cũng không phải chủ sở hữu mặc định của mọi tài nguyên được truyền vào.

`Bootstrap.clone()` có thể giúp tạo cấu hình riêng từ một cấu hình mẫu. Tuy nhiên, clone không tạo event loop group mới và không sao chép sâu mọi đối tượng handler hay tài nguyên được tham chiếu. Hai bootstrap có thể khác địa chỉ đích nhưng vẫn dùng cùng group, allocator và một số đối tượng cấu hình.

Quy tắc thực tế:

- Hoàn tất cấu hình trước khi đưa bootstrap vào sử dụng đồng thời.
- Tránh sửa một bootstrap dùng chung để thay đích, thay handler hoặc thay option trong lúc các luồng khác đang kết nối.
- Dùng bootstrap riêng hoặc clone cấu hình khi từng instance cần thay đổi cấu hình độc lập.
- Tạo handler có trạng thái mới cho từng channel trong `ChannelInitializer`.
- Khi đóng một channel được tạo từ bootstrap, không suy ra rằng group trong bootstrap cũng cần đóng.

Với `ServerBootstrap`, phân biệt option/handler của listener với `childOption`/`childHandler` của accepted channel. Ownership cũng phải phản ánh sự phân biệt đó.

## 5. Handler dùng chung và trạng thái theo kết nối

Pipeline tồn tại theo channel. Một đối tượng handler chỉ được gắn vào nhiều pipeline khi nó đáp ứng hợp đồng chia sẻ của Netty; thông thường handler đó được khai báo `@ChannelHandler.Sharable`.

Annotation thể hiện cam kết của tác giả. Nó không khóa dữ liệu, không biến field mutable thành an toàn luồng và không bảo đảm thứ tự toàn cục giữa nhiều channel.

### Handler có trạng thái nên được tạo theo channel

```java
final class SessionHandler extends ChannelInboundHandlerAdapter {
    private boolean authenticated;
    private String userId;

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        authenticated = false;
        userId = null;
        super.channelInactive(ctx);
    }
}

// Một đối tượng mới cho mỗi channel.
ChannelInitializer<SocketChannel> initializer =
        new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new SessionHandler());
    }
};
```

Các field ở đây thuộc một phiên kết nối. Nếu vô tình dùng một `SessionHandler` chung, việc đăng nhập hoặc mất kết nối của một channel có thể ảnh hưởng đến trạng thái channel khác.

Nhiều codec còn giữ dữ liệu giữa các lần đọc, ví dụ decoder ghép một frame từ nhiều lần nhận TCP. Không chia sẻ một decoder có trạng thái tích lũy giữa nhiều channel. Hãy tạo decoder mới trong initializer trừ khi API của decoder cụ thể cho phép chia sẻ.

### Handler dùng chung cần giới hạn trạng thái

Một handler ghi metric có thể được chia sẻ nếu cấu hình của nó immutable và bộ đếm dùng cơ chế an toàn luồng. Trạng thái riêng của channel có thể đặt trong handler riêng hoặc `Attribute` của channel.

Dùng cùng một `AttributeKey` không làm giá trị của các channel trở thành một biến toàn cục. Tuy nhiên, nếu gán cùng một đối tượng mutable làm giá trị cho nhiều channel, đối tượng đó vẫn bị chia sẻ và cần cơ chế đồng bộ phù hợp.

Tương tự, không giữ một `ChannelHandlerContext` duy nhất trong field của handler dùng chung để đại diện cho “kết nối hiện tại”. Handler có thể được gọi cho nhiều context thuộc nhiều channel khác nhau.

## 6. Allocator dùng chung; ByteBuf có quyền sở hữu cụ thể

Một allocator như `PooledByteBufAllocator.DEFAULT` có thể phục vụ nhiều channel. Việc dùng chung allocator giúp tái sử dụng cơ chế cấp phát, nhưng không có nghĩa mọi buffer đều có chung một chủ sở hữu hoặc được giữ mãi đến khi ứng dụng tắt.

Với buffer có reference counting, mỗi đường đi cần xác định:

- Ai đang giữ reference hợp lệ.
- Khi nào ownership được chuyển sang pipeline hoặc một thành phần khác.
- Khi nào cần `retain()` vì tạo thêm một bên giữ dữ liệu.
- Nhánh thành công, thất bại và hủy tác vụ nào thực hiện `release()` tương ứng.

Ví dụ, `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release message sau khi `channelRead0()` kết thúc. Đọc đồng bộ bên trong callback không cần tự release thêm. Nếu muốn giữ buffer để xử lý sau callback, phải thiết kế thêm ownership cho công việc bất đồng bộ, bao gồm cả trường hợp executor từ chối hoặc tác vụ bị hủy.

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Chỉ dùng trong callback; handler sẽ auto-release msg khi callback kết thúc.
    int size = msg.readableBytes();
    recordMessageSize(size);
}
```

Khi chuyển một buffer outbound bằng `writeAndFlush()`, hãy coi việc ghi là một lần chuyển ownership theo hợp đồng pipeline. Không gọi `release()` thêm trên cùng reference chỉ vì future ghi đã hoàn tất. Nếu cần giữ dữ liệu cho retry hoặc logging bất đồng bộ, bên giữ thêm phải có reference và chính sách giải phóng riêng.

`retain()` tăng reference count; nó không khóa vùng nhớ và không bảo vệ `readerIndex`, `writerIndex` hoặc nội dung trước truy cập đồng thời. `slice()` và `duplicate()` cũng có thể chia sẻ vùng nhớ với buffer gốc. Các biến thể `retainedSlice()`/`retainedDuplicate()` giữ thêm reference nhưng vẫn không tạo một bản sao dữ liệu độc lập.

Không lưu một `ByteBuf` vào cache cấp ứng dụng chỉ vì allocator là tài nguyên cấp ứng dụng. Buffer có vòng đời riêng, còn cache phải có quy tắc eviction và release rõ ràng.

Sau khi đóng channel, direct memory do pool quản lý có thể vẫn được giữ để tái sử dụng. Số bộ nhớ của tiến trình chưa giảm ngay không đủ để kết luận rò rỉ. Cần kết hợp leak detector, số buffer còn giữ, tải thực tế và xu hướng sử dụng bộ nhớ qua nhiều chu kỳ hoạt động.

## 7. TLS, executor và các tài nguyên phụ thuộc

### TLS

Các channel có cùng chính sách TLS thường có thể dùng chung một `SslContext`. Mỗi kết nối cần `SslHandler` riêng và trạng thái `SSLEngine` riêng.

```java
// sslContext được chuẩn bị và quản lý ở phạm vi phù hợp.
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(
        sslContext.newHandler(ch.alloc(), remoteHost, remotePort));
    ch.pipeline().addLast(new ApplicationHandler());
}
```

Cùng chia sẻ context chỉ hợp lý khi cấu hình chứng chỉ, trust, giao thức và các chính sách liên quan phù hợp. Các tenant có yêu cầu bảo mật khác nhau có thể cần context riêng. Việc kiểm tra danh tính hostname cho TLS client cần được cấu hình đúng; truyền host/port cho `newHandler()` không tự thay thế toàn bộ chính sách xác minh danh tính.

Một số triển khai OpenSSL có tài nguyên native và cơ chế reference counting. Chủ sở hữu cần tuân thủ API giải phóng của triển khai đang dùng. Không release phần ownership của context dùng chung khi những thành phần phụ thuộc vẫn cần tạo hoặc sử dụng kết nối theo vòng đời đã thiết kế.

### Executor nghiệp vụ

Đưa công việc nặng ra ngoài event loop có thể bảo vệ luồng I/O, nhưng executor đó cũng là tài nguyên cần quản lý. Nếu các instance dùng chung executor:

- Dừng một instance không được shutdown executor chung.
- Hàng đợi cần có giới hạn và chính sách khi quá tải.
- Tác vụ của instance đã dừng phải được hủy hoặc có kiểm tra trạng thái trước khi tạo tác động mới.
- Tác vụ giữ buffer hoặc tài nguyên ngoài phải có đường cleanup khi bị từ chối, thất bại và hủy.

Nếu tác vụ hoàn thành ngoài event loop và cần cập nhật trạng thái chỉ được truy cập trên event loop, hãy đưa cập nhật về executor của channel, đồng thời xử lý trường hợp channel/runtime đã đóng hoặc không còn nhận tác vụ.

### Timer và reconnect

Timer có thể dùng hạ tầng scheduler chung, nhưng `ScheduledFuture` của mỗi heartbeat hoặc reconnect vẫn thuộc instance đã tạo nó. Một instance bị dừng cần hủy lịch của mình và vô hiệu hóa việc lên lịch tiếp.

Chỉ gọi `cancel()` là chưa đủ nếu callback đã bắt đầu chạy. Callback phải kiểm tra trạng thái dừng trước khi tạo kết nối mới hoặc đặt lịch tiếp. Những thao tác như kiểm tra trạng thái, tạo kết nối và ghi nhận channel cần được phối hợp để không lọt một kết nối ngoài danh sách cleanup.

## 8. Ví dụ: hai client mượn cùng transport

Ví dụ dưới đây dùng Netty 4.1 và Java. Mỗi client instance sở hữu các channel do chính nó mở. `SharedTransport` sở hữu event loop group. Allocator mặc định được tham chiếu như tài nguyên dùng chung, không được coi là allocator riêng cần đóng theo client.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.GlobalEventExecutor;
import java.util.concurrent.TimeUnit;

final class SharedTransport {
    final NioEventLoopGroup eventLoops = new NioEventLoopGroup();

    // Chỉ application owner gọi sau khi các client đã dừng.
    Future<?> shutdown() {
        return eventLoops.shutdownGracefully(2, 15, TimeUnit.SECONDS);
    }
}

final class ClientInstance {
    private final Bootstrap bootstrap;
    private final ChannelGroup ownedChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE, true);

    private boolean stopping;
    private ChannelGroupFuture closeFuture;

    ClientInstance(SharedTransport transport) {
        bootstrap = new Bootstrap()
            .group(transport.eventLoops)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.ALLOCATOR,
                    PooledByteBufAllocator.DEFAULT)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(
                        new LengthFieldBasedFrameDecoder(
                            1024 * 1024, 0, 4, 0, 4));
                    ch.pipeline().addLast(new LengthFieldPrepender(4));
                    ch.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx,
                                    ByteBuf msg) {
                                System.out.println(
                                    "Received " + msg.readableBytes()
                                    + " bytes on " + ctx.channel().id());
                            }
                        });
                }
            });
    }

    synchronized ChannelFuture connect(String host, int port) {
        if (stopping) {
            throw new IllegalStateException("Client is stopping");
        }

        ChannelFuture attempt = bootstrap.connect(host, port);
        // Ghi nhận cả channel đang connect, không đợi connect thành công.
        ownedChannels.add(attempt.channel());
        return attempt;
    }

    synchronized ChannelGroupFuture close() {
        if (closeFuture != null) {
            return closeFuture;
        }

        stopping = true;
        closeFuture = ownedChannels.close();
        return closeFuture;
    }
}
```

Những điểm quyết định trong ví dụ:

- Mỗi `ClientInstance` có bootstrap và tập channel riêng, còn group được truyền từ ngoài vào.
- Decoder, encoder và inbound handler được tạo mới cho từng channel.
- `connect()` và `close()` dùng cùng khóa để `close()` không bỏ lọt khoảng giữa việc tạo channel và ghi nhận channel.
- Channel được ghi nhận ngay cả khi đang kết nối; chỉ theo dõi kết nối thành công có thể bỏ sót lần connect đang chờ.
- `DefaultChannelGroup` được tạo với `stayClosed = true`, nên channel được thêm sau khi group đã đóng cũng bị đóng. Đây là lớp bảo vệ bổ sung, không thay thế việc điều phối trạng thái.
- `close()` trả lại cùng future cho các lần gọi sau và không shutdown group dùng chung.
- `GlobalEventExecutor.INSTANCE` được mượn để phục vụ cơ chế của `ChannelGroup`; client không tự shutdown executor dùng chung này.

Ở luồng quản lý độc lập với event loop, trình tự cleanup có thể là:

```java
SharedTransport transport = new SharedTransport();
ClientInstance clientA = new ClientInstance(transport);
ClientInstance clientB = new ClientInstance(transport);

try {
    clientA.connect("127.0.0.1", 9001).sync();
    clientB.connect("127.0.0.1", 9002).sync();
    // Chạy ứng dụng; hai client sử dụng chung transport.
} finally {
    ChannelGroupFuture closingA = clientA.close();
    ChannelGroupFuture closingB = clientB.close();
    try {
        closingA.sync();
        closingB.sync();
    } finally {
        transport.shutdown().sync();
    }
}
```

Đoạn gọi `sync()` này chỉ minh họa một luồng điều phối có thể chờ. Trong callback của Netty, hãy phối hợp bằng listener hoặc future bất đồng bộ; không chờ chính event loop thực hiện tác vụ mà callback đang giữ luồng của nó.

Ví dụ tập trung vào ownership channel và event loop. Một client thực tế còn phải theo dõi request promise, tác vụ nghiệp vụ, deadline và reconnect. Future đóng channel không tự chứng minh các công việc đó đã kết thúc. API `stop()` cấp ứng dụng cần chỉ báo hoàn tất sau khi toàn bộ điều kiện dừng đã được đáp ứng.

## 9. Trình tự dừng theo quan hệ phụ thuộc

Tài nguyên cấp dưới phải ngừng tạo việc mới trước khi hạ tầng dùng chung được tắt. Một quy trình thường phù hợp là:

1. **Đổi trạng thái sang dừng:** từ chối yêu cầu mới và vô hiệu hóa reconnect/heartbeat tạo thêm công việc.
2. **Ngừng nhận đầu vào mới:** với server, đóng listener; với client, chặn connect và gửi request mới theo chính sách đã chọn.
3. **Xử lý công việc đang chạy:** cho phép hoàn tất trong thời hạn hoặc chủ động thất bại hóa request; không để promise chờ vô hạn.
4. **Đóng channel thuộc instance:** gồm kết nối đã hoạt động, kết nối đang tạo và accepted channel liên quan.
5. **Hoàn tất cleanup của instance:** hủy lịch, xử lý tác vụ còn lại, release reference còn giữ và tài nguyên riêng.
6. **Dừng hạ tầng dùng chung:** sau khi mọi bên mượn đã dừng, chủ sở hữu shutdown group/executor và chờ termination theo chính sách.

Nếu muốn drain kết nối trước khi đóng, cần giao thức hoặc điều kiện ứng dụng cụ thể. `shutdownGracefully()` của event loop group không tự biết request nghiệp vụ nào đã hoàn thành, và không thay thế việc quản lý các channel đang hoạt động.

Thứ tự giữa executor nghiệp vụ và event loop còn phụ thuộc chiều callback. Nếu một tác vụ nghiệp vụ vẫn cần đưa kết quả về event loop, hãy hoàn tất hoặc hủy nó trước khi làm event loop không còn nhận tác vụ. Nếu một listener cleanup cần dùng executor khác, executor đó cũng phải tồn tại đủ lâu. Có thể vẽ đồ thị phụ thuộc để xác định thứ tự thay vì chỉ shutdown các field theo thứ tự khai báo.

### Khởi tạo thất bại một phần

Ownership phải đúng cả khi ứng dụng chưa khởi động xong. Ví dụ, bind server A thành công nhưng bind server B thất bại:

- Nếu cả hai thuộc cùng một quá trình khởi động toàn ứng dụng, application owner có thể cần đóng A và shutdown group do nó đã tạo.
- Nếu B là một instance được thêm vào runtime đã hoạt động, B chỉ cleanup tài nguyên của B; A và group chung phải tiếp tục phục vụ.

Đừng đặt `group.shutdownGracefully()` trong mọi nhánh lỗi của một client chỉ vì nhánh đó nhìn thấy biến `group`. Nhìn thấy tài nguyên không đồng nghĩa sở hữu tài nguyên.

## 10. Backpressure cần xét cả phạm vi riêng và tổng

Các channel dùng chung event loop không dùng chung một outbound queue duy nhất. Mỗi channel có tình trạng ghi và mức tích lũy riêng. Tuy nhiên, tổng số channel, số buffer chờ ghi và số task vẫn cạnh tranh bộ nhớ, CPU và thời gian event loop.

`WriteBufferWaterMark` cùng `isWritable()` cung cấp tín hiệu cho phía sản xuất dữ liệu. Vượt high watermark không tự biến `write()` thành thao tác bị từ chối hoặc thành một giới hạn cứng về bộ nhớ. Ứng dụng phải dừng/giảm sản xuất hoặc áp dụng chính sách giới hạn phù hợp.

Ví dụ, nếu mỗi client có thể giữ hàng nghìn message chờ ghi, tăng số client gấp nhiều lần sẽ tăng tổng nhu cầu bộ nhớ dù mỗi client vẫn nằm trong “giới hạn riêng”. Vì vậy cần kiểm soát cả:

- Số kết nối và lượng dữ liệu đang chờ theo instance.
- Số request đang xử lý và hàng đợi nghiệp vụ theo tenant hoặc client.
- Tổng direct memory, tổng task chờ và khả năng phục vụ của transport chung.

Dùng group riêng cho từng instance không tự giải quyết outbound queue vô hạn hoặc buffer bị giữ quá lâu. Cơ chế chia sẻ phải đi cùng ngân sách và phản ứng khi quá tải.

## 11. Kiểm chứng ownership và quan sát vận hành

Một thiết kế vòng đời tốt cần có các tình huống kiểm chứng cụ thể:

| Tình huống | Kết quả mong đợi |
|---|---|
| Dừng client A khi B vẫn chạy | Channel của A đóng; B vẫn kết nối, đọc và ghi được; group chung chưa shutdown |
| Gọi stop nhiều lần | Không tạo thêm cleanup xung đột; kết quả hoàn tất nhất quán |
| Stop đồng thời với connect | Không còn channel của instance bị bỏ ngoài quản lý |
| Callback reconnect chạy sát lúc stop | Không tạo chu kỳ reconnect mới sau khi instance đã dừng |
| Bind/connect thất bại | Tài nguyên do lần khởi tạo đó tạo ra được cleanup đúng phạm vi |
| Công việc giữ buffer bị từ chối/hủy | Reference thuộc công việc đó được release đúng một lần |
| Dừng toàn ứng dụng | Các instance kết thúc, sau đó group và executor do ứng dụng sở hữu terminate |

`EmbeddedChannel` hữu ích để kiểm chứng pipeline, codec và đường release của handler. Khi kết thúc kiểm thử, cần xử lý các message còn trong inbound/outbound queue; `finishAndReleaseAll()` là công cụ phù hợp trong nhiều kiểm thử như vậy. Tuy nhiên, `EmbeddedChannel` không chứng minh group dùng chung của một ứng dụng thật đã terminate hoặc rằng kết nối TCP thật không bị bỏ sót. Các kết luận về runtime cần tình huống tích hợp tương ứng.

Metric cũng nên phân biệt phạm vi:

- **Theo instance:** trạng thái vòng đời, số channel, số connect đang chờ, số request đang xử lý, số reconnect đã lên lịch, byte chờ gửi nếu ứng dụng có thống kê tương ứng.
- **Theo runtime:** số group và luồng, độ trễ tác vụ trên event loop, lượng bộ nhớ allocator, mức sử dụng executor chung và thời gian shutdown.

Nếu chỉ nhìn metric toàn cục, khó biết instance nào đang giữ tài nguyên. Nếu chỉ nhìn từng instance, có thể bỏ qua quá tải tổng trên hạ tầng chung.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi request tạo `EventLoopGroup` | Tăng số luồng và chi phí khởi tạo/cleanup | Tạo group ở phạm vi runtime phù hợp và truyền vào bên sử dụng |
| Client đóng group được truyền từ ngoài | Các client khác mất hạ tầng I/O | Quy định rõ tài nguyên mượn; client chỉ đóng phần nó sở hữu |
| Một handler mutable phục vụ nhiều kết nối | Lẫn session, race và dữ liệu sai | Handler theo channel hoặc thiết kế trạng thái chia sẻ an toàn |
| Clone bootstrap rồi coi group là tài nguyên riêng | Shutdown nhầm group đang phục vụ nơi khác | Xem clone là clone cấu hình, rà lại các reference được giữ chung |
| Chỉ đóng listener TCP | Accepted channel vẫn sống | Quản lý và đóng cả tập kết nối theo chính sách dừng |
| Chỉ quản lý channel sau khi connect thành công | Bỏ lọt connect đang chờ khi stop | Ghi nhận channel/attempt ngay từ lúc khởi tạo và phối hợp race |
| Hủy timer nhưng không kiểm tra trạng thái callback | Reconnect tái xuất hiện sau stop | Callback kiểm tra trạng thái và thao tác tạo việc mới được điều phối |
| `retain()` rồi coi buffer là an toàn luồng | Lỗi index, dữ liệu hoặc race | Tách ownership khỏi đồng bộ; copy hoặc giới hạn quyền truy cập khi cần |
| Shutdown event loop trước công việc phụ thuộc | Callback bị từ chối, promise hoặc cleanup không hoàn tất | Dừng theo đồ thị phụ thuộc và theo dõi future hoàn tất |
| Chờ `sync()` trong callback event loop | Chặn I/O hoặc gây deadlock | Dùng listener/future bất đồng bộ trong luồng I/O |

## Tự kiểm tra

1. Một client nhận `EventLoopGroup` qua constructor. Điều gì trong hợp đồng API cho biết nó được mượn hay sở hữu group? Khi client dừng, những tài nguyên nào được phép đóng?
2. Hai bootstrap được clone từ cùng một mẫu. Vì sao chưa thể kết luận chúng có vòng đời hạ tầng độc lập?
3. Một handler có `@Sharable` nhưng giữ `currentUserId` trong field. Những channel nào có thể đọc hoặc ghi field đó, và việc đánh dấu annotation có giải quyết được vấn đề không?
4. Một `ByteBuf` có reference count lớn hơn một. Vì sao vẫn chưa đủ bằng chứng rằng hai luồng có thể sửa nó đồng thời?
5. Đóng listener, đóng accepted channel và shutdown worker group khác nhau thế nào trong một runtime phục vụ nhiều server?
6. Nếu `stop()` đã đóng hết channel hiện biết nhưng reconnect callback vừa được kích hoạt, cần cơ chế nào để chứng minh instance không tạo thêm kết nối?
7. Khi dừng A, làm thế nào kiểm chứng B vẫn hoạt động để phát hiện lỗi ownership mà việc chỉ kiểm tra “A đã đóng” không phát hiện được?

Một ranh giới ownership rõ ràng cho phép ứng dụng tái sử dụng hạ tầng Netty hiệu quả mà vẫn dừng từng instance độc lập. Mỗi tài nguyên cần có chủ sở hữu được chỉ định, mỗi reference cần có đường giải phóng, và mỗi future hoàn tất cần mang một ý nghĩa vòng đời cụ thể.