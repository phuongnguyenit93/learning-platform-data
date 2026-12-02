# Netty cung cấp hạ tầng mạng khác Servlet container như thế nào?

## 1. Bài toán: cùng là máy chủ mạng, nhưng ở hai tầng trừu tượng khác nhau

Khi xây dựng một ứng dụng Java phục vụ yêu cầu HTTP, ta thường bắt đầu với Servlet, Spring MVC và một **Servlet container** như Tomcat hoặc Jetty. Container nhận kết nối, xử lý HTTP, tạo đối tượng request/response, quản lý vòng đời Servlet và chuyển yêu cầu tới mã ứng dụng. Người lập trình chủ yếu quan tâm đến **một yêu cầu HTTP mang ý nghĩa nghiệp vụ**.

**Netty** là framework lập trình mạng bất đồng bộ, hướng sự kiện. Netty cung cấp các khối xây dựng như **EventLoop, Channel, ChannelPipeline, handler, codec và ByteBuf** để ứng dụng trực tiếp xử lý kết nối, luồng byte và sự kiện I/O. Trên nền đó, ta có thể triển khai TCP, UDP, HTTP, WebSocket hoặc một giao thức nhị phân riêng.

Đây là điểm phân biệt quan trọng nhất:

- **Servlet container** cung cấp một môi trường chạy ứng dụng theo **mô hình Servlet**, chủ yếu phục vụ HTTP: ứng dụng nhận request, tạo response và sử dụng các cơ chế sẵn có của container.
- **Netty** cung cấp **hạ tầng I/O và xử lý giao thức**: ứng dụng tự định nghĩa byte đầu vào trở thành thông điệp nào, đi qua những handler nào và phản hồi được gửi ra sao.

Hai công nghệ không phải hai cách cài đặt hoàn toàn tương đương của cùng một API. Netty có thể được dùng làm nền cho HTTP server hoặc các framework cấp cao, nhưng **Netty thuần không mặc nhiên là Servlet container** và không tự cung cấp đầy đủ Servlet API, routing, session, security filter hay các tiện ích HTTP ở cấp ứng dụng.

Trong phạm vi module **RUNTIME_NETWORK_ENGINE_NETTY**, mục tiêu là hiểu cách xây dựng client/server mạng bất đồng bộ, vận hành EventLoop và Channel, tổ chức pipeline, sử dụng codec cho TCP/UDP, quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử với EmbeddedChannel. Đối chiếu với Servlet container giúp xác định khi nào cần tầng điều khiển mạng trực tiếp và khi nào nên dùng HTTP framework có sẵn.

### Mục tiêu sau bài học

Sau khi học, bạn cần giải thích được:

1. Khác biệt về **tầng API** giữa Servlet và Netty, bao gồm phần trách nhiệm mà ứng dụng phải tự đảm nhận.
2. Sự khác nhau giữa **xử lý HTTP request** và **xử lý sự kiện trên kết nối**, đồng thời không nhầm Servlet container với mô hình một thread cho mỗi kết nối.
3. Vai trò của **EventLoop, Channel, pipeline, codec và ByteBuf** trong một server Netty.
4. Tiêu chí lựa chọn công nghệ cho REST API, giao thức TCP nhị phân, gateway, kết nối dài và UDP.

## 2. Vị trí của hai công nghệ trong kiến trúc

~~~text
Ứng dụng dựa trên Servlet                     Ứng dụng dựa trên Netty
---------------------------------             ---------------------------------
Business controller / Servlet                  Business handler
Filter / Servlet API / HTTP request            Codec / ChannelPipeline
HTTP connector và Servlet container            Channel / EventLoop / Bootstrap
TCP socket / cơ chế I/O bên dưới                TCP, UDP, NIO hoặc native transport
---------------------------------             ---------------------------------
Hệ điều hành / mạng                            Hệ điều hành / mạng
~~~

Với Servlet, container đã chuyển dữ liệu HTTP thành đối tượng **HttpServletRequest** và cung cấp **HttpServletResponse** để viết kết quả. Ví dụ, một Servlet xử lý URL **/hello** không phải tự tách các byte TCP thành HTTP request:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Xin chào từ Servlet");
    }
}
~~~

