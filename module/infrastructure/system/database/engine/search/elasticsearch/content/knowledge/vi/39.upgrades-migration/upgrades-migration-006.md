# Kiểm tra API tương thích và kế hoạch chuyển đổi máy khách

Khi nâng cấp Elasticsearch hoặc thay thư viện client, một ứng dụng có thể vẫn kết nối được nhưng hoạt động sai ở một số API. Request cũ có thể gọi endpoint đã bị loại bỏ, response có thể đổi cấu trúc, kiểu dữ liệu có thể không còn được giải mã như trước, hoặc một tính năng mới chưa được client hiện tại hỗ trợ. Vì vậy, kiểm tra tương thích cần xem xét toàn bộ đường đi từ ứng dụng, thư viện client, transport, REST API đến cluster và dữ liệu được lập chỉ mục.

Bài học này tập trung vào hai công việc: xác định chính xác những gì tương thích giữa máy chủ và client, sau đó lập kế hoạch chuyển đổi client có kiểm soát. Ví dụ chính sử dụng Java và quá trình chuyển từ Rest High Level REST Client (HLRC) sang Elasticsearch Java API Client; các nguyên tắc kiểm tra cũng áp dụng cho client của ngôn ngữ khác.

Một kế hoạch chuyển đổi tốt phải trả lời được:

- Phiên bản Elasticsearch hiện tại và phiên bản đích là gì?
- Ứng dụng đang dùng client, transport, API và tính năng nào?
- Những endpoint, tham số, kiểu dữ liệu hoặc hành vi nào có thể thay đổi?
- Có thể dùng REST API compatibility mode trong giai đoạn chuyển tiếp hay không?
- Những kiểm thử nào chứng minh client mới hoạt động đúng?
- Có thể triển khai từng phần, theo dõi và quay lại phiên bản ứng dụng trước như thế nào?

## 1. Phân biệt các lớp tương thích

Từ “tương thích” có nhiều nghĩa. Một ứng dụng có thể tương thích ở tầng kết nối nhưng không tương thích ở tầng API hoặc dữ liệu. Cần tách các lớp sau khi đánh giá.

| Lớp | Nội dung cần kiểm tra | Ví dụ lỗi |
|---|---|---|
| Kết nối và transport | HTTP/HTTPS, TLS, xác thực, proxy, timeout, connection pool | Client không tin cậy CA hoặc không xác thực được |
| REST API | Endpoint, HTTP method, path, query parameter, header, request/response | Endpoint đã bị loại bỏ hoặc tham số đổi tên |
| Client library | Phiên bản thư viện, method, kiểu request/response, serializer | Code cũ không biên dịch hoặc deserialize sai |
| Hành vi API | Default, semantics, lỗi, timeout, partial result, refresh | Request vẫn thành công nhưng kết quả khác trước |
| Mapping và dữ liệu | Field type, analyzer, mapping, index template, document shape | Query hoặc aggregation không còn chạy đúng |
| Tính năng mở rộng | Plugin, ingest processor, security, vector search, CCS | Client không biểu diễn được API của plugin hoặc tính năng mới |

Cần phân biệt tương thích REST API với tương thích giao thức nội bộ giữa các node. Client ứng dụng thường giao tiếp với Elasticsearch qua HTTP REST API. Các node Elasticsearch lại cần tuân theo quy tắc tương thích riêng khi rolling upgrade. Việc một client HTTP kết nối được với cluster không chứng minh các node có thể nâng cấp theo bất kỳ thứ tự nào.

Tương tự, client mới có thể biên dịch thành công nhưng request vẫn không phù hợp với phiên bản server. Khả năng biên dịch chỉ chứng minh code dùng được API của thư viện; kiểm thử tích hợp mới xác nhận server đích hiểu request và trả response đúng.

## 2. Lập ma trận phiên bản trước khi thay đổi

Trước khi sửa code, hãy ghi lại phiên bản của mọi thành phần có tham gia vào đường truy cập Elasticsearch.

### 2.1. Thu thập phiên bản server

Có thể gọi root endpoint:

~~~http
GET /
~~~

Response chứa thông tin node, cluster và phiên bản Elasticsearch. Trong môi trường nhiều node, cần kiểm tra toàn bộ node thay vì chỉ dựa vào một endpoint load balancer. Ví dụ:

~~~http
GET /_nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles
~~~

Ghi lại:

- Phiên bản cluster và phiên bản từng node.
- Phiên bản hiện tại, phiên bản đích và đường nâng cấp được hỗ trợ.
- Trạng thái cluster, shard và replica.
- Các plugin đã cài đặt và phiên bản tương ứng.
- Các tính năng được ứng dụng sử dụng như security, ingest, vector search hoặc cross-cluster search.

Không tự chọn phiên bản đích chỉ vì thư viện client mới nhất đã phát hành. Phải kiểm tra đường nâng cấp của Elasticsearch, yêu cầu của plugin, phiên bản Java và nền tảng triển khai.

### 2.2. Kiểm kê client trong ứng dụng

Một ứng dụng có thể chứa nhiều client do các module được phát triển ở những thời điểm khác nhau. Kiểm kê tối thiểu:

| Thành phần | Thông tin cần ghi |
|---|---|
| Java runtime | Phiên bản JDK và cấu hình TLS |
| Elasticsearch client | HLRC, Java API Client hay low-level REST Client |
| Client version | Major, minor, patch và dependency được resolve thực tế |
| Spring Data | Phiên bản Spring Data Elasticsearch và Spring Boot |
| Transport | Apache HTTP client, REST transport hoặc transport tùy chỉnh |
| Serializer | Jackson, JSON-P mapper hoặc serializer tự viết |
| API được gọi | Search, Bulk, Index, Update, Delete, Scroll, PIT, Aggregation, Cluster API |
| Cách xác thực | Basic authentication, API key, TLS certificate hoặc cơ chế khác |
| Cấu hình runtime | Timeout, retry, connection pool, sniffing, proxy và node list |

