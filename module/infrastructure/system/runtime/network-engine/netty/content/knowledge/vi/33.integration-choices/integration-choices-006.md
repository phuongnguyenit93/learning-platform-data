# Nhúng TCP server Netty vào một ứng dụng Java

Netty có thể chạy như một máy chủ TCP ngay bên trong tiến trình Java đang phục vụ nghiệp vụ. Ứng dụng giữ quyền sở hữu vòng đời máy chủ, còn Netty quản lý socket, các luồng I/O, pipeline và bộ đệm của từng kết nối. Cách tích hợp này phù hợp khi một ứng dụng cần mở thêm một giao thức TCP chuyên dụng bên cạnh API HTTP, hoặc cần giao tiếp nhị phân có độ trễ thấp mà vẫn dùng chung mô hình triển khai và dịch vụ nghiệp vụ hiện có.

Bài học xây dựng một TCP server có thể khởi động và dừng cùng ứng dụng, đưa yêu cầu từ pipeline sang lớp nghiệp vụ, xử lý lỗi và áp lực tải, đồng thời kiểm thử được cả pipeline lẫn socket thật. Ví dụ dùng Netty 4.1, Java 17 và giao thức minh họa có độ dài khung 4 byte đứng trước phần thân UTF-8. Giao thức này chỉ nhằm làm rõ cách tích hợp; hệ thống thực tế cần định nghĩa định dạng thông điệp và quy tắc tương thích riêng.

Sau bài học, người học có thể:

- Quyết định khi nào nên nhúng Netty vào cùng JVM và khi nào nên tách thành dịch vụ riêng.
- Quản lý EventLoopGroup, listening Channel và các kết nối con theo vòng đời ứng dụng.
- Tổ chức pipeline có TLS, bộ giải mã khung, bộ mã hóa và handler nghiệp vụ đúng thứ tự.
- Chuyển công việc có khả năng chặn sang executor có giới hạn, trả kết quả về EventLoop an toàn.
- Kết hợp giới hạn hàng đợi, write buffer watermark và cơ chế đọc theo nhu cầu để kiểm soát tải.
- Kiểm thử logic bằng EmbeddedChannel và xác minh bind, kết nối, shutdown bằng TCP loopback.

## 1. Chọn cách tích hợp phù hợp

Nhúng Netty có nghĩa là TCP listener chạy trong cùng tiến trình và cùng vòng đời triển khai với ứng dụng Java. Nó không tự biến socket TCP thành một endpoint HTTP, cũng không thay thế web server mà framework đang dùng. Hai máy chủ có thể cùng tồn tại, thường trên hai cổng và hai giao thức riêng.

| Cách triển khai | Phù hợp khi | Đánh đổi chính |
|---|---|---|
| Nhúng Netty vào ứng dụng | TCP server cần gọi trực tiếp dịch vụ nghiệp vụ, dùng chung cấu hình và phát hành cùng ứng dụng | Lỗi tài nguyên hoặc quá tải của TCP server có thể ảnh hưởng các thành phần khác trong cùng JVM |
| Chạy Netty thành dịch vụ riêng | Cần scale, deploy, giới hạn tài nguyên hoặc cô lập sự cố độc lập | Phải quản lý giao tiếp liên dịch vụ, xác thực nội bộ và vận hành thêm một đơn vị triển khai |
| Dùng endpoint HTTP hiện có | Client và giao thức đã phù hợp với HTTP, không cần socket TCP chuyên dụng | Không đáp ứng được yêu cầu về giao thức nhị phân hoặc kết nối TCP dài hạn đặc thù |

Nên nhúng khi lợi ích của việc dùng chung tiến trình lớn hơn nhu cầu cô lập. Nếu TCP server có tải rất khác phần HTTP, cần mở rộng độc lập hoặc có mức độ tin cậy khác, tách thành tiến trình riêng thường dễ kiểm soát hơn. Đừng chọn nhúng chỉ vì thao tác tạo một ServerBootstrap khá ngắn; chi phí thật nằm ở vòng đời, giới hạn tài nguyên và ảnh hưởng khi một giao thức gặp sự cố.

## 2. Ranh giới kiến trúc trong cùng JVM

Một thiết kế rõ ràng chia trách nhiệm thành bốn lớp:

1. **Application lifecycle** tạo cấu hình, khởi động TCP server, công bố trạng thái sẵn sàng và yêu cầu dừng khi ứng dụng đóng.
2. **Netty transport** sở hữu EventLoopGroup, listening Channel và các Channel đại diện cho kết nối client.
3. **Protocol pipeline** giải mã byte thành thông điệp, kiểm tra định dạng, chuyển thông điệp đến handler và mã hóa phản hồi.
4. **Application service** thực hiện nghiệp vụ, truy cập kho dữ liệu hoặc gọi hệ thống khác. Lớp này không cần biết ByteBuf hay Channel nếu không có lý do cụ thể.

Luồng xử lý điển hình:

~~~mermaid
flowchart LR
    C[Client TCP] --> S[ServerSocketChannel]
    S --> E[EventLoop]
    E --> P[TLS và Pipeline]
    P --> D[Decoder và Handler]
    D --> A[Application Service]
    A --> D
    D --> P
    P --> E
    E --> C
~~~

