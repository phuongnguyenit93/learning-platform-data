# PKIX path building failed, hostname mismatch và chứng thư hết hạn


## 1. Bối cảnh: vì sao HTTP client không kết nối được HTTPS?

Bài thuộc chương **Vận hành và sự cố** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung vào thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method, response, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.

Giả sử Order Service gọi `https://inventory.partner.example` bằng Java 17. Request đột nhiên thất bại:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
```

Một ngày khác, cùng endpoint báo:

```text
javax.net.ssl.SSLHandshakeException:
  No subject alternative DNS name matching
  inventory.partner.example found.
```

Sau khi đối tác gia hạn certificate, một số pod hoạt động nhưng một số pod vẫn báo certificate expired. Tăng connect timeout, read timeout hoặc bật retry không giải quyết được vấn đề, vì **TLS handshake chưa hoàn tất nên HTTP request chưa được gửi**.

Ba nhóm lỗi cần phân biệt:

- **PKIX path building failed:** JVM không xây dựng được đường dẫn chứng thư từ certificate của server tới một trust anchor mà client tin cậy.
- **Hostname mismatch:** certificate có thể hợp lệ về CA và thời hạn, nhưng DNS/IP trong certificate không khớp host mà client đang kết nối.
- **Certificate expired/not yet valid:** một certificate trong chain chưa nằm trong khoảng hiệu lực, hoặc clock của client sai.

Đây là lỗi ở tầng TLS trust/identity/validity. Chúng không phải HTTP 4xx/5xx, không phải JSON mapping và thường không có HTTP status response.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả TLS server authentication, certificate chain, truststore, keystore, SAN, SNI và endpoint identification.
2. Đọc nguyên nhân gốc phía sau `SSLHandshakeException` thay vì dừng ở exception ngoài cùng.
3. Phân biệt lỗi PKIX, hostname mismatch, expired/not-yet-valid, TLS protocol/cipher và mTLS client certificate.
4. Điều tra certificate chain bằng `keytool`, `openssl s_client`, `openssl x509` và JSSE debug.
5. Kiểm tra truststore mà JVM/process đang sử dụng, kể cả container, JDK patch và proxy TLS inspection.
6. Cấu hình trust anchors đúng cách cho JDK `HttpClient`, Spring `RestClient`, Apache HttpClient 5 và Spring `WebClient`/Reactor Netty.
7. Thay certificate/truststore an toàn, quản lý rotation, restart/reload và kết nối cũ.
8. Kiểm thử chain thiếu intermediate, CA không được trust, SAN sai, certificate hết hạn và hostname verification.
9. Xây runbook phản ứng sự cố có bằng chứng, rollback và kiểm soát rủi ro.

**Phạm vi:** Java 17+, Spring Framework 6.x/Spring Boot 3.x, JDK HttpClient, Apache HttpClient 5 và Reactor Netty. API cấu hình TLS của Apache/Reactor Netty thay đổi theo minor version; khóa dependency/BOM và đối chiếu đúng version dự án. Certificate, token và private key trong bài chỉ là dữ liệu test giả lập.

## 2. TLS xác minh điều gì khi HTTP client kết nối?

Với HTTPS, trước khi trao đổi HTTP request, client và server thực hiện TLS handshake. Client thường phải xác minh:

1. Server sở hữu private key tương ứng với public key trong leaf certificate.
2. Certificate chain dẫn tới trust anchor mà client tin cậy.
3. Các certificate trong chain nằm trong thời hạn hiệu lực và đáp ứng các ràng buộc xác thực.
4. Certificate được phép dùng cho server authentication (EKU/KU phù hợp).
5. Danh tính host mà client định kết nối khớp SAN trong certificate.
6. TLS version, cipher suites và thuật toán đáp ứng policy bảo mật.

Sau handshake thành công, HTTP client mới có thể gửi request được mã hóa trên kết nối đó.

```mermaid
sequenceDiagram
    participant C as Java HTTP Client
    participant S as Partner HTTPS Server
    C->>S: TCP connect
    C->>S: ClientHello (SNI, ALPN)
    S-->>C: ServerHello + Certificate chain
    C->>C: Validate dates, chain, trust anchor
    C->>C: Verify DNS/IP against SAN
    C->>S: Finished
    S-->>C: Finished
    Note over C,S: TLS established
    C->>S: HTTP request (method/path/headers/body)
    S-->>C: HTTP response
```

Nếu kiểm tra chain hoặc hostname thất bại, handshake dừng trước HTTP. Vì vậy:

- Không có `HTTP 401` chỉ vì certificate hết hạn.
- Không có `HTTP 503` chỉ vì thiếu root CA trong truststore.
- Không có body JSON từ Partner để parse.
- Retry cùng request thường lặp lại lỗi cho tới khi trust/identity/validity được sửa.

Một proxy có thể tự trả HTTP 502/503 cho caller khi nó không thiết lập được TLS với upstream. Khi đó cần phân biệt **HTTP response của proxy** với TLS handshake thất bại giữa proxy và Partner. Log của từng hop mới xác định được lỗi xảy ra ở đâu.

### 2.1. Certificate chain gồm những gì?

Một chain phổ biến:

```text
Leaf certificate
  Subject: inventory.partner.example
  Issuer: Partner Intermediate CA 02
        |
        v
Intermediate certificate
  Subject: Partner Intermediate CA 02
  Issuer: Partner Root CA
        |
        v
Root CA certificate (trust anchor)
  Subject: Partner Root CA
  Self-signed / trusted by configured truststore
```

Server thường gửi leaf và các intermediate cần thiết. Root certificate thường không cần gửi vì client đã có trust anchor trong truststore. Nếu server quên gửi intermediate, client có thể không xây dựng được chain dù root CA đã có trong truststore.

### 2.2. Truststore khác keystore

| Thành phần | Chứa gì? | Dùng để làm gì? |
|---|---|---|
| **Truststore** | Trusted CA certificates / trust anchors | Client xác minh certificate của server |
| **Keystore** | Private key và certificate chain của identity local | Client trình certificate của chính nó khi server yêu cầu mTLS |
| **Leaf certificate** | Certificate của endpoint | Gắn danh tính DNS/IP với public key |
| **Intermediate CA** | CA ký leaf hoặc CA tiếp theo | Nối chain lên trust anchor |
| **Root CA** | Trust anchor gốc | Điểm tin cậy cấu hình trong truststore |

**Đừng import private key của Partner vào truststore.** Client xác minh server thường cần CA certificate, không cần private key của server. Nếu Partner yêu cầu mutual TLS (mTLS), client cần một keystore chứa identity và private key riêng được cấp cho client.

### 2.3. Ba kiểm tra độc lập

```text
Trust path:   Certificate chain -> trusted CA?
Validity:     Every relevant certificate currently valid?
Identity:     Certificate SAN matches requested host?
```

Một certificate có thể pass hai kiểm tra nhưng fail kiểm tra còn lại:

- CA trusted, certificate còn hạn, nhưng SAN không có `inventory.partner.example` → hostname mismatch.
- SAN đúng và ngày hợp lệ, nhưng private CA không có trong truststore → PKIX failure.
- CA trusted và SAN đúng, nhưng leaf hết hạn → certificate expired.

**Sửa lỗi đúng lớp** giúp tránh mở rộng trust quá mức hoặc vô hiệu hóa xác minh hostname.

## 3. Đọc đúng exception: lớp ngoài cùng chưa phải nguyên nhân

Các lỗi TLS trong Java thường được bọc nhiều lớp:

```text
ResourceAccessException
  -> SSLHandshakeException
       -> ValidatorException
            -> SunCertPathBuilderException
                 -> unable to find valid certification path
