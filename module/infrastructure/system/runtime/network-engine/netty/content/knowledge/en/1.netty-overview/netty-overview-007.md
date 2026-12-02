# Phân biệt Netty, Java NIO và thư viện giao thức cấp cao

## 1. Ba lựa chọn giải quyết những tầng vấn đề khác nhau

Khi xây dựng một hệ thống truyền dữ liệu qua mạng bằng Java, ba tên gọi **Java NIO**, **Netty** và **thư viện giao thức cấp cao** thường xuất hiện cùng nhau. Chúng không phải ba sản phẩm có chức năng hoàn toàn tương đương:

- **Java NIO** (đặc biệt là `java.nio.channels`) cung cấp các API nền tảng để làm việc với kênh I/O, bộ đệm, `Selector` và socket. Người viết ứng dụng trực tiếp điều phối việc chấp nhận kết nối, đọc/ghi và quản lý trạng thái.
- **Netty** là framework mạng hướng sự kiện xây trên các cơ chế I/O của Java và, khi được cấu hình phù hợp, các transport native theo hệ điều hành. Netty tổ chức việc quản lý kết nối, phân phối sự kiện, pipeline xử lý dữ liệu và codec để ứng dụng tập trung vào logic giao thức.
- **Thư viện giao thức cấp cao** thường cung cấp những thao tác đã mang ý nghĩa của một giao thức: gọi HTTP API, gửi một RPC, mở một WebSocket, xử lý thông điệp gRPC, v.v. Ứng dụng làm việc với request/response hoặc thông điệp có cấu trúc thay vì trực tiếp xử lý từng lần socket có thể đọc hoặc ghi.

Trong phạm vi module **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu là xây dựng client/server bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline, codec, transport TCP/UDP, `ByteBuf`, backpressure, TLS và kiểm thử `EmbeddedChannel`. Phân biệt các tầng này giúp chọn đúng công cụ trước khi thiết kế chương trình.

### Bức tranh các tầng

~~~text
ỨNG DỤNG / NGHIỆP VỤ
    |
    +-- API giao thức cấp cao (ví dụ: gRPC Java, HTTP client, WebClient)
    |      |
    |      +-- Implementation có thể dùng Netty, Java NIO hoặc engine khác
    |
    +-- Ứng dụng tự thiết kế giao thức TCP/UDP
           |
           +-- Netty: Channel + EventLoop + Pipeline + Codec + ByteBuf
           |      |
           |      +-- Java NIO transport hoặc native transport phù hợp
           |
           +-- Java NIO trực tiếp: Channel + Selector + ByteBuffer
                  |
                 Socket / hệ điều hành / TCP, UDP
~~~

**Lưu ý:** Đây là sơ đồ các khả năng triển khai, không phải một chuỗi tầng bắt buộc. Ví dụ, một thư viện HTTP client trong JDK không cần chạy trên Netty; ngược lại, gRPC Java có thể sử dụng Netty làm transport. Vì vậy, “dùng gRPC” và “dùng Netty” có thể đồng thời đúng ở hai tầng khác nhau.

## 2. Java NIO cung cấp những gì?

Java NIO là một tập hợp API trong thư viện chuẩn Java. Đối với lập trình mạng, những thành phần thường gặp là:

| Thành phần | Trách nhiệm |
| --- | --- |
| `ServerSocketChannel` | Lắng nghe và chấp nhận kết nối TCP |
| `SocketChannel` | Đọc/ghi dữ liệu trên kết nối TCP |
| `DatagramChannel` | Gửi/nhận datagram UDP |
| `ByteBuffer` | Giữ dữ liệu, quản lý `position`, `limit`, `capacity` |
| `Selector` và `SelectionKey` | Theo dõi nhiều channel được đăng ký và các trạng thái sẵn sàng như `OP_ACCEPT`, `OP_READ`, `OP_WRITE` |

Một `SocketChannel` chỉ hoạt động ở chế độ không chặn khi đã được cấu hình thích hợp, chẳng hạn `configureBlocking(false)`. Với mô hình selector, `select()` thông báo channel **sẵn sàng** thực hiện một số thao tác; nó không có nghĩa rằng Java đã tự đọc, phân khung và giải mã xong một thông điệp. Lệnh `read()` có thể trả về số byte nhỏ hơn mong muốn, trả về `0` trong chế độ không chặn hoặc `-1` khi đầu kia đóng luồng đọc.

