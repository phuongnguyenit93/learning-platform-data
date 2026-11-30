# UDP và ranh giới datagram

## 1. Vì sao cần hiểu ranh giới datagram?

Một thiết bị IoT gửi lần lượt hai thông điệp **TEMP=25** và **HUM=80**. Nếu sử dụng TCP, phía nhận chỉ nhìn thấy **một luồng byte liên tục**: hai lần gửi có thể được đọc cùng lúc, hoặc một thông điệp bị chia ra nhiều lần đọc. Ứng dụng TCP vì thế phải tự nhận biết đâu là điểm kết thúc một thông điệp.

Với **UDP (User Datagram Protocol)**, mỗi lần gửi một datagram tạo ra **một đơn vị thông điệp độc lập** ở tầng vận chuyển. Nếu datagram đến được phía nhận và bộ đệm đủ chứa, ứng dụng nhận **một datagram với đúng payload của lần gửi đó**. Hai datagram không bị ghép thành một message chỉ vì chúng đến sát nhau; một datagram cũng không được UDP chủ ý chia thành hai message ở API phía nhận.

Tuy nhiên, ranh giới được bảo toàn **không đồng nghĩa với dữ liệu được bảo đảm chuyển đến**. Datagram có thể mất, đến sai thứ tự, bị lặp hoặc bị loại bỏ khi kích thước quá lớn. Đây là đặc điểm then chốt khi xây dựng client/server mạng bất đồng bộ với **Netty**, cụ thể là làm việc với **DatagramPacket**, **Channel**, **EventLoop**, handler và **ByteBuf**.

> **Ý chính:** UDP bảo toàn ranh giới của **những datagram thực sự được nhận đầy đủ**; UDP không bảo đảm có bao nhiêu datagram sẽ đến, đến lúc nào hoặc theo thứ tự nào.

### Mục tiêu học tập

Sau bài học thuộc chương **Nền tảng mạng** trong module **RUNTIME_NETWORK_ENGINE_NETTY**, người học có thể:

1. Phân biệt byte stream của TCP với message boundary của UDP và mô tả ý nghĩa của một lần send/receive.
2. Giải thích quan hệ giữa **datagram, IP packet, MTU, fragmentation, receive buffer** và khả năng mất dữ liệu.
3. Xử lý **DatagramPacket** bằng Netty, hiểu địa chỉ gửi/nhận và quyền sở hữu **ByteBuf**.
4. Viết và kiểm thử UDP echo server đơn giản với **NioDatagramChannel** và **EmbeddedChannel**.
5. Nhận biết những yêu cầu phải bổ sung ở tầng ứng dụng: timeout, idempotency, giới hạn payload, rate limiting, backpressure và bảo mật.

## 2. UDP cung cấp những gì?

UDP là giao thức tầng vận chuyển chạy trên IP. Phần header UDP thông thường dài **8 byte**, gồm:

~~~text
  0                  15 16                 31
  +--------------------+--------------------+
  | Source Port        | Destination Port   |
  +--------------------+--------------------+
  | Length             | Checksum           |
  +--------------------+--------------------+
  |                                          |
  |       Payload (dữ liệu ứng dụng)         |
  |                                          |
  +------------------------------------------+
~~~

- **Source port**: cổng gửi, giúp phía nhận biết endpoint để phản hồi (có ngoại lệ đặc thù của giao thức/triển khai).
- **Destination port**: cổng đích được hệ điều hành dùng để phân phối datagram tới socket phù hợp.
- **Length**: chiều dài UDP header và payload trong định dạng UDP thông thường.
- **Checksum**: kiểm tra tính toàn vẹn trên vùng dữ liệu được quy định; **không** phải xác thực danh tính hay chống sửa đổi có chủ đích.

UDP **không cần thiết lập kết nối kiểu TCP handshake** trước khi gửi. Một socket UDP vẫn có thể được gọi là **connected UDP socket** trong API hệ điều hành: thao tác **connect** ở đây thường đặt peer mặc định và lọc địa chỉ nhận, **không tạo ra phiên kết nối đáng tin cậy như TCP**.

UDP vốn không cung cấp cơ chế cho:

- Bảo đảm gửi thành công, tự truyền lại hay xác nhận từ ứng dụng phía nhận.
- Bảo đảm thứ tự giữa các datagram hoặc loại bỏ bản sao trùng.
- Điều khiển tắc nghẽn và luồng dữ liệu ở mức TCP; ứng dụng phải kiểm soát tốc độ khi cần.
- Bảo mật nội dung, xác thực người gửi hay chống phát lại.

Các đặc tính này có thể được xây dựng ở lớp giao thức ứng dụng hoặc dùng một giao thức trên UDP đã cung cấp chúng. Ví dụ, **QUIC** chạy trên UDP nhưng bổ sung kết nối logic, mã hóa và các cơ chế tin cậy phù hợp với giao thức của nó. Vì vậy không nên suy diễn rằng mọi giao thức chạy trên UDP đều thiếu truyền tin đáng tin cậy.

## 3. Ranh giới thông điệp: UDP khác TCP ở đâu?

Giả sử phía gửi thực hiện hai thao tác:

~~~text
send("ABC")
send("DEFG")
~~~

### Với TCP

TCP bảo toàn **thứ tự byte** trong một kết nối, không bảo toàn vị trí mà ứng dụng đã gọi **send**. Bên nhận có thể đọc thành:

~~~text
"ABCDEFG"
hoặc "A" + "BCDE" + "FG"
hoặc nhiều cách chia khác.
~~~

Ứng dụng TCP cần quy ước đóng khung (framing), ví dụ **4 byte chiều dài + payload**, ký tự phân cách hoặc định dạng giao thức có sẵn. Một lần gọi **read** không phải là một message.

### Với UDP

Mỗi thao tác gửi datagram thông thường tương ứng một message đơn lẻ. Nếu hai datagram cùng đến và bộ đệm đủ lớn, bên nhận thực hiện hai lần đọc ở mức datagram:

~~~text
Datagram 1: "ABC"
Datagram 2: "DEFG"
~~~

Nhưng các kết quả hợp lệ khác vẫn có thể là chỉ nhận **DEFG**, chỉ nhận **ABC**, nhận **DEFG** trước **ABC** hoặc không nhận được gì. Mạng cũng có thể tạo bản sao ở một số tình huống. Một API receive thường trả về **một datagram cho mỗi lần nhận**, kể cả khi datagram có payload dài 0 byte.

| Thuộc tính | TCP | UDP |
| --- | --- | --- |
| Đơn vị dữ liệu ứng dụng nhìn thấy | Luồng byte | Datagram (message) |
| Có bảo toàn ranh giới mỗi lần gửi? | Không | Có, với datagram được nhận đầy đủ |
| Có bảo đảm thứ tự? | Có, trên cùng kết nối TCP | Không |
| Tự truyền lại khi mất gói? | Có trong giới hạn hoạt động của TCP | Không |
| Tích hợp flow/congestion control | Có | Không theo kiểu TCP |
| Phía nhận biết peer bằng gì? | Kết nối và endpoint | Địa chỉ IP + cổng nguồn của từng datagram |
| Tình huống thường gặp | HTTP truyền thống, database, stream | DNS, telemetry, game realtime, discovery, một số giao thức multimedia |

**Không có “TCP sticky packet” do TCP làm sai**: việc dữ liệu được gộp/chia qua các lần đọc là hệ quả bình thường của byte stream. Tương tự, **UDP không cần length-field framing chỉ để phân biệt hai datagram độc lập**, nhưng payload của từng datagram vẫn có thể cần định dạng, phiên bản, checksum ứng dụng, message ID hoặc bộ giải mã cho nhiều record nằm trong cùng một datagram.

## 4. Từ lời gọi send đến một DatagramPacket

~~~mermaid
flowchart TD
    A["Ứng dụng gửi một payload"] --> B["UDP bổ sung header và cổng đích"]
    B --> C["IP đóng gói; có thể phân mảnh trên đường đi"]
    C --> D{"Mọi điều kiện nhận đều thỏa?"}
    D -->|Không| E["Datagram bị mất / loại bỏ"]
    D -->|Có| F["IP tái lắp ráp nếu cần"]
    F --> G["Socket UDP nhận một datagram"]
    G --> H["Netty: DatagramPacket(sender, recipient, content)"]
~~~

Diễn giải ba tình huống thường bị lẫn:

1. **Hai datagram đến liên tiếp:** tầng UDP giữ hai ranh giới riêng. Handler Netty sẽ nhận từng **DatagramPacket**, chứ không tự ghép hai payload thành một.
2. **Một datagram lớn bị phân mảnh ở IP:** các mảnh IP **không phải nhiều UDP message**. Tầng IP phía nhận cần tái lắp ráp trước khi chuyển một datagram hoàn chỉnh cho UDP. Nếu thiếu mảnh cần thiết, datagram có thể bị loại bỏ.
3. **Bộ đệm nhận không đủ lớn:** ứng dụng có thể nhận dữ liệu bị cắt ngắn hoặc datagram bị loại bỏ, tùy API, hệ điều hành và transport. Không thể coi phần còn lại là một datagram đến ở lần receive tiếp theo.

Điểm cuối cùng đặc biệt nguy hiểm: nếu **HELLO-WORLD** bị cắt thành **HELLO** khi nhận, ứng dụng không thể “đọc tiếp” phần **-WORLD** như đối với TCP stream. Phải phát hiện/tránh cắt ngắn bằng kích thước payload, bộ đệm và quy tắc giao thức thích hợp.

## 5. Kích thước datagram, MTU và phân mảnh IP

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói IP được truyền trên một liên kết mà không cần phân mảnh ở liên kết đó. Trong Ethernet thông dụng, MTU thường là **1500 byte**, nhưng đường đi thực có thể nhỏ hơn vì VPN, tunnel, encapsulation hoặc thiết bị trung gian.

Với IPv4 không có option, nếu MTU bằng 1500, ngân sách UDP payload lý thuyết là:

~~~text
1500 byte (IP packet)
 - 20 byte IPv4 header
 -  8 byte UDP header
----------------------
= 1472 byte UDP payload
~~~

Với IPv6 và header cơ bản 40 byte, cùng MTU 1500, ngân sách lý thuyết là **1452 byte**. Những con số này **không phải giới hạn luôn an toàn của Internet**: đường đi, extension header, tunnel và chính sách fragmentation làm thay đổi kết quả.

Một datagram UDP thông thường trên IPv4 có giới hạn payload lý thuyết **65.507 byte** (65.535 - 20 - 8, không tính IPv4 options). Điều đó **không có nghĩa nên gửi payload gần 64 KiB**. IP fragmentation tăng rủi ro mất toàn bộ datagram khi một mảnh bị mất, và nhiều mạng/hộp trung gian xử lý mảnh lớn không tốt. Với IPv6, router trung gian không thực hiện fragmentation như IPv4; việc xử lý kích thước và Path MTU có những quy tắc riêng.

Trong ví dụ bài này, ta dùng **giới hạn ứng dụng 1.200 byte cho payload** để giảm rủi ro phân mảnh ở nhiều đường truyền phổ biến. Đây là **một lựa chọn minh họa**, không phải lời bảo đảm datagram 1.200 byte sẽ luôn được chuyển thành công trên mọi đường đi. Khi cần gửi kích thước lớn, nghiên cứu **Path MTU Discovery / Datagram PLPMTUD**, hoặc tự chia thông điệp ở tầng ứng dụng với định danh, số phần, timeout, giới hạn bộ nhớ và tái lắp ráp an toàn.

### Phân biệt hai loại bộ đệm

| Thành phần | Vai trò | Hiểu nhầm cần tránh |
| --- | --- | --- |
| **SO_RCVBUF** của socket | Không gian hàng đợi nhận do hệ điều hành quản lý | Tăng SO_RCVBUF không bảo đảm một datagram tùy ý lớn sẽ không bị cắt |
| **ByteBuf dùng cho một lần receive** | Không gian Netty/transport dùng để chứa payload được đọc | Bộ đệm quá nhỏ có thể khiến nội dung datagram bị cắt/loại bỏ tùy transport |
| **Hàng đợi xử lý của ứng dụng** | Giữ datagram chờ xử lý sau khi đọc | Không có giới hạn sẽ gây tăng memory khi xử lý chậm |
| **Application payload limit** | Giới hạn giao thức chủ động chấp nhận | Không đồng nhất với MTU hoặc giới hạn packet của OS |

