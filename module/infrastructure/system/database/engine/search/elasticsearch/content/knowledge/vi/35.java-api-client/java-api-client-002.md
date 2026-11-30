# Thiết lập transport, HTTPS, CA, API key và vòng đời kết nối

Elasticsearch Java API Client cung cấp API Java có kiểu dữ liệu để ứng dụng gửi request và đọc response từ Elasticsearch. Client cần một lớp transport để thực hiện giao tiếp HTTP, chuyển đổi JSON và quản lý kết nối. Trong môi trường production, transport còn phải được cấu hình HTTPS, tin cậy Certificate Authority (CA), gửi API key, đặt timeout phù hợp và được đóng đúng lúc khi ứng dụng dừng.

Thiết kế kết nối ảnh hưởng trực tiếp đến bảo mật và độ ổn định. Một ứng dụng nên tái sử dụng client trong suốt vòng đời process, xác minh certificate của server, lấy credential từ secret manager và giới hạn quyền API key. Không tạo một client mới cho mỗi request hoặc tắt xác minh TLS để né lỗi certificate.

## 1. Kiến trúc Java API Client và transport

Java API Client gồm ba lớp chính:

| Thành phần | Trách nhiệm |
|---|---|
| `ElasticsearchClient` | API cấp cao, cung cấp các request/response có kiểu dữ liệu như search, index, bulk và cluster info |
| `ElasticsearchTransport` | Kết nối API cấp cao với HTTP client, serialize request và deserialize response |
| Low-level REST client | Quản lý HTTP connection, connection pool, TLS, header, timeout và gửi request đến Elasticsearch |

Luồng request:

```mermaid
flowchart TD
    A[Ứng dụng Java] --> B[ElasticsearchClient]
    B --> C[ElasticsearchTransport]
    C --> D[Low-level REST client]
    D --> E[HTTPS + CA verification + API key]
    E --> F[Elasticsearch HTTP endpoint]
    F --> G[Response JSON]
    G --> D
    D --> C
    C --> B
    B --> A
```

Trong ví dụ của bài này, transport dùng `RestClientTransport` kết hợp low-level `RestClient`. Đây là HTTP transport cho REST API. Nó không phải transport protocol nội bộ giữa các node Elasticsearch trên cổng mặc định `9300`. Ứng dụng Java thường kết nối đến HTTP endpoint, mặc định là `9200`.

Với phiên bản client mới có thêm lựa chọn low-level REST 5 client, hãy dùng đúng transport adapter mà phiên bản thư viện cung cấp. Các ví dụ `RestClientTransport` bên dưới áp dụng cho dòng Java API Client tích hợp với `elasticsearch-rest-client` cổ điển; không trộn package hoặc dependency của hai loại low-level client trong cùng cấu hình.

## 2. Chọn phiên bản và khai báo dependency

Nên dùng Java API Client cùng major version với Elasticsearch server và kiểm tra ma trận tương thích của phiên bản cụ thể. Giữ phiên bản `elasticsearch-java` và low-level REST client đồng bộ để tránh lệch API hoặc dependency HTTP.

Ví dụ Maven:

```xml
<properties>
    <elasticsearch.version>8.17.4</elasticsearch.version>
    <jackson.version>2.17.2</jackson.version>
</properties>

<dependencies>
    <dependency>
        <groupId>co.elastic.clients</groupId>
        <artifactId>elasticsearch-java</artifactId>
        <version>${elasticsearch.version}</version>
    </dependency>

    <dependency>
        <groupId>org.elasticsearch.client</groupId>
        <artifactId>elasticsearch-rest-client</artifactId>
        <version>${elasticsearch.version}</version>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>${jackson.version}</version>
    </dependency>
</dependencies>
```

`8.17.4` chỉ là phiên bản minh họa. Khi triển khai, thay bằng phiên bản Java API Client/REST client tương thích với cluster và quản lý Jackson version qua dependency management của dự án. Nếu ứng dụng đã dùng một JSON-P mapper khác, có thể cấu hình mapper tương ứng thay cho Jackson.