Đừng chỉ xem phiên bản khai báo trong file build. Dependency có thể bị ghi đè bởi BOM, dependency management hoặc một thư viện khác. Hãy kiểm tra dependency tree của ứng dụng để biết chính xác phiên bản được nạp lúc chạy.

### 2.3. Tạo ma trận tương thích

Ma trận là nơi ghi rõ cặp phiên bản nào đã được xác minh. Ví dụ:

| Thành phần | Hiện tại | Mục tiêu | Trạng thái cần xác minh |
|---|---|---|---|
| Elasticsearch server | 8.x | 9.x | Đường nâng cấp, breaking changes |
| Java runtime | JDK 17 | JDK 21 | Runtime và TLS |
| Java client | HLRC 7.17 | Java API Client 9.x | API, transport, compatibility mode |
| Spring Data Elasticsearch | Dòng hiện tại | Dòng hỗ trợ mục tiêu | Release train và client được dùng |
| Mapping/index | products-v3 | products-v4 | Field type, analyzer, template |
| Plugin | Phiên bản đang chạy | Phiên bản hỗ trợ server đích | API và tương thích plugin |

Các phiên bản trong bảng chỉ minh họa một dự án chuyển từ Elasticsearch 8 sang 9. Không xem bảng này là xác nhận rằng mọi cặp client/server đều được hỗ trợ. Điền trạng thái bằng một trong các giá trị:

- **SUPPORTED:** cặp phiên bản được nhà cung cấp hỗ trợ và đã kiểm thử.
- **COMPATIBILITY MODE:** chỉ hoạt động trong phạm vi REST compatibility mode đã được hỗ trợ.
- **TESTED:** đã chạy contract/integration test với cấu hình xác định.
- **UNSUPPORTED:** nằm ngoài ma trận hỗ trợ hoặc dùng API đã bị loại bỏ.
- **UNKNOWN:** chưa có bằng chứng, cần kiểm tra.

Một cặp phiên bản chỉ nên được đưa vào sản xuất khi đã có căn cứ từ ma trận hỗ trợ chính thức và bằng chứng kiểm thử của ứng dụng.

## 3. Phát hiện API sắp bị loại bỏ hoặc đã thay đổi

Một trong những cách giảm rủi ro khi nâng cấp major version là tìm các API deprecated trước khi chuyển đổi.

### 3.1. Chạy Migration Deprecations API

Khi phiên bản Elasticsearch hỗ trợ Migration API, có thể truy vấn:

~~~http
GET /_migration/deprecations
~~~

API này giúp phát hiện các vấn đề liên quan đến deprecation ở cluster, index và node. Kết quả có thể chỉ ra setting, cấu hình hoặc cách sử dụng cần được xử lý trước khi nâng cấp.

Không phải mọi phiên bản Elasticsearch đều có cùng nội dung hoặc mức độ chi tiết của báo cáo. Hãy đọc tài liệu đúng phiên bản đang chạy và kiểm tra API có sẵn trong môi trường thực tế.

### 3.2. Thu thập deprecation warning và log

Trong quá trình chạy ứng dụng, cần quan sát:

- HTTP Warning header do server trả về.
- Deprecation log của Elasticsearch.
- Log phía client khi gặp endpoint không còn được hỗ trợ.
- Lỗi parse request hoặc response.
- Lỗi mapping, field type hoặc query validation.

Một request có thể vẫn chạy được trong phiên bản hiện tại nhưng đã phát ra warning. Nếu bỏ qua warning, ứng dụng có thể gặp lỗi ngay sau khi nâng cấp.

Có thể kiểm tra response header trong một request mẫu:

~~~http
GET /products-v1/_search
Accept: application/json
~~~

Khi response có Warning header, ghi lại endpoint, tham số, phiên bản server và call site tương ứng trong ứng dụng. Không chỉ lưu thông điệp warning; cần truy ra module hoặc method đã tạo request đó.

### 3.3. Kiểm tra API theo mức độ rủi ro

Ưu tiên rà soát các nhóm sau:

| Nhóm API | Điểm cần kiểm tra |
|---|---|
| Document CRUD | Index, create, update, delete và bulk semantics |
| Search | Query DSL, sort, pagination, scroll, PIT và timeout |
| Aggregation | Bucket limit, field type, composite pagination và giá trị xấp xỉ |
| Mapping | Dynamic mapping, field type, analyzer và multi-fields |
| Index lifecycle | Template, rollover, alias, data stream và reindex |
| Cluster administration | Settings, allocation, health và node APIs |
| Security | User, role, API key, TLS và quyền index |
| Plugin | Endpoint, request/response và phiên bản plugin |

Đặc biệt chú ý API nội bộ hoặc endpoint ít được sử dụng trong luồng chính. Một job quản trị chạy mỗi tháng có thể không xuất hiện trong smoke test hàng ngày nhưng vẫn bị lỗi sau nâng cấp.

### 3.4. Phân biệt deprecation với breaking change

- **Deprecated:** API vẫn có thể chạy nhưng được khuyến nghị thay thế và có thể bị loại bỏ ở major version sau.
- **Breaking change:** hành vi hoặc cấu trúc đã thay đổi, có thể khiến ứng dụng lỗi ngay khi nâng cấp.
- **Behavioral change:** request vẫn hợp lệ nhưng kết quả hoặc default thay đổi.
- **New API:** chỉ có trên phiên bản mới; client cũ có thể không có kiểu request/response tương ứng.

