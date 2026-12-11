# Kiểm thử TLS bằng chứng thư thử nghiệm và cấu hình truststore riêng

## 1. Tình huống mở đầu: HTTPS server chạy được nhưng HTTP client không kết nối được

Một ứng dụng Java 17 tích hợp đối tác qua HTTPS. Trong môi trường test, nhóm dựng một HTTP server ở `https://localhost:port` với chứng thư do bộ kiểm thử tạo. Lời gọi `GET /health` bằng Spring RestClient thất bại trước khi nhận HTTP status:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  unable to find valid certification path to requested target
```

Có người đề xuất “sửa nhanh” bằng TrustManager luôn chấp nhận mọi certificate hoặc tắt hostname verification. Cách ấy khiến test trả 200, nhưng **không còn kiểm thử TLS đúng nghĩa**: server giả mạo, chứng thư hết hạn/sai tên và kết nối sai đích đều có thể được chấp nhận.

Giải pháp đúng là:

1. Tạo **chứng thư thử nghiệm** hoặc một **test CA** dành riêng cho bài test.
2. Dựng HTTPS server thật với **private key + server certificate**.
3. Cung cấp cho HTTP client một **truststore chỉ tin** test certificate hoặc test CA phù hợp.
4. Giữ nguyên **kiểm tra chuỗi tin cậy, hostname/SAN, thời hạn, loại chứng thư và TLS protocol**.
5. Chạy cả **positive test** (đúng chứng thư → thành công) lẫn **negative tests** (không tin, sai hostname, sai purpose, hết hạn → thất bại theo điều kiện).
6. Bảo đảm cấu hình trust riêng không lan sang production, các partners khác hay toàn JVM.

Bài thuộc chương **Kiểm thử client**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module dạy thiết kế HTTP client tin cậy từ URI/header/method/response đến authentication, timeouts, retry và connections, thực hành JDK HttpClient, Spring RestClient/WebClient, quan sát và kiểm thử mạng bất thường. Bài này tập trung **TLS integration tests bằng chứng thư thử nghiệm và truststore được cấu hình riêng cho từng HTTP client**.

### Mục tiêu sau bài

Người học có thể:

- Phân biệt `keystore`, `truststore`, certificate, private key, CA, certificate chain, SAN, EKU và mTLS.
- Dùng `keytool` tạo server certificate cho `localhost` có Subject Alternative Name hợp lệ, và import đúng certificate vào PKCS12 truststore.
- Nạp truststore bằng `KeyStore`, `TrustManagerFactory` và `SSLContext`, không dùng `trustAll`.
- Sử dụng `HttpClient.Builder.sslContext` và `JdkClientHttpRequestFactory` với RestClient.
- Cấu hình Spring Boot 3.x SSL bundle có `truststore` riêng cho RestClient/WebClient, đồng thời hiểu các thay đổi request factory/connector.
- Cấu hình Reactor Netty HTTPS test client bằng test CA/certificate mà không bỏ hostname verification.
- Viết integration test HTTPS thực, test lỗi PKIX/SAN và làm rõ failure xảy ra trước HTTP response.
- Phân biệt server authentication (TLS một chiều) với client authentication (mTLS).
- Thiết kế vòng đời certificate fixtures, test isolation, rotation/expiry, CI secrets và test matrix cho các tình huống mạng/TLS bất thường.

**Môi trường tham chiếu:** Java 17, JUnit 5, Spring Framework 6.2, Spring Boot **3.5.x** khi dùng `RestClientSsl`/`WebClientSsl`, Reactor Netty 1.2.x. Spring Boot 4.x có thay đổi package cho một số auto-configuration APIs: luôn kiểm đúng version/namespace, không ghép imports của hai major versions. Tên host/đường dẫn `example.invalid` chỉ minh họa.

## 2. TLS đang bảo đảm điều gì?

TLS bên dưới HTTPS nhằm cung cấp:

- **Xác thực endpoint**: client kiểm chứng server thực sự có quyền sử dụng identity được công bố trong certificate.
- **Bí mật truyền tải**: lưu lượng được mã hóa trên kết nối trong phạm vi TLS session.
- **Toàn vẹn truyền tải**: phát hiện dữ liệu bị sửa trong phiên bảo vệ.
- **Thỏa thuận protocol và cipher suite**: hai phía thống nhất thông số bảo mật.
- **Xác thực client nếu bật mTLS**: server cũng kiểm certificate của client.

TLS **không thay** authorization nghiệp vụ hoặc OAuth2: certificate server hợp lệ không chứng minh người gọi được xem `orderId=42`. TLS cũng không tự biết response body đúng schema, dữ liệu có thuộc tenant hiện tại hay không.

### 2.1. Bốn câu hỏi kiểm thử bắt buộc

1. Client có tin **chuỗi chứng thư** của server không?
2. Client có kiểm **host trong URL khớp SAN** của certificate không?
3. Certificate có hợp lệ theo thời gian, purpose và thuật toán/chính sách được hỗ trợ không?
4. Nếu cần mTLS, server có kiểm certificate **client** và quyền của client identity không?

Một test chỉ assert HTTP 200 không đủ, vì nếu custom SSL code đã cho qua mọi certificate thì nó sẽ không phát hiện lỗi.

## 3. Các thành phần TLS và ai giữ private key

| Khái niệm | Chứa gì | Đặt ở đâu trong test? | Ai cần? |
|---|---|---|---|
| **Server private key** | Khóa riêng chứng minh sở hữu server cert | Server keystore/ephemeral fixture, bảo mật | **Chỉ server** |
| **Server certificate** | Public key, Subject/SAN, issuer, validity, EKU | Server certificate chain | Server trình cho client |
| **Test CA certificate** | Public key và quyền xác minh leaf signed bởi CA | Client truststore, không có CA private key | Client |
| **Test CA private key** | Khóa dùng ký test leaf | Test setup/HSM/ephemeral fixture; không phân phối cho client | CA fixture generator |
| **Client truststore** | Certificates hoặc trusted CA entries | Chỉ trong outbound test client | Client dùng để xác minh server |
| **Client keystore** | Client private key và certificate chain | Chỉ trên client khi test mTLS | Client trình cho server |
| **Server truststore** | CA/client certificates server chấp nhận | Chỉ server khi test mTLS | Server dùng để xác minh client |
| **JVM cacerts** | Trust anchors mặc định của runtime | JDK/runtime image | Các TLS consumers dùng default trust |
| **SSLContext** | KeyManagers, TrustManagers, SecureRandom | Cho client/server TLS stack thích hợp | Cầu nối Java TLS |
| **Hostname verifier** | Đối chiếu URL host với SAN | HTTPS client/transport | Ngăn hostname spoofing |

**Keystore không đồng nghĩa truststore:** hai kho có thể dùng cùng định dạng PKCS12/JKS nhưng giữ vai trò khác. *Keystore của server* cần private key để bắt tay TLS. *Truststore của client* chỉ cần public certificate/CA và **không được chứa private key server**.

### 3.1. Dạng file và mục đích

- `.p12`/`.pfx`: thường PKCS12, chứa key entries hoặc trusted cert entries.
- `.jks`: định dạng Java KeyStore truyền thống; Java 17 thường ưu tiên PKCS12.
- `.crt`/`.pem`: certificate X.509 public, PEM Base64 có BEGIN/END CERTIFICATE.
- `.key`: có thể là private key, **không** đưa vào client truststore.
- `.csr`: certificate signing request, không phải server cert đã được CA ký.
- `.cer`/`.der`: thường certificate công khai dạng DER, không nhất thiết là PKCS12.
- Truststore password để bảo vệ store integrity/load; **không** biến một trusted CA thành an toàn nếu bạn đã tin nhầm certificate.

## 4. HTTPS handshake và vị trí lỗi

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as HTTP client with truststore
    participant S as HTTPS server with keystore
    T->>S: Start server on random local port
    T->>C: Construct client SSLContext and URL
    C->>S: TCP connect, TLS ClientHello (SNI)
    S-->>C: TLS ServerHello + certificate chain
    Note over C: Validate chain, validity, SAN and purpose
    alt Trust + hostname verification succeed
        C->>S: Finish TLS handshake
        C->>S: GET /health over encrypted TLS
        S-->>C: HTTP 200 OK
        C-->>T: Assert status/body
    else Trust/hostname verification fails
        C--xS: TLS alert / close
        C-->>T: TLS exception, no HTTP response
    end
```

TLS errors như `SSLHandshakeException`, `SSLPeerUnverifiedException` hoặc lỗi wrapped trong `IOException`/`WebClientRequestException` thường xảy ra **trước khi** REST status handler nhìn thấy `401/403/500`. Nếu REST test được viết theo `onStatus(status -> status.is5xxServerError())`, nó **không** xử lý được một certificate path failure; đây là network/TLS exception, không phải HTTP response.

### 4.1. TLS khác HTTP errors

| Kết quả | Điều đã xảy ra | Cách kiểm |
|---|---|---|
| HTTPS 200 | TLS ok, HTTP handler trả 200 | Assert body/status |
| HTTPS 401/403 | TLS ok, server ứng dụng từ chối auth | Assert HTTP error mapping |
| `PKIX path building failed` | Không có trust path hợp lệ | Assert TLS cause, 0 HTTP handler hits |
| `No subject alternative DNS name` | Certificate không khớp hostname | Assert hostname verification failure |
| `certificate_expired`/`CertificateExpiredException` | Certificate không hợp lệ tại thời điểm kiểm | Test với CA-signed leaf và clock/policy |
| `handshake_failure` | Negotiation, mutual auth hoặc key issue | Phân tích protocol/client auth logs |
| `ConnectException` | TCP/port/firewall | Không thể quy kết certificate |
| `SocketTimeoutException`/read timeout | Timeout network/body/handshake tùy phase | Kiểm deadline/phase |
| Proxy CONNECT 407 | Proxy auth/CONNECT thất bại | Kiểm proxy response thay vì TLS trust |
| DNS resolution failure | Chưa mở TLS | Kiểm endpoint, DNS |

Không viết test assert một exception **message nguyên văn** trên mọi JDK/provider/OS. Tốt hơn assert nhóm ngoại lệ hoặc **cause chain** có lỗi TLS đáng tin, và HTTP handler chưa được gọi.

## 5. Truststore riêng và isolation: yêu cầu thiết kế

Thay vì cấu hình:

```text
-Djavax.net.ssl.trustStore=...
-Djavax.net.ssl.trustStorePassword=...
```

trên toàn test JVM, bài ưu tiên **khởi tạo trust riêng trên từng HTTP client**:

```text
Test local HTTPS server A
  serverA-keystore.p12 (has private key + localhost leaf)
          |
          +--> serverA.crt (public)
                    |
                    v
           clientA-truststore.p12
                    |
                    v
            SSLContext only for client A
                    |
                    v
           HttpClient/RestClient/WebClient A

Other partner clients -> default trusted CAs (unchanged)
Other tests            -> independent cert fixtures
```

### 5.1. Vì sao global truststore system property dễ gây flakiness?

- Tác động tất cả TLS consumers dùng default JSSE context cùng JVM.
- Parallel JUnit tests có thể ghi đè global properties.
- Default SSLContext có thể đã được khởi tạo/cache trước khi property đổi.
- Một test thay trusted root có thể ảnh hưởng tests unrelated (DB, messaging, HTTPS downloads).
- Cuối test quên restore JVM state hoặc restore muộn vẫn không sửa được SSLContexts đã tạo.
- CI khác JDK truststore/path hoặc chạy IDE vs Gradle khác runtime.
- Có thể “sửa” một lỗi trust của partner A bằng cách vô tình làm client B tin CA A.

**Ưu tiên client-specific SSLContext/SSL bundle**. Chỉ dùng JVM-wide truststore khi chính phạm vi kiểm thử là startup/runtime global trust configuration và không chạy song song.

## 6. Phân biệt self-signed leaf và test CA ký leaf

Hai cách xây TLS fixture:

| Cách | Ưu điểm | Giới hạn |
|---|---|---|
| Self-signed **server leaf** import vào client truststore | Nhanh, ít bước, phù hợp smoke test “trusted/untrusted” | Trust anchor trực tiếp; không đại diện đầy đủ PKIX chain/CA rotation/revocation |
| **Private test CA** ký server leaf, client trust CA | Giống production PKI hơn, dễ test rotation/new leaf/CA chain | Phải quản lý CA private key, SAN/EKU/BasicConstraints và hạn dùng |
| Ephemeral test CA generated in JUnit | Isolation, không commit keys | Cần thư viện tạo cert phù hợp, có overhead init |
| External dev CA (mkcert/enterprise test CA) | Tích hợp môi trường phát triển | Nguy cơ CA tồn tại ngoài scope test hoặc bị tin toàn OS/JVM |
| Public CA certificate cho domain thật | TLS thật với public trust | Bị phụ thuộc network/DNS, rate limits và cert lifecycle production |

**Quan trọng:** Nếu bạn import trực tiếp một self-signed server leaf làm **trust anchor**, việc kiểm tra hết hạn và một số PKIX rules của trust anchor có thể có semantics khác với CA-signed leaf. Để kiểm chắc chắn **expired leaf, invalid EKU, missing intermediate hoặc rotation**, dùng **test CA + CA-signed leaf**, không chỉ self-signed leaf được trust trực tiếp.

## 7. Sinh chứng thư self-signed local bằng keytool

Đây là bộ bước **chạy trong thư mục tạm dành cho kiểm thử**, dùng JDK 17 `keytool`, không tác động file thật. Mật khẩu `changeit` trong ví dụ chỉ dùng **local disposable fixtures**, không dùng trong production/CI secret truyền qua command line. Trên shell thực, chạy từng lệnh trên một dòng để tránh khác biệt PowerShell/cmd/bash.

### 7.1. Tạo server keystore chứa private key và SAN

```bash
keytool -genkeypair -alias local-test-server -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 14 -dname "CN=localhost,OU=Testing,O=Example" -ext "SAN=dns:localhost,ip:127.0.0.1" -ext "EKU=serverAuth" -ext "KU=digitalSignature,keyEncipherment" -ext "BC=ca:false" -storetype PKCS12 -keystore tls-server.p12 -storepass changeit
```

Ý nghĩa:
- `-keyalg RSA -keysize 3072`: tạo keypair RSA test.
- `-validity 14`: hạn dùng ngắn để giảm rủi ro chứng thư test tồn tại lâu.
- `CN=localhost`: tên hiển thị, **không thay thế SAN** khi kiểm HTTPS.
- `SAN=dns:localhost,ip:127.0.0.1`: client có thể gọi `https://localhost` hoặc `https://127.0.0.1` theo SAN tương ứng.
- `EKU=serverAuth`: leaf dành cho TLS server, không dùng làm client cert.
- `KU` và `BC=ca:false`: key usage phù hợp và không phải CA certificate.
- `tls-server.p12` chứa **private key** — giữ bên server và không đưa vào client truststore.

### 7.2. Export public certificate từ server keystore

```bash
keytool -exportcert -rfc -alias local-test-server -keystore tls-server.p12 -storetype PKCS12 -storepass changeit -file tls-server.crt
```

`tls-server.crt` là public X.509 certificate; **không** chứa private key.

