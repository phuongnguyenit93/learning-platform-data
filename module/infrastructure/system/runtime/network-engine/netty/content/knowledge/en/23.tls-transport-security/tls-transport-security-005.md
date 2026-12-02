# mTLS và xác minh danh tính hai phía

## 1. Tại sao HTTPS một chiều chưa đủ cho mọi hệ thống?

Trong TLS thông thường, **client xác thực server**: client kiểm tra chứng chỉ, chuỗi tin cậy, thời hạn, tên máy chủ và chính sách TLS trước khi gửi dữ liệu nhạy cảm. Server thường không cần client trình bày chứng chỉ X.509; danh tính người dùng có thể được kiểm tra sau đó bằng token, session hoặc thông tin đăng nhập ở tầng ứng dụng.

Trong **mutual TLS (mTLS)**, quá trình bắt tay còn yêu cầu **server xác thực chứng chỉ của client**. Hai bên cùng chứng minh quyền sở hữu khóa riêng tương ứng với chứng chỉ của mình; mỗi phía kiểm tra chứng chỉ của đối tác theo vùng tin cậy và chính sách phù hợp.

~~~text
              KẾT NỐI TLS THÔNG THƯỜNG
 Client                                          Server
   |---- TLS hello / key agreement -------------->|
   |<--- server certificate + proof ---------------|
   |     kiểm tra CA, SAN/hostname, validity       |
   |===== kênh mã hóa với server đã xác thực =======|
   |---- token/session ở tầng ứng dụng ----------->|

                       KẾT NỐI mTLS
 Client                                          Server
   |---- TLS hello / key agreement -------------->|
   |<--- server certificate + proof ---------------|
   |     client xác thực đúng SERVER               |
   |<--- yêu cầu client certificate ---------------|
   |---- client certificate + proof -------------->|
   |     server xác thực đúng CLIENT               |
   |===== kênh TLS bảo vệ hai danh tính ============|
   |---- yêu cầu ứng dụng sau khi authorize ------>|
~~~

Sơ đồ mô tả mục tiêu logic, không phải thứ tự chính xác của mọi message trong TLS 1.2 và TLS 1.3. Trong TLS 1.3, chi tiết handshake được tổ chức khác TLS 1.2 và phần lớn dữ liệu handshake sau ServerHello được mã hóa.

Bài thuộc chương **TLS và bảo mật đường truyền**, trong module **RUNTIME_NETWORK_ENGINE_NETTY**. Phạm vi là triển khai client/server mạng bất đồng bộ với Netty: cấu hình `SslContext`/`SslHandler`, chứng chỉ X.509, xử lý handshake bằng Future trên `EventLoop`, kết hợp `ChannelPipeline`, và kiểm soát `ByteBuf`, timeout, backpressure và các trường hợp thất bại.

**Mục tiêu sau bài học:** cấu hình được mTLS thật trên Netty 4.x, phân biệt tin cậy chứng chỉ với quyền nghiệp vụ, không gửi dữ liệu trước khi handshake/ủy quyền xong và biết kiểm chứng server/client đang xác thực đúng peer.

## 2. mTLS thực sự bảo đảm điều gì?

| Tính chất | mTLS cung cấp khi cấu hình đúng | mTLS không tự cung cấp |
| --- | --- | --- |
| Mã hóa đường truyền | Bảo vệ tính bí mật của dữ liệu trên kết nối | Mã hóa dữ liệu khi lưu trong database/log |
| Toàn vẹn dữ liệu | TLS phát hiện sửa đổi trên đường truyền | Kiểm soát dữ liệu xấu do peer hợp lệ gửi |
| Server authentication | Client kiểm tra server certificate/hostname | Bảo đảm API server không có lỗ hổng logic |
| Client authentication | Server xác thực peer sở hữu client private key hợp lệ | Xác định mọi quyền được cấp cho client |
| Kênh riêng cho một phiên | Khóa phiên và tính chất handshake theo phiên TLS | Danh tính người dùng cuối đứng sau proxy |
| Network identity | Xác thực workload/device được cấp chứng chỉ | Chặn mọi mối đe dọa khi máy có khóa bị xâm phạm |

mTLS thường phù hợp với service-to-service, agent quản trị, worker nội bộ, IoT thiết bị được provision chứng chỉ, và API cần bằng chứng mật mã về danh tính client.

**Quan trọng nhất:** **authentication không đồng nghĩa authorization.** Chứng chỉ có chữ ký hợp lệ từ CA tin cậy chỉ trả lời “peer có khóa của một chứng chỉ được tin cậy”. Application vẫn phải quyết định peer có quyền gọi `/admin`, nhận dữ liệu tenant nào, hoặc thực hiện lệnh nào.

Một client được xác thực bằng mTLS vẫn có thể gửi payload sai, spam request, truy cập tài nguyên vượt quyền hoặc sở hữu chứng chỉ đã bị lộ. Vì vậy cần quota, permission mapping, audit và lifecycle riêng.

## 3. Các bên và các vật liệu mật mã

Trong triển khai mTLS, thường có bốn loại vật liệu:

| Vật liệu | Ai giữ? | Mục đích |
| --- | --- | --- |
| Server certificate chain | Server trình bày cho client | Khẳng định khóa công khai/danh tính server |
| Server private key | Chỉ server, quản lý bí mật | Chứng minh sở hữu server certificate |
| Client certificate chain | Client trình bày cho server | Khẳng định khóa công khai/danh tính client |
| Client private key | Chỉ client, quản lý bí mật | Chứng minh sở hữu client certificate |
| Trust anchors / CA certificates | Bên xác thực giữ | Xác thực chuỗi chứng chỉ của peer |

Đối với một server Netty:

- `keyManager(serverCert, serverPrivateKey)` cung cấp **danh tính server**.
- `trustManager(clientCa)` xác định tập **client certificates được tin cậy**.
- `clientAuth(ClientAuth.REQUIRE)` khiến server yêu cầu chứng chỉ client trong handshake.

Đối với một client Netty:

- `keyManager(clientCert, clientPrivateKey)` cung cấp **danh tính client**.
- `trustManager(serverCa)` xác định server certificates được tin cậy.
- **Hostname verification** xác nhận chứng chỉ của server khớp tên endpoint dự định kết nối. Chỉ cấu hình trustManager chưa đủ.

### Hai CA có bắt buộc khác nhau không?

Không bắt buộc. Một tổ chức có thể dùng cùng trust hierarchy hoặc hai trust domains tách biệt. Tuy nhiên, **tách chính sách phát hành server/client** thường hữu ích vì giảm blast radius và đơn giản hóa quản lý EKU, SAN, rotation và thu hồi.

Nếu một CA cấp chứng chỉ cho cả client lẫn server, vẫn phải kiểm tra **Extended Key Usage (EKU)**, identity và authorization; đừng coi mọi certificate ký bởi CA đó đều được dùng làm bất cứ loại peer nào.

## 4. X.509: chain, SAN, EKU và thời hạn

Một chứng chỉ X.509 chứa nhiều trường, nhưng một số đặc biệt quan trọng với mTLS:

| Thuộc tính | Cần kiểm tra |
| --- | --- |
| Subject | Metadata danh tính truyền thống; không dùng CN thay SAN tùy tiện |
| Subject Alternative Name (SAN) | DNS/IP/URI identity theo policy |
| Issuer | CA phát hành; phải tạo chain hợp lệ tới trust anchor |
| Validity | `notBefore` và `notAfter`; tránh chứng chỉ chưa hiệu lực/hết hạn |
| Basic Constraints | CA certificate có quyền phát hành chứng chỉ khác hay không |
| Key Usage / Extended Key Usage | Mục đích dùng khóa: serverAuth/clientAuth khi policy yêu cầu |
| Signature / key algorithm | Thuật toán và độ mạnh mật mã phù hợp policy |
| Serial number / revocation metadata | Phục vụ kiểm toán, thu hồi và điều tra |

### Server name: SAN quan trọng hơn CN

Nếu client kết nối tới `api.service.example`, chứng chỉ server phải có danh tính tương thích với tên này, ví dụ SAN DNS `api.service.example`. Nếu kết nối bằng IP, policy xác thực phải xem xét SAN loại IP tương ứng. Không dùng thao tác “trust all” hay tắt hostname verification chỉ để giải quyết một certificate có SAN sai.

Ví dụ danh tính:

~~~text
Server certificate:
  DNS SAN: api.service.example
  EKU: serverAuth
  Issuer: Server-Intermediate-CA

Client certificate:
  URI SAN: spiffe://corp.example/ns/payments/sa/order-client
  EKU: clientAuth
  Issuer: Client-Intermediate-CA
~~~

URI kiểu SPIFFE ở đây chỉ minh họa một **định danh workload**; để dùng thực tế phải thống nhất issuer, trust domain, workload provisioning và chính sách authorization. Không được suy ra một URI bất kỳ trong chứng chỉ là tin cậy nếu chưa xác thực chain và policy.

### Trust anchor không phải whitelist người dùng

