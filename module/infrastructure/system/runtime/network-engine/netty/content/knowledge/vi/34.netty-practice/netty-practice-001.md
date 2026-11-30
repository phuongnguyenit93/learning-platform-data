# Xây dựng TCP echo server và client tối thiểu

Bài thực hành này xây dựng một TCP echo server và một TCP client bằng Netty. Client gửi một dòng văn bản; server nhận dòng đó và gửi lại nguyên nội dung. Qua ví dụ, bạn sẽ thấy cách Netty mở socket, gắn handler vào pipeline, chuyển đổi dữ liệu bằng codec và quản lý vòng đời của các EventLoop.

## Mục tiêu

Sau bài học, bạn có thể:

- Khởi tạo **ServerBootstrap** và **Bootstrap** cho transport NIO qua TCP.
- Phân biệt EventLoopGroup nhận kết nối, xử lý I/O và Channel đại diện cho một kết nối.
- Xây dựng pipeline có decoder, encoder và business handler.
- Giải thích vì sao TCP cần cơ chế đóng khung thông điệp.
- Theo dõi luồng dữ liệu vào/ra và xử lý lỗi kết nối.
- Nhận biết quy tắc sở hữu **ByteBuf** khi handler chuyển dữ liệu sang thao tác bất đồng bộ.

## 1. Kiến trúc của chương trình

Một echo server không cần hiểu nghiệp vụ của dữ liệu. Nó nhận dữ liệu từ client và gửi lại dữ liệu đó trên cùng kết nối TCP.

Trong Netty, các thành phần chính có vai trò như sau:

| Thành phần | Vai trò trong ví dụ |
|---|---|
| **ServerBootstrap** | Cấu hình và bind TCP server |
| **Bootstrap** | Cấu hình và kết nối TCP client |
| **NioEventLoopGroup** | Quản lý các EventLoop chạy trên Java NIO |
| **EventLoop** | Xử lý sự kiện I/O và task của những Channel được gán cho nó |
| **Channel** | Đại diện cho server socket hoặc một kết nối client/server |
| **ChannelPipeline** | Chuỗi handler xử lý sự kiện inbound và outbound |
| **ChannelInitializer** | Cấu hình pipeline khi một Channel mới được tạo |
| Codec | Chuyển dữ liệu giữa byte và kiểu dữ liệu ứng dụng |
| Handler | Xử lý dữ liệu hoặc sự kiện kết nối |

Server thường có hai nhóm EventLoop:

- **Boss group** nhận kết nối mới và tạo kết nối con.
- **Worker group** xử lý đọc/ghi dữ liệu trên các kết nối con.

Client thông thường chỉ cần một EventLoopGroup để xử lý kết nối của nó. Netty gán mỗi Channel vào một EventLoop; các callback của Channel đó được thực thi tuần tự trên EventLoop tương ứng. Vì vậy, handler không nên thực hiện công việc chặn lâu.

Luồng tổng quát:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant CE as Client EventLoop
    participant S as TCP Server
    participant WE as Worker EventLoop

    C->>S: TCP connect
    S->>WE: Tạo và đăng ký Channel con
    CE->>S: Gửi "hello\n"
    S->>WE: Đọc byte từ socket
    WE->>WE: Tách frame, decode thành String
    WE->>C: Encode và ghi lại "hello\n"
    CE->>C: Decode thành String
    C->>C: In kết quả và đóng Channel
