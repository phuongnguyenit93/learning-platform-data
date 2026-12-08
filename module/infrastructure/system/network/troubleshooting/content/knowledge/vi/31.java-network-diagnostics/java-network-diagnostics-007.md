# Đối chiếu trust store, key store và SNI giữa Java với công cụ dòng lệnh

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích chính xác vai trò của **trust store**, **key store**, **TLS server certificate**, **client certificate**, **private key**, **trust anchor** và **certificate chain** trong Java JSSE.
- Vẽ một phiên kết nối HTTPS/mTLS từ Java application qua DNS, TCP, TLS ClientHello/SNI, kiểm tra chứng thư, tùy chọn xác thực client, ALPN rồi tới HTTP/gRPC; tách lỗi mạng khỏi lỗi TLS.
- Phân biệt **trustworthiness/path validation** (chuỗi chứng thư tới một trust anchor) với **hostname verification** (SAN khớp tên mà ứng dụng định kết nối) và **SNI** (tên được đưa vào ClientHello để server chọn certificate/backend).
- Xác định Java runtime thực sự sử dụng trust store/key store nào: `java.home`, default `jssecacerts`/`cacerts`, JVM `-Djavax.net.ssl.*`, custom `SSLContext`, SSL bundles, framework HTTP client và container runtime.
- So cùng một đích bằng **`curl`, `openssl s_client`, `keytool` và một Java HTTPS client** mà không thay đổi SNI/Host/proxy/CA trust ngoài ý muốn.
- Đọc an toàn `javax.net.debug`, `java.security.debug=certpath`, Java exception chains, certificate fingerprints, SAN, validity, EKU, key usage và issuer/intermediate CA để tìm lỗi có bằng chứng.
- Chẩn đoán các trường hợp: `curl` PASS/Java `PKIX path building failed`; Java trusted chain nhưng `No subject alternative DNS name matching`; IP literal thiếu SNI; server thiếu intermediate; mTLS thiếu client key; alias chọn sai; truststore sai runtime; proxy TLS inspection; TLS version/algorithm restrictions; clock skew.
- Thiết kế ma trận phép thử giữ nguyên **FQDN, IP, TCP port, SNI, URL authority, trust anchors, client certificate, proxy, Java version và thời điểm**, rồi viết báo cáo có observed/hypothesis/not proven, phép đối chứng tối thiểu và rollback.

Bài thuộc chương **Ứng dụng Java** của mô-đun **NETWORK_TROUBLESHOOTING**: chẩn đoán từ triệu chứng và phạm vi đến DNS, IP, routing, TCP, TLS, HTTP/gRPC bằng công cụ đo đạc, packet capture và log, thay vì chỉnh chứng thư hoặc tắt kiểm tra bảo mật theo phỏng đoán.

> **Lưu ý an toàn:** Tên `api.partner.example.test`, `internal-api.example.test` và địa chỉ `203.0.113.20`/`192.0.2.10` chỉ để minh họa, không phải endpoint thực. Mọi lệnh kết nối tạo traffic; chỉ chạy tới hệ thống được phép. Không dùng `curl -k`, `openssl ... -verify 0`, `-Dcom.sun.net.ssl.checkRevocation=false`, custom TrustManager trust-all, hostname verifier luôn true, xóa toàn bộ CA constraints hoặc chuyển sang HTTP để “sửa TLS”. Không đăng private keys, keystore passwords, client certificates nhạy cảm, JVM command lines chứa secrets hay toàn bộ `javax.net.debug` logs lên ticket công khai.

## 1. Xác định đúng lỗi trước khi đọc chứng thư

### 1.1. “Java không kết nối được HTTPS” có nhiều lớp

~~~text
Java application / HTTP or gRPC client
        |
        | A. Resolve FQDN -> A/AAAA, DNS cache
        v
Destination IP/port + route/source interface
        |
        | B. TCP SYN -> SYN/ACK -> ACK
        v
TLS ClientHello
  - SNI hostname
  - supported versions/cipher suites
  - optional ALPN (h2 / http/1.1)
        |
        | C. ServerHello, server Certificate chain
        | D. Validate chain/trust anchor
        | E. Verify server identity against URL hostname
        | F. optional CertificateRequest -> client cert/key for mTLS
        v
TLS Finished / encrypted application data
        |
        | G. HTTP Host/:authority, path, headers
        | H. HTTP response/gRPC status
        v
Application result
~~~

**Phạm vi lỗi khác nhau dẫn tới công cụ và owner khác nhau:**

| Triệu chứng Java | Lớp nên kiểm tra trước | Chưa thể kết luận |
| --- | --- | --- |
| `UnknownHostException` | DNS name, resolver/cache, proxy behavior | CA hoặc SNI lỗi |
| `ConnectException: Connection refused` | TCP listener/port/REJECT | Trust store không tin cậy |
| `SocketTimeoutException: Connect timed out` | IP route/firewall/SYN/return path | Server certificate hết hạn |
| `SSLHandshakeException: PKIX path building failed` | Server chain, Java trust anchors, constraints | DNS hoặc IP routing chắc chắn lỗi |
| `CertificateException: No subject alternative DNS name matching` | URL host/SAN và SNI-selected certificate | Chỉ thiếu CA trong truststore |
| `SSLHandshakeException: Received fatal alert: bad_certificate` | Peer chứng thư/mTLS, server logs và TLS phase | Luôn do Java truststore |
| `SSLProtocolException` / `protocol_version` | TLS versions/handshake, proxy/mTLS, provider | Luôn do SNI |
| `SSLHandshakeException` chung | Exception `Caused by`, JSSE handshake timeline | Một nguyên nhân cố định |
| TLS success, HTTP 401/403 | Auth, gateway policy, certificate identity ở L7 | PKIX path validation thất bại |
| TLS success, HTTP 502/504 | Proxy/backend/timeout/connection pooling | Java truststore chắc chắn sai |
| TLS success, gRPC `UNAVAILABLE` | HTTP/2/ALPN/route/proxy/backend | TLS chắc chắn đã thất bại |

**Quy tắc:** Kết luận phải dựa trên **giai đoạn bắt đầu lỗi**. Nếu TCP chưa kết nối, đừng thêm root CA. Nếu JSSE đã xây dựng trust path thành công mà hostname mismatch, thêm nhiều CA khác thường không giải quyết được.

### 1.2. Mẫu triệu chứng đủ chi tiết

Thay vì ghi “Java SSL lỗi”, ghi:

> “Lúc 10:20 +07:00, JVM Java 21 trên Pod `billing/worker-a` gọi `https://api.partner.example.test:443/v1/status`; DNS trả `203.0.113.20`; TCP connect thành công; `java.net.http.HttpClient` báo `javax.net.ssl.SSLHandshakeException`, cause `SunCertPathBuilderException: unable to find valid certification path`. Từ cùng Pod, `curl --cacert ...` thành công. Cần xác định trust anchors, intermediate chain, SNI, proxy và Java SSLContext thực tế trước khi sửa.”

Đây là ví dụ giả định, **không phải bằng chứng từ hệ thống thật**. Việc `curl --cacert` PASS chỉ xác định curl tin vào **CA file đã được chọn**, không chứng minh Java tin cùng CA.

### 1.3. Đơn vị kiểm chứng là một flow và một TLS identity

Một phép so đối chứng hợp lệ cần giữ nguyên:

- **FQDN trong URL**, scheme và port.
- IP đích thật (DNS/CDN/load balancer có thể trả nhiều A/AAAA).
- TLS **SNI** đã gửi, certificate chain nhận được, ALPN/TLS version nếu liên quan.
- Tên dùng **hostname verification** (không phải chỉ HTTP Host header).
- Trust anchors/CRL/OCSP/algorithm policies của mỗi tool.
- Client certificate/key và alias cho mTLS.
- Proxy, VPN, service mesh/gateway, source Pod/node/host và IP family.
- Thời điểm, hostname cache/connection reuse, retries.

Nếu `openssl` chạy từ laptop công ty qua proxy khác còn JVM chạy trong container private subnet, kết quả trái nhau **không chứng minh lỗi Java**. Trước tiên đưa các công cụ vào đúng network context hoặc ghi rõ sự khác biệt.

## 2. Trust store, key store và certificate chain: các khái niệm dễ nhầm

### 2.1. Trust store: “Tôi tin server nào?”

Với ứng dụng Java là **TLS client**, trust store cung cấp vật liệu để `TrustManager` đánh giá **certificate chain của server** theo chính sách xác thực. Nó thường chứa:

- Certificate của các **CA roots** được tin (trust anchors).
- Có thể có CA intermediate hoặc certificate được tin trực tiếp tùy thiết kế.
- Metadata alias/entry type và keystore container format (JKS, PKCS12, PKCS11/provider...).

Một trust store **không nhất thiết phải chứa private key**. Nếu vấn đề là tin server, cần biết trust anchors của TLS client thực sự dùng.

Java có thể dùng default trust store của JDK, `-Djavax.net.ssl.trustStore=...` hoặc trust manager/`SSLContext` do framework tạo. **Không giả định import CA vào một `cacerts` luôn sửa được mọi Java HTTP client.**

### 2.2. Key store: “Tôi trình danh tính của mình bằng gì?”

Với Java làm **TLS client trong mTLS**, key store thường chứa:

- `PrivateKeyEntry`: **private key** và chuỗi chứng thư client (client leaf + intermediate CA cần thiết).
- Alias để key manager chọn chứng thư phù hợp.
- Có thể có `trustedCertEntry` cùng store nhưng không thay private-key entry.

Nếu server yêu cầu **client certificate**, chỉ thêm CA vào truststore là chưa đủ: client cần key material được server chấp nhận và có quyền dùng private key. Java thường cấu hình qua `javax.net.ssl.keyStore` hoặc keystore của framework/app.

### 2.3. Vai trò đảo chiều khi Java làm TLS server

| Vai trò Java | Trust store của Java thường dùng để | Key store của Java thường dùng để |
| --- | --- | --- |
| **Java TLS client** | Kiểm tra certificate server | Gửi client certificate+private key khi server yêu cầu mTLS |
| **Java TLS server** | Kiểm tra certificate client khi bật client auth | Xuất trình server certificate+private key |
| **TLS proxy/mesh trước Java** | Proxy có trust config riêng | Proxy có identity cert/key riêng |
| **Java app sau TLS-terminating proxy** | Có thể không đụng tới external TLS | Có thể không cần external client cert ở Java |

Không suy `javax.net.ssl.keyStore` của Java client là nơi chứa root CA để tin server; cũng không kết luận Java server cần key store chỉ vì trust validation client thất bại.

### 2.4. Trust anchor, leaf, intermediate và chain

~~~text
TLS server gửi (ví dụ):
   [0] Leaf: CN=api.partner.example.test
       SAN=DNS:api.partner.example.test
       Issuer=Example Intermediate CA 2026
             |
   [1] Intermediate CA: Example Intermediate CA 2026
       Issuer=Example Root CA
             |
Java trust store:
   [R] Trusted Example Root CA (trust anchor)
             |
  PKIX path building + validation -> PASS nếu các ràng buộc hợp lệ
~~~

Server thường **không cần gửi root** trong TLS Certificate message. Điều quan trọng là client có thể xây dựng/kiểm chứng đường từ leaf qua intermediate tới trust anchor đang có. Một số client có thể tải intermediate từ AIA theo cấu hình/provider; **không dựa vào AIA download như giải pháp bảo đảm** vì network egress và security policies khác.

Khi server không gửi intermediate cần thiết, `curl` trên OS có thể PASS nhờ cache/store khác, còn Java FAIL vì không dựng được chain. Đây không phải bằng chứng Java cần “tin leaf self-signed” hay tắt xác thực.

### 2.5. Chứng thư “còn hạn” chưa đủ

Khi phân tích certificate path, đánh giá:

- **Not Before/Not After** và thời gian thực của JVM host/container.
- Issuer/subject liên kết chain; signature verification.
- Basic Constraints `CA=true` cho issuer CA, Key Usage `keyCertSign` theo yêu cầu.
- Leaf Extended Key Usage `serverAuth` cho TLS server hoặc `clientAuth` cho client certificate khi được yêu cầu.
- SAN phù hợp hostname/IP truy cập; CN fallback có thể bị giới hạn/không hỗ trợ theo client.
- Algorithm constraints và key size/security level: SHA-1/MD5, RSA/EC key policies, `jdk.certpath.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`.
- Name constraints, certificate policies, revocation checks khi cấu hình, trust anchor properties.
- Chain order/duplicates/intermediate mismatch, cross-signed roots và path alternatives.

Một certificate **hợp lệ theo lịch** vẫn có thể FAIL vì SAN, EKU, signature algorithm, revoked status, CA policy hoặc trust anchor.

### 2.6. Loại entry trong Java store

~~~text
Java truststore (ví dụ):
  alias: example-root-ca
  entryType: trustedCertEntry
  fingerprint SHA-256: <64 hex chars>

Java client keystore (mTLS, ví dụ):
  alias: billing-client-2026
  entryType: PrivateKeyEntry
  certificate chain length: 2 or 3
  leaf EKU: TLS Web Client Authentication (clientAuth)
  private key: present, never export to ticket
~~~

**Alias tự đặt tên không đủ chứng minh chức năng.** Alias `root-ca` có thể chứa leaf, alias `client` có thể chỉ là `trustedCertEntry`; phải đọc entry type, chain, EKU, issuer và fingerprint. Không in private key contents.

## 3. Java JSSE chọn trust store/key store bằng cách nào?

### 3.1. Default trust material trong runtime JDK

Với nhiều bản Oracle/OpenJDK dùng JSSE default `SunJSSE` và không có cấu hình trust manager riêng, nguồn trust có thể là:

1. Giá trị `javax.net.ssl.trustStore` nếu được khai báo.
2. Default `jssecacerts` trong `$JAVA_HOME/lib/security` nếu hiện diện và được dùng bởi implementation.
3. Default `cacerts` trong `$JAVA_HOME/lib/security`.

**Thứ tự/default và hành vi khi đường dẫn không tồn tại phụ thuộc JDK/provider/version**; đừng suy hệ sẽ fallback bình thường khi `javax.net.ssl.trustStore` trỏ nhầm file. Một truststore được chỉ định nhưng không mở được có thể khiến không có trust anchors hợp lệ, dẫn tới lỗi toàn bộ TLS. Kiểm chứng bằng JSSE debug/effective runtime.

Container dùng JRE tối giản, `jlink` hoặc JDK đặt ở đường khác có thể dùng một `cacerts` **khác hoàn toàn** với JDK trên laptop. Việc OS đã cài một CA không đảm bảo JDK tự lấy CA ấy nếu build image/JDK không tích hợp cơ chế đồng bộ.

### 3.2. Các thuộc tính JSSE cần biết

| Thuộc tính JVM / cấu hình | Mục đích | Chỗ dễ hiểu sai |
| --- | --- | --- |
| `javax.net.ssl.trustStore` | Đường dẫn trust store cho default trust management ở JSSE | Không ảnh hưởng custom `SSLContext` nếu app không dùng default |
| `javax.net.ssl.trustStoreType` | JKS/PKCS12/PKCS11... | Phải khớp store/provider; Java mới có thể tự nhận vài loại |
| `javax.net.ssl.trustStorePassword` | Password/integrity check tùy loại | Không được in vào logs/command lines |
| `javax.net.ssl.trustStoreProvider` | Provider theo JCA nếu được cấu hình | Không phải mọi runtime cài provider ấy |
| `javax.net.ssl.keyStore` | Client private key+certificate chain khi cần | Không thay trust store |
| `javax.net.ssl.keyStoreType` | Type của key store | Tùy JDK/provider |
| `javax.net.ssl.keyStorePassword` | Password để mở key material theo cơ chế mặc định | Secrets trong JVM args/logs rất nguy hiểm |
| `jdk.tls.client.protocols` | Giới hạn/định hướng TLS protocol versions client | Không chữa thiếu CA/SAN |
| `https.protocols` | Ảnh hưởng một số HTTPS client APIs, không phải mọi library | Không áp universally cho Netty/OkHttp/etc |
| `javax.net.debug` | Bật JSSE handshake/trust logging | Có thể rất nhạy cảm và gây quá tải logs |
| `java.security.debug=certpath` | Trace PKIX path building/validation | Có thể phơi certificate details, tốn CPU/log |
| `java.security.properties` | Nạp/ghi đè security properties theo cơ chế hỗ trợ | Chạm algorithm constraints là thay đổi bảo mật lớn |

