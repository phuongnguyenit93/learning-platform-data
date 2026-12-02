# Địa chỉ bind, địa chỉ kết nối và phân giải tên

## 1. Một server có thể lắng nghe đúng cổng nhưng client vẫn không kết nối được

Giả sử một TCP server Netty đã gọi `bind(9000)` thành công. Ứng dụng trên chính máy đó kết nối vào `127.0.0.1:9000` thì hoạt động, nhưng máy khác trong mạng nội bộ lại bị từ chối kết nối. Một tình huống khác: server chạy trong container, đã lắng nghe trên cổng 9000, nhưng client ở máy chủ không truy cập được qua `localhost:9000`. Hoặc client kết nối bằng hostname, thỉnh thoảng thất bại dù dùng địa chỉ IP trực tiếp thì thành công.

Để giải quyết, cần phân biệt ba khái niệm độc lập:

1. **Địa chỉ bind (local bind address):** địa chỉ IP và cổng mà một socket cục bộ sử dụng để lắng nghe hoặc gửi/nhận.
2. **Địa chỉ kết nối (remote destination address):** địa chỉ IP và cổng của phía đối tác mà client định liên lạc.
3. **Phân giải tên (name resolution):** quá trình chuyển tên máy hoặc tên dịch vụ thành một hay nhiều địa chỉ mạng phù hợp.

Đây là nội dung của chương **Khởi tạo ứng dụng** trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`. Khi xây dựng client/server bất đồng bộ với Netty, việc chọn đúng `Bootstrap`, `ServerBootstrap`, `Channel` và `EventLoopGroup` mới chỉ là một phần: ta còn phải hiểu socket thực sự bind vào interface nào, client gửi kết nối tới đâu, DNS được giải quyết khi nào và ảnh hưởng đến TLS, TCP/UDP, timeout, backpressure và kiểm thử ra sao.

**Nguyên tắc đầu tiên:** *Bind xác định điểm cuối ở phía cục bộ; connect xác định điểm cuối phía xa. Hostname là tên cần phân giải, không tự động là IP của interface mà ứng dụng sở hữu.*

## 2. Đọc một địa chỉ socket cho đúng

Một endpoint mạng thường được biểu diễn bởi bộ đôi **địa chỉ IP + cổng**. Trong Java/Netty, lớp quen thuộc là `java.net.InetSocketAddress`.

```text
                 IP                Port
                 │                  │
             192.168.1.20 :       9000
                   └──── Socket endpoint ────┘

TCP connection (nhìn từ client):
  Local:  192.168.1.50:53124
  Remote: 192.168.1.20:9000

TCP connection (nhìn từ server):
  Local:  192.168.1.20:9000
  Remote: 192.168.1.50:53124
```

Với TCP, các kết nối đồng thời được phân biệt nhờ thông tin hai đầu (IP nguồn/cổng nguồn và IP đích/cổng đích), cùng giao thức transport. Vì vậy, **một server lắng nghe trên cổng 9000 vẫn có thể phục vụ hàng nghìn kết nối**: mỗi kết nối có một child channel/socket riêng, còn server channel vẫn nhận kết nối mới.

Một vài cách tạo địa chỉ:

```java
import java.net.InetSocketAddress;

// IP loopback IPv4 của máy hiện tại.
InetSocketAddress loopback = new InetSocketAddress("127.0.0.1", 9000);

// Địa chỉ IPv4 chỉ định của một interface trên máy.
InetSocketAddress lan = new InetSocketAddress("192.168.1.20", 9000);

// Wildcard IPv4: dùng chủ yếu để bind một socket lắng nghe.
InetSocketAddress allIpv4Interfaces =
    new InetSocketAddress("0.0.0.0", 9000);

// Hostname chưa phân giải, thích hợp với resolver async.
InetSocketAddress remote =
    InetSocketAddress.createUnresolved("api.example.com", 443);
