# Client, server và giao thức có thể xây dựng bằng Netty

## 1. Netty được dùng để xây dựng loại ứng dụng nào?

**Netty** là framework mạng bất đồng bộ cho Java, cung cấp nền tảng để triển khai **client** (chủ động kết nối hoặc gửi dữ liệu), **server** (lắng nghe và xử lý dữ liệu từ các client) và các **giao thức ứng dụng** chạy trên những transport như TCP hoặc UDP. Netty giúp quản lý kết nối, đọc/ghi dữ liệu, xử lý sự kiện, buffer và pipeline; quy tắc nghiệp vụ và định dạng thông điệp vẫn do ứng dụng hoặc thư viện giao thức quyết định.

Trong phạm vi **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu là nắm được cách ghép `Bootstrap`/`ServerBootstrap`, `EventLoop`, `Channel`, `ChannelPipeline`, handler và codec để tạo hệ thống mạng có thể kiểm thử và vận hành an toàn. Các ví dụ bên dưới sử dụng API quen thuộc của **Netty 4.1.x** (Java); khi dùng phiên bản khác, cần đối chiếu tài liệu và dependency tương ứng.

Một số tình huống phù hợp:

- **TCP server:** máy chủ chat, trò chơi nhiều người, điều khiển thiết bị, RPC nội bộ, gateway hoặc proxy kết nối lâu dài.
- **TCP client:** kết nối dịch vụ từ xa, thu thập dữ liệu, agent gửi telemetry, client giao thức nhị phân riêng.
- **HTTP server/client:** API gateway, reverse proxy, endpoint web hoặc thành phần trao đổi HTTP.
- **WebSocket server/client:** bảng điều khiển cập nhật liên tục, thông báo thời gian thực, phiên tương tác hai chiều.
- **UDP endpoint:** discovery, DNS, telemetry dạng datagram, trò chơi thời gian thực với cơ chế xử lý mất gói ở tầng ứng dụng.

Netty không tự bảo đảm tính đúng đắn của protocol, không tự lưu dữ liệu nghiệp vụ và không biến một tác vụ CPU nặng hoặc lệnh gọi database đồng bộ thành bất đồng bộ chỉ vì được gọi trong handler.

## 2. Những khối cơ bản dùng chung cho client và server

| Thành phần | Vai trò | Trong trường hợp nào? |
| --- | --- | --- |
| `ServerBootstrap` | Cấu hình server TCP: nhóm chấp nhận kết nối, nhóm xử lý I/O, loại `Channel`, pipeline cho từng kết nối. | Server TCP. |
| `Bootstrap` | Cấu hình một kết nối hoặc endpoint: transport, `EventLoopGroup`, pipeline, kết nối/bind. | TCP client, UDP client/server. |
| `EventLoopGroup` / `EventLoop` | Các luồng xử lý tác vụ I/O và callback. Một `Channel` thường gắn với một `EventLoop` trong vòng đời hoạt động. | Cả hai. |
| `Channel` | Đại diện kết nối TCP hoặc socket UDP; hỗ trợ đọc/ghi, cấu hình và đóng. | Cả hai. |
| `ChannelPipeline` | Chuỗi handler để xử lý dữ liệu vào, dữ liệu ra và các sự kiện. | Mỗi `Channel`. |
| `ChannelInboundHandler` / `ChannelOutboundHandler` | Xử lý sự kiện nhận/đọc và ghi/biến đổi dữ liệu theo hai hướng. | Theo protocol. |
| `ByteBuf` | Vùng đệm byte có chỉ số đọc/ghi, có thể dùng bộ nhớ trực tiếp và reference counting. | Khi xử lý dữ liệu nhị phân. |
| `ChannelFuture` / `ChannelPromise` | Quan sát kết quả bất đồng bộ của bind, connect, write, close. | Cả hai. |

Luồng xử lý của một TCP server có thể hình dung như sau:

```mermaid
flowchart LR
    C[Client TCP] --> S[ServerSocketChannel]
    S --> B[Boss EventLoop: accept]
    B --> W[Worker EventLoop: I/O]
    W --> P[ChannelPipeline]
    P --> D[Framing và decode]
    D --> H[Handler nghiệp vụ]
    H --> E[Encode và write]
    E --> C
```

