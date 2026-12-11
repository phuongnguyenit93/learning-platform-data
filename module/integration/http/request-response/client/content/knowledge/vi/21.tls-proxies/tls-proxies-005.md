# Cấu hình SSL bundle trong Spring Boot

Một HTTP client gọi dịch vụ HTTPS cần biết **tin cậy CA nào**, **có phải trình bày chứng thư client hay không**, **dùng private key nào**, và **kết nối qua proxy nào**. Nếu mỗi client tự tạo SSLContext, tự đọc keystore và tự cấu hình trust manager, ứng dụng dễ có nhiều cấu hình TLS khác nhau, khó xoay vòng chứng thư và khó kiểm tra khi môi trường thay đổi.

**SSL bundle của Spring Boot** gom cấu hình TLS có tên vào một cấu trúc dùng lại được. Ứng dụng có thể khai báo bundle bằng JKS/PKCS12 hoặc PEM, sau đó đưa bundle vào RestClient, WebClient, RestTemplate hay tự tạo SSLContext cho JDK HttpClient và transport khác. Bundle giúp chuẩn hóa vật liệu TLS; nó **không tự cấu hình proxy, không tự áp dụng cho mọi HTTP client và không thay thế kiểm tra hostname**.

Bài thuộc chương **TLS và proxy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung tập trung vào cấu hình SSL bundle cho HTTP client tích hợp dịch vụ: truststore, keystore, mutual TLS, wiring theo client, proxy, quản lý chứng thư, kiểm thử và xử lý lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích SSL bundle là gì và Spring Boot quản lý các bundle có tên như thế nào.
2. Phân biệt keystore, truststore, certificate chain, private key và CA.
3. Khai báo SSL bundle từ JKS/PKCS12 hoặc PEM trong application.yml.
4. Cấu hình TLS một chiều và mutual TLS (mTLS) cho HTTP client.
5. Gắn bundle đúng phạm vi vào Spring RestClient, WebClient và JDK HttpClient.
6. Hiểu vì sao SSL bundle không đồng nghĩa với cấu hình HTTP proxy.
7. Lập kế hoạch cập nhật/rotation certificate mà không làm rò rỉ tài nguyên hoặc gián đoạn không cần thiết.
8. Kiểm thử hostname verification, trust chain, client certificate, proxy CONNECT và lỗi TLS thường gặp.

## 2. SSL bundle giải quyết vấn đề gì?

Một ứng dụng có thể gọi nhiều dịch vụ:

- Catalog API dùng CA nội bộ của doanh nghiệp.
- Partner API yêu cầu mutual TLS với client certificate riêng.
- Public API dùng CA công khai được JVM tin cậy.
- Một dịch vụ khác cần truststore chứa CA riêng của môi trường thử nghiệm.

Nếu cấu hình TLS nằm rải rác trong từng HTTP client, việc đổi certificate có thể yêu cầu sửa nhiều nơi. Spring Boot SSL bundle cho phép đặt tên cho một bộ cấu hình và truy xuất lại bằng tên đó.

~~~text
                 application.yml / config
                          |
                          v
                 Spring Boot SSL bundles
                    /            \
                   /              \
             partner-mtls       internal-ca
             - keystore         - truststore
             - truststore       - TLS options
             - TLS options
                   |                |
                   v                v
              WebClient          RestClient
                   |
                   v
             TLS connection
                   |
                   v
             Remote HTTPS API
~~~

Một SSL bundle mô tả những thành phần TLS cần thiết, gồm:

- **Key material:** chứng thư và private key mà client có thể trình bày cho server.
- **Trust material:** CA/chứng thư mà client tin cậy khi xác minh certificate của server.
- **SSL options:** các tùy chọn TLS như protocol và cipher suites được hỗ trợ theo API/version.
- **SSLContext:** đối tượng TLS có thể tạo ra để gắn vào transport tương thích.

Bundle là **cấu hình TLS có tên**, không phải một connection pool và cũng không phải một proxy definition. HTTP client/transport vẫn chịu trách nhiệm tạo socket, bắt tay TLS, xác minh endpoint và quản lý kết nối.

## 3. Keystore và truststore khác nhau như thế nào?

| Thành phần | Chứa gì? | Dùng để làm gì? |
| --- | --- | --- |
| **Keystore** | Private key và certificate chain của chính client (hoặc server) | Trình bày danh tính của client khi server yêu cầu mTLS |
| **Truststore** | CA certificate hoặc certificate được tin cậy | Xác minh certificate chain mà server trình bày |
| **Private key** | Khóa bí mật tương ứng với client certificate | Chứng minh client sở hữu danh tính trong handshake |
| **Client certificate** | Public certificate và thông tin danh tính | Gửi cho server khi server yêu cầu client authentication |
| **CA certificate** | Certificate của tổ chức/cơ quan cấp phát | Xác minh chữ ký trong certificate chain |

### HTTPS một chiều (server authentication)

Trong HTTPS thông thường:

1. Server trình bày certificate.
2. Client kiểm tra chữ ký chain dựa trên truststore/trust manager.
3. Client xác minh hostname của URL có khớp Subject Alternative Name (SAN) trong certificate hay không.
4. Hai phía thương lượng TLS session.

Client thường **không cần keystore riêng** trong trường hợp này. Nó cần truststore tùy chỉnh nếu server dùng CA nội bộ chưa có trong trust material mặc định.

### Mutual TLS (mTLS)

Với mTLS, server cũng yêu cầu client chứng minh danh tính:

1. Client xác minh certificate của server qua truststore.
2. Server gửi yêu cầu client certificate.
3. Client chọn certificate/private key phù hợp từ keystore.
4. Client chứng minh quyền sở hữu private key trong handshake.
5. Server xác minh client certificate theo truststore/policy của server.

~~~text
Client                                             Server
  |                                                  |
  |<------------- Server Certificate ----------------|
  |                                                  |
  | Verify CA chain + hostname                       |
  |                                                  |
  |<------------- CertificateRequest ----------------|
  |                                                  |
  | Client Certificate + proof of private key        |
  |------------------------------------------------->|
  |                                                  |
  |                         Verify client certificate|
  |                                                  |
  |<=============== TLS session ====================>|
~~~

**Không hoán đổi vai trò:** truststore của client dùng để tin cậy server; keystore của client dùng để trình bày danh tính client. Việc đặt cùng một certificate vào cả hai nơi không tự tạo mTLS đúng cách.

## 4. Chọn loại SSL bundle: JKS/PKCS12 hay PEM?

Spring Boot hỗ trợ khai báo SSL bundle theo hai nhóm chính:

| Loại bundle | Vật liệu đầu vào | Phù hợp khi |
| --- | --- | --- |
| **JKS bundle** | Java KeyStore, bao gồm JKS hoặc PKCS12 | Certificate/private key đã được đóng gói trong keystore/truststore |
| **PEM bundle** | Certificate và private key ở file PEM riêng | Hệ thống cấp phát certificate theo định dạng PEM, container/secret mount |

**PKCS12** thường dùng phần mở rộng .p12 hoặc .pfx. Nó có thể chứa private key và certificate chain. **JKS** là định dạng keystore Java truyền thống. **PEM** là định dạng văn bản mã hóa Base64 với marker như BEGIN CERTIFICATE hoặc BEGIN PRIVATE KEY.

Định dạng file không quyết định mức độ an toàn. Bảo vệ private key, password và quyền đọc file quan trọng hơn việc chọn JKS hay PEM.

### Khi nào chọn JKS/PKCS12?

- Đội vận hành đã cấp sẵn file .p12 chứa client key và chain.
- Truststore được quản lý như một artifact bảo mật.
- Muốn giữ key, certificate và alias trong một keystore.
- Cần tương thích với quy trình Java/keytool hiện tại.

### Khi nào chọn PEM?

- Certificate và private key được mount riêng từ secret manager hoặc orchestrator.
- Hệ thống cấp phát tự động xuất .crt/.pem và .key.
- Muốn cập nhật certificate chain/private key bằng cách thay file được mount.
- Hạ tầng TLS hiện có quản lý PEM thay vì Java keystore.

Không chuyển đổi định dạng chỉ để dùng SSL bundle nếu quy trình cấp phát hiện tại đã đáp ứng yêu cầu bảo mật và vận hành.

## 5. Khai báo JKS/PKCS12 SSL bundle trong application.yml

