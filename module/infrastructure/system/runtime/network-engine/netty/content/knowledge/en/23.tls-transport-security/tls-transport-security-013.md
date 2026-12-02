# Không bỏ xác minh chứng chỉ ngoài môi trường kiểm thử có kiểm soát

> **Chương:** TLS và bảo mật đường truyền  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, sử dụng `Channel`, `EventLoop`, pipeline, codec và bảo vệ transport với TLS.  
> **Trọng tâm:** Client phải xác minh **chuỗi tin cậy của chứng chỉ** *và* **danh tính máy chủ**. Trong môi trường kiểm thử có kiểm soát, có thể dùng CA thử nghiệm hoặc chứng chỉ được tin cậy tường minh; ứng dụng triển khai thật không được vô hiệu hóa những kiểm tra này chỉ để kết nối thành công.

## 1. Vấn đề: một kết nối được mã hóa chưa chắc đang kết nối đúng server

Giả sử một Netty client gửi dữ liệu đăng nhập tới `api.example.com:443`. Mục tiêu không chỉ là thiết lập kênh có mã hóa, mà còn bảo đảm phía nhận dữ liệu là server hợp lệ theo chính sách tin cậy của client. Nếu bỏ xác minh chứng chỉ, kẻ trung gian có thể dùng chứng chỉ do chính mình tạo, chấp nhận TLS handshake rồi giải mã và chuyển tiếp lưu lượng của ứng dụng. Khi đó kết nối vẫn có thể hiển thị TLS 1.3 và một cipher suite mạnh, nhưng **client đã thiết lập kênh bảo mật với sai đối tượng**.

Trong Netty, `SslHandler` dùng `SSLEngine`/TLS provider để xử lý handshake và TLS records. Quyết định có tin peer hay không phụ thuộc vào trust manager, cách tạo engine, hostname verification và các chính sách cấu hình liên quan. Không thể suy từ trạng thái `channelActive` hoặc từ tên cipher suite rằng server đã được xác thực.

**Mục tiêu học tập:** phân biệt TLS encryption với peer authentication; hiểu cơ chế trust chain và SAN; nhận diện các cấu hình bỏ qua certificate check; thiết lập `SslContext` an toàn; dùng CA thử nghiệm có kiểm soát; viết kiểm thử âm tính để chứng minh ứng dụng từ chối sai chứng chỉ; và xử lý các lỗi thường gặp mà không hạ cấp bảo mật.

## 2. Mô hình đe dọa và hai kiểm tra không thể thay thế nhau

Một kênh TLS có ích về bảo mật khi ứng dụng xác thực đúng peer theo chính sách. Đối với TLS client dùng chứng chỉ X.509, hai nhóm kiểm tra sau là độc lập:

| Kiểm tra | Câu hỏi cần trả lời | Ví dụ lỗi nếu bỏ qua |
| --- | --- | --- |
| **Trust / certificate path validation** | Chứng chỉ được cấp bởi CA/trust anchor mà ứng dụng chấp nhận, còn hiệu lực và phù hợp với chính sách không? | Kẻ tấn công dùng chứng chỉ tự ký của mình để giả dạng server |
| **Hostname / endpoint identification** | Danh tính trong chứng chỉ có khớp với tên DNS/IP mà ứng dụng định kết nối không? | Chứng chỉ hợp lệ của `other.example.com` được dùng để giả `api.example.com` |

Một số yếu tố khác có thể ảnh hưởng kết quả xác thực: Key Usage / Extended Key Usage (EKU), chính sách thuật toán, chain thiếu intermediate, thời gian hệ thống sai, hạn sử dụng, name constraints và quy định thu hồi chứng chỉ (OCSP/CRL) theo cấu hình provider. **Không mặc định mọi JDK đều bật kiểm tra thu hồi**; khi chính sách yêu cầu, phải cấu hình và kiểm thử tính năng đó.

Chứng chỉ hợp lệ **không** có nghĩa rằng endpoint đã được phân quyền cho mọi request. Sau khi TLS hoàn thành, các cơ chế xác thực tài khoản, token, principal, role và authorization của ứng dụng vẫn phải hoạt động.