```

Hoặc:

```text
SSLHandshakeException
  -> CertificateException
       -> No subject alternative DNS name matching ...
```

Hoặc:

```text
SSLHandshakeException
  -> CertificateExpiredException
       -> NotAfter: ...
```

Với Spring `RestClient`, transport exception có thể được bọc thành `ResourceAccessException`. Với WebClient, lỗi thường đi qua Reactor Netty/Reactive exceptions. Không dựa vào class ngoài cùng để kết luận ngay.

### 3.1. Một số dấu hiệu thường gặp

| Dấu hiệu trong cause chain | Hướng điều tra |
|---|---|
| `PKIX path building failed` | Trust anchors, chain server gửi, intermediate, truststore được load |
| `SunCertPathBuilderException` | JVM không tìm được certification path phù hợp |
| `unable to find valid certification path` | CA/chain không được trust hoặc chain không hoàn chỉnh |
| `No subject alternative DNS name matching` | DNS hostname không khớp SAN |
| `No subject alternative names present` | Certificate không có SAN phù hợp |
| `CertificateExpiredException` | Certificate leaf/intermediate/CA hết hạn |
| `CertificateNotYetValidException` | Chưa tới NotBefore hoặc clock client sai |
| `bad_certificate` / `certificate_required` | Có thể liên quan client certificate trong mTLS; xem log phía server |
| `protocol_version` | TLS version không giao nhau hoặc policy server/client |
| `handshake_failure` | Lỗi tổng quát: cipher, auth, protocol, mTLS hoặc cấu hình khác |
| `Received fatal alert: certificate_unknown` | Peer từ chối certificate; cần biết peer đang xác minh bên nào |

`SSLHandshakeException` chỉ cho biết handshake thất bại. Nguyên nhân chính xác thường nằm sâu trong cause chain hoặc TLS debug log. **Không ghi raw exception message chứa URL, certificate metadata nhạy cảm hoặc request data vào log tập trung nếu chưa qua policy redaction.**

### 3.2. PKIX path building failed là lỗi của phía nào?

Khi Java HTTP client kết nối HTTPS server, JVM thường đang xác minh **certificate server gửi**. PKIX failure ở client có thể do:

- CA của Partner không có trong truststore đang sử dụng.
- Server thiếu intermediate certificate.
- Truststore được chỉ định sai path, sai password hoặc không được mount vào container.
- JVM đang dùng default truststore khác với kỳ vọng.
- TLS inspection proxy thay certificate bằng CA nội bộ chưa được trust.
- Certificate chain có issuer hết hạn, thuật toán/chính sách không được chấp nhận hoặc chain selection không tương thích.

Trong mTLS, hai phía có thể cùng xác minh certificate:

- Java client xác minh server certificate.
- Partner server xác minh client certificate.

Nếu server báo client certificate không được trust, đó là lỗi **server-side validation** của client identity; log phía Java client có thể chỉ thấy TLS alert tổng quát. Cần đối chiếu log cả hai phía và cấu hình mTLS.

## 4. PKIX path building failed: chẩn đoán theo chuỗi tin cậy

### 4.1. Checklist nguyên nhân

| Nguyên nhân | Dấu hiệu | Bằng chứng cần thu thập |
|---|---|---|
| Private CA chưa được trust | Máy khác chạy, pod Java fail | CA chain và truststore thực tế của process |
| Server thiếu intermediate | Một số clients build được chain nhờ cache/AIA, Java fail | Certificate chain server gửi qua TLS |
| Sai truststore path | Config chỉ đúng trên máy dev | Process args/env, mounted file, checksum/alias |
| Truststore sai format/password | Load lỗi hoặc fallback config | Startup logs và KeyStore load result |
| TLS inspection proxy | Cert issuer khác Partner public CA | Proxy route, issuer/subject và policy egress |
| CA/certificate hết hạn | PKIX cause có validity failure | NotBefore/NotAfter toàn chain |
| JDK truststore khác | Local JDK chạy, container JRE fail | java.home, runtime build, javax.net.ssl.trustStore |
| Algorithm disabled | Chain cũ dùng signature/key yếu | JDK security policy và certificate algorithms |
| Cross-signed chain khác | Runtime chọn chain khác | Chain server gửi và path building debug |

### 4.2. Không vội import leaf certificate

Nếu Partner dùng CA công khai, JDK truststore thường đã chứa trust anchors phù hợp. Khi PKIX failure xuất hiện, trước tiên kiểm tra:

1. Endpoint có đổi certificate/CA không?
2. Kết nối có đi qua proxy hoặc load balancer khác không?
3. Server có gửi intermediate chain đầy đủ không?
4. JVM process dùng truststore mặc định hay custom truststore?
5. Container có runtime/JDK patch khác với máy dev không?

Chỉ thêm **CA đúng và được xác minh qua kênh tin cậy** khi kiến trúc thực sự dùng private CA hoặc tổ chức quản lý trust anchor riêng. Không import một certificate lạ chỉ vì nó làm test hết lỗi.

### 4.3. Certificate server phải gửi intermediate cần thiết

Giả sử server chain:

```text
Leaf: inventory.partner.example
Issuer: Partner Intermediate CA 02

Intermediate: Partner Intermediate CA 02
Issuer: Partner Root CA
```

Nếu server chỉ gửi leaf, client phải tìm intermediate bằng nguồn khác hoặc không thể xây chain. Không dựa vào browser/AIA fetching để bù cho server cấu hình sai; behavior có thể khác giữa clients và môi trường.

**Remediation ưu tiên:** yêu cầu owner endpoint/load balancer cấu hình certificate bundle đúng (leaf + intermediate chain theo thứ tự). Truststore client thường giữ root CA làm trust anchor; đừng thêm mọi intermediate thành trust anchor mà không có security review.

## 5. Hostname mismatch: trust CA không có nghĩa tin đúng server

TLS cần xác minh certificate đại diện cho đúng hostname mà client yêu cầu.

Ví dụ client gọi:

```text
https://inventory.partner.example/v1/items
```

Nhưng certificate SAN chỉ có:

```text
DNS: api.partner.example
DNS: staging.partner.example
```

Dù certificate được ký bởi CA tin cậy và chưa hết hạn, nó **không đại diện cho inventory.partner.example**. Hostname verification phải thất bại.

### 5.1. Subject Alternative Name là nơi kiểm tra danh tính

Certificate hiện đại dùng extension `subjectAltName (SAN)` để chứa DNS names và IP addresses:

```text
X509v3 Subject Alternative Name:
    DNS:inventory.partner.example
    DNS:inventory-backup.partner.example
    IP Address:192.0.2.20
