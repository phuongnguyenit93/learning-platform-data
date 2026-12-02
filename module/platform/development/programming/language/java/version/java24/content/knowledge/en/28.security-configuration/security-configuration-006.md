# Kiểm tra cấu hình TLS và chứng thư khi chuyển runtime Java 24–27

> **Chương:** Cấu hình bảo mật JDK 24  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng Java 24 vẫn có giá trị khi phát triển trên JDK mới, phân biệt tính năng chuẩn với chính sách phụ thuộc bản JDK và chọn cách ứng dụng, kiểm thử, nâng cấp.  
> **Thời điểm đối chiếu:** 29/11/2026. Bài sử dụng tài liệu Oracle JSSE/Security JDK 24 và JDK 27 cùng các release notes chính thức. **Không khuyến nghị bật lại giao thức hoặc thuật toán đã bị vô hiệu hóa**, không chỉ dẫn tắt xác minh hostname/chứng thư để ứng dụng “chạy được”. Những giá trị mặc định thay đổi theo **JDK vendor, update release, provider và cấu hình triển khai**: phải kiểm tra trên JVM thực sự đang chạy.

## 1. Vấn đề: cập nhật JDK thành công nhưng TLS handshake thất bại

Ứng dụng Java giao tiếp với API HTTPS, message broker, LDAP/LDAPS, database qua TLS, internal microservices hoặc hệ thống thanh toán. Sau khi thay JDK 21/23 bằng JDK 24/25/27 hoặc chuyển sang một image runtime khác, Java source vẫn biên dịch nhưng bắt đầu xuất hiện:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed: unable to find valid certification path

javax.net.ssl.SSLHandshakeException:
    No subject alternative DNS name matching api.example.invalid found

javax.net.ssl.SSLHandshakeException:
    Received fatal alert: handshake_failure
```

Đây là **thông báo minh họa**, không phải log của một máy chủ thật. Những lỗi này có thể xuất phát từ **truststore khác**, root CA thay đổi, chuỗi intermediate bị thiếu, certificate hết hạn, **SAN không đúng hostname**, chứng thư client mTLS sai, giao thức/cipher/key exchange không có giao nhau hoặc **cryptographic algorithm bị cấm** bởi cấu hình bảo mật mới.

Điểm cốt lõi: **TLS hoạt động ở cả hai đầu kết nối**. Một runtime mới có thể thay đổi chính sách mặc định mà code Java không đổi; đồng thời proxy, load balancer, CA, Kubernetes secret hoặc certificate phía server có thể thay đổi độc lập. Cần **tách chứng cứ** trước khi kết luận “lỗi Java 24”.

### 1.1. Mục tiêu kiểm tra trước/sau chuyển runtime

1. Xác định chính xác **JDK vendor, build/patch, provider JSSE, OS/architecture và image digest** thực sự chạy.
2. Kiểm tra **protocols/cipher suites/named groups** được JVM hỗ trợ, được bật, và **bị chặn bởi chính sách**.
3. Xác định **truststore của client**, keystore danh tính của server và của client mTLS, và CA chain nào được tin.
4. Kiểm tra **X.509 chain**, DNS/IP **Subject Alternative Name (SAN)**, validity, KeyUsage, ExtendedKeyUsage, thuật toán/key sizes và revocation policy.
5. Kiểm thử **bắt tay TLS thật** tới endpoint đại diện bằng **chính JVM/config đích**, không chỉ đọc metadata hoặc dùng OpenSSL của OS.
6. Bật JSSE/CertPath diagnostics **trên staging có thời hạn**, xác định nguyên nhân, không đưa secret/handshake dump vào CI logs công khai.
7. Thực hiện **sửa đúng nguyên nhân**, canary theo SLA và giữ rollback đúng keystore/truststore và cấu hình TLS.

### 1.2. Mô hình luồng xác minh

```mermaid
flowchart LR
    A["Java client / JSSE"] --> B["ClientHello: versions, suites, groups, SNI"]
    B --> C["Server / LB / proxy"]
    C --> D["ServerHello + certificate chain"]
    D --> E["TrustManager + PKIX CertPath"]
    E --> F["Hostname / SAN và chính sách"]
    F --> G{"TLS handshake hợp lệ?"}
    G -->|"Có"| H["Kết nối mã hóa + ứng dụng"]
    G -->|"Không"| I["SSLHandshakeException / cảnh báo"]
```

Sơ đồ này giản lược TLS 1.3: quy tắc thứ tự certificate/key exchange và xử lý mTLS thực tế phức tạp hơn. **Trust chain hợp lệ, hostname khớp và ciphers được chấp nhận là những kiểm tra độc lập cần cùng đạt**, không phải “cài chứng thư vào Java là đủ”.

## 2. Phân biệt keystore, truststore và chứng thư X.509

| Khái niệm | Mục đích | Ví dụ trong một kết nối |
|---|---|---|
| **Keystore chứa `PrivateKeyEntry`** | Lưu **private key cùng certificate chain** để một endpoint chứng minh danh tính khi bắt tay TLS. | Server dùng keystore của nó; **client mTLS** cũng có keystore định danh riêng. |
| **Truststore chứa `trustedCertEntry`** | Danh sách trust anchors hoặc material để kiểm tra **chứng thư của peer** theo chính sách trust. | Client tin root/intermediate CA của server; server mTLS tin CA cấp cert cho client. |
| **Leaf/end-entity certificate** | Chứng thư cụ thể cho `api.example.com` hoặc một định danh client. | Có SAN, validity, EKU và public key. |
| **Intermediate CA certificate** | Dẫn chuỗi từ leaf tới root được tin cậy. | Server nên cung cấp đầy đủ intermediate phù hợp. |
| **Root CA / trust anchor** | Điểm bắt đầu tin cậy do đội vận hành/PKI quyết định. | Root cần có trong truststore hoặc trust provider theo chính sách. |
| **TLS server authentication** | Client xác thực server và hostname, mặc định cần cho HTTPS đúng chuẩn. | Thiếu root, SAN không khớp hoặc cert hết hạn → từ chối. |
| **mTLS / client authentication** | Server **cũng yêu cầu client** chứng minh danh tính bằng certificate/private key. | Client có identity keystore; server có truststore để kiểm tra client cert. |

**Không nhập nhằng:** thêm **private key vào truststore** không phải cách sửa lỗi PKIX. Truststore dành cho điểm tin cậy; keystore danh tính chứa key bí mật. Trên một số store có thể chứa cả hai kiểu entry, nhưng vai trò **KeyManager** và **TrustManager** vẫn khác nhau.

### 2.1. TLS server-only so với mTLS

```mermaid
flowchart TD
    A["HTTPS thông thường"] --> B["Server gửi certificate + chain"]
    B --> C["Client xác minh PKIX + hostname"]
    D["mTLS"] --> E["Server cũng xác minh client certificate"]
    E --> F["Server truststore + Client KeyManager"]
    C --> G["Kênh TLS khi các điều kiện đạt"]
    F --> G
