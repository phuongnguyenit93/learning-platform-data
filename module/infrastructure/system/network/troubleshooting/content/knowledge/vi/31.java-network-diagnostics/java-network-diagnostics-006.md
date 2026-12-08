# Chẩn đoán SSLHandshakeException và lỗi đường dẫn chứng thư PKIX

Ứng dụng Java `checkout` gọi `https://payments.internal.example/api/health`. `curl` từ máy vận hành trả HTTP 200, nhưng Java application báo:

```text
javax.net.ssl.SSLHandshakeException:
 PKIX path building failed:
 sun.security.provider.certpath.SunCertPathBuilderException:
 unable to find valid certification path to requested target
```

Kết luận “VPN lỗi” hoặc “chỉ cần import certificate” là quá sớm. Java có thể đã qua DNS, TCP, TLS ClientHello và nhận được server certificates, nhưng không dựng được **certificate path** tin cậy trong runtime của ứng dụng. Host `curl` có thể dùng CA store khác, server thiếu intermediate, Java chạy JDK khác hoặc một TLS interception proxy thay chứng thư. Điều tra đúng đòi hỏi chứng minh **peer/SNI, chain server đưa ra, truststore hiệu lực và lỗi sâu nhất trong exception** trước khi thay đổi.

Bài thuộc chương **Ứng dụng Java**, module **NETWORK_TROUBLESHOOTING**: rèn quy trình từ triệu chứng/phạm vi đến DNS, IP, routing, TCP, TLS, HTTP; sử dụng Java exception, JSSE logs, chứng thư X.509, packet và server/proxy logs để khoanh nguyên nhân **thay vì chỉnh cấu hình theo phỏng đoán**.

> **An toàn:** Tất cả hostname/IP, chứng thư và log trong bài là ví dụ. Chỉ điều tra hệ thống có quyền. **Không** sửa bằng `TrustManager` tin mọi cert, `HostnameVerifier` luôn true, `curl -k`, `verify=false`, xóa disabledAlgorithms, tắt mTLS hay import mọi cert nhìn thấy. JSSE debug, JVM properties, truststore files, certificate identities và handshake traces có thể tiết lộ thông tin nhạy cảm; dùng cửa sổ ngắn, redact và không dump passwords, private keys, tokens vào ticket. Thay trust anchors/certificates hay restart JVM phải có phê duyệt của chủ sở hữu bảo mật (security owner) và rollback.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Đọc causal chain từ `SSLHandshakeException` tới `ValidatorException`, `CertPathBuilderException`, `CertPathValidatorException` và phân biệt lỗi trust với lỗi hostname, protocol, cipher và mTLS.
2. Giải thích leaf/intermediate/root CA, trust anchor, issuer/subject, AKI/SKI, Basic Constraints, Key Usage, EKU, SAN và chữ ký X.509.
3. Phân biệt chain server gửi trong TLS với CA mà JVM tin, hiểu root CA thường **không bắt buộc** server gửi.
4. Tìm đúng JDK/JRE và effective truststore/SSLContext của process (không dùng nhầm Java/`cacerts` ở host).
5. Kiểm DNS, proxy, actual IP, SNI/Host, hostname SAN và path TLS termination.
6. Thu certificate chain bằng `keytool`/`openssl`; hiểu thành công OpenSSL/browser không tự có nghĩa Java trust path hợp lệ.
7. Sử dụng `javax.net.debug=ssl,handshake,trustmanager` và `java.security.debug=certpath` có kiểm soát, phân tích log chứng thư và trust anchor.
8. Nhận diện missing intermediate, private CA, cert expired/not yet valid, name constraints, algorithm disabled, truststore override hoặc revocation.
9. Phân biệt server certificate validation (client kiểm server) với client-certificate authentication (server kiểm client trong mTLS).
10. Chứng minh nguyên nhân bằng read-only experiments và biên bản có bằng chứng, mức chắc chắn, owner và validation sau thay đổi được duyệt.

## 2. TLS failure thuộc lớp nào trong NETWORK_TROUBLESHOOTING?

```mermaid
flowchart TD
  A["Java gọi https endpoint"] --> B{"DNS trả địa chỉ?"}
  B -->|Không| C["UnknownHost / DNS"]
  B -->|Có| D{"TCP kết nối peer?"}
  D -->|Không| E["ConnectException / route / firewall"]
  D -->|Có| F{"TLS handshake và cert verification?"}
  F -->|Không| G["PKIX / SAN / SNI / cipher / mTLS"]
  F -->|Có| H{"HTTP / gRPC kết quả?"}
  H -->|Không| I["HTTP timeout / proxy / app"]
  H -->|Có| J["Status/trailers, backend request ID"]
```

**`SSLHandshakeException` không giống TCP connect timeout.** Một trường hợp PKIX điển hình xảy ra sau khi đã thiết lập TCP và nhận certificate chain; tuy nhiên các exception TLS khác có thể xuất hiện sau EOF/RST hoặc alert, phải nhìn root cause. `HTTP 503` thường là HTTP response do app/proxy tạo sau khi có HTTP layer; chưa thể quy cho PKIX.

| Lỗi chính | Điều tra ưu tiên | Không suy vội |
| --- | --- | --- |
| `UnknownHostException` | Resolver, search domains, A/AAAA, proxy DNS | Server certificate |
| `ConnectException: Connection refused` | SYN/RST, port/listener, firewall | Truststore |
| `SocketTimeoutException: connect timed out` | TCP/route/NAT/ACL | Cert expired |
| `SSLHandshakeException: PKIX path building failed` | Server chain, JVM trust, cert constraints | DNS hoàn toàn lỗi |
| `SSLHandshakeException: No subject alternative DNS name matching ...` | Hostname/SAN/SNI | Thiếu root CA |
| `SSLHandshakeException: Received fatal alert: bad_certificate` | Server từ chối cert client hoặc peer policy | Chắc chắn server leaf thiếu CA |
| `SSLHandshakeException: handshake_failure` | Version, ciphers, signature, SNI/mTLS/filter | Tất cả handshake_failure là PKIX |
| `CertificateExpiredException` | Cert validity/clock | Cần disable verification |
| `SSLProtocolException` | TLS protocol/record/alert | Chắc chắn firewall |
| HTTP 403/502/504 | Response origin, proxy/backend, trace | Mọi HTTP error do TLS |

Trong Spring, Reactor, Apache/Netty/gRPC, TLS exceptions có thể được bọc trong `ResourceAccessException`, `WebClientRequestException`, `SSLException`, `CompletionException`. Đọc **toàn bộ causal chain đã redact** thay vì chỉ lỗi lớp ngoài.

## 3. Đọc stack trace PKIX từ ngoài vào trong

```text
org.springframework.web.client.ResourceAccessException:
  I/O error on GET request for ...
Caused by: javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
Caused by: sun.security.validator.ValidatorException:
  PKIX path building failed
Caused by: sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
```

Đây là stack trace **minh họa**, thứ tự/các wrappers khác nhau theo JDK và HTTP library. Ý nghĩa thường là **Java không tìm được một path hợp lệ từ certificate leaf tới trust anchor được công nhận**, không tự khẳng định CA root bị thiếu. Intermediate mất, truststore nhầm, algorithm constraints, certificate policy hoặc peer khác dự kiến đều có thể dẫn đến lỗi.

### 3.1. Path building và path validation khác nhau

**CertPathBuilder** tìm chuỗi issuer certificates tới trust anchor phù hợp. **CertPathValidator** kiểm chain đã có theo signatures, validity, Basic Constraints, Key Usage, name constraints, algorithm restrictions và các điều kiện được bật như revocation. Các lỗi điển hình:

- `SunCertPathBuilderException: unable to find valid certification path to requested target` — không dựng được path thỏa policy.
- `CertPathValidatorException: Path does not chain with any of the trust anchors` — chain không kết nối trust anchor thích hợp.
- `CertPathValidatorException: Algorithm constraints check failed` — thuật toán/khóa bị policy cấm.
- `CertificateExpiredException`/`CertificateNotYetValidException` — validity theo đồng hồ đang dùng.
- `CertPathValidatorException: Certificate has been revoked` hoặc `UNDETERMINED_REVOCATION_STATUS` — nếu revocation checking thực sự bật/đang được dùng.

Tên exception/reason và vị trí wrap **không ổn định giữa providers/JDK versions**; báo cáo nên dựa trên message, certs, debug và cấu hình đã đối chiếu.

## 4. X.509 trust chain: leaf, intermediate, root

```mermaid
flowchart TD
  L["Leaf HTTPS server<br/>SAN payments.internal.example"]
  I["Intermediate CA<br/>CA=true, keyCertSign"]
  R["Root CA<br/>JVM trust anchor"]
  L -->|"Issuer and signature"| I
  I -->|"Issuer and signature"| R
```

Server thường gửi **leaf và các intermediate** cần thiết, không nhất thiết gửi root. Trust anchor được JVM cài/cho phép theo policy, và có thể không nằm trong TLS handshake. `root không xuất hiện trong -showcerts` **không tự là lỗi**.

| X.509 field | Vì sao cần xem |
| --- | --- |
| `Subject` và `Issuer` | Gợi ý đường cấp, nhưng tên giống nhau chưa đủ chứng minh chữ ký |
| `SKI` và `AKI` | Hỗ trợ ghép đúng key khi CA rotate/cross-sign |
| `notBefore`/`notAfter` | Cert validity so với clock của client |
| `subjectAltName` (Subject Alternative Name, SAN) | Tên DNS/IP hợp lệ cho hostname verification |
| Basic Constraints | Intermediate phải được phép ký, `CA=true` và pathLen |
| Key Usage | CA cần `keyCertSign`; leaf cần usage phù hợp loại TLS handshake |
| Extended Key Usage | Server leaf thường cần `serverAuth`, client cert `clientAuth` nếu EKU giới hạn |
| Signature/public key | Phải thỏa JDK algorithm restrictions |
| Name Constraints | CA có thể giới hạn tên được ký |
| AIA/CRL Distribution Points | Chỉ dẫn issuer/revocation; khả năng fetch khác provider/config |

**Chứng thư self-signed** không tự tạo trust. Việc client tin một self-signed leaf chỉ đúng nếu policy xác định nó là trust anchor/pin một cách hợp lệ — không tự import leaf từ endpoint không xác minh.

## 5. Vì sao server chain và truststore Java là hai tập khác?

Một server có thể gửi leaf/intermediate chain chính xác nhưng **corporate root CA chưa nằm trong Java truststore**. Ngược lại root CA đã được Java tin nhưng server thiếu **intermediate** khiến builder không tìm đường tới root. Browser/OS thành công vì có cached intermediate hoặc trust settings khác, còn Java fail.

Các giả thuyết thường gặp:

1. Server gửi **chỉ leaf**, thiếu intermediate.
2. Server gửi **intermediate cũ hoặc sai** sau CA migration/cross-sign.
3. Private root/CA được cấp phép nhưng **chưa import vào truststore đúng JVM**.
4. Java kết nối tới TLS inspection proxy thay vì origin; proxy dùng enterprise CA riêng.
5. Ứng dụng override truststore, trỏ file không tồn tại/loại store sai hoặc SSLContext custom.
6. Certificate path có yếu tố không hợp lệ: expiry, CA constraints, signature algorithm hay name constraints.
7. SNI/Host khác khiến server chọn một **virtual-host certificate chain khác**.
8. TLS terminator có nhiều replicas, mỗi node đưa ra chain khác hoặc đang rollout.
9. Java có security provider/policy khác OpenSSL/OS nên một alternate path được xử lý khác.
10. Truststore đúng đã cập nhật nhưng **JVM đang sống** vẫn dùng TrustManager/SSLContext tạo từ trước.

**Phân biệt sửa chữa:** nếu **server thiếu intermediate**, chủ sở hữu server/gateway nên phục vụ **full intermediate chain đúng**; nếu doanh nghiệp cần tin private PKI, security owner chọn trust anchors và phân phối theo policy. Đừng nhập mọi leaf vào tất cả `cacerts` để che lỗi và mở rộng trust không kiểm soát.

## 6. Truststore và keystore: client kiểm server khác server kiểm client

| Vật chứa | Nội dung thường gặp | Vai trò |
| --- | --- | --- |
| Truststore | `trustedCertEntry`/CA trust anchors | Java client kiểm server, hoặc server kiểm client trong mTLS |
| Keystore/identity store | Private key và cert chain `PrivateKeyEntry` | Server trình server cert; client trình client cert khi mTLS |
| Server-sent chain | Leaf + intermediate(s) trong TLS handshake | Peer dùng để xây path |
| OS CA store | Root CAs hệ điều hành | Browser/curl tùy backend; Java không nhất thiết dùng |
| Custom SSLContext | KeyManagers, TrustManagers, providers tùy app | Có thể override JVM default |

Một JKS/PKCS12 file có thể có cả keys và trust entries; tên file `truststore.p12` không chứng minh app đã đọc đúng và file có trusted entries. **Lỗi Java client kiểm server PKIX** khác **server từ chối chứng thư Java client trong mTLS**. Cả hai có thể biểu hiện `SSLHandshakeException` trên ứng dụng client, nhưng **phải xác nhận peer nào báo lỗi**.

## 7. Đúng Java runtime và process đang chạy

`JAVA_HOME` của shell không nhất thiết là Java binary mà microservice đã khởi động. Container, app server, build JDK, image JRE, native SSL provider và custom SSLContext có thể khác.

**Ghi:**
 
- Source container/Pod, node, process PID/UID, service revision và thời điểm.
- JDK vendor/version/build, runtime `java.home`/`java.security` file.
- HTTP library/SSL provider: SunJSSE, Netty JDK/OpenSSL, Apache/OkHttp/JDK HttpClient, Spring WebClient/Reactor, gRPC.
- Effective `javax.net.ssl.trustStore`/`trustStoreType` hoặc app-configured trust manager.
- Proxy variables, SNI, actual peer IP, URL host, TLS version.
- Thời điểm SSLContext được tạo và certificate/truststore đã được reload hay chưa.