Với Netty, điểm vào thường là sự kiện của **Channel**: có kết nối mới, nhận dữ liệu, ghi dữ liệu hoàn tất, kết nối đóng hoặc xảy ra lỗi. Nếu muốn xử lý HTTP, ta chủ động lắp codec HTTP và các handler thích hợp. Nếu muốn xử lý giao thức TCP nhị phân, ta lắp bộ tách khung và bộ giải mã của giao thức đó. Với UDP, ta xử lý datagram thay vì một luồng TCP đã thiết lập kết nối.

**Đừng đồng nhất HTTP với Servlet**: HTTP có thể chạy trên Netty, trên Servlet container hoặc trên công nghệ khác. Servlet là một mô hình API và môi trường ứng dụng; Netty là bộ công cụ I/O và xử lý giao thức.

## 3. Bảng so sánh theo trách nhiệm kỹ thuật

| Khía cạnh | Servlet container | Netty |
| --- | --- | --- |
| Tầng làm việc | Mô hình request/response và vòng đời Servlet | Kết nối, sự kiện I/O, buffer và thông điệp |
| Đầu vào thường gặp | HTTP request đã được container phân tích | ByteBuf, thông điệp đã giải mã hoặc datagram |
| Giao thức | Chủ yếu cung cấp dịch vụ HTTP cho Servlet API | TCP, UDP và các giao thức xây trên chúng; HTTP khi thêm codec/handler |
| Mô hình lập trình | Servlet/filter, có thể đồng bộ hoặc bất đồng bộ | Handler nhận sự kiện qua ChannelPipeline |
| Lập lịch I/O | Container quản lý connector và thread pool; có khả năng I/O không chặn tùy cấu hình/API | EventLoop xử lý I/O và các tác vụ của nhiều Channel |
| Đóng khung và giải mã | HTTP parsing thường được container thực hiện | Ứng dụng cấu hình framing, codec và giới hạn thông điệp |
| Bộ nhớ dữ liệu | Thường thao tác với stream, request body, đối tượng HTTP | ByteBuf, có thể dùng bộ nhớ trực tiếp và reference counting |
| Ghi và điều tiết | Container hỗ trợ cơ chế ghi/async theo API | ChannelFuture, mức writable, watermark, điều khiển đọc/ghi |
| Tiện ích cấp ứng dụng | Servlet lifecycle, session, filter, listener; framework bổ sung routing và bảo mật | Cần tự xây hoặc tích hợp tầng routing, xác thực, session và chính sách ứng dụng |
| Phù hợp | Web application, REST API, HTTP CRUD, hệ sinh thái Servlet | Server giao thức riêng, gateway, proxy, kết nối dài, TCP/UDP tùy biến |

Một kết luận dễ gây hiểu nhầm là “Servlet container luôn tạo một thread cho mỗi kết nối, còn Netty không”. Điều đó **không chính xác**. Các container hiện đại có thể dùng NIO, selector, thread pool và hỗ trợ **Servlet async/non-blocking I/O**. Ở một ứng dụng Servlet đồng bộ điển hình, **một worker thread có thể bị chiếm trong thời gian xử lý một request**, nhưng không nhất thiết có một thread thường trực cho mỗi TCP connection. Khác biệt cần đánh giá là **API, quyền kiểm soát I/O, cách tổ chức xử lý và chi phí triển khai giao thức**, chứ không chỉ là số thread.

## 4. Luồng xử lý bên trong Netty

Các thành phần nền tảng có quan hệ như sau:

~~~mermaid
flowchart TD
    Client["Client gửi byte / datagram"] --> Socket["Socket / Channel"]
    Socket --> Loop["EventLoop: nhận và phát sự kiện I/O"]
    Loop --> Pipe["ChannelPipeline"]
    Pipe --> Decode["Framing / Decoder"]
    Decode --> Handler["Handler xử lý nghiệp vụ"]
    Handler --> Encode["Encoder / Outbound handler"]
    Encode --> Socket
~~~

### 4.1. Bootstrap và Channel

