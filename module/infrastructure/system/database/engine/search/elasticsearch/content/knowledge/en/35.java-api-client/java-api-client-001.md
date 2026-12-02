# Chọn Java API Client và đối chiếu tương thích với Elasticsearch

Ứng dụng Java cần một client phù hợp với phiên bản Elasticsearch server, Java runtime và cách ứng dụng truy cập dữ liệu. Chọn đúng client giúp tránh lỗi dependency, lỗi API khi nâng cấp và khác biệt giữa transport cũ với transport mới.

Với ứng dụng Java mới cần gọi trực tiếp Elasticsearch, lựa chọn mặc định là **Elasticsearch Java API Client** với artifact `co.elastic.clients:elasticsearch-java`. Đây là client chính thức, cung cấp request/response có kiểu dữ liệu, API đồng bộ và bất đồng bộ, cùng các builder để tạo Query DSL. Nếu ứng dụng dùng Spring Data repositories và entity mapping theo mô hình Spring, hãy chọn Spring Data Elasticsearch theo release train tương thích.

## 1. Phân biệt các lựa chọn Java

| Lựa chọn | Vai trò | Khi nên dùng |
|---|---|---|
| Elasticsearch Java API Client | Client cấp cao, strongly typed, được sinh từ API specification của Elasticsearch | Ứng dụng Java mới hoặc ứng dụng đang thay client cũ |
| REST 5 Client | HTTP transport cấp thấp dựa trên Apache HttpClient 5, được Java API Client sử dụng mặc định ở nhánh mới | Transport mặc định cho Java API Client hiện hành |
| Legacy REST Client | HTTP transport cấp thấp dựa trên Apache HttpClient 4 | Ứng dụng cũ có cấu hình transport tùy biến và cần thời gian chuyển đổi |
| Java High Level REST Client (HLRC) | Client cấp cao thế hệ trước | Chỉ duy trì hệ thống cũ trong lúc migrate; đã deprecated |
| Spring Data Elasticsearch | Abstraction của Spring với repository, entity mapping và ElasticsearchOperations | Ứng dụng Spring cần tích hợp persistence theo phong cách Spring Data |

Java API Client và REST 5 Client không phải hai thư viện cạnh tranh nhau. Java API Client cung cấp các API Elasticsearch có kiểu dữ liệu; REST 5 Client đảm nhiệm kết nối HTTP, connection pool, TLS, load balancing và các chức năng transport. Trong cấu hình mặc định, ứng dụng chỉ cần khai báo dependency Java API Client.

### Java API Client so với HLRC

Java API Client là thế hệ client chính thức hiện tại. Nó được sinh từ đặc tả API của Elasticsearch và cung cấp các kiểu dữ liệu tương ứng với request/response. HLRC đã deprecated từ Elasticsearch 7.15 để nhường chỗ cho Java API Client.

| Tiêu chí | Java API Client | HLRC |
|---|---|---|
| Trạng thái | Client chính thức hiện hành | Deprecated |
| Kiểu dữ liệu | Strongly typed theo API specification | Bộ request/response cấp cao của thế hệ trước |
| Cách tạo request | Fluent builder và lambda | Các class request chuyên biệt |
| API mới | Được cập nhật theo release client | Không phải lựa chọn cho API mới |
| Migration | Nên dùng cho phát triển mới | Lập kế hoạch chuyển đổi |

Không nên đồng thời duy trì hai client cấp cao chỉ vì chúng cùng có thể gọi Elasticsearch. Việc dùng nhiều thế hệ client trong một ứng dụng làm tăng dependency, cấu hình transport và chi phí bảo trì.

### Java API Client so với Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp lớp abstraction cao hơn, phù hợp khi ứng dụng muốn dùng repository, entity annotation, converter và ElasticsearchOperations. Java API Client phù hợp khi cần kiểm soát trực tiếp các Elasticsearch API, truy vấn đặc thù hoặc các tính năng mới chưa được abstraction của framework bao phủ.

