# Connect timeout và lỗi tên miền, định tuyến hoặc từ chối kết nối

## 1. Kết nối TCP thất bại không phải lúc nào cũng là timeout

Một TCP client sử dụng Netty cần gọi API từ một server ở xa. Ở production, developer nhận được những báo lỗi khác nhau:

```text
UnknownHostException: api.internal.example
ConnectTimeoutException: connection timed out
ConnectException: Connection refused
NoRouteToHostException: No route to host
SSLHandshakeException: handshake_failure
```

Nếu tất cả được ghi log chung là “server timeout”, hệ thống sẽ retry sai, chẩn đoán chậm và có thể gây **reconnect storm** khi hạ tầng đang gặp sự cố. Trên thực tế:

- **Lỗi tên miền (DNS):** client không lấy được địa chỉ IP phù hợp từ hostname, hoặc quy trình phân giải có lỗi.
- **Lỗi định tuyến/khả năng tiếp cận:** không có đường đi hoặc một thành phần mạng từ chối/không thể chuyển gói đến đích.
- **Connection refused:** endpoint hoặc thiết bị trung gian phản hồi từ chối kết nối TCP; thường gặp khi đích không có process đang listen trên port.
- **Connect timeout:** thao tác thiết lập kết nối không hoàn tất trước hạn định.
- **TLS handshake failure:** TCP có thể đã nối thành công, nhưng bước bắt tay TLS thất bại.
- **Read/application timeout:** kết nối và có thể TLS đã hoạt động, nhưng ứng dụng không nhận response đúng thời hạn.

Đây là các lỗi ở **những giai đoạn khác nhau**. Chọn cách xử lý dựa trên giai đoạn và bằng chứng thực tế, không chỉ dựa trên chữ “timeout”.

