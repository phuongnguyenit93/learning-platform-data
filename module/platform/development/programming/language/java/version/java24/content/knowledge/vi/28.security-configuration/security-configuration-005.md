# Đọc danh sách thuật toán, provider và thay đổi tương thích bảo mật của JDK 24

## 1. Mục tiêu và giới hạn phiên bản

Bài thuộc chương **Cấu hình bảo mật JDK 24** của module `JAVA_VERSION_JAVA24`, tập trung vào việc **kiểm kê các thuật toán, JCA/JCE/JSSE providers và security properties thực tế** trước khi nâng cấp một ứng dụng. Những tính năng mới của Java 24 như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử có thể cùng tồn tại trong một runtime, nhưng riêng **bảo mật** cần được kiểm tra trên **đúng provider, JDK build, cấu hình và peer** đang chạy.

Sau bài học, bạn có thể:

1. Đọc danh sách JCA providers và thuật toán bằng dòng lệnh `java -XshowSettings:security` hoặc Java API `Security.getProviders`, `Security.getAlgorithms`, `Provider.getServices`.
2. Phân biệt **engine/service algorithm name** với implementation provider, security constraints và **cipher suite thực sự được thương lượng trong TLS**.
3. Kiểm tra `$JAVA_HOME/conf/security/java.security`, thứ tự `security.provider.n`, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` và `jdk.jar.disabledAlgorithms`.
4. Xác định đúng thay đổi JDK 24: **ML-KEM (JEP 496)**, **ML-DSA (JEP 497)**, **KDF API preview (JEP 478)**, include security-property files, wildcard TLS restrictions, tắt `TLS_RSA_*`, thay đổi PKCS#11/TLS 1.3 và **Security Manager bị vô hiệu vĩnh viễn (JEP 486)**.
5. Viết chương trình Java 24 độc lập để thu **provider inventory**, truy vấn danh sách thuật toán, kiểm tra provider thực sự được chọn cho các engine và xem cấu hình TLS.
6. Chẩn đoán lỗi tương thích như `NoSuchAlgorithmException`, `InvalidKeyException`, `SSLHandshakeException` và kiểm thử nâng cấp sang JDK còn được hỗ trợ.

> **Trạng thái đến 29/11/2026:** JDK 24 là bản **non-LTS** đã qua chu kỳ hỗ trợ thông thường, nên khi triển khai production nên dùng JDK được nhà cung cấp hỗ trợ và áp dụng bản vá security. JDK 24 **bổ sung implementations chuẩn** của ML-KEM và ML-DSA; API `javax.crypto.KEM` đã chuẩn từ JDK 21. API `javax.crypto.KDF` **còn preview ở JDK 24**, đã chuẩn hóa ở **JDK 25 (JEP 510)**. Đến JDK 27, **JEP 527** bổ sung hybrid ML-KEM + ECDHE vào TLS 1.3; không được nói chỉ vì có primitive ML-KEM trong JDK 24 thì TLS của JDK 24 mặc định đã sử dụng hybrid post-quantum key exchange.

Các thuật toán và cấu hình có thể thay đổi theo **vendor, feature release, update release, OS, provider/HSM và `jlink` image**. Các giá trị được in trên máy học viên là **bằng chứng tốt hơn** một bảng tên thuật toán lấy từ tài liệu cũ.

## 2. Hiểu bốn lớp của Java Security

```text
Java application (JCA / JCE / JSSE)
     |
     v
Engine API và algorithm name
    MessageDigest, Mac, Cipher, Signature, KEM,
    KeyAgreement, KeyPairGenerator, SSLContext ...
     |
     v
Provider registry và services
    SUN, SunJCE, SunRsaSign, SunEC, SunJSSE,
    SunPKCS11 (khi được cấu hình), vendor/HSM providers
     |
     v
Security properties / algorithm constraints
    security.provider.n
    jdk.tls.disabledAlgorithms
    jdk.certpath.disabledAlgorithms
    jdk.jar.disabledAlgorithms
    truststore, key size, certificate policy ...
     |
     v
Actual crypto operation / TLS handshake
    key material, provider, peer, signature scheme,
    certificate chain, named groups, cipher suites