### 7.1. Các lệnh đọc và giới hạn

```bash
# Chỉ trong đúng host/container được phép:
java -version
java -XshowSettings:properties -version
readlink -f /proc/<pid>/exe
```

`-XshowSettings:properties` hoặc `jcmd <pid> VM.system_properties` có thể in system properties chứa **secrets** (ví dụ passwords/API tokens trong `-D...`). Không dump toàn bộ ra shared logs hoặc ticket; owner nên trích hẹp các trường `java.home`/JDK version/trustStore path đã redact. Nếu process không có `jcmd`/`keytool` trong minimal runtime image, đó không phải TLS failure; dùng metadata của deployment hoặc platform owner để xác minh.

## 8. JSSE default truststore và override

Với **SunJSSE tham chiếu** trong nhiều bản JDK, default trust resolution thường tìm:

1. Store được chỉ ra bởi `javax.net.ssl.trustStore` nếu default TrustManager dùng các system properties;
2. `jssecacerts` trong `java.home/lib/security` khi có;
3. `cacerts` của **đúng runtime Java**.

Hành vi chính xác phụ thuộc implementation/provider/JDK layout. Nếu `trustStore` trỏ path không tồn tại, đừng mặc định nó sẽ fallback đến `cacerts`: một số implementations tạo empty/invalid trust config. App dùng `SSLContext` hoặc HTTP client TrustManager riêng có thể **không dùng default system properties**.

| JVM property | Ý nghĩa hoặc cạm bẫy |
| --- | --- |
| `javax.net.ssl.trustStore` | File CA trust; phải là path hiệu lực trong process |
| `javax.net.ssl.trustStoreType` | `JKS`, `PKCS12` hoặc provider-specific |
| `javax.net.ssl.trustStoreProvider` | Provider đọc store nếu có |
| `javax.net.ssl.trustStorePassword` | Secret; không ghi vào command line/ticket |
| `javax.net.ssl.keyStore` | Identity private key/cert chain (mTLS) khi default KeyManager dùng |
| `javax.net.ssl.keyStoreType` | Type of key material store |
| `jdk.tls.client.protocols` | Protocol defaults trong JSSE client contexts phù hợp |
| `https.protocols` | Chỉ ảnh hưởng một số HTTPS stacks, không phải mọi lib |
| `jdk.tls.disabledAlgorithms` | TLS protocols/ciphers/keys bị JDK security policy từ chối |
| `jdk.certpath.disabledAlgorithms` | CertPath certificate algorithm/key constraints |

**`keytool -list -cacerts` trên host có thể xem sai store** vì keytool thuộc JDK khác. Kết quả phải được đối chiếu với actual JVM trust manager debug và app-level SSLContext.




## 9. Thu chain server thật sự gửi: keytool và OpenSSL

Trước tiên phải chứng minh **đúng peer thực** mà Java đã gọi: hostname/SNI, destination IP:port, proxy, mạng nguồn và thời gian. Nếu site/Pod dùng split DNS, LB nhiều replicas hoặc TLS inspection, chạy lệnh trên laptop có thể nhìn **một certificate khác**.

### 9.1. `keytool -printcert -sslserver`

```bash
# Chỉ từ đúng network namespace đã được phép:
keytool -printcert -sslserver payments.internal.example:443 -rfc
```

Lệnh cho biết certificate(s) mà kết nối quan sát thấy; `keytool` options/format tùy JDK. **In được chain không có nghĩa PKIX validation và hostname verification thành công cho ứng dụng.** Keytool này có thể khác Java runtime, proxy settings và TrustManager của service.

### 9.2. `openssl s_client` với SNI và hostname check

```bash
openssl s_client \
  -connect payments.internal.example:443 \
  -servername payments.internal.example \
  -showcerts -verify_return_error \
  -verify_hostname payments.internal.example </dev/null
```

`-servername` gửi TLS SNI, `-verify_hostname` kiểm hostname nếu OpenSSL version hỗ trợ, `-verify_return_error` khiến chain verification errors tác động đến quá trình kiểm thử. **OpenSSL thường dùng nguồn CA/trust policy của OpenSSL/OS, không phải tự nhiên là Java truststore**. Nếu app kết nối qua HTTPS proxy hoặc cùng FQDN nhưng IP khác, `s_client` trực tiếp chưa tương đương Java path.

Thêm `-CAfile approved-roots.pem` để kiểm theo CA root được cấp phép, ghi nguồn CA và version, nhưng **đừng dùng CA bundle tùy tiện** như một kết luận về Java. `-showcerts` cho biết những certs mà server gửi qua TLS, không đảm bảo tạo được full path hoặc certificate cuối là root.

### 9.3. Kiểm metadata một public certificate

```bash
# Khi đã được cung cấp file PEM chỉ chứa chứng thư public:
openssl x509 -in leaf.pem -noout -subject -issuer -dates -serial
openssl x509 -in leaf.pem -noout -text
keytool -printcert -file leaf.pem
```

Đọc SAN (DNS/IP), issuer/AKI, notBefore/notAfter, public key, Basic Constraints, Key Usage, EKU. Không sao chép raw private key files. Nếu trích PEM từ command output, phải cẩn thận không nhầm leaf và intermediates hoặc format PKCS7/PFX chứa private key.

## 10. Xác minh chain offline: OpenSSL OK vẫn khác Java

Với các file chứng thư public **được cấp trong lab**, có thể dùng:

```bash
openssl verify \
  -CAfile org-roots.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname payments.internal.example \
  leaf.pem
```

Điều này chỉ kiểm chain theo **OpenSSL version, CA bundle và policies được cung cấp**. Nó không xác nhận JSSE TrustManager, JVM disabledAlgorithms, revocation config, server-sent chain hay actual SNI/proxy path. Nếu OpenSSL verify thành công và Java PKIX fail, nên hỏi: Java dùng store nào, builder dùng intermediates nào, actual peer khác không, algorithm constraints thế nào?

### 10.1. Bẫy khi `openssl s_client` in `Verify return code: 0`

Một kết quả verify OK chỉ có ý nghĩa đối với **chính phiên kiểm đó** và CA store/flags phù hợp, không đảm bảo HTTP handler khỏe, client cert mTLS thành công hoặc Java trust. Trên một số cách gọi `s_client`, certificate/hostname verification có thể không enforced như bạn nghĩ khi thiếu flags; ghi cả command và tool version để tránh suy luận sai.

## 11. SAN, hostname verification và SNI: ba đối tượng khác nhau

Một hostname khi truy cập HTTPS có thể tác động nhiều chỗ:

- **DNS lookup** chọn IP server/proxy;
- **TLS SNI** trong ClientHello (nếu client gửi) giúp LB/server chọn certificate/virtual host;
- **URL hostname** được Java HTTPS client dùng cho **endpoint identification/hostname verification**;
- **HTTP Host/`:authority`** được gửi sau khi TLS được thiết lập (nếu có) để chọn virtual host/route.

| Tình huống | Có thể xảy ra |
| --- | --- |
| Connect tới IP literal `10.20.0.15` | Java so IP với SAN `iPAddress`, không tự dùng DNS SAN `payments.internal.example` |
| DNS trả đúng IP nhưng SNI khác | Server trả certificate của virtual host khác |
| TLS SNI đúng, URL hostname khác | Server certificate vẫn có thể không match URL hostname |
| HTTP Host khác nhưng TLS SNI đúng | Có thể TLS OK rồi HTTP 404/421/route mismatch |
| Certificate chỉ có CN, không có SAN phù hợp | Hostname verification có thể fail tùy client/JDK/policy; đừng trông chờ CN fallback |
| Wildcard `*.example.com` | Không mặc định match nhiều nhãn như `a.b.example.com`; kiểm chuẩn và provider |

**PKIX path success không chứng minh hostname match**. Root CA có thể được tin nhưng certificate hợp lệ cho **tên khác**; tắt hostname verifier để “fix” tạo nguy cơ kết nối tới peer sai hoặc bị giả mạo.

### 11.1. Phép thử có kiểm soát

Để kiểm một IP đích nhưng giữ hostname, trong lab có thể dùng:

```bash
curl --resolve payments.internal.example:443:10.20.0.15 \
  --connect-timeout 3 --max-time 12 \
  'https://payments.internal.example/api/health'
```

Phép thử này dùng CA của `curl` và thay DNS resolution, **không tương đương Java**. Nó giúp so IP/virtual-host/SNI chứ không phải giải pháp “đặt cert cho IP” hoặc bằng chứng Java truststore đúng. Giữ nguyên TLS verification; không dùng `-k` để che hostname mismatch.

## 12. Missing intermediate: lỗi thường bị che bởi browser cache

Một server được cấp leaf từ `Intermediate CA 2026`, được ký bởi `Corp Root CA`. Truststore Java đã tin root, nhưng server gửi **chỉ leaf**, nên Java không tìm intermediate. Browser trên laptop có thể có intermediate cache hoặc tải thông qua AIA; service container vẫn fail.

```text
Server presents:
  [0] Leaf payments.internal.example
      Issuer: Corp Intermediate 2026
  [1] (missing)

Expected path:
  Leaf → Corp Intermediate 2026 → Corp Root CA (in JVM truststore)
```

**Bằng chứng:** `openssl s_client -showcerts` tại đúng peer/SNI cho thấy leaf nhưng thiếu intermediate; JSSE certpath log không tìm thấy intermediate hợp lệ; truststore đúng của Java có approved root. Root không có trong handshake là bình thường.

### 12.1. Phục hồi đúng ranh giới

- Chủ sở hữu **TLS terminator** bổ sung intermediate(s) đúng vào served certificate chain (không tùy tiện thêm root).
- Bảo đảm chain đúng khi có cross-signed intermediates/CA rollover.
- Kiểm từng ingress replica/edge pop nếu lỗi ngẫu nhiên.
- Sau change được duyệt, xác minh server-sent chain từ app network namespace và Java TLS handshake bình thường, không chỉ browser.

Java AIA issuer discovery có thể được hỗ trợ/bật theo một số properties/provider, nhưng **không nên dựa vào việc auto-fetch intermediate qua Internet như giải pháp bền vững**; network policy/revocation/AIA URLs có thể hạn chế. Đừng tự bật network fetching toàn hệ thống để bù cho server chain thiếu khi chưa có security review.

## 13. Private CA: JVM chưa tin root hoặc chọn nhầm truststore

`curl` trên OS có thể tin enterprise root qua device management, trong khi Java image dùng truststore riêng chưa được cập nhật. Hoặc security owner đã cài root vào một `cacerts` file, nhưng app bật `javax.net.ssl.trustStore=/app/config/trust.p12` và **không đọc cacerts ấy**.

### 13.1. Những dữ kiện phải ghép

```text
Actual server leaf issuer/AKI:
  Corp Intermediate CA 2026
Required approved trust anchor:
  Corp Root CA 2025
Java process:
  java.home=/opt/java/openjdk
  effective trustStore=/app/security/client-trust.p12
  trustStoreType=PKCS12
Loaded trust anchors:
  (verified by approved read-only keytool/trustmanager diagnostics)
```

Không cần công khai fingerprint/subject của toàn bộ internal CA nếu không phục vụ incident, nhưng khi **quyết định trust anchor** phải so fingerprint SHA-256 qua kênh PKI độc lập, kiểm issuer/key và scope. Không import leaf chỉ vì `keytool` hiển thị cert PEM; về lâu dài cert renew sẽ làm thủ thuật này hỏng hoặc mở rộng trust sai.

### 13.2. Đọc danh sách trust entries an toàn

```bash
# Trên đúng runtime/container, được phép đọc file store.
# Lệnh có thể hỏi password tương tác; không đặt password plaintext vào argv.
keytool -list -cacerts
keytool -list -keystore /app/security/client-trust.p12 \
  -storetype PKCS12
```

**Lưu ý:** `keytool -list` với app custom PKCS12 cần password và có thể hiện aliases/cert metadata nhạy cảm; chỉ dùng trong nơi được phép. `-cacerts` của keytool này không đủ nếu application SSLContext riêng; không suy một CA alias hiện diện nghĩa TrustManager đã tải. Fingerprint trùng certificate/CA thật quan trọng hơn alias string do người đặt.

## 14. Validity, time synchronization và certificate rotation

`notBefore` và `notAfter` là thời hạn certificate, được so theo **thời gian thực tế của JVM** và quy tắc validation. Nếu node clock sai, certificate hợp lệ trên laptop có thể `NotYetValid`/`Expired` trong container/VM. Intermediate/root cũng có expiry hoặc alternate cross-sign paths ảnh hưởng builder, không chỉ leaf.

### 14.1. Kiểm read-only

```bash
date -u +'%Y-%m-%dT%H:%M:%SZ'
openssl x509 -in leaf.pem -noout -dates -subject -issuer
```

Trong Kubernetes/container, đồng hồ hệ thống thường chung với host kernel; JVM có thể format log timezone khác nhưng **clock instant** cần kiểm, không suy từ chuỗi timezone. Ghi current UTC của node/client/server, certificate validity và timeline certificate deployment/rotation.

### 14.2. Khi rotate chứng thư rồi lỗi chỉ một số pods

- LB replicas có certificates/chains không đồng nhất.
- Old connection pool còn dùng TLS session được thiết lập trước rotation; new handshakes fail.
- JDK TrustManager đã cache truststore cũ, còn process mới nhận CA mới.
- CA cross-sign hoặc intermediate mới vượt algorithm restrictions của một số JDK clients.
- SNI route khiến một subset connections vào ingress cũ.

Báo cáo **per-peer IP, replica, certificate serial/fingerprint, observed time và new-vs-reused connection**, không đổ hết cho “Java certificate cache” nếu chưa biết client library/session reuse.

## 15. Thuật toán bị JDK chặn: CA có trong truststore vẫn fail

