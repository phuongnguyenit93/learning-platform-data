# Luân chuyển chứng thư và cập nhật truststore khi vận hành

Một HTTP client gọi `https://api.partner.example` vẫn hoạt động lúc 08:00. Đến 09:00, đối tác thay TLS certificate; các request mở kết nối mới bắt đầu lỗi `SSLHandshakeException: PKIX path building failed`, trong khi một số request trên HTTP/2 connection cũ vẫn trả `200 OK`. Đội vận hành thử restart service, lỗi bùng lên trên toàn bộ instances vì tất cả connection đều phải thực hiện TLS handshake lại. Đây không chỉ là một sự cố “certificate hết hạn”: nó có thể là **CA chain được thay**, **truststore không cập nhật**, **SNI/hostname không đúng**, hoặc **SSLContext/connection pool chưa được luân chuyển đúng vòng đời**.

Bài thuộc chương **TLS và proxy** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: thiết kế HTTP client tin cậy từ URI, header, HTTP method, response và xác thực đến timeout, retry, quản lý kết nối và quan sát. Mục tiêu của bài là tổ chức một đợt **luân chuyển chứng thư TLS** (certificate rotation) và **cập nhật truststore** cho JDK `HttpClient`, Spring `RestClient`/`WebClient`, trong cả luồng kết nối trực tiếp và kết nối qua proxy, mà không tắt kiểm tra chứng chỉ hoặc làm gián đoạn các request đang chạy.

> **Nguyên tắc vận hành:** Khi thay **CA/trust anchor**, phân phối trust mới cho client **trước** khi server chuyển sang chuỗi chứng thư mới; giữ một khoảng thời gian chồng lấn được kiểm soát; kiểm chứng bằng **TLS handshake mới**; và chỉ loại trust cũ sau khi mọi client/connection còn phụ thuộc đã hội tụ. **Đổi file truststore trên đĩa không bảo đảm SSLContext hay các socket đang mở tự cập nhật.**

Các tên miền `*.example`, certificate, đường dẫn và thời hạn trong bài là dữ liệu minh họa. Không dùng các thao tác `trustAll`, `insecureSkipVerify` hoặc tắt hostname verification trong production.

## 1. Phân biệt leaf certificate, certificate chain, trust anchor và private key

TLS xác thực máy chủ bằng một chuỗi chứng thư X.509. Một kết nối tới đối tác có thể dùng:

```text
Client gọi https://api.partner.example:443
             |
             v
Server trình bày:
  Leaf certificate: SAN=DNS:api.partner.example
             |
             v
  Issuing intermediate CA: Partner Issuing CA 2026
             |
             v
Client xây và kiểm tra đường dẫn chứng thực tới:
  Trust anchor: Partner Root CA
  (được client tin cậy qua truststore hoặc trust manager)
```

Cần phân biệt:

| Thành phần | Dùng để làm gì? | Thường nằm ở đâu? |
| --- | --- | --- |
| **Leaf/server certificate** | Gắn public key của server với DNS name/IP và phạm vi sử dụng | Server hoặc TLS terminator trình bày khi handshake |
| **Intermediate CA** | Ký leaf hoặc CA khác, xây đường dẫn tới trust anchor | Server thường trình bày chain trung gian; đôi khi client có cache |
| **Root CA/trust anchor** | Nguồn tin cậy đầu vào cho thuật toán xác minh chứng thư | Truststore của JVM/client/OS hoặc trust manager |
| **Private key của server** | Chứng minh server sở hữu khóa khớp với public key trong leaf | HSM/secret manager/server keystore; **không** nằm trong client truststore |
| **Truststore** | Chứa các certificate/CA được phép làm trust anchor theo policy | PKCS12, JKS, PEM bundle hoặc trust configuration riêng |
| **Keystore chứa private key** | Chứa chứng chỉ và khóa riêng của chủ thể thực hiện TLS authentication | Server keystore; với mTLS, **client keystore** |
| **SSLContext/trust manager** | Quyết định cách handshake, chọn trust anchors và thực hiện xác minh | Instance được khởi tạo trong tiến trình HTTP client |

Một truststore có certificate hợp lệ chưa đủ để chứng minh server an toàn. Client còn phải xác minh **chuỗi chữ ký, hiệu lực thời gian, giới hạn CA/basic constraints, key usage, thuật toán và hostname qua SAN** theo chính sách TLS thực tế. Ví dụ leaf có SAN `api.billing.example` nhưng request tới `api.partner.example` vẫn phải bị từ chối dù cả hai dùng chung root CA.

RFC 5280 mô tả việc dựng và xác minh certification path. Trust anchor là **đầu vào tin cậy** của thuật toán; root CA có thể được cung cấp dưới dạng self-signed certificate, nhưng việc xác minh danh tính hostname của HTTPS là một bước bổ sung theo quy tắc HTTPS/JSSE.

### Thay leaf khác với thay CA

- **Leaf được gia hạn dưới cùng chuỗi CA đã tin:** thường **không cần sửa client truststore**; server phải trình bày chain đúng, SAN phù hợp, certificate còn hiệu lực.
- **Đổi intermediate nhưng vẫn xây được chain tới root đang tin:** client có thể không cần thêm root, nhưng server phải phân phối intermediate đúng; cần test path building thật.
- **Đổi root/trust anchor sang CA mới:** mọi client liên quan phải **tin root mới trước cutover**, nếu không handshake mới có thể thất bại.
- **Đổi từ một private CA sang CA công khai:** phải xác định truststore client có chứa bộ public roots cần thiết hay không; custom truststore chỉ có private CA có thể **không có** public roots.
- **Đổi public key hoặc public-key pin:** ngoài CA path, ứng dụng có certificate/public-key pinning cần update pin và backup pin **trước** đổi khóa.

Không nhập bừa server leaf vào truststore như giải pháp mặc định khi thiếu intermediate. Làm vậy thường tạo một loại trust/pinning ngầm rất khó luân chuyển; giải pháp ưu tiên là sửa **server certificate chain** hoặc quản lý CA trust anchor đã phê duyệt.

## 2. Keystore và truststore: ai xác thực ai?

Trong kết nối HTTPS thông thường, HTTP client xác thực **server certificate**:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTPS server
    C->>S: TLS ClientHello, SNI=api.partner.example
    S-->>C: Certificate chain + handshake messages
    Note over C: TrustManager kiểm tra chain,<br/>thời hạn, chính sách và hostname
    C->>S: Hoàn tất handshake nếu hợp lệ
    C->>S: GET /v1/status
    S-->>C: HTTP response