Bài **“Connect timeout và lỗi tên miền, định tuyến hoặc từ chối kết nối”** thuộc chương **TCP client** trong mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`. Mô-đun hướng tới xây dựng client/server mạng bất đồng bộ bằng Netty; hiểu EventLoop, Channel, pipeline handler, codec, transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS; kiểm thử bằng EmbeddedChannel và tránh chặn event loop.

**Mục tiêu sau bài học:** phân biệt nguyên nhân của một kết nối thất bại, cấu hình timeout đúng phạm vi, quan sát `ChannelFuture`, lập chính sách retry có kiểm soát, đóng tài nguyên sạch và xây kiểm thử không phụ thuộc mạng Internet.

## 2. Dòng thời gian: DNS khác connect, connect khác TLS

Để tìm đúng lỗi, cần hình dung từng giai đoạn của một kết nối sử dụng hostname.

```mermaid
flowchart TD
    A["Client bắt đầu attempt"]
    B["Chuẩn bị remote address<br/>DNS resolution nếu cần"]
    C["Tạo / đăng ký Channel trên EventLoop"]
    D["TCP connect<br/>SYN và chờ thiết lập"]
    E["ConnectFuture success<br/>TCP connected"]
    F["TLS handshake nếu bật TLS"]
    G["Protocol authentication / negotiation"]
    H["Gửi request và đợi response"]
    I["Hoàn thành nghiệp vụ"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Sơ đồ là **mô hình logic**; thứ tự chi tiết của việc tạo/đăng ký Channel và bắt đầu resolve có thể khác theo Netty API, resolver và phiên bản. Điều quan trọng là không gộp DNS, TCP, TLS, authentication và response vào một timeout không được định nghĩa rõ.

| Giai đoạn | Dấu hiệu thành công | Một số lỗi điển hình |
| --- | --- | --- |
| DNS | Có địa chỉ IP có thể thử | `UnknownHostException`, lỗi resolver, timeout truy vấn DNS |
| TCP connect | Kết nối đã thiết lập, connect future success | `ConnectTimeoutException`, `ConnectException`, `NoRouteToHostException` |
| TLS | `SslHandler.handshakeFuture()` success | `SSLHandshakeException`, certificate/hostname mismatch, handshake timeout |
| Protocol authentication | Server xác nhận session hoặc quyền | Sai token, unsupported version, access denied |
| Request/response | Nhận đủ response đúng ID | Read timeout, application deadline, server error |

Một client có thể vượt qua DNS và TCP rồi thất bại ở TLS. Gọi đó là “TCP connect timeout” sẽ dẫn tới hướng khắc phục sai.

### 2.1. TCP connect success không đồng nghĩa service sẵn sàng

`Bootstrap.connect(...).isSuccess()` cho biết kết nối TCP đã được thiết lập theo Netty. Nó **không đảm bảo**:

- Certificate TLS được chấp nhận.
- Server chấp nhận application protocol.
- Token được xác thực.
- Một request thử nghiệm sẽ thành công.
- Cơ sở dữ liệu hoặc dependency của server đang khỏe.

Để báo “client ready”, cần định nghĩa readiness ở tầng ứng dụng, có thể là hoàn tất TLS, authentication và protocol handshake.

## 3. DNS: tên miền là đầu vào, IP mới dùng để định tuyến

Một hostname có thể ánh xạ tới nhiều địa chỉ IPv4/IPv6. Trước khi kết nối bằng IP, client cần biết địa chỉ đích hoặc đi qua cơ chế proxy phù hợp.

Ví dụ:

```text
api.service.example
    ├── A      → 192.0.2.10
    └── AAAA   → 2001:db8::10

Client resolver → chọn address → TCP connect(address, port)
```

Các địa chỉ thuộc dải tài liệu RFC ở ví dụ chỉ phục vụ minh họa; không phải endpoint Internet để kiểm thử timeout thực tế.

### 3.1. Lỗi tên miền có nhiều dạng

- Hostname sai chính tả hoặc không tồn tại.
- DNS server không phản hồi hoặc truy vấn bị firewall chặn.
- DNS record chưa được phát hành hoặc cập nhật.
- Search domain làm kết quả phân giải khác dự kiến.
- Hệ thống resolver trả NXDOMAIN/SERVFAIL hoặc kết quả không phù hợp.
- Chỉ có IPv6 nhưng môi trường client không có IPv6 hoạt động, hoặc ngược lại.
- Caching TTL/negative caching giữ kết quả cũ trong một khoảng thời gian.
- Phụ thuộc DNS nội bộ không khả dụng trong môi trường container/VPN.

`UnknownHostException` thường cho biết quá trình phân giải hostname không có kết quả usable theo cơ chế resolver. Nhưng lỗi DNS có thể xuất hiện qua **cause chain** của một Future, hoặc dưới dạng exception/timeout chuyên biệt của resolver. Không dựa hoàn toàn vào một class duy nhất để phân loại mọi lỗi DNS.

### 3.2. Resolution có thể xảy ra ở nhiều nơi

Trong Netty, cách hostname được phân giải phụ thuộc vào:

- Cách bạn tạo `InetSocketAddress`: resolved hay unresolved.
- `Bootstrap.resolver(...)` và loại `AddressResolverGroup`.
- Phiên bản Netty và cách gọi API connect.
- Runtime/JDK, OS và resolver mà ứng dụng chọn.

Ví dụ tạo address chưa được phân giải:

```java
import java.net.InetSocketAddress;

InetSocketAddress remote =
    InetSocketAddress.createUnresolved("api.service.example", 443);
```

`createUnresolved` chưa thực hiện tra cứu DNS ngay lúc tạo object. Khi địa chỉ này được dùng để connect qua Bootstrap, resolver được cấu hình phải xử lý nó trước khi có thể thiết lập TCP. Không giả định mọi lần `Bootstrap.connect(host, port)` đều được JDK hoặc Netty resolve theo một cách cố định.

### 3.3. Cách phân biệt DNS failure với TCP failure

Nếu tên miền không thể resolve, việc kết nối tới IP đích chưa bắt đầu theo mô hình kết nối trực tiếp. Một lỗi DNS **không phải** chứng cứ port server đóng.

Khi đã có IP và TCP connect bị từ chối, không nên kết luận DNS hỏng chỉ vì hostname là điểm bắt đầu của attempt.

Cách debug tốt là ghi lại **hostname ban đầu**, **IP thực tế đã chọn** nếu biết, **port**, **address family**, resolver đã dùng và giai đoạn thất bại. Không ghi token hoặc địa chỉ nội bộ nhạy cảm vào log không được bảo vệ.

## 4. DNS timeout khác CONNECT_TIMEOUT_MILLIS

Netty có option:

```java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000);
```

Option này kiểm soát **thời hạn cho thao tác TCP connect** trên channel, không phải một bảo đảm “cả hostname lookup + TLS + authentication + response sẽ xong trong 3 giây”.

Một quá trình DNS chậm có thể xảy ra trước thời điểm Netty bắt đầu TCP connect. Timeout của DNS phải được quản lý theo resolver đang sử dụng. Ví dụ Netty DNS resolver có cấu hình timeout cho truy vấn, nhưng timeout từng truy vấn không tự đồng nghĩa một deadline tổng cho toàn bộ quá trình resolution, retry DNS và connect.

**Không dùng CONNECT_TIMEOUT_MILLIS để thay thế DNS timeout.**

### 4.1. Ba cấp timeout nên phân biệt

| Loại | Phạm vi | Ví dụ |
| --- | --- | --- |
| DNS query/resolve timeout | Tra cứu hostname | Tùy resolver và chính sách DNS |
| TCP connect timeout | Thiết lập socket TCP | `CONNECT_TIMEOUT_MILLIS` |
| Overall connection establishment deadline | Từ khi bắt đầu attempt tới khi usable | Deadline ứng dụng bao trùm DNS + TCP + TLS + protocol handshake |

Nếu SLA yêu cầu một client usable trong tối đa 8 giây, hãy quản lý **overall deadline** riêng. Cấu hình connect timeout 3 giây không đủ để ràng buộc tổng thời gian khi DNS/TLS có timeout khác.

### 4.2. Tránh nhầm connect timeout với read timeout

`ReadTimeoutHandler` chỉ báo khi không có inbound read trong một khoảng thời gian theo cơ chế handler. Nó không phải công cụ tổng quát cho DNS hoặc TCP connect. `IdleStateHandler` theo dõi idle state của Channel chứ không tự định nghĩa nghiệp vụ nào đã hoàn tất.

Một ứng dụng có thể cần cả connect timeout, TLS handshake timeout và per-request response timeout.

## 5. Connection refused: đích phản hồi từ chối TCP

Khi client cố kết nối tới một IP và port mà không có process đang listen, hệ điều hành thường báo lỗi kết nối kiểu:

```text
java.net.ConnectException: Connection refused
```

Tình huống phổ biến:

- Service chưa start hoặc đã crash.
- Server đang listen ở port khác.
- Service chỉ bind loopback `127.0.0.1` trong khi client kết nối vào địa chỉ mạng khác.
- Container publish port sai hoặc mapping service sai.
- Reverse proxy/load balancer chưa có listener ở địa chỉ/port mong đợi.
- Firewall hoặc thiết bị trung gian cấu hình chủ động REJECT bằng thông báo phù hợp.

**Connection refused thường đến nhanh**, không cần chờ hết connect timeout, vì phía mạng đã có phản hồi từ chối. Tuy nhiên, kiểu exception và text phụ thuộc OS, Java/Netty và topology; không mặc định mọi lỗi `ConnectException` đều là “refused”.

### 5.1. So sánh refused với timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>N: SYN đến IP:port
    N->>S: Chuyển SYN
    alt Không có listener, đích từ chối
        S-->>C: RST / kết nối bị từ chối
        Note over C: ConnectException thường xuất hiện nhanh
    else Gói bị drop / phản hồi không tới
        Note over C: Chờ kết quả hoặc timeout
        Note over C: Có thể thành ConnectTimeoutException
    end
```

Đây là sơ đồ khái niệm, không mô tả mọi tình huống mạng. Một load balancer hoặc firewall có thể chủ động từ chối hoặc thả gói, dẫn tới kết quả khác dù tên service và port giống nhau.

### 5.2. Những việc cần kiểm tra ở server

- Process có chạy và mở đúng port không?
- Port có được bind trên interface mà client truy cập không?
- Service có listen IPv4/IPv6 phù hợp không?
- Có proxy/container port mapping hoặc network policy ở giữa không?
- Client có dùng đúng port của TLS/plain TCP không?
- Endpoint có vừa được khởi động lại không?

Tránh retry ngay với tốc độ rất cao nếu service thực sự chưa sẵn sàng.

## 6. No route to host và lỗi khả năng tiếp cận mạng

`NoRouteToHostException` thường cho thấy đường đi tới host không khả dụng theo báo cáo từ OS/network stack. Nhưng các hệ điều hành có thể thể hiện những lỗi mạng khác qua `ConnectException` hoặc socket exception với thông báo khác.

Những nguyên nhân có thể gồm:

- Route table thiếu đường phù hợp.
- Default gateway không có hoặc không hoạt động.
- VPN, interface hoặc overlay network chưa được cấu hình.
- Network policy/firewall chặn hoặc gửi unreachable response.
- Network namespace/container không có đường tới subnet đích.
- IPv6 address được chọn dù client không có route IPv6 phù hợp.
- Thiết bị trung gian mất route tới endpoint.

### 6.1. DNS thành công không có nghĩa route tốt

Hostname có thể resolve ra `10.10.20.30` đúng, nhưng client ở subnet khác không có route tới địa chỉ này. Khi đó DNS đã làm xong việc của nó; lỗi nằm ở khả năng tiếp cận mạng.

Ngược lại, hệ thống có route đúng nhưng port đích không listen sẽ thường báo refused.

### 6.2. Không suy ra trạng thái server chỉ từ một exception

Một lỗi `NoRouteToHostException` không chứng minh process server đã ngừng chạy. Nó có thể chỉ chứng minh môi trường của client không có đường phù hợp hoặc bị chính sách mạng ngăn kết nối.

Khi điều tra nên so sánh từ **cùng network namespace/host/container** đang chạy client, thay vì chỉ thử ping từ laptop developer.

## 7. TCP connect timeout: không có kết quả trong thời hạn

Timeout xảy ra khi thao tác connect không hoàn tất trước deadline của tầng connect. Ví dụ:

```java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000);
```

Với Netty 4.x, lỗi timeout từ giai đoạn connect thường là `io.netty.channel.ConnectTimeoutException`.

Một số tình huống có thể dẫn tới timeout:

- Gói SYN không tới đích hoặc phản hồi không quay về.
- Firewall/network policy âm thầm drop.
- Route hoặc network path đang bất ổn nhưng không trả lỗi tường minh.
- Endpoint không phản hồi kịp dưới tình trạng quá tải hoặc mạng suy giảm.
- Một phần topology trung gian black-hole traffic.

**Đặt connect timeout 5 giây không khiến mọi kết nối thất bại sau đúng 5.000 ms**; scheduling trên EventLoop, OS network behavior và thời điểm bắt đầu connect có thể khiến quan sát thực tế khác một chút. Đây là thời hạn cấu hình cho thao tác connect, không phải đồng hồ chính xác từng mili giây của SLA tổng.

### 7.1. Không dùng địa chỉ Internet ngẫu nhiên để “tạo timeout chắc chắn”

Kết nối tới một IP không tồn tại có thể cho kết quả refused, unreachable, timeout hoặc lỗi khác tùy đường mạng. Các địa chỉ TEST-NET trong tài liệu chỉ là ví dụ, **không dùng để viết assertion rằng connect phải timeout**.

Kiểm thử timeout cần môi trường kiểm soát được, ví dụ simulated network, firewall test policy hoặc injection một future thất bại với loại lỗi giả lập.

## 8. Ma trận phân biệt lỗi

| Tín hiệu | Giai đoạn có thể liên quan | Ưu tiên điều tra |
| --- | --- | --- |
| `UnknownHostException` | DNS/resolution | Hostname, resolver, DNS records, search domain |
| `UnresolvedAddressException` | Address chưa được resolve | Resolver configuration và đường gọi connect |
| `ConnectTimeoutException` | TCP connect | Firewall drop, network path, connect timeout |
| `ConnectException: Connection refused` | TCP connect | Process listen, port, bind interface, proxy |
| `NoRouteToHostException` | Route/reachability | Route table, VPN, network policy, IPv4/IPv6 |
| `ConnectException` với message khác | TCP/OS failure | Cause, OS errno, route/reachability, lifecycle |
| `SSLHandshakeException` | TLS handshake | Truststore, certificate, protocol/cipher, SNI |
| `ReadTimeoutException` | Read/idle | Server processing, network stall, response timeout |
| `ClosedChannelException` | Channel lifecycle | Concurrent close, shutdown, retry/cancellation race |

Các exception có thể bị wrap bởi exception khác. Cần quan sát **cause chain**, message (đã được giảm nhạy cảm), địa chỉ đã chọn và timeline attempt.

Một vài lỗi chỉ có thể phân biệt chắc chắn bằng dữ liệu từ OS, network telemetry hoặc server logs; Java exception đơn lẻ không phải network packet trace.

## 9. Cấu hình Bootstrap cho TCP client

Ví dụ dùng Netty 4.x, client kết nối server protocol theo dòng. Server giả định hiểu `PING` và trả một dòng có LF/CRLF.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TcpClientExample {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(4_096),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new ReadTimeoutHandler(10, TimeUnit.SECONDS),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    System.out.println("Response: " + line);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    System.err.println(
                                        "Channel failed: " + cause);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            ChannelFuture connect =
                bootstrap.connect("127.0.0.1", 9_000);

            connect.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println(
                        "Connect failed: " + future.cause());
                    future.channel().close();
                    return;
                }

                Channel channel = future.channel();
                channel.writeAndFlush("PING\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            });

            // Chỉ chờ ở main thread, không gọi sync trong EventLoop.
            connect.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Phân tích:

1. `NioEventLoopGroup` cung cấp EventLoop để thực hiện I/O.
2. `Bootstrap.channel(NioSocketChannel.class)` chọn transport NIO TCP client.
3. `CONNECT_TIMEOUT_MILLIS` cấu hình timeout cho TCP connect.
4. `ChannelInitializer` tạo codec/handler riêng theo channel.
5. Listener trên connect future xử lý **thành công hoặc thất bại** mà không chặn EventLoop.
6. Client gửi `PING` chỉ sau khi TCP connect thành công.
7. `ReadTimeoutHandler` phát hiện giai đoạn không có dữ liệu đọc; nó không phải DNS timeout hoặc deadline nghiệp vụ đầy đủ.
8. `closeFuture().sync()` chỉ nằm trong main thread để giữ chương trình mẫu hoạt động; production thường có lifecycle manager riêng.

Ví dụ này không bật TLS; khi bật TLS cần quan sát thêm `handshakeFuture()` trước khi coi session sẵn sàng cho nghiệp vụ. Không biến `SO_KEEPALIVE` thành kỳ vọng phát hiện dead peer ngay: OS keepalive thường có thời gian và chính sách riêng.

### 9.1. Tại sao không gửi request trước khi connect success?

Netty có thể giữ pending outbound writes ở những thời điểm nhất định, nhưng flow rõ ràng hơn là đợi connect thành công rồi gửi dữ liệu cần giao. Với protocol có TLS/authentication, phải đợi tới trạng thái ứng dụng ready, không chỉ chờ TCP connect.

### 9.2. ChannelFuture của connect nói gì?

`connect.isSuccess()` cho biết kết nối được thiết lập. `connect.cause()` cho biết nguyên nhân khi thất bại. `connect.channel()` là Channel gắn với attempt, **không phải kênh đã sẵn sàng sử dụng khi connect thất bại**.

Không tái sử dụng Channel của attempt đã failed. Retry bằng `Bootstrap.connect(...)` mới, tạo Channel mới theo cơ chế Bootstrap.

## 10. Phân loại cause chain thay vì chỉ nhìn chuỗi message

Một failure có thể đi qua nhiều lớp wrapper. Ví dụ exception ở handler hoặc resolver có thể mang `UnknownHostException` làm cause bên trong.

Có thể viết classifier giúp dashboard có nhãn lỗi ổn định:

```java
import io.netty.channel.ConnectTimeoutException;

