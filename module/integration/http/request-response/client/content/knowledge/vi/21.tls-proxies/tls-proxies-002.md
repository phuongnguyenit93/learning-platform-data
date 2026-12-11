# Truststore, SSLContext và kiểm tra hostname

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy phải tạo đúng URI, method, headers và body, đồng thời xác thực server, quản lý timeout, retry, connection pool và xử lý lỗi mạng an toàn. Với HTTPS, “bật TLS” chưa đủ: client phải **xây dựng được certificate chain tới một trust anchor được tin cậy**, đồng thời xác minh certificate thực sự được cấp cho **hostname đang gọi**.

Bài thuộc chương **TLS và proxy**, tập trung vào ba thành phần thường bị nhầm:

- **Truststore:** tập CA certificates/trust anchors mà client chấp nhận để xác minh certificate của peer.
- **SSLContext:** cấu hình TLS runtime, kết hợp trust managers, key managers, protocol và các tham số bảo mật.
- **Hostname verification:** kiểm tra hostname trong URI có khớp Subject Alternative Name (SAN) của certificate hay không.

Bài thực hành với Java 17+, JDK HttpClient, Apache HttpClient 5, Spring RestClient/WebClient, Reactor Netty và OkHttp. Các API phụ thuộc version của Spring/connector; hãy kiểm tra dependency thực tế trước khi áp dụng.

> **Nguyên tắc:** **Trust chain hợp lệ** và **hostname đúng** là hai phép kiểm tra độc lập. Thêm CA vào truststore không làm certificate hợp lệ cho mọi hostname. Khi dùng custom SSLContext, phải giữ hostname verification mặc định hoặc bật HTTPS endpoint identification; tuyệt đối không dùng trust-all manager hay verifier luôn trả true để “sửa” lỗi TLS.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích TLS handshake và vai trò xác thực certificate server trong HTTPS.
2. Phân biệt truststore với keystore và biết khi nào cần từng loại.
3. Hiểu trust anchor, certificate chain, intermediate CA, root CA và PKIX path validation.
4. Giải thích vì sao chain tin cậy vẫn có thể bị từ chối do hostname mismatch.
5. Kiểm tra SAN DNS/IP, wildcard certificate và SNI.
6. Tạo truststore PKCS12, tải bằng KeyStore và khởi tạo TrustManagerFactory/SSLContext.
7. Cấu hình SSLContext riêng cho JDK HttpClient, Apache HC5, Spring RestClient, WebClient/Reactor Netty và OkHttp.
8. Phân biệt TLS server authentication với mutual TLS (mTLS) client authentication.
9. Hiểu proxy HTTP CONNECT, HTTPS proxy và TLS inspection/interception.
10. Chẩn đoán PKIX path building failed, hostname mismatch, protocol/cipher mismatch và HTTP 407.
11. Kiểm thử trusted CA success, untrusted CA failure và wrong-hostname failure bằng HTTPS loopback server.
12. Lập kế hoạch CA/certificate rotation, observability và bảo vệ credential.

## 2. HTTPS xác minh hai điều khác nhau

Khi client gọi:

~~~text
https://orders.partner.example/v1/orders/A-42
~~~

TLS phải giúp client xác minh peer ở đầu kết nối có danh tính phù hợp với orders.partner.example, đồng thời bảo vệ dữ liệu trên đường truyền. Với xác thực server bằng certificate, có hai câu hỏi:

1. **Certificate chain có được tin cậy không?** Có thể xây dựng đường dẫn chữ ký từ certificate server qua intermediate CA tới trust anchor mà client tin cậy không?
2. **Certificate có đại diện đúng hostname không?** SAN trong certificate có khớp hostname hoặc IP trong URI không?

~~~mermaid
flowchart TD
    A["HTTPS URI: orders.partner.example"] --> B["Server gửi certificate + chain"]
    B --> C["PKIX path validation"]
    C --> D{"Chain tới trust anchor?"}
    D -- "Không" --> E["TLS handshake thất bại: untrusted/expired/invalid chain"]
    D -- "Có" --> F["Hostname verification: SAN khớp URI?"]
    F --> G{"DNS/IP SAN hợp lệ?"}
    G -- "Không" --> H["TLS handshake thất bại: hostname mismatch"]
    G -- "Có" --> I["TLS handshake hoàn tất"]
    I --> J["HTTP request/response qua kênh TLS"]
~~~

**Hai phép kiểm tra không thay thế nhau.** Nếu import certificate của api-a.example vào truststore, client vẫn phải từ chối khi gọi api-b.example bằng certificate chỉ dành cho api-a.example. Truststore không phải danh sách hostname được phép bỏ qua.

### 2.1. Trust chain là gì?

Certificate server thường được CA ký. Cấu trúc thường gặp:

~~~text
orders.partner.example (leaf/server certificate)
             |
             | được ký bởi
             v
Partner Issuing CA (intermediate certificate)
             |
             | được ký bởi
             v
Partner Root CA (trust anchor)
~~~

- **Leaf/server certificate:** certificate server trình bày cho hostname của API.
- **Intermediate CA:** CA trung gian ký leaf hoặc CA khác.
- **Root CA/trust anchor:** điểm tin cậy client đã cấu hình hoặc tin cậy theo trust policy.

Server thường phải gửi leaf và các intermediate cần thiết trong TLS handshake. Client thường đã có root CA trong truststore. Nếu server thiếu intermediate, client có thể không xây được path dù root CA đã tin cậy. Cách sửa đúng thường là cấu hình server gửi full chain phù hợp, không phải import bừa mọi leaf certificate vào mọi client.

### 2.2. PKIX path validation kiểm tra điều gì?

JSSE/TrustManager thường thực hiện certificate path validation dựa trên trust anchors và chính sách PKIX. Tùy cấu hình/provider, việc kiểm tra bao gồm:

- Chữ ký của certificate và đường dẫn issuer/subject.
- Thời hạn NotBefore/NotAfter.
- Basic Constraints: CA certificate có được phép ký certificate khác không.
- Key Usage/Extended Key Usage phù hợp cho server authentication.
- Algorithm constraints và chữ ký yếu bị cấm theo security policy.
- Path length constraints và các ràng buộc certificate khác.
- Trust anchor được cấu hình rõ ràng.

**Certificate hợp lệ về chữ ký không có nghĩa client phải tin nó.** Truststore quyết định những trust anchors nào được phép làm gốc cho path validation.

### 2.3. Hostname verification kiểm tra SAN

Certificate server hiện đại phải có Subject Alternative Name (SAN) phù hợp:

~~~text
Subject Alternative Name:
    DNS:orders.partner.example
    DNS:orders.internal.example
~~~

Khi client gọi https://orders.partner.example, hostname verification so khớp DNS name trong URI với SAN DNS. Khi gọi bằng IP literal, certificate cần **IP SAN** tương ứng; DNS SAN chứa chuỗi 127.0.0.1 không thay thế IP SAN.

Không dựa vào Common Name (CN) như cách xác minh chính. Client hiện đại phải dựa trên SAN theo quy tắc hostname verification của implementation.

### 2.4. Wildcard certificate có giới hạn

