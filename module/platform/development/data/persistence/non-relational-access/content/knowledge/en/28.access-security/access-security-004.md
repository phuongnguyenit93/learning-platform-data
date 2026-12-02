# TLS, xác minh tên máy chủ và chuỗi chứng chỉ

## 1. TLS bảo vệ kết nối NoSQL như thế nào?

Ứng dụng Java thường kết nối qua mạng tới MongoDB, Redis, Cassandra và Neo4j để đọc/ghi dữ liệu. Ngay cả trong mạng nội bộ, lưu lượng có thể đi qua load balancer, proxy, vùng mạng dùng chung hoặc đường truyền giữa các trung tâm dữ liệu. Nếu kết nối không được bảo vệ, kẻ đứng giữa có thể quan sát thông tin đăng nhập, nội dung truy vấn, dữ liệu trả về hoặc can thiệp vào phiên kết nối.

**TLS (Transport Layer Security)** tạo một kênh truyền được mã hóa và xác thực giữa client và đầu cuối TLS mà client kết nối. Với kết nối database, chỉ bật mã hóa là chưa đủ: client còn phải xác minh **chứng chỉ máy chủ** và **tên máy chủ** để biết mình đang nói chuyện với đúng dịch vụ mong đợi.

Ví dụ: một service Java định kết nối đến `mongo.prod.example.internal`. Kẻ tấn công chuyển hướng DNS hoặc định tuyến tới máy của họ. Máy đó cũng có thể thiết lập một phiên TLS, nhưng nếu không chứng minh được quyền sở hữu tên `mongo.prod.example.internal` qua chứng chỉ có chuỗi tin cậy, client phải từ chối kết nối.

Ba câu hỏi bắt buộc cần được giải quyết:

1. **Mã hóa có được bật không?** Tránh truyền truy vấn, dữ liệu và bí mật đăng nhập ở dạng rõ trên mạng.
2. **Chuỗi chứng chỉ có đáng tin không?** Chứng chỉ máy chủ có thể được xác minh tới một CA/trust anchor mà client tin cậy hay không?
3. **Chứng chỉ có được cấp cho đúng tên không?** Tên dịch vụ client thực sự yêu cầu có khớp với danh tính được khai báo trong chứng chỉ hay không?

TLS bảo vệ **dữ liệu khi truyền qua kết nối**. TLS không tự thay thế cơ chế xác thực người dùng database, phân quyền theo tenant/role, mã hóa dữ liệu lưu trữ hay kiểm soát truy vấn.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| TLS 1.2 / TLS 1.3 | Giao thức thiết lập kênh bảo mật | Ưu tiên TLS 1.3 khi tương thích, duy trì TLS 1.2 nếu cần; loại bỏ SSL/TLS cũ và bộ mã hóa yếu theo chính sách triển khai. |
| Chứng chỉ máy chủ (leaf certificate) | Gắn khóa công khai với danh tính server | Thường chứa tên DNS/IP hợp lệ trong tiện ích mở rộng `subjectAltName` (SAN). |
| Intermediate CA | Ký chứng chỉ máy chủ hoặc CA cấp dưới | Server thường phải gửi các chứng chỉ trung gian cần thiết để client dựng đường dẫn tin cậy. |
| Root CA / trust anchor | Điểm gốc mà client chủ động tin cậy | Được cấu hình trong truststore hoặc nguồn tin cậy của môi trường chạy Java. |
| Truststore | Lưu chứng chỉ tin cậy của phía **xác minh** | Client dùng để kiểm tra chứng chỉ server; không phải nơi bắt buộc lưu private key của client. |
| Keystore | Có thể lưu certificate và private key của phía **xuất trình danh tính** | Client cần keystore có private key khi dùng mutual TLS (mTLS) hoặc xác thực bằng chứng chỉ. |
| Hostname verification | So khớp tên host yêu cầu với SAN của certificate | Phải bật bên cạnh kiểm tra CA/chuỗi chứng chỉ. |
| SNI (Server Name Indication) | Client gửi tên server trong TLS handshake để đầu cuối chọn certificate | SNI hỗ trợ chọn chứng chỉ; **SNI không tự xác minh danh tính server**. |

