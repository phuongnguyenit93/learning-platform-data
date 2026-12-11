# Tránh tắt kiểm tra chứng thư hoặc hostname để sửa lỗi kết nối

Một ứng dụng Java gọi `https://payment.example.com/v1/charges` và nhận `SSLHandshakeException: PKIX path building failed`. Một thay đổi “nhanh” thường được gợi ý là **tin mọi chứng chỉ** hoặc **bỏ kiểm tra hostname** để HTTP request đi qua. Cách này có thể làm lỗi biến mất, nhưng đồng thời làm mất một phần quan trọng của HTTPS: **xác thực danh tính server**. Khi ấy kết nối vẫn có thể được mã hóa tới một máy chủ không đúng đích, và bearer token, cookie hoặc dữ liệu thanh toán có thể được chuyển cho bên không được phép.

Bài thuộc chương **Bảo mật đầu ra** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client tin cậy trên **Java 21**, **Spring Framework 6.1/Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient** và các HTTP transport có proxy, TLS, timeout, retry và connection pool. Trọng tâm: **sửa đúng chứng chỉ, truststore, hostname, SNI, proxy hoặc mTLS khi kết nối lỗi; không tắt certificate/hostname verification**.

**Quy tắc:** Một kết nối HTTPS chỉ an toàn nếu client xác minh **chuỗi tin cậy của chứng chỉ** và **chứng chỉ đó đại diện đúng hostname đích** theo chính sách TLS thích hợp. Hai phép kiểm tra **khác nhau và đều cần thiết**. Việc nhận được HTTP 200 sau khi bỏ kiểm tra không chứng minh kết nối đã an toàn.

## 1. Vấn đề thực tế: lỗi biến mất, nhưng bảo mật cũng biến mất

Xét một HTTP client cần gọi Payment API:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant N as Network / proxy
    participant P as Payment API thật
    O->>N: HTTPS payment.example.com:443
    N-->>O: TLS certificate
    Note over O: Kiểm tra trust chain, hostname, thời hạn, policy
    alt Chứng chỉ và định danh hợp lệ
        O->>P: POST /v1/charges qua TLS đã xác thực
        P-->>O: HTTP response
    else Xác thực thất bại
        O--xN: Dừng handshake, báo lỗi TLS
    end
```

Khi ai đó cấu hình một trust manager “chấp nhận tất cả”, đường đi trở thành:

```text
Peer gửi bất kỳ chứng chỉ nào
       ↓
Client bỏ qua xác minh chứng chỉ
       ↓
TLS có thể mã hóa tới một peer không được tin cậy
       ↓
Client vẫn gửi Authorization và payload
       ↓
Không còn bằng chứng mật mã học rằng peer là Payment thật
```

Với hostname verification bị tắt, kể cả một chứng chỉ được CA tin cậy ký nhưng thuộc **một tên khác** vẫn có thể được chấp nhận sai. Đó không chỉ là nguy cơ lỗi mạng: nó phá ranh giới danh tính giữa các dịch vụ.

**Hai biện pháp nguy hiểm khác nhau:**

- **Trust-all certificate:** bỏ qua kiểm chứng ai đã cấp chứng chỉ, certificate chain, chính sách tin cậy.
- **Disable hostname verification:** bỏ qua câu hỏi “chứng chỉ này có hợp lệ cho host trong URL không?” ngay cả khi chain có thể được tin.

Một ứng dụng có thể vô tình thực hiện một trong hai hoặc cả hai. Muốn sửa an toàn phải xác minh **cả hai đã bật** ở chính HTTP transport thực tế.

## 2. TLS xác minh những gì khi client gọi HTTPS?

TLS được dùng để thương lượng kênh bảo mật, bảo vệ dữ liệu và xác thực peer. Đối với HTTPS thông thường, server trình chứng chỉ X.509 và client thực hiện nhiều bước.

```mermaid
flowchart TD
    A["HTTPS URL / origin hostname"] --> B["DNS + TCP / tunnel"]
    B --> C["TLS handshake"]
    C --> D["Nhận server certificate chain"]
    D --> E{"Chain nối tới trust anchor được phép?"}
    E -->|"Không"| F["Từ chối TLS: trust validation failure"]
    E -->|"Có"| G{"Validity, usage, algorithm, policy phù hợp?"}
    G -->|"Không"| H["Từ chối TLS: certificate/policy failure"]
    G -->|"Có"| I{"SAN khớp hostname URL?"}
    I -->|"Không"| J["Từ chối TLS: hostname identity failure"]
    I -->|"Có"| K["TLS session được xác thực"]
    K --> L["Gửi HTTP request, nhận response"]
```

Sơ đồ lược giản thứ tự logic: việc xác minh phụ thuộc TLS implementation và handshake. Để kết nối HTTPS tin cậy, hệ thống thường cần:

1. **Trust chain:** đường chứng chỉ đi từ leaf certificate qua intermediate CA đến trust anchor được phép.
2. **Validity:** `Not Before`/`Not After` hợp lệ tại thời điểm xác minh; có chính sách certificate status/revocation phù hợp.
3. **Certificate purpose:** key usage, extended key usage, signature algorithm và ràng buộc CA theo policy.
4. **Hostname identity:** subjectAltName (SAN) phù hợp với hostname/IP của URL.
5. **TLS policy:** giao thức, cipher, signature algorithm, mTLS khi được yêu cầu.
6. **Bảo vệ HTTP qua TLS:** dữ liệu chỉ được gửi sau khi peer được chấp nhận theo contract.

**Một chuỗi chứng chỉ hợp lệ không đồng nghĩa hostname hợp lệ.** Một CA đáng tin có thể cấp chứng chỉ hợp lệ cho `billing.example.net`, nhưng chứng chỉ đó không được dùng để xác thực `payment.example.com`.

## 3. Chuỗi chứng chỉ và truststore: ai được tin?

Giả sử server gửi:

```text
Leaf:
  Subject Alternative Name: DNS:payment.example.com
  Issuer: Enterprise Intermediate CA

Intermediate:
  Issuer: Enterprise Root CA

Root trust anchor:
  Enterprise Root CA trong truststore của client
```

Client phải xây được một đường tin cậy từ leaf tới root được phép. Một số nguyên nhân làm thất bại:

| Dấu hiệu | Khả năng nguyên nhân | Sửa đúng |
|---|---|---|
| `PKIX path building failed` | Thiếu CA hoặc thiếu intermediate thích hợp; trust path không xây được | Kiểm tra chain thực, bổ sung đúng CA/chứng chỉ theo policy |
| `unable to find valid certification path` | Peer chưa được tin trong truststore đang dùng | Xác minh JVM/truststore active và nguồn CA |
| `CertificateExpiredException` | Leaf hoặc certificate liên quan hết hạn | Rotate/cấp lại certificate, kiểm tra thời gian |
| `CertificateNotYetValidException` | Certificate chưa có hiệu lực | Kiểm tra đồng hồ và quy trình phát hành |
| `certificate_unknown` | Peer từ chối certificate hoặc policy | Xem log peer và đúng hop TLS |
| `bad_certificate` | Chứng chỉ không hợp lệ theo phía kiểm tra | Xem mTLS/chain/usage trên đúng peer |
| Chỉ một môi trường bị lỗi | Truststore/JDK/CA/proxy route khác nhau | So sánh cấu hình triển khai thực tế |
| Sau đợt rotate CA | CA mới chưa được phân phối hoặc chain sai | Quản lý rotation và trust anchors có kiểm soát |

**Không xử lý PKIX bằng cách bỏ kiểm tra chứng chỉ.** Nếu CA đúng và được tổ chức chấp thuận, cấu hình **đúng truststore**, không mở trust cho mọi CA hoặc mọi certificate.

### 3.1. Root CA và intermediate CA

Trust anchor thường là root hoặc một CA được policy cho phép. Server thường cần gửi leaf và các intermediate thích hợp để client xây chain; không phải lúc nào server cũng gửi root. Nếu chain không đầy đủ, một số client có cache/đường xây chain khác nhau nên kết quả `curl`/browser/JVM có thể khác.

Nếu chỉ copy leaf certificate vào truststore để “fix”:

- Có thể tạo ngoại lệ tin cậy trực tiếp khó quản lý.
- Rotation leaf cert có thể làm kết nối hỏng lần nữa.
- Việc pin leaf hoặc trust leaf có phạm vi rất khác tin CA.
- Không giải quyết sai SAN/hostname.
- Có thể mất khả năng quản trị trust theo certificate issuance policy.

Chỉ chọn leaf trust/pinning nếu có thiết kế bảo mật rõ ràng, quy trình rotation và kiểm thử đầy đủ; thông thường ưu tiên trust chain qua CA được kiểm soát.

### 3.2. Truststore JVM không nhất thiết giống hệ điều hành

Java có cơ chế truststore của JSSE; ứng dụng có thể dùng JVM defaults, system properties hoặc `SSLContext` riêng. Trong khi đó, trình duyệt hoặc `curl` có thể dùng CA bundle và proxy routing khác.

Một báo cáo “curl thành công, Java thất bại” **chưa chứng minh JVM lỗi**. Cần xác định:

- Hostname/SNI có giống nhau?
- Có dùng cùng proxy và TLS inspection không?
- Có cùng certificate chain không?
- Trust roots/CA được load thực sự là gì?
- Client có vô tình dùng `--insecure` hoặc tắt verification không?
- Thời gian/hostname trong TLS session có giống nhau?

## 4. Hostname verification: chứng chỉ thuộc về tên nào?

Đối với HTTPS, client phải kiểm tra chứng chỉ server hợp lệ cho **hostname đích**. Danh tính thường được khai báo trong extension **Subject Alternative Name (SAN)**.

Ví dụ:

```text
URL:
    https://payment.example.com/v1/charges

