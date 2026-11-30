# SSLException và lỗi handshake hoặc trust

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, TLS là lớp bảo vệ kết nối TCP trước khi dữ liệu ứng dụng đi qua `ChannelPipeline`. Netty thực hiện phần lớn công việc TLS qua `SslContext` và `SslHandler`, nhưng một kết nối vẫn có thể thất bại nếu chứng chỉ, trust store, tên máy chủ, cấu hình giao thức hoặc thứ tự handler không khớp. Chẩn đoán đúng cần xác định handshake dừng ở bước nào và thành phần nào đang từ chối kết nối.

Bài này tập trung vào lỗi `SSLException`, lỗi bắt tay TLS và lỗi xác thực chứng chỉ trong ứng dụng Netty client/server. Các ví dụ dùng API Netty 4.x và Java; hãy đối chiếu phiên bản Netty, JDK và TLS provider đang chạy trước khi áp dụng cấu hình cụ thể.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt lỗi thiết lập TCP, lỗi TLS handshake, lỗi xác thực certificate chain và lỗi xác minh hostname.
- Đọc nguyên nhân gốc phía sau `SSLHandshakeException`, `CertPathValidatorException` và các alert TLS.
- Kiểm tra trust store, certificate chain, SAN, SNI, mTLS, phiên bản TLS, cipher suite và ALPN.
- Đặt `SslHandler` đúng vị trí trong pipeline, theo dõi kết quả handshake và xử lý lỗi theo từng `Channel`.
- Thu thập bằng chứng bằng OpenSSL, `keytool`, log JSSE và sự kiện của Netty mà không làm lộ private key hay dữ liệu phiên.

## 1. Hiểu handshake trước khi đọc stack trace

TLS handshake là quá trình hai đầu kết nối thống nhất tham số bảo mật và xác thực danh tính của nhau. Với một kết nối TLS thông thường, trình tự khái quát gồm:

1. Client gửi `ClientHello`, trong đó có các phiên bản TLS và cipher suite hỗ trợ; có thể kèm SNI để chỉ định hostname và ALPN để thương lượng giao thức ứng dụng.
2. Server chọn tham số phù hợp, gửi chứng chỉ và các thông điệp cần thiết để thiết lập khóa phiên.
3. Client kiểm tra chứng chỉ server: xây dựng đường dẫn chứng chỉ tới một CA được tin cậy, kiểm tra thời hạn và mục đích sử dụng, sau đó xác minh danh tính server theo hostname/IP mà client định kết nối.
4. Nếu server yêu cầu xác thực hai chiều (mTLS), client gửi chứng chỉ của mình; server kiểm tra chứng chỉ đó theo trust store dành cho client.
5. Hai bên hoàn tất handshake. Sau đó `SslHandler` giải mã dữ liệu inbound và mã hóa dữ liệu outbound trước khi dữ liệu tới các handler ứng dụng.

TLS 1.3 thay đổi một số thông điệp và mã hóa phần lớn handshake sau `ServerHello`, nhưng các nhóm kiểm tra về trust, danh tính, tham số giao thức và xác thực hai chiều vẫn hữu ích.

Cần phân biệt ba khái niệm thường bị gộp chung:

- **Trust chain** trả lời: chứng chỉ được ký bởi CA nào và CA đó có được tin cậy trong trust store của bên xác minh hay không?
- **Hostname verification** trả lời: chứng chỉ hợp lệ đó có đại diện đúng hostname hoặc IP mà client yêu cầu hay không?
- **mTLS** bổ sung xác thực client: server có yêu cầu chứng chỉ client không, và client có gửi chứng chỉ được server tin cậy không?

Một chứng chỉ có thể nối được tới CA đáng tin cậy nhưng vẫn không hợp lệ cho hostname đang kết nối. Ngược lại, SAN có thể chứa đúng hostname nhưng chain vẫn bị từ chối vì CA không được tin cậy.

Trong Netty, `SslContext` chứa cấu hình TLS có thể tái sử dụng; `SslHandler` gắn với một kết nối cụ thể và quản lý handshake cùng việc mã hóa/giải mã dữ liệu trên channel đó.

## 2. Đọc lỗi theo nhóm nguyên nhân