Ứng dụng nên sở hữu một đối tượng quản lý Netty server. Đối tượng đó chịu trách nhiệm tạo và giải phóng tài nguyên. Mỗi kết nối có Channel và pipeline riêng; handler có trạng thái theo kết nối nên được tạo trong ChannelInitializer. Các dịch vụ nghiệp vụ dùng chung được truyền vào handler qua constructor hoặc một factory do dependency injection quản lý.

Giữ ranh giới này giúp ứng dụng không phải đưa ChannelHandlerContext, ByteBuf hoặc ChannelFuture vào mọi lớp nghiệp vụ. Handler chuyển đổi giữa mô hình giao thức và lời gọi dịch vụ; dịch vụ trả về kết quả nghiệp vụ; handler quyết định cách gửi kết quả qua kết nối.

## 3. Khai báo dependency và chọn transport

Với Maven, có thể dùng Netty BOM để khóa cùng một phiên bản cho các module. Chọn phiên bản Netty 4.1.x đã được dự án phê duyệt và cập nhật bảo mật; không trộn các phiên bản module khác nhau.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.netty</groupId>
      <artifactId>netty-bom</artifactId>
      <version>${netty.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
  </dependency>
</dependencies>
~~~

Thuộc tính netty.version phải được định nghĩa ở phần properties hoặc parent POM của dự án bằng một phiên bản cụ thể. netty-transport cung cấp bootstrap, channel và event loop; netty-codec cung cấp các decoder, encoder; netty-handler cung cấp các handler như SSL/TLS. Những dependency khác chỉ nên được thêm khi ứng dụng thực sự dùng đến.

Ví dụ dưới đây dùng NIO với NioServerSocketChannel nên chạy trên JDK mà không cần thư viện native bổ sung. Netty còn có transport native như epoll trên Linux hoặc kqueue trên BSD/macOS. Chỉ chọn transport native khi dự án quản lý đúng artifact theo hệ điều hành và kiến trúc CPU, có kiểm thử trên môi trường đích và có đường fallback phù hợp. Đừng để một native transport tùy chọn trở thành điều kiện khởi động ngầm trên mọi máy.

## 4. Định nghĩa framing trước khi viết handler

TCP là luồng byte có thứ tự. Một lần đọc từ socket có thể chứa một phần thông điệp, đúng một thông điệp hoặc nhiều thông điệp liền nhau. Ranh giới lần đọc không phải ranh giới thông điệp. Vì vậy, handler nghiệp vụ không được giả định mỗi sự kiện channelRead tương ứng với một request hoàn chỉnh.

Ví dụ trong bài dùng định dạng:

| Thành phần | Quy tắc |
|---|---|
| Header | Số nguyên unsigned theo quy ước giao thức, 4 byte, big-endian |
| Length | Số byte của phần thân, không tính 4 byte header |
| Body | Chuỗi UTF-8 trong ví dụ |
| Giới hạn | Tối đa 64 KiB phần thân |
| Phản hồi | Cùng framing, phần thân bắt đầu bằng chuỗi OK |

Giao thức thực tế cần định nghĩa thêm phiên bản, loại thông điệp, mã lỗi, timeout, xác thực, giới hạn kích thước và cách xử lý dữ liệu không hợp lệ. Cần thống nhất rõ length tính phần nào, byte order, charset và quy tắc tương thích giữa client với server. Hai phía phải dùng cùng một hợp đồng giao thức.

Netty cung cấp LengthFieldBasedFrameDecoder để ghép các mảnh TCP thành frame. Với header dài 4 byte nằm ở offset 0, chiều dài frame gồm header và body, và muốn bỏ header trước khi chuyển body cho decoder tiếp theo, cấu hình là:

~~~java
private static final int LENGTH_FIELD_BYTES = 4;
private static final int MAX_BODY_BYTES = 64 * 1024;
private static final int MAX_FRAME_BYTES =
    LENGTH_FIELD_BYTES + MAX_BODY_BYTES;

new LengthFieldBasedFrameDecoder(
    MAX_FRAME_BYTES,
    0,
    LENGTH_FIELD_BYTES,
    0,
    LENGTH_FIELD_BYTES
);
~~~

Tham số cuối yêu cầu decoder bỏ 4 byte header khỏi frame đầu ra. Giới hạn MAX_FRAME_BYTES bao gồm cả header. Cấu hình giới hạn ngay tại decoder để một client không thể gửi length khổng lồ và buộc server tích lũy bộ nhớ vô hạn. Nếu giao thức dùng độ dài khác, offset khác hoặc header có phần mở rộng, phải tính lại các tham số thay vì sao chép nguyên ví dụ.

## 5. Tổ chức pipeline inbound và outbound

Pipeline có hai chiều xử lý. Sự kiện inbound đi từ đầu pipeline đến cuối pipeline. Sự kiện outbound đi ngược từ cuối về đầu. Thứ tự thêm handler do đó ảnh hưởng trực tiếp đến kết quả mã hóa.

Với giao thức minh họa, pipeline theo thứ tự:

1. TLS handler nếu bật TLS.
2. LengthFieldBasedFrameDecoder để tách frame TCP.
3. StringDecoder để chuyển body byte thành chuỗi UTF-8.
4. LengthFieldPrepender để thêm header độ dài cho dữ liệu outbound.
5. StringEncoder để mã hóa chuỗi thành UTF-8.
6. Handler nghiệp vụ ở cuối pipeline.

Khi nhận dữ liệu, TLS giải mã trước, frame decoder tách thông điệp, StringDecoder tạo chuỗi rồi handler nghiệp vụ xử lý. Khi handler gọi ctx.writeAndFlush với một chuỗi, luồng outbound đi ngược qua StringEncoder, LengthFieldPrepender, TLS rồi mới đến socket. Vì vậy, encoder được thêm trước handler nghiệp vụ trong danh sách pipeline.

~~~mermaid
flowchart LR
    subgraph Inbound
      I[Socket] --> T[TLS decode]
      T --> F[Frame decoder]
      F --> S[String decoder]
      S --> H[Business handler]
    end
    subgraph Outbound
      H2[Business handler] --> E[String encoder]
      E --> L[Length prepender]
      L --> T2[TLS encode]
      T2 --> O[Socket]
    end
~~~

Nếu handler gọi ctx.writeAndFlush, Netty bắt đầu tìm handler outbound từ context hiện tại đi về phía đầu pipeline. Nếu gọi channel.writeAndFlush, điểm bắt đầu là cuối pipeline. Hãy chọn API có chủ ý và kiểm tra thứ tự bằng một bài test pipeline; nhiều lỗi encoder không nằm ở bản thân encoder mà nằm ở vị trí handler hoặc điểm bắt đầu của sự kiện outbound.

Handler có trạng thái riêng cho từng client nên được khởi tạo trong ChannelInitializer. Chỉ đánh dấu một handler là Sharable khi nó thật sự không giữ trạng thái mutable theo kết nối và mọi dependency được dùng đồng thời đều thread-safe. Không chia sẻ một handler lưu buffer, sequence number hoặc trạng thái xác thực giữa các channel.

### Quyền sở hữu ByteBuf trong pipeline

ByteBuf là đối tượng reference-counted. Khi refCnt về 0, vùng nhớ mà buffer quản lý có thể được giải phóng hoặc tái sử dụng. Handler phải biết mình đang sở hữu buffer hay chỉ đang mượn nó. SimpleChannelInboundHandler mặc định tự release thông điệp inbound sau khi channelRead0 kết thúc; vì vậy không giữ ByteBuf nhận được trong field hoặc chuyển nó sang tác vụ bất đồng bộ sau khi callback trả về, trừ khi đã retain đúng cách. Trong ví dụ chính, StringDecoder chuyển ByteBuf thành String trước khi handler nghiệp vụ chạy, nên handler đó không phải quản lý vòng đời ByteBuf đầu vào.

ChannelInboundHandlerAdapter không tự động release thông điệp. Nếu handler tiêu thụ một ByteBuf mà không chuyển tiếp, nó phải release buffer. Nếu gọi fireChannelRead để chuyển thông điệp cho handler kế tiếp, quyền sở hữu được chuyển tiếp cùng thông điệp. Khi cần dùng buffer sau callback, có thể retain hoặc tạo retainedDuplicate; duplicate thông thường không tăng reference count. Với dữ liệu nhỏ, sao chép sang DTO bất biến thường dễ kiểm soát vòng đời hơn việc giữ một ByteBuf qua nhiều thread.

## 6. Xây dựng TCP server tối thiểu có thể nhúng

Lớp dưới đây sở hữu hai nhóm event loop: một nhóm nhận kết nối và một nhóm xử lý I/O của các kết nối con. Một boss event loop thường đủ cho server TCP thông thường; worker group dùng cấu hình mặc định của Netty trong ví dụ. Hệ thống tải lớn nên đo đạc rồi cấu hình số worker theo CPU, kiểu workload và giới hạn tài nguyên.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.charset.StandardCharsets;

public final class NettyTcpServer implements AutoCloseable {
    private static final int LENGTH_FIELD_BYTES = 4;
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private static final int MAX_FRAME_BYTES =
        LENGTH_FIELD_BYTES + MAX_BODY_BYTES;

    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    private volatile Channel serverChannel;
    private boolean closed;

    public synchronized void start(SocketAddress address)
            throws InterruptedException {
        if (closed) {
            throw new IllegalStateException("Server has already been closed");
        }
        if (serverChannel != null) {
            throw new IllegalStateException("Server is already started");
        }

        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 256)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childOption(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(32 * 1024, 64 * 1024)
            )
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline()
                        .addLast(
                            "frameDecoder",
                            new LengthFieldBasedFrameDecoder(
                                MAX_FRAME_BYTES,
                                0,
                                LENGTH_FIELD_BYTES,
                                0,
                                LENGTH_FIELD_BYTES
                            )
                        )
                        .addLast(
                            "stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8)
                        )
                        .addLast(
                            "lengthEncoder",
                            new LengthFieldPrepender(LENGTH_FIELD_BYTES)
                        )
                        .addLast(
                            "stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8)
                        )
                        .addLast("requestHandler", new RequestHandler());
                }
            });

        ChannelFuture bindFuture = bootstrap.bind(address);
        try {
            bindFuture.sync();
            serverChannel = bindFuture.channel();
        } catch (InterruptedException exception) {
            bindFuture.cancel(false);
            Thread.currentThread().interrupt();
            close();
            throw exception;
        } catch (RuntimeException exception) {
            bindFuture.channel().close();
            close();
            throw exception;
        }
    }

    public int port() {
        Channel channel = serverChannel;
        if (channel == null || !channel.isActive()) {
            throw new IllegalStateException("Server is not bound");
        }
        return ((InetSocketAddress) channel.localAddress()).getPort();
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        closed = true;

        Channel channel = serverChannel;
        serverChannel = null;
        if (channel != null) {
            channel.close().syncUninterruptibly();
        }

        bossGroup.shutdownGracefully().syncUninterruptibly();
        workerGroup.shutdownGracefully().syncUninterruptibly();
    }

    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext context,
                String request) {
            String response = "OK " + request.trim();
            context.writeAndFlush(response);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext context,
                Throwable cause) {
            // Trong ứng dụng thật, ghi log có cấu trúc và không log bí mật.
            context.close();
        }
    }
}
~~~