```

Sơ đồ nêu về mặt ý tưởng; thông điệp cụ thể khác nhau giữa TLS 1.2 và 1.3. Không phải mọi handshake đều có cùng số round trips và một TLS session có thể được resumption.

Trong **mutual TLS (mTLS)**, server còn yêu cầu client trình bày client certificate:

| Luồng | Bên trình chứng thư | Bên kiểm tra | Nguồn vật liệu |
| --- | --- | --- | --- |
| Server authentication | HTTPS server/proxy | HTTP client | Server keystore + client truststore |
| Client authentication (mTLS) | HTTP client | Server/proxy | Client keystore + server truststore cho **client CA** |
| TLS giữa reverse proxy và backend | Backend hoặc proxy tùy hướng | Peer tương ứng | Trust/keystore riêng của từng leg |
| HTTPS tới chính proxy | HTTPS proxy | HTTP client | Trust policy cho **proxy TLS** |
| TLS sau HTTP CONNECT | API server phía sau tunnel | HTTP client | Trust policy cho **API server**, không tự động là proxy CA |

**Không trộn hai công việc:** luân chuyển **client certificate và private key** cần cập nhật keystore/key manager, còn luân chuyển **server CA** cần cập nhật truststore/trust manager. Với mTLS, phải phối hợp cả **đầu đối diện** đang kiểm tra client certificate. Nếu server chưa tin client CA mới, chỉ đổi keystore ở client sẽ làm handshake thất bại.

Một password của PKCS12 bảo vệ nội dung store ở trạng thái lưu trữ, **không thay** các cơ chế quản lý bí mật/HSM, phân quyền file và quản lý truy cập. Public CA certificate không phải secret; private key và client secret là dữ liệu cực kỳ nhạy cảm.

## 3. Timeline: vì sao TLS certificate đổi mà các kết nối cũ vẫn chạy?

TLS certificate chain được trao đổi/xác minh khi tạo **một TLS connection/session** trong handshake. HTTP/1.1 keep-alive hoặc HTTP/2 có thể dùng lại kết nối đó cho nhiều request sau khi certificate trên server được thay. Sự kiện certificate file thay đổi **không retroactively xác minh lại mọi socket**.

```text
08:00  Client truststore đang tin Root A.
08:01  Mở TCP/TLS tới backend dùng Leaf-A -> Root A; handshake OK.
08:05  Tái sử dụng HTTP/2 connection; GET tiếp tục thành công.
09:00  Backend đổi sang Leaf-B -> Root B, nhưng client chưa tin Root B.
09:01  Các request reuse connection 08:01 vẫn có thể thành công.
09:02  Socket cũ đóng; tạo TLS connection mới -> PKIX failure.
09:05  Một số instances lỗi, số khác vẫn thành công do pool khác nhau.
```

Như vậy **TLS certificate rotation ≠ connection rotation**. Các đồng hồ cần xét:

- **Certificate validity:** `notBefore/notAfter` của leaf/intermediate và chính sách kiểm tra chain.
- **Truststore rollout:** lúc trust mới được phân phối tới từng instance.
- **SSLContext creation/reload:** lúc tiến trình bắt đầu dùng trust managers mới.
- **Connection max lifetime/idle eviction:** lúc kết nối cũ bị thay bằng kết nối mới.
- **TLS session resumption:** một số trường hợp giảm full handshake; phải kiểm tra chính sách thực tế nếu dùng để xác minh certificate rotation.
- **Proxy/LB drain:** khi TLS endpoint cũ ngừng nhận connection mới và kết thúc connections đang hoạt động.

**Một GET thành công trên client đang chạy không chứng minh truststore mới đúng.** Trong canary hãy buộc một **connection/TLS handshake mới bằng client/pool mới, tới đúng hostname và SNI**, đồng thời theo dõi các connection cũ được drain an toàn.

## 4. Chiến lược xoay CA không gián đoạn: trust trước, server sau

Nếu đối tác chuyển từ **Root A** sang **Root B** và có thể vận hành giai đoạn chồng lấn, dùng quy trình *expand → switch → contract*:

```mermaid
flowchart TD
    A["1. Thu thập chain mới và xác minh nguồn CA"] --> B["2. Tạo trust bundle A+B"]
    B --> C["3. Triển khai A+B đến mọi HTTP client"]
    C --> D["4. Khởi tạo SSLContext/pool mới và test handshake tới B"]
    D --> E{"Mọi client đã tin B?"}
    E -->|Chưa| C
    E -->|Rồi| F["5. Chuyển server/LB sang cert chain B"]
    F --> G["6. Monitor TLS handshake, 4xx/5xx và connection drain"]
    G --> H{"Đã hội tụ và qua rollback window?"}
    H -->|Chưa| G
    H -->|Rồi| I["7. Loại Root A nếu không còn dependency, rollout trust B"]
```

| Giai đoạn | Client trust | Server chain | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Trước thay đổi | A | A | Kết nối bình thường |
| Expand trust | **A + B** | A | Kết nối cũ và mới với A vẫn ổn |
| Canary | A + B | B tại test endpoint | Có thể tạo **handshake mới** tới B |
| Switch | A + B | B | Cả traffic mới và traffic cũ theo chính sách drain |
| Contract | B (nếu A hết dùng) | B | Thu hẹp trust sau khi xác minh không còn dependency |

Mốc thời gian chồng lấn **không phải lấy từ DNS TTL**. Nó phải bao gồm triển khai tất cả instances, thời gian connection còn được dùng, session resumption policy, giai đoạn rollback và những consumer ít traffic. Nếu có instances offline hoặc batch jobs chỉ chạy hàng đêm, phải đưa chúng vào inventory.

**CA bị xâm phạm cần xử lý khác:** không tiếp tục tin CA bị compromise chỉ để bảo đảm zero downtime. Khi security yêu cầu thu hồi trust ngay, chấp nhận và điều phối sự gián đoạn có kiểm soát; cô lập credentials/đường mạng và triển khai trust mới theo incident response, không áp dụng chồng lấn thiếu giới hạn.

### Chuẩn bị CA chain mới trước cutover

Đối tác cần cung cấp hoặc xác nhận:

1. DNS names/SAN sẽ phục vụ, target port và TLS termination point.
2. Leaf certificate, intermediates và CA chain mới qua kênh **đã được xác thực**.
3. Fingerprint SHA-256/SPKI được xác minh qua nguồn độc lập nếu phân phối nội bộ.
4. Thời điểm cert B bắt đầu phục vụ, giai đoạn dual-chain/rollback (nếu có), thời điểm cert A ngừng.
5. Có thay private key, key algorithm, TLS versions/cipher suites, SNI hay mTLS policy không?
6. Danh sách môi trường production, staging, proxy, region/availability zones; trust cần cập nhật ở những clients nào?
7. Kênh escalation khi handshake failure tăng và trách nhiệm của mỗi bên.

Không tải CA certificate từ URL chưa kiểm chứng rồi thêm vào truststore vì thấy HTTP client báo PKIX error. Đó là cách biến một lỗi kết nối thành một điểm mở rộng lòng tin không kiểm soát.


## 5. Chuẩn bị truststore PKCS12 với cả CA cũ và CA mới

JDK có công cụ `keytool` để xem/import X.509 certificate. Một quy trình kiểm soát thay đổi nên tạo **truststore phiên bản mới**, kiểm tra nội dung rồi phân phối theo cơ chế cấu hình/secret đã được phê duyệt. Đừng sửa trực tiếp file `$JAVA_HOME/lib/security/cacerts` của một image đang chạy: thay đổi khó tái hiện, có thể bị mất khi nâng JDK và làm ảnh hưởng mọi HTTP client trong process.

Ví dụ trên shell Linux/Unix, giả sử:

- `/etc/myapp/tls/partner-v1.p12` đã có **Root A**.
- `/run/approved-ca/partner-root-b.pem` là **Root B được xác minh qua nguồn tin cậy**.
- Password truststore được cung cấp qua input bảo mật (không ghi trực tiếp vào lệnh).

```bash
# Làm việc với bản sao VERSIONED; không ghi đè store production.
cp /etc/myapp/tls/partner-v1.p12 \
   /etc/myapp/tls/partner-v2.p12

# Kiểm tra Root B do bên có thẩm quyền phê duyệt.
keytool -printcert \
  -file /run/approved-ca/partner-root-b.pem \
  -v

# Import thêm Root B (không thay thế Root A).
# keytool có thể hỏi password và xác nhận trust; KHÔNG dùng -noprompt
# cho nguồn chứng chỉ chưa xác minh.
keytool -importcert \
  -alias partner-root-b-2026 \
  -file /run/approved-ca/partner-root-b.pem \
  -keystore /etc/myapp/tls/partner-v2.p12 \
  -storetype PKCS12

# Kiểm tra CA A + B vẫn có trong store sau import.
keytool -list -v \
  -keystore /etc/myapp/tls/partner-v2.p12 \
  -storetype PKCS12
