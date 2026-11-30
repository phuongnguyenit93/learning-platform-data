# Netty làm tầng truyền tải bên dưới thư viện cấp cao

Một thư viện mạng cấp cao thường muốn cung cấp cho ứng dụng các thao tác có ý nghĩa như `connect`, `sendRequest`, `subscribe`, `publish` hoặc `close`. Người dùng thư viện không nên phải tự tạo socket, ghép byte thành frame hay quản lý từng lần đọc dữ liệu. Netty có thể đảm nhiệm phần I/O bên dưới những API đó: mở kết nối, phân phối sự kiện, chuyển byte qua pipeline và quản lý tài nguyên mạng.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, mục tiêu của lựa chọn tích hợp này là đặt Netty đúng vị trí trong kiến trúc. Netty cung cấp các primitive mạng có hiệu năng cao; thư viện cấp cao vẫn chịu trách nhiệm về giao thức, mô hình request/response, chính sách retry, xác thực ở cấp ứng dụng và API mà lập trình viên sử dụng. Ranh giới rõ ràng giúp thay đổi transport, kiểm thử giao thức và nâng cấp Netty mà ít ảnh hưởng đến người dùng thư viện.

## 1. Xác định ranh giới giữa Netty và thư viện

Hãy hình dung một thư viện RPC. Ứng dụng gọi `client.call(request)` và nhận về một kết quả bất đồng bộ. Bên dưới, thư viện mã hóa request thành frame, gửi frame qua TCP, nhận byte phản hồi, giải mã và ghép phản hồi với request đang chờ. Netty xử lý vòng đời kết nối và I/O; thư viện RPC xử lý ý nghĩa của thông điệp.

| Thành phần | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Netty transport | I/O bất đồng bộ, `Channel`, `EventLoop`, pipeline, quản lý buffer và sự kiện kết nối | Bind cổng, connect tới máy chủ, đọc và ghi byte |
| Adapter của thư viện | Chuyển API nội bộ thành thao tác Netty và chuyển sự kiện Netty về mô hình nội bộ | `connect`, `writeFrame`, thông báo channel đóng |
| Protocol layer | Framing, encode/decode, phiên bản giao thức, correlation ID và ghép request/response | Đọc length prefix, tìm request đang chờ theo ID |
| Application layer | Chính sách và hành vi mà người dùng thư viện quan sát được | Retry có điều kiện, timeout request, subscription, callback |
| Ứng dụng sử dụng thư viện | Cấu hình và gọi API công khai | Khởi tạo client, gửi request, đóng client |

Không nên để một `ChannelHandler` quyết định nghiệp vụ như có nên retry một giao dịch hay request nào được xem là thành công. Ngược lại, tầng giao thức không nên tự tạo thread cho mỗi lần đọc socket. Những quyết định đó thuộc các lớp khác nhau và cần được nối với nhau qua một hợp đồng API có chủ đích.

Một ranh giới tốt thường có các đặc điểm sau:

- API công khai mô tả thao tác nghiệp vụ hoặc thông điệp, không phơi bày `ChannelHandlerContext`, `ByteBuf` hay `EventLoop` nếu người dùng không cần chúng.
- Adapter là nơi duy nhất biết chi tiết Netty như `Bootstrap`, `ChannelFuture`, `ChannelOption` và thứ tự handler.
- Dữ liệu đi qua ranh giới có định dạng và quy tắc ownership rõ ràng. Bên nhận biết mình được mượn dữ liệu, nhận quyền sở hữu hay phải tạo bản sao.
- Thư viện xác định rõ thread nào gọi callback, ai sở hữu `EventLoopGroup` và ai có trách nhiệm đóng tài nguyên.

## 2. Chọn kiểu tích hợp phù hợp

Không phải thư viện nào cũng cần cùng một mức độ trừu tượng. Có thể chọn một trong các kiểu sau, tùy mục tiêu và phạm vi người dùng.