Một vài điểm trong ví dụ cần được hiểu đúng:

- ServerBootstrap.bind tạo listening channel. Server channel nhận kết nối; mỗi client được Netty biểu diễn bằng một child channel có pipeline riêng.
- SO_BACKLOG là gợi ý kích thước hàng đợi kết nối chờ ở tầng hệ điều hành; giá trị hiệu lực còn phụ thuộc giới hạn của hệ điều hành.
- TCP_NODELAY tắt Nagle cho child channel, có thể giảm độ trễ với thông điệp nhỏ nhưng tăng số packet. Hãy đo theo workload.
- SO_KEEPALIVE bật TCP keepalive ở hệ điều hành. Nó không thay thế heartbeat ở tầng giao thức hoặc timeout nghiệp vụ.
- WRITE_BUFFER_WATER_MARK đặt ngưỡng báo trạng thái writable cho outbound buffer. Nó không tự giới hạn mọi hàng đợi do ứng dụng tạo.
- start gọi sync để chỉ trả về sau khi bind thành công. Đây là thao tác chờ có chủ ý trên thread khởi động ứng dụng, không được gọi từ EventLoop.
- close chờ giải phóng tài nguyên nên cũng phải được gọi từ thread quản lý vòng đời, không gọi bên trong handler hoặc EventLoop.

