# Phân biệt ServerChannel với Channel của kết nối được chấp nhận

## 1. Một cổng TCP, nhiều kết nối: có bao nhiêu Channel?

Giả sử ứng dụng Netty mở TCP server tại **127.0.0.1:9000**. Ba client kết nối thành công từ ba cổng nguồn khác nhau. Server có **một Channel lắng nghe** cùng **ba Channel kết nối đã được chấp nhận**:

~~~text
Client A :50101 --------------------+
                                    |
Client B :50102 --------------------+----> TCP server :9000
                                    |          |
Client C :50103 --------------------+          |
                                               v
                                [ServerChannel: socket lắng nghe]
                                     /       |       \
                                    v        v        v
                              [Child A] [Child B] [Child C]
                                socket    socket    socket
                              dữ liệu A dữ liệu B dữ liệu C
~~~

**ServerChannel** đại diện cho **đầu mối tiếp nhận kết nối**. Sau khi một TCP connection được **accept**, Netty tạo một **Channel riêng của kết nối được chấp nhận** (thường gọi là *accepted Channel* hoặc *child Channel*) để đọc/ghi dữ liệu với client đó.

Đây là hai vai trò khác nhau, dù chúng đều triển khai interface **io.netty.channel.Channel**:

- ServerChannel nhận **sự kiện chấp nhận kết nối mới** (*accept*), gắn với **địa chỉ/cổng lắng nghe**.
- Child Channel nhận **các byte TCP của một kết nối cụ thể**, có địa chỉ local và remote, pipeline và vòng đời riêng.

Vì vậy, “server chỉ có một port 9000” **không có nghĩa server chỉ có một Channel**. Mỗi TCP client được accept sẽ có socket/Channel riêng mặc dù nhiều child Channel cùng sử dụng **local port 9000**.

Bài học thuộc chương **Channel và vòng đời** trong module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu của module là xây dựng client/server bất đồng bộ, nắm **EventLoop, Channel, ChannelPipeline, codec, TCP/UDP**, và vận hành đúng **ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel** mà không chặn EventLoop.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra chính xác **ServerChannel, accepted child Channel và Channel phía client** trong một phiên TCP.
2. Giải thích quy trình **bind → accept → đăng ký child vào worker EventLoop → nhận dữ liệu → close**.
3. Phân biệt **handler / childHandler**, **option / childOption** và **parent pipeline / child pipeline** của **ServerBootstrap**.
4. Diễn giải các sự kiện **channelRegistered, channelActive, channelRead, channelInactive, channelUnregistered** cho từng loại Channel.
5. Viết TCP server Netty có log vòng đời, kiểm thử được logic child pipeline và xác minh accept bằng một integration test.
6. Xử lý đóng kết nối, timeout, TLS, backpressure và quyền sở hữu ByteBuf đúng theo Channel tương ứng.

## 2. Phân loại Channel trong Netty

### 2.1. ServerChannel là gì?

Trong Netty, **io.netty.channel.ServerChannel** là interface đánh dấu một Channel có vai trò **lắng nghe/chấp nhận kết nối**. Ví dụ thường gặp:

- **NioServerSocketChannel**: TCP listening Channel dùng Java NIO.
- **EpollServerSocketChannel**: TCP listening Channel dùng native epoll trên Linux khi runtime hỗ trợ.
- **KQueueServerSocketChannel**: TCP listening Channel dùng native kqueue trên nền tảng hỗ trợ.
- **LocalServerChannel**: listening Channel cho local transport nội bộ JVM.

Không phải mọi Channel nằm ở phía server đều là **ServerChannel**. Khi đã accept một socket TCP, Netty sử dụng **SocketChannel** tương ứng với kết nối đó; nó **không trở thành ServerChannel** chỉ vì nó nằm trong tiến trình server.

### 2.2. Accepted child Channel là gì?

Sau khi accept, mỗi TCP connection có Channel riêng, chẳng hạn:

- **NioSocketChannel** khi dùng **NioServerSocketChannel**.
- **EpollSocketChannel** khi dùng **EpollServerSocketChannel**.
- **KQueueSocketChannel** khi dùng **KQueueServerSocketChannel**.

Accepted Channel có các thuộc tính quan trọng:

- **localAddress()**: địa chỉ/cổng của đầu server trên kết nối, thường là **127.0.0.1:9000** trong ví dụ.
- **remoteAddress()**: địa chỉ/cổng phía client, ví dụ **127.0.0.1:50101**.
- **pipeline()**: chuỗi handler dành cho **riêng Channel đó**, nơi đọc/ghi payload, decode, validate và thực hiện giao thức.
- **eventLoop()**: EventLoop mà Channel đã được đăng ký để xử lý sự kiện I/O.
- **closeFuture()**: future được hoàn tất khi **chính Channel đó** đóng.
- **parent()**: đối với Channel được accept bởi Netty ServerChannel, thông thường trỏ tới **ServerChannel cha**.

Một SocketChannel do **client** chủ động tạo với **Bootstrap.connect(...)** cũng là một Channel kết nối TCP, nhưng không có ServerChannel cha trong tiến trình client; **parent()** thường bằng **null**.

### 2.3. So sánh trực tiếp