Thiết kế thực tế cần thống nhất giới hạn payload giữa client/server, lựa chọn receive allocator phù hợp và kiểm thử trên transport đang dùng. Nếu giao thức phụ thuộc vào việc phát hiện truncation, hãy xác minh hành vi cụ thể của JDK/Netty, hệ điều hành và native transport; không mặc định mọi nền tảng đều báo lỗi rõ ràng.

## 6. Netty biểu diễn UDP bằng Channel và DatagramPacket

Trong Netty 4.1.x, một UDP server thông dụng dùng:

- **Bootstrap**: tạo/cấu hình Channel UDP.
- **NioDatagramChannel**: Channel dựa trên Java NIO cho UDP; các transport native có kiểu Channel tương ứng nếu nền tảng hỗ trợ.
- **NioEventLoopGroup**: cung cấp EventLoop để nhận sự kiện socket và thực thi handler.
- **ChannelPipeline**: ghép các handler để kiểm tra, giải mã và xử lý mỗi datagram.
- **io.netty.channel.socket.DatagramPacket**: thông điệp chứa **ByteBuf content()**, địa chỉ **sender()** và **recipient()**.

Một **DatagramChannel** có thể phục vụ nhiều thiết bị từ những địa chỉ khác nhau. Mỗi **DatagramPacket** có địa chỉ nguồn riêng, nên **không được mặc nhiên hiểu một Channel tương ứng với một client** như các TCP socket Channel được chấp nhận từ server.

~~~text
Thiết bị A: 10.0.0.2:51001 ---- datagram A --->|
                                              | UDP socket :9000
Thiết bị B: 10.0.0.3:51002 ---- datagram B --->|     |
                                                    v
                                             NioDatagramChannel
                                                    |
                                                 EventLoop
                                                    |
                                           ChannelPipeline
                                                    |
                                           Datagram handler
~~~

**ChannelRead** ở Netty nhận một object đã được transport đưa vào pipeline. Đối với UDP, object thường là **DatagramPacket**. Đối với TCP, thường là **ByteBuf** đại diện cho một đoạn byte stream; cần decoder nếu muốn tách thông điệp cấp ứng dụng.

### Quyền sở hữu ByteBuf trong DatagramPacket

**DatagramPacket** của Netty là một dạng **ByteBufHolder**: nó giữ nội dung trong **ByteBuf** và có các thao tác reference counting liên quan đến buffer. **SimpleChannelInboundHandler<DatagramPacket>** mặc định **tự release inbound packet** sau khi **channelRead0** trả về.

Vì vậy:

- Nếu chỉ đọc payload rồi trả về, handler không cần release thủ công khi vẫn dùng cơ chế auto-release mặc định.
- Nếu chuyển nội dung sang một write bất đồng bộ, phải **retain** hoặc tạo **retainedDuplicate/copy** phù hợp trước khi inbound packet bị release.
- Nếu chủ động giữ packet lâu hơn callback, phải xác định rõ ai sẽ release và trong nhánh lỗi nào.
- Không gọi **release** hai lần, không giữ tham chiếu ByteBuf đã có **refCnt = 0**.

**retainedDuplicate()** tạo một view có chỉ số đọc/ghi độc lập và tăng reference count của phần bộ nhớ chia sẻ. Nó không copy payload; payload mới phải được đối xử như dữ liệu chia sẻ và tránh sửa đổi không kiểm soát.

## 7. Ví dụ hoàn chỉnh: UDP echo server bằng Netty

Server nhận **một datagram**, kiểm tra kích thước, rồi gửi **một datagram phản hồi** chứa đúng payload tới địa chỉ nguồn. Để chạy ví dụ, thêm dependency Netty 4.1.x phù hợp cho ứng dụng (có thể dùng **io.netty:netty-all** trong bài học nhỏ); dùng Java với phiên bản tương thích do dự án quản lý.

**UdpEchoServer.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import java.net.InetSocketAddress;

public final class UdpEchoServer {
    // Giới hạn do giao thức ví dụ tự chọn, không phải UDP MTU.
    static final int MAX_APP_PAYLOAD = 1200;

    static final class EchoHandler
            extends SimpleChannelInboundHandler<DatagramPacket> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            ByteBuf received = packet.content();

            if (received.readableBytes() > MAX_APP_PAYLOAD) {
                // Bỏ datagram quá giới hạn. Handler tự release packet.
                return;
            }