```

| Lớp | Câu hỏi | Cách quan sát |
|---|---|---|
| **API/Engine** | Có API hoặc engine để gọi không? | `KEM.getInstance("ML-KEM")`, `Signature.getInstance("ML-DSA")`, `Cipher.getInstance("AES/GCM/NoPadding")` |
| **Provider** | Ai cài đặt thuật toán? | `Security.getProviders()`, `Provider.getService(...)`, `engine.getProvider()` nếu API hỗ trợ |
| **Security policy** | Có bị hạn chế trong TLS, cert path hoặc signed JAR? | `Security.getProperty(...)`, `-XshowSettings:security:properties` |
| **Protocol/Peer** | Hai bên có thực sự thống nhất thuật toán và tin cậy nhau? | `SSLParameters`, test handshake, `javax.net.debug=ssl:handshake` |

**Một provider quảng cáo service không chứng minh mọi input/key đều được chấp nhận**, cũng không chứng minh cipher suite được phép trong TLS. Một cipher suite *supported* cũng chưa chắc *enabled*, và một cipher suite *enabled* còn cần peer hỗ trợ, chứng chỉ phù hợp và thành công của handshake.

Ví dụ:

- `MessageDigest("SHA-256")`: tạo digest, **không xác thực người gửi**.
- `Mac("HmacSHA256")`: MAC dùng **shared secret**.
- `Signature("ML-DSA")`: ký/kiểm tra chữ ký; **không mã hóa payload**.
- `KEM("ML-KEM")`: thiết lập bí mật chung bằng encapsulation/decapsulation; **không mã hóa JSON**.
- `Cipher("AES/GCM/NoPadding")`: mã hóa và xác thực dữ liệu bằng khóa đối xứng với IV/nonce phù hợp.
- `SSLContext("TLS")`: giao thức TLS sử dụng provider/certificates/constraints, không tự bật mọi thuật toán JCA có trong registry.

## 3. Providers phổ biến của Oracle/OpenJDK 24

JCA dựa trên cơ chế **service-provider architecture**, trong đó các providers có thể được tìm theo thứ tự ưu tiên. Không nên hardcode một provider cụ thể khi ứng dụng không cần khóa/HSM chuyên biệt.

| Provider | Nhóm chức năng | Lưu ý quan trọng |
|---|---|---|
| **SUN** | Core `MessageDigest`, keystore, chứng thư và **ML-DSA** `Signature`/key factory/keypair từ Java 24 | JEP 497 / FIPS 204, tham số ML-DSA-44/65/87 |
| **SunJCE** | `Cipher`, `Mac`, symmetric keys, **ML-KEM** `KEM` và key generation từ Java 24 | JEP 496 / FIPS 203, tham số ML-KEM-512/768/1024 |
| **SunRsaSign** | RSA signature và các hoạt động liên quan | Kiểm tra key constraints, signature scheme theo protocol |
| **SunEC** | EC/ECDH, X25519/X448, EdDSA | Module `jdk.crypto.ec` phải có trong runtime nếu dùng |
| **SunJSSE** | TLS/DTLS, `SSLContext`, key/trust manager | Cấu hình cipher suites/protocols không đồng nhất với danh sách Cipher engine |
| **SunPKCS11** | Liên kết đến PKCS#11 module/token/HSM khi có cấu hình và native library | Đừng coi có service name là token/HSM đã thực hiện được |
| **XMLDSig** | XML Digital Signature | Có thể chịu hạn chế algorithm/policy riêng |
| **OS/vendor providers** | Ví dụ SunMSCAPI (Windows), provider của HSM/cloud | Tùy OS/vendor/provider priority và cấu hình |

Oracle khuyến nghị thông thường:

```java
Signature sig = Signature.getInstance("ML-DSA");
// Thay vì gắn cứng:
// Signature sig = Signature.getInstance("ML-DSA", "SUN");
```

**Trường hợp ngoại lệ:** khi cần private key nằm trong HSM và không export được, hoặc yêu cầu compliance cụ thể, chọn provider **có chủ đích** và thử `initSign`/`sign` thật. Chỉ thấy tên `"SunPKCS11"` không chứng minh key slot, firmware, algorithm mechanism hoặc authorization đều sẵn sàng.

### 3.1. Danh mục cần kiểm kê

| Engine type | Ví dụ thuật toán (tùy runtime) | Lưu ý |
|---|---|---|
| `MessageDigest` | SHA-256, SHA3-256 | Hashing |
| `Mac` | HmacSHA256 | MAC có khóa |
| `Cipher` | AES/GCM/NoPadding, ChaCha20-Poly1305 | Algorithm + mode + padding/transformation |
| `Signature` | Ed25519, RSASSA-PSS, ML-DSA | Signature cần xác minh public key được tin cậy |
| `KeyPairGenerator` | RSA, EC, ML-KEM, ML-DSA | Chọn explicit parameter set |
| `KeyFactory` | RSA, ML-KEM, ML-DSA | Encoded key format và provider |
| `KEM` | ML-KEM, ML-KEM-512/768/1024 | API KEM chuẩn từ JDK 21 |
| `KeyAgreement` | X25519, ECDH | Không nhầm với KEM |
| `KeyStore` | PKCS12, JKS và hardware keystore tùy provider | Keystore type không phải crypto cipher suite |
| `SSLContext` | TLS, TLSv1.3 | Context còn chịu JSSE policy |
| `KDF` | HKDF-SHA256 trong JDK 24 preview | Đừng dùng KDF preview như API final trên JDK 24 |

**Không dùng** MD5, RC4, DES, TLS 1.0/1.1 hoặc `TLS_RSA_*` cho thiết kế mới chỉ vì service đó còn xuất hiện trong provider danh sách. Legacy service có thể vẫn tồn tại để đọc dữ liệu cũ trong khi JSSE hoặc certificate constraints không chấp nhận nó.

## 4. Lệnh xem nhanh không sửa cấu hình

Trên JDK 24 hoặc JDK mới hơn có hỗ trợ các launcher options này:

```bash
java --version
javac --version

java -XshowSettings:security -version
java -XshowSettings:security:properties -version
java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

Từng lệnh có thể in rất nhiều dòng và có thể xuất qua stderr tùy launcher. Chúng **chỉ đọc**, không tự sửa security policy.

Để xem system properties và xác nhận đúng runtime:

```bash
java -XshowSettings:properties -version
```

Trên Linux/macOS, chạy bằng **đường dẫn tuyệt đối** tới `$JAVA_HOME/bin/java` của ứng dụng. Trên Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java | Select-Object Source
java -XshowSettings:security:providers -version
```

**Không chỉ tin terminal** khi production chạy bằng Windows Service, IDE, container hoặc `jlink` runtime khác. Một custom runtime image có thể giữ ít providers hơn full JDK, nhất là những provider thuộc modules riêng như `jdk.crypto.ec`.

### 4.1. Security property khác System property

| Dạng | Cách đọc | Ví dụ |
|---|---|---|
| **Security property** | `java.security.Security.getProperty(name)` | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` |
| **System property** | `System.getProperty(name)` | `javax.net.ssl.trustStore`, `jdk.tls.server.newSessionTicketCount` |
| **Provider registry** | `Security.getProviders()` | Danh sách providers theo thứ tự |
| **Provider services** | `p.getServices()`, `p.getService(type, algorithm)` | Các services công bố |
| **Tập algorithm names** | `Security.getAlgorithms("Signature")` | Tên thuật toán cho engine type |
| **TLS được hỗ trợ** | `SSLContext.getDefault().getSupportedSSLParameters()` | Supported protocol/suite, chưa chắc enabled |
| **TLS bật mặc định** | `SSLContext.getDefault().getDefaultSSLParameters()` | Default enabled protocol/suite, chưa phải negotiated |

**Sai lầm phổ biến:** `System.getProperty("jdk.tls.disabledAlgorithms")` có thể trả `null` dù TLS bị giới hạn. Vì đây là **security property**, đọc bằng `Security.getProperty`. Một số security properties **được chỉ định riêng** có thể có system-property override ở JDK mới; không suy rằng mọi key đều được thay bằng `-Dkey=value`.

## 5. Các thay đổi bảo mật của JDK 24 cần đưa vào compatibility review

