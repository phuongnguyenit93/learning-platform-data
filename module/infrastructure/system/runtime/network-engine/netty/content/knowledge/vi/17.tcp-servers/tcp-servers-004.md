# Nhận, giải mã và phản hồi thông điệp

> **Chương: TCP server**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `ChannelPipeline`, handler, codec và transport TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.  
> Bài học đi theo một request từ lúc TCP server nhận bytes, tách frame, giải mã nội dung, xử lý nghiệp vụ đến khi encode và gửi response. Trọng tâm là phân biệt trách nhiệm của transport, framing, codec và business handler; hiểu chiều inbound/outbound; quản lý Channel lifecycle, lỗi và áp lực ghi.

## 1. Một TCP server Netty làm những việc gì?

Một TCP server cần thực hiện một chuỗi bước có thứ tự:

1. Mở socket lắng nghe tại địa chỉ/port.
2. Chấp nhận kết nối TCP mới.
3. Tạo một `Channel` cho mỗi kết nối đã được accept.
4. Gắn pipeline handler cho Channel đó.
5. Nhận bytes từ socket và tích lũy dữ liệu.
6. Tách bytes thành message theo framing protocol.
7. Decode payload thành kiểu dữ liệu ứng dụng.
8. Xử lý request và tạo response.
9. Encode response thành bytes, thêm framing rồi ghi ra socket.
10. Xử lý timeout, exception, đóng kết nối và shutdown server.

Netty cung cấp các thành phần bất đồng bộ để tổ chức công việc này. Một Channel không cần một thread riêng; nhiều Channel có thể được một `EventLoop` phục vụ.

~~~mermaid
flowchart TD
    A["Client TCP kết nối"] --> B["ServerBootstrap / boss EventLoop"]
    B --> C["Accept và tạo child Channel"]
    C --> D["worker EventLoop + ChannelPipeline"]
    D --> E["Nhận ByteBuf"]
    E --> F["Frame Decoder"]
    F --> G["Message Decoder"]
    G --> H["Business Handler"]
    H --> I["Response Encoder"]
    I --> J["Frame Encoder"]
    J --> K["Outbound bytes / socket"]
~~~

Một lần đọc TCP có thể chứa nhiều message hoặc chỉ một phần message. Vì vậy, server phải có framing decoder trước khi chuyển dữ liệu thành object nghiệp vụ.

## 2. ServerBootstrap, boss group và worker group

`ServerBootstrap` cấu hình server socket và các child Channel được accept.

- **Boss EventLoopGroup:** nhận kết nối mới trên listening Channel.
- **Worker EventLoopGroup:** xử lý I/O của các child Channel sau khi accept.
- **Listening Channel:** đại diện socket server đang bind.
- **Child Channel:** đại diện kết nối TCP cụ thể với một client.
- **ChannelInitializer:** thiết lập pipeline cho từng child Channel.

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new RequestHandler());
        }
    });
~~~

Đoạn code là khung cấu hình tối thiểu; server thực tế cần framing, codec, giới hạn kích thước, lifecycle và xử lý lỗi.

### 2.1. Không phải một thread cho mỗi client

Một `EventLoop` thường gắn với một thread và có thể phục vụ nhiều Channel. Các callback I/O của một Channel thường được thực thi tuần tự trên EventLoop sở hữu Channel đó, giúp đơn giản hóa state theo kết nối.

Điều này có nghĩa:

- Không tạo một thread mới cho mỗi connection.
- Handler không được block EventLoop bằng JDBC, HTTP đồng bộ, file I/O chậm, sleep hoặc chờ Future.
- Một callback nặng có thể làm chậm các Channel khác cùng EventLoop.
- Nếu cần offload công việc, dùng executor có giới hạn và quản lý kết quả quay lại Channel đúng lifecycle.

### 2.2. Các Channel option thường gặp

| Option | Mục đích | Ghi chú |
|---|---|---|
| `SO_BACKLOG` | Hàng đợi kết nối chờ accept | Giá trị thực tế còn phụ thuộc hệ điều hành |
| `TCP_NODELAY` | Tắt Nagle để giảm độ trễ cho write nhỏ | Có thể tăng số segment nhỏ |
| `SO_KEEPALIVE` | Bật TCP keepalive ở hệ điều hành | Không thay application heartbeat/idle timeout |
| `WRITE_BUFFER_WATER_MARK` | Ngưỡng low/high cho outbound buffer | Hỗ trợ phát hiện Channel không writable |
| `AUTO_READ` | Bật/tắt đọc tự động | Có thể dùng trong backpressure có kiểm soát |

Đừng bật mọi option theo một cấu hình mẫu mà không hiểu workload và hành vi của transport.