```

Trước khi phê duyệt, so sánh **SHA-256 fingerprint** và subject/issuer/SKI/AKI của chứng thư mới với fingerprint được trao đổi trên kênh **độc lập và xác thực**. Không tin chỉ mỗi `CN` hoặc filename. Xác nhận đây là CA đúng policy, không phải leaf bất kỳ hoặc CA được gửi đến từ một endpoint chưa xác thực.

Một truststore chỉ chứa Root A + Root B **không tự chứa** tất cả public roots trong Java mặc định. Nếu client cũng gọi những public HTTPS services khác, dùng **trust policy riêng theo dependency** hoặc phối hợp anchors có kiểm soát; đừng âm thầm thay toàn bộ default truststore rồi gây lỗi cho dịch vụ khác. Ngược lại, nhập CA nội bộ vào truststore toàn JVM làm **mở rộng lòng tin** sang những origin khác, cần đánh giá rủi ro.

### Đặt password/permission và phiên bản an toàn

- Dùng secret injection, cơ chế bảo vệ password hoặc đọc qua file descriptor theo khả năng nền tảng. Tránh `-storepass ...` trên command line vì nó có thể xuất hiện trong lịch sử shell/process list.
- Giới hạn quyền file (ví dụ owner process, mode `0600` nếu phù hợp), quản lý phân phối qua immutable artifact/secret.
- Tạo `partner-v2.p12` hoàn chỉnh và validate trước, rồi mới thay cấu hình/symlink hoặc deploy phiên bản mới; không cho HTTP client đọc file đang ghi dở.
- Lưu manifest/checksum, certificate fingerprints, ngày phát hành, người phê duyệt và rollback version; không lưu private key vào kho source.
- Nếu Kubernetes Secret được mount qua symlink, phải hiểu cơ chế cập nhật của volume và cách ứng dụng/watcher nạp lại; đổi file không tự tái tạo SSLContext.
- Nếu source trust là PEM bundle cho Netty, ghép **chỉ các CA được phép tin**, không đưa nhầm private key vào bundle.

### Kiểm tra chain ngoài mạng

```bash
# Đường truyền thực tế, đúng SNI/hostname. Kết quả phụ thuộc trust
# OpenSSL của máy chạy lệnh, KHÔNG phải truststore JSSE mặc định.
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -showcerts </dev/null

# Test chain/hostname theo file CA PEM được phê duyệt riêng.
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -verify_return_error \
  -verify_hostname api.partner.example \
  -CAfile /etc/myapp/tls/partner-approved-roots.pem </dev/null