Không nhầm **JVM system property** với **OS environment variable** có tên tương tự; JSSE không tự đọc mọi biến môi trường không được bridge thành JVM flags. `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` có thể inject flags khi startup ở nhiều JDK, nhưng hành vi phụ thuộc launcher và có thể lộ option values qua stdout. Phải đọc **process thực** và cách deploy.

### 3.3. Khởi chạy JVM với store trong lab (không dùng password trong args)

Ví dụ cấu trúc config để hiểu, **không áp lệnh nguyên trạng**:

~~~text
java \
  -Djavax.net.ssl.trustStore=/opt/app/certs/partner-trust.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -Djavax.net.ssl.keyStore=/opt/app/certs/client-identity.p12 \
  -Djavax.net.ssl.keyStoreType=PKCS12 \
  -jar application.jar
~~~

Ví dụ này **thiếu password/key access setup theo app** để tránh ghi secret vào command line. Trong triển khai thực, cần secret manager/file permission/JVM runtime configuration được duyệt. Một số default SunJSSE key manager có cách nhận password khác tùy API; không hứa chỉ hai đường dẫn đủ cho mTLS.

Không đưa `-Djavax.net.ssl.trustStorePassword=secret` hay `-Djavax.net.ssl.keyStorePassword=secret` nguyên văn vào shell history, deployment manifests public hoặc báo cáo. Ngay cả system properties có thể bị đọc qua JMX/jcmd nếu RBAC không hạn chế.

### 3.4. `java.home` khác `JAVA_HOME`

- `JAVA_HOME` là biến môi trường shell của người chạy lệnh; nó có thể trỏ một JDK khác tiến trình Java thật.
- `java.home` là thuộc tính **bên trong JVM đang chạy**, thường cho runtime path cụ thể.
- `which java`/`where java` hoặc `java -version` trong một shell mới **không chứng minh** service/container đang dùng đúng binary/path đó.
- `jcmd <pid> VM.system_properties` hay instrumentation có thể giúp xem JVM thực, nhưng output có thể chứa passwords/secrets và tool không có trên runtime image. Ưu tiên observability đã redact hoặc hỗ trợ từ runtime owner.

Ví dụ sai:

~~~text
Laptop JDK: /usr/lib/jvm/java-21/lib/security/cacerts (có Root CA A)
Container JVM: /opt/jre/lib/security/cacerts (không có Root CA A)
Operator chạy keytool trên laptop -> thấy Root CA A
Java container gọi API           -> PKIX path building failed
~~~

Kết luận đúng: cần **xác minh truststore theo `java.home` của JVM container**; không chứng minh Java bị lỗi chỉ vì laptop đã có CA.

### 3.5. Custom SSLContext/TrustManager có thể bỏ qua JVM flags

Một ứng dụng có thể:

- Khởi tạo `KeyStore.load(...)` từ resource/application-specific path.
- Dùng `TrustManagerFactory` theo store do app load thay vì default.
- Tạo `SSLContext` với custom `X509TrustManager` hoặc default factory.
- Dùng Apache HttpClient, Netty/Reactor Netty, OkHttp, gRPC, Spring SSL Bundles, Quarkus/Micronaut SSL config hoặc JCA provider khác.
- Kết thúc TLS tại sidecar/ingress proxy thay vì chính JVM.
- Dùng PEM/PKCS12 client config riêng của service mesh/gateway.

Nếu một Java HTTP client dùng custom SSLContext từ file `/run/secrets/truststore.p12`, thêm CA vào `$JAVA_HOME/lib/security/cacerts` **không chắc có tác dụng**. Phải xác định exact Java client/library, SSLContext builder và runtime reload behavior.

### 3.6. Default type PKCS12 và JKS: cú pháp không phải bằng chứng

Từ Java 9, `PKCS12` là default keystore type trong JDK tiêu chuẩn, nhưng JKS vẫn được sử dụng và có thể được load qua cơ chế tương thích tùy version/provider/security properties. Không gọi một file tên `truststore.jks` là JKS chỉ vì đuôi; cũng không gọi `.p12` chắc chắn đọc được nếu file hỏng hoặc password/type khác.

Đọc file đúng **provider, type, entry types, alias và fingerprint**. Chỉ convert keystore theo quy trình quản trị khi đã có bằng chứng mismatch; conversion có thể làm thay đổi alias/password/provider behavior, private-key protection hoặc chain ordering.

## 4. Keytool: xem store và chứng thư mà không lộ khóa riêng

### 4.1. Xem default CA store của **runtime tương ứng**

Trên môi trường dùng đúng JDK (Java 9+ thường hỗ trợ):

~~~bash
keytool -list -cacerts
~~~

Lệnh có thể hỏi password hoặc cảnh báo khi integrity không được xác thực. **Không hardcode mật khẩu mặc định vào script công khai**; không đảm bảo store mọi JDK dùng password giống nhau. Với JDK được quản trị, đọc fingerprint/alias/entry type của root liên quan và so với CA server chain đã quan sát.

Một bản JDK khác hoặc `keytool` từ `PATH` khác runtime đang chạy sẽ chỉ cho biết **store của tool đó**. Có thể cần dùng đúng binary `<runtime-java-home>/bin/keytool` thay vì `keytool` toàn cục. Nếu image không có `keytool`, nhờ owner xuất thông tin fingerprint có kiểm soát; **không tự cài package vào production container**.

### 4.2. Xem trust store cụ thể

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/partner-trust.p12 \
  -storetype PKCS12
~~~

Lệnh đọc metadata và có thể hỏi password. Khi được phép chỉ xem alias cụ thể:

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/partner-trust.p12 \
  -storetype PKCS12 \
  -alias partner-root-ca
~~~

Cần ghi:

- Store type/provider, alias.
- `Entry type: trustedCertEntry` cho trust anchor (hoặc loại khác theo design).
- SHA-256 fingerprint, Subject, Issuer, Serial Number.
- Valid from/until; Basic Constraints, Key Usage, EKU và SAN khi có.
- Có duplicate roots/cross-signed roots hoặc chỉ intermediate không?

Đừng gán nguyên nhân chỉ vì alias `partner-root-ca` không tồn tại: CA có thể được tin bằng alias khác/fingerprint khác hoặc cross-signing. So **SHA-256 fingerprint/subject issuer** và chain path thực.

### 4.3. Xem key store client mTLS

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/client-identity.p12 \
  -storetype PKCS12
~~~

Cần xác minh:

- Alias được dự kiến có `PrivateKeyEntry` (không chỉ `trustedCertEntry`).
- Certificate chain length và danh tính leaf (Subject/SAN).
- Extended Key Usage có `clientAuth` nếu PKI yêu cầu.
- Issuer CA được server/mTLS gateway trust.
- Certificate còn hạn, đúng Key Usage/algorithm; key manager có khả năng truy cập private key.
- Alias/key selection phù hợp danh sách acceptable CA/signature schemes mà server gửi trong CertificateRequest.

**Không xuất private key để “xem có hoạt động không”**, không đưa keystore mTLS lên hệ thống ngoài hoặc ticket. `keytool -list` không chứng minh private key có thể sign khi HSM/PKCS11 provider lỗi; cần handshake evidence và provider logs được phép.

### 4.4. Xem chứng thư server từ network với keytool

Một số bản JDK hỗ trợ:

~~~bash
keytool -printcert -sslserver api.partner.example.test:443
~~~

Đây chủ yếu là cách **hiển thị chứng thư** máy chủ trình bày trong TLS handshake; **không được coi là phép kiểm chứng PKIX + hostname cho Java HTTP client thực tế**. Nó có thể gửi ClientHello khác ứng dụng (ALPN/TLS versions/SNI/proxy) và sử dụng runtime/tool khác. Trường hợp đích yêu cầu mTLS ngay trong handshake có thể không thu được đủ chain.

Lấy fingerprint/issuer/SAN từ output, so với `openssl s_client` có SNI và Java debug. Nếu chain phía server gửi khác theo SNI, việc nhìn một certificate từ một endpoint mặc định không đại diện app Java.

## 5. SNI, hostname verification và HTTP Host là ba khái niệm riêng

### 5.1. SNI nằm ở TLS ClientHello

SNI (Server Name Indication) cho phép client đưa **DNS hostname** vào TLS ClientHello để một địa chỉ IP/port có thể phục vụ nhiều virtual hosts/certificates. Ví dụ:

~~~text
DNS:
  api.partner.example.test -> 203.0.113.20
  docs.partner.example.test -> 203.0.113.20

ClientHello SNI = api.partner.example.test
Server chọn certificate:
  SAN = DNS:api.partner.example.test

ClientHello không có SNI:
Server có thể gửi default certificate:
  SAN = DNS:default.partner.example.test
~~~

Không phải mọi server bắt buộc hỗ trợ SNI hoặc trả certificate khác khi thiếu SNI; cấu hình virtual hosting quyết định. SNI thông thường gửi tên trong ClientHello plaintext trừ khi cơ chế như ECH được sử dụng; trong những môi trường ấy quan sát SNI bằng packet capture có thể có hạn chế.

### 5.2. Hostname verification nằm ở client sau khi nhận certificate

Giả sử server trình bày certificate chain được CA tin nhưng SAN chỉ có `DNS:default.partner.example.test`, trong khi URL client là `https://api.partner.example.test`. **Chain trust PASS** nhưng **hostname verification FAIL**.

Điểm then chốt:

- **Trust validation** hỏi “certificate có chuỗi hợp lệ tới trust anchor được tin không?”.
- **Hostname verification** hỏi “certificate này có được cấp cho **tên trong URL/authority** mà client định kết nối không?”.
- **SNI** hỏi “client gửi tên nào để server chọn chứng thư/virtual host?”.
- **HTTP Host hoặc HTTP/2 :authority** hỏi “HTTP layer muốn resource của virtual host nào?”, gửi **sau khi TLS handshake thành công**.

Đổi `Host: api.partner.example.test` trong HTTP request **không tự thay SNI**, vì server chọn chứng thư **trước khi đọc HTTP Host**. Ngược lại, bật SNI đúng không chữa certificate SAN thiếu hostname.

### 5.3. So ba biến qua ví dụ

| URL hostname | TCP IP đích | TLS SNI | Certificate được server chọn | Hostname verify |
| --- | --- | --- | --- | --- |
| `api.partner.example.test` | `203.0.113.20` | `api.partner.example.test` | SAN có api | PASS nếu chain/algorithms hợp lệ |
| `api.partner.example.test` | `203.0.113.20` | Không SNI | Default SAN chỉ có default | FAIL hoặc server reject |
| `api.partner.example.test` | `203.0.113.20` | `docs.partner.example.test` | SAN chỉ có docs | FAIL với tên api |
| `https://203.0.113.20` | `203.0.113.20` | Thường không DNS SNI | Default cert SAN DNS:api | IP SAN không có -> FAIL |
| `api.partner.example.test` | `203.0.113.20` | api đúng | SAN api đúng, chain không trusted | PKIX FAIL |

Đây là mô hình, các kết quả cụ thể phụ thuộc cấu hình server và client. Một certificate có SAN kiểu **IP Address:203.0.113.20** có thể xác thực URL IP nếu chain policy hợp lệ; **SAN DNS:203.0.113.20** không đồng nghĩa IP Address SAN theo mọi verifier.

### 5.4. SNI không phải cách bỏ qua TLS security

Một số server gửi TLS alert `unrecognized_name` hoặc `handshake_failure` khi SNI thiếu/sai, nhưng không phải mọi lỗi handshake đều do SNI. Việc đặt SNI tới tên khác rồi tắt hostname verification để nhận default certificate là **bỏ bảo vệ danh tính server**, không phải sửa đúng.

Khi SNI sai, cần sửa **URI hostname, DNS alias, virtual host/server certificate hoặc TLS client configuration** theo owner và xác minh được. Không hướng dẫn bypass kiểm tra hostname trên production.

### 5.5. Proxy có thể thay điểm kết thúc TLS

Ví dụ:

~~~text
Java app ─── TLS hoặc HTTP CONNECT ─── proxy
           |
           +-- nếu CONNECT tunneling:
               Java TLS ClientHello SNI tới partner chạy qua tunnel
           |
           +-- nếu TLS interception:
               proxy đóng TLS A, phát certificate do enterprise CA
               proxy tạo TLS B tới partner bằng SNI/CA khác
~~~

Đối với HTTP proxy hỗ trợ CONNECT, client gửi CONNECT trước rồi mới bắt đầu TLS tới target qua tunnel. Với TLS interception, JVM có thể nhìn cert do enterprise CA cấp, còn `openssl` từ nơi khác thấy cert public thật. Truststore Java cần trust anchor được **tổ chức cho phép** nếu interception là thiết kế hợp lệ; phải kiểm chứng dấu fingerprint/issuer và proxy logs, không tự import certificate không rõ nguồn hoặc tắt validation.

### 5.6. Service mesh mTLS khác TLS Java tới partner

Một Pod Java gọi `https://api.partner.example.test` có thể đi qua Envoy sidecar: giữa sidecars/gateways có **mesh mTLS** còn Java vẫn tự kết nối TLS end-to-end tới partner, tùy mode/proxy. Ngược lại, nếu gateway terminate TLS thì Java có thể giao tiếp HTTP nội bộ với proxy và **không nhìn server cert ngoài**.

Phải xác định Java socket thực kết nối tới đâu, TLS bị terminate ở đâu, ai kiểm tra certificate và ai gửi SNI. Lỗi certificate ở Envoy **không nhất thiết** xuất hiện dưới dạng Java `PKIX path building failed`; Java có thể chỉ thấy 502/503/connection reset do proxy tạo.

## 6. Curl và OpenSSL: chạy đúng phép đối chứng

### 6.1. `curl` thông thường làm gì?

Trên môi trường có `curl` và endpoint được phép:

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  'https://api.partner.example.test/health'
~~~

Đọc:

- Remote IP, proxy/CONNECT path, IP family IPv4/IPv6.
- TLS server certificate subject/issuer/SAN khi curl build hiển thị, verification status.
- TLS version/cipher khi có và negotiated ALPN (h2/http1.1).
- HTTP status/error, latency; `curl` client timeout không chứng minh Java timeout policy giống hệt.

**Cảnh báo:** libcurl TLS backend có thể là OpenSSL, Schannel, Secure Transport, GnuTLS, NSS... tùy build/OS; mỗi backend có cơ chế CA bundle/trust khác Java JSSE. `curl` PASS chỉ chứng minh curl **trong môi trường/tham số ấy** đã chấp nhận certificate.

### 6.2. `curl --cacert` làm thay tập CA tin cậy

~~~bash
curl -v --cacert /opt/diag/partner-root.pem \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example.test/health'
~~~

CA file là **PEM**, không phải Java JKS/PKCS12. Việc curl PASS với `--cacert` chỉ cho biết certificate chain có thể được xác thực bằng anchor trong file đó theo backend và flags của curl; Java có thể dùng một trust store khác.