Ví dụ dưới đây cấu hình **mTLS client** cho Partner API. Client có certificate/private key riêng và tin cậy CA của partner:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        partner-mtls:
          key:
            alias: integration-client
            password: ${PARTNER_KEY_PASSWORD}
          keystore:
            location: file:/etc/integration/tls/partner-client.p12
            password: ${PARTNER_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/integration/tls/partner-trust.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

Trong cấu hình thật, các giá trị password ở ví dụ phải được thay bằng placeholder từ environment hoặc secret manager, không commit password vào repository. Các tên PARTNER_KEY_PASSWORD, PARTNER_KEYSTORE_PASSWORD và PARTNER_TRUSTSTORE_PASSWORD chỉ biểu thị secret cần được cấp từ môi trường.

Ý nghĩa:

- partner-mtls là tên bundle; ứng dụng dùng đúng tên này khi wiring client.
- key.alias chọn entry chứa private key/client certificate nếu keystore có nhiều entry.
- key.password là password bảo vệ private key entry nếu khác password keystore.
- keystore.location trỏ tới file chứa key và certificate chain của client.
- truststore.location trỏ tới truststore chứa CA mà client dùng để xác minh server.
- type chỉ rõ định dạng store; với file PKCS12, dùng PKCS12.
- Password được lấy từ biến môi trường hoặc secret injection, không commit giá trị thật vào repository.

Nếu client **không dùng mTLS**, chỉ cần cấu hình truststore khi muốn thay trust material mặc định. Không khai báo keystore chỉ vì URL dùng HTTPS.

### Ví dụ chỉ dùng truststore tùy chỉnh

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        internal-ca:
          truststore:
            location: file:/etc/integration/tls/internal-ca.p12
            password: ${INTERNAL_CA_PASSWORD}
            type: PKCS12
~~~

Bundle này chỉ cung cấp trust material. Client sẽ xác minh certificate của server theo CA được cấu hình; nó không trình bày client certificate.

### Lưu ý đường dẫn resource

- classpath: phù hợp với tài nguyên đóng gói trong ứng dụng, nhưng private key production thường nên được mount từ secret store có kiểm soát.
- file: phù hợp với file được triển khai/mount ở môi trường chạy.
- Đường dẫn phải tồn tại và process phải có quyền đọc.
- Không dùng đường dẫn tuyệt đối của máy developer trong cấu hình production.
- Không đưa password thật vào file YAML được commit.

## 6. Khai báo SSL bundle từ PEM

Nếu certificate và private key được quản lý thành file riêng, có thể dùng PEM bundle:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        partner-mtls:
          keystore:
            certificate: file:/etc/integration/tls/client-chain.crt
            private-key: file:/etc/integration/tls/client.key
            private-key-password: ${PARTNER_KEY_PASSWORD}
          truststore:
            certificate: file:/etc/integration/tls/partner-ca.crt
~~~

Trong cấu hình này:

- keystore.certificate chứa client certificate và chain cần thiết.
- keystore.private-key trỏ đến private key tương ứng.
- private-key-password chỉ cần khi private key được mã hóa bằng password.
- truststore.certificate cung cấp CA/certificate tin cậy để xác minh server.

Định dạng PEM cần tương thích với loại private key và certificate mà Spring Boot/JVM hỗ trợ. Kiểm tra chain, key encoding và thuật toán; không giả định mọi định dạng PEM tùy biến đều được đọc như nhau.

### Chỉ cấu hình truststore PEM

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        internal-api:
          truststore:
            certificate: file:/etc/integration/tls/internal-root-ca.pem
~~~

Đây là trường hợp client chỉ cần tin cậy CA nội bộ khi xác minh server. Không có client private key nên không thực hiện mTLS.

## 7. TLS options: protocol, cipher và giới hạn tương thích

SSL bundle có thể mang các TLS options được Spring Boot và SSLContext hỗ trợ. Ví dụ cấu hình protocol:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        partner-mtls:
          options:
            enabled-protocols:
              - TLSv1.3
              - TLSv1.2
~~~

Chỉ bật những protocol được policy bảo mật của tổ chức và server đích chấp nhận. TLS 1.3 nên được ưu tiên khi hệ thống tương thích; TLS 1.2 vẫn có thể cần cho một số đối tác. Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 cho hệ thống mới.

Cipher suites cần lựa chọn theo phiên bản TLS, JDK provider và server. Đặt một danh sách cipher cứng có thể làm handshake thất bại khi runtime thay đổi. Nếu không có yêu cầu kiểm soát cipher cụ thể, cân nhắc để JVM/provider chọn tập an toàn mặc định.

**SSL bundle không phải nơi sửa hostname verification.** Hostname verification vẫn phải bật. Nếu certificate không có SAN khớp hostname, cần cấp certificate đúng hoặc gọi endpoint bằng hostname được chứng thư bao phủ; không tắt xác minh để làm request chạy được.

## 8. Dùng SSL bundle với Spring RestClient

Spring Boot cung cấp tích hợp để áp dụng bundle vào builder của RestClient. Ví dụ với Spring Boot có RestClient SSL integration (Boot 3.2+):

~~~java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerRestClientConfiguration {

    @Bean
    RestClient partnerRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner-mtls"))
                .build();
    }
}
~~~

RestClientSsl.fromBundle(...) tạo customizer để cấu hình TLS từ bundle đã đăng ký. Builder được Spring Boot quản lý có thể được cấu hình theo auto-configuration và request factory hiện diện trong classpath.

### Điều cần xác minh

- Dependency và version Spring Boot có cung cấp RestClientSsl.
- RestClient đang dùng request factory nào (JDK, Apache, Jetty hoặc implementation khác).
- Request factory đó có nhận được SSLContext/options từ bundle trong version hiện tại hay không.
- Nếu tự tạo request factory, SSL bundle có được chuyển vào đúng TLS configuration của transport hay không.

Không tạo một RestClient mới cho mỗi request. Dùng bean tái sử dụng và connection pool phù hợp với traffic.

## 9. Dùng SSL bundle với Spring WebClient

Với WebClient và Reactor Netty, Spring Boot cung cấp WebClientSsl để áp dụng bundle:

~~~java
import org.springframework.boot.autoconfigure.web.reactive.function.client.WebClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class PartnerWebClientConfiguration {

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            WebClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner-mtls"))
                .build();
    }
}
~~~

