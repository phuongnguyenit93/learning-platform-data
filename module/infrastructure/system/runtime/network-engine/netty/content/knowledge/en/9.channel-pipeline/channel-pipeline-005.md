# ChannelHandlerContext và chuyển tiếp sự kiện

> **Chương:** Pipeline  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Vị trí của từng handler trong ChannelPipeline, quy tắc chuyển sự kiện inbound/outbound và cách sử dụng ChannelHandlerContext đúng quyền sở hữu.

Trong Netty, **ChannelPipeline** tổ chức quá trình nhận dữ liệu, giải mã, xử lý và gửi phản hồi thành một chuỗi **ChannelHandler**. Mỗi handler được gắn với một **ChannelHandlerContext** (thường gọi tắt là **ctx**). Context không chỉ cung cấp đường truy cập Channel hoặc pipeline: nó còn xác định **điểm bắt đầu truyền sự kiện**. Cùng một thông điệp nhưng gọi **ctx.writeAndFlush(...)** hay **ctx.channel().writeAndFlush(...)** có thể dẫn đến đường đi qua các outbound handler khác nhau.

Bài học thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**, tập trung xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP. Những quy tắc chuyển tiếp cũng liên quan trực tiếp đến **ByteBuf/reference counting**, **backpressure**, **TLS**, kiểm thử **EmbeddedChannel** và yêu cầu không chặn EventLoop.

**Mục tiêu:** Sau bài học, người học có thể giải thích chính xác vai trò của ChannelHandlerContext, tự vẽ hướng đi của sự kiện, chuyển tiếp sự kiện không làm rò rỉ ByteBuf, chọn điểm phát outbound sao cho encoder được chạy, xử lý lỗi đúng đường và viết test kiểm tra luồng sự kiện.

## 1. Channel, ChannelPipeline, ChannelHandler và ChannelHandlerContext

Một **Channel** đại diện cho một đầu I/O, ví dụ một kết nối TCP hoặc một socket UDP. Mỗi Channel có một **ChannelPipeline** của riêng mình. Khi thêm một handler vào pipeline, Netty tạo một **ChannelHandlerContext** gắn với vị trí của handler đó trong chuỗi.

| Đối tượng | Vai trò | Ví dụ API |
| --- | --- | --- |
| **Channel** | Đại diện kết nối hoặc socket, cung cấp thao tác I/O bất đồng bộ | **channel.writeAndFlush(msg)**, **channel.close()** |
| **ChannelPipeline** | Danh sách handler có thứ tự và các đường truyền sự kiện | **pipeline.addLast(...)**, **pipeline.fireChannelRead(...)** |
| **ChannelHandler** | Triển khai một trách nhiệm xử lý | Frame decoder, String encoder, auth handler |
| **ChannelHandlerContext** | Gắn **một handler cụ thể** vào **một vị trí** trong pipeline; cho phép truyền sự kiện từ vị trí đó | **ctx.fireChannelRead(msg)**, **ctx.write(msg)** |
| **EventLoop / EventExecutor** | Nơi thực thi callback của Channel hoặc handler | **channel.eventLoop()**, **ctx.executor()** |

Có thể hình dung mỗi context như một mắt xích trong danh sách liên kết hai chiều:

~~~text
Channel A
  |
  +-- ChannelPipeline
       HEAD
         |
       ctx("frame")    -> LineBasedFrameDecoder
         |
       ctx("decode")   -> StringDecoder
         |
       ctx("encode")   -> StringEncoder
         |
       ctx("audit")    -> AuditHandler
         |
       ctx("business") -> BusinessHandler
         |
       TAIL
~~~

Netty có các context nội bộ ở **Head** (gần transport) và **Tail** (cuối pipeline inbound). Chúng thường không được thêm trực tiếp bằng mã ứng dụng.

**Pipeline thuộc Channel, không phải toàn bộ EventLoopGroup.** Một EventLoop có thể phục vụ nhiều Channel, nhưng mỗi Channel có chuỗi context riêng. Một handler instance có thể được chia sẻ giữa các pipeline **chỉ khi nó an toàn để chia sẻ**, ví dụ handler không giữ state thay đổi theo kết nối và được thiết kế **@Sharable** đúng cách. Handler có state riêng thường nên tạo mới trong **ChannelInitializer.initChannel(...)**.

### Các thông tin và thao tác ctx cung cấp

~~~java
Channel channel = ctx.channel();             // Channel sở hữu pipeline.
ChannelPipeline pipeline = ctx.pipeline();   // Pipeline của Channel.
EventExecutor executor = ctx.executor();     // Executor dành cho context.
String handlerName = ctx.name();             // Tên đã đăng ký.
ChannelHandler handler = ctx.handler();      // Handler tương ứng.
ByteBufAllocator allocator = ctx.alloc();    // Công cụ cấp phát ByteBuf.
~~~

Đoạn ngắn này minh họa API và cần các kiểu/import tương ứng của Netty. **ctx.executor()** thường là Channel EventLoop khi không gắn executor riêng; nếu handler được thêm bằng một **EventExecutorGroup**, executor của nó có thể khác **channel.eventLoop()**.

## 2. Hướng truyền sự kiện: inbound đi về Tail, outbound đi về Head

Netty phân biệt hai nhóm sự kiện:

- **Inbound**: dữ liệu nhận được, Channel active/inactive, hoàn tất đọc, tín hiệu user event, thay đổi khả năng ghi và các sự kiện được phát tiếp vào pipeline. Inbound đi từ **Head về Tail**, chỉ ghé các handler xử lý inbound.
- **Outbound**: write, flush, connect, bind, disconnect, close, deregister và yêu cầu read. Outbound đi ngược từ vị trí gọi về **Head**, chỉ ghé các handler xử lý outbound.