| Thuộc tính | Parent ServerChannel | Accepted child Channel | Client Channel |
| --- | --- | --- | --- |
| Ví dụ NIO | **NioServerSocketChannel** | **NioSocketChannel** | **NioSocketChannel** |
| Tạo bằng | **ServerBootstrap.bind(...)** | Netty tạo khi **accept** | **Bootstrap.connect(...)** |
| Nhiệm vụ | Lắng nghe cổng, tiếp nhận socket mới | Đọc/ghi dữ liệu một TCP connection | Đọc/ghi dữ liệu đầu client |
| Có triển khai ServerChannel? | **Có** | **Không** | **Không** |
| Địa chỉ local | Địa chỉ/cổng được bind | Địa chỉ/cổng server của kết nối | Địa chỉ/cổng cục bộ của client |
| Địa chỉ remote | Thường **null** với listening Channel | Địa chỉ/cổng client | Địa chỉ/cổng server |
| parent() | Thường **null** | ServerChannel đã accept nó | Thường **null** |
| Pipeline | Sự kiện lifecycle/accept | Framing, codec, TLS, business handler | Client codec, TLS, xử lý response |
| EventLoop điển hình | **Boss** | **Worker** | EventLoopGroup phía client |
| Đóng Channel | Ngừng lắng nghe/chấp nhận mới | Đóng một TCP connection | Đóng kết nối ở client |

**Tính chất của transport có thể thay đổi chi tiết địa chỉ, trạng thái active và cách tạo Channel**. Bảng này nói về trường hợp TCP Netty NIO phổ biến, không phải khẳng định mọi Channel của mọi transport đều có các trạng thái giống socket TCP.

## 3. Từ bind đến accept và bàn giao cho worker

Các thành phần trong Netty TCP server thường được ghép như sau:

~~~mermaid
flowchart TD
    B["ServerBootstrap.bind(9000)"] --> P["Parent NioServerSocketChannel"]
    P --> Boss["Boss EventLoop: theo dõi accept readiness"]
    Client["TCP client connect()"] --> Boss
    Boss --> A["Accept: tạo child NioSocketChannel"]
    A --> I["childHandler / ChannelInitializer"]
    I --> W["Đăng ký child vào worker EventLoop"]
    W --> CP["Child ChannelPipeline"]
    CP --> Dec["Frame decoder / String decoder"]
    Dec --> H["Business handler"]
    H --> Enc["Outbound encoder / writeAndFlush"]
~~~

Trong cách cấu hình **ServerBootstrap.group(bossGroup, workerGroup)**, quá trình diễn ra về mặt khái niệm:

1. **Tạo parent Channel:** ServerBootstrap tạo **NioServerSocketChannel** với cấu hình cho listening socket.
2. **Đăng ký và bind:** parent được đăng ký vào một EventLoop của **bossGroup**, rồi bind địa chỉ/cổng. **ChannelFuture** của **bind(...)** báo kết quả thao tác bind.
3. **Nhận sự kiện accept:** boss EventLoop quan sát listening Channel. Khi có kết nối đến, transport accept socket và Netty tạo child **NioSocketChannel**.
4. **Chuẩn bị child:** các thiết lập **childOption**, **childAttr** và **childHandler** được áp dụng theo cơ chế ServerBootstrap.
5. **Đăng ký child:** child được đưa vào một EventLoop của **workerGroup**; từ đó I/O trên child được worker EventLoop xử lý.
6. **Xử lý dữ liệu:** child pipeline nhận sự kiện inbound và outbound. Mỗi kết nối có trạng thái, thời gian sống và các thao tác I/O riêng.
7. **Đóng:** child có thể đóng độc lập với parent; parent có thể đóng để ngừng nhận kết nối mới.

**Một worker EventLoop có thể quản lý nhiều child Channel.** Không cần tạo một thread mới cho mỗi client. Đồng thời, việc nhiều child chia sẻ EventLoop khiến một callback chặn lâu có thể làm chậm các kết nối khác trên cùng loop.

### ServerChannel nhận gì trong sự kiện channelRead?

Điểm thường bị bỏ sót: trong triển khai ServerBootstrap TCP thông dụng, **parent pipeline có thể nhận một đối tượng child Channel mới được accept qua sự kiện channelRead**. Handler nội bộ của ServerBootstrap sẽ lấy child đó, cấu hình và đăng ký với worker group.

Nó **không phải ByteBuf payload** gửi từ client. Byte TCP sẽ xuất hiện trong **child pipeline** sau khi child được đăng ký và bắt đầu đọc. Nếu tự thêm parent inbound handler để quan sát accept, hãy **chuyển tiếp sự kiện** bằng **ctx.fireChannelRead(msg)** hoặc cách tương đương. Nuốt sự kiện mà không chuyển tiếp có thể ngăn Netty xử lý accepted Channel.

## 4. Hai pipeline, hai loại sự kiện

~~~text
  PARENT (listening TCP Channel)
  +---------------------------------------------------------+
  | NioServerSocketChannel.pipeline()                       |
  | Parent logging -> Internal acceptor                     |
  |       |               |                                 |
  |       |               +--> chuyển child sang worker     |
  |       +--> registered, active, accepted child event     |
  +---------------------------------------------------------+
                                  |
                     accept thành công
                                  |
                +-----------------+------------------+
                |                                    |
                v                                    v
  CHILD A (TCP connection A)             CHILD B (TCP connection B)
  +-----------------------------+        +-----------------------------+
  | frame -> decoder -> handler |        | frame -> decoder -> handler |
  | child I/O, timeout, TLS     |        | child I/O, timeout, TLS     |
  +-----------------------------+        +-----------------------------+
~~~

### Parent pipeline

**Parent pipeline** gắn với listening Channel. Nó hữu ích khi cần quan sát lifecycle của socket lắng nghe, lỗi accept hoặc bổ sung những handler chuyên dụng ở tầng parent. Với ứng dụng Netty TCP thông thường, bạn hiếm khi viết **business handler xử lý payload** ở đây.

### Child pipeline

