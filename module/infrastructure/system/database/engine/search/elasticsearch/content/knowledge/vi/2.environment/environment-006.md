# Kết nối HTTPS, chứng chỉ CA và thông tin xác thực trong Elasticsearch

Elasticsearch lưu trữ và tìm kiếm các document có thể chứa dữ liệu nghiệp vụ, thông tin khách hàng hoặc dữ liệu vận hành. Khi ứng dụng truy cập cluster, kết nối thành công mới là điều kiện ban đầu: ứng dụng còn phải xác minh đúng máy chủ và chứng minh mình có quyền truy cập. Bài này giải thích cách kết hợp **HTTPS/TLS**, **chứng chỉ CA**, **Basic authentication**, **API key** và **phân quyền** để kết nối an toàn, phát hiện lỗi và vận hành bền vững.

Đây là bài thuộc chương **Môi trường** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Trong phạm vi bài này, ta xây dựng lớp kết nối tin cậy trước khi sử dụng các chức năng đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt mã hóa đường truyền, xác minh danh tính máy chủ, xác thực client và phân quyền.
2. Giải thích vai trò của CA certificate, server certificate, hostname/SAN và truststore.
3. Kết nối HTTPS bằng `curl`/`curl.exe` mà không tắt kiểm tra chứng chỉ.
4. Chọn Basic authentication hoặc API key, sử dụng quyền tối thiểu và quản lý bí mật.
5. Cấu hình kết nối HTTPS cho Java hoặc Spring Boot/Spring Data Elasticsearch.
6. Nhận diện lỗi TLS, `401 Unauthorized` và `403 Forbidden`.

## 2. Bốn lớp kiểm tra một kết nối Elasticsearch

Giả sử ứng dụng gọi `https://es.example.internal:9200`. Để request được thực thi, các lớp sau cần phù hợp:

| Lớp | Cơ chế | Câu hỏi |
|---|---|---|
| Kênh truyền | HTTPS/TLS | Dữ liệu có được mã hóa và bảo vệ tính toàn vẹn khi truyền? |
| Danh tính máy chủ | Chứng chỉ X.509, CA, hostname/SAN | Đây có phải đúng server cần kết nối? |
| Danh tính client | Username/password, API key hoặc cơ chế tương đương | Elasticsearch nhận diện client là ai? |
| Phân quyền | Role, index/cluster privileges | Danh tính đó được thực hiện thao tác gì? |

```text
Ứng dụng (curl, Java, Spring Boot)
     |
     | 1. TLS handshake: server gửi chứng chỉ
     | 2. Client kiểm tra CA, chuỗi, thời hạn và hostname
     | 3. Client gửi HTTP Authorization qua TLS
     v
Elasticsearch HTTPS API (thường là :9200)
     |
     | 4. Xác thực danh tính
     | 5. Kiểm tra quyền trên API/index
     v
Tìm kiếm / ghi document / aggregation / quản trị
     |
     v
HTTP response qua kênh HTTPS
```

**HTTPS không tự cấp quyền truy cập.** Client có thể kiểm tra chứng chỉ thành công nhưng nhận `401` vì chưa có credential hợp lệ. Client đã xác thực vẫn có thể nhận `403` nếu không được phép gọi API. Ngược lại, request chưa qua TLS handshake thường chưa thể nhận HTTP status do Elasticsearch trả về.

Lưu ý hai kênh TLS khác nhau:

- **HTTP TLS:** bảo vệ REST API phía client, thường ở cổng `9200`.
- **Transport TLS:** bảo vệ liên lạc giữa các node Elasticsearch, thường ở cổng `9300`.

Chứng chỉ/CA và cách cấu hình hai kênh có thể khác nhau; khi cấu hình ứng dụng, cần đúng **HTTP CA** hoặc trust chain của endpoint HTTPS thực tế.

## 3. CA, chứng chỉ máy chủ và truststore

### 3.1. Chứng chỉ CA để làm gì?

Máy chủ trình một chứng chỉ X.509 trong TLS handshake. Chứng chỉ chứa khóa công khai, tên máy chủ được phép sử dụng, tổ chức cấp phát và thời hạn hiệu lực. Chứng chỉ máy chủ thường được ký trực tiếp hoặc gián tiếp bởi một **Certificate Authority (CA)**. Client xác minh chữ ký và chuỗi tin cậy tới CA mà mình chấp nhận.