```

- Client gọi bằng DNS hostname thì cần SAN DNS phù hợp.
- Client gọi bằng IP literal thì certificate cần SAN IP tương ứng.
- `Host` HTTP header không thay thế TLS hostname verification.
- `CN` trong Subject không nên được dùng như cách sửa certificate thiếu SAN; certificate endpoint hiện đại cần SAN đúng.
- Wildcard chỉ match theo quy tắc hostname verification; `*.partner.example` không tự match `a.b.partner.example` và không match domain gốc `partner.example`.

### 5.2. SNI và hostname verification là hai việc liên quan nhưng khác nhau

`SNI` (Server Name Indication) cho phép client gửi hostname trong TLS ClientHello để server chọn certificate/virtual host phù hợp. Hostname verification kiểm tra certificate server chọn có đại diện cho hostname mà client yêu cầu không.

```text
URI host:          inventory.partner.example
TLS SNI:           inventory.partner.example
Certificate SAN:   DNS:inventory.partner.example
HTTP Host header:  inventory.partner.example
```

Nếu URI dùng IP nhưng HTTP Host header là DNS name, TLS có thể vẫn gửi SNI/verify theo IP tùy client; việc sửa `Host` header không tự làm certificate IP hợp lệ cho DNS. Dùng DNS URI đúng với certificate và DNS routing nếu contract cho phép.

### 5.3. Những nguyên nhân thực tế

- Base URL sai môi trường: production client gọi staging host.
- Load balancer trả certificate mặc định vì SNI thiếu/sai.
- DNS trỏ sang endpoint mới chưa cài certificate tương ứng.
- Client gọi IP literal trong khi certificate chỉ có SAN DNS.
- Redirect sang hostname khác nhưng client vẫn mang cấu hình trust/identity cũ.
- Private endpoint dùng DNS alias mới nhưng certificate chưa có SAN alias.
- Certificate được cấp cho wildcard khác phạm vi.

### 5.4. Cách sửa

- Sửa base URL/endpoint discovery về hostname được certificate bao phủ.
- Cấp lại certificate với SAN DNS/IP đúng cho mọi hostname thực tế.
- Cấu hình SNI/virtual host đúng ở load balancer nếu endpoint dùng SNI.
- Kiểm tra redirect target và allowlist host.
- Kiểm tra DNS records và mapping giữa hostname với certificate.
- Giữ endpoint identification/hostname verification bật.

**Không sửa bằng cách tắt hostname verification hoặc viết HostnameVerifier luôn trả true.** Điều đó cho phép server bất kỳ có certificate được trust giả danh Partner, phá vỡ xác thực danh tính server.

## 6. Certificate expired và not yet valid

Certificate X.509 có khoảng thời gian hiệu lực:

```text
Not Before: Dec 10 00:00:00 2026 GMT
Not After : Dec 11 23:59:59 2026 GMT
```

Nếu thời gian hiện tại nằm ngoài khoảng này, certificate không hợp lệ theo policy. Cần kiểm tra **mọi certificate liên quan trong chain**, không chỉ leaf:

- Leaf server certificate.
- Intermediate CA certificates.
- Trust anchor/root certificate nếu policy và implementation đánh giá validity.
- Client certificate trong mTLS, nếu có.

### 6.1. Nguyên nhân

- Partner quên renew leaf certificate trước NotAfter.
- Certificate mới đã được phát hành nhưng load balancer/pod vẫn serve certificate cũ.
- Một node trong cluster chưa reload certificate.
- Intermediate CA hết hạn dù leaf còn hạn.
- Container host clock sai hoặc NTP bị lệch.
- Truststore vẫn giữ CA/certificate cũ sau rotation.
- Client certificate mTLS đã hết hạn, server từ chối.
- Cert chain cũ dùng CA/algorithm đã bị JDK security policy loại bỏ.

### 6.2. Clock skew

`CertificateNotYetValidException` thường xuất hiện nếu certificate NotBefore ở tương lai so với clock client. Kiểm tra UTC time của host/container và NTP sync:

```bash
date -u
timedatectl status
```

Các lệnh trên dành cho Linux; Windows có công cụ thời gian hệ thống riêng. Trong container, clock thường kế thừa kernel host, nên cần kiểm tra node và container runtime theo platform.

Không chỉnh clock của application tùy tiện để “làm certificate còn hạn”. Đồng bộ thời gian đúng với NTP và xác nhận UTC timestamps.

### 6.3. Rotation phải có overlap

Một kế hoạch an toàn cho private CA/certificate rotation:

1. Công bố CA mới và xác minh fingerprint qua kênh tin cậy.
2. Thêm CA mới vào truststore client trước khi server đổi certificate, nếu trust model cần.
3. Deploy truststore mới tới toàn bộ instances và xác nhận checksum/version.
4. Đổi certificate server sang chain mới.
5. Kiểm tra tất cả nodes/regions đang serve certificate mới.
6. Quan sát handshake success và lỗi theo peer/instance.
7. Sau thời gian overlap đã định, loại bỏ CA cũ theo kế hoạch.
8. Kiểm tra client certificate mTLS riêng nếu có.
# PKIX path building failed, hostname mismatch và chứng thư hết hạn

## 7. Thu thập bằng chứng: kiểm tra chain và endpoint đang thực sự được serve

Đừng bắt đầu bằng cách sửa truststore. Trước tiên cần xác định **certificate nào được server gửi tới đúng client route**.

### 7.1. Dùng keytool xem certificate từ endpoint

```bash
keytool -printcert -sslserver inventory.partner.example:443 -v
```

Lệnh này hữu ích để xem certificate server được trình bày và các thuộc tính như Subject, Issuer, validity và extensions. Kết quả phụ thuộc kết nối trực tiếp từ máy đang chạy lệnh; nếu application đi qua proxy, service mesh hoặc egress gateway, cần kiểm tra cùng network path.

Kiểm tra truststore hiện có:

```bash
keytool -list -v -keystore partner-trust.p12 -storetype PKCS12
```

Không đặt password thật trực tiếp trong command line, shell history hoặc ticket. Để tool hỏi password tương tác hoặc lấy từ secret management theo policy. Kiểm tra alias, Subject/Issuer, SHA-256 fingerprint và validity; **tên file truststore không chứng minh nó chứa CA đúng**.

### 7.2. Dùng OpenSSL kiểm tra SNI và chain

Trên môi trường có OpenSSL:

```bash
openssl s_client \
  -connect inventory.partner.example:443 \
  -servername inventory.partner.example \
  -showcerts \
  -verify_return_error \
  -verify_hostname inventory.partner.example
```

Các flags quan trọng:

- `-connect`: host và port TCP.
- `-servername`: gửi SNI để server chọn đúng virtual host/certificate.
- `-showcerts`: hiển thị certificate list server gửi.
- `-verify_return_error`: yêu cầu xác minh lỗi không bị bỏ qua.
- `-verify_hostname`: xác minh hostname DNS theo tên được chỉ định.

OpenSSL có trust store mặc định khác JVM. Một kết quả OpenSSL thành công **không chứng minh** Java truststore đúng; nó chỉ cung cấp bằng chứng về chain/endpoint theo trust configuration của OpenSSL.

### 7.3. Kiểm tra certificate đã trích xuất

Nếu đã lưu leaf certificate vào `leaf.pem`:

```bash
openssl x509 -in leaf.pem -noout \
  -subject -issuer -dates \
  -ext subjectAltName \
  -fingerprint -sha256
```

Kiểm tra chain thủ công khi đã có root và intermediate:

```bash
openssl verify \
  -CAfile partner-root.pem \
  -untrusted partner-intermediates.pem \
  leaf.pem
