# Phân giải DNS và quản lý vòng đời resolver

> **Chương:** TCP client  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; thực hành quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Khi client TCP gọi `connect("api.example.net", 443)`, hệ thống không thể gửi packet đến tên miền ở tầng IP. Nó cần chuyển hostname thành một hoặc nhiều địa chỉ IP rồi mới thử thiết lập socket TCP. Điều này làm DNS trở thành một phần của **đường kết nối bất đồng bộ**, không đơn thuần là thao tác chuẩn bị từ lúc ứng dụng khởi động.

DNS có thể chậm, hết hạn cache, đổi địa chỉ sau failover, trả cả IPv4/IPv6 hoặc thất bại khi nameserver không phản hồi. Ngoài ra, resolver riêng của Netty có thể sở hữu kênh UDP/TCP, cache và các query chưa hoàn tất. Nếu tạo resolver liên tục, sử dụng hàm phân giải blocking trong EventLoop hoặc quên đóng resolver sau khi service ngừng hoạt động, một client tưởng như đơn giản cũng có thể bị tăng độ trễ, cạn tài nguyên và lỗi reconnect.

Bài học này giải thích **phân giải DNS trong `Bootstrap`, cách dùng `DnsAddressResolverGroup`, vòng đời resolver và EventLoop**, cùng những quyết định liên quan đến cache, timeout, retry, TLS, bảo mật và kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hostname, địa chỉ chưa phân giải và `InetSocketAddress` đã phân giải.
2. Vẽ luồng DNS → TCP connect → TLS handshake → application handshake.
3. Hiểu vai trò `Bootstrap.resolver`, `AddressResolverGroup`, `AddressResolver`, `DnsNameResolverBuilder` và `DnsAddressResolverGroup`.
4. Cấu hình phân giải DNS bất đồng bộ mà không block EventLoop.
5. Chọn owner và vòng đời phù hợp cho một resolver group dùng chung nhiều kết nối.
6. Hiểu cache TTL, negative TTL, DNS query timeout và IP family preference.
7. Phân biệt lỗi DNS với lỗi TCP connect, TLS và application protocol.
8. Thiết kế retry, reconnect và DNS freshness không gây reconnect storm.
9. Xử lý nhiều địa chỉ A/AAAA và không nhầm lựa chọn địa chỉ với Happy Eyeballs.
10. Quản lý hostname khi dùng TLS, kiểm tra certificate và phòng vệ SSRF/DNS rebinding.
11. Kiểm thử handler bằng `EmbeddedChannel` và DNS thực bằng fixture có kiểm soát.
12. Biết các bước shutdown để không giữ sót DNS Channel, query và EventLoop.

## 2. Đường đi từ hostname đến kết nối TCP

Ví dụ một client muốn kết nối tới `orders.internal.example:8443`:

```mermaid
flowchart LR
    H["Hostname + port"] --> D["DNS resolution"]
    D --> I["IP address candidate"]
    I --> C["TCP connect"]
    C --> T["TLS handshake nếu có"]
    T --> P["Application ready / request-response"]
```

Cần phân biệt ba kết quả:

| Pha | Thành công nghĩa là gì? | Chưa bảo đảm điều gì? |
| --- | --- | --- |
| DNS | Lấy được địa chỉ tương ứng với tên theo resolver | TCP port có mở, IP reachable |
| TCP connect | Hoàn tất connect tới một địa chỉ/port | TLS/certificate và protocol ứng dụng hợp lệ |
| TLS handshake | Thiết lập kênh TLS và kiểm tra theo chính sách | Server đã xử lý request nghiệp vụ |
| Application readiness | Hoàn thành handshake/request ban đầu theo protocol | Những request tương lai đều sẽ thành công |

**DNS success không đồng nghĩa TCP success.** DNS có thể trả IP đúng nhưng server đã đóng port. Ngược lại, TCP socket có thể kết nối được tới IP nhưng chứng chỉ TLS không khớp hostname.

### Một lần connect không phải một lần lookup mới bắt buộc

Nếu hostname đã nằm trong DNS cache hợp lệ, resolver có thể không gửi query mạng mới. Nếu ứng dụng đã có một `InetSocketAddress` resolved thì đường kết nối có thể bỏ qua lookup. Vì vậy metric `connect attempts` và `DNS network queries` không nhất thiết có cùng số lượng.

## 3. Hostname, InetAddress và InetSocketAddress

Java/Netty thường làm việc với các kiểu:

- `String`: hostname hoặc IP literal từ cấu hình.
- `InetAddress`: địa chỉ IP đã được biểu diễn dưới dạng object.
- `InetSocketAddress`: địa chỉ host/IP cộng port; có thể chưa được resolve.
- `SocketAddress`: lớp cha cho địa chỉ của các transport.

### Tạo unresolved address mà không lookup

```java
String host = "api.example.net";
int port = 443;

InetSocketAddress remote =
    InetSocketAddress.createUnresolved(host, port);

assert remote.isUnresolved();
```

`createUnresolved` giữ nguyên hostname và port để resolver được chỉ định giải quyết sau. Nó không tự thực hiện DNS lookup khi tạo object.

### Một constructor dễ gây hiểu nhầm

```java
// Có thể dùng cơ chế phân giải tên của JDK khi khởi tạo.
InetSocketAddress remote =
    new InetSocketAddress("api.example.net", 443);
```

Không tạo object kiểu này trong callback EventLoop nếu mục tiêu là bảo đảm không có lookup blocking. Với Netty, ưu tiên `InetSocketAddress.createUnresolved` hoặc gọi `Bootstrap.connect(String,int)` khi đã cấu hình resolver thích hợp.

### Đừng nhầm IP literal với hostname

