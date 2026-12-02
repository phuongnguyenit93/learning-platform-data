# Mã hóa đường truyền, xác minh chứng chỉ và cấu hình TLS

## 1. Vì sao TLS thuộc thiết kế truy cập dữ liệu NoSQL?

Ứng dụng Java thường truyền dữ liệu và thông tin xác thực qua mạng khi làm việc với MongoDB, Redis, Cassandra hoặc Neo4j. Kể cả khi database chỉ nhận kết nối từ mạng nội bộ, đường truyền có thể đi qua nhiều máy, node, proxy, load balancer hoặc vùng triển khai. Nếu không bảo vệ kết nối, một bên có khả năng quan sát hoặc can thiệp vào đường truyền có thể đọc thông tin nhạy cảm, sửa lệnh hoặc giả danh máy chủ.

**Transport Layer Security (TLS)** là cơ chế bảo vệ kênh truyền. Trong chương **Kết nối và cấu hình** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, TLS là một phần của thiết kế driver và vòng đời kết nối: cấu hình client đúng, tin cậy đúng chứng chỉ, phát hiện lỗi, vận hành an toàn khi chứng chỉ thay đổi. Cấu hình TLS phải phù hợp với yêu cầu truy cập và kiến trúc của từng kho **document (MongoDB), key–value (Redis), wide-column (Cassandra), graph (Neo4j)**, đồng thời bảo đảm các yêu cầu về độ trễ, nhất quán, giao dịch và khả năng chịu lỗi.

Sau bài học, bạn cần giải thích được:

- TLS bảo vệ điều gì và **không** thay thế được điều gì.
- Vì sao bật mã hóa nhưng **bỏ qua xác minh chứng chỉ hoặc hostname** vẫn nguy hiểm.
- Vai trò của **CA, certificate chain, SAN, truststore, keystore, SSLContext và mTLS** trong ứng dụng Java.
- Cách cấu hình kết nối TLS cho bốn kho NoSQL và cách tránh làm lộ secret.
- Cách kiểm tra trước khi triển khai, xoay vòng chứng chỉ và xử lý lỗi handshake khi ứng dụng đang chạy.

## 2. Ba thuộc tính bảo vệ của TLS

| Thuộc tính | TLS cung cấp gì? | Ví dụ trong truy cập NoSQL |
|---|---|---|
| **Bí mật (confidentiality)** | Mã hóa dữ liệu ứng dụng truyền qua phiên TLS | Giảm nguy cơ lộ payload truy vấn, tài khoản và kết quả đọc |
| **Toàn vẹn (integrity)** | Phát hiện việc sửa đổi dữ liệu trong khi truyền | Giảm nguy cơ kẻ trung gian thay đổi lệnh cập nhật |
| **Xác thực đầu bên kia (authentication)** | Client kiểm tra chứng chỉ của server, theo chính sách tin cậy và tên kết nối | Ngăn ứng dụng gửi truy vấn tới một máy chủ giả mạo |

**TLS không thay thế** xác thực tài khoản database, phân quyền collection/key/table/graph, mã hóa dữ liệu khi lưu trên đĩa, bảo vệ dữ liệu trong log hoặc kiểm tra đầu vào. Một kết nối TLS tới **đúng server** vẫn có thể thực hiện lệnh không được phép nếu thông tin xác thực hoặc phân quyền bị cấu hình sai.

**TLS một chiều** thường nghĩa là server trình chứng chỉ, client xác minh server. **Mutual TLS (mTLS)** yêu cầu thêm client trình chứng chỉ để server xác minh danh tính client. mTLS và mật khẩu/token/role có thể cùng tồn tại; không mặc định rằng bật mTLS đã cấp quyền đọc/ghi dữ liệu.

### 2.1. TLS bảo vệ từng đoạn đường truyền

~~~mermaid
flowchart LR
    A["Java Application"] -- "TLS đoạn 1" --> B["Proxy / Load Balancer"]
    B -- "TLS đoạn 2 hoặc kết nối riêng" --> C["NoSQL Database"]
    C -- "Replication / cluster traffic" --> D["Database node khác"]
~~~

Nếu proxy **kết thúc TLS** rồi kết nối plaintext tới database, đoạn từ proxy tới database không được TLS của đoạn đầu bảo vệ. Nếu database giao tiếp giữa các node bằng một kênh riêng, cần xem **cấu hình mã hóa giữa node**, không suy ra từ TLS giữa Java và database.

Một thiết kế có thể mã hóa từng đoạn qua proxy; phải xác định ai nắm private key, nơi kết thúc TLS và cách xác thực đúng endpoint ở mỗi đoạn. Tránh dùng cách diễn đạt “toàn bộ dữ liệu được mã hóa trên mạng” khi chỉ một đoạn được mã hóa.

## 3. TLS handshake và chuỗi tin cậy

Ở mức khái niệm, kết nối TLS một chiều gồm các bước:

~~~mermaid
sequenceDiagram
    participant App as Java Driver
    participant DB as Database / TLS Endpoint
    App->>DB: ClientHello: phiên bản TLS và thuật toán hỗ trợ, SNI
    DB-->>App: ServerHello + certificate chain + dữ liệu bắt tay
    Note over App: Kiểm tra chain, CA, hiệu lực và hostname
    App->>DB: Hoàn tất xác thực/bắt tay mật mã
    DB-->>App: Hoàn tất phiên TLS
    App->>DB: Lệnh database được bảo vệ bởi TLS
    DB-->>App: Kết quả được bảo vệ bởi TLS