## 3. Kết nối HTTP cơ bản

Trong môi trường development cô lập, có thể kết nối đến HTTP endpoint không bật TLS:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("localhost", 9200, "http")
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

ElasticsearchClient client = new ElasticsearchClient(transport);
```

Không dùng HTTP không mã hóa cho traffic production đi qua mạng không tin cậy. Khi Elasticsearch bật security mặc định hoặc được triển khai theo chuẩn production, dùng HTTPS và xác minh CA.

Kiểm tra kết nối bằng API `info()`:

```java
var info = client.info();
System.out.println("Cluster: " + info.clusterName());
System.out.println("Version: " + info.version().number());
```

Nếu lời gọi trả về thông tin cluster, ứng dụng đã kết nối và xác thực thành công cho endpoint này. Đây là smoke test đơn giản; vẫn cần kiểm tra quyền trên index mà ứng dụng thực sự sử dụng.

## 4. HTTPS và CA certificate

Khi Elasticsearch dùng HTTPS, server trình bày certificate trong TLS handshake. Java client phải tin cậy CA đã ký certificate đó và kiểm tra hostname của endpoint có khớp Subject Alternative Name (SAN) trong certificate hay không.

Trong môi trường tự quản lý, Elasticsearch thường cung cấp CA certificate riêng, ví dụ `http_ca.crt`. Ứng dụng nên nhận CA certificate từ kênh phân phối đáng tin cậy và đưa vào trust configuration. Không nên chỉ tin một certificate được tải từ endpoint đang bị nghi ngờ nếu chưa xác minh fingerprint hoặc nguồn phát hành.

### Tạo SSLContext từ CA certificate

Ví dụ dưới đây dùng `CertificateFactory` để đọc CA X.509, tạo trust store trong bộ nhớ và tạo `SSLContext`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import javax.net.ssl.SSLContext;
import org.apache.http.ssl.SSLContexts;

Path caPath = Path.of("/etc/app/certs/http_ca.crt");

CertificateFactory certificateFactory = CertificateFactory.getInstance("X.509");
Certificate caCertificate;
try (InputStream input = Files.newInputStream(caPath)) {
    caCertificate = certificateFactory.generateCertificate(input);
}

KeyStore trustStore = KeyStore.getInstance("pkcs12");
trustStore.load(null, null);
trustStore.setCertificateEntry("elasticsearch-http-ca", caCertificate);

SSLContext sslContext = SSLContexts.custom()
    .loadTrustMaterial(trustStore, null)
    .build();
```

Đây là trust store chỉ chứa CA được chỉ định. Nếu ứng dụng phải truy cập nhiều dịch vụ HTTPS với các CA khác nhau, cần kết hợp trust store phù hợp thay vì vô tình loại bỏ các CA mà ứng dụng đang cần. File CA không phải private key và không cần được giữ bí mật như API key, nhưng tính toàn vẹn và nguồn gốc của nó phải được bảo vệ.

### Tạo REST client dùng HTTPS

Sau khi có `SSLContext`, cấu hình endpoint với scheme `https`:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setSSLContext(sslContext)
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

ElasticsearchClient client = new ElasticsearchClient(transport);
```

REST client giữ cơ chế hostname verification mặc định. Hostname trong `HttpHost` phải khớp SAN của certificate. Không thêm `NoopHostnameVerifier`, không tắt certificate validation và không dùng trust-all strategy trong production.

Nếu certificate được ký bởi public CA đã nằm trong trust store mặc định của JVM, có thể không cần tạo SSLContext riêng. Tuy vậy, ứng dụng vẫn phải dùng `https` và giữ nguyên kiểm tra hostname.

## 5. Kết nối nhiều node hoặc qua load balancer

REST client có thể nhận nhiều HTTP endpoint để lựa chọn node khi một endpoint không khả dụng:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-data-01.internal", 9200, "https"),
    new HttpHost("es-data-02.internal", 9200, "https"),
    new HttpHost("es-data-03.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setSSLContext(sslContext)
).build();
```