JDK có chính sách từ chối protocol/algorithm/key strength yếu, thể hiện qua security properties `jdk.tls.disabledAlgorithms` và `jdk.certpath.disabledAlgorithms`. Ví dụ một chain chứa SHA-1 signatures trong trường hợp bị policy cấm, RSA key quá nhỏ, disabled signature algorithms hoặc legacy TLS/cipher không được chấp nhận.

```text
Example diagnostics (illustrative, not actual release output):
  CertPathValidatorException: Algorithm constraints check failed
  Signature algorithm ... is disabled
  insufficient key size
```

**Không sửa bằng cách bỏ các entries khỏi disabledAlgorithms** hoặc bật TLSv1.0/1.1 trên production. Cách đúng là xác định chain/algorithm/endpoint đang dùng, đối chiếu approved security baseline và chủ sở hữu PKI phát hành **certificate/chain có thuật toán/key size phù hợp**; sau đó test trong phiên bản JDK đang chạy.

Một client Java cũ vs mới có thể khác truststore CA contents, provider và algorithm policies. **Không dùng “JDK mới nghiêm ngặt hơn” làm kết luận nếu chưa xác minh release/security properties cụ thể**.

## 16. Key Usage, EKU, Basic Constraints và Name Constraints

Ngay cả khi chữ ký chain và root trust anchor đúng, một chứng thư có thể **không hợp lệ cho TLS server authentication**:
 
- Intermediate thiếu `CA=true` hoặc thiếu `keyCertSign` khi extension được enforce.
- Leaf EKU chỉ `clientAuth` thay vì `serverAuth`.
- Certificate path length vượt `pathLenConstraint`.
- Name constraints của CA không cho phép `payments.internal.example`.
- Leaf Key Usage không phù hợp TLS authentication negotiation.
- Chain có certificate purpose/policy không được trust configuration chấp nhận.

Các biểu hiện có thể là `ValidatorException: Extended key usage does not permit use for TLS server authentication`, `CertPathValidatorException` reason thích hợp hoặc TLS alert tùy JDK/provider. Đọc **certificate extensions và certpath debug**, không chỉ xem issuer và expiry.

## 17. Thu hồi chứng thư: OCSP/CRL không phải lúc nào cũng bật

Certificate revocation có thể được kiểm qua **CRL** hoặc **OCSP**, nhưng không phải mọi Java HTTPS client bật cùng policy. Có deployments dùng stapled OCSP responses, PKIX revocation checking, provider/system properties hoặc custom TrustManager; network access tới CRL/OCSP endpoints có thể ảnh hưởng handshake.

| Triệu chứng | Câu hỏi |
| --- | --- |
| `Certificate has been revoked` | Thực có revocation evidence nào, cert serial nào? |
| `UNDETERMINED_REVOCATION_STATUS` | CRL/OCSP unreachable, revoked policy fail-closed, responder lỗi? |
| Handshake chậm vào giờ cao điểm | OCSP/CRL network timeout, DNS/proxy, certpath fetching? |
| Cùng chain, một JDK fail | Revocation policy/provider/application config khác? |

Không khẳng định mọi PKIX failure là OCSP timeout; nhiều JSSE configurations **không kiểm revocation theo cùng cách mặc định**. Không tắt revocation hoặc cho phép soft-fail tùy tiện để làm lỗi biến mất; đó là thay đổi policy bảo mật có thể bỏ qua chứng thư đã bị thu hồi.

## 18. Mutual TLS: phải hỏi ai đang kiểm chứng thư của ai

`mTLS` có **hai hướng xác thực**:

1. **Java client kiểm server certificate** dùng trust manager/truststore của client; có thể báo `PKIX path building failed` tại Java.
2. **TLS server kiểm client certificate** do Java KeyManager gửi; nếu client không có cert phù hợp hoặc server không tin issuer, server có thể gửi alert `certificate_required`, `bad_certificate`, `unknown_ca` hoặc `handshake_failure` tùy TLS version/implementation.

```mermaid
flowchart LR
  C["Java client<br/>trustStore checks server<br/>keyStore sends client cert"] <-->|"mTLS Handshake"| S["Server/gateway<br/>keyStore sends server cert<br/>trustStore checks client cert"]
```

### 18.1. Triệu chứng phân biệt

| Quan sát | Hướng điều tra |
| --- | --- |
| Client JSSE `PKIX path building failed` khi đọc server chain | Client truststore, server chain, server SAN, cert constraints |
| Client `Received fatal alert: bad_certificate` sau gửi client cert | Server trust of client identity, EKU/clientAuth, chain |
| Server log `unable to get local issuer certificate` cho client cert | Server-side truststore/intermediate, không chắc client truststore |
| `certificate_required`/`Empty client certificate chain` | Client KeyManager chọn cert nào, server request CA list, keystore |
| mTLS server cert valid, HTTP 403 sau handshake | Authz business/mesh policy, không còn là PKIX handshake failure |

Không sửa server certificate khi lỗi ở **client cert selection**, và không import server root vào client store khi **server đang từ chối client CA**. Cần **logs hai phía** (đã redact), TLS alert direction, issuer/principal/EKU, cert rotation và SNI/ALPN.

## 19. Java keystore cho client identity: pitfalls

Trong mTLS, Java `KeyManager` chọn private key/certificate chain theo available aliases, key algorithm, accepted CA identities, TLS signature algorithms và client config. Một `PrivateKeyEntry` tồn tại không chứng minh Java đã gửi nó.

Các nguyên nhân:
 
- KeyStore path/type/password sai, store không load.
- Certificate/private key không khớp hoặc chain client thiếu intermediate.
- Alias selection sai khi nhiều identities trong cùng keystore.
- Leaf client certificate không có `clientAuth` EKU cần thiết.
- Server không yêu cầu client cert ở listener hiện tại (client cert không được gửi).
- Client cert đúng nhưng server truststore không tin client issuing CA.
- Sidecar/mesh chấm dứt TLS và thực hiện mTLS bằng identity khác với Java app.

**Không in `-Djavax.net.ssl.keyStorePassword`/private key files** vào terminal chia sẻ. Nếu cần xem alias public metadata, dùng `keytool -list -v` trên store với quyền và output đã redact. Không tạo client certificate mới/đổi danh tính cho app như phép thử “read-only”.

## 20. Protocol version, cipher suite và ALPN: không nhầm với PKIX

Các TLS handshake failures không có certpath cause có thể xuất hiện vì **không giao nhau phiên bản TLS/cipher/signature groups**, SNI/ALPN mismatch, server mTLS policy hoặc plaintext nói vào TLS port.

| Triệu chứng | Hướng xem |
| --- | --- |
| `protocol_version` alert | ClientHello supported_versions, server allowed TLS versions |
| `handshake_failure` trước certificate | Ciphers/supported_groups, SNI policy, client cert requirements |
| `no cipher suites in common` | JDK cipher restrictions, server proposals |
| `no_application_protocol` hoặc gRPC negotiation fail | ALPN `h2` vs `http/1.1`, gateway TLS terminator |
| `Not an SSL/TLS record` / unexpected plaintext | Đúng port/proxy mode/HTTP-vs-HTTPS scheme |
| PKIX builder error sau certificate | Certificate path/trust/policy, **không vội đổi ciphers** |

TLS 1.3 handshake message order/encryption khác TLS 1.2, packet capture thông thường không hiển thị tất cả certificates khi chúng được mã hóa trong TLS 1.3. **Không coi “pcap không thấy Certificate message” là server không gửi cert**; dùng JSSE debug hoặc endpoint tool phù hợp.



## 21. Proxy, service mesh và TLS termination: peer có thể không phải origin

Trong mạng doanh nghiệp, Java client có thể đi qua:
 
- Corporate HTTPS proxy nhận HTTP `CONNECT`, sau đó TLS tunnel tới origin.
- TLS inspection proxy thay certificate bằng chain do enterprise CA ký.
- Kubernetes ingress, API gateway, load balancer terminate TLS rồi tạo TLS upstream connection khác.
- Istio/Envoy sidecar, waypoint hoặc gateway thực hiện mTLS giữa workloads; HTTP application có thể gửi plaintext nội bộ cho sidecar.
- Outbound NAT/VPN/SD-WAN chỉ chuyển packet, **không terminate TLS**, trừ khi có proxy layer khác.

```mermaid
flowchart LR
  A["Java app<br/>truststore A"] --> P["Corporate proxy / service mesh"]
  P --> G["Ingress / LB TLS terminator<br/>certificate B"]
  G --> S["Backend TLS/service<br/>certificate C"]
```

Nếu Java TLS kết thúc tại P thì JVM **thấy certificate do P đưa ra**, không phải B hoặc C. Nếu P chỉ tunnel CONNECT mà không inspect, JVM có thể thấy B. Nếu sidecar terminate TLS do application-to-sidecar policy, Java app có thể **không thực hiện TLS** tới peer B. Vì thế điều tra PKIX cần xác định **TLS session nào báo lỗi**:
 
1. Java app→proxy/ingress?
2. Sidecar Envoy→remote ingress?
3. Gateway→upstream Java server?
4. Java app→backend trực tiếp?

Một upstream gateway có thể log PKIX/cert validation failure rồi trả HTTP 502 cho Java client; Java client khi đó **nhận 502**, không phải `SSLHandshakeException` ở chính Java (trừ khi Java cũng bắt TLS failure ở hop khác). Cần đối chiếu client exception với proxy/mesh access logs và request ID.

## 22. Truststore của HTTP client library có thể không phải JVM mặc định

Các Java HTTP stacks có cách cấu hình TLS khác nhau:

| Client stack | Điều cần kiểm | Cạm bẫy |
| --- | --- | --- |
| `HttpsURLConnection` | JSSE defaults, `SSLContext`/`HostnameVerifier` nếu override | Custom verifier có thể bypass checks |
| JDK `java.net.http.HttpClient` | `HttpClient.Builder.sslContext`/`sslParameters` | HTTP/2, proxy/connection pool, SSLContext custom |
| Apache HttpClient | `SSLConnectionSocketFactory`/`SSLContextBuilder`/connection manager theo major version | Có thể nạp trust material riêng |
| OkHttp | `sslSocketFactory` + trust manager, CertificatePinner | Pinning failure khác PKIX |
| Netty/Reactor Netty | `SslContextBuilder`, JDK/OpenSSL providers, trustManager | Native OpenSSL/Netty logs khác JSSE |
| gRPC Java | Netty/OkHttp transports, TLS credentials, `GrpcSslContexts` | Peer cert/mTLS/ALPN và channel reuse |
| Spring `RestTemplate`/`WebClient` | HTTP connector thực phía dưới | Spring exception wrapper che root cause |
| JDBC TLS drivers | Driver SSL mode/CA/hostname configs | JVM trust flags có thể không được áp như HTTPS |

**Không suy từ “ứng dụng Java” rằng `javax.net.ssl.trustStore` chắc chắn điều khiển client**. Đọc app client configuration/SSLContext creation theo quyền, runtime provider và debug logs. Nếu Netty dùng native OpenSSL, `javax.net.debug` có thể không thấy handshake như JSSE; dùng transport-specific logging/tooling và không cho rằng absence of JSSE log nghĩa không có TLS.

## 23. Đọc JSSE logs: bật có giới hạn và hiểu phạm vi

Trong controlled lab hoặc một replica có phê duyệt, các Java implementations hỗ trợ JSSE debug thường dùng:

```bash
# CHỈ trên lab, không tự áp production service:
java \
  -Djavax.net.debug=ssl,handshake,trustmanager \
  -Djava.security.debug=certpath \
  -cp . TlsProbe https://payments.internal.example/api/health
```

Options/availability và log format khác theo JDK/vendor. `javax.net.debug=ssl,handshake,trustmanager` thường cho handshake protocol, peer certificates, trust manager decisions; `java.security.debug=certpath` cho path builder/validator. **Không bật `javax.net.debug=all`, keying material logging hoặc wire-level payload logging** trên production khi chưa có owner/security permission: quá nhiều log, performance overhead, sensitive identities/headers/handshake metadata.

### 23.1. Bật debug cho đúng JVM và đúng lúc

Đưa `-D...` lên **process sẽ chạy request**, trước khi SSLContext/handshake khởi tạo. Không chắc có thể thêm properties vào JVM **đang chạy** chỉ bằng môi trường shell; dynamic agent/JMX/logging khả dụng tùy application/instrumentation. Việc restart Java service vì debug **là thay đổi vận hành** có thể mất sessions, không tự thực hiện. Khi đã có log, chỉ thu cửa sổ ngắn với request ID/source Pod, timestamp UTC và redact.

### 23.2. Những mốc muốn tìm trong JSSE handshake

```text
Produced ClientHello
Consumed ServerHello
Consuming server Certificate message / peer certificate chain
X509TrustManager / TrustStoreManager loaded trusted certificates
PKIX path validation/building decisions
Fatal (CERTIFICATE_UNKNOWN / BAD_CERTIFICATE / ...)
SSLHandshakeException with certificate-related cause
```

Đây là **tên mốc khái quát**, không phải exact output cho mọi JDK/TLS version. TLS 1.2/1.3 khác thứ tự các messages và logging strings. Certificate alert direction có thể là alert **Java tạo và gửi** khi không tin server, hoặc alert **Java nhận từ peer** khi peer không tin client; xem produced/consumed/fatal context, không nhìn riêng chữ `certificate_unknown`.

## 24. Gỡ lỗi CertPath: phân tích vì sao path bị loại

Một `java.security.debug=certpath` log có thể cho thấy:
 
- CertPathBuilder thử candidates theo issuer/subject/SKI/AKI.
- Cert stores/trust anchors được tra.
- Path candidate bị loại vì issuer không tìm thấy hoặc signature không hợp lệ.
- Checker reject certificate vì algorithm constraints, basic constraints, EKU, validity hoặc name constraints.
- Revocation checker tra OCSP/CRL nếu được cấu hình.
- Builder hết candidates và ném `SunCertPathBuilderException`.

