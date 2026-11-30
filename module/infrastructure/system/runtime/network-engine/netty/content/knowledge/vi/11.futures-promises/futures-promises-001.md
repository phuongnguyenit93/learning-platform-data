# ChannelFuture biểu diễn điều gì trong thao tác mạng

## 1. Lời gọi trả về không có nghĩa thao tác mạng đã hoàn tất

Giả sử một client Netty thực hiện:

~~~java
ChannelFuture connecting = bootstrap.connect("127.0.0.1", 9000);
~~~

Biến **connecting** không phải kết quả boolean tức thời. Lệnh **connect(...)** thường trả về nhanh, trong khi TCP handshake hoặc đăng ký Channel với EventLoop vẫn có thể đang tiến triển. Caller cần một cách **theo dõi trạng thái và nhận thông báo khi có kết quả** mà không phải chặn luồng.

Tương tự:

~~~java
ChannelFuture written = channel.writeAndFlush(message);
~~~

Khi phương thức trả về, message có thể đang chờ codec, outbound handler, EventLoop hoặc transport ghi. Kể cả khi **written** hoàn tất thành công, điều đó **không chứng minh phía nhận đã xử lý nghiệp vụ**.

**ChannelFuture là đối tượng biểu diễn trạng thái hoàn tất bất đồng bộ của một thao tác gắn với Channel**, ví dụ **bind, connect, write, close**. Nó giúp caller nhận kết quả thành công/thất bại/hủy trong phạm vi thao tác, chứ không tự cung cấp cơ chế xác nhận ở tầng ứng dụng.

Bài học thuộc chương **Future và Promise** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Người học sẽ liên hệ kiến thức này với **EventLoop**, **Channel**, **ChannelPipeline**, codec, transport TCP/UDP, quản lý **ByteBuf** và reference counting, backpressure, TLS, cùng kiểm thử **EmbeddedChannel** mà không chặn event loop.

### Mục tiêu

Sau bài học, bạn có thể:

1. Nói rõ một ChannelFuture đang theo dõi **thao tác nào**, tại **tầng nào** và **giới hạn của kết quả**.
2. Phân biệt **pending, success, failure, cancellation** bằng API Netty.
3. Dùng **ChannelFutureListener** thay vì blocking khi xử lý trong EventLoop.
4. Hiểu vai trò của **ChannelPromise** trong việc hoàn tất thao tác outbound.
5. Phân biệt thành công của **connect/write/close**, TLS handshake và phản hồi ứng dụng.
6. Kiểm thử kết quả thao tác ghi và quyền sở hữu ByteBuf bằng EmbeddedChannel.

## 2. Future là kết quả của *một thao tác cụ thể*

### 2.1. Timeline của một thao tác

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant E as EventLoop và Pipeline
    participant T as Local transport
    participant P as Peer
    A->>E: writeAndFlush(message)
    E-->>A: ChannelFuture (có thể pending)
    E->>T: encode / write / flush
    T-->>E: Local completion hoặc failure
    E-->>A: Future hoàn tất, gọi listener
    T-->>P: TCP/UDP delivery tùy mạng
    Note over A,P: Future không tự xác nhận peer xử lý message
~~~

Một trình tự thường gặp gồm:

- **T0 — Caller yêu cầu thao tác:** gọi bind/connect/write/close.
- **T1 — Caller nhận ChannelFuture:** có đối tượng quan sát; thao tác có thể đã hoặc chưa hoàn tất.
- **T2 — Netty hoàn tất thao tác:** Future chuyển sang một trạng thái kết thúc; các listener được thông báo.
- **T3 — Peer nhận và xử lý (nếu có):** đây là bước giao thức từ xa, **không nằm trong hợp đồng mặc định của writeFuture**.

Thao tác có thể kết thúc rất nhanh, ngay trước khi caller kịp đăng ký listener. Điều này hợp lệ: Future không bắt buộc phải tồn tại ở trạng thái pending trong một khoảng thời gian tối thiểu.

### 2.2. Cùng tên Future, khác phạm vi thành công

| Thao tác Netty | Future thành công cho biết | Không bảo đảm |
| --- | --- | --- |
| **ServerBootstrap.bind(...)** | Listening Channel bind được địa chỉ/cổng | Đã có client, đã phục vụ request hay đã vượt qua mọi giới hạn tải |
| **Bootstrap.connect(...)** | Kết nối hoàn tất thành công theo transport | TLS handshake thành công hoặc peer đã xử lý lệnh |
| **Channel.write(msg)** | Thao tác ghi hoàn tất theo pipeline/transport khi Future success | Dữ liệu đã flush ngay lúc gọi hoặc remote app đã đọc |
| **Channel.writeAndFlush(msg)** | Ghi và yêu cầu flush hoàn tất theo ngữ nghĩa Netty | Có ACK nghiệp vụ từ peer |
| **Channel.close()** | Yêu cầu đóng Channel hoàn tất | Mọi dữ liệu trước đó đã được peer xử lý |
| **Channel.closeFuture()** | Future theo dõi thời điểm **Channel này đóng** | Một write nào đó đã thành công hoặc toàn bộ giao dịch đã hoàn tất |