Một endpoint không phát warning vẫn có thể chịu ảnh hưởng bởi thay đổi default hoặc semantics. Vì vậy, cần đối chiếu breaking changes theo từng major version bên cạnh việc chạy deprecation scan.

## 4. REST API compatibility mode

Elasticsearch cung cấp REST API compatibility mode cho một số giai đoạn chuyển đổi giữa hai major version liền kề. Cơ chế này cho phép request và response sử dụng định dạng tương thích với major version cũ trong phạm vi được hỗ trợ.

### 4.1. Cách hoạt động

Compatibility mode sử dụng media type có tham số phiên bản. Ví dụ, client tương thích với định dạng REST API của Elasticsearch 8 khi kết nối tới server 9 có thể gửi:

~~~http
GET /products-v1/_search
Accept: application/vnd.elasticsearch+json;compatible-with=8
Content-Type: application/vnd.elasticsearch+json;compatible-with=8
~~~

Header Accept chỉ định định dạng response client mong đợi. Content-Type chỉ định định dạng request body. Với request không có body, Content-Type có thể không cần thiết; client nên tự xử lý header theo tài liệu tương ứng.

Tham số compatible-with biểu thị major version của định dạng API mà client muốn sử dụng. Chỉ dùng giá trị được server và client hỗ trợ theo tài liệu của cặp phiên bản đang triển khai.

### 4.2. Giới hạn của compatibility mode

Compatibility mode giúp giảm số thay đổi cần thực hiện cùng lúc, nhưng không biến hai major version thành hoàn toàn giống nhau.

Nó không:

- Khôi phục endpoint đã bị loại bỏ khỏi phạm vi tương thích.
- Làm cho tính năng mới xuất hiện trên server cũ.
- Bảo đảm mọi plugin hoặc API tùy chỉnh có cùng semantics.
- Thay thế việc kiểm tra mapping, analyzer, index template và dữ liệu.
- Bảo đảm mọi phiên bản client cũ đều có thể giao tiếp với mọi phiên bản server mới.
- Thay thế kiểm thử request/response và hành vi lỗi.

Compatibility mode chỉ nên là cầu nối có thời hạn. Kế hoạch chuyển đổi phải có ngày kết thúc, tiêu chí loại bỏ header tương thích và phiên bản client đích.

### 4.3. Cấu hình ở tầng client

Nếu client library hỗ trợ compatibility mode, hãy dùng cấu hình chính thức của thư viện. Nếu client không hỗ trợ tự động, có thể cấu hình header ở tầng HTTP transport trong phạm vi tài liệu cho phép.

Không tự thêm header tương thích vào mọi request mà chưa kiểm tra:
- Request có gửi body hay không.
- Content type của Bulk API có phải NDJSON hay không.
- API endpoint có nằm trong phạm vi tương thích không.
- Client có tự đặt header riêng gây xung đột không.

Đối với Bulk API, body sử dụng NDJSON và cần giữ đúng content type, newline cuối và định dạng action/source. Không thay content type của Bulk body bằng JSON thông thường chỉ vì đang bật compatibility mode.

### 4.4. Kết thúc giai đoạn tương thích

Khi client đã được nâng cấp:

1. Tắt compatibility mode trong môi trường thử nghiệm.
2. Chạy lại toàn bộ contract và integration test.
3. So sánh response, lỗi, latency và kết quả tìm kiếm.
4. Kiểm tra deprecation warning còn lại.
5. Chỉ loại bỏ header tương thích trong sản xuất sau khi client mới đã được xác nhận.

Không để compatibility mode tồn tại vô thời hạn vì nó che khuất các call site chưa được chuyển đổi.

## 5. Chọn client Java cho phiên bản đích

Đối với ứng dụng Java, cần phân biệt low-level REST Client, Rest High Level REST Client và Java API Client.

| Client | Vai trò | Hướng sử dụng |
|---|---|---|
| Low-level REST Client | Gửi HTTP request và quản lý kết nối | Dùng khi cần API chưa được client cấp cao biểu diễn hoặc cần kiểm soát REST trực tiếp |
| Rest High Level REST Client (HLRC) | API Java cấp cao cũ, dựa trên request/response class | Đang tồn tại trong ứng dụng cũ; cần lập kế hoạch chuyển đổi |
| Elasticsearch Java API Client | Client Java mới với API typed được sinh từ API specification | Lựa chọn cho phát triển mới và lộ trình thay thế HLRC |

HLRC đã bị deprecated và được thay thế bởi Java API Client. Với hệ thống hiện có, cần xác định phiên bản HLRC đang dùng, cách cấu hình compatibility mode và thời điểm có thể loại bỏ thư viện cũ.

Không nên chỉ đổi dependency rồi giữ nguyên toàn bộ code. Hai client có mô hình API, kiểu dữ liệu và cách xây dựng request khác nhau. Cần chuyển đổi có chủ đích theo từng nhóm nghiệp vụ.

### 5.1. Chọn phiên bản client

Nguyên tắc lựa chọn:

- Chọn major version client theo major version server đích và ma trận tương thích chính thức.
- Ưu tiên một phiên bản client được hỗ trợ cho server mục tiêu.
- Ghi rõ phiên bản Java runtime và dependency transport.
- Tránh trộn nhiều major version của thư viện Elasticsearch trong cùng classpath.
- Với Spring Data, tuân theo ma trận tương thích của release train thay vì tự nâng một dependency con.
- Cố định phiên bản dependency để build tái tạo được.