Đoạn mã sau cho thấy cấu trúc điều phối kết nối ở tầng NIO. Đây là **khung minh họa**, chưa phải echo server hoàn chỉnh:

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {
    server.configureBlocking(false);
    server.bind(new InetSocketAddress(9000));
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (true) {
        selector.select();
        Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove();

            if (!key.isValid()) {
                continue;
            }
            if (key.isAcceptable()) {
                SocketChannel client =
                    ((ServerSocketChannel) key.channel()).accept();
                if (client != null) {
                    client.configureBlocking(false);
                    client.register(selector, SelectionKey.OP_READ);
                }
            } else if (key.isReadable()) {
                // Tự đọc ByteBuffer; xử lý read() == 0 hoặc -1.
                // Tự ghép frame, xử lý lỗi và lưu dữ liệu chưa ghi hết.
                // Tự đăng ký OP_WRITE khi cần ghi tiếp.
            }
        }
    }
}
~~~

Các import cho phần khung gồm `java.net.InetSocketAddress`, `java.nio.channels.*` và `java.util.Iterator`. Khi triển khai thật, cần thêm quản lý bộ đệm cho từng kết nối, đóng channel, xử lý dữ liệu dở dang, cập nhật interest set an toàn giữa các luồng, viết tiếp khi socket chưa nhận hết dữ liệu và cơ chế giới hạn hàng đợi.

Không nên đánh đồng toàn bộ Java NIO với “mọi hoạt động đều bất đồng bộ”. NIO có cả channel chặn, channel không chặn và các API bất đồng bộ riêng như `AsynchronousSocketChannel`. Mô hình `Selector` là mô hình **readiness**: ứng dụng nhận biết lúc nào nên thử I/O; nó khác về giao diện với completion callback của API bất đồng bộ.

## 3. Netty bổ sung gì trên nền I/O?

Netty cung cấp các thành phần thường phải tự xây khi sử dụng `Selector` trực tiếp:

| Thành phần Netty | Ý nghĩa |
| --- | --- |
| `ServerBootstrap` / `Bootstrap` | Cấu hình và khởi tạo TCP server, TCP client hoặc các loại channel phù hợp |
| `Channel` | Đại diện cho một endpoint/kết nối hoặc một transport được quản lý bởi Netty |
| `EventLoopGroup` / `EventLoop` | Quản lý các vòng lặp xử lý sự kiện I/O, thực thi task và lịch chạy |
| `ChannelPipeline` / `ChannelHandler` | Tách từng bước xử lý inbound/outbound, lỗi và sự kiện |
| Codec / frame decoder | Chuyển luồng byte thành frame hoặc đối tượng có nghĩa, và ngược lại |
| `ByteBuf` | Bộ đệm có chỉ số đọc/ghi riêng, hỗ trợ cấp phát và tái sử dụng hiệu quả |
| `ChannelFuture`, `ChannelPromise` | Theo dõi thành công/thất bại của thao tác bất đồng bộ |
| `SslHandler`, `EmbeddedChannel` | Tích hợp TLS và kiểm thử handler/pipeline không cần socket thật |

Với transport NIO phổ biến, `NioEventLoopGroup` kết hợp với `NioServerSocketChannel`, `NioSocketChannel` hoặc `NioDatagramChannel`. Netty cũng có transport native phù hợp với từng nền tảng, nhưng việc có sẵn transport đó tùy hệ điều hành, dependency và cấu hình triển khai.

Netty **không tự biến byte thành thông điệp nghiệp vụ**. Ứng dụng vẫn phải xác định cách phân khung, schema thông điệp, kiểm tra dữ liệu, xác thực, phân quyền, timeout và cách phản hồi lỗi. Netty giúp tổ chức và tái sử dụng các cơ chế xử lý đó.

### Dòng dữ liệu qua pipeline

Ví dụ một giao thức TCP đơn giản: client gửi dòng `PING\n`, server trả `PONG\n`.

~~~text
TCP socket
   |
   v
NioSocketChannel
   |
   v
