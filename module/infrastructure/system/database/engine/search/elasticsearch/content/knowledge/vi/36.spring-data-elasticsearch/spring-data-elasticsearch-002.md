# Cấu hình Spring Boot, chứng chỉ, xác thực và môi trường chạy

Spring Data Elasticsearch giúp ứng dụng Spring làm việc với Elasticsearch thông qua repository, entity mapping và ElasticsearchOperations. Trong môi trường thực tế, ứng dụng còn phải cấu hình địa chỉ cluster, timeout, TLS certificate, thông tin xác thực và các giá trị khác nhau giữa local, test, staging và production.

Một cấu hình kết nối tốt cần bảo đảm ứng dụng kết nối đúng cluster, xác minh danh tính máy chủ, gửi credential an toàn và có quyền vừa đủ cho các thao tác cần thiết. Cấu hình runtime cũng phải hỗ trợ nhiều node, quan sát lỗi kết nối và đóng tài nguyên đúng vòng đời của ứng dụng.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Spring Data Elasticsearch**, bài này tập trung vào cấu hình Spring Boot, chứng chỉ TLS, xác thực và quản lý môi trường chạy.

## 1. Thành phần kết nối trong Spring Boot

Khi thêm Spring Data Elasticsearch vào ứng dụng Spring Boot, các thành phần thường tham gia gồm:

- **Spring Data Elasticsearch:** cung cấp entity mapping, repository và ElasticsearchOperations.
- **Elasticsearch Java API Client:** gửi request đến Elasticsearch và ánh xạ request/response.
- **Spring Boot auto-configuration:** tạo các bean kết nối dựa trên dependency và cấu hình trong application properties.
- **Elasticsearch cluster:** tiếp nhận request qua HTTP(S), xác thực và áp dụng quyền truy cập.

Dependency chính:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
</dependency>
~~~

Khi dự án dùng Spring Boot parent hoặc BOM, để dependency management chọn phiên bản Spring Data Elasticsearch và Elasticsearch Java API Client tương thích. Tránh tự nâng riêng một thư viện client hoặc Spring Data lên phiên bản khác với bộ phiên bản mà Spring Boot quản lý nếu chưa kiểm tra ma trận tương thích.

Spring Boot có thể tự cấu hình các bean cần thiết khi tìm thấy dependency phù hợp. Vì vậy, ứng dụng thông thường chỉ cần khai báo properties và inject repository hoặc ElasticsearchOperations. Chỉ tạo cấu hình client thủ công khi cần một hành vi kết nối đặc biệt mà auto-configuration không đáp ứng.

## 2. Cấu hình địa chỉ cluster và timeout

Spring Boot sử dụng nhóm properties **spring.elasticsearch** để cấu hình kết nối.

Ví dụ application.yml cho môi trường local:

~~~yaml
spring:
  elasticsearch:
    uris: http://localhost:9200
    connection-timeout: 2s
    socket-timeout: 30s
~~~

Với cluster production dùng HTTPS và nhiều node:

~~~yaml
spring:
  elasticsearch:
    uris: https://es-node-1.example.net:9200,https://es-node-2.example.net:9200,https://es-node-3.example.net:9200
    connection-timeout: 3s
    socket-timeout: 45s
~~~

Các thuộc tính quan trọng:

| Property | Ý nghĩa | Cách lựa chọn |
|---|---|---|
| spring.elasticsearch.uris | Danh sách endpoint của cluster | Dùng hostname và HTTPS khi chạy production |
| spring.elasticsearch.connection-timeout | Thời gian tối đa để thiết lập kết nối | Chọn theo độ trễ mạng và yêu cầu khởi tạo |
| spring.elasticsearch.socket-timeout | Thời gian chờ dữ liệu trên socket | Chọn theo workload và thời gian truy vấn hợp lệ |
| spring.elasticsearch.username | Username cho Basic Authentication | Chỉ cấu hình khi cluster dùng Basic Auth |
| spring.elasticsearch.password | Password tương ứng | Lấy từ secret runtime |
| spring.elasticsearch.path-prefix | Prefix của endpoint khi đi qua proxy có path prefix | Chỉ đặt khi hạ tầng thực sự yêu cầu |