`ServerBootstrap` dùng **boss group** để tiếp nhận kết nối và **worker group** để quản lý các channel đã kết nối. `Bootstrap` của TCP client thường chỉ dùng một `EventLoopGroup`. Với UDP, không có bước `accept` tạo một TCP channel riêng cho mỗi client: một `DatagramChannel` có thể nhận nhiều datagram từ nhiều địa chỉ.

`ChannelPipeline` có hướng đi quan trọng:

- **Inbound:** byte nhận từ socket đi qua framing decoder, decoder dữ liệu, rồi handler nghiệp vụ.
- **Outbound:** lệnh `write` từ handler nghiệp vụ đi ngược qua các outbound handler (ví dụ encoder), rồi tới socket.

Thứ tự và loại handler phải phù hợp: đặt framing **trước** bước giải mã thông điệp; khi ghi, bảo đảm encoder nhận đúng kiểu đối tượng mà nghiệp vụ tạo ra.

## 3. Các giao thức có thể triển khai trên Netty

Netty hỗ trợ xây dựng nhiều giao thức; một số có codec có sẵn, một số cần thư viện bổ sung hoặc protocol do nhóm phát triển thiết kế.

| Transport / giao thức | Mô hình trao đổi | Thành phần Netty thường dùng | Ứng dụng ví dụ và điểm cần chú ý |
| --- | --- | --- | --- |
| **TCP thuần + giao thức riêng** | Luồng byte hai chiều, có thứ tự, bảo đảm truyền lại ở tầng TCP. | `NioSocketChannel`, `NioServerSocketChannel`, framing decoder, encoder/decoder tùy biến. | Chat, game state, RPC nhị phân; **phải** tự xác định ranh giới thông điệp. |
| **HTTP/1.1** | Request/response trên TCP; có thể giữ kết nối. | `HttpServerCodec`/`HttpClientCodec`, `HttpObjectAggregator` khi phù hợp, HTTP message handler. | REST API, API gateway; kiểm soát kích thước body và keep-alive. |
| **WebSocket** | Kết nối hai chiều lâu dài sau HTTP upgrade. | HTTP codec + `WebSocketServerProtocolHandler` hoặc handshake/client handler tương ứng. | Chat, notification, dashboard; giới hạn kích thước frame, heartbeat và kiểm tra nguồn gốc truy cập khi cần. |
| **HTTP/2** | Nhiều stream song song trên một kết nối TCP. | `Http2FrameCodec`, `Http2MultiplexHandler` và stream handler. | RPC, gateway; cần hiểu flow control, stream lifecycle và cơ chế thương lượng giao thức/TLS. |
| **UDP datagram** | Mỗi datagram độc lập, không bảo đảm đến hoặc đúng thứ tự. | `NioDatagramChannel`, `DatagramPacket`, `SimpleChannelInboundHandler<DatagramPacket>`. | Discovery, telemetry, trò chơi; phải thiết kế retry, thứ tự hoặc xác thực nếu bài toán yêu cầu. |
| **DNS** | Chủ yếu truy vấn/đáp ứng qua UDP; có trường hợp dùng TCP. | Thành phần codec/resolver DNS của Netty. | Resolver, hạ tầng mạng; cần timeout, cache và xử lý các loại bản ghi đúng chuẩn. |
| **MQTT** | Publish/subscribe với gói tin và trạng thái phiên. | Codec MQTT của Netty kết hợp state machine và broker/client logic. | IoT, message gateway; codec không tự thay thế toàn bộ broker. |
| **gRPC trên HTTP/2** | RPC có schema và stream. | gRPC Java có transport dựa trên Netty; thường dùng thư viện gRPC thay vì tự lắp từng frame HTTP/2. | Microservice, service-to-service; quy tắc protobuf/RPC thuộc thư viện gRPC. |
| **QUIC / HTTP/3** | Multiplexed streams trên UDP, tích hợp TLS ở tầng QUIC. | Cần stack/thư viện QUIC tương thích (không phải phần TCP/UDP cơ bản của Netty). | Kết nối độ trễ thấp; không thể lấy `NioDatagramChannel` rồi coi như đã có QUIC. |

**TLS** không phải một ứng dụng server riêng: `SslHandler` bổ sung lớp mã hóa/xác thực lên giao thức phù hợp như TCP tùy biến, HTTP/1.1 hoặc HTTP/2. Trước khi chọn giao thức, cần xác định ranh giới thông điệp, mức bảo đảm truyền nhận, yêu cầu độ trễ, tương thích client và khả năng giám sát.

## 4. Ví dụ: TCP echo server với thông điệp kết thúc bằng xuống dòng