Nếu server tin cậy toàn bộ `Client-CA`, có thể có hàng nghìn client certificates hợp lệ. Việc chỉ qua được TLS chain validation không có nghĩa client nào cũng được gọi mọi endpoint.

Một hệ thống cần ánh xạ danh tính đã xác thực, ví dụ:

~~~text
Trusted certificate chain
         +
Required clientAuth EKU
         +
URI SAN = spiffe://corp.example/ns/payments/sa/order-client
         |
         v
Application principal: "orders-client"
         |
         v
Allowed operation: publish-order-status
~~~

Đừng cấp quyền bằng cách tìm substring trong `Subject DN` hoặc kiểm tra `CN.contains("admin")`. Cần xác định chính xác loại SAN, chuẩn hóa danh tính và kiểm tra đầy đủ identity được phép.

## 5. Handshake mTLS: thứ tự xác minh và điểm READY

Một kết nối TLS có các giai đoạn khác nhau:

~~~text
TCP CONNECTING
    |
    v
TCP ACTIVE
    |
    v
TLS HANDSHAKING
    |
    +-- Server validates client certificate
    |
    +-- Client validates server chain + endpoint identity
    |
    v
TLS AUTHENTICATED
    |
    v
APP AUTHORIZATION (principal/permissions)
    |
    v
APPLICATION READY
    |
    +-- Data frames / business requests
    |
    v
DRAINING / CLOSING
~~~

**`Channel.isActive() == true` không có nghĩa mTLS đã thành công.** Nó chỉ cho biết TCP Channel đang active. Để biết TLS handshake đã hoàn tất, dùng `SslHandler.handshakeFuture()` hoặc xử lý `SslHandshakeCompletionEvent`.

Trên **server**, TLS handshake thành công thường cho biết peer certificate đã qua kiểm tra chain và điều kiện `ClientAuth.REQUIRE`. Tuy nhiên, bước **app authorization** theo principal/SAN/allowlist phải được thực hiện trước khi chấp nhận thông điệp nhạy cảm.

Trên **client**, TLS handshake thành công chỉ đủ ý nghĩa sau khi TLS engine đã được cấu hình **hostname verification** và trust policy đúng. Nếu tắt kiểm tra hostname, client vẫn có thể bắt tay thành công với một certificate khác nhưng được cấp bởi cùng CA tin cậy.

### ConnectFuture khác HandshakeFuture

| Future/event | Ý nghĩa | Đủ để gửi dữ liệu nhạy cảm? |
| --- | --- | --- |
| `Bootstrap.connect()` Future | TCP kết nối thành công | Chưa |
| `SslHandler.handshakeFuture()` | TLS handshake thành công/thất bại | Chỉ sau khi TLS peer validation đúng và authorization cần thiết |
| Application authorization result | Identity được phép theo chính sách | Thường là điều kiện cuối trước READY |
| `ChannelFuture` của write | Bytes được pipeline xử lý ở mức write | Không chứng minh peer đã xử lý nghiệp vụ |

Đừng gọi `sync()`/`get()`/`join()` trong I/O `EventLoop` để đợi các Future trên. Dùng listeners và state machine bất đồng bộ.

## 6. Thiết lập bộ chứng chỉ và trust policy cho bài lab

Giả sử có các file được cấp bởi một PKI nội bộ:

~~~text
server-ca.pem       Root/intermediate CA dùng để tin server
server-chain.pem    Server leaf + intermediate chain đúng thứ tự
server-key.pem      Server private key (bí mật)

client-ca.pem       CA được server tin để xác thực client
client-chain.pem    Client leaf + intermediate chain đúng thứ tự
client-key.pem      Client private key (bí mật)
~~~

Server có SAN DNS `api.service.example` và EKU `serverAuth`. Client có URI SAN `spiffe://corp.example/ns/payments/sa/order-client` và EKU `clientAuth`. CA chain, SAN và mục đích dùng khóa phải được kiểm tra theo chính sách của tổ chức.

**Không đưa private key thật vào Git**, Markdown, log, CI artifact không bảo vệ, Docker image public hoặc client-side JavaScript. Các PEM trong ví dụ là đường dẫn đến secrets được quản lý bởi cơ chế deploy; không tự generate khóa/chứng chỉ production theo mẫu thiếu kiểm soát.

### Kiểm chứng độc lập bằng OpenSSL

Các lệnh sau minh họa cách kiểm tra offline những chứng chỉ do PKI cấp; chạy từ môi trường được phép và kiểm tra phiên bản OpenSSL:

~~~bash
# Xem validity, SAN, issuer và EKU (không in private key).
openssl x509 -in server-chain.pem -noout -text
openssl x509 -in client-chain.pem -noout -text

# Kiểm tra chain + EKU + hostname server.
openssl verify -purpose sslserver -verify_hostname api.service.example \
  -CAfile server-ca.pem server-chain.pem

# Kiểm tra chain + EKU client; authorization SAN là bước khác.
openssl verify -purpose sslclient \
  -CAfile client-ca.pem client-chain.pem
~~~

Nếu chain có intermediate certificates, lệnh verify có thể cần thêm tham số `-untrusted intermediates.pem` và file CAfile phù hợp. Lệnh thành công **không tự chứng minh** application principal được phép; nó cũng không thay thế việc test TLS handshake đầy đủ trong Netty.

### Kế hoạch tin cậy tối thiểu

- Client chỉ tin CA/certificates server theo vùng trust được phép.
- Server chỉ tin CA/certificates client theo vùng trust được phép.
- Không dùng `InsecureTrustManagerFactory.INSTANCE` hay trust-all hostname verifier.
- Tách quyền đọc private key bằng secret manager và hệ thống phân quyền.
- Có rotation plan, expiration alert và chiến lược xử lý revocation theo môi trường.

## 7. Netty server: yêu cầu chứng chỉ client bằng ClientAuth.REQUIRE

Trên Netty 4.x, `SslContextBuilder.forServer(...)` tạo cấu hình TLS cho server. Muốn mTLS, cần cả **server identity**, **trusted client CA** và **bắt buộc client certificate**.

~~~java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

public final class MtlsContexts {

    private MtlsContexts() {}

    public static SslContext serverContext() throws Exception {
        return SslContextBuilder.forServer(
                new File("server-chain.pem"),
                new File("server-key.pem"))
            .sslProvider(SslProvider.JDK)
            .trustManager(new File("client-ca.pem"))
            .clientAuth(ClientAuth.REQUIRE)
            .protocols("TLSv1.3")
            .build();
    }

    public static SslContext clientContext() throws Exception {
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File("server-ca.pem"))
            .keyManager(
                new File("client-chain.pem"),
                new File("client-key.pem"))
            .protocols("TLSv1.3")
            .build();
    }
}
~~~

Đây là ví dụ **TLS 1.3 trên JDK hỗ trợ (chẳng hạn Java 11+)**; cần xác minh cipher suites, provider, certificate algorithms và khả năng tương thích với runtime cụ thể. Trong môi trường cần TLS 1.2, chính sách protocol phải được quản lý rõ, không bật các phiên bản TLS lỗi thời để “làm cho bắt tay chạy”.

### Ý nghĩa từng dòng server

- `forServer(serverChain, serverKey)`: server trình chứng chỉ và chứng minh sở hữu private key.
- `sslProvider(SslProvider.JDK)`: chọn JDK TLS provider để ví dụ dùng cách cấu hình `SSLParameters` nhất quán; Netty có thể hỗ trợ OpenSSL provider tùy deployment.
- `trustManager(clientCa)`: server chỉ chấp nhận chain client phù hợp trust anchors/policy.
- `clientAuth(ClientAuth.REQUIRE)`: yêu cầu chứng chỉ client trong TLS handshake.
- `protocols("TLSv1.3")`: chọn protocol phù hợp lab.

**Nếu chỉ gọi `keyManager()`/`forServer()` mà thiếu `ClientAuth.REQUIRE`, đó thường chỉ là TLS xác thực server**, không phải mTLS đầy đủ.

### NONE, OPTIONAL và REQUIRE khác gì?

| ClientAuth mode | Server yêu cầu client cert? | Hợp với endpoint bắt buộc mTLS? |
| --- | --- | --- |
| `ClientAuth.NONE` | Không yêu cầu | Không |
| `ClientAuth.OPTIONAL` | Có thể yêu cầu, peer có thể không có cert | Không nếu mọi request phải xác thực client |
| `ClientAuth.REQUIRE` | Bắt buộc peer trình client certificate hợp lệ | Có |

Nếu policy chỉ áp dụng mTLS cho một số endpoint, đừng nhầm rằng một connection TLS đã bắt tay với `OPTIONAL` có thể tự chuyển thành `REQUIRE` cho từng message tùy tiện. Cần thiết kế listener/port/route hoặc negotiation phù hợp ngay từ trước khi nhận dữ liệu bảo vệ; TLS 1.3 post-handshake client authentication là tính năng riêng, không được giả định stack HTTP/Netty nào cũng hỗ trợ và cấu hình an toàn.