```

Với ứng dụng Java làm **client**:

- `javax.net.ssl.trustStore` ảnh hưởng **nguồn chứng thư tin cậy** của default JSSE TrustManager.
- `javax.net.ssl.keyStore` ảnh hưởng **danh tính Java client** có thể trình bày cho server khi cần mTLS.

Với ứng dụng Java làm **server**:

- Identity keystore của server chứa private key và certificate chain cho domain mà client kết nối.
- Khi bật client-auth, TrustManager/truststore phía server phải xác minh được certificate của client.

Đừng sửa mTLS bằng cách xóa kiểm tra client certificate hoặc sử dụng một `TrustManager` luôn chấp nhận mọi peer. Đó là **hạ cấp mô hình xác thực**, không phải migration.

## 3. Phần nào của JDK 24–27 thực sự thay đổi?

| Mốc | Khả năng / chính sách còn quan trọng | Ý nghĩa khi nâng runtime |
|---|---|---|
| **JDK 11 trở lên** | **TLS 1.3** được triển khai; TLS 1.2 vẫn được hỗ trợ. | Không coi TLS 1.3 là tính năng mới riêng JDK 24. |
| **Các JDK hiện đại trước JDK 24** | SSLv3, TLS 1.0/1.1 và nhiều cipher yếu đã bị vô hiệu hóa **theo mặc định**. | Không dùng hướng dẫn bật lại `TLSv1`/`TLSv1.1` để chữa handshake. |
| **JDK 24** | **Bổ sung `include` trong security properties files** để quản lý policy có cấu trúc. | Có thể tách profile bảo mật theo môi trường, nhưng phải kiểm tra thứ tự ghi đè và quyền file. |
| **JDK 24** | **Pattern matching trong `jdk.tls.disabledAlgorithms`**; các `TLS_RSA_*` cipher suites bị **vô hiệu hóa mặc định**. | Tránh static RSA key exchange không có forward secrecy; sửa endpoint/peer sử dụng ECDHE/TLS 1.3. |
| **JDK 24** | Có cấu hình số TLS 1.3 new session tickets qua `jdk.tls.server.newSessionTicketCount`. | Không đồng nghĩa thay đổi certificate validation; chỉ tuning session resumption khi có lý do. |
| **JDK 25–26** | Tiếp tục sử dụng JSSE, PKIX, truststore/keystore và security properties; patch releases có thể cập nhật CA/ciphers. | Audit **bản vá cụ thể**, không gộp tất cả JVM cùng tên major vào một chính sách. |
| **JDK 27** | [JEP 527](https://openjdk.org/jeps/527): **TLS 1.3 post-quantum hybrid key exchange** trong SunJSSE. | `X25519MLKEM768` được ưu tiên mặc định **nếu peer cùng hỗ trợ**; không tự đổi cert server sang ML-DSA. |
| **JDK 27** | SunJSSE TLS 1.3 dùng key algorithm `Generic` khi tạo DH shared secret, thay vì `TlsPremasterSecret`. | JCE provider tùy biến phải hỗ trợ; nếu không có thể gặp `Could not generate secret`. |

Tài liệu nguồn quan trọng: [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html), [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html), [Oracle JSSE JDK 27](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html).

**Giới hạn cần nêu:** Bản JSSE do vendor cung cấp hoặc provider khác SunJSSE có thể có chính sách/khả năng khác. Tính năng post-quantum của JDK 27 không bảo đảm mọi client/server bắt tay bằng hybrid nếu peer không hỗ trợ, hoặc app đã ghim các `namedGroups` cũ.

## 4. Hai lớp cấu hình phải kiểm tra: system properties và security properties

Nhiều lỗi di trú xuất phát từ việc nhìn một dòng `-D...` rồi kết luận toàn bộ JVM policy đã đổi.

| Nhóm | Ví dụ | Cách đọc | Vai trò |
|---|---|---|---|
| **System properties** | `javax.net.ssl.trustStore`, `javax.net.ssl.keyStore`, `jdk.tls.client.protocols`, `https.protocols`, `javax.net.debug` | `System.getProperty(...)`, launcher/environment. | Đường dẫn store, cấu hình liên quan kết nối hoặc chẩn đoán. |
| **Security properties** | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.tls.legacyAlgorithms`, `security.provider.n` | `Security.getProperty(...)`; file `java.home/conf/security/java.security`. | Hạn chế thuật toán/cert path và thứ tự providers. |
| **Mã ứng dụng/library** | `SSLParameters.setProtocols`, `setCipherSuites`, custom `SSLContext`/`TrustManager` | Code/config framework. | Có thể **ghi đè hành vi mặc định**; không phải thư viện nào cũng dùng `SSLContext.getDefault()`. |
| **Infrastructure** | Load balancer TLS, ingress, proxy, mTLS gateway, CA/PKI. | Endpoint config, remote handshake và certificates. | Peer quyết định tập protocol/cipher và chứng thư gửi đi. |

**Quan trọng:** `-Djdk.tls.disabledAlgorithms=...` **không phải cách chung được bảo đảm để thay security property**. Hãy hiểu cơ chế `java.security`/`Security.getProperty` của JDK cụ thể. Nếu viết một file bổ sung, phải bảo vệ permission và **không vô tình xóa hết danh sách restriction mặc định**.

### 4.1. Đọc cấu hình của đúng JDK

```bash
java -version
java -XshowSettings:security -version

# Xem security properties và nguồn cấu hình (staging; có thể rất nhiều log).
# -XshowSettings:security khởi tạo phần security settings cần quan sát:
java -Djava.security.debug=properties -XshowSettings:security -version
```

Đường dẫn chính cho JDK 24–27:

```text
<java.home>/conf/security/java.security
<java.home>/lib/security/jssecacerts     (nếu có)
<java.home>/lib/security/cacerts
```

Đây là dạng **đường dẫn minh họa**. JDK container, build custom `jlink` hoặc vendor có thể đóng gói khác; lấy `java.home` của **runtime process thực**, không dùng đường dẫn JDK trong IDE/laptop để kết luận production.

### 4.2. Tệp security policy bổ sung và `include` (JDK 24+)

Từ JDK 24, Oracle hỗ trợ chỉ thị `include` trong security properties file. Ví dụ **nội dung trong file cấu hình do quản trị viên kiểm soát**:

```properties
# Ví dụ nội dung /etc/java-policy/security-extra.properties
# Chỉ dẫn chung về profile: không sao chép danh sách cipher yếu.
# Các hạn chế mặc định vẫn phải được giữ và kiểm tra ở runtime.
include /etc/java-policy/security-team.properties
```

Tùy cách triển khai, có thể truyền một file bổ sung:

```bash
# Một dấu = trong -Djava.security.properties: bổ sung/ghi đè chọn lọc.
java -Djava.security.properties=/etc/java-policy/security-extra.properties \
     -XshowSettings:security -version
```

**Phân biệt:** `-Djava.security.properties=/path/file` là **bổ sung** vào master file (các property trùng được ghi đè), trong khi `-Djava.security.properties==/path/file` là **thay toàn bộ** master security properties. **Không khuyến nghị dạng hai dấu bằng** khi di trú TLS thông thường: rất dễ làm mất provider declarations và các thuật toán bị vô hiệu hóa theo mặc định.

Quy tắc quản trị:

1. File `include` cần có quyền đọc hợp lệ và **chỉ người tin cậy được ghi**, cả thư mục cha.
2. Thứ tự `include`/property definition quyết định giá trị cuối, cần kiểm tra `Security.getProperty(...)` hoặc `-Djava.security.debug=properties`.
3. **Không sao chép nguyên `java.security` từ JDK 21 vào JDK 27**; điều đó có thể phá các chính sách mới, provider lists và algorithm restrictions.
4. Với custom policy, hãy quản lý version trong CI, có review bảo mật, checksum và thử handshake thật.
5. Đừng sửa `java.security` toàn cục ở production image chỉ để giúp một endpoint legacy; hãy sửa peer để dùng TLS hiện đại.

## 5. SSL/TLS protocols, cipher suites và thuật toán bị vô hiệu hóa

### 5.1. Supported, enabled và disabled là ba trạng thái khác

| Trạng thái | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| **Supported** | Provider có khả năng triển khai protocol hoặc cipher suite. | “Hiển thị trong `getSupportedProtocols()` nên JVM đang dùng nó”. |
| **Enabled** | Được cấu hình là ứng viên khi tạo socket/engine. | “Enabled nghĩa handshake sẽ dùng nó dù peer không hỗ trợ”. |
| **Disabled bởi security policy** | Bị chặn bởi `jdk.tls.disabledAlgorithms` hoặc constraints tương đương; **không thể thương lượng thành công**, dù code cố enable. | “`setEnabledCipherSuites` luôn vượt qua chính sách cấm”. |
| **Negotiated** | Protocol + cipher mà hai peer thực tế đã đồng ý sau handshake. | “Bảng hỗ trợ của client đủ chứng minh server tương thích”. |

Các bản Oracle JDK 24 và JDK 27 theo tài liệu JSSE bật **TLS 1.2 và 1.3** trong tập giao thức hiện đại; các version yếu như **SSLv3, TLS 1.0 và 1.1 đã bị vô hiệu hóa theo mặc định**, cùng nhiều ciphers không còn an toàn.

Đặc biệt, từ JDK 24, mục `TLS_RSA_*` trong `jdk.tls.disabledAlgorithms` chặn **static RSA key-exchange suites** không có forward secrecy. Cú pháp wildcard này được JDK 24 hỗ trợ trong property. **Không nhầm `TLS_RSA_*` với mọi chứng thư RSA**: TLS 1.2 dùng **ECDHE_RSA** và TLS 1.3 với server certificate RSA phù hợp vẫn có thể được chấp nhận nếu toàn bộ thuật toán/chính sách khác hợp lệ.

### 5.2. `jdk.tls.disabledAlgorithms` khác `jdk.certpath.disabledAlgorithms`