~~~

Sơ đồ đơn giản hóa trình tự TLS 1.2/1.3. Với **mTLS**, server còn yêu cầu chứng chỉ client trong quá trình bắt tay và xác minh chúng. Các bước mã hóa và xác thực cụ thể phụ thuộc phiên bản TLS và cipher suite được thương lượng.

Để client tin đúng server, hai nhóm điều kiện cần được đáp ứng:

1. **Tin cậy chứng chỉ:** certificate chain hợp lệ dẫn đến một CA được client tin cậy (hoặc một cơ chế trust policy tương đương), chữ ký hợp lệ, chứng chỉ còn hiệu lực và phù hợp mục đích sử dụng.
2. **Tên đích khớp chứng chỉ:** địa chỉ hostname mà client định kết nối phù hợp với danh tính khai báo trong **Subject Alternative Name (SAN)** của chứng chỉ. Kiểm tra này phải được thực hiện bởi TLS stack/driver hoặc cấu hình tương ứng.

Chỉ có điều kiện 1 chưa đủ. Một chứng chỉ được cấp hợp lệ cho `db-other.example.internal` không nên được dùng để chứng minh danh tính `orders-db.example.internal`.

### 3.1. Phân biệt CA, server certificate và private key

| Thành phần | Chức năng | Nơi đặt thông thường |
|---|---|---|
| **Root CA certificate** | Điểm bắt đầu chuỗi tin cậy của client | Truststore của ứng dụng hoặc kho CA hệ điều hành/JVM |
| **Intermediate CA certificate** | Ký chứng chỉ ở tầng dưới | Được server cung cấp trong chain hoặc có sẵn trong trust configuration |
| **Server certificate** | Khai báo danh tính TLS endpoint, có SAN | Server/proxy phía database |
| **Server private key** | Chứng minh quyền sở hữu khóa tương ứng với server certificate | Lưu bảo mật tại server/proxy, không sao chép vào Java client |
| **Client certificate + private key** | Danh tính mà client trình khi server yêu cầu mTLS | Keystore/secret volume của ứng dụng Java |

**Truststore** trả lời “Java tin các chứng chỉ được ký bởi ai?”. **Keystore** chứa khóa/chứng chỉ mà phía Java có thể dùng để **trình danh tính của chính mình**, nếu có mTLS. Cả hai có thể lưu dưới định dạng **PKCS#12** (ví dụ `.p12`, `.pfx`), nhưng có nhiệm vụ khác nhau.

Một truststore có mật khẩu bảo vệ file **không giống** bí mật khóa riêng. Chứng chỉ CA công khai có thể chia sẻ, còn **private key** và mật khẩu keystore cần bảo vệ nghiêm ngặt.

### 3.2. Tên kết nối, SAN và SNI

Ví dụ chứng chỉ database có:

~~~text
DNS SAN:
  mongo-01.db.example.internal
  mongo-02.db.example.internal
  mongo-router.db.example.internal
~~~

Nếu Java gọi `mongodb://mongo-router.db.example.internal:27017/?tls=true`, server TLS ở endpoint tương ứng phải trình một chứng chỉ hợp lệ cho tên đó. Khi driver chuyển sang một node khác hoặc nhận danh sách các node từ cluster, mỗi endpoint mà driver kết nối cũng cần được xác minh theo tên **thực tế được sử dụng**.

**SNI (Server Name Indication)** cho server/proxy biết tên mà client muốn kết nối để chọn chứng chỉ thích hợp. SNI không thay thế hostname verification. Kết nối trực tiếp bằng địa chỉ IP thường yêu cầu chứng chỉ chứa **IP SAN** thích hợp; nếu chứng chỉ chỉ có DNS SAN thì đổi IP sang DNS đúng tên là hướng xử lý thường gặp.

**Không tắt kiểm tra hostname để chữa lỗi SAN.** Cách đúng là sửa tên kết nối, tên được cấp phát hoặc chứng chỉ của endpoint.

### 3.3. Hiệu lực, mục đích và thu hồi

Ngoài CA và SAN, xác minh chứng chỉ còn liên quan đến:

- Khoảng thời gian hiệu lực `notBefore`/`notAfter`.
- Chữ ký, thuật toán và độ mạnh khóa được chính sách Java/TLS cho phép.
- `Extended Key Usage` và các ràng buộc về vai trò server/client khi áp dụng.
- Chính sách **CRL/OCSP** hoặc cơ chế thu hồi khác, nếu tổ chức yêu cầu.

Không giả định mọi Java driver đều **tự kiểm tra tình trạng thu hồi trực tuyến** theo một cách giống nhau. Nếu hệ thống yêu cầu CRL/OCSP, phải xác nhận cấu hình thực của JVM, trust manager, nhà cung cấp TLS và đường mạng cần thiết. Đồng hồ hệ thống sai cũng có thể khiến chứng chỉ hợp lệ bị báo chưa có hiệu lực hoặc hết hạn.

## 4. JVM xác minh chứng chỉ như thế nào?

Trong Java, TLS thường đi qua **JSSE**: `SSLContext`, `TrustManager`, `KeyManager` và các lớp liên quan.