| Thay đổi | JDK 24 cung cấp điều gì? | Đánh giá khi nâng cấp |
|---|---|---|
| **JEP 496 — ML-KEM** | `SunJCE` có `KEM`, `KeyFactory`, `KeyPairGenerator` cho ML-KEM-512/768/1024 theo NIST FIPS 203 | Có primitive không có nghĩa mọi peer hoặc JSSE đã dùng PQC trong TLS |
| **JEP 497 — ML-DSA** | `SUN` có `Signature`, `KeyPairGenerator`, `KeyFactory` cho ML-DSA-44/65/87 theo FIPS 204 | Kiểm tra định dạng khóa, certificate, PKIX, HSM, ứng dụng ký/xác minh |
| **JEP 478 — KDF Preview** | API `javax.crypto.KDF` với HKDF ở trạng thái **preview** | Cần cách build/run preview nếu gọi API trên Java 24; Java 25 đã chuẩn hóa ở JEP 510 |
| **Include security properties** | `java.security` và các file security-properties khác có thể chứa dòng `include <path>` | Có thể quản lý các lớp cấu hình; cần hiểu thứ tự, quyền file và precedence |
| **TLS cipher suite wildcard** | `jdk.tls.disabledAlgorithms` hỗ trợ mẫu `TLS_RSA_*` | Pattern chỉ áp dụng theo cú pháp được JDK hỗ trợ, không suy rộng thành wildcard ở mọi property |
| **`TLS_RSA_*` bị disable mặc định** | Các TLS cipher suites dùng *static RSA key exchange* không còn được thương lượng mặc định | Server/client chỉ hỗ trợ static RSA có thể bắt tay thất bại |
| **TLS 1.3 tickets** | System property `jdk.tls.server.newSessionTicketCount` nhận 0–10, mặc định 1 | Đánh giá session resumption behavior, không nhầm với thuật toán mã hóa |
| **SunPKCS11 và AES-CTS** | Khi token hỗ trợ `CKM_AES_CTS`, provider có thể hỗ trợ AES/CTS nếu xác định đúng `cipherTextStealingVariant` | Variant CS1/CS2/CS3 phải phù hợp native PKCS#11; không bật mù |
| **JEP 486 — Security Manager** | Security Manager **không thể bật lại** ở startup/runtime từ JDK 24 | Mô hình sandbox dựa `java.policy`/Security Manager không còn dùng được |
| **Signed JAR verification** | `jarsigner -verify` có cảnh báo khi signature file nhắc tới entries đã bị xóa | Bổ sung integrity test cho artifact, không bỏ qua warnings |

### 5.1. Chọn đúng thuật toán và bộ tham số

Ví dụ JCA **đã chuẩn** trên JDK 24:

```java
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;

// ML-KEM và ML-DSA là hai engine khác nhau.
KeyPairGenerator kemKeys = KeyPairGenerator.getInstance("ML-KEM");
kemKeys.initialize(NamedParameterSpec.ML_KEM_768);

KeyPairGenerator dsaKeys = KeyPairGenerator.getInstance("ML-DSA");
dsaKeys.initialize(NamedParameterSpec.ML_DSA_65);

KEM kem = KEM.getInstance("ML-KEM");
Signature signature = Signature.getInstance("ML-DSA");
```

Đoạn này là **ví dụ trong method**. Để tạo chữ ký hoặc shared secret thực, vẫn cần tạo khóa và sử dụng đúng operations. Không dùng `Cipher.getInstance("ML-KEM")` để mã hóa payload, hoặc `KeyAgreement.getInstance("ML-DSA")`.

**KDF trên Java 24 vẫn preview:** `KDF.getInstance("HKDF-SHA256")` không phải code mẫu compile được theo mặc định với JDK 24 mà không bật preview. Muốn tránh phụ thuộc preview, ứng dụng có thể dùng thư viện/provider HKDF đã được đánh giá hoặc API `Mac` chuẩn một cách đúng RFC 5869; với JDK 25+ nên cân nhắc KDF API đã được final. **Đừng dùng API preview của JDK 24 như một lời hứa bất biến cho mọi release.**

### 5.2. Không đồng nhất “TLS_RSA bị cấm” với “RSA certificates bị cấm”

`TLS_RSA_*` nhắm **cipher suites dùng static RSA key exchange**, loại không bảo vệ forward secrecy như ECDHE. Điều này **không có nghĩa** mọi chứng chỉ RSA, chữ ký RSA hoặc suites `TLS_ECDHE_RSA_*` đều bị vô hiệu.

```text
TLS_RSA_WITH_AES_128_GCM_SHA256
  -> TLS_RSA_* pattern: bị disable trong cấu hình mặc định JDK 24

TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
  -> có ECDHE key exchange; không phải TLS_RSA_*,
     còn chịu các constraints/provider/certificate/peer khác

TLS_AES_128_GCM_SHA256 (TLS 1.3)
  -> là tên cipher suite TLS 1.3, không mô tả static RSA key exchange
```

**Không xóa `TLS_RSA_*` khỏi security policy để “sửa nhanh” production handshake**: cách đó làm yếu chính sách. Hướng giải quyết nên là nâng peer/load balancer để hỗ trợ TLS 1.2 với ECDHE hoặc TLS 1.3, cấu hình ciphers/certificates phù hợp, rồi kiểm thử end-to-end.

### 5.3. TLS 1.0/1.1 đã bị disable từ trước, không phải mới ở 24

Một số provider docs liệt kê `TLSv1`/`TLSv1.1` trong danh sách *supported* hoặc trong bảng protocol. Nhưng trên JDK hiện đại, chúng thường bị **disable mặc định qua `jdk.tls.disabledAlgorithms`**. Hãy phân biệt:

1. **Supported:** engine nhận biết protocol/cipher suite về mặt implementation.
2. **Enabled by default:** bộ được bật trong context sau khi đọc policy.
3. **Actually negotiated:** kết quả của một bắt tay với peer cụ thể, certificate chain và security constraints.

Khi báo cáo tính tương thích, **không viết “TLSv1.0 được bật mặc định” chỉ vì thấy trong supported list**.

## 6. Đọc và quản lý security properties đúng cách

### 6.1. File master security

Trong JDK 24 (đường dẫn thuộc runtime thực đang dùng):

```text
$JAVA_HOME/conf/security/java.security
```

Các đoạn cấu hình đáng đọc:

```properties
# Minh họa cấu trúc; không chép nguyên làm file thay thế.
security.provider.1=SUN
security.provider.2=SunRsaSign
security.provider.3=SunEC
security.provider.4=SunJSSE
security.provider.5=SunJCE

jdk.tls.disabledAlgorithms=SSLv3, TLSv1, TLSv1.1, RC4, \
    TLS_RSA_*, ...
jdk.certpath.disabledAlgorithms=...
jdk.jar.disabledAlgorithms=...
```

Các dấu `...` trên đây **không phải cú pháp cấu hình thực được phép sử dụng**; các giá trị thực thay đổi theo update/vendor. Hãy **đọc bản đang chạy** và không xóa/ghi đè restrictions mà không có chính sách bảo mật đã đánh giá.

**Thứ tự providers:** `security.provider.1` có ưu tiên hơn `security.provider.2` khi factory tìm provider cho một thuật toán và không bị chỉ đích danh. Nhưng provider selection thực tế còn có **key/provider compatibility, engine semantics và dynamic conditions**. Với `javax.crypto.KEM`, provider của encapsulator/decapsulator có thể chỉ xác định khi tạo chúng với **key thực tế**; `KEM.getInstance` đơn thuần chưa xác minh provider cuối cùng.

### 6.2. Security property khác system property

Đọc policy bằng:

```java
String tls = java.security.Security.getProperty(
        "jdk.tls.disabledAlgorithms");
System.out.println(tls);
```

Lệnh hệ thống `-Djdk.tls.disabledAlgorithms=...` **không phải một phương pháp chung được bảo đảm** để ghi đè security property cùng tên. Một số JDK mới có **một số thuộc tính riêng** hỗ trợ override, nhưng chỉ dùng khi tài liệu của **đúng phiên bản** nêu rõ.

Ngược lại, `-Djdk.tls.server.newSessionTicketCount=2` là **system property** mà JDK 24 công bố để cấu hình số lượng TLS 1.3 session tickets. Đây là điều chỉnh vận hành chuyên biệt; không cần thay khi không có yêu cầu rõ.

### 6.3. Cấu hình bổ sung mà không sửa file của vendor

JDK hỗ trợ một **file security properties bổ sung** khi chạy ứng dụng:

```bash
java -Djava.security.properties=/etc/myapp/java-extra.security \
     -XshowSettings:security:properties -version
```

Một dấu bằng sau `java.security.properties` nghĩa là **nạp bổ sung**, các keys trùng từ file nạp sau có thể override giá trị trước. **Hai dấu bằng** ở vị trí này (`-Djava.security.properties==...`) **thay thế hoàn toàn** master security file, dễ làm mất provider/restrictions; **không khuyến nghị** để tạo profile bình thường.

Trong JDK 24 còn có thể dùng `include` **trong file security properties**:

```text
# Ví dụ minh họa trong một security-properties file:
include /etc/myapp/security/company-profile.security
```

Dòng `include` được xử lý **ngay tại vị trí gặp**, nên thứ tự/overrides quan trọng. Nếu file được include thay đổi, lần khởi động sau có thể lấy nội dung khác dù command line không đổi: cần kiểm soát quyền file, checksum và release provenance.

**Không sửa trực tiếp bản `$JAVA_HOME/conf/security/java.security` dùng chung** để sửa một ứng dụng nếu không có phương án phân phối/rollback cho toàn bộ JDK đó. Trong CI, giữ các file bổ sung trong một artifact đáng tin cậy, có kiểm soát phiên bản và hạn chế quyền ghi.

### 6.4. Cảnh báo: thay policy trong runtime có thể quá muộn

`Security.setProperty(name, value)` tồn tại, nhưng một số thành phần đọc security properties **sớm và cache** kết quả. Lời gọi sau khi JSSE/PKIX đã khởi tạo có thể **không làm engine cũ thay đổi**, dù `Security.getProperty` cho thấy giá trị mới.

Để có hành vi dễ tái lập:

1. Cấu hình **trước khi khởi tạo các crypto engines**, ưu tiên ở startup.
2. Dùng file master/provider policy và security-file overlay có kiểm soát.
3. Không thay trong request handler hoặc nhiều threads khi runtime đang sử dụng TLS.
4. Khởi động runtime mới và kiểm tra hành vi thực tế, không chỉ in property sau `setProperty`.

### 6.5. Những properties nên kiểm kê

| Security property | Phạm vi |
|---|---|
| `security.provider.n` | Ưu tiên providers |
| `jdk.tls.disabledAlgorithms` | Loại protocol, cipher suites, key-exchange/signature constraints trong JSSE |
| `jdk.certpath.disabledAlgorithms` | Giới hạn thuật toán/khóa khi **xác minh certificate path** |
| `jdk.jar.disabledAlgorithms` | Giới hạn thuật toán cho signed JAR validation |
| `jdk.security.legacyAlgorithms` | Đánh dấu các thuật toán legacy để chọn ưu tiên/hành vi tương thích, **không nhất thiết là lệnh cấm như disabledAlgorithms** |
| `keystore.type` | Loại keystore mặc định khi dùng API không chỉ định |
| `ssl.KeyManagerFactory.algorithm` | Default key-manager factory algorithm theo JSSE |
| `ssl.TrustManagerFactory.algorithm` | Default trust-manager factory algorithm theo JSSE |

Không đồng nhất `jdk.jar.disabledAlgorithms` với `jdk.certpath.disabledAlgorithms`: một signed JAR và một certificate chain trong TLS có **chính sách/đường kiểm tra khác nhau**. Cũng không khẳng định một thuật toán bị cấm trên **mọi JCA engine** chỉ vì nó xuất hiện trong `jdk.tls.disabledAlgorithms`.

## 7. Công cụ CLI đọc security và chẩn đoán

### 7.1. Xem effective properties, providers, TLS

```bash
java -XshowSettings:security:properties -version
java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

Kiểm tra thứ tự providers; ghi lại key constraints đã cấu hình **trên runtime target**. Nếu cần log cách nạp/included files:

```bash
java -Djava.security.debug=properties \
     -XshowSettings:security:properties -version