Lưu ý khác biệt giữa **close()** và **closeFuture()**: một phương thức **yêu cầu đóng**, phương thức kia **quan sát sự kiện đóng**. Có thể lấy closeFuture từ rất sớm rồi gắn listener để biết Channel khi nào kết thúc vòng đời.

### 2.3. Future gắn với Channel nào?

**ChannelFuture.channel()** trả về Channel liên quan. Với bindFuture, đó thường là parent **ServerChannel** lắng nghe. Với connectFuture của TCP client, đó là **SocketChannel** mà client đang thiết lập kết nối. Với writeFuture trả về trong business handler của server, đó là **accepted child Channel** đang gửi phản hồi.

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
future.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        System.out.println("Connected: " + done.channel().remoteAddress());
    } else {
        System.err.println("Connect failed: " + done.cause());
        done.channel().close();
    }
});
~~~

Đoạn code là ví dụ callback; **bootstrap** đã phải được cấu hình EventLoopGroup, Channel type và initializer trước đó.

## 3. Trạng thái và các phương thức quan sát

Trong Netty 4.1.x, **ChannelFuture** mở rộng **io.netty.util.concurrent.Future<Void>**. Kiểu kết quả thành công là **Void**: đối tượng Future chủ yếu mang **trạng thái**, không mang payload response hay số byte remote application đã nhận.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: thao tác bắt đầu
    Pending --> Success: hoàn tất thành công
    Pending --> Failure: hoàn tất với lỗi
    Pending --> Cancelled: hủy được chấp nhận
    Success --> [*]
    Failure --> [*]
    Cancelled --> [*]
~~~

| API | Ý nghĩa | Bẫy cần tránh |
| --- | --- | --- |
| **isDone()** | Future đã kết thúc (success/failure/cancel) | Đã done **không đồng nghĩa** success |
| **isSuccess()** | Thành công khi kết thúc | Pending cũng trả về false |
| **isCancelled()** | Hủy thành công | Không phải mọi thao tác đều hủy được |
| **cause()** | Nguyên nhân nếu có lỗi | Có thể null nếu pending hoặc success |
| **channel()** | Channel liên quan | Không tự cung cấp kết quả nghiệp vụ |
| **addListener(...)** | Đăng ký callback khi hoàn tất | Không yêu cầu caller phải chờ blocking |
| **sync()/await()** | Chờ trạng thái bằng cách chặn caller | Nguy hiểm trên EventLoop |

**Sai lầm:** thấy **isSuccess() == false** và kết luận ngay thao tác thất bại. Future vẫn đang chạy cũng có isSuccess bằng false. Nếu bắt buộc xem trạng thái mà không dùng listener:

~~~java
if (!future.isDone()) {
    System.out.println("Pending");
} else if (future.isSuccess()) {
    System.out.println("Success");
} else if (future.isCancelled()) {
    System.out.println("Cancelled");
} else {
    System.err.println("Failure: " + future.cause());
}
~~~

Không kiểm tra trong vòng **while (!future.isDone())** chiếm CPU trên EventLoop. Điều này có thể khiến chính EventLoop thiếu cơ hội xử lý công việc để Future kết thúc.

### Listener được đăng ký sau completion vẫn hoạt động

**addListener(...)** có thể đăng ký trước **hoặc sau** khi Future đã hoàn tất. Khi kết quả có sẵn, listener vẫn được thông báo qua cơ chế executor của Netty. Không cần tự viết logic “kiểm tra isDone rồi đăng ký” để tránh đánh mất callback.

Đồng thời, không giả định callback **luôn chạy ngay** trong stack của phương thức addListener: executor và lịch xử lý có thể khác nhau.

## 4. ChannelFutureListener: xử lý kết quả không blocking

Một mẫu thông dụng khi ghi phản hồi:

~~~java
ChannelFuture sent = ctx.writeAndFlush(response);
sent.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        System.out.println("Local write completed");
    } else {
        System.err.println("Write failed: " + done.cause());
        done.channel().close();
    }
});
~~~

Trong ví dụ này, thành công mang nghĩa **local write completion** của Netty; không phải xác nhận rằng peer đã đọc, decode, lưu dữ liệu hoặc thực thi nghiệp vụ.