## 8. Netty client: tin CA server và bắt buộc hostname verification

Ở phía client, cấu hình `trustManager(serverCa)` và `keyManager(clientCert,clientKey)` chỉ là hai phần. Cần **kích hoạt xác minh endpoint hostname** trên `SSLEngine` trước khi TLS handshake bắt đầu.

~~~java
import io.netty.channel.Channel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import java.util.Collections;

public final class ClientTlsInitializer {

    public static SslHandler newVerifiedClientSslHandler(
            SslContext clientContext,
            Channel channel,
            String expectedHost,
            int port) {

        // expectedHost phải lấy từ cấu hình endpoint đã được kiểm soát,
        // không lấy tùy tiện từ Host header của một request chưa tin cậy.
        SslHandler tls = clientContext.newHandler(
            channel.alloc(), expectedHost, port);

        SSLParameters params = tls.engine().getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");

        // Với tên DNS, dùng SNI nhất quán với endpoint cần xác thực.
        params.setServerNames(Collections.singletonList(
            new SNIHostName(expectedHost)));

        // Thiết lập trước khi add SslHandler và bắt đầu handshake.
        tls.engine().setSSLParameters(params);
        return tls;
    }
}
~~~

Ví dụ này dành cho **DNS hostname**, không phải một IP literal. Nếu cần kết nối bằng IP, xử lý SAN loại IP và SNI theo quy tắc của TLS provider: không tạo `SNIHostName` từ IP tùy tiện. Có thể kết nối TCP tới địa chỉ IP đã định tuyến nhưng vẫn dùng hostname dịch vụ chuẩn làm `expectedHost` để xác thực/SNI khi policy cho phép.

### Vì sao trustManager chưa đủ?

Một CA nội bộ có thể cấp cả:

~~~text
api.service.example
metrics.service.example
admin.service.example
~~~

Nếu client chỉ kiểm tra chain tới CA mà **không kiểm tra hostname**, một server khác có certificate hợp lệ nhưng SAN của `metrics.service.example` có thể bị nhầm với `api.service.example` trong tình huống endpoint bị chuyển hướng/đánh tráo.

Chứng chỉ server phải vừa có chain được tin, vừa khớp **expected hostname**. Với client SSL engine dùng TLS 1.3 + JDK provider, `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` là cách chuẩn để bật endpoint identification cho hostname trong nhiều trường hợp Netty low-level, nơi không có lớp HTTP client tự làm sẵn.

### Tránh một cấu hình giả an toàn

~~~java
// Không làm trong production:
SslContextBuilder.forClient()
    .trustManager(InsecureTrustManagerFactory.INSTANCE);

// Cũng không bỏ qua hostname verification chỉ để qua bài test.
~~~

Tương tự, đừng chỉ bật SNI rồi coi như hostname verification đã hoàn tất. **SNI nói server nên chọn certificate nào; hostname verification quyết định certificate đó có đúng với server mà client muốn kết nối không.**

## 9. ServerBootstrap: một TCP pipeline có TLS trước application framing

Một ứng dụng Netty có thể dùng mTLS với bất kỳ protocol ứng dụng hợp lệ: HTTP/1.1, HTTP/2, custom TCP length-prefixed hoặc một dòng UTF-8. Để quan sát rõ ownership/lifecycle, ví dụ dưới dùng **line-delimited TCP protocol** thay vì nhầm giữa mTLS và HTTP headers.

Pipeline server:

~~~text
TCP SocketChannel
     |
     v
SslHandler (mTLS, ClientAuth.REQUIRE)
     |
     v
LineBasedFrameDecoder(maxLineLength = 8192)
     |
     v
StringDecoder(UTF-8)
     |
     v
AuthenticatedLineServerHandler
     |
     +-- outbound response --> StringEncoder --> SslHandler --> TCP
~~~

Đoạn bootstrap:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;

import java.nio.charset.StandardCharsets;

public final class MtlsLineServer {

    public static void main(String[] args) throws Exception {
        SslContext tlsContext = MtlsContexts.serverContext();
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("ssl",
                                tlsContext.newHandler(ch.alloc()))
                            .addLast("line-frame",
                                new LineBasedFrameDecoder(8192))
                            .addLast("string-decoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("string-encoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("auth-app",
                                new AuthenticatedLineServerHandler());
                    }
                });

            Channel server = bootstrap.bind(8443).sync().channel();
            System.out.println("mTLS TCP server on 8443");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

`MtlsContexts` được định nghĩa ở phần 7; `AuthenticatedLineServerHandler` ở phần sau. Các lời gọi blocking `sync()` chỉ nằm trong `main()`, không nằm trên I/O `EventLoop`. Nếu dùng HTTP trong dự án thật, hãy thay line decoder/string codecs bằng HTTP codecs tương ứng; **SslHandler vẫn ở phía HEAD**.

### Tại sao StringEncoder đứng trước application handler?

Outbound chạy từ handler gọi `ctx.writeAndFlush(...)` **ngược về HEAD**. Nhờ đặt StringEncoder ở phía HEAD so với application handler, một outbound Java String được encode thành ByteBuf trước khi đi qua `SslHandler`. `LineBasedFrameDecoder` inbound chỉ phân tách dòng; khi ghi response, ví dụ chủ động thêm `\n`.

### Chú ý TLS handshake timeout

`SslHandler` hỗ trợ handshake timeout; cần chọn giới hạn hữu hạn theo môi trường:

~~~java
SslHandler ssl = tlsContext.newHandler(ch.alloc());
ssl.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addLast("ssl", ssl);
~~~

Timeout giúp chống những kết nối mở TCP nhưng không hoàn tất TLS handshake. Không dùng handshake timeout thay cho deadline của request nghiệp vụ hoặc giới hạn số connections.

## 10. Server: đọc peer certificate rồi cấp quyền theo SAN

TLS chain validation xác nhận chứng chỉ client được CA tin cậy cấp và qua các kiểm tra của TLS engine. Tuy vậy, application còn cần xác định **client cụ thể** có quyền sử dụng dịch vụ hay không.

Ví dụ policy chỉ cho phép một URI SAN:

~~~text
spiffe://corp.example/ns/payments/sa/order-client
~~~