Có thể dùng Java API Client trực tiếp trong ứng dụng Spring mà không bắt buộc dùng Spring Data. Ngược lại, khi dùng Spring Data Elasticsearch, hãy để release train của Spring Data quản lý bộ phiên bản liên quan và kiểm tra client được kéo vào qua dependency tree.

## 2. Ma trận tương thích Java API Client và Elasticsearch

Elastic phát hành Java API Client theo từng major/minor release của Elasticsearch; các patch release của client có thể được phát hành độc lập để sửa lỗi nhanh hơn.

Ma trận chính thức hiện hành của Java API Client:

| Elasticsearch server | Nhánh Java API Client tương ứng | Ghi chú |
|---|---|---|
| 8.x | 8.x | Nhánh 8.x hỗ trợ server đến 8.19 theo ma trận hiện hành |
| 9.x | 9.x | Dùng nhánh 9.x cho server 9.x |
| main / development | main | Dành cho phát triển và kiểm thử nhánh tương lai |

Với production, hãy chọn client cùng major với server theo ma trận chính thức. Không suy ra rằng client thuộc major khác sẽ được hỗ trợ chỉ vì một số REST API có cơ chế tương thích định dạng.

### Forward compatibility trong cùng major

Java API Client có chính sách forward compatibility: client hỗ trợ giao tiếp với các minor version Elasticsearch bằng hoặc mới hơn mà không phá vỡ giao tiếp cơ bản. Ví dụ, client 8.12 có thể giao tiếp với server 8.13.

Điều này **không có nghĩa** client cũ tự hiểu các API hoặc tính năng mới của server mới hơn. Nếu server 8.13 giới thiệu API mới, ứng dụng cần phiên bản Java API Client có đặc tả API 8.13 để dùng API đó bằng kiểu dữ liệu được sinh sẵn.

| Client | Server | Diễn giải |
|---|---|---|
| 8.12 | 8.12 | Cùng minor; lựa chọn phù hợp |
| 8.12 | 8.13 | Forward-compatible cho API đã biết; API mới của 8.13 cần client 8.13 |
| 8.13 | 8.13 | Cùng minor; dùng được API của release tương ứng |
| 8.13 | 8.12 | Không thuộc chiều forward compatibility được bảo đảm; không nên mặc định hỗ trợ |

### Quy tắc patch version

Trong cùng major/minor, Elastic nêu rõ ví dụ: Java client 8.13.x tương thích với Elasticsearch server 8.13.y khi y lớn hơn hoặc bằng x.

Ví dụ:

- Client 8.13.2 với server 8.13.2: phù hợp.
- Client 8.13.2 với server 8.13.5: phù hợp theo quy tắc patch.
- Client 8.13.5 với server 8.13.2: không nằm trong cam kết patch compatibility được nêu.

Patch client và patch server không nhất thiết được phát hành cùng ngày. Không cần ép hai patch number giống nhau; hãy chọn patch client đã phát hành và đáp ứng quy tắc tương thích với server, đồng thời đọc release notes của client.

### Giới hạn của cam kết tương thích

Chính sách tương thích ngược của Elasticsearch language clients chỉ áp dụng cho các bản phân phối Elasticsearch mặc định và không có bảo đảm. Nếu kết nối tới một distribution khác, fork hoặc dịch vụ tương thích giao thức, cần kiểm tra ma trận tương thích do nhà cung cấp đó công bố.

Trong một đợt nâng cấp major, Elastic khuyến nghị nâng server trước rồi nâng client sau vì forward compatibility cho phép ứng dụng tiếp tục giao tiếp trong giai đoạn chuyển đổi. Tuy nhiên, cần theo dõi hướng dẫn nâng cấp major và kiểm thử đúng phiên bản Java client, API compatibility mode, plugin và các endpoint mà ứng dụng sử dụng. Không coi đây là cam kết hỗ trợ vô thời hạn cho mọi cặp major version.