Netty có các listener dựng sẵn:

- **ChannelFutureListener.CLOSE**: đóng Channel sau khi Future hoàn tất.
- **ChannelFutureListener.CLOSE_ON_FAILURE**: đóng khi thao tác không thành công.
- **ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE**: đẩy lỗi vào pipeline khi thao tác thất bại.

~~~java
ctx.writeAndFlush("PONG\n")
   .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Chỉ sử dụng CLOSE_ON_FAILURE khi phù hợp chính sách giao thức; không phải mọi lỗi ghi đều phải dẫn đến retry hoặc đóng toàn bộ service.

### Listener chạy ở đâu?

Listener của một ChannelFuture thường được Netty thực thi qua **executor gắn với Future/Promise**, thông thường là **EventLoop của Channel**. Vì thế listener phải **ngắn**, không thực hiện **JDBC blocking**, HTTP đồng bộ, **Thread.sleep** hoặc tác vụ CPU quá dài.

Một worker EventLoop có thể phục vụ nhiều child Channel; một listener blocking trên Channel A có thể khiến các Channel khác cùng EventLoop bị chậm. Nếu cần nghiệp vụ nặng, chuyển sang executor riêng có **số thread và queue giới hạn**, rồi xử lý kết quả/ownership an toàn.

## 5. sync(), await() và phạm vi sử dụng

Không phải lúc nào code cũng cần hoàn toàn bất đồng bộ. Ở **main thread** trong chương trình demo, chờ bind/connect hoặc shutdown bằng **sync()** có thể hợp lý. Trong callback EventLoop, chờ một Future của chính vòng lặp ấy dễ gây deadlock.

| Cách xử lý | Có chặn caller? | Khi thao tác lỗi |
| --- | --- | --- |
| **addListener(...)** | Không chặn | Listener đọc isSuccess/cause |
| **sync()** | Có | Ném lại nguyên nhân thao tác thất bại theo API Netty |
| **syncUninterruptibly()** | Có, không thoát vì InterruptedException | Vẫn phản ánh lỗi thao tác |
| **await()** | Có | Không tự ném lại nguyên nhân lỗi; phải kiểm tra |
| **await(timeout)** | Có, đến khi done hoặc hết hạn chờ | Hết hạn không tự hủy thao tác |

Ví dụ hợp lệ ở main thread:

~~~java
ChannelFuture bound = serverBootstrap.bind(9000);
bound.sync(); // Main thread chờ và nhận lỗi bind nếu có.
Channel listening = bound.channel();
listening.closeFuture().sync();
~~~

Ví dụ **sai** trong callback trên EventLoop:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    // Có thể deadlock: EventLoop phải tiếp tục chạy để write hoàn tất.
    ctx.writeAndFlush("OK\n").sync();
}
~~~

Phiên bản đúng:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    ctx.writeAndFlush("OK\n")
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Netty có thể phát hiện một số lời chờ nguy hiểm và ném **BlockingOperationException**. Không nên xem cơ chế phát hiện đó là bảo đảm toàn bộ deadlock đều được ngăn chặn.

### Timeout khi chờ không phải deadline của thao tác

~~~java
// Chỉ dùng ở luồng được phép blocking.
boolean completed = future.await(2000);
if (!completed) {
    System.out.println("Đã hết thời gian chờ; Future có thể vẫn pending");
} else if (!future.isSuccess()) {
    System.out.println("Đã kết thúc không thành công: " + future.cause());
}
~~~

**await(timeout)** giới hạn **thời gian caller chờ**. Nó không tự cấu hình **connect timeout**, **write timeout** hoặc **application response timeout**; sau khi hết hạn, Future có thể hoàn tất bất kỳ lúc nào.

## 6. write và flush: kết quả nằm ở thao tác nào?

Netty tách **write(...)** khỏi **flush()**:

1. **write(msg)** đưa message qua outbound pipeline và có thể xếp vào hàng đợi chưa flush.
2. **flush()** yêu cầu đẩy những write pending về phía transport.
3. **writeAndFlush(msg)** kết hợp hai bước.

~~~java
ChannelFuture a = channel.write(messageA);
ChannelFuture b = channel.write(messageB);
channel.flush();

a.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("A failed: " + done.cause());
    }
});
b.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("B failed: " + done.cause());
    }
});
~~~

**flush() không tự trả một ChannelFuture đại diện cho cả batch**. Người gọi quan sát future của từng write. Một write cũng có thể bị từ chối/thất bại sớm trước khi flush, nên không mặc định tất cả future đều pending cho đến khi flush.