Đây là ví dụ có một danh tính duy nhất trong allowlist, không phải hệ thống policy đa tenant hoàn chỉnh.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import javax.net.ssl.SSLSession;
import java.nio.charset.StandardCharsets;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public final class AuthenticatedLineServerHandler
        extends SimpleChannelInboundHandler<String> {

    private static final String ALLOWED_URI_SAN =
        "spiffe://corp.example/ns/payments/sa/order-client";

    // Handler instance mới cho từng TCP Channel.
    private boolean authorized;
    private String principal;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                // Ghi metric/loại lỗi TLS, không log private key.
                ctx.close();
                return;
            }

            try {
                SslHandler ssl =
                    ctx.pipeline().get(SslHandler.class);
                if (ssl == null) {
                    ctx.close();
                    return;
                }

                SSLSession session = ssl.engine().getSession();
                Certificate[] chain =
                    session.getPeerCertificates();

                if (chain.length == 0 ||
                        !(chain[0] instanceof X509Certificate)) {
                    ctx.close();
                    return;
                }

                X509Certificate leaf =
                    (X509Certificate) chain[0];

                if (!hasAllowedUriSan(leaf, ALLOWED_URI_SAN)) {
                    // Chain tin cậy nhưng identity không được phép.
                    ctx.close();
                    return;
                }

                authorized = true;
                principal = ALLOWED_URI_SAN;
                ctx.fireUserEventTriggered(event);

            } catch (Exception invalidPeer) {
                // Không fail-open nếu thiếu peer certificate,
                // SAN không parse được hoặc identity không hợp lệ.
                ctx.close();
            }
            return;
        }

        super.userEventTriggered(ctx, event);
    }

    private static boolean hasAllowedUriSan(
            X509Certificate certificate, String expected)
            throws Exception {

        Collection<List<?>> sans =
            certificate.getSubjectAlternativeNames();

        if (sans == null) {
            return false;
        }

        for (List<?> item : sans) {
            if (item.size() < 2) {
                continue;
            }

            // X.509 GeneralName type 6 = URI.
            boolean isUri =
                Integer.valueOf(6).equals(item.get(0));

            if (isUri && expected.equals(item.get(1))) {
                return true;
            }
        }
        return false;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {

        if (!authorized) {
            ctx.close(); // Không dispatch nghiệp vụ khi chưa READY.
            return;
        }

        if ("health".equals(message.trim())) {
            ctx.writeAndFlush("OK:" + principal + "\n");
        } else {
            ctx.writeAndFlush("DENIED\n");
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        authorized = false;
        principal = null;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

### Tại sao việc này là bước thứ hai sau TLS validation?

Khi `SslHandshakeCompletionEvent.isSuccess()` và server đã dùng `ClientAuth.REQUIRE` + trustManager hợp lệ, phiên TLS có peer certificate chain đã được TLS engine kiểm tra. Application **không tự xây lại chain validation** bằng cách so chuỗi issuer hoặc CN; nó dùng identity SAN đã xác thực làm đầu vào cho policy.

So khớp URI SAN ở trên là policy demonstration. Với một hệ thống thật, phải thêm trust domain allowlist, nhiều identity policies, certificate revocation/expiry handling, quyền endpoint/operation và audit. Nếu dùng SPIFFE, cân nhắc verifier/thư viện conformant thay vì chỉ kiểm tra chuỗi URI.

### Không dùng tên do message tự khai báo

Một request chứa `clientId=admin` không đủ chứng minh client là admin. Danh tính có độ tin cậy cao đến từ peer certificate đã xác thực, rồi được ánh xạ qua authorization policy. Client-provided header/body vẫn là dữ liệu đầu vào không tin cậy.

### Không blocking trong callback handshake

`userEventTriggered()` và `channelRead0()` có thể chạy trên EventLoop. Không gọi database đồng bộ để tra quyền tại đây. Nếu cần policy service bên ngoài, chuyển việc sang async/bounded executor và giữ Channel ở trạng thái **NOT_READY** cho đến khi authorization hoàn tất hoặc timeout.

## 11. Client Bootstrap: chỉ gửi request sau khi handshake thành công

Phía client tạo `SslHandler` với DNS hostname dự định kết nối, bật hostname verification **trước** khi gắn handler vào pipeline, sau đó lắng nghe handshake completion:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

public final class MtlsLineClient {

    private static final String HOST = "api.service.example";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        SslContext tlsContext = MtlsContexts.clientContext();
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        Channel channel = null;

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        SslHandler tls =
                            ClientTlsInitializer.newVerifiedClientSslHandler(
                                tlsContext, ch, HOST, PORT);

                        tls.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("ssl", tls)
                            .addLast("line-frame",
                                new LineBasedFrameDecoder(8192))
                            .addLast("string-decoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("string-encoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("app",
                                new MtlsLineClientHandler());
                    }
                });

            // HOST phải resolve tới đúng server trong lab.
            channel = bootstrap.connect(HOST, PORT).sync().channel();
            channel.closeFuture().sync();

        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Handler client:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class MtlsLineClientHandler
        extends SimpleChannelInboundHandler<String> {

    private boolean ready;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                ctx.close();
                return;
            }

            // Trust chain + endpoint hostname đã được SSL engine
            // kiểm tra trước khi handshake báo thành công.
            ready = true;
            ctx.writeAndFlush("health\n");
            ctx.fireUserEventTriggered(event);
            return;
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {

        if (!ready) {
            ctx.close();
            return;
        }

        System.out.println("Server reply: " + message);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        ready = false;
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

Ở ví dụ, client chờ TLS handshake thành công mới gửi `health\n`. Với ứng dụng có **authorization/READY handshake riêng sau TLS**, client phải đợi tín hiệu READY đó trước khi gửi operation nhạy cảm. Các server policies có thể từ chối client dù TLS handshake thành công do identity không nằm trong allowlist.

### Vì sao không gửi ngay sau connectFuture success?

`connectFuture.isSuccess()` chỉ cho biết TCP connect hoàn tất. Nếu bạn gọi `writeAndFlush("payment...")` ngay ở listener TCP connect, Netty `SslHandler` có thể buffer application bytes trong lúc TLS chưa xong, nhưng code của bạn đã mất một ranh giới bảo mật rõ ràng: chưa kiểm chứng endpoint và chưa biết policy server đã sẵn sàng. Hãy dùng handshake future/event để quyết định thời điểm gửi.

### Không được “cứ lỗi thì gửi plaintext”

Nếu handshake thất bại, **không** chuyển sang TCP cleartext cùng endpoint để tiếp tục nghiệp vụ. Đó là downgrade nguy hiểm, có thể làm lộ thông tin nhạy cảm. Hãy fail request, đóng Channel, ghi metric và xử lý retry chỉ với cấu hình TLS hợp lệ.

## 12. Handshake Future, exception và state machine trong production

Trong hệ thống có connection pool, reconnect hoặc nhiều request chờ, hãy coi mTLS là một phần của **connection lifecycle**, không phải chỉ một tùy chọn bật TLS.

~~~text
DISCONNECTED
    |
    +-- connectFuture SUCCESS
    v
TCP_CONNECTED
    |
    +-- SslHandler.handshakeFuture SUCCESS
    v
TLS_VERIFIED
    |
    +-- map peer certificate -> principal
    +-- lookup permissions / authorization policy
    v
READY
    |
    +-- business requests / deadline / backpressure
    v
DRAINING -> CLOSED
~~~

Bất kỳ state trước READY đều có thể chuyển sang **FAILED** nếu handshake timeout, chain invalid, SAN mismatch, thiếu client certificate, policy deny, Channel close, executor overload hoặc shutdown.

### Lắng nghe handshake bằng Future

Bên cạnh `SslHandshakeCompletionEvent`, có thể gắn listener vào `SslHandler.handshakeFuture()`:

~~~java
SslHandler tls = tlsContext.newHandler(ch.alloc());
tls.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addFirst("tls", tls);

tls.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // TLS peer validation thành công theo SSL engine.
        // Còn phải map principal và authorize nếu cần.
        onTlsVerified(ch);
    } else {
        recordHandshakeFailure(future.cause());
        ch.close();
    }
});
~~~

`onTlsVerified(...)` và `recordHandshakeFailure(...)` là hàm ứng dụng. Không thiết lập hai callbacks độc lập (Future + user event) cùng làm authorization và gửi request hai lần. Cần **một owner** quản lý connection state.

### Không dùng sync() trong I/O callback

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.pipeline().get(SslHandler.class)
        .handshakeFuture().syncUninterruptibly(); // SAI.
}
~~~

Handshake tiến triển nhờ I/O EventLoop, nên chặn EventLoop chờ handshake có thể làm stall/deadlock. Thay bằng listener hoặc user event. Policy lookup qua IAM/database phải async hoặc bounded executor; Channel giữ state NOT_READY và không nhận business commands trước authorization.

### Handshake Future không phải request Future

Handshake thành công không chứng minh request ứng dụng thành công. Request riêng phải có deadline, cancellation, authorization và response correlation; Channel close phải fail những application Promise còn chờ và release tài nguyên do registry của ứng dụng giữ.

## 13. Authorization sau mTLS: không cấp quyền chỉ vì CA tin cậy

Trust store trả lời **CA nào được phép phát hành client certificates**. Authorization trả lời **client cụ thể được làm gì**.

| Verified URI SAN | Principal | Quyền ví dụ |
| --- | --- | --- |
| `spiffe://corp.example/ns/payments/sa/order-client` | orders-client | `order:read`, `order:status:write` |
| `spiffe://corp.example/ns/payments/sa/billing-worker` | billing-worker | `invoice:read`, `payment:reconcile` |
| `spiffe://corp.example/ns/monitoring/sa/prober` | health-prober | `health:read` |

Một chính sách có thể được hình dung:

~~~text
Allow = validTLS
    AND trustedClientCA
    AND clientCertificatePresent
    AND intendedCertificatePurpose
    AND allowedTrustDomain
    AND allowedPrincipal
    AND requestedActionPermitted
    AND requestedResourceInScope
    AND currentPolicyNotRevoked
~~~

Các điều kiện certificate chain/signature/EKU thuộc TLS engine/trust policy; các điều kiện principal, tenant, operation, resource thuộc business authorization. Không cấp quyền khi thiếu URI SAN, không parse được danh tính, principal chưa được khai báo hoặc policy service timeout.

### Authorization lookup bất đồng bộ

~~~java
// Ví dụ ý tưởng; policyClient và Permissions do ứng dụng định nghĩa.
authorized = false;

policyClient.findPermissions(verifiedPrincipal)
    .whenComplete((permissions, error) -> {
        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (error != null || permissions == null ||
                        !permissions.allows("health:read")) {
                    ctx.close();
                    return;
                }

                authorized = true;
                principal = verifiedPrincipal;
                // Bắt đầu phục vụ business messages.
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop đã shutdown; không cho callback muộn
            // làm connection quay lại READY.
        }
    });
~~~

Đây là phương pháp, **không phải class hoàn chỉnh**. Trong mô hình per-channel, `authorized` và `principal` chỉ thay đổi trên EventLoop. Không để các inbound frames được queue vô hạn trong lúc chờ policy; có thể reject, tạm dừng đọc có kiểm soát hoặc bounded queue với deadline.

### Quyền có thể thay đổi khi connection còn sống

TLS handshake chứng minh identity **tại thời điểm bắt tay**. Nếu workload mất quyền sau đó, connection lâu dài không tự biết. Cần connection lifetime cap, authorization cache TTL, revalidation hoặc chủ động đóng những connections thuộc principal đã bị thu hồi.

Điều này đặc biệt quan trọng cho HTTP/2 và WebSocket có kết nối kéo dài hàng giờ.

