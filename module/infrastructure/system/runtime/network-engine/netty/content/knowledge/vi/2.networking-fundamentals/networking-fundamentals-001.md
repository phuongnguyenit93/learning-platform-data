# Socket, địa chỉ cục bộ và địa chỉ từ xa

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, mục tiêu là xây dựng client/server mạng bất đồng bộ với Netty, từ `EventLoop`, `Channel`, pipeline handler và codec đến TCP/UDP, `ByteBuf`, backpressure, TLS và kiểm thử `EmbeddedChannel`. Muốn đọc đúng log kết nối, cấu hình server hoặc chẩn đoán lỗi mạng, trước hết cần phân biệt **socket**, **địa chỉ cục bộ (local address)** và **địa chỉ từ xa (remote address)**.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Giải thích socket là gì và vai trò của địa chỉ IP, cổng (port), giao thức vận chuyển.
- Xác định `localAddress()` và `remoteAddress()` từ góc nhìn từng `Channel` Netty.
- Phân biệt socket TCP đang lắng nghe với socket TCP được tạo sau khi chấp nhận kết nối.
- Biết khi nào dùng `bind()`, `connect()`, địa chỉ loopback, địa chỉ wildcard và cổng `0`.
- Đọc địa chỉ của datagram UDP và hiểu ảnh hưởng của DNS, NAT, proxy, firewall, container.

## 2. Socket là gì?

**Socket** là đầu mối giao tiếp mạng do hệ điều hành quản lý. Ứng dụng dùng socket để gửi/nhận dữ liệu qua một giao thức vận chuyển như TCP hoặc UDP. Một socket thường gắn với một **địa chỉ socket (socket address)** gồm:

- **Địa chỉ IP**: xác định địa chỉ mạng của giao diện/đầu cuối theo góc nhìn của mạng đang xét, ví dụ `192.168.1.10`, `127.0.0.1` hoặc `::1`.
- **Port**: số từ `0` đến `65535`, giúp phân biệt điểm nhận dữ liệu ở tầng vận chuyển. Port `0` thường được dùng khi `bind` để yêu cầu hệ điều hành tự chọn cổng khả dụng; không phải cổng đích thực tế của một dịch vụ.
- **Giao thức**: TCP và UDP có không gian port riêng; `192.168.1.10:8080/TCP` và `192.168.1.10:8080/UDP` là hai endpoint khác nhau.

Ví dụ `192.168.1.10:8080` là cách biểu diễn một cặp IP–port. **Một cặp IP–port chưa đủ để định danh riêng một kết nối TCP**, vì server có thể phục vụ nhiều client trên cùng cổng 8080.

Trong một kết nối TCP, hệ điều hành phân biệt luồng bằng hai endpoint và giao thức:

```text
(protocol, source IP, source port, destination IP, destination port)
(TCP,      127.0.0.1, 53000,       127.0.0.1,      8080)
```

Khi đã biết giao thức là TCP, người ta thường gọi bốn giá trị IP/port đó là **4-tuple**; thêm giao thức thành **5-tuple**. Cùng một server `IP:port` vẫn nhận được nhiều kết nối vì địa chỉ/port của client khác nhau.

> **Ghi nhớ:** Socket là tài nguyên/kênh giao tiếp; socket address là địa chỉ gắn với nó. Địa chỉ IP không phải luôn là “một máy”, và port không phải mã định danh tiến trình bất biến: IP có thể thuộc nhiều giao diện, proxy hoặc địa chỉ ảo; cổng được hệ điều hành quản lý theo giao thức và quy tắc bind.

## 3. “Local” và “remote” phụ thuộc vào phía đang quan sát

- **Local address**: endpoint thuộc **socket hiện tại**, trên máy/chạy trong network namespace đang sở hữu socket.
- **Remote address**: endpoint ở **phía đối diện** mà socket đang kết nối tới (TCP), hoặc endpoint được gắn làm peer mặc định (UDP đã `connect`).

Giả sử client và server trên cùng máy:

- Server lắng nghe tại `127.0.0.1:8080`.
- Hệ điều hành cấp cho client cổng tạm `53000`.
- Client kết nối tới server.