```

Lựa chọn `-Djava.security.debug=properties` hỗ trợ điều tra **nguồn gốc và thứ tự security properties**, có thể phát ra nhiều dòng; tránh bật tràn lan trên production. Trong ứng dụng kết nối TLS thực:

```bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
```

Đọc các trường về `ClientHello`, `ServerHello`, protocols, cipher suites, certificate validation và alerts. **Log có thể chứa thông tin nội bộ và metadata nhạy cảm**, nên chỉ thu trong môi trường an toàn, giới hạn thời gian lưu.

### 7.2. Kiểm tra truststore và signed artifact

Để xem trust anchors mặc định mà `keytool` tìm được:

```bash
keytool -list -cacerts
```

Có thể cần nhập mật khẩu keystore khi CLI yêu cầu. **Không đưa password vào command history, CI logs hoặc source code**; lưu qua secret manager/cơ chế được phê duyệt.

Với một JAR được ký đúng chuẩn:

```bash
jarsigner -verify -verbose -certs signed-app.jar
```

JDK 24 có thêm cảnh báo khi signature file nhắc đến entries không còn có mặt. **Không xem “có signature files” đồng nghĩa code integrity chắc chắn đạt**: phải xem trạng thái verify, thuật toán bị disable, certificate validity và policy của tổ chức.

**Không biến việc truststore thiếu CA thành lý do tắt chứng thực TLS**, thay TrustManager thành “trust all” hoặc bỏ hostname verification. Hướng giải quyết là cập nhật CA/certificate chain, truststore đúng và kiểm thử theo peer thực.

## 8. Thay đổi phiên bản sau Java 24 cần nhận biết

| Chủ đề | Java 24 | Java 25–27 / triển khai mới |
|---|---|---|
| ML-KEM | SunJCE hỗ trợ các ML-KEM parameter sets (JEP 496) | Còn được hỗ trợ; kiểm tra provider, encoded key và chính sách |
| ML-DSA | SUN hỗ trợ các bộ tham số ML-DSA (JEP 497) | Còn được hỗ trợ; PKIX/JWS/HSM phụ thuộc implementation/protocol |
| `javax.crypto.KDF` | **Preview** (JEP 478) | **Final từ Java 25** (JEP 510) |
| Hybrid ML-KEM + ECDHE trong TLS 1.3 | **Không tự có chỉ nhờ JEP 496** | **JDK 27 JEP 527** hỗ trợ hybrid TLS qua SunJSSE khi hai peer hỗ trợ |
| `java.security` include | Bổ sung ở Java 24 | Tiếp tục có, cần kiểm soát file/provenance |
| `TLS_RSA_*` | Bị disable mặc định | Vẫn cần đánh giá restrictions theo JDK/build mới; không mở lại để khắc phục lỗi |
| Security Manager | Vô hiệu vĩnh viễn (JEP 486) | Không dùng Java Security Manager làm sandbox |
| CA roots và constraints | Theo JDK 24/update build | **Có thể đổi trong từng security update**; phải diff effective config |

**Ví dụ thay đổi về encoding:** Một số update releases sau JDK 24 bổ sung các kiểu mã hóa private key ML-KEM/ML-DSA tương thích RFC mới. Vì vậy **không giả định `PrivateKey.getEncoded()` có độ dài bất biến qua các JDK/provider**, hoặc lấy việc tạo key pair thành công làm bằng chứng các thư viện khác có thể import/export key. Khi migrate, dùng test vectors, PKIX/PKCS#8/X.509 và key formats được giao thức/vendored implementation công bố.

**JEP 527 là hỗ trợ trao đổi khóa**, không phải tự động thay tất cả chữ ký TLS bằng ML-DSA; cũng không chứng minh peer hoặc middlebox sẽ đàm phán hybrid khi chỉ biết client có JDK 27. Xem named group **được chọn thực tế** trong TLS handshake và policy của cả hai phía.

## 9. Chương trình Java 24: kiểm kê thuật toán và provider đang hoạt động

Tạo file **`SecurityCatalog24.java`**. Ví dụ dùng **API chuẩn có sẵn** trong JDK 24; không import `javax.crypto.KDF` preview và không cần `--enable-preview`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.Set;
import java.util.TreeSet;

import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class SecurityCatalog24 {

    private static void printProperty(String name) {
        System.out.println(name + " = " + Security.getProperty(name));
    }

    private static void printService(String type, String algorithm) {
        System.out.print(type + "." + algorithm + ": ");
        boolean found = false;

        for (Provider p : Security.getProviders()) {
            Provider.Service service = p.getService(type, algorithm);
            if (service != null) {
                if (found) System.out.print(", ");
                System.out.print(p.getName());
                found = true;
            }
        }
        if (!found) System.out.print("<not advertised>");
        System.out.println();
    }

    private static void printAlgorithms(String type) {
        Set<String> algorithms = new TreeSet<>(
                String.CASE_INSENSITIVE_ORDER);
        algorithms.addAll(Security.getAlgorithms(type));

        System.out.println(type + " algorithm names: "
                + algorithms.size());
        int printed = 0;
        for (String name : algorithms) {
            if (printed == 12) break; // output dễ đọc, không phải toàn bộ.
            System.out.println("  " + name);
            printed++;
        }
        if (algorithms.size() > printed) {
            System.out.println("  ... (more names omitted)");
        }
    }

    private static void probeEngines() {
        try {
            Signature sig = Signature.getInstance("ML-DSA");
            System.out.println("ML-DSA Signature provider: "
                    + sig.getProvider().getName());

            KeyPairGenerator gen =
                    KeyPairGenerator.getInstance("ML-DSA");
            gen.initialize(NamedParameterSpec.ML_DSA_65);
            KeyPair keys = gen.generateKeyPair();

            byte[] message = "provider-smoke-test"
                    .getBytes(StandardCharsets.UTF_8);
            sig.initSign(keys.getPrivate());
            sig.update(message);
            byte[] signature = sig.sign();

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(keys.getPublic());
            verifier.update(message);
            boolean valid = verifier.verify(signature);
            System.out.println("ML-DSA sign/verify: " + valid
                    + "; signature bytes: " + signature.length);
            if (!valid) {
                throw new IllegalStateException(
                        "ML-DSA verification failed");
            }
        } catch (GeneralSecurityException ex) {
            System.out.println("ML-DSA unavailable or unusable: "
                    + ex.getClass().getSimpleName()
                    + " / " + ex.getMessage());
        }

        try {
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("ML-KEM");
            generator.initialize(NamedParameterSpec.ML_KEM_768);
            KeyPair receiver = generator.generateKeyPair();

            KEM kem = KEM.getInstance("ML-KEM");
            KEM.Encapsulator sender =
                    kem.newEncapsulator(receiver.getPublic());
            KEM.Encapsulated encapsulated = sender.encapsulate();
            KEM.Decapsulator recipient =
                    kem.newDecapsulator(receiver.getPrivate());

            byte[] encapsulation = encapsulated.encapsulation();
            boolean same = java.security.MessageDigest.isEqual(
                    encapsulated.key().getEncoded(),
                    recipient.decapsulate(encapsulation).getEncoded());

            System.out.println("ML-KEM encapsulator provider: "
                    + sender.providerName());
            System.out.println("ML-KEM encapsulation bytes: "
                    + encapsulation.length
                    + "; shared secret matches: " + same);
            if (!same) {
                throw new IllegalStateException(
                        "ML-KEM shared secrets differ");
            }
            // Tuyệt đối không in hoặc log shared secret/private key.
        } catch (GeneralSecurityException ex) {
            System.out.println("ML-KEM unavailable or unusable: "
                    + ex.getClass().getSimpleName()
                    + " / " + ex.getMessage());
        }

        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            System.out.println("AES-GCM Cipher provider: "
                    + cipher.getProvider().getName());
        } catch (GeneralSecurityException ex) {
            System.out.println("AES-GCM unavailable: "
                    + ex.getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("Java version: " + Runtime.version());
        System.out.println("Vendor: " + System.getProperty("java.vendor"));
        System.out.println("Java home: " + System.getProperty("java.home"));

        System.out.println("\n== Provider order ==");
        for (Provider p : Security.getProviders()) {
            System.out.println(p.getName() + " "
                    + p.getVersionStr() + " : " + p.getInfo());
        }

        System.out.println("\n== Services ==");
        printService("Signature", "ML-DSA");
        printService("KeyPairGenerator", "ML-KEM");
        printService("KEM", "ML-KEM");
        printService("Cipher", "AES"); // Base algorithm.

        System.out.println("\n== Partial algorithm names ==");
        printAlgorithms("Signature");
        printAlgorithms("KEM");
        printAlgorithms("Cipher");

        System.out.println("\n== Security properties ==");
        printProperty("jdk.tls.disabledAlgorithms");
        printProperty("jdk.certpath.disabledAlgorithms");
        printProperty("jdk.jar.disabledAlgorithms");
        printProperty("keystore.type");

        System.out.println("\n== Crypto operation probes ==");
        probeEngines();

        System.out.println("\n== Default TLS context ==");
        SSLContext context = SSLContext.getDefault();
        SSLParameters defaults = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();
        System.out.println("Enabled protocols: "
                + Arrays.toString(defaults.getProtocols()));
        System.out.println("Supported protocols: "
                + Arrays.toString(supported.getProtocols()));
        System.out.println("Enabled suite count: "
                + defaults.getCipherSuites().length);
        System.out.println("Supported suite count: "
                + supported.getCipherSuites().length);
    }
}
```