~~~mermaid
flowchart LR
    H["HEAD / transport"] -->|"inbound: channelRead"| A["FrameDecoder"]
    A --> B["StringDecoder"]
    B --> C["AuditHandler"]
    C --> D["BusinessHandler"]
    D -->|"outbound: writeAndFlush"| C
    C --> E["StringEncoder"]
    E --> H
~~~

Sơ đồ cho thấy hướng logic; thứ tự đặt encoder trong pipeline thực tế phải đúng như ví dụ ở mục 1: encoder đứng **trước** handler gọi **ctx.writeAndFlush**, để outbound từ handler đi ngược qua encoder về Head.

### Inbound thường gặp

| Sự kiện | Handler thường quan sát ở | Lệnh chuyển tiếp |
| --- | --- | --- |
| Channel đã được đăng ký | **channelRegistered** | **ctx.fireChannelRegistered()** |
| Channel active | **channelActive** | **ctx.fireChannelActive()** |
| Nhận thông điệp | **channelRead** | **ctx.fireChannelRead(msg)** |
| Kết thúc một đợt đọc | **channelReadComplete** | **ctx.fireChannelReadComplete()** |
| Channel chuyển inactive | **channelInactive** | **ctx.fireChannelInactive()** |
| Sự kiện tùy chỉnh | **userEventTriggered** | **ctx.fireUserEventTriggered(event)** |
| Khả năng ghi đổi trạng thái | **channelWritabilityChanged** | **ctx.fireChannelWritabilityChanged()** |
| Ngoại lệ được lan truyền | **exceptionCaught** | **ctx.fireExceptionCaught(cause)** |

Danh sách trên nêu các phương thức thông dụng, không có nghĩa mọi handler đều phải tự ghi chúng. **ChannelInboundHandlerAdapter** đã có cách chuyển tiếp mặc định cho nhiều callback; nếu bạn override một callback và muốn downstream cũng nhận sự kiện, hãy gọi **super...** hoặc phương thức **ctx.fire...** tương ứng.

### Outbound thường gặp

| Thao tác | Phương thức từ context | Ngữ nghĩa |
| --- | --- | --- |
| Ghi thông điệp | **ctx.write(msg)** | Truyền lệnh write về phía Head qua outbound handler phía trước |
| Yêu cầu flush | **ctx.flush()** | Truyền lệnh flush về phía Head |
| Ghi rồi flush | **ctx.writeAndFlush(msg)** | Gửi kết hợp write + flush, trả về ChannelFuture |
| Đóng Channel | **ctx.close()** | Truyền close về phía Head |
| Yêu cầu đọc | **ctx.read()** | Outbound operation yêu cầu đọc khi phù hợp với cấu hình |
| Kết nối | **ctx.connect(address)** | Điều phối thao tác connect theo đường outbound |

Một outbound handler thường nhận **ChannelPromise** đi kèm lệnh write. Phải chuyển tiếp **chính promise đó** khi không tự hoàn thành thao tác; nếu quên, caller có thể chờ một Future không được hoàn tất.

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    // Có thể quan sát message, gắn metric hoặc biến đổi theo hợp đồng.
    ctx.write(msg, promise); // Tiếp tục tới outbound handler trước nó.
}
~~~

**write** và **flush** là hai thao tác riêng; **writeAndFlush** kết hợp cả hai. Một handler chỉ **ctx.write(msg)** mà không có flush phù hợp có thể khiến dữ liệu tiếp tục chờ trong outbound buffer.

## 3. ctx.fireChannelRead() và việc chuyển tiếp inbound

Một handler inbound có hai lựa chọn quan trọng:

1. **Chuyển tiếp**: nó không tiêu thụ thông điệp cuối cùng, gọi **ctx.fireChannelRead(msg)** để handler inbound **phía sau** tiếp tục xử lý.
2. **Tiêu thụ**: nó xử lý xong thông điệp và giữ/trả kết quả theo giao thức; không buộc phải chuyển tiếp. Nhưng nếu thông điệp dùng reference counting, nó phải giải phóng hoặc bàn giao đúng quyền sở hữu.

Ví dụ handler chỉ ghi metric:

~~~java
final class ReadCounter extends ChannelInboundHandlerAdapter {
    private long readEvents;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        readEvents++;
        ctx.fireChannelRead(msg); // Bàn giao msg cho downstream.
    }
}
~~~

Trong pipeline bình thường, **readEvents** được cập nhật trên executor của context. Nếu cùng một instance ReadCounter bị đưa vào nhiều pipeline, trạng thái có thể bị dùng đồng thời; vì vậy handler có trường đếm riêng kết nối **không được chia sẻ tùy ý**.

### Quên fireChannelRead gây chuyện gì?

~~~java
// SAI nếu mục đích là chỉ quan sát và cho downstream xử lý.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("Nhận " + msg);
    // Không gọi ctx.fireChannelRead(msg).
    // Handler phía sau sẽ không nhận được msg này.
}
~~~

Nếu **msg** là ByteBuf và handler không chuyển tiếp, không đưa nó outbound cũng không release, ứng dụng có thể rò rỉ bộ nhớ. Điều cần sửa phụ thuộc mục đích:

~~~java
// 1) Chỉ quan sát: chuyển quyền sở hữu cho handler tiếp theo.
ctx.fireChannelRead(msg);

// 2) Chủ động tiêu thụ một ByteBuf: xử lý rồi release đúng một lần.
try {
    process((ByteBuf) msg);
} finally {
    ReferenceCountUtil.release(msg);
}
~~~

Hai ví dụ là **hai đường xử lý thay thế**, không được thực hiện nối tiếp trên cùng tham chiếu. Sau khi **ctx.fireChannelRead(msg)**, handler không nên tự release thông điệp vừa bàn giao.