```

**Cổng 0** có ý nghĩa đặc biệt khi *bind*: yêu cầu hệ điều hành chọn một cổng khả dụng. Nó không phải là cổng ứng dụng dùng để chỉ định một dịch vụ cần kết nối ở phía xa.

### Địa chỉ local và remote thay đổi theo góc nhìn

Trên client:

- `channel.localAddress()` là endpoint nguồn của socket sau khi bind/connect.
- `channel.remoteAddress()` là endpoint đích mà socket đang kết nối.

Trên child channel phía server, `localAddress()` là địa chỉ/cổng phía server của kết nối; `remoteAddress()` là endpoint client **theo thông tin socket mà server nhìn thấy**. Khi có NAT hoặc proxy, nó không nhất thiết là IP gốc của thiết bị người dùng.

Trên **server listening channel**, `remoteAddress()` thông thường không có ý nghĩa như trên một kết nối TCP đã accept; đừng dùng nó để tìm địa chỉ client.

## 3. Bind: server lắng nghe trên interface nào?

`ServerBootstrap.bind(...)` làm việc với một địa chỉ **cục bộ**. Hệ điều hành kiểm tra quyền bind, địa chỉ interface, cổng đang được sử dụng và các chính sách socket. Nếu thành công, server channel bắt đầu lắng nghe trên endpoint đó.

### 3.1. `127.0.0.1`, `0.0.0.0` và IP của interface

| Địa chỉ bind | Ý nghĩa | Client có thể tiếp cận theo cách nào? |
| --- | --- | --- |
| `127.0.0.1:9000` | Chỉ lắng nghe trên IPv4 loopback | Thường chỉ process trên cùng host/network namespace qua loopback |
| `0.0.0.0:9000` | Wildcard IPv4: lắng nghe trên các địa chỉ IPv4 cục bộ phù hợp | Client dùng **IP thực có thể định tuyến** của host, nếu mạng/firewall cho phép |
| `192.168.1.20:9000` | Bind vào một địa chỉ IPv4 cụ thể thuộc máy | Client có đường mạng tới IP đó, nếu chính sách cho phép |
| `[::1]:9000` | IPv6 loopback | Ứng dụng cùng môi trường network dùng IPv6 loopback |
| `[::]:9000` | IPv6 wildcard | Phạm vi IPv6; khả năng nhận IPv4-mapped phụ thuộc hệ điều hành và socket config |

Lưu ý quan trọng:

- `0.0.0.0` là **wildcard dùng để bind**, không phải địa chỉ IP nên gửi cho client để kết nối. Client bên ngoài cần dùng IP hoặc hostname có thể định tuyến tới server.
- Bind `0.0.0.0` **không tự mở firewall, security group, router hay port mapping**. Nó chỉ điều khiển phạm vi địa chỉ cục bộ mà socket lắng nghe.
- Bind vào IP không thuộc máy thường gây lỗi, trừ những cấu hình hệ điều hành đặc biệt cho phép nonlocal bind.
- Bind wildcard làm tăng bề mặt tiếp xúc; chọn interface cụ thể khi chỉ cần quản trị nội bộ.

Ví dụ:

```java
// Cho phép các client IPv4 trên những interface có đường mạng phù hợp.
ChannelFuture future = serverBootstrap.bind(
    new InetSocketAddress("0.0.0.0", 9000)
);

// Chỉ phục vụ client cục bộ qua IPv4 loopback.
ChannelFuture localOnly = serverBootstrap.bind(
    new InetSocketAddress("127.0.0.1", 9000)
);
```

Hai lời gọi trên là **hai phương án cấu hình**, không phải code nên thực hiện đồng thời cho cùng một server và cùng cổng. Trong một ứng dụng, hãy chọn phương án đúng yêu cầu và xử lý `ChannelFuture` của lời bind.

### 3.2. Bind theo hostname có thể tạo nhầm lẫn

Ví dụ `new InetSocketAddress("localhost", 9000)` có thể dẫn đến địa chỉ loopback IPv4 hoặc IPv6 tùy phân giải tên và cấu hình hệ thống. Đừng dùng `localhost` khi ý định là lắng nghe tất cả interface.

Nếu muốn chính xác IPv4 loopback, dùng `127.0.0.1`; nếu muốn IPv6 loopback, dùng `::1`. Với hostname mạng công khai, việc phân giải tên ra IP **không chứng minh IP đó hiện nằm trên interface của máy đang chạy server**. Không bind theo tên miền public chỉ vì DNS của nó trỏ tới IP của load balancer.

### 3.3. Bind cổng 0 trong kiểm thử

Trong integration test, có thể nhờ hệ điều hành tự chọn cổng:

```java
Channel server = serverBootstrap.bind(
    new InetSocketAddress("127.0.0.1", 0)
).sync().channel();

InetSocketAddress actual =
    (InetSocketAddress) server.localAddress();

int allocatedPort = actual.getPort();
System.out.println("Testing on port " + allocatedPort);
```

Cách này giảm khả năng hai bộ test vô tình dùng cùng cổng cố định. **Lấy cổng từ `channel.localAddress()` sau khi bind thành công**, không đoán cổng hay gọi “tìm cổng trống” trước rồi hy vọng nó vẫn còn trống khi bind.

## 4. Connect: client phải biết đích, còn nguồn có thể để OS chọn

`Bootstrap.connect(...)` bắt đầu thiết lập kết nối của một client channel. Với TCP, địa chỉ remote phải chỉ tới **đích thật**: IP hoặc hostname của server, cùng cổng đang lắng nghe.

```java
Bootstrap clientBootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(clientInitializer);

ChannelFuture connectFuture =
    clientBootstrap.connect("192.168.1.20", 9000);
```

Đây là thao tác bất đồng bộ: lời gọi trả `ChannelFuture`. Handler hoặc mã điều phối quan sát kết quả bằng listener hoặc chờ ở luồng quản lý thích hợp; **không chặn event loop bằng `sync()`/`await()`**.

### 4.1. Local bind của client là một vấn đề khác

Client thường **không cần chọn cổng nguồn**. Hệ điều hành chọn IP nguồn theo đường định tuyến và cấp cổng tạm (ephemeral port) khi thiết lập kết nối. Tuy nhiên, Netty cho phép chỉ định cả local và remote:

```java
InetSocketAddress remote = new InetSocketAddress("192.168.1.20", 9000);
InetSocketAddress local  = new InetSocketAddress("192.168.1.50", 0);