### Biên dịch và chạy

```bash
java --version
javac --version
javac SecurityCatalog24.java
java SecurityCatalog24
```

**Không cần preview**, không cần dependency bên ngoài cho một bản JDK 24 tiêu chuẩn có đủ crypto providers. Một custom runtime hoặc JDK provider khác có thể không hỗ trợ ML-KEM/ML-DSA; ví dụ in kết quả **unavailable** thay vì giả định tất cả vendor đều có. Phần `SSLContext.getDefault()` có thể thất bại nếu runtime đã bị cấu hình mất provider TLS cần thiết; đó là vấn đề cần điều tra.

### Đọc output đúng cách

- **Provider order:** liệt kê theo **cấu hình runtime**. Không mặc định SUN ở vị trí số 1 hay SunPKCS11 luôn sẵn sàng trong mọi môi trường.
- **Service names:** `Provider.getService("Cipher", "AES")` kiểm tra base algorithm; một transformation cụ thể như `AES/GCM/NoPadding` còn được kiểm tra bằng `Cipher.getInstance(...)`.
- **Algorithm listing:** chỉ in tối đa 12 tên mỗi engine để tránh output quá dài; **không phải danh sách đầy đủ**. Muốn kiểm kê toàn bộ, bỏ giới hạn và lưu artifacts có kiểm soát.
- **ML-DSA probe:** vừa tạo engine **vừa ký/xác minh bytes**, tốt hơn chỉ xem registry.
- **ML-KEM probe:** `KEM.getInstance` có thể trì hoãn chọn implementation; `KEM.Encapsulator.providerName()` phản ánh provider được dùng khi tạo encapsulator với key cụ thể. Bài test không xuất shared secret ra logs.
- **TLS supported và enabled:** chỉ cho biết **cấu hình context**, không chứng minh server đã chấp nhận giao thức/suite. Cần thử handshake end-to-end.
- **Không ghi giá trị output mẫu cố định**: số provider/algorithms, thứ tự và constraints có thể khác ngay giữa hai patch-level builds của cùng JDK.

**Giới hạn của ví dụ:** KEM test dùng `SecretKey.getEncoded()` để so hai shared secrets trên provider software. Một HSM có non-exportable keys có thể không cho xuất; khi dùng HSM cần test bằng operation có thể thực hiện trong provider (derive/MAC/encrypt), **không ép xuất secret keys** để so trực tiếp.

## 10. Bảng kiểm tra tương thích theo tình huống