## 3. Xác định protocol trước khi viết handler

Ví dụ trong bài dùng protocol đơn giản:

~~~text
Frame = [4 byte payload length, big-endian][payload UTF-8]

- Length tính số byte payload, không tính 4 byte header.
- Payload tối đa 64 KiB.
- Mỗi frame chứa một request text.
- Response cũng dùng cùng cấu trúc length-prefix.
~~~

Ví dụ request `"ping"`:

~~~text
00 00 00 04 70 69 6E 67
└─ length=4 ─┘ └─ ping ─┘
~~~

Response `"ACK:ping"`:

~~~text
00 00 00 08 41 43 4B 3A 70 69 6E 67
└─ length=8 ─┘ └──── ACK:ping ─────┘
~~~

Một protocol cần xác định rõ:

- Header layout, byte order và ý nghĩa length;
- Giới hạn frame;
- Charset của payload text;
- Cách biểu diễn lỗi;
- Request/response correlation nếu có nhiều request đồng thời;
- Timeout và quy tắc đóng kết nối;
- Versioning, authentication và TLS nếu cần.

Không để business handler tự đoán ranh giới message từ mỗi lần `channelRead`.

## 4. Pipeline: inbound và outbound đi theo hai chiều

Pipeline là chuỗi handler gắn với một Channel. Cùng một pipeline phục vụ cả inbound và outbound events, nhưng hướng đi khác nhau.

Với protocol length-prefix UTF-8:

~~~text
Thứ tự addLast:
1. frameIn
2. textIn
3. frameOut
4. textOut
5. business
~~~

**Inbound đi từ head đến tail:**

~~~text
Socket
  → frameIn: ByteBuf stream thành từng payload frame
  → textIn: ByteBuf payload thành String
  → business: xử lý từng request
~~~

**Outbound đi từ tail về head:**

~~~text
business
  → textOut: String thành UTF-8 ByteBuf
  → frameOut: thêm length header
  → Socket
~~~

Do outbound đi ngược pipeline, handler được đăng ký sau sẽ được gọi trước. Vì vậy outbound từ business phải gặp **StringEncoder trước**, rồi mới gặp **LengthFieldPrepender**. Danh sách `addLast` đặt `frameOut` trước `textOut`, sau đó đến business:

~~~java
pipeline.addLast("frameIn", frameDecoder);
pipeline.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("frameOut", new LengthFieldPrepender(4));
pipeline.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new RequestHandler());
~~~

Đây là một điểm dễ nhầm khi cấu hình pipeline hai chiều. Nên kiểm thử định dạng bytes outbound thay vì chỉ nhìn tên handler.

### 4.1. ctx.write và channel.write bắt đầu ở đâu?

`ctx.write(msg)` bắt đầu outbound traversal từ context hiện tại và đi về phía head. `channel.write(msg)` bắt đầu từ tail của pipeline. Cách gọi trong business handler ảnh hưởng handler outbound nào được đi qua.

Trong ví dụ, business gọi `ctx.writeAndFlush(response)`; do đó encoder phải nằm **trước business handler** trong pipeline.

## 5. Tách frame trước khi decode text

`StringDecoder` chỉ đổi một `ByteBuf` thành `String`. Nó không xác định ranh giới message TCP.

Pipeline đúng cho protocol của bài:

~~~java
pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        MAX_PAYLOAD_BYTES + 4,
        0, 4, 0, 4
    )
);
pipeline.addLast(
    "textIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
~~~

`LengthFieldBasedFrameDecoder` tích lũy bytes qua nhiều lần đọc, đọc length field và phát từng frame hoàn chỉnh. Nếu một lần nhận chứa ba frame, decoder có thể phát ba payload riêng. Nếu frame chưa đủ, nó giữ phần dư cho lần nhận tiếp.

`StringDecoder` nhận mỗi payload frame và chuyển thành String bằng UTF-8.

### 5.1. Ý nghĩa tham số length decoder

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| `maxFrameLength` | `MAX_PAYLOAD_BYTES + 4` | Giới hạn toàn frame, gồm header |
| `lengthFieldOffset` | 0 | Length bắt đầu ở byte đầu frame |
| `lengthFieldLength` | 4 | Length chiếm 4 byte |
| `lengthAdjustment` | 0 | Length chỉ đếm payload |
| `initialBytesToStrip` | 4 | Bỏ header khỏi frame output |

Nếu layout protocol thay đổi, phải tính lại các tham số. Không lấy `String.length()` làm payload byte length; UTF-8 có ký tự nhiều byte.

### 5.2. Giới hạn inbound trước khi tạo String

Frame decoder phải đặt max size. Điều này ngăn peer gửi header khai báo frame quá lớn khiến server giữ cumulation vô hạn hoặc tạo payload lớn. Tuy nhiên, giới hạn một frame chưa đủ: còn cần quota tổng theo Channel, số request đang xử lý, timeout và memory budget toàn server.

## 6. Cấu hình TCP server hoàn chỉnh

Ví dụ dưới đây dùng Netty 4.1.x và Java 11+. Server bind loopback `127.0.0.1:9000`. Mỗi child Channel có pipeline riêng; server giữ nhóm child Channel để đóng khi shutdown.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class TextTcpServer {
    private static final String HOST = "127.0.0.1";
    private static final int PORT = 9000;

    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int MAX_FRAME_LENGTH = MAX_PAYLOAD_BYTES + 4;
    private static final int MAX_RESPONSE_BYTES = 64 * 1024;

    private static final ChannelGroup CHILD_CHANNELS =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        private long requestSequence;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Handler này được tạo riêng cho mỗi child Channel.
            requestSequence = 0;
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            requestSequence++;

            String response =
                "ACK:" + requestSequence + ":" + request;

            // Giới hạn theo byte UTF-8, không dùng String.length().
            if (ByteBufUtil.utf8Bytes(response) > MAX_RESPONSE_BYTES) {
                response = "ERROR:response-too-large";
            }

            // Outbound ownership được chuyển vào pipeline.
            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Dọn state riêng của kết nối tại đây nếu có.
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: log exception có kiểm soát, không log payload.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        Channel serverChannel = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        CHILD_CHANNELS.add(ch);

                        ch.pipeline()
                            // Inbound framing.
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_LENGTH, 0, 4, 0, 4))
                            // Inbound text decoding.
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound framing: được chạy sau StringEncoder.
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            // Outbound text encoding.
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Business handler ở cuối pipeline.
                            .addLast("business", new RequestHandler());
                    }
                });

            serverChannel = bootstrap.bind(HOST, PORT).sync().channel();

            System.out.println(
                "TCP server listening on " + serverChannel.localAddress()
            );

            // Chờ ở main thread; không chờ đồng bộ trong EventLoop.
            serverChannel.closeFuture().sync();
        } finally {
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }

            // Đóng cả các kết nối đã accept.
            CHILD_CHANNELS.close().awaitUninterruptibly();

            bossGroup.shutdownGracefully().syncUninterruptibly();
            workerGroup.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 6.1. Vì sao giữ ChannelGroup?

Đóng listening Channel chỉ ngừng nhận kết nối mới. Những child Channel đã accept có thể vẫn đang hoạt động. `ChannelGroup` cho phép server đóng các child Channel khi shutdown hoặc khi cần áp dụng chính sách toàn hệ thống.

Trong server lớn, có thể cần thêm drain deadline: ngừng nhận request mới, cho request đang chạy hoàn tất trong thời hạn, sau đó đóng child Channel còn lại.

### 6.2. Handler được tạo riêng theo Channel

`ChannelInitializer` chạy cho từng child Channel và tạo `new RequestHandler()` riêng. Field `requestSequence` vì vậy thuộc một kết nối. Nếu dùng chung một handler có mutable state cho nhiều Channel, phải xử lý thread-safety và phân tách state; không thêm `@Sharable` chỉ để tái sử dụng object.

## 7. Từ bytes đến business request

Luồng inbound của server:

~~~text
TCP socket
  ↓
LengthFieldBasedFrameDecoder
  ↓
ByteBuf payload hoàn chỉnh
  ↓
StringDecoder(UTF-8)
  ↓
String request
  ↓
RequestHandler.channelRead0(...)
~~~

### 7.1. Nhiều frame trong một lần đọc

Nếu TCP deliver ba frame trong một buffer, framing decoder có thể phát ba payload. StringDecoder chuyển từng payload thành String, và business handler được gọi ba lần.

Không giả định một lần `channelRead` của transport chỉ có một request. Business handler nhận message sau framing nên có thể tập trung vào logic ứng dụng.

### 7.2. Một frame bị chia qua nhiều lần đọc

Nếu header hoặc payload chưa đủ, framing decoder giữ cumulation và đợi bytes tiếp theo. Business handler không được nhận một String nửa chừng chỉ vì socket vừa có một chunk.

### 7.3. Không decode text trước framing

Nếu đặt StringDecoder ngay sau socket, chunk có thể chứa nhiều message ghép liền hoặc cắt giữa một ký tự UTF-8 nhiều byte. Vì vậy, framing phải hoàn tất trước khi decode text theo từng message.

## 8. Xử lý request và tạo response