| Kiểu tích hợp | Khi phù hợp | Đánh đổi |
|---|---|---|
| Dùng Netty trực tiếp trong toàn bộ thư viện | Thư viện nhỏ, nội bộ hoặc bản thân thư viện được thiết kế chuyên biệt quanh Netty | Triển khai đơn giản, ít lớp chuyển đổi; mã giao thức dễ phụ thuộc sâu vào Netty |
| Adapter transport nội bộ | Phần lớn thư viện client/server cần API công khai ổn định | Tách biệt tốt giữa transport và giao thức; cần thiết kế hợp đồng và quản lý ownership cẩn thận |
| SPI cho nhiều transport | Thư viện cần hỗ trợ nhiều môi trường hoặc transport khác nhau | Có thể thay Netty bằng transport khác; tăng độ phức tạp của SPI, kiểm thử và ma trận tương thích |
| Nhận `EventLoopGroup` từ bên ngoài | Ứng dụng nhúng nhiều client/server và muốn dùng chung tài nguyên I/O | Giảm số thread và cho phép ứng dụng quản lý tài nguyên tập trung; hợp đồng lifecycle phải rất rõ |

Với thư viện được phân phối cho nhiều ứng dụng, adapter nội bộ thường là điểm bắt đầu cân bằng. Chỉ nên tạo SPI công khai khi có nhu cầu thực tế về nhiều implementation. Một interface chỉ có một implementation và không có yêu cầu thay thế có thể làm tăng số lớp mà không đem lại lợi ích tương xứng.

### 2.1. Đặt một hợp đồng transport nhỏ

Ví dụ sau minh họa hợp đồng nội bộ cho một thư viện trao đổi frame. Đây là API phác thảo; kiểu dữ liệu và phương thức thực tế cần khớp với mô hình bất đồng bộ của thư viện.

```java
public interface FrameTransport extends AutoCloseable {
    CompletionStage<Connection> connect(Endpoint endpoint);

    @Override
    void close();
}

public interface Connection {
    CompletionStage<Void> send(byte[] frame);

    void onFrame(Consumer<byte[]> receiver);

    CompletionStage<Void> closeAsync();
}
```

`FrameTransport` không công khai lớp Netty. Protocol layer chỉ cần biết rằng nó có thể mở một kết nối, gửi frame và nhận frame. Implementation Netty chuyển các thao tác đó thành `Bootstrap.connect`, `Channel.writeAndFlush` và sự kiện inbound trong pipeline.

Hợp đồng này cần được hoàn thiện theo nhu cầu thực tế: `Endpoint` phải biểu diễn host, port và cấu hình bảo mật; kết quả kết nối phải báo lỗi; callback phải có quy tắc thread; `send` phải quy định dữ liệu được sao chép hay chuyển ownership; `closeAsync` phải có hành vi xác định khi kết nối đã đóng. Nếu thư viện cần stream hoặc nhiều subscription, hãy chọn một mô hình luồng dữ liệu phù hợp thay vì thêm nhiều callback rời rạc.

### 2.2. Giữ chi tiết Netty ở adapter

Adapter thường chịu trách nhiệm:

1. Tạo `Bootstrap` hoặc `ServerBootstrap` với `EventLoopGroup` và channel class phù hợp.
2. Thiết lập `ChannelOption`, timeout, socket option và pipeline.
3. Chuyển byte/frame của thư viện thành thông điệp outbound.
4. Chuyển sự kiện inbound, exception, close và writability thành sự kiện của hợp đồng transport.
5. Theo dõi các channel đang hoạt động và đóng chúng theo lifecycle của thư viện.

Protocol layer không nên gọi `channel.pipeline().addLast(...)` ở nhiều vị trí khác nhau. Khi cấu hình pipeline tập trung trong adapter, thứ tự codec, TLS handler và handler nghiệp vụ dễ kiểm tra hơn.

## 3. Xây dựng pipeline TCP cho thư viện

TCP là luồng byte liên tục. Một lần `read` không tương ứng với một thông điệp: frame có thể đến thành nhiều lần đọc, hoặc nhiều frame có thể xuất hiện trong cùng một lần đọc. Vì vậy, thư viện phải xác định framing trước khi chuyển dữ liệu sang protocol layer.

Ví dụ, giao thức dùng một trường độ dài 4 byte ở đầu frame. Pipeline có decoder để tách frame và encoder để thêm trường độ dài khi gửi:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ChannelFuture;
import io.netty.channel.Channel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.function.Consumer;