## 14. HTTP, HTTP/2 và WebSocket: TLS ở lớp dưới codec

mTLS áp dụng cho **TLS connection**, không phụ thuộc payload là HTTP, WebSocket hay custom TCP.

### HTTP/1.1 server

~~~text
TCP -> SslHandler(mTLS)
    -> HttpServerCodec
    -> HttpObjectAggregator
    -> AuthorizationHandler
    -> BusinessHandler
~~~

Nếu certificate không hợp lệ trong TLS handshake bắt buộc mTLS, ứng dụng thường **không có cơ hội gửi HTTP 401/403**, vì HTTP connection chưa hình thành. Nếu certificate hợp lệ nhưng principal không có quyền với một endpoint, ứng dụng có thể trả HTTP 403 theo policy.

### HTTP/2 + ALPN

~~~text
TCP -> SslHandler(mTLS + ALPN)
    -> ApplicationProtocolNegotiationHandler
       |
       +-- "h2"       -> Http2FrameCodec
       |                  -> Http2MultiplexHandler
       |                  -> stream authorization
       |
       +-- "http/1.1" -> HttpServerCodec
                          -> authorization
~~~

Client vẫn xác minh hostname server; server vẫn yêu cầu client certificate. **Một peer đã mTLS-authenticated trên parent connection không có nghĩa mọi HTTP/2 stream được phép thực hiện mọi operation.**

### WebSocket qua wss://

WebSocket `wss://` nâng cấp từ HTTP/TLS connection. mTLS xác thực peer ở transport; sau Upgrade, ứng dụng vẫn phải giới hạn frame/message bytes, xác thực nội dung message theo protocol, phân quyền command, áp dụng rate limit, deadline và backpressure.

## 15. Reverse proxy, ingress và service mesh: peer thực sự là ai?

Một hệ thống thường có TLS termination ở gateway:

~~~text
[Client workload]
      |
      | mTLS #1
      v
[Ingress / API gateway]
      |
      | mTLS #2
      v
[Netty application server]
~~~

Đây là **hai TLS connections riêng**. Gateway xác thực certificate của client ở mTLS #1; Netty backend ở mTLS #2 nhìn thấy **chứng chỉ của gateway/sidecar**, không tự động thấy certificate của client ban đầu.

### Không tin identity header do client tự gửi

Client độc hại có thể đặt:

~~~http
X-Client-Identity: admin
~~~

Nếu gateway forward header và backend tin ngay, client có thể mạo danh mà không cần private key hợp lệ.

Một trust-boundary policy nên:

1. Gateway xóa mọi incoming identity headers có thể do client đặt.
2. Gateway xác thực mTLS và map peer cert thành principal.
3. Gateway phát identity assertion/header **do gateway kiểm soát** sau validation.
4. Gateway → backend có kênh xác thực/bảo mật, chặn peer khác tự giả danh gateway.
5. Backend chỉ tin assertion đúng nguồn, audience, signature/expiry theo thiết kế; vẫn kiểm tra quyền nghiệp vụ.
6. Audit phân biệt original client principal và gateway transport identity.

Không coi `X-Forwarded-Client-Cert` hay header tùy ý luôn đáng tin ngoài một trust boundary đã được cấu hình chặt.

### Mesh có thay được business authorization không?

Không. Mesh có thể xác thực workload/kết nối và thực thi network policy; quyền ở cấp tenant, resource hoặc người dùng cuối vẫn cần logic riêng.

## 16. Chứng chỉ hết hạn, thu hồi và rotation

Vòng đời mTLS thường gồm:

~~~text
Identity request / issuance
      |
      v
Certificate + private key provisioned
      |
      v
Trust policy active
      |
      v
TLS handshake + application authorization
      |
      +-- Approaching expiry -> renew
      +-- Suspected key leak -> revoke / deny / rotate key
      +-- CA compromise -> rotate trust anchors / incident response
      |
      v
Decommission old identity / close sessions
~~~

### Rotation không chỉ là thay PEM trên đĩa

Một `SslContext` được build từ certificate/key/trust configuration tại một thời điểm. Khi quay vòng:

- Tạo `SslContext` mới từ secrets/certificates đã được xác minh.
- Chỉ định context mới cho **Channel mới** theo hot reload/rolling restart.
- Xác định số phận connections cũ: drain, đóng theo deadline hoặc force close nếu có rủi ro.
- Có giai đoạn overlap để client/server vẫn tin cả CA cũ và mới khi triển khai.
- Gỡ khóa/cert cũ đúng thời điểm, không giữ vô thời hạn.

~~~text
T0: CA-old được tin
T1: CA-old + CA-new cùng được tin (rollout trust)
T2: Server/client bắt đầu dùng certificates mới
T3: Đo kết quả handshake trên mọi node/client
T4: Loại CA-old theo policy và trạng thái active sessions
~~~

Gỡ trust anchor cũ trước khi clients/servers chuyển xong thường gây outage hàng loạt.

### Revocation khác expiration

CRL, OCSP, short-lived certificates, denylist hoặc control-plane policy có thể tham gia revocation. **`trustManager(clientCa)` không tự bảo đảm mọi cert đã thu hồi bị từ chối tức thì**: hành vi phụ thuộc JSSE/PKIX provider và cấu hình revocation thực tế.

Certificate của connection đã handshake thành công có thể tiếp tục được dùng cho đến khi policy revalidate hoặc đóng connection. Vì vậy cần maximum connection age hoặc terminate các sessions thuộc principal đã bị thu hồi.

### TLS session resumption và 0-RTT

Resumption không được biến thành đường bỏ qua identity/authorization; policy phải tính đến identity đã gắn với session và cert rotation. 0-RTT/early data có rủi ro replay, không gửi thao tác nhạy cảm, không idempotent trước khi thiết kế rõ chính sách. Đừng mặc định Netty/JSSE bật hoặc xử lý 0-RTT giống nhau ở mọi protocol/provider.

## 17. Chẩn đoán TLS handshake failure có hệ thống

Khi TLS handshake fail, lỗi quan sát tại client và server có thể khác nhau. Không dùng một exception message để kết luận chắc chắn lỗi PKI.

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Server báo không có client certificate | Client không cấu hình keyManager/cert | Client cert/key, `ClientAuth.REQUIRE` |
| Client báo PKIX path building failed | CA/intermediate server không được tin | Client trustManager và server chain |
| Server báo unknown CA hoặc bad certificate | CA của client không được server tin | Server client-ca và client chain |
| Client báo hostname mismatch | Server SAN không khớp endpoint | expectedHost, SAN DNS/IP, SSLParameters |
| Certificate expired/not yet valid | Thời gian hoặc cert sai | Validity, đồng hồ máy, rotation |
| Unsupported protocol/cipher | Hai đầu không có TLS policy chung | Protocols, providers, cipher suites |
| Handshake timeout | Peer im lặng hoặc server overload | Timeout, network, EventLoop lag |
| TLS thành công nhưng bị đóng ngay | SAN principal không được phép | URI SAN allowlist/IAM |
| Client cert có EKU serverAuth thay vì clientAuth | Dùng sai loại chứng chỉ | Issuance policy và EKU |
| Backend thấy certificate gateway | TLS terminated ở gateway | Trust boundary, forwarded identity |
| Sau rotation nhiều peers bị từ chối | Trust overlap/stale configuration | CA rollout, restart/hot reload |
| Hostname sai mà vẫn kết nối | Bỏ qua endpoint identification | SSLEngine parameters |
| TCP connect thành công nhưng không có reply | Chưa READY hoặc app timeout | handshakeFuture, authorization, deadlines |

### TLS failure khác HTTP 401/403

- Client không có certificate hoặc certificate không được chấp nhận khi server bắt buộc mTLS: thường là **TLS handshake failure**, chưa có HTTP response.
- Certificate trusted nhưng principal thiếu quyền với endpoint: ứng dụng có thể trả HTTP 403.
- Nếu server đóng Channel ngay sau handshake vì URI SAN không nằm trong allowlist (như ví dụ), client có thể thấy EOF/close thay vì 403.

Không giải quyết hostname mismatch bằng cách tắt kiểm tra hostname. Cần cấp certificate SAN đúng hoặc đổi tên endpoint theo cấu hình hợp lệ.

## 18. Metrics, log và bằng chứng vận hành

| Metric | Mục đích |
| --- | --- |
| `tls_handshake_success_total` | Tỷ lệ bắt tay thành công |
| `tls_handshake_failure_total{reason}` | Lỗi chain/hostname/timeout/protocol |
| `tls_handshake_duration_ms` | TLS có là bottleneck không? |
| `mtls_client_auth_failure_total` | Client cert bị TLS từ chối |
| `mtls_authorization_denied_total` | TLS tin cậy nhưng principal bị chặn |
| `active_tls_connections` | Kết nối TLS đang hoạt động |
| `cert_expiry_days` | Cảnh báo sắp hết hạn |
| `certificate_rotation_failures` | Lỗi reload key/trust |
| `connections_closed_by_policy` | Thu hồi/quá hạn/policy |
| `eventloop_lag_ms` | Crypto/callback làm chậm I/O |
| `pending_requests` / `outbound_pending_bytes` | Trạng thái client khi close/slow peer |