Ví dụ đơn giản nhất là một server nhận từng dòng văn bản rồi trả về dòng có tiền tố `ECHO: `. Để phân biệt **một message** với **một lần đọc socket**, quy ước mỗi message kết thúc bằng `\n` và giới hạn mỗi frame tối đa 8.192 byte.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TcpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                ctx.writeAndFlush("ECHO: " + line + "\n");
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                cause.printStackTrace();
                                ctx.close();
                            }
                        });
                    }
                });

            ChannelFuture bound = server.bind(8080).sync();
            System.out.println("TCP echo server listening on 8080");
            bound.channel().closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Trong ví dụ này:

1. `ServerBootstrap` bind cổng 8080 và tạo pipeline mới **cho mỗi kết nối TCP**.
2. `LineBasedFrameDecoder` gom dữ liệu nhận thành từng dòng, bỏ dấu phân cách và từ chối frame vượt giới hạn cấu hình.
3. `StringDecoder` biến `ByteBuf` chứa một dòng thành `String`; `StringEncoder` làm chiều ngược lại khi trả dữ liệu.
4. `SimpleChannelInboundHandler<String>` xử lý message đã giải mã. `sync()` chỉ dùng trên **luồng main** khi khởi động/chờ đóng, không gọi trong callback chạy trên `EventLoop`.

**Giới hạn của demo:** chưa có TLS, xác thực, timeout nhàn rỗi, giới hạn tổng số kết nối, rate limiting và quản lý lỗi quy mô production. Để tránh làm một client gửi dòng quá dài ảnh hưởng bộ nhớ, decoder đã đặt giới hạn 8 KiB; ứng dụng thực tế phải chọn giới hạn theo yêu cầu protocol.

## 5. Ví dụ: TCP client tương ứng

TCP client dùng `Bootstrap` và `NioSocketChannel`. Sau khi kết nối, `channelActive` gửi một dòng; khi nhận phản hồi, client đóng kết nối.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TcpEchoClient {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new SimpleChannelInboundHandler<String>() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                ctx.writeAndFlush("xin chào Netty\n");
                            }

                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                System.out.println("Phản hồi: " + line);
                                ctx.close();
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                cause.printStackTrace();
                                ctx.close();
                            }
                        });
                    }
                });

            Channel channel = client.connect("127.0.0.1", 8080)
                                    .sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Nếu chạy server trước rồi chạy client, kết quả dự kiến tại client là `Phản hồi: ECHO: xin chào Netty`. Gửi `"a\nb\n"` là **hai** message; gửi từng phần `"xin "`, `"chào\n"` vẫn là **một** message vì decoder chờ dấu kết thúc dòng. Đây là lý do không được coi mỗi sự kiện `channelRead` là một message hoàn chỉnh.

Trong ứng dụng thực, `connect()`, `writeAndFlush()` và `close()` đều trả về future để quan sát kết quả; nên sử dụng listener/callback, hạn chế `sync()` hoặc `await()` chỉ ở luồng khởi động hay điều phối bên ngoài event loop.

## 6. Định nghĩa giao thức TCP: framing, codec, state

**TCP là luồng byte, không có ranh giới thông điệp.** Nếu gửi hai gói nghiệp vụ liên tiếp, bên nhận có thể đọc chúng trong một lần hoặc nhiều lần khác nhau. Vì vậy, một giao thức TCP tùy biến cần ít nhất ba quyết định:

1. **Framing:** một thông điệp kết thúc ở đâu? Dùng ký tự phân cách, độ dài ở header hay khung có kích thước cố định?
2. **Encoding:** dữ liệu bên trong là UTF-8, JSON, protobuf, nhị phân tự thiết kế hay định dạng khác?
3. **Protocol state:** sau khi kết nối có cần handshake, xác thực, request ID, timeout, heartbeat, version hoặc thứ tự trạng thái không?

Các chiến lược framing thường gặp:

| Kiểu frame | Netty handler gợi ý | Phù hợp khi |
| --- | --- | --- |
| Kết thúc bằng `\n` | `LineBasedFrameDecoder` | Giao thức văn bản đơn giản; phải giới hạn độ dài dòng. |
| Kết thúc bằng delimiter tùy chọn | `DelimiterBasedFrameDecoder` | Giao thức có marker rõ ràng. |
| Header chứa độ dài phần body | `LengthFieldBasedFrameDecoder` | Thông điệp nhị phân/JSON/protobuf nhiều loại kích thước. |
| Mỗi frame dài đúng N byte | `FixedLengthFrameDecoder` | Bản tin có cấu trúc cố định. |