Certificate SAN:
    DNS:payment.example.com
    DNS:payment.internal.example

Kết quả:
    payment.example.com → có tên khớp (còn cần trust chain hợp lệ)
```

Ví dụ không hợp lệ:

```text
URL:
    https://payment.example.com/v1/charges

Certificate SAN:
    DNS:inventory.example.com
    DNS:pricing.example.com

Kết quả:
    payment.example.com → không khớp hostname
```

Dù trust chain được CA đáng tin xác nhận, certificate ở ví dụ thứ hai **không đại diện cho hostname Payment**.

### 4.1. Đổi DNS nhưng không đổi certificate

Một tình huống thường gặp:

```text
Cấu hình cũ:
    https://billing.internal.example

Cấu hình mới:
    https://payment.example.com

Certificate trên server:
    SAN: billing.internal.example

Kết nối TLS tới payment.example.com:
    hostname mismatch
```

Hướng giải quyết là cập nhật certificate/SAN hoặc dùng một hostname hợp lệ theo hợp đồng, không tắt hostname verification.

### 4.2. Gọi bằng IP thay vì DNS

Nếu URL là `https://10.20.30.40/` nhưng certificate chỉ có `DNS:payment.example.com`, phép kiểm tra identity có thể thất bại. Trên HTTPS, identity của IP literal thông thường cần **IP address SAN** phù hợp; DNS SAN không nên bị dùng tùy tiện thay cho IP SAN.

Giải pháp: sử dụng hostname được cấp chứng chỉ; cấu hình DNS/service discovery theo chính sách mạng. Không sửa bằng cách ép client bỏ qua xác thực chỉ vì tạm thời thử một IP.

### 4.3. Wildcard certificate không khớp mọi tên

Ví dụ `DNS:*.example.com` thường có thể phù hợp `inventory.example.com` nhưng không được suy rằng nó khớp `api.payment.example.com` nhiều cấp. Có những ràng buộc về wildcard và tên DNS; phải kiểm tra theo quy tắc xác minh TLS/HTTPS của client và quy định cấp chứng chỉ.

**Không tự viết hàm `hostname.endsWith("example.com")` để thay hostname verifier.** Nó có thể chấp nhận tên ngoài ý muốn như `evil-example.com` và bỏ qua các quy tắc chuẩn về SAN, wildcard và internationalized names.

### 4.4. SNI và hostname verification là hai thứ khác nhau

**SNI (Server Name Indication)** cho server biết tên đích mà client đang truy cập để chọn virtual host/certificate thích hợp. **Hostname verification** kiểm tra certificate nhận được có thực sự phù hợp hostname yêu cầu hay không.

SNI đúng nhưng cert sai → phải từ chối.

SNI sai dẫn tới cert của virtual host khác → phải sửa SNI/URL/route/cert, không bỏ kiểm tra hostname.

Một reverse proxy hoặc load balancer có nhiều virtual hosts là nơi cần kiểm tra cả hai thông tin này khi gặp hostname mismatch.

## 5. Không “chữa” lỗi TLS bằng workaround thiếu an toàn

Các đoạn cấu hình nguy hiểm thường xuất hiện dưới những tên trông có vẻ tiện lợi:

| Anti-pattern | Điều bị vô hiệu | Nguy cơ |
|---|---|---|
| `TrustAllTrustManager`, `acceptAllCertificates` | Kiểm chứng certificate chain | Peer bất kỳ có thể được chấp nhận |
| `InsecureTrustManagerFactory` | Trust verification | Kết nối có thể bị giả mạo |
| Hostname verifier trả về `true` mọi lúc | Xác thực danh tính hostname | Certificate của host khác được chấp nhận |
| Bỏ endpoint identification của HTTPS | Hostname verification | Không xác định đúng origin |
| Property JDK nhằm disable hostname verification | Hostname identity check | Ảnh hưởng rộng, có thể vượt phạm vi test |
| `curl -k`/`--insecure` như tiêu chuẩn kiểm thử | Một phần xác minh TLS | Kết quả không chứng minh certificate hợp lệ |
| Dùng HTTP thay HTTPS | Bảo mật kênh truyền | Token/payload có thể bị đọc/sửa |
| Tự viết X509TrustManager chỉ trả no-op | Chain validation | Lỗi security nghiêm trọng |
| Cài CA không xác minh nguồn từ một email/chat | Trust anchor policy | Có thể tin nhầm kẻ tấn công |
| Bật insecure client chỉ khi gặp exception | Giảm bảo mật chính xác khi có dấu hiệu bất thường | Tạo downgrade path có thể bị lợi dụng |

**Một bài kiểm thử TLS phải thất bại khi certificate không đáng tin hoặc hostname sai.** Nếu cả hai negative test đều “thành công”, chính sách TLS đang không bảo vệ ứng dụng.

### 5.1. “Chỉ để phát triển” có thật sự an toàn?

Ngay cả trong môi trường dev, một insecure mode có thể gây nguy hiểm:

- Cấu hình dev được copy vào production bằng environment variable/feature flag.
- CI test không kiểm chứng hostname/trust, khiến regression âm thầm đi qua.
- Developer gửi token thật tới server test qua mạng không đáng tin.
- Thư viện tạo trust-all `SSLContext` dùng chung cho nhiều HTTP clients.
- Các log đánh dấu TLS success nhưng identity đã bị bỏ kiểm tra.

Nếu dùng certificate tự ký cho local development, **giải pháp tốt hơn** là tạo một **test CA**, cấp certificate có SAN chính xác, chỉ tin CA test trong truststore test và giữ verification bật. Không đưa test CA/private key vào production.

## 6. Bước đầu tiên: phân loại lỗi theo đúng pha

Trước khi sửa, xác định request đang thất bại ở giai đoạn nào:

```mermaid
flowchart TD
    A["Outbound HTTPS thất bại"] --> B{"Có HTTP status từ API/gateway?"}
    B -->|"Có"| C["Lỗi HTTP hoặc response/contract"]
    C --> D["401/403/429/503/504 và body/schema"]
    B -->|"Không"| E{"Nguyên nhân gần nhất?"}
    E -->|"UnknownHostException"| F["DNS / proxy route"]
    E -->|"ConnectException"| G["TCP connect / firewall"]
    E -->|"Proxy 407 / CONNECT denied"| H["Proxy auth / policy"]
    E -->|"SSLHandshake / PKIX / SAN"| I["TLS trust / identity / mTLS"]
    E -->|"HttpTimeoutException"| J["Local timeout đúng pha"]
    E -->|"IOException / reset"| K["Transport / peer reset"]
```

Các lỗi dễ lẫn:

| Dấu hiệu | Phân loại | Không nên làm |
|---|---|---|
| `UnknownHostException` | DNS/route (proxy hoặc origin) | Thay truststore |
| `ConnectException` | TCP connect/network | Tắt hostname verification |
| `407 Proxy Authentication Required` | Proxy credentials/policy | Dùng origin bearer token |
| `PKIX path building failed` | TLS trust-chain validation | Trust-all |
| Hostname mismatch / SAN sai | TLS identity | Hostname verifier luôn true |
| `certificate_required` | Có thể thiếu client cert trong mTLS | Tắt server verification |
| `HttpConnectTimeoutException` | Local connect timeout | Gán HTTP 504 giả |
| `HttpTimeoutException` | Local request timeout | Tăng timeout để chữa cert sai |
| HTTP `503` sau TLS | HTTP service/gateway response | Sửa certificate khi chain đã thành công |
| HTTP `200` nhưng JSON sai | Decode/contract | Retry TLS handshake |