**Child pipeline** gắn với một TCP connection cụ thể. Đây là nơi phổ biến để đặt:

- **SslHandler** nếu kết nối sử dụng TLS.
- **LengthFieldBasedFrameDecoder** hoặc **LineBasedFrameDecoder** để đóng khung TCP.
- **StringDecoder**, protobuf decoder hoặc codec giao thức riêng.
- Authentication/authorization handler và business handler.
- **IdleStateHandler**, write timeout và bộ điều tiết đọc/ghi khi cần.

Một **ChannelInitializer<SocketChannel>** được dùng trong **childHandler(...)** để khởi tạo pipeline mỗi lần accept một child. Handler có trạng thái riêng nên được tạo **mới cho từng child** nếu không được thiết kế chia sẻ an toàn.

### Netty gọi handler theo hướng nào?

Với inbound, dữ liệu từ socket được chuyển theo hướng qua decoder đến business handler. Với outbound, thao tác **ctx.writeAndFlush(...)** đi từ vị trí context hiện tại ngược về phía đầu pipeline để gặp outbound encoder. **channel.writeAndFlush(...)** bắt đầu từ đuôi pipeline.

Do đó, trong danh sách:

~~~text
LineBasedFrameDecoder -> StringDecoder -> StringEncoder -> ReplyHandler
~~~

**ReplyHandler** nhận String sau decode; một lệnh **ctx.writeAndFlush(String)** đi qua **StringEncoder** trước khi xuống transport. Đặt StringEncoder ở vị trí không nằm trên đường outbound có thể khiến outbound String không được chuyển thành ByteBuf.

## 5. ServerBootstrap: handler, childHandler, option, childOption

Hai cặp API có tên giống nhau nhưng mục đích hoàn toàn khác nhau:

| API | Áp dụng cho | Ví dụ và ý nghĩa |
| --- | --- | --- |
| **.handler(parentHandler)** | Parent ServerChannel | Log lifecycle listening socket, quan sát accept |
| **.childHandler(initializer)** | Accepted child Channel | Khởi tạo TLS, framing, codec, business handler cho từng connection |
| **.option(ChannelOption.SO_BACKLOG, n)** | Listening socket | Gợi ý kích thước hàng đợi kết nối chờ ở tầng OS |
| **.childOption(ChannelOption.TCP_NODELAY, true)** | Accepted TCP sockets | Điều chỉnh Nagle cho dữ liệu gửi trên từng TCP connection |
| **.childOption(ChannelOption.SO_KEEPALIVE, true)** | Accepted TCP sockets | Bật TCP keepalive của hệ điều hành cho từng kết nối |
| **.childOption(ChannelOption.AUTO_READ, false)** | Accepted child Channel | Ứng dụng phải chủ động lên lịch đọc lại; cần chính sách cụ thể |
| **.childAttr(key, value)** | Accepted child Channel | Gắn thuộc tính khởi tạo cho child nếu cần |

**SO_BACKLOG** không phải số kết nối tối đa Netty có thể duy trì đồng thời: nó liên quan hàng đợi trong quá trình tiếp nhận và còn phụ thuộc OS. **TCP_NODELAY** không áp dụng cho listening Channel. Việc chỉnh socket option phải dựa trên giao thức, tải và kiểm thử; không có một bộ giá trị tối ưu chung.

Trong **ServerBootstrap**, một lệnh cấu hình **childHandler** không làm parent được tự động gắn codec của child; tương tự, parent handler không tự nhận dữ liệu application của tất cả child. Việc nhầm hai đường này thường dẫn đến lỗi “server bind được nhưng không có handler xử lý request”.

## 6. Vòng đời parent và child Channel

### 6.1. Các trạng thái quan sát được

Các phương thức của **Channel**:

| Phương thức | Ý nghĩa | Ví dụ TCP server |
| --- | --- | --- |
| **isOpen()** | Tài nguyên Channel chưa được đóng | Socket lắng nghe hoặc kết nối vẫn đang mở |
| **isRegistered()** | Channel đã được đăng ký với một EventLoop | Parent ở boss; child ở worker |
| **isActive()** | Channel ở trạng thái hoạt động theo định nghĩa transport | Parent TCP thường active sau bind; child TCP active khi kết nối sẵn sàng |
| **localAddress()** | Endpoint local hiện tại nếu có | Parent/child thường đều có cổng server |
| **remoteAddress()** | Endpoint remote nếu có | Parent listening thường null; child là client |
| **closeFuture()** | Future hoàn tất khi **Channel này** đóng | Dùng để theo dõi vòng đời của đúng parent/child |

**isOpen**, **isRegistered**, **isActive** đo **ba điều kiện khác nhau**. Ví dụ một Channel có thể đã được tạo nhưng chưa đăng ký; một Channel bị đóng sẽ trở thành không active. Đừng coi một lần gọi **isActive()** là bằng chứng chắc chắn mọi message sẽ được gửi thành công: kết nối có thể đóng ngay sau khi kiểm tra.

### 6.2. Các sự kiện pipeline

Một trình tự **thường gặp** khi khởi động parent TCP:

~~~text
Tạo parent
   |
channelRegistered  (đã đăng ký vào boss EventLoop)
   |
bind thành công
   |
channelActive      (parent đang lắng nghe)
   |
channelRead(child) (mỗi child được accept, do parent acceptor xử lý)
   |
...
   |
channelInactive    (parent ngừng active)
   |
channelUnregistered
   |
closeFuture hoàn tất
~~~

Với một child TCP đã được accept:

~~~text
Socket đã được accept
   |
Child ChannelInitializer cấu hình pipeline
   |
channelRegistered  (child gắn với worker EventLoop)
   |