Log vừa đủ cho điều tra: lỗi theo nhóm, Channel ID, thời điểm, issuer category, principal alias hoặc certificate fingerprint đã xử lý an toàn. Không log private key, token, raw certificate chains hàng loạt hay payload có dữ liệu cá nhân. Tránh metric labels có cardinality không giới hạn theo từng serial number.

Alert thiết thực: handshake failure tăng sau deploy, cert còn ít ngày, policy denied tăng sau rotation, connections vẫn mở cho principal bị revoke, hoặc TLS handshake latency tăng cùng EventLoop lag.

## 19. ByteBuf, EventLoop và cleanup khi mTLS thất bại

`SslHandler` mã hóa/giải mã các TLS records và quản lý buffers theo contract pipeline. Application handler phía sau nhận **plaintext application messages**, không tự release encrypted buffers mà `SslHandler` đã consume.

~~~text
TCP encrypted ByteBuf
      |
      v
SslHandler
      | plaintext ByteBuf
      v
Application decoder (line/http/protobuf)
      | DTO / ByteBufHolder
      v
BusinessHandler
      | outbound response
      v
Application encoder
      |
      v
SslHandler -> TCP
~~~

Quy tắc ownership:

- `SimpleChannelInboundHandler<I>` mặc định auto-release những messages matching sau callback.
- `ChannelInboundHandlerAdapter` phải forward hoặc release input theo ownership.
- Worker giữ `ByteBuf` sau callback phải được cấp copy/retained reference riêng, và release trong `finally`.
- Sau `ctx.writeAndFlush(message)`, outbound pipeline nhận ownership; caller không release cùng reference lần nữa.
- Nếu handshake fail, connection manager phải fail queued application promises, hủy timers và release payload **mình sở hữu**.
- Channel close không tự hủy backend jobs đang chạy hoặc retry tasks ở ngoài pipeline.
- Không tự gỡ `SslHandler` rồi tiếp tục dùng plaintext như một phương án downgrade.

### mTLS vẫn có thể bị DoS trước khi xác thực xong

Peer chưa xác thực có thể tạo TCP sockets, giữ TLS handshake state và tiêu thụ CPU crypto. Vì vậy cần handshake timeout, max active connection quota, rate limits, allowed algorithms, bounded authorization queues, và load shedding không chặn EventLoop.

**mTLS không ngăn DoS tuyệt đối**: peer đã được tin vẫn có thể gửi request/body quá lớn hoặc quá nhanh.

### JDK và OpenSSL provider

Bài này dùng `SslProvider.JDK`. Nếu chuyển sang `SslProvider.OPENSSL` hoặc native/refcounted OpenSSL context, phải kiểm tra version, API cấu hình endpoint identification, khả năng TLS 1.3/ALPN và cleanup native resources. Không mặc định mọi provider hoạt động giống nhau; chạy integration tests để chứng minh hostname/client certificate verification thật.

## 20. Graceful shutdown và connections còn dùng certificate cũ

Trong service Netty có các kết nối mTLS lâu dài, không đủ chỉ đóng listener rồi tắt EventLoopGroup. Trình tự phù hợp:

1. Ngừng accept và admission request mới; nếu protocol hỗ trợ, thông báo drain.
2. Đưa application state về DRAINING/NOT_READY.
3. Hoàn tất hoặc fail pending promises trước deadline hữu hạn.
4. Đóng các child Channels để TLS/transport được kết thúc theo policy.
5. Dọn retained ByteBuf, timers, worker queue và connection registry.
6. Shutdown EventLoopGroup và worker executors theo thứ tự.

~~~java
// Chạy trong thread lifecycle, KHÔNG block I/O EventLoop.
serverChannel.close().syncUninterruptibly();

// allClientChannels là ChannelGroup do application quản lý.
allClientChannels.close().awaitUninterruptibly();

boss.shutdownGracefully().syncUninterruptibly();
workers.shutdownGracefully().syncUninterruptibly();
~~~

`allClientChannels` không phải biến Netty tự sinh: application phải xây dựng `ChannelGroup` và thêm child Channels khi accept. Đóng listening Channel không đồng nghĩa tất cả accepted connections bị đóng ngay.

**Rotation/revocation:** nếu đã thay trust store, các connections cũ có thể vẫn duy trì identity được TLS xác thực từ trước. Cần chính sách lifetime/drain/revalidate riêng, không nghĩ việc cập nhật một file CA tự làm certificate cũ mất hiệu lực trên session đang mở.

## 21. EmbeddedChannel: test điều kiện gửi, không giả vờ kiểm thử TLS

`EmbeddedChannel` chạy handler Netty trong bộ nhớ. Có thể kiểm tra *application state machine* “chỉ gửi request sau sự kiện handshake success” mà không cần tạo socket. Tuy vậy, **phát giả lập `SslHandshakeCompletionEvent.SUCCESS` không kiểm tra chứng chỉ X.509, private key, trust chain hoặc hostname**.

Ví dụ sau tái sử dụng `MtlsLineClientHandler` trong phần 11:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import javax.net.ssl.SSLException;
import java.nio.charset.StandardCharsets;

public final class MtlsClientReadyGateCheck {

    private static void check(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    private static void successEmitsRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new MtlsLineClientHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                SslHandshakeCompletionEvent.SUCCESS);
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            check(outbound != null,
                "No request after synthetic handshake success");

            try {
                check("health\n".equals(outbound.toString(
                        StandardCharsets.UTF_8)),
                    "Wrong first business request");
            } finally {
                outbound.release(); // Test sở hữu từ readOutbound().
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void failureDoesNotEmitRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new MtlsLineClientHandler());

        try {
            channel.pipeline().fireUserEventTriggered(
                new SslHandshakeCompletionEvent(
                    new SSLException("synthetic failure")));
            channel.runPendingTasks();

            Object unexpected = channel.readOutbound();
            check(unexpected == null,
                "Application must not write after handshake failure");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        successEmitsRequest();
        failureDoesNotEmitRequest();
        System.out.println("PASS: application TLS readiness gate");
    }
}
~~~

Kết quả mong muốn:

| Case | Kết quả |
| --- | --- |
| Handshake event giả lập thành công | Handler gửi đúng một request `health\n` |
| Handshake event giả lập thất bại | Không có outbound business bytes |
| Test đọc encoded outbound ByteBuf | Test phải release trong finally |
| `finishAndReleaseAll()` | Dọn các objects còn ở queue |

### Tách PeerIdentityPolicy để test

Hàm kiểm tra SAN trong handler server đang private. Trong dự án thật, nên tách thành `PeerIdentityPolicy` để test độc lập:

- Đúng URI SAN type 6 trong trust domain cho phép → principal hợp lệ.
- URI SAN khác tenant hoặc trust domain → reject.
- Chỉ có DNS SAN, không có URI SAN → reject với policy yêu cầu URI.
- Không có SAN hoặc lỗi parse certificate → reject.
- Certificate hợp lệ nhưng principal thiếu quyền action → deny.
- Principal hợp lệ nhưng context/request của tenant khác → deny.

Một unit test với certificate object chỉ chứng minh **logic SAN mapping**, không chứng minh CA chain đã được TLS engine kiểm tra. Vì vậy cần test mTLS thật ở lớp tiếp theo.

## 22. Integration test với mTLS thật: hai sockets và chứng chỉ kiểm soát

Để chứng minh “xác minh danh tính hai phía”, phải chạy **client và server với `SslHandler` thật** và bộ chứng chỉ có thể kiểm soát. Test qua loopback tạo kết nối TCP, TLS handshake và một trao đổi request/response nhỏ.

### Chạy demo Netty

1. Provision certificate/key và trust roots theo cấu hình phần 6; server certificate có DNS SAN `api.service.example`.
2. Cấu hình DNS/hosts trong môi trường lab sao cho `api.service.example` trỏ tới server thử nghiệm (có thể là loopback). Không đổi expectedHost thành một DNS khác để né validation.
3. Chạy `MtlsLineServer` trên TCP/8443.
4. Chạy `MtlsLineClient` với client certificate hợp lệ và URI SAN được server cho phép.
5. Xác minh request `health` được nhận **sau** handshake và response `OK:spiffe://...` được trả.

Ví dụ dùng OpenSSL client để kiểm tra độc lập:

~~~bash
# Kết nối tới loopback nhưng xác minh danh tính DNS trong certificate.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.service.example \
  -verify_hostname api.service.example \
  -verify_return_error \
  -CAfile server-ca.pem \
  -cert client-chain.pem \
  -key client-key.pem \
  -tls1_3
~~~

Sau khi bắt tay, nhập một dòng `health` rồi nhấn Enter nếu OpenSSL client đang chạy tương tác theo phiên bản hỗ trợ. Lệnh này là **minh họa**, không phải kết quả đã được thực thi.