            // Tăng reference count trước khi handler tự release inbound.
            // View mới có chỉ số reader/writer riêng, không copy dữ liệu.
            ByteBuf replyPayload = received.retainedDuplicate();
            DatagramPacket reply =
                new DatagramPacket(replyPayload, packet.sender());

            ctx.writeAndFlush(reply).addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println("UDP send failed: " + future.cause());
                }
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            // Chính sách đóng Channel khi có lỗi cần tùy hoàn cảnh.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new EchoHandler());

            // Chỉ lắng nghe trên máy này trong bài thực hành.
            ChannelFuture bound =
                bootstrap.bind(new InetSocketAddress("127.0.0.1", 9000)).sync();
            Channel serverChannel = bound.channel();
            System.out.println("UDP echo đang nghe 127.0.0.1:9000");

            // Chờ trên main thread; không block EventLoop trong handler.
            serverChannel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Các điểm đáng chú ý:**

1. Server dùng **Bootstrap** và **NioDatagramChannel**, khác với **ServerBootstrap + NioServerSocketChannel** dành cho TCP listen/accept.
2. **Không có bước accept kết nối** hay tạo SocketChannel riêng cho từng client UDP; một DatagramChannel đọc datagram từ nhiều sender.
3. Từ **packet.sender()**, server lấy được địa chỉ/cổng đích cho phản hồi. Khi tạo outbound DatagramPacket, constructor nhận **recipient**, chính là sender của request.
4. **retainedDuplicate()** cho phép phản hồi tồn tại sau khi **SimpleChannelInboundHandler** release inbound packet. Netty tiếp nhận quyền quản lý outbound packet sau thao tác ghi; không release replyPayload ngay sau **writeAndFlush**.
5. Handler kiểm tra **readableBytes()**, không coi toàn bộ capacity của ByteBuf là payload hợp lệ.
6. Ghi UDP cũng bất đồng bộ và có thể thất bại. **ChannelFutureListener** cho biết kết quả write ở mức transport, không chứng minh bên nhận đã nhận hoặc xử lý gói.

### Client nhỏ dùng Java DatagramSocket để thử nghiệm

Client này dùng API Java chuẩn để chứng minh server Netty tương tác được với một UDP client khác. Chạy server trước, rồi chạy client trên cùng máy.

**UdpEchoClient.java**

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

public final class UdpEchoClient {
    public static void main(String[] args) throws Exception {
        InetAddress server = InetAddress.getByName("127.0.0.1");
        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setSoTimeout(2000);

            for (String message : new String[] {"ABC", "DEFG"}) {
                byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
                DatagramPacket request =
                    new DatagramPacket(bytes, bytes.length, server, 9000);
                socket.send(request);

                byte[] buffer = new byte[2048];
                DatagramPacket response =
                    new DatagramPacket(buffer, buffer.length);
                socket.receive(response);

                String echoed = new String(
                    response.getData(),
                    response.getOffset(),
                    response.getLength(),
                    StandardCharsets.UTF_8);
                System.out.println("Nhận datagram " +
                    response.getLength() + " byte: " + echoed);
            }
        }
    }
}
~~~

Khi không mất gói, kết quả điển hình:

~~~text
Nhận datagram 3 byte: ABC
Nhận datagram 4 byte: DEFG
~~~

Mỗi lần **receive** trả về một datagram đã tới, không phải một phần của chuỗi byte đang chờ ghép thêm. **getLength()** là số byte thực sự nhận, không phải độ lớn của mảng **buffer**. Ví dụ gửi tuần tự rồi mới đợi từng phản hồi để dễ quan sát; chương trình thực tế cần **message ID**, đối chiếu phản hồi và chính sách timeout vì datagram có thể mất, đảo thứ tự hoặc đến trễ.

**Lưu ý:** Một UDP **DatagramSocket.receive()** với **SoTimeout** sẽ chờ tối đa 2 giây rồi ném **SocketTimeoutException** nếu không nhận được dữ liệu; đó là hành vi blocking của client mẫu, không phải một thao tác nên thực hiện bên trong Netty EventLoop.

## 8. Kiểm thử từng datagram với EmbeddedChannel