Nếu curl bình thường FAIL mà curl `--cacert` PASS, điều này hỗ trợ giả thuyết **default curl CA bundle thiếu anchor**, nhưng chưa chứng minh Java store cũng thiếu. Ngược lại, Java PASS không chứng minh curl OS trust đúng.

### 6.3. Ghim đích IP mà vẫn giữ URL host, SNI và hostname check

Giả sử DNS `api.partner.example.test` có nhiều địa chỉ và muốn so với IP `203.0.113.20` trên endpoint được phép:

~~~bash
curl -v \
  --resolve 'api.partner.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example.test/health'
~~~

`--resolve` ghim IP ở curl cho **host:port đó**, nhưng URL giữ `api.partner.example.test` làm hostname để SNI/HTTP Host/cert verification được thực hiện đúng theo curl client. Nếu môi trường có proxy, resolution/connection route có thể khác; kiểm tra output thực. Dùng `--resolve` **không chứng minh DNS tự hoạt động đúng** vì đã bypass lookup cho lần thử này.

Đừng thay URL bằng `https://203.0.113.20` rồi thêm `-H 'Host: api.partner.example.test'` để gọi đây là thử nghiệm tương đương: HTTP Host header không nhất thiết sửa SNI/hostname verification.

### 6.4. OpenSSL s_client phải gửi SNI và bật xác thực tên

~~~bash
openssl s_client \
  -connect api.partner.example.test:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -showcerts </dev/null
~~~

Các flags trong bản OpenSSL thường gặp:

- `-connect`: TCP target.
- `-servername`: SNI hostname mà server nhận.
- `-verify_hostname`: kiểm tra tên server trên certificate theo OpenSSL verifier.
- `-verify_return_error`: yêu cầu dừng/đưa lỗi nếu certificate verification thất bại, thay vì chỉ in thông báo và tiếp tục.
- `-showcerts`: hiển thị chain server gửi (không có nghĩa toàn bộ chain đã hợp lệ).

Nếu cần dùng CA bundle riêng, áp:

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -CAfile /opt/diag/partner-root.pem \
  -showcerts </dev/null
~~~

Phiên bản OpenSSL/cách chọn CA, certificate policy và bảo vệ algorithm khác JSSE; output `Verify return code: 0 (ok)` **không đồng nghĩa Java PKIX sẽ PASS**. Nếu server yêu cầu mTLS, có thể cần client key/cert được cấp phép cho môi trường thử; không đưa private key vào command line/nhật ký hoặc chạy thử tới hệ thống không được phép.

### 6.5. Đọc kết quả OpenSSL có trách nhiệm

Kết quả cần chụp có kiểm soát:

- TCP peer IP/port, SNI value, TLS protocol/cipher.
- Server certificate chain fingerprints, subject/issuer, validity.
- Return code và verify depth/error nếu có.
- ClientAuth request/TLS alert nếu thấy, yêu cầu client certificate.
- Proxy/interception có khác so với Java route không.

`openssl s_client -showcerts` **không tự xác nhận hostname** nếu thiếu flag `-verify_hostname`. Một kết quả chỉ hiển thị “CONNECTED” hoặc chứng thư đầy đủ **không đủ để báo PKIX/hostname verification PASS**.

### 6.6. Xem SAN, validity, fingerprint trên một PEM được duyệt

Với certificate PEM **đã được cấp phép truy cập**:

~~~bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Không nhầm `fingerprint` của leaf với root CA; để đối chiếu trust anchor cần fingerprint của đúng CA certificate. Nếu server gửi cross-signed intermediate, cùng subject nhưng fingerprint khác, phải xét chain thực và Java trust anchors.

### 6.7. Matrix so sánh tool chứ không kết luận bằng một dòng

| Biến | Java app | curl | openssl s_client |
| --- | --- | --- | --- |
| Runtime/container/node | JVM Pod/host thực | Nơi chạy curl | Nơi chạy openssl |
| Destination IP | A/AAAA JVM thực dùng | `--resolve`/remote_ip | `-connect` |
| SNI | URL hostname/SSLParameters | URL host | `-servername` |
| Hostname validation | HTTPS client/SSLParameters | Thường mặc định enabled | Cần bật `-verify_hostname` |
| Trust source | `SSLContext`/JSSE store | OS/backend CA bundle/`--cacert` | OpenSSL CA store/`-CAfile` |
| Client certificate | Java KeyManager/key alias | `--cert`/`--key` theo backend | `-cert`/`-key` khi được phép |
| Proxy | Framework/JVM network settings | `HTTPS_PROXY`/curl args | Thường direct nếu không cấu hình khác |
| TLS/ALPN | JSSE/provider/client library | libcurl backend | OpenSSL options/provider |
| Outcome | Exception cause + HTTP/gRPC | HTTP/TLS exit code | Handshake + verify code |

Một đối chứng tốt có thể phải chạy ba công cụ **trong cùng container/network namespace** (khi được phép) và vẫn phân biệt **Java’s actual truststore** với trust source của tools.

## 7. mTLS: vì sao trust store đúng vẫn handshake lỗi?

### 7.1. Một TLS connection có thể có hai phép xác thực

Với **server-authentication TLS** thông thường:

~~~text
Java TLS client                            API TLS server
     | ---------- ClientHello + SNI ---------> |
     | <--------- ServerHello/cert chain ----- |
     | [Java verifies server chain + SAN]     |
     | ---------- Finished / HTTP -----------> |
~~~

Với **mutual TLS (mTLS)**, server còn yêu cầu **danh tính client**:

~~~text
Java TLS client                                   mTLS server
  TrustManager: verify SERVER
  KeyManager: choose CLIENT key
      | -------- ClientHello SNI ----------------> |
      | <------- Server certificate --------------- |
      | <------- CertificateRequest (client auth) - |
      | [verify server chain + hostname]           |
      | -------- Client Certificate chain --------> |
      | -------- CertificateVerify (private key) -> |
      | -------- TLS Finished --------------------> |
      | <------- Completed handshake / app result -- |
~~~

**Lưu ý:** Thứ tự chi tiết TLS 1.2/1.3, encrypted handshake và cách hiển thị debug khác nhau; đây là sơ đồ về vai trò, không phải dump packet chính xác.

Với mTLS, có **hai trust decisions**:

1. Java client **tin và xác minh server** theo truststore, hostname/SNI.
2. Server **tin và xác minh client certificate/identity** theo truststore/policy **của server**.

Một phía PASS không bảo đảm phía kia PASS. Server có thể nhận chain client về mặt PKIX nhưng từ chối theo identity/SAN/policy/revocation/authorization.

### 7.2. Client key store không giống client trust store

| Dữ liệu | Java client cần để | Nằm ở đâu thường gặp |
| --- | --- | --- |
| Trusted Root CA cho server | Xây dựng trust path tới server cert | trust store của client |
| Server leaf certificate | Nhận từ server trong handshake | Trên wire; có thể cached/được cung cấp ngoài |
| Client leaf + intermediate chain | Xuất trình danh tính khi server yêu cầu | key store của client, alias PrivateKeyEntry |
| Client private key | Ký challenge/CertificateVerify | key store/HSM/PKCS11; không xuất ra logs |
| CA trust của server cho client | Server xác minh client cert | trust store/policy của server, **không phải** trust store Java |
| Client identity policy | Map certificate identity tới quyền gọi API | Gateway/service config bên server |

Đưa **client certificate** vào Java truststore không tự tạo `PrivateKeyEntry`. Import root CA của client vào Java truststore cũng không khiến server chấp nhận nó. Nếu server gửi `CertificateRequest` mà key manager không tìm thấy alias hợp lệ, Java có thể gửi **empty client certificate list** hoặc không xuất trình cert, dẫn đến server alert/handshake abort tùy TLS version/policy.

### 7.3. Alias/key selection không chỉ dựa trên tên file

Một PKCS12 có ba private-key aliases:

~~~text
alias=client-old       expires 2026-12-01 (expired)
alias=client-eu        EKU=clientAuth, issuer=CA-EU
alias=client-apac      EKU=clientAuth, issuer=CA-APAC

Server's CertificateRequest:
  acceptable CAs: CA-APAC
  requested signature algorithms: ...
~~~

Key manager có thể chọn `client-apac` nếu phù hợp. Nhưng **không bảo đảm** nó sẽ chọn theo ý operator nếu alias/config/provider khác, key password không đúng hoặc key types không tương thích. Cần đọc JSSE debug `keymanager` khi hỗ trợ và server logs, kiểm tra runtime chọn alias thực.

Tình huống điển hình: `keytool -list` xác nhận `client-apac` có mặt, nhưng ứng dụng vẫn gửi `client-old` do framework cấu hình alias cố định. **Store có entry đúng** không đồng nghĩa **TLS connection dùng entry đó**.

### 7.4. TLS 1.3 có thể báo lỗi khác TLS 1.2

Trong TLS 1.3, server yêu cầu client auth có thể trả alert `certificate_required` nếu client không xuất trình chứng thư phù hợp; trong TLS 1.2 có thể thấy `bad_certificate`, `handshake_failure` hoặc alert khác. Một số server/gateway có thể hoàn thành handshake rồi từ chối HTTP 403 theo identity policy.

Không kết luận mọi `Received fatal alert: bad_certificate` luôn do Java gửi sai client cert; phải đọc **bên phát alert**, CertificateRequest, client Certificate message, key selection và server-side verification details. Một TLS proxy/mTLS mesh có thể là nơi thực thi client auth thay cho application.

### 7.5. Trust ở server có thể khác trust ở client

Nếu bạn kiểm soát cả hai đầu trong môi trường lab:

- Client Java truststore phải tin **CA cấp server leaf**.
- Server trust configuration phải tin **CA cấp client leaf**.
- CA cấp hai phía có thể khác nhau.
- Hostname verification kiểm tra server SAN, trong khi client certificate identity có thể được map bằng SAN URI/DNS/SPIFFE ID, Subject DN hoặc custom mapping tùy server.
- Client EKU và server EKU khác nhau.
- CRL/OCSP/chain/trust policies của server có thể nghiêm ngặt hơn keytool list.

**Không giải quyết lỗi trust của server bằng cách import CA vào client JVM** nếu server vẫn không tin client cert.

### 7.6. Mẫu đối chứng mTLS có giới hạn

Với lệnh OpenSSL **chỉ khi có quyền truy cập client cert/key thử nghiệm** và các file được bảo vệ:

~~~bash
openssl s_client \
  -connect api.partner.example.test:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -CAfile /opt/diag/partner-ca.pem \
  -cert /run/secrets/client-test.crt \
  -key /run/secrets/client-test.key </dev/null
~~~

Lệnh gửi client identity trực tiếp tới server trong một phép thử **khác cách Java KeyManager lựa chọn alias**. Nếu OpenSSL PASS nhưng Java FAIL, cần so certificate chain/client key/alias thực được gửi, EKU, mTLS CA list, SNI, proxy và Java provider. Không đưa private key vào dòng lệnh dưới dạng literal hoặc tải nó về laptop trái policy.

`openssl s_client` kết thúc handshake không đủ khẳng định HTTP business authorization PASS; nếu server map identity ở L7, cần endpoint read-only có quyền để xác minh.

## 8. Xác định TLS configuration của tiến trình Java **đang lỗi**

### 8.1. Chú ý ba JVM có thể khác nhau

~~~text
Developer laptop:
  java -version -> Java 21
  keytool -list -cacerts -> trusted CA X

Production application container:
  /opt/java/runtime/bin/java -> Java 17
  java.home=/opt/java/runtime
  custom SSLContext -> /run/secrets/partner-trust.p12

Kubernetes sidecar:
  Envoy proxy, riêng trust/identity bundles
  JVM flags KHÔNG cấu hình Envoy mTLS trực tiếp
~~~

Lệnh `java -version` trong terminal admin và danh sách CA `cacerts` của laptop **không cho biết** runtime/SSLContext của process ở container. Cần biết chính xác client library và TLS termination point. Đặc biệt, một ứng dụng có nhiều HTTP clients: REST template, Apache HttpClient và gRPC Netty có thể dùng **ba SSLContext/trust configurations khác nhau**.

### 8.2. Thu thập tối thiểu không làm lộ secret

Trong môi trường có sẵn observability được phân quyền, ghi:

- Process/container ID, `java.version`, `java.vendor`, `java.home`.
- Framework HTTP/TLS client library và version, JSSE provider.
- Đường dẫn truststore/keystore **được redact ở mức cho phép** và store type; có custom SSLContext/SSL bundles không.
- Java deployment artifact/version, recent CA/certificate rotation changes.
- Target URL/SNI, proxy selector/CONNECT setting, remote IP/port thực.
- Exception type, nested `Caused by` chain và handshake stage, request ID/time.
- Fingerprints SHA-256/serial/issuer của leaf/intermediates và expected trusted CA.

Tránh log `System.getProperties()` toàn bộ vì có thể chứa keystore passwords, API tokens, DB credentials, proxy authorization hoặc unrelated secrets. Tránh xuất full environment vì thường chứa secrets.

### 8.3. Java standard system properties (tương đối an toàn nếu lọc)

Trong **code quan sát có kiểm soát**, có thể in select properties:

~~~java
System.out.println("java.version=" + System.getProperty("java.version"));
System.out.println("java.vendor=" + System.getProperty("java.vendor"));
System.out.println("java.home=" + System.getProperty("java.home"));
System.out.println("trustStoreType="
    + System.getProperty("javax.net.ssl.trustStoreType", "<not set>"));
System.out.println("keyStoreType="
    + System.getProperty("javax.net.ssl.keyStoreType", "<not set>"));
System.out.println("defaultKeystoreType="
    + java.security.KeyStore.getDefaultType());
~~~

Không in `javax.net.ssl.trustStorePassword`, `keyStorePassword` hay giá trị nhạy cảm khác. **Dù các properties trên hiển thị giá trị**, chúng chỉ cho biết JVM system properties; custom `SSLContext` có thể bỏ qua chúng. Không sửa ứng dụng production chỉ để thêm log nếu chưa có owner/approval; ưu tiên existing diagnostics.

### 8.4. Chỉ dùng `jcmd` khi đã có quyền và cơ chế redact

Một JDK đầy đủ có thể hỗ trợ:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

**Đây là lệnh có rủi ro lộ secrets** trong JVM args/system properties và có thể yêu cầu quyền attach/host PID namespace. Không đổ raw output vào ticket/CI log; chỉ do người được phép thu và sanitize, hoặc dùng ứng dụng/system inventory đã có. Runtime nhỏ gọn/JRE-only/container có thể không có `jcmd`.

Đối với Pod Kubernetes, xác định đúng container Java; nhiều Pod có sidecar nên `PID 1` hay `JAVA_HOME` trong container debug không chắc là JVM app. Không tạo privileged debug container hoặc tự gắn attach vào production khi chưa có quy trình.

### 8.5. Đừng suy truststore đã reload sau khi thay file

JSSE `SSLContext`/TrustManager/KeyManager thường được tạo và giữ trong vòng đời JVM/client; việc thay file trên đĩa hoặc rotate Kubernetes Secret **không đảm bảo** live client sẽ tự reload. Một số framework hỗ trợ reload theo watcher/config nhưng phụ thuộc version/feature.

Nếu cert rotation diễn ra lúc 10:15 và Java vẫn dùng old trust anchors sau 10:30, cần xác minh **runtime reload behavior** và thời điểm SSLContext được tạo. Restart/rollout có thể là phương án cuối được phê duyệt với readiness/graceful drain, **không restart mù quáng** khi chưa có bằng chứng và rollback.

### 8.6. Runtime clock khác CA validity