Danh sách URI cho phép client kết nối tới nhiều node. Điều này giúp ứng dụng có thêm lựa chọn khi một endpoint không khả dụng. Tuy nhiên, các URI phải thuộc cùng cluster và có certificate hợp lệ cho hostname mà client sử dụng.

Connection timeout và socket timeout có ý nghĩa khác nhau. Connection timeout giới hạn thời gian thiết lập kết nối; socket timeout giới hạn thời gian chờ dữ liệu trong quá trình trao đổi. Socket timeout quá thấp có thể làm request hợp lệ bị ngắt; quá cao có thể khiến thread chờ lâu khi cluster gặp sự cố. Hãy đo theo workload thực tế và kết hợp timeout ở tầng ứng dụng.

Không tăng timeout để che giấu cluster quá tải. Khi xuất hiện timeout, cần kiểm tra cả latency, thread pool, số shard, network và dung lượng cluster.

## 3. Quản lý cấu hình theo môi trường

Không nên dùng cùng một endpoint và credential cho local, test và production. Spring Profiles cho phép tách cấu hình theo môi trường.

Ví dụ cấu hình chung trong application.yml:

~~~yaml
spring:
  application:
    name: catalog-service
  profiles:
    active: ${SPRING_PROFILES_ACTIVE:local}
~~~

Cấu hình local trong application-local.yml:

~~~yaml
spring:
  elasticsearch:
    uris: http://localhost:9200
    connection-timeout: 2s
    socket-timeout: 30s
~~~

Cấu hình production trong application-prod.yml:

~~~yaml
spring:
  elasticsearch:
    uris: ${ELASTICSEARCH_URIS}
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
    connection-timeout: 3s
    socket-timeout: 45s
~~~

Kích hoạt profile bằng biến môi trường:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

Giá trị endpoint và credential được cung cấp khi chạy ứng dụng. Không commit password, API key, private key hoặc truststore password vào Git. Không ghi credential vào log khi in toàn bộ Environment hoặc configuration object.

Với Docker hoặc Kubernetes, cung cấp secret qua cơ chế secret mount hoặc biến môi trường được quản lý. Giới hạn quyền đọc secret cho đúng workload và luân chuyển credential theo chính sách vận hành.

Có thể dùng placeholder mặc định cho giá trị không nhạy cảm như timeout hoặc local endpoint. Không đặt một password mặc định trong file cấu hình, kể cả khi chỉ định dùng cho môi trường local.

## 4. TLS và chứng chỉ máy chủ

Khi cluster bật HTTPS, client cần xác minh chứng chỉ TLS mà Elasticsearch trình bày. Thông thường, quản trị viên cung cấp CA certificate đã ký chứng chỉ HTTP của cluster. Ứng dụng cần tin cậy CA đó để xác minh chuỗi chứng chỉ.

Luồng TLS cơ bản:

~~~mermaid
sequenceDiagram
    participant App as Spring Boot
    participant ES as Elasticsearch
    App->>ES: TLS ClientHello
    ES-->>App: Server certificate + certificate chain
    App->>App: Verify CA, validity and hostname
    App->>ES: HTTPS request + authentication
    ES-->>App: HTTPS response
~~~

Cần kiểm tra ba yếu tố:

- **Trust chain:** certificate được ký bởi CA mà ứng dụng tin cậy.
- **Hostname verification:** hostname trong URI khớp với Subject Alternative Name (SAN) của certificate.
- **Validity:** certificate còn hiệu lực và chưa bị thu hồi theo chính sách của tổ chức.

Không tắt hostname verification hoặc dùng trust-all SSLContext để xử lý lỗi certificate. Những cách đó làm mất khả năng xác minh danh tính server và tạo nguy cơ kết nối nhầm endpoint.

### Tạo truststore từ CA certificate

Nếu tổ chức cung cấp CA certificate dạng PEM, có thể import CA vào truststore PKCS#12:

~~~bash
keytool -importcert \
  -alias elasticsearch-http-ca \
  -file http_ca.crt \
  -keystore es-truststore.p12 \
  -storetype PKCS12
~~~

Lệnh yêu cầu xác nhận tin cậy và có thể yêu cầu mật khẩu truststore. Chỉ import CA từ nguồn đáng tin cậy đã được xác minh qua kênh quản trị.

Có hai cách phổ biến để ứng dụng dùng CA:

1. Dùng truststore riêng và tạo SSLContext dành cho kết nối Elasticsearch.
2. Cấu hình JVM truststore bằng system properties nếu chính sách triển khai muốn dùng chung truststore cho toàn JVM.

Truststore riêng giúp giới hạn phạm vi tin cậy của kết nối Elasticsearch. JVM-wide truststore ảnh hưởng tới các kết nối TLS khác trong cùng process, vì vậy cần cân nhắc khi ứng dụng gọi nhiều dịch vụ.

## 5. Dùng Spring Boot SSL Bundles

Spring Boot hỗ trợ SSL Bundles để đóng gói cấu hình truststore, keystore và SSLContext theo tên. Tính năng này có trong các phiên bản Spring Boot hỗ trợ SSL Bundles; kiểm tra tài liệu của phiên bản dự án trước khi áp dụng.

Ví dụ khai báo truststore:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        elasticsearch:
          truststore:
            location: file:/run/secrets/es-truststore.p12
            password: ${ELASTICSEARCH_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

Bundle tên elasticsearch chứa CA dùng để xác minh certificate server. Ứng dụng có thể lấy SSLContext từ SslBundles và gắn vào HTTP client của Elasticsearch thông qua RestClientBuilderCustomizer.

Ví dụ:

~~~java
import javax.net.ssl.SSLContext;

import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchTlsConfiguration {

    @Bean
    RestClientBuilderCustomizer elasticsearchTlsCustomizer(
            SslBundles sslBundles) {

        SSLContext sslContext = sslBundles
            .getBundle("elasticsearch")
            .createSslContext();

        return builder -> builder.setHttpClientConfigCallback(
            httpClientBuilder ->
                httpClientBuilder.setSSLContext(sslContext)
        );
    }
}
~~~

RestClientBuilderCustomizer cho phép tùy chỉnh low-level REST client do Spring Boot auto-configure. Cấu hình này giữ phần tạo Elasticsearch client và repository trong cơ chế auto-configuration của Spring Boot, đồng thời bổ sung SSLContext cho kết nối HTTPS.

Nếu phiên bản Spring Boot hoặc Spring Data đang dùng có cơ chế cấu hình SSL khác, hãy dùng API tương ứng của phiên bản đó. Tránh tạo thêm một client độc lập trong khi ứng dụng vẫn dùng client auto-configured, vì điều đó dễ dẫn đến hai bộ timeout, credential và connection pool khác nhau.

## 6. Mutual TLS với client certificate

Một số môi trường yêu cầu mutual TLS (mTLS): server xác minh certificate của client ngoài việc client xác minh certificate của server.

Khi đó, SSL Bundle cần cả truststore và keystore:

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        elasticsearch:
          truststore:
            location: file:/run/secrets/es-truststore.p12
            password: ${ELASTICSEARCH_TRUSTSTORE_PASSWORD}
            type: PKCS12
          keystore:
            location: file:/run/secrets/es-client.p12
            password: ${ELASTICSEARCH_KEYSTORE_PASSWORD}
            key-password: ${ELASTICSEARCH_PRIVATE_KEY_PASSWORD}
            type: PKCS12
~~~

- **Truststore** chứa CA hoặc certificate dùng để xác minh Elasticsearch HTTP endpoint.
- **Keystore** chứa client certificate và private key mà ứng dụng dùng khi handshake TLS.
- **Private key password** có thể được khai báo riêng bằng key-password nếu khác keystore password; cả hai đều cần được bảo vệ như secret.

SSLContext được tạo từ bundle có thể sử dụng cả trust material và key material. Cấu hình phía Elasticsearch cũng phải yêu cầu hoặc chấp nhận client certificate phù hợp. Certificate client cần được ánh xạ vào danh tính và role theo security configuration của cluster.

mTLS xác thực danh tính ở lớp TLS. Nó không tự động cấp quyền đọc hoặc ghi index. Sau handshake, Elasticsearch vẫn phải áp dụng authorization theo user, API key hoặc cơ chế security identity đã cấu hình.

Không chia sẻ một client certificate có quyền rộng cho nhiều ứng dụng nếu có thể cấp danh tính riêng. Khi certificate hết hạn hoặc bị lộ, cần có quy trình thay thế, thu hồi và triển khai lại.

## 7. Xác thực Basic Authentication

Elasticsearch hỗ trợ Basic Authentication qua username và password khi security được bật. Spring Boot có thể cấu hình trực tiếp:

~~~yaml
spring:
  elasticsearch:
    uris: ${ELASTICSEARCH_URIS}
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
~~~

Dùng tài khoản service riêng cho ứng dụng. Không dùng elastic hoặc tài khoản superuser trong runtime của ứng dụng nghiệp vụ.

Role cần cấp quyền theo index và tác vụ. Ví dụ role cho ứng dụng catalog đọc và ghi trên nhóm index products:

~~~json
PUT /_security/role/catalog-app
{
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read",
        "write",
        "create_index",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Các privilege cần điều chỉnh theo hành vi thực tế của ứng dụng. Nếu ứng dụng chỉ tìm kiếm, cấp quyền read và quyền metadata cần thiết. Nếu ứng dụng tự tạo index hoặc cập nhật mapping, cần bổ sung privilege tương ứng; không cấp manage hoặc quyền cluster rộng chỉ để tránh lỗi thiếu quyền.

Tách tài khoản migration/schema management khỏi tài khoản runtime khi có thể. Ứng dụng phục vụ traffic hàng ngày thường không cần quyền xóa index, quản lý user hoặc thay đổi cluster settings.

## 8. Xác thực bằng API key

API key phù hợp khi muốn cấp credential riêng cho một ứng dụng hoặc workload và có thể thu hồi độc lập với user/password.

Khi dùng API key, client gửi header:

~~~http
Authorization: ApiKey BASE64_ENCODED_ID_AND_KEY
~~~

Giá trị sau ApiKey là Base64 của chuỗi id:api_key do Elasticsearch cấp. Không tự tạo ID hoặc key; lấy chúng từ API tạo API key và lưu dưới dạng secret.

Với Spring Boot, có thể thêm header mặc định bằng RestClientBuilderCustomizer. Ví dụ sau minh họa cách tạo header từ hai giá trị được inject lúc runtime:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchApiKeyConfiguration {

    @Bean
    RestClientBuilderCustomizer apiKeyCustomizer(
            @Value("${app.elasticsearch.api-key-id}") String id,
            @Value("${app.elasticsearch.api-key}") String apiKey) {

        String raw = id + ":" + apiKey;
        String encoded = Base64.getEncoder().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8)
        );

        Header authorization = new BasicHeader(
            "Authorization",
            "ApiKey " + encoded
        );

        return builder -> builder.setDefaultHeaders(
            new Header[] { authorization }
        );
    }
}
~~~