Phương thức port hữu ích khi bind cổng 0 trong kiểm thử. Trong môi trường thật, cổng thường đến từ cấu hình. Nếu bind thất bại, chẳng hạn cổng đã được tiến trình khác sử dụng hoặc địa chỉ bind không tồn tại, start ném lỗi và giải phóng các event loop đã tạo. Ứng dụng phải coi lỗi bind là lỗi khởi động nếu TCP listener là thành phần bắt buộc.

## 7. Gắn server vào vòng đời ứng dụng

Trong chương trình Java độc lập, đối tượng quản lý có thể được tạo lúc khởi động và đóng bằng shutdown hook:

~~~java
import java.net.InetSocketAddress;

public final class Application {
    public static void main(String[] args) throws InterruptedException {
        NettyTcpServer server = new NettyTcpServer();
        server.start(new InetSocketAddress("0.0.0.0", 9000));

        Runtime.getRuntime().addShutdownHook(
            new Thread(server::close, "netty-shutdown")
        );
    }
}
~~~

Địa chỉ 0.0.0.0 cho phép bind trên mọi interface IPv4 của máy. Chỉ dùng khi đó là chủ đích triển khai; nếu listener chỉ dành cho tiến trình cục bộ hoặc một interface riêng, hãy bind địa chỉ cụ thể. Trong container, cần cấu hình địa chỉ bind và publish cổng phù hợp với mạng của nền tảng.

Trong ứng dụng Spring, một bean triển khai SmartLifecycle là một điểm tích hợp phù hợp. start đọc cấu hình, gọi server.start và chỉ đánh dấu running sau khi bind thành công. stop đóng server và chỉ gọi callback sau khi quá trình đóng đã hoàn tất. Chọn phase sao cho TCP server dừng trước các dịch vụ mà handler cần dùng trong giai đoạn drain. Nếu dùng @PreDestroy hoặc destroyMethod, bảo đảm đối tượng chỉ có một chủ sở hữu vòng đời và thao tác đóng có tính idempotent.

Không khởi động Netty bằng một static initializer. Cách đó làm cho thứ tự khởi tạo khó kiểm soát, khó đưa cấu hình và dependency vào, và có thể tạo thread trước khi application context sẵn sàng. Cũng không tạo một EventLoopGroup mới cho mỗi kết nối; group được chia sẻ giữa nhiều channel và tồn tại trong suốt vòng đời server.

Trạng thái readiness chỉ nên chuyển sang sẵn sàng sau khi bind thành công và các dependency bắt buộc đã sẵn sàng. Khi dừng, chuyển readiness sang không sẵn sàng trước khi đóng listener để bộ điều phối có thời gian ngừng gửi traffic mới.

## 8. Đưa dịch vụ nghiệp vụ vào handler

Handler nên làm công việc giao thức ngắn gọn: xác thực cấu trúc thông điệp, kiểm tra giới hạn, chuyển đổi dữ liệu, gọi dịch vụ và gửi phản hồi. Có thể truyền dịch vụ vào constructor của handler từ ChannelInitializer. Nếu service là singleton được dùng bởi nhiều EventLoop, nó phải hỗ trợ truy cập đồng thời hoặc tự quản lý đồng bộ.

Một handler xử lý request đơn giản có thể gọi dịch vụ trực tiếp nếu thao tác thực sự ngắn, không chặn và có thời gian thực thi dự đoán được. Truy vấn JDBC, đọc file, gọi HTTP đồng bộ, chờ lock lâu hoặc tính toán CPU nặng không nên chạy trên EventLoop. Một EventLoop thường phục vụ nhiều channel; một thao tác chặn có thể làm tất cả channel trên loop đó chậm theo.