Thông báo ngoài cùng thường chỉ cho biết handshake thất bại. Hãy đọc toàn bộ chuỗi `Caused by` và tìm lỗi sâu nhất có ý nghĩa. Một số dạng thường gặp:

| Dấu hiệu trong log | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| `PKIX path building failed`, `unable to find valid certification path` | Trust store thiếu CA gốc hoặc CA trung gian; server không gửi đủ chain; ứng dụng đang dùng trust store khác dự kiến. |
| `CertificateExpiredException`, `NotAfter` | Chứng chỉ đã hết hạn; kiểm tra cả đồng hồ hệ thống và chứng chỉ trung gian. |
| `CertificateNotYetValidException`, `NotBefore` | Đồng hồ máy bị sai hoặc chứng chỉ chưa tới thời điểm hiệu lực. |
| `No subject alternative DNS name matching ...` | Hostname không khớp SAN của chứng chỉ; có thể client đang dùng sai hostname hoặc server trả chứng chỉ của virtual host khác. |
| `unknown_ca`, `certificate_unknown` | Một phía không tin CA của chứng chỉ phía bên kia; xác định alert do client hay server gửi. |
| `bad_certificate`, `certificate_required` | Chứng chỉ client thiếu, không hợp lệ, không đúng mục đích hoặc không được server chấp nhận trong cấu hình mTLS. |
| `protocol_version`, `no cipher suites in common`, `handshake_failure` | Hai đầu không có phiên bản TLS, cipher suite hoặc cấu hình mở rộng chung; `handshake_failure` tự nó chưa đủ để kết luận nguyên nhân. |
| Handshake timeout hoặc peer đóng kết nối | Server chậm, mạng/proxy ngắt kết nối, event loop bị chặn, hoặc phía đối tác chủ động từ chối handshake. |
| `NotSslRecordException` hoặc lỗi bản ghi TLS không hợp lệ | Client gửi dữ liệu thường vào cổng TLS, kết nối nhầm cổng, hoặc TLS termination/proxy được cấu hình sai. |

Một số lỗi xuất hiện dưới dạng `DecoderException` hoặc exception bọc khác do đi qua pipeline. Khi đó cần lần theo `getCause()` đến `SSLException` hoặc nguyên nhân thấp hơn, đồng thời ghi nhận handler nào phát sinh lỗi.

Không suy luận rằng mọi `SSLHandshakeException` đều là lỗi trust. Ví dụ, `handshake_failure` có thể liên quan đến phiên bản TLS, cipher suite, SNI, ALPN hoặc chính sách mTLS. Hãy đối chiếu log của cả client và server nếu có thể; một phía thường chỉ thấy alert mà phía kia gửi.

## 3. Kiểm tra cấu hình và thứ tự SslHandler trong Netty

`SslHandler` phải xử lý dữ liệu TLS trước decoder và handler nghiệp vụ. Với pipeline thông thường, hãy thêm handler TLS trước các handler giải mã frame hoặc giao thức ứng dụng:

```java
public final class SecureClientInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext sslContext;
    private final String peerHost;
    private final int peerPort;

    public SecureClientInitializer(
            SslContext sslContext, String peerHost, int peerPort) {
        this.sslContext = sslContext;
        this.peerHost = peerHost;
        this.peerPort = peerPort;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        SslHandler sslHandler =
                sslContext.newHandler(channel.alloc(), peerHost, peerPort);

        sslHandler.setHandshakeTimeout(10, TimeUnit.SECONDS);

        // Với JDK SSLEngine, bật xác minh hostname theo HTTPS.
        // Cấu hình này phải được đặt trước khi SslHandler bắt đầu handshake.
        SSLEngine engine = sslHandler.engine();
        SSLParameters parameters = engine.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        engine.setSSLParameters(parameters);

        channel.pipeline().addLast("ssl", sslHandler);
        channel.pipeline().addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        1024 * 1024, 0, 4, 0, 4));
        channel.pipeline().addLast("application", new ClientHandler());
    }
}
```