final class ApplicationFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final Consumer<byte[]> receiver;

    ApplicationFrameHandler(Consumer<byte[]> receiver) {
        this.receiver = receiver;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        byte[] copy = new byte[frame.readableBytes()];
        frame.readBytes(copy);
        receiver.accept(copy);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Bản rút gọn: implementation thực tế chuyển cause về adapter trước khi đóng.
        ctx.close();
    }
}

final class TcpServerFactory {
    static ChannelFuture bind(
            int port,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            Consumer<byte[]> receiver) {

        ServerBootstrap bootstrap = new ServerBootstrap();
        bootstrap.group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    ChannelPipeline pipeline = channel.pipeline();
                    // Giới hạn tổng frame tối đa khoảng 1 MiB payload + 4 byte header.
                    pipeline.addLast(new LengthFieldBasedFrameDecoder(
                        1_048_580, 0, 4, 0, 4));
                    pipeline.addLast(new LengthFieldPrepender(4));
                    pipeline.addLast(new ApplicationFrameHandler(receiver));
                }
            });

        return bootstrap.bind(port);
    }
}
```

Ở chiều gửi, adapter có thể tạo buffer từ frame của thư viện rồi ghi qua channel:

```java
static ChannelFuture send(Channel channel, byte[] frame) {
    ByteBuf outbound = channel.alloc().buffer(frame.length);
    outbound.writeBytes(frame); // Sao chép byte vào buffer do Netty cấp phát.
    return channel.writeAndFlush(outbound); // Pipeline tiếp nhận ownership của buffer.
}
```

Caller cần theo dõi `ChannelFuture` để biết thao tác ghi thành công hay thất bại. Sau khi gọi `writeAndFlush`, không tiếp tục đọc hoặc release `outbound` như thể adapter vẫn sở hữu nó.

Trong ví dụ, decoder loại bỏ trường độ dài trước khi chuyển frame đến handler. `LengthFieldPrepender` thêm trường độ dài khi ghi outbound. Thứ tự pipeline có ý nghĩa: inbound đi từ đầu pipeline về cuối, còn outbound đi theo chiều ngược lại. Vì vậy, khi gọi `writeAndFlush` từ cuối pipeline, thông điệp sẽ đi qua encoder trước khi đến transport.

`SimpleChannelInboundHandler` tự giải phóng thông điệp inbound sau khi `channelRead0` kết thúc. Ví dụ sao chép dữ liệu sang `byte[]` để callback có thể sử dụng dữ liệu sau thời điểm handler trả về. Cách này dễ hiểu và an toàn về ownership, đổi lại có chi phí cấp phát và sao chép. Với tải lớn, có thể thiết kế API dùng buffer hoặc slice có quản lý vòng đời, nhưng hợp đồng đó phải quy định rõ thời điểm dữ liệu hết hiệu lực và ai gọi `release()`.

Ví dụ bind trả về `ChannelFuture` để caller quyết định cách theo dõi kết quả. Có thể dùng listener để xử lý bất đồng bộ; nếu gọi `sync()` trong chương trình demo, hãy gọi trên thread quản lý ứng dụng, không gọi trên EventLoop đang xử lý I/O.

## 4. Quản lý `ByteBuf` và reference counting qua ranh giới

`ByteBuf` có thể dùng bộ nhớ heap hoặc direct và được Netty quản lý bằng reference counting. Một handler nhận buffer có trách nhiệm hiểu rõ ai đang giữ tham chiếu và khi nào buffer được giải phóng. Lỗi ownership thường biểu hiện thành memory leak, `IllegalReferenceCountException` hoặc dữ liệu bị truy cập sau khi đã release.

Các quy tắc quan trọng:

- Với `SimpleChannelInboundHandler`, mặc định framework release message sau callback. Không giữ tham chiếu đến `ByteBuf` sau callback nếu chưa `retain()` hoặc sao chép dữ liệu.
- Với `ChannelInboundHandlerAdapter`, handler thường phải tự release message mà nó tiêu thụ. Nếu chuyển message cho handler kế tiếp bằng `ctx.fireChannelRead(msg)`, ownership được chuyển tiếp; không release thêm ở handler hiện tại.
- Khi cần giữ buffer sau callback, gọi `retain()` trước khi lưu hoặc chuyển sang tác vụ bất đồng bộ, rồi bảo đảm có đúng một lần `release()` cho mỗi tham chiếu được giữ thêm.
- Khi ghi outbound, `write`/`writeAndFlush` chuyển quyền quản lý message cho pipeline. Không tiếp tục dùng hoặc release buffer như thể vẫn còn quyền sở hữu, trừ khi đã giữ thêm một tham chiếu theo đúng quy tắc.
- Với decoder kế thừa `ByteToMessageDecoder`, framework quản lý buffer tích lũy đầu vào. Khi thêm một message đã tạo vào danh sách `out`, quyền sở hữu message đó được chuyển cho pipeline; không release nó ngay sau khi thêm.

Nếu thư viện muốn API công khai không phụ thuộc Netty, hãy chuyển dữ liệu qua kiểu trung lập như `byte[]` hoặc `ByteBuffer` với quy tắc sao chép rõ ràng. Nếu hiệu năng đòi hỏi đưa `ByteBuf` ra ngoài, cần tài liệu hóa chính xác ownership, lifetime, khả năng truy cập đồng thời và thao tác release. Không nên để người dùng tự đoán.

## 5. Giữ EventLoop không bị chặn

Netty gắn mỗi channel với một `EventLoop`. EventLoop xử lý các sự kiện I/O và handler của những channel được gán cho nó. Mô hình này giảm nhu cầu tạo thread cho từng kết nối, nhưng cũng có nghĩa một handler chậm có thể làm trì hoãn nhiều channel cùng EventLoop.

Trong handler, tránh thực hiện các công việc có thể chờ lâu:

- Truy vấn cơ sở dữ liệu đồng bộ hoặc gọi HTTP blocking.
- Đọc/ghi file đồng bộ với kích thước lớn.
- Chờ `Future.get()`, `CountDownLatch.await()` hoặc gọi `sync()` trên thao tác Netty.
- Tính toán CPU nặng, nén hoặc giải mã tốn thời gian mà không có giới hạn.
- Gọi callback của người dùng mà không có hợp đồng rõ ràng, khi callback có thể chạy blocking.

Nếu một bước xử lý blocking là bắt buộc, chuyển nó sang executor có giới hạn hàng đợi và số thread. Sau khi xử lý xong, gửi kết quả về đúng channel bằng `channel.eventLoop().execute(...)` nếu cần thao tác gắn với channel. Executor không giới hạn có thể biến một nghẽn EventLoop thành nghẽn bộ nhớ do hàng đợi tăng vô hạn.

Callback là một phần của API. Thư viện nên nói rõ callback chạy trên EventLoop hay executor riêng. Nếu callback được gọi trực tiếp từ handler, một ứng dụng vô tình thực hiện tác vụ blocking có thể làm dừng tiến độ I/O. Một lựa chọn an toàn hơn là cho phép cấu hình executor hoặc dispatch callback qua executor mặc định có giới hạn.

Chỉ đánh dấu handler `@Sharable` khi instance thực sự an toàn để dùng chung giữa nhiều pipeline: không có state riêng theo channel, hoặc state được đồng bộ và quản lý đúng cách. Nếu handler lưu request đang chờ, trạng thái xác thực hay bộ đếm riêng của kết nối, hãy tạo instance cho từng channel.

## 6. Quản lý lifecycle và quyền sở hữu EventLoopGroup

`EventLoopGroup` thường tồn tại lâu hơn một channel và có thể phục vụ nhiều kết nối. Thư viện phải xác định ai tạo, ai chia sẻ và ai đóng group.

| Cách quản lý | Hành vi đúng |
|---|---|
| Thư viện tự tạo group | Thư viện giữ quyền sở hữu, đóng channel của mình và gọi `shutdownGracefully()` khi client/server đóng |
| Ứng dụng truyền group vào | Ứng dụng giữ quyền sở hữu; thư viện chỉ đóng channel và tài nguyên do chính nó tạo, không shutdown group dùng chung |
| Nhiều client dùng chung group | Cần phối hợp lifecycle để đóng từng client mà không làm gián đoạn client còn hoạt động |

Trình tự đóng thông thường là ngừng nhận kết nối mới, ngừng nhận công việc mới, đóng hoặc drain các channel đang hoạt động theo chính sách, chờ các thao tác cần hoàn tất trong giới hạn thời gian, rồi mới shutdown group do thư viện sở hữu. Việc chờ hoàn tất phải diễn ra trên thread quản lý, không phải EventLoop.

Đối với thư viện cấp cao, nên cung cấp phương thức đóng bất đồng bộ hoặc một lifecycle API có thể chờ từ bên ngoài. Constructor không nên tự bind/connect rồi block cho đến khi thành công. Nếu đóng thư viện trong khi còn request đang chờ, phải có quy tắc rõ ràng: hoàn tất, hủy hay trả lỗi cho các request đó.

## 7. Chọn TCP, UDP và TLS theo giao thức

Netty hỗ trợ nhiều loại channel, nhưng việc chọn transport phải xuất phát từ đặc tính giao thức và yêu cầu ứng dụng.

| Lựa chọn | Đặc tính | Khi nên dùng |
|---|---|---|
| TCP (`NioSocketChannel`) | Luồng byte tin cậy, có thứ tự; cần framing ở tầng ứng dụng | RPC, client/server thông thường, giao thức cần truyền đủ dữ liệu theo thứ tự |
| UDP (`NioDatagramChannel`) | Datagram giữ ranh giới gói; không bảo đảm giao hàng, thứ tự hoặc loại bỏ trùng lặp | Discovery, telemetry hoặc giao thức thời gian thực tự xử lý mất gói và thứ tự |
| TCP + TLS | Bảo mật luồng TCP qua mã hóa và xác thực peer | Giao tiếp qua mạng không tin cậy hoặc cần bảo vệ danh tính máy chủ |
| Local channel | Giao tiếp channel trong cùng tiến trình, không đi qua socket mạng | Kết nối nội bộ hoặc kiểm thử tích hợp các thành phần Netty |

Với TCP, không được giả định một lần đọc là một frame. Với UDP, mỗi datagram đã có ranh giới riêng nên không dùng length-field framing theo cách của luồng TCP; tuy nhiên vẫn phải giới hạn kích thước payload và thiết kế hành vi khi mất hoặc đảo thứ tự gói. Không nên chọn UDP chỉ vì nó có vẻ nhanh hơn TCP nếu giao thức chưa có cơ chế xử lý mất gói, retry, chống trùng lặp và bảo vệ khỏi datagram quá lớn.

### 7.1. Đưa TLS vào pipeline

Với TCP + TLS, `SslHandler` thường được đặt trước decoder/encoder của giao thức. Inbound dữ liệu đi qua TLS để giải mã rồi mới đến frame decoder; outbound frame được encode trước rồi đi qua TLS để mã hóa trước khi gửi xuống socket.

```java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast(sslContext.newHandler(
    channel.alloc(), remoteHost, remotePort));