Certificate có SAN DNS:*.partner.example thường có thể khớp orders.partner.example hoặc payments.partner.example, nhưng không khớp partner.example và cũng không khớp v1.orders.partner.example theo quy tắc wildcard một nhãn thông dụng. Đừng coi wildcard là quyền cho mọi subdomain ở mọi độ sâu.

### 2.5. SNI không thay hostname verification

**Server Name Indication (SNI)** cho phép client gửi tên server trong TLS handshake để server chọn certificate/virtual host phù hợp. **Hostname verification** kiểm tra certificate được chọn có hợp lệ cho hostname client định truy cập không.

Server có thể trả đúng certificate nhờ SNI nhưng certificate đó vẫn hết hạn, chain không tin cậy hoặc SAN sai. Ngược lại, nếu client dùng IP literal thay vì hostname, SNI có thể không mang DNS name mong muốn và server có thể trả certificate mặc định.

## 3. Truststore, keystore và SSLContext khác nhau

| Thành phần | Nội dung điển hình | Dùng để làm gì? |
| --- | --- | --- |
| **Truststore** | Trusted CA certificates/trust anchors | Xác minh certificate của peer |
| **Keystore** | Private key + certificate chain | Trình bày danh tính của chính mình |
| **TrustManagerFactory** | Tạo TrustManagers từ truststore | Quyết định certificate peer có được tin cậy không |
| **KeyManagerFactory** | Tạo KeyManagers từ keystore | Chọn certificate/private key của local endpoint |
| **SSLContext** | TrustManagers, KeyManagers, secure random và TLS provider state | Tạo TLS engines/sockets |
| **SSLParameters** | Protocols, cipher suites, endpoint identification và tham số TLS | Cấu hình TLS connection/engine |

**Cách nhớ:**

- Truststore trả lời: “Tôi tin CA/certificate nào khi peer trình bày danh tính?”
- Keystore trả lời: “Tôi có private key/certificate nào để trình bày danh tính của mình?”
- SSLContext trả lời: “TLS engine sẽ sử dụng trust/key material và cấu hình nào?”

### 3.1. HTTPS một chiều thông thường

Trong phần lớn lời gọi HTTPS thông thường:

- Client có **truststore** chứa public CA roots cần thiết.
- Server có **keystore** chứa private key và server certificate chain.
- Client xác minh server.
- Server không yêu cầu client certificate.

Client không cần private key chỉ để gọi HTTPS thông thường.

### 3.2. Mutual TLS (mTLS)

Trong mTLS, hai phía đều xác minh certificate:

- Client dùng truststore để xác minh server.
- Client dùng keystore để trình bày client certificate/private key.
- Server dùng truststore riêng để xác minh client certificate.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as HTTPS Server
    C->>S: ClientHello + SNI
    S-->>C: Server certificate chain
    Note over C: Client TrustManager + hostname verification
    C->>S: Client certificate (nếu server yêu cầu)
    Note over S: Server TrustManager xác minh client cert
    S-->>C: TLS handshake hoàn tất
    C->>S: HTTP request
    S-->>C: HTTP response
~~~

**Không nhầm mTLS với Bearer token:** mTLS chứng minh possession của private key/certificate ở tầng TLS; OAuth access token mang authorization claims/rights ở tầng ứng dụng. Hệ thống có thể yêu cầu cả hai.

## 4. Truststore mặc định của JDK và custom truststore

JDK thường cung cấp truststore mặc định cacerts trong thư mục security của Java runtime, ví dụ:

~~~text
<JAVA_HOME>/lib/security/cacerts
~~~

JSSE sử dụng trust configuration mặc định khi tạo default SSLContext, tùy runtime/system properties và cách ứng dụng khởi tạo client. Không nên sửa trực tiếp file cacerts của JDK đang chạy production như cách triển khai mặc định vì:

- Upgrade JDK có thể thay thế truststore.
- Nhiều ứng dụng dùng chung runtime có thể bị ảnh hưởng ngoài ý muốn.
- Khó audit CA nào được thêm/xóa.
- Quyền ghi runtime image có thể làm deployment khó tái lập.

Với private CA của đối tác, thường nên tạo **truststore riêng cho application/dependency**, được quản lý trong quy trình deployment, hoặc dùng trust configuration riêng theo từng HTTP client.

### 4.1. Truststore chỉ có private CA có thể làm mất public CA trust

Giả sử ứng dụng gọi hai API:

- https://orders.partner.example ký bởi private Partner CA.
- https://oauth.example.com ký bởi public CA có trong JDK default truststore.

Nếu tạo một custom truststore chỉ chứa Partner CA rồi dùng nó làm truststore duy nhất, token endpoint public có thể thất bại vì public CA không còn trong trust anchors của SSLContext đó.

Có ba lựa chọn:

1. Tạo **combined truststore** có các public CA cần thiết và private CA được phê duyệt.
2. Dùng **SSLContext riêng theo dependency**: client Orders dùng private truststore, client OAuth dùng default public trust.
3. Thiết kế composite trust manager đã được kiểm thử và audit nếu thật sự cần kết hợp trust policy ở runtime.

Không mặc định custom truststore tự động “bổ sung” vào JDK default. Với TrustManagerFactory.init(customKeyStore), custom store là nguồn trust material cho TrustManager đó.

### 4.2. Ưu tiên tin CA thay vì import leaf certificate

Khi có private PKI, thường import root CA hoặc CA intermediate được phê duyệt làm trust anchor. Import leaf certificate trực tiếp có thể tạo pinning hành vi ngoài ý muốn: khi server renew certificate, client sẽ lỗi dù hostname và CA chain vẫn hợp lệ.

Trusting an intermediate as trust anchor cũng là quyết định security cụ thể; cần quản lý scope, path constraints và rotation. Không import certificate chỉ vì openssl báo lỗi; trước hết xác định chain và issuer đúng.

### 4.3. Tạo PKCS12 truststore

Ví dụ import CA certificate đã được xác minh fingerprint:

~~~bash
keytool -importcert \
  -alias partner-root-ca \
  -file partner-root-ca.pem \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

keytool sẽ hỏi mật khẩu và xác nhận trust. Chỉ chấp nhận certificate sau khi đối chiếu fingerprint qua một kênh tin cậy với CA/operator. Không chấp nhận certificate chỉ vì nó được gửi kèm email hoặc tải từ cùng host đang gặp lỗi TLS.

Liệt kê nội dung:

~~~bash
keytool -list -v \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

Xem certificate file:

~~~bash
keytool -printcert -file partner-root-ca.pem
~~~

Mật khẩu không nên viết trực tiếp vào command line như -storepass ... trong shell history/process list. Dùng prompt hoặc cơ chế secret injection phù hợp.

### 4.4. Tạo combined truststore

Nếu cần cả public roots và private Partner CA, tạo một bản copy truststore đã được phê duyệt rồi thêm private CA vào bản đó. Không mutate runtime cacerts trực tiếp trên mọi pod. Quá trình build/deployment nên xác minh:

- JDK/runtime version nguồn của public trust anchors.
- Fingerprint CA riêng đã được phê duyệt.
- Alias rõ ràng, không trùng.
- Store type PKCS12/JKS được khai báo chính xác.
- Truststore checksum/version được quản lý.
- Rotation có overlap và có thể rollback.