```

## 2. TCP là luồng byte, không phải luồng thông điệp

TCP bảo đảm dữ liệu được truyền tin cậy và đúng thứ tự, nhưng không giữ ranh giới giữa các lần **write()** của ứng dụng. Nếu client gửi hai lần:

```java
channel.writeAndFlush("hello");
channel.writeAndFlush("netty");
```

server có thể đọc được dữ liệu thành một lần đọc **"hellonetty"**, hai lần đọc **"hello"** và **"netty"**, hoặc nhiều phần nhỏ khác. Kích thước một lần đọc không xác định ranh giới thông điệp mà ứng dụng đã gửi.

Vì vậy, ứng dụng cần một quy tắc framing (đóng khung) để biết một thông điệp kết thúc ở đâu. Các cách phổ biến gồm:

- **Delimiter-based framing:** kết thúc bằng ký tự phân cách như newline (**\n**). Ví dụ này dùng **LineBasedFrameDecoder**.
- **Length-field framing:** phần đầu thông điệp chứa độ dài payload. Netty cung cấp **LengthFieldBasedFrameDecoder** và **LengthFieldPrepender**.
- **Fixed-length framing:** mọi frame có kích thước cố định.

Ví dụ dùng dòng văn bản kết thúc bằng newline. Pipeline sẽ tách frame trước, sau đó mới decode UTF-8. Thứ tự này giúp decoder nhận được một thông điệp hoàn chỉnh ngay cả khi các byte của thông điệp đến qua nhiều lần đọc socket.

## 3. Chuẩn bị dependency

Thêm dependency Netty vào project Java, ví dụ artifact **io.netty:netty-all**. Dùng phiên bản Netty 4.1.x cụ thể đã được dự án quản lý thống nhất; không để phiên bản giữa các module Netty bị lệch nhau.

Các ví dụ dưới đây dùng API Netty 4.x và Java có **StandardCharsets.UTF_8**. Đặt bốn lớp **EchoServer**, **EchoServerHandler**, **EchoClient** và **EchoClientHandler** trong cùng package để có thể biên dịch và chạy cùng nhau.

## 4. Xây dựng TCP echo server

Server bind vào cổng **8080**, chấp nhận kết nối TCP và cài pipeline cho từng kết nối con. Pipeline gồm decoder tách dòng, decoder chuyển byte thành chuỗi UTF-8, encoder chuyển chuỗi thành byte và handler echo.

### 4.1. Lớp khởi động server

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class EchoServer {
    public static void main(String[] args) throws InterruptedException {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8080;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline()
                                    .addLast(new LineBasedFrameDecoder(8192))
                                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                                    .addLast(new EchoServerHandler());
                        }
                    });

            Channel serverChannel = bootstrap.bind(port).sync().channel();
            System.out.println("Echo server listening on port " + port);

            // Chờ server Channel đóng; việc chờ diễn ra trên main thread.
            serverChannel.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully();
            bossGroup.shutdownGracefully();
        }
    }
}
```

**ServerBootstrap** được cấu hình với boss và worker group. **NioServerSocketChannel** chọn triển khai server socket dựa trên Java NIO. **childHandler** cấu hình pipeline cho từng socket kết nối tới server; **handler** mới là handler dành cho server Channel.

**bind(port).sync()** chờ thao tác bind hoàn tất. **closeFuture().sync()** giữ main thread chờ server Channel đóng. Hai lệnh chờ này không chạy trong handler và không chặn EventLoop xử lý I/O.