**Lỗi TLS handshake thường xảy ra trước HTTP response từ origin.** Không ghi `http.response.status_code=500` hoặc `504` nếu không có response status thực tế.

Một proxy CONNECT `407` có thể nằm trong exception của transport chứ không xuất hiện dưới dạng origin response. Cần phân biệt status của proxy và status của API.

## 7. Quy trình chẩn đoán an toàn khi gặp PKIX

Khi ứng dụng báo:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed

Caused by:
    SunCertPathBuilderException:
    unable to find valid certification path to requested target
```

Thay vì vô hiệu xác minh, thực hiện tuần tự:

1. **Xác định URL đích:** hostname, port, scheme, environment, endpoint TLS thực sự.
2. **Xác định mạng:** đi trực tiếp, HTTP forward proxy CONNECT hay HTTPS proxy; có TLS inspection không?
3. **Lấy chứng chỉ đúng hop:** peer certificate mà **chính JVM** nhận được có issuer/SAN/validity ra sao?
4. **Kiểm tra chain:** leaf và intermediate có đầy đủ? Có trust anchor được tổ chức cho phép không?
5. **Kiểm tra truststore thực:** JDK home/runtime, JVM options, SSLContext riêng, Spring SSL bundle và credentials.
6. **Kiểm tra hostname:** URL DNS name nằm trong SAN? SNI có khiến server chọn đúng cert?
7. **Kiểm tra thời gian:** Not Before/Not After, đồng bộ NTP, time skew.
8. **Sửa đúng:** server trả đủ intermediate, rotate cert hoặc bổ sung CA được phê duyệt vào truststore phạm vi hẹp.
9. **Chạy lại negative/positive tests:** cert hợp lệ phải qua, cert không tin và SAN sai phải thất bại.
10. **Giám sát:** TLS handshake success/error, cert expiry và version thay đổi sau deploy.

**Quan sát route/hop là bắt buộc.** Nếu corporate proxy đang TLS-inspect, Java có thể thấy chứng chỉ do CA nội bộ cấp thay vì CA công khai của origin. Điều đó cần được xác minh với bộ phận bảo mật, không tự tin một certificate bất kỳ chỉ vì nó xuất hiện trong mạng công ty.

### 7.1. Khi server thiếu intermediate certificate

Một cấu hình server thường cần gửi leaf cùng intermediate chain thích hợp. Một số runtime có thể tình cờ xây được chain nhờ cache; JVM khác có thể thất bại.

Thứ tự sửa ưu tiên:

1. Kiểm tra cấu hình certificate chain phía server/proxy.
2. Sửa server/proxy để cung cấp chain đúng.
3. Xác minh client đã tin root CA phù hợp.
4. Tránh nhập ngẫu nhiên mọi intermediate/leaf vào mọi JVM để che lỗi triển khai server.

Đây là cách sửa có hiệu lực trên toàn bộ client mà không giảm bảo mật.

### 7.2. Chẩn đoán bằng keytool và OpenSSL

Có thể xem metadata của một truststore test/được phê duyệt:

```bash
keytool -list -v -keystore /secure/tls/inventory-truststore.p12 -storetype PKCS12
```

Lệnh sẽ yêu cầu thông tin cần thiết theo cấu hình; tránh đưa password trực tiếp trên command line bị shell history/process listing ghi lại.

Quan sát certificate chain qua một kết nối trực tiếp:

```bash
openssl s_client \
  -connect inventory.example.com:443 \
  -servername inventory.example.com \
  -showcerts \
  -verify_hostname inventory.example.com \
  -verify_return_error
```

**Quan trọng:** lệnh OpenSSL này chỉ chẩn đoán một route và trust configuration nhất định; nó **không nhất thiết cùng CA bundle hoặc cùng proxy route như JVM**. Nếu ứng dụng qua proxy/TLS inspection, một lệnh mở TCP trực tiếp có thể thấy peer hoàn toàn khác. Không lấy “OpenSSL OK” làm bằng chứng chắc chắn mọi Java clients đã OK.

### 7.3. Debug JSSE cần bảo vệ log

Java có diagnostic cho TLS như `javax.net.debug=ssl,handshake`. Chỉ bật có kiểm soát trong môi trường được phép, vì logs có thể rất lớn và chứa metadata handshake, hostname/certificate/route nhạy cảm.

Không bật debug rộng toàn production vô hạn. Ghi các thuộc tính cần thiết và redaction; **không xuất private keys, bearer tokens, proxy passwords hoặc dữ liệu thanh toán**.

## 8. Java 21 JDK HttpClient: tạo truststore rõ ràng và giữ xác minh hostname

Một triển khai đúng là cấu hình `SSLContext` sử dụng **trust anchors được cho phép**, rồi để `HttpClient` thực hiện HTTPS identity verification theo hành vi bảo mật của JDK.

### 8.1. Ví dụ SSLContext từ truststore PKCS12

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class OutboundTlsContext {
    private OutboundTlsContext() {}

    public static SSLContext fromTruststore(
            Path truststorePath,
            char[] truststorePassword) throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream input = Files.newInputStream(truststorePath)) {
            truststore.load(input, truststorePassword);
        }

        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(truststore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(),
                new SecureRandom());

        return context;
    }
}
```

Trong ví dụ:

- `truststorePath` là file được quản lý theo quyền truy cập an toàn, không lấy từ user input không tin cậy.
- `truststorePassword` được cấp từ secret manager; quản lý vòng đời mảng char và xóa khi không còn cần theo chính sách ứng dụng.
- `TrustManagerFactory` dùng trust material thực, **không tạo trust manager “bỏ qua mọi certificate”**.
- Việc truyền truststore riêng thường thay thế tập trust roots mặc định của SSLContext đó; nếu cần tin cả public CA và private CA, phải thiết kế/kiểm soát tập trust roots được hợp nhất, **không tự tin toàn bộ certificate từ nguồn bất kỳ**.
- `SSLContext("TLS")` dùng policy mặc định của provider/runtime; kiểm tra phiên bản TLS và cipher policy thực tế theo yêu cầu tổ chức.

### 8.2. Gắn SSLContext vào HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLContext;

SSLContext secureContext = OutboundTlsContext.fromTruststore(
        truststorePath, truststorePassword);

HttpClient client = HttpClient.newBuilder()
        .sslContext(secureContext)
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Đoạn code đặt trust policy rõ ràng và **không tắt hostname verification**. Với JDK HttpClient, giữ hành vi xác minh HTTPS của implementation; không thêm system property/SSLParameters nhằm bỏ qua identity check.

Nếu nhận `SSLHandshakeException` sau khi cấu hình, không tự fallback sang một `HttpClient` insecure. Ghi lỗi có phân loại, kiểm tra certificate/hostname/hop và sửa nguồn gốc.

### 8.3. Không dùng system property JDK để tắt hostname verification

Java 21 có system property nội bộ liên quan vô hiệu hostname verification cho mục đích kiểm thử. **Không bật property này trong ứng dụng production** hoặc dùng nó như giải pháp cho SAN sai. Vì là cơ chế mang tính JVM/system-level, sai phạm có thể vượt xa một adapter cụ thể, và tên property nội bộ không phải hợp đồng API ứng dụng.

**Không lấy việc một JDK-specific test flag tồn tại làm lý do hợp lệ để tắt xác thực hostname ở môi trường thật.**

## 9. Spring Boot 3.3: dùng SSL bundle với RestClient

Spring Boot 3.3 hỗ trợ **SSL bundles** để khai báo trust material một cách cấu hình, thay vì viết một trust manager tùy tiện. `RestClientSsl` có thể áp dụng bundle vào `RestClient.Builder`.

### 9.1. Cấu hình SSL bundle

Ví dụ `application.yml`:

```yaml
spring:
  ssl:
    bundle:
      jks:
        inventory:
          truststore:
            location: file:/etc/myapp/tls/inventory-truststore.p12
            type: PKCS12
            password: ${INVENTORY_TRUSTSTORE_PASSWORD}
```