| Thuật ngữ | Vai trò | Cần bảo vệ như bí mật? |
|---|---|---|
| CA certificate | Chứng chỉ công khai để client xác minh chuỗi tin cậy | Không, nhưng phải kiểm tra nguồn gốc đáng tin |
| Server certificate | Chứng chỉ mà endpoint HTTPS trình cho client | Không, nhưng phải hợp lệ và đúng server |
| Server private key | Khóa riêng tương ứng chứng chỉ máy chủ | **Có, tuyệt đối không phát cho client** |
| Truststore | Kho CA/chứng chỉ tin cậy mà client sử dụng | Bảo vệ tính toàn vẹn; thường không chứa khóa riêng |
| Keystore | Nơi giữ chứng chỉ và có thể cả private key của một chủ thể | Có nếu chứa private key hoặc mật khẩu |

Với CA công khai đã được hệ điều hành/JVM tin cậy, client có thể không cần CA file riêng. Nếu Elasticsearch dùng CA nội bộ, self-signed CA hoặc CA được sinh tự động, client phải được cung cấp CA đáng tin cậy qua kênh phù hợp.

### 3.2. Tại sao CA đúng vẫn có thể lỗi?

Client còn kiểm tra **hostname verification**. Ví dụ, chứng chỉ chỉ có SAN `DNS:es-node.internal` nhưng ứng dụng gọi `https://127.0.0.1:9200` thì TLS có thể bị từ chối, dù chứng chỉ được ký bởi CA tin cậy.

Quá trình xác minh thường bao gồm:

1. Chuỗi chữ ký dẫn tới CA được tin.
2. Chứng chỉ còn hạn, thời gian hệ thống hợp lệ.
3. Tên DNS/IP của URL khớp với **Subject Alternative Name (SAN)**.
4. Mục đích sử dụng chứng chỉ, giao thức và bộ mã phù hợp.

**Đổi từ DNS sang IP hoặc ngược lại có thể làm TLS thất bại.** Cách xử lý đúng là truy cập đúng hostname trong SAN hoặc cấp lại chứng chỉ cho tên cần dùng.

### 3.3. Elasticsearch cung cấp HTTP CA ở đâu?

Ở một số kiểu cài đặt Elasticsearch 8.x mới, tính năng tự cấu hình bảo mật tạo HTTPS cho HTTP layer, tài khoản quản trị ban đầu và tệp CA thường mang tên `config/certs/http_ca.crt`. Tuy nhiên, vị trí thực tế phụ thuộc package, container, volume và cấu hình. Cluster đã tồn tại hoặc cấu hình PKI riêng có thể không có tệp này.

Không nên giả định tất cả cluster đều dùng CA mặc định. Cần xác định **endpoint HTTPS thực**, **CA/chain đúng**, **tên trong chứng chỉ** và **credential phù hợp** từ người quản trị hoặc quy trình triển khai.

## 4. Chuẩn bị thông tin kết nối

Trước khi chạy lệnh, xác nhận những thông tin sau:

| Thông tin | Ví dụ minh họa | Lưu ý |
|---|---|---|
| Endpoint | `https://es.example.internal:9200` | Hostname phải khớp SAN; cổng đúng với REST API |
| HTTP CA | `http_ca.crt` | Lấy từ nguồn tin cậy nếu dùng CA riêng |
| Username | `app_reader` | Tài khoản có quyền phù hợp |
| Password/API key | Giá trị lấy từ secret manager | Không lưu trong Git, code, log |
| Phạm vi thao tác | `read` với index `products_demo` | Ưu tiên tối thiểu quyền |
| Nơi chạy client | Local, Docker, Kubernetes, VM | DNS và đường dẫn CA phải hợp lệ trong môi trường chạy |

### 4.1. Xác minh fingerprint của HTTP CA

Lệnh OpenSSL kiểm tra nội dung chứng chỉ:

```bash
openssl x509 -in http_ca.crt -noout -subject -issuer -dates
openssl x509 -in http_ca.crt -noout -fingerprint -sha256
```