Không mặc định client patch version phải bằng server patch version. Điều quan trọng là cặp phiên bản nằm trong phạm vi hỗ trợ và các API được ứng dụng sử dụng đã được kiểm thử.

### 5.2. Dependency Maven cho Java API Client

Ví dụ khai báo phiên bản tập trung:

~~~xml
<project>
<properties>
    <elasticsearch.client.version>9.x.y</elasticsearch.client.version>
</properties>

<dependencies>
    <dependency>
        <groupId>co.elastic.clients</groupId>
        <artifactId>elasticsearch-java</artifactId>
        <version>${elasticsearch.client.version}</version>
    </dependency>

    <dependency>
        <groupId>org.elasticsearch.client</groupId>
        <artifactId>elasticsearch-rest-client</artifactId>
        <version>${elasticsearch.client.version}</version>
    </dependency>
</dependencies>
</project>
~~~

Chuỗi 9.x.y chỉ là placeholder minh họa. Thay bằng phiên bản cụ thể đã được phê duyệt trong ma trận tương thích của dự án. Nếu dependency management đã quản lý low-level REST Client, cần tránh khai báo một phiên bản khác gây xung đột.

Sau khi thay đổi, kiểm tra dependency tree để bảo đảm không còn nhiều phiên bản client hoặc thư viện HTTP không tương thích cùng xuất hiện.

## 6. Khởi tạo Java API Client và quản lý transport

Java API Client sử dụng transport để gửi REST request và mapper để chuyển đổi JSON thành kiểu Java.

### 6.1. Tạo client tối thiểu

Ví dụ tạo client bằng low-level REST Client và Jackson JSON-P mapper:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class ElasticsearchClientFactory {

    public static ElasticsearchClient create(String endpoint) {
        RestClient restClient = RestClient.builder(
            HttpHost.create(endpoint)
        ).build();

        ElasticsearchTransport transport =
            new RestClientTransport(
                restClient,
                new JacksonJsonpMapper()
            );

        return new ElasticsearchClient(transport);
    }
}
~~~

Đoạn code minh họa cách ghép client, transport và JSON mapper. Trong ứng dụng thật, không nên tạo một client mới cho mỗi request. Hãy tạo một client dùng chung theo vòng đời ứng dụng, quản lý đóng transport khi ứng dụng dừng và cấu hình xác thực/TLS phù hợp.

### 6.2. Quản lý vòng đời trong Spring

Có thể đăng ký low-level REST Client thành bean để Spring đóng kết nối khi context dừng:

~~~java
@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    RestClient restClient() {
        return RestClient.builder(
            HttpHost.create("https://localhost:9200")
        ).build();
    }

    @Bean
    ElasticsearchTransport elasticsearchTransport(
        RestClient restClient
    ) {
        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
        ElasticsearchTransport transport
    ) {
        return new ElasticsearchClient(transport);
    }
}
~~~

Đây là cấu hình tối thiểu cho mục đích minh họa. Môi trường thật cần cấu hình CA certificate, xác thực, connection timeout, socket timeout, connection pool, proxy nếu có và cách quản lý secret. Không đặt mật khẩu hoặc API key trực tiếp trong source code.

Nếu Spring Boot hoặc Spring Data đã tự cấu hình client, hãy kiểm tra bean hiện có trước khi tạo thêm một transport độc lập. Hai client cùng kết nối một cluster có thể tạo connection pool và cấu hình timeout khác nhau, gây khó quan sát.

### 6.3. Cấu hình TLS và xác thực

Các điều kiện cần kiểm tra:

- HTTPS được bật và client tin cậy CA của Elasticsearch.
- Hostname verification không bị vô hiệu hóa tùy tiện.
- Basic authentication hoặc API key được truyền qua cấu hình secret.
- API key có đúng quyền cluster/index cho workload.
- Certificate được xoay vòng mà không làm ứng dụng mất kết nối kéo dài.
- Timeout và retry không tạo ra request trùng hoặc tải tăng đột biến.
- Connection pool đủ cho concurrency thực tế.

Trong môi trường phát triển có thể dùng cấu hình đơn giản, nhưng không đưa trust-all certificate hoặc tắt hostname verification vào môi trường production.

## 7. Chuyển đổi request và response từ HLRC sang Java API Client

Phần khó nhất của migration thường nằm ở code gọi API, cách biểu diễn query và xử lý response.

### 7.1. So sánh cách tạo Search request

Ví dụ với HLRC:

~~~java
SearchRequest request = new SearchRequest("products");

SearchSourceBuilder source = new SearchSourceBuilder()
    .query(QueryBuilders.matchQuery("name", "headphones"));

request.source(source);

SearchResponse response = oldClient.search(
    request,
    RequestOptions.DEFAULT
);
~~~

Tương đương với Java API Client:

~~~java
SearchResponse<Product> response = client.search(
    search -> search
        .index("products")
        .query(query -> query
            .match(match -> match
                .field("name")
                .query("headphones")
            )
        ),
    Product.class
);
~~~

Java API Client dùng builder lambda và kiểu request được sinh từ API specification. Response có thể được ánh xạ vào class domain như Product thông qua JSON mapper.

Hai class SearchResponse của HLRC và Java API Client nằm ở package khác nhau. Khi migration, cần xóa import cũ và kiểm tra những tên class trùng nhau để tránh dùng nhầm kiểu.

### 7.2. Đọc hit và metadata

Ví dụ đọc kết quả:

~~~java
for (Hit<Product> hit : response.hits().hits()) {
    String documentId = hit.id();
    Double score = hit.score();
    Product product = hit.source();

    // Xử lý document và metadata theo hợp đồng ứng dụng
}
~~~