Nếu cấu hình là `192.0.2.10`, ứng dụng có thể không cần DNS. Tuy nhiên, với TLS, hostname đích phục vụ SNI/hostname verification có thể khác địa chỉ IP được dùng để định tuyến. Việc phân giải IP không cho phép bỏ qua kiểm tra chứng chỉ.

## 4. Bootstrap.connect và resolver

`Bootstrap` là entry point cho TCP client Netty 4.x:

```java
Bootstrap bootstrap = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .handler(channelInitializer);

ChannelFuture future = bootstrap.connect("api.example.net", 443);
```

`Bootstrap.connect(String,int)` của Netty 4.1 xây địa chỉ chưa phân giải và thực hiện đường `resolve-and-connect`. Khi cần một chính sách DNS riêng, đăng ký:

```java
bootstrap.resolver(addressResolverGroup);
```

`AddressResolverGroup` được Netty hỏi khi remote address chưa resolved; kết quả được dùng cho TCP connection attempt.

### Nếu muốn dùng địa chỉ đã resolved

Ứng dụng cũng có thể thực hiện lookup qua resolver, chọn `InetSocketAddress` đã resolved rồi gọi `bootstrap.connect(chosen)`. Cách này cần thiết khi phải lọc địa chỉ theo chính sách bảo mật hoặc tự điều phối IPv4/IPv6 fallback. Đừng resolve một lần để kiểm tra rồi để Bootstrap **resolve tên lần hai** vì kết quả mới có thể khác.

### disableResolver không biến tên thành IP

`bootstrap.disableResolver()` tắt cơ chế resolve tự động. Nó chỉ hợp lý khi caller truyền địa chỉ có thể sử dụng trực tiếp ở transport hoặc tự quản lý resolution. Không dùng nó như “tối ưu” cho một unresolved hostname.

## 5. Các abstraction của Netty resolver

| API | Vai trò |
| --- | --- |
| `AddressResolverGroup<T>` | Tạo, tái sử dụng và đóng resolver cho các EventExecutor |
| `AddressResolver<InetSocketAddress>` | Trả future cho `resolve` hoặc `resolveAll` một socket address |
| `NameResolver<InetAddress>` | Phân giải hostname thành IP |
| `DnsAddressResolverGroup` | Group dùng resolver DNS của Netty |
| `DnsNameResolver` | DNS resolver cụ thể với query/cache/transport |
| `DnsNameResolverBuilder` | Cấu hình DNS socket, timeout, TTL, family và nameserver |
| `DefaultAddressResolverGroup` | Cơ chế resolver mặc định trên JDK |
| `NoopAddressResolverGroup` | Không phân giải; dành cho trường hợp địa chỉ đã được xử lý |

Theo API Netty, `AddressResolverGroup.getResolver(EventExecutor)` cung cấp một resolver tương ứng executor đó; lần gọi sau trên cùng executor có thể tái sử dụng resolver. Group có phương thức `close()` để đóng những resolver đã tạo.

### DefaultNameResolver có thể blocking

`DefaultNameResolver` dùng name lookup của JDK và tài liệu API Netty ghi rõ đây là **blocking lookup từ thread gọi**. Vì thế việc `Bootstrap.connect` trả về `ChannelFuture` không tự bảo đảm mọi cách giải quyết DNS bên dưới đều non-blocking.

Khi cần đảm bảo DNS đi theo thiết kế bất đồng bộ phù hợp Netty EventLoop, hãy dùng `DnsAddressResolverGroup` hoặc một implementation resolver asynchronous được kiểm chứng.

## 6. DNS async và hai loại future khác nhau

```java
// Nếu trực tiếp thao tác resolver:
Future<InetSocketAddress> resolveFuture =
    resolver.resolve(unresolvedAddress);

// Khi sử dụng Bootstrap để kết nối:
ChannelFuture connectFuture =
    bootstrap.connect(unresolvedAddress);
```

- `Future<InetSocketAddress>` cho biết **resolution** đã thành công/thất bại.
- `ChannelFuture` trả từ connect phản ánh **TCP connection attempt**, có thể bao gồm bước resolution trước khi connect.
- `SslHandler.handshakeFuture()` phản ánh **TLS handshake** và chính sách chứng chỉ.
- Future của request ứng dụng phản ánh một tầng khác, ví dụ response có request ID tương ứng.

Đừng gộp các future này thành một metric hay dùng kết quả của pha trước để kết luận pha sau thành công.

### Listener thay vì chờ đồng bộ

```java
ChannelFuture future =
    bootstrap.connect("api.example.net", 443);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel connected = result.channel();
        // TCP connect thành công: tiếp tục TLS/application.
    } else {
        Throwable cause = result.cause();
        // Ghi metric lỗi connect, retry có hạn mức.
    }
});
```

Listener chạy ngắn và không blocking. Không gọi `sync()`, `await()` hoặc `Future.get()` từ I/O EventLoop; nếu cần chờ một client demo không thoát sớm, hãy chờ trên `main` hoặc thread quản lý lifecycle.

## 7. Tạo DnsAddressResolverGroup với builder

Ví dụ Netty 4.1.x:

```java
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.resolver.ResolvedAddressTypes;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;

DnsNameResolverBuilder options = new DnsNameResolverBuilder()
    .datagramChannelType(NioDatagramChannel.class)
    .socketChannelType(NioSocketChannel.class)
    .queryTimeoutMillis(2000)
    .ttl(0, 60)
    .negativeTtl(5)
    .resolvedAddressTypes(ResolvedAddressTypes.IPV4_PREFERRED);

DnsAddressResolverGroup dnsGroup =
    new DnsAddressResolverGroup(options);
```

Diễn giải:

- `datagramChannelType`: UDP Channel để gửi DNS query. Một số bản Netty 4.1 cũ dùng tên API `channelType`.
- `socketChannelType`: TCP fallback **tới DNS server** khi cần, không phải kết nối TCP tới ứng dụng.
- `queryTimeoutMillis(2000)`: timeout từng DNS query theo resolver; không phải tổng deadline của toàn bộ connect.
- `ttl(0,60)`: clamp TTL positive answer về khoảng 0–60 giây; không ép mọi answer luôn tồn tại 60 giây.
- `negativeTtl(5)`: thời gian cache một số kết quả resolution thất bại.
- `IPV4_PREFERRED`: ưu tiên IPv4 theo policy; không đồng nghĩa mọi IPv6 bị loại hoặc mỗi kết nối sẽ thử tất cả địa chỉ.

Các số trong ví dụ là lựa chọn minh họa. Cần đo DNS latency, cache hit/miss, failover latency và nhu cầu dual-stack trước khi áp dụng trong production.

### Vì sao không gọi options.build() trực tiếp?

`DnsNameResolverBuilder.build()` để tạo riêng `DnsNameResolver` yêu cầu EventLoop cụ thể. Khi dùng `DnsAddressResolverGroup(options)`, group sẽ gắn builder phù hợp với EventLoop của resolver được tạo. Đừng cấu hình một EventLoop tùy ý trong builder dùng chung trừ khi bạn thực sự cần và hiểu ảnh hưởng đó.

## 8. Ví dụ TCP client Netty 4.x hoàn chỉnh

Đây là client nhận hostname/port từ command-line và nói chuyện theo giao thức dòng. Khi Channel active, client gửi `PING\n`, chờ một dòng response rồi đóng. Điểm nhấn là **resolver group sống xuyên suốt kết nối** và được đóng cùng service, không được tạo ở từng handler.

**File ví dụ:** `DnsTcpClient.java`. Cần Netty 4.x với DNS resolver module và Java 8+.

```java
import io.netty.bootstrap.Bootstrap;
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
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.resolver.ResolvedAddressTypes;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class DnsTcpClient {
    private static final int MAX_LINE_BYTES = 4096;

    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "localhost";
        int port = args.length > 1
            ? Integer.parseInt(args[1]) : 9000;

        EventLoopGroup ioGroup = new NioEventLoopGroup(1);
        DnsAddressResolverGroup dnsGroup =
            new DnsAddressResolverGroup(
                new DnsNameResolverBuilder()
                    .datagramChannelType(NioDatagramChannel.class)
                    .socketChannelType(NioSocketChannel.class)
                    .queryTimeoutMillis(2000)
                    .ttl(0, 60)
                    .negativeTtl(5)
                    .resolvedAddressTypes(
                        ResolvedAddressTypes.IPV4_PREFERRED));

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(ioGroup)
                .channel(NioSocketChannel.class)
                .resolver(dnsGroup)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("frame",
                              new LineBasedFrameDecoder(MAX_LINE_BYTES))
                          .addLast("decoder",
                              new StringDecoder(StandardCharsets.UTF_8))
                          .addLast("encoder",
                              new StringEncoder(StandardCharsets.UTF_8))
                          .addLast("business", new ProbeHandler());
                    }
                });

            // Không thực hiện JDK lookup tại constructor này.
            InetSocketAddress target =
                InetSocketAddress.createUnresolved(host, port);

            ChannelFuture connectFuture = bootstrap.connect(target);
            connectFuture.addListener((ChannelFutureListener) future -> {
                if (future.isSuccess()) {
                    System.out.println("TCP connected: " +
                        future.channel().remoteAddress());
                } else {
                    System.err.println("Connect failed: " + future.cause());
                    future.channel().close();
                }
            });

            // Main thread của demo chờ tới khi Channel đóng.
            // Không đặt sync() trong Netty EventLoop callback.
            connectFuture.channel().closeFuture().sync();
        } finally {
            // Không còn tạo connect/query mới; owner đóng group.
            dnsGroup.close();
            ioGroup.shutdownGracefully().sync();
        }
    }

    static final class ProbeHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.writeAndFlush("PING\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            System.out.println("Received: " + line);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }
}
```

### Phân tích vòng đời ví dụ

1. `main` tạo EventLoopGroup và DNS resolver group, cả hai có owner rõ.
2. `Bootstrap.resolver(dnsGroup)` gắn DNS async vào các connect với unresolved address.
3. `createUnresolved(host,port)` giữ hostname để giải quyết sau.
4. `connectFuture` đại diện connect attempt; callback chỉ ghi log/trạng thái.
5. Sau khi TCP active, `ProbeHandler` gửi `PING\n` qua `StringEncoder` theo chiều outbound ngược pipeline.
6. `LineBasedFrameDecoder` đảm bảo response đủ một dòng mới chuyển xuống `StringDecoder` và handler nghiệp vụ.
7. Khi response đến, Channel đóng.
8. Thread `main` ra khỏi `closeFuture().sync()`, `finally` đóng dnsGroup, rồi shutdown ioGroup.

### Giới hạn của demo

- Chưa có deadline chờ `PONG`; một server không trả response có thể làm demo chờ vô hạn. Production cần `ReadTimeoutHandler` hoặc application request deadline.
- Không tự retry kết nối.
- `localhost` có thể đến từ hosts file/loopback, không nhất thiết tạo DNS query tới nameserver ngoài.
- Demo không có TLS; nếu thêm TLS cần kiểm tra SNI/hostname verification.
- Với nhiều Channel đang mở, không được đóng dnsGroup chỉ vì một Channel đóng.

## 9. Ownership: resolver group phải sống bao lâu?

Một thiết kế đúng:

```text
TcpClientService (owner)
   ├── EventLoopGroup
   │     ├── EventLoop A
   │     └── EventLoop B
   ├── DnsAddressResolverGroup
   │     ├── Resolver A
   │     └── Resolver B
   └── Bootstrap(s) dùng group trên
         ├── Channel 1
         ├── Channel 2
         └── Connect attempt 3
```