Ví dụ tạo executor với số thread và hàng đợi hữu hạn:

~~~java
ThreadPoolExecutor businessExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(512),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Đây chỉ là cấu hình minh họa. Kích thước pool và queue phải dựa trên thời gian xử lý, số kết nối, CPU, giới hạn dependency và mục tiêu latency. AbortPolicy làm cho tình trạng quá tải hiển thị thành RejectedExecutionException để handler có thể phản hồi có kiểm soát.

Với công việc có khả năng chặn, chuyển sang executor có giới hạn:

~~~java
try {
    businessExecutor.execute(() -> {
        final String response;
        try {
            response = applicationService.handle(request);
        } catch (RuntimeException failure) {
            scheduleResponse(context, "ERR");
            return;
        }
        scheduleResponse(context, response);
    });
} catch (RejectedExecutionException overloaded) {
    context.writeAndFlush("BUSY");
}
~~~

Hàm scheduleResponse đưa thao tác ghi về executor của channel:

~~~java
private static void scheduleResponse(
        ChannelHandlerContext context,
        String response) {
    try {
        context.executor().execute(() -> {
            if (context.channel().isActive()) {
                context.writeAndFlush(response);
            }
        });
    } catch (RejectedExecutionException shuttingDown) {
        context.channel().close();
    }
}
~~~

Đây là phần minh họa cho luồng xử lý, không phải một executor hoàn chỉnh. Trong ứng dụng thật, businessExecutor nên có số thread và hàng đợi hữu hạn, chính sách từ chối rõ ràng, tên thread dễ nhận biết và cơ chế shutdown. Khi executor từ chối tác vụ, handler cần phản hồi quá tải hoặc đóng kết nối theo hợp đồng giao thức. Không dùng hàng đợi không giới hạn để che giấu việc tốc độ request lớn hơn năng lực xử lý.

Các đoạn mã executor cần những import java.util.concurrent tương ứng, gồm ArrayBlockingQueue, RejectedExecutionException, ThreadPoolExecutor và TimeUnit.

Nếu công việc có thể hoàn tất sau khi client đã đóng kết nối, kiểm tra channel còn active trước khi ghi. Nếu nghiệp vụ có side effect, việc client ngắt kết nối không có nghĩa side effect đã được hủy; cần deadline, idempotency key hoặc cơ chế hủy được thiết kế ở tầng nghiệp vụ.

Offload nhiều request của cùng một kết nối sang pool chung có thể làm phản hồi về sai thứ tự vì tác vụ hoàn tất không theo thứ tự nhận. Nếu giao thức yêu cầu thứ tự, hãy xử lý tuần tự theo channel, dùng sequence number và bộ sắp xếp kết quả, hoặc yêu cầu client ghép request/response bằng correlation ID. Không giả định EventLoop tự khôi phục thứ tự sau khi công việc đã được phân tán sang nhiều thread.

## 9. Backpressure và giới hạn tài nguyên

Khi client đọc chậm hoặc server tạo phản hồi nhanh hơn tốc độ mạng, outbound buffer tăng. Netty dùng write buffer watermark để thay đổi trạng thái Channel.isWritable. Handler có thể lắng nghe channelWritabilityChanged và giảm việc tạo dữ liệu mới khi channel không còn writable.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext context) {
    if (context.channel().isWritable()) {
        readGate.resume(ReadPauseReason.OUTBOUND_BACKLOG);
    } else {
        readGate.pause(ReadPauseReason.OUTBOUND_BACKLOG);
    }
    context.fireChannelWritabilityChanged();
}
~~~

readGate trong ví dụ đại diện cho bộ điều phối trạng thái đọc của ứng dụng. Nó cần hợp nhất nhiều lý do tạm dừng, chẳng hạn outbound backlog, business executor đầy, đang drain hoặc dependency chưa sẵn sàng. Chỉ bật lại AUTO_READ khi tất cả lý do tạm dừng đã được gỡ. Nếu mỗi handler tự gọi setAutoRead(true) mà không biết trạng thái của handler khác, một lý do tạm dừng có thể bị xóa nhầm.

WRITE_BUFFER_WATER_MARK điều khiển tín hiệu dựa trên dữ liệu outbound đang chờ ghi. Nó không tự giới hạn hàng đợi businessExecutor, danh sách response đang chờ trong ứng dụng hoặc lượng dữ liệu client có thể gửi vào. Cần giới hạn từng lớp:

- Kích thước frame và tổng byte được phép tích lũy cho một kết nối.
- Số request đang xử lý đồng thời trên mỗi kết nối và trên toàn server.
- Số tác vụ và dung lượng hàng đợi của executor nghiệp vụ.
- Số phản hồi hoặc byte outbound đang chờ ghi.
- Thời gian xử lý, thời gian chờ và thời gian giữ kết nối.

Khi áp lực tăng, ứng dụng có thể tạm dừng đọc bằng AUTO_READ, chỉ gọi read theo nhu cầu, giới hạn số request đang bay, từ chối request mới hoặc đóng kết nối vi phạm giới hạn. Lựa chọn phải phù hợp với giao thức. Không chỉ tăng kích thước heap hoặc hàng đợi: việc đó có thể biến quá tải ngắn thành lỗi bộ nhớ kéo dài.

## 10. Thêm TLS vào server TCP