channelActive      (kết nối active)
   |
channelRead        (ByteBuf hoặc message sau decode)
   |
channelReadComplete (kết thúc một chu kỳ đọc theo Netty)
   |
... nhiều lần đọc/ghi độc lập ...
   |
channelInactive
   |
channelUnregistered
   |
closeFuture hoàn tất
~~~

Các sơ đồ là **luồng điển hình**, không phải khẳng định mọi Channel luôn phát đầy đủ tất cả callback. Nếu connect/bind thất bại, Channel bị đóng trước khi active, bị hủy đăng ký hoặc dùng transport khác, tập sự kiện có thể khác. Đặc biệt, **channelReadComplete không có nghĩa TCP request đã hoàn chỉnh hay peer đã gửi xong thông điệp**; decoder mới chịu trách nhiệm xác định ranh giới ứng dụng.

### 6.3. Parent và child có vòng đời độc lập

Đóng **child** A không làm parent ngừng lắng nghe; child B, C vẫn có thể phục vụ bình thường. Ngược lại, **đóng parent ServerChannel** ngăn accept kết nối mới, nhưng các child TCP đang kết nối **không nhất thiết đóng ngay chỉ vì parent đóng**.

Do đó, khi muốn dừng service có kiểm soát, phải xét **hai nhóm tài nguyên**:

1. **Parent**: dừng nhận kết nối mới.
2. **Children**: hoàn tất hoặc từ chối công việc mới, đợi công việc đang chạy trong deadline, rồi đóng các Channel còn lại theo chính sách.
3. **EventLoopGroups và business executor**: shutdown sau khi đã xử lý vòng đời các Channel thích hợp.

Nếu muốn đóng đồng loạt child, Netty cung cấp **ChannelGroup** để theo dõi và thao tác với tập Channel. Group không tự đảm bảo hoàn tất nghiệp vụ hay ACK của đối tác; ứng dụng vẫn cần giao thức và deadline khi drain.

### 6.4. Half-close của TCP và lỗi bất thường

TCP có thể **đóng một chiều truyền** (*half-close*), ví dụ peer gửi FIN ở chiều ghi của nó trong khi chiều còn lại vẫn còn tùy điều kiện socket. Netty có khả năng xử lý các trạng thái half-closure theo transport/config và phát **ChannelInputShutdownEvent** nếu cấu hình cho phép. Trong trường hợp thông thường không bật half-closure, EOF có thể dẫn tới đóng Channel.

Đừng giả định **channelInactive** luôn có nghĩa server đã xử lý xong mọi business request hoặc dữ liệu outbound đã được peer nhận. Nếu cần xác nhận, hãy thiết kế **application-level ACK**; nếu cần biết nguyên nhân lỗi, theo dõi **exceptionCaught**, các future ghi và metric kết nối.

## 7. Ví dụ đầy đủ: quan sát parent và child trên TCP server

Ví dụ dùng API **Netty 4.1.x**, Java tương thích và dependency Netty phù hợp với project (trong bài thực hành nhỏ có thể dùng **io.netty:netty-all** cùng một phiên bản). Server bind **127.0.0.1:9000**, dùng một boss EventLoop và worker group mặc định.

- **ParentEvents** quan sát parent active/inactive và accepted child được chuyển qua parent pipeline.
- **ChannelInitializer** khởi tạo mỗi accepted SocketChannel.
- **ChildReplyHandler** theo dõi lifecycle của child và gửi phản hồi ứng dụng.
- **ChannelGroup** ghi nhận các child để có thể đóng chúng khi dừng.

**ChannelRolesServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ChannelRolesServer {
    static final int MAX_LINE_BYTES = 4096;

    static final class ParentEvents extends ChannelInboundHandlerAdapter {
        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("PARENT active: " +
                ctx.channel().localAddress());
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Parent thường nhận object child Channel, không phải TCP ByteBuf.
            if (msg instanceof Channel) {
                Channel child = (Channel) msg;
                System.out.println("PARENT accepted: child=" +
                    child.id().asShortText() + ", peer=" +
                    child.remoteAddress());
            }
            // BẮT BUỘC chuyển tiếp để ServerBootstrapAcceptor xử lý child.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("PARENT inactive");
            ctx.fireChannelInactive();
        }
    }

    static final class ChildReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            System.out.println("CHILD registered: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel child = ctx.channel();
            System.out.println("CHILD active: local=" +
                child.localAddress() + ", remote=" +
                child.remoteAddress() + ", parent=" +
                (child.parent() == null ? "null" :
                    child.parent().id().asShortText()));
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String msg) {
            // Chỉ xử lý message của child TCP connection này.
            // Không gọi JDBC, sleep hoặc sync() trên EventLoop.
            ctx.writeAndFlush("ACK:" + msg + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("CHILD inactive: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            System.out.println("CHILD unregistered: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        ChannelGroup children = new DefaultChannelGroup(
            GlobalEventExecutor.INSTANCE);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .handler(new ParentEvents()) // Parent pipeline.
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        children.add(child); // Tự gỡ khi Channel đóng.
                        child.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("stringDecoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("childLogic", new ChildReplyHandler());
                    }
                });

            Channel parent = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread, không phải EventLoop callback.
                .channel();

            System.out.println("PARENT id=" + parent.id().asShortText() +
                ", address=" + parent.localAddress());
            parent.closeFuture().sync();
        } finally {
            // Demo: đóng các child còn lại khi service dừng.
            // Production cần drain công việc, timeout và shutdown policy.
            children.close().awaitUninterruptibly();
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Cách chạy thử bằng Java TCP client

Client minh họa dưới đây dùng **java.net.Socket**, nên không phụ thuộc vào việc client có biết Netty hay không. Chạy server ở mục 7, rồi chạy **ChannelRolesClient** trong một tiến trình khác:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class ChannelRolesClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            BufferedWriter out = new BufferedWriter(
                new OutputStreamWriter(
                    socket.getOutputStream(), StandardCharsets.UTF_8));
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("PING\n");
            out.flush();
            System.out.println(in.readLine()); // ACK:PING

            out.write("HELLO\n");
            out.flush();
            System.out.println(in.readLine()); // ACK:HELLO
        }
    }
}
~~~