| Property | Kiểm soát cái gì? | Ví dụ tác động |
|---|---|---|
| **`jdk.tls.disabledAlgorithms`** | Protocol versions, TLS cipher suites, key exchange, handshake signatures và các lựa chọn thuật toán TLS. | Peer chỉ có `TLS_RSA_*` hoặc TLS 1.0 có thể handshake fail trên JDK 24+. |
| **`jdk.certpath.disabledAlgorithms`** | Thuật toán/key sizes sử dụng trong kiểm tra đường chứng thực (CertPath). | Một certificate chain chứa chữ ký/khóa không được phép có thể bị PKIX từ chối. |
| **`jdk.tls.legacyAlgorithms`** | Đánh dấu thuật toán yếu được cân nhắc sau cùng khi còn được phép. | “Legacy” **không** có nghĩa an toàn; nếu cùng nằm trong `disabledAlgorithms` thì vẫn bị chặn. |
| **`jdk.crypto.disabledAlgorithms`** (JDK mới) | Có thể chặn thêm những cryptographic services ở cấp JCA/JCE. | Một provider/API mã hóa khác cũng có hạn chế theo cấu hình. |

Trong JDK 27, Oracle mô tả thêm các handshake signature dùng SHA-1 bị hạn chế theo `jdk.tls.disabledAlgorithms`; phần `jdk.certpath.disabledAlgorithms` có những điều kiện **cụ thể** như `SHA1 jdkCA & usage TLSServer`. **Không giản lược** thành “mọi chứng thư SHA-1 luôn bị từ chối ở mọi hoàn cảnh” hoặc “chỉ cần đổi chứng thư leaf thành SHA-256 là đủ”: cần xem **chuỗi, trust anchor, mục đích sử dụng và security property thực tế**.

### 5.3. Tại sao không re-enable TLSv1.0/TLSv1.1 để qua test?

Giao thức/cipher suite bị cấm là một **security boundary**. Bật lại chỉ để kết nối với endpoint cũ:

- làm hạ cấp mức bảo mật của client hoặc server, có thể ngoài phạm vi một endpoint;
- che đi lỗi phía peer cần upgrade hoặc tách ra gateway;
- khiến cấu hình dễ bị lỗi lại sau bản update/vòng kiểm toán.

**Cách bền vững:** sửa peer/server/LB để hỗ trợ TLS 1.2 hoặc 1.3, ciphers có forward secrecy và thuật toán chứng thư đáp ứng policy. Nếu cần nối với hệ thống không nâng được, dùng **gateway có biện pháp cô lập được security team phê duyệt**, hạn chế thời gian sử dụng và ghi rõ rủi ro, không biến ngoại lệ thành default fleet-wide.

## 6. Truststore trên JDK đích: thứ tự tìm và một lỗi rất nguy hiểm

Với **SunJSSE default TrustManager** trong Oracle/OpenJDK, khi không được cấu hình thủ công, quy trình thường là:

1. Nếu có `javax.net.ssl.trustStore`, JSSE dùng **đường dẫn do property này chỉ định**.
2. Nếu không có property đó, ưu tiên `java.home/lib/security/jssecacerts` **nếu file tồn tại**.
3. Nếu không có `jssecacerts`, dùng `java.home/lib/security/cacerts`.
4. Nếu không có truststore, default TrustManager không có những CA anchors thông thường (đối với kết nối xác thực cần CA).

**Lỗi dễ bỏ sót:** Nếu **đã đặt `javax.net.ssl.trustStore` nhưng file không tồn tại**, SunJSSE **không âm thầm quay về `cacerts`**; nó có thể khởi tạo **empty keystore/truststore**, khiến hàng loạt kết nối TLS không tìm được trust anchor.

### 6.1. Cách xác minh file và danh sách CA

Linux/macOS:

```bash
java -XshowSettings:properties -version

# Dùng keytool thuộc CHÍNH JDK mục tiêu; có thể hỏi mật khẩu nếu cần.
keytool -list -cacerts

# Đọc certificate riêng từ PEM/DER file:
keytool -printcert -file corp-root.pem -v

# Đọc truststore riêng, có thể yêu cầu store password:
keytool -list -v -keystore /etc/acme/truststore.p12 -storetype PKCS12
```

PowerShell:

```powershell
java -XshowSettings:properties -version
keytool -list -cacerts
keytool -list -v -keystore C:\app\security\truststore.p12 -storetype PKCS12
```

**Chú ý:** `keytool -list -cacerts` liệt kê trust anchors của **JDK mà lệnh keytool đang dùng**. Hãy dùng executable đúng `java.home/bin/keytool` để tránh chênh lệch giữa IDE/tooling và container runtime. Một số distro có thể liên kết CA store Java với OS packages; kiểm tra image thực, đừng đoán các roots giống hệt.

### 6.2. Thêm CA nội bộ đúng cách

Nếu endpoint dùng private/internal CA, hãy **xác minh fingerprint SHA-256 qua một kênh đáng tin độc lập** trước khi import:

```bash
# Hiển thị fingerprint trước khi import; xác minh với PKI administrator.
keytool -printcert -file /secure/pki/corp-root.pem -v

# Ví dụ nhập vào CUSTOM truststore do vận hành quản lý.
# keytool sẽ yêu cầu password/confirmation phù hợp; không đặt password trong CLI.
keytool -importcert \
  -alias corp-root-2026 \
  -file /secure/pki/corp-root.pem \
  -keystore /secure/app/truststore.p12 \
  -storetype PKCS12
```

**Không nhập một leaf certificate bất kỳ lấy qua mạng rồi nhấn “trust” vô điều kiện**. Nếu hệ thống dùng private PKI, nên import **root CA đã xác thực** hoặc trust anchors được chính sách phê duyệt, và yêu cầu server cung cấp chain intermediate đúng. Root/issuer được tin có thể thay đổi theo thời gian; cần quy trình rotation, revocation và inventory.

Một **custom truststore mới chỉ có corporate root** không tự động bao gồm public CA roots trong `cacerts`. Nếu ứng dụng còn kết nối các API public, hãy thiết kế chính sách trust hợp lý (hoặc truststore có **tập roots đã phê duyệt**), thay vì ngạc nhiên khi các kết nối public TLS khác thất bại.

### 6.3. Ví dụ runtime override truststore

```bash
# Kiểm tra file trước khi khởi chạy — KHÔNG để JSSE nhận path trống/sai:
test -r /secure/app/truststore.p12

# Ví dụ thông báo vị trí/type; với store có mật khẩu, cần cơ chế cấp
# credentials an toàn theo deployment, không hard-code trong command line.
java \
  -Djavax.net.ssl.trustStore=/secure/app/truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar service.jar
```

**Giới hạn ví dụ:** Với truststore có password/PKCS #12 và các trust material được bảo vệ, JVM/client có thể cần password để kiểm tra integrity/đọc store. **Không** sao chép mẫu trên vào production mà bỏ qua password policy; cung cấp secret qua cơ chế bảo vệ được hệ thống phê duyệt, hoặc tạo `SSLContext`/`TrustManagerFactory` từ store được nạp an toàn trong code/framework.

**Không đưa password vào mẫu lệnh** như `-Djavax.net.ssl.trustStorePassword=plain-text-secret` trên môi trường dùng chung: process list, crash/JFR dumps và nhật ký deploy có thể lộ giá trị. Đừng in nguyên `VM.command_line` ra ticket public.

## 7. Kiểm tra X.509 chain, SAN, validity và KeyUsage/EKU

Khi TLS server gửi leaf certificate và intermediates, client phải xác minh:

| Kiểm tra | Câu hỏi | Triệu chứng thất bại |
|---|---|---|
| **Chain/issuer/trust anchor** | Có đường chứng thực hợp lệ từ leaf tới root được tin không? | `PKIX path building failed`, unable to find valid certification path. |
| **NotBefore/NotAfter** | Cert đã có hiệu lực và chưa hết hạn ở thời điểm hệ thống? | `CertificateExpiredException`/`CertificateNotYetValidException`. |
| **SAN DNS/IP** | Hostname/IP người dùng kết nối có khớp danh sách được chứng thực? | `No subject alternative DNS name matching ...`. |
| **EKU** | Leaf có được phép xác thực **TLS server** hoặc **TLS client** theo vai trò? | ExtendedKeyUsage không phù hợp / cert không được chấp nhận. |
| **KeyUsage** | Các mục đích ký số/key agreement của cert có đáp ứng mode? | PKIX/KeyManager có thể bỏ cert hoặc handshake fail. |
| **Signature algorithm, key length** | Chain có thuật toán/key size bị policy cấm? | `Algorithm constraints check failed` hoặc validation failure. |
| **CA BasicConstraints** | Chứng thư intermediates/root có đúng vai trò CA/path length? | Validation fail do chain sai. |
| **Revocation/OCSP/CRL** | Chính sách revocation được cấu hình và có dữ liệu truy cập không? | Cert bị thu hồi hoặc validation bị lỗi theo policy/timeouts. |