pipeline.addLast(new LengthFieldBasedFrameDecoder(
    1_048_580, 0, 4, 0, 4));
pipeline.addLast(new LengthFieldPrepender(4));
pipeline.addLast(protocolHandler);
```

Đây là thứ tự minh họa; cách tạo `SslHandler` và `SslContext` phải phù hợp với vai trò client/server và cấu hình chứng chỉ của ứng dụng. Client cần xác thực chuỗi chứng chỉ và tên máy chủ theo chính sách bảo mật. Không tắt kiểm tra chứng chỉ để khắc phục lỗi môi trường. Nếu giao thức dùng ALPN, cần thống nhất protocol được thương lượng trước khi chuyển dữ liệu ứng dụng. Thư viện cũng phải xử lý handshake thất bại hoặc timeout như một lỗi kết nối có thể quan sát được.

### 7.2. Chọn transport native khi có lý do đo được

NIO là lựa chọn nền tảng rộng và thường phù hợp làm mặc định. Netty còn có transport native theo hệ điều hành, chẳng hạn epoll trên Linux hoặc kqueue trên BSD/macOS, tùy phiên bản và artifact được hỗ trợ. Native transport có thể cải thiện hiệu năng hoặc cung cấp socket option đặc thù, nhưng làm tăng ma trận đóng gói theo hệ điều hành, kiến trúc và môi trường triển khai.

Chỉ nên bật native transport sau khi benchmark trên workload thực tế cho thấy lợi ích. Giữ NIO làm fallback khi thư viện cần chạy ở nhiều môi trường. Các artifact Netty phải dùng cùng phiên bản; nếu thêm classifier native, hãy kiểm tra đúng nền tảng và vẫn có đường fallback khi thư viện native không khả dụng.

## 8. Thiết kế backpressure và giới hạn hàng đợi

Một thư viện có thể nhận dữ liệu từ ứng dụng nhanh hơn tốc độ mạng hoặc tốc độ peer tiêu thụ. Nếu tiếp tục xếp mọi thông điệp vào hàng đợi, bộ nhớ có thể tăng vô hạn dù Netty vẫn hoạt động bình thường.

Ở chiều outbound, theo dõi `channel.isWritable()` và sự kiện `channelWritabilityChanged`. Có thể cấu hình `WriteBufferWaterMark` với ngưỡng thấp/cao để Netty báo trạng thái channel không còn writable khi lượng dữ liệu chờ ghi vượt ngưỡng. Khi channel không writable, thư viện nên tạm dừng phát thêm dữ liệu, giới hạn hàng đợi theo kết nối và tiếp tục khi trạng thái được khôi phục.

Ở chiều inbound, thư viện có thể tắt `AUTO_READ` và chủ động gọi `read()` khi đã sẵn sàng xử lý thêm. Cách đọc thủ công cần có cơ chế resume chắc chắn ở mọi nhánh thành công và lỗi; nếu quên gọi đọc tiếp, channel có thể dừng vĩnh viễn. Dù dùng auto-read hay manual-read, decoder vẫn phải giới hạn frame tối đa và tầng ứng dụng phải giới hạn số message đang chờ xử lý.

Một chính sách backpressure hoàn chỉnh cần trả lời:

- Hàng đợi outbound tối đa bao nhiêu byte hoặc message cho mỗi channel?
- Khi đầy hàng đợi, `send` bị từ chối, chờ, drop theo chính sách hay làm chậm producer?
- Có giới hạn tổng trên toàn client/server để tránh nhiều channel cùng chiếm hết bộ nhớ không?
- Khi peer chậm hoặc channel đóng, các promise đang chờ được hoàn tất bằng kết quả nào?
- Khi callback xử lý inbound chậm, thư viện giảm tốc độ đọc như thế nào?

Không coi `channel.isWritable()` là toàn bộ giải pháp. Đây là tín hiệu về buffer outbound của Netty; hàng đợi do thư viện tự tạo vẫn cần giới hạn và đo lường riêng. Với UDP, không có cơ chế flow control tương đương TCP cho ứng dụng; giao thức phải tự quy định tốc độ gửi, bỏ gói và phản hồi khi quá tải.

## 9. Xử lý lỗi, timeout và reconnect

Adapter nên chuyển các lỗi Netty thành mô hình lỗi nhất quán của thư viện. Ví dụ: lỗi DNS hoặc connect, TLS handshake thất bại, decode lỗi, write thất bại, peer đóng kết nối và timeout là những tình huống khác nhau. Không nên gộp tất cả thành một lỗi chung khiến ứng dụng không thể quyết định cách xử lý.

Timeout kết nối, timeout TLS handshake, idle timeout và timeout request có ý nghĩa khác nhau. Timeout request thường thuộc protocol/application layer vì nó gắn với request ID và phản hồi mong đợi; idle timeout hoặc connect timeout có thể cấu hình ở tầng transport. Khi một channel đóng, thư viện cần hoàn tất các request đang chờ trên channel đó, giải phóng state và phát sự kiện close đúng một lần.

Reconnect là chính sách của thư viện cấp cao. Có thể dùng exponential backoff kèm jitter và giới hạn số lần thử, nhưng chỉ retry thao tác khi biết nó an toàn. Nếu kết nối bị ngắt sau khi request đã được gửi nhưng trước khi nhận phản hồi, client không biết server đã thực hiện request hay chưa. Retry một thao tác không idempotent có thể tạo tác động hai lần. Cần correlation ID, idempotency key hoặc quy tắc retry ở cấp giao thức nếu muốn giải quyết tình huống đó.

## 10. Kiểm thử adapter và giao thức

`EmbeddedChannel` hữu ích để kiểm thử pipeline mà không cần mở socket thật. Có thể đưa byte vào inbound, đọc frame đã decode, ghi message outbound rồi kiểm tra byte được encode. Nó giúp phát hiện lỗi framing, thứ tự handler, xử lý dữ liệu từng phần và ownership trong pipeline.

Ví dụ kiểm tra decoder:

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1_048_580, 0, 4, 0, 4));

ByteBuf wireFrame = Unpooled.buffer();
wireFrame.writeInt(3);
wireFrame.writeBytes(new byte[] { 10, 20, 30 });

channel.writeInbound(wireFrame);
ByteBuf decoded = channel.readInbound();
try {
    assert decoded.readableBytes() == 3;
    assert decoded.readByte() == 10;
} finally {
    ReferenceCountUtil.release(decoded);
    channel.finishAndReleaseAll();
}
```