## 5. Tạo SSLContext từ truststore trong Java

SSLContext là đối tượng quan trọng để cấu hình TLS cho HTTP client. Đoạn code sau tạo TrustManager từ một PKCS12 truststore và khởi tạo SSLContext chỉ với trust material đó.

### 5.1. Load truststore và tạo TrustManagerFactory

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

public record ClientTls(
        SSLContext sslContext,
        TrustManagerFactory trustManagerFactory,
        X509TrustManager x509TrustManager) {

    public static ClientTls fromPkcs12(
            Path trustStorePath,
            char[] trustStorePassword) throws Exception {

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStorePath)) {
            trustStore.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        X509TrustManager x509 = Arrays.stream(tmf.getTrustManagers())
                .filter(X509TrustManager.class::isInstance)
                .map(X509TrustManager.class::cast)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException(
                                "No X509TrustManager from truststore"));

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());

        return new ClientTls(context, tmf, x509);
    }
}
~~~

**Giải thích:**

- KeyStore.getInstance("PKCS12") mở đúng loại store đã tạo.
- KeyStore.load(...) đọc trust material; password là char[], tránh biến nó thành String khi có thể.
- TrustManagerFactory tạo TrustManagers theo default algorithm của JSSE provider.
- SSLContext.getInstance("TLS") tạo context hỗ trợ protocol TLS do provider/security policy cho phép.
- context.init(null, trustManagers, ...) không cấu hình client private key; đây là HTTPS server-authentication một chiều.
- X509TrustManager được giữ lại để API như OkHttp yêu cầu truyền rõ trust manager cùng socket factory.
- TrustManagerFactory được giữ để có thể cấu hình Netty SslContext khi connector hỗ trợ.

Trong ứng dụng thật, kiểm tra file truststore chỉ đọc được bởi identity của service; lấy password từ secret manager/config injection. Sau khi load, caller có thể xóa nội dung mảng password theo ownership policy, nhưng đừng sửa một mảng dùng chung trong khi thread khác vẫn đang load store.

### 5.2. Truststore path là cấu hình tin cậy

Không nhận truststore path từ query parameter, HTTP header hay request của người dùng. Path sai hoặc file bị thay thế có thể làm thay đổi trust boundary của toàn client. Nên:

- Đặt file trong deployment mount/read-only location.
- Kiểm tra file owner/permissions.
- Kiểm tra checksum/secret version khi startup.
- Fail startup khi truststore không load được.
- Không tự fallback sang trust-all/default nếu custom truststore hỏng.

### 5.3. Cấu hình SSLParameters

SSLParameters có thể đặt TLS protocols và HTTPS endpoint identification:

~~~java
import javax.net.ssl.SSLParameters;

SSLParameters sslParameters = new SSLParameters();
sslParameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
sslParameters.setEndpointIdentificationAlgorithm("HTTPS");
~~~

HTTPS endpoint identification yêu cầu kiểm tra hostname theo HTTPS rules. Không xóa endpoint identification algorithm hoặc tự viết verifier “luôn đúng”. Các TLS protocols ở ví dụ cần được hỗ trợ bởi JDK/provider và server; ưu tiên security defaults khi không có yêu cầu tương thích đặc biệt.

## 6. JDK HttpClient với custom SSLContext

JDK java.net.http.HttpClient cho phép gắn SSLContext và SSLParameters:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLParameters;
import java.nio.file.Path;

ClientTls tls = ClientTls.fromPkcs12(
        Path.of("/run/secrets/partner-truststore.p12"),
        trustStorePassword);

SSLParameters parameters = new SSLParameters();
parameters.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

HttpClient ordersHttp = HttpClient.newBuilder()
        .sslContext(tls.sslContext())
        .sslParameters(parameters)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Khi gọi:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://orders.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = ordersHttp.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**Điểm cần nhớ:**

- connectTimeout giới hạn thời gian thiết lập connection mới; nó không thay response timeout hoặc total business deadline.
- HttpRequest.timeout giới hạn một request; nó không tự bao phủ nhiều retries.
- followRedirects(NEVER) giúp tránh chuyển request/credential sang destination không dự kiến; nếu cần redirect, xử lý allowlist và auth forwarding có chủ đích.
- sslContext chứa trust policy của client này; client khác có thể dùng SSLContext khác.
- Hostname verification vẫn cần được bật; không dùng custom truststore như lý do tắt kiểm tra tên.

### 6.1. Default SSLContext và system properties

JSSE hỗ trợ các system properties như javax.net.ssl.trustStore, javax.net.ssl.trustStoreType và javax.net.ssl.trustStorePassword để cấu hình default trust material trong process. Cấu hình properties có thể ảnh hưởng **nhiều TLS clients** cùng dùng default SSLContext.

Điều đó hữu ích cho ứng dụng có trust policy toàn cục, nhưng nguy hiểm nếu chỉ một downstream cần private CA. Dùng custom SSLContext riêng thường giúp scope trust policy rõ hơn và giảm ảnh hưởng chéo.

Không đặt password thật trên command line hoặc đưa nó vào log startup. Cũng không giả định thay system property giữa runtime sẽ cập nhật SSLContext/client đã được khởi tạo; tạo context/client mới theo lifecycle được quản lý nếu trust material thay đổi.

## 7. Apache HttpClient 5 và Spring RestClient

Apache HttpClient 5 classic có thể dùng SSLConnectionSocketFactory với custom SSLContext, hostname verifier mặc định và connection manager có pool.

### 7.1. Cấu hình Apache HC5

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.DefaultHostnameVerifier;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactory;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactoryBuilder;
import org.apache.hc.core5.ssl.TLS;

SSLConnectionSocketFactory sslSocketFactory =
        SSLConnectionSocketFactoryBuilder.create()
                .setSslContext(tls.sslContext())
                .setHostnameVerifier(new DefaultHostnameVerifier())
                .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
                .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setSSLSocketFactory(sslSocketFactory)
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(12)
                .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();
~~~

Các class trên thuộc Apache HttpClient 5 classic; API cụ thể có thể được deprecate/thay đổi trong các minor releases mới. Kiểm tra version dependency đang dùng. DefaultHostnameVerifier giữ hostname verification theo chuẩn; không thay bằng verifier trả true.

**Connection manager là tài nguyên dùng chung** cho HTTP client trong application lifecycle. Đừng tạo manager/client mới cho mỗi request. Đóng client/manager theo lifecycle của Spring context khi shutdown.

### 7.2. Dùng Apache client trong Spring RestClient

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient ordersRestClient = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
~~~

RestClient sử dụng Apache HTTP engine đã được cấu hình TLS. Spring không tự thay truststore hay hostname verifier trong Apache client; trust policy nằm ở SSLContext/socket factory mà bạn truyền vào.

### 7.3. Pool và timeout vẫn là trách nhiệm riêng

TLS context giải quyết trust/handshake, **không** đặt mọi timeout và concurrency budget. Cần cấu hình riêng:

- Connection request/pool acquire timeout.
- TCP connect timeout.
- Response/read timeout.
- Connection TTL/idle eviction.
- Total business deadline và retry budget.
- Max total/per-route connections.
- In-flight bulkhead per logical upstream.