Đây là ví dụ cho truststore PKCS12 đã được tổ chức tạo, kiểm soát và phân phối. Password được lấy từ môi trường/secret manager; không commit giá trị thật.

**Cấu hình truststore không tự tạo certificate đúng.** Bạn phải đảm bảo truststore chỉ chứa CA/anchors được cho phép và upstream cung cấp chain/hostname hợp lệ. Một cấu hình sai vẫn cần được sửa tại truststore hoặc server, không bỏ kiểm tra hostname.

### 9.2. Áp dụng SSL bundle trong RestClient

```java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryRestClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://inventory.example.com")
                .apply(ssl.fromBundle("inventory"))
                .build();
    }
}
```

**Chi tiết Spring Boot 3.3 quan trọng:** áp dụng `RestClientSsl.fromBundle(...)` **có thể thay thế ClientHttpRequestFactory đã cấu hình trước đó**. Nếu bạn đã tùy chỉnh connection pool, proxy, timeouts hoặc request factory, phải dựng cấu hình phối hợp bằng cơ chế phù hợp của **đúng version 3.3**, không giả định `apply(...)` chỉ thêm truststore vào factory hiện có.

Vì vậy test cần xác minh **cả TLS verification lẫn timeout/proxy/pool vẫn đúng sau khi áp SSL bundle**.

### 9.3. Không sửa toàn bộ JVM truststore nếu chỉ một downstream có CA riêng

Nếu Inventory sử dụng CA nội bộ, Payment sử dụng public CA/mTLS, mỗi downstream có thể cần một trust policy khác nhau. Một **global JVM truststore** quá rộng làm tất cả outgoing clients tin thêm CA không liên quan.

Tách SSL bundle/client theo downstream giúp thu hẹp phạm vi tin cậy, dễ rotate và dễ kiểm thử. Tuy nhiên không tạo vô số SSL contexts/pools trên mỗi request; tái sử dụng client bean theo lifecycle ứng dụng.

## 10. WebClient/Reactor Netty: tránh cấu hình SSL bỏ quên hostname

Một WebClient sử dụng Reactor Netty có thể cấu hình SSL theo transport. Khi thêm trust CA riêng, phải giữ **hostname verification**.

### 10.1. Cấu hình Reactor Netty HttpClient với custom trust CA

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

File approvedCa = new File(
        "/etc/myapp/tls/inventory-root-ca.pem");

SslContext nettySsl = SslContextBuilder.forClient()
        .trustManager(approvedCa)
        .build();

HttpClient transport = HttpClient.create()
        .secure(spec -> spec.sslContext(nettySsl));

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

Đây là ví dụ dùng **CA PEM được phê duyệt**, không dùng `InsecureTrustManagerFactory`. Với Reactor Netty 1.1, overload `HttpClient.secure(Consumer<SslProvider.SslContextSpec>)` được tài liệu mô tả **bật hostname verification** theo mặc định.

**Bẫy phiên bản/API:** overload `secure(SslProvider)` nhận một `SslProvider` được tạo sẵn **không tự bảo đảm hostname verification** nếu provider chưa có `HttpClientSecurityUtils.HOSTNAME_VERIFICATION_CONFIGURER`. Nếu xây SslProvider thủ công, phải cấu hình endpoint identification đúng, không chỉ đặt trust manager. Đọc đúng Javadoc/version và kiểm thử hostname mismatch thật.

Tương tự JDK, một CA file custom thường thay đổi tập trust roots dùng cho transport tương ứng; cần thiết kế trust scope phù hợp với public/private CA chứ không mở trust cho mọi certificate.

### 10.2. WebClient là reactive, nhưng TLS failure vẫn phải chặn request

```java
return inventoryWebClient.get()
        .uri("/v1/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(Stock.class);
```

Nếu hostname mismatch hoặc trust chain sai, publisher phải kết thúc bằng lỗi TLS/transport thay vì tạo response thành công. `WebClientRequestException` có thể bọc exception sâu hơn. Đừng `onErrorResume` bằng một client insecure, và đừng retry `SSLHandshakeException` như một lỗi HTTP 503.

### 10.3. Proxy và CONNECT không làm hostname checking trở nên thừa

Khi dùng HTTP CONNECT proxy, TLS thường vẫn được thực hiện tới origin qua tunnel. Hostname kiểm tra là hostname origin từ URL, không phải tên proxy. Với TLS inspection, peer TLS có thể là intermediary được tổ chức ủy quyền nhưng certificate vẫn phải hợp lệ cho hostname origin theo chính sách.

Nếu là HTTPS proxy, có thể có **TLS session tới proxy** rồi TLS session tới origin. Xác minh đúng cert ở từng hop; không dùng một chính sách trust-all để tránh phân biệt các tuyến.

## 11. Apache HttpClient 5 và các HTTP clients khác

Khi `RestClient` dùng `HttpComponentsClientHttpRequestFactory`/Apache HttpClient 5, HTTPS security do TLS strategy/connection manager của Apache quyết định. Không có guarantee rằng chỉ cần sửa Spring-level `RestClient.Builder` là tất cả request factories đã dùng SSLContext mới.

Các điểm kiểm tra:

1. Apache client dùng TLS strategy và trust manager nào?
2. Hostname verifier có thực thi mặc định và chưa bị thay bằng một verifier “no-op” không?
3. Route qua proxy có tunnel/inspection hay không?
4. Connection manager có reuse connection theo đúng route/host?
5. HTTP/2 hay classic HTTP/1.1 được dùng ở transport này?
6. Có cấu hình global system properties vô hiệu hóa xác minh TLS không?
7. Việc áp SSL bundle có thay thế factory đang có và làm mất pool/timeout/proxy settings không?

Dù tên API của Apache HC5 thay đổi theo minor version, **tiêu chí security không đổi:** trust đúng anchors, hostname đúng SAN, không dùng trust-all hoặc no-op hostname verifier.

### 11.1. Không nhân bản insecure workaround giữa client libraries

Một ứng dụng có thể dùng JDK HttpClient cho Inventory, RestClient/Apache HC5 cho Pricing và WebClient/Reactor Netty cho Payment. Nếu chỉ một client cấu hình insecure, chính client đó vẫn là lỗ hổng; các client còn lại an toàn không “bù” được.

Tạo **policy audit** theo từng outbound client bean, không chỉ xem JVM startup arguments.

## 12. Hostname, SNI, DNS và proxy: xác định đúng đích

Rất nhiều lỗi TLS thực chất đến từ **cấu hình đích**.

### 12.1. URL lấy từ service discovery

Ví dụ:

```text
Service discovery trả:
    10.30.4.27:8443

Ứng dụng ghép:
    https://10.30.4.27:8443

Chứng chỉ server:
    SAN: DNS:inventory.internal.example
```

Client gọi bằng IP nhưng certificate chỉ đại diện DNS name. Thay vì bỏ hostname verification, hãy giữ **logical HTTPS hostname hợp lệ** trong URL/SNI và chọn route/DNS phù hợp.

Nếu dùng gateway/load balancer, cấu hình certificate SAN cho hostname public/internal được phép. Nếu chọn IP literal có chủ đích, cần certificate có IP SAN phù hợp và chính sách triển khai nhất quán.

### 12.2. Reverse proxy phát nhầm cert

Một load balancer phục vụ nhiều virtual hosts và dựa vào SNI để chọn certificate. Nếu client gửi SNI sai, server có thể trả default cert thuộc domain khác.

Điều tra bằng cách so sánh:

- Host trong HTTPS URL.
- SNI thực gửi.
- Certificate leaf + SAN thực nhận.
- Cấu hình virtual host trên load balancer.
- Proxy CONNECT target nếu có.
- DNS record và network route thực.

Không phải lỗi hostname nào cũng giải quyết bằng cấp thêm CA: **CA hợp lệ nhưng cert sai tên vẫn phải từ chối**.

### 12.3. Redirect và chuyển bearer token

Nếu một HTTPS endpoint trả redirect sang một host khác, client có thể tạo TLS connection mới và phải **xác minh certificate/hostname của đích mới**. Cần kiểm soát redirect policy, host allowlist và Authorization propagation, tránh gửi token sang origin không được phép.

Không tắt hostname verification để làm một chuỗi redirect từ host cũ sang host sai certificate “hoạt động”.

## 13. mTLS: client certificate không thay thế server verification

Trong mutual TLS, cả hai phía đều có thể xác minh danh tính nhau:

- **Client xác minh server certificate + hostname.**
- **Server xác minh client certificate + key possession.**