Test cần giải phóng buffer mà test đã lấy ra khỏi channel. `finishAndReleaseAll()` giúp dọn message còn lại trong `EmbeddedChannel`; nó không thay thế việc release một buffer mà test đã đọc ra và giữ riêng.

Tuy nhiên, `EmbeddedChannel` không mô phỏng đầy đủ kernel socket, phân mảnh TCP, DNS, firewall, mất gói UDP, TLS thực tế hay hành vi mạng dưới tải. Bộ kiểm thử nên có thêm:

- Integration test với socket loopback để xác nhận bind/connect, đóng kết nối và trao đổi dữ liệu thực.
- Test gửi frame bị chia thành nhiều lần ghi và nhiều frame gộp trong một lần ghi.
- Test frame lỗi, frame vượt giới hạn, peer đóng giữa chừng và timeout.
- Test TLS với chứng chỉ hợp lệ, chứng chỉ không tin cậy, sai hostname và handshake timeout.
- Test tải để quan sát giới hạn hàng đợi, writability, backpressure và khả năng shutdown khi còn request.
- Test UDP cho mất gói, datagram lớn và thứ tự gói nếu giao thức dựa vào các hành vi đó.

## 11. Phụ thuộc và khả năng tương thích

Khi thư viện dùng nhiều module Netty, cần khóa chúng về cùng một phiên bản, tốt nhất bằng BOM hoặc cơ chế dependency management tương đương của build system. Trộn `netty-buffer`, `netty-transport`, `netty-codec` và `netty-handler` ở các phiên bản khác nhau có thể gây lỗi runtime khó chẩn đoán.