Ví dụ giao thức có **4 byte đầu là chiều dài payload**, theo byte order mặc định big-endian:

```java
// Inbound: đọc tối đa 1 MiB cho toàn bộ frame, gồm header.
pipeline.addLast(new LengthFieldBasedFrameDecoder(
    1_048_576, // maxFrameLength
    0,         // lengthFieldOffset
    4,         // lengthFieldLength
    0,         // lengthAdjustment
    4          // initialBytesToStrip: bỏ header độ dài
));

// Outbound: thêm header 4 byte trước payload ByteBuf.
pipeline.addLast(new LengthFieldPrepender(4));
```

Đoạn cấu hình minh họa cần đặt trong pipeline với các import `io.netty.handler.codec.LengthFieldBasedFrameDecoder` và `LengthFieldPrepender`. Decoder có thể trả về `ByteBuf` phần payload để handler hoặc decoder tiếp theo xử lý. `LengthFieldPrepender` chỉ ghi **độ dài**, không tự biến một POJO/`String` thành payload; encoder tạo `ByteBuf` phải được cấu hình sao cho chiều outbound chạy qua encoder đó **trước** khi chạy qua prepender. Hai đầu kết nối cũng phải thống nhất byte order, giới hạn độ dài, phiên bản protocol và ý nghĩa của từng field.

Với giao thức có request/response, nên xác định thêm `requestId`, mapping phản hồi, giới hạn số request đang chờ, quy tắc timeout/retry và cách xử lý disconnect. Retry không có kiểm soát có thể tạo thao tác trùng lặp; nên xét tính **idempotent** của từng lệnh.

## 7. Ví dụ UDP: nhận và trả lại một datagram

UDP không tạo kết nối TCP và không tự truyền lại gói tin bị mất. Với Netty, `DatagramPacket` chứa `content()` (`ByteBuf`) và `sender()` (địa chỉ người gửi). Một endpoint có thể dùng `Bootstrap.bind()` trên `NioDatagramChannel` như sau:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class UdpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap endpoint = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx, DatagramPacket packet) {
                        ByteBuf request = packet.content();
                        ByteBuf response = ctx.alloc().buffer(request.readableBytes());
                        response.writeBytes(request,
                            request.readerIndex(), request.readableBytes());
                        ctx.writeAndFlush(new DatagramPacket(response, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        cause.printStackTrace();
                        ctx.close();
                    }
                });

            Channel channel = endpoint.bind(9000).sync().channel();
            System.out.println("UDP echo server listening on 9000");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

`SimpleChannelInboundHandler<DatagramPacket>` tự giải phóng reference của datagram **đầu vào** sau khi `channelRead0` kết thúc. Ở ví dụ trên, dữ liệu được **copy** sang `ByteBuf` khác trước khi gửi ra, vì datagram đầu vào sẽ được release; `writeAndFlush` tiếp quản message đầu ra. Khi hệ thống dùng `retain()`/`retainedDuplicate()` để tránh copy, phải theo dõi chính xác quyền sở hữu reference.

UDP hữu ích cho thông điệp nhỏ, nhưng không nên giả định mọi datagram được gửi đều tới nơi, đến một lần duy nhất hoặc đến đúng thứ tự. Nên cân nhắc **MTU**, fragmentation, chống giả mạo nguồn, giới hạn kích thước và cách kiểm soát lưu lượng. Nếu cần truyền tin cậy và có thứ tự, TCP thường là lựa chọn ban đầu đơn giản hơn, trừ khi protocol có yêu cầu cụ thể khác.

## 8. HTTP, WebSocket và HTTP/2 được ghép vào pipeline ra sao?

Với HTTP/1.1, Netty cung cấp decoder/encoder HTTP; phần routing, xác thực, xử lý API và tạo response vẫn là công việc của ứng dụng. Một pipeline server đơn giản có thể có thứ tự:

```text
Socket TCP
  -> [SslHandler, nếu chạy HTTPS]
  -> HttpServerCodec
  -> HttpObjectAggregator (nếu muốn gom body, có giới hạn)
  -> Handler xác thực, routing và xử lý HTTP
```