**Không đọc một dòng “issuer not found” riêng lẻ rồi chốt thiếu intermediate**: builder có thể thử nhiều path/candidates và cuối cùng fail do constraint khác. Đọc **lý do cuối cùng** và chuỗi thử, so với actual server chain/truststore.

### 24.1. Bảng phân tích log giả định

```text
JSSE:
  server certificate subject=CN=payments.internal.example
  server certificate issuer=CN=Corp Intermediate 2026
  server sent chain length=1

Trust manager:
  effective trust store=/app/trust/client.p12
  trusted anchor=CN=Corp Root CA

Certpath:
  searching issuer for Corp Intermediate 2026
  no matching candidate in available cert stores
  unable to build valid certification path
```

Kết luận có cơ sở: **thiếu issuer intermediate để nối leaf tới root** trong dữ liệu sẵn có. Tuy vậy, cần xác minh root trong truststore thật, signature/key IDs, TLS terminator/replicas và khả năng AIA fetching đang dùng. Chỉ app/root name giống không đủ để xác nhận.

### 24.2. Log “trustAnchors parameter must be non-empty”

Trong một số JSSE/configurations, nếu effective truststore rỗng hoặc không nạp được trust anchors, certpath validation có thể báo `InvalidAlgorithmParameterException: the trustAnchors parameter must be non-empty`. Điều này hướng tới **effective trust manager/store không chứa CA phù hợp**, nhưng cũng cần phân biệt lỗi đọc file/type/password/provider. Đừng mặc định thao tác import root thành công nếu app vẫn dùng store rỗng hoặc custom context khác.

## 25. Java probe tối thiểu: giữ hostname verification mặc định

Khi có quyền lab và JDK có compiler, một Java probe tự chứa giúp test **cùng JVM/provider/trust policy** như ứng dụng, không tắt certificate verification. Mã sau là ví dụ đào tạo; chạy với URL read-only được duyệt, không thêm authentication header và không log secrets.

```java
import java.net.URL;
import java.net.HttpURLConnection;
import javax.net.ssl.HttpsURLConnection;

public class TlsProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !args[0].startsWith("https://")) {
            throw new IllegalArgumentException("Usage: TlsProbe https://host/path");
        }
        URL url = new URL(args[0]);
        HttpsURLConnection conn = (HttpsURLConnection) url.openConnection();
        conn.setRequestMethod("GET");
        conn.setConnectTimeout(3000);
        conn.setReadTimeout(12000);

        try {
            int status = conn.getResponseCode();
            System.out.println("HTTP status=" + status);
            System.out.println("Cipher suite=" + conn.getCipherSuite());
        } finally {
            conn.disconnect();
        }
    }
}
```

```bash
# Chỉ trong lab, khi TlsProbe.java đã được cấp hợp lệ và được phép build:
javac TlsProbe.java
java TlsProbe https://payments.internal.example/api/health

# Chỉ khi debug được duyệt:
java -Djavax.net.debug=ssl,handshake,trustmanager \
  -Djava.security.debug=certpath \
  TlsProbe https://payments.internal.example/api/health
```

**Giới hạn:** probe dùng `HttpsURLConnection`, không dùng custom SSLContext/HTTP proxy/cert pinning/Netty/OpenSSL nếu app có những cấu hình đó. JVM version/CA file/proxy/namespace phải được đặt giống app thì mới có giá trị so. `getCipherSuite()` chỉ có nghĩa sau handshake thành công; exception khi handshake fail cần ghi root cause. Không thay code thành `HostnameVerifier` luôn true hoặc all-trusting `X509TrustManager`.

### 25.1. Dùng HTTP status trong probe đúng cách

HTTP 403/503 sau TLS success nghĩa **có HTTP responder**, nhưng không chắc backend ứng dụng tạo status (có thể proxy/gateway). Khi PKIX fail, `getResponseCode()` ném exception trước khi có status, không nên ghi `HTTP 000` như một HTTP response thực. Với gRPC/HTTP2, probe này không thay cho client gRPC và trailers/ALPN checks.

## 26. Container/Kubernetes: truststore theo image và mount lifecycle

Trong microservices, nhiều lỗi xảy ra chỉ sau deployment:
 
- Image mới dùng JDK vendor/version khác, cập nhật `cacerts` hoặc security policies.
- ConfigMap/Secret mount chứa truststore cũ/thiếu CA, mount sai path/permissions.
- Init container tạo truststore nhưng app dùng path khác.
- Environment `JAVA_TOOL_OPTIONS`/startup flags thay `javax.net.ssl.trustStore`, nhưng developer chỉ kiểm local shell.
- Truststore được rotate sau khi JVM start; custom TrustManager không reload tự động.
- TLS inspection proxy/corporate CA được thêm vào host nhưng không vào Java container image.
- Service mesh mTLS giữa proxies: Java client có thể chỉ kết nối local sidecar trong một mode, TLS failure nằm **ở Envoy**, không ở JSSE.
- Pod replicas chạy revisions/CA bundles khác, tạo intermittent failures.

### 26.1. Read-only Kubernetes observations

```bash
kubectl -n shop get pods -o wide
kubectl -n shop describe pod checkout-0
kubectl -n shop logs checkout-0 -c checkout \
  --since=15m --tail=200

# Nếu RBAC cho phép đọc spec:
kubectl -n shop get deployment checkout -o yaml
```

Output deployment có thể chứa environment names, mounted Secret references, internal URLs; **không gửi nguyên vẹn** lên ticket. Đọc mounts/args/container images, **không cat Secret values** hoặc nhảy sang workload khác. Nếu image minimal không có `keytool`, đừng cài tool vào production container theo đoán; PKI owner có thể kiểm exported public cert metadata từ môi trường kiểm thử tương đương.

## 27. Network và proxy: Java phải thực sự nhìn certificate của peer nào?

```mermaid
flowchart LR
    J["Java app<br/>client trust manager"] --> X{"Direct TLS<br/>or corporate proxy?"}
    X --> P["Proxy/sidecar TLS interception"]
    X -->|Direct| G["Gateway / LB with server cert"]
    P --> G
    G --> B["Backend service"]
```

Một corporate proxy có thể thay leaf bằng certificate ký bởi **Proxy Root CA**; Java runtime không tin CA này, trong khi laptop `curl` tin vì OS truststore được quản lý. Đây là **khác biệt TLS trust**, không chứng minh routing hay ISP VPN bị hỏng. Nếu proxy chỉ CONNECT tunnel không inspect, certificate Java thấy có thể của origin; cần xem proxy mode và observed issuer/chain.

**Kiểm:** `HTTPS_PROXY`/`NO_PROXY` (không in credentials), JVM `http[s].proxyHost`, HTTP client-specific proxy selector, service mesh intercept, actual DNS/peer and SNI, cert issuer fingerprint. Không tắt HTTPS proxy để workaround chính sách mà chưa có owner approval.

## 28. TLS evidence và packet capture: giới hạn nhìn thấy certificate

Packet capture có giá trị để chứng minh TCP và TLS handshake progression:
 
```bash
# Host/netns có quyền; interface, IP là minh họa; giới hạn 15s/60 packets.
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 60 \
  'host 10.20.0.15 and tcp port 443'
```

**TLS 1.3** mã hóa phần lớn handshake sau ServerHello, bao gồm Certificate message; vì thế pcap thường **không đủ để xem chain server**. Trong TLS 1.2, certificate message có thể quan sát nếu đúng điểm capture và không có tunnel khác, nhưng không dùng packet bytes để kết luận truststore đã chấp nhận. JSSE debug/log của TLS terminator là nguồn đáng tin hơn cho certpath reasons.

**Không có TLS Certificate trong pcap** có thể do TLS1.3 encrypted records, capture bắt sai interface, TLS termination ở proxy khác, tcpdump snaplen nhỏ hoặc capture drops — chưa chứng minh server không gửi cert.

### 28.1. Ba điểm đo

```text
A. Java client connect to peer IP:port
B. Ingress/proxy TLS termination access/TLS logs
C. Backend service (if gateway opens separate TLS connection)
```

Nếu Java ném `SSLHandshakeException` ở A nhưng B ghi TLS handshake success và HTTP 502 do B→C TLS fail, có thể đang trộn **hai request hoặc hai TLS sessions**. Ghép timestamps, destination tuples, request ID khi đã có HTTP và proxy connection IDs, tránh suy một root cause chung khi có nhiều chặng.

## 29. DNS, IPv6, load balancer và TLS virtual hosts

Một FQDN có thể trả A+AAAA, nhiều IPs, different records theo resolver/zone. Java có thể chọn IPv6, còn `openssl s_client`/`curl` ở host chọn IPv4. SNI/virtual host có thể chọn cert chain khác tùy LB node/pool.

| Triệu chứng | Cần kiểm |
| --- | --- |
| Chỉ một pod/node PKIX fail | Image JDK/store, DNS path, proxy, LB backend cert replica |
| Chỉ IPv6 fail | AAAA, IPv6 route, TLS terminator/cert chain at v6 listener |
| Chỉ khi kết nối bằng IP literal | SAN IP vs DNS, SNI absent/changed |
| Thất bại sau DNS flip | Peer IP/SNI/cert chain per address |
| Một LB IP fail, IP khác OK | Certificate renewal/chain configuration theo replicas |
| Connect timeout vs PKIX xen kẽ | Network path instability và cert misconfig có thể **đồng thời** |

Chốt actual peer IP và TLS hostname trong Java logs (không chứa secrets). Không ép `-Djava.net.preferIPv4Stack=true` hoặc tắt IPv6 production theo đoán; có thể che một path được dự định hỗ trợ và ảnh hưởng các connections khác.

## 30. Connection pooling, TLS session reuse, rotations và retries

Một Java HTTP client có thể reuse existing TLS connection; nó **không validate chain từ đầu cho từng HTTP request** như new handshake. Khi server rotate cert:
 
- **Old pooled connection** đang khỏe vẫn gửi HTTP thành công.
- **New TCP/TLS connection** tới replica cấu hình sai chain có thể PKIX fail.
- **Session resumption** có thể thay số handshake messages/behavior tùy TLS version; không suy “không có certificate trong capture ⇒ cert chưa được kiểm” nếu connection reused/resumed.
- Retry policy có thể chạy trên **backend/IP khác**, tạo intermittent fail với cùng URL.
- HTTP/2 multiplexing dùng một TLS connection cho nhiều streams.

**Chẩn đoán:** ghi connection age, reused/new connection, actual backend IP, SNI, cert serial, error rate per node/replica; dùng một new connection probe an toàn trong lab để tách session reuse, không flood backend hoặc tắt pooling toàn service tùy tiện.

## 31. Quy trình 12 bước khoanh nguyên nhân SSLHandshakeException/PKIX

```mermaid
flowchart TD
    A["Java HTTPS request fail"] --> B["Thu causal chain + peer + timestamp"]
    B --> C{"Lỗi DNS/TCP trước TLS?"}
    C -->|Có| D["Kiểm resolver/routing/SYN/ACL"]
    C -->|Không| E{"PKIX builder/validator cause?"}
    E -->|Có| F["Thu served leaf/intermediate chain với đúng SNI"]
    E -->|Không| G["TLS protocol/cipher/SAN/mTLS/peer alert"]
    F --> H["Xác định actual JVM/SSLContext/effective truststore"]
    H --> I["So trust anchor/issuer/constraints/validity"]
    I --> J{"Mismatched chain/CA/clock/policy?"}
    J -->|Có| K["Owner PKI/server/app fix theo change control"]
    J -->|Chưa rõ| L["Bounded JSSE + certpath debug, compare replicas"]
    G --> L
    K --> M["Hậu kiểm same peer/Host/SNI + HTTPS status"]
    L --> M
```

1. **Xác nhận triệu chứng:** lỗi Java, lúc nào, tỷ lệ, Pod/node, URL host/port/protocol và client stack.
2. **Thu exception cause chain:** `SSLHandshakeException` và nested certpath/hostname/TLS messages, redact.
3. **Tách DNS/TCP/TLS:** actual resolved peer, proxy, TCP connect/timeout, ClientHello/alert, HTTP status (nếu có).
4. **Xác định TLS hop:** Java→origin hay proxy, gateway, mesh; peer nào trình cert và peer nào validate.
5. **Đọc server-sent chain** từ đúng source network, hostname/SNI, LB replica và time bằng keytool/openssl.
6. **Xác định runtime Java thực** (JDK/version/vendor) và SSL provider, custom TrustManager/SSLContext.
7. **Đọc effective truststore** và approved root/intermediates; không nhầm keytool host `cacerts` với app.
8. **Kiểm certificate constraints:** SAN, time, CA chain, EKU, KeyUsage, name constraints, disabled algorithms, revocation config.
9. **Đọc logs có giới hạn:** JSSE trustmanager/handshake và certpath, server TLS logs, X.509 details theo đúng flow.
10. **So phép thử đối chứng** có kiểm soát: same SNI/peer/CA/path, healthy-vs-failing replicas/JDK versions, new vs reused connections.
11. **Khoanh root cause và owner:** server missing chain, CA distribution, proxy inspection, client SSLContext, mTLS, PKI rotation hoặc TLS policy.
12. **Chỉ thay theo approval**, giữ validation đúng và regression tests, sau đó hậu kiểm toàn bộ các đường có liên quan.

## 32. Bảng quyết định nhanh khi có stack trace