Cần kiểm tra:

- _id và _index có được giữ khi ứng dụng cần truy vết không.
- _score có thể null trong một số kiểu truy vấn/sort hay không.
- _source có thể thiếu hoặc không được yêu cầu hay không.
- total hits có relation là eq hay gte.
- Response có timed_out hoặc shard failure không.
- Field được deserialize có đúng kiểu domain không.

Không chỉ so sánh danh sách source object. Một ứng dụng có thể phụ thuộc vào score, sort values, highlight, aggregations, inner hits hoặc shard metadata; các trường này cũng phải được chuyển đổi.

### 7.3. Chuyển Query DSL và kiểu JSON động

Java API Client có kiểu dữ liệu cho các query phổ biến như match, term, bool, range và nested. Với cấu trúc JSON linh hoạt, có thể dùng JsonData hoặc kiểu JSON tương ứng.

Ví dụ bool query:

~~~java
SearchResponse<Product> response = client.search(
    search -> search
        .index("products")
        .query(query -> query
            .bool(bool -> bool
                .filter(filter -> filter
                    .term(term -> term
                        .field("tenant_id")
                        .value(value -> value.stringValue("tenant-a"))
                    )
                )
                .must(must -> must
                    .match(match -> match
                        .field("name")
                        .query("wireless headphones")
                    )
                )
            )
        ),
    Product.class
);
~~~

Khi chuyển query builder, hãy giữ nguyên logic nghiệp vụ: filter phải tiếp tục nằm trong filter context, điều kiện relevance phải nằm đúng vị trí, nested query phải giữ path và quan hệ, sort phải có tie-breaker nếu cần pagination.

Không thay đổi cách xây query chỉ để code mới trông ngắn hơn. Tách migration API khỏi thay đổi ranking giúp xác định nguyên nhân khi kết quả khác nhau.

### 7.4. Chuyển Bulk và xử lý partial failure

Bulk API có thể trả response tổng thể thành công trong khi một số item thất bại. Logic xử lý phải đọc từng item:

~~~java
BulkResponse response = client.bulk(
    bulk -> bulk
        .operations(operation -> operation
            .index(index -> index
                .index("products")
                .id("P100")
                .document(product)
            )
        )
);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Ghi nhận item lỗi và phân loại nguyên nhân
        }
    }
}
~~~

Đây là một thao tác index minh họa. Khi migration, cần giữ các quy tắc đang có về:

- Batch size và giới hạn payload.
- External versioning hoặc optimistic concurrency.
- Retry riêng cho lỗi tạm thời.
- Không retry mù quáng lỗi mapping hoặc dữ liệu.
- Dead-letter queue cho item không thể xử lý.
- Kiểm tra kết quả từng item trước khi commit offset của consumer.

Không xem HTTP 200 hoặc response.errors() bằng false là bằng chứng duy nhất cho toàn bộ luồng ingest. Cần xác minh document cuối cùng trong index và độ trễ searchable theo tiêu chí ứng dụng.

### 7.5. Chuẩn hóa lỗi và timeout

Khi thay client, exception class và cách truy cập chi tiết lỗi có thể khác. Nên xây adapter để chuyển lỗi client thành loại lỗi nghiệp vụ ổn định, ví dụ:

| Loại lỗi | Hành vi ứng dụng |
|---|---|
| Lỗi xác thực hoặc quyền | Dừng retry, cảnh báo cấu hình |
| Request không hợp lệ | Trả lỗi đầu vào hoặc lỗi triển khai |
| Version conflict | Xử lý xung đột hoặc đọc lại trạng thái |
| 429 / quá tải | Retry có backoff và giới hạn |
| Timeout / mất kết nối | Phân biệt kết quả chưa biết với thao tác chắc chắn thất bại |
| Bulk item failure | Phân loại từng item và gửi DLQ khi cần |
| Shard failure / partial result | Áp dụng chính sách endpoint strict hoặc partial |

Timeout ở phía client không chứng minh server chưa thực hiện thao tác. Với request ghi, client có thể mất response sau khi server đã ghi thành công. Vì vậy, retry phải dựa trên ID ổn định, version và tính idempotent.

## 8. Chuyển đổi Spring Data Elasticsearch

Ứng dụng dùng Spring Data có thêm một lớp tương thích giữa Spring Data, Spring Boot và Elasticsearch client.

### 8.1. Kiểm tra release train

Trước khi nâng Spring Data Elasticsearch, cần xác định:

- Phiên bản Spring Boot.
- Phiên bản Spring Data Elasticsearch.
- Phiên bản Elasticsearch server.
- Client được Spring Data sử dụng trong release train đó.
- Phiên bản Java runtime.
- Các custom converter, repository method và query annotation.

Không nâng riêng elasticsearch-java lên một major mới rồi kỳ vọng Spring Data cũ tự tương thích. Spring Data có thể được xây dựng và kiểm thử với một client line cụ thể.

### 8.2. Kiểm tra các abstraction đang dùng

Rà soát:

- ElasticsearchRepository và derived query methods.
- ElasticsearchOperations hoặc ElasticsearchTemplate.
- Mapping annotations như Document, Field và Id.
- Custom conversions và entity callbacks.
- NativeQuery, CriteriaQuery và query builder.
- Bulk operations và refresh policy.
- Custom client configuration và transport bean.

Sau khi nâng Spring Data, chạy integration test cho repository và template. Một method repository biên dịch thành công không bảo đảm generated query vẫn có semantics giống phiên bản cũ.

### 8.3. Tránh tạo hai đường truy cập không kiểm soát