`HttpObjectAggregator` chuyển chuỗi HTTP content thành full message để lập trình thuận tiện, nhưng **gom toàn bộ body vào bộ nhớ** trong giới hạn cấu hình. Upload lớn nên được đọc theo stream/chunk, có giới hạn kích thước và chính sách kiểm soát bộ nhớ phù hợp.

WebSocket bắt đầu bằng HTTP upgrade; pipeline có thể gồm:

```java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(65_536));
pipeline.addLast(new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast(new SimpleChannelInboundHandler<TextWebSocketFrame>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        ctx.writeAndFlush(new TextWebSocketFrame(frame.text()));
    }
});
```

Trong snippet này cần import handler HTTP, WebSocket và channel tương ứng; khung gửi ra là **frame mới**, vì frame nhận vào sẽ được tự release sau callback. Ứng dụng thực tế còn phải kiểm soát handshake, origin/chính sách truy cập, authentication, ping/pong, giới hạn frame và đóng kết nối có trật tự.

HTTP/2 không chỉ là thêm `HttpServerCodec` vào TCP: cần codec HTTP/2, xử lý stream độc lập, flow control, HTTP/2 headers, thiết lập TLS/ALPN hoặc cơ chế negotiation phù hợp. Nếu xây dựng dịch vụ gRPC, thường nên để thư viện gRPC đảm nhận framing và trạng thái RPC thay vì tự cài đặt trên raw HTTP/2 handler.

## 9. Những điều cần đảm bảo khi triển khai thật

### Không chặn `EventLoop`

Handler I/O nên thực hiện nhanh. Nếu một handler gọi JDBC đồng bộ, đọc file lớn, `Thread.sleep()`, `Future.sync()` hoặc tính toán CPU nặng ngay trên `EventLoop`, các channel cùng dùng luồng đó có thể bị chậm. Với công việc có thể block, chuyển sang executor được quản lý hoặc dùng API bất đồng bộ; kiểm soát kích thước queue, timeout và cách chuyển kết quả về channel. Một cách gắn handler nặng sang executor riêng là `pipeline.addLast(executorGroup, handler)`, song không có nghĩa rằng một công việc blocking không giới hạn sẽ tự hết nguy cơ quá tải.

### Quản lý `ByteBuf` và reference counting

Nhiều `ByteBuf` dùng reference counting. Trong `SimpleChannelInboundHandler<ByteBuf>`, Netty thường tự release message inbound khi callback kết thúc; trong `ChannelInboundHandlerAdapter`, ứng dụng phải **chuyển tiếp, chuyển quyền sở hữu hoặc release** message đúng cách. Nếu cần giữ buffer qua callback, có thể dùng `retain()` và đảm bảo tương ứng một lần `release()`. Không sử dụng buffer sau khi `refCnt()` đã về 0. Đoạn UDP ở trên copy dữ liệu để làm rõ vòng đời bộ nhớ; không giữ `packet.content()` trong danh sách hoặc task async khi callback đã trả về nếu chưa retain/copy.

### Backpressure và an toàn ghi dữ liệu

`writeAndFlush()` trả về `ChannelFuture`; nó không bảo đảm đầu nhận đã xử lý nghiệp vụ. Nếu producer gửi nhanh hơn socket truyền, dữ liệu có thể tích tụ ở phía outbound. Sử dụng `WriteBufferWaterMark` và theo dõi `channel.isWritable()`/`channelWritabilityChanged()` để giảm hoặc tạm dừng tốc độ tạo message; xử lý lỗi ghi bằng future listener. `isWritable()` là tín hiệu điều tiết, **không phải** giới hạn bộ nhớ cứng; vẫn cần giới hạn queue và số request trong ứng dụng. Khi tắt `AUTO_READ` để chặn inbound, phải có cơ chế bật lại để tránh nghẽn vô thời hạn.

### TLS, xác thực và bảo vệ giao thức

Với TCP/HTTP cần mã hóa, tạo `SslContext` bằng cấu hình certificate và private key hợp lệ; thêm `SslHandler` **trước các codec ứng dụng** trong pipeline để giải mã TLS trước khi xử lý dữ liệu. Client TLS phải xác minh chuỗi tin cậy và **hostname** của server; không dùng trust-all trong production. Phải đặt hạn chế với độ dài frame, HTTP header/body, số kết nối, tốc độ yêu cầu, handshake timeout và logging dữ liệu nhạy cảm. `SslHandler` không thay thế kiểm tra quyền truy cập ở tầng nghiệp vụ.