## 3. Đối chiếu Java runtime

Phiên bản Java của ứng dụng là một ràng buộc độc lập với phiên bản Elasticsearch server.

| Java API Client | Java runtime tối thiểu | Hệ quả khi chọn |
|---|---|---|
| 8.x | Java 8 theo baseline của các bản trước 9.0 | Có thể phù hợp với ứng dụng còn chạy Java 8 nếu dùng server/client trong ma trận 8.x |
| 9.x | Java 17 | Ứng dụng phải chạy trên Java 17 trở lên |

Từ Java API Client 9.0, yêu cầu Java tối thiểu tăng từ Java 8 lên Java 17. Nếu ứng dụng chưa thể nâng runtime lên Java 17, không thể chỉ đổi dependency sang nhánh client 9.x; cần có kế hoạch nâng Java runtime hoặc tiếp tục dùng nhánh client được hỗ trợ với server hiện tại.

Kiểm tra cả:

- JDK dùng để compile và JRE/JVM chạy production.
- Maven/Gradle toolchain và target bytecode.
- Phiên bản Spring Boot, Spring Framework và thư viện JSON.
- Phiên bản Java trong container image hoặc môi trường triển khai.
- Plugin/build agent trong CI có chạy đúng JDK mục tiêu hay không.

Một build thành công trên máy developer dùng Java 21 không chứng minh artifact sẽ chạy được trên container production dùng Java 11.

## 4. Chọn dependency và transport

### Gradle

Ví dụ với nhánh Java API Client 9.x theo tài liệu cài đặt hiện hành:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
}
~~~

### Maven

~~~xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
~~~

Số phiên bản trong ví dụ phản ánh phiên bản được dùng trong trang cài đặt chính thức tại thời điểm biên soạn. Khi tạo dự án thực tế, thay bằng patch release phù hợp với major/minor của server và Java runtime của ứng dụng.

Với client 9.x, REST 5 Client dựa trên Apache HttpClient 5 là transport mặc định và được khuyến nghị. Nó được đưa vào dependency Java API Client, vì vậy ứng dụng mới không cần khai báo thêm REST 5 Client chỉ để kết nối.

### Khi cần giữ Legacy REST Client

Ở nhánh 9.x, legacy REST Client đã trở thành dependency tùy chọn. Nếu ứng dụng nâng cấp từ 8.x nhưng vẫn cần dùng transport cũ, phải khai báo rõ dependency tương ứng và giữ version đồng bộ với Java API Client:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
    implementation("org.elasticsearch.client:elasticsearch-rest-client:9.5.0")
}
~~~

Đây là giải pháp chuyển tiếp cho ứng dụng có cấu hình transport tùy biến. Hãy ghi nhận lý do giữ transport cũ và lập kế hoạch chuyển sang REST 5 Client; tài liệu Elastic cảnh báo legacy transport có thể bị loại bỏ ở major release sau.

### Quản lý version tập trung

Không rải version Elasticsearch client ở nhiều module. Dùng một property hoặc version catalog để nâng cấp nhất quán, sau đó kiểm tra dependency tree nhằm phát hiện các phiên bản REST client hoặc JSON mapper bị kéo vào không mong muốn.

Với Gradle, có thể dùng version catalog:

~~~toml
[versions]
elasticsearch-java = "9.5.0"

[libraries]
elasticsearch-java = { module = "co.elastic.clients:elasticsearch-java", version.ref = "elasticsearch-java" }
~~~

Trong module:

~~~kotlin
dependencies {
    implementation(libs.elasticsearch.java)
}
~~~

Không dùng version động như `9.+` trong production build. Version cố định giúp CI và môi trường production sử dụng cùng dependency graph.

## 5. Kết nối an toàn với Elasticsearch

Elasticsearch self-managed thường bật xác thực và TLS theo cấu hình bảo mật mặc định. Ứng dụng phải dùng HTTPS và tin cậy CA certificate của cluster. Không tắt xác minh certificate chỉ để bỏ qua lỗi TLS.