### Chuyển tiếp readComplete, active và inactive

Khi override một sự kiện khác như **channelActive** hoặc **channelReadComplete**, callback của handler có thể cần làm việc riêng rồi truyền tiếp sự kiện:

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // Khởi tạo logic phiên nếu cần.
    ctx.fireChannelActive();
}

@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    // Nếu đã gom nhiều ctx.write(...), có thể chọn flush ở đây.
    ctx.fireChannelReadComplete();
}
~~~

Không nên giả định **channelReadComplete** tương ứng việc nhận đủ một request nghiệp vụ: nó là ranh giới một đợt đọc/dispatch của transport. Với TCP, request có thể bị chia thành nhiều đợt đọc hoặc nhiều request nằm chung trong một đợt. **Frame decoder** là thành phần xác định ranh giới thông điệp.

## 4. ctx.writeAndFlush khác channel.writeAndFlush ở điểm bắt đầu

Đây là phần quan trọng nhất của ChannelHandlerContext.

Giả sử pipeline theo thứ tự từ Head tới Tail:

~~~text
HEAD
  -> frameDecoder    (inbound)
  -> stringDecoder   (inbound)
  -> stringEncoder   (outbound)
  -> auditHandler    (duplex)
  -> businessHandler (inbound)
TAIL
~~~

Khi **businessHandler** gọi:

~~~java
ctx.writeAndFlush("echo: hello\n");
~~~

Outbound bắt đầu tìm handler outbound từ context của **businessHandler** về **Head**:

~~~text
businessHandler.ctx
    -> auditHandler.write(String)
    -> stringEncoder.write(String -> ByteBuf)
    -> HEAD / socket
~~~

Trái lại, **ctx.channel().writeAndFlush(msg)** bắt đầu từ **Tail**, nên có thể đi qua **cả những outbound handler nằm phía sau context hiện tại**. **ctx.pipeline().writeAndFlush(msg)** cũng bắt đầu từ Tail.

| API | Điểm bắt đầu | Điều cần nhớ |
| --- | --- | --- |
| **ctx.fireChannelRead(msg)** | Ngay sau context hiện tại, về Tail | Bỏ qua inbound handler ở phía trước |
| **ctx.pipeline().fireChannelRead(msg)** | Từ Head của pipeline | Có thể chạy lại các decoder/handler từ đầu; không dùng thay fire từ ctx nếu không có chủ đích |
| **ctx.writeAndFlush(msg)** | Context hiện tại, tìm outbound handler trước nó | Bỏ qua outbound handler nằm phía sau |
| **ctx.channel().writeAndFlush(msg)** | Từ Tail, về Head | Duyệt toàn bộ đường outbound phù hợp |
| **ctx.pipeline().writeAndFlush(msg)** | Từ Tail, về Head | Gần giống cách viết từ Channel |
| **ctx.write(msg, promise)** | Context hiện tại, tìm outbound handler trước nó | Giữ nguyên promise khi forward trong outbound handler |

### Sai vị trí encoder

Giả sử bạn bố trí:

~~~text
HEAD -> businessHandler -> stringEncoder -> TAIL
~~~

Nếu **businessHandler** gọi **ctx.writeAndFlush("hi\n")**, sự kiện đi **ngược** về Head và **bỏ qua stringEncoder** nằm phía sau. Khi chạy với socket TCP thật, dữ liệu String không có encoder phù hợp có thể gây lỗi outbound. Trong **EmbeddedChannel**, đôi khi bạn chỉ nhìn thấy String thô ở outbound queue, vì EmbeddedChannel không phải socket transport thật.

**Cách sửa:** đặt **stringEncoder trước businessHandler** hoặc phát write từ Channel/pipeline để bắt đầu từ Tail nếu thực sự cần đi qua toàn chuỗi. Cách ưu tiên trong đa số pipeline là **sắp xếp handler đúng thứ tự** và dùng **ctx.writeAndFlush** để đường đi rõ ràng.

### Lỗi đệ quy trong outbound handler

Nếu đang override **ChannelOutboundHandler.write(...)** và chỉ muốn chuyển lệnh ghi tới handler outbound phía trước, dùng **ctx.write(msg, promise)**. Không thay bằng **ctx.channel().write(msg)** một cách máy móc: lệnh từ Channel bắt đầu lại ở Tail và có thể đi qua chính handler này, dẫn đến ghi lặp hoặc đệ quy.

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    // ĐÚNG: chuyển tiếp về phía Head, không quay lại chính handler.
    ctx.write(msg, promise);
}
~~~

**Quy tắc định tuyến:** Inbound dùng nhóm **ctx.fire...** để tiến về Tail; outbound handler dùng nhóm **ctx.write/flush/close...** để tiến về Head. Các API **Channel/Pipeline** thường khởi đầu từ một đầu của pipeline, không nhất thiết từ vị trí handler hiện tại.

## 5. Ví dụ TCP echo: hai hướng chuyển tiếp sự kiện trong cùng pipeline

Ví dụ sau sử dụng API **Netty 4.1.x** và Java. Với dự án thực hành, có thể dùng các module Netty tương ứng hoặc dependency **io.netty:netty-all** cùng một phiên bản thuộc nhánh 4.1.x được bảo trì.