LineBasedFrameDecoder   --> xác định ranh giới từng dòng
   |
   v
StringDecoder           --> ByteBuf thành String UTF-8
   |
   v
Handler nghiệp vụ       --> "PING" thành "PONG\n"
   |
   v
StringEncoder           --> String thành byte gửi ra TCP
~~~

Ở NIO trực tiếp, ứng dụng phải tự lưu byte khi mới nhận được nửa chuỗi `PI`, ghép với `NG\n` ở lần đọc kế tiếp và chỉ khi đó mới xử lý `PING`. Ở Netty, `LineBasedFrameDecoder` giải quyết phần phân khung trước khi gọi handler nghiệp vụ.

### Ví dụ Netty: TCP server xử lý thông điệp theo dòng

Ví dụ dành cho Netty 4.x, với các module Netty tương ứng có mặt trong classpath:

~~~java
import io.netty.bootstrap.ServerBootstrap;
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
import java.nio.charset.StandardCharsets;

public final class LineProtocolServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, String message
                                ) {
                                    String reply = "PING".equals(message)
                                        ? "PONG\n" : "UNKNOWN\n";
                                    ctx.writeAndFlush(reply);
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause
                                ) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            bootstrap.bind(9000).sync()
                .channel().closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

Trong ví dụ này:

1. `bossGroup` nhận kết nối mới; `workerGroup` phụ trách I/O của các channel con.
2. Mỗi channel có pipeline của riêng nó. Decoder giữ dữ liệu cho đến khi gặp dấu xuống dòng hoặc vượt giới hạn frame.
3. `SimpleChannelInboundHandler<String>` nhận một thông điệp đã giải mã, thay vì tự xử lý `Selector` và `ByteBuffer`.
4. `writeAndFlush()` khởi tạo thao tác ghi theo cơ chế bất đồng bộ của Netty; có thể gắn listener lên `ChannelFuture` để theo dõi lỗi ghi trong hệ thống thực tế.
5. `closeFuture()` đợi channel server đóng; `shutdownGracefully()` giải phóng event loop khi kết thúc.

Ví dụ xử lý một giao thức demo, chưa bao gồm xác thực, hạn mức kết nối, idle timeout, TLS, điều tiết tải hoặc khả năng vận hành sản xuất. Không chạy đồng thời ví dụ NIO và Netty trên cùng cổng 9000.

## 4. Thư viện giao thức cấp cao làm gì?

Một thư viện cấp cao thường cung cấp API đã hiểu **khái niệm của giao thức cụ thể**, ví dụ:

- **JDK `java.net.http.HttpClient`:** tạo HTTP request, xử lý HTTP response, HTTPS, HTTP/2 và WebSocket client mà không trực tiếp thao tác với TCP frame hoặc selector.
- **gRPC Java:** định nghĩa dịch vụ và thông điệp bằng Protocol Buffers, gọi phương thức RPC, hỗ trợ streaming, deadline, metadata và status của gRPC. Một lựa chọn transport của gRPC Java dựa trên Netty, nhưng code nghiệp vụ thường dùng stub và message.
- **Spring WebClient / Spring WebFlux:** cung cấp mô hình lập trình HTTP ở mức request, response và luồng dữ liệu reactive. Reactor Netty là một engine thường được dùng ở dưới, tùy cấu hình và môi trường chạy.

Ví dụ gọi một HTTP API bằng thư viện chuẩn Java (JDK 11 trở lên):

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.org/status"))
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> response =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

response.thenAccept(result ->
    System.out.println(result.statusCode() + ": " + result.body())
);
~~~

Đây là ví dụ sử dụng một endpoint minh họa, không yêu cầu dịch vụ đó đang tồn tại. API `sendAsync()` trả về `CompletableFuture`; ứng dụng thực phải quản lý vòng đời chương trình, timeout và xử lý lỗi của future. Để **gọi HTTP API chuẩn**, lập trình viên không cần tự tạo Netty pipeline hoặc tự triển khai HTTP parser.

Không có một thư viện giao thức cấp cao duy nhất phù hợp với mọi giao thức tùy biến. Nếu thiết kế giao thức nhị phân riêng cho game server hoặc gateway thiết bị, Netty thường đưa ra mức kiểm soát thích hợp hơn một HTTP client hay gRPC stub.