Ví dụ trên minh họa client TCP dùng JDK `SSLEngine`. Khi sử dụng native OpenSSL provider hoặc provider khác, hãy kiểm tra cách provider đó hỗ trợ endpoint identification và bật xác minh hostname bằng cơ chế tương ứng. Không được xem việc chain đã được trust là bằng chứng hostname đã được xác minh.

Thứ tự pipeline có ý nghĩa vì inbound event đi từ đầu pipeline về cuối pipeline, còn outbound event đi theo chiều ngược lại. Khi `SslHandler` đứng trước decoder, dữ liệu inbound được giải mã trước khi decoder đọc frame; dữ liệu outbound từ handler ứng dụng đi ngược qua `SslHandler` để được mã hóa. Nếu đặt decoder trước TLS handler, decoder có thể đọc trực tiếp các byte TLS và báo lỗi frame hoặc protocol khó hiểu.

Không chia sẻ một instance `SslHandler` giữa nhiều channel. Tạo handler mới cho mỗi channel, trong khi `SslContext` có thể được tạo một lần lúc khởi động và tái sử dụng.

### 3.1. Cấu hình trust cho client

Nếu client kết nối tới server dùng CA nội bộ, trust store của client phải tin CA phát hành chứng chỉ server. Ví dụ dùng file PEM chứa CA đáng tin:

```java
SslContext clientContext = SslContextBuilder.forClient()
        .trustManager(new File("conf/server-ca.pem"))
        .build();
```

Nếu không chỉ định trust manager riêng, cấu hình mặc định phụ thuộc trust manager mặc định của runtime/provider. Trong môi trường có nhiều JDK, container hoặc cấu hình `javax.net.ssl.trustStore`, hãy xác minh tiến trình thực sự nạp trust store nào; đừng chỉ kiểm tra file trên máy phát triển.

Chỉ thêm CA cần thiết vào trust store. Tránh tắt xác minh chứng chỉ hoặc dùng trust manager chấp nhận mọi certificate để “sửa nhanh” lỗi. Cách đó biến lỗi kết nối thành lỗ hổng giả mạo server và che khuất nguyên nhân thật.

### 3.2. Cấu hình chứng chỉ server

Server cần certificate chain và private key tương ứng:

```java
SslContext serverContext = SslContextBuilder
        .forServer(
                new File("conf/server-chain.pem"),
                new File("conf/server-key.pem"))
        .build();
```

File chain thường đặt chứng chỉ leaf của server trước, sau đó là các intermediate certificate cần thiết. Server thường không cần gửi root CA tự ký vì root phải nằm trong trust store của client. Đảm bảo private key khớp với certificate leaf, đúng định dạng mà provider hỗ trợ và tiến trình có quyền đọc file.

### 3.3. Cấu hình mTLS

Trong mTLS, server yêu cầu client gửi certificate và server dùng CA riêng để xác minh certificate đó:

```java
SslContext mutualTlsServerContext = SslContextBuilder
        .forServer(
                new File("conf/server-chain.pem"),
                new File("conf/server-key.pem"))
        .trustManager(new File("conf/client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

Client phải tin CA của server và cung cấp certificate/private key của chính nó:

```java
SslContext mutualTlsClientContext = SslContextBuilder.forClient()
        .trustManager(new File("conf/server-ca.pem"))
        .keyManager(
                new File("conf/client-chain.pem"),
                new File("conf/client-key.pem"))
        .build();