### 2.1. Chain of trust khác với mã hóa

Ví dụ chain:

```text
Root CA được client tin cậy
    └── Intermediate CA
          └── Server certificate: SAN = DNS:api.example.com
                └── Public key; private key chỉ server giữ
```

TLS server trình bày certificate chain (thường là leaf + intermediate cần thiết). Client xây dựng và kiểm tra đường dẫn tin cậy tới trust anchor đã cấu hình. Private key không được gửi sang client. Với TLS 1.3, server còn chứng minh quyền sử dụng private key qua `CertificateVerify`, và hai phía kiểm tra transcript bằng `Finished`.

Sơ đồ khái quát cho TLS 1.3 dùng chứng chỉ server:

```mermaid
sequenceDiagram
    participant C as Netty TLS client
    participant S as TLS server
    C->>S: ClientHello (supported versions, key_share, SNI...)
    S->>C: ServerHello
    Note over C,S: Tính các khóa bảo vệ handshake
    S->>C: {EncryptedExtensions, Certificate}
    S->>C: {CertificateVerify, Finished}
    Note over C: Trust chain + hostname + handshake checks
    alt Xác minh thành công
        C->>S: {Finished}
        C->>S: TLS application data
    else Chứng chỉ không hợp lệ
        C--xS: TLS alert / đóng kết nối
    end
```

**TCP connect thành công ≠ TLS handshake thành công.** `SslHandler.handshakeFuture()` hoặc `SslHandshakeCompletionEvent` mới báo kết quả TLS ở tầng Netty. Nếu provider đã được cấu hình xác minh chứng chỉ và hostname đúng, handshake thành công là một điều kiện cần để cho phép giao tiếp nghiệp vụ.

### 2.2. SNI khác hostname verification

- **SNI (Server Name Indication)** là gợi ý client gửi cho server để chọn virtual host/chứng chỉ. SNI không tự kiểm tra chứng chỉ trả về.
- **Hostname verification** là hành động phía client so sánh identity trong chứng chỉ với hostname/IP mà ứng dụng dự định sử dụng. Với DNS, ưu tiên `dNSName` trong SAN; với địa chỉ IP, dùng `iPAddress` trong SAN.
- `peerHost` truyền vào `SslContext.newHandler(allocator, host, port)` giúp `SSLEngine` biết identity mong đợi và phục vụ các tính năng như SNI, nhưng **không được dùng như bằng chứng rằng endpoint identification đã bật**.
- Trường `CN` không phải giải pháp chung thay thế SAN; cấp chứng chỉ có SAN đúng ngay từ đầu.

Ví dụ: kết nối TCP tới địa chỉ `10.0.0.20` có thể được cấu hình dùng hostname TLS `orders.internal.example` khi đó chính là tên định danh được ứng dụng chủ định gọi và chứng chỉ có SAN tương ứng. Không được thay hostname kỳ vọng bằng một tên khác chỉ vì kiểm tra chứng chỉ báo lỗi.

## 3. Những cấu hình nguy hiểm cần nhận diện khi review code

| Dấu hiệu trong code/cấu hình | Hệ quả | Hành động xử lý |
| --- | --- | --- |
| `InsecureTrustManagerFactory.INSTANCE` hoặc custom `X509TrustManager` chấp nhận tất cả | Mọi certificate chain có thể được chấp nhận, kể cả từ kẻ trung gian | Thay bằng trust material thực sự được phê duyệt |
| `HostnameVerifier` luôn trả `true`, hoặc không bật endpoint identification ở Netty client dùng JDK `SSLEngine` | Chứng chỉ cho máy chủ khác có thể được chấp nhận | Bật hostname verification và dùng đúng DNS/IP của peer |
| Client tiếp tục nghiệp vụ sau `handshakeFuture` thất bại | Dữ liệu/phiên ứng dụng có thể bị xử lý sai trạng thái | Fail closed, đóng channel và báo lỗi có phân loại |
| Dùng CA thử nghiệm chung cho mọi môi trường | Mở rộng trust boundary ngoài phạm vi dự kiến | Tách CA/secret/config theo môi trường; không đưa CA test vào trust mặc định production |
| Tự động chuyển `https`/TLS về plaintext TCP khi xác thực lỗi | Có thể làm lộ request và thông tin nhạy cảm | Không fallback sang plaintext; sửa nguyên nhân chứng chỉ |
| Bỏ kiểm tra vì “có reverse proxy/mesh” | Có thể tin nhầm điểm kết thúc TLS hoặc peer nội bộ | Định nghĩa rõ TLS terminate tại đâu, từng hop xác thực ra sao |