**SAN chứ không chỉ CN:** với HTTPS hiện đại, chuẩn hóa/cấp mới chứng thư với DNS/IP SAN đúng tên endpoint. Không dùng một certificate được cấp cho `backend-internal` rồi kết nối bằng `api.public.example` và tắt hostname verification. Nếu ứng dụng qua proxy/ingress, hostname dùng để verify phải là danh tính đã thống nhất, không nhất thiết là internal Pod IP.

### 7.1. Trình tự sửa lỗi “thiếu CA” có trách nhiệm

1. Kiểm tra endpoint thực, SNI/proxy, certificate chain thực được server gửi.
2. Dùng `keytool -printcert -sslserver host:port -v` để **quan sát** certificate, không coi đây là phép xác minh Java PKIX đầy đủ.
3. Đối chiếu issuer, intermediates, expiry, SAN, EKU và trust anchor của **đúng runtime JDK**.
4. Nếu thiếu **intermediate**, ưu tiên sửa cấu hình server/LB để gửi đầy đủ chain, thay vì import leaf vào mọi client.
5. Nếu thiếu private CA root, nhận CA certificate từ PKI admin, xác minh fingerprint độc lập, thêm vào **truststore được quản lý**.
6. Chạy lại handshake bằng **Java client thật**, với hostname verification mặc định và đúng JDK đích.

Ví dụ chẩn đoán certificate của peer:

```bash
# Dùng keytool JDK đích, xem certificate phía server; KHÔNG thay thế trust validation.
keytool -printcert -sslserver api.example.com:443 -v

# Nếu có openssl và được phép dùng: quan sát chain + SNI.
# OpenSSL thường sử dụng CA store riêng; một kết quả OK ở đây KHÔNG chứng minh JSSE OK.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -showcerts
```

**Không dựa vào tên `api.example.com` làm endpoint thật**: thay bằng hostname được phê duyệt của môi trường triển khai. Khi dùng SNI/certificate nhiều domain, cần kiểm tra chính xác certificate mà peer gửi **cho hostname đó**.

## 8. Ví dụ Java 1: kiểm tra cấu hình JSSE/security đang có hiệu lực

File `TlsSecurityAudit.java` dùng **API Java chuẩn**, biên dịch với `--release 24`. Nó không mở kết nối mạng và không truy cập passwords. Kết quả cho biết **protocol/cipher suites mặc định và được hỗ trợ** của provider được chọn, cùng các restrictions thực tế.

```java
import java.security.KeyStore;
import java.security.Security;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class TlsSecurityAudit {
    private static void property(String name) {
        String value = Security.getProperty(name);
        System.out.printf("%s = %s%n",
                name, value == null ? "<unset>" : value);
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getDefault();
        SSLParameters enabled = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();

        System.out.println("JDK: " + Runtime.version());
        System.out.println("VM: "
                + System.getProperty("java.vm.name"));
        System.out.println("JSSE provider: "
                + context.getProvider().getName());
        System.out.println("Default keystore type: "
                + KeyStore.getDefaultType());

        System.out.println("Enabled protocols: "
                + Arrays.toString(enabled.getProtocols()));
        System.out.println("Supported protocols: "
                + Arrays.toString(supported.getProtocols()));
        System.out.println("Enabled cipher suites: "
                + Arrays.toString(enabled.getCipherSuites()));

        property("jdk.tls.disabledAlgorithms");
        property("jdk.certpath.disabledAlgorithms");
        property("jdk.tls.legacyAlgorithms");
        property("jdk.crypto.disabledAlgorithms");
    }
}
```

Chạy:

```bash
java --version
javac --release 24 TlsSecurityAudit.java
java TlsSecurityAudit
```

Đây là một phép **audit cục bộ**, không phải kết quả kết nối với peer. `getSupportedSSLParameters()` có thể liệt kê những lựa chọn bị disable bởi policy; mã Java/framework còn có thể chỉnh `SSLParameters` riêng cho từng socket. Để biết **protocol/cipher được thương lượng thực**, phải tiến hành handshake, như ví dụ tiếp theo.

### 8.1. Cùng source, khác output trên hai JDK

Hãy chạy `TlsSecurityAudit` trên hai runtime đích bằng **đúng đường dẫn `java`**. Lưu:

- JDK vendor/update và provider.
- Enabled protocols/cipher suites.
- Chính xác string của `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`.
- Truststore path được deployment thiết lập (không in mật khẩu).
- Có `-Djava.security.properties`/custom policy hoặc provider khác hay không.

Không sao chép các giá trị này làm bảng “mặc định Java 24” cho mọi distribution: CA roots, provider và disabled algorithms có thể được cập nhật trong bản vá bảo mật.

## 9. Ví dụ Java 2: bắt tay HTTPS thật, giữ nguyên hostname/trust verification

File `HttpsHandshakeProbe.java` sử dụng **Java HttpClient chuẩn** (Java 11+). Không thiết lập custom TrustManager/HostnameVerifier nào để bỏ qua kiểm tra. Sau khi kết nối, chương trình in TLS protocol, cipher suite và certificate của peer.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.time.Duration;
import javax.net.ssl.SSLSession;

public final class HttpsHandshakeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: HttpsHandshakeProbe https://host/path");
        }
        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                    "Only absolute HTTPS URLs are allowed");
        }

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build()) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(15))
                    .GET()
                    .build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            SSLSession tls = response.sslSession().orElseThrow(
                    () -> new IllegalStateException("Missing TLS session"));

            System.out.println("HTTP status = "
                    + response.statusCode());
            System.out.println("TLS protocol = " + tls.getProtocol());
            System.out.println("Cipher suite = " + tls.getCipherSuite());

            Certificate[] chain = tls.getPeerCertificates();
            System.out.println("Peer chain count = " + chain.length);
            for (int i = 0; i < chain.length; i++) {
                X509Certificate cert = (X509Certificate) chain[i];
                System.out.printf("%d: subject=%s%n", i,
                        cert.getSubjectX500Principal());
                System.out.println("   issuer="
                        + cert.getIssuerX500Principal());
                System.out.println("   notAfter=" + cert.getNotAfter());
            }
        }
    }
}
```

Biên dịch/chạy trong môi trường có kết nối và được phép gửi HTTPS request:

```bash
javac --release 24 HttpsHandshakeProbe.java

# Thay bằng URL của staging endpoint thuộc quyền kiểm thử:
java HttpsHandshakeProbe https://api.example.com/health

# Chạy lại bằng JDK đích, và nếu cần chỉ định truststore đã phê duyệt:
java -Djavax.net.ssl.trustStore=/secure/app/truststore.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     HttpsHandshakeProbe https://api.example.com/health
```

**Điểm cần đọc đúng:**

- Nếu lệnh thành công và nhận `SSLSession`, handshake của **kết nối đó** đã đạt các kiểm tra Java HttpClient mặc định; status HTTP 401/404 không tự là lỗi TLS.
- Nếu certificate/hostname không hợp lệ, Java HttpClient phải **báo lỗi** thay vì in “OK”.
- `tls.getProtocol()` và `getCipherSuite()` là **giá trị đã thương lượng**, không phải tập supported suites.
- `getPeerCertificates()` cho chain peer đã gửi/được nhìn thấy theo session; không dùng nó để tự thay thế PKIX validation.
- Chương trình gọi GET `/health`: chọn **endpoint được phê duyệt, không có tác động phụ**, và kiểm soát timeout. Không chấp nhận URL do untrusted users gửi đến để biến thành công cụ SSRF.
- Mặc định Java HttpClient thực hiện HTTPS hostname verification. **Không** cấu hình `jdk.internal.httpclient.disableHostnameVerification` hay trust-all manager để ép kiểm thử PASS.

**Giới hạn:** Chương trình dùng default SSLContext của ứng dụng nhỏ. Một framework như Netty/Apache HttpClient/custom SDK có thể tự tạo SSLContext, chọn provider khác hoặc custom trust manager; trong production phải kiểm tra chính **client library** đang được triển khai, không giả định output demo là cấu hình của mọi ứng dụng.

## 10. Ví dụ Java 3: đọc certificate file mà không tự tạo quyết định tin cậy

File `X509CertificateAudit.java` sử dụng `CertificateFactory` để **đọc metadata** của leaf/intermediate CA từ PEM/DER. Nó **không** tự xây PKIX path hoặc xác minh hostname; mục đích là phát hiện những lỗi hiển nhiên trước khi chạy integration tests.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public final class X509CertificateAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: X509CertificateAudit <certificate.pem>");
        }

        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        try (InputStream input = Files.newInputStream(Path.of(args[0]))) {
            X509Certificate cert =
                    (X509Certificate) factory.generateCertificate(input);

            System.out.println("Subject: "
                    + cert.getSubjectX500Principal());
            System.out.println("Issuer: "
                    + cert.getIssuerX500Principal());
            System.out.println("Valid from: " + cert.getNotBefore());
            System.out.println("Valid to:   " + cert.getNotAfter());
            System.out.println("Signature algorithm: "
                    + cert.getSigAlgName());
            System.out.println("Public key algorithm: "
                    + cert.getPublicKey().getAlgorithm());
            System.out.println("BasicConstraints: "
                    + cert.getBasicConstraints());
            System.out.println("ExtendedKeyUsage: "
                    + cert.getExtendedKeyUsage());

            Collection<List<?>> sans = cert.getSubjectAlternativeNames();
            if (sans == null) {
                System.out.println("SAN: <none>");
            } else {
                for (List<?> entry : sans) {
                    if (entry.size() >= 2) {
                        System.out.println("SAN type=" + entry.get(0)
                                + ", value=" + entry.get(1));
                    }
                }
            }

            cert.checkValidity();
            System.out.println("Validity interval: PASS at current time");
        }
    }
}
```