Đối chiếu fingerprint với thông tin nhận **qua kênh đáng tin cậy, độc lập với endpoint chưa xác minh**. Việc tự tải CA từ một máy chủ chưa tin cậy rồi tin ngay fingerprint của nó không đủ để chứng minh danh tính máy chủ.

Có thể quan sát chuỗi chứng chỉ đang được trình diện:

```bash
openssl s_client -connect es.example.internal:9200 \
  -servername es.example.internal \
  -showcerts \
  -CAfile http_ca.crt </dev/null
```

Kiểm tra verify status, ngày hết hạn và SAN của chứng chỉ máy chủ. Lệnh dùng shell POSIX và OpenSSL; trên Windows cần điều chỉnh cú pháp hoặc chạy trong môi trường bash.

## 5. Kết nối HTTPS bằng curl

### 5.1. Linux/macOS/bash

Giả sử Elasticsearch test đang ở `localhost:9200` và chứng chỉ hợp lệ cho `localhost`:

```bash
curl --cacert ./http_ca.crt \
  --user elastic \
  'https://localhost:9200/'
```

`--cacert` chỉ rõ CA dùng để xác minh server; `--user elastic` cho phép curl hỏi password tương tác khi cần. Nếu thành công, `GET /` thường trả về JSON mô tả cluster và phiên bản.

Ví dụ tìm kiếm:

```bash
curl --cacert ./http_ca.crt \
  --user elastic \
  --header 'Content-Type: application/json' \
  --request POST \
  'https://localhost:9200/products_demo/_search' \
  --data '{"query":{"match_all":{}},"size":2}'
```

Index `products_demo` chỉ là ví dụ; nó phải tồn tại và tài khoản phải có quyền tương ứng. Tài khoản `elastic` là superuser thường dùng khi dựng môi trường thử nghiệm; ứng dụng thật nên dùng danh tính riêng ít quyền hơn.

### 5.2. Windows PowerShell

Trong Windows PowerShell, gọi `curl.exe` để tránh nhầm với alias `curl` của một số phiên bản PowerShell:

```powershell
curl.exe --cacert ".\http_ca.crt" --user elastic "https://localhost:9200/"
```

Ví dụ lấy tối đa hai kết quả từ một index, không cần gửi body JSON:

```powershell
curl.exe --cacert ".\http_ca.crt" --user elastic "https://localhost:9200/products_demo/_search?size=2"
```

Lưu ý quy tắc trích dẫn chuỗi JSON của PowerShell khác `cmd.exe`; nên kiểm tra cách truyền body nếu viết lệnh phức tạp. Tránh đưa password thật vào tham số `--user elastic:password` vì command line và lịch sử shell có thể bị ghi nhận.

### 5.3. Đọc kết quả đúng cách

- **TLS handshake lỗi:** thường xuất hiện thông báo chứng chỉ, hostname hoặc giao thức; request chưa tới tầng API.
- **HTTP `200`:** endpoint đã xử lý request thành công trong bối cảnh quyền hiện tại.
- **HTTP `401 Unauthorized`:** thiếu credential hoặc credential không hợp lệ.
- **HTTP `403 Forbidden`:** danh tính đã xác thực nhưng không được phép thực hiện thao tác.
- **HTTP `404 Not Found`:** đường dẫn/tài nguyên không tồn tại theo ngữ cảnh request, không đồng nghĩa TLS hỏng.

## 6. Thông tin xác thực: Basic và API key

### 6.1. Basic authentication

HTTP Basic dùng header dạng `Authorization: Basic <base64(username:password)>`. Base64 chỉ là cách biểu diễn dữ liệu; **không bảo vệ bí mật khỏi người có thể đọc HTTP traffic**, vì vậy phải dùng HTTPS.

```http
GET /_security/_authenticate HTTP/1.1
Host: es.example.internal:9200
Authorization: Basic <BASE64_CREDENTIAL>
```

Đây là định dạng minh họa. Thực tế, `curl --user` và các HTTP client thường tự tạo header. Danh tính được xác minh bởi realm do Elasticsearch cấu hình. Tài khoản phù hợp khi cần quản lý người dùng/role; ứng dụng chạy tự động cần cân nhắc phương án quản lý password và vòng đời secret.