Chỉ khai báo các module cần thiết cho implementation và tránh để lớp Netty lọt vào API công khai nếu thư viện muốn kiểm soát nâng cấp. Nếu buộc phải công khai kiểu Netty, người dùng sẽ phải quan tâm đến tương thích phiên bản và xung đột dependency của ứng dụng. Việc shading/relocation có thể giảm xung đột trong một số sản phẩm phân phối, nhưng làm phức tạp debug, service loading và tương thích native; chỉ thực hiện khi có lý do cụ thể.

Khi nâng cấp Netty, kiểm tra release note, thay đổi API, hành vi transport, dependency bắc cầu và các bản vá bảo mật. Nếu có native transport, kiểm thử cả đường native và fallback NIO trên các nền tảng được hỗ trợ.

## 12. Quan sát vận hành ở ranh giới transport

Adapter là vị trí phù hợp để thu thập số liệu về kết nối và I/O mà không đưa chi tiết Netty vào API công khai. Những số liệu hữu ích gồm số channel đang hoạt động, connect failure, thời gian handshake, số byte đọc/ghi, kích thước frame, decode error, write failure, số channel không writable, độ dài hàng đợi ứng dụng và số lần reconnect.

Log nên tập trung vào chuyển trạng thái và lỗi có thể hành động. Tránh log toàn bộ payload vì payload có thể chứa dữ liệu nhạy cảm và log theo từng frame có thể làm giảm hiệu năng. Có thể gắn connection ID hoặc correlation ID để nối log transport với request ở protocol layer, nhưng không dùng địa chỉ hoặc token nhạy cảm làm nhãn metric có cardinality cao.