| Socket/Channel đang xét | Local address | Remote address |
|---|---|---|
| TCP client đã kết nối | `127.0.0.1:53000` | `127.0.0.1:8080` |
| TCP server **listening channel** | `127.0.0.1:8080` | Thường là `null` (không có peer duy nhất) |
| TCP server **accepted child channel** phục vụ client trên | `127.0.0.1:8080` | `127.0.0.1:53000` |

`53000` chỉ là **cổng ví dụ**, không được cố định trong chương trình. Mỗi lần kết nối, hệ điều hành có thể chọn cổng khác.

```mermaid
flowchart LR
    C["TCP client Channel<br/>local 127.0.0.1:53000<br/>remote 127.0.0.1:8080"]
    S["TCP accepted Channel<br/>local 127.0.0.1:8080<br/>remote 127.0.0.1:53000"]
    C <-->|"Một kết nối TCP"| S
    L["TCP listening Channel<br/>local 127.0.0.1:8080<br/>remote: không có"]
    L -. "accept tạo child" .-> S
```

Có hai điểm dễ nhầm:

1. **Local không đồng nghĩa với “localhost”.** Local address của server đang phục vụ một kết nối ngoài mạng có thể là `10.0.0.5:8080`; local address của client có thể là `192.168.1.20:53000`.
2. **Server có listening channel và nhiều accepted channel.** Listening channel chỉ nhận yêu cầu kết nối. Mỗi kết nối TCP đã accept có một channel riêng, cùng local port của server nhưng remote endpoint khác nhau.

Trong Netty, server TCP thường sử dụng `NioServerSocketChannel` để lắng nghe và `SocketChannel` (thực tế là `NioSocketChannel` với NIO transport) cho mỗi kết nối đã accept. Client TCP cũng sử dụng `NioSocketChannel`.

## 4. `bind`, `connect` và `accept` làm gì với địa chỉ?

### Server TCP

1. Server gọi `bind(localAddress)` để yêu cầu hệ điều hành dùng một IP–port cục bộ. Với TCP server, hệ điều hành đưa socket vào trạng thái lắng nghe.
2. Client gọi `connect(remoteAddress)` đến IP–port của server.
3. Khi có kết nối, Netty nhận một **child channel** từ socket lắng nghe; `childHandler` khởi tạo pipeline cho child channel đó.
4. Child channel có cặp `localAddress()`/`remoteAddress()` của chính kết nối được chấp nhận.

```text
ServerBootstrap.bind("127.0.0.1", 8080)
         |
         v
  Listening Channel     remoteAddress = null
         |
Client connects to 127.0.0.1:8080
         |
         v
  Accepted Child Channel
    local  = 127.0.0.1:8080
    remote = 127.0.0.1:<cổng tạm của client>
```

### Client TCP

Thông thường client chỉ cấu hình **remote address** khi gọi `Bootstrap.connect(...)`. Hệ điều hành tự chọn local IP thích hợp theo định tuyến và một ephemeral port còn trống. Nếu máy có nhiều giao diện mạng và cần điều khiển nguồn kết nối, Netty cho phép cấu hình `Bootstrap.localAddress(...)` trước khi `connect`. Địa chỉ local được chọn phải hợp lệ trong môi trường mạng của client.

### Trạng thái địa chỉ và tính bất đồng bộ

Các lời gọi `bind()` và `connect()` của Netty trả về `ChannelFuture`, vì việc thiết lập có thể chưa hoàn tất ngay. Chỉ nên xem địa chỉ sau khi future thành công hoặc khi channel đã hoạt động:

- Trước khi `bind`/`connect` hoàn tất, `localAddress()` hoặc `remoteAddress()` có thể là `null` hoặc chưa phản ánh kết nối mong muốn.
- Listening channel TCP thường không có `remoteAddress()`; đó là hành vi bình thường.
- Trong handler chạy trên `EventLoop`, dùng listener/callback của future thay vì gọi `sync()` hay `await()` để chờ; chặn event loop khiến các kết nối khác bị ảnh hưởng.
- Lỗi `bind`/`connect` cần được xử lý từ `future.cause()`, không nên giả định thao tác luôn thành công.