Không đặt password thật vào URL, tệp cấu hình commit lên Git, câu lệnh lưu trong pipeline log hoặc ví dụ đào tạo.

### 6.2. API key cho service

API key phù hợp khi ứng dụng cần một danh tính với phạm vi quyền cụ thể, có thể thu hồi và hết hạn. Ví dụ tạo API key đọc index bằng Kibana Dev Tools, với danh tính đã có quyền tạo API key:

```http
POST /_security/api_key
{
  "name": "products-reader-training",
  "expiration": "1d",
  "role_descriptors": {
    "products_reader": {
      "indices": [
        {
          "names": ["products_demo"],
          "privileges": ["read", "view_index_metadata"]
        }
      ]
    }
  }
}
```

Quyền API key còn chịu giới hạn từ quyền của danh tính tạo key. Key trong ví dụ nhằm phục vụ đọc dữ liệu, không cấp quyền ghi document hoặc quản trị cluster.

Response tạo key có thể có `id`, `api_key`, `encoded`; `encoded` là Base64 của `id:api_key` để dùng trong header:

```http
GET /products_demo/_search HTTP/1.1
Host: es.example.internal:9200
Authorization: ApiKey <ENCODED_API_KEY>
```

Tương đương với curl:

```bash
curl --cacert ./http_ca.crt \
  --header 'Authorization: ApiKey <ENCODED_API_KEY>' \
  'https://es.example.internal:9200/products_demo/_search'
```

Trong ví dụ, `<ENCODED_API_KEY>` là placeholder. Ở môi trường thực, lấy key từ secret manager hoặc cơ chế injection của nền tảng. Không chép key thật vào câu lệnh có thể lưu trong lịch sử shell; nên dùng HTTP client cấu hình credential từ secret store. Giá trị key bí mật thường chỉ được trả về khi tạo; nếu mất hoặc nghi bị lộ, hãy tạo key mới và thu hồi key cũ.

Thu hồi key qua API `_invalidate` khi có quyền phù hợp:

```http
POST /_security/api_key/_invalidate
{
  "ids": ["<API_KEY_ID>"]
}
```

Vòng đời vận hành nên có: tạo key với quyền tối thiểu → lưu an toàn → giới hạn thời hạn → rotation → invalidate key cũ. Tránh một API key siêu quyền chung cho nhiều ứng dụng.

### 6.3. Client certificate và mutual TLS

Một số hệ thống yêu cầu client trình chứng chỉ riêng trong TLS handshake (**mTLS**); Elasticsearch có thể tích hợp PKI realm để xác thực client phù hợp cấu hình. Khi đó cần client certificate và private key **của client**.

Đây là cơ chế khác với việc client chỉ nạp **CA của server** để xác minh HTTPS. Nếu cluster chỉ yêu cầu Basic hoặc API key, việc client có CA tin cậy không có nghĩa phải cấu hình mTLS.

## 7. Java: sử dụng CA để thiết lập SSLContext

Java thường dùng truststore của JVM hoặc truststore/SSLContext cấu hình riêng. Có ba cách tiếp cận:

1. Tin các CA công khai trong JVM mặc định khi phù hợp.
2. Tạo truststore riêng chứa CA của Elasticsearch.
3. Nạp CA PEM bằng Java và xây dựng `SSLContext` riêng cho HTTP client.

Ví dụ dưới đây dùng **Elasticsearch Java API Client 8.x** với REST client và Apache HttpClient 4.x tương thích. Với phiên bản client khác, lớp HTTP transport và dependency có thể đổi; hãy kiểm tra đúng phiên bản trước khi áp dụng.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.JsonData;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.apache.http.auth.AuthScope;
import org.apache.http.auth.UsernamePasswordCredentials;
import org.apache.http.impl.client.BasicCredentialsProvider;
import org.apache.http.ssl.SSLContexts;
import org.elasticsearch.client.RestClient;

import javax.net.ssl.SSLContext;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;