**ServerBootstrap** cấu hình một TCP server: nhóm EventLoop, kiểu Channel lắng nghe, tùy chọn socket và cách khởi tạo pipeline cho kết nối mới. **Bootstrap** thường dùng cho client hoặc các Channel khác, chẳng hạn UDP. **Channel** biểu diễn một thực thể I/O: socket TCP, socket lắng nghe hay datagram channel. Các thao tác như bind, connect, write và close thường trả về **ChannelFuture**, cho biết kết quả bất đồng bộ.

Trong TCP server dùng mô hình hai nhóm:

- **Boss group** tiếp nhận kết nối mới.
- **Worker group** xử lý sự kiện I/O của các kết nối đã được chấp nhận.

Đó là cách tổ chức phổ biến, không phải quy tắc rằng mọi ứng dụng Netty bắt buộc phải có hai nhóm riêng.

### 4.2. EventLoop: nhiều Channel chia sẻ một luồng xử lý sự kiện

Mỗi Channel được đăng ký với một **EventLoop**; trong quá trình Channel đang được đăng ký, các callback I/O thông thường của pipeline được thực thi theo lịch của EventLoop đó. Một EventLoop có thể phục vụ **nhiều Channel**. Vì thế một lượng lớn kết nối đang chờ dữ liệu không đòi hỏi lượng thread tương ứng.

Luồng sự kiện điển hình:

1. EventLoop nhận tín hiệu một Channel có dữ liệu đọc được.
2. Netty chuyển dữ liệu vào pipeline và gọi handler inbound.
3. Handler giải mã thông điệp, áp dụng logic đủ nhanh và lên lịch ghi phản hồi.
4. EventLoop tiếp tục phục vụ các Channel và tác vụ khác.

**Không chạy tác vụ chặn lâu trong EventLoop.** Ví dụ, một lời gọi JDBC đồng bộ, đọc file lớn, gọi HTTP đồng bộ, chờ lock hay tính toán CPU dài sẽ trì hoãn các Channel khác cùng EventLoop. Có thể chuyển việc phù hợp sang executor/worker pool có giới hạn, dùng API bất đồng bộ, rồi đưa kết quả trở lại luồng xử lý của Channel. Việc offload cần quản lý thứ tự, timeout, số lượng tác vụ chờ và vòng đời buffer.

### 4.3. ChannelPipeline và hai hướng di chuyển

**ChannelPipeline** là chuỗi handler được gắn với một Channel. Inbound handler thường xử lý dữ liệu đọc từ socket đi qua decoder tới logic ứng dụng; outbound handler xử lý thao tác ghi đi về phía socket. Vị trí và loại handler quyết định nó có nhận sự kiện hay không.

~~~text
Inbound (đọc):  socket -> frame decoder -> message decoder -> business handler
Outbound (ghi): business handler -> message encoder -> frame encoder -> socket
~~~

Một handler inbound có thể chuyển sự kiện cho handler tiếp theo bằng các hàm tương ứng của **ChannelHandlerContext**. Khi ghi bằng **ctx.writeAndFlush(...)**, sự kiện outbound được tìm từ vị trí context hiện tại về phía đầu pipeline. Khi ghi bằng **channel.writeAndFlush(...)**, đường tìm outbound bắt đầu từ đuôi pipeline. Vì vậy **thứ tự lắp outbound encoder quan trọng**; đừng giả định một danh sách handler luôn được duyệt từ trái sang phải trong cả hai chiều.

### 4.4. ByteBuf và quyền sở hữu dữ liệu

Netty dùng **ByteBuf** cho dữ liệu nhị phân, với **readerIndex** và **writerIndex** tách biệt để đọc/ghi hiệu quả. Buffer có thể dùng bộ nhớ heap hoặc direct memory; tùy cách cấp phát, nhiều ByteBuf áp dụng **reference counting**:

- Một buffer có reference count dương còn được sở hữu và sử dụng hợp lệ.
- **retain()** tăng số tham chiếu khi cần chuyển quyền sở hữu sang nơi khác.
- **release()** giảm số tham chiếu; khi về 0, không được tiếp tục truy cập bộ nhớ của buffer.
- Một số handler, chẳng hạn **SimpleChannelInboundHandler**, tự release thông điệp inbound sau callback theo cấu hình mặc định.