### 4.2. Handler nhận và echo dữ liệu

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoServerHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext context, String message) {
        System.out.println("Received: " + message);
        context.writeAndFlush(message + "\n");
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext context, Throwable cause) {
        cause.printStackTrace();
        context.close();
    }
}
```

Khi dữ liệu inbound đi qua **LineBasedFrameDecoder** và **StringDecoder**, handler nhận một **String** không còn ký tự newline ở cuối. Handler ghi lại nội dung kèm **\n**; **StringEncoder** chuyển chuỗi đó thành byte UTF-8 để ghi xuống socket.

**SimpleChannelInboundHandler<String>** phù hợp ở đây vì đối tượng đầu vào là **String**, không phải tài nguyên có reference count. Nếu handler nhận **ByteBuf**, cần hiểu rõ quy tắc release của Netty trước khi giữ hoặc chuyển buffer sang một thao tác bất đồng bộ.

## 5. Xây dựng TCP echo client

Client kết nối tới **127.0.0.1:8080**, gửi một dòng khi Channel active, nhận dòng echo và đóng kết nối.

### 5.1. Lớp khởi động client

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0 ? args[0] : "127.0.0.1";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 8080;

        EventLoopGroup group = new NioEventLoopGroup();

        try {
            Bootstrap bootstrap = new Bootstrap();

            bootstrap.group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline()
                                    .addLast(new LineBasedFrameDecoder(8192))
                                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                                    .addLast(new EchoClientHandler());
                        }
                    });

            Channel channel = bootstrap.connect(host, port).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

**Bootstrap** cấu hình một client Channel. **NioSocketChannel** là TCP socket phía client. **connect(host, port).sync()** chờ kết nối hoàn tất; nếu server chưa chạy hoặc không thể truy cập, thao tác này sẽ thất bại và đi vào luồng xử lý lỗi.

### 5.2. Handler gửi và nhận echo

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoClientHandler extends SimpleChannelInboundHandler<String> {
    @Override
    public void channelActive(ChannelHandlerContext context) {
        context.writeAndFlush("hello from Netty client\n");
    }

    @Override
    protected void channelRead0(ChannelHandlerContext context, String message) {
        System.out.println("Received echo: " + message);
        context.close();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext context, Throwable cause) {
        cause.printStackTrace();
        context.close();
    }
}
```

**channelActive** được gọi khi kết nối đã sẵn sàng. Client gửi chuỗi có newline để server có thể hoàn tất một frame. Khi nhận được phản hồi, client in nội dung rồi đóng Channel. **closeFuture().sync()** trong main thread kết thúc sau khi Channel đóng.

## 6. Chạy và quan sát kết quả

Biên dịch bốn lớp cùng dependency Netty trong project. Mở hai terminal:

**Terminal 1 — khởi động server**

```bash
java EchoServer 8080
```

Kết quả dự kiến:

```text
Echo server listening on port 8080
Received: hello from Netty client
```

**Terminal 2 — chạy client**

```bash
java EchoClient 127.0.0.1 8080
```

Kết quả dự kiến:

```text
Received echo: hello from Netty client
```

Có thể dùng một TCP client khác, chẳng hạn **nc**, để kiểm tra server độc lập với lớp client Netty:

```bash
nc 127.0.0.1 8080
```

Nhập **hello** rồi nhấn Enter. Server nhận một frame và gửi lại **hello** kèm newline. Lệnh **nc** có thể không có sẵn trên mọi hệ điều hành; khi đó hãy dùng **EchoClient** hoặc một TCP client tương đương.

## 7. Đọc luồng sự kiện trong pipeline

Với pipeline được thêm theo thứ tự:

```java
channel.pipeline()
        .addLast(new LineBasedFrameDecoder(8192))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new StringEncoder(StandardCharsets.UTF_8))
        .addLast(new EchoServerHandler());
```

Sự kiện inbound đi từ đầu pipeline tới cuối pipeline:

1. Socket nhận byte và Netty đưa dữ liệu vào pipeline.
2. **LineBasedFrameDecoder** tích lũy byte cho đến khi gặp newline, sau đó phát ra một frame.
3. **StringDecoder** chuyển frame byte thành **String** bằng UTF-8.
4. **EchoServerHandler.channelRead0** xử lý chuỗi và yêu cầu ghi phản hồi.

Sự kiện outbound đi theo chiều ngược lại, từ handler về phía đầu pipeline. Khi **EchoServerHandler** gọi **context.writeAndFlush(String)**, **StringEncoder** ở phía trước handler nhận chuỗi và mã hóa thành **ByteBuf**. Netty tiếp tục ghi buffer xuống socket.