Server nhận các dòng UTF-8 và trả lại dòng có tiền tố **echo: **. Pipeline gồm một handler duplex **AuditHandler** để quan sát cả inbound lẫn outbound, và một **EchoHandler** chỉ tiêu thụ String inbound.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ContextPropagationEchoServer {
    static final class AuditHandler extends ChannelDuplexHandler {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            System.out.println("audit inbound: " + msg);
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            System.out.println("audit outbound: " + msg);
            ctx.write(msg, promise);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Audit không xử lý lỗi cuối cùng, nên chuyển tiếp.
            ctx.fireExceptionCaught(cause);
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // ctx nằm sau encoder và audit trong pipeline:
            // echo.ctx -> audit.write -> stringEncoder -> HEAD.
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println("write failed: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("business failed: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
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
                            .addLast("audit", new AuditHandler())
                            .addLast("echo", new EchoHandler());
                    }
                });

            // Chỉ main chờ bind/close, không chờ trong I/O handler.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("TCP echo: 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Mở terminal khác và chạy **nc 127.0.0.1 8080** (nếu đã cài netcat). Nhập **xin chao** và nhấn Enter. Client nhận **echo: xin chao**; server ghi log:

~~~text
audit inbound: xin chao
audit outbound: echo: xin chao
~~~

### Giải thích đường đi từng bước

1. **Head** nhận dữ liệu ByteBuf từ socket TCP.
2. **LineBasedFrameDecoder** đợi dấu xuống dòng, tách frame và giới hạn độ dài 4.096 byte. TCP là dòng byte nên một dòng có thể đến bằng nhiều lần đọc.
3. **StringDecoder** biến frame ByteBuf thành String. **StringEncoder** được bỏ qua trên đường inbound vì nó là outbound handler.
4. **AuditHandler.channelRead** quan sát String rồi gọi **ctx.fireChannelRead(msg)** để chuyển đến **EchoHandler**.
5. **EchoHandler.channelRead0** nhận String, tiêu thụ yêu cầu và gọi **ctx.writeAndFlush** với phản hồi.
6. Đường outbound đi qua **AuditHandler.write**, rồi **StringEncoder** trước khi tới Head/socket.
7. **ChannelFutureListener** phát hiện lỗi ghi mà không dùng **sync()/await()** trong EventLoop.

**Lưu ý:** **StringEncoder** không tự thêm ký tự newline. EchoHandler thêm **"\n"** vào phản hồi vì giao thức của bài thực hành dùng dòng làm ranh giới thông điệp. **LineBasedFrameDecoder** loại bỏ dấu phân cách khỏi frame được chuyển xuống StringDecoder theo cấu hình mặc định.

**System.out.println** được dùng để dễ quan sát khi học; trong server có tải lớn, log đồng bộ trên EventLoop có thể làm chậm các Channel cùng luồng. Hãy dùng logging/metric có kiểm soát và giới hạn lượng dữ liệu được ghi.

### Vì sao AuditHandler không cần @Sharable?

Trong ví dụ, **new AuditHandler()** chạy bên trong **ChannelInitializer.initChannel**, nên mỗi Channel con có một instance riêng. Điều này không bắt buộc với handler thuần quan sát, nhưng giúp tránh nhầm lẫn về state. Nếu một handler có trường **Map**, **StringBuilder** hoặc bộ đếm phiên, không được dùng cùng một instance giữa nhiều Channel trừ khi đã thiết kế đồng bộ và đánh dấu **@Sharable** đúng cách.

## 6. SimpleChannelInboundHandler và quyền sở hữu thông điệp

**ChannelInboundHandlerAdapter** nhận đối tượng **Object msg**, không tự động release mọi thông điệp mà bạn tiêu thụ. Ngược lại, **SimpleChannelInboundHandler<T>** mặc định có **autoRelease=true** cho thông điệp khớp kiểu **T** mà nó xử lý.

Với **String**, không có tham chiếu Netty cần release. Nhưng với **ByteBuf** hoặc **DatagramPacket** có nội dung reference-counted, khác biệt này cực kỳ quan trọng.

| Cách handler xử lý msg | Quy tắc sở hữu cần áp dụng |
| --- | --- |
| **ctx.fireChannelRead(msg)** từ ChannelInboundHandlerAdapter | Bàn giao msg cho downstream; không release cùng tham chiếu |
| Handler adapter tiêu thụ một ByteBuf | **ReferenceCountUtil.release(msg)** đúng một lần nếu không chuyển giao |
| SimpleChannelInboundHandler<ByteBuf> tiêu thụ msg | Mặc định **autoRelease** sau khi channelRead0 kết thúc |
| SimpleChannelInboundHandler<ByteBuf> cần forward chính msg | **retain** một tham chiếu cho downstream trước khi auto-release chạy |
| Handler giữ msg để xử lý bất đồng bộ sau callback | **retain** hoặc sao chép dữ liệu; release đúng quyền sở hữu khi hoàn tất |
| Handler chuyển ByteBuf sang outbound | Quy ước rõ nhánh outbound sở hữu tham chiếu nào; tránh release hai lần |

### Chuyển tiếp từ SimpleChannelInboundHandler<ByteBuf>

~~~java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Tạo một tham chiếu còn sống cho downstream.
        // Handler này vẫn auto-release tham chiếu ban đầu.
        ctx.fireChannelRead(msg.retain());
    }
};
~~~

Mã này không có nghĩa tạo một bản sao độc lập của vùng nhớ; **retain() tăng reference count** cho cùng buffer. Nếu downstream giữ buffer sau callback, downstream phải quyết định thời điểm release hoặc bàn giao tiếp. Trường hợp cần bản sao không chia sẻ dữ liệu, xem xét **copy()** và chịu trách nhiệm giải phóng bản sao đó.

### Echo ByteBuf và tự động release

~~~java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Auto-release của handler sẽ giải phóng tham chiếu msg.
        // Đường outbound nhận một tham chiếu mới được giữ.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }
};
~~~

**Không gọi msg.release() thêm lần nữa** sau lệnh trên: handler đã auto-release msg. Ngược lại, nếu outbound nhận buffer đã bị release mà không giữ tham chiếu, Netty có thể ném **IllegalReferenceCountException**.