**TLS một chiều**: client kiểm chứng certificate của server; server không bắt buộc yêu cầu certificate của client. **mTLS**: hai phía cùng xuất trình và kiểm chứng certificate. mTLS có thể hỗ trợ xác thực service/client, nhưng cơ sở dữ liệu vẫn cần giới hạn thao tác được phép theo chính sách ứng dụng.

## 3. Diễn biến một kết nối TLS đúng

```mermaid
sequenceDiagram
    participant App as Java NoSQL Client
    participant Server as Database / TLS endpoint
    participant Trust as Java truststore
    App->>Server: Kết nối tới db.example.internal:port
    App->>Server: TLS ClientHello (+ SNI nếu phù hợp)
    Server-->>App: Certificate chain + dữ liệu handshake
    App->>Trust: Kiểm tra đường dẫn chứng chỉ / CA tin cậy
    Trust-->>App: Kết quả xác minh
    App->>App: Kiểm tra SAN khớp db.example.internal
    App->>App: Kiểm tra hiệu lực và ràng buộc certificate
    alt Kiểm tra đạt
        App->>Server: Hoàn tất handshake, khóa phiên được thiết lập
        App->>Server: Lệnh xác thực và truy vấn qua kênh TLS
    else Kiểm tra thất bại
        App--xServer: Dừng handshake, không gửi bí mật
    end
```

Sơ đồ mô tả luồng logic; chi tiết thông điệp của TLS 1.2 và TLS 1.3 có khác nhau. Phần quan trọng đối với ứng dụng là **chỉ tin đầu cuối sau khi xác minh thành công**. Việc server có cung cấp certificate và hai bên thương lượng được mã hóa không bảo đảm certificate đó đáng tin hoặc đúng tên.

Về kiểm tra chứng chỉ, một client TLS đúng cần thực hiện những bước phù hợp với PKIX và chính sách sử dụng chứng chỉ, thường gồm:

- Dựng đường dẫn từ chứng chỉ máy chủ qua các chứng chỉ trung gian tới **trust anchor được cấu hình**; kiểm tra chữ ký và các ràng buộc CA.
- Kiểm tra thời gian có hiệu lực (`notBefore`, `notAfter`), thuật toán và mục đích sử dụng chứng chỉ (ví dụ `serverAuth` khi áp dụng).
- Kiểm tra tên host/IP mà ứng dụng định kết nối có khớp SAN trong certificate.
- Nếu chính sách yêu cầu kiểm tra thu hồi, cấu hình và xác minh cơ chế CRL/OCSP tương ứng. **Không giả định mọi cấu hình JSSE/driver luôn tự kiểm tra revocation theo mặc định.**

Ứng dụng cần từ chối handshake khi một yêu cầu xác minh bắt buộc thất bại. Không nên tiếp tục kết nối theo kiểu “cảnh báo rồi vẫn chấp nhận” trong môi trường sản xuất.

## 4. Xác minh tên máy chủ qua SAN

Giả sử ứng dụng kết nối tới `db01.prod.example.internal`. Chứng chỉ leaf của server có:

```text
Subject: CN = database-service
X509v3 Subject Alternative Name:
    DNS:db01.prod.example.internal
    DNS:db.prod.example.internal
```

Tên `db01.prod.example.internal` phù hợp với SAN. Nếu ứng dụng lại kết nối tới `db-staging.example.internal`, client phải từ chối dù certificate do một CA tin cậy ký.

| Tên được client sử dụng | SAN của chứng chỉ | Kết luận |
| --- | --- | --- |
| `db01.prod.example.internal` | `DNS:db01.prod.example.internal` | Khớp tên. |
| `db01.prod.example.internal` | `DNS:db02.prod.example.internal` | Không khớp; phải từ chối. |
| `db01.example.internal` | `DNS:*.example.internal` | Có thể khớp một nhãn DNS theo quy tắc wildcard phù hợp. |
| `node.db.example.internal` | `DNS:*.example.internal` | Không khớp hai cấp nhãn. |
| `10.20.30.40` | `IP:10.20.30.40` | Khớp IP khi client kết nối bằng địa chỉ IP đó. |
| `10.20.30.40` | `DNS:db01.prod.example.internal` | Không khớp IP nếu certificate không có IP SAN tương ứng. |

Một số lưu ý thực hành:

- Ưu tiên **DNS SAN** cho kết nối theo tên DNS và **IP SAN** cho kết nối bằng IP. Không dựa vào trường `Common Name (CN)` như giải pháp thay thế SAN.
- Đừng nhầm `SNI` với hostname verification: server có thể chọn đúng certificate nhờ SNI nhưng certificate vẫn phải được client đối chiếu với tên được kỳ vọng.
- Tên cần kiểm chứng là **danh tính đích đã được cấu hình và tin cậy**, không phải một tên do server tự khai trong phản hồi.
- Với MongoDB replica set, Cassandra cluster hoặc Neo4j routing, driver có thể khám phá rồi mở kết nối tới **nhiều node**. Mỗi hostname/IP thực tế mà driver kết nối tới phải được certificate của node tương ứng bao phủ.
- Nếu dùng tunnel hoặc proxy tại `localhost`, hostname verification có thể thất bại do chứng chỉ hợp lệ cho tên database thật. Giải pháp là giữ được danh tính đích hợp lệ trong cấu hình client/tunnel hoặc triển khai certificate phù hợp, **không tắt kiểm tra tên**.

## 5. Chuỗi chứng chỉ và truststore Java

### 5.1. Ví dụ đường dẫn tin cậy

```text
Leaf: db01.prod.example.internal
  ký bởi -> Example Intermediate CA
                 ký bởi -> Example Root CA
                              ^ được client tin trong truststore
```

Thông thường, server gửi leaf và các intermediate cần thiết; root CA thường đã nằm ở truststore của client. Java sẽ cố xây một đường dẫn chứng chỉ hợp lệ tới trust anchor. Một certificate “được ký” nhưng chỉ dẫn tới CA mà client không tin vẫn phải bị từ chối.

Java thường dùng hạ tầng **JSSE**, `TrustManagerFactory` và `SSLContext`. Nếu không cấu hình riêng, JVM/driver có thể dùng tập CA mặc định của runtime. Khi database sử dụng CA nội bộ, nên triển khai **truststore dành cho dịch vụ/database** được cấp từ nguồn quản trị certificate đáng tin cậy.

Ví dụ tạo truststore PKCS#12 và import CA nội bộ:

```bash
keytool -importcert \
  -alias company-db-root-ca \
  -file company-db-root-ca.pem \
  -keystore db-truststore.p12 \
  -storetype PKCS12

keytool -list -v \
  -keystore db-truststore.p12 \
  -storetype PKCS12
```

Lệnh import sẽ yêu cầu đặt/nhập mật khẩu truststore. Lưu file truststore trong vùng triển khai chỉ dịch vụ cần thiết được đọc; lưu mật khẩu qua secret manager hoặc cơ chế cấu hình bí mật. **Không tự tải certificate từ endpoint không xác minh, import vào truststore rồi xem đó là chứng nhận an toàn**: bước cấp phát trust anchor phải được xác thực ngoài băng hoặc qua hạ tầng CA đáng tin cậy.

Khi tạo truststore riêng, tập certificate tin cậy có thể khác truststore mặc định của JVM. Nếu ứng dụng còn kết nối tới các dịch vụ bên ngoài, phải cân nhắc tác động tới những kết nối đó. Thay truststore toàn JVM có phạm vi ảnh hưởng lớn; cấu hình SSL context theo từng client/driver thường dễ kiểm soát hơn.

### 5.2. Tạo SSLContext từ truststore