| Tình huống | Dấu hiệu | Điều cần xác minh | Hướng xử lý được khuyến nghị |
|---|---|---|---|
| **TLS peer cũ chỉ có `TLS_RSA_*`** | `SSLHandshakeException`, `handshake_failure` | ClientHello/ServerHello, server ciphers, `jdk.tls.disabledAlgorithms` | Nâng cấu hình server để có ECDHE/TLS 1.3; không mở static-RSA như giải pháp lâu dài |
| **TLSv1/TLSv1.1 peer** | `protocol_version`, `no appropriate protocol` | Enabled vs supported protocols và disabled policies | Nâng giao thức sang TLS 1.2/1.3 |
| **Certificate chain cũ** | CertPath validation failed, key-size hoặc signature algorithm constrained | `jdk.certpath.disabledAlgorithms`, chain, truststore | Đổi chứng thư/CA/thuật toán phù hợp; không dùng TrustManager tin tất cả |
| **Signed JAR** | `jarsigner -verify` cảnh báo entry, signature yếu | `jdk.jar.disabledAlgorithms`, validity, integrity của JAR | Re-sign/đóng gói lại từ source đáng tin |
| **ML-KEM engine** | `NoSuchAlgorithmException` hoặc `InvalidKeyException` | SunJCE/provider, key format, ML-KEM parameter set | Dùng JDK/provider hỗ trợ, chọn parameter set đúng |
| **ML-DSA signature** | `NoSuchAlgorithmException` hoặc verify false | SUN/provider, signed bytes, public key và parameter set | Test signing/verifying thực, kiểm chứng identity của public key |
| **HSM/PKCS#11** | Provider có tên nhưng sign/cipher fail | Native token, slot login, mechanisms, AES-CTS variant | Cập nhật provider config/vendor driver; thử operation thực |
| **KDF API** | Compile thiếu class/preview warning trên JDK 24 | API preview JEP 478 và flags | Chuyển sang API chuẩn từ JDK 25 hoặc cách derive được hỗ trợ |
| **Security Manager dependency** | JVM error khi bật `java.security.manager` | JEP 486, startup flags, dependency cũ | Bỏ Security Manager, chuyển sandbox/least privilege sang OS/container |
| **Custom `jlink` runtime** | Full JDK chạy nhưng image lỗi crypto | Module/provider bị loại (`jdk.crypto.ec`, `jdk.crypto.cryptoki`, ...) | Bổ sung module/providing service, relink và thử lại |
| **Truststore khác trong container** | Local TLS thành công, production thất bại | `java.home`, `cacerts`, environment-specific truststore | Chốt truststore/cert chain, so SHA-256 và version |
| **JDK 27 hybrid TLS** | Hỗ trợ ML-KEM nhưng kết nối vẫn dùng X25519 thuần | JEP 527, named groups, peer/proxy TLS version | Xem selected group trong handshake, không suy từ API có sẵn |

### Ví dụ chẩn đoán TLS có phương pháp

```text
1. java --version, full build/vendor
2. -XshowSettings:security:tls/properties
3. SSLContext enabled vs supported
4. Chạy handshake với peer đích, bật debug tạm thời
5. Xem negotiated protocol + cipher suite + certificate chain
6. Kiểm tra constraints / truststore / client auth
7. Nâng peer/CA/config hợp lệ, chạy integration test
8. Chốt artifact và rollback plan
```

Trong TLS 1.3, tên suite như `TLS_AES_128_GCM_SHA256` **không cho biết** named group sử dụng để key exchange. Nếu muốn xác nhận hybrid PQC JDK 27, phải đọc **named group được chọn**, không chỉ cipher suite.

## 11. Checklist nâng cấp bảo mật JDK 24 → JDK được hỗ trợ