Các endpoint cần có certificate phù hợp với hostname tương ứng và có thể truy cập từ runtime của ứng dụng. Nếu hạ tầng cung cấp một HTTPS load balancer ổn định, ứng dụng có thể kết nối đến endpoint đó thay vì liệt kê từng node. Khi dùng load balancer, cấu hình health check, timeout và TLS termination/upstream TLS phải phù hợp với Elasticsearch.

Không dùng địa chỉ transport `9300` trong `HttpHost` cho Java REST client. Không đưa địa chỉ node nội bộ mà ứng dụng không thể route đến vào danh sách endpoint.

## 6. API key authentication

Đối với service-to-service, API key thường phù hợp hơn việc chia sẻ mật khẩu người dùng. Tạo API key trên Elasticsearch bằng tài khoản có quyền quản trị credential:

```http
POST _security/api_key
{
  "name": "orders-service",
  "expiration": "30d",
  "role_descriptors": {
    "orders-reader": {
      "cluster": [],
      "indices": [
        {
          "names": ["orders-*"],
          "privileges": ["read", "view_index_metadata"]
        }
      ]
    }
  }
}
```

Response tạo key có trường `encoded`. Lưu giá trị này ngay vào secret manager; không đưa nó vào source code, `application.yml`, Git, log hoặc command-line argument. API key chỉ có quyền hiệu lực trong phạm vi quyền của user tạo key và role descriptor được khai báo; hãy tạo key từ identity có quyền tối thiểu.

### Gửi API key trong Authorization header

Với low-level `RestClient`, có thể cấu hình default header:

```java
import org.apache.http.Header;
import org.apache.http.message.BasicHeader;

String encodedApiKey = secretProvider.get("ELASTICSEARCH_API_KEY");

Header[] defaultHeaders = new Header[] {
    new BasicHeader("Authorization", "ApiKey " + encodedApiKey)
};

RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setDefaultHeaders(defaultHeaders)
 .setHttpClientConfigCallback(httpClientBuilder ->
     httpClientBuilder.setSSLContext(sslContext)
 )
 .build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);
ElasticsearchClient client = new ElasticsearchClient(transport);
```

`encodedApiKey` là giá trị `encoded` do API tạo key trả về, không phải `id` hoặc `api_key` riêng lẻ. Header phải có tiền tố `ApiKey` và một dấu cách. Không log giá trị header trong interceptor hoặc HTTP wire logging.

Nếu ứng dụng dùng Basic authentication, có thể cấu hình credentials provider trong HTTP client, nhưng không nên nhúng username/password vào mã nguồn. Với ứng dụng production, API key riêng theo service thường dễ giới hạn quyền, rotation và thu hồi hơn.

## 7. Quản lý CA, API key và rotation

CA certificate và API key có vòng đời khác nhau:

| Thành phần | Có phải bí mật? | Khi thay đổi | Việc ứng dụng cần làm |
|---|---|---|---|
| CA certificate | Không phải private secret, nhưng cần bảo vệ tính toàn vẹn | Khi CA được thay hoặc trust chain thay đổi | Cập nhật trust store, xác minh chain và hostname |
| Server certificate | Chứa public key; private key nằm ở server | Khi hết hạn hoặc rotation | Thường không cần đổi client nếu CA tin cậy vẫn giữ nguyên và SAN hợp lệ |
| API key | Có, là credential xác thực | Khi rotation, hết hạn hoặc thu hồi | Nạp key mới vào secret manager và khởi tạo/cập nhật header cho client |
| Client private key (nếu mTLS) | Có | Khi rotation hoặc thu hồi certificate | Cập nhật key/certificate và SSLContext phù hợp |

Quy trình rotation API key nên thực hiện theo thứ tự:

1. Tạo API key mới với quyền và thời hạn phù hợp.
2. Lưu key mới trong secret manager.
3. Cập nhật ứng dụng để dùng key mới; nếu header được tạo lúc khởi tạo client, cần thay client hoặc dùng cơ chế credential reload đã thiết kế.
4. Gọi API kiểm tra danh tính và một thao tác nghiệp vụ đại diện.
5. Xác nhận mọi instance đã dùng key mới.
6. Invalidate key cũ sau khi chuyển đổi thành công.