**Đoạn code cần tìm để loại bỏ khỏi production:**

```java
// ANTI-PATTERN: không dùng trong ứng dụng triển khai thật!
SslContext unsafe = SslContextBuilder.forClient()
        .trustManager(InsecureTrustManagerFactory.INSTANCE)
        .build();
// Việc dùng trust-all không kiểm tra ai thực sự sở hữu certificate.
```

Đoạn trên chỉ để nhận diện cấu hình sai khi review; không phải cách chữa lỗi `PKIX path building failed`. Thêm `SslProvider.JDK`, bật TLS 1.3 hoặc chọn cipher mạnh **không khôi phục** phần xác thực đã bị trust-all vô hiệu hóa.

## 4. Cấu hình Netty TLS client: tin CA đúng và xác minh hostname

Ví dụ sử dụng Netty 4.1.x, JDK 17, TLS qua TCP. Ứng dụng kết nối tới server lab `localhost:8443`; `certs/lab-ca.pem` là CA cục bộ đã được kiểm soát và dùng để cấp chứng chỉ có SAN `DNS:localhost`.

Quy tắc cấu hình:

1. Xác định **tên dịch vụ thật** (hostname) và cổng mong muốn ngay ở tầng ứng dụng; không lấy hostname kỳ vọng từ dữ liệu do peer tự cung cấp.
2. Tạo một `SslContext` client dùng trust material đúng chính sách. Với server công khai có chứng chỉ CA được môi trường/JDK tin, có thể dùng trust manager mặc định; với CA riêng, nạp mốc tin cậy được cấp rõ ràng.
3. Tạo `SslHandler`/`SSLEngine` **mới cho từng Channel** và chuyển hostname, port mong đợi vào `newHandler`.
4. Nếu dùng JDK `SSLEngine`, thiết lập `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` **trước khi thêm `SslHandler` vào pipeline**.
5. Chỉ khởi động nghiệp vụ khi `handshakeFuture()` thành công; xử lý và đóng channel nếu thất bại.

### 4.1. Code client có xác minh chứng chỉ