- **TrustManager** quyết định chuỗi chứng chỉ có đáng tin hay không.
- **KeyManager** chọn chứng chỉ/khóa riêng của ứng dụng khi cần mTLS.
- **SSLContext** chứa cấu hình bảo mật dùng cho một kết nối hoặc client.
- **Driver** phải dùng `SSLContext` đó và bật **hostname verification** phù hợp với endpoint.

Một **SSLContext có TrustManager đúng không tự chứng minh hostname verification đã bật**. Với những client dựa trên `SSLSocket`/`SSLEngine`, driver còn phải đặt thuật toán kiểm tra endpoint hoặc thực hiện kiểm tra tên tương đương. Vì thế đừng kết luận “có truststore là an toàn” trước khi kiểm tra hành vi thực tế của driver.

### 4.1. Dùng truststore mặc định hay truststore riêng?

**Truststore mặc định:** tiện cho chứng chỉ được ký bởi CA công khai mà runtime tin cậy. Cần biết bản build JDK/container đang dùng truststore nào; môi trường container tối giản có thể thiếu CA mong đợi.

**Truststore riêng:** phù hợp với CA nội bộ hoặc khi tổ chức muốn giới hạn rõ những CA được chấp nhận. Chú ý: khi tạo một truststore riêng chỉ chứa CA của database, các kết nối TLS khác dùng chung `SSLContext` đó có thể không tin các CA công khai nữa. Nên cấu hình **theo từng client/driver** thay vì đổi một cấu hình toàn JVM nếu ứng dụng còn gọi các hệ thống khác.

Đừng đưa private key của CA vào ứng dụng. Chỉ đưa **chứng chỉ công khai của CA được phép tin** vào truststore.

## 5. Ví dụ Java: tạo SSLContext từ PKCS#12 truststore

Ví dụ sử dụng Java tiêu chuẩn, không phụ thuộc database cụ thể. Truststore chứa chứng chỉ CA dùng để xác minh server. Mật khẩu được lấy từ secret/configuration của ứng dụng khi khởi tạo; mã không đặt cứng mật khẩu.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

final class DatabaseTls {
    private DatabaseTls() {}

    static SSLContext fromTrustStore(
        Path trustStorePath,
        char[] trustStorePassword
    ) throws Exception {
        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStorePath)) {
            trustStore.load(in, trustStorePassword);
        }

        TrustManagerFactory trustFactory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustFactory.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null, // chưa cấu hình client certificate
            trustFactory.getTrustManagers(),
            new SecureRandom()
        );
        return context;
    }
}
~~~

**Cách hiểu đúng:** `TrustManagerFactory` kiểm tra chain dựa trên CA trong truststore; phiên bản TLS được thương lượng theo cấu hình JVM/endpoint/driver. `SSLContext.getInstance("TLS")` không tự ép mọi kết nối chạy TLS 1.3. Nếu chính sách yêu cầu **TLS 1.2 trở lên** hoặc chỉ TLS 1.3, hãy cấu hình bộ giao thức được phép ở lớp driver/JSSE và kiểm tra tính tương thích thực, thay vì suy ra từ tên `SSLContext`.

Mã tạo `SSLContext` chưa thực hiện kết nối, chưa kiểm tra SAN; ứng dụng phải **truyền context vào driver và giữ hostname verification hoạt động**. Khi dùng nhiều kho NoSQL có các CA khác nhau, có thể tạo những SSLContext riêng tương ứng.

### 5.1. Bổ sung chứng chỉ client cho mTLS

Nếu server yêu cầu xác thực client bằng chứng chỉ, cần thêm keystore chứa **private key + certificate chain** của ứng dụng:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

static SSLContext mutualTlsContext(
    Path trustPath, char[] trustPassword,
    Path clientKeyPath, char[] clientKeyPassword
) throws Exception {
    KeyStore trustStore = KeyStore.getInstance("PKCS12");
    try (InputStream input = Files.newInputStream(trustPath)) {
        trustStore.load(input, trustPassword);
    }
    TrustManagerFactory trusts =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
    trusts.init(trustStore);

    KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
    try (InputStream input = Files.newInputStream(clientKeyPath)) {
        clientKeyStore.load(input, clientKeyPassword);
    }
    KeyManagerFactory keys =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
    keys.init(clientKeyStore, clientKeyPassword);

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
        keys.getKeyManagers(),
        trusts.getTrustManagers(),
        new SecureRandom()
    );
    return context;
}
~~~

Đây là phần thân **phương thức** để đặt trong một lớp tiện ích; ví dụ dùng chung mật khẩu để mở keystore và mở private key. Trong hệ thống thật, hai mật khẩu có thể khác nhau, và secret cần được truyền qua cơ chế quản lý bí mật phù hợp.

Với mTLS, **hai phía phải xác minh nhau**: Java xác minh server; server xác minh client theo CA và chính sách của server. Lỗi mTLS có thể xuất hiện dù client đã tin đúng CA của server nếu server không tin chứng chỉ client, thiếu client key hoặc chứng chỉ không phù hợp mục đích `clientAuth`.

## 6. MongoDB: bật TLS và xác minh endpoint

Kết nối MongoDB có thể dùng `mongodb://` với tham số `tls=true`. Với `mongodb+srv://`, TLS thường được bật mặc định theo quy tắc connection string, trừ khi bị cấu hình tắt rõ ràng; cần kiểm tra cấu hình thực tế của driver và cluster.