`SimpleChannelInboundHandler<String>` phù hợp khi business handler tiêu thụ String trong callback. Handler chỉ cần:

- Xác thực request theo schema/giới hạn nghiệp vụ;
- Gọi logic nghiệp vụ không blocking;
- Tạo response;
- Gửi response qua outbound pipeline;
- Xử lý lỗi và đóng Channel khi cần.

Ví dụ tối giản:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    if ("ping".equals(request)) {
        ctx.writeAndFlush("pong");
        return;
    }

    ctx.writeAndFlush("ERROR:unknown-command");
}
~~~

String là immutable nên có thể chuyển sang worker thread mà không cần reference counting. Tuy nhiên, queue chứa String vẫn tiêu tốn heap; phải giới hạn queue và kích thước request.

### 8.1. Response phải đúng protocol

Nếu inbound dùng length-prefix, outbound cũng phải thêm length-prefix. Chỉ gọi `ctx.writeAndFlush("pong")` sẽ đúng khi pipeline đã có `StringEncoder` và `LengthFieldPrepender` đúng thứ tự. Nếu thiếu framing encoder, client sẽ không biết response kết thúc ở đâu.

### 8.2. Response có thể lớn hơn request

Không suy ra response luôn nhỏ hơn request. Business có thể tạo response lớn, serialize nested objects hoặc trả dữ liệu từ database. Cần giới hạn byte length outbound trước khi encode và quản lý pending writes.

## 9. ByteBuf ownership trong đường xử lý request

Với pipeline trong ví dụ:

- `LengthFieldBasedFrameDecoder` tạo frame `ByteBuf` có giới hạn.
- `StringDecoder` decode ByteBuf thành String và quản lý input message theo contract của decoder.
- Business handler nhận String, không giữ inbound ByteBuf.
- `StringEncoder` tạo outbound ByteBuf.
- `LengthFieldPrepender` thêm header và chuyển message qua outbound pipeline.
- Transport/Netty quản lý buffer outbound sau khi write được bàn giao.

### 9.1. Không release buffer đã chuyển cho outbound

Sai:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);

ctx.writeAndFlush(response);
response.release(); // Sai: ownership đã chuyển cho pipeline.
~~~

Sau `writeAndFlush(response)`, caller không được dùng hay release buffer đó. Nếu business handler làm việc với String, thường để codec tạo ByteBuf giúp giảm code quản lý ownership thủ công.

### 9.2. Nếu handler nhận ByteBuf trực tiếp