Group quản lý resolver instances theo EventExecutor. Những instance này có thể sở hữu kênh DNS, state truy vấn và cache; lifecycle phải dài ít nhất bằng thời gian có DNS work đang dùng chúng.

### Quy tắc owner

- **Service/application tạo resolver group** → service/application chịu trách nhiệm `close()`.
- **Bootstrap được truyền group** → Bootstrap dùng group, không thay owner của group.
- **Một Channel riêng lẻ đóng** → không được tự động đóng group dùng chung.
- **Đóng group** → không tái sử dụng group ấy cho service kết nối mới.
- **Resolver lấy từ getResolver** → không tự đóng resolver con nếu group còn được dùng.

### Vì sao không tạo group mỗi request?

Nếu code tạo group khi gửi từng request, nó có thể tạo DNS socket, cache, timer và resource riêng cho mỗi lần. Điều này làm tăng query volume, khiến cache không phát huy tác dụng, khó shutdown và dễ bỏ quên `close()`.

Tạo group theo vòng đời **client instance/service**, tái sử dụng qua nhiều `Bootstrap.connect`; khi service restart với EventLoopGroup mới, tạo group mới phù hợp.

## 10. Shutdown an toàn theo thứ tự

Một trình tự phù hợp khi dừng TCP client service:

1. Đánh dấu trạng thái `stopping` để từ chối request/connect mới.
2. Ngừng retry timers, health check tạo kết nối và nguồn request.
3. Fail/cancel application requests còn pending; đóng các Channel đang mở theo deadline.
4. Chờ/hủy các connect attempts và DNS queries đang in-flight theo chính sách bounded.
5. Gọi `dnsGroup.close()` để giải phóng các resolver/kênh DNS do group quản lý.
6. Gọi `ioGroup.shutdownGracefully()` và đợi kết thúc **trên lifecycle thread**, không chặn EventLoop.
7. Đóng những worker pools/resource khác nếu ứng dụng có và cleanup ByteBuf theo ownership.

**Đóng resolver group trước khi EventLoopGroup bị shutdown hoàn toàn** giúp các resource/callback DNS còn executor để hoàn tất cleanup. Nhưng đóng quá sớm khi vẫn còn client cố gắng resolve cũng gây lỗi. Ownership phải đồng bộ với chính sách stop-new-work.

### Cần một owner duy nhất

Nếu nhiều Bootstrap cùng dùng `dnsGroup`, một Bootstrap không được tự đóng group khi nó hoàn thành connect. Để service manager đóng đúng lúc, có thể lưu group trong field của component được tạo bằng dependency injection, và dùng lifecycle hook của component để gọi `close()`.

Không gắn `dnsGroup.close()` vào `channelInactive` của từng Channel, vì mỗi Channel có thể kết thúc bình thường trong khi application vẫn cần phân giải cho connection mới.

## 11. DNS cache: positive TTL và negative TTL

Resolver thường lưu kết quả trong cache để giảm số DNS queries và latency.

### Positive cache

Ví dụ `api.example.net` có A record với TTL 30 giây. Với `ttl(0,60)`, TTL hiệu lực có thể theo TTL server (30 giây), không tự trở thành 60 giây.

`DnsNameResolverBuilder.ttl(minTtl,maxTtl)` cho phép clamp TTL trong một khoảng. Giá trị này ảnh hưởng độ tươi của địa chỉ mà **lần resolve mới** nhìn thấy, không làm một socket đã connect tự đổi IP.

### Negative cache

Khi một lookup không tìm được đáp án hợp lệ hoặc gặp lỗi được resolver cache theo policy, `negativeTtl(seconds)` quyết định thời gian giữ failure. Negative TTL quá dài có thể kéo dài sự cố sau khi record được bổ sung hoặc nameserver phục hồi.

Không đánh đồng mọi lỗi DNS: NXDOMAIN (tên không tồn tại), SERVFAIL và query timeout có ý nghĩa vận hành khác nhau, dù có thể cùng biểu hiện bằng future failure.

### TTL vs connection lifetime

```text
t=0s    DNS: service → IP A
t=1s    TCP connection C1 tới IP A
t=30s   TTL hết, DNS có thể trả IP B
t=31s   TCP connection C2 mới tới IP B
t=32s   C1 vẫn nối IP A nếu chưa đóng
```

**TTL hết không chuyển socket C1 sang IP B.** Connection pool cần age/health/rotation policy để đưa traffic dần sang IP mới nếu đó là yêu cầu của hệ thống.

| Cấu hình | Điểm tốt | Đánh đổi |
| --- | --- | --- |
| TTL ngắn | Dễ phát hiện thay đổi record hơn | Tăng DNS query volume |
| TTL dài | Ít queries, latency DNS thấp | Có nguy cơ stale address |
| Negative TTL ngắn | Khôi phục nhanh hơn sau lỗi tạm thời | Có thể hỏi lại lỗi nhiều lần |
| Cache tắt | Có thể lấy kết quả mới mỗi lookup | Dễ tăng tải và latency |

Không ép `ttl(0,0)` cho toàn bộ production chỉ để làm mới IP: nếu nhiều client reconnect cùng lúc, DNS có thể bị quá tải.

## 12. Ba timeout cần phân biệt

| Pha | Công cụ | Phạm vi |
| --- | --- | --- |
| DNS query | `queryTimeoutMillis` của DNS builder | Từng query theo resolver |
| TCP connect | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | TCP connection attempt |
| Tổng kết nối | Deadline do ứng dụng quản lý | DNS + TCP + TLS + application handshake |

Không giả định `CONNECT_TIMEOUT_MILLIS=3000` nghĩa là resolver phải xong trong 3 giây. Một lookup có thể gồm nhiều queries/search domains/candidate types; query timeout khác tổng lookup deadline.

### Deadline end-to-end

Nếu yêu cầu “client ready trong 5 giây”, hãy tính deadline monotonic:

```java
long deadlineNanos = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(5);

long remainingNanos =
    deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    // Fail attempt, cleanup pending.
}
```

Ở mỗi pha, áp dụng phần thời gian còn lại thay vì bắt đầu lại budget đầy đủ. Cũng cần hủy/cleanup attempts thua hoặc hết hạn; timeout không có nghĩa kết quả đến muộn sẽ tự biến mất khỏi tất cả các callback.

### Retry khác timeout

Một query timeout chưa chắc mọi nameserver/IP đều không hoạt động. Retry có thể cần thiết nhưng phải có backoff, jitter và giới hạn tổng attempts/deadline. Không retry theo vòng lặp tight trên EventLoop hoặc gọi `Thread.sleep` trong callback.

## 13. Phân giải thủ công với AddressResolver.resolveAll

Nếu muốn quan sát DNS riêng hoặc thử nhiều IP, sử dụng resolver trực tiếp:

```java
import io.netty.channel.EventLoop;
import io.netty.resolver.AddressResolver;
import io.netty.util.concurrent.Future;

import java.net.InetSocketAddress;
import java.util.List;

EventLoop loop = ioGroup.next();
AddressResolver<InetSocketAddress> resolver =
    dnsGroup.getResolver(loop);

InetSocketAddress unresolved =
    InetSocketAddress.createUnresolved("api.example.net", 443);

Future<List<InetSocketAddress>> candidates =
    resolver.resolveAll(unresolved);

candidates.addListener(done -> {
    if (done.isSuccess()) {
        List<InetSocketAddress> addresses = candidates.getNow();
        // Chọn IP/đường connect, áp dụng deadline và
        // backpressure, không block trong listener.
    } else {
        Throwable error = candidates.cause();
        // Báo DNS failure, không tạo TCP connect tới IP giả.
    }
});
```

`resolveAll` trả **danh sách địa chỉ**, không tự thử TCP đến từng IP. Nếu mục tiêu chỉ là kết nối một endpoint thông thường, để `Bootstrap.connect(unresolved)` tự đi qua resolver sẽ ngắn và dễ duy trì hơn.

### Không đóng resolver con

`dnsGroup.getResolver(loop)` trả resolver mà group sở hữu. Nếu bạn gọi `resolver.close()` riêng trong khi Bootstrap khác còn cần group, các lookup của cùng executor có thể bị ảnh hưởng. Owner service nên đóng **cả group** ở shutdown.

## 14. IPv4, IPv6 và Happy Eyeballs

Một tên miền có thể có cả:

```text
api.example.net A     → 192.0.2.10
api.example.net AAAA  → 2001:db8::10
```

Các policy như `ResolvedAddressTypes.IPV4_ONLY`, `IPV6_ONLY`, `IPV4_PREFERRED` và `IPV6_PREFERRED` có thể được dùng theo môi trường. Nhưng một family được ưu tiên không nhất thiết reachable.

**`IPV4_PREFERRED` không phải tự động Happy Eyeballs.** Không được kết luận rằng mỗi `Bootstrap.connect(host,port)` sẽ thử tất cả IP khi địa chỉ đầu tiên thất bại. Khi phải có fallback hoặc racing giữa IPv4/IPv6, application cần dial strategy có giới hạn.

### Dial strategy mẫu

```text
1. resolveAll(host)
2. lọc địa chỉ theo security/route policy
3. xếp các ứng viên IPv4/IPv6
4. thử connect với deadline chung
5. thất bại → thử ứng viên khác hoặc thử song song có giới hạn
6. thành công → đóng/cancel attempts còn lại
7. hết budget → fail caller và dọn mọi Channel pending
```

Đối với nhiều A/AAAA records, lựa chọn theo round-robin hoặc health-aware cần metric. Không dùng một kết quả DNS đơn lẻ làm bằng chứng rằng cả service đã down.

## 15. DNS rotation, reconnect và connection pool

DNS thường được dùng cho failover hoặc cân bằng tải. Khi records đổi:

- Connection mới có thể chọn IP mới khi resolver trả đáp án mới.
- Connection cũ vẫn có IP remote ban đầu.
- Pool cần timeout/health/maximum age hoặc policy tái tạo connection.
- Không nhất thiết đóng toàn bộ connections đúng lúc TTL hết; có thể tạo đột biến reconnect.

### Tránh reconnect storm

Khi DNS server chậm hoặc tất cả IP bị lỗi, retry liên tục ở hàng nghìn clients có thể làm sự cố nghiêm trọng hơn. Áp dụng:

- Exponential backoff có jitter;
- Giới hạn số connect in-flight theo client/process;
- Deadline cho mỗi dial và giới hạn tổng retry;
- Circuit breaker khi lỗi kéo dài;
- Có thể tái dùng kết quả cache hợp lệ thay vì query lại không kiểm soát;
- Giám sát cache/lookup/connection rates.

### Chính sách reconnect không phụ thuộc vào một future cũ

Khi một `ChannelFuture` connect thất bại, hãy tạo connect attempt mới theo retry policy. Đừng cố reuse một Channel đã failed như thể nó tự hồi phục. Nếu dùng shared `Bootstrap`, không tạo thêm handler có state và chia sẻ sai giữa các Channel.

## 16. Đường lỗi: DNS khác TCP/TLS/application

| Triệu chứng | Nguyên nhân khả dĩ | Tầng điều tra |
| --- | --- | --- |
| Unknown host / NXDOMAIN | Tên sai, không có record | DNS |
| SERVFAIL / DNS query timeout | Nameserver hoặc đường mạng DNS lỗi | DNS |
| IP đã resolve, connection refused | Server không listen port | TCP |
| IP đã resolve, connect timeout | Route/firewall/peer | TCP |
| TCP thành công, TLS certificate invalid | Trust/hostname mismatch | TLS |
| TLS handshake timeout | Kết nối TLS không tiến triển | TLS |
| TCP/TLS thành công, không có PONG | Protocol framing/logic ứng dụng | Application |
| Chỉ lỗi sau service failover | Cache IP stale/connection pool | DNS + pool |
| Chỉ lỗi khi tải cao | DNS socket, EventLoop blocking, rate/queue | Runtime/resource |