Khai báo key qua biến môi trường hoặc secret store:

~~~yaml
app:
  elasticsearch:
    api-key-id: ${ELASTICSEARCH_API_KEY_ID}
    api-key: ${ELASTICSEARCH_API_KEY}
~~~

Khi dùng API key, không đồng thời cấu hình username/password nếu không có chủ đích. Tránh tạo nhiều RestClientBuilderCustomizer cùng gọi setDefaultHeaders vì customizer sau có thể thay thế danh sách header trước đó. Nếu cần kết hợp API key và SSLContext, hợp nhất các thay đổi trong một customizer hoặc bảo đảm callback không ghi đè lẫn nhau.

API key vẫn phải được cấp quyền tối thiểu. Đặt expiration phù hợp, luân chuyển key định kỳ và thu hồi key cũ sau khi rollout credential mới thành công.

## 9. Kết hợp API key và SSL Bundle

Một cấu hình production có thể cần cả CA truststore và API key. Khi đó có thể kết hợp hai thay đổi trên cùng RestClientBuilder:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

import javax.net.ssl.SSLContext;

import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.elasticsearch.RestClientBuilderCustomizer;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ElasticsearchConnectionSecurityConfiguration {

    @Bean
    RestClientBuilderCustomizer elasticsearchSecurityCustomizer(
            SslBundles sslBundles,
            @Value("${app.elasticsearch.api-key-id}") String id,
            @Value("${app.elasticsearch.api-key}") String apiKey) {

        SSLContext sslContext = sslBundles
            .getBundle("elasticsearch")
            .createSslContext();

        String raw = id + ":" + apiKey;
        String encoded = Base64.getEncoder().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8)
        );

        Header authorization = new BasicHeader(
            "Authorization",
            "ApiKey " + encoded
        );

        return builder -> {
            builder.setDefaultHeaders(new Header[] { authorization });
            builder.setHttpClientConfigCallback(httpClientBuilder ->
                httpClientBuilder.setSSLContext(sslContext)
            );
        };
    }
}
~~~