Nếu dữ liệu đi qua mạng không tin cậy, cân nhắc TLS để bảo vệ tính bí mật, toàn vẹn và xác thực peer. Netty cung cấp SslContext và SslHandler. Tạo SslContext khi cấu hình server được nạp, sau đó tạo SslHandler riêng cho từng channel vì mỗi kết nối cần trạng thái handshake riêng.

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;
import javax.net.ssl.SSLException;

private static SslContext createSslContext(
        File certificateChainFile,
        File privateKeyFile) throws SSLException {
    return SslContextBuilder
        .forServer(certificateChainFile, privateKeyFile)
        .build();
}

channel.pipeline()
    .addLast("tls", sslContext.newHandler(channel.alloc()))
    .addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
        MAX_FRAME_BYTES, 0, 4, 0, LENGTH_FIELD_BYTES
    ))
    .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("lengthEncoder", new LengthFieldPrepender(LENGTH_FIELD_BYTES))
    .addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("requestHandler", new RequestHandler());
~~~

TLS handler đứng trước decoder trong thứ tự pipeline để dữ liệu inbound được giải mã trước khi xử lý framing. Với outbound, dữ liệu đi ngược pipeline và được TLS mã hóa trước khi ghi ra socket. Cấu hình handshake timeout, phiên bản TLS, cipher suite, xác thực client nếu cần và chính sách chứng thư. Không tạo SSL engine dùng chung giữa các kết nối, không ghi private key hoặc secret vào log, và không tắt xác thực chứng thư chỉ để làm cho kiểm thử chạy qua.

TLS handshake là một phần của vòng đời kết nối. Có thể cần giới hạn số handshake đồng thời, timeout và tốc độ tạo kết nối để giảm nguy cơ cạn tài nguyên. Khi xoay vòng chứng thư, cần chiến lược tạo context mới và cho các kết nối cũ kết thúc theo chính sách; không giả định một kết nối đã mở tự động dùng chứng thư mới.

## 11. Quản lý kết nối và graceful shutdown

Đóng listening channel ngăn server nhận kết nối mới nhưng không tự đóng các child channel đã được chấp nhận. Nếu ứng dụng cần shutdown có kiểm soát, hãy theo dõi child channel, đánh dấu hệ thống đang drain và chờ các request đang xử lý trong một khoảng thời gian hữu hạn.

Có thể dùng ChannelGroup để quản lý tập hợp child channel:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

private final ChannelGroup childChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Trong initChannel:
childChannels.add(channel);
~~~

Một trình tự shutdown thực tế:

1. Chuyển readiness sang không sẵn sàng để bộ điều phối ngừng gửi kết nối mới.
2. Đánh dấu tầng nghiệp vụ đang drain; từ chối request mới hoặc trả mã busy theo giao thức.
3. Đóng server channel để ngừng accept kết nối mới.
4. Chờ số request đang xử lý giảm về 0 trong thời hạn đã cấu hình.
5. Đóng các child channel còn lại khi hết thời hạn; gửi thông điệp đóng theo giao thức nếu giao thức hỗ trợ.
6. Dừng business executor sau khi các tác vụ được xử lý hoặc hủy theo chính sách.
7. Gọi shutdownGracefully trên boss và worker EventLoopGroup, rồi chờ hoàn tất từ thread quản lý vòng đời.

ChannelGroup giúp tìm và đóng các kết nối còn lại, nhưng bản thân nó không biết request nào đang chạy hoặc khi nào nghiệp vụ đã drain xong. Muốn chờ đúng, ứng dụng phải theo dõi số request đang xử lý hoặc trạng thái tác vụ theo channel. Cần đặt deadline tổng thể để một client không hợp tác không thể giữ tiến trình sống vô hạn.

Đóng tài nguyên theo đúng thứ tự rất quan trọng. Nếu dừng business executor trước khi channel đã ngừng nhận request, handler có thể liên tục bị từ chối. Nếu dừng EventLoopGroup quá sớm, callback hoàn tất nghiệp vụ có thể không còn event loop để gửi phản hồi. Tất cả thao tác chờ phải diễn ra ngoài EventLoop.

## 12. Kiểm thử pipeline bằng EmbeddedChannel