| Stack trace / dấu vết | Ưu tiên khoanh | Cần chứng cứ xác nhận |
| --- | --- | --- |
| `PKIX path building failed`, chain chỉ leaf | Missing intermediate | Server chain/issuer/truststore/debug |
| `PKIX path building failed`, private CA | Trust anchor chưa có trong JVM | Actual truststore entry/path + root fingerprint |
| `trustAnchors parameter must be non-empty` | Store rỗng/load lỗi/custom context | Effective path/type/provider, load logs |
| `No subject alternative DNS name matching` | Wrong hostname/SAN | URL hostname, SNI, SAN DNS |
| `No subject alternative IP address matching` | Literal IP SAN mismatch | URL IP và SAN iPAddress |
| `CertificateExpiredException` | Certificate/clock | UTC at runtime, notAfter/issuer expiry |
| `CertificateNotYetValidException` | Clock/notBefore | UTC client clock, cert validity |
| `Algorithm constraints check failed` | JDK policy vs weak cert/key | Cert alg/key and approved JDK policy |
| `certificate_required` / `bad_certificate` from server | Client mTLS identity | Client key/chain, server trust logs |
| `handshake_failure` before server cert | Protocol/cipher/ALPN/SNI/client auth | ClientHello/server peer logs |
| `revocation status undetermined` | OCSP/CRL/path policy | Revocation setting, responder reachability |
| HTTP `503` with valid TLS | Proxy/upstream app | HTTP response origin/request ID |

Không coi bảng là suy luận tự động: nhiều lỗi dùng chung exception names. Nếu có nhiều **nested causes** hoặc stack trace đã mất phần cuối, yêu cầu owner cung cấp filtered exception chain trước khi quyết định thay CA.



## 33. Tình huống A — Server thiếu intermediate mặc dù root đã được tin

**Triệu chứng:** Java JDK 17 tại Pod `checkout-0` báo `PKIX path building failed` khi gọi `payments.internal.example`. Java truststore effective chứa corporate root đã được PKI owner xác nhận. `openssl s_client -showcerts` tại cùng Pod/SNI cho thấy **chỉ leaf** do `Corp Intermediate 2026` ký.

**Dữ liệu mô phỏng:**

```text
Server-sent chain:
  [0] Subject=CN=payments.internal.example
      Issuer=CN=Corp Intermediate 2026
      SAN=DNS:payments.internal.example

Java trust anchors:
  CN=Corp Root CA (approved)

JSSE certpath:
  candidate issuer Corp Intermediate 2026 not available
  SunCertPathBuilderException: unable to find valid certification path
```

**Suy luận:** đây là trường hợp thiếu **intermediate certificate** trong dữ liệu builder có thể dùng, không phải tất yếu thiếu root. Browser thành công có thể do cache/AIA. **Hành động đúng** do owner TLS terminator kiểm và phục vụ intermediate chain đầy đủ, test từng ingress replica với đúng SNI. Không thêm leaf như trust anchor cho toàn JVM.

## 34. Tình huống B — Truststore Java chưa có root nội bộ

**Triệu chứng:** `curl` trên laptop corporate trả 200, Java app container vẫn PKIX fail. `openssl s_client -showcerts` trong container thấy leaf và intermediate hợp lệ do `Corp Root CA` ký; JSSE trustmanager log cho thấy actual truststore `/opt/java/openjdk/lib/security/cacerts` không có trust anchor phù hợp.

**Suy luận:** trust **khác biệt giữa OS/curl và Java runtime**. Chain server có thể đúng, nhưng private CA chưa được cài trong store Java đang dùng.

**Xác minh:** lấy approved CA fingerprint từ PKI owner qua kênh độc lập, so issuer/AKI, actual Java home/truststore và app SSLContext; không import ca.pem do server cung cấp không kiểm chứng. Nếu PKI owner cho phép, phân phối approved CA theo image/truststore management và restart/reinit client phù hợp kế hoạch, hậu kiểm cả allowed/unallowed endpoints.

## 35. Tình huống C — File truststore tùy biến trỏ sai và không có trust anchors

**Triệu chứng:** Deployment mới đặt `-Djavax.net.ssl.trustStore=/app/security/trust.p12`; mount file thực nằm `/app/certs/trust.p12`. Java log có `trustAnchors parameter must be non-empty` hoặc error loading truststore, trong khi `keytool -list -cacerts` ở host có root.

**Suy luận:** **đường dẫn truststore hiệu lực sai** hoặc empty-store configuration, không chứng minh server certificate hỏng. Host `cacerts` không có ý nghĩa khi app override default truststore.

**Xác minh:** container mount path/file permissions, type/provider, runtime startup settings (redact secrets), JSSE TrustStoreManager logs và custom SSLContext. Chủ sở hữu sửa path/mount reference theo change control; không bỏ `trustStore` property tùy tiện vì có thể làm ứng dụng tin public roots ngoài thiết kế.

## 36. Tình huống D — SNI bị thay khiến load balancer chọn certificate mặc định

**Triệu chứng:** Java dùng URL `https://10.20.0.15/api/health` hoặc HTTP client tùy biến không gửi SNI; `keytool/openssl` với `-servername payments.internal.example` nhận cert đúng, còn kết nối Java nhận default cert `gateway.internal.example`.

**Log:**

```text
Java requested endpoint: https://10.20.0.15:443
Observed server certificate:
  Subject=CN=gateway.internal.example
  SAN=DNS:gateway.internal.example
Expected service:
  payments.internal.example
```

**Suy luận:** **peer hostname/SNI/virtual host** khác khiến certificate chain/identity không phù hợp. Certificate mặc định có thể vẫn được ký bởi CA tin cậy nhưng Java sẽ fail **hostname verification**; nếu default cert CA khác, còn có thể PKIX fail.

**Xác minh:** URL host thực, SNI trong ClientHello/JSSE logs, LB certificate selection, SAN và chain của từng listener, kết quả test cùng SNI. Đừng tắt hostname check; owner sửa client service URL hoặc gateway SNI routing theo hợp đồng.

## 37. Tình huống E — Root được tin nhưng SAN không khớp URL

**Triệu chứng:** Java `SSLHandshakeException` lồng `CertificateException: No subject alternative DNS name matching orders.internal.example found`. Chain tới root hợp lệ và server certificate còn hạn, nhưng SAN chỉ có `payments.internal.example`.

**Suy luận:** **hostname mismatch là vấn đề khác với trust path**. Thêm CA vào truststore không làm `orders.internal.example` xuất hiện trong SAN.

**Xác minh:** actual URL hostname vs SNI, SAN DNS/iPAddress, proxy rewrite hoặc alias DNS, certificate service identity policy. Chủ sở hữu có thể cập nhật certificate SAN hợp lệ hoặc client gọi tên chuẩn; không dùng `HostnameVerifier` trả true để bypass.

## 38. Tình huống F — Certificate hợp lệ trên laptop nhưng not yet valid trong JVM

**Triệu chứng:** Cert có `notBefore=2026-12-08T08:00:00Z`; client VM clock bị trôi về `2026-12-07T23:30:00Z`, Java log có `CertificateNotYetValidException`. Laptop công ty UTC đúng và trình duyệt truy cập tốt.

**Suy luận:** **đồng hồ của runtime** không nằm trong validity window, không phải cần trust CA mới. Nếu cert expired thực, đồng hồ vẫn đúng, nguyên nhân có thể là issuance/rotation.

**Xác minh:** UTC host/container, NTP status qua owner, leaf/intermediate notBefore/notAfter, certificate deployment time. Không đổi system date thủ công trên production để “fix”; cơ chế time-sync và cert rotation thuộc owner.

## 39. Tình huống G — JDK bảo mật mới chặn CA chain thuật toán yếu

**Triệu chứng:** Trước JDK upgrade Java chạy tốt; sau upgrade chỉ một legacy payment endpoint fail. Truststore đúng root. Certpath log cho thấy `Algorithm constraints check failed` đối với intermediate được ký bằng thuật toán/key không đạt security baseline.

**Suy luận:** **trust anchor có không đồng nghĩa mọi chain hợp lệ**, JDK có thể từ chối algorithm theo `jdk.certpath.disabledAlgorithms`/`jdk.tls.disabledAlgorithms`. Cần so exact cert chain, JDK version/security properties và security policy.

**Xác minh:** chain signature algorithms/key size, provider, approved baseline và candidate modern chain. Owner PKI/server thay cert/chain, không bỏ disabledAlgorithms hoặc downgrade TLS production theo đoán. Kiểm old/new JDK trên môi trường kiểm soát với cùng peer/SNI trước khi rollout.

## 40. Tình huống H — Corporate TLS inspection tạo chứng thư khác origin

**Triệu chứng:** Java workload trong VPC đi qua `https.proxy.corp`, cert Java thấy có Issuer `Corp Inspection CA`. Một máy không qua proxy thấy cert do public CA ký; `curl` trên laptop vẫn OK vì OS đã tin inspection CA.

**Suy luận:** **peer TLS mà Java kiểm là thiết bị inspection**, không phải origin CA chain. Java cần policy approved đối với intercept CA hoặc thay kiến trúc egress qua owner; không tự bypass proxy vì có thể phá kiểm soát dữ liệu.

**Xác minh:** JVM/http-client proxy configuration, CONNECT tunnel vs TLS interception, actual leaf/issuer/SAN tại Java, organization-issued root fingerprint, traffic owner và trust scope. Không import cert không rõ nguồn, không mở direct Internet để “test” nếu chính sách không cho phép.



## 41. Tình huống I — Server mTLS từ chối client certificate

**Triệu chứng:** Java client trust root của server, có thể đọc server chain; sau khi client gửi cert mTLS, server trả TLS alert `bad_certificate` hoặc `certificate_unknown`. Client log `Received fatal alert: bad_certificate`. Server gateway logs báo client certificate issued by an untrusted CA.

**Suy luận:** lỗi **server kiểm client cert**, khác với Java client kiểm server certificate PKIX. Không giải quyết bằng cách import thêm server leaf vào Java truststore.

**Xác minh:** Java KeyManager đã chọn alias/client cert nào, clientAuth EKU, client cert chain intermediates, server truststore allowed client CAs, peer identity/mTLS policy và alert direction. Chỉ owner security/PKI điều chỉnh client identity/trust, không tắt `clientAuth` requirement để workaround.

## 42. Tình huống J — Client keystore đúng file nhưng Java không chọn alias

**Triệu chứng:** Client `keytool -list` thấy `PrivateKeyEntry` nhưng mTLS server log `client certificate required`, Java JSSE log không gửi cert hoặc gửi empty chain. Keystore có nhiều aliases và accepted issuer constraints không khớp.

**Suy luận:** **có private key entry không nghĩa client đã trình certificate**. KeyManager selection phụ thuộc key algorithm/signature scheme, issuer requests, alias/SSLContext/app config.

**Xác minh:** key material store được app thực đọc, alias selection debug, server CertificateRequest acceptable authorities, certificate EKU/SAN/validity, provider. Không xuất private keys và không cài đặt custom KeyManager trả alias bất kỳ trên production chỉ để ép kết nối.

## 43. Tình huống K — OCSP/CRL policy gây lỗi khi responder bị cô lập

**Triệu chứng:** Trên JDK và ứng dụng có **revocation checking đã được bật**, client `CertPathValidatorException: UNDETERMINED_REVOCATION_STATUS` hoặc log OCSP response timeout. Certificate chain và root trust anchor đều đúng; outbound network policy chặn OCSP responder domain.

**Suy luận:** vấn đề có thể là **khả năng tra trạng thái thu hồi** theo security policy, không phải CA không được tin. Nhưng đừng suy mọi PKIX đều do OCSP: nhiều setups không bật revocation checking.

**Xác minh:** exact revocation config/provider, responder URLs, proxy/DNS/TCP/TLS đến OCSP, logs có request/status/error, cert serial và CRL/OCSP time. Owner PKI/network xử lý responder reachability theo chính sách; không tắt revocation global để qua lỗi.

## 44. Tình huống L — Container image mới thiếu corporate CA

**Triệu chứng:** Deployment v1 JDK image đã cài trust anchor, v2 dùng base image slim mới không có CA đó. Chỉ Pods v2 PKIX fail; Service URL, peer certificate/SNI không đổi.

**Suy luận:** đây là **runtime trust distribution drift** qua image/revision, không phải server suddenly revoked. Nếu cả 2 image dùng same CA external mounted truststore thì giả thuyết này yếu; cần kiểm effective paths.

**Xác minh:** deployment revision/image digest, `java.home`, mounted store path/alias/fingerprint, JSSE trust manager logs của v1/v2, actual SSLContext. Owner build platform/PKI cập nhật image/mount theo baseline; không copy `cacerts` thủ công giữa pods không kiểm soát.

## 45. Tình huống M — Một LB replica phục vụ chain cũ

**Triệu chứng:** Java lúc thành công, lúc `PKIX path building failed` sau certificate renewal. DNS trả nhiều A records; `openssl s_client` khi ép từng peer IP nhưng giữ SNI thấy replica A gửi leaf+intermediate mới, replica B vẫn gửi leaf cũ hoặc thiếu intermediate.

**Suy luận:** **TLS terminator/replica certificate chain không đồng nhất**, không nhất thiết JVM TrustManager thay ngẫu nhiên. Connection pooling có thể che một phần.

**Xác minh:** actual peer IP/ingress identity, fingerprint/serial/chain per replica, LB rollout timeline, new connection vs pooled, server log và truststore runtime. Owner ingress reload/cert deployment có rollback; không import cả certificates cũ/mới vào truststore bừa bãi.

## 46. Tình huống N — Reactor Netty native TLS khác JSSE probe

**Triệu chứng:** Java `HttpsURLConnection` probe với default JSSE thành công, nhưng production Spring WebClient dùng Reactor Netty + native OpenSSL/custom `SslContext` fail handshake. `javax.net.debug` trong production không có log trustmanager expected.

**Suy luận:** **client SSL provider/trust manager khác**, nên JSSE probe thành công không phủ định lỗi application. Đây có thể là CA file custom, provider trust semantics hoặc certificate pinning/hostname validation khác.

**Xác minh:** Reactor Netty `SslContextBuilder`/provider config, configured trust material/certificate pinning, actual peer/SNI, transport-specific logs và exception causes. Không thay app thành insecure trust manager; dùng controlled test với **cùng provider và cấu hình** sau khi baseline Java đã được xác nhận.