public class ElasticsearchTlsExample {
    public static void main(String[] args) throws Exception {
        String caPath = System.getenv("ES_CA_CERT");
        String username = System.getenv("ES_USERNAME");
        String password = System.getenv("ES_PASSWORD");
        if (caPath == null || username == null || password == null) {
            throw new IllegalStateException("Missing Elasticsearch connection settings");
        }

        Certificate ca;
        try (InputStream in = Files.newInputStream(Path.of(caPath))) {
            ca = CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }

        KeyStore trustStore = KeyStore.getInstance(KeyStore.getDefaultType());
        trustStore.load(null, null);
        trustStore.setCertificateEntry("es-http-ca", ca);
        SSLContext sslContext = SSLContexts.custom()
                .loadTrustMaterial(trustStore, null)
                .build();

        BasicCredentialsProvider credentials = new BasicCredentialsProvider();
        credentials.setCredentials(
                AuthScope.ANY,
                new UsernamePasswordCredentials(username, password));

        try (RestClient restClient = RestClient.builder(
                new HttpHost("es.example.internal", 9200, "https"))
                .setHttpClientConfigCallback(builder -> builder
                        .setSSLContext(sslContext)
                        .setDefaultCredentialsProvider(credentials))
                .build()) {
            RestClientTransport transport =
                    new RestClientTransport(restClient, new JacksonJsonpMapper());
            ElasticsearchClient client = new ElasticsearchClient(transport);
            var response = client.search(s -> s
                    .index("products_demo")
                    .size(1)
                    .query(q -> q.matchAll(m -> m)), JsonData.class);
            System.out.println("hits=" + response.hits().hits().size());
        }
    }
}
```

Điểm quan trọng:

- `ES_CA_CERT` chỉ tới CA certificate PEM mà client đã xác minh nguồn gốc.
- `ES_USERNAME` và `ES_PASSWORD` được truyền từ môi trường chạy; không log các biến chứa bí mật.
- Host `es.example.internal` phải khớp chứng chỉ endpoint HTTPS. Nếu triển khai có load balancer, dùng tên DNS của endpoint được cấp chứng chỉ.
- Index `products_demo` phải tồn tại và credential phải có quyền `read`; truy vấn thử trả về tối đa một hit.
- Ví dụ sử dụng Basic để minh họa rõ ràng; nếu dùng API key thì cấu hình header `Authorization: ApiKey ...` theo cơ chế của HTTP client/SDK phù hợp.

## 8. Spring Boot và Spring Data Elasticsearch

Với phiên bản Spring Boot **có hỗ trợ SSL bundles và tích hợp bundle cho Elasticsearch REST client**, có thể cấu hình CA PEM và Basic credential:

```yaml
spring:
  ssl:
    bundle:
      pem:
        es-http:
          truststore:
            certificate: file:/etc/app/certs/http_ca.crt

  elasticsearch:
    uris: https://es.example.internal:9200
    username: ${ES_USERNAME}
    password: ${ES_PASSWORD}
    restclient:
      ssl:
        bundle: es-http
