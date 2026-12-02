# Netty là gì và giải quyết bài toán lập trình mạng nào?

## 1. Bài toán trước khi có Netty

Giả sử bạn đang xây dựng một máy chủ nhận dữ liệu từ hàng chục nghìn thiết bị IoT. Mỗi thiết bị mở kết nối TCP, định kỳ gửi bản tin trạng thái và chờ phản hồi. Phần lớn thời gian kết nối ở trạng thái chờ, nhưng máy chủ vẫn phải nhận dữ liệu kịp thời, phân tích bản tin, xử lý lỗi và giải phóng tài nguyên khi thiết bị ngắt kết nối.

Với cách lập trình **blocking I/O** truyền thống bằng `ServerSocket` và `Socket`, một luồng thực thi có thể bị chặn khi gọi `accept()`, `read()` hoặc `write()`. Mô hình đơn giản là tạo một luồng cho mỗi kết nối. Mô hình này dễ hiểu nhưng khi số kết nối lớn, chi phí bộ nhớ, chuyển ngữ cảnh và quản lý luồng có thể trở thành vấn đề. Có thể giảm chi phí bằng các kỹ thuật khác, nhưng việc tổ chức đọc/ghi và quản lý kết nối vẫn cần được thiết kế cẩn thận.

Java NIO cung cấp `ServerSocketChannel`, `SocketChannel`, `Selector` và `ByteBuffer` để một luồng theo dõi nhiều kênh I/O. Tuy nhiên, ứng dụng phải tự giải quyết nhiều chi tiết:

- Đăng ký kênh với `Selector`, nhận biết sự kiện sẵn sàng đọc/ghi/kết nối và xử lý vòng đời kênh.
- Đọc/ghi từng phần: một lần `read()` chưa chắc đọc được trọn bản tin, một lần `write()` chưa chắc gửi hết dữ liệu.
- Gom hoặc tách bản tin trên luồng byte TCP, quản lý bộ đệm và xử lý dữ liệu không hợp lệ.
- Điều phối tác vụ giữa các luồng, xử lý kết nối chậm, lỗi mạng và đóng tài nguyên an toàn.

**Netty** ra đời để cung cấp hạ tầng xử lý các vấn đề lặp lại ấy, giúp lập trình viên tập trung vào giao thức và nghiệp vụ.

## 2. Netty là gì?

**Netty là một framework mạng bất đồng bộ, hướng sự kiện dành cho Java/JVM**, cung cấp các thành phần để xây dựng client và server hiệu năng cao với các giao thức như TCP hoặc UDP. Netty tổ chức việc chấp nhận kết nối, đọc/ghi dữ liệu, chạy các handler, quản lý bộ đệm và vòng đời kết nối trên một mô hình thống nhất.

Netty **không phải một giao thức truyền thông** và cũng không tự quyết định định dạng bản tin hay nghiệp vụ của ứng dụng. Bạn vẫn cần thiết kế quy tắc trao đổi dữ liệu, xác thực, timeout và giới hạn tài nguyên phù hợp.