Với TCP, tương ứng một lần ghi có thể được xử lý bằng nhiều lần write vào socket. Netty quản lý hàng đợi/partial write; **writeFuture success không có nghĩa đã nhận được ứng dụng ACK từ phía server**. Với UDP, ghi thành công cũng không làm datagram trở nên đáng tin cậy.

### ctx.writeAndFlush khác channel.writeAndFlush

**channel.writeAndFlush(...)** bắt đầu duyệt outbound từ **TailContext** về phía HeadContext. **ctx.writeAndFlush(...)** bắt đầu từ vị trí **ChannelHandlerContext hiện tại**, tìm outbound handler phía trước.

~~~text
HEAD -> Encoder(out) -> Business(in) -> Audit(out) -> TAIL
~~~

- Business gọi **ctx.writeAndFlush(msg)**: đi qua Encoder, có thể **bỏ qua Audit** ở phía sau.
- Caller gọi **channel.writeAndFlush(msg)**: bắt đầu từ Tail, có thể đi qua Audit rồi Encoder.

Điểm bắt đầu quyết định handler nào được xử lý message và promise. Không có Future nào theo dõi một handler **không nằm trên đường outbound được chạy**.

## 7. Thành công TCP, TLS và ứng dụng là ba giai đoạn khác nhau

Một request-response qua TLS có thể gồm:

~~~mermaid
flowchart TD
    A["TCP connectFuture success"] --> B["Kết nối TCP đã thiết lập"]
    B --> C["SslHandler.handshakeFuture success"]
    C --> D["TLS đã sẵn sàng theo chính sách"]
    D --> E["writeFuture success"]
    E --> F["Peer nhận, decode và xử lý"]
    F --> G["Response/ACK ứng dụng"]
~~~

Sơ đồ biểu diễn **nhánh thành công lý tưởng**. Mỗi bước có deadline và tình huống lỗi riêng.

| Kết quả | Chủ thể xác nhận | Không thể suy ra |
| --- | --- | --- |
| **TCP connectFuture** | Netty transport | TLS, authentication, business protocol đều sẵn sàng |
| **SslHandler.handshakeFuture()** | TLS handler | Mọi application request sau đó đều thành công |
| **writeFuture** | Outbound pipeline/transport | Peer đã xử lý request |
| **responseFuture** do ứng dụng tự xây dựng | Decoder + correlation logic | Không tự đảm bảo tác vụ ở server có exactly-once effect |
| **businessFuture** do ứng dụng tự xây dựng | Logic nghiệp vụ | Không tương đương local write completion |

Ví dụ một lệnh chuyển tiền có **writeFuture success** nhưng mất response. Client không biết lệnh đã được server thực hiện hay chưa. Retry phải có **transaction/request ID**, kiểm soát timeout, idempotency và chính sách đối chiếu kết quả; không coi writeFuture là bằng chứng giao dịch hoàn tất.

### UDP và TLS

**NioDatagramChannel.writeAndFlush(DatagramPacket)** có thể trả Future thành công khi transport cục bộ chấp nhận thao tác gửi. UDP vẫn có thể mất, trùng hoặc đảo thứ tự datagram. Nếu cần xác nhận, giao thức ứng dụng phải cung cấp message ID và ACK.

**TCP connect success** không chứng minh TLS handshake thành công. Khi dùng **SslHandler**, theo dõi **handshakeFuture()** riêng và xử lý chứng chỉ, timeout, lỗi TLS theo chính sách trước khi tin rằng kênh bảo mật đã sẵn sàng.

## 8. Ví dụ TCP hoàn chỉnh: từ connectFuture đến response

Ví dụ Java sử dụng API **Netty 4.1.x**. Dự án cần dependency Netty phù hợp (bài thực hành nhỏ có thể dùng **io.netty:netty-all** cùng một phiên bản). Server và client chạy ở hai tiến trình khác nhau, chỉ trao đổi qua **127.0.0.1:9000**.

Giao thức gồm mỗi message **UTF-8 kết thúc bằng newline**. Client gửi **PING**, server trả **PONG**. Do TCP là byte stream, mỗi bên có **LineBasedFrameDecoder** để không nhầm một lần read với một message.

### 8.1. Server: bindFuture trên parent, writeFuture trên child

**LineFutureServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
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
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LineFutureServer {
    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String req) {
            String reply = "PING".equals(req) ? "PONG\n" : "ERR\n";

            ChannelFuture writeFuture = ctx.writeAndFlush(reply);
            writeFuture.addListener((ChannelFutureListener) done -> {
                if (done.isSuccess()) {
                    System.out.println("Local write completed on " +
                        done.channel().id().asShortText());
                } else {
                    System.err.println("Local write failed: " + done.cause());
                    done.channel().close();
                }
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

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
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            ChannelFuture bound = server.bind(
                new InetSocketAddress("127.0.0.1", 9000));
            bound.sync(); // Main thread chờ kết quả bind.

            Channel parent = bound.channel();
            System.out.println("Listening on 127.0.0.1:9000");
            parent.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Hai Future trong cùng server không có cùng ý nghĩa:** **bound** theo dõi việc bind **parent NioServerSocketChannel**; **writeFuture** trong ReplyHandler theo dõi phản hồi của một **accepted child SocketChannel**. Chúng không được gộp thành “server thành công” mà bỏ qua phạm vi thao tác.

Handler trả lời bất đồng bộ qua **ctx.writeAndFlush(...)**, đi ngược pipeline qua **StringEncoder** để chuyển String thành ByteBuf. Nó không gọi **sync()** hoặc sleep trên EventLoop.

### 8.2. Client: nối các bước bằng listener

**LineFutureClient.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class LineFutureClient {
    static final class ResponseHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Application response: " + response);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("response", new ResponseHandler());
                    }
                });

            ChannelFuture connecting =
                client.connect("127.0.0.1", 9000);

            connecting.addListener((ChannelFutureListener) connected -> {
                if (!connected.isSuccess()) {
                    System.err.println("Connect failed: " + connected.cause());
                    connected.channel().close();
                    return;
                }

                System.out.println("TCP connected");
                ChannelFuture written =
                    connected.channel().writeAndFlush("PING\n");

                written.addListener((ChannelFutureListener) done -> {
                    if (done.isSuccess()) {
                        System.out.println("Local request write completed");
                        // Không phải response/ACK ứng dụng.
                    } else {
                        System.err.println("Write failed: " + done.cause());
                        done.channel().close();
                    }
                });
            });

            // Chỉ main thread đợi Channel đóng.
            connecting.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

Khi mọi bước hoàn tất, client có thể in:

~~~text
TCP connected
Local request write completed
Application response: PONG
~~~

Đây là **log điển hình**, không cam kết tuyệt đối về thứ tự các callback sát nhau. **Application response: PONG** mới cho biết phía client đã nhận và decode một response; cần request ID và authentication nếu giao thức có nhiều request đồng thời hoặc không thể tin mọi response.

**Giới hạn của demo:** chưa có application response timeout. Nếu server giữ socket mở nhưng không phản hồi, main thread có thể chờ lâu. Production cần timeout đọc/idle, TLS, xác thực, request ID, giới hạn message và chính sách đóng tài nguyên.

## 9. ChannelPromise: ai được phép đặt kết quả?

Trong API Netty, **ChannelPromise** đồng thời là **ChannelFuture** để quan sát và **Promise<Void>** cho phép hoàn tất thao tác. Một outbound handler có thể nhận promise trong phương thức **write(...)**:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) throws Exception {
    // ...
}
~~~

Nếu handler **chuyển tiếp thao tác**, phải chuyển nguyên promise:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    // Tầng tiếp theo/transport sẽ hoàn tất promise.
}
~~~

**Sai nghiêm trọng:**

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.trySuccess(); // SAI: có thể báo thành công giả.
}
~~~

**trySuccess()** không chứng minh có I/O hoàn tất. Nếu đánh dấu thành công trước rồi transport báo lỗi, caller có thể bị che khuất lỗi thực. **setSuccess/setFailure** có thể ném exception khi promise đã hoàn tất; **trySuccess/tryFailure** trả false nếu không thể hoàn tất. Dù dùng API nào, phải có **một owner chịu trách nhiệm completion đúng thời điểm**.

### Khi handler từ chối outbound

Nếu một outbound handler quyết định không cho ghi message quá lớn, nó phải:

1. Không chuyển tiếp message xuống transport.
2. **Release** message có reference counting mà nó đang sở hữu.
3. Gọi **promise.tryFailure(cause)** (hoặc phương án hoàn tất lỗi thích hợp) để caller được thông báo.

**Không được nuốt message rồi bỏ quên promise**: caller có thể đợi Future mãi. Và khi **đã chuyển tiếp ctx.write(msg, promise)**, không release message thêm lần nữa chỉ vì Future chưa done.

| Loại | Mục đích |
| --- | --- |
| **ChannelFuture** | Caller quan sát kết quả của thao tác gắn với Channel |
| **ChannelPromise** | Thành phần sở hữu thao tác có quyền hoàn tất kết quả |
| **Promise<Response>** hoặc **CompletableFuture<Response>** do ứng dụng tạo | Theo dõi response nghiệp vụ, hoàn tất khi correlation ID đúng hoặc timeout |

## 10. Kiểm thử ChannelFuture và promise bằng EmbeddedChannel