Quan sát log server khi chạy một client:

~~~text
PARENT active: /127.0.0.1:9000
PARENT id=..., address=/127.0.0.1:9000
PARENT accepted: child=..., peer=/127.0.0.1:<client-port>
CHILD registered: ...
CHILD active: local=/127.0.0.1:9000, remote=/127.0.0.1:<client-port>, parent=...
CHILD inactive: ...
CHILD unregistered: ...
~~~

**Thứ tự log từ nhiều thread không phải cam kết thứ tự tuyệt đối của các dòng System.out.** Parent events chạy trên boss EventLoop, child events chạy trên worker EventLoop và main thread cũng ghi log; các log có thể xen kẽ. Điều cần xác minh là **parent vẫn đang lắng nghe**, trong khi **mỗi client có child id, remoteAddress, pipeline và close riêng**.

### Phân tích code

1. **ParentEvents** nhận các sự kiện liên quan listening Channel, có thể nhìn thấy accepted Channel object trong **channelRead**; nó luôn chuyển tiếp để handler accept nội bộ hoạt động.
2. **ChildReplyHandler** được tạo mới cho mỗi child. Lệnh **ctx.writeAndFlush** dùng outbound path của **chính child Channel**, không gửi trên parent.
3. **LineBasedFrameDecoder** xử lý TCP stream: một lần read chưa chắc tương ứng một dòng; decoder chỉ tạo message khi gặp newline và chưa vượt giới hạn.
4. **StringDecoder/Encoder** biến đổi byte và String trong pipeline child; parent không cần codec này.
5. **ChannelGroup** quản lý tập child, tự loại Channel sau khi đóng. Nó không thay thế cơ chế chờ hoàn tất nghiệp vụ khi graceful shutdown.
6. **parent.closeFuture().sync()** chờ **listening Channel** đóng, không chờ “tất cả child đóng”. Ở ví dụ, tài nguyên child được đóng trong finally. Doanh nghiệp cần quy trình drain có giới hạn trước khi cưỡng chế đóng.

## 8. Kiểm thử: EmbeddedChannel cho child, socket thật cho accept

### 8.1. EmbeddedChannel kiểm tra đúng logic child pipeline

**EmbeddedChannel** chạy handler trong bộ nhớ để thử nghiệm decoder, encoder và logic nghiệp vụ. Nó **không thực hiện TCP accept**, không tạo **NioServerSocketChannel** thật và không chứng minh quan hệ parent/child ngoài socket thực.