Không nhầm connectionRequestTimeout với certificate validation hoặc TLS handshake timeout. Pool acquire timeout có thể xảy ra **trước khi TLS handshake bắt đầu**.

## 8. Spring WebClient và Reactor Netty

Với WebClient sử dụng Reactor Netty, TLS engine thường là Netty SslContext, được tạo từ trust manager/certificate chain. Nếu truststore được load bằng JSSE TrustManagerFactory, Netty có thể dùng factory này.

### 8.1. Tạo Netty SslContext từ TrustManagerFactory

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

import java.time.Duration;

SslContext nettySslContext = SslContextBuilder.forClient()
        .trustManager(tls.trustManagerFactory())
        .protocols("TLSv1.3", "TLSv1.2")
        .build();

ConnectionProvider provider = ConnectionProvider.builder("orders")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .build();

HttpClient reactorHttp = HttpClient.create(provider)
        .secure(ssl -> ssl.sslContext(nettySslContext))
        .responseTimeout(Duration.ofSeconds(3));
~~~

ConnectionProvider giới hạn connection resources/pending acquisition theo semantics của Reactor Netty provider/pool; nó **không** thay thế global in-flight bulkhead.

Reactor Netty HttpClient bật hostname verification theo behavior HTTPS của connector ở các phiên bản hiện đại. Giữ default hostname verification; không cài custom handler/verifier vô hiệu hóa nó. Vì behavior có thể khác theo version/SSL provider, **hãy có integration test với certificate SAN sai hostname** để chứng minh connector đang kiểm tra đúng.

### 8.2. Gắn vào WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(reactorHttp))
        .build();
~~~

Đây là WebClient riêng cho Orders. Không dùng cùng WebClient có Bearer token hoặc custom trust policy cho URL tùy ý nếu không có destination allowlist. Khi service gọi nhiều hệ thống có CA/audience khác nhau, tạo clients/connectors có scope rõ.

### 8.3. Proxy trên Reactor Netty

~~~java
HttpClient proxiedHttp = HttpClient.create(provider)
        .proxy(spec -> spec
                .type(reactor.netty.transport.ProxyProvider.Proxy.HTTP)
                .host("proxy.internal.example")
                .port(8080))
        .secure(ssl -> ssl.sslContext(nettySslContext));
~~~

Đây là ví dụ HTTP proxy không có credentials. Nếu proxy yêu cầu authentication, dùng cấu hình credential được bảo vệ theo API/version phù hợp; không ghi username/password vào source hoặc logs. Bypass rules cần được kiểm soát để không vô tình bỏ qua egress security policy.

## 9. OkHttp và custom trust manager

OkHttp yêu cầu SSLSocketFactory **và** X509TrustManager tương ứng khi dùng custom trust material:

~~~java
import okhttp3.OkHttpClient;
import java.time.Duration;

OkHttpClient ordersOkHttp = new OkHttpClient.Builder()
        .sslSocketFactory(
                tls.sslContext().getSocketFactory(),
                tls.x509TrustManager())
        .connectTimeout(Duration.ofSeconds(2))
        .readTimeout(Duration.ofSeconds(3))
        .callTimeout(Duration.ofSeconds(5))
        .build();
~~~

Không đặt custom hostnameVerifier nếu không có yêu cầu đặc biệt đã được security review. OkHttp có hostname verifier mặc định; custom truststore không có nghĩa được phép bỏ xác minh hostname.

### 9.1. ConnectionPool không phải truststore

OkHttp ConnectionPool quản lý connection reuse/idle retention. Nó không quyết định CA nào được tin cậy. Tương tự, TLS SSLContext không giới hạn số calls đồng thời. Cấu hình TLS, pool, Dispatcher và in-flight gate là các chiều riêng.

### 9.2. Một client cho một trust boundary

Nếu Orders và Payments dùng CA khác nhau hoặc có chính sách certificate pinning khác nhau, nên tạo client instances tách biệt. OkHttp newBuilder() có thể chia sẻ một số resources như connection pool/dispatcher từ client gốc; kiểm tra rõ thành phần nào cần tách và thành phần nào có thể dùng chung.

## 10. Mutual TLS: thêm client certificate bằng keystore

Khi server yêu cầu mTLS, client phải trình bày certificate và proof-of-possession private key trong TLS handshake. Truststore vẫn cần để xác minh **server**.

### 10.1. Load keystore và tạo KeyManagerFactory

~~~java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

static SSLContext buildMtlsContext(
        Path clientKeyStorePath,
        char[] keyStorePassword,
        char[] privateKeyPassword,
        TrustManagerFactory serverTrustManagers) throws Exception {

    KeyStore clientKeys = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(clientKeyStorePath)) {
        clientKeys.load(in, keyStorePassword);
    }

    KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(clientKeys, privateKeyPassword);

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
            kmf.getKeyManagers(),
            serverTrustManagers.getTrustManagers(),
            new SecureRandom());

    return context;
}
~~~

Đoạn code giả định serverTrustManagers đã được khởi tạo từ truststore tin cậy CA của server. Client keystore cần có **PrivateKeyEntry** với private key và certificate chain thích hợp; chỉ import public certificate của client vào truststore không đủ để trình bày danh tính.

### 10.2. Server phải trust client certificate

mTLS có hai phía:

- Client xác minh server qua truststore của client.
- Server xác minh client certificate qua truststore/policy của server.

Client có thể load keystore đúng mà vẫn handshake thất bại nếu server không tin CA phát hành client cert, cert không đúng EKU clientAuth, key hết hạn hoặc server yêu cầu certificate khác.

### 10.3. mTLS và OAuth có thể cùng được yêu cầu

Một API có thể yêu cầu:

1. TLS client certificate để xác thực workload ở transport layer.
2. OAuth Bearer access token để kiểm tra scope/audience ở application layer.

Khi token bị ràng buộc với certificate, Resource Server còn kiểm tra token được sử dụng bởi đúng key/certificate. Không coi handshake mTLS thành công là quyền truy cập mọi endpoint.

## 11. Proxy, CONNECT tunnel và TLS inspection

Proxy thay đổi đường đi mạng nhưng không tự động thay đổi trust model. Phân biệt ba tình huống:

1. **HTTP proxy cho HTTPS destination:** client kết nối tới proxy và gửi CONNECT orders.partner.example:443; sau khi tunnel được thiết lập, TLS handshake thông thường diễn ra giữa client và origin qua tunnel.
2. **HTTPS proxy:** client có TLS connection riêng tới proxy; bên trong có thể tạo CONNECT tunnel và TLS tới origin. Đây là hai lớp TLS khác nhau.
3. **TLS inspection/interception proxy:** proxy kết thúc TLS từ client, kiểm tra traffic, rồi mở TLS connection khác tới origin. Client nhìn thấy certificate do enterprise proxy CA ký thay cho certificate gốc.

~~~mermaid
flowchart TD
    A["Client"] --> P["Corporate HTTP Proxy"]
    P -->|CONNECT host:443| T["TLS tunnel"]
    T --> O["Origin server"]
    A -. "TLS handshake qua tunnel" .-> O
    A2["Client"] --> I["TLS inspection proxy"]
    I -->|TLS session mới| O2["Origin server"]
    A2 -. "TLS bị kết thúc tại proxy" .-> I