Certificate `Not Before 2026-12-08T10:00Z`, container host clock chạy chậm có thể nhìn certificate “chưa có hiệu lực”; với server/client ở timezone khác, thời gian hiển thị phải quy về UTC. OS clock skew có thể ảnh hưởng TLS, token expiration và DNS caches; nhưng lỗi `PKIX path building failed` không tự đồng nghĩa “đồng hồ sai”. Xem nested cause `CertificateNotYetValidException`/`CertificateExpiredException` và current time thực.

Đồng bộ clock là thay đổi hạ tầng được quản trị; không tắt certificate validity checks để né sự cố thời gian.

## 9. Bật JSSE debug có mục tiêu và đọc theo trình tự

### 9.1. Tham số thường dùng ở môi trường thử

Ví dụ chạy Java client lab với debug (output có thể rất lớn):

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

Không cần bật cả hai nếu một nguồn đủ kết luận. `javax.net.debug` là facility của JSSE, `certpath` là JCA path building diagnostics; hỗ trợ flags/format phụ thuộc JDK provider/version. Thử trước trên **canary/staging hoặc một flow được kiểm soát**, giới hạn capture thời gian/retention; không bật verbose TLS debug toàn production và không đẩy logs vào hệ thống thiếu masking.

### 9.2. TLS handshake log có thể chứa gì?

| Loại log | Tác dụng chẩn đoán | Rủi ro |
| --- | --- | --- |
| ClientHello / server_name | Chứng minh Java đã gửi **SNI nào** | Lộ hostname nội bộ/endpoint |
| Supported versions/cipher suites | Nhận diện TLS version mismatch | Lộ security posture |
| Server Certificate message | Xem chain, leaf issuer, SAN, expiry | Lộ topology/cert metadata |
| TrustManager trust anchors | CA/chain path Java đang xét | Lộ certificate store/identity |
| PKIX path building details | Vì sao validator không dựng path | Log cực lớn, nội bộ algorithms |
| CertificateRequest/client cert | Server có yêu cầu mTLS và Java chọn cert nào | Lộ client identity, CA info |
| Fatal alert | Điểm kết thúc handshake và alert | Không đủ để tự quy root cause |
| HTTP client exception cause | Hints cuối cùng app thấy | Có thể bọc nhiều nested causes |

**Không bật SSL key logging** hoặc xuất TLS secrets/`SSLKEYLOGFILE`/private key chỉ để phân tích handshake production. Packet capture chỉ cho biết certificates/handshake metadata ở giai đoạn phù hợp; TLS 1.3 che phần lớn handshake sau ServerHello, có thể cần proxy/server logs hoặc JSSE debug.

### 9.3. Cách đọc một lỗi PKIX

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

Đây là **mẫu rút gọn**, có thể khác theo JDK/provider. Để phân biệt nguyên nhân:

1. Xác định Java nhận **leaf + intermediate chain nào** từ server SNI đó.
2. Xác minh issuer chain bằng fingerprints/subject/AKI/SKI, không dựa vào tên alias.
3. Đọc trust anchors **của SSLContext thực**; root hoặc intermediate hợp lệ có mặt không?
4. Kiểm tra intermediate missing, chain order, cross-signed path/algorithm policy.
5. Kiểm tra validity, key usage/EKU, revocation/policy nếu debug cho thấy.
6. Đối chiếu `openssl s_client -CAfile ... -verify_return_error -verify_hostname` cùng IP/SNI.
7. Không import tùy tiện leaf certificate vào truststore để “chữa” nếu root/intermediate/PKI design cần xử lý.

`SunCertPathBuilderException` cho biết Java không tìm được đường tin cậy hợp lệ theo context; **chưa chỉ rõ** root thiếu, server chain thiếu intermediate, algorithm constraints hay custom trust manager.

### 9.4. Cách đọc hostname mismatch

~~~text
java.security.cert.CertificateException:
  No subject alternative DNS name matching
  api.partner.example.test found.
~~~

Khi thấy lỗi này:

- Ghi hostname được verifier dùng.
- Đọc SAN DNS/IP trên certificate Java thực nhận.
- So Java ClientHello SNI, route server chọn certificate.
- Kiểm tra app có đang dùng IP literal/alias CNAME khác SAN, DNS split-horizon hoặc HTTP proxy interception.
- Kiểm tra SAN name wildcard semantics (ví dụ `*.example.test` có thể không match nhiều nhãn sâu).
- Điều chỉnh **đúng URL hostname hoặc server certificate/SNI routing** theo owner.

**Không thêm root CA để sửa hostname mismatch** nếu chain trust đã PASS và chỉ SAN không match.

### 9.5. TLS alert là thông báo từ peer, không phải exception diễn tả toàn bộ

~~~text
javax.net.ssl.SSLHandshakeException:
  Received fatal alert: certificate_required
~~~

Hoặc `bad_certificate`, `unknown_ca`, `handshake_failure`, `protocol_version`. Cần xem alert **được gửi từ ai**, handshake phase, server-side logs và TLS 1.2/1.3 khác nhau:

- `certificate_required` có thể chỉ client không gửi cert trong mTLS.
- `unknown_ca` có thể từ server khi không tin client cert; cũng có thể peer khác không tin server cert trong ngữ cảnh đảo chiều.
- `handshake_failure` quá rộng: cipher/version/identity/SNI/peer policy.
- `protocol_version` thường dẫn tới nhánh TLS versions, không phải root CA.
- `bad_certificate` cần kiểm tra cả chain/key usage/clientAuth và policy, không chỉ Java keyStorePassword.

Nếu JSSE debug không hiển thị client CertificateRequest, có thể server không yêu cầu mTLS tại endpoint/route đang thử, hoặc TLS handshake kết thúc sớm. Đừng đoán.

### 9.6. Một stack trace không chứng minh lỗi “mạng”

`SSLHandshakeException` xảy ra **sau khi đã có một mức kết nối TCP**, nhưng điều đó không bảo đảm toàn bộ data plane/TLS handshake khỏe. Nếu server chặn gói TLS lớn do PMTU/ICMP, log có thể báo `handshake timeout` mà không có PKIX cause. Kết hợp TLS debug với TCP retransmissions/capture khi dấu hiệu transport tồn tại, không tự import CA cho timeout.

## 10. Ví dụ Java HTTPS client có timeout và xác thực mặc định

### 10.1. Standalone Java HTTP Client: không bỏ xác thực