Ví dụ kết nối bằng API key và CA fingerprint với Java API Client 9.x:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.transport.TransportUtils;

import javax.net.ssl.SSLContext;

public final class ElasticsearchConnection {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ES_URL");
        String apiKey = System.getenv("ES_API_KEY");
        String caFingerprint = System.getenv("ES_CA_FINGERPRINT");

        SSLContext sslContext =
            TransportUtils.sslContextFromCaFingerprint(caFingerprint);

        try (ElasticsearchClient client = ElasticsearchClient.of(builder -> builder
                .host(endpoint)
                .apiKey(apiKey)
                .sslContext(sslContext))) {

            var info = client.info();
            System.out.println("Elasticsearch version: "
                + info.version().number());
        }
    }
}
~~~

Các biến môi trường được cấp từ secret manager hoặc cơ chế quản lý secret của nền tảng. Không commit API key, password, certificate private key hoặc fingerprint thuộc môi trường production vào source code.

Nếu dùng CA certificate file thay cho fingerprint, có thể tạo SSLContext bằng `TransportUtils.sslContextFromHttpCaCrt(...)`. Đảm bảo URL dùng `https://` và certificate chain được xác minh.

### Chọn authentication phù hợp

| Cơ chế | Khi dùng |
|---|---|
| API key | Ứng dụng/service account cần quyền giới hạn theo index và thao tác |
| Username/password | Tích hợp đơn giản hoặc môi trường đã quản lý user/role |
| Bearer token | Tích hợp token từ Elasticsearch Token Service hoặc hệ thống xác thực phù hợp |
| Client certificate (mTLS) | Hạ tầng yêu cầu xác thực client ở lớp TLS |

Cấp quyền tối thiểu cho service account. Một ứng dụng chỉ cần ghi index không nên dùng tài khoản `elastic` có quyền quản trị toàn cluster.

## 6. Tạo client, sử dụng API và quản lý vòng đời

Java API Client có ba phần chính:

1. **API client:** cung cấp các namespace và method có kiểu dữ liệu cho Elasticsearch API.
2. **JSON mapper:** chuyển đổi giữa Java object và JSON; Jackson là lựa chọn mặc định phổ biến.
3. **Transport:** xử lý HTTP, TLS, kết nối và các chi tiết giao tiếp mạng.

Các client là immutable, stateless và thread-safe. Transport giữ network resources và cần được đóng khi ứng dụng dừng. Trong ứng dụng server, tạo client ở application lifecycle (singleton/bean) rồi tái sử dụng cho các request; không tạo một client mới cho từng HTTP request của ứng dụng.

Ví dụ document model:

~~~java
public record Product(
    String sku,
    String name,
    double price
) {}
~~~

Tạo index và ghi document:

~~~java
Product product = new Product("bk-1", "City bike", 123.0);

client.indices().create(c -> c
    .index("products")
);