## 47. Tình huống O — Protocol/ALPN failure bị gắn nhãn “certificate lỗi”

**Triệu chứng:** Java gRPC channel báo `SSLHandshakeException: handshake_failure`/`no_application_protocol`, không có nested certpath cause. Packet/log cho thấy TLS negotiation hoặc ALPN `h2` không khớp với gateway chỉ hỗ trợ `http/1.1` trên listener hiện tại.

**Suy luận:** đây **không phải bằng chứng PKIX path thiếu**, dù Java exception thuộc TLS handshake. Import CA không sửa ALPN hoặc TLS protocol overlap.

**Xác minh:** actual port/listener, supported TLS versions/cipher/signature groups, ALPN protocols, server/gateway HTTP2 config, SNI, transport logs. Không nới TLS ciphers yếu hoặc disable hostname validation để chữa protocol mismatch.

## 48. Tình huống P — Java thấy HTTP 502 nhưng PKIX lỗi ở gateway→backend

**Triệu chứng:** Java checkout gọi ingress qua TLS, handshake và cert validation **thành công**, nhận `HTTP 502`. Envoy ingress logs cho request ID `req-P15`: `upstream_transport_failure_reason=certificate verify failed` khi gateway mở TLS connection tới backend; backend app không thấy HTTP request.

**Suy luận:** **PKIX/CA trust lỗi ở upstream gateway**, Java checkout chỉ nhận HTTP error từ gateway. Import backend CA vào Java checkout truststore là **sửa sai thành phần**; cần owner gateway xem upstream trust config, SNI/SAN, cert chain và xDS.

**Xác minh:** client Java SSL logs chứng minh downstream TLS OK, gateway `UF`/upstream TLS cert-validation log, backend cert/SNI và gateway trust anchors, request ID/timestamps. Không tắt `verify_subject_alt_name` hoặc TLS validation tại gateway.

### 48.1. Tổng hợp 16 tình huống A–P

| Ca | Điểm lỗi hoặc giả thuyết | Bằng chứng mấu chốt |
| --- | --- | --- |
| A | Intermediate thiếu | Server-sent chain chỉ leaf, root JVM được tin |
| B | Private root chưa có ở JVM | Actual truststore thiếu approved root |
| C | Custom store sai đường | Override path/mount, empty trust anchors |
| D | SNI/virtual host sai | Server chọn default certificate |
| E | Hostname SAN sai | URL host không nằm trong SAN |
| F | Clock/certificate validity | notBefore/notAfter so với UTC JVM |
| G | JDK disabled algorithm | CertPath algorithm constraints log |
| H | TLS inspection | Java thấy chain do corporate proxy ký |
| I | Server từ chối client cert | mTLS peer alert/server trust logs |
| J | Client không chọn key alias | KeyManager/CertificateRequest selection |
| K | Revocation status không xác định | OCSP/CRL checking enabled + responder log |
| L | JDK image CA drift | v1/v2 effective truststore khác |
| M | LB replicas chain khác | Peer IP→certificate fingerprint/chain |
| N | Native TLS/custom TrustManager | Reactor/Netty SSLContext khác JSSE |
| O | ALPN/protocol mismatch | Không có certpath cause, negotiation log |
| P | PKIX ở gateway upstream | Java nhận HTTP 502, Envoy upstream TLS fail |



## 49. Bài thực hành tổng hợp: cùng HTTPS endpoint, ba nguyên nhân khác nhau

### 49.1. Môi trường và giới hạn

Đây là lab **đọc/log/kiểm public cert metadata**, không yêu cầu chỉnh hệ thống sản xuất. Giả định:
 
- Namespace `shop` có Java service `checkout-0` dùng JDK runtime `/opt/java/openjdk`.
- Java gọi `https://payments.internal.example/api/health` bằng `HttpsURLConnection` trong lab.
- Endpoint nằm sau HTTPS gateway, backend có hai replicas.
- Log source Java, gateway TLS và certificate metadata đã được owner cung cấp **sau khi redact**.
- Có quyền tạo một `GET /api/health` đọc-only tới môi trường test, thời gian timeout giới hạn.
- Không được import CA, thay truststore hoặc tắt verification trong môi trường đang điều tra.

**Mục tiêu:** phân tích causal chain, xác định JVM/peer/chain, chọn đúng hypothesized cause và đề xuất cách đo thêm không ảnh hưởng bảo mật.

### 49.2. Chốt mẫu biên bản trước khi thử

```text
run_id=JAVA-TLS-PKIX-001
UTC window=2026-12-08T09:14:00Z to 09:16:00Z
source Pod=checkout-0, namespace=shop, JDK vendor/version=record actual
URL host=payments.internal.example, port=443, path=/api/health
actual peer IP=record from Java/connection
proxy path=record direct / CONNECT / TLS inspection / mesh gateway
TLS SNI=payments.internal.example
truststore source=record effective Java SSLContext
test budget=one GET; connect 3s, read 12s; no retries/flood
data policy=no private keys, no passwords, no bearer tokens, redacted logs
```

Không coi các trường giá trị giả định là cấu hình một cluster hiện có. Khi actual peer IP thay theo DNS/LB/IPv6, cập nhật run ID hoặc thêm cột theo peer để tránh trộn certificates khác nhau.

### 49.3. Thu client exception chính xác

```text
[Client: checkout-0, 09:14:02Z, req=lab-001]
ResourceAccessException: I/O error on GET request
Caused by: SSLHandshakeException: PKIX path building failed
Caused by: ValidatorException: PKIX path building failed
Caused by: SunCertPathBuilderException:
  unable to find valid certification path to requested target
```

**Câu hỏi:** Kết quả HTTP là 500 hay 000? **Đáp án:** chưa có HTTP response trong exception này. App có thể tự trả 500 cho caller khác, nhưng TLS request outbound tới payments **chưa hoàn tất**. Muốn mô tả đúng phải nói "TLS handshake/certificate validation failed", không tự gán server payments trả HTTP 500.

### 49.4. Đọc chain và runtime trust evidence

```text
[Actual peer for lab-001]
SNI=payments.internal.example
server-sent chain:
  [0] Leaf: SAN=DNS:payments.internal.example
      Issuer=CN=Corp Intermediate 2026
      Validity=2026-10-01..2027-10-01
  [1] no intermediate

[Java process]
java.home=/opt/java/openjdk
javax.net.ssl.trustStore=/app/security/approved-trust.p12
Store type=PKCS12
Trust anchor (verified read-only)=CN=Corp Root 2025
Certpath:
  issuer Corp Intermediate 2026 not found among available candidates
```

**Lời giải dataset 1:** SNI/SAN đúng, leaf còn hạn, root của đúng JVM được tin, nhưng served chain thiếu intermediate. Khả năng cao **gateway thiếu intermediate**. Xác nhận intermediate public cert chính thức từ PKI, đúng AKI/signature, và xem từng gateway replica trước khi đề nghị owner phục vụ full chain. **Không cần** import leaf làm trusted cert để vượt lỗi.

### 49.5. Dataset 2 — Root/private CA chưa nằm trong truststore

```text
[Client: checkout-0, req=lab-002]
SSLHandshakeException → PKIX path building failed

[Peer]
Leaf SAN=payments.internal.example
Sent chain leaf → Corp Intermediate 2026
Intermediate Issuer=Corp Root 2025

[Runtime]
Actual store=/app/security/approved-trust.p12
Loaded trust anchors: PublicRoot-A, PublicRoot-B
No Corp Root 2025; no alternative approved trust anchor
```

**Lời giải:** khác dataset 1, server đã gửi intermediate; actual Java store **không có approved corporate root**. Cần PKI owner xác nhận CA fingerprint/chain rồi phân phối trust anchor **theo policy** cho đúng Java runtime/SSLContext, không thay server certificate chỉ vì Java không trust private CA. OpenSSL/curl trên host có thể thành công nhờ CA khác, không bác bỏ kết luận.

### 49.6. Dataset 3 — Trust đúng nhưng certificate SAN sai

```text
[Client: checkout-0, req=lab-003]
SSLHandshakeException:
  No subject alternative DNS name matching payments.internal.example found

[Peer]
Leaf SAN=DNS:gateway.internal.example
Chain validates to trusted Public Root

[Request]
URL host=payments.internal.example
SNI=payments.internal.example
Actual peer gateway listener=10.20.0.15:443
```

**Lời giải:** certificate path có thể trust thành công, nhưng **endpoint identity sai**. Có thể gateway phục vụ sai cert/SNI route, leaf không liệt kê service hostname hoặc client dùng tên không đúng contract. Không import CA giải quyết SAN mismatch và không tắt hostname verifier.

### 49.7. Dataset 4 — Java client nhận HTTP 502 do gateway PKIX upstream

```text
[Checkout client]
TLS handshake to gateway: successful
HTTP response to GET: 502, request-id=lab-004

[Gateway access log]
  502 upstream_transport_failure_reason=certificate verify failed
  upstream peer=10.30.0.24:8443
  SNI to backend=payments-backend.internal.example
  backend app request log=none
```

**Lời giải:** điểm validate thất bại là **gateway→backend TLS hop**, không phải Java→gateway. Java checkout đã nhận HTTP response; không cần import backend CA vào checkout truststore. Owner gateway phải kiểm upstream chain/SNI/trust config với đúng backend peer, security approval và request ID.

### 49.8. Bốn phép kiểm có thể lặp trong lab

```bash
# Bước A: xác định JDK/JRE trong đúng container có quyền:
java -version

# Bước B: quan sát served public chain từ đúng path/hostname:
keytool -printcert -sslserver payments.internal.example:443 -rfc

# Bước C: OpenSSL đối chứng với SNI và hostname:
openssl s_client -connect payments.internal.example:443 \
  -servername payments.internal.example \
  -showcerts -verify_return_error \
  -verify_hostname payments.internal.example </dev/null

# Bước D: probe Java đúng provider/trust policy, giữ verification:
java -Djavax.net.debug=ssl,handshake,trustmanager \
  -Djava.security.debug=certpath \
  TlsProbe https://payments.internal.example/api/health
```

`TlsProbe` là class Java đã được cung cấp ở mục 25; trong lab phải có source và compiler/phép chạy phù hợp. `keytool`/OpenSSL cùng hostname vẫn có thể dùng khác proxy/CA; dữ liệu là **đối chứng**, không phải proof Java đang dùng các stores đó. Nếu debug chưa được duyệt, dùng logs/dataset mô phỏng và không chạy dòng D trên service thật.

### 49.9. Worksheet phải điền

| Dữ liệu | Dataset 1 | Dataset 2 | Dataset 3 | Dataset 4 |
| --- | --- | --- | --- | --- |
| Client nhận HTTP response? | Không | Không | Không | Có, 502 |
| Server chain vấn đề? | Thiếu intermediate | Chain đầy đủ | Đúng chain nhưng sai identity | Upstream gateway cần kiểm |
| Truststore JVM thiếu CA? | Không theo dữ kiện | Có | Không theo dữ kiện | Không thuộc checkout |
| Hostname SAN? | Khớp | Khớp | Sai | Gateway SNI/back-end unknown |
| Điểm nghi lỗi | Gateway served chain | Java client trust | Gateway cert/SNI | Gateway upstream TLS |
| Owner | Ingress/PKI | Platform/PKI | Ingress/app service identity | Gateway/security |

**Bài học:** các dataset có thể dùng cùng từ “SSL lỗi” ở alert/báo cáo nhưng **điểm phải sửa khác nhau**. Chỉ bổ sung CA cho client hợp lệ ở dataset 2 (sau approval và xác minh root), không phải công thức chung.

### 49.10. Kiểm lại sau thay đổi đã được phê duyệt

Tạo run ID mới, giữ cùng app URL hostname, SNI, actual peer/route và JVM/SSLContext (hoặc ghi rõ nếu upgrade có chủ đích). Kiểm:
 
1. Server/ingress gửi leaf+intermediates đúng trên **mọi replicas**.
2. JSSE certpath/TrustManager chấp nhận một path hợp lệ tới approved CA.
3. SAN/hostname verification vẫn **đang bật**; thử negative hostname test trong lab phù hợp.
4. Nếu mTLS, server vẫn yêu cầu client certificate theo policy và client identity đúng.
5. TLS handshake hoàn tất; HTTPS GET endpoint đã phê duyệt trả status/response đúng; nếu gRPC kiểm trailers.
6. Không có regressions từ CA import mở rộng trust hoặc weak algorithm enablement.
7. Khi image/truststore được rotate, các live processes/connection pools được xác nhận nạp config mới theo kế hoạch.

**Không** coi một `HTTP 200` sau khi dùng insecure TrustManager là hậu kiểm đạt. Điều kiện bắt buộc là **verification vẫn đầy đủ** và request đi đúng endpoint.



## 50. Bài tập tự kiểm tra có lời giải

### Bài 1 — `SSLHandshakeException` có luôn là lỗi truststore?

**Đáp án:** không. Nó bao trùm nhiều lỗi trong TLS handshake: PKIX path, hostname, protocol/cipher mismatch, client certificate/mTLS, peer alerts. Cần nested cause/JSSE debug thay vì chỉ class ngoài.

### Bài 2 — `PKIX path building failed` có chứng minh thiếu root CA?

**Đáp án:** không. Có thể intermediate thiếu, truststore sai/empty, algorithm/name constraints hoặc peer/chain khác. Đối chiếu root/chain/TrustManager/path builder logs.

### Bài 3 — Browser thành công, Java fail

**Đáp án:** browser có thể tin OS CA/cache intermediate còn Java truststore khác. Cần cùng network, hostname/SNI/peer, compare CA/trust policy và JSSE logs; không kết luận server healthy cho mọi clients.

### Bài 4 — Root không xuất hiện trong `openssl s_client -showcerts`