// Local IP phải tồn tại/phù hợp trong môi trường client.
// Port 0 yêu cầu kernel cấp cổng nguồn.
ChannelFuture future = clientBootstrap.connect(remote, local);
```

Chỉ dùng cách này nếu có yêu cầu xác định interface/địa chỉ nguồn. Bind sai IP nguồn có thể gây `BindException` hoặc làm định tuyến không như mong muốn. Trong phần lớn client thông thường, bỏ tham số local giúp hệ điều hành lựa chọn hợp lý.

### 4.2. Connect không phải bind

| Tình huống | Cần làm |
| --- | --- |
| Server TCP phục vụ cổng 9000 | `ServerBootstrap.bind(localAddress)` |
| Client TCP gọi server | `Bootstrap.connect(remoteAddress)` |
| Client TCP buộc dùng IP nguồn cụ thể | `Bootstrap.connect(remoteAddress, localAddress)` |
| UDP endpoint muốn nhận datagram | `Bootstrap.bind(localAddress)` với DatagramChannel |
| UDP chọn peer mặc định | Có thể dùng `connect` cho DatagramChannel, **không tạo handshake TCP** |

Không dùng `connect("0.0.0.0", 9000)` hay `connect("::", 9000)` như cách chỉ “mọi server”. Wildcard là khái niệm ở phía bind; để kết nối ra ngoài, cần địa chỉ đích cụ thể.

## 5. Ví dụ Netty TCP server: bind đúng phạm vi

Ví dụ server sử dụng **Netty 4.x** với transport Java NIO và giao thức dòng văn bản UTF-8. Server nhận từng dòng, trả lại chuỗi `ACK: <line>`. Phần cấu hình có thể đổi sang native epoll/kqueue bằng các cặp channel/event loop tương thích trên môi trường được hỗ trợ.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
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

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class BoundEchoServer {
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
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    ctx.writeAndFlush("ACK: " + line + "\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // Đổi thành 127.0.0.1 nếu chỉ muốn client cùng host.
            InetSocketAddress bindAddress =
                new InetSocketAddress("0.0.0.0", 9000);

            ChannelFuture bound = bootstrap.bind(bindAddress).sync();
            Channel listener = bound.channel();

            System.out.println("Listening on " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

**Ý nghĩa các phần:**

- `.channel(NioServerSocketChannel.class)` chọn server TCP channel của Java NIO.
- `.group(boss, workers)` chỉ định boss event loop để tiếp nhận kết nối và worker group xử lý các child channel.
- `.childHandler(...)` gắn codec/handler **cho mỗi kết nối đã accept**, không phải cho chính socket lắng nghe.
- `LineBasedFrameDecoder` xử lý đặc tính dòng byte của TCP: nhiều lượt đọc có thể tạo một frame hoặc một lượt đọc có thể chứa nhiều frame.
- `.sync()` ở đây nằm trong **main thread** để điều phối vòng đời server; handler của Netty không gọi `sync()`.
- In ra `listener.localAddress()` trả về địa chỉ đã bind, **không nhất thiết là địa chỉ phù hợp để đưa cho client bên ngoài**. Nếu là `0.0.0.0:9000`, client phải chọn IP/hostname thực sự có thể kết nối được.

Server đã bind thành công vẫn có thể không truy cập được từ xa vì firewall, NAT, sai interface, thiếu port mapping hoặc mạng không có route đến server. Đây là các điều kiện nằm ngoài `ChannelFuture` của thao tác bind.

## 6. Ví dụ Netty TCP client: connect đến đích cụ thể

Client sau gọi server echo trên **cùng máy** qua IPv4 loopback. Nó gửi một dòng rồi nhận phản hồi.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "Local: " + ctx.channel().localAddress());
                                    System.out.println(
                                        "Remote: " + ctx.channel().remoteAddress());

                                    ctx.writeAndFlush("HELLO\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String response) {
                                    System.out.println("Reply: " + response);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel ch = bootstrap.connect(
                new InetSocketAddress("127.0.0.1", 9000)
            ).sync().channel();

            ch.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

Khi server chạy và client kết nối thành công, phản hồi dự kiến:

```text
Reply: ACK: HELLO
```

Vì dùng địa chỉ số `127.0.0.1`, ví dụ tránh khác biệt phân giải hostname `localhost` sang IPv4 hoặc IPv6. Khi chạy client trên máy khác, phải thay địa chỉ remote thành **IP LAN/DNS của server mà máy client có thể định tuyến tới**, không dùng địa chỉ loopback của chính client.

## 7. DNS: hostname không phải địa chỉ IP cố định

Hostname, chẳng hạn `api.example.com`, là tên logic. DNS hoặc cơ chế phân giải tên của môi trường chuyển tên đó thành địa chỉ IP. Những bản ghi phổ biến:

| Bản ghi/cơ chế | Vai trò | Ví dụ |
| --- | --- | --- |
| `A` | Tên → địa chỉ IPv4 | `api.example.com` → một IPv4 |
| `AAAA` | Tên → địa chỉ IPv6 | `api.example.com` → một IPv6 |
| `CNAME` | Bí danh tới một tên khác | `api.example.com` → tên canonical khác |
| Local hosts file | Ánh xạ tên do máy cấu hình, tùy resolver | `localhost` hoặc tên test |
| Search domains / internal DNS | Phân giải tên ngắn trong môi trường tổ chức | `orders` thành tên dịch vụ đầy đủ |

**DNS trả lời tên trỏ tới đâu, không chứng minh máy đích đang mở cổng đó.** Sau khi phân giải thành công vẫn có thể gặp `Connection refused`, timeout hoặc lỗi TLS.

### 7.1. Một hostname có thể trả về nhiều IP

Dịch vụ có thể có nhiều bản ghi `A`/`AAAA` để cân bằng tải, phục hồi hoặc triển khai đa vùng. Thứ tự địa chỉ, kết quả cache và quy tắc ưu tiên IPv4/IPv6 có thể khác nhau theo resolver, JDK và cấu hình mạng.

Không được mặc định rằng:

- Một hostname luôn có **một** địa chỉ IP.
- Hai lần resolve liên tiếp luôn trả đúng cùng IP.
- Một lần connect của Netty sẽ **tự thử hết toàn bộ** địa chỉ đã trả về theo thứ tự tối ưu.
- DNS TTL chỉ là một con số bất biến do code Java quyết định.

Nếu yêu cầu kết nối có khả năng phục hồi cao, cần chính sách lựa chọn địa chỉ, retry có giới hạn, deadline tổng, tránh thác retry và kiểm thử trên cả IPv4/IPv6. Cơ chế như Happy Eyeballs cần được xác nhận ở **phiên bản client/resolver cụ thể**, không tự giả định `Bootstrap.connect(host, port)` có triển khai nó.

### 7.2. Eager resolution và unresolved address

Trong Java, cách tạo:

```java
new InetSocketAddress("api.example.com", 443);
```

có thể thực hiện phân giải hostname trong quá trình khởi tạo địa chỉ. Việc này có thể tốn thời gian và sử dụng bộ phân giải của JVM/hệ điều hành. Không nên gọi một thao tác phân giải có thể blocking ngay trong `channelRead` hoặc trên event loop.

Để **trì hoãn phân giải** cho resolver được cấu hình trong Netty:

```java
InetSocketAddress target =
    InetSocketAddress.createUnresolved("api.example.com", 443);