Tránh hai lỗi đối lập: **quên release** gây rò rỉ bộ nhớ trực tiếp và **release quá sớm** gây lỗi truy cập buffer. Khi chuyển ByteBuf từ inbound sang outbound mà handler inbound tự release, cần giữ thêm tham chiếu phù hợp trước khi ghi. Không thể suy ra quyền sở hữu chỉ từ việc có biến Java trỏ đến buffer.

## 5. Ví dụ: Netty TCP echo server với khung độ dài

Ví dụ dưới đây minh họa những gì ứng dụng phải tự cấu hình khi làm việc ở tầng Netty. Giao thức thử nghiệm là TCP với mỗi frame gồm:

~~~text
+---------------------------+------------------------------+
| 4 byte độ dài (big-endian) | N byte dữ liệu UTF-8         |
+---------------------------+------------------------------+
~~~

TCP là **luồng byte**, không bảo toàn ranh giới lần gửi. Một lần đọc có thể trả về nửa frame hoặc nhiều frame ghép lại. **LengthFieldBasedFrameDecoder** sẽ chờ đủ dữ liệu và tách frame theo độ dài, tránh lỗi thường gọi là “dính gói/chia gói TCP”. **LengthFieldPrepender** thêm trường độ dài khi gửi phản hồi.

Để chạy ví dụ, thêm các dependency Netty phù hợp vào dự án Java; trong bài thực hành nhỏ có thể dùng **io.netty:netty-all** thuộc cùng một phiên bản Netty 4.1.x do dự án quản lý. Ví dụ sau dùng Java và API Netty 4.1.x:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class FramedEchoServer {
    // Giới hạn tổng kích thước frame, kể cả trường độ dài 4 byte.
    static final int MAX_FRAME_BYTES = 1024 * 1024;

    public static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // SimpleChannelInboundHandler tự release msg sau callback.
            // retain() giữ thêm tham chiếu để pipeline outbound sở hữu.
            ctx.writeAndFlush(msg.retain());
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            // Đọc 4 byte độ dài; bỏ 4 byte header khỏi payload.
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_BYTES, 0, 4, 0, 4))
                            // Ghi 4 byte độ dài trước payload phản hồi.
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                });

            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println("TCP echo server đang nghe cổng 9000");
            bound.channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Các điểm cần đọc đúng trong ví dụ:

1. **NioServerSocketChannel** chọn transport TCP server dựa trên Java NIO; các native transport như epoll/kqueue là lựa chọn khác trên môi trường hỗ trợ.
2. **ChannelInitializer** tạo pipeline riêng cho từng kết nối mới. **EchoHandler** mới được tạo cho từng Channel, không chia sẻ trạng thái vô ý giữa các kết nối.
3. **LengthFieldBasedFrameDecoder** giải quyết framing; một ứng dụng thực tế còn cần xác thực dữ liệu và xử lý frame lỗi, quá lớn hoặc khai báo độ dài bất hợp lý.
4. **LengthFieldPrepender** là outbound handler; nó được đặt phía trước **EchoHandler** để lời gọi **ctx.writeAndFlush(...)** đi qua encoder này.
5. **msg.retain()** là bắt buộc trong cách echo lại cùng buffer này vì **SimpleChannelInboundHandler** mặc định tự release inbound ByteBuf. Không nên thêm retain một cách máy móc ở mọi nơi.
6. **bind(...).sync()** và **closeFuture().sync()** chặn **main thread** để khởi động/chờ server; chúng không phải lời gọi chặn trong callback EventLoop.

Đây là **echo server minh họa protocol framing**, chưa phải HTTP server và chưa phải server production. Không mở cổng 9000 công khai khi chưa bổ sung giới hạn tài nguyên, xác thực hoặc kiểm soát truy cập theo ngữ cảnh triển khai.

### Vì sao ứng dụng Servlet không cần viết bộ tách frame HTTP?