Đoạn mã Java sau minh họa cách cung cấp CA tin cậy cho client database. Thư viện và phiên bản JVM thực tế quyết định chi tiết tích hợp vào driver:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class DatabaseTls {
    private DatabaseTls() {}

    public static SSLContext fromTruststore(
            Path path, char[] password) throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());
        return context;
    }
}
```

`SSLContext` ở đây cấu hình **đường tin cậy certificate**. Nó **không tự bảo đảm hostname verification cho mọi cách tạo socket hoặc mọi driver**. Driver phải bật kiểm tra endpoint identity, hoặc mã tạo TLS socket/engine phải cấu hình kiểm tra tên một cách rõ ràng.

Ví dụ với `SSLSocket` của JSSE:

```java
SSLSocketFactory factory = context.getSocketFactory();
try (SSLSocket socket = (SSLSocket)
        factory.createSocket("db01.prod.example.internal", 27017)) {

    SSLParameters params = socket.getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(params);

    socket.startHandshake(); // Phải thất bại nếu CA/SAN không hợp lệ.
}
```

`HTTPS` ở đây là tên thuật toán xác minh danh tính endpoint của JSSE, được sử dụng để kiểm chứng tên trong chứng chỉ khi thiết lập TLS. Ví dụ socket chỉ nhằm minh họa xác minh TLS; nó chưa triển khai giao thức MongoDB hay xác thực cơ sở dữ liệu. Với driver NoSQL chính thức, ưu tiên API/cấu hình TLS của driver và kiểm tra tài liệu phiên bản đang dùng.

### 5.3. Đâu là sự khác biệt giữa truststore và keystore cho mTLS?

- **Truststore phía Java client:** chứa CA/certificate tin cậy để kiểm chứng database server.
- **Keystore phía Java client:** chứa certificate **cùng private key của client** nếu server yêu cầu mTLS.
- **Truststore phía database server:** chứa CA/certificate tin cậy để kiểm chứng client khi áp dụng mTLS.

Trong ví dụ `context.init(null, ...)`, đối số thứ nhất là `null`, tức client chưa xuất trình certificate cá nhân. Khi cần mTLS, cấu hình `KeyManagerFactory` từ keystore có private key và truyền `keyManagers` vào `SSLContext.init(...)`; đồng thời vẫn phải giữ xác minh trust chain và hostname của server.

## 6. Áp dụng cho từng driver NoSQL

### 6.1. MongoDB Java Driver

Với MongoDB Java Driver, bật TLS, cấp SSL context có truststore phù hợp và giữ kiểm tra hostname:

```java
SSLContext context = DatabaseTls.fromTruststore(
    Path.of("/secrets/db-truststore.p12"),
    truststorePasswordFromSecretManager
);

ConnectionString address = new ConnectionString(
    "mongodb://mongo01.prod.example.internal:27017/?tls=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(address)
    .applyToSslSettings(ssl -> ssl
        .enabled(true)
        .context(context)
        .invalidHostNameAllowed(false))
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    client.getDatabase("orders").runCommand(new Document("ping", 1));
}
```

Ví dụ cần các import/phụ thuộc Java Driver tương ứng và biến mật khẩu truststore được cấp bởi hệ thống quản lý secret. `invalidHostNameAllowed(false)` nhấn mạnh rằng client **không được bỏ qua kiểm tra tên**. Với URI `mongodb+srv://`, kiểm tra hành vi TLS mặc định và cơ chế khám phá node của phiên bản driver đang dùng; đảm bảo certificate của mọi node được khám phá khớp hostname mà client sử dụng.

Các tùy chọn nới lỏng như `tlsAllowInvalidCertificates`, `tlsAllowInvalidHostnames`, `tlsInsecure` hoặc cài đặt `invalidHostNameAllowed(true)` có thể làm mất khả năng xác thực máy chủ; không dùng để “sửa nhanh” lỗi chứng chỉ khi triển khai thật.

### 6.2. Redis với Lettuce

Với Redis, quy ước URI `rediss://` thường được dùng để tạo kết nối TLS:

```java
RedisClient client = RedisClient.create(
    "rediss://cache.prod.example.internal:6380/0"
);

try (StatefulRedisConnection<String, String> connection = client.connect()) {
    String value = connection.sync().get("health:check");
} finally {
    client.shutdown();
}
```

Không chèn mật khẩu Redis vào ví dụ URI hoặc log. Trong triển khai thực tế, cấp thông tin xác thực từ secret manager, cấu hình CA/truststore nếu dùng CA riêng, và **xác minh driver thực sự kiểm tra certificate cùng hostname** theo phiên bản và cách khởi tạo client được chọn. Chỉ đặt `rediss://` mà vô tình cấu hình bỏ qua `peer verification` vẫn không đáp ứng yêu cầu an toàn.

Nếu Redis dùng proxy hoặc managed service, tên host phải khớp certificate của **đầu cuối TLS thực tế**. Kiểm tra tên của proxy được quản lý khác với việc kết nối thẳng tới từng Redis node.

### 6.3. Cassandra Java Driver

Với Cassandra, driver có thể mở kết nối tới nhiều node. Cần bật TLS qua cấu hình SSL engine của phiên bản Java Driver, cấp truststore và bật hostname validation. Khi dùng DataStax Java Driver 4, phần cấu hình thường nằm trong nhóm `advanced.ssl-engine-factory`; tên thuộc tính và default phải được đối chiếu với phiên bản driver triển khai.