```java
// VerifiedTlsClient.java (Netty 4.1.x, JDK 17)
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.SSLParameters;

public final class VerifiedTlsClient {
    private static final String TLS_HOST = "localhost";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        // Lab: tin chính CA đã dùng cấp certificate cho server.
        // Production public CA: cân nhắc trust store chuẩn của hệ thống.
        final SslContext tlsContext = SslContextBuilder.forClient()
                .sslProvider(SslProvider.JDK)
                .trustManager(new File("certs/lab-ca.pem"))
                .protocols("TLSv1.3", "TLSv1.2")
                .build();

        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                    .group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // Mỗi Channel có SSLEngine và SslHandler riêng.
                            SslHandler ssl = tlsContext.newHandler(
                                    ch.alloc(), TLS_HOST, PORT);

                            // Với JDK SSLEngine, bật xác minh endpoint.
                            SSLParameters parameters =
                                    ssl.engine().getSSLParameters();
                            parameters.setEndpointIdentificationAlgorithm(
                                    "HTTPS");
                            ssl.engine().setSSLParameters(parameters);

                            ssl.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", ssl);

                            ch.pipeline().addLast(
                                    "frame", new LineBasedFrameDecoder(4096));
                            ch.pipeline().addLast(
                                    "decoder",
                                    new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast(
                                    "encoder",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast(
                                    "app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String message) {
                                    System.out.println("Received: " + message);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    System.err.println(
                                            "Application failed: " + cause);
                                    ctx.close();
                                }
                            });

                            ssl.handshakeFuture().addListener(future -> {
                                if (future.isSuccess()) {
                                    System.out.println(
                                            "Verified TLS: "
                                            + ssl.engine()
                                                 .getSession().getProtocol());
                                    ch.writeAndFlush("ping\n");
                                } else {
                                    // Không gửi plaintext/retry không TLS.
                                    System.err.println(
                                            "TLS handshake failed: "
                                            + future.cause());
                                    ch.close();
                                }
                            });
                        }
                    });

            // sync() ở main phục vụ demo; không gọi sync() trong EventLoop.
            Channel channel =
                    bootstrap.connect(TLS_HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

Các điểm cần hiểu:

- `trustManager(new File("certs/lab-ca.pem"))` chỉ định trust anchor cụ thể cho bài lab. Trong Netty, cấu hình custom này có thể **thay thế** tập CA mặc định, không ngầm cộng thêm mọi CA của JDK.
- `newHandler(ch.alloc(), TLS_HOST, PORT)` và `setEndpointIdentificationAlgorithm("HTTPS")` phối hợp để client có đủ thông tin kiểm tra certificate SAN. Gọi `getSSLParameters()` rồi sửa object nhưng không `setSSLParameters(...)` có thể khiến thay đổi không được áp dụng.
- `SslHandler` đứng **trước** decoder của giao thức ứng dụng. TCP bytes trước khi giải mã là TLS records, không phải UTF-8 của `StringDecoder`.
- `SslContext` có thể tái sử dụng, còn `SslHandler` là stateful theo kết nối. Không tạo một `SslHandler` rồi tái sử dụng cho mọi channel.
- Khi TLS thất bại, client đóng kết nối; không tự chấp nhận chứng chỉ lạ, không tự đổi hostname và không tự chuyển sang TCP plaintext.
- `connect().sync()` chỉ xác nhận TCP connect. Chỉ listener `handshakeFuture()` (hoặc `SslHandshakeCompletionEvent`) mới đánh dấu TLS thành công theo chính sách đã cấu hình.

Trong hệ thống production, cấu hình thường nhận hostname và trust source từ cấu hình đáng tin của dịch vụ, nhưng danh tính kỳ vọng không được âm thầm thay đổi khi chứng chỉ sai. Kiểm soát quyền truy cập file CA/private key và theo dõi vòng đời, thời hạn và xoay vòng của chúng.

### 4.2. TLS server phải có chứng chỉ và private key phù hợp

Ở phía TLS server, `SslContextBuilder.forServer` nhận danh tính của chính server. Server không cần dùng trust-all để client kết nối; client phải được cung cấp đúng CA hoặc chuỗi chứng chỉ công khai hợp lệ.

```java
// Khởi tạo một lần cho TLS server (File serverCert/serverKey hợp lệ).
SslContext serverTls = SslContextBuilder
        .forServer(serverCert, serverKey)
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();

// Trong ChannelInitializer<SocketChannel> cho MỖI kết nối:
SslHandler tls = serverTls.newHandler(ch.alloc());
tls.setHandshakeTimeoutMillis(10_000);
ch.pipeline().addFirst("tls", tls);
// Thêm frame decoder/codec/handler nghiệp vụ sau SslHandler.
```

Nếu server bật **mutual TLS (mTLS)**, server còn phải kiểm tra certificate client theo CA và chính sách riêng. Điều đó không thay thế việc client xác thực server.

```java
// Minh họa mTLS bắt buộc; các biến kiểu java.io.File.
SslContext mtlsServer = SslContextBuilder
        .forServer(serverCert, serverKey)
        .trustManager(trustedClientCaFile)
        .clientAuth(io.netty.handler.ssl.ClientAuth.REQUIRE)
        .build();