Ví dụ chờ bất đồng bộ (phù hợp khi đang ở luồng event loop):

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);
future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel channel = result.channel();
        System.out.println("local  = " + channel.localAddress());
        System.out.println("remote = " + channel.remoteAddress());
    } else {
        System.err.println("Connect failed: " + result.cause());
    }
});
```

Đoạn này giả định `bootstrap` đã cấu hình `group`, `channel` và `handler`. Không dùng `Thread.sleep()` hoặc chờ future đồng bộ ngay trong handler Netty.

## 5. Ví dụ Netty TCP: nhìn địa chỉ từ cả hai phía

Chương trình sau mở một TCP server trên loopback, để hệ điều hành tự chọn cổng server bằng `bind(..., 0)`, rồi kết nối một TCP client trong **cùng tiến trình**. Cách này giúp quan sát địa chỉ mà không phụ thuộc cổng 8080 có đang bị chiếm hay không.

Ví dụ dùng API Netty 4.1.x và có thể đặt trong file `SocketAddressDemo.java` của dự án đã khai báo dependency Netty:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SocketAddressDemo {
    private static void printAddresses(String role, Channel channel) {
        System.out.printf(
            "%s: local=%s, remote=%s%n",
            role, channel.localAddress(), channel.remoteAddress()
        );
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);
        CountDownLatch childAccepted = new CountDownLatch(1);

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap serverBootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                printAddresses("server child", ctx.channel());
                                childAccepted.countDown();
                                ctx.fireChannelActive();
                            }
                        });
                    }
                });

            // 127.0.0.1: chỉ cho phép kết nối qua loopback IPv4.
            // Port 0: hệ điều hành chọn một cổng đang khả dụng.
            listener = serverBootstrap
                .bind(new InetSocketAddress("127.0.0.1", 0))
                .sync()  // Chỉ chờ trong main; không gọi trong Netty handler.
                .channel();

            printAddresses("server listener", listener);

            Bootstrap clientBootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter());

            // Kết nối tới cổng server đã được hệ điều hành chọn thực sự.
            client = clientBootstrap
                .connect(listener.localAddress())
                .sync()
                .channel();

            printAddresses("client", client);

            // Chờ log của child đã accept ở luồng main, không chặn EventLoop.
            if (!childAccepted.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Server did not accept in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Kết quả **minh họa** (port có thể khác; thứ tự dòng từ hai `EventLoop` không được bảo đảm):

```text
server listener: local=/127.0.0.1:45123, remote=null
client: local=/127.0.0.1:53000, remote=/127.0.0.1:45123
server child: local=/127.0.0.1:45123, remote=/127.0.0.1:53000
```

Hãy đối chiếu:

- `listener.localAddress()` chính là địa chỉ server thực sự đang lắng nghe; `listener.remoteAddress()` là `null`.
- `client.remoteAddress()` trỏ tới cổng server `45123`, còn `client.localAddress()` chứa cổng tạm `53000`.
- `server child.remoteAddress()` phản ánh client, còn `server child.localAddress()` phản ánh đầu server của cùng kết nối.
- `ChannelInitializer` tạo pipeline cho từng kết nối server; đoạn code chỉ log sự kiện `channelActive` nên chưa cần codec hay xử lý `ByteBuf`.

**Giới hạn của ví dụ:** `.sync()` được gọi trong phương thức `main` để trình diễn từng bước. Khi viết logic trong `ChannelHandler`, tiếp tục theo lối bất đồng bộ với `ChannelFutureListener`. Lệnh `CountDownLatch.await` cũng chỉ được dùng ở luồng `main` của demo.

## 6. Đọc và biểu diễn socket address trong Java/Netty

Netty công khai:

```java
java.net.SocketAddress local  = channel.localAddress();
java.net.SocketAddress remote = channel.remoteAddress();
```

`SocketAddress` là lớp cơ sở. Với TCP/UDP qua IP, đối tượng thường là `InetSocketAddress`, chứa host/IP và port:

```java
SocketAddress address = channel.remoteAddress();