Hãy kiểm tra đủ ba điều kiện:

1. TLS được bật cho kết nối client tới tất cả node Cassandra liên quan.
2. Chứng chỉ của từng node dựng được chuỗi tới CA được Java tin.
3. Tên contact point và địa chỉ node do cluster quảng bá phù hợp SAN; nếu driver dùng IP để kết nối, certificate cần IP SAN hợp lệ hoặc phải điều chỉnh cơ chế địa chỉ kết nối an toàn.

**Không suy ra** rằng cluster bật TLS hoặc kết nối đầu tiên thành công thì mọi node tiếp theo đều có certificate hợp lệ. Cassandra có quyền `SELECT`/`MODIFY` và xác thực riêng; TLS không tự cấp các quyền đó.

### 6.4. Neo4j Java Driver

Neo4j Java Driver dùng scheme URI để chỉ định kiểu kết nối bảo mật. Ví dụ:

```java
try (Driver driver = GraphDatabase.driver(
        "neo4j+s://graph.prod.example.internal:7687",
        AuthTokens.basic(dbUser, dbPassword))) {

    driver.verifyConnectivity();
}
```

`neo4j+s://` được dùng cho kết nối mã hóa với chứng chỉ được xác thực theo trust policy phù hợp của driver. Khi dùng CA nội bộ, phải bố trí trust policy/truststore được driver hỗ trợ; không giả định JVM nào cũng sẵn có CA nội bộ. Scheme `neo4j+ssc://` có ngữ nghĩa tin cậy chứng chỉ tự ký khác `neo4j+s://` và không nên chọn chỉ để vượt qua lỗi PKIX/hostname của môi trường sản xuất.

Với Neo4j cluster hoặc URI có routing, xác minh hostname/chứng chỉ của các máy chủ mà driver thực tế kết nối đến sau bước discovery, không chỉ hostname ban đầu trong URI.

### 6.5. Bảng đối chiếu nhanh

| Hệ quản trị | Bật mã hóa | Xác minh bắt buộc | Tình huống cần chú ý |
| --- | --- | --- | --- |
| MongoDB | TLS trong URI hoặc `MongoClientSettings` | PKIX/truststore và hostname | Replica set, SRV discovery, từng member khác tên |
| Redis | TLS qua Lettuce/`rediss://` hoặc client TLS | CA và peer hostname verification | Proxy TLS, Redis cluster, cache node thay đổi |
| Cassandra | SSL engine của Java Driver | CA và hostname validation cho từng node | Contact point, advertised node IP/DNS |
| Neo4j | Scheme URI/cấu hình TLS của driver | Trusted chain và hostname theo trust policy | Bolt/routing discovery, cụm node |

**Định hướng chung:** sử dụng tên DNS ổn định được CA cấp chứng chỉ, bật TLS, xác minh đường tin cậy và tên trên *mọi* kết nối do driver tạo, kể cả kết nối phát sinh sau discovery/reconnect.

## 7. Cách chẩn đoán lỗi chứng chỉ

### 7.1. Kiểm tra certificate từ một endpoint

Dùng `openssl s_client` để xem chain server cung cấp và thử xác minh hostname:

```bash
openssl s_client \
  -connect db01.prod.example.internal:27017 \
  -servername db01.prod.example.internal \
  -verify_hostname db01.prod.example.internal \
  -verify_return_error \
  -showcerts
```

Với CA nội bộ, bổ sung `-CAfile company-db-root-ca.pem` hoặc CA bundle được phát hành đáng tin cậy. `-servername` đưa SNI vào handshake; `-verify_hostname` yêu cầu OpenSSL kiểm tra tên. Nếu dùng IP trực tiếp, OpenSSL có tùy chọn `-verify_ip` tương ứng.

**Giới hạn quan trọng:** công cụ OpenSSL và JVM có thể dùng các kho CA và chính sách kiểm chứng khác nhau. OpenSSL thành công chỉ là thông tin chẩn đoán; vẫn phải thử bằng ứng dụng Java và truststore/driver thực tế.

Kiểm tra nhanh thông tin trên certificate PEM đã được cung cấp từ nguồn tin cậy:

```bash
openssl x509 -in server.pem -noout -text
```