Đối với decoder như **ByteToMessageDecoder**, Netty có quy tắc riêng về cumulation và release của buffer đầu vào. Không tự release vùng nhớ đang được decoder quản lý trái hợp đồng của API. Khi triển khai codec mới, cần kiểm thử fragmentation, decoder lỗi và reference count.

## 7. Chuyển tiếp exception, sự kiện tùy chỉnh và phản hồi lỗi

**exceptionCaught** nhận ngoại lệ được lan truyền tới vị trí handler. Nó có thể xử lý xong lỗi, quyết định đóng Channel, hoặc chuyển tiếp tới handler tiếp theo:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Audit log / metric, chưa quyết định kết thúc phiên.
    ctx.fireExceptionCaught(cause);
}
~~~

Nếu handler muốn **xử lý cuối cùng**, nó có thể log, trả lỗi giao thức khi an toàn rồi **ctx.close()**. Không nên chuyển tiếp cùng lỗi sau khi đã hoàn tất xử lý nếu điều đó khiến nhiều handler cùng log/đóng hoặc gửi phản hồi trùng.

**exceptionCaught truyền về phía handler sau**, tương tự đường phát inbound. Tuy nhiên, **lỗi ChannelFuture** từ connect, bind, write hoặc close **không được bảo đảm sẽ tự xuất hiện trong exceptionCaught**. Mỗi Future cần được quan sát ở chính thao tác của nó:

~~~java
ctx.writeAndFlush("response\n").addListener(
    (ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            System.err.println("Outbound error: " + future.cause());
            future.channel().close();
        }
    });
~~~

Một **ChannelFuture** báo ghi thành công không chứng minh bên kia đã đọc hoặc xử lý phản hồi nghiệp vụ; cần ACK/correlation ID ở giao thức ứng dụng nếu phải xác nhận.

### Sự kiện do ứng dụng phát

Một handler có thể phát sự kiện riêng, ví dụ một sự kiện xác thực hoàn tất. Ví dụ tạo class đại diện cho sự kiện:

~~~java
final class AuthenticationSucceeded {
    final String principal;

    AuthenticationSucceeded(String principal) {
        this.principal = principal;
    }
}
~~~

Handler đã xác thực có thể gọi:

~~~java
ctx.fireUserEventTriggered(new AuthenticationSucceeded("user-42"));
~~~

Một handler phía sau nhận qua **userEventTriggered**:

~~~java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event instanceof AuthenticationSucceeded) {
        AuthenticationSucceeded auth = (AuthenticationSucceeded) event;
        System.out.println("Authenticated: " + auth.principal);
    }
    ctx.fireUserEventTriggered(event);
}
~~~

Đoạn minh họa nằm trong các handler được cài vào pipeline phù hợp, không phải chương trình chạy độc lập. Sự kiện tùy chỉnh cũng đi **về phía Tail** khi dùng **ctx.fireUserEventTriggered**. Khi phát sự kiện có mang ByteBuf/reference-counted object, phải thiết kế ownership giống thông điệp inbound; không phát lại từ Head hoặc retain một cách tùy tiện.

## 8. Context executor và luồng chạy callback

Một **EventLoop** có thể phục vụ nhiều Channel. Khi pipeline chỉ dùng executor mặc định, callback của handler thường chạy trên EventLoop gắn với Channel đó. Nhưng Netty cho phép gắn handler với **DefaultEventExecutorGroup**:

~~~java
// Khởi tạo group một lần ở vòng đời server và shutdown khi dừng.
// DefaultEventExecutorGroup businessExecutor =
//     new DefaultEventExecutorGroup(8);

// Thêm handler nghiệp vụ với executor riêng:
// ch.pipeline().addLast(businessExecutor, "business", new BusinessHandler());
~~~

Lúc này:

- **ctx.channel().eventLoop()** là EventLoop I/O của Channel.
- **ctx.executor()** là executor của chính context; có thể không phải EventLoop I/O.
- **ctx.fireChannelRead(msg)** điều phối sự kiện tới handler inbound tiếp theo, dùng executor của context đích khi cần.
- **ctx.write(msg)** đi ngược qua outbound context phù hợp; không được giả định mọi callback chạy ở cùng một thread nếu pipeline có nhiều executor.

Khi một callback từ thread khác cần cập nhật state riêng của một handler, nên đưa task vào **ctx.executor()** của handler sở hữu state:

~~~java
// Đoạn ngắn trong handler đang sở hữu state.
// Ví dụ state.sessionCounter chỉ được sửa ở ctx.executor().
Runnable update = () -> state.incrementSessionCounter();

if (ctx.executor().inEventLoop()) {
    update.run();
} else {
    ctx.executor().execute(update);
}
~~~

**state** là đối tượng minh họa do ứng dụng quản lý. Không để external thread đọc/ghi trực tiếp một HashMap hay ByteBuf mà handler đang dùng nếu chưa có cơ chế thread-safety/ownership.

### Tránh chặn EventLoop

Không thực hiện **Thread.sleep**, truy vấn JDBC blocking, gọi HTTP sync, vòng lặp CPU nặng hoặc **future.sync()/await()** trong callback I/O. Một handler chậm sẽ khiến các Channel khác cùng EventLoop bị tăng độ trễ. Với nghiệp vụ blocking, dùng executor có giới hạn và chuyển kết quả về đúng context executor; việc offload cũng phải giới hạn queue để không tích tụ vô hạn task và ByteBuf.

**Future.sync()** ở luồng **main** khi bootstrap server có thể phù hợp. Nhưng chờ một future phụ thuộc chính EventLoop bên trong callback EventLoop có nguy cơ deadlock.