```

Đảm bảo certificate lấy được đúng từ endpoint/route bị lỗi. Không lấy certificate từ email không xác minh hoặc URL ngẫu nhiên rồi import ngay vào truststore.

### 7.4. So sánh nhiều nodes/pods

Khi lỗi chỉ xảy ra ở một phần instances, thu thập từ từng replica:

- DNS resolution và endpoint IP được kết nối.
- Route qua proxy/service mesh/egress gateway.
- Certificate fingerprint, Subject, Issuer, SAN, NotBefore/NotAfter.
- JDK vendor/version/build và `java.home`.
- Truststore path/type/version/checksum và aliases đã load.
- Pod start time, image digest và mounted secret/config version.
- Kết quả TLS handshake tới từng backend nếu có thể kiểm tra an toàn.

Nếu load balancer có nhiều nodes với certificate khác nhau, một request có thể ngẫu nhiên thành công/thất bại tùy node. **Một lần `openssl s_client` thành công không chứng minh mọi backend đều có cùng certificate.**

## 8. Xác định truststore mà JVM thật sự sử dụng

JVM có thể dùng default truststore của runtime, hoặc truststore do process cấu hình qua system properties:

```text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStoreProvider
javax.net.ssl.trustStorePassword
```

Nếu không đặt truststore, JSSE thường tìm truststore mặc định theo quy tắc runtime, chẳng hạn `jssecacerts` hoặc `cacerts` trong JDK security directory. Đừng giả định mọi image/container có cùng file hoặc cùng CA set.

### 8.1. Quan sát runtime properties an toàn

Ở startup diagnostics, có thể ghi:

```java
String javaHome = System.getProperty("java.home");
String trustStorePath =
        System.getProperty("javax.net.ssl.trustStore");
String trustStoreType =
        System.getProperty("javax.net.ssl.trustStoreType");

logger.info(
        "tls_runtime java_home={} truststore_configured={} "
      + "truststore_type={}",
        safeRuntimePath(javaHome),
        trustStorePath != null && !trustStorePath.isBlank(),
        trustStoreType);
```

`safeRuntimePath` là helper của ứng dụng nếu policy yêu cầu che đường dẫn. **Không log `javax.net.ssl.trustStorePassword`**, secret contents hoặc private key. Có thể log truststore version/checksum đã tính trước, không log password hay file bytes.

### 8.2. Global truststore và truststore riêng cho từng Partner

Dùng system property `javax.net.ssl.trustStore` thay đổi trust behavior của process và có thể ảnh hưởng các HTTPS clients khác. Điều này có thể phù hợp khi toàn ứng dụng dùng một corporate trust policy chung, nhưng nguy hiểm nếu một integration cần private CA riêng.

Khi nhiều Partner có trust requirements khác nhau, ưu tiên:

- Tạo `SSLContext` riêng cho từng client.
- Gắn context đó vào JDK HttpClient/Apache/Netty connector tương ứng.
- Giới hạn client theo host/route allowlist.
- Không chia sẻ context rộng hơn trust model cho phép.
- Ghi rõ ownership và lifecycle khi certificate/truststore rotate.

### 8.3. Truststore password và secret lifecycle

Truststore chứa public CA certificates nên password chủ yếu bảo vệ integrity/định dạng store và policy truy cập file; nó không phải private key password cho server. Tuy vậy, vẫn bảo vệ secret theo chuẩn nội bộ:

- Không hardcode trong source/config repo.
- Không truyền qua command line hoặc environment dump không kiểm soát.
- Mount từ secret manager với quyền đọc tối thiểu.
- Không log password hoặc nội dung file.
- Kiểm tra load failure phải fail fast nếu custom truststore là bắt buộc; tránh silent fallback về truststore rộng hơn.

## 9. JDK HttpClient: cấu hình trust anchors riêng bằng SSLContext

Ví dụ dưới đây tải một PKCS12 truststore chỉ chứa CA certificate được duyệt. Password lấy từ secret provider; code không chứa password literal.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.net.http.HttpClient;
import java.time.Duration;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

char[] password = secretProvider.readTrustStorePassword();

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/partner-trust.p12"))) {
    trustStore.load(in, password);
}

TrustManagerFactory trustManagers =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext partnerSslContext = SSLContext.getInstance("TLS");
partnerSslContext.init(
        null,
        trustManagers.getTrustManagers(),
        new SecureRandom());

HttpClient partnerClient = HttpClient.newBuilder()
        .sslContext(partnerSslContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`secretProvider` là abstraction của ứng dụng, không phải JDK API. Cần xóa/clear mảng password sau khi load nếu lifecycle và thư viện cho phép; không biến nó thành String bất biến rồi để tồn tại lâu. Không chia sẻ truststore/password với log context.

### 9.1. Hostname verification vẫn phải bật

Custom `SSLContext` ở ví dụ trên thay đổi trust managers. Nó **không yêu cầu** tắt endpoint identity verification. JDK HttpClient thực hiện xác minh hostname HTTPS theo mặc định. Nếu ứng dụng tự tùy chỉnh `SSLParameters`, không được xóa endpoint identification algorithm hoặc thay nó bằng verifier luôn trả true.

Không dùng các workaround như:

```java
// CẤM: minh họa cấu hình không an toàn, không đưa vào ứng dụng.
trustAllManager();
disableHostnameVerification();
```

Nếu chain được trust nhưng hostname sai, sửa URL/SAN/SNI theo contract; thêm CA không giải quyết identity mismatch.

### 9.2. Khi nào dùng default truststore?

Nếu Partner dùng public CA phổ biến, ưu tiên default truststore của một JDK patch đã được cập nhật. Đừng tạo custom truststore chỉ chứa một CA rồi vô tình làm mất toàn bộ public CA roots cần cho các endpoints khác. Nếu dùng custom store, cần quyết định rõ:

- Truststore là **thay thế** default trust anchors hay được **kết hợp** với chúng?
- Integration này có cần trust public endpoints khác không?
- Có policy để cập nhật root CA theo lifecycle của JDK không?
- Có thể rollback version truststore nhanh không?

Việc kết hợp default roots và private roots phải được thực hiện tường minh trong trust manager design; không nên mặc định mọi custom store tự merge với `cacerts`.

## 10. Spring RestClient: truststore đi qua request factory

`RestClient` là facade. TLS configuration phụ thuộc `ClientHttpRequestFactory` được sử dụng. Nếu factory dùng JDK HttpClient, có thể tái sử dụng `SSLContext` ở mục 9:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkHttpClient = HttpClient.newBuilder()
        .sslContext(partnerSslContext)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkHttpClient);
requestFactory.setReadTimeout(Duration.ofSeconds(5));

RestClient partnerRestClient = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(requestFactory)
        .build();
```

Điểm cần nhớ:

- `partnerSslContext` là context đã load trust anchors.
- `baseUrl` phải dùng DNS hostname có trong SAN.
- Không thêm custom hostname verifier luôn trả true.
- `setReadTimeout` không sửa lỗi PKIX/hostname; nó chỉ liên quan timeout response theo request factory.
- Builder nên được tạo/reuse theo vòng đời ứng dụng, không tạo mới mỗi request.
- Khi dùng Spring Boot auto-configured `RestClient.Builder`, kiểm tra custom request factory có giữ các interceptors/observations cần thiết không.

Nếu RestClient dùng Apache HttpClient 5, cấu hình TLS phải đi vào Apache connection manager/SSL strategy tương ứng, không phải `JdkClientHttpRequestFactory`.

## 11. Apache HttpClient 5: cấu hình SSLContext vào TLS strategy