**Đáp án:** thường bình thường. Root thường là trust anchor phía client, server không bắt buộc gửi root. Cần leaf+necessary intermediates và root trusted locally.

### Bài 5 — Server chỉ gửi leaf do Intermediate CA ký

**Đáp án:** thiếu intermediate có thể khiến Java không build được path dù root trusted. Kiểm issuer/AKI/SKI/signature, actual served chain và TrustManager; owner server phục vụ intermediate phù hợp.

### Bài 6 — `keytool -list -cacerts` trên laptop thấy Corp Root

**Đáp án:** chưa chứng minh service container Java tin root. Phải xác định app `java.home`, truststore override/custom SSLContext và loaded trust anchors.

### Bài 7 — JVM property trỏ `/app/trust.p12` nhưng file mount ở `/app/certs/trust.p12`

**Đáp án:** effective store path sai, có thể empty trust anchors/loading error. Kiểm mounts, path/type/provider, startup config; không mặc định fallback sang `cacerts`.

### Bài 8 — `trustAnchors parameter must be non-empty`

**Đáp án:** nghi TrustManager/truststore không có trust anchors hoặc store load sai. Kiểm actual store contents/type/path/config, không mặc định server thiếu intermediate.

### Bài 9 — `keystore` có client private key, sao PKIX server còn fail?

**Đáp án:** client keystore cung cấp identity để trình cert khi mTLS, không đồng nghĩa client truststore có approved CA để kiểm server. Hai hướng cần kiểm riêng.

### Bài 10 — Server alert `bad_certificate` sau client Certificate message

**Đáp án:** có thể server không tin client issuer/identity, client chain sai, clientAuth EKU/validity không phù hợp. Cần server logs và JSSE alert direction; không tự thêm server CA vào client truststore.

### Bài 11 — `certificate_required` nhưng Java có PrivateKeyEntry

**Đáp án:** KeyManager có thể không chọn cert do alias, accepted issuer, key algorithm, EKU, keystore/SSLContext config. Presence của entry không chứng minh đã gửi.

### Bài 12 — Java gọi HTTPS bằng IP, SAN chỉ chứa DNS name

**Đáp án:** hostname verifier thường cần SAN `iPAddress` match IP literal; DNS SAN không tự match IP. Nên dùng service hostname đúng contract/SNI hoặc cert có SAN đúng, không tắt verification.

### Bài 13 — SAN không khớp nhưng CA root đã được tin

**Đáp án:** trust path và hostname verification là hai kiểm tra khác nhau. Import CA mới không sửa SAN; xác định URL host, SNI, server cert identity.

### Bài 14 — SNI bị thiếu, LB trả default certificate

**Đáp án:** ghi SNI trong ClientHello, URL hostname, certificate chain trả về từng listener; lỗi có thể là wrong virtual host, không nhất thiết CA thiếu.

### Bài 15 — `notBefore` sau current UTC JVM

**Đáp án:** certificate chưa có hiệu lực theo clock thực tế, có thể clock drift hoặc cert deploy quá sớm. Kiểm node UTC/NTP và validity; không đổi giờ máy thủ công trên production.

### Bài 16 — Intermediate expired nhưng leaf vẫn còn hạn

**Đáp án:** path có thể fail vì intermediate validity/alternate cross-sign. Kiểm toàn chain và builder choices, không chỉ leaf expiry.

### Bài 17 — CertPath báo `Algorithm constraints check failed`

**Đáp án:** JDK security policy không chấp nhận thuật toán/key/chain. Kiểm `jdk.certpath.disabledAlgorithms` và certificate algorithm, owner PKI thay chain đúng chuẩn; không bỏ algorithm restrictions.

### Bài 18 — Leaf chỉ có EKU `clientAuth` nhưng dùng cho HTTPS server

**Đáp án:** có thể không hợp lệ cho TLS serverAuth theo policy; kiểm EKU/KeyUsage và issued cert purpose, không import leaf làm root để bỏ qua.

### Bài 19 — Intermediate có `CA=false`

**Đáp án:** không phù hợp vai trò CA ký cert con theo Basic Constraints. Kiểm path/cert issuance, owner PKI phát hành đúng CA/cert chain.

### Bài 20 — `UNDETERMINED_REVOCATION_STATUS`

**Đáp án:** nếu revocation checking bật, kiểm OCSP/CRL responder, outbound DNS/proxy/firewall và revocation policy. Không suy từ mọi PKIX và không tắt kiểm tra thu hồi bừa bãi.

### Bài 21 — `openssl verify` OK nhưng Java vẫn fail

**Đáp án:** OpenSSL dùng CAfile/chain/provider/policy khác Java. So actual runtime truststore, JSSE certpath, algorithm constraints, SNI/peer và client SSLContext.

### Bài 22 — `openssl s_client -showcerts` in leaf và root

**Đáp án:** output phản ánh chain server gửi trong phiên đó; không tự chứng minh intermediate đúng hoặc Java verify. Root server-sent không thay thế trust anchor local.

### Bài 23 — `keytool -printcert -sslserver` in cert có chứng minh handshake OK?

**Đáp án:** không. Công cụ có thể chỉ trích cert từ kết nối, không chứng minh Java app default/custom TrustManager và hostname verifier chấp nhận; còn đường proxy khác nữa.

### Bài 24 — `curl -k` chạy được, Java fail PKIX

**Đáp án:** `curl -k` bypass checks, nên không phải validation success; chỉ có thể là phép chẩn đoán riêng trong lab nếu được phép, **không là giải pháp**. Tiếp tục xác minh chain/CA đúng với secure verification.

### Bài 25 — Java truststore đã thêm root, process cũ vẫn fail

**Đáp án:** SSLContext/TrustManager có thể đã được tạo/cache tại startup, app sử dụng custom context, hoặc import nhầm file. Kiểm effective store/runtime và reload semantics; restart phải có owner approval.

### Bài 26 — Một replica ingress PKIX fail, replica khác tốt

**Đáp án:** nghi certificate chain/rotation/SNI khác nhau theo LB backend. So public peer IP, leaf serial/fingerprint, intermediate chain per replica, app new-vs-reused connections.

### Bài 27 — HTTP/2/gRPC báo `no_application_protocol`

**Đáp án:** có thể ALPN `h2` negotiation mismatch, không có nested PKIX cause. Kiểm listener/gateway ALPN/TLS protocol, không import CA theo đoán.

### Bài 28 — Java TLS 1.3 pcap không thấy Certificate message

**Đáp án:** TLS 1.3 mã hóa nhiều handshake messages sau ServerHello, nên pcap thường không xem được certificates; dùng JSSE/endpoint logs/`s_client` để thu chain.

### Bài 29 — TLS TCP handshake thành công nhưng `No subject alternative DNS name matching`

**Đáp án:** TCP/network reachability có bằng chứng, lỗi endpoint identity ở TLS. Kiểm Host/SNI/SAN và certificate issuance, không sửa route.

### Bài 30 — Client Java thành công với `HttpsURLConnection` nhưng WebClient fail

**Đáp án:** WebClient có thể dùng Reactor Netty native provider/custom SSLContext khác. So client library/provider, configured trust material, proxy/SNI và production error cause.

### Bài 31 — Java process có `javax.net.ssl.trustStore` nhưng Apache HttpClient vẫn dùng khác

**Đáp án:** Apache client có thể tạo custom SSLContext/TrustStrategy/store; property JVM không phải lúc nào là effective config. Đọc app client builder và logs theo quyền.

### Bài 32 — Chỉ Java container fail còn host Java succeed

**Đáp án:** runtime/vendor/version/cacerts/image/mount, DNS/proxy hoặc route khác. Phải kiểm actual peer và truststore trong container, không sửa host CA store.

### Bài 33 — Java nhìn issuer `Corporate TLS Inspection CA`

**Đáp án:** có thể traffic đi TLS inspection proxy; khác chain origin. Kiểm proxy mode, SNI, corporate PKI approved CA, actual peer/path và trust policy, không bypass egress controls tùy tiện.

### Bài 34 — Gateway có 502, client Java SSL success

**Đáp án:** có thể gateway gặp upstream TLS cert failure và trả 502; điểm cần sửa là gateway trust/SNI/upstream chain, không phải Java checkout truststore.

### Bài 35 — Gateway Envoy log `upstream_transport_failure_reason=certificate verify failed`

**Đáp án:** đánh dấu TLS validation ở gateway→upstream; kiểm per-hop certificate/trust chain và request ID. Không tự suy Java client→gateway PKIX fail.

### Bài 36 — Mở `javax.net.debug=all` trên production được không?

**Đáp án:** không như bước mặc định; có thể gây quá tải và rò metadata/secrets. Ưu tiên targeted `ssl,handshake,trustmanager`/certpath ở replica/lab được phép, cửa sổ ngắn, redaction và retention.

### Bài 37 — JSSE debug không có handshake trong Netty native TLS

**Đáp án:** provider có thể không dùng JSSE cho TLS đó; dùng transport-specific diagnostics và actual configured SSLContext, không khẳng định request không có TLS.

### Bài 38 — CertPath log nói issuer không tìm thấy một lần

**Đáp án:** builder có thể thử nhiều candidates/paths. Cần toàn bộ decision/result và chain/trust anchors, không chốt missing intermediate chỉ từ một dòng log.

### Bài 39 — Sau sửa, một GET 200 đã đủ chưa?

**Đáp án:** cần xác nhận TLS cert verification + hostname verification vẫn bật, app đang dùng đúng JVM/SSLContext, multiple replicas, mTLS auth, HTTP/gRPC outcome, negative security tests và no trust expansion ngoài scope.

### Bài 40 — Hãy viết kết luận khi thiếu quyền đọc truststore

**Đáp án:** nói “observed SSLHandshakeException PKIX builder failure; served chain/issuer/peer X đã quan sát, nhưng effective JVM trust anchors chưa được xác minh vì thiếu quyền. Không khẳng định root CA thiếu. Yêu cầu platform/PKI owner cung cấp read-only trust-manager/store evidence.” Không tự nâng quyền hoặc import CA.



## 51. Câu hỏi thường gặp trong vận hành Java TLS

### 51.1. Tôi nên import certificate nào để hết `PKIX path building failed`?

Không nên chọn cert để import **trước khi xác nhận nguyên nhân**. Nếu server thiếu intermediate, ưu tiên server phục vụ đầy đủ intermediate chain. Nếu Java thực sự chưa tin corporate root, PKI/security owner cần xác nhận fingerprint/issuance và phạm vi trust anchor trước khi phân phối. Import leaf của endpoint tùy tiện có thể phá trust model và lỗi lại khi cert renew.

### 51.2. Tại sao `curl` thành công nhưng Java không?

`curl` có thể dùng OS CA bundle/Schannel/OpenSSL, proxy settings và DNS/IPv4/IPv6 khác. Java có riêng JDK truststore và có thể custom SSLContext. Phải cân bằng source network, SNI/Host, peer IP, CA policy và HTTP stack; thành công ở một công cụ không phủ định lỗi ở công cụ kia.

### 51.3. Có thể dùng chứng thư server-sent root làm trust anchor không?

Không tự động. Một root/CA được phép tin phải được **security/PKI owner kiểm chứng độc lập**, không tin root chỉ vì một endpoint trên mạng gửi. Một attacker cũng có thể gửi self-signed chain; Java phải kiểm anchors đã được cấp phép.

### 51.4. Mọi `PKIX path building failed` đều do thiếu CA?

Không. Intermediate thiếu, chain khác, truststore sai/empty, expired/algorithm/path constraints hoặc interception proxy khác có thể khiến builder không tạo path. Đọc root causes, chain và debug trước khi khẳng định.

### 51.5. Sao tôi không thấy `javax.net.ssl.trustStore` trong logs?

Ứng dụng có thể không log system properties, dùng default store hoặc custom SSLContext/Netty OpenSSL. Không thấy field không nghĩa không có TLS trust. Thu targeted diagnostic từ client configuration/TrustManager theo quyền, tránh full JVM properties dump chứa secrets.

### 51.6. Sau import CA vào `cacerts` có cần restart ứng dụng?

Tùy implementation/lifecycle: TrustManager/SSLContext đã được khởi tạo có thể **giữ trust anchors đã nạp**; một số client tự reload nhưng nhiều ứng dụng không. Đừng tự restart production; xác nhận app/client reload behavior với owner, quản lý rollout/rollback và hậu kiểm.

### 51.7. Tôi có thể thử `curl -k` hay `TrustAll` trên production không?

**Không dùng làm fix hoặc bằng chứng secure connection.** `-k` và all-trusting managers loại bỏ kiểm chứng danh tính/chain; dễ mở đường cho man-in-the-middle. Nên thu chain/PKIX logs và test với CA approved. Nếu một thử nghiệm bypass validation được phép trong isolated lab, phải ghi rõ **verification disabled** và không suy thành system healthy.

### 51.8. Nếu CN đúng nhưng SAN không có thì sao?

Hostname verification hiện đại thường dựa vào **SAN**. Không dựa vào CN fallback vì khác provider/client/version và không an toàn. Owner PKI cấp certificate với SAN đúng cho URL hostname, hoặc client dùng tên phù hợp được phê duyệt.

### 51.9. SNI có luôn bằng HTTP Host không?

Không. SNI là hostname ở TLS ClientHello; HTTP `Host`/`:authority` nằm trong HTTP sau TLS. URL, proxy và client custom configuration có thể làm chúng khác. Cần kiểm cả hai khi có virtual-host routing và hostname mismatch.

### 51.10. Có thể lấy certificate từ TLS 1.3 packet capture không?

TLS 1.3 mã hóa phần lớn handshake, bao gồm Certificate sau ServerHello. Pcap thông thường không thể hiển thị chain như TLS1.2 clear handshake. Dùng JSSE debug, keytool/openssl endpoint probe hoặc TLS termination logs; không thu TLS session secrets trái phép.

### 51.11. Tại sao `openssl verify` OK nhưng JDK 21 từ chối?