~~~

### 11.1. HTTP CONNECT tunnel bình thường

Với CONNECT, proxy chỉ chuyển tiếp bytes trong tunnel. TLS peer mà client xác minh vẫn là origin (trừ khi có interception). Certificate chain và SAN phải phù hợp hostname origin.

Ví dụ JDK HttpClient dùng ProxySelector:

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

HttpClient throughProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.internal.example", 8080)))
        .sslContext(tls.sslContext())
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Đối với HTTPS destination, JDK HttpClient có thể dùng CONNECT qua HTTP proxy. Proxy authentication (407) là một lớp khác với origin authentication (401). Nếu proxy yêu cầu credential, cấu hình authenticator riêng, giới hạn đúng RequestorType.PROXY và không log credential.

### 11.2. TLS inspection proxy

Trong TLS inspection, proxy trình certificate thay thế cho orders.partner.example, thường được ký bởi enterprise inspection CA. Nếu policy tổ chức cho phép, client phải trust đúng CA đó trong truststore được quản lý.

Điều này có nghĩa **proxy trở thành một phần trust boundary**: nó có khả năng nhìn thấy dữ liệu sau khi TLS kết thúc. Cần đánh giá data classification, compliance, credential forwarding và những endpoint phải bypass inspection.

Không cài CA inspection vào mọi JVM/client một cách vô thức. Nếu client xử lý dữ liệu nhạy cảm hoặc dùng certificate pinning/mTLS end-to-end, TLS inspection có thể không phù hợp hoặc làm hỏng trust contract.

### 11.3. Proxy không được thay hostname verification

Ngay cả khi trust enterprise proxy CA, client vẫn phải xác minh certificate proxy cấp có SAN phù hợp hostname origin. Nếu proxy trả certificate cho proxy.internal.example trong khi request tới orders.partner.example, hostname verification phải thất bại.

### 11.4. Proxy 407 khác origin 401

- **407 Proxy Authentication Required:** proxy yêu cầu xác thực với proxy.
- **401 Unauthorized:** origin/resource server yêu cầu xác thực.
- **502/504 từ proxy:** proxy không tới được origin hoặc chờ origin quá lâu; không mặc nhiên là certificate trust error.

Metrics/logging cần ghi rõ lỗi phát sinh ở proxy hay origin; đừng gửi Bearer token resource tới proxy authentication header hoặc ngược lại.

## 12. Chẩn đoán TLS: lỗi nào thường có nghĩa gì?

| Thông báo/lỗi | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| PKIX path building failed | Không xây được chain tới trust anchor; thiếu CA/intermediate, CA sai, cert expired hoặc path constraints | Kiểm tra server chain, issuer, truststore và validity |
| unable to find valid certification path | TrustManager không tìm được trust path | Kiểm tra đúng truststore được SSLContext sử dụng |
| No subject alternative DNS name matching | SAN không khớp hostname URI | Sửa hostname/SAN/certificate, không bỏ verifier |
| No subject alternative names matching IP address | Gọi bằng IP nhưng cert không có IP SAN | Dùng DNS hostname đúng hoặc cấp IP SAN |
| certificate expired / not yet valid | Thời gian cert hoặc system clock | Kiểm tra NotBefore/NotAfter và clock/NTP |
| handshake_failure | Protocol/cipher, client cert, SNI, algorithm constraints hoặc peer policy | Bật TLS handshake diagnostics có kiểm soát |
| protocol_version | Không có TLS protocol chung | Cấu hình server/client protocol hiện đại tương thích |
| bad_certificate | Peer từ chối certificate hoặc chain | Kiểm tra mTLS, EKU, chain và trust |
| unknown_ca | Peer không tin CA của certificate bên kia | Kiểm tra truststore phía nhận |
| HTTP 407 | Proxy authentication | Cấu hình proxy credentials, không sửa origin truststore |
| HTTP 502/504 từ proxy | Proxy không tới/không nhận response origin | Kiểm tra route, DNS, egress, upstream |
| TLS thành công nhưng HTTP 401 | TLS đã hoàn tất; app authentication/token lỗi | Kiểm tra Bearer/token |
| TLS thành công nhưng HTTP 403 | Authorization policy/scope/role | Kiểm tra quyền, không import CA |

PKIX path building failed không phải lúc nào cũng là “thiếu root CA”. Có thể certificate hết hạn, intermediate không được server gửi, issuer sai, algorithm bị policy chặn hoặc custom truststore không phải store mà client đang dùng.

### 12.1. Kiểm tra certificate chain từ máy client

Với OpenSSL:

~~~bash
openssl s_client \
  -connect orders.partner.example:443 \
  -servername orders.partner.example \
  -showcerts \
  -verify_hostname orders.partner.example \
  -verify_return_error
~~~

Tham số -servername gửi SNI; -verify_hostname kiểm tra hostname. Kết quả từ OpenSSL giúp xem chain/handshake nhưng **không chứng minh** Java process đang dùng cùng truststore, proxy route, TLS provider hoặc algorithm policy.

In certificate file:

~~~bash
openssl x509 -in server.pem -noout -subject -issuer -dates -ext subjectAltName
~~~

Xem fingerprint:

~~~bash
openssl x509 -in partner-root-ca.pem -noout -fingerprint -sha256
~~~

Đối chiếu fingerprint với nguồn tin cậy độc lập, không dựa vào cùng endpoint đang bị nghi ngờ.

### 12.2. Kiểm tra truststore Java

~~~bash
keytool -list -v \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

Kiểm tra alias, owner/issuer, validity, SHA-256 fingerprint và entry type. Một certificate có trong store nhưng alias/entry type sai hoặc ứng dụng load nhầm path cũng có thể dẫn tới lỗi.

### 12.3. TLS debug của JSSE

Có thể bật tạm thời trong môi trường kiểm thử:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

Output có thể rất dài và chứa metadata kết nối/chứng chỉ. Không bật lâu trên production, không gửi log thô vào nơi không được phép và không giả định bật debug sẽ tự chỉ ra đúng truststore path. Kết hợp với app startup logging an toàn về truststore version/alias names, không in password/private key.

## 13. Certificate rotation và truststore lifecycle

CA/certificate không tồn tại vĩnh viễn. Rotation phải tránh khoảng thời gian client tin certificate cũ nhưng server đã chuyển certificate mới.

Một kế hoạch an toàn thường gồm:

1. Nhận thông báo CA/intermediate mới từ kênh tin cậy.
2. Xác minh fingerprint, issuer, validity, policy và phạm vi hostname.
3. Thêm CA mới vào truststore **trước** khi server chuyển.
4. Deploy truststore version mới tới các instances.
5. Kiểm thử kết nối tới endpoint mới và endpoint cũ nếu có overlap.
6. Chuyển certificate server theo kế hoạch.
7. Theo dõi handshake errors/connection reuse.
8. Sau thời gian overlap, gỡ trust anchor cũ khi không còn phụ thuộc.
9. Giữ rollback procedure và audit trail.

### 13.1. Thay truststore file không tự cập nhật SSLContext đã tạo

Khi ứng dụng đã load truststore vào KeyStore, tạo TrustManagerFactory, SSLContext, HTTP client và connection pool, việc thay file trên disk **không đảm bảo** client hiện hữu tự reload certificate. Có thể cần:

- Recreate SSLContext và client/connector.
- Gracefully swap client bean và drain old connections.
- Restart pods theo rollout.
- Dùng trust reload mechanism được library hỗ trợ và đã test.

Không đóng shared connection pool ngay khi có requests đang chạy; lifecycle rotation cần graceful shutdown/connection drain.

### 13.2. Truststore password và private key password là hai thông tin

PKCS12 có thể bảo vệ store và private key entry. KeyStore.load dùng store password; KeyManagerFactory.init dùng password để truy cập private key. Hai password có thể giống hoặc khác theo cấu hình, nhưng cần quản lý riêng và tránh hardcode.

### 13.3. Revocation: OCSP/CRL

Certificate revocation có thể được kiểm tra qua CRL/OCSP tùy JSSE provider và runtime configuration. **Không giả định mọi JDK HTTP client mặc định thực hiện mọi dạng revocation check theo policy tổ chức**. Nếu cần revocation enforcement, xác định cơ chế, responder availability, stapling/policy và test behavior khi responder không sẵn sàng.

## 14. Certificate pinning không thay thế PKIX và hostname verification

Certificate/public-key pinning có thể giới hạn trust vào một key hoặc certificate dự kiến. Nhưng pinning thêm một lớp rotation/availability risk:

- Server đổi certificate/key hợp lệ nhưng client chưa cập nhật pin → outage.
- Chỉ pin leaf certificate → renewal thường gây lỗi.
- Pin một key duy nhất → mất private key/compromise có thể tạo tình huống khó xoay.
- Pinning không thay thế hostname verification, expiry, chain policy hoặc authorization.

Nếu pinning thực sự cần, phải có **backup/next pin**, quy trình rotation trước thời điểm chuyển, kiểm thử cả hai key và emergency rollback. Không dùng pinning như cách bỏ qua certificate chain hoặc hostname checks.

## 15. Không bao giờ dùng trust-all hoặc hostname verifier luôn đúng

Anti-pattern thường gặp khi developer gặp PKIX path building failed:

~~~java
// ANTI-PATTERN - KHÔNG DÙNG.
javax.net.ssl.TrustManager[] trustAll = {
    new javax.net.ssl.X509TrustManager() {
        public java.security.cert.X509Certificate[] getAcceptedIssuers() {
            return new java.security.cert.X509Certificate[0];
        }
        public void checkClientTrusted(
                java.security.cert.X509Certificate[] chain,
                String authType) {}
        public void checkServerTrusted(
                java.security.cert.X509Certificate[] chain,
                String authType) {}
    }
};
~~~

Nếu checkServerTrusted không làm gì, client chấp nhận certificate server mà không xác minh chain. Nếu đồng thời hostname verifier luôn trả true, attacker có thể giả server và đọc Bearer token/client data.

**Cách sửa đúng** là xác định CA/chain thực, bổ sung trust anchor được xác minh, sửa SAN/hostname hoặc cấu hình proxy/PKI phù hợp. Không tắt TLS verification trong production, test hay sample code copy-paste.

## 16. Kiểm thử HTTPS với MockWebServer

Kiểm thử TLS phải chứng minh ít nhất ba trường hợp:

1. **Trusted CA + matching hostname:** handshake thành công.
2. **Untrusted CA:** handshake thất bại.
3. **Trusted CA + wrong hostname:** chain có thể tin cậy nhưng hostname verification thất bại.

Có thể dùng MockWebServer và okhttp-tls (ví dụ version 4.12.x) để tạo certificate test có SAN rõ ràng. Test chỉ dùng certificate giả trong loopback, không dùng CA test để tin cậy production.

### 16.1. Tạo HTTPS test server với SAN localhost

~~~java
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import java.net.InetAddress;

HeldCertificate serverCertificate =
        new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .build();

HandshakeCertificates serverTls =
        new HandshakeCertificates.Builder()
                .heldCertificate(serverCertificate)
                .build();

MockWebServer server = new MockWebServer();
server.useHttps(serverTls.sslSocketFactory(), false);
server.start(InetAddress.getByName("127.0.0.1"), 0);
~~~

HeldCertificate và HandshakeCertificates thuộc test dependency okhttp-tls. Certificate này là self-signed/test-only; SAN chỉ có localhost, không có 127.0.0.1.

### 16.2. Tạo client SSLContext tin test certificate

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.security.KeyStore;
import java.security.SecureRandom;

KeyStore testTrustStore = KeyStore.getInstance("PKCS12");
testTrustStore.load(null, null);
testTrustStore.setCertificateEntry(
        "mock-server",
        serverCertificate.certificate());

TrustManagerFactory testTmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
testTmf.init(testTrustStore);

SSLContext testSslContext = SSLContext.getInstance("TLS");
testSslContext.init(
        null, testTmf.getTrustManagers(), new SecureRandom());
~~~

Store trong bộ nhớ chỉ tin certificate test vừa tạo. Điều đó đủ để test trust chain nhưng **hostname verification vẫn phải bật**. Không đưa test certificate vào truststore production.

### 16.3. JDK HttpClient trusted certificate và hostname đúng

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLParameters;
import java.time.Duration;

import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

class TlsTrustAndHostnameTest {

    @Test
    void trustsTestCaAndAcceptsMatchingSan() throws Exception {
        // server, serverCertificate, testSslContext được tạo
        // như hai đoạn setup ở trên.
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("secure"));

        SSLParameters parameters = new SSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        HttpClient client = HttpClient.newBuilder()
                .sslContext(testSslContext)
                .sslParameters(parameters)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI url = URI.create(
                "https://localhost:" + server.getPort() + "/secure");
        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        var response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("secure", response.body());
    }
}
~~~

Đây là test method fragment trong class test; server và testSslContext cần được tạo trong setup/test scope trước khi dùng. Certificate SAN localhost phải khớp host của server.url(...). Không bỏ setEndpointIdentificationAlgorithm("HTTPS") để làm test dễ qua.

### 16.4. Trusted CA nhưng hostname sai phải thất bại

Dùng cùng server certificate và truststore, nhưng gọi bằng IP 127.0.0.1 trong khi certificate chỉ có SAN DNS localhost:

~~~java
URI wrongHost = URI.create(
        "https://127.0.0.1:" + server.getPort() + "/secure");

HttpRequest request = HttpRequest.newBuilder(wrongHost)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

assertThrows(java.io.IOException.class, () ->
        client.send(request, HttpResponse.BodyHandlers.ofString()));

assertEquals(0, server.getRequestCount());
~~~

Đoạn là fragment dùng client đã cấu hình truststore ở test trước. Handshake phải bị chặn trước khi HTTP request được xử lý; exact exception wrapping có thể khác theo JDK/provider, vì vậy assertion vào IOException là mức tổng quát hơn việc yêu cầu một subtype cụ thể. Đảm bảo test server bind loopback IPv4 khi gọi 127.0.0.1.

### 16.5. Untrusted CA phải thất bại

Tạo một client dùng default truststore hoặc một truststore test khác **không chứa** serverCertificate. Gọi URL localhost. Certificate chain self-signed không được trust, nên handshake phải thất bại. Test này tách biệt với hostname mismatch: ở đây hostname đúng nhưng trust anchor không có.