Hai chiều này giải thích vì sao decoder thường được đặt trước business handler, còn encoder phải nằm trên đường outbound từ business handler về socket. Nếu đặt encoder sau handler trong ví dụ này, lệnh ghi bắt đầu từ context của handler sẽ không đi ngược qua encoder đó.

**ChannelInitializer** chỉ thiết lập pipeline khi Channel được tạo. Mỗi kết nối con có pipeline riêng và nhận một instance **EchoServerHandler** mới trong ví dụ này. Nếu muốn chia sẻ một handler giữa nhiều Channel, handler phải được thiết kế thread-safe và đánh dấu **@ChannelHandler.Sharable** theo đúng điều kiện của Netty.

## 8. ByteBuf và quyền sở hữu bộ nhớ

Ví dụ chính dùng **StringDecoder** và **StringEncoder**, vì vậy business handler làm việc với **String**. Codec chịu trách nhiệm chuyển đổi byte và đối tượng. Khi làm việc trực tiếp với **ByteBuf**, cần tuân thủ reference counting:

- Một **ByteBuf** được cấp phát có reference count ban đầu thường là **1**.
- **SimpleChannelInboundHandler<ByteBuf>** mặc định tự release message inbound sau khi **channelRead0** kết thúc.
- Nếu cần chuyển buffer đó sang outbound write hoặc giữ lại sau callback, phải tăng reference count hoặc tạo bản sao trước khi handler tự release.
- Sau khi chuyển quyền sở hữu cho outbound pipeline, không tự release thêm lần nữa nếu không còn reference riêng của mình.