1. **Chốt runtime thực tế.** Lưu `java --version`, vendor/build, OS/CPU, command line, `java.home` và module list nếu dùng `jlink`.
2. **Xuất kiểm kê.** Ghi `-XshowSettings:security:properties`, `:providers`, `:tls` và output Java provider probe; không lưu secrets vào logs.
3. **Diff security config có chú giải.** So providers, ưu tiên, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.jar.disabledAlgorithms`, truststore, property include và patches.
4. **Đánh giá cryptography.** Kiểm tra `Signature`, `Cipher`, `KEM`, `KeyAgreement`, `KeyFactory` trên **key thật theo policy**; chọn ML-KEM/ML-DSA parameter set tường minh khi áp dụng.
5. **Kiểm thử TLS 1.2/1.3.** Kết nối tới mọi upstream/downstream quan trọng, mTLS, hostname validation, certificate revocation khi dùng, cipher suites và named groups.
6. **Kiểm tra provider HSM.** Phân biệt provider hiện diện, service registration, token login, key import/export, operation thực tế và FIPS/CMVP validation.
7. **Bỏ dependency Security Manager.** Không dùng `-Djava.security.manager=allow` hoặc `java.policy` như sandbox từ Java 24.
8. **Không hạ cấp policy để chữa handshake.** Tránh bật lại `TLS_RSA_*`, TLS 1.0/1.1, thuật toán bị cấm trừ khi chính sách chính thức yêu cầu ngoại lệ có giới hạn và biện pháp giảm rủi ro; hướng mặc định là nâng peer.
9. **Kiểm tra signed artifact.** `jarsigner -verify`, provenance/SBOM, CA trust, disable algorithms, checksum trước triển khai.
10. **Kiểm thử integration + canary.** So tỉ lệ lỗi TLS, certificate path, latency, CPU khi handshake, mức tải peak, lỗi signature/KEM; có rollback JDK/config và plan cập nhật bản vá.

**Với AOT/custom runtime image:** security providers và policy cần nằm trong artifact được kiểm thử. Một runtime image đã đóng gói không tự nhận bản vá của JDK trên host; phải **relink + test + redeploy** khi JDK được vá.

**Với code dùng virtual threads:** số connections đồng thời cao làm yêu cầu kiểm thử TLS handshake/session resumption/proxy tải thực quan trọng hơn; nhưng không có security property “chỉ dành cho virtual threads” được tự động bật chỉ vì sử dụng virtual threads.

## 12. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Có `KEM` service nghĩa là TLS tự bật ML-KEM.” | KEM primitive khác JSSE handshake. JDK 27 JEP 527 mới có hỗ trợ hybrid TLS; vẫn phụ thuộc peer. |
| “ML-DSA và ML-KEM có cùng chức năng.” | ML-DSA là **signature**, ML-KEM là **key encapsulation**. |
| “Dùng `KDF` trực tiếp trên JDK 24 không cần preview.” | API KDF ở JDK 24 còn **preview**, JDK 25 mới final. |
| “Algorithm có trong `getAlgorithms()` thì luôn được dùng trong TLS.” | TLS có JSSE constraints, peer support, certificate validation và negotiation. |
| “Supported protocols nghĩa là enabled.” | **Không**; JDK có thể nhận biết TLSv1 nhưng policy chặn. |
| “Cấm `TLS_RSA_*` đồng nghĩa cấm mọi RSA certificate.” | Chỉ nhắm các suites static RSA key exchange. RSA signatures/certificates còn chịu quy tắc riêng. |
| “Bật lại TLS_RSA là cách sửa lỗi tốt.” | Không; nên nâng peer sang ECDHE/TLS 1.3 và giữ forward secrecy. |
| “`System.getProperty` đọc được mọi security property.” | Dùng `Security.getProperty` cho các security constraints. |
| “Set lại Security property sau khi tạo SSLContext luôn có hiệu lực.” | Không được đảm bảo; một số giá trị có thể được cache sớm. |
| “`-Djava.security.properties==file` chỉ ghi đè một key.” | **Hai dấu bằng** thay thế master file, có thể loại bỏ provider/policy quan trọng. |
| “`getInstance` thành công chứng minh mọi khóa/HSM dùng được.” | Phải `initSign`/`sign` hoặc encapsulate/cipher thực trên provider/key mục tiêu. |
| “Java 24 vẫn dùng Security Manager để sandbox plugin.” | **Sai**: bị vô hiệu vĩnh viễn từ JDK 24. |
| “JDK 24 ML-KEM đã cấp FIPS 140 validation.” | Tuân thủ **thuật toán FIPS 203** không đồng nghĩa provider/HSM có **chứng nhận FIPS 140**. |
| “JDK bản vá mới không ảnh hưởng security config.” | CA roots, disabled algorithms, providers và protocol behavior có thể đổi trong update releases. |
| “`jlink` tạo image nhỏ thì chắc vẫn có đủ crypto providers.” | Có thể thiếu module/service; phải kiểm tra trên **image/bin/java**. |

## 13. Bài tập và tiêu chí hoàn thành

### Bài tập

1. Chạy `java -XshowSettings:security:providers -version`, ghi thứ tự providers trong **JDK đang dùng**; tại sao không nên lấy thứ tự Oracle docs làm giả định cho mọi vendor?
2. Với `SecurityCatalog24`, in các service `Signature.ML-DSA`, `KEM.ML-KEM` và `Cipher.AES` đang có. Phân biệt service listing với kết quả ký/encapsulate thực.
3. So output `Security.getProperty("jdk.tls.disabledAlgorithms")` và `System.getProperty("jdk.tls.disabledAlgorithms")`. Vì sao có thể khác nhau?
4. Tìm `TLS_RSA_*` trong các constraints JDK 24. Tại sao việc này **không cấm** `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` chỉ vì có chữ RSA?
5. Trong một test TLS, `getSupportedSSLParameters()` còn liệt kê TLS 1.0 nhưng `getDefaultSSLParameters()` không. Diễn giải supported/disabled/negotiated.
6. Cho một ứng dụng cũ dùng `-Djava.security.manager=allow` để sandbox, nêu lỗi Java 24 và phương án isolation thay thế.
7. Trong CI, cần bổ sung provider PKCS#11 cho HSM. Tại sao tên `SunPKCS11` xuất hiện vẫn chưa đủ để xác nhận thuật toán có thể ký được?
8. Dùng JDK 25+ và JDK 24 đối chiếu API `javax.crypto.KDF`. Phiên bản nào cần preview? Phiên bản nào đã final?
9. Hai microservices nâng JDK khác nhau, một phía bị `SSLHandshakeException`. Lập checklist gồm version/build, TLS debug, security constraints, cert chain, provider và peer.
10. Trên JDK 27 có peer tương thích, kiểm tra hybrid named group của TLS 1.3. Vì sao `TLS_AES_128_GCM_SHA256` không nói lên có ML-KEM hay không?

### Checklist hoàn thành

- [ ] Đọc đúng `java --version` và `-XshowSettings:security:properties|providers|tls`.
- [ ] Dùng `Security.getProviders()`, `Provider.getService()` và `Security.getAlgorithms()`.
- [ ] Phân biệt engine/provider support, security policy, supported/enabled và TLS negotiated.
- [ ] Biết `SUN` hỗ trợ ML-DSA, `SunJCE` hỗ trợ ML-KEM từ JDK 24 trong Oracle/OpenJDK build phù hợp.
- [ ] Biết KDF API **preview JDK 24** nhưng **final JDK 25**.
- [ ] Biết `security.provider.n`, `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `jdk.jar.disabledAlgorithms`.
- [ ] Hiểu cách include security-property files và khác biệt single/double equals khi chỉ định overlay.
- [ ] Hiểu `TLS_RSA_*` bị disable mặc định trong JDK 24, khác RSA certificates và ECDHE_RSA suites.
- [ ] Biết Security Manager bị vô hiệu vĩnh viễn từ JDK 24.
- [ ] Không sử dụng một số giá trị provider/algorithm/security property hardcode từ JDK cũ làm chuẩn chung.
- [ ] Biết JDK 27 JEP 527 hỗ trợ hybrid TLS nhưng phải xác minh negotiated group.
- [ ] Có integration tests cho TLS/certpath/signed JAR/HSM, ghi vendor/full build và rollback.

## 14. Tài liệu chính thức và còn hiệu lực

1. [Oracle JDK 24 — The Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html) — đường dẫn file, provider priority, includes, overlays, debug.
2. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — bảng SUN, SunJCE, SunJSSE, SunPKCS11, ML-KEM và ML-DSA.
3. [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — thay đổi ở JDK 24 về include, TLS patterns, PKCS#11, tickets và RSASSA-PSS names.
4. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — `TLS_RSA_*`, Security Manager, TLS tickets, SunPKCS11, signed JAR.
5. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — JEP 496/497, JEP 478 và các cập nhật bảo mật.
6. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496) — triển khai ML-KEM trong JDK 24.
7. [OpenJDK — JEP 497: ML-DSA](https://openjdk.org/jeps/497) — triển khai ML-DSA trong JDK 24.
8. [OpenJDK — JEP 478: KDF API (Preview)](https://openjdk.org/jeps/478) và [JEP 510: KDF API](https://openjdk.org/jeps/510) — preview vs chuẩn.
9. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — sandbox Security Manager không còn được bật.
10. [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — supported/enabled TLS, restrictions, certificates.
11. [Oracle JDK 24 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/24/security/troubleshooting-security.html) — `-XshowSettings:security` và debug.
12. [Oracle JDK 24 — Java Security API `Security`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Security.html) — provider registry, algorithm listing và security properties.
13. [Oracle JDK 24 — Java API `Provider`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Provider.html) — service registry và provider descriptions.
14. [Oracle JDK 24 — Java API `KEM`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — provider selection theo key ở encapsulator/decapsulator.
15. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — hybrid TLS trong JDK 27.
16. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — đối chiếu hybrid groups và TLS security trên JDK mới.