Tích hợp này áp dụng SSL bundle vào HTTP connector được Spring Boot hỗ trợ. Trong ứng dụng thực, cần kiểm tra transport đang dùng và các customizer khác trên WebClient builder.

### Kết hợp pool, timeout và SSL

TLS chỉ là một phần của HTTP client. WebClient còn cần pool, connect timeout, response timeout và deadline theo yêu cầu. Nếu tự tạo Reactor Netty connector, phải gắn SSLContext từ bundle vào đúng transport theo API của phiên bản Reactor Netty/Spring Boot đang dùng; không giả định một custom connector sẽ tự nhận customizer của builder.

ConnectionProvider phải được quản lý theo vòng đời ứng dụng và dispose khi shutdown nếu ứng dụng tự tạo provider. Không tạo pool mới cho từng request.

## 10. Dùng SSL bundle với JDK HttpClient

JDK HttpClient nhận một SSLContext. Có thể lấy SSLContext từ bundle thông qua SslBundles:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PartnerJdkClientConfiguration {

    @Bean
    HttpClient partnerJdkHttpClient(SslBundles sslBundles) {
        SslBundle bundle = sslBundles.getBundle("partner-mtls");

        return HttpClient.newBuilder()
                .sslContext(bundle.createSslContext())
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }
}
~~~

SslBundles.getBundle(name) trả về bundle đã cấu hình. createSslContext() tạo SSLContext từ key/trust managers và options của bundle. JDK HttpClient vẫn quản lý ALPN, connection reuse và HTTP protocol theo khả năng của endpoint.

**Lưu ý:** JDK HttpClient API chuẩn không có setter riêng cho mọi TLS option của Spring Boot bundle. Nếu cần cấu hình chi tiết SSLParameters, kiểm tra API/version và hành vi của JDK; không tự vô hiệu hóa hostname verification hoặc trust validation.

## 11. Sử dụng SslBundles và SslBundle trực tiếp

Trong trường hợp cần wiring một transport không có customizer Spring Boot, có thể lấy bundle trực tiếp:

~~~java
import javax.net.ssl.SSLContext;
import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;

public final class TlsContextFactory {
    public SSLContext createPartnerContext(SslBundles bundles) {
        SslBundle bundle = bundles.getBundle("partner-mtls");
        return bundle.createSslContext();
    }
}
~~~

Các API chính:

| API | Vai trò |
| --- | --- |
| **SslBundles** | Registry các bundle được cấu hình trong ứng dụng |
| **SslBundles.getBundle(name)** | Lấy bundle theo tên |
| **SslBundle** | Đại diện cấu hình SSL đã tổng hợp |
| **SslBundle.getStores()** | Truy cập store material |
| **SslBundle.getManagers()** | Truy cập key/trust managers |
| **SslBundle.getOptions()** | Truy cập TLS options |
| **SslBundle.createSslContext()** | Tạo SSLContext phù hợp với bundle |

Không nên tự khởi tạo KeyStore, KeyManagerFactory và TrustManagerFactory ở nhiều nơi nếu bundle đã làm nhiệm vụ này. Dùng một nguồn cấu hình để giảm khác biệt giữa các client.

### Khi transport yêu cầu SSLContext hoặc TLS strategy riêng

Một số HTTP client/transport yêu cầu SSLContext, SSL socket factory hoặc TLS strategy riêng. Có thể dùng SSLContext từ bundle làm đầu vào nếu API transport hỗ trợ:

~~~text
Spring SSL bundle
      |
      v
  SSLContext
      |
      +--> JDK HttpClient sslContext(...)
      |
      +--> Apache HttpClient TLS strategy / socket factory
      |
      +--> Netty SslContext/SSL provider integration
~~~

Không phải transport nào cũng nhận trực tiếp javax.net.ssl.SSLContext; Netty có kiểu io.netty.handler.ssl.SslContext riêng. Cần dùng adapter tương thích với phiên bản, giữ hostname verification và trust validation ở transport.

## 12. Một bundle cho mỗi dependency hay một bundle dùng chung?

Không nên mặc định mọi dịch vụ dùng cùng truststore/client certificate.

| Kiểu tổ chức | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Một bundle chung cho toàn ứng dụng | Các dịch vụ cùng trust domain và cùng danh tính client | Có thể cấp client certificate quá rộng cho nhiều đối tác |
| Bundle riêng theo đối tác | Mỗi partner có CA hoặc client identity riêng | Nhiều bundle cần quản lý rotation |
| Bundle theo môi trường | Dev/test/prod có CA và certificate khác nhau | Cần tránh dùng nhầm trust material giữa môi trường |
| Bundle theo tenant | Chỉ khi mô hình danh tính và secret được thiết kế riêng cho tenant | Tăng độ phức tạp và nguy cơ cache/credential isolation |