~~~text
mongodb://mongo-01.db.example.internal:27017/?tls=true
mongodb+srv://mongo-cluster.example.internal/
~~~

Trong Java Sync Driver, có thể truyền `SSLContext` đã cấu hình truststore:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

// tlsContext được tạo từ DatabaseTls.fromTrustStore(...).
ConnectionString uri = new ConnectionString(
    "mongodb://mongo-01.db.example.internal:27017/?tls=true"
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(uri)
    .applyToSslSettings(ssl -> ssl
        .enabled(true)
        .context(tlsContext)
        .invalidHostNameAllowed(false))
    .build();

try (MongoClient mongo = MongoClients.create(settings)) {
    Document answer = mongo
        .getDatabase("app")
        .runCommand(new Document("ping", 1));
    // Chỉ dùng thông tin tình trạng thành công/lỗi khi ghi log.
}
~~~

Ví dụ là đoạn cấu hình **đặt trong phương thức khởi tạo hoặc bài kiểm tra kết nối**, chưa bao gồm tài khoản database, cấu hình pool, retry và wiring dependency injection. Trong ứng dụng server, thường tạo `MongoClient` dùng chung và đóng khi ứng dụng dừng, **không** tạo mới cho từng HTTP request.

Điểm quan trọng:

1. `enabled(true)` bắt buộc giao thức TLS cho các kết nối mà client này mở.
2. `context(tlsContext)` sử dụng CA do ứng dụng chỉ định.
3. `invalidHostNameAllowed(false)` giữ kiểm tra hostname; không dùng `true` để bỏ lỗi chứng chỉ.
4. Với replica set/sharded cluster, driver có thể kết nối đến **nhiều node được discover**. Chứng chỉ của từng node phải khớp với hostname mà driver sử dụng.
5. TLS vận chuyển không quyết định `readConcern`, `writeConcern`, giao dịch hoặc quyền truy cập collection.

Nếu chuyển qua proxy hay hostname của cluster, kiểm tra cả tên ban đầu và tên các endpoint sau discovery. Lỗi hostname ở node phụ thường chỉ xuất hiện khi failover hoặc driver mở kết nối mới, nên thử cả đường chuyển đổi node.

## 7. Redis: dùng TLS endpoint và xác minh peer

Redis có thể được triển khai hỗ trợ TLS hoặc plaintext tùy cấu hình server/dịch vụ managed. Trong URI, `rediss://` thường biểu thị kết nối Redis qua TLS, còn `redis://` thường là kết nối không TLS.

~~~text
rediss://cache.db.example.internal:6380
~~~

**Đừng đoán rằng mọi Redis TLS đều dùng cổng 6380.** Cổng và chính sách xác thực phụ thuộc hạ tầng. Chỉ sử dụng endpoint và port do cấu hình triển khai thực cung cấp.

Ví dụ khởi tạo RedisURI với Lettuce:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder
    .redis("cache.db.example.internal", 6380)
    .withSsl(true)
    .withVerifyPeer(true)
    .build();

RedisClient client = RedisClient.create(uri);
try (StatefulRedisConnection<String, String> connection =
         client.connect()) {
    String result = connection.sync().ping();
} finally {
    client.shutdown();
}
~~~

Code tập trung vào TLS nên bỏ qua cách cung cấp **Redis ACL username/password**. Trong triển khai thật, phải lấy thông tin đăng nhập từ secret manager hoặc cấu hình bảo mật và truyền bằng API hỗ trợ, tránh nối password vào URI rồi log ra. Nếu Redis dùng CA nội bộ, cần cấu hình trust manager / SSL options của Lettuce theo phiên bản driver đang sử dụng; cấu hình ở `RedisURI` một mình không khiến JVM tự tin CA nội bộ.

Lettuce cung cấp các API sync, async và reactive; bất kể API nào, vẫn phải dùng TLS đúng cho kết nối thực. **Việc đổi sang reactive không làm chứng chỉ đáng tin hơn.**

Nếu Redis chỉ làm cache, tính an toàn TLS vẫn quan trọng: cache có thể chứa token phiên, thông tin hồ sơ và kết quả nhạy cảm. Ngược lại, TLS không biến dữ liệu cache thành dữ liệu bền vững; hãy xem thêm persistence, replication, TTL, eviction và phân quyền.

## 8. Cassandra: client-to-node TLS, node-to-node là một phần khác

Trong Cassandra, cần phân biệt **mã hóa kết nối client tới node** và **mã hóa giao tiếp giữa các node**. Mã hóa cổng client/native protocol phải được bật và cấu hình đúng phía Cassandra, rồi Java driver sử dụng TLS khi kết nối. Chỉ bật TLS ở client mà server vẫn chạy plaintext sẽ dẫn đến lỗi handshake thay vì một kết nối an toàn.

Một hướng khởi tạo Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import javax.net.ssl.SSLContext;

SSLContext context = DatabaseTls.fromTrustStore(
    trustStorePath, trustStorePassword
);

try (CqlSession session = CqlSession.builder()
    .addContactPoint(
        new InetSocketAddress("cass-01.db.example.internal", 9042)
    )
    .withLocalDatacenter("dc1")
    .withSslContext(context)
    .build()) {
    session.execute("SELECT release_version FROM system.local");
}
~~~

Ở đây `trustStorePath` và `trustStorePassword` đến từ cấu hình/secret thực; `dc1`, host và port chỉ là ví dụ. Cần kiểm tra đúng datacenter, topology, authentication provider và cổng TLS trong triển khai.

**Điểm bắt buộc phải kiểm chứng ở Cassandra driver:** cách cấu hình **endpoint identity / hostname verification** của **phiên bản driver và SSL engine factory** đang dùng. Chỉ gọi `withSslContext(context)` có thể không đủ để khẳng định driver sẽ so SAN với DNS hostname trong mọi phiên bản/cách cấu hình. Hãy bật và xác nhận cơ chế này theo API/tài liệu đúng phiên bản; nếu driver hoặc cấu hình không hỗ trợ, cần thay đổi cách kết nối/triển khai để có xác minh danh tính đúng, không bỏ qua yêu cầu.

Trong cluster, driver tiếp tục mở kết nối tới các node được discover. Chứng chỉ phải bao phủ danh tính mà driver dùng cho từng node. Việc cùng cluster có chứng chỉ từ một CA chưa đủ nếu các node quảng bá địa chỉ IP mà chứng chỉ chỉ có DNS SAN.

Mã hóa node-to-node, consistency level, replica count và các bảo đảm ghi/đọc là những cấu hình độc lập. TLS bảo vệ đường truyền, không tự làm một truy vấn Cassandra đạt `QUORUM` hay giao dịch ACID theo nghĩa quan hệ.

## 9. Neo4j: URI scheme nói lên chính sách mã hóa

Neo4j Java Driver hỗ trợ các URI scheme với ngữ nghĩa bảo mật riêng. Các dạng thường gặp:

| Scheme | Ý nghĩa hướng cấu hình |
|---|---|
| `neo4j+s://` | Routing qua Neo4j, TLS với chứng chỉ được xác minh theo cơ chế tin cậy |
| `bolt+s://` | Kết nối Bolt trực tiếp, TLS với xác minh chứng chỉ |
| `neo4j+ssc://` / `bolt+ssc://` | Chấp nhận chứng chỉ tự ký theo chính sách tương ứng; **không chọn cho production chỉ để bỏ lỗi chứng chỉ** |
| `neo4j://` / `bolt://` | Không thể suy ra có xác minh TLS từ tên scheme này; phải kiểm tra cấu hình thực |

Nên ưu tiên `+s` với chuỗi chứng chỉ CA đáng tin trong môi trường cần xác minh danh tính server. Với chứng chỉ do CA nội bộ cấp, cấu hình trust phù hợp bằng cơ chế mà Neo4j driver phiên bản sử dụng hỗ trợ; không tự đổi sang `+ssc` như một giải pháp cho thiếu CA.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String url = "neo4j+s://graph.db.example.internal:7687";
String username = neo4jUsername; // lấy từ cấu hình
String password = neo4jPassword; // lấy từ secret manager

try (Driver driver = GraphDatabase.driver(
         url,
         AuthTokens.basic(username, password)
     )) {
    driver.verifyConnectivity();
}
~~~

Trong ví dụ, credential không được hardcode; URI và cách xác minh CA phụ thuộc driver/triển khai. `verifyConnectivity()` là phép kiểm tra kết nối ở mức driver; trong vận hành, cần kiểm tra thêm **đường routing và các node mà driver tiếp cận sau failover**. Với môi trường managed, tuân theo endpoint/scheme và chính sách CA do dịch vụ cung cấp.

TLS không thay thế role/privilege của Neo4j. Hãy dùng tài khoản có quyền tối thiểu cho truy vấn đồ thị và quản lý mật khẩu/secret tách khỏi mã nguồn.

## 10. Kiểm thử xác minh chứng chỉ bằng các trường hợp âm

Một kết nối “thành công” chứng minh ít hơn bạn tưởng. Nếu cấu hình vô tình tin mọi chứng chỉ hoặc bỏ qua hostname verification, kết nối vẫn thành công khi gặp server giả mạo. Vì vậy phải kiểm thử **lỗi dự kiến**.

| Kịch bản | Kết quả cần mong đợi |
|---|---|
| Chứng chỉ server hợp lệ, chain tin cậy, SAN đúng | Kết nối TLS thành công |
| Chứng chỉ được ký bởi CA khác, chưa được tin | Bắt tay TLS **thất bại** |
| CA được tin nhưng SAN **không khớp hostname** | Kết nối **thất bại** |
| Chứng chỉ hết hạn hoặc chưa có hiệu lực | Bắt tay/xác minh **thất bại** |
| Client mTLS không có chứng chỉ khi server yêu cầu | Xác thực/bắt tay **thất bại** |
| Client dùng TLS nhưng server endpoint chỉ nhận plaintext | Kết nối **thất bại**; không tự fallback sang plaintext |
| Node mới trong cluster có SAN/CA sai | Kết nối tới node đó **thất bại**, phải có cảnh báo |

**Không cần tấn công mạng thật để kiểm thử:** triển khai server test hoặc TLS proxy có chứng chỉ kiểm soát trong môi trường thử nghiệm, rồi kiểm tra hành vi Java driver. Bài kiểm tra “sai SAN phải thất bại” là cách phát hiện sớm cấu hình bỏ qua hostname verification.

### 10.1. Kiểm tra chứng chỉ và đường TLS từ môi trường triển khai

Có thể dùng công cụ quản trị TLS trong môi trường được phép, ví dụ:

~~~bash
# Chạy từ host có thể truy cập endpoint; ví dụ TLS trực tiếp.
openssl s_client \
  -connect mongo-01.db.example.internal:27017 \
  -servername mongo-01.db.example.internal \
  -showcerts
~~~

Kết quả giúp quan sát chứng chỉ và phiên TLS khi endpoint hỗ trợ TLS trực tiếp, nhưng **không thay thế kiểm thử xác minh chain + hostname của Java driver**. Một số giao thức cần cơ chế bắt tay riêng hoặc được proxy quản lý; phải dùng lệnh/công cụ tương thích endpoint. Không dán output có thông tin nội bộ hay secret lên hệ thống công khai.

Kiểm tra bổ sung từ runtime Java:

1. Ứng dụng có đúng truststore/CA và certificate chain hay không?
2. Tên DNS đang dùng có nằm trong SAN không?
3. Tất cả endpoint cluster/proxy đều dùng chứng chỉ hợp lệ?
4. Driver có tắt `invalidHostNameAllowed`, `verifyPeer` hay các lựa chọn tương tự không?
5. Kết nối failover/rotation có tái xác minh đúng endpoint không?

## 11. Những lỗi TLS thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `PKIX path building failed` | JVM không xây được chain đến CA đáng tin, thiếu intermediate hoặc CA sai | Truststore đang dùng, chain do server gửi, chứng chỉ CA |
| `No subject alternative names matching` / hostname mismatch | DNS/IP gọi tới khác SAN của certificate | Tên endpoint, SAN, địa chỉ do driver cluster discovery trả về |
| `CertificateExpiredException` / `CertificateNotYetValidException` | Chứng chỉ quá hạn, chưa tới hiệu lực hoặc clock sai | `notBefore`, `notAfter`, thời gian trên host |
| `handshake_failure` | Không thống nhất giao thức/cipher, thiếu client certificate, cấu hình server | TLS version, chính sách mTLS, lỗi phía server, cấu hình JSSE |
| `Unrecognized SSL message, plaintext connection?` | Client TLS nói chuyện với endpoint plaintext hoặc sai cổng/proxy | Scheme/port, cấu hình TLS server, routing |
| Kết nối cũ còn hoạt động, kết nối mới lỗi | Chứng chỉ mới sai, CA rotation chưa đủ, endpoint failover khác | Cấu hình trên từng node, truststore được reload hay chưa |
| Chỉ một phần cluster lỗi | Một node quảng bá địa chỉ không có SAN phù hợp, cấu hình không đồng nhất | Danh sách node/advertised address, certificate per node |

Thông điệp cụ thể thay đổi theo JDK và driver. **Không sửa lỗi bằng cách đặt TrustManager tin mọi chứng chỉ** hoặc tắt kiểm tra hostname; phải tìm nguyên nhân gốc.

### 11.1. Phân biệt lỗi TLS và lỗi xác thực database

Một kết nối TLS hợp lệ có thể vẫn bị từ chối vì username/password, ACL hoặc role. Ngược lại, nếu TLS handshake lỗi, quá trình xác thực tài khoản database có thể chưa bắt đầu. Cách điều tra:

~~~text
DNS/Network -> TCP -> TLS handshake/verification
            -> Database authentication/authorization
            -> Query execution -> Application mapping
~~~

Đo từng giai đoạn giúp phân biệt lỗi kết nối với lệnh nghiệp vụ. Retry một cách mù quáng không giải quyết thiếu CA, sai SAN hoặc tài khoản sai, mà có thể tăng tải lên hệ thống.

## 12. Xoay vòng chứng chỉ và thay đổi CA không gián đoạn

Chứng chỉ có ngày hết hạn. Kết nối đang mở có thể tiếp tục hoạt động theo phiên đã thiết lập, nhưng kết nối mới sau khi pool mở thêm, kết nối lại hoặc chuyển node có thể thất bại. Vì vậy phải chuẩn bị cho việc **rotation**.

### 12.1. Quy trình CA rotation có giai đoạn chồng lấp

Một quy trình phổ biến:

1. **Kiểm kê:** định vị endpoint, CA hiện tại, SAN, hạn chứng chỉ, driver, truststore, mTLS client keys và các ứng dụng phụ thuộc.
2. **Chuẩn bị CA mới:** phát hành/chấp nhận CA mới theo quy trình an toàn; cập nhật truststore ứng dụng để tạm tin **cả CA cũ và CA mới** trong giai đoạn chuyển đổi nếu chính sách cho phép.
3. **Phát hành và triển khai cert server mới:** chứng chỉ mới có SAN đúng và chain được server gửi đầy đủ; thay đổi từng node/proxy theo khả năng vận hành.
4. **Kiểm thử kết nối mới và failover:** chủ động mở kết nối mới từ Java, kiểm tra tất cả node và endpoint có thể được discover.
5. **Theo dõi handshake errors và thời gian còn hạn:** bảo đảm không còn ứng dụng chỉ tin CA cũ.
6. **Thu hồi CA cũ khỏi truststore:** chỉ sau khi mọi endpoint và client liên quan đã chuyển; thay đổi theo quy trình phê duyệt của tổ chức.

Nếu chỉ thay **leaf certificate** mà giữ cùng CA, client có thể không cần cập nhật truststore; vẫn phải xác minh SAN, thời hạn và hành vi reload ở proxy/server.

### 12.2. JVM/driver có tự đọc lại truststore không?

**Đừng mặc định có.** Nhiều ứng dụng nạp truststore thành `SSLContext` khi khởi tạo, rồi giữ client/pool lâu dài. Thay file trên disk chưa chắc cập nhật trust manager đã tạo. Cần một trong các chiến lược được hỗ trợ:

- Rolling restart ứng dụng và kiểm tra kết nối mới.
- Thay/recreate driver client hoặc SSLContext bằng cơ chế reload an toàn nếu thư viện hỗ trợ.
- Giải pháp quản lý chứng chỉ chuyên dụng có cơ chế phân phối/reload đã được kiểm chứng.

Khi rotate chứng chỉ **client mTLS**, server phải tin chain mới trước khi ứng dụng chuyển sang key mới, và phải xác định việc thu hồi/chặn chứng chỉ cũ.

### 12.3. Cảnh báo trước hạn

Theo dõi ngày hết hạn certificate ở **tất cả endpoint**, không chỉ hostname public đầu vào. Đặt ngưỡng cảnh báo phù hợp với thời gian cấp và triển khai cert. Ngoài expiry, theo dõi:

- Tỷ lệ TLS handshake failure theo driver và endpoint.
- Số connection mới thành công/thất bại, lỗi pool acquisition.
- Certificate rotation deployment status, node nào còn cert cũ.
- Thay đổi số lượng node và danh sách advertised hostname.

Không ghi certificate private key, mật khẩu, URI chứa credential hoặc toàn bộ truststore vào log/metrics.

## 13. Cấu hình an toàn cho môi trường triển khai

### 13.1. Nguyên tắc cấu hình tối thiểu

| Nội dung | Cách làm |
|---|---|
| **Bật TLS** | Chỉ kết nối đến endpoint TLS; kiểm tra scheme/port và cấu hình server thực tế |
| **Tin đúng CA** | Chọn CA công khai được chấp nhận hoặc truststore riêng với CA nội bộ |
| **Kiểm tra hostname** | Bảo đảm SAN khớp DNS/IP; không dùng tùy chọn bỏ qua validation |
| **Giao thức** | Ưu tiên TLS 1.3 khi tương thích; yêu cầu tối thiểu TLS 1.2 theo chính sách và kiểm thử |
| **Credential** | Tách account/password/token khỏi certificate/keystore; dùng secret manager |
| **mTLS nếu yêu cầu** | Client key trong keystore được bảo vệ, server tin CA cấp client cert |
| **Connection lifecycle** | Tạo pool/client hợp lý, giới hạn timeout và quan sát reconnect/failover |
| **Network control** | Firewall/private network/allowlist theo nhu cầu; TLS vẫn được dùng |
| **Rotation** | Có quy trình chồng lấp CA và thử mở kết nối mới sau thay đổi |
| **Audit** | Ghi danh tính dịch vụ, thao tác quản trị và lỗi phù hợp, hạn chế lộ dữ liệu |

**Không lưu password trong mã nguồn, file mẫu commit Git hoặc URL được log.** Có thể đưa đường dẫn secret và các giá trị không nhạy cảm vào cấu hình môi trường; secret nên do cơ chế quản lý bí mật cấp trong lúc chạy. Tránh đặt mật khẩu truststore/keystore trong command-line nếu môi trường có thể hiển thị tham số tiến trình.

### 13.2. Mẫu cấu hình ứng dụng (minh họa)

~~~yaml
database:
  mongo:
    uri: "mongodb://mongo-01.db.example.internal:27017/?tls=true"
  redis:
    host: "cache.db.example.internal"
    port: 6380
    tls: true
    verify-peer: true
  cassandra:
    contact-points: ["cass-01.db.example.internal"]
    tls: true
    local-datacenter: "dc1"
  neo4j:
    uri: "neo4j+s://graph.db.example.internal:7687"
  tls:
    trust-store-path: "/run/secrets/db-truststore.p12"
    # Password do secret manager cung cấp, không lưu trong YAML.
~~~

Đây là **cấu hình ứng dụng tự định nghĩa**, không phải bộ key có sẵn được Spring Boot hoặc tất cả driver tự động hiểu. Cần viết mã binding và truyền giá trị vào MongoDB, Lettuce, Cassandra, Neo4j theo API phiên bản thực; các database có thể cần truststore riêng. Nếu có password, dùng nguồn secret phù hợp.

### 13.3. TLS và độ trễ, thông lượng

TLS có chi phí handshake, xác minh chứng chỉ và mã hóa. Để hạn chế chi phí không cần thiết:

- Tái sử dụng client và connection pool phù hợp; tránh mở TLS handshake mỗi request.
- Đo p50/p95/p99 của **connection acquisition**, handshake (nếu có metrics), round trip database và API end-to-end.
- Tính cả tình huống mở lại kết nối hàng loạt sau failover hoặc khi chứng chỉ rotate.
- Tránh bật quá nhiều kết nối đồng thời vì pool hoặc database chưa chắc chịu được.

Không đánh đổi **xác minh chứng chỉ** để cải thiện vài mili giây. Nếu TLS khiến hệ thống chậm đáng kể, phải đo nguồn chi phí và sửa topology/pool/cipher suite phù hợp trong giới hạn chính sách bảo mật.

## 14. Bài tập tình huống

**Bối cảnh:** một ứng dụng Java truy cập MongoDB lưu đơn hàng, Redis lưu cache, Cassandra lưu sự kiện và Neo4j phục vụ truy vấn quan hệ. Hạ tầng dùng CA nội bộ, mỗi database có hostname riêng. MongoDB replica set gồm ba node, Neo4j có cluster routing, Redis đi qua proxy và Cassandra quảng bá địa chỉ node nội bộ.

Nhóm triển khai gặp các vấn đề:

1. MongoDB kết nối thành công với node đầu, nhưng khi failover sang node thứ hai thì driver báo hostname mismatch.
2. Redis client báo `PKIX path building failed` dù cache TLS endpoint hoạt động bình thường từ một ứng dụng khác.
3. Cassandra client được truyền `SSLContext` nhưng chưa chứng minh được hostname verification đã bật.
4. Neo4j có người đề xuất đổi `neo4j+s://` thành `neo4j+ssc://` để “kết nối cho nhanh”.
5. Sau khi thay file truststore tại runtime, ứng dụng Java vẫn không tin CA vừa được thêm.

**Yêu cầu:**

- Chỉ ra cơ chế TLS hoặc chứng chỉ cần kiểm tra cho **từng sự cố**.
- Thiết kế danh sách test dương tính và âm tính để chứng minh ứng dụng xác minh server.
- Đề xuất quy trình xoay vòng CA có thể thực hiện mà không khiến client cũ bị từ chối.
- Giải thích vì sao có thể kết nối database thành công mà vẫn không đạt yêu cầu bảo mật.
- Phác thảo metric/cảnh báo hỗ trợ phát hiện lỗi cert trước khi dịch vụ gián đoạn.

**Hướng giải:**

- **MongoDB:** kiểm tra SAN trên cert node thứ hai và hostname mà replica set quảng bá. Cập nhật tên hoặc chứng chỉ đúng; không bật `invalidHostNameAllowed(true)`.
- **Redis:** xác định truststore thật mà JVM/Lettuce dùng, chain do proxy trình, CA nội bộ có nằm trong truststore hay không; đối chiếu hostname và TLS peer verification.
- **Cassandra:** xác định SSL engine factory và API driver phiên bản đang dùng; bật hoặc triển khai cơ chế xác minh endpoint identity phù hợp rồi **test chứng chỉ đúng CA nhưng sai SAN phải bị từ chối**.
- **Neo4j:** giữ scheme xác minh `+s`, cài CA/trust configuration hợp lệ; `+ssc` không phải một bản sửa lỗi chứng chỉ đúng chuẩn production.
- **Truststore rotation:** `SSLContext` cũ có thể đã được tạo và giữ trong pool. Cần reload được hỗ trợ hoặc rolling restart/recreate driver client, rồi thử mở connection mới.

Điều kiện test tối thiểu: chứng chỉ hợp lệ phải kết nối được; **CA không đáng tin, hostname sai và chứng chỉ hết hạn** phải bị từ chối; với mTLS, client không có cert phải thất bại nếu server bắt buộc mTLS.

## 15. Checklist trước khi đưa lên production

Trước khi cho phép một adapter Java truy cập kho dữ liệu NoSQL, kiểm tra:

1. **Đúng endpoint:** DNS, port, proxy và cluster discovery đã được kiểm kê đầy đủ.
2. **Đúng TLS:** mọi đoạn đường cần bảo vệ có TLS, không có fallback tự động về plaintext.
3. **Đúng chain:** CA/root/intermediate được nạp qua cơ chế tin cậy đã kiểm chứng.
4. **Đúng danh tính:** SAN khớp hostname/IP mà driver kết nối, kể cả node sau failover.
5. **Đúng chính sách:** protocol/cipher được cho phép và mTLS bật khi yêu cầu.
6. **Đúng quyền:** database account có quyền tối thiểu; TLS không thay authentication/authorization.
7. **Đúng vòng đời:** connection pool, timeout, reload/restart và certificate rotation có phương án.
8. **Đúng kiểm chứng:** test cả kết nối hợp lệ **và** các trường hợp cert sai bị từ chối.
9. **Đúng vận hành:** cảnh báo certificate expiry, handshake failure, reconnect và lỗi node.
10. **Đúng xử lý lỗi:** không bỏ qua verification, không retry vô hạn lỗi cấu hình và không log secret.

## 16. Ghi nhớ

**Bật TLS** mới bảo vệ dữ liệu trên đường truyền; **xác minh chuỗi chứng chỉ và hostname** mới giúp Java biết nó đang nói chuyện với đúng database. Khi cần **mTLS**, ứng dụng còn phải trình chứng chỉ client và bảo vệ private key. Truststore, keystore và SSLContext là các công cụ để thực thi chính sách đó trong Java, nhưng vẫn cần kiểm tra từng driver thực sự dùng chúng như thế nào.

Với MongoDB, Redis, Cassandra và Neo4j, hãy lựa chọn endpoint TLS phù hợp, kiểm chứng SAN ở mọi node/proxy, quản lý secret và vòng đời certificate, rồi thử cả tình huống chứng chỉ sai phải bị từ chối. Một cấu hình bảo mật đáng tin là cấu hình **được chứng minh bằng kết quả kết nối, test âm tính, quan sát lỗi và quy trình rotation**, không chỉ là một cờ `tls=true` trong file cấu hình.