## 9. Chuyển tiếp sự kiện và backpressure

Sự kiện **channelWritabilityChanged** là inbound event báo trạng thái khả năng ghi của Channel thay đổi. Nó thường phản ánh tình trạng outbound buffer so với ngưỡng **WriteBufferWaterMark**.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    if (!writable) {
        // Giảm/tạm dừng nguồn tạo thông điệp outbound.
    } else {
        // Có thể nối lại nguồn đã tạm dừng theo chính sách.
    }
    // Các handler phía sau cũng cần quan sát tín hiệu này.
    ctx.fireChannelWritabilityChanged();
}
~~~

**ctx.fireChannelWritabilityChanged()** chỉ chuyển tiếp sự kiện. Nó **không tự xử lý backpressure**. Cần giới hạn dữ liệu pending, số request in-flight và lượng công việc offload. Nếu tắt **AUTO_READ**, phải có logic bật lại hoặc gọi **read()** phù hợp, nếu không có thể làm kết nối đứng chờ.

Một trường hợp lỗi: handler liên tục gọi **ctx.writeAndFlush** để phát sự kiện mà không kiểm tra tốc độ tiêu thụ. Dù callback không chặn, outbound queue có thể tăng đến cạn bộ nhớ. Các handler phụ trách bảo vệ tải nên truyền đúng sự kiện thay đổi khả năng ghi để những tầng phía sau điều chỉnh nguồn phát.

## 10. TLS và vị trí phát write trong pipeline

Với TCP dùng TLS, **SslHandler** thường đứng gần đầu pipeline, trước decoder ứng dụng. Ví dụ:

~~~text
HEAD / socket
    -> SslHandler          (inbound + outbound TLS)
    -> LineBasedFrameDecoder
    -> StringDecoder
    -> StringEncoder
    -> AuthHandler
    -> BusinessHandler
TAIL
~~~

- **Inbound:** encrypted bytes → SslHandler giải mã → FrameDecoder → StringDecoder → AuthHandler → BusinessHandler.
- **Outbound từ BusinessHandler.ctx:** AuthHandler (nếu có outbound) → StringEncoder → SslHandler mã hóa → socket.
- Nếu lệnh **ctx.writeAndFlush** bắt đầu từ một context **đứng trước StringEncoder**, outbound sẽ bỏ qua encoder nằm phía sau; nếu dữ liệu không đúng kiểu socket mong đợi, có thể lỗi ghi.
- Nếu cố phát write từ context ở **trước SslHandler**, lệnh có thể bỏ qua mã hóa TLS. Đây là lỗi thiết kế đường đi rất nghiêm trọng.

**Channel active không đồng nghĩa TLS handshake đã hoàn tất.** Khi ứng dụng yêu cầu trạng thái TLS trước khi gửi thông điệp nghiệp vụ, cần quan sát **SslHandler.handshakeFuture()** và chính sách timeout/xác thực. Đừng tự gửi dữ liệu trước khi giao thức ứng dụng cho phép chỉ vì socket đã active.

Với UDP, ChannelPipeline vẫn có hướng chuyển tiếp tương tự, nhưng payload thường đi trong **DatagramPacket** mang địa chỉ người gửi/nhận. Giao thức UDP có ranh giới datagram, không có đảm bảo giao hàng, thứ tự hoặc chống trùng lặp; việc chuyển tiếp ctx không tự thêm các bảo đảm đó.

## 11. Kiểm thử chuyển tiếp với EmbeddedChannel

**EmbeddedChannel** cho phép chạy ChannelPipeline trong bộ nhớ mà không mở TCP socket. Đây là cách thuận tiện để kiểm tra những vấn đề cụ thể của context: thông điệp có đi tới handler tiếp theo hay không, outbound có qua encoder hay không, và ByteBuf có được release đúng cách không.

Bài kiểm thử sau dùng **JUnit 5** và Netty 4.1.x. Nó ghép byte nhận thành một dòng, ghi lại các sự kiện **IN/OUT** trong một **ChannelDuplexHandler**, sau đó tiêu thụ thông điệp ở handler nghiệp vụ và tạo phản hồi:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ContextPropagationTest {
    @Test
    void inboundIsForwardedAndOutboundPassesThroughEncoder() {
        List<String> events = new ArrayList<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelDuplexHandler() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    events.add("IN:" + msg);
                    ctx.fireChannelRead(msg);
                }

                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg, ChannelPromise promise) {
                    events.add("OUT:" + msg);
                    ctx.write(msg, promise);
                }
            },
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    ctx.writeAndFlush("echo:" + line + "\n");
                }
            }
        );

        try {
            // Chưa có newline: decoder chưa phát frame hoàn chỉnh.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertNull(channel.readOutbound());

            // Có newline: String đi qua audit rồi được business tiêu thụ.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("echo:xin chao\n",
                    outbound.toString(StandardCharsets.UTF_8));
            } finally {
                // Test đã lấy quyền sở hữu ByteBuf outbound.
                outbound.release();
            }

            assertEquals(Arrays.asList(
                "IN:xin chao", "OUT:echo:xin chao\n"), events);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Test này chứng minh điều gì?

- Hai mảnh byte TCP **không** bị hiểu nhầm thành hai thông điệp ứng dụng; decoder chỉ phát một dòng hoàn chỉnh khi có dấu xuống dòng.
- Handler duplex thấy **inbound String**, ghi vào events rồi gọi **ctx.fireChannelRead(msg)**. Nếu bỏ lệnh này, handler nghiệp vụ không nhận được dữ liệu và sẽ không tạo response.
- Handler nghiệp vụ gọi **ctx.writeAndFlush**, outbound quay về handler duplex trước khi qua **StringEncoder**. Nếu handler duplex không gọi **ctx.write(msg, promise)**, outbound dừng tại đó.
- Hàng đợi outbound chứa **ByteBuf** đã mã hóa, không phải String ban đầu. Test **release()** ByteBuf mà nó đọc ra.
- **writeInbound** trả false ở cả hai lần vì các thông điệp cuối cùng không nằm lại trong inbound queue: lần thứ nhất chưa có frame; lần thứ hai String đã được handler nghiệp vụ tiêu thụ. Điều này **không** có nghĩa pipeline không phát sinh sự kiện.