import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.UnknownHostException;
import java.nio.channels.UnresolvedAddressException;

public final class ConnectFailureClassifier {
    public enum Kind {
        DNS_FAILURE,
        UNRESOLVED_ADDRESS,
        CONNECT_TIMEOUT,
        NO_ROUTE,
        OS_CONNECT_ERROR,
        OTHER
    }

    public static Kind classify(Throwable failure) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {

            if (current instanceof UnknownHostException) {
                return Kind.DNS_FAILURE;
            }
            if (current instanceof UnresolvedAddressException) {
                return Kind.UNRESOLVED_ADDRESS;
            }
            if (current instanceof ConnectTimeoutException) {
                return Kind.CONNECT_TIMEOUT;
            }
            if (current instanceof NoRouteToHostException) {
                return Kind.NO_ROUTE;
            }
            if (current instanceof ConnectException) {
                return Kind.OS_CONNECT_ERROR;
            }
        }
        return Kind.OTHER;
    }

    private ConnectFailureClassifier() {}
}
```

`OS_CONNECT_ERROR` cố ý không được đặt tên `CONNECTION_REFUSED`. Một `java.net.ConnectException` có thể đại diện nhiều mã lỗi hoặc tình huống OS khác nhau. Khi cần phân biệt refused chính xác, kết hợp OS error code, message có kiểm soát và network telemetry thay vì tin vào một class duy nhất.

### 10.1. Không vứt bỏ lỗi gốc

Classifier dành cho metric và chính sách xử lý, không thay thế việc log exception gốc. Nên ghi:

- Tên host/port được thử.
- Địa chỉ IP thực tế (nếu đã biết).
- Kết quả classifier.
- Root cause type và error category.
- Latency từng phase và attempt count.
- Correlation ID của connect attempt.

Không log password, token, full payload chứa dữ liệu cá nhân hoặc thông tin nội bộ không phù hợp với log sink.

### 10.2. Phân loại theo giai đoạn chính xác hơn chỉ theo exception class

Một `TimeoutException` tự tạo từ overall deadline có thể xảy ra khi client còn đang DNS, connect, TLS hoặc authentication. Hãy gắn phase riêng vào state machine để biết deadline nào đã hết.

## 11. connect future, channelActive và exceptionCaught

Netty thường cung cấp nhiều điểm để nhận biết trạng thái:

| Tín hiệu | Nó nói lên điều gì? |
| --- | --- |
| `connectFuture.isSuccess()` | TCP connect của attempt thành công |
| `connectFuture.cause()` | Vì sao connect attempt thất bại |
| `channelActive()` | Channel đã active |
| `exceptionCaught()` | Exception được propagate trong pipeline |
| `channelInactive()` | Channel không còn active |
| `closeFuture()` | Channel đóng |
| `SslHandler.handshakeFuture()` | TLS handshake thành công/thất bại |

Không dựa vào `exceptionCaught` của business handler như **kênh duy nhất** để nhận biết DNS/connect failures: một attempt có thể thất bại trước khi có inbound message, và nguyên nhân đã nằm trong connect future. Ngược lại, lỗi sau connect như read timeout và decode failure thường đi qua pipeline.

### 11.1. Listener không được block

Sai:

```java
connectFuture.addListener(future -> {
    // Sai nếu callback chạy trên EventLoop:
    Thread.sleep(3_000);
});
```

Đúng hướng:

```java
connectFuture.addListener(future -> {
    if (!future.isSuccess()) {
        scheduleRetryWithBackoff(future.cause());
        return;
    }

    onTcpConnected(future.channel());
});
```

Hai method được gọi là logic ứng dụng minh họa. Listener cần chạy nhanh và trả quyền điều khiển cho EventLoop.

## 12. Deadline tổng: DNS + connect + TLS + authentication

Một dịch vụ có thể đặt SLO “client sẵn sàng trong tối đa 8 giây”. Khi đó cần một deadline cấp ứng dụng:

```text
t0: begin attempt
  ├── DNS resolution
  ├── TCP connect
  ├── TLS handshake
  └── authentication / protocol negotiation