Khi CA sắp được thay, có thể triển khai trust store chứa cả CA cũ và CA mới trước khi server chuyển certificate sang CA mới. Sau khi mọi endpoint đã dùng certificate mới và client xác minh thành công, mới loại CA cũ khỏi trust store. Cách chuyển tiếp này tránh khoảng thời gian client không tin cậy server.

## 8. Timeout, connection pool và cấu hình HTTP client

REST client quản lý connection pool và tái sử dụng kết nối. Cần đặt timeout theo đặc điểm workload thay vì để mọi request chờ vô hạn. Với low-level REST client cổ điển, có thể cấu hình timeout và pool như sau:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setRequestConfigCallback(requestConfigBuilder ->
    requestConfigBuilder
        .setConnectTimeout(5_000)
        .setConnectionRequestTimeout(5_000)
        .setSocketTimeout(60_000)
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder
        .setSSLContext(sslContext)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(50)
).build();
```

Ý nghĩa các thông số:

| Thông số | Ý nghĩa | Cách chọn |
|---|---|---|
| Connect timeout | Thời gian tối đa để mở kết nối đến endpoint | Đặt ngắn để phát hiện endpoint không thể kết nối |
| Connection request timeout | Thời gian chờ lấy connection từ pool | Theo dõi nếu pool cạn hoặc concurrency quá cao |
| Socket timeout | Thời gian chờ dữ liệu response trên socket | Chọn theo latency và loại request; bulk/report có thể cần dài hơn search thông thường |
| Max connections | Số connection tối đa trong pool | Cân theo concurrency, số endpoint và giới hạn server |

Timeout không giống nhau: connect timeout xử lý việc thiết lập socket, connection request timeout xử lý chờ pool, còn socket timeout xử lý thời gian chờ response. Tăng tất cả timeout lên rất lớn có thể che giấu nghẽn và làm thread ứng dụng bị giữ lâu.

Không đặt pool quá lớn mà không đo. Quá nhiều connection đồng thời có thể tăng áp lực lên Elasticsearch, proxy và hệ điều hành. Theo dõi pool utilization, request latency, thread pool rejection và số connection đang mở để điều chỉnh.

## 9. Gọi API bằng Java client

Sau khi khởi tạo `ElasticsearchClient`, dùng API có kiểu dữ liệu để gọi Elasticsearch. Ví dụ lấy thông tin cluster:

```java
var info = client.info();
System.out.println(info.clusterName());
System.out.println(info.version().number());
```

Ví dụ search document:

```java
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<OrderDocument> response = client.search(s -> s
        .index("orders")
        .size(20)
        .query(q -> q
            .term(t -> t
                .field("status")
                .value("PAID")
            )
        ),
    OrderDocument.class
);