if (address instanceof InetSocketAddress) {
    InetSocketAddress peer = (InetSocketAddress) address;
    System.out.println("Host: " + peer.getHostString());
    System.out.println("Port: " + peer.getPort());

    if (!peer.isUnresolved()) {
        System.out.println("IP: " + peer.getAddress().getHostAddress());
    }
}
```

Một vài khác biệt quan trọng:

| API/kiểu | Ý nghĩa |
|---|---|
| `channel.localAddress()` | Địa chỉ socket hiện tại ở phía local; có thể `null` |
| `channel.remoteAddress()` | Địa chỉ peer của socket có peer; có thể `null` |
| `InetSocketAddress.getPort()` | Port dạng số |
| `InetSocketAddress.getHostString()` | Chuỗi host/IP, không chủ động thực hiện reverse DNS để hiển thị |
| `InetSocketAddress.getAddress()` | `InetAddress` đã phân giải, hoặc `null` nếu unresolved |
| `InetSocketAddress.isUnresolved()` | Cho biết hostname hiện chưa được phân giải thành IP |

Không ép kiểu mọi `SocketAddress` một cách vô điều kiện: các transport khác của Netty có thể dùng loại địa chỉ khác. Cũng không suy rằng `remoteAddress() != null` đồng nghĩa giao thức có kết nối tin cậy; với UDP, `connect` có ý nghĩa khác TCP.

### IPv4, IPv6 và tên miền

- IPv4 loopback: `127.0.0.1`; IPv6 loopback: `::1`. Chúng chỉ truy cập hệ thống/network namespace tương ứng, không phải địa chỉ để một máy khác tùy ý truy cập.
- IPv4 wildcard: `0.0.0.0`; IPv6 wildcard: `::`. Dùng để **bind nghe trên các interface thích hợp**, không phải địa chỉ đích để client kết nối.
- IPv6 có dấu `:` bên trong địa chỉ nên khi viết dạng host:port trong URI hoặc log thường cần ngoặc vuông, ví dụ `[::1]:8080`. Khi dùng API Java, truyền host `"::1"` và port `8080` thành hai tham số riêng.
- Hostname như `localhost` hoặc `example.com` cần phân giải DNS/hosts để tìm IP. `localhost` có thể được phân giải thành IPv4 hoặc IPv6 tùy máy và cấu hình; test cần chắc chắn một IP family nên chọn rõ `127.0.0.1` hoặc `::1`.

## 7. TCP và UDP không đọc địa chỉ remote theo cùng cách

TCP là giao thức hướng kết nối. Mỗi Netty TCP child channel gắn với một peer xác định; đọc `channel.remoteAddress()` trên child có ý nghĩa trực tiếp.

UDP là giao thức datagram, không bắt buộc thiết lập kết nối trước khi gửi/nhận. Một `NioDatagramChannel` thường `bind` vào **một địa chỉ local**, rồi nhận gói từ **nhiều địa chỉ remote**. Khi đó:

- `udpChannel.localAddress()` cho biết IP–port UDP đang bind.
- `udpChannel.remoteAddress()` có thể là `null` vì channel chưa chọn peer mặc định.
- Mỗi `DatagramPacket` nhận được có `sender()` và `recipient()` riêng. Muốn biết bên gửi gói, ưu tiên `packet.sender()`.

Ví dụ phần handler của Netty UDP:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

public final class UdpAddressLogger
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                DatagramPacket packet) {
        System.out.println("UDP socket local: " + ctx.channel().localAddress());
        System.out.println("UDP packet sender: " + packet.sender());
        System.out.println("UDP packet recipient: " + packet.recipient());
    }
}
```

Dùng handler này khi cấu hình `Bootstrap.channel(NioDatagramChannel.class)` và `Bootstrap.bind(...)`. Với UDP, gọi `connect(remote)` chỉ đặt peer mặc định và hạn chế luồng datagram theo cơ chế của hệ điều hành; **không thực hiện TCP handshake** và không tự bổ sung bảo đảm truyền tin, thứ tự hay chống giả mạo địa chỉ nguồn.