t1: READY

deadline = t0 + 8 seconds
```

Nếu DNS mất 4 giây và connect mất 3 giây, chỉ còn khoảng 1 giây cho TLS và authentication. Chia timeout độc lập mỗi tầng thành 8 giây sẽ làm tổng thời gian lớn hơn SLO.

### 12.1. Dùng monotonic time cho duration

```java
long startedNanos = System.nanoTime();
long budgetNanos = TimeUnit.SECONDS.toNanos(8);

long elapsed = System.nanoTime() - startedNanos;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    // Hết deadline tổng; hủy/chặn các bước tiếp theo theo policy.
}
```

Dùng `System.nanoTime()` để đo duration, không dùng `System.currentTimeMillis()` làm đồng hồ timeout do wall clock có thể bị điều chỉnh.

### 12.2. Hủy attempt khi quá deadline

Nếu ứng dụng đã có `ChannelFuture connect`:

```java
ScheduledFuture<?> deadlineTask = scheduler.schedule(() -> {
    if (!connect.isDone()) {
        connect.cancel(false);
        connect.channel().close();
    }
}, remainingMillis, TimeUnit.MILLISECONDS);

connect.addListener(ignored -> deadlineTask.cancel(false));
```

Đây là snippet cho **TCP connect future đã có**, trong đó `scheduler` là executor ứng dụng có lifecycle quản lý và `remainingMillis` là ngân sách còn lại. Không coi cancellation của future là bảo đảm giải phóng tức thì mọi DNS query hoặc ngăn mọi callback đến muộn. Để bao trùm cả DNS và TLS, deadline manager phải bắt đầu từ trước DNS, theo dõi phase và đóng attempt nếu không đạt READY đúng hạn.

Đặc biệt, nếu quá trình phân giải hostname được thực hiện **đồng bộ trên thread gọi**, một scheduled task bên cạnh không thể làm lời gọi đó tự trở thành non-blocking. Chọn resolver bất đồng bộ/timeout policy phù hợp nếu latency DNS là yêu cầu nghiêm ngặt.

### 12.3. TLS handshake timeout riêng

Khi bật TLS, `SslHandler` có handshake future và cấu hình timeout handshake theo API Netty. TCP connect success chỉ là giai đoạn trước TLS. Failure vì truststore/certificate/SNI không được retry vô hạn như mạng chập chờn nếu cấu hình không đổi.

## 13. Retry: có backoff, jitter và giới hạn

Khi một connect attempt thất bại, lựa chọn không chỉ là “retry hay không” mà còn là:

- Lỗi có khả năng transient không?
- Retry sau bao lâu?
- Số lần tối đa hoặc retry budget là bao nhiêu?
- Có nhiều client cùng retry vào một server không?
- Client có đang shutdown không?
- DNS có cần được resolve lại trước attempt mới không?
- Có circuit breaker hoặc service discovery để chọn endpoint khác không?

### 13.1. Vì sao reconnect storm nguy hiểm?

Nếu 100.000 thiết bị cùng mất kết nối và retry ngay mỗi 100 ms, một server đang hồi phục sẽ nhận lượng kết nối khổng lồ trong thời gian ngắn. Điều này có thể khiến server tiếp tục quá tải.

```mermaid
flowchart TB
    A["Connect failure"]
    B{"Lỗi có thể retry?"}
    C["Ghi metric + kiểm tra retry budget"]
    D["Exponential backoff + jitter"]
    E["Tạo connect attempt mới"]
    F["Trả lỗi hoặc chờ cấu hình / vận hành"]
    A --> B
    B -->|Có| C --> D --> E
    B -->|Không| F
```

### 13.2. Exponential backoff có jitter

Một chiến lược minh họa:

- Base delay: 250 ms.
- Cap: 30 giây.
- Mỗi lần thất bại tăng delay theo cấp số nhân tới cap.
- Cộng hoặc lấy random jitter để các client không đồng bộ retry.
- Dừng khi ứng dụng shutdown hoặc retry budget cạn.

Ví dụ helper:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class Backoff {
    public static long nextDelayMillis(int failures) {
        int exponent = Math.min(Math.max(failures - 1, 0), 10);
        long capped = Math.min(30_000L, 250L << exponent);
        return ThreadLocalRandom.current().nextLong(0, capped + 1);
    }
}
```

Đây là **full jitter**; giá trị có thể gần 0 ở một attempt. Trong production, có thể đặt floor delay nếu không muốn retry quá nhanh khi hệ thống lớn đồng loạt mất kết nối. Quan trọng là có cap, retry budget và đo tổng attempt rate.

### 13.3. Không retry mọi lỗi giống nhau

