# ChannelInitializer và tạo Pipeline cho kết nối mới

Trong Netty, khi TCP server chấp nhận một kết nối, kết nối đó cần một `ChannelPipeline` riêng để nhận byte, phân khung thông điệp, giải mã, xử lý nghiệp vụ và mã hóa phản hồi. `ChannelInitializer` là nơi phổ biến để **cài đặt các handler ban đầu cho Channel mới**. Hiểu rõ nó giúp tránh nhiều lỗi khó phát hiện: đặt decoder trên sai Channel, dùng chung handler có trạng thái giữa các client, sắp xếp outbound encoder sai chiều, giải phóng `ByteBuf` hai lần hoặc chạy tác vụ chặn ngay trên `EventLoop`.

Bài thuộc chương **Khởi tạo ứng dụng** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu của module là xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler và codec trên TCP/UDP, quản lý ByteBuf/reference counting và backpressure, tích hợp TLS, kiểm thử bằng EmbeddedChannel và tránh chặn event loop. Bài này tập trung vào **khâu nối các thành phần đó với từng kết nối mới**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `NioServerSocketChannel` (lắng nghe) và `NioSocketChannel` (một kết nối TCP); chỉ đúng vị trí của `handler(...)` và `childHandler(...)` trong `ServerBootstrap`.
2. Mô tả khi nào `ChannelInitializer.initChannel(...)` được gọi và tại sao mỗi Channel phải có pipeline của chính mình.
3. Đọc đúng thứ tự inbound và outbound của một pipeline; giải thích khác biệt giữa `ctx.writeAndFlush(...)` và `channel.writeAndFlush(...)`.
4. Viết được TCP echo server có `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và handler nghiệp vụ.
5. Phân biệt handler có thể dùng chung với handler mang trạng thái kết nối; quản lý reference counting khi truyền dữ liệu giữa các handler.
6. Kiểm thử việc khởi tạo pipeline và phân khung TCP bằng `EmbeddedChannel` mà không cần mở socket.
7. Biết nơi thêm TLS, timeout, xác thực, backpressure và nơi cần tách công việc blocking khỏi EventLoop.

**Tiền đề:** Java cơ bản (generic, anonymous class, interface, thread), khái niệm TCP là dòng byte, `Channel`, `EventLoopGroup` và callback inbound/outbound. Ví dụ sử dụng API Netty 4.x; cần dependency Netty tương thích với dự án để biên dịch.

## 2. ChannelInitializer nằm ở đâu trong quá trình chấp nhận kết nối?

Hãy tách server thành **Channel lắng nghe** và **Channel của từng client**:

- **Server Channel** (thường là `NioServerSocketChannel`): được `ServerBootstrap.bind(...)` tạo/đăng ký để lắng nghe. Nó nhận kết nối mới, không giữ stream nghiệp vụ của từng client.
- **Child Channel** (thường là `NioSocketChannel`): được tạo sau khi accept TCP, đăng ký với một worker `EventLoop` và có pipeline riêng. Đọc/ghi request của client diễn ra ở đây.
- **`ChannelInitializer<C extends Channel>`**: một `ChannelInboundHandlerAdapter` chuyên dùng để cấu hình Channel khi được thêm/đăng ký. Bạn override `initChannel(C ch)`, thêm handler vào `ch.pipeline()`. Sau khi khởi tạo, initializer được Netty gỡ khỏi pipeline.

Trong cấu hình TCP thông thường, `ServerBootstrap.childHandler(initializer)` cung cấp initializer để cài đặt pipeline cho **mỗi child Channel được accept**, còn `ServerBootstrap.handler(handler)` gắn handler cho **server Channel lắng nghe**.

~~~mermaid
flowchart TB
    Main["Main thread<br/>new ServerBootstrap().bind(port)"] --> Listen["NioServerSocketChannel<br/>server listening Channel"]
    Listen --> Boss["Boss EventLoop<br/>accept kết nối TCP"]
    Boss --> Child["NioSocketChannel mới<br/>child Channel #A"]
    Child --> Worker["Worker EventLoop<br/>register child Channel"]
    Worker --> Init["ChannelInitializer.initChannel(ch)"]
    Init --> Pipe["Pipeline của #A<br/>frame → decode → encode → business"]
    Pipe --> Active["channelActive / channelRead ..."]
    Boss --> ChildB["NioSocketChannel khác<br/>child Channel #B"]
    ChildB --> WorkerB["Worker EventLoop<br/>có thể cùng hoặc khác worker"]
    WorkerB --> InitB["Initializer cài handler cho #B"]
    InitB --> PipeB["Pipeline của #B<br/>handler instances / trạng thái riêng"]
~~~

Mũi tên chỉ **trách nhiệm và trình tự logic**, không có nghĩa mỗi hộp là một thread. Với Netty, nhiều Channel có thể cùng sử dụng một worker EventLoop; mỗi Channel vẫn có một pipeline riêng.

### 2.1. Vòng đời điển hình của child Channel

1. `ServerBootstrap` đã được cấu hình với boss group, worker group, loại server Channel và `childHandler(...)`.
2. Boss EventLoop nhận một kết nối mới; Netty tạo child Channel.
3. Child Channel được đưa vào quá trình đăng ký với worker EventLoop. Initializer được đưa vào pipeline để chuẩn bị các handler.
4. `ChannelInitializer.initChannel(child)` thêm các handler cần thiết theo thứ tự. Sau khi khởi tạo, initializer được gỡ khỏi pipeline.
5. Các callback vòng đời (`channelRegistered`, `channelActive`) và I/O (`channelRead`, `write`, `flush`, `channelInactive`) đi qua những handler phù hợp.
6. Khi kết nối đóng, các handler cần dọn tài nguyên và trạng thái của **kết nối đó**. Việc đóng một child Channel không tự động tắt server Channel hoặc worker group.

**Chi tiết quan trọng:** `ChannelInitializer` có thể kích hoạt khởi tạo từ `handlerAdded(...)` nếu Channel đã đăng ký, hoặc trong quá trình xử lý `channelRegistered(...)`. Đừng ghi cứng thứ tự thực thi của constructor, `handlerAdded`, `initChannel` và mọi callback cho tất cả phiên bản/cấu hình. Điều có thể dựa vào là **pipeline được cài đặt cho Channel được khởi tạo trước khi xử lý ứng dụng sử dụng các handler ấy**.

### 2.2. Vì sao initializer chỉ dùng để cấu hình?

`initChannel(...)` nên tập trung tạo và gắn handler. Đây **không phải** nơi thực hiện truy vấn database, bắt tay ứng dụng đồng bộ, `Thread.sleep()` hoặc chờ dữ liệu từ client bằng `read()` blocking. Công việc đó kéo dài quá trình đăng ký Channel và làm chậm EventLoop, kéo theo kết nối khác dùng chung EventLoop.

Một số tác vụ khởi tạo cần làm:

- Tạo decoder/encoder theo giao thức và đặt giới hạn frame.
- Thêm `SslHandler` khi kênh cần TLS, rồi theo dõi handshake bằng sự kiện/future.
- Thêm handler quản lý idle, authentication, rate limit và logic nghiệp vụ.
- Gắn trạng thái riêng cho Channel bằng handler instance mới hoặc thuộc tính Channel.
- Thiết lập tùy chọn Channel ở cấp bootstrap, hoặc khi cần cập nhật cấu hình theo chính sách của ứng dụng.

## 3. Pipeline là của từng Channel, còn handler có thể được chia sẻ có điều kiện

`ChannelPipeline` là chuỗi `ChannelHandler`. Một Channel có **một pipeline**, mỗi handler được thêm sẽ có `ChannelHandlerContext` tương ứng cho vị trí trong chuỗi. Hai client A/B cùng đi qua logic codec và nghiệp vụ nhưng pipeline và dữ liệu đang xử lý của chúng **không bị trộn**.

| Thành phần | Phạm vi thường gặp | Trách nhiệm |
| --- | --- | --- |
| `ServerBootstrap` | Khởi tạo server | Tạo/configure server và child Channels |
| `ChannelInitializer` | Dùng khi Channel được đăng ký/khởi tạo | Cài pipeline ban đầu cho Channel |
| `ChannelPipeline` | **Mỗi Channel một pipeline** | Luân chuyển sự kiện qua các handler |
| `ChannelHandlerContext` | **Mỗi vị trí handler trong pipeline** | Chuyển tiếp sự kiện, ghi, lịch thực thi |
| Decoder/encoder có trạng thái | **Mỗi Channel một instance** | Ghép frame, giải mã và mã hóa dữ liệu |
| Handler nghiệp vụ có trạng thái kết nối | **Mỗi Channel một instance** | Request đang xử lý, trạng thái phiên, timeout |
| Handler được đánh dấu `@Sharable` | Có thể dùng chung **nếu thực sự an toàn** | Logic không giữ state không đồng bộ nguy hiểm hoặc state được đồng bộ hóa đúng |

Ví dụ sai:

~~~java
// Sai nếu SessionHandler lưu state riêng của từng client:
// Một instance bị gắn vào nhiều pipeline mà không bảo đảm @Sharable.
SessionHandler sharedSession = new SessionHandler();
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(sharedSession);
    }
});
~~~

Hậu quả có thể là lỗi khi thêm handler không `@Sharable` vào nhiều pipeline hoặc rò rỉ/trộn trạng thái phiên khi tự đánh dấu `@Sharable` mà không thiết kế concurrency.

Ví dụ đúng cho handler có state riêng:

~~~java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        // Mỗi child Channel nhận một handler instance riêng.
        ch.pipeline().addLast("session", new SessionHandler());
    }
});
~~~

Các đoạn trên minh họa pattern; `SessionHandler` là lớp do ứng dụng tự tạo. Một `@Sharable` handler chỉ phù hợp khi không giữ state theo kết nối trong field của instance, hoặc khi state chia sẻ được quản lý an toàn. Các decoder như `ByteToMessageDecoder` thường không cho phép share vì có dữ liệu tích lũy riêng theo stream.

## 4. Thứ tự inbound và outbound: đọc một pipeline cho đúng

Giả sử ta cấu hình:

~~~java
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new EchoHandler());
~~~

Đường đi dữ liệu không phải lúc nào cũng “trái sang phải” cho cả đọc và ghi:

~~~mermaid
flowchart TD
    Raw["Socket nhận TCP bytes"] --> Head["PIPELINE HEAD"]
    Head --> Frame["Inbound: LineBasedFrameDecoder"]
    Frame --> Decode["Inbound: StringDecoder"]
    Decode --> Business["Inbound: EchoHandler"]
    Business -->|"ctx.writeAndFlush(String)"| Encode["Outbound: StringEncoder"]
    Encode --> Head
    Head --> SocketOut["Socket gửi UTF-8 bytes"]
~~~

Trong pipeline thực, inbound event di chuyển **từ head về tail** đến các inbound handler thích hợp; outbound event thường đi **từ tail về head** qua các outbound handler phù hợp. Handler chỉ xử lý inbound không tự động nhận outbound `write`, và ngược lại.

**Đọc theo hai chiều:**

- **Inbound:** socket → `LineBasedFrameDecoder` (ghép đủ một dòng) → `StringDecoder` (đổi `ByteBuf` thành `String`) → `EchoHandler` (xử lý nghiệp vụ). `StringEncoder` là outbound handler nên bị bỏ qua khi truyền inbound.
- **Outbound phát từ `EchoHandler` bằng `ctx.writeAndFlush(...)`:** bắt đầu tại context của EchoHandler rồi đi **ngược về head**, qua `StringEncoder` và sau đó transport. Nếu encoder nằm **sau** business handler trong danh sách, nó có thể bị bỏ qua trên đường này.
- **Outbound phát từ `channel.writeAndFlush(...)`:** bắt đầu từ tail nên có thể đi qua các outbound handler được đặt xa hơn về cuối pipeline. Không coi hai cách ghi luôn tương đương nếu vị trí handler quan trọng.

### 4.1. Tại sao cần framing trước message decoder?

TCP là **dòng byte**. Hai lần `write()` không bảo đảm tạo đúng hai lần `channelRead()`. Ví dụ client gửi `"HELLO\n"` có thể được Netty đọc thành `"HE"` rồi `"LLO\n"`, hoặc một lần đọc chứa `"HELLO\nWORLD\n"`.

- `LineBasedFrameDecoder(1024)` giữ phần byte chưa đủ newline và phát **mỗi dòng hoàn chỉnh**; mặc định delimiter bị loại bỏ.
- `StringDecoder` nhận `ByteBuf` chứa nội dung một dòng, chuyển thành `String` theo UTF-8.
- `EchoHandler` vì vậy chỉ nhận String theo ranh giới của giao thức line-based.
- `StringEncoder` làm ngược lại ở chiều gửi; để client cũng đọc theo dòng, ứng dụng cần thêm `"\n"` khi phản hồi.

**Giới hạn 1024 byte** của frame là một biện pháp kiểm soát tài nguyên, không phải giới hạn số ký tự Java. Với nội dung UTF-8 nhiều byte, kích thước frame tính theo byte có thể lớn hơn số ký tự.

### 4.2. Đặt tên handler để debug và thay đổi cấu hình

Dùng tên ở `addLast("frame", handler)` giúp tìm handler trong pipeline, đọc log và thao tác có chủ đích như:

~~~java
ChannelPipeline pipeline = ch.pipeline();
pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
pipeline.addAfter("frame", "decode",
    new StringDecoder(StandardCharsets.UTF_8));

// Khi đổi protocol có kiểm soát ở runtime:
pipeline.replace("frame", "new-frame", new AnotherFrameDecoder());
~~~

`AnotherFrameDecoder` là placeholder cho decoder thật mà ứng dụng định nghĩa. Việc sửa pipeline khi đang xử lý I/O cần lên kế hoạch: bytes đã tích lũy ở decoder cũ, callback đang chạy, tín hiệu `channelReadComplete` và ownership của message. Tốt nhất thực hiện thay đổi có tính nhất quán trên executor phù hợp với Channel và protocol; không đổi decoder tùy tiện giữa hai phần của một frame.

## 5. Ví dụ hoàn chỉnh: TCP server tạo pipeline cho mỗi kết nối

Ví dụ sử dụng TCP line protocol. Mỗi client gửi một dòng UTF-8, server trả về `echo:<dòng>\n`. Server hỗ trợ nhiều client mà không cần tự tạo một thread cho mỗi kết nối.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class PerConnectionPipelineServer {

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("Connected: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // String đã được frame decoder và StringDecoder xử lý.
            ctx.writeAndFlush("echo:" + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Demo: ghi log đơn giản. Production dùng logging có giới hạn.
            cause.printStackTrace();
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
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new EchoHandler());
                    }
                });

            // sync() tại main: đợi khởi động server, không chặn I/O callback.
            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("TCP echo listening on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 5.1. Phân tích các lựa chọn trong code

| Dòng/nhóm dòng | Ý nghĩa |
| --- | --- |
| `group(boss, workers)` | Boss nhận các kết nối mới, worker phụ trách I/O của child Channel. |
| `channel(NioServerSocketChannel.class)` | Chọn implementation của **server socket TCP**, không phải loại Channel của riêng client. |
| `option(SO_BACKLOG, 128)` | Tùy chọn của **server Channel** liên quan hàng đợi kết nối đang chờ accept (ý nghĩa chi tiết phụ thuộc OS). |
| `childOption(SO_KEEPALIVE, true)` | Tùy chọn socket TCP cho **child Channels**. TCP keepalive không thay thế heartbeat của giao thức ứng dụng. |
| `childHandler(ChannelInitializer<SocketChannel>)` | Cho mỗi accepted Channel, cấu hình pipeline qua `initChannel`. |
| `new LineBasedFrameDecoder(1024)` | Giữ state tích lũy frame **riêng cho mỗi kết nối**; giới hạn độ dài dòng tính bằng byte. |
| `new StringDecoder(...)`, `new StringEncoder(...)` | Dịch giữa ByteBuf và String theo UTF-8. |
| `new EchoHandler()` | Tạo handler riêng cho mỗi child Channel, dễ thêm trạng thái phiên trong tương lai. |
| `ctx.writeAndFlush(...)` | Phát outbound từ context của business handler, qua `StringEncoder` ở phía trước. |
| `ChannelFutureListener.CLOSE_ON_FAILURE` | Nếu thao tác ghi thất bại, đóng Channel; một chính sách đơn giản cho demo. |
| `shutdownGracefully()` | Dừng EventLoopGroup có kiểm soát khi thoát khỏi vòng đời server. |

Dòng `System.out.println` trong callback chỉ dùng cho demo; log đồng bộ hoặc quá nhiều trên EventLoop có thể làm chậm **các Channel khác cùng worker**. Trong ứng dụng thực, ưu tiên logging phù hợp và giới hạn tần suất.

### 5.2. Thử kết nối

Sau khi biên dịch với Netty 4.x phù hợp và chạy server, mở client TCP (ví dụ netcat khi đã có trong máy):

~~~text
nc 127.0.0.1 9000
xin chao
echo:xin chao
hello
echo:hello
~~~

Đó là ví dụ một phiên CLI, không phải console output được chạy xác minh ở đây. Hãy mở hai client cùng lúc, nhập các dòng khác nhau và đối chiếu rằng phản hồi của mỗi kết nối chỉ quay về client đó.

Nếu gửi `abc` **không có newline**, handler nghiệp vụ chưa có một frame hoàn chỉnh. Khi gửi thêm `\n`, decoder mới có thể chuyển frame sang handler. Nếu gửi hai dòng trong một lần ghi, decoder có thể phát hai message riêng.

### 5.3. Sơ đồ trình tự khởi tạo và xử lý dữ liệu

~~~mermaid
sequenceDiagram
    autonumber
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Worker as Worker EventLoop
    participant Init as ChannelInitializer
    participant Pipe as Child pipeline
    participant Client as TCP client
    Main->>Boss: bind(server port) / server Channel
    Boss-->>Main: bind future hoàn tất
    Client->>Boss: TCP connection ready for accept
    Boss->>Worker: Tạo và đăng ký child Channel
    Worker->>Init: initChannel(child)
    Init->>Pipe: addLast(frame, decoder, encoder, business)
    Init-->>Pipe: Initializer được gỡ sau khi cài handler
    Worker->>Pipe: channelRegistered / channelActive
    Client->>Worker: gửi byte "hi\n"
    Worker->>Pipe: channelRead(ByteBuf)
    Pipe->>Pipe: frame + StringDecoder -> "hi"
    Pipe->>Worker: business gọi ctx.writeAndFlush("echo:hi\n")
    Worker-->>Client: bytes phản hồi
~~~

Sơ đồ chỉ diễn tả **trình tự logic phổ biến**. Những callback chi tiết có thể xảy ra trong các thời điểm khác nhau tùy Channel đã đăng ký, executor và transport. Không được dùng sơ đồ này để suy ra “mỗi mũi tên là một gói TCP” hoặc “mỗi handler là một thread”.

## 6. Quy tắc thiết kế một pipeline dễ bảo trì

Từ ví dụ tối giản, một server thực tế thường cần những lớp chức năng bổ sung. Đặt chúng theo **luồng dữ liệu và thứ tự phụ thuộc**, không dựa vào tên gọi:

| Thành phần | Vị trí điển hình | Lý do |
| --- | --- | --- |
| `SslHandler` (TLS TCP) | Gần đầu pipeline để byte vào/ra đi qua TLS | Giải mã ciphertext trước khi parser đọc plaintext; mã hóa outbound |
| `IdleStateHandler` | Trước handler nhận idle event và theo chính sách của giao thức | Theo dõi không hoạt động/timeout mà không sleep trên EventLoop |
| Frame decoder | Trước message decoder | Bảo đảm có ranh giới frame, áp hạn mức kích thước |
| Message decoder | Sau frame decoder | Chuyển bytes/frame thành đối tượng yêu cầu |
| Authentication/validation | Trước business handler | Loại message không hợp lệ, kiểm tra phiên/quyền |
| Message encoder | Đủ sớm trên chiều outbound để ghi từ business handler đi qua nó | Chuyển phản hồi thành bytes |
| Business handler | Sau lớp giải mã/kiểm tra cần thiết | Xử lý nghiệp vụ, ghi phản hồi/ACK |

**Ví dụ pipeline bảo vệ TCP bằng TLS:**

~~~java
// sslContext phải được xây dựng với cấu hình cert/key phù hợp.
// Trong initChannel của child TCP Channel:
ch.pipeline()
    .addLast("tls", sslContext.newHandler(ch.alloc()))
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new EchoHandler());
~~~

Khi có TLS, `channelActive()` của TCP **không chứng minh TLS handshake đã hoàn tất**. Theo dõi `SslHandler.handshakeFuture()`, và chỉ cho phép xử lý application data theo chính sách của hệ thống sau khi bảo mật được thiết lập. Trong sản phẩm thật cần quản lý chứng chỉ, xác minh peer khi thích hợp, cipher/protocol được phép, lỗi handshake và thời gian chờ. Không dùng chứng chỉ test hay cơ chế bỏ xác minh peer trong production.

### 6.1. Không trộn giao thức TCP và UDP

Ví dụ `ServerBootstrap.childHandler(ChannelInitializer<SocketChannel>)` trên phục vụ **TCP**. Với UDP Netty, thường dùng `Bootstrap` với `NioDatagramChannel` và một pipeline trên chính datagram Channel đó; mỗi message inbound thường là `DatagramPacket` gồm payload cùng địa chỉ nguồn/đích. UDP **không accept tạo child TCP Channel cho từng người gửi**, và ranh giới datagram đã được transport giữ.

Nếu giao thức chạy trên Unix domain **stream** socket, bạn vẫn cần framing như TCP stream, nhưng phải chọn các Channel/EventLoopGroup phù hợp với loại transport và nền tảng. Không dùng `NioServerSocketChannel` cho Unix domain socket rồi chỉ thay địa chỉ bằng pathname.

## 7. Handler lifecycle, exception và giải phóng tài nguyên

Các callback được dùng nhiều khi xây dựng pipeline:

| Callback / API | Khi nào hữu ích? |
| --- | --- |
| `handlerAdded(ctx)` | Một handler được thêm vào pipeline; có thể dùng để chuẩn bị tài nguyên gắn với context, lưu ý thời điểm executor |
| `channelRegistered(ctx)` | Child Channel được đăng ký với EventLoop |
| `channelActive(ctx)` | Channel được coi là active theo transport |
| `channelRead(ctx, msg)` | Nhận message từ handler trước (có thể là ByteBuf, frame hoặc object đã decode) |
| `channelReadComplete(ctx)` | Một chu kỳ đọc được xử lý xong; **không có nghĩa một request TCP đã xong** |
| `exceptionCaught(ctx, cause)` | Điểm xử lý lỗi đã được chuyển qua pipeline; logging, cleanup và đóng Channel nếu thích hợp |
| `channelInactive(ctx)` | Channel không còn active; dọn trạng thái kết nối |
| `handlerRemoved(ctx)` | Handler bị gỡ khỏi pipeline; dọn tài nguyên mà handler sở hữu |

**Cẩn thận:** nếu override các phương thức của `ChannelInboundHandlerAdapter` như `channelActive` hoặc `channelRead`, bạn phải hiểu khi nào cần gọi `ctx.fireChannelActive()`/`ctx.fireChannelRead(msg)` để chuyển sự kiện cho handler tiếp theo. Không chuyển tiếp có thể chặn toàn bộ pipeline về sau; chuyển tiếp rồi release message một lần nữa có thể gây lỗi reference counting.

### 7.1. ByteBuf ownership khi ghép handler

`ByteBuf` là bộ đệm có thể được quản lý bằng reference counting. Một vài tình huống:

| Tình huống | Ownership đúng |
| --- | --- |
| `ChannelInboundHandlerAdapter` chỉ quan sát rồi chuyển tiếp ByteBuf | Gọi `ctx.fireChannelRead(msg)`; **không** release sau khi đã chuyển quyền sở hữu |
| Handler tiêu thụ ByteBuf mà không chuyển tiếp | Release trong mọi nhánh thích hợp, kể cả lỗi, thường qua `ReferenceCountUtil.release(msg)` |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định tự giải phóng message sau `channelRead0()` |
| Echo chính ByteBuf đang xử lý bằng SimpleChannelInboundHandler | Thường cần `msg.retain()` trước khi chuyển ownership của buffer sang outbound write |
| Giữ ByteBuf để xử lý sau callback hoặc trên executor khác | Cần bản sao hoặc `retain()`/`release()` có kỷ luật theo từng quyền sở hữu |

Ví dụ echo `ByteBuf` trong một handler tự auto-release:

~~~java
// Trong SimpleChannelInboundHandler<ByteBuf>:
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Tham chiếu mới được chuyển sang outbound pipeline.
    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Vì handler auto-release tham chiếu inbound khi callback kết thúc, `retain()` giúp outbound có tham chiếu hợp lệ của chính nó. Nếu một queue/tác vụ custom giữ buffer sau callback, **bên nhận phải giải phóng phần sở hữu đã chuyển giao** khi kết thúc, kể cả đường lỗi. Không nên giữ `ByteBuf` trong field handler dùng chung của nhiều client mà không phân định rõ ownership.

### 7.2. Khi khởi tạo handler thất bại thì sao?

`initChannel(...)` có thể ném ngoại lệ do cấu hình sai, tạo handler lỗi hoặc tài nguyên không khả dụng. Netty có cơ chế báo lỗi và đóng Channel trong đường khởi tạo thất bại; ứng dụng vẫn phải thiết kế logging phù hợp và không giả định Channel đã sẵn sàng chỉ vì TCP connect vừa hoàn tất.

Nguyên tắc là **không để một child Channel với pipeline nửa hoàn chỉnh nhận request như bình thường**. Với tài nguyên ngoài Netty được tạo trong `initChannel(...)`, kiểm soát việc đóng/giải phóng ở nhánh lỗi. Đừng chuyển lỗi setup thành “thành công” rồi gửi byte tùy ý qua pipeline thiếu decoder.

## 8. Tách tác vụ blocking khỏi EventLoop ngay từ thiết kế pipeline

Một `ChannelInitializer` hợp lệ vẫn có thể tạo pipeline hiệu năng kém nếu business handler chạy JDBC đồng bộ, `Thread.sleep()`, `Future.get()`, `join()` hoặc tính toán CPU nặng. Một worker EventLoop có thể phục vụ nhiều Channel; một callback lâu sẽ làm các Channel khác bị trễ.

Cách tổ chức với executor riêng cho handler:

~~~java
// Tạo một lần ở cấp server và quản lý vòng đời cùng ứng dụng.
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// Trong initChannel:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessExecutors, "business", new BusinessHandler());

// Khi shutdown, gọi businessExecutors.shutdownGracefully().
// Imports từ io.netty.util.concurrent.* và các lớp handler liên quan.
~~~

`BusinessHandler` là lớp do bạn tự tạo. Khi gắn bằng overload nhận `EventExecutorGroup`, các callback của handler đó được điều phối qua executor riêng. Codec phía trước vẫn chạy theo executor được gán của chúng (thường là Channel EventLoop).

**Giới hạn của offload:** executor cũng có giới hạn số thread, queue và CPU; có thể có head-of-line blocking ở business pool. Thiết lập concurrency, queue bounded, timeout, chính sách overload và cancellation. Với API thật sự non-blocking, có thể giữ handler gọn và xử lý kết quả bằng callback thay vì đưa thao tác blocking vào pool.

Khi kết quả bất đồng bộ về từ thread ngoài, nếu cần cập nhật state của Channel/handler hãy gửi việc cập nhật về **executor sở hữu state đó** (ví dụ `ctx.executor().execute(...)`), kiểm tra Channel còn active và tránh sử dụng `ByteBuf` đã release. Nếu hai request cùng Channel hoàn tất đảo thứ tự, ứng dụng phải chọn chính sách correlation ID hoặc sắp xếp lại phản hồi phù hợp giao thức.

## 9. Backpressure và giới hạn phải gắn vào pipeline như thế nào?

Pipeline có đủ encoder/decoder vẫn có thể cạn bộ nhớ nếu client gửi quá nhanh hoặc đọc phản hồi quá chậm.

- **Inbound framing:** đặt `maxFrameLength`, giới hạn thông điệp, timeout, validation và số request đang xử lý.
- **Outbound:** theo dõi `Channel.isWritable()` cùng `channelWritabilityChanged()`; `WriteBufferWaterMark` giúp Netty thông báo trạng thái queue, nhưng không tự giới hạn tất cả bộ nhớ ứng dụng có thể giữ.
- **Tạm dừng nguồn:** khi Channel không writable, giảm tốc producer hoặc tạm dừng đọc theo chính sách. Nếu dùng `AUTO_READ` để ngắt inbound, phải có đường bật lại.
- **Không chặn:** không viết `while (!ctx.channel().isWritable())`, `Thread.sleep()` hay `future.sync()` trong callback để “đợi mạng”.
- **Per-channel state:** handler hoặc Channel attribute lưu số request đang chờ để điều tiết; nếu dùng handler `@Sharable` thì state riêng theo Channel không được lưu bừa trong field chung.

Một cấu hình ví dụ ở `ServerBootstrap`:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
// Các ngưỡng chỉ để minh họa. Cần đo workload thật để chọn.
// import io.netty.channel.WriteBufferWaterMark;
~~~

Trong tình huống này, khi lượng byte chờ ghi vượt ngưỡng cao, Channel có thể chuyển sang trạng thái `isWritable() == false`; khi giảm xuống dưới ngưỡng thấp, nó có thể lại writable. **Trạng thái writable không có nghĩa client đã xử lý phản hồi.** Với giao thức cần xác nhận hoàn tất nghiệp vụ, thiết kế ACK/request ID/timeout ở tầng ứng dụng.

## 10. Kiểm thử ChannelInitializer bằng EmbeddedChannel

`EmbeddedChannel` giúp chạy handler và codec trong môi trường kiểm thử mà **không mở TCP socket thật**. Nhờ đó có thể kiểm tra thứ tự khởi tạo pipeline, phân khung dữ liệu bị chia, phản hồi qua encoder và dọn `ByteBuf`.

Ví dụ dưới đây dùng JUnit 5 và Netty 4.x. Thay vì phải mở port 9000, ta đưa byte vào một Channel giả lập và quan sát outbound `ByteBuf`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConnectionPipelineTest {

    private EmbeddedChannel newChannel() {
        return new EmbeddedChannel(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel ch) {
                ch.pipeline()
                    .addLast("frame", new LineBasedFrameDecoder(64))
                    .addLast("decoder", new StringDecoder(
                        StandardCharsets.UTF_8))
                    .addLast("encoder", new StringEncoder(
                        StandardCharsets.UTF_8))
                    .addLast("business",
                        new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                ctx.writeAndFlush("echo:" + line + "\n");
                            }
                        });
            }
        });
    }

    @Test
    void oneFrameAcrossTwoReadsProducesOneEncodedReply() {
        EmbeddedChannel ch = newChannel();
        try {
            assertNotNull(ch.pipeline().get("frame"));
            assertNotNull(ch.pipeline().get("business"));

            // Chưa có newline: decoder giữ lại, handler chưa phát reply.
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "hel", StandardCharsets.UTF_8)));
            assertNull(ch.readOutbound());

            // Hoàn thiện frame, handler tạo String, encoder xuất ByteBuf.
            assertFalse(ch.writeInbound(Unpooled.copiedBuffer(
                "lo\n", StandardCharsets.UTF_8)));
            ByteBuf reply = ch.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("echo:hello\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void differentChannelsKeepTheirPipelineStateIndependent() {
        EmbeddedChannel a = newChannel();
        EmbeddedChannel b = newChannel();
        try {
            // A còn thiếu frame, B đã có frame hoàn chỉnh.
            assertFalse(a.writeInbound(Unpooled.copiedBuffer(
                "A-", StandardCharsets.UTF_8)));
            assertFalse(b.writeInbound(Unpooled.copiedBuffer(
                "B\n", StandardCharsets.UTF_8)));

            assertNull(a.readOutbound());
            ByteBuf bReply = b.readOutbound();
            assertNotNull(bReply);
            try {
                assertEquals("echo:B\n",
                    bReply.toString(StandardCharsets.UTF_8));
            } finally {
                bReply.release();
            }

            assertFalse(a.writeInbound(Unpooled.copiedBuffer(
                "ok\n", StandardCharsets.UTF_8)));
            ByteBuf aReply = a.readOutbound();
            assertNotNull(aReply);
            try {
                assertEquals("echo:A-ok\n",
                    aReply.toString(StandardCharsets.UTF_8));
            } finally {
                aReply.release();
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Đọc kết quả test:**

- `writeInbound(...)` trả `false` trong test này vì không có message **còn chờ trong inbound queue của EmbeddedChannel**: business handler đã tiêu thụ chuỗi. Nó **không có nghĩa** không tạo outbound reply.
- `readOutbound()` nhận một `ByteBuf` đã được `StringEncoder` tạo. Test phải `release()` buffer đã đọc để tránh leak.
- Hai `EmbeddedChannel` được khởi tạo riêng, có hai decoder tích lũy frame độc lập. A chỉ nhận lại dòng sau khi tự có newline, không lấy byte từ B.
- `finishAndReleaseAll()` dọn các message còn nằm trong queue khi test kết thúc.

`EmbeddedChannel` kiểm tra **logic pipeline/codec/ownership**, không thay thế integration test cho việc thật sự bind, accept, phân phối boss/worker, TLS handshake qua mạng, hiệu năng nhiều socket hoặc giới hạn hệ điều hành.

### 10.1. Các test thêm nên có

| Tình huống | Kỳ vọng |
| --- | --- |
| Gửi hai dòng trong một lần `writeInbound` | Hai phản hồi tương ứng, đúng thứ tự |
| Dòng dài vượt `maxFrameLength` | Decoder phát lỗi theo chính sách, không nhận message không giới hạn |
| Handler ném exception | Lỗi được quan sát/đóng Channel đúng policy, tài nguyên được giải phóng |
| Khởi tạo Channel sai cấu hình | Không coi pipeline thiếu thành phần là sẵn sàng nhận request |
| Client disconnect khi có công việc async | Không ghi vào Channel đã đóng, không giữ reference-counted message |
| Slow consumer | Queue bounded, pause/resume trên writability theo chính sách |
| Pipeline có TLS | Thứ tự TLS/codec đúng, handshake và chứng chỉ được kiểm tra trong integration test |

## 11. Lỗi thực tế khi dùng ChannelInitializer

| Triệu chứng | Sai lầm gốc | Cách xử lý |
| --- | --- | --- |
| TCP server bind thành công nhưng request không qua decoder | Đặt codec vào `bootstrap.handler(...)` thay vì `childHandler(...)` | Gắn pipeline nghiệp vụ vào **child Channels** |
| Hai client chia sẻ dữ liệu hoặc state | Tái dùng handler có trạng thái trong nhiều Channel | Tạo instance handler riêng hoặc thiết kế `@Sharable` an toàn |
| Gọi `ctx.writeAndFlush(String)` nhưng lỗi kiểu outbound | `StringEncoder` nằm sai vị trí, hoặc chưa được thêm | Kiểm tra chiều outbound và thứ tự handler |
| `StringDecoder` nhận mảnh request | Thiếu framing decoder với TCP stream | Đặt `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` trước |
| Không bao giờ nhận được message | Client thiếu delimiter, length prefix sai hoặc vượt giới hạn | Kiểm tra framing phía gửi/nhận và error handling |
| Handler nặng khiến client khác chậm | JDBC/HTTP đồng bộ hoặc CPU nặng trên worker EventLoop | Offload/async API và giới hạn queue |
| `IllegalReferenceCountException` | Release message rồi vẫn chuyển tiếp hoặc dùng buffer sau auto-release | Rà soát quyền sở hữu, retain/release đúng chỗ |
| Server TLS hoạt động không ổn định | `SslHandler` đặt sau message decoder hoặc xử lý trước handshake | Đặt TLS phù hợp và theo dõi handshake |
| Memory tăng khi client đọc chậm | Không có backpressure/outbound queue limit | `isWritable()`, watermarks, pause/resume producer |
| Thêm handler lúc đang chạy dẫn tới state khó dự đoán | Thay decoder giữa một frame và không quản lý cumulation | Chỉ chuyển giao protocol ở điểm ranh giới rõ ràng |

## 12. Bài tập tự thực hành

**Bài A — gắn đúng nơi.** Cho một TCP server có `bootstrap.handler(new LoggingHandler(...))` và `bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {...})`. Vẽ server Channel và hai child Channel. Đánh dấu handler nào thuộc server Channel và handler nào nhận byte request của từng client. Giải thích vì sao đặt frame decoder trên server Channel là sai.

**Bài B — đảo thứ tự handler.** Đưa `StringEncoder` xuống sau `EchoHandler`, vẫn dùng `ctx.writeAndFlush(String)`. Dự đoán sự kiện outbound có đi qua encoder không và vì sao. Sau đó thử `channel.writeAndFlush(...)`, so sánh điểm xuất phát outbound event. Khôi phục thứ tự phù hợp và viết `EmbeddedChannel` test để tránh tái diễn lỗi.

**Bài C — phân mảnh TCP.** Gửi lần lượt `"he"`, `"llo"` và `"\n"` vào pipeline. Ghi nhận lúc nào handler nghiệp vụ chạy và số phản hồi. Thử một buffer chứa `"one\ntwo\n"`; handler cần nhận **hai** message.

**Bài D — trạng thái riêng mỗi kết nối.** Viết `SessionHandler` giữ biến `int requestsSeen` cho từng client. Mở hai Channel; A gửi ba dòng, B gửi một dòng. Yêu cầu kết quả lần lượt là A=3, B=1. Kiểm tra chuyện gì xảy ra nếu dùng chung một handler instance và cách sửa.

**Bài E — bảo mật và vận hành.** Thêm `SslHandler` vào đầu pipeline, thêm `IdleStateHandler` trước business handler và cấu hình giới hạn frame/backpressure. Vẽ lại hai chiều inbound/outbound; xác định thứ tự TLS handshake, decode, authenticate và ghi response. Không coi TCP `channelActive` là bằng chứng TLS đã hoàn tất.

**Bài F — đo blocking.** Trong một demo với một worker EventLoop, thêm `Thread.sleep(2000)` vào business handler của client A, rồi gửi PING từ client B được gán cùng worker. Đo latency B; sau đó bỏ sleep hoặc offload công việc. Phép thử này cần socket thật, không dựa vào `EmbeddedChannel` để suy ra phân phối thread.

## 13. Checklist review một pipeline mới

- [ ] `ServerBootstrap.handler` và `childHandler` được dùng đúng Channel.
- [ ] `initChannel` chỉ cấu hình, không chờ thao tác chặn.
- [ ] Mỗi child Channel có pipeline riêng; handler có state riêng được tạo riêng.
- [ ] Nếu share handler, đã kiểm tra `@Sharable`, thread-safety và state per-Channel.
- [ ] Frame decoder đứng trước message decoder, có giới hạn độ dài.
- [ ] Inbound/outbound encoder đặt đúng chiều so với cách ghi của business handler.
- [ ] `SslHandler` và xác thực có thứ tự phù hợp với giao thức.
- [ ] Exception, inactive, handler removed và shutdown giải phóng tài nguyên đầy đủ.
- [ ] `ByteBuf` ownership rõ ràng, không vừa forward vừa release.
- [ ] Business handler tránh block EventLoop; executor có queue và timeout có giới hạn.
- [ ] Có backpressure cho client chậm, không để queue tăng vô hạn.
- [ ] Có `EmbeddedChannel` test cho frame bị chia/gộp, phản hồi outbound và nhiều Channel độc lập.
- [ ] Có integration test cho bind/accept, TLS, timeout và các hạn mức thực tế.

## 14. Tài liệu tham khảo

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — ví dụ khởi tạo server, `ChannelInitializer` và pipeline.
- [`ChannelInitializer` API](https://netty.io/4.1/api/io/netty/channel/ChannelInitializer.html) — cơ chế khởi tạo và lifecycle.
- [`ServerBootstrap` API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — `handler`, `childHandler`, channel options.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — inbound/outbound events và thay đổi handler.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — vị trí event và cách ghi qua context.
- [`LineBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — phân khung theo dòng.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử handler và codec.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — cách quản lý vòng đời ByteBuf.

*Giới hạn áp dụng:* API và ví dụ dùng dòng Netty 4.x; kiểm tra phiên bản dependency, executor và transport cụ thể trước khi áp dụng trên hệ thống thật. Vòng QA nội dung chuyên sâu và kiểm thử tích hợp thuộc bước kiểm tra tiếp theo của quy trình.*