Một số kỹ sư nhầm rằng “đã có client certificate” thì không cần trust/hostname verification của server. Điều đó **sai**: client vẫn cần biết mình đang gửi dữ liệu cho đúng server.

### 13.1. Truststore và keystore độc lập

| Vật liệu | Chức năng | Phía sử dụng |
|---|---|---|
| Client truststore | Tin CA/chứng chỉ của server | HTTP client |
| Client keypair/keystore | Chứng minh danh tính client | HTTP client khi mTLS |
| Server truststore | Tin CA/chứng chỉ của client | Upstream server |
| Server certificate/private key | Chứng minh danh tính server | Upstream server |
| Proxy credential | Xác thực với proxy HTTP | Client/proxy |
| OAuth bearer token | Xác thực tại API resource | HTTP request sau TLS |

Thiếu client key có thể gây TLS alert `certificate_required` hoặc `bad_certificate` từ server. Nhưng nếu SAN server sai, **bổ sung client keypair không giải quyết vấn đề**; đó là trust/identity của server.

### 13.2. Rotation mTLS

Cần quản lý vòng đời:

- Hạn hết cert server/client.
- Rotation keypair và chain, chồng lấn old/new CA nếu policy cho phép.
- Phân phối trust anchors trước khi đổi certificate.
- Reload SSL contexts/HTTP clients theo khả năng framework, không mặc định file thay là kết nối đang chạy cập nhật ngay.
- Graceful drain/reopen TLS connections qua connection pool.
- Kiểm thử tình huống CA/cert mới và cũ trong cửa sổ chuyển đổi.
- Không log private key hoặc mật khẩu keystore.

**Kết nối TLS đã established có thể tiếp tục reuse mà không thực hiện handshake mới ngay khi cert thay đổi.** Do đó test rotation phải **buộc mở connection mới** để kiểm tra đúng certificate/trust mới.

## 14. Proxy TLS inspection: thay đúng CA nhưng giữ kiểm tra hostname

Tình huống: ứng dụng chỉ lỗi khi chạy trong mạng văn phòng/VPN; trên mạng thử nghiệm trực tiếp thì hoạt động.

```mermaid
sequenceDiagram
    participant C as Java client
    participant X as TLS inspecting proxy
    participant O as HTTPS origin
    C->>X: CONNECT origin.example.com:443
    X-->>C: Tunnel/inspection flow theo policy
    C->>X: TLS handshake origin name
    X-->>C: Chứng chỉ cho origin.example.com ký bởi Enterprise CA
    Note over C: Kiểm tra Enterprise CA được duyệt và SAN đúng origin
    X->>O: Kết nối HTTPS khác tới origin
    O-->>X: Origin HTTP response
    X-->>C: Response theo policy inspection
```

Để kết nối vẫn an toàn trong trust boundary được phê duyệt:

1. Xác nhận TLS inspection là chủ đích, được tổ chức cho phép với service đó.
2. Lấy fingerprint/issuer của CA doanh nghiệp từ nguồn đáng tin (security/PKI team).
3. Cấu hình CA **đúng phạm vi client/route**, không trust-all.
4. Kiểm tra hostname/SAN của certificate được proxy trình vẫn đúng URL origin.
5. Đảm bảo mTLS, token, dữ liệu nhạy cảm và compliance cho phép inspection.
6. Nếu Payment yêu cầu mTLS end-to-end không được inspection, thiết kế bypass/route riêng theo phê duyệt.
7. Test cả direct path và proxied path nếu cả hai được hỗ trợ.

Một `407 Proxy Authentication Required` là lỗi xác thực proxy; nó **không được giải quyết bằng cách thêm CA**. Một lỗi PKIX sau CONNECT 200 lại có thể là trust/inspection; phải nhận diện đúng giai đoạn.

## 15. Không tắt verification khi gặp các loại timeout hoặc HTTP status

Không phải lỗi outbound nào cũng do certificate:

| Tình huống | Có cần sửa TLS verify? | Hướng đúng |
|---|---|---|
| DNS `UnknownHostException` | Không | DNS/route/proxy selector |
| TCP connection refused | Không | Host/port/firewall/service |
| Proxy `407` | Không | Proxy credentials/policy |
| Pool acquisition timeout | Không | Connection pool/bulkhead |
| TLS handshake failure với PKIX | **Giữ verify bật** | Chứng chỉ/chain/CA |
| Hostname mismatch | **Giữ verify bật** | SAN/SNI/hostname |
| HTTP 401 | Không | Origin authentication |
| HTTP 403 | Không | Authorization/policy |
| HTTP 429 | Không | Quota/Retry-After |
| HTTP 502/503/504 | Không | Upstream/gateway/retry policy |
| Local `HttpTimeoutException` | Không | Timeout/deadline/response latency |
| HTTP 200 nhưng schema sai | Không | Decoder/contract |
| Response body stream reset | Không mặc định | Transport/peer/cancellation |

Một HTTP 504 là **response từ gateway**, không phải exception timeout của client. Nếu chưa có HTTP response, không tự gán status để làm dashboard đẹp.

### 15.1. Phân loại SSL exception trước lỗi I/O tổng quát