Các tùy chọn:

- `-CAfile server-ca.pem`: xác minh certificate chain của server.
- `-servername ...`: gửi SNI để server chọn certificate.
- `-verify_hostname ...`: xác minh hostname qua TLS client.
- `-verify_return_error`: không bỏ qua lỗi verification.
- `-cert` và `-key`: danh tính client để server mTLS xác thực.
- `-tls1_3`: dùng TLS 1.3 phù hợp với demo server chỉ cho phép TLSv1.3.

Khi client không gửi cert hoặc server không trust client-ca, TLS 1.3 có thể báo alert/close với biểu hiện khác nhau ở hai đầu. **Đừng chỉ nhìn “TCP connect thành công” hoặc một dòng output chưa đầy đủ rồi kết luận mTLS success**. Phải xác minh TLS kết thúc thành công và application trao đổi đúng một request sau handshake; đồng thời quan sát server-side identity authorization.

### Ma trận bắt buộc kiểm chứng

| Trường hợp | Kỳ vọng |
| --- | --- |
| Server cert đúng CA, SAN khớp; client cert đúng CA, URI SAN được phép | TLS và authorization thành công |
| Client không cung cấp certificate | Server yêu cầu mTLS và từ chối |
| Client certificate do CA không được tin | TLS failure ở server |
| Client certificate hết hạn/chưa hiệu lực | TLS failure theo cert path policy |
| Client certificate có EKU không phù hợp | Validation fail theo trust policy/provider |
| Client cert trusted nhưng URI SAN khác allowlist | TLS có thể success, app close/deny |
| Server certificate do CA không tin | Client TLS failure |
| Server certificate hợp lệ nhưng SAN sai host | Client hostname verification failure |
| Chỉ bật SNI nhưng tắt endpoint identification | Test phải phát hiện cấu hình thiếu an toàn |
| Server không hỗ trợ TLS 1.3 khi demo bắt buộc TLS 1.3 | Protocol negotiation failure |
| TCP kết nối rồi không gửi TLS handshake | Handshake timeout/close |
| Authorization IAM bị timeout | Fail closed, không nhận business request |
| Client gửi command trước READY | Command không được dispatch |
| Channel đóng khi app còn Pending requests | Promises fail, timers/buffers cleanup |
| Certificate rotation trong thời gian rollout | Không làm mất kết nối ngoài policy |
| Thu hồi principal khi Channel còn sống | Authorization/connection lifetime policy có hiệu lực |

### Điều không được coi là bằng chứng mTLS

- `channel.isActive() == true`.
- `Bootstrap.connect().isSuccess()`.
- Một request HTTP trả status 200 qua proxy mà không biết hop TLS nào xác thực client.
- Có file `client-chain.pem` trên đĩa nhưng client chưa cấu hình `keyManager()`.
- Trust tất cả certificates để “test cho dễ”.
- Một test EmbeddedChannel tự fire handshake success event.

## 23. Các sai lầm phổ biến và cách sửa

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Chỉ cấu hình server certificate | Server chỉ được client xác thực, chưa có mTLS | Thêm trustManager(client CA) + `ClientAuth.REQUIRE` |
| Dùng `ClientAuth.OPTIONAL` cho endpoint bắt buộc client identity | Client không cert vẫn handshake được trong policy cho phép | Dùng REQUIRE hoặc kiến trúc listener/policy rõ |
| Client có trustManager nhưng không verify hostname | Server sai tên nhưng cùng CA có thể được tin | SSLParameters HTTPS endpoint identification |
| Bật SNI rồi nghĩ đã verify hostname | SNI chỉ là gợi ý chọn certificate | Bật hostname verification riêng |
| Dùng `InsecureTrustManagerFactory` để “làm lab chạy” trong production | Chấp nhận peer không được tin | Trust anchors đúng và certificate SAN phù hợp |
| Dùng CN contains thay cho SAN exact match | Mạo danh do string matching yếu | Parse SAN đúng type/trust domain |
| Tin mọi client cert từ một CA đều có quyền admin | Lẫn authentication/authorization | Principal→permission mapping |
| Lấy clientId từ JSON/header và gọi đó là mTLS identity | Dữ liệu attacker tự khai | Lấy danh tính từ verified peer cert/session |
| Gọi `sync()/await()` trong EventLoop | Deadlock/latency | Listeners và async policy |
| Gửi payload nhạy cảm ngay sau TCP connect | Chưa xác thực TLS peer | Đợi handshakeFuture + READY |
| Có `SslHandler` nhưng đặt sau HTTP codec | Decoder thấy TLS records thay vì plaintext | SslHandler gần HEAD hơn protocol codec |
| Chỉ cấu hình client keyManager, quên server trust | Client không kiểm chứng server đúng | Bật chain + hostname verification |
| Chỉ trust clientCA, không REQUIRE | Server có thể không yêu cầu chứng chỉ | clientAuth REQUIRE |
| Client cert có EKU không đúng | Vi phạm mục đích dùng khóa | PKI issuance + validation policy |
| Trust store dùng CA quá rộng | Peer không liên quan có chain hợp lệ | Thu hẹp CA và authorization |
| Assume `channelActive()` là TLS READY | Dispatch trước handshake | Listen handshake event/future |
| Handshake fail nhưng fallback plaintext | Lộ dữ liệu/downgrade | Fail closed, không cleartext fallback |
| Quá nhiều handshake không timeout | Socket/CPU exhaustion | Timeout và admission limits |
| Thay PEM nhưng không reload SslContext | New connections tiếp tục dùng cert cũ | Hot reload/rolling deploy đã xác minh |
| Gỡ CA cũ trước khi clients chuyển xong | Hàng loạt handshake failure | Trust overlap rollout |
| Cert bị revoked nhưng giữ connection dài vô hạn | Principal cũ còn hoạt động | Revalidation/connection max age |
| Tin `X-Client-Identity` từ Internet | Client tự giả danh | Gateway strip/assert + trusted hop |
| Không phân biệt proxy cert với original client | Audit/authorization sai | Trust boundary rõ ràng |
| Log raw private key/token để debug | Lộ credential nghiêm trọng | Metadata/metrics an toàn |
| Offload worker dùng `ByteBuf` không retain | Use-after-release | Copy/retain đúng owner |
| Retain buffer nhưng thiếu cleanup khi close | Memory leak | Per-owner finally/registry cleanup |
| Close listener rồi tắt EventLoop ngay | Children/pending state chưa cleanup | Drain + ChannelGroup + shutdown |
| Test tự phát success event rồi tuyên bố mTLS hoạt động | Không kiểm tra crypto hoặc hostname | Loopback TLS integration + negative tests |

### Ba lỗi khó phát hiện nhất

**Lỗi 1 — Trusted CA nhưng sai server:** client tin CA đúng, vẫn bắt tay được với server có certificate thuộc DNS name khác vì hostname verification bị bỏ qua.

**Lỗi 2 — Trusted client nhưng sai quyền:** server xác thực client certificate thành công nhưng cấp quyền theo CA thay vì principal cụ thể; client service cấp thấp có thể gọi endpoint nhạy cảm.

**Lỗi 3 — Gateway che dấu client identity:** backend kết nối mTLS với sidecar và nhầm rằng SAN sidecar là SAN client đầu cuối. Cần truyền và kiểm chứng principal qua trust boundary đúng cách.

## 24. Tình huống thiết kế: hai microservices giao tiếp mTLS

**Bối cảnh:** service `orders` gọi service `payments` qua Netty TCP, có thao tác đọc trạng thái và một số thao tác thay đổi dữ liệu. Kết nối dùng TLS 1.3; orders và payments có private keys/chứng chỉ riêng.

### Thiết kế identities và trust

~~~text
orders-client (client)
  cert URI SAN = spiffe://corp.example/ns/core/sa/orders
  trust server CA cho payments

         | TLS 1.3 mTLS |
         v             v

payments-server (server)
  cert DNS SAN = payments.internal.example
  trust client CA cho orders
  app policy:
    spiffe://corp.example/ns/core/sa/orders
      -> payment:read
      -> payment:authorize (nếu business policy cho phép)
~~~

Lưu ý nếu certificate client do CA chung cấp, chính sách server vẫn phải deny những service không có URI SAN/permission phù hợp. Một sidecar hoặc service mesh có thể thực hiện chứng thực workload ở network layer, nhưng permissions của thao tác nghiệp vụ vẫn cần được kiểm chứng.

### Luồng một request thành công

1. `orders` kết nối TCP tới DNS `payments.internal.example`, port đúng với policy.
2. Client `SslHandler` có trustManager server CA, client certificate và `SSLParameters` với endpoint hostname verification.
3. Server `SslHandler` có server certificate/key, trustManager client CA và `ClientAuth.REQUIRE`.
4. TLS handshake thành công: hai phía đã chứng minh private-key possession và certificate validation theo SSL engine policy.
5. Payments ánh xạ URI SAN của orders thành principal, tra quyền `payment:read`.
6. Connection chuyển READY; client gửi request đã đóng frame hợp lệ.
7. Server xử lý async, áp dụng deadline, body quota và authorization theo resource.
8. Response được ghi qua encoder rồi SslHandler; outbound buffers do pipeline quản lý.
9. Khi connection close, registry fail pending requests còn lại và hủy timers; không tự retry thao tác có side effect nếu chưa có idempotency key.