```

Ví dụ minh họa cho dòng Spring Boot 3.x có hỗ trợ nhóm thuộc tính tương ứng; tên thuộc tính và hành vi có thể khác khi nâng cấp Spring Boot/Spring Data hoặc Elasticsearch client. Cần đối chiếu tài liệu phiên bản đang dùng.

Khi kết hợp `spring-boot-starter-data-elasticsearch`, các repository hay `ElasticsearchOperations` vẫn dựa trên quyền của credential được cấp. Cấu hình HTTPS thành công không đảm bảo ứng dụng có quyền tạo index, ghi document hoặc xem metadata.

### 8.1. Đường dẫn CA trong container

Khi ứng dụng chạy trong Docker/Kubernetes:

- `file:/etc/app/certs/http_ca.crt` phải tồn tại **bên trong container ứng dụng**.
- `localhost` của container ứng dụng trỏ về chính container đó, không tự trỏ sang container Elasticsearch.
- DNS/service name dùng để truy cập cluster phải nằm trong SAN của chứng chỉ trình diện.
- Mount CA và inject secret từ nguồn quản lý của môi trường. Không copy private key máy chủ vào image ứng dụng.

### 8.2. Dùng API key với Spring

Properties `spring.elasticsearch.username`/`password` trong ví dụ dùng Basic. Nếu muốn API key, cần cấu hình HTTP client/transport để gửi `Authorization: ApiKey <encoded>` và lấy key từ secret store. Vị trí customizer hoặc cấu hình transport phụ thuộc bản Spring Boot/Spring Data đang dùng; không mặc định rằng điền key vào thuộc tính `password` sẽ tạo API key authentication.

## 9. Chẩn đoán lỗi kết nối

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
`curl: (60) SSL certificate problem` | CA/chuỗi chứng chỉ không được tin | Kiểm tra `--cacert`, chain, intermediate CA |
`PKIX path building failed` trong Java | Truststore/SSLContext của Java thiếu CA | Đảm bảo đúng CA và HTTP client sử dụng SSLContext mong muốn |
`No subject alternative names matching` | URL không khớp SAN | Dùng tên DNS/IP đã cấp trong chứng chỉ hoặc cấp lại chứng chỉ |
`certificate has expired` | Chứng chỉ hết hạn hoặc giờ hệ thống sai | Kiểm tra thời gian, thay chứng chỉ đúng quy trình |
`wrong version number` hay handshake failure | HTTP/HTTPS sai hoặc TLS không tương thích | Xác minh scheme, cổng và endpoint TLS |
`Connection refused` hoặc timeout | Kết nối mạng/dịch vụ | Kiểm tra service, firewall, DNS, proxy, network policy |
HTTP `401` | Credential vắng mặt, sai, hết hạn hoặc bị thu hồi | Kiểm tra Basic/API key và định dạng header |
HTTP `403` | Thiếu quyền | Kiểm tra role, index privileges, API key descriptor |
HTTP `404` | Tài nguyên/path không tồn tại | Kiểm tra endpoint, index và đường dẫn sau khi TLS/auth đúng |

### 9.1. Quy trình kiểm tra theo từng lớp

**Bước 1.** Xác minh URL và cổng; REST API thường ở `9200`, không nhầm transport port. Kiểm tra DNS, kết nối mạng, reverse proxy hoặc load balancer.

**Bước 2.** Xác minh CA fingerprint từ nguồn đáng tin, chain của server và hostname trong SAN. Không dùng CA ngẫu nhiên hoặc bỏ qua hostname verification.

**Bước 3.** Dùng `curl --cacert ... --user ...` gọi `GET /`. Nếu TLS lỗi, tập trung vào trust và endpoint trước khi kiểm tra tài khoản.

**Bước 4.** Nếu nhận `401`, kiểm tra credential/header. Có thể gọi `GET /_security/_authenticate` để quan sát Elasticsearch nhận diện danh tính nào, miễn là cơ chế bảo mật cho phép.

**Bước 5.** Nếu nhận `403`, kiểm tra quyền trên API và index cụ thể. Ví dụ API key chỉ có `read` có thể tìm kiếm nhưng không ghi document; không nên cấp quyền superuser chỉ để làm lỗi biến mất.

**Bước 6.** Khi `curl` thành công nhưng Java thất bại, so sánh SSLContext/truststore JVM, host trong URL, file mount, proxy, biến môi trường và phiên bản HTTP client.

### 9.2. Tại sao không dùng `-k` hoặc `--insecure`?

Các tùy chọn này bỏ qua kiểm tra chứng chỉ của curl. Chúng có thể che lỗi CA/hostname nhưng cũng làm mất bước phát hiện server giả mạo. Khi gửi Basic/API key, client có nguy cơ tiết lộ credential cho đầu mối không đáng tin cậy.

Thay vì tắt xác minh TLS, hãy sửa nguyên nhân: dùng CA chính thức, bổ sung chain, dùng DNS/SAN phù hợp, đồng bộ thời gian và thay chứng chỉ hết hạn.

## 10. Vận hành an toàn

### 10.1. Danh tính và quyền

- Dùng tài khoản ứng dụng hoặc API key riêng theo service và tác vụ; không dùng chung superuser `elastic` cho nghiệp vụ.
- Chỉ cấp quyền trên index và API thật sự cần, ví dụ phân biệt `read` với `write`, `manage` và quyền cluster.
- Giới hạn thời hạn key phù hợp, có quy trình rotation và invalidate; thu hồi ngay khi nghi bị lộ.
- Không dựa duy nhất vào filter do client tự gửi để cách ly dữ liệu nhạy cảm; phân quyền phải được thực thi ở tầng tin cậy.

### 10.2. Quản lý chứng chỉ và bí mật

- Phân phối CA certificate từ nguồn đáng tin; giữ bí mật server private key và CA private key.
- Không ghi password, API key hoặc header Authorization vào Git, log, tài liệu công khai hay ảnh chụp màn hình.
- Cẩn thận với verbose/trace logging vì có thể vô tình ghi request header.
- Theo dõi thời hạn chứng chỉ, ca rotation, thay key có kiểm soát và cập nhật truststore ứng dụng khi thay CA.
- Kiểm tra thời gian hệ thống của client/server vì thời hạn chứng chỉ phụ thuộc đồng hồ.

### 10.3. Khi có load balancer hoặc reverse proxy

```text
Java client -- HTTPS --> Load balancer / reverse proxy
                                 |
                                 | HTTPS hoặc kênh nội bộ bảo vệ phù hợp
                                 v
                            Elasticsearch HTTP API