// Ở TLS client: trình bày key material của CHÍNH client.
SslContext mtlsClient = SslContextBuilder.forClient()
        .trustManager(trustedServerCaFile)
        .keyManager(clientCertFile, clientKeyFile)
        .build();
// mTLS client vẫn cần endpoint identification của server.
```

`ClientAuth.REQUIRE` từ chối client không có chứng chỉ phù hợp. `ClientAuth.OPTIONAL` không bảo đảm tất cả kết nối đã có danh tính client. Sau mTLS, server vẫn phải ánh xạ identity trong certificate thành principal và kiểm tra quyền nghiệp vụ.

## 5. Môi trường kiểm thử có kiểm soát: dùng CA lab thay vì bỏ kiểm tra

Một môi trường kiểm thử có kiểm soát nên có các thuộc tính: biệt lập khỏi production, có chứng chỉ/CA riêng, mục đích thử nghiệm rõ, thời hạn ngắn, cấu hình không được kế thừa sang runtime thật, và kiểm thử có cả **ca thành công** lẫn **ca bị từ chối**. Cách an toàn hơn là giữ nguyên certificate verification và chỉ tin **chính CA thử nghiệm** cần thiết.

### 5.1. Tạo certificate có SAN cho localhost

Dùng OpenSSL trong thư mục dự án thử nghiệm (lệnh minh họa, không chạy trong bước tạo bài). Tạo thư mục `certs`; tạo file `certs/server.ext` có nội dung:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
```

Tạo CA và cấp chứng chỉ server trong lab:

```shell
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 7 -keyout certs/lab-ca.key -out certs/lab-ca.pem -subj "/CN=Netty Controlled Lab CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl req -newkey rsa:3072 -nodes -keyout certs/server.key -out certs/server.csr -subj "/CN=localhost"
openssl x509 -req -in certs/server.csr -CA certs/lab-ca.pem -CAkey certs/lab-ca.key -CAcreateserial -days 7 -sha256 -out certs/server.pem -extfile certs/server.ext
```

Kiểm tra bằng OpenSSL:

```shell
openssl verify -CAfile certs/lab-ca.pem certs/server.pem
openssl x509 -in certs/server.pem -noout -text
```

Phải thấy việc xác minh certificate path thành công và SAN chứa `DNS:localhost`. `lab-ca.key` là private key để **cấp chứng chỉ**: bảo vệ và giữ riêng, không đưa vào client, không commit lên repository, không phát hành cùng tài liệu. `server.key` chỉ nằm ở server lab và phải có quyền truy cập tối thiểu. Các private key không mật khẩu ở ví dụ chỉ dành cho lab cách ly; khi triển khai thật cần cơ chế quản lý secret phù hợp.

Để kiểm tra TLS handshake với một server lab đang chạy và trình bày `server.pem`/`server.key`:

```shell
openssl s_client -connect localhost:8443 -servername localhost -CAfile certs/lab-ca.pem -verify_hostname localhost -verify_return_error -tls1_3
```

`-verify_return_error` giúp lệnh báo lỗi sớm khi chứng chỉ không qua xác minh; `-verify_hostname` yêu cầu kiểm tra tên. Lệnh tương tự với `-verify_hostname wrong.example` phải thất bại với chứng chỉ chỉ cấp cho `localhost`.

### 5.2. Vì sao “môi trường test” không đồng nghĩa “được tắt mọi kiểm tra”?

Có những bài kiểm thử rất hẹp cần cố ý cấu hình trust-all để mô phỏng lỗi hoặc cô lập tầng vận chuyển; khi đó việc vô hiệu hóa phải được giới hạn nghiêm ngặt trong **test fixture độc lập**, không đóng gói cùng sản phẩm và không xử lý dữ liệu thật. Tuy nhiên, chính bài kiểm thử certificate validation **không thể** dùng trust-all: nó sẽ bỏ qua thuộc tính mà bài kiểm thử đang kiểm tra.

Để kiểm thử TLS thực chất, ưu tiên:

1. Dùng CA lab cùng SAN hợp lệ và nạp riêng vào trust manager của client test.
2. Dùng một CA lab thứ hai để tạo ca **unknown CA**.
3. Dùng một certificate được CA lab tin nhưng SAN **khác** để tạo ca **hostname mismatch**.
4. Dùng certificate hết hạn/chưa có hiệu lực hoặc chain sai cho ca âm tính tương ứng.
5. Kiểm tra `handshakeFuture`/`SslHandshakeCompletionEvent` thất bại và **không có application request nào được xử lý**.
6. Sau mỗi test, dọn channel, event loops, certificate fixtures và không để test secrets tràn sang cấu hình môi trường khác.

Có thể dùng `EmbeddedChannel` để kiểm tra handler nghiệp vụ và pipeline ở mức đơn vị, nhưng `EmbeddedChannel` đơn lẻ **không chứng minh** hai TLS peers đã trao đổi handshake hoặc client đã xác minh một certificate thật. Cần có integration test với hai đầu TLS và trust/hostname khác nhau để kiểm chứng tính năng xác thực.

### 5.3. Tách cấu hình test và production bằng ranh giới rõ ràng

| Nội dung | Lab/test có kiểm soát | Production |
| --- | --- | --- |
| Trust anchors | CA lab riêng, được chỉ định tường minh | CA/PKI được tổ chức phê duyệt, giới hạn đúng phạm vi |
| Hostname verification | **Bật** để test đúng chứng chỉ/SAN | **Bắt buộc** |
| Private key | Fixture ngắn hạn, quyền tối thiểu; không dùng lại | Bảo vệ bằng secrets manager/KMS/HSM hoặc kho khóa đạt chính sách |
| TLS lỗi | Test phải khẳng định handshake thất bại | Fail closed, log an toàn, cảnh báo/khắc phục cấu hình |
| Certificate rotation | Tạo lại fixture khi cần | Gia hạn, cập nhật trust, triển khai có kiểm soát |
| Trust-all trong app | Không đưa vào code sản phẩm; fixture rất hẹp nếu cần cô lập lỗi | Không chấp nhận |

**Không dùng cờ môi trường kiểu `TLS_VERIFY=false` như một phương án khắc phục vận hành.** Nếu có toggle phục vụ test, phải được ràng buộc ở cấp test code/build và không tồn tại trong artifact triển khai thật; CI cần kiểm tra điều đó.

## 6. Kiểm thử xác minh chứng chỉ: phải có ca âm tính

Một hệ thống chỉ được test “CA đúng → kết nối thành công” vẫn có thể đang dùng trust-all. Vì vậy cần tối thiểu các ca **thành công và thất bại có chủ đích**.

| Ca kiểm thử | Thiết lập | Kết quả kỳ vọng |
| --- | --- | --- |
| Hợp lệ | CA đáng tin, SAN trùng `localhost`, khóa tương ứng | `handshakeFuture().isSuccess() == true`, có thể gửi ứng dụng |
| CA không tin cậy | Server ký bằng CA B; client chỉ tin CA A | Handshake thất bại, không gửi dữ liệu nghiệp vụ |
| Hostname sai | Chain đúng CA, SAN chỉ `other.example` | Handshake thất bại do endpoint identification |
| Certificate hết hạn | Validity đã qua | Handshake thất bại theo chính sách thời gian |
| Certificate/key sai cặp | Server nạp key không khớp certificate | Server TLS context lỗi hoặc handshake không hợp lệ; không có phiên tin cậy |
| Thiếu intermediate | Server thiếu certificate trung gian cần thiết | Client không xây được chain, trừ khi có intermediate hợp lệ từ nguồn tin cậy khác |
| Server chỉ hỗ trợ TLS/cipher không tương thích | Hai đầu không có tham số chung | Handshake thất bại; không fallback sang plaintext |
| mTLS thiếu client certificate | Server yêu cầu `ClientAuth.REQUIRE` | Không chấp nhận phiên client thiếu certificate hợp lệ |
| Client gửi TCP plaintext | Gửi HTTP/text trực tiếp vào cổng TLS | TLS decoder/handshake từ chối dữ liệu không phải TLS |