Khi xử lý yêu cầu bằng **doGet**, Servlet container đã nhận socket, phân tích HTTP start-line/header/body và tạo request/response. Netty cũng có codec như **HttpServerCodec** và **HttpObjectAggregator** để hỗ trợ nhiều bước tương tự ở tầng giao thức HTTP, nhưng ứng dụng sử dụng Netty thuần vẫn phải tự tổ chức các handler cho routing, lỗi, giới hạn body, kết nối dài, xác thực và các quy tắc HTTP cần thiết. **HttpObjectAggregator** có giới hạn kích thước cấu hình; không nên gom toàn bộ body không giới hạn vào bộ nhớ.

## 6. Kiểm thử giao thức không cần mở socket thật

Netty cung cấp **EmbeddedChannel** để chạy pipeline trong bộ nhớ. Đây là điểm khác với kiểm thử HTTP ở cấp Servlet: ta có thể đưa trực tiếp ByteBuf vào pipeline, quan sát ByteBuf outbound và kiểm tra framing cũng như việc release.

Ví dụ JUnit 5 sau kiểm thử chính **EchoHandler** của server phía trên:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class FramedEchoServerTest {
    @Test
    void echoPreservesPayloadAndAddsLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                FramedEchoServer.MAX_FRAME_BYTES, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new FramedEchoServer.EchoHandler()
        );

        ByteBuf request = Unpooled.buffer()
            .writeInt(4)
            .writeBytes("PING".getBytes(StandardCharsets.UTF_8));
        ByteBuf response = null;

        try {
            channel.writeInbound(request); // Handler tiêu thụ inbound frame.
            response = channel.readOutbound();
            assertNotNull(response);
            assertEquals(4, response.readInt());
            assertEquals("PING", response.toString(StandardCharsets.UTF_8));
        } finally {
            if (response != null) {
                response.release(); // Test sở hữu buffer lấy từ readOutbound.
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Kiểm thử thực tế nên bổ sung trường hợp **frame bị chia thành nhiều lần ghi**, **hai frame trong cùng một lần đọc**, **độ dài vượt giới hạn**, **ngắt kết nối giữa chừng** và **thông điệp không hợp lệ**. EmbeddedChannel phù hợp để kiểm thử handler/codec; kiểm thử tích hợp socket thật vẫn cần thiết để xác minh transport, timeout, TLS và hành vi dưới tải.

## 7. Các năng lực Netty cần tự thiết kế khi đi xuống tầng mạng

### 7.1. Backpressure và giới hạn bộ nhớ

Ghi dữ liệu bất đồng bộ **không có nghĩa dữ liệu đã đến máy nhận**. Lệnh **writeAndFlush** xếp và đẩy dữ liệu qua pipeline/transport; **ChannelFuture** của thao tác ghi phản ánh kết quả ghi theo ngữ nghĩa Netty, không phải xác nhận ứng dụng bên kia đã xử lý.

Nếu một client đọc chậm, các buffer đang chờ ghi có thể tăng. Ứng dụng Netty cần cân nhắc:

- Quan sát **channel.isWritable()** và **channelWritabilityChanged**.
- Thiết lập **WriteBufferWaterMark** phù hợp để nhận biết tình trạng hàng đợi ghi.
- Giới hạn kích thước frame, số yêu cầu đồng thời và lượng dữ liệu giữ trong bộ nhớ.
- Khi áp dụng **AUTO_READ = false** để tạm dừng đọc, phải có cơ chế khôi phục đọc và tránh kẹt vĩnh viễn.
- Đưa ra chính sách quá tải cụ thể: đợi có giới hạn, từ chối, giảm tốc nguồn phát hoặc đóng kết nối nếu cần.

Backpressure phải đi **xuyên suốt** từ phía tạo thông điệp tới nơi ghi socket; chỉ kiểm tra writable rồi tiếp tục sinh dữ liệu không giới hạn sẽ không giải quyết hết nguy cơ tràn bộ nhớ.

### 7.2. TLS

Netty dùng **SslHandler** (thường tạo từ **SslContext**) để mã hóa/giải mã TLS trong pipeline. Với TCP server, handler TLS thường được đặt trước các codec và handler đọc nội dung ứng dụng để byte ciphertext được giải mã trước khi xử lý giao thức. Khi viết client, cần cấu hình xác thực chứng chỉ, hostname và chính sách TLS phù hợp; tránh vô hiệu hóa kiểm tra chứng chỉ để xử lý nhanh lỗi kết nối.

Servlet container cũng có thể cấu hình HTTPS tại connector hoặc hoạt động sau reverse proxy kết thúc TLS. Khác biệt là Netty cho phép ứng dụng trực tiếp kiểm soát vị trí handler TLS trong pipeline, trong khi container thường đóng gói chi tiết này bằng cấu hình máy chủ.

### 7.3. TCP, UDP và HTTP không giống nhau

**TCP** có thứ tự byte và bảo đảm truyền dữ liệu theo cơ chế của TCP, nhưng **không có ranh giới thông điệp**; cần thiết kế framing. **UDP** truyền các datagram riêng biệt nhưng có thể mất, trùng hoặc đảo thứ tự; Netty thường sử dụng **NioDatagramChannel** và handler nhận **DatagramPacket**. Ứng dụng UDP tự xác định cách xử lý mất gói và tương quan yêu cầu/phản hồi nếu giao thức cần. **HTTP** đã có ngữ nghĩa request/response, header, trạng thái và nhiều quy tắc khác: dùng Netty để triển khai HTTP không khiến các yêu cầu đó biến mất.

### 7.4. Quan sát và vận hành

Ở mức Netty, nên theo dõi số Channel đang mở, kết nối tạo/đóng, tốc độ đọc/ghi, độ trễ handler, số tác vụ đang chờ, writable state, lỗi decoder, timeout, TLS handshake và các dấu hiệu rò rỉ ByteBuf. Đối với Servlet, nhiều chỉ số HTTP (request count, status code, latency, thread pool) thường đã được container/framework và thư viện quan sát tích hợp hỗ trợ. Dùng Netty trực tiếp thường đòi hỏi chủ động thiết kế thêm các chỉ số và cơ chế vận hành này.

## 8. Khi nào chọn Netty, khi nào chọn Servlet container?

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do |
| --- | --- | --- |
| REST API quản trị, CRUD, ứng dụng web theo chuẩn HTTP | Servlet container cùng HTTP framework | Có sẵn request/response, routing, middleware, quản lý lỗi và tích hợp hệ sinh thái |
| TCP server dùng giao thức nhị phân riêng với frame và codec tùy biến | Netty | Kiểm soát trực tiếp Channel, framing, handler và bộ nhớ |
| Gateway/proxy với rất nhiều kết nối tồn tại lâu và yêu cầu điều tiết I/O | Cân nhắc Netty và framework xây trên Netty | Pipeline và mô hình sự kiện thuận tiện để xử lý nhiều kết nối, nhưng phải đo tải thực tế |
| Server UDP hoặc hệ thống nhận datagram | Netty hoặc thư viện mạng tương ứng | Servlet API HTTP không phải mô hình tự nhiên cho UDP |
| HTTP API có streaming, WebSocket, số lượng kết nối lớn | Đánh giá cả container hiện đại và Netty-based stack | Cả hai hệ sinh thái đều có hỗ trợ bất đồng bộ; lựa chọn phụ thuộc framework và yêu cầu cụ thể |
| Ứng dụng có phần nghiệp vụ JDBC đồng bộ, phức tạp | Servlet hoặc tầng điều phối thread phù hợp; nếu dùng Netty phải offload | Tránh giữ EventLoop trong thời gian tác vụ chặn |

**Không có quy tắc “Netty luôn nhanh hơn Servlet container”.** Kết quả phụ thuộc protocol, kích thước và phân bố message, số kết nối nhàn rỗi, thời gian xử lý nghiệp vụ, client chậm, GC, cấu hình socket, giới hạn bộ nhớ và máy chạy. Một benchmark có ý nghĩa phải kiểm soát workload giống nhau, đo throughput cùng p95/p99 latency, CPU, memory và lỗi khi tăng tải. So sánh một echo TCP tối giản với một HTTP server có authentication, parsing và logging đầy đủ là so sánh không cân xứng.

Trong thực tế có thể **kết hợp** các tầng: ứng dụng nghiệp vụ sử dụng HTTP framework; một thành phần gateway dùng Netty; hoặc framework web/reactive sử dụng Netty làm transport phía dưới. Việc chọn transport không bắt buộc quyết định toàn bộ kiến trúc nghiệp vụ.

## 9. Các hiểu lầm thường gặp

**“Netty là Servlet container thay thế trực tiếp Tomcat.”** Không đúng. Netty tự cung cấp API và hạ tầng mạng; muốn có hành vi Servlet cần một lớp triển khai Servlet API tương ứng, không mặc nhiên có sẵn.

**“Servlet luôn block, Netty luôn non-blocking ở mọi đoạn code.”** Không đúng. Servlet hỗ trợ xử lý bất đồng bộ và I/O không chặn; trong Netty, mã của người lập trình vẫn có thể gọi hàm chặn khiến EventLoop tắc nghẽn.

**“Mỗi lần gọi channelRead nhận đúng một message TCP.”** Không đúng. TCP là byte stream; cần framing và giới hạn kích thước trước khi giải mã.

**“Đã dùng Java GC thì không cần quan tâm release ByteBuf.”** Không đúng. ByteBuf có reference counting, đặc biệt quan trọng với direct memory; phải tuân thủ quyền sở hữu buffer.

**“writeAndFlush thành công nghĩa là đối tác đã xử lý xong yêu cầu.”** Không đúng. Ứng dụng cần acknowledgment ở mức giao thức nếu muốn xác nhận xử lý phía nhận.

**“Nhiều kết nối đồng nghĩa Netty luôn hiệu quả hơn.”** Không nhất thiết. Lựa chọn phải dựa vào workload, yêu cầu vận hành, năng lực nhóm phát triển và phép đo tương đương.

## 10. Bài tập suy luận và tự kiểm tra

**Tình huống A — REST quản lý tài khoản.** Hệ thống nhận JSON qua HTTPS, dùng session/authorization, gọi database và xuất metrics HTTP. Hãy nêu những tính năng container/framework đã cung cấp, rồi liệt kê thành phần phải bổ sung nếu dùng Netty thuần. Dự kiến: HTTP codec, route, validation, xử lý lỗi, xác thực/phân quyền, TLS, giới hạn payload và quan sát.

**Tình huống B — TCP đo đạc.** 50.000 thiết bị duy trì kết nối, gửi bản tin nhị phân dài biến đổi. Thiết kế frame có trường độ dài; mô tả cách EventLoop nhận dữ liệu, decoder xử lý một frame chưa đủ, business handler xử lý thông điệp và cách tránh chặn EventLoop. Đánh giá lại mức tải thật bằng benchmark, không suy ra kết quả chỉ từ số kết nối.

**Tình huống C — Client chậm.** Server tạo dữ liệu nhanh hơn tốc độ đọc của client. Trình bày cách Channel writable/watermark, tạm dừng đọc, giới hạn queue và chính sách quá tải phối hợp để giữ bộ nhớ ổn định.

**Câu hỏi ngắn:**

1. Vì sao Servlet controller thường không cần viết TCP frame decoder?
2. Trong Netty, một EventLoop có thể xử lý nhiều Channel bằng cách nào, và chuyện gì xảy ra nếu một handler gọi tác vụ chặn 3 giây?
3. Phân biệt **ByteBuf.release()** với JVM garbage collection.
4. Vì sao ví dụ EchoHandler cần **retain()** trước **writeAndFlush(...)**?
5. Netty xử lý UDP khác TCP ở đơn vị dữ liệu nhận như thế nào?

**Gợi ý tự đánh giá:** Một câu trả lời đạt yêu cầu phải phân biệt được **trách nhiệm của giao thức và ứng dụng**, mô tả đúng mô hình **I/O hướng sự kiện**, và nhận diện ba nhóm rủi ro quan trọng khi sử dụng Netty trực tiếp: **block EventLoop**, **sai quyền sở hữu ByteBuf**, **thiếu backpressure/framing**.