Nên tách metric `dns.lookup.duration`, `tcp.connect.duration`, `tls.handshake.duration`, `application.response.duration`. Một event như DNS answer stale không phải lỗi `ByteBuf` hay `ChannelPipeline`.

### Đừng giấu nguyên nhân

Một log `Connection failed` chung chung không cho biết đang lỗi ở DNS, TCP hay TLS. Ghi exception class/cause, hostname service, địa chỉ đã chọn nếu hợp lệ, thời lượng từng pha và trạng thái retry. Tuy nhiên không dump payload nhạy cảm.

## 17. TLS và hostname: không dùng IP để thay tên dịch vụ

DNS trả IP để socket định tuyến, nhưng TLS SNI và kiểm tra certificate thường dùng hostname ban đầu. Nếu client đi tới `api.example.net` nhưng DNS trả `203.0.113.10`, certificate có thể hợp lệ cho `api.example.net` mà không hợp lệ cho IP literal.

Một snippet minh họa:

```java
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

// sslContext đã được tạo với trust policy thích hợp.
// hostname giữ nguyên từ cấu hình dịch vụ.
SslHandler sslHandler = sslContext.newHandler(
    channel.alloc(), hostname, port);

SSLParameters sslParams =
    sslHandler.engine().getSSLParameters();
sslParams.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(sslParams);

channel.pipeline().addFirst("tls", sslHandler);
```

Đoạn code minh họa, giả định `sslContext`, `channel`, `hostname` và `port` có sẵn. API/provider TLS có thể khác nhau; cần kiểm tra hostname verification, SNI, trust store và thứ tự pipeline thật của ứng dụng.

Không bỏ TLS verification để xử lý lỗi DNS. Cần phân biệt lỗi DNS với lỗi certificate.

## 18. DNS rebinding và SSRF

Nếu hostname do user cung cấp, DNS có thể trả một IP thuộc vùng nội bộ hoặc đổi IP sau lần kiểm tra đầu. Đây là vấn đề an toàn quan trọng với TCP client có quyền truy cập mạng private.

```text
user-supplied hostname
      ↓ lookup #1
203.0.113.10 (được cho phép)
      ↓ lookup #2 sau TTL
127.0.0.1 / 10.0.0.5 / 169.254.169.254 (nhạy cảm)
```

### Phòng vệ

- Ưu tiên allowlist hostname/service do ứng dụng quản lý.
- Khi cho phép hostname không tin cậy, kiểm tra **địa chỉ IP cuối cùng** mà socket sẽ connect: loopback, link-local, private, multicast, địa chỉ đặc biệt và IPv6 equivalents theo chính sách.
- Phân giải rồi kiểm tra **mọi IP ứng viên**; không chỉ kiểm tra chuỗi hostname.
- Sau khi chọn một IP được phép, connect tới **đúng địa chỉ đã kiểm tra**, tránh time-of-check/time-of-use do resolve lại.
- Theo dõi redirect/CNAME, thay đổi DNS và scope tenant.
- Vẫn giữ hostname gốc cho TLS identity; kiểm tra IP không thay thế TLS auth.
- Không coi request ID hoặc DNS cache là cơ chế chống SSRF.

Quy tắc cụ thể phụ thuộc threat model, mạng nội bộ và các địa chỉ được ứng dụng thực sự phép kết nối. Một bộ lọc “chỉ chặn 127.0.0.1” là chưa đủ.

## 19. DNS server và môi trường triển khai

Kết quả resolver có thể phụ thuộc vào:

- DNS server trong OS/container/network;
- hosts file;
- search domain và `ndots`;
- split-horizon DNS trong doanh nghiệp;
- IPv4/IPv6 policy và route;
- recursive DNS cache upstream;
- Kubernetes service discovery hoặc service mesh.

Một hostname ngắn như `orders` có thể hợp lệ trong một namespace Kubernetes nhưng không có nghĩa ở môi trường khác. Đừng áp dụng cùng `searchDomains`/`ndots` cho mọi môi trường mà không kiểm thử.

### Nameserver provider

`DnsNameResolverBuilder.nameServerProvider(...)` cho phép chỉ định nguồn DNS servers. Chỉ dùng khi cần theo chính sách doanh nghiệp hoặc test fixture. Hard-code public DNS có thể không resolve tên nội bộ, gây vấn đề riêng tư hoặc vi phạm cấu hình mạng.

### DNS qua UDP/TCP không phải application TCP

Resolver thường hỏi DNS bằng UDP, với TCP fallback khi có điều kiện thích hợp và đã cấu hình. Kênh TCP trong DNS resolver nối tới **DNS server**, không phải socket application mở tới `api.example.net:443`. Nó không có nghĩa DNS-over-TLS/HTTPS chỉ vì application pipeline có `SslHandler`.

## 20. Kiểm thử nào nên dùng EmbeddedChannel?

`EmbeddedChannel` chạy pipeline handler trong bộ nhớ nhưng **không tự chạy DNS lookup thực**. Nó phù hợp để xác minh protocol và lifecycle handler sau khi connect, không thể thay thế resolver integration test.

Các trường hợp hợp lý:

- Khi Channel active, handler gửi `PING\n` qua `StringEncoder`.
- Khi bytes response bị chia mảnh, `LineBasedFrameDecoder` chỉ phát một dòng hoàn chỉnh.
- Khi nhận response, handler đóng Channel.
- Handler không tự release nhầm `ByteBuf` đã được decoder xử lý.
- Handler không block trong `channelActive` hoặc `channelRead0`.