**EmbeddedChannel** chạy pipeline trong bộ nhớ và cho phép kiểm tra success/failure của thao tác outbound mà không mở socket TCP. Test loại này kiểm tra **logic Future/promise/ownership**, không chứng minh dữ liệu đã được gửi qua kernel hay peer đã nhận.

### 10.1. Outbound handler giới hạn ByteBuf

**RejectLargeWrite.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectLargeWrite extends ChannelOutboundHandlerAdapter {
    private final int maxBytes;

    RejectLargeWrite(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) {
        if (!(msg instanceof ByteBuf)) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IllegalArgumentException(
                "Expected ByteBuf"));
            return;
        }

        ByteBuf buf = (ByteBuf) msg;
        int actualBytes = buf.readableBytes();
        if (actualBytes > maxBytes) {
            ReferenceCountUtil.release(buf);
            promise.tryFailure(new IllegalArgumentException(
                "Too many bytes: " + actualBytes));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

**Lưu ý về ownership:** Trong nhánh từ chối, handler không forward message mà release chính tham chiếu nó sở hữu, sau đó hoàn tất lỗi. Trong nhánh hợp lệ, ownership được chuyển tiếp cùng promise; handler không release nữa. Đây là giới hạn mỗi **write call**, chưa phải giới hạn một application frame có thể chia thành nhiều ByteBuf.

### 10.2. Unit test JUnit 5

**ChannelFutureSemanticsTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ChannelFutureSemanticsTest {
    @Test
    void successfulWriteCompletesFutureAndTransfersOwnership() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new RejectLargeWrite(16));
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        ByteBuf output = null;
        AtomicInteger notified = new AtomicInteger();

        try {
            ChannelFuture future = channel.writeAndFlush(input);
            future.addListener(done -> notified.incrementAndGet());
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertTrue(future.isSuccess());
            assertNull(future.cause());
            assertEquals(1, notified.get());

            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals("PING",
                output.toString(StandardCharsets.UTF_8));
        } finally {
            if (output != null) {
                output.release(); // Test sở hữu buffer đọc từ outbound.
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }

    @Test
    void rejectedWriteFailsFutureAndReleasesByteBuf() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new RejectLargeWrite(3));
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        try {
            ChannelFuture future = channel.writeAndFlush(input);
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertTrue(future.cause() instanceof IllegalArgumentException);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }
}
~~~

Test thứ nhất chứng minh **Future success** và buffer outbound đã được test lấy ownership; test thứ hai chứng minh **Future failure** khi handler tự từ chối message. Chúng **không xác nhận peer thực sự nhận PING**, không đo được TLS handshake hay transport throughput.

Một kiểm thử khác để hiểu pending state có thể dùng **channel.newPromise()**:

~~~java
// Trong ngữ cảnh test có EmbeddedChannel channel:
io.netty.channel.ChannelPromise promise = channel.newPromise();
assertFalse(promise.isDone());
assertFalse(promise.isSuccess());

assertTrue(promise.trySuccess());
assertTrue(promise.isDone());
assertTrue(promise.isSuccess());
assertFalse(promise.tryFailure(
    new IllegalStateException("already completed")));
~~~

Đoạn trên **chủ động hoàn tất một promise test**, không phải kiểm chứng I/O thật; không được dùng cách đó để ép promise của một write đã chuyển giao cho transport thành công giả.

## 11. Timeout, cancel và retry không phải một kết quả duy nhất

Có nhiều phạm vi deadline khác nhau:

| Deadline | Giới hạn thao tác nào? | Cách thực hiện điển hình |
| --- | --- | --- |
| **Connect timeout** | Kết nối TCP chưa hoàn tất | **ChannelOption.CONNECT_TIMEOUT_MILLIS** |
| **Write timeout** | Một thao tác ghi chưa hoàn tất | **WriteTimeoutHandler** theo pipeline |
| **Read/idle timeout** | Kết nối không đọc/ghi trong một khoảng thời gian | **ReadTimeoutHandler/IdleStateHandler** |
| **Application response timeout** | Không có response ứng với request ID | Timer của EventLoop + pending request map |
| **TLS handshake timeout** | Bắt tay TLS quá hạn | Cấu hình/quan sát riêng **SslHandler** |

**Future.await(timeout)** hết hạn chỉ nói caller đã chờ quá hạn; thao tác có thể vẫn pending rồi hoàn tất sau đó.

**future.cancel(...)** là yêu cầu hủy; không phải mọi ChannelFuture/operation đều cho phép hủy. Kể cả khi một thao tác được hủy cục bộ, không có gì bảo đảm phía peer chưa nhận một phần hay toàn bộ dữ liệu. Nếu retry, cần chính sách bảo vệ nghiệp vụ.