Chạy:

```bash
javac --release 24 X509CertificateAudit.java
java X509CertificateAudit server-leaf.pem
```

`cert.checkValidity()` chỉ kiểm tra **thời gian hiệu lực của một certificate**. Nó **không** chứng minh root được tin, chain hợp lệ, SAN đúng hostname, EKU phù hợp, revocation hay thuật toán đáp ứng policy. Vì vậy **không viết gate bảo mật chỉ dựa vào dòng “Validity interval: PASS”**. Hãy tiếp tục dùng Java HttpClient/JSSE hoặc `CertPathValidator` theo chính sách phù hợp.

## 11. Kiểm tra mTLS: hai chiều trust và quản lý chứng thư

Một lỗi mTLS phổ biến là client có certificate hợp lệ nhưng server vẫn từ chối, hoặc server có chain đúng nhưng client không gửi certificate vì KeyManager không tìm thấy alias phù hợp.

### 11.1. Tài sản và trách nhiệm của hai phía

| Phía | Phải có | Kiểm tra ở đâu |
|---|---|---|
| **Server** | Server private key + certificate chain trong keystore/HSM, SAN đúng hostname. | KeyManager, alias và TLS server config. |
| **Client** | Trust anchors để xác minh server. | TrustManager, `javax.net.ssl.trustStore` hoặc custom SSLContext. |
| **Client mTLS** | Client private key + certificate chain trong keystore/HSM; EKU phù hợp. | `javax.net.ssl.keyStore`, KeyManager/alias của client library. |
| **Server mTLS** | Trust anchors và policy để xác minh client certificate, đồng thời ràng buộc client identity/role. | Server TrustManager + application authentication/authorization. |

**Cẩn trọng:** Client certificate hợp lệ về chữ ký không đồng nghĩa client được phép thao tác với mọi tài nguyên. Application layer cần map danh tính certificate (SAN/subject/issuer/serial hoặc identity mapping được policy định nghĩa) tới **quyền thực tế**, cùng rotation/revocation.

### 11.2. Kiểm tra keystore định danh, không tiết lộ private key

```bash
# Hỏi mật khẩu bảo vệ store; KHÔNG đặt password trong lệnh ví dụ.
keytool -list -v \
  -keystore /secure/app/identity.p12 -storetype PKCS12
```

Đảm bảo:

1. Entry cần dùng thực sự là **`PrivateKeyEntry`**, không chỉ `trustedCertEntry`.
2. Chain gắn với private key bao gồm leaf và intermediates phù hợp.
3. Client/server leaf có EKU, KeyUsage, SAN theo chính sách; chain còn hạn và chưa bị thu hồi.
4. Alias thực tế được KeyManager chọn, kể cả khi store có **nhiều cert/key**.
5. Password và private key được quản lý qua cơ chế bảo vệ được phê duyệt; không đưa keystore lên git, log hoặc container image public.
6. Server/client peers hỗ trợ **ít nhất một TLS protocol và cipher suite** cùng hợp lệ.

Nếu ứng dụng cần gọi HSM/PKCS#11 hoặc provider riêng, đừng giả định `PrivateKey.getEncoded()` trả secret bytes hoặc có thể copy một file PKCS12 thay thế. Kiểm tra provider/slot/alias/native library và lifecycle của KMS/HSM.

## 12. Phân biệt các loại lỗi handshake và cách sửa đúng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý an toàn |
|---|---|---|
| `PKIX path building failed` | Client thiếu trust anchor, chain thiếu intermediate, đường truststore sai. | Kiểm tra truststore của **JVM thực**, sửa server chain, import CA đã xác minh. |
| `trustAnchors parameter must be non-empty` | Truststore rỗng/sai định dạng/sai đường dẫn. | Kiểm tra `javax.net.ssl.trustStore`, file exists, type/password, jssecacerts/cacerts precedence. |
| `No subject alternative DNS name matching ...` | Certificate thiếu SAN hostname phù hợp, proxy/SNI sai. | Cấp lại certificate có SAN chính xác; sửa endpoint/SNI, **không tắt hostname check**. |
| `CertificateExpiredException` | Leaf/intermediate hết hạn hoặc đồng hồ máy sai. | Renew/rotate certificate, kiểm tra đồng hồ/NTP, chain còn hiệu lực. |
| `Algorithm constraints check failed` | Key/signature/path algorithm bị security properties cấm. | Nâng certificate/key sizes/algorithm và cấu hình peer; không bỏ bảo vệ toàn cục. |
| `protocol_version` | Server/client chỉ có TLS version không giao nhau. | Bật TLS 1.2/1.3 ở peer; không phụ thuộc TLS 1.0/1.1. |
| `handshake_failure` hoặc `no cipher suites in common` | Cipher suites, signature schemes, named groups hoặc client-auth không tương thích. | So ClientHello/ServerHello, logs hai phía và cert config. |
| `bad_certificate` / `certificate_unknown` khi mTLS | Peer từ chối certificate hoặc không tin CA/identity. | Kiểm tra mTLS truststore, EKU, chain, alias, identity policy ở **phía báo lỗi**. |
| `Empty client certificate chain` | Client không chọn được cert phù hợp hoặc không được cấu hình identity. | Kiểm tra client keystore, KeyManager, alias, acceptable CAs từ server. |
| `Could not generate secret` trên JDK 27 với JCE provider khác SunJCE | Provider không hỗ trợ key algorithm `Generic` mới dùng trong TLS 1.3. | Upgrade/fix provider; workaround property chỉ theo hướng dẫn vendor và test có thời hạn. |
| Kết nối từ OpenSSL OK, Java fail | OpenSSL truststore/provider/policy/SNI khác SunJSSE. | Chạy Java HttpClient trên đúng JVM; xem `javax.net.debug`/`java.security.debug`. |
| `javax.net.ssl.trustStore` đã đặt nhưng không thấy root public | Custom truststore chỉ chứa corporate roots. | Thiết kế trust policy có tập CA đầy đủ, không mặc định nối với `cacerts`. |
| JDK 27 không thương lượng hybrid | Peer không hỗ trợ hoặc namedGroups/provider bị tùy chỉnh. | Xem `key_share` TLS 1.3; không xem đây là lỗi chứng thư. |

Không có một “fix-all” duy nhất. **Một exception lớp ngoài có thể bọc nhiều nguyên nhân**, và server có thể gửi alert chung thay vì thông báo chi tiết. Thu stack trace/JSSE logs và kiểm tra cả client, server, proxy/load balancer khi cần.

## 13. Chẩn đoán JSSE và CertPath có kiểm soát

### 13.1. Các cờ debug đáng dùng trên staging

```bash
# Nhìn vào handshake và trust manager, tránh dữ liệu plaintext/packet.
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -jar service.jar

# Khi cần phân tích xây CertPath/algorithm constraints:
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -Djava.security.debug=certpath \
     -jar service.jar
```

Đọc log theo hướng:

- **ClientHello**: protocol candidates, cipher suites, `supported_groups`, SNI/ALPN khi có.
- **ServerHello**: TLS protocol, cipher/group được chọn.
- **Certificate**: server leaf/intermediate, signature algorithms, validity; phía mTLS có thêm client certificate.
- **TrustManager/CertPath**: trust anchors, đường build chain, điều kiện bị từ chối.
- **Alert**: phân biệt alert do client hay server gửi, kết hợp stack và server logs.

Các định dạng log là **chi tiết triển khai**, có thể đổi giữa JDK updates. Đừng viết parser phụ thuộc vào đúng một dòng log tên `"CertificateMessage.java:..."` hay một thứ tự frames.

### 13.2. Cảnh báo về dữ liệu nhạy cảm

`-Djavax.net.debug=all` hoặc cấu hình chứa `record,plaintext,packet,data` có thể đưa **dữ liệu nhạy cảm** và metadata giao thức ra log. Dù tùy chọn debug không luôn hiện private keys, **không được xem nó là an toàn để bật tùy ý**.

Khuyến nghị:

1. Bật trong thời gian ngắn, trên môi trường thử nghiệm được phép; không ghi vào logs công khai.
2. Chỉ chọn `ssl,handshake,trustmanager` và `certpath` khi cần; hạn chế nội dung/retention.
3. Không log `javax.net.ssl.keyStorePassword`, `trustStorePassword` hoặc nguyên JVM arguments chứa secrets.
4. Che hostnames nội bộ, user identities, certificate subjects và session metadata theo chính sách khi chia sẻ.
5. Sau điều tra, tắt debug và cập nhật runbook/monitoring ít xâm lấn hơn.

### 13.3. Dùng JFR để quan sát nhưng không suy diễn quá mức

JFR có thể ghi sự kiện liên quan TLS/certificates/handshake tùy profile và phiên bản JVM. Dùng `jfr metadata`/`jfr summary` của JDK đích kiểm tra **những event thực sự hỗ trợ và được bật**; sự kiện có ngưỡng hoặc thiếu payload có thể không cho biết đầy đủ chain/hostname.

```bash
java -XX:StartFlightRecording=filename=tls-audit.jfr,dumponexit=true,settings=profile \
     -jar service.jar

# Sau khi recording được flush:
jfr summary tls-audit.jfr
```

JFR hữu ích cho **mốc thời gian, latency và những handshake events đã ghi**, nhưng **không thay** JSSE TrustManager logs hoặc Java client test để chẩn đoán một CertPath validation failure cụ thể. Nếu mTLS handshake thất bại trước khi app gửi request, hãy xem server-side logs và alerts đồng thời.

## 14. JDK 27: post-quantum hybrid TLS 1.3 và tương thích với peer

[JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) có trong **JDK 27**; SunJSSE hỗ trợ ba named groups:

| Named group | Kết hợp | Trạng thái JDK 27 |
|---|---|---|
| **`X25519MLKEM768`** | X25519 (ECDHE) + ML-KEM-768. | **Ưu tiên và bật mặc định** nếu peer tương thích. |
| **`SecP256r1MLKEM768`** | P-256 (ECDHE) + ML-KEM-768. | Được hỗ trợ; cấu hình theo nhu cầu. |
| **`SecP384r1MLKEM1024`** | P-384 (ECDHE) + ML-KEM-1024. | Được hỗ trợ; cấu hình theo nhu cầu. |

JDK 27 áp dụng các nhóm này **cho TLS 1.3 key exchange**; nhóm hybrid được thương lượng **chỉ khi cả hai phía chấp nhận**. Trình ứng dụng dùng `javax.net.ssl` có thể hưởng lợi mặc định mà không cần code mới, **nếu không bị cấu hình khác chặn**. Một peer chỉ hỗ trợ classical `x25519` vẫn có thể kết nối theo chính sách hiện có.

**Quan trọng:** Đây là **hybrid key exchange dùng ML-KEM**. Nó **không** có nghĩa JDK 27 tự đổi server certificate sang ML-DSA hoặc mọi X.509 PKI đã có chữ ký hậu lượng tử. **Authentication/certificate trust vẫn là luồng cần kiểm tra riêng**.

### 14.1. Xác minh negotiated group

Trên JDK 27, dùng:

```bash
java -Djavax.net.debug=ssl,handshake \
     HttpsHandshakeProbe https://api.example.com/health
```

Trong phần `ServerHello`, xem extension **`key_share`** và `named group`. Nếu thấy `x25519mlkem768` thì kết nối đó đã dùng hybrid group. Nếu không, cần kiểm tra:

- endpoint có thật sự hỗ trợ TLS 1.3 và hybrid group hay không;
- client/server có dùng **SunJSSE** và bản JDK 27 phù hợp không;
- proxy/TLS terminator có chặn/đổi handshake không;
- application đã cấu hình `jdk.tls.namedGroups` hoặc `SSLParameters.setNamedGroups(...)`, làm mất hybrid group mặc định không.

**Không ép chỉ một hybrid group trong production** nếu còn peers chưa hỗ trợ. Khi thay `jdk.tls.namedGroups` bằng một danh sách tùy chọn, bạn có thể vô tình làm mất fallback classical và gây lỗi kết nối; nên có ma trận peer compatibility và security review.

### 14.2. Thay đổi TLS 1.3 key derivation đối với provider tùy biến

Oracle JDK 27 release notes ghi nhận TLS 1.3 key agreement dùng key algorithm **`Generic`** cho DH shared secrets thay vì **`TlsPremasterSecret`**. Với SunJCE thông thường thay đổi này **không cần sửa ứng dụng**. Nhưng một **JCE provider/HSM tùy biến** không xử lý `Generic` có thể gặp `SSLHandshakeException: Could not generate secret`.

**Hướng sửa ưu tiên:** cập nhật provider/HSM middleware để hỗ trợ behavior mới, test provider compatibility theo JDK 27. Oracle ghi có system property `jdk.tls.t13KeyDerivationAlgorithm=TlsPremasterSecret` để phục hồi behavior cũ **khi gặp sự cố tương thích**; chỉ xem như **workaround tạm có kiểm soát/vendor guidance**, không mặc định dùng nó trong cấu hình mới.

## 15. Chứng thư và mã hóa hậu lượng tử: không nhầm mục tiêu