Đối với bài kiểm thử của Netty client, điều kiện `SslHandler.handshakeFuture().isDone()` **chưa đủ**; phải kiểm tra thành công hay thất bại và nguyên nhân cụ thể. Tương tự, `channelActive` chỉ chứng minh socket đang active chứ không thay thế TLS authentication.

Ví dụ kiểm tra event kết thúc handshake trong handler (sử dụng thay thế hoặc đồng bộ chặt với listener, tránh phát request hai lần):

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsResultObserver
        extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent result =
                    (SslHandshakeCompletionEvent) evt;
            if (result.isSuccess()) {
                System.out.println("TLS authenticated according to policy");
                // Nếu cần, báo readiness cho ứng dụng tại đây.
            } else {
                System.err.println("TLS validation failed: " + result.cause());
                ctx.close();
                return;
            }
        }
        super.userEventTriggered(ctx, evt);
    }
}
```

Khi listener `handshakeFuture` và `SslHandshakeCompletionEvent` cùng tồn tại, hai callback có thể cùng phản ánh **một handshake**, không được làm ứng dụng gửi request hoặc khởi tạo session hai lần.

## 7. Chẩn đoán lỗi mà không vô hiệu hóa xác minh

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý đúng |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Client thiếu trust anchor hoặc server gửi chain thiếu | Kiểm tra chain, CA cài đặt và cert được cấp đúng môi trường |
| `No subject alternative DNS name matching` | Host gọi không nằm trong SAN | Cấp chứng chỉ đúng SAN, sửa tên dịch vụ trong cấu hình đáng tin |
| `certificate expired` / `not yet valid` | Cert hết hạn/chưa hiệu lực hoặc đồng hồ sai | Đồng bộ thời gian, cấp/gia hạn lại chứng chỉ |
| `bad_certificate` / `unknown_ca` | Certificate bị peer từ chối | Kiểm tra trust, chain, key usage và yêu cầu mTLS |
| `protocol_version` / `handshake_failure` | TLS version, signature schemes, cipher/provider không tương thích | Kiểm tra hỗ trợ hai phía, nâng cấp provider/cấu hình đúng tiêu chuẩn |
| `NotSslRecordException` | Plaintext gửi vào cổng TLS hoặc đặt `SslHandler` sai vị trí | Đặt TLS handler trước codec, tách đúng listener/giao thức |
| Handshake timeout | Peer không phản hồi, mạng lỗi, tải cao hoặc EventLoop bị chặn | Xem log, event loop metrics, timeout và hạ tầng mạng |
| Chỉ lỗi sau reverse proxy | SNI, TLS termination, tên upstream hoặc trust chain khác | Xác định chính xác nơi TLS kết thúc và identity từng hop |

### 7.1. Quy trình xử lý khi gặp `PKIX` hoặc hostname mismatch

1. Xác định hostname/IP mà **client định gọi**, vị trí TLS termination (server thực hay proxy) và CA client đang tin.
2. Đọc chứng chỉ peer thực tế, thời hạn, chain, SAN và EKU bằng công cụ phù hợp; tránh log raw private key hoặc bí mật TLS.
3. Xác nhận server gửi đúng leaf/intermediate, CA phù hợp và client dùng đúng trust store.
4. Nếu lỗi hostname, sửa danh tính trong chứng chỉ hoặc cấu hình kết nối đến endpoint **đúng theo thiết kế**, không bỏ xác minh.
5. Chạy lại test âm tính bằng CA/hostname khác để bảo đảm client vẫn từ chối kẻ mạo danh.
6. Triển khai certificate rotation, cập nhật trust theo quy trình; ghi nhận bằng chứng handshake success/failure, version và nguyên nhân lỗi.

Một số chương trình dùng chứng chỉ “pinning”. Pinning public key/SPKI có thể giảm rủi ro từ một số trust anchors rộng nhưng tăng rủi ro gián đoạn khi xoay vòng key. Pinning **không** phải lý do bỏ kiểm tra chain/hostname; phải có kế hoạch dự phòng khóa và thay đổi chứng chỉ nếu áp dụng.

### 7.2. TLS termination ở proxy, gateway và service mesh

Khi một reverse proxy terminates TLS, Netty backend có thể nhìn thấy TCP plaintext hoặc một phiên TLS mới từ proxy. Mỗi hop cần chính sách tương ứng:

```text
Client -- TLS (xác minh api.example.com) --> Gateway
                                            |
                                            +-- TLS/mTLS (identity nội bộ) --> Netty backend