**EmbeddedChannel** cho phép đẩy DatagramPacket vào handler và kiểm tra packet phản hồi mà không mở cổng UDP thật. Ví dụ JUnit 5 dưới đây đặt test cạnh **UdpEchoServer** trong cùng package, để truy cập nested handler package-private.

**UdpEchoServerTest.java**

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import org.junit.jupiter.api.Test;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class UdpEchoServerTest {
    @Test
    void echoKeepsDatagramBoundariesAndSenderAddress() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new UdpEchoServer.EchoHandler());
        InetSocketAddress local =
            new InetSocketAddress("127.0.0.1", 9000);
        InetSocketAddress firstSender =
            new InetSocketAddress("127.0.0.1", 50101);
        InetSocketAddress secondSender =
            new InetSocketAddress("127.0.0.1", 50102);

        DatagramPacket first = new DatagramPacket(
            Unpooled.copiedBuffer("ABC", StandardCharsets.UTF_8),
            local, firstSender);
        DatagramPacket second = new DatagramPacket(
            Unpooled.copiedBuffer("DEFG", StandardCharsets.UTF_8),
            local, secondSender);

        DatagramPacket reply1 = null;
        DatagramPacket reply2 = null;
        try {
            channel.writeInbound(first);
            channel.writeInbound(second);
            reply1 = channel.readOutbound();
            reply2 = channel.readOutbound();

            assertNotNull(reply1);
            assertNotNull(reply2);
            assertEquals(firstSender, reply1.recipient());
            assertEquals(secondSender, reply2.recipient());
            assertEquals("ABC",
                reply1.content().toString(StandardCharsets.UTF_8));
            assertEquals("DEFG",
                reply2.content().toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (reply1 != null) {
                reply1.release();
            }
            if (reply2 != null) {
                reply2.release();
            }
            channel.finishAndReleaseAll();
        }

        // Inbound auto-release và outbound release đã cân bằng retain.
        assertEquals(0, first.refCnt());
        assertEquals(0, second.refCnt());
    }

    @Test
    void oversizedDatagramIsDropped() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new UdpEchoServer.EchoHandler());
        DatagramPacket oversized = new DatagramPacket(
            Unpooled.wrappedBuffer(
                new byte[UdpEchoServer.MAX_APP_PAYLOAD + 1]),
            new InetSocketAddress("127.0.0.1", 9000),
            new InetSocketAddress("127.0.0.1", 50101));
        try {
            channel.writeInbound(oversized);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, oversized.refCnt());
    }
}
~~~

Kiểm thử này xác nhận mỗi inbound datagram dẫn đến **một outbound datagram riêng**, giữ đúng payload và người gửi, đồng thời không để lại tham chiếu ByteBuf khi dọn dẹp. Nó **không mô phỏng được việc mạng làm mất hoặc đảo thứ tự gói**, MTU trên tuyến đường hay các sự kiện của socket thật. Những phần đó cần kiểm thử tích hợp và có thể dùng công cụ tạo mất gói/độ trễ trong môi trường thử nghiệm.

## 9. Thiết kế giao thức ứng dụng trên UDP

Datagram boundary chỉ cho ta **khung bên ngoài**. Ứng dụng cần quyết định payload chứa cấu trúc nào và phản ứng ra sao khi dữ liệu không đến.

Ví dụ giao thức telemetry nhỏ:

~~~text
+----------+----------------+---------------+------------------+
| version  | messageId      | timestamp     | encoded payload  |
| 1 byte   | 4 byte         | 8 byte        | tối đa N byte    |
+----------+----------------+---------------+------------------+
  Một UDP datagram = một telemetry message
~~~

Với cấu trúc trên, client có thể gắn **messageId** để server phát hiện gói trùng hoặc bên gửi ghép phản hồi đúng yêu cầu. **Timestamp** chỉ có ý nghĩa khi quy ước đơn vị/thời gian và mức tin cậy; không tự bảo vệ khỏi replay. Cả hai phía cần thống nhất **network byte order**, phiên bản, độ dài và cách xử lý các trường không hợp lệ.

### Độ tin cậy: chỉ thêm đúng phần cần thiết