Trong phạm vi học phần `RUNTIME_NETWORK_ENGINE_NETTY`, mục tiêu là xây dựng client/server mạng bất đồng bộ; hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel` mà không chặn event loop.

### Netty giải quyết những việc gì?

| Bài toán | Thành phần/cách tiếp cận của Netty | Giá trị đối với ứng dụng |
| --- | --- | --- |
| Theo dõi nhiều kết nối | `EventLoopGroup`, `EventLoop`, các loại `Channel` | Tái sử dụng số lượng luồng I/O có giới hạn để xử lý nhiều kênh |
| Tổ chức xử lý sự kiện mạng | `ChannelPipeline`, `ChannelHandler` | Ghép các bước nhận dữ liệu, giải mã, xử lý và ghi phản hồi |
| Đọc/ghi dữ liệu hiệu quả | `ByteBuf`, `ChannelFuture` | Quản lý vùng nhớ và quan sát kết quả thao tác I/O bất đồng bộ |
| Đóng khung và mã hóa bản tin | Frame decoder, encoder/decoder | Biến dòng byte thành đơn vị bản tin có ý nghĩa và ngược lại |
| Điều tiết khi phía nhận chậm | Trạng thái writable, write buffer watermarks, kiểm soát đọc | Cho ứng dụng tín hiệu để giảm tốc độ sinh dữ liệu hoặc đọc vào |
| Tích hợp bảo mật, giao thức | `SslHandler`, các codec HTTP, WebSocket và thành phần liên quan | Tái sử dụng hạ tầng thay vì tự triển khai từng lớp từ đầu |
| Kiểm thử pipeline | `EmbeddedChannel` | Kiểm tra handler/codec mà không phải mở cổng mạng thật |

**Điểm cần phân biệt:** Netty hỗ trợ xây dựng cơ chế backpressure và quản lý tài nguyên, nhưng không tự động bảo đảm ứng dụng không quá tải. Việc chọn giới hạn hàng đợi, thông điệp, kết nối và chính sách từ chối vẫn thuộc trách nhiệm của hệ thống.

## 3. Mô hình tư duy: sự kiện thay cho việc chờ I/O

Ở mô hình blocking đơn giản, mã thường chờ ở `socket.read()` cho tới khi có dữ liệu. Với Netty, ứng dụng **đăng ký handler** và cung cấp cách xử lý khi có sự kiện: một kết nối mới, dữ liệu đến, một lần ghi hoàn tất, kênh có thể ghi trở lại hoặc kết nối bị đóng.

```mermaid
flowchart LR
    C[Client TCP] --> S[Server Channel<br/>nhận kết nối]
    S --> E[Worker EventLoop<br/>theo dõi Channel]
    E --> P[ChannelPipeline]
    P --> D[Frame decoder]
    D --> H[Handler nghiệp vụ]
    H --> W[Encoder / ghi phản hồi]
    W --> C
```

Sơ đồ này minh họa luồng dữ liệu ở mức khái niệm; các handler được ghép trong pipeline của **mỗi kết nối**. Trên server Netty thông dụng, nhóm **boss** chấp nhận kết nối mới và nhóm **worker** xử lý I/O của các kết nối đã được chấp nhận.

Một số khái niệm cốt lõi:

| Khái niệm | Vai trò | Cần nhớ |
| --- | --- | --- |
| `Channel` | Đại diện cho một kết nối hoặc đầu mút I/O, như TCP socket hay UDP datagram channel | Thao tác đọc/ghi/đóng gắn với channel |
| `EventLoop` | Vòng lặp xử lý sự kiện I/O và các task của những channel được gán cho nó | Một event loop có thể phục vụ nhiều channel; tránh làm việc chặn hoặc nặng CPU tại đây |
| `EventLoopGroup` | Tập hợp các event loop | Server thường có nhóm nhận kết nối và nhóm xử lý kết nối |
| `ChannelPipeline` | Chuỗi các handler gắn với một channel | Sự kiện inbound và outbound đi qua các handler theo chiều truyền phù hợp |
| `ChannelHandlerContext` | Ngữ cảnh của một handler trong pipeline | Cung cấp khả năng chuyển sự kiện và thao tác với channel/pipeline |
| `ByteBuf` | Bộ đệm byte có chỉ số đọc/ghi | Hỗ trợ dữ liệu nhị phân, slice, cấp phát và tái sử dụng vùng nhớ |
| `ChannelFuture` | Đại diện cho kết quả sẽ hoàn tất của một thao tác I/O | Gắn listener để nhận thành công/thất bại thay vì chờ chặn trong handler |

Thông thường, một channel được gán vào **một** event loop trong vòng đời đăng ký của nó. Vì vậy, các sự kiện của channel có cách thực thi tuần tự dễ dự đoán hơn. Điều đó **không** đồng nghĩa toàn bộ ứng dụng chỉ có một luồng, hay tất cả handler đều có thể truy cập trạng thái dùng chung mà không cần phối hợp.

### Inbound và outbound là hai chiều xử lý khác nhau

- **Inbound** là sự kiện đi từ tầng I/O vào ứng dụng: `channelRegistered`, `channelActive`, `channelRead`, `channelInactive`, v.v. Chẳng hạn, decoder đọc byte rồi chuyển đối tượng `String` cho handler nghiệp vụ.
- **Outbound** là thao tác từ ứng dụng ra tầng I/O: `write`, `flush`, `connect`, `close`, v.v. Chẳng hạn, `StringEncoder` biến chuỗi phản hồi thành byte để ghi lên socket.

Pipeline không đơn giản là một danh sách hàm luôn chạy từ đầu đến cuối: inbound và outbound truyền theo **những hướng khác nhau**, và điểm gọi như `ctx.writeAndFlush(...)` so với `channel.writeAndFlush(...)` có thể thay đổi phần pipeline outbound được duyệt. Khi thiết kế codec, cần hiểu vị trí và chiều truyền của từng handler.

## 4. Ví dụ thực hành: TCP echo server bằng Netty

Một server echo đọc mỗi dòng văn bản do client gửi và trả lại chính dòng đó. Đây là bài toán đủ nhỏ để thấy Netty giải quyết việc nhận kết nối, đóng khung thông điệp và gửi phản hồi như thế nào.

Ví dụ dưới đây dùng các lớp thuộc Netty 4.x và các import Java/Netty tương ứng. Dự án cần khai báo dependency Netty thích hợp, chẳng hạn `io.netty:netty-all` cho bài thực hành nhập môn; trong ứng dụng thực tế có thể chọn các module cần dùng và quản lý phiên bản bằng hệ thống build.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

public final class EchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast(new LineBasedFrameDecoder(8192))
                                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                                    .addLast(new SimpleChannelInboundHandler<String>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx, String message) {
                                            ctx.writeAndFlush(message + "\n");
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

            Channel serverChannel = bootstrap.bind(8080).sync().channel();
            System.out.println("Echo server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully();
            workerGroup.shutdownGracefully();
        }
    }
}
```