Trên JDK HttpClient, `SSLHandshakeException` kế thừa `SSLException`, bản thân là một loại `IOException`. Nếu catch chung `IOException` và gắn thành “upstream unavailable”, bạn sẽ mất tín hiệu lỗi bảo mật.

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    validateResponse(response);

} catch (SSLHandshakeException ex) {
    throw new OutboundTlsFailure("TLS validation failed", ex);

} catch (HttpConnectTimeoutException ex) {
    throw new OutboundTransportFailure("Connect timeout", ex);

} catch (HttpTimeoutException ex) {
    throw new OutboundTransportFailure("Request timeout", ex);

} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OutboundCancelled("Request interrupted", ex);

} catch (IOException ex) {
    throw new OutboundTransportFailure("Transport failure", ex);
}
```

Các exception `OutboundTlsFailure`, `OutboundTransportFailure`, `OutboundCancelled` và `validateResponse` do ứng dụng định nghĩa. Ở Spring/Reactive, wrapper như `ResourceAccessException` hoặc `WebClientRequestException` có thể bọc TLS cause, cần phân loại qua cause chain và phase.

**Không retry một TLS trust failure như thể nó là HTTP 503.** Một certificate sai sẽ tiếp tục sai cho đến khi được sửa; retry mù chỉ tiêu hao connection/CPU và che dấu security incident.

## 16. Retry, cancellation và tính đúng đắn nghiệp vụ

Đối với GET Inventory, nếu lỗi network tạm thời sau khi connection thiết lập, application có thể retry **nếu** API contract và deadline cho phép. Nhưng với TLS certificate/hostname failure:

- **Không retry tự động bằng client insecure.**
- **Không downgrade HTTPS → HTTP.**
- **Không đổi host sang IP bỏ hostname verification.**
- **Không liên tục gửi token tới endpoint chưa được xác thực.**
- Báo lỗi có phân loại và khắc phục trust/hostname tại nguồn.

Đối với `POST /payments`, nếu client bị timeout hoặc reset **sau khi đã gửi request**, kết quả remote có thể không xác định. Phải dùng idempotency key và đối soát theo contract, **không coi lỗi TLS/timeout là bằng chứng server đã rollback**.

### 16.1. TLS handshake failure xảy ra trước HTTP chưa?

Với một TLS handshake thực sự thất bại **trước khi gửi origin HTTP request** trên connection mới, request đó thường chưa được truyền qua kênh HTTPS. Tuy nhiên, ứng dụng có thể đã có các attempts khác, redirects, proxy hops hoặc một operation đồng thời; không nên suy ra toàn bộ nghiệp vụ chưa có tác dụng phụ chỉ từ một exception hiện tại.

Hãy quản lý operation identity, attempts và remote outcome khi quyết định retry.

### 16.2. Retry budget và TLS security

| Loại lỗi | Retry mặc định? | Lý do |
|---|---|---|
| TLS PKIX/hostname mismatch | **Không** | Trust/identity không tự biến đúng sau delay |
| Proxy 407/403 | **Không retry mù** | Auth/policy |
| HTTP 400/401/403/422 | Thường không | Request/auth/contract |
| HTTP 429/503 với GET | Có thể, theo policy | Retry-After, backoff/jitter, deadline |
| HTTP 502/504 với GET | Có thể, theo policy | Gateway có thể tạm thời lỗi |
| Local timeout với GET | Có thể, theo policy | Giữ max attempts và deadline |
| Local cancellation | Không | Caller đã dừng |
| POST Payment kết quả chưa rõ | Không retry mù | Idempotency/reconciliation |

Một chính sách resilience tốt phải **fail closed ở TLS identity/trust boundary**; retry chỉ dành cho lỗi tạm thời đủ điều kiện.

## 17. Quan sát: cần thấy trust failure mà không lộ bí mật

Một log hữu ích:

```text
operation: inventory.getStock
origin_host: inventory.example.com
route: HTTP_CONNECT_PROXY
tls_peer: observed on proxied route
failure_phase: TLS_HANDSHAKE
failure_kind: CERT_PATH_UNTRUSTED
exception_type: SSLHandshakeException
origin_http_status: unavailable
trace_id: 7b5c...
action: verify approved CA + certificate chain + SAN
```

Không ghi token, cookie, `Proxy-Authorization`, private key hay full payload. Nên dùng logical downstream và URI template thay vì raw URI chứa order ID/tenant identifier.

### 17.1. Những chiều telemetry nên có

| Field/metric minh họa | Ý nghĩa |
|---|---|
| `downstream.service` | Client logical name: inventory/payment |
| `operation` | GET stock, POST payment |
| `tls.failure.kind` | trust_path, identity, protocol, mTLS |
| `tls.peer.issuer` | Issuer đã được phép ghi |
| `tls.certificate.days_to_expiry` | Cảnh báo rotation sớm |
| `network.route.kind` | direct, http_proxy, https_proxy |
| `proxy.connect.status` | 407/403 nếu thật sự quan sát |
| `http.response.status_code` | Status HTTP origin/gateway thật |
| `request.phase` | DNS, CONNECT, TLS, HTTP, BODY |
| `retry.attempts` | Số attempts thực |
| `timeout.kind` | connect, response, business_deadline |
| `security.tls.config_version` | Tương quan sau deploy/trust rotation |

Tên trường là schema gợi ý; không mặc định JDK/Spring/OpenTelemetry tự sinh đầy đủ. Tránh metric labels có cardinality cao; đừng cho certificate serial/fingerprint hoặc raw customer IDs vào labels có độ phân biệt lớn nếu không có thiết kế.

### 17.2. Đặt cảnh báo nào?

- TLS trust/hostname failures tăng đột biến sau rollout.
- Certificate sắp hết hạn theo inventory có owner/route rõ.
- Một downstream có issuer CA bất ngờ thay đổi.
- Proxy CONNECT 407 tăng sau secret rotation.
- HTTP connection pool pending/leased tăng do TLS handshake lỗi lặp.
- Retry count tăng vì classifier nhầm TLS failure thành transient 503.
- Một nhóm instances lỗi TLS, nhóm khác không, gợi ý khác biệt truststore/proxy/JDK config.

**Không “giải quyết” cảnh báo bằng cách bỏ ghi TLS failures hoặc disable validation.** Sửa certificate/route/credential tại nguồn.

## 18. Kiểm thử bắt buộc: chứng chỉ đúng phải qua, chứng chỉ sai phải bị từ chối

Unit test logic tạo SSLContext là chưa đủ. Cần integration test với **HTTPS server có certificate và hostname điều khiển được**, kết hợp mock HTTP server/proxy khi cần.

### 18.1. Ma trận positive/negative tests

| Kịch bản | Test setup | Kỳ vọng |
|---|---|---|
| CA được tin, SAN đúng | Test server cert theo trusted test CA | HTTP request thành công |
| CA không tin, SAN đúng | Server cert theo CA khác | Handshake **thất bại** |
| CA tin, SAN sai | Cert đúng CA nhưng DNS tên khác | Hostname verification **thất bại** |
| Certificate expired | Test cert quá hạn | TLS certificate failure |
| Certificate not yet valid | Cert tương lai | TLS validation failure |
| Intermediate missing | TLS server gửi chain thiếu | Thất bại nếu client không xây được chain |
| SNI route sai | TLS server chọn default cert khác | TLS identity/handshake failure |
| Client thiếu mTLS cert | Test server yêu cầu client certificate | TLS mTLS failure |
| Client mTLS cert đúng | Mutual trust đúng cả hai hướng | HTTP thành công |
| Proxy CONNECT 200, SAN đúng | HTTP proxy tunnel, TLS origin | HTTP response thật thành công |
| Proxy CONNECT 407 | Proxy yêu cầu xác thực | Proxy auth failure, không origin response |
| TLS inspection CA tin cậy + SAN đúng | Proxy được phép phát cert | Qua theo policy |
| TLS inspection CA không được phê duyệt | Proxy phát cert lạ | TLS trust failure |
| HTTPS proxy cert sai | TLS client→proxy | TLS failure ở proxy hop |
| HTTP 503 sau TLS | Server trả HTTP status 503 | HTTP error, không TLS error |
| Local connect timeout | Fault injection tại TCP connect | Transport timeout, không HTTP status |
| POST mất response sau gửi | Mock ghi payment rồi reset | Outcome UNKNOWN; idempotency |
| Certificate rotation | Rotate cert, buộc handshake mới | CA/SAN đúng sau rotation |
| Redirect sang host không được phép | Server trả Location host khác | Không rò Authorization |

**Test quan trọng nhất:** giữ **CA được tin** nhưng cấp **certificate cho hostname sai**. Nếu client vẫn gọi thành công, có thể hostname verification đã bị tắt hoặc đang sử dụng một verifier sai.

### 18.2. Ví dụ JUnit kiểm tra handshake failure

Đoạn minh họa dưới đây giả định test harness có thể khởi chạy HTTPS server với certificate từ CA test. Không thay bằng trust-all để làm fixture dễ hơn.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class HttpsIdentityTest {

    @Test
    void rejectsUntrustedCertificate() throws Exception {
        // HTTPS server do test harness tạo từ một CA không tin cậy.
        HttpClient client = secureClientWithTestTruststore();
        HttpRequest request = requestToUntrustedTestServer();

        assertThrows(IOException.class, () ->
                client.send(request, HttpResponse.BodyHandlers.ofString()));
    }

    @Test
    void rejectsHostnameMismatchEvenWithTrustedCa()
            throws Exception {
        // CA của server được tin; SAN cố tình không khớp URI.
        HttpClient client = secureClientWithTestTruststore();
        HttpRequest request = requestToWrongSanTestServer();

        assertThrows(IOException.class, () ->
                client.send(request, HttpResponse.BodyHandlers.ofString()));
    }
}
```

`secureClientWithTestTruststore()`, `requestToUntrustedTestServer()` và `requestToWrongSanTestServer()` là helpers của test harness, không phải API JDK. Test production-quality nên xác minh cause chain/loại lỗi kỳ vọng, không chỉ bất kỳ IOException nào, đồng thời tránh false positive do DNS/TCP không kết nối được.

Để chắc rằng lỗi là TLS validation, cần test harness bảo đảm server **đã nhận kết nối TCP và trình certificate**; nếu server không chạy, một IOException do connect refused không có giá trị xác minh hostname.

### 18.3. Không dùng SAN sai nhưng kiểm tra trên URI trùng SAN

Test chỉ có ý nghĩa nếu:

- DNS hostname trong request chắc chắn khác SAN của certificate lỗi.
- Test CA vẫn thuộc truststore của client.
- SNI/virtual host không vô tình trả certificate hợp lệ khác.
- Client thực dùng SSLContext/transport đang được test.
- Proxy/bypass không đổi route.
- Negative test chỉ pass khi có **lỗi xác minh danh tính**, không phải lỗi tùy ý.

### 18.4. Mock server không thay thế thử nghiệm transport thực

Mock ở tầng `RestClient`/`WebClient` có thể chứng minh error mapping hoặc retry classifier; nó **không kiểm chứng TLS handshake**. Kiểm tra TLS cần HTTPS test server/SSL provider thật, test certificate và hostname thực trong URL.

Với WebClient, test cả cấu hình mặc định, custom `secure(spec -> ...)` và custom `SslProvider` nếu hệ có dùng; trường hợp cuối phải chứng minh hostname verification thực sự được bật.

## 19. Cấu hình an toàn trong CI và môi trường dev

Một chiến lược test tốt:

1. Tạo **test CA** trong fixture có kiểm soát.
2. Tạo test server certificate với SAN khớp hostname của test server.
3. Lưu CA public certificate trong truststore test; quản lý test private key/keystore theo quyền CI.
4. Dùng truststore test **chỉ** cho test HTTP client.
5. Tạo thêm certificate cùng CA nhưng **SAN sai**.
6. Viết positive/negative tests cho JDK, RestClient và WebClient transport thực dùng.
7. Không bật trust-all/skip hostname trong CI để “giảm flaky”.
8. Không dùng credentials production trong test.
9. Cleanup SSL contexts/clients/connection pools đúng lifecycle.
10. Kiểm tra image/container build không mang theo insecure flags hoặc test CA ngoài phạm vi được phép.

Nếu test thất bại sau certificate rotation, sửa fixture hoặc hệ thống phát chứng chỉ theo policy, không vô hiệu negative test.

### 19.1. Tách network reliability test và TLS security test

Để kiểm tra retry/timeout, test server phải sử dụng **chứng chỉ hợp lệ và được tin cậy trong test environment**. Nếu TLS handshake cố tình sai trong test timeout, client có thể dừng trước khi chạm response timeout và test đo sai tầng.

- Test TLS: cert/SAN/chain/mTLS lỗi có chủ đích.
- Test connect timeout: chặn TCP connection establishment.
- Test TLS handshake timeout: server nhận TCP nhưng không hoàn tất handshake.
- Test response timeout: TLS hoàn tất, request gửi, server chậm trả headers/body.
- Test pool acquire timeout: giữ hết slots của pool.
- Test HTTP status: TLS hoàn tất và server trả 4xx/5xx.

**Không dùng server đã accept TCP rồi ngủ để kết luận vừa kiểm tra connect timeout.**

## 20. Quản lý vòng đời trust/certificate và cấu hình nhiều môi trường

Để giữ TLS an toàn theo thời gian, cần một quy trình triển khai thay vì sửa tay khi hết hạn.

### 20.1. Certificate inventory

Với mỗi downstream:

| Thuộc tính | Ví dụ |
|---|---|
| Logical service | inventory |
| Origin HTTPS name | inventory.example.com |
| Port/route | 443 qua approved proxy |
| Certificate issuer | Approved enterprise/public CA |
| Expected SAN | inventory.example.com |
| Truststore/bundle | inventory PKCS12 |
| mTLS client identity | Không hoặc payment-client |
| Cert expiry owner | Platform/Security team |
| Rotation timeline | Theo chính sách tổ chức |
| Test route | Direct/proxied production-like |
| Failure metrics | TLS_TRUST/TLS_HOSTNAME |

Không cần lưu private key trong bảng inventory. Danh sách public cert/issuer cũng nên có quyền xem phù hợp.

### 20.2. Rotation an toàn

1. Xác định thời điểm certificate/CA hiện tại hết hạn.
2. Nếu thay CA, phân phối trust anchors mới trước khi cắt chuyển theo cửa sổ cho phép.
3. Phát hành certificate mới với SAN, EKU và chain đúng.
4. Cập nhật server/proxy và xác minh full chain.
5. Reload/recreate SSL contexts hoặc HTTP clients theo cơ chế hỗ trợ.
6. Chủ động tạo handshake mới để xác thực sự thay đổi, không chỉ quan sát connection pool còn reuse.
7. Theo dõi TLS failures, origin HTTP latency và retry amplification.
8. Gỡ trust anchors cũ khi được phê duyệt, không giữ mở vô thời hạn.

Cần phân biệt thay leaf certificate với thay CA. Hai tình huống có ảnh hưởng khác nhau đến truststore và việc rollover.

### 20.3. Secrets và truststore trong container

- Mount truststore/keystore qua volume/secret manager, không commit private key.
- Kiểm tra file permissions và owner.
- Tránh ghi password trong CLI args/cấu hình được log.
- Không sao chép toàn bộ `cacerts` của một máy dev sang production.
- Pin runtime/JDK version theo lifecycle được hỗ trợ.
- Khởi tạo HTTP client **sau khi** cấu hình TLS thích hợp được load.
- Xác định policy reload: không mặc định thay file truststore thì mọi SSLContext đã khởi tạo tự refresh.

## 21. Tình huống tổng hợp: OrderService gọi Inventory, Pricing và Payment

Trong ứng dụng Spring Boot 3.3:

- **Inventory:** HTTPS qua corporate HTTP proxy, có thể bị TLS inspection.
- **Pricing:** HTTPS trực tiếp với public CA.
- **Payment:** mTLS end-to-end, POST có tác dụng phụ và idempotency key.

Một ngày triển khai xảy ra:

```text
Inventory:
    SSLHandshakeException: PKIX path building failed

Pricing:
    HTTP 503 Service Unavailable, Retry-After: 1

Payment:
    SSLHandshakeException: certificate_required
```

**Phân tích đúng:**

1. **Inventory:** kiểm tra proxy route/inspection, certificate chain, SAN và CA truststore của chính JVM. Nếu enterprise CA được phê duyệt chưa được truststore inventory tin cậy, bổ sung đúng CA theo chính sách. Không trust-all.
2. **Pricing:** TLS đã thành công và HTTP response 503 đã nhận. GET có thể retry theo policy (Retry-After + jitter + max attempts + deadline). Không sửa truststore để chữa HTTP 503.
3. **Payment:** peer TLS yêu cầu certificate; xác định client keypair/mTLS identity và đúng TLS hop. Không tắt xác minh server certificate để “làm qua handshake”.
4. Nếu Payment POST đã được gửi ở một attempt khác mà response mất, outcome có thể UNKNOWN; phải đối soát/idempotency, không retry tạo giao dịch mới tùy ý.

```mermaid
flowchart TB
    O["OrderService"] --> I["Inventory RestClient"]
    O --> P["Pricing JDK HttpClient"]
    O --> M["Payment WebClient / RestClient"]
    I --> IT["Approved enterprise trust bundle + proxy"]
    P --> PT["Public CA trust + direct TLS"]
    M --> MT["mTLS client identity + server trust/hostname"]
    IT --> IA["Inventory API"]
    PT --> PA["Pricing API"]
    MT --> MA["Payment API"]
    O -.-> OBS["Error taxonomy + safe observability"]
```

**Không dùng một global flag “disable SSL validation” để sửa cả ba dịch vụ.** Mỗi adapter có đúng trust policy, hostname, proxy route và identity cần thiết.

## 22. Checklist review bảo mật outbound HTTP client

- [ ] Toàn bộ outbound HTTPS clients **xác minh certificate chain** theo trust anchors được cho phép.
- [ ] Mỗi client **xác minh hostname/SAN** tương ứng URL thực gọi.
- [ ] Không có trust-all trust manager, insecure trust manager factory hoặc no-op hostname verifier.
- [ ] Không có JVM/system flags nhằm tắt hostname verification.
- [ ] Không tự downgrade HTTPS → HTTP khi TLS thất bại.
- [ ] URL/hostname/SNI và proxy CONNECT target phù hợp contract.
- [ ] Các CA nội bộ được phê duyệt; không import certificate từ nguồn chưa xác minh.
- [ ] Truststore/SSL bundle được giới hạn theo downstream nếu có nhu cầu cách ly.
- [ ] mTLS client keystore và server truststore có vai trò tách biệt.
- [ ] TLS inspection/proxy bypass được xác nhận với Security/Network team.
- [ ] Spring Boot 3.3 `RestClientSsl` được áp đúng và không vô tình làm mất timeouts/pool/proxy factory.
- [ ] Reactor Netty custom SSL provider vẫn bật hostname verification.
- [ ] Tất cả JWT/OAuth bearer tokens và proxy credentials không xuất hiện trong log.
- [ ] Error classifier phân biệt TLS, proxy, DNS/TCP, timeout và HTTP status.
- [ ] Retry không lặp vô hạn trên PKIX/hostname mismatch.
- [ ] Kết quả POST có tác dụng phụ được bảo vệ bằng idempotency/đối soát.
- [ ] Certificate expiry/rotation có owner và cảnh báo.
- [ ] CI có positive test cho trusted cert/SAN đúng.
- [ ] CI có negative tests cho untrusted CA và trusted CA nhưng SAN sai.
- [ ] TLS test sử dụng HTTP client/transport **thực**, không chỉ mock method.
- [ ] Không có test CA/truststore hoặc insecure flags trôi sang production ngoài policy.