## 5. So sánh theo trách nhiệm kỹ thuật

| Tiêu chí | Java NIO trực tiếp | Netty | Thư viện giao thức cấp cao |
| --- | --- | --- | --- |
| Mức trừu tượng | Channel, buffer, readiness/completion API | Channel, event loop, pipeline, codec | Request/response, RPC, message hoặc stream theo giao thức |
| Thiết lập kết nối | Tự quản lý channel và selector/task I/O | Bootstrap, event loop, channel lifecycle | Thường ẩn phần lớn chi tiết kết nối |
| Nhận dữ liệu TCP | Đọc `ByteBuffer`, tự xử lý dữ liệu thiếu | `ByteBuf`, frame decoder và handler | Nhận đối tượng thông điệp đã được parse |
| Ghi dữ liệu | Theo dõi dữ liệu ghi chưa hết và `OP_WRITE` khi dùng selector | `write()`, `flush()`, `ChannelFuture`, hàng đợi ghi | Gửi request/message; chi tiết flush thường do thư viện quyết định |
| Xử lý giao thức | Tự xây hoặc ghép library codec | Có nhiều codec, nhưng vẫn phải thiết kế logic ứng dụng | Hiểu ngữ nghĩa của giao thức mà thư viện hỗ trợ |
| Quản lý thread | Ứng dụng tự thiết kế | EventLoopGroup và executor tùy cấu hình | Thư viện/framework quyết định hoặc cung cấp API cấu hình |
| Bộ nhớ và ownership | Thường thao tác `ByteBuffer` | `ByteBuf` có thể reference-counted | Thường làm việc với object/stream, tùy API vẫn phải quản lý tài nguyên |
| TLS | Tự tích hợp `SSLEngine`/giải pháp khác khi dùng NIO mức thấp | `SslHandler` tích hợp vào pipeline | Thường hỗ trợ HTTPS/TLS qua cấu hình client/server |
| Kiểm thử | Tự dựng channel/socket hoặc lớp giả lập | Có `EmbeddedChannel` cho handler/pipeline | Test request, stub, mock hoặc server tích hợp |
| Phù hợp nhất | Học cơ chế I/O, cần kiểm soát cực thấp hoặc phát triển hạ tầng | TCP/UDP tùy biến, gateway, server có nhiều kết nối, protocol engine | Hệ thống đã dùng giao thức chuẩn như HTTP, gRPC |

Netty nằm ở giữa mức cơ sở của NIO và các API nghiệp vụ. Nó giảm nhiều phần công việc hạ tầng nhưng vẫn cho phép can thiệp sâu vào kết nối, bộ đệm, codec và luồng sự kiện.

## 6. Những khác biệt dễ gây lỗi khi triển khai

### 6.1. Một lần đọc TCP không tương ứng một thông điệp

TCP là **luồng byte có thứ tự**, không phải hàng đợi các thông điệp riêng biệt. Gửi hai lần `PING\n` có thể được nhận trong một lần đọc, hoặc một dòng có thể bị chia qua nhiều lần đọc. Điều này đúng với cả Java NIO và Netty.

Cần chọn cơ chế phân khung phù hợp: dấu phân cách dòng, độ dài cố định, tiền tố độ dài hoặc parser theo giao thức. Trong Netty, các lớp như `LineBasedFrameDecoder` và `LengthFieldBasedFrameDecoder` có thể giúp, nhưng cấu hình phải khớp chính xác định dạng gửi/nhận và đặt giới hạn kích thước thông điệp.

### 6.2. Event loop không có nghĩa là không tồn tại thread

Netty vận hành I/O bằng các thread event loop; một channel thường gắn với một event loop trong vòng đời được đăng ký của nó. Một handler chặn event loop bằng `Thread.sleep()`, truy vấn JDBC đồng bộ hoặc gọi mạng chặn kéo dài có thể làm chậm cả các channel khác trên cùng vòng lặp.

Đưa công việc chặn hoặc tính toán dài sang executor thích hợp và thiết kế điểm trả kết quả an toàn. Với NIO trực tiếp, trách nhiệm tổ chức thread và tránh chặn vòng lặp do ứng dụng tự đảm nhận. Thư viện cấp cao cũng có thể sử dụng event loop ở tầng triển khai, nên vẫn phải đọc hợp đồng thread của framework.