### 16.6. Test qua OkHttp

Với cùng test certificate, HandshakeCertificates có thể tạo client trust manager:

~~~java
import okhttp3.OkHttpClient;
import okhttp3.tls.HandshakeCertificates;

HandshakeCertificates clientCertificates =
        new HandshakeCertificates.Builder()
                .addTrustedCertificate(serverCertificate.certificate())
                .build();

OkHttpClient client = new OkHttpClient.Builder()
        .sslSocketFactory(
                clientCertificates.sslSocketFactory(),
                clientCertificates.trustManager())
        .build();
~~~

Không thiết lập hostnameVerifier luôn trả true. Test hostname mismatch phải tiếp tục fail. Nếu muốn kiểm tra Apache HC5/WebClient, tái sử dụng test CA nhưng tạo SSLContext/Netty SslContext tương ứng; không suy rằng một test OkHttp chứng minh mọi connector có cùng behavior.

## 17. Công cụ chẩn đoán khi triển khai

Một quy trình điều tra tốt đi theo thứ tự:

1. Xác nhận URI hostname thực tế mà client gọi.
2. Xác nhận route/proxy/DNS của process.
3. Xem certificate server trả về qua SNI.
4. Kiểm tra SAN, validity, issuer và intermediate chain.
5. Kiểm tra truststore file/path/type/alias mà client thực sự load.
6. Kiểm tra protocol/cipher/ALPN và mTLS requirement.
7. Kiểm tra hostname verification còn bật.
8. Kiểm tra sự khác biệt giữa local laptop, container image và production runtime.

### 17.1. Log startup an toàn

Có thể ghi:

- Truststore logical name/version/checksum.
- Store type PKCS12.
- Số trusted entries.
- Alias names đã được phê duyệt (nếu không nhạy cảm).
- JDK version, TLS provider và configured protocols.
- Logical downstream và proxy route.

Không log truststore password, private key, raw keystore, Bearer token hay toàn bộ headers.

### 17.2. Phân biệt lỗi TLS với lỗi HTTP

Nếu TLS handshake chưa hoàn tất, thường **không có HTTP status** từ origin. Không báo “API trả 401” khi thực tế client chưa qua TLS. Ngược lại, khi đã nhận HTTP 401/403, TLS đã hoàn tất; lúc đó kiểm tra application auth/authorization thay vì import CA.

### 17.3. ALPN và HTTP/2

ALPN thương lượng protocol ứng dụng như HTTP/1.1 hoặc HTTP/2 trong TLS handshake. Nếu TLS thành công nhưng HTTP/2 không được chọn, client có thể fallback HTTP/1.1 theo engine/policy. Không coi ALPN mismatch là hostname mismatch. Proxy, TLS inspection và custom SSL provider có thể ảnh hưởng negotiation.

## 18. Bảng quyết định nhanh

| Triệu chứng | Truststore? | Hostname? | Proxy/TLS? | Hướng xử lý đầu tiên |
| --- | --- | --- | --- | --- |
| PKIX path building failed | Có thể | Thường không phải nguyên nhân chính | Có thể inspection CA | Xem chain, trust anchor, intermediate, expiry |
| SAN DNS mismatch | Không nhất thiết | **Có** | Proxy có thể cấp sai SAN | Dùng hostname đúng/cấp certificate đúng |
| IP SAN mismatch | Không nhất thiết | **Có** | Có thể do gọi IP qua proxy | Dùng DNS hostname hoặc IP SAN |
| unknown_ca trong mTLS | Truststore của phía nhận | Có thể | TLS termination ảnh hưởng | Xác định cert nào peer không tin |
| protocol_version | Không | Không | TLS interception có thể | Kiểm tra protocol overlap/JDK policy |
| 407 | Không phải origin trust | Không | **Proxy auth** | Cấu hình proxy credentials |
| 401 sau TLS | Không | Không | TLS đã xong | Kiểm tra Bearer/token |
| 403 sau TLS | Không | Không | TLS đã xong | Kiểm tra scope/authorization |
| 502/504 từ proxy | Không nhất thiết | Không nhất thiết | Proxy route/upstream | Kiểm tra egress/DNS/upstream |

## 19. Những sai lầm thường gặp

**“Import CA là hostname verification tự đúng.”** Không. Chain trust và SAN hostname là hai phép kiểm tra độc lập.

**“Truststore và keystore là cùng một file nên cùng một ý nghĩa.”** Không. Truststore xác minh peer; keystore chứa private key/certificate của local identity.

**“Một HTTPS client bình thường cần client certificate.”** Không. mTLS chỉ khi server yêu cầu/contract quy định.

**“Có thể dùng trust-all để bỏ qua certificate self-signed.”** Không an toàn. Hãy trust CA test/private đã được xác minh trong truststore riêng.

**“Hostname verifier luôn true chỉ ảnh hưởng test.”** Không. Nếu copy sang production, client có thể chấp nhận server giả và rò Bearer token.

**“Certificate CN đúng là đủ.”** Không nên dựa vào CN; kiểm tra SAN DNS/IP theo hostname verification.

**“Dùng IP thay hostname không ảnh hưởng TLS.”** Có. IP literal yêu cầu IP SAN tương ứng; SNI cũng có thể thay đổi.

**“Server không gửi intermediate thì import root thêm lần nữa.”** Không giải quyết đúng nguyên nhân. Sửa server full chain hoặc path theo PKI.

**“Custom truststore tự bổ sung vào default cacerts.”** Không mặc nhiên; custom TrustManager thường chỉ dùng trust anchors trong store đó. Kết hợp public/private trust có chủ đích.

**“Truststore private-only vẫn truy cập mọi public sites.”** Không nếu public roots không nằm trong trust configuration đó.

**“Thay file truststore trên disk là SSLContext tự reload.”** Không đảm bảo. Client đã tạo có thể giữ trust managers cũ.

**“HTTPS proxy luôn nhìn thấy payload.”** Không. CONNECT tunnel bình thường chuyển tiếp TLS; TLS inspection mới kết thúc và tái lập TLS.

**“Proxy 407 là lỗi certificate của origin.”** Không. 407 là proxy authentication; origin 401/403 là tầng ứng dụng.

**“mTLS thành công đồng nghĩa có quyền API.”** Không. Token/scope/authorization vẫn được kiểm tra riêng.

**“JDK HttpClient, Apache, WebClient và OkHttp tự dùng cùng custom truststore.”** Không. Mỗi client/connector cần được cấu hình SSLContext/TrustManager tương ứng.

**“Pool acquire timeout là TLS handshake timeout.”** Không. Chờ slot pool xảy ra trước khi có thể bắt đầu kết nối.

**“TLS debug nên bật mãi trong production.”** Không. Output lớn và có thể chứa metadata nhạy cảm; chỉ bật có kiểm soát.

**“Pin leaf certificate là cách tốt nhất cho mọi API.”** Không. Rotation thường làm pin lỗi; pinning cần kế hoạch key overlap/backup và không thay PKIX/hostname verification.

## 20. Checklist production