### Quan sát và kiểm thử

Theo dõi số kết nối đang mở, thời gian handshake, latency xử lý, queue outbound, lỗi decode, số lần reconnect, timeout và memory leak. `EmbeddedChannel` cho phép kiểm thử decoder/handler mà không cần mở cổng mạng. Ví dụ kiểm tra TCP framing với hai lần ghi inbound:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128),
    new StringDecoder(StandardCharsets.UTF_8)
);

channel.writeInbound(Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8));
channel.writeInbound(Unpooled.copiedBuffer("chào\n", StandardCharsets.UTF_8));
assertEquals("xin chào", channel.readInbound());
channel.finishAndReleaseAll();
```

Đoạn kiểm thử trên cần nằm trong một test JUnit 5. Test quan trọng khác: frame vượt giới hạn, message bị chia nhỏ, hai message dính liền, đóng kết nối giữa chừng, lỗi codec, phản hồi chậm, peer không đọc dữ liệu và buffer được giải phóng đúng.

## 10. Chọn client, server và giao thức theo yêu cầu

Đặt một vài câu hỏi trước khi bắt đầu thiết kế:

| Yêu cầu | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Trao đổi lệnh nhị phân liên tục giữa các node nội bộ, cần thứ tự | TCP tùy biến + length-prefixed framing | Dễ kiểm soát định dạng và giới hạn frame; TCP đảm nhiệm truyền lại/giữ thứ tự byte. |
| API truy cập từ browser hoặc hệ sinh thái công cụ phổ biến | HTTP/1.1 hoặc HTTP/2 | Tương thích client, load balancer, observability và hạ tầng web. |
| Trình duyệt cần nhận cập nhật hai chiều liên tục | WebSocket trên HTTPS/WSS | Một kết nối lâu dài hỗ trợ gửi/nhận hai chiều. |
| Phát hiện dịch vụ trong LAN, chấp nhận mất gói | UDP datagram | Overhead thấp, hỗ trợ broadcast/multicast theo cấu hình mạng; cần timeout/retry. |
| Microservice RPC có schema và streaming | gRPC (transport Netty khi phù hợp) | Thư viện xử lý giao thức RPC, protobuf và HTTP/2 sẵn có. |

**Ví dụ quyết định:** một hệ thống chat có client web và dịch vụ backend có thể dùng **WebSocket** giữa browser với gateway, còn gateway kết nối tới worker backend bằng **TCP có framing** hoặc gRPC. Việc cùng sử dụng Netty ở hai phía không có nghĩa giao thức truyền tin giữa chúng giống nhau: mỗi kết nối phải có quy tắc message, timeout, authentication, versioning và backpressure rõ ràng.

## 11. Tự kiểm tra kiến thức

1. **Vì sao TCP nhận hai lần `channelRead` không đồng nghĩa hai bản tin?** Vì TCP chỉ bảo đảm thứ tự byte; boundary của message do framing decoder định nghĩa.
2. **Khi nào dùng `ServerBootstrap`, khi nào dùng `Bootstrap`?** `ServerBootstrap` cho TCP server accept nhiều kết nối; `Bootstrap` cho TCP client và UDP endpoint.
3. **Có thể dùng `HttpServerCodec` để xử lý trực tiếp WebSocket frame không?** Cần thêm bước HTTP upgrade và các WebSocket protocol/frame handler phù hợp.
4. **Vì sao `ByteBuf` được giữ sau `channelRead0` có thể gây lỗi?** `SimpleChannelInboundHandler` có thể auto-release message khi callback kết thúc; muốn giữ phải retain hoặc copy và quản lý ownership.
5. **Nếu có 10.000 client cùng gửi nhanh hơn server trả kết quả, điều gì cần giám sát?** EventLoop latency, số request đang chờ, outbound queue, `isWritable()`, giới hạn bộ nhớ và khả năng giảm tốc producer.

**Bài thực hành:** mở rộng TCP echo server thành giao thức `requestId | length | payload`; viết decoder/encoder, kiểm thử `EmbeddedChannel` với frame phân mảnh và quá kích thước; thêm `IdleStateHandler` để đóng kết nối nhàn rỗi; mô phỏng client gửi nhanh rồi đo ảnh hưởng của backpressure. Sau đó giải thích vì sao cùng bài toán nếu triển khai qua UDP sẽ cần thiết kế thêm acknowledgment, timeout và xử lý gói sai thứ tự.