`SimpleChannelInboundHandler` tự giải phóng message sau khi xử lý theo cấu hình mặc định. Nếu cần dùng `ByteBuf` của gói ở tác vụ bất đồng bộ sau khi `channelRead0` kết thúc, phải quản lý vòng đời dữ liệu đúng cách (ví dụ sao chép hoặc `retain/release` cân bằng), tránh giữ tham chiếu đã bị release.

## 8. Địa chỉ bind và địa chỉ client có thể dùng để kết nối

| Server bind vào | Ý nghĩa thường gặp | Client nên kết nối tới |
|---|---|---|
| `127.0.0.1:8080` | Chỉ IPv4 loopback trong network namespace đó | `127.0.0.1:8080` từ cùng namespace |
| `192.168.1.10:8080` | Một địa chỉ IPv4 cụ thể của server | `192.168.1.10:8080` nếu có tuyến mạng và được phép |
| `0.0.0.0:8080` | Lắng nghe trên các interface IPv4 thích hợp | **IP thực sự có thể truy cập** của server, không dùng `0.0.0.0` làm đích |
| `[::1]:8080` | IPv6 loopback | `[::1]:8080` từ cùng namespace |
| `[::]:8080` | IPv6 wildcard | Địa chỉ IPv6 thực sự có thể truy cập; việc nhận thêm IPv4 phụ thuộc cấu hình dual-stack và hệ điều hành |

Các địa chỉ `192.168.1.10` và port `8080` trong bảng là ví dụ; cấu hình thực tế phải căn cứ địa chỉ giao diện và cổng dịch vụ.

**Bind thành công chưa chứng minh dịch vụ truy cập được từ ngoài.** Kết nối còn phụ thuộc định tuyến, firewall, chính sách mạng, mạng container, cổng được publish, và dịch vụ ở phía đích có thực sự nghe bằng cùng IP family/giao thức hay không.

### Khi chạy trong container

`127.0.0.1` bên trong container thường chỉ trỏ tới **container đó**; `127.0.0.1` từ máy host chỉ trỏ tới host. Một service trong container muốn nhận kết nối qua cổng được publish thường cần bind vào giao diện container phù hợp (thường là `0.0.0.0` cho IPv4), và cần cấu hình ánh xạ cổng của nền tảng container. `channel.localAddress()` bên trong container có thể cho thấy cổng **nội bộ**, khác cổng host công khai.

## 9. NAT, load balancer và reverse proxy làm thay đổi góc nhìn

Quy tắc đối xứng ở phần 3 chính xác cho ví dụ loopback trực tiếp. Trong hệ thống có nhiều lớp mạng, **địa chỉ hiển thị trên socket phản ánh endpoint mà tầng mạng đó nhìn thấy**.

Ví dụ:

```text
Client (192.168.1.20:53000)
       |
       | NAT dịch địa chỉ nguồn
       v
Server nhận peer (203.0.113.20:62000)
```

Server có thể ghi nhận `remoteAddress() = 203.0.113.20:62000`, dù client báo `localAddress() = 192.168.1.20:53000`. Hai giá trị không bắt buộc giống nhau vì NAT đổi địa chỉ/cổng trên đường đi. Dải `203.0.113.0/24` trong ví dụ là địa chỉ dành cho tài liệu minh họa.

Nếu server nằm sau reverse proxy hoặc load balancer ở lớp TCP, Netty có thể nhìn thấy **địa chỉ của proxy** tại `remoteAddress()` thay vì IP cuối của người dùng. Muốn xác định địa chỉ gốc:

- Ở HTTP, proxy có thể gửi các header như `Forwarded` hoặc `X-Forwarded-For`.
- Ở TCP, một số hạ tầng hỗ trợ **PROXY protocol**, nhưng ứng dụng cần cấu hình parser tương ứng.
- Chỉ tin thông tin chuyển tiếp từ proxy thuộc danh sách tin cậy và đã thiết lập đúng ranh giới mạng. Header do client tự gửi không được mặc nhiên coi là địa chỉ nguồn xác thực.