| Nhu cầu | Kỹ thuật ứng dụng có thể dùng | Chi phí/rủi ro |
| --- | --- | --- |
| Chỉ cần giá trị mới nhất của cảm biến | Bỏ bản tin quá cũ; cập nhật theo sequence number | Không cần retransmit mọi bản tin |
| Cần xác nhận một lệnh điều khiển | Request ID, ACK, timeout, retry có giới hạn | Cần xử lý lệnh trùng/idempotency |
| Cần xử lý đúng thứ tự | Sequence number và chính sách reorder/buffer | Tăng latency/bộ nhớ, dễ nghẽn nếu chờ vô hạn |
| Cần payload lớn hơn giới hạn datagram | Chia nhỏ ở tầng ứng dụng và tái lắp ráp có timeout | Mất một phần có thể khiến cả message vô dụng |
| Cần truyền tải tin cậy phức tạp | Cân nhắc TCP hoặc giao thức như QUIC | Tránh tự phát minh transport phức tạp |

**Đặc biệt với retry:** Client gửi lệnh “trừ 100.000 đồng”, không nhận ACK rồi gửi lại; server có thể đã thực hiện lần đầu. Nếu không xử lý idempotency theo request ID, lần retry có thể gây tác dụng phụ lần thứ hai. Vấn đề thuộc **ngữ nghĩa giao dịch ứng dụng**, không thể giải quyết chỉ bằng datagram boundary.

### Rate limiting, backpressure và tránh chặn EventLoop

UDP không có flow control kiểu TCP; client có thể tiếp tục gửi nhanh ngay cả khi server đang quá tải. Nếu kernel queue đầy, datagram có thể bị drop **trước khi tới handler**. Với Netty:

- Giữ **channelRead0** ngắn: validate nhanh, parse có giới hạn, cập nhật trạng thái hoặc chuyển việc tốn thời gian sang executor có giới hạn.
- Không gọi database đồng bộ, HTTP blocking hoặc sleep dài trên **EventLoop**; một EventLoop có thể phục vụ nhiều sự kiện của Channel.
- Đặt giới hạn **payload**, số công việc đang xử lý, tốc độ theo peer và tổng lưu lượng; quy định chính sách **drop** rõ ràng khi quá tải.
- Tránh tự tạo hàng đợi outbound vô hạn. Theo dõi **ChannelFuture**, trạng thái writable, bộ nhớ và lỗi, nhưng nhớ rằng cơ chế writable ở tầng Channel **không biến UDP thành giao thức có backpressure đầu cuối**.
- Đo tỷ lệ datagram nhận, datagram bị từ chối, độ trễ xử lý, timeout và sequence gap. Không thể luôn đo chính xác mọi gói đã bị drop bên ngoài ứng dụng.

### Bảo mật tối thiểu

Địa chỉ nguồn UDP có thể bị giả mạo ở một số môi trường mạng. Một echo server phản hồi tùy ý lên Internet có thể bị lạm dụng để **reflection/amplification**, nhất là khi phản hồi lớn hơn yêu cầu. Vì vậy ví dụ chỉ bind **127.0.0.1**. Khi xây dựng dịch vụ thật cần áp dụng xác thực giao thức phù hợp, kiểm tra payload, rate limiting, giới hạn kích thước và chính sách mạng; nếu cần bảo mật đầu cuối, cân nhắc DTLS hoặc giải pháp bảo mật do giao thức ứng dụng quy định.

## 10. Các lỗi thường gặp khi chuyển từ TCP sang UDP trong Netty

**Lỗi 1 — Viết length-field decoder như TCP rồi đọc tiếp phần còn thiếu.** UDP đã có message boundary. Nếu một datagram không đủ định dạng ứng dụng, cần coi là message không hợp lệ hoặc dùng cơ chế phân mảnh ứng dụng đã được định nghĩa, không tự chờ các byte còn lại ở datagram kế tiếp.

**Lỗi 2 — Xem mỗi UDP DatagramChannel như một kết nối với một client.** Một Channel có thể nhận từ nhiều sender. Phải dùng **packet.sender()** hoặc quy tắc peer cụ thể của giao thức để định tuyến phản hồi.

**Lỗi 3 — Giả định send thành công là peer đã nhận.** **ChannelFuture** không phải ACK ứng dụng. Dùng timeout và message ID khi yêu cầu có phản hồi tin cậy.