**Lưu ý:** EmbeddedChannel có thể chấp nhận đối tượng outbound thô vào queue để test, trong khi socket TCP thật yêu cầu dữ liệu được mã hóa phù hợp. Vì vậy nếu bạn đặt encoder sai thứ tự, một test chỉ kiểm tra “có outbound object” có thể bỏ sót lỗi. Test nên khẳng định **kiểu ByteBuf và nội dung đã mã hóa**.

### Hai biến thể test nên tự thực hiện

**Biến thể A — chặn inbound có chủ đích:** Trong ChannelDuplexHandler, bỏ dòng **ctx.fireChannelRead(msg)**. Kiểm tra **EchoHandler** không chạy, không có phản hồi. Nếu msg là ByteBuf và không có downstream, handler đang chặn phải release/bàn giao đúng tham chiếu.

**Biến thể B — đặt encoder sai vị trí:** Đưa StringEncoder xuống **sau** handler nghiệp vụ rồi tiếp tục gọi **ctx.writeAndFlush(String)** từ business context. Quan sát outbound không đi qua encoder; với EmbeddedChannel có thể xuất hiện String thô. Sửa bằng đặt encoder ở phía Head so với business hoặc phát outbound từ điểm phù hợp.

## 12. Thay đổi pipeline và vòng đời context

Netty cho phép thêm, xóa và thay thế handler khi Channel đang hoạt động:

~~~java
ChannelPipeline pipeline = ctx.pipeline();

// Ví dụ đặt một handler log mới ngay trước handler tên "business".
pipeline.addBefore(
    "business", "extraAudit", new ChannelInboundHandlerAdapter() {
        @Override
        public void channelRead(ChannelHandlerContext context, Object msg) {
            context.fireChannelRead(msg);
        }
    });

// Khi không cần handler này nữa:
pipeline.remove("extraAudit");
~~~

Đoạn mã giả định pipeline có handler tên **business** và được gọi ở thời điểm hợp lý. Việc thêm/xóa handler thay đổi các **vị trí context** mà sự kiện mới đi qua. Nếu đang giữ tham chiếu tới ctx cũ sau khi handler bị xóa, đừng mặc định ctx vẫn đại diện một vị trí đang hoạt động trong pipeline.

### Callback vòng đời handler

| Callback | Khi xảy ra | Điều nên xem xét |
| --- | --- | --- |
| **handlerAdded** | Handler được thêm vào pipeline | Tạo state/timer thuộc context nếu cần |
| **handlerRemoved** | Handler được bỏ khỏi pipeline | Hủy timer, release buffer và dọn state của handler |
| **channelRegistered** | Channel đăng ký vào EventLoop | Chuyển tiếp đăng ký nếu handler override |
| **channelActive** | Channel active | Khởi tạo giao thức hoặc bắt đầu handshake |
| **channelInactive** | Channel inactive | Hủy pending request, dọn trạng thái phiên |
| **exceptionCaught** | Lỗi được phát tới handler | Phân loại, chuyển tiếp hoặc quyết định đóng |

Nếu một handler tạo timer trên **ctx.executor().schedule(...)**, nó cần hủy timer khi Channel đóng **hoặc** khi handler bị remove trước lúc Channel đóng. Nếu handler giữ ByteBuf bằng **retain**, callback dọn dẹp phải release đúng tham chiếu đang sở hữu.

**Thay đổi pipeline ngoài EventLoop:** Netty có cơ chế điều phối các callback tới executor liên quan, nhưng application không nên tự suy ra rằng mọi cập nhật trạng thái nội bộ của handler đã hoàn tất ngay lập tức trên tất cả thread. Nếu thứ tự của thay đổi pipeline và một sự kiện dữ liệu có ý nghĩa nghiệp vụ, hãy điều phối trên executor phù hợp và xây dựng test cho race đó.

## 13. Chẩn đoán lỗi chuyển tiếp sự kiện