Với `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau callback. Nếu xử lý tại chỗ, không cần release thủ công. Nếu chuyển cho worker sau callback, phải copy hoặc retain một quyền riêng và có cleanup cho task reject/cancel/shutdown.

Với `ChannelInboundHandlerAdapter`, nếu handler tiêu thụ message thì phải release; nếu forward bằng `ctx.fireChannelRead(msg)` thì không release sau handoff.

## 10. EventLoop: xử lý ngắn và không block

Các callback như `channelRead0` chạy trên EventLoop của Channel. Trong đó phù hợp để:

- Kiểm tra cấu trúc request nhỏ;
- Chuyển đổi state nhẹ;
- Ghi response đã sẵn sàng;
- Đăng ký listener cho Future;
- Lập lịch công việc bất đồng bộ.

Không phù hợp để:

- Chạy JDBC đồng bộ;
- Gọi HTTP client blocking;
- Đọc file chậm;
- `Thread.sleep`;
- Chờ `future.sync()` hoặc `await()`;
- Giải nén/parse CPU-heavy không có giới hạn.

Một handler blocking có thể làm chậm tất cả Channel cùng EventLoop, không chỉ client gửi request đó.

### 10.1. Offload công việc nặng bằng bounded executor

Ví dụ khái niệm:

~~~java
private final ThreadPoolExecutor businessPool =
    new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy()
    );

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    try {
        businessPool.execute(() -> {
            final String response;

            try {
                response = service.handle(request);
            } catch (Exception failure) {
                ctx.executor().execute(ctx::close);
                return;
            }

            try {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(response);
                    }
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop đã shutdown; bỏ kết quả của request này.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY");
    }
}
~~~

`service.handle` là công việc ứng dụng. Executor có queue giới hạn; khi quá tải, `RejectedExecutionException` cho phép server áp chính sách reject/backpressure. Không dùng một thread pool có queue vô hạn cho mỗi request.

### 10.2. Giữ thứ tự response khi xử lý song song

Nếu nhiều request cùng Channel được xử lý song song, response có thể hoàn tất khác thứ tự request. Nếu protocol yêu cầu thứ tự, dùng request ID/correlation ID hoặc serialize xử lý theo Channel. Không giả định worker pool hoàn tất task theo thứ tự submit.

### 10.3. Kiểm tra Channel còn sống trước khi gửi kết quả

Worker có thể hoàn tất sau khi client đã disconnect. Khi quay lại EventLoop, kiểm tra `ctx.channel().isActive()` và session/request identity nếu có reconnect. Không ghi response của một request cũ sang một kết nối mới chỉ vì application tái sử dụng một đối tượng session.

## 11. write, flush và ChannelFuture

Netty tách thao tác xếp message vào outbound buffer và đẩy dữ liệu xuống transport:

| API | Ý nghĩa |
|---|---|
| `ctx.write(msg)` | Đưa message vào outbound pipeline/buffer, chưa yêu cầu flush ngay |
| `ctx.flush()` | Flush các message đã được ghi |
| `ctx.writeAndFlush(msg)` | Write rồi flush |
| `channel.isWritable()` | Cho biết outbound buffer còn dưới ngưỡng high watermark |
| `ChannelFuture` | Kết quả bất đồng bộ của thao tác I/O |

### 11.1. Không chờ Future đồng bộ trong handler

Sai:

~~~java
ctx.writeAndFlush(response).sync();
~~~

Nếu gọi trên EventLoop của Channel, chờ đồng bộ có thể block thread cần thực hiện I/O hoàn tất. Dùng listener:

~~~java
ctx.writeAndFlush(response)
   .addListener(future -> {
       if (!future.isSuccess()) {
           ctx.close();
       }
   });
~~~

Hoặc `ChannelFutureListener.CLOSE_ON_FAILURE` khi chính sách là đóng Channel nếu write thất bại.

### 11.2. Khi nào batching write/flush?

Nếu một lần đọc sinh nhiều request và mỗi request có response nhỏ, có thể gọi `ctx.write(response)` cho từng request rồi `ctx.flush()` trong `channelReadComplete`. Cách này có thể giảm số lần flush.

Tuy nhiên, `channelReadComplete` là mốc hoàn thành một đợt đọc, không phải ranh giới business transaction. Với response được tạo từ worker pool sau callback, cần flush khi kết quả sẵn sàng hoặc dùng một cơ chế batching có deadline. Không để response nằm trong outbound buffer vô thời hạn.

## 12. Backpressure: client đọc chậm thì server phải phản ứng

Nếu server ghi nhanh hơn tốc độ client đọc, outbound buffer có thể tăng. Netty cung cấp write buffer watermarks:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
)
~~~

- Khi pending outbound bytes vượt high watermark, Channel có thể trở thành non-writable.
- Khi giảm xuống dưới low watermark, Channel trở lại writable.
- `channelWritabilityChanged` thông báo trạng thái thay đổi.

Ví dụ quan sát:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Tạm dừng producer hoặc giảm tốc độ tạo response.
    } else {
        // Có thể tiếp tục drain bounded outbound queue.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

Watermark không tự giới hạn mọi queue do ứng dụng tạo. Nếu ứng dụng giữ response trong một queue riêng, queue đó cũng phải có max size/bytes.

### 12.1. Tạm dừng đọc khi không thể xử lý thêm

Một chính sách có thể tạm tắt `AUTO_READ` khi outbound quá tải:

~~~java
if (!ctx.channel().isWritable()) {
    ctx.channel().config().setAutoRead(false);
}
~~~

Khi Channel writable trở lại, ứng dụng có thể bật đọc:

~~~java
if (ctx.channel().isWritable()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

Đây là ví dụ đơn giản; production cần tránh nhiều thành phần cùng bật/tắt AUTO_READ không phối hợp. Cần tính cả request đang in-flight, giới hạn pending response và đảm bảo không làm đói các Channel khác.

## 13. Channel lifecycle và xử lý lỗi

Một child Channel thường trải qua:

~~~text
REGISTERED
   ↓
ACTIVE
   ↓
READ / WRITE / Writability changes
   ↓
INACTIVE
   ↓
UNREGISTERED
~~~

Các callback thường gặp:

| Callback | Ý nghĩa |
|---|---|
| `channelRegistered` | Channel được đăng ký vào EventLoop |
| `channelActive` | Kết nối đã active |
| `channelRead` / `channelRead0` | Nhận message inbound |
| `channelReadComplete` | Hoàn tất một đợt đọc |
| `channelWritabilityChanged` | Trạng thái writable thay đổi |
| `exceptionCaught` | Exception được truyền trong pipeline |
| `channelInactive` | Channel không còn active |

### 13.1. Lỗi framing và protocol

Nếu client gửi length vượt giới hạn, `LengthFieldBasedFrameDecoder` có thể ném `TooLongFrameException`. Nếu decoder đặt trước business handler, exception tiếp tục lan trong pipeline đến `exceptionCaught`. Server thường đóng child Channel bị vi phạm protocol.

Không nên log toàn bộ payload để chẩn đoán. Log exception class, connection identifier phù hợp, remote address theo chính sách và metric; tránh lộ thông tin xác thực hoặc dữ liệu cá nhân.

### 13.2. Client disconnect giữa frame

Khi peer đóng socket giữa header/payload, decoder có thể còn cumulation chưa đủ. Server cần dọn Channel state, task pending và retained buffers thuộc ứng dụng khi Channel inactive. Không cố xử lý partial frame như message hoàn chỉnh.

### 13.3. Timeout khác TCP keepalive

`SO_KEEPALIVE` là cơ chế ở tầng TCP/OS và thường có chu kỳ dài tùy hệ điều hành. Nó không thay application idle timeout, request deadline hoặc heartbeat. Nếu protocol cần phát hiện client không hoàn thành frame, đặt deadline cho frame/request cụ thể.

## 14. Client TCP nhỏ để kiểm tra server

Dùng Java Socket để gửi hai frame length-prefixed và đọc hai response. Client này giúp kiểm tra protocol ở mức wire bytes:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class TextTcpClient {
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    private static void writeFrame(
            DataOutputStream out, String text) throws Exception {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Request too large");
        }

        out.writeInt(payload.length);
        out.write(payload);
    }

    private static String readFrame(
            DataInputStream in) throws Exception {
        int length = in.readInt();

        if (length < 1 || length > MAX_PAYLOAD_BYTES) {
            throw new IllegalStateException("Invalid response length");
        }

        byte[] payload = new byte[length];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            // Hai frame được ghi trước một lần flush.
            writeFrame(out, "ping");
            writeFrame(out, "Xin chào 🙂");
            out.flush();

            System.out.println(readFrame(in));
            System.out.println(readFrame(in));
        }
    }
}
~~~

Không dùng `DataOutputStream.writeUTF` cho protocol này: `writeUTF` dùng modified UTF-8 và format length riêng, không tương đương `[4-byte length][UTF-8 bytes]` đã định nghĩa.

Client đọc theo length-prefix; nó không giả định một lần `InputStream.read` trả về đúng một frame.

## 15. Kiểm thử server handler với EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử pipeline mà không cần socket thật. Ví dụ dưới đây kiểm tra một buffer chứa hai request frames, business handler nhận hai request và outbound tạo hai response frames.

### 15.1. Test nhiều request và parse response bytes

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class TcpRequestResponseTest {
    private static final int MAX_PAYLOAD = 1024;

    @Test
    void decodesTwoRequestsAndEncodesTwoResponses() {
        List<String> received = new ArrayList<>();

        SimpleChannelInboundHandler<String> business =
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    received.add(request);
                    ctx.writeAndFlush("ACK:" + request);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD + 4, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            business
        );

        ByteBuf wire = Unpooled.buffer();
        writeFrame(wire, "one");
        writeFrame(wire, "two");

        ByteBuf combinedOutbound = Unpooled.buffer();

        try {
            channel.writeInbound(wire);
            assertEquals(List.of("one", "two"), received);

            // LengthFieldPrepender có thể phát header và payload
            // thành các ByteBuf riêng. Nối lại để kiểm tra wire format.
            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    combinedOutbound.writeBytes(part);
                } finally {
                    part.release();
                }
            }

            List<String> responses = new ArrayList<>();
            while (combinedOutbound.isReadable()) {
                assertTrue(combinedOutbound.readableBytes() >= 4);
                long length = combinedOutbound.readUnsignedInt();

                assertTrue(length <= MAX_PAYLOAD);
                assertTrue(length <= combinedOutbound.readableBytes());

                responses.add(
                    combinedOutbound
                        .readCharSequence(
                            (int) length, StandardCharsets.UTF_8
                        )
                        .toString()
                );
            }

            assertEquals(
                List.of("ACK:one", "ACK:two"),
                responses
            );
        } finally {
            combinedOutbound.release();
            channel.finishAndReleaseAll();
        }
    }

    private static void writeFrame(ByteBuf out, String text) {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(payload.length);
        out.writeBytes(payload);
    }
}
~~~

### 15.2. Vì sao phải release outbound parts?

`channel.readOutbound()` bàn giao từng outbound object cho test. Khi object là `ByteBuf`, test nhận ownership và phải release. `combinedOutbound` là buffer do test cấp phát nên cũng phải release.

`wire` đã được bàn giao vào `EmbeddedChannel.writeInbound`; không release lại từ caller sau handoff. `finishAndReleaseAll` dọn những message còn nằm trong queue của EmbeddedChannel.

### 15.3. Test frame bị chia

Có thể gửi header/payload thành nhiều lần `writeInbound`:

~~~java
@Test
void waitsForTheRestOfAFrame() {
    List<String> received = new ArrayList<>();

    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
        new StringDecoder(StandardCharsets.UTF_8),
        new SimpleChannelInboundHandler<String>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, String msg) {
                received.add(msg);
            }
        }
    );

    try {
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[] {0, 0})
        );
        assertTrue(received.isEmpty());

        channel.writeInbound(
            Unpooled.wrappedBuffer(
                new byte[] {0, 2, 'O', 'K'}
            )
        );
        assertEquals(List.of("OK"), received);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test chứng minh framing decoder giữ phần header chưa đủ và chỉ phát message khi có đủ payload.

### 15.4. Test protocol violation

Thêm test gửi length lớn hơn max frame và xác minh decoder từ chối. Trong integration test, xác minh server đóng child Channel bị lỗi mà listening Channel vẫn hoạt động và tiếp tục accept client khác.

## 16. Vận hành: quan sát đúng tầng

Một TCP server cần metrics phân biệt transport, framing và business:

| Metric | Ý nghĩa |
|---|---|
| Active child Channels | Số kết nối đang hoạt động |
| Accept rate / connection failures | Tình trạng nhận kết nối |
| Inbound bytes và decoded frames | Lưu lượng và số message thực |
| Frame too large / malformed count | Vi phạm protocol |
| Request latency | Thời gian xử lý nghiệp vụ |
| Response write failures | Lỗi ghi outbound |
| Channel non-writable duration | Client đọc chậm hoặc server ghi quá nhanh |
| Pending queue bytes/tasks | Áp lực bộ nhớ và executor |
| EventLoop task latency | Phát hiện callback/blocking quá lâu |
| Disconnect reason / idle timeout | Chất lượng kết nối và hành vi peer |

Không dùng remote address hoặc request ID làm metric label có cardinality vô hạn. Không ghi payload nhạy cảm vào log.

### 16.1. Graceful shutdown

Một trình tự shutdown hợp lý:

1. Ngừng nhận kết nối mới bằng cách đóng listening Channel.
2. Ngừng nhận request mới hoặc đánh dấu server đang drain.
3. Chờ request đang xử lý trong một deadline hữu hạn.
4. Đóng child Channels còn lại.
5. Dừng business executor và dọn task chưa chạy.
6. Gọi `shutdownGracefully` cho boss/worker EventLoopGroup.
7. Quan sát kết quả shutdown và log lỗi còn lại.

Đóng listener mà không đóng child Channels sẽ để kết nối hiện hữu tiếp tục sống. Dừng executor trước khi task đã nhận hoàn tất cũng có thể làm mất response hoặc bỏ sót cleanup.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Một `channelRead` được xem là một request | Mất hoặc gộp message | Framing decoder |
| StringDecoder đứng trước frame decoder | Header lẫn vào text, split Unicode | Framing trước, StringDecoder sau |
| Thiếu LengthFieldPrepender outbound | Client không biết response kết thúc ở đâu | Thêm framing encoder |
| Đặt outbound encoder sai thứ tự | Handler nhận sai kiểu message | Xét chiều tail → head và test wire bytes |
| Block trong `channelRead0` | EventLoop lag, nhiều Channel bị ảnh hưởng | Offload bounded executor |
| Gọi `sync()` trên EventLoop | Deadlock/đóng băng I/O | Future listener |
| Không giới hạn frame | Memory DoS | Max frame, timeout và quota |
| Không quản lý child Channels | Shutdown còn connection | ChannelGroup hoặc registry |
| Không xử lý write failure | Lỗi outbound bị bỏ qua | ChannelFuture listener |
| Queue nghiệp vụ không giới hạn | Heap/direct memory tăng | Bounded queue, reject/backpressure |
| Không kiểm tra Channel active khi task hoàn tất | Ghi response vào connection đã đóng | Quay lại EventLoop và kiểm tra state |
| Dùng handler stateful chung cho nhiều Channel | Race/trộn state | Handler riêng hoặc state map thread-safe |
| Nhầm keepalive với request timeout | Connection treo lâu | Application deadline/idle timeout |
| Test chỉ kiểm tra String handler | Không phát hiện sai framing | Kiểm tra bytes inbound/outbound |

## 18. Bài tập thực hành

### Bài tập 1 — Vẽ pipeline hai chiều

Với `LengthFieldBasedFrameDecoder`, `StringDecoder`, `LengthFieldPrepender`, `StringEncoder` và business handler, vẽ thứ tự addLast và đường đi inbound/outbound. Giải thích tại sao outbound đi ngược.

### Bài tập 2 — Xử lý nhiều request

Một lần TCP read chứa ba request frames. Mô tả số lần framing decoder emit, số lần business handler nhận request và số response được tạo. Vì sao không dựa vào số lần socket read?

### Bài tập 3 — Thiết kế ServerBootstrap

Viết server bind loopback, cấu hình boss/worker, backlog, TCP_NODELAY, child initializer và shutdown. Giải thích nhiệm vụ của listening Channel và child Channel.

### Bài tập 4 — Giới hạn payload

Cấu hình max payload 64 KiB cho protocol 4-byte length-prefix. Nêu vì sao maxFrameLength phải cộng header, và server cần xử lý ra sao khi nhận length vượt giới hạn.

### Bài tập 5 — ByteBuf ownership

Nếu business handler nhận String thì ai quản lý ByteBuf inbound? Nếu đổi handler sang nhận ByteBuf, phân biệt SimpleChannelInboundHandler auto-release và ChannelInboundHandlerAdapter manual release. Sau writeAndFlush có được release outbound buffer không?

### Bài tập 6 — Offload nghiệp vụ

Một request cần gọi dịch vụ blocking. Thiết kế bounded worker pool, xử lý queue reject, trả kết quả về EventLoop và kiểm tra Channel active. Nêu cách giữ thứ tự response khi nhiều request chạy song song.

### Bài tập 7 — Backpressure

Client đọc rất chậm, Channel trở thành non-writable. Thiết kế chính sách giới hạn pending response, tạm dừng producer hoặc AUTO_READ, và tiếp tục xử lý khi writable trở lại.

### Bài tập 8 — Lifecycle

Client disconnect giữa frame. Nêu callback nào được gọi, cumulation được quản lý ra sao, task đang chạy cần cleanup gì và server có cần đóng listening Channel không.

### Bài tập 9 — Kiểm thử EmbeddedChannel

Viết test một inbound ByteBuf chứa hai frames, business nhận hai request và outbound tạo hai response frames. Ghép các ByteBuf outbound để kiểm tra length-prefix và payload.

### Bài tập 10 — Integration test

Dùng Java Socket gửi hai frame trong một lần flush, đọc hai response. Bổ sung test client gửi frame quá lớn, disconnect sớm, slow reader và server shutdown trong lúc có kết nối.

## 19. Checklist trước khi đưa TCP server vào vận hành

- [ ] Dùng `ServerBootstrap` và tách boss/worker EventLoopGroup đúng vai trò.
- [ ] Listening Channel và child Channels có lifecycle riêng.
- [ ] Mỗi child Channel được cài pipeline phù hợp.
- [ ] Framing decoder đứng trước String/JSON/protocol decoder.
- [ ] Max frame và byte length được kiểm tra trước xử lý payload.
- [ ] Hiểu một read có thể chứa nhiều frame hoặc một phần frame.
- [ ] Outbound encoder đúng thứ tự theo chiều tail → head.
- [ ] Business handler xử lý nhanh và không block EventLoop.
- [ ] Công việc blocking dùng bounded executor, có chính sách reject/cancel.
- [ ] Future I/O được xử lý bất đồng bộ; không gọi sync trong EventLoop.
- [ ] ByteBuf ownership rõ ràng, không release sau khi handoff.
- [ ] Response có giới hạn kích thước và write failure handling.
- [ ] Watermarks, writable state và application queues có backpressure.
- [ ] Exception/protocol violation chỉ ảnh hưởng child Channel phù hợp.
- [ ] ChannelInactive dọn state, task và buffer thuộc ứng dụng.
- [ ] Shutdown đóng listener, child Channels, executor và EventLoopGroup.
- [ ] EmbeddedChannel kiểm tra framing, codec và response bytes.
- [ ] Integration test xác minh TCP thật, fragmentation, coalescing, disconnect và slow reader.

**Kết luận:** Một TCP server Netty đáng tin cậy tổ chức rõ từng bước: accept kết nối, nhận byte stream, tách frame, decode payload, xử lý request, encode response và ghi bất đồng bộ. `ServerBootstrap` cùng boss/worker EventLoopGroup quản lý transport; `ChannelPipeline` kết hợp framing và message codec; business handler giữ callback ngắn, xử lý lỗi và phản hồi qua Future. Khi quản lý đúng lifecycle, ByteBuf ownership, backpressure và shutdown, server có thể xử lý nhiều client đồng thời mà không phụ thuộc vào ranh giới TCP read/write.