Ví dụ:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        catalog-ca:
          truststore:
            location: file:/etc/app/tls/catalog-trust.p12
            password: ${CATALOG_TRUST_PASSWORD}
            type: PKCS12
        payment-mtls:
          key:
            alias: payment-client
            password: ${PAYMENT_KEY_PASSWORD}
          keystore:
            location: file:/etc/app/tls/payment-client.p12
            password: ${PAYMENT_STORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/app/tls/payment-trust.p12
            password: ${PAYMENT_TRUST_PASSWORD}
            type: PKCS12
~~~

Catalog client chỉ cần trust CA; Payment client dùng client identity riêng. Việc tách bundle giúp giới hạn phạm vi certificate được trình bày tới từng dịch vụ.

## 13. Proxy là cấu hình riêng với SSL bundle

SSL bundle mô tả TLS material. **HTTP proxy** là một hop mạng khác, cần cấu hình riêng trong HTTP transport.

~~~text
HTTP client
    |
    | TCP tới proxy
    v
HTTP proxy
    |
    | CONNECT partner.example.com:443
    v
TLS handshake với partner
    |
    v
HTTPS request
~~~

Với HTTPS qua HTTP proxy, client thường tạo tunnel bằng CONNECT rồi thực hiện TLS handshake tới origin bên trong tunnel. Proxy có thể chỉ chuyển tiếp byte TLS; trong trường hợp này client vẫn xác minh certificate của origin.

### Proxy TLS inspection

Một số proxy doanh nghiệp chấm dứt TLS của client và tạo certificate mới cho origin. Khi đó:

- Client thực tế nhìn thấy certificate do proxy ký.
- Truststore của client cần tin cậy CA inspection theo chính sách bảo mật doanh nghiệp.
- Hostname verification vẫn phải khớp hostname origin.
- Proxy có thể nhìn thấy nội dung HTTP sau khi giải mã; chỉ dùng nếu tổ chức cho phép.
- Cần hiểu rõ dữ liệu nhạy cảm, token và certificate client có thể bị xử lý tại proxy.

**Không thêm CA của proxy vào truststore chỉ để né lỗi** nếu chưa xác nhận proxy là thành phần được tổ chức quản lý và cho phép. Không dùng trust-all manager.

### Cấu hình proxy trong Reactor Netty

Proxy được cấu hình ở transport, ví dụ:

~~~java
import reactor.netty.transport.ProxyProvider;

HttpClient proxied = HttpClient.create()
        .proxy(spec -> spec
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.internal.example")
                .port(8080));
~~~

Đây là cấu hình proxy HTTP minh họa. Authentication, non-proxy hosts, timeout CONNECT và TLS inspection cần được cấu hình theo chính sách và API của transport/version đang dùng. Không đặt username/password proxy trong source code.

## 14. Kiểm tra hostname và certificate chain

TLS trust validation có nhiều bước:

1. Server trình bày leaf certificate và intermediate chain.
2. Client kiểm tra certificate có thời hạn hợp lệ không.
3. Client kiểm tra chữ ký chain dẫn tới trust anchor tin cậy.
4. Client kiểm tra hostname URL khớp SAN của leaf certificate.
5. Client kiểm tra algorithm/key usage và các ràng buộc TLS khác theo provider.

Các lỗi phổ biến:

| Lỗi | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| PKIX path building failed | Không có CA phù hợp, thiếu intermediate hoặc chain sai | Kiểm tra chain và truststore |
| unable to find valid certification path | JVM không xây được chain tới trust anchor | Thêm đúng CA được phê duyệt hoặc sửa chain server |
| No subject alternative DNS name matching | URL hostname không khớp SAN | Dùng hostname đúng hoặc cấp lại certificate |
| CertificateExpiredException | Leaf/intermediate/CA đã hết hạn | Rotation certificate và kiểm tra clock |
| bad_certificate / handshake alert | Client cert không được server chấp nhận | Kiểm tra mTLS identity, chain, EKU và trust phía server |
| handshake_failure | Protocol/cipher/key algorithm không tương thích hoặc policy server từ chối | Kiểm tra TLS negotiation và cấu hình |
| UnrecoverableKeyException | Password/alias/private key sai | Kiểm tra keystore và key password |

### SAN quan trọng hơn Common Name

Với certificate hiện đại, hostname verification dựa vào **Subject Alternative Name (SAN)**. Không dựa vào Common Name cũ hoặc sửa hostname verification để vượt lỗi. Nếu client gọi api.partner.example, certificate phải có DNS SAN tương ứng.

### Trust toàn bộ certificate là anti-pattern

Không sử dụng:

- TrustManager chấp nhận mọi certificate.
- NoopHostnameVerifier.
- Tắt endpoint identification algorithm.
- Tắt certificate validation trong production.

Những cấu hình đó khiến kết nối mã hóa nhưng không xác minh đúng danh tính server, mở đường cho man-in-the-middle.

## 15. Quản lý password và private key

Private key là bí mật có giá trị cao. Nên:

- Lấy password từ secret manager, secret mount hoặc cơ chế injection bảo mật của nền tảng.
- Hạn chế quyền đọc file certificate/private key ở mức process/service cần thiết.
- Không commit file .p12, .pfx, .key hoặc password vào Git.
- Không ghi password, private key hoặc nội dung keystore vào log.
- Dùng certificate riêng cho mỗi partner/environment nếu ranh giới tin cậy khác nhau.
- Có quy trình thu hồi khi key bị lộ hoặc certificate bị compromise.
- Tránh đưa private key vào container image bất biến nếu có thể mount secret lúc runtime.

Placeholder password trong ví dụ chỉ biểu thị secret cần được cấp từ môi trường; nó không tự tạo secret an toàn. Bảo vệ nguồn cấp biến môi trường và quyền truy cập process.

## 16. Rotation và reload SSL bundle

Certificate có thời hạn. Một quy trình rotation tốt cần chuẩn bị certificate mới trước khi certificate cũ hết hạn:

~~~text
T-30 ngày: Cấp certificate mới
      |
      v
T-14 ngày: Đưa CA/chain mới vào trust nếu cần overlap
      |
      v
T-7 ngày: Cập nhật client certificate/key trong secret store
      |
      v
Reload/rebuild SSLContext và tạo connection mới
      |
      v
Kiểm tra handshake, mTLS và telemetry
      |
      v
Sau khi ổn định: thu hồi/bỏ certificate cũ theo policy
~~~

Spring Boot có hỗ trợ cập nhật SSL bundle theo cơ chế reload ở những phiên bản phù hợp. Khi dùng file resource và bật khả năng reload được phiên bản hỗ trợ, ứng dụng có thể nhận cập nhật bundle và đăng ký handler để tạo lại thành phần TLS cần thiết. Cần kiểm tra tài liệu của **đúng Spring Boot release** về reload-on-update và SslBundles update handlers trước khi bật; không giả định mọi version đều có cùng API.

Ngay cả khi bundle được cập nhật:

- SSLContext mới chỉ ảnh hưởng những handshake/kết nối mới được tạo từ context mới.
- Connection TCP/TLS đang mở có thể tiếp tục dùng session cũ.
- Connection pool có thể giữ idle connections cũ; cần chiến lược drain/evict phù hợp.
- Client/transport có thể phải được rebuild hoặc nhận SSLContext mới qua update handler.
- Không đóng toàn bộ connection đang xử lý request nếu không có kế hoạch graceful shutdown.

### Không để hai thế hệ certificate gây gián đoạn

Nếu server thay CA ngay lập tức trước khi client trust CA mới, các client cũ sẽ fail handshake. Thường cần giai đoạn **overlap trust**: client tin CA cũ và mới, server triển khai certificate mới, xác minh toàn bộ client đã cập nhật, rồi mới loại CA cũ theo kế hoạch.

Với mTLS, partner cũng phải tin client certificate mới trước khi client bắt đầu trình bày nó. Phối hợp hai phía là yêu cầu vận hành, không thể giải quyết chỉ bằng thay file local.

## 17. Kiểm tra bundle và vật liệu TLS trước khi chạy ứng dụng

### Xem nội dung keystore bằng keytool

~~~bash
keytool -list -v -keystore partner-client.p12 -storetype PKCS12
~~~

Lệnh này giúp kiểm tra alias, entry type, certificate chain và thời hạn. Không truyền password trực tiếp trên command line trong môi trường dễ bị ghi lại; để công cụ hỏi tương tác hoặc dùng secret handling được phê duyệt.

### Kiểm tra server certificate và hostname bằng OpenSSL

~~~bash
openssl s_client \
  -connect partner.example.com:443 \
  -servername partner.example.com \
  -showcerts \
  -verify_return_error
~~~

Lệnh này cho phép xem chain mà server trình bày và kết quả xác minh theo trust store của OpenSSL. Trust store OpenSSL **không nhất thiết giống truststore JVM**; kết quả thành công ở đây chưa chứng minh ứng dụng Java sẽ tin cùng chain.

### Kiểm tra HTTPS qua proxy

~~~bash
openssl s_client \
  -proxy proxy.internal.example:8080 \
  -connect partner.example.com:443 \
  -servername partner.example.com \
  -showcerts
~~~

Đây là bước chẩn đoán route proxy CONNECT. Nó không thay thế test với HTTP client thực tế, đặc biệt khi proxy có authentication hoặc TLS inspection.

## 18. Kiểm thử Spring Boot SSL bundle

Nên có cả kiểm tra cấu hình và integration test:

| Test | Cách làm | Điều cần xác nhận |
| --- | --- | --- |
| Bundle tồn tại | Inject SslBundles, gọi getBundle("partner-mtls") | Tên bundle và config được nạp |
| JKS/PKCS12 mở được | Load context qua bundle | Password, type và alias đúng |
| PEM đọc được | Load context qua bundle | Certificate/private key tương thích |
| Server CA hợp lệ | Gọi test HTTPS server dùng CA tin cậy | Handshake thành công |
| Server CA lạ | Gọi server có CA không tin cậy | Handshake thất bại |
| Hostname sai | Gọi hostname không khớp SAN | Hostname verification thất bại |
| mTLS thiếu client cert | Server bắt buộc client auth | Handshake bị từ chối |
| mTLS đúng cert | Client dùng bundle đúng | Server nhận đúng client identity |
| Certificate hết hạn | Dùng cert test đã hết hạn | Handshake thất bại rõ ràng |
| Proxy CONNECT | Dùng proxy test | Tunnel và TLS tới origin đúng |
| TLS inspection | CA proxy test được tin cậy | Client xác minh chain proxy theo policy |
| Rotation | Thay vật liệu, cập nhật bundle | Kết nối mới dùng certificate mới |
| Pool reuse | Gọi nhiều lần cùng origin | Không tạo handshake không cần thiết |

### Unit test lấy bundle

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SslBundleConfigurationTest {

    @Autowired
    SslBundles sslBundles;

    @Test
    void partnerBundleIsAvailable() {
        assertThat(sslBundles.getBundle("partner-mtls")).isNotNull();
        assertThat(sslBundles.getBundle("partner-mtls")
                .createSslContext()).isNotNull();
    }
}
~~~

Test trên xác minh bundle được đăng ký và tạo được SSLContext; nó **không chứng minh** hostname verification, server trust, mTLS hoặc proxy hoạt động đúng. Những điều đó cần integration test với test certificates và server có cấu hình TLS tương ứng.

## 19. Chẩn đoán theo triệu chứng

| Triệu chứng | Câu hỏi cần kiểm tra | Bước xử lý |
| --- | --- | --- |
| Bundle không tìm thấy | Tên bundle có khớp YAML và profile đang chạy không? | Kiểm tra config import/profile/typo |
| Không đọc được file | File path, mount, quyền đọc? | Kiểm tra container mount và permission |
| Keystore password sai | Store password hay private key password sai? | Kiểm tra từng password và alias |
| Certificate chain không đầy đủ | Intermediate CA đã được gửi/chọn chưa? | Kiểm tra chain trong keystore/server |
| Server certificate không tin cậy | Truststore có đúng CA root/intermediate? | Bổ sung CA được phê duyệt hoặc sửa chain |
| Hostname mismatch | URL host có nằm trong SAN? | Sửa URL hoặc cấp certificate đúng |
| mTLS bị từ chối | Client certificate, EKU, chain và server trust có đúng? | Phối hợp với partner kiểm tra danh tính |
| Handshake chỉ lỗi ở production | CA/proxy/TLS policy/runtime có khác dev? | So sánh chain, proxy, JDK và TLS options |
| RestClient hoạt động nhưng WebClient lỗi | Hai transport có dùng cùng SSLContext không? | Kiểm tra request factory/connector |
| JDK client khác Apache client | Provider, protocol/cipher, truststore mặc định khác? | So sánh TLS config và telemetry |
| Sau rotation vẫn dùng certificate cũ | Connection pool còn socket/session cũ? | Rebuild context/pool và drain connection |
| Proxy báo 407 | Proxy authentication thiếu/sai | Cấu hình proxy credentials riêng, không sửa truststore |
| Proxy CONNECT timeout | Proxy host/port/ACL hoặc timeout | Kiểm tra route và proxy logs |

Không dùng log TLS debug toàn phần trong production nếu chưa đánh giá dữ liệu nhạy cảm và chi phí. Nếu phải bật tạm, giới hạn thời gian, quyền truy cập và nơi lưu log; tắt sau khi chẩn đoán.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhầm keystore với truststore | Client không trình bày được cert hoặc không tin server | Xác định vai trò từng store |
| Dùng một client certificate cho mọi partner | Mở rộng phạm vi danh tính không cần thiết | Bundle riêng theo trust domain |
| Commit password/private key | Lộ credential | Secret manager/mount bảo mật |
| Dùng trust-all | Kết nối mã hóa nhưng không xác minh server | Trust đúng CA và giữ hostname verification |
| Tắt hostname verification khi SAN mismatch | Mở nguy cơ MITM | Sửa endpoint/certificate |
| Cho rằng SSL bundle tự cấu hình proxy | Request vẫn đi sai route hoặc không CONNECT được | Cấu hình proxy ở transport |
| Dùng classpath cho private key production | Bí mật nằm trong artifact/image | Mount secret runtime |
| Gắn bundle vào một client nhưng quên client khác | Cấu hình TLS không nhất quán | Wiring rõ theo từng bean |
| Thay certificate nhưng giữ pool cũ mãi | Connection cũ tiếp tục dùng TLS session/cert cũ | Rotation có overlap và drain |
| Bật protocol/cipher tùy tiện | Handshake fail hoặc giảm bảo mật | Theo policy và tương thích endpoint |
| Cho rằng OpenSSL thành công nghĩa JVM thành công | Trust store/provider khác nhau | Test với đúng JVM và transport |
| Tự tạo SSLContext ở nhiều nơi | Cấu hình phân tán, khó rotation | Dùng named SSL bundles |

## 21. Checklist production

- [ ] Mỗi SSL bundle có tên và mục đích rõ ràng theo dependency/trust domain.
- [ ] Phân biệt rõ keystore (client identity) và truststore (server trust).
- [ ] File certificate/private key được mount từ nguồn bảo mật, không commit vào repository.
- [ ] Password lấy từ secret injection; không có giá trị thật trong YAML.
- [ ] Certificate chain đầy đủ, đúng thời hạn, SAN khớp hostname và key usage phù hợp.
- [ ] TLS protocol/cipher theo policy tổ chức và khả năng của endpoint.
- [ ] Hostname verification và trust validation luôn bật.
- [ ] Bundle được gắn vào đúng RestClient/WebClient/JDK/transport bean.
- [ ] Proxy được cấu hình riêng và chỉ tin CA inspection đã được phê duyệt.
- [ ] Connection pool có lifecycle, timeout và chiến lược drain rõ ràng.
- [ ] Có kế hoạch rotation, overlap trust và cập nhật SSLContext/pool.
- [ ] Có test CA đúng/sai, hostname mismatch, expired cert, mTLS và proxy CONNECT.
- [ ] Log không chứa password, private key, token hoặc certificate material nhạy cảm.
- [ ] Có cảnh báo certificate sắp hết hạn và theo dõi handshake failures.

## 22. Câu hỏi tự kiểm tra

1. SSL bundle của Spring Boot gom những thành phần nào?
2. Truststore và keystore có vai trò gì khác nhau?
3. Với HTTPS một chiều dùng CA công khai mặc định, client có nhất thiết cần client keystore không?
4. Với mTLS, client certificate và private key nằm ở đâu?
5. Tại sao certificate hợp lệ về chain vẫn có thể bị từ chối vì hostname?
6. Khi nào nên chọn JKS/PKCS12, khi nào chọn PEM?
7. SslBundles.getBundle(name) và SslBundle.createSslContext() dùng để làm gì?
8. RestClientSsl.fromBundle(...) và WebClientSsl.fromBundle(...) giúp wiring điều gì?
9. SSL bundle có tự cấu hình HTTP proxy không?
10. Nếu proxy TLS inspection được dùng, client cần tin cậy CA nào theo policy?
11. Vì sao không dùng trust-all hoặc NoopHostnameVerifier để xử lý lỗi PKIX?
12. Khi thay certificate, vì sao connection pool có thể vẫn dùng connection TLS cũ?
13. Vì sao một test chỉ kiểm tra createSslContext() chưa đủ chứng minh mTLS?
14. Khi server certificate thiếu intermediate CA, nên sửa ở đâu?
15. Điều gì cần phối hợp giữa client và partner khi xoay vòng client certificate?

**Đáp án gợi ý:** (1) Key/trust material, TLS options và SSLContext. (2) Truststore xác minh server; keystore trình bày danh tính client. (3) Không. (4) Trong keystore của client. (5) SAN có thể không khớp hostname URL. (6) Theo định dạng và quy trình cấp phát vật liệu hiện có. (7) Lấy bundle theo tên và tạo SSLContext. (8) Áp dụng bundle vào builder client tương ứng. (9) Không, proxy là cấu hình transport riêng. (10) CA inspection được tổ chức phê duyệt, trong khi vẫn xác minh hostname. (11) Làm mất xác minh danh tính server và mở nguy cơ MITM. (12) Connection đã mở không thực hiện handshake mới. (13) Chưa kiểm tra server/client trust, hostname và certificate exchange thực tế. (14) Cấp đúng chain từ server hoặc sửa chain triển khai; không tùy tiện tin leaf. (15) Server phải tin client certificate mới trước khi client chuyển sang trình bày nó; cần giai đoạn overlap.

## Tài liệu tham khảo

- [Spring Boot Reference — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, JKS/PEM, SSL bundle registry và wiring vào HTTP clients.
- [Spring Boot API — SslBundles](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ssl/SslBundles.html): truy xuất SSL bundle theo tên.
- [Spring Boot API — SslBundle](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ssl/SslBundle.html): store, manager, options và tạo SSLContext.
- [Spring Boot API — RestClientSsl](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html): áp dụng SSL bundle cho RestClient.
- [Spring Boot API — WebClientSsl](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/autoconfigure/web/reactive/function/client/WebClientSsl.html): áp dụng SSL bundle cho WebClient.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, certificate và xác thực TLS.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): xác minh danh tính service và hostname.
- [Java KeyStore Tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html): kiểm tra và quản lý keystore/certificate.

**Ghi nhớ:** SSL bundle giúp quản lý tập trung **vật liệu và tùy chọn TLS có tên**, nhưng ứng dụng vẫn phải gắn bundle vào đúng HTTP transport, cấu hình proxy riêng, giữ hostname verification và bảo vệ private key. Một cấu hình chỉ được coi là hoàn chỉnh khi test thành công cả trust chain, hostname, client certificate (nếu mTLS), proxy route và quy trình rotation.