### 6.3. `ByteBuffer` và `ByteBuf` có quy tắc khác nhau

`ByteBuffer` dùng `position`, `limit` và thao tác như `flip()`, `compact()` để chuyển giữa trạng thái đọc/ghi. `ByteBuf` dùng `readerIndex` và `writerIndex`; một số loại buffer được quản lý theo **reference counting**.

Ở Netty, khi một handler giữ `ByteBuf` để xử lý bất đồng bộ hoặc chuyển quyền sở hữu, cần hiểu lúc nào `retain()`/`release()` là cần thiết. `SimpleChannelInboundHandler` mặc định tự giải phóng thông điệp inbound thuộc kiểu nó xử lý sau `channelRead0()`, nếu đó là đối tượng reference-counted. Ví dụ server phía trên nhận `String` nên không cần tự gọi `release()`.

Không tùy tiện giữ tham chiếu đến `ByteBuf` sau khi handler đã giải phóng, và cũng không giải phóng hai lần; lỗi ownership có thể gây memory leak hoặc lỗi truy cập buffer đã được thu hồi.

### 6.4. “Async write” không bảo đảm dữ liệu lập tức tới bên nhận

Trong Netty, `writeAndFlush()` trả về future; thời điểm future hoàn tất không đồng nghĩa ứng dụng ở đầu kia đã xử lý nghiệp vụ thành công. TCP còn có bộ đệm hệ điều hành, mạng và logic ứng dụng bên nhận.

Nếu đầu ra chậm hơn đầu vào, hàng đợi ghi có thể tăng. Netty có `Channel.isWritable()`, sự kiện `channelWritabilityChanged()` và cơ chế watermarks để hỗ trợ backpressure ở cấp channel; ứng dụng vẫn phải quyết định tạm ngưng đọc, giới hạn yêu cầu, gom/bỏ thông điệp hoặc phản hồi quá tải theo giao thức. Với NIO trực tiếp, ứng dụng tự quản lý hàng đợi ghi và trạng thái `OP_WRITE`. Ở thư viện cấp cao, backpressure hoặc flow control phụ thuộc đặc tính giao thức và API đang dùng.

### 6.5. TLS và UDP không tự thay đổi bản chất giao thức

Netty cho phép thêm `SslHandler` vào pipeline TLS cho transport hỗ trợ, nhưng việc cấu hình chứng chỉ, trust, hostname verification ở phía client và xác thực vẫn là trách nhiệm của hệ thống. Một HTTP client thường đóng gói phần kết nối HTTPS tiện dụng hơn.

Netty hỗ trợ cả TCP và UDP thông qua channel/transport phù hợp. **UDP** gửi/nhận datagram, không có kết nối luồng TCP và không tự bảo đảm thứ tự, tin cậy hay chống trùng lặp. Chọn Netty không khiến UDP tự có các bảo đảm ấy; nếu cần, giao thức ứng dụng hoặc giao thức chuyên dụng phải bổ sung.

### 6.6. Không có lựa chọn “luôn nhanh nhất”

Hiệu năng phụ thuộc giao thức, số lượng kết nối, kích thước message, chi phí codec, allocation, GC, direct memory, TLS, backpressure, kernel và cách triển khai. Việc tự viết NIO có thể nhanh trong một bài toán rất hẹp nhưng chi phí bảo trì và xử lý cạnh tranh cao; Netty có overhead trừu tượng nhưng tiết kiệm nhiều lỗi hạ tầng. Thư viện cấp cao đôi khi có thêm chi phí serialization và middleware, đổi lại cung cấp các tính năng giao thức cần thiết.

So sánh công bằng cần đo cùng workload và cùng mục tiêu: throughput, p95/p99 latency, CPU, bộ nhớ, số kết nối, hành vi khi client chậm và hiệu quả sau khi bật TLS.

## 7. Chọn công cụ theo bài toán