Ví dụ **Java 11+** trong lab, file nguồn minh họa `HttpsProbe.java`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsProbe {
    public static void main(String[] args) throws Exception {
        String url = "https://api.partner.example.test/health";
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.home=" + System.getProperty("java.home"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response =
                client.send(request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status=" + response.statusCode());
        System.out.println("HTTP version=" + response.version());
        System.out.println("TLS session present=" + response.sslSession().isPresent());
    }
}
~~~

**Tương thích:** Đoạn mã dùng API có từ Java 11 và không dùng `try (HttpClient ...)`, vì `HttpClient` chỉ có `AutoCloseable` trên một số JDK mới hơn. Việc đóng/dừng client và quản lý connection pool phụ thuộc phiên bản; ứng dụng production phải dùng lifecycle phù hợp thay vì suy từ ví dụ một request. **Không chạy/compile ví dụ trên production ngoài kế hoạch.**

Điều cần hiểu:

- Java `HttpClient` mặc định dùng cơ chế TLS/hostname verification phù hợp HTTPS; không tự cài trust-all.
- `connectTimeout` khác per-request `request.timeout`, còn DNS/proxy/timeouts implementation có nuances.
- Đặt `GET` chỉ trên endpoint read-only được cho phép.
- Nếu cần custom truststore, có thể cấu hình SSLContext nhưng phải giữ **hostname validation**.
- Nếu response HTTP 403 sau TLS handshake, đây không phải PKIX exception; xem auth/WAF/partner policy.
- `response.sslSession().isPresent()` chỉ có ý nghĩa khi HTTP client tạo TLS session theo implementation, không chứng minh server business-level identity.

### 10.2. Lưu ý lifecycle và tương thích phiên bản Java

Trên Java 11, `HttpClient` đã hỗ trợ HTTPS và timeout APIs như ví dụ trên; không gọi `close()` trên JDK không có phương thức ấy. Ở các bản Java mới hơn có API quản lý lifecycle riêng, quy trình đóng client có thể khác. Chọn đúng JDK môi trường học, ghi `java.version` và kiểm tra HTTP client implementation thực. Một `HttpClient` tạo mới cho mỗi phép thử cũng có connection pooling/session khác service đang chạy lâu; không dùng kết quả của probe để khẳng định toàn bộ production HTTP client đã được cấu hình giống nhau.

### 10.3. Khi app dùng framework khác, snippet này chỉ là đối chứng

Một probe dùng JDK `java.net.http.HttpClient` có thể PASS nhưng production gRPC Netty FAIL vì:

- Netty có trust manager riêng, PEM trust bundle riêng.
- Application dùng proxy config/custom SslContextBuilder.
- gRPC HTTP/2 ALPN, authority hoặc mTLS client identity khác.
- App certificate rotation/reload chưa áp vào connection pool.
- Target IP/SNI resolved khác, connection reuse ở production khác.

**Do đó snippet độc lập PASS không chứng minh toàn bộ Java app TLS đúng**. Trước tiên xác định production TLS client library/context.

## 11. Java raw SSLSocket: minh họa cách giữ IP và hostname chính xác

### 11.1. Lưu ý quan trọng: raw SSLSocket không tự giống HTTPS client

Một ứng dụng tạo `SSLSocket` trực tiếp không nhất thiết bật hostname verification chỉ vì TLS handshake thành công. Muốn thực hành đúng HTTPS identity semantics, cần đặt `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`; `SSLParameters.setServerNames(...)` điều khiển SNI. Hai setting **khác mục đích**.

### 11.2. Test TLS tới IP được ghim nhưng giữ FQDN

Ví dụ Java 11+ dưới đây **chỉ thực hiện handshake**, không gửi HTTP request và không bypass trust/hostname checks. Chỉ dùng với đích thử nghiệm được phép:

~~~java
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.List;

public class PinnedIpSniProbe {
    public static void main(String[] args) throws Exception {
        String hostname = "api.partner.example.test";
        String pinnedIp = "203.0.113.20";
        int port = 443;

        // Connect tới IP đã chọn, không phụ thuộc DNS cho TCP connect.
        try (Socket plain = new Socket()) {
            plain.connect(new InetSocketAddress(pinnedIp, port), 3000);
            plain.setSoTimeout(5000);

            // Layered socket dùng hostname làm peer host cho identity check.
            SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

            try (SSLSocket tls = (SSLSocket)
                    factory.createSocket(plain, hostname, port, true)) {
                SSLParameters params = tls.getSSLParameters();
                params.setServerNames(List.of(new SNIHostName(hostname)));
                params.setEndpointIdentificationAlgorithm("HTTPS");
                tls.setSSLParameters(params);
                tls.setSoTimeout(5000);
                tls.startHandshake();

                SSLSession session = tls.getSession();
                System.out.println("TLS=" + session.getProtocol());
                System.out.println("Cipher=" + session.getCipherSuite());
                System.out.println("Peer host=" + session.getPeerHost());
            }
        }
    }
}
~~~

**Cách đọc kết quả:**

- TCP được ghim tới `203.0.113.20`, URL/hostname identity được giữ là `api.partner.example.test`.
- SNI được gửi theo `SNIHostName` nếu provider/server hỗ trợ.
- Chain validation vẫn dùng default trust manager/JVM flags, còn hostname được kiểm tra nhờ `HTTPS` endpoint identification.
- Nếu handshake PASS, nó chứng minh **TLS server-auth tương ứng** với truststore/JDK của probe (và client cert nếu default key manager được cấu hình); **không chứng minh HTTP/ALPN/gRPC application hoạt động**.
- `SSLSocketFactory.getDefault()` có thể phản ánh JSSE defaults, nhưng app production dùng custom `SSLContext` thì khác.

Nếu không đặt `setEndpointIdentificationAlgorithm("HTTPS")`, việc `startHandshake()` PASS có thể chỉ chứng minh certificate chain trusted mà **chưa kiểm tra hostname**. Đây là lý do quan trọng để không so raw socket test đơn giản với HTTPS URL client rồi kết luận JVM xác thực host sai.

### 11.3. Đặt hostname và SNI không đồng nghĩa điều khiển HTTP Host

Ví dụ `PinnedIpSniProbe` không gửi HTTP request, vì thế không có Host header. Nếu muốn kiểm tra HTTP sau TLS, cần client HTTP có authority đúng; dùng `curl --resolve` cho đối chứng hoặc viết HTTP client đủ protocol. Không tự gửi HTTP/1.1 plaintext trên connection mà ALPN đã chọn `h2`.

## 12. Các nguồn khác biệt thường bị bỏ sót ngoài truststore/SNI

### 12.1. Proxy variables và Java ProxySelector không giống nhau

`curl` có thể đọc `HTTPS_PROXY`/`NO_PROXY`; Java `java.net.http.HttpClient` hoặc framework có proxy config/JVM properties riêng. JVM process có thể đi direct trong khi curl đi enterprise proxy (hoặc ngược lại), khiến hai đầu thấy certificate chain khác.

Cần đối chiếu:

- Proxy endpoint, CONNECT vs TLS interception.
- Proxy authentication, no-proxy ranges và DNS resolution point.
- Tên SNI mà TLS leg cuối dùng.
- Leaf fingerprint/issuer nhận ở cùng endpoint.
- App sidecar/service mesh transparent interception.
- HTTP response 407 (proxy auth), 502/504 (upstream proxy), khác JSSE PKIX failure.

Đừng thử bypass mandatory proxy bằng `--noproxy '*'` hay custom socket direct nếu policy không cho phép; dùng một **test endpoint lab** và ghi rõ path khác với production khi cần đối chứng.

### 12.2. DNS/IPv4/IPv6 và nhiều TLS endpoints

Cùng FQDN có thể resolve:

~~~text
api.partner.example.test A    203.0.113.20
api.partner.example.test A    203.0.113.21
api.partner.example.test AAAA 2001:db8:30::20
~~~

Một IP có certificate chain/virtual host được deploy đúng, IP khác thiếu intermediate hoặc đang dùng old cert. Java và curl chọn **remote IP khác nhau**, đưa ra kết quả trái nhau. Trước khi đổ lỗi truststore, ghim/ghi đúng IP trên hai clients mà vẫn giữ SNI/hostname, hoặc xem LB/edge certificate deployment consistency.

Với dual-stack, thử IPv4/IPv6 riêng theo quyền; Java DNS caching/Happy Eyeballs/selection tùy JDK/client có thể khác curl. **Không xóa AAAA** hay force IPv4 toàn cụm chỉ vì một phép thử bị lỗi.

### 12.3. TLS versions, cipher suites, ALPN

Java/OpenSSL/curl có thể đề xuất versions/ciphers khác:

- Java older runtime không hỗ trợ TLS 1.3 hoặc bị giới hạn suites.
- JDK security policy vô hiệu hóa SSLv3/TLSv1.0/TLSv1.1/cipher yếu.
- Server chỉ cho cipher khác với JSSE provider support.
- Client gRPC cần ALPN `h2`; TLS handshake PASS nhưng HTTP/2 negotiation/routing FAIL.
- HTTP/1.1 `curl` health PASS không chứng minh gRPC/HTTP2 path PASS.
- Gateway SNI/ALPN routing có thể chọn backend khác.

Cần JSSE ClientHello/ServerHello/ALPN logs, server TLS config và protocol-specific error. **Không hạ xuống TLS version/cipher yếu** như cách sửa chung; nâng JDK/server compatibility theo security owner.

### 12.4. Algorithm constraints của JDK

Java `java.security` có `jdk.certpath.disabledAlgorithms` và `jdk.tls.disabledAlgorithms` chi phối các thuật toán bị cấm/không hợp lệ. Một CA cũ hoặc leaf ký bằng thuật toán/key-size không được phép có thể bị Java từ chối dù OpenSSL trong một môi trường khác “verify ok”.

Tập trung debug `certpath` và exact cause `Algorithm constraints check failed`; xử lý bằng **cấp lại chain/certificate hoặc cập nhật server/JDK phù hợp**. Không xóa algorithm constraints để import cert cũ chỉ vì muốn handshake PASS.

### 12.5. Revocation: CRL/OCSP có thể khác giữa clients

Java PKIX revocation checking phụ thuộc configuration/provider/security properties; OpenSSL và curl có cách xử lý CRL/OCSP khác. Một client kiểm revocation nghiêm ngặt có thể fail do revoked cert hoặc không truy cập được CRL/OCSP endpoint (tùy hard/soft fail policy).

Cần đọc debug/certpath và policy thực; **không tắt revocation checking** chỉ để xem lỗi biến mất trên production. Nếu revocation responder bị chặn, phối hợp PKI/network owner để đảm bảo kết nối cần thiết và policy đúng.

### 12.6. Certificate rotation, rollout và connection reuse

- Server đã đổi certificate tại một LB endpoint nhưng endpoint khác chưa cập nhật.
- App Java có custom SSLContext khởi tạo từ secret cũ; file mới nhưng context chưa reload.
- Connection pool cũ vẫn giữ TLS sessions; request mới/reconnect mới bộc lộ lỗi.
- Certificate cross-signed chain/path chuyển đổi; một số JDK tin root mới, một số cũ không.
- Gateway/proxy TLS interception certificate thay đổi theo region.

Chẩn đoán cần mốc **deployment/rotation time, JVM start, truststore last update, new connection count, TLS session reuse và endpoint fingerprint**. Không restart tất cả pods hoặc import CA rộng trước khi biết bản nào đang thiếu.

### 12.7. mTLS client identity ở sidecar khác Java app

Trong service mesh, proxy có thể dùng SPIFFE/SDS certificates để thực thi mTLS **giữa workloads**, trong khi Java app gọi partner qua một connection TLS khác và dùng truststore riêng. Một số tổ chức đặt mTLS client identity ở **egress gateway**, không ở Java `javax.net.ssl.keyStore`.

Nếu partner thấy client certificate do gateway xuất trình, sửa keyStore trong JVM sẽ không thay certificate gateway. Ngược lại, nếu Java trực tiếp TLS đến partner qua TCP tunnel, Envoy mesh mTLS không tự thay certificate mà Java gửi ở TLS outer connection. Phải trace TLS termination boundaries, không gộp “mesh mTLS” với “app mTLS”.

## 13. Quy trình 12 bước đối chiếu Java với công cụ dòng lệnh

### Bước 1 — Ghi triệu chứng và khoanh lớp lỗi

Ghi exception type, nested `Caused by` chain đã redact, HTTP/gRPC status, request ID, thời gian và endpoint. Phân loại DNS, TCP connect, TLS handshake, hostname/PKIX, HTTP/gRPC rồi mới chọn công cụ. **Không thêm CA nếu socket chưa tới giai đoạn certificate validation.**

### Bước 2 — Xác định endpoint logic và endpoint thực

Ví dụ bảng giả định:

~~~text
URL host      = api.partner.example.test
Destination   = 203.0.113.21:443 (IP của failing attempt)
Source        = billing/worker-a, PodIP 10.244.7.23
Proxy         = none / CONNECT / sidecar (phải xác minh)
IP family     = IPv4
TLS SNI       = phải đọc từ ClientHello
Time          = 2026-12-08T10:20:00+07:00
~~~

Nếu server có nhiều A/AAAA, kiểm tra IP thật mà Java đã chọn chứ không lấy một record bất kỳ. Không ghi credentials trong URL/log.

### Bước 3 — Xác định TLS terminate tại đâu

Java có trực tiếp TLS tới partner không? Có HTTP proxy CONNECT, TLS interception, sidecar/mesh mTLS, ingress/egress gateway không? Client library là JDK HttpClient, Apache HttpClient, Netty/gRPC hay custom? Truststore/keyStore nào thực sự được **thành phần terminate TLS** sử dụng?

### Bước 4 — Xác nhận JVM/config runtime

Thu có kiểm soát `java.version`, `java.home`, vendor, container image/JVM process, default vs custom `SSLContext`, trustStore/keyStore path/type, cert rotation và reload behavior. Không dùng `JAVA_HOME` hoặc `keytool` của laptop như bằng chứng service runtime. Không log passwords hay `System.getProperties()` toàn bộ.

### Bước 5 — Giữ nguyên IP và FQDN

Nếu Java fail trên `203.0.113.21`, ghim đúng IP đó cho `curl --resolve` hoặc `openssl -connect`, vẫn giữ URL hostname/SNI. So IP tốt và IP lỗi để phát hiện edge certificate deployment drift, không đổi CDN IP khi đối chứng.

### Bước 6 — Xác minh SNI và hostname verification

Java ClientHello gửi SNI nào? OpenSSL có `-servername`, `-verify_hostname` và `-verify_return_error` không? Curl giữ URL host khi ghim IP không? Raw Java `SSLSocket` có `endpointIdentificationAlgorithm="HTTPS"` không? Một HTTP Host header đúng **không sửa SNI**.

### Bước 7 — So chain thực được server gửi

So SHA-256 fingerprints, leaf SAN, issuer, intermediate chain và validity từ cùng IP/SNI. Nếu khác, kiểm tra load balancer/virtual host/proxy interception trước khi đổi truststore.

### Bước 8 — So trust anchors và PKIX policy

Đọc truststore của Java `SSLContext` thực, không chỉ `cacerts` trên host. Đối chiếu root/intermediate fingerprints, custom TrustManager, `certpath` debug, algorithm constraints và revocation behavior với CA bundle của curl/OpenSSL.

### Bước 9 — Nếu có mTLS, so client identity

Xem `CertificateRequest`, acceptable CA/signature schemes, alias Java KeyManager thực chọn, `PrivateKeyEntry` và clientAuth EKU, server trust/authorization. Không đưa private key ra ngoài; certificate được liệt kê trong keytool không chứng minh đã được chọn gửi.

### Bước 10 — Tách TLS khỏi HTTP/gRPC

Handshake PASS chưa đủ cho HTTP authority/ALPN, proxy 407, WAF 403 hoặc gRPC/HTTP2. Nếu curl GET health PASS nhưng gRPC FAIL, cần so protocol, TLS identity, HTTP/2 ALPN, service method và proxy route.

### Bước 11 — Đối chứng một biến

Ví dụ so Java truststore A và B đã duyệt trên cùng staging JVM, hoặc cùng chain giữa Java 17 và 21; không đồng thời đổi CA, SNI, DNS, proxy, TLS version và mTLS identity. Kiểm soát tốc độ, endpoint và quyền khi tạo traffic.

### Bước 12 — Kết luận có bằng chứng và rollback

Báo cáo `observed` / `hypothesis` / `not_proven`, expected/actual certificate chain, trust anchors, SNI, key alias, owners và next controlled test. Chỉ triển khai CA/keystore/SNI/server certificate change theo review/security, canary, rollback và verify đúng Java workload.

## 14. Ma trận phép thử tương đương: không tuyên bố PASS sai bối cảnh

### 14.1. Chọn test theo mức tác động

| Test | Phép thử | Điều chứng minh | Điều **không** chứng minh |
| --- | --- | --- | --- |
| T0 | Đọc error/JSSE logs hiện có | Phase/cause Java | Tool khác cùng kết quả |
| T1 | Đọc JVM runtime + truststore metadata | Trust config khả dĩ | Custom client thực dùng config đó |
| T2 | Xem certificate chain fingerprints | Leaf/intermediate/SAN/issuer | Java trust anchors hợp lệ |
| T3 | `curl -v` trong cùng Pod/host | Curl TLS/HTTP theo CA/proxy đó | Java JSSE cùng trust |
| T4 | `curl --resolve` đúng IP Java chọn | Giữ URL host/SNI, loại biến DNS endpoint | DNS Java luôn đúng |
| T5 | OpenSSL có SNI+verify hostname+return error | OpenSSL policy outcome | Java PKIX chắc chắn PASS |
| T6 | Java JDK HttpClient staging | JSSE default behavior | Production custom SSLContext giống vậy |
| T7 | Java layered SSLSocket, verify host enabled | TLS tới IP ghim với SNI/hostname | HTTP2/gRPC chạy được |
| T8 | Client mTLS cert/key thử nghiệm được phép | Server client-auth cho identity đó | Java chọn cùng alias |
| T9 | Canary cấu hình sửa một biến | Hỗ trợ/bác giả thuyết hẹp | Toàn cluster không rủi ro |
| T10 | Read-only application request | Business path theo method/auth | Mọi application route đều tốt |

Thứ tự là gợi ý: khi T0–T2 chứng minh chain sai, có thể dừng và xử lý theo owner, không cần thử toàn bộ. Không tạo traffic ngoài quyền hoặc bật verbose debug toàn hệ thống.

### 14.2. Bảng các biến cần ghi riêng

~~~text
                         Java app | curl | OpenSSL
Network namespace/source:   ...     ...    ...
Remote IP:                  ...     ...    ...
FQDN/URL host:              ...     ...    ...
TCP port:                   ...     ...    ...
SNI in ClientHello:         ...     ...    ...
Hostname verified?:         ...     ...    ...
CA/trust source:            ...     ...    ...
Server leaf SHA-256:        ...     ...    ...
Intermediate(s):            ...     ...    ...
Client cert + alias:        ...     ...    ...
HTTP proxy/CONNECT:         ...     ...    ...
TLS version/ALPN:           ...     ...    ...
Time zone/timestamp:        ...     ...    ...
Result & nested cause:      ...     ...    ...
~~~

Nếu OpenSSL chỉ báo CONNECTED mà không có hostname verification, cột ấy phải là `NOT VERIFIED`, không phải PASS. Nếu curl chạy qua proxy còn Java direct, ghi `NOT COMPARABLE` cho so sánh route/chain.

### 14.3. Ví dụ server thiếu intermediate

~~~text
Java:
  ClientHello SNI api.partner.example.test
  Server sends leaf L (issued by Intermediate I)
  Server omits I
  Java truststore contains only Root R
  PKIX path building failed

OpenSSL in another environment:
  CA bundle/cache may already contain I
  verify ok under its trust policy
~~~

Lỗi thực có thể là **server không gửi intermediate**, không phải Java thiếu root. Giải pháp bền vững thường là server trình bày chain đầy đủ theo PKI và client được phân phối trust anchor đúng, không import tùy tiện leaf vào mọi cacerts.

### 14.4. Ví dụ custom SSLContext khác standalone

~~~text
Production Java 21 / Apache HttpClient:
  custom TrustManager from /run/secrets/partner-trust.p12 -> PKIX FAIL

Standalone Java 21 / java.net.http.HttpClient:
  default runtime cacerts -> TLS PASS
~~~

Đây là bằng chứng nghi custom truststore/SSLContext hoặc policy client khác, **nếu** đã xác minh cùng IP/SNI, proxy và certificate chain. Standalone Java PASS không chứng minh app production dùng JSSE defaults.

### 14.5. Thử nghiệm dễ gây nguy hiểm hoặc kết luận giả

| Cách làm | Vì sao sai | Cách đối chứng |
| --- | --- | --- |
| `curl -k` | Bỏ trust/hostname check | Curl verify mặc định hoặc CA bundle đã xác nhận |
| `openssl s_client -showcerts` đơn lẻ | Không nhất thiết verify hostname/abort khi cert fail | `-servername`, `-verify_hostname`, `-verify_return_error` |
| URL IP literal + `Host:` khác | SNI/hostname verifier có thể khác | `curl --resolve` hoặc layered SSLSocket |
| Import leaf cert vào global cacerts | Che chain/PKI và mở trust ngoài dự kiến | Sửa chain/CA distribution theo owner |
| Trust-all manager hoặc disable hostname | Bỏ xác thực identity, nguy cơ MITM | Xác minh PKIX/SAN/SNI thực |
| Bỏ client cert khi server yêu cầu mTLS | Không tương đương request thật | Test client identity được cấp quyền |
| Test từ laptop thay production Pod | DNS, JDK, CA, proxy, route khác | Đúng context hoặc ghi khác biệt |
| In JVM args/properties nguyên vẹn | Lộ keystore passwords/tokens | Selective/redacted metadata |
| Sửa DNS + CA + proxy cùng lúc | Không quy được nguyên nhân | Một biến, canary và rollback |

**Nguyên tắc:** Một phép thử chỉ có giá trị so sánh nếu biết rõ **nó thực sự kiểm tra điều gì**, không phải vì command exit code bằng 0.

## 15. Bảng quyết định: đọc đúng nguyên nhân trước khi đổi chứng thư

### 15.1. Từ Java exception tới phép đo cần làm

| Bằng chứng ở đúng Java runtime và TLS hop | Kiểm tra ưu tiên | Chưa thể kết luận |
| --- | --- | --- |
| `UnknownHostException` | Resolver, DNS cache, A/AAAA, proxy | Java truststore lỗi |
| `Connection refused` | Destination IP:port, listener, REJECT/RST | TLS certificate hết hạn |
| TCP timeout, không có ClientHello | Route, firewall, source IP, return path | CA không tin |
| `PKIX path building failed` | Actual trust anchors, intermediate chain, PKIX constraints | Root CA chắc chắn thiếu |
| `ValidatorException: validity check failed` | NotBefore/NotAfter, clock và chain | Chỉ cần import thêm CA |
| `Algorithm constraints check failed` | JDK security policy, signature/key size, chain | Có thể tắt policy an toàn |
| `No subject alternative DNS name matching` | URL hostname, SAN, SNI-selected leaf | Truststore thiếu CA là nguyên nhân duy nhất |
| Java nhận default leaf dù SNI mong đợi là api | Actual ClientHello SNI, LB vhost mapping | HTTP Host header có thể chữa TLS |
| URL IP FAIL, URL FQDN PASS | IP SAN, DNS SNI và authority | TCP IP route lỗi |
| `curl --cacert` PASS, Java PKIX FAIL | CA bundle curl vs JVM TrustManager | Java dùng đúng CA file của curl |
| OpenSSL `Verify return code: 0`, Java FAIL | OpenSSL hostname verification, SNI, algorithm/provider | Java JSSE bug |
| Java mTLS `certificate_required` | Client key store/alias/CertificateRequest | Server root thiếu trong Java |
| Java mTLS `bad_certificate` | Server logs, selected client identity/EKU/issuer | Một lỗi duy nhất do keyStorePassword |
| `KeyManager` không chọn alias | PrivateKeyEntry, acceptable CA, key algorithm, alias mapping | Store hoàn toàn trống |
| `protocol_version` hoặc `no cipher suites in common` | ClientHello/ServerHello versions/ciphers, policies | Cần import certificate |
| TLS handshake timeout với retransmission | MTU/route/TCP/proxy, server CPU, capture | PKIX là root cause |
| Java HTTP client PASS, gRPC client FAIL | ALPN h2, Netty TLS trust, mTLS/authority | Mọi Java clients cùng SSLContext |
| Java PASS sau restart khi Secret đã rotate | SSLContext reload, sessions/pool, rollover | Restart vĩnh viễn là cách sửa đúng |
| Curl trên Windows PASS, Java trên Windows FAIL | Schannel/OS trust vs JSSE/Windows-ROOT config | OS root tự đồng bộ vào JVM |
| Java FAIL chỉ ở một LB IP | Endpoint cert chain/SNI/clock deployment drift | Mọi CA stores của JVM sai |
| Java TLS PASS, HTTP 403 | Partner auth, allowlist, client cert identity mapping | TLS handshake thất bại |
| Java qua mesh nhận HTTP 502 | Sidecar/gateway upstream TLS/trust/route | JVM chắc chắn PKIX lỗi |
| `ssl,handshake` debug không thấy ClientHello | Request chưa tới TLS hop, logging/proxy/client path | Server đang gửi sai certificate |

Các tình huống có nhiều nguyên nhân khả dĩ. `SSLHandshakeException` là loại wrapper, nên **nested exception, handshake phase và remote log** có giá trị hơn chỉ tên exception.

### 15.2. “Thấy certificate rồi” chưa chứng minh identity đúng

Một leaf hiển thị trong keytool/OpenSSL có thể:

- Được chọn do **SNI khác** với Java request.
- Được CA tin nhưng **SAN không chứa URL hostname**.
- Còn hạn nhưng **EKU/key usage/algorithm** không được chấp nhận.
- Có issuer root được tin nhưng thiếu intermediate ở Java.
- Là certificate của **proxy TLS interception**, không phải partner backend.
- Là cert của LB IP A, còn JVM fail trên LB IP B.
- Là client cert trong keystore nhưng **không có private key** để ký.
- Được server tin PKIX nhưng bị từ chối ở application authorization.

Thứ tự luôn là **đúng TLS hop → đúng SNI/IP → đúng chain → đúng trust anchors → đúng hostname → đúng mTLS identity → HTTP/gRPC**.

## 16. Sửa đúng vấn đề mà không làm yếu TLS

### 16.1. Nếu thiếu trust anchor của private PKI

1. Xác minh CA fingerprint/issuer bằng kênh PKI/partner đáng tin cậy, không “trust” một CA chỉ vì nó được gửi qua kết nối thất bại.
2. Chọn application-scoped truststore hoặc cơ chế phân phối CA đã được duyệt; cân nhắc blast radius của global `cacerts`.
3. Kiểm tra store type/provider, file permissions, JVM actual path và custom SSLContext.
4. Bảo vệ passwords qua secret manager/approved runtime methods; không ghi literal vào `-D...Password=...` logs/histories.
5. Xác minh reload behavior: file mới không bắt buộc thay TrustManager đã tạo trong process.
6. Canary một workload/endpoint đã cấp quyền; đo certificate path, SAN, TLS và business request.
7. Giữ rollback với truststore cũ, hỗ trợ cross-signed/rotation overlap khi cần, không xóa anchors chưa đánh giá impact.

Trust expansion là **thay đổi bảo mật**: một root CA mới có thể cấp chứng thư cho nhiều host theo policies được chấp nhận; không áp lên toàn bộ JDK fleet nếu chỉ một service cần.

### 16.2. Nếu server chain thiếu intermediate

Ưu tiên phối hợp server/LB owner cấu hình **leaf + intermediate(s)** đầy đủ, đúng SNI/virtual host, consistent trên tất cả backend IPs. Root thường ở client truststore, không nhất thiết server gửi. Đọc cross-signing/path variants; không import một leaf chưa được xác minh vào cacerts production làm “mẹo”.

### 16.3. Nếu hostname hoặc SNI sai

- Sửa URL hostname/alias theo danh tính có trong SAN **nếu** business routing đúng.
- Hoặc server PKI cấp lại certificate có SAN phù hợp, cấu hình SNI virtual host ở edge.
- So cả HTTP Host/:authority và server router sau TLS, nhưng **không nhầm Host header là SNI**.
- Giữ hostname verification enabled trên Java/curl/OpenSSL. Không dùng trust-all/`HostnameVerifier((h,s)->true)`.

### 16.4. Nếu mTLS client certificate bị từ chối

- Đối chiếu server `CertificateRequest`, trusted issuer CAs, signature schemes và client identity policy.
- Xác minh Java key store có `PrivateKeyEntry`/client leaf EKU `clientAuth`/full chain/private key usable và alias được chọn.
- Nếu dùng HSM/PKCS11, xác minh provider/session/token status theo owner, không xuất private key.
- Nếu mTLS do mesh/egress proxy terminate, sửa ở nơi **proxy** giữ key/cert, không JVM.
- Rotate client cert/keys với overlap theo PKI, canary và rollback; không mạo danh identity khác để thử.

### 16.5. Nếu policy TLS version/algorithm không tương thích

Đọc JDK/client/server support, `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms`, cert key size/signatures, cipher negotiation và ALPN. Đề xuất nâng client/server PKI hoặc JDK theo security owner; **không bỏ algorithm constraints, hạ xuống TLS lỗi thời hoặc tắt revocation** để làm endpoint “sống”.

### 16.6. Khi phép thử chưa đủ

Nếu thiếu endpoint IP thực, JVM custom SSLContext details, server logs hoặc JSSE debug:

- Ghi `NOT VERIFIED` cụ thể cho biến còn thiếu.
- Nhờ đúng owner (Java service, PKI, networking, proxy/mesh) cung cấp evidence có RBAC.
- Tránh thay nhiều biến, không sao chép keyStore/trustStore production xuống máy cá nhân.
- Không khẳng định “cài CA sẽ sửa hết” khi chưa biết certificate chain/SNI và error phase.
- Mỗi fix phải được áp trên canary, kiểm chứng lại **đúng Java workload** và có rollback.

**Một bài chẩn đoán đạt yêu cầu khi chứng minh được lỗi thuộc tầng nào**, dù quyết định cuối cùng là dừng để bổ sung bằng chứng thay vì chỉnh TLS ngay.

## 17. Tình huống A — Curl trên Linux PASS nhưng Java PKIX FAIL

**Bối cảnh giả định:** Trên cùng Pod, `curl https://api.partner.example.test/health` trả HTTP 200. Java `java.net.http.HttpClient` trả:

~~~text
javax.net.ssl.SSLHandshakeException: PKIX path building failed
Caused by: SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

**Bằng chứng phải lấy:**

1. Xác minh curl và Java cùng **remote IP, SNI, proxy path**, IP family, thời điểm.
2. Xem `curl -v` đang dùng hệ CA của OpenSSL/libcurl hay OS trust.
3. Xem `java.home`, actual TrustManager/`cacerts`/custom store của Java.
4. So SHA-256 CA fingerprint/issuer trong chain với store Java; có root hoặc intermediate tương thích không?
5. Đọc `javax.net.debug=ssl,handshake,trustmanager` và `certpath` nếu cần, trên test có kiểm soát.

**Kết luận có điều kiện:** Java trust path khác curl là giả thuyết mạnh **nếu** chain và endpoint giống nhau. Không import certificate một cách mù quáng; verify CA qua PKI owner, phân phối trust hẹp và test canary. Curl 200 không chứng minh Java truststore đã đúng.

## 18. Tình huống B — Server không gửi intermediate certificate

**Bối cảnh:** Server trình bày leaf `api.partner.example.test` do `Intermediate-2026` ký nhưng handshake không gửi intermediate. Java chỉ tin root `Root-CA`. Curl trên laptop lại PASS vì OS/intermediate cache khác.

**Đối chiếu:**

- `openssl s_client -showcerts` đúng SNI/IP liệt kê leaf nhưng thiếu `Intermediate-2026`.
- Leaf Issuer = Intermediate; Java PKIX debug không tìm được issuer để dựng path.
- Java truststore có đúng root fingerprint, nhưng **root đơn lẻ không tự thay missing intermediate**.
- Laptop OpenSSL có thể dựng path nếu có intermediate local; cần ghi rõ nguồn.
- Không dựa vào AIA fetching luôn hoạt động trong Java/container.

**Kết luận:** Khả năng cao **server chain chưa đầy đủ**. Phối hợp LB/server owner cung cấp intermediate chain theo PKI, kiểm tra mọi IP/virtual host. Tránh import leaf server vào từng JVM làm workaround lâu dài.

## 19. Tình huống C — Java gọi IP literal, SNI thiếu hoặc không khớp

**Bối cảnh:** Production cấu hình URL `https://203.0.113.20/health`, trong khi server dùng nhiều TLS virtual hosts trên cùng IP và chỉ có certificate SAN `DNS:api.partner.example.test` cho đúng SNI.

**Phân tích:**

1. Java gọi IP literal thường không có DNS SNI như khi dùng FQDN.
2. Server có thể chọn default certificate `default.partner.example.test`.
3. Hostname verifier cho URL IP cần SAN dạng IP Address nếu thực sự xác thực IP.
4. Thêm HTTP header `Host: api.partner.example.test` không sửa ClientHello/hostname check.
5. Dùng `curl --resolve 'api.partner.example.test:443:203.0.113.20' https://api.partner.example.test/health` để test đúng SNI/URL hostname, hoặc Java layered socket trong lab.

**Kết luận:** Cần dùng FQDN/certificate virtual host theo hợp đồng endpoint hoặc cấp cert có SAN phù hợp, **không tắt hostname verification**.

## 20. Tình huống D — Chain trusted nhưng SAN không có hostname Java dùng

**Bối cảnh:** Java đã validate certificate chain tới root được trust, nhưng URL là `https://payments.api.example.test` còn SAN chỉ có `DNS:api.example.test`. Exception là `No subject alternative DNS name matching payments.api.example.test`.

**Điều tra:** So URL authority, SNI, actual leaf SAN và proxy/redirect behavior. Nếu URL dùng CNAME alias mà certificate không có alias, DNS CNAME đúng **không giúp hostname verification** tự chấp nhận tên alias. Wildcard SAN có độ sâu phù hợp riêng, không phải wildcard mọi subdomain.

**Kết luận:** Đây là lỗi **identity/SAN**, không phải thiếu CA. Server owner cấp certificate đúng SAN hoặc client dùng canonical host được phép; không import thêm root.

## 21. Tình huống E — Key store mTLS chỉ có trustedCertEntry

**Bối cảnh:** Client Java được cấu hình `javax.net.ssl.keyStore=/run/secrets/client.p12`. `keytool -list -v` cho alias `client-cert` nhưng entry type chỉ `trustedCertEntry`; server gửi CertificateRequest và Java không có certificate+private key để xuất trình.

**Bằng chứng:**

- `keytool` entry type không phải `PrivateKeyEntry`.
- Java JSSE key manager không chọn được client identity phù hợp.
- Server logs thấy no client certificate hoặc TLS alert `certificate_required`/`bad_certificate`.
- Client truststore vẫn có root server nên certificate server verification có thể PASS trước đó.

**Kết luận:** Import public client cert không đủ; cần PKI owner cấp/triển khai **private-key entry + client certificate chain** qua secret manager/HSM và đúng permissions. Không xuất private key vào ticket.

## 22. Tình huống F — Nhiều private-key aliases, KeyManager chọn nhầm

**Bối cảnh:** PKCS12 có `client-2025` và `client-2026`; cả hai là `PrivateKeyEntry`, nhưng service mới yêu cầu client identity 2026. Framework cấu hình alias cũ; server từ chối.

**Đo:**

1. Đọc expiry/EKU/issuer/SAN của từng alias (không in private key).
2. Đọc effective framework client certificate alias setting.
3. Dùng JSSE debug keymanager và server logs để xem **cert thực được gửi**.
4. So issuer acceptable CA list/signature schemes với alias/key type.
5. Kiểm tra keystore/key password/provider/HSM có unlock được đúng key không.

**Kết luận:** Có đúng certificate trong file chưa đủ; key manager phải **chọn và dùng đúng alias**. Điều chỉnh alias theo owner và verify server identity mapping bằng canary.

## 23. Tình huống G — JVM chạy JRE trong container khác JDK của laptop

**Bối cảnh:** Developer thêm CA vào `/usr/lib/jvm/java-21/lib/security/cacerts` trên laptop, nhưng service thật chạy image có `java.home=/opt/runtime`. Java production vẫn PKIX FAIL.

**Phân tích:** `keytool -list -cacerts` trong shell laptop chỉ phản ánh tool/JDK đó. App container có runtime store khác, hoặc custom `SSLContext`. Đọc JVM process version/home, mounted cert path/permissions, config image/build và store fingerprints; không tự sửa global cacerts mà không biết runtime.

**Kết luận:** **Sai runtime/store** là ứng viên mạnh. Cấp CA đúng nơi Java thực dùng, theo cơ chế image/secret rollout được kiểm soát; không cài package tùy tiện vào container đang chạy.

## 24. Tình huống H — JVM flag trỏ cacerts nhưng framework dùng custom SSLContext

**Bối cảnh:** Operator thêm `-Djavax.net.ssl.trustStore=/opt/jre/lib/security/cacerts` nhưng service Spring/Apache HttpClient tạo SSLContext từ `/run/secrets/api-trust.p12`. `PKIX path building failed` không đổi.

**Chẩn đoán:**

- Xem framework version/config, SSLContext/TrustManager factory và app startup logs.
- So certificate fingerprints trong `api-trust.p12` với JDK `cacerts`.
- Standalone JDK HTTP client có thể PASS nhưng application custom HTTP client FAIL.
- Nếu cùng app có nhiều HTTP clients, xác định lỗi thuộc client object nào.
- Không in secret/bulk properties hoặc đổi tất cả JVM trust stores.

**Kết luận:** JVM flags **không tự override custom SSLContext**. Thay đúng application-scoped truststore/SSL bundle và reload theo owner; canary cùng client implementation.

## 25. Tình huống I — Proxy TLS inspection khiến curl/Java nhận chain khác

**Bối cảnh:** Curl từ desktop qua enterprise proxy nhận leaf issuer `Corporate TLS Proxy CA` và HTTP 200; Java trong Kubernetes gọi direct đến partner, nhận public cert nhưng thiếu trust anchor hoặc có policy egress chặn.

**Phân tích:**

1. Xác định curl proxy environment/CONNECT, Java ProxySelector/framework proxy.
2. So leaf fingerprint/issuer mà hai clients **thực nhận**.
3. So remote IP và source network context.
4. Nếu proxy intercept TLS hợp lệ, Java qua proxy có thể cần enterprise CA theo security policy, nhưng Java direct có thể cần public/private PKI riêng.
5. Đừng tự thêm enterprise CA vào global JDK hoặc bypass proxy ngoài policy.

**Kết luận:** Hai phép thử không tương đương đường đi/CA. Phải xác định TLS termination và security architecture trước khi sửa Java.

## 26. Tình huống J — Một IP phía CDN/LB gửi chain cũ

**Bối cảnh:** `api.partner.example.test` trả hai A records. Java chọn `203.0.113.21` và PKIX/hostname FAIL; curl thỉnh thoảng chọn `203.0.113.20` và PASS.

**Thử nghiệm:**

- Dùng `curl --resolve` để ghim từng IP trong **cùng hostname/SNI**.
- Dùng `openssl -connect 203.0.113.20/21:443 -servername ... -verify_hostname ...` tương ứng.
- So leaf fingerprint/issuer/SAN và intermediate chain giữa edges.
- Đọc Java DNS caching/connection reuse/IPv4/IPv6 preference.
- Kiểm tra L7 LB/proxy routing theo SNI/ALPN khác nhau.

**Kết luận:** Certificate rollout không đồng nhất ở LB/CDN có thể là root cause khi đúng IP/SNI reproduces difference. Không cần “sửa truststore Java” cho cả cụm nếu server edge đang sai.

## 27. Tình huống K — Certificate chưa hiệu lực vì JVM/host clock sai

**Bối cảnh:** Server leaf có NotBefore `2026-12-08T03:30:00Z`, nhưng một VM/container host clock chạy chậm trước mốc đó, trả `CertificateNotYetValidException`.

**Kiểm chứng:** So current time/UTC trong host/JVM, certificate validity/issuer, NTP sync và nested cause. Không nhầm timezone presentation với clock skew thật. Một Java process vẫn chạy được HTTP dưới proxy có thể che sự khác biệt chain/time.

**Kết luận:** Cần sửa **đồng hồ/hạ tầng thời gian** theo owner hoặc xem rotation schedule; không disable validity checks hoặc import leaf để né.

## 28. Tình huống L — JDK từ chối algorithm yếu mà OpenSSL khác cho PASS

**Bối cảnh:** Java PKIX debug nêu `Algorithm constraints check failed` cho certificate chain dùng thuật toán/key size không đáp ứng `jdk.certpath.disabledAlgorithms`. Một tool OpenSSL với policy khác verify OK.

**Quy trình:** So exact leaf/intermediate fingerprint, JDK vendor/version/security properties, signature algorithms/key sizes và TLS negotiated algorithms. Xác định server có thể cấp lại chain theo PKI mạnh hơn và client runtime có thể nâng tương thích an toàn.

**Kết luận:** Đây là **security policy mismatch**, không phải bằng chứng Java bug. Không xóa disabledAlgorithms hoặc hạ TLS ciphers để endpoint chạy được.

## 29. Tình huống M — TLS version hoặc cipher không tương thích

**Bối cảnh:** Một JVM cũ chỉ đề xuất TLS versions/cipher suites không còn được server chấp nhận. Curl với OpenSSL mới kết nối thành công; Java nhận `protocol_version` hoặc `handshake_failure`.

**Bằng chứng:** Java ClientHello `supported_versions`/cipher suites, server TLS minimum version, negotiated TLS/cipher của curl/OpenSSL, JDK version/provider và security properties. Một certificate vẫn có thể hoàn toàn hợp lệ, nhưng handshake dừng **trước bước PKIX trust validation**.

**Kết luận:** Đây là nhánh **TLS protocol/cipher compatibility**. Ưu tiên nâng runtime/peer config theo chuẩn bảo mật, không bật SSLv3/TLS 1.0 hoặc cipher yếu để “đối chứng” trên production.

## 30. Tình huống N — Curl HTTP/1.1 PASS, Java gRPC HTTP/2 FAIL

**Bối cảnh:** Curl GET `/health` qua HTTPS trả 200. Java gRPC dùng TLS/HTTP2 nhận `UNAVAILABLE`/ALPN negotiation failure hoặc HTTP/2 GOAWAY.

**Chẩn đoán:**

- Kiểm tra TLS handshake thực đã hoàn thành, certificate trust/SAN và mTLS identity đúng chưa.
- So ALPN `h2` support của Java/Netty TLS provider với server/gateway.
- HTTP/1.1 health path có cùng SNI/authority/route và backend với gRPC method không?
- Kiểm tra HTTP/2 connection prefacing, authority mapping, TLS proxy/gateway và gRPC method/server logs.
- Nếu gRPC thông nhưng deadline exceeded, chuyển sang timeout/route/app latency, không tự đổ CA.

**Kết luận:** HTTP/1.1 HTTPS thành công **không chứng minh** HTTP/2 gRPC path. Không đổi truststore chỉ vì gRPC status khác 200.

## 31. Tình huống O — Kubernetes Secret đã rotate nhưng SSLContext vẫn cũ

**Bối cảnh:** Client certificate mới được mount vào container lúc 10:10, nhưng Java tạo `SSLContext` tại startup 09:00 và key manager vẫn dùng cert cũ đến khi kết nối mới fail mTLS.

**Đo:**

- Secret/keystore file version và fingerprint hiện tại, JVM startup/config revision.
- JSSE client Certificate message trên **new handshake**, alias/fingerprint thực được gửi.
- Framework có hot reload key/trust material hay chỉ load once?
- Existing TLS connections/session resumption có che lỗi certificate rotation không?
- Rollout strategy và proxy/sidecar identity có đang dùng secret khác không?

**Kết luận:** Secret file đã đổi **không đảm bảo** live SSLContext reload. Sửa theo app framework/PKI runbook và rolling canary có drain/rollback, không restart toàn cluster theo phỏng đoán.

## 32. Tình huống P — Revocation check và egress tới CRL/OCSP

**Bối cảnh:** Java PKIX debug cho lỗi revocation hoặc không lấy được trạng thái certificate trong môi trường bật checking nghiêm ngặt. Curl có thể PASS vì backend CA/revocation policy khác.

**Phép đo:** Đọc `certpath` nested cause, PKI revocation policy, OCSP/CRL URIs trong cert và endpoint/network egress logs (không public IP/URL nhạy cảm ngoài nhóm). Xem fail-open/fail-closed behavior và cache theo provider. Không kết luận mọi PKIX failure do revocation.

**Kết luận:** Nếu revocation được thiết kế bắt buộc, phải khôi phục **PKI responder reachability hoặc certificate status**; không tắt revocation checking để vượt qua một outage mà chưa có security approval.

## 33. Tình huống Q — Curl trên Windows dùng OS trust, Java dùng cacerts riêng

**Bối cảnh:** Curl trên Windows build dùng Schannel tin enterprise CA từ Windows certificate store, nên HTTPS PASS. Java OpenJDK dùng default JDK `cacerts` không chứa CA ấy nên PKIX FAIL.

**Cần xác minh:**

1. `curl -V` hoặc build documentation để biết TLS backend; không mặc định mọi curl Windows dùng Schannel.
2. Java vendor/provider, `java.home`, trustStore path và có cấu hình SunMSCAPI `Windows-ROOT` không.
3. Root CA fingerprint từ **Windows store** và Java store, cùng server leaf/chain.
4. Proxy/TLS inspection path trong hai clients có giống nhau không.
5. Nếu tổ chức quản trị Windows root trust, chọn cách tích hợp vào Java/managed truststore **được bảo mật duyệt**, không import CA từ một nguồn không xác minh.

**Kết luận:** OS trust và JSSE trust có thể độc lập. Curl Windows PASS không chứng minh JDK `cacerts` đã trust enterprise PKI.

## 34. Tình huống R — TLS handshake timeout vì packet lớn trên VPN

**Bối cảnh:** TCP SYN/SYN-ACK/ACK hoàn tất. ClientHello nhỏ và ServerHello tới được, nhưng TLS Certificate/handshake data bị retransmission qua tunnel MTU thấp; Java báo handshake/read timeout.

**Chẩn đoán:** TCP packet capture có giới hạn ở client/node/VPN, PSH/ACK/retransmits, PMTUD/ICMP Fragmentation Needed/Packet Too Big, MSS/ESP encapsulation và backend CPU. Kiểm tra cert chain size và JDK TLS 1.3 encrypted handshake behavior; không kỳ vọng certificate luôn ở dạng plaintext trong PCAP.

**Kết luận:** Nếu có bằng chứng size threshold và PMTU blackhole, lỗi thuộc **network dataplane**, không phải Java thiếu CA. Đề xuất MTU/MSS/ICMP policy fix theo owner, không tắt TLS verification.

## 35. Tình huống S — mTLS handshake PASS nhưng HTTP 403

**Bối cảnh:** Java trình bày client certificate hợp lệ và bắt tay TLS hoàn thành. Partner trả HTTP 403 vì application authorization mapping chưa cho service identity mới.

**Bằng chứng:** Client cert fingerprint/subject/SAN (đã redact), server TLS verification log PASS, application policy/ACL/mTLS principal mapping, request URI/method/token và partner access logs.

**Kết luận:** **PKIX và mTLS peer-authentication PASS không đồng nghĩa business authorization PASS**. Sửa identity-policy/role mapping tại đúng gateway/server owner, không tự thay truststore hoặc client key nếu cert hợp lệ.

## 36. Tình huống T — OpenSSL CONNECTED bị báo nhầm là chứng thư hợp lệ

**Bối cảnh:** Người trực chạy `openssl s_client -showcerts -connect 203.0.113.20:443` và nhìn dòng `CONNECTED`, kết luận server certificate/SNI hoàn toàn đúng. Java HTTPS vẫn hostname mismatch.

**Lỗi trong phép thử:**

- Lệnh OpenSSL không truyền `-servername api.partner.example.test` nên server chọn default certificate.
- Không bật `-verify_hostname api.partner.example.test`.
- Có thể không dừng ở certificate verify error nếu không dùng `-verify_return_error`.
- Kết nối TCP thành công không đủ để nói PKIX + hostname verification PASS.

**Đối chứng đúng:** `openssl s_client -connect 203.0.113.20:443 -servername api.partner.example.test -verify_hostname api.partner.example.test -verify_return_error`, cùng trust CA thích hợp và server logs; so fingerprint với Java actual chain.

**Kết luận:** Một tool chỉ nói CONNECTED không phải TLS security proof. Không đổ lỗi Java chỉ vì OpenSSL không kiểm giống nó.

## 37. Tình huống U — Java raw SSLSocket handshake PASS, HTTPS client FAIL

**Bối cảnh:** Một chương trình test dùng `SSLSocketFactory.getDefault().createSocket(...)` rồi `startHandshake()` và báo SUCCESS. Ứng dụng `HttpsURLConnection` hoặc JDK HttpClient nhận hostname mismatch.

**Diễn giải:** Raw `SSLSocket` không bắt buộc kích hoạt HTTPS endpoint identification giống HTTP client. Nó có thể chỉ kiểm certificate chain mà không kiểm DNS hostname. Đặc biệt nếu test kết nối IP literal và không đặt SNI, chain/default cert có thể khác.

**Cách đo:** Kiểm tra raw code có `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` và đúng `SNIHostName`, cách tạo layered socket giữ peer hostname, compare same IP/SNI/chain and verifier. Không thay app production thành raw socket thiếu hostname validation.

**Kết luận:** Probe TLS đơn giản PASS không chứng minh HTTPS hostname identity đúng. **Thêm kiểm tra**, không tắt kiểm tra.

## 38. Tình huống V — Trust path khác do cross-signed CA / root rotation

**Bối cảnh:** Partner chuyển chain sang intermediate có thể nối tới root mới; Java 17 image cũ chỉ tin root trước, trong khi Java 21 mới/curl OS store có trust anchor khác. Một số requests PASS, số khác fail sau LB rollout.

**Phân tích:**

1. Thu full server-sent chain fingerprints theo IP/SNI/time.
2. Xem issuer/cross-sign paths, SKI/AKI, root fingerprints, JDK providers và algorithm constraints.
3. Kiểm tra roots trong truststore của **JVM thực**, không chỉ root subject names.
4. Không tin một certificate chỉ vì subject `Example Root` trùng; public key/fingerprint/cross-sign signature matters.
5. Partner/PKI owner xác nhận rotation plan, overlap trust và chain delivery đồng nhất.
6. Canary các JDK versions thật và các LB endpoints; tránh import cả bộ cert từ một nguồn không được xác minh.

**Kết luận:** Lỗi có thể do **trust-anchor migration/cross-sign path**, không đơn giản “cần root CA bất kỳ có cùng tên”. Thiết kế PKI rotation và trust distribution phải đồng bộ có rollback.

## 39. Mẫu biên bản đối chiếu Java TLS, CLI, trust store, key store và SNI

Các giá trị dưới đây đều là **giả định** phục vụ học tập, không phải chứng cứ của một hệ thống thực. Khi ghi biên bản production, thay những trường chưa có evidence bằng `UNKNOWN` hoặc `NOT VERIFIED`; tuyệt đối không tự tạo dữ liệu chứng minh.

~~~yaml
incident_id: NET-JAVA-TLS-20261208-007
lesson: "Đối chiếu trust store, key store và SNI giữa Java với công cụ dòng lệnh"
status: investigating
time_window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:25:00+07:00"
  clock_sync: "chưa đối chiếu giữa client, proxy, gateway và server"
impact:
  symptom: "Ứng dụng Java báo SSLHandshakeException / PKIX path building failed"
  workload: "billing/worker-a (giả định)"
  affected_requests: "chưa đo"
  business_impact: "chưa xác minh"
runtime:
  cluster_context: "production-example; phải đối chiếu thật"
  namespace: billing
  pod: worker-a
  node: "chưa xác minh"
  java_version: "JDK 21 (giả định, cần xác minh)"
  java_vendor: "chưa xác minh"
  java_home: "/opt/java/runtime (ví dụ)"
  http_client_library: "java.net.http.HttpClient hoặc custom; cần xác minh"
  ssl_provider: "JSSE default/custom; chưa xác minh"
  custom_ssl_context: "chưa xác minh"
target:
  url_redacted: "https://api.partner.example.test/health"
  hostname_expected: api.partner.example.test
  destination_port: 443
  dns_a_aaaa: "203.0.113.20 / other IPs; giả định"
  actual_remote_ip_of_failing_attempt: "203.0.113.20; cần log"
  source_ip: "chưa xác minh"
  proxy_or_mesh: "none/CONNECT/inspection/egress gateway; chưa xác minh"
tls:
  sni_sent_by_java: "chưa có ClientHello evidence"
  hostname_verifier_name: "api.partner.example.test; cần xác minh"
  tls_version: "chưa xác minh"
  tls_cipher: "chưa xác minh"
  alpn: "h2/http1.1/none; chưa xác minh"
  server_leaf_subject: "chưa xác minh"
  server_leaf_san: "chưa xác minh"
  server_leaf_sha256: "chưa lấy"
  server_leaf_not_before_after: "chưa lấy"
  server_intermediate_sha256: "chưa lấy"
  server_root_trust_anchor_sha256: "chưa lấy"
  server_chain_complete: "UNKNOWN"
  certificate_name_validation: "UNKNOWN"
  certpath_algorithm_constraints: "chưa đối chiếu"
  revocation_policy: "chưa đối chiếu"
java_trust:
  default_jssecacerts_or_cacerts: "chưa xác minh"
  javax_net_ssl_trustStore: "chưa xác minh"
  trustStoreType: "JKS/PKCS12/PKCS11; cần xác minh"
  custom_trust_manager: "chưa xác minh"
  expected_trust_anchor_present: "UNKNOWN"
  trust_manager_reloaded_after_cert_rotation: "UNKNOWN"
  store_password_in_ticket: false
java_mtls:
  server_requires_client_certificate: "chưa xác minh"
  keyStore_path_redacted: "chưa xác minh"
  keyStoreType: "chưa xác minh"
  client_alias_selected: "chưa đọc keymanager debug"
  client_entry_type: "PrivateKeyEntry? cần kiểm tra"
  client_certificate_eku: "clientAuth? cần kiểm tra"
  client_certificate_sha256: "chưa xác minh"
  private_key_exported: false
  server_trusts_client_issuer: "UNKNOWN"
cli_comparison:
  command_context: "same Pod/network namespace? chưa xác minh"
  curl_tls_backend: "OpenSSL/Schannel/other; chưa xác minh"
  curl_remote_ip: "chưa xác minh"
  curl_sni_hostname: "chưa xác minh"
  curl_ca_bundle_or_cacert: "chưa xác minh"
  curl_proxy: "chưa xác minh"
  curl_hostname_verified: "UNKNOWN"
  curl_tls_and_http_result: "PASS được báo cáo; chưa tái hiện"
  openssl_connect_target: "chưa xác minh"
  openssl_servername: "chưa xác minh"
  openssl_verify_hostname: "UNKNOWN"
  openssl_verify_return_error: "UNKNOWN"
  openssl_cafile: "chưa xác minh"
  openssl_result: "NOT_TESTED"
java_diagnostics:
  exception: "SSLHandshakeException (giả định)"
  nested_cause: "SunCertPathBuilderException (giả định)"
  observed_handshake_phase: "chưa có debug"
  server_certificate_received: "UNKNOWN"
  client_certificate_request: "UNKNOWN"
  client_certificate_selected: "UNKNOWN"
  tcp_connect_completed: "chưa đo"
  tls_client_hello_sni: "chưa đo"
  tls_alert_origin: "chưa xác minh"
  jsse_debug_enabled: false
observed:
  - "Báo cáo Java PKIX FAIL; cần thu log source thực"
hypotheses:
  - "Java custom truststore thiếu CA đang được server sử dụng"
  - "Server không gửi intermediate hoặc một LB endpoint dùng chain cũ"
  - "Curl và JVM đi qua proxy/TLS identity khác nhau"
not_proven:
  - "Chưa chứng minh curl/Java có cùng IP, SNI và proxy"
  - "Chưa xác định Java TrustManager nào là hiệu lực"
  - "Chưa đối chiếu trust-anchor fingerprints"
next_safe_steps:
  - "Đọc JVM java.home, client library và SSLContext config đã redact"
  - "So server-sent chain tại đúng IP/SNI theo giới hạn quyền"
  - "Đọc truststore/keystore entry metadata và JSSE debug trên canary"
  - "Giữ TLS verification, thử HTTPS read-only cùng context"
change_control:
  owner: "Java service + PKI + partner TLS owner + SRE"
  change_approved: false
  change_scope: "chưa có"
  canary_and_rollback: "chỉ thiết kế khi root cause có evidence"
  changes_made: "Không sửa store, SNI, proxy, CA hay TLS policy"
security:
  private_keys_or_passwords_in_ticket: false
  credentials_in_command_history: false
  raw_jsse_logs_access: "restricted"
  raw_pcap_access: "restricted"
~~~

Khi sử dụng thực tế, giữ **timestamp có timezone, Java process/runtime ID, remote IP đã chọn, TLS certificate fingerprints, mTLS client identity và truststore fingerprints** để ghép giữa các công cụ. Phân biệt screenshot log đã redact với raw debug. Không lưu certificate private key, truststore/keyStore passwords, HTTP Authorization headers, full JVM props hoặc packet payload nhạy cảm trong ticket công khai. Nếu thiếu quyền, ghi blocker cho đúng owner chứ không mượn credentials hay tự nâng đặc quyền.

## 40. Bài tập thực hành có đáp án định hướng

### Bài A — Trust store và key store khác nhau thế nào?

**Đề:** Java client cần kiểm tra HTTPS server certificate và cũng phải gửi client certificate vì API yêu cầu mTLS. Hai store có chức năng gì?

**Đáp án:** Trust store cung cấp trust anchors để **Java tin server**; key store cung cấp `PrivateKeyEntry` (client private key + chain) để **Java tự xác thực với server**. Server cần trust client issuer riêng. Một store có thể chứa nhiều loại entries nhưng vai trò trong handshake không thay đổi.

### Bài B — Vai trò đảo chiều khi Java làm server

**Đề:** Java chạy HTTPS server có TLS cert và yêu cầu client cert. Key store/trust store dùng để làm gì?

**Đáp án:** Key store xuất trình server certificate/private key; trust store xác minh client certificates theo policy mTLS. Không lấy mô hình Java client áp ngược.

### Bài C — Curl 200, Java PKIX fail

**Đề:** Hai tools từ cùng Pod gọi HTTPS cùng FQDN, curl 200, Java báo `SunCertPathBuilderException`. Có đủ để nói JDK bug?

**Đáp án:** Chưa. Xác minh cùng remote IP, SNI, proxy, certificate chain, Java actual truststore/SSLContext và curl CA backend; PKIX lỗi có thể do CA/intermediate/constraints khác.

### Bài D — OpenSSL CONNECTED có đủ?

**Đề:** `openssl s_client -connect 203.0.113.20:443 -showcerts` hiện CONNECTED. Certificate hợp lệ cho `api.partner.example.test` chưa?

**Đáp án:** Chưa. Cần `-servername api.partner.example.test`, `-verify_hostname api.partner.example.test`, `-verify_return_error`, CA trust nguồn và leaf SAN/chain đúng.

### Bài E — Default JDK trust khác OS trust

**Đề:** CA đã cài vào OS trust store của container, Java vẫn PKIX FAIL. Có mâu thuẫn?

**Đáp án:** Không. Default JSSE `cacerts`/custom truststore có thể độc lập OS store. Kiểm tra runtime `java.home`, provider, container build và SSLContext.

### Bài F — JVM trustStore flag không hiệu lực

**Đề:** JVM có `-Djavax.net.ssl.trustStore=/opt/jre/cacerts` nhưng Apache HttpClient dùng custom `SSLContext` từ `/run/secrets/api.p12`. Sửa JVM cacerts có bảo đảm hết lỗi?

**Đáp án:** Không. Phải xác định TrustManager thực được HTTP client dùng; custom SSLContext có thể bỏ qua default property.

### Bài G — SNI có giống HTTP Host?

**Đề:** Java kết nối IP literal, server trả default certificate. Operator thêm HTTP `Host: api.partner.example.test`. Có làm server chọn certificate khác trong TLS handshake không?

**Đáp án:** Không. HTTP Host gửi sau TLS; cần URL hostname/SNI đúng và SAN phù hợp, không tắt hostname verification.

### Bài H — Ghim IP mà vẫn kiểm hostname

**Đề:** Phải gọi đúng `203.0.113.21` nhưng URL/SNI/cert identity phải là `api.partner.example.test`. Curl dùng gì?

**Đáp án:** `curl --resolve 'api.partner.example.test:443:203.0.113.21' https://api.partner.example.test/health` với TLS verification mặc định và proxy mode được ghi rõ. Nó bypass DNS cho lần test nên không chứng minh DNS hoạt động.

### Bài I — IP SAN và DNS SAN

**Đề:** Certificate chỉ có SAN `DNS:api.partner.example.test`. Java URL `https://203.0.113.20` có hostname verification PASS không?

**Đáp án:** Không mặc định; URL IP yêu cầu SAN kiểu `IP Address:203.0.113.20` nếu xác thực IP. Dùng canonical FQDN/SNI khi endpoint thiết kế theo DNS.

### Bài J — Server thiếu intermediate

**Đề:** Root CA tồn tại trong Java truststore nhưng server chỉ gửi leaf issued by intermediate. PKIX vẫn FAIL. Vì sao?

**Đáp án:** Java có thể không dựng được path khi thiếu intermediate; AIA/caching không được bảo đảm. Phối hợp server owner gửi intermediate chain đúng, so root fingerprints và PKIX logs.

### Bài K — Thuộc tính entry type

**Đề:** `keytool -list -v` cho alias `billing-client` là `trustedCertEntry` trong keyStore mTLS. Đủ làm client auth?

**Đáp án:** Không. Cần `PrivateKeyEntry` hoặc private key managed qua provider/HSM với cert chain, được KeyManager lựa chọn và server tin.

### Bài L — Nhiều aliases

**Đề:** File PKCS12 có hai `PrivateKeyEntry` nhưng client vẫn gửi cert hết hạn. Cần đọc gì?

**Đáp án:** Effective alias selection/framework configuration, KeyManager debug, CertificateRequest acceptable CAs/signature algorithms, entry validity/clientAuth EKU và provider/key access.

### Bài M — Hostname mismatch vs PKIX

**Đề:** Java báo `No subject alternative DNS name matching api.partner.example.test`. Có nên import thêm root?

**Đáp án:** Không nếu lỗi là SAN mismatch sau chain validation. So URL host, SNI, leaf SAN và server virtual host; sửa certificate/hostname đúng identity.

### Bài N — Trust anchor fingerprint

**Đề:** CA trong truststore và CA do partner công bố đều tên `Example Root`. Đã chứng minh cùng CA?

**Đáp án:** Chưa. So public key/SHA-256 fingerprint, chain/cross-signing và nguồn PKI đáng tin; subject name trùng không đủ.

### Bài O — mTLS thành công nhưng HTTP 403

**Đề:** TLS handshake client/server xác thực xong, partner trả HTTP 403. Java truststore sai?

**Đáp án:** Không tự động. Ưu tiên application authorization, certificate identity role mapping, WAF/IP allowlist và request credentials; TLS success khác HTTP permission.

### Bài P — Schannel vs Java

**Đề:** Curl dùng Windows Schannel và enterprise root đã tin; OpenJDK dùng `cacerts` riêng và PKIX FAIL. Có nên coi curl 200 là bằng chứng Java sai?

**Đáp án:** Không. Hai nguồn trust khác nhau; cần xác minh JDK provider/Windows-ROOT integration có hay không và root fingerprint qua chính sách tổ chức.

### Bài Q — Raw SSL socket có kiểm host không?

**Đề:** Java `SSLSocket.startHandshake()` thành công nhưng JDK HTTPS client hostname verification FAIL. Có thể xảy ra không?

**Đáp án:** Có. Raw SSLSocket không mặc định giống HTTPS verifier; cần `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` cùng SNI/peer hostname đúng khi muốn tương đương.

### Bài R — Java HttpClient version

**Đề:** Mã `try (HttpClient client = ...)` từ JDK mới có chắc compile trên Java 11 không?

**Đáp án:** Không. Java 11 `HttpClient` không hỗ trợ cùng AutoCloseable lifecycle API ở mọi bản; ví dụ Java 11+ nên tạo `HttpClient client = ...` và quản lý lifecycle theo version.

### Bài S — gRPC và ALPN

**Đề:** Curl HTTP/1.1 health PASS, Java gRPC nhận `UNAVAILABLE`. Vì sao cần xem ALPN?

**Đáp án:** gRPC HTTP/2/TLS cần `h2` cùng authority/route; một HTTP/1.1 endpoint health khác không chứng minh HTTP/2 và mTLS/gRPC method hoạt động.

### Bài T — Clock skew

**Đề:** Certificate NotBefore là 10:00 UTC, JVM host thấy 09:58 UTC, Java báo `CertificateNotYetValidException`. Sửa gì?

**Đáp án:** Kiểm chứng clock sync/timezone và certificate rollout. Khôi phục thời gian theo owner hoặc kế hoạch rotation, không disable validity check.

### Bài U — TLS algorithm constraints

**Đề:** Java báo `Algorithm constraints check failed` trong khi một OpenSSL bản khác verify ok. Có nên xóa `jdk.certpath.disabledAlgorithms`?

**Đáp án:** Không. So JDK/server algorithms/key sizes và certificate chain; cấp lại cert/upgrade runtimes phù hợp bảo mật.

### Bài V — Secret mới nhưng SSLContext cũ

**Đề:** Kubernetes Secret đã rotate, Java vẫn xuất trình client cert cũ. Có chắc secret mount không cập nhật?

**Đáp án:** Không. JVM/framework có thể load key material một lần khi tạo SSLContext. So file fingerprint, JVM start, KeyManager selected alias và reload policy; canary rollout theo owner nếu cần.

### Bài W — TLS handshake timeout qua VPN

**Đề:** TCP connect PASS, TLS Certificate flight lớn bị retransmit sau khi chuyển qua IPsec backup. Thiếu root CA là nguyên nhân chắc chắn?

**Đáp án:** Không. Nghi MTU/PMTUD/MSS hoặc network packet loss nếu có size threshold/capture evidence; PKIX thường cho validation exception khi đã nhận đủ chain. Đọc packet/certpath data riêng.

### Bài X — Thay nhiều biến và bỏ xác thực

**Đề:** Người trực muốn đồng thời import nhiều CA lạ, tắt hostname verify, ép TLS 1.0 và dùng curl `-k` để “chứng minh lỗi”. Có hợp lý không?

**Đáp án:** Không. Các bước này bỏ bảo mật và phá đối chứng. Giữ các biến khác cố định, xác minh certificate/CA fingerprint qua PKI, sửa một nguyên nhân với owner, canary và rollback.

## Checklist cuối buổi

1. Đã xác định **đúng JVM process, Java vendor/version, java.home, container/host và HTTP client library** chưa?
2. Có phân biệt DNS/TCP connect error, TLS trust/hostname/mTLS error và HTTP/gRPC response không?
3. Đã ghi **FQDN/URL hostname, remote IP thực, TCP port, IP family, proxy/mesh và thời điểm**?
4. Có đối chiếu **SNI trong ClientHello** với **tên Java hostname verifier sử dụng**?
5. Có hiểu **HTTP Host/:authority gửi sau TLS**, không thể sửa SNI đã gửi?
6. Đã ghi **server leaf/intermediate chain SHA-256 fingerprints**, SAN, issuer và validity?
7. Có xác minh server đã gửi đủ **intermediate CA** để Java xây dựng chain?
8. Có đối chiếu **trust anchors của đúng Java SSLContext**, không chỉ `cacerts` từ laptop?
9. Có kiểm tra `jssecacerts`/`cacerts`, JVM properties và custom TrustManager/SSL bundles?
10. Có phân biệt **trust store tin server** với **key store chứa private key/client certificate**?
11. Nếu mTLS, đã kiểm tra `PrivateKeyEntry`, alias, clientAuth EKU, CertificateRequest và server trusted issuer?
12. Có phân biệt lỗi Java PKIX với server-side `bad_certificate`/`certificate_required` và HTTP 403?
13. Đã dùng OpenSSL với **SNI + hostname verification + verify_return_error** khi muốn so Java?
14. Đã dùng Curl URL FQDN/`--resolve` thay vì IP literal + HTTP Host để so đúng TLS identity?
15. Có biết curl TLS backend/CA bundle, Windows Schannel vs JSSE và corporate proxy interception không?
16. Có ghi per-endpoint certificate differences khi DNS có nhiều A/AAAA/CDN/LB IPs?
17. Có kiểm tra TLS version, cipher suites, algorithm constraints và ALPN `h2` cho gRPC?
18. Có xem clock skew, validity, revocation policy và certificate rotation timeline khi có dấu hiệu?
19. Có biết ứng dụng có **tự reload trust/key stores** hay giữ SSLContext cũ sau Secret rotation?
20. Nếu dùng JSSE debug, đã bật trong phạm vi có quyền, giới hạn logs và redact metadata chưa?
21. Có tránh in private keys, keystore passwords, full JVM args/properties, auth headers hoặc raw PCAP công khai?
22. Có tránh `curl -k`, trust-all, disable hostname verification, hạ TLS và tắt mTLS làm workaround?
23. Có giữ cố định **remote IP/SNI/proxy/CA/client cert** khi so Java với curl/OpenSSL?
24. Có phân biệt **certificate chain validation PASS** với **hostname identity PASS** và **HTTP authorization PASS**?
25. Biên bản có **observed/hypothesis/not proven**, nguồn evidence, owner, next test, canary và rollback?

## Ghi nhớ

**Curl hoặc OpenSSL kết nối được không đồng nghĩa ứng dụng Java sẽ tin cùng một server.** Trust store trả lời “Java tin CA/chain nào”; key store trả lời “Java xuất trình certificate+private key nào khi mTLS”; SNI ảnh hưởng virtual host/chứng thư mà server chọn; hostname verification quyết định chứng thư có thuộc về URL hostname hay không; HTTP Host/:authority và application authorization nằm ở tầng sau TLS. Để chẩn đoán đúng, hãy so **cùng source/network context, đúng IP và FQDN/SNI, chain SHA-256 fingerprints, Java runtime/SSLContext, CA trust, client alias, TLS version/ALPN và thời điểm**, sau đó đọc nested exception/JSSE debug và server/proxy logs. Chỉ sửa certificate/CA/SNI/mTLS ở đúng owner bằng change có canary và rollback; không vô hiệu hóa xác thực để biến một phép thử thành công giả.