| Lỗi | Hướng chính sách |
| --- | --- |
| DNS transient resolver timeout | Retry có backoff và budget; theo dõi DNS |
| NXDOMAIN vì hostname cấu hình sai | Không retry dồn dập; cần sửa cấu hình |
| Connection refused lúc server đang khởi động | Có thể retry có giới hạn/jitter |
| Refused vì port sai cố định | Cần sửa cấu hình, retry không giải quyết |
| No route do VPN chưa lên | Chờ mạng hồi phục, không spam connect |
| Connect timeout do drop tạm thời | Có thể retry/bật endpoint fallback |
| TLS certificate/hostname mismatch | Thường không retry cùng cấu hình |
| Authentication denied | Không retry mù; refresh credentials theo policy |

Netty exception class không tự nói “transient/permanent”. Quyết định còn dựa vào cấu hình, lịch sử endpoint và tình trạng service.

## 14. Reconnect manager: một attempt tại một thời điểm

Một reconnect manager cần tránh nhiều attempt chạy song song ngoài ý muốn. Cấu trúc dưới đây dùng một executor sở hữu state và tạo Channel mới mỗi lần thử.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

public final class ReconnectManager {
    private final Bootstrap bootstrap;
    private final EventExecutor owner;
    private final String host;
    private final int port;

    // Mọi field bên dưới chỉ được truy cập trên owner.
    private boolean stopped;
    private boolean connecting;
    private int failures;
    private Channel active;
    private ScheduledFuture<?> scheduledRetry;

    public ReconnectManager(
            Bootstrap bootstrap, EventExecutor owner,
            String host, int port) {
        this.bootstrap = bootstrap;
        this.owner = owner;
        this.host = host;
        this.port = port;
    }

    public void start() {
        owner.execute(this::connectOnce);
    }

    private void connectOnce() {
        if (stopped || connecting || active != null) {
            return;
        }

        scheduledRetry = null;
        connecting = true;

        ChannelFuture future = bootstrap.connect(host, port);
        future.addListener((ChannelFutureListener) result ->
            owner.execute(() -> onConnectCompleted(result)));
    }

    private void onConnectCompleted(ChannelFuture result) {
        connecting = false;

        if (stopped) {
            result.channel().close();
            return;
        }

        if (!result.isSuccess()) {
            System.err.println("Connect failed: " + result.cause());
            scheduleRetry();
            return;
        }

        failures = 0;
        active = result.channel();

        active.closeFuture().addListener(ignored ->
            owner.execute(() -> {
                if (active == result.channel()) {
                    active = null;
                }
                scheduleRetry();
            }));
    }