### Kịch bản response mất

Client gửi một request có ID 42. WriteFuture success nhưng không thấy response trước deadline. Ít nhất bốn khả năng:

1. Request đã tới server, server xử lý thành công nhưng response mất.
2. Request tới server nhưng business logic từ chối.
3. Server vẫn đang xử lý, chưa có response.
4. Kết nối gặp lỗi sau một số dữ liệu đã đi qua transport.

Từ writeFuture **không đủ thông tin** để phân biệt. Giao thức cần **request ID, timeout, backoff, giới hạn retry và idempotency** khi tác vụ có side effect. Không tự động thực hiện lại chuyển tiền chỉ vì Future của một bước sau đó không được xác nhận.

## 12. ByteBuf ownership và backpressure trong một thao tác bất đồng bộ

### 12.1. Future không giới hạn hàng đợi gửi

Nếu producer tạo 100.000 response/s nhưng client chỉ tiêu thụ 1.000 response/s, các write pending, ByteBuf, promise, listener và outbound queue có thể tăng rất nhanh. **Không blocking** không đồng nghĩa **không tốn bộ nhớ**.

Nguyên tắc:

- Theo dõi **Channel.isWritable()**, **WriteBufferWaterMark** và **channelWritabilityChanged(...)**.
- Giới hạn **số message và số byte đang pending** theo Channel/người dùng.
- Giảm nguồn phát, từ chối hoặc đóng kết nối khi quá tải theo chính sách.
- Không busy-wait hoặc gọi **sync/await** trong EventLoop để chờ writable.
- Theo dõi lỗi ghi, pending byte count, số listener tồn đọng, p95/p99 latency.

**isWritable() không phải ACK từ peer** và không bảo đảm lần write tiếp theo sẽ thành công; đó là tín hiệu cho ứng dụng điều tiết nguồn phát.

### 12.2. Reference counting vẫn cần đúng dù có Future

| Tình huống | Quy tắc sở hữu |
| --- | --- |
| Giao ByteBuf cho **channel.writeAndFlush(buf)** | Chuyển ownership cho outbound pipeline; không release ngay sau lời gọi |
| **SimpleChannelInboundHandler<ByteBuf>** muốn echo | Cần **retain()** nếu inbound handler sẽ auto-release dữ liệu sau callback |
| Outbound handler **forward** msg/promise | Không release msg hoặc tự setSuccess sớm |
| Outbound handler **drop/reject** ByteBuf | Release ownership và hoàn tất promise failure |
| **EmbeddedChannel.readOutbound()** trả ByteBuf | Test trở thành owner và phải release |
| Offload ByteBuf qua executor sau inbound callback | Retain/copy hợp lệ, release khi xong và kiểm soát thứ tự |

Một ChannelFuture không tự tăng reference count cho một bản sao tham chiếu ByteBuf mà ứng dụng giữ. Luôn xác định **ai sở hữu buffer trước và sau lời gọi**.

### 12.3. Listener cũng không được chặn EventLoop

Listener chạy chậm có thể làm tăng độ trễ cho các Channel cùng EventLoop. Không nên dùng Future callback để gọi đồng bộ database, đọc file lớn hoặc sleep. Nếu chuyển nghiệp vụ ra executor, phải giới hạn queue và định nghĩa cách xử lý khi công việc bị từ chối hoặc Channel đã đóng.

## 13. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| **isSuccess=false, cause=null** | Future còn pending | Kiểm tra isDone, dùng listener |
| Có **BlockingOperationException** | Gọi sync/await trên EventLoop | Chuyển sang listener, offload blocking |
| Write success nhưng không có response | Nhầm local write với ACK ứng dụng | Dùng request ID, response timeout |
| Connect success nhưng TLS lỗi | TLS handshake riêng với TCP connect | Theo dõi handshakeFuture |
| WriteFuture pending quá lâu | Chưa flush, handler nuốt promise, queue/transport kẹt | Kiểm tra outbound path và queue |
| Future thành công giả | Handler setSuccess sau khi forward | Chỉ một owner hoàn tất đúng thời điểm |
| Direct memory leak | Handler nuốt ByteBuf không release | Kiểm tra ownership và refCnt |
| Double release | Forward rồi release thêm | Chỉ release khi thật sự còn ownership |
| Client chậm khiến memory tăng | Outstanding writes không giới hạn | Backpressure và giới hạn byte/queue |
| Cancel rồi request vẫn được server xử lý | Hủy cục bộ không thu hồi dữ liệu đã tới peer | Thiết kế cancel/ACK ở tầng ứng dụng |
| EmbeddedChannel PASS nhưng production timeout | Test không chạy socket kernel thật | Thêm integration/load test |