### Khi nào phải reject?

| Tình huống | Điểm reject hợp lý |
| --- | --- |
| Orders kết nối vào server giả mạo có SAN sai | Client TLS hostname validation |
| Orders không có client certificate | Server TLS handshake |
| Orders certificate thuộc CA chưa được phép | Server TLS chain validation |
| Client được tin nhưng URI SAN của một workload khác | Application identity policy |
| Principal orders có quyền read nhưng gọi delete | Per-operation authorization |
| JSON/body quá lớn | Application codec/quota |
| Backend bận, connection dù TLS hợp lệ | Backpressure/admission policy |
| Payment commit thành công nhưng reply mất | Retry/idempotency policy |
| Principal bị thu hồi giữa một connection lâu dài | Session lifetime/revalidation |

### Nếu chuyển từ TCP custom protocol sang HTTP/2

Những nguyên tắc mTLS về trust, hostname và clientAuth giữ nguyên. Nhưng HTTP/2 có streams trên một TLS parent connection; per-stream authorization, deadline và cleanup vẫn phải thiết kế. Không mặc định “mTLS trên connection” cho phép mọi request trên connection đó.

## 25. Câu hỏi tự kiểm tra

1. **mTLS khác TLS thông thường ở đâu?** Server còn yêu cầu và xác thực danh tính client bằng chứng chỉ; client vẫn phải xác thực server.
2. **Có phải cứ `trustManager(clientCa)` là đã bật mTLS?** Không. Server còn cần `ClientAuth.REQUIRE` nếu chính sách bắt buộc mọi client trình certificate.
3. **Client có `keyManager()` thì đã xác thực được server chưa?** Chưa. Cần trustManager đúng và hostname verification.
4. **SNI có thay hostname verification không?** Không. SNI hỗ trợ server chọn certificate; hostname verification quyết định certificate có khớp endpoint không.
5. **Certificate server có CN đúng nhưng SAN DNS sai có nên được chấp nhận?** Không dựa vào CN để bỏ qua SAN mismatch trong policy hiện đại.
6. **Server chấp nhận một CA có nghĩa tất cả client từ CA đó được phép gọi admin API?** Không. Cần map principal và authorization theo operation/resource.
7. **Client cert trusted nhưng URI SAN không nằm allowlist sẽ xảy ra gì?** TLS có thể thành công, application vẫn phải deny/close.
8. **Có thể đọc cert bằng `getPeerCertificates()` trước khi handshake thành công không?** Không nên. Đợi handshake completion rồi đọc peer session.
9. **Vì sao `channelActive()` không chứng minh kênh an toàn?** Nó là trạng thái TCP, không phải TLS handshake/authorization state.
10. **Vì sao không dùng `sync()` trên `handshakeFuture()` ở EventLoop?** Chặn thread phải xử lý I/O để handshake tiến triển.
11. **Khi client thiếu certificate và server REQUIRE, nên trả HTTP 401 không?** Thường handshake đã fail trước HTTP; không thể dựa vào HTTP status.
12. **Kết nối tới IP nhưng cert chỉ có DNS SAN phải làm gì?** Dùng hostname đúng để xác thực/SNI và resolve theo policy; không tắt hostname verification.
13. **TLS termination tại proxy làm backend thấy cert của ai?** Backend thường thấy peer trực tiếp (proxy) nếu dùng mTLS hop riêng; original client identity cần cơ chế forwarding đáng tin.
14. **Khi certificate bị thu hồi, connection đã mở có tự mất hiệu lực ngay?** Không nhất thiết. Cần session lifetime/revalidation/close policy.
15. **Thay PEM trên đĩa có tự làm SslContext cũ đổi certificate không?** Không mặc định. Cần reload/swap context cho connections mới.
16. **mTLS có ngăn peer hợp lệ gửi 1 GiB payload không?** Không. Vẫn phải giới hạn body/frames/queues/rate.
17. **Bài EmbeddedChannel fire handshake success đã chứng minh crypto mTLS chưa?** Chưa. Chỉ chứng minh application state gating.
18. **Nếu client handshake fail, có thể tự fallback plaintext không?** Không. Đó là downgrade nguy hiểm.
19. **Có cần kiểm tra EKU clientAuth/serverAuth không?** Có theo certificate validation policy; cần issuer/PKI phát hành đúng.
20. **TLS write Future success có nghĩa business operation đã commit?** Không. Cần application response/ACK và idempotency khi retry.

## 26. Checklist triển khai mTLS với Netty

- [ ] Xác định endpoint/client/server identities và trust domains được phép.
- [ ] Server certificate có SAN đúng, chain hợp lệ, key bảo mật và EKU phù hợp.
- [ ] Client certificate có identity SAN đúng, chain hợp lệ, key bảo mật và EKU clientAuth.
- [ ] Server dùng `SslContextBuilder.forServer(...)` với server key/cert.
- [ ] Server cấu hình `trustManager(clientCa)` và `ClientAuth.REQUIRE`.
- [ ] Client dùng `SslContextBuilder.forClient()` với client key/cert.
- [ ] Client cấu hình `trustManager(serverCa)`.
- [ ] Client bật endpoint hostname verification bằng `SSLParameters` trước handshake.
- [ ] Client dùng SNI cho DNS hostname phù hợp khi cần.
- [ ] Không dùng trust-all, disabled hostname verification hoặc plaintext fallback.
- [ ] `SslHandler` đứng trước application codecs trong inbound pipeline.
- [ ] Có handshake timeout và admission limits cho kết nối chưa xác thực.
- [ ] Không xử lý business request trước TLS verified + application authorized.
- [ ] Principal lấy từ peer certificate đã xác thực; SAN được kiểm tra đúng type/trust domain.
- [ ] Authorization theo operation/resource/tenant, không theo CA chung.
- [ ] Không blocking EventLoop trong TLS callback/policy lookup.
- [ ] Có deadline và cleanup pending request/ByteBuf khi Channel close.
- [ ] Có backpressure, giới hạn request rate, body size, connections và worker queue.
- [ ] Có TLS/CA/certificate rotation, trust overlap, revocation và session lifetime.
- [ ] Xác định rõ trust boundary khi có proxy/ingress/sidecar.
- [ ] Logs/metrics không lộ private key, tokens hay dữ liệu nhạy cảm.
- [ ] EmbeddedChannel test readiness/error branches.
- [ ] Integration test mTLS thật cho cả thành công và các lỗi chain/SAN/EKU/hostname.
- [ ] Test TLS provider, OS/JDK, TLS versions, certificate rotation và shutdown thật.
- [ ] Không coi local write success là xác nhận side effect nghiệp vụ.

## 27. Tổng kết và tài liệu tham chiếu

Những tài liệu nền tảng nên đối chiếu khi triển khai hệ thống thực:

| Tài liệu | Nội dung liên quan |
| --- | --- |
| TLS 1.3 — RFC 8446 | Handshake, certificate authentication và record protection |
| TLS 1.2 — RFC 5246 | Kiến trúc/handshake TLS 1.2 trong hệ thống vẫn hỗ trợ |
| RFC 5280 | X.509 certificate path validation |
| RFC 9525 | Xác minh danh tính dịch vụ bằng certificate trong TLS |
| Netty `SslContextBuilder` API | Server/client TLS context, keyManager, trustManager, ClientAuth |
| Netty `SslHandler` API | TLS handshake future, timeout và close lifecycle |
| Java JSSE `SSLParameters` API | Endpoint identification và SNI configuration |
| RFC 6125 (historical guidance) | Tham chiếu lịch sử về service identity, được cập nhật bởi RFC 9525 |

Tài liệu chuẩn và API cần được áp dụng theo **phiên bản Netty, JDK, TLS provider và chính sách PKI** thực tế. Các snippets Netty ở bài là ví dụ cấu trúc cho Netty 4.x/JDK TLS 1.3; chưa chạy biên dịch hay integration test trong bước biên soạn, nên khi tích hợp phải xác minh dependencies và certificate materials.

**Ghi nhớ:** **mTLS chỉ đúng khi cả hai phía xác minh danh tính của nhau theo chính sách tin cậy phù hợp.** Server cần yêu cầu và kiểm tra client certificate; client cần kiểm tra server chain **và hostname**. Khi TLS handshake thành công, application vẫn phải ánh xạ certificate SAN thành principal và kiểm tra quyền truy cập. Trên Netty, quản lý điều đó bằng `SslContext`, `SslHandler`, handshake Future/event, authorization bất đồng bộ, các hạn mức tài nguyên và kiểm thử mTLS thật — không chỉ bằng việc mở một TCP Channel thành công.