Quan sát `Subject Alternative Name`, `Issuer`, `Validity`, `Basic Constraints` và `Extended Key Usage`. Không coi việc nhìn thấy một issuer “có vẻ đúng” là thay thế cho kiểm tra chữ ký và chuỗi tin cậy.

### 7.2. Phân loại lỗi và cách xử lý

| Dấu hiệu lỗi | Nguyên nhân thường gặp | Hướng xử lý đúng |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | CA chưa được tin, intermediate thiếu hoặc chain không hợp lệ | Kiểm tra server gửi chain đủ; triển khai CA chuẩn vào truststore được phép; không import bừa certificate leaf. |
| `No subject alternative DNS name matching` / `No name matching` | Host kết nối không nằm trong SAN | Dùng hostname đúng, cấp lại certificate với SAN phù hợp hoặc sửa cấu hình node discovery. |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Certificate hết hạn/chưa có hiệu lực, đồng hồ sai | Kiểm tra giờ hệ thống, thời hạn và quy trình cấp/đổi certificate. |
| `handshake_failure` / `protocol_version` | TLS version/cipher không tương thích, policy server hoặc client auth | Xem cấu hình TLS hai phía, hỗ trợ của Java/driver, yêu cầu mTLS và log handshake. |
| `bad_certificate` / `certificate_required` | Server từ chối certificate client hoặc yêu cầu mTLS chưa được đáp ứng | Cấp đúng client certificate + private key, chain tin cậy và chính sách xác thực client. |
| Chỉ lỗi khi chuyển node hoặc reconnect | Một vài node có certificate/SAN/CA khác hoặc config chưa đồng bộ | Kiểm tra mọi node, tên do driver khám phá và chính sách rollout. |

Có thể dùng tùy chọn chẩn đoán JSSE khi tái hiện lỗi:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Log TLS handshake có thể lớn và có metadata nhạy cảm; chỉ bật có kiểm soát trong môi trường phù hợp rồi tắt. **Không** khắc phục lỗi bằng `trustAllCertificates`, `NoopHostnameVerifier`, `setVerifyPeer(false)` hoặc custom `X509TrustManager` chấp nhận mọi chứng chỉ.

## 8. Vận hành chứng chỉ trong môi trường sản xuất

TLS an toàn đòi hỏi quản lý vòng đời chứng chỉ, không chỉ cấu hình ban đầu:

1. **Kiểm kê đầu cuối:** xác định tất cả hostname/IP mà app Java và các driver NoSQL có thể kết nối, kể cả node được discovery và endpoint dự phòng.
2. **Phát hành SAN chính xác:** dùng CA được tổ chức chấp nhận, certificate dành cho server TLS, chain đủ và thời gian hiệu lực phù hợp chính sách.
3. **Quản lý trust anchor:** phân phối CA/truststore có kiểm soát, gắn quyền đọc tối thiểu cho runtime, giữ private key server/client tách biệt và bảo vệ bằng hệ thống quản lý secret.
4. **Theo dõi hạn dùng:** cảnh báo trước khi certificate sắp hết hạn; chủ động lên kế hoạch đổi chứng chỉ và đổi CA với khoảng thời gian chồng lấn tin cậy nếu cần.
5. **Kiểm tra sau rollout:** kết nối mới, reconnect, failover và kết nối tới từng node đều phải xác minh thành công; lưu ý pool kết nối hiện hữu có thể chưa thực hiện handshake mới.
6. **Thu hồi khi cần:** với rủi ro khóa bị lộ, đánh giá quy trình thu hồi/đổi khóa, cách ứng dụng nhận chính sách CRL/OCSP và thời hạn khôi phục; việc chỉ xóa một file PEM ở server không vô hiệu hóa session đang mở.
7. **Đo lường:** theo dõi lỗi handshake, certificate validation, hostname mismatch, thất bại kết nối sau deploy và ngày hết hạn; tránh ghi private key, mật khẩu truststore hoặc toàn bộ dữ liệu ứng dụng vào log.

Đối với TLS termination tại load balancer/proxy, client Java chỉ trực tiếp xác minh đầu cuối TLS mà nó kết nối tới. Nếu proxy chuyển tiếp dữ liệu đến database trên kết nối khác, đoạn **proxy → database** cần chính sách TLS riêng; bảo vệ một đoạn đường truyền không mặc nhiên bảo vệ tất cả các đoạn.