Với Apache HttpClient 5 classic, có thể tạo `SSLContext` từ truststore rồi gắn vào TLS strategy của connection manager. Ví dụ theo API của các bản HC5 hiện đại; đối chiếu minor version và BOM dự án trước khi biên dịch:

```java
import javax.net.ssl.SSLContext;
import java.security.KeyStore;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.core5.ssl.SSLContexts;

SSLContext apacheSslContext = SSLContexts.custom()
        .loadTrustMaterial(partnerTrustStore, null)
        .build();

var tlsStrategy = ClientTlsStrategyBuilder.create()
        .setSslContext(apacheSslContext)
        .buildClassic();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setTlsSocketStrategy(tlsStrategy)
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(32)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();
```

`partnerTrustStore` là `KeyStore` đã được load từ nguồn tin cậy. Các method TLS strategy/connection manager thay đổi theo Apache HttpClient 5 minor versions; nếu API dự án dùng khác, cấu hình đúng TLS strategy tương đương, **không** bỏ xác minh certificate/hostname để làm ví dụ biên dịch.

Khi gắn Apache client vào Spring:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(factory)
        .build();
```

### 11.1. Pool và certificate rotation

Connection pool có thể chứa các TLS connections đã handshake với certificate cũ. Sau khi đổi truststore hoặc server certificate:

- Client có thể tiếp tục dùng các connection đang mở; chúng không nhất thiết handshake lại ngay.
- Connection idle/TTL eviction ảnh hưởng thời điểm client nhìn thấy certificate mới.
- SSLContext/TrustManagerFactory đã tạo thường không tự đọc lại file truststore khi file thay đổi.
- Tạo context mới có thể cần xây client/connection manager mới và chuyển traffic có kiểm soát.
- Đóng pool cũ chỉ sau khi request đang chạy hoàn tất hoặc đã xử lý cancellation/timeout an toàn.

Đừng chỉ ghi đè file truststore trên disk rồi cho rằng mọi JVM object đã reload.

## 12. Spring WebClient và Reactor Netty: trust manager cho connector

`WebClient` không tự định nghĩa TLS engine; khi dùng Reactor Netty, cấu hình đi qua Netty `SslContext` và Reactor Netty `HttpClient`.

Ví dụ dùng cùng trust manager factory đã load:

```java
import javax.net.ssl.TrustManagerFactory;

import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import reactor.netty.http.client.HttpClient;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

SslContext nettySslContext = SslContextBuilder.forClient()
        .trustManager(trustManagers)
        .build();

HttpClient reactorHttpClient = HttpClient.create()
        .secure(ssl -> ssl.sslContext(nettySslContext));

WebClient partnerWebClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(reactorHttpClient))
        .build();
```

Ở đây `trustManagers` là `TrustManagerFactory` đã khởi tạo từ truststore. Kiểm tra API Netty/Reactor Netty theo version; `SslContextBuilder` có overload nhận `TrustManagerFactory` ở các bản Netty thông dụng. Reactor Netty HTTPS client giữ hostname verification mặc định; không override TLS handler để tắt endpoint verification.

### 12.1. Phân biệt lỗi TLS với lỗi reactive pipeline

Một TLS handshake failure có thể phát thành `WebClientRequestException` hoặc lỗi transport được bọc trong reactive chain. Nó xảy ra trước khi có `ClientResponse`. Vì vậy:

- `ExchangeFilterFunction` không thể đọc HTTP status/body khi handshake thất bại.
- `onStatus` không xử lý PKIX/hostname failure vì `onStatus` chỉ xử lý HTTP response status.
- Retry filter không nên retry liên tục một lỗi certificate không đổi.
- Log exception category/cause type đã sanitize; không ghi raw request URI hoặc secret.
- Error mapping cần phân biệt `tls_trust_failure`, `tls_identity_failure` và HTTP 4xx/5xx.

Nếu custom connector có TLS config khác default WebClient builder, test phải sử dụng đúng connector đó. Một test dùng `WebClient.create()` mặc định có thể pass trong khi production builder dùng custom truststore sai.

## 13. mTLS: server certificate và client certificate là hai identity khác nhau

Một số Partner yêu cầu **mutual TLS**: ngoài việc client xác minh server, client còn phải trình client certificate để server xác minh.

```mermaid
sequenceDiagram
    participant C as Java Client
    participant S as Partner Server
    C->>S: ClientHello
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server chain and SAN
    C->>S: Client certificate + proof of private key
    S->>S: Verify client certificate and authorization
    S-->>C: Handshake Finished
    Note over C,S: Both identities accepted
    C->>S: HTTP request
```

Truststore client dùng để xác minh server; client keystore chứa private key/certificate để trình bày identity client. Partner server có truststore riêng để xác minh client certificate. Hai phía có thể sử dụng CA khác nhau.

### 13.1. Dấu hiệu phân biệt

- Client không trust server CA: Java client thường có PKIX path building error khi xác minh server.
- Server không trust client certificate: server có thể gửi alert như `bad_certificate`/`certificate_unknown` hoặc đóng handshake; client thấy handshake failure tổng quát.
- Client không có certificate phù hợp khi server yêu cầu: có thể nhận `certificate_required`/handshake failure.
- Client certificate hết hạn: server từ chối identity client.
- Client certificate không có private key tương ứng: client không chứng minh được quyền sở hữu key.

Không import client certificate vào truststore client rồi mong nó tự được trình lên server. Client identity cần private key trong keystore và key manager phù hợp.

### 13.2. Cấu hình keystore cho mTLS

JDK `SSLContext` có thể khởi tạo cả `KeyManagerFactory` và `TrustManagerFactory`:

```java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/partner-client-identity.p12"))) {
    clientKeyStore.load(in, clientStorePassword);
}

KeyManagerFactory keyManagers =
        KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeyStore, clientKeyPassword);

SSLContext mtlsContext = SSLContext.getInstance("TLS");
mtlsContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

`clientStorePassword` và `clientKeyPassword` lấy từ secret manager. Không dùng chung password literal hoặc private key giữa môi trường. Nếu cùng SSLContext chứa nhiều client identities, cần alias selection policy phù hợp; tốt nhất tách context/client theo Partner identity khi trust boundary khác nhau.

## 14. TLS inspection proxy, DNS và SNI: kiểm tra đúng đường đi

Một số mạng enterprise có TLS inspection. Khi đó client không trực tiếp nhìn certificate public CA của Partner mà nhìn certificate do proxy tạo lại và ký bằng corporate CA.

Nếu corporate CA không có trong JVM truststore, Java báo PKIX path building failed. Điều này không có nghĩa nên import bất kỳ CA nào tìm được trên mạng. Cần:

1. Xác nhận egress route/proxy theo network team.
2. Lấy corporate root CA từ kênh phân phối được quản trị và xác minh fingerprint.
3. Xác nhận policy cho phép ứng dụng này đi qua TLS inspection.
4. Cập nhật trust anchors đúng scope nếu được phê duyệt.
5. Nếu không được phép inspect Partner traffic, cấu hình bypass/allowlist theo security policy.
6. Kiểm tra proxy không thay hostname/SAN hoặc làm hỏng mTLS.

### 14.1. DNS có thể đưa request tới nhiều certificate endpoints

Load balancer có thể có nhiều IP. Nếu một backend serve certificate mới, backend khác serve certificate cũ, lỗi xảy ra theo xác suất:

```text
inventory.partner.example
  -> 203.0.113.10 (certificate current)
  -> 203.0.113.11 (certificate expired)
  -> 203.0.113.12 (SAN missing alias)
```

Ví dụ IP thuộc dải tài liệu minh họa. Khi điều tra:

- Resolve DNS từ pod bị lỗi.
- Xác định egress proxy/load balancer và endpoint thực tế.
- Kiểm tra certificate trên từng node/IP với SNI hostname đúng.
- So sánh certificate fingerprint theo node/region.
- Không bypass DNS/hostname verification chỉ để ép traffic sang một IP.

### 14.2. Redirect sang hostname khác

Một endpoint có thể trả 301/302/307/308 sang host khác. Redirect target cần certificate hợp lệ cho hostname mới. Kiểm tra:

- Redirect có nằm trong contract/allowlist?
- Client có follow redirect tự động không?
- Host mới có SAN đúng và trust chain hợp lệ?
- Authorization có bị forward qua cross-host redirect không?
- Method/body có thay đổi theo status/client semantics không?

Tắt redirects trong triage có thể giúp thấy lỗi đầu tiên; production redirect policy cần được thiết kế rõ ràng.

## 15. Runbook chẩn đoán: đi từ symptom tới bằng chứng

### 15.1. Bước 1 — Xác định lỗi ở đúng hop

Thu thập:

- Service/pod/container và JDK vendor/version/build.
- Integration alias, scheme/hostname/port (không cần log query/token).
- Timestamp UTC và request/trace correlation an toàn.
- HTTP client implementation/request factory/connector.
- Có proxy, service mesh, TLS termination hay DNS load balancer không?
- Exception class và cause types, không cần raw secret-bearing message.

Xác định client có nhận HTTP status hay không. Nếu TLS handshake failure xảy ra trước HTTP, status phải là **không có response**, không gán 500 giả.

### 15.2. Bước 2 — Xem cause chain

Phân loại:

- PKIX/path builder → trust chain.
- SAN/hostname → endpoint identity.
- Expired/not-yet-valid → validity và clock.
- Protocol/cipher → TLS negotiation/policy.
- mTLS alert → client identity/peer validation.
- Generic handshake failure → cần debug handshake và logs hai phía.

Không retry hoặc tăng timeout trước khi biết nhóm lỗi.

### 15.3. Bước 3 — Xác nhận endpoint và chain

Từ cùng network path của pod:

- Kiểm tra DNS/endpoint IP.
- Chạy keytool/openssl với SNI đúng.
- Thu chain server gửi, SAN, issuer, fingerprint và validity.
- Kiểm tra từng backend/region nếu có nhiều IP.
- So sánh kết quả giữa pod lỗi và pod chạy được.

### 15.4. Bước 4 — Xác nhận JVM trust configuration

- `java.home`, JDK vendor/build.
- Có `javax.net.ssl.trustStore` hay không.
- File tồn tại, format đúng, mounted read-only và có quyền đọc.
- Truststore alias/fingerprint chứa CA cần thiết.
- Không vô tình dùng truststore rỗng/custom store chỉ có một CA khi client còn gọi các public endpoints.
- Không log password, private key hay full store contents.

### 15.5. Bước 5 — Kiểm tra SAN, validity, clock và mTLS

- DNS hostname URI khớp SAN.
- IP literal cần SAN IP.
- Certificate leaf và intermediate còn hạn.
- Clock node/container chính xác.
- Nếu mTLS: client certificate, chain, EKU, private key, alias và validity.
- Xác minh Partner đã cài certificate mới trên **mọi** backend.

### 15.6. Bước 6 — Sửa đúng nơi và verify

- Server thiếu intermediate → sửa certificate bundle trên server/load balancer.
- CA nội bộ chưa trust → thêm CA đã xác minh vào đúng truststore/client scope.
- Hostname mismatch → sửa DNS/base URL hoặc cấp certificate SAN đúng.
- Expired cert → renew/roll out certificate server; nếu client cert expired thì rotate client identity.
- Clock sai → khôi phục NTP/host time.
- Proxy inspection → sửa route/trust policy theo network/security owner.

Sau khi sửa, test từ cùng pod image/config, quan sát handshake thành công, request HTTP đúng, và theo dõi error rate theo từng replica.

## 16. JSSE debug và logging an toàn

Khi exception cause chưa đủ, có thể bật JSSE debug **tạm thời trong staging hoặc một replica canary**:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Debug có thể rất lớn, ảnh hưởng hiệu năng và chứa metadata của handshake/certificate. Cần:

- Bật trong thời gian ngắn, có người chịu trách nhiệm.
- Giới hạn log volume/retention và quyền đọc.
- Không bật toàn bộ debug cho mọi pod production khi chưa đánh giá.
- Tắt sau khi thu thập đủ bằng chứng.
- Không log keystore passwords/private keys hoặc request bodies.
- Redact host/customer context theo policy nếu log đi ra nền tảng tập trung.

### 16.1. Structured error categories

Một taxonomy hữu ích:

| Category | Ý nghĩa | Có HTTP status không? |
|---|---|---|
| `tls_trust_failure` | PKIX/trust path không hợp lệ | Không |
| `tls_identity_failure` | SAN/hostname verification fail | Không |
| `tls_certificate_expired` | Certificate hết hạn | Không |
| `tls_certificate_not_yet_valid` | NotBefore trong tương lai | Không |
| `tls_protocol_failure` | Version/cipher/handshake negotiation | Không |
| `mtls_client_identity_failure` | Client certificate/key bị từ chối | Thường không |
| `dns_failure` | DNS resolution fail trước kết nối | Không |
| `connect_timeout` | TCP connect không hoàn tất | Không |
| `http_4xx` / `http_5xx` | Đã nhận HTTP response | Có |
| `unknown_tls_failure` | Chưa đủ bằng chứng phân loại | Không |

Không phân loại mọi `SSLHandshakeException` thành PKIX. Dùng cause types/messages đã sanitize để phân biệt, hoặc ghi `unknown_tls_failure` khi chưa đủ bằng chứng.

### 16.2. Metrics và alerts

Theo dõi:

- TLS handshake failures theo peer service, client implementation, pod/image/JDK version.
- PKIX, hostname mismatch, expired/not-yet-valid categories.
- Certificate expiry horizon (ví dụ còn 30/14/7 ngày) từ inventory/monitoring có thẩm quyền.
- Truststore version/checksum đã deploy.
- TLS handshake duration và success ratio.
- New connections vs reused connections.
- mTLS client certificate expiry/rotation.
- Error split theo region, node, proxy route và Partner endpoint.

Metric labels không nên chứa raw URL, token, full certificate PEM, customer ID hay exception message. Host/service label dùng alias có kiểm soát.

## 17. Remediation: cách khắc phục an toàn và các cách tuyệt đối tránh

### 17.1. PKIX path building failed

**Được phép sau khi xác minh:**

- Cài đúng intermediate chain ở server.
- Thêm private root CA đúng vào truststore của integration.
- Deploy truststore versioned và kiểm tra tất cả instances.
- Cập nhật JDK CA bundle nếu runtime quá cũ theo quy trình.
- Sửa proxy/egress trust policy.
- Recreate SSLContext/client khi cần để áp dụng truststore mới.

**Không làm:**