Đây là ví dụ khi phiên bản Spring Boot cung cấp SslBundles và RestClientBuilderCustomizer tương ứng. Nếu có thêm proxy, connection pool hoặc custom hostname verification, hãy tích hợp vào cùng cấu hình HTTP client và giữ xác minh certificate mặc định.

Không ghi raw, encoded, header Authorization hoặc API key ra log. Base64 chỉ là encoding, không phải mã hóa bí mật.

## 10. Cấu hình mapping và repository ở tầng Spring Data

Kết nối thành công mới chỉ giải quyết tầng transport. Ứng dụng Spring Data vẫn cần entity và repository tương ứng.

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Double)
    private Double price;

    public Product() {
    }

    // Constructors, getters and setters
}
~~~

Repository:

~~~java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

Spring Data sử dụng client được cấu hình để thực hiện các thao tác repository. Nếu ứng dụng cần truy vấn linh hoạt hơn, có thể inject ElasticsearchOperations hoặc ElasticsearchClient theo nhu cầu.

Entity annotation mô tả mapping ở tầng Spring Data, nhưng vẫn phải bảo đảm schema thực tế trong cluster tương thích. Khi ứng dụng dùng index template hoặc schema migration riêng, hãy kiểm soát rõ việc tạo index tự động và tránh để nhiều thành phần cùng thay đổi mapping ngoài kế hoạch.

## 11. Quản lý secret và vòng đời credential

Credential nên được quản lý như dữ liệu nhạy cảm:

- Dùng secret manager, Kubernetes Secret hoặc Docker Secret thay cho giá trị viết trực tiếp trong repository.
- Giới hạn quyền đọc secret cho process và người vận hành cần thiết.
- Không truyền secret qua command-line argument dễ xuất hiện trong process listing hoặc shell history.
- Không ghi Authorization header, password, private key hoặc truststore password vào log.
- Tách credential giữa local, test, staging và production.
- Luân chuyển API key/password/certificate theo lịch hoặc khi có sự cố.
- Thu hồi credential cũ sau khi tất cả instance đã dùng credential mới.
- Có quy trình rollback credential nếu rollout mới không thành công.

Khi rotate API key, có thể tạo key mới với cùng quyền, cập nhật secret, rollout ứng dụng, xác minh kết nối rồi thu hồi key cũ. Tránh thu hồi key đang dùng trước khi các instance mới đã sẵn sàng.

Với certificate, theo dõi ngày hết hạn và chuẩn bị thay thế CA hoặc client certificate trước thời điểm hết hạn. Nếu CA thay đổi, có thể cần giai đoạn trust cả CA cũ và mới để rollout không làm gián đoạn kết nối.

## 12. Timeout, connection pool và khả năng phục hồi

Kết nối Elasticsearch là tài nguyên dài hạn của ứng dụng. Không tạo RestClient hoặc ElasticsearchClient mới cho mỗi HTTP request đến ứng dụng.

Spring Boot auto-configuration quản lý vòng đời bean client. Khi tự cấu hình client, cần bảo đảm tài nguyên transport và low-level REST client được đóng khi application context shutdown.

Một số nguyên tắc vận hành:

- Khai báo nhiều URI của cùng cluster khi topology cho phép.
- Dùng connect timeout để giới hạn thời gian thiết lập kết nối.
- Dùng socket timeout theo SLA của request.
- Theo dõi pool saturation, connection failure và request latency.
- Tránh retry vô hạn với lỗi xác thực hoặc lỗi dữ liệu.
- Retry có giới hạn cho lỗi tạm thời, dùng backoff và jitter nếu phù hợp.
- Với bulk/index, thiết kế retry theo từng item và bảo đảm idempotency.
- Không xem timeout là lý do tự động gửi lại mọi thao tác ghi; request đầu có thể đã được server xử lý trước khi client mất response.

Nếu một thao tác index dùng ID ổn định, gửi lại cùng document có thể idempotent theo logic ứng dụng. Với thao tác update tăng counter hoặc script không idempotent, retry mù có thể làm dữ liệu thay đổi hai lần. Cần xác định semantics từng thao tác.