```

Địa chỉ unresolved lưu tên và cổng nhưng chưa chọn địa chỉ IP. Đối tượng này phù hợp để truyền cho một `Bootstrap` có `AddressResolverGroup` tương ứng, nhằm giải quyết tên trong quy trình connect.

Nếu dùng `connect("api.example.com", 443)`, cần hiểu cách phiên bản Netty và resolver được cấu hình xử lý hostname; để kiểm soát thời điểm phân giải và tránh phân giải sớm ngoài ý muốn, cách tạo `createUnresolved(...)` là rõ ràng hơn.

## 8. Resolver bất đồng bộ trong Netty

Netty có cơ chế `AddressResolverGroup` cho phép tích hợp việc phân giải remote address vào quá trình bootstrap. Với DNS, module `netty-resolver-dns` cung cấp `DnsAddressResolverGroup` và các class tương ứng; cần có dependency Netty liên quan ở runtime, ví dụ các module DNS codec được kéo qua dependency tree.

Ví dụ cấu hình **Netty 4.x + Java NIO**:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;
import io.netty.resolver.dns.DnsServerAddressStreamProviders;

import java.net.InetSocketAddress;

// Ví dụ cấu hình, được thực thi trong thành phần bootstrap của client.
EventLoopGroup group = new NioEventLoopGroup();

DnsAddressResolverGroup dnsResolver = new DnsAddressResolverGroup(
    new DnsNameResolverBuilder()
        .channelType(NioDatagramChannel.class)
        .nameServerProvider(DnsServerAddressStreamProviders.platformDefault())
);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .resolver(dnsResolver)
        .handler(clientChannelInitializer); // Init pipeline do ứng dụng cung cấp.

    InetSocketAddress remote =
        InetSocketAddress.createUnresolved("api.example.com", 443);

    // Kết quả connect được báo qua ChannelFuture (gồm resolve + connect).
    ChannelFuture connection = bootstrap.connect(remote);
    connection.addListener(future -> {
        if (future.isSuccess()) {
            System.out.println("Connected");
        } else {
            future.cause().printStackTrace();
        }
    });

    // Chỉ được chờ sync() trong luồng điều phối (ví dụ main),
    // không dùng trong callback của event loop.
    Channel connected = connection.sync().channel();
    connected.closeFuture().sync();
} finally {
    // Cleanup sau khi kết nối hoàn tất/đóng hoặc gặp lỗi lúc khởi tạo.
    dnsResolver.close();
    group.shutdownGracefully();
}
```

**Lưu ý về đoạn minh họa:** `clientChannelInitializer` là initializer do ứng dụng định nghĩa, các lời gọi `sync()` cần nằm trong phương thức điều phối có xử lý `InterruptedException`, và đoạn mã giả định channel sẽ được ứng dụng đóng sau khi hoàn tất công việc. Đây là trích đoạn cấu hình/lifecycle, **không phải chương trình client hoàn chỉnh**. Không đóng `dnsResolver` và `group` ngay sau khi đăng ký listener nếu kết nối vẫn đang pending; hãy quản lý vòng đời của chúng theo toàn bộ thời gian hoạt động của client.

Resolver DNS nói trên dùng `NioDatagramChannel` cho truy vấn DNS. Khi ứng dụng dùng native transport khác, phải kiểm tra loại datagram channel/event loop có tương thích với resolver đang dùng không. Không cài đặt giải quyết tên mạng bằng tác vụ blocking ngay trên event loop chỉ vì handler có quyền truy cập hostname.

### 8.1. Chỉ đặt thời hạn connect là chưa đủ

Đường đi từ tên đến kết nối có nhiều giai đoạn:

```mermaid
sequenceDiagram
    participant A as Ứng dụng / Bootstrap
    participant D as Resolver
    participant N as DNS / hệ thống tên
    participant K as TCP socket
    participant S as Server
    A->>D: Remote hostname chưa resolve
    D->>N: Truy vấn A / AAAA
    N-->>D: Một hoặc nhiều IP
    D-->>A: Địa chỉ IP đã chọn / danh sách kết quả
    A->>K: Bắt đầu connect tới IP:port
    K->>S: TCP SYN / quá trình kết nối
    S-->>K: Kết quả thiết lập TCP
    K-->>A: ChannelFuture thành công/thất bại
```