- Import certificate ngẫu nhiên từ endpoint khác hoặc email không xác minh.
- Trust mọi certificate bằng custom `X509TrustManager`.
- Tắt validation để “chạy tạm”.
- Dùng truststore chứa mọi certificate không rõ nguồn.
- Chỉ restart một pod nếu các replicas khác vẫn dùng config sai.

### 17.2. Hostname mismatch

**Được phép:**

- Dùng đúng DNS hostname trong SAN.
- Cấp lại certificate có SAN chính xác.
- Sửa SNI/virtual host/load balancer.
- Sửa endpoint discovery/DNS alias theo contract.

**Không làm:**

- Tắt hostname verification.
- Dùng `NoopHostnameVerifier`.
- Override endpoint identification algorithm thành null.
- Gọi bằng IP rồi đặt HTTP Host header để che mismatch.
- Cho redirect tới hostname bất kỳ mang Authorization.

### 17.3. Certificate expired/not yet valid

**Được phép:**

- Renew và triển khai certificate mới trên mọi backend.
- Cập nhật trust chain/CA theo rotation plan.
- Sửa NTP/clock skew.
- Rotate client certificate riêng cho mTLS.
- Thiết lập alert expiry trước ngày hết hạn.

**Không làm:**

- Tăng timeout hoặc retry.
- Lùi clock của ứng dụng để certificate cũ có vẻ còn hạn.
- Bỏ kiểm tra validity.
- Chỉ thay file trên disk mà không xác nhận process đã reload.
- Xóa CA cũ trước khi mọi server/client hoàn tất rotation.

### 17.4. Retry không sửa được certificate

TLS handshake failure thường là lỗi cấu hình bền vững. Retry có thể chỉ làm:

- Tăng load DNS/TCP/TLS và log volume.
- Làm cạn connection attempts/worker slots.
- Tạo noise khiến sự cố khó điều tra.
- Che mất tỷ lệ lỗi thực nếu metrics chỉ đếm operation cuối.

Có thể retry một số lỗi transient mạng theo policy riêng, nhưng PKIX, hostname mismatch và expired certificate phải được xử lý như **configuration/security incidents**. Nếu load balancer có backend certificate không đồng nhất, retry đôi lúc thành công chỉ là dấu hiệu deployment không đồng bộ, không phải remediation.

## 18. Kiểm thử TLS failures trong môi trường local

Một test suite cần CA test riêng, certificate giả lập và HTTPS server cục bộ. Không sử dụng Partner private key/certificate thật trong tests.

### 18.1. Kịch bản test

| Scenario | Cách tạo | Expected behavior |
|---|---|---|
| Trusted CA + SAN đúng + còn hạn | Test server certificate ký bởi CA đã trust | TLS handshake thành công |
| Unknown CA | Dùng test CA không có trong truststore | PKIX/trust failure, không HTTP status |
| Missing intermediate | Server chỉ gửi leaf khi chain yêu cầu intermediate | Path validation fail nếu không thể build |
| Hostname mismatch | Certificate SAN chỉ có `wrong.test` | Hostname verification failure |
| Expired leaf | Test certificate có NotAfter trong quá khứ | Certificate validity failure |
| Not-yet-valid | NotBefore trong tương lai, clock test phù hợp | Validity failure |
| Wrong SNI | Server chọn default virtual host certificate | Identity mismatch nếu SAN không match |
| Trusted corporate proxy CA | Test proxy re-sign certificate bằng CA test | Thành công chỉ khi CA đúng được trust |
| mTLS missing client cert | Server yêu cầu client certificate | Handshake/auth failure theo server policy |
| mTLS valid client cert | Client keypair do test CA cấp, server trust CA đó | Handshake thành công |
| mTLS expired client cert | Client cert fixture hết hạn | Server từ chối client identity |
| TLS version incompatible | Client/server test config không có version chung | Protocol negotiation failure |

### 18.2. Tạo test CA và certificate

Có thể dùng OpenSSL trong môi trường test để tạo một CA riêng và leaf certificate cho hostname test. Private key test chỉ dùng trong local/CI và không được tái sử dụng ở production.

Ví dụ quy trình tổng quát:

```bash
# Tạo test root CA (chỉ dùng trong test).
openssl req -x509 -newkey rsa:3072 \
  -keyout test-ca.key \
  -out test-ca.pem \
  -days 365 \
  -nodes \
  -subj "/CN=Local Integration Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Tạo private key và CSR cho server test.
openssl req -newkey rsa:2048 \
  -nodes \
  -keyout server.key \
  -out server.csr \
  -subj "/CN=localhost"
```

Khi ký CSR, dùng extension file có:

```text
subjectAltName=DNS:localhost,IP:127.0.0.1
extendedKeyUsage=serverAuth
keyUsage=digitalSignature,keyEncipherment
```

Sau đó ký certificate bằng CA test và cấu hình local HTTPS server dùng private key/certificate. Import **test CA public certificate** vào truststore test:

```bash
keytool -importcert \
  -alias local-integration-test-ca \
  -file test-ca.pem \
  -keystore test-trust.p12 \
  -storetype PKCS12
```

Lệnh sẽ yêu cầu xác nhận và password theo cấu hình test. Không tự động chấp nhận fingerprint mà không kiểm tra trong pipeline. Không commit `test-ca.key`/`server.key` dùng ngoài môi trường test; secrets test vẫn phải được bảo vệ.

### 18.3. Test JDK HttpClient và Spring clients

- Tạo JDK HttpClient với SSLContext truststore đúng; gọi hostname SAN hợp lệ và assert HTTP 200.
- Dùng truststore rỗng/CA sai; assert exception cause thuộc trust failure.
- Dùng cùng certificate nhưng gọi hostname khác; assert hostname verification fail.
- Với RestClient, kiểm thử request factory dùng đúng SSLContext, không chỉ test một builder khác.
- Với WebClient, kiểm thử đúng Reactor Netty connector và SslContext trong production wiring.
- Với Apache 5, test đúng TLS strategy/connection manager và hostname verification.
- Test response không được phát ra khi handshake fail; HTTP server không nhận application request.
- Assert category/status logging: TLS failure không có HTTP status; không log token, query, body hoặc private key path.

**Không chỉ mock `SSLHandshakeException` ở unit test.** Mock hữu ích để kiểm tra error mapping, nhưng chỉ local TLS server mới kiểm chứng trust chain và hostname verification thật.

## 19. Incident playbook: PKIX/hostname/expiry trong production

### 19.1. 0–5 phút: xác định phạm vi

1. Xác định endpoint/service và số replicas bị lỗi.
2. Kiểm tra thời điểm bắt đầu, deploy/rotation gần nhất.
3. Phân loại cause: trust, hostname, validity, mTLS hay protocol.
4. Xác nhận có HTTP response hay handshake fail trước HTTP.
5. Không bật retry vô hạn hoặc tắt TLS verification để giảm alert.

### 19.2. 5–15 phút: thu bằng chứng

1. Lấy JDK vendor/version/build và runtime image.
2. Lấy DNS/route/proxy path từ pod bị ảnh hưởng.
3. Kiểm tra SNI, certificate chain, SAN, fingerprint và validity.
4. Kiểm tra truststore path/version/aliases được process load.
5. So sánh pod lỗi với pod chạy được.
6. Nếu cần, bật JSSE debug ở một canary trong thời gian ngắn.
7. Thu server/load balancer logs để kiểm tra client certificate nếu mTLS.