Nếu ứng dụng vừa dùng Spring Data vừa gọi Java API Client trực tiếp, hãy xác định rõ trách nhiệm từng lớp. Ví dụ:

- Repository quản lý CRUD và truy vấn nghiệp vụ thông thường.
- Java API Client trực tiếp phục vụ một số API mới chưa có abstraction tương ứng.
- Một adapter chung quản lý timeout, lỗi, tracing và xác thực.

Không để mỗi module tự tạo RestClient, tự chọn timeout và tự cấu hình credentials. Cách đó khiến việc xoay vòng certificate, giới hạn kết nối và quan sát lỗi trở nên khó khăn.

## 9. Xây dựng bộ kiểm thử tương thích

Kiểm thử tương thích phải dùng đúng phiên bản server đích, client đích, mapping và plugin dự kiến triển khai.

### 9.1. Contract test cho REST API

Với mỗi API ứng dụng sử dụng, lưu:

- HTTP method và path.
- Query parameters và headers.
- Request body đã chuẩn hóa.
- Response body và các metadata cần dùng.
- Error response mong đợi.
- Phiên bản server và client.
- Điều kiện dữ liệu ban đầu.

Contract test có thể so sánh response theo các field nghiệp vụ quan trọng. Không nên so sánh byte JSON nguyên văn nếu thứ tự field hoặc metadata không thuộc hợp đồng ứng dụng.

### 9.2. Integration test với phiên bản server đích

Tạo cluster kiểm thử hoặc môi trường tương đương phiên bản đích. Chạy các trường hợp:

| Nhóm | Trường hợp kiểm thử |
|---|---|
| Kết nối | HTTPS, CA, xác thực, timeout và connection pool |
| CRUD | Index, get, update và delete |
| Search | Match, term, bool, range, nested và sort |
| Pagination | PIT, search_after và PIT expiration |
| Aggregation | Terms, metrics, composite và after_key |
| Bulk | Batch thành công, lỗi một phần, retry và version conflict |
| Mapping | Text, keyword, numeric, date, nested và multi-fields |
| Error | 400, 401, 403, 404, 409, 429, 5xx và timeout |
| Security | API key, role, tenant filter và field restrictions |
| Observability | Log, metrics, trace và deprecation warning |

Dùng dữ liệu fixture cố định để có thể so sánh kết quả giữa client cũ và client mới.

### 9.3. Kiểm thử compatibility mode

Nếu dùng compatibility mode, phải kiểm tra riêng hai cấu hình:

1. Client cũ với header compatibility mode trên server đích.
2. Client mới dùng API native của major version đích.

So sánh kết quả correctness, error handling và metadata. Không chỉ kiểm tra request trả HTTP 200.

### 9.4. Regression test

Các test quan trọng cần giữ trong pipeline CI:

- Query nghiệp vụ có đáp án xác định.
- Filter và tenant isolation.
- Pagination không trùng hoặc thiếu.
- Aggregation có đáp án độc lập.
- Bulk partial failure và retry.
- Mapping/analyzer contract.
- Freshness sau ingest.
- Response metadata mà ứng dụng phụ thuộc.
- Deprecation warning không tăng ngoài danh sách đã được chấp thuận.

Performance benchmark nên được chạy trong môi trường ổn định riêng. CI thông thường có thể chạy smoke/performance sanity test nhẹ; không dùng latency của shared CI runner làm SLO production.

## 10. Kế hoạch chuyển đổi client theo từng giai đoạn

Chuyển đổi client và nâng cấp server là hai thay đổi có thể phối hợp nhưng không nên gộp thành một lần thay đổi lớn nếu chưa có bằng chứng. Tách giai đoạn giúp xác định lỗi đến từ server version, client version hay code migration.

### 10.1. Giai đoạn 1 — Inventory và baseline

- Lập danh sách module đang gọi Elasticsearch.
- Ghi client version và API call site.
- Thu thập deprecation warning và migration report.
- Lưu request/response mẫu cho các luồng quan trọng.
- Ghi baseline latency, throughput, error rate và freshness.
- Chốt cặp phiên bản server/client đích.

Đầu ra: ma trận tương thích, danh sách API cần sửa và bộ test baseline.

### 10.2. Giai đoạn 2 — Tạo adapter cho client

Đưa việc gọi Elasticsearch qua một interface do ứng dụng sở hữu. Ví dụ:

~~~java
public interface ProductSearchGateway {
    List<Product> search(String tenantId, String text);
    void index(Product product);
    void delete(String productId, long sourceVersion);
}
~~~

Cài đặt hiện tại có thể dùng HLRC, còn implementation mới dùng Java API Client. Service nghiệp vụ chỉ phụ thuộc interface. Cách này giúp chuyển từng use case mà không phải thay toàn bộ ứng dụng trong cùng một lần release.

Không đưa kiểu request/response riêng của HLRC ra khỏi adapter. Nếu service nghiệp vụ nhận SearchResponse của HLRC, việc thay client sẽ lan ra toàn bộ codebase.

### 10.3. Giai đoạn 3 — Chuyển từng nhóm API

Thứ tự có thể là:

1. Search và query builder.
2. Index/get/update/delete.
3. Bulk ingest và xử lý lỗi từng item.
4. Aggregation và pagination.
5. Cluster/admin API.
6. Plugin hoặc tính năng đặc thù.

Mỗi nhóm có contract test và regression test riêng. Sau khi chuyển, so sánh kết quả client cũ và client mới trên cùng dataset.

Nếu API nào chưa được Java API Client biểu diễn, có thể giữ một đường low-level REST được đóng gói trong adapter. Ghi rõ endpoint, request body và lý do dùng REST trực tiếp để tránh biến adapter thành một nơi gọi HTTP tùy tiện.