- [ ] Biết URI hostname thực tế và DNS/proxy route của process.
- [ ] Phân biệt truststore, keystore, TrustManagerFactory, KeyManagerFactory và SSLContext.
- [ ] Truststore chỉ chứa CA/trust anchors được xác minh fingerprint.
- [ ] Server gửi đầy đủ leaf/intermediate chain theo PKI.
- [ ] Certificate còn hạn, đúng EKU/key usage và thuật toán được chấp nhận.
- [ ] Hostname verification bật và dựa trên SAN DNS/IP.
- [ ] Không dùng trust-all TrustManager hoặc hostname verifier luôn true.
- [ ] Custom truststore không vô tình loại bỏ public roots cần thiết.
- [ ] Truststore/keystore được mount read-only, versioned và secret-managed.
- [ ] SSLContext scope theo logical downstream khi trust boundaries khác nhau.
- [ ] JDK HttpClient được cấu hình SSLContext và HTTPS endpoint identification.
- [ ] Apache HC5 dùng SSLConnectionSocketFactory/DefaultHostnameVerifier phù hợp version.
- [ ] Spring RestClient dùng request factory có TLS policy đã kiểm chứng.
- [ ] WebClient/Reactor Netty dùng Netty SslContext tương thích trust managers và hostname verification.
- [ ] OkHttp custom socket factory đi cùng X509TrustManager tương ứng.
- [ ] mTLS client certificate nằm trong keystore và server trust client CA.
- [ ] Proxy CONNECT, HTTPS proxy và TLS inspection được phân biệt rõ.
- [ ] Proxy CA chỉ được trust theo policy; không bypass hostname checks.
- [ ] 407/401/403/TLS handshake failures có metrics/error taxonomy riêng.
- [ ] TLS protocols/ciphers theo security policy hiện đại; không bật TLS lỗi thời để “sửa nhanh”.
- [ ] Có quy trình CA/certificate rotation, overlap và rollback.
- [ ] Đã kiểm thử untrusted CA, trusted CA/matching SAN và wrong hostname.
- [ ] Đã kiểm thử mTLS nếu hệ thống yêu cầu.
- [ ] TLS debug chỉ bật có thời hạn và không lộ secret/token.
- [ ] Timeout, pool, retry và business deadline được cấu hình riêng ngoài TLS.

## 21. Bài tập thực hành tổng hợp

Bạn có hai upstream:

- Orders dùng private Partner CA và HTTPS/HTTP2.
- OAuth Authorization Server dùng public CA.
- Môi trường staging đi qua corporate HTTP proxy; production có một nhóm workloads yêu cầu mTLS.

Thực hiện:

1. Vẽ certificate chain cho Orders gồm leaf, intermediate và root; giải thích certificate nào server phải gửi và certificate nào client trust.
2. Tạo PKCS12 truststore chứa private root CA đã xác minh fingerprint.
3. Tạo SSLContext từ truststore và dùng SSLParameters.setEndpointIdentificationAlgorithm("HTTPS").
4. Cấu hình JDK HttpClient riêng cho Orders; chứng minh token endpoint public vẫn dùng trust configuration phù hợp.
5. Gắn Apache HC5 SSLConnectionSocketFactory/DefaultHostnameVerifier vào Spring RestClient và xác minh pool/timeout riêng.
6. Tạo Netty SslContext từ TrustManagerFactory, gắn vào Reactor Netty WebClient và test SAN mismatch.
7. Cấu hình OkHttp custom socket factory với đúng X509TrustManager.
8. Tạo certificate test SAN localhost, kiểm thử HTTPS thành công với trusted test CA.
9. Gọi cùng server bằng 127.0.0.1 khi certificate chỉ có DNS SAN localhost; xác minh handshake thất bại.
10. Tạo một client không trust test CA; xác minh PKIX path validation thất bại.
11. Mô phỏng server thiếu intermediate; so sánh server full chain và client import thêm certificate.
12. Thử certificate expired/not-yet-valid và điều tra clock/NTP.
13. Cấu hình mTLS keystore cho client, truststore cho server và xác minh handshake khi thiếu client certificate.
14. Dùng HTTP CONNECT proxy bình thường; xác định TLS peer vẫn là origin.
15. Mô phỏng TLS inspection CA trong staging và đánh giá data/security boundary trước khi trust.
16. Mô phỏng proxy 407, origin 401, hostname mismatch và proxy 504; ghi nhận metrics khác nhau.
17. Tạo truststore combined public/private, kiểm tra cả hai upstream; so sánh với private-only store.
18. Lập kế hoạch CA rotation overlap, rollout, connection drain và rollback.
19. Kiểm tra JDK TLS debug trên local test; loại bỏ secret/headers khỏi log.
20. Kiểm tra TLS behavior sau khi nâng JDK/Apache/Reactor Netty version.

### Câu hỏi tự kiểm tra

**1.** Truststore dùng để làm gì?  
**Đáp án:** Chứa trust anchors/CA mà client chấp nhận khi xác minh certificate của peer.

**2.** Keystore khác truststore thế nào?  
**Đáp án:** Keystore thường chứa private key và certificate chain của chính endpoint; truststore chứa CA/certificate được dùng để xác minh peer.

**3.** SSLContext là gì?  
**Đáp án:** TLS context kết hợp key managers, trust managers, provider và secure random để tạo TLS engines/sockets.

**4.** Chain tin cậy nhưng hostname sai thì HTTPS có thành công không?  
**Đáp án:** Không. Hostname verification phải khớp SAN với hostname/IP trong URI.

**5.** Vì sao IP literal có thể lỗi dù DNS SAN đúng?  
**Đáp án:** IP cần IP SAN tương ứng; DNS SAN localhost không đại diện IP 127.0.0.1.

**6.** mTLS cần những material nào ở client?  
**Đáp án:** Truststore để xác minh server và keystore có client private key/certificate chain để trình bày danh tính client.

**7.** Custom truststore chỉ có private CA có trust public CA mặc định không?  
**Đáp án:** Không mặc nhiên. Nếu cần cả hai, tạo combined truststore hoặc cấu hình trust policy riêng rõ ràng.

**8.** HTTP CONNECT proxy có nhìn thấy plaintext TLS payload không?  
**Đáp án:** Không trong tunnel TLS thông thường; TLS inspection proxy mới kết thúc TLS và mở một phiên TLS khác tới origin.

**9.** 407 và 401 khác nhau thế nào?  
**Đáp án:** 407 là proxy authentication; 401 là origin/resource authentication.

**10.** Vì sao không dùng trust-all hoặc hostname verifier luôn true?  
**Đáp án:** Chúng bỏ xác minh peer, tạo nguy cơ man-in-the-middle và lộ Bearer token/credential.

> **Ghi nhớ:** HTTPS client cần đồng thời **trust chain** và **hostname verification**. Truststore quyết định CA nào được tin; SSLContext đưa trust/key material vào TLS runtime; hostname verification xác minh certificate dành đúng cho host trong URI. mTLS bổ sung danh tính client qua keystore, còn proxy có thể tạo thêm trust boundary. Hãy cấu hình riêng theo HTTP engine, kiểm thử CA/hostname bằng HTTPS server cục bộ và quản lý rotation có kế hoạch — **không bao giờ tắt xác minh TLS để che lỗi**.