### 7.3. Tạo client truststore chỉ chứa public certificate

```bash
keytool -importcert -noprompt -alias trusted-local-test-server -file tls-server.crt -keystore tls-client-trust.p12 -storetype PKCS12 -storepass changeit
```

`-noprompt` chỉ dành cho test fixture đã xác định certificate chính xác. Trong production, **xác minh nguồn và SHA-256 fingerprint** trước khi import: nhập nhầm certificate của attacker vào truststore có nghĩa chấp nhận attacker. Không import chứng thư từ URL chưa kiểm chỉ để “sửa PKIX”.

### 7.4. Xem certificate/SAN/EKU và các entries

```bash
keytool -list -v -storetype PKCS12 -keystore tls-server.p12 -storepass changeit
keytool -list -v -storetype PKCS12 -keystore tls-client-trust.p12 -storepass changeit
keytool -printcert -v -file tls-server.crt
```

Kỳ vọng:
- Server keystore: alias `local-test-server`, **PrivateKeyEntry**, certificate có SAN `localhost`/`127.0.0.1`.
- Client truststore: alias `trusted-local-test-server`, **trustedCertEntry**, **không có private key**.
- SHA-256 fingerprint trong server certificate và trusted entry là cùng chứng thư.
- Client truststore không tự có public CA roots trừ khi chủ động thêm (đó là isolation mong muốn của ví dụ).

### 7.5. Không commit private key hoặc certificate dùng lại lâu dài

Dù password chỉ là `changeit`, `tls-server.p12` chứa private key và cần được tạo trong temp directory, không đưa vào repository. Với test fixtures được commit vì lý do học tập, chỉ được dùng **public cert đã được phê duyệt**, tuyệt đối không commit private key hoặc CA key. Trong CI, generate per-run và cleanup đúng. Test CA giả định có thể cấp cert cho mọi hostname nếu key bị lộ — không cài nó vào Windows/macOS system root store.

## 8. Sơ đồ tin cậy trong local test

```mermaid
flowchart TD
    CA["Local test certificate (public)"] --> TS["Client truststore PKCS12"]
    SK["Server keystore: private key + certificate"] --> HS["HTTPS test server"]
    TS --> TM["TrustManagerFactory"]
    TM --> C["Dedicated client SSLContext"]
    C --> HTTP["JDK HttpClient / Spring RestClient"]
    HTTP --> HS
    HS -. "Presents server certificate" .-> HTTP
    HTTP -. "Validates chain + SAN" .-> TS
```

Nếu dùng test CA ký leaf thay vì trust leaf trực tiếp, sơ đồ thay `CA` bằng public test CA và server chứa leaf+chain signed. Truststore bảo đảm client biết **ai được tin**, còn URL `localhost` và SAN quyết định **server nào đúng danh tính**.

## 9. Truststore không tự thay hostname verification

Ví dụ certificate chỉ có `SAN=DNS:localhost`. Client gọi `https://127.0.0.1:port` thì **có thể** tìm được đường TCP tới cùng máy, nhưng tên trong URL là IP, phải so với SAN kiểu `IP:127.0.0.1`, **không** tự dựa vào `CN=localhost` hoặc DNS mapping.

Những trường hợp cần test riêng:

| URL được gọi | SAN của server | Dự kiến |
|---|---|---|
| `https://localhost:port` | `DNS:localhost` | PASS nếu trust hợp lệ |
| `https://127.0.0.1:port` | `IP:127.0.0.1` | PASS nếu trust hợp lệ |
| `https://127.0.0.1:port` | chỉ `DNS:localhost` | **FAIL hostname** |
| `https://localhost:port` | chỉ `DNS:wrong.test.invalid` | **FAIL hostname** |
| `https://wrong.test.invalid` | `DNS:localhost` | FAIL hostname, nếu DNS tới server; nếu DNS không resolve sẽ là DNS failure |
| URL đúng SAN | cert không trong truststore | **FAIL trust** |
| URL đúng SAN, CA được tin | expired CA-signed leaf | **FAIL validity** khi PKIX checks phù hợp |

Không sửa lỗi hostname bằng cách thêm `-Djdk.internal.httpclient.disableHostnameVerification=true` hoặc custom `HostnameVerifier=(h,s)->true`. Cách đúng là cấp certificate đúng SAN hoặc gọi bằng hostname đã được chứng thư cho phép.

## 10. Vì sao trustAll và InsecureTrustManagerFactory không phải giải pháp test?

Các chống mẫu thường gặp:

```java
// KHÔNG DÙNG:
// X509TrustManager với checkServerTrusted() rỗng.
// (host, session) -> true.
// Netty InsecureTrustManagerFactory.INSTANCE.
// tắt endpoint identification algorithm / hostname verification.
// setDefaultSSLSocketFactory() globally với trust-all context.
```

Những cách này không chỉ “cho phép self-signed test certificate” mà còn **vô hiệu hóa kiểm tra quan trọng**. Một test sử dụng trust-all sẽ **PASS cả với cert/hostname sai**; sự thất bại của negative tests là bằng chứng trực tiếp của anti-pattern.

### 10.1. Local test certificate phải là trust anchor **có giới hạn**

Thay vì chấp nhận mọi cert:
- Chỉ trust **đúng public test certificate** hoặc **test CA**.
- Scope trust tới đúng HTTP client đang kiểm.
- Ràng buộc hostname bằng SAN và approved destination.
- Dùng short-lived certificate, ephemeral keys, temp stores và cleanup.
- Có negative test tới server với certificate lạ, chứng minh client từ chối.
- Nếu cần dùng cả public roots, thiết kế rõ merge rules/truststore inventory; không tự thêm CA test vào mọi JVM clients.

**Bài kiểm thử TLS có giá trị khi test thất bại đúng lý do**, chứ không phải chỉ khi chạy được HTTPS 200.

## 11. Java 17: nạp PKCS12 truststore vào TrustManagerFactory

Một truststore **không tự áp dụng** vào HTTP client chỉ vì file tồn tại. Cần nạp qua `KeyStore`, biến trust anchors thành `TrustManager`, rồi cấp cho `SSLContext`.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class TestTlsContexts {

    private TestTlsContexts() {}

    public static SSLContext clientContext(
            Path truststoreFile,
            char[] password) throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");

        try (InputStream in =
                Files.newInputStream(truststoreFile)) {
            truststore.load(in, password);
        }

        TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

        trustManagers.init(truststore);

        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(
            null, // Không có client certificate cho TLS một chiều.
            trustManagers.getTrustManagers(),
            new SecureRandom());

        return ssl;
    }
}
```

**Vì sao đúng:**
- `getInstance("PKCS12")` khớp định dạng file đã tạo.
- `truststore.load(in, password)` đọc trusted certificate entries.
- `TrustManagerFactory.init(truststore)` chỉ dùng nguồn trust **được cung cấp**, không tự merge toàn bộ JVM roots trong ví dụ này.
- `SSLContext.init(null, trustManagers, random)` đặt trust policy cho **SSLContext cụ thể**.
- Không có bất kỳ `X509TrustManager` nào chấp nhận mọi certificate.
- Không gọi `SSLContext.setDefault(...)`.
- Không dùng `System.setProperty("javax.net.ssl.trustStore", ...)` nên ít ảnh hưởng tests khác.

**Lưu ý:** `SSLContext.getInstance("TLS")` chọn protocol context có negotiation phù hợp provider/JDK; không mặc định rằng mọi TLS version đều được phép. Khi test TLS 1.2/1.3 policy, cấu hình enabledProtocols/ciphers ở HTTP client/server theo mục tiêu và assert negotiated protocol.

### 11.1. Nếu file không tồn tại hoặc password sai

Đừng catch `IOException`/`UnrecoverableKeyException` rồi **fallback sang trust-all** hoặc default context. Khởi tạo client test nên **fail fast** và báo:
- Truststore path chưa được mount/không thuộc test sandbox.
- PKCS12 type/password không khớp.
- File chứa entry sai hoặc không có trusted certificate.
- Alias/fingerprint sai.
- CI secret/config environment thiếu.

Không đưa password/private keys vào exception logs hoặc test failure attachments.

### 11.2. Truststore chỉ chứa cert cho test server có hệ quả rõ

Client dùng truststore `test-local-server` có thể **không kết nối được** tới `https://www.example.org` vì public CA roots không nằm trong store. Đây có thể là tính năng mong muốn của isolation. Đừng “fix” bằng cách trust-all; nếu workflow cần cả public CAs và private test CA, phải thiết kế composite trust material phù hợp và test riêng, không tự giả định JDK sẽ merge mặc định.

## 12. Java 17 HttpClient: gắn SSLContext riêng mà vẫn xác minh hostname

`java.net.http.HttpClient.Builder` hỗ trợ `sslContext(SSLContext)`. Sử dụng context từ mục 11 cho **một** client test:

```java
import java.net.http.HttpClient;
import java.time.Duration;

SSLContext testContext =
    TestTlsContexts.clientContext(
        Path.of("tls-client-trust.p12"),
        "changeit".toCharArray());

HttpClient testHttpClient = HttpClient.newBuilder()
    .sslContext(testContext)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

**Quan trọng:** `sslContext` thiết lập **trust**. JDK HttpClient HTTPS vẫn phải thực hiện **hostname/endpoint identification** phù hợp. Đừng set JVM internal hostname-verification disable flag hoặc cấu hình `SSLParameters` để bỏ kiểm tra SAN.

### 12.1. Thực thi một GET thử nghiệm

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

URI base = URI.create(
    "https://127.0.0.1:8443");

HttpRequest request = HttpRequest.newBuilder(
        base.resolve("/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> result = testHttpClient.send(
    request,
    HttpResponse.BodyHandlers.ofString());

if (result.statusCode() != 200
        || !result.body().equals("healthy")) {
    throw new AssertionError(
        "Unexpected HTTPS response");
}
```

Port 8443 chỉ minh họa; integration tests nên dùng **port 0** để server lấy random free port, rồi xây URI từ port thực. Địa chỉ `127.0.0.1` phù hợp chứng thư `SAN=IP:127.0.0.1` của mục 7. Nếu gọi `localhost`, cần `SAN=DNS:localhost` tương ứng.

### 12.2. Dùng bản khác của same HttpClient để chứng minh isolation

```java
HttpClient defaultClient = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpClient trustedTestClient = HttpClient.newBuilder()
    .sslContext(testContext)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Kỳ vọng trong môi trường test không có CA/cert này ở default roots:
- `trustedTestClient` tới test server → PASS.
- `defaultClient` tới test server → FAIL trust.
- `defaultClient` tới public certificate hợp lệ → hoạt động nếu network/policy cho phép.

**Negative test deterministic hơn:** thay `defaultClient` bằng client có truststore chứa **unrelated certificate**, tránh trường hợp laptop/CI đã cài test CA vào system trust roots.

## 13. Dựng HTTPS test server bằng JDK HttpsServer

Không cần production server hoặc public Internet. Java 17 cung cấp `com.sun.net.httpserver.HttpsServer` trong module `jdk.httpserver` để dựng server trong một JUnit integration test.

### 13.1. SSLContext phía server dùng KeyManagerFactory

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

static SSLContext serverContext(
        Path serverKeystore,
        char[] password) throws Exception {

    KeyStore keys = KeyStore.getInstance("PKCS12");

    try (InputStream in =
            Files.newInputStream(serverKeystore)) {
        keys.load(in, password);
    }

    KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());

    kmf.init(keys, password);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(), // Server private key + certificate.
        null,                 // No client auth in this one-way test.
        new SecureRandom());

    return ssl;
}
```

Nếu server thiếu `PrivateKeyEntry`, một file truststore chỉ chứa public cert **không thể** thay thế server keystore. Với mTLS cần thêm trust managers phía server, `setNeedClientAuth(true)` và client certificate; xem phần sau.

### 13.2. Mở HTTP handler ở random local port

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.io.OutputStream;