```

Phân biệt rõ hai phía: `trustManager` xác định certificate CA mà phía hiện tại chấp nhận; `keyManager` cung cấp danh tính và private key của phía hiện tại. Trên server, `clientAuth(ClientAuth.REQUIRE)` yêu cầu client có certificate. Nếu server yêu cầu client certificate nhưng client không có hoặc không gửi được certificate phù hợp, handshake sẽ thất bại dù certificate server hoàn toàn hợp lệ.

## 4. Các nguyên nhân cụ thể và cách xử lý

### 4.1. Thiếu CA hoặc thiếu intermediate certificate

Dấu hiệu thường là `PKIX path building failed` hoặc `unable to find valid certification path`.

Kiểm tra:

- Client đang dùng đúng trust store cho môi trường hiện tại hay chưa.
- CA gốc phát hành certificate server có nằm trong trust store không.
- Server có gửi đầy đủ intermediate certificate không.
- Certificate chain có bị ghép sai thứ tự, hết hạn hoặc thuộc một CA khác không.
- Ứng dụng Netty có đang dùng trust manager riêng khác với cấu hình JVM mà nhóm vận hành vừa cập nhật không.

Nếu server thiếu intermediate, sửa chain được cấu hình trên server/load balancer. Nếu CA nội bộ chưa được client tin, phân phối CA qua kênh quản trị tin cậy rồi cập nhật trust store. Không nhập certificate nhận được từ kết nối lỗi vào trust store một cách mù quáng.

### 4.2. Hostname không khớp Subject Alternative Name

Certificate server phải đại diện đúng tên mà client dùng để kết nối. Kiểm tra trường SAN, ví dụ `DNS:api.example.internal` hoặc `IP Address:192.0.2.10`. Kết nối bằng IP yêu cầu SAN kiểu IP tương ứng; một SAN DNS chỉ chứa tên miền không xác minh được địa chỉ IP.

SNI và hostname verification có liên quan nhưng là hai việc khác nhau:

- SNI được gửi trong ClientHello để server hoặc load balancer chọn certificate/virtual host phù hợp.
- Hostname verification kiểm tra certificate nhận được có đại diện cho peer mà client định kết nối hay không.

Nếu client gọi `newHandler(alloc, host, port)`, truyền hostname dự kiến thay vì một tên alias tùy tiện. Với JDK provider, đặt endpoint identification algorithm như ví dụ ở trên. Nếu dùng native provider, xác minh endpoint identification được bật theo API/provider tương ứng. Không giải quyết lỗi bằng cách bỏ hostname verification.

### 4.3. Certificate hết hạn, chưa hiệu lực hoặc sai mục đích

Đối chiếu thời gian hiện tại của máy client, server và thời hạn `NotBefore`/`NotAfter` trong certificate. Đồng hồ lệch có thể làm certificate hợp lệ bị đánh giá là chưa hiệu lực hoặc đã hết hạn.

Kiểm tra Extended Key Usage và Key Usage phù hợp với vai trò. Certificate dùng cho server authentication phải phù hợp mục đích server; certificate client trong mTLS phải phù hợp mục đích client authentication theo chính sách PKI. Kiểm tra cả intermediate certificate, không chỉ leaf.

### 4.4. mTLS thiếu hoặc sai client certificate

Nếu server đặt `ClientAuth.REQUIRE`, client phải gửi certificate được CA cấu hình ở trust manager của server chấp nhận. Kiểm tra:

- Client đã cấu hình `keyManager` chưa.
- Certificate client có chain đầy đủ và còn hiệu lực không.
- Private key có khớp với certificate không.
- CA phát hành client certificate có nằm trong trust store của server không.
- Certificate có đúng mục đích client authentication và đáp ứng chính sách tên/thuộc tính của server không.

Alert `unknown_ca` có thể được gửi bởi server khi server không tin certificate client, hoặc bởi client khi client không tin certificate server. Phải xác định bên gửi alert trước khi thay trust store.

### 4.5. Không thống nhất phiên bản TLS, cipher suite hoặc ALPN

Nếu một phía chỉ cho phép TLS 1.3 còn phía kia chỉ hỗ trợ TLS 1.2, handshake không thể chọn phiên bản chung. Tương tự, cipher suite bị giới hạn quá chặt hoặc provider không hỗ trợ suite được cấu hình có thể dẫn tới `handshake_failure` hoặc `no cipher suites in common`.

Kiểm tra cấu hình `protocols`, cipher suite và TLS provider ở cả hai phía. Chỉ ép phiên bản/cipher khi có yêu cầu tương thích hoặc chính sách rõ ràng; nếu không, ưu tiên tập cấu hình bảo mật được hỗ trợ chung. Với HTTP/2, kiểm tra thêm ALPN có thương lượng được `h2` hay không. ALPN thất bại có thể khiến tầng ứng dụng không dùng được giao thức mong đợi dù TLS handshake cơ bản đã thành công.

### 4.6. Nhầm cổng TLS và cổng plaintext

`NotSslRecordException` thường cho thấy `SslHandler` nhận byte không phải TLS record. Kiểm tra client có kết nối nhầm cổng HTTP thường hay không, server có bật TLS trên cổng đó không, proxy có đang chuyển tiếp plaintext tới listener TLS không, và TLS có bị terminate tại load balancer hay không.

Vẽ rõ các chặng kết nối: client → load balancer/proxy → Netty server. Mỗi chặng phải thống nhất nơi TLS bắt đầu và kết thúc. Nếu proxy terminate TLS, kết nối proxy tới Netty có thể là plaintext hoặc TLS riêng; không cấu hình cả hai đầu theo giả định khác nhau.

### 4.7. Handshake timeout hoặc event loop bị chặn

Handshake timeout có thể do server phản hồi chậm, mạng bị gián đoạn, proxy chờ upstream, hoặc event loop không được chạy đủ nhanh. Một tác vụ chặn trong handler như gọi database đồng bộ, đọc file lớn, chờ lock hoặc gọi dịch vụ ngoài có thể làm các channel dùng chung event loop bị đình trệ.

Đặt handshake timeout phù hợp với môi trường và theo dõi riêng connect timeout, handshake timeout, read timeout. Chuyển tác vụ blocking sang executor phù hợp; không tăng timeout vô hạn để che một event loop đang bị nghẽn. Nếu lỗi chỉ xảy ra dưới tải, kiểm tra độ dài hàng đợi, thời gian xử lý event loop và thời điểm handshake bắt đầu/kết thúc.

## 5. Thu thập bằng chứng bên ngoài Netty

### 5.1. Dùng OpenSSL kiểm tra endpoint

Từ máy có đường mạng tương đương với ứng dụng, chạy:

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts \
  -verify_return_error \
  -CAfile ./certs/server-ca.pem
```