## 9. Những hiểu lầm dẫn đến cấu hình nguy hiểm

- **“Đã có `tls=true` là đủ.”** TLS có thể bật nhưng cấu hình thiếu CA validation hoặc hostname verification; khi ấy kẻ đứng giữa vẫn có cơ hội giả danh server.
- **“Chứng chỉ tự ký nào cũng chấp nhận được.”** Self-signed/private CA có thể dùng trong mô hình tin cậy được quản lý, nhưng phải phân phối trust anchor đúng nguồn và kiểm tra tên đầy đủ.
- **“Tin certificate của server đang trả về lần đầu là an toàn.”** Nếu không có quy trình kiểm chứng tin cậy ngoài băng, lần kết nối đầu có thể bị can thiệp.
- **“Đổi kết nối sang IP để khỏi lỗi DNS.”** Kết nối bằng IP phải có IP SAN phù hợp; đổi cách gọi thường làm hostname verification thất bại.
- **“Mở mTLS thì không cần database authorization.”** mTLS có thể xác thực danh tính service; quyền đọc/ghi collection, keyspace, bảng hoặc graph vẫn phải được kiểm soát.
- **“Server dùng certificate hợp lệ, vậy mọi node đều hợp lệ.”** Cluster drivers có thể kết nối tiếp tới hostname được quảng bá khác và phải xác minh độc lập.
- **“Có VPN hoặc VPC nên không cần TLS.”** Mạng cô lập giảm bề mặt tấn công nhưng không thay thế kiểm chứng đầu cuối và bảo vệ dữ liệu trên đường truyền.

## 10. Bài tập và tiêu chí hoàn thành

Một dịch vụ Spring Boot dùng MongoDB (replica set), Redis (cache) và Neo4j (graph) đã bật TLS. Môi trường dùng CA nội bộ; sau khi chuyển một node MongoDB sang hostname mới, kết nối bắt đầu báo lỗi SAN.

**Yêu cầu thực hành:**

1. Vẽ đường kết nối app → MongoDB/Redis/Neo4j, liệt kê các endpoint TLS thực tế và xác định tên nào mỗi driver phải xác minh.
2. Giải thích khác nhau giữa `PKIX path building failed` và hostname mismatch. Chỉ ra vì sao thêm CA vào truststore không tự sửa được lỗi SAN.
3. Tạo truststore PKCS#12 từ CA đã xác minh, cấu hình SSL context hoặc TLS options phù hợp, bảo đảm không bật các lựa chọn `trust all`.
4. Kiểm tra URI, certificate/SAN và cơ chế discovery của node MongoDB mới; đề xuất cách khắc phục bằng cấu hình tên hoặc certificate được phát hành lại hợp lệ.
5. Lập ma trận thử nghiệm: đúng CA/đúng SAN, sai CA, thiếu intermediate, sai SAN, hết hạn, node dự phòng khác tên, reconnect và yêu cầu mTLS thiếu client certificate.
6. Đề xuất cách giám sát thời hạn, luân chuyển trust anchor và kiểm thử failover trước khi đưa thay đổi vào production.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| CA tin cậy, SAN khớp, certificate còn hiệu lực | Handshake thành công; driver tiếp tục xác thực DB và thực thi truy vấn theo quyền. |
| CA chưa được tin hoặc chuỗi không hợp lệ | Handshake thất bại; không hạ cấp sang kết nối không xác thực. |
| CA đúng nhưng SAN không khớp | Handshake thất bại; không vô hiệu hóa hostname verification. |
| Certificate hết hạn hoặc chưa có hiệu lực | Bị từ chối theo chính sách thời gian. |
| Server yêu cầu mTLS nhưng client thiếu certificate hợp lệ | Kết nối bị từ chối; quản lý client identity qua keystore riêng. |
| Failover sang node mới có SAN sai | Kết nối tới node mới thất bại, hệ thống báo lỗi rõ ràng; phát hiện được qua kiểm thử/giám sát. |

**Tiêu chí đạt:** người học giải thích rõ mã hóa, CA trust, hostname verification và SNI; phân biệt truststore với keystore; cấu hình được đường kết nối Java NoSQL có xác minh đầy đủ; đọc và chẩn đoán được lỗi PKIX/SAN; chứng minh bằng ca âm tính rằng client từ chối máy chủ không đáng tin hoặc sai danh tính.