Checklist log: **Channel ID**, loại thao tác (**bind/connect/write/close**), thời gian bắt đầu/kết thúc, trạng thái Future, cause, số byte/message, timeout policy, và **request ID** nếu có response nghiệp vụ. Hạn chế log payload nhạy cảm hoặc logging đồng bộ quá mức trên EventLoop.

## 14. Bài tập thực hành

### Bài tập A — Nhận diện pending/success/failure

Future vừa tạo có **isDone=false**. Hãy giải thích giá trị **isSuccess**, lý do không thể kết luận thất bại, và viết listener phân biệt success/cancel/failure. Nếu listener được thêm sau khi Future đã done, điều gì xảy ra?

### Bài tập B — Ba giai đoạn của kết nối TLS

Vẽ sơ đồ **TCP connectFuture → TLS handshakeFuture → writeFuture → responseFuture**. Giải thích kịch bản TCP connect thành công nhưng TLS handshake lỗi, và kịch bản write thành công nhưng response quá hạn.

### Bài tập C — Sửa handler chặn EventLoop

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    ctx.writeAndFlush("OK\n").sync();
    callBlockingDatabase();
}
~~~

Sửa theo hướng listener và bounded business executor, nêu cách giới hạn số nhiệm vụ, bảo toàn thứ tự response khi cần và xử lý khi Channel đã đóng.

### Bài tập D — Promise và ownership

Viết outbound handler từ chối ByteBuf lớn hơn **64 KiB**. Nhánh hợp lệ phải chuyển **ctx.write(msg, promise)**; nhánh lỗi release ByteBuf và gọi **promise.tryFailure(...)**. Dùng EmbeddedChannel để xác minh cả hai Future và refCnt.

### Bài tập E — Chờ ACK nghiệp vụ

Thiết kế protocol **requestId + command**. Sau khi writeFuture success, client chờ **responseFuture** riêng; gắn timer qua EventLoop và hoàn tất responseFuture khi nhận response có ID khớp. Giải thích vì sao timeout và response đến gần nhau không được làm complete hai lần, và vì sao retry cần idempotency.

### Bài tập F — Client đọc chậm

Server tạo 50.000 response mỗi giây, một client chỉ đọc vài trăm. Thiết kế giới hạn số byte pending với **WriteBufferWaterMark**, **isWritable()**, **channelWritabilityChanged(...)**, queue bounded và chính sách từ chối. Giải thích vì sao tăng số EventLoop hoặc gắn thêm listener không tự giải quyết sự tích tụ buffer.

### Câu hỏi tự đánh giá

1. ChannelFuture biểu diễn kết quả của loại thao tác nào?
2. Tại sao không thể lấy **isSuccess=false** làm bằng chứng thao tác đã lỗi?
3. **isDone** có thể true trong những trạng thái nào?
4. **addListener** khác **await/sync** về chặn luồng thế nào?
5. **sync** ở main thread khác **sync** ở EventLoop nguy hiểm ra sao?
6. Tại sao **flush()** không đại diện cho một Future toàn bộ batch?
7. **closeFuture()** khác **close()** theo trách nhiệm nào?
8. TCP writeFuture success có phải ACK ứng dụng của peer không?
9. TCP connectFuture success đã đồng nghĩa TLS handshake thành công chưa?
10. Vì sao handler không nên **trySuccess** sau **ctx.write(msg,promise)**?
11. Outbound handler nuốt ByteBuf vì lỗi phải xử lý msg và promise ra sao?
12. EmbeddedChannel test được Future success/failure nào, và điều gì vẫn cần socket thật?
13. Vì sao cancel Future không bảo đảm server chưa xử lý một request?
14. Future và backpressure liên hệ ra sao khi client đọc chậm?

**Tiêu chí hoàn thành:** Người học biết phân biệt Future của **bind/connect/write/close**, hiểu phạm vi local completion và giới hạn của nó, xử lý qua listener không chặn EventLoop, chuyển giao **ChannelPromise/ByteBuf** đúng quyền sở hữu và tự kiểm thử hai trạng thái write bằng EmbeddedChannel.

## 15. Tài liệu tra cứu

- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — trạng thái và completion của thao tác Channel.
- **Netty 4.1 — ChannelPromise:** https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html — quyền hoàn tất kết quả trong outbound pipeline.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — callback và các listener dựng sẵn.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — write, flush, close và closeFuture.
- **Netty 4.1 — ChannelOutboundHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandler.html — chuyển tiếp write cùng promise.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử handler trong bộ nhớ.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — handshakeFuture.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html — tín hiệu điều tiết ghi.