    private void scheduleRetry() {
        if (stopped || connecting || active != null) {
            return;
        }
        if (scheduledRetry != null && !scheduledRetry.isDone()) {
            return;
        }

        long delay = Backoff.nextDelayMillis(++failures);
        scheduledRetry = owner.schedule(
            this::connectOnce, delay, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        owner.execute(() -> {
            stopped = true;
            if (scheduledRetry != null) {
                scheduledRetry.cancel(false);
            }
            if (active != null) {
                active.close();
            }
        });
    }
}
```

**Phạm vi minh họa:** code giả định `Bootstrap` đã được cấu hình hợp lệ và EventExecutor còn hoạt động. Production cần giới hạn retry budget, xử lý `bootstrap.connect()` ném exception đồng bộ hoặc bị reject, cancel connect in-flight khi stop, giải quyết race stop/completion, circuit breaker, metrics và shutdown đúng thứ tự. Phần xử lý lỗi xác thực/TLS nên quyết định retry theo policy chứ không retry vô điều kiện.

Nếu dùng `EventLoopGroup` chung cho nhiều client, đừng shutdown group chỉ vì một Channel failed; lifecycle group thuộc component tạo nó.

### 14.1. Khi nào reset backoff?

Có hai lựa chọn phổ biến:

- Reset khi TCP connect success.
- Reset sau khi session đạt READY và hoạt động ổn định đủ thời gian.

Nếu server TCP chấp nhận rồi đóng liên tục do lỗi authentication, reset ngay khi TCP connect success có thể khiến retry quá nhanh. Với client production, nên cân nhắc reset sau khi handshake/protocol ready ổn định.

## 15. IPv4, IPv6 và nhiều DNS answers

Hostname có thể trả cả bản ghi A và AAAA. Đừng mặc định OS/client sẽ chọn được địa chỉ phù hợp hoặc tự fallback nhanh từ mọi địa chỉ lỗi sang mọi địa chỉ khác.

Ví dụ:

```text
service.example
    A     192.0.2.20
    AAAA  2001:db8::20

Môi trường client:
    IPv4 route có
    IPv6 route không có
```

Nếu client chọn IPv6 trước và không fallback phù hợp, có thể gặp lỗi route/timeout dù IPv4 vẫn hoạt động.

### 15.1. Các câu hỏi cần kiểm tra

- Resolver trả những địa chỉ nào?
- Client đang dùng IPv4 hay IPv6?
- Hệ điều hành có route tương ứng không?
- Có proxy/NAT/load balancer giữa đường không?
- Khi một address thất bại, client có thử address khác không?
- Hostname được resolve lại ở mỗi reconnect hay cache quá lâu?

### 15.2. Happy Eyeballs và fallback

Các thuật toán kiểu Happy Eyeballs có thể giảm độ trễ khi một address family gặp sự cố bằng cách thử nhiều địa chỉ theo chiến lược phù hợp. Không giả định `Bootstrap.connect(host, port)` mặc định tự cung cấp đầy đủ chính sách Happy Eyeballs theo mọi phiên bản Netty, resolver và transport.

Nếu hệ thống cần multi-address dial, hãy thiết kế **deadline tổng**, giới hạn số concurrent attempts, hủy/đóng loser channels và chỉ chọn một winner để tránh leak hoặc gửi request trùng.

### 15.3. DNS TTL và dịch vụ đổi IP

Kubernetes/service discovery/load balancer có thể thay đổi backend IP. Một địa chỉ resolved quá sớm và được giữ mãi có thể stale. Chọn resolver/caching policy phù hợp, theo dõi TTL/negative cache và không coi DNS record là “không đổi trong suốt vòng đời JVM”.

## 16. TLS, SNI và proxy tạo thêm các lớp lỗi

Khi client dùng TLS, TCP connect tới IP/port chưa phải session ứng dụng sẵn sàng.

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant N as Network
    participant S as TLS Server
    C->>N: TCP connect
    N->>S: SYN / TCP handshake
    S-->>C: TCP connected
    C->>S: TLS ClientHello (SNI)
    S-->>C: TLS handshake / certificate
    Note over C: Validate certificate + hostname
    C->>S: Auth / application messages
```

Ví dụ đợi handshake Future (không block):

```java
SslHandler ssl = sslContext.newHandler(
    channel.alloc(), "api.service.example", 443);

channel.pipeline().addFirst("tls", ssl);

ssl.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("TLS handshake failed: " + future.cause());
        channel.close();
        return;
    }

    onSessionReady(channel);
});
```

Đây là ví dụ khái niệm về callback. Trong hệ thống thực, nên thêm `SslHandler` **khi khởi tạo pipeline trước khi có dữ liệu ứng dụng**, không tùy tiện thêm sau khi plaintext đã được ghi. Cấu hình TLS đúng hostname (SNI/endpoint verification) và trust policy ở client; đừng bỏ xác thực certificate chỉ để “sửa connect”.

### 16.1. Proxy thay đổi endpoint mà client thực sự connect

Nếu dùng HTTP CONNECT proxy hoặc SOCKS proxy, TCP connect có thể chỉ thiết lập tới proxy; sau đó còn một giai đoạn proxy handshake mới tới origin. Lỗi DNS có thể xảy ra ở proxy hoặc ở client tùy cấu hình. Cần quan sát proxy negotiation separately với TCP connect, TLS và application response.

Không suy ra “origin port mở” chỉ vì TCP connect tới proxy thành công.

## 17. Channel lifecycle và cleanup sau connect failure

Mỗi `Bootstrap.connect(...)` thường tạo một Channel mới. Attempt thất bại có thể tạo:

- Channel đã được đăng ký nhưng chưa active.
- Scheduled connect timeout task.
- DNS lookup hoặc listener chưa hoàn tất.
- Pending application state nếu caller đã tạo từ trước.
- Logging/tracing scope và metric timer cần kết thúc.

Khi attempt thất bại:

1. Ghi nguyên nhân và kết thúc span/metric.
2. Đóng Channel attempt nếu còn cần đóng theo lifecycle.
3. Hủy timeout/deadline task không còn cần thiết.
4. Fail/cancel mọi application promise gắn với attempt.
5. Release ByteBuf mà application còn sở hữu trong outbound queue tự quản.
6. Quyết định retry hoặc trả lỗi theo policy.
7. Không reuse Channel đã failed.

### 17.1. Ownership ByteBuf khi write thất bại

Khi caller chuyển một `ByteBuf` vào Netty outbound pipeline qua `writeAndFlush(buf)`, ownership theo contract của outbound pipeline không còn thuộc caller như trước. Đừng lập tức gọi `buf.release()` chỉ vì write future thất bại; framework/handler có trách nhiệm giải phóng message được tiếp nhận.

Nếu application **chưa thực sự bàn giao** buffer cho pipeline (ví dụ còn giữ trong queue riêng và connect fail), application vẫn chịu trách nhiệm release khi hủy.

### 17.2. Không shutdown EventLoopGroup trong exceptionCaught của một Channel

Một EventLoopGroup có thể phục vụ nhiều client connections. Khi một connection fail, đóng connection và xử lý retry; shutdown group chỉ khi component/application thực sự dừng.

## 18. Chẩn đoán lỗi tại môi trường thực

Khi một client báo `Connection refused` hoặc `No route to host`, cần kiểm tra **từ nơi client thực sự chạy** (host, container, pod, network namespace), không chỉ từ máy developer.

Các câu hỏi tuần tự:

1. Client thực sự dùng hostname và port nào?
2. Hostname resolve ra A/AAAA nào?
3. IP nào được thử; address family nào?
4. Có route tới subnet đó không?
5. Có firewall/network policy/security group không?
6. Server/listener có bind đúng interface/port không?
7. Có proxy/load balancer/sidecar giữa đường không?
8. Kết nối TCP thành công nhưng TLS/auth thất bại không?
9. Có nhiều attempt đồng thời hoặc retry storm không?

### 18.1. Lệnh hỗ trợ điều tra (chạy thủ công theo môi trường)

Ví dụ Linux:

```bash
# DNS, nếu công cụ có sẵn:
getent ahosts api.service.example
dig api.service.example A
dig api.service.example AAAA

# Route; áp dụng trên host hoặc container có lệnh ip:
ip route get 192.0.2.10
ip -6 route get 2001:db8::10

# Kiểm tra listener ở máy server:
ss -lnt

# Thử TCP connectivity tới endpoint có quyền truy cập:
nc -vz api.service.example 9000
```

Ví dụ Windows PowerShell:

```powershell
Resolve-DnsName api.service.example
Test-NetConnection api.service.example -Port 9000
Get-NetRoute
```

Các lệnh chỉ là ví dụ để người vận hành sử dụng. Không phải môi trường nào cũng cài sẵn `dig`, `nc`, `ss` hoặc cho phép mở raw network. Không dùng công cụ ping (ICMP) làm bằng chứng duy nhất rằng TCP port sẵn sàng: ICMP có thể bị chặn trong khi TCP vẫn hoạt động hoặc ngược lại.

**Không lấy IP tài liệu ví dụ để suy ra kết quả thật của mạng đang vận hành.**

### 18.2. Kiểm tra bind interface

Một TCP server Netty bind `127.0.0.1:9000` chỉ nhận kết nối loopback trên host đó. Nếu client ở máy khác, cần server bind interface phù hợp (ví dụ `0.0.0.0` nếu chính sách mạng cho phép) và firewall/network policy mở đúng luồng.

Không mặc định bind mọi interface là cách sửa tốt nhất: phải tuân thủ kiến trúc bảo mật và phạm vi expose service.

## 19. Observability: đo theo phase và outcome

Thay vì một counter `tcp_client_error_total` chung, nên có metric:

| Metric ví dụ | Ý nghĩa |
| --- | --- |
| `client_connect_attempts_total` | Số attempt |
| `client_connect_failures_total{kind=...}` | Phân loại failure |
| `client_dns_duration_seconds` | Duration resolution nếu instrument được |
| `client_tcp_connect_duration_seconds` | Thời gian TCP connect |
| `client_tls_handshake_duration_seconds` | Thời gian TLS handshake |
| `client_ready_duration_seconds` | Thời gian từ attempt tới application READY |
| `client_reconnect_delay_seconds` | Delay backoff đã lên lịch |
| `client_active_connections` | Connection đang hoạt động |
| `client_pending_requests` | Request đang chờ response |
| `client_circuit_breaker_state` | Trạng thái circuit breaker |

Lưu ý:

- `kind` nên là nhãn có cardinality thấp như DNS_FAILURE, CONNECT_TIMEOUT, NO_ROUTE, CONNECT_OS_ERROR, TLS_FAILURE.
- Không đặt raw hostname động, IP, exception message hoặc user ID tùy ý thành high-cardinality metric label.
- Dùng log/trace cho thông tin endpoint chi tiết được kiểm soát.
- Ghi attempt ID và phase để phân biệt hai kết nối khác nhau tới cùng hostname.
- Không đo chỉ latency của TCP nếu SLA thực sự là thời gian đạt READY.

### 19.1. Đọc đồ thị theo nguyên nhân

- DNS error tăng ở nhiều service cùng thời điểm → xem resolver hoặc network policy.
- Connection refused tăng ngay sau rollout → xem server readiness/listener/port.
- Connect timeout tăng theo một subnet → xem route/firewall/packet loss.
- TCP connect success cao nhưng TLS success thấp → xem cert/SNI/cipher/trust.
- Connect success ổn nhưng request timeouts tăng → xem server xử lý và backpressure.

Một biểu đồ “client timeout tăng” không đủ để quyết định tăng `CONNECT_TIMEOUT_MILLIS`.

## 20. Kiểm thử: EmbeddedChannel không tạo TCP connect thật

`EmbeddedChannel` rất hữu ích để kiểm thử inbound/outbound pipeline, codec, handler, exception propagation và cleanup logic. Nhưng nó không mở socket TCP tới hostname thật; do đó không thể dùng `EmbeddedChannel.writeInbound(...)` để tái hiện thực tế DNS failure, SYN timeout hoặc connection refused.

Chia testing thành ba lớp:

| Lớp | Phù hợp để kiểm thử |
| --- | --- |
| Unit test | Failure classifier, retry policy, deadline arithmetic |
| EmbeddedChannel | Handler exception/close, message lifecycle, pipeline behavior |
| Socket integration test | Connect success/refused, bind/port, TCP channel lifecycle, TLS |
| Controlled network test | Packet drop, no route, IPv4/IPv6 fallback, DNS outage, proxy failure |

### 20.1. Unit test classifier

```java
import io.netty.channel.ConnectTimeoutException;
import org.junit.jupiter.api.Test;

import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.UnknownHostException;

import static org.junit.jupiter.api.Assertions.*;

class ConnectFailureClassifierTest {
    @Test
    void distinguishesCommonCauses() {
        assertEquals(
            ConnectFailureClassifier.Kind.DNS_FAILURE,
            ConnectFailureClassifier.classify(
                new UnknownHostException("missing.invalid")));

        assertEquals(
            ConnectFailureClassifier.Kind.CONNECT_TIMEOUT,
            ConnectFailureClassifier.classify(
                new ConnectTimeoutException("connect timed out")));

        assertEquals(
            ConnectFailureClassifier.Kind.NO_ROUTE,
            ConnectFailureClassifier.classify(
                new NoRouteToHostException("no route")));

        assertEquals(
            ConnectFailureClassifier.Kind.OS_CONNECT_ERROR,
            ConnectFailureClassifier.classify(
                new ConnectException("Connection refused")));
    }

    @Test
    void followsNestedCause() {
        RuntimeException wrapped = new RuntimeException(
            "connect stage failed",
            new UnknownHostException("missing.invalid"));

        assertEquals(
            ConnectFailureClassifier.Kind.DNS_FAILURE,
            ConnectFailureClassifier.classify(wrapped));
    }
}
```

Đây là test **logic phân loại**; nó không thực hiện DNS lookup và không chứng minh các exception tương ứng sẽ xuất hiện ở mọi OS.

### 20.2. Socket integration test kết nối localhost thành công

Ví dụ JUnit 5 dùng Netty server socket lắng nghe trên port do OS chọn, rồi dùng Netty client connect tới port đó:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectIntegrationTest {
    @Test
    void connectsToLocalListeningServer() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        NioEventLoopGroup clientWorkers = new NioEventLoopGroup(1);

        Channel server = null;
        Channel client = null;
        try {
            server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new io.netty.channel.ChannelInitializer<
                        io.netty.channel.socket.SocketChannel>() {
                    @Override
                    protected void initChannel(
                            io.netty.channel.socket.SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                })
                .bind("127.0.0.1", 0).sync().channel();

            int port = ((InetSocketAddress)
                server.localAddress()).getPort();

            client = new Bootstrap()
                .group(clientWorkers)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .handler(new ChannelInboundHandlerAdapter())
                .connect("127.0.0.1", port)
                .sync().channel();

            assertTrue(client.isActive());
        } finally {
            if (client != null) {
                client.close().sync();
            }
            if (server != null) {
                server.close().sync();
            }
            clientWorkers.shutdownGracefully().sync();
            serverWorkers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Các lệnh `sync()` ở test thread là chấp nhận được, nhưng không sao chép vào EventLoop callback. Test này kiểm tra path connect thành công trên loopback, không phải kiểm thử tất cả firewall hoặc điều kiện mạng thực tế.

### 20.3. Connection refused và connect timeout cần test thế nào?

**Connection refused:** có thể dùng một port loopback chắc chắn không có listener trong môi trường test kiểm soát. Tuy nhiên, lấy ephemeral port rồi đóng server socket trước khi connect là cách **có race** vì process khác có thể chiếm lại port. Với CI ổn định, dùng network fixture chuyên biệt hoặc server controllable thay vì chọn một port ngẫu nhiên rồi giả định nó luôn trống.

**Connect timeout:** không dùng một IP Internet tùy tiện để assert timeout chắc chắn. Dùng hệ thống test có network fault injection/packet drop kiểm soát hoặc test timeout policy bằng mock/failed future. Cần phân biệt timeout của connect future với overall deadline mà client tự quản lý.

**DNS:** dùng resolver stub/fake hoặc DNS test server có chủ đích để mô phỏng NXDOMAIN, timeout và nhiều A/AAAA. Không phụ thuộc trạng thái DNS public để viết unit test.

### 20.4. Test lỗi sau connect

Với `EmbeddedChannel`, có thể test handler đóng channel khi exception được propagate:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.timeout.ReadTimeoutException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FailureHandlerTest {
    @Test
    void closesChannelOnReadTimeoutEvent() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx,
                        Throwable cause) {
                    ctx.close();
                }
            }
        );