Một lỗi DNS hoặc DNS query timeout khác với lỗi TCP connect timeout. `CONNECT_TIMEOUT_MILLIS` điều khiển thời hạn kết nối do Netty áp dụng ở giai đoạn connect, **không nhất thiết là deadline end-to-end** cho DNS, retry, TLS handshake và xử lý nghiệp vụ.

Đối với client RPC cần deadline tổng, hãy định nghĩa ngân sách thời gian cho toàn quá trình: resolve → TCP connect → TLS handshake → gửi request → chờ response. Khi deadline tổng hết, hủy các công việc pending thích hợp, đóng connection nếu cần và bảo đảm request chỉ có một trạng thái terminal.

## 9. DNS caching, TTL và thay đổi địa chỉ

Một hostname có thể đổi IP khi scale, failover hoặc migrate. Nhưng ứng dụng không nhất thiết nhìn thấy thay đổi ngay lập tức vì kết quả phân giải có thể được cache bởi:

- DNS resolver của hệ điều hành.
- Java/JDK name service cache, nếu sử dụng resolver thông qua Java.
- Resolver riêng của Netty, nếu cấu hình sử dụng DNS resolver group.
- DNS forwarder, recursive resolver hoặc tầng mạng của tổ chức.

Cache có thể có chính sách thời gian tồn tại (TTL) hoặc TTL giới hạn riêng. Không nên mặc định rằng xóa cache ở một tầng sẽ xóa được cache ở mọi tầng khác.

### DNS thay đổi nhưng TCP connection cũ thì sao?

Một TCP connection đã được thiết lập tới một địa chỉ IP cụ thể sẽ **không tự di chuyển** tới IP mới chỉ vì DNS thay đổi. DNS chủ yếu ảnh hưởng **lần kết nối mới hoặc lần tái kết nối**. Vì vậy, một client giữ connection lâu dài cần quy tắc reconnect, chọn địa chỉ mới và xử lý request đang dang dở.

Cần phân biệt:

- **DNS TTL:** điều khiển khả năng tái sử dụng kết quả phân giải.
- **Connection lifetime:** quy định một socket đã kết nối được giữ bao lâu.
- **Retry/backoff:** cách client thử kết nối lại sau khi một endpoint thất bại.
- **Service discovery:** cơ chế xác định danh sách endpoint hiện còn hoạt động; DNS có thể là một phần của nó nhưng không nhất thiết đủ cho yêu cầu health/routing.

Không được coi “DNS trả về IP” là bảo đảm endpoint đáp ứng giao thức ứng dụng.

## 10. IPv4, IPv6 và dual-stack

### 10.1. IPv6 literal khác cú pháp URL

IPv6 chứa dấu hai chấm, ví dụ `::1`. Trong URL hoặc văn bản `host:port`, IPv6 literal thường phải nằm trong ngoặc vuông: `[::1]:9000`. Nhưng khi tạo `InetSocketAddress` từ hai tham số host và port, hãy dùng host không có dấu ngoặc:

```java
new InetSocketAddress("::1", 9000);
```

Không ghép thủ công địa chỉ theo kiểu `host + ":" + port` để parse lại nếu `host` có thể là IPv6.

### 10.2. Bind `::` có nhận IPv4 không?

Socket bind IPv6 wildcard `::` có thể chấp nhận IPv4-mapped addresses trong một số cấu hình hệ điều hành; trong môi trường khác, IPv4 và IPv6 cần socket riêng hoặc chính sách `IPV6_V6ONLY` tương ứng. **Không mặc định IPv6 wildcard luôn đồng nghĩa “mọi IPv4 và IPv6”.**

Nếu yêu cầu hệ thống hoạt động dual-stack, phải kiểm thử thực tế:

1. Client kết nối qua `127.0.0.1`.
2. Client kết nối qua `::1`.
3. Client từ host khác kết nối tới IPv4 LAN.
4. Client từ host khác kết nối tới IPv6 được định tuyến.
5. Client kết nối qua hostname có cả A và AAAA.

Thứ tự ưu tiên và mức hỗ trợ phụ thuộc JDK, OS và cấu hình DNS/network.

## 11. Docker, Kubernetes và NAT: bind đúng vẫn có thể không reachable

### 11.1. Loopback nằm trong network namespace

Trong một container thông thường:

- `127.0.0.1` của container trỏ tới **chính container/network namespace đó**.
- `127.0.0.1` trên host trỏ tới **host**.
- `127.0.0.1` của container khác không tự động là container server.

Nếu Netty bind `127.0.0.1:9000` **bên trong container**, việc publish cổng ở host chưa chắc cho phép kết nối tới service đó qua địa chỉ interface của container. Trong triển khai phổ biến, server container cần bind `0.0.0.0:9000` (hoặc interface container phù hợp), rồi cấu hình port mapping/service networking.

Ví dụ về mặt khái niệm:

```text
Client ngoài host
    |
    v
Host IP:19000
    |  port mapping / NAT
    v
Container IP:9000
    |
    v
Netty bind 0.0.0.0:9000 trong container
```