var response = client.index(i -> i
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("Indexed version: " + response.version());
~~~

Đọc document:

~~~java
var response = client.get(g -> g
        .index("products")
        .id("bk-1"),
    Product.class
);

if (response.found()) {
    Product stored = response.source();
    System.out.println(stored);
}
~~~

Tìm kiếm bằng typed query builder:

~~~java
var response = client.search(s -> s
        .index("products")
        .query(q -> q
            .match(m -> m
                .field("name")
                .query("bicycle")
            )
        ),
    Product.class
);

response.hits().hits().forEach(hit -> {
    Product product = hit.source();
    if (product != null) {
        System.out.println(product.name());
    }
});
~~~

Các ví dụ trên minh họa cấu trúc API. Trong ứng dụng thực tế, cần tạo index với mapping/settings phù hợp trước khi ghi document và xử lý các trường hợp lỗi như index không tồn tại, conflict, timeout, 429 hoặc lỗi mapping.

### Đóng client đúng cách

Nếu tự tạo client/transport trong ứng dụng Java độc lập, hãy đóng client khi hoàn tất để giải phóng connection pool và thread của HTTP client. Nếu dùng dependency injection, quản lý việc đóng trong lifecycle của bean/container. Không đóng client sau từng thao tác vì client được thiết kế để dùng chung.

Builders có trạng thái mutable và không thread-safe. Tạo builder cho mỗi lần dựng request, gọi `build()` rồi bỏ builder; không lưu builder vào singleton để nhiều thread dùng chung.

## 7. Chọn Spring Data Elasticsearch theo release train

Spring Data Elasticsearch có lịch phát hành và compatibility matrix riêng. Không chọn phiên bản chỉ bằng cách nhìn version của Elasticsearch Java API Client transitive dependency.

Bảng dưới đây trích các release train mới nhất trong tài liệu Spring Data Elasticsearch tại thời điểm biên soạn:

| Spring Data release train | Spring Data Elasticsearch | Elasticsearch được đối chiếu | Spring Framework |
|---|---|---|---|
| 2026.1 | 6.2.x | 9.5.6 | 7.1.x |
| 2026.0 | 6.1.x | 9.4.2 | 7.0.x |
| 2025.1 | 6.0.x | 9.2.2 | 7.0.x |
| 2025.0 | 5.5.x (out of maintenance) | 8.18.1 | 6.2.x |

Đây là các version được dùng để xây dựng release train và ma trận tương thích, không phải lời khẳng định rằng mọi patch của các thành phần có thể hoán đổi tùy ý. Kiểm tra tài liệu release train, trạng thái maintenance và dependency management của Spring Boot trước khi chọn.

### Khi nên dùng Spring Data

Chọn Spring Data Elasticsearch khi:

- Ứng dụng đã dùng Spring Data repositories và muốn mô hình persistence nhất quán.
- Entity mapping, converter và repository abstraction đáp ứng được nhu cầu.
- Nhóm phát triển muốn tích hợp sâu với Spring configuration và lifecycle.

Chọn Java API Client trực tiếp khi:

- Cần sử dụng Elasticsearch API mới ngay khi client phát hành.
- Cần điều khiển Query DSL hoặc request/response chi tiết.
- Ứng dụng không dùng Spring Data hoặc không cần repository abstraction.
- Muốn giảm lớp abstraction và theo dõi trực tiếp version của client.

Có thể dùng Java API Client bên trong một ứng dụng Spring Boot mà không dùng Spring Data. Khi dùng Spring Data, hãy ưu tiên các abstraction như `ElasticsearchOperations` nếu muốn tận dụng khả năng tương thích mà Spring Data công bố cho các phiên bản Elasticsearch sắp tới.

## 8. Kiểm tra tương thích khi nâng cấp Elasticsearch

Nâng cấp client và server là một thay đổi có thể ảnh hưởng đến compile-time API, JSON serialization, transport, authentication và hành vi request. Hãy thực hiện theo một quy trình có thể lặp lại.

### Bước 1: Ghi nhận baseline

Lưu các thông tin:

- Elasticsearch server version đầy đủ, ví dụ `8.19.x` hoặc `9.5.x`.
- Distribution và môi trường triển khai.
- Java runtime và target bytecode.
- Java API Client, transport và JSON mapper version.
- Spring Boot/Spring Data release train nếu có.
- Các API, plugin, custom analyzer và tính năng mà ứng dụng đang sử dụng.

Có thể lấy version server qua:

~~~http
GET /
~~~

Trong Java API Client, `client.info()` trả về thông tin cluster, bao gồm version server.

### Bước 2: Chọn nhánh client

- Server 8.x: chọn nhánh Java API Client 8.x trong compatibility matrix.
- Server 9.x: chọn nhánh Java API Client 9.x.
- Kiểm tra Java runtime: nhánh 9.x yêu cầu Java 17 trở lên.
- Kiểm tra patch compatibility và chọn client patch phù hợp với server patch.
- Nếu dùng Spring Data, chọn Spring Data release train trước, sau đó kiểm tra version Elasticsearch và Spring Framework mà train đó hỗ trợ.

### Bước 3: Đọc release notes

Java API Client được sinh từ API specification. Các chỉnh sửa đặc tả có thể thay đổi kiểu dữ liệu, trường required/optional hoặc cấu trúc request/response. Một số thay đổi cần cập nhật code có thể xuất hiện cả trong patch hoặc minor release.

Vì vậy, version compatibility ở mức giao thức không đồng nghĩa source code luôn tương thích nhị phân hoặc compile mà không cần sửa. Trước khi nâng version:

- Đọc release notes của nhánh client mục tiêu.
- Kiểm tra breaking changes và known issues.
- Xem các API mà ứng dụng sử dụng có thay đổi type hoặc builder hay không.
- Kiểm tra dependency tree sau khi nâng cấp.
- Biên dịch và chạy integration tests.

### Bước 4: Kiểm thử trên server mục tiêu

Một smoke test tối thiểu nên xác nhận:

1. Kết nối HTTPS và xác thực thành công.
2. Đọc thông tin server.
3. Tạo hoặc kiểm tra index với mapping dự kiến.
4. Index document và đọc lại theo ID.
5. Chạy một truy vấn đại diện.
6. Thử Bulk API nếu ứng dụng có ingest.
7. Xử lý lỗi 400, 401/403, 404, 409, 429 và timeout theo yêu cầu.
8. Đóng ứng dụng và xác nhận transport không để lại thread/connection.

Nếu ứng dụng phải hỗ trợ nhiều server minor version, chạy cùng integration test suite trên từng phiên bản trong ma trận CI. Không chỉ test trên server mới nhất.

### Bước 5: Nâng cấp theo thứ tự

Khi nâng Elasticsearch server, Elastic khuyến nghị nâng server trước rồi nâng client sau. Chính sách forward compatibility giúp client hiện tại tiếp tục giao tiếp trong giai đoạn server đã nâng cấp. Sau đó cập nhật client để sử dụng API mới và nhận các bản sửa lỗi.

Trong quá trình nâng major, thực hiện đầy đủ bước kiểm tra theo upgrade guide, REST API compatibility, plugin và client version. Không bỏ qua yêu cầu nâng Java runtime khi chuyển từ client 8.x sang 9.x.

## 9. Một số lỗi dependency và kết nối thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| UnsupportedClassVersionError | Runtime Java thấp hơn bytecode của client | Kiểm tra baseline Java; client 9.x cần Java 17+ |
| NoClassDefFoundError: jakarta/json/spi/JsonProvider | Dependency JSON-P 1.x bị BOM/plugin ghi đè hoặc thiếu JSON-P 2.x | Kiểm tra dependency tree; bổ sung jakarta.json-api 2.1.3 khi đúng nguyên nhân |
| NoClassDefFoundError liên quan org.apache.commons.logging.LogFactory | Thiếu dependency logging cần thiết trong một số cấu hình client 9.0.0 | Kiểm tra known issues và dependency graph; ưu tiên patch đã sửa |
| TLS handshake hoặc PKIX path error | Client không tin cậy CA hoặc dùng sai endpoint/protocol | Cấu hình CA certificate/fingerprint và dùng HTTPS |
| HTTP 401 | Credential hoặc API key không hợp lệ/hết hạn | Kiểm tra secret và authentication |
| HTTP 403 | User/API key thiếu privilege | Cấp đúng quyền tối thiểu cho index/API cần dùng |
| HTTP 404 | Index, alias hoặc endpoint không tồn tại | Kiểm tra tên index và API version |
| HTTP 429 | Cluster đang quá tải hoặc từ chối request | Giảm concurrency, backoff và xử lý retry có kiểm soát |
| Request timeout | Timeout quá ngắn, mạng chậm hoặc operation lâu | Phân biệt connect/socket/response/pool timeout; không retry mù quáng |

### Xung đột JSON-P

Tài liệu cài đặt Java API Client nêu một trường hợp thường gặp: ứng dụng có thể gặp ClassNotFoundException jakarta.json.spi.JsonProvider khi BOM hoặc build plugin ghi đè JSON-P 2.x bằng JSON-P 1.x dùng namespace javax.json.

Nếu lỗi này xuất hiện, kiểm tra dependency tree để xác nhận phiên bản thực tế. Với trường hợp thiếu API Jakarta JSON-P 2.1.3, có thể khai báo trực tiếp:

~~~groovy
dependencies {
    implementation("jakarta.json:jakarta.json-api:2.1.3")
}
~~~

Không thêm dependency theo phản xạ nếu nguyên nhân thực tế là xung đột khác. Kiểm tra cả runtime classpath và phiên bản mapper đang sử dụng.

### Timeout và retry

Phân biệt các timeout:

- Connect timeout: thời gian thiết lập TCP/TLS.
- Socket timeout: thời gian chờ I/O trên socket đã kết nối.
- Response timeout: thời gian chờ dữ liệu response.
- Connection request timeout: thời gian chờ lấy connection từ pool.

Không đặt response timeout ngắn theo thói quen của HTTP client dành cho web browser. Một số Elasticsearch operation có thể mất nhiều phút. Timeout quá ngắn có thể khiến client coi request là thất bại trong khi server vẫn đang xử lý; retry không idempotent có thể gây tác dụng phụ lặp.

Dùng timeout phù hợp với loại operation và latency budget. Với lỗi 429 hoặc lỗi tạm thời, retry có giới hạn và exponential backoff; không retry mọi lỗi 4xx.

## 10. Checklist chọn client cho dự án

- [ ] Xác định chính xác Elasticsearch server major, minor và patch.
- [ ] Xác nhận server dùng distribution mặc định hay distribution khác.
- [ ] Kiểm tra Java runtime và target bytecode.
- [ ] Chọn nhánh Java API Client tương ứng với server major.
- [ ] Kiểm tra forward compatibility, patch rule và API mới cần sử dụng.
- [ ] Nếu dùng Java 9.x client, xác nhận Java 17 trở lên.
- [ ] Chọn REST 5 Client mặc định cho ứng dụng mới; chỉ giữ legacy transport khi có lý do rõ ràng.
- [ ] Không bắt đầu dự án mới với HLRC đã deprecated.
- [ ] Nếu dùng Spring Data, chọn release train theo compatibility matrix riêng.
- [ ] Khóa version dependency và quản lý tập trung trong build.
- [ ] Kiểm tra JSON mapper, JSON-P và dependency tree.
- [ ] Cấu hình HTTPS, CA trust và authentication bằng secret an toàn.
- [ ] Tạo một client dùng chung theo application lifecycle.
- [ ] Đọc release notes và known issues trước khi nâng version.
- [ ] Chạy smoke test và integration test trên đúng server version mục tiêu.
- [ ] Ghi lại ma trận client/server/runtime đã được kiểm chứng trong tài liệu vận hành.

## Tài liệu tham khảo

- [Elastic: Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic: Installation](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/installation)
- [Elastic: Getting started with the Java client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started)
- [Elastic: Connecting](https://www.elastic.co/docs/reference/elasticsearch/clients/java/setup/connecting)
- [Elastic: The transport layer](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport)
- [Elastic: REST 5 Client initialization](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/usage/initialization)
- [Elastic: REST 5 Client timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts)
- [Elastic: Java client object lifecycles and thread safety](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/object-lifecycles)
- [Elastic: Java client breaking changes policy](https://www.elastic.co/docs/reference/elasticsearch/clients/java/breaking-changes-policy)
- [Elastic: Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues)
- [Elastic: Java client 9.0.0 release notes](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/9-0-0)
- [Spring Data Elasticsearch: Versions and compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)