**Lỗi 4 — Gửi datagram gần 64 KiB vì giới hạn lý thuyết cho phép.** Fragmentation, Path MTU và nhận buffer khiến thực tế kém ổn định. Thiết kế giới hạn nhỏ có cơ sở và kiểm tra trên môi trường mục tiêu.

**Lỗi 5 — Giữ packet qua callback mà quên retain.** **SimpleChannelInboundHandler** mặc định release inbound packet. Dùng **retain/retainedDuplicate/copy** đúng quyền sở hữu, và dọn dữ liệu sau khi sử dụng.

**Lỗi 6 — Dùng UDP vì “không có kết nối nên luôn nhanh hơn”.** UDP có overhead nhỏ, nhưng retransmission tự làm, xử lý reorder, bảo mật, kiểm soát tắc nghẽn và vận hành có thể phức tạp. Quyết định phải dựa trên yêu cầu độ trễ, độ tin cậy, giao thức và đo đạc thực tế.

## 11. Bài tập thực hành và câu hỏi tự đánh giá

### Bài tập A — Quan sát ranh giới

Chạy server và client ở mục 7. Thử gửi ba datagram chứa lần lượt **A**, **BC**, **DEF** và xem số byte của từng phản hồi. Sau đó gửi một datagram chứa **ABCDEF**. Giải thích vì sao trường hợp thứ hai nhận một datagram 6 byte, còn trường hợp thứ nhất là ba datagram riêng.

### Bài tập B — Gói vượt kích thước

Tạo datagram có **1.201 byte** và xác minh EchoHandler bỏ qua; sửa ngưỡng hoặc nội dung ở test để kiểm tra ranh giới **1.200 byte**. Phân biệt **giới hạn ứng dụng** này với **Path MTU** và **kích thước receive buffer**.

### Bài tập C — Thiết kế lệnh có ACK

Thiết kế một payload chứa **version**, **request ID**, **command** và **CRC hoặc cơ chế kiểm tra dữ liệu phù hợp**. Mô tả cách client timeout và retry, cách server nhận biết request trùng, và cách tránh chạy tác dụng phụ hai lần. Với nhu cầu xác thực/chống giả mạo, giải thích vì sao CRC không thể thay thế MAC hoặc mã hóa có xác thực.

### Câu hỏi ngắn

1. Vì sao hai lần gửi UDP không bị ghép thành một DatagramPacket ở API nhận khi cả hai datagram đến nguyên vẹn?
2. IP fragmentation khác với việc ứng dụng tự chia message thành nhiều UDP datagram ra sao?
3. Datagram quá lớn so với buffer nhận có thể gây hậu quả nào? Tại sao không thể đọc phần còn lại ở lần receive sau?
4. Trong Netty, làm thế nào gửi phản hồi về đúng sender khi một DatagramChannel phục vụ nhiều peer?
5. Khi sử dụng **SimpleChannelInboundHandler<DatagramPacket>**, tại sao phải dùng **retainedDuplicate()** hoặc phương án giữ quyền sở hữu tương đương nếu gửi lại payload?
6. Ba đặc tính nào phải tự bổ sung nếu ứng dụng UDP yêu cầu giao hàng đáng tin cậy và theo đúng thứ tự?
7. Vì sao **writeAndFlush** thành công không đủ để khẳng định lệnh nghiệp vụ đã được phía nhận thực thi?

**Tiêu chí hoàn thành:** Có thể giải thích đúng **một datagram là một message boundary ở tầng UDP**, các điều kiện khiến datagram bị mất hoặc cắt ngắn, cách Netty biểu diễn datagram cùng sender/recipient, và cách triển khai/kiểm thử một UDP handler mà không rò rỉ ByteBuf hay chặn EventLoop.

### Tham khảo để học tiếp

- **RFC 768 — User Datagram Protocol**: cấu trúc UDP header và ngữ nghĩa căn bản.
- **RFC 8085 — UDP Usage Guidelines**: nguyên tắc thiết kế giao thức ứng dụng dùng UDP.
- **RFC 8899 — Packetization Layer Path MTU Discovery for Datagram Transports**: tìm hiểu kích thước gói trên đường truyền.
- **Netty 4.1 API**: **NioDatagramChannel**, **DatagramPacket**, **SimpleChannelInboundHandler**, **EmbeddedChannel** và **ByteBuf**.