Các trường hợp phải có DNS fixture/integration:

- A/AAAA, NXDOMAIN, SERVFAIL, CNAME, timeout, truncated UDP response;
- TTL cache/negative TTL;
- Sự thay đổi IP khi cache hết hạn;
- Kết nối tới nhiều địa chỉ candidate;
- DNS query cancellation và resolver shutdown;
- TLS handshake và IPv4/IPv6 connectivity thật.

## 21. Test EmbeddedChannel cho pipeline client

Test sau dùng lại handler ví dụ, không tạo DNS resolver.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class DnsTcpClientPipelineTest {
    @Test
    void sendsPingAndClosesWhenPongArrives() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new DnsTcpClient.ProbeHandler()
        );

        try {
            // EmbeddedChannel được register/active ở constructor.
            ByteBuf outbound = ch.readOutbound();
            try {
                assertNotNull(outbound);
                assertEquals("PING\n",
                    outbound.toString(StandardCharsets.UTF_8));
            } finally {
                if (outbound != null) outbound.release();
            }

            ch.writeInbound(Unpooled.copiedBuffer(
                "PO", StandardCharsets.UTF_8));
            assertTrue(ch.isActive());

            ch.writeInbound(Unpooled.copiedBuffer(
                "NG\n", StandardCharsets.UTF_8));
            assertFalse(ch.isActive());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test cho thấy đoạn xử lý sau connect hoạt động với pipeline, nhưng **không chứng minh DNS resolver đã chạy**. Đừng đặt tên `dnsLookupPasses` cho một test chỉ dùng `EmbeddedChannel`.

## 22. DNS integration test và lifecycle test

Dùng một DNS test fixture riêng trong CI (DNS server UDP/TCP local hoặc resolver stub cung cấp answer xác định), thay vì phụ thuộc vào hostname ngoài Internet.

| Kịch bản | Fixture | Cần chứng minh |
| --- | --- | --- |
| A record | `test.example → 127.0.0.1` | DNS success, TCP đúng IP/port |
| AAAA only | Chỉ địa chỉ IPv6 | IPv6 resolution và lựa chọn family |
| Multiple A/AAAA | 2–4 địa chỉ | `resolveAll`, selection/fallback |
| NXDOMAIN | Không có record | Future DNS fail, không connect sai |
| SERVFAIL | DNS server lỗi | Error classification, retry bounded |
| Blackhole | Query không nhận answer | Timeout, cleanup attempt |
| TTL 1s | IP A rồi IP B | Cache freshness sau TTL |
| Negative TTL | Lookup lỗi rồi sửa record | Failure không bị cache quá lâu |
| Truncated response | UDP có TC bit | TCP fallback khi được cấu hình |
| Shutdown giữa query | Query chưa hoàn tất | Không tạo reconnect mới/leak |

### Kiểm tra lifecycle

1. Tạo `NioEventLoopGroup` và `DnsAddressResolverGroup` một lần.
2. Thực hiện nhiều lookup/connections để thấy resolver được tái sử dụng.
3. Tạo một lookup chưa hoàn tất.
4. Chuyển client thành `stopping`, ngừng submit connect mới.
5. Đợi/hủy pending theo deadline.
6. `close()` resolver group và shutdown event loops.
7. Kiểm tra không còn DNS sockets, pending callbacks hoặc threads ngoài lifecycle dự kiến.
8. Lặp start/stop nhiều lần để phát hiện resource retention.

Leak detector/allocator metric hỗ trợ, nhưng đừng suy rằng mọi socket ở TIME_WAIT hay mọi cache còn memory đều là leak Netty. Cần đối chiếu ownership và thời hạn giữ resource hợp lệ.

## 23. Sai lầm phổ biến

| Sai lầm | Tại sao sai? | Cách sửa |
| --- | --- | --- |
| `InetAddress.getByName` trong EventLoop | Có thể chặn I/O thread | Resolver async |
| `new InetSocketAddress(host,port)` trong callback | Có thể lookup đồng bộ | `createUnresolved` |
| Tưởng `Bootstrap.connect` đồng nghĩa mọi DNS non-blocking | Resolver mặc định có thể dùng lookup JDK | Cấu hình `DnsAddressResolverGroup` |
| Dùng `CONNECT_TIMEOUT_MILLIS` như tổng DNS deadline | Chỉ là TCP connect timeout | Deadline end-to-end |
| Không đóng resolver group | Giữ kênh DNS/query/cache | `close()` ở service owner |
| Đóng resolver theo `channelInactive` | Nhiều Channel còn dùng group | Đóng ở service shutdown |
| Tạo group mỗi request | Resource churn và mất cache | Tạo một group mỗi client service |
| Reuse group đã `close` | Lifetime đã kết thúc | Tạo group mới khi restart |
| Đóng EventLoop trước khi đóng resolver | Có thể cản trở DNS cleanup | Stop work → close resolver → shutdown loop |
| Dùng TTL quá dài | IP stale sau DNS failover | TTL policy, connection age |
| Tưởng TTL hết chuyển IP của socket | TCP connection vẫn tới IP cũ | Reconnect/rotate pool |
| `IPV4_PREFERRED` = tự Happy Eyeballs | Không bảo đảm mọi IP được thử | `resolveAll` + bounded dial |
| Không có backoff/jitter | Reconnect storm, DNS quá tải | Bounded retry policy |
| Hard-code DNS công cộng | Không resolve internal zones | Approved nameserver provider |
| Dùng resolved IP làm TLS hostname | Certificate có thể sai | Giữ tên dịch vụ gốc |
| Cho user chọn host không lọc IP | SSRF/DNS rebinding | Validate final resolved address |
| Gọi `sync()` trong listener | Block EventLoop | Callback async |
| Chỉ test EmbeddedChannel | Không mô phỏng DNS/socket | DNS fixture + TCP integration |
| Gộp lỗi DNS/TCP/TLS vào một metric | Không biết pha hỏng | Phân tách latency/error |
| DNS query timeout là application timeout | Phạm vi khác | Phân biệt từng deadline |

## 24. Bài tập thực hành và câu hỏi ôn tập

### Bài A — Nhận biết DNS blocking

Trong một handler `channelActive`, lập danh sách các lời gọi có nguy cơ chặn EventLoop. Thay `InetAddress.getByName` bằng resolver async và thêm listener; giải thích trường hợp callback có thể chạy sau khi Channel đã đóng.

### Bài B — Kết nối có resolver riêng

Sử dụng `DnsAddressResolverGroup` và `Bootstrap.resolver` để connect tới hostname được local DNS fixture phân giải. Đo thời gian DNS, TCP và application response bằng metrics riêng.

### Bài C — Hai deadline

Tạo scenario DNS không trả lời nhưng TCP server local vẫn sống. Chứng minh `CONNECT_TIMEOUT_MILLIS` không thay cho DNS query timeout. Thêm end-to-end deadline và cleanup pending.

### Bài D — TTL và failover

Cho DNS fixture trả IP A với TTL 1 giây, rồi IP B. Giữ một socket tới A, tạo socket mới sau TTL. Giải thích vì sao hai socket có thể hướng tới IP khác nhau.

### Bài E — Dual-stack

Cho DNS fixture trả cả A/AAAA. Thử `IPV4_PREFERRED` rồi `IPV6_PREFERRED`. Khi một family không reachable, xây bounded fallback có chung deadline; không giả định Bootstrap tự thử toàn bộ địa chỉ.

### Bài F — Shutdown

Mở nhiều Channels, đang có một DNS query chậm. Gọi service stop: ngừng retry, đóng Channels, dọn pending, đóng group và shutdown EventLoop. Kiểm tra không còn resource hoặc callback còn giữ references bất thường.

### Bài G — TLS và SSRF

Ứng dụng nhận hostname do user nhập. Thiết kế cách allowlist, lọc mọi địa chỉ IP cuối cùng và kiểm tra hostname TLS. Mô phỏng DNS rebinding để chứng minh policy không bị bypass vì resolve lại.

### Câu hỏi tự đánh giá

1. `InetSocketAddress.createUnresolved` khác constructor thường thế nào?
2. `Bootstrap.connect(String,int)` dùng cơ chế resolve thế nào?
3. `Bootstrap.resolver(...)` nhận object thuộc loại nào?
4. Tại sao `DefaultNameResolver` có thể gây latency trong EventLoop?
5. `DnsAddressResolverGroup` tạo resolver theo đối tượng nào?
6. Vì sao resolver group nên sống theo TCP client service thay vì từng request?
7. Khi service shutdown, nên đóng group lúc nào?
8. `queryTimeoutMillis` và `CONNECT_TIMEOUT_MILLIS` có cùng phạm vi không?
9. Positive TTL và negative TTL có tác dụng gì?
10. TTL hết có làm TCP socket đang mở chuyển IP không?
11. `resolveAll` có tự thử kết nối tới mọi IP không?
12. `IPV4_PREFERRED` có tự implement Happy Eyeballs không?
13. Vì sao reconnect cần backoff và jitter?
14. DNS success có bảo đảm TLS certificate hợp lệ không?
15. Khi dùng IP đã resolve để connect, vì sao vẫn cần hostname gốc?
16. DNS rebinding làm SSRF nguy hiểm như thế nào?
17. `EmbeddedChannel` test được những gì và không test được DNS ở đâu?
18. Vì sao không dùng public DNS tùy tiện cho internal service?
19. Nếu client pool giữ kết nối cũ sau DNS failover, nên làm gì?
20. Vì sao callback connect thất bại không nên block EventLoop để retry?

## 25. Ghi nhớ

**DNS resolution và TCP connect là hai pha khác nhau trong vòng đời TCP client Netty.** Khi dùng hostname, cung cấp unresolved address và `Bootstrap.resolver(DnsAddressResolverGroup)` để quản lý DNS bất đồng bộ nếu cần tránh lookup blocking. Tạo resolver group **một lần theo client service**, dùng lại qua nhiều connect attempts, rồi đóng sau khi ngừng work và trước khi shutdown EventLoopGroup.

DNS query timeout khác TCP connect timeout; cả hai khác application deadline. Cache TTL ảnh hưởng lần resolve tiếp theo, **không tự di chuyển socket đang kết nối**. Preference IPv4/IPv6 không thay một dial strategy thực sự; DNS success cũng không chứng minh TCP/TLS/application success. Khi endpoint có nguồn không tin cậy, kiểm tra địa chỉ IP cuối cùng và giữ hostname gốc để xác thực TLS. Kiểm thử handler bằng `EmbeddedChannel`, DNS bằng fixture nội bộ, và luôn kiểm tra vòng đời tài nguyên.

## 26. Tài liệu API chính thức

- Netty `Bootstrap`: https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html
- Netty `AddressResolverGroup`: https://netty.io/4.1/api/io/netty/resolver/AddressResolverGroup.html
- Netty `DnsAddressResolverGroup`: https://netty.io/4.1/api/io/netty/resolver/dns/DnsAddressResolverGroup.html
- Netty `DnsNameResolverBuilder`: https://netty.io/4.1/api/io/netty/resolver/dns/DnsNameResolverBuilder.html
- Netty `DefaultNameResolver`: https://netty.io/4.1/api/io/netty/resolver/DefaultNameResolver.html

Ví dụ dùng họ API Netty **4.1.x**. Cần đối chiếu JavaDoc đúng phiên bản dependency khi tích hợp vào project, vì tên phương thức hoặc chi tiết cấu hình DNS có thể khác nhau giữa các bản vá.