### 10.4. Giai đoạn 4 — Chạy song song có kiểm soát

Có thể dùng shadow request để gửi cùng truy vấn đọc qua client cũ và client mới, sau đó so sánh kết quả. Chỉ một kết quả được trả về người dùng; request shadow phải có giới hạn tải và không được tạo side effect.

Khi so sánh:

- So sánh tập ID và total hits.
- So sánh sort order theo hợp đồng.
- So sánh aggregation key/count.
- So sánh metadata và partial result.
- Ghi nhận chênh lệch score nhưng dùng tolerance hoặc metric relevance phù hợp.
- Theo dõi latency và error riêng từng client.

Không chạy song song các thao tác ghi nếu không có thiết kế idempotency và versioning rõ ràng. Hai client cùng index một document có thể gây ghi đè hoặc xung đột.

### 10.5. Giai đoạn 5 — Canary và mở rộng

Triển khai client mới cho một phần traffic hoặc một nhóm instance:

1. Bắt đầu ở staging với dataset tương đương.
2. Canary ở production với tỷ lệ nhỏ.
3. Theo dõi error, timeout, 429, latency, connection pool và freshness.
4. So sánh correctness và kết quả search với baseline.
5. Tăng dần tỷ lệ khi các ngưỡng đều đạt.
6. Dừng rollout nếu có vi phạm tiêu chí nghiêm trọng.

Canary cần có metric phân biệt client version. Nếu không, lỗi của client mới có thể bị trộn với traffic client cũ và khó phát hiện.

### 10.6. Giai đoạn 6 — Loại bỏ client cũ

Chỉ xóa HLRC sau khi:

- Tất cả module đã chuyển.
- Không còn call site hoặc dependency runtime dùng HLRC.
- Các test tương thích và regression đều đạt.
- Log không còn request phát sinh từ client cũ.
- Hệ thống quan sát đủ thời gian qua các chu kỳ tải quan trọng.
- Runbook và tài liệu triển khai đã cập nhật.

Sau đó xóa dependency cũ, cấu hình cũ và adapter implementation cũ. Chạy lại dependency tree để xác nhận không có thư viện kéo HLRC trở lại gián tiếp.

## 11. Triển khai và phương án quay lại

Migration cần có kế hoạch triển khai và rollback cụ thể trước khi mở rộng traffic.

### 11.1. Các điều kiện trước rollout

- Snapshot và phương án phục hồi dữ liệu đã được xác minh theo quy trình của hệ thống.
- Cluster đích đã đạt health và shard allocation mong đợi.
- Mapping, template, analyzer và plugin tương thích.
- Client mới kết nối được bằng TLS và credentials production.
- Smoke test, contract test và regression test đạt.
- Dashboard có phân biệt client version.
- Có ngưỡng dừng rollout và người chịu trách nhiệm.

Nếu thay đổi server major version, phải tuân theo upgrade path được hỗ trợ riêng của Elasticsearch. Không dùng REST compatibility mode để thay thế quy trình nâng cấp cluster.

### 11.2. Rollback ứng dụng

Nếu client mới gây lỗi, rollback ứng dụng về artifact đã biết hoạt động, cấu hình client trước đó và tỷ lệ traffic cũ. Cần xác nhận client cũ còn nằm trong ma trận tương thích với server đang chạy.

Nếu client mới đã ghi dữ liệu với mapping hoặc semantics khác, rollback code có thể không đủ. Phải đánh giá khả năng đọc dữ liệu đã ghi, version và schema trước khi quay lại.

Rollback ứng dụng không đồng nghĩa có thể hạ phiên bản Elasticsearch server. Downgrade server có thể không được hỗ trợ hoặc cần khôi phục từ snapshot theo quy trình riêng. Không thực hiện server downgrade tùy tiện.

### 11.3. Tiêu chí dừng rollout

Ví dụ:

- Error rate vượt ngưỡng đã duyệt trong hai cửa sổ quan sát liên tiếp.
- p95 hoặc p99 vượt SLO kéo dài.
- Tenant isolation có bất kỳ vi phạm nào.
- Bulk failure hoặc DLQ tăng vượt ngưỡng.
- Freshness lag tăng không phục hồi.
- Kết quả correctness hoặc relevance giảm dưới ngưỡng.

Các giá trị cụ thể phải lấy từ SLO dự án. Với lỗi phân quyền hoặc rò rỉ dữ liệu, dừng rollout ngay khi có bằng chứng xác nhận.

## 12. Ví dụ kế hoạch chuyển HLRC sang Java API Client

Giả sử ứng dụng hiện dùng HLRC để tìm kiếm và index sản phẩm, còn mục tiêu là Java API Client trên Elasticsearch major version mới.

| Tuần/giai đoạn | Công việc | Đầu ra | Điều kiện hoàn thành |
|---|---|---|---|
| 1. Inventory | Tìm client, dependency và API call site | Ma trận tương thích | Không còn module chưa được kiểm kê |
| 2. Deprecation scan | Chạy migration API và thu warning | Danh sách API cần sửa | Có owner và hướng xử lý |
| 3. Adapter | Xây interface và implementation mới | Gateway dùng Java API Client | Unit/contract test đạt |
| 4. API migration | Chuyển Search, CRUD, Bulk, Aggregation | Code mới | Regression test đạt |
| 5. Integration | Chạy trên server đích | Báo cáo compatibility | Không có lỗi blocker |
| 6. Shadow/canary | So sánh kết quả và mở traffic dần | Báo cáo production | SLO và correctness đạt |
| 7. Cleanup | Loại HLRC và cấu hình cũ | Dependency sạch | Không còn call site cũ |