### 19.3. 15–30 phút: remediation theo owner

| Bằng chứng | Owner thường phối hợp | Hành động |
|---|---|---|
| Server thiếu intermediate | Partner/edge team | Sửa full chain |
| Private CA mới | PKI/security/platform | Xác minh fingerprint, phân phối truststore |
| SAN sai | Partner DNS/certificate owner | Cấp lại cert hoặc sửa endpoint |
| Leaf/intermediate expired | Certificate owner | Renew và roll out toàn bộ nodes |
| NotYetValid/clock skew | Platform/SRE | Khôi phục NTP/time sync |
| mTLS client cert expired | Integration/security owner | Rotate client keystore/certificate |
| TLS inspection CA đổi | Network/security | Xác minh corporate CA và policy route |
| JDK runtime cũ | Platform/runtime owner | Nâng patch theo change process |

### 19.4. Khôi phục và xác minh

- Deploy fix bằng canary trước nếu có thể.
- Kiểm tra TLS handshake từ đúng runtime/container image.
- Xác minh mọi replica/region có cùng truststore version.
- Chạy smoke test HTTPS và kiểm tra application request/response.
- Theo dõi TLS failure rate, connection reuse và upstream error rate.
- Giữ CA cũ trong overlap period nếu rotation plan yêu cầu.
- Ghi incident timeline, certificate fingerprints và remediation.
- Xóa/tắt temporary JSSE debug và thu hồi file test/secret không còn cần.

### 19.5. Rollback có kiểm soát

Nếu truststore mới làm mất CA cần thiết hoặc certificate server rollout lỗi:

- Rollback về **truststore version đã xác minh trước đó**, không về trust-all.
- Giữ certificate mới/CA mới trong overlap nếu nó đã được một phần fleet sử dụng.
- Rollback server certificate theo owner và xác minh chain/SAN/validity.
- Không rollback bằng cách tắt hostname verification.
- Sau rollback, kiểm tra mọi nodes và connection pools; existing TLS connections có thể giữ state cũ.
- Ghi rõ rollback không sửa nguyên nhân gốc và theo dõi lại certificate expiry/rotation.

## 20. Những sai lầm thường gặp

- **“PKIX path building failed thì tăng timeout.”** TLS trust validation không được sửa bằng timeout.
- **“Retry sẽ tự hết.”** Lỗi CA/SAN/expiry thường bền vững; retry chỉ tăng tải.
- **“Browser mở được URL nên JVM phải tin.”** Browser và JVM có trust stores, proxy route và chain building khác nhau.
- **“Import leaf cert là giải pháp lâu dài.”** Thường cần trust anchor đúng và server gửi intermediate đầy đủ.
- **“Truststore và keystore là một.”** Truststore xác minh peer; keystore chứa identity/private key local.
- **“Thêm certificate bất kỳ vào cacerts.”** Trust anchors phải được xác minh qua kênh tin cậy.
- **“Hostname mismatch có thể sửa bằng header Host.”** TLS identity được kiểm tra trước HTTP request.
- **“SNI chính là hostname verification.”** SNI chọn virtual host; hostname verification xác minh identity.
- **“SAN sai thì tắt verifier.”** Làm mất xác thực server và mở nguy cơ MITM.
- **“Certificate leaf còn hạn nghĩa chain hợp lệ.”** Intermediate hoặc client certificate có thể hết hạn.
- **“Đổi file truststore trên disk là JVM tự reload.”** SSLContext/TrustManager thường đã nạp state; cần lifecycle rõ.
- **“Mọi pods dùng cùng Docker image nên truststore giống nhau.”** Mounted secrets/config/runtime properties có thể khác.
- **“OpenSSL success chứng minh Java success.”** OpenSSL và JVM có trust stores, TLS stacks và proxy routes khác.
- **“Mọi SSLHandshakeException là PKIX.”** Có thể là SAN, validity, mTLS, protocol hoặc cipher.
- **“PKIX luôn là server certificate.”** Trong mTLS, server cũng xác minh client certificate.
- **“JDK HttpClient, Apache 5 và Reactor Netty dùng chung custom truststore tự động.”** Mỗi client cần được cấu hình SSLContext/TLS strategy/connector tương ứng.
- **“Tắt certificate validation trong staging không sao.”** Cấu hình không an toàn dễ bị copy sang production.
- **“Một lần openssl s_client thành công là mọi backend đều đúng.”** DNS/LB có thể có nhiều nodes và certificate không đồng nhất.
- **“Server đã renew là mọi client hết lỗi ngay.”** Một số nodes/pods, pool hoặc SSLContext vẫn dùng state cũ.
- **“Mã HTTP 503 trong log nghĩa Partner trả 503.”** Có thể là proxy response khi proxy không kết nối được upstream TLS; phải xác định hop.

## 21. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** `PKIX path building failed`, hostname mismatch và certificate expired đều xảy ra ở lớp TLS, trước khi HTTP request được xử lý. PKIX tập trung vào trust path; hostname mismatch tập trung vào danh tính DNS/IP trong SAN; expired/not-yet-valid tập trung vào khoảng hiệu lực và clock. mTLS bổ sung identity của client và có thể tạo lỗi ở phía server khi server xác minh certificate client.

Điều tra đúng cần xem cause chain, certificate chain server thực sự gửi, SAN, validity, SNI, truststore của đúng JVM/container, proxy route và mTLS configuration. Khắc phục bằng CA đã xác minh, intermediate chain đầy đủ, hostname/SAN đúng, certificate rotation có overlap và clock chính xác. **Không tắt certificate validation/hostname verification và không dùng trust-all manager.**

### Câu hỏi tự kiểm tra

1. Vì sao PKIX path building failed thường xảy ra trước khi client nhận HTTP status?
2. Truststore khác keystore ở vai trò và loại material như thế nào?
3. Vì sao server nên gửi intermediate certificates nhưng thường không cần gửi root CA?
4. Certificate được CA tin cậy và chưa hết hạn nhưng SAN sai hostname sẽ xảy ra lỗi gì?
5. Host header có thể sửa hostname mismatch ở TLS handshake không? Vì sao?
6. SNI giúp server chọn certificate như thế nào, và khác hostname verification ra sao?
7. Vì sao `openssl s_client` thành công chưa chứng minh Java truststore đã đúng?
8. Những nguyên nhân nào làm một số pods PKIX fail trong khi pods khác hoạt động?
9. Certificate leaf còn hạn nhưng intermediate hết hạn có thể gây lỗi gì?
10. `CertificateNotYetValidException` liên quan NotBefore và clock skew thế nào?
11. Vì sao retry/connect timeout không sửa được expired certificate?
12. Trong mTLS, client cần truststore và keystore cho hai mục đích gì?
13. JDK HttpClient nhận custom SSLContext như thế nào?
14. Vì sao RestClient TLS config phụ thuộc request factory?
15. WebClient với Reactor Netty cần gắn trust manager vào thành phần nào?
16. Sau khi thay truststore file, tại sao cần xem xét SSLContext và connection pool lifecycle?
17. Làm thế nào kiểm tra SNI và certificate của từng backend phía sau load balancer?
18. Những bằng chứng nào cần thu thập trước khi thêm private CA vào truststore?
19. Vì sao tắt hostname verification tạo nguy cơ man-in-the-middle?
20. Một incident TLS nên có bước xác minh nào trước khi kết thúc và đóng alert?