for (Hit<OrderDocument> hit : response.hits().hits()) {
    OrderDocument order = hit.source();
    System.out.println(hit.id() + " -> " + order);
}
```

`OrderDocument` là POJO/record do ứng dụng định nghĩa và phải tương thích với cấu trúc document trong index. Nếu API trả lỗi xác thực, kiểm tra credential; nếu trả lỗi phân quyền, kiểm tra role descriptor và index privilege. Việc `client.info()` thành công không chứng minh key có quyền search trên `orders`.

## 10. Xử lý exception và retry

Các lời gọi đồng bộ thường có thể ném `IOException` khi lỗi I/O/transport và `ElasticsearchException` khi server trả lỗi được client giải mã. Cần phân biệt lỗi kết nối, lỗi TLS, lỗi HTTP và lỗi nghiệp vụ:

```java
try {
    var info = client.info();
    System.out.println(info.clusterName());
} catch (IOException e) {
    // DNS, TCP, TLS, timeout hoặc lỗi I/O
    logger.error("Cannot communicate with Elasticsearch", e);
} catch (co.elastic.clients.elasticsearch._types.ElasticsearchException e) {
    // Elasticsearch trả lỗi HTTP/API, ví dụ 401, 403 hoặc 4xx/5xx
    logger.error("Elasticsearch API request failed", e);
}
```

Không retry mọi lỗi giống nhau:

- `401`: dừng retry credential sai; kiểm tra API key/secret và rotation.
- `403`: retry không giúp nếu quyền chưa thay đổi; sửa role/privilege.
- `400`: thường là request/mapping/query sai; sửa payload.
- `429`: có thể retry có giới hạn với exponential backoff và jitter, đồng thời giảm concurrency/backpressure.
- `502`, `503`, `504` hoặc lỗi kết nối tạm thời: cân nhắc retry bounded nếu operation an toàn và request deadline còn đủ.
- Timeout với thao tác ghi: không mặc định request chưa được thực hiện; kiểm tra idempotency hoặc đọc trạng thái trước khi gửi lại.

Với thao tác ghi, dùng document ID ổn định hoặc idempotency strategy khi phù hợp để giảm nguy cơ tạo document trùng khi client không nhận được response nhưng server đã xử lý request. Không retry vô hạn vì có thể khuếch đại sự cố.

## 11. Vòng đời kết nối và đóng tài nguyên

`RestClient` sở hữu connection pool, socket và các tài nguyên HTTP nền. `RestClientTransport` bọc low-level client để Java API Client sử dụng. Khi ứng dụng dừng, cần đóng transport một lần để giải phóng tài nguyên của transport và low-level client.

Ví dụ chương trình độc lập:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).setDefaultHeaders(defaultHeaders)
 .setHttpClientConfigCallback(httpClientBuilder ->
     httpClientBuilder.setSSLContext(sslContext)
 )
 .build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

try {
    ElasticsearchClient client = new ElasticsearchClient(transport);
    var info = client.info();
    System.out.println(info.clusterName());
} finally {
    transport.close();
}
```

Không tạo rồi đóng client trong từng request web. Với server application, khởi tạo một client dùng chung cho toàn process hoặc application context, sau đó đóng khi application shutdown. Không đóng transport trong khi request hoặc async operation còn đang sử dụng nó.

### Dùng trong Spring Boot

Trong Spring, có thể đăng ký transport như một singleton bean và để Spring gọi `close()` khi context dừng:

```java
@Configuration
public class ElasticsearchClientConfiguration {

    @Bean(destroyMethod = "close")
    ElasticsearchTransport elasticsearchTransport() throws Exception {
        RestClient restClient = RestClient.builder(
            new HttpHost("es-prod.internal", 9200, "https")
        ).setDefaultHeaders(loadApiKeyHeader())
         .setHttpClientConfigCallback(httpClientBuilder ->
             httpClientBuilder.setSSLContext(loadSslContext())
         )
         .build();

        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(ElasticsearchTransport transport) {
        return new ElasticsearchClient(transport);
    }
}
```

`loadApiKeyHeader()` và `loadSslContext()` đại diện cho thành phần cấu hình đọc secret/CA từ nguồn được bảo vệ. Không viết giá trị thật vào class. Chỉ một bean sở hữu vòng đời transport; không đăng ký thêm một bean khác cùng đóng low-level client nếu việc đó dẫn đến đóng tài nguyên hai lần.

### Async client

Nếu dùng `ElasticsearchAsyncClient`, client async chia sẻ cùng transport và connection pool:

```java
ElasticsearchAsyncClient asyncClient = new ElasticsearchAsyncClient(transport);

var future = asyncClient.search(s -> s
        .index("orders")
        .query(q -> q.matchAll(m -> m)),
    OrderDocument.class
);

future.whenComplete((response, error) -> {
    if (error != null) {
        logger.error("Async Elasticsearch search failed", error);
    } else {
        logger.info("Found {} orders", response.hits().total().value());
    }
});
```

Không đóng transport trước khi các future cần nó hoàn tất. Cần quản lý timeout, cancellation và backpressure của async workload giống như các tài nguyên bất đồng bộ khác trong ứng dụng.