```

Không tự động suy ra Java đã tin certificate mới chỉ vì `openssl s_client` trả exit code thành công: OpenSSL có thể sử dụng **CAfile khác**, TLS provider khác hoặc đường proxy khác so với JVM. Ngược lại, nếu server trình bày thiếu intermediate, log `verify error` là bằng chứng nên kiểm tra **chain server gửi** trước khi nhập thêm trust anchors.

## 6. JSSE: truststore nạp vào `SSLContext` khi khởi tạo

JDK `HttpClient` có thể dùng một `SSLContext` riêng cho từng dependency. Mẫu Java 17+ dưới đây tải store PKCS12, khởi tạo `TrustManagerFactory`, rồi tạo HTTP client với context mới:

```java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerHttpClientFactory {

    public static HttpClient create(
            Path truststorePath, char[] truststorePassword)
            throws Exception {

        KeyStore truststore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(truststorePath)) {
            truststore.load(input, truststorePassword);
        }

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(truststore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(null, trustManagers.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

Ví dụ sử dụng `null` key managers, vì **chỉ xác thực server**. Nếu đối tác yêu cầu mTLS thì phải truyền key managers từ **client keystore** (xem mục 9). Java `HttpClient` thực hiện hostname verification theo cấu hình an toàn mặc định; **không** sửa properties nội bộ để tắt endpoint identification.

Cảnh báo về vận hành:

- `truststore.load(...)` và `TrustManagerFactory.init(...)` lấy nội dung **ở thời điểm tạo**. Sau đó file `.p12` thay đổi không làm trust managers đang dùng tự đọc lại.
- `SSLContext` mới không tự thay SSLContext đang nằm trong `HttpClient` cũ.
- Kết nối TCP/TLS đang mở có thể tiếp tục dùng session cũ; để test trust mới phải tạo **TLS handshake mới**.
- `HttpClient` có cơ chế quản lý connections nội bộ; tạo client mới cho thế hệ trust mới giúp tránh dùng chung connection pool cũ, nhưng client cũ phải được **drain và giải phóng resource** theo API của JDK đang dùng.
- Kết nối đã khởi tạo không tự bị kết thúc chỉ vì trust mới đã loại một CA; trong security incident cần quy trình ngắt connection/đóng client cũ nghiêm ngặt.

### Biến hệ thống `javax.net.ssl.trustStore` có giới hạn gì?

Có thể cấu hình default JSSE truststore khi **khởi động JVM**:

```text
-Djavax.net.ssl.trustStore=/etc/myapp/tls/partner-v2.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Password nên được cấu hình qua cơ chế secrets phù hợp; tránh lộ trong process args. Cấu hình default truststore có thể ảnh hưởng **nhiều thư viện** trong process, không chỉ request tới Partner API. Một file truststore được chỉ định nhưng không tồn tại có thể dẫn đến truststore không phù hợp/rỗng theo JSSE, **không bảo đảm fallback** về `cacerts`; đừng mặc định JVM sẽ tự chuyển sang public CA roots.

Nếu ứng dụng đã có default SSLContext, việc thay system property **sau khởi tạo** không phải cơ chế hot reload chuẩn. Cách triển khai rõ nhất là cung cấp SSLContext riêng/connector riêng, hoặc restart/rolling deployment được kiểm soát khi không có cơ chế nạp lại đã kiểm chứng.

### Tại sao không dùng trust-all TrustManager?

```java
// Anti-pattern: tuyệt đối KHÔNG dùng trong production.
// TrustManager "accepts everything" khiến chain invalid cũng được chấp nhận.
// Tắt cả hostname verification càng làm MITM dễ dàng hơn.
```

Một trust manager chấp nhận mọi certificate biến TLS thành mã hóa **không có xác thực đối tác**. Request có access token, client secret, dữ liệu tài chính có thể bị thu thập bởi người xen giữa. Cần giải quyết root cause: truststore, chain, SAN/SNI, clock hoặc proxy; không “khôi phục uptime” bằng cách bỏ kiểm tra bảo mật.

## 7. Spring `RestClient`: dùng đúng SSLContext/SSL bundle theo dependency

Spring `RestClient` và `RestTemplate` là abstraction HTTP client; chúng không độc lập quản lý certificate chain mà dựa vào `ClientHttpRequestFactory` và HTTP transport thực tế (JDK, Apache HttpClient 5, v.v.).

Ví dụ dùng factory JDK đã tạo ở mục 6:

```java
import java.nio.file.Path;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

final class PartnerRestClientFactory {
    static RestClient fromTruststore(
            Path truststore, char[] password) throws Exception {

        var jdk = PartnerHttpClientFactory.create(
                truststore, password);

        return RestClient.builder()
                .baseUrl("https://api.partner.example")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }
}
```

Mỗi HTTP client có thể có truststore riêng theo nhà cung cấp và origin được phê duyệt. Hãy tái sử dụng `RestClient`/transport theo vòng đời cấu hình thay vì tạo một pool mới cho **từng request**. Khi nâng truststore, xây client mới rồi **chuyển tham chiếu các request mới** sang client mới; để client cũ hoàn tất các requests đang chạy hoặc xử lý khẩn cấp theo chính sách.

Spring Boot có **SSL bundles** để cấu hình trust/keystore theo tên. Ví dụ PEM truststore:

```yaml
spring:
  ssl:
    bundle:
      pem:
        partner-client:
          truststore:
            certificate: "file:/etc/myapp/tls/partner-roots.pem"
```

Boot cung cấp `SslBundles`/`SslBundle` để lấy trust managers/SSLContext, và ở các phiên bản có hỗ trợ tích hợp `RestClientSsl` có thể dùng một bundle để cấu hình `RestClient.Builder`. **Tên API/package của RestClientSsl thay đổi theo thế hệ Boot**, vì vậy ví dụ trên tập trung vào cấu trúc cấu hình và phải tra docs của đúng Boot version khi wiring.

### SSL bundle reload không đồng nghĩa mọi outbound client tự hot reload

Tài liệu Spring Boot mô tả property `spring.ssl.bundle.pem.<name>.reload-on-update=true` cho **consumer hỗ trợ reload**, và nêu các web servers Tomcat/Netty là consumer tương thích. Vì thế:

- **Không kết luận** rằng `RestClient`, `WebClient`, Apache HttpClient hay một `SSLContext` đã được tạo từ `SslBundle` sẽ tự thay trust managers khi file đổi.
- Trong outbound HTTP client cần thiết kế **cơ chế rebuild/replacement theo event cập nhật hoặc rolling restart** nếu transport chưa hỗ trợ live reload rõ ràng.
- Ngay cả web server đã nạp bundle mới, **TLS connection đang mở** không tự handshake lại.
- Quan sát phiên bản bundle đang được **client instance sử dụng**, không chỉ phiên bản file trên đĩa.

Nếu sử dụng Spring Boot Config/Secrets dynamic reload hoặc hot reload riêng, phải test có **handshake mới** sau file change và có strategy giữ/đóng connections cũ. Không dùng “watcher phát hiện file đổi” làm bằng chứng TLS trust thực sự đã chuyển.

## 8. Spring `WebClient`/Reactor Netty: SSL context và pool cùng có vòng đời

Spring `WebClient` có thể dùng Reactor Netty làm transport. Netty có SSL provider riêng, đôi khi dùng OpenSSL native thay vì JSSE; **security property của JVM không nhất thiết điều khiển trust manager do Netty tạo riêng**.

Ví dụ cấu hình `WebClient` tin một PEM bundle của Partner, sử dụng `io.netty.handler.ssl.SslContextBuilder`:

```java
import java.io.File;
import java.time.Duration;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

final class PartnerReactiveHttpClientFactory {
    static WebClient create(File approvedCaPem) throws Exception {
        SslContext ssl = SslContextBuilder.forClient()
                .trustManager(approvedCaPem)
                .build();

        ConnectionProvider pool =
                ConnectionProvider.builder("partner-tls-v2")
                        .maxConnections(40)
                        .maxIdleTime(Duration.ofSeconds(30))
                        .maxLifeTime(Duration.ofMinutes(5))
                        .pendingAcquireTimeout(Duration.ofSeconds(1))
                        .build();

        HttpClient netty = HttpClient.create(pool)
                .secure(spec -> spec.sslContext(ssl)
                        .handshakeTimeout(Duration.ofSeconds(5)))
                .responseTimeout(Duration.ofSeconds(10));

        return WebClient.builder()
                .baseUrl("https://api.partner.example")
                .clientConnector(new ReactorClientHttpConnector(netty))
                .build();
    }
}
```

Giá trị timeout/pool minh họa, phải đặt theo SLA thực tế. `trustManager(approvedCaPem)` cấp trust anchors theo PEM file, **không tự thêm default public CA roots**. Nếu cần cả Root A và Root B, PEM bundle phải chứa CA tương ứng đã được phê duyệt. Nếu chỉ chứa Root B, chưa đến lúc đổi CA mà server còn dùng A, client có thể mất khả năng gọi ngay.

Khi rotate:

1. Nạp PEM **đã xác minh** và tạo `SslContext` mới.
2. Tạo connector/HttpClient với pool hoặc resources được thiết kế để **không reuse TLS connection của thế hệ cũ**.
3. Chuyển các request mới qua client phiên bản mới theo cách thread-safe.
4. Drain requests của client cũ và dispose pool/SSL resources theo lifecycle; không đóng pool giữa các requests.
5. Test handshake mới, kiểm tra hostname/TLS version/cert chain và metrics.

**Đừng chỉ gọi `maxLifeTime(Duration...)` rồi giả định truststore sẽ reload.** Max life ảnh hưởng khả năng reuse connection, không làm thay `SslContext` đã được nạp. Reactor Netty connection provider/event loops có thể được chia sẻ trong app; khi tách pool để rotate cần kế hoạch quản lý resources để không tạo pool leak.

### TLS lỗi cũng có thể xảy ra sau một thời gian im lặng

Một client giữ pool lâu có thể dùng TLS session đã hoàn tất trước certificate cutover. Sau idle timeout hoặc reconnect do server drain, tất cả requests mới mới đồng loạt gặp handshake lỗi. Khi chạy canary, chủ động tạo **new connection**, thử cả HTTP/1.1 và HTTP/2 nếu production dùng cả hai, kiểm tra proxy route và target DNS tương ứng.


## 9. Luân chuyển client certificate cho mTLS: keystore và phía server phải cùng cập nhật

Trong mTLS, HTTP client vừa **xác minh server**, vừa **trình chứng thư của chính nó** khi server yêu cầu. Luân chuyển chứng thư client thường thay certificate, private key và đôi khi cả **client issuing CA**.

```mermaid
sequenceDiagram
    participant C as HTTP client (client cert)
    participant S as API server (server cert)
    C->>S: ClientHello + SNI
    S-->>C: Server certificate chain + yêu cầu client auth
    Note over C: Kiểm tra server CA/truststore và hostname
    C->>S: Client certificate chain + proof of private key
    Note over S: Kiểm tra client CA, identity, policy/ACL
    S-->>C: Handshake thành công hoặc TLS alert
    C->>S: Request HTTP nếu được phép
```

Phân biệt hai vòng đời:

| Thay đổi | HTTP client phải thay gì? | API server phải thay gì? |
| --- | --- | --- |
| API server leaf được gia hạn cùng CA | Thường không cần sửa truststore, chỉ cần test handshake | Thay server key/certificate/chain |
| API server chuyển Root A → Root B | Client truststore A+B trước cutover, rồi B | Trình server chain B |
| Client certificate được gia hạn cùng CA | Client keystore + key managers phải được nạp lại | Thường không đổi client trust CA, nhưng phải test ACL |
| Client chuyển issuing CA X → Y | Client key/cert/chain mới | Server **tin CA Y trước** khi client cutover |
| Cả hai phía đổi CA | Kế hoạch phối hợp cả truststore và keystore | Hai phía trust anchors chồng lấn theo đúng thứ tự |

Ví dụ Java nạp **client keystore** PKCS12 và **server truststore** PKCS12:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MtlsContexts {
    static KeyStore loadPkcs12(Path path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream stream = Files.newInputStream(path)) {
            store.load(stream, password);
        }
        return store;
    }

    public static SSLContext create(
            Path clientKeyStorePath,
            char[] clientStorePassword,
            char[] privateKeyPassword,
            Path trustedServerCaStore,
            char[] trustStorePassword) throws Exception {

        KeyStore clientIdentity =
                loadPkcs12(clientKeyStorePath, clientStorePassword);
        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(clientIdentity, privateKeyPassword);

        KeyStore serverTrust =
                loadPkcs12(trustedServerCaStore, trustStorePassword);
        TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(serverTrust);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                keyManagers.getKeyManagers(),
                trustManagers.getTrustManagers(),
                new SecureRandom());
        return sslContext;
    }
}
```

Chú ý `clientKeyStorePath` chứa **private key và certificate chain** của client, còn `trustedServerCaStore` chứa CA mà client cho phép xác thực server. Hai password có thể khác nhau; không nhúng literal password trong source hoặc command line. `KeyManagerFactory` cần chọn đúng alias nếu một keystore chứa nhiều client identities; JSSE có thể tự chọn alias theo CertificateRequest, nên production cần kiểm tra lựa chọn alias/cert thực tế.

**Bất biến an toàn:** server phải thực thi ánh xạ **client certificate identity → account/tenant/role** chứ không chỉ chấp nhận bất kỳ certificate nào do CA nội bộ ký. Không dùng cùng một client key cho mọi tenants rồi cho rằng mTLS tự phân biệt tài khoản.

### Client certificate bị thu hồi hoặc lộ private key

Khi private key bị lộ, ưu tiên **thu hồi quyền/kết nối và thay khóa ngay** theo security incident procedure. Không giữ certificate cũ lâu chỉ vì muốn cho tất cả clients hoạt động; cần cách phát hiện/khóa client identity, CRL/OCSP nếu hạ tầng hỗ trợ và chính sách ACL. Quy tắc chồng lấn thường dùng cho rotation có kế hoạch **không áp dụng vô hạn** cho key compromise.

## 10. Proxy thay đổi đường TLS như thế nào?

Cấu hình proxy có thể khiến bạn kiểm tra **sai certificate** hoặc cập nhật **sai truststore**. Có bốn sơ đồ phổ biến:

### A. Kết nối HTTPS trực tiếp

```text
HTTP client  -- TCP/TLS -->  api.partner.example
  validates server certificate for api.partner.example
```

Client cần tin CA của API server, kiểm tra SAN cho `api.partner.example`. Đây là trường hợp cơ bản ở các mục trước.

### B. HTTP proxy dùng CONNECT tunnel

```text
HTTP client  -- HTTP CONNECT -->  proxy.corp.example:3128
                           |
                           +-- TCP tunnel --> api.partner.example:443
HTTP client  ===== TLS end-to-end qua tunnel =====> api.partner.example
```

Với **CONNECT tunneling bình thường không bị giải mã**, proxy chỉ chuyển bytes sau khi tunnel được dựng. HTTP client vẫn phải xác minh **certificate của api.partner.example**, không phải certificate của proxy. Proxy authentication (ví dụ HTTP `407`) xảy ra ở tầng proxy, khác với TLS server identity.

Ví dụ JDK `HttpClient` dùng explicit HTTP proxy:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

Ví dụ này không tự cung cấp proxy credentials. Nếu proxy đòi authentication, cấu hình `Authenticator`/transport phù hợp và kiểm tra policy không để `Proxy-Authorization` rò sang origin. Không mặc định mọi Java HTTP client tự đọc biến môi trường `HTTPS_PROXY` giống `curl`.

### C. Corporate TLS interception

Một proxy được tổ chức cho phép có thể **chặn và giải mã TLS**: nó kết thúc TLS từ client, tạo một certificate mới cho `api.partner.example` do CA nội bộ ký, rồi tạo **TLS leg khác** đến API thực.

```text
Client -- TLS (cert do Corporate CA ký) --> Proxy
Proxy  -- TLS (cert do Partner CA ký) --> Partner API
```

Khi đó:

- Client thấy chain do Corporate CA cấp; client chỉ nên tin Corporate CA theo **chính sách được phê duyệt**, không tự thêm “CA nào làm request chạy được”.
- Proxy phải xác minh certificate thật của Partner trên **TLS leg upstream** bằng truststore của proxy.
- TLS endpoint identity, data visibility và audit/compliance boundary thay đổi; có thể không phù hợp với dữ liệu thanh toán hoặc mTLS end-to-end.
- Khi Corporate CA luân chuyển, client truststore cần chồng lấn **Corporate CA cũ + mới**; khi Partner CA luân chuyển, truststore **của proxy** cũng cần cập nhật nếu proxy kiểm tra upstream.
- Không kết luận certificate Partner đã đúng chỉ bằng cách nhìn peer cert từ client: peer có thể là certificate do proxy tự cấp.

Không được tự triển khai TLS interception để vượt chính sách bảo mật. Khi không mong đợi interception mà thấy issuer là Corporate CA, hãy xác nhận với đội network/security; đây cũng có thể là dấu hiệu MITM cần điều tra.

### D. Reverse proxy/load balancer kết thúc TLS

```text
Client -- TLS 1 --> Public gateway/LB
                     |
                     +-- TLS 2 hoặc HTTP --> Backend service
```

Client xác thực **TLS certificate của LB/gateway**, không nhất thiết nhìn thấy certificate của backend. Thay leaf của backend không khiến client truststore thay đổi nếu LB là TLS terminator. Nếu có **re-encryption TLS 2**, LB/mesh là bên phải tin backend CA và kiểm tra backend hostname. Một đợt rotation có thể ảnh hưởng **nhiều TLS legs** với owner và truststore khác nhau.

| Mô hình | TLS certificate nhìn thấy từ HTTP client | Thành phần cần update trust khi CA đích đổi |
| --- | --- | --- |
| Direct HTTPS | Origin server | HTTP client |
| HTTP CONNECT không intercept | Origin server | HTTP client |
| TLS-intercept proxy | Proxy-generated origin certificate | HTTP client cho Corporate CA; proxy cho Partner CA |
| Reverse proxy TLS terminate | Gateway/LB certificate | HTTP client cho gateway CA; gateway cho upstream nếu có TLS |
| Service mesh sidecar mTLS | Có thể là sidecar identity; policy tùy mesh | Các proxy/mesh peers theo trust domain và certificate issuance |

Nếu proxy kết nối bằng HTTPS tới chính nó (HTTPS proxy), còn có **TLS leg client → proxy** riêng trước CONNECT; không nhầm CA dùng xác minh proxy với CA dùng xác minh origin sau tunnel.

## 11. Chẩn đoán TLS failure theo đúng bước handshake

| Triệu chứng | Khả năng gốc | Kiểm tra/khắc phục đúng |
| --- | --- | --- |
| `PKIX path building failed` | Client không xây được chain tới trust anchor được tin | Kiểm tra CA B đã trong đúng truststore được SSLContext dùng, intermediate từ server |
| `unable to find valid certification path` | Missing CA/intermediate hoặc trust manager sai | Xem peer chain, issuer/SKI/AKI, policy trust |
| `CertificateExpiredException` | Leaf/intermediate hết hạn hoặc clock sai | Kiểm tra notAfter, đồng hồ UTC, chain thực tế |
| `CertificateNotYetValidException` | Cert chưa tới notBefore hoặc clock sai | Kiểm tra rollout time và NTP |
| `No subject alternative DNS name matching ...` | URL hostname không nằm trong SAN | Sửa SAN/cert hoặc đúng hostname; không tắt verification |
| `Received fatal alert: bad_certificate` | Peer từ chối certificate được trình (thường mTLS) | Xem client cert/key/chain, EKU, CA và ACL phía server |
| `Received fatal alert: unknown_ca` | Peer không tin certificate/CA của phía còn lại | Xem truststore **của peer** (có thể là proxy/server), không chỉ client |
| `handshake_failure` | TLS version/cipher/algorithm policy hoặc client cert không phù hợp | So sánh protocol/cipher/SSL provider, certificate policy |
| `trustAnchors parameter must be non-empty` | Truststore rỗng hoặc nạp sai file | Kiểm tra path, type, permissions, store entries |
| `SSLPeerUnverifiedException` | Không xác minh được peer identity/pinning | Xem hostname/certificate pinning và origin |
| HTTP `407 Proxy Authentication Required` | Proxy yêu cầu xác thực | Kiểm tra proxy config/auth, không nhập CA tùy ý |
| HTTP `401`/`403` sau TLS thành công | Authentication/authorization ở HTTP layer | Kiểm tra bearer/client identity/scopes; không coi là PKIX failure |

Lỗi có thể được bọc dưới `ResourceAccessException` (Spring sync), `WebClientRequestException` (reactive), `SSLHandshakeException` hoặc `IOException`. Hãy tìm **root cause và bước thất bại**: DNS → TCP/connect → proxy CONNECT → TLS handshake/cert path → HTTP status → response body. Không sửa truststore khi thực tế chỉ là DNS hoặc proxy 407.

### Debug JSSE có kiểm soát

Với ứng dụng JDK/JVM, cờ debug có thể giúp chẩn đoán handshake và path validation:

```text
-Djavax.net.debug=ssl:handshake
-Djava.security.debug=certpath
```

Chỉ bật ở **môi trường test/canary được phép** và trong khoảng thời gian ngắn. Debug TLS có thể tạo log rất lớn và chứa metadata nhạy cảm (hostnames, certificate subjects, session information; tùy cấu hình còn có dữ liệu cần bảo vệ). Không bật key logging/decryption trong production để lấy packet capture nếu chưa có chính sách phê duyệt rõ ràng.

Khi so sánh OpenSSL với JVM, ghi rõ đường proxy, DNS target, CAfile/truststore và SNI đang được dùng. Không có một câu lệnh `openssl s_client` nào tự chứng minh các Java HTTP clients sử dụng cùng trust managers.

## 12. Quan sát và giám sát trước, trong và sau certificate rotation

Không nên đợi `notAfter` chỉ còn một ngày mới bắt đầu gia hạn, cũng không dựa vào cảnh báo expiry của **file PEM** mà bỏ qua certificate **đang được phục vụ** qua LB/proxy.

| Tín hiệu | Cần đo | Tại sao |
| --- | --- | --- |
| Certificate expiry | Days-to-expiry cho mỗi host/port/SNI, từng chain leg | Bắt nguy cơ hết hạn trước sự cố |
| Truststore revision | Hash/version bundle, thời điểm SSLContext nạp, instance ID | Phát hiện instances chưa chuyển trust |
| Actual peer certificate | SHA-256 fingerprint, issuer, SAN, serial, notAfter (metadata) | Biết TLS endpoint nào đang dùng chain nào |
| New handshakes | Handshake successes/failures, certificate-path error categories | Đo khả năng tin CA B thật |
| Connection pool | Active/idle connections, lifetime, HTTP/2 streams, reconnect rate | Phát hiện socket cũ che lỗi |
| Proxy/LB | CONNECT response, proxy certificate chain, backend TLS errors | Chẩn đoán đúng trust domain |
| Request outcome | Error rate theo dependency/route, p95/p99 latency, timeouts | Đo tác động tới API |
| mTLS | Client cert alias/serial và server rejection reason | Phân biệt client-identity rotation với server trust |
| Security events | Unexpected CA, hostname mismatch, revoked cert, pin mismatch | Điều tra MITM/misconfiguration |
| Rollout | Số pods/instances đã nạp trust version mới | Quyết định có thể chuyển B/gỡ A hay chưa |

Từ góc nhìn metrics, dùng labels có cardinality thấp như dependency, environment, trust revision và error category; không đưa full certificate chain, private key, tokens, user IDs hoặc từng serial ngẫu nhiên làm metric label. Certificate metadata có thể ghi vào audit có phân quyền để phục vụ troubleshooting.

### Cảnh báo và tiêu chí SLO

Có thể cấu hình cảnh báo certificate expiry theo mốc tổ chức, ví dụ 45/30/14 ngày, cộng với cảnh báo **số handshake thất bại tăng** và **tỷ lệ instances còn ở trust version cũ**. Các mốc là ví dụ; yêu cầu tuân thủ/certificate lifecycle có thể khác.

Một rollout chỉ nên được coi là thành công khi:

1. Client với trust A+B thực hiện **handshake mới** tới server chain B thành công.
2. Tất cả vùng/instance hoặc batch client trong phạm vi đã dùng đúng trust revision.
3. Không còn lỗi hostname/cert path bất thường và latency không tăng vượt ngưỡng.
4. Các request đang chạy trên connections cũ được drain đúng hạn.
5. Khi gỡ Root A, các dependency còn dùng A được nhận diện; không có outage ngoài phạm vi.


## 13. Kiểm thử xoay CA bằng HTTPS server cục bộ

Để kiểm chứng rotation, một unit test chỉ mock HTTP 200/500 là **chưa đủ**: lỗi trust xảy ra **trước HTTP**, khi TLS handshake. Dùng MockWebServer + `okhttp-tls` để tạo các CA và server certificate ngay trong test, không dùng private key sản xuất.

### JUnit Jupiter: client tin A, tin A+B, rồi chỉ tin B

Ví dụ cho OkHttp/MockWebServer/okhttp-tls 4.x:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.security.cert.X509Certificate;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class CertificateRotationTest {
    static OkHttpClient trusting(X509Certificate... roots) {
        HandshakeCertificates.Builder builder =
                new HandshakeCertificates.Builder();
        for (X509Certificate root : roots) {
            builder.addTrustedCertificate(root);
        }
        HandshakeCertificates tls = builder.build();
        return new OkHttpClient.Builder()
                .sslSocketFactory(
                        tls.sslSocketFactory(), tls.trustManager())
                .build();
    }

    static int getStatus(OkHttpClient client, String url)
            throws IOException {
        Request request = new Request.Builder().url(url).get().build();
        try (Response response = client.newCall(request).execute()) {
            return response.code();
        }
    }

    @Test
    void newTrustMustBeInstalledBeforeCertificateCutover()
            throws Exception {

        HeldCertificate rootA = new HeldCertificate.Builder()
                .certificateAuthority(1).build();
        HeldCertificate rootB = new HeldCertificate.Builder()
                .certificateAuthority(1).build();

        HeldCertificate leafA = new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .addSubjectAlternativeName("127.0.0.1")
                .signedBy(rootA).build();
        HeldCertificate leafB = new HeldCertificate.Builder()
                .addSubjectAlternativeName("localhost")
                .addSubjectAlternativeName("127.0.0.1")
                .signedBy(rootB).build();

        try (MockWebServer serverA = new MockWebServer();
             MockWebServer serverB = new MockWebServer()) {

            HandshakeCertificates serverTlsA =
                    new HandshakeCertificates.Builder()
                            .heldCertificate(leafA).build();
            HandshakeCertificates serverTlsB =
                    new HandshakeCertificates.Builder()
                            .heldCertificate(leafB).build();

            serverA.useHttps(serverTlsA.sslSocketFactory(), false);
            serverB.useHttps(serverTlsB.sslSocketFactory(), false);
            serverA.enqueue(new MockResponse().setBody("A-1"));
            serverA.enqueue(new MockResponse().setBody("A-2"));
            serverB.enqueue(new MockResponse().setBody("B-1"));
            serverB.enqueue(new MockResponse().setBody("B-2"));
            serverA.start();
            serverB.start();

            String urlA = serverA.url("/health").toString();
            String urlB = serverB.url("/health").toString();

            OkHttpClient onlyA = trusting(rootA.certificate());
            OkHttpClient dual = trusting(
                    rootA.certificate(), rootB.certificate());
            OkHttpClient onlyB = trusting(rootB.certificate());

            assertEquals(200, getStatus(onlyA, urlA));
            assertThrows(IOException.class,
                    () -> getStatus(onlyA, urlB));

            assertEquals(200, getStatus(dual, urlA));
            assertEquals(200, getStatus(dual, urlB));

            assertEquals(200, getStatus(onlyB, urlB));
            assertThrows(IOException.class,
                    () -> getStatus(onlyB, urlA));
        }
    }
}
```

Test kiểm tra ba thế hệ **client riêng biệt**, mỗi client có SSL configuration/pool riêng. Kết nối bị từ chối nên được kiểm tra tiếp theo *cause* để chắc thực sự là lỗi chứng thực CA, không phải “cổng test chưa khởi động”. Đây là minh họa kiểm thử đường TLS, **không** chứng minh hot reload của một client đang chạy hoặc hành vi reuse HTTP/2 connection cũ sau khi server đổi certificate; cần test riêng cho hai điều đó.

Không sử dụng `HostnameVerifier` luôn trả `true` hoặc trust-all certificate trong test: như vậy test không thể phát hiện chính lỗi SAN/CA mà production cần chặn.

### Ma trận tình huống test

| Tình huống | Điều cần xác minh |
| --- | --- |
| Renew leaf cùng Root A | New TLS handshake vẫn thành công mà không sửa trust |
| Thay intermediate cùng Root A, server gửi chain đúng | Path building vẫn thành công |
| Server B trước khi client trust B | Handshake fail theo nguyên nhân CA/trust |
| Client A+B gọi cả server A/B | Cả hai chain được chấp nhận trong overlap |
| Client chỉ B gọi server A | Bị từ chối sau contract |
| File truststore đổi nhưng SSLContext không rebuild | Client cũ không tự dùng trust mới |
| Client mới và pool mới | New TLS handshake dùng trust thế hệ mới |
| HTTP/2 connection cũ còn hoạt động | Request reuse có thể không handshake lại |
| Certificate SAN sai hoặc đã hết hạn | Bị từ chối dù CA được tin |
| mTLS server chưa trust client CA mới | Client certificate mới bị server từ chối |
| HTTP CONNECT tunnel | Client vẫn xác minh origin certificate |
| TLS interception có phép | Kiểm tra đúng Corporate CA và leg upstream |
| Proxy 407 | Phân biệt proxy auth lỗi với PKIX |
| Concurrent requests khi rotate | Không rò rỉ pool/SSL resources và không gián đoạn ngoài budget |

Đối với test mTLS cần tạo thêm **client leaf + private key**, cấu hình server yêu cầu client authentication và thử CA X/Y riêng. Khi thay certificate file liên tục dưới tải, kiểm tra thao tác đổi client có atomic, stale connections được drain và không có request mới sử dụng context đang bị dispose.

## 14. Planned rotation, rollback và sự cố CA bị compromise

Một runbook cần phân biệt vòng đời thay chứng thư có kế hoạch với sự cố bảo mật. Khi Root A chỉ **sắp hết hạn**, overlap A+B có thể là chiến lược phù hợp. Khi Root A **bị compromise**, tiếp tục tin A trong nhiều ngày có thể không chấp nhận được.

| Bước rollout | Người chịu trách nhiệm | Bằng chứng cần có |
| --- | --- | --- |
| Inventory | App/Platform/PKI | Hostnames/SNI, cert chains, proxy legs, client instances và batch jobs |
| Xác thực Root B | PKI/Security | Fingerprint được xác nhận qua kênh độc lập, CA policy phù hợp |
| Build A+B | Platform | PKCS12/PEM versioned, nội dung đúng, permissions và checksum |
| Canary new trust | App owners | Fresh handshake với server A và B qua đúng đường mạng |
| Phân phối A+B | DevOps/SRE | Tất cả instances đã nạp **SSLContext thế hệ mới** |
| Cutover server B | Partner/LB owners | Healthy, chain/SAN/TLS policy đúng, không tăng handshake errors |
| Draining | App+Network | Kết nối cũ được đóng có kiểm soát, in-flight requests hoàn tất |
| Remove Root A | PKI/App | Không còn consumer/endpoint hợp lệ cần A; rollback window đã kết thúc |

**Rollback phải xét cả hai chiều**: nếu server trả về chain A nhưng một số clients đã gỡ Root A, rollout sẽ lỗi. Trong planned rotation, đừng gỡ Root A trước khi kết thúc giai đoạn rollback và xác nhận không còn consumer cần nó. Nếu một region/batch job offline chưa cập nhật trust, phải xử lý trước khi chuyển toàn bộ backend sang Root B.

### Security incident: private key hoặc CA đã bị lộ

1. Xác minh phạm vi sự cố và thông báo từ đội bảo mật theo kênh đã xác thực.
2. Cô lập credential/endpoint, chặn hoặc thay trust bị compromise theo mức độ khẩn cấp.
3. Phát hành certificate/key/trust material mới và dùng kênh phân phối có kiểm soát.
4. Đóng hoặc drain khẩn TLS connections cũ theo threat model, dù phải chấp nhận gián đoạn.
5. Thu hồi quyền, rotate secrets/tokens có khả năng bị lộ và thực hiện forensics/audit.
6. Kiểm chứng handshakes và cả HTTP operation outcome sau khắc phục.

**Không kéo dài overlap vô hạn** với CA bị compromise để giữ availability. Cơ chế CRL/OCSP là một phần của chính sách revocation khi được cấu hình/hỗ trợ; không mặc định mọi JSSE/Netty/Apache client tự kiểm tra revocation online cho mọi handshake.

### TLS rotation ảnh hưởng retry và kết quả nghiệp vụ

TLS handshake fail **trước khi HTTP request được gửi trên kết nối đó** thường không tạo side effect cho attempt đó. Nhưng sau một request trước đó, một lỗi connection/read timeout khi proxy/LB drain có thể xảy ra **sau khi backend đã commit**. Do vậy:

- GET/HEAD idempotent có thể retry hữu hạn theo deadline, nhưng retry nhiều lần **không** sửa được truststore sai.
- POST tạo đơn/charge phải có idempotency key hoặc tra cứu trạng thái nếu response mất; không tạo operation ID mới chỉ vì TLS socket bị reset.
- Không kích hoạt retry storm khi hàng trăm clients đều thiếu CA B. Phân loại PKIX/SAN/unknown_ca thành lỗi cấu hình/bảo mật thay vì lỗi tạm thời để retry liên tục.


## 15. Certificate pinning, cross-signing và TLS resumption

Một số ứng dụng còn sử dụng **certificate/public-key pinning** để thu hẹp tập public keys được chấp nhận, ngoài việc xác minh CA và hostname. Pinning tăng độ khó rotation vì một leaf mới hợp lệ theo CA **vẫn có thể bị client từ chối** nếu public key/pin không trùng.

| Thay đổi | Tác động tới CA trust | Tác động tới pinning |
| --- | --- | --- |
| Gia hạn leaf, giữ key và CA cũ | Thường không đổi truststore | SPKI pin có thể vẫn đúng |
| Gia hạn leaf và **đổi public key** | CA trust có thể vẫn đúng | Phải cập nhật pin mới **trước** cutover |
| Đổi intermediate, cùng root | Phải kiểm tra server chain | Pin trên intermediate có thể không còn đúng |
| Root A → B, giữ leaf key | Cần trust A+B trong giai đoạn chồng lấn | Leaf SPKI pin có thể giữ, nhưng path B vẫn phải hợp lệ |
| TLS interception bởi proxy | Trust domain đã đổi | Pin của server gốc có thể không phù hợp với certificate proxy |

Nếu pinning là chính sách bắt buộc, cần phát hành client chấp nhận **pin cũ + pin mới** với cơ chế pin dự phòng trước khi server đổi key. Không tự học pin từ một server đang lỗi hoặc từ mạng không tin cậy. Việc khóa vào một leaf certificate duy nhất khiến gia hạn đột ngột gây outage, kể cả khi CA chain hợp lệ.

### Cross-signed chains và sự khác biệt giữa các TLS stacks

Trong một đợt chuyển Root A → B, một intermediate có thể được cross-sign để xây nhiều đường dẫn đến trust anchors khác nhau. JDK JSSE, OpenSSL và Netty có thể có cache/intermediate store và thuật toán dựng đường dẫn khác nhau. Do đó:

- Kiểm tra *certificate chain thực được server gửi* với đúng hostname/SNI/port/proxy.
- Test truststore **chỉ Root B** trước khi loại A, không chỉ test bản A+B.
- Test đúng JDK/Netty/Apache versions của production, không mặc định kết quả OpenSSL trên laptop giống JVM.
- Kiểm tra key usage/EKU, SAN và thời hạn; **không** thêm mọi CA tùy tiện chỉ để một chain đi qua.
- Nếu chính sách yêu cầu OCSP/CRL/CT, kiểm thử cấu hình thật của TLS provider thay vì mặc định có sẵn.

TLS 1.3 session resumption và HTTP/2 connection reuse còn có thể che khuất quá trình thay certificate. Một request GET thành công không chứng minh nó vừa có full handshake với chain mới. Với canary, tạo **client mới, pool mới** và kiểm tra TLS identity thực; nếu ứng dụng bật TLS early data/0-RTT, phải chú ý replay risk cho thao tác ghi nghiệp vụ.

## 16. Tình huống thực hành: Partner API đổi root CA khi có proxy

Hệ thống Inventory Gateway có sáu pods, sử dụng Spring `RestClient` trên JDK `HttpClient` gọi `https://api.partner.example/v1/stock`. Các pods dùng truststore PKCS12 `partner-v1.p12` chỉ chứa **Root A**, các kết nối keep-alive có thể sống lâu. Traffic đi qua corporate **HTTP CONNECT proxy không giải mã TLS**.

Đối tác chuyển server certificate chain sang Root B lúc 09:00. Pod mới restart lúc 09:05 nhận `PKIX path building failed` liên tục, trong khi một số pods cũ vẫn GET 200. Nhóm đề xuất tăng retry từ 2 lên 10 attempts và giảm DNS TTL.

### Chẩn đoán

1. Trong CONNECT tunnel không intercept, **HTTP client vẫn xác minh origin certificate**; thay CA ở proxy không giải quyết thiếu Root B.
2. Pods mới tạo TLS handshake với server Root B trong khi truststore chỉ có A; lỗi path building là hợp lý.
3. Pods cũ có thể reuse TLS connections đã được xác minh dưới Root A, nên GET 200 **không chứng minh** chúng hỗ trợ Root B.
4. Tăng retry chỉ tạo thêm những TLS handshake chắc chắn thất bại nếu trust không đổi, dẫn đến handshake storm.
5. Giảm DNS TTL không thay SSLContext và cũng không buộc HTTP connection còn sống làm lại TLS handshake.
6. Nếu chỉ copy file v2 lên đĩa, SSLContext/JDK HttpClient đã được khởi tạo vẫn có thể tiếp tục dùng thế hệ trust cũ.

### Kế hoạch khắc phục

1. Nhận chain B/fingerprint qua kênh đã xác thực; xác định SAN, issuer và proxy có thực sự chỉ CONNECT hay không.
2. Tạo `partner-v2.p12` chứa Root A+B, verify aliases, checksum và phân quyền file.
3. Triển khai v2 theo từng nhóm pods; khởi tạo SSLContext/client/pool mới hoặc rolling restart an toàn.
4. Trong canary, tạo **TLS handshake mới qua proxy**, thử cả region/server đang dùng A (nếu còn) lẫn server B.
5. Giữ retry hữu hạn, không retry liên tục lỗi certificate-path/SAN; bảo toàn idempotency của các request POST khác.
6. Giám sát fingerprint/issuer thực, handshake failures, pool active/idle và phiên bản trust mỗi pod.
7. Chỉ gỡ A khi tất cả endpoints chuyển B, đã hết rollback window và không còn batch/offline client cần A.
8. Tạo `partner-v3.p12` chỉ có B, triển khai và tiếp tục kiểm tra fresh handshake.

Nếu đối tác chỉ **gia hạn leaf cùng Root A**, cập nhật truststore có thể không cần thiết. Trước tiên hãy kiểm tra missing intermediate, SNI/hostname, expiry, proxy routing và default truststore path. Nếu client dùng mTLS và issuing CA cho **client certificate** đã thay, phía đối tác cũng cần tin client CA mới; đó là trục xoay khác với server trust.

## 17. Câu hỏi tự kiểm tra

1. Leaf certificate đổi nhưng CA root cũ giữ nguyên: khi nào client không cần sửa truststore?
2. Truststore khác keystore ở vai trò nào khi dùng mTLS?
3. DNS TTL, certificate expiry và connection max lifetime có phải cùng một đồng hồ không?
4. Vì sao HTTP/2 connection cũ có thể tiếp tục thành công sau server CA cutover?
5. Tại sao phải triển khai trust A+B **trước** khi server chuyển sang chain B?
6. Vì sao `openssl s_client` thành công không đủ để khẳng định JSSE HttpClient đã tin CA B?
7. Nếu file `javax.net.ssl.trustStore` không tồn tại, có nên mặc định JVM sẽ fallback sang `cacerts` không?
8. Việc copy file PKCS12 mới có làm `TrustManagerFactory` đang dùng tự reload không?
9. Trong CONNECT tunnel không intercept, client xác minh certificate của proxy hay API origin?
10. Trong corporate TLS interception, thành phần nào cần tin CA của Partner ở upstream leg?
11. Vì sao không được tắt hostname verification khi SAN không đúng?
12. Với client certificate mTLS mới do CA Y ký, phía nào cần tin CA Y?
13. Gỡ Root A trước khi hết rollback window tạo rủi ro gì?
14. Root A bị compromise: có nên duy trì overlap vô thời hạn để bảo đảm uptime?
15. Đổi server public key mà client đang pin SPKI: cần chuẩn bị gì trước?
16. Vì sao GET 200 có thể là false positive khi kiểm thử certificate rotation?
17. HTTP 407 khác `SSLHandshakeException` ở tầng nào?
18. Sau POST tạo đơn bị mất response do proxy reset, client phải xét điều kiện gì trước khi retry?

**Gợi ý trả lời:** (1) Chain mới vẫn xây tới CA được tin, SAN/validity hợp lệ. (2) Truststore dùng xác minh peer, keystore client chứa key/cert để peer xác minh client. (3) Không. (4) Không cần TLS handshake lại khi reuse. (5) Nếu không, new connections tới B sẽ fail. (6) OpenSSL có CAfile/trust/provider/proxy khác. (7) Không. (8) Không. (9) API origin. (10) Proxy. (11) Tạo nguy cơ MITM. (12) Server Partner. (13) Server rollback A thì client chỉ B sẽ lỗi. (14) Không, theo incident policy. (15) Triển khai pin mới/backup pin trước cutover. (16) Có thể dùng socket cũ. (17) Proxy HTTP auth vs TLS handshake. (18) Server có thể đã commit; dùng idempotency key/operation lookup và UNKNOWN nếu thiếu bằng chứng.

## 18. Checklist và tài liệu tham khảo

- [ ] Inventory đầy đủ host/port/SNI, leaf/intermediate/CA, TLS legs và owners cho các đối tác/proxies.
- [ ] Phân biệt server certificate, client certificate, private key, truststore, keystore và SSLContext.
- [ ] Kiểm tra SAN, chain, notBefore/notAfter và algorithm policy trước khi import CA.
- [ ] Xác minh Root B qua fingerprint và kênh độc lập; không import CA lạ từ endpoint đang lỗi.
- [ ] Dùng trust A+B trước server B; sau cutover/rollback window mới remove A.
- [ ] Nếu Root A bị compromise, áp incident response và thu hồi trust theo bảo mật, không giữ overlap vô hạn.
- [ ] Không sửa global `cacerts` hoặc cấp CA nội bộ cho mọi dependency nếu không có nhu cầu chính đáng.
- [ ] Bảo vệ private keys/passwords bằng secret manager, ACL và audit; không để credentials trong shell history/logs.
- [ ] Build PKCS12/PEM phiên bản mới, verify checksum/aliases và cập nhật atomically.
- [ ] Tạo SSLContext/client/pool mới hoặc reload bằng cơ chế **đã xác minh có hỗ trợ**.
- [ ] Không giả định Spring SSL bundle watcher tự reload mọi outbound RestClient/WebClient.
- [ ] Test new TLS handshakes bằng đúng JDK/Netty/Apache stack, SNI/hostname/proxy route.
- [ ] Xem xét HTTP/1.1 keep-alive, HTTP/2 multiplexing, TLS resumption và drain in-flight requests.
- [ ] Với mTLS, cập nhật client keystore và phối hợp server trust/ACL cho client CA mới.
- [ ] Với proxy, phân biệt CONNECT tunnel, TLS interception, HTTPS proxy và reverse TLS termination.
- [ ] Không dùng trust-all, `insecureSkipVerify`, tắt hostname verification hoặc sửa Host/SNI tùy tiện.
- [ ] Kiểm thử Root A→A+B→B, missing intermediate, expired/SAN mismatch, proxy 407 và mTLS rejection.
- [ ] Theo dõi certificate expiry, trust revision, handshake errors, backend status, pool lifecycle và rollback readiness.
- [ ] Đảm bảo client vẫn giữ idempotency key/operation ID khi kết nối TLS bị ngắt sau POST.

### Tài liệu tham khảo

- [RFC 5280 — X.509 Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) — certification paths, trust anchors, validity và constraints.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — handshake, certificate authentication và session resumption.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — DNS identity/SAN verification.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — CONNECT và proxy semantics.
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html) — SSLContext, KeyManager, TrustManager và JSSE configuration.
- [Oracle Java — keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html) — certificate inspection, import và PKCS12 truststore.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — TLS configuration và connections.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html) — SSL bundles và phạm vi reload.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — RestClient và SSL bundle integration.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient/WebClient request factories và connectors.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — TLS contexts, timeouts và pooling.
- [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/) — HTTPS và certificate pinning.
- [OkHttp TLS — HandshakeCertificates](https://github.com/square/okhttp/tree/parent-4.12.0/okhttp-tls) — test CA, HeldCertificate và HTTPS test server.