| Triệu chứng | Khả năng nguyên nhân | Cách xác minh / sửa |
| --- | --- | --- |
| Decoder chạy nhưng business không nhận thông điệp | Handler giữa pipeline quên **ctx.fireChannelRead** | Kiểm tra code override channelRead, thêm test đếm sự kiện |
| Gọi writeAndFlush mà client không thấy dữ liệu | Outbound handler quên **ctx.write/flush**, encoder bị bỏ qua, Channel không writable hoặc write lỗi | Test outbound path; kiểm tra ChannelFuture và vị trí handler |
| **String** được ghi trực tiếp ra socket và bị lỗi | Encoder nằm sau context gọi ctx.write | Đặt StringEncoder trước business, kiểm tra kiểu outbound |
| Handler liên tục nhận lại cùng một lệnh write | Gọi **ctx.channel().write(...)** trong chính outbound handler thay vì ctx.write | Forward từ ctx để tránh quay lại Tail |
| **IllegalReferenceCountException** | Buffer được release hai lần hoặc dùng sau auto-release | Vẽ ownership, kiểm tra SimpleChannelInboundHandler và retain |
| Direct memory tăng dần | Handler tiêu thụ ByteBuf nhưng không release, hoặc pending queue không giới hạn | Theo dõi leak detector, frame size, queue và ref count |
| Lỗi chỉ được log ở cuối pipeline | Handler quên xử lý/chuyển tiếp exception | Xác định handler xử lý lỗi cuối, dùng ctx.fireExceptionCaught khi phù hợp |
| Lỗi write không xuất hiện ở exceptionCaught | Chỉ theo dõi pipeline exception mà quên write future | Gắn ChannelFutureListener |
| Inbound event bị xử lý hai lần | Phát lại bằng **pipeline.fireChannelRead** từ Head ngoài ý muốn | Dùng **ctx.fireChannelRead** khi muốn chuyển sang handler tiếp theo |
| TLS không mã hóa được outbound | Điểm phát write bỏ qua SslHandler hoặc thứ tự handler sai | Vẽ đường outbound về Head và kiểm tra handshake |
| Nhiều kết nối dùng chung handler rồi lẫn state | Dùng chung instance có state không thread-safe | Khởi tạo handler riêng theo Channel hoặc @Sharable đúng |
| Tất cả Channel cùng EventLoop bị chậm | Handler/blocking log, DB query hoặc Future.sync() | Tách blocking work, đo EventLoop lag |
| Backpressure không được xử lý | Handler nuốt **channelWritabilityChanged** hoặc tiếp tục ghi vô hạn | Chuyển tiếp event, giới hạn pending bytes và in-flight |
| Handler đã remove nhưng timer vẫn chạy | Không dọn trong handlerRemoved/channelInactive | Hủy timer, release tài nguyên theo vòng đời |

### Checklist trước khi kết luận pipeline đúng

1. **Mỗi handler ở đúng vị trí?** Frame decoder đứng trước decoder nghiệp vụ; encoder nằm trên đường outbound từ nơi gọi ctx.write.
2. **Hướng của sự kiện đã đúng?** Inbound tiến về Tail; outbound về Head; ctx bắt đầu tại context hiện tại.
3. **Mỗi handler có biết mình consume hay forward không?** Nếu forward, gọi ctx.fire.../ctx.write...; nếu consume, xử lý ownership.
4. **ChannelFuture có listener không?** Connect, bind, write và close có thể thất bại bất đồng bộ.
5. **Có ByteBuf nào còn được giữ sau callback?** Nếu có, phải có rõ ràng retain/copy và release theo đường kết thúc.
6. **Không có callback blocking?** Handler phải ngắn hoặc offload đúng executor với queue có giới hạn.
7. **Có kiểm thử hai hướng không?** Inbound fragmentation, outbound encoder, exception, TLS nếu sử dụng, Channel đóng và memory cleanup.

## 14. Câu hỏi và bài thực hành

1. Trong pipeline **HEAD → A(inbound) → B(outbound) → C(duplex) → D(inbound) → TAIL**, **D.ctx.writeAndFlush(msg)** đi qua những handler outbound nào, theo thứ tự nào? **C.ctx.fireChannelRead(msg)** đi qua những inbound handler nào?
2. Vì sao **ctx.fireChannelRead** thường đúng hơn **ctx.pipeline().fireChannelRead** khi một handler chỉ muốn chuyển tiếp thông điệp vừa nhận?
3. Nếu **StringEncoder** được đặt **sau** business handler, điều gì xảy ra khi business gọi **ctx.writeAndFlush(String)**? Hãy đề xuất hai phương án sửa và so sánh khả năng đọc hiểu.
4. Một **ChannelInboundHandlerAdapter** chỉ log ByteBuf rồi không forward. Phải sửa thế nào để không làm mất dữ liệu hoặc rò rỉ bộ nhớ?
5. Vì sao **SimpleChannelInboundHandler<ByteBuf>** muốn forward msg phải **retain()** khi autoRelease đang bật?
6. Thêm một **ChannelDuplexHandler** vào server ở mục 5 để đếm **channelRead**, **write** và **flush**. Số callback có bắt buộc bằng số request nghiệp vụ không?
7. Khi **ctx.write(msg, promise)** được gọi trong outbound handler, vì sao phải giữ nguyên **ChannelPromise**? Điều gì có thể xảy ra nếu bỏ qua promise?
8. Xây dựng test EmbeddedChannel có hai phần byte của một dòng. Chứng minh AuditHandler nhìn thấy **một String**, EchoHandler tiêu thụ thông điệp, outbound là **ByteBuf**.
9. Trong pipeline TLS, vẽ đường **BusinessHandler.ctx.writeAndFlush** tới socket. Nếu gửi từ một context ở **phía Head của SslHandler**, rủi ro gì xuất hiện?
10. Khi **channelWritabilityChanged** xuất hiện, handler cần làm gì ngoài gọi **ctx.fireChannelWritabilityChanged** để bảo vệ bộ nhớ?
11. Khi handler bị remove nhưng đang có timer hoặc ByteBuf được giữ, cần callback/chiến lược cleanup nào?
12. Viết một handler gắn với **DefaultEventExecutorGroup** và giải thích khi nào cần dùng **ctx.executor().execute** so với **channel.eventLoop().execute**.

**Ghi nhớ:** **ChannelHandlerContext là điểm neo của một handler trong ChannelPipeline**. Khi gọi **ctx.fire...**, sự kiện inbound đi từ vị trí đó về **Tail**; khi gọi **ctx.write/flush/close...**, thao tác outbound đi về **Head**. Vì thế thứ tự handler và điểm xuất phát quyết định decoder, encoder, TLS và logic nghiệp vụ nào thực sự được thực thi. Việc chuyển tiếp đúng phải đi đôi với **quyền sở hữu ByteBuf rõ ràng**, **promise/future không bị bỏ quên**, **callback không chặn EventLoop** và kiểm thử cả hai chiều của pipeline.