## 12. Chẩn đoán lỗi kết nối thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `Connection refused` | Sai port, service chưa listen hoặc firewall reject | Kiểm tra host/port và HTTP listener |
| `Connect timed out` | Route/firewall/security group hoặc endpoint không phản hồi | Kiểm tra DNS, TCP từ môi trường chạy ứng dụng |
| `PKIX path building failed` | JVM không tin cậy CA chain | Nạp CA đúng vào SSLContext/trust store |
| Hostname verification failed | SAN certificate không khớp hostname | Dùng DNS name hợp lệ hoặc cấp lại certificate có SAN phù hợp |
| TLS handshake failure | Protocol, cipher, CA hoặc mTLS không tương thích | Kiểm tra server/client TLS config và certificate chain |
| HTTP `401` | Thiếu hoặc sai API key/credential | Kiểm tra header `Authorization`, key còn hiệu lực và secret injection |
| HTTP `403` | Identity không có privilege cần thiết | Kiểm tra role descriptor và quyền trên index/API |
| HTTP `429` | Server quá tải hoặc request concurrency quá cao | Giảm concurrency, backoff và theo dõi thread pool |
| HTTP `502/503/504` | Proxy/upstream hoặc node không sẵn sàng | Kiểm tra load balancer, upstream health và timeout |
| Connection pool chờ lâu | Pool thiếu connection hoặc request giữ connection quá lâu | Kiểm tra timeout, concurrency và pool metrics |

Một chuỗi kiểm tra độc lập có thể thực hiện từ host/container của ứng dụng:

```bash
# Kiểm tra TCP
nc -vz es-prod.internal 9200

# Kiểm tra HTTPS với CA
curl --cacert /etc/app/certs/http_ca.crt \
  --connect-timeout 5 https://es-prod.internal:9200/

# Kiểm tra API key và identity (lấy key từ secret manager)
curl --cacert /etc/app/certs/http_ca.crt \
  -H "Authorization: ApiKey $ES_API_KEY" \
  https://es-prod.internal:9200/_security/_authenticate
```

Response `401` ở phép thử đầu tiên có thể là bình thường nếu chưa gửi credential; nó chứng minh endpoint HTTPS đã trả lời. Phép thử cuối cần trả về identity hợp lệ để xác nhận API key.

## 13. Checklist triển khai production

- [ ] Chọn Java API Client cùng major version và kiểm tra tương thích với Elasticsearch server.
- [ ] Khai báo đúng Java API Client, low-level REST client và JSON mapper dependency.
- [ ] Dùng HTTPS endpoint và đúng HTTP port; không nhầm với transport port `9300`.
- [ ] Nạp CA certificate từ nguồn tin cậy và giữ hostname verification mặc định.
- [ ] Không dùng trust-all, `NoopHostnameVerifier` hoặc `--insecure` trong production.
- [ ] Tạo API key riêng cho service với quyền index/cluster tối thiểu.
- [ ] Lưu API key trong secret manager; không hard-code hoặc log Authorization header.
- [ ] Cấu hình endpoint list hoặc load balancer phù hợp với topology.
- [ ] Đặt connect, connection-request và socket timeout theo workload.
- [ ] Cấu hình connection pool dựa trên concurrency và số liệu đo.
- [ ] Tái sử dụng singleton client/transport trong application lifetime.
- [ ] Đóng transport khi ứng dụng shutdown và chờ async operation hoàn tất.
- [ ] Có quy trình rotation API key, CA/certificate và kiểm tra lại sau rotation.
- [ ] Phân loại lỗi 401, 403, 429, timeout và 5xx để retry đúng cách.

Java API Client hoạt động ổn định khi transport, HTTPS, CA, credential và connection pool được cấu hình như một phần của vòng đời ứng dụng. Hãy xác minh certificate và hostname, dùng API key quyền tối thiểu, tái sử dụng một client dùng chung và đóng transport khi process dừng. Cách tổ chức này giúp ứng dụng bảo vệ credential, tránh rò rỉ tài nguyên và xử lý lỗi kết nối có kiểm soát.