## 13. Health check, readiness và quan sát runtime

Khi dùng Spring Boot Actuator, health indicator có thể giúp phát hiện Elasticsearch không khả dụng. Cần phân biệt:

- **Liveness:** process còn hoạt động và có thể tiếp tục chạy.
- **Readiness:** instance đã sẵn sàng nhận traffic.
- **Dependency health:** Elasticsearch có thể tiếp nhận request tại thời điểm kiểm tra hay không.

Không nên đưa Elasticsearch vào liveness check một cách máy móc. Nếu cluster tạm thời mất kết nối, Kubernetes có thể restart hàng loạt ứng dụng trong khi vấn đề nằm ở dependency bên ngoài. Readiness có thể phản ánh dependency nếu ứng dụng thực sự không thể phục vụ request khi Elasticsearch mất kết nối.

Ví dụ cấu hình health details:

~~~yaml
management:
  endpoint:
    health:
      show-details: when_authorized
      probes:
        enabled: true
~~~

Nếu dùng health group readiness có chứa Elasticsearch indicator, hãy kiểm tra ID indicator trong phiên bản Spring Boot đang chạy và đánh giá tác động khi cluster mất kết nối. Không công khai chi tiết health hoặc thông tin endpoint/credential cho người dùng không có quyền.

Các metric nên theo dõi:

- Tỷ lệ request Elasticsearch thành công và thất bại.
- Latency p50, p95 và p99 của thao tác search/index/bulk.
- Số timeout, connection reset, TLS handshake failure.
- HTTP status 401, 403, 429 và 5xx.
- Pool usage và số kết nối đang chờ.
- Bulk item failure rate và số document bị từ chối.
- Cluster health, node availability và indexing/search thread pool ở phía Elasticsearch.

Dùng correlation ID để nối log ứng dụng với request Elasticsearch. Không ghi toàn bộ document hoặc thông tin nhạy cảm vào log khi điều tra lỗi.

## 14. Troubleshooting theo dấu hiệu

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| PKIX path building failed | JVM không tin cậy CA ký certificate | Import đúng CA vào truststore hoặc SSL Bundle |
| SSLHandshakeException | Certificate chain, protocol, client certificate hoặc hostname có vấn đề | Kiểm tra certificate, SAN, CA và cấu hình mTLS |
| No subject alternative names matching | Hostname URI không khớp SAN certificate | Dùng hostname đúng với certificate hoặc cấp lại certificate |
| HTTP 401 | Credential thiếu, sai hoặc hết hạn | Kiểm tra Basic Auth/API key và secret runtime |
| HTTP 403 | Đã xác thực nhưng thiếu privilege | Kiểm tra role, index pattern và action cần thiết |
| Connection refused | Host/port sai hoặc service không lắng nghe | Kiểm tra URI, service, port và firewall |
| Connect timeout | Network route, DNS hoặc node không phản hồi | Kiểm tra DNS, firewall, routing và trạng thái node |
| Socket timeout | Request lâu, cluster quá tải hoặc network gián đoạn | Đo latency, kiểm tra thread pool và workload |
| HTTP 429 | Cluster từ chối do áp lực tài nguyên | Giảm concurrency, batch size và retry có backoff |
| Mapping/parsing error | Document không khớp mapping | Kiểm tra entity, JSON, mapping và pipeline |
| Không tạo được index | Thiếu quyền hoặc schema/index template không phù hợp | Kiểm tra privilege, template và create-index behavior |

Khi điều tra TLS, xác minh thời gian hệ thống, ngày hiệu lực và ngày hết hạn certificate. Đồng hồ hệ thống sai có thể làm certificate hợp lệ bị xem là chưa có hiệu lực hoặc đã hết hạn.

Khi điều tra 401/403, phân biệt authentication và authorization. 401 thường cho biết danh tính chưa được chấp nhận; 403 thường cho biết danh tính đã được xác thực nhưng không có quyền thực hiện thao tác. Không khắc phục 403 bằng cách cấp quyền superuser.

## 15. Kiểm thử cấu hình theo môi trường

Nên có ít nhất ba lớp kiểm tra:

**Kiểm tra cấu hình:** xác nhận profile, URI, timeout và tên SSL Bundle được nạp đúng. Không in giá trị secret.