        try {
            channel.pipeline().fireExceptionCaught(
                ReadTimeoutException.INSTANCE);
            channel.runPendingTasks();
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test này chứng minh exception handler đóng Channel trong pipeline, **không** mô phỏng DNS, route hoặc TCP connect failure.

## 21. Tình huống thực tế: lỗi kết nối sau deploy

Giả sử một dịch vụ Netty client nối tới `orders-api.service.local:9443`. Sau rollout, nhiều client báo lỗi.

### Tình huống A — lỗi tên miền

- Log có `UnknownHostException`.
- Pod mới không resolve được service hostname.
- Không có connect attempt tới IP cụ thể.

Hướng điều tra: DNS service, search domain, cấu hình tên, resolver/caching và network policy tới DNS.

### Tình huống B — từ chối kết nối

- Hostname resolve thành IP hợp lệ.
- TCP connect fail nhanh kiểu `Connection refused`.
- Service rollout chưa mở listener ở port 9443 hoặc targetPort mapping sai.

Hướng điều tra: readiness, bind interface, service endpoints, container port, sidecar/proxy.

### Tình huống C — không có route hoặc network path hỏng

- DNS trả IP.
- Client báo no route/network unreachable, hoặc nhiều attempt timeout từ một subnet.
- Các client ở subnet khác vẫn connect được.

Hướng điều tra: route table, VPN, overlay, IPv4/IPv6, firewall/security group/network policy.

### Tình huống D — TLS fail sau connect success

- TCP connect success.
- `SslHandler.handshakeFuture()` fail.
- Chứng chỉ không phù hợp hostname hoặc truststore thiếu CA.

Hướng điều tra: certificate chain, endpoint verification, SNI, TLS versions và cipher compatibility. **Không tăng TCP connect timeout để sửa certificate mismatch.**

## 22. Checklist xử lý kết nối thất bại trong production

1. Có phân biệt hostname input và resolved IP đã chọn không?
2. Failure thuộc DNS, TCP connect, TLS, authentication hay request phase?
3. Có lưu nguyên nhân từ `connectFuture.cause()` không?
4. Có phân loại nested causes thay vì chỉ đọc exception message?
5. `CONNECT_TIMEOUT_MILLIS` được cấu hình theo yêu cầu hệ thống chưa?
6. DNS resolver có timeout, caching và TTL phù hợp chưa?
7. Có overall deadline từ bắt đầu attempt tới READY không?
8. Channel failed có được đóng và bỏ đúng lifecycle không?
9. Retry có backoff, jitter, retry budget và circuit breaker không?
10. Lỗi cấu hình cố định có bị retry liên tục không?
11. Có nhiều A/AAAA và khả năng fallback phù hợp không?
12. Client có đang chạy trong container/VPN/network namespace khác môi trường debug không?
13. Server có listen đúng port/interface và đã readiness chưa?
14. TLS certificate/SNI/hostname verification có được cấu hình đúng không?
15. Khi stop client, có hủy retry task và connect in-flight không?
16. EventLoopGroup có được quản lý ở component sở hữu, không shutdown nhầm không?
17. Có metric theo phase và reason với cardinality thấp không?
18. Có test unit, socket integration và controlled network cho những lỗi khác nhau không?

## 23. Những ngộ nhận và lỗi phổ biến

**Lỗi 1 — Connect timeout là DNS timeout.** Không. Cần timeout resolution riêng và overall deadline nếu cần.

**Lỗi 2 — Connect future success nghĩa là server sẵn sàng nghiệp vụ.** Không. TLS và authentication có thể chưa xong.

**Lỗi 3 — Refused và timed out giống nhau.** Không. Refused thường là phản hồi từ chối; timeout thường là không hoàn tất trong hạn định.

**Lỗi 4 — No route chứng minh server đã chết.** Không. Nó chỉ ra vấn đề reachability theo báo cáo của network stack.

**Lỗi 5 — Tất cả ConnectException đều là Connection refused.** Không. Message/errno khác nhau theo OS.

**Lỗi 6 — Chỉ bắt exceptionCaught là đủ.** Không. Connect Future là nguồn lỗi trực tiếp cho connect attempt.

**Lỗi 7 — Gọi sync/await trong EventLoop.** Có thể block I/O của nhiều channel.

**Lỗi 8 — Retry ngay, không giới hạn.** Tạo reconnect storm.

**Lỗi 9 — Dùng Channel failed để retry.** Cần connect attempt mới, Channel mới.

**Lỗi 10 — DNS TTL không quan trọng với reconnect.** IP có thể thay đổi và cache có thể stale.

**Lỗi 11 — SO_KEEPALIVE thay thế application timeout.** OS keepalive không đảm bảo phát hiện lỗi kịp SLA ứng dụng.

**Lỗi 12 — ReadTimeoutHandler thay thế connect timeout.** Chúng theo dõi những điều kiện khác nhau.

**Lỗi 13 — Bỏ kiểm tra certificate để “connect cho được”.** Làm yếu TLS security mà không sửa TCP root cause.

**Lỗi 14 — EmbeddedChannel test được SYN timeout.** Nó không mở TCP socket thật.

**Lỗi 15 — Ping thành công thì port TCP chắc chắn mở.** ICMP và TCP có đường xử lý/chính sách khác nhau.

**Lỗi 16 — Hủy Future là hủy mọi công việc bên ngoài ngay lập tức.** Cancellation có giới hạn và có thể có callback muộn.

## 24. Bài tập và câu hỏi tự kiểm tra

1. Phân biệt các giai đoạn DNS, TCP connect, TLS handshake và response timeout.
2. `CONNECT_TIMEOUT_MILLIS` kiểm soát giai đoạn nào, và không bao trùm giai đoạn nào?
3. Vì sao `UnknownHostException` không có nghĩa port server đóng?
4. Vì sao DNS resolve thành công vẫn có thể `NoRouteToHostException`?
5. Connection refused khác timeout về tín hiệu mạng và thời điểm lỗi như thế nào?
6. Vì sao `ConnectException` không nên luôn được gắn nhãn `REFUSED`?
7. `connectFuture.cause()` và `exceptionCaught()` khác nhau ra sao?
8. Khi `connectFuture.isSuccess()` là true, những gì vẫn có thể thất bại?
9. Nếu client có cả A và AAAA, điều gì xảy ra khi IPv6 không có route?
10. Tại sao không mặc định mọi phiên bản Netty có Happy Eyeballs?
11. Vì sao tổng latency DNS + TCP + TLS có thể vượt `CONNECT_TIMEOUT_MILLIS`?
12. `System.nanoTime()` phù hợp hơn wall clock thế nào khi tính deadline?
13. Vì sao retry ngay lập tức nguy hiểm khi hàng nghìn client reconnect?
14. Khi nào không nên retry cùng cấu hình, ví dụ lỗi certificate?
15. Vì sao Channel đã connect fail không nên reuse cho attempt mới?
16. Ai chịu trách nhiệm shutdown EventLoopGroup khi một channel failed?
17. Cần release ByteBuf ở đâu nếu connection fail trước khi application bàn giao buffer?
18. Những metric nào giúp phân biệt DNS outage và lỗi TLS?
19. Vì sao test một IP public không bảo đảm tạo `ConnectTimeoutException`?
20. EmbeddedChannel phù hợp cho loại test nào; socket integration cần cho điều gì?

**Bài tập A — Phân loại lỗi:** viết unit test cho `ConnectFailureClassifier`, thêm nested cause và các lỗi từ socket/SSL. Đảm bảo phân loại không dựa vào text OS quá mức.

**Bài tập B — TCP client:** dùng `Bootstrap` và `NioSocketChannel` với `CONNECT_TIMEOUT_MILLIS`. Kết nối tới một TCP server loopback controllable; quan sát connect Future, channelActive, closeFuture và dọn tài nguyên.

**Bài tập C — Reconnect:** triển khai backoff + jitter + retry budget, ghi metric attempt rate. Mô phỏng server restart và kiểm tra client không tạo nhiều attempt đồng thời.

**Bài tập D — DNS/IPv6:** dùng resolver stub trả nhiều A/AAAA; kiểm tra address selection, IP fallback, caching TTL và overall deadline; không phụ thuộc DNS public.

**Bài tập E — TLS:** kết nối tới test server TLS với certificate đúng và sai hostname. Xác minh TCP connect có thể thành công trong cả hai trường hợp, nhưng handshake/verification quyết định trạng thái READY.

**Bài tập F — Fault injection:** trong môi trường test có quyền kiểm soát firewall, mô phỏng REJECT và DROP rồi so sánh elapsed time, exception class và metric. Không thay network policy production để làm bài tập.

## 25. Ghi nhớ

**DNS failure, no route, connection refused, connect timeout và TLS failure là các tình huống khác nhau.** Netty TCP client cần phân biệt chúng bằng giai đoạn, `ChannelFuture.cause()`, cause chain và bằng chứng network, thay vì coi tất cả là “timeout”. `ChannelOption.CONNECT_TIMEOUT_MILLIS` áp dụng cho TCP connect, không phải bảo đảm deadline tổng DNS + TLS + authentication. Khi kết nối lỗi, đóng Channel đúng lifecycle, không block EventLoop, retry bằng Channel mới với backoff/jitter/budget và không retry mù các lỗi cấu hình cố định. Để đánh giá đúng, dùng unit test cho classifier, EmbeddedChannel cho handler, socket integration cho connect thật và controlled network tests cho timeout/route/DNS. Hệ thống ổn định đòi hỏi timeout theo từng phase, overall deadline phù hợp SLA, monitoring có ngữ cảnh và cleanup nhất quán.