Địa chỉ mà server log bằng `localAddress()` là địa chỉ **trong namespace của nó**. Không nhất thiết trùng địa chỉ công khai hoặc cổng mà client sử dụng sau NAT/load balancer.

### 11.2. Kubernetes Service và DNS nội bộ

Trong Kubernetes, một pod có thể chạy Netty lắng nghe `0.0.0.0:9000`; một Service có tên DNS nội bộ trỏ đến nhóm pod theo chính sách của cluster. Client kết nối qua **Service DNS và Service port**, không phải tự suy ra IP từ địa chỉ server bind.

Nếu pod được thay thế, DNS/Service có thể đưa client mới tới endpoint khác. Connection TCP đang tồn tại không tự chuyển sang pod mới. Ứng dụng vẫn phải quản lý reconnect, retry và idempotency phù hợp.

### 11.3. Proxy có thể thay đổi địa chỉ peer mà server quan sát

Khi traffic đi qua proxy TCP hoặc load balancer, `childChannel.remoteAddress()` thường phản ánh peer trực tiếp của kết nối TCP tới server (ví dụ proxy). IP gốc của client có thể chỉ được truyền qua **giao thức riêng được bật có kiểm soát**, ví dụ PROXY protocol trên TCP hoặc header forwarding ở tầng HTTP.

Không tin tưởng một giá trị “client IP” do bên bất kỳ gửi trong payload nếu chưa xác thực tầng proxy và đường truyền. Đây là ranh giới an ninh quan trọng khi dùng IP để rate limit hoặc audit.

## 12. Bind với UDP khác connect với TCP

Với UDP, có thể dùng `Bootstrap` và `NioDatagramChannel` để mở một endpoint nhận datagram:

```java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            System.out.println("From " + packet.sender()
                + ", bytes=" + packet.content().readableBytes());
        }
    });

Channel udpChannel = udp.bind(
    new InetSocketAddress("0.0.0.0", 9001)
).sync().channel();

// Quản lý closeFuture và shutdown group trong vòng đời ứng dụng.
```

Đây là một **đoạn trích**, giả định đã import các class Netty và Java tương ứng. Với `SimpleChannelInboundHandler<DatagramPacket>`, Netty quản lý tự release inbound packet theo cấu hình mặc định; nếu giữ payload lâu hơn callback phải quan tâm `retain()`/`release()`.

Điểm khác TCP:

- Bind địa chỉ/cổng giúp datagram socket nhận gói gửi đến endpoint đó.
- UDP có thể `connect(remote)` để gắn default peer/filter datagram theo ngữ nghĩa socket, **nhưng không thực hiện TCP handshake** và không tạo đường truyền đáng tin cậy.
- Mỗi datagram mang ranh giới riêng; vẫn có nguy cơ mất, trùng, sai thứ tự, vượt MTU hoặc bị cắt theo buffer/API.
- Bản tin UDP tới từ nhiều địa chỉ có thể xử lý trên cùng channel, thay vì tạo child channel mỗi peer như TCP server.

Không nhầm giữa địa chỉ bind UDP ở phía server và địa chỉ remote datagram mà client gửi tới.

## 13. TLS, SNI và tên host

Khi client kết nối qua IP lấy từ DNS, địa chỉ socket remote dùng để tạo TCP connection; **tên hostname vẫn có ý nghĩa riêng** cho xác thực TLS và SNI.

Ví dụ người dùng muốn kết nối tới `api.example.com:443`. DNS có thể trả về `203.0.113.10` (địa chỉ minh họa). Client mở TCP tới địa chỉ IP ấy nhưng cần xác minh chứng chỉ server phù hợp với **tên dịch vụ `api.example.com`**, không phải tùy tiện coi IP resolve được là đủ.

Trong Netty:

```java
// sslContext là SslContext phía client đã cấu hình trust phù hợp.
// host là tên DNS gốc mà người dùng định kết nối.
String host = "api.example.com";
int port = 443;

SslHandler sslHandler =
    sslContext.newHandler(channel.alloc(), host, port);

// Ví dụ với JSSE engine: bật hostname verification kiểu HTTPS.
// Điều chỉnh theo provider/Netty version và chính sách TLS thực tế.
SSLParameters parameters = sslHandler.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(parameters);

channel.pipeline().addFirst("tls", sslHandler);
```

Đây là snippet minh họa, cần import `SslHandler`/`SSLParameters` và cấu hình `SslContext` client. Khi dùng provider khác hoặc framework đã quản lý TLS, cần đảm bảo hostname verification và SNI được cấu hình đúng theo API/provider thực tế. Không tắt xác minh hostname để né lỗi do kết nối nhầm địa chỉ.

**Phân biệt ba yếu tố:**

1. **DNS hostname:** tên được phân giải để chọn IP đích.
2. **TCP remote IP:** địa chỉ socket thực sự gửi lưu lượng tới.
3. **TLS server identity:** danh tính mà client cần xác thực theo hostname/chính sách bảo mật.

Nếu gateway kết nối bằng địa chỉ IP trực tiếp nhưng chứng chỉ chỉ hợp lệ cho hostname, cần quyết định cách biểu diễn **tên dịch vụ có thẩm quyền** trong cấu hình TLS; không mặc định sửa lỗi bằng cách vô hiệu hóa xác thực.

## 14. Các loại timeout và lỗi khi khởi tạo