OpenSSL có trust store, signature algorithm policy, path-building và revocation settings khác. JDK/security properties có thể từ chối chain hoặc truststore Java thiếu root/issuer dù OpenSSL CAfile đúng. So actual JDK/properties và chain, không suy “JDK 21 bị bug” trước khi kiểm.

### 51.12. Revocation checking có luôn bật mặc định không?

Không thể trả lời giống nhau cho mọi Java/provider/application. Một số config không bật, một số bật theo PKIX parameters/properties/enterprise requirements. Phải đọc effective revocation policy và error logs. Không tắt OCSP/CRL để vượt `UNDETERMINED_REVOCATION_STATUS` khi đó là kiểm soát bắt buộc.

### 51.13. JVM báo `Received fatal alert: bad_certificate`, CA của server sai?

Không nhất thiết; alert đến từ **peer** có thể nghĩa server từ chối **client cert mTLS**. Xem JSSE produced/consumed alert direction và server TLS validation logs, không chỉ client exception message.

### 51.14. Tại sao chỉ một Pod trong cùng Deployment fail?

Pod có thể chạy image/JDK/truststore mount khác, DNS peer khác, SSLContext tạo trước rotation hoặc TLS LB replica khác. So actual runtime config, cert fingerprints và request identity per Pod/peer, không restart toàn Deployment trước khi xác định.

### 51.15. Một HTTP 502 từ gateway có nghĩa Java đã bị SSLHandshakeException?

Không. Java có thể đã hoàn tất TLS và nhận **HTTP 502**, trong khi gateway gặp certificate-validation failure ở hop upstream. Phải phân biệt per-hop TLS sessions và response provenance bằng gateway logs/traces.

### 51.16. Khi nào tôi có thể báo “PKIX đã được giải quyết”?

Khi **đúng Java process/provider và URL/SNI** hoàn tất TLS với certificate chain/hostname verification vẫn bật, approved trust anchors được dùng, không giảm algorithm/revocation/mTLS constraints, end-to-end app response đúng, negative security tests vẫn fail hợp lý và các relevant replicas/connections đã được hậu kiểm.

## 52. Mẫu biên bản điều tra lỗi JSSE/PKIX

Báo cáo đủ chất lượng giúp nhóm PKI, ứng dụng và network biết **cert path nào JVM đã kiểm**, **trust anchor nào được mong đợi**, **nguyên nhân bị loại ở bước nào**, và nếu thiếu quyền quan sát thì phần nào vẫn chưa chắc.

```text
INCIDENT ID / UTC WINDOW / timezone:
SERVICE_NAME: NETWORK_TROUBLESHOOTING
Service/app owner, impact, affected Pod/node/replicas:
Application URL hostname, port, path, method:
Actual DNS A/AAAA answers, source IP, peer IP:port:
Direct/proxy/mesh/gateway route and TLS termination hop:
HTTP client library and TLS provider (JSSE/native OpenSSL/custom):
Java vendor/version/build, effective java.home, image digest:
SSLContext/TrustManager/KeyManager source:
Effective trustStore path/type/provider (NEVER password):
KeyStore/client certificate identity if mTLS (redacted public metadata):
Exception top class, full redacted nested causes:
TLS alert produced/consumed and handshake stage:
Observed SNI, HTTP Host, URL hostname, expected SAN:
Server-sent leaf+intermediate cert subjects/issuer/serial/fingerprints:
Leaf/intermediate validity, EKU, KU, BasicConstraints/AKI/SKI:
Approved trust anchor fingerprint and provenance:
Path-building/validation log reason and constraints:
JDK certpath/TLS disabled algorithms and revocation mode:
Runtime trust manager loaded trust anchors (redacted evidence):
Server proxy/ingress certificate selection and LB replica:
JSSE debug/trustmanager/certpath log window/retention:
Client TCP connect/TLS/HTTP status, app request ID:
Peer/gateway TLS handshake logs and mTLS alert direction:
Old vs new connections, pooling/resumption/retry:
Comparison curl/OpenSSL/keytool with exact options and limitations:
Observations vs hypotheses vs unknowns:
Security owner approval of CA/cert/trust changes and rollback:
Post-change valid TLS check and negative verification tests:
Owner handoff and confidence level:
```

### 52.1. Báo cáo tốt: thiếu intermediate tại gateway

> “Trong run `JAVA-TLS-PKIX-001`, Java checkout-0 JDK đang chạy gọi `https://payments.internal.example:443` và ném `SSLHandshakeException` với nested `SunCertPathBuilderException: unable to find valid certification path`. JSSE debug cho thấy server gửi leaf với Issuer `Corp Intermediate 2026` nhưng không có intermediate; TrustManager của đúng Java process đã nạp approved `Corp Root CA`. Java hostname trong URL/SNI và SAN của leaf trùng, validity còn hạn. Bằng chứng hỗ trợ mạnh **gateway TLS terminator thiếu intermediate chain** cho peer/SNI này. Cần gateway/PKI owner cung cấp full chain đúng, sau đó xác minh trên từng ingress replica bằng Java probe giữ hostname verification. Chưa có căn cứ tắt TLS validation hoặc import leaf làm trust anchor.”

### 52.2. Báo cáo chưa đạt

> “Java báo PKIX nên CA nào cũng được; hãy chạy `curl -k`, thêm TrustAll Manager và sửa `cacerts` của server đến khi hết.”

Sai vì không biết JVM/client runtime, truststore hiệu lực, actual peer, chain/identity, mTLS, và đề nghị bypass bảo mật nghiêm trọng. `curl -k` trả thành công không chứng minh chain được tin hay tránh man-in-the-middle.

### 52.3. Giao đúng owner và đúng bằng chứng

| Điểm được khoanh | Owner | Dữ liệu cần bàn giao |
| --- | --- | --- |
| Missing intermediate at ingress | Gateway/TLS platform, PKI | Actual served chain/issuer/SNI/replica |
| Private root absent in JVM | Java platform/PKI/security | Effective truststore, approved CA fingerprint |
| Wrong truststore path/provider | Deployment/app platform | Runtime args/mounts/TrustManager debug |
| SAN/SNI mismatch | Service owner/ingress/PKI | URL host, SNI, SAN, cert selection |
| Expired/not yet valid | PKI/clock/platform | UTC timeline and cert dates |
| Algorithm restrictions | PKI/security/JDK platform | Actual algorithm, JDK policy, approved baseline |
| Client mTLS cert not accepted | Client identity/server security | Directional alert, client cert chain/EKU |
| OCSP/CRL unavailable | Security PKI/network | Revocation mode, responder DNS/TCP/logs |
| Gateway upstream PKIX → HTTP 502 | Gateway mesh/edge | Request ID, upstream TLS validation logs |
| TCP connect failed before TLS | Network/routing/firewall | SYN/SYN-ACK/route/firewall evidence |

Nếu không đủ quyền đọc truststore/JSSE logs, nói rõ **không xác minh được trust anchors**, yêu cầu owner trích đúng dữ liệu, không tự nâng quyền.

## 53. Hậu kiểm sau thay đổi được phê duyệt

Khi owner có change ID và rollback plan:
 
1. Ghi **điều gì được thay**: served intermediate chain, CA trust distribution, client URL hostname, gateway cert/SNI hoặc mTLS identity.
2. Tạo run ID mới, giữ cùng app traffic/source network, destination hostname/SNI và so versions nếu có chủ ý nâng JDK.
3. Kiểm JSSE certificate path success **không có bypass**, hostname/SAN correct, JDK crypto policy và revocation mode unchanged ngoài change.
4. Kiểm TLS session ở **đúng hop** gặp lỗi trước đó: Java→gateway, proxy→backend hay server mTLS client verification.
5. Kiểm positive HTTPS request và **negative tests có kiểm soát trong lab**: CA không được tin phải fail, hostname sai phải fail, client cert không hợp lệ bị reject theo policy.
6. Kiểm multi-replica, IPv4/IPv6/selected LB peers nếu incident phân bố; dùng time/cert fingerprints để tránh trộn.
7. Kiểm connection pool/new handshakes trong rollout; existing sessions thành công **không chứng minh** new connections đã đúng.
8. Theo dõi error rate/latency/CPU/log volume và khả năng rollback khi import root mở rộng trust ngoài dự kiến.

**Không gọi là hậu kiểm PASS** nếu HTTP 200 chỉ đạt sau khi xóa `javax.net.ssl.trustStore` cho JVM fallback về public roots khác policy, thêm all-trusting manager, tắt hostname validation hoặc downgrade TLS không có security approval.

## 54. Những sai lầm chẩn đoán phổ biến và cách sửa

| Sai lầm | Vì sao sai | Thay bằng |
| --- | --- | --- |
| “`curl` OK nên PKIX Java là bug.” | Trust path/JVM/proxy khác | Cùng JVM/peer/SNI, compare trust anchors |
| “Root không được server gửi nên server sai.” | Root thường không gửi | Kiểm intermediates và client trust anchor |
| “PKIX fail = import leaf.” | Có thể thiếu intermediate/algorithms, pinning rủi ro | Xác định root cause, PKI-approved CA |
| “SNI và hostname verification là một.” | Một cái chọn cert, cái kia kiểm identity | Ghi cả URL host/SNI/SAN |
| “`keytool -list -cacerts` trên host chứng minh app trust.” | Keytool/JDK khác, app custom context | Effective runtime trust manager/store |
| “`bad_certificate` do server leaf.” | Peer alert có thể từ chối client mTLS | Directional TLS logs và server reason |
| “TLS 1.3 pcap không có certificate = server không gửi.” | TLS 1.3 encrypted handshake | JSSE/keytool/SSL server logs |
| “Cert còn hạn nghĩa chain hợp lệ.” | Intermediate/constraints/EKU/revocation | Full path/certpath validation |
| “Thêm root xong không cần kiểm SAN.” | Trust và identity tách biệt | Hostname verification vẫn bật |
| “HTTP 502 = Java SSLHandshakeException.” | TLS lỗi có thể ở gateway upstream | Per-hop response origin |
| “Debug `all` tốt hơn.” | Ồn, rủi ro dữ liệu/performance | Targeted short-window debug |
| “Restart toàn cluster để nạp cert.” | Dễ gây outage/mất evidence | Scope/caching/rollout được duyệt |

## 55. Checklist hoàn thành và điều cần nhớ

Một cuộc điều tra **SSLHandshakeException/PKIX trong Java** đủ chất lượng khi:

1. **Chốt source và scope:** service, JDK runtime, Pod/node, request URL/hostname/port, error rate, time UTC.
2. **Đọc nguyên nhân sâu nhất:** `SSLHandshakeException` có nested PKIX builder/validator, SAN, protocol, cipher hay mTLS peer alert nào.
3. **Tách DNS/TCP/TLS/HTTP:** actual A/AAAA/peer/proxy, SYN/SYN-ACK, handshake stage, HTTP status/trailers nếu có.
4. **Xác định chính xác TLS hop:** Java→server/proxy, sidecar→gateway, gateway→backend; không gộp nhiều TLS sessions.
5. **Quan sát server-sent leaf và intermediates** ở đúng SNI/Host/IP:port/replica bằng công cụ có quyền.
6. **Đối chiếu certificate path X.509:** issuer/AKI/SKI, signature, root trust anchor, Basic Constraints, KU, EKU, validity và name constraints.
7. **Tìm đúng effective JVM truststore/SSLContext**, không nhầm OS/browser/curl CA hoặc `cacerts` của host với process Java.
8. **Kiểm SAN/hostname/SNI** độc lập với CA path; không dùng HostnameVerifier bypass.
9. **Kiểm JDK security policy** về disabled algorithms, TLS protocols, revocation, CA rotation và client cert mTLS.
10. **Dùng JSSE/certpath debug có phạm vi** khi được duyệt, không dump key material, full system properties hoặc secrets.
11. **Phân biệt runtime/provider libraries**: JSSE vs Netty native/OpenSSL, Spring/Apache/OkHttp/gRPC custom trust managers.
12. **Xem vấn đề deployment**: JDK image, CA bundle/mounts, readiness, service proxy, certificate rollover và connection pooling.
13. **Dùng đối chứng có kiểm soát**: Java secure probe, `openssl -verify_hostname`, `keytool` và logs cùng peer, ghi giới hạn từng tool.
14. **Không hạ bảo mật:** không `curl -k` làm fix, không TrustAll, không vô hiệu TLS hostname/certpath/revocation hoặc tự import unknown CAs.
15. **Nêu ranh giới rõ và mức chắc chắn:** thiếu intermediate, CA root chưa có, SAN sai, algorithm constraint, mTLS direction, gateway upstream hoặc dữ liệu chưa đủ.
16. **Giao đúng owner** cùng chain/trust evidence đã redact, exception root cause, URL/SNI/peer/clock, rollback và change scope.
17. **Hậu kiểm verification vẫn bật:** đúng Java runtime, trusted path/hostname hợp lệ, app HTTP/gRPC outcome, mTLS negative policy tests và multi-replica rollout.

**Điểm cốt lõi:** `SSLHandshakeException` cho biết TLS gặp vấn đề nhưng **không tự chỉ ra CA nào hoặc hệ thống nào phải sửa**. `PKIX path building failed` nghĩa Java **không xây dựng được một đường chứng thư hợp lệ tới trust anchor theo chính sách đang áp dụng**; không đồng nghĩa mọi root CA đều thiếu. Chỉ khi xác định **JVM thật, peer/SNI thật, server-sent chain, truststore/SSLContext thật, certpath rejection reason và TLS hop tạo lỗi**, ta mới khoanh đúng nguyên nhân. Đó là thực hành **NETWORK_TROUBLESHOOTING**: kiểm DNS → IP/routing → TCP → TLS → HTTP bằng chứng cứ, giữ nguyên kiểm chứng danh tính và chỉ sửa khi có phê duyệt cùng kế hoạch rollback.