Elasticsearch node A <-- transport TLS --> Elasticsearch node B
```

Client xác minh **chứng chỉ được trình diện ở điểm kết thúc HTTPS bên ngoài**. Nếu TLS được terminate tại proxy, chứng chỉ/CA mà client cần tin có thể khác chứng chỉ HTTP mà Elasticsearch sử dụng ở backend. Cần bảo vệ cả đường truyền từ proxy đến Elasticsearch theo kiến trúc và yêu cầu bảo mật thực tế.

## 11. Bài tập thực hành

**Bài 1 — Kết nối HTTPS được xác minh.** Trong cluster thử nghiệm, lấy endpoint và HTTP CA theo quy trình tin cậy; đối chiếu SHA-256 fingerprint, chạy `curl --cacert` tới `GET /`, ghi lại HTTP status và cách xác nhận hostname. Không ghi mật khẩu vào báo cáo.

**Bài 2 — Phân biệt lỗi CA và credential.** Trong môi trường test được kiểm soát, dùng CA sai để quan sát lỗi TLS, sau đó dùng CA đúng nhưng password sai để quan sát `401`. Chỉ thay một biến tại một thời điểm; không dùng `--insecure`.

**Bài 3 — API key tối thiểu quyền.** Tạo index test và API key có `read` trên index. Thử `_search` rồi thử thao tác ghi; giải thích vì sao thao tác ghi bị từ chối. Thu hồi key khi kết thúc bài tập.

**Bài 4 — Spring Boot với CA nội bộ.** Cấu hình HTTPS URI, SSL bundle nếu phiên bản hỗ trợ, credential qua biến môi trường. Chạy ứng dụng trong container và kiểm tra CA path, DNS, SAN; đối chiếu với kết quả gọi `curl` từ cùng môi trường.

### Câu hỏi tự kiểm tra

1. CA certificate khác private key máy chủ ở điểm nào? Tệp nào cần đưa cho client?
2. Vì sao một client có CA đúng vẫn bị lỗi hostname verification?
3. Vì sao `401` và `403` không đồng nghĩa TLS thất bại?
4. API key chỉ có `read` nên thực hiện được và không được thao tác nào?
5. Vì sao `curl --insecure` là một giải pháp sai cho lỗi CA khi dùng credential?
6. Nếu `curl --cacert` thành công nhưng Java báo `PKIX path building failed`, nên kiểm tra những gì?
7. Khi truy cập Elasticsearch qua load balancer, client cần tin chứng chỉ của thành phần nào?

## 12. Ghi nhớ và hướng học tiếp

Một kết nối Elasticsearch đáng tin cậy cần **đúng HTTPS endpoint**, **đúng chuỗi tin cậy và hostname**, **credential hợp lệ** và **quyền đúng thao tác**. Hãy chẩn đoán từng lớp từ mạng/TLS đến authentication và authorization, thay vì cố vượt qua lỗi bằng cách tắt xác minh chứng chỉ.

Sau khi làm chủ lớp kết nối, bạn có thể thực hành mapping, lập chỉ mục, Query DSL, relevance scoring, aggregation, vector search và truy cập thông qua Java/Spring Data Elasticsearch; đồng thời thiết kế timeout, retry, giám sát, bảo mật, snapshot và luân chuyển certificate/credential cho môi trường vận hành thực tế.