## 23. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Giải pháp đúng |
|---|---|---|
| Nhìn thấy `SSLHandshakeException` rồi trust-all | Xóa xác thực server | Xem cause chain/trust/hostname |
| PKIX → nhập mọi certificate tìm thấy | Trust boundary quá rộng | Tin đúng approved CA/chain |
| SAN sai → hostname verifier luôn true | Chấp nhận peer sai danh tính | Sửa URL/SAN/SNI |
| Gọi IP thay DNS và tắt verification | Bỏ định danh origin | Dùng DNS host hợp lệ hoặc IP SAN |
| Dùng một truststore global cho mọi route | Tăng phạm vi tin CA | Scope theo client/downstream |
| Dùng `curl --insecure` làm bằng chứng | Bỏ qua negative TLS checks | Dùng verified route và CA đúng |
| Tin `SSLContext` custom đủ, không test SAN | Có thể thiếu hostname verification ở transport | Negative hostname test |
| Reactor Netty custom `SslProvider` thiếu hostname configurer | SAN có thể không được kiểm tra | Dùng API secure đúng hoặc handler configurer |
| Không kiểm tra RestClientSsl thay factory | Mất pool/proxy/timeout settings | Test sau apply bundle |
| Copy môi trường dev insecure sang production | Lỗ hổng bảo mật | Config audit + CI gating |
| TLS inspection không được document | Hiểu sai certificate peer | Phê duyệt CA/bypass theo route |
| Log proxy password và token khi debug | Lộ bí mật | Redaction/security logging |
| Retry SSLHandshakeException liên tục | Tải tăng, không sửa lỗi | Fail closed và xử lý certificate |
| HTTP 503 → đổi truststore | Sửa sai tầng | HTTP retry/status analysis |
| Payment mTLS lỗi → bỏ server verification | Sai trust boundary | Sửa client identity/cert chain |
| Rotation mà không test handshake mới | Không phát hiện lỗi tới khi pool reconnect | Force new connection test |
| Chỉ test “happy path” certificate | Có thể cấu hình trust-all mà không biết | Thêm untrusted CA + wrong-SAN tests |
| Có chứng chỉ hợp lệ nhưng sai hostname | Có thể bị redirect/DNS/SNI sai | Xác định origin identity chính xác |

## 24. Câu hỏi tự kiểm tra

1. Certificate chain validation và hostname verification giải quyết hai câu hỏi khác nhau như thế nào?
2. Tại sao HTTPS có mã hóa chưa đủ chứng minh bạn đang kết nối đúng server?
3. Vì sao trust-all trust manager là lỗi bảo mật, không phải cách sửa PKIX?
4. Hostname verifier luôn trả `true` làm mất bảo vệ gì?
5. Certificate do CA tin cậy ký nhưng SAN không khớp URL có hợp lệ cho request không?
6. Vì sao CN/Subject của certificate không nên thay thế SAN theo cách tự viết hostname matching?
7. SNI khác hostname verification như thế nào?
8. Khi gọi IP literal, certificate cần loại SAN nào?
9. Wildcard certificate có khớp tên nhiều cấp bất kỳ không?
10. Vì sao browser/curl thành công không chứng minh truststore JVM đúng?
11. Khi gặp `PKIX path building failed`, phải kiểm tra chain, issuer và truststore nào?
12. Server thiếu intermediate cert có thể làm các client khác nhau phản ứng khác nhau thế nào?
13. Vì sao không import ngẫu nhiên một leaf cert vào mọi truststore?
14. Truststore khác client keystore trong mTLS như thế nào?
15. mTLS client certificate có thay thế kiểm chứng certificate của server không?
16. `SSLHandshakeException` có luôn nghĩa certificate expired không?
17. Proxy HTTP CONNECT xảy ra trước TLS handshake tới origin trong trường hợp tunnel thông thường đúng không?
18. Khi proxy TLS-inspect, client có thể nhận certificate do CA nào ký?
19. Có nên bypass TLS inspection cho mTLS Payment nếu contract yêu cầu end-to-end identity không?
20. HTTP 407 khác HTTP 401 và TLS PKIX như thế nào?
21. HTTP 503 và `HttpTimeoutException` khác nhau ra sao?
22. Vì sao không retry PKIX/hostname mismatch như HTTP 503?
23. Với JDK HttpClient, cách nào cấu hình truststore có kiểm soát mà không cần trust-all?
24. Khi sử dụng SSLContext riêng, tập trust roots mặc định có nhất thiết được giữ lại không?
25. `RestClientSsl.fromBundle("inventory")` của Spring Boot 3.3 có thể ảnh hưởng cấu hình request factory trước đó thế nào?
26. Với Reactor Netty, khác biệt giữa `secure(spec -> ...)` và `secure(SslProvider)` liên quan hostname verification là gì?
27. Vì sao cần negative test khi CA tin nhưng SAN sai?
28. Một IOException vì TCP refused có chứng minh hostname verification hoạt động không?
29. Làm sao kiểm thử certificate rotation trên connection pool đang reuse connections?
30. Vì sao truststore password không nên nằm trong command line/log?
31. Nếu Payment POST timeout sau khi gửi, client có biết chắc remote chưa commit không?
32. Những metrics/log fields nào giúp phân biệt TLS trust failure, proxy 407 và HTTP 503?
33. Có nên dùng một global JVM flag để bỏ hostname verification cho mọi clients không?
34. Tại sao production SSL security review phải kiểm tra từng transport, không chỉ file `application.yml`?
35. Nếu một test “truy cập cert sai SAN vẫn thành công”, hành động cần làm là gì?

## 25. Tài liệu tham khảo cho Java 21 và Spring Boot 3.3

- **RFC 5280 — PKIX certificate path validation:** [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280), chuỗi chứng chỉ, CA, validity, key usage và chính sách X.509.
- **RFC 6125 — Service Identity:** [RFC 6125](https://www.rfc-editor.org/rfc/rfc6125), khái niệm xác minh định danh dịch vụ; khi triển khai cần theo RFC/chuẩn cập nhật được TLS client áp dụng.
- **RFC 8446 — TLS 1.3:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446), TLS handshake và peer authentication.
- **Java SE 21 API:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html), [TrustManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html).
- **Java 21 Networking System Properties:** [Oracle Java 21 developer guide](https://docs.oracle.com/en/java/javase/21/core/java-core-libraries-developer-guide.pdf), ghi rõ tùy chọn nội bộ vô hiệu hostname verification chỉ dùng cho testing, không phải giải pháp production.
- **Spring Boot 3.3:** [RestClientSsl Javadoc](https://docs.spring.io/spring-boot/3.3/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html), cách áp `fromBundle(...)` và lưu ý request factory.
- **Spring Boot 3.3:** [SSL Bundles documentation](https://docs.spring.io/spring-boot/3.3/reference/features/ssl.html), cấu hình truststore/keystore theo môi trường.
- **Reactor Netty 1.1:** [HttpClient Javadoc](https://docs.spring.io/projectreactor/reactor-netty/docs/current/api/reactor/netty/http/client/HttpClient.html), lưu ý hostname verification của các overload `secure(...)`.
- **Reactor Netty 1.1:** [HttpClientSecurityUtils](https://projectreactor.io/docs/netty/1.1.28/api/reactor/netty/http/client/HttpClientSecurityUtils.html), `HOSTNAME_VERIFICATION_CONFIGURER` cho custom provider.
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), RestClient/WebClient và error handling.

Các ví dụ ở đây sử dụng Java 21/Spring Boot 3.3 làm ngữ cảnh. Trước khi triển khai, kiểm tra dependency versions thực tế và chính sách TLS/PKI của tổ chức; đặc biệt không áp máy móc các snippet SSL của phiên bản thư viện khác.

**Ghi nhớ:** **Không tắt kiểm tra chứng thư hoặc hostname để sửa lỗi HTTPS.** Certificate path validation trả lời “peer có được cấp chứng chỉ theo trust policy được phép không?”; hostname verification trả lời “chứng chỉ có thuộc về đúng host tôi định gọi không?”. Khi kết nối lỗi, hãy chẩn đoán DNS, proxy, TLS trust, SAN/SNI, mTLS, timeout và HTTP status ở đúng tầng; sửa certificate/CA/route/hostname, không dùng trust-all hoặc insecure hostname verifier. Cấu hình JDK HttpClient, Spring SSL bundles và Reactor Netty theo trust scope rõ ràng; giữ secrets an toàn, retry đúng lỗi, giám sát certificate rotation và bắt buộc có negative tests cho **CA không tin** và **CA tin nhưng SAN sai**. Một HTTP client chỉ thực sự tin cậy khi nó **từ chối kết nối tới sai danh tính**, không phải khi nó “kết nối được bằng mọi giá”.