Những dữ liệu trên là **thông tin ở lớp ứng dụng/proxy**, khác với peer socket mà `remoteAddress()` trả về.

## 10. Các lỗi phổ biến và cách kiểm tra

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách tiếp cận |
|---|---|---|
| `BindException: Address already in use` | IP–port đã bị chiếm hoặc quy tắc reuse/bind không cho phép | Kiểm tra listener đang chạy, port/IP đang bind; thử port `0` khi làm demo |
| `Connection refused` | Không có TCP listener tại IP–port đó, hoặc thiết bị mạng chủ động từ chối | Xác minh địa chỉ đích, port, giao thức, trạng thái server |
| Kết nối hết hạn (timeout) | Gói bị drop, không có tuyến, firewall hoặc đích không phản hồi | Kiểm tra tuyến, firewall, IP đích, container/publish port |
| Client ngoài máy không vào được nhưng test tại server thành công | Server chỉ bind `127.0.0.1` hoặc có rào cản mạng | Kiểm tra `listener.localAddress()`, IP interface, quy tắc firewall |
| `remoteAddress() == null` trên server | Đang đọc **listening channel** thay vì child channel | Log trên child trong `channelActive` hoặc sau khi kết nối |
| UDP server có `remoteAddress() == null` | UDP channel chỉ bind mà chưa `connect` tới peer | Đọc `DatagramPacket.sender()` |
| Kết nối `localhost` lúc được lúc không | Khác biệt IPv4/IPv6 hoặc namespace mạng | Dùng IP family tường minh để cô lập vấn đề |
| Log remote IP chỉ ra proxy | Proxy/LB tạo kết nối tới backend | Phân biệt peer thực tế với metadata được proxy tin cậy chuyển tiếp |

Để điều tra, hãy log **cặp local/remote trên đúng channel** cùng thời điểm kết nối thành công; với TCP server, tách riêng log listener và accepted child. Có thể kiểm tra cổng đang lắng nghe bằng công cụ hệ điều hành (ví dụ `ss -ltn` trên Linux hoặc `Get-NetTCPConnection` trong PowerShell), nhưng đừng nhầm trạng thái hệ điều hành với dữ liệu tự khai trong HTTP header.

## 11. Bài thực hành: tự xác minh quan hệ hai endpoint

1. Chạy `SocketAddressDemo`. Ghi lại địa chỉ và port của listener, client và server child. Chứng minh rằng `client.remoteAddress()` tương ứng với `serverChild.localAddress()`, còn `client.localAddress()` tương ứng với `serverChild.remoteAddress()` trong ví dụ loopback trực tiếp.
2. Chạy lại nhiều lần. Quan sát port do `bind(..., 0)` cấp cho listener và port tạm của client: chúng không cần giữ nguyên giữa các lần chạy.
3. Đổi server thành bind `0.0.0.0` và thử kết nối qua địa chỉ loopback thực `127.0.0.1` thay vì lấy wildcard làm remote. So sánh `listener.localAddress()` và `serverChild.localAddress()`.
4. Nếu có môi trường nhiều máy hoặc container, ghi lại địa chỉ mỗi đầu và phân tích NAT/ánh xạ cổng trước khi kết luận hai chuỗi địa chỉ bắt buộc trùng nhau.
5. Tạo UDP server với `NioDatagramChannel` và handler ở phần 7, gửi hai datagram từ hai client khác nhau. Quan sát channel chỉ có một local bind nhưng mỗi datagram có `sender()` riêng.

Khi cần thiết kế client/server Netty, hãy luôn hỏi ba câu trên **đúng đối tượng Channel**: **socket này đã bind hoặc connect xong chưa, local endpoint nào được hệ điều hành chọn, và remote endpoint mà socket thực sự nhìn thấy là ai?** Đó là nền tảng cho logging, định tuyến, kiểm soát truy cập, triển khai TLS và phân tích lỗi khi ứng dụng mở rộng từ TCP loopback sang mạng thực.