Ví dụ raw echo handler có thể giữ lại một view của buffer trước khi ghi:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class RawEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext context, ByteBuf message) {
        context.writeAndFlush(message.retainedDuplicate());
    }
}
```

**retainedDuplicate()** tạo một view có reader/writer index riêng và tăng reference count của vùng nhớ dùng chung. Sau khi callback kết thúc, **SimpleChannelInboundHandler** release message inbound; reference được giữ lại vẫn thuộc outbound write. Khi Netty hoàn tất hoặc loại bỏ outbound message, reference đó được release. Nếu dùng **duplicate()** không retain rồi để handler tự release message, outbound write có thể truy cập buffer đã được giải phóng.

Nếu muốn buffer độc lập, có thể copy dữ liệu thay vì chia sẻ vùng nhớ. Việc copy tốn thêm chi phí bộ nhớ và CPU nhưng đơn giản hóa quyền sở hữu. Chọn cách nào tùy vào thời gian sống của dữ liệu và yêu cầu hiệu năng.

## 9. EventLoop và những việc không nên làm trong handler

Netty dùng EventLoop để xử lý sự kiện socket và callback. Một EventLoop có thể phục vụ nhiều Channel; callback của một Channel được xử lý tuần tự trên EventLoop gắn với Channel đó. Mô hình này giảm nhu cầu khóa khi truy cập trạng thái riêng của Channel, nhưng khiến một handler chặn lâu có thể làm chậm nhiều kết nối.

Tránh thực hiện trực tiếp trong handler các công việc như:

- Gọi HTTP hoặc database theo kiểu đồng bộ và chờ kết quả.
- Đọc/ghi file lớn theo cách blocking.
- **Thread.sleep()** hoặc chờ một lock có thể bị giữ lâu.
- Chạy vòng lặp CPU nặng hoặc xử lý dữ liệu không có giới hạn.

Nếu cần công việc blocking, chuyển nó sang executor có giới hạn số luồng và hàng đợi. Sau khi có kết quả, gửi phản hồi qua Channel. Không tạo một thread mới cho mỗi message; cách đó khó kiểm soát tài nguyên khi tải tăng.

Các lệnh **bind(...).sync()**, **connect(...).sync()** và **closeFuture().sync()** trong ví dụ được gọi từ main thread. Chúng chờ kết quả ở luồng khởi động và không phải lời gọi chặn được đặt bên trong handler.

## 10. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| **Connection refused** | Server chưa chạy, sai host/port hoặc cổng không được lắng nghe | Kiểm tra log bind của server và địa chỉ client kết nối |
| **Address already in use** | Cổng đã được tiến trình khác sử dụng | Chọn cổng khác hoặc xác định tiến trình đang giữ cổng |
| Client gửi dữ liệu nhưng server chưa phản hồi | Dòng chưa có newline nên decoder chưa phát frame | Gửi **\n** hoặc đổi sang framing phù hợp giao thức |
| **TooLongFrameException** | Frame vượt giới hạn **8192** byte | Kiểm tra dữ liệu gửi và thống nhất giới hạn frame |
| Ký tự tiếng Việt bị lỗi | Hai phía dùng charset khác nhau hoặc decode trước khi frame hoàn chỉnh | Dùng UTF-8 nhất quán và tách frame trước **StringDecoder** |
| EventLoop phản hồi chậm | Handler chạy blocking hoặc xử lý CPU quá lâu | Đo thời gian callback và chuyển tác vụ blocking sang executor |
| **IllegalReferenceCountException** | Release buffer quá sớm, release hai lần hoặc dùng buffer sau khi đã chuyển quyền sở hữu | Kiểm tra nơi cấp phát, retain, chuyển giao và release **ByteBuf** |

Khi debug, ghi log các sự kiện quan trọng như **channelActive**, **channelInactive**, **exceptionCaught**, địa chỉ remote và kích thước frame. Không ghi toàn bộ payload nhạy cảm vào log. Đảm bảo handler đóng Channel khi gặp lỗi không thể phục hồi, đồng thời ghi nhận nguyên nhân để điều tra.

## 11. Kiểm thử handler bằng EmbeddedChannel

**EmbeddedChannel** cho phép kiểm thử pipeline trong bộ nhớ mà không cần mở TCP socket thật. Đây là cách nhanh để xác minh decoder, encoder và handler phối hợp đúng. Ví dụ dưới đây dùng JUnit 5 để kiểm tra server handler:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class EchoServerHandlerTest {
    @Test
    void echoesOneLine() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new EchoServerHandler()
        );

        try {
            channel.writeInbound(
                    Unpooled.copiedBuffer("ping\n", StandardCharsets.UTF_8)
            );

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("ping\n", response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test đưa một frame byte vào pipeline, đọc outbound **ByteBuf** và xác nhận nội dung echo. Test chủ động release buffer đã lấy ra; **finishAndReleaseAll()** dọn các message còn lại trong EmbeddedChannel. Bài test này xác minh xử lý pipeline, nhưng không thay thế integration test cho bind, connect, timeout, đóng socket hoặc lỗi mạng thật.

Các trường hợp nên bổ sung khi mở rộng bài thực hành:

- Gửi hai dòng trong một lần ghi và xác minh server trả về đủ hai frame.
- Chia một dòng thành nhiều lần ghi để kiểm tra decoder tích lũy byte.
- Gửi frame dài hơn giới hạn và xác minh kết nối được xử lý theo chính sách lỗi.
- Kiểm tra client khi server đóng kết nối trước khi gửi phản hồi.

## 12. Hướng mở rộng khi đưa vào ứng dụng

Ví dụ hiện tại phù hợp để học luồng TCP cơ bản. Khi phát triển thành dịch vụ thực tế, cần bổ sung các chính sách theo giao thức và tải:

- **Timeout và lifecycle:** cấu hình connect timeout, idle timeout và xử lý đóng kết nối có kiểm soát.
- **Backpressure:** đặt giới hạn cho hàng đợi ghi; theo dõi **Channel.isWritable()** và sự kiện **channelWritabilityChanged** để điều tiết tốc độ phát dữ liệu. Tránh giữ một lượng message không giới hạn trong bộ nhớ.
- **TLS:** thêm **SslHandler** ở đầu pipeline để mã hóa/giải mã dữ liệu trước các frame decoder và codec ứng dụng. Cấu hình chứng thư và xác minh danh tính peer phù hợp môi trường.
- **Protocol validation:** giới hạn kích thước frame, kiểm tra dữ liệu đầu vào và xử lý thông điệp không hợp lệ.
- **Observability:** đo số kết nối, số byte, độ trễ, lỗi decode, thời gian xử lý handler và số lần Channel trở nên không writable.
- **Graceful shutdown:** ngừng nhận kết nối mới, xử lý hoặc từ chối công việc còn lại theo chính sách, đóng Channel và shutdown EventLoopGroup.

Không nên coi TCP echo là giao thức ứng dụng hoàn chỉnh. Một dịch vụ thực cần xác định định dạng frame, phiên bản giao thức, xác thực, quyền truy cập, timeout và hành vi khi client gửi dữ liệu sai.

## 13. Bài tập tự thực hành

1. Thay thông điệp cố định trong **EchoClientHandler** bằng chuỗi nhận từ tham số dòng lệnh. Luôn thêm newline để kết thúc frame.
2. Thay **LineBasedFrameDecoder** bằng **LengthFieldBasedFrameDecoder** và **LengthFieldPrepender**. Mô tả cấu trúc header chứa độ dài và thứ tự byte.
3. Cho phép client gửi nhiều dòng trước khi đóng Channel. Server phải echo từng dòng đúng thứ tự.
4. Thêm log cho **channelActive**, **channelInactive** và **exceptionCaught**; đối chiếu log hai phía khi client chủ động đóng kết nối.
5. Thêm TLS vào pipeline và xác minh client chỉ kết nối thành công khi trust cấu hình đúng.
6. Tạo tải nhiều client đồng thời; quan sát EventLoop, độ trễ và trạng thái writable khi tốc độ gửi vượt tốc độ xử lý.

## 14. Câu hỏi kiểm tra

**Vì sao server không thể giả định một lần channelRead tương ứng với một lần write từ client?**

Vì TCP cung cấp luồng byte liên tục. Phân đoạn dữ liệu phụ thuộc vào socket, hệ điều hành và thời điểm đọc; ranh giới message của ứng dụng không được bảo toàn. Cần framing để tái tạo thông điệp.

**Vì sao LineBasedFrameDecoder phải đứng trước StringDecoder?**

Decoder cần xác định ranh giới frame trên byte stream trước khi chuyển frame hoàn chỉnh thành chuỗi. Nếu decode từng mảnh byte tùy ý trước, ranh giới ký tự UTF-8 nhiều byte cũng có thể bị chia cắt.

**writeAndFlush thực hiện hai việc gì?**

**write** đưa message vào outbound pipeline/buffer; **flush** yêu cầu Netty đẩy dữ liệu đã ghi về phía transport. Có thể gom nhiều lần **write** rồi flush một lần để giảm số lần flush khi phù hợp.

**Vì sao không nên gọi API blocking trong handler?**

Handler chạy trên EventLoop. Khi callback chờ I/O hoặc lock, EventLoop không thể xử lý các sự kiện khác của những Channel được gán cho nó, làm tăng độ trễ và giảm khả năng phục vụ.

**Khi nào cần retainedDuplicate() trong raw echo handler?**

Khi handler dùng **SimpleChannelInboundHandler<ByteBuf>** và muốn chuyển dữ liệu inbound sang outbound sau callback. Handler tự release message khi callback kết thúc, nên cần giữ thêm một reference cho outbound write. **retainedDuplicate()** tăng reference count và tạo view với index riêng.

Hoàn thành bài thực hành khi bạn có thể chạy server và client, giải thích được luồng inbound/outbound của pipeline, chứng minh framing hoạt động với dữ liệu bị chia nhỏ, và mô tả đúng quyền sở hữu buffer cùng vai trò của EventLoop.