**Luồng xử lý khi client gửi `hello\n`:**

1. Server chấp nhận kết nối TCP; Netty đăng ký channel của client vào một worker event loop.
2. `LineBasedFrameDecoder(8192)` đợi tới khi có ký tự kết thúc dòng, rồi xuất ra một frame. TCP có thể chuyển `hel` và `lo\n` thành hai lần đọc riêng, nhưng decoder vẫn ghép thành một dòng; nó cũng có thể tách nhiều dòng nhận cùng một lần.
3. `StringDecoder` chuyển frame byte thành `String` UTF-8: `"hello"`.
4. Handler nhận chuỗi qua `channelRead0` và gọi `writeAndFlush("hello\n")`.
5. `StringEncoder` mã hóa chuỗi thành byte. Netty thực hiện thao tác ghi và client nhận lại `hello\n`.

Có thể thử bằng một TCP client có khả năng gửi dòng, ví dụ `nc 127.0.0.1 8080` trên hệ thống đã cài `netcat`, sau đó gõ `hello` và Enter. Đây là **giao thức dòng trên TCP** do ví dụ quy định; gửi HTTP request tới cổng này không biến server thành HTTP server.

Lời gọi `.sync()` trong `main` chờ server bind thành công và chờ đóng server khi kết thúc. Việc chờ ở luồng khởi động này phục vụ vòng đời chương trình. **Không gọi `sync()`, `await()` hoặc các API chặn trong handler chạy trên event loop**: làm vậy có thể gây treo hoặc chậm I/O của nhiều kết nối khác.

### Tại sao cần `LineBasedFrameDecoder`?

**TCP là một dòng byte có thứ tự, không giữ ranh giới thông điệp của ứng dụng.** Nếu bên gửi thực hiện hai lần `write`, bên nhận có thể thấy một hoặc nhiều lần `read`, với kích thước khác hoàn toàn. Không được giả định mỗi `channelRead` tương ứng đúng một bản tin hoàn chỉnh.

Các lựa chọn đóng khung phổ biến gồm: kết thúc bằng dấu phân cách (như `\n`), đặt độ dài ở đầu frame, hoặc dùng giao thức có cấu trúc như HTTP. Decoder phải đặt giới hạn độ dài để tránh thông điệp quá lớn ngốn bộ nhớ; ví dụ dùng ngưỡng 8192 byte cho một dòng.

## 5. Một tình huống thực tế: gateway nhận bản tin thiết bị

Giả sử mỗi cảm biến gửi bản tin nhị phân có cấu trúc `[length][deviceId][payload]`. Ứng dụng cần xác định trọn frame, kiểm tra `deviceId`, giải mã payload, cập nhật trạng thái và gửi ACK. Với Netty, pipeline có thể được tách thành các bước:

```text
TCP socket
  -> LengthFieldBasedFrameDecoder       (cắt frame theo trường độ dài)
  -> MessageDecoder                    (byte -> đối tượng nghiệp vụ)
  -> AuthenticationHandler             (kiểm tra danh tính/quyền)
  -> DeviceMessageHandler              (xử lý nghiệp vụ)
  -> MessageEncoder                    (đối tượng -> byte)
  -> TCP socket
```

Đây là **thiết kế minh họa**: `MessageDecoder`, `AuthenticationHandler`, `DeviceMessageHandler` và `MessageEncoder` là các handler ứng dụng tự viết. Cần cấu hình `LengthFieldBasedFrameDecoder` đúng vị trí trường độ dài, độ dài tối đa và cách bỏ phần header. Nếu giao thức dùng TLS, thêm `SslHandler` với `SslContext` được cấu hình đúng trước khi giải mã các bản tin ứng dụng.

Lợi ích của cách tổ chức này là mỗi thành phần xử lý một trách nhiệm rõ ràng. Có thể thay codec hoặc bổ sung xác thực mà không phải tự viết lại vòng lặp `Selector`.

## 6. Bất đồng bộ mang lại lợi ích gì và đòi hỏi điều gì?

### Lợi ích thường gặp

- **Nhiều kết nối đồng thời:** một số event loop có thể phục vụ lượng lớn socket trong khi nhiều kết nối đang chờ dữ liệu; số kết nối thực tế vẫn phụ thuộc bộ nhớ, CPU, giới hạn hệ điều hành và tải ứng dụng.
- **Tổ chức code theo sự kiện:** handler tách biệt I/O, đóng khung, mã hóa và nghiệp vụ.
- **Khả năng mở rộng:** hỗ trợ TCP, UDP, nhiều transport/codec và tích hợp TLS mà ứng dụng không phải tự quản lý toàn bộ lớp I/O thấp.
- **Kiểm thử dễ hơn:** có thể dùng `EmbeddedChannel` cấp dữ liệu đầu vào và kiểm tra dữ liệu đầu ra của pipeline, không cần mở socket thật cho mọi bài kiểm thử.

### Các trách nhiệm vẫn thuộc về ứng dụng

| Vấn đề | Ví dụ sai | Hướng xử lý |
| --- | --- | --- |
| Chặn event loop | Truy vấn JDBC đồng bộ hoặc `Thread.sleep()` ngay trong `channelRead` | Chuyển tác vụ chặn/nặng CPU sang nhóm thực thi thích hợp; trả kết quả về pipeline khi hoàn tất |
| Quên giải phóng buffer | Giữ `ByteBuf` sau khi xử lý mà không quản lý reference count | Hiểu quyền sở hữu và gọi `release()` khi phải tự giải phóng; dùng handler tự giải phóng khi phù hợp |
| Viết nhanh hơn bên nhận | Tích lũy vô hạn dữ liệu outbound cho client chậm | Theo dõi `channel.isWritable()`, giới hạn queue, dùng watermarks và điều tiết phía sản xuất |
| Giả định TCP có sẵn bản tin | Parse ngay từng lượt `channelRead` như một message độc lập | Dùng framing decoder và kiểm tra kích thước frame |
| Bỏ qua lỗi/timeout | Giữ socket hỏng hoặc im lặng vô hạn | Xử lý `exceptionCaught`, chính sách idle/timeout và đóng kênh rõ ràng |

**Đặc biệt về `ByteBuf`:** bộ đệm trong Netty có thể được tái sử dụng và có cơ chế **reference counting**. Ví dụ `SimpleChannelInboundHandler<ByteBuf>` thường tự release message sau khi `channelRead0` kết thúc; nếu muốn sử dụng bất đồng bộ sau đó, phải bảo đảm message còn sống bằng cách sao chép dữ liệu hoặc `retain()` và `release()` cân bằng. Trong ví dụ echo, `StringDecoder` đã chuyển inbound `ByteBuf` thành `String`, nên handler nghiệp vụ không cần tự release chuỗi.

Thao tác `channel.writeAndFlush(...)` trả về `ChannelFuture`, **không bảo đảm dữ liệu đã đến client ngay lúc hàm trả về**. Khi cần biết ghi thành công hay thất bại, đăng ký listener; khi cần giới hạn dữ liệu đang chờ ghi, kiểm soát trạng thái writable và tốc độ sản xuất.