| Triệu chứng | Tầng có thể gặp lỗi | Gợi ý chẩn đoán |
| --- | --- | --- |
| `UnknownHostException` hoặc DNS query failure | Phân giải tên | Kiểm tra hostname, DNS server, search domain, network policy, cache |
| `BindException: Address already in use` | Local bind | Port đã bị dùng, listener cũ chưa đóng hoặc cấu hình bind không phù hợp |
| `BindException: Cannot assign requested address` | Local bind | IP bind không thuộc interface hoặc cấu hình namespace khác kỳ vọng |
| `ConnectException: Connection refused` | TCP connect | Đích reachable nhưng không có listener phù hợp hoặc bị từ chối |
| `ConnectTimeoutException` | TCP connect | Firewall, mất route hoặc peer không hoàn tất bắt tay trong timeout |
| `NoRouteToHostException` | Network routing | Sai route, mạng không reachable hoặc policy liên quan |
| TLS handshake/hostname error | TLS sau connect | Chứng chỉ, trust, SNI, hostname, thời gian hệ thống |
| Có thể connect bằng IP nhưng không bằng hostname | DNS hoặc IPv4/IPv6 selection | Kiểm tra A/AAAA, resolver và địa chỉ đã chọn |
| Client ngoài container không reach được | Namespace/NAT/firewall | Xem bind interface bên trong, publish port, Service và policy |
| Connect thành công nhưng không phản hồi | Giao thức/handler | Framing, codec, event loop blocking, backpressure và downstream |

Một điểm cần nhớ: **DNS query timeout không tự động là TCP connect timeout**. Đặt `CONNECT_TIMEOUT_MILLIS` không thay cho deadline toàn bộ giao dịch. Khi cần SLA, theo dõi thời gian từng chặng riêng rồi đặt timeout end-to-end.

### Khi nào đọc được localAddress/remoteAddress?

Các giá trị địa chỉ trên channel có thể chưa đầy đủ trước khi bind/connect hoàn tất. Đừng log hoặc đưa vào nghiệp vụ như endpoint đã xác nhận ngay tại thời điểm mới xây `Bootstrap`. Hãy đọc sau khi `ChannelFuture` thành công hoặc tại sự kiện lifecycle phù hợp.

## 15. Test và checklist vận hành

### 15.1. Bài kiểm thử TCP trên cùng máy

1. Khởi động server bind `127.0.0.1:0`, đọc lại cổng thực.
2. Kết nối client `127.0.0.1:<allocatedPort>`.
3. Gửi một dòng bị chia thành nhiều lần ghi; xác nhận decoder chỉ phát một message và phản hồi đúng.
4. Xác nhận `localAddress()` và `remoteAddress()` hai phía tương ứng với cặp endpoint TCP.
5. Đóng client/server và shutdown event loop groups, xác nhận không rò rỉ thread/socket.

### 15.2. Ma trận reachability

| Server bind | Client sử dụng | Điều cần xác nhận |
| --- | --- | --- |
| `127.0.0.1:9000` | Cùng host tới `127.0.0.1:9000` | Kết nối local thành công |
| `127.0.0.1:9000` | Máy khác tới IP LAN | Không kỳ vọng listener loopback nhận kết nối qua LAN |
| `0.0.0.0:9000` | Cùng host tới `127.0.0.1:9000` | Hoạt động với IPv4 loopback |
| `0.0.0.0:9000` | Máy khác tới IP LAN | Phụ thuộc firewall/routing và quyền truy cập |
| `::1:9000` | Cùng host tới IPv6 `::1` | Xác nhận IPv6 loopback có sẵn |
| Container bind `0.0.0.0:9000` | Host tới port được publish | Kiểm tra port mapping và namespace |
| Pod bind `0.0.0.0:9000` | Pod khác tới Service DNS | Kiểm tra service name/port, endpoint và policy |

### 15.3. Tách kiểm thử pipeline khỏi kiểm thử mạng

`EmbeddedChannel` phù hợp kiểm thử codec, `ChannelHandler`, framing, `ByteBuf` ownership hoặc logic inbound/outbound mà **không mở socket**. Nhưng nó **không thể chứng minh** server đã bind đúng interface, DNS trả về IP gì hay firewall cho phép kết nối hay không.

Cần dùng integration test có socket thật (TCP/UDP) và kiểm thử trong container/cluster đích cho các tình huống đó. Các bài test DNS có thể dùng resolver giả lập hoặc server DNS nội bộ kiểm soát được; không nên phụ thuộc hoàn toàn vào DNS công khai khi chạy unit test.

### 15.4. Quan sát tối thiểu khi triển khai

Log/metrics nên ghi lại:

- Địa chỉ bind thực tế sau khi listener mở thành công; cổng được cấp nếu bind `0`.
- Địa chỉ remote được chọn sau khi resolve/connect; thời gian phân giải DNS, thời gian connect và nguyên nhân lỗi.
- Số kết nối active, số lần reconnect, thời gian handshake TLS và kết quả xác thực hostname.
- Event loop latency, tỷ lệ lỗi decoder, write buffer watermarks, `isWritable()` và số byte ghi chờ.
- Môi trường mạng: host/container/pod, protocol IPv4/IPv6, route/firewall ở phạm vi có thể quan sát.

Tránh log payload nhạy cảm và không dùng IP nguồn như bằng chứng danh tính khi đường kết nối có proxy không được xác thực.

## 16. Những nhầm lẫn phổ biến

**Nhầm 1 — Bind `0.0.0.0` rồi bảo client kết nối `0.0.0.0`.** Địa chỉ wildcard dùng để bind, không phải remote destination có thể định tuyến hợp lệ. Client phải dùng IP hoặc hostname thực tế.