static HttpsServer startHttpsHealth(
        SSLContext sslContext) throws Exception {

    HttpsServer server = HttpsServer.create(
        new InetSocketAddress("127.0.0.1", 0),
        0);

    server.setHttpsConfigurator(
        new HttpsConfigurator(sslContext));

    server.createContext("/health", exchange -> {
        byte[] body =
            "healthy".getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");

        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream os =
                exchange.getResponseBody()) {
            os.write(body);
        }
    });

    server.start();
    return server;
}
```

Server bind `127.0.0.1` để chỉ listen loopback và nhận random port. Khi test kết thúc gọi `server.stop(0)` trong `finally`. **Không** bind `0.0.0.0` hoặc dùng một cổng cố định cho các JUnit tests chạy song song, nếu không có lý do rõ.

### 13.3. JUnit 5 integration test thành công

```java
@Test
void trustedTlsCertificateAndSanReturnHttp200()
        throws Exception {

    char[] password = "changeit".toCharArray();

    SSLContext serverSsl =
        serverContext(serverKeystorePath, password);

    SSLContext clientSsl =
        TestTlsContexts.clientContext(
            clientTruststorePath, password);

    HttpsServer server = startHttpsHealth(serverSsl);

    try {
        URI endpoint = URI.create(
            "https://127.0.0.1:"
            + server.getAddress().getPort()
            + "/health");

        HttpClient client = HttpClient.newBuilder()
            .sslContext(clientSsl)
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest
            .newBuilder(endpoint)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(
                request,
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("healthy", response.body());

    } finally {
        server.stop(0);
    }
}
```

`serverKeystorePath` và `clientTruststorePath` là `Path` được test fixture chuẩn bị trong temporary directory. Đoạn code minh họa một method trong JUnit class, cần imports/JUnit dependency/fixture initialization. Các đối tượng `HttpClient` trong Java 17 chưa có general `close()` API; đừng viết `try (HttpClient c = ...)` trừ khi runtime phiên bản khác có hỗ trợ. Dùng server stop và kết thúc test scope; quản lý executor resources nếu đã tạo custom executors.

### 13.4. Positive test phải kiểm đúng cả transport

Khi request thành công, nên assert thêm:
- Request tới **HTTPS** URL, không fall back `http://`.
- Server handler ghi nhận đúng một `GET /health`.
- Response payload đúng, không chỉ status.
- Truststore chứa expected certificate fingerprint.
- Không có JVM-wide trust property bị set trong test.
- Không có insecure trust manager/hostname bypass trong client.
- Test CA/certificate của partner khác không được tin nhầm.

## 14. Negative TLS tests trên đúng HTTPS server

Bài test TLS có giá trị khi **cố ý tạo certificate sai và xác nhận client từ chối**.

### 14.1. Server cert không nằm trong truststore

Tạo hai server cert độc lập, A và B. Nạp truststore **chỉ có A** rồi gọi HTTPS server dùng private key/cert B.

```java
SSLContext wrongTrust =
    TestTlsContexts.clientContext(
        truststoreContainingOnlyCertA, password);

HttpClient client = HttpClient.newBuilder()
    .sslContext(wrongTrust)
    .build();

IOException error = assertThrows(
    IOException.class,
    () -> client.send(
        requestToServerB,
        HttpResponse.BodyHandlers.ofString()));

assertTrue(hasTlsExceptionInCauseChain(error));
```

`hasTlsExceptionInCauseChain` là test helper tìm `SSLException`/`SSLHandshakeException` trong cause chain, không so khớp exception text cố định. Server B phải có SAN đúng URL để cô lập nguyên nhân trust. Nếu request trước hết ở DNS/connect timeout, negative test không chứng minh lỗi PKIX.

### 14.2. Hostname mismatch dù certificate được trust

Tạo cert C có **chỉ `SAN=DNS:localhost`**, trust đúng C trong client. Server bind `127.0.0.1`. Gọi URL `https://127.0.0.1:<port>`:

- Certificate chain được trust.
- Hostname `127.0.0.1` **không có SAN kiểu IP**.
- HTTPS request phải FAIL do endpoint identification.

Sau đó gọi `https://localhost:<port>` chỉ nếu socket bind/resolution cho phép; muốn tránh IPv4/IPv6 flakiness, hãy dùng hostname mapping/bind fixtures được kiểm rõ hoặc test separate SAN/endpoint fixtures. Không sửa test bằng cách tắt hostname verification.

### 14.3. Expired certificate / not-yet-valid certificate

Dùng **test CA ký leaf server** có `NotBefore/NotAfter` đặt ngoài current time. Client trust **CA**, không import leaf trực tiếp làm trust anchor. Test:
- Expired server leaf → fail.
- Leaf chưa đến NotBefore → fail.
- Server certificate valid within test clock → pass.

Không chỉ tin một self-signed leaf trực tiếp rồi assert rằng JSSE chắc chắn kiểm NotAfter trên trust anchor: PKIX trust anchors có special semantics. Dùng certificate generator kiểm soát timestamp (ví dụ Bouncy Castle hoặc openssl/keytool với giới hạn version phù hợp) để tránh test flakiness do “ngày hôm nay”.

### 14.4. Không lấy HTTP status để assert TLS fail

`ClientHttpResponse`/`ClientResponse` không tồn tại khi handshake fail. Với Spring:
- Blocking RestClient có thể bọc nguyên nhân SSL vào `ResourceAccessException`.
- Reactive WebClient thường bọc vào `WebClientRequestException`, cause là SSLException/CertificateException.
- JDK HttpClient có thể ném `SSLHandshakeException`/`IOException`.

Assert type phù hợp layer và cause chain. **Không** dùng `assertEquals(503, ex.getStatusCode())` khi chưa có HTTP response.

## 15. Spring RestClient sử dụng JDK client có test SSLContext riêng

Spring Framework 6.2 `JdkClientHttpRequestFactory` nhận một `java.net.http.HttpClient` đã cấu hình. Nhờ đó RestClient test dùng **cùng SSLContext xác minh thực sự** như JDK.

```java
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SSLContext ssl =
    TestTlsContexts.clientContext(
        clientTruststorePath, password);

HttpClient transport = HttpClient.newBuilder()
    .sslContext(ssl)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

JdkClientHttpRequestFactory factory =
    new JdkClientHttpRequestFactory(transport);

RestClient client = RestClient.builder()
    .requestFactory(factory)
    .baseUrl(httpsServerBaseUrl)
    .build();

String payload = client.get()
    .uri("/health")
    .retrieve()
    .body(String.class);

assertEquals("healthy", payload);
```

`clientTruststorePath`, `password` và `httpsServerBaseUrl` được test fixture cung cấp, có thể lấy từ server random port. Việc thêm `RestClient` không bỏ certificate validation của JDK. Đừng chỉ thêm request interceptor set `Host`/`Authorization` rồi cho rằng đó là TLS config.

### 15.1. Negative RestClient test

```java
ResourceAccessException exception = assertThrows(
    ResourceAccessException.class,
    () -> wrongTrustRestClient.get()
        .uri("/health")
        .retrieve()
        .body(String.class));

assertTrue(
    hasTlsExceptionInCauseChain(exception));
```

`wrongTrustRestClient` dùng cùng server nhưng truststore khác, chưa chứa server certificate/CA. Nếu Spring backend khác (Apache/Jetty), wrapped exception type có thể khác; test integration nên xác nhận transport đang dùng đúng request factory và assert meaningful TLS cause, không message.

### 15.2. Error handling và retry

Đừng đưa `SSLHandshakeException` vào generic transient retry policy cho HTTP GET rồi gửi cùng một bad cert mười lần. Đây thường là cấu hình/certificate issue và cần fail fast/alert (trừ certificate rotation/network-handshake transient đã được phân loại kỹ). `retrieve().onStatus(...)` chỉ xử lý HTTP status, không giải quyết PKIX failure.

### 15.3. Bảo toàn request factory khi thêm TLS

Nếu RestClient trước đó dùng Apache HttpClient pooling, thay sang `JdkClientHttpRequestFactory` có thể làm khác:
- Connection reuse/pooling behavior.
- Proxy/redirect strategy.
- Connect/response timeout semantics.
- HTTP/2 negotiation.
- Metrics và transport hooks.

Trong test dùng JDK factory có chủ đích. Với production sử dụng Apache, nên test trên **chính production transport backend** với test truststore thay vì kết luận JDK test pass bảo đảm Apache TLS setup đúng.

## 16. Spring Boot 3.5 SSL bundles: cấu hình truststore rõ ràng

Spring Boot 3.5.x có `spring.ssl.bundle.jks`, đặt tên một SSL bundle chứa trust material. Ví dụ file **application-test.yml**, dùng một test-only truststore từ resource mount:

```yaml
spring:
  ssl:
    bundle:
      jks:
        local-partner:
          truststore:
            location: "file:/run/test-certs/tls-client-trust.p12"
            password: "changeit"
            type: "PKCS12"
```

Đường dẫn `file:/run/test-certs` là **ví dụ Linux/CI test workspace**, không tồn tại mặc định trên Windows. Với JUnit `@TempDir`, dynamic test properties có thể trỏ tới `Path.toUri().toString()` của file đã tạo; không hardcode đường dẫn Linux nếu chạy Windows. Mật khẩu `changeit` cũng chỉ dùng cho ephemeral fixture, không đưa secret production vào source code.

### 16.1. RestClientSsl từ named bundle

```java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;

@Bean
RestClient localPartnerClient(
        RestClient.Builder builder,
        RestClientSsl ssl) {

    return builder.clone()
        .baseUrl(localHttpsTestServerUrl)
        .apply(ssl.fromBundle("local-partner"))
        .build();
}
```

`localHttpsTestServerUrl` có thể lấy từ `@DynamicPropertySource`/test configuration cho random port. Spring Boot **3.5** package `org.springframework.boot.autoconfigure.web.client.RestClientSsl`. Ở các versions mới hơn (Spring Boot 4), package đã thay; kiểm tài liệu đúng version.

**Lưu ý quan trọng từ Javadoc Spring Boot:** `apply(ssl.fromBundle(...))` có thể **thay `ClientHttpRequestFactory` đã cấu hình trước**, chỉ giữ những settings được hỗ trợ qua factory settings. Khi cần pooling/proxy/timeouts tùy chỉnh ngoài SSL, dùng `ClientHttpRequestFactoryBuilder` phù hợp hoặc xây factory rõ ràng. Test SSL bundle phải kiểm luôn transport behavior đã chọn, không chỉ certificate pass.

### 16.2. SSL bundles không đồng nghĩa toàn JVM trust

Bundle được **apply vào một client**. Các clients khác không tự đổi truststore chỉ vì cấu hình bundle tồn tại, trừ khi ứng dụng áp nó vào chúng. Đây là cách isolation tốt cho test client và từng đối tác.

### 16.3. Giới hạn của classpath truststore

Một public truststore chứa **public cert** có thể lưu dưới `src/test/resources` với approval, nhưng nhiều dự án chọn ephemeral `@TempDir` vì:
- Giảm phụ thuộc certificate expiry.
- Cho phép parallel tests.
- Dễ tạo wrong CA/rotation fixtures.
- Không commit private key.
- Có thể chạy Windows/Linux/CI.

Không commit `server-keystore.p12` chứa private key chỉ để tiện test. Nếu test framework thật sự cần static fixtures, phải quản lý quyền và giới hạn sử dụng các test keys, không dùng lại ngoài test.

## 17. Spring WebClient dùng Spring Boot 3.5 WebClientSsl

Trong ứng dụng Spring Boot 3.5 có starter WebFlux/client, `WebClientSsl` áp truststore bundle cho builder:

```java
import org.springframework.boot.autoconfigure.web.reactive.function.client.WebClientSsl;

@Bean
WebClient localPartnerWebClient(
        WebClient.Builder builder,
        WebClientSsl ssl) {

    return builder.clone()
        .baseUrl(localHttpsTestServerUrl)
        .apply(ssl.fromBundle("local-partner"))
        .build();
}
```

Test:

```java
String body = localPartnerWebClient.get()
    .uri("/health")
    .retrieve()
    .bodyToMono(String.class)
    .block(Duration.ofSeconds(5));

assertEquals("healthy", body);
```

`block` **chỉ dùng trong JUnit test thread**, không gọi trong Reactor Netty event-loop. Sử dụng `StepVerifier` để kiểm reactive error signals khi cần; không bỏ kiểm cancellation/resource cleanup trong streaming tests.

### 17.1. WebClientSsl có thể thay connector

Theo Javadoc Boot 3.5, `apply(ssl.fromBundle(...))` có thể **thay `ClientHttpConnector` được cấu hình trước**. Nếu bạn đã cấu hình Reactor Netty connection pool, proxy, TLS handshake timeout hoặc observability connector, phải kiểm lại. Cách an toàn:
- Xây custom connector với SSL trust material và cấu hình pooling/proxy cùng một owner; hoặc
- Để SSL bundle tạo connector theo Boot conventions, rồi chỉ áp các settings được hỗ trợ;
- Integration-test cả TLS và connection/pool/timeout/proxy behavior trên client thực.

**Sai lầm phổ biến:** apply custom `clientConnector(nettyConfigured)` trước, sau đó `apply(ssl.fromBundle(...))` rồi tin rằng mọi custom transport settings vẫn còn.

## 18. WebClient không dùng Boot: Reactor Netty trust certificate PEM

Với WebClient Reactor Netty, có thể dùng Netty `SslContextBuilder.forClient().trustManager(File)` để trust **public server certificate PEM** đã export (`tls-server.crt`). Đây là cấu hình per-client, không phải `InsecureTrustManagerFactory`.

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

SslContext nettySsl = SslContextBuilder.forClient()
    .trustManager(testServerCertificatePem.toFile())
    .build();

HttpClient netty = HttpClient.create()
    .secure(spec -> spec.sslContext(nettySsl))
    .responseTimeout(Duration.ofSeconds(5));

WebClient client = WebClient.builder()
    .baseUrl(localHttpsTestServerUrl)
    .clientConnector(new ReactorClientHttpConnector(netty))
    .build();
```

`testServerCertificatePem` là `Path` tới certificate **public PEM**, không phải `tls-server.p12` chứa private key. Với test CA, `trustManager(caCertificatePem.toFile())` có thể trust CA, còn server phải trình leaf/chain phù hợp. Với HTTP/2/ALPN, cần SSL context/spec tương thích protocol, ví dụ Reactor Netty `Http2SslContextSpec`; mẫu này tập trung HTTPS HTTP/1.1.

### 18.1. Hostname verification trong Reactor Netty

Theo Reactor Netty 1.2+ API, `HttpClient.secure(Consumer<SslProvider.SslContextSpec>)` bật hostname verification theo đường cấu hình thông thường. **Nhưng** overload `secure(SslProvider)` nhận provider tự tạo **không mặc nhiên bật hostname verification**; khi dùng overload này phải cấu hình `HttpClientSecurityUtils.HOSTNAME_VERIFICATION_CONFIGURER`/endpoint identification như Javadoc hướng dẫn.

**Test bắt buộc:** trust đúng certificate nhưng gọi URL có hostname/SAN sai → phải FAIL. Test âm này phát hiện ngay nếu custom SSL provider đã vô tình bỏ hostname verification, ngay cả khi trusted certificate vẫn được kiểm.

### 18.2. Không dùng InsecureTrustManagerFactory.INSTANCE

`InsecureTrustManagerFactory` thuộc Netty test utilities và có thể chấp nhận mọi certificate. Nó không phải giải pháp đúng cho self-signed test HTTPS. Dùng trusted certificate/CA public đã được cấp đúng SAN qua `trustManager(File)` hoặc Spring Boot SSL bundle.

### 18.3. WebClient handshake failure không thành HTTP 500

Một `SSLHandshakeException` trong Reactor Netty có thể được bọc trong `WebClientRequestException`. Ví dụ `onErrorResume(WebClientResponseException.class, ...)` chỉ xử lý HTTP errors có response, **không** tự xử lý TLS handshake failure.

## 19. Tách truststore theo partner và theo test

Ví dụ service có ba outbound clients:

| Client | URL | Trust material | Có tin local test CA? |
|---|---|---|---|
| Test partner A | `https://localhost:random-port` | Chỉ cert/CA A | Có, chỉ A |
| Test partner B | `https://localhost:other-port` | Chỉ cert/CA B | Không tin A nếu CA/cert khác |
| Public external dependency | `https://public.example.invalid` | Default JVM public roots | Không tự thêm A/B |
| mTLS outbound to sandbox | `https://sandbox.partner.example.invalid` | Server CA trust + client keypair riêng | Chỉ đúng trust boundary |

### 19.1. Đừng đăng ký test truststore trong global production bean

Cấu hình test nên dùng `@TestConfiguration`, `@ActiveProfiles("test")`, conditional bean hoặc dependency injection rõ ràng. Nếu `Spring Boot auto-configuration` bắt đầu scan test settings ở production, đó là lỗi scope. Không dùng property name generic `test.trust-all=true` để điều khiển TLS trong prod.

### 19.2. Fixture rotation và test parallelization

- Mỗi test suite có temp dir/unique alias và random port.
- Có thể reuse ephemeral cert trong **một test class** để giảm CPU, nhưng không cho các test song song mutate cùng truststore file.
- Khi rotation test, tạo SSLContexts/HTTP clients khác nhau thay vì kỳ vọng SSLContext đã tạo tự reload file.
- Khi cần xác nhận cơ chế live reload, thiết kế test riêng cho bundle/file watcher/transport lifecycle của phiên bản đang dùng.
- Không dùng cùng private test CA ở mọi CI branch nếu có thể tạo riêng, tránh trust rộng không cần thiết.

## 20. Truststore password, secret material và file permissions

**PKCS12 truststore có thể chỉ chứa public certificates**, nên mật khẩu store có tính chất khác private key password. Nhưng vẫn cần bảo vệ **tính toàn vẹn trust material**: attacker đổi CA trong file truststore có thể khiến client tin server giả mạo.

- Server private key/CA signing key phải được bảo vệ thật sự; không gửi cho client.
- Truststore chỉ chứa public cert có thể được versioned/audited theo policy, nhưng không chấp nhận tự động certificate do mạng cung cấp.
- Trong CI, password/paths từ secret/config provider; không in command-line credentials thật vào logs.
- Không commit production truststore/credentials cùng source code.
- Giới hạn quyền ghi vào temp certs; dọn sau test; không dùng test CA như OS root.
- Validate expected certificate SHA-256 fingerprint/alias trước khi khởi tạo.
- Khi đổi certificate ở partner production, cần kế hoạch rotation/CA trust transition, không thay mọi cert bừa.
- Nếu dùng `KeyStore.load(..., password)` sai, khởi tạo fail; đừng fallback insecure.

**Không dùng test-only trust anchor để thiết lập outbound trust cho toàn service** nếu các production HTTPS dependencies cần public CAs hoặc policies khác.

## 21. Khi cần kiểm PKIX thực sự: tạo test CA và leaf được ký

Self-signed leaf tin trực tiếp ở mục 7 phù hợp smoke test nhưng **chưa đủ** để kiểm đầy đủ chain, expiry của leaf, issuer hoặc certificate rotation. Mô hình gần production hơn:

```text
Test Root CA (private key kept only by fixture generator)
  |
  +-- sign server leaf S1 (SAN localhost, EKU serverAuth)
  |
  +-- sign server leaf S2 (SAN localhost, EKU serverAuth)
  |
  +-- sign client leaf C1 (EKU clientAuth, for mTLS)
Client truststore = trusted Root CA public certificate only
HTTPS server keystore = S1 or S2 private key + certificate chain
```

Client tin **CA**, không nhất thiết phải import từng leaf. Server đổi từ S1 sang S2 mà vẫn được CA tin có thể không phải sửa truststore. Nhưng đổi CA hoàn toàn khác cần trust transition plan.

### 21.1. OpenSSL 3.x: tạo một test CA cục bộ

Các lệnh dưới đây là ví dụ **chạy từng lệnh trong temp test directory**, không được chạy trên production machine để tạo CA dùng dài hạn. Có thể dùng một library X.509 test fixture thay vì shell khi viết JUnit tests portable.

```bash
openssl req -x509 -newkey rsa:3072 -noenc -sha256 -days 7 -keyout test-ca.key -out test-ca.crt -subj "/CN=Local Integration Test CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -new -newkey rsa:3072 -noenc -keyout test-server.key -out test-server.csr -subj "/CN=localhost"
```

`test-ca.key` là **private CA signing key**; `test-server.key` là private server key. `-noenc` nghĩa private keys chưa mã hóa tại rest, **chỉ chấp nhận trong sandbox tạm có quyền truy cập giới hạn và cleanup**. Trong CI shared runners, cân nhắc encrypt/ephemeral memory-backed fixture hoặc test library, không xuất các khóa này thành artifact. CA cert `test-ca.crt` là **public**.

### 21.2. Khai báo leaf extensions trong file test-server.ext

```ini
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:localhost, IP:127.0.0.1
```

File trên là **nội dung ví dụ để tạo fixture trong thư mục tạm**, không phải yêu cầu worker tạo file ngoài hai file được giao. Chú ý: SAN có trong CSR không luôn được tự copy khi CA ký; hãy thêm extensions ở **bước ký** và kiểm certificate output thật.

### 21.3. Ký server leaf và xuất PKCS12 keystore

```bash
openssl x509 -req -in test-server.csr -CA test-ca.crt -CAkey test-ca.key -CAcreateserial -out test-server.crt -days 7 -sha256 -extfile test-server.ext

openssl pkcs12 -export -out signed-server.p12 -inkey test-server.key -in test-server.crt -certfile test-ca.crt -name test-server -passout pass:changeit
```

Kiểm certificate và SAN:
```bash
openssl x509 -in test-server.crt -noout -text
openssl verify -CAfile test-ca.crt -purpose sslserver test-server.crt
```

Trong output certificate phải có đúng SAN, `Extended Key Usage: TLS Web Server Authentication`, `Basic Constraints: CA:FALSE` và issuer là test CA. Kiểm mã lỗi/extension thật của OpenSSL. `openssl verify` kiểm PKIX chain theo OpenSSL policy, **không thay** end-to-end Java HTTPS hostname test.

### 21.4. Client trust **public CA**, không chứa CA private key

```bash
keytool -importcert -noprompt -alias local-test-ca -file test-ca.crt -keystore test-ca-trust.p12 -storetype PKCS12 -storepass changeit
```

Client dùng `test-ca-trust.p12`, server dùng `signed-server.p12`. Thử đổi server từ S1 sang S2 (cùng CA, cùng SAN) và xác minh client vẫn trust; negative test dùng S3 ký bởi một CA độc lập khác phải fail.

### 21.5. Không cài test CA lên OS/JVM global trust roots

Root CA ký được các server certificates khác, nên tin CA này ngoài scope test nguy hiểm hơn pin một leaf test. Không chạy `keytool -importcert ... -cacerts` hoặc cài `test-ca.crt` vào Windows/macOS trust store. Chỉ import vào **dedicated truststore của test client**.

## 22. Test certificate expiry và NotBefore đúng cách

Một TLS test về hạn dùng phải chủ động kiểm soát certificate validity:

- `notBefore` ở quá khứ, `notAfter` ở tương lai: PASS.
- `notAfter` ở quá khứ: FAIL với CA-signed leaf.
- `notBefore` ở tương lai: FAIL với CA-signed leaf.
- Validity rất gần boundary: tránh dùng cho test ổn định vì clock skew/CI timing.

### 22.1. Đặt khoảng thời gian rõ thay vì “ngày mai”

Đừng sinh cert hết hạn sau 1 ngày rồi để test sống qua tuần; cũng đừng assert cert “expired” bằng cách chờ thời gian thật. Dùng certificate fixture generator cho phép đặt `notBefore`/`notAfter` cụ thể và thời điểm kiểm có thể kiểm soát qua sandbox/PKIX implementation, hoặc generate relative to current time với khoảng cách an toàn (ví dụ notAfter từ hôm qua vs 30 ngày sau) và không dùng sleep.

**Quan trọng:** JDK JSSE dùng runtime/system clock trong PKIX validation thông thường; đổi `Clock` được inject vào business service **không tự đổi clock của JSSE**. Nếu cần time-travel test thực, dùng process/fixture/integration strategy có kiểm soát; không chỉnh đồng hồ CI host chung một cách tùy tiện.

### 22.2. Trust anchor expiry khác signed leaf expiry

Nếu đưa self-signed leaf trực tiếp vào truststore làm trusted anchor, bạn có thể không kiểm đúng các constraints mà test yêu cầu cho non-anchor certificate. Vì vậy negative expired test nên dùng **trusted root CA + expired leaf**, nơi PKIX path validation áp dụng cho leaf. Tách test “truststore không tin issuer” khỏi test “trusted issuer nhưng certificate hết hạn”.

## 23. Chuỗi intermediate CA và lỗi thiếu chứng thư

Production PKI thường có:

```text
Root CA (trusted by client)
   -> Intermediate CA (signed by root)
      -> Server leaf (signed by intermediate, SAN/EKU correct)
```

Khi server gửi TLS Certificate message, thông thường gửi **server leaf và intermediate(s) đủ để client build chain**; không nhất thiết gửi root. Client truststore chỉ cần đúng trusted root (hoặc trust anchor theo policy). Nếu server bỏ intermediate, JDK có thể không xây được path, ngay cả khi root đã được tin.

### 23.1. Negative tests

- Leaf đúng, root được trust, **thiếu intermediate** → kỳ vọng path building failure trong test fixture không có AIA cache/dynamic fetching.
- Leaf + đúng intermediate + root trusted → PASS.
- Intermediate ký sai leaf → FAIL.
- Untrusted root → FAIL.
- Cross-signed chain có nhiều paths → behavior tùy PKIX/provider/policy; cần test đúng target JVM.
- Intermediate hết hạn hoặc không có CA BasicConstraints → FAIL theo PKIX policy.

### 23.2. Vì sao không dựa vào AIA auto-download?

Một vài PKIX implementations/configurations có thể lấy intermediate từ AIA URL hoặc certificate cache; điều này khiến test “thiếu intermediate” không deterministic. Với test chắc chắn:
- Dùng private test CA offline, không publish AIA HTTP.
- Không reuse global cert caches/JSSE state ngoài fixture.
- Kiểm server thật đã gửi chain nào bằng test TLS endpoint.
- Assert cụ thể thiếu intermediate khi CA/certs được tạo có kontrollable chain, không dùng public Internet.

**Không viết test mặc định kỳ vọng “JDK chắc chắn tự tải intermediate”**; không có bảo đảm chung cho mọi runtime/network policy.

## 24. Test certificate rotation: thay leaf khi vẫn cùng CA

Một thao tác rotation hợp lệ:
1. Client ban đầu trust test CA R1.
2. Server trình leaf S1 signed bởi R1, SAN đúng → PASS.
3. Đổi server sang leaf S2 signed bởi R1, SAN đúng → PASS khi tạo kết nối TLS mới.
4. Đổi server sang leaf signed bởi R2 mà client chỉ trust R1 → FAIL.
5. Đưa R2 vào client trust bundle mới (theo policy), tạo **new client/SSLContext**, thử lại → PASS.
6. Sau migration, loại R1 và xác minh S1/old CA bị từ chối.

### 24.1. Pooled connections có thể che rotation

Nếu client có existing TLS connection từ trước, nó có thể reuse connection mà **không handshake lại**. Test rotation mà chỉ gọi hai HTTP GET liên tiếp trên keep-alive có thể báo PASS dù client chưa hề nhận chứng thư mới.

Để kiểm certificate transition:
- Restart HTTPS test server và/hoặc tạo connector/client/connection pool mới.
- Đảm bảo một handshake mới thật sự xảy ra.
- Giữ HTTPS URL/hostname như cũ.
- Assert leaf fingerprint/issuer thay đổi và đúng policy.
- Kiểm cả connections đang tồn tại trong production để có drain/reconnect plan.

Không kết luận `SSLContext` đã tự reload truststore vì file trên disk đổi. Một `TrustManagerFactory` đã init từ PKCS12 thông thường **không tự theo dõi file thay đổi**.

### 24.2. Trust transition hai CA

Trong thời gian rotation, client có thể trust cả R1 và R2 trong một **được kiểm soát** truststore; sau khi mọi server đã dùng cert R2, xóa R1. Điều này tăng temporary trust surface, nên phải có expiration/rollback/removal plan, owner và audit. Không tự thêm mọi cert lỗi vào truststore để “chạy được”.

## 25. Negative trust test phải tách các nguyên nhân

Một lỗi HTTPS không đủ chứng minh chính sách nào đang hoạt động. Xây test suite mà **mỗi case chỉ phá một điều kiện**:

| Case | Chain/trust | SAN | EKU/KU | Time | Dự kiến |
|---|---|---|---|---|---|
| A | Đúng CA | Đúng | serverAuth | Trong hạn | PASS |
| B | CA khác | Đúng | serverAuth | Trong hạn | FAIL trust |
| C | Đúng CA | Sai hostname | serverAuth | Trong hạn | FAIL hostname |
| D | Đúng CA | Đúng | **clientAuth-only** | Trong hạn | FAIL server purpose |
| E | Đúng CA | Đúng | serverAuth | **Expired leaf** | FAIL validity |
| F | Đúng CA | Đúng | serverAuth | NotBefore tương lai | FAIL validity |
| G | Trusted root, missing intermediate | Đúng | serverAuth | Trong hạn | FAIL chain nếu không có AIA lookup |
| H | CA hợp lệ nhưng server private key không khớp cert | Đúng | serverAuth | Trong hạn | FAIL handshake/config |
| I | Truststore password sai | Đúng | serverAuth | Trong hạn | FAIL client init (trước HTTP) |
| J | Server trả HTTP 401 | Đúng | serverAuth | Trong hạn | TLS PASS, HTTP 401 |

### 25.1. Một negative test không được PASS vì lý do khác

Ví dụ test `wrong hostname` có truststore rỗng. Request fail do CA untrusted, **không chứng minh hostname verification đang bật**. Đảm bảo chain trusted trong hostname case, đồng thời kiểm SAN mismatch và TLS cause. Tương tự, `expired leaf` case phải có correct SAN/CA/EKU để cô lập validity.

### 25.2. Đừng chỉ so exception.getMessage()

Exception messages khác nhau giữa Oracle/OpenJDK distributions, TLS provider, JDK patch level, Netty OpenSSL/JDK backend và Spring wrappers. Đọc cause chain, phân loại `SSLHandshakeException`/`CertificateException`/`SSLPeerUnverifiedException` khi có; đối chiếu server handler hit count, không phụ thuộc chuỗi `PKIX path building failed` nguyên vẹn.

## 26. mTLS: truststore server và keystore client là hai hướng độc lập

Trong HTTPS một chiều:
- Server chứng minh identity bằng **server certificate + private key**.
- Client kiểm nó bằng **client truststore**.

Trong **mutual TLS**:
- Server vẫn làm như trên.
- Client trình **client certificate + private key**, khi server gửi yêu cầu certificate.
- Server kiểm client cert bằng **server truststore** và certificate policy.
- Application có thể kiểm thêm mapping client certificate identity sang service principal/roles.

```mermaid
sequenceDiagram
    participant C as Outbound HTTP client
    participant S as Partner HTTPS server
    C->>S: TLS ClientHello
    S-->>C: Server certificate (serverAuth)
    Note over C: Trust server CA + SAN
    S-->>C: CertificateRequest (client certificate required)
    C->>S: Client certificate (clientAuth) + proof of private key
    Note over S: Trust client CA + client certificate policy
    alt Both validation directions pass
        C->>S: HTTPS request
        S-->>C: HTTP response
    else Server or client certificate invalid
        C--xS: TLS failure
    end
```

### 26.1. Keystore/truststore roles trong mTLS

| Vật liệu | Client | Server |
|---|---|---|
| Server private key | **Không** | Server keystore |
| Server leaf/chain | Nhận khi handshake | Server keystore |
| CA tin server | **Client truststore** | Không liên quan client auth |
| Client private key | **Client keystore** | Không |
| Client leaf/chain | Gửi khi được yêu cầu | Nhận và validate |
| CA tin client | Không liên quan server auth | **Server truststore** |

Không cho cả server và client dùng chung một private keypair vì “chỉ là test” nếu mục tiêu là kiểm mTLS: nó che nhầm direction/trust decisions. Dùng **hai cert khác nhau**, với EKU `serverAuth` và `clientAuth` tương ứng.

## 27. Java JSSE: tạo SSLContext client có key material cho mTLS

Một SSLContext cho client mTLS cần **cả KeyManagers và TrustManagers**:

```java
static SSLContext mutualTlsClientContext(
        Path clientKeystoreFile,
        char[] clientKeyPassword,
        Path serverCaTruststoreFile,
        char[] truststorePassword) throws Exception {

    KeyStore clientKeys = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(clientKeystoreFile)) {
        clientKeys.load(in, clientKeyPassword);
    }

    KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(clientKeys, clientKeyPassword);

    KeyStore trust = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(serverCaTruststoreFile)) {
        trust.load(in, truststorePassword);
    }

    TrustManagerFactory tmf =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(trust);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(), // Client cert + private key.
        tmf.getTrustManagers(), // Trust server CA.
        new SecureRandom());

    return ssl;
}
```

**Giới hạn của mẫu:** cùng `clientKeyPassword` đang được dùng để mở PKCS12 store và khôi phục private key. Nếu store password và key password khác, tách thành hai đối số. Không nhận file path/password của user tùy ý; sử dụng test-only secret management và đúng certificate alias. Client certificate EKU phải phù hợp `clientAuth`; server truststore phải có CA/client cert tương ứng.

### 27.1. Gắn vào Java HttpClient hoặc Spring RestClient

```java
SSLContext mtls =
    mutualTlsClientContext(
        clientKeysP12,
        clientKeyPassword,
        serverTrustP12,
        trustPassword);

HttpClient secureClient = HttpClient.newBuilder()
    .sslContext(mtls)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient rest = RestClient.builder()
    .requestFactory(
        new JdkClientHttpRequestFactory(secureClient))
    .baseUrl(localMtlsServerUrl)
    .build();
```

Một JDK HttpClient có SSLContext chứa KeyManagers **không có nghĩa luôn gửi client cert**; server phải yêu cầu client auth, matching key type/issuer/signature algorithm và client cert phải hợp lệ.

### 27.2. Server HttpsServer buộc yêu cầu client certificate

Phía test server dùng SSLContext chứa **server KeyManagers và TrustManagers tin client CA**. `HttpsConfigurator` có thể yêu cầu client auth:

```java
server.setHttpsConfigurator(
    new HttpsConfigurator(serverMtlsContext) {
        @Override
        public void configure(HttpsParameters params) {
            SSLParameters sslParams =
                getSSLContext().getDefaultSSLParameters();

            sslParams.setNeedClientAuth(true);
            params.setSSLParameters(sslParams);
        }
    });
```

`serverMtlsContext` phải được `init(serverKeyManagers, serverTrustManagers, random)`, không phải serverContext một chiều ở mục 13 với trust managers null. Đây là JDK HttpsServer test fixture; trong production Spring/Tomcat/Netty phải cấu hình mTLS ở actual connector/server, không dựa mã test này.

**Không** đặt `setWantClientAuth(true)` nếu bài test cần “không có client cert phải FAIL”: `want` cho phép optional auth tùy TLS/server policy, còn `need` yêu cầu certificate.

## 28. Test matrix cho mutual TLS

| Case | Client trust server? | Client certificate | Server trust client CA? | Kỳ vọng |
|---|---|---|---|---|
| 1 | Có | Valid clientAuth leaf + private key | Có | TLS PASS, HTTP handler chạy |
| 2 | Có | Không có client cert | Có, server NEED | TLS FAIL/no authorized HTTP |
| 3 | Có | Cert ký bởi untrusted client CA | Không | TLS FAIL |
| 4 | Có | Client cert hết hạn (CA-signed) | Có | TLS FAIL |
| 5 | Có | Client cert EKU chỉ serverAuth | Có | FAIL client-purpose validation |
| 6 | **Không** | Client cert hợp lệ | Có | Client FAIL server authentication |
| 7 | Có | Client key không khớp cert | Có | KeyStore init hoặc handshake FAIL |
| 8 | Có | Client cert hợp lệ | Có | TLS PASS; application authorization vẫn có thể trả HTTP 403 |

### 28.1. Không nhầm TLS auth với app auth

mTLS server chấp nhận certificate client có thể map CN/SAN/SPIFFE ID sang một principal, rồi authorization layer kiểm scope. Một client cert **hợp lệ** nhưng không được phép gọi `POST /payments` phải nhận HTTP **403** (sau TLS) theo business security contract, không phải mọi denial đều là TLS handshake failure.

### 28.2. Certificate chain và private key phải khớp

Một client keystore có certificate public nhưng **không có private key**, hoặc key không khớp certificate, không thể chứng minh client identity trong TLS. Mẫu test cần phân biệt:
- Cấu hình key material thất bại khi load/key manager init.
- TLS handshake thất bại khi server không chấp nhận cert.
- HTTP response 403 khi TLS thành công nhưng business authorization từ chối.

### 28.3. mTLS với Reactor Netty/WebClient

Netty `SslContextBuilder.forClient()` có thể nhận `keyManager(File certChain, File privateKey)` cùng `trustManager(serverCaCert)` trong test, hoặc Spring Boot SSL bundle cấu hình cả keystore/truststore. Dù dùng API nào, server host SAN phải vẫn được kiểm; có **client certificate** không có nghĩa được bỏ server authentication.

## 29. Spring Boot SSL bundle cho mTLS

Spring Boot 3.5 SSL bundle có thể mang cả key material và trust material:

```yaml
spring:
  ssl:
    bundle:
      jks:
        mtls-sandbox:
          keystore:
            location: "file:/run/test-certs/client-identity.p12"
            password: "changeit"
            type: "PKCS12"
          key:
            alias: "client-identity"
          truststore:
            location: "file:/run/test-certs/server-ca-trust.p12"
            password: "changeit"
            type: "PKCS12"
```

Áp vào RestClient:

```java
return restClientBuilder.clone()
    .baseUrl(localMtlsServerUrl)
    .apply(restClientSsl.fromBundle("mtls-sandbox"))
    .build();
```

Áp vào WebClient:

```java
return webClientBuilder.clone()
    .baseUrl(localMtlsServerUrl)
    .apply(webClientSsl.fromBundle("mtls-sandbox"))
    .build();
```

Các bundle names/paths/password trong ví dụ là test-only. Nếu private key có password khác keystore password, cấu hình `key.password` theo supported Spring Boot version. Một SSL bundle áp cho **client** không tự chuyển server thành NEED-client-auth; đó là cấu hình riêng ở test HTTPS server. Kiểm `RestClientSsl`/`WebClientSsl` có thể thay request factory/connector.

## 30. Truststore, pinning và certificate rotation có mục tiêu khác nhau

| Chính sách | Tin gì? | Rotation |
|---|---|---|
| **Trust root CA** | Mọi leaf hợp lệ signed bởi root theo PKIX + SAN/purpose | Leaf renew dưới cùng root không cần sửa client |
| **Trust intermediate CA** | Chain có intermediate đó là anchor/trusted cert | Khi đổi intermediate cần đánh giá lại |
| **Trust self-signed leaf** | Đúng leaf cert được import (trust anchor) | Thường phải cập nhật khi leaf đổi |
| **Certificate pinning** (implementation-specific) | Public key/SPKI hoặc cert fingerprint theo policy | Có kế hoạch pin backup, overlap |
| **Default public trust roots** | Public CA set của JDK/OS/provider | CA lifecycle managed by runtime |
| **Trust-all** | Mọi cert, bất kể issuer/validity | Không có assurance; không dùng |

**Truststore riêng không tự là certificate pinning**: nếu trust một CA có thể ký nhiều leaf, bạn tin mọi server identity hợp lệ dưới CA ấy **trong phạm vi hostname verification**. Nếu test yêu cầu “chỉ chấp nhận đúng server leaf”, trust leaf trực tiếp hoặc dùng pinning triển khai đúng; nhưng với production rotation, pinning sai có thể gây outage. Đừng tự viết `X509TrustManager` “pin SHA-256 rồi return” mà quên PKIX/SAN/EKU; pinning phải **bổ sung**, không thay các kiểm tra cần thiết.

### 30.1. Kiểm TLS version/cipher policy

Bài kiểm thử có thể yêu cầu:
- TLS 1.2 và TLS 1.3 allowed theo contract.
- Không chấp nhận TLS 1.0/1.1.
- Server chỉ bật một cipher suite chưa được client hỗ trợ → handshake fail.
- Certificate algorithms/key sizes đáp ứng Java security policy.
- mTLS key types/signature schemes tương thích.

Các kết quả phụ thuộc JDK/security provider và cấu hình `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms`. Không hardcode một cipher quá yếu chỉ để test “server accepted”, và không tắt disabledAlgorithms globally. Test trên JDK image/version giống runtime target.

## 31. JUnit 5: fixture lifecycle cho HTTPS tests

Một HTTPS integration test không chỉ kiểm `HttpClient.send()`. Nó sở hữu:
- Test certificate generator hoặc pre-generated test-only fixtures đã được phê duyệt.
- Server keystore chứa private key + chain.
- Client truststore chứa public test certificate/CA.
- HTTPS server bind loopback `127.0.0.1`, random port 0.
- RestClient/WebClient bean có SSL context hoặc bundle **riêng**.
- Positive/negative assertions và cleanup.

### 31.1. Trình tự khởi tạo an toàn

```mermaid
flowchart TD
    A["JUnit test fixture start"] --> B["Create temp dir / generate certs"]
    B --> C["Verify certificate SAN, issuer, EKU"]
    C --> D["Create server keystore + client truststore"]
    D --> E["Start HTTPS server on loopback:0"]
    E --> F["Read actual server port"]
    F --> G["Build scoped SSLContext / application properties"]
    G --> H["Create HTTP client, verify success + negatives"]
    H --> I["Close responses and stop HTTPS server"]
    I --> J["Dispose connector resources and delete temp keys"]
```

### 31.2. @TempDir, BeforeAll và AfterAll

Có thể dùng `@TempDir` để tạo các fixtures trước test, `@BeforeAll` để chạy server setup và `@AfterAll` cleanup. Nếu dùng Spring `@SpringBootTest`, nhớ **ApplicationContext có thể khởi tạo trước `@BeforeAll`** trong một số lifecycle arrangements. Với SSL bundle cần file truststore ngay khi bean được tạo, phải cung cấp fixture **trước context startup** (static fixture setup/context initializer hoặc test-slice riêng), không đợi `@BeforeEach`.

### 31.3. Tránh cổng cố định

Không hardcode `8443` khi JUnit chạy song song. Bind `127.0.0.1:0`, lấy `server.getAddress().getPort()` rồi cung cấp URI vào client/gateway. Nếu tests khởi động server bằng hostname `localhost`, lưu ý một số OS resolve IPv6 `::1` trước, trong khi server chỉ listen IPv4. Chọn IP literal trong SAN phù hợp hoặc buộc giải quyết IPv4/IPv6 rõ để test không flaky.

### 31.4. Cleanup cả trên test failure

```java
HttpsServer server = startHttpsHealth(serverContext);

try {
    // Positive and negative HTTPS assertions.
} finally {
    server.stop(0);
}
```

Nếu tạo custom `ExecutorService` cho HttpsServer, `finally` phải shutdown executor nữa. Với Reactor Netty `ConnectionProvider` riêng, dispose theo lifecycle. Nếu dùng JDK HttpClient Java 17, không gọi `close()` vì API đó chưa có ở Java 17. Xóa temp private keys từ test sandbox; không upload chúng thành CI artifacts.

## 32. Spring Boot @DynamicPropertySource và SSL bundle từ @TempDir

Một test trong Spring Boot có thể cần trỏ bundle tới file temp được tạo lúc setup. Ý tưởng:

```java
@SpringBootTest
@ActiveProfiles("test")
class PartnerTlsIntegrationTest {

    // Fixture PHẢI tồn tại trước khi Spring context khởi tạo.
    private static final TlsFixture FIXTURE =
        TlsFixture.generateAndStart();

    @DynamicPropertySource
    static void tlsProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.ssl.bundle.jks.local-partner.truststore.location",
            () -> FIXTURE.truststorePath()
                .toUri().toString());

        registry.add(
            "spring.ssl.bundle.jks.local-partner.truststore.password",
            () -> FIXTURE.truststorePassword());

        registry.add(
            "spring.ssl.bundle.jks.local-partner.truststore.type",
            () -> "PKCS12");

        registry.add(
            "partner.base-url",
            () -> FIXTURE.baseUrl());
    }

    @AfterAll
    static void closeFixture() {
        FIXTURE.close();
    }
}
```

`TlsFixture` là **test-helper do ứng dụng xây dựng**, không phải Spring class; `generateAndStart` phải có startup/cleanup exception handling và thread-safe static initialization. `@DynamicPropertySource` là Spring Test mechanism; giá trị properties phải có trước khi `RestClientSsl.fromBundle("local-partner")` tạo client.

### 32.1. Nếu dùng Spring context cache

Spring Test có thể cache ApplicationContext giữa tests cùng configuration. Nếu test A và B dùng **cùng property names** nhưng hai test servers random ports khác nhau, cached context có thể giữ client URL/SSL bundle của test trước. Cần:
- Phân chia contexts hoặc fixtures phù hợp (ví dụ `@DirtiesContext` khi cần).
- Không cho nhiều tests thay global static fixture khi context còn sử dụng.
- Một context gắn đúng một truststore/certificate lifecycle.
- Không dùng mutable singleton builder property đến sau khi context đã tạo bean.
- Test cả trường hợp chạy song song và chạy riêng để phát hiện coupling.

### 32.2. Chọn @SpringBootTest hay unit test

| Dạng test | Dùng khi | Điều chứng minh |
|---|---|---|
| Unit test SSLContext loader | Truststore path/password/type | Load/initialize thành công hay fail |
| JDK HttpsServer + HttpClient | Real TLS handshake/SAN | End-to-end trust và HTTP |
| JDK HttpsServer + RestClient | Spring request factory | Correct SSL propagation |
| Spring Boot @SpringBootTest | SSL bundles/auto-configuration | Named bundle applies to actual bean |
| WebClient Reactor Netty HTTPS integration | Reactive connector, hostname | TLS + network + reactive handling |
| mTLS HttpsServer test | Client cert selection/server needClientAuth | Mutual authentication |
| Actual production HTTP backend test | Apache/OkHttp/Jetty transport | Pool/proxy/TLS settings đúng |
| Browser/postman manual | Troubleshooting | **Không thay automated negative TLS tests** |

## 33. Test double nào đủ để chứng minh TLS?

### 33.1. Mock HTTP client thường **không chạy TLS**

Ví dụ mock `RestClient` hoặc fake `ExchangeFunction` trả Mono 200:

```java
ExchangeFunction fake = request ->
    Mono.just(ClientResponse.create(HttpStatus.OK)
        .body("healthy")
        .build());
```

Test này có thể kiểm request mapping, filter và error handling, nhưng **không tạo TCP/TLS handshake**, không load truststore, không kiểm SAN/certificate chain. Vì vậy nó **không phải TLS test**, dù request URL string bắt đầu bằng `https://`.

### 33.2. Một HTTPS listener thật mới kiểm certificate

Muốn kiểm truststore:
- Start server thực qua HTTPS và certificate thật.
- Dùng client transport thực (JDK/Apache/Netty/OkHttp) tạo kết nối.
- Kiểm positive và negative certificate cases.
- Không thay TLS peer bằng mock servlet hoặc in-memory WebClient response.
- Đừng ẩn errors trong proxy fake được build bằng trust-all.

### 33.3. MockWebServer + okhttp-tls (một lựa chọn)

Với OkHttp MockWebServer 4.x và module `okhttp-tls` tương thích, có thể tạo ephemeral `HeldCertificate`/`HandshakeCertificates` không cần file keytool:

```java
HeldCertificate held = new HeldCertificate.Builder()
    .commonName("localhost")
    .addSubjectAlternativeName("localhost")
    .addSubjectAlternativeName("127.0.0.1")
    .build();

HandshakeCertificates serverTls =
    new HandshakeCertificates.Builder()
        .heldCertificate(held)
        .build();

HandshakeCertificates clientTls =
    new HandshakeCertificates.Builder()
        .addTrustedCertificate(held.certificate())
        .build();

MockWebServer server = new MockWebServer();
server.useHttps(
    serverTls.sslSocketFactory(), false);
server.enqueue(new MockResponse().setBody("healthy"));
server.start();

OkHttpClient http = new OkHttpClient.Builder()
    .sslSocketFactory(
        clientTls.sslSocketFactory(),
        clientTls.trustManager())
    .build();

// Gọi URL HTTPS của server, assert status/body;
// close Response và shutdown server trong finally.
```

Cần imports/dependencies của chính OkHttp 4.x/mockwebserver/okhttp-tls version; OkHttp 5 có module/API packaging cần kiểm lại. `HeldCertificate`/`HandshakeCertificates` là test utilities của OkHttp, không thay security review production. **Không** bỏ qua truyền `X509TrustManager` khi cấu hình `OkHttpClient.Builder.sslSocketFactory`; OkHttp cần trust manager đúng để certificate validation/chain checks.

### 33.4. Negative test phải tạo server cert thứ hai

Nếu test client được build bằng `clientTls` tin đúng cert A, server B trình cert signed bởi CA khác hoặc self-signed B và cùng SAN thì test phải fail. Với cùng cert nhưng SAN sai, cũng phải fail (trừ khi test đã vô tình tắt hostname verification). Đây là **canary test** giúp phát hiện trust-all bị đưa vào.

## 34. Kiểm thực tế trên Apache HttpClient 5 và OkHttp transports

Một ứng dụng có thể gọi Spring RestClient qua **Apache HttpClient 5 request factory**, còn test viết JDK HttpClient. JDK test pass **không chứng minh** Apache transport đã dùng đúng CA/truststore.

### 34.1. Apache HttpClient 5

Apache HC5 có TLS strategy/socket factory, connection manager và SSLContext configuration theo version. Đặt test truststore/`SSLContext` vào **chính builder của Apache HTTP backend** đang chạy; đừng lấy certificate và cấu hình một JDK HttpClient khác rồi assert production path đã được bảo vệ.

Khi chọn factory, kiểm:
- Pool manager vẫn có same connection limits.
- SSL strategy đúng hostname verifier.
- Proxy/redirect behavior unchanged.
- TLS handshake timeout/network timeouts đúng.
- Client cert key material (mTLS) chọn đúng alias.
- Failure của PKIX/SAN được propagate qua RestClient error wrapper.
- Không dùng `NoopHostnameVerifier` hoặc trust-all SSLContext.

Một số constructors/builders bị deprecated hoặc đổi giữa HC5 minor versions; tránh copy imports version 5.1 vào 5.5/5.6 mà không kiểm Javadoc.

### 34.2. OkHttp

OkHttp `OkHttpClient.Builder.sslSocketFactory(SSLSocketFactory, X509TrustManager)` là đường cấu hình SSL trên OkHttp 4/5 cho custom trust. `HostnameVerifier` mặc định phải được giữ, đừng gọi:

```java
// KHÔNG DÙNG:
builder.hostnameVerifier((hostname, session) -> true);
```

Test với `MockWebServer.useHttps`, một cert có SAN đúng và cert sai SAN. Test redirect sang domain khác cũng phải kiểm không leak `Authorization` nếu cùng HTTP client có OAuth/API key.

### 34.3. TLS context không phải universal plugin

Một `javax.net.ssl.SSLContext` có thể được dùng qua JSSE-based adapters, nhưng Netty native/OpenSSL có `io.netty.handler.ssl.SslContext` khác kiểu; Spring Boot SSL bundles có thể bridge theo supported connectors. **Không** giả định mọi transport chấp nhận cùng type hoặc cùng hostname verifier configuration. Kiểm được trên backend thực là mục tiêu của integration test.

## 35. Proxy, SNI và TLS interception trong bài test

Doanh nghiệp có thể gửi outbound HTTPS qua HTTP proxy:

```text
HTTP client
   → HTTP proxy CONNECT target:443
   → TLS handshake tới target server qua tunnel
   → encrypted HTTPS requests/responses
```

Nếu proxy chỉ tạo **CONNECT tunnel**, server TLS certificate vẫn thuộc origin target. Nếu proxy cấu hình **TLS interception/MITM hợp pháp trong môi trường nội bộ**, client sẽ thấy certificate được ký bởi corporate proxy CA (hoặc proxy tự cấp theo host) — truststore phải phản ánh security policy được phép.

### 35.1. Tránh nhầm proxy auth với TLS trust

- `HTTP 407 Proxy Authentication Required`: proxy không cho CONNECT; chưa hẳn là certificate issue.
- `PKIX path building failed` sau CONNECT: client không tin server/proxy interception cert.
- `SNI mismatch`: server chọn wrong virtual host certificate; SAN/hostname may fail.
- `DNS/proxy failure`: không có TLS handshake thành công.
- `Client certificate not requested/accepted`: mTLS policy trên endpoint cần kiểm.

### 35.2. Không tin proxy CA toàn JVM chỉ để một test pass

Với test, tạo **scoped truststore** cho đúng client/trust boundary. Nếu test bắt buộc đi qua enterprise proxy, phối hợp security owner; không tự import corporate proxy CA từ một HTTP response hoặc tắt certificate verification. Với local deterministic test, thường nên bypass proxy cho loopback `127.0.0.1` và kiểm proxy behavior trong test riêng.

### 35.3. SNI và hostname verification khác nhau

**SNI** trong ClientHello giúp server chọn certificate/vhost. **Hostname verification** ở client kiểm certificate đã nhận có khớp URL host không. Một SNI đúng không tự chứng minh SAN hợp lệ. Mặc định Reactor Netty/JDK có SNI behavior tùy hostname/IP; đừng thay hostname verifier bằng cách set SNI thủ công cho một hostname khác. Test vhost/SNI riêng khi endpoint thực yêu cầu.

## 36. HTTPS connection reuse, TLS session resumption và test isolation

Nếu test A dùng SSLContext tin CA A và test B dùng CA B nhưng cả hai reuse **cùng HTTP client/connection pool** do thiết kế sai, request B có thể chạy trên TLS connection đã được A mở trước đó. Cách kiểm trust chỉ qua response 200 có thể cho **false positive**.

### 36.1. Kiểm lại trust trên new connection

- Dùng client/connector/pool riêng cho từng trust policy.
- Khi đổi truststore, tạo client/SSLContext mới và force handshake mới.
- Đóng hoặc drain connections cũ khi thực hiện cert rotation.
- Kiểm hostname/SAN mismatch với một client fresh.
- Test HTTP/1.1 keep-alive và HTTP/2 multiplexing khi production dùng chúng.
- Không giả định một HTTP request mới = TLS handshake mới.
- Nếu test TLS session resumption, kiểm session cache semantics và thẩm định theo JDK/provider.

### 36.2. Không đóng pool global giữa các test không sở hữu

Reactor Netty có global resources và named `ConnectionProvider`. Nếu test tạo private provider, dispose nó sau test; nếu test dùng global resources của Spring Boot context, đừng dispose global resources giữa các tests làm hỏng clients khác. Nêu rõ lifecycle owner của pool/event loop/SSL context khi build WebClient fixture.

## 37. TLS exceptions và cách chẩn đoán có hệ thống

| Triệu chứng | Nguyên nhân khả dĩ | Bước xác minh |
|---|---|---|
| `PKIX path building failed` | Client thiếu issuer/test CA, sai truststore | `keytool -list`, CA fingerprint, actual client SSLContext |
| `unable to find valid certification path` | Missing intermediate, unknown issuer | Inspect server-presented chain |
| `No subject alternative names present` | Cert thiếu SAN | `keytool -printcert -v`/OpenSSL x509 |
| `No name matching ... found` | URL host khác SAN | Compare DNS/IP SAN with URL |
| `CertificateExpiredException` | Leaf expired hoặc clock sai | Verify NotAfter and JVM clock |
| `CertificateNotYetValidException` | NotBefore ở tương lai | Verify NotBefore/JVM clock |
| `bad_certificate` TLS alert | Wrong client cert, untrusted client CA | Check mTLS server trust, EKU, chain |
| `certificate_required` TLS alert | Server requires client cert, none sent | Client keystore/alias and KeyManager |
| `handshake_failure` TLS alert | No common TLS protocol/cipher, cert issue | Check protocols, cipher suite, server logs |
| `protocol_version` TLS alert | TLS 1.2/1.3 negotiation mismatch | Print enabledProtocols |
| `no cipher suites in common` | Security policy incompatible | JDK disabledAlgorithms and server policy |
| `Invalid keystore format` | File not PKCS12/JKS expected | `keytool -list -storetype PKCS12` |
| `Keystore password was incorrect` | Wrong password/corrupt file | Check secret provider and file path |
| `UnrecoverableKeyException` | Private key password wrong (mTLS/server) | Separate key store/key passwords |
| `Connection refused` | Server not bound / wrong port | Assert server.start and port |
| `UnknownHostException` | DNS/host wrong | Check host resolution |
| `Read timed out` | Slow response, not necessarily TLS | Phase timing and response stream |
| `407 from proxy` | Proxy auth/connect denied | Inspect proxy configuration and CONNECT |
| HTTP 401/403 | TLS OK, application auth rejected | Check OAuth/API token/roles |
| TLS works in curl but not Java | Different trust stores/provider/proxy/host | Compare actual runtimes, CA and SAN |
| TLS test passes locally but fails CI | Cert path/clock/JDK/IPv6/proxy differences | Capture sanitized environment + fixture info |

### 37.1. Kỹ thuật điều tra theo thứ tự

1. Xác định **actual URL hostname** (DNS vs IP) và scheme HTTPS.
2. Xác nhận server đã start, listen loopback đúng port, không proxy chặn.
3. Kiểm **server cert**: SAN, issuer, NotBefore/After, EKU/KU.
4. Kiểm **server keystore** có private key và chain, không phải chỉ trustedCertEntry.
5. Kiểm **client truststore** chứa đúng CA/certificate (alias, SHA-256 fingerprint).
6. Xác nhận **actual HTTP transport** đã được cấu hình với truststore đó.
7. Tạo new client/connection để tránh TLS session reuse.
8. Xem underlying cause chain, không kết luận từ Spring top-level wrapper.
9. Nếu mTLS, kiểm client KeyManager và server truststore/needClientAuth.
10. Kiểm error chỉ xảy ra ở network/TLS hay đã có HTTP response.
11. Sau fix chạy **negative tests** để bảo đảm vẫn từ chối wrong cert/host.
12. Xóa/rotate any leaked ephemeral keys và kiểm không có global trust changes.

## 38. Java TLS debug đúng phạm vi và bảo vệ logs

Java JSSE có các debug flags phục vụ test:

```text
-Djavax.net.debug=ssl,handshake
-Djava.security.debug=certpath
```

Chỉ bật trong **isolated test JVM**, không bật trên production rồi upload nguyên debug logs. TLS logs có thể chứa certificate subjects, hostnames, handshake metadata hoặc dữ liệu vận hành nhạy cảm; không trích private key/secret. JSSE debug flag không phải API bảo đảm format giữa JDK vendors, nên test assertions không parse nội dung debug log cứng.

### 38.1. Đọc gì từ debug logs?

- Server certificate presented chain và chosen hostname/SNI.
- Negotiated TLS protocol/cipher.
- Certificate validation error và issuer/path.
- Client certificate request và chứng thư được chọn trong mTLS.
- TLS alert nơi nào gửi.
- Whether a new handshake occurred vs connection reuse.
- Đối chiếu event timestamps với connect/handshake timeout.

### 38.2. Đừng bật debug để “fix” handshake

Các flags này chỉ quan sát, không làm trusted cert xuất hiện hoặc SAN tự đúng. Thay đổi truststore/endpoint/cert fixture theo root cause, sau đó tắt debug và chạy negative tests. Không cho TLS debug logs chứa bearer token hoặc raw request body vào artifacts.

## 39. CI/CD: test TLS phải deterministic và cô lập

### 39.1. Quy tắc build/test

- Sinh certificate fixtures **trước** khi application context/HTTP client bean tạo.
- Dùng `@TempDir` hoặc isolated ephemeral storage, **không** ghi private key vào workspace lâu dài.
- Random local port, bind loopback; không dựa mạng Internet/DNS public.
- Dùng certificate SAN đúng URL test.
- Dùng short-lived self-signed leaf cho smoke tests, test CA-signed leaf cho PKIX/expiry/rotation.
- Truststore private **per test context/client**.
- Tách test one-way TLS và mTLS, có cả positive/negative.
- Bảo đảm JVM JDK version và security policy phù hợp target.
- Cleanup HTTPS server/executors/Netty pool/temp materials.
- Không cài test CA vào OS/JVM global root.
- Chạy tests đồng thời để tìm state leakage/cache collisions khi workflow yêu cầu parallelization.
- Ghi lại certificate fingerprint/issuer/SAN (public metadata) và TLS failure class nếu cần.
- Kiểm cipher/protocol/rotation test còn ổn sau dependency/JDK upgrade.
- Không upload server private key/test CA key thành CI artifact.

### 39.2. CI clock skew và certificate validity

Nếu CI runners có clock lệch, chứng thư mới tạo “not yet valid” hoặc gần expired boundary gây flaky test. Theo dõi time sync và tạo validity window đủ rộng cho happy path; negative validity test tạo **non-boundary** expired/future certificates. Đừng disable date validation để chữa CI clock drift.

### 39.3. Test Spring Boot certificate profile

- File `application-test.yml` không được đóng gói vào production deployment ngoài policy.
- `RestClientSsl`/`WebClientSsl` apply **chỉ** vào test client.
- Không dùng test certificate/password ở production variables.
- Khi upgraded Boot/Framework/Netty, xác minh request factory/connector configuration được giữ.
- Kiểm mTLS keystore alias/password/truststore/password tách rõ.
- Không cho các tests làm leak test SSL bundle qua static shared builder.

## 40. Kế hoạch test đầy đủ: mỗi assertion chứng minh điều gì?

Để không chỉ có một happy-path `https://localhost`, chia acceptance criteria thành các nhóm. **Không cần mọi test chạy ở một JUnit class**; nên chia theo mức độ nhanh/chậm và backend.

### 40.1. Test configuration và trust material

| ID | Test | Mong đợi |
|---|---|---|
| CFG-01 | PKCS12 server keystore có PrivateKeyEntry | PASS startup |
| CFG-02 | Client truststore chỉ có public trustedCertEntry | PASS init |
| CFG-03 | Truststore password sai | FAIL client startup |
| CFG-04 | File path sai/không tồn tại | FAIL fast |
| CFG-05 | Store type sai | FAIL load hoặc type detection theo provider |
| CFG-06 | CA fingerprint sai | FAIL fixture validation |
| CFG-07 | Client SSLContext chỉ trust CA A | Chỉ server A (hoặc leaf được A ký hợp lệ) PASS |
| CFG-08 | Default JVM client không được đổi trust bởi test | Không trust private fixture CA A |
| CFG-09 | Two concurrent tests dùng A/B truststores | Không ảnh hưởng lẫn nhau |
| CFG-10 | Spring Boot profile test bị tắt | Production config không thấy test trust bundle |

### 40.2. One-way HTTPS functional và negative tests

| ID | Test | Mong đợi |
|---|---|---|
| TLS-01 | Correct CA + SAN + valid leaf | GET 200 + đúng body |
| TLS-02 | Untrusted CA | TLS failure, 0 handler hits |
| TLS-03 | Trust đúng CA nhưng URL IP sai SAN | Hostname verification FAIL |
| TLS-04 | Trust đúng CA nhưng URL DNS sai SAN | Hostname verification FAIL |
| TLS-05 | Trusted CA + expired leaf | PKIX validity FAIL |
| TLS-06 | Trusted CA + not-yet-valid leaf | PKIX validity FAIL |
| TLS-07 | Leaf chỉ có clientAuth, dùng làm server | Purpose validation FAIL |
| TLS-08 | Missing intermediate | Path building FAIL trong isolated fixture |
| TLS-09 | Invalid signature/chain | PKIX validation FAIL |
| TLS-10 | HTTP 401 qua valid TLS | HTTP status handler nhận 401 |
| TLS-11 | HTTP 500 qua valid TLS | HTTP status handler nhận 500 |
| TLS-12 | Server reset socket trước handshake | I/O/TLS error, không là HTTP 500 |
| TLS-13 | Server không listen | ConnectException/timeout |
| TLS-14 | Slow handshake | Bounded timeout, không treo test |
| TLS-15 | URL `http://` tới TLS-only port | Failure; không tự downgrade/accept |
| TLS-16 | Unexpected redirect sang host không allowlist | Bị policy chặn, không leak auth |
| TLS-17 | Cert/key mismatch | Server init/handshake fail đúng |
| TLS-18 | Negotiated TLS version allowed | Assert version nếu transport expose |
| TLS-19 | Unsupported TLS version/cipher | Handshake fail theo policy |
| TLS-20 | New leaf same CA sau rotation | PASS trên new connection |
| TLS-21 | New CA chưa trusted | FAIL trên new connection |
| TLS-22 | Trust transition R1→R2 có overlap | PASS R2 theo policy, fail R1 sau removal |

### 40.3. mTLS tests

| ID | Test | Mong đợi |
|---|---|---|
| MTLS-01 | Client cert+key valid, server trusts client CA | TLS PASS + HTTP 200 |
| MTLS-02 | No client certificate, server NEED | TLS FAIL |
| MTLS-03 | Client cert unknown issuer | TLS FAIL |
| MTLS-04 | Client cert expired | TLS FAIL |
| MTLS-05 | Client cert EKU wrong | TLS FAIL theo provider/policy |
| MTLS-06 | Client certificate key/password wrong | Initialization/handshake FAIL |
| MTLS-07 | Client trusts wrong server CA | Client FAIL server auth |
| MTLS-08 | Client cert TLS valid nhưng không có app permission | HTTP 403, không TLS fail |
| MTLS-09 | Two client identities cùng một shared pool | Không chọn nhầm client cert/identity |

### 40.4. Spring/transport integration tests

| ID | Test | Mong đợi |
|---|---|---|
| SPR-01 | RestClient + JdkClientHttpRequestFactory custom SSLContext | HTTPS PASS |
| SPR-02 | RestClient wrong CA | ResourceAccessException với TLS cause |
| SPR-03 | WebClient Reactor Netty custom trustManager | HTTPS PASS |
| SPR-04 | WebClient trusted cert nhưng SAN sai | WebClientRequestException với TLS cause |
| SPR-05 | Boot RestClientSsl named bundle | Applied trust đúng, no global property |
| SPR-06 | Boot WebClientSsl named bundle | Applied trust đúng, connector settings review |
| SPR-07 | Boot SSL bundle sau custom factory | Test phát hiện factory replacement |
| SPR-08 | Apache/OkHttp actual transport | HTTPS pass/fail tương tự JDK |
| SPR-09 | TLS handshake fail trong Resilience4j retry | Không retry cert config error mù |
| SPR-10 | HTTP 503 qua trusted TLS | HTTP retry policy xử lý đúng |
| SPR-11 | Streaming HTTPS response + cancel | Không leak connection/DataBuffers |
| SPR-12 | 20 parallel HTTPS tests | Không cross-test trust/port/secret |
| SPR-13 | TLS session/connection reuse sau rotation | New handshake test độc lập |
| SPR-14 | TLS debug disabled sau test | Không log secrets trong CI |

Các assertions dùng **failure class/cause chain** và **handler hit counts** thay vì match một exception text cụ thể. Với negative tests 404/500, server phải dùng cert hợp lệ để chứng minh đó là HTTP error — không lẫn với handshake failures.

## 41. Những hiểu lầm và anti-pattern thường gặp

1. **“HTTPS URL trả 200 nghĩa test TLS tốt.”** Không nếu đã dùng trust-all.
2. **“Bỏ verify hostname chỉ ảnh hưởng test.”** Có thể làm production lộ MITM nếu config leak.
3. **“TrustManager rỗng checkServerTrusted là cách hỗ trợ self-signed.”** Nó chấp nhận sai cert.
4. **“InsecureTrustManagerFactory an toàn vì library cung cấp sẵn.”** Không phải validation.
5. **“Client cần copy server private key để trust server.”** Chỉ cần public certificate/CA.
6. **“Keystore và truststore là hai định dạng khác nhau.”** Chúng là roles, có thể cùng PKCS12.
7. **“Một file .crt luôn chứa private key.”** Không, thường public cert.
8. **“CN=localhost là đủ, SAN không cần.”** HTTPS hostname identity dựa SAN.
9. **“SAN DNS:localhost luôn hợp URL https://127.0.0.1.”** IP literal cần IP SAN.
10. **“Truststore đúng CA là đủ, hostname tự hợp lệ.”** Hai kiểm tra độc lập.
11. **“Dùng SSLContext custom là mặc định hostname verification off.”** Phụ thuộc HTTP backend/overload; kiểm đúng.
12. **“Reactor Netty secure(SslProvider) tự bật hostname verification như secure(Consumer).”** Không bảo đảm; Javadoc phân biệt.
13. **“Có thể sửa PKIX bằng cách import certificate bất kỳ từ server lỗi.”** Đây là nguy cơ chấp nhận attacker.
14. **“Import CA vào toàn JVM để test một client là vô hại.”** Làm mở rộng trust global.
15. **“Thay javax.net.ssl.trustStore trong JUnit parallel luôn an toàn.”** Global state/cache gây races.
16. **“Default SSLContext tự cập nhật khi property thay.”** Không bảo đảm.
17. **“Ghi file truststore mới là SSLContext cũ tự reload.”** Không.
18. **“Trust CA có nghĩa pin đúng một server leaf.”** CA có thể ký nhiều leaf.
19. **“Pin một server cert không ảnh hưởng rotation.”** Đổi leaf có thể bị từ chối.
20. **“Self-signed leaf trust anchor và signed leaf expiry có kiểm tra giống nhau.”** Không mặc nhiên.
21. **“Test expired certificate bằng sleep 24h đáng tin.”** Flaky và chậm.
22. **“Mock WebClient trả Mono 200 chứng minh certificate valid.”** Không chạy TLS.
23. **“HTTP 500 từ TLS handshake failure.”** Handshake xảy ra trước HTTP.
24. **“Mọi IOException từ HTTPS là PKIX failure.”** Có thể DNS/connect/read timeout.
25. **“Spring onStatus sẽ bắt SSLHandshakeException.”** Không có HTTP response.
26. **“RestClient dùng JDK HTTPS test thì Apache production chắc chắn đúng.”** Backend khác.
27. **“WebClientSsl áp bundle giữ nguyên connector tự tạo.”** Có thể thay connector.
28. **“RestClientSsl chỉ thêm trust, không thay request factory.”** Javadoc cảnh báo replacement.
29. **“application-test.yml chắc chắn chỉ được đọc trong test.”** Cần kiểm packaging/profiles.
30. **“Certificate của server cần có clientAuth EKU.”** Server leaf thường cần serverAuth.
31. **“mTLS là server certificate validation hai lần.”** Client cũng trình cert/key riêng.
32. **“Client truststore chứa client private key.”** Client key material nằm keystore.
33. **“Server truststore dùng để client xác minh server.”** Đó là client truststore.
34. **“Có client cert hợp lệ thì business authorization luôn pass.”** Server vẫn có thể trả 403.
35. **“setWantClientAuth đủ bắt buộc client cert.”** WANT không tương đương NEED.
36. **“Không có client cert mà nhận HTTP 200 nghĩa mTLS test pass.”** Có thể server không yêu cầu cert.
37. **“Một private keypair dùng chung cho client/server giúp đơn giản mà không ảnh hưởng test.”** Che identity/cert purpose boundaries.
38. **“Missing intermediate chắc chắn JDK auto tải từ AIA.”** Không bảo đảm.
39. **“Root CA luôn phải gửi trong TLS server chain.”** Thường client đã trust root.
40. **“HTTP/2 mỗi request có TLS handshake riêng.”** Streams chia sẻ TLS connection.
41. **“Cert rotation test trên keep-alive connection chứng minh cert mới được chấp nhận.”** Không nhất thiết handshake mới.
42. **“Connection reuse chứng minh TLS settings mới đã áp.”** Có thể là settings cũ.
43. **“SNI và hostname verification là một.”** SNI chọn vhost, verifier kiểm certificate.
44. **“Server trả 407 nghĩa TLS peer cert không hợp lệ.”** 407 là proxy auth response.
45. **“TLS proxy interception nên trust-all cho tiện.”** Phải tuân chính sách CA/egress.
46. **“Certificate password lưu trong logs không sao vì chỉ là test.”** Không dùng production secrets; bảo vệ private fixtures.
47. **“PKCS12 truststore không có private key thì không cần kiểm integrity.”** Attacker thêm CA làm đổi trust.
48. **“TLS 1.0 nên bật trong test để tăng compatibility.”** Test policy chặn protocols yếu.
49. **“Failing handshake cần retry vô hạn.”** Thường là cấu hình sai, retry storm.
50. **“Chỉ cần positive case, negative cases quá phức tạp.”** Negative trust/SAN là bằng chứng security quan trọng.

## 42. Checklist production-ready TLS tests

### 42.1. Xây certificate fixtures

- [ ] Chọn cách self-signed leaf hoặc test CA-signed leaf **theo mục tiêu test**.
- [ ] TLS server certificate có SAN đúng DNS/IP của test URL.
- [ ] Leaf có EKU `serverAuth`, KU phù hợp và `CA:FALSE`.
- [ ] Nếu mTLS, client leaf riêng có `clientAuth`, keystore chứa private key.
- [ ] Server keystore không bị dùng làm client truststore.
- [ ] Client truststore chỉ chứa public trusted certificate/CA phù hợp.
- [ ] Password/alias/PKCS12 type được kiểm trước HTTPS test.
- [ ] SHA-256 fingerprint/issuer/SAN/expiry được xác minh trong fixtures.
- [ ] Không commit CA private key/server private key vào repo/artifacts.
- [ ] Tạo test certs trong temp dir/ephemeral sandbox với cleanup.
- [ ] Validity windows tránh clock-skew flaky; expired cases dùng CA-signed leaf.
- [ ] Không cài test CA vào OS/JVM global roots.

### 42.2. Scope truststore và client configuration

- [ ] Dùng client-specific `SSLContext`/SSL bundle; không global trust-all.
- [ ] `TrustManagerFactory` init từ đúng truststore, không fallback không kiểm.
- [ ] JDK HttpClient có `sslContext(testSsl)` và hostname verification hoạt động.
- [ ] RestClient request factory thực sự dùng JDK/Apache SSL settings đã test.
- [ ] WebClient connector thực sự dùng Netty test trust material.
- [ ] Reactor Netty custom `SslProvider` giữ hostname verification enabled.
- [ ] Spring Boot version/import `RestClientSsl`/`WebClientSsl` đúng major.
- [ ] Bundle apply không vô tình thay mất proxy/timeout/pooling.
- [ ] Test CA A không được client B/public client tin nhầm.
- [ ] Application test profile không rò sang production startup.
- [ ] Không đăng ký test trust globally thông qua `javax.net.ssl.trustStore` trong tests song song.
- [ ] SSLContext/HTTP clients được tạo lại khi test certificate rotation.

### 42.3. Positive/negative tests

- [ ] Trust đúng CA + đúng SAN → HTTP 200 + body đúng.
- [ ] Wrong CA với SAN hợp lệ → TLS fail.
- [ ] Correct CA với SAN sai → TLS fail.
- [ ] Expired/future CA-signed leaf → TLS fail.
- [ ] Wrong EKU/KU hoặc invalid chain → TLS fail.
- [ ] Missing intermediate path → TLS fail trong fixture được kiểm soát.
- [ ] HTTP 401/403/500 qua TLS hợp lệ → HTTP handler nhận status đúng.
- [ ] Invalid truststore/password/path → fail trước request.
- [ ] Client no-cert và server NEED-client-auth → TLS fail.
- [ ] mTLS client valid cert → TLS pass; business unauthorized → HTTP 403 khi phù hợp.
- [ ] Client cert wrong CA/expired/wrong EKU → TLS fail.
- [ ] TLS protocol/cipher mismatch → fail theo policy, không enable weak versions.
- [ ] Timeout/connection refused được phân loại khác PKIX.
- [ ] Negative tests assert TLS cause/no HTTP handler hits.
- [ ] Không assert exception message nguyên văn theo provider.

### 42.4. Lifecycle/CI/observability

- [ ] HTTPS server bind loopback và port 0, không hardcode.
- [ ] Fixtures được tạo trước Spring ApplicationContext khi dùng SSL bundles.
- [ ] JUnit parallel tests không dùng cùng mutable SSL store/port.
- [ ] Connection pool/session reuse không làm false positive certificate rotation.
- [ ] Test trên actual production HTTP backend khi cần security coverage.
- [ ] Reactor/Apache/OkHttp connection pool/threads được dispose theo owner.
- [ ] TLS error không bị retry mù bởi generic HTTP 5xx policy.
- [ ] Certificate passwords/private keys không xuất trong test logs/CI artifacts.
- [ ] TLS debug flags chỉ bật isolated, sanitize hoặc không lưu logs.
- [ ] Theo dõi JDK/security provider dependency updates và regression tests.
- [ ] Kiểm server cert chain bằng công cụ public metadata (keytool/openssl).
- [ ] Mọi thay đổi TLS policy có negative trust/hostname regression coverage.
- [ ] CI runners có clock sync; không đổi system clock toàn máy để “fix” cert.
- [ ] Production certificate rotation có new connection/renewal test và rollback plan.

## 43. Câu hỏi và bài tập tự kiểm tra

1. TLS server authentication và business authorization khác nhau thế nào?
2. Vì sao một HTTPS response 200 không tự chứng minh TLS certificate validation đang bật?
3. Truststore khác keystore ở mục đích gì? Cả hai có thể là PKCS12 không?
4. Server private key cần được đặt ở phía client để HTTPS hoạt động không?
5. Certificate X.509 `.crt` có mặc nhiên chứa private key không?
6. Vì sao client trust đúng issuer nhưng vẫn phải so khớp URL host với SAN?
7. `CN=localhost` có đủ thay `SAN=DNS:localhost` trong HTTPS hiện đại không?
8. Khi gọi URL `https://127.0.0.1`, nên có SAN kiểu DNS hay IP?
9. Một certificate có SAN `DNS:localhost` có hợp `https://127.0.0.1` không?
10. `EKU=serverAuth` và `EKU=clientAuth` khác nhau ở mục đích gì?
11. `BasicConstraints CA:FALSE` trên leaf giúp chống nhầm role nào?
12. Vì sao test expired certificate nên dùng CA-signed leaf thay vì leaf self-signed đang là trusted anchor?
13. Vì sao một test negative hostname có untrusted CA không chứng minh hostname verification đang chạy?
14. Có thể dùng `InsecureTrustManagerFactory.INSTANCE` trong TLS security integration test không? Vì sao?
15. Vì sao `SSLContext.setDefault` không phù hợp với tests parallel?
16. Nếu bạn đặt `javax.net.ssl.trustStore` global trong `@BeforeEach`, test nào khác có thể bị ảnh hưởng?
17. Phân tích các bước `KeyStore → TrustManagerFactory → SSLContext → HttpClient`.
18. `SSLContext.init(null, trustManagers, random)` có ý nghĩa gì trong TLS một chiều?
19. `KeyManagerFactory` dùng phía server để làm gì?
20. Nếu server keystore chỉ có trustedCertEntry, có thể làm HTTPS server không?
21. Java `HttpClient.Builder.sslContext` có làm hết nhiệm vụ kiểm SAN không?
22. Vì sao không được tắt hostname verification bằng JVM internal property để test pass?
23. Kể ba cách tạo HTTPS server trong JUnit integration test.
24. Vì sao nên bind `127.0.0.1:0` và lấy actual port?
25. Hãy giải thích lỗi CI do IPv6 `::1` trong khi server chỉ listen IPv4.
26. Vì sao mock `ExchangeFunction` trả Mono 200 không phải TLS test?
27. JDK HttpsServer dùng `HttpsConfigurator` để gắn gì?
28. Trong Spring RestClient, vì sao `JdkClientHttpRequestFactory` cần nhận đúng HttpClient đã cấu hình SSLContext?
29. `RestClientSsl.fromBundle(...)` thay đổi phần nào của RestClient.Builder theo Spring Boot Javadoc?
30. `WebClientSsl.fromBundle(...)` có thể thay connector nào?
31. Spring Boot 3.5 class `RestClientSsl` ở package nào, vì sao không dùng imports của Spring Boot 4 tùy tiện?
32. Nếu truststore được tạo ở `@BeforeEach` nhưng bean SSL bundle đã init từ context startup, sẽ xảy ra gì?
33. `@DynamicPropertySource` giúp đăng ký giá trị dynamic nào cho HTTPS integration test?
34. Một `SSLContext` đã được tạo có tự reload certificate sau khi file truststore thay đổi không?
35. Vì sao certificate rotation test cần new TLS handshake/connection?
36. Hai server leaf S1/S2 cùng ký bởi CA R1 có cần update client truststore tin R1 không?
37. Nếu server chuyển sang CA R2 mà client chỉ trust R1, kết quả dự kiến?
38. Thiết kế test missing intermediate với root CA được tin: cần kiểm đúng yếu tố gì?
39. JVM có chắc chắn tự tải intermediate từ AIA URL không?
40. Vì sao không được tự import certificate từ một server lạ khi gặp PKIX failure?
41. mTLS yêu cầu thêm loại key/certificate nào ở client?
42. Trong mTLS, ai dùng server truststore để kiểm cert client?
43. `needClientAuth` khác `wantClientAuth` ra sao?
44. Nếu mTLS handshake thành công nhưng user/client identity không có quyền, HTTP response nào có thể xảy ra?
45. Vì sao client cert có EKU serverAuth-only có thể bị từ chối ở mTLS server?
46. Trong Reactor Netty, `secure(Consumer)` và `secure(SslProvider)` khác nhau về hostname verification defaults như thế nào?
47. Một TLS error có được xử lý bằng `RestClient.retrieve().onStatus` không?
48. Nếu proxy trả HTTP 407 trước CONNECT, đó có phải certificate validation failure không?
49. Chọn ba TLS debug signals để phân biệt wrong truststore, wrong SAN và mTLS missing certificate.
50. Khi public CA được trust nhưng URL khác host của certificate, bạn cần sửa truststore hay sửa endpoint/SAN?
51. Tại sao không được dùng cùng certificate/keypair cho client và server trong bài test phân biệt mTLS roles?
52. Làm sao bảo đảm test private key/CA signing key không lọt vào CI artifacts?
53. Test kết nối TLS bằng JDK HttpClient có chứng minh Apache HC5 production request factory không sai không?
54. Thiết kế test chứng minh test CA của partner A không làm client của partner B tin nhầm.
55. Khi HTTP/2 dùng pooled connection, vì sao số requests lớn hơn số TLS handshakes?
56. Làm sao test verify certificate rotation khi client có keep-alive/session resumption?
57. Certificate và truststore password có cần giấu khỏi structured logs? Private key material thì sao?
58. Nếu một negative test fail với `ConnectException`, nó có chứng minh PKIX đang từ chối CA lạ không?
59. Kể hai kết quả cần assert **ngoài** status/body khi positive TLS test chạy.
60. Lập test plan có 10 cases: positive HTTPS, wrong CA, wrong SAN, expired leaf, missing intermediate, mTLS no cert, mTLS wrong CA, HTTP 401, cert rotation và slow handshake.

### 43.1. Bài tập thực hành A — client chỉ tin một test CA

**Đề:** Dùng PKCS12 truststore có public test CA, tạo `SSLContext` riêng rồi cấp cho Java 17 `HttpClient`. Chạy GET tới HTTPS server CA ký đúng SAN. Tiếp theo gọi một server cert ký bởi CA khác.

**Tiêu chí hoàn thành:**
- Positive trả `200` và body đúng.
- Negative ném lỗi TLS/PKIX; server handler của negative request không chạy.
- Không có trust-all, global trust properties hoặc private key server ở client truststore.
- Test thực hiện hai kết nối mới, không reuse TLS session làm sai kết quả.

### 43.2. Bài tập thực hành B — Spring RestClient và WebClient

**Đề:** Tạo hai client thông qua `RestClientSsl` và `WebClientSsl` từ một named test bundle. Đảm bảo SSL trust đúng, nhưng proxy/timeout/pool settings quan trọng vẫn được kiểm.

**Tiêu chí:**
- Cả hai kết nối được vào local HTTPS server.
- Hai client với wrong CA đều thất bại trước HTTP response.
- Có test để phát hiện nếu SSL bundle apply thay custom request factory/connector.
- Không dùng `Mono.block()` trên Reactor Netty event loop.
- Khi thay certificate để test rotation, client/connection phải được tái tạo phù hợp.

### 43.3. Bài tập thực hành C — mTLS

**Đề:** Tạo test CA S ký server leaf có `serverAuth` và CA C ký client leaf có `clientAuth`. Server NEED-client-auth và trust CA C, client trust CA S.

**Tiêu chí:**
- Valid pair → TLS và HTTP 200.
- Missing client key → TLS fail.
- Client cert từ unknown CA → TLS fail.
- Client cert hợp lệ nhưng không có business permission → TLS pass, HTTP 403.
- Không đưa test CA private signing keys vào CI logs/artifacts.

### 43.4. Bài tập thực hành D — nghiên cứu một lỗi CI

**Đề:** Trên laptop test pass, CI Linux fail với `No name matching localhost` hoặc `PKIX path building failed`.

**Quy trình phân tích:**
1. Xác nhận actual hostname/IP trong request URL, không chỉ display name.
2. Xác nhận server listen IPv4/IPv6.
3. Xem SAN/EKU, issuer, NotBefore/NotAfter.
4. Xem truststore type/alias/fingerprint theo JVM chạy CI.
5. Kiểm profile SSL bundle và request factory/connector thật.
6. Xác nhận new handshake, không phải connection reuse.
7. Làm positive/negative tests có một condition khác nhau để cô lập nguyên nhân.
8. Ghi fix và regression tests; không dùng trust-all/disableHostnameVerification.

## 44. Tài liệu tham khảo và API chính thức

### 44.1. Java, JSSE và X.509

- **Oracle Java SE 17 — TrustManagerFactory:** nạp KeyStore trust anchors và tạo TrustManagers. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html
- **Oracle Java SE 17 — KeyManagerFactory:** tạo KeyManagers từ server/client keystore private keys. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html
- **Oracle Java SE 17 — SSLContext:** khởi tạo với KeyManagers/TrustManagers. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLContext.html
- **Oracle Java SE 17 — java.net.http.HttpClient.Builder:** `sslContext`, `sslParameters`, `connectTimeout` và redirect policy. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Oracle Java SE 17 — java.net.http.HttpClient:** `send`, `sendAsync`, TLS client settings. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Oracle Java SE 17 — keytool:** PKCS12 `-genkeypair`, `-exportcert`, `-importcert`; `SAN`, `EKU`, `KU` và `BC` extensions. https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html
- **Oracle Java SE 17 — HttpsServer:** in-process local HTTPS test server. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html
- **Oracle Java SE 17 — HttpsConfigurator:** HTTPS server SSLContext and parameters. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html
- **Oracle Java SE 17 — SSLParameters:** endpoint identification, client authentication, enabled protocols. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html
- **RFC 5280 — Internet X.509 PKI:** path validation, CA BasicConstraints, validity và revocation semantics. https://www.rfc-editor.org/rfc/rfc5280
- **RFC 9525 — Service Identity in TLS:** xác thực service identity và hostname/SAN. https://www.rfc-editor.org/rfc/rfc9525
- **RFC 8446 — TLS 1.3:** handshake, certificates, alerts và phiên. https://www.rfc-editor.org/rfc/rfc8446
- **OpenSSL 3 — req:** tạo test CA và CSRs. https://docs.openssl.org/3.0/man1/openssl-req/
- **OpenSSL 3 — x509:** ký/kiểm X.509 certificate và extensions. https://docs.openssl.org/3.0/man1/openssl-x509/
- **OpenSSL 3 — pkcs12:** xuất private key/chain thành PKCS12. https://docs.openssl.org/3.0/man1/openssl-pkcs12/

### 44.2. Spring Framework và Spring Boot

- **Spring Framework 6.2 — JdkClientHttpRequestFactory:** constructor nhận Java `HttpClient` để dùng TLS settings đã kiểm. https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html
- **Spring Framework — REST Clients:** RestClient và request factory/error handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient configuration:** `ClientHttpConnector` và reactive client behavior. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Boot — SSL Bundles:** `spring.ssl.bundle.jks`/`spring.ssl.bundle.pem` và client truststores. https://docs.spring.io/spring-boot/reference/features/ssl.html
- **Spring Boot 3.5 — Calling REST Services:** `RestClientSsl`/`WebClientSsl` integration. https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html
- **Spring Boot 3.5 — RestClientSsl Javadoc:** `fromBundle` và request factory replacement caveat. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html
- **Spring Boot 3.5 — WebClientSsl Javadoc:** `fromBundle` và ClientHttpConnector replacement caveat. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/reactive/function/client/WebClientSsl.html
- **Spring Test — @DynamicPropertySource:** dynamic test properties và context lifecycle. https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html

### 44.3. Reactor Netty, OkHttp và JUnit

- **Reactor Netty 1.2 — HTTP Client:** SSL, SNI, timeout và connection lifecycle. https://projectreactor.io/docs/netty/1.2.13/reference/http-client.html
- **Reactor Netty 1.2 — HttpClient Javadoc:** `secure(Consumer)` hostname verification enabled và `secure(SslProvider)` caveat. https://projectreactor.io/docs/netty/1.2.18/api/reactor/netty/http/client/HttpClient.html
- **Reactor Netty — HttpClientSecurityUtils:** `HOSTNAME_VERIFICATION_CONFIGURER` khi dùng custom SslProvider. https://projectreactor.io/docs/netty/1.2.13-SNAPSHOT/api/reactor/netty/http/client/HttpClientSecurityUtils.html
- **Netty — SslContextBuilder:** `forClient()`, `trustManager`, `keyManager` cho client TLS/mTLS. https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html
- **OkHttp — Interceptors and TLS:** HTTP client hooks, TLS handshake behavior. https://square.github.io/okhttp/features/interceptors/
- **OkHttp — HTTPS:** certificate verification, certificate pinning và custom TLS behavior. https://square.github.io/okhttp/features/https/
- **OkHttp — TLS testing utilities:** `HeldCertificate`/`HandshakeCertificates` từ module `okhttp-tls`. https://square.github.io/okhttp/4.x/okhttp-tls/okhttp3/tls/HandshakeCertificates.html
- **JUnit 5 — TempDir:** test-local temporary files/resources và cleanup. https://junit.org/junit5/docs/current/user-guide/#writing-tests-built-in-extensions-TempDirectory

### 44.4. Bảo mật TLS

- **OWASP — Transport Layer Security Cheat Sheet:** TLS protocol/cipher/certificate policy. https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html
- **OWASP — Certificate and Public Key Pinning Cheat Sheet:** pinning tradeoffs và rotation risks. https://cheatsheetseries.owasp.org/cheatsheets/Pinning_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** outbound URL/host/port/DNS/egress policy. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

## 45. Kết luận: certificate đúng, trust đúng, hostname đúng

Một **HTTPS integration test có ý nghĩa** cần xác minh hai chiều kết quả:

- Với **đúng server certificate/CA, đúng SAN/EKU, chứng thư còn hạn và TLS policy hợp lệ**, dedicated HTTP client phải hoàn tất handshake và nhận expected HTTP response.
- Với **certificate/CA sai, hostname không khớp SAN, certificate hết hạn hoặc chain không hợp lệ**, dedicated HTTP client phải **từ chối kết nối**, không bao giờ âm thầm dùng trust-all hay tắt hostname verification.

Trong Java 17, mô hình an toàn là `PKCS12 truststore → TrustManagerFactory → SSLContext → HttpClient.Builder.sslContext`. Spring RestClient có thể dùng `JdkClientHttpRequestFactory`, hoặc Spring Boot SSL bundle `RestClientSsl`; WebClient có thể dùng Boot `WebClientSsl` hoặc Reactor Netty `SslContextBuilder.forClient().trustManager(...)`. **Kiểm cả transport request factory/connector** sau khi áp bundle, bởi cấu hình TLS có thể thay object đang giữ pooling, proxy và timeouts.

Nếu cần **mTLS**, client phải có private key/certificate `clientAuth` riêng và server phải **yêu cầu + xác minh** nó, trong khi client vẫn phải kiểm server certificate/hostname. Dùng **test CA-signed leaf** cho expiry, intermediate chains, rotation và mTLS scenarios; dùng short-lived self-signed leaf cho smoke tests đơn giản. Test phải bind loopback/random port, tạo trust material per client/test context, cleanup keys, có negative assertions và không sửa JVM-wide trust.

**Chốt lại:** Không đánh đổi security để làm test trả 200. **Tính đúng của TLS test nằm ở việc kết nối hợp lệ thành công và kết nối giả mạo/bị cấu hình sai bị từ chối đúng nguyên nhân.**