### Netty có tự động làm chương trình nhanh hơn không?

Không. Netty giảm công sức và lỗi thường gặp ở tầng lập trình I/O, nhưng thông lượng và độ trễ vẫn bị chi phối bởi thiết kế giao thức, kích thước bản tin, công việc trong handler, cấp phát bộ nhớ, lưu trữ, mạng và tài nguyên máy chủ. Đặt xử lý CPU nặng hoặc I/O blocking vào event loop có thể làm hệ thống **chậm hơn** dù đang dùng Netty.

## 7. Khi nào nên chọn Netty?

**Phù hợp** khi bạn cần kiểm soát trực tiếp giao thức và vòng đời kết nối, chẳng hạn:

- Xây dựng TCP server cho game realtime, chat, gateway IoT, dịch vụ định tuyến bản tin hoặc RPC tùy biến.
- Xây dựng client duy trì nhiều kết nối, kết nối lâu dài hoặc luồng dữ liệu hai chiều.
- Triển khai codec nhị phân, tùy chỉnh timeout, kiểm soát bộ đệm, backpressure hoặc bổ sung TLS ở tầng truyền thông.
- Tạo nền tảng thư viện/framework mạng; nhiều hệ sinh thái server và client JVM cũng dùng Netty bên dưới.

**Có thể chưa cần dùng trực tiếp** khi yêu cầu chỉ là REST API thông thường và một framework web đã đáp ứng được định tuyến, HTTP, validation, quan sát hệ thống và triển khai. Khi đó, dùng framework ở tầng cao giúp giảm code cần bảo trì; nếu framework chạy trên Netty, bạn vẫn hưởng lợi từ hạ tầng Netty ở bên dưới.

Việc lựa chọn cũng phụ thuộc chuyên môn đội ngũ. Viết handler, codec và quản lý bộ nhớ mức thấp cho phép tối ưu sâu, đồng thời tăng trách nhiệm về an toàn tài nguyên và vận hành.

## 8. Tự kiểm tra hiểu biết

1. Vì sao thiết kế “một thread cho mỗi socket” có thể tốn tài nguyên khi có rất nhiều kết nối ít hoạt động? Mô hình `EventLoop` khác ở điểm nào?
2. Một client gửi hai bản tin TCP nhưng server chỉ thấy một lần đọc. Đây có phải lỗi Netty không? Thành phần nào giải quyết việc xác định ranh giới bản tin?
3. Nếu một handler gọi API cơ sở dữ liệu đồng bộ trong 500 ms, điều gì có thể xảy ra với những channel khác trên cùng event loop?
4. Khi `writeAndFlush()` trả về, có thể khẳng định client đã nhận bản tin chưa? Cần theo dõi tín hiệu nào khi client đọc chậm?
5. Vì sao lưu một `ByteBuf` vào queue để xử lý sau có thể gây lỗi nếu không làm rõ quyền sở hữu và reference count?

**Gợi ý thực hành:** chạy echo server, gửi hai dòng liên tục, thử gửi một dòng thành nhiều đoạn TCP; quan sát decoder vẫn phát ra đúng từng dòng. Tiếp đó thay `LineBasedFrameDecoder` bằng decoder độ dài và thử gửi frame không hợp lệ. Với handler xử lý frame, dùng `EmbeddedChannel` để xác nhận cả trường hợp dữ liệu bị chia nhỏ lẫn vượt giới hạn.

## 9. Ghi nhớ

Netty là **framework mạng bất đồng bộ, hướng sự kiện** giúp xây dựng client/server JVM mà không phải trực tiếp quản lý mọi chi tiết của Java NIO. `Channel` đại diện đầu mút I/O; `EventLoop` điều phối sự kiện; `ChannelPipeline` chứa handler; codec biến byte thành bản tin và ngược lại. Netty giúp giải quyết bài toán nhiều kết nối, cấu trúc xử lý sự kiện, framing và thao tác I/O bất đồng bộ. Để vận hành ổn định, lập trình viên vẫn phải quản lý `ByteBuf`, tránh chặn event loop, giới hạn tài nguyên, thực hiện backpressure, cấu hình TLS và kiểm thử các tình huống lỗi.