Nếu độ trễ tăng nhưng CPU thấp, hãy kiểm tra callback blocking, hàng đợi executor và EventLoop bị chờ. Nếu bộ nhớ tăng, kiểm tra buffer chưa release, hàng đợi outbound/inbound không giới hạn và message được giữ lại sau callback. Nếu kết nối tăng nhưng không giảm, kiểm tra lifecycle, channel close và reconnect loop.

## 13. Quy trình lựa chọn và tích hợp

Khi đưa Netty xuống dưới một thư viện cấp cao mới, có thể đi theo trình tự sau:

1. Xác định giao thức cần luồng TCP, datagram UDP hay TCP + TLS; ghi rõ framing và giới hạn kích thước message.
2. Xác định API công khai của thư viện và phần nào thuộc transport, protocol, application.
3. Chọn adapter nội bộ hay SPI dựa trên nhu cầu thay transport có thật.
4. Chốt hợp đồng về thread callback, ownership buffer, lỗi, timeout, backpressure và lifecycle.
5. Xây dựng pipeline tập trung trong adapter; kiểm tra chiều inbound/outbound và thứ tự TLS/codec.
6. Quy định ai sở hữu `EventLoopGroup`, cách đóng channel và cách hoàn tất request đang chờ.
7. Kiểm thử pipeline bằng `EmbeddedChannel`, sau đó kiểm thử socket, TLS, UDP và tải bằng integration test phù hợp.
8. Đo hiệu năng trên workload thực tế trước khi chọn native transport hoặc tối ưu zero-copy.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đưa `Channel` và `ByteBuf` vào API công khai mà không có lý do | Người dùng phụ thuộc Netty và phải hiểu ownership nội bộ | Dùng adapter với kiểu dữ liệu trung lập; chỉ mở rộng API khi cần hiệu năng hoặc khả năng tùy biến thực sự |
| Xem một lần đọc TCP là một message | Frame bị cắt hoặc ghép sai | Dùng decoder có trạng thái và giới hạn frame |
| Block trong handler | Nhiều channel cùng EventLoop bị chậm | Offload công việc blocking sang executor có giới hạn |
| Giữ `ByteBuf` sau callback mà không retain | Use-after-release hoặc lỗi reference count | Copy dữ liệu hoặc thiết kế ownership rõ ràng |
| Tạo hàng đợi vô hạn khi channel không writable | Bộ nhớ tăng cho đến khi tiến trình thiếu tài nguyên | Watermark, giới hạn queue và chính sách từ chối/điều tiết producer |
| Shutdown group do ứng dụng truyền vào | Các client khác bị ngắt | Phân biệt rõ group do thư viện sở hữu và group được inject |
| Retry mọi request khi kết nối lỗi | Có thể thực hiện giao dịch không idempotent nhiều lần | Quyết định retry ở protocol/application layer với semantics rõ ràng |
| Chọn native transport trước khi đo | Tăng độ phức tạp đóng gói và vận hành | Bắt đầu với NIO, benchmark rồi mới bật native transport |

## 15. Tiêu chí hoàn thành một tích hợp tốt

Một thư viện dùng Netty làm tầng truyền tải có chất lượng khi người dùng có thể sử dụng API cấp cao mà không phải quản lý chi tiết socket; protocol layer không phụ thuộc vào vòng đời buffer ngoài hợp đồng; handler không chặn EventLoop; hàng đợi có giới hạn; lỗi và timeout được chuyển thành trạng thái dễ hiểu; và lifecycle không đóng nhầm tài nguyên dùng chung.

Khi xem xét một tích hợp, hãy thử trả lời được các câu hỏi: Ai tạo và đóng `EventLoopGroup`? Callback chạy trên thread nào? Frame được tách ở đâu? Ai sở hữu `ByteBuf` sau mỗi bước? Hàng đợi sẽ làm gì khi peer chậm? TLS handshake được xác thực và timeout ra sao? Request đang chờ được xử lý thế nào khi channel đóng? Có test nào xác nhận pipeline lẫn socket thực? Nếu các câu trả lời này nằm trong thiết kế và được kiểm chứng, Netty sẽ là một tầng truyền tải có thể thay thế và vận hành được, thay vì trở thành chi tiết triển khai lan khắp thư viện.