Các tùy chọn quan trọng:

- `-connect` chỉ định địa chỉ và cổng TCP.
- `-servername` gửi SNI; bỏ qua tùy chọn này có thể khiến server trả certificate mặc định của virtual host khác.
- `-showcerts` hiển thị chain server gửi.
- `-verify_return_error` khiến lỗi xác minh được trả về rõ ràng.
- `-CAfile` chỉ định CA dùng để xác minh trong lần kiểm tra này.

Nếu nghi ngờ khác biệt phiên bản, thử từng phiên bản mà OpenSSL hỗ trợ:

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com -tls1_2
openssl s_client -connect api.example.com:443 -servername api.example.com -tls1_3
```

Nếu cần kiểm tra ALPN, thêm `-alpn h2,http/1.1`. Với mTLS, dùng certificate và private key thử nghiệm được cấp đúng mục đích, qua `-cert` và `-key`; không đưa private key sản xuất vào máy chẩn đoán tùy tiện.

OpenSSL thành công không chứng minh cấu hình Netty chắc chắn đúng: ứng dụng có thể dùng trust store, JDK, provider, hostname hoặc proxy khác. Kết quả này giúp phân biệt lỗi endpoint/chứng chỉ với khác biệt trong runtime Java.

### 5.2. Kiểm tra certificate và trust store

Xem chi tiết certificate PEM:

```bash
openssl x509 -in server-leaf.pem -noout -text
```

Tập trung vào Subject, Issuer, thời hạn, Subject Alternative Name, Key Usage và Extended Key Usage. Có thể dùng `keytool` để xem certificate hoặc nội dung trust store:

```bash
keytool -printcert -file server-leaf.pem -v
keytool -list -keystore truststore.p12 -storetype PKCS12 -v
```

Lệnh thứ hai có thể yêu cầu mật khẩu trust store; không ghi mật khẩu vào lịch sử shell hoặc log chia sẻ. Khi so sánh certificate và private key, chỉ so sánh public key fingerprint/giá trị public key theo quy trình nội bộ; tuyệt đối không in hoặc gửi nội dung private key.

### 5.3. Bật log TLS của JDK khi dùng JSSE

Khi Netty dùng JDK `SSLEngine`, có thể chạy tiến trình thử nghiệm với:

```bash
-Djavax.net.debug=ssl,handshake,trustmanager
```

Log giúp thấy phiên bản, cipher, certificate chain và quyết định trust manager. Tùy phiên bản JDK, nội dung và mức chi tiết có thể khác nhau. Nếu Netty dùng native OpenSSL provider, log JSSE không phản ánh đầy đủ handshake do OpenSSL xử lý; hãy bật log của provider hoặc thu thập bằng chứng ở endpoint tương ứng.

Chỉ bật debug trong môi trường có kiểm soát vì log rất lớn và có thể chứa thông tin định danh, metadata phiên hoặc dữ liệu vận hành nhạy cảm. Không ghi private key, mật khẩu, token hay bí mật cấu hình vào log.

## 6. Theo dõi handshake trong ChannelPipeline

Netty phát `SslHandshakeCompletionEvent` khi handshake thành công hoặc thất bại. Có thể quan sát sự kiện này trong handler để ghi nhận kết quả theo channel:

```java
public final class TlsDiagnosticHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent handshake) {
            if (handshake.isSuccess()) {
                // Ghi nhận channel và trạng thái handshake thành công.
                // Có thể lấy protocol/cipher từ SSLSession nếu cần.
            } else {
                // Ghi nguyên nhân gốc cùng channel/peer đã được xác định.
                log.warn("TLS handshake failed for {}", ctx.channel(),
                        handshake.cause());
                ctx.close();
            }
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        log.warn("Channel failed: {}", ctx.channel(), cause);
        ctx.close();
    }
}
```

Đặt handler chẩn đoán sau `SslHandler` nếu cần quan sát sự kiện TLS mà `SslHandler` phát ra. Trong triển khai thực tế, tránh ghi cùng một exception ở nhiều tầng gây trùng log; gắn correlation ID, địa chỉ peer, vai trò client/server và thời điểm để ghép log hai phía.

Nên thu thập các trường sau khi phù hợp:

- Peer hostname/IP và cổng, vai trò của channel, tên môi trường.
- TLS provider, phiên bản giao thức và cipher suite sau khi handshake thành công.
- Loại lỗi gốc, alert nhận được/gửi đi nếu provider cung cấp, và trạng thái trust/hostname verification.
- Thời gian TCP connect, thời gian handshake và thời điểm channel đóng.
- Phiên bản JDK, Netty và cấu hình listener/proxy liên quan.

Không ghi private key, mật khẩu trust store, nội dung token hoặc dữ liệu ứng dụng. Chỉ log subject/issuer và fingerprint certificate khi cần điều tra, theo chính sách dữ liệu của hệ thống.

## 7. Quy trình chẩn đoán có thứ tự

Thực hiện theo trình tự dưới đây để tránh thay đổi nhiều cấu hình cùng lúc:

1. **Xác định chặng bị lỗi.** Xác định TCP connect đã thành công chưa, TLS kết thúc tại Netty hay proxy, và bên nào là client/server trong handshake.
2. **Lấy nguyên nhân gốc.** Ghi toàn bộ stack trace, event `SslHandshakeCompletionEvent`, alert và log của phía còn lại. Phân biệt lỗi trust, hostname, mTLS, protocol và timeout.
3. **Kiểm tra danh tính endpoint.** Xác nhận hostname client dùng, SNI được gửi, certificate leaf server trả về và SAN có khớp hostname/IP không.
4. **Kiểm tra chain và trust store.** Xác nhận intermediate chain, CA tin cậy, thời hạn certificate, mục đích sử dụng và trust manager mà tiến trình thực sự nạp.
5. **Kiểm tra mTLS.** Nếu server yêu cầu client certificate, xác nhận client có key manager, certificate phù hợp và server trust CA phát hành client certificate.
6. **Kiểm tra tham số TLS.** So sánh phiên bản TLS, cipher suite, provider và ALPN ở hai đầu; xác minh chính sách không loại bỏ toàn bộ lựa chọn chung.
7. **Kiểm tra Netty pipeline và tải.** Xác nhận `SslHandler` đứng trước decoder, mỗi channel có handler riêng, handshake timeout hợp lý và event loop không chạy tác vụ blocking.
8. **Tái hiện độc lập.** Dùng OpenSSL với đúng hostname, SNI, CA và phiên bản TLS; sau đó so sánh kết quả với cùng runtime Java và cấu hình Netty.
9. **Thay đổi một nguyên nhân mỗi lần.** Cập nhật chain/trust/certificate hoặc cấu hình giao thức, triển khai thử, xác nhận handshake và kiểm tra lại kết nối âm tính để chắc rằng xác minh vẫn được bật.

Bảng định hướng nhanh:

| Nếu thấy | Ưu tiên kiểm tra đầu tiên |
|---|---|
| `PKIX path building failed` | Trust store và intermediate chain |
| Hostname/SAN mismatch | Host client dùng, SNI và SAN |
| `unknown_ca` trong mTLS | Trust store của phía gửi alert |
| `certificate_required` | Client certificate và `ClientAuth` |
| `protocol_version` | Phiên bản TLS chung |
| `no cipher suites in common` | Cipher suite và provider |
| `NotSslRecordException` | Cổng, proxy và điểm TLS termination |
| Handshake timeout dưới tải | Event loop, proxy, mạng và thời gian xử lý handshake |

## 8. Những lỗi xử lý cần tránh

- **Tắt xác minh certificate để hết lỗi.** Trust-all manager hoặc bỏ hostname verification cho phép kết nối tới server giả mạo. Hãy sửa CA chain, SAN hoặc trust store.
- **Chỉ kiểm tra certificate leaf.** Một leaf hợp lệ vẫn có thể thất bại vì thiếu intermediate, CA không được trust hoặc mục đích sử dụng không đúng.
- **Nhầm SNI với hostname verification.** Gửi SNI đúng giúp server chọn certificate; client vẫn cần xác minh certificate đó đại diện cho peer dự kiến.
- **Dùng chung SslHandler.** Handler giữ trạng thái theo channel; tạo một instance mới cho mỗi kết nối.
- **Tạo SslContext cho từng request/kết nối.** Việc nạp và phân tích key/certificate tốn tài nguyên; khởi tạo context lúc startup hoặc khi cấu hình được thay đổi có kiểm soát.
- **Chặn event loop trong lúc handshake.** Không thực hiện I/O đồng bộ, chờ lock hoặc xử lý nặng trong handler chạy trên event loop.
- **Chỉ log thông báo ngoài cùng.** Luôn giữ nguyên cause chain và tương quan log hai đầu để tránh kết luận sai.
- **Ép cipher/protocol tùy tiện.** Một cấu hình quá chặt có thể loại bỏ lựa chọn chung hoặc làm hỏng tương thích; chỉ điều chỉnh dựa trên chính sách bảo mật và bằng chứng.

## 9. Checklist trước khi đóng sự cố

- [ ] Đã xác định đúng endpoint, vai trò client/server và điểm TLS termination.
- [ ] TCP connect thành công; lỗi được xác định là ở TLS handshake hay bước sau handshake.
- [ ] Certificate chain đầy đủ, đúng thứ tự, còn hiệu lực và có mục đích sử dụng phù hợp.
- [ ] Trust store thực tế của tiến trình chứa CA cần thiết.
- [ ] SAN khớp hostname/IP; hostname verification vẫn được bật.
- [ ] SNI trỏ tới đúng virtual host nếu endpoint cần SNI.
- [ ] Cấu hình mTLS nhất quán: server yêu cầu gì, client gửi gì, server tin CA nào.
- [ ] Hai phía có phiên bản TLS, cipher suite và ALPN tương thích.
- [ ] `SslHandler` đứng trước decoder; mỗi channel có một handler riêng.
- [ ] Handshake timeout, event loop và proxy đã được kiểm tra dưới tải đại diện.
- [ ] Log đủ để tái hiện và đối chiếu nhưng không chứa private key, mật khẩu hay bí mật ứng dụng.
- [ ] Đã kiểm thử cả kết nối hợp lệ và kết nối phải bị từ chối, nhằm xác nhận xác minh TLS vẫn hoạt động.

Một sự cố TLS chỉ nên được đóng khi nguyên nhân gốc đã được xác định, cấu hình sửa lỗi được xác minh ở đúng runtime và các kiểm tra âm tính vẫn chứng minh hệ thống từ chối certificate hoặc danh tính không hợp lệ. Điều này giữ cho lớp bảo vệ TLS của Netty hoạt động đúng trong cả client lẫn server.