**Nhầm 2 — Bind `localhost` tương đương bind mọi interface.** `localhost` thường trỏ tới loopback; nó không tự mở cổng cho máy khác.

**Nhầm 3 — Server có hostname public thì bind được vào hostname đó.** IP của tên public có thể thuộc load balancer hoặc NAT, không phải địa chỉ cục bộ của process.

**Nhầm 4 — Bật port mapping là đủ kể cả khi server chỉ lắng nghe loopback trong container.** Cần hiểu namespace, đường NAT và interface mà listener thực sự bind.

**Nhầm 5 — `connect()` đã trả về future thì socket đã kết nối.** Future biểu diễn thao tác bất đồng bộ; phải kiểm tra hoàn tất/thành công hoặc xử lý listener.

**Nhầm 6 — Có DNS A/AAAA nghĩa là endpoint chắc chắn sẵn sàng.** DNS không kiểm tra ứng dụng có bind đúng cổng hay TLS hoạt động không.

**Nhầm 7 — `CONNECT_TIMEOUT_MILLIS` bao gồm toàn bộ DNS/TLS/RPC.** Đây không phải deadline end-to-end của giao dịch; cần thiết kế thời hạn các giai đoạn.

**Nhầm 8 — DNS thay IP sẽ chuyển connection cũ sang IP mới.** TCP connection tồn tại giữa các endpoint đã chọn; cần reconnect để đến endpoint khác.

**Nhầm 9 — Bất kỳ `remoteAddress()` nào đều là IP gốc của người dùng.** Qua proxy/NAT, địa chỉ quan sát có thể khác. Cần bảo vệ nguồn metadata forwarding.

**Nhầm 10 — Thấy IP từ DNS là có thể tắt hostname verification TLS.** DNS resolution và TLS identity là hai cơ chế khác nhau; kiểm tra chứng chỉ vẫn là bắt buộc trong kết nối bảo mật.

## 17. Câu hỏi tự kiểm tra và bài tập

1. Server bind `127.0.0.1:9000`. Vì sao client trên máy khác không thể kết nối bằng IP LAN của server dù cổng vẫn là 9000?
2. Khác biệt giữa `ServerBootstrap.bind(local)` và `Bootstrap.connect(remote, local)` là gì?
3. Nếu client không chỉ định địa chỉ local, ai chọn IP nguồn và cổng nguồn?
4. Tại sao `0.0.0.0` là địa chỉ bind hợp lý nhưng không phải remote address nên đưa vào client?
5. `InetSocketAddress.createUnresolved(host, port)` giải quyết vấn đề gì so với tạo địa chỉ hostname theo cách eager?
6. Có thể có hai bản ghi A và một bản ghi AAAA cho cùng hostname không? Điều đó ảnh hưởng việc chọn địa chỉ của client thế nào?
7. Vì sao connect thành công bằng IP nhưng thất bại bằng hostname có thể là vấn đề DNS hoặc lựa chọn IPv4/IPv6?
8. Một ứng dụng chạy trong Docker bind `0.0.0.0:9000` nhưng port mapping của host là 19000. Client ngoài host nên kết nối địa chỉ/cổng nào?
9. Khi DNS của service đổi IP, kết nối TCP đang mở có tự đổi đích không? Vì sao?
10. Địa chỉ từ `channel.remoteAddress()` có thể là địa chỉ proxy chứ không phải thiết bị gốc trong trường hợp nào?
11. Khi client kết nối tới IP do DNS trả về, TLS cần xác minh danh tính hostname nào?
12. Vì sao `EmbeddedChannel` không phải kiểm thử phù hợp để xác nhận bind trên IPv6 hoặc khả năng kết nối qua firewall?

**Bài tập thực hành:** tạo một TCP echo server dùng `ServerBootstrap` cho phép cấu hình bind address qua tham số dòng lệnh; thử `127.0.0.1`, `0.0.0.0` và bind port `0`. Tạo client dùng `Bootstrap`, log local/remote endpoint; thêm một nhánh connect qua hostname chưa resolve với `DnsAddressResolverGroup`. Đo thời gian DNS và TCP connect riêng, kiểm thử trong Docker với port mapping, rồi bổ sung một integration test xác minh hành vi IPv4/IPv6 của môi trường đang dùng.

## 18. Ghi nhớ

Trong Netty, **bind xác định socket cục bộ, connect xác định đích kết nối, còn DNS biến hostname thành địa chỉ IP**. `ServerBootstrap` thường bind server channel; `Bootstrap` thường connect TCP client hoặc bind UDP endpoint. Chọn `127.0.0.1` để giới hạn loopback, `0.0.0.0` cho IPv4 wildcard và IP interface cụ thể khi cần kiểm soát phạm vi; **đừng dùng wildcard làm địa chỉ đích**. Khi connect theo hostname, quản lý quá trình phân giải, IPv4/IPv6, cache, timeout và retry. Trong môi trường container/Kubernetes cần phân biệt địa chỉ socket nội bộ với địa chỉ dịch vụ client nhìn thấy; với TLS vẫn phải xác minh đúng tên dịch vụ. Một bootstrap được cấu hình đúng chỉ là bước đầu: pipeline, framing TCP/UDP, `ByteBuf`, event loop và backpressure tiếp tục quyết định tính đúng đắn và độ ổn định của ứng dụng.