Ví dụ checklist migration cho một endpoint search:

~~~text
[ ] Ghi lại request HLRC và response hiện tại
[ ] Chuyển query builder sang Java API Client
[ ] Giữ nguyên tenant filter và business filter
[ ] Giữ sort, pagination và total-hit semantics
[ ] Kiểm tra highlight, aggregations và metadata cần dùng
[ ] So sánh tập ID trên cùng dataset
[ ] Kiểm tra timeout, shard failure và error mapping
[ ] Đo latency và throughput
[ ] Chạy canary và theo dõi metric theo client version
[ ] Gỡ code cũ sau khi rollout ổn định
~~~

Báo cáo migration có thể lưu theo cấu trúc:

~~~json
{
  "migration_id": "products-client-migration-01",
  "server": {
    "from": "8.x",
    "to": "9.x"
  },
  "client": {
    "from": "RestHighLevelClient 7.17",
    "to": "elasticsearch-java 9.x"
  },
  "compatibility": {
    "matrix_reviewed": true,
    "deprecation_scan_completed": true,
    "contract_tests_passed": true,
    "integration_tests_passed": true
  },
  "rollout": {
    "canary_percent": 10,
    "error_rate": 0.0002,
    "p95_ms": 190,
    "decision": "CONTINUE"
  }
}
~~~

Các giá trị chỉ minh họa. Báo cáo thực tế phải ghi phiên bản cụ thể, ngưỡng chấp nhận, thời gian đo và bằng chứng.

## 13. Những lỗi thường gặp khi migration

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 406 Not Acceptable | Media type hoặc compatibility header không phù hợp | Kiểm tra Accept và Content-Type |
| 400 Bad Request | Endpoint, query hoặc tham số không hợp lệ | So sánh request với API spec phiên bản đích |
| 401 Unauthorized | Credentials hoặc API key sai/hết hạn | Kiểm tra secret và quyền xác thực |
| 403 Forbidden | Role thiếu quyền index/cluster | Kiểm tra privilege theo API thực tế |
| 404 Not Found | Endpoint hoặc resource không tồn tại | Kiểm tra API đã đổi hoặc index/alias sai |
| 409 Conflict | Version conflict hoặc optimistic concurrency | Đọc lại version và xử lý xung đột |
| 429 Too Many Requests | Quá tải hoặc giới hạn tài nguyên | Backoff, giới hạn concurrency và batch |
| Deserialize error | Response field hoặc JSON shape thay đổi | Kiểm tra mapper và kiểu Java |
| Query trả kết quả khác | Mapping, analyzer, default hoặc semantics thay đổi | Chạy query regression và kiểm tra dữ liệu |
| Latency tăng | Connection pool, timeout, retry hoặc query plan khác | Đo riêng transport, query và cluster |
| Client không đóng kết nối | Vòng đời transport không được quản lý | Quản lý client dùng chung và đóng khi shutdown |

Không xử lý mọi lỗi bằng cách tăng timeout hoặc retry. Lỗi 400, 401, 403 và 404 thường cần sửa request hoặc cấu hình; retry liên tục chỉ làm tăng tải và che khuất nguyên nhân.

## 14. Checklist hoàn tất chuyển đổi máy khách

**Trước khi thay đổi**

- [ ] Ghi phiên bản Elasticsearch server và từng node.
- [ ] Kiểm kê mọi client, transport và dependency.
- [ ] Lập danh sách endpoint và API call site.
- [ ] Chạy migration/deprecation scan nếu phiên bản hỗ trợ.
- [ ] Đối chiếu breaking changes và compatibility matrix.
- [ ] Lưu baseline correctness, relevance, latency và freshness.

**Trong khi chuyển đổi**

- [ ] Dùng adapter để cô lập client khỏi nghiệp vụ.
- [ ] Cấu hình đúng REST API compatibility mode nếu cần.
- [ ] Chuyển Search, CRUD, Bulk và Aggregation theo từng nhóm.
- [ ] Giữ nguyên tenant filter, versioning và idempotency.
- [ ] Chuẩn hóa exception, timeout và retry.
- [ ] Quản lý TLS, credentials và transport lifecycle.
- [ ] Kiểm tra dependency tree và tránh trộn major version.

**Trước rollout**

- [ ] Contract test và integration test đạt trên server đích.
- [ ] Mapping, analyzer, plugin và index template tương thích.
- [ ] Bulk partial failure và pagination đã được kiểm tra.
- [ ] Shadow/canary có metric riêng theo client version.
- [ ] Có ngưỡng dừng và rollback ứng dụng.
- [ ] Runbook và tài liệu cấu hình đã cập nhật.

**Sau rollout**

- [ ] Theo dõi error, p95/p99, 429, freshness và shard failure.
- [ ] Không còn deprecation warning chưa xử lý.
- [ ] Không còn call site sử dụng client cũ.
- [ ] Loại bỏ dependency và cấu hình cũ.
- [ ] Xác nhận rollback path không phụ thuộc vào downgrade server.
- [ ] Lưu báo cáo và ma trận tương thích cuối cùng.

Chuyển đổi client an toàn bắt đầu từ việc biết chính xác ứng dụng đang gọi API nào, sau đó xác minh cặp phiên bản server/client và chuyển từng nhóm chức năng qua adapter. REST API compatibility mode có thể hỗ trợ giai đoạn chuyển tiếp trong phạm vi được tài liệu hóa; contract test, integration test, canary và quan sát production mới chứng minh ứng dụng đã sẵn sàng dùng client mới lâu dài.