Ví dụ JUnit 5 dưới đây kiểm tra **ChildReplyHandler** (đặt test cùng package với lớp server để truy cập nested handler):

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ChannelRolesChildTest {
    @Test
    void oneConnectionDecodesAndRepliesToTwoLines() {
        EmbeddedChannel child = new EmbeddedChannel(
            new LineBasedFrameDecoder(ChannelRolesServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelRolesServer.ChildReplyHandler());

        ByteBuf reply1 = null;
        ByteBuf reply2 = null;
        try {
            child.writeInbound(Unpooled.copiedBuffer(
                "PI", StandardCharsets.UTF_8));
            assertNull(child.readOutbound()); // Chưa đủ frame.

            child.writeInbound(Unpooled.copiedBuffer(
                "NG\nHELLO\n", StandardCharsets.UTF_8));
            reply1 = child.readOutbound();
            reply2 = child.readOutbound();

            assertNotNull(reply1);
            assertNotNull(reply2);
            assertEquals("ACK:PING\n",
                reply1.toString(StandardCharsets.UTF_8));
            assertEquals("ACK:HELLO\n",
                reply2.toString(StandardCharsets.UTF_8));
            assertNull(child.readOutbound());
        } finally {
            if (reply1 != null) reply1.release();
            if (reply2 != null) reply2.release();
            child.finishAndReleaseAll();
        }
    }
}
~~~

Test xác minh **logic child pipeline** và **release outbound ByteBuf do test sở hữu**. Nó không thể xác nhận rằng parent được đăng ký lên boss, child được accept hoặc địa chỉ remote được đặt đúng.

### 8.2. Integration test có TCP socket thật

Để chứng minh sự phân tách parent/child, test cần mở một listening socket thật, cho một client kết nối và kiểm tra **ServerChannel** và **accepted SocketChannel**. Test sau dùng cổng động **0** để hệ điều hành chọn cổng còn trống, không phụ thuộc port 9000 đã có process chiếm:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class ChannelRolesIntegrationTest {
    @Test
    void acceptedChildIsNotTheListeningServerChannel() throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        AtomicReference<Channel> acceptedChild = new AtomicReference<>();
        AtomicInteger parentAcceptEvents = new AtomicInteger();
        CountDownLatch childActive = new CountDownLatch(1);
        Channel parent = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelRead(ChannelHandlerContext ctx,
                                            Object msg) {
                        if (msg instanceof SocketChannel) {
                            parentAcceptEvents.incrementAndGet();
                        }
                        // Không chặn xử lý accept của Netty.
                        ctx.fireChannelRead(msg);
                    }
                })
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    acceptedChild.set(ctx.channel());
                                    childActive.countDown();
                                    ctx.fireChannelActive();
                                }
                            });
                    }
                });

            parent = server.bind(
                new InetSocketAddress("127.0.0.1", 0))
                .sync()
                .channel();

            assertTrue(parent instanceof ServerChannel);
            assertTrue(parent.isActive());
            assertNull(parent.remoteAddress()); // Listening socket.
            int port = ((InetSocketAddress) parent.localAddress()).getPort();

            try (Socket client = new Socket("127.0.0.1", port)) {
                assertTrue(childActive.await(5, TimeUnit.SECONDS));
                Channel child = acceptedChild.get();
                assertNotNull(child);
                assertNotSame(parent, child);
                assertFalse(child instanceof ServerChannel);
                assertSame(parent, child.parent());
                assertTrue(child.isActive());
                assertEquals(port,
                    ((InetSocketAddress) child.localAddress()).getPort());
                assertNotNull(child.remoteAddress());
                assertTrue(parentAcceptEvents.get() >= 1);
            }

            // Client đóng kết nối không làm parent ngừng lắng nghe.
            assertTrue(parent.isActive());
        } finally {
            if (parent != null) {
                parent.close().sync();
            }
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Test này dùng **NioServerSocketChannel** và một client TCP thật để xác minh quan hệ parent/child, địa chỉ và đường accept. Kiểm thử chạy trong môi trường CI có thể cần điều chỉnh timeout theo máy, tránh đồng thời chiếm port cố định, và xử lý ngoại lệ clean-up để không rò rỉ EventLoop threads.

## 9. Đóng Channel đúng phạm vi và graceful shutdown

Hãy phân biệt bốn hành động:

| Hành động | Tác động chính | Không nên suy ra |
| --- | --- | --- |
| **child.close()** | Đóng một kết nối TCP đã accept | Parent tự đóng hoặc các child khác bị đóng |
| **parent.close()** | Đóng listening socket, không accept thêm | Tất cả child lập tức được đóng theo cùng một giao dịch |
| **child.closeFuture()** | Theo dõi sự kiện child đóng | Nội dung outbound đã được peer xử lý |
| **workerGroup.shutdownGracefully()** | Bắt đầu dừng EventLoop và các Channel/tác vụ liên quan | Mọi request đều hoàn tất thành công mà không cần chính sách drain |

Một shutdown có kiểm soát thường theo trình tự:

1. Ngừng nhận kết nối mới, ví dụ đóng **parent** và đánh dấu trạng thái service đang draining.
2. Ngừng tiếp nhận request nghiệp vụ mới trên các **child** đang hoạt động hoặc thông báo shutdown theo protocol.
3. Cho các request đang chạy hoàn tất trong deadline; theo dõi ChannelFuture, ACK ứng dụng nếu cần, không để request/queue treo vô hạn.
4. Đóng các child còn lại, giải phóng buffer và tài nguyên nghiệp vụ.
5. Dừng **boss/worker EventLoopGroup**, business executor, metric/tracing sau khi đã xử lý thời hạn dừng.

**Đóng parent trước không lập tức giết child** là đặc điểm hữu ích để drain service, nhưng nếu không quản lý child, hệ thống có thể giữ những kết nối cũ lâu hơn dự kiến. Với **ChannelGroup**, có thể lấy một tập child để gửi thông báo hoặc đóng hàng loạt, nhưng group cũng không cung cấp deadline nghiệp vụ tự động.

### close(), disconnect() và deregister() không đồng nhất

**close()** giải phóng/đóng Channel. **disconnect()** có ngữ nghĩa tùy transport: với TCP nó thường dẫn đến đóng kết nối, còn với datagram có thể là bỏ thiết lập peer mặc định. **deregister()** gỡ Channel khỏi EventLoop theo API Netty và **không tương đương** với việc peer nhận EOF hay business request hoàn thành. Không dùng các thao tác thay thế nhau chỉ dựa trên tên gọi.

## 10. Các ảnh hưởng tới TLS, framing, ByteBuf và backpressure

### 10.1. TLS thuộc về kết nối nào?

Với TLS trực tiếp tại Netty TCP server, **SslHandler** thường nằm **trong child pipeline** để bắt tay và mã hóa/giải mã dữ liệu cho **từng kết nối**. Listening ServerChannel chưa có một phiên TLS riêng cho mỗi client trước khi accept.

~~~text
Listening ServerChannel
    |
    +-- accepted Child A -> SslHandler A -> Codec A -> Handler A
    |
    +-- accepted Child B -> SslHandler B -> Codec B -> Handler B
~~~

**SslContext** có thể được chuẩn bị và tái sử dụng theo API tương ứng; **SslHandler/SSLEngine** chứa trạng thái phiên TLS riêng nên thường được tạo cho từng child. TCP connect/accept thành công **không chứng minh TLS handshake thành công**; theo dõi trạng thái TLS riêng, ví dụ **SslHandler.handshakeFuture()**.

### 10.2. Ranh giới frame thuộc về child

Một accepted TCP Channel chỉ mang **luồng byte của kết nối đó**. **LineBasedFrameDecoder** hoặc **LengthFieldBasedFrameDecoder** phải gắn đúng child pipeline để ghép và tách message của riêng client. Không trộn byte của child A với child B, và không đặt decoder TCP application ở parent listening pipeline.

Với một client gửi hai dòng liên tiếp, Netty có thể nhận một ByteBuf chứa cả hai hoặc nhiều ByteBuf chứa từng phần. Decoder phát hai message trên **child A**, hoàn toàn độc lập với hoạt động của child B.

### 10.3. ByteBuf và reference counting

Trong pipeline child, một số handler như **SimpleChannelInboundHandler<ByteBuf>** mặc định tự release inbound ByteBuf sau khi callback kết thúc. Nếu chuyển chính ByteBuf đó sang outbound hoặc giữ qua một task bất đồng bộ, phải **retain()** hoặc copy hợp lệ trước khi callback kết thúc.

Ví dụ echo ByteBuf (khác với ví dụ String ở mục 7):

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            io.netty.buffer.ByteBuf msg) {
    // Tăng tham chiếu vì inbound handler sẽ tự release.
    ctx.writeAndFlush(msg.retain())
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Không release buffer thêm lần nữa sau **writeAndFlush(...)** nếu đã chuyển ownership cho outbound pipeline. Netty xử lý reference count của buffer trong quá trình ghi/thất bại; test **readOutbound()** phải release ByteBuf mà test nhận quyền sở hữu. Các nguyên tắc này áp dụng cho **child Channel có dữ liệu**, không phải cho đối tượng child Channel được parent acceptor chuyển qua parent pipeline.

### 10.4. Backpressure và client chậm thuộc về child

Mỗi child TCP có khả năng trở thành **client đọc chậm** độc lập. Khi ứng dụng gửi nhanh hơn khả năng transport ghi, dữ liệu pending của child có thể tăng. Theo dõi:

- **Channel.isWritable()** và **channelWritabilityChanged(...)** trên **child Channel**.
- **WriteBufferWaterMark** và số byte/message đang chờ ở tầng ứng dụng.
- **ChannelFuture** của từng lần ghi, timeout và chính sách đóng/retry tương ứng.
- **AUTO_READ=false** trên child nếu cần giảm đọc thêm, cùng điều kiện bật lại rõ ràng.

Tắt **AUTO_READ** trên parent listening Channel có thể ảnh hưởng việc nhận kết nối mới; tắt **AUTO_READ** trên child ảnh hưởng việc đọc inbound từ kết nối đó. Hai quyết định nhằm **hai cấp quá tải khác nhau**.

### 10.5. Đừng chặn worker EventLoop

Callback trong **ChildReplyHandler** thường chạy trên **worker EventLoop** phục vụ child đó. Gọi JDBC đồng bộ, HTTP blocking, đọc file lớn, **Thread.sleep(...)** hoặc **writeFuture.sync()** trong callback có thể trì hoãn các child khác trên cùng EventLoop.

Nếu cần làm việc blocking, dùng **business executor có thread và queue giới hạn**, chuyển kết quả về Channel bằng API bất đồng bộ và kiểm tra Channel còn active trước khi ghi. Nếu chuyển **ByteBuf** qua executor, quản lý ownership và thứ tự message thật rõ ràng. Việc thêm boss EventLoop không xử lý được tình trạng worker EventLoop bị chặn.

## 11. UDP và các transport khác: không phải lúc nào cũng có child Channel

**Mô hình parent ServerChannel → accepted child Channel là mô hình TCP connection-oriented**, không phải cấu trúc của mọi server Netty.

Với **UDP**, một server thường dùng:

~~~java
// Mảnh cấu hình UDP để đối chiếu:
new io.netty.bootstrap.Bootstrap()
    .group(eventLoopGroup)
    .channel(io.netty.channel.socket.nio.NioDatagramChannel.class)
    .handler(datagramHandler)
    .bind(9000);
~~~

UDP **không có TCP accept** cho mỗi datagram. Một **NioDatagramChannel** có thể nhận **DatagramPacket** từ nhiều sender khác nhau. Payload UDP giữ **ranh giới datagram** của những gói được nhận đủ, nhưng vẫn có thể mất/trùng/đảo thứ tự. Dữ liệu mỗi peer được nhận trên cùng một Channel nên cách lưu trạng thái peer phải dựa vào địa chỉ/định danh giao thức phù hợp, không thể dựa vào một child Channel cho mỗi datagram.

Đối với **local transport**, **LocalServerChannel** cũng có vai trò lắng nghe và có các **LocalChannel** con. Các API event vẫn có thể tương tự nhưng không đi qua TCP/IP kernel socket như NIO TCP. Với **client TCP**, **Bootstrap.connect(...)** trực tiếp tạo một Channel kết nối, không có bước chấp nhận kết nối ở phía client.

## 12. Chẩn đoán các lỗi hay gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| Server bind thành công nhưng không nhận được payload | Chỉ đặt business handler trong **handler(...)** của parent | Đưa codec/business handler sang **childHandler(...)** |
| Kết nối tới nhưng child không active | Parent handler nuốt sự kiện accepted Channel | Bảo đảm **ctx.fireChannelRead(msg)** chuyển tiếp tới acceptor |
| Handler nhận **NioSocketChannel** thay vì ByteBuf | Đang quan sát **parent channelRead** | Phân biệt accept event với child inbound data |
| Đóng một client làm mọi client mất kết nối | Dùng nhầm parent.close() hoặc đóng cả group | Đóng đúng child; kiểm tra Channel id/parent() |
| Đóng listening socket nhưng client cũ vẫn hoạt động | Parent và child có vòng đời độc lập | Theo dõi và drain/close child bằng chính sách rõ ràng |
| Đặt **SO_BACKLOG** trên child không có tác dụng mong đợi | Nhầm **option** và **childOption** | SO_BACKLOG ở parent listening socket |
| Đặt codec lên parent pipeline | Nhầm nhiệm vụ ServerChannel | Codec xử lý stream TCP ở từng child |
| ByteBuf phát lỗi **IllegalReferenceCountException** | Release sai hoặc giữ quá thời gian sở hữu | Kiểm tra auto-release, retain/copy trước offload |
| TLS kết nối lỗi dù accept thành công | Chưa tạo/đặt **SslHandler** đúng child pipeline hoặc handshake lỗi | Kiểm tra TLS config và handshakeFuture từng child |
| Nhiều client có p99 tăng cùng lúc | Worker EventLoop bị blocking hoặc quá tải | Profiling callback, offload có giới hạn, backpressure |
| Test EmbeddedChannel PASS nhưng production không accept | EmbeddedChannel không tạo listening socket thật | Thêm integration test với NioServerSocketChannel |

### Cách quan sát hiệu quả

Khi debug, hãy log **channel.id()**, loại class Channel, **parent().id()** nếu có, **localAddress**, **remoteAddress**, **eventLoop** và thời điểm lifecycle. Không nên ghi nguyên payload nhạy cảm vào log. Một cặp log **parent id** và **child id** giúp phân biệt nhanh sự kiện của listening socket với dữ liệu của kết nối cụ thể.

## 13. Bài tập thực hành

### Bài tập A — Nhận diện Channel

Server lắng nghe tại **10.0.0.10:9000**; client A kết nối từ **10.0.0.21:50100**, client B từ **10.0.0.22:50101**.

1. Server có ít nhất bao nhiêu TCP Channel khi cả hai client đang kết nối?
2. Channel nào triển khai **ServerChannel** và Channel nào là **SocketChannel**?
3. Trên từng child, **localAddress()** và **remoteAddress()** trả về địa chỉ nào?
4. Nếu A đóng, điều gì xảy ra với parent và B?

### Bài tập B — Sửa cấu hình sai

Cho cấu hình:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(io.netty.channel.socket.nio.NioServerSocketChannel.class)
    .handler(new BusinessByteBufHandler())
    .option(io.netty.channel.ChannelOption.TCP_NODELAY, true);
~~~

Giả sử **BusinessByteBufHandler** cần đọc dữ liệu từ TCP client. Chỉ ra hai điểm đặt sai, sửa thành **childHandler** và **childOption** phù hợp, bổ sung decoder nếu protocol có framing. Giải thích vì sao parent handler có thể nhận Channel object chứ không phải ByteBuf payload.

### Bài tập C — Theo dõi lifecycle

Mở server ở mục 7, cho ba client kết nối lần lượt. Ghi lại **parent id**, **child id**, remote port và tên EventLoop/thread cho từng Channel. Đóng một client, xác nhận parent còn active và hai client còn lại vẫn trao đổi dữ liệu. Sau đó đóng parent, quan sát child đang hoạt động trước khi dừng workerGroup.

### Bài tập D — Graceful shutdown

Xây dựng chính sách dừng server trong 10 giây: từ chối accept mới, không nhận thêm request nghiệp vụ trên child, đợi các thao tác đang xử lý hoàn thành trong deadline, đóng child còn lại rồi shutdown các EventLoopGroup. Phân biệt **ChannelFuture write success** với **ACK nghiệp vụ** trong quá trình drain.

### Bài tập E — TLS và ByteBuf

Mô tả vị trí **SslHandler** trong parent hay child pipeline. Viết một inbound handler dùng **SimpleChannelInboundHandler<ByteBuf>** để echo dữ liệu và giải thích vì sao phải retain. Tạo một test **EmbeddedChannel** xác nhận không còn ByteBuf chưa release.

### Câu hỏi tự kiểm tra

1. **ServerChannel** khác accepted child Channel ở trách nhiệm nào?
2. Vì sao 50.000 kết nối TCP không cần 50.000 listening Channel hoặc 50.000 EventLoop thread?
3. Netty dùng **handler** và **childHandler** khác nhau ra sao?
4. Sự kiện **channelRead** của parent ServerChannel thường mang kiểu đối tượng gì khi accept?
5. **SO_BACKLOG** và **TCP_NODELAY** nên áp dụng ở cấp nào?
6. **parent.closeFuture()** có theo dõi tất cả child close không?
7. Đóng một accepted child có làm parent ngừng accept không?
8. Vì sao **LineBasedFrameDecoder** nằm trong child pipeline?
9. Vì sao **EmbeddedChannel** không thay thế integration test TCP accept?
10. UDP server có luôn tạo một child Channel cho mỗi sender hay mỗi datagram không?
11. **channelActive** của parent và child mang ý nghĩa khác nhau như thế nào?
12. Nếu ứng dụng gặp client đọc chậm, cần kiểm tra trạng thái writable trên parent hay child?

**Tiêu chí hoàn thành:** Bạn có thể chỉ ra **parent ServerChannel phục vụ accept** và **child Channel phục vụ từng TCP connection**, đặt đúng pipeline/option, xác minh quan hệ parent-child với socket thật, giải thích vòng đời độc lập, và đưa các cơ chế TLS, framing, reference counting, timeout và backpressure vào đúng **child Channel** của chúng.

## 14. Tài liệu tra cứu

- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — vòng đời, parent(), localAddress(), remoteAddress(), closeFuture().
- **Netty 4.1 — ServerChannel:** https://netty.io/4.1/api/io/netty/channel/ServerChannel.html — interface đánh dấu listening Channel.
- **Netty 4.1 — ServerBootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html — group, childHandler, childOption, childAttr.
- **Netty 4.1 — NioServerSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html.
- **Netty 4.1 — ChannelInitializer:** https://netty.io/4.1/api/io/netty/channel/ChannelInitializer.html.
- **Netty 4.1 — ChannelGroup:** https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html.