**Kiểm tra kết nối:** trong môi trường test hoặc staging, khởi tạo Spring context và thực hiện một thao tác nhẹ như kiểm tra cluster hoặc đọc metadata index được phép.

**Kiểm thử tích hợp:** chạy repository/ElasticsearchOperations với cluster kiểm thử có security và TLS tương tự production. Dùng CA test riêng và credential giới hạn quyền; không dùng secret production trong CI.

Một checklist triển khai có thể gồm:

1. Xác nhận phiên bản Spring Boot, Spring Data Elasticsearch và Elasticsearch Java API Client tương thích.
2. Xác nhận profile runtime đang hoạt động.
3. Xác nhận tất cả URI thuộc đúng cluster và hostname khớp certificate.
4. Xác nhận truststore/SSL Bundle đọc được từ runtime container.
5. Xác nhận credential hoặc API key còn hiệu lực.
6. Xác nhận role có đúng quyền trên index cần thiết.
7. Kiểm tra timeout và connection pool dưới tải đại diện.
8. Kiểm tra health/readiness và cảnh báo.
9. Kiểm tra graceful shutdown và rotation credential/certificate.
10. Xác nhận log không chứa secret hoặc payload nhạy cảm.

## 16. Những lỗi cấu hình thường gặp

- **Dùng HTTP cho production khi cluster yêu cầu HTTPS:** client không thể thiết lập TLS và có thể gửi thông tin xác thực qua kết nối không được bảo vệ.
- **Tin cậy mọi certificate:** làm mất xác minh danh tính server.
- **Dùng IP trong URI nhưng certificate chỉ có DNS SAN:** hostname verification thất bại.
- **Đặt password trong application.yml và commit lên Git:** làm lộ credential lâu dài.
- **Dùng tài khoản superuser cho ứng dụng:** tăng phạm vi ảnh hưởng nếu credential bị lộ.
- **Tạo client mới mỗi request:** gây lãng phí connection pool và tài nguyên.
- **Đặt timeout quá thấp:** request hợp lệ bị ngắt khi cluster bận.
- **Retry mọi lỗi:** có thể lặp thao tác ghi và tăng tải khi cluster đã quá tải.
- **Cấu hình customizer ghi đè callback của nhau:** SSL, authentication hoặc pool setting bị mất tùy thứ tự áp dụng.
- **Tạo client thủ công song song với auto-configuration:** repository và service có thể dùng các kết nối khác nhau.
- **Đưa Elasticsearch vào liveness không có chủ đích:** dependency outage có thể kéo theo restart storm của ứng dụng.

## 17. Checklist cấu hình production

- [ ] Dependency Spring Data Elasticsearch được quản lý bởi phiên bản Spring Boot tương thích.
- [ ] URI sử dụng HTTPS và trỏ tới đúng cluster.
- [ ] Có nhiều endpoint phù hợp với topology.
- [ ] Connect timeout và socket timeout phù hợp workload.
- [ ] CA certificate được xác minh và cấu hình qua truststore/SSL Bundle.
- [ ] Hostname verification được giữ nguyên.
- [ ] mTLS được cấu hình khi môi trường yêu cầu client certificate.
- [ ] Basic Auth hoặc API key được chọn theo chính sách bảo mật.
- [ ] Credential được cấp quyền tối thiểu theo index.
- [ ] Secret được inject từ secret manager hoặc runtime secret.
- [ ] Không ghi secret hoặc Authorization header vào log.
- [ ] Không tạo client mới theo từng request.
- [ ] Health, readiness, metrics và cảnh báo được cấu hình.
- [ ] Retry có giới hạn và phù hợp với semantics thao tác.
- [ ] Có quy trình rotate credential và certificate.
- [ ] Có integration test với TLS và security tương tự production.

Spring Data Elasticsearch hoạt động ổn định khi cấu hình kết nối, TLS, xác thực và runtime được quản lý như một phần của vận hành ứng dụng. Hãy dùng auto-configuration của Spring Boot khi phù hợp, chỉ bổ sung customizer cho yêu cầu đặc biệt, xác minh certificate đầy đủ và cấp credential tối thiểu. Tách cấu hình theo profile, theo dõi health/latency và kiểm thử rotation sẽ giúp ứng dụng kết nối an toàn qua các môi trường.