| Tình huống | Lựa chọn khởi đầu hợp lý | Vì sao |
| --- | --- | --- |
| Viết chương trình chỉ gọi REST/HTTP API của bên thứ ba | `HttpClient` hoặc HTTP client cấp cao phù hợp | Có sẵn HTTP semantics, TLS, request/response và API xử lý lỗi |
| Xây hệ thống microservice giao tiếp qua RPC định nghĩa bằng protobuf | gRPC Java | Có sẵn schema, stub, streaming và quy ước RPC |
| Xây gateway TCP nhị phân tùy biến, xử lý nhiều kết nối | Netty | Cần frame decoder, event loop, channel lifecycle và kiểm soát buffer |
| Xây UDP gateway nhận datagram từ thiết bị | Netty hoặc `DatagramChannel`, tùy độ phức tạp | Cần điều khiển datagram và xử lý luồng sự kiện tùy biến |
| Học sâu hoạt động của multiplexing/selector hoặc viết hạ tầng I/O chuyên biệt | Java NIO trực tiếp | Kiểm soát được từng thao tác readiness, buffer và interest set |
| Xây HTTP server trong ứng dụng đã dùng framework web | Framework HTTP đang sử dụng | Routing, validation, auth, middleware, observability đã sẵn có |
| Xây HTTP server có phần mở rộng Netty handler hoặc protocol chuyển đổi riêng | Netty hoặc framework chạy trên Netty | Cần can thiệp tầng channel, codec hoặc handler |

Có thể dùng đồng thời nhiều lựa chọn: ứng dụng cung cấp gRPC cho nghiệp vụ, dùng Netty bên dưới và dùng Java NIO tại tầng transport; hoặc hệ thống có HTTP API thông thường bên cạnh một TCP gateway riêng viết bằng Netty.

### Bốn câu hỏi trước khi quyết định

1. **Ứng dụng cần hiểu giao thức nào?** HTTP/gRPC chuẩn hay định dạng thông điệp TCP/UDP tự thiết kế?
2. **Cần kiểm soát ở tầng nào?** Chỉ request/response, hay cần channel lifecycle, framing, write queue và transport?
3. **Nhóm phát triển có sẵn hạ tầng gì?** Framework web, monitoring, security và công cụ test hiện có có thể giải quyết phần lớn yêu cầu hay không?
4. **Đã đo các yêu cầu phi chức năng chưa?** Tải kết nối, độ trễ, memory, timeout, client chậm và khả năng vận hành có thể thay đổi lựa chọn.

## 8. Kiểm tra lại cách hiểu qua tình huống

Một hệ thống có 30.000 thiết bị giữ kết nối TCP, mỗi thiết bị gửi gói nhị phân gồm tiền tố độ dài, mã lệnh và payload. Hệ thống phải hạn chế bộ nhớ khi có thiết bị gửi nhanh hơn tốc độ xử lý.

- Với **Java NIO**, nhóm tự quản lý kết nối, `Selector`, buffer theo thiết bị, xử lý frame chưa hoàn chỉnh và hàng đợi ghi.
- Với **Netty**, nhóm có thể dùng `LengthFieldBasedFrameDecoder`, codec nhị phân, handler nghiệp vụ, `EventLoop` và cơ chế kiểm soát khả năng ghi. Nhóm vẫn phải xác định độ dài hợp lệ, giới hạn tải, ownership của `ByteBuf` và quy tắc timeout.
- Với một **thư viện HTTP hoặc gRPC cấp cao**, chỉ hợp lý nếu thiết bị thực sự hỗ trợ giao thức đó hoặc có một gateway chuyển đổi phía trước. Các API này không tự hiểu định dạng TCP nhị phân riêng.

Nếu cùng ứng dụng chỉ cần **gửi yêu cầu HTTPS đến dịch vụ thanh toán**, nên bắt đầu từ HTTP client phù hợp; tự ghép request HTTP bằng socket Netty làm tăng đáng kể trách nhiệm về giao thức mà không tạo giá trị thiết yếu.

**Điểm cần nhớ:** Java NIO là bộ công cụ I/O nền tảng; Netty là framework tổ chức I/O bất đồng bộ và xử lý giao thức; thư viện cấp cao cung cấp API theo một giao thức cụ thể. Chọn tầng trừu tượng thấp nhất mà bài toán **thực sự cần kiểm soát**, đồng thời tận dụng các tầng cao hơn khi chúng đã giải quyết đúng yêu cầu.