| Tính năng | Mốc | Đối tượng bảo vệ | Có thay thế TLS truststore/PKIX không? |
|---|---|---|---|
| **ML-KEM qua JCA** | [JEP 496](https://openjdk.org/jeps/496), JDK 24 | Key encapsulation API độc lập cho PQC. | **Không.** |
| **ML-DSA qua JCA** | [JEP 497](https://openjdk.org/jeps/497), JDK 24 | Chữ ký số post-quantum ở API crypto. | **Không tự động** đổi TLS certificate chain/CA/tooling. |
| **Hybrid TLS 1.3 key exchange** | [JEP 527](https://openjdk.org/jeps/527), JDK 27 | Thành phần key exchange của TLS kết hợp classical + PQC. | **Không.** Peer certificate vẫn phải xác thực. |
| **PKI/X.509/JSSE TrustManager** | Được hỗ trợ lâu dài qua JCA/JSSE. | Xác thực danh tính public key/chain, hostname và policy. | **Đây là lớp trust cần duy trì.** |

Đây là lý do khi nâng JDK có hai phép kiểm tra khác nhau:

1. **Handshake encryption/key exchange** sử dụng những protocol/groups/ciphers mà hai bên cùng hỗ trợ.
2. **Peer authentication** dùng certificate chain, trust anchors, EKU, hostname, revocation policy và identity mapping.

Một kết nối có thể sử dụng hybrid key exchange **nhưng vẫn lỗi PKIX do thiếu corporate CA**; ngược lại, có thể có certificate tin cậy và hợp lệ nhưng không thương lượng được một TLS group/cipher chung. Xác minh cả hai.

## 16. Kiểm thử CI/CD và rollout khi thay JDK hoặc container image

### 16.1. Ma trận endpoint tối thiểu

| Loại endpoint | Bằng chứng cần có |
|---|---|
| Public HTTPS (CA công cộng) | JVM mới tin đúng public roots, chain và hostname hợp lệ. |
| Internal HTTPS (private CA) | Truststore nội bộ được import/đóng gói đúng, root đã xác minh. |
| TLS qua proxy/load balancer/ingress | SNI, certificate chain do TLS terminator gửi, ALPN/hostnames đúng. |
| mTLS client-to-server | Client identity keystore, server trust roots/alias/EKU và ứng dụng authorization. |
| Database TLS / broker TLS | Driver/provider JSSE thực dùng, truststore/keystore/hostname policy và connect timeouts. |
| Nhiều certificate domains | SAN wildcard/IDN/IP, SNI và routing chính xác. |
| Peer TLS 1.2 only | Ciphers ECDHE và cert phù hợp; không dựa vào TLS_RSA_* hoặc TLS 1.0. |
| Peer TLS 1.3 (JDK 27) | Named groups, hybrid negotiation nếu hỗ trợ; fallback nếu peer cũ. |
| Custom HSM/provider | KeyStore provider, alias selection, TLS 1.3 key derivation compatibility. |

### 16.2. Quy trình CI phù hợp

```mermaid
flowchart TD
    A["Chọn JDK vendor/update và deployment image"] --> B["Audit security properties + truststore/keystore"]
    B --> C["Kiểm tra certificate SAN/EKU/expiry và chain"]
    C --> D["Handshake probes bằng Java client thật"]
    D --> E{"TLS 1.2/1.3 + PKIX + mTLS PASS?"}
    E -->|"Không"| F["JSSE/CertPath debug có kiểm soát"]
    F --> G["Sửa chain / CA / certificate / peer policy"]
    G --> D
    E -->|"Có"| H["Load test + JFR + latency/throughput"]
    H --> I["Canary + monitoring + rollback"]
```

1. **Baseline cũ:** lưu JDK vendor/update, active policies, certificates/aliases, chain và kết quả handshake từ release đang chạy.
2. **Build mới:** dùng cùng một tập endpoints/credentials được phê duyệt; ghi image digest và Java process identity.
3. **Static audit:** kiểm tra CA roots/truststore, certificate expiry, SAN/EKU, chain và ciphers bị cấm.
4. **Handshake integration:** chạy **client implementation giống production** với đúng keystore/truststore, kiểm tra cả success và failure cases.
5. **Negative tests:** không chấp nhận certificate không tin, hostname không khớp, expired certificate hoặc peer không đáp ứng policy. Đây là **bằng chứng kiểm soát bảo mật còn hiệu lực**.
6. **mTLS:** test client cert được chấp nhận đúng identity, cert sai/thu hồi bị từ chối; các message nghiệp vụ vẫn được authorization riêng.
7. **JDK 27 feature tests:** với peer hỗ trợ, kiểm tra negotiated hybrid group; với peer chỉ classical TLS1.3, kiểm tra fallback đúng policy.
8. **SLO và rollout:** đo handshake latency, connection pool/resumption, request p95/p99, error rates, CPU và logs; canary theo vùng/peer.
9. **Rollback:** giữ cả JDK image, CA/truststore, private key/certificate và cấu hình TLS/ingress tương ứng; thử khả năng quay lại mà không làm hỏng cert rotation.

### 16.3. Đặt policy trong deployment có thể review

Không nhét truststore passwords/secret file vào plain-text image layer. Có thể mount truststore/cert identity từ hệ thống bí mật (Kubernetes Secret, vault, KMS/HSM) với quyền file chỉ service được đọc; **Secret không tự mã hóa an toàn trong mọi trạng thái** nếu cluster không có chính sách bảo vệ đầy đủ. Chọn image build và native provider ổn định; audit actual command line, environment injection và volume mounts.

**Kiểm tra có đường dẫn thật:** Khi file/volume thay đổi trong cluster, Java process có thể vẫn giữ **SSLContext/TrustManager đã khởi tạo lúc startup**. Đừng giả định certificate rotation “đã có file mới” đồng nghĩa mọi persistent connections đã được thay chain; cần cơ chế reload SSLContext hoặc rolling restart theo framework.

## 17. Các sai lầm cần tránh

| “Fix” nhanh thường thấy | Vì sao sai/rủi ro? | Thay bằng |
|---|---|---|
| `TrustManager` luôn trả thành công. | Bỏ xác thực certificate; dễ MITM. | Sửa root/chain/SAN/PKIX đúng chính sách. |
| `HostnameVerifier` luôn trả true. | Chấp nhận server không đúng domain; mất authentication. | Cấp cert đúng SAN/hostname hoặc sửa URL/SNI. |
| Bật TLSv1.0/1.1, SSLv3. | Downgrade protocol, xung đột security baseline. | Upgrade peer/LB/gateway lên TLS1.2/1.3. |
| Xóa `TLS_RSA_*` khỏi danh sách disabled. | Khôi phục static RSA key exchange không có forward secrecy. | Bật ECDHE và ciphers mạnh trên server. |
| Ghi đè toàn bộ `jdk.tls.disabledAlgorithms` bằng một danh sách ngắn. | Có thể bỏ mất restrictions/bảo vệ mới của JDK. | Giữ defaults, review change cụ thể, kiểm tra security properties. |
| Copy nguyên `java.security` từ bản JDK cũ. | Bỏ sót providers, new policies và CA changes. | Quản lý profile chọn lọc, `include`/file bổ sung được review. |
| Thêm leaf cert của server từ internet vào truststore theo lời cảnh báo. | Có thể chấp nhận attacker hoặc phá rotation. | Xác minh PKI/root fingerprints qua kênh đáng tin. |
| Kiểm tra SSL bằng OpenSSL và kết luận Java phải PASS. | Khác truststore và provider/policy. | Chạy Java probe trên đúng JVM và app client library. |
| Thiếu `trustStore` file thì JSSE tự fallback về `cacerts`. | Với explicit path sai, SunJSSE có thể có truststore rỗng. | Kiểm tra file trước startup, fail-fast. |
| Đưa keystore password vào CLI/CI logs. | Lộ secrets qua process list/artifacts. | Dùng secrets management, secure custom SSLContext hoặc protected config. |
| Bật debug `record,plaintext,packet` rộng ở production. | Rủi ro dữ liệu/overhead/log volume lớn. | Dùng `ssl,handshake,trustmanager` có thời hạn trên staging. |
| Bỏ qua client cert vì “TLS server đã được tin”. | mTLS cần xác thực **cả hai phía**. | Kiểm tra KeyManager/TrustManager hai chiều và authorization. |
| Ghim `jdk.tls.namedGroups=x25519` cho mọi dịch vụ JDK 27 theo thói quen. | Có thể loại nhóm hybrid PQC mới được bật mặc định. | Review default/peer compatibility trước khi tùy chỉnh. |
| Xem JDK 27 hybrid TLS là thay thế chứng thư/CA ML-DSA. | Key exchange khác peer authentication. | Duy trì PKIX/SAN/identity checks, nghiên cứu PQC cert riêng. |

## 18. Checklist review trước production

```text
[ ] Đã xác định JDK vendor/update, JSSE provider, runtime image digest.
[ ] Đã ghi active TLS protocols, ciphers, named groups của đúng JVM.
[ ] Đã đối chiếu jdk.tls.disabledAlgorithms và jdk.certpath.disabledAlgorithms.
[ ] Không re-enable SSLv3/TLS 1.0/1.1 hoặc TLS_RSA_* chỉ để qua test.
[ ] Đã kiểm tra security file, custom -Djava.security.properties và include.
[ ] Đã kiểm tra java.home, cacerts, jssecacerts và explicit trustStore path.
[ ] Nếu trustStore được chỉ định, file có tồn tại và storetype/password đúng.
[ ] CA nội bộ đã được xác minh fingerprint qua kênh đáng tin trước import.
[ ] Server gửi chain intermediates đúng; leaf còn hạn, SAN/EKU đúng.
[ ] Kiểm tra expiry/clock, signature/key sizes và revocation policy.
[ ] Identity keystore server/mTLS client có PrivateKeyEntry và alias đúng.
[ ] TLS handshake PASS với Java HttpClient hoặc app client thực, đúng host/SNI.
[ ] Negative tests từ chối hostname sai, cert hết hạn và CA không tin cậy.
[ ] mTLS xác thực hai chiều, vẫn có application authorization.
[ ] JDK 27: custom namedGroups và hybrid TLS 1.3 được kiểm tra khi cần.
[ ] JDK 27: HSM/JCE provider tương thích key derivation Generic nếu sử dụng.
[ ] JSSE/CertPath debug chỉ bật có thời hạn, logs được bảo vệ/redact.
[ ] CI có matrix endpoints (public, internal, proxy, mTLS, database/broker).
[ ] Có canary, handshake latency/error alerts và rollback cả trust material.
[ ] Certificate rotation/reload/rollout đã được thử với persistent connections.
```

### 18.1. Điều kiện chấp nhận

| Phạm vi | Tiêu chí PASS |
|---|---|
| **Cấu hình** | Security properties và system properties được lưu, review, đúng trên runtime thực. |
| **Trust** | Đường PKIX hợp lệ với CA đáng tin, hostname/SAN/EKU/cert validity được kiểm tra, không dùng trust-all. |
| **Tương thích** | Protocol/cipher/group thương lượng thành công cho peers được hỗ trợ; fail đóng khi peer yếu. |
| **mTLS** | Cả hai phía xác thực đúng identity và application policy, secrets không bị lộ. |
| **Observability** | Có logs/JFR, không lạm dụng verbose TLS packet/plaintext dumps. |
| **Hiệu năng** | Handshake time, errors, requests p95/p99 và connection pools đạt SLA. |
| **Rollback** | Thực hiện được rollback JDK/image và TLS material mà không tái mở chính sách yếu. |

## 19. Bài tập tự đánh giá

**Bài 1 — Truststore precedence:** Nếu `-Djavax.net.ssl.trustStore=/tmp/not-found.p12` được truyền cho SunJSSE nhưng file không tồn tại, JVM có tự fallback sang `cacerts` không? Vì sao đây là một lỗi cấu hình nguy hiểm khi chuyển image?

**Bài 2 — Chain vs hostname:** Server certificate được ký bởi CA mà Java tin, nhưng SAN chỉ có `internal.example` trong khi client kết nối `api.example`. Vì sao kết nối HTTPS phải bị từ chối? Cách sửa nào **không** làm mất hostname verification?

**Bài 3 — TLS_RSA:** Một peer Java 24 chỉ hỗ trợ `TLS_RSA_WITH_AES_128_GCM_SHA256`. Vì sao suite này không được thương lượng? Hãy đề xuất update peer hỗ trợ ECDHE/TLS 1.3 và thử bằng Java client mới.

**Bài 4 — Security properties:** Phân biệt `-Djavax.net.ssl.trustStore=...` với `jdk.certpath.disabledAlgorithms`. Vì sao `-Djdk.tls.disabledAlgorithms=...` không phải biện pháp cấu hình đúng mặc định cho mọi provider?

**Bài 5 — Java audit:** Chạy `TlsSecurityAudit` trên JDK 24 và 27, so output. Những trường nào chứng minh config khác nhau, và vì sao “Supported” không bằng “Negotiated”?

**Bài 6 — Handshake:** Chạy `HttpsHandshakeProbe` trên endpoint staging do nhóm quản lý, ghi TLS protocol/cipher/peer certificates. Kiểm tra tình huống hostname sai hoặc private CA root thiếu; **không được sửa bằng trust-all**.

**Bài 7 — Certificate metadata:** Chạy `X509CertificateAudit` trên leaf certificate. Nếu `checkValidity()` PASS, còn thiếu những điều kiện nào để chấp nhận TLS server? Liệt kê PKIX, trust anchor, SAN, EKU và revocation.

**Bài 8 — mTLS:** Client có certificate trong truststore nhưng không có private key. Vì sao nó **không thể chứng minh danh tính client**? Trình bày cách dùng KeyManager và TrustManager đúng vai trò.

**Bài 9 — Kịch bản JDK 27:** Một peer hỗ trợ TLS 1.3 nhưng không hỗ trợ `X25519MLKEM768`. JDK 27 có bắt buộc thất bại không? Giải thích fallback nhóm nếu danh sách mặc định còn classical groups.

**Bài 10 — Custom JCE provider:** JDK 27 handshake lỗi `Could not generate secret` sau đổi provider. Điều nào trong release notes về thuật toán `Generic` đáng điều tra, và đâu là cách sửa ưu tiên thay vì dùng workaround dài hạn?

**Bài 11 — CI/CD:** Thiết kế matrix public HTTPS, private CA, mTLS và database TLS với negative tests. Khi certificate rotation xảy ra giữa rollout, bạn kiểm tra SSLContext reload và persistent connections như thế nào?

**Bài 12 — Phân tích lỗi:** Một lệnh `openssl s_client` báo verify OK nhưng Java process báo `PKIX path building failed`. Lập checklist kiểm tra JDK truststore, SNI, explicit path, root CA, intermediates, provider và policy.

## 20. Kết luận áp dụng khi chuyển runtime hiện hành

Kiểm tra TLS và chứng thư khi đổi JDK không chỉ là “Java 24 có hỗ trợ TLS 1.3 không?”. **JDK 24** cung cấp khả năng quản lý security properties bằng `include` và hỗ trợ hạn chế cipher suites theo mẫu; static RSA key-exchange suites `TLS_RSA_*` bị cấm theo mặc định. **JDK 27** còn có TLS 1.3 hybrid key exchange `X25519MLKEM768` được ưu tiên khi cả hai phía hỗ trợ, cùng một thay đổi có thể ảnh hưởng **custom JCE providers**. Song song, mọi JDK update/container image đều có thể làm thay đổi CA roots, algorithms policy và TLS provider thực tế.

Quy trình bền vững là **kiểm kê cấu hình đang có hiệu lực**, phân biệt keystore/truststore, xác nhận `cacerts/jssecacerts` và explicit truststore path, kiểm tra certificate chain, SAN, EKU, validity, ciphers và PKIX; sau đó **chạy handshake thật** bằng JVM/app client đích. Với lỗi, dùng `javax.net.debug` và `java.security.debug=certpath` có kiểm soát để tìm nguyên nhân, **không tắt xác minh danh tính hoặc nới các thuật toán bị cấm**. Đánh giá mTLS, secret storage, canary, rotation và rollback như những phần bắt buộc của chuyển đổi runtime.

## 21. Nguồn chính thức và tài liệu thực hành

1. [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — cập nhật security properties `include`, TLS cipher-pattern restrictions, TLS 1.3 session ticket config.
2. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — JDK-8341964 và JDK-8245545 (cấm `TLS_RSA_*`), những thay đổi security-libs.
3. [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — default TLS protocols, truststores, CertPath algorithm policy.
4. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — cấu hình TLS hiện hành, key/trust managers, security properties, hybrid TLS và debug.
5. [Oracle JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — `Security.getProperty`, `java.security.properties`, `include`, file ownership và profiles.
6. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — hybrid groups mặc định, provider `Generic` cho TLS 1.3, compatibility note.
7. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — thiết kế và phạm vi hybrid key exchange JDK 27.
8. [Inside.java — JDK 27 Post-Quantum Hybrid Key Exchange](https://inside.java/2026/05/17/quality-heads-up/) — nhóm `X25519MLKEM768` mặc định và cách kiểm thử với named groups.
9. [Oracle JDK 27 — keytool Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/keytool.html) — `-list -cacerts`, `-printcert -sslserver`, import keystore/truststore.
10. [Oracle JDK 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings:security`, JVM system properties và runtime diagnostics.
11. [Oracle JDK 27 — SSLContext API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLContext.html) — default context và key/trust managers.
12. [Oracle JDK 27 — SSLParameters API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLParameters.html) — enabled protocols/ciphers, endpoint identification và named groups.
13. [Oracle JDK 27 — X509Certificate API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/cert/X509Certificate.html) — SAN, EKU, BasicConstraints và validity checks.
14. [Oracle JDK 27 — HttpClient API](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTPS client được dùng trong probe, SSL session và timeout.
15. [Oracle JDK 27 — JSSE Debugging TLS Connections](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — `javax.net.debug=ssl,handshake,trustmanager`.
16. [Oracle JDK 27 — Java Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — PKIX, provider/keystores/SSL security.
17. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496) và [JEP 497: ML-DSA](https://openjdk.org/jeps/497) — phân biệt JCA PQC algorithms từ JDK 24 với TLS hybrid KEX JDK 27.
18. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — quy tắc handshake/cryptographic negotiation.
19. [RFC 5280 — PKIX Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) — chain validation, KeyUsage, EKU và certificate profiles.
20. [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — hướng dẫn cập nhật về đối chiếu hostname và service identity trong TLS.

> **Phạm vi thực hành:** Mọi hostname, đường dẫn `/secure/...`, certificate, JAR và mật khẩu đề cập trong bài là ví dụ hoặc dữ liệu hệ thống do người học cung cấp. Không có chứng thư/khóa private thật được tạo hay xuất. Việc viết bài ở **STEP 4** chưa bao gồm chạy kiểm thử TLS trên endpoint của tổ chức, load test hoặc vòng Content QA chuyên môn **STEP 6**.