EmbeddedChannel cho phép chạy handler và codec trong bộ nhớ, không cần mở cổng TCP. Nó phù hợp để kiểm tra framing, thứ tự pipeline, chuyển đổi dữ liệu, phản hồi và xử lý lỗi. Ví dụ dưới đây dùng cùng pipeline với server:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class RequestPipelineTest {
    @Test
    void decodesRequestAndEncodesResponse() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 64 * 1024, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyTcpServer.RequestHandler()
        );

        byte[] body = "xin chao".getBytes(StandardCharsets.UTF_8);
        ByteBuf request = Unpooled.buffer(4 + body.length);
        request.writeInt(body.length);
        request.writeBytes(body);

        try {
            channel.writeInbound(request);

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                int responseLength = response.readInt();
                byte[] responseBody = new byte[responseLength];
                response.readBytes(responseBody);
                assertEquals(
                    "OK xin chao",
                    new String(responseBody, StandardCharsets.UTF_8)
                );
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

RequestHandler trong test phải là cùng handler logic với production hoặc một handler được inject qua factory dùng chung. Tránh sao chép một phiên bản đơn giản khác vào test vì test khi đó có thể xanh trong khi pipeline thật sai.

Đặt test cùng package với NettyTcpServer để có thể truy cập RequestHandler package-private trong ví dụ; trong dự án lớn, có thể chuyển handler thành class riêng và inject qua factory.

Mở rộng test bằng cách chia header và body thành nhiều lần writeInbound để xác nhận decoder xử lý được frame bị phân mảnh. Gửi hai frame liên tiếp trong một lần ghi để xác nhận decoder tách được nhiều thông điệp. Thử length âm nếu giao thức biểu diễn signed length, length vượt giới hạn, frame rỗng, UTF-8 sai định dạng, kết nối đóng giữa frame và exception trong handler. Với ByteBuf, luôn xác định rõ bên nào sở hữu buffer và bên nào phải release.

EmbeddedChannel không kiểm tra việc bind cổng, TCP handshake, kernel buffer, firewall, TLS certificate thật hoặc hành vi khi client ngắt kết nối ở cấp socket. Cần thêm integration test dùng cổng 0 trên loopback:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

NettyTcpServer server = new NettyTcpServer();
server.start(new InetSocketAddress("127.0.0.1", 0));

try (Socket socket = new Socket("127.0.0.1", server.port())) {
    DataOutputStream output =
        new DataOutputStream(socket.getOutputStream());
    DataInputStream input =
        new DataInputStream(socket.getInputStream());

    byte[] body = "hello".getBytes(StandardCharsets.UTF_8);
    output.writeInt(body.length);
    output.write(body);
    output.flush();

    int responseLength = input.readInt();
    byte[] response = input.readNBytes(responseLength);
    // Xác nhận response bằng OK hello.
} finally {
    server.close();
}
~~~

Trong bộ test thực tế, dùng timeout đọc socket để test không treo vô hạn; bảo đảm server được đóng trong finally hoặc try-with-resources. Bổ sung test bind thất bại khi cổng đã được chiếm, server không nhận kết nối sau khi stop và child channel được đóng trong thời hạn shutdown.

## 13. Quan sát và vận hành trong môi trường thật

Một TCP listener có thể bind thành công nhưng vẫn không phục vụ được traffic nếu pipeline lỗi, executor đầy hoặc dependency nghiệp vụ không đáp ứng. Vì vậy, readiness nên phản ánh khả năng nhận request, không chỉ sự tồn tại của JVM.

Những chỉ số nên theo dõi gồm:

- Trạng thái bind, địa chỉ và cổng đang lắng nghe.
- Số kết nối đang hoạt động, số kết nối mới, số lần đóng và lý do đóng.
- Số frame hợp lệ, frame quá lớn, thông điệp sai định dạng và lỗi giải mã.
- Thời gian xử lý nghiệp vụ, thời gian chờ executor, số tác vụ bị từ chối và độ dài hàng đợi.
- Số lần channel chuyển sang không writable, pending outbound bytes và thời gian duy trì trạng thái đó.
- Số TLS handshake thành công/thất bại, timeout và lỗi xác thực chứng thư.
- Độ trễ EventLoop, CPU, heap, direct memory và số buffer bị rò rỉ nếu bật leak detection trong môi trường phù hợp.

Log nên có connection ID, loại sự kiện, mã lỗi và thời điểm; tránh ghi toàn bộ payload nếu có thể chứa thông tin xác thực hoặc dữ liệu cá nhân. Khi chẩn đoán một request chậm, phân biệt thời gian chờ trên EventLoop, thời gian chờ business executor, thời gian gọi dependency và thời gian ghi mạng. Một con số latency tổng không đủ để xác định điểm nghẽn.

Trong container hoặc nền tảng điều phối, cấu hình cổng TCP riêng, network policy và health check tương ứng. Readiness phải chuyển trạng thái khi server bind thành công và khi bắt đầu drain. Liveness không nên thất bại chỉ vì một dependency tạm thời chậm nếu việc restart toàn tiến trình sẽ làm tình hình xấu hơn.

## 14. Những lỗi tích hợp thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Server khởi động nhưng client không kết nối được | Bind sai interface, cổng chưa được publish hoặc firewall chặn | Kiểm tra địa chỉ local, port mapping, route và network policy |
| Request bị ghép hoặc tách sai | Giả định một lần đọc tương ứng một thông điệp | Thêm frame decoder với giới hạn rõ ràng |
| Client gửi length rất lớn làm tăng bộ nhớ | Decoder không giới hạn frame hoặc ứng dụng tích lũy dữ liệu không giới hạn | Đặt max frame length và timeout đọc |
| Nhiều kết nối cùng chậm khi một request nặng | Handler chặn EventLoop | Offload sang executor hữu hạn và đo EventLoop lag |
| Bộ nhớ tăng khi client đọc chậm | Ghi outbound không kiểm soát hoặc hàng đợi ứng dụng không giới hạn | Theo dõi isWritable, watermark và giới hạn số byte chờ |
| Phản hồi về sai thứ tự | Nhiều request cùng channel được offload chạy song song | Tuần tự hóa theo channel hoặc dùng correlation ID |
| Ứng dụng không thoát sau khi đóng context | EventLoopGroup hoặc executor chưa shutdown | Xác định đúng chủ sở hữu và đóng mọi tài nguyên trong lifecycle |
| Lỗi encoder hoặc dữ liệu thiếu header | Sai thứ tự pipeline hoặc dùng sai write context | Kiểm tra chiều inbound/outbound bằng EmbeddedChannel |
| Rò rỉ direct memory | ByteBuf không được release hoặc retain không cân bằng | Kiểm tra quyền sở hữu buffer, dùng leak detection khi điều tra |
| Shutdown làm mất request đang xử lý | Đóng child channel hoặc executor quá sớm | Drain có deadline, sau đó mới đóng kết nối và executor |

Một số ngoại lệ như ClosedChannelException có thể xuất hiện do client đóng kết nối đồng thời với lúc server gửi phản hồi. Không phải mọi lỗi ghi đều là lỗi hệ thống; cần phân loại theo trạng thái channel và giao thức. Ngược lại, không được nuốt mọi exception rồi tiếp tục giữ kết nối ở trạng thái không xác định.

## 15. Checklist trước khi đưa vào production

- [ ] Cổng, bind address, backlog, worker count và giới hạn frame đến từ cấu hình có kiểm soát.
- [ ] Giao thức quy định rõ framing, byte order, charset, message type, timeout và mã lỗi.
- [ ] Decoder giới hạn kích thước và handler kiểm tra dữ liệu trước khi gọi nghiệp vụ.
- [ ] Handler theo kết nối không bị chia sẻ ngoài ý muốn; shared service an toàn khi gọi đồng thời.
- [ ] Công việc chặn được offload sang executor có giới hạn và chính sách từ chối.
- [ ] Không có thao tác chờ Future, I/O đồng bộ hoặc lock dài trên EventLoop.
- [ ] Hàng đợi inbound, outbound và business đều có giới hạn; backpressure có đường resume rõ ràng.
- [ ] TLS, xác thực peer và quản lý certificate phù hợp với môi trường triển khai.
- [ ] Readiness chỉ bật sau bind; shutdown ngừng accept, drain có deadline và đóng child channel.
- [ ] EmbeddedChannel test framing và pipeline; integration test xác nhận socket, bind và shutdown.
- [ ] Metrics phân biệt EventLoop, executor, dependency và network; log không làm lộ payload nhạy cảm.

## 16. Bài tập thực hành

1. Thêm một trường message type vào body và tách handler theo loại thông điệp. Giữ nguyên framing bên ngoài.
2. Thay StringDecoder bằng decoder riêng trả về một message object bất biến. Kiểm tra trường bắt buộc và giới hạn từng trường.
3. Chuyển lời gọi nghiệp vụ sang ThreadPoolExecutor có hàng đợi hữu hạn. Khi đầy, trả mã busy và đo số lần từ chối.
4. Viết read gate có nhiều pause reason để kết hợp outbound watermark với trạng thái quá tải của business executor.
5. Bật TLS, thêm handshake timeout và viết integration test bằng chứng thư thử nghiệm.
6. Theo dõi child channel và request đang chạy; mô phỏng shutdown trong khi một request chậm để xác nhận drain có giới hạn thời gian.
7. Viết test gửi một frame thành nhiều mảnh và nhiều frame trong một lần ghi; xác minh nội dung phản hồi và không rò rỉ ByteBuf.

## 17. Câu hỏi tự kiểm tra

**Vì sao không thể dùng mỗi lần channelRead làm một thông điệp?**

Vì TCP chỉ cung cấp luồng byte. Ranh giới packet, lần đọc và thông điệp ứng dụng không nhất thiết trùng nhau. Cần framing ở pipeline trước khi gọi handler nghiệp vụ.

**Vì sao server cần hai EventLoopGroup trong ServerBootstrap?**

Nhóm boss nhận kết nối mới và đăng ký child channel; nhóm worker xử lý I/O của các child channel. Tách vai trò giúp accept không bị lẫn với công việc I/O thường xuyên.

**Vì sao không gọi truy vấn JDBC đồng bộ trong channelRead0?**

Handler chạy trên EventLoop. Một truy vấn chậm có thể chặn xử lý của nhiều channel được gán cho cùng loop. Hãy offload sang executor hữu hạn và đưa kết quả về đúng channel.

**Đóng server channel có đóng mọi client channel không?**

Không. Server channel là listener nhận kết nối; các child channel đã accept có vòng đời riêng. Muốn drain và đóng chúng cần theo dõi child channel, chẳng hạn bằng ChannelGroup.

**WRITE_BUFFER_WATER_MARK có giới hạn toàn bộ bộ nhớ của ứng dụng không?**

Không. Nó điều khiển ngưỡng writable dựa trên outbound buffer của channel. Hàng đợi executor, dữ liệu đang xử lý và buffer do ứng dụng giữ vẫn cần giới hạn riêng.

**EmbeddedChannel có thay thế được kiểm thử TCP thật không?**

Không. Nó kiểm tra codec và handler trong bộ nhớ. Bind, socket handshake, TLS thực, network policy, timeout và hành vi khi peer ngắt kết nối cần integration test phù hợp.

## 18. Tài liệu tham khảo

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html) — mô hình bootstrap, channel, pipeline và ví dụ client/server.
- [ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — cấu hình server channel, child handler và bind.
- [EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html) — quản lý nhóm event loop và shutdown.
- [ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — thứ tự handler và chiều sự kiện.
- [LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — tách frame dựa trên trường độ dài.
- [SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — tích hợp TLS vào pipeline.
- [EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử channel và pipeline trong bộ nhớ.

Khi nâng cấp Netty, cần đối chiếu API với đúng phiên bản dependency của ứng dụng và chạy lại cả unit test lẫn integration test trên transport được triển khai. Việc compile thành công chưa chứng minh cấu hình socket, TLS, backpressure hoặc shutdown phù hợp với tải production.