```

Không tin header như `X-Client-Cert` hoặc `X-Forwarded-Client-Cert` từ Internet nếu proxy chưa xác thực, loại bỏ header do client tự gửi và thiết lập kênh tin cậy tới backend. TLS của client → gateway không tự chứng minh gateway → backend đã được xác thực.

## 8. Nguyên tắc triển khai và review

- **Xác minh peer là yêu cầu mặc định:** chain/path và hostname hoặc identity tương đương phải được thực thi theo chính sách trước nghiệp vụ.
- **Không “fix” bằng accept-all:** xóa `InsecureTrustManagerFactory`, trust-all manager và `HostnameVerifier` trả `true` khỏi code triển khai.
- **Trust boundary có chủ đích:** nạp CA riêng theo dịch vụ và môi trường; không đưa CA test lên máy production và không sử dụng private key của CA như một client credential.
- **Bảo vệ EventLoop:** TLS handshake bất đồng bộ; không gọi blocking `.sync()`/`.await()` hoặc I/O tốn thời gian trong channel handlers.
- **Kiểm soát tài nguyên:** timeout cho connect, handshake, response; giới hạn số kết nối/handshake song song; áp dụng backpressure, framing limit, lifecycle cleanup và quản lý `ByteBuf` nếu handler thao tác trực tiếp với buffer.
- **Theo dõi hiệu lực bảo mật:** cảnh báo certificate sắp hết hạn, đếm handshake failures theo loại, quan sát TLS version và cipher suite (không log session keys, ticket hay dữ liệu nhạy cảm).
- **Không hạ cấp khi lỗi:** nếu certificate validation thất bại, đóng kết nối và báo nguyên nhân; retry chỉ khi có chính sách rõ và không nới lỏng trust.

## 9. Bài tập thực hành và câu hỏi tự kiểm tra

1. **Bắt lỗi cấu hình:** tìm các chỗ dùng `InsecureTrustManagerFactory` hoặc `HostnameVerifier` “always true” trong một ví dụ Netty; giải thích kẻ trung gian có thể lợi dụng như thế nào.
2. **Khẳng định hostname validation:** tạo hai chứng chỉ cùng được ký bởi CA lab nhưng SAN lần lượt là `localhost` và `other.example`. Chạy client với `TLS_HOST=localhost`, đo kết quả handshake cho cả hai chứng chỉ.
3. **Khẳng định path validation:** tạo CA A và CA B. Cho client chỉ tin CA A, cấu hình server dùng chứng chỉ của CA B, xác nhận thất bại trước khi có message `ping`.
4. **Lập bảng chính sách:** xác định trust anchors, hostname, client certificate (nếu mTLS), secret storage, certificate rotation, timeout và phép thử âm tính cho một Netty client kết nối tới service nội bộ.
5. **Phân tích phản ví dụ:** một kết nối báo `TLSv1.3` và cipher suite an toàn nhưng client dùng trust-all; chỉ ra thuộc tính nào được bảo vệ, thuộc tính nào vẫn bị phá vỡ và vì sao không thể chấp nhận trong production.

**Điểm cần nhớ:** mã hóa TLS chỉ thực sự đáp ứng mục tiêu bảo mật đường truyền khi ứng dụng **xác thực đúng đối tượng kết nối**. Trong Netty, hãy cấu hình trust material hợp lệ, xác minh hostname/peer identity, quan sát `SslHandler` handshake, thử cả đường thất bại và chỉ xử lý dữ liệu ứng dụng sau khi kết nối đã đáp ứng chính sách.

